# One-way function: tính một chiều trong hash function và password KDF

**One-way function (hàm một chiều)** là một hàm có thể **tính giá trị đầu ra từ đầu vào một cách khả thi**, nhưng việc suy ra một đầu vào phù hợp chỉ từ đầu ra được kỳ vọng là **khó về mặt tính toán** trong mô hình đã xác định. Đây là một ý tưởng nền tảng của mật mã học, nhưng cần hiểu đúng giới hạn của nó khi áp dụng vào mật khẩu.

Ví dụ: từ một chuỗi mật khẩu và cấu hình hash, máy chủ tính được giá trị dùng để xác minh. Khi đăng nhập, máy chủ tính hoặc xác minh lại với mật khẩu người dùng vừa nhập. Nó không cần đọc ngược một chuỗi hash để lấy mật khẩu ban đầu. Tuy nhiên, **khó đảo ngược không có nghĩa không thể đoán thử**: nếu người dùng chọn mật khẩu phổ biến, kẻ tấn công có thể thử các ứng viên, tính hash tương ứng và tìm ra giá trị trùng khớp.

Trong module **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**, sự khác biệt này giải thích vì sao chúng ta cần **password hashing chuyên dụng** để chống dò đoán ngoại tuyến, bên cạnh nguyên lý hàm một chiều. Việc lưu và xác minh mật khẩu an toàn gắn với salt riêng, chi phí tính toán được hiệu chỉnh, định dạng có thể nâng cấp và bảo vệ luồng đăng nhập. Bài học thuộc chương **Hash function và KDF**, tập trung vào ý nghĩa bảo mật của *one-way* trước khi lựa chọn Argon2id, bcrypt, scrypt hay PBKDF2.

## 1. Từ hàm thông thường đến hàm một chiều

Xét hàm f nhận đầu vào x và trả về y:

~~~text
               Tính theo chiều thuận
       x  ------------------------------>  y = f(x)

               Tìm x từ y đã biết
       ?  <------------------------------  y
                    Bài toán đảo
~~~

Tính theo chiều thuận chỉ cần chạy thuật toán f. Bài toán đảo yêu cầu tìm **một** giá trị x có f(x) = y, trong khi có thể có rất nhiều ứng viên cần kiểm tra.

Trong mô hình mật mã học, một họ hàm một chiều thường được mô tả bằng hai điều kiện:

1. **Dễ tính (*efficiently computable*):** có thuật toán tính f(x) trong thời gian khả thi theo kích thước đầu vào.
2. **Khó đảo (*hard to invert on average*):** với x được sinh theo phân bố và tham số an ninh đã định, đối thủ có giới hạn tài nguyên không thể thường xuyên tìm được x' sao cho f(x') = f(x), chỉ nhờ biết f(x).

Ở đây, **x' không nhất thiết trùng từng byte với x**, bởi một hàm có thể nhận nhiều đầu vào cùng cho một đầu ra. Điều kiện khó đảo được phát biểu theo **mô hình và phân bố đầu vào**, không phải tuyên bố rằng không tồn tại đầu vào nào dễ đoán hoặc không thể tính ngược trong mọi trường hợp.

Một hàm bất kỳ trông “phức tạp” không đương nhiên là hàm một chiều có bảo đảm mật mã học. Ví dụ phép bình phương số nguyên rất dễ tính, nhưng với cách biểu diễn thông thường cũng dễ kiểm tra căn bậc hai, nên không phù hợp để bảo vệ mật khẩu. Các cấu trúc mật mã học được lựa chọn dựa trên phân tích thiết kế, nghiên cứu công khai và các giới hạn tấn công đã biết.

> **Điểm cần nhớ:** Tính một chiều là một giả định **về độ khó tính toán của bài toán đảo**, không phải một thuộc tính có thể chứng minh chỉ bằng cách nhìn thấy đầu ra trông ngẫu nhiên.

## 2. Vì sao hash có tính một chiều không phải là mã hóa?

Hai cơ chế có thể cùng biến plaintext thành dữ liệu khó đọc, nhưng mục tiêu và cách dùng khác nhau:

| Tiêu chí | Mã hóa thông thường | Cryptographic hash | Password hashing / password KDF |
|---|---|---|---|
| Mục tiêu | Giấu nội dung nhưng cho phép bên có khóa giải mã | Tạo digest có độ dài xác định và các tính chất bảo mật tùy thuật toán | Tạo giá trị dẫn xuất để xác minh mật khẩu, làm đoán thử tốn tài nguyên |
| Đầu vào bổ sung | Khóa, nonce/IV và các tham số thuật toán | Thường chỉ có thông điệp đầu vào | Salt, tham số chi phí; có thể thêm bí mật máy chủ theo thiết kế |
| Có thao tác khôi phục nội dung gốc bằng khóa? | **Có**, khi dùng đúng khóa và cơ chế giải mã | **Không** có thao tác giải mã tương ứng | **Không** có thao tác giải mã tương ứng |
| Chi phí xử lý | Thường tối ưu để mã hóa/giải mã hiệu quả | Thường tối ưu để băm nhanh | Cố ý yêu cầu nhiều thời gian, CPU hoặc bộ nhớ |
| Dùng để lưu mật khẩu người dùng? | Không phù hợp làm cơ chế chính | Hash nhanh trực tiếp không đủ | **Phù hợp khi dùng thuật toán, salt và tham số đúng** |

Ví dụ, AES-GCM là cơ chế mã hóa có xác thực: người có khóa phù hợp có thể giải mã ciphertext. SHA-256 là hàm hash mật mã học: từ thông điệp tạo digest 256 bit nhưng không cung cấp khóa hoặc lệnh “decrypt digest”. Argon2id là cơ chế dẫn xuất mật khẩu, cố ý khiến mỗi lần kiểm tra ứng viên tốn CPU và bộ nhớ.

Với hash có đầu ra cố định, số lượng chuỗi đầu vào có thể lớn hơn số đầu ra, nên **va chạm (collision)** là không tránh khỏi về mặt toán học. Digest không nhất thiết xác định duy nhất một đầu vào. Nhưng điều đó cũng không tự bảo đảm bí mật đầu vào: nếu đầu vào thuộc một tập nhỏ, đối thủ có thể thử hết tập nhỏ ấy.

Hệ thống “quên mật khẩu” được thiết kế đúng phải **cho đặt mật khẩu mới** sau khi xác minh quyền khôi phục. Nếu ứng dụng có thể gửi lại mật khẩu hiện tại ở dạng đọc được, cần xem lại liệu hệ thống đang lưu plaintext hoặc một bản mã có thể giải mã, trái với mục tiêu password hashing.

## 3. Phân biệt các tính chất bảo mật của hàm hash

Một hash mật mã học thường được thảo luận với ba tính chất khác nhau. Chúng liên quan nhưng **không đồng nghĩa**:

| Tính chất | Đối thủ biết gì, muốn làm gì? | Trực giác |
|---|---|---|
| **Preimage resistance** — chống tìm tiền ảnh | Có y, tìm một x sao cho H(x) = y | Khó suy ra đầu vào phù hợp từ digest |
| **Second-preimage resistance** — chống tìm tiền ảnh thứ hai | Có x, tìm x' khác x sao cho H(x') = H(x) | Khó tìm thông điệp khác trùng digest của thông điệp đã biết |
| **Collision resistance** — chống tìm va chạm | Tự chọn hai đầu vào bất kỳ x khác x' sao cho H(x) = H(x') | Khó tìm *một cặp* thông điệp bất kỳ có digest giống nhau |

Với hash n-bit lý tưởng và đầu vào có độ đa dạng phù hợp, tìm preimage hoặc second-preimage thường cần cỡ 2^n phép thử, còn tìm **bất kỳ** collision thường cần cỡ 2^(n/2) phép thử do hiệu ứng ngày sinh (*birthday bound*). Đây là mô hình lý tưởng hóa, **không phải bảo đảm tuyệt đối cho mọi thuật toán, độ dài thông điệp và bối cảnh sử dụng**.

Ví dụ với SHA-256:

~~~text
Đầu ra digest:                        256 bit
Mức công việc preimage lý tưởng:      khoảng 2^256
Mức công việc tìm collision lý tưởng: khoảng 2^128
~~~

Nhưng nếu đầu vào thực chất là PIN sáu chữ số, đối thủ chỉ có tối đa **1.000.000 ứng viên** để thử, bất kể digest dài 256 bit. Không được diễn giải “SHA-256 có bảo mật preimage 256 bit” thành “PIN sáu chữ số được băm SHA-256 có 256 bit độ khó đoán”.

**Ý nghĩa cho xác minh mật khẩu:** nếu đối thủ tìm được *một ứng viên được hệ thống chấp nhận*, ứng viên đó có thể cho phép đăng nhập. Vì vậy, bài toán thiết thực là số lần **thử các mật khẩu có xác suất cao**, không phải chỉ độ khó tìm collision giữa hai thông điệp tùy ý.

## 4. Trường hợp tưởng an toàn: SHA-256 trực tiếp trên mật khẩu

Giả sử nhà phát triển lưu:

~~~text
stored = SHA256(UTF8(password))

login:
    candidate = SHA256(UTF8(submittedPassword))
    accept if candidate == stored
~~~

Thiết kế này không lưu plaintext và không “giải mã” SHA-256. Nhưng nó **không đáp ứng yêu cầu password hashing** vì SHA-256 được thiết kế để xử lý nhanh. Nếu bảng digest bị sao chép, đối thủ có thể kiểm tra hàng loạt mật khẩu phổ biến trên phần cứng riêng mà không đi qua API đăng nhập.

### Ví dụ định lượng

Một người dùng có PIN được sinh đều từ đúng sáu chữ số thập phân. Không gian lựa chọn gồm:

~~~text
N = 10^6 = 1.000.000 PIN có thể có
Entropy của PIN sinh đều = log2(N) ~ 19,93 bit
~~~

Nếu biết SHA-256(PIN), kẻ tấn công có thể băm lần lượt **tối đa một triệu** ứng viên để tìm PIN hợp lệ trong giả định định dạng PIN là sáu chữ số. Hash 256 bit không làm không gian PIN tăng lên. Nếu người dùng tự chọn PIN phổ biến như các dãy lặp hoặc mẫu đếm, đối thủ có thể tìm được nhanh hơn nữa nhờ chọn thứ tự thử phù hợp.

Đây là lý do cần phân biệt:

- **Đảo ngược hàm hash theo bài toán tiền ảnh tổng quát:** tìm đầu vào phù hợp từ một digest khi không có giả định “mật khẩu con người”.
- **Dò đoán mật khẩu qua kiểm tra ứng viên:** liệt kê mật khẩu có khả năng được người dùng chọn, tính giá trị tương ứng và so sánh.

Không cần “phá SHA-256” để thành công ở bài toán thứ hai. Tính một chiều vẫn có ý nghĩa mật mã học, nhưng **phân bố mật khẩu yếu có thể làm cho việc đoán thử rẻ**.

## 5. Salt và password KDF bổ sung điều gì?

### 5.1. Salt: tách các lần hash để chống dùng lại phép tính

**Salt** là một giá trị ngẫu nhiên riêng cho từng lần tạo password hash. Salt thường được lưu công khai cùng kết quả, ví dụ:

~~~text
account A:
  password = (không lưu)
  salt     = random_salt_A
  hash     = PasswordKDF(password, random_salt_A, params)

account B:
  password = (không lưu)
  salt     = random_salt_B
  hash     = PasswordKDF(password, random_salt_B, params)
~~~

Ngay cả khi A và B dùng cùng một mật khẩu, kết quả dẫn xuất thường khác nhau do salt khác nhau. Đối thủ không thể lấy một digest đã tính sẵn cho một salt rồi dùng trực tiếp để đối chiếu tất cả salt khác. Salt góp phần chống bảng tra cứu tính trước và tái sử dụng công việc giữa các tài khoản.

Salt **không phải khóa bí mật**, không cộng thêm entropy vào mật khẩu gốc và không ngăn đối thủ dò một hash cụ thể nếu họ đã biết salt. Không được dùng lại một salt cố định cho toàn bộ database, lấy salt từ username hay dựa vào timestamp dễ dự đoán. Hãy để API password hashing đáng tin cậy tạo salt ngẫu nhiên đủ dài bằng CSPRNG; một lựa chọn phổ biến là tối thiểu **16 byte (128 bit)** nếu thư viện và tiêu chuẩn áp dụng cho phép.

Ghép salt vào SHA-256 theo một công thức tự viết, ví dụ SHA256(salt || password), giúp có salt nhưng **không giải quyết vấn đề SHA-256 tính quá nhanh**. Tính một chiều và có salt vẫn chưa đủ cho mật khẩu có thể đoán.

### 5.2. Password KDF: tăng chi phí mỗi phép đoán

Một **password-based key derivation function (password KDF)** nhận mật khẩu và salt, áp dụng phép tính có chi phí được điều chỉnh rồi trả kết quả dẫn xuất. Đối với lưu mật khẩu, mỗi lần xác minh ứng viên đều phải chịu chi phí tương ứng, làm dò đoán ngoại tuyến đắt đỏ hơn:

~~~mermaid
flowchart LR
    A["Mật khẩu người dùng"] --> D["Password KDF"]
    B["Salt ngẫu nhiên riêng"] --> D
    C["Tham số chi phí"] --> D
    D --> E["Password hash lưu trữ"]
    E --> F["Xác minh ứng viên khi đăng nhập"]
~~~

Một hệ thống có thể dùng thư viện Argon2id để tạo chuỗi theo định dạng PHC chứa thuật toán, phiên bản, tham số, salt và kết quả dẫn xuất:

~~~text
$argon2id$v=19$m=65536,t=3,p=1$<salt_base64>$<hash_base64>
~~~

Dòng trên là **mẫu cấu trúc**, không phải một hash hợp lệ để đưa thẳng vào database. Ví dụ tham số m=65536 KiB, t=3, p=1 diễn tả giới hạn bộ nhớ, số lượt tính và độ song song được cấu hình. Không nên sao chép các giá trị này như một chuẩn duy nhất cho mọi hệ thống: cần benchmark trên phần cứng và tải thật, có chính sách rà soát/nâng cấp.

### 5.3. Chọn đúng họ KDF

| Công cụ | Thiết kế đặc trưng | Có thích hợp để lưu mật khẩu? |
|---|---|---|
| **Argon2id** | Điều chỉnh thời gian, bộ nhớ và song song; chống nhiều dạng tăng tốc dò đoán | Thường được ưu tiên cho hệ thống mới khi thư viện/nền tảng hỗ trợ |
| **scrypt** | KDF dùng nhiều bộ nhớ, có tham số chi phí N/r/p | Có, khi cấu hình và giới hạn tài nguyên phù hợp |
| **bcrypt** | Password hashing có cost factor điều chỉnh | Có, đặc biệt với hệ thống hiện hữu; cần xử lý giới hạn đầu vào **72 byte** trong nhiều triển khai |
| **PBKDF2-HMAC** | Lặp nhiều lần một PRF dựa trên HMAC; chi phí chủ yếu là tính toán | Có, nhất là khi có ràng buộc thư viện hoặc yêu cầu tuân thủ phù hợp |
| **SHA-256/SHA-512 trực tiếp** | Hash nhanh, đầu ra cố định | **Không** nên dùng trực tiếp để lưu mật khẩu |
| **HKDF** | Dẫn xuất khóa từ vật liệu khóa đã có entropy thích hợp, không chủ đích làm chậm dò mật khẩu | **Không** thay thế password KDF khi đầu vào là mật khẩu con người |

Điểm phân biệt giữa HKDF và PBKDF2 rất quan trọng: cùng có tên **KDF**, nhưng không phải KDF nào cũng được thiết kế cho nguồn đầu vào có entropy thấp và bị thử đoán hàng loạt. Password KDF phải có chi phí thích hợp; các KDF dẫn xuất khóa từ bí mật mạnh có mục tiêu kỹ thuật khác.

Đối với bcrypt, một số triển khai **chỉ xử lý 72 byte đầu vào**. Mật khẩu Unicode có thể đạt 72 byte trước khi có 72 ký tự. Không được âm thầm cắt mật khẩu hoặc tự thêm bước hash trước bcrypt nếu không có thiết kế và đánh giá tương thích rõ ràng.

### 5.4. Pepper khác salt

**Pepper** là bí mật phía máy chủ, nếu tổ chức chọn dùng như một lớp bảo vệ bổ sung. Pepper không được lưu cùng bảng hash và phải được quản lý qua hệ thống bí mật có kiểm soát truy cập, kế hoạch sao lưu và xoay vòng. Mất pepper có thể khiến việc xác minh các tài khoản hiện hữu gặp khó khăn; lộ cả database và pepper làm suy giảm lợi ích của lớp bảo vệ này.

Pepper **không biến mật khẩu yếu thành mạnh** và không thay thế salt riêng hoặc password KDF. Việc ghép/áp dụng pepper phải theo mô hình chuẩn đã được đánh giá; không tự sáng tạo công thức mật mã trong mã ứng dụng.

## 6. Minh họa xác minh mà không đảo ngược hash

Luồng xác minh đúng đưa mật khẩu người dùng vừa nhập vào API của thư viện, cùng chuỗi hash đã lưu. API tự đọc thông tin salt, phiên bản và tham số được chấp thuận để kiểm tra:

~~~mermaid
sequenceDiagram
    actor U as Người dùng
    participant App as Máy chủ đăng nhập
    participant DB as Cơ sở dữ liệu
    participant KDF as Thư viện password hash

    U->>App: Gửi mật khẩu qua kết nối TLS
    App->>DB: Tra hash đã lưu theo tài khoản
    DB-->>App: Chuỗi hash có salt và tham số
    App->>KDF: verify(mật khẩu được nhập, hash đã lưu)
    KDF->>KDF: Áp dụng KDF theo tham số từ hash hợp lệ
    KDF-->>App: Đúng hoặc sai
    App-->>U: Tiếp tục MFA/đăng nhập hoặc từ chối
~~~

**Không có bước decrypt(hash).** Hệ thống kiểm tra **ứng viên do người dùng cung cấp**, rồi đưa ra một quyết định đúng/sai. Mã giả sau dùng tên API trung tính; khi triển khai phải chọn thư viện password hashing được kiểm chứng:

~~~text
POLICY = {
    algorithm: "argon2id",
    memoryCost: "phê duyệt sau benchmark",
    timeCost: "phê duyệt sau benchmark",
    parallelism: "phê duyệt sau benchmark"
}

function setPassword(accountId, newPassword):
    enforcePasswordPolicy(newPassword)
    passwordBytes = encodeWithDocumentedUnicodePolicy(newPassword)
    encodedHash = passwordHasher.hash(passwordBytes, POLICY)
      # Thư viện tạo salt ngẫu nhiên mới cho mỗi lần hash.
    savePasswordHash(accountId, encodedHash)

function verifyLogin(accountId, submittedPassword):
    enforceRateLimits(accountId)
    account = loadAccount(accountId)
    passwordBytes = encodeWithDocumentedUnicodePolicy(submittedPassword)

    valid = passwordHasher.verify(
        account.passwordHash if account exists else approvedDummyHash,
        passwordBytes
    )

    if account does not exist or not valid:
        return genericAuthenticationFailure()

    if passwordHasher.needsRehash(account.passwordHash, POLICY):
        newHash = passwordHasher.hash(passwordBytes, POLICY)
        updateHashOnlyIfUnchanged(accountId, account.passwordHash, newHash)

    requireAccountChecksAndMFA(account)
    return issueAuthorizedSession()
~~~

Trong triển khai thực tế, việc đọc hash lỗi định dạng phải được xử lý theo chính sách **fail closed**, không gây crash không kiểm soát hoặc bị ép tính với tham số bất thường. Tài khoản không tồn tại có thể được đưa qua đường xác minh với hash giả có chi phí phù hợp để giảm khác biệt thời gian; vẫn phải kiểm tra toàn bộ phản hồi tránh tiết lộ tài khoản. Phải giới hạn độ dài đầu vào và số tác vụ KDF đồng thời để tránh bị lạm dụng CPU/RAM.

Đừng tự viết phép so sánh byte của giá trị dẫn xuất nếu thư viện có API verify. Phép so sánh phù hợp phải tránh rò rỉ thời gian theo dữ liệu nhạy cảm; API chuẩn thường xử lý chi tiết này. Rate limiting, MFA và giám sát giúp bảo vệ **luồng đăng nhập trực tuyến**, còn salt và chi phí KDF chủ yếu giảm hiệu quả **dò đoán ngoại tuyến sau khi hash bị lộ**.

## 7. Tính một chiều phụ thuộc vào nguồn đầu vào và mô hình đối thủ

Độ khó đoán không chỉ đến từ thuật toán, mà còn từ **phân bố mật khẩu**:

- **Mật khẩu sinh ngẫu nhiên bằng CSPRNG:** nếu người dùng tạo 16 ký tự độc lập, đều từ bảng 62 ký tự, entropy lý thuyết xấp xỉ 16 × log2(62) ≈ **95,3 bit**. Đối thủ phải xét một không gian rất rộng nếu không có thông tin khác.
- **Mật khẩu do con người tự chọn:** các mẫu như từ quen thuộc + năm + ký hiệu thường được thử rất sớm, dù chuỗi có nhiều loại ký tự.
- **Mật khẩu lộ từ dịch vụ khác:** đối thủ có thể thử ngay mật khẩu đã biết trong *credential stuffing*; password hashing không ngăn việc người dùng tái sử dụng mật khẩu.
- **PIN hoặc mã ngắn:** có không gian ứng viên nhỏ, chỉ phù hợp với giao thức có giới hạn số lần thử và kiểm soát phù hợp; hash không tự tạo thêm entropy cho mã.

Khi đối thủ chỉ có hash và biết thuật toán, salt, tham số, họ có thể thử:

~~~text
for candidate in guesses_ordered_by_likelihood:
    if PasswordKDF.verify(candidate, storedHash):
        report "candidate accepted by verifier"
        stop
~~~

Đây là **mô hình phân tích rủi ro** của dò đoán ngoại tuyến, không phải phương án hiện thực chức năng đăng nhập. Đối thủ không cần giải mã hash; họ chỉ cần kiểm tra các ứng viên có xác suất cao. Việc password KDF cố ý tiêu tốn tài nguyên làm giảm số ứng viên đối thủ kiểm tra được trong một ngân sách nhất định.

Không thể tuyên bố một cấu hình “không thể bị crack” chỉ từ độ dài hash hoặc thời gian xử lý trên máy chủ. Tốc độ thử đoán phụ thuộc vào phần cứng, số mục tiêu, cách song song hóa và cấu hình. Ví dụ một hash mất 100 ms trên máy chủ **không suy ra** mỗi lần thử của đối thủ đều mất 100 ms trên phần cứng khác.

## 8. Một chiều không bảo vệ mọi khía cạnh của xác thực

Mặc dù mật khẩu đã được hash tốt, hệ thống vẫn có thể bị xâm nhập theo những đường khác:

| Tình huống | Vì sao one-way chưa đủ | Biện pháp phối hợp |
|---|---|---|
| Đối thủ thử nhiều mật khẩu qua API | Mỗi thử được máy chủ xử lý và không cần lộ database | Rate limit, phát hiện rủi ro, MFA, thông báo lỗi chung |
| Người dùng tái sử dụng mật khẩu đã lộ | Đối thủ có thể có trực tiếp plaintext từ hệ thống khác | Khuyến khích mật khẩu duy nhất, kiểm tra mật khẩu đã lộ và MFA |
| Ứng dụng ghi mật khẩu vào log | Hash ở database không bảo vệ bản plaintext bị log | Che dữ liệu nhạy cảm, quản lý log và kiểm tra telemetry |
| Database chứa hash cũ bằng MD5/SHA-1 | Hàm băm nhanh giúp dò ngoại tuyến rẻ | Hỗ trợ xác minh hash cũ có kiểm soát rồi rehash khi đăng nhập thành công |
| Quên mật khẩu và gửi lại plaintext | Phá vỡ yêu cầu không lưu mật khẩu có thể khôi phục | Dùng token đặt lại một lần, hết hạn rồi tạo hash mới |
| Phần cứng máy chủ thiếu RAM khi xác minh | Argon2id/scrypt có thể bị lợi dụng tạo tải quá lớn | Benchmark, giới hạn đồng thời, timeout và giám sát |
| Lộ cả hash và pepper | Bí mật bổ sung không còn đảm bảo tách biệt | Quản lý bí mật, phân quyền, ứng phó sự cố và đổi mật khẩu khi cần |

Đặc biệt, **hash của mật khẩu không phải bằng chứng người dùng đã được xác thực**. Hệ thống phải kiểm tra đúng mật khẩu qua luồng đăng nhập, áp dụng chính sách MFA, trạng thái tài khoản và chỉ cấp phiên hợp lệ sau khi hoàn tất các bước cần thiết.

## 9. Nâng cấp hash vẫn dựa trên quy trình một chiều

Vì không có thao tác đảo password hash, ứng dụng **không thể tự suy ra mật khẩu gốc** từ bản ghi cũ để chuyển từ bcrypt sang Argon2id. Cách chuyển hợp lệ thường là:

1. Đọc bản ghi hash cũ và xác định thuật toán, tham số được phép xác minh.
2. Khi người dùng cung cấp mật khẩu qua đăng nhập, dùng thư viện tương ứng để xác minh.
3. **Chỉ khi xác minh thành công**, tính hash mới từ mật khẩu vừa nhập bằng cấu hình hiện tại và salt mới.
4. Cập nhật có điều kiện để tránh ghi đè một thay đổi mật khẩu xảy ra đồng thời; xử lý phiên và sự kiện bảo mật theo chính sách.
5. Với tài khoản không đăng nhập trong thời gian dài, cần chính sách cho hash cũ hoặc yêu cầu đặt lại mật khẩu khi thích hợp.

Không nên “nâng cấp” bằng cách băm lại chính chuỗi hash cũ rồi coi đó là hash của mật khẩu gốc. Phương án này có thể làm tương thích và quản lý phiên bản phức tạp, đồng thời **không khắc phục được** các hash yếu đã bị lộ trước đó. Luồng thay đổi hoặc đặt lại mật khẩu phải tạo hash mới từ mật khẩu mới do người dùng cung cấp.

Hash tự mô tả có thuật toán, salt và chi phí cho phép hệ thống phát hiện bản ghi cần nâng cấp. Tuy nhiên, các tham số đọc từ dữ liệu lưu phải được kiểm tra giới hạn để tránh bản ghi sai hoặc bị sửa làm quá tải xác minh.

## 10. Bài tập tình huống và câu hỏi tự kiểm tra

### Tình huống A: “Không có API giải mã, vậy đã an toàn?”

Một nhóm lưu SHA-256(password) và khẳng định an toàn vì SHA-256 không có thao tác giải mã. Nhóm thử nghiệm thấy những mật khẩu như “MatKhau2026!” có hash khác biệt và không thể nhận ra bằng mắt.

**Phân tích:** Nhóm đã nhầm giữa độ khó đảo *tổng quát* của SHA-256 và độ khó đoán của mật khẩu người dùng. Đối thủ có thể dùng từ điển, mẫu ký tự và dữ liệu rò rỉ để tính SHA-256 cho các ứng viên. Cần dùng password KDF chuyên dụng với salt riêng, kiểm tra mật khẩu phổ biến/đã lộ, giới hạn thử trực tuyến và MFA theo rủi ro.

### Tình huống B: “Thêm salt 128 bit nghĩa là mật khẩu mạnh hơn 128 bit?”

Một tài khoản có mật khẩu yếu nhưng hash chứa salt ngẫu nhiên 128 bit. Nhà phát triển nói rằng tổng bảo mật đã đạt ít nhất 128 bit.

**Phân tích:** Salt công khai và được biết khi hash bị lộ; nó làm kết quả giữa các salt không thể dùng lại phép tính dễ dàng, **không tăng entropy của mật khẩu**. Nếu đối thủ biết salt, vẫn có thể thử các ứng viên. Cần giữ salt riêng và tăng chi phí KDF, đồng thời khuyến khích mật khẩu khó đoán.

### Tình huống C: “Có thể chuyển SHA-256 cũ sang Argon2id mà không cần người dùng?”

Cơ sở dữ liệu chứa SHA-256(password). Một nhóm định chạy Argon2id trên mỗi digest SHA-256 hiện có rồi xóa trường cũ.

**Phân tích:** Hash cũ không phải mật khẩu gốc. Cách băm tiếp digest cũ đòi hỏi nhánh xác minh tương ứng và không bảo đảm chuyển đổi an toàn nếu thiết kế không tính đến điều này. Nếu đối thủ đã lấy hash SHA-256 trước khi chuyển, bản sao đó **không được bảo vệ thêm**. Nên xác minh mật khẩu được nhập ở lần đăng nhập hợp lệ rồi tính Argon2id trực tiếp từ mật khẩu đó; tài khoản ít hoạt động cần chính sách đặt lại.

### Tình huống D: “Digest dài bao nhiêu thì người dùng an toàn bấy nhiêu?”

Một ứng dụng dùng KDF tạo đầu ra 32 byte từ một PIN sáu chữ số. Người quản trị cho rằng PIN có độ khó 256 bit vì chuỗi hash được lưu dài 256 bit.

**Phân tích:** Không gian PIN sáu chữ số chỉ tối đa 1.000.000 giá trị. KDF chuyên dụng có thể làm mỗi lần thử tốn kém, nhưng không biến 1.000.000 thành 2^256 ứng viên. Với PIN, cần đặc biệt quan tâm đến mô hình online có giới hạn lần thử mạnh và không dùng PIN ngắn như mật khẩu dài hạn có thể bị dò ngoại tuyến.

### Tự kiểm tra

1. Vì sao một hàm có tính one-way khi đầu vào có entropy cao vẫn không đủ chống dò mật khẩu do con người đặt?
2. Khác nhau thế nào giữa **preimage resistance**, **second-preimage resistance** và **collision resistance**?
3. Salt riêng giúp chống kiểu tấn công nào? Tại sao salt không cần được giữ bí mật?
4. Vì sao HKDF không phải phương án thay thế Argon2id, scrypt, bcrypt hoặc PBKDF2 khi lưu mật khẩu?
5. Khi đổi cấu hình password KDF, tại sao không thể chuyển trực tiếp tất cả hash cũ thành hash mới mà không có mật khẩu do người dùng nhập?

## 11. Checklist áp dụng vào thiết kế

- [ ] Mô tả chính xác rằng hàm một chiều **dễ tính, khó đảo trong mô hình đã nêu**, không tuyệt đối “không thể đảo”.
- [ ] Phân biệt tính chống tiền ảnh, tiền ảnh thứ hai và va chạm; không nhầm độ dài digest với entropy mật khẩu.
- [ ] Đã phân tích ngân sách thử đoán và sự khác biệt giữa mật khẩu ngẫu nhiên, mật khẩu phổ biến và mật khẩu đã lộ.
- [ ] Không dùng MD5, SHA-1, SHA-256 hay các hash nhanh trực tiếp làm cơ chế lưu mật khẩu.
- [ ] Dùng Argon2id/scrypt/bcrypt/PBKDF2 phù hợp; có salt riêng, tham số chi phí được kiểm tra và thư viện đáng tin cậy.
- [ ] Khi xác minh, dùng API verify, xử lý lỗi an toàn và không cố gắng giải mã hash.
- [ ] Có rate limit, MFA, bảo vệ log và giới hạn CPU/RAM cho luồng đăng nhập.
- [ ] Định dạng lưu trữ hỗ trợ nhận diện thuật toán/tham số, rehash sau xác minh thành công và quản lý hash cũ.
- [ ] Quy trình đặt lại mật khẩu tạo hash mới từ mật khẩu mới, không gửi hoặc khôi phục plaintext mật khẩu cũ.

**Kết luận:** One-way function giải thích vì sao hệ thống có thể **xác minh một giá trị bí mật mà không cần lưu bản có thể giải mã của nó**. Tuy nhiên, tính một chiều của hash không tự chống được việc kẻ tấn công thử các mật khẩu phổ biến. Để giảm rủi ro dò đoán ngoại tuyến, thiết kế lưu mật khẩu phải kết hợp **password KDF có chi phí**, **salt riêng** và **mật khẩu khó đoán**; để bảo vệ đăng nhập, còn cần kiểm soát thử trực tuyến, MFA và khả năng nâng cấp hash theo thời gian.
