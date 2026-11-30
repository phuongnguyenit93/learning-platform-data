# Hash không có salt: rủi ro và cách loại bỏ thiết kế lỗi thời

**Hash không có salt** (*unsalted password hash*) là cách lưu giá trị dẫn xuất từ mật khẩu mà **không kết hợp một salt ngẫu nhiên riêng cho mỗi lần tạo hash**. Ví dụ, một hệ thống cũ có thể lưu trực tiếp `SHA256(password)` hoặc `MD5(password)`. Cùng một mật khẩu đầu vào được xử lý giống nhau sẽ tạo ra cùng một digest, bất kể mật khẩu đó thuộc tài khoản nào.

Thiết kế này đặc biệt nguy hiểm khi kẻ tấn công lấy được bản sao cơ sở dữ liệu. Họ có thể dùng **một phép tính cho mỗi ứng viên mật khẩu** để đối chiếu với nhiều bản ghi không salt, phát hiện các tài khoản có cùng digest, tận dụng từ điển có sẵn và thậm chí dùng những bảng tra cứu đã tính trước. Nếu thuật toán còn là hash nhanh như MD5, SHA-1 hoặc SHA-256 trực tiếp, mỗi phép đoán cũng rất rẻ.

Trong module **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**, mục tiêu không chỉ là làm cho mật khẩu “khó đọc” trong database, mà là **lưu và xác minh mật khẩu trước nguy cơ dò đoán ngoại tuyến**, phân biệt password hashing với mã hóa thông thường, biết sử dụng salt, chọn chi phí tính toán và nâng cấp hash. Bài thuộc chương **Thuật toán lỗi thời**, tập trung vào **hash không có salt**, cách nhận diện, tác động khi bị lộ và kế hoạch chuyển sang Argon2id, bcrypt, scrypt hoặc PBKDF2-HMAC được cấu hình đúng.

## 1. Hash không có salt hoạt động thế nào?

Giả sử hệ thống cũ dùng:

~~~text
stored_hash = SHA256(UTF8(password))
~~~

Khi hai tài khoản có cùng mật khẩu, đầu ra sẽ giống nhau:

~~~text
Alice: password = "MatKhauViDu!" --> H(password) = d1
Bob:   password = "MatKhauViDu!" --> H(password) = d1
Carol: password = "KhacMatKhau" --> H(password) = d2

Database:
  Alice -> d1
  Bob   -> d1
  Carol -> d2
~~~

Giá trị `d1`, `d2` chỉ là ký hiệu minh họa, không phải hash thật. Trong sơ đồ này, việc thấy hai digest bằng nhau là dấu hiệu rất mạnh rằng hai người dùng đã đưa vào cùng chuỗi byte, mặc dù về mặt toán học các hàm hash có thể có **va chạm** giữa các đầu vào khác nhau. Không nên nói một digest luôn xác định duy nhất mật khẩu gốc.

Hệ thống không có bước `decrypt(hash)`: hash mật mã học là phép dẫn xuất một chiều, khác mã hóa có khóa giải mã. Nhưng không có khả năng giải mã **không đồng nghĩa** mật khẩu được bảo vệ tốt. Đối thủ chỉ cần thử một ứng viên:

~~~text
candidate = "MatKhauViDu!"
digest = SHA256(UTF8(candidate))

nếu digest trùng một hoặc nhiều giá trị lưu:
    ứng viên có thể được bộ xác minh chấp nhận cho các bản ghi đó
~~~

Không cần phá thuật toán SHA-256 để thực hiện kiểu dò đoán này. Khó khăn thực tế phụ thuộc vào **phân bố mật khẩu người dùng**, chi phí kiểm tra một ứng viên và số bản ghi có thể tái sử dụng kết quả.

## 2. Salt là gì và thay đổi kết quả ra sao?

**Salt** là dữ liệu ngẫu nhiên được tạo bằng **CSPRNG** (*cryptographically secure pseudorandom number generator*) cho **mỗi lần tạo password hash**. Salt không phải mật khẩu bổ sung và **không cần giữ bí mật**. Nó được lưu cùng bản ghi để hệ thống có thể xác minh mật khẩu người dùng nhập sau này.

Một password KDF đúng thiết kế có dạng logic:

~~~text
salt_A = secureRandomBytes(16)
hash_A = PasswordKDF(password_A, salt_A, approved_cost)

salt_B = secureRandomBytes(16)
hash_B = PasswordKDF(password_B, salt_B, approved_cost)
~~~

Nếu `password_A` và `password_B` giống nhau, nhưng `salt_A` và `salt_B` khác nhau, hai hash thường khác nhau. Điều quan trọng là hệ thống không còn xác minh tất cả tài khoản bằng **một phép tính chung cho một ứng viên** khi salt khác nhau.

| Đặc điểm | Hash không có salt | Hash với salt ngẫu nhiên riêng |
|---|---|---|
| Hai tài khoản cùng mật khẩu | Thường cho cùng hash nếu cùng thuật toán/cách mã hóa | Thường cho hash khác nhau |
| Bảng tra cứu hash đã tính sẵn cho mật khẩu phổ biến | Dễ áp dụng lại cho mọi bản ghi tương thích | Không áp dụng trực tiếp cho các salt mới |
| Kết quả tính một ứng viên cho tài khoản A | Có thể đối chiếu trực tiếp với B | Phải tính với salt của B khi muốn đối chiếu B |
| Salt có thể được lưu cùng hash? | Không có salt | **Có; đây là hành vi bình thường** |
| Mật khẩu yếu có trở nên khó đoán? | Không | **Không** |
| Đối thủ có hash và salt có thể thử ứng viên ngoại tuyến? | Có | **Có**, nhưng phải trả chi phí phù hợp cho mỗi salt/phép thử |

Salt giúp ngăn tái sử dụng tính toán và làm phân biệt các bản ghi. **Salt không bổ sung entropy vào mật khẩu gốc** và không làm cho một mật khẩu cực kỳ phổ biến trở nên an toàn. Vì vậy salt phải đi cùng **password KDF chuyên dụng có work factor** chứ không thay thế KDF.

### Salt “riêng” nghĩa là gì?

Salt nên được tạo mới cho mỗi thao tác tạo hash: **đăng ký, đổi mật khẩu, đặt lại mật khẩu và rehash sau đăng nhập hợp lệ**. Không nên dùng lại một salt cố định cho toàn hệ thống, một salt theo email, hoặc giữ một salt bất biến theo tài khoản qua mọi lần đổi mật khẩu.

Một giá trị ngẫu nhiên **16 byte (128 bit)** là lựa chọn phổ biến khi thuật toán/thư viện hỗ trợ, nhưng cấu hình cụ thể cần tuân theo yêu cầu của KDF. Ví dụ bcrypt chuẩn chứa salt 128 bit trong chuỗi hash; Argon2id, scrypt và PBKDF2 cũng cần salt theo API và chính sách được chọn.

Salt nằm cùng password hash là hành vi **đúng**; một bí mật máy chủ như **pepper** (nếu có) mới cần lưu tách biệt. Nhầm salt với pepper dễ dẫn đến hai lỗi: cố “giấu salt” không cần thiết và dùng **một secret chung** thay cho salt riêng.

## 3. Không có salt tạo lợi thế gì cho kẻ tấn công?

### 3.1. So sánh các bản ghi có cùng digest

Với hash không salt và cách mã hóa đầu vào nhất quán, hai tài khoản dùng cùng mật khẩu thường tạo cùng digest. Nếu bảng bị lộ, đối thủ có thể nhóm theo digest để nhận ra những giá trị được sử dụng lặp lại, dù chưa biết plaintext.

Nhóm digest trùng **không phải bằng chứng duy nhất để kết luận chủ tài khoản đã chia sẻ mật khẩu**, vì vẫn tồn tại khả năng va chạm và khác biệt triển khai. Tuy nhiên, nhóm trùng cho thấy vấn đề bảo mật lớn: đối thủ có thể ưu tiên một giá trị xuất hiện nhiều lần trong kế hoạch dò đoán.

### 3.2. Một phép đoán có thể kiểm tra rất nhiều tài khoản

Giả sử có **100.000** hash không salt cùng định dạng và thuật toán. Đối thủ chọn **10.000** mật khẩu phổ biến làm danh sách thử:

~~~text
Hash không salt:
  ~10.000 phép hash ứng viên
  tra cứu kết quả trong tập 100.000 digest đã lưu

Hash với 100.000 salt khác nhau:
  tối đa 100.000 * 10.000 = 1.000.000.000
  phép dẫn xuất theo từng cặp (tài khoản, ứng viên)
  nếu muốn thử toàn bộ danh sách trên mọi tài khoản
~~~

Đây là **mô hình đếm số phép dẫn xuất**, không phải dự báo chính xác thời gian hoặc chi phí phần cứng. Đối thủ có thể chọn chỉ một số tài khoản, dừng khi đã tìm được mật khẩu, dùng dữ liệu rò rỉ hoặc chiến lược tối ưu khác. Một hệ thống cũng có thể chia sẻ chi phí chuẩn bị dữ liệu hoặc thực hiện nhiều phép thử song song.

Dù vậy, chênh lệch cốt lõi vẫn đúng: **salt riêng làm giảm lợi ích của việc tính một ứng viên rồi đối chiếu nguyên kết quả trên tất cả tài khoản**.

### 3.3. Bảng mật khẩu phổ biến và rainbow tables

Đối thủ có thể tính hash của các mật khẩu thường gặp trước khi có database bị lộ. Khi database không salt, các kết quả ấy có thể được dùng lại trên nhiều hệ thống có cùng thuật toán và quy tắc chuyển mật khẩu thành byte. Các dạng **precomputed tables** và **rainbow tables** là những kỹ thuật đánh đổi lưu trữ/tính toán để hỗ trợ tra cứu.

Khi mỗi tài khoản có salt ngẫu nhiên, bảng được tính trước cho một salt **không khớp trực tiếp** với salt khác. Muốn bao phủ nhiều salt, đối thủ cần xử lý nhiều trường hợp hơn, thường làm phương án tính trước trở nên kém hấp dẫn về tài nguyên.

**Đừng hiểu nhầm:** Rainbow table không phải cách duy nhất để bẻ khóa mật khẩu. Trong nhiều tình huống hiện đại, đối thủ chỉ đơn giản thử từ điển ứng viên bằng công cụ chuyên dụng. Salt chống tái sử dụng phép tính giữa các salt; **work factor của password KDF** mới khiến mỗi phép thử tiêu tốn nhiều tài nguyên.

## 4. Phân biệt “không salt” với “hash quá nhanh”

Hai lỗi thường xuất hiện cùng nhau nhưng về mặt thiết kế **khác nhau**:

1. **Không có salt riêng:** làm lộ các mẫu trùng và cho phép tái sử dụng giá trị dẫn xuất giữa tài khoản.
2. **Dùng hàm hash nhanh để lưu mật khẩu:** khiến mỗi phép thử ứng viên rất rẻ ngay cả khi chỉ tấn công **một** bản ghi.

| Cách lưu mật khẩu | Salt riêng? | Có chi phí chuyên dụng chống đoán? | Đánh giá |
|---|---|---|---|
| `MD5(password)` | Không | Không | **Không phù hợp** |
| `SHA1(password)` | Không | Không | **Không phù hợp** |
| `SHA256(password)` | Không | Không | **Không phù hợp** |
| `SHA256(salt || password)` | Có nếu salt được tạo đúng | Không, vì SHA-256 vẫn rất nhanh | **Không đủ cho lưu mật khẩu** |
| PBKDF2-HMAC với **salt cố định** cho mọi tài khoản | Không có salt riêng | Có chi phí vòng lặp | **Sai cấu hình**, cần salt mới cho mỗi hash |
| bcrypt với cost được kiểm chứng và salt do thư viện sinh | Có | Có | Có thể phù hợp, lưu ý giới hạn đầu vào và hiệu năng |
| Argon2id với salt ngẫu nhiên, m/t/p được benchmark | Có | Có cả CPU và memory cost | Thường được ưu tiên cho hệ thống mới |
| scrypt/PBKDF2-HMAC có salt riêng và tham số phù hợp | Có | Có, theo đặc điểm từng KDF | Có thể phù hợp với ràng buộc triển khai |

SHA-256 vẫn là **hàm hash mật mã học hữu ích** trong những tác vụ khác, ví dụ xử lý thông điệp hoặc digest của **token ngẫu nhiên có entropy cao** theo thiết kế thích hợp. Không nên kết luận “SHA-256 hoàn toàn lỗi thời” chỉ vì nó **quá nhanh để dùng trực tiếp với mật khẩu con người**.

MD5 và SHA-1 còn có vấn đề đã biết về khả năng chống **va chạm** trong các ngữ cảnh bảo mật liên quan. Tuy nhiên, nguyên nhân dễ thấy nhất khi dùng MD5/SHA-1/SHA-256 trực tiếp làm password hash là **chi phí thử mật khẩu quá thấp**, ngay cả khi không khai thác một lỗ hổng collision nào.

## 5. Salt công khai có giúp được gì khi database bị lộ?

Có. Một thiết kế password hashing đúng không dựa vào việc giấu thuật toán, salt hoặc work factor. Khi đối thủ lấy toàn bộ bảng credential, họ có thể biết:

~~~text
algorithm = argon2id
params    = m=65536,t=3,p=1
salt      = <giá trị công khai từ bản ghi>
hash      = <giá trị dẫn xuất>
~~~

Những thông tin này cho phép đối thủ kiểm tra ứng viên ngoại tuyến. Lợi ích của salt không phải làm đối thủ **không biết tính thế nào**, mà là khiến mỗi bản ghi có một phép dẫn xuất độc lập và khó dùng lại công việc trên nhiều salt. Chi phí Argon2id với bộ nhớ/thời gian được phê duyệt làm các phép thử tốn tài nguyên.

Đừng nói “salt tăng entropy mật khẩu thêm 128 bit”: đối thủ thường **biết salt**, và entropy của mật khẩu vẫn phụ thuộc cách người dùng chọn. Salt 128 bit cũng không biến một PIN sáu chữ số thành bí mật có độ khó đoán 128 bit.

Pepper là một khái niệm khác: **bí mật phía ứng dụng** được quản lý ngoài bảng hash, có thể tăng bảo vệ khi chỉ database bị lộ. Pepper không thay thế salt riêng, và nếu đối thủ chiếm được cả ứng dụng lẫn pepper, lợi ích bổ sung có thể mất.

## 6. Nhận diện hệ thống đang lưu hash không có salt

Trong quá trình kiểm kê hệ thống cũ, nên xác định:

- **Định dạng lưu:** cột chỉ chứa 32 ký tự hex, 40 ký tự hex hay 64 ký tự hex có thể gợi ý MD5/SHA-1/SHA-256, nhưng **độ dài không đủ để kết luận chắc chắn**; có thể là giá trị dẫn xuất khác hoặc encoding khác.
- **Hợp đồng xác minh:** code path thực sự tạo hash như thế nào; có salt, pepper, vòng lặp, HMAC hay cấu trúc phiên bản nào không?
- **Nguồn gốc và thời kỳ triển khai:** bản ghi nào sử dụng thuật toán cũ, bản ghi nào dùng KDF hiện hành và liệu có các biến thể encoding không tương thích?
- **Tính lặp giữa bản ghi:** tỷ lệ digest trùng có thể là dấu hiệu, không phải phương pháp xác định thuật toán thay cho kiểm tra thiết kế.
- **Cách lưu metadata:** có trường algorithm/version/iterations/salt không, hay chỉ dựa vào độ dài chuỗi?
- **Phạm vi lộ dữ liệu:** backup, bản sao đọc, công cụ phân tích và quyền truy cập có thể chứa các hash cũ đã bị sao chép.

Không nên **tự suy thuật toán chỉ từ chiều dài** rồi thực hiện chuyển đổi hàng loạt. Khi không chắc một bản ghi được tạo thế nào, cần lấy bằng chứng từ hợp đồng triển khai lịch sử, test vector được phép hoặc kế hoạch đặt lại mật khẩu, thay vì thử tùy tiện nhiều công thức trên mật khẩu người dùng.

### Ví dụ định dạng có phiên bản

~~~text
credential record A:
  algorithm = "legacy-sha256-unsalted"
  hash      = "<64 hex characters>"
  encoding  = "utf8-legacy"

credential record B:
  algorithm = "argon2id"
  hash      = "$argon2id$v=19$m=...$salt$derived"
~~~

Đây là dữ liệu mô phỏng. Cách biểu diễn rõ thuật toán giúp giới hạn đường xác minh legacy, nhận biết bản ghi cần nâng cấp và tránh tình trạng ứng dụng đoán phiên bản qua chuỗi không đáng tin.

## 7. Chuyển từ hash không salt sang password KDF an toàn

**Không thể giải mã hash cũ để lấy mật khẩu gốc**. Do đó việc chuyển đổi phải dựa trên **mật khẩu người dùng cung cấp hợp lệ** hoặc một quy trình đặt lại mật khẩu được bảo vệ.

Một kế hoạch an toàn có thể triển khai theo các giai đoạn:

### Giai đoạn A — Ngừng tạo hash không salt mới

Chọn thuật toán mục tiêu được tổ chức phê duyệt, thường **Argon2id** nếu hệ sinh thái hỗ trợ. Với hệ thống có ràng buộc, có thể dùng bcrypt, scrypt hoặc PBKDF2-HMAC theo chính sách. Benchmark tham số KDF trên hạ tầng thực và lưu salt riêng bằng CSPRNG.

Mọi **đăng ký, đổi mật khẩu và đặt lại mật khẩu mới** phải tạo hash theo chính sách mới. Không đợi toàn bộ tài khoản cũ chuyển đổi xong rồi mới ngừng tạo hash yếu.

### Giai đoạn B — Đưa phiên bản vào dữ liệu credential

Mỗi bản ghi cần có thể xác định cách verify, gồm thuật toán, salt, cost và phiên bản nếu liên quan. Những hash Argon2id/bcrypt có thể sử dụng định dạng tự mô tả; hash cũ cần một dấu hiệu legacy rõ ràng. Chỉ chấp nhận thuật toán/phiên bản nằm trong **allowlist** được kiểm soát.

### Giai đoạn C — Verify legacy và rehash sau đăng nhập hợp lệ

Luồng điển hình:

~~~mermaid
flowchart TD
    A["Đăng nhập qua TLS"] --> B["Rate limit, kiểm tra đầu vào"]
    B --> C["Đọc bản ghi có phiên bản"]
    C --> D{"Loại hash?"}
    D -->|Legacy không salt| E["Verify bằng thuật toán lịch sử được phép"]
    D -->|KDF hiện hành| F["Verify theo hash, salt và tham số lưu"]
    E --> G{"Đúng mật khẩu?"}
    F --> G
    G -->|Không| H["Từ chối với thông báo chung"]
    G -->|Có| I{"Cần nâng cấp hash?"}
    I -->|Không| J["Kiểm tra MFA, trạng thái tài khoản"]
    I -->|Có| K["Tạo hash mới từ mật khẩu vừa nhập, salt mới"]
    K --> L["Cập nhật có điều kiện, chống ghi đè"]
    L --> J
    J --> M["Cấp phiên sau xác thực đầy đủ"]
~~~

Mã giả để mô tả **hợp đồng xử lý**, không phải API của thư viện cụ thể:

~~~text
function verifyAndUpgrade(accountId, suppliedPassword):
    enforceLoginRateLimit(accountId)
    credential = loadCredential(accountId)
    passwordBytes = encodeAccordingToCredentialPolicy(
        suppliedPassword, credential.encodingVersion
    )

    if credential.scheme == "legacy-sha256-unsalted":
        computed = SHA256(passwordBytes)
        valid = constantTimeEqual(computed, decodeLegacyDigest(credential.hash))
        needsUpgrade = true
    else if isApprovedPasswordKdf(credential.scheme):
        validateStoredHashFormatAndCostBounds(credential)
        valid = passwordHasher.verify(credential.hash, passwordBytes)
        needsUpgrade = passwordHasher.needsRehash(
            credential.hash, currentPolicy
        )
    else:
        return genericAuthenticationFailure()

    if not valid:
        return genericAuthenticationFailure()

    if needsUpgrade:
        # Tạo salt mới và cost hiện hành; không hash chính chuỗi hash cũ.
        newHash = passwordHasher.hash(
            encodeAccordingToCurrentPasswordPolicy(suppliedPassword),
            currentPolicy
        )
        updateCredentialOnlyIfUnchanged(accountId, credential, newHash)

    requireAccountStatusChecksAndMFA(accountId)
    return authenticatedSessionAfterAllChecks()
~~~

**Chỉ dùng nhánh SHA-256 không salt cho bản ghi legacy đã được xác định chắc chắn**, và đặt kế hoạch ngừng hỗ trợ. Không viết endpoint cho phép client tự chọn thuật toán hoặc cost. `constantTimeEqual` chỉ là một yêu cầu với phép so sánh digest có độ dài hợp lệ; nó không thay thế kiểm soát rò rỉ thông tin tài khoản từ phản hồi/timing hoặc rate limit.

Với tài khoản không tồn tại, cần phản hồi xác thực chung và cân nhắc đường tính giả có kiểm soát để giảm chênh lệch thời gian. Trong giai đoạn chuyển đổi, **legacy hash nhanh** và **KDF mới chậm** có thể tạo tín hiệu thời gian khác nhau; phải đánh giá nguy cơ phân biệt loại tài khoản, nhưng không chạy tác vụ KDF không giới hạn chỉ để che thời gian.

### Giai đoạn D — Xử lý tài khoản không đăng nhập

Những tài khoản không quay lại sẽ **không cung cấp mật khẩu gốc để rehash**. Tùy rủi ro và thời hạn chuyển đổi, tổ chức có thể:

1. Giữ nhánh xác minh legacy trong thời gian ngắn, có giám sát và giới hạn rõ ràng.
2. Yêu cầu đặt lại mật khẩu qua kênh khôi phục đã xác minh, token ngẫu nhiên đủ entropy, hết hạn và chỉ dùng một lần.
3. Khi có sự cố lộ bảng legacy hoặc rủi ro cao, áp dụng kế hoạch bắt buộc đặt lại mật khẩu, thu hồi phiên và thông báo người dùng phù hợp.
4. Sau thời hạn chuyển đổi, loại bỏ cơ chế tạo/xác minh legacy khi không còn bản ghi cần dùng hoặc có đường reset thay thế.

Không nên “nâng cấp” bằng cách chạy Argon2id trên **digest SHA-256 cũ** rồi coi kết quả là Argon2id(password). Cách băm nối tiếp có thể tạo giao thức xác minh đặc biệt với rủi ro tương thích và không cứu được bản sao hash yếu nếu đối thủ đã lấy trước đó. Mục tiêu chuyển đổi chuẩn là **tạo hash mới từ mật khẩu do người dùng cung cấp**, hoặc từ mật khẩu mới khi reset.

## 8. Vì sao nâng cấp sau sự cố không sửa được bản sao hash cũ?

Giả sử đối thủ đã sao chép bảng `SHA256(password)` không salt vào thời điểm T0. Tại T1, ứng dụng chuyển tất cả các tài khoản hoạt động sang Argon2id có salt riêng.

**Tại T1**, dữ liệu đang lưu trong hệ thống đã được cải thiện. Nhưng bản sao không salt ở phía đối thủ **không tự biến thành Argon2id**. Đối thủ vẫn có thể dùng dữ liệu T0 để đoán những mật khẩu chưa đổi, và nếu người dùng vẫn dùng lại mật khẩu đó ở nơi khác thì rủi ro tiếp diễn.

Vì vậy, phản ứng sự cố không chỉ là thay thuật toán:

- Xác định phạm vi, thời điểm và khả năng hash bị lấy.
- Đánh giá độ phổ biến của mật khẩu và mức độ dễ đoán dựa trên chính sách cũ.
- Quyết định tài khoản nào cần đặt lại mật khẩu; bảo đảm người dùng **thay mật khẩu**, không đơn thuần băm lại cùng mật khẩu đã có thể bị đoán.
- Xem xét thu hồi phiên/refresh token, MFA và tín hiệu chiếm quyền.
- Thông báo, giám sát và xử lý dữ liệu backup/hash cũ theo chính sách pháp lý và an toàn thông tin.

Chuyển sang KDF mạnh là cần thiết cho lưu trữ **từ thời điểm chuyển đổi trở đi**, nhưng không thể làm đối thủ “quên” dữ liệu đã bị lộ.

## 9. Thực hành nhận xét một thiết kế lưu trữ

### Trường hợp A — “MD5 không có salt nhưng khó giải mã”

Một ứng dụng có cột `password_md5` chứa MD5 của mật khẩu người dùng và không có salt.

**Đánh giá:** Không phù hợp. MD5 vừa có các vấn đề an toàn mật mã học trong nhiều ngữ cảnh, vừa là hàm hash nhanh và không có salt riêng. Việc không có API giải mã không ngăn đối thủ thử từ điển. Cần dừng tạo MD5 hash mới, lên kế hoạch xác minh legacy và rehash sang KDF mạnh, hoặc reset tài khoản theo mức rủi ro.

### Trường hợp B — “Đã thêm salt nhưng vẫn dùng SHA-256 trực tiếp”

Nhóm triển khai `SHA256(salt || password)` với 16 byte salt ngẫu nhiên.

**Đánh giá:** Salt đã giải quyết một phần việc tái sử dụng kết quả giữa tài khoản. Tuy nhiên SHA-256 vẫn xử lý nhanh nên nếu đối thủ chỉ nhắm một hash, họ có thể thử rất nhiều ứng viên trong ngân sách tính toán. Phải dùng password KDF có work factor được kiểm chứng, không chỉ thêm salt vào hash nhanh.

### Trường hợp C — “Dùng cùng chuỗi salt = tên ứng dụng”

Mọi tài khoản được lưu bằng PBKDF2-HMAC với `salt="my-app"` và số vòng lặp lớn.

**Đánh giá:** Dù có vòng lặp, salt cố định **không độc lập theo lần tạo hash**. Hai người dùng cùng mật khẩu/cấu hình sẽ tạo cùng giá trị; đối thủ có thể tái sử dụng công việc trên các tài khoản chung salt. Cần sinh salt ngẫu nhiên mới cho từng hash và lưu cùng kết quả.

### Trường hợp D — “Thấy nhiều digest bằng nhau nên chắc là SHA-256 không salt”

Một nhóm chỉ đọc database và nhận thấy nhiều digest trùng.

**Đánh giá:** Đây là tín hiệu cần điều tra, chưa đủ để xác định thuật toán. Có thể là bản ghi trùng, dữ liệu giả, salt cố định hoặc một cấu trúc khác. Cần đọc hợp đồng tạo/xác minh hiện có từ nguồn triển khai có thẩm quyền trước khi quyết định migration. Không thử chuyển đổi bằng cách đoán công thức dựa trên chiều dài hash.

### Trường hợp E — “Hash lại mọi digest bằng Argon2id là đã xong”

Nhóm lấy `legacyDigest` rồi lưu `Argon2id(legacyDigest, newSalt)`, nhưng vẫn xác minh bằng cách tính legacy digest trước.

**Đánh giá:** Đây là **giao thức hai tầng có phụ thuộc vào thuật toán legacy**, không phải thay thế một cách minh bạch bằng Argon2id(password). Nó có thể gây bẫy tương thích, và nếu digest legacy đã lộ trước đó, đối thủ vẫn có thể đoán trên bản sao cũ. Phương án được khuyến nghị là nâng cấp khi có mật khẩu hợp lệ hoặc reset an toàn, không dùng lớp bọc hash như sự thay thế tự động cho quá trình đổi mật khẩu.

## 10. Kiểm thử nghiệm thu cho quá trình loại bỏ hash không salt

| Tình huống kiểm thử | Hành vi mong đợi |
|---|---|
| Tạo hai password hash mới với cùng mật khẩu | Salt mới mỗi lần; chuỗi hash thường khác nhau và đều verify đúng |
| Cùng mật khẩu trên nhiều tài khoản mới | Không thể đối chiếu hash nguyên xi để suy ra dùng cùng mật khẩu |
| Đăng ký/đổi/reset sau khi đổi chính sách | Chỉ tạo hash bằng KDF hiện hành và salt mới |
| Đăng nhập bản ghi legacy xác định, mật khẩu đúng | Xác minh bằng thuật toán lịch sử đã cho phép, rồi rehash bằng chính mật khẩu vừa nhập |
| Đăng nhập bản ghi legacy, mật khẩu sai | Từ chối; không tạo hash mới hoặc đánh dấu tài khoản đã nâng cấp |
| Tài khoản dùng KDF mới | Xác minh theo salt/cost đã lưu; không sinh salt mới ở bước verify thông thường |
| Hash legacy/hệ mới không đúng định dạng | Fail closed; không đoán thuật toán tùy tiện, không gây crash hoặc dùng cost bất thường |
| Hai request đổi mật khẩu và rehash cùng lúc | Không ghi đè credential mới hơn, cập nhật có điều kiện |
| Chênh lệch timing legacy/new và tài khoản không tồn tại | Phản hồi không lộ trạng thái tài khoản dễ dàng; giới hạn tải tính KDF |
| Tài khoản chưa bao giờ đăng nhập lại | Có chính sách reset hoặc kết thúc hỗ trợ legacy, không bỏ mặc vĩnh viễn |
| Giả lập sự cố lộ database cũ | Đánh giá riêng bản sao legacy đã lộ; không coi migration là khôi phục an toàn cho dữ liệu quá khứ |
| Kiểm tra log, backup, hàng đợi, telemetry | Không có plaintext mật khẩu, pepper hoặc chi tiết nhạy cảm không cần thiết |
| Kiểm thử Unicode, encoding và độ dài | Hệ cũ xác minh tương thích theo quy tắc lịch sử; hash mới dùng chính sách byte/Unicode rõ ràng |

## 11. Checklist để loại bỏ thiết kế hash không salt

- [ ] Đã nhận diện chính xác hash không salt từ hợp đồng tạo/xác minh, **không chỉ dựa vào độ dài digest**.
- [ ] Dừng tạo hash mới bằng MD5/SHA-1/SHA-256 trực tiếp hoặc KDF dùng salt cố định/chung.
- [ ] Chọn password KDF chuyên dụng (Argon2id, bcrypt, scrypt hoặc PBKDF2-HMAC) theo chính sách phê duyệt.
- [ ] Sinh salt ngẫu nhiên mới cho từng hash bằng CSPRNG, lưu đủ thuật toán/salt/chi phí/phiên bản.
- [ ] Không cộng entropy của salt vào entropy mật khẩu; hiểu rằng salt **không ngăn mọi dò đoán ngoại tuyến**.
- [ ] Đã benchmark work factor và đặt giới hạn tài nguyên cho đăng ký, đăng nhập, đổi/reset mật khẩu.
- [ ] Có nhánh xác minh legacy được giới hạn và có kế hoạch loại bỏ; rehash chỉ sau khi mật khẩu hợp lệ.
- [ ] Không hash lại digest cũ rồi gọi đó là hash của plaintext; tài khoản không hoạt động có chính sách reset.
- [ ] Có bảo vệ chống liệt kê tài khoản, rate limit, MFA và xử lý phiên theo chính sách.
- [ ] Migration có cập nhật có điều kiện, tránh ghi đè thông tin xác thực được đổi đồng thời.
- [ ] Nếu từng lộ bảng legacy, có kế hoạch ứng phó riêng; không cho rằng thay thuật toán xóa được bản sao đã lộ.
- [ ] Đã kiểm thử tương thích Unicode/encoding, hash lỗi định dạng, dữ liệu cũ, và không log plaintext.

**Kết luận:** Hash không có salt là một thiết kế lưu mật khẩu lỗi thời vì cùng một mật khẩu có thể tạo cùng digest ở nhiều tài khoản, để lộ sự trùng lặp và cho phép đối thủ tái sử dụng các phép tính hoặc bảng tra cứu. Nếu còn dùng hash nhanh như MD5, SHA-1 hoặc SHA-256 trực tiếp, rủi ro dò đoán ngoại tuyến càng nghiêm trọng. Giải pháp bền vững là **password KDF có salt ngẫu nhiên riêng và work factor phù hợp**, cộng với kế hoạch **xác minh hash cũ rồi rehash từ mật khẩu hợp lệ** hoặc **đặt lại mật khẩu an toàn** cho tài khoản không thể chuyển đổi. Salt, chi phí KDF và kiểm soát đăng nhập là các lớp bảo vệ bổ sung, không thay thế nhau.
