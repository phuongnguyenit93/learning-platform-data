# Pepper là gì trong password hashing?

**Pepper** là một **bí mật do hệ thống quản lý**, được dùng kết hợp với mật khẩu và thuật toán password hashing để tăng khả năng bảo vệ khi kẻ tấn công chỉ lấy được cơ sở dữ liệu chứa password hash. Không giống **salt**, pepper **phải được giữ bí mật** và **không được lưu trong cùng kho dữ liệu với các password hash**.

Hãy hình dung ứng dụng dùng Argon2id để lưu mật khẩu. Nếu đối thủ sao chép được bảng tài khoản, họ thường thu được cả hash, salt và tham số tính toán. Họ có thể thử nhiều mật khẩu trên hạ tầng của mình để tìm ra một giá trị được bộ xác minh chấp nhận. Nếu ứng dụng còn sử dụng pepper đúng cách và đối thủ **chưa chiếm được bí mật pepper**, việc tự kiểm tra các ứng viên ngoại tuyến trở nên khó khăn hơn vì đối thủ thiếu dữ liệu đầu vào cần thiết.

Trong module **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**, mục tiêu là lưu và xác minh mật khẩu an toàn trước dò đoán ngoại tuyến, phân biệt password hashing với mã hóa có thể giải mã, lựa chọn Argon2id, bcrypt, scrypt hoặc PBKDF2, dùng salt và chi phí tính toán đúng cách, nâng cấp hash và bảo vệ đăng nhập. **Pepper là lớp bảo vệ bổ sung tùy theo mô hình đe dọa và khả năng vận hành**; nó không thay thế những yêu cầu cốt lõi này.

## 1. Pepper khác salt như thế nào?

| Tiêu chí | Salt | Pepper |
|---|---|---|
| Bản chất | Dữ liệu phụ trợ ngẫu nhiên, thường riêng cho **mỗi lần tạo hash** | Bí mật phía máy chủ, thường được nhiều hash sử dụng chung theo một **phiên bản khóa** |
| Có cần giữ bí mật? | **Không** | **Có** |
| Nơi lưu | Thường nằm trong cùng chuỗi password hash | Kho bí mật, KMS/HSM hoặc cấu hình bí mật được quản lý tách biệt với database |
| Mục đích chính | Ngăn dùng lại kết quả tính trước; khiến cùng mật khẩu thường có các hash khác nhau | Gây trở ngại cho việc dò đoán ngoại tuyến nếu chỉ lộ bảng hash |
| Cách tạo | Bộ sinh số ngẫu nhiên an toàn về mật mã (CSPRNG) cho từng hash | Khóa ngẫu nhiên đủ mạnh, cấp và quản lý theo vòng đời bí mật của ứng dụng |
| Có thể công khai? | Có; không nên dựa vào bí mật của salt | Không; mất tính bí mật thì lợi ích bảo vệ suy giảm |
| Thay đổi khi người dùng đổi mật khẩu | Tạo salt **mới** | Không nhất thiết đổi pepper nếu chưa có yêu cầu xoay khóa |
| Xoay vòng | Tự nhiên diễn ra khi tạo hash mới | Phải có chiến lược chuyển đổi và giữ khả năng xác minh hash cũ |
| Nếu bị mất | Salt lưu cùng hash nên thường vẫn có thể xác minh | Không có pepper hợp lệ thì có thể **không xác minh được** các hash liên quan |

Ví dụ, Alice và Bob cùng chọn một mật khẩu yếu. Salt riêng khiến hash lưu trữ của hai người thường khác nhau. Pepper dùng chung có thể làm lớp bảo vệ bổ sung nếu database bị lấy cắp nhưng hệ thống quản lý pepper vẫn an toàn. **Cả salt lẫn pepper đều không làm tăng entropy vốn có của mật khẩu mà người dùng đã chọn.** Mật khẩu yếu vẫn là mật khẩu dễ đoán nếu đối thủ có đủ dữ liệu để kiểm tra ứng viên.

Đặc biệt, **pepper không phải một salt “giấu đi”**. Thiết kế chỉ tạo một salt cố định rồi đổi tên thành pepper sẽ thiếu salt ngẫu nhiên riêng cho từng password hash, kéo theo nguy cơ tái sử dụng phép tính giữa nhiều tài khoản.

## 2. Pepper giải quyết kịch bản đe dọa nào?

Giả sử một ứng dụng có bảng:

~~~text
account_id | password_hash
-----------+------------------------------------------------
alice      | $argon2id$v=19$m=65536,t=3,p=1$...$...
bob        | $argon2id$v=19$m=65536,t=3,p=1$...$...
~~~

Chuỗi PHC của Argon2id có thể mô tả thuật toán, phiên bản, chi phí, salt và giá trị dẫn xuất. Một đối thủ chỉ đọc được bảng này có đủ thông tin để thử đoán mật khẩu nếu hệ thống **không** dùng bí mật bổ sung. Họ không cần vào API đăng nhập, vì vậy giới hạn số lần đăng nhập và CAPTCHA không ngăn được các phép thử **ngoại tuyến** trên bản sao database.

Nếu ứng dụng đưa một pepper bí mật vào phép dẫn xuất mật khẩu, đối thủ chỉ có hash và salt sẽ thiếu khóa cần thiết để tính giá trị ứng viên tương ứng. Lợi ích phụ thuộc vào khả năng **tách biệt phạm vi lộ dữ liệu**:

| Kịch bản | Pepper có thể giúp gì? | Điều vẫn cần làm |
|---|---|---|
| Chỉ lộ bản sao database chứa hash, salt và metadata; pepper còn an toàn | Ngăn hoặc cản trở đối thủ tự tính và đối chiếu ứng viên theo cơ chế có pepper | Dùng password KDF mạnh, salt riêng, điều tra sự cố và đánh giá việc bắt buộc đặt lại mật khẩu |
| Lộ database **và** pepper | Lớp bảo vệ nhờ pepper về cơ bản mất hiệu lực trước đối thủ đã có đủ dữ liệu | Dựa vào chi phí KDF, salt và độ khó đoán; ứng phó sự cố, xoay bí mật và xử lý tài khoản |
| Đối thủ chiếm được máy chủ ứng dụng đang có quyền dùng pepper | Có thể lấy hoặc lạm dụng pepper tùy quyền thực tế; chỉ tách database là chưa đủ | Cứng hóa ứng dụng, phân quyền, hạn chế truy cập bí mật và phát hiện lạm dụng |
| Chỉ có API đăng nhập, không đọc được hash | Pepper thường **không phải** tuyến phòng thủ chính; server vẫn xác minh cho đối thủ | Rate limiting, MFA, giám sát và phản hồi đăng nhập nhất quán |
| CSDL có hash yếu bằng SHA-256 trực tiếp, thêm pepper bí mật | Có thể che một phần khả năng thử ngoại tuyến khi pepper chưa lộ, nhưng khi lộ pepper tốc độ đoán vẫn quá nhanh | Chuyển sang Argon2id/scrypt/bcrypt/PBKDF2 với tham số được phê duyệt |
| Pepper bị mất hoặc KMS không khả dụng | Đăng nhập có thể không xác minh được | Sao lưu/khôi phục bí mật có kiểm soát, dự phòng và quy trình phục hồi tài khoản |

**Giới hạn quan trọng:** Pepper không ngăn phishing, đánh cắp phiên, phần mềm độc hại đọc mật khẩu khi người dùng nhập, mật khẩu dùng lại từ dịch vụ khác hoặc lỗi cấp quyền trong ứng dụng. Nó cũng không biến password hash thành bản mã có thể giải mã. Pepper hiệu quả nhất khi tổ chức thực sự có thể bảo vệ bí mật ứng dụng **tốt hơn hoặc tách biệt hơn** cơ sở dữ liệu bị lộ.

## 3. Pepper tham gia vào phép tính như thế nào?

Hệ thống không nên tự sáng tạo “mã hóa mật khẩu” bằng cách nối chuỗi mật khẩu với một hằng số bí mật rồi gọi SHA-256. Có những mẫu kết hợp pepper với password KDF đã được phân tích; lựa chọn cụ thể phải phù hợp thư viện, khả năng lưu trữ và kế hoạch xoay khóa.

### 3.1. Mẫu A: HMAC tiền xử lý rồi đưa vào password KDF

Một cách dễ mô tả là dùng **HMAC** với khóa pepper để biến mật khẩu thành một giá trị trung gian, rồi đưa giá trị này vào password KDF có salt riêng và chi phí cao:

~~~text
password_bytes = encode_password_consistently(password)
peppered_input = HMAC-SHA256(
    key     = pepper_key,
    message = "password-hash-v1" || 0x00 || password_bytes
)

stored_hash = Argon2id(
    password = peppered_input,
    salt     = random_salt_for_this_hash,
    params   = approved_cost_params
)

store(stored_hash, pepper_key_version)
~~~

Chuỗi \`"password-hash-v1"\` minh họa **phân tách mục đích** (*domain separation*), giúp tránh sử dụng cùng khóa một cách tùy tiện cho các tác vụ khác. Khi triển khai, cần cố định quy tắc mã hóa byte và dùng thư viện HMAC, KDF uy tín. Salt được tạo mới cho **mỗi lần tạo hash**, bất kể pepper có đổi hay không.

Trong mẫu này, **chỉ lưu hash của KDF cùng salt/tham số và định danh phiên bản pepper**; không lưu \`peppered_input\` và không lưu khóa pepper. Vì pepper không có trong database, đối thủ chỉ lấy được bản ghi không thể tái tạo đầu vào KDF tương ứng nếu thiếu khóa.

Đây là **mẫu kiến trúc minh họa**, không phải chỉ dẫn thay thế API đã được thư viện kiểm chứng. Cần bảo đảm Argon2id của thư viện nhận đúng byte HMAC; không vô tình chuyển byte thành chuỗi sai encoding, bỏ các byte \`0x00\`, trim hoặc biến đổi mật khẩu một cách không nhất quán giữa các phiên bản.

### 3.2. Mẫu B: Tham số bí mật do KDF hỗ trợ

Một số API Argon2 hỗ trợ đầu vào **secret** riêng ngoài password và salt. Khi thư viện cung cấp và hỗ trợ đúng đặc tả, ứng dụng có thể truyền pepper như tham số bí mật thay vì tự xây tầng HMAC tiền xử lý.

~~~text
hash = argon2_with_secret(
    password = password_bytes,
    salt     = unique_random_salt,
    secret   = pepper_key,
    params   = approved_cost_params
)
~~~

Không phải mọi API Argon2id cấp cao đều hỗ trợ đầu vào secret, và chuỗi hash tự mô tả thường **không chứa pepper hoặc phiên bản khóa**. Vì thế ứng dụng phải quản lý phiên bản pepper bên ngoài theo định dạng được thiết kế rõ ràng. Không tự giả định rằng một thư viện có tham số secret chỉ vì thư viện đó có Argon2id.

### 3.3. Mẫu C: HMAC sau khi chạy KDF

Một phương án khác là tạo giá trị dẫn xuất bằng password KDF rồi dùng khóa pepper để tính HMAC lên kết quả và metadata đã mã hóa một cách không nhập nhằng:

~~~text
derived = PasswordKDF(password, unique_salt, approved_params)
tag = HMAC-SHA256(
    pepper_key,
    encode_unambiguously("pwd-hash-tag-v1", algorithm, params, unique_salt, derived)
)

store(algorithm, params, unique_salt, pepper_version, tag)
~~~

Khi xác minh, ứng dụng chạy lại KDF trên mật khẩu được nhập, tính HMAC và so sánh tag bằng phép so sánh an toàn về thời gian. **Không được lưu thêm \`derived\` không được bảo vệ trong database**, vì như vậy đối thủ vẫn có thể đoán thử bằng cách đối chiếu trực tiếp \`derived\`, bỏ qua HMAC và pepper. Mẫu này cần quyền truy cập API dẫn xuất mức thấp, cách mã hóa dữ liệu chính xác và kiểm soát lỗi; không thể tùy tiện thay bằng \`argon2.verify\` trên chuỗi tag HMAC.

Hai mẫu A và C có đặc tính triển khai và vận hành khác nhau. **Chọn một mẫu đã được đánh giá và kiểm thử tương thích; không phối hợp tùy tiện rồi mất khả năng xác minh hoặc nâng cấp.**

## 4. Ví dụ luồng đăng ký và đăng nhập dùng pepper

Ví dụ sau chọn **mẫu A: HMAC tiền xử lý + Argon2id**. Đây là mã giả giải thích hành vi; tên hàm và cấu trúc bản ghi phải được ánh xạ vào thư viện thực tế. \`pepper_key_version\` chỉ là ID khóa, có thể lưu công khai; **không phải giá trị pepper**.

~~~text
policy = {
    kdf: "argon2id",
    params: benchmarked_current_params,
    currentPepperVersion: "v2",
    passwordEncoding: "documented UTF-8 policy"
}

function createPasswordHash(rawPassword):
    bytes = encodePassword(rawPassword, policy.passwordEncoding)
    key = secretStore.getActivePepper(policy.currentPepperVersion)
    hmacInput = hmacSha256(key, "password-hash-v1" || 0x00 || bytes)
    encodedHash = argon2id.hashWithFreshRandomSalt(hmacInput, policy.params)
    return {
        hash: encodedHash,                 # Chứa salt và tham số KDF
        pepperVersion: policy.currentPepperVersion
    }

function verifyPassword(rawPassword, credentialRecord):
    checkAllowedHashFormatAndCost(credentialRecord.hash)
    checkAllowedPepperVersion(credentialRecord.pepperVersion)
    key = secretStore.getPepper(credentialRecord.pepperVersion)
    bytes = encodePassword(rawPassword, policy.passwordEncoding)
    hmacInput = hmacSha256(key, "password-hash-v1" || 0x00 || bytes)
    return argon2id.verify(credentialRecord.hash, hmacInput)

function login(account, submittedPassword):
    enforceRateLimitsAndAccountPolicy(account)
    if not verifyPassword(submittedPassword, account.credential):
        return genericAuthenticationFailure()

    if account.credential.pepperVersion != policy.currentPepperVersion
       or argon2id.needsRehash(account.credential.hash, policy.params):
        replacement = createPasswordHash(submittedPassword)
        replaceCredentialIfUnchanged(account.id, account.credential, replacement)

    requireAnyAdditionalMFAAndChecks(account)
    return issueSessionAfterFullAuthentication()
~~~

Khi không tìm thấy tài khoản, ứng dụng cần có cách giảm lộ thông tin từ thời gian xử lý và thông báo lỗi (ví dụ đường xác minh giả với mức chi phí phù hợp), đồng thời không ghi mật khẩu, giá trị HMAC trung gian, pepper hay hash đầy đủ vào log. Lỗi mất kết nối kho bí mật phải được xử lý **fail closed**: không âm thầm bỏ bước pepper, dùng khóa mặc định cứng trong mã, hoặc xác minh bằng đường yếu hơn để “giữ dịch vụ chạy”.

~~~mermaid
sequenceDiagram
    actor U as Người dùng
    participant API as Dịch vụ đăng nhập
    participant DB as Kho tài khoản
    participant Secrets as Kho bí mật/KMS
    participant H as HMAC + Argon2id

    U->>API: Gửi định danh và mật khẩu qua TLS
    API->>API: Kiểm soát tần suất và trạng thái tài khoản
    API->>DB: Đọc hash, salt, tham số và ID pepper
    DB-->>API: Bản ghi thông tin xác thực
    API->>Secrets: Xin quyền dùng pepper theo phiên bản
    Secrets-->>API: Khóa hoặc kết quả phép toán được phép
    API->>H: HMAC mật khẩu rồi verify hash
    H-->>API: Kết quả đúng/sai
    alt Xác minh thành công
        API->>API: Có thể rehash khi cần nâng cấp
        API->>API: Kiểm tra MFA và quyền tài khoản
        API-->>U: Cấp phiên sau xác thực đầy đủ
    else Không thành công
        API-->>U: Thông báo lỗi chung
    end
~~~

Sơ đồ chỉ mô tả luồng logic. Với KMS/HSM, tùy khả năng dịch vụ và thư viện, ứng dụng có thể **yêu cầu HMAC trong thiết bị quản lý khóa** thay vì xuất khóa thô ra tiến trình. Nếu KMS hỗ trợ HMAC nhưng độ trễ hoặc giới hạn thông lượng thấp, cần benchmark toàn bộ đường đăng nhập. Không thể mặc định rằng mọi HSM/KMS hoặc mọi thư viện Argon2id đều hỗ trợ giao thức kết hợp này.

## 5. Nên lưu những gì?

Hệ thống cần lưu đủ thông tin để xác minh và nâng cấp mà không để lộ bí mật pepper:

~~~text
account_credential
  account_id          = UUID
  password_hash       = "$argon2id$v=19$m=...$salt$hash"
  pepper_version      = "v2"
  password_changed_at = timestamp
  credential_version  = integer

secret manager (tách biệt database)
  secret/password-pepper/v1 = (giá trị khóa bí mật v1)
  secret/password-pepper/v2 = (giá trị khóa bí mật v2)
~~~

Các chuỗi trong ví dụ là biểu diễn sơ đồ; không phải hash hoặc khóa thật.

Quy tắc lưu trữ cần bảo đảm:

1. **Database chỉ giữ metadata:** hash, salt/tham số ở định dạng tương ứng, phiên bản pepper và mốc cập nhật. Không được có pepper dạng plaintext trong cột, trigger, bản sao lưu database, queue sự kiện hoặc ghi chú cấu hình.
2. **Kho bí mật có quyền độc lập:** tài khoản ứng dụng chỉ được dùng đúng pepper phục vụ xác minh; đội vận hành có phân quyền, nhật ký truy cập bí mật và quy trình khôi phục riêng. Nếu cả database và kho bí mật có cùng phạm vi truy cập rộng thì lợi ích tách biệt thấp.
3. **Định dạng được phiên bản hóa:** lưu ID pepper, định dạng HMAC/Argon2id, chi phí và cách mã hóa password đủ rõ để dùng thuật toán xác minh tương thích. Tránh dựa vào tên môi trường hoặc thời điểm tạo để đoán phiên bản.
4. **Dữ liệu không đáng tin phải được kiểm tra:** từ chối thuật toán/phiên bản lạ, tham số chi phí bất thường và bản ghi hỏng trước khi thực hiện KDF. Mặc dù database thường là kho nội bộ, bản ghi có thể bị sai hoặc bị sửa.
5. **Không lưu nguyên liệu nhạy cảm vào telemetry:** không ghi pepper, mật khẩu, HMAC trung gian, giá trị dẫn xuất thô hoặc toàn bộ password hash vào log, dấu vết yêu cầu hay crash report. Metric tổng hợp về phiên bản, lỗi và độ trễ vẫn hữu ích.

Khóa pepper nên được tạo từ CSPRNG với độ dài phù hợp thuật toán HMAC hoặc cách dùng secret của KDF, ví dụ một khóa ngẫu nhiên **32 byte** khi dùng HMAC-SHA-256. Việc chọn độ dài cụ thể và thao tác khóa phải tuân theo thư viện và chính sách quản lý bí mật được phê duyệt, không lấy từ chuỗi dễ đoán như tên sản phẩm, mật khẩu admin hoặc biến môi trường mặc định của source code.

## 6. Có thể xoay pepper dễ như đổi salt không?

**Không.** Salt không bí mật và có thể sinh mới khi tạo hash từ mật khẩu người dùng vừa nhập. Pepper là bí mật tác động lên **cách xác minh hàng loạt hash cũ**: nếu đổi khóa, một hash được tạo bằng pepper v1 thường không thể xác minh trực tiếp bằng v2.

### 6.1. Xoay vòng có kế hoạch

Một kế hoạch thực tế thường gồm:

1. Tạo **pepper v2** trong kho bí mật, đánh dấu v2 là khóa dùng cho các hash mới; giữ v1 để xác minh bản ghi hiện hữu trong giai đoạn chuyển tiếp.
2. Gắn \`pepper_version\` vào từng bản ghi. Khi đăng nhập, chọn đúng phiên bản được cho phép và xác minh hash hiện tại.
3. **Chỉ sau khi xác minh thành công**, tạo hash mới từ mật khẩu vừa được nhập, bằng v2 và **salt mới**; nếu cần thì đồng thời nâng tham số Argon2id. Dùng cập nhật có điều kiện để không ghi đè lần đổi mật khẩu xảy ra đồng thời.
4. Theo dõi tỷ lệ bản ghi còn dùng v1 dưới dạng số liệu tổng hợp. Tài khoản không đăng nhập sẽ không tự chuyển v2; cần chính sách chuyển tiếp và có thể yêu cầu đặt lại mật khẩu.
5. Khi không còn cần v1, thu hồi khả năng sử dụng v1 theo kế hoạch đã được phê duyệt. Giữ bí mật cũ vô thời hạn sẽ duy trì một bề mặt rủi ro không cần thiết.

~~~mermaid
flowchart TD
    A["Người dùng nhập mật khẩu"] --> B["Đọc hash và pepper_version"]
    B --> C["Chọn khóa pepper được phép"]
    C --> D["Xác minh bằng khóa phiên bản cũ"]
    D --> E{"Mật khẩu hợp lệ?"}
    E -->|Không| F["Từ chối đăng nhập an toàn"]
    E -->|Có| G{"Cần nâng pepper hoặc chi phí?"}
    G -->|Không| H["Tiếp tục MFA và cấp phiên"]
    G -->|Có| I["Tạo hash mới, salt mới, pepper hiện hành"]
    I --> J["Cập nhật có điều kiện"]
    J --> H
~~~

Trong mẫu **HMAC tiền xử lý**, không thể đổi pepper cho toàn bộ hash khi chỉ có database: không có mật khẩu gốc để tính lại HMAC bằng v2. Trong mẫu **HMAC hậu xử lý**, nếu chỉ lưu tag HMAC đã bảo vệ và không lưu \`derived\` thô thì cũng không thể tái tạo tag với pepper mới từ database đơn thuần. Điều này là hệ quả có chủ đích của thiết kế bảo vệ trước việc chỉ lộ database, đồng thời tạo ra chi phí vận hành khi xoay khóa.

### 6.2. Nếu pepper bị lộ

Cần phân biệt **xoay khóa chủ động** với **ứng phó khi khóa bị xâm phạm**. Nếu kẻ tấn công đã lấy cả hash và pepper, việc tạo v2 cho các lần đăng nhập sau **không bảo vệ trở lại bản sao dữ liệu cũ mà đối thủ đang giữ**. Quy trình ứng phó phải xem xét kho dữ liệu bị lấy, thời điểm và quyền truy cập bí mật, mức độ yếu của mật khẩu, tham số KDF, thu hồi phiên và yêu cầu đặt lại mật khẩu khi cần.

Nếu có bằng chứng pepper v1 đã lộ cùng bảng hash, không nên xem việc giữ v1 “để người dùng cũ tiếp tục đăng nhập” như một biện pháp tự động an toàn. Cần đánh giá mức rủi ro, có thể bắt buộc đặt lại mật khẩu cho các tài khoản còn dùng v1 và vô hiệu hóa v1 theo kế hoạch sự cố.

### 6.3. Nếu pepper bị mất hoặc tạm thời không dùng được

Một bản ghi chỉ chứa hash được tạo từ pepper v1 mà không có v1 thường **không thể xác minh** bằng mật khẩu được nhập. Không có thao tác “khôi phục pepper từ hash”. Do đó tổ chức cần sao lưu/khôi phục khóa với kiểm soát truy cập, dự phòng KMS/HSM, kiểm thử khôi phục và chính sách buộc đặt lại mật khẩu nếu khóa mất không thể phục hồi.

Lỗi đọc pepper hoặc KMS gặp sự cố phải tạo ra kết quả xử lý rõ ràng ở tầng hệ thống; không được cố tình trả thành công, chấp nhận mật khẩu mà không có pepper, hay fallback sang một khóa lập trình sẵn.

## 7. Pepper tác động đến hiệu năng và khả năng mở rộng ra sao?

Pepper không được thiết kế để thay thế chi phí password KDF. Ví dụ Argon2id tiêu thụ bộ nhớ để hạn chế lợi thế tăng tốc của đối thủ, còn HMAC tiền xử lý chỉ thêm một bước tính toán nhanh. Nếu bỏ Argon2id và chỉ lưu \`HMAC(pepper, password)\`, hệ thống có thể khó bị dò ngoại tuyến khi pepper chưa lộ, **nhưng nếu pepper bị lộ, việc thử ứng viên rất nhanh**. Vì thế phải dùng cả password KDF chuyên dụng và salt.

Cần đo độ trễ trọn vẹn của đăng nhập:

~~~text
T_total ≈ T_rate_limit_and_lookup
        + T_secret_access_or_HMAC
        + T_password_KDF
        + T_account_checks_and_MFA
~~~

Không nên lấy phép cộng này làm công thức hiệu năng chính xác cho mọi kiến trúc: I/O, hàng đợi, cạnh tranh CPU/RAM, cache và thiết kế KMS có thể khiến thời gian thực khác đáng kể. Cần benchmark theo số người đăng nhập đồng thời và tình huống KMS chậm/lỗi.

Các quyết định vận hành thường bao gồm:

- **Dùng KMS/HSM hoặc secret manager:** xác định quyền sử dụng khóa, khả năng thực thi HMAC ngay bên trong, giới hạn tốc độ, độ trễ, chi phí và khả năng phục hồi.
- **Quy trình triển khai:** môi trường production, staging và development cần các pepper **khác nhau**; cập nhật cấu hình khóa trong nhiều instance phải nhất quán và có hỗ trợ các phiên bản cũ trong giai đoạn chuyển đổi.
- **Cache bí mật trong bộ nhớ:** có thể giảm độ trễ nhưng làm tăng thời gian khóa tồn tại trong bộ nhớ tiến trình; cân nhắc giới hạn quyền, vòng đời cache và rủi ro lộ bộ nhớ.
- **Giới hạn tải:** Argon2id/scrypt có thể tiêu thụ nhiều RAM; cần giới hạn số tác vụ hash đồng thời, chiều dài đầu vào và tài nguyên cho mỗi instance.
- **Quan sát không lộ bí mật:** theo dõi lỗi đọc khóa, phân bố phiên bản pepper, độ trễ xác minh, số lần rehash và mức sử dụng tài nguyên, nhưng không log dữ liệu cho phép tái tạo phép tính bí mật.
- **Khả năng rollback:** triển khai quay lui không được ghi đè bản ghi mới bằng thuật toán/khóa cũ; ứng dụng nhiều phiên bản phải có thỏa thuận về khả năng xác minh trong giai đoạn chuyển đổi.

Nếu tổ chức chưa thể quản lý bí mật riêng, xoay vòng hoặc phục hồi pepper một cách đáng tin cậy, việc thêm pepper có thể làm tăng rủi ro **mất khả năng đăng nhập** mà không đem lại lợi ích tương xứng. Ưu tiên trước hết vẫn là password KDF đúng chuẩn, salt ngẫu nhiên riêng, tham số đã benchmark và bảo vệ hệ thống đăng nhập.

## 8. Các lỗi thiết kế phổ biến

| Thiết kế hoặc phát biểu | Vì sao có vấn đề? | Hướng xử lý |
|---|---|---|
| “Pepper = một chuỗi \`my-app-secret\` hardcode trong source” | Dễ lộ qua repository, image build hoặc cấu hình dùng chung | Sinh khóa ngẫu nhiên đủ mạnh; quản lý trong kho bí mật có phân quyền |
| “Lưu pepper trong cột \`global_settings\` của cùng database” | Lộ database đồng nghĩa lộ luôn pepper, gần như mất lợi ích tách biệt | Tách kho bí mật và quyền truy cập khỏi dữ liệu hash |
| “Dùng cùng một pepper thay salt, không cần salt riêng” | Các bản ghi cùng mật khẩu có thể tạo kết quả giống nhau; dễ tái sử dụng tính toán | Dùng salt ngẫu nhiên riêng cho từng hash **và** pepper nếu cần |
| “HMAC-SHA-256 với pepper đủ thay Argon2id” | Nếu pepper lộ, đối thủ đoán ứng viên với chi phí rất thấp | HMAC chỉ là lớp bổ sung; giữ password KDF có chi phí |
| “Lưu cả raw Argon2id output và HMAC của output” | Đối thủ có thể thử mật khẩu bằng raw output, bỏ qua pepper | Với mẫu post-KDF HMAC, chỉ lưu tag đã bảo vệ và metadata phù hợp |
| “Đổi pepper rồi xác minh mọi hash cũ bằng khóa mới” | Hash cũ bị ràng buộc với khóa cũ nên không khớp | Lưu phiên bản, hỗ trợ xác minh chuyển tiếp, rehash sau khi biết mật khẩu hợp lệ |
| “Quên khóa thì bỏ bước pepper để người dùng đăng nhập” | Hash trước đó không còn cùng thuật toán xác minh; fallback yếu tạo lỗ hổng | Fail closed, khôi phục khóa hoặc quy trình đặt lại mật khẩu |
| “Có pepper nên khỏi cần rate limit” | Máy chủ vẫn là nơi đối thủ gửi yêu cầu thử mật khẩu trực tuyến | Giữ rate limit, MFA, giám sát và xử lý lỗi chung |
| “Có pepper nên có thể lưu plaintext password” | Pepper không hợp thức hóa lưu bí mật có thể đọc được | Chỉ lưu password hash theo chính sách |
| “Pepper tăng thêm 256 bit entropy cho mật khẩu yếu” | Pepper là bí mật hệ thống, không thay đổi phân bố lựa chọn mật khẩu của người dùng | Nói rõ lợi ích theo kịch bản lộ database và giới hạn khi khóa bị lộ |

## 9. Kiểm thử một thiết kế có pepper

| Trường hợp kiểm thử | Kết quả mong đợi |
|---|---|
| Tạo hash hai lần cho cùng mật khẩu, cùng pepper | Salt khác nhau; hai hash thường khác nhau; cả hai xác minh đúng |
| Xác minh đúng mật khẩu với đúng phiên bản pepper | Thành công; sau các bước tài khoản/MFA bắt buộc mới cấp phiên |
| Sai mật khẩu hoặc sai pepper | Không xác minh thành công; không rò chi tiết bí mật qua response |
| Bản ghi có pepper version lạ/hỏng | Bị từ chối an toàn; không fallback sang bỏ pepper |
| Đổi v1 sang v2 khi đăng nhập bằng mật khẩu đúng | Hash và salt mới được tạo với v2; bản ghi cập nhật có điều kiện, đăng nhập tiếp theo vẫn đúng |
| Đăng nhập sai với hash v1 | Không nâng cấp hash; không đổi phiên bản pepper |
| Hai lần đăng nhập/đổi mật khẩu xảy ra đồng thời | Không ghi đè credential mới hơn; xử lý xung đột hợp lệ |
| Tài khoản lâu không đăng nhập sau thời hạn chuyển đổi | Có chính sách yêu cầu đặt lại hoặc hỗ trợ khóa cũ trong thời hạn xác định |
| KMS lỗi, khóa không dùng được, thiếu cấu hình | Không bỏ bước pepper; báo lỗi hệ thống an toàn, kích hoạt cơ chế vận hành |
| Kho database bị sao chép nhưng kho pepper không bị lộ | Bản ghi lưu trữ không chứa pepper hoặc đầu vào trung gian có thể dùng để kiểm tra trực tiếp |
| Kiểm tra log, telemetry, cache và backup | Không có plaintext password, pepper hoặc HMAC trung gian; quyền truy cập và lịch sử thao tác bí mật được kiểm soát |
| Tải đồng thời cao, pepper rotation, cập nhật thư viện | Độ trễ/KDF/KMS trong ngân sách; khả năng đọc bản ghi theo phiên bản được giữ đúng |

Một phép thử bổ sung rất hữu ích là **mô phỏng kẻ tấn công chỉ có bản sao database**: đội kiểm thử cần xác nhận không có cột chứa KDF output chưa bảo vệ, pepper dạng cấu hình sao chép cùng backup hoặc bí mật trong môi trường có quyền tương đương database. Đây là kiểm tra kiến trúc tách biệt dữ liệu, không phải chứng minh toán học rằng pepper không thể bị lộ.

## 10. Tình huống thực hành

### Tình huống 1: Database bị lộ nhưng kho bí mật tách biệt

Một hệ thống lưu hash Argon2id với salt riêng và dùng HMAC tiền xử lý bằng pepper trong KMS. Kẻ tấn công tải được database nhưng không có quyền dùng KMS.

**Đánh giá:** Khi thiếu pepper, đối thủ không thể tự tạo đầu vào HMAC đúng để chạy Argon2id và kiểm tra các phỏng đoán theo cách thông thường. Đây là đúng loại kịch bản mà pepper nhằm giảm rủi ro. Tuy nhiên vẫn phải kiểm tra log, cấu hình và đường truy cập khác, vì nếu pepper đã bị lộ từ nơi khác thì lợi ích sẽ suy giảm.

### Tình huống 2: Pepper và bảng hash nằm trong cùng backup

Nhóm phát triển lưu \`PASSWORD_PEPPER\` trong bảng cấu hình và backup bảng này cùng bảng tài khoản.

**Đánh giá:** Đối thủ có bản backup sẽ có cả hash và pepper. Lợi ích chính của pepper hầu như biến mất. Cần chuyển bí mật sang hệ thống tách biệt, kiểm tra những bản backup cũ đã phát tán và xem xét xoay khóa, nâng cấp hash hoặc đặt lại mật khẩu theo rủi ro.

### Tình huống 3: Cần thay pepper mà người dùng ít đăng nhập

Hệ thống chuyển từ khóa v1 sang v2, nhưng nhiều tài khoản không hoạt động trong nhiều tháng.

**Đánh giá:** Các tài khoản này chưa cung cấp lại mật khẩu để tạo hash bằng v2. Không thể dùng database đơn thuần để tính lại HMAC tiền xử lý. Cần chính sách giữ v1 trong thời gian có kiểm soát, sau đó yêu cầu đặt lại mật khẩu cho nhóm còn dùng v1. Khi v1 thực sự bị lộ, thời gian chuyển tiếp phải do đánh giá sự cố quyết định.

### Tình huống 4: Nhà phát triển chuyển SHA-256 sang HMAC nhưng bỏ password KDF

Một nhóm thiết kế \`stored = HMAC-SHA256(pepper, password)\` và coi đã đủ an toàn.

**Đánh giá:** Khi pepper chưa lộ, giải pháp có thể gây khó khăn cho đối thủ chỉ có database; nhưng khi lộ khóa, HMAC nhanh cho phép thử rất nhiều mật khẩu. Thiết kế cần duy trì Argon2id, scrypt, bcrypt hoặc PBKDF2 với salt và chi phí phù hợp, đồng thời có kế hoạch quản lý/khôi phục pepper. Pepper là lớp bổ sung theo mô hình đe dọa, không phải cách thay thế password hashing.

## 11. Checklist trước khi chọn dùng pepper

- [ ] Đã phân biệt **salt công khai, riêng cho từng hash** với **pepper bí mật, quản lý phía máy chủ**.
- [ ] Đã có mô hình đe dọa cho trường hợp lộ database riêng và trường hợp lộ cả database lẫn khóa pepper.
- [ ] Vẫn sử dụng Argon2id, scrypt, bcrypt hoặc PBKDF2 đúng chuẩn với salt mới và tham số chi phí được benchmark.
- [ ] Chọn mẫu kết hợp pepper được kiểm chứng, không tự nối chuỗi rồi dùng hash nhanh hoặc lưu giá trị trung gian làm vô hiệu pepper.
- [ ] Pepper được sinh ngẫu nhiên, lưu riêng trong KMS/HSM/secret manager với phân quyền, audit và phương án khôi phục.
- [ ] Bản ghi có phiên bản pepper và đủ metadata hash để xác minh, nâng cấp; không lưu khóa hoặc plaintext password.
- [ ] Đã có kế hoạch xoay khóa, hỗ trợ hash cũ có giới hạn, rehash sau xác minh hợp lệ và xử lý tài khoản không hoạt động.
- [ ] Có kế hoạch xử lý mất khóa, lộ khóa hoặc KMS gián đoạn; không fallback sang cơ chế bỏ pepper.
- [ ] Luồng đăng nhập vẫn có rate limit, bảo vệ lỗi và MFA theo chính sách; độ trễ KDF/KMS được đo dưới tải thực.
- [ ] Có bộ kiểm thử xác minh mật khẩu, sai phiên bản, cập nhật đồng thời, chuyển khóa, bảo vệ log và trạng thái tài khoản.

**Kết luận:** Pepper là **bí mật bổ sung của máy chủ** được đưa vào cơ chế xác minh mật khẩu để giảm khả năng dò đoán ngoại tuyến khi chỉ cơ sở dữ liệu bị lộ. Salt giải quyết việc cô lập từng password hash; password KDF tạo chi phí cho mỗi phép thử; pepper thêm sự phụ thuộc vào một bí mật được quản lý tách biệt. Giá trị của pepper chỉ bền vững khi hệ thống bảo vệ, cấp quyền, sao lưu, xoay vòng và phục hồi khóa đúng cách — trong khi vẫn duy trì password hashing chuẩn và kiểm soát đăng nhập an toàn.
