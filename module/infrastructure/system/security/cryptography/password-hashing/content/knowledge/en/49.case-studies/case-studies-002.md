# Đăng nhập dùng Argon2id

## Mục tiêu

Case study này mô phỏng quá trình một nền tảng dịch vụ chuyển luồng đăng nhập từ cách lưu mật khẩu cũ sang Argon2id. Qua tình huống, bạn sẽ thấy cách chọn tham số bằng benchmark, tạo và xác minh hash, giới hạn tài nguyên, nâng cấp hash khi đăng nhập thành công và theo dõi quá trình chuyển đổi.

Bạn cần phân biệt ba lớp bảo vệ: chính sách mật khẩu giúp người dùng chọn bí mật khó đoán; password hashing làm chậm việc thử đoán ngoại tuyến nếu database bị lấy cắp; kiểm soát đăng nhập như rate limit và MFA giảm khả năng lạm dụng trực tuyến. Argon2id giải quyết lớp lưu trữ mật khẩu, không thay thế hai lớp còn lại.

## 1. Bối cảnh: hệ thống đăng nhập cũ

Nền tảng giả định trong bài có 180.000 tài khoản đang hoạt động và một API đăng nhập dùng chung cho web, ứng dụng di động và một số tích hợp đối tác. Hệ thống được xây dựng từ nhiều năm trước. Mật khẩu được lưu bằng SHA-256 một lần với salt dùng chung được cấu hình ở cấp ứng dụng. Dịch vụ không có cơ chế phân loại phiên bản hash, không đo riêng thời gian xác minh và chưa có quy trình nâng cấp hash.

Cách lưu cũ có ba vấn đề chính:

- SHA-256 là hàm hash nhanh, phù hợp với mục đích khác nhưng không được thiết kế để làm chậm việc đoán mật khẩu.
- Salt dùng chung khiến các tài khoản có cùng mật khẩu tạo ra cùng kết quả hash và không ngăn được việc dùng lại một bảng tra cứu cho toàn bộ tài khoản.
- Hệ thống không có metadata rõ ràng để biết bản ghi nào đã được nâng cấp, bản ghi nào còn dùng định dạng cũ.

Đội bảo mật đề xuất chuyển sang Argon2id. Mục tiêu là tạo hash mới theo chính sách hiện tại, vẫn xác minh được credential cũ trong thời gian chuyển đổi và nâng cấp từng tài khoản khi người dùng đăng nhập thành công. Các tài khoản không đăng nhập trong thời hạn chuyển đổi sẽ được xử lý theo chính sách reset đã được phê duyệt.

### Yêu cầu của hệ thống

| Yêu cầu | Mục tiêu trong case study |
|---|---|
| Số tài khoản | 180.000 |
| Đường đăng nhập | Web, mobile và API đối tác |
| Thuật toán mới | Argon2id |
| Dữ liệu cũ | SHA-256 một lần với salt dùng chung |
| Khả năng tương thích | Xác minh hash cũ trong giai đoạn chuyển đổi |
| Tài nguyên | Mỗi pod có giới hạn bộ nhớ và số phép xác minh đồng thời |
| Trải nghiệm | Không yêu cầu tất cả người dùng đổi mật khẩu ngay khi bắt đầu migration |
| Giám sát | Theo dõi tỷ lệ hash theo policy, độ trễ, lỗi xác minh và tiến độ rehash |

Các số liệu tài khoản và giới hạn vận hành ở đây là giả định để minh họa. Khi triển khai thật, đội dự án phải thay bằng lưu lượng, cấu hình máy và mục tiêu dịch vụ đã đo.

## 2. Thiết kế đích và quyết định kỹ thuật

Đội chọn Argon2id vì đây là biến thể kết hợp các đặc tính bảo vệ trước tấn công theo thời gian và truy cập bộ nhớ. Argon2id được thiết kế cho password hashing và có thể điều chỉnh memory cost, time cost và parallelism. Với hệ thống mới, thư viện sẽ tạo salt ngẫu nhiên riêng cho từng mật khẩu và lưu kết quả ở định dạng tự mô tả.

Argon2id không phải mã hóa và không có khóa giải mã để khôi phục mật khẩu gốc. Khi người dùng đăng nhập, ứng dụng đưa mật khẩu vừa nhập và các tham số được lưu vào hàm xác minh để kiểm tra phỏng đoán. scrypt cũng là lựa chọn memory-hard; bcrypt và PBKDF2 chủ yếu điều chỉnh chi phí theo cost hoặc số vòng lặp. Đội chọn Argon2id vì chính sách mới ưu tiên khả năng tăng chi phí bộ nhớ và thư viện đã chọn đáp ứng yêu cầu tương thích của nền tảng.

Định dạng PHC thường có cấu trúc như sau:

~~~text
$argon2id$v=19$m=65536,t=3,p=1$<salt>$<digest>
~~~

Trong ví dụ:

- argon2id là tên biến thể.
- v=19 là phiên bản thuật toán được mã hóa trong chuỗi.
- m=65536 là memory cost tính theo KiB, tương đương 64 MiB.
- t=3 là time cost.
- p=1 là parallelism.
- Phần salt và digest là các dữ liệu được mã hóa theo định dạng PHC.

Đây là cấu hình minh họa cho quá trình benchmark, không phải bộ tham số phù hợp cho mọi hệ thống. Đội không tự tạo salt, không tự ghép chuỗi PHC và không tự triển khai Argon2id. Thư viện password hashing được phê duyệt chịu trách nhiệm tạo salt, mã hóa kết quả và xác minh.

### Registry chính sách

Đội tạo registry có phiên bản bất biến:

| Policy ID | Thuật toán | Tham số | Trạng thái |
|---|---|---|---|
| legacy-sha256-v1 | SHA-256 một lần, salt dùng chung | Theo định dạng cũ | Chỉ xác minh trong thời gian chuyển đổi |
| pwd-argon2id-v1 | Argon2id v=19 | m=65536 KiB, t=3, p=1 | Chính sách tạo hash mới trong giai đoạn đầu |
| pwd-argon2id-v2 | Argon2id v=19 | Tham số được tăng sau benchmark tiếp theo | Chưa bật, chờ đánh giá và phê duyệt |

Mã policy không thay thế thông tin trong chuỗi hash. Nó giúp ứng dụng và báo cáo vận hành nhận diện một cấu hình đã được phê duyệt. Nếu tham số thay đổi, đội tạo policy ID mới; không âm thầm thay đổi ý nghĩa của policy cũ.

Registry cũng xác định các định dạng được phép xác minh, giới hạn trên của tham số và phiên bản thư viện tương ứng. Khi đọc hash từ database, ứng dụng phải parse bằng API của thư viện, ánh xạ vào registry và kiểm tra tham số trước khi chạy phép xác minh. Một chuỗi hash có tham số bất thường không được phép buộc dịch vụ cấp phát bộ nhớ hoặc CPU không giới hạn.

## 3. Benchmark để chọn tham số

Đội triển khai benchmark trên staging có cấu hình gần production. Họ đo riêng thao tác tạo hash và xác minh, với tải đồng thời dự kiến. Kết quả giả định:

| Cấu hình thử | Độ trễ verify p95 | Bộ nhớ cho mỗi phép tính theo cấu hình | Nhận xét |
|---|---:|---:|---|
| m=32768 KiB, t=3, p=1 | 105 ms | 32 MiB | Nhanh hơn, nhưng chi phí bộ nhớ thấp hơn mục tiêu ban đầu |
| m=65536 KiB, t=3, p=1 | 215 ms | 64 MiB | Đạt ngân sách độ trễ thử nghiệm |
| m=131072 KiB, t=3, p=1 | 430 ms | 128 MiB | Vượt ngân sách p95 trong tải dự kiến |

Đây là kết quả giả định của một môi trường thử nghiệm cụ thể. Không suy ra rằng một cấu hình luôn có các độ trễ này trên máy khác.

Đội chọn cấu hình 64 MiB, ba lượt và parallelism một làm điểm bắt đầu. Với 12 phép xác minh chạy đồng thời trên một pod, phần bộ nhớ dành cho Argon2id có thể xấp xỉ 12 × 64 MiB = 768 MiB, chưa tính bộ nhớ của tiến trình, request, runtime và các dịch vụ khác. Do đó, đội đặt giới hạn số phép tính đồng thời và theo dõi bộ nhớ thực tế.

### Quyết định về concurrency

Argon2id cố ý tiêu tốn bộ nhớ. Nếu API nhận quá nhiều request cùng lúc, nhiều phép tính có thể làm pod hết bộ nhớ và gây ảnh hưởng tới toàn bộ dịch vụ. Đội thực hiện:

- Giới hạn số phép hash/verify đang chạy trên mỗi pod bằng semaphore hoặc worker pool.
- Giới hạn độ dài đầu vào trước khi gọi thư viện.
- Áp dụng rate limit theo tài khoản, nguồn và các tín hiệu rủi ro.
- Đặt hàng đợi có giới hạn và trả lỗi có thể thử lại khi hệ thống quá tải.
- Theo dõi bộ nhớ, CPU, số phép tính đang chạy và thời gian chờ trong hàng đợi.

Không giảm memory cost hoặc time cost một cách tự động khi tải tăng. Nếu ngân sách tài nguyên không đủ, đội phải điều chỉnh năng lực, concurrency hoặc kế hoạch triển khai rồi benchmark lại.

## 4. Mô hình lưu credential

Bảng credential của hệ thống lưu một bản ghi cho mỗi tài khoản:

| Trường | Ý nghĩa |
|---|---|
| account_id | ID tài khoản |
| password_hash | Chuỗi hash đã mã hóa theo định dạng thư viện |
| hash_policy | Mã policy dùng để tạo hash |
| password_changed_at | Thời điểm đổi mật khẩu gần nhất |
| credential_updated_at | Thời điểm bản ghi credential được cập nhật |

Với Argon2id, chuỗi PHC thường đã chứa thuật toán, phiên bản, tham số, salt và digest. Trường hash_policy là metadata phục vụ quản trị, báo cáo và rollout. Nếu lưu cả hai, ứng dụng cần bảo đảm chúng nhất quán.

Khi tạo hash mới hoặc nâng cấp hash, cập nhật password_hash và hash_policy trong cùng transaction. Không ghi giá trị hash, salt hoặc mật khẩu vào log. Quyền đọc bảng credential, replica, backup và bản export phải được giới hạn và có audit.

## 5. Luồng đăng ký và tạo hash mới

Khi người dùng đăng ký, máy chủ kiểm tra chính sách mật khẩu trước khi gọi Argon2id. Giao diện cho phép dùng password manager, dán mật khẩu và passphrase. Backend kiểm tra độ dài, blocklist và giới hạn đầu vào; không bắt buộc mẫu ký tự hình thức nếu chính sách không có căn cứ yêu cầu.

Pseudocode:

~~~python
def register(account_id, password):
    if not password_length_is_allowed(password):
        return validation_error("password_length")

    if password_is_blocklisted(password, account_id):
        return validation_error("password_not_allowed")

    encoded_hash = password_hasher.hash(
        password,
        policy=POLICY_ARGON2ID_V1,
    )

    credential_store.create(
        account_id=account_id,
        password_hash=encoded_hash,
        hash_policy=POLICY_ARGON2ID_V1.id,
    )

    return registration_success()
~~~

Các hàm trong ví dụ là abstraction của ứng dụng, không phải tên API bắt buộc của một thư viện cụ thể. Thư viện phải tự sinh salt ngẫu nhiên mới cho mỗi lần tạo hash. Bản ghi và policy ID được lưu nguyên tử để tránh trường hợp hash mới đi cùng metadata cũ.

Nếu lưu trữ thất bại, ứng dụng không được trả về thông báo đăng ký thành công. Lỗi cần được ghi nhận bằng mã đã chuẩn hóa, không ghi request body hoặc mật khẩu.

## 6. Luồng đăng nhập trong giai đoạn chuyển đổi

Trong giai đoạn migration, hệ thống phải xác minh được cả credential cũ và mới. Đường đi chung:

1. Nhận request và áp dụng rate limit.
2. Tra cứu tài khoản bằng định danh đã chuẩn hóa theo chính sách.
3. Đọc hash và metadata policy.
4. Parse định dạng bằng thư viện đã phê duyệt.
5. Kiểm tra thuật toán, policy và giới hạn tham số.
6. Xác minh mật khẩu.
7. Nếu thành công, kiểm tra có cần rehash sang policy hiện tại không.
8. Cập nhật hash mới theo thao tác có điều kiện.
9. Tạo phiên theo chính sách MFA và rủi ro của tài khoản.

Đối với bản ghi legacy, hệ thống gọi verifier tương thích với đúng định dạng cũ. Verifier phải tái hiện chính xác cách hệ thống cũ tạo đầu vào, thứ tự ghép mật khẩu và salt, encoding và cách biểu diễn digest. Đội tạo test vector tổng hợp từ triển khai cũ để xác nhận kết quả. Nếu không xác định được chính xác định dạng hoặc không thể xác minh đáng tin cậy, tài khoản cần đi qua quy trình khôi phục/reset đã phê duyệt; không đoán cách tạo hash. Chỉ sau khi mật khẩu được xác minh thành công, ứng dụng mới có mật khẩu gốc trong bộ nhớ request để tạo hash Argon2id. Không thể lấy chuỗi SHA-256 cũ rồi băm lại bằng Argon2id để tạo credential tương đương.

### Pseudocode xác minh và nâng cấp

~~~python
def login(account_name, submitted_password):
    account = account_store.find_by_name(account_name)

    if account is None:
        # Optional dummy verification reduces obvious timing differences.
        password_hasher.verify(DUMMY_ARGON2ID_HASH, submitted_password)
        return generic_login_failure()

    stored_hash = account.password_hash
    policy = policy_registry.resolve(account.hash_policy)

    if policy is None or not policy.accepts(stored_hash):
        security_events.record(
            event="auth.password.verify",
            outcome="error",
            reason="unsupported_hash_policy",
        )
        return generic_login_failure()

    if policy.is_legacy:
        verified = legacy_verifier.verify(
            stored_hash,
            submitted_password,
        )
    else:
        parsed = password_hasher.inspect(stored_hash)

        if not safe_hash_parameters(parsed, policy):
            security_events.record(
                event="auth.password.verify",
                outcome="error",
                reason="invalid_hash_parameters",
            )
            return generic_login_failure()

        verified = password_hasher.verify(
            stored_hash,
            submitted_password,
        )

    if not verified:
        record_failed_attempt(account.id)
        return generic_login_failure()

    if policy_registry.needs_upgrade(account.hash_policy):
        replacement = password_hasher.hash(
            submitted_password,
            policy=POLICY_ARGON2ID_V1,
        )

        updated = credential_store.compare_and_swap(
            account_id=account.id,
            expected_hash=stored_hash,
            new_hash=replacement,
            new_policy=POLICY_ARGON2ID_V1.id,
        )

        if not updated:
            latest = credential_store.get_hash(account.id)
            if latest is None or not verify_with_registered_policy(
                latest.hash_policy,
                latest.password_hash,
                submitted_password,
            ):
                return generic_login_failure()

    return complete_mfa_and_create_session(account)
~~~

Đây là pseudocode mô tả logic. Các hàm parse, verify, compare-and-swap, ghi sự kiện và tạo phiên phải được triển khai bằng API đã review và kiểm thử. Trong code thực tế, lỗi định dạng và lỗi lưu trữ cần được phân loại riêng, nhưng thông báo gửi cho người chưa xác thực phải tránh tiết lộ thông tin nội bộ.

Thao tác cập nhật có điều kiện chỉ cập nhật khi hash hiện tại vẫn bằng giá trị đã xác minh. Điều này tránh ghi đè mật khẩu vừa được đổi ở request khác. Nếu cập nhật thất bại vì credential đã thay đổi, đọc lại bản ghi và xác minh lại theo policy hiện tại trước khi cấp phiên. Không ghi đè mù quáng.

### Tại sao có dummy verification?

Nếu tài khoản không tồn tại thì hệ thống có thể trả lời nhanh hơn nhiều so với trường hợp phải chạy Argon2id. Kẻ tấn công có thể khai thác chênh lệch thời gian để suy đoán tài khoản tồn tại. Một lần verify trên hash giả được tạo sẵn, dùng cùng policy và tham số an toàn, có thể giảm chênh lệch rõ rệt. Đây là biện pháp bổ trợ, không phải bảo đảm thời gian tuyệt đối bằng nhau; chỉ thực hiện sau rate limit, có giới hạn concurrency và cần benchmark để tránh tạo thêm bề mặt từ chối dịch vụ.

## 7. Rehash on login và nhóm tài khoản không hoạt động

Sau khi người dùng đăng nhập đúng bằng hash cũ, hệ thống tạo hash Argon2id mới. Rehash chỉ xảy ra sau xác minh thành công. Hash mới có salt mới do thư viện sinh tự động. Sau cập nhật, bản ghi được đánh dấu policy hiện tại.

Có hai nhóm cần theo dõi:

- Tài khoản đã đăng nhập: có cơ hội được nâng cấp tự động trong lần đăng nhập thành công.
- Tài khoản không đăng nhập: tiếp tục giữ hash cũ cho tới khi người dùng quay lại hoặc chính sách chuyển đổi yêu cầu reset.

Đội không nên tuyên bố migration hoàn tất chỉ vì tỷ lệ rehash thành công cao. Inventory mới là phép đo trạng thái hash còn lưu. Với tài khoản không hoạt động, xác định thời hạn hỗ trợ định dạng cũ, mức rủi ro, cách thông báo và quy trình khôi phục. Nếu dữ liệu legacy yếu hoặc có dấu hiệu bị lộ, có thể cần yêu cầu reset mật khẩu cho nhóm bị ảnh hưởng thay vì chờ đăng nhập tự nhiên.

### Theo dõi tiến độ

Giả sử inventory đầu kỳ có 180.000 credential trong cùng một cohort tài khoản được theo dõi:

| Policy | Số tài khoản đầu kỳ | Số tài khoản sau 30 ngày |
|---|---:|---:|
| legacy-sha256-v1 | 180.000 | 121.000 |
| pwd-argon2id-v1 | 0 | 59.000 |
| Tổng | 180.000 | 180.000 |

Số liệu minh họa cho thấy 59.000 tài khoản đã được nâng cấp. Còn 121.000 bản ghi legacy. Cần kiểm tra thêm số tài khoản mới, reset mật khẩu, tài khoản bị vô hiệu hóa và thay đổi phạm vi để diễn giải chính xác. Tỷ lệ nâng cấp không thay thế việc đánh giá rủi ro của các bản ghi còn lại.

## 8. Bảo vệ luồng đăng nhập trực tuyến

Argon2id làm chậm việc thử đoán từ bản sao hash, nhưng kẻ tấn công vẫn có thể gửi mật khẩu đoán trực tiếp vào API đăng nhập. Do đó, dịch vụ kết hợp:

- Rate limit theo tài khoản, IP hoặc nguồn, thiết bị và tín hiệu rủi ro.
- Phát hiện nhiều tài khoản bị thử từ một nguồn và một tài khoản bị thử từ nhiều nguồn.
- MFA hoặc step-up authentication cho hành vi đăng nhập rủi ro.
- Thông báo lỗi tổng quát để tránh tiết lộ tài khoản có tồn tại hay không.
- Giới hạn concurrency và hàng đợi cho các phép tính Argon2id.
- Cơ chế chống bot phù hợp với rủi ro và trải nghiệm người dùng.

Tránh khóa tài khoản cứng chỉ dựa trên số lần thất bại. Kẻ tấn công có thể cố ý làm người dùng hợp lệ bị khóa. Ưu tiên giới hạn theo cửa sổ thời gian, tăng dần độ khó, xác minh bổ sung và giám sát. Các ngưỡng cần dựa trên baseline của dịch vụ.

Nếu database credential bị lấy cắp, Argon2id không ngăn kẻ tấn công chạy thử đoán trên bản sao đó. Salt giúp mỗi bản ghi có đầu vào riêng, còn memory cost và time cost làm tăng chi phí mỗi lần thử. Khả năng chống chịu còn phụ thuộc độ khó đoán của mật khẩu, tham số thực tế, việc bảo vệ pepper nếu có và quyền truy cập vào backup hoặc bản export.

## 9. Giám sát sau khi triển khai

Đội tạo dashboard cho cả chất lượng xác minh và tiến độ migration. Các metric ví dụ:

~~~text
password_verify_total{policy="pwd-argon2id-v1",result="success"} 8200
password_verify_duration_seconds_bucket{policy="pwd-argon2id-v1",le="0.25"} 7900
password_hash_inflight{service="identity-api"} 6
password_rehash_total{from_policy="legacy-sha256-v1",to_policy="pwd-argon2id-v1",result="success"} 410
password_hash_parse_error_total{reason="unsupported_format"} 0
password_hash_inventory{policy="legacy-sha256-v1"} 121000
~~~

Các con số là dữ liệu minh họa. Metric inventory là gauge từ báo cáo tổng hợp; counter ghi nhận sự kiện tích lũy. Nhãn phải có tập giá trị nhỏ như policy, thuật toán và kết quả. Không dùng email, user ID, IP, salt, digest hoặc toàn bộ chuỗi hash làm nhãn metric.

Theo dõi tối thiểu:

| Chỉ số | Ý nghĩa | Khi cần điều tra |
|---|---|---|
| p50/p95/p99 verify | Độ trễ xác minh | Tăng đột ngột sau rollout hoặc vượt ngân sách |
| CPU và bộ nhớ | Tài nguyên của Argon2id | Bộ nhớ gần giới hạn, OOM hoặc CPU bão hòa |
| Số phép tính đồng thời | Mức tải đang chạy | Vượt concurrency đã cấu hình |
| Queue wait và timeout | Áp lực hàng đợi | Thời gian chờ tăng hoặc request timeout |
| Inventory theo policy | Số hash đang lưu | Legacy không giảm hoặc xuất hiện policy lạ |
| Rehash success/failure | Kết quả nâng cấp | Lỗi lưu trữ hoặc CAS tăng |
| Parse/verify error | Dữ liệu hoặc định dạng bất thường | Có hash không hỗ trợ, tham số ngoài allowlist |

Log chỉ ghi metadata cần thiết như policy, thuật toán, outcome, reason, request ID giả danh và thời gian xử lý. Không ghi password, encoded hash, salt, digest, token hay nội dung request body. Các dashboard phải tránh dữ liệu định danh trực tiếp và có quyền truy cập theo vai trò.

## 10. Kiểm thử trước và sau rollout

Đội kiểm thử trên môi trường staging bằng tài khoản synthetic, fixture và mật khẩu giả. Bộ kiểm thử cần bao phủ:

| Trường hợp | Kết quả mong đợi |
|---|---|
| Đăng ký mật khẩu mới | Hash được tạo bằng Argon2id và policy hiện tại |
| Hai tài khoản dùng cùng mật khẩu | Hash khác nhau do salt riêng |
| Đăng nhập bằng mật khẩu đúng | Xác minh thành công |
| Đăng nhập bằng mật khẩu sai | Xác minh thất bại |
| Hash legacy hợp lệ | Xác minh được trong thời gian chuyển đổi |
| Đăng nhập thành công bằng hash legacy | Rehash sang Argon2id và cập nhật policy |
| Đăng nhập sai bằng hash legacy | Không rehash |
| Hash không hỗ trợ | Từ chối có kiểm soát và ghi sự kiện an toàn |
| Tham số hash vượt giới hạn | Từ chối trước khi chạy phép tính tốn tài nguyên |
| Hai request đổi mật khẩu đồng thời | Không ghi đè credential mới hơn |
| Tải đăng nhập cao | Concurrency và memory budget được giữ trong giới hạn |
| Log và telemetry | Không có mật khẩu hoặc dữ liệu hash |

Sau rollout theo giai đoạn, theo dõi lỗi xác minh, độ trễ, memory pressure, tỷ lệ rehash và inventory. Nếu p95 tăng bất thường hoặc có OOM, giảm concurrency hoặc tạm dừng rollout để điều tra. Không thay tham số policy trong lúc triển khai mà không tạo phiên bản mới và chạy lại benchmark.

## 11. Sự cố giả định: database credential bị đọc trái phép

Hai tuần sau rollout, hệ thống phát hiện một tài khoản dịch vụ có quyền đọc bảng credential đã được sử dụng từ một môi trường không thường lệ. Đội chưa xác nhận dữ liệu đã bị export, nhưng phải xem đây là sự cố cần điều tra.

Các bước xử lý:

1. Bảo toàn audit log của database, IAM, backup, snapshot, object storage và secret manager.
2. Xác định danh tính, thời gian, truy vấn và phạm vi bản ghi có thể đã bị đọc.
3. Kiểm tra liệu hash, metadata, bản sao lưu hoặc pepper có thể đã bị truy cập.
4. Thu hồi quyền hoặc credential của tài khoản dịch vụ bị nghi ngờ và khắc phục đường truy cập.
5. Đánh giá tài khoản dùng policy cũ và mới theo mức độ phơi nhiễm.
6. Nếu có bằng chứng hash bị lấy, xác định nhóm cần reset mật khẩu và thu hồi phiên.
7. Theo dõi đăng nhập thành công bất thường, MFA, thay đổi thông tin khôi phục và hoạt động sau đăng nhập.
8. Ghi lại phạm vi, bằng chứng, quyết định, người chịu trách nhiệm và thời hạn xử lý.

Rehash on login không xóa được bản sao hash mà kẻ tấn công có thể đã lấy trước đó. Nếu mật khẩu đã bị đoán từ bản sao, việc ứng dụng lưu hash mới không thay đổi mật khẩu người dùng. Cần đánh giá đổi mật khẩu, thu hồi phiên và các biện pháp xử lý theo phạm vi ảnh hưởng.

## 12. Kế hoạch rollout và tiêu chí kết thúc migration

Đội triển khai theo các giai đoạn:

| Giai đoạn | Công việc | Điều kiện chuyển tiếp |
|---|---|---|
| 1. Chuẩn bị | Chọn thư viện, policy, benchmark và test vector | Review và kiểm thử đạt |
| 2. Dual verify | Ứng dụng xác minh cả hash legacy và Argon2id | Test tương thích và quan sát staging đạt |
| 3. New hash | Đăng ký, đổi và reset tạo Argon2id | Lỗi và độ trễ trong ngân sách |
| 4. Rehash on login | Nâng cấp credential cũ khi xác minh thành công | Inventory giảm và CAS hoạt động đúng |
| 5. Xử lý tài khoản không hoạt động | Thông báo, reset hoặc áp dụng thời hạn hỗ trợ | Có kế hoạch và bằng chứng hoàn tất |
| 6. Loại bỏ legacy | Gỡ verifier cũ và policy legacy | Inventory legacy bằng 0 hoặc ngoại lệ đã được xử lý theo phê duyệt |

Trước khi loại bỏ verifier legacy, đội cần đối chiếu inventory và kiểm tra mọi nguồn lưu credential trong phạm vi. Bản sao backup có thể vẫn chứa hash cũ; chúng cần được bảo vệ theo chính sách lưu trữ và thời hạn retention. Không xóa hoặc bỏ qua backup chỉ để làm số liệu inventory hiện tại về 0.

Tiêu chí hoàn tất gồm: mọi credential đang hoạt động dùng policy được phê duyệt; không còn bản ghi legacy chưa có phương án xử lý; verifier cũ được gỡ theo change record; dashboard và cảnh báo hoạt động; backup và quyền truy cập đã được rà soát; tài liệu vận hành được cập nhật.

## 13. Những quyết định cần giải thích trong review

Khi trình bày case study, người thực hiện cần giải thích được:

1. Vì sao SHA-256 một lần không phù hợp để lưu mật khẩu?
2. Argon2id giải quyết nguy cơ nào khi database credential bị lộ?
3. Vì sao memory cost ảnh hưởng tới concurrency và khả năng chịu tải?
4. Tại sao salt phải khác nhau cho từng lần tạo hash?
5. Vì sao không thể chuyển hash cũ sang Argon2id bằng cách băm lại chuỗi hash?
6. Tại sao chỉ rehash sau khi mật khẩu được xác minh thành công?
7. Vì sao cần cập nhật credential có điều kiện khi có request đồng thời?
8. Làm thế nào để xử lý tài khoản không hoạt động?
9. Những metric nào cho thấy dịch vụ đang quá tải?
10. Nếu nghi ngờ hash bị lấy cắp, vì sao phải xem xét reset mật khẩu và thu hồi phiên thay vì chỉ rehash?

Một câu trả lời tốt cần liên hệ quyết định với bằng chứng: kết quả benchmark, registry policy, test report, inventory, metric độ trễ và audit log. Không chỉ nêu tên Argon2id rồi kết luận hệ thống an toàn.

## 14. Checklist triển khai

- [ ] Có registry policy bất biến và cấu hình Argon2id được phê duyệt.
- [ ] Thư viện tự sinh salt ngẫu nhiên riêng và định dạng hash có thể xác minh.
- [ ] Tham số được benchmark trên hạ tầng gần production.
- [ ] Có giới hạn concurrency, memory budget và đầu vào.
- [ ] Hash và metadata policy được cập nhật nguyên tử.
- [ ] Hỗ trợ xác minh legacy có thời hạn và chủ sở hữu.
- [ ] Rehash chỉ diễn ra sau xác minh thành công.
- [ ] Cập nhật hash dùng thao tác có điều kiện và xử lý xung đột.
- [ ] Rate limit, MFA và thông báo lỗi chống dò tài khoản được áp dụng.
- [ ] Metrics không chứa dữ liệu định danh hoặc bí mật.
- [ ] Có kế hoạch cho tài khoản không hoạt động và backup cũ.
- [ ] Có quy trình xử lý khi nghi ngờ database hash bị lấy cắp.

Case study cho thấy triển khai Argon2id là một thay đổi xuyên suốt từ thư viện, cấu hình, database, luồng đăng nhập đến giám sát và ứng phó sự cố. Khi tham số được benchmark, salt được sinh riêng, hash được xác minh bằng thư viện tin cậy và migration được theo dõi bằng inventory, hệ thống có thể nâng mức bảo vệ mật khẩu mà vẫn duy trì khả năng đăng nhập cho tài khoản hiện hữu.
