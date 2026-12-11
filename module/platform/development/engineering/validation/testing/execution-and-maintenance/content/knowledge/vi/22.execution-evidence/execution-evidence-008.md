# Che dữ liệu nhạy cảm trong ảnh, log và artifact

Bằng chứng kiểm thử cần đủ chi tiết để tái hiện và điều tra lỗi, nhưng không được làm lộ mật khẩu, token, cookie, khóa bí mật, dữ liệu cá nhân hoặc thông tin nội bộ không cần thiết. Screenshot, log, HAR, trace, report, database dump và file nén đều có thể chứa dữ liệu nhạy cảm ngoài phần nội dung mà người tạo dự định chia sẻ.

Che dữ liệu nhạy cảm (redaction) là một phần của quy trình thu thập và quản lý evidence. Việc này cần bắt đầu từ thiết kế logging và test data, tiếp tục ở bước tạo bản evidence, rồi được kiểm tra trước khi upload hoặc bàn giao. Một hình chữ nhật đen đặt trên ảnh nhưng chưa flatten, một file PDF chỉ phủ lớp che, hoặc một log đã ẩn token ở giao diện nhưng vẫn giữ giá trị trong file gốc đều có thể làm lộ dữ liệu.

Bài này hướng dẫn phân loại dữ liệu, chọn cách redaction phù hợp, xử lý screenshot/recording, log, HAR/network trace, PDF và archive, đồng thời bảo toàn khả năng truy vết. Nguyên tắc quan trọng là chỉ chia sẻ bản đã làm sạch; bản gốc cần được giữ trong vùng lưu trữ có quyền truy cập hạn chế khi còn cần cho điều tra hoặc yêu cầu kiểm toán.

## 1. Mục tiêu của việc che dữ liệu

Evidence có hai yêu cầu cùng lúc:

- **Đủ giá trị kỹ thuật:** người đọc có thể hiểu thao tác, thời điểm, trạng thái, lỗi, request liên quan và điều kiện tái hiện.
- **Đủ an toàn để chia sẻ:** không chứa secret, thông tin cá nhân hoặc dữ liệu ngoài phạm vi cần thiết.

Che quá ít có thể làm lộ thông tin. Che quá nhiều có thể làm mất bằng chứng cần để phân tích. Vì vậy, trước khi redaction cần xác định mục đích sử dụng evidence và trường nào thực sự cần giữ.

Ví dụ, khi báo lỗi API trả 403, người điều tra thường cần method, route, status, error code, request ID, role đã được chuẩn hóa và timestamp. Họ thường không cần bearer token, session cookie, email thật hay toàn bộ request body có dữ liệu khách hàng.

## 2. Nhận diện các nhóm dữ liệu nhạy cảm

Các nhóm thường xuất hiện trong evidence kiểm thử:

| Nhóm | Ví dụ | Cách xử lý thường dùng |
|---|---|---|
| Authentication secret | Password, bearer token, refresh token, session cookie | Loại bỏ hoàn toàn hoặc thay placeholder |
| Cryptographic secret | Private key, signing key, client certificate secret | Không đưa vào evidence chia sẻ |
| Service credential | API key, database password, connection string | Redact; thay bằng tên secret reference |
| Personal data | Họ tên, email, số điện thoại, địa chỉ, định danh | Mask, pseudonymize hoặc loại bỏ theo mục đích |
| Financial/transaction data | Số tài khoản, thẻ, giao dịch, hóa đơn | Mask hoặc dùng dữ liệu tổng hợp |
| Health/regulated data | Hồ sơ, kết quả xét nghiệm hoặc dữ liệu được bảo vệ | Loại bỏ hoặc dùng synthetic data |
| Internal infrastructure | Hostname, IP nội bộ, topology, account name | Giữ ở mức cần thiết hoặc thay alias |
| Business confidential | Giá, hợp đồng, customer record, chiến lược | Mask hoặc chỉ chia sẻ trường tối thiểu |
| User-generated content | Nội dung chat, file upload, comment | Kiểm tra và redaction theo policy |
| Browser/device metadata | Tab title, URL, notification, clipboard | Chỉ giữ phần cần cho reproduction |

Không phải mọi ID đều vô hại. User ID, tenant ID, order ID hoặc URL path có thể liên kết đến một người hoặc giao dịch cụ thể. Phân loại theo khả năng nhận diện và liên kết dữ liệu, không chỉ theo tên field.

## 3. Phân biệt redaction, masking, pseudonymization và anonymization

Các kỹ thuật này có mục tiêu khác nhau:

| Kỹ thuật | Cách làm | Có thể khôi phục hoặc liên kết lại? |
|---|---|---|
| Redaction | Loại bỏ giá trị khỏi bản chia sẻ | Không từ bản đã redacted nếu xử lý đúng |
| Masking | Ẩn một phần, ví dụ chỉ giữ 4 ký tự cuối | Có thể lộ một phần hoặc suy ra trong một số trường hợp |
| Pseudonymization | Thay định danh bằng alias ổn định | Có thể liên kết lại nếu còn mapping/key |
| Anonymization | Biến đổi để không còn khả năng nhận diện hợp lý | Khó hoặc không thể liên kết lại nếu làm đúng; cần đánh giá rủi ro tái nhận diện |

Ví dụ email `minh@example.test` có thể được thay bằng `[EMAIL_01]`. Nếu cùng người xuất hiện ở nhiều log, alias ổn định giúp nối sự kiện mà không tiết lộ email. Đây là pseudonymization, không phải anonymization tuyệt đối.

Không gọi dữ liệu là “anonymous” chỉ vì đã bỏ tên. Timestamp, địa điểm, ID giao dịch hoặc các trường kết hợp có thể nhận diện lại đối tượng.

## 4. Chọn dữ liệu cần giữ theo mục đích evidence

Trước khi che, viết rõ câu hỏi mà evidence cần trả lời:

- Người dùng đã thực hiện thao tác nào?
- Lỗi xuất hiện ở màn hình hoặc component nào?
- Request nào thất bại?
- API trả status và error code gì?
- Sự kiện xảy ra theo thứ tự nào?
- Có thể nối client log với server trace không?
- Môi trường/build/browser nào liên quan?

Giữ các trường phục vụ câu hỏi đó và loại bỏ phần còn lại. Ví dụ:

| Trường | Giá trị gốc | Bản chia sẻ |
|---|---|---|
| Method | POST | POST |
| URL | `/api/users/93821?email=...` | `/api/users/[USER_ID]?email=[REDACTED]` |
| Status | 403 | 403 |
| Request ID | `req-7a21` | Giữ nếu không chứa thông tin nhạy cảm |
| Authorization | Bearer token thật | `[REDACTED]` |
| Email | Email thật | `[EMAIL_01]` hoặc `[REDACTED]` |
| Timestamp | Thời điểm chính xác | Giữ hoặc dịch chuyển nhất quán theo policy |
| Error code | `ROLE_NOT_ALLOWED` | Giữ |

Không xóa toàn bộ request/response nếu chỉ cần che vài trường. Nhưng cũng không giữ nguyên body chỉ vì tiện cho việc debug.

## 5. Quy trình redaction tổng thể

Một quy trình có thể áp dụng cho mọi loại evidence:

1. **Xác định mục đích và người nhận:** evidence dùng cho defect nội bộ, nhà cung cấp hay báo cáo rộng hơn?
2. **Phân loại nguồn:** screenshot, video, text log, HAR, PDF, archive, dump hoặc trace.
3. **Chọn trường cần giữ:** xác định thông tin tối thiểu để tái hiện và truy vết.
4. **Tạo bản làm việc:** sao chép từ nguồn vào vùng xử lý có kiểm soát.
5. **Redact ở định dạng gốc:** xử lý nội dung, metadata, layer, attachment và file lồng nhau.
6. **Xuất bản chia sẻ:** tạo file mới đã flatten/serialize theo cách không giữ dữ liệu bị che.
7. **Kiểm tra độc lập:** tìm secret, OCR, extract text, mở archive và kiểm tra metadata.
8. **Ghi manifest:** nguồn, bản dẫn xuất, công cụ, rule version, người thực hiện và thời điểm.
9. **Phê duyệt và phát hành:** chỉ upload bản đã đạt kiểm tra.
10. **Quản lý retention:** lưu, hạn chế truy cập hoặc xóa bản gốc theo policy.

Không chỉnh sửa trực tiếp bản evidence gốc nếu cần bảo toàn tính toàn vẹn điều tra. Bản chia sẻ là một derivative có liên kết với bản gốc thông qua manifest và hash.

## 6. Che dữ liệu trong screenshot

Screenshot trình duyệt hoặc ứng dụng có thể chứa nhiều dữ liệu ngoài vùng chính:

- Tên người dùng, email, avatar hoặc account identifier.
- URL có token, email, tenant ID hoặc query parameter.
- Tab title, bookmark, notification hoặc nội dung ứng dụng khác.
- DevTools hiển thị header, cookie hoặc request payload.
- Nội dung clipboard, autocomplete hoặc password manager.
- Dữ liệu khách hàng trong bảng, popup hoặc tooltip.
- QR code, barcode hoặc mã tham chiếu có thể tra ngược.

Trước khi chụp, dùng tài khoản test và dữ liệu tổng hợp nếu có thể. Đóng tab không liên quan, tắt notification, bỏ thông tin cá nhân khỏi viewport và xác định vùng cần chứng minh. Nếu cần chụp DevTools, kiểm tra cả Headers, Payload, Preview và Response.

## 7. Redact ảnh theo cách không thể bỏ lớp che

Không nên chỉ đặt một hình chữ nhật đen trong editor rồi lưu file có thể tiếp tục chỉnh sửa. Nếu hình che là layer riêng, người nhận có thể di chuyển hoặc xóa layer để lộ nội dung gốc.

Quy trình an toàn hơn:

- Tạo bản sao ảnh gốc trong vùng hạn chế.
- Dùng vùng che opaque, không trong suốt, phủ kín dữ liệu cần loại bỏ.
- Flatten/rasterize hoặc export thành ảnh mới đã hợp nhất nội dung.
- Loại bỏ layer, object ẩn và metadata không cần thiết.
- Mở lại file xuất mới bằng viewer độc lập.
- Phóng to vùng che để kiểm tra không còn pixel/viền đọc được.
- Kiểm tra OCR hoặc tìm kiếm text nếu ảnh có nội dung chữ.
- Kiểm tra thumbnail/preview được nhúng nếu định dạng có hỗ trợ.

Blur hoặc pixelation không phải lúc nào cũng an toàn. Một phần chữ ngắn, số tài khoản hoặc khuôn mặt có thể vẫn suy ra được. Khi cần che hoàn toàn, dùng vùng phủ đặc và xuất bản đã flatten.

## 8. Kiểm tra metadata và nội dung ẩn của ảnh

Ảnh có thể chứa metadata ngoài pixel hiển thị:

- EXIF: thời gian, camera, GPS hoặc thiết bị.
- IPTC/XMP: tác giả, mô tả, keyword và lịch sử chỉnh sửa.
- Thumbnail ảnh gốc.
- Profile màu hoặc thông tin ứng dụng.
- Tên file có username, customer ID hoặc case reference.
- Layer hoặc object phụ thuộc định dạng.

Khi xuất ảnh chia sẻ, chỉ giữ metadata cần thiết. Xóa GPS, tên tác giả hoặc comment nội bộ nếu không phục vụ điều tra. Đặt tên file theo Run ID và Evidence ID thay vì tên người dùng hoặc dữ liệu khách hàng.

Kiểm tra metadata bằng công cụ phù hợp với định dạng. Không cho rằng “đã lưu thành PNG/JPEG” tự động loại bỏ mọi thông tin nhạy cảm; cần mở file xuất và xác minh.

## 9. Che dữ liệu trong video và recording

Video màn hình có thể lộ dữ liệu trong một frame ngắn, notification, tab khác hoặc lúc người dùng mở DevTools.

Cần kiểm tra:

- Toàn bộ timeline, không chỉ frame đầu/cuối.
- Notification xuất hiện bất ngờ.
- Tooltip, dropdown, autocomplete và clipboard.
- URL hoặc token xuất hiện thoáng qua.
- Audio có đọc tên, email hoặc thông tin xác thực.
- Preview/thumbnail và metadata.
- Track phụ đề hoặc transcript nếu có.

Nếu cần redaction, áp dụng che trên toàn bộ khoảng thời gian mà dữ liệu xuất hiện rồi render thành video mới. Kiểm tra frame-by-frame ở vùng rủi ro và phát lại file đã xuất. Không chỉ thêm một overlay có thể tắt trong project video.

Với lỗi cần chứng minh timing, giữ frame rate, timestamp tương đối và thứ tự thao tác. Có thể thay dữ liệu hiển thị bằng alias nhưng cần bảo đảm video vẫn thể hiện đúng trạng thái lỗi.

## 10. Thiết kế logging an toàn từ nguồn

Redaction hiệu quả nhất bắt đầu trước khi log được ghi. Nên ưu tiên structured logging với allowlist các field được phép thay vì log toàn bộ object rồi cố lọc secret sau đó.

Ví dụ log phù hợp:

~~~json
{
  "timestamp": "2026-12-11T04:10:00Z",
  "level": "WARN",
  "event": "profile_update_rejected",
  "request_id": "req-7a21",
  "route": "/api/profiles/{profileId}",
  "method": "PATCH",
  "status": 403,
  "user_ref": "USER_01",
  "error_code": "ROLE_NOT_ALLOWED"
}
~~~

Ví dụ này giữ thông tin cần điều tra nhưng không ghi email, token hoặc toàn bộ profile. Route template giúp tránh log ID cá nhân trong URL.

Không serialize toàn bộ request, response, entity hoặc authentication context vào log chỉ để thuận tiện. Chỉ ghi field đã được review.

## 11. Các trường không nên ghi vào log

Các trường thường cần loại bỏ hoặc mask ngay từ application:

- `Authorization`, `Proxy-Authorization`.
- `Cookie`, `Set-Cookie`.
- Password, PIN, OTP, reset token.
- Access token, refresh token, API key.
- Private key, signing secret, client secret.
- Database URL có username/password.
- Cloud credential hoặc service account JSON.
- Request body chứa dữ liệu cá nhân/nhạy cảm.
- Session ID hoặc CSRF token nếu có thể dùng để chiếm phiên.
- Nội dung file upload.
- Header nội bộ có thông tin xác thực.

Tên field có thể khác nhau giữa framework và provider. Không chỉ dựa trên một danh sách tên cố định; cần xác định các vị trí mà secret có thể xuất hiện trong hệ thống thực tế.

## 12. Redaction trong log cấu trúc

Với JSON log, nên parse cấu trúc rồi xử lý theo path của field. Cách này chính xác hơn việc dùng một regex tổng quát trên toàn chuỗi.

Ví dụ policy:

~~~yaml
redaction:
  fields:
    - path: request.headers.authorization
      action: remove
    - path: request.headers.cookie
      action: remove
    - path: user.email
      action: pseudonymize
    - path: payment.card_number
      action: mask_last_four
    - path: request.body.password
      action: remove
  preserve:
    - request_id
    - trace_id
    - error_code
    - http_status
~~~

Đây là policy minh họa, không phải schema của một sản phẩm cụ thể. Cần xử lý cả nested object, array, field alias, casing khác nhau và dữ liệu được serialize bên trong string. Nếu log chỉ là free text, nên thay đổi cách tạo log để có structured field thay vì phụ thuộc hoàn toàn vào regex.

## 13. Masking định danh nhưng vẫn giữ khả năng nối log

Đôi khi cần biết nhiều event có liên quan đến cùng một user hoặc transaction nhưng không cần biết danh tính thật.

Có thể dùng alias ổn định trong phạm vi test:

- `customer@example.test` → `CUSTOMER_01`.
- `order-93821` → `ORDER_01`.
- `tenant-17` → `TENANT_TEST_A`.

Nếu cần tạo alias ổn định qua nhiều file, dùng mapping được bảo vệ hoặc keyed HMAC với key lưu trong secret manager. Không dùng hash thuần cho email, số điện thoại hoặc ID có không gian giá trị nhỏ vì người khác có thể thử đoán đầu vào và so khớp.

Alias có thể liên kết lại vẫn là dữ liệu pseudonymized. Hạn chế ai có quyền truy cập mapping và chỉ giữ mapping trong thời gian cần thiết. Nếu không cần liên kết giữa nhiều run, dùng alias riêng theo Run ID.

## 14. Bảo toàn timestamp, request ID và trace ID

Redaction không nên phá vỡ khả năng nối sự kiện.

Các trường thường hữu ích để giữ nếu policy cho phép:

- Request ID.
- Correlation ID/Trace ID.
- Span ID.
- Run ID và test case ID.
- Build/commit ID.
- Timestamp và timezone.
- HTTP method, route template và status.
- Error code.
- Attempt number và sequence number.

Nếu timestamp có thể nhận diện người dùng hoặc lịch hoạt động nhạy cảm, có thể dịch chuyển thời gian theo một offset nhất quán trong cùng evidence set. Phải ghi rõ việc dịch chuyển và giữ khoảng cách/thứ tự tương đối để điều tra. Không dịch từng timestamp độc lập vì có thể làm sai thứ tự event.

Không tự ý thay request ID hoặc trace ID ở mỗi file; nếu cần alias, dùng mapping nhất quán để giữ liên kết giữa client log, gateway log và server trace.

## 15. Redact URL, query string và request body

Dữ liệu nhạy cảm có thể nằm ở URL chứ không chỉ trong body:

- Query string chứa email, token, search term hoặc filter riêng tư.
- Path parameter chứa customer ID, order ID hoặc account number.
- URL fragment chứa state hoặc dữ liệu ứng dụng.
- Redirect URL chứa authorization code.
- Request body chứa password, address hoặc payment details.

Trong evidence chia sẻ, có thể thay URL thực bằng route template và giữ tên query parameter nhưng redaction giá trị:

~~~text
GET /api/customers/12345?email=linh@example.test&status=active

GET /api/customers/[CUSTOMER_ID]?email=[REDACTED]&status=active
~~~

Chỉ giữ giá trị query nếu nó cần thiết để tái hiện và được phép chia sẻ. Với body JSON, redact theo schema và field path. Với multipart/form-data, kiểm tra cả tên file, metadata và nội dung file upload.

## 16. Stack trace, SQL và command log

Exception và command output có thể chứa dữ liệu không dự kiến:

- SQL statement có literal chứa email hoặc token.
- JDBC/HTTP connection string.
- File path chứa username.
- Command line có secret argument.
- Exception message chứa request body.
- Debug dump của object chứa credential.
- Environment variable được in ra khi command fail.

Ưu tiên không đưa secret vào command-line argument nếu có thể dùng secret store hoặc secure environment injection. Không in toàn bộ environment khi debug. Cần có filter cho exception context và SQL parameter logging.

Khi cần evidence SQL, giữ statement template, tên bảng/cột và error code; thay literal nhạy cảm bằng placeholder. Không gửi raw bind values nếu không cần cho reproduction.

## 17. Redact HAR và browser network trace

HAR hoặc browser trace có thể chứa:

- Request/response headers.
- Cookies và authorization.
- URL, query parameters và redirect.
- POST body và response body.
- Timing và IP/host.
- Browser state, DOM snapshot, screenshot hoặc video.
- Local storage/session storage hoặc dữ liệu trang.

Trước khi chia sẻ, kiểm tra từng request và response. Giữ method, route template, status, timing và request ID khi an toàn; loại bỏ credentials, cookie và dữ liệu cá nhân. Nếu trace archive chứa nhiều file, phải giải nén vào vùng làm việc kiểm soát và rà từng thành phần trước khi đóng gói lại.

Không dựa vào việc tắt cột cookie trong DevTools để kết luận HAR đã sạch. File HAR xuất ra có thể vẫn chứa header và body đầy đủ. Dùng công cụ redaction có thể đọc/ghi HAR đúng schema, rồi kiểm tra lại file JSON cuối.

## 18. Redact PDF và tài liệu

PDF có thể lưu nội dung gốc bên dưới lớp che, trong text layer, annotation hoặc attachment.

Khi redaction PDF:

- Dùng chức năng redaction thực sự của công cụ, không chỉ vẽ hình chữ nhật.
- Apply/commit redaction để loại bỏ nội dung gốc.
- Flatten hoặc rasterize theo policy khi cần.
- Xóa annotation, form field, hidden layer và attachment không cần.
- Xem metadata document info và XMP.
- Kiểm tra text extraction, search và copy/paste.
- Mở lại file bằng viewer độc lập.
- Kiểm tra tất cả trang, thumbnail và embedded image.

Nếu rasterize toàn bộ PDF, có thể làm mất text search, accessibility hoặc độ phân giải. Chọn phương án phù hợp mục đích evidence và giữ bản gốc trong vùng hạn chế. Bản chia sẻ phải được kiểm tra để chắc chắn không còn text layer chứa dữ liệu đã che.

## 19. Redact archive và artifact lồng nhau

Một file ZIP/TAR có thể chứa nhiều file mà người tạo không nhớ hết:

- Screenshot và video.
- HAR và trace.
- JUnit XML hoặc test report.
- Application log và debug log.
- `.env`, config file hoặc credential file.
- Crash dump/core dump.
- Database dump.
- Source map hoặc build metadata.
- Browser profile.
- Temporary file và backup.
- File ẩn hoặc file có tên khác extension.

Không chỉ quét tên file ở cấp ngoài. Cần liệt kê nội dung archive, giải nén an toàn, kiểm tra nested archive và file có thể chứa secret. Sau redaction, tạo archive mới và quét lại toàn bộ nội dung.

Đặt giới hạn cho số lượng file, kích thước giải nén và độ sâu archive để tránh xử lý archive bất thường. Không chạy executable hoặc script từ artifact không tin cậy trong quá trình kiểm tra.

## 20. Database dump và test data artifact

Database dump có thể chứa dữ liệu cá nhân, credential, business record và trạng thái nội bộ. Trước khi chia sẻ:

- Ưu tiên synthetic dataset.
- Nếu cần dữ liệu thực, áp dụng masking theo schema và policy đã phê duyệt.
- Bảo toàn quan hệ khóa ngoại và invariant cần kiểm tra.
- Xóa user/account không thuộc test.
- Loại bỏ secret, token, session và credential.
- Kiểm tra sequence, audit table, comment và metadata.
- Ghi rõ sample hay full dataset.
- Xác minh dữ liệu sau masking vẫn đáp ứng mục tiêu test.

Masking cần nhất quán giữa các bảng. Nếu cùng một customer ID xuất hiện ở bảng order, payment và event, thay bằng alias nhất quán để giữ quan hệ. Tuy nhiên, không dùng một mapping có thể đảo ngược trong artifact chia sẻ nếu không cần.

## 21. Test report và JUnit XML cũng có thể chứa dữ liệu nhạy cảm

Report không tự động an toàn chỉ vì được sinh từ test framework.

JUnit XML hoặc report HTML có thể chứa:

- Test name gồm email, username hoặc customer ID.
- Assertion message in actual/expected value.
- Stack trace và exception message.
- Parameterized test input.
- Screenshot attachment.
- Environment property.
- URL hoặc API response trong failure detail.

Thiết kế assertion message để không in toàn bộ object nhạy cảm. Dùng test identifier thay vì dữ liệu thật trong test name. Kiểm tra report sau khi sinh và trước khi publish. Nếu report HTML tham chiếu file đính kèm, kiểm tra các file đó cùng report.

## 22. Crash dump, core dump và memory snapshot

Crash dump có thể chứa nội dung memory của process tại thời điểm lỗi. Dữ liệu có thể gồm:

- Token hoặc cookie đã giải mã.
- Request body và response.
- Password tạm trong memory.
- Private key hoặc secret đã load.
- Personal data trong object cache.
- Connection string.
- File path và environment value.

Không coi dump là log thông thường. Hạn chế quyền truy cập, mã hóa khi lưu, giới hạn retention và chỉ chia sẻ sau khi đã đánh giá rủi ro. Nếu mục tiêu không cần memory-level forensic evidence, không tạo hoặc upload dump đầy đủ; dùng stack trace, sanitized diagnostic hoặc dump đã xử lý theo quy trình được phê duyệt.

## 23. Giữ bản gốc và tạo sanitized derivative

Trong một số điều tra, bản gốc có thể cần thiết để xác minh tính toàn vẹn. Không nên ghi đè bản gốc bằng bản đã redact.

Mô hình lưu trữ:

~~~text
Restricted evidence store
  |
  +-- Original evidence (read-only, limited access)
  |      |
  |      +-- Original SHA-256
  |
  +-- Sanitization workspace
         |
         +-- Redaction rules/version
         |
         +-- Sanitized derivative
                |
                +-- Derivative SHA-256
                +-- Review result
                +-- Shareable evidence package
~~~

Bản gốc chỉ được truy cập bởi người có thẩm quyền và theo retention policy. Bản derivative dùng để chia sẻ rộng hơn. Manifest cần liên kết hai bản bằng Evidence ID và hash, nhưng không chứa giá trị nhạy cảm.

Nếu policy yêu cầu xóa bản gốc sau thời hạn, thực hiện theo quy trình retention đã phê duyệt và ghi nhận kết quả; không tự giữ vô thời hạn vì lý do tiện điều tra.

## 24. Chain of custody và manifest evidence

Để evidence có thể truy vết, ghi metadata không nhạy cảm:

~~~yaml
evidence:
  evidence_id: EV-2026-042-03
  run_id: RUN-2026-042
  test_case_id: CASE-API-017
  type: sanitized-har
  source_reference: restricted://evidence/original-03
  original_sha256: "example-original-hash"
  derivative_sha256: "example-derivative-hash"
  redaction_policy: evidence-redaction-v3
  tool_version: sanitizer-2.4
  created_at: "2026-12-11T04:20:00Z"
  reviewed_by: reviewer-reference
  review_status: APPROVED
~~~

Các giá trị hash và reference ở đây chỉ minh họa. Không đưa URL nội bộ hoặc access token vào manifest chia sẻ. `source_reference` chỉ nên xuất hiện trong hệ thống có kiểm soát truy cập; bản public có thể dùng Evidence ID thay thế.

Ghi lại ai tạo, ai review, công cụ/rule version và thời điểm. Nếu evidence được chuyển đổi nhiều lần, mỗi derivative cần có lineage rõ.

## 25. Tự động phát hiện secret và dữ liệu nhạy cảm

Có thể tích hợp các lớp kiểm tra:

- Secret scanner cho token, private key và credential pattern.
- DLP hoặc classifier cho PII theo policy.
- Structured field validation cho JSON log.
- Regex/pattern scan cho email, phone, account number và URL query.
- Metadata inspection cho ảnh, PDF và office document.
- Archive inspection đệ quy.
- OCR cho screenshot/PDF đã render.
- Review thủ công cho vùng khó tự động nhận diện.

Scanner chỉ hỗ trợ phát hiện; không chứng minh file sạch tuyệt đối. False negative có thể xảy ra khi secret được encode, split, nén, nhúng trong image hoặc đặt tên field lạ. False positive cũng có thể làm mất dữ liệu cần thiết. Kết quả cần review theo mức rủi ro.

## 26. Kiểm thử chính quy tắc redaction

Redaction pipeline cũng cần test. Tạo bộ dữ liệu thử nghiệm có canary value giả, ví dụ:

~~~text
CANARY_TOKEN_7F3A9C
qa.person@example.test
+84-900-000-123
test-secret-value-not-real
~~~

Chạy qua từng loại artifact và xác minh:

- Canary không còn trong file chia sẻ.
- Không còn trong nested archive.
- Không còn trong PDF text extraction.
- Không còn trong metadata hoặc thumbnail.
- OCR không nhận ra vùng đã che.
- HAR không còn header/cookie/body nhạy cảm.
- Alias nhất quán giữa các log liên quan.
- Request ID và trace ID cần giữ vẫn còn.
- File có thể mở được và evidence vẫn đủ ý nghĩa.
- Original hash không đổi nếu bản gốc cần được bảo toàn.

Không dùng secret thật để kiểm thử redaction. Canary phải là giá trị tổng hợp, không thể dùng để đăng nhập hoặc truy cập hệ thống.

## 27. Kiểm tra ảnh và PDF sau redaction

Đối với ảnh:

1. Mở file derivative trong viewer khác với editor đã tạo nó.
2. Phóng to vùng đã che và kiểm tra viền.
3. Kiểm tra thumbnail và metadata.
4. Chạy OCR trên derivative nếu có chữ.
5. Xác nhận file không còn layer chỉnh sửa hoặc dữ liệu gốc.

Đối với PDF:

1. Search chuỗi đã redacted.
2. Copy/paste vùng đã che vào text editor.
3. Extract text bằng công cụ độc lập.
4. Kiểm tra annotation, attachment và hidden layer.
5. Render mọi trang thành ảnh để rà soát.
6. Kiểm tra metadata và file derivative sau export.

Một bản PDF nhìn đen ở màn hình vẫn có thể giữ text gốc. Chỉ đánh dấu PASS sau khi kiểm tra cả nội dung hiển thị và cấu trúc file.

## 28. Kiểm soát access, encryption và retention

Evidence có thể nhạy cảm ngay cả sau khi redaction. Cần xác định:

- Ai được đọc bản gốc?
- Ai được tạo derivative?
- Ai được review và approve?
- Ai được upload/chia sẻ?
- Evidence được lưu ở đâu?
- Có mã hóa khi truyền và khi lưu không?
- Retention bao lâu?
- Khi nào cần purge?
- Audit log truy cập được lưu ở đâu?
- Có yêu cầu legal hold hoặc incident hold không?

Áp dụng least privilege. Không gửi evidence qua chat công cộng, email cá nhân hoặc file share không được phê duyệt. Không để artifact public chỉ vì pipeline mặc định tạo URL có thể truy cập.

## 29. Quy trình khi phát hiện evidence đã bị lộ

Nếu phát hiện secret hoặc dữ liệu cá nhân trong artifact đã upload:

1. Hạn chế hoặc thu hồi quyền truy cập artifact.
2. Xác định phạm vi file, run, audience và thời gian tồn tại.
3. Bảo toàn audit log cần cho điều tra theo policy.
4. Thông báo owner/security/privacy contact theo quy trình nội bộ.
5. Nếu credential có thể bị lộ, yêu cầu revoke/rotate qua owner có thẩm quyền.
6. Tạo bản sanitized thay thế.
7. Kiểm tra cache, mirror, notification và bản tải xuống nếu có.
8. Ghi incident reference và biện pháp khắc phục.
9. Sửa nguồn log/capture để ngăn tái diễn.
10. Kiểm thử lại redaction pipeline bằng canary.

Xóa file khỏi giao diện không bảo đảm mọi bản sao, cache hoặc download đã biến mất. Cần xử lý theo incident process và quyền kiểm soát của hệ thống lưu trữ.

## 30. Các lỗi redaction thường gặp

| Lỗi | Vì sao nguy hiểm | Cách khắc phục |
|---|---|---|
| Vẽ hình che nhưng không flatten | Có thể xóa layer để thấy nội dung | Apply redaction và export derivative |
| Blur/pixelate chữ ngắn | Có thể suy đoán lại | Dùng opaque redaction |
| Chỉ che screenshot | HAR/log/trace vẫn chứa secret | Kiểm tra toàn bộ evidence set |
| Chỉ lọc ở UI log viewer | File raw vẫn còn giá trị | Redact trước khi lưu hoặc tạo derivative |
| Regex trên free text | Bỏ sót nested/encoded field | Structured logging và schema-aware redaction |
| Hash email bằng SHA thuần | Có thể brute-force dictionary | HMAC hoặc alias mapping được bảo vệ |
| Xóa toàn bộ request ID | Mất khả năng nối log | Giữ ID an toàn hoặc pseudonymize nhất quán |
| Không kiểm tra archive lồng nhau | Secret còn trong file bên trong | Giải nén/scan đệ quy |
| Dùng dữ liệu production trực tiếp | Lộ dữ liệu và khó kiểm soát | Synthetic/masked dataset |
| Upload trước, redact sau | Artifact đã có thể được tải | Gate trước publish |
| Không ghi rule version | Khó tái lập quy trình xử lý | Manifest và audit trail |

## 31. Tích hợp redaction vào CI/CD

Pipeline nên đặt redaction và kiểm tra dữ liệu trước bước publish artifact:

~~~text
Execute test
    |
    v
Collect raw evidence in restricted workspace
    |
    v
Apply source-level filters / redaction rules
    |
    v
Create sanitized derivatives
    |
    v
Scan secrets, PII, metadata and nested files
    |
    v
Review / policy gate
    |
    +---- FAIL ----> Block publish, retain restricted evidence
    |
    v
Publish sanitized artifacts
    |
    v
Record manifest, hashes and retention
~~~

Các nguyên tắc vận hành:

- Không upload raw evidence vào artifact store dùng chung trước khi sanitize.
- Tách raw evidence và sanitized artifact bằng quyền truy cập.
- Dùng redaction rule được version hóa.
- Chạy scanner trên file cuối cùng, không chỉ trên input.
- Chặn publish nếu phát hiện secret chưa được xử lý.
- Cho phép reviewer phê duyệt ngoại lệ có lý do và audit trail.
- Giữ report, trace và screenshot liên kết với Run ID.
- Quản lý retention riêng cho raw và sanitized evidence.
- Theo dõi tỷ lệ artifact bị chặn và nguyên nhân.

Nếu pipeline không thể redaction an toàn một định dạng, giữ file trong vùng hạn chế và yêu cầu xử lý thủ công; không tự publish bản chưa kiểm tra.

## 32. Checklist trước khi chia sẻ evidence

~~~markdown
# Sensitive data redaction checklist

## Scope and classification
- [ ] Mục đích và người nhận evidence đã xác định
- [ ] Đã phân loại secret, PII, business data và infrastructure metadata
- [ ] Đã xác định field cần giữ để điều tra
- [ ] Đã dùng synthetic data khi phù hợp

## Images and recordings
- [ ] Screenshot không chứa tab/notification/clipboard ngoài scope
- [ ] Vùng che là opaque và đã flatten/render
- [ ] Blur/pixelation không được dùng thay redaction cần thiết
- [ ] Metadata, thumbnail, layer và OCR đã được kiểm tra
- [ ] Video được rà toàn timeline và audio

## Logs and network evidence
- [ ] Authorization, cookie, token, key và password đã bị loại bỏ
- [ ] Request/response body và query string đã được review
- [ ] PII được mask hoặc pseudonymize nhất quán
- [ ] Request ID/trace ID cần thiết vẫn truy vết được
- [ ] HAR/trace archive đã được kiểm tra toàn bộ file bên trong

## Documents and artifacts
- [ ] PDF redaction đã được apply, không chỉ phủ hình
- [ ] Text extraction/search/copy-paste không lộ nội dung cũ
- [ ] Archive lồng nhau và file ẩn đã được scan
- [ ] JUnit report, dump, config và attachment đã được review
- [ ] Secret scanner/DLP/OCR đã chạy trên derivative cuối

## Integrity and release
- [ ] Original được giữ trong vùng hạn chế nếu cần
- [ ] Derivative có hash và manifest
- [ ] Redaction rule/tool version được ghi
- [ ] Reviewer đã xác nhận
- [ ] Access, encryption và retention đã xác định
- [ ] Chỉ sanitized artifact được publish
~~~

Checklist cần điều chỉnh theo loại evidence, phân loại dữ liệu và policy của tổ chức. Các trường không áp dụng nên được ghi rõ lý do.

## 33. Nguyên tắc kết luận

Che dữ liệu nhạy cảm là một phần của quy trình quản lý evidence, không phải thao tác trang trí trước khi gửi file. Screenshot cần được flatten và kiểm tra metadata; video cần rà toàn timeline; log cần structured allowlist và loại bỏ secret từ nguồn; HAR/trace cần kiểm tra header, body và file lồng; PDF cần apply redaction thật và xác minh text layer; archive cần scan đệ quy.

Evidence đã làm sạch vẫn phải giữ được những thông tin cần để điều tra như Run ID, test case, build, timestamp, request/trace ID, route, status và error code khi policy cho phép. Nếu cần nối định danh giữa nhiều file, dùng alias nhất quán hoặc pseudonymization có kiểm soát. Không dùng hash thuần cho định danh có thể đoán.

Giữ bản gốc trong vùng hạn chế khi cần tính toàn vẹn hoặc điều tra; tạo derivative riêng để chia sẻ, ghi hash, rule version, reviewer và lineage. Pipeline chỉ publish sau khi scanner và review đạt. Chuỗi truy vết nên duy trì từ **raw evidence → data classification → redaction policy → sanitized derivative → independent verification → approval → controlled publication → retention**. Cách làm này vừa bảo vệ dữ liệu vừa giữ bằng chứng đủ tin cậy cho hoạt động kiểm thử và phân tích defect.

