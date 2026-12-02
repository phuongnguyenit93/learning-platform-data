# Che dữ liệu cá nhân, thông tin xác thực và nội dung nhạy cảm

Trong một sự cố production, nhóm ứng phó cần chia sẻ log, distributed trace, dashboard, ảnh chụp màn hình, thông tin triển khai và trạng thái giao dịch để nhanh chóng xác định ảnh hưởng. Những dữ kiện này có thể chứa **dữ liệu cá nhân**, **thông tin xác thực** và **thông tin nội bộ nhạy cảm**: token trong HTTP header, cookie phiên đăng nhập, email, số điện thoại, ID giao dịch, URL chứa chuỗi ký, request body, địa chỉ IP, lỗi SQL kèm nội dung tham số, hostname nội bộ hoặc cả thông tin khách hàng trong bản ghi âm cuộc gọi.

Một kỹ sư sao chép nguyên dòng log vào kênh incident có thể vô tình làm lộ bí mật cho hàng chục người; một ảnh chụp dashboard đưa lên báo cáo bên ngoài có thể tiết lộ danh sách khách hàng; một đoạn trace được gắn vào postmortem có thể vẫn chứa authorization header dù phần hiển thị chính đã được che. Ngược lại, xóa mọi định danh không có chiến lược sẽ khiến nhóm **không thể liên kết request – trace – hành động – kết quả**, làm giảm khả năng khôi phục dịch vụ và phân tích sự cố.

Bài học thuộc chương **Thông tin và bằng chứng** của mô-đun **DEVOPS_INCIDENT_MANAGEMENT**. Mô-đun phát triển năng lực phát hiện, phân cấp mức độ ảnh hưởng, tổ chức Incident Command, điều tra, giảm thiểu và xác nhận khôi phục; đồng thời huấn luyện truyền thông trong tình huống khẩn cấp, postmortem không đổ lỗi, cải tiến runbook và diễn tập ứng phó. Trọng tâm bài này là **chia sẻ đủ bằng chứng để hành động nhưng chỉ tiết lộ thông tin tối thiểu cho đúng người**, giữ nguồn gốc và tính kiểm chứng trong phạm vi được phép.

> **Nguyên tắc:** Không phát tán dữ liệu nhạy cảm trước rồi mới che. Hãy **phân loại → xác định mục đích/người nhận → tối thiểu hóa → che hoặc thay thế phù hợp → kiểm tra lại → chia sẻ qua kênh đúng quyền → quản lý thời hạn lưu và thu hồi**. Đối với secret đã lộ, chỉ che bản sao là chưa đủ; cần đánh giá thu hồi/rotation và điều tra phạm vi tiếp xúc.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Nhận biết dữ liệu cá nhân, credentials/secrets và thông tin nội bộ nhạy cảm trong log, trace, dashboard, screenshot, incident document và các bản export.
2. Phân biệt **redaction**, masking, pseudonymization, tokenization, hashing/HMAC, aggregation và encryption; hiểu giới hạn của từng biện pháp.
3. Xác định mức chia sẻ theo đối tượng: nhóm kỹ thuật được phân quyền, war room, lãnh đạo, khách hàng và báo cáo hậu kiểm.
4. Tạo bản bằng chứng đã làm sạch vẫn giữ timestamp, event type, request/trace correlation, scope, metric và giá trị chẩn đoán cần thiết.
5. Thiết kế cách xử lý an toàn cho Authorization headers, cookies, API keys, signed URLs, request payloads, SQL/exception logs và distributed traces.
6. Thực hiện quy trình kiểm tra trước khi gửi tệp, liên kết hoặc ảnh chụp; nhận biết các đường rò rỉ phụ như metadata và phiên bản cũ.
7. Xử lý một trường hợp **đã lỡ chia sẻ credential hoặc dữ liệu cá nhân** theo cơ chế ứng phó và escalation của tổ chức.
8. Bàn giao nguồn bằng chứng có kiểm soát phục vụ Incident Command, xác nhận khôi phục, truyền thông và postmortem không đổ lỗi.

## 2. Phân loại đúng dữ liệu trước khi chia sẻ

Điều cần bảo vệ không chỉ là những trường ghi rõ `password`. Nhiều thuộc tính mang vẻ kỹ thuật bình thường có thể giúp nhận diện con người, tái tạo phiên đăng nhập hoặc suy ra cấu trúc hệ thống.

| Nhóm | Ví dụ có thể xuất hiện trong sự cố | Rủi ro điển hình |
| --- | --- | --- |
| **Dữ liệu cá nhân trực tiếp** | Họ tên, email, số điện thoại, địa chỉ, mã định danh do hệ thống gắn cho cá nhân | Lộ danh tính, liên hệ trái phép, mất quyền riêng tư |
| **Dữ liệu có thể liên kết đến cá nhân** | User/account ID, IP, device ID, session ID, location, lịch sử truy cập, trace gắn user | Tái nhận diện qua hệ thống khác hoặc tập dữ liệu kết hợp |
| **Dữ liệu cá nhân nhạy cảm theo ngữ cảnh** | Hồ sơ y tế, thông tin tài chính, dữ liệu trẻ em, vị trí chính xác, nội dung giao tiếp | Hậu quả đặc biệt nghiêm trọng nếu phát tán |
| **Thông tin xác thực** | Mật khẩu, API key, access/refresh token, session cookie, private key, signing secret, recovery code | Mạo danh, truy cập trái phép, dùng quyền của dịch vụ |
| **Thông tin xác thực nằm trong liên kết** | URL chứa token, chữ ký truy cập tạm thời, query parameter chứa credential | Ai nhận link có thể dùng quyền được gắn trong link |
| **Nội dung nghiệp vụ bí mật** | Payload thanh toán, đơn hàng, dữ liệu đối tác, hợp đồng, tỷ lệ chuyển đổi của khách hàng | Lộ dữ liệu kinh doanh, vi phạm nghĩa vụ bảo mật |
| **Thông tin vận hành nhạy cảm** | Topology, hostname, private endpoint, kiến trúc bảo vệ, cấu hình mạng, tên tài khoản đặc quyền | Tăng nguy cơ bị khai thác hoặc mở rộng phạm vi tấn công |
| **Thông tin bảo mật/điều tra** | IOC, lỗ hổng chưa công bố, log truy cập nhạy cảm, bằng chứng nghi xâm nhập | Cản trở điều tra hoặc giúp đối tượng xấu nếu công bố sớm |

Việc một trường được xem là “dữ liệu cá nhân” hoặc “dữ liệu nhạy cảm” cụ thể còn phụ thuộc **ngữ cảnh, khả năng liên kết, quy định pháp lý, hợp đồng và chính sách tổ chức**. Ví dụ, IP hoặc user ID có thể không chứa tên người dùng trong chính dòng log, nhưng vẫn có thể liên kết tới một cá nhân khi đối chiếu với dữ liệu tài khoản. Không tự coi một ID được mã hóa hoặc băm là đã hoàn toàn ẩn danh.

### 2.1. Khi nào một thông tin “không nhạy cảm” trở nên nhạy cảm?

Giả sử incident document chứa ba dữ kiện riêng:

- Một mã `customer_id` đã được pseudonymize.
- Một timestamp giao dịch chính xác đến mili giây.
- Một thị trường nhỏ chỉ có một khách hàng thực hiện giao dịch vào thời điểm đó.

Từng phần có thể trông vô hại, nhưng khi ghép lại, người có quyền xem nguồn khác có thể tìm đúng người dùng. Đây là **rủi ro tái nhận diện qua liên kết dữ liệu**. Vì vậy, cần xem toàn bộ gói bằng chứng, không chỉ quét từng dòng tìm email/điện thoại.

### 2.2. Secret có thể ẩn ở trường không mang tên “secret”

Các nguồn thường bị bỏ sót:

- `Authorization`, `Cookie`, `Set-Cookie`, `X-API-Key` và custom authentication headers.
- URL có `access_token`, `key`, `signature`, `code` hoặc credentials trong phần userinfo của URL.
- Connection string, environment variable, command-line arguments, config dump, CI/CD logs và Kubernetes Secret references.
- Exception message in nguyên request, SQL bind parameters, stacktrace có biến cục bộ.
- HTTP query string, request/response body, webhook payload, message queue body.
- Trace span attributes, baggage, custom labels, exemplars và log attachment.
- QR code, terminal scrollback, browser address bar hoặc màn hình quản lý credentials trong screenshot/video.
- File export chứa worksheet/column ẩn, metadata, comment hoặc bản snapshot cũ.

**Tên trường không phải cơ chế bảo vệ.** Một đối tượng JSON tên `debug_info` vẫn có thể chứa bearer token. Ngược lại, không phải mọi chuỗi trông giống token đều là credential thật; khi chưa rõ, tạm xử lý như nhạy cảm và nhờ owner xác minh.

## 3. Chọn “ai cần biết điều gì” thay vì chia sẻ một bản cho tất cả

Mục tiêu của redaction không phải làm dữ liệu vô dụng, mà là **giữ phần đủ để người nhận làm nhiệm vụ của họ**. Cùng một incident có thể cần nhiều phiên bản với mức chi tiết khác nhau.

| Đối tượng | Mục tiêu | Thông tin phù hợp | Không nên mặc định đưa |
| --- | --- | --- | --- |
| **Technical Lead / SME được phân quyền** | Điều tra request và dependency | Metric/query, trace IDs, mã lỗi, config revision, correlation IDs; raw evidence ở kho hạn chế khi thật sự cần | Credential dùng được, payload khách hàng không cần thiết |
| **Incident Commander và war room** | Quyết định ưu tiên, phân công, theo dõi khôi phục | Tác động, scope, trạng thái thao tác, evidence refs an toàn và owner | Dump đầy đủ dữ liệu cá nhân, private key, raw request |
| **Communications Lead** | Viết cập nhật nội bộ/khách hàng | Hành trình bị ảnh hưởng, vùng, trạng thái, mốc cập nhật và mức độ chắc chắn | Header, endpoint nội bộ, truy vấn có PII, giả thuyết bảo mật chưa duyệt |
| **Lãnh đạo/đơn vị nghiệp vụ** | Đánh giá tác động và quyết định hỗ trợ | Quy mô ảnh hưởng đã xác minh, rủi ro, tiến độ, owner | Danh sách khách hàng chi tiết khi có thể dùng số tổng hợp |
| **Khách hàng/công chúng** | Biết tính năng bị ảnh hưởng và tình trạng xử lý | Nội dung đã duyệt, ngôn ngữ rõ, không suy đoán root cause | Bí mật hệ thống, thông tin người dùng khác, dữ liệu đối tác |
| **Postmortem nội bộ** | Học hỏi và cải tiến hệ thống | Timeline, quyết định, dữ kiện đã giảm nhạy cảm, giả thuyết và hạn chế | Raw payload có PII hoặc tokens khi không cần để hiểu bài học |
| **Security/Privacy/Forensics theo thẩm quyền** | Đánh giá và xử lý rủi ro bảo mật, lưu chứng cứ | Bằng chứng gốc trong kho hạn chế, audit, metadata và quy trình riêng | Bản copy tự phát không bảo đảm quyền hoặc chain of custody |

**Không đánh đồng “kênh nội bộ” với “được phép chia sẻ mọi thứ”.** War room có thể gồm nhóm hỗ trợ, đối tác và người mới tham gia, mỗi người có nhu cầu và quyền khác nhau. Cần xác định ACL/nhóm người nhận trước khi dán ảnh hoặc đính tệp.

### 3.1. Mô hình ba mức tài liệu thực dụng

Một cách tổ chức cho incident:

1. **Nguồn bằng chứng hạn chế** (*restricted source evidence*): raw logs, traces, dumps, query payloads cần thiết; giữ ở hệ thống có phân quyền, retention và audit.
2. **Bản bằng chứng làm sạch** (*sanitized evidence*): trích đoạn đã che/loại trường, vẫn có timestamp, request correlation, version, error type, source ref; dùng trong tài liệu sự cố và trao đổi kỹ thuật.
3. **Bản tóm tắt chia sẻ rộng** (*stakeholder-safe summary*): phạm vi ảnh hưởng, hành động, mức độ chắc chắn và thời điểm cập nhật; không chứa chi tiết không cần.

Có thể thêm tầng riêng cho dữ liệu thuộc quy trình bảo mật/pháp lý. Các mức này chỉ là **mẫu tổ chức**, không thay thế phân loại dữ liệu và quyền truy cập chính thức của doanh nghiệp.

## 4. Phân biệt các kỹ thuật bảo vệ dữ liệu

Không phải kỹ thuật nào cũng mang lại mức bảo vệ hoặc khả năng truy vết như nhau.

| Kỹ thuật | Cách vận hành | Phù hợp khi | Rủi ro/giới hạn |
| --- | --- | --- | --- |
| **Redaction / loại bỏ** | Xóa toàn bộ nội dung nhạy cảm khỏi bản chia sẻ, thường thay bằng nhãn | Credential, PII không cần thiết, nội dung đặc biệt nhạy cảm | Có thể mất khả năng đối chiếu nếu che cả correlation ID |
| **Masking một phần** | Che một số ký tự, ví dụ chỉ giữ bốn ký tự cuối khi chính sách cho phép | Người vận hành cần nhận dạng đối tượng ở mức tối thiểu | Phần giữ lại vẫn có thể nhạy cảm hoặc dễ đoán; không áp dụng cho mọi secret |
| **Pseudonymization** | Thay định danh bằng mã đại diện có thể đối chiếu trong hệ được bảo vệ | Cần theo dõi cùng request/user giữa nhiều bước | Vẫn có thể tái nhận diện; bảng mapping/key phải được kiểm soát |
| **Tokenization** | Thay dữ liệu bằng token, mapping được giữ ở dịch vụ quản lý token | Cần nhất quán ID mà không lộ giá trị gốc | Bản đồ token hoặc quyền detokenize là điểm nhạy cảm |
| **Hashing thông thường** | Biến dữ liệu thành digest một chiều | Phục vụ so khớp trên giá trị có entropy cao và mô hình rủi ro phù hợp | Email/số điện thoại/ID nhỏ dễ bị dictionary attack; hash **không tự biến PII thành anonymous** |
| **HMAC/deterministic keyed transform** | Tính mã theo bí mật dùng để liên kết ổn định | Cần correlation nhất quán không lộ ID gốc | Bí mật/mapping cần quản lý; kết quả vẫn là pseudonymous trong nhiều ngữ cảnh |
| **Aggregation** | Thay bản ghi chi tiết bằng số lượng/tỷ lệ theo nhóm | Thông báo tác động, dashboard cho lãnh đạo | Nhóm quá nhỏ có thể tiết lộ cá nhân; mất chi tiết điều tra |
| **Generalization/bucketing** | Giảm độ chính xác thời gian, vùng địa lý, độ tuổi… | Không cần độ chi tiết từng người | Có thể mất tín hiệu nếu làm quá rộng; tổ hợp thuộc tính vẫn tái nhận diện |
| **Encryption** | Mã hóa dữ liệu khi lưu/truyền, giải mã theo quyền | Bảo vệ raw evidence cần lưu | Không che nội dung với người có quyền giải mã; không thay thế redaction khi chia sẻ |

### 4.1. Khi nào nên dùng nhãn thay cho giá trị?

Với credential, phương án thường an toàn nhất trong bản chia sẻ là **loại bỏ toàn bộ giá trị**:

~~~text
Authorization: <REDACTED:CREDENTIAL>
Cookie: <REDACTED:SESSION_COOKIE>
database_password: <REDACTED:SECRET>
signed_url: <REDACTED:SIGNED_URL>
~~~

Không nên giữ đầu/cuối token chỉ để cho dễ nhớ, vì ngay cả một phần token hoặc tên query parameter có thể góp phần tăng rủi ro, và loại credential nào có đặc tính khác nhau. Nếu nhóm cần phân biệt **hai token có cùng giá trị không**, hãy dùng mã đại diện do hệ thống an toàn tạo ra theo chính sách, không đưa giá trị thật cho mọi người.

### 4.2. Giữ tương quan mà không giữ định danh cá nhân

Giả sử cần biết ba lỗi checkout thuộc cùng một account. Có thể sử dụng một nhãn pseudonymous ổn định trong gói bằng chứng:

~~~text
account_ref: ACCOUNT-PSEUDO-017
trace_id: TRACE-SAFE-42
event: payment_authorization_timeout
service: checkout-api
region: sg
observed_at_utc: 2026-10-14T10:05:12Z
~~~

Mã `ACCOUNT-PSEUDO-017` chỉ là định danh giả trong ví dụ. Trong hệ thống thật, mapping phải được tạo/quản lý bởi cơ chế được phê duyệt, không sao chép bảng mapping vào war room. **Trace ID** và **request ID** cũng phải được xem xét: nếu ID có thể tra ra tài khoản qua công cụ dễ truy cập hoặc chính ID chứa dữ liệu khách hàng, nó không tự động an toàn để công khai.

Một lựa chọn thường hữu ích là giữ **mã sự kiện/tình huống do incident system cấp** và lưu raw trace ID ở evidence kho hạn chế, để người đọc được phép có thể truy vết khi cần.

### 4.3. Tại sao chỉ dùng regex hoặc hashing thường là chưa đủ?

Regex tìm email và chuỗi dạng thẻ có thể **bỏ sót** dữ liệu trong JSON lồng nhau, mã hóa URL, base64, trường không chuẩn, cấu trúc nested attributes, UTF-8 biến thể hoặc tệp nhị phân. Hash email bằng SHA-256 không có secret cũng dễ bị thử trên danh sách email phổ biến. Chỉ đổi tên trường từ `customer_email` thành `id` nhưng giữ giá trị nguyên vẹn **không phải redaction**.

Cách đáng tin hơn là cấu trúc **allowlist** những trường cần thiết cho nhiệm vụ, redaction ở nguồn hoặc trước khi telemetry rời hệ thống, kết hợp kiểm tra ngữ cảnh và thử nghiệm đầu ra. Nếu phải xử lý free-text, dùng cả detector, review và quy trình hạn chế quyền; không tin một filter duy nhất bảo đảm loại hết bí mật.

## 5. Dòng chảy dữ liệu trong một incident: nơi rò rỉ dễ xuất hiện

Một bí mật có thể được ghi vào một trace, rồi tự nhân bản qua nhiều công cụ mà người trực không nhận ra.

~~~mermaid
flowchart LR
    A["Ứng dụng / request / logs"] --> B["Telemetry collector"]
    B --> C["Log / trace / metric backend"]
    C --> D["Query/export/screenshot"]
    D --> E["Incident document"]
    E --> F["Chat / ticket / email"]
    E --> G["Postmortem"]
    G --> H["Báo cáo bên liên quan"]
    I["Secrets / personal data"] -. "có thể lọt vào" .-> A
    I -. "có thể lọt vào" .-> D
~~~

Điểm cần kiểm soát là **trước khi dữ liệu được sao chép hoặc mở rộng đối tượng đọc**. Ví dụ, dù đã sửa một đoạn trong incident document, bản preview của chat, lịch sử chỉnh sửa, tệp đính kèm hoặc bản export cũ có thể vẫn giữ nguyên secret. Việc xóa tin nhắn ở kênh gốc **không bảo đảm** dữ liệu đã biến mất khỏi backups, notifications, caches hoặc audit logs.

### 5.1. Ưu tiên loại dữ liệu nhạy cảm từ nguồn

Nếu ứng dụng đang log toàn bộ `Authorization`, cần cân nhắc cấu hình logging/instrumentation để **không thu thập giá trị header đó từ đầu**, thay vì chờ có incident mới che thủ công. Các nguồn thường cấu hình được:

- HTTP server/client logging: cho phép chỉ giữ method, route template, status code, duration; không lưu raw headers/body mặc định.
- OpenTelemetry/span attributes: tránh ghi thông tin nhận dạng người dùng và bearer tokens vào baggage/custom attributes.
- Reverse proxy/service mesh: cấu hình redaction trước export access logs, hạn chế query string.
- Exception/error reporting: không đính nguyên object chứa request body, credentials hoặc DB parameters.
- CI/CD and automation: secrets masking theo platform và hạn chế debug output; nhớ rằng masking có thể không che mọi biến thể/mã hóa.
- Application instrumentation: tách business-safe identifiers khỏi customer PII và credentials.

Khi sửa logging giữa sự cố, cần hiểu thay đổi đó có thể **giảm khả năng điều tra** hoặc thay đổi hiệu năng. IC/Technical Lead nên phê duyệt, ghi thời điểm và theo dõi tác động; lưu bằng chứng quan trọng được phép trước khi thay đổi nếu không cản trở phục hồi.

### 5.2. Khi bắt buộc cần raw evidence

Một kỹ sư điều tra gian lận hoặc sự cố thanh toán có thể cần raw request trong phạm vi rất hẹp. Việc phù hợp là dùng **kho được phân quyền, truy cập có lý do, nhật ký truy cập và retention thích hợp**, không gửi raw qua tin nhắn để “mọi người tiện xem”. Bản tóm tắt chung chỉ chứa mã tham chiếu và những dữ kiện đã che.

Dữ liệu liên quan security/forensics có thể có quy trình bảo toàn riêng; không tự xóa bản gốc để “làm sạch” nếu còn nghĩa vụ bảo quản. Redaction dành cho **bản chia sẻ**, không mặc nhiên hủy nguồn chứng cứ đã được bảo vệ.

## 6. Log: tránh lộ qua request, exception và câu truy vấn

Log là nguồn rất dễ có dữ liệu nhạy cảm vì nhiều hệ thống in nguyên đối tượng request hoặc exception.

### 6.1. Một ví dụ log nguy cơ cao

Các giá trị dưới đây **chỉ là chuỗi giả, không dùng được để xác thực**:

~~~text
2026-10-14T10:05:12Z WARN checkout-api
route=POST /checkout
customer_email=example-user@example.invalid
account_id=ACCOUNT-EXAMPLE-17
Authorization="Bearer TEST_ONLY_NOT_A_VALID_TOKEN"
Cookie="session=TEST_SESSION_PLACEHOLDER"
payment_reference=TEST_ORDER_REFERENCE
exception="timeout while authorizing payment"
trace_id=TRACE-EXAMPLE-42
~~~

Nếu gửi nguyên văn vào war room, dù token chỉ là demo trong bài tập, quy trình thực tế đang bắt chước một hành vi rủi ro. Trong một hệ thống thật, các trường auth và cookie có thể là credential dùng được; email và account ID có thể liên kết danh tính.

**Bản rút gọn an toàn hơn cho mục tiêu chẩn đoán timeout:**

~~~text
2026-10-14T10:05:12Z WARN checkout-api
route=POST /checkout
subject_ref=SUBJECT-PSEUDO-017
auth_present=true
authorization=<REDACTED:CREDENTIAL>
cookie=<REDACTED:SESSION_COOKIE>
payment_reference=<REDACTED:BUSINESS_IDENTIFIER>
error_type=payment_dependency_timeout
trace_ref=EVIDENCE-TRACE-42
region=sg
source_ref=E12 (restricted log query with absolute UTC range)
~~~

Giữ `auth_present=true` chỉ khi thông tin “có header hay không” thật sự có ích và không trở thành tín hiệu nhạy cảm trong ngữ cảnh cụ thể. `trace_ref` là mã dùng trong incident document, không phải mặc định trace ID gốc có thể chia sẻ rộng.

### 6.2. Không loại bỏ giá trị chẩn đoán cần thiết

Một bản ghi đủ dùng cho Incident Command nên giữ các trường **không nhạy cảm và có liên quan**:

| Giữ lại khi cần | Lý do |
| --- | --- |
| Event time UTC, service, route template, region | Phân biệt nơi và lúc lỗi |
| HTTP status/error type, exception class đã rà soát | Nhóm cơ chế lỗi |
| Version/build digest hoặc mã thay đổi | Liên kết rollout và cấu hình |
| Duration/latency, retry count | Đánh giá timeout/retry storm |
| Correlation surrogate/ref an toàn | Nối log–trace–decision trong phạm vi được phép |
| Sample size, query, time range và source | Xác nhận phạm vi quan sát |
| Redaction status và owner | Biết bản này đã được xem xét ở mức nào |

Không cần giữ full URL nếu một **route template** như `POST /checkout/{id}` đã đủ. Full URL có thể chứa account ID hoặc query credential. Đừng dán raw SQL bind parameters; chỉ ghi query fingerprint hoặc loại lỗi, trừ khi có yêu cầu và quyền truy cập cụ thể.

### 6.3. Những điểm log che nhầm hoặc bỏ sót

- Che email nhưng còn `user_id` và timestamp có thể truy ra cùng người.
- Che `Authorization` nhưng copy nguyên `X-Custom-Auth` hoặc cookie.
- Che request body trong error log nhưng trace span attribute vẫn chứa body.
- Che một dòng nhưng exception stack có multiline payload ở các dòng sau.
- Biến password thành `********` nhưng để nguyên connection string trong cùng log.
- Lưu log trước khi redact vào tệp đính kèm hoặc kênh khác; sau đó chỉ sửa màn hình hiển thị.
- Dùng regex cắt token ở dấu chấm nhưng JWT vẫn còn phần header/payload có thể tiết lộ thông tin.
- Chụp bản ghi có PII trong screenshot dashboard trước khi áp dụng bộ lọc.

Khi cần mở raw log để xác minh, nên làm trong **trình xem có phân quyền** và không truyền giá trị raw sang công cụ/đích không được tổ chức cho phép.

## 7. Distributed trace, metric và dashboard: dữ liệu nhạy cảm không chỉ nằm trong log

### 7.1. Trace và baggage

Trace có thể mang:

- HTTP URL nguyên vẹn, query string, method, status.
- Custom attributes: `user.email`, `account.id`, `request.payload`, `authorization`.
- Baggage/context truyền giữa các dịch vụ, có thể nhân bản thuộc tính nhạy cảm.
- DB statement, bind variables, message body và tên tài nguyên.
- Trace ID liên kết tới hệ thống truy vấn có quyền rộng hơn tài liệu.

Cần thiết lập nguyên tắc **allowlist** thuộc tính để export hoặc chia sẻ, không mặc định “trace là dữ liệu kỹ thuật nên an toàn”. Một trace dùng trong postmortem có thể chỉ cần: operation, service, duration, status, dependency name đã được phép công bố, error type, timestamp và mã correlation đã giảm nhạy cảm.

### 7.2. Metric label và cardinality

Một số tổ chức vô tình gắn `email`, `phone`, `customer_id`, full URL hoặc token vào metric labels. Điều này vừa làm **tăng cardinality/chi phí quan trắc**, vừa tăng rủi ro lộ PII khi dashboard được chia sẻ. Nên:

- Dùng route template thay vì full path chứa ID.
- Dùng vùng, service, version, error class và cohort đã được phê duyệt.
- Không dùng token, user ID, session ID làm label trực tiếp nếu không có thiết kế và phê duyệt phù hợp.
- Với phân tích theo khách hàng, dùng nguồn nghiệp vụ có phân quyền hoặc mã được pseudonymize đúng cơ chế.

### 7.3. Dashboard có thể tiết lộ dữ liệu qua tooltip và biến panel

Biểu đồ tổng hợp không hiện email trên đường line nhưng tooltip, legend, drill-down hoặc dropdown có thể chứa customer names/IDs. Khi xuất screenshot:

1. Chọn time range, metric, bộ lọc và level aggregation đủ cho mục tiêu.
2. Kiểm tra legend, table rows, hover tooltip, dashboard variables và browser address bar.
3. Nếu cần redaction, tạo bản đã loại dữ liệu ở **tầng tạo bản xuất**; không đặt một hình chữ nhật chỉ để che trực quan khi tệp có layer/text ẩn.
4. Kiểm tra bản cuối có còn metadata/đường dẫn gốc chứa secret không.
5. Giữ link gốc ở kho phân quyền; bản chia sẻ rộng chỉ chứa link an toàn hoặc Evidence ID.

Không làm mất trục, timezone, đơn vị hoặc sample count khi che. Nếu vùng che khiến biểu đồ không thể diễn giải, thay bằng **bảng số liệu tổng hợp đã rà soát** hoặc chia sẻ riêng cho nhóm được quyền.

## 8. Screenshot, export, tệp đính kèm và đường dẫn

### 8.1. Bẫy của “đã vẽ ô đen lên ảnh”

Một ô màu đen **được đặt như lớp phủ** trong tài liệu hoặc slide chưa chắc xóa được chữ ở lớp dưới. Người nhận có thể chọn/copy văn bản hoặc tắt lớp phủ. Ảnh raster đã xuất phẳng đúng cách có thể giảm nguy cơ này, nhưng vẫn cần kiểm tra **thumbnail, EXIF/metadata, vùng crop, bản gốc trong attachment, OCR/text layer và version history**.

Với PDF, trình chỉnh sửa có thể hỗ trợ **redaction thực sự** để loại dữ liệu khỏi nội dung cơ bản; đặt hình đè lên PDF thường **không đủ**. Phải sử dụng công cụ được tổ chức phê duyệt và kiểm tra file đầu ra, không suy an toàn từ việc “trên màn hình trông đã bị che”.

### 8.2. Chuỗi kiểm tra cho từng loại hiện vật

| Hiện vật | Điểm dễ rò rỉ | Kiểm tra trước chia sẻ |
| --- | --- | --- |
| Screenshot | Browser URL, tab title, tooltip, thông báo, sidebar, PII trong bảng | Xem toàn ảnh phóng to, chỉ giữ vùng cần, xuất phẳng và kiểm tra file |
| PDF/report | Text layer, hidden objects, comments, annotations, revision history | Redaction thực sự bằng công cụ phù hợp, thử copy/search trên bản cuối |
| CSV/JSON | Cột ẩn, trường nested, free-text, identifiers | Allowlist field, loại payload, scan nội dung và schema |
| Spreadsheet | Hidden sheets, cells, comments, connections, external links | Export bản tổng hợp tối thiểu và kiểm tra file thực tế |
| Video/screen recording | Popup token thoáng qua, clipboard, âm thanh đọc secret, người tham gia | Xem toàn bộ clip và metadata; ưu tiên clip đã được rà soát hoặc bản mô tả |
| Log file/trace export | Header, body, attributes, multiline exception | Review/redact toàn file; kiểm tra nested, encoded và sample |
| Dashboard permalink | Token/query params, quyền “anyone with link”, time window động | Kiểm tra URL, ACL, thời hạn link và absolute time range |
| Chat/ticket attachment | Preview, bản cũ, notification, quoted reply | Chỉ gửi bản sau rà soát, kiểm tra đối tượng nhận và bản sao tồn tại |

Đường dẫn tới log có thể **không chứa credential** nhưng vẫn cho người có quyền xem raw PII. Vì vậy, cần phân quyền theo người nhận, không chỉ chỉnh URL cho đẹp. Ngược lại, một signed URL tự cấp quyền nên được xử lý như credential; không đưa vào bài postmortem chia sẻ rộng.

### 8.3. “Che xong rồi gửi” là trạng thái của **bản cụ thể**

Khi tạo bản sanitized, ghi:

- Mã bản: `E14-SANITIZED-v2`.
- Được tạo từ evidence gốc nào, tại thời điểm nào.
- Ai thực hiện và ai rà soát theo quy trình.
- Các nhóm trường đã loại/biến đổi.
- Nơi lưu bản được phép chia sẻ và người nhận mục tiêu.
- Những hạn chế về khả năng điều tra do redaction.

Đừng sửa trực tiếp bản gốc đã bị “đóng băng” cho điều tra nếu chưa có chính sách. Nếu cần đính chính, tạo phiên bản mới và loại bỏ/sửa liên kết tới bản chia sẻ cũ theo quy trình; vẫn giữ audit trail cần thiết.


## 9. Redaction trong war room, decision log và truyền thông

Trong sự cố nghiêm trọng, nhiều nhóm phải trao đổi nhanh. Chính áp lực thời gian làm tăng nguy cơ dán một chuỗi nhạy cảm vào channel chung để “nhờ mọi người xem ngay”. **Trung tâm thông tin sự cố** cần có quy ước từ đầu: nội dung đủ để phối hợp ở kênh điều phối; dữ liệu gốc nhạy cảm chỉ được lưu và truy cập trong công cụ chuyên trách.

### 9.1. Ghi quyết định mà không tiết lộ payload

Một decision log không cần lưu nguyên token hoặc tài khoản đang bị lỗi. Ví dụ:

| Trường | Giá trị phù hợp |
| --- | --- |
| **Decision ID** | `D04` |
| **Thời điểm** | `2026-10-14T10:18:00Z` |
| **Vấn đề** | Checkout 5xx tăng ở vùng sg; cần tạm ngắt nhánh gọi provider P? |
| **Bằng chứng** | E04 tỷ lệ lỗi; E07 timeout trace (bản đã làm sạch); E09 kiểm tra tính nhất quán |
| **Căn cứ** | Hành trình thanh toán bị suy giảm; chưa xác nhận nguyên nhân gốc |
| **Người chốt** | Incident Commander trong quyền đã được giao |
| **Người thực hiện** | Payments Lead; action A05 |
| **Giới hạn** | Chỉ vùng sg và cohort được phê duyệt; không thao tác dữ liệu người dùng ngoài phạm vi |
| **Rủi ro** | Retry/trùng giao dịch, năng lực tuyến dự phòng, hành vi idempotency |
| **Kiểm chứng** | Tỷ lệ thành công, latency, synthetic checkout, đối soát giao dịch, backlog |
| **Dữ liệu nhạy cảm** | Chỉ có tham chiếu tới E07 raw ở kho hạn chế; không copy request body |

Mẫu này phục vụ điều phối mà vẫn bảo toàn nguồn gốc: kỹ sư có quyền có thể mở E07, người chỉ cần biết tiến độ chỉ đọc bản sanitized.

### 9.2. Truyền thông khẩn cấp: giảm chi tiết, không giảm độ trung thực

| Cách diễn đạt rủi ro | Cách diễn đạt phù hợp |
| --- | --- |
| “Khách hàng [tên] với email [địa chỉ] thanh toán thất bại 12 lần” | “Một nhóm giao dịch checkout đang thất bại; phạm vi người dùng đang được xác minh” |
| “Token API [giá trị] của dịch vụ thanh toán đã gặp lỗi” | “Đội phát hiện bất thường trong luồng xác thực với hệ phụ thuộc; đã chuyển thông tin nhạy cảm sang kênh hạn chế” |
| “Request body của khách hàng đây, mọi người vào xem” | “Trace E07 cho thấy timeout ở bước authorize; bản raw nằm trong kho được phân quyền” |
| “Chắc lỗi do người đã thay secret lúc 09:50” | “Audit ghi nhận thao tác rotation lúc 09:50; quan hệ với triệu chứng đang được kiểm tra” |
| “Đã che hết dữ liệu, có thể gửi ai cũng được” | “Bản E07-S2 đã được rà soát cho nhóm người nhận X; không tự mở rộng phạm vi chia sẻ” |

**Giảm nhạy cảm không có nghĩa che giấu mức độ ảnh hưởng.** Thông báo cần rõ hành trình bị ảnh hưởng, tiến độ, giới hạn đã xác nhận và lịch cập nhật; không cần đưa dữ liệu nhận dạng của từng khách hàng hoặc thông tin xác thực vào công bố.

### 9.3. Những kênh cần quy định rõ

- **Incident document:** có ACL, chủ sở hữu, version history và link bằng chứng hạn chế. Bản tóm tắt chỉ giữ mã E/D/A và số liệu an toàn.
- **War room/chat:** không dán tokens, passwords, raw customer payload; dùng đường dẫn kho hạn chế hoặc mô tả đã che.
- **Ticket/issue tracker:** xem ai có thể truy cập, liệu ticket có được đồng bộ ra bên ngoài hay không và retention.
- **Email/calendar/recording:** đối tượng nhận có thể rộng, auto-forward hoặc lưu lịch sử dài; không đính raw dumps vì tiện.
- **Status page/khách hàng:** nội dung được Communications Lead/IC hoặc người có thẩm quyền duyệt; tránh endpoint nội bộ và thông tin người dùng khác.
- **Công cụ phân tích bên thứ ba/AI:** chỉ đưa dữ liệu theo chính sách sử dụng, hợp đồng, phân quyền và cấu hình bảo vệ của tổ chức; không paste bí mật hoặc PII vào dịch vụ không được phép.

Nếu một công cụ tự động gửi bản preview, bot trích log hoặc hệ thống liên kết nhiều workspace, cần xem **phạm vi nhân bản dữ liệu** trước khi đưa thông tin nhạy cảm vào kênh gốc.

## 10. Quy trình xử lý bằng chứng trước khi chia sẻ

Quy trình này áp dụng cho các hiện vật lấy từ monitoring, log store, tracing backend, screenshot, CSV/JSON và ticket. Thứ tự có thể được tối ưu hóa trong war room nhưng các **bước kiểm soát quyền và dữ liệu** không nên bị bỏ qua.

~~~mermaid
flowchart TD
    A["Có nhu cầu chia sẻ bằng chứng cho incident"] --> B["Xác định người nhận và câu hỏi cần trả lời"]
    B --> C["Chọn dữ liệu tối thiểu, kiểm tra phân loại"]
    C --> D{"Có credentials, PII, dữ liệu nhạy cảm?"}
    D -- "Không xác định được" --> E["Hạn chế truy cập, nhờ owner/Privacy/Security rà soát"]
    D -- "Có" --> F["Loại/che/tokenize/aggregate phù hợp"]
    D -- "Không" --> G["Kiểm tra ngữ cảnh, nguồn, metadata và ACL"]
    E --> F
    F --> G
    G --> H{"Bản cuối an toàn cho đúng nhóm nhận?"}
    H -- "Chưa" --> F
    H -- "Có" --> I["Lưu sanitized version và provenance"]
    I --> J["Chia sẻ đường dẫn có quyền + Evidence ID"]
    J --> K["Theo dõi retention, quyền và phản hồi"]
~~~

### Bước 1 — Nêu mục đích và người nhận

Viết một câu: “Technical Lead cần xác định timeout xảy ra ở provider P hay gateway, trong cửa sổ 10:04–10:10 UTC.” Từ câu này có thể thấy nhóm cần **error type, trace spans, duration và version**, chứ chưa cần email, cardholder data hoặc access token.

Nếu người nhận là khách hàng, câu hỏi có thể là “Dịch vụ nào đang bị ảnh hưởng và khi nào có thông tin tiếp?” — không cần trace raw.

### Bước 2 — Lấy nguồn có phạm vi nhỏ

Ưu tiên truy vấn bằng **service/route/time window/region/trace ID an toàn** trong hệ thống có quyền. Không export cả tháng log khi chỉ cần 50 request trong 5 phút. Sử dụng structured field selection hoặc allowlist trước, nhất là với JSON lồng nhau và trace attributes.

**Giữ dữ liệu gốc** ở hệ thống được phê duyệt với quy định bảo quản phù hợp; tạo bản **sanitized riêng** để gửi. Đừng copy raw vào một file tạm ở thư mục chia sẻ rộng rồi mới tìm cách che.

### Bước 3 — Chọn kỹ thuật theo rủi ro

| Câu hỏi cần giải quyết | Dữ liệu cần thiết | Cách xử lý gợi ý |
| --- | --- | --- |
| Mức độ lỗi checkout | Status, route, region, số request và tỷ lệ | Aggregate theo nhóm đủ lớn, không cần từng khách hàng |
| Một request timeout ở span nào | Span/operation, duration, error code, source ref | Loại headers/body, giữ trace ref an toàn |
| Nhiều retry có thuộc cùng giao dịch không | Liên kết ổn định giữa các event | Pseudonymous transaction ref với mapping hạn chế |
| Đã deploy bản nào | Version, digest, config revision, deployment ID | Lưu định danh thay đổi; bỏ credentials trong pipeline log |
| Có cookie/session bị lộ không | Sự tồn tại/loại secret, đường đi dữ liệu | Chỉ ghi `SESSION_COOKIE_PRESENT`, điều tra raw ở khu vực hạn chế |
| Cần thông báo số khách hàng bị ảnh hưởng | Số tổng hợp có phương pháp đo rõ | Aggregate, đánh giá nhóm nhỏ và độ bất định |
| Điều tra nghi lộ dữ liệu | Raw evidence có giá trị chuyên trách | Quy trình Security/Privacy/Forensics, ACL đặc biệt; không tự công bố |

Nếu kỹ thuật yêu cầu correlation bền vững, hãy xác định **mức liên kết đủ dùng**. Ví dụ, dùng mã giao dịch giả ổn định trong phạm vi một incident, không dùng một pseudonym áp dụng vô hạn trên nhiều hệ thống nếu không có nhu cầu và phê duyệt.

### Bước 4 — Che trường có cấu trúc và free-text

Một cách tổ chức cho JSON an toàn là **tạo đối tượng đầu ra mới** gồm những trường đã duyệt, thay vì đưa toàn bộ bản raw qua một regex:

~~~json
{
  "incident_id": "INC-20261014-061",
  "evidence_id": "E07-S1",
  "event_time_utc": "2026-10-14T10:05:12Z",
  "service": "checkout-api",
  "route_template": "POST /checkout",
  "region": "sg",
  "http_status": 503,
  "error_type": "payment_dependency_timeout",
  "duration_ms": 920,
  "auth_header": "<REDACTED:CREDENTIAL>",
  "subject_ref": "SUBJECT-PSEUDO-017",
  "trace_ref": "TRACE-EVIDENCE-42",
  "source_ref": "RESTRICTED-E07",
  "sanitization": "allowlisted-fields-and-reviewed"
}
~~~

Đây là **kết quả minh họa đã làm sạch**, không chứa dữ liệu thật. Trong thực tế, nếu không cần biết auth header có mặt, có thể **bỏ luôn trường `auth_header`**, an toàn hơn một placeholder.

Với stacktrace/free-text, nên kiểm tra các chuỗi lồng, multi-line log, encoded fields và dữ liệu từ exception chain. Trong trường hợp không thể tin tưởng kết quả lọc, **không gửi đoạn raw**; thay bằng tóm tắt mô tả lỗi và dẫn nguồn có ACL cho người thật sự cần.

### Bước 5 — Kiểm tra ở bản cuối

Kiểm tra **chính tệp hoặc bản tin người nhận sẽ xem**, không chỉ vùng đã được sửa trong công cụ biên tập:

- Có literal token, JWT, cookie, connection string, password hay signed link nào còn sót?
- Có email, số điện thoại, account/transaction ID, địa chỉ IP hoặc dữ liệu nhạy cảm không cần?
- Có nested attribute, text layer, comment, hidden sheet, thumbnail, metadata, filename hoặc URL truy cập chứa giá trị gốc?
- Các placeholder có bị sai lệch khiến cùng request được coi là nhiều người hoặc ngược lại?
- Số liệu, trục, timezone, scope và warning về sampling còn đủ để không diễn giải sai?
- Tệp còn có đường dẫn tới raw evidence với quyền rộng hoặc token nhúng?
- Người nhận thực tế có quyền đúng, không thừa quyền? Có thể share lại ra bên ngoài không?

Trước khi chia sẻ rộng hoặc xử lý dữ liệu nhạy cảm cao, có thể cần **người rà soát thứ hai** theo chính sách. Với sự cố đang ảnh hưởng người dùng, IC nên tổ chức review ngắn/đúng vai trò để không trở thành nút thắt kéo dài phục hồi.

### Bước 6 — Lưu provenance và phát hành đúng phạm vi

Một bản sanitized cần ghi mã, nguồn gốc, người tạo, người duyệt (nếu cần), thời gian, mục tiêu và danh sách loại thông tin đã che. Bản raw được phân quyền ở chỗ khác.

Ví dụ:

~~~text
E07-S2:
  derived_from: E07-RAW (restricted)
  created_at_utc: 2026-10-14T10:20:00Z
  owner_role: On-call SRE
  reviewed_for: Incident war room
  changes: removed auth/cookie/body; replaced customer ID with incident-scoped ref
  access: Incident responders only
  quality: trace timing/service/error remain verifiable
~~~

Không tự tuyên bố “đã bảo đảm ẩn danh” chỉ vì có nhãn `sanitized`. Chất lượng redaction gắn với **người nhận và khả năng kết hợp dữ liệu của họ**.

## 11. Cách kiểm chứng bản đã che có còn rủi ro

Redaction phải được kiểm chứng cả về **rò rỉ thông tin** và **độ chính xác vận hành**. Chỉ tối ưu một phía có thể tạo ra hậu quả khác.

### 11.1. Hai chiều đánh giá

| Chiều | Câu hỏi kiểm tra |
| --- | --- |
| **Bảo mật/quyền riêng tư** | Có credential hay PII trực tiếp còn lại? Có thể tái nhận diện từ tổ hợp trường? Có metadata hoặc bản gốc ẩn? |
| **Tính hữu ích để điều tra** | Có còn timestamp, event type, error class, region/route/version, link nguồn và correlation đủ cần không? |
| **Tính trung thực** | Các giá trị/đơn vị/sample count vẫn đúng sau aggregate, có nêu vùng mất thông tin không? |
| **Tính truy xuất** | Người được phép có thể tìm bản raw qua Evidence ID mà không mở rộng quyền cho người khác không? |
| **Kiểm soát bản sao** | Có preview/attachment/v2 cũ chưa rà soát vẫn được chia sẻ không? |
| **Vòng đời** | Ai sở hữu, cần giữ bao lâu, quyền sẽ được thu hồi khi nào? |

### 11.2. Kiểm thử bằng dữ liệu giả

Khi xây bộ lọc, dùng **fixtures nhân tạo không phải credential hoạt động** để kiểm tra:

- Header authorization, cookie và query credential có bị loại?
- JSON lồng ba tầng, mảng đối tượng và multiline exceptions có được xử lý?
- URL-encoded và các biểu diễn khác của chuỗi thử nghiệm có bị phát hiện hoặc bị loại tại nguồn?
- Free-text có ví dụ email/phone giả theo nhiều định dạng không?
- Attachment có metadata, filename, text layer và hidden content có được phát hiện?
- Output có giữ correlation surrogate **nhất quán trong phạm vi cần** nhưng không lộ mapping?

Không đưa secret thật vào unit test, issue công khai hoặc code repository để thử tính năng masking. Kết quả test tốt **không đảm bảo tuyệt đối** cho mọi định dạng chưa biết; kết hợp schema allowlist, hạn chế quyền và rà soát rủi ro khi nguồn thay đổi.

### 11.3. Ví dụ một bài kiểm tra về nested field

Một nguồn giả định:

~~~json
{
  "service": "checkout-api",
  "status": 503,
  "request": {
    "route": "/checkout",
    "headers": {
      "Authorization": "TEST_ONLY_NOT_A_VALID_TOKEN",
      "X-Extra-Auth": "FAKE_SECRET_VALUE"
    },
    "body": {
      "contact": "example-user@example.invalid",
      "note": "customer requested callback"
    }
  },
  "error": {
    "type": "timeout",
    "message": "payment dependency did not respond"
  }
}
~~~

Một bộ lọc chỉ xóa trường `request.headers.Authorization` **không đủ**: còn `X-Extra-Auth`, contact và free-text note. Đối với mục đích phân tích tỷ lệ timeout, kết quả hợp lý có thể chỉ là:

~~~json
{
  "service": "checkout-api",
  "route_template": "/checkout",
  "status": 503,
  "error_type": "timeout",
  "source_ref": "E07-RAW-RESTRICTED"
}
~~~

Nếu cần biết có nhiều request cùng khách hàng, thêm một **incident-scoped pseudonymous ref** từ hệ thống được phê duyệt, không thêm email gốc.

## 12. Nếu đã lỡ làm lộ secret hoặc dữ liệu cá nhân

Sự cố thứ cấp có thể xảy ra giữa quá trình xử lý availability: ai đó vô tình dán API key vào war room, upload raw log chứa PII vào ticket có quyền quá rộng, hoặc gửi PDF với lớp văn bản không được redact. Trong tình huống đó, **không thể xem “xóa tin nhắn” là đã xử lý xong**.

### 12.1. Quy trình ưu tiên phản ứng

1. **Dừng việc phát tán thêm.** Không copy lại secret vào tin nhắn “đính chính” hoặc ảnh chụp để giải thích. Hạn chế chia sẻ/tắt link public nếu có quyền và theo quy trình.
2. **Thông báo đúng đội phụ trách.** Escalate tới Security/Privacy/Incident Commander và chủ sở hữu credential/dữ liệu theo chính sách. Nêu loại rủi ro, kênh, thời điểm, phạm vi người nhận — **không gửi lại giá trị raw** trong báo cáo rộng.
3. **Đánh giá secret có còn hiệu lực không.** Nếu credential có thể được sử dụng, chủ sở hữu và Security xác định revoke/rotate/invalidate session, thay key, giảm quyền hoặc cách ly tùy loại secret và tác động vận hành.
4. **Kiểm tra hệ quả của rotation.** Việc thu hồi một secret đang dùng trên production có thể làm ngắt dịch vụ; cần phối hợp kế hoạch chuyển đổi, owner, blast radius và kiểm chứng theo quy trình khẩn cấp.
5. **Xác định phạm vi tiếp xúc.** Ai có thể xem/được gửi, bot nào trích xuất, có bản preview/cache/notification/export/backup hay không? Dùng audit logs và quyền truy cập có sẵn; không suy “chỉ người gửi thấy”.
6. **Bảo quản bằng chứng phù hợp.** Giữ metadata sự kiện và nguồn điều tra theo yêu cầu Security/Privacy/forensics, không tự phá hủy evidence gốc khi có nghĩa vụ lưu giữ.
7. **Gỡ hoặc thay bản đã lộ trong phạm vi có thể.** Thu hồi quyền, thay link/tệp, dùng cơ chế xóa/redaction được hỗ trợ; ghi rõ giới hạn rằng bản sao có thể vẫn tồn tại.
8. **Theo dõi và truyền thông đúng thẩm quyền.** Xác định có cần thông báo nội bộ, khách hàng hoặc cơ quan liên quan theo quy định áp dụng; không tự hứa “đã xóa sạch mọi bản sao”.
9. **Cải tiến nguyên nhân hệ thống.** Thêm nguồn lọc telemetry, guardrail cho bot, training, review policy và diễn tập xử lý rò rỉ trong incident.

Nếu lộ **dữ liệu cá nhân nhưng không có credential**, vẫn cần phân loại độ nhạy cảm, xác minh phạm vi, hạn chế tiếp xúc, liên hệ Privacy/Security, bảo toàn audit và đánh giá thông báo theo chính sách/pháp lý. Không tự dùng một quy trình rotation token để thay thế đánh giá quyền riêng tư.

### 12.2. Phân biệt hai loại sự cố liên quan nhưng không giống nhau

| Tình huống | Mục tiêu tức thời | Việc không được bỏ qua |
| --- | --- | --- |
| **API key hoạt động bị gửi ra kênh rộng** | Ngăn sử dụng trái phép, thu hồi/rotation và giảm quyền nếu cần | Kiểm tra log sử dụng key, hệ thống phụ thuộc và quy trình thay thế an toàn |
| **Log chứa tên/email khách hàng bị xuất ra nơi sai quyền** | Ngừng chia sẻ, đánh giá dữ liệu/đối tượng tiếp xúc và quyền truy cập | Privacy assessment, bản sao và nghĩa vụ thông báo nếu áp dụng |
| **PDF nhìn có ô che nhưng underlying text vẫn còn** | Thu hồi bản phân phối, tạo bản redact thực sự, rà soát kênh nhận | Kiểm tra bản cuối bằng search/copy và lịch sử phát hành |
| **Raw trace nằm trong kho nội bộ có quyền đúng** | Bảo đảm access/retention phù hợp mục đích | Không tự công khai link hoặc dán raw vào postmortem rộng |
| **Đội phát hiện token có thể đã bị ghi vào log nhiều ngày** | Xác định phạm vi telemetry chứa secret và thời gian tồn tại | Rotation/revoke nếu cần; điều chỉnh instrumentation nguồn và retention hợp lệ |

### 12.3. Cách ghi sự kiện rò rỉ mà không lặp lại bí mật

Một entry có thể là:

> “SEC-E01 — 10:27 UTC, một bản ghi chứa **loại dữ liệu credential truy cập service** bị dán vào kênh incident có phạm vi rộng hơn dự kiến. Giá trị raw không được tái sử dụng trong tài liệu này. Security đã được thông báo qua kênh hạn chế; đang đánh giá hiệu lực credential, phạm vi người xem và phương án thu hồi theo quyền. Link audit/nguồn được lưu trong hồ sơ hạn chế.”

Không ghi “đã thu hồi” trước khi owner thực hiện và xác nhận. Phân biệt timestamp phát hiện, timestamp lộ ban đầu, timestamp dừng chia sẻ, timestamp revoke/rotate và thời gian đánh giá tác động.

## 13. Tình huống xuyên suốt: checkout lỗi, trace có PII và token

Đây là **tình huống giả định phục vụ học tập**; toàn bộ ID và dữ liệu mẫu đều không thuộc hệ thống thật. Checkout API tại vùng Singapore xuất hiện HTTP 503 tăng sau một đợt triển khai gateway. Team mở `INC-20261014-061`, xác định phạm vi ban đầu, rồi cần gửi trace lỗi cho Payments SME để phân biệt lỗi timeout và lỗi xác thực.

### 13.1. Quan sát và những gì cần chia sẻ

| Thời điểm UTC | Sự kiện | Dữ kiện phù hợp |
| --- | --- | --- |
| 10:02 | CD job phát hành gateway v2.7.1 hoàn tất | Deployment ID và artifact digest, chưa kết luận nguyên nhân |
| 10:05–10:10 | 5xx checkout vùng sg tăng trong metric window | E01: PromQL/query, tỷ lệ, mẫu số, version và region |
| 10:08 | Alert triggered | E02: alert rule và thời điểm phát hiện |
| 10:11 | IC phân công Technical Lead và Payments SME | D01: owner, mục tiêu điều tra |
| 10:13 | SME xác định trace lỗi có `Authorization` và contact trong span attributes | E03-RAW: raw trace ở kho hạn chế |
| 10:15 | SRE tạo E03-S1 cho war room | Đã loại headers/payload, giữ span/duration/status |
| 10:18 | IC xem E01 và E03-S1, phê duyệt đánh giá phương án giảm thiểu | D02: chưa kết luận root cause |
| 10:22 | SRE phát hiện một link export cũ có quyền quá rộng | SEC-E01: hạn chế link và escalation theo quy trình |

Ở 10:13, **không nên gửi bản raw trace qua chat** chỉ vì SME yêu cầu gấp. Nếu SME được phép xem nguồn, cung cấp link tới kho hạn chế với quyền đúng; nếu không, tạo bản E03-S1 đủ trả lời “span nào timeout, latency bao nhiêu, status gì”.

### 13.2. Cấu trúc một trace trước và sau làm sạch

**Nguồn giả định E03-RAW (chỉ dùng chuỗi thử nghiệm không hoạt động):**

~~~text
trace_id = TRACE-TEST-42
span = checkout.payments.authorize
start = 2026-10-14T10:09:14.000Z
duration = 920ms
status = ERROR timeout
http.route = POST /checkout
http.request.header.authorization = TEST_ONLY_NOT_A_VALID_TOKEN
http.request.header.cookie = TEST_SESSION_PLACEHOLDER
user.email = example-user@example.invalid
customer.account_id = ACCOUNT-EXAMPLE-17
payment.amount_minor = 145000
payment.currency = VND
~~~

Với mục tiêu điều tra timeout, có thể **làm sạch**:

~~~text
evidence_id = E03-S1
source_ref = E03-RAW (restricted)
trace_ref = TRACE-EVIDENCE-42
span = checkout.payments.authorize
start = 2026-10-14T10:09:14.000Z
duration = 920ms
status = ERROR timeout
http.route = POST /checkout
region = sg
authorization = <REDACTED>
cookie = <REDACTED>
user_contact = <REMOVED>
customer_account_id = <PSEUDONYMIZED_IF_NEEDED>
payment_amount = <REMOVED_NOT_RELEVANT>
sanitized_at_utc = 2026-10-14T10:15:00Z
~~~

Nếu **giá trị tiền** cần phục vụ điều tra lỗi chỉ xảy ra trên giao dịch lớn, có thể xem xét một bucket phù hợp (ví dụ “nhóm giá trị cao”) theo chính sách và kiểm tra nguy cơ nhận diện; không mặc định công bố giá trị giao dịch chính xác.

### 13.3. Khi nhóm vẫn cần nối log và trace

Technical Lead nói: “Chúng tôi cần biết ba trace có cùng account không; nếu xóa account ID thì không tìm được.” Scribe có thể phối hợp owner tạo **incident-scoped account reference**:

| Raw identity | Bản chia sẻ |
| --- | --- |
| Chỉ hiện trong hệ thống hạn chế | `SUBJECT-PSEUDO-017` |
| Mapping được giữ tại service/kho được phê duyệt | Không chép mapping vào war room |
| Mỗi sự kiện liên quan tài khoản đó | Cùng `SUBJECT-PSEUDO-017` trong phạm vi đã xác định |
| Postmortem công bố rộng hơn | Có thể chỉ còn số lượng nhóm giao dịch, không cần pseudonym |

Đây là **pseudonymization**, không phải ẩn danh hoàn toàn. Người có quyền vào mapping hoặc dữ liệu gốc vẫn có thể nhận diện; chính sách kiểm soát mapping và retention là một phần của giải pháp.

### 13.4. Một bản ghi sai và cách đính chính

Giả sử 10:22 phát hiện ai đó đã chia sẻ bản `E03-export-before-redaction.csv` vào ticket có quyền xem rộng. Đội không được giả định tệp an toàn chỉ vì E03-S1 trên incident document đã được sửa.

Cách xử lý:

1. Scribe đánh dấu **bản CSV cũ không được tiếp tục sử dụng**, không tạo link lặp lại trong thông báo rộng.
2. Incident Commander và Security/Privacy Owner được thông báo qua kênh hạn chế.
3. Owner kiểm tra tệp chứa những nhóm trường nào và ai có thể truy cập; đánh giá credential trong đó có hiệu lực không.
4. Theo quy trình, thu hồi quyền hoặc thay tệp ở nơi có thể, đồng thời giữ evidence/audit cần bảo quản.
5. Nếu credential hoạt động bị lộ, chủ sở hữu đánh giá thu hồi/rotation và kiểm chứng các hệ thống phụ thuộc.
6. Tạo E03-S2 an toàn, ghi derived-from, thời điểm và audience; kiểm tra nội dung trước khi gửi lại.
7. Ghi một action item bổ sung guardrail: export trace theo allowlist, cảnh báo khi header/payload lẫn vào công cụ chia sẻ.

**Không tuyên bố “không còn rò rỉ” chỉ vì đã thu hồi một liên kết**. Cần đánh giá cả các bản sao, notification, download và quyền đã tồn tại.

### 13.5. Tiếp tục xử lý sự cố chính

Dù có nhánh xử lý rò rỉ thông tin, mục tiêu availability vẫn phải được theo dõi. IC phân công người rõ ràng cho hai hướng, không để xử lý data leak khiến việc giảm 5xx bị bỏ quên. Decision/action log giữ:

- D02: phương án giảm lỗi checkout, owner và phép kiểm chứng.
- SEC-E01: rủi ro lộ dữ liệu/credential, đội và kênh hạn chế.
- E01/E03-S1: dữ kiện dùng để ra quyết định kỹ thuật, không chứa raw secret.
- E04: metric và synthetic checkout sau thao tác, đủ ngưỡng runbook mới xác nhận khôi phục.

Bản cập nhật khách hàng về availability có thể không cần tiết lộ chi tiết kỹ thuật nội bộ; nếu sự kiện rò rỉ phát sinh nghĩa vụ thông báo, nội dung và thời điểm phải do các vai trò có thẩm quyền đánh giá riêng theo quy định áp dụng.

## 14. Chính sách truy cập, retention và khả năng kiểm toán

### 14.1. Phân quyền theo vòng đời

| Giai đoạn | Cần kiểm soát |
| --- | --- |
| **Thu thập** | Ai có quyền chạy query raw; chỉ lấy phạm vi cần, logs/traces có PII nào |
| **Lưu** | Kho được phê duyệt, encryption/access logging khi chính sách yêu cầu |
| **Làm sạch** | Bản raw và bản sanitized được đánh dấu riêng; ai biến đổi, phương pháp, thời gian |
| **Chia sẻ** | Kênh/recipient/ACL, cấm link có quyền rộng hơn audience được duyệt |
| **Bàn giao** | Owner mới còn quyền tương ứng; link nguồn còn tồn tại, hạn dùng biết rõ |
| **Hậu kiểm** | Postmortem chỉ chứa dữ kiện tối thiểu, source references đúng quyền |
| **Hết hạn** | Retention/deletion theo chính sách, có ngoại lệ lưu giữ chứng cứ khi được phê duyệt |

Không đặt một “thời gian lưu chuẩn” cho mọi dữ liệu trong bài học này. Log, trace, hồ sơ khách hàng, chứng cứ bảo mật và postmortem có thể chịu **chính sách, hợp đồng và yêu cầu pháp lý khác nhau**. Không tự kéo dài lưu PII chỉ vì muốn đảm bảo hậu kiểm thuận tiện, cũng không tự hủy bằng chứng khi Security/Legal đã yêu cầu giữ.

### 14.2. Các giới hạn kỹ thuật của việc xóa

Một tài liệu đã được redacted có thể vẫn tồn tại trong:

- History/version cũ của tài liệu.
- Bản export/attachment trong chat hoặc ticket.
- Email forward, notifications, preview cache.
- Backup hoặc đối tượng đã được tải về.
- Index tìm kiếm, logging/monitoring của chính hệ thống chia sẻ.

Bởi vậy, đối với dữ liệu **đã bị chia sẻ sai**, cần phối hợp người quản trị hệ thống và Security/Privacy để xác định biện pháp kiểm soát thực tế; không hứa xóa tuyệt đối khỏi mọi bản sao khi không có khả năng chứng minh.

### 14.3. Lưu audit mà không tiếp tục phát tán

Một audit entry có thể chứa:

- Incident ID, Evidence ID, bản sanitized version.
- Loại dữ liệu đã được loại, không chứa raw value.
- Người có vai trò tạo/duyệt, mốc UTC, kênh nhận, ACL.
- Mã sự kiện thu hồi quyền, rotation hoặc correction.
- Nơi lưu source evidence có hạn chế truy cập.
- Các hạn chế: “Không thể xác nhận một số bản sao đã tải xuống” nếu đúng.

Đây là thông tin giúp điều tra và postmortem, không phải một danh sách bí mật khác được dán ở kênh rộng.

## 15. Các lỗi thường gặp và cách khắc phục

| Dấu hiệu | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| “Nội bộ thì gửi raw log cũng được” | Nhiều người không có nhu cầu vẫn tiếp cận PII/token | Need-to-know, nguồn hạn chế và sanitized summary |
| Chỉ xóa trường tên `password` | Bỏ sót token/cookie/secret trong URL, header, body | Schema allowlist và rà soát cả nested/free-text |
| Che một phần access token để “dễ nhận diện” | Một phần credential vẫn có thể gây rủi ro | Loại toàn bộ giá trị, dùng secret ref nếu cần |
| Hash email không có key rồi coi anonymous | Dictionary attack/re-identification | Đánh giá threat model, dùng pseudonymization phù hợp và hạn chế quyền |
| Xóa mọi ID, kể cả request/trace | Không thể nối dữ kiện | Dùng incident-scoped safe refs và mapping bảo vệ |
| Dán PII rồi sửa hoặc xóa tin nhắn | Preview, history và bản sao có thể còn | Làm sạch **trước khi gửi**, đánh giá lộ nếu đã phát |
| Đặt ô đen trên PDF | Text layer vẫn có thể copy/search | Redaction thực sự và kiểm tra bản cuối |
| Crop ảnh nhưng URL trên tab còn token | Lộ signed URL hoặc session query | Kiểm tra toàn ảnh, browser chrome và metadata |
| Chỉ nhìn biểu đồ chính, quên tooltip/legend | Lộ customer ID qua panel | Review các biến, bảng, label và export |
| Redact tên nhưng giữ time/location cực chi tiết cho nhóm nhỏ | Tái nhận diện qua tổ hợp thuộc tính | Aggregate/bucket phù hợp và kiểm tra small cohorts |
| Chia sẻ link raw trace cho mọi người | Mở rộng quyền tới payload | Link hạn chế, bản sanitized cho kênh chung |
| Token bị lộ nhưng chỉ xóa bản copy | Secret vẫn có thể dùng để truy cập | Escalation, đánh giá revoke/rotate và kiểm chứng |
| Rotation ồ ạt không kiểm tra dependency | Phát sinh outage thứ cấp | Owner và Security phối hợp phương án thay key an toàn |
| Báo “đã xóa hết” khi chỉ gỡ một tệp | Đánh giá sai phạm vi lộ | Ghi giới hạn về download, backup, cache và audit |
| Postmortem sao chép raw ticket có email | Lộ PII lâu dài cho nhóm rộng | Tóm tắt có mã tham chiếu, bản raw ở kho hạn chế |
| Bản sanitized không giữ số liệu/time range | Không kiểm chứng được nguyên nhân/kết quả | Giữ phương pháp đo, scope, source ref và giới hạn |
| Dùng dữ liệu thật để test redaction | Tạo đường rò rỉ mới | Dùng fixture giả, review outputs và quyền |

## 16. Bài tập thực hành: xử lý dữ liệu nhạy cảm trong war room

### 16.1. Tình huống giả định

Đội vận hành đang điều tra lỗi `POST /checkout`. Một kỹ sư chuẩn bị dán payload mô phỏng sau vào kênh có mặt SRE, Support, Payments SME và đại diện đối tác. **Tất cả giá trị đều là dữ liệu giả không sử dụng được để xác thực.**

~~~json
{
  "ts": "2026-10-14T14:11:09Z",
  "service": "checkout-api",
  "route": "POST /checkout",
  "region": "sg",
  "http_status": 503,
  "duration_ms": 1150,
  "headers": {
    "Authorization": "Bearer TEST_ONLY_NOT_A_VALID_TOKEN",
    "Cookie": "session=TEST_SESSION_PLACEHOLDER",
    "X-Client-Auth": "FAKE_AUTH_VALUE"
  },
  "customer": {
    "email": "test-person@example.invalid",
    "phone": "TEST_PHONE_NUMBER",
    "account_id": "ACCOUNT_TEST_0007"
  },
  "payment": {
    "order_id": "ORDER_TEST_0091",
    "amount_minor": 145000,
    "currency": "VND"
  },
  "error": {
    "type": "dependency_timeout",
    "target": "payments-provider-connector"
  },
  "trace_id": "TRACE_TEST_34"
}
~~~

### 16.2. Nhiệm vụ

1. Phân loại ít nhất **tám trường** thành credential, dữ liệu cá nhân/có thể liên kết, dữ liệu nghiệp vụ nhạy cảm hoặc dữ liệu kỹ thuật có thể giữ.
2. Tạo một **bản sanitized cho war room** vẫn giúp Technical Lead biết timeout ở đâu, route nào, lúc nào và độ trễ bao nhiêu. Nếu cần correlation, dùng mã an toàn.
3. Tạo **bản tóm tắt cho lãnh đạo** không chứa một khách hàng hoặc giao dịch cụ thể.
4. Giải thích vì sao chỉ che `Authorization` là chưa đủ và vì sao SHA-256(email) không tự giải quyết rủi ro tái nhận diện.
5. Giả sử một tệp CSV chứa raw payload đã được upload vào ticket quyền quá rộng. Hãy nêu chuỗi hành động khẩn cấp mà **không lặp lại giá trị credential**.
6. Thiết kế cách kiểm tra sau khi làm sạch: content, metadata, ACL, bản sao và độ đầy đủ để điều tra.

### 16.3. Đáp án gợi ý: phân loại

| Trường | Xử lý phù hợp với audience war room |
| --- | --- |
| `headers.Authorization` | Secret/credential; loại toàn bộ giá trị |
| `headers.Cookie` | Session credential; loại toàn bộ giá trị |
| `headers.X-Client-Auth` | Custom auth credential; loại toàn bộ giá trị |
| `customer.email` | Dữ liệu cá nhân; loại |
| `customer.phone` | Dữ liệu cá nhân; loại |
| `customer.account_id` | Dữ liệu có thể liên kết; thay bằng incident-scoped safe ref nếu thật sự cần |
| `payment.order_id` | Dữ liệu nghiệp vụ có khả năng liên kết; thay mã hoặc loại |
| `payment.amount_minor` | Dữ liệu tài chính/nghiệp vụ; loại nếu không cần để điều tra timeout |
| `payment.currency` | Có thể giữ nếu có ý nghĩa phân đoạn; cân nhắc ngữ cảnh nhóm nhỏ |
| `trace_id` | Có thể liên kết trực tiếp nguồn chứa PII; giữ `trace_ref` an toàn nếu cần |
| `ts`, `service`, `route`, `region` | Thường cần để điều tra; giữ khi audience được phép |
| `http_status`, `duration_ms`, `error.type` | Dữ kiện kỹ thuật quan trọng; thường có thể giữ |
| `error.target` | Tên thành phần nội bộ; giữ cho nhóm kỹ thuật nếu được phép, có thể ẩn với đối tượng khác |

Không áp dụng một danh sách phân loại cứng cho mọi doanh nghiệp. Ví dụ, tên dependency có thể là bí mật hợp đồng và `region=sg` kết hợp nhóm người dùng rất nhỏ có thể tăng nguy cơ nhận diện.

### 16.4. Đáp án gợi ý: bản war room đã làm sạch

~~~json
{
  "incident_id": "INC-EXERCISE-CHECKOUT",
  "evidence_id": "E09-SANITIZED-01",
  "event_time_utc": "2026-10-14T14:11:09Z",
  "service": "checkout-api",
  "route_template": "POST /checkout",
  "region": "sg",
  "http_status": 503,
  "duration_ms": 1150,
  "error_type": "dependency_timeout",
  "dependency_ref": "PAYMENT-CONNECTOR",
  "trace_ref": "TRACE-EVIDENCE-34",
  "raw_source_ref": "RESTRICTED-E09",
  "limitations": [
    "Headers, customer fields and payment details removed",
    "Single request example, not an incident-wide rate"
  ]
}
~~~

Bản này giữ sự thật rằng **một request** timeout nhưng không tự suy “toàn bộ khách hàng bị ảnh hưởng”. `TRACE-EVIDENCE-34` là mã giả trong tài liệu; truy vết raw chỉ dành cho người có quyền.

**Bản cập nhật lãnh đạo tham khảo:**

> “Checkout tại vùng Singapore đang ghi nhận lỗi HTTP 503 tăng. Nhóm đã xác nhận một số request bị timeout ở bước tích hợp thanh toán và đang kiểm tra phạm vi người dùng, đồng thời triển khai biện pháp giảm tác động theo Incident Command. Chưa có đủ bằng chứng kết luận nguyên nhân gốc; cập nhật tiếp theo theo lịch IC.”

Không cần thông tin khách hàng cụ thể để nêu trạng thái và hướng xử lý. Nếu cần số lượng ảnh hưởng, lấy từ phép đo tổng hợp có phương pháp và giới hạn rõ, không suy từ một log mẫu.

### 16.5. Đáp án gợi ý: xử lý tệp raw gửi nhầm

- Dừng việc phát link/tệp thêm; hạn chế quyền theo công cụ và chính sách.
- Thông báo Security/Privacy và IC bằng **mô tả loại dữ liệu**, không dán lại secrets.
- Đánh giá có credential hoạt động nào không, cần revoke/rotate gì và rủi ro downtime khi thay.
- Xác minh ai có quyền xem hoặc đã tải, bot/index/notification nào có thể giữ bản sao.
- Bảo toàn audit/evidence đúng quy trình; không tự xóa nguồn gốc khi có yêu cầu điều tra.
- Gỡ/thay tệp đã gửi trong phạm vi có thể, tạo bản sanitized đã được rà soát.
- Xác nhận với đội phụ trách liệu có nghĩa vụ thông báo nào theo chính sách/quy định.
- Đề xuất sửa nguồn log/export để ngăn auth/PII xuất hiện trong artifact tương tự.

**Không được chấm đạt** cho câu “xóa tin nhắn xong là an toàn” hoặc “chỉ cần thay chữ token bằng dấu sao”. Cần có kiểm tra trạng thái credential, phạm vi tiếp xúc và các bản sao.

### 16.6. Tiêu chí tự đánh giá

Bài làm đủ tốt khi người nhận phù hợp:

1. Hiểu được 503/timeout ở thành phần nào và khoảng thời gian nào.
2. Tìm được nguồn raw **chỉ nếu có quyền** mà không cần nhận secret qua chat.
3. Không nhìn thấy credential, email, phone, transaction ID raw không cần thiết.
4. Hiểu rằng pseudonymous code vẫn có thể liên kết và phải kiểm soát mapping.
5. Nhìn thấy giới hạn về mẫu/quan hệ nhân quả, không suy incident-wide impact từ một event.
6. Biết quy trình phản ứng nếu bản raw đã bị chia sẻ nhầm và trách nhiệm của các bên.
7. Có bản ghi source, created_at, owner, audience, sanitized version và retention.

## 17. Runbook mẫu: xử lý an toàn bằng chứng trước khi chia sẻ

~~~markdown
## Incident evidence sanitization — <INCIDENT_ID>

### A. Mục đích
- Câu hỏi cần trả lời: ...
- Người/nhóm nhận cụ thể: ...
- Kênh dự định: ...
- Mức độ dữ liệu/ACL áp dụng theo chính sách: ...

### B. Nguồn
- Raw Evidence ID và vị trí hạn chế: ...
- Source query, cửa sổ UTC, service/route/region: ...
- Owner và captured_at UTC: ...
- Có credential, PII, financial, customer content, nội bộ nhạy cảm? ...

### C. Tối thiểu hóa và làm sạch
- Trường giữ lại theo allowlist: ...
- Trường loại bỏ: auth/cookie/secret/body/PII/... 
- Trường pseudonymize/aggregate: ...
- Mapping/key lưu tại đâu, ai có quyền: ...
- Những giới hạn điều tra do loại bỏ dữ liệu: ...

### D. Kiểm tra
- Nội dung JSON nested/free-text/encoded đã được rà soát?
- Screenshot/PDF/text layer/metadata/hidden files đã được kiểm tra?
- File cuối có signed URL, credential hay ID cá nhân không cần không?
- Query/time range/units/correlation cần thiết còn chính xác?
- ACL và recipient được xác nhận? Người duyệt (nếu yêu cầu): ...

### E. Xuất bản
- Sanitized Evidence ID/version: ...
- Created/reviewed at UTC: ...
- Share link với đúng quyền: ...
- Source ref restricted: ...
- Retention/owner và điều kiện thu hồi: ...

### F. Nếu phát hiện rò rỉ
- Dừng chia sẻ / hạn chế link: ...
- Security/Privacy/IC escalation: ...
- Credential owner và revoke/rotate assessment: ...
- Audit phạm vi tiếp xúc và bản sao: ...
- Đính chính, bản thay thế và follow-up action: ...
~~~

Runbook phải được điều chỉnh theo hệ thống, chính sách và quyền thực tế; một mục “đã kiểm tra” không thay thế kiểm chứng tệp cuối. Đội có thể diễn tập bằng fixture giả, thử bản PDF có hidden text, truy vấn trace có auth header giả và kiểm tra quy trình gửi nhầm một attachment để tìm lỗ hổng trước sự cố thật.

### 17.1. Checklist nhanh trước khi bấm “Send”

- **Đúng người:** Tôi đã kiểm tra audience/ACL, kể cả bot/đối tác/khách có mặt?
- **Đúng mục đích:** Người nhận thật sự cần những trường này để hành động?
- **Ít dữ liệu nhất:** Có thể dùng metric tổng hợp, error type, route template hoặc safe reference thay raw payload?
- **Credentials:** Token, cookie, API key, private key, password, signed URL và connection string đã bị loại khỏi bản chia sẻ?
- **Dữ liệu cá nhân:** Email, phone, ID, location, lịch sử giao dịch và tổ hợp có thể tái nhận diện đã được xem xét?
- **Nested/free-text:** Có kiểm tra JSON lồng, exception, encoded fields, trace attributes và comments?
- **Hiện vật:** Screenshot/PDF/CSV/video có text layer, tooltip, metadata, hidden sheet, bản cũ hoặc URL nhạy cảm?
- **Correlate:** Trace/request refs còn đủ liên kết trong phạm vi được phép mà không công khai mapping?
- **Chất lượng:** Timestamp UTC, query, metric units, scope, mẫu số và giới hạn vẫn được giữ?
- **Nguồn:** Raw evidence nằm ở kho có quyền và retention phù hợp, sanitized bản riêng có mã/version?
- **Kiểm tra bản cuối:** Chính file/link người nhận sẽ mở đã được rà soát, không chỉ giao diện biên tập?
- **Khi lỡ lộ:** Đã có kênh escalation, đánh giá revoke/rotate, phạm vi bản sao và owner follow-up?

**Ghi nhớ:** Che dữ liệu đúng cách là kết hợp **tối thiểu hóa thông tin, kiểm soát quyền và bảo toàn khả năng truy vết có giới hạn**. Bằng chứng sự cố cần đủ để đo tác động, kiểm tra giả thuyết và xác nhận khôi phục, nhưng không cần phát tán danh tính khách hàng hoặc secret để làm được những việc đó. Nếu một credential đã bị lộ, chỉ xóa hoặc che bản copy không giải quyết toàn bộ nguy cơ. Quy trình chia sẻ có kiểm chứng giúp Incident Command phối hợp nhanh mà vẫn bảo vệ dữ liệu, truyền thông trung thực, postmortem không đổ lỗi và xây dựng runbook/diễn tập ứng phó an toàn hơn.
