# Lưu mật khẩu bằng hàm dẫn xuất khóa có salt và chi phí thích hợp

## 1. Vì sao không lưu mật khẩu trực tiếp?

Hệ thống xác thực cần kiểm tra người dùng có biết mật khẩu đã đăng ký hay không. Máy chủ không cần khôi phục mật khẩu gốc để làm việc đó. Thay vào đó, máy chủ lưu một **bản xác minh mật khẩu (password verifier)** được tạo từ mật khẩu bằng một hàm dẫn xuất khóa chuyên dụng.

Nếu cơ sở dữ liệu bị lộ, kẻ tấn công có thể lấy các verifier và thử đoán mật khẩu ngoại tuyến. Mục tiêu của thiết kế lưu trữ là làm cho mỗi lần đoán tốn tài nguyên đáng kể, đồng thời khiến việc dùng chung kết quả tính trước giữa các tài khoản trở nên khó khăn.

Quy trình cơ bản:

1. Nhận mật khẩu dưới dạng byte theo một quy ước encoding thống nhất.
2. Tạo salt ngẫu nhiên, duy nhất cho thông tin xác thực đó.
3. Chạy password-based key derivation function (password KDF) với salt và tham số chi phí.
4. Lưu thuật toán, phiên bản, tham số, salt và kết quả dẫn xuất.
5. Khi đăng nhập, lấy verifier đã lưu, chạy lại cùng KDF với mật khẩu người dùng nhập và so sánh kết quả bằng cơ chế phù hợp.

Mô hình khái quát:

\[
verifier = KDF(password, salt, parameters)
\]

Salt và parameters thường được lưu cùng verifier. Chúng không cần giữ bí mật. Một số hệ thống bổ sung **pepper**, là bí mật phía máy chủ được quản lý riêng và không lưu cùng cơ sở dữ liệu tài khoản.

## 2. Hash nhanh không phù hợp để lưu mật khẩu

### 2.1. Hash mật mã thông thường

Các hàm như MD5, SHA-1, SHA-256 hoặc SHA-512 được thiết kế để tính nhanh trên dữ liệu tùy ý. Tốc độ cao hữu ích cho checksum và nhiều ứng dụng mật mã, nhưng lại bất lợi khi lưu password verifier: kẻ tấn công có thể thử số lượng rất lớn mật khẩu dự đoán trong thời gian ngắn, đặc biệt khi dùng GPU hoặc phần cứng chuyên dụng.

Không nên lưu trực tiếp:

\[
SHA256(password)
\]

Cũng không nên tự ghép salt rồi hash một lần:

\[
SHA256(salt \parallel password)
\]

Việc thêm salt không biến một hash nhanh thành password KDF. Salt chống việc dùng chung bảng tra cứu và khiến mỗi tài khoản cần được đoán riêng, nhưng tốc độ thử đoán vẫn quá cao nếu hàm nền chỉ là hash nhanh.

### 2.2. Password KDF có chủ đích tốn tài nguyên

Password KDF được thiết kế để mỗi lần tính verifier có chi phí đáng kể. Các thuật toán phổ biến:

- **Argon2id:** lựa chọn hiện đại thường được ưu tiên khi thư viện và nền tảng hỗ trợ. Thuật toán có thể tiêu thụ nhiều bộ nhớ và thời gian, giúp tăng chi phí tấn công song song.
- **scrypt:** KDF memory-hard, dùng bộ nhớ đáng kể để làm tăng chi phí cho phần cứng chuyên dụng.
- **bcrypt:** thuật toán password hashing có cost factor điều chỉnh được, đã được dùng rộng rãi trong thời gian dài.
- **PBKDF2:** KDF dựa trên HMAC và số vòng lặp; hữu ích trong môi trường cần tương thích hoặc tuân thủ yêu cầu chuẩn hóa cụ thể, nhưng không có đặc tính memory-hard như Argon2id/scrypt.

Không nên tự thiết kế thuật toán password hashing bằng cách lặp SHA-256 hoặc ghép nhiều hash theo cách riêng. Hãy dùng thư viện mật mã đã được kiểm chứng, có API tạo salt, encode tham số và verify.

### 2.3. Phân biệt hash, encryption và KDF

| Cơ chế | Có thể khôi phục dữ liệu gốc? | Mục đích chính | Dùng để lưu verifier mật khẩu? |
|---|---|---|---|
| Hash mật mã nhanh | Không | Tạo digest, kiểm tra toàn vẹn | Không dùng trực tiếp |
| Mã hóa đối xứng | Có, nếu có khóa giải mã | Giữ bí mật dữ liệu có thể cần đọc lại | Không |
| Password KDF | Không có phép đảo thực tế; phải thử mật khẩu ứng viên | Tạo verifier/khóa với chi phí điều chỉnh | Có |
| Password KDF memory-hard | Không có phép đảo thực tế; phải thử mật khẩu ứng viên | Làm tăng chi phí đoán mật khẩu bằng tài nguyên tính toán và bộ nhớ | Thường là lựa chọn tốt |

Mật khẩu đăng nhập không cần được giải mã lại. Nếu ứng dụng cần gửi mật khẩu gốc cho hệ thống khác, cần xem lại thiết kế xác thực và ranh giới tin cậy.

## 3. Salt: giá trị ngẫu nhiên riêng cho từng mật khẩu

### 3.1. Salt là gì?

**Salt** là chuỗi byte ngẫu nhiên được tạo riêng cho mỗi lần thiết lập hoặc thay đổi mật khẩu. KDF nhận cả mật khẩu và salt:

\[
verifier = KDF(password, salt, parameters)
\]

Hai tài khoản dùng cùng mật khẩu nhưng salt khác nhau sẽ có verifier khác nhau. Điều này ngăn kẻ tấn công tính một hash cho một mật khẩu rồi dùng kết quả đó để kiểm tra hàng loạt tài khoản.

Salt không phải mật khẩu thứ hai và không cần giữ bí mật. Salt thường được lưu công khai cùng verifier để hệ thống có thể tính lại khi đăng nhập.

### 3.2. Salt cần ngẫu nhiên và duy nhất

Salt nên được tạo từ **cryptographically secure random number generator (CSPRNG)** của hệ điều hành hoặc thư viện mật mã. Không dùng:

- Username hoặc email làm salt.
- Thời gian hiện tại hoặc số thứ tự tài khoản.
- Hàm rand hoặc PRNG không dành cho mục đích mật mã.
- Một salt cố định dùng chung cho mọi tài khoản.
- Salt ngắn hoặc có thể đoán được.

Một độ dài thường dùng là ít nhất 16 byte ngẫu nhiên cho mỗi verifier mới, trừ khi chuẩn hoặc thư viện được chọn quy định khác. Điều quan trọng là dùng API tạo salt của thư viện password KDF khi có sẵn và tuân thủ yêu cầu của thư viện.

### 3.3. Salt có chống đoán mật khẩu yếu không?

Salt không làm mật khẩu yếu trở nên mạnh. Nếu người dùng chọn một mật khẩu phổ biến, kẻ tấn công vẫn có thể đoán mật khẩu đó cho từng tài khoản bằng cách chạy KDF với salt tương ứng.

Salt giúp:

- Ngăn một bảng rainbow table dùng chung cho nhiều salt.
- Ngăn phát hiện nhanh các tài khoản có cùng mật khẩu chỉ bằng cách so sánh verifier.
- Buộc kẻ tấn công tính riêng từng ứng viên cho từng salt.

Salt không giúp:

- Tăng entropy của mật khẩu.
- Ngăn thử đoán ngoại tuyến nếu cơ sở dữ liệu verifier bị lộ.
- Thay thế KDF chậm hoặc memory-hard.
- Thay thế MFA, giới hạn đăng nhập hoặc chính sách mật khẩu tốt.

## 4. Chi phí KDF và cách chọn tham số

### 4.1. Chi phí cần điều chỉnh được

Password KDF thường có các tham số ảnh hưởng tới tài nguyên cần dùng:

- **Memory cost:** lượng bộ nhớ thuật toán sử dụng.
- **Time cost / iterations:** số vòng hoặc số lần xử lý.
- **Parallelism:** mức song song hoặc số lane/worker được dùng.
- **Output length:** độ dài kết quả dẫn xuất.
- **Salt length:** độ dài salt.

Ý nghĩa và cách kết hợp các tham số phụ thuộc thuật toán. Ví dụ, Argon2id có memory cost, time cost và parallelism; PBKDF2 chủ yếu điều chỉnh số vòng lặp; bcrypt dùng cost factor làm tăng số vòng xử lý theo cấp số nhân.

### 4.2. Tăng cost có hai mặt

Cost cao làm mỗi lần đoán ngoại tuyến tốn kém hơn, nhưng cũng làm máy chủ tiêu thụ nhiều CPU và RAM hơn cho mỗi lần đăng nhập hợp lệ.

Nếu cấu hình quá thấp, verifier dễ bị đoán hơn. Nếu cấu hình quá cao, nhiều đăng nhập đồng thời có thể làm cạn RAM, tăng latency hoặc tạo điều kiện từ chối dịch vụ.

Do đó, lựa chọn tham số là bài toán cân bằng giữa:

- Mức bảo vệ trước tấn công ngoại tuyến.
- Phần cứng và giới hạn tài nguyên của hệ thống.
- Số lần đăng nhập đồng thời dự kiến.
- Ngân sách latency cho một lần xác thực.
- Yêu cầu triển khai trên nhiều vùng hoặc loại máy chủ.

### 4.3. Benchmark trên môi trường triển khai

Không sao chép tham số từ một máy khác mà không đo. Hãy benchmark trên phần cứng và cấu hình gần production:

1. Chọn thuật toán được thư viện hỗ trợ và phù hợp yêu cầu triển khai.
2. Bắt đầu từ mức tham số được khuyến nghị trong tài liệu bảo mật hiện hành của thuật toán/thư viện.
3. Đo thời gian xác minh và mức RAM thực tế cho một request.
4. Kiểm tra tải đồng thời, không chỉ đo một lần chạy đơn lẻ.
5. Chọn latency mục tiêu mà hệ thống có thể chịu được.
6. Đặt giới hạn số KDF chạy đồng thời và áp dụng rate limit.
7. Ghi nhận tham số để có thể tăng cost trong các lần triển khai sau.

Một lần benchmark đơn lẻ không đủ. Phải đo tail latency và tổng mức RAM khi nhiều người dùng đăng nhập cùng lúc.

### 4.4. Ví dụ ước lượng bộ nhớ đồng thời

Giả sử cấu hình KDF dùng khoảng 64 MiB cho mỗi lần xác minh. Nếu cho phép 100 lần xác minh chạy đồng thời, lượng bộ nhớ riêng cho các lần KDF có thể xấp xỉ:

\[
64 \text{ MiB} \times 100 = 6400 \text{ MiB}
\]

Con số này chưa tính bộ nhớ của ứng dụng, runtime, cache, hệ điều hành và các tiến trình khác. Vì vậy, một tham số phù hợp cho một request có thể không phù hợp khi server nhận burst đăng nhập lớn.

Giải pháp vận hành gồm giới hạn concurrency, hàng đợi có capacity, rate limiting và theo dõi latency/RAM. Không nên giảm cost quá mức chỉ để che một vấn đề thiết kế capacity.

## 5. Các thuật toán password KDF phổ biến

### 5.1. Argon2id

Argon2 là password hashing/KDF được thiết kế cho việc chống đoán mật khẩu. Argon2id kết hợp cách truy cập bộ nhớ của Argon2i và Argon2d nhằm cân bằng khả năng chống một số kênh rò rỉ bên kênh với hiệu quả chống tấn công phần cứng.

Các tham số chính:

- **m:** memory cost, thường được biểu diễn theo KiB trong chuỗi PHC.
- **t:** time cost, số vòng xử lý.
- **p:** parallelism, số lane song song.
- **salt:** salt riêng của verifier.
- **hash_len:** độ dài kết quả.

Argon2id thường là lựa chọn mặc định tốt cho ứng dụng mới nếu thư viện đáng tin cậy và môi trường triển khai hỗ trợ. Phải lưu cả tham số và phiên bản trong định dạng verifier để sau này có thể xác minh và nâng cấp.

### 5.2. scrypt

scrypt được thiết kế để tiêu thụ nhiều bộ nhớ, khiến việc tăng số lượng phép đoán song song tốn tài nguyên hơn. Các tham số quan trọng gồm:

- **N:** hệ số chi phí chính, thường phải là lũy thừa của 2 theo yêu cầu API.
- **r:** kích thước block.
- **p:** mức song song.
- Salt và độ dài output.

Cần dùng tham số phù hợp với thư viện và kiểm tra giới hạn bộ nhớ. Các giá trị tham số không hợp lệ hoặc quá cao có thể khiến request xác minh thất bại hoặc làm máy chủ cạn tài nguyên.

### 5.3. bcrypt

bcrypt dựa trên Blowfish key setup và có cost factor điều chỉnh. Cost tăng làm thời gian tính tăng theo cấp số nhân. bcrypt được hỗ trợ rộng rãi và có thể hữu ích khi phải tương thích với hệ thống hiện có.

Cần chú ý giới hạn độ dài input của bcrypt truyền thống, thường được mô tả là 72 byte. Nếu ứng dụng chấp nhận mật khẩu dài hơn, phải hiểu chính xác hành vi của thư viện và có chiến lược chuyển đổi được thiết kế rõ; không tự cắt chuỗi hoặc thêm một bước hash tùy tiện.

bcrypt không có memory cost điều chỉnh như Argon2id/scrypt, nên khả năng chống phần cứng song song khác với KDF memory-hard.

### 5.4. PBKDF2

PBKDF2 dùng một PRF, thường là HMAC với SHA-256 hoặc SHA-512, lặp qua số vòng được cấu hình. Các tham số gồm:

- PRF/hash function.
- Iteration count.
- Salt.
- Độ dài kết quả.

PBKDF2 được hỗ trợ rộng và có thể phù hợp trong môi trường cần một lựa chọn đã được chuẩn hóa hoặc có yêu cầu tương thích/FIPS cụ thể. Tuy nhiên, PBKDF2 chủ yếu làm tăng chi phí CPU và không tiêu thụ bộ nhớ theo cách memory-hard như Argon2id/scrypt.

### 5.5. So sánh lựa chọn

| Thuật toán | Cách tăng chi phí | Điểm mạnh | Lưu ý |
|---|---|---|---|
| Argon2id | Memory, time, parallelism | Lựa chọn hiện đại, memory-hard | Cần benchmark RAM và concurrency |
| scrypt | N, r, p; dùng nhiều bộ nhớ | Memory-hard, có lịch sử sử dụng rộng | Tham số có thể làm RAM tăng mạnh |
| bcrypt | Cost factor | Tương thích rộng, adaptive | Giới hạn input truyền thống 72 byte; không có memory cost |
| PBKDF2 | Iteration count và PRF | Chuẩn hóa rộng, dễ tích hợp trong một số môi trường | CPU-hard, không memory-hard |

Không có một bộ tham số tối ưu cho mọi hệ thống. Ưu tiên thuật toán được duy trì, thư viện được kiểm chứng và tham số có thể nâng cấp.

## 6. Định dạng verifier cần lưu

### 6.1. Không chỉ lưu một chuỗi hash rời rạc

Để xác minh trong tương lai, hệ thống cần biết thuật toán, phiên bản và tham số đã dùng. Một bản ghi nên chứa:

- Định danh thuật toán.
- Phiên bản thuật toán hoặc định dạng.
- Các tham số cost.
- Salt.
- Kết quả dẫn xuất (hash output).
- Phiên bản pepper/key identifier nếu có.
- Thời điểm cập nhật hoặc thông tin phục vụ migration nếu cần.

Không cần lưu mật khẩu gốc. Không cần mã hóa verifier bằng một khóa có thể giải mã thành mật khẩu; verifier được thiết kế để không thể đảo ngược thực tế.

### 6.2. PHC string format

Nhiều thư viện hỗ trợ định dạng PHC string, chứa tên thuật toán, phiên bản, tham số, salt và output trong một chuỗi.

Ví dụ minh họa hình thức Argon2id:

`$argon2id$v=19$m=65536,t=3,p=2$<salt-base64>$<hash-base64>`

Chuỗi thực tế được thư viện tạo ra; không tự nối chuỗi theo ví dụ. Định dạng tự mô tả giúp hệ thống biết cần dùng thuật toán và tham số nào khi verify, đồng thời hỗ trợ kiểm tra có cần rehash hay không.

### 6.3. Thiết kế schema

Một schema quan hệ có thể lưu:

| Field | Nội dung | Ghi chú |
|---|---|---|
| user_id | Khóa người dùng | Không dùng làm salt |
| password_verifier | Chuỗi PHC hoặc encoding tương đương | Chứa thuật toán, tham số, salt và output |
| pepper_key_id | Phiên bản khóa pepper nếu dùng | Không lưu giá trị pepper |
| password_changed_at | Thời điểm đổi mật khẩu | Phục vụ vận hành và audit |
| credential_version | Phiên bản credential | Có thể dùng vô hiệu hóa session/token |

Có thể lưu các trường thuật toán/salt/parameters riêng thay vì PHC string, miễn là định dạng không mơ hồ, có version và được kiểm tra chặt. Tránh schema chỉ có một cột tên password mà không định nghĩa encoding hoặc thuật toán.

## 7. Quy trình đăng ký và xác minh

### 7.1. Khi đăng ký hoặc đổi mật khẩu

Quy trình:

1. Kiểm tra chính sách mật khẩu và giới hạn kích thước đầu vào.
2. Chuẩn hóa encoding theo quy ước thống nhất.
3. Gọi thư viện password KDF để tạo salt mới và verifier.
4. Lưu verifier và metadata trong một transaction.
5. Không ghi mật khẩu vào log, trace, analytics hoặc thông báo lỗi.
6. Sau khi cập nhật thành công, vô hiệu hóa session/token cũ theo chính sách.

Không dùng lại salt cũ khi người dùng đặt mật khẩu mới. Mỗi verifier mới phải có salt mới.

### 7.2. Khi đăng nhập

Quy trình:

1. Tra cứu verifier theo tài khoản.
2. Nếu tài khoản tồn tại, đọc thuật toán, salt và tham số từ verifier.
3. Kiểm tra verifier có định dạng hợp lệ và tham số nằm trong giới hạn hệ thống cho phép.
4. Chạy cùng KDF với mật khẩu người dùng gửi.
5. So sánh output theo cách an toàn, thường do hàm verify của thư viện đảm nhiệm.
6. Nếu hợp lệ, kiểm tra có cần rehash bằng tham số mới hay không.
7. Nếu rehash, lưu verifier mới bằng transaction.
8. Cấp session/token sau khi xác thực và các kiểm tra bổ sung thành công.

Không tự parse một chuỗi verifier không tin cậy rồi cho phép tham số cost tùy ý. Nếu cơ sở dữ liệu bị sửa, attacker có thể đặt tham số cực lớn để làm mỗi lần đăng nhập tiêu thụ quá nhiều CPU/RAM. Hãy giới hạn algorithm/version/cost mà server chấp nhận.

### 7.3. So sánh constant-time

Sau khi tính output, không nên dùng phép so sánh chuỗi dừng ngay tại byte đầu tiên khác nhau nếu thư viện cung cấp hàm verify chuyên dụng. So sánh constant-time giúp giảm rò rỉ thời gian về vị trí byte khác nhau.

Trong thực tế, nên dùng API verify của thư viện password KDF. API này thường giải mã định dạng verifier, chạy KDF và thực hiện so sánh theo cách thư viện thiết kế. Không tự viết lại phần xác minh nếu không có lý do kỹ thuật rõ.

### 7.4. Thông báo lỗi và chống dò tài khoản

Đối với client, phản hồi đăng nhập nên tránh tiết lộ tài khoản có tồn tại hay không. Ví dụ, dùng thông báo chung “thông tin đăng nhập không hợp lệ” thay vì phân biệt “không có user” và “sai mật khẩu”.

Hệ thống cũng cần rate limit theo tài khoản, địa chỉ nguồn và tín hiệu rủi ro phù hợp. Rate limit online làm giảm tốc độ thử mật khẩu qua giao diện đăng nhập; password KDF làm tăng chi phí đoán ngoại tuyến khi verifier bị đánh cắp. Hai biện pháp giải quyết hai bề mặt tấn công khác nhau.

## 8. Ví dụ với Argon2id trong Python

Ví dụ sau dùng package argon2-cffi. Các tham số minh họa cần được benchmark và điều chỉnh theo phần cứng, latency và tải đồng thời của môi trường thực tế.

~~~python
from argon2 import PasswordHasher, Type
from argon2.exceptions import (
    InvalidHashError,
    VerificationError,
    VerifyMismatchError,
)

password_hasher = PasswordHasher(
    time_cost=3,
    memory_cost=65536,  # KiB, ví dụ 64 MiB
    parallelism=2,
    hash_len=32,
    salt_len=16,
    type=Type.ID,
)

def create_password_verifier(password: str) -> str:
    if not isinstance(password, str):
        raise TypeError("password must be text")

    # PasswordHasher tự tạo salt ngẫu nhiên và trả PHC string.
    return password_hasher.hash(password)

def verify_password(password: str, stored_verifier: str):
    try:
        valid = password_hasher.verify(stored_verifier, password)
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False, None

    if not valid:
        return False, None

    upgraded_verifier = None
    if password_hasher.check_needs_rehash(stored_verifier):
        upgraded_verifier = password_hasher.hash(password)

    return True, upgraded_verifier
~~~

Ứng dụng gọi create_password_verifier() khi đăng ký hoặc đổi mật khẩu. Khi đăng nhập, gọi verify_password(); nếu trả về verifier mới, cập nhật bản ghi trong database sau khi xác thực thành công.

Ví dụ này không bao gồm rate limiting, transaction database, pepper, kiểm tra policy hoặc quản lý session. Không ghi đối số password hoặc PHC string vào log. Trong production, pin phiên bản thư viện, theo dõi advisory bảo mật và đặt giới hạn tài nguyên cho các lần KDF đồng thời.

## 9. Pepper: bí mật bổ sung ngoài cơ sở dữ liệu

### 9.1. Pepper khác salt

**Pepper** là bí mật phía máy chủ được dùng bổ sung trong quá trình tạo hoặc xác minh verifier. Khác với salt, pepper không được lưu trong cùng cơ sở dữ liệu tài khoản.

| Thuộc tính | Salt | Pepper |
|---|---|---|
| Có cần ngẫu nhiên? | Có, riêng cho mỗi verifier | Là secret key do hệ thống quản lý |
| Lưu ở đâu? | Cùng verifier | Secret manager, HSM hoặc cấu hình bí mật tách biệt |
| Có cần giữ bí mật? | Không | Có |
| Dùng chung giữa nhiều tài khoản? | Không | Có thể dùng chung theo phạm vi/key version |
| Vai trò | Chống precomputation và liên kết verifier giữa tài khoản | Thêm lớp bảo vệ nếu database bị lộ riêng lẻ |

### 9.2. Quản lý pepper

Pepper cần được quản lý như khóa bí mật:

- Không commit vào source code hoặc image.
- Không lưu cùng bảng người dùng.
- Hạn chế quyền truy cập qua secret manager/KMS/HSM.
- Có key identifier/version để hỗ trợ rotation.
- Không ghi pepper hoặc dữ liệu dẫn xuất nhạy cảm vào log.
- Có quy trình backup, phục hồi và thay khóa.

Không tự ghép pepper vào mật khẩu bằng một chuỗi tùy tiện rồi gọi KDF. Hãy dùng cơ chế pepper được tài liệu của thư viện hoặc thiết kế bảo mật đã được review hỗ trợ. Một cách xây dựng phổ biến là dùng HMAC với khóa pepper tách biệt trên kết quả KDF, nhưng phải thống nhất chính xác thứ tự, encoding, version và phép so sánh; không tự tạo biến thể riêng khi thư viện có giải pháp chuẩn.

### 9.3. Rotation và mất pepper

Nếu pepper được thay đổi, hệ thống phải còn khả năng xác minh verifier cũ trong thời gian chuyển tiếp. Có thể lưu key identifier và giữ key cũ trong secret manager cho tới khi các tài khoản được rehash sau lần đăng nhập thành công.

Nếu pepper bị mất mà không còn bản sao an toàn, hệ thống có thể không xác minh được các verifier phụ thuộc key đó. Khi pepper bị lộ, cần đánh giá phạm vi, xoay khóa theo kế hoạch và có thể buộc người dùng đặt lại mật khẩu. Pepper không thay thế salt hoặc password KDF.

## 10. Rehash khi tham số hoặc thuật toán thay đổi

### 10.1. Vì sao cần rehash?

Phần cứng nhanh hơn theo thời gian và hướng dẫn bảo mật có thể thay đổi. Một verifier tạo nhiều năm trước có thể dùng cost thấp hoặc thuật toán không còn được khuyến nghị.

Nếu thư viện cung cấp check_needs_rehash(), needsRehash() hoặc API tương đương, hãy dùng để xác định verifier cần nâng cấp.

### 10.2. Rehash khi đăng nhập thành công

Trong lần đăng nhập hợp lệ, máy chủ có mật khẩu người dùng vừa nhập ở dạng cần thiết để tính verifier mới. Có thể:

1. Xác minh bằng thuật toán và tham số cũ.
2. Nếu thành công, tạo salt mới và verifier bằng thuật toán/chi phí hiện hành.
3. Cập nhật verifier trong transaction.
4. Chỉ hoàn tất đăng nhập khi chính sách cập nhật credential đã được xử lý nhất quán.

Không thể chuyển một hash cũ sang Argon2id chỉ bằng cách lấy hash cũ làm đầu vào rồi gọi Argon2id nếu mục tiêu là xác minh mật khẩu gốc theo đúng semantics. Cách đúng là dùng mật khẩu vừa được xác minh để tạo verifier mới.

### 10.3. Migration từ hash nhanh

Nếu hệ thống cũ lưu SHA256(password) hoặc một hash nhanh có salt, không thể khôi phục mật khẩu gốc từ verifier để chuyển đổi hàng loạt. Các lựa chọn:

- Rehash mật khẩu gốc bằng KDF mới khi người dùng đăng nhập thành công.
- Buộc đặt lại mật khẩu cho các tài khoản không thể tiếp tục xác minh an toàn.
- Dùng giai đoạn chuyển tiếp có thời hạn, theo dõi số tài khoản còn dùng định dạng cũ và ngừng hỗ trợ sau deadline.

Không nên âm thầm coi hash cũ là mật khẩu mới để tạo verifier bọc bên ngoài, vì khi database mới bị lộ, hash cũ vẫn có thể trở thành một bí mật có thể bị đoán ngoại tuyến độc lập.

## 11. Password encoding, độ dài và Unicode

### 11.1. Xác định byte đầu vào

Password KDF nhận byte, còn giao diện người dùng thường cung cấp chuỗi Unicode. Ứng dụng cần quy định rõ:

- Chuỗi được encode thành UTF-8 hay encoding nào khác.
- Có chuẩn hóa Unicode hay không.
- Có phân biệt hoa/thường và khoảng trắng hay không.
- Giới hạn tối đa tính theo byte hay ký tự.
- Các client cũ được xử lý ra sao khi quy tắc thay đổi.

Nếu hai lần đăng nhập biến cùng một chuỗi hiển thị thành byte khác nhau, verifier sẽ khác. Không nên tự ý trim khoảng trắng, đổi chữ hoa/thường hoặc chuẩn hóa theo cách khác với lúc tạo verifier.

### 11.2. Unicode normalization

Hai chuỗi Unicode có thể hiển thị giống nhau nhưng dùng chuỗi code point khác nhau. Nếu sản phẩm chọn chuẩn hóa, phải dùng cùng một dạng chuẩn hóa trước khi KDF ở cả đăng ký, đăng nhập và đổi mật khẩu.

Thay đổi normalization sau khi đã có tài khoản có thể làm người dùng không đăng nhập được. Nếu cần đổi quy tắc, phải thiết kế migration/version rõ ràng và không áp dụng normalization mới chỉ ở một đường đi.

### 11.3. Giới hạn kích thước đầu vào

Giới hạn tối đa giúp tránh request khổng lồ tiêu tốn bộ nhớ hoặc thời gian. Nhưng giới hạn phải đủ lớn để hỗ trợ passphrase dài và password manager. Cần phân biệt giới hạn byte với giới hạn ký tự, xử lý UTF-8 hợp lệ và từ chối đầu vào quá dài một cách nhất quán.

Không cắt mật khẩu một cách âm thầm. Việc cắt có thể làm nhiều mật khẩu khác nhau trở thành cùng một chuỗi đầu vào và tạo lỗi tương thích.

## 12. Những lỗi thiết kế thường gặp

**Dùng SHA-256 một lần.** Hash nhanh cho phép thử đoán rất nhiều mật khẩu mỗi giây; hãy dùng password KDF chuyên dụng.

**Dùng cùng một salt cho mọi tài khoản.** Điều này cho phép chia sẻ kết quả tính trước giữa các tài khoản có cùng mật khẩu. Tạo salt ngẫu nhiên riêng cho từng verifier.

**Dùng username làm salt.** Username thường công khai, có thể thay đổi và không đảm bảo ngẫu nhiên. Salt cần được tạo bằng CSPRNG.

**Giữ salt bí mật thay cho pepper.** Salt được thiết kế để lưu cùng verifier. Nếu cần bí mật bổ sung, quản lý pepper riêng.

**Chọn cost quá thấp để đăng nhập nhanh.** Điều này làm giảm chi phí tấn công ngoại tuyến. Benchmark và cân bằng latency với bảo vệ.

**Chọn cost quá cao mà không đo concurrency.** Nhiều KDF chạy đồng thời có thể làm cạn RAM/CPU và tạo DoS.

**Tự viết thuật toán password hashing.** Sai sót trong thiết kế, encoding hoặc tham số có thể phá vỡ bảo đảm. Dùng thư viện chuyên dụng được duy trì.

**So sánh output bằng phép so sánh dừng sớm.** Dùng API verify hoặc constant-time comparison phù hợp.

**Không nâng cấp verifier cũ.** Lưu metadata và kiểm tra rehash sau lần đăng nhập thành công.

**Ghi mật khẩu vào log để debug.** Log, trace, crash report và analytics có thể tồn tại lâu và được nhiều hệ thống truy cập. Không ghi password, pepper hoặc secret.

**Cho phép tham số verifier tùy ý.** Giới hạn thuật toán, phiên bản và cost được chấp nhận để tránh dữ liệu bị sửa gây tiêu thụ tài nguyên bất thường.

## 13. Vận hành an toàn cho hệ thống xác thực

Một thiết kế lưu mật khẩu tốt cần kết hợp nhiều lớp:

- Dùng password KDF hiện đại và thư viện đã được kiểm chứng.
- Tạo salt ngẫu nhiên mới cho mỗi verifier.
- Chọn cost bằng benchmark trên môi trường triển khai.
- Giới hạn concurrency và rate limit để bảo vệ tài nguyên.
- Dùng MFA hoặc passkey khi phù hợp với yêu cầu sản phẩm.
- Trả lỗi đăng nhập chung để giảm dò tài khoản.
- Theo dõi tỷ lệ xác thực thất bại, latency KDF và tải RAM/CPU.
- Rehash dần verifier cũ và có kế hoạch loại bỏ thuật toán lỗi thời.
- Bảo vệ database, secret manager và quyền đọc verifier.
- Không log password, pepper hoặc token xác thực.
- Có quy trình reset mật khẩu, thu hồi session và phản ứng khi database/pepper bị lộ.

Password KDF chủ yếu bảo vệ verifier khi dữ liệu lưu trữ bị đánh cắp. Nó không bảo vệ người dùng khỏi phishing, malware trên thiết bị, keylogger, session theft hoặc endpoint bị kiểm soát. Vì vậy, xác thực cần được xem là một hệ thống gồm nhiều thành phần.

## 14. Ví dụ luồng dữ liệu từ đăng ký đến đăng nhập

    Đăng ký
    Password (UTF-8)
          |
          v
    Validate length / policy
          |
          v
    Password KDF + fresh random salt
          |
          v
    Encoded verifier + algorithm + cost
          |
          v
    Store in credential database

    Đăng nhập
    Password (UTF-8) -----> Load stored verifier
          |                         |
          +------------+------------+
                       v
              Verify with stored
              algorithm / salt / cost
                       |
                 +-----+-----+
                 |           |
               Invalid      Valid
                 |           |
             Reject       Check rehash
                             |
                      +------+------+
                      |             |
                    Needed        Current
                      |             |
                Create new       Keep verifier
                verifier         unchanged
                      |             |
                      +------+------+
                             |
                       Continue login
                       and session policy

Sơ đồ thể hiện hai thao tác khác nhau: tạo verifier mới khi đăng ký/đổi mật khẩu và xác minh verifier đã lưu khi đăng nhập. Tham số được lưu cùng verifier giúp máy chủ biết cách xác minh bản ghi cũ và quyết định có cần nâng cấp hay không.

## 15. Kết nối với nền tảng hệ thống máy tính

Lưu mật khẩu bằng password KDF kết nối nhiều lớp của hệ thống:

- **Biểu diễn dữ liệu:** mật khẩu Unicode cần encoding nhất quán thành byte; salt và output có định dạng lưu trữ rõ.
- **CPU và bộ nhớ:** Argon2id/scrypt dùng tài nguyên tính toán và bộ nhớ để tăng chi phí đoán mật khẩu.
- **Hệ điều hành:** CSPRNG của hệ điều hành cung cấp salt ngẫu nhiên; scheduler và giới hạn tài nguyên ảnh hưởng xử lý đăng nhập đồng thời.
- **Bộ nhớ và lưu trữ:** verifier nằm trong database; pepper cần ở secret manager/HSM tách biệt.
- **Mạng:** rate limit, TLS và chống dò tài khoản bảo vệ đường đăng nhập trực tuyến.
- **Bảo mật hệ thống:** MFA, quản lý session, reset mật khẩu, audit và quy trình ứng phó sự cố bổ sung cho password KDF.
- **Vòng đời phần mềm:** metadata thuật toán và tham số cho phép rehash dần khi tiêu chuẩn hoặc phần cứng thay đổi.

Khi thiết kế lưu mật khẩu, hãy xác định thuật toán và thư viện, cách tạo salt, tham số cost, encoding đầu vào, định dạng verifier, giới hạn tài nguyên, cách verify và kế hoạch rehash. Mật khẩu gốc không cần được lưu hoặc giải mã; hệ thống chỉ cần một verifier đủ mạnh để việc đoán ngoại tuyến trở nên tốn kém.

