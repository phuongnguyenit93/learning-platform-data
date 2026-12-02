# Case study: Nâng cấp PBKDF2 cho hệ thống cũ

Một hệ thống quản lý khách hàng đã hoạt động nhiều năm và đang lưu mật khẩu bằng PBKDF2. Ứng dụng vẫn xác minh được mật khẩu, nhưng profile hiện tại được thiết lập từ lâu, một số tài khoản dùng PRF cũ, tham số không đồng nhất giữa các giai đoạn triển khai và tài liệu vận hành không mô tả rõ cách nâng cấp verifier. Đội kỹ thuật cần cải thiện khả năng chống dò đoán ngoại tuyến mà không làm người dùng mất quyền truy cập hoặc gây quá tải dịch vụ đăng nhập.

Đây là tình huống thường gặp khi một hệ thống legacy vẫn phải duy trì tương thích với nền tảng cũ, thư viện mật mã đã được phê duyệt hoặc yêu cầu sử dụng mô-đun mật mã được kiểm định. PBKDF2 có thể là lựa chọn phù hợp trong những ràng buộc đó, nhưng đội vận hành cần hiểu rõ giới hạn của nó, quản lý tham số có phiên bản và có kế hoạch chuyển đổi credential theo thời gian.

## 1. Bối cảnh và mục tiêu

### 1.1. Bối cảnh giả định

Case study sử dụng một hệ thống giả lập với các đặc điểm sau:

- Ứng dụng web có hàng trăm nghìn tài khoản, được triển khai trên nhiều máy chủ.
- Cơ sở dữ liệu lưu password verifier thay vì mật khẩu có thể giải mã.
- Các phiên bản cũ đã tạo verifier PBKDF2 với những PRF và iteration count khác nhau.
- Một số tài khoản đăng nhập thường xuyên; một nhóm lớn đã lâu không hoạt động.
- Dịch vụ xác minh mật khẩu phải đáp ứng SLO đăng nhập và chạy trong môi trường có giới hạn CPU.
- Tổ chức có yêu cầu tương thích với thư viện hoặc mô-đun mật mã được phê duyệt ở một số môi trường.

Các con số, tên profile và dữ liệu trong bài chỉ minh họa cách ra quyết định. Chúng không phải cấu hình bảo mật áp dụng chung. Đội triển khai phải dùng chính sách mật khẩu, tiêu chuẩn mật mã, benchmark và giới hạn tài nguyên đã được phê duyệt cho môi trường của mình.

### 1.2. Mục tiêu

Đội dự án thống nhất các mục tiêu sau:

1. Xác định chính xác các dạng verifier PBKDF2 đang tồn tại và cách xác minh từng dạng.
2. Thiết lập một profile PBKDF2 hiện hành có PRF, iteration count, salt và độ dài đầu ra rõ ràng.
3. Nâng cấp verifier khi người dùng đăng nhập thành công, không cần biết hoặc lưu lại mật khẩu plaintext.
4. Đánh giá khả năng chuyển một phần hoặc toàn bộ hệ thống sang Argon2id nếu ràng buộc nền tảng cho phép.
5. Bảo vệ SLO, tránh quá tải khi tăng chi phí KDF và tránh ghi đè credential mới trong các yêu cầu đồng thời.
6. Có chính sách cho tài khoản không hoạt động, verifier lỗi định dạng và các trường hợp không thể tiếp tục xác minh.
7. Thu thập bằng chứng để chứng minh migration diễn ra đúng, có thể truy vết và không làm lộ bí mật.

## 2. PBKDF2 hoạt động như thế nào?

PBKDF2 là hàm dẫn xuất khóa dựa trên password, salt, PRF và số vòng lặp. Trong trường hợp lưu mật khẩu, đầu ra được dùng làm password verifier. PBKDF2 thường được cấu hình với HMAC-SHA-256 hoặc HMAC-SHA-512 làm PRF, tùy chính sách và khả năng của thư viện.

Ở mức khái niệm:

```text
verifier = PBKDF2(
    password_bytes,
    salt,
    iteration_count,
    prf,
    derived_key_length
)
```

Mỗi vòng lặp làm tăng chi phí tính toán của một lần đoán mật khẩu. Khi cơ sở dữ liệu verifier bị đánh cắp, kẻ tấn công có thể thử các mật khẩu dự đoán ngoại tuyến; iteration count lớn hơn làm mỗi lần thử tốn thời gian hơn. Salt ngẫu nhiên riêng cho từng credential ngăn việc dùng chung bảng tra cứu và khiến cùng một mật khẩu không tạo ra cùng verifier ở các tài khoản khác nhau.

PBKDF2 chủ yếu tăng chi phí CPU. Nó không được thiết kế memory-hard như Argon2id hoặc scrypt. Vì vậy, khi phần cứng của kẻ tấn công có khả năng chạy nhiều phép tính song song, PBKDF2 có thể kém hiệu quả hơn các KDF memory-hard trong việc làm tăng chi phí dò đoán. Đây là một giới hạn cần đưa vào quyết định kiến trúc.

PBKDF2 không phải mã hóa mật khẩu. Hệ thống không cần và không nên có chức năng giải mã verifier để khôi phục mật khẩu gốc. Khi đăng nhập, ứng dụng tính lại PBKDF2 từ mật khẩu người dùng vừa nhập với các tham số và salt đã lưu, sau đó so sánh đầu ra theo cách constant-time của thư viện phù hợp.

### 2.1. Những tham số phải được quản lý

| Tham số | Ý nghĩa | Yêu cầu vận hành |
|---|---|---|
| PRF | Hàm giả ngẫu nhiên bên trong PBKDF2, thường là HMAC-SHA-256 hoặc HMAC-SHA-512 | Lưu rõ định danh; không suy đoán từ độ dài verifier |
| Iteration count | Số vòng lặp công việc | Chọn theo tiêu chuẩn và benchmark hiện hành; giới hạn giá trị parser chấp nhận |
| Salt | Giá trị ngẫu nhiên riêng cho credential | Sinh bằng CSPRNG, lưu cùng verifier, không dùng chung |
| Derived key length | Độ dài đầu ra | Chọn theo profile và thư viện; ghi rõ đơn vị byte |
| Password encoding | Cách chuyển chuỗi người dùng thành byte | Giữ nhất quán với lịch sử; không trim hoặc normalize tùy tiện |
| Scheme/version | Định danh định dạng và profile | Dùng để chọn đúng bộ xác minh và lộ trình nâng cấp |

Độ dài salt, iteration count và derived key length phải được chọn theo chuẩn và chính sách được phê duyệt. Không tự tăng iteration count chỉ vì một máy chủ thử nghiệm có thể chịu tải; cần đo trên cấu hình production và đánh giá tác động đến người dùng hợp lệ.

## 3. Phát hiện vấn đề trong hệ thống legacy

Đội dự án bắt đầu bằng việc kiểm kê metadata verifier, không xuất mật khẩu hoặc thử khôi phục mật khẩu. Mỗi bản ghi được phân loại theo thuật toán, PRF, iteration count, salt length, output length, version ứng dụng tạo ra và trạng thái định dạng.

Một bảng kiểm kê tổng hợp có thể như sau:

| Nhóm verifier giả lập | Đặc điểm | Đánh giá ban đầu |
|---|---|---|
| Legacy A | PBKDF2-HMAC-SHA-1 với iteration count thấp theo chính sách hiện tại | Cần nâng cấp khi xác minh thành công hoặc yêu cầu reset theo đánh giá rủi ro |
| Legacy B | PBKDF2-HMAC-SHA-256 nhưng iteration count cũ | Có thể xác minh bằng profile cũ rồi rehash sang profile hiện hành |
| Legacy C | PBKDF2-HMAC-SHA-256 với tham số mới hơn | Đối chiếu với profile đích; chỉ rehash nếu policy version chưa đạt |
| Legacy D | Thiếu metadata hoặc định dạng không hợp lệ | Cần tra cứu mapping phiên bản đã được xác nhận; nếu không xác định được thì từ chối an toàn và chuyển quy trình khôi phục |
| Legacy E | Verifier bị cắt cụt hoặc salt/output không đúng định dạng | Không thử xác minh bằng cách đoán tham số; ghi nhận lỗi dữ liệu và xử lý theo quy trình reset |

Không nên đọc một số ký tự đầu của verifier rồi đoán profile nếu định dạng không có version rõ ràng. Nếu dữ liệu cũ không lưu PRF hoặc iteration count, đội cần tìm mapping đã được kiểm chứng từ phiên bản ứng dụng, migration lịch sử hoặc cấu hình triển khai. Không được tự suy ra tham số chỉ từ độ dài hash.

### 3.1. Câu hỏi kiểm kê

- Hệ thống từng sử dụng thư viện nào và phiên bản nào?
- PRF, iteration count, salt length và output length được cấu hình ở đâu?
- Mỗi bản ghi có metadata đủ để xác minh hay phụ thuộc vào phiên bản ứng dụng?
- Có trường hợp password encoding khác nhau giữa các phiên bản không?
- Có tài khoản dùng pepper hoặc secret bổ sung không? Nếu có, key version được quản lý ở đâu?
- Tỷ lệ verifier theo từng profile và cohort đăng nhập là bao nhiêu?
- Có bản sao lưu, replica, data warehouse hoặc export nào chứa verifier cũ không?
- Quy trình reset có đủ năng lực xử lý nếu một cohort không thể tiếp tục xác minh không?

Việc kiểm kê cần dùng truy vấn tổng hợp và quyền đọc tối thiểu. Báo cáo không cần chứa giá trị salt, verifier hoặc định danh người dùng trực tiếp. Có thể dùng mã cohort, số lượng bản ghi và tỷ lệ phần trăm để lập kế hoạch.

## 4. Chọn profile PBKDF2 đích

Đội dự án chọn profile đích theo bốn nhóm tiêu chí: yêu cầu mật mã, tương thích nền tảng, khả năng vận hành và chi phí xác minh.

### 4.1. PRF

Nếu chính sách và thư viện cho phép, PBKDF2-HMAC-SHA-256 hoặc PBKDF2-HMAC-SHA-512 thường là lựa chọn hiện đại hơn so với profile dùng PRF cũ. Việc thay PRF tạo ra verifier khác và cần rehash từ mật khẩu plaintext sau khi verify thành công hoặc yêu cầu người dùng reset. Không thể đổi PRF bằng cách chạy PBKDF2 trên verifier cũ.

Nếu tổ chức có yêu cầu FIPS hoặc quy định mật mã cụ thể, cần xác nhận thuật toán, cách triển khai và chế độ vận hành nằm trong phạm vi được chấp thuận. Chỉ dùng một thư viện có tên thuật toán phù hợp không tự động chứng minh toàn bộ ứng dụng đang chạy trong một mô-đun mật mã đã được kiểm định và cấu hình đúng.

### 4.2. Iteration count

Iteration count cần đáp ứng baseline bảo mật hiện hành và được hiệu chỉnh bằng benchmark trên phần cứng thực tế. Đội cần đo:

- Thời gian verify ở p50, p95 và p99.
- Throughput khi có nhiều request đồng thời.
- CPU utilization, CPU throttling và thời gian chờ worker.
- Tác động đến login SLO, timeout và tỷ lệ lỗi.
- Khả năng chịu tải trong giờ cao điểm và khi có login flood.

Đừng chỉ benchmark một lần verify đơn lẻ. Một profile đạt latency tốt khi chỉ có một request có thể gây quá tải khi nhiều người dùng đăng nhập đồng thời. Cần đặt giới hạn concurrency và admission control phù hợp với năng lực máy chủ.

### 4.3. Salt và độ dài đầu ra

Mỗi lần tạo verifier mới phải dùng salt ngẫu nhiên riêng từ CSPRNG. Salt không cần giữ bí mật, nhưng cần lưu chính xác và không được tái sử dụng có chủ ý giữa các credential. Độ dài salt và derived key phải theo profile đã duyệt; tránh thay đổi tùy tiện giữa các thành phần.

### 4.4. Profile registry

Thay vì rải tham số trong nhiều file cấu hình, đội duy trì một registry có version. Ví dụ minh họa:

```yaml
password_profiles:
  legacy_pbkdf2_sha1_v1:
    scheme: pbkdf2
    prf: hmac-sha1
    iterations: <historical-value-from-inventory>
    salt_bytes: <historical-value-from-inventory>
    output_bytes: <historical-value-from-inventory>
    verify_only: true

  current_pbkdf2_sha256_v2:
    scheme: pbkdf2
    prf: hmac-sha256
    iterations: <approved-current-value>
    salt_bytes: <approved-salt-length>
    output_bytes: <approved-output-length>
    verify_only: false
```

Các giá trị trong ngoặc nhọn là placeholder có chủ đích. Chúng phải được thay bằng dữ liệu đã kiểm kê hoặc quyết định được phê duyệt; không được đưa nguyên placeholder vào production. Registry cần có owner, lịch sử thay đổi, người phê duyệt và ngày rà soát.

Profile cũ chỉ được giữ để xác minh trong thời gian chuyển đổi. Mọi đường tạo mới hoặc thay mật khẩu phải dùng profile hiện hành. Parser phải giới hạn scheme, PRF, iteration count, salt length và output length trong danh mục được phép để một bản ghi bị chỉnh sửa không thể ép server tiêu tốn tài nguyên không giới hạn.

## 5. Định dạng verifier có version

Verifier nên mang đủ metadata để ứng dụng xác minh mà không phải đoán. Một cấu trúc logic tham khảo:

```json
{
  "scheme": "pbkdf2",
  "scheme_version": 2,
  "prf": "hmac-sha256",
  "iterations": "<approved-current-value>",
  "salt": "<base64-random-salt>",
  "derived_key": "<base64-derived-key>",
  "derived_key_bytes": "<approved-output-length>",
  "password_encoding": "utf-8",
  "policy_version": "password-policy-v2"
}
```

Đây là cấu trúc minh họa, không phải định dạng chuẩn bắt buộc. Trong hệ thống thực, iteration count và độ dài là số nguyên có giới hạn; base64 cần được kiểm tra nghiêm ngặt; dữ liệu phải được lưu trong cột hoặc định dạng có schema rõ ràng. Không dùng chuỗi JSON tùy ý làm cơ chế tin cậy nếu parser không kiểm tra schema.

Nếu cần lưu compact string, hãy dùng một format đã được thư viện hoặc tổ chức quy định, có định danh thuật toán và tham số rõ ràng. Không tự tạo parser bằng cách split chuỗi theo dấu phân cách mà không kiểm tra số trường, encoding, giới hạn và phiên bản.

### 5.1. Giới hạn parser

Trước khi chạy KDF, ứng dụng cần kiểm tra:

- Scheme và PRF có nằm trong allowlist không.
- Iteration count có nằm trong khoảng hỗ trợ của profile đó không.
- Salt có đúng kiểu và độ dài cho profile không.
- Derived key có đúng độ dài không.
- Base64 hoặc encoding có hợp lệ và không bị cắt cụt không.
- Metadata version có ánh xạ tới profile đã biết không.
- Đầu vào password có nằm trong giới hạn xử lý an toàn và tương thích không.

Nếu metadata không hợp lệ, không chạy KDF với tham số do bản ghi tùy ý cung cấp. Ghi nhận lỗi theo mã đã chuẩn hóa, không đưa verifier hoặc password vào log, rồi chuyển theo quy trình khôi phục tài khoản.

## 6. Luồng xác minh và nâng cấp verifier

Ứng dụng cần tách hai thao tác: xác minh bằng profile được lưu và quyết định liệu verifier có cần nâng cấp. Logic khái niệm:

```text
login(username, submitted_password):
    account = lookup_account(username)
    if account is not found:
        perform_bounded_dummy_verification()
        return generic_authentication_failure

    record = parse_verifier_with_strict_limits(account.verifier)
    if record is invalid:
        emit_sanitized_verifier_error()
        return generic_authentication_failure

    password_bytes = encode_using_compatible_policy(submitted_password)
    verified = verify_pbkdf2(
        password_bytes,
        record.salt,
        record.iterations,
        record.prf,
        record.derived_key
    )

    if not verified:
        return generic_authentication_failure

    if record.policy_version is not current_policy_version:
        new_record = hash_with_current_profile(submitted_password)
        compare_and_swap_verifier(account.id, record.version, new_record)

    continue_session_and_mfa_flow()
```

Đây là pseudocode mô tả trình tự. Triển khai thực tế cần dùng API verify của thư viện được phê duyệt, so sánh constant-time theo thư viện, xử lý lỗi theo kiểu fail-safe và bảo đảm password bytes được quản lý trong phạm vi ngắn nhất có thể.

### 6.1. Rehash chỉ sau khi xác minh thành công

Không rehash từ một lần đăng nhập thất bại. Người dùng chỉ được chứng minh là biết mật khẩu khi verifier cũ xác minh thành công. Khi đó, ứng dụng có thể dùng chính mật khẩu vừa nhận trong request để tạo verifier mới với profile đích.

Không lưu mật khẩu plaintext vào database, queue, event, cache hoặc job nền để chờ migration. Không thể nâng cấp PBKDF2 verifier cũ bằng cách đưa chính verifier đó làm password đầu vào cho PBKDF2 mới; kết quả sẽ xác minh một chuỗi khác với mật khẩu người dùng nhập và tạo ra một lớp credential sai thiết kế.

### 6.2. Cập nhật nguyên tử và race condition

Người dùng có thể đổi mật khẩu hoặc reset password đồng thời với request đăng nhập đang thực hiện rehash. Nếu request cũ ghi verifier mới sau khi reset đã commit, credential mới có thể bị ghi đè. Vì vậy, cập nhật cần có điều kiện trên version hoặc giá trị verifier cũ.

Ví dụ SQL minh họa optimistic locking:

```sql
UPDATE account_credentials
SET verifier = :new_verifier,
    policy_version = :new_policy_version,
    credential_version = credential_version + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE account_id = :account_id
  AND credential_version = :observed_credential_version;
```

Nếu số hàng cập nhật bằng 0, credential đã thay đổi sau khi request đọc dữ liệu. Không retry bằng cách ghi đè vô điều kiện. Hãy tải trạng thái mới theo luồng xác thực phù hợp, bỏ rehash cũ và ghi metric conflict đã khử dữ liệu.

### 6.3. Không làm tăng latency ngoài kiểm soát

Rehash nghĩa là một lần đăng nhập có thể chạy verify profile cũ rồi chạy thêm một lần hash profile mới. Đội cần đo cả hai phần, giới hạn concurrency và theo dõi p95/p99. Có thể triển khai theo cohort hoặc bật dần profile mới để tránh tạo một đợt tăng tải đồng thời.

## 7. Quyết định giữ PBKDF2 hay chuyển sang Argon2id

Đội dự án không mặc định rằng mọi hệ thống legacy phải chuyển thuật toán ngay. Quyết định phụ thuộc yêu cầu tuân thủ, nền tảng, khả năng triển khai và threat model.

| Điều kiện | Hướng xử lý có thể phù hợp | Điểm cần xác minh |
|---|---|---|
| Hệ thống phải dùng mô-đun mật mã được kiểm định hoặc profile được quy định | Duy trì PBKDF2 với PRF và iteration count được phê duyệt | Đúng mô-đun, phiên bản, chế độ và cấu hình triển khai |
| Nền tảng hỗ trợ Argon2id và không có ràng buộc cấm | Lập kế hoạch chuyển dần sang Argon2id | Benchmark RAM/CPU, thư viện, vận hành và compatibility |
| Có nhiều verifier PBKDF2 với profile cũ | Xác minh bằng profile cũ đã biết rồi rehash theo policy đích | Mapping lịch sử, parser bounds và race protection |
| Không xác định được profile cũ | Dùng quy trình khôi phục hoặc reset có xác minh | Không đoán tham số hoặc chấp nhận verifier không rõ nguồn |
| Tài khoản dormant lâu ngày | Giữ trong cohort legacy có kiểm soát hoặc yêu cầu reset theo rủi ro | Thời gian tồn tại, giá trị tài khoản và yêu cầu bảo mật |

Argon2id thường được ưu tiên cho hệ thống mới khi khả thi vì có khả năng memory-hard. PBKDF2 vẫn có thể là lựa chọn hợp lệ trong môi trường có ràng buộc tương thích hoặc yêu cầu mật mã cụ thể. Nếu dùng PBKDF2, cần bù đắp bằng profile mạnh được duyệt, rate limiting, bảo vệ database, giám sát và kế hoạch rà soát định kỳ.

## 8. Kế hoạch migration theo giai đoạn

Đội chọn migration dần khi đăng nhập thành công. Quy trình chia thành các giai đoạn để có thể đo lường và dừng khi có vấn đề.

### Giai đoạn 0 — Chuẩn bị

- Hoàn thành inventory profile và cohort verifier.
- Xác nhận thư viện và phiên bản có thể verify mọi profile legacy cần giữ.
- Chọn profile đích và benchmark trên production-like environment.
- Xác định parser bounds, timeout, concurrency limit và rate limit.
- Thiết kế metric, dashboard, alert và cách đo migration progress.
- Xác định tiêu chí buộc reset đối với verifier không thể xác minh hoặc không còn được chấp nhận.
- Kiểm thử rollback và tương thích giữa các phiên bản ứng dụng.

### Giai đoạn 1 — Đọc profile cũ, chỉ ghi profile mới

Triển khai ứng dụng có thể đọc tất cả profile đã được xác minh nhưng mọi đăng ký, đổi mật khẩu và reset mới đều tạo verifier theo profile đích. Chưa cần rehash toàn bộ tài khoản cũ trong giai đoạn đầu.

Điều này ngăn số verifier legacy tăng thêm và cho phép kiểm tra parser mới trên luồng tạo credential mới. Theo dõi lỗi xác minh theo scheme/profile version, nhưng không đưa ID tài khoản vào metric label.

### Giai đoạn 2 — Rehash-on-login cho cohort nhỏ

Bật rehash sau verify thành công cho một cohort giới hạn. Kiểm tra số lượng attempt, commit, conflict, lỗi và latency. Xác minh các request đổi/reset mật khẩu đồng thời không bị ghi đè.

Nếu có lỗi tăng bất thường, dừng rollout. Việc dừng rehash không được làm mất khả năng verify các verifier cũ đã tồn tại. Profile cũ vẫn cần được hỗ trợ trong thời gian chuyển đổi đã phê duyệt.

### Giai đoạn 3 — Mở rộng có kiểm soát

Mở rộng theo cohort khi các chỉ số ổn định. Cần đánh giá cả tài khoản có tần suất đăng nhập thấp, tài khoản đặc quyền và tài khoản có lịch sử rủi ro. Không dùng số lượng rehash thành công đơn thuần để kết luận migration hoàn tất nếu denominator không rõ.

Định nghĩa baseline rõ ràng, ví dụ số credential hợp lệ tại thời điểm bắt đầu migration. Theo dõi riêng:

- Số verifier trong cohort ban đầu.
- Số verifier đã nâng cấp thành công.
- Số verifier còn legacy.
- Số credential đã reset hoặc bị vô hiệu hóa.
- Số tài khoản đã đóng hoặc xóa khỏi phạm vi.
- Số bản ghi không thể phân loại hoặc lỗi dữ liệu.

### Giai đoạn 4 — Xử lý tài khoản không hoạt động

Rehash-on-login không nâng cấp được tài khoản không đăng nhập. Đội phải xác định thời hạn chuyển đổi và chính sách cho dormant account. Tùy rủi ro, có thể tiếp tục giữ profile cũ trong phạm vi giới hạn, yêu cầu reset khi đăng nhập lại, hoặc thực hiện reset bắt buộc cho cohort có nguy cơ cao.

Không được tự động tạo verifier mới từ dữ liệu cũ nếu không có plaintext password. Việc reset cần xác minh quyền kiểm soát tài khoản qua kênh khôi phục đã đăng ký, token dùng một lần, thời hạn hợp lý và thông báo bảo mật.

### Giai đoạn 5 — Ngừng profile cũ

Chỉ ngừng verify profile cũ khi:

- Không còn credential hợp lệ phụ thuộc profile đó hoặc đã có quyết định xử lý từng cohort còn lại.
- Có bằng chứng về baseline và coverage, bao gồm tài khoản dormant và ngoại lệ.
- Tất cả phiên bản ứng dụng production đã hỗ trợ profile đích.
- Rollback window và yêu cầu điều tra đã được giải quyết.
- Security và owner nghiệp vụ đã phê duyệt.

Sau khi ngừng, parser cần từ chối profile cũ theo chính sách và phát metric tổng hợp để phát hiện bản ghi còn sót hoặc client cũ. Không xóa metadata hoặc audit evidence cần cho điều tra và tuân thủ.

## 9. Rollback và tương thích phiên bản

Rollback migration password hashing phức tạp hơn rollback một cờ giao diện. Nếu phiên bản mới đã ghi verifier với profile mà binary cũ không hiểu, rollback binary có thể khiến người dùng không đăng nhập được.

Vì vậy, thứ tự triển khai nên ưu tiên khả năng đọc trước, khả năng ghi sau:

1. Triển khai phiên bản có thể đọc profile cũ và profile đích nhưng vẫn ghi profile cũ.
2. Xác nhận tất cả node production đã chạy phiên bản tương thích.
3. Bật tạo verifier theo profile mới cho đăng ký, đổi và reset.
4. Sau đó mới bật rehash-on-login theo cohort.
5. Chỉ loại bỏ khả năng đọc profile cũ sau khi cohort và rollback window được xử lý.

Nếu cần rollback, dừng việc tạo verifier mới hoặc dừng rehash theo feature flag đã chuẩn bị. Giữ binary có thể đọc mọi profile đã được ghi. Không hạ iteration count bằng cách thay metadata trong database, không biến verifier mới thành profile cũ và không ghi đè credential để ép tương thích.

## 10. Các rủi ro cần kiểm soát

| Rủi ro | Tác động | Kiểm soát |
|---|---|---|
| Iteration count quá thấp | Dò đoán ngoại tuyến rẻ hơn | Profile registry, baseline chính sách và rà soát định kỳ |
| Iteration count tăng quá cao | Login latency và CPU tăng, có thể gây DoS | Benchmark, concurrency limit, queue bound và rollout theo cohort |
| PRF hoặc encoding không nhất quán | Người dùng hợp lệ không xác minh được | Lưu version rõ, fixture tương thích và test dữ liệu lịch sử |
| Salt bị tái sử dụng | Làm giảm khả năng chống tra cứu dùng chung | CSPRNG và kiểm thử salt uniqueness |
| Parser nhận tham số không giới hạn | Attacker có thể ép server tính toán quá nặng | Allowlist scheme và giới hạn tham số trước khi chạy KDF |
| Rehash ghi đè reset mới | Người dùng có thể bị trả về mật khẩu cũ | Optimistic locking/CAS theo credential version |
| Batch rehash yêu cầu plaintext | Tạo thêm kho bí mật và bề mặt rò rỉ | Rehash-on-login hoặc reset có xác minh |
| Tắt profile cũ quá sớm | Tài khoản dormant bị khóa ngoài ý muốn | Baseline cohort, chính sách dormant và phê duyệt |
| Dùng PBKDF2 dù không còn ràng buộc | Bỏ lỡ lợi ích memory-hard của KDF hiện đại | Định kỳ đánh giá khả năng chuyển Argon2id |
| Log chứa password hoặc verifier | Tạo nguồn rò rỉ credential mới | Redaction ở app, proxy, APM, tracing và support tools |

## 11. Kiểm thử trước và trong migration

Kiểm thử cần dùng password giả lập và verifier fixture tổng hợp. Không dùng credential production hoặc yêu cầu nhân viên cung cấp mật khẩu cá nhân.

| Nhóm | Ca kiểm thử | Kết quả mong đợi |
|---|---|---|
| PBKDF2 verify | Đúng password với mỗi profile legacy đã hỗ trợ | Verify thành công đúng profile |
| PBKDF2 verify | Sai password | Verify thất bại, không tiết lộ thông tin tài khoản |
| PRF | HMAC-SHA-1 và HMAC-SHA-256 theo fixture lịch sử | Chọn đúng PRF từ metadata đã biết |
| Salt | Hai credential cùng password nhưng salt khác | Verifier khác nhau |
| Parser | Iteration count âm, quá lớn hoặc sai kiểu | Từ chối trước khi chạy KDF |
| Parser | Salt/output bị thiếu hoặc base64 lỗi | Từ chối an toàn và phát event đã khử dữ liệu |
| Encoding | Unicode, khoảng trắng đầu/cuối và ký tự ngoài ASCII | Hành vi nhất quán với chính sách lịch sử |
| Migration | Verify legacy thành công | Tạo verifier mới theo profile đích |
| Migration | Verify thất bại | Không rehash và không ghi verifier mới |
| Race | Reset password xảy ra đồng thời với rehash | Rehash cũ không ghi đè credential mới |
| Rollout | Binary cũ và mới cùng chạy trong giai đoạn tương thích | Không ghi profile mà node còn lại không đọc được |
| Dormant | Tài khoản không đăng nhập trong thời gian migration | Theo đúng chính sách dormant/reset |
| Load | Nhiều verify đồng thời | Latency, CPU và queue nằm trong ngưỡng đã phê duyệt |
| Privacy | Quét log, trace, metric và ticket | Không có password, salt, verifier hoặc secret ngoài phạm vi |
| Recovery | Dữ liệu verifier lỗi không thể xác minh | Chuyển reset có xác minh, không đoán profile |

Ngoài kiểm thử chức năng, cần benchmark trên cùng runtime, máy, giới hạn CPU và cấu hình container với production. Báo cáo phải nêu số mẫu, warm-up, phân vị, concurrency, CPU, memory và phiên bản thư viện. Không dùng một con số trung bình duy nhất để phê duyệt profile.

## 12. Monitoring và báo cáo tiến độ

Đội vận hành cần theo dõi cả sức khỏe đăng nhập lẫn tiến độ nâng cấp verifier.

### 12.1. Metric gợi ý

| Metric | Mục đích |
|---|---|
| `password_verify_total{profile,outcome}` | Số lần verify theo profile và kết quả tổng hợp |
| `password_verify_duration_seconds{profile}` | Thời gian verify PBKDF2 theo profile |
| `password_rehash_total{source,target,outcome}` | Số lần rehash từ profile cũ sang profile đích |
| `password_legacy_verifier_count{profile}` | Số verifier legacy còn trong inventory snapshot |
| `password_rehash_conflict_total` | Số lần cập nhật rehash thất bại do credential version thay đổi |
| `password_verify_queue_depth` | Số yêu cầu chờ worker xác minh |
| `password_reset_total{reason}` | Số lượt reset theo reason code đã chuẩn hóa |

Các tên trên là ví dụ. Metric label không được chứa username, email, account ID, password, salt, verifier hoặc token. Dữ liệu inventory nên có thời điểm snapshot và định nghĩa cohort cố định để tránh báo cáo coverage sai khi tài khoản được tạo, đóng hoặc xóa trong lúc migration.

### 12.2. Báo cáo migration

Một báo cáo định kỳ cần trả lời:

- Tổng số credential thuộc baseline cohort.
- Bao nhiêu verifier đã ở profile đích tại thời điểm bắt đầu.
- Bao nhiêu verifier legacy đã nâng cấp thành công.
- Bao nhiêu tài khoản còn legacy và có hoạt động đăng nhập gần đây.
- Bao nhiêu tài khoản dormant, đã reset, đã đóng hoặc được loại khỏi phạm vi theo lý do được duyệt.
- Tỷ lệ lỗi verify, rehash conflict và lỗi parser.
- Tác động đến latency, throughput, CPU, RAM và login SLO.
- Quyết định tiếp tục, tạm dừng, yêu cầu reset hoặc điều chỉnh rollout.

Không báo cáo “100% migrated” nếu chưa xác định rõ denominator và ngoại lệ. Một tài khoản bị loại khỏi phạm vi cần có reason code và bằng chứng phê duyệt, không được âm thầm bỏ khỏi mẫu số.

## 13. Tình huống quyết định trong case study

Đội dự án nhận ba phát hiện trong giai đoạn chuẩn bị:

**Phát hiện A: Profile PBKDF2-HMAC-SHA-1 cũ vẫn còn nhiều tài khoản hoạt động.** Đội giữ khả năng verify profile cũ trong thời gian giới hạn, nhưng mọi lần tạo hoặc thay mật khẩu mới đều dùng profile hiện hành. Khi verify thành công, ứng dụng rehash sang profile đích nếu phiên bản policy yêu cầu.

**Phát hiện B: Một số bản ghi thiếu metadata iteration count.** Đội không đoán tham số từ độ dài output. Họ tra cứu mapping theo phiên bản ứng dụng đã được xác nhận. Bản ghi không thể ánh xạ được chuyển sang quy trình reset có xác minh.

**Phát hiện C: Một nhóm tài khoản không đăng nhập trong nhiều năm.** Rehash-on-login không thể xử lý cohort này. Owner nghiệp vụ và Security đánh giá giá trị tài khoản, nguy cơ và yêu cầu lưu giữ; sau đó quyết định thời hạn legacy, reset khi đăng nhập lại hoặc reset bắt buộc cho nhóm rủi ro cao.

Sau canary, đội phát hiện p99 login latency tăng do verify profile cũ và hash profile mới diễn ra trong cùng request. Họ giảm tốc độ mở rộng cohort, kiểm tra worker concurrency và capacity, sau đó chỉ tiếp tục khi SLO và giới hạn tài nguyên đạt tiêu chí đã phê duyệt. Họ không hạ profile đích chỉ để che dấu vấn đề năng lực.

Khi migration ổn định, đội xác minh các node đều đọc được profile mới, kiểm tra baseline cohort và xử lý các tài khoản còn lại. Chỉ sau khi có phê duyệt, họ mới ngừng profile legacy. Báo cáo cuối cùng giữ lại số lượng ngoại lệ và lý do, thay vì loại bỏ các bản ghi khó xử lý khỏi thống kê.

## 14. Bằng chứng cần lưu

Hồ sơ migration có thể gồm:

- Inventory tổng hợp profile, PRF, iteration count và cohort tại thời điểm baseline.
- Quyết định profile đích, policy version và người phê duyệt.
- Kết quả benchmark và capacity assessment trên môi trường tương đương production.
- Phiên bản thư viện, ứng dụng và parser được triển khai.
- Kế hoạch rollout, feature flag, canary result, rollback criteria và log thay đổi.
- Metric rehash, legacy backlog, error, conflict và login SLO theo thời gian.
- Kết quả test race condition, encoding, parser bounds và log redaction.
- Danh sách ngoại lệ đã giả danh, reason code, owner và quyết định xử lý.
- Biên bản ngừng profile cũ và xác nhận các node production không còn phụ thuộc profile đó.

Bằng chứng cần có nguồn, thời điểm thu thập, môi trường, owner và mã phiên bản chính sách. Không lưu password, verifier đầy đủ, salt, pepper hoặc reset token trong gói evidence. Khi cần điều tra một tài khoản cụ thể, chỉ người được phân quyền mới được truy cập hệ thống nguồn theo quy trình audit.

## 15. Checklist vận hành

- [ ] Đã kiểm kê mọi profile PBKDF2 lịch sử và mapping theo phiên bản ứng dụng.
- [ ] PRF, iteration count, salt length và output length của profile đích được phê duyệt.
- [ ] Yêu cầu tuân thủ và mô-đun mật mã được xác minh cho đúng môi trường.
- [ ] Salt mới được sinh bằng CSPRNG và riêng cho từng verifier.
- [ ] Password encoding tương thích với dữ liệu lịch sử và được kiểm thử bằng fixture.
- [ ] Parser giới hạn scheme, PRF và mọi tham số trước khi chạy KDF.
- [ ] Profile cũ chỉ được dùng để verify trong thời gian chuyển đổi đã duyệt.
- [ ] Đăng ký, đổi và reset mật khẩu luôn ghi theo profile đích.
- [ ] Rehash chỉ xảy ra sau verify thành công và không lưu plaintext vào job nền.
- [ ] Cập nhật verifier có CAS/optimistic locking để tránh ghi đè reset hoặc password change.
- [ ] Benchmark có concurrency, p95/p99, CPU, RAM, queue và SLO.
- [ ] Rollout có canary, ngưỡng dừng, rollback và tương thích phiên bản.
- [ ] Tài khoản dormant và verifier lỗi có chính sách rõ ràng.
- [ ] Metric migration dùng baseline và denominator nhất quán, không chứa dữ liệu nhạy cảm.
- [ ] Có bằng chứng phê duyệt, triển khai, kiểm thử, ngoại lệ và ngừng profile cũ.
- [ ] Đã đánh giá định kỳ khả năng chuyển sang Argon2id khi ràng buộc cho phép.

## 16. Câu hỏi tự đánh giá

1. Vì sao PBKDF2 cần salt riêng cho mỗi credential?
2. Iteration count ảnh hưởng thế nào đến chi phí dò đoán và latency đăng nhập?
3. Vì sao không thể so sánh trực tiếp cost của PBKDF2 với cost của bcrypt hoặc Argon2id?
4. Khi PRF thay đổi, tại sao cần plaintext password từ lần đăng nhập thành công hoặc một lần reset để tạo verifier mới?
5. Vì sao không thể rehash hàng loạt chỉ từ verifier cũ?
6. Nếu một verifier thiếu iteration count, vì sao không nên đoán giá trị từ độ dài output?
7. Rehash-on-login có thể ghi đè password reset trong tình huống nào và CAS giải quyết ra sao?
8. Vì sao PBKDF2 không có đặc tính memory-hard như Argon2id?
9. Khi nào tổ chức có thể cần giữ PBKDF2 vì yêu cầu tương thích hoặc tuân thủ?
10. Những bằng chứng nào cần có trước khi ngừng profile legacy?

Người học nên trả lời bằng cách liên hệ với luồng đăng nhập và migration của hệ thống thực tế, chỉ sử dụng thông tin được phép. Khi không xác định được profile hoặc quyền xử lý, cần dừng ở bước an toàn và chuyển cấp thay vì tự suy đoán.
