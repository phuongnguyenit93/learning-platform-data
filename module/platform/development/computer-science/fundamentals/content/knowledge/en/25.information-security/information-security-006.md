# Mật khẩu, salt, hàm dẫn xuất khóa và quản lý bí mật

Giả sử nền tảng học tập lưu tài khoản của hàng chục nghìn học viên. Một ngày, cơ sở dữ liệu đăng nhập bị sao chép trái phép. Nếu bảng chứa mật khẩu ở dạng nguyên văn, kẻ có dữ liệu có thể đọc ngay những mật khẩu ấy và thử đăng nhập vào các dịch vụ khác nơi người dùng đã tái sử dụng mật khẩu. Nếu bảng chỉ chứa một **giá trị băm được tạo bằng thuật toán bảo vệ mật khẩu phù hợp**, người tấn công vẫn có thể thử đoán **ngoại tuyến**, nhưng mỗi lần thử phải trả chi phí tính toán đã được thiết kế để làm việc đó khó hơn. Để đạt kết quả này, không đủ chỉ gọi một hàm `hash` bất kỳ.

**Mật khẩu**, **salt**, **hàm dẫn xuất khóa từ mật khẩu (password-based KDF)** và **bí mật vận hành** là bốn khái niệm liên quan nhưng không thể đánh đồng. Mật khẩu là một yếu tố xác thực mà người dùng biết. Salt là giá trị riêng cho mỗi bản ghi hoặc lần dẫn xuất, thường **không cần giữ bí mật**. KDF là thuật toán biến đầu vào thành một giá trị dẫn xuất với chi phí tính toán và tham số rõ ràng. Bí mật vận hành có thể là **API key, token, khóa mã hóa, credential DB hoặc khóa ký**, và cần những quy trình cấp phát, lưu trữ, phân quyền, luân chuyển, thu hồi riêng.

Bài thuộc chương **An toàn thông tin** của học phần **COMPUTER_SCIENCE_FUNDAMENTALS**. Những nguyên tắc về byte, xác suất, thuật toán, độ phức tạp, giao diện hàm, lưu trữ bền vững, hệ điều hành, mạng và cơ sở dữ liệu được áp dụng vào tình huống thực tế: **đăng ký, đăng nhập, đặt lại mật khẩu, quản trị khóa và bí mật cho hệ thống học tập**. Các ID, token và địa chỉ xuất hiện trong ví dụ là dữ liệu giả định; không dùng mật khẩu hoặc khóa thật trong bài tập.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **mã hóa có thể giải mã**, **hàm băm mật mã**, **MAC** và **password hashing**.
2. Mô tả đúng rủi ro **đánh cắp bảng mật khẩu** và khác biệt giữa tấn công đoán ngoại tuyến với thử đăng nhập trực tuyến.
3. Giải thích tại sao mỗi mật khẩu phải có **salt riêng**, salt không phải khóa bí mật, và **pepper** là một lớp bảo vệ khác.
4. Hiểu vai trò của thuật toán **Argon2id, scrypt, PBKDF2 và bcrypt**, chi phí CPU/bộ nhớ, giới hạn và cách chọn tham số.
5. Phân biệt **password hashing để xác minh** với **KDF sinh khóa mã hóa** và **HKDF dành cho vật liệu khóa có entropy phù hợp**.
6. Thiết kế schema lưu **chuỗi băm có metadata thuật toán, tham số, salt và phiên bản**, không lưu mật khẩu nguyên văn.
7. Mô tả luồng đăng ký, xác minh đăng nhập, nâng cấp hash khi người dùng đăng nhập, đặt lại mật khẩu và xử lý retry.
8. Dùng **nguồn ngẫu nhiên mật mã** và thư viện đã kiểm chứng thay vì tự viết thuật toán băm mật khẩu.
9. Giải thích cách bảo vệ **API keys, database credentials, signing keys và encryption keys** bằng least privilege, secret manager, KMS/HSM và cơ chế quay vòng/thu hồi.
10. Phát hiện những rò rỉ bí mật qua log, source code, CI/CD, môi trường chạy, backup và quan sát hệ thống.
11. Phân tích các tình huống sự cố, thiết kế kiểm thử và lập bảng kiểm cho vòng đời mật khẩu/bí mật.

## 1. Mô hình đe dọa: ta cần bảo vệ trước điều gì?

Trước khi chọn thuật toán, cần xác định **tài sản**, **đối thủ**, **khả năng của đối thủ** và **hậu quả**.

| Tình huống | Đối thủ có gì? | Rủi ro trực tiếp | Lớp bảo vệ trọng tâm |
| --- | --- | --- | --- |
| Lộ bảng `users` | Hash, salt, metadata, email/ID | Đoán mật khẩu ngoại tuyến | Password KDF tốn chi phí, mật khẩu mạnh |
| Thử nhiều lần qua API | Endpoint đăng nhập công khai | Đoán mật khẩu, credential stuffing | Rate limit, giám sát, MFA/passkeys |
| Lộ source code | Repository hoặc package | Tìm API key, credential viết cứng | Không commit bí mật, secret scanning, thu hồi |
| Lộ biến môi trường/log | Thông tin runtime | Dùng token/credential còn hiệu lực | Giảm quyền, không log, bảo vệ runtime |
| Lộ một server ứng dụng | Quyền và bí mật của tiến trình | Dùng API key, truy cập DB, đánh cắp pepper | Isolation, least privilege, rotation, phát hiện |
| Mất ổ đĩa/backup | Dữ liệu lưu trữ, bản sao | Khôi phục hoặc giải mã nội dung nhạy cảm | Encryption at rest, quản lý khóa, backup policy |
| Lộ refresh/reset token | Token xác thực có thể sử dụng | Chiếm phiên hoặc đặt lại mật khẩu | Token ngẫu nhiên, hạn dùng, một lần, bảo vệ kênh |
| Bị phishing | Người dùng nhập credential cho trang giả | Chiếm tài khoản dù lưu hash tốt | Passkeys/chống phishing, MFA, giáo dục, phát hiện |

### 1.1. Hai tuyến tấn công không giống nhau

**Trực tuyến:** kẻ tấn công gửi yêu cầu tới API. Máy chủ kiểm soát số lần thử, IP/tài khoản, thời hạn, tín hiệu rủi ro và yêu cầu xác thực bổ sung. Chi phí thử nghiệm một mật khẩu phụ thuộc cả cơ chế phòng vệ phía server.

**Ngoại tuyến:** sau khi lấy được cơ sở dữ liệu có hash và salt, đối thủ có thể tự kiểm tra các ứng viên mật khẩu trên phần cứng họ kiểm soát, **không đi qua rate limit API**. Vì vậy, chỉ giới hạn đăng nhập không thay thế password hashing thích hợp.

### 1.2. Tài sản nào bị mất là thảm họa?

Một bản lưu **mật khẩu nguyên văn** làm lộ trực tiếp mật khẩu. Một bản lưu **hash chậm phù hợp** có thể vẫn bị bẻ nếu mật khẩu yếu và đối thủ có đủ nguồn lực. Một **signing key** bị lộ có thể cho phép tạo token/chữ ký giả theo phạm vi sử dụng. Một **API key** đang có quyền ghi điểm có thể gây ảnh hưởng khác hẳn khóa chỉ đọc thống kê.

Mức độ ưu tiên cần dựa vào **quyền của bí mật, khả năng tái sử dụng, vòng đời và phạm vi thiệt hại**, không phải chỉ độ dài chuỗi.

### 1.3. Lưu hash mật khẩu không bảo vệ mọi lớp

Nếu máy chủ đăng nhập bị chiếm ở thời điểm người dùng nhập mật khẩu, mã độc trong ứng dụng có thể thấy **mật khẩu trước khi băm**. Hashing đúng chủ yếu giảm tác hại khi **dữ liệu xác minh mật khẩu trong kho lưu trữ bị lộ**, không thay thế bảo mật ứng dụng, TLS hay kiểm soát quyền runtime.

## 2. Phân biệt mã hóa, băm, MAC và password hashing

| Cơ chế | Đầu vào chính | Có thể phục hồi đầu vào theo thiết kế? | Mục tiêu |
| --- | --- | --- | --- |
| **Encryption** | Plaintext + khóa | Có, bằng khóa giải mã tương ứng | Bí mật nội dung |
| **Cryptographic hash** | Thông điệp/byte | Không có phép đảo được thiết kế sẵn | Fingerprint/toàn vẹn theo ngữ cảnh |
| **HMAC/MAC** | Thông điệp + khóa bí mật | Không phải giải mã thông điệp | Kiểm chứng tính toàn vẹn/xác thực theo khóa |
| **Password hashing/KDF** | Mật khẩu + salt + tham số | Không giải ngược theo thiết kế; kiểm tra bằng thử ứng viên | Làm thử đoán mật khẩu tốn chi phí |

### 2.1. Không lưu mật khẩu bằng mã hóa có thể giải mã nếu chỉ cần xác minh

Nếu ứng dụng chỉ cần biết «mật khẩu nhập có đúng không?», nó không cần biết lại bản gốc. Một thiết kế lưu `Encrypt(password, key)` rồi giải mã khi đăng nhập đặt **toàn bộ mật khẩu của người dùng dưới nguy cơ bị lộ nếu khóa giải mã bị mất**.

Đối với mật khẩu xác thực người dùng, cách thông thường là **lưu password hash một chiều thích hợp**, sau đó chạy **verify** với mật khẩu ứng viên.

### 2.2. SHA-256 không sai, nhưng dùng một mình không phù hợp

```python
# KHÔNG dùng để lưu mật khẩu người dùng:
import hashlib

password = "example-only"
digest = hashlib.sha256(password.encode("utf-8")).hexdigest()
print(digest)
```

SHA-256 là hàm băm mật mã hữu ích cho nhiều mục tiêu. Nhưng nó **rất nhanh**, cho phép đối thủ kiểm tra số lượng lớn ứng viên nếu hash bị lộ. Việc đổi sang SHA-512 hoặc lặp vài lần tùy hứng cũng không thay thế một password KDF đã được thiết kế/đánh giá.

### 2.3. «Không đảo được» không có nghĩa không đoán được

Một kẻ có hash của mật khẩu `"123456"` không cần đảo SHA-256 theo một phép nghịch đảo toán học. Họ có thể thử ứng viên `"123456"`, băm nó rồi so sánh với hash. Đây là **password guessing**, và password hashing cố gắng khiến **mỗi phép thử tốn kém**.

### 2.4. Token ngẫu nhiên có thể cần cách lưu khác mật khẩu

Một **token ngẫu nhiên có entropy cao** dùng một lần không giống một mật khẩu do người dùng tự chọn. Server có thể lưu **digest mật mã** của token để so sánh khi nhận token, vì token khó bị đoán nếu được tạo đúng và đủ dài. Không tự áp cùng một cơ chế chi phí cao lên mọi vật liệu ngẫu nhiên nếu không cần; thiết kế phải xét **entropy và mô hình tấn công**.

## 3. Entropy mật khẩu, độ dài và khả năng đoán

**Entropy** dùng để diễn đạt mức độ bất định của một biến ngẫu nhiên dưới một mô hình xác suất. Với mật khẩu con người chọn, entropy thực tế phụ thuộc **cách người dùng chọn** chứ không thể suy ra chỉ từ số ký tự và số loại ký tự được cho phép.

### 3.1. Mô hình mật khẩu chọn đều ngẫu nhiên

Nếu một hệ sinh chuỗi dài `L` từ bảng ký tự có `A` lựa chọn độc lập, phân bố đều, không gian tìm kiếm có:

\[
N=A^L,\qquad H=\log_2(N)=L\log_2(A)\ \text{bit}.
\]

Ví dụ giả định dùng `A=10` chữ số, `L=6`: có `10^6` chuỗi. Nhưng một người dùng **không chọn ngẫu nhiên đều**; họ có thể dùng ngày sinh hoặc dãy số phổ biến, làm chiến lược đoán hiệu quả hơn nhiều.

### 3.2. Mật khẩu dài và ngẫu nhiên thường hữu ích

Một cụm từ mật khẩu dài được tạo/chọn sao cho khó đoán có thể tốt hơn chuỗi ngắn với quy tắc thay ký tự dễ dự đoán. Password manager giúp sinh và lưu mật khẩu dài, độc lập cho từng dịch vụ.

### 3.3. KDF không tạo thêm entropy cho mật khẩu yếu

Nếu mật khẩu chỉ thuộc một danh sách nhỏ các ứng viên dễ đoán, hàm dẫn xuất khóa không biến nó thành **một bí mật bất khả đoán về bản chất**. Nó **tăng chi phí thử từng ứng viên**, không làm phân bố đầu vào trở nên ngẫu nhiên hơn.

### 3.4. Tái sử dụng mật khẩu là rủi ro độc lập

Ngay cả khi dịch vụ A lưu mật khẩu bằng KDF đúng, nếu người dùng đã dùng cùng mật khẩu ở dịch vụ B bị lộ plaintext, kẻ tấn công có thể thử trực tuyến ở A. Cần phối hợp **mật khẩu độc nhất, giám sát đăng nhập, MFA/passkeys và phát hiện credential stuffing**.

## 4. Salt: giá trị riêng để làm gì?

**Salt** là giá trị được kết hợp với mật khẩu trong password KDF. Salt nên **khác nhau giữa các bản ghi mật khẩu/lần tạo hash** và thường được sinh bằng **CSPRNG** với độ dài phù hợp theo thuật toán/thư viện.

### 4.1. Cùng mật khẩu, salt khác, hash khác

```text
User A: password="secret-example" + salt_A → KDF → digest_A
User B: password="secret-example" + salt_B → KDF → digest_B

salt_A ≠ salt_B
→ digest_A và digest_B thường khác nhau theo thiết kế.
```

Vì vậy một đối thủ lấy bảng không thể chỉ so sánh hai digest rồi kết luận chắc chắn **hai người cùng mật khẩu** trong mô hình salt riêng phù hợp.

### 4.2. Salt chống những kỹ thuật tiền tính toán dùng chung

Nếu toàn bộ hệ dùng một hàm băm nhanh **không salt**, kẻ tấn công có thể tái sử dụng những bảng băm dựng trước cho nhiều người/bản ghi. Salt riêng làm cho mỗi bản ghi có **không gian thử nghiệm theo salt riêng**, ngăn tái sử dụng trực tiếp một bảng tiền tính toán chung theo cùng cách.

Salt **không làm mật khẩu yếu trở thành mạnh**; vẫn có thể đoán một mật khẩu yếu bằng cách thử ứng viên với salt **đã biết**.

### 4.3. Salt có cần giữ bí mật?

**Không**. Salt thường được lưu **cùng chuỗi hash** trong database. Bảo mật của password KDF không được dựa vào việc kẻ tấn công không nhìn thấy salt.

Đừng đánh đồng salt với **pepper**, vốn là thành phần bí mật nếu dùng.

### 4.4. Salt phải duy nhất nhưng không cần «gắn danh tính»

Một số người lấy `email` hoặc `user_id` làm salt. Việc này có thể tạo giá trị khác giữa user, nhưng **không phải lựa chọn tốt như salt ngẫu nhiên**: dễ dự đoán, phụ thuộc cách đổi định danh, có thể tái sử dụng giữa hệ thống và tăng rủi ro thiết kế sai.

Với password hashing, để thư viện sinh **salt ngẫu nhiên cho từng lần tạo hash** là cách đơn giản và đáng tin.

### 4.5. Bao nhiêu byte salt?

Không có một con số cố định cho mọi thuật toán/phiên bản, nhưng **ít nhất 128 bit (16 byte) salt ngẫu nhiên** là một kích thước thường phù hợp cho các password KDF hiện đại và thư viện liên quan. Nên dùng kích thước mặc định được khuyến nghị bởi thư viện đã chọn và kiểm tra thuật toán cụ thể, thay vì tự cắt ngắn salt để tiết kiệm vài byte.

### 4.6. Python: tạo salt bằng nguồn ngẫu nhiên mật mã

```python
import secrets

salt = secrets.token_bytes(16)
print("Salt size:", len(salt))  # 16
```

Không dùng `random.random()`, thời gian hiện tại, PID hoặc bộ sinh số giả ngẫu nhiên dùng cho mô phỏng để tạo salt, token đặt lại mật khẩu hay khóa. Trong Python, `secrets` được thiết kế cho các tình huống bảo mật cần số ngẫu nhiên khó dự đoán.

## 5. Pepper: một bí mật bổ sung, không phải salt

**Pepper** là một giá trị bí mật phía máy chủ được kết hợp vào quá trình bảo vệ mật khẩu, thường nằm **ngoài cơ sở dữ liệu lưu hash**.

### 5.1. So sánh

| Thuộc tính | Salt | Pepper |
| --- | --- | --- |
| Bí mật? | Không cần | Có |
| Mỗi user riêng? | Thường mỗi password hash có salt riêng | Có thể chia sẻ theo ứng dụng/vùng/quy tắc |
| Nơi lưu | Cùng hash/metadata | Secret manager, KMS/HSM hoặc nơi bảo vệ phù hợp |
| Mục đích | Ngăn dùng chung bảng đoán/đối chiếu hash trực tiếp | Tạo lớp bảo vệ thêm nếu chỉ DB bị lộ |
| Khi mất | Vẫn xác minh được nếu salt còn lưu | Có thể không xác minh được hash phụ thuộc pepper |
| Khi lộ | Thường không đổi đánh giá bảo mật | Cần kế hoạch ứng phó/rotation riêng |

### 5.2. Pepper không thay thế KDF mạnh

Nếu dùng SHA-256 rất nhanh và thêm một pepper chung, việc lấy được cả DB lẫn pepper có thể làm toàn bộ mật khẩu dễ bị thử với tốc độ cao. Pepper là **defense in depth**, không phải lý do bỏ Argon2id/scrypt/PBKDF2 được cấu hình đúng.

### 5.3. Vị trí kết hợp phải được thiết kế rõ

Pepper có thể được dùng qua các cấu trúc mật mã đã được đánh giá, ví dụ **HMAC** quanh một giá trị dẫn xuất đã được tạo bằng password KDF, với khóa bí mật đặt bên ngoài DB. Tuy nhiên cách ghép các thuật toán phải phù hợp đặc tả và có cơ chế **nhận diện phiên bản pepper**, không tự nối chuỗi `password + pepper` với các quy tắc byte nhập nhằng rồi hy vọng an toàn.

### 5.4. Đánh đổi vận hành

Nếu mất pepper mà không có bản sao dự phòng an toàn, những mật khẩu liên quan có thể **không còn xác minh được**, buộc người dùng đặt lại. Nếu pepper bị lộ, không có cách «tính lại mọi hash» từ hash cũ để thay pepper **mà không có mật khẩu đầu vào**, trừ khi thiết kế lớp bảo vệ cho phép chuyển đổi có kiểm soát. Cần mô hình hóa rotation ngay từ đầu.

### 5.5. Khi nào chưa cần pepper?

Một hệ thống có password KDF mạnh, cấu hình đúng và quản lý mật khẩu chuẩn có thể **không triển khai pepper** nếu chi phí lưu trữ, backup, rotation và độ phức tạp vận hành lớn hơn lợi ích theo mô hình đe dọa. Không nên thêm pepper «cho an toàn» mà để giá trị đó trong chính bảng DB hoặc commit vào repository.

## 6. Tại sao password KDF phải tốn công?

Một hàm băm nhanh tối ưu cho checksum/digest; một **password KDF** cố ý áp **work factor** để tăng chi phí cho mỗi phép thử mật khẩu.

### 6.1. Chi phí tính toán có chủ ý

Giả sử (chỉ để suy luận) một attacker thử được `g` ứng viên/giây với một cơ chế. Thời gian thử khoảng `n` ứng viên là:

\[
T\approx\frac{n}{g}.
\]

Nếu mỗi ứng viên cần thêm CPU và bộ nhớ, `g` có thể giảm trên một cấu hình tấn công. Tuy nhiên hiệu quả phụ thuộc thuật toán, phần cứng, chi phí song song, entropy mật khẩu và cấu hình tham số. **Không đưa ra lời hứa mật khẩu sẽ an toàn trong đúng N năm** chỉ từ một phép tính đơn giản.

### 6.2. CPU-hard và memory-hard

- **PBKDF2** dùng nhiều vòng HMAC và có chi phí CPU chủ đạo trong nhiều mô hình.
- **scrypt** tăng chi phí bộ nhớ và tính toán theo các tham số.
- **Argon2id** là thuật toán dẫn xuất mật khẩu chú ý tới chi phí bộ nhớ, thời gian và parallelism.

Thuật toán **memory-hard** được thiết kế để làm việc thử nhiều ứng viên song song khó được tối ưu chỉ bằng phần cứng tính toán mạnh mà không có đủ bộ nhớ/băng thông. Không nên hiểu nó là miễn nhiễm GPU/ASIC hay bảo đảm chống mọi khả năng tấn công.

### 6.3. Chi phí phòng thủ cũng tăng

Một máy chủ đăng nhập phải tính KDF cho mỗi lần kiểm tra. Nếu đặt tham số quá nặng:

- Đăng nhập hợp lệ trở nên chậm.
- Nhiều yêu cầu đồng thời có thể chiếm CPU/RAM.
- Kẻ tấn công có thể gây **DoS bằng các lượt đăng nhập** ngay cả khi không đoán được mật khẩu.

Chọn tham số là **đánh đổi giữa chi phí đoán ngoại tuyến và tài nguyên/độ trễ/khả năng chịu tải của hệ thống**, kèm rate limiting và giới hạn concurrency.

## 7. Bảo vệ mật khẩu bằng thuật toán phù hợp

| Thuật toán | Đặc tính chính | Khi cân nhắc | Điều cần nhớ |
| --- | --- | --- | --- |
| **Argon2id** | Điều chỉnh memory, time và parallelism; mô hình memory-hard | Thường là lựa chọn tốt cho hệ mới khi có thư viện phù hợp | Đọc tham số, kiểm tra môi trường, lưu encoded hash |
| **scrypt** | CPU + bộ nhớ, các tham số `N, r, p` | Khi muốn memory-hard và API hỗ trợ | Bộ nhớ và concurrency có thể rất đáng kể |
| **PBKDF2-HMAC** | Nhiều vòng PRF/HMAC, phổ biến và có triển khai rộng | Khi môi trường/compliance yêu cầu hoặc không có KDF memory-hard phù hợp | Số vòng phải theo policy hiện hành, không dùng vài trăm vòng |
| **bcrypt** | Password hashing lâu đời với cost factor | Hệ hiện có hoặc trường hợp tương thích | Giới hạn xử lý input dài/byte và phiên bản thư viện |
| **MD5/SHA-1/SHA-256 thuần** | Hàm băm chung, rất nhanh | Không dùng đơn độc để lưu mật khẩu | Hash nhanh cho phép đoán ngoại tuyến hiệu quả |

### 7.1. Ưu tiên thuật toán đã được nghiên cứu

Đừng tự tạo một «thuật toán băm mạnh» bằng `SHA256(SHA256(password + salt))`, cộng thêm 100 phép XOR, hoặc nén/đảo byte. Cấu trúc mật mã an toàn phải có **mô hình đe dọa, phân tích và kiểm chứng rộng**, không suy ra từ code trông phức tạp.

### 7.2. Chọn chính sách tham số theo thời gian

Không có một bộ tham số **bất biến cho mọi năm, mọi thiết bị và mọi dịch vụ**. Nên tham khảo các khuyến nghị bảo mật được cập nhật, đo trên hardware của dịch vụ, chọn giới hạn p95/p99 hợp lý và lưu tham số với từng hash để có thể nâng cấp.

### 7.3. Phân biệt cấu hình mặc định và cam kết sản phẩm

Một thư viện có thể thay default parameter qua phiên bản. Nếu hệ thống cần tái lập kết quả/điều kiện bảo mật, phải lưu **thuật toán và tham số trong encoded hash**; không trông chờ rằng mọi lần verify sẽ dùng «default hiện tại».

### 7.4. Không chỉ chạy thử trên laptop của lập trình viên

Mức RAM và CPU của máy phát triển có thể khác đáng kể pod/container sản xuất. Đánh giá KDF cần tính **số lượt xác minh đồng thời**, peak login, thăm dò tài khoản, retry và memory limit của runtime.

## 8. Argon2id: bộ nhớ, thời gian và parallelism

**Argon2id** kết hợp đặc tính truy cập bộ nhớ nhằm giảm các điểm yếu của cách xây dựng chỉ dựa trên truy cập phụ thuộc dữ liệu hoặc độc lập dữ liệu, theo cấu trúc của thuật toán. Trong những môi trường có thư viện được duy trì và khả năng vận hành phù hợp, nó thường là lựa chọn ưu tiên cho password hashing mới.

### 8.1. Các tham số quan trọng

- **Memory cost:** lượng bộ nhớ làm việc được yêu cầu, theo đơn vị mà thư viện/định dạng định nghĩa (nhiều API dùng KiB).
- **Time cost:** số lượt/pha xử lý theo thuật toán, không đơn thuần là số mili giây tuyệt đối.
- **Parallelism:** mức song song/lanes; tác động tới cách dùng tài nguyên.
- **Salt:** giá trị riêng cho mỗi lần hash.
- **Output length:** độ dài giá trị dẫn xuất theo nhu cầu/định dạng.
- **Algorithm version:** để xác minh đúng và hỗ trợ nâng cấp.

### 8.2. Ví dụ dạng chuỗi được mã hóa

```text
$argon2id$v=19$m=65536,t=3,p=1$<salt_encoded>$<hash_encoded>
```

Đây là **mẫu cấu trúc minh họa**, không phải giá trị hash hợp lệ để xác minh. Những con số trong chuỗi chỉ minh họa cách biểu diễn tham số; **không phải khuyến nghị cấu hình production phổ quát**.

### 8.3. Lưu metadata với hash

Một encoded hash theo định dạng phù hợp thường chứa **loại thuật toán, version, tham số, salt và digest**. Điều này cho phép thư viện verify một bản ghi được tạo trong quá khứ ngay cả khi chính sách cho đăng ký mới đã đổi.

### 8.4. Đừng tự viết lõi Argon2

Một triển khai Argon2id đúng bao gồm xử lý byte, cấu trúc khối bộ nhớ, hàm nén, truy cập bộ nhớ và các quy tắc version. Bài này sử dụng **API của thư viện**; không triển khai thuật toán mật mã từ đầu.

## 9. scrypt: dẫn xuất khóa với chi phí bộ nhớ

**scrypt** là password-based KDF được thiết kế để gây tốn kém tài nguyên bộ nhớ cho việc thử nhiều ứng viên, với các tham số điều chỉnh.

### 9.1. Các tham số phổ biến

- `N` hoặc `n`: tham số chi phí, thường là **lũy thừa của hai lớn hơn 1** theo API.
- `r`: tham số kích thước khối/cost.
- `p`: tham số song song.
- `dklen`: số byte đầu ra.
- `salt`: giá trị riêng để không dùng lại một cấu hình đầu vào giống hệt.

### 9.2. Ước lượng bộ nhớ là quan trọng

Với cách diễn giải phổ biến của scrypt, bộ nhớ làm việc chính có thể xấp xỉ:

\[
M \approx 128 \cdot r \cdot N\ \text{byte},
\]

chưa kể cấu trúc phụ và các chi phí triển khai/parallelism khác.

Nếu `N=2^{14}` và `r=8` thì phần bộ nhớ chính xấp xỉ **16 MiB** cho một lần dẫn xuất theo mô hình này. 100 lần xác minh chạy song song có thể gây áp lực RAM đáng kể, nên cần đặt **giới hạn concurrency và cấu hình thực tế**.

### 9.3. Không đọc một tham số riêng lẻ để đánh giá

`N` cao nhưng `r`, `p` hoặc giới hạn bộ nhớ đặt không phù hợp có thể dẫn tới hiệu năng/bảo mật khác kỳ vọng. Cần xem **toàn bộ bộ tham số, phần cứng và thư viện**.

### 9.4. scrypt không thể cứu mật khẩu dễ đoán tuyệt đối

Nếu mật khẩu là chuỗi trong bộ từ điển phổ biến, đối thủ vẫn có thể thử dần. scrypt làm từng phép thử tốn tài nguyên hơn so với hash nhanh, không làm danh sách mật khẩu phổ biến biến mất.

## 10. PBKDF2: nhiều vòng HMAC và phạm vi sử dụng

**Password-Based Key Derivation Function 2 (PBKDF2)** dùng một **pseudorandom function**, thường triển khai bằng HMAC, lặp nhiều lần với salt để dẫn xuất byte.

### 10.1. Ví dụ Python với thư viện chuẩn

```python
import hashlib
import secrets

salt = secrets.token_bytes(16)
password = "demo-only-not-a-real-password".encode("utf-8")

# Số vòng chỉ minh họa cách truyền tham số;
# chọn số vòng production theo chính sách hiện hành và benchmark.
iterations = 600_000
derived = hashlib.pbkdf2_hmac(
    "sha256",
    password,
    salt,
    iterations,
    dklen=32,
)
print(len(derived))  # 32
```

Đầu ra phụ thuộc **mật khẩu, salt, PRF, iterations và độ dài đầu ra**. Để xác minh sau này, phải lưu đủ tham số và salt; không giả định mã nguồn tương lai dùng cùng giá trị mặc định.

### 10.2. Tại sao tăng số vòng?

Số vòng cao làm cả người dùng hợp lệ và kẻ thử đoán tốn thêm CPU. Với môi trường yêu cầu PBKDF2 do khả năng tương thích/compliance, cần cập nhật chính sách số vòng định kỳ dựa trên hướng dẫn hiện hành. **Con số 600.000 trong ví dụ không phải cấu hình tự động đúng cho mọi deployment.**

### 10.3. PBKDF2 và memory-hard KDF

PBKDF2 thường có footprint bộ nhớ nhỏ hơn các cấu hình Argon2id/scrypt memory-hard. Điều này dễ hỗ trợ trong một số môi trường, nhưng có thể cho đối thủ tối ưu thử ứng viên trên phần cứng song song theo những cách khác.

### 10.4. HMAC là thành phần, không phải «mật khẩu = MAC»

HMAC là một primitive mật mã sử dụng **khóa** để tạo mã xác thực thông điệp. PBKDF2 dùng HMAC trong một cấu trúc lặp được định nghĩa. **HMAC một lần trên mật khẩu** không tự tương đương một password KDF với chi phí được điều chỉnh.

## 11. bcrypt và những giới hạn về đầu vào

**bcrypt** là thuật toán password hashing có cost factor, đã được dùng nhiều năm. Những hệ cũ có thể lưu bcrypt và vẫn cần **xác minh an toàn, nâng cấp tham số hoặc chuyển sang thuật toán mới**.

### 11.1. Giới hạn 72 byte trong nhiều triển khai

Nhiều triển khai bcrypt truyền thống xử lý **tối đa 72 byte đầu vào**; phần vượt có thể bị bỏ qua hoặc bị thư viện từ chối tùy phiên bản. Với Unicode, **72 byte không phải 72 ký tự** vì một ký tự UTF-8 có thể dùng nhiều byte.

Không được tự cắt mật khẩu người dùng ở byte 72 rồi coi đó là một quy tắc vô hại. Nó có thể làm **hai mật khẩu khác nhau được xác minh như nhau** nếu phần khác biệt nằm sau giới hạn.

### 11.2. Bcrypt có nhiều biến thể/version marker

Chuỗi bcrypt truyền thống có những prefix phản ánh phiên bản/biến thể, salt và cost. Trình xác minh cần nhận diện đúng dữ liệu cũ; không nên thay prefix trong DB bằng thao tác chuỗi thủ công để «chuyển» thuật toán.

### 11.3. Tránh tự prehash một cách thiếu đặc tả

Một số hệ di trú cân nhắc prehash cho mật khẩu dài trước khi đưa vào bcrypt. **Không nên tùy tiện truyền digest dạng nhị phân hoặc tự cắt/ghép**, vì các byte đặc biệt, quy ước null-termination và phiên bản thư viện có thể tạo lỗi. Nếu cần xử lý legacy bcrypt có tiền xử lý, phải có **định dạng và đặc tả đã được kiểm chứng**, cùng test vectors tương thích.

### 11.4. Khi di trú khỏi bcrypt

Giữ khả năng verify bản ghi bcrypt cũ theo định dạng của chúng. Sau khi người dùng đăng nhập thành công, **rehash mật khẩu nguyên văn vừa được cung cấp** bằng thuật toán mới và cập nhật theo cơ chế tránh ghi đè đồng thời. Không thể tự «chuyển bcrypt hash thành Argon2id hash của cùng mật khẩu» khi không biết mật khẩu gốc.

## 12. Dẫn xuất khóa để mã hóa khác xác minh mật khẩu

Một KDF có thể được dùng để dẫn xuất khóa mã hóa từ **mật khẩu người dùng**, ví dụ mã hóa một tệp cá nhân mà người dùng tự giải mã. Nhưng phải phân biệt hai mục tiêu:

| Mục đích | Dữ liệu cần lưu/giữ | Hành vi khi người dùng quên mật khẩu |
| --- | --- | --- |
| **Xác minh đăng nhập** | Password hash + salt + thuật toán/tham số | Reset mật khẩu, không cần phục hồi plaintext cũ |
| **Dẫn xuất khóa mở tệp từ passphrase** | Salt, tham số KDF, ciphertext + nonce/tag | Nếu không có khóa khôi phục, reset passphrase có thể **không giải mã được dữ liệu cũ** |
| **Dẫn xuất nhiều khóa từ master key có entropy cao** | Master key an toàn + context/info | Có chính sách phân phối/rotation cho khóa gốc |

### 12.1. Mã hóa xác thực cần thêm cấu trúc

Nếu dùng KDF tạo khóa cho **authenticated encryption** (ví dụ một hệ AEAD phù hợp), ngoài salt và tham số KDF, ứng dụng phải xử lý **nonce/IV, tag xác thực, phiên bản thuật toán và định dạng ciphertext** theo thư viện. **Không được coi KDF chính là thuật toán mã hóa**.

### 12.2. HKDF không thay password KDF

**HKDF** là cơ chế extract-and-expand dựa trên HMAC, rất hữu ích để dẫn xuất các khóa con từ **vật liệu khóa đầu vào có entropy phù hợp** với các nhãn ngữ cảnh (*context separation*).

Nếu người dùng gõ `"matkhau123"`, không nên chỉ chạy HKDF trực tiếp rồi coi đó là một cách lưu mật khẩu an toàn. **HKDF không được thiết kế làm việc tốn chi phí để chống đoán mật khẩu yếu** như Argon2id/scrypt/PBKDF2.

### 12.3. Domain separation

Từ một master key có entropy cao, nếu cần các khóa con cho nhiều mục đích, cần làm rõ **ngữ cảnh riêng**:

```text
master key
   ├─ KDF(info="encrypt-course-attachments") → key A
   ├─ KDF(info="sign-internal-messages")      → key B
   └─ KDF(info="encrypt-backups")             → key C
```

Các nhãn `info` chỉ là ví dụ khái niệm; trong hệ thực, cần **đặc tả thuật toán và key usage**, không tự thay một khóa cho mọi primitive có yêu cầu khác nhau.

### 12.4. Không phải khóa nào cũng sinh từ password

Khóa AES, khóa cho HMAC hoặc token phiên thường nên được sinh **ngẫu nhiên đủ entropy** từ CSPRNG nếu không có yêu cầu dẫn xuất từ một master key/passphrase. Tránh dùng ngày giờ, user ID, email, mật khẩu mặc định hay thông tin có thể đoán làm khóa.

## 13. Chuỗi lưu hash: định dạng, tham số và metadata

Một ứng dụng không chỉ cần lưu `digest`. Nó còn cần biết **cách tái tạo phép xác minh**.

### 13.1. Dạng bản ghi hợp lý

```text
algorithm/version: Argon2id
memory/time/parallelism: các tham số lúc tạo hash
salt: riêng cho bản ghi
derived hash: kết quả đã mã hóa
password_updated_at: thời điểm đổi mật khẩu
pepper_id: tham chiếu phiên bản nếu có pepper
```

Phần thuật toán, tham số, salt và digest có thể được gói vào **một encoded hash string** theo định dạng của thư viện. Không nhất thiết phải tách thành từng cột nếu thư viện đã có định dạng tự mô tả ổn định.

### 13.2. Ví dụ schema tài khoản

```sql
CREATE TABLE account_credentials (
    account_id BIGINT PRIMARY KEY,
    password_hash TEXT NOT NULL,
    password_changed_at TIMESTAMPTZ NOT NULL,
    credential_version BIGINT NOT NULL DEFAULT 1
);
```

Không có cột `plaintext_password` hay `reversible_password`. `password_hash` phải đủ dài để lưu **encoded hash** có tham số và salt.

### 13.3. Bảo vệ cả bảng hash

Dù password hash được thiết kế để giảm nguy cơ khi bị lộ, bảng credential vẫn là **dữ liệu nhạy cảm**. Cần giới hạn quyền đọc, tránh đưa vào logs/analytics/exports, bảo vệ backups và giám sát truy cập. Hash bị lộ **vẫn có giá trị** đối với tấn công đoán ngoại tuyến.

### 13.4. Đừng đặt password hash trong JWT hoặc response API

Password hash không phục vụ trải nghiệm người dùng và không nên trả tới client. Ngay cả khi xem digest là «không giải được», nó vẫn cung cấp dữ liệu cho thử mật khẩu và có thể tiết lộ trạng thái đổi mật khẩu/thuật toán.

### 13.5. Lưu tham số giúp nâng cấp qua thời gian

Nếu tài khoản A có hash tạo 2024 bằng bộ tham số cũ và tài khoản B tạo 2026 bằng bộ tham số mới, hệ thống có thể nhận diện thuật toán/tham số của từng bản ghi và **verify đúng**, sau đó nâng cấp A khi có mật khẩu từ lần đăng nhập thành công.

## 14. Luồng đăng ký: tạo hash đúng nơi

Một luồng đăng ký tài khoản đơn giản:

```mermaid
sequenceDiagram
    participant U as Người đăng ký
    participant API as API qua TLS
    participant PW as Password service
    participant DB as Credential DB
    U->>API: Đăng ký với password
    API->>API: Kiểm tra chính sách, rate limit
    API->>PW: Hash password với salt riêng và policy KDF
    PW-->>API: Encoded password hash
    API->>DB: Transaction tạo account + password_hash
    DB-->>API: Commit hoặc lỗi duy nhất
    API-->>U: Trạng thái đăng ký theo hợp đồng
```

### 14.1. Mật khẩu plaintext tồn tại tạm thời ở đâu?

Tại thời điểm đăng ký, API/server xác minh bắt buộc **nhận một biểu diễn mật khẩu** để tạo hash. Điều này đòi hỏi bảo vệ kênh TLS, tránh logging body, giới hạn quyền debug/dump, và giảm thời gian tồn tại những bản sao không cần thiết trong bộ nhớ theo khả năng nền tảng.

Không hứa có thể «xóa sạch hoàn toàn password string khỏi RAM» trong mọi runtime garbage-collected: việc kiểm soát bản sao trong bộ nhớ có giới hạn.

### 14.2. Kiểm tra chính sách trước khi hash

Ứng dụng nên kiểm tra **độ dài hợp lệ và giới hạn kích thước đầu vào** trước khi chạy KDF nặng, để tránh một request chứa hàng trăm MB dữ liệu gây cạn tài nguyên. Chính sách độ dài phải minh bạch, không lặng lẽ truncate.

### 14.3. Tài khoản trùng và transaction

Nếu hai request đăng ký cùng một email/username, ràng buộc unique ở DB và xử lý giao dịch quyết định kết quả cuối. Không chỉ kiểm tra bằng `SELECT exists` rồi giả định không có đăng ký cạnh tranh xảy ra giữa check và insert.

### 14.4. Không trả hash qua network

Response đăng ký chỉ cần thông tin trạng thái/account phù hợp; không bao gồm encoded password hash, salt không cần thiết, pepper hoặc dữ liệu debug.

## 15. Luồng đăng nhập: xác minh thay vì giải mã

Một đăng nhập cơ bản:

```mermaid
sequenceDiagram
    participant U as Client
    participant API as Auth API
    participant DB as Credential DB
    participant KDF as Password verifier
    U->>API: Username + password qua TLS
    API->>DB: Lấy encoded password hash theo account
    DB-->>API: Hash + metadata (nếu có)
    API->>KDF: Verify ứng viên với hash đã lưu
    KDF-->>API: match hoặc mismatch/error
    API->>API: Policy rủi ro, MFA/passkey nếu yêu cầu
    API-->>U: Kết quả chung + phiên xác thực nếu thành công
```

### 15.1. So sánh bằng thư viện

Thư viện Argon2id/scrypt/bcrypt phù hợp thường cung cấp API `verify`. Nó đọc **salt và tham số trong bản ghi**, tạo kết quả kiểm tra và thực hiện so sánh theo cách được thiết kế.

Không tự so sánh những digest bí mật bằng một hàm chuỗi có thể dừng sớm ở byte đầu tiên khác nhau nếu có nguy cơ lộ thời gian; dùng API thư viện hoặc phép so sánh hằng thời gian phù hợp với **hai byte strings có định dạng/độ dài đã kiểm soát**.

### 15.2. Xử lý user không tồn tại

Nếu API trả ngay lập tức cho email không tồn tại nhưng chạy KDF nặng cho email có tồn tại, chênh lệch thời gian có thể hỗ trợ **user enumeration**. Có thể cân nhắc **dummy hash verification**, thời gian xử lý nhất quán hợp lý, thông báo lỗi chung và rate limit.

Tuy nhiên, một dummy KDF không tự xóa hết side channels, và KDF nặng phải được giới hạn để tránh DoS. Thiết kế cần đo thực tế, không tuyên bố mọi đường lỗi có thể đạt thời gian tuyệt đối bằng nhau trên mạng.

Truy vấn account theo username/email còn phải dùng **parameterized queries** và kiểm tra quyền dữ liệu theo thiết kế, tránh biến đầu vào người dùng thành cấu trúc SQL gây **SQL injection**. Mã hóa hash đúng không bảo vệ được một truy vấn DB xây bằng nối chuỗi không an toàn.

### 15.3. Không trả «email đúng nhưng password sai» cho người lạ

Một thông báo như **«Thông tin đăng nhập không hợp lệ»** có thể giảm rò rỉ trạng thái tài khoản so với hai lỗi phân biệt. Vẫn cần xử lý UX hợp lý cho người dùng hợp pháp, bảo vệ flow reset và theo dõi abuse.

### 15.4. Đăng nhập thành công còn phụ thuộc nhiều điều kiện

Password đúng chưa chắc đủ: account có thể bị khóa, chưa xác minh, cần MFA, đang bị thu hồi phiên, hoặc phải hoàn tất quy trình rủi ro khác. Không cấp quyền chỉ vì KDF trả `match=true` nếu **policy tài khoản** còn điều kiện.

### 15.5. Xác minh mật khẩu không phải xác minh token phiên

Sau khi xác thực, hệ thống thường cấp **session/token** để người dùng không phải gửi lại mật khẩu ở mỗi request. Token có yêu cầu **entropy, chữ ký/khóa, thời hạn, cookie, revocation và replay protection** riêng; không sử dụng nguyên password hash làm access token.

## 16. Ví dụ Python: Argon2id với thư viện chuyên dụng

Ví dụ sau dùng thư viện Python **`argon2-cffi`** (cần được cài từ nguồn đáng tin và quản lý phiên bản). Nó trình bày **cách gọi API**, không phải một auth server production đầy đủ.

```python
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError


# PasswordHasher mặc định dùng Argon2id trong các phiên bản hiện đại;
# trong hệ thực hãy xác nhận rõ loại thuật toán và policy tham số
# của phiên bản thư viện được triển khai.
hasher = PasswordHasher()

password = "example-only-long-password"
encoded_hash = hasher.hash(password)

# Lưu encoded_hash vào cột password_hash (không in ra log sản xuất).
assert hasher.verify(encoded_hash, password)

try:
    hasher.verify(encoded_hash, "an-incorrect-password")
except VerifyMismatchError:
    print("Thông tin đăng nhập không hợp lệ")

# Sau khi verify thành công, kiểm tra có nên nâng cấp tham số hay không.
if hasher.check_needs_rehash(encoded_hash):
    upgraded_hash = hasher.hash(password)
    # Cập nhật có điều kiện trong DB để tránh ghi đè một đổi mật khẩu
    # xảy ra đồng thời; không dùng thao tác cập nhật vô điều kiện.
```

### 16.1. Thư viện lo phần salt và encoded hash

Một password-hashing library tốt thường **tự tạo salt ngẫu nhiên**, mã hóa tham số/algorithm version vào hash và cung cấp verify. Với API như vậy, lập trình viên không phải tự ghép `salt + password`, tự format digest hay tự quyết định so sánh từng byte.

### 16.2. Sai mật khẩu khác hash bị lỗi định dạng

Ngoài `VerifyMismatchError`, thư viện có thể báo lỗi cho **hash không hợp lệ, tham số lỗi, thiếu bộ nhớ, hoặc dữ liệu lưu hỏng**. Trong ứng dụng thực:

- Không cấp quyền nếu không verify thành công.
- Tránh đưa chi tiết lỗi hash/stack trace tới client.
- Log sự kiện vận hành đã được loại thông tin nhạy cảm.
- Định nghĩa chính sách khôi phục, không tự coi hash hỏng là tài khoản hợp lệ.

### 16.3. Không log encoded hash

`encoded_hash` không phải plaintext, nhưng vẫn có thể bị sử dụng để **đoán mật khẩu ngoại tuyến** khi bị lộ. Ví dụ chỉ giữ giá trị trong biến để minh họa; ứng dụng thật không nên đưa hash vào log, analytics, error report hoặc response.

### 16.4. Tại sao xác minh thành công mới được rehash?

Để tạo hash mới của cùng mật khẩu, server cần **mật khẩu ứng viên vừa được xác minh đúng**. Hash cũ không thể được «nâng cấp thành hash mới» theo cách đơn giản mà vẫn giữ nguyên ý nghĩa mật khẩu, vì password KDF là một chiều.

### 16.5. Rehash không có nghĩa đổi mật khẩu

Người dùng có thể giữ nguyên mật khẩu nhưng hash trong DB chuyển từ tham số cũ sang tham số mới. Do đó cần phân biệt **`password_changed_at`** (người dùng đổi bí mật) với **`hash_rehashed_at`** (thay phương pháp bảo vệ), nếu hệ thống cần audit hai hoạt động này.

## 17. Ví dụ Python: scrypt, salt và so sánh an toàn

Ví dụ thư viện chuẩn bên dưới giúp thấy các thành phần phải lưu/so sánh. Trong sản phẩm, nên ưu tiên thư viện password hashing chuyên dụng có **định dạng encoded hash và chính sách nâng cấp** thay vì tự định nghĩa giao thức JSON như ví dụ.

```python
import base64
import binascii
import hashlib
import hmac
import secrets


def encode_password_for_demo(password: str) -> dict:
    salt = secrets.token_bytes(16)
    n, r, p = 2**14, 8, 1
    derived = hashlib.scrypt(
        password.encode("utf-8"),
        salt=salt,
        n=n,
        r=r,
        p=p,
        dklen=32,
        maxmem=64 * 1024 * 1024,
    )
    return {
        "algorithm": "scrypt",
        "n": n,
        "r": r,
        "p": p,
        "salt_b64": base64.b64encode(salt).decode("ascii"),
        "digest_b64": base64.b64encode(derived).decode("ascii"),
    }


def verify_password_for_demo(password: str, record: dict) -> bool:
    # Ví dụ này cố định tham số trong policy; không cho client điều khiển
    # n/r/p hoặc maxmem của bước verify để tránh cạn tài nguyên.
    if (
        record.get("algorithm") != "scrypt"
        or (record.get("n"), record.get("r"), record.get("p"))
        != (2**14, 8, 1)
    ):
        return False
    try:
        salt = base64.b64decode(record["salt_b64"], validate=True)
        expected = base64.b64decode(
            record["digest_b64"],
            validate=True,
        )
        if len(salt) != 16 or len(expected) != 32:
            return False
        actual = hashlib.scrypt(
            password.encode("utf-8"),
            salt=salt,
            n=2**14,
            r=8,
            p=1,
            dklen=32,
            maxmem=64 * 1024 * 1024,
        )
    except (KeyError, ValueError, TypeError, binascii.Error):
        return False
    return hmac.compare_digest(actual, expected)


stored = encode_password_for_demo("demo-only-long-password")
assert verify_password_for_demo("demo-only-long-password", stored)
assert not verify_password_for_demo("wrong", stored)
```

### 17.1. Những điều ví dụ thực hiện

- Sinh `salt` bằng CSPRNG.
- Dùng password KDF `scrypt` chứ không phải SHA-256 một lần.
- Lưu **thuật toán, tham số, salt và digest**.
- Chuyển password thành byte UTF-8 nhất quán trong hai đường.
- Dùng `hmac.compare_digest` để so sánh byte digest.
- Kiểm tra tham số lưu để không chấp nhận yêu cầu tài nguyên tùy ý từ bản ghi bị giả mạo.

### 17.2. Giới hạn quan trọng

Đây **không** phải API đăng nhập đầy đủ: chưa có rate limiting, user lookup, transaction, password reset, secret manager, MFA, concurrency budget hoặc xử lý mọi loại lỗi tài nguyên/hạ tầng. Bộ tham số dùng để minh họa **không phải một quyết định bảo mật production cho mọi năm/hardware**.

Trong ứng dụng, nếu thư viện báo thiếu bộ nhớ hoặc lỗi hệ thống, không nên lặng lẽ hạ tham số để verify. Cần **fail closed**, xử lý lỗi dịch vụ và đo công suất.

### 17.3. Không biến JSON record thành cấu hình không tin cậy

Trong ví dụ, `n/r/p` đến từ cấu hình khi tạo hash. Với hệ thực, một bản ghi cũ hoặc bị sửa có thể khai báo tham số cực lớn. Phần xác minh phải có **giới hạn thuật toán/phiên bản/tham số được chấp nhận**, để một request không gây cấp phát RAM vô hạn.

### 17.4. Không lưu byte bằng phép ép chuỗi tùy ý

Giá trị dẫn xuất và salt là **byte strings**. Dùng base64/hex hoặc định dạng PHC phù hợp để lưu bằng cột text; không gọi `str(bytes)` rồi hy vọng mọi môi trường parse đúng.

## 18. Phân biệt mã hóa hash, biểu diễn byte và so sánh

Những lỗi rất nhỏ ở phần biểu diễn có thể làm hỏng hệ thống xác minh:

```text
password (chuỗi người dùng)
    ↓ chính sách ký tự/Unicode đã định
UTF-8 bytes
    ↓ password KDF + salt + parameters
digest bytes
    ↓ encode (base64/PHC format)
stored text
```

### 18.1. Hex và base64 chỉ là mã hóa biểu diễn

Hai chuỗi nhìn khác nhau có thể biểu diễn **cùng một dãy byte** nếu một bên dùng hex và bên kia dùng base64. Hex/base64 **không phải mã hóa bảo mật**, vì có thể giải mã biểu diễn mà không cần khóa.

### 18.2. Password có khoảng trắng và dấu Unicode

Nếu người dùng đặt passphrase `"  Mật khẩu dài  "`, việc gọi `strip()` hoặc `lower()` tùy tiện làm thay đổi mật khẩu. Tương tự, các biểu diễn Unicode có thể nhìn giống nhau nhưng khác chuỗi code point/byte.

### 18.3. Quy tắc chuyển byte phải ổn định

Hệ thống cần xác định:

- Mật khẩu được giữ nguyên hay có chuẩn hóa Unicode theo một tiêu chuẩn/chính sách?
- Nếu chuẩn hóa, **cả đăng ký và verify** dùng cùng quy tắc?
- Mật khẩu dài quá giới hạn xử lý ra sao?
- Có cần hỗ trợ legacy account đã tạo theo quy tắc cũ?

Không được âm thầm thay chính sách rồi khiến người dùng đã đăng ký **không còn đăng nhập được**.

### 18.4. Constant-time compare không tự xóa mọi rò rỉ thời gian

`hmac.compare_digest` giúp tránh kiểu so sánh dừng sớm theo prefix khi dùng trên những đối tượng phù hợp. Tuy nhiên tổng thời gian của API vẫn phụ thuộc **DB lookup, cache, KDF, nhánh code, rate limit và mạng**. Một phép so sánh tốt không thay thế thiết kế chống enumeration và kiểm soát tài nguyên.

## 19. Nâng cấp hash theo thời gian và di trú dữ liệu cũ

Hệ thống tồn tại nhiều năm có thể có:

```text
2019: bcrypt với cost cũ
2023: PBKDF2 từ một thư viện legacy
2026: Argon2id theo policy hiện hành
```

Các mốc chỉ minh họa lịch sử sản phẩm; không hàm ý mọi hệ thống đã dùng chính xác cấu hình đó vào những năm tương ứng.

### 19.1. Đọc thuật toán từ bản ghi

Mỗi account có thể có encoded hash cho phép xác định **cách verify của nó**. Backend giữ những verifier legacy cần thiết trong giai đoạn chuyển đổi, nhưng **không dùng thuật toán cũ để tạo tài khoản mới** nếu chính sách đã chuyển.

### 19.2. Rehash-on-login

```text
1. Người dùng gửi mật khẩu qua kênh an toàn.
2. Lấy encoded hash hiện tại.
3. Verify bằng thuật toán/param ghi trong hash.
4. Nếu sai: từ chối theo chính sách.
5. Nếu đúng và hash cần nâng cấp:
      tạo hash Argon2id với salt mới và policy mới.
      cập nhật DB có điều kiện để tránh race.
6. Tiếp tục chính sách session/MFA và phát kết quả.
```

### 19.3. Race khi đổi mật khẩu đồng thời

Ví dụ:

```text
Login A đọc hash cũ H1, verify thành công.
Người dùng thực hiện reset: DB đổi sang H2.
Login A chuẩn bị rehash H1 thành H3.
```

Nếu login A cập nhật vô điều kiện, H3 có thể **ghi đè mật khẩu reset H2**, làm người dùng mất quyền với mật khẩu mới. Cần **compare-and-swap/version check** hoặc điều kiện `WHERE password_hash = old_hash`/`credential_version = old_version` phù hợp, rồi bỏ bước rehash nếu record đã đổi.

### 19.4. Bản ghi không còn ai đăng nhập

Rehash-on-login chỉ nâng cấp những người có đăng nhập. Với tài khoản lâu không dùng, hệ thống có thể áp **chính sách bắt buộc reset khi đăng nhập lại**, thông báo tới người dùng hoặc chọn mốc loại bỏ verifier legacy theo rủi ro. Không thể nâng cấp đồng loạt thành hash của cùng mật khẩu nếu không có plaintext.

### 19.5. Không lưu hai hash làm giảm bảo mật

Để «tương thích», lưu đồng thời **hash mạnh và hash yếu** của cùng mật khẩu có thể cho attacker thử hash yếu nếu bảng lộ. Cách di trú nên **chuyển sang một biểu diễn mới** khi có thể, không tạo thêm bản legacy dễ đoán.

### 19.6. Khi nào cần buộc đổi mật khẩu?

Nếu hash legacy quá yếu, pepper/key bị lộ, credential đã biết bị xâm phạm hoặc có dấu hiệu chiếm tài khoản, chính sách có thể yêu cầu người dùng reset. Mục tiêu không phải đổi định kỳ theo lịch bất kể rủi ro, mà **xử lý sự kiện và yêu cầu bảo mật thực tế** theo chuẩn/chính sách áp dụng.

## 20. Chính sách mật khẩu thân thiện nhưng vẫn an toàn

Một chính sách tốt giúp người dùng chọn bí mật **khó đoán và dễ sử dụng đúng**, thay vì tạo những quy tắc khiến họ tìm cách lách.

### 20.1. Ưu tiên chiều dài và mật khẩu riêng

Cho phép passphrase dài, ký tự Unicode phù hợp, khoảng trắng và dán từ password manager theo chính sách. Đặt **giới hạn độ dài tối đa hợp lý** để bảo vệ tài nguyên, nhưng không cắt mật khẩu silently.

### 20.2. Tránh những quy tắc máy móc

Bắt buộc «ít nhất một chữ hoa, một số, một ký tự đặc biệt» có thể khiến người dùng tạo kiểu dự đoán được như `Password1!`. Các quy tắc cấu trúc không thể tự bảo đảm mật khẩu khó đoán.

### 20.3. Phát hiện mật khẩu phổ biến/đã bị lộ

Khi đặt/đổi mật khẩu, có thể kiểm tra các danh sách mật khẩu thường gặp hoặc bộ dữ liệu credential bị lộ thông qua phương pháp bảo vệ quyền riêng tư phù hợp. **Không gửi mật khẩu nguyên văn tới một dịch vụ không tin cậy** để «kiểm tra» độ mạnh.

### 20.4. Mật khẩu khác username và thông tin công khai

Không chấp nhận mặc định các chuỗi giống username, email, tên trường học hoặc một quy tắc quá dễ đoán khi chính sách có khả năng đánh giá chúng. Nhưng không khẳng định chỉ kiểm tra «giống tên» là đủ chống thử mật khẩu.

### 20.5. Password manager, passkeys và MFA

Password manager giúp sinh mật khẩu riêng và tự điền đúng domain; **passkeys/WebAuthn** có thể giảm phụ thuộc vào mật khẩu chia sẻ và tăng khả năng chống phishing theo thiết kế; **MFA** cung cấp thêm yếu tố. Dù sử dụng passkey, ứng dụng vẫn phải bảo vệ **recovery flow và session tokens**.

## 21. Phòng vệ đăng nhập trực tuyến và rủi ro DoS từ KDF

Khi một lần verify tốn CPU/RAM, API đăng nhập có thể trở thành bề mặt bị lạm dụng tài nguyên.

### 21.1. Các lớp kiểm soát

- Giới hạn tần suất theo tài khoản, IP, vùng mạng và tín hiệu rủi ro, cân nhắc người dùng NAT.
- Giới hạn số lượt password KDF thực thi đồng thời.
- Giới hạn kích thước request và mật khẩu theo policy trước KDF.
- Dùng backoff/cooldown có kiểm soát cho thất bại liên tục.
- Giám sát credential stuffing và đăng nhập bất thường.
- Dùng MFA/passkeys khi phù hợp với rủi ro.
- Tránh khóa tài khoản vĩnh viễn chỉ do một đối thủ liên tục nhập sai gây **denial of service đối với người dùng hợp pháp**.

### 21.2. Rate limit phải ở đường thật

Một hệ thống có nhiều instance API không thể chỉ lưu đếm thử sai **trong biến cục bộ của mỗi tiến trình** rồi cho rằng toàn dịch vụ có rate limit. Cần cơ chế chia sẻ/đồng bộ chính sách phù hợp, có xử lý khi kho trạng thái rate limit gặp lỗi.

### 21.3. Offline attack không chịu rate limit

Nếu DB bị lộ, attacker có thể thử ứng viên trên máy riêng; mọi rate limit API đều bị bỏ qua. Vì thế cần **cả password KDF mạnh và online abuse defenses**.

### 21.4. Không tăng chi phí mãi không giới hạn

Đặt KDF tốn vài giây và hàng GB RAM cho mỗi lần đăng nhập có thể khiến ứng dụng tự bị DoS. Mục tiêu là chọn **chi phí phù hợp khả năng vận hành**, có review định kỳ khi hardware và rủi ro thay đổi.

### 21.5. Thông báo và log không làm lộ mật khẩu

Sự kiện bảo mật nên ghi **account ID nội bộ, thời điểm, kết quả, nguồn request được phép lưu và tín hiệu rủi ro**, không chứa password, reset token, Authorization header hoặc hash mật khẩu.

## 22. Đặt lại mật khẩu: một giao thức riêng cần thiết kế

Khi người dùng quên mật khẩu, hệ thống **không giải mã hash cũ**. Thay vào đó, nó xác minh một kênh phục hồi phù hợp rồi tạo điều kiện đặt **mật khẩu mới**.

### 22.1. Một flow đặt lại mật khẩu

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant API as Auth API
    participant DB as Reset token store
    participant M as Kênh liên lạc
    U->>API: Yêu cầu reset theo tài khoản
    API->>API: Rate limit, phản hồi chống enumeration
    API->>DB: Lưu hash của token ngẫu nhiên + expiry/purpose
    API->>M: Gửi link qua kênh đã thiết kế
    M-->>U: Link reset có token
    U->>API: Gửi token + password mới
    API->>DB: Kiểm tra token, expiry, purpose, used
    API->>API: Hash password mới với salt mới
    API->>DB: Transaction đổi credential và dùng hết token
    API-->>U: Thông báo kết quả, xử lý session theo policy
```

### 22.2. Token reset phải khó đoán

Ví dụ:

```python
import secrets

reset_token = secrets.token_urlsafe(32)
# 32 byte entropy của nguồn ngẫu nhiên phù hợp;
# chuỗi URL-safe được dùng để gửi cho người sở hữu liên kết.
```

Token phải có **entropy cao**, thời hạn ngắn phù hợp, mục đích rõ và cơ chế **một lần sử dụng**. Không dùng timestamp, email, ID tăng dần hoặc một hash của user ID đơn thuần làm token.

### 22.3. Lưu token bằng digest

Vì reset token được sinh ngẫu nhiên đủ entropy, có thể lưu **digest (ví dụ SHA-256) của token** để kiểm tra khi user trình token, tránh lưu trực tiếp bearer secret trong DB. Phương pháp này dựa vào entropy token cao và cách sinh đúng, **không phải lý do dùng SHA-256 nhanh cho mật khẩu người dùng**.

### 22.4. Tiêu thụ token theo giao dịch

Hai request dùng cùng token có thể đến gần nhau. Việc «đọc thấy token unused → đổi password → đánh dấu used» cần được thực hiện theo **giao thức nguyên tử/transaction**, không để cả hai request cùng tiêu thụ token.

Thiết kế cũng cần **idempotency** cho những yêu cầu được gửi lại do mất phản hồi: khi token đã được tiêu thụ thành công, request lặp lại không được đổi credential sang một mật khẩu khác hoặc tạo nhiều side effect trái ý định. Cách phản hồi request trùng phụ thuộc hợp đồng token/reset, không phải lúc nào cũng được cấp lại cùng một quyền.

### 22.5. Không tiết lộ tài khoản có tồn tại qua form reset

Thông báo bên ngoài có thể là **«Nếu tài khoản phù hợp tồn tại, hướng dẫn sẽ được gửi»** theo chính sách. Đồng thời cần rate limit gửi email và giám sát lạm dụng, tránh tạo công cụ spam/recovery DoS.

### 22.6. Token trong URL có rủi ro rò rỉ

Link reset có thể lọt vào **browser history, analytics, Referer header, screenshot hoặc log reverse proxy** nếu không cấu hình cẩn thận. Trang reset nên giảm tài nguyên bên thứ ba, kiểm soát referrer policy và không ghi token vào log.

### 22.7. Xử lý phiên sau reset

Tùy mức rủi ro, đổi mật khẩu có thể thu hồi session cũ, refresh tokens hoặc yêu cầu xác thực lại. Nếu nghi tài khoản bị chiếm, không chỉ cập nhật password hash rồi giữ mọi phiên đăng nhập nghi vấn còn hiệu lực.

### 22.8. Recovery là mắt xích bảo mật

Một cơ chế đặt lại mật khẩu yếu (chỉ dựa vào câu hỏi dễ đoán, kênh email bị mất quyền, token không hết hạn) có thể bỏ qua mọi nỗ lực KDF mạnh. Phải xem **quy trình phục hồi như một phần của hệ thống xác thực**, không phải màn hình phụ không cần threat modeling.

## 23. Những loại bí mật ngoài mật khẩu người dùng

Không phải mọi chuỗi bí mật đều nên được hash và xác minh như mật khẩu.

| Loại bí mật | Ví dụ mục đích | Cách bảo vệ tổng quát |
| --- | --- | --- |
| **Mật khẩu tài khoản** | Xác minh người dùng qua đăng nhập | Password KDF với salt, policy và MFA |
| **Mật khẩu database service** | Một tiến trình được phép kết nối DB | Secret manager, quyền tối thiểu, rotation |
| **API key đối tác** | Gọi dịch vụ thanh toán/email | Secret manager, phạm vi quyền, hạn dùng |
| **Access token** | Gọi một API trong thời gian ngắn | Bảo vệ bearer token, hạn dùng, audience/scope |
| **Refresh token** | Lấy access token mới | Lưu và thu hồi an toàn, rotation/detection khi dùng lại |
| **Private signing key** | Ký JWT, thông điệp hoặc artifact | KMS/HSM nếu thích hợp, bảo vệ quyền ký |
| **Symmetric encryption key** | Mã hóa dữ liệu/backup | CSPRNG hoặc KDF đúng mục đích, KMS, rotation |
| **TLS private key** | Xác thực máy chủ TLS | Tránh sao chép tùy tiện, certificate/key lifecycle |
| **Webhook signing secret** | Xác thực nội dung callback | HMAC/verify theo giao thức, rotation |
| **Reset token** | Cho phép đặt lại mật khẩu | Ngẫu nhiên đủ entropy, TTL, purpose, một lần |
| **Recovery code** | Khôi phục MFA | Sinh ngẫu nhiên, một lần, bảo vệ như credential |

### 23.1. Bí mật không phải luôn là «mật khẩu»

Một API key dài ngẫu nhiên có thể được **so sánh qua digest** nếu server chỉ cần kiểm tra nó như bearer credential. Nhưng nếu ứng dụng cần **dùng API key nguyên vẹn để gọi đối tác**, một hash một chiều sẽ không đủ vì phải có khả năng truy xuất bí mật ở thời điểm gọi. Khi đó cần **mã hóa/lưu ở secret manager** và hạn chế quyền đọc.

### 23.2. Bí mật và identifier

`api_key_id` có thể là định danh công khai, giúp tìm bản ghi; `api_key_secret` là thành phần bí mật cần bảo vệ. Phân tách ID và secret giúp quản lý rotation/revocation mà không phải dùng chuỗi bí mật làm khóa tìm kiếm ở mọi nơi.

### 23.3. Scope quan trọng hơn độ dài đơn lẻ

Một token ngẫu nhiên dài nhưng có quyền **quản trị toàn tổ chức** và không hết hạn vẫn là rủi ro lớn nếu bị lộ. Một token ngắn hạn chỉ được đọc trạng thái của một job có blast radius nhỏ hơn, dù cả hai được tạo an toàn.

## 24. Vòng đời bí mật: từ cấp phát đến tiêu hủy

Một bí mật cần được quản lý như **một đối tượng có vòng đời**, không phải một chuỗi được dán vào cài đặt.

```mermaid
flowchart LR
    A["Generate / Provision"] --> B["Store"]
    B --> C["Grant Access"]
    C --> D["Use"]
    D --> E["Monitor / Audit"]
    E --> F["Rotate"]
    F --> D
    E --> G["Revoke"]
    G --> H["Retire / Destroy"]
```

### 24.1. Generate

Sinh khóa hoặc token từ **CSPRNG hoặc cơ chế phát hành của hệ thống tin cậy**, với độ dài/thuật toán phù hợp mục đích. Không tạo production secret bằng cách dùng thời gian, UUID không rõ phiên bản, hash username hoặc chuỗi trong ví dụ tài liệu.

### 24.2. Provision

Gắn bí mật với **service identity, tenant, environment và mục đích**. Ví dụ một worker chấm bài chỉ được lấy credential truy cập những bảng cần dùng, không phải mật khẩu quản trị của toàn DB.

### 24.3. Store

Đặt bí mật trong **secret manager/kho khóa chuyên dụng** hoặc cơ chế bảo vệ tương đương theo môi trường; hạn chế bản sao trên disk, cache, log và backup không cần thiết.

### 24.4. Access

Áp nguyên tắc **least privilege**, tách quyền **đọc giá trị bí mật** với quyền **sử dụng khóa để ký/giải mã** khi hệ thống hỗ trợ. Ghi audit các lần truy cập và thay đổi quyền.

### 24.5. Use

Truyền bí mật qua kênh được bảo vệ, giới hạn thời gian tồn tại của credential trong ứng dụng và tránh phát tán đến những process/chức năng không cần.

### 24.6. Rotate và Revoke

Khi hết thời hạn, đổi chính sách hoặc nghi lộ, phát hành phiên bản mới, chuyển các client theo kế hoạch và **thu hồi phiên bản cũ**. Rotation và revocation là hai bước riêng: **tạo key mới không tự làm key cũ mất hiệu lực**.

### 24.7. Retire

Ngừng cấp quyền, xóa/bảo vệ các bản sao hợp lệ theo chính sách lưu trữ, kiểm tra backup, log và tài liệu. Không hứa rằng mọi byte từng tồn tại đã bị xóa vật lý trên mọi thiết bị nếu không có cơ chế bảo đảm tương ứng.

## 25. Những nơi không nên lưu bí mật

### 25.1. Trong source code

```python
# MẪU SAI — không đặt credential thực trong mã.
DATABASE_PASSWORD = "example-unsafe-hardcoded-password"
```

Một chuỗi như vậy có thể nằm trong Git history, package, build artifact, log CI và bản phân phối tới developer. **Xóa khỏi commit mới không xóa tự động các bản cũ trong lịch sử**.

### 25.2. Trong file cấu hình public hoặc frontend

Không có cách giữ bí mật một private key/API secret dài hạn nếu mã của nó đã được đưa tới **JavaScript frontend/browser hoặc mobile app phát hành công khai**. Client do người dùng kiểm soát có thể bị phân tích; phải coi mọi bí mật nhúng vào client như **có khả năng bị trích xuất**.

Các khóa public hoặc key cố ý định danh client có thể có vai trò khác; điều quan trọng là **không cấp quyền bí mật thực sự dựa vào một chuỗi đã phân phối công khai**.

### 25.3. Trong URL và query string

```text
https://example.invalid/api?token=SECRET_VALUE
```

URL có thể đi vào browser history, reverse proxy logs, analytics, referrer và công cụ giám sát. Nếu một giao thức buộc dùng token trong liên kết, cần **hạn dùng, phạm vi, chống log và chống lộ**; với API authentication thông thường, ưu tiên cơ chế truyền credential đúng chuẩn thay vì query parameter.

### 25.4. Trong log hoặc exception

Không in:

```text
Authorization: Bearer <access_token>
DB connection string: user:password@host
Reset link có token nguyên văn
Private key PEM
Encoded password hash của người dùng
```

Ngay cả khi logging access bị giới hạn, nhiều hệ thống gửi log tới bên thứ ba, lưu lâu hoặc cho nhiều nhân viên truy cập. Cần **redaction tại nguồn**, kiểm tra pipeline, retention và quyền đọc.

### 25.5. Trong container image

Ghi secret vào một file rồi `COPY` vào Docker image có thể lưu bí mật trong layer history/artifact, ngay cả khi một layer sau xóa file. Phải dùng cơ chế runtime secret injection hoặc build secret dành cho hệ thống build, và hiểu phạm vi tồn tại của bí mật trong artifact/cache.

### 25.6. Trong ticket, chat hay screenshot

Copy token vào một issue/chat chung, chụp màn hình .env, hoặc gửi key qua email cá nhân làm mở rộng bề mặt lộ. Khi cần chia sẻ thông tin chẩn đoán, dùng **ID, prefix không nhạy và metadata** thay cho giá trị bí mật.

## 26. Biến môi trường: tốt hơn hard-code nhưng chưa phải kho bí mật

Ứng dụng thường lấy credential qua **environment variable**, ví dụ:

```python
import os

def load_required_setting(name: str) -> str:
    value = os.environ.get(name)
    if not value:
        raise RuntimeError(f"Missing required configuration: {name}")
    return value

# Chỉ mô tả cách lấy cấu hình; không in giá trị ra log.
# db_password = load_required_setting("DATABASE_PASSWORD")
```

### 26.1. Lợi ích

- Không ghi plaintext bí mật trực tiếp vào source code.
- Có thể cấu hình theo môi trường triển khai.
- Có thể kết hợp với hệ cấp phát secret ở lúc chạy.

### 26.2. Giới hạn

Biến môi trường có thể xuất hiện qua:

- Quyền đọc trạng thái process, debug và crash dump.
- Công cụ quản trị/container inspect có đặc quyền.
- Log cấu hình hoặc thông báo lỗi.
- Script build/deploy vô tình in toàn bộ môi trường.
- Tiến trình con kế thừa environment không cần thiết.

Vì vậy **environment variables không tự là một secret manager**, dù có thể là một kênh đưa secret từ manager tới process.

### 26.3. File `.env` trong môi trường phát triển

Một file `.env` có thể tiện để chạy cục bộ, nhưng phải:

- Không commit secret thật vào Git.
- Giới hạn quyền truy cập file.
- Tách môi trường test/dev/prod.
- Tránh dùng production credential trong máy cá nhân nếu không cần.
- Dùng secret giả hoặc credential cấp quyền hạn hẹp cho tài liệu và test.

`.gitignore` giảm khả năng thêm file mới do vô tình, nhưng **không làm secret từng commit biến mất** và không thay thế secret scanning.

### 26.4. Secret file mount

Một số môi trường có thể gắn bí mật qua **file mount với quyền truy cập** phù hợp, giúp process chỉ đọc khi cần. Cách này cũng có rủi ro quyền file, backup, log, process compromise và vòng đời mount, nhưng cho phép kiểm soát khác environment variable.

## 27. Secret manager, KMS và HSM: vai trò khác nhau

| Thành phần | Chức năng khái niệm | Ví dụ tác vụ |
| --- | --- | --- |
| **Secret manager** | Lưu và phân phối phiên bản secret/credential theo quyền | API key, DB password, webhook secret |
| **KMS** | Quản lý và thực hiện thao tác mật mã với khóa theo chính sách | Generate data key, encrypt/decrypt, key rotation |
| **HSM** | Thiết bị/môi trường chuyên dụng bảo vệ và thực hiện thao tác với khóa | Ký/giải mã mà khóa riêng không rời boundary theo thiết kế |
| **Identity/authorization service** | Quyết định workload nào được dùng secret/key | Role, workload identity, policy |
| **Audit system** | Ghi nhận hoạt động sử dụng/đổi quyền | Ai lấy secret phiên bản nào, khi nào |

Không phải mọi secret manager đều có khả năng tương đương KMS/HSM, và không phải KMS tự động quản lý **mọi loại API key của đối tác** theo giao thức cấp phát/thu hồi của đối tác.

### 27.1. Access theo workload identity

Thay vì ghi **master password** dài hạn vào mỗi container, một workload có thể dùng **danh tính được nền tảng cấp** (theo phương pháp phù hợp) để xin quyền đọc đúng secret nó cần.

```text
Worker grade-service
  → chứng thực danh tính workload
  → yêu cầu đọc secret "grading-db-readwrite"
  → secret manager kiểm tra policy
  → trả credential hoặc cấp token ngắn hạn
  → worker kết nối DB trong phạm vi quyền
```

### 27.2. Tách quyền đọc secret và quyền sử dụng key

Trong một số thiết kế KMS/HSM, ứng dụng được phép **yêu cầu ký** với một khóa mà **không nhận byte private key**. Cách này giảm bề mặt phát tán khóa, nhưng quyền gọi ký vẫn nhạy cảm: một tiến trình bị chiếm có thể lạm dụng quyền ký trong giới hạn cho phép.

### 27.3. Secret manager không thay thế phân quyền DB

Nếu worker chỉ cần cập nhật trạng thái chấm bài, DB credential được cấp qua manager vẫn cần quyền SQL thích hợp. Đừng cấp DB superuser chỉ vì secret được lưu an toàn.

### 27.4. Tính sẵn sàng khi secret manager gặp lỗi

Một secret manager bị gián đoạn có thể làm các phiên bản mới của ứng dụng **không lấy được credential**. Cần chính sách startup, caching an toàn, hạn sử dụng, failover, gia hạn và ứng phó khi không thể lấy secret; không tự kéo dài token hết hạn vô hạn để giữ ứng dụng sống.

## 28. Mã hóa dữ liệu lưu trữ và quản lý khóa

**Encryption at rest** bảo vệ dữ liệu trong những tình huống như ổ đĩa hoặc backup bị lộ theo mô hình bảo vệ khóa. Nó khác password hashing:

- Password hashing cho phép **kiểm tra ứng viên mật khẩu** mà không cần giải mã mật khẩu gốc.
- Encryption cho phép **giải mã dữ liệu**, nên **khóa giải mã** phải được bảo vệ, hạn chế và có cơ chế cấp phát.

### 28.1. Mã hóa ở tầng lưu trữ có giới hạn

Nếu DB server đang chạy với quyền giải mã dữ liệu và người tấn công chiếm hẳn tiến trình/credential truy vấn, mã hóa ổ đĩa có thể **không ngăn attacker đọc dữ liệu qua API hợp lệ của DB**. Encryption at rest chủ yếu giải quyết những tuyến lộ dữ liệu cụ thể; cần kèm **authorization, audit và bảo vệ runtime**.

### 28.2. Envelope encryption

Một mô hình phổ biến:

```mermaid
flowchart TD
    K["KMS giữ Key Encryption Key (KEK)"] --> W["Bảo vệ Data Encryption Key (DEK)"]
    W --> D["Wrapped DEK lưu với metadata"]
    G["DEK sinh ngẫu nhiên phù hợp"] --> E["AEAD mã hóa dữ liệu"]
    E --> C["Ciphertext + nonce + tag"]
    G --> W
```

Các bước khái niệm:

1. Sinh **DEK** ngẫu nhiên theo thuật toán sử dụng.
2. Dùng DEK mã hóa dữ liệu bằng primitive **authenticated encryption** với nonce/tag được quản lý đúng.
3. Dùng **KEK** trong KMS để wrap/bảo vệ DEK.
4. Lưu ciphertext, wrapped DEK và metadata cần thiết.
5. Khi được quyền, unwrap DEK để giải mã theo quy tắc.

### 28.3. Wrapped DEK không phải ciphertext plaintext

Một hệ thống có thể đổi **KEK** và rewrap các DEK mà **không cần giải mã rồi mã hóa lại toàn bộ nội dung dữ liệu**, tùy cấu trúc và API. Nếu phải đổi thuật toán/DEK hoặc nghi DEK bị lộ, có thể cần **mã hóa lại dữ liệu**, là một bài toán vận hành khác.

### 28.4. Nonce và tag cũng có quy tắc

Mã hóa AEAD yêu cầu quản lý nonce/IV đúng với thuật toán và khóa; dùng lại nonce ở những sơ đồ nhất định có thể gây hậu quả nghiêm trọng. Không tự thiết kế cơ chế mã hóa/tự ghép AES + hash, và không coi việc lưu salt KDF là đã giải quyết **nonce management**.

### 28.5. Backup và khôi phục khóa

Nếu backup ciphertext còn nguyên nhưng **khóa đã mất vĩnh viễn**, dữ liệu có thể không phục hồi được. Backup/escrow/khôi phục khóa phải được thiết kế theo chính sách, bảo vệ quyền và kiểm thử; tránh làm một bản sao plaintext «dự phòng» không kiểm soát rồi phá mục đích mã hóa.

## 29. Rotation: thay bí mật mà không gián đoạn hệ thống

**Rotation** là quá trình thay một bí mật/khóa/credential hiện hành bằng phiên bản mới, rồi chuyển các thành phần sử dụng theo kế hoạch. Nó không chỉ là sinh thêm một chuỗi mới.

### 29.1. Hai phiên bản có thể cần cùng tồn tại tạm thời

```text
T0: Dịch vụ A và B đang dùng API key K1.
T1: Cấp API key K2 với quyền cần thiết.
T2: Cấu hình A chuyển sang K2, xác minh.
T3: Cấu hình B chuyển sang K2, xác minh.
T4: Kiểm tra không còn lời gọi dùng K1.
T5: Thu hồi K1 và giám sát lỗi.
```

Nếu dịch vụ đối tác cho phép **nhiều key hoạt động song song**, quy trình trên giảm rủi ro mất kết nối khi thay key. Nếu provider chỉ hỗ trợ **một key tại một thời điểm**, cần kế hoạch chuyển có phối hợp/downtime hoặc cơ chế được nhà cung cấp hỗ trợ.

### 29.2. Rotation cần khả năng biết đang dùng bản nào

Nên có **key ID/version ID** không nhạy cảm để phân biệt phiên bản trong cấu hình và audit. Không log toàn bộ key để biết service đang dùng phiên bản nào.

### 29.3. Rotation password DB

Đổi mật khẩu DB có thể cần:

- Tạo credential mới hoặc một user/role mới tạm thời.
- Cấp quyền cần thiết và kiểm tra kết nối.
- Cập nhật service theo nhóm.
- Quản lý các connection pools đang giữ kết nối cũ.
- Thu hồi credential cũ sau khi xác nhận đường đi.

Việc thay secret trong manager **không tự khiến mọi tiến trình đang chạy đọc lại biến môi trường hoặc mở lại DB connection**.

### 29.4. Rotation signing key

Khi đổi khóa ký token, hệ thống có thể cần:

- Ký token mới bằng khóa K2.
- Vẫn có khả năng verify token hợp lệ cũ ký bằng K1 trong khoảng chuyển tiếp phù hợp.
- Phân phối danh sách public keys/`kid` và cache policy nếu giao thức hỗ trợ.
- Hết thời hạn hoặc thu hồi phiên/token cần thiết, rồi bỏ quyền verify K1 theo chính sách.

Nếu K1 **đã bị lộ**, không nên tiếp tục chấp nhận mọi token ký K1 chỉ để không đăng xuất người dùng. Có thể phải **thu hồi khẩn cấp và xử lý tác động UX**.

### 29.5. Thay khóa mã hóa không giống thay API key

Thay **KEK** có thể cần rewrap DEK; thay **DEK** có thể cần mã hóa lại dữ liệu. Thay **TLS private key** có thể cần cấp lại certificate và kiểm tra cấu hình. Mỗi loại khóa có cơ chế di trú/khôi phục riêng, không thể áp một script thay chuỗi cho tất cả.

### 29.6. Rotation tự động vẫn cần kiểm thử

Nếu hệ thống tự động làm mới credential mỗi vài giờ, phải thử khi:

- Secret manager không phản hồi.
- Một instance ứng dụng chưa nhận key mới.
- Đang có transaction/connection dài.
- Một vùng mạng bị partition.
- K2 bị cấu hình sai quyền.

Tự động hóa tốt giảm thao tác thủ công, nhưng **không loại bỏ yêu cầu rollback và phát hiện lỗi**.

## 30. Revocation, expiration và quyền tối thiểu

### 30.1. Expiration là hết hiệu lực theo thời gian

Một token có `expires_at` có thể tự hết hạn theo quy tắc được kiểm tra. Cần xem **múi giờ, clock skew, thời điểm kiểm tra và độ trễ đồng bộ**.

Một credential không có expiry sẽ tồn tại cho tới khi có quy tắc thu hồi hoặc key đổi; điều đó tăng thời gian attacker có thể lạm dụng nếu bị lộ.

### 30.2. Revocation là làm mất hiệu lực sớm

Khi một API key bị lộ, chủ hệ thống có thể **thu hồi ngay** key đó nếu provider hỗ trợ. Nếu dùng token tự chứa đã được ký, phía xác minh có thể cần **revocation list, giảm TTL, version/epoch hoặc khóa bị thay** theo mô hình hệ thống.

### 30.3. Least privilege làm giảm blast radius

```text
grading-worker:
  được UPDATE submissions của phạm vi được giao;
  không được đọc password_hash;
  không được cấp quyền cho service khác.

analytics-worker:
  được đọc derived metrics không nhạy cảm;
  không được UPDATE điểm hay đổi quyền tài khoản.
```

Đây là mô hình phân quyền minh họa. Trong thực tế có thể cần ràng buộc **tenant, khóa học, giáo viên, bảng và từng hành động** bằng identity/policy phù hợp.

### 30.4. Tách môi trường

Credential của development/test không nên có quyền truy cập production. Secret và khóa mã hóa cho dev, staging và production cần phân tách theo chính sách. Một lỗi ở môi trường thử nghiệm không được tự biến thành quyền truy cập dữ liệu điểm thật.

### 30.5. Định kỳ rà soát quyền

Một secret manager giữ key rất an toàn vẫn không ngăn lạm dụng nếu **mọi tài khoản service đều được phép đọc secret đó**. Cần review người/ứng dụng có quyền, thu hồi quyền của service đã bỏ, dùng token ngắn hạn/identity động khi hợp lý.

### 30.6. Quyền ký khác quyền đọc private key

Nếu hệ thống chỉ cần tạo chữ ký, dùng API ký của KMS/HSM để **không phải xuất private key** khi khả thi. Nhưng vẫn phải kiểm soát nội dung/đối tượng được ký: một API cho ký tùy ý cũng có thể rất nguy hiểm dù private key không bị tiết lộ.

## 31. Bí mật trong CI/CD và đường triển khai

Một pipeline build/deploy thường có quyền rất rộng: đọc source code, xây image và triển khai lên server. Đây là một bề mặt bảo mật quan trọng.

### 31.1. Không đưa secret production vào bước build không cần thiết

Nếu một package chỉ cần compile frontend, nó không cần đọc DB password production. Chỉ cấp bí mật **ở bước và môi trường sử dụng thật**.

### 31.2. Identity ngắn hạn thay credential tĩnh

Khi hệ thống triển khai hỗ trợ identity federation hoặc workload identity, CI có thể đổi danh tính chạy job thành **token ngắn hạn có scope**, thay vì giữ một service account key tồn tại hàng năm trong secret của repository.

Điều này cũng cần cấu hình chặt **chủ repo, branch/ref, môi trường và quyền job**, không coi mọi pipeline trong repository đều đáng tin.

### 31.3. Pull request từ nguồn không tin cậy

Một PR/fork có thể sửa script test/build để in environment hoặc gửi dữ liệu ra ngoài nếu pipeline chạy với secret production. Không cấp secret nhạy cảm cho code không tin cậy; chia tách job kiểm thử đóng góp bên ngoài khỏi job deploy được kiểm soát.

### 31.4. Secret scanning

Nên kiểm tra repository, lịch sử commit và artifact cho chuỗi có khả năng là credential. Scanner có false positive/false negative, nên kết quả không thay thế **quy trình kiểm kê và thu hồi khi lộ**.

### 31.5. Secrets trong log build

Đoạn script:

```bash
# KHÔNG DÙNG trong pipeline có bí mật thật:
env
set -x
```

`env` có thể in biến môi trường; `set -x` có thể làm shell in lệnh với tham số chứa bí mật. Tránh bật trace/debug vô điều kiện cho bước có secret.

### 31.6. Secret file mount trong build

Một hệ thống build có thể hỗ trợ secret mounts chỉ tồn tại trong một bước, tránh ghi vào image layer. Cần kiểm tra **cache, artifact đầu ra và command** để chắc chắn secret không bị copy sang file cuối. Bảo đảm phụ thuộc công cụ build cụ thể.

## 32. Rò rỉ trong log, metrics, tracing và backup

### 32.1. Log «hữu ích» có thể thành kho dữ liệu nhạy cảm

Một auth API cần trace lỗi, nhưng không cần ghi password:

```text
KHÔNG NÊN:
  login_failed user=a@example.invalid password=<plaintext>

NÊN CÂN NHẮC:
  login_failed account_ref=<opaque_id> source_class=<allowed>
  reason_category=invalid_credentials request_id=<id>
```

Ngay cả email/account ID cũng có thể là dữ liệu cá nhân; chỉ log mức **cần thiết, có retention và phân quyền**.

### 32.2. Structured logging và redaction

Khi ứng dụng tự serialize request object, những trường như `password`, `refresh_token` hoặc `authorization` có thể lọt vào log dù developer không gọi `print(password)`. Nên có quy tắc **allowlist trường được phép log**, thay vì dựa hoàn toàn vào chặn một danh sách từ khóa.

### 32.3. Tracing span attributes

Tracing có thể thu:

- URL đầy đủ chứa token.
- Query parameters.
- Headers xác thực.
- DB connection string.
- Payload khi exception.

Giám sát cần cấu hình **redaction trước khi xuất**, và có kiểm soát truy cập tương xứng kho dữ liệu nhạy cảm.

### 32.4. Metrics không cần chứa secret

Có thể đo `auth_failure_count`, `kdf_verify_latency`, `secret_rotation_error_count` mà không gắn label bằng email đầy đủ hoặc token. Đưa secret làm label còn gây **high cardinality** và tạo thêm nơi lưu chuỗi bí mật.

### 32.5. Backup và snapshot

Backup có thể chứa credential table, key material hoặc secret config cũ. Phải xác định:

- Backup có được mã hóa và quản lý khóa riêng?
- Ai có quyền restore/đọc?
- Retention bao lâu?
- Secret hết hiệu lực có còn nằm trong bản sao cũ?
- Restore có thể vô tình **khôi phục một key đã thu hồi** hoặc reset counter/authorization state không?

Với hệ thống bảo mật, **kịch bản khôi phục từ backup** phải bao gồm cả trạng thái thu hồi và rotation.

## 33. Ứng phó khi lộ mật khẩu, hash, API key hoặc khóa

Không có một «thao tác sửa» duy nhất cho mọi loại bí mật.

### 33.1. Khi lộ bảng password hash

1. Xác định phạm vi bản ghi, thuật toán và tham số.
2. Hạn chế nguồn rò rỉ, thu hồi credential ứng dụng nếu liên quan.
3. Đánh giá rủi ro đoán ngoại tuyến theo **độ mạnh hash và mật khẩu**, không tự khẳng định mọi hash đã an toàn tuyệt đối.
4. Cân nhắc bắt reset mật khẩu hoặc xác thực bổ sung theo rủi ro/chính sách.
5. Bảo vệ session, phát hiện đăng nhập bất thường và credential stuffing.
6. Thông báo, lưu bằng chứng và phối hợp nghĩa vụ pháp lý/chính sách khi áp dụng.

### 33.2. Khi lộ pepper

Phải đánh giá liệu **chỉ pepper bị lộ** hay cả DB/hash. Nếu pepper và DB đều lộ, lớp bảo vệ bổ sung có thể không còn hữu ích. Cần kế hoạch **thay pepper/khôi phục xác minh**, có thể yêu cầu người dùng đổi mật khẩu tùy thiết kế và mức độ ảnh hưởng.

### 33.3. Khi lộ API key

1. Tìm tất cả client/service dùng key.
2. **Thu hồi** hoặc vô hiệu hóa key bị lộ theo cơ chế provider.
3. Cấp key mới với quyền tối thiểu.
4. Cập nhật service và xác minh hoạt động.
5. Kiểm tra audit và hành động bất thường đã xảy ra.
6. Dọn secret khỏi repo/log/artifact nhưng không coi dọn file là thay thế thu hồi.

### 33.4. Khi lộ private signing key

Rủi ro có thể gồm **giả mạo chữ ký/token**. Đánh giá các token đã phát hành, khả năng phát hiện token giả, phạm vi trust, cơ chế phân phối public keys, rotation và revocation. Nếu cần, ngừng tin khóa cũ khẩn cấp dù tạo ảnh hưởng đến phiên đang sống.

### 33.5. Khi lộ encryption key

Cần biết loại key, đối tượng dữ liệu, thời gian truy cập và đối thủ có **ciphertext** hay không. Thay KEK có thể không đủ nếu **DEK đã lộ**; có thể phải re-encrypt dữ liệu và điều tra các bản sao.

### 33.6. Thu hồi không tự xóa dữ liệu đã bị sao chép

Nếu kẻ tấn công đã lấy được dữ liệu plaintext/ciphertext và khóa giải mã, thu hồi key có thể ngăn **truy cập tiếp**, nhưng không làm mất thông tin họ đã sao chép. Đánh giá hậu quả phải xét **dữ liệu bị lộ trong khoảng thời gian trước khi phát hiện**.

### 33.7. Giữ bằng chứng và hạn chế phát tán thêm

Nhật ký truy cập, audit events, commit history, thông tin phát hành token và vị trí exposure có ích cho điều tra. Tuy nhiên khi lưu bằng chứng không sao chép/đăng lại bí mật thật vào một kênh mới không an toàn.

## 34. Tình huống A: bảng tài khoản học viên bị lộ

Một nền tảng lưu:

```text
account_id | password_hash
-----------+-------------------------------------
1001       | <Argon2id encoded hash with salt>
1002       | <legacy fast hash>
1003       | <Argon2id encoded hash with salt>
```

### 34.1. Nhận diện rủi ro không đồng đều

Account 1002 có hash legacy nhanh có thể bị thử đoán hiệu quả hơn. Account 1001/1003 dùng Argon2id phù hợp vẫn cần xem **tham số, độ mạnh mật khẩu và khả năng lộ pepper nếu có**.

### 34.2. Không chỉ đổi cấu hình đăng ký mới

Nếu chỉ chuyển tài khoản mới sang Argon2id, những hash legacy trong DB **vẫn tồn tại**, tiếp tục tăng rủi ro khi bản sao DB bị lộ.

### 34.3. Kế hoạch ứng phó

- Bảo vệ DB và account bị ảnh hưởng.
- Đánh giá hash types và tham số.
- Chặn sử dụng credential có khả năng bị lộ tùy rủi ro.
- Buộc reset nhóm nguy cơ cao hoặc áp chính sách bổ sung.
- Thực hiện rehash-on-login cho những account phù hợp.
- Bổ sung MFA/passkeys, giám sát credential stuffing.
- Điều tra nguyên nhân lộ DB và phạm vi dữ liệu ngoài credential.

### 34.4. Cần phân biệt «hash an toàn» với «không có sự cố»

Một attacker có hash vẫn có thể đoán các mật khẩu quá phổ biến. Ngoài ra DB lộ còn có **email/ID và dữ liệu cá nhân** với hậu quả độc lập. Không thể tuyên bố không cần ứng phó chỉ vì có một cột mang tên `password_hash`.

## 35. Tình huống B: key của dịch vụ gửi email bị commit vào Git

Giả sử một developer vô tình commit một **API key có quyền gửi email** vào repository, rồi xóa khỏi file ở commit tiếp theo.

### 35.1. Những câu hỏi phải đặt

- Repository có public không, ai có quyền đọc lịch sử?
- Key còn hiệu lực hay đã hết hạn?
- Key có quyền gì: gửi email theo một domain, đọc danh sách khách hàng, thay đổi cấu hình?
- CI/build/artifact nào đã nhận key?
- Có audit log nào cho thấy việc sử dụng bất thường?

### 35.2. Cách xử lý

**Thu hồi key bị lộ là ưu tiên**, tạo key mới có quyền tối thiểu và chuyển workload. Việc rewrite Git history có thể giảm tiếp tục phát tán, nhưng **không làm key đã được sao chép trở nên bí mật trở lại**.

### 35.3. Ngăn tái diễn

- Đưa key vào secret manager theo environment.
- Cấu hình secret scanner trong CI/pre-commit phù hợp.
- Phân tách quyền deploy và review.
- Tạo alert cho việc phát hành key có quyền rộng.
- Viết code không log request headers chứa credential.

## 36. Tình huống C: xoay vòng khóa ký token nhưng ứng dụng vẫn chấp nhận key cũ

Một dịch vụ phát token bằng khóa K2 sau rotation. Hai API Gateway còn cache public key K1:

```text
Auth service: ký JWT mới bằng K2, kid="key-2".
Gateway A:   biết K1 và K2.
Gateway B:   chỉ biết K1 do chưa refresh.
```

### 36.1. Lỗi người dùng thấy

Người dùng có thể đăng nhập thành công rồi gọi API qua gateway B và nhận lỗi chữ ký không xác minh được. Đây là vấn đề **phân phối key/metadata** và trạng thái cache theo thời gian, không phải password hash yếu.

### 36.2. Quy trình rotation bình thường

1. Công bố public key K2 tới verifier phù hợp.
2. Xác minh mọi gateway có khả năng đọc/refresh K2.
3. Bắt đầu ký token mới với K2.
4. Giữ K1 để verify những token hợp lệ còn sống theo hợp đồng.
5. Sau khi token cũ hết hạn hoặc bị thu hồi, gỡ K1.

### 36.3. Nếu K1 bị nghi lộ

Không áp dụng máy móc bước 4. Cần xử lý **rotation khẩn cấp, revocation và token giả mạo**, chấp nhận đánh đổi khả dụng/session khi cần thiết.

### 36.4. Tránh nhập nhằng thuật toán

Phía verify phải **giới hạn thuật toán chấp nhận theo policy/key**, không tùy tiện tin các tham số do attacker tự khai báo trong token để chọn đường verify không phù hợp. `kid` là gợi ý chọn khóa có kiểm soát, không phải quyền cho token tải một khóa bất kỳ từ URL tùy ý.

## 37. Kiểm thử mật khẩu, KDF và quản lý bí mật

Kiểm thử bảo mật không chỉ là so sánh một hash cố định với một mật khẩu. Nó phải bao gồm **tính đúng của xác minh**, **sự khác nhau của salt**, **xử lý tài nguyên**, **đổi phiên bản**, **giao dịch**, **đường lỗi** và **không rò rỉ bí mật**.

### 37.1. Những test cho password hashing

| Tình huống | Kết quả mong đợi |
| --- | --- |
| Hash mật khẩu P rồi verify P | Thành công |
| Hash P rồi verify mật khẩu khác | Thất bại |
| Hash P hai lần với salt mới | Encoded hash/digest khác nhau theo xác suất áp đảo |
| Hash chứa tham số thuật toán cũ còn hợp lệ | Verify đúng rồi có thể đánh dấu cần rehash |
| Hash hỏng định dạng/algorithm không được phép | Không cấp quyền, xử lý lỗi có kiểm soát |
| Password Unicode, khoảng trắng, ký tự kết hợp | Đăng ký/verify áp cùng chính sách biểu diễn |
| Password dài quá giới hạn API | Từ chối rõ, không cắt âm thầm |
| Request có quá nhiều dữ liệu | Giới hạn trước khi KDF cấp tài nguyên lớn |
| User không tồn tại | Không làm lộ trạng thái qua thông báo theo policy |
| Nhiều verify đồng thời | Không vượt RAM/CPU budget đã thiết kế |

### 37.2. Test tính riêng của salt

```python
from argon2 import PasswordHasher

ph = PasswordHasher()
p = "demo-only-long-password"
hash_a = ph.hash(p)
hash_b = ph.hash(p)

assert hash_a != hash_b
assert ph.verify(hash_a, p)
assert ph.verify(hash_b, p)
```

Trong một thư viện tạo salt ngẫu nhiên phù hợp, xác suất hai salt đủ dài vô tình trùng rất nhỏ; không nên viết test dựa vào phép so sánh byte theo định dạng tự chế. Đây là **test hợp đồng ở cấp API**, không phải bằng chứng mật mã đầy đủ.

### 37.3. Test rehash có race

Kịch bản:

```text
Thread A verify mật khẩu cũ với hash H1.
Thread B reset mật khẩu và ghi hash H2.
Thread A cố nâng cấp H1 thành H3.
Kỳ vọng: cập nhật có điều kiện của A không ghi đè H2.
```

Phép cập nhật theo version hoặc so sánh hash cũ phải đảm bảo **nếu record đã đổi thì không overwrite**. Cần kiểm tra trong DB thật với transaction/isolation phù hợp.

### 37.4. Test token reset một lần

Hai request đồng thời gửi **cùng reset token**. Theo hợp đồng một lần:

- Tối đa một request có thể sử dụng token để đổi mật khẩu.
- Token hết hạn hoặc đã dùng không được dùng lại.
- Không có tình huống request thứ hai vô tình đảo lại mật khẩu vừa reset.
- Session/token cũ được xử lý đúng policy.

### 37.5. Test giới hạn tài nguyên và thời gian

Đo p50/p95/p99 thời gian hash/verify dưới tải đại diện. Cân nhắc concurrency và memory peak thay vì chỉ benchmark một lệnh tại máy dev. Một KDF mất 100 ms khi chạy đơn lẻ có thể có p99 rất khác khi 100 request được xử lý cùng lúc trong container nhỏ.

### 37.6. Test secret rotation

```text
1. Service A và B dùng credential K1.
2. Cấp K2.
3. Chuyển A sang K2; B còn K1.
4. Chuyển B sang K2.
5. Thu hồi K1.
6. Xác minh không request nào còn cần K1.
```

Thử thêm trường hợp một service **không nhận được update K2**, provider không cho tồn tại song song hai key hoặc có kết nối cũ vẫn sống.

### 37.7. Test không lộ bí mật

Kiểm tra một số đường:

- Response API và error body.
- Access logs, application logs, trace attributes.
- CI build logs, artifact và image layers.
- Crash dump/snapshot đã được quy định.
- File cấu hình tạm, backup và report.

Không đưa chính bí mật production vào test để xem nó có bị log không. Dùng **synthetic canary secret** có hình dạng phù hợp và kiểm tra nó không xuất hiện ngoài kênh đã cho phép.

### 37.8. Kiểm thử recovery khi mất pepper/KMS

Mô phỏng dịch vụ không lấy được pepper hoặc KMS không hoạt động. Kỳ vọng hệ thống không **chấp nhận tất cả password để cho đăng nhập**, không lưu plaintext thay thế, và phản hồi lỗi/recovery theo chính sách. Đường khôi phục phải được diễn tập trước khi sự cố thật.

## 38. Bài tập tự luyện kèm đáp án gợi ý

Các bài tập tập trung vào **lập luận bảo mật và thiết kế đúng**, không yêu cầu thử đoán mật khẩu người khác hoặc khai thác một dịch vụ thật.

### Bài 1 — Hash hay encryption?

Ứng dụng chỉ cần xác nhận mật khẩu nhập có đúng để đăng nhập. Nên lưu mật khẩu dưới dạng encryption có thể giải mã hay password hash?

**Đáp án:** lưu **password hash** tạo bởi KDF phù hợp với salt riêng, vì hệ thống không cần phục hồi plaintext. Encryption có thể giải mã tạo thêm rủi ro nếu khóa bị lộ.

### Bài 2 — Vì sao SHA-256 chưa đủ?

Một lập trình viên dùng `SHA256(password)` vì «SHA-256 không đảo được». Lập luận thiếu điều gì?

**Đáp án:** attacker có thể **thử từng ứng viên** và so sánh hash. SHA-256 đơn lẻ tính quá nhanh, không được thiết kế để làm đoán mật khẩu tốn chi phí như password KDF.

### Bài 3 — Salt có bí mật không?

Một bảng DB lưu `salt` ngay cạnh `password_hash`. Điều này có tự làm hỏng mô hình salt không?

**Đáp án:** không. Salt **không cần bí mật**; cần riêng cho từng hash theo cách tạo phù hợp. Kẻ có salt vẫn phải tính KDF cho các ứng viên.

### Bài 4 — Hai người cùng mật khẩu

An và Bình dùng cùng một mật khẩu, nhưng mỗi người có salt ngẫu nhiên riêng. Hai encoded hash có nhất thiết bằng nhau không?

**Đáp án:** thường **khác nhau** với xác suất áp đảo vì salt khác, dù thuật toán và tham số cùng loại. Không thể nhận diện trực tiếp mật khẩu trùng chỉ qua digest như khi không có salt.

### Bài 5 — Salt là email?

Có nên dùng email làm salt thay vì salt ngẫu nhiên từ CSPRNG không?

**Đáp án:** không nên. Email dễ dự đoán, có thể đổi hoặc tái sử dụng; dùng salt ngẫu nhiên riêng và lưu cùng hash là cách đơn giản, ít lỗi hơn.

### Bài 6 — Pepper và salt

Một pepper được lưu trong cùng bảng password hash. Đó có còn là lớp bí mật nằm ngoài DB không?

**Đáp án:** không. Mục đích pepper là **giữ bí mật ở ranh giới bảo vệ khác**, không phải đổi tên một cột salt.

### Bài 7 — Lộ pepper

Nếu attacker lấy cả DB và pepper, pepper có tự bảo vệ mọi mật khẩu không?

**Đáp án:** không. Lớp bổ sung có thể mất tác dụng; mức chống đoán còn phụ thuộc **password KDF, tham số và entropy mật khẩu**.

### Bài 8 — KDF không tăng entropy

Một người dùng chọn mật khẩu `"123456"`, hệ thống dùng Argon2id mạnh. Có thể nói mật khẩu ấy đã có entropy cao không?

**Đáp án:** không. KDF làm **mỗi phép thử** tốn hơn, không làm đầu vào dễ đoán thành một bí mật ngẫu nhiên.

### Bài 9 — Argon2id có những tham số gì?

Kể ít nhất ba tham số chính ảnh hưởng chi phí Argon2id.

**Đáp án:** **memory cost, time cost, parallelism**, cùng algorithm/version, salt và output length trong định dạng/triển khai.

### Bài 10 — scrypt và bộ nhớ

Theo công thức gần đúng `128·r·N`, chọn `r=8` và `N=2^{14}` dùng bao nhiêu byte bộ nhớ chính?

**Đáp án:** `128×8×16.384=16.777.216 byte`, tức khoảng **16 MiB**, chưa kể overhead.

### Bài 11 — Tăng KDF cost tối đa?

Có nên cấu hình một lần hash tốn 2 GB RAM trong container 512 MB «để an toàn hơn» không?

**Đáp án:** không. Có thể khiến dịch vụ cạn RAM/DoS. Cần benchmark tham số phù hợp tải đồng thời và tài nguyên.

### Bài 12 — PBKDF2 là gì?

PBKDF2-HMAC-SHA256 có phải chỉ là SHA-256 một lần?

**Đáp án:** không. Nó dùng **cấu trúc dẫn xuất với nhiều vòng PRF/HMAC**, salt và tham số; số vòng cần theo chính sách hiện hành.

### Bài 13 — HKDF

Một người muốn dùng HKDF trực tiếp từ mật khẩu ngắn để lưu login hash. Vấn đề là gì?

**Đáp án:** HKDF không có mục tiêu chính là làm đoán mật khẩu yếu tốn chi phí; nên dùng **password KDF** cho mật khẩu người dùng.

### Bài 14 — bcrypt và byte

Mật khẩu dài 80 ký tự Unicode có chắc được bcrypt truyền thống dùng trọn không?

**Đáp án:** không. Nhiều bcrypt implementations có **giới hạn 72 byte** hoặc báo lỗi với đầu vào dài; UTF-8 có thể dùng nhiều byte mỗi ký tự. Cần chính sách xử lý đầu vào rõ.

### Bài 15 — Lưu tham số

Nếu chỉ lưu digest Argon2id mà không lưu salt/params, server có chắc xác minh đúng sau khi nâng version thư viện không?

**Đáp án:** không. Cần encoded hash/metadata đủ để biết thuật toán, version, tham số và salt đã dùng.

### Bài 16 — Rehash-on-login

Làm thế nào nâng từ bcrypt legacy sang Argon2id mà không biết mật khẩu của toàn bộ người dùng?

**Đáp án:** verify bằng bcrypt khi người dùng **đăng nhập với plaintext đúng**, rồi hash plaintext đó bằng Argon2id và cập nhật có điều kiện. Với người không đăng nhập lâu có thể cần reset theo policy.

### Bài 17 — Race khi reset

Login A định rehash hash cũ H1, nhưng reset B đã ghi H2. Nếu A ghi H3 vô điều kiện thì có thể xảy ra điều gì?

**Đáp án:** có thể **ghi đè mật khẩu mới** của người dùng. Cần compare-and-swap/version check ở DB.

### Bài 18 — Unicode

`strip()` trên mật khẩu trước khi hash và không làm vậy lúc verify có an toàn/đúng không?

**Đáp án:** không. Hai đường diễn giải byte khác nhau gây lỗi xác minh; không tự cắt khoảng trắng hay đổi case nếu chính sách không quy định.

### Bài 19 — CSPRNG

Vì sao không sinh salt bằng `random.randint()` với seed là thời gian?

**Đáp án:** generator dùng mô phỏng và seed dự đoán được không bảo đảm ngẫu nhiên mật mã. Dùng `secrets` hoặc API CSPRNG phù hợp.

### Bài 20 — So sánh digest

Tại sao nên dùng API verify của thư viện hoặc `compare_digest` thay cho so sánh byte tự viết?

**Đáp án:** giảm nguy cơ rò rỉ tương quan thời gian do dừng ở vị trí byte khác nhau. Nhưng không xóa mọi timing side channel của API.

### Bài 21 — Mật khẩu yếu và API rate limit

Nếu DB bị sao chép và attacker thử mật khẩu ngoại tuyến, rate limit ở login API có ngăn trực tiếp không?

**Đáp án:** không. Offline guessing diễn ra ngoài API; cần KDF mạnh, mật khẩu khó đoán và giảm rủi ro lộ DB.

### Bài 22 — Tài khoản không tồn tại

API trả «email này không tồn tại» và phản hồi nhanh hơn nhiều so với mật khẩu sai. Rủi ro gì?

**Đáp án:** **user enumeration** qua nội dung hoặc thời gian. Có thể dùng thông báo chung, dummy verification và rate limiting theo thiết kế, không coi một biện pháp đơn lẻ là đủ.

### Bài 23 — Token reset

Một token reset là UUID dự đoán được từ user ID và thời gian. Có phù hợp không?

**Đáp án:** không. Token phải sinh bằng CSPRNG với entropy đủ cao, ràng buộc mục đích/hạn dùng, một lần và có đường thu hồi.

### Bài 24 — Hash reset token

Vì sao có thể dùng SHA-256 cho digest của **reset token ngẫu nhiên 32 byte** nhưng không dùng SHA-256 đơn lẻ cho mật khẩu người dùng?

**Đáp án:** token ngẫu nhiên có entropy cao và khó đoán; password con người chọn thường thuộc không gian dự đoán được. Bảo đảm phụ thuộc cách sinh/giữ token và hệ thống xác minh.

### Bài 25 — Token dùng hai lần

Hai yêu cầu đặt lại mật khẩu dùng cùng token đồng thời. Điều kiện cần bảo vệ là gì?

**Đáp án:** **at most one consume** theo giao dịch/atomic state transition, không để cả hai cùng coi token còn mới và đổi mật khẩu.

### Bài 26 — API key với password hash

Một ứng dụng cần dùng API key gốc để gọi dịch vụ email bên ngoài. Nếu chỉ lưu hash một chiều của API key, có dùng key để gọi được không?

**Đáp án:** không thể phục hồi key từ hash. Nên lưu qua **secret manager hoặc cơ chế mã hóa** phù hợp và bảo vệ quyền lấy.

### Bài 27 — Environment variable

Đưa DB password vào environment variable có chắc mọi thành phần hệ thống không thể đọc nó không?

**Đáp án:** không. Process inspection/debug, logs, child process, container platform hoặc quyền quản trị có thể thấy. Environment là **kênh cấu hình**, không tự thay secret manager.

### Bài 28 — Git history

Đã xóa API key khỏi source ở commit mới. Key có lại an toàn không?

**Đáp án:** không. Có thể còn trong Git history, clone, CI logs hoặc artifacts; cần **thu hồi và cấp key mới**, rà soát việc sử dụng bất thường.

### Bài 29 — Least privilege

Một worker chỉ gửi email thông báo nhưng có quyền xóa mọi khóa học trong DB. Vì sao là thiết kế yếu?

**Đáp án:** quyền thừa làm tăng **blast radius** khi worker/credential bị chiếm. Cần cấp chỉ những quyền phục vụ chức năng.

### Bài 30 — KMS và secret manager

KMS có luôn thay thế mọi chức năng của secret manager trong việc cấp phát API key từ bên thứ ba không?

**Đáp án:** không. KMS tập trung quản lý/thao tác khóa mật mã theo policy; secret manager tập trung lưu/phân phối credential phiên bản. Khả năng tích hợp phụ thuộc sản phẩm.

### Bài 31 — Envelope encryption

Phân biệt KEK và DEK; vì sao đổi KEK có thể khác việc đổi DEK?

**Đáp án:** DEK mã hóa nội dung; KEK wrap/bảo vệ DEK. Có thể rewrap DEK bằng KEK mới mà không mã hóa lại toàn bộ dữ liệu, nếu thiết kế/ API hỗ trợ.

### Bài 32 — Rotation và revocation

Đã tạo K2, nhưng K1 vẫn có hiệu lực. K1 có tự bị thu hồi không?

**Đáp án:** không. **Rotation** chuyển sang bí mật mới; **revocation** làm vô hiệu bí mật cũ. Cần thực hiện cả hai theo kế hoạch.

### Bài 33 — Signing key lộ

Khóa ký K1 bị lộ nhưng hệ thống còn verify token K1 một tháng để bảo đảm UX. Rủi ro gì?

**Đáp án:** attacker có thể giả mạo những chữ ký/token trong phạm vi key/validator; cần xem **thu hồi khẩn cấp**, dù có thể làm người dùng phải xác thực lại.

### Bài 34 — Log và tracing

Một trace chứa Authorization header và URL reset token. Điều này có thể bị coi là lộ secret không?

**Đáp án:** có. Trace/log thường có nhiều reader và retention dài; cần redaction, giảm phạm vi/retention, điều tra và thu hồi token/credential nếu bị truy cập ngoài ý muốn.

### Bài 35 — Backup mất khóa

Một backup mã hóa còn nguyên nhưng KEK/DEK cần thiết bị mất vĩnh viễn. Có thể chắc chắn khôi phục plaintext không?

**Đáp án:** không. Khôi phục phải tính cả **khóa và quyền truy cập khóa** theo kế hoạch, không chỉ sao lưu ciphertext.

### Bài 36 — Phân biệt chính sách bảo mật

Hãy đề xuất phương án cho nền tảng học tập gồm học viên đăng nhập, worker chấm bài, API email và lưu trữ tệp riêng tư.

**Gợi ý:** password hash Argon2id/scrypt phù hợp với salt riêng và rate limit/MFA; worker dùng workload identity và DB credential quyền tối thiểu; API email key trong secret manager có rotation; dữ liệu riêng tư mã hóa bằng AEAD/khóa được quản lý bởi KMS theo mô hình; audit, backup/recovery, không log secrets và test reset/revocation.

## 39. Bảng kiểm xây dựng hệ thống xác thực bằng mật khẩu

1. **Mô hình đe dọa:** đã xét offline DB leak, online guessing, phishing và runtime compromise?
2. **Plaintext:** mật khẩu không được lưu/log/trả lại trong API?
3. **Thuật toán:** dùng password hashing/KDF phù hợp, không dùng MD5/SHA đơn lẻ?
4. **Salt:** riêng cho từng hash, sinh bằng CSPRNG và lưu đúng định dạng?
5. **Pepper:** nếu có, được bảo vệ **ngoài DB**, có version/rotation/recovery?
6. **Tham số:** memory/time/iterations và concurrency được benchmark trong môi trường thật?
7. **Định dạng:** hash lưu algorithm/version/params/salt/digest đủ để verify về sau?
8. **Input:** Unicode, whitespace, tối đa byte và encoding có chính sách nhất quán?
9. **Không truncate:** không lặng lẽ cắt mật khẩu hoặc đổi case?
10. **Độ mạnh:** kiểm tra mật khẩu thường gặp/bị lộ theo cách bảo vệ privacy?
11. **Rate limiting:** có kiểm soát online guessing và áp trên mọi instance?
12. **Tài nguyên:** giới hạn password length/request size và KDF concurrency chống DoS?
13. **Enumeration:** thông báo và độ trễ các đường lỗi có được xem xét?
14. **So sánh:** dùng verifier/constant-time comparison thích hợp?
15. **Account policy:** khóa, MFA, xác minh email và session revocation có hiệu lực?
16. **Rehash:** nâng cấp thuật toán/tham số khi verify thành công, tránh race?
17. **Legacy:** có lộ trình bỏ MD5/SHA/bcrypt yếu và không lưu song song hash yếu?
18. **Reset:** token ngẫu nhiên, hết hạn, purpose-bound, một lần, không log?
19. **Recovery:** xử lý session và đổi credential sau reset đúng policy?
20. **Breach response:** có kế hoạch khi lộ DB hash, pepper hoặc tài khoản bị chiếm?
21. **Audit:** log sự kiện bảo mật đủ dùng mà không chứa bí mật?
22. **Quyền DB:** chỉ service có nhu cầu hợp lệ được đọc password hashes?
23. **Backup:** bản backup chứa hash/credential được bảo vệ và kiểm soát retention?
24. **Kiểm thử:** có test salt uniqueness, mismatch, invalid hash, Unicode, rehash race và concurrent reset?

## 40. Bảng kiểm quản lý bí mật vận hành

1. **Kiểm kê:** mỗi key/token/password có owner, mục đích, environment và phạm vi quyền?
2. **Nguồn cấp:** sinh bởi CSPRNG, provider hoặc cơ chế identity đáng tin?
3. **Không hard-code:** không nằm trong source, mobile app, image layer hay tài liệu công khai?
4. **Kho lưu:** secret manager/KMS/HSM hoặc cơ chế bảo vệ tương ứng?
5. **Workload identity:** cấp credential ngắn hạn và scope hẹp khi có thể?
6. **Least privilege:** ứng dụng không nhận quyền rộng hơn nhiệm vụ?
7. **Tách môi trường:** dev/staging/prod không dùng chung bí mật có quyền production?
8. **Access control:** quyền đọc secret tách quyền dùng key khi phù hợp?
9. **Audit:** ai, lúc nào, dùng quyền gì, đã thay đổi phiên bản nào?
10. **Distribution:** cách đưa secret vào runtime không lộ qua log/metadata/child process?
11. **CI/CD:** job từ nguồn không tin cậy không thể đọc production secrets?
12. **Secrets scanning:** repository, lịch sử commit và artifact được kiểm tra?
13. **Rotation:** có key ID, thời hạn, bước chuyển và khả năng tồn tại song song khi cần?
14. **Revocation:** tạo key mới không thay thế bước thu hồi key cũ?
15. **Connection pools:** service làm mới credential và kết nối ra sao?
16. **Signing keys:** verifier chấp nhận đúng algorithm/key ID, có xử lý compromise?
17. **Encryption:** quản lý KEK/DEK/nonce/AEAD theo đặc tả, không tự viết mật mã?
18. **Backup keys:** khôi phục khóa và dữ liệu đã được diễn tập trong phạm vi an toàn?
19. **Logs/traces:** password, Authorization, reset token, private key không lọt vào?
20. **Monitoring:** có alert cho truy cập bí mật bất thường/rotation failure?
21. **Incident response:** đã định nghĩa ai có quyền revoke, liên hệ provider, điều tra và thông báo?
22. **Cleanup:** secret cũ trong cache, backup, lịch sử và máy test được xử lý theo policy?
23. **Third-party:** nhà cung cấp có quy trình cấp/thu hồi, scope và audit thích hợp?
24. **Test failure:** ứng dụng xử lý secret manager unavailable hoặc expired credential theo hướng fail closed?

## 41. Tổng kết: bảo mật mật khẩu và bí mật là một hệ thống nhiều lớp

**Mật khẩu người dùng** cần được xử lý theo mô hình khác **API key hoặc private key**. Khi chỉ cần xác minh, hãy dùng **password hashing/KDF phù hợp với salt riêng**, lưu đủ thuật toán và tham số để verify và nâng cấp theo thời gian. Salt **không cần giữ bí mật**; pepper nếu có là **bí mật bổ sung** phải quản lý bên ngoài DB. Argon2id và scrypt chú ý tới chi phí bộ nhớ, PBKDF2 có chi phí lặp HMAC, bcrypt có những giới hạn tương thích riêng. **SHA-256 một lần, mã hóa có thể giải mã và tự sáng chế thuật toán** không phải lựa chọn tương đương.

**Đăng nhập an toàn** còn cần mật khẩu khó đoán, bảo vệ online guessing, giới hạn tài nguyên KDF, xử lý enumeration, MFA/passkeys, reset token ngẫu nhiên một lần và cơ chế rehash không ghi đè mật khẩu vừa đổi. Chữ **«đã băm»** không tự đồng nghĩa một kho account an toàn trước mọi rủi ro.

**Bí mật vận hành** như API key, token, DB credential và khóa ký/mã hóa phải có vòng đời đầy đủ: **cấp phát → lưu trữ → phân quyền → sử dụng → audit → luân chuyển → thu hồi → tiêu hủy/khôi phục theo chính sách**. Secret manager, KMS và HSM có vai trò bổ sung; environment variable giúp cấu hình nhưng không tự bảo vệ secret. Một key bị commit vào Git phải **bị thu hồi**, không chỉ được xóa khỏi file mới. Mã hóa backup phải đi kèm **kế hoạch bảo vệ và phục hồi khóa**.

Trong nền tảng học tập, các nguyên tắc này bảo vệ nhiều lớp khác nhau: tài khoản học viên khỏi tấn công đoán mật khẩu, API chấm bài khỏi credential quá quyền, thông báo khỏi lạm dụng email key, và dữ liệu riêng tư khỏi mất kiểm soát khóa. **Giới hạn quyền, bảo vệ kênh, theo dõi bất thường và ứng phó sự cố** quan trọng không kém lựa chọn thuật toán.

**Ghi nhớ:** **password hash không phải encryption; salt không phải pepper; KDF chống đoán mật khẩu khác HKDF dẫn xuất khóa; rotation không tự là revocation**. Hãy chọn thuật toán đã được đánh giá, lưu đủ metadata, tạo ngẫu nhiên bằng CSPRNG, không để bí mật trong source/log, cấp quyền tối thiểu và kiểm thử cả những đường lỗi. Bảo mật tốt là một **hợp đồng từ thuật toán tới vận hành**, không phải chỉ một lời gọi `hash()`.
