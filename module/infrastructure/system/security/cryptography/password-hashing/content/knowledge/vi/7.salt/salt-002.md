# Vì sao mỗi mật khẩu cần salt riêng

**Salt** là một giá trị ngẫu nhiên được đưa vào quá trình **password hashing** để các bản ghi mật khẩu không thể dùng chung một kết quả băm chỉ vì người dùng chọn cùng mật khẩu. Điểm thiết yếu là **mỗi bản ghi hash phải có salt riêng**, được sinh bằng nguồn ngẫu nhiên an toàn, kể cả khi hai bản ghi thuộc cùng một người dùng hoặc cùng ứng dụng.

Bài học thuộc chương **Salt** của module `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING`. Mục tiêu là hiểu chính xác salt giải quyết vấn đề gì trước **dò đoán ngoại tuyến**, vì sao salt phải khác nhau giữa các bản ghi, cách lưu và xác minh password hash có salt, và những giới hạn khiến salt vẫn phải đi cùng Argon2id, scrypt, bcrypt hoặc PBKDF2 với tham số phù hợp. Salt là một phần của cơ chế **lưu và xác minh** mật khẩu; nó không phải khóa mã hóa để có thể giải mã và đọc lại mật khẩu.

## 1. Bài toán khi nhiều tài khoản không có salt

Giả sử một ứng dụng lưu giá trị `H(password)` trong bảng tài khoản, với `H` là cùng một hàm băm xác định cho tất cả người dùng. Nếu hai người chọn cùng mật khẩu, hai bản ghi sẽ chứa **cùng một hash**:

```text
Người A: password = "MatKhauViDu!" ---> H(password) ---> h_123
Người B: password = "MatKhauViDu!" ---> H(password) ---> h_123
Người C: password = "KhacHoanToan" ---> H(password) ---> h_789
```

Các giá trị `h_123` và `h_789` chỉ là ký hiệu minh họa, không phải hash thật. Thiết kế này tạo ra ba vấn đề:

1. **Lộ quan hệ giữa các tài khoản.** Người có bảng hash thấy ngay A và B sử dụng cùng một bí mật, dù chưa biết mật khẩu đó là gì.
2. **Một phép tính phục vụ nhiều mục tiêu.** Với một mật khẩu ứng viên, kẻ tấn công tính `H(candidate)` một lần rồi có thể so sánh với toàn bộ bảng tài khoản.
3. **Có thể tái sử dụng bảng tính trước.** Hash của các mật khẩu phổ biến có thể được chuẩn bị từ trước; khi nhận được bản dump, kẻ tấn công chỉ cần dò trong bảng tương ứng. *Rainbow table* là một họ kỹ thuật tiền tính toán/giảm bộ nhớ thuộc nhóm này.

Vấn đề đặc biệt nghiêm trọng khi `H` là hàm băm nhanh như MD5 hoặc SHA-256 dùng trực tiếp. Những hàm này được thiết kế để tính nhanh cho các mục đích khác, nên đối tượng tấn công có thể thử rất nhiều mật khẩu ứng viên. **Việc thêm salt không biến một hàm băm nhanh thành password KDF an toàn.**

Ngay cả khi hệ thống đã dùng password KDF có chi phí cao nhưng **không có salt riêng**, các tài khoản dùng cùng mật khẩu vẫn có thể cho cùng kết quả, và việc thử một ứng viên vẫn có thể được tái sử dụng trên nhiều bản ghi có cùng tham số.

## 2. Salt riêng thay đổi kết quả như thế nào?

Một thiết kế đúng dùng password KDF chuyên dụng, kết hợp mật khẩu với **salt sinh riêng cho từng bản ghi**:

\[
\mathrm{storedHash}_i = \mathrm{PasswordKDF}(\mathrm{password}_i,\ \mathrm{salt}_i,\ \mathrm{params}_i)
\]

Trong đó:

- `password_i` là mật khẩu người dùng đặt. Máy chủ **không lưu** giá trị này sau khi tạo hash.
- `salt_i` là các byte ngẫu nhiên riêng cho bản ghi `i`. **Salt có thể lưu công khai** cùng hash.
- `params_i` là tham số KDF như chi phí bộ nhớ, số vòng tính hoặc mức song song tùy thuật toán.
- `storedHash_i` là kết quả dùng để xác minh mật khẩu về sau, không phải bản mã có thể giải mã.

Nếu A và B dùng cùng mật khẩu `P` nhưng salt khác nhau:

```text
                 +--> KDF(P, salt_A, params) --> hash_A
password P -----|
                 +--> KDF(P, salt_B, params) --> hash_B

salt_A != salt_B    =>    thông thường hash_A != hash_B
```

Hai hash khác nhau **không chứng minh** hai mật khẩu gốc khác nhau: salt khác nhau đã đủ khiến hai đầu ra khác nhau theo thiết kế. Đây chính là đặc tính bảo vệ mà ta cần.

### Mức độ “riêng” là từng bản ghi hash

Salt cần riêng cho **mỗi lần tạo bản ghi password hash**, không chỉ riêng theo từng website:

- Hai người dùng trong cùng cơ sở dữ liệu cần hai salt độc lập.
- Hai tài khoản thuộc cùng một người cũng cần hai salt độc lập.
- Khi người dùng **đổi mật khẩu**, hệ thống nên tạo salt mới cùng bản ghi hash mới.
- Khi **nâng cấp hash** (ví dụ đổi tham số Argon2id) sau một lần xác minh hợp lệ, nên tạo bản ghi mới với salt mới.
- Nếu cùng một mật khẩu được dùng lại ở lần sau, salt mới vẫn giúp tránh việc tạo lại bản ghi giống hệt cũ, nhưng **không làm hành vi tái sử dụng mật khẩu trở nên an toàn**.

Không dùng một salt cố định cho toàn bộ ứng dụng. Không lấy `username`, `email`, ID người dùng, ngày tạo tài khoản hoặc thời gian hiện tại làm salt thay cho các byte ngẫu nhiên từ CSPRNG. Một giá trị như username có thể khác nhau giữa tài khoản, nhưng thường **dễ dự đoán và ổn định**, nên không đáp ứng mô hình salt ngẫu nhiên được yêu cầu để hạn chế tiền tính toán có mục tiêu.

## 3. Salt riêng làm giảm khả năng tái sử dụng công sức tấn công

Khi cơ sở dữ liệu bị lộ, kẻ tấn công thường thấy cả `salt`, `hash`, thuật toán và tham số. Vì salt **không bí mật**, họ vẫn có thể tính KDF cho các mật khẩu ứng viên. Vai trò của salt là làm mỗi bản ghi có một **bài toán thử đoán riêng**.

| Cách lưu | Hai người dùng có cùng mật khẩu | Thử một ứng viên trên nhiều tài khoản | Tiền tính toán trước khi lấy database |
| --- | --- | --- | --- |
| Băm nhanh, **không salt** | Cùng hash | Có thể so sánh cùng một kết quả với toàn bảng | Bảng hash phổ biến có thể dùng lại rộng rãi |
| KDF chậm, **không salt** | Thường cùng hash khi tham số giống nhau | Một phép KDF có thể kiểm tra nhiều bản ghi cùng cấu hình | Vẫn có thể tính trước cho cấu hình dùng chung, với chi phí cao hơn |
| KDF với **một salt chung** cho cả hệ thống | Thường cùng hash khi tham số giống nhau | Vẫn có thể dùng lại phép tính trong hệ thống đó | Biết salt chung sẽ cho phép tính trước một tập ứng viên dùng cho toàn hệ thống |
| KDF với **salt riêng ngẫu nhiên cho mỗi bản ghi** | Thông thường hash khác nhau | Phải tính KDF ứng với salt của bản ghi mục tiêu | Không dùng trực tiếp một bảng kết quả đã tính cho salt khác |

Ví dụ, đối tượng tấn công muốn thử ứng viên `123456` trên 100.000 tài khoản:

- Với cùng một salt, cùng thuật toán và tham số, **một** kết quả KDF của `123456` có thể đem so sánh với nhiều bản ghi.
- Với 100.000 salt khác nhau, mỗi kết quả KDF được tính cho **salt tương ứng**. Để kiểm tra `123456` trên toàn bộ 100.000 tài khoản, họ cần thực hiện nhiều phép KDF riêng.

Đây là lợi ích của salt ở quy mô cơ sở dữ liệu: chi phí không thể tự động **chia sẻ một kết quả** giữa các salt khác nhau. Tuy nhiên, đừng suy ra tốc độ tấn công luôn tăng đúng 100.000 lần. Đối tượng tấn công có thể chọn một số tài khoản có giá trị cao, thử các ứng viên phổ biến trước, sử dụng nhiều thiết bị hoặc tính toán song song. **Salt không ngăn được việc tìm ra mật khẩu yếu của một tài khoản cụ thể.**

### Salt không tạo thêm entropy cho mật khẩu

Giả sử mật khẩu có đúng sáu chữ số được sinh ngẫu nhiên đều, có tối đa `10^6` khả năng (khoảng 19,9 bit). Thêm salt 128 bit **không biến** mật khẩu thành bí mật 147,9 bit, vì salt được lưu cạnh hash và kẻ tấn công biết nó.

Điều cần nhớ:

\[
H(\text{password}\mid\text{salt công khai}) = H(\text{password})
\]

trong mô hình mật khẩu được chọn độc lập với salt. Lợi ích bảo mật của salt nằm ở **giảm tái sử dụng phép tính và bảng tiền tính**, không phải tăng số khả năng bí mật mà người dùng có thể đã chọn.

## 4. Salt cần ngẫu nhiên, độc lập và đủ dài

**CSPRNG** (*cryptographically secure pseudorandom number generator*) là bộ sinh số giả ngẫu nhiên được thiết kế cho mục đích bảo mật, thường được truy cập qua API của hệ điều hành hoặc thư viện mật mã chuyên dụng.

Với password KDF hiện đại, sử dụng một salt **ít nhất 128 bit (16 byte)** được sinh bởi CSPRNG là lựa chọn thực hành phổ biến; ưu tiên kích thước và định dạng mà thư viện KDF đáng tin cậy quy định. Đây là khuyến nghị cho salt ngẫu nhiên, không phải yêu cầu mật khẩu gốc phải có 128 bit entropy.

Ví dụ Python tạo 16 byte salt:

```python
import secrets

salt = secrets.token_bytes(16)  # 128 bit salt ngẫu nhiên

# Định dạng lưu có thể là bytes, Base64 hoặc chuỗi do KDF mã hóa.
# Salt không phải bí mật; không cần mã hóa riêng để che giấu nó.
```

Đoạn mã chỉ minh họa nguồn sinh salt. Khi triển khai password hashing, **nên để thư viện KDF chuyên dụng tự tạo và lưu salt**, tránh tự mã hóa hoặc truyền salt sai cách.

### Tại sao xác suất trùng salt rất nhỏ?

Nếu salt là chuỗi `b` bit được chọn **độc lập và đồng đều**, xác suất có ít nhất một cặp trùng trong `n` bản ghi có thể ước lượng bằng công thức *birthday bound* khi xác suất nhỏ:

\[
P(\text{có va chạm}) \approx \frac{n(n-1)}{2^{b+1}}.
\]

Ví dụ, với `b = 128` và `n = 10^9` (một tỷ bản ghi), ước lượng xác suất xuất hiện ít nhất một cặp salt trùng vào khoảng `1,5 \times 10^{-21}`. Đây là giá trị cực nhỏ **nếu** các lần sinh thực sự độc lập, đồng đều và nguồn ngẫu nhiên vận hành đúng.

Vì vậy, một hệ thống dùng CSPRNG và salt đủ dài thường **không cần phối hợp khóa hoặc tăng biến đếm toàn cục** để đảm bảo salt khác nhau. Nếu có cơ chế phát hiện va chạm trong hệ thống cụ thể, có thể sinh lại salt, nhưng không nên dùng việc kiểm tra trùng làm biện pháp thay thế cho nguồn ngẫu nhiên an toàn.

**Những lỗi thực tế đáng ngại hơn va chạm ngẫu nhiên:**

- Lấy salt từ `Math.random()`, bộ sinh ngẫu nhiên cho mô phỏng hoặc seed theo timestamp.
- Dùng seed cố định trong cấu hình, môi trường thử nghiệm rồi vô tình đưa vào production.
- Sao chép cùng salt khi nhân bản tài khoản hoặc tái dùng bản ghi đã tạo.
- Tạo salt chỉ gồm vài bit, làm nhiều tài khoản trùng và tạo thuận lợi cho tiền tính toán.
- Cắt, chuẩn hóa hoặc biến đổi salt trước khi dùng KDF làm mất phân bố ngẫu nhiên ban đầu.

## 5. Salt được lưu ở đâu, có cần giữ bí mật không?

**Không cần giữ salt bí mật.** Thiết kế password hashing an toàn giả định kẻ tấn công có thể thấy thuật toán, tham số, salt và hash sau khi cơ sở dữ liệu bị lộ. Điều vẫn chưa được tiết lộ trực tiếp là mật khẩu gốc.

Một bản ghi có thể biểu diễn về mặt logic:

```text
account_id: <id>
password_record:
    algorithm: argon2id
    version: <version>
    parameters: <memory, iterations, parallelism>
    salt: <random 16-byte value, encoded>
    hash: <derived password hash, encoded>
```

Nhiều thư viện sử dụng **chuỗi mã hóa duy nhất** chứa thuật toán, phiên bản, tham số, salt và hash; không cần tạo cột `salt` riêng nếu định dạng thư viện đã chứa salt. Ví dụ, chuỗi password hash theo định dạng PHC thường bao gồm các thành phần này và thư viện tự phân tích khi xác minh.

Chỉ lưu `salt` mà thiếu thông tin thuật toán hoặc tham số có thể gây khó khăn khi sau này nâng cấp cấu hình. Ngược lại, việc phải đọc hash cùng metadata **không có nghĩa là lưu plaintext hay lưu mật khẩu có thể giải mã**.

### Phân biệt salt với pepper và khóa mã hóa

| Thành phần | Có bí mật không? | Phạm vi thường dùng | Tác dụng |
| --- | --- | --- | --- |
| **Salt** | Không | Riêng cho từng bản ghi hash | Làm kết quả khác nhau, chống tái sử dụng bảng tính trước |
| **Pepper** (tùy thiết kế) | **Có** | Bí mật quản lý phía máy chủ, thường ngoài database | Có thể tăng bảo vệ nếu chỉ database bị lộ nhưng pepper không lộ |
| **Khóa mã hóa** | **Có** | Dùng cho hệ mã hóa cần giải mã theo quyền phù hợp | Cho phép mã hóa/giải mã dữ liệu; khác mục đích với password hashing |
| **Tham số chi phí KDF** | Không | Theo chính sách hoặc mã hóa trong bản ghi | Quy định CPU, RAM và thời gian cho mỗi phép kiểm tra |

Một thiết kế có thể dùng pepper trong môi trường đòi hỏi bảo vệ bổ sung, nhưng pepper **không thay thế salt riêng**. Nếu pepper bị lộ hoặc máy chủ bị chiếm quyền, lợi ích đó có thể suy giảm. Thay pepper thường phức tạp vì không thể tạo hash mới từ mật khẩu gốc nếu hệ thống không có mật khẩu đó. Không tự phát minh sơ đồ ghép chuỗi `password + pepper + salt` để thay thế KDF được kiểm chứng.

## 6. Salt phải đi cùng password KDF chuyên dụng

Salt riêng giải quyết một nhóm rủi ro, còn **độ khó của mỗi lần thử ứng viên** phụ thuộc thuật toán và tham số password KDF.

| KDF | Vai trò cùng salt riêng | Lưu ý triển khai |
| --- | --- | --- |
| **Argon2id** | Mỗi salt làm một bài toán KDF riêng; chi phí bộ nhớ và tính toán làm việc thử ứng viên tốn tài nguyên | Thường được ưu tiên trong hệ thống mới; cần đo memory cost, time cost và song song trên hạ tầng thực |
| **scrypt** | Kết hợp salt và chi phí bộ nhớ để giảm hiệu quả thử lượng lớn ứng viên | Chọn tham số CPU/RAM, kiểm soát số lượng xác minh đồng thời |
| **bcrypt** | Salt được tích hợp trong quy trình băm và định dạng kết quả của nhiều thư viện | Phải hiểu giới hạn đầu vào, đặc biệt **72 byte đầu** trong nhiều triển khai; đo cost và tránh cắt mật khẩu ngầm |
| **PBKDF2** | Salt riêng kết hợp với số vòng lặp để tăng chi phí thử ứng viên | Chủ yếu tăng chi phí CPU, cần hiệu chỉnh số vòng và tăng dần theo thời gian |

Đừng dùng `SHA256(salt + password)` hoặc `SHA512(password + salt)` trực tiếp để thay cho password KDF. Dù có salt riêng, các hàm băm nhanh vẫn khiến một phép thử ứng viên có chi phí thấp. Đồng thời, không tự sáng tạo cách ghép chuỗi salt và mật khẩu khi thư viện cung cấp API nhận salt đúng chuẩn.

KDF có chi phí quá cao cũng có thể khiến máy chủ khó phục vụ nhiều lượt đăng nhập hợp lệ hoặc bị lạm dụng để gây quá tải. Vì vậy, thuật toán, salt riêng, chi phí phù hợp, rate limiting và kiểm soát lạm dụng đăng nhập phải được thiết kế **đồng bộ**.

## 7. Thực hành: tạo và xác minh hash có salt riêng

Ví dụ dưới đây dùng thư viện **argon2-cffi** trong Python. `PasswordHasher.hash()` tạo **salt ngẫu nhiên mới** cho mỗi lần gọi theo cơ chế của thư viện và trả về chuỗi hash mã hóa metadata. Khi xác minh, `verify()` đọc salt cùng tham số từ chuỗi đã lưu; ứng dụng **không tự sinh salt mới tại bước xác minh**.

```python
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

hasher = PasswordHasher()  # Production: rà soát và hiệu chỉnh cost phù hợp.


def create_password_record(password: str) -> str:
    # Một lần gọi hash -> một bản ghi với salt do thư viện sinh.
    return hasher.hash(password)


def verify_password(password: str, encoded_hash: str) -> bool:
    try:
        return hasher.verify(encoded_hash, password)
    except (InvalidHashError, VerificationError):
        # Không tiết lộ nguyên nhân chi tiết ra phản hồi đăng nhập.
        return False


# Minh họa: tạo hai bản ghi cho cùng một mật khẩu.
first_record = create_password_record("example-only-not-a-real-password")
second_record = create_password_record("example-only-not-a-real-password")

# Hai hash thường khác nhau vì salt được sinh độc lập.
assert first_record != second_record
assert verify_password("example-only-not-a-real-password", first_record)
assert verify_password("example-only-not-a-real-password", second_record)
```

**Phạm vi của ví dụ:** mã dùng để minh họa đúng API tạo và xác minh hash, không phải một luồng đăng ký/đăng nhập production hoàn chỉnh. Ứng dụng thật còn phải kiểm tra mật khẩu phổ biến, quản lý lỗi và phiên, giới hạn số lần thử, bảo vệ các yêu cầu đồng thời, tránh log plaintext, điều chỉnh tham số Argon2id và thiết kế nâng cấp hash. Khi cập nhật bản ghi, phải xử lý cạnh tranh ghi và đồng bộ dữ liệu theo cơ chế của hệ thống.

### Tại sao không tự tạo salt ở bước đăng nhập?

Lúc đăng ký, hệ thống tính:

\[
H_{\mathrm{saved}}=\mathrm{KDF}(P,\ S_{\mathrm{saved}},\ \mathrm{params}_{\mathrm{saved}}).
\]

Lúc xác minh một ứng viên `P'`, hệ thống cần tính với **chính salt và tham số đã lưu**:

\[
H_{\mathrm{candidate}}=\mathrm{KDF}(P',\ S_{\mathrm{saved}},\ \mathrm{params}_{\mathrm{saved}}).
\]

Nếu lấy salt ngẫu nhiên mới khi kiểm tra, kết quả sẽ khác ngay cả khi `P' = P`. Do đó, **salt riêng cho mỗi bản ghi** và **tái sử dụng salt đã lưu khi xác minh cùng bản ghi** là hai yêu cầu bổ sung cho nhau. Nên dùng API `verify()` của thư viện để thư viện kiểm tra theo định dạng và cách so sánh an toàn, thay vì tự so chuỗi hash bằng `==`.

### Khi hash lại, tạo bản ghi mới

Nhiều thư viện có cơ chế kiểm tra bản ghi cũ có cần nâng cấp thuật toán hoặc tham số không. Nếu ứng dụng đã **xác minh mật khẩu thành công** và biết plaintext người dùng vừa nhập, có thể tạo bản ghi mới với chi phí hiện tại; lệnh hash mới thường sẽ tự tạo salt mới:

```python
def upgrade_if_needed(password: str, old_record: str) -> str:
    if not verify_password(password, old_record):
        raise ValueError("authentication failed")

    if hasher.check_needs_rehash(old_record):
        return create_password_record(password)  # Salt mới.

    return old_record
```

Mã minh họa không thay cho việc cập nhật database nguyên tử và bảo vệ luồng xác thực. **Không thể** nâng cấp đúng nghĩa từ bản hash cũ sang hash của mật khẩu gốc bằng cách đơn giản hash tiếp `old_hash`; khi không có mật khẩu gốc hợp lệ, có thể cần đợi lần đăng nhập tiếp theo hoặc yêu cầu đặt lại mật khẩu.

## 8. Những thiết kế salt sai thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| **Không dùng salt** | Hash giống nhau tiết lộ mật khẩu trùng; phép tính có thể dùng lại giữa nhiều bản ghi | Dùng KDF có salt ngẫu nhiên riêng |
| **Một salt cố định chung** | Nhiều bản ghi cùng dựa trên một salt; lợi ích chống tái sử dụng phép tính bị giảm | Tạo salt mới cho mỗi bản ghi |
| **Salt từ email/username** | Dễ đoán và ổn định; không đạt yêu cầu salt ngẫu nhiên | Dùng CSPRNG, không suy từ định danh người dùng |
| **Salt quá ngắn hoặc lấy từ bộ ký tự hẹp** | Dễ trùng và có thể tiền tính toán cho nhiều salt | Dùng byte ngẫu nhiên đủ dài theo khuyến nghị thư viện |
| **Dùng `random`/timestamp làm salt** | Có thể dự đoán, trùng hoặc tái hiện được | Dùng CSPRNG hệ điều hành/thư viện bảo mật |
| **Lấy salt mới trong mỗi lần verify** | Không tái tạo được giá trị hash đã lưu | Đọc salt từ bản ghi hash cũ khi xác minh |
| **Đổi mật khẩu nhưng tái dùng salt cũ** | Làm mất thuộc tính salt mới cho bản ghi mới và có thể tạo liên hệ không cần thiết | Gọi API hash mới để sinh salt mới |
| **Tưởng salt là bí mật cần bảo vệ bằng cách ẩn thuật toán** | Nhầm mô hình đe dọa, có thể gây lỗi khôi phục/xác minh | Lưu đúng metadata, giữ bí mật mật khẩu gốc và pepper nếu có |
| **Salt riêng nhưng băm nhanh SHA-256** | Dò đoán từng tài khoản vẫn rất rẻ | Dùng Argon2id/scrypt/bcrypt/PBKDF2 phù hợp |
| **Tự cắt hoặc sửa salt khi chuyển dữ liệu** | Mất tính tương thích, khiến mật khẩu hợp lệ xác minh thất bại | Giữ nguyên chuỗi hash/metadata và dùng API thư viện |

### Lưu ý về việc “dùng salt là đủ”

Một ứng dụng có thể tạo salt riêng hoàn hảo nhưng vẫn bị chiếm tài khoản nếu:

- Người dùng đặt mật khẩu rất dễ đoán, khiến dò đoán ngoại tuyến từng tài khoản vẫn khả thi.
- Mật khẩu bị lấy qua phishing, mã độc, log, hoặc luồng đăng ký/đăng nhập truyền không an toàn.
- Người dùng tái sử dụng cùng mật khẩu ở nhiều nơi; khi plaintext lộ từ một dịch vụ, đối tượng tấn công thử đăng nhập trực tiếp ở dịch vụ khác.
- API đăng nhập không có rate limit, phát hiện lạm dụng hay bảo vệ phiên.
- Tham số KDF quá nhẹ, thư viện lỗi thời hoặc dữ liệu đã bị chiếm quyền truy cập.

Salt chủ yếu giúp khi **bản ghi hash bị lộ**. Khi **mật khẩu gốc** đã bị biết, salt của bản ghi khác không ngăn được việc thử mật khẩu đó tại endpoint đăng nhập. MFA và passkey/WebAuthn cung cấp những khả năng bảo vệ bổ sung, nhưng không thay thế yêu cầu lưu mật khẩu đúng cách ở hệ thống vẫn chấp nhận password.

## 9. Tình huống: ba tài khoản và một bản dump dữ liệu

Một ứng dụng có ba tài khoản:

| Tài khoản | Mật khẩu gốc (chỉ phục vụ tình huống) | Salt | Kết quả lưu |
| --- | --- | --- | --- |
| A | `MatKhauMau!` | `salt_A` | `KDF(MatKhauMau!, salt_A, params)` |
| B | `MatKhauMau!` | `salt_B` | `KDF(MatKhauMau!, salt_B, params)` |
| C | `KhacMau!` | `salt_C` | `KDF(KhacMau!, salt_C, params)` |

Giả sử `salt_A`, `salt_B` và `salt_C` là các giá trị được sinh ngẫu nhiên độc lập; attacker lấy được toàn bộ các giá trị salt, hash và tham số.

**Câu hỏi 1 — Kẻ tấn công có biết ngay A và B dùng cùng mật khẩu không?** Thông thường **không**, vì hash A và B khác nhau dù mật khẩu gốc giống nhau. Có thể suy ra khi họ thử thành công cùng một ứng viên trên cả hai salt; salt không đảm bảo che giấu quan hệ mãi mãi.

**Câu hỏi 2 — Họ có thể kiểm tra ứng viên `MatKhauMau!` không?** **Có.** Họ tính KDF ứng với từng salt và so kết quả. Salt không được thiết kế để ngăn mọi thử đoán, mà để tránh tái dùng một phép tính hash cho tất cả salt.

**Câu hỏi 3 — Nếu ứng dụng dùng một salt chung, điều gì thay đổi?** Hash của A và B sẽ trùng khi các thành phần KDF giống nhau; đối tượng tấn công có thể dùng một kết quả tính cho cả hai. Bản dump cũng làm lộ việc A và B dùng cùng mật khẩu từ hash bằng nhau.

**Câu hỏi 4 — Nếu A bị tìm ra mật khẩu gốc, salt B có bảo vệ tài khoản B khỏi đăng nhập trực tiếp không?** **Không.** Nếu B dùng cùng mật khẩu gốc, người có mật khẩu đó có thể thử đăng nhập. Cần **mật khẩu duy nhất cho từng tài khoản**, MFA/passkey và kiểm soát đăng nhập bên cạnh việc lưu hash có salt.

## 10. Checklist thiết kế và câu hỏi tự kiểm tra

### Checklist cho người triển khai

- [ ] Dùng password KDF chuyên dụng thay cho băm nhanh trực tiếp; chọn Argon2id hoặc thuật toán phù hợp với môi trường.
- [ ] Mỗi lần tạo password hash mới đều có **salt ngẫu nhiên riêng**, do CSPRNG/thư viện sinh; tránh một salt chung hoặc suy từ username.
- [ ] Salt có độ dài đủ lớn (ví dụ 16 byte khi phù hợp thư viện); không rút ngắn, chuẩn hóa hay thay đổi trước KDF.
- [ ] Lưu nguyên chuỗi hash có metadata hoặc lưu đúng các trường thuật toán, phiên bản, tham số, salt và kết quả.
- [ ] Khi xác minh, dùng **salt đã lưu**, không tạo salt mới; dùng API verify của thư viện.
- [ ] Khi đổi mật khẩu hoặc rehash, sinh bản ghi mới và salt mới; bảo đảm cập nhật dữ liệu an toàn.
- [ ] Hiệu chỉnh chi phí KDF theo tải CPU/RAM và độ trễ, có kiểm soát chống lạm dụng đăng nhập.
- [ ] Không lưu mật khẩu plaintext trong DB/log/trace; bảo vệ đường truyền bằng TLS và hỗ trợ MFA/passkey phù hợp.
- [ ] Có chiến lược nâng cấp thuật toán và tham số; đánh giá phản ứng khi database hash bị đánh cắp.

### Câu hỏi tự kiểm tra

1. Nếu hai người đặt cùng mật khẩu, vì sao hash có salt riêng lại khác nhau? Điều đó có chứng minh mật khẩu của họ khác nhau không?
2. Vì sao salt phải **riêng cho từng bản ghi** thay vì đặt một biến salt cố định trong cấu hình ứng dụng?
3. Salt có thể công khai mà vẫn hữu ích vì cơ chế nào? Sau khi database bị lộ, kẻ tấn công vẫn thử mật khẩu ngoại tuyến được không?
4. Vì sao không thể lấy 128 bit salt cộng thẳng vào entropy của mật khẩu sáu chữ số?
5. Khi đăng nhập, dùng salt cũ hay salt mới? Khi thay mật khẩu hoặc nâng cấp hash, dùng salt cũ hay tạo bản ghi mới với salt mới?
6. Vì sao `SHA256(salt + password)` chưa phải cơ chế lưu mật khẩu tốt? Khi nào cần thêm MFA, rate limiting, password manager và mật khẩu duy nhất?

**Ghi nhớ:** mỗi password hash cần **salt riêng, ngẫu nhiên và đủ dài** để cùng một mật khẩu không tạo ra cùng một bản ghi, tránh dùng lại bảng tiền tính và hạn chế chia sẻ chi phí dò đoán giữa các tài khoản. Salt không cần bí mật, không làm tăng entropy mật khẩu và không thay thế KDF có chi phí phù hợp. Muốn bảo vệ thực tế, phải kết hợp **salt riêng + Argon2id/scrypt/bcrypt/PBKDF2 được cấu hình đúng + mật khẩu khó đoán, không tái sử dụng + kiểm soát luồng đăng nhập**, đồng thời chuẩn bị cơ chế nâng cấp hash và xử lý sự cố lộ dữ liệu.
