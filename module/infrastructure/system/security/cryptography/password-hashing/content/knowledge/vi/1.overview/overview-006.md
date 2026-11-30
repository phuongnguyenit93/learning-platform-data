# Đầu ra của một thiết kế password hashing đúng

Một hệ thống lưu mật khẩu tốt không dừng ở quyết định “dùng Argon2id”. Kết quả cần có là **một cơ chế lưu và xác minh mật khẩu có thể triển khai, vận hành, kiểm thử và nâng cấp**, với các quyết định kỹ thuật được ghi rõ. Người đánh giá phải trả lời được: nếu cơ sở dữ liệu tài khoản bị đánh cắp, kẻ tấn công sẽ lấy được gì, việc thử đoán mật khẩu ngoại tuyến tốn kém đến đâu, và hệ thống sẽ phản ứng thế nào khi thuật toán hoặc tham số hiện tại cần thay đổi?

Trong module **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**, password hashing là quá trình tạo **giá trị dẫn xuất một chiều, có salt riêng và có chi phí tính toán được kiểm soát** để xác minh mật khẩu về sau. Nó khác mã hóa thông thường: ứng dụng **không giải mã hash để lấy lại mật khẩu gốc**. Mục tiêu là giảm hiệu quả dò đoán mật khẩu, đặc biệt khi đối thủ có bản sao cơ sở dữ liệu. Không có thuật toán nào biến mật khẩu yếu thành mật khẩu mạnh hoặc loại bỏ hoàn toàn nguy cơ dò đoán ngoại tuyến.

## 1. Định nghĩa “thiết kế đúng” theo mối đe dọa

Trước khi chọn thuật toán, phải xác định đối thủ có thể truy cập những gì và loại kiểm soát nào thực sự có tác dụng.

| Tình huống | Rủi ro cốt lõi | Đầu ra thiết kế cần thể hiện |
|---|---|---|
| Lộ bảng tài khoản chứa password hash | Đối thủ thử hàng loạt mật khẩu trên máy của họ, không qua máy chủ đăng nhập | Thuật toán password hashing chuyên dụng; salt ngẫu nhiên, duy nhất theo mỗi lần hash; chi phí tính toán đủ cao so với môi trường triển khai |
| Dò đoán trực tuyến qua API đăng nhập | Đối thủ gửi nhiều yêu cầu xác minh vào hệ thống | Giới hạn tốc độ, phát hiện bất thường, phản hồi lỗi phù hợp, MFA khi có thể |
| Lộ mã nguồn hoặc cấu hình ứng dụng | Tham số và luồng xử lý bị biết đến | An toàn không dựa vào việc giấu thuật toán, salt hoặc tham số |
| Lộ cả dữ liệu và bí mật phía ứng dụng | Password hash và, nếu dùng, pepper có thể bị lộ | Mô hình quyền truy cập, quản lý bí mật, kế hoạch ứng phó; không hứa rằng pepper bảo vệ được mọi tình huống |
| Bị gửi nhiều yêu cầu hash tốn bộ nhớ | Máy chủ cạn CPU/RAM, ảnh hưởng người dùng hợp lệ | Giới hạn đồng thời, kiểm soát đầu vào, đo tải và ngưỡng tài nguyên |

**Salt** giải quyết việc tái sử dụng kết quả tính toán giữa nhiều tài khoản và làm cho cùng một mật khẩu thường tạo hash khác nhau. Salt **không cần bí mật**; nó được lưu cùng hash. **Chi phí tính toán** làm mỗi phép thử đoán tốn thời gian, CPU hoặc bộ nhớ. **Rate limiting** hỗ trợ chống đoán trực tuyến, nhưng không hạn chế được kẻ tấn công đã tải hash về máy riêng. **MFA** giảm tác động của mật khẩu bị đoán hoặc lộ, nhưng không thay thế cách lưu mật khẩu an toàn.

## 2. Các hiện vật phải bàn giao

Một bản thiết kế có thể được review bằng các hiện vật cụ thể sau:

| Hiện vật | Nội dung bắt buộc | Câu hỏi kiểm chứng |
|---|---|---|
| Mô hình đe dọa | Dữ liệu cần bảo vệ, đường lộ dữ liệu, tấn công ngoại tuyến/trực tuyến và giới hạn của biện pháp phòng thủ | Đã tách rõ nguy cơ lộ database khỏi đoán mật khẩu qua API chưa? |
| Chính sách hash | Thuật toán, định dạng, phiên bản, kích thước salt, tham số chi phí, tiêu chí điều chỉnh và cách chọn thư viện | Có thể tái tạo cấu hình và giải thích vì sao chọn nó không? |
| Hợp đồng lưu trữ | Trường dữ liệu, ví dụ hash đã mã hóa, cách lưu phiên bản/tham số, quy tắc không lưu mật khẩu gốc | Đọc một bản ghi có biết cách xác minh bằng cơ chế tương ứng không? |
| Luồng nghiệp vụ | Đăng ký, đăng nhập, đổi mật khẩu, đặt lại mật khẩu, xử lý lỗi và phiên đăng nhập | Mọi nơi nhận mật khẩu đều dùng chính sách thống nhất chưa? |
| Kế hoạch nâng cấp | Phát hiện hash cũ, xác minh tương thích, rehash, xử lý tài khoản ít hoạt động, rollback và khôi phục | Đổi thuật toán hoặc tăng chi phí có cần biết mật khẩu gốc không? |
| Kế hoạch vận hành | Benchmark, giới hạn tài nguyên, quan sát lỗi/độ trễ, quản lý bí mật, phản ứng sự cố | Hệ thống có chịu được tải đăng nhập cao mà vẫn bảo đảm an toàn không? |
| Bằng chứng kiểm thử | Trường hợp đúng/sai, salt, hash cũ, đầu vào hỏng, cạnh tranh cập nhật, lộ thông tin và kiểm thử tải | Các yêu cầu bảo mật có được chứng minh bằng phép thử lặp lại được không? |

Các hiện vật này có thể nằm trong một tài liệu thiết kế, cấu hình ứng dụng, mã nguồn và bộ kiểm thử. Điều quan trọng là **chúng tồn tại, nhất quán và có người chịu trách nhiệm**, thay vì chỉ có một sơ đồ khái niệm.

## 3. Chính sách thuật toán và tham số rõ ràng

### 3.1. Chọn đúng họ thuật toán

| Lựa chọn | Vai trò phù hợp | Điều cần ghi trong thiết kế |
|---|---|---|
| **Argon2id** | Ưu tiên cho hệ thống mới khi nền tảng và thư viện cho phép; kết hợp chi phí bộ nhớ và thời gian | Tham số bộ nhớ, số lượt tính, mức song song, độ dài salt/hash; kiểm tra sức chịu tải |
| **scrypt** | Phương án có tính chất sử dụng nhiều bộ nhớ khi Argon2id chưa khả dụng | Các tham số chi phí và giới hạn bộ nhớ; khả năng tương thích thư viện |
| **bcrypt** | Thường gặp ở hệ thống hiện hữu; có thể duy trì/xác minh trong quá trình chuyển đổi | Cost factor, phiên bản, xử lý giới hạn đầu vào **72 byte** của nhiều triển khai; tuyệt đối không âm thầm cắt mật khẩu |
| **PBKDF2-HMAC** | Phù hợp trong một số ràng buộc nền tảng hoặc yêu cầu tuân thủ đã xác định | Hàm HMAC, số vòng lặp, độ dài đầu ra, yêu cầu kiểm định và kế hoạch rà soát tham số |

MD5, SHA-1 hoặc SHA-256 tính trực tiếp trên mật khẩu, kể cả dạng ghép thêm một salt đơn giản, **không phải** phương án lưu mật khẩu phù hợp: chúng được thiết kế để tính nhanh. Mã hóa có thể giải mã bằng khóa cũng không thay thế password hashing. Không tự kết hợp nhiều hàm mật mã theo một công thức riêng khi thư viện password hashing được kiểm chứng đã giải quyết bài toán.

Không tồn tại một bộ tham số tối ưu cho tất cả máy chủ. Chính sách phải ghi **giá trị đang triển khai**, **mức tối thiểu được chấp nhận**, **thời điểm xem xét lại**, và **ngân sách độ trễ/tài nguyên** được đo trên phần cứng thật. Ví dụ cấu hình minh họa cho Argon2id:

~~~text
algorithm       = argon2id
memory_cost     = 65536 KiB   # 64 MiB cho một lần tính
time_cost       = 3           # số lượt tính
parallelism     = 1
salt_length     = 16 bytes
hash_length     = 32 bytes
~~~

**Đây là ví dụ cấu hình, không phải mức bắt buộc dùng nguyên xi.** Chi phí phải được đối chiếu với khuyến nghị bảo mật hiện hành của tổ chức, thư viện sử dụng, benchmark và số yêu cầu đồng thời. Cần kiểm tra cả lúc đăng ký, đăng nhập, đổi/đặt lại mật khẩu và những lần rehash.

### 3.2. Định dạng bản ghi có thể tự mô tả

Ví dụ chuỗi theo kiểu PHC (Password Hashing Competition) cho Argon2id:

~~~text
$argon2id$v=19$m=65536,t=3,p=1$<salt_base64>$<hash_base64>
~~~

Trong ví dụ này, các phần đặt trong dấu ngoặc nhọn là ký hiệu mô tả, **không phải một hash thật**. Chuỗi cho biết thuật toán, phiên bản, tham số, salt và giá trị dẫn xuất. Salt do bộ tạo số ngẫu nhiên an toàn của thư viện tạo riêng cho **mỗi lần tạo hash**, kể cả khi người dùng đổi sang một mật khẩu giống hệt mật khẩu cũ. Hai tài khoản dùng cùng một mật khẩu vì thế thường vẫn có chuỗi hash khác nhau.

Ví dụ hợp đồng dữ liệu tối thiểu:

~~~sql
CREATE TABLE account_credential (
    account_id          UUID PRIMARY KEY,
    password_hash       TEXT NOT NULL,
    password_changed_at TIMESTAMP NOT NULL
);
~~~

- Trường **password_hash** chứa toàn bộ chuỗi do thư viện xuất ra; kiểu lưu trữ phải đủ dài cho thuật toán hiện tại **và phiên bản tương lai**. Không cần tách salt nếu định dạng đã chứa salt.
- Không có trường plaintext password, mật khẩu “có thể khôi phục”, hoặc bản sao mật khẩu trong log, hàng đợi, analytics, crash report, backup nghiệp vụ.
- Không lưu **pepper** trong cùng bảng. Pepper là bí mật dùng chung ở phía ứng dụng (nếu chính sách chọn áp dụng); cần quản lý trong hệ thống lưu bí mật có kiểm soát truy cập, kế hoạch xoay vòng và khôi phục riêng. Pepper chỉ là lớp phòng thủ bổ sung, không thay thế salt hay thuật toán chuyên dụng.
- Nếu hệ thống cần hỗ trợ nhiều định dạng cũ, cách nhận diện phiên bản phải rõ ràng và có danh sách thuật toán được phép. Dữ liệu từ database vẫn phải được kiểm tra cấu trúc và giới hạn tham số trước khi đưa vào bộ xác minh để tránh bản ghi lỗi hoặc tham số bị sửa gây tiêu thụ tài nguyên quá mức.

Chính sách xử lý chuỗi mật khẩu cũng phải nhất quán: xác định cách mã hóa Unicode (thường là UTF-8), có chuẩn hóa Unicode hay không, giới hạn kích thước đầu vào hợp lý để chống lạm dụng tài nguyên, và cách hướng dẫn người dùng. **Không tự động trim, chuyển chữ hoa thành chữ thường, hay cắt bớt mật khẩu** ở một luồng nhưng giữ nguyên ở luồng khác. Thay đổi quy tắc chuẩn hóa về sau có thể khiến mật khẩu cũ không xác minh được.

## 4. Luồng đăng ký và xác minh có thể triển khai

### 4.1. Đăng ký hoặc đặt mật khẩu mới

1. Tiếp nhận mật khẩu qua kết nối bảo mật và kiểm tra chính sách mật khẩu, bao gồm các mật khẩu đã lộ nếu dịch vụ có khả năng kiểm tra phù hợp.
2. Chuyển mật khẩu thành byte theo quy tắc mã hóa đã định; không thay đổi nội dung một cách ngầm định.
3. Gọi **API hash mật khẩu của thư viện**, để thư viện sinh salt ngẫu nhiên an toàn và tính hash với tham số đã phê duyệt.
4. Chỉ lưu chuỗi hash và metadata cần thiết; không ghi plaintext vào bản ghi, log hoặc thông điệp sự kiện.
5. Mật khẩu sau khi thay đổi cần làm hết hiệu lực những phiên/đường xác thực cũ theo chính sách tài khoản, đồng thời gửi thông báo bảo mật thích hợp.

### 4.2. Đăng nhập và xác minh

~~~mermaid
sequenceDiagram
    actor U as Người dùng
    participant API as API đăng nhập
    participant DB as Kho tài khoản
    participant H as Thư viện hash
    participant MFA as Bước xác thực bổ sung

    U->>API: Gửi định danh và mật khẩu qua TLS
    API->>API: Kiểm soát tốc độ và trạng thái yêu cầu
    API->>DB: Tìm bản ghi thông tin xác thực
    DB-->>API: Hash đã lưu hoặc không có tài khoản
    API->>H: Xác minh mật khẩu với hash phù hợp
    H-->>API: Kết quả hợp lệ/không hợp lệ
    alt Sai thông tin xác thực
        API-->>U: Phản hồi lỗi chung
    else Đúng thông tin xác thực
        API->>API: Đánh giá cần rehash, cập nhật có điều kiện
        API->>MFA: Thực hiện MFA nếu chính sách yêu cầu
        MFA-->>API: Kết quả
        API-->>U: Phiên hợp lệ sau khi hoàn tất kiểm tra
    end
~~~

Mã giả sau minh họa **hợp đồng hành vi**, không đại diện cho tên API của thư viện cụ thể:

~~~text
function register(account, rawPassword):
    enforcePasswordPolicy(rawPassword)
    passwordBytes = encodeAccordingToPolicy(rawPassword)
    encodedHash = passwordHasher.hash(passwordBytes, currentPolicy)
        # Thư viện tự sinh salt ngẫu nhiên cho mỗi hash.
    store(account.id, encodedHash)

function login(identifier, rawPassword, requestContext):
    enforceRateLimits(identifier, requestContext)
    account = findAccount(identifier)
    storedHash = account.passwordHash if account exists else fixedDummyHash
    passwordBytes = encodeAccordingToPolicy(rawPassword)

    valid = verifySafely(storedHash, passwordBytes)
        # verifySafely bắt lỗi định dạng/hệ mật mã theo chính sách,
        # không tự viết phép so sánh digest.
    if account does not exist or valid is false:
        recordFailedAttemptWithoutPassword()
        return genericAuthenticationFailure()

    if passwordHasher.needsRehash(account.passwordHash, currentPolicy):
        newHash = passwordHasher.hash(passwordBytes, currentPolicy)
        updateHashIfUnchanged(account.id, account.passwordHash, newHash)

    enforceAccountStateAndRequiredMFA(account)
    return createAuthorizedSession()
~~~

Các điểm quan trọng khi hiện thực:

- **Xác minh bằng thư viện đúng chuẩn:** thư viện đọc salt/tham số từ chuỗi đã lưu, tính lại kết quả và thực hiện phép so sánh an toàn. Không tự viết phép so sánh bằng chuỗi hoặc cố tình “giải mã hash”.
- **Phản hồi lỗi chung:** không tiết lộ trực tiếp tài khoản có tồn tại hay mật khẩu sai. Với tài khoản không tồn tại, có thể dùng một hash giả cố định có chi phí tương đương để giảm chênh lệch thời gian; vẫn phải kiểm tra rò rỉ qua HTTP status, thông báo, số lần thử và các nhánh xử lý khác. Không thể hứa thời gian phản hồi tuyệt đối bằng nhau.
- **Giới hạn thử đoán:** phối hợp mức giới hạn theo tài khoản, nguồn yêu cầu và dấu hiệu rủi ro; có cơ chế tránh khóa tài khoản hàng loạt do kẻ tấn công cố tình kích hoạt.
- **MFA và cấp phiên:** chỉ phát hành phiên có đầy đủ quyền **sau khi** mọi bước xác thực bắt buộc thành công. Kết quả “đúng mật khẩu” chưa tự động đồng nghĩa “đăng nhập hoàn tất”.
- **Lỗi định dạng và lỗi hệ thống:** không diễn giải hash lỗi thành tài khoản hợp lệ, không ghi hash hoặc mật khẩu vào log, và không làm rò rỉ thông tin qua thông báo lỗi chi tiết cho người dùng.
- **Đường cập nhật cạnh tranh:** khi rehash trong lúc đăng nhập, cập nhật có điều kiện dựa trên hash cũ hoặc phiên bản bản ghi để tránh ghi đè mật khẩu vừa được thay đổi ở yêu cầu khác.

Luồng đổi mật khẩu phải xác minh danh tính hiện tại theo chính sách, kiểm tra mật khẩu mới, rồi tạo **hash mới với salt mới**. Luồng đặt lại mật khẩu phải dùng token khôi phục ngắn hạn, ngẫu nhiên, có giới hạn sử dụng và xử lý bảo mật riêng; token khôi phục **không phải** bản sao mật khẩu và không nên được lưu dưới dạng plaintext. Cả hai luồng đều cần xem xét thu hồi phiên và thông báo cho chủ tài khoản.

## 5. Kế hoạch tiến hóa thuật toán và chi phí

Thiết kế đúng không khóa ứng dụng vĩnh viễn vào một cấu hình. Kết quả phải cho phép **xác minh hash cũ trong giai đoạn chuyển đổi** và tạo **hash mới** với chính sách hiện tại.

1. Định nghĩa chính sách mới: thuật toán, phiên bản, chi phí và các điều kiện vận hành. Benchmark và triển khai từng bước khi có thay đổi lớn về tải.
2. Khi đăng nhập, xác minh hash hiện có bằng nhánh tương ứng với định dạng được phép; **chỉ khi mật khẩu đúng**, đánh giá hash có cần nâng cấp hay không.
3. Nếu cần, tính hash mới từ mật khẩu vừa được người dùng nhập, với salt mới và cấu hình mới; cập nhật có điều kiện để không ghi đè thay đổi đồng thời.
4. Theo dõi tỷ lệ hash cũ còn lại **dưới dạng số liệu tổng hợp**. Tài khoản không đăng nhập sẽ không tự được rehash: cần chính sách chuyển tiếp, yêu cầu đặt lại mật khẩu khi thích hợp hoặc thời hạn ngừng xác minh loại cũ.
5. Sau khi chuyển đổi an toàn, giới hạn hoặc loại bỏ nhánh hash cũ. Không tự động hạ cấp một hash mới xuống thuật toán yếu hơn chỉ để giải quyết lỗi tương thích.

Ví dụ, bảng có hash bcrypt cũ và hash Argon2id mới có thể cùng tồn tại. Bộ xác minh đọc định dạng đã lưu, chọn đúng thuật toán từ danh sách được chấp thuận, rồi tạo lại hash Argon2id sau lần đăng nhập bcrypt thành công. Không thể biến chuỗi bcrypt thành chuỗi Argon2id bằng cách “hash tiếp hash cũ”: cần mật khẩu gốc được nhập hợp lệ hoặc quy trình đặt lại mật khẩu.

Nếu dùng pepper, **xoay pepper khó hơn thay đổi salt** vì thông thường không có mật khẩu gốc để tạo lại hash cho toàn bộ tài khoản. Thiết kế phải nêu cách xử lý các phiên bản pepper, giới hạn thời gian giữ bí mật cũ và trường hợp buộc người dùng đặt lại mật khẩu. Khi nghi bị lộ cơ sở dữ liệu, cần đánh giá phạm vi ảnh hưởng và quy trình ứng phó; tăng chi phí hash về sau không thu hồi được bản sao hash đã bị đánh cắp.

## 6. Điều kiện vận hành và đo lường

Một hàm hash cố tình tốn tài nguyên cũng có thể khiến dịch vụ hết tài nguyên nếu không có ngân sách tải. Với ví dụ Argon2id dùng 64 MiB cho một phép tính, **20 phép hash đồng thời có thể cần khoảng 1,25 GiB bộ nhớ chỉ cho phần chi phí được cấu hình**, chưa kể bộ nhớ ứng dụng, runtime, kết nối và các tác vụ khác. Cần đo con số thực tế trên hệ thống mục tiêu.

Thiết kế vận hành nên xác định:

- **Benchmark đúng đường xử lý:** độ trễ trung vị và phân vị cao của đăng ký/đăng nhập, CPU/RAM đỉnh, số phép hash đồng thời, mức tải thường ngày và tải cao điểm.
- **Giới hạn tài nguyên:** số phép hash được thực thi đồng thời trên mỗi instance, hàng đợi có giới hạn, timeout hợp lý và bảo vệ trước yêu cầu tràn vào. Kiểm soát đầu vào bất thường và tham số hash lấy từ dữ liệu lưu trữ.
- **Chính sách điều chỉnh:** khi hạ tầng mạnh lên, cân nhắc tăng chi phí để chống dò đoán ngoại tuyến; khi tăng instance hoặc đổi vùng triển khai phải benchmark lại.
- **Theo dõi an toàn:** số lần xác minh thất bại, rate limit được kích hoạt, lỗi thư viện hash, độ trễ, mức sử dụng tài nguyên, tỷ lệ hash cần nâng cấp. Metric và log không chứa mật khẩu, token, pepper, salt hoặc nguyên chuỗi password hash.
- **Quản lý truy cập:** giới hạn ai được đọc bảng hash và bản sao lưu; phân quyền ứng dụng, bảo vệ secret, đặt chính sách lưu trữ và xóa dữ liệu phù hợp.

Không cần công bố công khai tham số riêng của từng máy chủ cho người dùng cuối, nhưng **không dựa vào tính bí mật của thuật toán/tham số để có an toàn**. Đội vận hành phải biết cấu hình thực tế để audit, phản ứng sự cố và nâng cấp.

## 7. Bằng chứng nghiệm thu: thử gì, kết quả nào được coi là đạt?

| Phép thử | Kết quả mong đợi |
|---|---|
| Hai tài khoản có cùng mật khẩu; hoặc một tài khoản tạo hash hai lần | Hai chuỗi hash khác nhau nhờ salt mới, và cả hai đều xác minh đúng với mật khẩu tương ứng |
| Nhập mật khẩu đúng và sai | Mật khẩu đúng được thư viện xác minh; mật khẩu sai bị từ chối, không sinh phiên đăng nhập hợp lệ |
| Bản ghi có tham số, phiên bản hoặc salt sai định dạng | Xử lý thất bại an toàn, ghi sự kiện phù hợp, không crash vô kiểm soát hoặc tự tin xác thực thành công |
| Tài khoản không tồn tại so với mật khẩu sai | Phản hồi ra ngoài không dễ phân biệt bằng thông điệp, mã lỗi, trạng thái endpoint hoặc thời gian xử lý |
| Đăng nhập bằng hash cũ hợp lệ | Xác minh thành công và nâng cấp sang hash theo chính sách mới; đăng nhập tiếp theo vẫn hoạt động |
| Cập nhật mật khẩu cùng lúc với rehash | Không ghi đè hash mới hơn; cập nhật có điều kiện phát hiện xung đột |
| Đổi mật khẩu/đặt lại mật khẩu | Hash và salt mới được tạo, quyền của phiên cũ được xử lý đúng, token khôi phục không tái sử dụng được |
| Dò đoán hàng loạt, tải hash đồng thời cao | Rate limit và giới hạn tài nguyên có tác dụng; độ trễ, tài nguyên và tỷ lệ lỗi nằm trong ngưỡng chấp nhận đã công bố |
| Kiểm tra log, telemetry, queue và dữ liệu backup | Không có plaintext password hoặc pepper; quyền truy cập hash và bản sao lưu được giới hạn |
| Quy trình MFA áp dụng cho tài khoản | Không cấp phiên đầy đủ chỉ vì bước xác minh mật khẩu đã thành công |

Ngoài kiểm thử hành vi, cần review dependency của thư viện mật mã: nguồn phát hành, cập nhật bảo mật, cách xử lý salt/ngẫu nhiên, API xác minh, hỗ trợ phiên bản và quá trình nâng cấp. Kiểm thử không chứng minh rằng mật khẩu không thể bị đoán; nó chứng minh các kiểm soát được cài đúng theo mô hình rủi ro đã chấp nhận.

## 8. Ví dụ đánh giá một bản thiết kế thực tế

Giả sử một ứng dụng chuẩn bị ra mắt đề xuất: “Lưu SHA-256 của mật khẩu cùng một salt cố định; khi đăng nhập so sánh hai chuỗi; thêm CAPTCHA nếu nhập sai ba lần.” Đề xuất này **chưa đạt** vì SHA-256 vẫn quá nhanh cho dò đoán ngoại tuyến, salt cố định không cô lập từng hash, phép so sánh tự viết khó bảo đảm an toàn và CAPTCHA không bảo vệ được hash đã bị đánh cắp.

Bản thiết kế sửa lại cần có: lựa chọn Argon2id (hoặc lựa chọn khác có lý do), salt riêng được thư viện tạo, định dạng hash tự mô tả, API xác minh chuẩn, kiểm soát giới hạn thử trực tuyến, quy trình nâng cấp và kết quả benchmark. Đề xuất chỉ có tên thuật toán nhưng thiếu tham số, cách xử lý hash cũ và các điều kiện nghiệm thu **vẫn chưa đủ để đưa vào vận hành**.

### Checklist để kết thúc review thiết kế

- [ ] Có mô hình đe dọa nêu rõ dò đoán ngoại tuyến sau khi lộ database và dò đoán trực tuyến qua API.
- [ ] Thuật toán chuyên dụng, cấu hình chi phí, thư viện, tiêu chí benchmark và lịch đánh giá lại đã được ghi rõ.
- [ ] Salt ngẫu nhiên riêng cho từng hash; định dạng lưu trữ chứa đủ dữ liệu để xác minh và nâng cấp.
- [ ] Không lưu hay ghi log plaintext password; nếu dùng pepper thì có cơ chế quản lý và xoay vòng bí mật.
- [ ] Các luồng tạo, xác minh, đổi và đặt lại mật khẩu nhất quán; không có cắt bớt hay chuẩn hóa mật khẩu âm thầm.
- [ ] Có xử lý lỗi xác minh, hạn chế lộ sự tồn tại tài khoản, giới hạn thử đoán, MFA và quy tắc cấp phiên.
- [ ] Có cách đọc hash cũ, rehash sau xác minh hợp lệ, xử lý tài khoản không hoạt động và tránh ghi đè đồng thời.
- [ ] Đã đo tải, giới hạn tài nguyên, thiết kế quan sát an toàn, kiểm thử chức năng và sự cố.

**Kết luận:** Đầu ra của một thiết kế password hashing đúng là **một hợp đồng bảo mật có thể kiểm chứng** giữa dữ liệu được lưu, mã ứng dụng, quy trình xác thực và vận hành. Argon2id, bcrypt, scrypt hay PBKDF2 chỉ là một phần của hợp đồng đó. Nếu nhóm triển khai có thể chỉ ra hash được tạo và xác minh thế nào, chi phí được chọn và đo ra sao, dữ liệu lộ có ý nghĩa gì, cách xử lý thử đoán và cách nâng cấp trong tương lai, thiết kế mới đủ cụ thể để kiểm tra và chịu trách nhiệm.
