# Điều tra log xác thực

## Mục tiêu

Sau bài này, bạn có thể đọc và liên kết các sự kiện xác thực để điều tra sự cố credential. Bạn sẽ nhận diện dấu hiệu brute force, password spraying, credential stuffing và đăng nhập bất thường; phân biệt các tín hiệu có thể quan sát trong luồng đăng nhập với nguy cơ dò mật khẩu ngoại tuyến sau khi cơ sở dữ liệu hash bị lộ; đồng thời biết cách bảo toàn bằng chứng và xử lý sự cố mà không làm lộ thêm thông tin xác thực.

## 1. Log xác thực giúp trả lời điều gì?

Log xác thực ghi lại những gì hệ thống đã quan sát trong quá trình kiểm tra danh tính: yêu cầu đăng nhập đến từ đâu, nhắm tới tài khoản nào, phương thức xác thực nào được dùng, kết quả ra sao và các bước tiếp theo như MFA, tạo phiên hay đặt lại mật khẩu. Khi được ghi nhất quán và có thể liên kết bằng request ID hoặc trace ID, log giúp dựng lại dòng thời gian và xác định phạm vi ảnh hưởng.

Log có giới hạn. Một loạt lần đăng nhập thất bại có thể cho thấy hành vi dò đoán, nhưng không chứng minh mật khẩu đã bị lộ. Một lần đăng nhập thành công cũng không tự chứng minh chủ tài khoản là người thực hiện. Quan trọng hơn, dò mật khẩu ngoại tuyến thường diễn ra trên bản sao hash mà kẻ tấn công đã lấy được; hoạt động tính toán đó không tạo ra request đăng nhập trên hệ thống của bạn. Điều tra sự cố credential cần kết hợp log xác thực với audit log của cơ sở dữ liệu, kho lưu trữ, backup, hệ thống quản trị và dịch vụ quản lý bí mật.

Password hashing bảo vệ mật khẩu đã lưu bằng cách biến mật khẩu thành giá trị kiểm tra một chiều có salt và chi phí tính toán. Argon2id, bcrypt, scrypt và PBKDF2 là các lựa chọn dành cho password hashing; chúng không phải cơ chế mã hóa để giải mã lấy lại mật khẩu. Log vận hành có thể ghi tên thuật toán và mã chính sách hash để điều tra cấu hình, nhưng tuyệt đối không cần ghi mật khẩu, salt hay digest. Nếu log chứa bản hash, log đã trở thành một bản sao dữ liệu có thể bị dùng để dò mật khẩu ngoại tuyến.

## 2. Phân biệt các kiểu tấn công qua dấu hiệu

Các kiểu tấn công có thể tạo ra những mẫu sự kiện khác nhau. Bảng dưới đây mô tả tín hiệu thường gặp, không phải quy tắc kết luận tuyệt đối.

| Kiểu tấn công | Mẫu thường thấy trong log | Điều cần kiểm tra |
|---|---|---|
| Brute force | Nhiều lần thử mật khẩu vào một hoặc một số ít tài khoản, thường từ cùng nguồn | Tần suất theo nguồn và tài khoản, kết quả xác minh, rate limit và khóa tạm thời |
| Password spraying | Một nguồn thử một vài mật khẩu phổ biến trên nhiều tài khoản | Số tài khoản phân biệt theo nguồn trong một cửa sổ thời gian; phân bố lỗi theo tài khoản |
| Credential stuffing | Nhiều cặp tên tài khoản/mật khẩu đã bị lộ được thử trên dịch vụ; có thể phân tán qua nhiều IP | Nhiều tài khoản bị thử, thiết bị hoặc mạng phân tán, đăng nhập thành công bất thường, dấu hiệu bot |
| Dò mật khẩu ngoại tuyến | Kẻ tấn công lấy bản sao hash rồi thử đoán trên hạ tầng riêng | Audit truy cập DB, backup, export, quyền quản trị, truy cập kho bí mật; log đăng nhập không thể quan sát trực tiếp việc đoán |
| Chiếm quyền phiên | Request dùng cookie hoặc token của phiên đã xác thực từ thiết bị/vị trí bất thường | Sự kiện tạo phiên, refresh token, thay đổi thiết bị, thu hồi phiên và các thao tác nhạy cảm sau đăng nhập |

**Brute force** thường tập trung nhiều lần thử vào một tài khoản hoặc nhóm nhỏ. **Password spraying** phân tán số lần thử trên nhiều tài khoản để tránh ngưỡng giới hạn theo từng tài khoản. **Credential stuffing** dùng danh sách thông tin đăng nhập bị lộ từ nơi khác; kẻ tấn công có thể thử nhiều tài khoản với một vài mật khẩu đã biết. Các hành vi có thể kết hợp, và botnet hoặc proxy khiến một nguồn IP đơn lẻ không đủ để nhận diện.

Một lần đăng nhập từ quốc gia hoặc thiết bị mới chỉ là tín hiệu cần xác minh. Người dùng có thể đi du lịch, đổi mạng hoặc cài lại thiết bị. Hãy kết hợp vị trí gần đúng, lịch sử thiết bị, MFA, hành vi sau đăng nhập và các sự kiện thay đổi thông tin bảo mật trước khi kết luận.

## 3. Thiết kế sự kiện log đủ để điều tra

Một sự kiện xác thực nên có cấu trúc ổn định, dùng timestamp UTC và các trường có ý nghĩa rõ ràng. Ví dụ schema:

| Trường | Mục đích | Lưu ý |
|---|---|---|
| `timestamp` | Sắp xếp sự kiện theo thời gian | Dùng UTC; đồng bộ đồng hồ giữa các máy |
| `event` | Tên sự kiện | Ví dụ `auth.password.verify`, `auth.mfa.challenge`, `auth.session.created` |
| `outcome` | Kết quả tổng quát | `success`, `failure`, `denied`, `error` |
| `reason` | Lý do nội bộ đã chuẩn hóa | Ví dụ `invalid_password`, `rate_limited`, `account_disabled`; không trả chi tiết nhạy cảm cho client |
| `request_id`, `trace_id` | Liên kết các bước trong cùng request | Sinh ID không chứa dữ liệu người dùng |
| `subject_ref` | Liên kết sự kiện của cùng tài khoản | Dùng mã nội bộ hoặc định danh giả danh có kiểm soát; không đưa email vào nhãn metrics |
| `source_ip` | Điều tra nguồn request | Hạn chế quyền truy cập và thời gian lưu theo chính sách |
| `client_context` | Hỗ trợ nhận diện client | Chỉ giữ trường cần thiết; tránh lưu toàn bộ header tùy ý |
| `auth_method`, `mfa_result` | Biết phương thức và kết quả xác thực | Không ghi OTP, mã dự phòng hoặc nội dung challenge |
| `hash_scheme`, `hash_policy` | Biết cấu hình hash được dùng khi xác minh | Chỉ ghi tên thuật toán và mã chính sách; không ghi chuỗi hash, salt hoặc digest |
| `verify_duration_ms` | Đo chi phí xác minh | Dùng để phát hiện thay đổi độ trễ và áp lực tài nguyên |
| `session_ref` | Liên kết sự kiện vòng đời phiên | Dùng ID tham chiếu không thể dùng làm bearer token |

Ví dụ một sự kiện thất bại đã được chuẩn hóa:

~~~json
{
  "timestamp": "2026-11-29T10:15:22.481Z",
  "event": "auth.password.verify",
  "outcome": "failure",
  "reason": "invalid_password",
  "service": "identity-api",
  "environment": "production",
  "request_id": "req-7f21c",
  "trace_id": "tr-5b810",
  "subject_ref": "acct-ref-v2-8d91",
  "source_ip": "203.0.113.42",
  "auth_method": "password",
  "hash_scheme": "argon2id",
  "hash_policy": "pwd-v3",
  "verify_duration_ms": 94
}
~~~

Các giá trị trên chỉ là dữ liệu minh họa. `subject_ref` cần được tạo theo một quy trình nhất quán để điều tra có thể liên kết nhiều sự kiện của cùng tài khoản. Nếu dùng HMAC để giả danh định danh tài khoản, khóa HMAC phải được quản lý riêng, có quyền truy cập hạn chế và có kế hoạch xoay vòng. Không dùng hash không khóa của email hoặc username làm mã giả danh vì dữ liệu đầu vào có thể dễ đoán.

Ghi nhận sự kiện ở những ranh giới quan trọng: bắt đầu và kết thúc xác minh mật khẩu, kết quả MFA, tạo hoặc thu hồi phiên, thay đổi mật khẩu, yêu cầu và hoàn tất reset, thay đổi email hoặc số điện thoại khôi phục, thay đổi yếu tố MFA, khóa hoặc mở khóa tài khoản. Không nhất thiết ghi mọi bước nội bộ nếu chúng không giúp điều tra; điều quan trọng là có thể dựng được trình tự và kết quả cuối cùng.

## 4. Những dữ liệu tuyệt đối không đưa vào log

Log thường được gửi đến nhiều hệ thống: collector, SIEM, kho phân tích, dashboard, bản export và bản sao lưu. Mỗi bản sao làm tăng phạm vi người có thể truy cập dữ liệu. Vì vậy, hãy thiết kế từ đầu để log không trở thành nơi lưu bí mật.

Không ghi:

- Mật khẩu người dùng, kể cả khi xác minh thất bại.
- Chuỗi hash mật khẩu, salt, pepper hoặc khóa mã hóa.
- Access token, refresh token, session cookie, API key, authorization header hay mã khôi phục.
- OTP, mã dự phòng MFA, nội dung câu trả lời bảo mật hoặc liên kết reset còn hiệu lực.
- Toàn bộ request body có thể chứa thông tin xác thực.
- Thông tin cá nhân không cần thiết cho mục đích điều tra.

Không ghi bí mật rồi dựa vào bước che dữ liệu ở dashboard. Dữ liệu có thể đã được lưu trong log gốc hoặc bản sao trước khi che. Hãy chỉ phát ra các trường đã cho phép. Nếu cần xem request body khi xử lý lỗi, phải dùng cơ chế debug có kiểm soát, che dữ liệu trước khi lưu và có thời hạn rất ngắn; mặc định không thu thập trường xác thực.

Chuẩn hóa và làm sạch giá trị do client cung cấp để ngăn log injection, chẳng hạn ký tự xuống dòng làm giả một bản ghi khác. Giới hạn độ dài trường, kiểm tra kiểu dữ liệu và loại bỏ trường tùy ý. Không dùng email, username, IP, session ID hoặc request ID làm nhãn metric có cardinality cao; metrics nên dùng nhãn có tập giá trị nhỏ như thuật toán, chính sách, phương thức và kết quả.

## 5. Tìm mẫu bất thường bằng cách tương quan

Đừng điều tra từng dòng log một cách rời rạc. Hãy tổng hợp theo nhiều chiều và đối chiếu với đường cơ sở của dịch vụ. Các truy vấn sau là ví dụ SQL tổng quát; tên bảng, hàm thời gian và cú pháp có thể cần điều chỉnh theo hệ thống log.

**Một nguồn thử nhiều tài khoản trong 10 phút** — tín hiệu có thể phù hợp với password spraying hoặc credential stuffing:

~~~sql
SELECT
    source_ip,
    COUNT(*) AS attempts,
    COUNT(DISTINCT subject_ref) AS accounts,
    SUM(CASE WHEN outcome = 'success' THEN 1 ELSE 0 END) AS successes
FROM auth_events
WHERE event = 'auth.password.verify'
  AND timestamp >= CURRENT_TIMESTAMP - INTERVAL '10 minutes'
GROUP BY source_ip
HAVING COUNT(*) >= 30
   AND COUNT(DISTINCT subject_ref) >= 10
ORDER BY attempts DESC;
~~~

**Một tài khoản bị thử từ nhiều nguồn** — có thể là tấn công phân tán hoặc người dùng đổi mạng liên tục:

~~~sql
SELECT
    subject_ref,
    COUNT(*) AS attempts,
    COUNT(DISTINCT source_ip) AS source_count,
    SUM(CASE WHEN outcome = 'success' THEN 1 ELSE 0 END) AS successes
FROM auth_events
WHERE event = 'auth.password.verify'
  AND timestamp >= CURRENT_TIMESTAMP - INTERVAL '15 minutes'
GROUP BY subject_ref
HAVING COUNT(*) >= 10
   AND COUNT(DISTINCT source_ip) >= 5
ORDER BY attempts DESC;
~~~

Các ngưỡng 30, 10, 15 phút trong ví dụ chỉ nhằm minh họa cách nhóm dữ liệu. Không coi chúng là ngưỡng an toàn phổ quát. Hãy hiệu chỉnh theo lưu lượng bình thường, quy mô người dùng, mô hình mạng, giờ cao điểm và mức độ rủi ro. Một IP NAT của doanh nghiệp có thể đại diện cho nhiều người dùng hợp lệ; một cuộc tấn công phân tán có thể không vượt ngưỡng của bất kỳ IP riêng lẻ nào.

**Đăng nhập thành công sau chuỗi thất bại** cần được xem xét cùng MFA và sự kiện sau đăng nhập. Một truy vấn điều tra có thể lấy các lần xác minh thành công, rồi tìm số lần thất bại gần trước đó của cùng `subject_ref` trong một cửa sổ thời gian. Khi thấy mẫu này, kiểm tra thêm thiết bị, IP, kết quả MFA, tạo phiên, thay đổi mật khẩu, thêm yếu tố MFA và các thao tác nhạy cảm. Đăng nhập thành công sau nhiều lần thất bại có thể là chủ tài khoản nhớ đúng mật khẩu sau vài lần gõ sai; chỉ nên nâng mức nghi ngờ khi có thêm tín hiệu.

Cần quan sát cả tỷ lệ và số lượng tuyệt đối. Ví dụ, tỷ lệ thất bại tăng từ 1% lên 5% có thể là bất thường, nhưng nếu chỉ có vài request thì tác động khác hẳn hàng nghìn lần thử mỗi phút. Đặt cảnh báo theo baseline và theo cửa sổ thời gian; tách traffic production khỏi kiểm thử, health check và hoạt động của đội hỗ trợ.

## 6. Liên kết log xác thực với vòng đời credential

Một lần xác minh mật khẩu chỉ là một bước trong chuỗi sự kiện. Khi điều tra, hãy dựng timeline theo `subject_ref`, `request_id`, `trace_id` và `session_ref`:

1. Request đăng nhập được tiếp nhận.
2. Xác minh mật khẩu thành công hoặc thất bại, cùng `hash_policy` đã dùng.
3. MFA được yêu cầu, hoàn tất, thất bại hoặc bị bỏ qua theo chính sách.
4. Phiên được tạo, refresh, thu hồi hoặc bị từ chối.
5. Có hay không thay đổi mật khẩu, email khôi phục, số điện thoại hoặc yếu tố MFA.
6. Có hay không hoạt động nhạy cảm sau đăng nhập như tải dữ liệu, tạo API key, thay đổi quyền hoặc thêm thiết bị tin cậy.

Nếu một tài khoản có đăng nhập thành công từ client lạ, sau đó thêm yếu tố MFA mới và thu hồi yếu tố cũ, đây là chuỗi cần ưu tiên điều tra. Nếu tài khoản chỉ có vài lần thất bại rồi đăng nhập thành công từ thiết bị quen thuộc, kết quả có thể là người dùng nhập sai. Kết luận cần dựa trên toàn bộ chuỗi và bằng chứng bổ sung.

Khi thấy `hash_policy` thay đổi trong log, kiểm tra registry chính sách để biết thuật toán, biến thể và tham số tương ứng. Một mã chính sách như `pwd-v3` phải ánh xạ đến cấu hình bất biến. Thay đổi chính sách có thể làm thời gian xác minh tăng; cần đối chiếu `verify_duration_ms`, CPU và bộ nhớ để phân biệt hoạt động bình thường sau rollout với hành vi gây quá tải.

Nếu có nhiều lỗi parse hash hoặc hash không thuộc định dạng được hỗ trợ, điều tra khả năng dữ liệu bị hỏng, triển khai sai, migration chưa hoàn tất hoặc có thao tác trái phép lên bảng credential. Đây không tự động là bằng chứng mật khẩu bị dò. So sánh với thời điểm phát hành, lịch sử migration, audit DB và các thay đổi quyền truy cập.

## 7. Điều tra nghi vấn lộ hash và dò đoán ngoại tuyến

Khi có dấu hiệu bảng credential bị truy cập hoặc export trái phép, mở một nhánh điều tra riêng. Xác định dữ liệu nào có thể đã bị đọc, thời điểm, tài khoản hoặc dịch vụ thực hiện, phạm vi bản sao và liệu kẻ tấn công có thể lấy được cả thành phần bí mật bổ sung hay không.

Kiểm tra các nguồn bằng chứng:

- Audit log của cơ sở dữ liệu: truy vấn đọc hàng loạt, export, dump, truy cập ngoài giờ hoặc từ danh tính lạ.
- Audit của backup, snapshot, object storage, data warehouse và công cụ hỗ trợ vận hành.
- Lịch sử cấp quyền, tài khoản dịch vụ, kết nối quản trị và thay đổi cấu hình mạng.
- Secret manager hoặc HSM: truy cập pepper, khóa mã hóa hay bí mật liên quan.
- Log của pipeline, máy chủ ứng dụng và công cụ triển khai có thể đã nhận bản sao dữ liệu.

Salt thường được lưu cùng hash và không cần giữ bí mật; tác dụng của salt là làm cho mỗi mật khẩu có đầu vào băm riêng, ngăn việc dùng trước bảng tra cứu chung. Pepper là bí mật bổ sung nếu hệ thống có triển khai, thường được giữ ngoài cơ sở dữ liệu. Pepper không thay thế salt hoặc password hashing có chi phí cao. Nếu pepper bị lộ cùng database, giả định rằng lớp bảo vệ bổ sung này đã mất hiệu lực.

Nếu hash bị sao chép, kẻ tấn công có thể thử đoán mật khẩu ngoại tuyến mà không tạo thêm sự kiện trên dịch vụ đăng nhập. Khả năng chống chịu phụ thuộc thuật toán, tham số, độ dài và tính khó đoán của mật khẩu, cũng như việc salt có duy nhất hay không. Argon2id thường là lựa chọn ưu tiên khi có thể triển khai; bcrypt, scrypt hoặc PBKDF2 có thể vẫn xuất hiện trong hệ thống cũ và cần được đánh giá theo tham số cụ thể. Chỉ nhìn tên thuật toán là chưa đủ để kết luận mức độ an toàn.

Rehash on login giúp nâng cấp bản ghi khi người dùng đăng nhập đúng, nhưng không làm mất bản sao hash mà kẻ tấn công đã lấy trước đó. Nếu mật khẩu gốc đã bị đoán từ bản sao đó, việc ứng dụng lưu hash mới không đổi được mật khẩu của người dùng. Với sự cố lộ hash, cần đánh giá yêu cầu đổi mật khẩu, thu hồi phiên và reset credential theo phạm vi ảnh hưởng; đồng thời điều tra nguyên nhân truy cập dữ liệu. Không chờ inventory tự chuyển đổi hết mới xử lý tài khoản có nguy cơ bị chiếm quyền.

## 8. Quy trình xử lý sự cố credential

Khi cảnh báo xuất hiện, thực hiện các bước theo thứ tự để giảm tác động và giữ lại bằng chứng.

**Xác minh cảnh báo.** Kiểm tra nguồn phát hiện, thời gian, môi trường, độ tin cậy của trường log và baseline. Loại trừ kiểm thử đã được phê duyệt, lỗi cấu hình hoặc sự kiện trùng lặp. Không xóa log hoặc thay đổi dữ liệu gốc trong lúc xác minh.

**Xác định phạm vi.** Nhóm sự kiện theo tài khoản, nguồn, thiết bị, phương thức xác thực và khoảng thời gian. Tìm các lần đăng nhập thành công đáng ngờ, phiên còn hiệu lực, thay đổi yếu tố khôi phục và hành động nhạy cảm. Phân biệt nghi vấn tấn công trực tuyến với nghi vấn truy cập trái phép vào kho hash.

**Bảo toàn bằng chứng.** Lưu bản trích xuất log liên quan cùng metadata về nguồn, thời điểm lấy và người thực hiện. Giữ bản gốc bất biến hoặc dùng kho log có kiểm soát truy cập, audit và cơ chế phát hiện sửa đổi. Đồng bộ thời gian, ghi lại truy vấn và phạm vi lọc để người khác có thể tái lập kết quả. Chỉ chia sẻ phần dữ liệu tối thiểu cần thiết.

**Khoanh vùng.** Tùy mức độ và bằng chứng, áp dụng rate limit, chặn nguồn rõ ràng độc hại, step-up MFA, tạm dừng thao tác nhạy cảm hoặc yêu cầu xác minh bổ sung. Với tài khoản có dấu hiệu bị chiếm quyền, thu hồi các phiên và refresh token, reset mật khẩu qua quy trình an toàn, kiểm tra và khôi phục yếu tố MFA. Tránh khóa hàng loạt tài khoản chỉ dựa trên số lần thất bại vì kẻ tấn công có thể lợi dụng để gây từ chối dịch vụ.

**Loại bỏ nguyên nhân và khôi phục.** Vá điểm truy cập dữ liệu, thu hồi quyền hoặc khóa bị lộ, sửa cấu hình log, tăng bảo vệ kho backup và xác minh lại đường đi của dữ liệu credential. Nếu phát hiện lộ pepper hoặc bí mật liên quan, thực hiện quy trình xoay vòng khóa phù hợp và đánh giá tài khoản bị ảnh hưởng. Thử nghiệm khôi phục và xác minh trước khi gỡ biện pháp khẩn cấp.

**Theo dõi sau sự cố.** Duy trì cảnh báo tăng cường cho tài khoản, nguồn và chính sách bị ảnh hưởng. Theo dõi đăng nhập thành công bất thường, reset, thêm MFA, phát hành token và các lần thử lại. Ghi lại nguyên nhân gốc, khoảng thời gian phơi nhiễm, dữ liệu bị ảnh hưởng, hành động xử lý và điểm cần cải thiện.

## 9. Tình huống thực hành: nhiều lần thất bại rồi có đăng nhập thành công

Giả sử SIEM phát hiện trong 12 phút có 420 lần xác minh thất bại trên 85 tài khoản từ nhiều IP. Sau đó, ba tài khoản có đăng nhập thành công. Một trong ba tài khoản thêm thiết bị tin cậy mới và tạo API key.

Không nên kết luận chỉ từ con số 420. Hãy kiểm tra:

1. Các IP có thuộc một ASN, proxy hoặc dải mạng liên quan không? Có user agent, dấu hiệu tự động hóa hoặc nhịp request giống nhau không?
2. Mỗi IP thử một tài khoản hay nhiều tài khoản? Mỗi tài khoản bị thử từ bao nhiêu IP? Mẫu nào phù hợp với spraying hoặc stuffing?
3. Ba lần thành công có dùng mật khẩu đúng, MFA có hoàn tất không, thiết bị có từng được thấy trước đó không?
4. Sau đăng nhập, tài khoản có đổi mật khẩu, thêm MFA, tạo API key, tải dữ liệu hoặc thay đổi quyền không?
5. Có bằng chứng từ nguồn khác cho thấy danh sách credential đã bị lộ hoặc có truy cập trái phép vào kho hash không?

Nếu một tài khoản tạo API key từ thiết bị lạ ngay sau chuỗi đăng nhập đáng ngờ, ưu tiên thu hồi phiên và API key, xác minh chủ tài khoản qua kênh tin cậy, reset mật khẩu và kiểm tra hoạt động sử dụng key. Mở rộng điều tra sang hai tài khoản còn lại và các tài khoản có cùng mẫu thử. Nếu chỉ thấy thất bại mà không có đăng nhập thành công hoặc hoạt động tiếp theo, tiếp tục theo dõi và điều chỉnh biện pháp giới hạn theo mức rủi ro.

Hãy ghi kết luận dựa trên bằng chứng: điều gì đã được xác nhận, điều gì mới là giả thuyết, dữ liệu nào còn thiếu và hành động nào đã thực hiện. Điều này giúp đội ứng phó tránh nhầm một cảnh báo thống kê với sự cố đã được chứng minh.

## 10. Checklist điều tra

- [ ] Log có timestamp UTC, event name, outcome, reason và request/trace ID nhất quán.
- [ ] Có thể liên kết sự kiện theo tài khoản giả danh, nguồn, thiết bị và vòng đời phiên.
- [ ] Log chỉ ghi thuật toán và mã hash policy khi cần; không chứa mật khẩu, hash, salt, pepper, token hoặc OTP.
- [ ] Có baseline và truy vấn theo cả nguồn lẫn tài khoản để phát hiện brute force, spraying và stuffing.
- [ ] Đã kiểm tra MFA, tạo/thu hồi phiên, reset mật khẩu và thao tác nhạy cảm sau đăng nhập.
- [ ] Nếu nghi lộ hash, đã kiểm tra audit DB, backup, export, storage và secret manager.
- [ ] Bằng chứng được lưu giữ có kiểm soát, có nguồn gốc và có thể tái lập.
- [ ] Biện pháp khoanh vùng tương xứng, tránh khóa hàng loạt gây từ chối dịch vụ.
- [ ] Có kế hoạch phục hồi, theo dõi sau sự cố và ghi lại nguyên nhân gốc.

Điều tra log xác thực hiệu quả cần kết hợp mẫu đăng nhập, kết quả MFA, vòng đời phiên và audit truy cập dữ liệu. Log giúp xác định những gì hệ thống đã quan sát; khi nghi ngờ hash bị lấy cắp, phải kiểm tra cả nơi lưu trữ và các bản sao vì dò đoán ngoại tuyến có thể diễn ra hoàn toàn bên ngoài dịch vụ xác thực.
