# Tấn công nhồi credential (Credential Stuffing)

## 1. Vấn đề cần nhận diện

**Credential stuffing** là hành vi sử dụng hàng loạt **cặp định danh và mật khẩu đã bị lộ** (thường từ một dịch vụ khác) để thử đăng nhập vào hệ thống mục tiêu. Kẻ tấn công khai thác việc người dùng **tái sử dụng mật khẩu** giữa nhiều dịch vụ. Khác với cách đoán một mật khẩu chưa biết, mỗi lần thử trong credential stuffing có thể đã chứa một mật khẩu thật của nạn nhân; câu hỏi của kẻ tấn công là liệu mật khẩu đó còn dùng được ở hệ thống mục tiêu hay không.

Trong module **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**, chủ đề này đặt password hashing vào đúng ranh giới bảo vệ: Argon2id, bcrypt, scrypt và PBKDF2 giúp giảm khả năng khôi phục mật khẩu từ **cơ sở dữ liệu hash bị đánh cắp**; chúng **không tự chặn** một yêu cầu đăng nhập trực tuyến khi kẻ tấn công đã biết chính xác mật khẩu mà người dùng đang sử dụng. Vì vậy, an toàn mật khẩu phải được thiết kế đồng thời ở tầng **lưu trữ hash**, **xác minh đăng nhập** và **chống chiếm đoạt tài khoản**.

Sau bài học, người đọc có thể:

- Phân biệt credential stuffing với brute force, password spraying và bẻ khóa hash ngoại tuyến.
- Xác định tài sản, tác nhân, điểm vào và ranh giới tin cậy của cuộc tấn công.
- Thiết kế phòng vệ theo nhiều lớp cho luồng đăng nhập mà không gây khóa tài khoản hàng loạt ngoài ý muốn.
- Đề xuất tín hiệu phát hiện, quy trình ứng phó và tiêu chí kiểm chứng hiệu quả.

## 2. Một tình huống điển hình

Giả sử một người dùng có tài khoản tại **Dịch vụ A** và **Dịch vụ B**, cùng sử dụng một mật khẩu. Sau khi dữ liệu đăng nhập từ A bị lộ và mật khẩu bị tiết lộ hoặc khôi phục, kẻ tấn công dùng cặp email/mật khẩu đó để thử tại B. Nếu mật khẩu vẫn trùng và B chỉ yêu cầu mật khẩu, kẻ tấn công có thể đăng nhập hợp lệ dù B chưa từng bị rò rỉ cơ sở dữ liệu.

```mermaid
flowchart LR
    L["Cặp email / mật khẩu bị lộ từ Dịch vụ A"]
    R["Yêu cầu đăng nhập tự động vào Dịch vụ B"]
    V["B xác minh mật khẩu với hash đã lưu"]
    M{"Mật khẩu còn trùng?"}
    F["Thất bại: ghi nhận và giới hạn rủi ro"]
    S["Đúng mật khẩu: tiếp tục kiểm tra MFA / rủi ro"]
    T["Chỉ cấp phiên sau khi hoàn tất mọi bước xác thực"]

    L --> R --> V --> M
    M -- "Không" --> F
    M -- "Có" --> S --> T
```

Điểm mấu chốt: thao tác `verify(password, storedHash)` có thể hoàn toàn chính xác và thuật toán hash vẫn mạnh. Vấn đề là **bí mật đầu vào đã không còn bí mật đối với kẻ tấn công**. Việc nâng tham số Argon2id, đổi salt hoặc mã hóa cơ sở dữ liệu không khiến một mật khẩu đã lộ trở nên không hợp lệ.

### Phân biệt các mối đe dọa dễ nhầm

| Hình thức | Kẻ tấn công có gì? | Cách thử chủ yếu | Lớp phòng vệ then chốt |
|---|---|---|---|
| **Credential stuffing** | Nhiều cặp tên đăng nhập/mật khẩu từ nguồn khác | Thử cặp đã biết qua giao diện đăng nhập **trực tuyến** | Chặn mật khẩu đã lộ, MFA/passkey, giới hạn và phát hiện hành vi bất thường |
| **Brute force trực tuyến** | Có thể biết định danh nhưng không biết mật khẩu | Thử nhiều mật khẩu cho một hoặc nhiều tài khoản | Rate limiting, kiểm soát rủi ro, MFA, chính sách mật khẩu phù hợp |
| **Password spraying** | Danh sách nhiều tài khoản, một vài mật khẩu phổ biến | Thử cùng mật khẩu trên nhiều tài khoản, thường phân tán thời gian | Phát hiện mẫu xuyên tài khoản, chặn mật khẩu phổ biến, MFA |
| **Bẻ khóa hash ngoại tuyến** | Bản sao hash/salt từ dữ liệu bị đánh cắp | Kiểm tra các phỏng đoán trên máy của kẻ tấn công, không cần gửi login | Argon2id/scrypt/bcrypt/PBKDF2 với cấu hình đủ mạnh, salt độc lập và bảo vệ dữ liệu |

Các hình thức có thể liên hệ với nhau: một vụ bẻ khóa hash tại A có thể tạo ra danh sách mật khẩu để nhồi vào B. Tuy nhiên, **bề mặt phòng vệ và dấu vết quan sát** ở từng giai đoạn là khác nhau.

## 3. Mô hình đe dọa cho hệ thống xác thực

### Tài sản và mục tiêu bảo vệ

| Tài sản | Hậu quả khi bị xâm phạm |
|---|---|
| Tài khoản và danh tính người dùng | Đăng nhập trái phép, giả danh, thay đổi thông tin hoặc thực hiện thao tác dưới danh tính nạn nhân |
| Phiên đăng nhập, refresh token và thiết bị tin cậy | Duy trì quyền truy cập sau lần đăng nhập ban đầu |
| Dữ liệu và chức năng riêng tư | Lộ thông tin, gian lận, thay đổi quyền hoặc giao dịch trái phép |
| Cơ chế đăng nhập và hạ tầng xác minh hash | Quá tải tài nguyên, giảm khả dụng cho người dùng hợp pháp |
| Nhật ký, tín hiệu chống lạm dụng | Mất khả năng phát hiện, điều tra hoặc khôi phục sau sự cố |

**Tác nhân đe dọa:** kẻ có danh sách credential từ nguồn rò rỉ; có thể dùng tự động hóa, nhiều mạng hoặc nhiều thiết bị để phân tán lưu lượng. Không cần giả định kẻ đó đã xâm nhập vào cơ sở dữ liệu của hệ thống mục tiêu.

**Điểm vào:** trang hoặc API đăng nhập bằng mật khẩu, endpoint đăng nhập trên ứng dụng di động, luồng xác thực cũ, hoặc một giao diện khác cùng chấp nhận mật khẩu. **Ranh giới tin cậy** nằm giữa yêu cầu do khách bên ngoài điều khiển, bộ kiểm soát chống lạm dụng, dịch vụ xác thực, kho hash và hệ thống quản lý phiên. Mọi đường đi có thể cấp phiên đều phải áp dụng chính sách tương đương.

**Điều kiện làm tăng khả năng thành công:** người dùng tái sử dụng mật khẩu; không yêu cầu yếu tố bổ sung; có endpoint ít được kiểm soát; giới hạn chỉ theo IP; thông báo phản hồi làm lộ tài khoản tồn tại hoặc không; dấu hiệu tấn công không được theo dõi.

### Chuỗi sự kiện

1. Credential được lộ từ nguồn khác; có thể đã ở dạng văn bản rõ hoặc được khôi phục từ hash yếu.
2. Kẻ tấn công gửi các lần đăng nhập cho nhiều định danh. Một phần thử nghiệm có thể đi qua các địa chỉ IP khác nhau.
3. Hệ thống xác minh mật khẩu; các trường hợp mật khẩu được tái sử dụng sẽ vượt qua bước password verification.
4. Nếu không có bước xác thực bổ sung hoặc kiểm tra rủi ro, hệ thống có thể cấp session/token cho kẻ tấn công.
5. Kẻ tấn công có thể đọc dữ liệu, đổi email/khóa khôi phục, tạo phiên tồn tại lâu hoặc thực hiện giao dịch; việc này phụ thuộc quyền của tài khoản bị chiếm.

Mô hình này nhấn mạnh **account takeover (ATO)** là mục tiêu, còn khối lượng đăng nhập bất thường chỉ là một biểu hiện. Một cuộc tấn công phân tán, tốc độ thấp vẫn có thể gây hại lớn.

## 4. Những kịch bản cần đưa vào thiết kế

| Kịch bản | Dấu hiệu đáng chú ý | Rủi ro nếu phòng vệ chỉ có một lớp |
|---|---|---|
| Một nguồn gửi thử nhiều tài khoản | Nhiều định danh thất bại từ cùng IP/thiết bị/kênh | Giới hạn theo tài khoản đơn lẻ bỏ lọt hành vi trên diện rộng |
| Một tài khoản bị thử từ nhiều nguồn | Nhiều lần thất bại hoặc thử bất thường quanh cùng định danh | Giới hạn theo IP bị né tránh bởi lưu lượng phân tán |
| Nhiều nguồn thử chậm trong thời gian dài | Tỷ lệ thất bại, mẫu định danh và nguồn rủi ro bất thường theo cửa sổ dài | Chỉ dùng ngưỡng đếm trong vài giây không phát hiện |
| Đúng mật khẩu nhưng đăng nhập từ ngữ cảnh lạ | Thiết bị, phiên trước đó, vị trí mạng hoặc hành vi sau login thay đổi | Hash xác minh thành công bị hiểu sai là đủ tin cậy |
| Giao diện phụ hoặc API cũ có chính sách khác | Cùng tài khoản nhưng tỷ lệ thử và quy tắc MFA khác nhau giữa các endpoint | Kẻ tấn công lựa chọn đường đăng nhập yếu nhất |
| Gửi nhiều mật khẩu sai để tiêu hao CPU/RAM | Tăng đồng thời verify Argon2id/scrypt/bcrypt | Chính chi phí hash mạnh có thể bị khai thác thành rủi ro từ chối dịch vụ |

**Lưu ý về tín hiệu:** IP có thể là NAT của công ty, mạng di động hoặc VPN được dùng hợp pháp; device fingerprint có thể thay đổi hoặc bị giả mạo. Không nên coi một IP hoặc dấu vân tay thiết bị là danh tính chắc chắn, cũng không tự động coi một quốc gia/mạng lạ là gian lận.

## 5. Phòng vệ nhiều lớp: ngăn, phát hiện, giảm thiểu thiệt hại

### 5.1. Giảm giá trị của mật khẩu bị lộ

**Passkey/WebAuthn** dùng xác thực bằng khóa gắn với nguồn gốc website (origin), qua đó loại bỏ hoặc giảm đáng kể việc phụ thuộc vào mật khẩu tái sử dụng. Với hệ thống vẫn cần mật khẩu, hãy hỗ trợ **MFA** đủ mạnh, ưu tiên yếu tố chống phishing cho tài khoản quan trọng. MFA chỉ hiệu quả khi được yêu cầu và kiểm chứng trước lúc cấp phiên có đầy đủ quyền; các đường fallback, khôi phục tài khoản và thiết bị tin cậy cũng phải được bảo vệ.

Khi người dùng **đăng ký hoặc đổi mật khẩu**, đối chiếu mật khẩu mới với tập mật khẩu đã biết bị lộ hoặc quá phổ biến bằng dịch vụ/phương pháp phù hợp, có chú ý quyền riêng tư. Không gửi hay lưu mật khẩu thô vào log, hệ thống phân tích, URL hoặc các dịch vụ không đáng tin. Thúc đẩy mật khẩu riêng cho từng dịch vụ, trình quản lý mật khẩu và thông báo hữu ích khi có nguy cơ lộ lọt.

### 5.2. Kiểm soát thử đăng nhập trước khi gọi hàm verify tốn tài nguyên

Áp dụng **rate limiting và chống lạm dụng ở nhiều chiều**, chẳng hạn:

- **Theo tài khoản/định danh chuẩn hóa:** phát hiện một người dùng bị thử từ nhiều mạng.
- **Theo IP/dải mạng/nguồn lưu lượng:** phát hiện nguồn thử hàng loạt tài khoản; có ngoại lệ hoặc ngưỡng hợp lý cho mạng dùng chung.
- **Theo thiết bị, phiên và tập hành vi:** bổ sung tín hiệu, không xem chúng là bằng chứng duy nhất.
- **Theo tổng ngân sách tài nguyên của dịch vụ:** giới hạn số phép xác minh hash đồng thời và hàng đợi để tránh cạn RAM/CPU.
- **Theo nhiều khoảng thời gian:** cửa sổ ngắn để phản ứng nhanh và cửa sổ dài để phát hiện chiến dịch thử chậm.

Các đếm số phải được chia sẻ phù hợp giữa các instance của dịch vụ và endpoint có thể cấp phiên. Khóa theo định danh cần chuẩn hóa nhất quán để tránh tạo nhiều bộ đếm cho cùng một tài khoản; đồng thời hạn chế lưu định danh thô không cần thiết trong kho chống lạm dụng.

Khi rủi ro tăng, có thể dùng **chậm dần có giới hạn**, **challenge phù hợp**, **step-up MFA**, **giới hạn tạm thời**, hoặc kiểm tra bổ sung. Ngưỡng nên được điều chỉnh từ số liệu lưu lượng thật và khả năng chịu tải của tầng hash; không có một con số chung phù hợp mọi ứng dụng.

**Tránh khóa cứng tài khoản chỉ do vài lần thử sai**, vì kẻ tấn công có thể cố tình khóa hàng loạt tài khoản của người dùng khác. Nếu tạm hạn chế, phải có thời hạn, lối khôi phục an toàn và cách hỗ trợ người dùng hợp pháp. CAPTCHA một mình không phải lớp phòng vệ đủ tin cậy và có thể ảnh hưởng khả năng tiếp cận.

### 5.3. Thiết kế phản hồi và bước xác thực

- Trả thông báo thất bại **không phân biệt tài khoản không tồn tại với sai mật khẩu** ở bề mặt công khai; kiểm tra thêm thời gian phản hồi và khác biệt giữa endpoint để giảm lộ danh sách tài khoản.
- Tra cứu tài khoản và xác minh hash bằng thư viện có uy tín. Với tài khoản không tồn tại, cân nhắc xác minh trên **dummy hash** cùng họ thuật toán/chi phí để giảm khác biệt thời gian; vẫn phải giới hạn khối lượng truy cập vì phép verify có giá thành.
- Chỉ cấp session hoặc token đầy đủ **sau khi** chính sách MFA, risk step-up và trạng thái tài khoản đều đạt. Luân chuyển session identifier khi đăng nhập và bảo vệ cookie/token theo đặc tính ứng dụng.
- Bảo vệ luồng đổi mật khẩu, đổi email, đăng ký thiết bị tin cậy và khôi phục tài khoản: chúng có thể bị lạm dụng để giữ quyền truy cập sau khi vượt qua bước đăng nhập.

### 5.4. Password hashing vẫn là yêu cầu bắt buộc

Chống credential stuffing **không thay thế** lưu mật khẩu an toàn. Nếu kho dữ liệu của chính hệ thống bị đánh cắp, một thuật toán password hashing có salt độc lập cho từng mật khẩu và chi phí được hiệu chỉnh sẽ tăng chi phí dò đoán **ngoại tuyến** của kẻ tấn công.

| Thuật toán | Vai trò trong hệ thống | Lưu ý khi vận hành |
|---|---|---|
| **Argon2id** | Lựa chọn ưu tiên khi hệ thống và thư viện hỗ trợ | Hiệu chỉnh memory cost, time cost và mức song song theo hạ tầng; kiểm tra tài nguyên khi login cao điểm |
| **scrypt** | KDF memory-hard phù hợp khi Argon2id chưa khả dụng | Chọn tham số đủ mạnh, theo dõi RAM/CPU và chi phí của mỗi lần xác minh |
| **bcrypt** | Thuật toán dùng rộng rãi trong hệ thống hiện có | Chọn work factor đủ mạnh; chú ý giới hạn độ dài đầu vào và quy ước xử lý của thư viện |
| **PBKDF2** | Thường dùng khi cần đáp ứng yêu cầu tương thích/tuân thủ cụ thể | Cần số vòng lặp phù hợp và đánh giá hiệu quả so với các KDF memory-hard |

Salt phải ngẫu nhiên, riêng cho từng mật khẩu; thư viện hiện đại thường sinh và lưu salt cùng tham số trong chuỗi hash. Có thể cân nhắc **pepper** lưu ngoài cơ sở dữ liệu nếu mô hình đe dọa cần, nhưng việc quản lý, phân quyền và xoay pepper làm tăng độ phức tạp. **Không** dùng SHA-256/MD5 thuần, mã hóa có thể giải mã, hoặc một salt dùng chung để thay thế password hashing chuyên dụng.

**Nâng cấp hash:** sau lần đăng nhập thành công và hoàn tất các yêu cầu xác thực, nếu hash cũ có thuật toán/tham số yếu, tạo hash mới từ mật khẩu vừa được xác minh và cập nhật an toàn. Với tài khoản không đăng nhập lâu, cần phương án đổi mật khẩu khi trở lại. Việc chuyển hash **không chặn credential stuffing** từ cặp mật khẩu thật đã lộ; nếu nghi ngờ mật khẩu bị lộ, cần yêu cầu đặt mật khẩu mới hoặc chuyển sang phương thức chống phishing.

## 6. Luồng đăng nhập tham khảo

Đoạn mã giả mô tả vị trí các lớp kiểm soát, không ràng buộc vào ngôn ngữ hay một nhà cung cấp chống bot cụ thể:

```text
signIn(identifier, password, requestContext):
    accountKey = normalizeIdentifier(identifier)

    # Kiểm soát sớm để bảo vệ tài nguyên verify mật khẩu.
    gate = antiAbuse.preCheck(accountKey, requestContext)
    if gate.requiresChallenge and not challengePassed(requestContext):
        return challengeResponse()
    if gate.denied:
        audit("login_denied_by_risk", accountKey, requestContext)
        return genericLoginFailure()

    account = users.findByNormalizedIdentifier(accountKey)
    hashToVerify = account?.passwordHash ?? configuredDummyHash
    passwordMatches = passwordHasher.verify(password, hashToVerify)

    antiAbuse.recordAttempt(accountKey, requestContext, passwordMatches)
    if account is null or not passwordMatches or not account.isEligible:
        audit("login_failed", accountKey, requestContext)
        return genericLoginFailure()

    risk = antiAbuse.evaluateAfterPassword(account, requestContext)
    if risk.denied:
        audit("login_risk_denied", accountKey, requestContext)
        return genericLoginFailure()
    if risk.requiresAdditionalFactor:
        if not verifyRequiredFactor(account, requestContext):
            return additionalFactorPendingOrFailed()

    if passwordHasher.needsUpgrade(account.passwordHash):
        users.replacePasswordHashSafely(
            account.id, account.passwordHash, passwordHasher.hash(password)
        )

    session = sessions.issueAfterCompletedAuthentication(account, requestContext)
    audit("login_succeeded", accountKey, requestContext)
    return session
```

Đây là **sơ đồ logic**, không phải mã production hoàn chỉnh: hệ thống thật phải xử lý an toàn các trường hợp exception, timeout, phân tán bộ đếm, thử lại đồng thời, bảo vệ challenge và MFA, chính sách trạng thái tài khoản, cookie/token và công cụ giám sát. Hàm ghi nhật ký chỉ nên nhận **định danh đã được bảo vệ theo chính sách dữ liệu** và metadata cần thiết; tuyệt đối không ghi `password`, mã MFA, session token hay chuỗi credential vào log.

Hai ràng buộc vận hành cần được kiểm tra riêng: (1) số lượng verify đồng thời phải phù hợp ngân sách RAM/CPU của tham số KDF; (2) việc chặn sớm, dummy hash và phản hồi chung không được tạo đường để kẻ tấn công xác định tài khoản tồn tại qua mã HTTP, kích thước phản hồi hoặc độ trễ dễ phân biệt.

## 7. Quan sát và phát hiện

Không có một chỉ số đơn lẻ chứng minh credential stuffing. Cần ghép các tín hiệu trước đăng nhập, kết quả xác thực và hoạt động sau đăng nhập:

| Tín hiệu | Gợi ý diễn giải | Điều phải kiểm tra để tránh báo động nhầm |
|---|---|---|
| Số lần thất bại hoặc tỷ lệ thất bại tăng theo nguồn và theo tập tài khoản | Có thể có hoạt động thử credential hàng loạt | Lỗi triển khai ứng dụng, gián đoạn hệ thống danh tính, người dùng quên mật khẩu |
| Nhiều tài khoản từ cùng nguồn hoặc một tài khoản từ nhiều nguồn | Mẫu phân tán hoặc quét diện rộng | NAT công ty, proxy hợp pháp, thay đổi mạng di động |
| Tỷ lệ thành công thấp trên tập lớn nhưng số ATO đáng kể | Có thể là credential stuffing: rất ít lần thành công cũng gây hại | Chiến dịch đăng nhập hợp pháp theo lịch, hành vi bot được cho phép |
| Thành công sau chuỗi thất bại đáng ngờ; ngữ cảnh đăng nhập khác thường | Tăng ưu tiên đánh giá rủi ro của phiên | Du lịch, thiết bị mới, thay đổi nhà mạng |
| Ngay sau login có thay đổi email, MFA, mật khẩu hoặc truy xuất dữ liệu khác thường | Có thể là hoạt động sau khi chiếm tài khoản | Hoạt động khôi phục/đổi thiết bị đã được người dùng xác nhận |
| CPU/RAM KDF và độ trễ login tăng đột biến | Rủi ro quá tải do verify mật khẩu | Tăng tải hợp lệ hoặc thay đổi cấu hình chi phí hash |

Nên quan sát theo **nhiều khung thời gian** và cả **số tuyệt đối, tỷ lệ và tác động tới người dùng**. Các chỉ số vận hành hữu ích gồm: xác suất phát hiện ATO được xác minh, thời gian phát hiện/khống chế, tỷ lệ challenge sai đối với người dùng hợp lệ, tỷ lệ đăng nhập thành công hợp lệ, phần trăm phiên phải step-up, số lần giới hạn tốc độ và chi phí tài nguyên của tầng hash. Đừng tối ưu một chỉ số như tỷ lệ chặn mà bỏ qua sự sụt giảm khả năng đăng nhập hợp lệ.

**Dữ liệu nhật ký tối thiểu:** thời điểm, endpoint, kết quả/tình trạng challenge và MFA, mã lý do rủi ro, mã định danh nội bộ được kiểm soát, tín hiệu nguồn ở mức cần thiết, request/correlation ID và phiên bản chính sách. Có thời hạn lưu giữ, giới hạn truy cập và quy trình xóa phù hợp; tránh đưa credential và token vào hệ thống quan sát.

## 8. Xử lý khi phát hiện chiến dịch nhồi credential

1. **Xác minh tín hiệu:** đối chiếu lỗi đăng nhập, nguồn, tài khoản bị ảnh hưởng và hành vi sau thành công; loại trừ lỗi triển khai/gián đoạn diện rộng.
2. **Giảm tải và thu hẹp bề mặt:** điều chỉnh chống lạm dụng ở các tầng và các endpoint tương ứng; ưu tiên biện pháp tạm thời, có thể đảo ngược và đo tác động tới người dùng thật.
3. **Bảo vệ tài khoản có dấu hiệu bị chiếm:** yêu cầu MFA bổ sung hoặc đặt lại mật khẩu qua quy trình an toàn; thu hồi phiên/refresh token nghi vấn, kiểm tra thiết bị tin cậy và thay đổi dữ liệu quan trọng.
4. **Liên hệ người dùng bằng kênh đáng tin:** thông báo hành động cụ thể, không chứa mật khẩu/link nhạy cảm; hỗ trợ khôi phục mà không tạo thêm đường cho chiếm đoạt tài khoản.
5. **Điều tra và cải tiến:** đánh giá nguồn lộ credential, các lần đăng nhập thành công đáng ngờ, endpoint bỏ sót, độ trễ phát hiện và tỷ lệ chặn nhầm; cập nhật ngưỡng và giám sát theo bằng chứng.

Nếu người dùng đã lộ mật khẩu tại **dịch vụ khác**, việc đổi salt hoặc nâng chi phí hash trong hệ thống của mình **không thu hồi** mật khẩu đó. Hành động trực tiếp là **thay mật khẩu bằng mật khẩu mới, duy nhất**, chuyển sang passkey/MFA, kiểm tra phiên đã cấp và vá những lỗ hổng trong luồng xác thực.

## 9. Ví dụ đánh giá kiến trúc

Một ứng dụng có luồng `POST /login`, dùng Argon2id với salt riêng nhưng chỉ giới hạn **10 lần/phút trên mỗi IP**. Ứng dụng không có MFA và vẫn cho ứng dụng di động cũ gọi một endpoint đăng nhập riêng.

**Nhận xét:** kho hash đã có một lớp bảo vệ tốt trước dò đoán ngoại tuyến, nhưng hệ thống vẫn dễ bị credential stuffing phân tán qua nhiều IP. Một tài khoản được thử từ các nguồn khác nhau có thể không chạm ngưỡng giới hạn nào. Endpoint cũ có thể trở thành đường né tránh chính sách đăng nhập mới.

**Thiết kế cải thiện:** thống nhất cơ chế chính sách giữa các endpoint; thêm giới hạn theo tài khoản và lưu lượng tổng, cùng tín hiệu phân tán theo thời gian; kiểm soát ngân sách verify Argon2id; hỗ trợ passkey/MFA và bắt buộc step-up trong ngữ cảnh rủi ro; theo dõi thành công đáng ngờ cùng hoạt động sau login. Kiểm tra bằng các tình huống mô phỏng có kiểm soát, gồm người dùng hợp lệ đằng sau NAT, tài khoản bị nhiều nguồn thử, chiến dịch tốc độ thấp và lưu lượng tăng đột biến.

Ở đây **10 lần/phút** chỉ là giả định của ví dụ, **không phải khuyến nghị ngưỡng chuẩn**. Phân tích cần dựa vào traffic thực, yêu cầu sản phẩm, mức chịu tải và nguy cơ ATO của từng dịch vụ.

## 10. Tiêu chí hoàn thành cho hệ thống

Một thiết kế có thể coi là đã bao phủ threat model này khi có bằng chứng kiểm chứng cho các điểm sau:

- Mọi đường cấp phiên bằng mật khẩu đều đi qua kiểm soát chống lạm dụng và chính sách yếu tố bổ sung tương đương.
- Có bảo vệ theo nhiều chiều (định danh, nguồn, thời gian và ngân sách KDF); trường hợp lưu lượng phân tán và thử chậm vẫn có khả năng được phát hiện.
- Không lộ sự tồn tại tài khoản một cách dễ đoán qua thông báo lỗi hoặc khác biệt phản hồi; log không chứa mật khẩu, token hoặc OTP.
- Khóa/challenge/step-up được đo cả hiệu quả chống ATO lẫn tác động tới người dùng hợp lệ; có đường khôi phục an toàn.
- Kho mật khẩu dùng KDF chuyên dụng, salt riêng và tham số đã được đánh giá trên hạ tầng; có quy trình nâng cấp hash.
- Có cảnh báo về đăng nhập bất thường, xác thực bổ sung thất bại và hoạt động nhạy cảm sau login, kèm quy trình thu hồi phiên và hỗ trợ tài khoản bị ảnh hưởng.

**Kết luận:** password hashing mạnh xử lý một phần rất quan trọng của mô hình đe dọa — chống dò đoán từ dữ liệu hash bị lộ. Credential stuffing đi qua **giao diện đăng nhập trực tuyến bằng mật khẩu đã biết**, nên phòng vệ cần liên kết chất lượng mật khẩu, chống tự động hóa, MFA/passkey, quan sát hành vi và quản lý phiên. Chỉ khi xem toàn bộ chuỗi này như một hệ thống mới giảm được nguy cơ chiếm đoạt tài khoản thực tế.
