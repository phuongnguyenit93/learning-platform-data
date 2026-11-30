# Migration từ SHA-256

Một hệ thống có thể lưu mật khẩu bằng SHA-256 trong nhiều năm mà không phát hiện sự cố rõ ràng: đăng nhập vẫn nhanh, database vẫn hoạt động và người dùng không nhận thấy khác biệt. Vấn đề xuất hiện khi cơ sở dữ liệu bị sao chép hoặc truy cập trái phép. SHA-256 là hàm băm mật mã nhanh, được thiết kế để tính toán hiệu quả. Kẻ tấn công có thể thử một lượng lớn mật khẩu dự đoán trên bản sao hash mà không cần gửi request đến dịch vụ đăng nhập.

Case study này mô tả một dịch vụ giả định phát hiện đang dùng SHA-256 trực tiếp để lưu mật khẩu và cần chuyển sang password KDF có chủ đích tốn tài nguyên. Trọng tâm là cách xác minh các bản ghi cũ, nâng cấp verifier khi có mật khẩu gốc, xử lý tài khoản không hoạt động, theo dõi tiến độ và giữ luồng đăng nhập an toàn trong suốt quá trình chuyển đổi.

Các số liệu, tên dịch vụ và mốc thời gian trong bài chỉ dùng để minh họa. Một dự án thực tế phải đo trên hạ tầng của mình, kiểm kê chính xác định dạng hash và tuân theo quy trình thay đổi của tổ chức.

## Mục tiêu học tập

Sau case study, bạn có thể:

- Giải thích vì sao SHA-256 đơn thuần không phù hợp để lưu mật khẩu.
- Xác định định dạng và hành vi xác minh của hash legacy trước khi migration.
- Thiết kế ứng dụng đọc được cả hash cũ và hash mới nhưng chỉ tạo hash mới theo profile đã phê duyệt.
- Nâng cấp hash sau khi xác minh thành công mà không cần biết hoặc lưu lại mật khẩu người dùng.
- Xử lý tài khoản không đăng nhập, bản ghi lỗi và sự cố migration.
- Theo dõi số lượng verifier theo profile, độ trễ, lỗi và tỷ lệ chuyển đổi.
- Xây dựng kế hoạch rollout, rollback, kiểm thử và thông báo cho người dùng.

## Bối cảnh hệ thống giả định

Một nền tảng trực tuyến có 240.000 tài khoản. Qua rà soát bảo mật, nhóm phát triển phát hiện ứng dụng cũ đang tính SHA-256 trực tiếp trên byte UTF-8 của mật khẩu rồi lưu digest dạng hex 64 ký tự. Không có salt riêng cho từng tài khoản và không có pepper. Mọi tài khoản được xử lý theo cùng một hàm.

Luồng cũ có thể mô tả như sau:

~~~text
password
   |
   v
UTF-8 encoding
   |
   v
SHA-256(password_bytes)
   |
   v
64-character hexadecimal digest
   |
   v
account.password_digest
~~~

Vì không có salt, hai tài khoản dùng cùng mật khẩu sẽ có cùng digest. Kẻ tấn công có thể nhận diện việc tái sử dụng mật khẩu và tận dụng bảng tra cứu đã chuẩn bị. Ngay cả khi thêm salt, SHA-256 vẫn quá nhanh cho mục đích lưu password verifier: kẻ tấn công có thể thử nhiều dự đoán với tốc độ rất cao.

Ứng dụng hiện tại không lưu thông tin thuật toán trong từng bản ghi. Mã nguồn cũ quyết định SHA-256 là thuật toán mặc định. Điều này tạo thêm yêu cầu cho migration: ứng dụng mới cần nhận diện rõ bản ghi legacy và bản ghi hiện đại, không đoán thuật toán chỉ từ nội dung mật khẩu hoặc một chuỗi dữ liệu không có metadata.

### Đường cơ sở ban đầu

Báo cáo inventory giả định ghi nhận:

| Nhóm tài khoản | Số lượng | Trạng thái |
|---|---:|---|
| Tài khoản hoạt động trong 90 ngày gần nhất | 165.000 | Có khả năng được nâng cấp khi đăng nhập |
| Tài khoản chưa hoạt động trong 90 ngày | 60.000 | Cần kế hoạch xử lý riêng |
| Tài khoản đã đóng hoặc vô hiệu hóa | 15.000 | Không cho đăng nhập; xử lý theo chính sách lưu trữ |
| **Tổng cộng** | **240.000** | |

Đây là số liệu giả lập. Trong thực tế cần kiểm tra tài khoản dịch vụ, tài khoản quản trị, tài khoản liên kết SSO, tài khoản trùng, tài khoản đã xóa và dữ liệu ở mọi shard. Không được lấy số lượng từ một bảng hoặc một region rồi coi đó là tổng thể hệ thống.

### Rủi ro được xác định

Nhóm đánh giá có bốn vấn đề chính:

1. SHA-256 tính toán nhanh nên làm giảm đáng kể chi phí dò đoán ngoại tuyến nếu database bị lộ.
2. Không có salt riêng nên các mật khẩu giống nhau tạo cùng digest.
3. Định dạng bản ghi không thể hiện rõ thuật toán hoặc phiên bản profile.
4. Một số tài khoản lâu không đăng nhập; hệ thống không thể lấy mật khẩu gốc của họ để tạo hash mới ngay lập tức.

Điểm thứ tư là giới hạn quan trọng: password hash là phép biến đổi một chiều. Khi chỉ có digest SHA-256, ứng dụng không thể suy ra mật khẩu gốc để tạo Argon2id cho cùng mật khẩu. Cần chờ người dùng nhập mật khẩu hợp lệ trong lần đăng nhập tiếp theo hoặc yêu cầu họ đặt lại mật khẩu.

## Quyết định kiến trúc

### Chọn password KDF cho hash mới

Nhóm chọn Argon2id làm profile mặc định cho password hash mới vì đây là KDF được thiết kế cho lưu mật khẩu, có chi phí bộ nhớ và thời gian điều chỉnh được. Tham số cụ thể được chọn sau benchmark trên phần cứng và giới hạn container production.

Nếu nền tảng không hỗ trợ Argon2id ở một môi trường nhất định, nhóm có thể đánh giá bcrypt, scrypt hoặc PBKDF2 theo yêu cầu tương thích và chính sách hiện hành. Không chuyển các cost factor giữa thuật toán như thể chúng cùng một thang đo. Mỗi lựa chọn cần profile riêng, benchmark và phê duyệt.

Profile mới phải xác định ít nhất:

- Thuật toán và phiên bản.
- Memory cost, time cost và parallelism đối với Argon2id.
- Salt ngẫu nhiên riêng cho từng verifier.
- Độ dài đầu ra và định dạng lưu.
- Phiên bản thư viện và cách parser xác minh.
- Giới hạn tham số tối đa được chấp nhận khi đọc verifier.
- Pepper ID nếu hệ thống có sử dụng pepper; giá trị pepper phải nằm ngoài database.

Không cần tự đặt tham số theo một ví dụ trên internet. Benchmark phải tính cả thời gian xác minh, mức đồng thời, bộ nhớ đỉnh, CPU và ngân sách độ trễ đăng nhập.

### Định dạng verifier có thể nhận diện

Ứng dụng mới lưu Argon2id dưới định dạng tự mô tả như PHC string. Chuỗi chứa định danh thuật toán, phiên bản, tham số, salt và đầu ra KDF.

Ví dụ minh họa:

~~~text
$argon2id$v=19$m=<memory>,t=<time>,p=<parallelism>$<salt>$<hash>
~~~

Với bản ghi SHA-256 cũ, ứng dụng gắn profile định danh rõ ràng như **legacy_sha256_v1**. Nếu có thể thêm cột metadata mà không phá vỡ hệ thống cũ, schema mới có thể là:

~~~text
account_id
password_verifier
password_scheme
password_updated_at
record_version
~~~

Ví dụ:

| password_scheme | password_verifier | Ý nghĩa |
|---|---|---|
| legacy_sha256_v1 | digest hex cũ | Xác minh bằng đúng quy tắc legacy |
| argon2id_v1 | PHC string | Xác minh bằng profile Argon2id hiện hành |

Không suy luận scheme từ độ dài mật khẩu hoặc dữ liệu người dùng nhập. Nếu hệ thống không thể thêm cột ngay, có thể dùng một envelope có version hoặc bảng metadata liên kết, nhưng phải tránh mơ hồ và bảo đảm mọi ứng dụng đọc cùng một định dạng.

### Chính sách đọc và ghi

Nhóm thống nhất nguyên tắc:

- Ứng dụng mới có thể đọc và xác minh bản ghi SHA-256 legacy trong giai đoạn chuyển tiếp.
- Mọi đăng ký, đổi mật khẩu và reset mật khẩu mới đều tạo Argon2id.
- Khi đăng nhập legacy thành công, ứng dụng tạo Argon2id từ chính mật khẩu người dùng vừa cung cấp.
- Ứng dụng không tạo thêm SHA-256 verifier mới.
- Bản ghi không rõ scheme hoặc không thể xác minh được đưa vào luồng hỗ trợ/reset, không thử lần lượt mọi thuật toán một cách tùy tiện.
- Profile cũ chỉ được giữ trong thời hạn và phạm vi được phê duyệt.

## Kế hoạch migration theo giai đoạn

Quy trình gồm sáu giai đoạn:

1. **Giai đoạn 1 — Inventory và xác minh hành vi cũ:** Thu thập schema, mã nguồn, phiên bản triển khai và mẫu dữ liệu tổng hợp. Xác định chính xác byte encoding, cách xử lý khoảng trắng, Unicode, salt nếu có và quy tắc so sánh digest.
2. **Giai đoạn 2 — Chuẩn bị ứng dụng dual-read, new-write:** Triển khai code có thể xác minh cả legacy SHA-256 và Argon2id. Mọi luồng tạo hoặc đổi mật khẩu chỉ ghi profile mới.
3. **Giai đoạn 3 — Rollout có kiểm soát:** Triển khai canary, kiểm tra tỷ lệ login, p95/p99, CPU, bộ nhớ, hàng đợi và lỗi parser. Mở rộng khi các chỉ số nằm trong ngưỡng đã phê duyệt.
4. **Giai đoạn 4 — Rehash sau đăng nhập thành công:** Khi người dùng nhập đúng mật khẩu legacy, xác minh theo SHA-256 cũ rồi tạo verifier Argon2id bằng salt mới. Cập nhật bản ghi có điều kiện.
5. **Giai đoạn 5 — Xử lý cohort chưa đăng nhập:** Gửi thông báo và áp dụng thời hạn migration. Với tài khoản rủi ro cao hoặc đã đến hạn, yêu cầu reset mật khẩu theo quy trình xác minh danh tính.
6. **Giai đoạn 6 — Ngừng xác minh legacy:** Chỉ sau khi số bản ghi legacy còn lại đã được xử lý hoặc vô hiệu hóa theo chính sách, gỡ nhánh SHA-256 khỏi đường đăng nhập và lưu bằng chứng hoàn tất.

## Giai đoạn 1: kiểm kê và tái hiện chính xác SHA-256 cũ

Trước khi sửa code, nhóm phải xác nhận ứng dụng cũ thực sự tính digest như thế nào. Tên hàm trong mã nguồn chưa đủ; cần xác minh hành vi bằng test vector tổng hợp và dữ liệu thử nghiệm.

Các câu hỏi cần trả lời:

- Mật khẩu được chuyển thành UTF-8, UTF-16 hay encoding khác?
- Có trim khoảng trắng đầu/cuối không?
- Có chuẩn hóa Unicode không?
- Digest được tính trên password, salt cộng password hay một cấu trúc khác?
- Salt có riêng cho từng tài khoản, dùng chung hay không có?
- Digest lưu dạng hex thường, hex hoa hay Base64?
- Có bước tiền xử lý, cắt ngắn hoặc chuyển chữ hoa/thường không?
- So sánh digest có dùng hàm constant-time phù hợp không?
- Có nhiều phiên bản ứng dụng đã tạo ra các định dạng khác nhau không?

Nếu ứng dụng cũ thực hiện SHA-256 trên UTF-8 bytes trực tiếp, verifier legacy được mô tả như sau:

~~~text
legacy_verify(password, stored_digest):
    candidate = SHA256(UTF8(password))
    return constant_time_equal(candidate, decode_hex(stored_digest))
~~~

Pseudo-code chỉ minh họa. Triển khai phải dùng thư viện mật mã được duy trì và tái hiện chính xác hành vi cũ. Không tự viết SHA-256 hoặc bộ giải mã digest trong production nếu thư viện chuẩn đã có API phù hợp.

Nếu dữ liệu legacy có salt, phải dùng đúng salt và đúng thứ tự ghép đã được xác nhận. Không tự thêm salt mới vào phép verify cũ vì kết quả sẽ khác. Salt mới chỉ được sinh khi tạo verifier mới.

### Xử lý nhiều định dạng legacy

Một hệ thống lâu năm có thể chứa nhiều kiểu bản ghi. Ví dụ:

| Scheme legacy | Cách xác minh | Kế hoạch |
|---|---|---|
| SHA-256 trực tiếp, digest hex | Tái hiện đúng encoding và phép băm cũ | Rehash khi login thành công |
| SHA-256 với salt riêng | Đọc salt và tham số từ metadata cũ | Rehash khi login thành công |
| SHA-256 với salt chung | Dùng đúng cấu hình cũ trong thời gian chuyển đổi | Ưu tiên migration; đánh giá rủi ro cao hơn |
| Digest thiếu salt hoặc metadata | Không thể xác minh chắc chắn | Yêu cầu reset sau xác minh danh tính |
| Định dạng không nhận diện | Không thử đoán thuật toán | Cách ly bản ghi và chuyển hỗ trợ |

Không dùng độ dài chuỗi digest làm tiêu chí duy nhất để chọn thuật toán. Một bản ghi sai định dạng hoặc bị sửa có thể làm parser đi vào nhánh không mong muốn.

## Giai đoạn 2: triển khai dual-read, new-write

Ứng dụng mới cần hỗ trợ xác minh các verifier cũ và mới trong cùng một release. Tuy nhiên, việc ghi mới chỉ dùng profile hiện hành.

Luồng tạo tài khoản:

~~~text
register(identifier, password):
    verifier = argon2id_hash(password, current_profile, random_salt)
    save_account(identifier, verifier, scheme="argon2id_v1")
~~~

Luồng đổi hoặc reset mật khẩu cũng phải gọi cùng hàm tạo verifier mới. Không để một endpoint cũ tiếp tục ghi SHA-256 sau khi endpoint đăng nhập đã được nâng cấp.

Khi đọc verifier, ứng dụng kiểm tra scheme và gọi đúng hàm:

~~~text
verify_by_scheme(password, account):
    if account.scheme == "legacy_sha256_v1":
        return legacy_sha256_verify(password, account.verifier)

    if account.scheme == "argon2id_v1":
        return argon2id_verify(password, account.verifier)

    return unsupported_verifier
~~~

Đây là ví dụ logic, cần bổ sung xử lý lỗi, giới hạn tham số, rate limit và telemetry. Với PHC string, parser phải kiểm tra thuật toán trong allowlist và giới hạn memory/time/parallelism trước khi chạy KDF. Không tin tưởng tham số tùy ý từ database vì bản ghi bị sửa có thể yêu cầu lượng tài nguyên rất lớn.

### Không tạo thêm SHA-256 verifier

Trong giai đoạn rollout, cần kiểm tra tất cả đường ghi:

- Đăng ký mới.
- Đổi mật khẩu từ trang tài khoản.
- Reset mật khẩu qua email hoặc quy trình hỗ trợ.
- Admin reset mật khẩu nếu sản phẩm có chức năng này.
- Import tài khoản hoặc đồng bộ từ hệ thống khác.
- API nội bộ và job nền có quyền cập nhật credential.

Nếu còn một luồng ghi SHA-256, số lượng legacy có thể tăng trở lại dù login đã hỗ trợ Argon2id. Metric cần phân biệt thao tác tạo hash mới với verify legacy.

## Giai đoạn 3: rollout và kiểm thử canary

Trước khi bật cho toàn bộ người dùng, triển khai cho một nhóm instance hoặc cohort nhỏ. Kiểm tra:

- Phiên bản ứng dụng và thư viện đúng với release được phê duyệt.
- Hash mới được tạo đúng profile.
- Bản ghi legacy vẫn xác minh đúng với test vector đã xác nhận.
- Mật khẩu sai không tạo session.
- Bản ghi không rõ scheme bị từ chối an toàn.
- CPU, memory, p95/p99 và queue depth nằm trong ngân sách.
- Các endpoint đăng ký, reset và đổi mật khẩu không còn ghi SHA-256.
- Log và metric không chứa mật khẩu, hash đầy đủ, salt hoặc pepper.

Đặc biệt kiểm tra việc giới hạn đồng thời. Argon2id có thể tiêu thụ bộ nhớ đáng kể cho mỗi phép xác minh. Nếu số request đồng thời tăng đột ngột, dịch vụ có thể hết RAM trước khi CPU đạt mức tối đa. Cần đặt giới hạn worker và hàng đợi dựa trên benchmark, không mở concurrency không giới hạn.

### Kiểm soát thời gian phản hồi

Một rủi ro khác là account enumeration. Bản ghi legacy có phép SHA-256 rất nhanh, trong khi tài khoản không tồn tại có thể chạy dummy Argon2id. Nếu hai trường hợp có thời gian phản hồi khác nhau rõ rệt, kẻ tấn công có thể phân biệt tài khoản.

Thiết kế cần xem xét các trường hợp:

- Tài khoản không tồn tại.
- Tài khoản legacy nhưng mật khẩu sai.
- Tài khoản legacy và mật khẩu đúng, sau đó rehash.
- Tài khoản Argon2id nhưng mật khẩu sai.
- Tài khoản Argon2id và mật khẩu đúng.

Có thể dùng dummy verifier theo profile hiện hành để làm giảm khác biệt thời gian của các nhánh thất bại. Với legacy, sau khi phép SHA-256 thất bại, có thể chạy thêm một dummy verify Argon2id để đưa chi phí gần hơn với nhánh legacy thành công đang tạo hash mới. Đây là biện pháp giảm tín hiệu timing, không bảo đảm thời gian tuyệt đối bằng nhau. Phải benchmark và kiểm thử trên hạ tầng thật.

Mọi phép KDF giả đều tạo tải. Rate limit phải chạy trước bước KDF và số phép xác minh đồng thời phải có giới hạn.

## Giai đoạn 4: rehash sau đăng nhập thành công

Đây là cơ chế migration chính cho tài khoản đang hoạt động. Người dùng nhập mật khẩu; ứng dụng xác minh bằng đúng thuật toán cũ. Chỉ sau khi xác minh thành công, ứng dụng mới có mật khẩu gốc trong bộ nhớ để tạo hash mới.

Luồng logic:

~~~text
login(account, submitted_password):
    if account.scheme == "legacy_sha256_v1":
        if not legacy_sha256_verify(submitted_password, account.verifier):
            run_dummy_current_kdf_if_required()
            return generic_login_failure

        new_verifier = argon2id_hash(
            submitted_password,
            current_profile,
            fresh_random_salt
        )

        updated = compare_and_swap(
            account_id = account.id,
            expected_scheme = "legacy_sha256_v1",
            expected_verifier = account.verifier,
            new_scheme = "argon2id_v1",
            new_verifier = new_verifier
        )

        if not updated:
            reload_and_resolve_concurrent_update(account.id)

        return continue_authentication_according_to_policy

    if account.scheme == "argon2id_v1":
        if not argon2id_verify(submitted_password, account.verifier):
            return generic_login_failure

        return continue_authentication
~~~

Pseudo-code cần được bổ sung xử lý ngoại lệ và trạng thái session theo kiến trúc thực tế. Điểm quan trọng là chỉ rehash sau khi legacy verifier đã xác minh thành công. Không được tạo hash mới từ mật khẩu sai hoặc từ digest SHA-256 đã lưu.

### Vì sao cần compare-and-swap?

Có thể xảy ra hai lần đăng nhập đồng thời cho cùng tài khoản. Cả hai request đều đọc bản ghi SHA-256 cũ, xác minh thành công và tạo hai Argon2id verifier khác nhau do salt ngẫu nhiên.

Nếu cả hai ghi không điều kiện, request chạy sau có thể ghi đè kết quả của request trước. Compare-and-swap (CAS) cập nhật chỉ khi bản ghi vẫn có scheme và verifier cũ như lúc đọc.

Nếu CAS thất bại, ứng dụng phải đọc lại bản ghi. Nếu bản ghi đã chuyển sang Argon2id, không ghi đè nó bằng verifier mới từ trạng thái cũ. Xử lý tiếp theo theo phiên bản và transaction của database.

### Nếu rehash thất bại sau khi xác minh thành công?

Có thể xảy ra lỗi bộ nhớ, timeout, secret manager hoặc lỗi ghi database. Ứng dụng cần phân biệt:

- **Xác minh mật khẩu thất bại:** không tạo phiên.
- **Xác minh thành công nhưng rehash thất bại:** tùy chính sách, có thể cho phép phiên đăng nhập hiện tại tiếp tục sau khi xác minh thành công, giữ nguyên verifier cũ và ghi nhận migration failure.
- **Không thể xác minh do lỗi hệ thống:** không coi là mật khẩu sai và không bỏ qua xác minh.

Không xóa verifier cũ trước khi verifier mới được tạo và lưu thành công. Việc nâng cấp phải có tính nguyên tử hoặc có cơ chế khôi phục tương đương.

### Không lưu mật khẩu để xử lý nền

Không đưa mật khẩu người dùng vào queue, event bus, log, database tạm hoặc job nền để migration sau. Mật khẩu chỉ tồn tại trong bộ nhớ trong thời gian cần thiết để xác minh và tạo verifier mới, theo giới hạn của runtime và thư viện. Không ghi plaintext vào crash dump hoặc telemetry.

## Giai đoạn 5: xử lý tài khoản không hoạt động

Rehash sau đăng nhập không thể tự hoàn tất với tài khoản chưa đăng nhập. Nhóm cần phân nhóm dựa trên hoạt động, rủi ro và trạng thái tài khoản.

| Cohort | Hướng xử lý |
|---|---|
| Tài khoản hoạt động thường xuyên | Rehash sau lần đăng nhập thành công |
| Tài khoản có quyền cao | Ưu tiên xác minh lại danh tính, reset mật khẩu hoặc yêu cầu MFA theo chính sách |
| Tài khoản có dấu hiệu mật khẩu bị lộ | Buộc reset, revoke session/token liên quan và xử lý theo incident response |
| Tài khoản không hoạt động lâu ngày | Gửi thông báo, đặt thời hạn và yêu cầu reset khi quay lại |
| Tài khoản đã đóng hoặc vô hiệu hóa | Không cho login; lưu/xóa dữ liệu theo retention policy |
| Tài khoản SSO không có mật khẩu cục bộ | Xác nhận không có verifier local hoặc xử lý riêng theo cơ chế identity provider |

Không thể chuyển hash SHA-256 của tài khoản không hoạt động sang Argon2id tương đương với mật khẩu gốc. Nếu không có mật khẩu, phương án thông thường là yêu cầu người dùng đặt lại mật khẩu qua quy trình xác minh danh tính. Nếu có nghi ngờ database đã bị đánh cắp, không nên chờ migration tự nhiên: cần đánh giá buộc reset ngay cho cohort bị ảnh hưởng, thu hồi session và thông báo theo quy trình sự cố.

Một số hệ thống có thể xem xét bọc digest cũ bằng KDF như biện pháp chuyển tiếp đặc biệt. Cách này vẫn giữ digest legacy làm giá trị đầu vào tương đương bí mật và có rủi ro riêng nếu digest cũ đã lộ ở nơi khác. Nó không tương đương với việc tạo password hash mới từ mật khẩu gốc, không khắc phục bản sao SHA-256 đã bị đánh cắp trước đó và không nên được coi là mặc định. Chỉ cân nhắc khi có phân tích mật mã, threat model, phê duyệt và kế hoạch buộc người dùng đặt lại mật khẩu sau đó.

### Thông báo người dùng

Thông báo cần giải thích mục đích và hành động:

> Chúng tôi đang nâng cấp cách bảo vệ mật khẩu. Khi bạn đăng nhập lần tiếp theo, hệ thống sẽ tự động cập nhật cách lưu mật khẩu sau khi xác minh thành công. Một số tài khoản cần đặt lại mật khẩu để hoàn tất thay đổi.

Không gửi mật khẩu, hash hoặc thông tin kỹ thuật nhạy cảm qua email. Nếu cần reset, liên kết phải có thời hạn, dùng một lần và không tiết lộ trạng thái tài khoản cho người chưa xác thực.

## Giai đoạn 6: theo dõi tiến độ và chất lượng migration

Nhóm tạo dashboard theo dõi số verifier theo scheme/profile, số lần rehash, tỷ lệ thành công và tải của dịch vụ.

Metric có thể gồm:

| Metric | Ý nghĩa |
|---|---|
| password_verifiers_total{scheme,profile} | Số verifier theo scheme/profile |
| password_legacy_verify_total{result} | Số lần xác minh SHA-256 legacy theo kết quả |
| password_rehash_total{from,to,result} | Số lần nâng cấp verifier |
| password_verify_duration_seconds | Độ trễ xác minh theo profile |
| password_kdf_inflight | Số phép KDF đang chạy |
| auth_rate_limited_total | Số request bị giới hạn |
| auth_login_errors_total{class} | Lỗi đăng nhập theo nhóm ổn định |

Không dùng username, email, account ID hoặc IP riêng lẻ làm nhãn metric có cardinality không giới hạn. Không ghi mật khẩu, hash đầy đủ, salt, pepper hay token vào log.

Dashboard cần thể hiện:

- Tổng số verifier trong phạm vi.
- Số lượng và tỷ lệ Argon2id.
- Số lượng SHA-256 legacy còn lại.
- Số lượng tài khoản đã đóng/vô hiệu hóa.
- Số bản ghi không nhận diện được.
- Tốc độ chuyển đổi theo ngày/tuần.
- Tỷ lệ rehash lỗi và nguyên nhân tổng hợp.
- Độ trễ login p95/p99, CPU, RAM và queue depth.

### Ví dụ báo cáo sau 30 ngày

Giả sử kết quả tổng hợp:

| Nhóm sau rollout | Số lượng | Trạng thái |
|---|---:|---|
| Rehash sau đăng nhập thành công | 138.000 | Argon2id |
| Reset bắt buộc và tạo hash mới | 18.000 | Argon2id |
| Tài khoản còn SHA-256, chưa đến hạn xử lý | 9.000 | Legacy pending |
| Tài khoản không hoạt động, đang chờ reset khi quay lại | 60.000 | Legacy restricted |
| Tài khoản đã đóng/vô hiệu hóa | 15.000 | Không cho đăng nhập |
| **Tổng cộng** | **240.000** | |

Các số liệu là giả lập. Báo cáo thực tế cần ghi rõ thời điểm snapshot, phạm vi shard, định nghĩa tài khoản hoạt động, số bản ghi được parse và cách xử lý tài khoản trùng hoặc không thể nhận diện.

Tỷ lệ Argon2id không nên được xem là chỉ số duy nhất. Nếu 100% tài khoản đã chuyển đổi nhưng một endpoint vẫn tạo SHA-256 mới, migration chưa hoàn tất. Cần theo dõi cả đường ghi, số lần verify legacy và việc loại bỏ nhánh cũ.

## Kiểm thử trước và trong migration

### Kiểm thử tương thích legacy

Tạo test vector tổng hợp từ hành vi cũ đã xác nhận:

- Mật khẩu ASCII thông thường.
- Mật khẩu có dấu tiếng Việt.
- Mật khẩu chứa Unicode tổ hợp và dựng sẵn.
- Mật khẩu có khoảng trắng đầu/cuối.
- Chuỗi rỗng nếu hệ thống cũ từng cho phép.
- Digest sai định dạng, thiếu ký tự hoặc có encoding không hợp lệ.

Kiểm tra rằng verifier mới xác minh đúng các trường hợp hợp lệ cũ và từ chối dữ liệu sai. Không dùng password thật của người dùng để tạo fixture.

### Kiểm thử profile mới

- Tạo hash với salt ngẫu nhiên riêng cho từng tài khoản.
- Hai tài khoản dùng cùng mật khẩu phải có verifier khác nhau do salt khác nhau.
- Xác minh đúng mật khẩu thành công và sai mật khẩu thất bại.
- PHC string được parse đúng thuật toán và tham số.
- Tham số vượt giới hạn bị từ chối trước khi cấp phát tài nguyên lớn.
- Rehash sau login tạo profile mới và không lưu plaintext.
- Đổi/reset mật khẩu luôn ghi profile mới.

### Kiểm thử cạnh tranh và lỗi

- Hai request login cùng lúc không ghi đè verifier đã được nâng cấp.
- CAS thất bại xử lý bằng cách đọc lại bản ghi.
- Database write failure không xóa verifier cũ.
- KDF timeout không bị coi là mật khẩu sai hoặc thành công.
- Secret manager failure không làm luồng xác minh bỏ qua pepper nếu profile yêu cầu.
- Retry không tạo nhiều phiên hoặc nhiều thao tác reset ngoài ý muốn.
- Bản ghi không nhận diện được đi vào luồng hỗ trợ/reset.

### Kiểm thử bảo mật và tải

- Đăng nhập tài khoản không tồn tại và tài khoản legacy sai mật khẩu có phản hồi công khai tương đương.
- Kiểm tra timing qua nhiều lần đo để tìm khác biệt ổn định.
- Rate limit được áp dụng trước KDF.
- Số phép KDF đồng thời không vượt giới hạn.
- Kiểm tra memory peak và hành vi khi hàng đợi đầy.
- Log, trace và metric không chứa password, hash đầy đủ, salt, pepper hoặc token.
- Các endpoint cũ không thể ghi thêm SHA-256 sau khi rollout.

## Rollback và tương thích phiên bản

Migration password hash có một điểm đặc biệt: sau khi tài khoản được nâng cấp sang Argon2id, phiên bản ứng dụng cũ chỉ biết SHA-256 sẽ không thể xác minh verifier mới.

Vì vậy, rollback không được đơn giản là quay về binary SHA-256-only. Kế hoạch phát hành cần bảo đảm mọi phiên bản có thể được dùng trong cửa sổ rollback đều hiểu scheme mới. Có thể giữ một release dual-read/new-write ổn định làm phiên bản quay lui.

Nếu cần rollback chức năng rehash, có thể tắt cờ migration để tạm ngừng ghi hash mới trong khi vẫn giữ khả năng xác minh cả hai scheme. Không chuyển verifier Argon2id ngược về SHA-256; điều đó đòi hỏi mật khẩu gốc và sẽ làm giảm bảo vệ.

Các điều kiện cần chuẩn bị:

- Release dual-read đã được kiểm thử trước khi bật rehash.
- Schema mới tương thích với mọi phiên bản được phép chạy.
- Cờ bật/tắt rehash độc lập với logic xác minh.
- Backup và quy trình khôi phục database được kiểm thử.
- Không xóa metadata scheme hoặc verifier cũ trước khi xác nhận ghi mới thành công.
- Nếu release mới gây lỗi, quay về phiên bản dual-read tương thích và điều tra; không dùng bản cũ không đọc được Argon2id.

## Sự cố giả lập trong rollout

Ngày thứ ba sau khi bật migration cho 10% traffic, dashboard báo p95 login tăng mạnh và một số instance gần chạm giới hạn bộ nhớ.

Nhóm vận hành kiểm tra và nhận thấy:

- Tỷ lệ login thành công không thay đổi đáng kể.
- Số phép Argon2id đang chạy đồng thời cao hơn benchmark.
- Hàng đợi tăng vì worker KDF không được giới hạn đủ chặt.
- Request không tồn tại tài khoản cũng chạy dummy verify, làm tăng tổng số phép KDF.
- Không có bằng chứng endpoint đang tạo SHA-256 mới.

Nhóm tạm dừng mở rộng canary, giữ nguyên khả năng xác minh cả hai scheme, giảm concurrency và áp dụng giới hạn request trước KDF. Sau khi benchmark lại trên container có cùng quota production, nhóm điều chỉnh số worker và giới hạn hàng đợi. Họ kiểm thử lại account enumeration và xác nhận các nhánh thất bại vẫn có phản hồi công khai tương đương.

Một sự cố khác có thể xảy ra nếu một endpoint reset mật khẩu cũ vẫn ghi SHA-256. Khi đó, số lượng legacy có thể tăng trở lại. Dashboard cần phát hiện bất kỳ thao tác tạo verifier legacy mới nào và release cần sửa mọi đường ghi trước khi tiếp tục rollout.

## Tiêu chí hoàn tất migration

Không nên kết thúc dự án chỉ vì tỷ lệ Argon2id đã cao. Cần tiêu chí có thể kiểm chứng:

1. Tất cả endpoint tạo mới, đổi và reset mật khẩu đều ghi profile hiện hành.
2. Không còn deployment hoặc job cũ có khả năng ghi SHA-256.
3. Số verifier legacy còn lại đã bằng không hoặc chỉ còn cohort ngoại lệ được phê duyệt, có owner và hạn xử lý.
4. Tài khoản không hoạt động đã được reset, vô hiệu hóa hoặc xử lý theo chính sách.
5. Parser không chấp nhận scheme ngoài allowlist và có giới hạn tham số.
6. Rehash và verify được kiểm thử về tính đúng, concurrency và lỗi.
7. Login p95/p99, CPU, RAM và queue depth nằm trong SLO.
8. Không có mật khẩu, hash đầy đủ, salt, pepper hoặc token trong log/telemetry.
9. Release cũ không tương thích đã bị loại khỏi cửa sổ rollback.
10. Có báo cáo inventory cuối, change approval và bằng chứng triển khai.

Khi không còn verifier SHA-256 nào cần xác minh, nhóm có thể gỡ nhánh legacy trong một release riêng. Trước khi xóa code, cần kiểm tra cả backup restore, môi trường DR và ứng dụng phụ trợ để tránh một hệ thống dự phòng vẫn phụ thuộc SHA-256.

## Bài học rút ra từ case study

- SHA-256 là hàm băm mật mã nhanh, không phải password KDF. Thêm salt giúp chống bảng tra cứu dùng chung nhưng không làm SHA-256 đủ chậm cho lưu mật khẩu.
- Hash một chiều không thể được chuyển thành Argon2id của cùng mật khẩu nếu không có mật khẩu gốc.
- Rehash sau login thành công là cách migration tự nhiên cho tài khoản đang hoạt động.
- Tài khoản không hoạt động cần thời hạn và chính sách reset rõ ràng.
- Ứng dụng phải đọc scheme tường minh và chỉ ghi profile hiện hành.
- CAS, transaction và xử lý lỗi giúp tránh mất verifier khi nhiều request xảy ra đồng thời.
- KDF mới tăng chi phí tài nguyên; benchmark, rate limit và giới hạn concurrency là một phần của migration.
- Rollback phải giữ khả năng đọc verifier mới; không quay về binary chỉ hiểu SHA-256.
- Nếu có bằng chứng hash đã bị đánh cắp, migration thường lệ không thay thế quy trình ứng phó sự cố và reset mật khẩu.

## Checklist thực hiện

- [ ] Xác nhận chính xác thuật toán, encoding và định dạng SHA-256 legacy.
- [ ] Kiểm kê tài khoản, shard, service account, SSO và các đường ghi mật khẩu.
- [ ] Chọn profile KDF mới dựa trên benchmark và phê duyệt.
- [ ] Thiết kế metadata scheme/version rõ ràng cho từng verifier.
- [ ] Triển khai dual-read và new-write; không tạo thêm SHA-256.
- [ ] Kiểm tra giới hạn parser và tham số trước khi chạy KDF.
- [ ] Kiểm thử rehash sau login thành công và CAS khi có concurrent login.
- [ ] Kiểm tra lỗi ghi mới không làm mất verifier cũ.
- [ ] Giới hạn request, concurrency và hàng đợi trước KDF.
- [ ] Kiểm tra account enumeration qua nội dung, status, timing và side effect.
- [ ] Lập cohort dormant, high-risk, disabled và kế hoạch reset.
- [ ] Theo dõi profile distribution, rehash failures, p95/p99, CPU và RAM.
- [ ] Kiểm tra mọi endpoint register/change/reset và job nền chỉ ghi profile mới.
- [ ] Xác nhận rollback dùng phiên bản vẫn đọc được Argon2id.
- [ ] Chỉ gỡ legacy verifier sau khi đạt tiêu chí hoàn tất và có bằng chứng.

## Tự kiểm tra

**1. Vì sao SHA-256 trực tiếp không phù hợp để lưu mật khẩu?**

SHA-256 rất nhanh và không có chi phí bộ nhớ/thời gian được thiết kế để làm chậm việc đoán mật khẩu. Khi database bị lộ, kẻ tấn công có thể thử số lượng lớn dự đoán ngoại tuyến. Salt riêng giúp chống bảng tra cứu dùng chung nhưng không thay thế password KDF.

**2. Vì sao không thể lấy digest SHA-256 cũ rồi tạo Argon2id cho cùng mật khẩu?**

Digest là kết quả một chiều; không thể suy ra mật khẩu gốc từ nó. Muốn tạo Argon2id verifier tương ứng với mật khẩu ban đầu, ứng dụng cần mật khẩu rõ do người dùng nhập khi đăng nhập thành công hoặc đặt lại mật khẩu.

**3. Khi nào nên rehash tài khoản legacy?**

Ngay sau khi ứng dụng xác minh thành công mật khẩu bằng đúng quy tắc legacy. Khi đó ứng dụng có mật khẩu trong bộ nhớ để tạo Argon2id verifier với salt mới và cập nhật bản ghi có điều kiện.

**4. Nếu rehash thất bại sau khi mật khẩu đã được xác minh đúng, có nên xóa hash cũ không?**

Không. Giữ verifier cũ nếu cập nhật mới chưa thành công, ghi nhận lỗi và tiếp tục theo chính sách đã phê duyệt. Không để lỗi migration phá hủy khả năng xác minh hiện tại.

**5. Vì sao rollback không thể quay về ứng dụng chỉ biết SHA-256?**

Các tài khoản đã chuyển sang Argon2id không còn verifier SHA-256. Ứng dụng cũ sẽ không thể xác minh chúng. Phiên bản rollback phải tiếp tục đọc được cả scheme legacy và scheme mới.

**6. Tài khoản không đăng nhập trong nhiều tháng được migration thế nào?**

Không thể rehash tự động từ digest cũ sang hash mới tương ứng với mật khẩu gốc. Cần thông báo, đặt thời hạn và yêu cầu reset mật khẩu khi người dùng quay lại; tài khoản rủi ro cao có thể cần reset sớm hơn.

**7. Nếu database SHA-256 đã bị sao chép trước migration, rehash sau login có bảo vệ bản sao đó không?**

Không. Bản sao cũ vẫn chứa SHA-256 và có thể tiếp tục bị dò đoán ngoại tuyến. Cần đánh giá sự cố, xác định cohort bị ảnh hưởng, buộc reset mật khẩu khi phù hợp và thu hồi session/token có nguy cơ bị chiếm.


