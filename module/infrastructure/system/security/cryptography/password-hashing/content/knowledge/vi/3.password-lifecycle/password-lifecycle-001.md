# Tạo mật khẩu

**Tạo mật khẩu** là bước mở đầu trong vòng đời của một thông tin xác thực: người dùng chọn hoặc sinh ra bí mật, ứng dụng tiếp nhận bí mật đó và chuyển nó thành bản ghi có thể xác minh về sau. Chất lượng của bước này ảnh hưởng trực tiếp đến mức độ khó của các cuộc tấn công dò đoán, đặc biệt khi cơ sở dữ liệu mật khẩu bị lộ.

Trong chương **Vòng đời mật khẩu** của module `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING`, mục tiêu không dừng ở việc tạo một chuỗi có ký tự đặc biệt. Chúng ta cần hiểu **mật khẩu nào khó đoán**, **ứng dụng nên chấp nhận và hướng dẫn mật khẩu ra sao**, và **cách biến mật khẩu mới thành hash an toàn** bằng salt và thuật toán như Argon2id, scrypt, bcrypt hoặc PBKDF2. Những bước tiếp theo của vòng đời gồm xác minh khi đăng nhập, nâng cấp hash, đổi/đặt lại mật khẩu và ứng phó sự cố.

## 1. Một mật khẩu được tạo ở hai phía

Có hai công việc khác nhau nhưng liên quan chặt chẽ:

1. **Phía người dùng:** tạo một bí mật đủ khó dự đoán, dùng riêng cho tài khoản này và có cách lưu/nhớ đáng tin cậy.
2. **Phía ứng dụng:** tiếp nhận bí mật qua kênh bảo mật, áp dụng chính sách hợp lý, tạo salt ngẫu nhiên, xử lý bằng password KDF và lưu **bản ghi hash**, không lưu mật khẩu gốc.

Một sơ đồ đăng ký điển hình:

```text
Người dùng hoặc password manager
       |
       | Tạo mật khẩu mới, riêng biệt cho tài khoản
       v
Form đăng ký qua HTTPS
       |
       | Kiểm tra chính sách, kiểm tra mật khẩu phổ biến/bị lộ
       v
Máy chủ sinh salt ngẫu nhiên bằng CSPRNG
       |
       | Password KDF (ví dụ Argon2id) + tham số chi phí
       v
Bản ghi {algorithm, version, parameters, salt, hash}
       |
       v
Cơ sở dữ liệu tài khoản
```

Ở lần đăng nhập sau, hệ thống dùng mật khẩu do người dùng cung cấp để **xác minh** với bản ghi đã lưu. Password hashing khác với mã hóa thông thường: mã hóa có thể giải mã bằng khóa thích hợp, còn password hashing được thiết kế để kiểm tra ứng viên mà không phải khôi phục mật khẩu ban đầu.

## 2. Mật khẩu “mạnh” là mật khẩu khó đoán

Độ mạnh đến chủ yếu từ **khả năng chống lại việc dự đoán ứng viên**, không phải hình thức phức tạp nhìn bằng mắt. Hai tình huống thường cần phân biệt:

- **Dò đoán trực tuyến (online guessing):** kẻ tấn công thử đăng nhập qua ứng dụng. Hệ thống có thể giới hạn tốc độ, phát hiện bất thường và yêu cầu yếu tố xác thực bổ sung.
- **Dò đoán ngoại tuyến (offline guessing):** kẻ tấn công có bản ghi salt/hash bị đánh cắp và tự thử ứng viên trên hạ tầng riêng. Giới hạn tốc độ ở endpoint đăng nhập **không áp dụng** cho quá trình này. KDF càng tốn chi phí và mật khẩu càng khó đoán thì việc tìm ứng viên đúng càng khó.

Những chuỗi như `Password123!`, tên người thân cộng năm sinh, tên công ty kèm ký tự `!`, hoặc một câu phổ biến viết liền thường có quy luật dễ bị thử sớm. Việc đạt đủ “chữ hoa + chữ thường + số + ký tự đặc biệt” không tự chứng minh chuỗi đó khó đoán.

Một mật khẩu hiệu quả cần có các đặc tính sau:

| Thuộc tính | Ý nghĩa thực tế |
| --- | --- |
| **Không thể đoán theo mẫu quen thuộc** | Tránh danh sách mật khẩu phổ biến, thông tin cá nhân, biến thể đơn giản và chuỗi theo quy luật |
| **Đủ dài và có nguồn ngẫu nhiên tốt** | Tăng số ứng viên có thể có khi sinh ngẫu nhiên; độ dài đơn thuần không cứu được mẫu dễ đoán |
| **Dùng riêng cho từng tài khoản** | Mật khẩu bị lộ ở một dịch vụ không tự mở khóa tài khoản ở dịch vụ khác |
| **Có thể sử dụng đáng tin cậy** | Hỗ trợ password manager, dán/autofill và cách khôi phục tài khoản an toàn thay vì buộc người dùng ghi vào nơi thiếu bảo vệ |

### Phương án ưu tiên: mật khẩu do password manager sinh

Với hầu hết tài khoản, một **trình quản lý mật khẩu uy tín** có thể sinh và lưu chuỗi ngẫu nhiên, duy nhất cho từng dịch vụ. Có thể chọn mật khẩu gồm 16–20 ký tự hoặc dài hơn nếu ứng dụng hỗ trợ; điều cốt lõi là trình sinh dùng **nguồn ngẫu nhiên bảo mật**, phân bố đủ đa dạng và mật khẩu không bị tái sử dụng. Đây là một gợi ý thực hành, không phải ngưỡng bảo đảm chống mọi cuộc tấn công.

Ví dụ minh họa cách sinh chuỗi từ bộ ký tự cho phép bằng Python:

```python
import secrets
import string

alphabet = string.ascii_letters + string.digits + "!@#$%^&*()-_=+"
password = "".join(secrets.choice(alphabet) for _ in range(20))

# Lưu trực tiếp vào kho mật khẩu bảo mật của người dùng.
# Không print, ghi log hay đưa mật khẩu thật vào telemetry.
```

`secrets.choice` lấy nguồn ngẫu nhiên phù hợp cho mục đích bảo mật. Ví dụ trên thể hiện **cách sinh**, không yêu cầu mọi hệ thống phải bắt buộc có từng nhóm ký tự. Nếu dịch vụ hỗ trợ, người dùng có thể chọn tập ký tự rộng hơn hoặc chiều dài cao hơn. Công cụ tạo mật khẩu cần tránh các hàm sinh số giả ngẫu nhiên phục vụ mô phỏng thông thường như `random` trong Python.

### Khi cần ghi nhớ: passphrase được chọn ngẫu nhiên

Một **passphrase** là chuỗi gồm nhiều từ. Passphrase có thể dễ gõ và dễ nhớ hơn chuỗi ngẫu nhiên dài, nhưng phải phân biệt:

- **Từ được chọn ngẫu nhiên độc lập từ danh sách đủ lớn:** có thể tạo bí mật mạnh, miễn là số từ đủ nhiều và nguồn ngẫu nhiên đáng tin cậy.
- **Câu tự nghĩ, trích dẫn, khẩu hiệu, lời bài hát:** thường có quy luật ngôn ngữ hoặc được công khai; không tương đương với những từ được bốc ngẫu nhiên.

Ví dụ, nếu một bộ từ có **7.776** từ và mỗi lần chọn đều ngẫu nhiên đều, sáu lần chọn độc lập tạo ra `7.776^6` khả năng. Đây là ví dụ về cách đánh giá *phương pháp sinh*; không có nghĩa mọi câu sáu từ do người dùng tự nghĩ đều đạt độ khó đoán tương đương. Không sử dụng nguyên một ví dụ passphrase công khai trong tài liệu hoặc mẫu giao diện làm mật khẩu thật.

### Hiểu đúng về entropy

Nếu mỗi ký tự được chọn **độc lập và đồng đều** trong một bộ có `N` lựa chọn, chuỗi dài `L` ký tự có entropy lý thuyết:

\[
H = L\log_2(N) \quad \text{bit}
\]

Nếu lấy một từ ngẫu nhiên từ bộ `W` từ ở mỗi lượt, công thức tương tự là `H = K × log₂(W)` với `K` lượt chọn. Dưới giả định lý tưởng, 20 ký tự chọn độc lập từ bộ 62 chữ và số có khoảng 119 bit; sáu từ độc lập từ bộ 7.776 từ có khoảng 78 bit. Các giá trị này mô tả **không gian chọn ngẫu nhiên đã giả định**, không đo trực tiếp entropy của mật khẩu do con người tự nghĩ và cũng không phải cam kết thời gian phá được hash.

Giá trị an toàn thực tế còn phụ thuộc thuật toán KDF, tham số chi phí, cách kẻ tấn công ưu tiên ứng viên và sức mạnh tính toán của họ. Đừng suy ra “cứ 20 ký tự là có 119 bit” nếu chuỗi được tạo theo một mẫu dễ đoán.

## 3. Chính sách tạo mật khẩu nên hỗ trợ hành vi an toàn

Giao diện và backend đều tham gia quyết định người dùng có tạo được bí mật tốt không. Một chính sách chỉ ép ký tự đặc biệt có thể làm người dùng chọn các biến thể dễ dự đoán.

**Nên làm:**

- Cho phép mật khẩu dài và passphrase có khoảng trắng; hỗ trợ độ dài tối đa đủ rộng (ví dụ tối thiểu 64 ký tự) và không cắt ngầm. Đặt giới hạn xử lý hợp lý để tránh nhập liệu cực lớn gây cạn tài nguyên.
- Ưu tiên yêu cầu **độ dài tối thiểu phù hợp chính sách xác thực**, khuyến khích chuỗi dài hơn, và kiểm tra mật khẩu phổ biến, dễ đoán hoặc đã xuất hiện trong những vụ rò rỉ đã biết. Quy định chính xác nên theo tiêu chuẩn, mô hình đe dọa và yêu cầu triển khai đang áp dụng.
- Cho phép dán, autofill, trình quản lý mật khẩu và nút hiện/ẩn mật khẩu; xác nhận mật khẩu bằng trải nghiệm thuận tiện khi cần.
- Kiểm tra theo cùng một quy tắc trên client và server; backend mới là nơi quyết định chấp nhận hay từ chối.
- Thông báo rõ **lý do chính sách** khi từ chối, ví dụ “Mật khẩu này quá phổ biến, hãy chọn mật khẩu khác”, nhưng không ghi hoặc gửi mật khẩu gốc cho hệ thống phân tích.
- Cân nhắc MFA hoặc passkey/WebAuthn để giảm phụ thuộc vào mật khẩu, nhất là ở tài khoản có rủi ro cao.

**Cần tránh:**

- Bắt buộc đổi mật khẩu theo chu kỳ tùy ý khi không có dấu hiệu lộ lọt hay yêu cầu chính sách đặc biệt; người dùng thường chỉ thay đổi một phần nhỏ của chuỗi.
- Yêu cầu “phải có chính xác một số, một chữ hoa và một dấu” rồi cho phép các chuỗi đã bị lộ.
- Giới hạn ngắn đến mức người dùng không thể dùng chuỗi ngẫu nhiên dài hoặc passphrase.
- Âm thầm loại khoảng trắng, chuyển chữ hoa thành chữ thường, hoặc thay đổi mật khẩu trước khi hash. Nếu hệ thống có quy tắc chuẩn hóa Unicode, quy tắc đó phải được thiết kế và áp dụng nhất quán, được thông báo rõ, và không làm giảm bất ngờ khả năng phân biệt của mật khẩu.

Với mật khẩu Unicode, cần hiểu sự khác biệt giữa **ký tự, ký tự hiển thị và byte**. Một số ký tự có thể được biểu diễn bằng nhiều chuỗi mã khác nhau; chính sách và luồng xác minh phải nhất quán, tránh xử lý “giống nhau khi đăng ký, khác nhau khi đăng nhập”. Đừng cắt chuỗi theo số byte một cách im lặng.

## 4. Từ mật khẩu vừa tạo đến bản ghi hash

Khi máy chủ nhận được mật khẩu mới, **không lưu mật khẩu gốc** và không dùng một hàm băm nhanh như SHA-256 hoặc SHA-512 đơn lẻ để lưu mật khẩu. Cần dùng **password KDF được thiết kế có chi phí tính toán**, đi kèm salt duy nhất và tham số phù hợp.

### Salt phải do phía hệ thống tạo độc lập

Salt là chuỗi ngẫu nhiên từ **CSPRNG**, được tạo riêng cho từng bản ghi. Salt không cần bí mật; nó thường được lưu cùng hash. Nhờ salt riêng, hai tài khoản dùng cùng một mật khẩu không có cùng bản ghi hash theo cách triển khai chuẩn, và kẻ tấn công khó tái sử dụng một bảng hash tính sẵn cho mọi người.

Salt **không thay đổi độ mạnh nội tại của mật khẩu** và không ngăn việc thử từng ứng viên trên một bản ghi hash đã lộ. Không dùng một salt cố định chung, email, username hay timestamp dễ đoán để thay thế salt ngẫu nhiên. Hãy ưu tiên API thư viện KDF để thư viện tự sinh và mã hóa salt trong định dạng bản ghi của nó.

### Chọn KDF có tính đến giới hạn vận hành

| Thuật toán | Khi cân nhắc | Điều phải chú ý ở bước tạo mật khẩu |
| --- | --- | --- |
| **Argon2id** | Thường được ưu tiên cho hệ thống mới nếu môi trường đáp ứng | Hiệu chỉnh bộ nhớ, số lượt, mức song song và số yêu cầu đồng thời; không dùng cấu hình quá nhẹ |
| **scrypt** | Lựa chọn có chi phí bộ nhớ khi Argon2id không sẵn có hoặc khi hệ thống đã chuẩn hóa scrypt | Cần đo tải CPU/RAM và tham số trên hạ tầng thật |
| **bcrypt** | Thường gặp trong hệ thống cũ, thư viện triển khai trưởng thành | Một số triển khai chỉ sử dụng **72 byte đầu** của mật khẩu; phải hiểu hành vi thư viện và không âm thầm cắt mật khẩu |
| **PBKDF2** | Phù hợp khi có yêu cầu tương thích hoặc tuân thủ cụ thể | Chủ yếu tăng chi phí tính toán CPU; số vòng lặp phải được hiệu chỉnh và nâng cấp theo thời gian |

Không có một bộ tham số bất biến phù hợp mọi máy chủ. Đặt chi phí quá thấp làm việc thử ứng viên ngoại tuyến rẻ hơn; đặt quá cao có thể gây độ trễ đăng ký/đăng nhập và làm dịch vụ dễ quá tải khi có nhiều yêu cầu. Cần đo trên phần cứng thật với tải đồng thời, có cơ chế chống lạm dụng và xem xét lại định kỳ.

### Bản ghi cần đủ thông tin để xác minh và nâng cấp

Một bản ghi khái niệm:

```text
password_record = {
  algorithm: "argon2id",
  version:  "...",
  params:   {memory_cost, time_cost, parallelism},
  salt:     "<random bytes encoded for storage>",
  hash:     "<derived bytes encoded for storage>"
}
```

Đây là **mô hình logic**: thư viện thường lưu các trường trên trong một chuỗi hash có định dạng riêng. Không nhất thiết tự dựng năm cột độc lập. Quan trọng là hệ thống có thể xác minh đúng với thông số đã tạo ra bản ghi, và nhận biết bản ghi cần được **rehash** bằng chính sách mới khi người dùng đăng nhập hợp lệ.

### Ví dụ minh họa cách tích hợp thư viện

Mã giả dưới đây phân tách kiểm tra chính sách, lưu trữ và xác minh. `hash_password` và `verify_password` phải là API của thư viện KDF chuyên dụng, đã được cấu hình và đo tải:

```python
def register_account(email, raw_password):
    # Áp dụng chính sách trên server, gồm kiểm tra mật khẩu quá phổ biến.
    validate_password_policy(raw_password)

    # Thư viện KDF tự tạo salt bằng CSPRNG và lưu metadata cần thiết.
    encoded_hash = password_kdf.hash_password(raw_password)

    # Chỉ lưu hash, không lưu raw_password vào DB, log hay event analytics.
    users.insert(email=email, password_hash=encoded_hash)
    return registration_success()


def authenticate(email, candidate_password):
    user = users.find_for_auth(email)
    if user is None:
        return generic_auth_failure()

    if not password_kdf.verify_password(user.password_hash,
                                        candidate_password):
        return generic_auth_failure()

    # Các bước chống lạm dụng, MFA và cấp phiên theo thiết kế hệ thống.
    if password_kdf.needs_rehash(user.password_hash):
        users.update_password_hash(
            user.id, password_kdf.hash_password(candidate_password)
        )
    return continue_authentication(user)
```

Đoạn mã là **minh họa luồng**, không phải implementation hoàn chỉnh cho production: hệ thống thực tế cần xử lý lỗi thư viện, cạnh tranh ghi khi cập nhật tài khoản, kiểm soát phiên, phản hồi chống dò tài khoản, giới hạn tốc độ và tránh timing leak phù hợp. API và khả năng quản lý salt/metadata phụ thuộc thư viện cụ thể. Việc tạo hash trong hàm đăng ký **không phải** mã hóa để giải mã sau đó.

### Pepper có thể bổ sung, nhưng không thay thế KDF và salt

Nếu mô hình đe dọa yêu cầu, hệ thống có thể dùng **pepper**: một bí mật được quản lý tách khỏi database, thường tại KMS/HSM hoặc vùng quản lý bí mật phù hợp, trong một thiết kế tích hợp đã được kiểm chứng. Pepper có thể làm bản dump database đơn thuần khó khai thác hơn, nhưng nếu ứng dụng hoặc nơi giữ pepper bị chiếm quyền, lợi ích giảm đáng kể. Luân chuyển pepper thường đòi hỏi quy trình riêng vì không thể khôi phục mật khẩu gốc từ hash để hash lại hàng loạt. Đừng tự ghép các chuỗi salt, pepper và password thành công thức mật mã tùy ý.

## 5. Bảo vệ mật khẩu ngay lúc tạo và truyền

Password hashing bảo vệ **dữ liệu ở trạng thái lưu trữ**; mật khẩu vẫn tồn tại ở dạng gốc trong quá trình người dùng nhập và hệ thống tiếp nhận. Vì vậy, ở thời điểm đăng ký cần bảo vệ những đoạn đường sau:

| Điểm tiếp xúc | Rủi ro | Kiểm soát cần có |
| --- | --- | --- |
| Giao diện đăng ký | Form giả mạo, script độc hại, copy/paste không an toàn | HTTPS, chính sách bảo vệ frontend phù hợp, không đưa mật khẩu vào URL, hỗ trợ password manager |
| Đường truyền | Nghe lén hoặc thay đổi nội dung | TLS được cấu hình và kiểm chứng đúng, không gửi mật khẩu qua các kênh không bảo mật |
| Xử lý request | Debug log ghi body request, exception chứa tham số | Lọc/redact dữ liệu nhạy cảm, không ghi plaintext vào log, trace, queue, analytics |
| Lưu trữ | Database dump bị đánh cắp | KDF có chi phí phù hợp, salt riêng, phân quyền DB, mã hóa dữ liệu hạ tầng khi cần |
| Tài khoản mới | Bot tạo số lượng lớn tài khoản và làm tốn tài nguyên KDF | Rate limit, kiểm soát lạm dụng và thiết kế tài nguyên phù hợp |

Khi kiểm tra mật khẩu trong danh sách đã bị lộ, cần dùng nguồn/giải pháp có cách xử lý **bảo vệ riêng tư**, tránh gửi nguyên văn mật khẩu mới đến một dịch vụ bên thứ ba. Việc tránh log mật khẩu phải được áp dụng cho cả trường hợp kiểm tra thành công lẫn lỗi đăng ký.

Một mật khẩu ngẫu nhiên dài vẫn có thể bị lộ nếu người dùng nhập vào trang phishing. MFA giảm tác động của mật khẩu bị đánh cắp trong nhiều trường hợp; passkey/WebAuthn được thiết kế để chống nhiều kiểu phishing và có thể thay thế mật khẩu ở những hệ thống hỗ trợ. Đây là các lớp bảo vệ bổ sung cho luồng xác thực, không thay thế việc xử lý hash an toàn khi ứng dụng vẫn chấp nhận mật khẩu.

## 6. Ba ví dụ để đánh giá lựa chọn

**Tình huống A — Mật khẩu trông “phức tạp” nhưng đoán được.** Người dùng chọn một tên quen thuộc, năm sinh và `!` ở cuối. Mật khẩu có chữ, số, dấu, nhưng nằm gần các mẫu được công cụ dò đoán thử sớm. Cách sửa: dùng password manager sinh chuỗi ngẫu nhiên mới, hoặc dùng một passphrase gồm các từ được chọn ngẫu nhiên độc lập.

**Tình huống B — Một mật khẩu mạnh nhưng được tái sử dụng.** Người dùng dùng cùng mật khẩu ngẫu nhiên cho email và diễn đàn. Nếu diễn đàn bị lộ mật khẩu theo cách khác, kẻ tấn công có thể thử trực tiếp mật khẩu đó ở email; họ không cần phá hash của email. Cách sửa: tạo bí mật khác nhau cho từng tài khoản, lưu trong password manager và bật MFA khi có thể.

**Tình huống C — Giao diện chấp nhận chuỗi dài, backend cắt ngầm.** Người dùng tạo mật khẩu 100 byte, trong khi phiên bản bcrypt đang dùng thực tế chỉ xét 72 byte đầu. Hai chuỗi có cùng tiền tố 72 byte có thể được xác minh như nhau trong triển khai đó. Cách sửa: rà soát hành vi và giới hạn của thư viện, tránh cắt ngầm, chọn cơ chế tương thích với chính sách mật khẩu dài. Không tự thêm bước pre-hash trước bcrypt nếu chưa có thiết kế, tài liệu và xử lý biên rõ ràng.

Các tình huống cho thấy mật khẩu an toàn cần **quy trình sinh phù hợp, chính sách thân thiện và xử lý mật mã đúng**. Chỉ một trong ba yếu tố chưa đủ.

## 7. Checklist khi thiết kế chức năng tạo mật khẩu

**Dành cho người dùng:**

- Mật khẩu được sinh ngẫu nhiên hoặc passphrase chọn từ ngẫu nhiên đủ mạnh, không dựa trên thông tin cá nhân hay ví dụ có sẵn?
- Mỗi dịch vụ có mật khẩu riêng; có cơ chế lưu an toàn và khôi phục tài khoản mà không buộc tái sử dụng?
- Có bật MFA hoặc sử dụng passkey nếu dịch vụ hỗ trợ?

**Dành cho người triển khai:**

- Server có kiểm tra độ dài, mật khẩu phổ biến/bị lộ và hỗ trợ dán/autofill mà không đặt quy tắc làm yếu mật khẩu?
- Mật khẩu mới có được truyền qua TLS, tránh URL/log/analytics và không được lưu plaintext?
- Thư viện KDF có tạo salt riêng bằng CSPRNG; metadata thuật toán, phiên bản và tham số có được lưu để xác minh sau này?
- Tham số Argon2id/scrypt/bcrypt/PBKDF2 đã được lựa chọn theo đặc điểm thuật toán, đo tải trên hạ tầng và có kế hoạch nâng cấp?
- Có xác định cách xử lý đầu vào Unicode, độ dài lớn, giới hạn byte của thư viện và tính nhất quán giữa đăng ký/đăng nhập?
- Có chuẩn bị quy trình đổi mật khẩu, rehash khi đăng nhập và ứng phó nếu bản ghi hash bị đánh cắp?

## 8. Câu hỏi tự kiểm tra

1. Vì sao `MatKhau2026!` chưa chắc mạnh hơn một chuỗi ngẫu nhiên ít nhóm ký tự hơn nhưng dài hơn?
2. Tại sao salt có thể lưu công khai mà vẫn hữu ích; và tại sao salt không làm một mật khẩu dễ đoán trở nên khó đoán?
3. Điều gì thay đổi giữa dò đoán trực tuyến và dò đoán ngoại tuyến nếu bảng hash bị đánh cắp?
4. Một hệ thống có đủ chữ, số, ký tự đặc biệt nhưng âm thầm cắt mật khẩu ở 72 byte có thể gặp lỗi gì?
5. Khi tạo tài khoản mới, vì sao phải lưu thuật toán và tham số KDF (hoặc một chuỗi hash đã mã hóa các thông tin đó)?

**Ghi nhớ:** tạo mật khẩu là quá trình thiết lập một bí mật **khó đoán, duy nhất và có thể quản lý an toàn**, sau đó biến bí mật đó thành **bản ghi hash có salt và chi phí tính toán phù hợp**. Chất lượng mật khẩu và chất lượng password hashing bổ sung cho nhau: mật khẩu yếu vẫn có thể bị tìm ra khi hash bị lộ, còn mật khẩu mạnh vẫn có thể bị đánh cắp qua phishing, log hoặc luồng đăng nhập thiếu bảo vệ. Vì thế, bước tạo mật khẩu phải được thiết kế như một mắt xích trong toàn bộ vòng đời xác thực.
