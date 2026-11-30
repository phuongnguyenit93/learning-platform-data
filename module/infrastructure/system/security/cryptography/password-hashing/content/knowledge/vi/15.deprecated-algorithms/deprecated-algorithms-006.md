# Mã hóa thay cho KDF

**Mã hóa mật khẩu để lưu trong cơ sở dữ liệu rồi giải mã khi đăng nhập không phải phương án thay thế thích hợp cho password KDF.** Mã hóa (*encryption*) được thiết kế để người có khóa hợp lệ **khôi phục được plaintext**. Ngược lại, khi một ứng dụng chỉ cần kiểm tra người dùng có nhập đúng mật khẩu hay không, nó thường **không cần khôi phục mật khẩu gốc**: ứng dụng có thể lưu một bản ghi dẫn xuất bằng password KDF có salt riêng và xác minh mật khẩu ứng viên mỗi lần đăng nhập.

Trong chương **Thuật toán lỗi thời** của module `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING`, bài này giải thích vì sao **“dùng AES để lưu mật khẩu”** là một sai lầm thiết kế thường gặp, nó khác gì với dùng SHA-256 trực tiếp hoặc các thuật toán password hashing chuyên dụng, và cách chuyển đổi những hệ thống cũ. Mục tiêu rộng hơn là lưu và xác minh mật khẩu an toàn trước **dò đoán ngoại tuyến**, so sánh **Argon2id, bcrypt, scrypt, PBKDF2**, sử dụng salt đúng cách, hiệu chỉnh chi phí và bảo vệ luồng đăng nhập.

> **Phạm vi:** ở đây, “mật khẩu” chủ yếu là **mật khẩu người dùng dùng để xác thực với chính ứng dụng**. Có những tình huống hệ thống buộc phải lấy lại một bí mật để gửi tới dịch vụ khác hoặc giải mã dữ liệu; khi ấy có thể cần **mã hóa có xác thực và quản lý khóa**. Tình huống đó khác với việc lưu mật khẩu đăng nhập của người dùng để so khớp.

## 1. Hai nhu cầu khác nhau: xác minh hay khôi phục?

Giả sử người dùng tạo tài khoản với mật khẩu `P`. Lần đăng nhập tiếp theo, ứng dụng nhận một mật khẩu ứng viên `P'`. Nhu cầu của ứng dụng là trả lời câu hỏi:

> “`P'` có phải là mật khẩu hợp lệ cho tài khoản này không?”

**Ứng dụng không cần trả lời**: “Mật khẩu gốc `P` là chuỗi gì để đọc, hiển thị hoặc gửi đi?”

### Cách dùng mã hóa để lưu mật khẩu — không nên dùng cho xác thực thông thường

```text
Đăng ký:
  Mật khẩu P + khóa K --> Encrypt_K(P) --> ciphertext lưu trong DB

Đăng nhập:
  ciphertext + khóa K --> Decrypt_K(ciphertext) --> P
  So sánh P với mật khẩu ứng viên P'
```

Sơ đồ này tạo ra **một đường dẫn có thể khôi phục mọi mật khẩu gốc** khi có quyền dùng khóa. Ngay cả khi thuật toán mã hóa là AES-GCM mạnh và nonce được dùng đúng, đặc tính *giải mã được* vẫn tồn tại theo thiết kế.

### Cách dùng password KDF — phù hợp cho việc xác minh

```text
Đăng ký:
  Mật khẩu P + salt ngẫu nhiên S + tham số chi phí C
                |
                v
            Password KDF
                |
                v
  Lưu {algorithm, params, salt, derived_hash}

Đăng nhập:
  Mật khẩu ứng viên P' + salt/tham số từ bản ghi
                |
                v
            Password KDF / verify
                |
                v
  Kết quả xác minh đúng/sai; không giải mã ra P
```

Password KDF không có **khóa giải mã** biến password hash thành plaintext. Tuy vậy, hash **không phải phép bảo vệ tuyệt đối**: nếu mật khẩu yếu, đối tượng tấn công có bản dump hash và salt vẫn có thể thử ứng viên ngoại tuyến. Chính vì vậy KDF phải có **chi phí phù hợp** và người dùng cần mật khẩu khó đoán, duy nhất.

## 2. Vì sao “AES-256 mạnh hơn hash” là so sánh sai?

AES-256 là thuật toán mã hóa đối xứng dùng **khóa 256 bit**. Điều đó nói về độ dài khóa AES, **không có nghĩa mật khẩu người dùng đã nhận 256 bit entropy** và cũng không có nghĩa lưu mật khẩu bằng AES an toàn hơn lưu bằng Argon2id.

| Thuộc tính | Mã hóa có khóa, ví dụ AES-GCM | Password hashing bằng KDF, ví dụ Argon2id |
| --- | --- | --- |
| Mục tiêu chính | Giữ bí mật dữ liệu nhưng cho phép người được cấp khóa **giải mã** | Kiểm tra mật khẩu ứng viên mà **không cần lưu plaintext có thể lấy lại** |
| Đầu vào | Plaintext, khóa, nonce và các tham số chế độ mã hóa | Mật khẩu, salt và tham số chi phí |
| Đầu ra cần lưu | Ciphertext, nonce, authentication tag, metadata khóa | Hash dẫn xuất, salt, thuật toán, phiên bản và tham số chi phí |
| Đọc lại mật khẩu gốc | **Có thể**, khi có khóa và dữ liệu mã hóa hợp lệ | Không có thao tác giải mã; chỉ có thể **đoán rồi xác minh** |
| Giả định bảo mật chính | Khóa phải còn bí mật; nonce/chế độ mã hóa phải sử dụng đúng | Salt riêng, mật khẩu khó đoán, KDF/chi phí phù hợp |
| Rủi ro khi mất khóa bí mật | Có thể mất tính bí mật của **mọi ciphertext** dưới khóa đó | KDF không có khóa giải mã chung như vậy; nếu dùng pepper thì pepper cần đánh giá riêng |
| Chi phí thử một mật khẩu ứng viên | Mã hóa/giải mã thường được thiết kế **nhanh** | KDF được thiết kế **tốn tài nguyên có chủ đích** |

Vấn đề nằm ở **mô hình sử dụng**, không phải do AES là một thuật toán yếu. AES-GCM vẫn là một cơ chế mã hóa có xác thực phù hợp trong nhiều trường hợp **cần giải mã**. Nhưng khi chỉ cần kiểm tra mật khẩu đăng nhập, khả năng giải mã plaintext tạo ra một rủi ro và đặc quyền không cần thiết.

**Không tồn tại quy tắc “mã hóa cộng SHA-256 là tốt hơn Argon2id”** nếu các bước được ghép tùy ý. Cần xác định đúng mục tiêu, mô hình đe dọa, thao tác nào được phép và dữ liệu nào cần được giữ lại.

## 3. Mô hình đe dọa: lộ database khác với lộ khóa

Những vụ lộ dữ liệu khác nhau có thể khiến thiết kế lưu mật khẩu thất bại theo các cách khác nhau.

| Sự cố | Nếu lưu mật khẩu có thể giải mã | Nếu lưu password hash bằng KDF có salt riêng |
| --- | --- | --- |
| **Chỉ lộ database**, khóa mã hóa thực sự tách biệt và chưa bị lấy | Ciphertext có thể vẫn giữ bí mật trong mô hình bảo mật của thuật toán và quản lý khóa; cần điều tra đường truy cập khóa | Kẻ tấn công có hash/salt và có thể **thử ứng viên ngoại tuyến**, mỗi lần chịu chi phí KDF |
| **Database và khóa mã hóa đều lộ** | Đối tượng tấn công có thể giải mã các mật khẩu thuộc phạm vi khóa đó; hậu quả có thể xảy ra **hàng loạt** | Không có khóa giải mã chung để lấy lại plaintext; vẫn phải thử ứng viên, trừ khi mật khẩu bị lộ qua kênh khác |
| **Chiếm quyền gọi dịch vụ giải mã** dù khóa không xuất được | Có thể lợi dụng dịch vụ để yêu cầu giải mã ciphertext khi chính sách và quyền cho phép | Một dịch vụ verify cũng có thể bị lạm dụng để thử trực tuyến; cần giới hạn và giám sát |
| **Chiếm máy chủ đăng nhập khi người dùng nhập mật khẩu** | Có thể lấy plaintext trong lúc xử lý và chiếm phiên | Cũng có thể lấy plaintext trong lúc xử lý và chiếm phiên; KDF không bảo vệ được endpoint đã bị kiểm soát |
| **Lộ khóa mã hóa nhưng chưa lộ database** | Cần xoay khóa và đánh giá các bản sao ciphertext hiện có hoặc có thể bị lấy về sau | Password hash thông thường không phụ thuộc khóa mã hóa đó; tác động riêng nếu có pepper hoặc cơ chế phụ trợ |
| **Lộ backup chứa mã nguồn và khóa cấu hình** | Có thể mở rộng phạm vi giải mã nếu backup cũng chứa ciphertext | Cần đánh giá backup chứa hash/salt, secret và quyền truy cập có liên quan |

Điều này **không** có nghĩa bản dump hash là vô hại. Với password KDF, kẻ tấn công vẫn có thể dùng phần cứng mạnh và từ điển mật khẩu để thử ngoại tuyến. Một bản ghi dùng mật khẩu yếu và tham số KDF quá nhẹ có thể bị tìm ra nhanh. **Password hashing giảm thiệt hại theo cơ chế khác với mã hóa**: nó bỏ khả năng giải mã trực tiếp và cố tình làm tăng chi phí kiểm tra ứng viên.

### Tại sao một khóa chung gây rủi ro lan rộng?

Giả sử ứng dụng mã hóa mọi mật khẩu bằng **cùng khóa `K`**. Chừng nào khóa được bảo vệ và chỉ thành phần tin cậy mới có thể sử dụng, database có thể không cho kẻ tấn công đọc được mật khẩu. Nhưng khi `K` bị tiết lộ cùng ciphertext, các mật khẩu trong phạm vi đó đều có thể **bị khôi phục** bằng cơ chế giải mã thông thường.

Tách khóa theo môi trường, tenant hoặc bản ghi có thể giảm phạm vi ảnh hưởng, nhưng **không thay đổi bản chất rằng mật khẩu có đường giải mã**. Thêm một hệ thống quản lý khóa phức tạp chỉ để xác minh `P'` không phải lựa chọn mặc định khi có thể dùng password KDF.

## 4. Mã hóa nhanh không làm một mật khẩu yếu khó đoán hơn

Mã hóa đối xứng được thiết kế để xử lý dữ liệu hiệu quả. Password KDF lại **cố tình tốn thời gian và/hoặc bộ nhớ** để việc thử nhiều mật khẩu ứng viên trở nên đắt đỏ.

Một hiểu nhầm phổ biến là:

> “Nếu mật khẩu được mã hóa bằng AES-256 thì kẻ tấn công phải tìm khóa AES-256, nên mật khẩu yếu cũng an toàn tương đương 256 bit.”

Lập luận này bỏ qua hai điều:

1. Nếu đối tượng tấn công có quyền sử dụng/khôi phục **khóa AES**, họ không cần brute-force 256 bit khóa: họ **giải mã dữ liệu đã lưu**.
2. Nếu khóa AES được **dẫn xuất từ mật khẩu yếu** bằng một phép biến đổi nhanh hoặc seed dự đoán được, chi phí tấn công có thể bị giới hạn bởi không gian mật khẩu hoặc seed yếu, chứ không phải độ dài khóa AES.

Ví dụ, từ một PIN sáu chữ số ngẫu nhiên đều chỉ có `10^6` ứng viên (khoảng **19,9 bit entropy**). Việc dẫn xuất một khóa AES 256 bit từ PIN không tự biến `10^6` khả năng thành `2^{256}` khả năng độc lập. Khi đối thủ có dữ liệu giúp kiểm tra ứng viên, họ có thể ưu tiên thử các PIN khả dĩ.

**Password KDF không tăng entropy của mật khẩu**, nhưng làm **tăng chi phí của mỗi lần thử**. Salt riêng làm giảm khả năng tiền tính toán hoặc dùng lại phép tính giữa nhiều bản ghi; KDF như Argon2id/scrypt làm tốn thêm RAM và tính toán, trong khi bcrypt/PBKDF2 chủ yếu tăng chi phí tính theo mô hình của từng thuật toán.

## 5. Cũng đừng thay mã hóa bằng hash nhanh đơn lẻ

Khi phát hiện việc lưu mật khẩu bằng AES là sai mục đích, một cách sửa quá vội là đổi sang `SHA256(password)` hoặc `SHA256(salt || password)`. Điều đó loại bỏ đường giải mã trực tiếp nhưng vẫn tạo ra **hash quá nhanh để bảo vệ mật khẩu** khi kẻ tấn công có database.

| Cách lưu | Có giải mã lấy lại plaintext? | Vấn đề chính |
| --- | --- | --- |
| `AES-GCM_Encrypt(K, password)` | Có, khi dùng được `K` | Khả năng giải mã mật khẩu hàng loạt nếu khóa hoặc quyền giải mã bị chiếm |
| `SHA256(password)` | Không có giải mã chuẩn | Tính quá nhanh; không có salt riêng; hash giống nhau cho mật khẩu giống nhau |
| `SHA256(salt || password)` | Không có giải mã chuẩn | Salt riêng giúp tách bản ghi nhưng phép thử từng ứng viên vẫn rất nhanh |
| `PBKDF2-HMAC(password, salt, iterations)` | Không | Có salt và tăng công việc CPU; cần số vòng lặp được hiệu chỉnh |
| `bcrypt(password, salt, cost)` | Không | Có salt và cost; nhiều triển khai có giới hạn **72 byte đầu vào** |
| `scrypt(password, salt, N, r, p)` | Không | Có chi phí bộ nhớ/tính toán; phải cấu hình và kiểm soát tải |
| `Argon2id(password, salt, m, t, p)` | Không | Có chi phí bộ nhớ/tính toán có thể điều chỉnh; thường phù hợp cho hệ thống mới |

**Argon2id** thường là lựa chọn tốt khi môi trường và thư viện cho phép. **scrypt** có thể phù hợp với yêu cầu kỹ thuật hoặc tương thích. **bcrypt** có thể được duy trì khi di chuyển dữ liệu legacy, nhưng cần hiểu giới hạn byte. **PBKDF2** có thể được chọn do yêu cầu tuân thủ, tương thích hoặc giới hạn nền tảng, với số vòng được rà soát định kỳ.

Không có một cấu hình nào đúng cho mọi máy chủ. Ngoài chi phí chống dò đoán ngoại tuyến, hệ thống còn phải xử lý xác minh đồng thời, giới hạn tài nguyên, từ chối dịch vụ, quản lý phiên và độ trễ đăng nhập.

## 6. Salt của password KDF khác nonce/IV của mã hóa

Việc cả password hashing và mã hóa đều sử dụng các giá trị trông “ngẫu nhiên” dễ dẫn đến nhầm lẫn. **Salt, nonce/IV và khóa mã hóa có vai trò khác nhau.**

| Thành phần | Dùng ở đâu? | Vai trò | Có bí mật không? |
| --- | --- | --- | --- |
| **Salt** | Password KDF như Argon2id/PBKDF2/scrypt/bcrypt | Tách biệt các phép dẫn xuất giữa bản ghi, hạn chế tiền tính toán | Không |
| **Nonce/IV** | Chế độ mã hóa như AES-GCM | Bảo đảm yêu cầu về tính duy nhất/định dạng của thao tác mã hóa; tránh các hậu quả nghiêm trọng của việc tái sử dụng nonce | Không |
| **Khóa mã hóa** | AES-GCM hoặc AEAD khác | Cho phép mã hóa/giải mã khi có quyền | **Có** |
| **Pepper** (tùy thiết kế) | Lớp bảo vệ bổ sung cho password hashing | Tăng bảo vệ nếu database bị lộ nhưng pepper còn bí mật | **Có** |

Với **AES-GCM**, không được tái sử dụng **cùng nonce với cùng khóa**: đó có thể là lỗi mật mã nghiêm trọng ảnh hưởng tính bí mật và tính xác thực. Với salt, mục tiêu là sinh riêng ngẫu nhiên cho mỗi bản ghi KDF. Hai yêu cầu này khác nhau; **không lấy một trường `salt` rồi mặc nhiên xem nó là nonce phù hợp mọi chế độ mã hóa**.

Một số thiết kế mã hóa có thể dùng nonce theo bộ đếm hoặc sinh ngẫu nhiên tùy giao thức và cách quản lý khóa. Ngược lại, khi lưu mật khẩu, hãy để thư viện password KDF được bảo trì **sinh salt ngẫu nhiên riêng** hoặc dùng CSPRNG qua API đúng chuẩn.

### Lưu ý: AES-CBC, ECB và AES-GCM không phải tên có thể thay nhau

- **ECB** không che giấu mẫu dữ liệu lặp một cách an toàn cho các loại dữ liệu nói chung và không phải lựa chọn để lưu bí mật.
- **CBC** nếu sử dụng phải có thiết kế xác thực phù hợp, IV đúng và bảo vệ khỏi các lỗi như padding oracle; không nên phát minh sơ đồ mã hóa riêng.
- **GCM** là chế độ mã hóa có xác thực (*AEAD*), có yêu cầu quản lý nonce và khóa nghiêm ngặt.

Ngay cả khi dùng **AEAD đúng cách**, mã hóa vẫn cho phép giải mã plaintext khi có khóa hợp lệ. Không có chế độ AES nào tự biến việc lưu mật khẩu đăng nhập theo cách có thể khôi phục thành password hashing một chiều.

## 7. Có trường hợp nào phải mã hóa một bí mật giống mật khẩu không?

**Có, nhưng phải phân biệt mục đích.** Không phải mọi chuỗi được gọi là “password”, “token” hay “credential” đều có thể được thay bằng một hash không khôi phục được.

Ví dụ:

1. **Ứng dụng tích hợp với một hệ thống bên thứ ba cũ** buộc phải gửi lại một mật khẩu/API credential ở mỗi lần kết nối. Nếu không thể thay bằng OAuth, token có phạm vi hẹp hoặc ủy quyền khác, ứng dụng có thể cần **lưu bí mật có thể giải mã** để sử dụng.
2. **Tệp dữ liệu được mã hóa bằng khóa dẫn xuất từ passphrase**: ứng dụng cần dẫn xuất khóa để **giải mã tệp**, không phải để xác minh mật khẩu đăng nhập vào một tài khoản web.
3. **Khôi phục một bí mật vận hành** mà phần mềm phải trình cho một hệ thống khác: bí mật có thể cần lưu trong secret manager hoặc dưới dạng ciphertext có khóa quản lý bởi KMS/HSM.

Trong các trường hợp đó, áp dụng **mã hóa có xác thực (AEAD)**, quản lý khóa chặt chẽ, phân quyền tối thiểu, giám sát hoạt động giải mã, khả năng xoay/revoke secret, và chỉ giữ plaintext trong bộ nhớ trong thời gian cần thiết. Với hệ thống bên thứ ba, ưu tiên thiết kế **không phải lưu mật khẩu người dùng** nếu nhà cung cấp hỗ trợ phương thức xác thực tốt hơn.

**Những trường hợp này không phải lý do mã hóa mật khẩu đăng nhập của chính ứng dụng** nếu mục tiêu chỉ là kiểm tra mật khẩu do người dùng nhập.

### “Dùng PBKDF2 để tạo khóa AES” có khác “lưu password hash” không?

Có. PBKDF2, scrypt hoặc Argon2id có thể được dùng làm **KDF dẫn xuất khóa mã hóa** từ một passphrase trong một số thiết kế:

```text
Passphrase + salt của KDF + tham số
             |
             v
          Password KDF
             |
             v
          Khóa mã hóa
             |
             v
     AEAD_Encrypt(plaintext, nonce, khóa)
```

Ở đây, **mục đích của KDF là tạo khóa** để mã hóa/giải mã dữ liệu. Muốn mở tệp, người dùng cung cấp đúng passphrase để dẫn xuất lại khóa. Cần có salt KDF, tham số được lưu, nonce AEAD độc lập theo giao thức và tag xác thực.

Không được hiểu sơ đồ này là “mã hóa chính mật khẩu người dùng rồi lưu ciphertext để so khớp” trong dịch vụ đăng nhập. Dùng PBKDF2 để tạo khóa AES cũng **không tự xóa rủi ro mật khẩu yếu**: nếu kẻ tấn công có ciphertext, salt và metadata để thử, họ có thể kiểm tra ứng viên ngoại tuyến với chi phí mỗi lần phụ thuộc KDF.

## 8. Ví dụ thiết kế sai và thiết kế đúng cho tài khoản

### Phản ví dụ: cơ sở dữ liệu lưu mật khẩu có thể giải mã

```python
# PSEUDOCODE - ANTI-PATTERN; KHÔNG triển khai cho password login.
def register_bad(user_id, password):
    ciphertext = encrypt_with_server_key(password)
    users.store(user_id, ciphertext)

def login_bad(user_id, candidate):
    saved_ciphertext = users.load(user_id)
    actual_password = decrypt_with_server_key(saved_ciphertext)
    return compare(actual_password, candidate)
```

Vấn đề không chỉ là độ mạnh của `encrypt_with_server_key`. Nếu máy chủ hoặc người quản trị có khả năng giải mã, **mật khẩu gốc của nhiều người dùng có thể bị khôi phục**, dù ứng dụng chỉ cần giá trị đúng/sai. Khóa thường phải được triển khai tới ít nhất một thành phần có quyền dùng nó, tạo thêm một bề mặt tấn công.

### Ví dụ: lưu hash bằng Argon2id với salt riêng

Ví dụ Python sau dùng thư viện `argon2-cffi`. Nó tạo password hash có **salt ngẫu nhiên riêng**, mã hóa thuật toán/phiên bản/tham số vào chuỗi và dùng API xác minh đúng chức năng:

```python
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from argon2.low_level import Type

# Tham số minh họa; kiểm tra khuyến nghị và benchmark trên hạ tầng thật.
hasher = PasswordHasher(
    type=Type.ID,        # Argon2id
    memory_cost=65536,  # KiB = 64 MiB mỗi phép hash
    time_cost=3,
    parallelism=1,
)


def create_password_record(password: str) -> str:
    # Thư viện tự sinh salt mới cho bản ghi mới.
    return hasher.hash(password)


def verify_password(candidate: str, encoded_record: str) -> bool:
    try:
        return hasher.verify(encoded_record, candidate)
    except (InvalidHashError, VerificationError):
        return False


record = create_password_record("demo-only-not-a-real-password")
assert verify_password("demo-only-not-a-real-password", record)
assert not verify_password("incorrect-password", record)

# Chỉ xét nâng cấp sau khi đã xác minh đúng mật khẩu.
if verify_password("demo-only-not-a-real-password", record):
    if hasher.check_needs_rehash(record):
        new_record = create_password_record(
            "demo-only-not-a-real-password"
        )
        # Trong hệ thống thật: cập nhật DB nguyên tử/có điều kiện.
```

**Điểm cần lưu ý:**

- `hash()` tạo salt ngẫu nhiên riêng và trả về chuỗi chứa metadata; `verify()` sử dụng salt/tham số từ bản ghi đã lưu, **không sinh salt mới để xác minh**.
- `check_needs_rehash()` giúp nhận biết bản ghi cần nâng cấp theo chính sách hiện tại, nhưng phải **xác minh mật khẩu trước**, rồi tạo hash mới từ mật khẩu hợp lệ.
- Không lưu mật khẩu trong log, URL, trace, event analytics hoặc bản ghi lỗi. Mã ví dụ chỉ dùng dữ liệu giả, không phải luồng production hoàn chỉnh.
- Chi phí 64 MiB, `t=3`, `p=1` chỉ để minh họa cách cấu hình; cần đo độ trễ, CPU, RAM, số lượt xác minh đồng thời và nguy cơ DoS.
- `verify()` không thay thế chống credential stuffing, MFA, kiểm soát phiên, bảo vệ reset hoặc phát hiện hành vi bất thường.

Khác với phản ví dụ mã hóa, **database không có ciphertext của mật khẩu có thể giải mã**. Nếu bị lộ, đối tượng tấn công vẫn có thể thử mật khẩu ứng viên nhưng phải chạy KDF với chi phí và salt của từng bản ghi.

## 9. Chuyển đổi hệ thống cũ: từ password encryption sang password KDF

Khi phát hiện hệ thống đang mã hóa mật khẩu người dùng để xác minh, không nên chỉ sửa một hàm `verify`. Cần xem đây là **di chuyển dữ liệu xác thực nhạy cảm**, có mô hình đe dọa và kế hoạch kiểm soát tác động.

### 9.1. Khảo sát cách lưu và nơi khóa tồn tại

Ghi nhận:

- Thuật toán và chế độ mã hóa thực tế; cách lưu nonce/IV, tag, khóa và phiên bản khóa.
- Mật khẩu có bị chuẩn hóa, cắt hoặc thay đổi ký tự trong quá trình đăng ký/đăng nhập không?
- Khóa mã hóa có nằm trong source code, file cấu hình, môi trường, secret manager, KMS/HSM hay được chia sẻ giữa nhiều dịch vụ?
- Ngoài database chính, có backup, bản sao kiểm thử, log, báo cáo hỗ trợ hoặc hệ thống ETL lưu ciphertext/plaintext không?
- Có bằng chứng **khóa hoặc quyền giải mã đã bị lộ** cùng database không? Nếu có, phải xử lý như sự cố bảo mật, không chỉ như một đợt refactor.

**Không trích xuất danh sách mật khẩu plaintext ra CSV, nhật ký, bảng tính hoặc hệ thống analytics** để “dễ chuyển đổi”. Nếu cần sử dụng một thời điểm plaintext khi di chuyển, hãy hạn chế nó trong vùng xử lý tin cậy, với quyền tối thiểu, không ghi log và không tạo bản sao trung gian.

### 9.2. Chọn một trong hai chiến lược chính

| Chiến lược | Cách hoạt động | Điều kiện và rủi ro |
| --- | --- | --- |
| **Di chuyển có kiểm soát trong môi trường tin cậy** | Thành phần được ủy quyền giải mã từng bản ghi rồi **ngay lập tức** tạo password hash mới bằng KDF/salt riêng; chỉ lưu hash mới | Chỉ thực hiện khi quy trình và quyền giải mã được đánh giá an toàn; tránh ghi plaintext; cần quản lý transaction, audit và bản sao lưu |
| **Chuyển dần khi người dùng đăng nhập hợp lệ** | Trong giai đoạn chuyển tiếp, luồng cũ xác minh ứng viên; nếu hợp lệ thì hash lại **chính mật khẩu vừa nhập** bằng KDF/salt mới | Không phải tài khoản nào cũng đăng nhập; phải giữ cơ chế legacy có thời hạn và có hướng reset cho tài khoản chưa chuyển |
| **Bắt buộc reset mật khẩu** | Không cần tiếp tục giải mã dữ liệu legacy để tạo hash mới; người dùng đặt mật khẩu qua kênh khôi phục an toàn | Phù hợp hơn khi khóa/plaintext có thể đã bị lộ, hoặc không thể tin tưởng cơ chế cũ; gây tác động vận hành |

Việc **di chuyển chủ động trong môi trường tin cậy** chỉ khả thi khi còn quyền giải mã plaintext hợp lệ, đủ quyền xử lý dữ liệu và không có rủi ro làm lộ mật khẩu mới qua quy trình. Không nhất thiết phải luôn chọn giải mã hàng loạt: với sự cố nghiêm trọng, **reset bắt buộc** có thể thích hợp hơn.

### 9.3. Luồng chuyển dần có thể biểu diễn như sau

```mermaid
flowchart TD
    A["Người dùng đăng nhập"] --> B["Đọc metadata password record"]
    B --> C{"Định dạng bản ghi"}
    C -->|KDF mới| D["Verify bằng KDF và salt đã lưu"]
    C -->|Ciphertext legacy| E["Xác minh qua cơ chế legacy được kiểm soát"]
    E --> F{"Ứng viên hợp lệ?"}
    F -->|Không| G["Phản hồi lỗi chung, áp dụng chống lạm dụng"]
    F -->|Có| H["Hash lại mật khẩu ứng viên bằng Argon2id và salt mới"]
    H --> I["Ghi bản ghi mới nguyên tử/có điều kiện"]
    I --> J["Tiếp tục kiểm tra MFA / phiên"]
    D --> J
```

**Không** chỉ mã hóa lại ciphertext bằng khóa AES mới rồi coi là đã chuyển sang password hashing. Đó vẫn là lưu bí mật có thể giải mã. Ngược lại, **không** lấy ciphertext làm đầu vào của Argon2id rồi tưởng hash mới sẽ xác minh trực tiếp mật khẩu người dùng: đầu vào khi đăng nhập là mật khẩu gốc, không phải ciphertext cũ.

### 9.4. Hoàn tất chuyển đổi và loại bỏ đường giải mã

1. Ngừng tạo bản ghi mật khẩu có thể giải mã khi người dùng đăng ký hoặc đổi mật khẩu.
2. Theo dõi tỉ lệ bản ghi đã chuyển, tài khoản lỗi, tài khoản lâu không đăng nhập và các cơ chế legacy còn hoạt động.
3. Đặt thời hạn vô hiệu hóa luồng xác minh/giải mã cũ; người dùng chưa chuyển phải reset qua kênh an toàn.
4. Thu hồi quyền giải mã không còn cần; quản lý việc xóa bản ghi ciphertext cũ trong database và vòng đời backup theo chính sách. **Không thể thu hồi** những bản sao dữ liệu đã bị đối tượng tấn công lấy trước đó.
5. Nếu có dấu hiệu lộ khóa hoặc plaintext, đánh giá **buộc đổi mật khẩu**, thu hồi phiên và thông báo sự cố theo quy trình/pháp luật áp dụng.

Hệ thống sau chuyển đổi phải **không còn chức năng “xem mật khẩu hiện tại”**. Chức năng đúng khi quên mật khẩu là **đặt lại mật khẩu** sau khi xác minh quyền sở hữu tài khoản, không phải giải mã rồi gửi mật khẩu cũ qua email.

## 10. Salt, pepper và quản lý khóa sau chuyển đổi

Việc bỏ lưu ciphertext không có nghĩa hệ thống không còn secret nào ở phía máy chủ. Những secret khác vẫn có thể tồn tại: session-signing keys, API tokens, khóa mã hóa dữ liệu kinh doanh, pepper tùy thiết kế.

### Salt

Salt **không bí mật**, cần được sinh mới bằng **CSPRNG** cho từng password hash. Thư viện Argon2id, bcrypt, scrypt hoặc PBKDF2 có thể hỗ trợ tạo/lưu salt hoặc nhận salt qua API. Salt giúp các bản ghi có cùng mật khẩu thường có hash khác nhau và không dùng chung một kết quả thử đoán giữa các salt.

### Pepper

Pepper là **bí mật bổ sung**, có thể được kết hợp trong một sơ đồ password hashing đã được kiểm chứng. Nếu dùng pepper thì phải lưu và quản lý nó **tách khỏi database**, kiểm soát quyền sử dụng, theo dõi và có kế hoạch xoay khóa. Pepper **không thay thế** salt/KDF; khi cả pepper và database bị lộ, đối tượng tấn công lại có thể thử ứng viên theo sơ đồ đã dùng.

Việc dùng **khóa AES chung** để mã hóa mật khẩu không trở thành “dùng pepper” chỉ nhờ đổi tên khóa. Pepper là một yếu tố trong quy trình bảo vệ giá trị **dẫn xuất một chiều**, còn ciphertext của mật khẩu vẫn có thể giải mã khi có khóa tương ứng.

### Quản lý khóa đúng mục đích

Với dữ liệu **thật sự cần giải mã**, dùng secret manager/KMS/HSM, phân quyền tối thiểu, audit log và AEAD được cấu hình đúng. Với **mật khẩu đăng nhập**, dùng password KDF một chiều và loại bỏ đường giải mã không cần thiết. Hai chính sách bổ sung cho nhau nhưng **không hoán đổi**.

## 11. Bảo vệ luồng đăng nhập vẫn là yêu cầu bắt buộc

Di chuyển từ mã hóa sang Argon2id có thể giảm hậu quả khi database mật khẩu bị lộ, nhưng không tự bảo vệ toàn bộ quá trình xác thực.

| Rủi ro | Password KDF có giúp? | Biện pháp bổ sung |
| --- | --- | --- |
| **Dò đoán ngoại tuyến hash đã lộ** | Tăng chi phí mỗi phép thử; salt riêng cô lập các bản ghi | Mật khẩu ngẫu nhiên dài, tham số KDF phù hợp, kiểm soát lộ dữ liệu |
| **Mật khẩu phổ biến/đã rò rỉ** | Mỗi lần thử đắt hơn nhưng ứng viên có thể được ưu tiên thử sớm | Kiểm tra danh sách mật khẩu phổ biến/bị lộ, hỗ trợ password manager |
| **Credential stuffing** | Không ngăn việc dùng mật khẩu plaintext đã lộ ở nơi khác | Mật khẩu duy nhất cho mỗi tài khoản, MFA/passkey, giám sát bất thường |
| **Phishing** | Không ngăn người dùng nhập mật khẩu vào trang giả | Passkey/WebAuthn, bảo vệ giao diện, giáo dục và phát hiện giả mạo |
| **Brute force trực tuyến** | KDF làm máy chủ tốn tài nguyên cho mỗi verify | Rate limiting, quota, kiểm soát đồng thời, chống bot |
| **Lộ plaintext qua log/trace** | Không | Không ghi request body chứa mật khẩu, redaction, kiểm toán log |
| **Đánh cắp phiên/token** | Không | Cookie/refresh token an toàn, xoay và thu hồi phiên |
| **Khôi phục mật khẩu yếu** | Không | Token reset một lần, thời hạn ngắn, xác minh quyền sở hữu và chống lạm dụng |

**KDF có chi phí cao** cũng có thể bị lợi dụng làm cạn CPU/RAM nếu kẻ tấn công gửi nhiều yêu cầu xác minh. Đặt giới hạn số phép KDF chạy đồng thời, giám sát phân vị độ trễ và thử tải trước khi tăng `memory_cost` hoặc số vòng tính. Không đánh đổi toàn bộ tính sẵn sàng của dịch vụ để theo đuổi một bộ tham số càng lớn càng tốt.

## 12. Tình huống thực hành: “Mật khẩu được bảo mật bằng AES-256”

**Bối cảnh:** một ứng dụng quảng bá “mật khẩu của bạn được mã hóa AES-256”, lưu `ciphertext` trong bảng `users`, còn khóa AES được đặt trong biến môi trường của các máy chủ đăng nhập. Lúc xác minh, code giải mã ciphertext để so sánh với chuỗi người dùng nhập. Một ngày, bộ phận vận hành phát hiện bản sao database bị truy cập trái phép; chưa rõ biến môi trường trên máy chủ có lộ hay không.

**Câu hỏi phân tích:**

1. Có thể kết luận mọi mật khẩu plaintext đã lộ ngay chỉ vì database ciphertext bị sao chép không?
2. Tại sao tuyên bố “AES-256” không đủ để khẳng định đây là cách lưu mật khẩu đăng nhập phù hợp?
3. Nếu kẻ tấn công lấy được cả khóa AES và bản sao database, hậu quả khác gì so với một bản dump Argon2id có salt riêng?
4. Nếu nhóm phát triển đổi sang `SHA256(password)` và bỏ AES, hệ thống đã xử lý đúng nguy cơ thử mật khẩu ngoại tuyến chưa?
5. Nên chuyển dữ liệu sang Argon2id bằng cách nào và khi nào cần đặt lại mật khẩu?

**Phân tích:**

- Nếu database bị lộ nhưng **khóa AES vẫn bí mật**, ciphertext có thể chưa bị giải mã; phải điều tra chế độ mã hóa, nonce, quyền truy cập khóa, bản sao lưu và phạm vi sự cố. Không có đủ bằng chứng để khẳng định tất cả mật khẩu đã lộ ngay.
- Vấn đề của thiết kế nằm ở việc **cho phép khôi phục plaintext hàng loạt** trong khi ứng dụng chỉ cần xác minh đúng/sai. Sức mạnh của AES không xóa đường giải mã đó.
- Nếu kẻ tấn công có cả khóa hợp lệ và ciphertext, họ có thể giải mã những mật khẩu trong phạm vi ảnh hưởng. Với Argon2id, salt và hash không cung cấp thao tác giải mã tương đương; đối tượng tấn công phải thử ứng viên và trả chi phí mỗi lần.
- `SHA256(password)` quá nhanh và không có salt riêng; cần một password KDF chuyên dụng với salt ngẫu nhiên và tham số được hiệu chỉnh.
- Nhóm vận hành cần bảo toàn bằng chứng, cô lập đường truy cập bị xâm phạm, đánh giá khả năng lộ khóa và plaintext; chọn **di chuyển có kiểm soát**, **rehash sau đăng nhập hợp lệ** hoặc **reset bắt buộc** theo rủi ro. Khi di chuyển, không xuất danh sách plaintext ra file trung gian, không cho tiếp tục truy cập chức năng giải mã sau khi hoàn tất.

**Kết quả mong muốn:** các tài khoản được bảo vệ bằng password hash một chiều với salt riêng; ứng dụng có thể xác minh đúng/sai, nâng cấp cost khi cần và **không có API lấy lại mật khẩu hiện tại**. Tài khoản có nguy cơ lộ plaintext cần chính sách đổi mật khẩu/thu hồi phiên tương ứng.

## 13. Những ngộ nhận cần tránh

**“AES-256 mạnh hơn Argon2id vì có 256 bit.”** Hai thuật toán có mục tiêu khác nhau. 256 bit là chiều dài khóa AES, không phải entropy của mật khẩu; Argon2id tạo chi phí cố ý để xác minh ứng viên mà không cần lưu bản có thể giải mã.

**“Chỉ cần giữ khóa AES trên server khác thì lưu mật khẩu mã hóa là tối ưu.”** Tách khóa giúp giảm rủi ro một số kiểu lộ database, nhưng vẫn có đường giải mã hàng loạt và phải quản trị quyền sử dụng khóa. Nếu ứng dụng chỉ cần xác minh, password KDF thường thích hợp hơn.

**“Mã hóa bằng AES-GCM có authentication tag nên cũng là password hash.”** Tag của AEAD dùng xác thực ciphertext theo cơ chế mã hóa; vẫn **giải mã được plaintext** khi có khóa đúng. Không phải password hash một chiều.

**“Dùng PBKDF2 tạo khóa AES tức là PBKDF2 không phải thuật toán password hashing.”** PBKDF2 là KDF có thể dùng để dẫn xuất khóa mã hóa **hoặc** làm thành phần password verification theo thiết kế. Mục tiêu sử dụng và đầu ra được lưu quyết định giao thức.

**“Dùng SHA-256 có salt là đã thay thế được Argon2id.”** Salt giảm chia sẻ công sức giữa bản ghi, nhưng SHA-256 đơn lẻ vẫn rất nhanh cho dò đoán. Cần một password KDF chuyên dụng với chi phí được đo và cập nhật.

**“Có thể lấy ciphertext AES cũ làm đầu vào Argon2id và coi như chuyển xong.”** Điều đó không tạo hash của mật khẩu gốc. Muốn xác minh ứng viên do người dùng nhập, bản ghi mới phải được dẫn xuất từ **mật khẩu gốc hợp lệ**.

**“Sau khi rehash thì bản dump cũ đã bị thu hồi.”** Không thể xóa bản sao dữ liệu đã rời khỏi hệ thống. Nếu khóa/plaintext cũ có thể đã lộ, cần đánh giá đặt lại mật khẩu và bảo vệ các tài khoản tái sử dụng.

**“Password KDF giúp chống mọi hình thức chiếm tài khoản.”** Không. Phishing, credential stuffing, brute force trực tuyến, mã độc, lỗi khôi phục và đánh cắp phiên cần lớp bảo vệ khác.

## 14. Checklist triển khai và câu hỏi tự kiểm tra

### Checklist cho hệ thống lưu mật khẩu

- [ ] Ứng dụng **chỉ cần xác minh mật khẩu**, không cần đọc lại plaintext, và đã loại bỏ lưu trữ mã hóa có thể giải mã?
- [ ] Đang dùng password KDF chuyên dụng (ưu tiên Argon2id khi phù hợp), không dùng `SHA256(password)` trực tiếp?
- [ ] Mỗi bản ghi có salt ngẫu nhiên riêng do CSPRNG/thư viện tạo, và xác minh dùng salt đã lưu?
- [ ] Metadata chứa thuật toán, phiên bản, salt và cost để xác minh được dữ liệu cũ và nâng cấp dần?
- [ ] Tham số KDF được benchmark theo CPU/RAM, p95/p99 và mức xác minh đồng thời thực tế?
- [ ] Những hệ thống đang lưu ciphertext legacy có danh sách phụ thuộc khóa, bản sao dữ liệu, kế hoạch migration/rehash/reset an toàn?
- [ ] Không có API xem lại mật khẩu cũ, không xuất plaintext vào file CSV/log và không gửi mật khẩu qua email?
- [ ] Dữ liệu thực sự cần giải mã dùng AEAD và hệ thống quản lý khóa phù hợp, tách khỏi luồng password verification?
- [ ] Có rate limiting, MFA/passkey, kiểm soát phiên, khôi phục tài khoản an toàn và chính sách phản ứng khi dữ liệu bị lộ?
- [ ] Có kế hoạch vô hiệu hóa cơ chế xác minh cũ và xử lý tài khoản không đăng nhập trong thời gian chuyển đổi?

### Câu hỏi tự kiểm tra

1. Khi một hệ thống chỉ cần kiểm tra mật khẩu ứng viên có đúng không, tại sao việc lưu ciphertext AES có thể giải mã lại là quyền năng không cần thiết?
2. Sự cố **chỉ lộ database** và sự cố **lộ cả database cùng khóa AES** khác nhau thế nào?
3. Vì sao khóa AES-256 không làm mật khẩu sáu chữ số tự có 256 bit entropy?
4. Salt của password KDF có cùng chức năng với nonce của AES-GCM không? Điều gì có thể xảy ra khi dùng lại nonce GCM dưới cùng khóa?
5. Tại sao `SHA256(salt || password)` vẫn chưa đủ để thay PBKDF2/Argon2id/scrypt/bcrypt?
6. Khi nào ứng dụng thật sự cần lưu một bí mật có thể giải mã, và biện pháp bảo vệ khóa nào cần đi kèm?
7. Nếu muốn chuyển dữ liệu AES ciphertext sang Argon2id, có thể chỉ hash ciphertext cũ không? Khi nào cần xác minh người dùng hoặc đặt lại mật khẩu?
8. Vì sao thay phương án lưu hash không ngăn credential stuffing hoặc phishing?

**Ghi nhớ:** **mã hóa có thể giải mã và password hashing bằng KDF giải quyết hai nhu cầu khác nhau**. Nếu chỉ cần xác minh mật khẩu đăng nhập, đừng lưu bản có thể giải mã rồi khôi phục plaintext khi so khớp. Hãy lưu **password hash một chiều với salt riêng, thuật toán/tham số có thể nâng cấp và chi phí được hiệu chỉnh**, đồng thời bảo vệ luồng đăng nhập, phiên và khôi phục tài khoản. Chỉ sử dụng mã hóa có xác thực khi nghiệp vụ thực sự cần **khôi phục một bí mật**, và khi đó phải quản lý khóa, quyền sử dụng cùng vòng đời dữ liệu như một phần không thể tách rời của thiết kế.
