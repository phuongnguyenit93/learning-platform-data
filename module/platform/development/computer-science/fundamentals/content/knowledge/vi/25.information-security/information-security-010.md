# Rò rỉ thông tin qua nhật ký, lỗi trả về và dữ liệu thử nghiệm

> **Chương:** An toàn thông tin  
> **Học phần:** COMPUTER_SCIENCE_FUNDAMENTALS — xây dựng nền tảng khoa học máy tính qua tư duy tính toán, biểu diễn thông tin, logic, thuật toán, cấu trúc dữ liệu và độ phức tạp; liên hệ khái niệm với chương trình, hệ điều hành, mạng, cơ sở dữ liệu và tình huống thực tế.

Một ứng dụng có thể bảo vệ cơ sở dữ liệu bằng quyền truy cập chặt chẽ, sử dụng HTTPS và chỉ cho người dùng xem tài nguyên của chính họ — nhưng vẫn làm lộ thông tin khi lập trình viên viết:

~~~python
# PHẢN VÍ DỤ: KHÔNG dùng trong production.
logger.info("Request headers: %s", request_headers)
logger.error("Login failed for %s with password=%s", email, password)
~~~

Nếu `request_headers` có `Authorization: Bearer ...`, hai dòng log có thể tạo ra **bản sao credential** trong hệ thu thập nhật ký, công cụ theo dõi lỗi, backup và tệp export. Nguy cơ càng cao khi quyền xem log rộng hơn quyền xem bí mật gốc. Một API khác có thể gửi thẳng **stack trace và câu SQL** cho người dùng khi gặp lỗi; môi trường test có thể sử dụng **bản sao dữ liệu khách hàng thật** để kiểm thử. Ba con đường đó tạo thành một nhóm vấn đề có cùng bản chất:

**Thông tin vượt khỏi phạm vi được phép, thường qua một kênh vốn được tạo ra để hỗ trợ vận hành hoặc phát triển phần mềm.**

~~~text
               NGUỒN DỮ LIỆU CẦN BẢO VỆ
                 Tài khoản · Token · PII
                  Thanh toán · Dữ liệu nội bộ
                            |
              +-------------+-------------+
              |             |             |
              v             v             v
          NHẬT KÝ      LỖI TRẢ VỀ     DEV / TEST
        Access logs     Stack trace    DB copy/fixture
        APM / trace     SQL details    Test report
        Crash dumps     Debug pages    CI artifacts
              |             |             |
              +-------------+-------------+
                            |
                   RÒ RỈ NGOÀI CHÍNH SÁCH
               Hoặc làm lộ bí mật / cấu trúc / quyền
                            |
                   NGĂN NGỪA · PHÁT HIỆN
                    ỨNG CỨU · KHẮC PHỤC
~~~

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích vì sao **log, error response, stack trace, crash dump, telemetry và test dataset** cũng là tài sản cần bảo vệ.
- Nhận diện **secret, credential, token, thông tin cá nhân, dữ liệu tài chính, dữ liệu định danh gián tiếp và metadata nội bộ** có nguy cơ bị lộ.
- Thiết kế **structured logging theo danh sách trường được phép**, giới hạn log level, log context, retention và quyền truy cập.
- Phân biệt **redaction, masking, tokenization, hashing, pseudonymization, anonymization và dữ liệu tổng hợp**, biết giới hạn của từng kỹ thuật.
- Tạo **hợp đồng trả lỗi** đủ dùng cho client nhưng không phơi bày stack trace, đường dẫn nội bộ, SQL hoặc secret.
- Tránh làm lộ thông tin qua **URL/query string, HTTP headers, exception, APM, crash reports, test reports và CI artifacts**.
- Thiết kế bộ dữ liệu test không phụ thuộc tùy tiện vào sản xuất và có **quy trình phê duyệt cho ngoại lệ**.
- Viết ví dụ Python về logging an toàn, exception handling và kiểm tra việc secret không xuất hiện trong log/response.
- Phân tích một sự cố thông tin đã bị ghi vào log, xây dựng phương án **khoanh vùng, thu hồi credential, điều tra và ngăn tái diễn**.

## 1. Nhìn vấn đề qua bộ ba CIA

Trong an toàn thông tin, bộ ba **CIA** gồm **Confidentiality (bí mật)**, **Integrity (toàn vẹn)** và **Availability (khả dụng)**. Bài này tập trung vào **bí mật**, nhưng hai thuộc tính còn lại vẫn quan trọng.

| Kênh rủi ro | Bí mật | Toàn vẹn | Khả dụng |
|---|---|---|---|
| Log chứa API key | Key bị người ngoài đọc | Key có thể cho phép hành động trái phép | Có thể cần thu hồi key và gián đoạn kết nối |
| Lỗi trả về chứa SQL/schema | Lộ chi tiết nội bộ | Có thể hỗ trợ hành vi sửa dữ liệu trái phép | Lỗi lặp lại có thể làm tăng tải |
| Test DB sao chép dữ liệu thật | Lộ thông tin cá nhân ở môi trường kém bảo vệ | Test thay nhầm dữ liệu thật hoặc bản sao | Test job gây quá tải dịch vụ |
| Logger ghi toàn bộ payload | Tạo bản sao nhạy cảm | Có thể ghi log sai/thiếu ngữ cảnh | Tăng I/O, phí lưu và áp lực vận hành |

**Không suy rằng mọi lỗi log tự động làm mất cả ba thuộc tính**. Hãy xác định tài sản, đường truy cập và hậu quả thực tế.

### 1.1. Vụ lộ thông tin không nhất thiết bắt đầu ở database

Giả sử `user_accounts` chỉ cho phép Authentication Service đọc email và password verifier. Một câu log tại dịch vụ này có thể **sao chép email và request payload** sang công cụ tập trung mà nhiều nhân viên vận hành được xem. Ranh giới kiểm soát DB không còn bảo vệ đầy đủ **bản sao đã đi ra ngoài**.

### 1.2. Bí mật ngoài phạm vi cho phép khác với lỗi hiển thị đơn thuần

Việc in `request_id` ngẫu nhiên vào log thường được phép theo chính sách; việc in **session token** cùng `request_id` có thể chuyển một công cụ debug thành nơi cấp quyền truy cập trái phép. Rủi ro phụ thuộc **dữ liệu nào, ai đọc được, trong bao lâu và quyền dữ liệu đó trao**.

### 1.3. Tiêu chí an toàn là dòng dữ liệu

Hãy hỏi:

1. **Nguồn:** dữ liệu bắt đầu ở đâu, độ nhạy ra sao?
2. **Điểm sao chép:** logger, exception, telemetry, test setup nào tạo bản sao?
3. **Đích:** file, collector, SaaS, CI artifact, email, chat hay backup?
4. **Quyền:** ai có thể đọc bản sao, bao gồm service account và bên thứ ba?
5. **Thời gian:** bao lâu mới bị xóa, bản sao lưu tồn tại bao lâu?
6. **Ứng cứu:** nếu phát hiện lộ, có truy vết và thu hồi được không?

## 2. Ba bề mặt rò rỉ chính

### 2.1. Nhật ký và telemetry

Nhật ký (*logs*) được tạo để ghi sự kiện của chương trình. Telemetry còn gồm **metrics, traces, profiler, event analytics, crash reports** và dữ liệu chẩn đoán khác. Chúng có thể bị:

- Ghi trực tiếp secret từ request, cấu hình, biến môi trường.
- Tự động thu thập request body/headers khi debug.
- Sao chép sang bên cung cấp quan sát hệ thống.
- Export tới báo cáo, tệp CSV hoặc ticket hỗ trợ.
- Lưu lâu hơn dữ liệu gốc cần thiết.

### 2.2. Phản hồi lỗi cho client

Khi ứng dụng gặp exception, một framework có thể in:

~~~text
Internal Server Error
Traceback ...
  File "/srv/app/orders/service.py", line 123, in get_order
  query: SELECT ... FROM private_orders ...
  internal_host: db-primary.internal
~~~

Đây là **mẫu lỗi giả định**, không phải kết quả từ hệ thống nào. Nó cung cấp thông tin kỹ thuật cho người nhận không nhất thiết được phép biết. Production nên **tách thông báo cho client** khỏi thông tin chẩn đoán nội bộ.

### 2.3. Dữ liệu dùng để phát triển và kiểm thử

Đội dự án có thể muốn dùng production data để tái hiện lỗi hiếm, tạo fixture hoặc kiểm tra migration. Nếu dữ liệu thật được copy sang laptop, CI, staging, notebook hoặc tệp đính kèm thì **đường truy cập mới** cũng cần kiểm soát. Môi trường mang nhãn “test” không làm dữ liệu thật **tự động mất tính nhạy cảm**.

### 2.4. Một dữ liệu đi qua nhiều bề mặt

~~~text
HTTP Authorization header
   |
   +--> reverse proxy access log
   |
   +--> application debug log
   |
   +--> error monitoring attachment
   |
   +--> CI integration-test captured request
   |
   +--> ticket support được copy log
~~~

**Một lần ghi sai có thể được nhân bản** qua nhiều hệ thống. Cách xử lý nên bắt đầu từ **ngăn phát sinh** rồi tiếp tục đến **quản lý bản sao đã tồn tại**.

## 3. Những loại thông tin không nên ghi lộ ra kênh chung

Không chỉ mật khẩu mới nhạy cảm.

| Nhóm dữ liệu | Ví dụ | Vì sao cần cân nhắc |
|---|---|---|
| Mật khẩu và mã xác thực | Password, OTP, recovery code | Có thể cho phép chiếm tài khoản |
| Access/session token | Bearer token, cookie phiên | Có thể trao quyền trực tiếp |
| Khóa mật mã | Private key, symmetric key, seed | Có thể làm mất bí mật/chữ ký |
| Credential hệ thống | API key, DB password, cloud credential | Quyền đọc/sửa/xóa dữ liệu hoặc hạ tầng |
| Thông tin định danh | Email, số điện thoại, địa chỉ, ID | Privacy, lừa đảo hoặc liên kết dữ liệu |
| Dữ liệu tài chính | Thông tin thẻ, tài khoản, giao dịch | Thiệt hại tài chính/nghĩa vụ bảo vệ |
| Dữ liệu chuyên biệt nhạy cảm | Hồ sơ y tế, học tập, nhân sự | Tác động lớn đến người liên quan |
| Metadata nội bộ | Host, topology, đường dẫn, schema | Có thể hỗ trợ suy luận hệ thống |
| Business secret | Giá nội bộ, thuật toán, tài liệu chưa công bố | Tác động kinh doanh |
| Định danh gián tiếp | IP, device ID, timestamps, location | Có thể liên kết/tái định danh |

### 3.1. Giá trị được mã hóa hoặc hash vẫn có thể nhạy cảm

Một password hash/verifier, khóa public/private, token đã che một phần hoặc địa chỉ email đã hash vẫn có thể cần hạn chế truy cập. Hash deterministic trên dữ liệu **có miền nhỏ** có thể bị thử đoán hoặc liên kết giữa nhiều dataset; không tự gọi mọi chuỗi hash là dữ liệu vô danh.

### 3.2. Biến môi trường và cấu hình

`DATABASE_URL`, `CLOUD_API_KEY` hoặc cấu hình đăng nhập có thể chứa secret. Debug bằng cách **in toàn bộ environment/config** là phản ví dụ rủi ro, kể cả khi đoạn code nằm trong lệnh thử nghiệm ngắn.

### 3.3. “Thông tin ít nhạy cảm” có thể trở nên nhạy khi kết hợp

Một IP đơn lẻ, lịch làm việc hoặc mã học viên có thể không đủ định danh. Khi ghép IP + timestamp + course ID + thiết bị, dataset có thể liên kết được với một người cụ thể. Xem **bối cảnh tổng hợp** thay vì đánh giá riêng từng field.

### 3.4. Phân loại theo mục đích và người được quyền

Một email liên hệ công khai của doanh nghiệp khác với email cá nhân của học viên; một request ID được dùng cho hỗ trợ vận hành khác với bearer token. Nên phân loại theo **nội dung, khả năng gây hại, mục đích và chính sách**, không chỉ dựa vào tên field hoặc đuôi file.

## 4. Ranh giới tin cậy của một luồng logging

~~~text
[Người dùng / trình duyệt]
        |
        | HTTP request chứa dữ liệu user tự nhập
        v
[Edge proxy / API gateway]
        |        \
        |         +--> [Edge logs]
        v
[Ứng dụng] ----------------> [App logs / tracer / profiler]
        |                           |
        v                           v
[Database]                     [Collector / SaaS]
        |                           |
        v                           v
[Backup]                       [Retention / export]
~~~

Điểm lưu log thường có **tập người dùng và chính sách truy cập khác** với database chính. Vì vậy cần đánh giá log như một **data store riêng**.

### 4.1. Các collector và agent có quyền rộng

Một collector chạy trên host có thể đọc stdout, file log, process metadata hoặc environment tùy cấu hình. Đó là một quyền truy cập có giá trị; nên giới hạn **nguồn đọc, đích gửi, identity, quyền cấu hình và khả năng truy xuất**.

### 4.2. Client-controlled strings có thể xuất hiện trong log

`User-Agent`, `Referer`, đường dẫn URL, query, tên file upload hoặc dữ liệu form thường đến từ client. Không coi chúng là “đã tin cậy” chỉ vì được xuất vào log. Cần giới hạn **kích thước, encoding, format và cách hiển thị** để tránh làm sai cấu trúc log hoặc chèn nội dung ngoài dự kiến.

### 4.3. Hệ thống bên thứ ba là một đích xử lý dữ liệu

Gửi stack traces tới một dịch vụ theo dõi lỗi có thể đưa **PII hoặc credential** tới nhà cung cấp. Cần xem **phạm vi dữ liệu gửi, vị trí lưu, quyền truy cập, retention, hợp đồng và khả năng xóa**, không chỉ xem công cụ đó có hỗ trợ HTTPS.

## 5. Logging để làm gì, và cần giữ tối thiểu những gì?

Nhật ký hữu ích để **điều tra lỗi, giám sát, truy vết giao dịch và chứng minh hoạt động**. Việc log quá ít có thể làm khó phát hiện sự cố; log quá nhiều có thể tạo kho dữ liệu riêng tư khổng lồ. Cần cân bằng hai nhu cầu đó với thiết kế **theo mục đích**.

### 5.1. Mẫu câu hỏi trước khi thêm một trường

1. Trường này phục vụ **câu hỏi điều tra cụ thể** nào?
2. Có thể dùng **mã định danh hoặc phân loại** thay vì giá trị thô không?
3. Ai cần xem, trong bao lâu, ở môi trường nào?
4. Giá trị có thể bị khách hàng tự kiểm soát hoặc chèn nội dung không?
5. Khi một credential đổi hoặc user yêu cầu xóa theo chính sách, log cần xử lý ra sao?

Nếu không có mục đích đủ rõ, **đừng ghi dữ liệu nhạy cảm theo mặc định**.

### 5.2. Sự kiện có cấu trúc

Thay vì in toàn bộ HTTP request:

~~~text
2026-11-29T09:00:00Z POST /orders status=503
request_id=req-7d2
duration_ms=240
error_code=UPSTREAM_UNAVAILABLE
~~~

Giá trị và timestamp ở đây **giả định**. Chúng minh họa cách ghi **loại sự kiện, mã chẩn đoán và thời gian** mà không cần lưu body chứa thông tin thanh toán.

### 5.3. Phân biệt logs, metrics, traces

| Loại | Mục tiêu chính | Rủi ro riêng tư |
|---|---|---|
| **Log event** | Chi tiết một sự kiện theo schema | Có thể chứa payload/secret trong message |
| **Metric** | Số đếm, tỷ lệ, latency, tài nguyên | Nhãn có độ phân biệt cao có thể lộ ID cá nhân |
| **Trace/span** | Dòng thời gian qua các service | Span attributes có thể lộ URL/query, token |
| **Crash dump** | Trạng thái bộ nhớ khi lỗi | Có thể chứa dữ liệu plaintext/credential |
| **Profiler** | Phân bổ CPU/RAM/stack | Có thể chứa tên hàm, object/stack và metadata nhạy cảm |

**Metrics không tự an toàn hơn log** nếu một label dùng `email`, `user_id` hoặc raw URL chứa token, vừa gây rủi ro bí mật vừa tăng *cardinality*.

### 5.4. Severity và phạm vi log

- **DEBUG:** rất chi tiết, chỉ bật khi có mục đích và bảo vệ thích hợp.
- **INFO:** sự kiện hoạt động thường xuyên, nên tránh dữ liệu không cần.
- **WARNING:** hành vi đáng chú ý nhưng hệ vẫn xử lý.
- **ERROR:** lỗi thao tác/cấu phần cần điều tra.
- **CRITICAL:** tình huống nghiêm trọng cần ứng cứu theo chính sách.

Độ nhạy của dữ liệu **không phụ thuộc log level**. In một access token ở `ERROR` vẫn rủi ro; chỉ đổi sang `DEBUG` không làm token an toàn.

### 5.5. Không log mỗi request body

Request body có thể chứa password, câu trả lời bài thi, nội dung riêng, thông tin thanh toán hoặc tệp. Ưu tiên một **schema log đã được duyệt**, ví dụ method, route template, status, duration, request ID và **error code**, không lưu nguyên body theo mặc định.

### 5.6. Route template thay cho URL đầy đủ

Thay vì log:

~~~text
GET /password-reset?token=secret-value
~~~

ghi một route đã chuẩn hóa:

~~~text
method=GET route=/password-reset status=400 request_id=req-123
~~~

**Quan trọng:** thiết kế tốt hơn là **không gửi token nhạy cảm trong query string nếu có lựa chọn kiến trúc phù hợp**. Nhưng một số luồng recovery có link chứa token; khi đó cần giảm phạm vi lưu/log/truyền qua `Referer`, hạn ngắn, dùng một lần và chính sách riêng.

## 6. Những vị trí vô tình log secret

### 6.1. HTTP request và response headers

Các trường cần đặc biệt xem xét:

~~~text
Authorization: Bearer <secret>
Cookie: session=<secret>
Set-Cookie: session=<secret>; HttpOnly; Secure
X-API-Key: <secret>
Proxy-Authorization: <secret>
~~~

Tên header chỉ là ví dụ. Có hệ thống sử dụng **tên header custom** cho credential, nên **danh sách denylist không thể chắc chắn bao phủ mọi secret**.

### 6.2. Query strings

URL xuất hiện trong:

- Web server access logs.
- Browser history.
- Proxy/CDN logs.
- Analytics.
- Đường redirect hoặc `Referer` trong một số tình huống.
- Screenshot và hỗ trợ kỹ thuật.

Kể cả HTTPS, endpoint sau khi giải mã có thể **ghi URL vào log**. Vì vậy không nên coi query string là nơi kín đáo để đặt mật khẩu hay API key.

### 6.3. Database errors

Một driver có thể đưa SQL, tên bảng, giá trị tham số hoặc connection string vào exception. Log thẳng `str(exc)` có thể tạo lộ tùy loại lỗi và driver. Đặc biệt rủi ro là **gắn raw parameters/DSN có mật khẩu** trong thông báo:

~~~python
# PHẢN VÍ DỤ:
logger.exception("Query failed: %s params=%s dsn=%s", sql, params, dsn)
~~~

Thay vào đó, ghi **tên thao tác, loại lỗi đã phân loại, request ID** và metadata được phép. Thông tin cực chi tiết nếu thật sự cần phải có **kênh chẩn đoán riêng, kiểm soát và thời hạn**.

### 6.4. Exceptions và stack traces

`logger.exception(...)` thường ghi traceback. Traceback có thể chứa **tên file, đường dẫn, tên hàm và thông báo exception**; một số framework/error reporter còn thu thập **local variables**. Cần xem cấu hình từng công cụ và **không đưa toàn bộ locals** vào hệ observability mặc định.

### 6.5. Debug dump và object representation

Các kiểu object có thể tự biểu diễn toàn bộ trường:

~~~python
from dataclasses import dataclass

@dataclass
class LoginPayload:
    email: str
    password: str

payload = LoginPayload("demo@example.test", "secret-for-demo")
# PHẢN VÍ DỤ: logger.info("payload=%r", payload)
~~~

`dataclass` mặc định tạo `repr` gồm cả các trường, nên `%r` có thể lộ mật khẩu. Thiết kế object hiển thị phù hợp chỉ giúp giảm **một** đường rò rỉ; không thay logging policy cho mọi object.

### 6.6. Log injection và ký tự điều khiển

Nếu message chứa `\\n`, carriage return hoặc ký tự điều khiển do caller đặt, một định dạng text log không escape đúng có thể bị **chia thành nhiều dòng giả**, làm sai công cụ phân tích. Dùng **structured logging với serialization chuẩn, giới hạn độ dài, encoding rõ**, và không cho người dùng điều khiển tên trường quan trọng.

### 6.7. Connection string / environment

Một lỗi kết nối có thể in URL chứa username/password. Không log toàn bộ `os.environ`, argv hoặc DSN khi chưa được lọc. Credential có thể nằm trong **biến môi trường, file cấu hình và bộ nhớ**, nên hạn chế cả crash dumps.

### 6.8. Trace baggage và span attributes

Các header/cơ chế propagation cho tracing có thể mang metadata qua nhiều service. Không đặt **raw token, email hoặc địa chỉ** vào baggage; nếu cho client cung cấp trace ID, phải kiểm soát **nguồn tin cậy, định dạng, độ dài và ảnh hưởng tới log correlation**.

### 6.9. Sự khác biệt giữa log và audit

**Application log** chủ yếu phục vụ debug/operation; **audit log** phục vụ truy vết những hành động quan trọng như đổi quyền hoặc thao tác tài chính. Audit cần có **đối tượng, hành động, kết quả và tính toàn vẹn bằng chứng**, nhưng vẫn không cần ghi mật khẩu hay toàn bộ payload nhạy cảm.

## 7. Thiết kế structured logging theo danh sách trường được phép

**Allowlist logging** bắt đầu từ những trường đã được phê duyệt, thay vì ghi mọi thứ rồi hy vọng lọc hết. Đây là điểm khác nhau căn bản giữa:

~~~text
Không nên:
  log(all_request_fields)
  sau đó xóa vài tên trường đã biết

Nên:
  log({
     event,
     request_id,
     route_template,
     status,
     duration_ms,
     error_code
  })
~~~

### 7.1. Một schema có ranh giới rõ

| Trường | Dữ liệu mong muốn | Lưu ý |
|---|---|---|
| `event` | Tên sự kiện cố định | Không nhận event name tùy ý từ client |
| `request_id` | ID tương quan được kiểm soát | Giới hạn độ dài/format |
| `route` | Route template như `/users/{id}` | Không đưa ID/email/query thô vào route |
| `status` | Mã status | Không cần toàn body |
| `duration_ms` | Thời lượng đã đo | Tránh dữ liệu nhạy qua labels |
| `error_code` | Enum nội bộ đã phân loại | Không nhét raw exception string |
| `component` | Tên service đã định nghĩa | Tránh secret trong config string |

### 7.2. Không dùng “hash mọi ID” như giải pháp chung

Một định danh hash ổn định vẫn có thể **liên kết các sự kiện của cùng một người**. Nếu input có không gian nhỏ, hash không đủ chống đoán. Khi cần giảm khả năng liên kết, xem **sampling, ID ngắn hạn, scope theo phiên, HMAC với khóa được quản lý hoặc aggregation** theo threat model. Bất kỳ kỹ thuật nào cũng phải xét mục đích điều tra, privacy và retention.

### 7.3. Log event như một API contract

Định nghĩa schema rõ giúp:

- Ngăn field mới vô tình chứa PII.
- Tạo test kiểm tra trường và kiểu.
- Quản lý thay đổi khi service khác đọc log.
- Tạo quyền/sự kiện audit phù hợp.
- Giữ dashboard/alert ổn định khi ứng dụng nâng cấp.

Không nên cho mỗi lập trình viên tự thêm raw payload dưới cùng một khóa `details` không có quy tắc.

### 7.4. Sampling không chữa được leak

Sampling 1% có thể giảm lượng log, nhưng **1% secret bị ghi vẫn là một sự cố tiềm tàng**. Cần ngăn hoặc chuyển đổi dữ liệu nhạy cảm trước khi sampling/ghi, tùy kiến trúc.

## 8. Ví dụ Python: log sự kiện an toàn theo hợp đồng

Đây là ví dụ **Python 3** sử dụng thư viện chuẩn. Mục tiêu là dạy cách **chỉ xuất những trường đã định nghĩa**; không phải một logging framework hoàn chỉnh.

### 8.1. Module logging tối giản

~~~python
import json
import logging
import uuid

ALLOWED_EVENTS = frozenset({
    "http_request_completed",
    "http_request_failed",
})

ALLOWED_ROUTES = frozenset({
    "/login",
    "/orders",
    "/orders/{id}",
})

ALLOWED_ERROR_CODES = frozenset({
    "NONE",
    "VALIDATION_FAILED",
    "UPSTREAM_UNAVAILABLE",
    "INTERNAL_ERROR",
})


def new_request_id() -> str:
    # Sinh ở boundary tin cậy, không lấy nguyên chuỗi user tự cung cấp.
    return str(uuid.uuid4())


def log_http_event(
    logger: logging.Logger,
    *,
    event: str,
    request_id: str,
    route: str,
    status: int,
    duration_ms: int,
    error_code: str = "NONE",
) -> None:
    if event not in ALLOWED_EVENTS:
        raise ValueError("unsupported event")
    if route not in ALLOWED_ROUTES:
        raise ValueError("unsupported route template")
    if error_code not in ALLOWED_ERROR_CODES:
        raise ValueError("unsupported error code")
    if not (100 <= status <= 599):
        raise ValueError("unsupported HTTP status")
    if not (0 <= duration_ms <= 86_400_000):
        raise ValueError("invalid duration")
    try:
        uuid.UUID(request_id)
    except (ValueError, AttributeError, TypeError):
        raise ValueError("invalid request_id") from None

    record = {
        "event": event,
        "request_id": request_id,
        "route": route,
        "status": status,
        "duration_ms": duration_ms,
        "error_code": error_code,
    }
    logger.info(json.dumps(record, ensure_ascii=False, sort_keys=True))
~~~

Hàm này **không nhận password, token, request body hoặc raw URL**, nên các giá trị đó không bị đưa trực tiếp qua chính API log này. Tuy nhiên:

- Những đoạn code **khác** vẫn có thể log secret.
- Python logging handler/formatter có thể thêm metadata ngoài `record`.
- `uuid.UUID(request_id)` chỉ kiểm tra format, **không chứng minh nguồn ID đáng tin**; ID phải được tạo hoặc chuẩn hóa ở boundary.
- Route mới cần được thêm vào **allowlist có review**.
- Nếu ứng dụng có thông tin user, **không tự thêm user ID** chỉ vì hữu ích cho debug.

### 8.2. Cách sử dụng

~~~python
logger = logging.getLogger("learning_platform.api")
request_id = new_request_id()

log_http_event(
    logger,
    event="http_request_failed",
    request_id=request_id,
    route="/orders/{id}",
    status=503,
    duration_ms=230,
    error_code="UPSTREAM_UNAVAILABLE",
)
~~~

Điểm hay của **route template** là `/orders/{id}` không cần tiết lộ mã đơn hay query string, đồng thời tránh metric cardinality quá lớn.

### 8.3. Đặt guard ở nhiều chỗ

Một ứng dụng lớn nên kiểm tra:

1. **Call sites:** API logging được thiết kế theo schema.
2. **Middleware/SDK:** không mặc định capture body/headers nhạy cảm.
3. **Collector:** có kiểm tra/lọc lại trước khi chuyển hệ.
4. **Storage:** phân quyền, retention, audit.
5. **CI tests:** fail khi xuất secret canary hoặc field ngoài schema.

**Redaction tại collector không sửa được bản log thô đã ghi ra file trước collector**. Phòng vệ nhiều lớp phải xem cả **đường lưu gốc**.

## 9. Redaction, masking và các chiến lược giảm lộ dữ liệu

Các thuật ngữ thường được dùng lẫn nhau, nhưng khả năng bảo vệ khác nhau.

| Kỹ thuật | Ví dụ | Đặc tính / giới hạn |
|---|---|---|
| **Drop/omit** | Không ghi trường `password` | Thường tốt nhất khi không cần dữ liệu |
| **Redact** | `Authorization=[REDACTED]` | Loại bỏ giá trị theo rule cụ thể |
| **Mask** | `phone=******1234` | Vẫn lộ phần cuối và có thể liên kết |
| **Tokenize** | `customer_id` → token thay thế | Cần bảo vệ mapping/vault nếu đảo ngược được |
| **Hash** | `H(email)` | Có thể bị đoán/liên kết với input miền nhỏ |
| **HMAC** | `HMAC_K(id)` | Cần quản lý khóa, vẫn có thể liên kết trong cùng scope |
| **Aggregate** | `failed_login_count=7` | Giảm thông tin cá nhân, nhưng nhóm quá nhỏ vẫn rủi ro |
| **Sample** | Giữ 1/100 request | Giảm lượng dữ liệu, không đảm bảo ngăn lộ |

### 9.1. Allowlist trước, redaction sau

Nếu dùng danh sách từ khóa:

~~~text
password, token, api_key
~~~

vẫn có thể bỏ sót `accessKey`, `secret_value`, một `custom header` hoặc secret nằm trong chuỗi tự do. Cách tiếp cận an toàn hơn là **mặc định không xuất trường không được phép**; redaction bổ sung được áp dụng tại nơi cần nhập dữ liệu legacy hoặc cấu trúc ngoài kiểm soát.

### 9.2. Đối với giá trị có format không cố định

Secret có thể chứa dấu bằng, xuống dòng, Unicode, dấu gạch hoặc nằm trong JSON lồng nhau. Regex đơn giản khó chứng minh lọc đủ. Khi có thể, **không capture** thay vì capture rồi cố gắng loại mọi chuỗi nhạy cảm.

### 9.3. Redaction không biến một log thành vô danh

Một log đã xóa email nhưng còn **IP, timestamp, device ID, route và request ID ổn định** có thể vẫn liên kết với một người. Privacy cần xét **tập trường còn lại và các dataset có thể ghép**.

### 9.4. Không biến secret thành hash có thể dùng làm credential

Một password verifier/hashed password không nên bị đưa vào log chỉ vì “không phải plaintext”. Nó vẫn là dữ liệu xác thực có giá trị và có thể tăng nguy cơ tấn công offline hoặc bị dùng sai ở hệ thống khác.

### 9.5. Mã hóa log không thay redaction

Mã hóa log at rest/in transit giúp giảm nguy cơ đọc bởi chủ thể không có khóa, nhưng **nhân viên hoặc service được cấp quyền xem log vẫn có thể thấy plaintext**. Secret không cần thiết không nên được ghi ngay từ đầu.

### 9.6. Ví dụ redaction có giới hạn

~~~python
SENSITIVE_HEADERS = {
    "authorization",
    "cookie",
    "set-cookie",
    "proxy-authorization",
    "x-api-key",
}

def redact_known_headers(headers: dict[str, str]) -> dict[str, str]:
    return {
        name: "[REDACTED]" if name.lower() in SENSITIVE_HEADERS else value
        for name, value in headers.items()
    }
~~~

Hàm chỉ minh họa thao tác **case-insensitive đối với một số tên header**, **không đủ để log an toàn toàn bộ headers**: header khác vẫn có thể chứa PII hoặc custom secret, thậm chí tên header có thể là dữ liệu không mong đợi. Đường mặc định nên là **không log headers**, chỉ trích một số trường thật sự cần và được duyệt.

## 10. Quyền truy cập, lưu trữ và vòng đời của nhật ký

**Log store** cũng là một tài sản. Nếu hệ thống quản lý thông tin cá nhân yêu cầu kiểm soát quyền chặt, log chứa thông tin đó không được có quyền rộng hơn tùy ý.

### 10.1. Vai trò truy cập

Ví dụ:

- Developer có quyền xem lỗi **đã lọc dữ liệu nhạy cảm** trong môi trường được giao.
- Operations có quyền điều tra service logs theo nhiệm vụ.
- Security incident responder có thể cần dữ liệu điều tra chi tiết hơn theo quy trình.
- Người ngoài hoặc đối tác chỉ nhận **trích xuất đã được phê duyệt**, không nhận toàn bộ log.

RBAC/ABAC cho log có thể phân theo **ứng dụng, môi trường, độ nhạy, thời gian và mục đích**.

### 10.2. Retention

Log không nên được giữ “vĩnh viễn vì có thể hữu ích”. Xác định:

- Mục đích vận hành/audit.
- Thời gian lưu cần thiết và chính sách pháp lý áp dụng.
- Trường nào bị loại hoặc tổng hợp trước khi lưu dài.
- Đích lưu, bản sao, export và backup.
- Cơ chế xóa/hết hạn được xác minh.

**Giảm retention** có thể giảm lượng dữ liệu bị lộ, nhưng không thay quyền truy cập và thiết kế log.

### 10.3. Mã hóa và quản lý khóa

Nếu log nhạy cảm buộc phải lưu, cần kiểm tra **mã hóa đường truyền và lưu trữ**, quyền sử dụng khóa, rotation, truy cập của nhà cung cấp và bản sao lưu. Không đặt **khóa mã hóa của log** ngay trong log.

### 10.4. Bảo vệ tính toàn vẹn của audit

Để phát hiện hành vi trái phép, audit có thể cần bằng chứng khó sửa. Cơ chế có thể gồm **quyền append-only phù hợp, tách quyền quản trị, cơ chế kiểm tra integrity hoặc lưu trữ được thiết kế chống sửa**. Không hứa “log không thể bị sửa” nếu không có bảo đảm ở storage/control plane.

### 10.5. Backup và export của log

Một log đã hết hạn trong công cụ chính có thể vẫn tồn tại trong **snapshot, export, ticket, email hoặc object storage**. Inventory phải tính các bản sao. Quy trình xóa theo chính sách có thể có giới hạn đối với backup bất biến, cần mô tả đúng.

### 10.6. Kiểm soát chi phí và khả dụng

Một `DEBUG` log quá nhiều có thể làm tăng I/O, cạn disk, queue của collector và giảm khả dụng ứng dụng. Có thể dùng **giới hạn kích thước, backpressure, rate limit và sampling** để kiểm soát, nhưng không nên bỏ qua audit bắt buộc mà không đánh giá tác động.

## 11. Log correlation, request ID và distributed tracing không lộ dữ liệu

Khi một request đi qua gateway → service A → service B → DB, cần tìm **những sự kiện liên quan** mà không in toàn bộ payload.

~~~text
Client ──> Gateway ──> API ──> DB
             |           |
         request_id    request_id
             |           |
           log 1       log 2
               \       /
                cùng mã tương quan
~~~

### 11.1. ID tương quan được tạo ở boundary

Một gateway có thể tạo `request_id` mới và đưa qua headers nội bộ theo policy; các service ghi ID ấy vào log. Không tin một client tự gửi chuỗi dài tùy ý làm **ID có quyền hoặc làm bằng chứng đã được xác thực**.

### 11.2. Trace context không phải credential

Trace ID giúp liên kết span, không nên trao quyền truy cập dữ liệu. Không dùng `trace_id` như token xác thực hoặc “bằng chứng user đã đăng nhập”.

### 11.3. Span name và attributes

Không đặt đường dẫn thực:

~~~text
GET /users/lan@example.test/reset?token=...
~~~

vào tên span nếu có dữ liệu nhạy cảm. Ưu tiên route template `GET /users/{id}/reset`, status, latency, error code và một tập attributes đã duyệt.

### 11.4. Metadata có cardinality cao

Metric `http_requests_total{user_email="..."}` vừa làm lộ liên kết cá nhân vừa tạo lượng chuỗi nhãn khổng lồ. Dùng route, method, status class và service với cardinality có kiểm soát.

### 11.5. Tracing tăng khả năng điều tra nhưng không chứng minh nguyên nhân

Sampling hoặc instrumentation không đầy đủ có thể làm mất span. Log của origin không có request nếu CDN phục vụ từ cache; không kết luận từ một nguồn telemetry rằng mọi request đều đã đi qua origin.

## 12. Phản hồi lỗi: thông tin client cần khác dữ liệu điều tra nội bộ

Một **error response contract** tốt cần:

1. Cho client biết request có thành công không.
2. Có **mã lỗi ổn định** để code client xử lý.
3. Cung cấp thông báo và bước tiếp theo phù hợp.
4. Có **request ID** để hỗ trợ truy vết.
5. Không cung cấp secret, stack trace, SQL, tên máy nội bộ hoặc dữ liệu user khác.

Ví dụ một phản hồi lỗi an toàn về mặt **mẫu cấu trúc**:

~~~http
HTTP/1.1 503 Service Unavailable
Content-Type: application/json

{
  "error": {
    "code": "SERVICE_TEMPORARILY_UNAVAILABLE",
    "message": "Dịch vụ tạm thời chưa thể xử lý yêu cầu.",
    "request_id": "47f08b8b-2a7c-42ec-b2b7-1a8a58dcbfe2"
  }
}
~~~

Mã ID là ví dụ. Trong triển khai thật, status và nội dung phải phù hợp **ngữ nghĩa API**; không phải mọi lỗi DB đều nên trả `503`.

### 12.1. Phân biệt public fields và internal fields

| Trường trong xử lý lỗi | Response công khai? | Ghi chú |
|---|---|---|
| `error.code` đã phân loại | Thường có | Mã được kiểm soát, tránh lộ quyền |
| `message` chung, có ích | Thường có | Không nói thông tin bí mật |
| `request_id` | Có thể có | Không dùng như credential |
| `stack_trace` | Không | Kênh chẩn đoán được bảo vệ nếu thật sự cần |
| `db_connection_string` | Không | Có thể chứa host và credential |
| `sql_query`/parameters | Không | Có thể lộ schema và dữ liệu |
| `server_internal_ip` | Không | Metadata nội bộ không cần thiết |
| `user_password`/token | **Không** | Không log hoặc trả về |
| `validation_field` | Có điều kiện | Chỉ trường đã cho phép, không lộ giá trị bí mật |

### 12.2. Không trả thẳng `str(exception)`

Đây là phản ví dụ:

~~~python
# PHẢN VÍ DỤ:
try:
    save_order(payload)
except Exception as exc:
    return {"error": str(exc)}
~~~

`str(exc)` có thể chứa câu SQL, path, DSN, request body, dữ liệu nội bộ hoặc một chuỗi do người dùng gây ra. Cần **chuyển exception nội bộ sang mã lỗi công khai có hợp đồng**.

### 12.3. Đừng trả mọi lỗi thành 200

Ví dụ `HTTP 200` kèm `{"error":"DB failed"}` khiến client/proxy/monitoring khó nhận đúng sự cố. Dùng mã HTTP theo semantics phù hợp và một mã lỗi nghiệp vụ ổn định. Nhưng **giữ đúng status** không đồng nghĩa được phép trả chi tiết nhạy cảm.

### 12.4. Thông báo hữu ích không cần lộ chi tiết

Client có thể nhận thông báo “Không thể hoàn tất yêu cầu. Vui lòng thử lại sau hoặc cung cấp mã yêu cầu khi liên hệ hỗ trợ.” Trong khi hệ nội bộ ghi `event=order_write_failed`, `request_id`, `component`, `error_code` được phân loại. Lỗi được điều tra nhờ **correlation**, không phải vì server in toàn bộ stack cho client.

## 13. Các lỗi HTTP thường gặp và những thông tin không nên lộ

| Status | Ý nghĩa khái quát | Thận trọng về thông tin |
|---:|---|---|
| **400** | Request không hợp lệ | Không echo toàn body với secret |
| **401** | Yêu cầu xác thực phù hợp | Không lộ token sai đã gửi |
| **403** | Không được phép truy cập | Không liệt kê tài nguyên user khác |
| **404** | Không tìm thấy theo policy | Tránh tiết lộ sự tồn tại của tài nguyên private |
| **409** | Xung đột trạng thái | Không tiết lộ dữ liệu cạnh tranh của user khác |
| **422** | Nội dung không xử lý theo contract | Chi tiết validation nên theo allowlist |
| **429** | Rate limited | Không cung cấp thông tin giúp suy đoán quyền |
| **500** | Lỗi server tổng quát | Không trả stack trace/schema/secret |
| **502** | Bad gateway | Không lộ upstream host/credential |
| **503** | Tạm không sẵn sàng | Có thể đưa hướng dẫn retry phù hợp |
| **504** | Gateway timeout | Không khẳng định giao dịch chưa commit |

Mã trạng thái có semantics giao thức. Chọn mã cụ thể cần xét **nguyên nhân, hợp đồng API và hành vi proxy**. Không dựa vào status đơn lẻ để suy ra tầng nào lỗi.

### 13.1. Phân biệt 401 và 403

Ở mức khái quát, `401` liên quan yêu cầu xác thực, còn `403` liên quan từ chối truy cập. Nhưng một API có thể cố ý tránh xác nhận sự tồn tại của **tài nguyên riêng tư** bằng phản hồi không phân biệt theo policy. Không trả metadata sở hữu chỉ để giải thích lỗi 403.

### 13.2. Lỗi form validation

Có thể chỉ ra `quantity` phải là số nguyên dương; nhưng không cần echo trường `password` hay mã OTP đã nhập. Với field do user tự chọn, giới hạn độ dài và kiểm tra encoding để thông báo không gây **reflected XSS/log injection** trong frontend/log.

### 13.3. Lỗi database có thể chứa SQL

Không làm:

~~~json
{
  "error": "syntax error near SELECT * FROM users ...",
  "db_host": "primary-db.internal",
  "driver_message": "full internal diagnostic"
}
~~~

Thay bằng lỗi công khai có mã riêng, và log ở backend chỉ những thành phần được duyệt. Trong công cụ debug nội bộ được phân quyền, có thể cần SQL template/plan, nhưng phải cân nhắc **tham số chứa dữ liệu cá nhân, connection string và retention**.

### 13.4. Lỗi xác thực và nguy cơ enumeration

Nếu endpoint đăng nhập luôn nói:

~~~text
"Email tồn tại nhưng mật khẩu sai"
~~~

khác với:

~~~text
"Không có email này"
~~~

nó có thể tiết lộ một tài khoản có tồn tại hay không. Với một số luồng nhạy cảm như khôi phục tài khoản, nên cân nhắc **thông báo không phân biệt khi phù hợp**, giới hạn tốc độ và tránh tiết lộ qua timing/status khác biệt dễ quan sát.

Không phải mọi hệ đều bắt buộc cùng một thông báo, vì có yêu cầu UX và hợp đồng riêng; quyết định phải xuất phát từ **threat model và privacy requirement**.

### 13.5. Độ trễ cũng là kênh thông tin

Ngay cả khi message giống nhau, nếu một trường hợp trả sau 3 ms và trường hợp kia 700 ms một cách dễ phân biệt lặp lại, caller có thể suy đoán dữ liệu. Không thể đơn giản “thêm sleep cố định” để chứng minh an toàn; cần xem **code paths, side effects, rate limiting, đo đạc và mục tiêu bảo vệ**.

### 13.6. Lỗi không làm lộ thông tin nhưng vẫn cần hỗ trợ

Giấu mọi lỗi dưới thông báo “Unknown Error” có thể gây khó cho người dùng. Một thiết kế tốt dùng **mã lỗi ổn định, trường validation hợp lệ và hướng dẫn khôi phục**; thông tin thực sự bí mật nằm ở kênh nội bộ kiểm soát truy cập.

## 14. Python: tách internal exception khỏi error response

Ví dụ sau là **một hàm mô phỏng service layer**, không phụ thuộc web framework và không tạo HTTP server thật.

~~~python
from dataclasses import dataclass
import logging
import uuid

@dataclass(frozen=True)
class PublicError:
    status: int
    code: str
    message: str
    request_id: str

    def body(self) -> dict:
        return {
            "error": {
                "code": self.code,
                "message": self.message,
                "request_id": self.request_id,
            }
        }


class OrderNotFound(Exception):
    pass


class OrderUnavailable(Exception):
    pass


def handle_get_order(order_id: str, repository, logger: logging.Logger):
    request_id = str(uuid.uuid4())
    try:
        # repository là giao diện giả định, không phải DB đã kết nối.
        order = repository.get_order(order_id)
        return 200, {
            "id": order.id,
            "status": order.status,
        }
    except OrderNotFound:
        logger.info("event=order_not_found request_id=%s", request_id)
        err = PublicError(404, "NOT_FOUND", "Không tìm thấy tài nguyên.", request_id)
        return err.status, err.body()
    except OrderUnavailable:
        logger.error("event=order_unavailable request_id=%s", request_id)
        err = PublicError(
            503,
            "TEMPORARILY_UNAVAILABLE",
            "Dịch vụ tạm thời chưa thể xử lý yêu cầu.",
            request_id,
        )
        return err.status, err.body()
~~~

### 14.1. Điều mẫu code không tự bảo đảm

1. **Authorization chưa được triển khai trong ví dụ.** Trước khi trả order cần kiểm tra user có quyền trên tài nguyên; không xem code là API production.
2. Khi một exception khác xuất hiện, ví dụ cần một **handler cấp cao** theo policy; không trả raw exception cho client.
3. Trong một số hệ, 404 có thể dùng cho tài nguyên không được phép nhằm giảm lộ tồn tại, nhưng cần có hợp đồng nhất quán.
4. `request_id` do server tạo chỉ giúp tương quan; không phải khóa để truy cập thông tin.
5. Không có code logging **được phép** ghi raw `order_id` nếu nó chứa dữ liệu nhạy cảm hay ID có thể liên kết ngoài chính sách.

### 14.2. Chỉ ghi điều đã biết an toàn

Ví dụ dùng các string cố định `order_unavailable` và `request_id` được tạo trong server. Không có `str(exc)`, `repr(exc)`, SQL, password hay cấu hình DB trong public response.

### 14.3. Không nuốt mọi lỗi

Đây là điều nên tránh:

~~~python
# PHẢN VÍ DỤ:
try:
    commit_order()
except Exception:
    return {"status": "success"}
~~~

Giấu lỗi bằng response thành công có thể phá **toàn vẹn nghiệp vụ**. Một lỗi tạm thời nên được biểu diễn trung thực và có đường truy vấn/trả lời theo hợp đồng, đặc biệt khi trạng thái commit chưa rõ.

## 15. Stack trace, debug mode và lỗi ở môi trường sản xuất

**Stack trace** cho biết đường đi của chương trình tới nơi lỗi, rất hữu ích với lập trình viên. Nó cũng có thể chứa:

- Tên tệp, hàm, dòng và đường dẫn project.
- Thông báo exception của database/hệ điều hành.
- Tham số hoặc local variables nếu công cụ thu thập.
- Phiên bản thư viện/phụ thuộc.
- Các giá trị cấu hình hoặc danh tính, tùy framework.

### 15.1. Dev và production có nhu cầu khác

| Bối cảnh | Nhu cầu | Thiết kế khuyến nghị |
|---|---|---|
| Local development | Debug nhanh trên dữ liệu giả | Stack trong terminal được kiểm soát; không dùng secret thật |
| CI test | Kiểm tra assertion và lỗi | Artifact/log có redaction và retention |
| Staging | Thử tương thích tích hợp | Dữ liệu synthetic/masked được phê duyệt |
| Production | Đảm bảo người dùng và vận hành | Public error contract, private logs an toàn, debug off |

Không biến bật debug mode trên production thành cách khắc phục tạm mặc định khi có lỗi.

### 15.2. Framework error pages

Nhiều framework có chế độ hiển thị trang lỗi chi tiết khi development. Khi triển khai, cần **kiểm tra cấu hình thực tế của phiên bản framework**: debug/reloader, diagnostics endpoint, profiler, nội dung exception, access logs và error reporter.

### 15.3. Tránh echo nguyên input khi lỗi

Nếu form có password hoặc token, một trang lỗi in toàn bộ input sẽ đưa secret trở lại browser/proxy/log. Response lỗi có thể chỉ ra **tên trường bị sai và quy tắc hợp lệ** mà không lặp lại giá trị nhạy cảm.

### 15.4. Debug endpoint và feature flag

Một endpoint nội bộ như `/debug/config` có thể lộ nhiều dữ liệu nếu bị mở ra Internet hoặc token quản trị bị lộ. Hạn chế môi trường, danh tính, mạng và quyền; tránh **trả mọi cấu hình** kể cả cho người đã đăng nhập. Phương án tốt hơn thường là **chỉ trả một tập thuộc tính chẩn đoán đã duyệt**.

### 15.5. Ứng cứu không phải in thêm mọi thứ

Khi sự cố production khó điều tra, nên đặt **câu hỏi cụ thể** rồi bổ sung telemetry an toàn, có thời hạn và được review, thay vì bật `DEBUG` toàn hệ và gửi toàn bộ payload tới SaaS mới.

## 16. Lỗi có thể bị lộ ở nhiều lớp ngoài ứng dụng

Ngay cả khi application trả lỗi đã được lọc, tầng khác vẫn có thể tạo response hoặc log:

~~~text
Browser
   |
   v
CDN / Edge / WAF
   |
   v
Reverse proxy / API gateway
   |
   v
Application
   |
   +--> Database / message broker / storage
~~~

### 16.1. Trang lỗi do reverse proxy tạo

Proxy có thể sinh `502`, `503` hoặc `504` trước khi ứng dụng xử lý được request. Kiểm tra template lỗi của **proxy/gateway/CDN** để không tiết lộ hostname nội bộ, upstream path hoặc cấu hình chẩn đoán.

### 16.2. WAF chặn request

Một hệ WAF có thể lưu mẫu HTTP request để điều tra. Nếu nó thu thập toàn headers/body, bí mật có thể bị sao chép trước cả khi request đến app. Cần **policy capture, sampling, masking và quyền truy cập** phù hợp.

### 16.3. Database / broker exception

Message từ driver hoặc broker có thể chứa **tên bảng, topic, queue, consumer group hoặc địa chỉ host**. Không forward nguyên thông báo đó ra response public. Sử dụng **internal error classification**, đồng thời chỉ thu thập chi tiết ở nơi có quyền xem.

### 16.4. Log của thư viện bên thứ ba

Một SDK có thể tự bật HTTP request logging khi debug, trong khi ứng dụng đã cấm log token ở code của mình. Cần xem **config và dependency behavior**, đặc biệt khi nâng phiên bản hoặc thay logging handler.

### 16.5. Nhiều tầng trả lỗi có semantics khác nhau

Client timeout có thể không nhận được **bất kỳ HTTP response** nào; proxy timeout có thể trả 504; app exception có thể trả 500; backend chủ động từ chối có thể trả 503. Không suy từ status rằng request **chưa commit hoặc dữ liệu không được ghi**.

### 16.6. Nơi hiển thị lỗi cũng có thể log thêm

Một frontend bắt lỗi rồi gửi `error.message` lên analytics có thể biến thông tin nội bộ từ response thành **bản sao ở dịch vụ phân tích**. Thiết kế cần kiểm tra **cả server, client SDK và công cụ hỗ trợ**.

## 17. Thông báo xác thực và tài nguyên riêng tư

**Authentication errors** có nguy cơ tạo ra thông tin về sự tồn tại tài khoản, phương thức đăng nhập, trạng thái tài khoản và cả credential.

### 17.1. Luồng quên mật khẩu

Ví dụ một message có mục tiêu hạn chế enumeration:

> “Nếu thông tin phù hợp với một tài khoản đủ điều kiện, hướng dẫn tiếp theo sẽ được gửi theo phương thức đã đăng ký.”

Câu chữ chỉ là minh họa. Hành vi cần phù hợp chính sách UX/bảo mật, rate limiting và kênh giao hàng. Trả cùng message nhưng khác status/timing/rate limit cho các trường hợp có thể vẫn lộ thông tin.

### 17.2. Không xác nhận danh sách user qua API khác

Nếu đăng nhập trả message chung nhưng endpoint đăng ký tài khoản lại tiết lộ “Email này đã tồn tại” không giới hạn, threat model vẫn có rủi ro enumeration. Cần xem **tập các endpoint** có thể tiết lộ cùng một thuộc tính.

### 17.3. URL khôi phục và bearer capability

Một liên kết khôi phục chứa token có thể hoạt động như **quyền truy cập tạm thời**. Vì vậy cần:

- Tính khó đoán và hạn dùng theo thiết kế.
- Kiểm soát một lần/thu hồi khi phù hợp.
- Không log token.
- Không đưa token sang analytics hoặc các đích không cần.
- Cân nhắc referrer policy và tài nguyên bên thứ ba trên trang.

Đây là nguyên tắc thiết kế, **không phải hướng dẫn tạo một giao thức token tự chế**. Với xác thực, nên dùng thư viện/framework và tiêu chuẩn đã được kiểm chứng.

### 17.4. Thông báo không được tiết lộ thuộc tính nhạy cảm

Một lỗi “tài khoản này thuộc công ty X và đang bị điều tra” có thể lộ thông tin ngay cả khi không có email/mật khẩu. Nội dung lỗi cần được **review như một phần dữ liệu được phép công bố**.

### 17.5. Lỗi quyền phải được ghi nhưng tránh ID nhạy cảm

Audit có thể cần `actor`, `action`, `resource`, `decision` trong phạm vi kiểm soát; application log thông thường có thể chỉ cần `route`, `decision=DENY`, `request_id`. Không mặc định mỗi log thất bại đều in nguyên user, email và nội dung tài nguyên.

## 18. Dữ liệu thử nghiệm: synthetic, masked, pseudonymized và anonymized

Một hệ thống kiểm thử cần dữ liệu đủ đại diện cho **kiểu, ràng buộc, trạng thái và tình huống biên**. Nhưng dữ liệu càng giống production thì càng dễ mang theo **danh tính và bí mật thật**.

| Kiểu dữ liệu | Cách tạo | Giới hạn cần nhận thức |
|---|---|---|
| **Synthetic (tổng hợp)** | Sinh dữ liệu mới theo quy tắc | Có thể không bao phủ phân phối/edge cases thật |
| **Mock/fixture** | Bộ record giả được thiết kế | Dễ thiếu các tổ hợp phức tạp |
| **Masked** | Che/thay một phần giá trị thật | Phần còn lại có thể xác định được cá nhân |
| **Pseudonymized** | Đổi định danh thành mã liên kết | Có thể tái định danh qua mapping hoặc dữ liệu khác |
| **Anonymized** | Xử lý để giảm/loại khả năng nhận diện theo tiêu chí áp dụng | Khó chứng minh mạnh, cần đánh giá nguy cơ tái định danh |
| **Production clone** | Sao chép dữ liệu thật | Giữ nguyên độ nhạy nếu không có bảo vệ tương đương |

### 18.1. Synthetic data thường là lựa chọn đầu tiên

Đối với unit test, integration test và nhiều dạng kiểm thử schema, có thể tạo:

~~~json
{
  "student_id": "test-student-001",
  "email": "student001@example.test",
  "course_id": "test-course-42",
  "grade": null
}
~~~

`example.test` là miền dành cho ví dụ; những thông tin này là **dữ liệu giả**, không lấy từ người thật. Khi test tính năng gửi email, dùng **mail sink giả/lokal hoặc sandbox đã cấu hình**, không gửi tới người ngoài.

### 18.2. Masking không phải anonymization

Một bản sao chỉ thay:

~~~text
name = "Nguyễn Văn A" → "Học viên 001"
~~~

nhưng giữ **ngày sinh, mã bưu chính, trường học, lớp, địa chỉ và timestamp chi tiết** có thể vẫn cho phép xác định người đó bằng cách kết hợp dữ liệu. Bản sao ấy không nên được tuyên bố “đã hoàn toàn vô danh”.

### 18.3. Tokenization cần quản lý bảng ánh xạ

Nếu tạo `user_id=token-918` từ một ID thật và giữ mapping ở cùng môi trường test, người có quyền xem mapping vẫn có thể nối về người gốc. Cần xem **nơi lưu mapping, khóa, quyền và retention**, không chỉ định dạng token.

### 18.4. Một trường hash ổn định vẫn liên kết được

Hash email giống nhau giữa nhiều bảng cho phép join các hoạt động của cùng một chủ thể. Nếu attacker có danh sách email ứng viên, hash không có khóa trên không gian đoán được có thể bị so sánh. Khi thật sự cần một mã liên kết, hãy đánh giá **HMAC có khóa và scope**, hoặc khả năng chỉ dùng dữ liệu giả.

### 18.5. Data masking có thể phá test logic

Nếu mọi email đều thay thành `x@example.test`, unique constraint có thể bị vi phạm; nếu tất cả timestamp giống nhau, test ordering không còn ý nghĩa. Dữ liệu test phải **giữ quan hệ và invariant cần kiểm tra** mà không mang theo danh tính thật.

### 18.6. Dữ liệu tổng hợp không tự tránh mọi rủi ro

Nếu một generator sao chép nguyên một vài record thật để “giữ tính thực tế” hoặc đào tạo mô hình có khả năng nhớ lại thông tin cá nhân, đầu ra không còn chắc chắn hoàn toàn giả. Cần biết **nguồn dữ liệu của generator**, không chỉ nhãn synthetic.

## 19. Thiết kế dữ liệu test đủ thực tế nhưng không phụ thuộc dữ liệu thật

### 19.1. Test schema và business invariants

Ví dụ nền tảng học tập có:

~~~text
students(id, email)
courses(id, title)
enrollments(student_id, course_id)
submissions(id, student_id, course_id, score)
~~~

Bộ dữ liệu test nên có:

- Student có và không có enrollment.
- Submission chưa chấm và đã chấm.
- Nhiều submission trong cùng course nếu nghiệp vụ cho phép.
- Trường thiếu, kiểu sai, giá trị ranh giới và Unicode.
- Một số trường hợp không có quyền xem bài của người khác.

Đó là **những đặc tính cần test**, không nhất thiết cần hồ sơ thật.

### 19.2. Test dữ liệu nhạy cảm bằng sentinel giả

Có thể sử dụng một chuỗi **canary hoàn toàn giả** trong unit test:

~~~text
TEST_SECRET_DO_NOT_LOG_12345
~~~

Rồi khẳng định giá trị ấy **không xuất hiện trong response/log**. Canary dùng trong test không phải secret sản xuất; nó giúp phát hiện một số đường vô tình echo dữ liệu. Không chứng minh mọi secret thật đều được ngăn nếu còn code path khác.

### 19.3. Synthetic dataset phải giữ ràng buộc

Nếu `enrollments.student_id` có FK tới `students.id`, generator phải tạo ID hợp lệ; nếu `email` unique, generator phải sinh email duy nhất theo schema. Một tập dữ liệu giả **giữ relational shape** thường hữu ích hơn việc sao chép ngẫu nhiên dữ liệu production.

### 19.4. Trường hợp cần tính phân bố dữ liệu

Performance test có thể cần **độ lệch phân phối**: một khóa học có nhiều học viên, nhiều submission trùng thời điểm; một user có nhiều lịch sử. Có thể sinh các thống kê/phân phối **được phê duyệt và không tiết lộ nhóm nhỏ**, thay vì copy từng record thật.

### 19.5. Dữ liệu giả và địa chỉ liên lạc

Dùng namespace giả, mail sink, payment sandbox và số định danh không thuộc người thật. Không gửi test notification/SMS/email tới người ngoài chỉ vì “dữ liệu trông giả”. Nếu tích hợp với nhà cung cấp, dùng **test credentials và test endpoint** theo hướng dẫn của họ.

## 20. Python: sinh bộ dữ liệu thử nghiệm giả, có quan hệ

Ví dụ sinh students, courses và enrollments với **ID, email và quan hệ giả**. Code này chỉ tạo list/dict trong bộ nhớ và không kết nối mạng hay database.

~~~python
import random

def make_fake_learning_data(seed: int = 42):
    rng = random.Random(seed)

    courses = [
        {"id": "course-01", "title": "Khoa học máy tính cơ bản"},
        {"id": "course-02", "title": "Dữ liệu và thuật toán"},
        {"id": "course-03", "title": "Mạng và an toàn thông tin"},
    ]

    students = [
        {
            "id": f"student-{index:03d}",
            "email": f"student{index:03d}@example.test",
            "display_name": f"Học viên thử nghiệm {index:03d}",
        }
        for index in range(1, 21)
    ]

    enrollments = []
    for student in students:
        # Test fixture: mỗi student thuộc 1-3 course.
        count = rng.randint(1, len(courses))
        for course in rng.sample(courses, count):
            enrollments.append({
                "student_id": student["id"],
                "course_id": course["id"],
            })

    return {
        "courses": courses,
        "students": students,
        "enrollments": enrollments,
    }


data = make_fake_learning_data()
student_ids = {s["id"] for s in data["students"]}
course_ids = {c["id"] for c in data["courses"]}

assert len(student_ids) == len(data["students"])
assert all(
    row["student_id"] in student_ids
    and row["course_id"] in course_ids
    for row in data["enrollments"]
)
assert all(
    student["email"].endswith("@example.test")
    for student in data["students"]
)
~~~

### 20.1. Deterministic seed dùng để làm gì?

`random.Random(seed)` giúp tạo dữ liệu **lặp lại giữa các lần test** để dễ tái hiện lỗi. Nó **không phù hợp cho secret, token xác thực hoặc khóa mật mã**; nếu cần tạo credential trong môi trường thật phải dùng cơ chế tạo ngẫu nhiên bảo mật phù hợp.

### 20.2. Không đọc file production

Generator không có đường dẫn tới DB thực, không lấy email thật và chỉ tạo địa chỉ `example.test`. Đây là ví dụ cho cách một test suite có thể **độc lập** với dữ liệu cá nhân.

### 20.3. Thiết kế ca biên ngoài dữ liệu ngẫu nhiên

Không nên chỉ dựa trên random data. Cần tạo **fixtures có mục đích**:

~~~text
empty course
course with unusually many enrollments
student with no permission to another student's submission
submission with boundary-length text
Unicode combining marks and emoji
duplicate id that must fail uniqueness
missing foreign key that must be rejected
~~~

Một bộ dữ liệu tổng hợp tốt gồm cả **đại diện bình thường và ca biên đã định nghĩa trước**.

### 20.4. Khi dữ liệu giả không đủ

Nếu lỗi chỉ tái hiện trên một dạng dữ liệu production hiếm, cần một quá trình **được phê duyệt** để trích xuất **các thuộc tính tối thiểu**, làm sạch/giảm nhạy theo phương pháp được review, thử tái định danh, rồi xây fixture mới. Không gửi raw record của khách qua chat/ticket như bước mặc định.

## 21. Nguy cơ tái định danh: vì sao xóa tên và email chưa đủ?

**Quasi-identifiers** là các thuộc tính riêng lẻ có thể không định danh trực tiếp nhưng khi ghép lại có thể xác định hoặc thu hẹp nhóm người. Ví dụ: lớp học nhỏ, ngày sinh, khu vực, thời điểm hoạt động và lịch sử kết quả.

### 21.1. Bài toán nhóm nhỏ

Giả sử dataset không có email:

| Lớp | Ngày tham gia | Điểm | Ghi chú |
|---|---|---:|---|
| Lớp A, 2 học viên | Ngày 1 | 9,5 | Khóa học đặc thù |
| Lớp A, 2 học viên | Ngày 2 | 3,0 | Khóa học đặc thù |

Nếu thông tin bên ngoài tiết lộ ai vào lớp ngày nào, một người vẫn có thể **suy ra điểm**, dù tên đã bị xóa. Đây là ví dụ định tính.

### 21.2. Linkability qua nhiều dataset

Một user ID giả ổn định trên **log, test dataset và báo cáo** có thể tạo đường liên kết hành vi lâu dài. Khi cần giảm khả năng nối dữ liệu, xem **scope/rotation của định danh, giảm thời gian lưu, aggregation và quyền truy cập**; không mặc định “đã băm ID là hết rủi ro”.

### 21.3. k-anonymity ở mức khái niệm

Trong một định nghĩa phổ biến, **k-anonymity** yêu cầu mỗi tổ hợp thuộc tính quasi-identifier có ít nhất \(k\) bản ghi không thể phân biệt trên những thuộc tính ấy.

Ví dụ với \(k=5\), mỗi nhóm theo các quasi-identifiers đã chọn cần **ít nhất năm record**.

**Giới hạn:** k-anonymity không bảo vệ đầy đủ trước **homogeneity, background knowledge, liên kết dữ liệu ngoài, inference và membership disclosure**. Nó không đồng nghĩa tập dữ liệu đã đạt mọi yêu cầu privacy.

### 21.4. Differential privacy ở mức định hướng

Một số thống kê có thể dùng **differential privacy** với định nghĩa, cơ chế noise và ngân sách riêng tư phù hợp, giúp giới hạn ảnh hưởng của việc một cá nhân có/không có trong dataset đối với kết quả công bố, theo mô hình cụ thể. Đây là **bảo đảm toán học có điều kiện**, không phải “thêm một chút noise là ẩn danh”. Việc thiết kế tham số/budget phải do người có chuyên môn và bối cảnh phù hợp thực hiện.

### 21.5. Privacy review đối với dataset phát hành

Trước khi đưa dữ liệu thật đã biến đổi sang môi trường kém tin cậy hơn, cần hỏi:

- Có trường định danh trực tiếp nào còn không?
- Những quasi-identifiers nào có thể kết hợp?
- Có mapping/token vault được giữ ở đâu?
- Dataset có chứa nhóm quá nhỏ/ngoại lệ dễ nhận diện không?
- Người nhận có nguồn dữ liệu bên ngoài để ghép không?
- Phạm vi sử dụng, retention và quyền truy cập là gì?

Không có một phép `replace(email, "***")` tự trả lời được hết các câu hỏi này.

## 22. Khi thật sự cần sao chép dữ liệu production vào môi trường test

**Mặc định** là dùng synthetic/fixtures. Nếu có một lý do kỹ thuật quan trọng mà dữ liệu giả chưa đáp ứng được, cần **ngoại lệ có kiểm soát**, không tự động sao chép toàn DB.

### 22.1. Trước khi trích xuất

1. Xác định **vấn đề kiểm thử** cần dữ liệu nào.
2. Có **phê duyệt của owner** và đánh giá privacy/security theo chính sách.
3. Tối thiểu hóa số row, số field, thời gian và số người truy cập.
4. Quyết định phương pháp **mask/pseudonymize/anonymize** phù hợp và kiểm tra rủi ro còn lại.
5. Tạo môi trường cô lập, có audit và access control.
6. Quy định **xóa và kiểm chứng xóa** sau khi hoàn thành.

### 22.2. Không phá các bất biến

Nếu dataset được mask mà quan hệ `orders.user_id` và `users.id` không khớp, test không còn hữu ích. Phải bảo toàn **foreign keys, uniqueness, trạng thái và mối quan hệ logic cần kiểm thử**, đồng thời không giữ định danh thật nếu không cần.

### 22.3. Cô lập network và credentials

Một staging job dùng dữ liệu thật đã biến đổi không nên có quyền gửi email/SMS/thanh toán đến người thật hoặc kết nối production bằng credential chung. Dùng **sandbox provider, mail sink, mock side effects và test identity riêng**.

### 22.4. Cẩn trọng với bản dump thô

Trong một số quy trình, dữ liệu có thể được export thành file trước khi mask. File trung gian **vẫn chứa dữ liệu thật**, cần kiểm soát quyền, mã hóa, lưu trữ tạm, log và xóa theo policy. An toàn không chỉ đo ở **dataset cuối**, mà cả đường chuyển đổi.

### 22.5. Hạn chế “tải production DB về máy cá nhân”

Máy cá nhân có thể sync cloud, phần mềm backup, crash dump, quyền chia sẻ và quản lý thiết bị khác production. Nếu buộc phải xử lý dữ liệu nhạy cảm, cần môi trường được phê duyệt đáp ứng mức bảo vệ tương ứng; không giả định laptop dev là nơi thích hợp.

### 22.6. Dữ liệu test có vòng đời

~~~text
Phê duyệt
  → Trích xuất tối thiểu
  → Chuyển đổi/kiểm chứng
  → Dùng trong môi trường cô lập
  → Ghi nhận kết quả
  → Xóa/hết hạn dữ liệu và bản sao
  → Xác minh trạng thái
~~~

Lưu “test dataset” vô hạn trong bucket không owner là một **rủi ro tồn đọng**, kể cả khi ban đầu trích xuất được phép.

## 23. CI/CD và test artifacts: đường rò rỉ thường bị bỏ quên

Pipeline kiểm thử không chỉ chạy chương trình; nó có thể tạo **stdout, stderr, HTML reports, JSON reports, screenshots, video, browser traces, core dumps, cache và upload artifacts**.

### 23.1. Một luồng dữ liệu trong CI

~~~text
Test runner
   ├── console log
   ├── junit.xml / HTML report
   ├── screenshot-on-failure.png
   ├── browser trace archive
   ├── coverage and profiler output
   ├── build cache
   └── artifact upload / notification
             |
             v
         CI storage
             |
             +--> link trong ticket/chat
             +--> người có quyền tải artifact
             +--> bản sao theo retention
~~~

Nếu test sử dụng tài khoản hoặc dữ liệu thật, một screenshot trang hồ sơ, HAR file chứa header hoặc HTML report in assertion values có thể **tiết lộ thông tin không kém raw log**.

### 23.2. Assertion message

Phản ví dụ:

~~~python
# PHẢN VÍ DỤ: assertion có thể in credential khi fail.
assert actual_token == expected_token, (
    f"actual={actual_token}, expected={expected_token}"
)
~~~

Thay bằng kiểm tra kết quả và mã lỗi **không kèm giá trị secret**, hoặc dùng test fixture giả có phạm vi bảo vệ phù hợp:

~~~python
# Chỉ thông báo hợp đồng bị sai, không in credential.
assert actual_token == expected_token, "Token mismatch in authentication fixture"
~~~

**Lưu ý:** một test framework vẫn có thể tự hiển thị biến hoặc diff nếu cấu hình assertion introspection. Cần kiểm tra **reporter, verbosity, plugin và artifact thực tế**, không chỉ sửa một dòng message.

### 23.3. Browser screenshot và video

Test E2E có thể chụp màn hình khi lỗi. Nếu trang có **PII, OTP, session link hoặc dữ liệu tài chính**, screenshot là bản sao nhạy cảm. Nên dùng **tài khoản/dataset giả**, cấu hình masking phù hợp và kiểm soát artifact upload/access/retention.

### 23.4. HAR và network trace

Network recording có thể chứa URL, headers, cookies, request/response bodies và thông tin phiên. Chỉ thu thập khi cần, lọc dữ liệu nhạy cảm theo cơ chế công cụ, quản lý quyền và xóa khi hết mục đích.

### 23.5. Build logs và secret store

Không in toàn bộ biến môi trường, command arguments hoặc file cấu hình chứa secret. Cần xem secret masking của hệ CI **có giới hạn nào**: giá trị được biến đổi (base64, cắt chuỗi, format khác) có thể không còn khớp mẫu masking.

### 23.6. Test failure notification

Một bot gửi “full error details” vào nhóm chat rộng có thể trở thành đường chuyển dữ liệu nhạy cảm từ CI sang nơi retention và quyền khác. Nên gửi **status, job ID và link tới artifact có kiểm soát**, không paste raw payload.

### 23.7. Quyền workflow từ pull request ngoài

Code đến từ contributor không tin cậy có thể chạy trong CI nếu cấu hình cho phép. Không cấp **production secrets hoặc quyền artifact nhạy cảm** cho workflow chạy mã không đáng tin. Chi tiết cơ chế khác nhau giữa nhà cung cấp CI; cần xem policy cụ thể và review trước khi triển khai.

### 23.8. Bản cache và workspace tồn tại sau job

Job kết thúc không chứng minh tệp tạm, output hay cache đã biến mất khỏi hạ tầng. Quy định **dọn workspace, artifact retention, quyền trên runner và secret lifecycle** theo mức độ nhạy của dữ liệu xử lý.

## 24. Logs, screenshots, tickets và hội thoại hỗ trợ đều là dữ liệu

Trong quá trình hỗ trợ lỗi, một người có thể sao chép:

~~~text
Exception report → Ticket → Chat → Email → Wiki
~~~

Mỗi bước tăng **số bản sao và đối tượng có quyền xem**.

### 24.1. Mẫu báo lỗi an toàn

Một báo cáo hữu ích có thể gồm:

~~~text
Affected component: grading-service
Error code: DATABASE_UNAVAILABLE
Observed time (UTC): 2026-11-29T09:00:00Z
Request ID: 47f08b8b-2a7c-42ec-b2b7-1a8a58dcbfe2
Expected: submission persisted and acknowledged
Actual: request returned 503
Impact: approximately 20 affected attempts (estimated)
Sensitive data: not attached
~~~

Đây là ví dụ giả định, không phải báo cáo sự cố thực. Có thể bổ sung link tới hệ log được phân quyền thay vì sao chép raw logs.

### 24.2. Không paste secret vào chat để “debug nhanh”

Nếu cần hỗ trợ một token không hoạt động, dùng **request ID, loại token, thời điểm phát hành, scope và trạng thái được phép công bố**. Không gửi toàn bearer token hoặc private key qua kênh hỗ trợ thông thường.

### 24.3. Trường hợp đã gửi nhầm

Đừng giả định **xóa tin nhắn** khỏi một UI sẽ xóa mọi bản sao, notification, export hoặc backup. Hành động an toàn theo policy có thể gồm **thu hồi credential, kiểm tra phạm vi người xem, lưu bằng chứng tối thiểu và xử lý yêu cầu xóa/kiểm soát bản sao**.

### 24.4. Redaction của ảnh khác của văn bản

Một ảnh chụp đã che bằng **hình chữ nhật mờ hoặc lớp vẽ chưa rasterize** có thể vẫn giữ dữ liệu gốc trong layer/metadata tùy định dạng và công cụ. Dùng quy trình redaction thật sự, kiểm tra file xuất cuối và metadata trước khi chia sẻ.

### 24.5. Công cụ AI/analytics cũng là đích xử lý

Khi cung cấp log, stack trace, ảnh chụp hoặc dữ liệu test cho dịch vụ bên ngoài, cần xem chính sách, quyền truy cập, phân loại dữ liệu và yêu cầu tổ chức. **Việc một công cụ giúp phân tích nhanh không tự cho phép đưa PII/secret vào đó**.

## 25. Kiểm thử bảo vệ log và error response

An toàn không nên phụ thuộc duy nhất vào lời nhắc trong code review; có thể viết **test cho những điều không được xuất hiện**.

### 25.1. Negative tests

Tạo secret canary giả và kiểm tra:

- Response JSON không có chuỗi canary.
- Log của request không có canary.
- Error reporter/test artifact không chứa canary theo phạm vi có thể kiểm.
- Route logging không dùng query string chứa canary.
- Framework error handler không in stack trace khi production mode.

### 25.2. Ví dụ Python dùng `unittest`

Giả sử ta dùng `log_http_event` ở mục 8, có thể test một đường ghi cơ bản:

~~~python
import io
import logging
import unittest


class SafeLoggingTests(unittest.TestCase):
    def test_log_does_not_include_fake_password(self):
        stream = io.StringIO()
        logger = logging.getLogger("safe-logging-test")
        logger.setLevel(logging.INFO)
        logger.propagate = False
        handler = logging.StreamHandler(stream)
        logger.addHandler(handler)

        fake_password = "TEST_SECRET_DO_NOT_LOG_12345"
        try:
            # Không truyền password vào API log được kiểm soát.
            log_http_event(
                logger,
                event="http_request_failed",
                request_id="2f159927-d953-4bdc-95b6-bd0bb40c317f",
                route="/login",
                status=400,
                duration_ms=20,
                error_code="VALIDATION_FAILED",
            )
            rendered_log = stream.getvalue()
            self.assertNotIn(fake_password, rendered_log)
            self.assertIn('"error_code": "VALIDATION_FAILED"', rendered_log)
        finally:
            logger.removeHandler(handler)
            handler.close()


if __name__ == "__main__":
    unittest.main()
~~~

### 25.3. Giới hạn của ví dụ kiểm thử

Test trên chỉ chứng minh **một lần gọi cụ thể** không in canary. Nó **không chứng minh** toàn bộ hệ thống an toàn vì canary không đi qua request body thực, proxy, SDK hay collector. Trong bộ test thực, cần đưa canary qua **đường dữ liệu thực đang được kiểm thử** và quan sát mọi đích có thể phát sinh bản sao.

### 25.4. Test lỗi với thông báo exception chứa secret

Một test mạnh hơn cần tạo exception **giả** có message chứa secret canary, đưa qua handler, rồi xác nhận:

~~~text
Client body:
  code = INTERNAL_ERROR
  request_id = ... 
  không chứa TEST_SECRET_DO_NOT_LOG_12345

Application logs:
  sự kiện và mã lỗi phù hợp
  không chứa raw exception string
~~~

Không đưa exception thật chứa password production vào test chỉ để xác minh masking.

### 25.5. Kiểm tra trường hợp khác tên

Test các tên `password`, `passwd`, `access_token`, `authorization`, `cookie`, custom headers và field lồng nhau. Nhưng không kết luận một denylist đã đủ; test cần bảo vệ **schema allowlist** và những call sites có quyền log.

### 25.6. Static analysis và review

Một bộ quy tắc có thể cảnh báo:

~~~text
logger.debug(request.body)
logger.info(headers)
logger.exception("params=%s", params)
return {"error": str(exception)}
print(os.environ)
~~~

Đây là **dấu hiệu cần review**, không phải mọi biểu thức gần giống đều chắc chắn là lỗi; kết quả scan cần ngữ cảnh. Tìm các **đường tạo bản sao** trong code review và cấu hình observability.

### 25.7. Test không thay thế data inventory

Kể cả test mới đều PASS, bản log cũ chứa secret có thể vẫn tồn tại trong storage/export. Phải kết hợp **ngăn phát sinh, phát hiện và xử lý dữ liệu đã lưu**.

## 26. Tiêu chí giám sát, đánh giá và thay đổi chính sách

Không nên dùng một con số như “số token lộ bằng 0” làm bằng chứng duy nhất. **Không phát hiện** có thể là do công cụ không quan sát đúng đích.

### 26.1. Chỉ số phòng ngừa

| Chỉ số/kiểm tra | Giá trị của nó |
|---|---|
| Tỷ lệ log events theo schema allowlist | Giảm khả năng thêm raw field tùy ý |
| Số middleware/SDK capture body/headers | Kiểm soát nguồn tạo bản sao |
| Tỷ lệ CI tests dùng synthetic fixtures | Giảm phụ thuộc dữ liệu thật |
| Số exception handlers trả raw error | Phát hiện kiểu trả lỗi nguy hiểm |
| Tỷ lệ test artifacts có owner/retention | Kiểm soát vòng đời dữ liệu |
| Số quyền xem log được review | Hạn chế người có thể đọc |
| Tình trạng xóa/bảo vệ export | Giảm bản sao ngoài inventory |

Các chỉ số cần có **định nghĩa và công cụ đo cụ thể**, không tự động thành sự thật chỉ vì chúng xuất hiện trong dashboard.

### 26.2. Chỉ số phát hiện

- Số cảnh báo có giá trị khi phát hiện secret canary giả trong một pipeline thử nghiệm.
- Số vi phạm schema logging được ghi nhận.
- Tỷ lệ lỗi HTTP 5xx theo route template, không theo raw URL.
- Số lần xuất dữ liệu hoặc truy cập log bất thường theo ngưỡng đã định.
- Tình trạng test artifact public hoặc hết retention theo quy trình.

### 26.3. Điều gì không nên đo công khai?

Một metric với label email/ID cá nhân không phù hợp có thể tạo chính vấn đề nó định đo. Ghi số lượng và nhóm có kiểm soát; dữ liệu điều tra chi tiết cần kênh riêng với quyền phù hợp.

### 26.4. Mỗi thay đổi công cụ cần review

Khi thêm error reporter, thay reverse proxy, nâng framework hoặc cài observability agent, cần kiểm tra:

1. Công cụ mặc định thu thập những gì?
2. Có tự capture headers/body/locals không?
3. Data được chuyển tới đâu?
4. Ai có quyền xem/xuất?
5. Retention/backup thế nào?
6. Có test canary và chính sách chặn field không?

Một thay đổi không đụng logic nghiệp vụ vẫn có thể làm **thay đổi dòng dữ liệu nhạy cảm**.

## 27. Runbook khi phát hiện credential/PII đã xuất hiện trong log

Một sự cố rò rỉ cần ứng phó theo **mức dữ liệu, người có quyền, đường sao chép, thời gian và bằng chứng thực tế**. Quy trình dưới đây là khung phòng vệ khái quát; việc thông báo bên ngoài và xử lý nghĩa vụ pháp lý phải theo chính sách, đội có thẩm quyền và quy định áp dụng.

### 27.1. Bước 1 — Xác nhận sự cố và phạm vi

- Loại thông tin: credential, token, PII, dữ liệu nội bộ hay chỉ metadata?
- Log nào, service nào, từ lúc nào, bao nhiêu bản ghi?
- Đã đi tới collector, SaaS, export, ticket, backup chưa?
- Ai có thể truy cập? Có bằng chứng truy cập bất thường không?
- Có thể còn code path tiếp tục phát sinh không?

Không paste thêm **raw secret** vào ticket điều tra. Ghi **ID sự cố, loại dữ liệu và tham chiếu có kiểm soát**.

### 27.2. Bước 2 — Chặn phát sinh mới

Tắt/đổi nguồn logging nguy hiểm theo quy trình được phê duyệt; deploy bản vá hoặc cấu hình lọc đã test. Nếu không sửa ngay, có thể tạm thời giảm capture theo policy, nhưng **không coi việc xóa màn hình log là đã xử lý nguồn rò rỉ**.

### 27.3. Bước 3 — Xử lý credential theo quyền thực tế

Nếu access token hoặc API key đã lộ, cần xem **nó còn hiệu lực không, scope, TTL, quyền trao, nơi dùng, cách thu hồi và tác động khi rotate**. Việc **revoke/rotate** có thể cần phối hợp để tránh làm dịch vụ gián đoạn; nhưng trì hoãn vô hạn cũng kéo dài exposure.

Không suy rằng token hết hạn thì dữ liệu log chưa bao giờ bị truy cập, cũng không giả định mọi credential đều tự có cơ chế thu hồi tức thì.

### 27.4. Bước 4 — Điều tra và bảo toàn bằng chứng tối thiểu

Ghi timeline, cấu hình, request IDs và bằng chứng truy cập trong kho **được phân quyền, có retention rõ**. Tránh sao chép thêm hàng loạt dữ liệu nhạy cảm chỉ để điều tra. Có thể cần team bảo mật/forensics theo mức độ sự cố.

### 27.5. Bước 5 — Kiểm soát bản sao đã tạo

Liệt kê:

~~~text
Application log
  → collector
  → dashboard
  → export
  → ticket/email/chat
  → backup / archive
~~~

Theo quy trình, cần xóa/giới hạn quyền/retention ở những nơi được phép xử lý, đồng thời lưu **bằng chứng cần thiết** cho điều tra hoặc nghĩa vụ. Không hứa xóa tức thì khỏi mọi bản backup bất biến nếu nền tảng không hỗ trợ.

### 27.6. Bước 6 — Đánh giá ảnh hưởng tới người dùng và nghiệp vụ

Xác định dữ liệu nào đã bị lộ, số người có thể bị ảnh hưởng, quyền đã được sử dụng hay chưa, tác động tới **bí mật, toàn vẹn và khả dụng**. Phân biệt **có nguy cơ bị truy cập** với **đã có bằng chứng bị truy cập**, không khẳng định quá mức.

### 27.7. Bước 7 — Khôi phục, xác minh và cải tiến

- Xác nhận log/error response mới không còn secret.
- Chạy test canary/contract qua các tầng.
- Xem quyền của log store và artifact.
- Rà soát nguyên nhân gốc.
- Bổ sung policy, kiểm thử CI và hướng dẫn code review.
- Theo dõi khả năng tái diễn qua metric và audit.

### 27.8. Mẫu báo cáo sự cố

~~~text
Incident ID: SEC-EXAMPLE-01
Asset: authentication credentials and log store
Detected: 2026-11-29T09:00:00Z (ví dụ)
Data class: access token
Entry point: request header captured by debug middleware
Destinations: application log, collector (cần kiểm chứng)
Exposure window: under investigation
Confirmed misuse: unknown / no conclusion yet
Containment: debug capture disabled
Credential action: revocation/rotation planned by owner
Evidence: restricted internal reference
Validation: secret-canary regression test pending
Owner: incident responder + service owner
~~~

Mẫu này không phải một sự cố thật. Giá trị **unknown** là trạng thái đánh giá cần điều tra, không nên tự thay bằng “không có”.

## 28. Case study: nền tảng học tập gặp lỗi đăng nhập và chấm điểm

**Tình huống giả định:** một nền tảng có 50.000 học viên, nhiều service và hệ theo dõi lỗi. Lập trình viên xử lý sự cố đăng nhập bằng cách bật debug:

~~~python
# PHẢN VÍ DỤ để thảo luận:
logger.debug("login payload=%r", login_payload)
~~~

Đồng thời, trang chấm điểm khi lỗi DB trả `str(exception)` cho frontend. CI dùng bản sao production của bảng `submissions` để test một phép tính điểm khó.

### 28.1. Xác định tài sản

| Tài sản | Nhu cầu bảo vệ |
|---|---|
| Credential/phiên đăng nhập | Bí mật rất cao, thu hồi khi lộ |
| Bài nộp và câu trả lời | Chỉ người được phép xem |
| Điểm số | Toàn vẹn cao, không cho thay ngoài quy tắc |
| Error monitoring | Không trở thành nơi lộ credential/PII |
| Test dataset | Không làm phát tán thông tin học viên |
| API chấm điểm | Khả dụng và phản hồi lỗi đúng |

### 28.2. Bản sao được tạo ở đâu?

1. `login_payload` chứa password có thể vào **application logs và collector**.
2. Lỗi DB có thể lộ **schema, câu SQL hoặc metadata** qua error response.
3. Test copy chứa bài nộp thật có thể vào **CI runner, report, artifact và máy dev**.

Ba đường rò rỉ không được giải quyết bằng **một thao tác đổi mật khẩu** đơn thuần.

### 28.3. Thiết kế lại luồng đăng nhập

~~~text
Login request
    |
    v
Validate format / rate limit
    |
    v
Authentication theo thư viện/chính sách đáng tin
    |
    +--> Safe event: login_failed + request_id + reason_category
    |
    v
Public response: thông báo phù hợp, không echo password
~~~

Không log credential; nội dung response và lý do phân loại cần xét nguy cơ enumeration. Khi đã có token lộ trong log, thực hiện incident workflow.

### 28.4. Thiết kế lại luồng chấm điểm

Nếu DB lỗi, frontend nhận `error_code=GRADING_TEMPORARILY_UNAVAILABLE` và `request_id`; hệ nội bộ có event đã phân loại để điều tra. Không hiển thị stack trace cho học viên. Nếu trạng thái commit chưa rõ, client dùng **submission ID/idempotency** để tra cứu, không tự cho rằng bài chưa được nộp.

### 28.5. Thiết kế lại dữ liệu CI

- Dùng synthetic submissions bảo toàn `student_id`–`course_id`–`submission_id`.
- Tạo fixture có edge cases điểm số, Unicode, submit đồng thời.
- Chỉ khi synthetic chưa đáp ứng và có phê duyệt mới xét trích xuất dữ liệu thật với phương pháp bảo vệ phù hợp.
- Không cho test gửi email/SMS tới học viên thật.
- Giới hạn artifact, screenshot và report.

### 28.6. Tiêu chí hoàn thành

Một bản sửa được coi đạt khi:

1. Không còn đường log raw credential được biết.
2. Tất cả error response công khai theo hợp đồng.
3. CI tests không phụ thuộc bản copy production không được phê duyệt.
4. Đã xem các bản log/test artifact cũ và xử lý theo incident plan.
5. Có regression tests và owner xác nhận kết quả.

Không kết luận “đã hết rò rỉ” chỉ vì **một request test không còn in token**.

## 29. Checklist thiết kế một hệ thống không tự làm rò rỉ dữ liệu

Một quy trình triển khai nên đánh giá theo từng điểm phát sinh, thay vì chỉ kiểm tra response ở tầng API.

### 29.1. Trước khi viết code

- [ ] Phân loại dữ liệu sẽ đi qua request, DB, cache và log.
- [ ] Xác định **mục tiêu debug/audit** và những trường thực sự cần thu.
- [ ] Có danh sách **secrets và PII** cần bảo vệ, bao gồm custom fields.
- [ ] Xác định owner của log store, error reporter, CI artifacts và dataset test.
- [ ] Có hợp đồng **public error codes/messages**.
- [ ] Xác định trust boundaries và hệ thống bên thứ ba nhận telemetry.

### 29.2. Khi viết code

- [ ] Structured logs theo **allowlist**, không log request object/raw body.
- [ ] Log `route template`, không dùng raw URL/query nếu chứa dữ liệu người dùng.
- [ ] Không log `Authorization`, `Cookie`, password, OTP, private key.
- [ ] Không gửi `str(exception)`/traceback ra response.
- [ ] Không dùng debug page với nội dung nội bộ ở production.
- [ ] Không dùng raw user input làm field name, log line hay trace label không kiểm soát.
- [ ] Có request ID được tạo/kiểm soát theo ranh giới tin cậy.
- [ ] Authorization và validation vẫn được thực thi trong lỗi/exception paths.

### 29.3. Khi cấu hình hạ tầng

- [ ] Proxy/CDN/WAF không tự log headers/body nhạy cảm theo mặc định.
- [ ] APM/error reporting không thu local variables/PII ngoài nhu cầu được duyệt.
- [ ] Log storage có quyền, mã hóa, retention và audit.
- [ ] CI runner/test artifact có quyền và thời hạn lưu cụ thể.
- [ ] Production secrets không được cấp cho code/job không tin cậy.
- [ ] Không copy raw production DB sang staging/laptop khi thiếu phê duyệt.

### 29.4. Khi test

- [ ] Dùng fixtures/synthetic data làm lựa chọn đầu tiên.
- [ ] Có fake-secret canary regression tests qua đường dữ liệu thực.
- [ ] Kiểm tra response không chứa traceback, SQL, DSN hay input secret.
- [ ] Kiểm tra report, screenshot, video, HAR và stdout khi test thất bại.
- [ ] Kiểm tra framework/SDK sau khi nâng cấp.
- [ ] Test quyền truy cập dữ liệu của người khác trên các lỗi 403/404.
- [ ] Test logging dưới tải để tránh gây disk/collector exhaustion.

### 29.5. Khi vận hành và xử lý sự cố

- [ ] Có kênh báo cáo lỗi với request ID mà không yêu cầu user cung cấp password.
- [ ] Có quy trình thu hồi/rotate credential bị lộ.
- [ ] Có inventory các nơi log được sao chép.
- [ ] Có nhân sự và quyền ứng cứu rõ ràng.
- [ ] Có cơ chế xóa/hạn chế truy cập bản sao theo policy.
- [ ] Có post-incident review và hành động phòng ngừa tái diễn.

## 30. Các ngộ nhận nguy hiểm

| Ngộ nhận | Vì sao sai | Cách làm đúng |
|---|---|---|
| “Log nội bộ không cần bảo vệ.” | Nhân viên, service, SaaS và export có phạm vi quyền khác nhau | Xem log là data store |
| “HTTPS ngăn server ghi token vào log.” | TLS chỉ bảo vệ đường truyền/hop | Không log token ngay tại endpoint |
| “Chỉ password mới là secret.” | Cookie, API key, OTP và private key cũng trao quyền | Kiểm kê các loại credential |
| “Đổi log level sang DEBUG là an toàn.” | DEBUG vẫn có thể được ghi/chuyển | Data minimization ở mọi level |
| “Chỉ cần blacklist password.” | Secret có tên khác, nested/custom fields | Schema allowlist |
| “Masking bốn chữ số cuối là vô danh.” | Phần còn lại vẫn có thể liên kết | Đánh giá risk tái định danh |
| “Hash email là hết nhạy cảm.” | Có thể đoán từ dictionary và join dữ liệu | Threat model và mục đích |
| “HMAC đồng nghĩa không thể liên kết.” | HMAC ổn định cùng key vẫn nối được | Scope/retention/rotation |
| “Mã hóa log thì được log mọi thứ.” | Người có quyền giải mã vẫn xem được | Omit secret không cần |
| “Sampling 1% đảm bảo không có leak.” | 1% vẫn có thể chứa secret | Chặn phát sinh trước |
| “Request ID là credential.” | Mục đích chỉ là tương quan | Không dùng ID để cấp quyền |
| “Raw URL luôn an toàn vì đã dùng HTTPS.” | URL được ghi ở server/proxy/history | Route template và tránh secret trong query |
| “Stack trace chỉ có tên hàm.” | Có thể chứa message, locals, SQL | Kiểm tra framework/reporting |
| “Trả `str(exc)` giúp client tự sửa.” | Có thể lộ thông tin nội bộ | Public error code + safe message |
| “Lỗi 500 phải kèm SQL để debug.” | SQL và params có thể nhạy cảm | Kênh chẩn đoán có quyền |
| “Tất cả lỗi trả 200 dễ xử lý hơn.” | Làm sai semantics/monitoring | HTTP status và contract đúng |
| “Thông báo giống nhau loại hết enumeration.” | Timing/status/endpoint khác có thể rò | Threat model cho cả luồng |
| “Mã OTP đã sai thì log được.” | Có thể còn giá trị/đem liên kết | Không log mã xác thực |
| “Lỗi proxy không liên quan app.” | Proxy có thể tạo response/ghi headers | Kiểm tra từng hop |
| “Data warehouse/test không cần như production.” | Dữ liệu thật vẫn nhạy cảm | Cùng cấp bảo vệ phù hợp |
| “Xóa name/email đủ anonymization.” | Quasi-identifiers có thể tái định danh | Review linkage risk |
| “Tokenization xóa hết nguy cơ.” | Mapping/vault có thể nối lại | Bảo vệ bảng ánh xạ |
| “Synthetic data chắc chắn không có dữ liệu thật.” | Phụ thuộc nguồn generator | Kiểm soát và review nguồn |
| “Dùng production data giúp mọi test đúng hơn.” | Có thể không phủ edge cases và tạo leak | Synthetic fixtures theo invariant |
| “Tất cả email test đều giả là không sao.” | Có thể trùng địa chỉ thật và gửi đi | Reserved domains và mail sink |
| “Test fail chỉ tạo text log.” | Screenshots/HAR/video có thể chứa PII | Kiểm kê artifacts |
| “CI sẽ tự mask mọi dạng secret.” | Masking có giới hạn, dữ liệu biến dạng khó nhận | Không in secrets, test thực |
| “Artifact tự biến mất khi job xong.” | Lưu trữ, cache, backup còn | Retention và cleanup |
| “Xóa một tin nhắn là xóa mọi bản sao.” | Export/notification/backup có thể còn | Incident scope và xử lý bản sao |
| “Logger an toàn là toàn ứng dụng an toàn.” | SDK/proxy/collector vẫn có thể ghi | Kiểm soát toàn pipeline |
| “Test không thấy secret nghĩa không có leak.” | Test có thể bỏ qua code path | Coverage, monitoring và inventory |
| “Thu hồi token là đã xử lý mọi vụ lộ.” | Dữ liệu cá nhân đã lộ và bản sao vẫn còn | Điều tra impact, privacy, bản sao |
| “Backup không chứa log nhạy cảm.” | Log export có thể được sao lưu | Inventory retention |
| “Thông tin lỗi càng ít càng tốt.” | Client vẫn cần mã lỗi/hướng xử lý | Chia public/private diagnostics |
| “Một lần triển khai đã vá thì sự cố kết thúc.” | Secret cũ có thể vẫn có hiệu lực | Rotate/revoke, xử lý data đã lưu |
| “Một công cụ cảnh báo 0 rò rỉ chứng minh an toàn.” | Detection có điểm mù | Đa lớp test + kiểm tra policy |

## 31. Bài tập vận dụng

Đọc tình huống, xác định **tài sản, dữ liệu nhạy cảm, đường rò rỉ, biện pháp ngăn ngừa và điều kiện xác minh**. Các tài khoản, dữ liệu và hệ thống nêu trong bài là **giả định**, không phải môi trường thật. Không thử nghiệm bằng secret hoặc dữ liệu khách hàng thật.

**Bài 1 — CIA.** Một error response trả địa chỉ email và token phiên của user B cho user A. Thuộc tính CIA nào bị vi phạm trực tiếp? Có thể có hệ quả về hai thuộc tính còn lại không?

**Bài 2 — Dữ liệu nhạy cảm.** Trong số password, access token, request ID ngẫu nhiên, route template, private key, email cá nhân và status code, những loại nào cần xem là secret/PII hoặc cần phân loại trước khi ghi log?

**Bài 3 — Credential trong headers.** Vì sao `logger.info(headers)` có thể nguy hiểm ngay cả khi code không hề gọi một biến tên `password`?

**Bài 4 — Nơi ghi log.** Một `Authorization` token bị ghi ở reverse proxy trước khi app chạy. Sửa logger trong application có xóa được đường leak này không?

**Bài 5 — Allowlist.** Nêu ba ưu điểm của structured log với `request_id, route_template, status, duration_ms` so với log toàn bộ request object.

**Bài 6 — Log level.** Đưa thông tin nhạy cảm từ `INFO` sang `DEBUG` có loại bỏ nguy cơ rò rỉ không? Vì sao?

**Bài 7 — Query string.** Tại sao token nằm trong `/reset?token=...` có thể xuất hiện ở log hoặc lịch sử dù URL dùng HTTPS?

**Bài 8 — URL template.** Vì sao dùng `/students/{id}/submissions` trong metric/log thường hợp lý hơn `/students/lan@example.test/submissions`?

**Bài 9 — Throwable.** Vì sao ghi thẳng `str(exc)` hoặc `repr(exc)` có thể rò rỉ hơn một event code được chọn trước?

**Bài 10 — Metric cardinality.** Vì sao không nên thêm email của user làm label cho `http_requests_total`?

**Bài 11 — Trace context.** Có thể dùng `trace_id` làm token xác thực để xem dữ liệu của user không? Vì sao?

**Bài 12 — Quyền log store.** Ai cũng có quyền đọc log nhưng database chỉ owner service đọc được. Vì sao đây là một lỗi thiết kế nếu log chứa nhiều dữ liệu lấy từ database?

**Bài 13 — Retention.** Vì sao xóa raw log sau 7 ngày không đủ để kết luận dữ liệu đã hết tồn tại nếu nó từng được export sang ticket và backup?

**Bài 14 — Masking.** `phone=******1234` có luôn là dữ liệu vô danh không? Nêu cách còn có thể liên kết.

**Bài 15 — Hash.** Vì sao `SHA256(email)` không tự bảo đảm email đã được ẩn danh trước người có danh sách email ứng viên?

**Bài 16 — Sampling.** Trong 10.000 log event, 1% được giữ. Nếu tất cả đều chứa token, số event có thể vẫn chứa token theo tỷ lệ lý tưởng là bao nhiêu? Sampling có giải quyết rủi ro không?

**Bài 17 — Public error.** Một API trả JSON gồm `code=INTERNAL_ERROR`, `message` chung và `request_id`. Khi nào vẫn cần kênh log nội bộ và nó nên chứa gì?

**Bài 18 — Raw exception response.** Một DB driver ném lỗi chứa SQL parameters và hostname. Vì sao `return {"error": str(exc)}` không phù hợp?

**Bài 19 — HTTP semantics.** Phân biệt `401`, `403`, `404` ở mức khái quát; vì sao API private đôi khi chủ động không tiết lộ sự tồn tại tài nguyên?

**Bài 20 — User enumeration.** Trang đăng nhập trả “user tồn tại, mật khẩu sai” hoặc “user không tồn tại”. Thông tin nào có thể bị lộ?

**Bài 21 — Kênh thời gian.** Nếu hai trường hợp đăng nhập trả cùng message nhưng có độ trễ rất khác và ổn định, đã loại hết enumeration chưa?

**Bài 22 — Debug mode.** Vì sao bật chế độ lỗi chi tiết trên production là nguy cơ, dù có yêu cầu HTTPS?

**Bài 23 — SDK.** Application logger đã dùng allowlist, nhưng APM SDK mới tự thu toàn bộ request body. Vì sao kết luận “logging an toàn” là thiếu?

**Bài 24 — Synthetic.** Dùng record `student001@example.test` và `course-01` được tạo bằng mã test khác thế nào với copy production database?

**Bài 25 — Pseudonymization.** Một bảng thay tên thật bằng token nhưng giữ bảng mapping ID ở cùng môi trường test. Có thể tuyên bố không thể tái định danh không?

**Bài 26 — Quasi-identifiers.** Dataset đã xóa email nhưng còn lớp học chỉ có hai học viên, ngày thi và điểm. Vì sao vẫn cần đánh giá nguy cơ tái định danh?

**Bài 27 — k-anonymity.** Theo mô hình khái niệm, `k=5` yêu cầu điều gì cho các nhóm quasi-identifier? Có bảo đảm chống mọi suy luận không?

**Bài 28 — Random seed.** Dùng `random.Random(42)` để sinh fixture lặp lại có phù hợp không? Có được dùng nó để tạo token đăng nhập thật không?

**Bài 29 — Foreign keys.** Vì sao fake dataset cần giữ `enrollments.student_id` tồn tại trong `students.id`?

**Bài 30 — Production copy.** Nếu không thể tái hiện lỗi bằng synthetic data, cần những bước gì trước khi sao chép một phần dữ liệu thật?

**Bài 31 — CI artifact.** Một test đăng nhập fail và report tự hiển thị biến chứa mật khẩu giả nhưng có cấu trúc giống production. Cần kiểm tra và phòng ngừa những nơi nào ngoài source code?

**Bài 32 — Screenshot/HAR.** Vì sao một ảnh lỗi hoặc HAR file từ test E2E cũng có thể mang thông tin nhạy cảm dù test report chỉ có “FAILED”?

**Bài 33 — Test canary.** Đặt chuỗi `TEST_SECRET_DO_NOT_LOG_12345` vào request test và xác nhận không thấy trong response/log giúp chứng minh điều gì, và không chứng minh được điều gì?

**Bài 34 — Negative test.** Nêu cách tạo test khi exception giả có message chứa canary mà public API không được echo.

**Bài 35 — Sự cố thực tế.** Phát hiện token thật đã nằm trong application log và error monitoring. Nêu thứ tự xử lý phòng vệ phù hợp ở mức khái quát.

**Bài 36 — Xóa log.** Vì sao xóa log chứa token trên một dashboard không thay thế việc thu hồi token nếu nó còn hiệu lực?

**Bài 37 — Log injection.** Một chuỗi header do client chọn chứa ký tự xuống dòng. Vì sao log text nối chuỗi không escape có thể làm sai bằng chứng/số dòng sự kiện?

**Bài 38 — Request ID.** Vì sao `request_id` được server tạo và định dạng đúng vẫn không được dùng làm quyền truy cập dữ liệu?

**Bài 39 — Tính chi phí.** Hệ nhận 500 request/giây và ghi một log event 2 KB mỗi request. Bỏ qua overhead, trung bình số dữ liệu log trong một phút là bao nhiêu MB nếu dùng \(1\ \text{MB}=1\,000\,000\) byte? Việc ghi raw body còn có thể ảnh hưởng gì ngoài dung lượng?

**Bài 40 — Thiết kế tổng hợp.** Một nền tảng học tập phát hiện ba vấn đề: (a) `logger.debug(login_payload)`; (b) API chấm điểm trả stack trace/SQL; (c) CI dùng bản sao dữ liệu học viên thật trong report và screenshot. Hãy đề xuất thiết kế sửa theo các tầng **source code, error contract, data fixtures, CI artifacts, quyền/retention, kiểm thử và incident response**.

## 32. Đáp án và giải thích

Các lời giải dưới đây nhấn mạnh **bằng chứng và giới hạn bảo vệ**, không khẳng định một biện pháp đơn lẻ loại bỏ mọi rủi ro.

### 32.1. Nhật ký và telemetry (Bài 1–16)

1. **Bí mật** bị vi phạm trực tiếp vì A đọc được dữ liệu/token của B ngoài quyền. Nếu token bị sử dụng để thay đổi dữ liệu, **toàn vẹn** có thể bị phá; nếu phải thu hồi/khóa tài khoản hoặc có hành động phá hoại, **khả dụng** có thể bị ảnh hưởng. Không suy các hậu quả đó đã xảy ra nếu chưa có bằng chứng.
2. Password, access token và private key là **secret/credential rõ ràng**; email cá nhân là **PII** cần phân loại. Request ID cũng cần quản lý nếu liên kết được người dùng hoặc có quyền; route template và status thường ít nhạy hơn nhưng không tuyệt đối vô hại. Quy tắc là phân loại **nội dung, mục đích, khả năng kết hợp và scope**.
3. Headers có thể gồm `Authorization`, `Cookie`, `X-API-Key` và các custom headers chứa secret. `logger.info(headers)` có thể in tất cả, dù code không truy cập trực tiếp một trường tên `password`.
4. **Không.** Reverse proxy là một hop riêng và có thể ghi log **trước khi application chạy**. Phải sửa cấu hình/capture của proxy, xem collector/export và lịch sử log đã ghi, ngoài application logging.
5. Structured allowlist giảm việc **vô tình ghi password/PII**, ổn định schema để truy vấn/alert và tránh cardinality quá lớn do raw URL; còn giúp review quyền/retention rõ. Không tự bảo đảm nếu middleware khác vẫn log raw request.
6. **Không.** DEBUG có thể vẫn được bật/capture trong production hoặc được exporter thu thập. Độ nhạy dữ liệu không phụ thuộc severity; phải tránh ghi secret ở **mọi level**.
7. HTTPS chỉ bảo vệ hop truyền; endpoint/proxy sau giải mã có thể ghi URL. Ngoài ra URL có thể nằm trong **browser history, redirect/referrer tùy luồng và analytics**. Đặt token vào query string cần đánh giá rõ và giảm capture/exposure.
8. Route template không chứa email/ID cụ thể, giúp giảm **tiết lộ PII** và giữ metric cardinality có giới hạn. Raw path theo user có thể tạo hàng nghìn/hàng triệu chuỗi nhãn và liên kết hành vi.
9. Exception string có thể chứa **SQL, tham số, host, username, file path và giá trị caller**, tùy driver/SDK. Một `error_code` được chọn trước có ý nghĩa chẩn đoán có kiểm soát mà không chuyển toàn bộ exception qua trust boundary.
10. Email trong metric label có thể lộ thông tin, cho phép liên kết người dùng và làm **cardinality** tăng rất lớn, tốn RAM/storage/query. Dùng route template, status, service hoặc nhóm có kiểm soát thay vì định danh cá nhân.
11. **Không.** Trace ID chỉ để **tương quan hoạt động**, có thể được biết/gửi qua nhiều hop và không được thiết kế làm credential. Quyền xem dữ liệu phải dựa trên **authentication/authorization** thật.
12. Log chứa bản sao thông tin từ database nhưng có **người được đọc rộng hơn**, tức kiểm soát bí mật ở DB bị vượt qua qua một data store mới. Cần giảm dữ liệu ghi và giới hạn quyền/retention của log theo mức nhạy cảm.
13. Raw log có thể được sao chép tới **ticket, email, export, archive, backup, CI artifact**. Xóa khỏi nơi chính không chứng minh các bản sao hết tồn tại; phải dùng inventory và quy trình retention/xóa phù hợp.
14. **Không.** Bốn số cuối có thể ghép với tên, timestamp, khu vực hoặc dữ liệu ngoài để phân biệt người trong một nhóm nhỏ. Masking giảm dữ liệu lộ nhưng không tự là anonymization.
15. Người biết email ứng viên có thể tính SHA-256 cho từng email rồi so sánh với hash được công bố. Hash ổn định cũng cho phép **join các bảng** theo cùng email. Cần đánh giá khả năng liên kết và phương án giảm dữ liệu, quyền, hoặc HMAC có scope khi thực sự cần.
16. \(10\,000\times1\%=100\) event có thể vẫn chứa token theo tỷ lệ lý tưởng. **Không**, sampling chỉ giảm số lượng; mỗi bản ghi còn token vẫn là nguy cơ. Cần bỏ secret từ nguồn trước khi ghi.

### 32.2. Lỗi trả về và ranh giới tin cậy (Bài 17–23)

17. Client nhận thông báo an toàn nhưng người vận hành vẫn cần **phân loại lỗi, route template, component, request ID, thời gian, latency và trạng thái phụ thuộc** để điều tra. Những trường này phải được allowlist, không tự in token, SQL parameters hoặc raw body. Có thể có kênh chẩn đoán chi tiết hơn nếu thật sự cần và được phân quyền.
18. `str(exc)` có thể chứa **SQL/params/hostname/credential**, đưa dữ liệu nội bộ tới client ngoài trust boundary. Chuyển sang public `error.code`, thông báo chung có ích, status phù hợp và ID tương quan; xử lý chi tiết trong kênh nội bộ.
19. `401`: yêu cầu xác thực theo semantics; `403`: bị từ chối quyền; `404`: không tìm thấy theo hợp đồng. Một API private có thể **không xác nhận sự tồn tại tài nguyên** bằng cách phản hồi không phân biệt theo policy để giảm disclosure.
20. Người hỏi có thể suy ra **địa chỉ/tài khoản có tồn tại** trong hệ, hỗ trợ liên kết hoặc lạm dụng thông tin. Cần xem thông điệp, mã status, thời gian phản hồi, giới hạn tốc độ và những endpoint khác có cùng thông tin.
21. **Chưa.** Nếu thời gian có khác biệt đủ lớn/ổn định, nó có thể là **side-channel** để suy đoán trạng thái. Giải pháp phải xét code path, timing, rate limiting và đo đạc; không khẳng định chỉ đổi message giải quyết hết.
22. Error page chi tiết có thể lộ **stack, tên file, SQL, local variables, thông tin cấu hình** tới client. HTTPS chỉ mã hóa đường truyền, không làm nội dung được trả **tự trở thành thông tin phù hợp để công bố**. Dùng production error handler và hạn chế debug.
23. APM SDK vẫn có thể tự capture body/headers, tạo bản sao ở **collector/SaaS** ngoài logger của app. Phải kiểm tra SDK config, dữ liệu thực gửi, quyền, retention và chạy test xuyên pipeline, không kết luận từ một helper logging.

### 32.3. Dữ liệu thử nghiệm, CI và ứng cứu (Bài 24–39)

24. Record được **sinh mới với tên miền ví dụ/ID giả** có thể không chứa danh tính thật, dễ tái tạo và phù hợp unit/integration tests. Bản sao production **giữ thông tin nhạy cảm, quan hệ thật và nghĩa vụ bảo vệ**, dù môi trường được gọi “test”. Synthetic cũng cần review nguồn generator và tính bao phủ.
25. **Không.** Nếu còn mapping token→ID thật trong môi trường mà người khác có quyền xem, dữ liệu có thể **được nối về người gốc**. Pseudonymization giảm lộ trực tiếp nhưng không đồng nghĩa anonymization; cần kiểm soát mapping/keys, scope, thời hạn và rủi ro liên kết.
26. Khi lớp chỉ có hai người, thông tin bên ngoài về ngày thi/lớp có thể giúp suy ra ai nhận điểm nào. **Quasi-identifiers** có thể định danh gián tiếp khi ghép, dù tên/email bị xóa. Cần đánh giá nhóm nhỏ, độ chi tiết và khả năng liên kết.
27. Theo mô hình k-anonymity, mỗi tổ hợp giá trị quasi-identifiers đã chọn xuất hiện ở **ít nhất năm bản ghi** nếu \(k=5\). **Không** bảo đảm chống mọi suy luận: còn background knowledge, nhóm có cùng giá trị nhạy cảm hoặc nguồn liên kết ngoài; phải đánh giá mục tiêu privacy rộng hơn.
28. `random.Random(42)` thích hợp làm **test fixture tái lập**, giúp kiểm thử có kết quả lặp lại. Không dùng pseudo-random generator đó tạo **token/secret thật**; cần CSPRNG và giao thức quản lý credential phù hợp.
29. Vì **quan hệ FK** là một phần hợp đồng dữ liệu; nếu enrollment trỏ tới student không tồn tại, test có thể thất bại vì dữ liệu giả hỏng thay vì lỗi đang kiểm tra. Fixture cần giữ uniqueness, FK và các invariant cần thiết.
30. Trước khi copy thật: **xác định nhu cầu tối thiểu, xin phê duyệt owner và đánh giá privacy/security, giới hạn field/row, chọn chuyển đổi bảo vệ phù hợp, kiểm tra re-identification, cô lập môi trường/quyền/network, cấm side effects thật, đặt retention/xóa và ghi bằng chứng kiểm tra**. Nếu vẫn không đạt yêu cầu, không tự động export.
31. Kiểm tra **test framework assertion introspection, CI console, HTML/JUnit report, error reporter, artifact upload, notification bot, workspace/cache** và quyền/retention. Dùng dữ liệu giả, không in credentials, không tin masking tự động bảo vệ mọi biến thể secret.
32. Screenshot có thể hiển thị **email, OTP, số liệu tài khoản/điểm**; HAR chứa **URL, cookies, headers và body**. Chúng là dữ liệu thật sự, không chỉ một status `FAILED`. Cần dữ liệu giả, hạn chế capture, redaction thực, quyền và retention.
33. Test canary chứng minh **đường test cụ thể** đã quan sát không phát lộ chuỗi giả ở các đích được kiểm tra. Nó không chứng minh toàn bộ code paths, phiên bản framework, third-party exporter, bản log cũ hoặc mọi secret có format khác đều an toàn.
34. Tạo một exception **giả** với message chứa chuỗi canary, gọi handler như production, ghi lại public response và log trong môi trường test; assert canary **không xuất hiện**, code/status/request ID đúng và không có traceback/SQL trong response. Kiểm tra cả proxy/collector nếu phạm vi test cho phép.
35. Có thể: **xác nhận loại dữ liệu và phạm vi**, chặn code/config tiếp tục log, **đánh giá và thu hồi/rotate token theo quyền và tác động**, kiểm kê collector/export/ticket/backup, hạn chế quyền/xử lý bản sao theo policy, xem bằng chứng truy cập bất thường, kiểm tra tác động, thông báo theo quy trình, chạy regression tests và postmortem. Không yêu cầu paste raw token vào report.
36. Token còn hiệu lực có thể đã được **xem, export, cache, backup hoặc copy** trước khi dashboard bị xóa. Dùng được token còn có nguy cơ chiếm quyền. Cần **revocation/rotation và rà soát hoạt động**, bên cạnh kiểm soát bản sao và chặn nguồn.
37. Ký tự xuống dòng có thể khiến một event trở thành **nhiều dòng log giả**, che mờ thứ tự hoặc tạo message giống sự kiện hệ thống. Dùng structured serialization/escaping, giới hạn độ dài và không tin raw field names; audit store cần kiểm soát integrity riêng.
38. Request ID dùng để **tìm dấu vết**, có thể được gửi trong response và nhìn thấy bởi nhiều người. Nó không chứng minh danh tính, quyền, hay chủ sở hữu tài nguyên; authorization phải dựa trên nguồn xác thực được kiểm chứng.
39. \(500\times2\,000=1\,000\,000\) byte/giây, nhân 60 giây bằng \(60\,000\,000\) byte = **60 MB/phút** trong mô hình decimal, chưa tính overhead/index/replication. Ghi raw body còn tăng nguy cơ **lộ thông tin, disk/collector exhaustion, chi phí truyền/lưu, latency và rủi ro từ dữ liệu user-controlled**.

### 32.4. Thiết kế tổng hợp (Bài 40)

40. Một phương án có thứ tự:

    **(1) Phân loại:** password/token trong `login_payload` là secret; bài nộp/điểm cá nhân trong CI là dữ liệu riêng; stack trace/SQL là chi tiết nội bộ cần giới hạn công bố.

    **(2) Source code:** bỏ `logger.debug(login_payload)`; dùng sự kiện login với schema allowlist: `event, request_id, route, status, reason_category`. Rà soát middleware, proxy và SDK có tự capture body/headers không.

    **(3) Error contract:** API chấm điểm trả mã lỗi hợp đồng, thông báo phù hợp và request ID; không trả raw exception, SQL, path, credential. Nếu commit bài nộp chưa chắc chắn, phải có cơ chế idempotency/tra cứu trạng thái thay vì báo thành công sai.

    **(4) Data fixtures:** thay production copy bằng **students/submissions synthetic** có ID, FK, ca biên và phân phối tải phù hợp. Nếu dữ liệu giả chưa đủ, cần ngoại lệ có phê duyệt, minimization, chuyển đổi và kiểm tra rủi ro tái định danh.

    **(5) CI/artifacts:** kiểm tra assertion reporters, screenshots, HAR, stdout, trace capture, notifications; dùng test accounts/mail sink và sandbox; đặt quyền, retention, xóa workspace/cache theo policy.

    **(6) Quyền và lưu:** log/error monitoring/test dataset là các data stores có owner, IAM, encryption, export policy và thời hạn lưu rõ; không chia sẻ raw logs qua chat/ticket rộng.

    **(7) Kiểm thử:** fake-secret canary đi qua các đường nhập liệu tiêu biểu, kiểm tra public response và hệ log không chứa giá trị; contract test lỗi 4xx/5xx, kiểm tra authz, CI artifacts và cấu hình SDK.

    **(8) Incident response:** nếu password/token hoặc PII đã bị ghi, khoanh vùng nguồn, xác định ai có thể xem, thu hồi/rotate credential theo quy trình, kiểm tra bản sao cũ, đánh giá tác động và yêu cầu thông báo thích hợp, rồi thực hiện postmortem.

    **Điều kiện go/no-go:** Không coi bản sửa đã đạt khi chỉ “không còn xuất hiện trên màn hình debug”. Cần **ngừng phát sinh, xử lý secret đã lộ, giảm dataset không cần thiết và có kiểm chứng nhiều lớp**.

## 33. Checklist tự đánh giá và kết luận

- [ ] Tôi mô tả được ba đường rò rỉ qua **log, error response và test data**.
- [ ] Tôi liên hệ các đường rò rỉ với **confidentiality, integrity và availability** theo tài sản cụ thể.
- [ ] Tôi biết `Authorization`, `Cookie`, OTP, private key, API key và DB credentials là dữ liệu phải bảo vệ.
- [ ] Tôi biết email, ID, IP, timestamp và metadata có thể là PII/định danh gián tiếp theo ngữ cảnh.
- [ ] Tôi hiểu **log store cũng là một tài sản** có owner, quyền, retention và bản sao.
- [ ] Tôi phân biệt **logs, metrics, traces, profiler và crash dumps**.
- [ ] Tôi biết metric labels và span attributes có thể tạo leak dù không có raw text logs.
- [ ] Tôi không ghi nguyên request/response body hay headers ở production theo mặc định.
- [ ] Tôi dùng structured logging theo **allowlist**, route template và error code.
- [ ] Tôi hiểu log level DEBUG không thay đổi độ nhạy của dữ liệu.
- [ ] Tôi biết token trong query string có thể bị ghi ở nhiều hop ngoài app.
- [ ] Tôi phân biệt redaction, masking, tokenization, hashing, HMAC, aggregation và sampling.
- [ ] Tôi hiểu hash deterministic không tự tạo dữ liệu vô danh.
- [ ] Tôi không coi mã hóa log là quyền để ghi mọi secret.
- [ ] Tôi biết `request_id` để tương quan không được dùng làm credential.
- [ ] Tôi biết `str(exception)`, `repr(exception)` và stack trace có thể chứa thông tin nội bộ.
- [ ] Tôi có thể thiết kế public error contract với code/status/request ID phù hợp.
- [ ] Tôi không trả SQL/DSN/hostname/stack trace trực tiếp cho caller không được phép.
- [ ] Tôi hiểu lỗi 401, 403, 404 và những yêu cầu tránh tiết lộ thông tin tài khoản/tài nguyên.
- [ ] Tôi nhận diện thông điệp và timing khác biệt có thể gây account enumeration.
- [ ] Tôi biết lỗi có thể do proxy/WAF/CDN/DB/SDK tạo trước hoặc ngoài app.
- [ ] Tôi hiểu debug mode cần được tắt/kiểm soát ở production.
- [ ] Tôi phân biệt synthetic, masked, pseudonymized, anonymized và production clone.
- [ ] Tôi biết xóa name/email chưa chắc ngăn re-identification.
- [ ] Tôi hiểu k-anonymity có giả định và giới hạn, không chứng minh mọi privacy requirement.
- [ ] Tôi tạo được dữ liệu synthetic với PK/FK, uniqueness, boundary cases và dữ liệu thử nghiệm giả.
- [ ] Tôi không dùng `random.Random(seed)` để sinh secret thật.
- [ ] Tôi biết cần xin phép khi thật sự phải dùng dữ liệu production và cần dữ liệu tối thiểu.
- [ ] Tôi biết test runner, screenshot, HAR, coverage, stdout và CI artifacts có thể lưu bản sao.
- [ ] Tôi biết report/assertion framework có thể tự hiển thị giá trị nhạy cảm.
- [ ] Tôi có thể viết fake-secret canary test và nêu giới hạn của nó.
- [ ] Tôi có thể xây negative test cho error response không echo exception.
- [ ] Tôi biết log injection qua input có ký tự điều khiển và cách phòng vệ ở mức serialization.
- [ ] Tôi biết xem quyền, mã hóa, retention, export và backup của hệ observability.
- [ ] Tôi hiểu sửa logger không xóa secret đã ghi vào collector/ticket/backup trước đó.
- [ ] Tôi biết khi credential lộ cần xem **scope, TTL, thu hồi/rotation và quyền đã sử dụng**.
- [ ] Tôi biết quy trình ứng cứu cần có điều tra phạm vi, containment, recovery, validation và cải tiến.
- [ ] Tôi biết không paste raw secret vào ticket/chat để chứng minh sự cố.
- [ ] Tôi hiểu việc một test PASS không tự chứng minh mọi code path an toàn.
- [ ] Tôi có thể xây dựng kế hoạch phòng ngừa rò rỉ cho ứng dụng có **API, proxy, DB, CI và SaaS monitoring**.

**Điểm cốt lõi:** dữ liệu không chỉ có thể lộ từ database hoặc một endpoint được phân quyền sai; nó còn có thể rời khỏi ranh giới tin cậy qua **nhật ký, thông báo lỗi, telemetry, screenshot, CI report và dữ liệu thử nghiệm**. Muốn ngăn ngừa, hãy **không tạo bản sao nhạy cảm khi không cần**: log theo allowlist, dùng thông báo lỗi công khai có hợp đồng, giữ thông tin chẩn đoán ở kênh được phân quyền và ưu tiên dữ liệu synthetic cho test. Nếu dữ liệu đã lộ, phải xét **credential còn hiệu lực, các bản sao đã phát sinh, người có quyền truy cập, thời hạn lưu và tác động thực tế**. An toàn là bảo vệ **toàn bộ dòng dữ liệu và vòng đời của nó**, không phải chỉ xóa một dòng `logger.debug` rồi xem sự cố kết thúc.
