# Password verification: xác minh mật khẩu đúng và an toàn

**Password verification (xác minh mật khẩu)** là quá trình kiểm tra xem mật khẩu vừa được người dùng cung cấp có tương ứng với **password hash đã lưu của tài khoản** hay không. Một hệ thống đúng **không giải mã hash để lấy lại mật khẩu gốc** và cũng không cần lưu plaintext password. Thay vào đó, nó dùng thuật toán password hashing chuyên dụng để kiểm tra mật khẩu ứng viên với **salt, work factor và phiên bản thuật toán của bản ghi đã lưu**, rồi trả về kết quả đúng/sai.

Ở góc độ bảo mật, xác minh mật khẩu chỉ là **một bước** của xác thực tài khoản: kết quả hash khớp chưa có nghĩa có thể cấp ngay phiên đăng nhập. Hệ thống còn phải xem xét giới hạn thử đoán, trạng thái tài khoản, MFA, phát hiện rủi ro, chính sách phiên và những thay đổi thông tin xác thực xảy ra đồng thời.

Bài học thuộc chương **Xác minh mật khẩu** của module **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**. Mục tiêu là thiết kế luồng xác minh chống dò đoán ngoại tuyến và trực tuyến, phân biệt password hashing với mã hóa thông thường, hiểu cách salt/work factor tham gia vào phép verify, dùng đúng Argon2id, bcrypt, scrypt, PBKDF2 và nâng cấp hash mà không làm gián đoạn tài khoản.

## 1. Mô hình xác minh cơ bản

Giả sử người dùng đăng ký bằng mật khẩu `P`. Ứng dụng sinh salt ngẫu nhiên `S`, chọn chính sách KDF `C`, rồi lưu:

~~~text
storedHash = PasswordKDF.hash(password=P, salt=S, params=C)
~~~

Trong các thư viện hiện đại, giá trị được lưu thường **tự mô tả**, gồm tên thuật toán, phiên bản, tham số chi phí, salt và kết quả dẫn xuất. Ví dụ hình thức của Argon2id:

~~~text
$argon2id$v=19$m=65536,t=3,p=1$<salt_base64>$<digest_base64>
~~~

Đây là mẫu cấu trúc, **không phải một hash có thể sử dụng**. Khi đăng nhập, người dùng cung cấp `P_candidate`, ứng dụng gọi:

~~~text
valid = PasswordKDF.verify(storedHash, P_candidate)
~~~

Thư viện nhận biết hoặc được chỉ định thuật toán phù hợp, lấy salt và chi phí **đã lưu**, thực hiện phép dẫn xuất cần thiết rồi so khớp kết quả bằng cơ chế an toàn. Không có bước `decrypt(storedHash)` và **không tạo salt mới trong phép xác minh thông thường**.

### Đăng ký và xác minh khác nhau

| Công đoạn | Đầu vào | Salt và tham số dùng | Đầu ra |
|---|---|---|---|
| Tạo mật khẩu lần đầu | Mật khẩu mới | **Salt mới**, chính sách KDF hiện hành | Hash và metadata để lưu |
| Xác minh đăng nhập | Mật khẩu ứng viên và hash đã lưu | **Salt/chi phí/phiên bản trong bản ghi** | Đúng hoặc sai |
| Đổi/đặt lại mật khẩu | Mật khẩu mới sau khi xác nhận quyền phù hợp | **Salt mới**, chính sách hiện hành | Hash mới thay thế bản ghi cũ |
| Nâng cấp hash sau xác minh hợp lệ | Mật khẩu vừa nhập đúng | **Salt mới**, tham số/thuật toán mục tiêu | Hash mạnh hơn với cập nhật có điều kiện |

**Một mật khẩu đúng có thể tạo nhiều hash khác nhau** khi dùng các salt khác nhau. Vì vậy không thể gọi `hash(candidate)` với salt mới rồi so chuỗi vừa tạo với chuỗi đã lưu; kết quả thường không trùng dù người dùng nhập đúng.

## 2. Các thành phần có mặt trong phép verify

Một bản ghi credential cần cung cấp đủ dữ liệu để xác minh, nhưng không lưu thông tin khiến có thể phục hồi plaintext:

| Thành phần | Ví dụ | Vai trò khi verify | Có cần bí mật? |
|---|---|---|---|
| Định danh thuật toán | Argon2id, bcrypt, scrypt, PBKDF2-HMAC | Chọn bộ xác minh tương thích | Không |
| Phiên bản/định dạng | Argon2 v=19, bcrypt `$2b$` | Xác định cách diễn giải bản ghi | Không |
| Salt | Byte ngẫu nhiên của từng hash | Phải dùng đúng giá trị cũ để xác minh | Không |
| Work factor | Argon2id m/t/p, bcrypt cost, PBKDF2 iterations | Tái hiện chính phép tính ban đầu | Không |
| Giá trị dẫn xuất | Digest/tag trong chuỗi hash | So với kết quả từ mật khẩu ứng viên | Không phải plaintext; vẫn là dữ liệu nhạy cảm |
| Encoding/version chính sách | Quy tắc chuyển mật khẩu sang byte | Bảo đảm đăng ký và đăng nhập xử lý cùng byte | Không, nhưng phải xác định rõ |
| Pepper, nếu được áp dụng | Khóa bí mật do dịch vụ quản lý | Cần cho cách kết hợp pepper đã được thiết kế | **Có** |

Salt riêng chống việc tái sử dụng trực tiếp phép tính giữa các tài khoản; **work factor** tăng chi phí mỗi phỏng đoán ngoại tuyến; **pepper** tùy chọn tạo lớp phụ thuộc vào bí mật phía máy chủ. Các thành phần này không làm tăng entropy vốn có của mật khẩu mà người dùng đã chọn.

Một số chuỗi hash đã chứa thuật toán/salt/chi phí; những cấu trúc tự định nghĩa (đặc biệt PBKDF2) cần schema và mã hóa metadata đủ rõ. Đừng chỉ lưu 32 byte digest rồi kỳ vọng ứng dụng tự suy ra thuật toán, salt hay số vòng lặp sau nhiều năm.

## 3. Luồng xác minh từ HTTP đến phiên đăng nhập

Một luồng hợp lý nên phân biệt rõ **kiểm tra mật khẩu** và **hoàn tất đăng nhập**:

~~~mermaid
sequenceDiagram
    actor U as Người dùng
    participant API as API xác thực
    participant DB as Kho thông tin xác thực
    participant KDF as Thư viện password hash
    participant MFA as Kiểm tra bổ sung

    U->>API: POST thông tin đăng nhập qua TLS
    API->>API: Giới hạn tần suất và kiểm tra đầu vào
    API->>DB: Tra bản ghi theo định danh đã chuẩn hóa
    DB-->>API: Hash đã lưu và metadata hoặc không tìm thấy
    API->>API: Kiểm tra định dạng, thuật toán và giới hạn chi phí
    API->>KDF: verify(mật khẩu ứng viên, hash tương ứng)
    KDF-->>API: Đúng hoặc sai
    alt Sai hoặc tài khoản không hợp lệ
        API-->>U: Lỗi xác thực chung
    else Đúng
        API->>MFA: Kiểm tra MFA, trạng thái và rủi ro
        MFA-->>API: Kết quả xác thực bổ sung
        alt Hoàn tất xác thực
            API->>API: Có thể nâng cấp hash một cách có kiểm soát
            API->>API: Cấp phiên với quyền phù hợp
            API-->>U: Đăng nhập thành công
        else Chưa hoàn tất
            API-->>U: Tiếp tục bước xác thực cần thiết
        end
    end
~~~

Các bước chủ chốt:

1. **Nhận mật khẩu qua kết nối bảo mật:** dùng HTTPS/TLS, tránh đưa mật khẩu vào URL/query string, log request hoặc công cụ phân tích.
2. **Kiểm tra giới hạn đầu vào:** số byte request, kiểu dữ liệu, độ dài mật khẩu, định dạng định danh; không để xử lý đầu vào bất thường tiêu tốn vô hạn tài nguyên.
3. **Áp dụng chống lạm dụng:** rate limit và điều phối số tác vụ KDF trước khi cho phép quá nhiều request kích hoạt phép hash đắt đỏ.
4. **Tìm credential:** dùng định danh đã chuẩn hóa theo quy tắc của ứng dụng. Không đoán thuật toán chỉ từ độ dài digest nếu schema không quy định.
5. **Kiểm tra metadata hash:** chỉ cho phép thuật toán/phiên bản hợp lệ; giới hạn cost, kích thước salt/digest để tránh bản ghi hỏng gây quá tải.
6. **Gọi API verify chuyên dụng:** dùng chính salt, phiên bản, chi phí của bản ghi đã lưu; trả đúng/sai mà không tiết lộ cấu trúc bên trong.
7. **Hoàn tất điều kiện xác thực:** MFA, trạng thái account, tín hiệu rủi ro, sự kiện bảo mật và cấp phiên an toàn.
8. **Nâng cấp hash nếu cần:** sau khi xác minh hợp lệ và theo chính sách, tạo hash mới từ mật khẩu vừa nhập, với salt mới và cập nhật có điều kiện.

Không có bước nào cần gửi password hash về client hoặc lưu lại plaintext password. Nếu cần chức năng quên mật khẩu, thực hiện **đặt lại mật khẩu mới qua kênh khôi phục đã xác minh**, không gửi mật khẩu cũ.

## 4. Hash một chiều không phải mã hóa có thể giải mã

Đây là một hiểu nhầm gây lỗi thiết kế:

| Cơ chế | Có thể đảo để lấy plaintext bằng khóa giải mã? | Có phù hợp làm cơ chế lưu mật khẩu? |
|---|---|---|
| Mã hóa đối xứng, ví dụ AES-GCM | Có, nếu có khóa và dữ liệu phù hợp | Không nên dùng làm cơ chế chính; lộ khóa khiến mật khẩu có thể bị khôi phục |
| SHA-256 trực tiếp trên mật khẩu | Không có thao tác giải mã tương ứng | Không: tính quá nhanh, nguy cơ dò đoán offline |
| Argon2id/bcrypt/scrypt/PBKDF2-HMAC có salt và chi phí phù hợp | Không có thao tác giải mã | **Có**, nếu chọn thuật toán/tham số và dùng thư viện đúng |

Đối thủ không cần đảo ngược hàm để đoán được mật khẩu: họ có thể thử `123456`, một từ phổ biến hoặc biến thể theo thông tin cá nhân, rồi chạy cùng cơ chế verify. **Tính một chiều** không phải lời cam kết rằng mọi mật khẩu đều khó đoán. Với mật khẩu có entropy thấp, mỗi phép thử phải được làm tốn kém bằng password KDF và hệ thống còn cần hạn chế thử trực tuyến.

## 5. Chọn bộ xác minh: Argon2id, bcrypt, scrypt, PBKDF2

| Thuật toán | Thông tin cần có để verify | Điểm vận hành quan trọng |
|---|---|---|
| **Argon2id** | Phiên bản, salt, m (KiB), t, p, digest | Đánh giá RAM, CPU, song song và giới hạn tham số trước khi tính |
| **bcrypt** | Prefix/version, cost, 128-bit salt tích hợp và kết quả | Chi phí CPU tăng theo cost; kiểm tra giới hạn **72 byte** của nhiều triển khai |
| **scrypt** | Salt, tham số N/r/p, độ dài đầu ra và phiên bản schema | Theo dõi RAM/CPU; không cho bản ghi ép thông số bất thường |
| **PBKDF2-HMAC** | PRF/HMAC, salt, iterations, dkLen, schema/encoding | Chủ yếu dùng CPU, không có memory hardness lớn; so sánh digest đúng cách |

Đối với ứng dụng mới, Argon2id thường được ưu tiên khi thư viện và yêu cầu môi trường hỗ trợ. bcrypt, scrypt, PBKDF2-HMAC vẫn có thể được dùng trong những hoàn cảnh phù hợp. Không thay đổi hệ thống chỉ bằng cách đổi một chuỗi tên thuật toán: cách verify và định dạng dữ liệu phải thực sự tương thích.

### Salt và tham số trong hash tự mô tả

Định dạng bcrypt phổ biến như `$2b$12$...` chứa cost cùng salt được mã hóa. Chuỗi Argon2id kiểu PHC thường chứa m/t/p và salt. Khi verify, thư viện nhận chuỗi **đã lưu** để tự tái hiện phép tính. Đừng tách salt rồi tự ghép lại khi API chuẩn đã xử lý việc này.

Nếu ứng dụng dùng PBKDF2 với schema tự định nghĩa, phải lưu tối thiểu PRF, iterations, salt, độ dài kết quả và digest. Không được chọn số vòng lặp hiện hành để verify một bản ghi tạo từ số vòng lặp cũ: kết quả sẽ không trùng.

### Lưu ý về pepper

Nếu credential được tạo bằng một cơ chế dùng pepper, verify phải thực hiện **đúng cùng cách kết hợp pepper đã phiên bản hóa**. Ví dụ, với một thiết kế đã được kiểm chứng dùng HMAC tiền xử lý:

~~~text
input = HMAC(pepperKeyByVersion, encodePassword(rawPassword))
valid = Argon2id.verify(storedArgon2idHash, input)
~~~

Đây là biểu thức logic, không phải công thức mặc định bắt buộc. Pepper phải lưu ở kho bí mật tách biệt, không cùng database; thiếu pepper hoặc lỗi kho bí mật phải **fail closed**, không được bỏ pepper để “thử xác minh kiểu khác” hoặc chuyển sang một khóa mặc định.

## 6. Dùng API verify thay vì tự xử lý chuỗi hash

Sai lầm phổ biến:

~~~text
# SAI: tạo hash mới với salt mới rồi so sánh chuỗi.
newHash = passwordHasher.hash(candidate, currentCost)
isValid = (newHash == storedHash)

# ĐÚNG: thư viện lấy salt và cost từ storedHash.
isValid = passwordHasher.verify(storedHash, candidate)
~~~

Ví dụ thứ hai mô tả **hợp đồng hành vi**. Thứ tự tham số của hàm `verify` tùy thư viện: có thư viện nhận `verify(hash, password)`, có thư viện nhận `compare(password, hash)`. Không được dựa vào tên hàm chung để bỏ qua tài liệu phiên bản thư viện thực tế.

Thư viện đáng tin cậy xử lý định dạng, cost, salt và so khớp nhạy cảm. Tự parse hash bằng substring, tự tính digest và so bằng `==` có thể sinh lỗi tương thích hoặc rò rỉ thời gian. Với PBKDF2 dùng API dẫn xuất mức thấp, sau khi đã kiểm tra độ dài digest hợp lệ, cần dùng **phép so sánh byte an toàn về thời gian** do thư viện mật mã cung cấp; không dùng so sánh chuỗi thông thường.

### Unicode và cách chuyển mật khẩu thành byte

Password KDF xử lý **byte**. Hai chuỗi nhìn tương tự chưa chắc có cùng biểu diễn Unicode. Nếu registration dùng UTF-8 nguyên gốc mà login lại trim, đổi chữ hoa/thường hoặc normalize theo cách khác, cùng thao tác gõ có thể cho byte khác nhau, dẫn tới không xác minh được.

Quy tắc:

- Chọn và ghi rõ encoding nhất quán cho từng thế hệ hash; thường dùng UTF-8, không tự động sửa mật khẩu người dùng.
- Không âm thầm loại khoảng trắng đầu/cuối hoặc thay đổi ký tự được nhập.
- Nếu áp dụng chuẩn hóa Unicode, phải có chính sách nhất quán và kế hoạch tương thích với hash cũ; không đổi quy tắc ở một endpoint đơn lẻ.
- Với bcrypt truyền thống, một số triển khai chỉ xử lý **72 byte đầu tiên**. 72 byte **không đồng nghĩa 72 ký tự**; không âm thầm chấp nhận việc cắt ngầm.
- Đặt giới hạn kích thước đầu vào hợp lý để chống lạm dụng CPU/RAM, nhưng tránh giới hạn độ dài vô lý khiến người dùng khó chọn cụm mật khẩu dài.

Một chính sách encoding đổi sau nhiều năm là vấn đề tương thích bảo mật, không chỉ là chi tiết giao diện.

## 7. Timing attack và việc lộ tài khoản có tồn tại hay không

Đường đăng nhập có thể vô tình cung cấp manh mối dù mật khẩu chưa đúng. Ví dụ:

~~~text
Tài khoản không tồn tại:
  DB trả null -> từ chối ngay (rất nhanh)

Tài khoản tồn tại, mật khẩu sai:
  DB trả bcrypt/Argon2id hash -> chạy KDF -> từ chối (chậm hơn)
~~~

Nếu sự khác biệt đủ ổn định để đo qua nhiều lần, đối thủ có thể suy ra **email/username nào có tài khoản** (*account enumeration*). Rủi ro này tăng trong quá trình di trú khi bản ghi legacy SHA-256 xác minh rất nhanh, bản ghi Argon2id xác minh chậm.

Các kiểm soát nên phối hợp:

1. **Thông báo lỗi chung:** không trả “tài khoản không tồn tại” cho nhánh unknown và “mật khẩu sai” cho nhánh known trong cùng ngữ cảnh yêu cầu đăng nhập.
2. **Kiểm soát mã HTTP và metadata phản hồi:** không vô tình để lộ trạng thái qua mã lỗi, redirect, header hoặc thông tin debug.
3. **Đường xác minh giả có kiểm soát:** khi không có account, có thể chạy verify với một **hash giả hợp lệ** dùng chi phí gần chính sách hiện hành, để giảm khác biệt thời gian.
4. **Rate limit và giám sát:** hạn chế số lần đo lặp lại, tránh tạo cơ hội đo timing hàng loạt.
5. **Đo thực tế:** xem p50/p95/p99 cho các nhánh known/unknown, hash cũ/mới và trạng thái tài khoản; không giả định dummy hash xóa hết khác biệt.

**Dummy hash không phải biện pháp thần kỳ.** Nó vẫn tiêu tốn CPU/RAM, có thể bị lợi dụng để DoS nếu request không giới hạn. Khác biệt truy cập database, cache, KDF cũ/mới, lock account hoặc đường gửi MFA vẫn có thể làm lộ thông tin. Đừng thực hiện nhiều phép hash vô hạn chỉ nhằm cố ép mọi request có cùng thời gian.

### So sánh an toàn về thời gian không giải quyết mọi timing leak

Ngay cả khi so sánh digest cuối cùng theo thời gian tương đối độc lập với dữ liệu bí mật, **tổng latency request** còn phụ thuộc truy vấn dữ liệu, khóa tài khoản, cost cũ, pepper/KMS, retry và bước MFA. Vì thế “dùng constant-time compare” là điều cần thiết ở trường hợp so sánh thủ công, nhưng **không đủ** để chứng minh luồng xác thực không tiết lộ trạng thái tài khoản.

## 8. Chống dò đoán online và bảo vệ tài nguyên của máy chủ

Password KDF có chi phí cao để làm chậm dò đoán offline sau khi lộ hash. Nhưng ở luồng **online**, chính máy chủ trả chi phí KDF cho mỗi request sai. Nếu endpoint không kiểm soát lưu lượng, đối thủ có thể dùng việc thử mật khẩu để tiêu thụ CPU/RAM.

| Biện pháp | Mục tiêu | Lưu ý |
|---|---|---|
| Rate limit theo tài khoản và tín hiệu nguồn | Hạn chế đoán nhiều mật khẩu qua API | Tránh chỉ dựa IP, vì NAT/VPN và nhiều nguồn tấn công |
| Progressive delay/challenge theo rủi ro | Giảm tốc độ bot mà không khóa cứng tất cả tài khoản | Không tạo cơ chế khóa dễ bị dùng để làm gián đoạn nạn nhân |
| Giới hạn số phép KDF đồng thời | Bảo vệ CPU/RAM của cụm xác thực | Đăng ký, đăng nhập, đổi/reset mật khẩu có thể dùng chung tài nguyên |
| Hàng đợi hữu hạn và admission control | Tránh số request chờ tăng vô hạn | Không ghi plaintext password vào hàng đợi bền vững hoặc log |
| MFA, ưu tiên phishing-resistant khi phù hợp | Giảm rủi ro chiếm quyền sau khi biết mật khẩu | Chỉ cấp phiên sau khi hoàn tất các yếu tố bắt buộc |
| Giám sát/auth analytics an toàn | Phát hiện tấn công hoặc lỗi hiệu năng | Không ghi mật khẩu, pepper, token hoặc full hash vào telemetry |

Đừng giảm cost Argon2id/bcrypt/PBKDF2 theo từng request chỉ vì CPU cao. Đối thủ có thể cố tình tạo tải để ép server tạo hash yếu trong luồng đăng ký hoặc rehash. Thay vào đó, giới hạn tải và thay đổi chính sách qua quy trình có kiểm chứng.

**Tấn công ngoại tuyến vẫn cần password KDF mạnh, salt riêng và mật khẩu khó đoán.** Rate limit/MFA không trực tiếp giới hạn các phép thử trên bản sao bảng hash đã bị lấy cắp.

## 9. Mã giả triển khai quy trình verify an toàn

Đây là mã giả độc lập ngôn ngữ, **không phải API để copy nguyên vào production**. Ví dụ giả định ứng dụng có một `passwordHasher` kiểm tra phiên bản/thuật toán và chính sách quản lý credential rõ ràng.

~~~text
function signIn(identifier, submittedPassword, requestContext):
    enforceTlsAndRequestSizeLimits(requestContext)
    normalizedIdentifier = normalizeAccountIdentifier(identifier)
    checkLoginRateLimits(normalizedIdentifier, requestContext)

    account = findAccount(normalizedIdentifier)

    # Chọn hash hợp lệ cho nhánh xác minh, kể cả khi không có account.
    if account exists:
        credential = account.passwordCredential
        requireAllowedAlgorithmVersionAndCost(credential)
    else:
        credential = approvedDummyCredential()

    passwordBytes = encodePasswordWithVersionedPolicy(
        submittedPassword, credential.encodingVersion
    )

    withBoundedKdfPermit():
        try:
            valid = passwordVerifier.verify(
                credential,
                passwordBytes
            )
        catch KnownInvalidHashOrVerificationError:
            valid = false
            recordOperationalErrorWithoutSecrets()

    if not account exists or not valid:
        registerFailedAttemptAndRiskSignal()
        return genericAuthenticationFailure()

    # Hash đúng mới chỉ xác nhận bước mật khẩu.
    if not account.isAllowedToSignIn():
        return safeAccountStatusResponse()

    result = performRequiredMfaAndRiskChecks(account, requestContext)
    if not result.completed:
        return continueOrRejectAuthenticationSafely()

    # Có thể làm sau xác thực đầy đủ để tránh rehash do yêu cầu chưa qua MFA.
    if credentialNeedsUpgrade(credential, currentHashPolicy):
        withBoundedKdfPermit():
            replacement = passwordHasher.hash(
                encodePasswordWithCurrentPolicy(submittedPassword),
                currentHashPolicy
            )  # Salt mới, cost và định dạng hiện hành.
        replaceCredentialOnlyIfUnchanged(account.id, credential, replacement)

    recordSuccessfulAuthenticationWithoutSecrets()
    return issueLeastPrivilegeSessionAfterAllChecks(account)
~~~

Giải thích một số lựa chọn:

- **Hash giả:** dùng đúng một bản ghi phù hợp với thuật toán và chi phí được phê duyệt nhằm giảm enumeration. Khi hệ thống có nhiều phiên bản KDF, cần đánh giá cả chênh lệch timing; không lấy mọi hash ngẫu nhiên của client để chạy.
- **Catch lỗi có giới hạn:** hash bị hỏng, phiên bản lạ hay KMS lỗi phải không dẫn tới xác thực thành công. Một lỗi hạ tầng cần được phân loại là lỗi vận hành khi thích hợp, không nhất thiết âm thầm đổi thành “sai mật khẩu” trong toàn bộ log giám sát.
- **Rehash sau khi qua MFA:** ví dụ minh họa lựa chọn thận trọng để tránh tốn thêm phép KDF chỉ với một mật khẩu đã biết nhưng chưa hoàn tất yếu tố thứ hai. Nếu sản phẩm rehash ngay sau bước password, phải có đánh giá rủi ro/lưu lượng và bảo đảm tính nhất quán.
- **Không giữ plaintext lâu hơn cần thiết:** quá trình xác minh và rehash cần mật khẩu hiện có trong request. Không đưa plaintext vào job queue bền vững, log, analytics hay cơ sở dữ liệu để xử lý về sau.
- **Tài khoản không tồn tại và locked account:** phản hồi khách hàng phải được thiết kế tránh enumeration, trong khi số liệu nội bộ vẫn đủ phân tích sự cố.

### Lưu ý về account status

Nếu một tài khoản bị vô hiệu hóa hoặc chưa xác nhận email, không được dùng riêng thông báo, thời gian xử lý hoặc mã HTTP cho phép đoán sự tồn tại tài khoản một cách dễ dàng. Tuy vậy, không nhất thiết phải cho mọi tài khoản khóa chạy KDF vô hạn: thiết kế phải cân bằng **độ kín trạng thái** và **khả năng chịu tải**.

## 10. Chống ghi đè đồng thời khi nâng cấp hash

Một người dùng có thể đổi mật khẩu tại thiết bị A, trong khi request đăng nhập ở thiết bị B đang xác minh hash cũ và muốn nâng cấp tham số. Nếu B ghi hash mới mà không kiểm tra bản ghi hiện tại, B có thể **ghi đè mật khẩu vừa đổi** tại A.

Giải pháp phổ biến là **optimistic concurrency control / compare-and-swap**:

~~~text
oldCredential = credential used for successful verification
newCredential = hash(currentlySubmittedPassword, freshSalt, newPolicy)

UPDATE credential
SET password_hash = newCredential.hash,
    password_hash_version = newCredential.version
WHERE account_id = accountId
  AND credential_version = oldCredential.version;

if affectedRows == 0:
    # Hash đã đổi: không ghi đè, đánh giá xem có cần chạy lại xử lý không.
    discard newCredential
~~~

Đây là mã giả SQL: cần thiết kế transaction và trường `credential_version` sao cho mỗi thao tác đổi credential đều tăng version một cách nhất quán. Đừng dùng `password_hash_version` vừa làm version của thuật toán vừa làm bộ đếm cạnh tranh; **phiên bản thuật toán** và **phiên bản bản ghi** là hai loại metadata khác nhau.

Khi đổi mật khẩu hoặc reset, hệ thống có thể tăng `credential_version`, thu hồi phiên theo chính sách và ghi sự kiện audit. Nếu cập nhật rehash thất bại do bản ghi đã thay đổi, **không tiếp tục xác thực dựa trên mật khẩu cũ mà bỏ qua thay đổi quan trọng**: chính sách phiên cần xem xét tính mới của credential và trạng thái tài khoản trước khi cấp phiên.

## 11. Migrate hash cũ và điều chỉnh work factor

Trong cơ sở dữ liệu lâu năm có thể tồn tại nhiều loại bản ghi:

~~~text
account_A -> bcrypt cost=10, salt riêng
account_B -> argon2id m=65536,t=3,p=1
account_C -> pbkdf2-hmac-sha256, iterations=...
account_D -> legacy SHA256(password) không salt
~~~

Việc xác minh nên dựa vào **định dạng/metadata đáng tin** của từng bản ghi, không suy đoán chỉ từ độ dài chuỗi:

1. Với hash hiện hành: verify theo salt/chi phí đã lưu.
2. Với hash cũ còn được phép hỗ trợ: verify bằng bộ tương thích đã giới hạn, rồi nếu thành công thì tạo hash mới bằng chính mật khẩu vừa nhập.
3. Với bản ghi không rõ thuật toán hoặc có lỗi: không thử hàng loạt công thức tùy tiện; dùng quy trình xử lý an toàn hoặc yêu cầu đặt lại mật khẩu.
4. Với tài khoản không đăng nhập nhiều năm: có thể giữ đường legacy có thời hạn hoặc chuyển sang reset theo mức rủi ro.

### Vì sao không thể nâng cấp toàn bộ bằng script database?

Password hash là **một chiều**. Chạy `Argon2id(oldBcryptHash)` không tương đương `Argon2id(password)`; đó là một giao thức khác, có rủi ro tương thích và không khắc phục được bản sao hash yếu đã bị lộ trước đó. Muốn tạo hash chuẩn từ mật khẩu, hệ thống cần **mật khẩu do người dùng cung cấp đúng tại thời điểm xác minh** hoặc **mật khẩu mới được đặt qua luồng khôi phục**.

### Tăng cost không có nghĩa đổi salt lúc verify

Giả sử hash bcrypt cũ dùng cost=10, chính sách mới là cost=12. Lần đăng nhập đầu tiên vẫn phải xác minh với **cost=10 và salt cũ được mã hóa trong bản ghi**. Khi xác minh thành công, tạo một hash **mới** bằng cost=12 và salt mới. Nếu cố verify bản ghi cũ bằng cost=12 ngay từ đầu, mật khẩu đúng sẽ không khớp.

Tương tự, PBKDF2 HMAC và iterations phải được lấy từ bản ghi đang xác minh, còn Argon2id sử dụng m/t/p tương ứng. Không được chấp nhận cost khổng lồ hoặc thuật toán không được phép chỉ vì nó xuất hiện trong bản ghi đã lưu.

## 12. Các lỗi thiết kế dễ bỏ sót

| Sai lầm | Hậu quả | Cách xử lý đúng |
|---|---|---|
| Hash lại mật khẩu với salt mới rồi so sánh hai chuỗi | Mật khẩu đúng thường bị từ chối | Gọi thư viện `verify` với hash đã lưu |
| Dùng SHA-256 trực tiếp và cho rằng “không giải mã được nên an toàn” | Dò đoán offline rất nhanh | Dùng KDF chuyên dụng với salt và work factor |
| Chọn tham số hiện hành để verify bản ghi cũ | Hash không khớp dù mật khẩu đúng | Verify theo metadata cũ; rehash sau khi xác minh hợp lệ |
| Trả “không tồn tại tài khoản” khác “sai mật khẩu” | Hỗ trợ account enumeration | Phản hồi trung tính, đánh giá timing và hạn mức |
| So sánh digest PBKDF2 tự viết bằng `==` | Có thể tạo kênh rò rỉ thời gian | Dùng API verify hoặc constant-time compare đúng cách |
| Không giới hạn cost/memory từ hash lưu | Bản ghi bị sửa có thể gây quá tải CPU/RAM | Allowlist thuật toán, tham số và kiểm soát đồng thời |
| Bỏ qua giới hạn 72 byte của bcrypt | Các mật khẩu khác nhau sau byte 72 có thể cùng được chấp nhận | Chính sách đầu vào/encoding rõ ràng, kiểm thử thư viện |
| Bỏ pepper khi kho bí mật gặp lỗi | Đường xác minh yếu hoặc sai cơ chế | Fail closed; có quy trình phục hồi khóa |
| Cấp phiên ngay khi mật khẩu đúng, bỏ qua MFA | Bỏ qua yếu tố xác thực bắt buộc | Chỉ cấp phiên sau xác thực đầy đủ |
| Rehash không kiểm tra đồng thời | Ghi đè mật khẩu mới hơn | CAS/transaction với credential version |
| Rehash bằng mật khẩu plaintext trong job queue | Tăng rủi ro lộ plaintext và xử lý sai vòng đời | Rehash trong ngữ cảnh xác minh được bảo vệ, không lưu plaintext |
| Hạ cost mỗi khi CPU cao | Kẻ tấn công có thể kích hoạt tạo hash yếu | Giới hạn tải và thay đổi policy qua quy trình được phê duyệt |

## 13. Tình huống thực hành

### Tình huống A — Salt thay đổi trong lúc đăng nhập

Ứng dụng gọi `bcrypt.hash(inputPassword, cost=12)` rồi so chuỗi này với bcrypt hash đã lưu, thay vì `bcrypt.compare(inputPassword, storedHash)`.

**Phân tích:** Mỗi lần `hash` sinh salt mới, dẫn tới hash thường khác nhau dù mật khẩu đúng. Cần dùng API compare/verify nhận **toàn bộ hash đã lưu**, vốn bao gồm salt và cost của lần tạo trước.

### Tình huống B — Tài khoản không tồn tại bị từ chối quá nhanh

Hệ thống trả lỗi trong vài millisecond khi không tìm được email, nhưng cần nhiều thời gian chạy Argon2id đối với email hợp lệ có mật khẩu sai.

**Phân tích:** Đây là dấu hiệu có thể dẫn tới enumeration. Cần phản hồi chung, bảo vệ rate limit và cân nhắc một bản ghi hash giả hợp lệ cho nhánh tài khoản không tồn tại. Sau đó benchmark nhiều nhánh thực tế. Không dùng dummy hash như lý do bỏ qua chống DoS.

### Tình huống C — Hash cũ có cost thấp

Người dùng đăng nhập với bcrypt cost=9, trong khi policy hiện tại yêu cầu cấu hình mạnh hơn.

**Phân tích:** Xác minh trước với cost=9 và salt của bản ghi cũ. Sau xác thực hợp lệ, dùng mật khẩu vừa nhập để tạo hash mới theo policy được benchmark, salt mới và cập nhật có điều kiện. Không sửa số cost trực tiếp trong chuỗi hash và không cố giải mã mật khẩu cũ.

### Tình huống D — Đăng nhập thành công nhưng chưa qua MFA

Một tài khoản dùng MFA. Sau khi mật khẩu đúng, backend lập tức tạo access token có đầy đủ quyền mà không đợi OTP/passkey.

**Phân tích:** Password verification đã đúng về mặt thuật toán nhưng **quy trình xác thực tài khoản thất bại**. Trạng thái sau mật khẩu chỉ nên cho phép tiếp tục bước cần thiết, không cấp phiên đã hoàn tất xác thực. Nếu dùng challenge/session tạm cho MFA, phải giới hạn quyền, thời hạn và liên kết với đúng luồng.

### Tình huống E — Đổi mật khẩu và rehash cùng lúc

Thiết bị A đổi mật khẩu mới, thiết bị B vừa verify hash cũ và chuẩn bị rehash với cost cao hơn.

**Phân tích:** Nếu B ghi đè không điều kiện, hệ thống có thể khôi phục hash của mật khẩu cũ. Cần CAS dựa trên version của credential và đánh giá lại tính hợp lệ của phiên trước khi cấp quyền khi thông tin xác thực đã thay đổi.

### Tình huống F — PBKDF2 có DK dài 64 byte

Ứng dụng cho rằng vì `dkLen=64`, mật khẩu có 512 bit entropy và không cần rate limit.

**Phân tích:** Độ dài kết quả KDF không làm đầu vào do con người chọn có entropy cao hơn. PBKDF2 tăng chi phí thử, nhưng đối thủ vẫn có thể đoán các mật khẩu phổ biến. Luồng online vẫn cần hạn mức, MFA và quản lý phiên.

## 14. Bộ kiểm thử nghiệm thu password verification

| Tình huống kiểm thử | Kết quả mong đợi |
|---|---|
| Mật khẩu đúng, hash hiện hành | Verify đúng; chỉ cấp phiên sau trạng thái/MFA đầy đủ |
| Mật khẩu sai | Verify sai, không cấp quyền, không tiết lộ thông tin kỹ thuật |
| Hai hash cùng mật khẩu nhưng salt khác | Cả hai verify đúng với cùng mật khẩu dù chuỗi hash khác nhau |
| Tài khoản không tồn tại | Phản hồi không dễ liệt kê tài khoản; có rate limit và xử lý timing phù hợp |
| Hash cũ với tham số thấp | Verify với chính tham số cũ, rehash theo policy mới sau khi xác thực hợp lệ |
| Hash bị cắt, hỏng hoặc phiên bản lạ | Fail closed, không crash vô kiểm soát hoặc cho client lựa chọn thuật toán |
| Chi phí KDF bị sửa thành giá trị rất lớn | Bị chặn bởi chính sách tài nguyên trước khi cấp phát CPU/RAM vượt mức |
| Tài khoản locked, disabled, pending hoặc cần MFA | Không cấp phiên có đầy đủ quyền chỉ vì mật khẩu khớp |
| Mật khẩu Unicode, khoảng trắng, byte nhiều hơn giới hạn bcrypt | Tương thích theo encoding và chính sách phiên bản; không cắt âm thầm |
| Mất pepper/KMS nếu đang dùng | Không fallback bỏ pepper; xử lý lỗi an toàn |
| Rate limit và tải KDF đồng thời cao | Hàng đợi hữu hạn, CPU/RAM nằm trong ngân sách, không tự hạ cost |
| Hai request rehash/đổi mật khẩu đồng thời | Không ghi đè credential mới; cập nhật CAS đúng |
| Kiểm thử đầu vào với dữ liệu dài, kiểu sai, payload hỏng | Không tạo lỗi memory/CPU ngoài kiểm soát, không lộ dữ liệu |
| Kiểm tra log, telemetry, backup và audit | Không có plaintext password hoặc pepper; chỉ ghi metadata an toàn cần thiết |
| Di trú Argon2id/bcrypt/scrypt/PBKDF2 hoặc legacy | Verify đúng theo từng phiên bản, có lộ trình loại bỏ legacy |

Nên chạy cả **unit test** cho API verify và **integration/load test** qua endpoint thật. Test chỉ so kết quả `true/false` chưa đủ để phát hiện account enumeration, lỗi cấp phiên trước MFA, tài nguyên bị lạm dụng hoặc race condition khi rehash.

## 15. Checklist trước khi đưa luồng xác minh vào production

- [ ] Hash mật khẩu dùng Argon2id/bcrypt/scrypt/PBKDF2-HMAC với salt riêng, chi phí được benchmark, không dùng SHA-256 trực tiếp.
- [ ] Bản ghi lưu đủ thuật toán, phiên bản, salt, work factor và định dạng đầu vào; không lưu plaintext hoặc bản mã giải mã được.
- [ ] Verify qua API chuyên dụng với **hash đã lưu**, không sinh salt mới ở bước kiểm tra và không tự so sánh hai chuỗi hash mới.
- [ ] Đã xác định quy tắc byte/Unicode, giới hạn kích thước đầu vào và tương thích bcrypt 72 byte nếu dùng.
- [ ] Đã kiểm tra allowlist thuật toán, giới hạn work factor và định dạng bản ghi trước khi chạy KDF.
- [ ] Có rate limit, giới hạn số phép KDF đồng thời và chống lạm dụng đăng ký/đăng nhập.
- [ ] Phản hồi lỗi không tạo lỗ hổng account enumeration dễ dàng; đã kiểm tra chênh lệch timing, cả nhánh tài khoản không tồn tại và legacy.
- [ ] Chỉ cấp phiên sau khi hoàn tất các yếu tố xác thực, trạng thái tài khoản và kiểm tra rủi ro bắt buộc.
- [ ] Có kế hoạch rehash từ mật khẩu đã xác minh, salt mới, cập nhật CAS và xử lý tài khoản cũ không còn được hỗ trợ.
- [ ] Không hạ cost âm thầm khi quá tải; có giám sát KDF latency, CPU/RAM và tỷ lệ lỗi theo chính sách.
- [ ] Không log hoặc đưa vào hàng đợi bền vững plaintext password, pepper, token, dữ liệu nhạy cảm của credential.
- [ ] Đã kiểm thử tình huống lỗi KMS, hash hỏng, Unicode, account status, race condition, migration và MFA.

**Kết luận:** Password verification đúng nghĩa là **kiểm tra mật khẩu ứng viên với password hash đã lưu bằng đúng salt, thuật toán và work factor của bản ghi**, chứ không phải giải mã hash hoặc tạo một hash mới với salt ngẫu nhiên rồi so chuỗi. Một hệ thống an toàn còn phải chống đoán trực tuyến, giới hạn chi phí CPU/RAM, giảm rò rỉ danh tính tài khoản, tôn trọng MFA và trạng thái tài khoản, cũng như nâng cấp hash từ mật khẩu đã được xác minh với salt mới. **KDF mạnh bảo vệ dữ liệu bị lộ; quy trình xác thực đúng bảo vệ việc đăng nhập đang diễn ra** — cả hai đều cần thiết.
