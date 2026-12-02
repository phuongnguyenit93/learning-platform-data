# Redaction trong log và tài liệu

> **Chương:** Mã hóa và che giấu dữ liệu  
> **Module:** `SECURITY_DATA_PROTECTION_PRIVACY` — bảo vệ quyền riêng tư trong toàn bộ vòng đời dữ liệu cá nhân, từ xác định mục đích, giảm thu thập đến thông báo minh bạch và thực hiện quyền của chủ thể dữ liệu; áp dụng Privacy by Design trong chia sẻ, lưu giữ, xóa dữ liệu và đánh giá tác động quyền riêng tư.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích **redaction** là gì và phân biệt với masking, mã hóa, hashing, tokenization và pseudonymization.
2. Nhận diện thông tin có thể bị lộ trong **application log, access log, trace, crash report, tài liệu văn bản, PDF và ảnh quét**, kể cả thông tin ẩn.
3. Thiết kế cách ngăn dữ liệu nhạy cảm đi vào log, đồng thời áp dụng redaction theo ngữ cảnh cho các bản ghi không thể tránh khỏi.
4. Thực hiện và xác minh redaction của tài liệu số để nội dung bị che không còn khôi phục được từ **bản phát hành**.
5. Đánh giá rủi ro còn lại, xử lý sự cố, quản lý phiên bản, thời hạn lưu giữ và phạm vi chia sẻ theo nguyên tắc Privacy by Design.

## 2. Redaction là gì?

**Redaction** là quá trình **loại bỏ hoặc thay thế có chủ đích một phần thông tin** trong dữ liệu trước khi hiển thị, ghi log, truyền cho bên khác hoặc công bố. Mục tiêu là khiến nội dung bị loại bỏ **không thể được đọc hoặc khôi phục từ chính bản đầu ra đã xử lý**, trong khi giữ lại đủ phần còn lại cho mục đích sử dụng.

Một số ví dụ:

- Log có mã định danh yêu cầu, mã trạng thái HTTP và thời gian xử lý, nhưng **không có** mật khẩu, token, nội dung biểu mẫu cá nhân.
- Biên bản sự cố giữ thời gian, nguyên nhân kỹ thuật và hành động khắc phục, nhưng xóa tên người dùng, địa chỉ nhà hoặc mã tài khoản không cần thiết.
- PDF cung cấp cho đối tác chỉ hiển thị các điều khoản có liên quan; phần danh sách khách hàng bị loại khỏi bản PDF cuối cùng, gồm cả lớp văn bản ẩn.
- Ảnh chụp màn hình hướng dẫn nội bộ che thông tin tài khoản thật và loại bỏ các bản xem trước hoặc siêu dữ liệu có thể tiết lộ chúng.

**Redaction an toàn không đồng nghĩa với vẽ một hình chữ nhật màu đen lên màn hình.** Nếu văn bản, lớp OCR, comment, lịch sử sửa đổi hoặc byte dữ liệu vẫn tồn tại trong tệp xuất, người nhận có thể lấy lại thông tin dù giao diện không hiển thị.

### 2.1. Phân biệt các kỹ thuật

| Kỹ thuật | Cơ chế | Có thể lấy lại nội dung từ đầu ra không? | Tình huống phù hợp |
|---|---|---|---|
| **Redaction** | Bỏ hẳn hoặc thay bằng ký hiệu, ví dụ `[REDACTED]` | **Không nên**, nếu làm đúng trên bản phát hành và mọi lớp liên quan | Log gửi tới hệ giám sát, báo cáo sự cố, hồ sơ chia sẻ |
| **Masking** | Che toàn bộ hoặc một phần khi hiển thị, có thể phụ thuộc quyền | Có thể, nếu nguồn gốc hoặc lớp dưới còn nguyên | UI hiển thị số điện thoại dạng `***1234`; cần kiểm soát phân quyền |
| **Mã hóa** (*encryption*) | Biến đổi dữ liệu bằng khóa để bảo vệ tính bí mật | Có, với khóa hợp lệ | Bảo vệ dữ liệu lưu trữ và đường truyền |
| **Hashing** | Ánh xạ một chiều sang giá trị băm; chất lượng bảo vệ tùy miền đầu vào và cách dùng | Không giải mã trực tiếp, nhưng có thể đoán/đối chiếu đầu vào dễ đoán | Xác thực hoặc đối chiếu có thiết kế phù hợp; không phải phương án chung để che email/định danh |
| **Tokenization / pseudonymization** | Thay thông tin bằng token/mã và quản lý quan hệ với dữ liệu gốc | Có thể qua bảng ánh xạ, khóa hoặc dữ liệu bổ trợ | Xử lý cần liên kết bản ghi nhưng giới hạn người có thể nhận dạng |
| **Ẩn danh hóa** (*anonymization*) | Giảm khả năng nhận dạng tới mức phù hợp với bối cảnh và tiêu chuẩn áp dụng | Phải đánh giá rủi ro tái nhận dạng, không kết luận chỉ từ một thao tác | Bộ dữ liệu nghiên cứu/thống kê được chia sẻ có kiểm soát |

**Ví dụ:** thay email `lan@example.invalid` bằng `[REDACTED]` trong một bản log là redaction. Thay bằng `user_4ad7` để tiếp tục theo dõi sự kiện theo tài khoản thường là **pseudonymization**; token đó có thể bị liên kết hoặc giải mã qua kho ánh xạ. Mã hóa toàn bộ log giúp hạn chế người không có khóa đọc log, nhưng **không làm mất dữ liệu cá nhân** trong log sau khi được giải mã.

### 2.2. Kết quả được đánh giá theo từng bản sao

Một tài liệu đã redaction để công bố có thể không chứa thông tin nhạy cảm, nhưng bản gốc trong kho nội bộ vẫn còn nguyên. Vì vậy, cần phân biệt:

- **Dữ liệu gốc:** được giữ và bảo vệ theo mục đích, quyền truy cập và thời hạn lưu giữ riêng.
- **Bản đã redaction:** là sản phẩm riêng phải kiểm tra, phân quyền và ghi nhận phiên bản.
- **Bản trung gian:** file tạm, thumbnail, cache, bản nháp, log của công cụ xử lý, bản lưu tự động; các bản này có thể vẫn chứa dữ liệu gốc.

Không nên tuyên bố “đã xóa mọi dữ liệu cá nhân” chỉ vì đã xuất được một bản redaction. Quyền xóa dữ liệu và lưu giữ có phạm vi **toàn bộ vòng đời**, không chỉ sản phẩm phát hành.

## 3. Xác định thông tin cần redaction

Quy tắc redaction phải xuất phát từ **mục đích sử dụng và rủi ro**, thay vì chỉ dựa trên danh sách vài từ khóa.

| Nhóm dữ liệu | Ví dụ có thể xuất hiện trong log/tài liệu | Hướng xử lý mặc định |
|---|---|---|
| Thông tin xác thực | Mật khẩu, OTP, API key, refresh/access token, cookie phiên, khóa riêng | **Không thu thập hoặc ghi log**; nếu lỡ xuất hiện, redaction toàn bộ, đánh giá thay/thu hồi bí mật |
| Định danh trực tiếp | Họ tên, email, số điện thoại, địa chỉ, số giấy tờ, tài khoản | Loại khỏi bản không cần định danh; giữ chỉ khi có mục đích và quyền rõ ràng |
| Dữ liệu cá nhân nhạy cảm | Sức khỏe, tài chính, sinh trắc học, nội dung hỗ trợ nhạy cảm | Hạn chế đặc biệt; ưu tiên không đưa vào log hoặc tài liệu chia sẻ rộng |
| Thuộc tính có thể liên kết | IP, GPS, URL chứa mã, thiết bị, mốc thời gian chính xác, ID phiên | Đánh giá theo ngữ cảnh và khả năng ghép nguồn; có thể làm thô, xóa hoặc dùng mã thay thế |
| Văn bản tự do | Ghi chú chăm sóc khách hàng, đoạn chat, stack trace chứa tham số | Không ghi nguyên văn nếu không cần; kiểm tra cả cấu trúc lẫn nội dung |
| Thông tin nội bộ | Tên máy chủ, cấu hình, đường dẫn, cấu trúc hạ tầng, thông tin hợp đồng | Redaction theo phân loại và phạm vi chia sẻ, kể cả khi không là dữ liệu cá nhân |

**Một trường dữ liệu có thể thay đổi mức rủi ro theo ngữ cảnh.** Ví dụ, địa chỉ IP có thể phục vụ điều tra sự cố bảo mật nhưng cũng có thể liên kết tới cá nhân; URL tưởng vô hại có thể chứa mã đặt lịch, email trong query string hoặc token khôi phục mật khẩu.

Vì vậy hãy xác định ba yếu tố trước khi đặt quy tắc: **ai nhận đầu ra, đầu ra dùng để làm gì, và người nhận có thể kết hợp dữ liệu nào khác**.

## 4. Redaction trong log: ưu tiên ngăn ghi từ đầu

Log giúp quan sát hệ thống, chẩn đoán lỗi, đáp ứng điều tra và theo dõi vận hành. Nhưng việc ghi quá chi tiết có thể khiến hệ thống log trở thành **kho sao chép dữ liệu cá nhân** ngoài ý định ban đầu.

### 4.1. Bề mặt rò rỉ thường bị bỏ sót

- **Application log:** nội dung request/response, biến môi trường, đối tượng người dùng được serialize, stack trace, dòng debug.
- **Access log và reverse proxy:** đường dẫn URL, query string, header, IP, user-agent, referrer; token đôi khi bị đặt sai trong URL.
- **Distributed tracing / APM:** span attributes, baggage, exception tags, log gắn với trace và các request sample.
- **Database/audit log:** câu SQL chứa literal của người dùng, tham số truy vấn, kết quả, bản ghi trước/sau sửa đổi.
- **Hệ thống nền:** hàng đợi lỗi, dead-letter queue, scheduler, CI/CD, thông báo lỗi gửi chat/email, crash dump.
- **Bản xuất vận hành:** dashboard, ảnh chụp màn hình, file CSV tải xuống, log gửi nhà cung cấp quan sát bên ngoài.
- **Tầng thư viện:** client HTTP, SDK thanh toán, middleware xác thực hoặc logging framework có thể tự động ghi body/header khi bật debug.

Để bảo vệ xuyên suốt, cần biết dữ liệu **được tạo, sao chép, lưu, truy vấn và chuyển tiếp ở đâu**. Chỉ lọc ở cuối pipeline không thể đảm bảo những bản sao đã ghi từ trước biến mất.

### 4.2. Thứ tự ưu tiên kiểm soát

1. **Không tạo dữ liệu nhạy cảm trong log:** thiết kế sự kiện log tối thiểu và chỉ ghi các trường được cho phép (*allowlist*).
2. **Loại dữ liệu ở nguồn:** sửa nơi tạo log, middleware và cấu hình thư viện; không đưa request body, credential hoặc URL có query nhạy cảm vào log.
3. **Redaction tại điểm thu thập:** bộ lọc theo schema, trường nhạy cảm, quy tắc theo ngữ cảnh trước khi chuyển sang kho log.
4. **Kiểm soát tại nơi lưu trữ và hiển thị:** phân quyền, giới hạn thời hạn lưu, mã hóa, audit truy cập, chặn xuất dữ liệu không cần thiết.
5. **Đánh giá và giám sát:** kiểm tra log mẫu, phát hiện thay đổi schema, cảnh báo trên **số lượng trường nhạy cảm bị chặn**; tránh ghi lại chính giá trị đã phát hiện trong cảnh báo.

Cách làm ưu tiên là **thu thập ít ngay từ đầu**. Redaction ở collector hoặc dashboard là **lớp phòng vệ bổ sung** khi dữ liệu đã lỡ đến đó, nhưng khó xử lý mọi bản sao và mọi kiểu dữ liệu.

### 4.3. Ví dụ JSON: trước và sau khi tối thiểu hóa

Log nguy hiểm (dữ liệu minh họa giả định):

```json
{
  "event": "password_reset_requested",
  "request_url": "/reset?token=DEMO_RESET_TOKEN",
  "authorization": "Bearer DEMO_ACCESS_TOKEN",
  "email": "user@example.invalid",
  "client_ip": "203.0.113.10",
  "http_status": 200,
  "duration_ms": 32
}
```

Bản log an toàn hơn cho mục tiêu đo tỷ lệ và thời gian xử lý:

```json
{
  "event": "password_reset_requested",
  "route_template": "/reset",
  "request_id": "req_8e4e8c14a921",
  "http_status": 200,
  "duration_ms": 32
}
```

Ở ví dụ này, tên route dạng **template** được cấu hình sẵn, không lấy nguyên URL người dùng; `request_id` là mã ngẫu nhiên được hệ thống tạo, không phải email, session token hay ID tài khoản đổi tên. Nếu mục đích thực sự cần biết **số lượt theo khu vực**, hãy cân nhắc số liệu gộp thay vì ghi IP gốc.

Trong trường hợp một trường bắt buộc phải xuất hiện vì hợp đồng schema, có thể dùng:

```json
{
  "event": "password_reset_requested",
  "email": "[REDACTED]"
}
```

Tuy nhiên, **bỏ trường hoàn toàn** thường tốt hơn nếu không có hệ thống nào cần giá trị giả. Với token và mật khẩu, tránh “giữ 4 ký tự cuối” vì phần còn lại vẫn có thể hỗ trợ nhận diện hoặc tấn công.

### 4.4. Ví dụ Python: tạo log bằng danh sách trường cho phép

Đoạn mã sau minh họa một **hàm phát sự kiện có cấu trúc**. Nó buộc người gọi truyền route đã định nghĩa sẵn và mã yêu cầu có định dạng được kiểm soát. Các chuỗi do người dùng nhập không được đưa trực tiếp vào bản ghi.

```python
import json
import logging
import re

logger = logging.getLogger("app.events")

ALLOWED_EVENTS = {
    "password_reset_requested",
    "profile_lookup_failed",
}
ALLOWED_ROUTES = {
    "/reset",
    "/profiles/{profile_id}",
}

def log_http_outcome(
    *,
    event: str,
    route_template: str,
    request_id: str,
    http_status: int,
    duration_ms: int,
) -> None:
    # Chỉ chấp nhận giá trị do ứng dụng tạo và kiểm soát.
    if event not in ALLOWED_EVENTS:
        raise ValueError("Unknown event")
    if route_template not in ALLOWED_ROUTES:
        raise ValueError("Unknown route template")
    if not re.fullmatch(r"req_[0-9a-f]{12}", request_id):
        raise ValueError("Invalid request ID")
    if not (100 <= http_status <= 599):
        raise ValueError("Invalid HTTP status")
    if duration_ms < 0:
        raise ValueError("Invalid duration")

    record = {
        "event": event,
        "route_template": route_template,
        "request_id": request_id,
        "http_status": http_status,
        "duration_ms": duration_ms,
    }
    logger.info("%s", json.dumps(record, ensure_ascii=False))

log_http_outcome(
    event="password_reset_requested",
    route_template="/reset",
    request_id="req_8e4e8c14a921",
    http_status=200,
    duration_ms=32,
)
```

**Giới hạn của ví dụ:** đây là ví dụ về **thiết kế sự kiện log tối thiểu**, không phải một bộ redaction tổng quát. Cần xác minh các nguồn khác như access log, middleware, exception logger, APM và thư viện tích hợp. Trong hệ thống thật, nên có schema sự kiện, thư viện logging thống nhất, kiểm tra kiểu dữ liệu, cấu hình quyền truy cập và test tích hợp.

### 4.5. Khi nào cần bộ lọc redaction?

Có những trường hợp log từ thư viện hoặc dịch vụ ngoài không thể thiết kế lại ngay. Khi đó, dùng bộ lọc ở tầng ứng dụng hoặc collector:

- **Parse theo cấu trúc** trước: JSON, key/value, header, trường truy vấn, nested objects và arrays; ưu tiên redaction theo tên trường, kiểu và đường dẫn (*field path*).
- **Chuẩn hóa phù hợp** khi kiểm tra: biến thể viết hoa/thường, dữ liệu URL encoded, nội dung nhiều dòng. Không giải mã tùy tiện tất cả chuỗi nếu có thể tạo lỗi hoặc rủi ro mới.
- **Dùng biểu thức chính quy** cho kiểu thông tin có mẫu đủ đặc trưng như email hoặc một số mã định danh, nhưng xem đây là lớp hỗ trợ. Regex khó phát hiện tên, địa chỉ tự do, văn bản đa ngôn ngữ hoặc mã bí mật không có định dạng cố định.
- **Chọn hành vi khi lỗi (*fail-safe*):** nếu đầu vào không phân tích được và có khả năng chứa dữ liệu nhạy cảm, bỏ bản ghi, thay toàn bộ payload hoặc chuyển đến vùng xử lý hạn chế; không mặc định xuất nguyên văn vì parser thất bại.
- **Không làm mất tín hiệu chẩn đoán cần thiết:** giữ mã lỗi chuẩn, route template, loại ngoại lệ an toàn, thời lượng và correlation ID đã thiết kế đúng.

**Phòng vệ theo lớp:** lọc tự động không thay thế nguyên tắc không ghi bí mật từ nguồn. Một chuỗi bất kỳ trong `message` có thể chứa dữ liệu cá nhân dù tên trường là `message` — tên trường trông vô hại không chứng minh giá trị an toàn.

## 5. Redaction tài liệu: xóa nội dung, không chỉ che hình ảnh

Tài liệu có cấu trúc phức tạp hơn bản ghi văn bản. Trong PDF, DOCX, ảnh và các bản xuất, một chi tiết có thể tồn tại ở nhiều lớp.

### 5.1. Những nguồn dữ liệu ẩn trong tài liệu

| Loại tài liệu | Nội dung cần kiểm tra | Sai sót thường gặp |
|---|---|---|
| **PDF sinh từ văn bản** | Text layer, vector, ảnh, chú thích, form field, bookmark, liên kết, attachment, metadata | Vẽ hình chữ nhật đen lên trang nhưng vẫn copy/search được chữ |
| **PDF scan** | Pixel ảnh, lớp OCR ẩn, thumbnail, trang nhúng, metadata | Che ảnh hiển thị nhưng lớp OCR vẫn lưu nội dung |
| **DOCX / tài liệu cộng tác** | Nội dung hiển thị, comment, track changes, hidden text, header/footer, footnote, embedded objects, custom properties | Xóa đoạn trên trang nhưng lịch sử sửa đổi hoặc comment còn dữ liệu |
| **Bảng tính** | Sheet ẩn, hàng/cột ẩn, công thức, comment, named ranges, query connection, cached values | Ẩn cột chứa dữ liệu thay vì loại khỏi bản phát hành |
| **Ảnh / screenshot** | Pixel, thumbnail, EXIF/metadata, các phiên bản gốc trong ứng dụng hoặc thư mục xuất | Chèn lớp mờ không gộp, ảnh gốc vẫn có thể bị mở lại |
| **Bản trình chiếu** | Speaker notes, slide ẩn, comment, hình ảnh gốc, đối tượng ngoài khung nhìn, metadata | Chỉ xem chế độ trình chiếu rồi kết luận không còn thông tin |

**Hiệu ứng blur không phải bảo đảm redaction.** Tùy thuật toán, độ phân giải, kích thước chữ và khả năng có bản sao, nội dung đã làm mờ có thể vẫn được suy đoán. Với thông tin nhạy cảm, nên **loại bỏ nội dung** hoặc thay vùng ảnh bằng phần nền đồng nhất trong bản xuất cuối, rồi xác minh.

### 5.2. Quy trình redaction tài liệu đáng tin cậy

```mermaid
flowchart TD
    A["Xác định đối tượng nhận và mục đích"] --> B["Phân loại nội dung cần giữ, xóa hoặc hạn chế"]
    B --> C["Tạo bản làm việc có kiểm soát từ nguồn gốc"]
    C --> D["Áp dụng redaction bằng công cụ hỗ trợ xóa nội dung thực"]
    D --> E["Xử lý metadata, lớp ẩn, chú thích và tệp nhúng"]
    E --> F["Xuất bản phát hành riêng"]
    F --> G["Kiểm tra trực quan + kiểm tra nội dung trích xuất"]
    G --> H{"Còn dấu vết hoặc có lỗi?"}
    H -- "Có" --> D
    H -- "Không" --> I["Phê duyệt và phân phối theo quyền"]
    I --> J["Kiểm soát phiên bản, lưu giữ và xóa"]
```

**Bước 1 — Xác định phạm vi.** Ghi rõ người nhận, mục đích, trường cần giữ, nội dung cần xóa và căn cứ xử lý. Không redaction theo trực giác; ví dụ, một đối tác có thể cần mã giao dịch để khớp hồ sơ nhưng không cần tên và địa chỉ khách hàng.

**Bước 2 — Kiểm soát bản gốc.** Giữ nguồn ở không gian phân quyền; làm trên bản sao thao tác phù hợp. Hạn chế đồng bộ tự động tới dịch vụ ngoài và công cụ trực tuyến không được phê duyệt.

**Bước 3 — Áp dụng công cụ chuyên dụng.** Dùng chức năng **redact/apply redactions** thực sự loại bỏ văn bản và đồ họa dưới vùng chọn. Với PDF phải xem xét cả annotation, form, tệp đính kèm, hình ảnh và text layer. Đừng chỉ thêm hộp màu hoặc dùng highlight đen.

**Bước 4 — Dọn dữ liệu ẩn.** Kiểm tra lịch sử sửa đổi, comment, metadata tác giả, phiên bản nhúng, notes, hidden objects, liên kết, alt text và tên file. Khi tài liệu có nguồn DOCX/PPTX, hãy xử lý thông tin ẩn ở **nguồn** trước khi xuất PDF hoặc dùng quy trình xuất đã được xác minh.

**Bước 5 — Xác minh bản cuối.** Mở bằng trình xem độc lập; thử tìm kiếm, sao chép, trích xuất văn bản và đọc metadata trên chính tệp phát hành. Với trang scan, kiểm tra cả hình ảnh và lớp OCR. Quan sát tất cả trang, kể cả trang không nằm trong mục lục hoặc trang đính kèm.

**Bước 6 — Phát hành và lưu vết.** Phê duyệt đầu ra, đặt quyền người nhận, ghi phiên bản, thời điểm, quy tắc redaction và người kiểm tra. Xóa bản trung gian không còn cần và quản lý thời gian lưu trữ bản gốc theo lịch/căn cứ áp dụng.

**Chú ý:** Việc “in thành PDF” hoặc “flatten” không tự bảo đảm an toàn. Tùy công cụ, nội dung có thể vẫn tồn tại ở lớp khác hoặc trong tệp đính kèm; cần kiểm tra đầu ra thật.

### 5.3. Minh họa: báo cáo PDF gửi nhà cung cấp

Một báo cáo điều tra sự cố có nội dung:

> Ngày 12/09, khách hàng Nguyễn A (email: user@example.invalid) báo lỗi giao dịch. Truy vết yêu cầu cho thấy mã lỗi `PAYMENT_TIMEOUT` tại dịch vụ thanh toán. Đội kỹ thuật đã điều chỉnh cấu hình kết nối.

Nhà cung cấp chỉ cần hiểu **mã lỗi, dịch vụ liên quan và biện pháp kỹ thuật**. Bản phát hành nên có dạng:

> Ngày 12/09, một khách hàng báo lỗi giao dịch. Truy vết yêu cầu cho thấy mã lỗi `PAYMENT_TIMEOUT` tại dịch vụ thanh toán. Đội kỹ thuật đã điều chỉnh cấu hình kết nối.

Nếu trong phần phụ lục còn ảnh chụp màn hình chứa email, hoặc comment trong DOCX còn tên khách hàng, bản PDF **chưa được redaction đầy đủ**. Cần kiểm tra mọi phần liên quan đến bản phát hành, không chỉ đoạn văn chính.

## 6. Một số quyết định thiết kế khó

### 6.1. Redaction toàn bộ hay chỉ che một phần?

**Redaction toàn bộ** phù hợp với mật khẩu, khóa, token truy cập, OTP, dữ liệu rất nhạy cảm không phục vụ mục đích nhận diện. **Che một phần** có thể hữu ích cho bộ phận hỗ trợ khi người dùng được phép xác nhận tài khoản bằng vài ký tự cuối, nhưng phần còn lại vẫn là thông tin và có thể kết hợp với dữ liệu khác.

Ví dụ, giữ bốn số cuối của số tài khoản trong giao diện được phân quyền **không phải** là lựa chọn mặc định cho log xuất tới kho phân tích chung. Quyết định phải xét cách kẻ tấn công có thể kết hợp bốn số, người nhận, tần suất và các trường khác.

### 6.2. Có nên thay email bằng hash?

Hash thông thường của email có thể bị đối chiếu bằng danh sách email dự đoán. Với miền giá trị nhỏ hoặc dễ đoán, băm **không tương đương redaction**. Nếu cần đối chiếu người dùng giữa các sự kiện, hãy đánh giá một định danh được tạo riêng cho mục đích đó, lưu bảng ánh xạ có phân quyền hoặc cơ chế dùng khóa phù hợp; đồng thời xem đó là **dữ liệu có thể liên kết tới cá nhân**, không mặc nhiên ẩn danh.

Nếu mục tiêu chỉ là đếm số lần thất bại theo mã lỗi, **không cần một định danh ổn định**.

### 6.3. Redaction tại giao diện có đủ không?

Không. Một ứng dụng có thể hiển thị `[REDACTED]` ở bảng điều khiển nhưng API vẫn trả đầy đủ dữ liệu; trình duyệt, mạng nội bộ, bản CSV export hoặc kho tìm kiếm vẫn chứa thông tin. **Giấu nội dung trong UI** là một kiểm soát hiển thị; redaction đầu ra yêu cầu dữ liệu nhạy cảm không có trong payload mà người nhận có thể truy cập.

### 6.4. Có cần giữ dấu rằng nội dung đã bị xóa?

Tùy mục đích. Ký hiệu `[REDACTED]` giúp người đọc thấy có nội dung bị loại, nhưng nó có thể tiết lộ rằng trường đó từng tồn tại. Với dữ liệu thống kê và log chuẩn, **bỏ trường** có thể phù hợp hơn. Với tài liệu pháp lý hoặc báo cáo cần giải thích mức độ biên tập, một nhãn như `[Thông tin cá nhân đã được loại bỏ]` có thể cần thiết. Không nên để độ dài nhãn phản ánh độ dài bí mật.

### 6.5. Còn thông tin tương quan sau redaction không?

Có thể. Nếu giữ route duy nhất, mốc thời gian đến mili giây, vị trí hẹp và một sự kiện hiếm, người nhận vẫn có thể liên kết để tìm cá nhân dù không có tên. Cần đánh giá **đầu ra tổng thể**, có thể làm thô thời gian, gộp nhóm, bỏ trường hoặc giới hạn người nhận. Redaction một trường không đảm bảo toàn bộ tập dữ liệu đã ẩn danh.

## 7. Kiến trúc tham khảo cho hệ thống quan sát

```mermaid
flowchart LR
    A["Ứng dụng"] --> B["Logger theo schema tối thiểu"]
    B --> C["Bộ lọc + kiểm tra trường nhạy cảm"]
    C --> D["Collector bảo vệ đường truyền"]
    D --> E["Kho log có RBAC và thời hạn lưu"]
    E --> F["Dashboard/Export theo quyền"]
    G["Proxy, APM, DB, SDK"] --> H["Cấu hình loại trường nhạy cảm ở từng nguồn"]
    H --> C
    I["Giám sát vi phạm và thử nghiệm"] --> B
    I --> C
    I --> E
```

Các nguyên tắc triển khai:

- **Phân quyền theo nhu cầu:** chỉ cho người vận hành đọc log của dịch vụ và thời kỳ cần thiết; kiểm soát API truy vấn và chức năng export.
- **Phân loại và tách vùng:** log kỹ thuật thường, log bảo mật phục vụ điều tra và tài liệu chứa thông tin cá nhân có chính sách quyền/lưu giữ khác nhau. Không mở rộng truy cập chỉ để tiện tìm lỗi.
- **Giới hạn lưu giữ:** quy định TTL cho log, index, snapshot, bản sao, dead-letter queue, bản export, môi trường staging; thời hạn phải dựa trên nhu cầu thực tế và yêu cầu áp dụng.
- **Mã hóa khi truyền và khi lưu:** cần thiết để giảm rủi ro truy cập trái phép nhưng không thay thế redaction vì người có quyền giải mã vẫn xem được dữ liệu.
- **Theo dõi thay đổi schema:** khi nhóm phát triển thêm trường vào event hoặc SDK thay đổi cấu hình, kiểm tra liệu trường mới có chứa thông tin cần loại bỏ không.
- **Lưu vết truy cập:** ghi ai tra cứu, xuất hoặc chia sẻ log/tài liệu; audit log cũng phải được thiết kế tránh lộ dữ liệu cá nhân.
- **Quy trình xử lý thất bại:** nếu bộ lọc không chạy, ưu tiên ngừng phát tán trường rủi ro, giảm mức độ log hoặc chuyển sự kiện sang xử lý hạn chế.

## 8. Kiểm thử redaction: đo bằng khả năng tìm lại dữ liệu

Một bản phát hành không an toàn chỉ vì trông có vẻ đã bị che. Cần kiểm chứng ở các lớp mà người nhận thực sự có thể truy cập.

### 8.1. Bộ ca kiểm thử tối thiểu

| Ca kiểm thử | Điều cần xác minh |
|---|---|
| Trường JSON lồng nhau, mảng, key khác chữ hoa/thường | Không còn trường nhạy cảm ở mọi nhánh cần xử lý |
| Query string, URL encoded, header, cookie | Token/định danh không đi vào access log, error log hoặc trace |
| Chuỗi tự do đa ngôn ngữ, nhiều dòng | Phát hiện nội dung nhạy cảm hoặc chặn toàn bộ trường không tin cậy |
| Exception và log thư viện khi bật debug | Stack trace, thông báo lỗi, middleware không lộ body hay header |
| Tệp PDF có vùng che, bookmark, form và metadata | Không tìm/copy/trích xuất được nội dung redaction; metadata đã dọn |
| PDF scan có lớp OCR | Không lộ thông tin qua pixel gốc hoặc OCR ẩn |
| DOCX có track changes, comment, header/footer | Bản phát hành không chứa phiên bản/ý kiến hoặc trường ẩn nhạy cảm |
| Ảnh, screenshot, thumbnail, export | Bản phân phối thật không còn pixel và metadata nhạy cảm |
| Nhiều bảng báo cáo hoặc nhiều phiên bản | Không suy được nội dung bị che bằng so sánh chênh lệch |
| Collector lỗi, schema thay đổi hoặc đầu vào bất thường | Không tự động phát tán dữ liệu gốc |
| Kho log, snapshot, index và bản export cũ | Quyền truy cập, thời hạn lưu và cách dọn dấu vết được xác định |

Nên dùng **giá trị thử nghiệm hoàn toàn giả** hoặc dấu hiệu kiểm thử (*canary*) do nhóm tự tạo, ví dụ `TEST_SECRET_DO_NOT_LOG_01`, để thử phát hiện rò rỉ trong pipeline. Đừng dùng thông tin cá nhân hoặc credential đang hoạt động để thử bộ lọc.

### 8.2. Các bước kiểm tra một bản PDF được redaction

1. Kiểm tra **tệp xuất cuối cùng**, không chỉ file đang mở trong editor.
2. Mở bằng một trình xem khác và quan sát mọi trang.
3. Tìm kiếm/copy text ở vị trí bị che; thử trích xuất nội dung văn bản từ tệp.
4. Kiểm tra annotation, comment, form, embedded files, bookmark, hyperlink, metadata và lớp OCR nếu có.
5. Với nội dung hình ảnh, kiểm tra pixel còn sót và các hình/thumbnail nhúng.
6. So sánh với danh sách chi tiết cần loại bỏ; chỉ phát hành sau khi người kiểm tra xác nhận.

Không một cách kiểm tra đơn lẻ nào bảo đảm phát hiện mọi đường phục hồi. Với dữ liệu có rủi ro cao, sử dụng **quy trình và công cụ được tổ chức kiểm chứng**, có thể yêu cầu đánh giá độc lập trước khi công bố.

### 8.3. Chỉ số vận hành hữu ích

- **Tỷ lệ sự kiện tuân thủ schema** và số lượng sự kiện bị chặn do trường lạ.
- **Số lần phát hiện mẫu nhạy cảm** trong pipeline sau bước lọc nguồn (không ghi lại nội dung mẫu).
- **Tỷ lệ tài liệu đạt kiểm tra nội dung ẩn** trước phát hành.
- **Số bộ xuất còn tồn tại quá thời hạn**, số lần cấp quyền ngoại lệ và số sự cố lộ dữ liệu.
- **Tác động đến chẩn đoán:** số trường hợp log bị thiếu tín hiệu cần thiết; dùng chỉ số này để cải thiện sự kiện chuẩn thay vì bật ghi payload gốc.

Các chỉ số nên được theo dõi theo **phiên bản cấu hình redaction**, vì thay đổi một quy tắc có thể làm tăng sai sót hoặc khiến ứng dụng khó chẩn đoán.

## 9. Khi phát hiện dữ liệu nhạy cảm đã lọt vào log hoặc tài liệu

Giả sử một token truy cập bị ghi vào application log và log được chuyển tới nền tảng giám sát. Chỉ thêm quy tắc redaction từ thời điểm hiện tại **chưa xử lý bản ghi đã tồn tại**.

Quy trình ứng phó tham khảo:

1. **Chặn phát sinh mới:** sửa nguồn log hoặc cấu hình collector; giảm log debug nếu cần.
2. **Đánh giá phạm vi:** xác định hệ thống nhận, kho lưu, index, export, bản sao, tích hợp đối tác, thời gian tồn tại và ai đã truy cập.
3. **Giảm thiểu tức thời:** thu hồi/đổi token hoặc credential bị lộ theo mức rủi ro; giới hạn quyền truy cập đến dữ liệu đã lưu.
4. **Dọn dấu vết theo khả năng thực tế:** xóa hoặc tái tạo index/bản xuất, xử lý cache và bản sao; xác minh theo cơ chế lưu giữ của từng hệ thống. Không tuyên bố xóa toàn diện nếu vẫn còn sao lưu phải giữ.
5. **Đánh giá nghĩa vụ:** kích hoạt quy trình xử lý sự cố và xác định có cần thông báo, lập biên bản, đánh giá tác động hoặc thực hiện quyền chủ thể dữ liệu theo pháp luật và chính sách áp dụng hay không.
6. **Phòng ngừa tái diễn:** thêm test, quy tắc cấu hình, kiểm tra pull request và giám sát phát hiện rò rỉ không chứa bí mật thật.

Với tài liệu gửi nhầm có dữ liệu bị che không đúng, cần đánh giá **bản đã gửi có thể bị khôi phục nội dung nào**, người nhận nào đã tải và nơi có thể có bản sao. Gửi lại tệp đúng là cần thiết nhưng không tự động thu hồi tệp sai.

## 10. Gắn redaction với Privacy by Design và quản trị dữ liệu

Redaction là một **kiểm soát kỹ thuật trong chiến lược bảo vệ quyền riêng tư**, không thay thế các quyết định về thu thập, pháp lý và vòng đời.

| Giai đoạn | Câu hỏi quản trị | Ứng dụng redaction |
|---|---|---|
| **Xác định mục đích** | Vì sao cần log/tài liệu này? | Chỉ giữ thông tin phục vụ vận hành, kiểm toán hoặc trao đổi đã xác định |
| **Thu thập tối thiểu** | Trường nào không nên đi vào hệ thống quan sát? | Allowlist event, loại request body và credential ở nguồn |
| **Minh bạch và quyền chủ thể** | Dữ liệu được dùng và chia sẻ ra sao? | Mô tả đúng việc xử lý, hỗ trợ tra cứu/xóa khi quy định áp dụng |
| **Lưu trữ và truy cập** | Ai được xem và giữ trong bao lâu? | RBAC, encryption, giới hạn truy cập, TTL, audit |
| **Chia sẻ / xuất bản** | Người nhận cần những gì và có khả năng kết hợp với nguồn nào? | Tạo bản phát hành đã redaction và kiểm chứng nội dung ẩn |
| **Đánh giá tác động quyền riêng tư** | Còn rủi ro tái nhận dạng hoặc suy luận nào? | Thử các kịch bản liên kết, log nhiều nguồn, tài liệu có metadata |
| **Xóa và kết thúc mục đích** | Bản gốc, cache, bản xuất và bản sao có còn cần không? | Xác định và xử lý từng nơi lưu thay vì chỉ thay đổi giao diện hiển thị |

Một mô hình quản trị tốt sẽ ghi rõ **quy tắc phân loại**, người duyệt, mã phiên bản bộ lọc, kết quả test, phạm vi người nhận và lịch xem xét lại. Không nên giả định rằng một tài liệu đã redaction theo mục đích nội bộ sẽ an toàn khi công bố công khai.

## 11. Tình huống tổng hợp: phân tích lỗi xác thực và gửi báo cáo đối tác

**Bối cảnh:** hệ thống đăng nhập gặp lỗi ngắt quãng. Nhóm vận hành muốn biết tỷ lệ lỗi theo route, loại lỗi và phiên bản dịch vụ. Đối tác tích hợp cũng cần báo cáo kỹ thuật để hỗ trợ điều tra.

**Rủi ro:** log đang ghi toàn bộ URL và đôi khi header xác thực; báo cáo sự cố có ảnh chụp màn hình chứa email người dùng; bản PDF xuất từ tài liệu có comment còn tên khách hàng.

**Thiết kế phù hợp:**

1. Sửa middleware để ghi **route template, error code, service version, request ID sinh ngẫu nhiên và duration**, đồng thời loại request body và header xác thực.
2. Cấu hình access log, tracing, APM và thư viện liên quan không thu thập token; collector kiểm tra quy tắc bổ sung và không phát nguyên văn payload lỗi.
3. Đối với bản ghi cũ có thể chứa token, xử lý như sự cố lộ dữ liệu: xác định phạm vi, giới hạn truy cập và thu hồi bí mật nếu cần.
4. Chuẩn bị báo cáo cho đối tác từ sự kiện đã tối thiểu hóa; trong tài liệu loại tên, email, ảnh và comment không phục vụ việc phân tích.
5. Dùng tính năng redaction đúng nghĩa cho PDF; xác minh text layer, metadata, attachment và bản xuất cuối trước khi gửi.
6. Đặt quyền, hạn sử dụng, yêu cầu lưu giữ/xóa theo thỏa thuận và ghi lại kết quả đánh giá.

**Bài học:** cùng một sự cố có thể làm rò dữ liệu qua **log kỹ thuật và tài liệu con người tạo ra**. Phải bảo vệ cả hai đường, bởi một đường an toàn không bù được đường còn lại.

## 12. Checklist triển khai

- [ ] Đã liệt kê hệ thống tạo log, trace, crash report, dữ liệu export và công cụ chia sẻ tài liệu.
- [ ] Đã mô tả người nhận, mục đích, loại dữ liệu có thể lộ và khả năng liên kết từ nguồn ngoài.
- [ ] Log dùng schema tối thiểu, không ghi credential, request body hoặc thông tin cá nhân không cần thiết.
- [ ] Bộ lọc xử lý được trường lồng nhau, URL/header, chuỗi tự do và tình huống lỗi parser phù hợp với bối cảnh.
- [ ] Log đã lưu có phân quyền, mã hóa, thời hạn lưu và cách xử lý bản export/index/snapshot.
- [ ] Tài liệu sử dụng quy trình redaction thực sự xóa nội dung trong bản phát hành, không chỉ vẽ lớp che.
- [ ] Đã kiểm tra comment, revision, metadata, attachment, thumbnail, OCR và đối tượng ẩn nếu định dạng có hỗ trợ.
- [ ] Đã thử tìm/copy/trích xuất dữ liệu bị che trên **tệp cuối** bằng cách độc lập.
- [ ] Đã xem xét rủi ro nhận dạng còn lại khi kết hợp các thuộc tính không bị che.
- [ ] Đã có người duyệt, dấu vết phiên bản, quy trình báo cáo sai sót và lịch kiểm tra lại.
- [ ] Đã áp dụng nguyên tắc thu thập tối thiểu, minh bạch, quyền chủ thể, lưu giữ và xóa dữ liệu theo quy trình.

## 13. Tự kiểm tra

**Câu 1.** Một dịch vụ đổi mọi giá trị `Authorization` trong JSON log thành `[REDACTED]`, nhưng reverse proxy vẫn ghi query parameter `access_token`. Hệ thống đã bảo vệ đủ chưa?

**Gợi ý:** Chưa. Redaction ở một lớp không kiểm soát access log tại proxy. Phải loại token khỏi URL nếu có thể, sửa nguồn phát và cấu hình các lớp thu thập liên quan, xử lý cả các bản ghi lịch sử đã lộ.

**Câu 2.** Một nhân viên che số giấy tờ trong PDF bằng hình chữ nhật màu đen. Người nhận vẫn tìm kiếm được số đó trong PDF. Vì sao?

**Gợi ý:** Hình chữ nhật chỉ nằm ở lớp hiển thị. Văn bản hoặc lớp OCR gốc vẫn tồn tại. Cần công cụ **áp dụng redaction để xóa nội dung** và xác minh bản xuất thực tế.

**Câu 3.** Một log chỉ chứa hash email. Có thể coi log này là vô danh và công bố công khai không?

**Gợi ý:** Không. Email có thể bị đoán và hash để đối chiếu; đồng thời các trường thời gian, route, IP và chuỗi sự kiện có thể liên kết. Cần đánh giá lại mục đích, quyền chia sẻ và nguy cơ tái nhận dạng.

**Câu 4.** Vì sao nên ghi `route_template="/users/{id}"` thay vì URL `/users/48219?phone=...`?

**Gợi ý:** Route template giữ thông tin cần cho chẩn đoán tuyến API mà loại mã người dùng và query có thể chứa dữ liệu cá nhân. Điều này giúp giảm thu thập từ nguồn.

**Câu 5.** Một tổ chức đã sửa quy tắc redaction hôm nay. Có thể kết luận tất cả dữ liệu cũ đã an toàn không?

**Gợi ý:** Không. Log cũ, bản export, index, snapshot, file đính kèm, tài liệu gửi đi và backup vẫn có thể lưu nội dung trước khi sửa. Phải đánh giá vòng đời, phạm vi tiếp cận và xử lý theo quy trình ứng phó.

### Ghi nhớ cốt lõi

**Redaction hiệu quả là loại bỏ thông tin không cần thiết khỏi bản đầu ra thật, tại đúng điểm trong vòng đời dữ liệu, rồi xác minh không còn đường truy hồi hợp lý từ bản đó.** Với log, ưu tiên **không ghi từ nguồn** và dùng redaction như phòng vệ bổ sung. Với tài liệu, phải xóa nội dung dưới lớp che và dữ liệu ẩn; việc bôi đen bằng mắt không đủ. Mọi quyết định đều phải gắn với **mục đích, người nhận, quyền truy cập, lưu giữ, xóa và rủi ro riêng tư còn lại**.
