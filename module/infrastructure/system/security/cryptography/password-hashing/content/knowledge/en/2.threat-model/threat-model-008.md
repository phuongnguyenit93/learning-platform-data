# Rủi ro từ log và debug

Trong hệ thống xác thực, **password hashing** giúp giảm hậu quả nếu cơ sở dữ liệu lưu hash mật khẩu bị đánh cắp. Tuy nhiên, cơ chế này **không bảo vệ được mật khẩu ở những nơi ứng dụng vô tình ghi lại trước khi băm hoặc trong lúc xác minh**. Log, trace, công cụ debug và báo cáo lỗi có thể tạo ra những bản sao dữ liệu xác thực nằm ngoài cơ sở dữ liệu tài khoản, với quyền truy cập và thời hạn lưu giữ hoàn toàn khác.

Bài học này thuộc chương **Mô hình đe dọa** của module `SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING`. Trọng tâm là nhận diện các đường rò rỉ thông qua hoạt động quan sát và gỡ lỗi, xác định hậu quả đối với khả năng chống dò đoán ngoại tuyến, và thiết kế log đủ phục vụ vận hành mà vẫn bảo vệ luồng đăng nhập, đặt lại mật khẩu và nâng cấp hash.

## 1. Vì sao log và debug nằm trong mô hình đe dọa?

Hãy xét một dịch vụ sử dụng Argon2id, sinh salt ngẫu nhiên và chỉ lưu chuỗi hash trong bảng `users`. Khi xử lý yêu cầu đăng nhập, lập trình viên thêm một dòng debug:

```python
# Ví dụ KHÔNG AN TOÀN — chỉ để nhận diện lỗi thiết kế.
logger.debug("Login payload: %s", request.json)
```

Nếu phần thân yêu cầu chứa `{"email": "a@example.test", "password": "MatKhauBiMat!"}`, mật khẩu thuần đã xuất hiện trong hệ thống log. Dù hash trong cơ sở dữ liệu rất mạnh, người đọc được bản ghi này có thể dùng mật khẩu ngay, không cần thử Argon2id. Nếu log được gửi đến dịch vụ giám sát ngoài, lưu trong bản sao lưu hoặc tải về để điều tra, số nơi phải bảo vệ còn tăng thêm.

**Tài sản cần bảo vệ** không chỉ là bảng hash mà bao gồm: mật khẩu thuần trong thời gian xử lý, hash và salt đã lưu, pepper nếu có, token đặt lại mật khẩu, session cookie, bearer token, mã OTP và những dữ liệu giúp gắn hoạt động xác thực với một cá nhân. Ranh giới tin cậy xuất hiện khi dữ liệu đi từ luồng nghiệp vụ đăng nhập sang logging framework, agent thu thập log, hệ thống quan sát tập trung, công cụ hỗ trợ khách hàng hoặc máy của người điều tra sự cố.

```mermaid
flowchart LR
    A[Trình duyệt / ứng dụng] -->|Mật khẩu qua TLS| B[API đăng nhập]
    B -->|Xác minh| C[Thư viện password hashing]
    C <-->|Đọc hash và salt| D[(Cơ sở dữ liệu)]
    B -.->|Sự kiện vận hành| E[Logger / tracing / APM]
    E --> F[(Kho log tập trung)]
    F --> G[Dashboard / cảnh báo / xuất dữ liệu]
```

Đường nét đứt là **kênh quan sát**: kênh này cần nhận **sự kiện đã chọn lọc**, không nhận bản sao của mật khẩu, nội dung request hoặc hash. Một sự cố bảo mật có thể xảy ra ngay tại ranh giới này, kể cả khi kết nối TLS, thuật toán băm và cơ sở dữ liệu đều được cấu hình tốt.

## 2. Dữ liệu nào tuyệt đối không nên đi vào log?

| Dữ liệu | Nếu lọt vào log sẽ gây ra gì? | Nguyên tắc xử lý |
| --- | --- | --- |
| **Mật khẩu thuần**, mật khẩu cũ/mới, câu trả lời khôi phục bí mật | Có thể bị dùng trực tiếp để đăng nhập, chiếm thêm tài khoản ở dịch vụ khác nếu bị tái sử dụng | Không log ở bất kỳ mức độ nào, kể cả môi trường thử nghiệm dùng dữ liệu thật |
| **Token reset mật khẩu**, liên kết reset có token, mã OTP, magic link | Người đọc log có thể chiếm quyền đặt lại mật khẩu hoặc vượt qua bước xác minh trong thời hạn hiệu lực | Không log token hoặc URL đầy đủ chứa token; chỉ log sự kiện phát hành/sử dụng ở dạng metadata |
| **Cookie phiên, bearer token, header `Authorization`, API key** | Có thể chiếm phiên mà không cần biết mật khẩu | Không log header/bộ cookie thô; cấu hình loại bỏ từ middleware, proxy và APM |
| **Pepper, secret key, khóa cấu hình xác thực** | Làm mất lớp bảo vệ bổ sung; có thể ảnh hưởng nhiều tài khoản cùng lúc | Chỉ lấy từ nơi quản lý bí mật, không đưa vào log hay snapshot debug |
| **Password hash, kể cả khi có salt** | Có thể được sao chép sang thiết bị khác để dò đoán ngoại tuyến; lộ định dạng và tham số | Coi chuỗi hash là dữ liệu nhạy cảm; không log giá trị trước/sau rehash hoặc cả bản ghi tài khoản |
| **Email, tên đăng nhập, IP, user-agent và định danh thiết bị** | Có thể lộ thông tin cá nhân, cho phép liên kết hành vi và dò tài khoản | Chỉ ghi trường thật sự cần; dùng mã tham chiếu nội bộ và chính sách lưu giữ phù hợp |
| **Traceback, biến cục bộ, heap dump, truy vấn SQL kèm tham số** | Có thể vô tình chứa tất cả dữ liệu phía trên | Tắt chức năng thu thập dữ liệu nhạy cảm, kiểm soát báo cáo lỗi và quyền truy cập dump |

**Salt không phải bí mật**: thuật toán password hashing thường lưu salt ngay trong chuỗi hash. Nhưng điều đó không cho phép đưa **toàn bộ hash** vào log. Salt riêng giúp hạn chế bảng tra cứu tính sẵn, còn người có cả hash và salt vẫn có thể thử mật khẩu ngoại tuyến bằng cách chạy Argon2id, bcrypt, scrypt hoặc PBKDF2 với đúng tham số. Ngoài ra, log chứa hash làm tăng số bản sao cần bảo vệ và có thể giữ lại hash cũ sau khi tài khoản đã đổi mật khẩu.

Điểm cần phân biệt: **lộ mật khẩu hoặc token** có thể dẫn đến sử dụng trực tiếp; **lộ hash** tạo cơ hội dò đoán ngoại tuyến; **lộ pepper** phá vỡ giả định rằng bí mật bổ sung được tách khỏi dữ liệu hash. Phản ứng sự cố phải dựa trên loại dữ liệu đã lộ.

## 3. Những đường rò rỉ thường gặp

### 3.1. Middleware ghi nguyên request và response

Một số bộ ghi request tự động lưu URL, query string, header, body hoặc response khi gặp lỗi HTTP. Với endpoint `/login`, `/change-password`, `/reset-password` hoặc `/token`, các trường này có thể chứa password, access token, refresh token hay token khôi phục. Ngay cả phương thức `POST` và HTTPS cũng không ngăn việc **máy chủ** ghi nội dung request sau khi giải mã TLS.

Rủi ro còn xuất hiện ở reverse proxy, API gateway, WAF, service mesh hoặc công cụ ghi HTTP traffic. Ví dụ token reset nằm trong query string có thể bị ghi ở access log, lịch sử trình duyệt, bộ phân tích truy cập hoặc header `Referer` khi trang điều hướng sang tài nguyên khác. Vì vậy cần chủ động quyết định nơi nhận token và cách loại trừ chúng khỏi telemetry, thay vì chỉ cấu hình logger của ứng dụng.

### 3.2. Chế độ debug và báo lỗi chi tiết

Lập trình viên có thể bật `DEBUG`, ghi toàn bộ object `user`, in biến `password` để tìm lỗi xác minh hoặc để exception hiển thị các đối số đã truyền vào hàm. Một số hệ thống báo lỗi còn tự thu thập **local variables**, HTTP request, environment variables, breadcrumbs và snapshot bộ nhớ. Sự cố thường xảy ra khi cấu hình debug của môi trường phát triển được đưa lên staging hoặc production, hoặc khi người vận hành bật tạm rồi quên tắt.

Lỗi xác minh do hash sai định dạng, thuật toán cũ hoặc database lỗi có thể được phân tích bằng **mã lỗi nội bộ**, tên loại lỗi và correlation ID. Không cần in mật khẩu nhập vào, hash đã lưu hoặc toàn bộ bản ghi người dùng. Log lỗi nội bộ có thể chứa thông tin xử lý chi tiết hơn phản hồi trả về client, nhưng vẫn phải lọc dữ liệu bí mật.

### 3.3. ORM, truy vấn SQL và sự kiện nâng cấp hash

Khi bật SQL debug hoặc log object trước khi lưu, câu lệnh và tham số có thể chứa `password_hash` hoặc payload cập nhật hồ sơ. Đặc biệt, quy trình **rehash** sau đăng nhập hợp lệ có thể tạo hai chuỗi hash: bản cũ và bản mới. Nếu log `before/after`, dữ liệu bí mật sẽ tồn tại thêm một bản sao trong log kể cả sau khi cập nhật database thành công.

Cách ghi phù hợp là sự kiện dạng `auth.password_hash_upgraded`, mã tham chiếu tài khoản, thuật toán cũ/mới hoặc phiên bản chính sách khi thật sự cần theo dõi, cùng kết quả thực hiện. **Không** ghi giá trị hash, salt, pepper hay mật khẩu dùng để tạo hash.

### 3.4. Tracing, APM, analytics, hỗ trợ khách hàng và CI/CD

Distributed tracing có thể ghi thuộc tính của span từ header, query string hay thông điệp lỗi. APM và error-reporting có thể tự động trích request body; công cụ analytics có thể nhận sự kiện form submit. Bản chụp giao diện, session replay và hệ thống hỗ trợ đôi khi thu lại các trường nhập. Pipeline CI/CD có thể in environment variables, câu lệnh tích hợp chứa secret hoặc dữ liệu test từ staging.

Đây là **các nơi lưu giữ độc lập**, có thể do nhà cung cấp khác vận hành, có retention và chính sách truy cập khác với ứng dụng chính. Việc xóa dữ liệu trong cơ sở dữ liệu ứng dụng không tự động xóa nội dung đã sao chép vào log, dashboard, email cảnh báo, ticket, bản export hoặc backup của chúng.

### 3.5. Log injection và thao túng quá trình điều tra

Nếu ghi trực tiếp dữ liệu người dùng điều khiển được, như tên đăng nhập hoặc header, kẻ tấn công có thể chèn ký tự xuống dòng, chuỗi trông giống bản ghi hệ thống hoặc cấu trúc gây nhầm lẫn trong dashboard. Điều này có thể làm nhiễu cảnh báo, che dấu chuỗi thử mật khẩu hoặc đánh lừa người điều tra. Ghi log có cấu trúc, mã hóa chuỗi đúng chuẩn, kiểm tra định dạng correlation ID và không nối trực tiếp dữ liệu thô vào dòng log giúp giảm rủi ro.

## 4. Phân tích tình huống theo mô hình đe dọa

Với mỗi luồng, hãy đặt câu hỏi: **Ai có thể kiểm soát đầu vào? Dữ liệu đi qua ranh giới nào? Ai đọc được kết quả? Sau bao lâu bản ghi bị xóa? Nếu log bị lộ, kẻ tấn công làm gì được?**

| Tình huống | Năng lực của kẻ tấn công | Tài sản có thể lộ | Hậu quả đặc trưng |
| --- | --- | --- | --- |
| Đọc được log tập trung qua tài khoản hỗ trợ bị chiếm | Truy vấn và export bản ghi xác thực | Mật khẩu/OTP/token nếu bị log | Chiếm tài khoản trực tiếp, có thể không cần phá hash |
| Chiếm quyền đọc bucket chứa bản export hoặc backup log | Tải dữ liệu lịch sử | Hash, thông tin tài khoản, phiên cũ | Dò đoán ngoại tuyến trên các hash bị ghi lại; mở rộng phạm vi sự cố |
| Gửi nhiều request gây lỗi vào endpoint xác thực | Điều khiển header, body hoặc tham số đầu vào | Dữ liệu bị framework đưa vào exception/debug dump | Khiến ứng dụng tự ghi secret, gây ngập log hoặc thao túng dấu vết |
| Truy cập dashboard quan sát của nhà cung cấp thứ ba | Tìm kiếm sự kiện và trace | URL reset, session token, PII | Vượt qua ranh giới tin cậy của ứng dụng, tiếp tục chia sẻ dữ liệu qua export |
| Thấy log nâng cấp thuật toán/hash | Đọc thông tin debug từ pipeline mật khẩu | Hash cũ và mới, tham số | Thử đoán ngoại tuyến kể cả khi bản ghi DB đã được nâng cấp |

Không phải tình huống nào cũng có mức độ nghiêm trọng như nhau. Mức độ rủi ro phụ thuộc **dữ liệu thực sự xuất hiện**, phạm vi quyền đọc, thời gian lưu, số người dùng bị ảnh hưởng, cách bảo vệ dịch vụ log và khả năng sử dụng dữ liệu trước khi bị vô hiệu hóa. Tuy nhiên, không nên xem hệ thống log là vùng được tin cậy tuyệt đối: tài khoản vận hành, token tích hợp, máy phân tích và nhà cung cấp cũng có thể bị xâm nhập.

## 5. Thiết kế log an toàn cho luồng xác thực

Mục tiêu vận hành vẫn là biết có bao nhiêu lần đăng nhập thành công/thất bại, độ trễ xác minh, tình trạng rate limit, lỗi thư viện băm và tiến độ nâng cấp hash. Những thông tin này **không đòi hỏi** ghi dữ liệu bí mật. Hãy lập danh sách sự kiện và các trường được phép ghi ngay từ đầu.

### 5.1. Ghi theo danh sách cho phép thay vì sao chép object

Ví dụ Python tối giản sau minh họa sự khác biệt giữa ghi toàn bộ yêu cầu và tạo một sự kiện xác thực với các trường cố định:

```python
import json
import logging

logger = logging.getLogger("security.auth")


# KHÔNG AN TOÀN: request_body có thể chứa password, OTP, token...
def bad_login_logging(request_body: dict) -> None:
    logger.debug("Login request: %r", request_body)


# HƯỚNG PHÙ HỢP: chỉ nhận metadata do máy chủ kiểm soát.
def audit_login(
    *,
    request_id: str,
    account_ref: str | None,
    success: bool,
) -> None:
    record = {
        "event": "auth.login",
        "result": "success" if success else "denied",
        "request_id": request_id,
        "account_ref": account_ref,
    }
    logger.info("%s", json.dumps(record, ensure_ascii=False))


# Ví dụ nơi gọi:
# success = password_hasher.verify(stored_hash, supplied_password)
# audit_login(request_id=server_request_id,
#             account_ref=internal_account_id, success=success)
```

Trong ví dụ, `request_id` cần được **tạo hoặc kiểm tra định dạng ở phía máy chủ**, `account_ref` là **mã tham chiếu nội bộ ít tiết lộ thông tin**, và `success` là kết quả đã xác định bởi luồng xác thực. Hàm ghi log xây dựng object mới từ đúng ba thông tin được phép; nó không nhận `request_body`, `supplied_password`, `stored_hash`, exception chứa biến cục bộ hoặc request object. JSON escaping giúp tránh việc ký tự xuống dòng trong chuỗi hợp lệ làm giả cấu trúc log; trong hệ thống thực tế nên dùng structured logger và schema sự kiện thống nhất.

Ví dụ chỉ minh họa **kênh ghi log**; nó không triển khai xác minh mật khẩu hay xử lý lỗi đầy đủ. Với Argon2id, bcrypt, scrypt hoặc PBKDF2, bước xác minh phải dùng API của thư viện tương ứng, còn log chỉ nhận kết quả sau xử lý. Không lấy thông điệp exception nguyên bản để điền vào các trường của sự kiện mà chưa kiểm soát nội dung.

### 5.2. Quy tắc cho từng nhóm thành phần

1. **API và middleware:** loại trừ body của endpoint đăng nhập/đặt lại mật khẩu, header xác thực, cookie, secret trong query string và response chứa token. Với các endpoint khác, cũng chỉ bật log body khi có phân loại dữ liệu rõ ràng và nhu cầu được duyệt.
2. **Thư viện hashing và lớp database:** không log tham số `password`, chuỗi `password_hash`, giá trị salt/pepper hoặc câu lệnh SQL kèm bind values chứa chúng. Log mã lỗi, thời gian xử lý dạng tổng hợp, `rehash_needed` hoặc phiên bản chính sách nếu cần.
3. **Tracing/APM/error reporting:** cấu hình loại bỏ dữ liệu nhạy cảm **tại nơi thu thập**, kể cả local variables, breadcrumbs, headers, form fields, snapshot và session replay. Kiểm tra bộ lọc của từng SDK và proxy, không giả định tất cả cùng áp dụng một cấu hình.
4. **Môi trường và cấu hình:** production tắt debug tương tác và chi tiết request mặc định; việc bật log tạm thời phải có quyền phù hợp, thời hạn và lịch sử thay đổi. Dùng dữ liệu giả khi tái hiện lỗi.
5. **Kho log và quyền truy cập:** phân quyền theo nhu cầu thực sự, xác thực mạnh, mã hóa khi truyền và khi lưu, giới hạn retention, audit hoạt động tìm kiếm/export và quản lý bản sao lưu. Một số hệ thống cần cơ chế chống sửa hoặc xóa dấu vết kiểm toán.

**Redaction/masking là lớp phòng vệ bổ sung**, không phải biện pháp chính. Bộ lọc chỉ nhận diện từ khóa `password` dễ bỏ sót `pwd`, `newPassword`, mảng lồng nhau, header, URL mã hóa, payload nhị phân hoặc secret nằm trong thông điệp exception. Khi log theo danh sách cho phép, các trường không được chỉ định sẽ không xuất hiện ngay từ đầu; bộ lọc đầu ra vẫn hữu ích để giảm thiểu sai sót ở tầng khác.

### 5.3. Những sự kiện có thể ghi một cách hữu ích

| Event | Thông tin vận hành phù hợp | Thông tin phải tránh |
| --- | --- | --- |
| `auth.login` | Kết quả tổng quát, request ID, tài khoản tham chiếu khi phù hợp, chính sách rate limit đã áp dụng | Mật khẩu, header xác thực, token phiên, nội dung request |
| `auth.password_reset_requested` | Mã sự kiện, thời điểm, kết quả gửi thông báo tổng quát | Token reset, URL đầy đủ, mã xác minh, địa chỉ liên hệ thô nếu không cần |
| `auth.password_changed` | Mã sự kiện, tài khoản tham chiếu, kết quả đổi mật khẩu | Mật khẩu cũ/mới, hash cũ/mới |
| `auth.password_hash_upgraded` | Phiên bản chính sách trước/sau, trạng thái cập nhật, số lượng tổng hợp | Salt, hash, pepper, mật khẩu được dùng để rehash |
| `auth.hash_verify_error` | Mã lỗi định danh, nhóm lỗi được kiểm soát, request ID | Stack trace chứa biến cục bộ, đối số hàm, chuỗi hash hỏng hoặc mật khẩu |

Ghi quá ít sẽ làm mù khả năng phát hiện hành vi dò đoán; ghi quá nhiều lại tạo thêm nguồn lộ dữ liệu. Vì vậy, các sự kiện nên hỗ trợ **phát hiện đăng nhập thất bại hàng loạt, chặn thử mật khẩu trực tuyến, giám sát độ trễ và theo dõi tiến trình di trú hash**, đồng thời tránh thu thập bí mật và thông tin cá nhân không cần thiết.

## 6. Phòng ngừa, phát hiện và ứng phó khi đã có rò rỉ

### Trước khi triển khai

- Kiểm tra đường đi của dữ liệu từ form đăng nhập, API, middleware, error handler, tracing, database, queue và nhà cung cấp telemetry. Tìm mọi nơi có khả năng tự động ghi body, header, exception hoặc biến cục bộ.
- Dùng **tài khoản và mật khẩu giả** để kích hoạt các nhánh thành công, thất bại, hash sai định dạng, đổi mật khẩu, reset và rehash. Xác minh mật khẩu/token giả **không xuất hiện** trong log ứng dụng, proxy, APM và dashboard; tránh đưa dữ liệu thật vào phép thử.
- Rà soát cấu hình log level, chế độ debug, session replay, sampling, retention, khả năng export và quyền truy cập. Đối với môi trường staging có dữ liệu thật, áp dụng chính sách bảo vệ tương đương production.
- Lập quy tắc kiểm tra tự động với mẫu giá trị giả đã định trước. Kết quả kiểm tra chỉ nên báo loại trường và vị trí rò rỉ, không in lại giá trị tìm thấy vào báo cáo.

### Khi phát hiện dấu hiệu lộ dữ liệu

1. **Ngăn phát sinh thêm:** tắt hoặc sửa nguồn ghi dữ liệu nhạy cảm, kiểm tra log ở những tầng liên quan; giữ nguyên các bằng chứng cần thiết trong vùng truy cập hạn chế.
2. **Xác định phạm vi:** loại dữ liệu bị lộ, tài khoản bị ảnh hưởng, khoảng thời gian, hệ thống nhận bản sao, ai đã truy cập hay export. Không nhân bản bí mật sang ticket hoặc kênh chat để điều tra.
3. **Xử lý theo loại bí mật:** token phiên hoặc reset có thể cần thu hồi/vô hiệu hóa; mật khẩu thuần có thể cần buộc đổi mật khẩu và đánh giá nguy cơ tái sử dụng; lộ hash phải được đánh giá như một sự cố có khả năng dò đoán ngoại tuyến; lộ pepper phải xem xét xoay vòng theo kế hoạch an toàn. Không thể đơn thuần đổi salt để biến hash cũ đã lộ thành vô hại.
4. **Giảm và loại bỏ bản sao:** xác định log thô, chỉ mục tìm kiếm, cache, bản export, bản sao lưu, cảnh báo, trace và bên thứ ba liên quan. Xóa hoặc hạn chế theo quy trình sự cố và nghĩa vụ lưu giữ bằng chứng; xác nhận retention và khắc phục ở từng nơi.
5. **Khắc phục lâu dài:** thêm kiểm tra hồi quy cho trường hợp đã gây rò rỉ, giới hạn quyền xem/export log, cải thiện mặc định của SDK và chuẩn hóa schema sự kiện an toàn.

Ngay cả sau khi xóa log chứa hash, không thể giả định rằng mọi bản sao bị tải xuống đã biến mất. Argon2id với salt riêng và chi phí phù hợp giúp giảm tốc độ đoán, **không bảo đảm mật khẩu yếu sẽ không bị tìm ra**. Vì vậy đánh giá sự cố cần kết hợp chính sách hash, độ mạnh mật khẩu và khả năng lộ dữ liệu bổ sung; trong trường hợp nghiêm trọng có thể yêu cầu reset và vô hiệu hóa phiên.

## 7. Bài tập tình huống và tiêu chí kiểm tra

**Tình huống.** Dịch vụ đã dùng Argon2id. Khi một tài khoản đăng nhập thất bại, middleware lưu `request.body` ở mức DEBUG; APM gửi báo cáo exception kèm local variables; SQL debug bật trong đợt điều tra lỗi nâng cấp hash. Log được giữ 30 ngày, một nhóm hỗ trợ và nhà cung cấp monitoring có quyền truy cập.

Hãy phân tích theo trình tự:

1. **Xác định điểm lộ:** middleware có thể ghi mật khẩu thuần; APM có thể giữ biến `password` và `stored_hash`; SQL debug có thể ghi hash cũ/mới hoặc tham số truy vấn. Bảng `users` không phải nơi rủi ro duy nhất.
2. **Đối chiếu hậu quả:** mật khẩu trong request log cho phép sử dụng trực tiếp; hash trong SQL/APM có thể bị đoán ngoại tuyến; token/phiên trong header, nếu bị ghi kèm, có thể bị dùng ngay. Quyền đọc của bên hỗ trợ và nhà cung cấp trở thành một phần của mô hình đe dọa.
3. **Đề xuất sửa:** thay log body bằng sự kiện đăng nhập có các trường allowlist; tắt capture biến nhạy cảm của APM; bỏ bind values của truy vấn chứa hash; rà soát log ở proxy/gateway và thiết lập retention, quyền truy cập phù hợp.
4. **Kiểm chứng:** chạy yêu cầu giả có sentinel password và sentinel token, gây lỗi có chủ đích, kiểm tra tất cả kênh thu thập mà không ghi các sentinel vào báo cáo kiểm thử. Bảo đảm vẫn có sự kiện đủ dùng để đo lỗi và phát hiện thử mật khẩu hàng loạt.

Một thiết kế đạt mục tiêu khi trả lời được các câu hỏi sau:

- Có kênh nào tự động lưu request body, header, URL chứa token, thông tin lỗi, biến cục bộ hoặc chuỗi hash không?
- Log đăng nhập có được tạo từ danh sách trường cho phép, với giá trị đã kiểm soát và mức lưu giữ rõ ràng không?
- Người có quyền đọc hoặc export log có thể lấy mật khẩu, token, pepper hay hash để dò ngoại tuyến không?
- Chế độ debug và công cụ quan sát có thể được bật trong production mà bỏ qua chính sách lọc dữ liệu không?
- Đã có cách kiểm tra log an toàn bằng dữ liệu giả và quy trình ứng phó theo **loại dữ liệu bị lộ** chưa?

**Thông điệp trọng tâm:** lưu mật khẩu an toàn là bảo vệ **toàn bộ vòng đời** của dữ liệu xác thực, từ lúc người dùng nhập cho đến khi xác minh và nâng cấp hash. Password hashing chống lại việc khai thác dữ liệu hash đã lưu; hệ thống log và debug phải được thiết kế để không tạo ra đường vòng làm lộ mật khẩu thuần, token hoặc bản sao hash ngoài ý muốn.
