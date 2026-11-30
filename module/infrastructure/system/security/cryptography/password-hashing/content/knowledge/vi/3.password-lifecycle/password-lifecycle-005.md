# Hành vi đặt lại mật khẩu trong vòng đời mật khẩu

**Đặt lại mật khẩu** (*password reset*) là quy trình cho phép chủ tài khoản đặt một mật khẩu mới khi không thể hoặc không muốn sử dụng mật khẩu hiện tại. Trong vòng đời mật khẩu, đây là một thao tác **thay thế thông tin xác thực** có rủi ro cao: người gửi yêu cầu chưa đăng nhập, nên hệ thống phải kiểm chứng quyền kiểm soát một kênh khôi phục đáng tin cậy trước khi thay đổi mật khẩu.

Trong phạm vi **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**, một quy trình đặt lại an toàn phải kết nối được ba phần: (1) xác minh quyền thực hiện đặt lại bằng một cơ chế khôi phục có giới hạn; (2) tạo password hash mới bằng thuật toán chuyên dụng, có salt và chi phí phù hợp để chống dò đoán ngoại tuyến; (3) cập nhật trạng thái tài khoản, phiên đăng nhập và dấu vết bảo mật một cách nhất quán. Mật khẩu cũ **không được giải mã, gửi lại hoặc hiển thị**: password hashing là phép dẫn xuất một chiều, khác mã hóa thông thường.

## 1. Phân biệt đặt lại, thay đổi và khôi phục tài khoản

| Nghiệp vụ | Điểm bắt đầu | Bằng chứng được kiểm tra | Kết quả |
|---|---|---|---|
| **Đổi mật khẩu** (*password change*) | Người dùng đang ở phiên đăng nhập được xác thực | Mật khẩu hiện tại hoặc xác thực lại phù hợp với rủi ro | Thay thế hash mật khẩu và xem xét thu hồi các phiên |
| **Đặt lại mật khẩu** (*password reset*) | Người dùng chưa đăng nhập hoặc không nhớ mật khẩu | Token đặt lại hoặc bằng chứng kiểm soát kênh khôi phục theo chính sách | Cấp quyền **chỉ để đặt mật khẩu mới**, rồi ghi hash mới |
| **Khôi phục tài khoản** (*account recovery*) | Mất cả mật khẩu và/hoặc các yếu tố, kênh xác thực | Quy trình xác minh danh tính/khôi phục bổ sung, được thiết kế riêng | Khôi phục quyền truy cập theo mức đảm bảo yêu cầu |

Các thao tác này không đồng nghĩa. Người có quyền đọc email thường có thể thực hiện luồng đặt lại qua email, nhưng **quyền đọc email không mặc nhiên chứng minh quyền sở hữu các yếu tố MFA khác**. Nếu tài khoản yêu cầu MFA, đặt lại mật khẩu không được âm thầm gỡ MFA hoặc tự nâng cấp một phiên chưa hoàn thành xác thực lên phiên đầy đủ. Với tài khoản đăng nhập hoàn toàn bằng nhà cung cấp danh tính (SSO) và không có mật khẩu nội bộ, ứng dụng không nên tạo thêm đường đặt lại mật khẩu cục bộ.

Một hành vi đúng cần trả lời cụ thể: ai được phép gửi yêu cầu, gửi tới kênh nào, bằng chứng hết hiệu lực khi nào, khi nào mật khẩu cũ thực sự mất hiệu lực, và những phiên đang đăng nhập sẽ được xử lý ra sao.

## 2. Mô hình đe dọa: bảo vệ điều gì?

Hãy xét một dịch vụ có chức năng “Quên mật khẩu” gửi liên kết đến địa chỉ email đã xác minh của người dùng. Kẻ tấn công có thể biết địa chỉ email của nạn nhân, gửi rất nhiều yêu cầu, thử đoán mã, đọc các bản ghi ứng dụng bị lộ hoặc lợi dụng một hộp thư đã bị xâm nhập.

| Nguy cơ | Ví dụ | Yêu cầu của thiết kế |
|---|---|---|
| **Liệt kê tài khoản** (*account enumeration*) | Form báo “Email này chưa đăng ký” | Phản hồi công khai giống nhau cho tài khoản có và không tồn tại; xem xét cả thời gian, mã HTTP và luồng khôi phục |
| **Lạm dụng gửi email/SMS** | Spam hàng trăm yêu cầu đặt lại đến một người | Rate limit theo tài khoản, địa chỉ nguồn, thiết bị và ngưỡng gửi; giám sát hành vi bất thường |
| **Đoán hoặc dùng lại token** | Token quá ngắn, có quy luật, không hết hạn, sử dụng nhiều lần | Token ngẫu nhiên bằng CSPRNG, đủ entropy, giới hạn thời gian, giới hạn số lần thử, chỉ dùng một lần |
| **Rò rỉ token qua hạ tầng** | Liên kết nằm trong access log, browser history, analytics hay Referer | HTTPS, trang không chứa tài nguyên bên thứ ba, chính sách Referrer, cấu hình che giấu URL và bảo vệ log |
| **Chiếm hộp thư khôi phục** | Kẻ tấn công truy cập email của nạn nhân | Coi email là kênh có thể bị xâm nhập, cảnh báo thay đổi, bảo vệ MFA và quy trình phục hồi bổ sung |
| **Ghi đè cập nhật đồng thời** | Hai token cùng được đổi hoặc mật khẩu đổi đúng lúc token được dùng | Giao dịch và cập nhật có điều kiện; token hết hiệu lực khi thông tin xác thực đã thay đổi |
| **Giữ phiên sau đặt lại** | Mật khẩu mới đã lưu nhưng phiên của kẻ tấn công vẫn truy cập được | Xác định chính sách thu hồi phiên, refresh token và các thông tin xác thực liên quan |
| **Dò đoán mật khẩu ngoại tuyến** | Lộ bảng chứa hash mới sau đặt lại | Hash mật khẩu bằng Argon2id/scrypt/bcrypt/PBKDF2 theo chính sách, salt riêng, tham số chi phí đã kiểm tra |

Đặt lại mật khẩu **không phải** cách che giấu hay khôi phục mật khẩu cũ. Thông báo qua email không phải cơ chế chống dò đoán ngoại tuyến; nó chỉ là một kênh chuyển bằng chứng tạm thời. Ngược lại, rate limiting không thể bảo vệ một bảng hash đã bị kẻ tấn công sao chép để đoán trên máy của họ.

## 3. Hợp đồng hành vi của luồng đặt lại

Một luồng tham chiếu gồm bốn giai đoạn có kiểm soát rõ ràng.

### Giai đoạn A — Nhận yêu cầu “Quên mật khẩu”

1. Người dùng nhập định danh tài khoản (ví dụ email); ứng dụng kiểm soát tần suất gửi yêu cầu và định dạng dữ liệu đầu vào.
2. Giao diện luôn đưa ra thông báo trung tính, chẳng hạn: **“Nếu tài khoản đủ điều kiện và địa chỉ này đã đăng ký, chúng tôi sẽ gửi hướng dẫn đặt lại mật khẩu.”**
3. Nếu tài khoản hợp lệ, có kênh khôi phục đã xác minh và được phép đặt mật khẩu cục bộ, máy chủ tạo token ngẫu nhiên mới, gắn với mục đích *password_reset*, tài khoản, thời hạn và trạng thái sử dụng.
4. Chỉ gửi liên kết qua kênh đã xác minh theo chính sách. Địa chỉ đích phải lấy từ thông tin đã đăng ký đáng tin cậy, không lấy từ một địa chỉ tùy ý do bên gửi yêu cầu cung cấp.
5. Nếu không tìm thấy tài khoản hoặc tài khoản không đủ điều kiện, ứng dụng không gửi token nhưng vẫn giữ hành vi giao diện khó phân biệt. Chênh lệch thời gian gửi email bất đồng bộ cũng cần được kiểm tra để tránh vô tình tiết lộ sự tồn tại tài khoản.

**Không thay mật khẩu, khóa mật khẩu cũ hoặc đăng xuất người dùng chỉ vì có ai đó gửi yêu cầu đặt lại.** Nếu làm vậy, kẻ tấn công có thể gây gián đoạn truy cập bằng các yêu cầu ẩn danh.

### Giai đoạn B — Chứng minh quyền dùng token

1. Người dùng mở liên kết qua HTTPS đến đúng hostname chính thức.
2. Máy chủ kiểm tra token có tồn tại, đúng mục đích, còn hạn, chưa sử dụng và còn gắn với phiên bản thông tin xác thực hiện tại.
3. **HTTP GET chỉ hiển thị form hoặc phiên đặt lại tạm thời**: việc truy cập link, kể cả do bộ quét an toàn email tự động mở, không được tiêu thụ token hoặc đổi mật khẩu.
4. Người dùng nhập mật khẩu mới và gửi bằng POST. Máy chủ kiểm tra lại token tại thời điểm ghi thay đổi; việc chỉ kiểm tra thành công khi mở form là chưa đủ.

Liên kết đặt lại là một loại **bearer credential**: ai có token hợp lệ có thể thực hiện tác vụ mà token cho phép. Không nhúng token này vào các URL ngoài hệ thống, script theo dõi, công cụ phân tích hoặc thông báo lỗi.

### Giai đoạn C — Ghi mật khẩu mới một cách nguyên tử

1. Kiểm tra chính sách mật khẩu mới: độ dài hợp lý, mật khẩu phổ biến/đã bị lộ khi có thể kiểm tra, giới hạn đầu vào để tránh lạm dụng tài nguyên và cách mã hóa Unicode nhất quán.
2. Gọi thư viện password hashing được tin cậy để tạo **salt ngẫu nhiên mới** và một hash mới theo chính sách hiện tại. Có thể dùng Argon2id với chi phí bộ nhớ/thời gian đã benchmark; các hệ thống có ràng buộc khác cần lựa chọn thuật toán đã được tổ chức phê duyệt.
3. Trong giao dịch hoặc cơ chế đồng bộ tương đương, kiểm tra lại token rồi cập nhật hash và đánh dấu token đã dùng; đồng thời vô hiệu hóa các token đặt lại còn tồn tại theo chính sách. Cạnh tranh giữa hai yêu cầu không được cho phép token được sử dụng thành công hai lần.
4. Tăng phiên bản thông tin xác thực hoặc mốc thay đổi mật khẩu để các token cũ và các phiên cần thu hồi bị phát hiện là không hợp lệ.
5. Trả kết quả thành công **chỉ khi thay đổi đã được ghi bền vững**. Thất bại giữa chừng phải được xử lý nhất quán, không để trạng thái “token đã tiêu thụ nhưng mật khẩu chưa đổi” do giao dịch bị chia cắt không kiểm soát.

Một số ứng dụng cần giữ đăng nhập các phiên ít rủi ro theo chính sách riêng. Tuy nhiên, khi đặt lại sau mất quyền truy cập hoặc nghi bị chiếm tài khoản, phương án bảo mật thường là thu hồi phiên cũ (kể cả refresh token) và yêu cầu đăng nhập lại. Cách làm cụ thể phải tính đến nơi lưu phiên và khả năng thu hồi thực tế; chỉ xóa cookie trên trình duyệt hiện tại không thu hồi phiên ở thiết bị khác.

### Giai đoạn D — Hoàn tất và thông báo

Giao diện xác nhận mật khẩu đã được cập nhật, hướng người dùng tới trang đăng nhập chính thức. Mặc định không tự đăng nhập chỉ nhờ hoàn tất quy trình đặt lại; nếu sản phẩm có yêu cầu tự đăng nhập, đó là một quyết định xác thực riêng phải được đánh giá cùng MFA và rủi ro chiếm kênh khôi phục.

Hệ thống gửi **thông báo bảo mật** đến địa chỉ đã xác minh về việc mật khẩu đã thay đổi, nêu thời điểm và cách báo cáo nếu người dùng không thực hiện; không chứa mật khẩu mới, hash hay token. Thông báo và sự kiện audit cần được xử lý đáng tin cậy, kể cả khi dịch vụ email đang lỗi: ví dụ ghi một sự kiện vào outbox trong cùng giao dịch rồi gửi sau.

## 4. Sơ đồ dòng trạng thái

~~~mermaid
sequenceDiagram
    actor U as Người dùng
    participant UI as Form quên mật khẩu
    participant API as API khôi phục
    participant DB as Kho xác thực
    participant Mail as Email đã xác minh
    participant KDF as Thư viện hash

    U->>UI: Nhập email
    UI->>API: POST yêu cầu đặt lại
    API->>API: Kiểm tra giới hạn tần suất
    API->>DB: Tra điều kiện khôi phục
    opt Tài khoản đủ điều kiện
        API->>API: Sinh token ngẫu nhiên
        API->>DB: Lưu digest, TTL, mục đích, phiên bản
        API->>Mail: Gửi liên kết HTTPS
    end
    API-->>UI: Thông báo trung tính
    Mail-->>U: Liên kết đặt lại
    U->>API: GET link
    API->>DB: Kiểm tra token
    API-->>U: Form nhập mật khẩu mới
    U->>API: POST token và mật khẩu mới
    API->>DB: Kiểm tra lại token còn hợp lệ
    API->>KDF: Tạo hash mới, salt mới
    KDF-->>API: Hash tự mô tả
    API->>DB: Giao dịch: đổi hash, tiêu thụ token, tăng phiên bản
    DB-->>API: Commit thành công
    API-->>U: Hoàn tất; đăng nhập lại
    API->>Mail: Gửi thông báo thay đổi mật khẩu
~~~

Nếu token hết hạn hoặc đã dùng, giao diện chỉ thông báo liên kết không còn hợp lệ và cho phép bắt đầu lại theo luồng chung. Không tiết lộ tài khoản đích, token nội bộ, kết quả truy vấn database hoặc thông tin nhạy cảm trong thông báo lỗi.

## 5. Thiết kế token đặt lại: khác password hash

### 5.1. Token phải được sinh ngẫu nhiên và chỉ có một mục đích

Token đặt lại nên là một giá trị opaque, được tạo từ **bộ sinh số ngẫu nhiên an toàn về mật mã (CSPRNG)**, ví dụ 32 byte ngẫu nhiên (256 bit) rồi mã hóa bằng Base64url để mang trong liên kết. Mức 256 bit là ví dụ có dư địa an toàn lớn; tiêu chí cốt lõi là token có entropy đủ cao và không thể đoán bằng cách tăng số tài khoản, thời điểm tạo hay giá trị trước đó.

Token được gắn với:

- **Mục đích:** chỉ đặt lại mật khẩu, không thể dùng làm session token, xác minh email, thay đổi MFA hay thực hiện hành động quản trị.
- **Tài khoản:** chỉ áp dụng cho tài khoản được cấp; kiểm tra theo bản ghi phía máy chủ, không tin một account ID tự khai trong yêu cầu.
- **Hiệu lực ngắn:** ví dụ 15–30 phút tùy chính sách và độ trễ kênh email; giới hạn cụ thể phải được cấu hình và kiểm thử.
- **Trạng thái dùng một lần:** chỉ một lần đổi mật khẩu thành công; mọi thử lại phải bị từ chối.
- **Phiên bản thông tin xác thực:** token cấp trước lần đổi mật khẩu gần nhất phải hết hiệu lực.

Ưu tiên **lưu bản băm của token** trong database, không lưu trực tiếp token có thể sử dụng được. Với token ngẫu nhiên đủ entropy, SHA-256 (hoặc HMAC-SHA-256 nếu có chính sách dùng khóa máy chủ) phù hợp để tạo digest tra cứu. Điều này **không mâu thuẫn** với việc cấm SHA-256 trực tiếp cho mật khẩu: token do máy sinh có entropy cao, còn mật khẩu do con người chọn có thể đoán từ từ điển, nên mật khẩu cần Argon2id/bcrypt/scrypt/PBKDF2 có chi phí tính toán cao.

Ví dụ dữ liệu lưu phía máy chủ (mang tính minh họa, không ràng buộc một DBMS):

~~~text
password_reset_grant
  id                  = UUID
  account_id          = UUID
  token_digest        = SHA256(random_token)
  purpose             = "password_reset"
  expires_at          = timestamp
  consumed_at         = nullable timestamp
  credential_version  = integer at issuance
  created_at          = timestamp
~~~

Ứng dụng kiểm tra digest của token được gửi lên, so với bản ghi lưu, và kiểm tra mọi điều kiện về thời gian, mục đích, trạng thái và phiên bản. Nếu so sánh byte nhạy cảm trong mã ứng dụng, dùng hàm so sánh an toàn về thời gian thay vì tự viết. Giới hạn số lần gửi token sai và số lần tạo token vẫn cần có để bảo vệ dịch vụ.

### 5.2. Bảo vệ liên kết khi token đi qua trình duyệt và email

Ví dụ minh họa định dạng URL:

~~~text
https://accounts.example.com/reset-password?token=<opaque-random-token>
~~~

Đây là địa chỉ minh họa; hệ thống phải tạo hostname HTTPS từ **cấu hình tin cậy**, không ghép trực tiếp từ header `Host` do client điều khiển. Nếu không, kẻ tấn công có thể lợi dụng cách xây URL để chuyển liên kết đặt lại sang một miền giả mạo.

Trang đặt lại cần dùng TLS, `Referrer-Policy: no-referrer`, `Cache-Control: no-store` và tránh nhúng tài nguyên, analytics hoặc quảng cáo từ bên thứ ba. Token xuất hiện trong query có thể được ghi vào lịch sử trình duyệt, proxy và access log: phải che hoặc loại bỏ token khỏi log trên toàn bộ hạ tầng. Sau khi nhận link, có thể chuyển token vào trạng thái đặt lại phía máy chủ và loại token khỏi URL hiển thị trước khi tải nội dung ứng dụng khác, nhưng vẫn phải bảo vệ token trong các bước chuyển tiếp. Không gửi token tới endpoint bên ngoài qua redirect, không ghi token vào telemetry và không đưa token vào nội dung email xác nhận thay đổi.

Email nên nêu người nhận có thể bỏ qua nếu không yêu cầu, thời điểm hết hạn và một cách tự vào ứng dụng chính thức để yêu cầu lại. Không gửi mật khẩu mới, mật khẩu cũ hay câu hỏi bí mật có đáp án cố định. **Không tự động tiêu thụ token khi GET** vì các bộ quét an toàn email có thể mở liên kết trước người dùng.

## 6. Mã giả cho hành vi đúng

Đoạn mã sau mô tả hợp đồng xử lý, không phải API thực tế của một framework. Hàm `hashPassword` và `verifyDigest` phải được hiện thực bằng thư viện được kiểm chứng; các bước cập nhật DB phải dùng giao dịch hoặc điều kiện nguyên tử tương đương.

~~~text
function requestPasswordReset(inputEmail, requestContext):
    enforceRequestRateLimit(inputEmail, requestContext)
    account = findAccountForRecovery(normalizeEmailForLookup(inputEmail))

    if account exists and account.hasVerifiedRecoveryChannel
       and account.supportsLocalPassword and account.resetAllowed:
        rawToken = secureRandomBytes(32)
        digest = sha256(rawToken)
        expiresAt = now() + configuredTokenLifetime

        saveNewGrantAndApplyIssuancePolicy(
            accountId = account.id,
            tokenDigest = digest,
            purpose = "password_reset",
            credentialVersion = account.credentialVersion,
            expiresAt = expiresAt
        )
        enqueueRecoveryEmail(
            destination = account.verifiedEmail,
            url = canonicalHttpsResetUrl(base64url(rawToken))
        )

    return genericRequestAcceptedMessage()

function submitNewPassword(rawToken, newPassword, requestContext):
    enforceRedeemRateLimit(requestContext)
    rejectOversizedInputs(rawToken, newPassword)
    rawTokenBytes = decodeStrictBase64url(rawToken)
    digest = sha256(rawTokenBytes)

    # Có thể kiểm tra định dạng/token để phản hồi sớm,
    # nhưng phải kiểm tra lần nữa tại commit.
    grant = lookupGrantByDigest(digest)
    if grant is missing or grant.purpose != "password_reset":
        return genericInvalidOrExpiredLink()

    checkNewPasswordPolicy(newPassword)
    encodedPassword = encodePasswordConsistently(newPassword)
    newHash = passwordHasher.hash(encodedPassword, currentPolicy)
      # Dùng Argon2id hoặc lựa chọn được phê duyệt, salt mới.

    begin transaction
        lockedGrant = lockGrantForUpdate(grant.id)
        account = lockAccountForUpdate(lockedGrant.accountId)
        require lockedGrant.unconsumed
        require lockedGrant.expiresAt > databaseNow()
        require lockedGrant.purpose == "password_reset"
        require lockedGrant.credentialVersion == account.credentialVersion
        require account.resetAllowed

        account.passwordHash = newHash
        account.credentialVersion += 1
        account.passwordChangedAt = databaseNow()
        markGrantConsumed(lockedGrant.id)
        revokeOtherOutstandingResetGrants(account.id)
        recordSecurityEventWithoutSecrets(account.id, "PASSWORD_RESET")
        enqueueSecurityNotice(account.id)
    commit transaction

    invalidateSessionsAccordingToPolicy(account.id)
    return resetCompletedPleaseSignIn()
~~~

Hàm `normalizeEmailForLookup` chỉ xử lý **định danh tài khoản** theo quy tắc hệ thống; nó không được áp dụng tùy tiện lên **mật khẩu**. Nếu `checkNewPasswordPolicy` phải tra dịch vụ kiểm tra mật khẩu lộ, cần có chính sách xử lý lỗi, bảo vệ dữ liệu và không gửi mật khẩu gốc tới dịch vụ không đáng tin. Nếu bất kỳ bước xác minh hoặc giao dịch nào thất bại, thay đổi không được báo thành công.

Việc thu hồi phiên nằm ngoài cùng transaction nếu phiên được lưu ở hệ thống khác (ví dụ một kho session riêng). Khi đó phải có cơ chế bảo đảm như **kiểm tra `credentialVersion` khi xác thực phiên**, hoặc cập nhật trạng thái thu hồi bền vững và phân phối sự kiện có khả năng thử lại; không chỉ “gửi lệnh đăng xuất” rồi tin rằng mọi phiên đã hết quyền. Phần triển khai cần quyết định liệu token mới có vô hiệu token cũ ngay khi phát hành hay chỉ vô hiệu chúng sau khi dùng thành công, và kiểm thử chính sách đó với email đến trễ.

## 7. Cập nhật hash, salt, chi phí và các thuật toán cũ

Mỗi lần đặt lại thành công là dịp ghi mật khẩu bằng **chính sách hash hiện tại**, ngay cả khi tài khoản trước đó lưu hash bằng thuật toán cũ. Ví dụ một người dùng có hash bcrypt cũ đặt lại mật khẩu hôm nay: ứng dụng tính **Argon2id từ mật khẩu mới vừa nhập**, với salt mới, tham số mới rồi thay thế giá trị lưu. Không cần và không thể giải mã mật khẩu cũ từ bcrypt.

Các nguyên tắc kỹ thuật:

1. **Dùng hàm password hashing chuyên dụng.** Argon2id thường là lựa chọn ưu tiên cho thiết kế mới; scrypt, bcrypt hoặc PBKDF2-HMAC có thể phù hợp với ràng buộc cụ thể. Không dùng trực tiếp MD5, SHA-1 hoặc SHA-256 để lưu mật khẩu người dùng.
2. **Salt mới cho từng hash.** Để thư viện sinh salt bằng CSPRNG và lưu salt cùng hash trong định dạng có phiên bản và tham số, chẳng hạn PHC string cho Argon2id.
3. **Tham số được benchmark.** Mức dùng bộ nhớ, số lượt tính và độ song song phải đáp ứng ngân sách độ trễ/tài nguyên thực tế. Ví dụ Argon2id `m=65536 KiB, t=3, p=1` chỉ là mẫu cấu hình cần đo và hiệu chỉnh, không phải quy tắc áp dụng đồng loạt.
4. **Kiểm soát kích thước và Unicode.** Duy trì quy tắc mã hóa/chuẩn hóa nhất quán; không âm thầm cắt mật khẩu theo giới hạn 72 byte của nhiều triển khai bcrypt. Cần có chính sách rõ cho các trường hợp đầu vào dài bất thường.
5. **Không lưu hoặc log bí mật.** Mật khẩu mới chỉ đi qua các thành phần cần thiết. Không lưu bản plaintext, không đính kèm mật khẩu vào email, sự kiện, log, exception và bản ghi analytics. Nếu dùng pepper, quản lý riêng trong kho bí mật.
6. **Không mở quyền bằng một liên kết không được xác minh.** Hash mới được tạo trước giao dịch cũng chỉ được lưu khi token còn hợp lệ tại thời điểm commit. Token không phải quyền đăng nhập hoàn chỉnh.

Phân biệt hai chuỗi dữ liệu là then chốt: **token ngẫu nhiên** có thể lưu `SHA-256(token)` để đối chiếu, còn **mật khẩu do con người chọn** phải qua password hashing có chi phí cao. Việc cả hai đều tạo digest không khiến chúng có cùng yêu cầu chống dò đoán.

## 8. Các trường hợp biên cần chủ động xử lý

### 8.1. Yêu cầu lặp, email chậm và token cũ

Tùy chính sách, phát hành token mới có thể vô hiệu ngay token cũ hoặc giữ nhiều token hiệu lực ngắn cho đến khi một token được tiêu thụ. **Chọn một quy tắc và thể hiện rõ trong mã, thông báo và kiểm thử.** Nếu dùng quy tắc “chỉ token mới nhất hợp lệ”, email đến trễ sẽ chứa liên kết không dùng được; giao diện cần cho phép yêu cầu lại mà không tiết lộ tài khoản. Không đưa token đã cấp trở lại trong HTTP response chỉ để giảm số email phải gửi.

### 8.2. Link được mở bởi trình quét email

Hệ thống bảo mật email có thể kiểm tra liên kết bằng GET trước khi người nhận mở. Do đó GET chỉ xem/chuẩn bị form; chỉ một POST hợp lệ, có mật khẩu mới và kiểm tra token lại trong giao dịch, mới được phép tiêu thụ token. Nếu kênh reset dùng mã số ngắn thay vì link dài, phải thiết kế giới hạn số lần thử theo tài khoản/yêu cầu, thời hạn ngắn và ràng buộc chặt chẽ vì mã số ngắn dễ đoán hơn token ngẫu nhiên dài.

### 8.3. Tài khoản bị khóa, bị vô hiệu hoặc chưa xác minh email

Không được dùng đặt lại mật khẩu để vô tình bỏ qua lệnh vô hiệu hóa tài khoản, kiểm soát rủi ro hoặc quy trình xác minh email. Một mật khẩu mới hợp lệ chưa chắc tài khoản đã đủ điều kiện đăng nhập. Quy tắc xử lý cần được viết trong chính sách tài khoản và thể hiện cùng luồng xác thực sau khi đặt lại.

### 8.4. Mất kênh khôi phục hoặc nghi bị chiếm email

Nếu người dùng không còn quyền kiểm soát kênh email/SMS, đây là trường hợp **khôi phục tài khoản**, không thể giải quyết bằng cách “bỏ qua” token. Cần cơ chế xác minh thích hợp với mức rủi ro, đặc biệt cho tài khoản đặc quyền. Nếu nghi kênh khôi phục bị chiếm, đội bảo mật có thể yêu cầu kiểm tra bổ sung, giữ/khôi phục MFA và xử lý phiên nghi ngờ. Không dùng các câu hỏi như ngày sinh hoặc tên trường học như một bằng chứng duy nhất để thay mật khẩu.

### 8.5. Hệ thống phân tán và sự cố gửi thông báo

Đồng bộ thời gian giữa các thành phần, kiểm tra hết hạn dựa trên thời gian tin cậy của máy chủ/database và thực thi thao tác dùng một lần ở kho dữ liệu có tính nguyên tử. Dịch vụ email có thể gửi trễ hoặc gửi trùng; email thông báo bảo mật cần xử lý idempotent để không làm lại hành động đổi mật khẩu. Nếu gửi email thất bại sau khi commit, không được đảo ngược mật khẩu mới một cách âm thầm; cần hàng đợi gửi lại và cơ chế quan sát.

## 9. Kiểm thử nghiệm thu và dấu hiệu thiết kế sai

| Tình huống thử | Kết quả cần quan sát |
|---|---|
| Yêu cầu cho email có tài khoản và không có tài khoản | Cùng phản hồi công khai; không dễ suy ra sự tồn tại tài khoản từ nội dung, mã trạng thái hoặc độ trễ |
| Gửi yêu cầu liên tục | Có giới hạn gửi và cơ chế chống spam; không làm mất hiệu lực mật khẩu hiện tại chỉ vì yêu cầu ẩn danh |
| Token hợp lệ, trong thời hạn | GET hiển thị form; chỉ POST với mật khẩu mới hợp lệ mới có thể đổi hash |
| Token sai, sửa một ký tự, hết hạn, sai mục đích | Không được đổi hash hoặc tạo phiên xác thực; thông báo lỗi an toàn |
| Dùng token thành công rồi gửi lại | Bị từ chối; token không được tái sử dụng |
| Hai POST cùng lúc dùng một token | Tối đa một giao dịch thành công; password hash và trạng thái token nhất quán |
| Dùng token cấp trước khi mật khẩu vừa được đổi | Bị từ chối nhờ phiên bản/thời hạn/điều kiện thu hồi token |
| Mật khẩu mới giống mật khẩu cũ (nếu chính sách cho phép) | Vẫn tạo salt và hash mới; không tái sử dụng hash cũ |
| Mật khẩu ngắn/yếu/đã lộ, quá dài hoặc Unicode đặc biệt | Chính sách được thực thi nhất quán, không lỗi cắt chuỗi bất ngờ, không ghi log giá trị bí mật |
| Reset tài khoản chứa bcrypt hoặc hash cũ hợp lệ | Sau reset lưu hash theo thuật toán và tham số hiện tại; đăng nhập bằng mật khẩu mới thành công |
| Thay mật khẩu thành công khi còn nhiều phiên cũ | Phiên bị thu hồi hoặc hạn chế theo chính sách đã khai báo; MFA vẫn có hiệu lực |
| Kiểm tra email, log proxy, telemetry, response và trang reset | Không chứa mật khẩu, hash, pepper hoặc token ở những nơi không được phép; link không rò qua Referer |
| Dịch vụ email thông báo chập chờn | Thay đổi đã commit vẫn đúng; thông báo có thể được gửi lại, không thực thi reset thêm lần nữa |

### Ví dụ phân tích một thiết kế chưa đạt

Giả sử API nhận email rồi gửi **mật khẩu hiện tại** cho người dùng. Đây là lỗi thiết kế nghiêm trọng vì một hệ thống password hashing đúng không thể khôi phục mật khẩu gốc. Nếu hệ thống có thể đọc lại plaintext để gửi, có thể ứng dụng đang lưu plaintext, mã hóa có thể giải mã hoặc lưu bí mật ở nơi khác. Cần chuyển sang quy trình **cấp token tạm thời, xác minh rồi đặt mật khẩu mới**.

Một thiết kế khác tạo token theo dạng `userId + timestamp`, không giới hạn số lần thử và cho phép GET tự đổi mật khẩu sang một giá trị mới. Kẻ tấn công có thể đoán token hoặc lợi dụng bot mở link. Cách sửa là dùng CSPRNG, token opaque đủ entropy, kiểm tra hạn và mục đích, GET không thay đổi trạng thái xác thực, POST dùng một lần với giao dịch nguyên tử.

## 10. Checklist triển khai

- [ ] Đã phân biệt rõ đổi mật khẩu, đặt lại mật khẩu và khôi phục tài khoản; không bỏ qua MFA hoặc chính sách trạng thái tài khoản.
- [ ] Yêu cầu đặt lại có phản hồi trung tính, giới hạn tần suất và gửi tới kênh đã xác minh.
- [ ] Token do CSPRNG sinh, đủ entropy, chỉ dành cho đặt lại mật khẩu, có thời hạn ngắn và chỉ dùng một lần.
- [ ] Token được lưu dưới dạng digest hoặc bảo vệ tương đương; link xây từ hostname HTTPS tin cậy, không để rò qua log/Referer/analytics.
- [ ] GET chỉ hiển thị form; POST kiểm tra lại token ngay tại thời điểm commit và xử lý cạnh tranh nguyên tử.
- [ ] Mật khẩu mới được kiểm tra chính sách, tạo hash chuyên dụng với salt mới và tham số hiện hành; không lưu hoặc gửi plaintext.
- [ ] Token cũ, phiên cũ, refresh token và thời điểm thay đổi credential được cập nhật theo chính sách có thể thực thi.
- [ ] Có thông báo thay đổi mật khẩu, log audit không chứa bí mật, cơ chế gửi lại khi email lỗi và đường xử lý sự cố.
- [ ] Có kiểm thử token hết hạn, token dùng lại, hai yêu cầu đồng thời, đăng nhập sau reset, MFA và rò rỉ dữ liệu nhạy cảm.

**Kết quả mong đợi:** Sau một lần đặt lại hợp lệ, tài khoản có **hash mật khẩu mới** theo cấu hình bảo vệ trước dò đoán ngoại tuyến, token khôi phục không còn tác dụng, và trạng thái xác thực được xử lý nhất quán. Người dùng có thể đăng nhập bằng mật khẩu mới qua luồng xác thực bình thường; mọi yêu cầu đặt lại không hợp lệ đều không được làm thay đổi thông tin xác thực.
