# Retention của audit cho password hashing

Retention của audit là chính sách xác định audit log và bằng chứng bảo mật được lưu trong bao lâu, ai được truy cập, cách bảo vệ chúng trong thời gian lưu và cách hủy khi hết hạn. Với hệ thống password hashing, các bản ghi này giúp điều tra thay đổi cấu hình KDF, truy cập kho credential, thao tác với pepper, sự kiện xác thực, nâng cấp hash và xử lý sự cố. Nếu lưu quá ngắn, đội ngũ có thể mất dữ liệu cần cho điều tra hoặc kiểm toán. Nếu lưu quá lâu và không kiểm soát, log có thể trở thành một kho dữ liệu nhạy cảm mới.

Không có một thời hạn duy nhất phù hợp với mọi tổ chức hoặc mọi loại log. Thời hạn phải được xác định theo mục đích sử dụng, yêu cầu pháp lý và hợp đồng áp dụng, thời gian phát hiện sự cố, nhu cầu điều tra, mức độ nhạy cảm và chi phí lưu trữ. Bằng chứng cần thể hiện rõ quyết định này và được rà soát khi hệ thống hoặc yêu cầu thay đổi.

## 1. Phân biệt audit log, operational log và evidence

Ba loại dữ liệu thường bị gom chung nhưng có mục đích và vòng đời khác nhau:

| Loại dữ liệu | Nội dung điển hình | Mục đích chính |
|---|---|---|
| Audit log | Ai thực hiện hành động gì, trên đối tượng nào, khi nào, kết quả ra sao; thay đổi cấu hình và quyền truy cập | Truy nguyên hành động, phát hiện thay đổi trái phép và chứng minh trách nhiệm |
| Operational/security log | Lỗi xác minh, timeout, rate limit, trạng thái KDF worker, lỗi kho hash và dependency | Giám sát vận hành, phát hiện bất thường và khắc phục sự cố |
| Compliance evidence | Chính sách, cấu hình runtime đã làm sạch, phê duyệt, test report, benchmark, manifest và bản trích xuất log | Chứng minh một kiểm soát hoạt động trong phạm vi và thời gian được đánh giá |

Audit log thường là bản ghi sự kiện liên tục. Evidence có thể là bản trích xuất hoặc gói tài liệu được tạo từ nhiều nguồn tại một thời điểm đánh giá. Không nên chỉ lưu ảnh chụp dashboard rồi xóa log gốc nếu log gốc là nguồn duy nhất có thể xác minh sự kiện. Ngược lại, không cần giữ toàn bộ log vận hành thô trong gói evidence nếu bản tổng hợp đã đủ cho mục đích kiểm toán.

Trong hệ thống password hashing, ví dụ audit event gồm: thay đổi thuật toán hoặc tham số KDF, thay đổi quyền truy cập secret manager, xoay vòng pepper, thay đổi chính sách rehash, triển khai phiên bản xác thực mới và thay đổi retention rule. Operational event có thể gồm kết quả verify, độ trễ, lỗi thư viện hoặc hàng đợi KDF. Các sự kiện này cần được phân loại trước khi quyết định thời hạn lưu.

## 2. Xác định phạm vi bản ghi cần lưu

Hãy lập danh mục nguồn dữ liệu trước khi đặt retention. Danh mục nên ghi chủ sở hữu, hệ thống tạo dữ liệu, loại sự kiện, phân loại dữ liệu, nơi lưu, người có quyền truy cập và thời điểm bắt đầu tính thời hạn.

| Nguồn | Sự kiện nên lưu | Điều cần tránh |
|---|---|---|
| Dịch vụ xác thực | Đăng nhập thành công/thất bại ở mức sự kiện, lỗi nội bộ, rate limit, kết quả thu hồi session | Mật khẩu, password hash, cookie, access/refresh token hoặc OTP |
| Kho credential | Thay đổi bản ghi hash, migration, truy cập quản trị và lỗi đọc/ghi | Dump bản ghi người dùng hoặc giá trị hash thật trong audit log |
| Cấu hình KDF | Thay đổi thuật toán, tham số, phiên bản thư viện, định dạng hash và chính sách rehash | Secret hoặc biến môi trường có chứa thông tin xác thực |
| KMS/HSM/secret manager | Thao tác tạo, sử dụng, xoay vòng, vô hiệu hóa khóa; principal và kết quả truy cập | Key material, pepper hoặc giá trị secret |
| CI/CD và nền tảng triển khai | Commit, phê duyệt, artifact, phiên bản triển khai và người thực hiện | Token pipeline, credential deploy hoặc log có secret |
| Hệ thống giám sát | Thay đổi alert, dashboard, quyền và cấu hình lưu metric | Nhãn metric có email, account ID, token hoặc giá trị cardinality cao |
| Kho evidence | Manifest, checksum, phê duyệt, báo cáo test và bản xuất đã làm sạch | Bản sao dữ liệu nhạy cảm không cần thiết cho mục đích chứng minh |

Không bật ghi log chi tiết cho mọi thao tác chỉ vì hệ thống có thể ghi nhận chúng. Trước tiên hãy xác định câu hỏi điều tra mà log cần trả lời. Nếu không có mục đích rõ ràng, dữ liệu đó có thể làm tăng chi phí và rủi ro riêng tư mà không cải thiện khả năng kiểm soát.

## 3. Chọn thời hạn lưu theo mục đích và rủi ro

Thời hạn lưu nên được phê duyệt cho từng nhóm bản ghi, không áp dụng máy móc một con số cho toàn bộ dữ liệu. Khi lựa chọn, cân nhắc:

- **Yêu cầu áp dụng:** luật, quy định ngành, hợp đồng khách hàng, chính sách nội bộ và yêu cầu kiểm toán có thể quy định thời hạn hoặc khả năng cung cấp bằng chứng.
- **Thời gian phát hiện sự cố:** một sự cố credential có thể chỉ được phát hiện sau nhiều tuần hoặc nhiều tháng; log cần bao phủ đủ khoảng thời gian để điều tra.
- **Mức độ nhạy cảm:** log chứa định danh hoặc thông tin truy cập cần được giữ tối thiểu và có kiểm soát chặt hơn.
- **Mục đích sử dụng:** dữ liệu phục vụ phát hiện tức thời, điều tra sự cố, kiểm toán định kỳ hoặc hồ sơ thay đổi có nhu cầu lưu khác nhau.
- **Khả năng tìm kiếm và phục hồi:** dữ liệu lưu lâu trong kho lạnh vẫn cần có cách truy xuất, giải mã và xác minh tính toàn vẹn khi được yêu cầu.
- **Chi phí và rủi ro tích lũy:** lưu giữ lâu làm tăng chi phí, phạm vi ảnh hưởng nếu kho log bị lộ và nghĩa vụ quản lý dữ liệu.

Ví dụ minh họa cho cách chia tầng, không phải thời hạn bắt buộc hoặc khuyến nghị pháp lý:

| Tầng lưu | Ví dụ dữ liệu | Cách sử dụng |
|---|---|---|
| Trực tuyến | Log xác thực và cảnh báo gần đây | Truy vấn nhanh khi trực vận hành và xử lý cảnh báo |
| Lưu trữ trung hạn | Audit event, thay đổi cấu hình, log bảo mật đã lọc | Điều tra sự cố được phát hiện trễ và rà soát định kỳ |
| Lưu trữ dài hạn | Evidence đã phê duyệt, manifest, hồ sơ thay đổi quan trọng | Kiểm toán, chứng minh lịch sử kiểm soát và yêu cầu lưu hồ sơ |
| Hết hạn/chờ xử lý | Bản ghi đến ngày hủy hoặc đang bị legal hold | Được rà soát để hủy, gia hạn có lý do hoặc giữ theo lệnh bảo toàn |

Một lịch lưu nội bộ có thể đặt thời hạn khác nhau cho log vận hành thô, audit event quản trị, bằng chứng phê duyệt và hồ sơ sự cố. Mọi con số trong lịch phải có căn cứ, chủ sở hữu và ngày rà soát. Không suy ra thời hạn từ ví dụ trong tài liệu này.

## 4. Định nghĩa vòng đời và mốc tính thời hạn

Chính sách cần ghi rõ khi nào đồng hồ retention bắt đầu. Một số mốc thường dùng:

- **Event time:** thời điểm sự kiện thực sự xảy ra; phù hợp với log vận hành và audit event.
- **Collection time:** thời điểm hệ thống tập trung nhận bản ghi; hữu ích khi dữ liệu được chuyển từ thiết bị ngoại tuyến hoặc nguồn có độ trễ.
- **Case closure:** thời điểm sự cố được đóng; có thể dùng cho hồ sơ sự cố nếu chính sách yêu cầu lưu một khoảng thời gian sau khi đóng.
- **Approval/effective date:** ngày chính sách hoặc cấu hình được phê duyệt/có hiệu lực; phù hợp với hồ sơ thay đổi và quyết định kiểm soát.

Không thay thế event time bằng collection time mà không lưu cả hai. Đồng hồ nguồn có thể lệch hoặc log đến trễ; ghi timestamp UTC, múi giờ gốc nếu cần, thời gian nhận, nguồn phát và độ tin cậy đồng hồ. Đồng bộ thời gian giữa ứng dụng, cơ sở dữ liệu, KMS/HSM, hệ thống CI/CD và nền tảng log để có thể dựng lại trình tự sự kiện.

Một record retention nên xác định ít nhất: loại dữ liệu, mục đích, chủ sở hữu, hệ thống lưu, thời hạn, sự kiện bắt đầu tính, yêu cầu pháp lý/hợp đồng liên quan, quyền truy cập, biện pháp bảo vệ, cách hủy và ngoại lệ. Nếu dữ liệu phục vụ nhiều mục đích, hãy ghi rõ mục đích nào cần thời hạn dài hơn và có thể tách bản ghi hay không.

## 5. Bảo vệ audit log trong thời gian lưu

Audit log chỉ có giá trị nếu người không có thẩm quyền không thể đọc, sửa hoặc xóa mà không để lại dấu vết. Cần kết hợp nhiều biện pháp:

### Kiểm soát quyền truy cập

- Chỉ cấp quyền theo vai trò và nhiệm vụ; tách người quản trị hệ thống tạo log khỏi người có quyền xóa hoặc thay đổi kho lưu.
- Dùng tài khoản dịch vụ riêng, xác thực mạnh và quyền tối thiểu cho pipeline thu thập.
- Ghi audit cả hoạt động đọc, xuất, thay đổi retention, tạo legal hold và hủy dữ liệu.
- Rà soát quyền định kỳ và thu hồi quyền khi nhân sự chuyển vai trò hoặc rời tổ chức.
- Hạn chế tải xuống hàng loạt; mọi bản xuất cần có người chịu trách nhiệm và mục đích rõ ràng.

### Tính toàn vẹn và chống sửa đổi

Có thể dùng kho lưu trữ append-only hoặc immutable/WORM, versioning, chính sách retention lock và kiểm soát quyền xóa. Với tệp evidence, tạo manifest và checksum SHA-256; với luồng sự kiện, có thể gom bản ghi theo lô và ký manifest hoặc dùng hash chain để phát hiện sửa đổi hay thiếu đoạn dữ liệu.

Checksum đơn lẻ chỉ cho biết nội dung hiện tại có khớp với giá trị checksum đã lưu hay không. Nếu kẻ tấn công sửa được cả tệp lẫn checksum, nó không chứng minh được tính toàn vẹn. Vì vậy, lưu checksum ở miền bảo vệ độc lập, ký manifest bằng khóa được quản lý riêng hoặc dùng kho immutable có audit trail.

### Mã hóa và quản lý khóa lưu trữ

Mã hóa log khi truyền và khi lưu. Khóa mã hóa archive phải được quản lý độc lập với kho dữ liệu, có phân quyền, audit, xoay vòng và kế hoạch phục hồi. Xoay vòng khóa cần bảo đảm bản ghi cũ vẫn có thể giải mã trong toàn bộ thời hạn lưu; khi hủy dữ liệu bằng crypto-erasure, cần xác minh không còn bản sao khóa hoặc bản sao plaintext ngoài phạm vi.

Không mã hóa log theo cách khiến chỉ một cá nhân có thể giải mã hoặc khôi phục. Quy trình break-glass phải có phê duyệt, ghi nhận và rà soát sau sử dụng. Kiểm thử định kỳ khả năng phục hồi archive, vì bản sao được mã hóa nhưng mất khóa giải mã cũng đồng nghĩa mất evidence.

## 6. Giảm dữ liệu nhạy cảm trong audit

Đừng ghi bí mật rồi trông chờ retention xử lý rủi ro. Thiết kế sự kiện để không chứa bí mật ngay từ đầu.

| Dữ liệu | Quy tắc ghi log |
|---|---|
| Mật khẩu đầu vào | Không ghi dưới bất kỳ hình thức nào |
| Password hash và salt của người dùng thật | Không ghi vào application/audit log; chỉ lưu trong kho credential được bảo vệ |
| Pepper, private key, secret và key material | Không ghi giá trị; chỉ ghi loại thao tác, key reference an toàn, principal và kết quả |
| Cookie, access token, refresh token, OTP, recovery code | Không ghi giá trị; nếu cần tương quan, dùng mã sự kiện hoặc định danh đã được thiết kế an toàn |
| Email, username, account ID, IP | Chỉ ghi khi có mục đích rõ; cân nhắc pseudonymization, masking, phân vùng quyền truy cập và thời hạn ngắn hơn |
| Tham số KDF và phiên bản chính sách | Có thể ghi nếu không chứa secret; giữ đủ ngữ cảnh để tái dựng cấu hình tại thời điểm sự kiện |

Với sự kiện xác thực, trường hữu ích có thể gồm timestamp, service/version, event type, kết quả đã chuẩn hóa, policy version, correlation ID và lý do lỗi không nhạy cảm. Nếu cần liên kết nhiều sự kiện của cùng tài khoản, dùng mã giả danh có khóa HMAC riêng cho mục đích audit, xoay khóa theo kế hoạch và hạn chế quyền truy cập mapping. Không dùng hash đơn giản của email làm mã giả danh vì email có thể bị đoán từ không gian giá trị nhỏ.

Việc giảm dữ liệu phải giữ đủ thông tin để điều tra. Ví dụ, ghi `password_verify_result=mismatch` hoặc `error=credential_store_timeout` hữu ích hơn ghi toàn bộ request chứa thông tin đăng nhập. Phân biệt mật khẩu không khớp với lỗi nội bộ để không biến log vận hành thành danh sách mật khẩu thử.

## 7. Hủy dữ liệu hết hạn và xử lý legal hold

Khi hết thời hạn, dữ liệu phải được hủy theo quy trình có kiểm soát. Xóa khỏi dashboard hoặc khỏi chỉ mục tìm kiếm không có nghĩa dữ liệu đã biến mất khỏi kho lưu, bản sao lưu, snapshot hoặc bản xuất của người dùng.

Quy trình hủy nên gồm:

1. Xác định tập dữ liệu hết hạn theo loại, phạm vi, thời điểm bắt đầu và phiên bản retention policy.
2. Kiểm tra legal hold, yêu cầu điều tra, tranh chấp, kiểm toán đang diễn ra hoặc nghĩa vụ lưu khác.
3. Xin phê duyệt theo chính sách; tách dữ liệu được giữ lại hợp pháp khỏi tập dữ liệu sẽ hủy.
4. Hủy bản chính, bản sao, replica, index, cache và bản xuất do tổ chức kiểm soát theo lịch vòng đời.
5. Ghi lại kết quả hủy, thời gian, phương thức, phạm vi, người thực hiện và ngoại lệ.
6. Xác minh rằng dữ liệu không còn truy cập được qua các đường truy xuất thông thường và sẽ hết khỏi backup theo lịch đã công bố.

Nếu có legal hold, tạm dừng hủy đúng phạm vi dữ liệu liên quan và ghi nhận người ra lệnh, căn cứ, ngày bắt đầu, chủ sở hữu và điều kiện gỡ hold. Không mở rộng hold sang mọi log nếu không cần thiết. Khi hold được gỡ, tính lại thời hạn còn lại theo chính sách và lưu bằng chứng phê duyệt.

Với backup bất biến hoặc bản sao lưu ngoại tuyến, có thể không hỗ trợ xóa từng record ngay lập tức. Khi đó, chính sách phải mô tả rõ thời gian dữ liệu còn tồn tại trong backup, biện pháp ngăn phục hồi trái phép và cách bảo đảm dữ liệu hết hạn không quay trở lại hệ thống sau restore. Sau khi phục hồi backup, cần áp dụng lại danh sách xóa hoặc tombstone để thực hiện các yêu cầu hủy đã ghi nhận.

Crypto-erasure có thể là một phương thức khi dữ liệu được mã hóa bằng khóa riêng cho phạm vi cần hủy, nhưng chỉ được xem là hiệu quả khi mọi bản sao khóa và bản rõ đã được kiểm soát. Không dùng việc xóa một key reference hoặc xóa key khỏi giao diện quản trị làm bằng chứng duy nhất rằng dữ liệu đã bị hủy.

## 8. Áp dụng retention cho các loại dữ liệu password hashing

Một bảng lịch lưu là điểm bắt đầu để chủ sở hữu dữ liệu và bộ phận pháp chế/bảo mật phê duyệt. Các nhóm dưới đây cần thời hạn riêng:

| Nhóm dữ liệu | Ví dụ | Điểm cần quyết định |
|---|---|---|
| Auth/security events | Đăng nhập, verify mismatch/error, rate limit, thu hồi session | Cần bao phủ thời gian phát hiện sự cố và điều tra; giảm định danh trực tiếp |
| Privileged audit | Thay đổi KDF policy, quyền DB, secret access, cấu hình MFA và logging | Lưu theo yêu cầu trách nhiệm quản trị và kiểm toán; bảo vệ chống sửa đổi |
| KMS/HSM audit | Sử dụng, xoay vòng, vô hiệu hóa khóa và thay đổi quyền | Phối hợp với chính sách khóa và điều tra; tuyệt đối không lưu key material |
| Change/deployment record | Commit, phê duyệt, CI run, image và release | Giữ liên kết giữa cấu hình được duyệt và cấu hình thực tế |
| Benchmark/test evidence | Test salt/verify/rehash, benchmark KDF và kiểm thử rate limit | Lưu theo chu kỳ đánh giá và vòng đời phiên bản; ghi điều kiện chạy |
| Incident case file | Timeline, quyết định, phạm vi, bản trích xuất log và kết quả khắc phục | Xem xét thời hạn sau khi đóng sự cố, legal hold và yêu cầu điều tra |
| Compliance evidence bundle | Manifest, checksum, policy, runtime report và phê duyệt | Lưu theo chu kỳ kiểm toán/hợp đồng và chính sách hồ sơ |

Không dùng cùng một retention cho toàn bộ nhóm chỉ để đơn giản hóa vận hành. Ví dụ, log chi tiết có định danh có thể cần thời hạn ngắn hơn hồ sơ phê duyệt cấu hình đã làm sạch. Một hồ sơ thay đổi có thể được giữ lâu hơn log request thô vì nó chứng minh quyết định quản trị mà không cần lưu toàn bộ hoạt động người dùng.

## 9. Kiểm thử chính sách retention

Retention policy cần được kiểm thử như một kiểm soát vận hành. Có thể thực hiện trên môi trường thử nghiệm với dữ liệu giả:

1. Tạo audit event có timestamp đã biết và xác nhận event được chuyển tới đúng kho, đúng phân loại và đúng mốc bắt đầu tính retention.
2. Kiểm tra quyền đọc, xuất, sửa, xóa và thay đổi retention; xác nhận người không có quyền bị từ chối và thao tác quản trị được ghi audit.
3. Thử sửa hoặc xóa bản ghi trong kho immutable; xác nhận thao tác bị chặn hoặc có cảnh báo và dấu vết.
4. Xác minh checksum/chữ ký của evidence bundle; thử trên một bản sao đã thay đổi để xác nhận cơ chế phát hiện sai khác.
5. Mô phỏng dữ liệu đến trễ và đồng hồ lệch; xác nhận event time và collection time được giữ riêng.
6. Tạo bản ghi đã hết hạn và một bản ghi đang legal hold; xác nhận chỉ bản ghi đủ điều kiện được đưa vào quy trình hủy.
7. Kiểm tra bản sao lưu, replica, index và quy trình restore để bảo đảm dữ liệu đã xóa không tự xuất hiện lại ngoài chính sách.
8. Thử phục hồi archive đã mã hóa bằng quy trình break-glass được phê duyệt; xác nhận khóa và quyền khôi phục vẫn hoạt động.
9. Rà soát báo cáo hủy để xác nhận có phạm vi, thời gian, người thực hiện, phương thức và ngoại lệ.

Không thử xóa dữ liệu production để kiểm tra retention. Dùng bản sao hoặc dữ liệu thử nghiệm trong môi trường được kiểm soát, và xác minh các tác vụ tự động trước khi bật cho dữ liệu thật.

## 10. Theo dõi hiệu quả retention

Các chỉ số giúp phát hiện log bị thiếu, lưu quá hạn hoặc hủy không đúng quy trình:

| Chỉ số | Ý nghĩa |
|---|---|
| `audit_events_ingested_total` | Số audit event được tiếp nhận theo nguồn và kết quả |
| `audit_ingestion_lag_seconds` | Độ trễ từ event time tới collection time |
| `audit_archive_bytes` | Dung lượng archive theo loại dữ liệu và môi trường |
| `audit_retention_expired_records` | Số record đã đến hạn xử lý |
| `audit_deletion_failures_total` | Số lần hủy thất bại hoặc chưa hoàn tất |
| `audit_legal_hold_records` | Số record đang chịu legal hold theo phạm vi được phép báo cáo |
| `audit_integrity_check_failures_total` | Lỗi xác minh checksum, chữ ký hoặc chuỗi hash |
| `audit_restore_test_last_success_timestamp` | Thời điểm kiểm thử phục hồi archive thành công gần nhất |

Metric không nên chứa account ID, email, session ID hoặc token. Dùng nhãn có tập giá trị nhỏ như `source`, `record_type`, `environment` và `result`. Cảnh báo khi pipeline mất dữ liệu, độ trễ ingest vượt ngưỡng, bản ghi hết hạn không được xử lý, integrity check thất bại hoặc kiểm thử restore quá hạn.

Báo cáo định kỳ nên cho biết dữ liệu nào đang được lưu, tỷ lệ bản ghi có metadata đầy đủ, số ngoại lệ/legal hold, kết quả hủy, lỗi integrity và chi phí lưu trữ. Chủ sở hữu cần xem xét cả nguy cơ lưu quá hạn lẫn nguy cơ hủy quá sớm.

## 11. Ví dụ một mục retention trong hồ sơ kiểm soát

Ví dụ minh họa về một mục trong danh mục retention:

```yaml
record_class: privileged-password-config-audit
owner: security-engineering
purpose:
  - trace_approved_changes_to_password_kdf
  - support_internal_audit_and_incident_response
source:
  - configuration-management
  - deployment-platform
  - privileged-access-audit
data_classification: confidential
retention:
  duration: "[approved duration]"
  starts_from: event_time
  legal_hold_supported: true
storage:
  encryption_at_rest: required
  immutable_storage: required
  checksum_or_signature: required
access:
  read_roles:
    - security-auditor
    - incident-responder
  export_requires_approval: true
deletion:
  include_replicas_and_indexes: true
  backup_expiry_documented: true
  deletion_event_audited: true
review:
  owner_review_frequency: "[approved review interval]"
```

Các giá trị trong ngoặc vuông phải được thay bằng thời hạn và chu kỳ rà soát đã được phê duyệt. Đây là ví dụ cấu trúc, không phải chính sách đã được tổ chức thông qua. Một mục thực tế nên tham chiếu quyết định phê duyệt, yêu cầu áp dụng và runbook hủy dữ liệu.

## 12. Các lỗi thường gặp

- **Dùng một thời hạn cho mọi log:** không phản ánh khác biệt về mục đích, độ nhạy cảm và yêu cầu lưu hồ sơ.
- **Lưu vô thời hạn vì “có thể cần”:** làm tăng chi phí, rủi ro riêng tư và phạm vi thiệt hại nếu kho log bị lộ.
- **Không lưu đủ lâu để phát hiện sự cố trễ:** khiến nhóm điều tra thiếu dữ liệu để dựng timeline.
- **Chỉ xóa khỏi giao diện hoặc chỉ mục:** dữ liệu vẫn có thể tồn tại trong archive, backup, replica hoặc bản xuất.
- **Không áp dụng legal hold có kiểm soát:** có thể hủy dữ liệu cần bảo toàn hoặc giữ quá rộng ngoài phạm vi.
- **Cho cùng một quản trị viên quyền tạo và xóa log:** làm giảm khả năng phát hiện hành vi sửa đổi trái phép.
- **Tin checksum đặt cạnh tệp là đủ:** kẻ có quyền sửa cả hai có thể thay đổi bằng chứng mà không bị phát hiện.
- **Không kiểm tra khóa archive:** dữ liệu có thể tồn tại nhưng không thể giải mã khi cần kiểm toán.
- **Ghi password hash hoặc token vào log:** tạo thêm kho credential và mở rộng phạm vi rủi ro.
- **Không kiểm tra backup sau restore:** dữ liệu đã hết hạn hoặc đã xóa có thể quay lại hệ thống.

## 13. Tiêu chí hoàn tất

Một chương trình retention audit cho password hashing có thể xem là sẵn sàng khi:

- Danh mục dữ liệu xác định rõ audit log, operational log và compliance evidence cùng chủ sở hữu.
- Mỗi nhóm dữ liệu có mục đích, phân loại, thời hạn, mốc bắt đầu tính và căn cứ phê duyệt.
- Thời hạn lưu đã được đối chiếu với yêu cầu pháp lý, hợp đồng và chính sách nội bộ có liên quan.
- Audit log được bảo vệ bằng phân quyền, audit truy cập, mã hóa và biện pháp chống sửa đổi phù hợp.
- Log không chứa mật khẩu, hash người dùng thật, pepper, token, OTP hoặc secret.
- Có quy trình legal hold, hủy dữ liệu, xử lý backup/replica và ghi nhận kết quả hủy.
- Có thể xác minh nguồn gốc, checksum/chữ ký, timestamp và chain of custody của evidence.
- Có kiểm thử định kỳ cho ingest, truy cập, integrity, restore và deletion.
- Có metric/cảnh báo phát hiện mất log, lưu quá hạn, lỗi hủy và lỗi toàn vẹn.
- Chủ sở hữu rà soát retention khi thay đổi hệ thống, yêu cầu, rủi ro hoặc mục đích sử dụng.

Retention audit tốt giữ lại đủ bằng chứng để điều tra và chứng minh kiểm soát, đồng thời giới hạn thời gian tồn tại của dữ liệu nhạy cảm. Khi danh mục, thời hạn, quyền truy cập và quy trình hủy được xác định rõ, tổ chức có thể truy nguyên thay đổi liên quan password hashing mà không biến hệ thống log thành một kho credential thứ hai.
