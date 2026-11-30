# Salt mới khi đổi mật khẩu: bảo vệ từng phiên bản password hash

Khi người dùng **đổi mật khẩu**, hệ thống không chỉ thay một chuỗi ký tự rồi ghi đè dữ liệu. Nó tạo ra **một bản ghi xác thực mới**, được dẫn xuất từ mật khẩu mới bằng thuật toán password hashing phù hợp. Bản ghi này phải dùng **salt ngẫu nhiên mới**, ngay cả khi tài khoản đã có salt ở lần đăng ký hoặc khi mật khẩu mới tình cờ giống một mật khẩu từng sử dụng.

**Salt** là dữ liệu ngẫu nhiên riêng cho **mỗi lần tạo password hash**, không phải một bí mật cần giấu. Mục tiêu của salt là làm cho việc tính và so sánh hash của cùng một mật khẩu ở các lần tạo khác nhau trở nên độc lập: kẻ tấn công không thể dùng nguyên kết quả một phép tính với salt cũ để đối chiếu trực tiếp hash mới có salt khác. Nhưng salt **không làm tăng entropy vốn có** của mật khẩu và **không xóa bỏ rủi ro của bản sao hash cũ đã bị lộ**.

Bài thuộc chương **Đổi mật khẩu** trong module **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**. Toàn bộ module hướng tới lưu và xác minh mật khẩu an toàn trước dò đoán ngoại tuyến; phân biệt password hashing với mã hóa có thể giải mã; sử dụng Argon2id, bcrypt, scrypt hoặc PBKDF2 với salt và work factor thích hợp; nâng cấp hash, quản lý phiên và bảo vệ đường đăng nhập. Trọng tâm ở đây là **vì sao phải sinh salt mới khi thay password hash**, và cách thực hiện đúng mà không làm hỏng xác minh hay tạo race condition.

## 1. Phân biệt mật khẩu, salt và password hash

Một thiết kế mật khẩu chuẩn có ba phần cơ bản:

| Thành phần | Vai trò | Có lưu trong database? |
|---|---|---|
| **Mật khẩu gốc** | Bí mật người dùng biết, được cung cấp khi đăng ký/đăng nhập/đổi | **Không** lưu dạng plaintext hoặc bản mã có thể giải mã |
| **Salt** | Giá trị ngẫu nhiên làm đầu vào phụ cho từng lần hash | **Có**; thường nằm ngay trong chuỗi hash |
| **Password hash/KDF output** | Kết quả phép dẫn xuất có chi phí tính toán | **Có**, cùng thuật toán, tham số và metadata |
| **Pepper** (nếu dùng) | Bí mật do máy chủ quản lý, bổ sung lớp bảo vệ nếu chỉ database lộ | **Không** lưu chung database; phải ở secret manager/KMS/HSM |

Trong ví dụ trừu tượng:

~~~text
credential_version = 7
password = P_old
salt = S_old                     # Sinh an toàn khi tạo hash lần trước
stored_hash = KDF(P_old, S_old, cost_old)

Sau khi đổi mật khẩu:
credential_version = 8
password = P_new
salt = S_new                     # Sinh ngẫu nhiên mới
stored_hash = KDF(P_new, S_new, cost_current)
~~~

`P_old`, `P_new` là biến trong sơ đồ; plaintext mật khẩu **không được lưu** dưới dạng trường trong bản ghi thật. `credential_version` là bộ đếm phục vụ cạnh tranh cập nhật, không phải phiên bản thuật toán KDF.

Trong triển khai, không nên tự viết `KDF` bằng cách gọi SHA-256 trực tiếp. Cần sử dụng password KDF được kiểm chứng và lưu đủ metadata để xác minh: salt, phiên bản/thuật toán, cost và digest. Với Argon2id hoặc bcrypt, thư viện thường cung cấp **chuỗi hash tự mô tả**.

## 2. Tại sao không giữ salt cũ khi đổi mật khẩu?

Một salt có nhiệm vụ tách **các phép tạo hash**, không đơn thuần gắn nhãn tài khoản. Vì vậy khuyến nghị thực tế là **mỗi lần tạo hash mới thì sinh salt mới**, kể cả khi người dùng vẫn giữ nguyên định danh tài khoản.

### 2.1. Tránh tái sử dụng trực tiếp phép tính và dấu vết giữa các phiên bản

Nếu cùng mật khẩu, cùng thuật toán, cùng work factor và cùng salt, phép dẫn xuất có tính xác định sẽ tạo **cùng kết quả**. Giả sử một hệ thống có khả năng lưu lịch sử bản ghi credential hoặc các snapshot:

~~~text
Snapshot T1: hash = KDF("ExamplePass", S0, cost)
Snapshot T2: hash = KDF("ExamplePass", S0, cost)
             # Cùng mật khẩu + cùng salt/cost -> cùng hash
~~~

Khi sinh salt mới:

~~~text
Snapshot T1: hash = KDF("ExamplePass", S0, cost)
Snapshot T2: hash = KDF("ExamplePass", S1, cost)
             # S1 được sinh riêng; kết quả thường khác
~~~

Đối thủ không thể kết luận hai mật khẩu giống nhau **chỉ vì hai hash bằng nhau**, do chúng giờ phụ thuộc vào salt khác nhau. Các phép tính đã chuẩn bị cho `S0` cũng không đối chiếu nguyên xi với `S1`.

Điều này **không có nghĩa** hệ thống nên cho phép người dùng đặt lại đúng mật khẩu cũ: chính sách có thể yêu cầu mật khẩu mới khác mật khẩu hiện tại, đặc biệt khi thay đổi do nghi ngờ bị lộ. Salt mới là kiểm soát bảo vệ hash, không thay thế kiểm soát tái sử dụng mật khẩu.

### 2.2. Cô lập các lần đổi mật khẩu và rehash

Đổi mật khẩu, đặt lại mật khẩu qua quy trình khôi phục và **rehash sau đăng nhập đúng** đều tạo bản ghi dẫn xuất mới. Áp dụng một nguyên tắc chung giúp hạn chế lỗi:

> Mỗi lần gọi API tạo password hash để lưu phiên bản credential mới, thư viện phải sinh một salt CSPRNG mới.

Không cần giữ salt cũ “để ổn định tài khoản”. **Đăng nhập thông thường** khác: nó chỉ xác minh bằng salt cũ đã lưu và **không sinh salt mới** trừ khi cần tạo hash thay thế.

### 2.3. Salt mới không thể sửa một sự cố trong quá khứ

Giả sử snapshot cũ chứa hash yếu bị sao chép vào thời điểm `T0`. Ở `T1`, ứng dụng tăng work factor và sinh salt mới. Hash mới được bảo vệ tốt hơn từ `T1`, nhưng đối thủ vẫn giữ dữ liệu cũ `T0` và có thể tiếp tục thử đoán mật khẩu từng dùng.

Nếu **mật khẩu mới bằng mật khẩu cũ** mà đối thủ đã tìm ra, việc sinh salt mới **không khiến mật khẩu đã lộ trở lại bí mật**. Khi có sự cố, có thể cần buộc chọn mật khẩu khác, thu hồi phiên, tăng cường MFA và đánh giá phạm vi tài khoản ảnh hưởng.

## 3. Sinh salt mới đúng cách

Salt cho password hashing phải được tạo bởi **CSPRNG**, với kích thước và định dạng mà thuật toán/thư viện hỗ trợ. Trong nhiều triển khai hiện đại, salt dài **16 byte (128 bit)** là một giá trị phổ biến; bcrypt sử dụng salt 128 bit trong định dạng tiêu chuẩn. Không tự phát minh cách sinh salt riêng khi thư viện có API chuẩn.

| Cách sinh/lưu salt | Đánh giá | Lý do |
|---|---|---|
| Để `argon2.hash(password)` tạo salt theo API thư viện | **Đúng** | Thư viện tự tạo salt mới và mã hóa metadata |
| `bcrypt.hash(password, cost)` với thư viện sinh salt mới | **Đúng** | Chuỗi bcrypt chứa salt và cost để verify |
| CSPRNG tạo salt byte mới cho scrypt/PBKDF2 rồi lưu cùng tham số | **Đúng** | Các API mức thấp thường yêu cầu caller cấp salt |
| Tái sử dụng salt từ hash cũ cho mật khẩu mới | **Không nên** | Mất nguyên tắc salt riêng cho mỗi lần tạo hash |
| `salt = SHA256(username)` hoặc email | **Sai** | Giá trị xác định, không phải salt ngẫu nhiên riêng cho hash |
| `salt = currentTimeMillis()` | **Sai** | Dễ dự đoán và có thể trùng, nhất là request đồng thời |
| Dùng `Math.random()` hoặc PRNG không an toàn | **Sai** | Không có bảo đảm mật mã học cần thiết |
| Salt chung trong biến môi trường cho cả ứng dụng | **Sai** | Salt không riêng; có thể gây hash trùng và tái sử dụng tính toán |
| Sinh salt mới trong **verify** rồi so chuỗi hash | **Sai** | Mật khẩu đúng thường sẽ không xác minh được |

Salt không cần lưu trong KMS, vì khi verify server cần đọc nó từ bản ghi và salt được phép công khai. Nếu dùng **pepper** thì đó là một khóa bí mật khác, cần quản lý tách biệt và có chiến lược xoay vòng; không được nhầm pepper với salt.

### Xác suất trùng salt ngẫu nhiên

Với salt 128 bit sinh **độc lập và đều**, có \(2^{128}\) khả năng. Với \(n\) lần sinh, xác suất có ít nhất một cặp trùng rất nhỏ được xấp xỉ bởi công thức bài toán sinh nhật:

\[
P(\text{trùng salt})\approx\frac{n(n-1)}{2^{129}}.
\]

Chẳng hạn nếu `n = 10^9` lần sinh, xác suất cỡ \(1,5\times10^{-21}\). Đây là ước lượng toán học dựa trên một **nguồn ngẫu nhiên an toàn**; một triển khai sử dụng seed cố định hoặc tự viết PRNG có thể cho salt trùng thường xuyên hơn rất nhiều. Với CSPRNG đúng, không cần quét toàn bộ database để kiểm tra từng salt mới có trùng hay không.

## 4. Đường đổi mật khẩu khác đăng nhập và reset mật khẩu

Ba thao tác này đều liên quan đến mật khẩu, nhưng quyền thực hiện và hành vi với salt khác nhau:

| Tác vụ | Cách xác nhận quyền | Salt sử dụng | Kết quả |
|---|---|---|---|
| **Đăng nhập** | Verify mật khẩu nhập với bản ghi hiện có; MFA nếu cần | **Salt đã lưu** | Đúng/sai; bình thường không thay hash |
| **Đổi mật khẩu** | Phiên được xác thực + **xác thực lại phù hợp**, có thể yêu cầu mật khẩu hiện tại/MFA | Verify mật khẩu hiện tại bằng salt cũ; **hash mật khẩu mới bằng salt mới** | Thay credential và áp dụng chính sách phiên |
| **Đặt lại mật khẩu** | Token/luồng khôi phục hợp lệ, hết hạn và một lần dùng; có thể thêm yếu tố khác | **Salt mới** cho mật khẩu được đặt | Thay credential mà không cần biết mật khẩu cũ |
| **Rehash sau verify đúng** | Đã xác minh mật khẩu cũ thành công và thỏa điều kiện bảo mật | Verify bằng salt cũ; hash thay thế bằng **salt mới** | Nâng cost/thuật toán/pepper theo policy |

**Đổi mật khẩu** không phải một biến thể của **quên mật khẩu**. Nếu người dùng không biết mật khẩu hiện tại, cần đi theo luồng recovery có kiểm soát, không bỏ bước xác thực lại trong endpoint đổi mật khẩu.

Tùy rủi ro, yêu cầu nhập mật khẩu hiện tại không phải biện pháp duy nhất: ứng dụng có thể yêu cầu **recent reauthentication**, MFA/phương thức chống phishing hoặc bước xác nhận khác có độ tin cậy tương đương. Phiên đăng nhập từ nhiều ngày trước không nên tự động đủ quyền cho thao tác đổi credential nhạy cảm.

## 5. Quy trình đổi mật khẩu từng bước

Một đường đổi mật khẩu an toàn có thể chia thành các giai đoạn:

1. **Xác định đúng tài khoản từ phiên đã xác thực**, không tin `accountId` do client tùy ý gửi để đổi mật khẩu người khác.
2. **Kiểm tra HTTPS/TLS, CSRF và phạm vi phiên** nếu dùng cookie; giới hạn kích thước input và số lần gọi endpoint.
3. **Yêu cầu xác thực lại phù hợp**: mật khẩu hiện tại, MFA hoặc phương thức đã được phê duyệt theo rủi ro và freshness của phiên.
4. **Đọc credential hiện tại cùng phiên bản bản ghi**, kiểm tra thuật toán/định dạng/cost trong giới hạn được phép.
5. **Xác minh mật khẩu hiện tại bằng salt và tham số cũ**, dùng API `verify` của thư viện, không sinh salt mới ở bước này.
6. **Kiểm tra chính sách mật khẩu mới**: độ dài, mật khẩu phổ biến/đã lộ, tương thích encoding, yêu cầu khác mật khẩu cũ và các điều kiện tổ chức.
7. **Tạo hash mới bằng password KDF hiện hành**, để thư viện sinh salt CSPRNG mới; không giữ hoặc ghi mật khẩu plaintext vào queue/log.
8. **Thay credential bằng cập nhật nguyên tử có điều kiện**, tránh ghi đè nếu mật khẩu được đổi/reset bởi request khác.
9. **Điều chỉnh phiên và token** theo chính sách: thu hồi phiên khác, refresh tokens, remember-me hoặc yêu cầu đăng nhập lại nếu cần.
10. **Ghi audit và gửi thông báo an toàn** qua kênh phù hợp; không đưa mật khẩu cũ/mới, pepper hay token bí mật vào thông báo.

~~~mermaid
sequenceDiagram
    actor U as Người dùng
    participant API as API đổi mật khẩu
    participant DB as Kho credential
    participant KDF as Password KDF
    participant S as Quản lý phiên
    participant N as Thông báo an toàn

    U->>API: Mật khẩu hiện tại/mới qua TLS
    API->>API: Kiểm tra phiên, CSRF, hạn mức và reauth/MFA
    API->>DB: Đọc hash cũ + credential_version
    DB-->>API: Thuật toán, salt cũ, cost cũ, hash cũ
    API->>KDF: verify(mật khẩu hiện tại, hash cũ)
    KDF-->>API: Đúng hoặc sai
    alt Xác minh thất bại
        API-->>U: Lỗi phù hợp, không đổi credential
    else Xác minh hợp lệ
        API->>API: Kiểm tra chính sách mật khẩu mới
        API->>KDF: Hash mật khẩu mới với salt CSPRNG mới
        KDF-->>API: Chuỗi hash mới có cost/metadata
        API->>DB: Cập nhật credential nếu version chưa đổi
        DB-->>API: Commit thành công hoặc xung đột
        alt Commit thành công
            API->>S: Điều chỉnh/thu hồi phiên theo chính sách
            API->>N: Tạo sự kiện thông báo không chứa bí mật
            API-->>U: Xác nhận đổi mật khẩu
        else Bản ghi đã thay đổi
            API-->>U: Yêu cầu xác thực lại/thử lại an toàn
        end
    end
~~~

Không nhất thiết phải thực hiện tất cả bước qua một transaction database dài: **password KDF là tác vụ đắt**, nên thường tính hash ngoài transaction ngắn, rồi dùng cập nhật có điều kiện để đảm bảo nhất quán. Tuy nhiên các thay đổi credential, chính sách phiên và sự kiện outbox cần được phối hợp để tránh “đổi thành công nhưng không có tín hiệu audit/thu hồi phiên” mà hệ thống không phát hiện.

## 6. Ví dụ mã giả: verify với salt cũ, hash với salt mới

Đoạn sau trình bày **hợp đồng hành vi**; không phải API của một thư viện cụ thể:

~~~text
function changePassword(authenticatedSession, oldPassword, newPassword, context):
    requireSecureTransportAndCsrfProtection(context)
    accountId = authenticatedSession.accountId
    requireValidSessionAndRecentReauthentication(accountId, context)
    enforcePasswordChangeRateLimits(accountId, context)

    previous = loadCredentialWithVersion(accountId)
    requireApprovedStoredHashFormatAndCostBounds(previous)

    withLimitedKdfPermit():
        oldPasswordValid = passwordHasher.verify(
            previous.encodedHash,
            encodeByStoredPasswordPolicy(oldPassword, previous.encodingVersion)
        )
    if not oldPasswordValid:
        auditFailedAttemptWithoutSecrets(accountId)
        return genericChangeFailure()

    requireAdditionalMfaIfPolicyRequires(accountId, context)
    validateNewPasswordPolicy(newPassword)
    requireNewPasswordDifferentFromCurrent(
        newPassword, oldPassword, previous.encodingVersion
    )

    # Sinh hash từ mật khẩu mới: thư viện tạo SALT MỚI.
    withLimitedKdfPermit():
        replacementHash = passwordHasher.hash(
            encodeByCurrentPasswordPolicy(newPassword),
            currentPasswordHashPolicy
        )

    replaced = updateCredentialIfVersionMatches(
        accountId,
        expectedCredentialVersion = previous.version,
        newEncodedHash = replacementHash,
        newEncodingVersion = currentPasswordEncodingVersion,
        incrementCredentialVersion = true,
        changedAt = trustedServerTime()
    )
    if not replaced:
        return safeRetryAfterReauthentication()

    revokeOrRefreshSessionsAndTokensByPolicy(accountId, context)
    recordPasswordChangedSecurityEventWithoutSecrets(accountId)
    enqueueChangeNoticeWithoutPasswordsOrTokens(accountId)
    return passwordChangeSuccess()
~~~

Trong thực tế, kiểm tra `newPassword` khác `oldPassword` dựa trên **các quy tắc byte/Unicode nhất quán**; không đưa mật khẩu vào log hoặc response để thông báo “khác bao nhiêu ký tự”. Một số chính sách cần kiểm tra lịch sử mật khẩu; điều đó phải được thiết kế riêng, không bắt buộc lưu plaintext hoặc SHA-256 không salt của mật khẩu cũ.

Lưu ý rằng reauthentication có thể yêu cầu chính mật khẩu hiện tại; việc xác minh lại trong hàm là minh họa luồng phổ biến. Nếu một hệ thống cho phép dùng passkey hoặc yếu tố tương đương để xác thực lại, điều kiện chấp nhận phải được định nghĩa rõ theo mức tin cậy và yêu cầu chính sách; không tự bỏ mọi bước reauth chỉ vì đang có access token.

## 7. Ví dụ Python với argon2-cffi

Khi dùng thư viện cấp cao như `argon2-cffi`, API `PasswordHasher.hash` **tự sinh salt mới**. API `verify` đọc salt và các tham số từ chuỗi hash đã lưu. Ví dụ chỉ tập trung vào đúng hành vi của KDF:

~~~python
from argon2 import PasswordHasher, exceptions

# Các tham số thực tế phải lấy từ policy được phê duyệt và benchmark.
hasher = PasswordHasher()

def verify_current_password(stored_hash: str, supplied: str) -> bool:
    try:
        return hasher.verify(stored_hash, supplied)
    except (exceptions.VerifyMismatchError,
            exceptions.VerificationError,
            exceptions.InvalidHashError):
        return False

def produce_replacement_hash(new_password: str) -> str:
    # MỖI LẦN gọi hash sẽ dùng salt ngẫu nhiên mới.
    return hasher.hash(new_password)

def demonstrate():
    current_password = "ExampleCurrentPassword!"
    new_password = "ExampleNewLongUniquePassword!"

    old_hash = produce_replacement_hash(current_password)
    assert verify_current_password(old_hash, current_password)

    new_hash = produce_replacement_hash(new_password)
    assert new_hash != old_hash
    assert verify_current_password(new_hash, new_password)
    assert not verify_current_password(new_hash, current_password)

    # Cùng mật khẩu tạo hai hash thường khác nhau do SALT MỚI.
    another_hash = produce_replacement_hash(new_password)
    assert new_hash != another_hash
    assert verify_current_password(another_hash, new_password)
~~~

Đây là ví dụ giáo dục, không phải endpoint đổi mật khẩu hoàn chỉnh. Code thật cần giới hạn input, reauth/MFA, kiểm tra quyền, giới hạn số phép KDF đồng thời, lưu hash nguyên tử, quản lý phiên, audit và lỗi có kiểm soát. **Không dùng các mật khẩu ví dụ làm mật khẩu thật**. Khi bắt exception, log phải phân biệt lỗi dữ liệu/hạ tầng cho vận hành nhưng không trả chi tiết nội bộ hoặc cấp quyền cho client.

Nếu có nhiều chính sách hash cũ, thư viện cần hỗ trợ verify theo metadata đã lưu và có cách xác định `needs_rehash`; chỉ sau khi verify thành công mới tạo hash mới bằng salt mới.

## 8. Thuật toán nào cần thao tác salt như thế nào?

| Thuật toán | Cách dùng salt khi hash mới | Khi verify bản ghi cũ | Lưu ý khi đổi mật khẩu |
|---|---|---|---|
| **Argon2id** | Thư viện cấp cao thường tự tạo salt; dạng PHC ghi salt và m/t/p | Dùng `verify` với chuỗi hash cũ | Cấu hình memory/time cost được benchmark; salt mới khi hash thay thế |
| **bcrypt** | `hash(newPassword, cost)` thường sinh 16 byte salt mới và ghi vào chuỗi bcrypt | `compare(oldPassword, storedHash)` lấy salt/cost cũ | Nhiều phiên bản chỉ xử lý 72 byte đầu; không cắt ngầm |
| **scrypt** | Caller hoặc wrapper tạo salt CSPRNG mới, lưu N/r/p và digest | Tính với salt/chi phí đã lưu, so kết quả an toàn | Chú ý bộ nhớ đỉnh, giới hạn đồng thời và các tham số từ record |
| **PBKDF2-HMAC** | Caller tạo salt CSPRNG mới, lưu PRF/iterations/dkLen | Tính với salt/iterations/PRF cũ, so digest bằng hàm timing-safe | Chủ yếu tốn CPU; không thay bằng SHA-256 trực tiếp |

Không nên nghĩ “salt của bcrypt phải giữ nguyên 22 ký tự khi đổi để giữ cấu trúc”. Chuỗi bcrypt mới có **một salt khác được mã hóa thành 22 ký tự**, còn **độ dài định dạng** của hash vẫn phù hợp. Tương tự, Argon2id có thể dùng salt mới và đồng thời tăng m/t/p mà không cần một cột salt riêng nếu chuỗi hash đã tự mô tả.

### Độ dài đầu vào và encoding

Password KDF làm việc với byte. Cùng một mật khẩu Unicode có thể được mã hóa khác nhau nếu đăng ký và xác minh sử dụng quy tắc khác. Một luồng đổi mật khẩu phải:

- Xác minh mật khẩu **cũ** với quy tắc encoding tương thích **bản ghi cũ**.
- Tạo hash mật khẩu **mới** với quy tắc encoding hiện hành được tài liệu hóa.
- Không `trim`, đổi chữ hoa/thường hoặc chuẩn hóa mật khẩu khác nhau một cách âm thầm giữa các endpoint.
- Kiểm tra giới hạn độ dài theo byte khi dùng bcrypt truyền thống; 72 byte không đồng nghĩa 72 ký tự Unicode.
- Đặt giới hạn input đủ để bảo vệ tài nguyên nhưng không gây trở ngại vô lý cho việc chọn passphrase dài.

Nếu hệ thống đổi encoding policy, không được giả định mọi hash cũ có thể verify theo encoding mới mà không cần bước tương thích.

## 9. Vì sao thay hash phải nguyên tử và kiểm soát race condition?

Giả sử có hai request song song:

~~~text
T0: credential_version = 7, password = OldP

Request A: xác minh OldP, chuẩn bị hash mật khẩu NewP_A.
Request B: xác minh OldP, chuẩn bị hash mật khẩu NewP_B.

Nếu ghi đè vô điều kiện:
  A ghi NewP_A
  B ghi NewP_B
=> A có thể được báo đổi thành công nhưng cuối cùng chỉ NewP_B hoạt động.
~~~

Hoặc request A thực hiện **đổi mật khẩu**, còn request B đăng nhập bằng hash cũ rồi **rehash nâng cost**. Nếu B ghi đè sau A, password cũ có thể được khôi phục một cách ngoài ý muốn.

Giải pháp là gắn **credential_version** hoặc điều kiện khớp hash trước khi update, và dùng **compare-and-swap (CAS)**:

~~~sql
-- SQL minh họa: ứng dụng tự đảm bảo giá trị tham số an toàn.
UPDATE account_credential
SET password_hash      = :new_hash,
    encoding_version   = :new_encoding_version,
    credential_version = credential_version + 1,
    changed_at         = :server_time
WHERE account_id = :account_id
  AND credential_version = :observed_version;
~~~

Nếu số dòng cập nhật bằng **0**, bản ghi đã đổi hoặc tài khoản không còn ở trạng thái dự kiến. Không được báo đổi mật khẩu thành công chỉ vì đã tính được hash mới; cần **thất bại an toàn**, xác thực lại hoặc xử lý xung đột theo policy. Nếu cập nhật thành công, phiên bản mới phải được ghi nhận để các phiên hoặc tác vụ đang chạy phát hiện credential đã thay đổi.

### Đừng giữ transaction khóa database trong lúc chạy KDF

Argon2id, scrypt, bcrypt hoặc PBKDF2 được thiết kế để tốn tài nguyên. Nếu bắt đầu transaction rồi khóa dòng credential suốt thời gian chờ KDF, hệ thống dễ gặp lock contention, timeout hoặc DoS. Thông thường:

1. Đọc credential và phiên bản.
2. Verify/hashing ở ngoài transaction dài, có giới hạn suất tính.
3. Commit **một cập nhật có điều kiện ngắn**.
4. Xử lý thu hồi phiên và outbox thông báo theo giao thức nhất quán.

Nếu nghiệp vụ có yêu cầu audit hoặc thu hồi phiên phải gắn chặt với update, có thể lưu sự kiện phiên bản/epoch và outbox trong cùng transaction, rồi thực thi vô hiệu hóa phiên đồng bộ/bất đồng bộ tùy mô hình rủi ro. **Chỉ xếp sự kiện vào queue không chứng minh ngay lập tức mọi token đã bị thu hồi**; cần xác định rõ thời điểm hiệu lực và xử lý thất bại.

## 10. Quản lý phiên sau khi đổi mật khẩu

Đổi credential là một sự kiện bảo mật quan trọng. Một số tài khoản có nhiều thiết bị, refresh token, cookie remember-me hoặc phiên MFA tạm. Chính sách phải nói rõ chúng được xử lý thế nào:

| Loại phiên/đối tượng | Quyết định cần xác định |
|---|---|
| Phiên hiện tại dùng để đổi mật khẩu | Giữ với xác thực lại phù hợp, yêu cầu login lại hay cấp lại session ID? |
| Phiên trên các thiết bị khác | Có thu hồi tất cả hoặc cho lựa chọn đăng xuất mọi thiết bị không? |
| Refresh token / remember-me | Có vô hiệu hóa khi credential_version tăng không? |
| Access token dạng tự chứa | Có cơ chế epoch/version kiểm tra hoặc blacklist để thu hồi hiệu lực chưa? |
| Phiên đang thực hiện MFA/challenge | Có yêu cầu khởi động lại nếu credential thay đổi trong lúc xác thực không? |
| Kết nối đang mở / tác vụ dài | Có dùng phiên bản credential hay tín hiệu thu hồi để từ chối quyền cũ? |

**Không có một cách xử lý duy nhất cho mọi sản phẩm.** Tuy nhiên, nếu đổi mật khẩu nhằm ứng phó nghi ngờ tài khoản bị chiếm quyền, giữ mọi phiên cũ hoạt động vô thời hạn là rủi ro lớn. Hệ thống phải có khả năng thu hồi phiên và token theo mức độ rủi ro, đồng thời xử lý thay đổi credential nhất quán với kiểm tra quyền ở các API khác.

### Ví dụ credential epoch

~~~text
account:
  credential_version = 9

session:
  authenticated_credential_version = 8

Nếu policy yêu cầu phiên luôn khớp phiên bản credential:
  version 8 != version 9 -> phiên cần tái xác thực/thu hồi
~~~

Mô hình này chỉ hoạt động nếu các điểm xác thực kiểm tra version theo tần suất phù hợp và không chỉ tin một access token tự chứa sống quá lâu mà không có khả năng thu hồi. Việc tăng version không mặc nhiên vô hiệu hóa một token offline nếu người nhận token không bao giờ kiểm tra sự thay đổi.

## 11. Mật khẩu mới khác cũ: salt mới có đủ không?

Không. **Salt mới làm hash khác**, nhưng không bảo đảm plaintext mới khác plaintext cũ. Để tránh thay mật khẩu “cho có”, ứng dụng có thể yêu cầu `P_new != P_current` theo policy, hoặc kiểm tra mật khẩu mới không thuộc những mật khẩu đã bị lộ.

### So sánh mật khẩu mới và cũ thế nào?

Nếu người dùng cung cấp cả mật khẩu hiện tại và mới, hệ thống có thể kiểm tra điều kiện “khác hiện tại” trong ngữ cảnh xử lý được bảo vệ. Hoặc có thể gọi `verify(newPassword, currentHash)` để biết mật khẩu mới có tương ứng bản ghi hiện tại hay không, nhưng cách này tiêu tốn thêm một phép KDF và phải nằm trong ngân sách tài nguyên.

Ví dụ lựa chọn:

~~~text
old password verified = true
candidate new password passes policy = true

if new password is equivalent to old password under encoding policy:
    reject password change under no-reuse policy
else:
    create NEW hash with NEW salt
~~~

Lưu ý: với bcrypt có hành vi giới hạn 72 byte ở một số triển khai, so sánh plaintext dựa trên số ký tự mà bỏ qua hành vi cắt byte có thể không phản ánh đúng **mật khẩu được KDF thực sự xử lý**. Cần kiểm soát độ dài/encoding từ đầu, không dùng các hash có nguy cơ truncation âm thầm.

### Có nên lưu danh sách mật khẩu cũ?

Nếu tổ chức buộc hạn chế tái sử dụng một số mật khẩu trước đây, **không lưu plaintext hoặc hash nhanh không salt** của các mật khẩu đó. Có thể thiết kế lưu lịch sử các password hash có salt riêng và xác minh ứng viên mật khẩu mới lần lượt với lịch sử bằng thư viện; cách này tăng chi phí KDF và độ nhạy dữ liệu, nên giới hạn số bản ghi, thời hạn, quyền đọc, tài nguyên và xem xét yêu cầu chính sách. Không giữ lịch sử vô thời hạn chỉ vì “càng nhiều càng an toàn”.

Trong nhiều trường hợp, chính sách mật khẩu dài/duy nhất, kiểm tra mật khẩu phổ biến hoặc đã lộ, trình quản lý mật khẩu và MFA đem lại lợi ích lớn hơn những quy tắc thay mật khẩu tùy ý theo lịch, không dựa trên rủi ro.

## 12. Nếu password hash cũ thuộc thuật toán lỗi thời

Một bản ghi có thể đến từ nhiều thế hệ:

~~~text
user A: bcrypt $2b$10$...
user B: Argon2id m=...,t=...,p=...
user C: PBKDF2-HMAC-SHA-256, iterations=...
user D: legacy SHA256(password), không salt
~~~

Khi người dùng đổi mật khẩu:

1. **Xác minh mật khẩu hiện tại bằng thuật toán cũ đã được cho phép**, đúng salt/cost/encoding của bản ghi. Với bản ghi legacy không salt, xác minh chỉ trong đường tương thích được kiểm soát.
2. **Tạo hash mật khẩu mới bằng policy hiện hành**, ví dụ Argon2id với salt CSPRNG mới; tuyệt đối không tái sử dụng salt cũ hoặc dùng `SHA256(password)` để tạo mới.
3. **Lưu nguyên chuỗi hash tự mô tả** hoặc schema đủ metadata, và tăng `credential_version`.
4. **Không băm lại chuỗi digest legacy như thể đó là mật khẩu mới**. Điều đó không tương đương `Argon2id(password)`.
5. Có kế hoạch cho tài khoản không bao giờ quay lại và cho sự cố hash cũ đã bị lộ; thay thuật toán sau sự cố không xóa được bản sao cũ trong tay đối thủ.

Đổi mật khẩu là thời điểm phù hợp để nâng cấp **đồng thời** thuật toán, chi phí và salt. Nếu có pepper, bản ghi mới phải dùng phiên bản pepper hiện hành theo thiết kế đã được đánh giá, trong khi verify hash cũ vẫn dùng pepper version tương ứng. Việc xoay pepper cũng có chi phí vận hành, khác với việc thay salt công khai.

## 13. Hiệu năng: một lần đổi có thể chạy hai hoặc nhiều KDF

Khác đăng ký chỉ cần hash mật khẩu mới, endpoint đổi mật khẩu thường thực hiện:

~~~text
1. KDF verify mật khẩu hiện tại  --> chi phí của bản ghi cũ
2. KDF hash mật khẩu mới         --> chi phí theo policy hiện hành
3. (tùy chọn) verify lịch sử     --> thêm chi phí mỗi hash được kiểm tra
~~~

Với Argon2id, mỗi phép có thể tiêu tốn hàng chục MiB RAM hoặc hơn, tùy tham số. Hai phép thực hiện **nối tiếp** có bộ nhớ đỉnh khác với hai phép thực hiện **đồng thời**; benchmark phải đo đường đổi mật khẩu đầy đủ, không chỉ một lần `hash` đơn lẻ.

### Ví dụ ngân sách có kiểm soát

Giả sử **chỉ để lập kế hoạch**:

- Thư viện Argon2id cấu hình memory cost \(M=64\) MiB cho mỗi phép hash.
- Server cho phép tối đa \(C=6\) tác vụ KDF đang chạy đồng thời.
- Mỗi tác vụ mất trung bình \(W=0{,}2\) giây trên hạ tầng đã đo.

Vùng làm việc cấu hình khi đủ sáu suất:

\[
RAM_{\text{KDF}}\approx C\times M=6\times64=384\ \mathrm{MiB}.
\]

Đây không phải tổng RSS hoặc yêu cầu RAM tối thiểu của cả ứng dụng; còn overhead, luồng, heap, cache, hệ điều hành và dự phòng. 0,2 giây là **giả định benchmark minh họa**; cost thực tế phụ thuộc CPU/RAM quota, cạnh tranh, thư viện và điều kiện tải.

Nếu mỗi lượt đổi cần verify và hash, thì ở chế độ tuần tự hai phép, chỉ riêng KDF đã mất khoảng `0,4 s` **theo giả định ví dụ**, chưa kể I/O, MFA, queue hoặc concurrency. Giới hạn số lượt đổi/giây, số phép KDF đồng thời và hàng đợi hữu hạn. Không hạ cost tự động khi CPU cao, vì như vậy có thể tạo các hash yếu trong đợt lạm dụng.

## 14. Những lỗi thường gặp với salt khi đổi

| Sai lầm | Hậu quả | Hướng sửa |
|---|---|---|
| Dùng lại salt của lần đăng ký khi tạo hash mới | Bỏ quy tắc tách biệt từng phiên bản hash | Sinh salt CSPRNG mới mỗi lần `hash` |
| Sinh salt mới trước khi verify mật khẩu cũ | Mật khẩu đúng có thể không khớp | Verify bằng **hash đã lưu**, gồm salt và cost cũ |
| Dùng email, timestamp hoặc account ID làm salt | Salt xác định/dự đoán, có thể tái sử dụng | Để thư viện password KDF sinh salt riêng |
| Giấu salt trong KMS và dùng cùng giá trị cho toàn hệ thống | Nhầm salt với pepper, mất tính riêng cho hash | Salt công khai trong bản ghi; pepper bí mật lưu riêng nếu dùng |
| Thấy hash mới khác nên cho rằng người dùng chắc chắn đã đổi plaintext | Salt mới tự làm hash khác | Kiểm tra chính sách không dùng lại mật khẩu riêng |
| Dùng SHA-256 trực tiếp vì đổi mật khẩu quá tốn CPU | Hash quá nhanh trước dò đoán ngoại tuyến | KDF chuẩn, work factor benchmark và giới hạn request |
| Hash được tạo mới nhưng cập nhật database vô điều kiện | Race có thể ghi đè password vừa đổi/reset | CAS/transaction theo credential version |
| Chỉ báo thành công khi tính xong hash, chưa commit | Người dùng nhận thông báo sai, credential không đổi | Chỉ thành công sau cập nhật có xác nhận |
| Không xử lý các phiên/token trước đó | Kẻ tấn công giữ phiên đã chiếm quyền | Chính sách revocation, epoch và reauth có kiểm chứng |
| Giữ mật khẩu plaintext trong queue để hash về sau | Tăng nguy cơ lộ dữ liệu trong lưu trữ bền vững | Hash trong đường xử lý được kiểm soát, không ghi plaintext |
| Tự sửa `$2b$10$` thành `$2b$12$` trong hash bcrypt | Hash không còn tương ứng phép dẫn xuất thật | Tạo hash mới từ plaintext người dùng cung cấp và salt mới |
| Tin rằng salt mới loại bỏ rủi ro hash cũ đã bị lộ | Đối thủ vẫn có bản sao lịch sử | Đánh giá sự cố, thay plaintext mật khẩu nếu cần, thu hồi phiên |

## 15. Tình huống thực hành

### Tình huống A — Đổi mật khẩu nhưng tái sử dụng salt

Ứng dụng đọc salt từ hash Argon2id hiện tại, sau đó dùng chính salt đó để tạo hash mật khẩu mới.

**Đánh giá:** Hash của mật khẩu mới vẫn có thể tính đúng và xác minh được, nhưng thiết kế bỏ nguyên tắc tạo salt riêng cho **mỗi lần phát sinh credential**. Hãy sinh salt ngẫu nhiên mới qua thư viện. Không cần truy vấn database để kiểm tra salt mới có khác tất cả salt cũ vì CSPRNG 128-bit đủ mạnh trong điều kiện sử dụng đúng.

### Tình huống B — Người dùng đổi sang đúng mật khẩu cũ

Hệ thống tạo hash mới với salt mới rồi thấy chuỗi hash khác hoàn toàn, nên kết luận người dùng đã chọn một mật khẩu khác.

**Đánh giá:** Kết luận sai. **Hash khác** có thể do **salt khác**. Nếu policy yêu cầu mật khẩu mới khác mật khẩu hiện tại, phải kiểm tra điều kiện đó trong ngữ cảnh bảo mật, không dựa trên việc so sánh hash mới/cũ.

### Tình huống C — Hai thiết bị đổi cùng lúc

Thiết bị A đặt `NewA`, thiết bị B đặt `NewB`, cả hai đều xác minh được mật khẩu cũ trước khi bên nào commit.

**Đánh giá:** Chỉ một request nên commit nếu cả hai quan sát cùng `credential_version`. Request còn lại gặp xung đột và cần xác thực lại. Nếu không CAS, việc báo thành công cho cả hai sẽ làm hành vi khó đoán và có thể ghi đè quyền của chủ tài khoản.

### Tình huống D — Đổi mật khẩu sau khi bị lộ database

Database tháng trước bị sao chép, trong đó có hash bcrypt cost thấp. Hôm nay ứng dụng tăng cost, tạo salt mới nhưng cho phép người dùng giữ nguyên mật khẩu.

**Đánh giá:** Hash mới được bảo vệ tốt hơn, nhưng bản sao cũ vẫn bị đối thủ dò đoán. Nếu mật khẩu đã bị lộ/đoán, salt mới không đủ. Cần đánh giá bắt buộc chọn mật khẩu khác, thông báo người dùng, kiểm tra chiếm quyền và thu hồi phiên phù hợp.

### Tình huống E — Đổi mật khẩu nhưng giữ tất cả refresh token

Người dùng đổi mật khẩu vì thấy một phiên đăng nhập lạ. Backend chỉ thay hash và giữ nguyên mọi refresh token đã phát hành.

**Đánh giá:** Đổi mật khẩu có thể không chặn được đối thủ đã giữ refresh token. Thiết kế phải có khả năng vô hiệu hóa những token/phiên theo mô hình rủi ro, và làm rõ khi nào thay credential có hiệu lực với các API dùng token.

### Tình huống F — Xác minh cũ bằng tham số mới

Bản ghi bcrypt cũ lưu cost 10, ứng dụng hiện tại dùng cost 12. Endpoint đổi mật khẩu cố tính lại hash cũ theo cost 12 để kiểm tra mật khẩu hiện tại.

**Đánh giá:** Sai. Verify phải đọc **cost và salt từ bản ghi cũ**. Sau khi xác minh thành công, tạo hash mật khẩu mới theo cost 12 với salt mới; không sửa metadata của hash cũ trước verify.

### Tình huống G — Bỏ mật khẩu hiện tại vì đã có cookie

Trang đổi mật khẩu cho phép thực hiện thao tác nhạy cảm trên một session cookie tồn tại hàng tuần, không yêu cầu reauthentication.

**Đánh giá:** Nếu cookie bị đánh cắp hoặc nạn nhân có thiết bị không khóa, đối thủ có thể đổi mật khẩu. Cần reauth đủ mới và MFA/phương thức phù hợp, bảo vệ CSRF và theo dõi sự kiện thay credential; không mặc nhiên tin session lâu ngày.

## 16. Bộ kiểm thử nghiệm thu

| Ca kiểm thử | Kết quả mong đợi |
|---|---|
| Đổi thành công từ mật khẩu A sang B | A không còn xác minh trên credential mới; B xác minh đúng; salt mới |
| Tạo hash hai lần với cùng mật khẩu và policy | Hash thường khác nhau do salt mới; cả hai verify đúng với mật khẩu đó |
| Nhập sai mật khẩu hiện tại | Không cập nhật hash/version; trả lỗi an toàn, có hạn mức thử |
| Không có phiên hoặc session quá cũ cho thao tác nhạy cảm | Không cho đổi khi chưa reauth đủ mức, kể cả password mới hợp lệ |
| CSRF với session cookie | Request không có token/nguồn hợp lệ bị chặn theo chính sách |
| Mật khẩu mới không đạt policy hoặc trùng cũ | Từ chối phù hợp; không tạo credential kém an toàn |
| Hash cũ dùng bcrypt/Argon2id/PBKDF2 với cost thấp | Verify đúng theo metadata cũ; hash mới theo policy hiện hành và salt mới |
| Bản ghi hash lỗi, cost/thuật toán lạ | Fail closed, không crash hoặc cấp phát vượt ngân sách |
| Mật khẩu Unicode, byte dài, khoảng trắng | Encoding nhất quán, không cắt/trimming ngầm; bcrypt 72-byte được kiểm tra |
| Hai yêu cầu đổi mật khẩu đồng thời | CAS ngăn ghi đè; request xung đột không được báo thành công |
| Đổi mật khẩu trùng lúc login rehash | Không khôi phục mật khẩu cũ do rehash ghi đè |
| Thay hash thành công nhưng phát thông báo gặp lỗi | Credential vẫn nhất quán, outbox/retry có kiểm soát, không phát lặp vô hạn |
| Thay mật khẩu sau sự cố | Các phiên/tokens bị xử lý theo policy; kiểm tra bản sao hash cũ không được coi là đã bảo vệ ngược |
| KMS/pepper không sử dụng được (nếu có) | Không bỏ pepper để chấp nhận xác minh hoặc tạo hash yếu hơn |
| Tải đổi/đăng nhập/đăng ký đồng thời | Giới hạn KDF/CPU/RAM và hàng đợi hữu hạn, không hạ work factor âm thầm |
| Kiểm tra log, queue, crash report và audit | Không chứa mật khẩu plaintext, pepper, token hoặc full hash không cần thiết |
| Đổi xong đăng nhập thiết bị khác | Hành vi đúng chính sách thu hồi phiên/refresh token và credential epoch |

Kiểm thử không nên chỉ kiểm tra `oldHash !== newHash`, vì hai hash có thể khác **chỉ do salt**, kể cả khi plaintext không đổi. Cần kiểm tra **quyền thay credential, tính đúng của verify, salt mới, cập nhật nguyên tử và xử lý phiên**. Load test phải đo đường thực tế gồm verify mật khẩu cũ, hash mật khẩu mới, MFA, database và xử lý quá tải.

## 17. Checklist trước khi đưa luồng đổi mật khẩu vào production

- [ ] Hash mới luôn có **salt CSPRNG mới**; không tái sử dụng salt theo tài khoản hoặc lấy salt cũ từ hash trước.
- [ ] Mật khẩu hiện tại được **verify bằng salt/cost/thuật toán đã lưu**, không tạo salt mới ở bước verify.
- [ ] Mật khẩu mới được hash bởi Argon2id, bcrypt, scrypt hoặc PBKDF2-HMAC theo **policy hiện hành**, không dùng SHA-256 trực tiếp.
- [ ] Không lưu plaintext password, không giải mã hash để khôi phục mật khẩu, không gửi mật khẩu qua log/queue/email.
- [ ] Quy tắc Unicode, byte length và giới hạn bcrypt 72-byte được ghi rõ, nhất quán giữa các phiên bản.
- [ ] Có recent reauthentication, MFA theo rủi ro, kiểm tra session/CSRF và rate limit cho endpoint đổi.
- [ ] Có chính sách ngăn dùng lại mật khẩu khi cần; không dùng phép so sánh hai hash khác salt để kết luận plaintext đã thay đổi.
- [ ] Lưu đầy đủ thuật toán, salt và cost trong chuỗi tự mô tả/schema, hỗ trợ verify hash cũ hợp lệ.
- [ ] Có `credential_version` hoặc cơ chế CAS, transaction ngắn và xử lý xung đột khi đổi/reset/rehash đồng thời.
- [ ] Có chính sách thu hồi phiên, refresh token và kiểm tra credential epoch; chỉ báo thành công sau commit hợp lệ.
- [ ] Có sự kiện audit, thông báo an toàn không chứa mật khẩu và quy trình xử lý lỗi gửi thông báo.
- [ ] Đã benchmark chi phí verify + hash mới, giới hạn số phép KDF đồng thời và không giảm cost khi quá tải.
- [ ] Nếu hash cũ từng bị lộ, đã đánh giá riêng rủi ro bản sao cũ và yêu cầu thay mật khẩu thực sự/ứng phó sự cố.
- [ ] Đã kiểm thử salt mới, sai mật khẩu cũ, phiên hết hạn, CSRF, race, migration, Unicode, KMS và revocation.

**Kết luận:** **Salt mới khi đổi mật khẩu** là nguyên tắc đơn giản nhưng quan trọng: bất cứ khi nào ứng dụng **tạo password hash thay thế**, hãy sinh một salt ngẫu nhiên mới bằng CSPRNG, dùng password KDF được kiểm chứng và lưu nguyên metadata cần xác minh. Đồng thời, **xác minh mật khẩu hiện tại phải dùng chính salt và tham số cũ đã lưu**, không dùng salt mới. Thiết kế an toàn còn cần xác thực lại quyền đổi, hạn chế tái sử dụng mật khẩu, cập nhật credential nguyên tử, quản lý phiên sau thay đổi và kế hoạch nâng cấp hash. Salt mới tách biệt các bản ghi; **work factor, mật khẩu khó đoán và bảo vệ vòng đời tài khoản** mới hoàn thiện khả năng chống tấn công.
