# MFA không thay thế hash an toàn: hai lớp phòng thủ cho hai mô hình tấn công

**MFA** (*multi-factor authentication*, xác thực đa yếu tố) yêu cầu người dùng chứng minh quyền truy cập bằng nhiều **loại yếu tố xác thực** độc lập, chẳng hạn một mật khẩu (điều người dùng biết) và một thiết bị/khóa bảo mật đã đăng ký (điều người dùng sở hữu hoặc kiểm soát). MFA có thể giảm đáng kể nguy cơ kẻ tấn công đăng nhập trực tuyến chỉ nhờ biết mật khẩu. Nhưng **MFA không thay thế việc lưu mật khẩu bằng password hashing an toàn**.

Tại sao? Khi đối thủ lấy được **bản sao cơ sở dữ liệu chứa password hash**, họ có thể thử đoán mật khẩu **ngoại tuyến trên máy của họ**. Những phép thử đó không đi qua màn hình MFA của ứng dụng. Nếu hệ thống lưu `MD5(password)`, `SHA256(password)` hoặc một password hash có chi phí quá thấp, đối thủ có thể kiểm tra nhiều mật khẩu ứng viên rất nhanh. MFA vẫn có thể ngăn họ đăng nhập trực tiếp khi yếu tố thứ hai được thực thi đúng, nhưng **không làm cho bản sao hash bị lộ khó bẻ khóa hơn**.

Trong module **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**, mục tiêu là hiểu cách lưu và xác minh mật khẩu trước nguy cơ dò đoán ngoại tuyến, phân biệt password hashing một chiều với mã hóa thông thường, so sánh Argon2id, bcrypt, scrypt, PBKDF2, sử dụng salt, điều chỉnh chi phí tính toán, nâng cấp hash và bảo vệ đường đăng nhập. Bài thuộc chương **MFA và password**, tập trung vào nguyên tắc: **password KDF và MFA bảo vệ các điểm yếu khác nhau; phải thiết kế cả hai nếu tài khoản vẫn cho phép đăng nhập bằng mật khẩu**.

## 1. Phân biệt chính xác hai lớp bảo vệ

| Lớp bảo vệ | Mục đích chính | Hoạt động ở đâu? | Không giải quyết trực tiếp điều gì? |
|---|---|---|---|
| **Password KDF có salt và work factor** | Làm chi phí thử đoán mật khẩu từ hash bị lộ cao hơn | Khi **tạo/verify** hash và trong mô hình đối thủ tính ngoại tuyến | Không tự ngăn người biết đúng mật khẩu đăng nhập online |
| **MFA** | Yêu cầu thêm bằng chứng trước khi **hoàn tất xác thực** | Quy trình đăng nhập, đổi yếu tố và hành động nhạy cảm | Không làm thay đổi độ khó tính các phép thử trên database hash đã lộ |
| **Rate limit và kiểm soát bot** | Hạn chế số lần thử qua endpoint công khai | Hệ thống online | Không giới hạn trực tiếp đối thủ đang thử hash trên phần cứng riêng |
| **Quản lý phiên/token** | Chặn sử dụng lại quyền truy cập sau khi xác thực | Cookie, access token, refresh token và các API | Không khiến mật khẩu yếu có entropy cao hơn |
| **Bảo vệ khôi phục tài khoản** | Tránh lấy lại tài khoản bằng thủ tục dễ giả mạo | Reset mật khẩu, mất MFA, đổi email hoặc thiết bị | Không thay thế KDF hoặc MFA khi đăng nhập bình thường |

Mỗi lớp có một **ranh giới tin cậy** khác nhau. Thiếu một lớp không thể được chữa bằng cách tăng mức độ hiện diện của lớp khác. Thí dụ, bắt người dùng nhập mã OTP mỗi lần đăng nhập không làm `SHA256(password)` trở thành password hash thích hợp; ngược lại, Argon2id có cấu hình tốt không bảo vệ được người dùng đã bị lừa nhập cả mật khẩu và OTP vào một trang giả.

### Ba mục tiêu không nên gộp làm một

1. **Bảo vệ bí mật lưu trữ:** nếu bản ghi credential bị sao chép, đối thủ phải tốn chi phí lớn cho mỗi phép đoán mật khẩu.
2. **Chống đăng nhập trái phép:** một mật khẩu đúng hoặc từng bị lộ chưa đủ để cấp phiên có đầy đủ quyền khi MFA được yêu cầu.
3. **Giữ quyền truy cập qua vòng đời tài khoản:** các thao tác đăng ký, đổi/reset mật khẩu, khôi phục MFA và thu hồi phiên đều phải tôn trọng cùng mô hình bảo vệ.

## 2. Trực tuyến và ngoại tuyến: hai con đường tấn công khác nhau

### 2.1. Dò đoán trực tuyến (*online guessing*)

Đối thủ gửi yêu cầu đăng nhập tới ứng dụng:

~~~text
Attacker -> POST /login(identifier, guessedPassword)
Server   -> tra credential
Server   -> verify password bằng KDF
Server   -> nếu đúng, yêu cầu MFA theo policy
Server   -> chỉ cấp phiên đầy đủ khi đã hoàn tất MFA
~~~

Đây là nơi **rate limiting, MFA, phát hiện bất thường và quản lý phiên** có tác dụng trực tiếp. Đối thủ phải tương tác với server và bị các kiểm soát online quan sát hoặc hạn chế.

### 2.2. Dò đoán ngoại tuyến (*offline cracking*)

Nếu bảng credential đã bị sao chép, đối thủ có thể tự chạy:

~~~text
stolenRecord = {
    algorithm: "pbkdf2-hmac-sha256",
    salt: "...",
    iterations: "...",
    derivedKey: "..."
}

for candidate in attackerPasswordList:
    result = PBKDF2(candidate, stolenRecord.salt, storedIterations)
    if result matches stolenRecord.derivedKey:
        candidate is a likely valid password
~~~

Không có request tới ứng dụng ở mỗi vòng đoán. Vì thế **mã MFA không được hỏi trong vòng lặp**, rate limit đăng nhập không kiểm soát được tốc độ thử, và người dùng có thể không thấy cảnh báo thử mật khẩu thất bại.

Password KDF được thiết kế để mỗi lần thử tốn thêm CPU và, với các thuật toán memory-hard, cả bộ nhớ. **Salt riêng** ngăn việc dùng trực tiếp một kết quả tính trước cho mọi tài khoản có cùng mật khẩu, nhưng salt công khai **không chặn** việc thử từng ứng viên với salt đó.

### 2.3. Đoán được mật khẩu có đồng nghĩa chiếm được tài khoản?

**Không nhất thiết.** Nếu mọi đường đăng nhập và khôi phục đều thực thi một yếu tố độc lập, việc biết mật khẩu chưa đủ để vào tài khoản. MFA có giá trị lớn ở bước này.

Tuy nhiên, mật khẩu đã biết vẫn gây rủi ro vì:

- Người dùng có thể **tái sử dụng** nó ở dịch vụ khác không có MFA.
- Một số đường **legacy, API, recovery hoặc thiết bị tin cậy** có thể không yêu cầu MFA đầy đủ.
- Đối thủ có thể lừa người dùng xác nhận một yêu cầu MFA hoặc đánh cắp phiên sau đăng nhập.
- Dữ liệu hash bị lộ có thể tiết lộ các mẫu trùng hoặc làm lộ mật khẩu trước khi hệ thống nâng cấp.
- Tài khoản có thể bị chuyển quyền bằng cách **thay email, vô hiệu MFA hoặc đặt lại mật khẩu** nếu quy trình recovery yếu.

Điểm quan trọng: **MFA làm giảm khả năng khai thác mật khẩu đã bị đoán để đăng nhập**, chứ không làm cho việc đoán hash đã bị lộ trở nên tốn kém hơn.

## 3. Mô hình đe dọa: những tình huống MFA không sửa được

| Tình huống | MFA giúp gì? | Password hashing vẫn cần gì? |
|---|---|---|
| Database chứa hash và salt bị lấy cắp | Có thể ngăn đăng nhập online bằng mật khẩu đã đoán nếu MFA luôn được thực thi | Salt CSPRNG riêng, password KDF có cost phù hợp, kiểm soát DB/backup |
| Hệ thống lưu `SHA256(password)` trực tiếp | Có thể chặn một số hành vi chiếm quyền sau khi đoán mật khẩu | **Phải thay thiết kế hash**; MFA không làm SHA-256 chậm |
| Người dùng dùng lại mật khẩu ở dịch vụ khác | Giảm rủi ro đăng nhập vào dịch vụ hiện tại | Kiểm tra mật khẩu đã lộ, hỗ trợ mật khẩu độc nhất và KDF đúng |
| Đối thủ có mật khẩu và lừa lấy OTP | MFA dạng OTP có thể bị phishing theo thời gian thực | KDF vẫn phải mạnh; ưu tiên yếu tố chống phishing nếu khả thi |
| Đối thủ đã lấy refresh token/session cookie | Yếu tố thứ hai đã có thể được hoàn tất ở một thời điểm trước | Quản lý phiên, thu hồi token và step-up authentication; KDF không thay thế được |
| Support bỏ MFA khi người gọi cung cấp thông tin cá nhân | MFA bị vượt qua ở đường recovery | Thiết kế recovery mạnh, không tiết lộ password hash hoặc quyền override tùy tiện |
| Đăng ký bot gây quá tải KDF | MFA đăng nhập không ngăn bot đăng ký trước khi có account | Giới hạn KDF đồng thời, rate limit, work factor không tự giảm |
| Tấn công khiến máy chủ ứng dụng lộ plaintext khi login | MFA có thể hạn chế một số đăng nhập nhưng không che plaintext trong bộ nhớ/log | Kiểm soát bí mật đầu vào, bảo vệ endpoint và hạ tầng |

Không có thuật toán hay yếu tố xác thực đơn lẻ giải quyết được tất cả các hàng trong bảng. Kiến trúc cần **phòng thủ nhiều lớp**, không phải lựa chọn giữa “bật MFA” và “lưu mật khẩu đúng”.

## 4. Password hashing an toàn là điều kiện riêng của hệ thống dùng mật khẩu

Một hệ thống sử dụng mật khẩu vẫn phải lưu password hash bằng một **password-based key derivation function (password KDF)** được lựa chọn và cấu hình đúng.

### Yêu cầu cơ bản

- **Không lưu plaintext password** hoặc bản mã mật khẩu có thể giải mã để thực hiện xác minh bình thường.
- **Không dùng trực tiếp** MD5, SHA-1 hay SHA-256 cho mật khẩu con người, kể cả khi toàn bộ tài khoản đã bật MFA.
- Sinh **salt ngẫu nhiên mới bằng CSPRNG cho mỗi lần tạo hash**. Salt không cần giữ bí mật và thường nằm trong chuỗi hash.
- Chọn **work factor** đủ tốn tài nguyên so với ngân sách vận hành và rủi ro dò đoán ngoại tuyến; benchmark theo hệ thống và rà soát theo thời gian.
- Lưu **thuật toán, phiên bản, tham số, salt và digest** ở định dạng tự mô tả hoặc schema có version.
- Dùng API `verify` chuyên dụng để xác minh mật khẩu theo **salt và cost đã lưu**, không hash lại với salt mới ở bước đăng nhập.
- Sau xác minh thành công, nếu hash cũ không đạt policy, có thể **rehash với salt mới** và cập nhật credential có điều kiện.
- Nếu dùng **pepper** như một bí mật máy chủ, quản lý riêng khỏi database và có chính sách rotate/recovery; pepper không thay salt hoặc MFA.

### So sánh các KDF thường gặp

| Thuật toán | Cấu hình liên quan | Đặc điểm | Lưu ý vận hành |
|---|---|---|---|
| **Argon2id** | Salt, memory cost `m`, time cost `t`, parallelism `p` | Memory-hard, thường được ưu tiên cho hệ thống mới khi khả thi | Giới hạn RAM đỉnh và số tác vụ đồng thời |
| **bcrypt** | Salt 128 bit tích hợp, cost | Password hash có chi phí tính toán điều chỉnh được | Nhiều triển khai chỉ xử lý **72 byte đầu vào**; cần policy byte/Unicode |
| **scrypt** | Salt, `N`, `r`, `p`, độ dài output | Memory-hard với tham số CPU/RAM | Theo dõi bộ nhớ, giới hạn chi phí từ bản ghi đã lưu |
| **PBKDF2-HMAC** | Salt, PRF, iterations, `dkLen` | Có thể phù hợp với những yêu cầu nền tảng/tuân thủ cụ thể | Chủ yếu tốn CPU, không có memory hardness như Argon2id/scrypt |
| **SHA-256 trực tiếp** | Không có work factor chuyên dụng | Hash rất nhanh | **Không phù hợp để lưu mật khẩu**, dù có MFA |

Không có phép đổi đơn giản giữa `bcrypt cost=12` và một cấu hình Argon2id hay PBKDF2 tương đương mức chống tấn công trên mọi phần cứng. Các giá trị được chọn phải theo chính sách áp dụng, thư viện, thiết bị và benchmark thực tế.

### Salt, work factor và MFA làm ba việc khác nhau

Giả sử hai tài khoản dùng cùng mật khẩu `P` nhưng salt khác nhau:

~~~text
hash_A = Argon2id(P, salt_A, m, t, p)
hash_B = Argon2id(P, salt_B, m, t, p)
~~~

Thông thường `hash_A` và `hash_B` sẽ khác. Salt giúp tránh đối chiếu và tái dùng trực tiếp kết quả giữa các bản ghi; **m/t/p** tăng chi phí tính một phép đoán; **MFA** mới là điều kiện bổ sung khi sử dụng tài khoản online. Không lớp nào làm tăng entropy vốn có của một mật khẩu yếu như `123456`.

## 5. Password hash không phải mã hóa có thể giải mã

Password hashing dùng một phép dẫn xuất một chiều. Khi xác minh, hệ thống tính lại hoặc dùng thư viện so khớp với bản ghi hiện có:

~~~text
validPassword = passwordHasher.verify(storedEncodedHash, submittedPassword)
~~~

Không có thao tác `decrypt(storedHash)` để lấy mật khẩu gốc. Điều này khác hẳn việc **mã hóa đối xứng** một chuỗi mật khẩu rồi giải mã để so với mật khẩu người dùng nhập. Nếu dùng khóa giải mã chung và khóa đó bị lộ, mật khẩu của nhiều người có thể bị khôi phục ngay.

MFA không sửa được nhược điểm của việc lưu **mật khẩu có thể giải mã**. Nếu kẻ tấn công lấy được mật khẩu plaintext hoặc khóa giải mã và bản mã, họ có thể dùng mật khẩu ở nơi khác, khai thác đường không có MFA hoặc lừa người dùng xác nhận yếu tố thứ hai.

**Lưu ý:** một số bí mật MFA, ví dụ secret TOTP, có nhu cầu được sử dụng lại để kiểm tra mã và có cách quản lý khác password hash. Không nên áp dụng máy móc “chỉ hash mọi thứ” cho TOTP rồi làm hỏng xác minh. Secret TOTP cần bảo vệ ở trạng thái nghỉ, quyền đọc chặt, quản lý khóa và chống lộ; password của con người vẫn cần password KDF một chiều. Với **recovery code ngẫu nhiên đủ entropy**, lưu digest/HMAC để đối chiếu một lần có thể phù hợp.

## 6. MFA thực sự gồm những yếu tố gì?

MFA đúng nghĩa kết hợp những **loại yếu tố khác nhau**, thay vì chỉ yêu cầu nhiều thông tin cùng loại. Ba nhóm kinh điển là:

1. **Something you know:** mật khẩu, PIN hoặc bí mật người dùng ghi nhớ.
2. **Something you have:** thiết bị/khóa bảo mật hoặc authenticator đã đăng ký.
3. **Something you are:** đặc điểm sinh trắc học trong giao thức phù hợp.

Hai mật khẩu hoặc mật khẩu cộng một câu hỏi bảo mật đều là các yếu tố thuộc loại **biết**, không tự trở thành MFA mạnh chỉ vì cần nhập hai trường.

### Các phương thức phổ biến

| Phương thức bổ sung | Khả năng và hạn chế | Lưu ý với mật khẩu |
|---|---|---|
| **WebAuthn/FIDO2 security key hoặc passkey** | Có thể chống phishing nhờ ràng buộc với nguồn gốc/RP khi triển khai đúng | Password hash vẫn cần mạnh **nếu còn hỗ trợ password login** |
| **TOTP từ ứng dụng authenticator** | Mã đổi theo thời gian, không phụ thuộc SMS | Có thể bị phishing theo thời gian thực; giới hạn thử và chống replay |
| **Push approval** | Thuận tiện nhưng có thể bị spam yêu cầu chấp nhận (*MFA fatigue*) | Ràng buộc tác vụ/thiết bị; xác nhận có ý thức, không tự chấp thuận |
| **SMS OTP** | Phổ biến, dễ triển khai tới nhiều người dùng | Rủi ro chuyển SIM/chiếm kênh, phishing; không tự coi là yếu tố mạnh nhất |
| **Email OTP/link** | Có thể hỗ trợ một số luồng | Không nhất thiết độc lập nếu email bị chiếm hoặc đăng nhập email dùng cùng mật khẩu |
| **Recovery code dùng một lần** | Đường dự phòng được phát trước khi mất yếu tố | Bảo vệ như bí mật khôi phục, giới hạn thử và thu hồi sau dùng |

**Phishing-resistant MFA** đáng cân nhắc cho tài khoản nhạy cảm, đặc biệt khi có nguy cơ tấn công giả trang. Tuy nhiên, nói “bật passkey” không tự sửa được một password database yếu nếu ứng dụng vẫn giữ đường đăng nhập mật khẩu và có thể xác minh password hash cũ.

### MFA không bảo đảm “an toàn tuyệt đối”

Đối thủ có thể chiếm một session cookie, thao túng quy trình khôi phục, lừa người dùng chấp nhận push hoặc khai thác thiết bị đã đăng nhập. Vì thế MFA cần kết hợp quản lý phiên, cảnh báo đăng nhập, bảo vệ thay đổi yếu tố và đánh giá hành vi bất thường.

## 7. Thiết kế luồng đăng nhập: hai bước, một quyết định cấp quyền

Luồng đăng nhập có mật khẩu và MFA có thể hình dung:

~~~mermaid
sequenceDiagram
    actor U as Người dùng
    participant API as Dịch vụ xác thực
    participant DB as Credential store
    participant KDF as Password verifier
    participant MFA as MFA verifier
    participant Session as Session manager

    U->>API: Identifier + password qua TLS
    API->>API: Kiểm tra input, rate limit, nguồn rủi ro
    API->>DB: Tìm password hash và metadata
    DB-->>API: Hash đã lưu hoặc nhánh an toàn khi không có account
    API->>KDF: Verify password theo salt/cost đã lưu
    KDF-->>API: Password đúng/sai
    alt Password sai hoặc không có account
        API-->>U: Lỗi đăng nhập chung
    else Password đúng
        API->>Session: Tạo trạng thái trước MFA, quyền rất hẹp
        API-->>U: Yêu cầu yếu tố bổ sung theo policy
        U->>API: Đáp ứng challenge MFA
        API->>MFA: Verify challenge đã ràng buộc với tài khoản/phiên
        MFA-->>API: MFA đúng/sai
        alt MFA sai hoặc hết hạn
            API-->>U: Từ chối/giới hạn thử, không cấp phiên đầy đủ
        else MFA đúng và account đủ điều kiện
            API->>Session: Hoàn tất xác thực và cấp session có quyền phù hợp
            Session-->>U: Kết quả đăng nhập
        end
    end
~~~

**Không cấp access token đầy đủ quyền ngay sau khi password đúng rồi “đánh dấu MFA pending” ở client.** Nếu token đó có thể gọi API nhạy cảm trước khi người dùng hoàn tất yếu tố thứ hai, MFA chỉ còn là trang giao diện, không phải rào cản bảo mật.

Một mô hình an toàn hơn có:

- **Trạng thái trước MFA** với scope hạn chế, chỉ cho phép hoàn tất/chấm dứt xác thực.
- **Challenge gắn với tài khoản, phiên tạm và hành động**, có TTL, số lần thử và chống replay.
- **Phân quyền phía server** dựa trên trạng thái xác thực đã hoàn tất, không tin cờ `mfaPassed=true` từ client.
- **Chỉ cấp phiên đầy đủ quyền** sau khi kiểm tra cả password, MFA và tình trạng tài khoản.
- **Theo dõi mức assurance của phiên** khi thực hiện thao tác nhạy cảm, tránh dùng xác thực cũ cho việc đổi email, tắt MFA hoặc thay credential.

## 8. Mã giả: Password KDF và MFA phải độc lập nhưng phối hợp

Ví dụ sau là **mã giả độc lập công nghệ**, nhấn mạnh các bước bảo vệ. Đây không phải mã production để sao chép nguyên xi.

~~~text
function beginPasswordLogin(identifier, password, request):
    enforceTLSAndRequestSizeLimits(request)
    enforceLoginRateLimit(identifier, request.riskSignals)
    account = findAccountByNormalizedIdentifier(identifier)
    credential = account ? account.passwordCredential : approvedDummyCredential
    validateStoredHashFormatAlgorithmAndCost(credential)

    withBoundedKdfPermit():
        passwordValid = passwordHasher.verify(
            credential.encodedHash,
            encodeByCredentialPolicy(password, credential.encodingVersion)
        )

    if not account or not passwordValid or not account.isAllowedToSignIn():
        auditFailureWithoutPasswordOrMfaSecret()
        return genericLoginFailure()

    # Chưa hoàn tất xác thực: chỉ có quyền tiến hành challenge MFA.
    if account.requiresMfa():
        partial = issueShortLivedRestrictedAuthenticationState(
            accountId = account.id,
            factorCompleted = "password",
            allowedAction = "complete-mfa"
        )
        return requestMfaChallenge(partial)

    return finishAuthenticationUnderApprovedPolicy(account, request)

function completeMfa(partialAuth, submittedFactor, request):
    enforceMfaRateLimitAndChallengeTtl(partialAuth, request)
    requireValidRestrictedAuthenticationState(partialAuth)
    account = loadAccountWithSecurityVersion(partialAuth.accountId)
    requireCorrectChallengeBindingAndCurrentAccountPolicy(account, partialAuth)

    verified = approvedMfaVerifier.verifyAndConsume(
        account,
        partialAuth.challenge,
        submittedFactor
    )
    if not verified:
        return genericAuthenticationFailure()

    invalidatePartialAuthState(partialAuth)
    return issueFullSessionAfterAllChecks(account, request)
~~~

**Các điểm mấu chốt:**

- Khi verify mật khẩu, dùng **salt/cost đã lưu**, không tạo salt mới.
- Nếu có tài khoản không tồn tại, phản hồi và timing cần được đánh giá để giảm account enumeration; dummy credential có thể giúp nhưng vẫn phải giới hạn CPU/RAM.
- `MFA.verifyAndConsume` phải xử lý **one-time challenge/code/recovery code** phù hợp phương thức. Không chấp nhận một OTP đã dùng nhiều lần khi giao thức yêu cầu chống replay.
- Một partial session không được phép **đổi mật khẩu, tắt MFA, thêm email, truy cập dữ liệu hoặc gọi API nghiệp vụ**.
- Sau khi cả hai yếu tố hợp lệ vẫn cần kiểm tra account disabled/locked, trạng thái rủi ro, force-reset và chính sách cấp phiên.
- Lỗi backend (database/KMS/MFA provider) phải **fail closed**, không bỏ yếu tố thứ hai chỉ vì dịch vụ OTP không phản hồi.

## 9. Ví dụ Node.js: hash và verify mật khẩu không phụ thuộc MFA

Ví dụ sử dụng gói `argon2` cấp cao trong Node.js để minh họa việc **mật khẩu được hash riêng**, trong khi MFA được điều phối ở lớp xác thực khác. Cần cài thư viện phù hợp và cấu hình tham số từ chính sách đã benchmark trước khi đưa vào sản phẩm.

~~~javascript
import argon2 from "argon2";

// Tham số minh họa, không mặc định đáp ứng mọi môi trường/chuẩn.
const passwordHashPolicy = {
  type: argon2.argon2id,
  memoryCost: 65_536,     // KiB
  timeCost: 3,
  parallelism: 1
};

export async function createPasswordHash(newPassword) {
  // argon2.hash sinh salt ngẫu nhiên mới bằng thư viện.
  // Code gọi phải giới hạn kích thước/encoding và số tác vụ đồng thời.
  return argon2.hash(newPassword, passwordHashPolicy);
}

export async function verifyPassword(storedEncodedHash, suppliedPassword) {
  // Verify theo salt/m/t/p lưu trong encodedHash.
  // Bản ghi phải được kiểm tra thuật toán/phiên bản/cost trước khi chạy KDF.
  try {
    return await argon2.verify(storedEncodedHash, suppliedPassword);
  } catch (error) {
    // Phân loại lỗi nội bộ trong hệ thống thật, không lộ chi tiết cho client.
    return false;
  }
}

export function needsPasswordRehash(storedEncodedHash) {
  return argon2.needsRehash(storedEncodedHash, passwordHashPolicy);
}
~~~

Đoạn này chỉ bao phủ lớp password KDF. **Không** tự thực hiện thuật toán TOTP/WebAuthn bằng phép so sánh chuỗi ở đây; cần thư viện MFA được kiểm chứng với kiểm tra challenge, thời hạn, nguồn gốc/ràng buộc thiết bị và chống replay theo giao thức.

Một API thực tế nên phân định:

~~~text
PasswordCredentialService:
  hash(newPassword) -> encodedPasswordHash
  verify(storedHash, candidate) -> boolean
  needsRehash(storedHash) -> boolean

MfaChallengeService:
  issueChallenge(account, partialSession) -> challenge
  verifyAndConsume(challenge, factorResponse) -> result

AuthenticationOrchestrator:
  completeAllRequiredFactors()
  checkAccountSecurityPolicy()
  issueSessionOnlyAfterCompletion()
~~~

**Chỉ vì đoạn code hash dùng Argon2id không có nghĩa luồng đăng nhập đã an toàn**. Phải kiểm tra triển khai giới hạn cost từ bản ghi cũ, input byte/Unicode, tài nguyên KDF, rate limit, phân quyền trước MFA, chống liệt kê tài khoản và các đường bypass.

## 10. Bảo mật dữ liệu MFA khác bảo mật password hash

Các phương thức MFA có loại bí mật và hợp đồng lưu trữ khác nhau. Không nên lấy câu “mật khẩu chỉ được hash” rồi giả định mọi thông tin MFA phải được lưu giống hệt.

| Dữ liệu | Gợi ý bảo vệ | Vì sao |
|---|---|---|
| Password của người dùng | Password KDF một chiều, salt CSPRNG riêng, work factor | Mật khẩu dễ bị đoán; phải tăng chi phí thử ngoại tuyến |
| TOTP shared secret | Bảo vệ bằng mã hóa khóa được quản lý chặt hoặc cơ chế bảo vệ secret phù hợp | Bộ xác minh thường cần secret để tính OTP mong đợi |
| WebAuthn public key / credential metadata | Lưu khóa công khai và dữ liệu cấu hình theo giao thức | Server xác minh chữ ký; không lưu private key của authenticator |
| Recovery code ngẫu nhiên đủ entropy | Lưu digest/HMAC thích hợp, cho dùng một lần | Tránh lưu raw recovery code và chống replay |
| OTP gửi SMS/email | Thử thách có TTL và giới hạn số lần kiểm tra; bảo vệ nội dung trên kênh | Mã ngắn có thể đoán online nếu không có rate limit |
| Session cookie / refresh token | Bí mật truy cập cần lưu và truyền an toàn, xoay/thu hồi theo chính sách | Đối thủ có token có thể không cần nhập lại password/MFA |

Với TOTP, việc dùng shared secret **không biến nó thành mật khẩu người dùng**. Chúng là hai loại bí mật với mô hình xác minh khác nhau, cần quản lý riêng và tránh lộ qua log, provisioning QR, backup hoặc ticket support.

## 11. MFA có thể bị vô hiệu qua khôi phục tài khoản

Một lỗi phổ biến là bảo vệ đường đăng nhập tốt nhưng để đường khôi phục trở thành lối vòng:

~~~text
Normal login:
  Password KDF verify -> MFA check -> full session

Weak recovery:
  "Tôi mất điện thoại" + biết email/ngày sinh
      -> support tắt MFA
      -> gửi link reset tới email mới
      -> đối thủ chiếm tài khoản
~~~

Để tránh điều này:

- **Tách quyền đặt lại password khỏi quyền vô hiệu/đăng ký lại MFA.** Một reset token không tự có quyền thay mọi yếu tố.
- Ưu tiên **recovery code đã phát trước**, phương thức MFA dự phòng hoặc passkey/thiết bị đã đăng ký từ trước.
- Không coi tên, ngày sinh, caller ID hoặc email/số điện thoại mới được khai báo là bằng chứng đủ để xóa MFA.
- Với tài khoản quyền cao, có thể yêu cầu **phê duyệt độc lập** hoặc thẩm định tăng cường theo policy.
- Recovery challenge cần **scope hẹp, TTL, one-time use**, kiểm tra lại tại thời điểm commit.
- Thay đổi email/MFA có thể cần cảnh báo tới **kênh đã đăng ký trước đó**, kiểm soát phiên và thời gian chờ theo rủi ro.
- Hành động từ support phải qua hệ thống quyền tối thiểu và audit, không được có nút “bỏ MFA” không kiểm soát.

**MFA mạnh nhưng khôi phục yếu vẫn là hệ thống xác thực yếu.** Tương tự, password hash mạnh không thể bù cho một luồng reset dùng token dự đoán được hoặc hỗ trợ khách hàng dễ bị thao túng.

## 12. Quy trình đổi, reset và nâng cấp mật khẩu khi tài khoản có MFA

### Đổi mật khẩu trong phiên đã xác thực

Một luồng đổi password nên kiểm tra **quyền thực hiện thao tác nhạy cảm**, ví dụ xác thực lại gần đây, password hiện tại và/hoặc yếu tố chống phishing theo mức rủi ro. Sau đó:

1. Verify mật khẩu cũ theo **salt/cost/thuật toán của hash đã lưu**.
2. Kiểm tra policy mật khẩu mới, kể cả mật khẩu đã lộ hoặc quá phổ biến.
3. Hash mật khẩu mới bằng **salt mới** và policy KDF hiện hành.
4. Commit bản ghi mới có `credential_version` và cơ chế cập nhật có điều kiện để tránh race.
5. Thu hồi/điều chỉnh phiên và thông báo an toàn theo chính sách.

MFA đã được bật **không phải lý do để giữ nguyên hash cũ yếu hoặc bỏ qua salt mới**.

### Đặt lại mật khẩu khi quên mật khẩu

Reset cần có quyền riêng, thường thông qua token CSPRNG đủ entropy, TTL, single-use và kênh khôi phục đã xác minh. Nếu có yêu cầu MFA riêng cho recovery, phải tôn trọng chính sách. Không gửi plaintext password qua email và không để việc reset tự động hủy mọi MFA.

Sau khi token được xác minh, người dùng đặt password mới; ứng dụng tạo KDF hash mới với salt mới. **Quyền đặt lại password không mặc nhiên là quyền truy cập toàn bộ dữ liệu** hoặc quyền tắt yếu tố thứ hai.

### Nâng cấp hash khi đăng nhập hợp lệ

Nếu tài khoản còn bcrypt cost thấp hoặc PBKDF2 iteration cũ, vẫn phải **verify theo tham số cũ**. Sau xác minh hợp lệ và hoàn tất các bước chính sách thích hợp, tạo hash mới bằng Argon2id hoặc KDF mục tiêu với salt mới, rồi cập nhật **CAS**:

~~~text
old = readCredential(accountId)
passwordMatched = oldKdf.verify(old.hash, submittedPassword)
if passwordMatched and requiredMfaCompleted:
    replacement = currentKdf.hash(submittedPassword) # Fresh salt
    updateOnlyIfCredentialVersionMatches(old.version, replacement)
~~~

Không chạy Argon2id trên digest bcrypt rồi tự gọi đó là một hash chuẩn của mật khẩu gốc. Muốn rehash chuẩn phải có **mật khẩu người dùng vừa nhập đúng**; nếu không còn mật khẩu thì sử dụng luồng đặt lại.

## 13. Phiên đăng nhập: MFA hoàn tất không bảo vệ một token đã bị đánh cắp

Nếu đối thủ đánh cắp một session cookie hoặc refresh token **sau** khi người dùng qua MFA, họ có thể sử dụng quyền đăng nhập mà không cần tự vượt qua password hash hoặc yếu tố thứ hai.

Hệ thống cần:

- Dùng HTTPS và cookie/session token được bảo vệ thích hợp (ví dụ `Secure`, `HttpOnly`, `SameSite` khi phù hợp).
- Giới hạn thời hạn phiên và refresh token, triển khai rotation/revocation theo kiến trúc.
- Phân biệt **đã qua MFA**, **MFA gần đây** và **đã xác thực lại cho thao tác nhạy cảm**; không mặc định phiên nhiều ngày có đủ quyền tắt MFA.
- Cân nhắc **step-up authentication** cho thay email, đổi mật khẩu, xuất dữ liệu hoặc hành động rủi ro.
- Có cơ chế thông báo và thu hồi phiên khác khi nghi ngờ chiếm quyền hoặc sau reset mật khẩu.
- Không để client tự đặt claim `mfa=true` và server chấp nhận mà không có xác minh.
- Quản lý token ở các API downstream: tăng `credential_version` **không tự vô hiệu hóa access token** nếu bên nhận không kiểm tra epoch/revocation.

Đây là lý do một sản phẩm có Argon2id + MFA vẫn cần quản lý phiên nghiêm túc. Chỉ hai cơ chế kia chưa bảo vệ các token quyền truy cập tồn tại sau khi xác thực thành công.

## 14. MFA fatigue, phishing và “trusted device”

### MFA fatigue

Nếu push MFA có thể bị kích hoạt liên tục sau khi đối thủ biết mật khẩu, người dùng có thể mệt mỏi và bấm chấp thuận. Một hệ thống có thể hạn chế tần suất challenge, hiển thị ngữ cảnh đăng nhập có ý nghĩa, dùng xác nhận gắn với giao dịch khi thích hợp và ưu tiên phương thức chống phishing cho tài khoản cần bảo vệ mạnh.

**Không spam push** khi người dùng từ chối: các lần thử thất bại cần chịu rate limit, cảnh báo rủi ro và có khả năng tạm ngăn luồng lạm dụng.

### Phishing theo thời gian thực

TOTP hoặc SMS OTP có thể bị lừa nhập vào trang giả rồi được chuyển tiếp tới trang thật trong khi còn hiệu lực. Vì vậy, không nên đồng nhất “có OTP” với “không thể phishing”. WebAuthn/FIDO2 với kiểm tra origin/RP ID đúng thường tạo cơ chế ràng buộc mạnh hơn với website thật.

### Trusted device / remember this device

Tính năng “đừng hỏi MFA lần sau trên thiết bị này” là **một chính sách cho phép bỏ challenge** trong điều kiện cụ thể, không phải bảo đảm mật khẩu yếu trở nên an toàn. Dữ liệu ghi nhớ thiết bị phải được ký hoặc ràng buộc/được bảo vệ phù hợp, giới hạn TTL, có cách thu hồi, và không mở rộng vĩnh viễn tới mọi thiết bị hay mọi hành động.

**Lưu ý đường legacy:** nếu có một endpoint login cũ, ứng dụng mobile cũ, API token hoặc kênh support cho phép bỏ MFA hoàn toàn, cần đánh giá nó như một đường vào tài khoản thực sự. Bảo mật tổng thể phụ thuộc **mọi đường chấp nhận mật khẩu**, không chỉ màn hình web chính.

## 15. Năng lực tính toán: KDF đắt, MFA không thay cơ chế chống DoS

Password KDF cần đủ tốn tài nguyên để chống offline cracking, nhưng server phải thực hiện nó cho mỗi lần kiểm tra mật khẩu online, bao gồm request sai do bot.

Giả sử cấu hình **minh họa**:

~~~text
Argon2id:
  memoryCost = 65536 KiB  ~ 64 MiB mỗi phép
  timeCost   = 3
  parallelism = 1

Max concurrent KDF per instance = 8
Configured KDF working memory  ~= 8 * 64 MiB = 512 MiB
~~~

512 MiB chỉ là **bộ nhớ làm việc cấu hình gần đúng**, không phải tổng RSS của process: còn overhead, heap, worker, stack, bộ nhớ OS và cạnh tranh CPU/băng thông bộ nhớ. Con số 8 tác vụ cũng chỉ minh họa, không phải khuyến nghị cố định.

Nếu bot gửi hàng nghìn request mật khẩu sai, nhiều request **không bao giờ tới bước MFA** nhưng vẫn tiêu tốn KDF. Vì vậy cần:

- Rate limit trước KDF theo nguồn, account và tín hiệu rủi ro, cùng quota toàn hệ thống.
- Giới hạn số phép KDF đang chạy và hàng đợi hữu hạn; không cấp phát vô hạn khi có nhiều request chưa xác thực.
- Kiểm tra kích thước input, encoding và format hash trước khi tính tài nguyên đắt đỏ.
- Bảo vệ đường đăng ký, đổi mật khẩu và reset vốn cũng tạo KDF hash.
- Không **giảm work factor âm thầm khi CPU cao**; đối thủ có thể gây tải để buộc tạo hash yếu.
- Giám sát độ trễ p50/p95/p99, CPU/RAM, queue wait, tỉ lệ từ chối và mức ảnh hưởng người dùng hợp lệ.

**MFA không bảo vệ server khỏi chi phí của bước password KDF nếu password được kiểm tra trước MFA.** Cần tính toán capacity cho toàn đường đăng nhập.

## 16. Lỗi thiết kế thường gặp

| Khẳng định hoặc triển khai sai | Vì sao sai? | Cách khắc phục |
|---|---|---|
| “Đã bật MFA nên SHA-256 trực tiếp đủ an toàn” | Database hash vẫn bị dò ngoại tuyến nhanh | KDF chuyên dụng có salt và cost được benchmark |
| “MFA khiến attacker không thể biết mật khẩu từ hash” | Vòng đoán ngoại tuyến không gọi ứng dụng/MFA | Phân biệt offline cracking và online login |
| “Salt không cần vì có OTP” | Hash trùng giữa tài khoản vẫn có thể tái dùng phép tính | Salt CSPRNG riêng cho mỗi hash |
| “Password KDF mạnh nên bỏ MFA được” | Mật khẩu có thể bị phishing, tái sử dụng hoặc lộ | MFA theo chính sách, ưu tiên phishing-resistant khi phù hợp |
| “Password đúng là cấp full JWT rồi đợi OTP” | JWT đã có quyền trước MFA | Partial-auth scope hẹp, full session chỉ sau đủ yếu tố |
| “Client nói MFA passed thì tin” | Client có thể tự sửa request | Challenge và kết quả MFA do server xác minh |
| “MFA provider lỗi thì cho qua tạm” | Biến lỗi hệ thống thành bypass | Fail closed; phục hồi theo policy được bảo vệ |
| “SMS tới số mới do caller đưa ra là đủ reset MFA” | Chỉ chứng minh kiểm soát kênh mới | Bằng chứng đã đăng ký trước và thẩm định recovery |
| “Token password reset đủ để hủy tất cả MFA” | Trộn quyền hai hành động nhạy cảm | Scope tách biệt, step-up hoặc recovery MFA riêng |
| “Tăng m/t/p bất kể hạ tầng chịu được không” | Có thể gây DoS hoặc outage | Benchmark, giới hạn concurrency và queue |
| “Hash lại password bằng salt mới trước verify” | Hash thường khác dù mật khẩu đúng | Verify theo hash/salt/cost đã lưu |
| “TOTP secret có thể lưu cùng password hash như một digest không dùng được” | TOTP verifier cần secret hoặc cơ chế xác minh phù hợp | Bảo vệ secret MFA theo giao thức và key management |
| “User đổi mật khẩu thì mọi access token tự hết hạn” | Token tự chứa có thể vẫn được chấp nhận | Session revocation/credential epoch thực thi thực tế |
| “Recovery code dùng lại được miễn chưa hết hạn” | Replay có thể chiếm lại tài khoản | Single-use, atomically consume, audit |
| “Passkey login nghĩa là phải giữ password fallback yếu để tiện” | Fallback yếu có thể thành đường bypass | Nếu có fallback password, vẫn áp dụng KDF và recovery policy mạnh |

## 17. Tình huống thực hành

### Tình huống A — Database bcrypt cost cũ bị lộ, mọi account có MFA

Đội phát triển cho rằng không cần xử lý vì kẻ tấn công sẽ không có yếu tố thứ hai.

**Đánh giá:** MFA có thể giảm rủi ro đăng nhập vào dịch vụ nếu áp dụng nghiêm ngặt, nhưng hash cost thấp vẫn khiến mật khẩu có thể bị dò ngoại tuyến, rồi bị dùng ở dịch vụ khác hoặc các đường bypass. Cần ứng phó sự cố, đánh giá sức mạnh hash/salt, yêu cầu mật khẩu mới theo mức rủi ro, nâng KDF và kiểm tra mọi đường đăng nhập/recovery.

### Tình huống B — Có MFA, nhưng password hash dùng SHA-256 không salt

Nhóm bảo mật nói rằng ngân sách MFA quan trọng hơn thay cơ chế lưu mật khẩu.

**Đánh giá:** Không phải lựa chọn một trong hai. MFA và KDF xử lý rủi ro khác nhau. Cần ngừng phát hành SHA-256 hash mới, verify legacy có kiểm soát, tạo KDF hash mới từ mật khẩu được xác minh đúng hoặc từ mật khẩu reset, kèm salt riêng.

### Tình huống C — API cấp access token ngay sau bước password

Sau password đúng, API trả một JWT đầy đủ scope, rồi frontend hiển thị màn hình OTP. Client bị can thiệp để bỏ qua OTP và gọi API.

**Đánh giá:** MFA không được thực thi ở backend. Cần chuyển sang trạng thái xác thực tạm, giới hạn scope, chỉ cấp token đầy đủ sau khi verify MFA và kiểm tra trạng thái account; mọi API nhạy cảm phải xác thực mức assurance thực tế.

### Tình huống D — Support tắt MFA bằng câu hỏi bảo mật

Người gọi biết ngày sinh và địa chỉ cũ của chủ tài khoản, nói mất điện thoại và xin vô hiệu MFA.

**Đánh giá:** Những thông tin đó dễ lộ và không phải bằng chứng độc lập đủ mạnh. Dùng recovery code/phương thức đã đăng ký trước hoặc quy trình thẩm định tăng cường; tài khoản đặc quyền có thể cần phê duyệt độc lập và thông báo tới kênh cũ.

### Tình huống E — Người dùng dùng lại mật khẩu đã lộ trên hệ thống khác

Ứng dụng lưu password bằng Argon2id và có MFA. Nhưng người dùng dùng cùng password ở dịch vụ không có MFA, nơi nó đã bị tiết lộ.

**Đánh giá:** Password hash của ứng dụng không tự xóa rủi ro từ hệ thống khác. Cần hỗ trợ chọn mật khẩu duy nhất, kiểm tra giá trị nằm trong danh sách mật khẩu đã lộ và thông báo thay thế khi cần. MFA giúp giảm khả năng chiếm tài khoản hiện tại, nhưng không bảo vệ các tài khoản khác dùng lại mật khẩu.

### Tình huống F — MFA push bị yêu cầu liên tục

Đối thủ biết mật khẩu, gửi nhiều yêu cầu push để người dùng mệt và bấm chấp thuận.

**Đánh giá:** Cần giới hạn tần suất yêu cầu, phát hiện bất thường, không tự retry vô hạn và cân nhắc xác nhận ràng buộc với hoạt động hoặc phương thức phishing-resistant. KDF không có tác dụng trực tiếp trong việc chặn người dùng nhấn chấp thuận nhầm.

### Tình huống G — Đổi mật khẩu nhưng refresh token vẫn hiệu lực

Người dùng đổi mật khẩu sau khi nghi bị chiếm tài khoản, backend chỉ cập nhật hash mới và giữ nguyên tất cả refresh token trên thiết bị khác.

**Đánh giá:** Kẻ tấn công có token hợp lệ có thể tiếp tục dùng phiên mà không nhập lại password/MFA. Cần chính sách thu hồi phiên/token, kiểm tra epoch ở downstream và audit sự kiện thay đổi credential.

### Tình huống H — Toàn bộ MFA được thay bằng passkey login

Sản phẩm chuyển sang xác thực không mật khẩu dựa trên WebAuthn/passkey và loại bỏ hoàn toàn password authentication cho một nhóm tài khoản.

**Đánh giá:** Nếu **thực sự không còn mật khẩu được hệ thống sử dụng để xác thực**, nhóm tài khoản đó không cần lưu password hash chỉ để duy trì một password fallback không cần thiết. Nhưng nếu vẫn có legacy password/API/recovery cho phép đăng nhập bằng password, **mọi bản ghi password còn dùng được vẫn phải được bảo vệ bằng KDF**, và recovery/passkey enrollment phải an toàn.

### Tình huống I — Dịch vụ MFA bị lỗi, login chuyển sang password-only

Một lỗi provider OTP khiến API tạm chấp nhận password đúng và cấp full session để tránh gián đoạn người dùng.

**Đánh giá:** Đây là **bypass MFA theo lỗi vận hành**. Nếu chính sách yêu cầu MFA, cần từ chối hoặc sử dụng phương thức dự phòng/recovery đã được phê duyệt; không tự động hạ assurance chỉ vì hệ thống bên ngoài không phản hồi.

## 18. Bộ kiểm thử nghiệm thu

| Ca kiểm thử | Kết quả mong đợi |
|---|---|
| Hai người dùng có cùng password | Password hash mới có salt riêng nên thường khác dù plaintext giống |
| Database có hash cũ cost thấp | Verify đúng theo tham số cũ; sau xác thực hợp lệ rehash với salt mới theo policy |
| Sai password, đúng MFA code | Không vượt bước password, không cấp quyền |
| Đúng password, sai MFA | Chỉ có partial state hoặc bị từ chối; không cấp full session |
| Đúng password, đúng MFA | Cấp full session sau khi kiểm tra account status và risk policy |
| Client tự đặt `mfaPassed=true` | Backend không tin cờ client; challenge được verify server-side |
| Token partial-auth gọi API dữ liệu | Bị từ chối vì scope không đủ |
| Challenge MFA hết hạn hoặc dùng lại | Bị từ chối, có rate limit và anti-replay |
| MFA provider/KMS không sẵn có | Không tự động chuyển sang password-only |
| Account không tồn tại, account có password sai | Phản hồi chung và kiểm soát timing/enumeration phù hợp |
| KDF cost/memory trong hash bị sửa quá lớn | Bị kiểm tra giới hạn trước khi chạy phép tính đắt đỏ |
| Mật khẩu UTF-8 dài với bcrypt | Quy tắc byte/72-byte rõ ràng, không cắt ngầm một cách nguy hiểm |
| Đổi password khi MFA còn pending | Không cho phép nếu policy yêu cầu xác thực đầy đủ/step-up |
| Reset password với token hợp lệ | Hash mới có salt mới; reset không tự động tắt MFA |
| Hủy MFA qua luồng support | Cần policy thẩm định phù hợp; không thể override tùy ý |
| Hai request dùng recovery code một lần | Tối đa một request có thể consume thành công |
| Tài khoản có passkey và password fallback | Password fallback phải dùng password KDF mạnh và các quy tắc MFA/recovery |
| Session cookie bị đánh cắp | Revocation/step-up theo mô hình rủi ro, không chỉ dựa vào MFA ở login trước |
| Đổi mật khẩu xung đột với rehash | CAS không ghi đè credential mới hoặc khôi phục password cũ |
| Lưu token/OTP/TOTP secret trong log | Không được có bí mật hoặc dữ liệu MFA không cần thiết trong telemetry |
| Bot gửi login hàng loạt | Rate limit và KDF pool/queue bảo vệ CPU/RAM, không hạ cost |
| Cảnh báo password bị lộ | Không tuyên bố MFA đã làm mật khẩu an toàn; hướng dẫn thay password duy nhất |
| TOTP/push bị phishing hoặc người dùng từ chối | Giới hạn thử, xử lý challenge và phát hiện hành vi bất thường |
| Xác thực qua endpoint legacy | Không có đường cấp full session chỉ bằng password nếu policy yêu cầu MFA |
| Thu hồi phiên sau sự cố | Mọi dịch vụ nhận token phải thực thi revocation/credential epoch theo chính sách |

Nên kết hợp unit test của password-hashing library với integration test qua endpoint login/recovery và load test tài nguyên KDF. **Không chỉ kiểm tra login đúng/sai**: cần chứng minh một token **trước MFA** không có quyền nhạy cảm và mọi đường khôi phục vẫn giữ được mức assurance yêu cầu.

## 19. Checklist trước khi triển khai MFA cùng password hashing

- [ ] Không dùng MFA làm lý do lưu password bằng MD5/SHA-1/SHA-256 trực tiếp hoặc mã hóa có thể giải mã.
- [ ] Mọi password hash còn sử dụng đều được tạo bằng Argon2id/bcrypt/scrypt/PBKDF2 phù hợp, salt CSPRNG riêng và cost được benchmark.
- [ ] Lưu đủ thuật toán, salt, work factor và phiên bản hash; dùng `verify` theo tham số cũ trước khi quyết định rehash.
- [ ] Phân biệt rủi ro **offline cracking** của database và **online account takeover** qua endpoint đăng nhập.
- [ ] MFA dùng yếu tố phù hợp chính sách và đủ độc lập; ưu tiên phishing-resistant khi rủi ro yêu cầu.
- [ ] Chỉ cấp phiên đầy đủ sau khi password, MFA và account/risk checks hoàn tất; partial state có quyền cực hẹp.
- [ ] Challenge MFA có TTL, ràng buộc account/phiên/hành động, rate limit và chống replay.
- [ ] Không để client tự xác nhận đã qua MFA; không bỏ MFA khi provider gặp lỗi.
- [ ] Có chính sách quản lý TOTP secret, WebAuthn public key, recovery code và session token đúng theo bản chất dữ liệu.
- [ ] Email/SMS MFA được đánh giá về mức độc lập, SIM swap, phishing và rủi ro kênh khôi phục.
- [ ] Mất MFA/đổi kênh recovery không tạo đường bypass password hoặc yếu tố thứ hai chỉ bằng thông tin cá nhân.
- [ ] Thao tác nhạy cảm có recent reauth/step-up, phân quyền server-side và audit.
- [ ] Có cơ chế thu hồi session, refresh token, remember-device và kiểm tra security epoch khi credential đổi hoặc có sự cố.
- [ ] Có rate limit đa chiều, giới hạn tác vụ KDF đồng thời và hàng đợi hữu hạn cho login/registration/reset.
- [ ] Không giảm work factor để xử lý quá tải, không lưu plaintext password trong log hay queue.
- [ ] Có kế hoạch loại bỏ hash legacy, rehash với salt mới sau xác minh hoặc reset an toàn khi cần.
- [ ] Đã kiểm thử password đúng/MFA sai, MFA đúng/password sai, replay, bypass, hỏng provider, recovery và token scope.
- [ ] Với passwordless account, xác định rõ liệu còn bất kỳ password fallback/legacy nào; nếu còn thì vẫn phải có KDF an toàn.

**Kết luận:** **MFA không thay thế hash an toàn** vì MFA chủ yếu kiểm soát **quyền đăng nhập hoặc hành động trực tuyến**, còn password hashing bảo vệ **mật khẩu được lưu** trước nguy cơ dò đoán từ một bản sao database bị lộ. Kẻ tấn công kiểm tra hash ngoại tuyến không cần gọi endpoint MFA; việc đoán được mật khẩu chưa chắc đủ chiếm tài khoản khi MFA được thực thi nghiêm ngặt, nhưng mật khẩu đó vẫn có thể bị tái sử dụng hoặc khai thác qua các đường yếu. Một hệ thống dùng mật khẩu cần **KDF có salt riêng, work factor được kiểm chứng, verify đúng tham số đã lưu**, kết hợp với **MFA được áp dụng thực sự ở server, recovery an toàn, rate limit và quản lý phiên**. Hai lớp này bổ sung cho nhau và phải được vận hành cùng nhau trong suốt vòng đời tài khoản.
