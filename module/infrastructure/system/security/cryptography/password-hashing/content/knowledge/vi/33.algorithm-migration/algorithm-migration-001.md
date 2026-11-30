# Vì sao cần migrate thuật toán password hashing?

## 1. Vấn đề cốt lõi: password hash an toàn hôm nay có thể không đủ an toàn ngày mai

Trong chương **Migration thuật toán**, chủ đề **“Vì sao cần migrate”** giải thích lý do một hệ thống phải **di chuyển từ thuật toán, cấu hình hoặc định dạng lưu mật khẩu cũ sang cơ chế phù hợp hơn**. Không chỉ vì có thuật toán mới xuất hiện, mà vì **mô hình đe dọa, sức mạnh phần cứng, khối lượng tài khoản, yêu cầu tuân thủ và kiến trúc triển khai đều thay đổi**.

Module **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING** giúp người học nắm cách lưu và xác minh mật khẩu an toàn trước nguy cơ dò đoán ngoại tuyến; phân biệt password hashing với mã hóa thông thường; so sánh **Argon2id, bcrypt, scrypt, PBKDF2**; sử dụng salt, điều chỉnh chi phí tính toán, nâng cấp hash và bảo vệ luồng đăng nhập. Migration là cầu nối giữa kiến thức mật mã đó và **vòng đời hệ thống thật**, nơi một database có thể chứa các verifier được tạo ở nhiều năm và nhiều phiên bản ứng dụng khác nhau.

Ví dụ, một công ty bắt đầu lưu `MD5(password)` nhiều năm trước. Sau đó đội phát triển chuyển sang bcrypt, rồi muốn dùng Argon2id. Nếu chỉ đổi một dòng code “hash mật khẩu mới bằng Argon2id”, thì tài khoản đăng ký trước đó vẫn có thể mang MD5 hoặc bcrypt cost thấp trong nhiều năm. Một bản dump DB trong tương lai sẽ bị đối thủ tấn công vào **các bản ghi yếu nhất**.

**Ý chính:** không thể đánh giá hệ thống bằng việc *thuật toán mới nhất đã được bật ở màn hình đăng ký*; phải đánh giá **mọi password verifier còn hoạt động trong kho dữ liệu** và cách hệ thống xác minh chúng.

### Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt migration thuật toán, nâng work factor, thay định dạng credential và thay secret phía server.
2. Giải thích vì sao sức mạnh phần cứng và kỹ thuật dò từ điển làm thay đổi mức bảo vệ của một KDF.
3. Xác định nguy cơ của MD5, SHA-1, SHA-256 thuần, hash không salt và profile KDF quá rẻ.
4. So sánh ưu/nhược của Argon2id, bcrypt, scrypt và PBKDF2 trong quyết định di trú.
5. Nhận biết dấu hiệu cần migrate khẩn cấp, theo kế hoạch hoặc theo yêu cầu tổ chức.
6. Hiểu vì sao **không thể rehash mật khẩu của mọi tài khoản chỉ từ password hash cũ**.
7. Trình bày chiến lược **verify-then-rehash**, đặt lại mật khẩu có kiểm soát và xử lý tài khoản không hoạt động.
8. Thiết kế kho credential có **version, scheme, salt và cost** đủ để tồn tại nhiều cấu hình trong giai đoạn chuyển đổi.
9. Đánh giá rủi ro về downgrade, race condition, DoS KDF, rollback và sự cố lộ dữ liệu.
10. Xây dựng roadmap, KPI và tiêu chí hoàn tất migration thay vì chỉ đổi thư viện.

## 2. “Migration” cụ thể là di chuyển điều gì?

Trong password hashing, *algorithm migration* thường chỉ sự thay đổi **cách tạo và xác minh password verifier**. Thực tế có nhiều kiểu thay đổi liên quan nhưng không đồng nghĩa.

| Kiểu thay đổi | Ví dụ | Vì sao cần? |
|---|---|---|
| **Đổi thuật toán** | MD5/SHA-1 thuần → Argon2id; bcrypt → Argon2id | Thuật toán cũ không phù hợp threat model hoặc chính sách |
| **Nâng tham số chi phí** | bcrypt cost cũ → cost mới; Argon2id tăng memory/time | Phần cứng đối thủ và năng lực server thay đổi |
| **Nâng cách dùng salt** | Hash không salt hoặc salt dùng chung → salt ngẫu nhiên riêng | Chống chia sẻ kết quả hash, bảng tra cứu và tối ưu đoán hàng loạt |
| **Đổi định dạng verifier** | Cột digest hex không metadata → encoded hash có scheme/version/cost/salt | Xác minh đúng từng bản ghi và nâng cấp từng bước |
| **Đổi phiên bản/biến thể KDF** | Profile Argon2id/PRF PBKDF2 theo chính sách mới | Khắc phục profile lỗi thời hoặc đáp ứng tương thích |
| **Thay đổi pepper/key phía server** | Pepper key ID cũ → key ID mới | Key rotation, thay trust boundary hoặc ứng phó sự cố |
| **Đóng đường password** | Password+MFA → passkey-only cho account đủ điều kiện | Giảm phụ thuộc shared secret, nhưng cần xử lý recovery/fallback |

**Migration không nhất thiết đồng nghĩa phải thay thuật toán.** Một hệ thống đang dùng Argon2id đúng chuẩn nhưng work factor quá thấp hoặc sai giới hạn concurrency vẫn cần **nâng profile**. Ngược lại, một ứng dụng bị ép đổi thư viện vì ngừng hỗ trợ runtime có thể phải migrate vì vận hành, dù thuật toán cũ chưa có lỗ hổng trực tiếp.

### 2.1. Mục tiêu cuối cùng là chính sách xác minh nhất quán

Sau khi hoàn tất quá trình, các credential còn được phép đăng nhập cần đáp ứng **profile bảo mật hiện hành**, ví dụ: KDF được phê duyệt, salt riêng, cost được benchmark, metadata đọc được, xử lý đầu vào nhất quán và có phương án nâng cấp tiếp.

Không nên lấy việc xóa import `md5` khỏi mã nguồn làm bằng chứng đã hoàn tất. Có thể còn account legacy, API mobile cũ, dịch vụ SSO riêng, verifier trong database phụ hoặc worker chưa được nâng cấp.

### 2.2. Hash, mã hóa và chuyển đổi không phải một

**Password hashing** là phép dẫn xuất một chiều có chi phí. Hệ thống xác minh bằng cách dẫn xuất/verifier tương ứng trên password ứng viên; không giải mã stored hash để có password gốc.

**Mã hóa** có khóa giải mã. Nếu hệ thống từng lưu password bằng mã hóa đối xứng để có thể giải mã, cần xử lý đó là một kiến trúc rủi ro riêng và đánh giá cả khóa giải mã, dữ liệu đã lộ, khả năng xóa plaintext/decrypted copies. Không đề xuất “đổi từ MD5 sang AES” như một cách lưu password chuẩn.

**Migration đúng** tạo password verifier mới từ **password gốc được người dùng cung cấp một cách hợp lệ trong thời điểm xác thực hoặc thiết lập mới**. Nó không thể lấy password gốc bằng cách áp dụng thêm một hàm băm lên digest cũ.

## 3. Động lực quan trọng nhất: tấn công đoán mật khẩu ngoại tuyến

### 3.1. Khi database credential bị sao chép

Giả sử đối thủ lấy được một bản dump có `user_id`, stored hash, salt và cost. Không cần kết nối với endpoint login, họ có thể:

1. Chọn từ điển các mật khẩu phổ biến hoặc những mẫu có xác suất cao.
2. Chạy cùng phép băm/KDF với salt/cost của một bản ghi.
3. So sánh kết quả tính được với stored verifier.
4. Lặp cho tới khi đoán trúng hoặc hết ngân sách.

```mermaid
flowchart TD
    A["Đối thủ lấy bản dump credential"]
    B["Đọc scheme/salt/cost cho từng bản ghi"]
    C["Sinh password candidates từ từ điển/mẫu"]
    D["Chạy hash hoặc password KDF"]
    E{"Kết quả khớp stored verifier?"}
    F["Biết password gốc của bản ghi"]
    G["Tiếp tục đoán hoặc bỏ cuộc"]
    A --> B --> C --> D --> E
    E -- "Có" --> F
    E -- "Không" --> G --> C
```

Không có rate limiting của API đăng nhập trong luồng đoán này. Vì thế **password KDF cần làm mỗi lần thử tốn tài nguyên**, ngay cả khi đối thủ đã biết salt và thông số.

### 3.2. Vì sao phần cứng thay đổi khiến cost cũ lạc hậu?

Một cấu hình từng tốn nhiều tài nguyên trên máy chủ ở năm triển khai có thể rẻ hơn khi:

- GPU/ASIC hoặc phần cứng chuyên dụng cải thiện throughput.
- Đối thủ có cloud compute rẻ hơn hoặc hạ tầng tự xây.
- Phần mềm cracking và từ điển có thứ tự ưu tiên tốt hơn.
- Nhiều bản ghi cùng scheme cho phép khai thác tối ưu theo lô.
- Một nguồn lộ khác tiết lộ mẫu/password phổ biến của đúng nhóm người dùng.

**Work factor không phải hằng số vĩnh viễn.** Cần theo dõi khuyến nghị thuật toán, benchmark trên phần cứng triển khai và threat model. Đặc biệt, KDF nhanh thuần túy như MD5/SHA-1/SHA-256 không trở thành password KDF an toàn chỉ vì server chạy trên phần cứng cũ.

### 3.3. Password yếu vẫn nguy hiểm dù dùng KDF mạnh

Argon2id hoặc scrypt nâng chi phí mỗi phép thử, nhưng nếu người dùng chọn `123456` hoặc chuỗi nằm trong danh sách bị lộ, đối thủ có thể cần rất ít ứng viên để đoán trúng.

Do đó migration thường cần đi cùng **breached-password screening khi tạo password mới**, hỗ trợ passphrase/password manager, MFA hoặc passkey. Không nên tuyên bố chỉ đổi từ bcrypt sang Argon2id là loại bỏ credential stuffing hoặc phishing.

### 3.4. Salt và chi phí có vai trò khác nhau

- **Salt ngẫu nhiên riêng** khiến hai tài khoản dùng cùng password thường có stored hash khác nhau, giảm khả năng chia sẻ kết quả tính trước cho tất cả tài khoản.
- **KDF cost** khiến một lần đoán cần CPU/RAM tương ứng.
- **Password entropy** quyết định mức khó đoán theo phân bố lựa chọn password.
- **Pepper nếu có** thêm secret phía server với mô hình quản lý khóa riêng.
- **MFA/passkey** giới hạn khả năng chỉ dùng một password đoán trúng để truy cập.

Không đánh đồng “salt dài” với “KDF chậm”. Một hệ thống chỉ lưu `SHA256(salt || password)` có salt riêng vẫn dễ bị đoán ngoại tuyến nhanh nếu password yếu.

## 4. Legacy algorithms: vì sao không thể giữ mãi?

### 4.1. MD5, SHA-1 và SHA-256 thuần không phải password KDF

MD5 và SHA-1 là các hash function thế hệ cũ có vấn đề về tính an toàn cho những mục đích mật mã nhất định. Nhưng lý do trực tiếp chúng **không phù hợp để lưu password** là: chúng **tính quá nhanh và không có cơ chế work factor memory-hard tương xứng**. Tương tự, **SHA-256 thuần không salt** hoặc có salt nhưng chỉ chạy một lần cũng không phải phương án password hashing thích hợp.

```text
# MẪU THIẾT KẾ YẾU — KHÔNG DÙNG CHO PASSWORD MỚI
stored_password = MD5(password)
stored_password = SHA1(password)
stored_password = SHA256(password)
stored_password = SHA256(salt || password)  # salt giúp, nhưng vẫn quá nhanh
```

**Không cần tìm collision MD5/SHA-1 để đoán password.** Đối thủ thường chạy từ điển và kiểm tra candidate hash trực tiếp. Dù thay SHA-1 bằng SHA-256, nếu vẫn băm một vòng nhanh, bài toán dò đoán password entropy thấp **chưa được giải quyết**.

### 4.2. Hash không salt hoặc salt dùng chung

Nếu cùng password dẫn đến cùng digest ở nhiều bản ghi:

- Đối thủ thấy ngay các tài khoản dùng chung password.
- Một kết quả đoán có thể dùng cho nhiều account.
- Bảng tra cứu được tính trước và chiến lược cracking theo lô có lợi hơn.
- Sự cố lộ database có thể ảnh hưởng nhiều tài khoản hơn kỳ vọng.

Nếu hệ thống lưu một `global_salt` cho mọi user, nó không mang đầy đủ lợi ích của **salt riêng cho từng verifier**. Khi migrate sang KDF mới, cần tạo salt mới độc lập bằng CSPRNG, không tái sử dụng digest hoặc salt theo mẫu định danh người dùng.

### 4.3. KDF hợp lệ cũng có thể bị cấu hình yếu

Một record `bcrypt` với cost quá thấp hoặc `PBKDF2` với iterations lỗi thời không có mức bảo vệ giống profile được phê duyệt hiện nay. Tương tự, Argon2id memory/time quá nhỏ hoặc scrypt N/r/p không cân bằng có thể tạo chi phí đoán thấp.

Đánh giá phải dựa trên **algorithm + parameters + input semantics + operational context**, không chỉ trường `algorithm_name`.

### 4.4. Trường hợp bcrypt: giới hạn byte đầu vào

Nhiều triển khai bcrypt có giới hạn xử lý khoảng **72 byte đầu vào**. Một số thư viện từng cắt ngầm, số khác từ chối hoặc có behavior riêng theo phiên bản. Nếu một hệ thống cũ chỉ verify prefix của password, đổi thư viện không làm mất lịch sử đó.

Khi migrate, phải biết **cách legacy verifier đã xử lý byte, Unicode, null byte và độ dài**. Không tự ý cắt password mới để tương thích, cũng không áp dụng quy tắc normalizing mới mà không có version rõ. Có thể cần **xác minh theo semantics cũ một lần**, rồi tạo hash mới từ password thực sự người dùng vừa nhập theo chính sách mới, kèm kiểm soát rủi ro nếu legacy verifier bỏ qua suffix.

## 5. Chọn đích migration: Argon2id, scrypt, bcrypt hay PBKDF2?

Không có một con số hoặc thuật toán duy nhất phù hợp cho mọi môi trường. Quyết định cần dựa vào threat model, chính sách phê duyệt, runtime, chi phí bộ nhớ/CPU, khả năng tương thích và kế hoạch dài hạn.

| Thuật toán | Đặc tính chính | Khi cân nhắc migrate đến/ở lại |
|---|---|---|
| **Argon2id** | Password KDF memory-hard, có memory/time/parallelism | Thường là lựa chọn ưu tiên cho password hashing mới nếu tổ chức và runtime cho phép; cần benchmark RAM đồng thời |
| **scrypt** | Memory-hard với N/r/p, hỗ trợ ở nhiều nền tảng | Phù hợp khi thư viện/runtime và chính sách đã có hỗ trợ; cần kiểm soát maxmem và concurrency |
| **bcrypt** | Password hashing đã được triển khai lâu, cost tăng lũy thừa | Có thể tiếp tục cho legacy hoặc khi cần tương thích, nhưng chú ý giới hạn đầu vào và profile cost |
| **PBKDF2-HMAC** | Dùng nhiều vòng PRF/HMAC, chủ yếu tiêu tốn CPU | Phù hợp ở môi trường có yêu cầu tuân thủ hoặc khả năng tương thích đặc thù; cần iterations/PRF được cập nhật |
| **MD5/SHA-1/SHA-256 một vòng** | Hash nhanh, không phải password KDF | Không dùng để lưu password mới; cần kế hoạch xử lý bản ghi còn tồn tại |

### 5.1. “Migrate sang Argon2id” không chỉ thay tên hàm

Phải định nghĩa ít nhất:

- Version/variant Argon2id được thư viện hỗ trợ.
- Memory cost, time cost, parallelism và giới hạn input.
- Encoding và salt ngẫu nhiên mới.
- Định dạng lưu PHC/encoded hash hoặc metadata tương đương.
- Benchmark p50/p95/p99 trên các instance thực.
- Số phép KDF đồng thời, RAM/CPU budget, queue và backpressure.
- Chế độ xử lý khi account có legacy verifier hoặc thư viện nâng phiên bản.

Một profile có cost cao tới mức server thường xuyên OOM hoặc timeout có thể mở ra **denial-of-service** trong login, recovery và tạo password mới. Cần chọn profile đã benchmark và giới hạn cạnh tranh, không đơn thuần tăng tham số càng lớn càng tốt.

### 5.2. Tuân thủ không thay threat model

Có tổ chức phải dùng PBKDF2 vì yêu cầu vận hành/phê duyệt mật mã cụ thể. Không nên nói “PBKDF2 luôn không an toàn”, nhưng cần hiểu nó thiếu tính memory-hard như Argon2id/scrypt ở thiết kế thông thường, nên cách đánh giá chi phí dò đoán sẽ khác.

Ngược lại, không nên triển khai Argon2id “bằng mọi giá” nếu runtime không có thư viện được bảo trì, thiếu giám sát resource hoặc xung đột chính sách bắt buộc. Quyết định migration cần ghi rõ **lý do kỹ thuật lẫn constraints**.

## 6. Những tín hiệu cho thấy đã đến lúc migrate

Migration có thể là phản ứng khẩn cấp, một đợt bảo trì theo kế hoạch hoặc một phần của cải tổ xác thực.

| Tín hiệu | Rủi ro hoặc động lực | Hành động ban đầu |
|---|---|---|
| Phát hiện MD5/SHA-1/hash nhanh trong credential store | Dò đoán ngoại tuyến rẻ | Ưu tiên ngừng tạo bản ghi mới và lập danh sách legacy |
| Hash không salt hoặc salt cố định | Kết quả trùng/tra cứu theo lô | Thay schema/algorithm cho password mới; nâng bản ghi cũ khi có password |
| Cost KDF thấp so với benchmark hiện hành | Phần cứng đối thủ có lợi thế | Hiệu chỉnh profile và lập kế hoạch rehash |
| Có bằng chứng credential DB đã lộ | Đối thủ có hash/salt/cost để đoán ngoại tuyến | Kích hoạt incident response, đánh giá bắt buộc reset/rotate, không chỉ chờ login |
| Thư viện KDF bị deprecated hoặc có lỗi được xác nhận | Lỗi kỹ thuật/khả năng tương thích | Nâng thư viện, đánh giá version và dữ liệu đã tạo |
| Thay phần cứng/capacity | Có thể tăng cost hoặc thay profile | Benchmark lại dưới tải và nhiều node |
| Yêu cầu policy/tuân thủ mới | Scheme cũ không còn được cho phép | Chốt profile mục tiêu, thời hạn và bằng chứng hoàn thành |
| Chuyển sang passkey/passwordless | Giảm verifier shared secret còn hoạt động | Thiết kế fallback/recovery, quản lý vòng đời hash legacy |
| Nhiều dịch vụ cùng verify credential theo cách khác nhau | Drift và downgrade | Hợp nhất verifier, schema versioned và ownership |
| Khó tìm scheme/salt/cost cho một bản ghi | Không có algorithm agility | Migrate định dạng metadata, xác minh tương thích |

### 6.1. Ưu tiên theo mức phơi nhiễm

Không phải mọi bản ghi đều có mức rủi ro như nhau. Một kế hoạch có thể ưu tiên:

1. **Tài khoản đặc quyền và nhạy cảm** có verifier yếu.
2. **Scheme không phù hợp** như hash nhanh không salt.
3. **Account hoạt động thường xuyên**, vì dễ nâng khi người dùng đăng nhập hợp lệ.
4. **Account dormant nhưng còn được phép đăng nhập**, cần chính sách riêng.
5. Các ứng dụng/endpoint legacy vẫn phát hành credential yếu dù giao diện mới đã nâng cấp.

Tuy nhiên, ưu tiên account hoạt động không có nghĩa **bỏ qua tài khoản dormant**; nhiều tài khoản không đăng nhập lâu vẫn có email/recovery hoặc quyền truy cập có giá trị khi được kích hoạt lại.

## 7. Vì sao không thể chỉ tăng bảo mật bằng cách băm lại hash cũ?

Một sai lầm thường gặp:

```text
# CÁCH THAY THẾ SAI VỀ MỤC TIÊU
old_verifier = SHA1(password)
new_verifier = Argon2id(old_verifier)
```

Nếu server chỉ có `SHA1(password)` mà không có password gốc, việc băm lại **old hash** không tạo ra một verifier tương đương `Argon2id(password)`. Nếu muốn đăng nhập bằng password, server phải tính `SHA1(candidate)` rồi đưa vào Argon2id. Điều này giữ nguyên **semantics của lớp legacy** và có thể có rủi ro đặc thù, ví dụ tấn công vào old digest đã lộ, mismatch encoding hoặc triển khai hai lớp không nhất quán.

Phủ KDF mới lên digest cũ có thể được xem xét như **lớp phòng vệ tạm thời** trong một số thiết kế được đánh giá kỹ, nhưng **không phải quá trình di trú sạch**: đối thủ đã biết digest cũ có thể vẫn coi nó như một loại credential trung gian; việc chuyển đổi vòng đời, xử lý salt/cost và khả năng xác minh khác với password gốc.

**Đích đúng:** `Argon2id(password)` từ password hợp lệ được người dùng nhập trong luồng được ủy quyền, hoặc từ password mới được người dùng đặt sau recovery an toàn.

### 7.1. Vì sao hệ thống không thể tự nâng toàn bộ tài khoản ngay lập tức?

Password hash chuẩn không lưu password gốc và không có phép giải mã. Nếu user chưa đăng nhập và backend chỉ có verifier cũ, **không có thông tin để tạo verifier mới trực tiếp từ password nguyên văn**.

Các lựa chọn thực tế là:

- **Verify-then-rehash tại lần đăng nhập thành công** với password ứng viên có thật.
- **Reset/đặt mật khẩu mới** sau khi kiểm tra bằng chứng recovery đủ mạnh.
- **Vô hiệu login bằng verifier cũ** và chuyển account sang trạng thái yêu cầu thiết lập lại, nhất là khi rủi ro cao.
- **Chuyển sang passkey/SSO** theo luồng enrollment đã được xác minh, không dùng password cũ nữa.

Không xuất toàn bộ stored hashes sang dịch vụ bên thứ ba “khôi phục password” để di trú. Việc cố dò password thật từ hash là trái mục tiêu bảo vệ credential và tạo thêm sự cố quyền riêng tư.

## 8. Migration không chỉ là chuyện thuật toán: các rủi ro trong giai đoạn chuyển tiếp

Một hệ thống hỗ trợ nhiều hash schemes cùng lúc có thể an toàn khi thiết kế đúng, nhưng cũng có thể tạo thêm bề mặt tấn công.

### 8.1. Algorithm downgrade

Nếu server cho phép client gửi `algorithm=md5` và tự chọn cách xác minh tương ứng, kẻ tấn công có thể cố **ép verifier về scheme yếu**. Quy tắc phải là: **scheme đáng tin được xác định từ credential record phía server**, không từ lựa chọn không được xác thực của client.

```text
# SAI: client tự chọn scheme
POST /login
{"username":"alice","password":"candidate","algorithm":"md5"}

# ĐÚNG VỀ NGUYÊN TẮC:
account = load_account(username)
record = load_credential(account)
scheme = validate_stored_scheme(record)  # trusted server-side metadata
verify(record, candidate)                 # không theo client parameter
```

**Không tự động thử mọi thuật toán** cho đến khi một cái trả true. Nếu một chuỗi hash legacy không rõ format, phải giải quyết bằng metadata, chính sách migration hoặc yêu cầu reset; thử đa format một cách mù quáng có thể tạo nhầm lẫn, lỗi parser và bề mặt bypass.

### 8.2. Hỗ trợ legacy vô thời hạn

Một mô hình “vẫn hỗ trợ MD5 để không mất người dùng” mà không có hạn/đo lường khiến số bản ghi yếu tồn tại mãi. Kế hoạch cần có **mục tiêu giảm tồn kho legacy**, deadline theo rủi ro và trạng thái bắt buộc reset khi cần.

Ngược lại, tắt tất cả legacy verifier ngay mà không có recovery chuẩn bị có thể làm khóa người dùng hợp lệ. Đây là lý do migration cần phối hợp **bảo mật, sản phẩm và vận hành**, không chỉ sửa hàm KDF.

### 8.3. Sai khác behavior của thư viện

Một thuật toán có thể được hiện thực bằng thư viện/runtime khác nhau với sự khác biệt về encoding, Unicode normalization, giới hạn byte, hỗ trợ variant, định dạng salt hoặc thông báo lỗi.

- bcrypt có legacy semantics giới hạn đầu vào.
- PBKDF2 có thể dùng HMAC-SHA1 hoặc HMAC-SHA256 với số vòng khác nhau.
- scrypt có nhiều cách lưu N/r/p và giới hạn maxmem.
- Argon2 có variant/version/profile khác nhau.

Migration phải xác minh bằng **test vector và record mẫu được phép**, không chỉ so khớp tên thuật toán. Mọi thay đổi preprocessing có thể làm password hợp lệ của người dùng không còn được verify.

### 8.4. Chi phí KDF không tin cậy từ database

Dữ liệu credential có thể bị hỏng hoặc bị đối thủ chỉnh sửa nếu xảy ra sự cố. Nếu stored metadata cho phép yêu cầu **memory cost hàng trăm GiB hoặc iterations vô hạn**, verifier có thể bị DoS.

Vì thế parser cần giới hạn chặt scheme/version/cost/salt/digest theo chính sách, fail an toàn với record bất thường, báo lỗi kỹ thuật **không tiết lộ password**. Nhưng không được âm thầm cắt cost hoặc thay tham số rồi tiếp tục verify bằng giá trị khác với hash đã tạo.

### 8.5. Migration và tài khoản bị chiếm

Nếu user đăng nhập thành công với password cũ đã bị lộ, việc **rehash chính password ấy** sang Argon2id chỉ giúp chống dò đoán offline sau này; kẻ đã biết password vẫn biết nó. Migration không tự thay thế **phát hiện account takeover, đổi mật khẩu bắt buộc, MFA hoặc thu hồi session**.

## 9. Kiểm kê bản ghi và xây dựng trạng thái migration

Trước khi chọn cách chuyển, cần biết đang tồn tại **những loại verifier nào**.

### 9.1. Ma trận kiểm kê

| Thông tin cần biết | Vì sao quan trọng? | Ví dụ cách phân loại |
|---|---|---|
| Scheme và variant | Chỉ đúng verifier cần dùng | legacy SHA-256, bcrypt, PBKDF2, Argon2id |
| Cost và version | Đánh giá mức bảo vệ thực tế | bcrypt cost cũ; Argon2id m/t/p; PBKDF2 iterations |
| Salt presence/length | Nhận diện no-salt/format lỗi | salt riêng, salt dùng chung, none |
| Input encoding semantics | Tránh khóa account khi verify | UTF-8, legacy truncation, normalization |
| Account activity | Dự báo tỷ lệ nâng khi login | active, infrequent, dormant |
| Account risk | Ưu tiên quyền cao và tài khoản nhạy cảm | standard, privileged, high-value |
| Identity flows | Biết endpoint nào còn cho phép password | web/mobile/admin/API/recovery/SSO |
| Library/runtime versions | Tìm client/server còn lệch logic | auth-v1, auth-v2, stale worker |
| Status credential | Phân biệt valid, reset-required, disabled | active, legacy-allowed, reset-required |
| Owner/plan | Người chịu trách nhiệm quyết định | app team, platform security, SRE |

**Không cần đọc hoặc xuất password nguyên văn để kiểm kê.** Có thể tổng hợp trên metadata scheme/version/cost và trạng thái account, với quyền truy cập/retention phù hợp.

### 9.2. Metadata không được đoán tùy tiện từ digest

Một chuỗi 32 ký tự hex có thể gợi ý MD5, nhưng không chứng minh nó là MD5: ứng dụng cũ có thể đã lưu digest cắt ngắn, custom hash hoặc biểu diễn khác. Tương tự một chuỗi prefix trông như bcrypt không đủ để tin nội dung hợp lệ.

Đối với record cũ không có metadata, cần dựa vào **hợp đồng schema/lịch sử triển khai đã được xác nhận**; nếu không thể phân định đáng tin, ưu tiên trạng thái reset-required. Không tự đoán theo regex rồi chấp nhận đăng nhập.

### 9.3. Thiết kế trạng thái rõ ràng

```text
credential_state =
    CURRENT             # scheme/cost/format hiện hành
    LEGACY_REHASHABLE   # vẫn được xác minh tạm thời, nâng sau verify
    RESET_REQUIRED      # không còn cho phép verify bằng scheme cũ
    DISABLED            # account không được xác thực bằng password
```

Tất cả policy nên được **server enforce**. Việc frontend ẩn ô password không làm đường API cũ mất hiệu lực. Một account passkey-only có thể không còn password hash, nhưng phải đảm bảo recovery/fallback phù hợp.

## 10. Schema có version: nền tảng để migrate nhiều lần trong tương lai

Nếu một bảng chỉ lưu `password_hash CHAR(32)`, nó thiếu chỗ để chứa Argon2id encoded string, version, salt và work factor. Một schema linh hoạt giúp **nhiều profile cùng tồn tại an toàn** trong quá trình chuyển.

### 10.1. Ví dụ schema khái niệm

```sql
-- SQL minh họa cấu trúc, không triển khai migration tự động.
CREATE TABLE account_credentials (
    user_id BIGINT PRIMARY KEY,
    scheme VARCHAR(40) NOT NULL,
    encoded_hash TEXT NOT NULL,
    profile_version INTEGER NOT NULL,
    credential_version BIGINT NOT NULL,
    credential_state VARCHAR(24) NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL
);
```

Với Argon2id, PHC string có thể lưu scheme/version/memory/time/parallelism/salt/digest trong một giá trị encoded. Với bcrypt, modular-crypt-style string thường chứa variant/cost/salt/digest. Với PBKDF2/scrypt theo schema riêng, cần lưu đủ PRF, iterations hoặc N/r/p, salt và digest.

**Không phải luôn cần tách mọi tham số ra cột riêng.** Điều quan trọng là verifier có thể xác định đúng scheme/cost/encoding đã được phê duyệt, đồng thời database/telemetry có khả năng thống kê migration mà không tiết lộ full hash.

### 10.2. Những bất biến của schema

- Mỗi credential gắn với **một account** và một trạng thái được định nghĩa.
- Có **phiên bản** để thực hiện conditional update chống race.
- Dữ liệu hiện hành không thể được ghi đè bằng profile cũ khi rollout/rollback.
- Không lưu plaintext password hoặc encrypted password có thể giải mã chỉ để migrate.
- Mọi record mới có salt riêng từ CSPRNG theo thư viện KDF được phê duyệt.
- Hash string và metadata được parse với **whitelist scheme/cost/version**, có giới hạn độ dài.
- Có thể thống kê `scheme/profile_version/state` bằng aggregate thay vì trích xuất toàn credential.

### 10.3. Lý do cần algorithm agility

Một hệ thống có **algorithm agility** có thể:

1. Xác minh record đúng bằng profile từng được dùng để tạo.
2. Nhận ra record nào không còn đáp ứng policy.
3. Tạo hash mới bằng profile hiện hành khi có password hợp lệ.
4. Giữ compatibility khi rollout nhiều vùng/phiên bản.
5. Vô hiệu scheme legacy sau khi đạt mốc di trú.

Agility không đồng nghĩa **cho client hoặc người dùng tùy chọn thuật toán yếu**. Nó là khả năng xử lý sự thay đổi **trong chính sách phía server**, với đường upgrade có kiểm soát.

## 11. Chiến lược chính: verify-then-rehash khi đăng nhập hợp lệ

Đây thường là phương án chuyển đổi ít gây gián đoạn cho account đang hoạt động. Trình tự cơ bản:

1. User gửi password ứng viên qua **TLS tới Auth service tin cậy**.
2. Server tìm stored credential và đọc scheme/format/cost **đã được xác minh**.
3. Dùng verifier legacy **chỉ khi account đủ điều kiện** để kiểm tra password.
4. Nếu không khớp, phản hồi login fail theo policy; không sinh hash mới từ password sai.
5. Nếu khớp, kiểm tra account/risk/MFA theo luồng xác thực.
6. Kiểm tra record có cần rehash theo profile hiện hành không.
7. Tạo **Argon2id/scrypt/bcrypt/PBKDF2 mới theo policy** từ chính password ứng viên đã verify, với salt mới.
8. Cập nhật DB bằng compare-and-swap (CAS) hoặc transaction kiểm soát credential version.
9. Tiếp tục quản lý session theo policy; ghi audit event không chứa password/hash.
10. Lần login sau chỉ dùng verifier mới nếu update đã commit thành công.

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant A as Auth service
    participant DB as Credential store
    participant V as Legacy verifier
    participant K as Current password KDF
    U->>A: Login + password ứng viên qua TLS
    A->>DB: Lấy scheme, hash, version
    DB-->>A: Legacy credential record
    A->>V: Verify theo semantics legacy
    V-->>A: MATCH hoặc MISMATCH
    alt Không khớp
        A-->>U: Login failed theo chính sách
    else Khớp và account đủ điều kiện
        A->>A: Kiểm tra account policy, MFA/step-up
        A->>A: Kiểm tra có cần rehash?
        A->>K: Hash password với profile hiện hành + salt mới
        K-->>A: Encoded new hash
        A->>DB: CAS UPDATE WHERE credential_version cũ
        DB-->>A: Updated hoặc Conflict
        A->>A: Phát session nếu mọi điều kiện đạt
        A-->>U: Login result
    end
```

### 11.1. Vì sao rehash ngay khi login có lợi?

Tại thời điểm này, ứng dụng **đã có password ứng viên thật** và đã xác minh nó khớp credential cũ. Không cần yêu cầu user nhớ một thao tác kỹ thuật mới hoặc gửi password qua kênh khác.

Điều kiện quan trọng: chỉ tạo hash mới **sau khi verify thành công** và không ghi password vào log, queue, telemetry, error report hoặc job bất đồng bộ bền vững. Password ứng viên chỉ nên tồn tại trong vùng tin cậy của request, với lifetime ngắn nhất hợp lý.

### 11.2. Đừng buộc mỗi lần login chạy hai KDF không giới hạn

Một lần login migration có thể phải chạy:

- **Legacy verify**: bcrypt/PBKDF2/legacy algorithm.
- **Current hash**: Argon2id hoặc profile khác.

Điều này tăng CPU/RAM và có thể bị lạm dụng để gây DoS nếu server tính hash mới ngay cho mỗi request không hợp lệ. Hãy **rehash chỉ khi verify thành công**, giới hạn KDF đồng thời và dùng bounded queue/backpressure.

Nếu login phải hoàn tất trong SLA nhất định, cần thiết kế ngân sách/timeout và xử lý khi không thể rehash. Không gửi raw password vào message broker để “rehash sau vài giờ”. Có thể giữ credential cũ tạm thời và thử nâng ở login thành công tiếp theo, theo deadline và chính sách đã phê duyệt.

### 11.3. Rehash không nhất thiết là password change

**Transparent rehash** giữ nguyên password của user nhưng thay cách lưu verifier. Nó không tự nghĩa là password đã thay hoặc user đã chứng minh một yếu tố mới.

Do đó, không bắt buộc mặc định thu hồi toàn bộ session chỉ vì **KDF profile được nâng**; đó là quyết định theo mô hình rủi ro. Ngược lại, nếu password thực sự **đổi/reset** hoặc phát hiện account takeover, chính sách thu hồi session/refresh token có thể cần nghiêm ngặt hơn.

## 12. Pseudocode cho migration nhiều scheme

Đoạn mã sau là **pseudocode Python**, không giả định API thực của một thư viện hoặc schema production. Nó tập trung vào việc đặt **trust boundary, phân loại kết quả, rehash từ password gốc và cập nhật CAS**.

```python
from enum import Enum, auto

class VerifyResult(Enum):
    MATCH = auto()
    MISMATCH = auto()
    RESET_REQUIRED = auto()
    INTERNAL_ERROR = auto()

def authenticate_with_migration(
    username, password_candidate, credential_store,
    legacy_verifier, current_hasher, policy, kdf_budget
):
    # Boundary bên ngoài phải xử lý TLS, input size, rate limit,
    # anti-enumeration, request lifecycle và logging redaction.
    account = credential_store.find_account(username)
    if account is None:
        return policy.public_login_failure()

    record = credential_store.read_credential(account.user_id)
    if record is None or record.state == "DISABLED":
        return policy.public_login_failure()

    # Dữ liệu đáng tin tới từ DB, không tới từ client.
    if not policy.allowed_record_scheme_and_parameters(record):
        policy.audit_code("BAD_CREDENTIAL_PROFILE", account.user_id)
        return policy.credential_recovery_required()

    if record.state == "RESET_REQUIRED":
        return policy.credential_recovery_required()

    with kdf_budget.reservation():
        outcome = legacy_verifier.verify_by_record(
            record, password_candidate
        )

    if outcome == VerifyResult.MISMATCH:
        return policy.public_login_failure()
    if outcome == VerifyResult.RESET_REQUIRED:
        return policy.credential_recovery_required()
    if outcome != VerifyResult.MATCH:
        return policy.internal_auth_error()

    # Sau MATCH, account status và các bước MFA vẫn bắt buộc.
    policy.require_account_eligible(account)
    policy.require_mfa_or_step_up_when_needed(account)

    if policy.needs_rehash(record):
        try:
            with kdf_budget.reservation():
                # Library KDF sinh salt mới, dùng profile hiện hành.
                new_hash = current_hasher.hash(password_candidate)

            credential_store.cas_update(
                user_id=account.user_id,
                expected_version=record.credential_version,
                new_scheme=policy.current_scheme,
                new_encoded_hash=new_hash,
                new_profile_version=policy.current_profile_version,
            )
            # Nếu CAS conflict, reload và đánh giá record hiện hành.
            # Không ghi đè một password change diễn ra đồng thời.
        except RecoverableMigrationError:
            policy.audit_code("MIGRATION_DEFERRED", account.user_id)
            # Chỉ tiếp tục nếu legacy login vẫn được cho phép theo policy.
            if not policy.may_defer_rehash(record):
                return policy.credential_recovery_required()

    return policy.issue_session_if_all_auth_factors_satisfied(account)
```

### 12.1. Những điều mã giả chưa giải quyết

- `legacy_verifier.verify_by_record` phải được triển khai và kiểm thử theo từng format; `Legacy` không phải một thuật toán chung.
- `policy.require_mfa_or_step_up_when_needed` phải có luồng challenge/thất bại rõ ràng, không phải gọi hàm tượng trưng rồi cho login.
- Transaction/CAS phải giải quyết race và trạng thái update chính xác. Không tự coi mọi conflict là thành công.
- Phải phân biệt **KDF/DB error** và **wrong password**; không cho cấp session khi trạng thái xác minh không rõ.
- Một implementation thật cần giới hạn memory/CPU, request cancellation và chính sách thử lại.
- Quá trình tạo hash ở bước migration không được giữ password vào job nền bền vững hay log.
- Pseudocode không được copy vào production vì thiếu import, class và API cụ thể.

**Nội dung cốt lõi:** verifier legacy chỉ dùng để **xác thực ứng viên đã nhập**; password mới được băm bằng **profile mục tiêu từ ứng viên ấy**, không từ encoded hash cũ.

## 13. Concurrency: login, đổi mật khẩu và migration có thể chạy cùng lúc

### 13.1. Race condition nguy hiểm

Giả sử user có credential version `v10`:

1. Request A đăng nhập với password cũ, verify đúng rồi bắt đầu Argon2id rehash.
2. Request B đổi password thành password mới, update credential lên `v11`.
3. Request A hoàn tất KDF chậm và ghi đè hash của **password cũ** nếu update không có điều kiện.
4. Kết quả: password đã đổi bị thay ngược, gây lỗi bảo mật và trải nghiệm.

**Không dùng** một lệnh `UPDATE account_credentials SET encoded_hash = ... WHERE user_id = ...` thiếu kiểm tra version cho rehash nền tảng.

### 13.2. Compare-and-swap theo credential version

Ví dụ SQL:

```sql
-- SQL minh họa: rehash từ password đã verify tại version 10.
UPDATE account_credentials
SET scheme = 'argon2id',
    encoded_hash = :new_encoded_hash,
    profile_version = :new_profile_version,
    credential_version = credential_version + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE user_id = :user_id
  AND credential_version = :expected_credential_version
  AND credential_state = 'LEGACY_REHASHABLE';
```

Ứng dụng phải **kiểm tra số row được cập nhật**. Nếu bằng 0, đã có sự kiện thay đổi hoặc record không còn đủ điều kiện: tải lại trạng thái hiện tại, không ghi đè. Cần phân biệt record đã được một request khác rehash với **password đã đổi** hoặc account bị vô hiệu.

Một số hệ thống dùng row-level lock hoặc transaction thích hợp thay CAS. Bất kể cách nào, **sự kiện thay password phải không bị một rehash của password cũ ghi đè**.

### 13.3. Credential version khác auth epoch

Có thể có hai phiên bản khác nhau:

- `credential_version`: chống race khi ghi hash, phục vụ migration và cập nhật metadata.
- `auth_epoch`/`session_version`: ràng buộc hiệu lực session/token khi password bị đổi, recovery hoặc incident.

**Không đồng nhất** hai biến nếu policy thu hồi session khác nhau. Nếu mọi lần rehash tăng auth epoch một cách vô ý, user có thể bị logout hàng loạt trong quá trình migration dù password không đổi. Nếu password change không tăng session epoch khi policy yêu cầu, token cũ có thể vẫn dùng được.

## 14. Tài khoản không hoạt động: giới hạn của rehash-on-login

Verify-then-rehash có một nhược điểm về thiết kế: **account không đăng nhập sẽ không được nâng**.

### 14.1. Dormant accounts vẫn tạo rủi ro

Một account chưa đăng nhập nhiều năm có thể vẫn giữ quyền với dữ liệu cá nhân, hóa đơn, email liên kết hoặc API access. Nếu stored hash còn yếu, kẻ tấn công lấy DB có thể đoán password rồi thử truy cập account khi nó hoạt động trở lại.

Không thể dùng mốc “90% login được phục vụ bằng Argon2id” để kết luận **90% credential records đã migrate**: người dùng hoạt động nhiều chiếm phần lớn login nhưng không đại diện cho mọi tài khoản.

### 14.2. Các chiến lược thực tế

| Trường hợp | Hướng xử lý | Đánh đổi |
|---|---|---|
| Account ít dùng, legacy còn được cho phép trong thời gian giới hạn | Rehash khi login thành công | Duy trì bề mặt hash yếu cho tới lúc login |
| Account dormant có verifier rất yếu | Đánh dấu `RESET_REQUIRED`, yêu cầu recovery an toàn trước login | Ma sát/chi phí hỗ trợ cao hơn |
| Có bằng chứng DB credential bị lộ | Cân nhắc forced reset, session revocation và incident response | Không chỉ đợi người dùng quay lại |
| Account đặc quyền hoặc hệ thống nhạy cảm | Yêu cầu step-up/migration trong cửa sổ ngắn hơn | Cần quy trình recovery và hỗ trợ chặt |
| Account chỉ dùng passkey/SSO, password login đã đóng | Loại bỏ verifier cũ sau đánh giá retention/rollback | Recovery/password fallback phải thực sự không còn đường bypass |
| Account không thể xác minh format legacy | Vô hiệu legacy login, chuyển sang thiết lập mới | Cần xác minh quyền sở hữu tài khoản đủ mạnh |

### 14.3. Reset cũng phải an toàn

Một password reset dùng để migrate phải có:

- Token CSPRNG đủ entropy, scope cụ thể, TTL hữu hạn, **single-use**.
- Kênh recovery đã được xác minh và đánh giá theo mức rủi ro.
- Chống user enumeration, rate limiting, CSRF/Origin policy phù hợp.
- Kiểm tra password mới theo policy và danh sách password bị lộ.
- Tạo KDF hash mới với salt mới, cập nhật transaction và thu hồi session/refresh token khi cần.
- Thông báo thay đổi và audit không chứa password hay raw token.

Không gửi “password mới” qua email, không giải mã password cũ và không tạo một đường bypass MFA để cứu migration.

## 15. Migration pepper và secret phía server khác migration KDF

Một số hệ thống dùng **pepper**: secret phía server được giữ ngoài password database, kết hợp vào cách dẫn xuất hoặc bảo vệ password verifier. Pepper là một **lớp phòng vệ bổ sung**, không thay salt riêng hay work factor của Argon2id/bcrypt/scrypt/PBKDF2.

### 15.1. Vì sao phải xét pepper khi đổi thuật toán?

Nếu profile mới dùng KDF khác hoặc thiết kế pepper thay đổi, server có thể cần phân biệt **key ID** của các record cũ và mới. Nếu pepper bị lộ, việc chỉ nâng cost KDF chưa chắc loại bỏ tác động của lộ khóa.

Tuy nhiên, **không phải mọi hệ thống đều dùng pepper**, và không có một giao thức pepper chuẩn duy nhất cho mọi password hashing library. Phải phân tích thiết kế đang dùng trước khi quyết định cách rotate.

### 15.2. Các vấn đề cần xử lý

- Pepper nằm trong KMS/HSM, secret manager hay trong memory của ứng dụng?
- Verifier có lưu `pepper_key_id` hoặc profile tương đương không?
- Có thể verify record cũ bằng key cũ mà không đưa raw key vào log không?
- Khi nào key cũ được loại khỏi phạm vi verify?
- Có những session/backup hoặc ứng dụng vẫn cần key cũ không?
- Nếu cả pepper và password hash database từng bị lộ, sự cố tác động thế nào đến người dùng?
- Quy trình rotation có bắt buộc người dùng xác thực hoặc reset để tạo verifier mới không?

**Không lưu pepper trực tiếp trong cùng database với password hash** và gọi đó là một lớp bí mật độc lập. Một key chỉ cần nằm cùng một bản dump để mất lợi ích tách biệt.

### 15.3. Không tự gắn thêm một lớp HMAC rồi coi đã migrate

Một hệ thống có thể có thiết kế sử dụng HMAC với secret phía server sau password KDF. Nhưng tính đúng đắn cần xét **thứ tự, encoding, quản lý key và khả năng verify phiên bản cũ**. Một phép băm/HMAC tự phát trên stored hash không giải quyết trực tiếp legacy password entropy, tình trạng salt/cost hoặc tài khoản bị chiếm.

Trong migration, nên ưu tiên thư viện đã được đánh giá và một **hợp đồng verifier/version rõ ràng**, hơn là tự sáng chế phép “bọc hash” rất khó kiểm toán.

## 16. Chi phí vận hành: profile mạnh nhưng không làm server ngừng hoạt động

### 16.1. Vì sao nâng KDF có thể tạo DoS?

KDF được thiết kế làm phép thử password tốn tài nguyên. Nếu số request đăng nhập tăng hoặc bị tấn công, server cũng phải gánh chi phí đó. Migration còn có thể khiến một login hợp lệ chạy **hai công việc**: verify legacy và hash mới.

Ví dụ giả định một profile Argon2id có memory cost **64 MiB** mỗi phép và một pod cho phép **12 phép đồng thời**:

```text
Phần memory cost ước tính:
64 MiB/verify × 12 verify = 768 MiB

Nếu một node có 5 pod như vậy:
768 MiB/pod × 5 pod = 3840 MiB (chỉ phần m cost)
```

Con số này **không bao gồm** memory của runtime, stack, native allocator, cache, DB connections, request buffers hoặc hệ điều hành. Với container có hạn mức RAM thấp hơn nhu cầu thật, pod có thể OOM; với CPU bão hòa, p95/p99 login sẽ tăng.

Đây là lý do “cứ đặt Argon2id memory/time cao nhất có thể” **không phải một chiến lược an toàn**. Profile cần được benchmark theo **phần cứng và concurrency thực tế**, với admission control và bảo vệ quá tải.

### 16.2. Những metric cần đo trước khi bật rollout

| Metric | Dùng để quyết định gì? |
|---|---|
| p50/p95/p99 verify latency theo scheme/profile | Độ trễ thực của mỗi loại verifier |
| Rehash latency và số rehash/giây | Khả năng xử lý khối lượng migration |
| Active KDF tasks và queue depth | Pool có bão hòa hoặc nghẽn không |
| Peak RSS, memory bandwidth, OOM count | Có đủ RAM khi nhiều phép cùng chạy không |
| CPU saturation và throughput | Work factor có phù hợp instance hiện tại không |
| Login success/error sau rollout | Migration có làm user bị khóa hoặc login timeout không |
| Error theo library/runtime version | Có khác biệt encoding/format không |
| Retry/cancellation behavior | Request bị hủy có còn tiêu tốn KDF resource không |
| Số legacy credentials còn lại | Tiến độ migration theo account thực, không chỉ request |

### 16.3. Admission control không được có đường bypass

- Giới hạn số KDF đồng thời theo memory/CPU budget.
- Dùng queue hữu hạn; tránh nhận vô hạn công việc rồi OOM.
- Rate limit và phát hiện brute force/credential stuffing theo nhiều chiều.
- Không cho client chọn cost/scheme hoặc buộc verify một bản ghi có tham số vô lý.
- Không chạy rehash cho password sai.
- Không fallback sang MD5/SHA-1 hoặc cấp session nếu KDF timeout.
- Có chính sách rõ khi rehash không thành công nhưng **legacy verify đã thành công**: có thể trì hoãn rehash trong giai đoạn cho phép, hoặc yêu cầu reset nếu deadline/risk không cho phép.

### 16.4. Tách queue wait và KDF runtime

Một biểu đồ “đăng nhập chậm” có thể bao gồm thời gian đợi trong queue, DB lookup, MFA, KDF verify và KDF rehash. Nếu chỉ đo total request latency, có thể kết luận sai thuật toán quá chậm trong khi nguyên nhân chính là **số phép đồng thời**.

Theo dõi chi tiết **nhưng không log password**, full hash hoặc token trong metrics. Algorithm name/profile version thường có thể ghi dưới dạng mã định danh đã chuẩn hóa; đừng dùng encoded hash làm metric tag.

## 17. Migration theo kế hoạch khác với ứng phó lộ database

### 17.1. Migration theo kế hoạch

Khi không có bằng chứng DB bị xâm nhập, tổ chức có thể sử dụng một lộ trình từng bước:

- Chặn tạo credential mới bằng thuật toán yếu.
- Bật verifier hỗ trợ legacy với hạn và guardrails.
- Verify-then-rehash trên đăng nhập hợp lệ.
- Đo lượng legacy còn lại và tỷ lệ lỗi.
- Xử lý account dormant theo chính sách.
- Dần vô hiệu algorithm cũ sau deadline và test compatibility.

**Mục tiêu:** nâng chất lượng verifier với độ gián đoạn thấp nhất hợp lý.

### 17.2. Nếu có khả năng dump hash đã bị lộ

Khi đối thủ có thể đã lấy được bản dump **từ trước migration**, rehash trong database hiện tại **không làm bản dump cũ biến mất**. Đối thủ vẫn có thể tiếp tục đoán password từ bản snapshot cũ và thử những password đã tìm được.

Do đó cần **incident response riêng**, có thể bao gồm:

1. Xác định phạm vi, thời điểm, scheme/cost của các record lộ.
2. Đánh giá khả năng đối thủ đoán password và thời gian phơi nhiễm.
3. Yêu cầu đổi/reset password với tài khoản bị ảnh hưởng theo mức rủi ro.
4. Phát hiện password reuse/credential stuffing và kích hoạt MFA/passkey phù hợp.
5. Thu hồi session, refresh token, reset token hoặc API credentials nếu threat model cho thấy cần.
6. Luân chuyển pepper/key nếu có bằng chứng lộ, với kế hoạch tương thích.
7. Nâng thuật toán cho credential mới và kiểm tra mọi verifier legacy còn tồn tại.
8. Thông báo và thực hiện nghĩa vụ pháp lý/quyền riêng tư theo phạm vi sự cố.

**Không tuyên bố an toàn chỉ vì “DB hiện tại đã là Argon2id”.** Nếu password gốc nằm trong dump cũ và đã bị đoán, account vẫn có nguy cơ cho tới khi password được thay hoặc đường xác thực ấy bị vô hiệu.

### 17.3. Phân biệt hash migration với session revocation

Password hash và session/token có vòng đời khác nhau:

- Rehash cùng password thường không tự làm token cũ vô hiệu.
- Password change/reset có thể yêu cầu tăng auth epoch và thu hồi refresh/session.
- Đóng password login để dùng passkey cần xem lại các API legacy và recovery.
- Một JWT đã cấp có thể tiếp tục dùng tới `exp` nếu resource server chỉ kiểm chữ ký, dù Auth service đã đổi password hash.

Khi đánh giá migration sau sự cố, luôn kiểm tra **khả năng thu hồi ở điểm tài nguyên sử dụng token**, không chỉ trạng thái bảng credential.

## 18. Roadmap migration có thể triển khai và kiểm soát

```mermaid
flowchart TD
    A["Kiểm kê scheme/cost/format và endpoint"]
    B["Threat model + policy KDF mục tiêu"]
    C["Benchmark, schema versioned, test legacy"]
    D["Dừng tạo legacy hash mới"]
    E["Pilot verify-then-rehash + CAS"]
    F["Theo dõi lỗi, RAM/CPU, tiến độ"]
    G{"Guardrails đạt?"}
    H["Sửa lỗi hoặc rollback an toàn"]
    I["Mở rộng rollout theo cohort"]
    J["Dormant/high-risk account: reset/enroll"]
    K["Đóng legacy verifier và dọn credential"]
    L["Chứng minh tỷ lệ còn lại + audit"]
    A --> B --> C --> D --> E --> F --> G
    G -- "Không" --> H --> C
    G -- "Có" --> I --> J --> K --> L
```

### Giai đoạn 0 — Kiểm kê và chốt mục tiêu

Xác định tất cả stored verifier, profile, account và endpoint. Chốt loại rủi ro: hash nhanh không salt, bcrypt cost thấp, format không versioned, thư viện cũ hoặc chính sách tuân thủ.

Chọn target scheme và profile có **ngân sách tài nguyên đã benchmark**. Viết rõ tiêu chí hoàn tất: ví dụ không còn credential có thể dùng MD5 cho login và mọi luồng tạo password mới dùng profile hiện hành.

### Giai đoạn 1 — Chuẩn bị hệ thống

- Triển khai schema/version và parser với whitelist.
- Viết test vector cho các scheme legacy theo behavior thật.
- Hỗ trợ đồng thời verifier cũ và mới, nhưng chỉ **tạo** verifier mới theo target.
- Đảm bảo mọi node/client/server hiểu format mới trước khi rollout rộng.
- Bổ sung CAS/transaction chống update chồng chéo.
- Bổ sung metrics và redaction để không lộ password trong telemetry.
- Kiểm tra login, password change, reset, SSO/password fallback và mobile/admin API.

### Giai đoạn 2 — Canary, thử nghiệm chịu tải

Chọn nhóm account/traffic nhỏ nhưng đại diện, đo login success và khả năng KDF pool. Dùng synthetic credentials cho kiểm thử stress/race. Không cho thử nghiệm làm yếu security minimum.

Chỉ tiếp tục khi error rate, p95/p99 latency, memory usage, OOM và auth behavior trong guardrails. Mục tiêu không chỉ là “hash mới tạo thành công” mà còn là **hash mới verify được ở tất cả instance và sau restart/deploy**.

### Giai đoạn 3 — Mở rộng và xử lý tài khoản dormant

Bật verify-then-rehash theo cohort/risk, theo dõi lượng legacy còn lại ở **account-level**. Thiết kế flow reset với recovery đủ mạnh cho account không đăng nhập hoặc profile không còn được cho phép.

Nếu account nhạy cảm hoặc có nguy cơ đã lộ, cân nhắc deadline ngắn hơn và forced reset. Không âm thầm gửi plaintext password qua email hoặc yêu cầu support “đọc mật khẩu cũ”.

### Giai đoạn 4 — Đóng legacy và chứng minh kết quả

Chỉ tắt verifier legacy khi:

- Không còn record được phép đăng nhập bằng scheme ấy, hoặc những record còn lại đã ở trạng thái `RESET_REQUIRED`/disabled.
- Mọi endpoint đều enforce cùng policy.
- Không có vùng/worker cũ tạo lại hash yếu.
- Rollback có thể xử lý hash mới, không âm thầm downgrade.
- Tác động tới người dùng/recovery đã được chuẩn bị.
- Có báo cáo kỹ thuật và policy chứng minh trạng thái hệ thống.

**Migration không hoàn tất chỉ bằng việc phát hành một phiên bản phần mềm.** Nó hoàn tất khi **tập credential còn được phép sử dụng** đáp ứng tiêu chí đã chốt.

## 19. Quan sát tiến độ mà không thu thập mật khẩu hoặc hash

### 19.1. Bộ KPI tối thiểu

| Chỉ số | Định nghĩa | Điểm cần lưu ý |
|---|---|---|
| **Eligible credential coverage** | Credential hiện hành / tổng credential đang được phép đăng nhập password | Mẫu số account-level, không lấy request count |
| **Remaining legacy count** | Số account còn verifier legacy usable | Cần phân loại account dormant/high-risk |
| **Rehash success rate** | CAS update thành công / số cơ hội rehash hợp lệ | Phân biệt conflict, timeout, KDF error |
| **Forced-reset completion** | Account hoàn tất reset / số account bị yêu cầu reset | Có thể ảnh hưởng bởi kênh recovery |
| **Login success** | Login hợp lệ thành công / login hợp lệ có cơ hội | Bot traffic gây sai lệch mẫu số |
| **p95/p99 verify + rehash latency** | Phân bố thời gian xử lý trên scheme/profile | Tách queue wait và runtime KDF |
| **Peak RAM/OOM** | Resource usage trong migration | Đo cả pod/host, không chỉ worker |
| **Credential upgrade regression** | Rehash sai format, legacy fallback lỗi, password change race | Cần synthetic end-to-end tests |
| **Legacy hash creation rate** | Số credential mới bị tạo bằng profile cũ | Mục tiêu sau cutover: zero |
| **Security incident signal** | Sự cố account takeover/credential stuffing xác nhận | Hiếm, không quy trực tiếp mọi thay đổi cho migration |

### 19.2. Ví dụ tính coverage giả định

Giả sử có 100.000 account đang được phép đăng nhập bằng password:

```text
CURRENT Argon2id:         71.000 account
LEGACY bcrypt cost thấp:  24.000 account
RESET_REQUIRED:            5.000 account
---------------------------------------
Tổng account xét:        100.000 account

Coverage CURRENT trên tất cả account này: 71%
Remaining LEGACY_REHASHABLE: 24%
RESET_REQUIRED: 5%
```

Tỷ lệ **71%** không phải “mới xử lý 29% còn lại” theo cùng nghĩa: nhóm reset-required đã **không còn được đăng nhập bằng legacy verifier**, nhưng vẫn chưa thiết lập credential mới. Muốn đánh giá rủi ro, cần thống kê riêng:

- Account được phép login ngay bằng profile cũ.
- Account không được login password trước khi reset.
- Account có credential hiện hành.
- Account đã chuyển hoàn toàn khỏi password (passkey/SSO) và còn/không còn fallback.

**Không lấy tổng login được verify bằng Argon2id chia tổng login** để thay cho phần trăm account đã migrate. Một số người dùng thường xuyên có thể tạo nhiều login hơn nhóm dormant.

### 19.3. Không log full verifier để làm dashboard

Khi đo tiến độ, chỉ cần `scheme`, `profile_version`, `credential_state` và số lượng được phép. Không đưa `encoded_hash`, salt/digest, password ứng viên, OTP hoặc reset token vào hệ thống phân tích.

Ngay cả tên tài khoản/email ở dashboard cũng cần đánh giá minimization và access control. Với điều tra một account cụ thể, dùng audit store được phân quyền riêng, không đính kèm credential nguyên bản.

## 20. Case study: “Đã đổi sang Argon2id” nhưng vẫn có rủi ro

Một nền tảng giả định có 2 triệu tài khoản, gồm:

- 25% account cũ lưu `SHA1(password)` không salt.
- 60% dùng bcrypt cost thấp và một phần bị legacy truncation 72 byte.
- 15% dùng Argon2id profile hiện hành.
- Đội phát triển sửa signup sang Argon2id và tuyên bố “toàn bộ mật khẩu đã được nâng cấp”.
- API mobile cũ vẫn gọi một verifier dùng SHA-1, còn một số endpoint reset sinh bcrypt.
- Không có metadata schema/version; server chọn format dựa trên độ dài chuỗi hash.
- Login service chạy 12 KDF song song trên pod giới hạn RAM thấp.
- Tài khoản dormant chưa đăng nhập gần một năm chiếm tỷ lệ đáng kể.

### 20.1. Tại sao tuyên bố migration hoàn thành là sai?

1. **Phần lớn stored verifier vẫn là legacy**, vì signup mới không thay đổi bản ghi đã lưu.
2. **API mobile/reset còn tạo hash yếu**, nghĩa là tồn kho legacy có thể tiếp tục tăng.
3. **Đoán scheme từ độ dài digest** có thể nhầm format và tạo bề mặt downgrade.
4. **Tài khoản dormant không tự migrate** nếu chỉ bật login rehash.
5. **Legacy truncation** có thể khiến xác minh khác nhau khi chuyển thư viện.
6. **KDF concurrency không được benchmark**, tăng cost có thể gây OOM hoặc timeout.
7. **Không có CAS** có thể cho rehash password cũ ghi đè password mới khi có race.

### 20.2. Phương án xử lý theo rủi ro

**Bước 1:** kiểm kê bản ghi và endpoint, ghi nhận `legacy_sha1`, `bcrypt`, `argon2id`, profile/cost và nguồn dữ liệu đáng tin. Không dùng regex suy đoán tùy tiện.

**Bước 2:** dừng mọi đường **tạo hash legacy**, cấu hình target KDF và schema versioned. Nếu scheme quá yếu và rủi ro cao, chuẩn bị forced reset thay vì cho login legacy không giới hạn.

**Bước 3:** triển khai verifier theo từng record có metadata, kiểm tra encoding/legacy semantics, chỉ rehash password vừa verify thành công với salt mới. Dùng CAS để tránh ghi đè password change.

**Bước 4:** lập KDF worker budget, rate limit, bounded queue và theo dõi OOM/latency. Kiểm thử trên workload synthetic trong điều kiện tấn công.

**Bước 5:** thiết kế reset/recovery cho account dormant hoặc không còn được phép dùng SHA-1, ưu tiên account đặc quyền và có dữ liệu nhạy cảm.

**Bước 6:** theo dõi account-level coverage và số legacy usable, đóng verifier legacy khi đạt tiêu chí. Sau đó kiểm tra rollback và API cũ không tái phát sinh hash yếu.

### 20.3. Nếu dump SHA-1 đã bị lộ?

Việc rehash hiện tại không làm bản dump SHA-1 trước đó biến mất. Đối thủ có thể đã đoán một số password. Cần **incident response**: phân loại account bị ảnh hưởng, forced reset khi phù hợp, phát hiện credential stuffing, MFA/passkey, session revocation và nghĩa vụ thông báo. Migration là một phần của phục hồi, không thay thế việc xử lý sự cố.

**Bài học:** một thay đổi code tạo hash mới chỉ là **khởi đầu**. Kết quả bảo mật phụ thuộc trạng thái mọi verifier còn sống, đường xác thực thay thế và chất lượng rollout.

## 21. Các nhầm lẫn và anti-pattern cần tránh

| Nhầm lẫn | Điều đúng |
|---|---|
| “Đã đổi hàm signup là migrate xong” | Credential cũ không tự thay đổi; phải đo stored-record coverage |
| “Có thể giải mã hash để hash lại” | Password KDF là một chiều, cần password hợp lệ hoặc reset |
| “Argon2id(old SHA-1 hash) luôn tương đương Argon2id(password)” | Đó là verifier khác, giữ legacy semantics và không phải di trú sạch |
| “Tăng salt length đủ để sửa SHA-1 nhanh” | Salt giúp tránh sharing/precomputation, không tạo work factor chậm |
| “SHA-256 luôn mạnh hơn bcrypt” | SHA-256 thuần quá nhanh cho password, khác mục đích bcrypt |
| “bcrypt hợp lệ thì không bao giờ cần migrate” | Cost, runtime support và giới hạn đầu vào có thể lỗi thời |
| “PBKDF2 luôn yếu/không được phép” | Cần xét PRF, iterations, constraints và chính sách phê duyệt |
| “Argon2id cost lớn nhất luôn tốt nhất” | Cost cao quá có thể OOM/DoS; cần benchmark/admission control |
| “Client được chọn thuật toán để server verify” | Scheme lấy từ metadata server tin cậy |
| “Thử lần lượt tất cả verifier sẽ tương thích hơn” | Có thể tạo ambiguity/downgrade và lỗi parser |
| “Migrate mọi account bằng tác vụ nền không cần user” | Không có plaintext password để tạo hash mới trực tiếp |
| “Chờ tất cả người dùng login là đủ” | Dormant/high-risk accounts có thể giữ legacy mãi |
| “Login rehash và password change là một” | Rehash giữ password; change thay password, session policy khác |
| “Rehash xong phải logout mọi phiên” | Không mặc định; tùy policy, không nhầm credential version với auth epoch |
| “DB hiện tại mạnh thì dump cũ không còn giá trị” | Đối thủ có thể tiếp tục cracking snapshot cũ |
| “Không cần CAS vì chỉ đổi một cột hash” | Rehash có thể ghi đè password vừa đổi |
| “Rollback nghĩa là ghi lại hash yếu” | Rollback phải giữ verifier tương thích và không downgrade |
| “Rate-limit online đủ để chống cracking offline” | Đối thủ có DB dump không cần gọi login API |
| “Không thấy MD5 trong source là không còn MD5 credential” | Record trong DB, worker cũ, API phụ có thể còn |
| “MFA khiến hash legacy không còn đáng quan tâm” | MFA hỗ trợ nhưng recovery/legacy endpoint/DB leak vẫn có rủi ro |

## 22. Checklist trước và trong migration

### 22.1. Trước khi triển khai

- [ ] Đã có threat model rõ: offline guessing, credential stuffing, database leak, recovery và session.
- [ ] Kiểm kê scheme/version/cost/salt của toàn bộ password verifier còn được dùng.
- [ ] Xác định mọi endpoint tạo hoặc verify password: web, mobile, admin, reset, SSO fallback.
- [ ] Phân loại account active/dormant/privileged và trạng thái credential.
- [ ] Có target KDF/profile theo chính sách: Argon2id, scrypt, bcrypt hoặc PBKDF2 phù hợp.
- [ ] KDF profile đã benchmark CPU/RAM/latency dưới concurrency thực.
- [ ] Schema/encoded hash có đủ scheme/cost/salt/version và parser giới hạn tham số.
- [ ] Legacy verifier có test vector cho encoding, bcrypt 72-byte, PBKDF2 PRF và format.
- [ ] Không ghi password, full hash, pepper hay token trong telemetry/queue/log.
- [ ] Có phương án reset và account recovery an toàn cho account dormant hoặc reset-required.
- [ ] Có kế hoạch ứng phó riêng nếu hash DB đã bị lộ, không chỉ chạy rehash.

### 22.2. Trong quá trình chạy

- [ ] Tất cả đường tạo credential mới dùng profile được phê duyệt và salt mới.
- [ ] Scheme/parameters để verify đến từ server-side trusted metadata, không từ client.
- [ ] Chỉ rehash khi password ứng viên đã verify hợp lệ.
- [ ] Kết quả hash mới được tạo từ password thật, không từ stored digest cũ.
- [ ] CAS hoặc transaction chống rehash ghi đè password change.
- [ ] Có kiểm soát số KDF đồng thời, RAM budget, bounded queue, rate limits và backpressure.
- [ ] Không phát session khi verify lỗi kỹ thuật hoặc trạng thái account không rõ.
- [ ] Migration failure và login mismatch được phân biệt trong telemetry nội bộ.
- [ ] Token/session revocation theo password change/recovery/incident, không lẫn với transparent rehash.
- [ ] Theo dõi p95/p99 KDF, OOM, login success và account-level legacy remaining.
- [ ] Rollback có thể verify hash mới mà không tạo lại hash yếu.
- [ ] Không còn endpoint legacy tiếp tục sinh hash không phù hợp.

### 22.3. Trước khi tuyên bố hoàn tất

- [ ] Không còn verifier legacy **được phép đăng nhập** ngoài ngoại lệ đã phê duyệt có hạn.
- [ ] Account dormant còn legacy đã ở trạng thái reset-required/disabled hoặc có xử lý đúng policy.
- [ ] Thống kê account-level coverage và các ngoại lệ được kiểm toán.
- [ ] Mobile/admin/API vùng cũ enforce policy, không có đường downgrade.
- [ ] Recovery, passkey/SSO fallback, MFA và session revocation không bị bypass.
- [ ] KDF profile hiện hành đã đạt capacity và reliability guardrails.
- [ ] Đã thực hiện kiểm thử end-to-end, concurrency, malformed hash và rollout/rollback.
- [ ] Có owner, lịch đánh giá cost định kỳ và kế hoạch migrate lần tiếp theo.

## 23. Câu hỏi tự kiểm tra

1. Vì sao lưu mật khẩu bằng MD5/SHA-1 thuần nguy hiểm hơn password KDF chuyên dụng trước tấn công offline?
2. Vì sao việc có salt riêng không làm `SHA256(salt || password)` thành một KDF đủ chậm?
3. Những thay đổi nào có thể yêu cầu migration ngay cả khi thuật toán hiện tại chưa bị phá?
4. Migration thuật toán khác migration work factor, pepper và session như thế nào?
5. Tại sao công thức `Argon2id(SHA1(password))` không phải phép chuyển đổi tương đương `Argon2id(password)`?
6. Vì sao không thể migrate tất cả tài khoản dormant chỉ bằng tác vụ chạy trên stored hash?
7. Khi verify-then-rehash, việc tạo hash mới phải xảy ra trước hay sau khi verify password cũ?
8. Tại sao salt mới được tạo khi rehash nhưng khi verify lại phải dùng salt/cost đã lưu?
9. Vì sao client không được chọn verifier scheme cho chính login request của mình?
10. Nếu record có cost quá lớn hoặc malformed, verifier cần xử lý thế nào?
11. Đối với bcrypt legacy, giới hạn 72 byte có thể gây sai khác gì khi thay runtime?
12. Một account đang dùng PBKDF2 vì chính sách tuân thủ có nhất thiết phải chuyển sang Argon2id không?
13. Những thông số nào của Argon2id/scrypt cần benchmark cùng concurrency và RAM?
14. Tại sao một rehash login có thể làm server tốn thêm RAM/CPU so với login bình thường?
15. Hai request login rehash và password change chạy đồng thời có thể tạo lỗi gì? CAS giải quyết thế nào?
16. Credential version và auth epoch dùng cho những mục tiêu khác nhau nào?
17. Account đã không login ba năm có những con đường migration khả thi nào?
18. Nếu một database dump cũ đã bị lộ, rehash bản ghi hiện tại có bảo vệ password cũ khỏi bị dò trên dump ấy không?
19. Vì sao rate limiting của login API không ngăn được offline cracking của một DB dump?
20. Tỷ lệ login dùng Argon2id có thay thế được tỷ lệ credential account đã migrate không? Vì sao?
21. Khi rollback, tại sao không được yêu cầu server ghi lại MD5 để tương thích?
22. Khi nào nên buộc password reset thay vì tiếp tục cho verifier legacy hoạt động?
23. Làm sao chứng minh không còn API mobile/admin hoặc worker cũ phát hành credential yếu?
24. Một migration thành công cần đo cả chỉ số security, usability và operational nào?

**Ghi nhớ:** **Cần migrate password hashing vì độ an toàn của verifier là một thuộc tính thay đổi theo thời gian, rủi ro và cách triển khai, không phải nhãn thuật toán bất biến.** Hash nhanh hoặc không salt, work factor lỗi thời, thư viện không được hỗ trợ, database leak và nhu cầu passwordless đều có thể khiến chính sách cũ không còn phù hợp. Migration đúng phải kiểm kê mọi credential, ngừng tạo hash yếu, verify-then-rehash từ password thật với salt/cost mới, xử lý account dormant bằng recovery an toàn, chống race và downgrade, kiểm soát CPU/RAM, đánh giá rollback và đo lượng legacy **còn được phép đăng nhập**. Argon2id, scrypt, bcrypt và PBKDF2 chỉ mang lại mức bảo vệ mong muốn khi được cấu hình, vận hành và nâng cấp có trách nhiệm.
