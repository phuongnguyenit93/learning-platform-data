# Che thông tin nhạy cảm trong log và bằng chứng lỗi

Log và bằng chứng lỗi giúp nhóm kiểm thử giải thích điều gì đã xảy ra, tái hiện lỗi và xác minh bản sửa. Tuy nhiên, những dữ liệu này cũng có thể chứa mật khẩu, token, cookie phiên, khóa API, thông tin cá nhân, dữ liệu khách hàng hoặc nội dung nội bộ. Một dòng log được lưu trong CI, ảnh chụp màn hình đính kèm ticket hay tệp HAR chia sẻ trong nhóm đều có thể trở thành nơi rò rỉ thông tin nếu không được kiểm soát.

Trong module **VALIDATION_TESTING_EXECUTION_AND_MAINTENANCE**, bảo vệ log và bằng chứng là một phần của quy trình vận hành kiểm thử. Nhóm cần giữ lại đủ thông tin kỹ thuật để chẩn đoán, đồng thời hạn chế dữ liệu nhạy cảm ngay từ lúc thu thập, xử lý trước khi lưu hoặc chia sẻ, quản lý quyền truy cập và thời hạn lưu giữ. Mục tiêu là bằng chứng vẫn hữu ích, có thể truy vết và tái lập mà không làm lộ bí mật hoặc dữ liệu không cần thiết.

## 1. Vì sao log và bằng chứng kiểm thử có thể làm lộ dữ liệu

Thông tin nhạy cảm thường xuất hiện ngoài dự kiến. Một test thất bại có thể in toàn bộ request để hỗ trợ debug; framework có thể ghi giá trị biến trong assertion; trình duyệt có thể lưu cookie trong HAR; hoặc một ảnh chụp màn hình có thể hiển thị email và thông tin tài khoản. Dữ liệu còn có thể nằm trong stack trace, tên tệp, tham số dòng lệnh, biến môi trường, nội dung fixture, báo cáo XML, trace phân tán và artifact của pipeline.

Các nguồn phổ biến gồm:

- **Log ứng dụng và test runner:** request/response, header, query string, exception message, giá trị cấu hình, câu lệnh SQL và dữ liệu fixture.
- **Log CI/CD:** lệnh shell, biến môi trường, output của script, tham số build, tên branch và nội dung artifact.
- **Ảnh và video:** màn hình đăng nhập, trang hồ sơ, dữ liệu khách hàng, thông báo trình duyệt, URL hoặc cửa sổ terminal.
- **Tệp HAR và network trace:** Authorization header, cookie, token trong URL, request/response body và dữ liệu truyền giữa các dịch vụ.
- **Báo cáo kiểm thử:** tên người dùng, tham số test, assertion diff, stdout/stderr, snapshot và dữ liệu đính kèm.
- **Trace, crash dump và diagnostic bundle:** thuộc tính span, payload, bộ nhớ tiến trình, đường dẫn nội bộ và thông tin môi trường.

Rủi ro không chỉ đến từ người ngoài. Người có quyền đọc log rộng hơn quyền truy cập hệ thống sản xuất có thể vô tình nhận được dữ liệu mà họ không cần cho công việc. Artifact có thể được sao chép sang ticket, chat, kho lưu trữ hoặc máy cá nhân; sau đó việc thu hồi và xóa mọi bản sao trở nên khó khăn.

## 2. Nhận diện và phân loại thông tin cần bảo vệ

Trước khi thiết kế bộ lọc, nhóm cần xác định loại dữ liệu có thể xuất hiện trong từng nguồn bằng chứng. Chính sách phân loại của tổ chức là căn cứ chính; bảng dưới đây là gợi ý để lập danh mục kiểm tra.

| Nhóm dữ liệu | Ví dụ | Cách xử lý mặc định |
|---|---|---|
| Bí mật xác thực | Password, API key, access token, refresh token, private key, client secret | Không ghi log; nếu xuất hiện thì che toàn bộ và xử lý như sự cố lộ bí mật. |
| Thông tin phiên | Cookie, session ID, CSRF token, Authorization header | Loại bỏ khỏi log và artifact chia sẻ; không dùng lại phiên trong bằng chứng. |
| Dữ liệu cá nhân | Họ tên, email, số điện thoại, địa chỉ, mã định danh | Dùng dữ liệu tổng hợp hoặc giả lập; chỉ giữ phần tối thiểu cần chẩn đoán. |
| Dữ liệu tài chính | Số thẻ, tài khoản, giao dịch, thông tin thanh toán | Không ghi dữ liệu đầy đủ; dùng dữ liệu test giả và che theo chính sách. |
| Dữ liệu khách hàng hoặc nghiệp vụ | Hồ sơ, đơn hàng, nội dung trao đổi, hợp đồng | Giảm thiểu, giả danh hoặc tổng hợp; giới hạn quyền và thời hạn lưu. |
| Thông tin nội bộ | Hostname, địa chỉ nội bộ, tên dự án, đường dẫn, topology | Phân loại theo chính sách; chỉ chia sẻ khi cần cho người nhận. |
| Dữ liệu kỹ thuật có thể trở thành bí mật | URL có credential, query parameter chứa token, command line, biến môi trường | Làm sạch trước khi lưu; tránh ghi toàn bộ cấu hình hoặc payload. |

Không phải mọi giá trị định danh đều là bí mật trong mọi tình huống. Một `run_id` ngẫu nhiên có thể hữu ích để truy vết; một email thật có thể là dữ liệu cá nhân; một hostname nội bộ có thể được xem là thông tin hạn chế. Vì vậy, hãy đánh giá theo mục đích, khả năng liên kết với cá nhân/hệ thống và chính sách dữ liệu áp dụng.

Một cách thực tế là lập **bản đồ dữ liệu bằng chứng** cho từng loại test: nguồn nào tạo ra log, trường nào được ghi, nơi lưu, nhóm nào đọc và khi nào xóa. Bản đồ này giúp nhóm tìm đúng điểm cần kiểm soát thay vì chỉ dựa vào một bộ lọc cuối pipeline.

## 3. Phân biệt loại bỏ, che, giả danh và ẩn danh

Các kỹ thuật xử lý dữ liệu có mục đích khác nhau. Chọn sai kỹ thuật có thể làm bằng chứng vẫn nhận diện được người dùng hoặc mất thông tin cần thiết.

| Kỹ thuật | Cách hoạt động | Khi phù hợp | Giới hạn |
|---|---|---|---|
| Loại bỏ (redaction/removal) | Xóa trường hoặc thay bằng nhãn như `[REDACTED]` | Bí mật xác thực, cookie, payload không cần thiết | Có thể làm mất dữ liệu giúp điều tra nếu áp dụng quá rộng. |
| Che một phần (masking) | Chỉ giữ một phần giá trị, ví dụ `***1234` | Khi cần phân biệt bản ghi hoặc hỗ trợ đối chiếu theo chính sách | Phần còn lại vẫn có thể nhận diện; không phù hợp với mọi loại bí mật. |
| Giả danh (pseudonymization) | Thay định danh bằng mã thay thế có thể liên kết qua bảng ánh xạ hoặc khóa | Theo dõi cùng một thực thể qua nhiều sự kiện khi được phép | Dữ liệu vẫn có thể được liên kết lại; bảng ánh xạ và khóa phải được bảo vệ. |
| Tổng hợp (aggregation) | Chỉ lưu số lượng, tỷ lệ hoặc nhóm thống kê | Báo cáo xu hướng và chất lượng | Không hỗ trợ điều tra từng bản ghi; nhóm quá nhỏ có thể vẫn tiết lộ thông tin. |
| Ẩn danh (anonymization) | Biến đổi để không còn khả năng nhận diện hợp lý theo mô hình đe dọa | Chia sẻ dữ liệu phục vụ phân tích khi đã đánh giá đầy đủ | Khó bảo đảm tuyệt đối; dữ liệu kết hợp có thể tái nhận diện. |

Che một phần không tự động biến dữ liệu thành vô danh. Ví dụ, bốn chữ số cuối của số điện thoại kết hợp với thời gian và địa điểm có thể đủ để suy ra một người. Tương tự, băm một email bằng SHA-256 không nhất thiết ẩn danh vì không gian email có thể được đoán và băm trước để đối chiếu. Nếu cần mã ổn định để liên kết sự kiện, hãy dùng cơ chế giả danh được quản lý, chẳng hạn HMAC với khóa được bảo vệ, và chỉ trong phạm vi được phê duyệt.

Với token, mật khẩu và khóa bí mật, quy tắc an toàn thường là loại bỏ hoàn toàn. Không giữ vài ký tự đầu hoặc cuối nếu chúng có thể hỗ trợ đoán, xác nhận hoặc khai thác bí mật. Nếu cần biết credential nào đã được dùng, hãy ghi tên secret reference hoặc phiên bản secret trong kho quản lý bí mật, không ghi giá trị bí mật.

## 4. Thiết kế logging an toàn từ đầu

Biện pháp hiệu quả nhất là giới hạn những gì được ghi. Một hệ thống logging an toàn nên dùng sự kiện có cấu trúc và danh sách trường được phép, thay vì ghi nguyên request, response hoặc object tùy ý.

### Chỉ ghi trường cần cho chẩn đoán

Một sự kiện test thất bại thường có thể gồm:

- `event_name`: loại sự kiện, ví dụ `test_failed`.
- `run_id`, `job_id`, `test_id`: định danh lần chạy và test.
- `commit_sha`, `environment`: phiên bản mã nguồn và môi trường.
- `status`, `error_code`: trạng thái và mã lỗi đã chuẩn hóa.
- `duration_ms`: thời lượng thực thi.
- `correlation_id`: mã tương quan không chứa dữ liệu bí mật.
- `occurred_at`: thời điểm sự kiện.

Không tự động thêm toàn bộ biến môi trường, request header, cookie, body, object người dùng hoặc cấu hình ứng dụng vào sự kiện. Nếu cần thêm trường mới, hãy xác định mục đích, phân loại dữ liệu, người đọc và thời hạn lưu trước khi triển khai.

Ví dụ về sự kiện có cấu trúc:

```json
{
  "event_name": "test_failed",
  "run_id": "run-8f21",
  "job_id": "job-api-03",
  "test_id": "payment.authorization.denied",
  "commit_sha": "a1b2c3d4",
  "environment": "staging",
  "status": "failed",
  "error_code": "HTTP_403",
  "duration_ms": 842,
  "correlation_id": "corr-71bd",
  "occurred_at": "2026-12-11T06:15:00Z"
}
```

Ví dụ này dùng các giá trị giả. Nó cho phép tìm lần chạy, test và lỗi liên quan mà không cần lưu access token, thông tin thanh toán hoặc nội dung request.

### Tránh ghi dữ liệu thô từ exception

Exception message và stack trace rất hữu ích nhưng có thể chứa URL với credential, câu lệnh SQL có giá trị thực, đường dẫn chứa tên người dùng hoặc payload. Ưu tiên ghi loại exception, mã lỗi, vị trí mã nguồn và correlation ID. Nếu cần stack trace, hãy kiểm tra framework, áp dụng bộ lọc ở điểm xuất log và giới hạn quyền đọc.

Không nên cho rằng mọi thư viện đều tự che bí mật. Một thư viện HTTP có thể ghi request header ở mức debug; một assertion có thể in cả hai object; một framework có thể ghi tham số test vào report. Cần kiểm tra cấu hình logging ở từng dependency và tắt các chế độ dump toàn bộ payload trong môi trường có dữ liệu nhạy cảm.

### Ví dụ lọc sự kiện theo allowlist

Đoạn Python sau minh họa cách chỉ phát ra các trường đã duyệt. Đây là lớp bảo vệ bổ sung ở biên logging; nó không thay thế việc thiết kế dữ liệu an toàn tại nguồn.

```python
import json
import logging

logger = logging.getLogger("test.events")

ALLOWED_FIELDS = {
    "event_name",
    "run_id",
    "job_id",
    "test_id",
    "commit_sha",
    "environment",
    "status",
    "error_code",
    "duration_ms",
    "correlation_id",
    "occurred_at",
}

def emit_test_event(event: dict) -> None:
    safe_event = {
        key: value
        for key, value in event.items()
        if key in ALLOWED_FIELDS
    }
    logger.info(json.dumps(safe_event, ensure_ascii=False))

emit_test_event({
    "event_name": "test_failed",
    "run_id": "run-8f21",
    "test_id": "profile.read",
    "status": "failed",
    "error_code": "ASSERTION_MISMATCH",
    "password": "example-only-do-not-use",
})
```

Trường `password` bị loại vì không nằm trong allowlist. Trong hệ thống thực tế, nên tạo một schema riêng cho từng loại sự kiện, kiểm tra kiểu và độ dài của giá trị, đồng thời bảo đảm các trường như `test_id` không bị dùng để nhét dữ liệu tự do. Không dùng allowlist này để hợp thức hóa việc truyền payload nhạy cảm vào hàm logging.

### Quản lý mức log

Mức `DEBUG` thường chứa nhiều chi tiết nhất và có nguy cơ lộ dữ liệu cao. Hãy xác định mức log mặc định theo môi trường, giới hạn thời gian bật debug, yêu cầu người chịu trách nhiệm và kiểm soát nơi lưu. Nếu phải bật debug để điều tra, dùng dữ liệu giả hoặc môi trường kiểm soát, đặt thời hạn tự tắt và kiểm tra artifact trước khi chia sẻ.

Tránh in bí mật ra terminal hoặc log CI bằng các lệnh như dump toàn bộ environment, in file cấu hình, bật shell tracing không cần thiết hoặc hiển thị command có tham số nhạy cảm. Secret nên được lấy từ secret manager với quyền tối thiểu, thời hạn ngắn và cơ chế không echo. Không truyền secret qua tham số dòng lệnh nếu hệ điều hành hoặc công cụ có thể lưu chúng trong process list hay lịch sử shell.

## 5. Làm sạch từng loại bằng chứng lỗi

Một bộ lọc log không thể tự bảo vệ mọi artifact. Mỗi loại bằng chứng cần quy tắc riêng và bước kiểm tra trước khi đưa vào ticket, kho lưu trữ hoặc kênh chia sẻ.

### Ảnh chụp màn hình và video

Trước khi chụp, dùng tài khoản test với dữ liệu giả, đóng tab và cửa sổ không liên quan, ẩn thông báo hệ điều hành, tránh hiển thị thanh địa chỉ nếu URL có token hoặc thông tin nội bộ không cần thiết. Sau khi chụp:

1. Kiểm tra toàn bộ khung hình, kể cả góc màn hình, tab khác, tooltip và thông báo.
2. Cắt phần không liên quan và che dữ liệu cần bảo vệ bằng cách làm phẳng ảnh đã xử lý.
3. Mở lại tệp đầu ra để xác nhận vùng che không thể bỏ hoặc khôi phục từ layer.
4. Kiểm tra metadata, thumbnail và các frame trong video.
5. Chỉ tải lên phiên bản đã làm sạch.

Không chỉ đặt một hình chữ nhật màu đen lên layer của tài liệu rồi gửi tệp gốc; người nhận có thể di chuyển layer hoặc trích xuất nội dung bên dưới. Với PDF, cần làm sạch nội dung thực và metadata theo công cụ hỗ trợ redaction, sau đó kiểm tra khả năng tìm kiếm, copy và trích xuất văn bản.

### HAR và network trace

HAR có thể lưu request/response header, cookie, query string, body, URL và nội dung phản hồi. Trước khi chia sẻ:

- Loại bỏ `Authorization`, `Cookie`, `Set-Cookie`, API key và token.
- Kiểm tra query parameter và fragment có chứa credential hay không.
- Xem request/response body để tìm PII, dữ liệu thanh toán và thông tin nghiệp vụ.
- Xóa request không liên quan, dữ liệu từ tab khác và thông tin phiên.
- Kiểm tra cả trường `postData`, redirect, response content và custom header.

Nếu có thể, tạo HAR mới bằng tài khoản và dữ liệu tổng hợp. Việc xóa một vài header trong file chưa đủ nếu cùng token vẫn xuất hiện trong URL hoặc body.

### Báo cáo test và assertion

Báo cáo JUnit XML, HTML report, snapshot và output của test runner có thể chứa tham số test, giá trị expected/actual và stdout. Hãy cấu hình formatter để ghi mã lỗi và phần khác biệt tối thiểu. Với dữ liệu cần so sánh, có thể dùng bản đã giả danh hoặc một đoạn trích đã làm sạch. Không đưa toàn bộ object chứa thông tin cá nhân vào assertion message.

### Trace, dump và diagnostic bundle

Trace phân tán có thể chứa span attributes, URL, SQL statement, baggage và custom tags. Crash dump hoặc memory dump có thể chứa dữ liệu trong bộ nhớ, kể cả secret vừa được đọc. Chỉ tạo các artifact này khi có nhu cầu điều tra rõ ràng, lưu trong vùng hạn chế, giới hạn người truy cập và thời gian lưu. Nếu chỉ cần stack trace hoặc mã lỗi, không tạo memory dump toàn bộ tiến trình.

### Tệp cấu hình và dữ liệu test

Không đính kèm `.env`, file cấu hình đầy đủ, database dump hoặc fixture lấy từ production vào defect. Tạo một cấu hình tối thiểu với giá trị giả, bỏ secret và chỉ giữ các thuộc tính cần tái hiện lỗi. Nếu cần một bản sao dữ liệu thực để điều tra, phải dùng quy trình được tổ chức phê duyệt, kiểm soát quyền, mục đích và thời hạn.

## 6. Che dữ liệu mà vẫn giữ khả năng chẩn đoán

Che quá ít tạo rủi ro rò rỉ; che quá nhiều khiến nhóm không thể hiểu lỗi. Cách cân bằng là giữ cấu trúc và ngữ cảnh kỹ thuật, thay giá trị nhạy cảm bằng nhãn ổn định trong phạm vi một lần chạy.

Ví dụ, log thô giả định có thể chứa:

```text
POST /api/orders?access_token=eyJhbGciOi... HTTP/1.1
Authorization: Bearer eyJhbGciOi...
Cookie: session=abc123-example
X-Correlation-ID: corr-71bd
Body: {"email":"user@example.test","card_number":"4111111111111111"}
Response: 403 Forbidden
```

Phiên bản phù hợp để chia sẻ trong ticket có thể là:

```text
POST /api/orders HTTP/1.1
Authorization: [REDACTED]
Cookie: [REDACTED]
X-Correlation-ID: corr-71bd
Body: {"email":"[REDACTED_EMAIL]","card_number":"[REDACTED_PAYMENT_DATA]"}
Response: 403 Forbidden
```

Ví dụ dùng dữ liệu giả và nhãn che. Đường dẫn, phương thức HTTP, correlation ID và mã phản hồi vẫn đủ để tìm trace liên quan; credential và dữ liệu cá nhân không còn trong bản chia sẻ.

Đối với dữ liệu cần liên kết trong một test, có thể dùng nhãn ổn định theo lần chạy như `user-1`, `user-2`. Nếu cần liên kết qua nhiều lần chạy, dùng ID giả danh được quản lý và giới hạn phạm vi; tránh dùng cùng một mã có thể theo dõi người thật trong toàn bộ hệ thống. Không dùng dữ liệu sản xuất chỉ vì việc che thủ công mất thời gian.

## 7. Đặt bước bảo vệ tại đúng thời điểm

Che dữ liệu ở cuối pipeline có thể quá muộn: secret đã được ghi vào log tập trung, artifact tạm hoặc cache. Nên áp dụng nhiều lớp theo thứ tự sau:

1. **Tại nguồn:** thiết kế schema an toàn, dùng dữ liệu giả, không log secret và payload không cần thiết.
2. **Trong thư viện và framework:** cấu hình bộ lọc cho header, URL, exception, report và trace; tắt chế độ dump nhạy cảm.
3. **Trước khi ghi hoặc xuất:** áp dụng allowlist và bộ lọc cho sự kiện, log line và artifact.
4. **Trước khi lưu trữ/chia sẻ:** chạy kiểm tra tự động, sau đó kiểm tra thủ công với artifact có rủi ro cao.
5. **Trong kho lưu trữ:** phân quyền, mã hóa, giới hạn retention, audit truy cập và quản lý bản sao.

Mỗi lớp có thể bỏ sót một định dạng hoặc đường đi dữ liệu. Vì vậy, không nên coi bộ lọc regex là biện pháp duy nhất. Bộ lọc mẫu có thể bỏ sót secret mã hóa, tên trường mới, dữ liệu chia nhỏ hoặc token có định dạng lạ; đồng thời có thể che nhầm mã lỗi hợp lệ. Allowlist ở nguồn, schema có kiểm soát và kiểm tra artifact vẫn là nền tảng.

### Ví dụ pipeline thu thập bằng chứng

```mermaid
flowchart TD
    A[Test thất bại] --> B[Thu thập log và artifact tối thiểu]
    B --> C[Chuẩn hóa sự kiện theo schema]
    C --> D[Redact và kiểm tra tự động]
    D --> E{Kiểm tra đạt?}
    E -- Không --> F[Cách ly artifact và báo người phụ trách]
    E -- Có --> G[Kiểm tra thủ công nếu rủi ro cao]
    G --> H[Lưu kho có phân quyền và retention]
    H --> I[Liên kết run ID và bằng chứng vào defect]
```

Nếu kiểm tra không đạt, không tải artifact lên ticket hoặc kênh chung. Cách ly bản ghi trong vùng hạn chế để người có thẩm quyền xử lý. Không ghi chính giá trị bị phát hiện vào thông báo lỗi của bộ quét; chỉ nêu loại phát hiện, vị trí và mã tham chiếu an toàn.

## 8. Kiểm tra tự động và xác minh bộ che dữ liệu

Kiểm tra tự động giúp phát hiện lỗi trước khi artifact được chia sẻ. Có thể kết hợp các phương pháp:

- Quét theo tên trường nhạy cảm như `password`, `secret`, `token`, `authorization`, `cookie` và các biến thể.
- Quét theo mẫu định dạng có độ tin cậy phù hợp, chẳng hạn private key block, bearer token hoặc chuỗi credential trong URL.
- Quét theo chính sách dữ liệu của tổ chức cho email, số điện thoại, mã định danh và dữ liệu thanh toán.
- Kiểm tra cấu trúc artifact như HAR, JSON, XML, HTML, PDF và metadata ảnh thay vì chỉ quét văn bản thô.
- Kiểm tra danh sách allowlist và schema để phát hiện trường mới chưa được duyệt.

Quét theo mẫu có cả false positive và false negative. Một chuỗi ngẫu nhiên có thể giống token nhưng không phải bí mật; một token được mã hóa hoặc đặt tên lạ có thể không khớp regex. Không nên tự động đánh dấu an toàn chỉ vì scanner không phát hiện gì. Với artifact có rủi ro cao, cần người kiểm tra và nguồn dữ liệu test được kiểm soát.

### Kiểm thử bộ lọc bằng dữ liệu canary

Tạo các giá trị giả có định dạng giống dữ liệu nhạy cảm, ví dụ `CANARY_SECRET_DO_NOT_USE_7F31`, email `qa-user@example.test` và chuỗi bearer giả. Chèn chúng vào các vị trí dự kiến như header, URL, body, exception, stdout, report và screenshot mẫu. Sau đó xác nhận:

1. Giá trị canary bị loại hoặc che ở mọi đầu ra được phép chia sẻ.
2. Giá trị không xuất hiện trong log phụ, artifact tạm, cache hoặc thông báo lỗi của scanner.
3. Các trường kỹ thuật cần thiết như `run_id`, `test_id`, `error_code` và correlation ID vẫn còn.
4. Bộ lọc xử lý được dữ liệu lồng nhau, danh sách, Unicode, chuỗi dài và định dạng khác nhau.
5. Artifact đã làm sạch có thể mở, đọc và dùng để tái hiện phần lỗi cần thiết.

Chạy các kiểm tra này khi thay đổi logger, framework, plugin CI, định dạng report hoặc phiên bản redaction rule. Lưu phiên bản chính sách và kết quả kiểm tra để có thể giải thích artifact được tạo theo quy tắc nào.

### Ví dụ kiểm tra đầu ra bằng canary

```python
def assert_no_canary(serialized_artifact: str, canaries: list[str]) -> None:
    leaked = [value for value in canaries if value in serialized_artifact]
    if leaked:
        # Không đưa giá trị canary vào lỗi hoặc log của scanner.
        raise RuntimeError(
            f"Sensitive-data scan failed: {len(leaked)} canary value(s) remain"
        )
```

Trong triển khai thật, scanner nên làm việc trên bản xuất cuối cùng và mọi tệp con có thể được chia sẻ. Không ghi lại danh sách `leaked` hoặc nội dung khớp vào log công khai; nếu cần điều tra, ghi vị trí và mã phát hiện trong vùng hạn chế.

## 9. Lưu trữ, phân quyền và thời hạn lưu giữ

Sau khi làm sạch, bằng chứng vẫn có thể chứa thông tin nội bộ hoặc dữ liệu cá nhân còn được phép giữ. Kho lưu trữ cần kiểm soát riêng.

### Phân quyền theo nhu cầu

- Người phát triển chỉ đọc artifact của dự án hoặc pipeline họ cần xử lý.
- Người trực vận hành có quyền truy cập theo vai trò và thời hạn.
- Artifact có dữ liệu hạn chế được lưu trong vùng riêng, không dùng link công khai hoặc quyền chia sẻ mặc định rộng.
- Tài khoản dịch vụ chỉ có quyền ghi/đọc đúng bucket hoặc project cần thiết.
- Quyền truy cập đặc biệt phải có audit log và được rà soát định kỳ.

Không giả định rằng kho artifact nội bộ luôn an toàn để chia sẻ với mọi nhân viên. Link có thể được chuyển tiếp, token truy cập có thể tồn tại lâu hoặc quyền kế thừa từ folder cha có thể rộng hơn dự kiến. Kiểm tra quyền ở cấp artifact và thời hạn của link.

### Mã hóa và quản lý khóa

Dùng mã hóa khi truyền và khi lưu theo tiêu chuẩn của tổ chức. Khóa mã hóa phải được quản lý tách khỏi dữ liệu, phân quyền tối thiểu và có quy trình luân chuyển. Không đặt khóa trong cùng artifact, log hoặc file cấu hình được lưu chung. Mã hóa không thay thế việc giảm thiểu dữ liệu hay phân quyền; người có quyền giải mã vẫn có thể đọc nội dung.

### Retention và xóa

Xác định thời hạn lưu theo mục đích: log vận hành, báo cáo kiểm thử, bằng chứng defect, artifact phát hành và dữ liệu phục vụ điều tra có thể có thời hạn khác nhau. Hết hạn thì xóa theo cơ chế của kho, bao gồm bản sao, cache và bản export được quản lý. Nếu có yêu cầu giữ bằng chứng cho điều tra hoặc nghĩa vụ pháp lý, áp dụng quy trình hold được phê duyệt và ghi lại người quyết định.

Không giữ dữ liệu nhạy cảm vô thời hạn chỉ vì có thể hữu ích một ngày nào đó. Thời hạn càng dài, phạm vi người có thể tiếp cận và số bản sao càng lớn thì rủi ro càng tăng.

## 10. Xử lý khi phát hiện thông tin nhạy cảm đã bị lộ

Nếu phát hiện secret hoặc dữ liệu nhạy cảm trong log/artifact, hãy xử lý như một sự cố dữ liệu theo quy trình của tổ chức. Xóa dòng log khỏi một màn hình không có nghĩa bí mật đã được thu hồi.

Các bước thực tế gồm:

1. **Ngăn phát tán:** hạn chế quyền truy cập, gỡ link chia sẻ và cách ly artifact hoặc job log liên quan.
2. **Đánh giá phạm vi:** xác định loại dữ liệu, thời gian xuất hiện, hệ thống lưu trữ, bản sao và nhóm có quyền đọc. Không sao chép bí mật sang ticket mới để mô tả sự cố.
3. **Thu hồi hoặc thay secret:** revoke token, đổi mật khẩu, luân chuyển API key hoặc khóa theo quy trình. Ưu tiên xử lý credential có thể còn hiệu lực.
4. **Xử lý dữ liệu lưu:** xóa hoặc thay thế bản sao theo quy trình incident response và retention; kiểm tra artifact, cache, log tập trung, ticket và bản export.
5. **Thông báo đúng đầu mối:** liên hệ nhóm bảo mật, chủ dữ liệu hoặc người phụ trách theo chính sách; không tự gửi dữ liệu nhạy cảm qua kênh không được phép.
6. **Lưu bằng chứng an toàn:** ghi loại dữ liệu, hệ thống bị ảnh hưởng, mốc thời gian và hành động đã làm bằng mã tham chiếu; giữ bản gốc hạn chế nếu quy trình điều tra yêu cầu.
7. **Khắc phục nguyên nhân:** sửa nguồn log, rule, pipeline hoặc quyền truy cập; bổ sung canary test để ngăn tái diễn.

Nếu cần bảo toàn bằng chứng gốc cho điều tra, không tự ý sửa trực tiếp bản gốc vì có thể phá vỡ tính toàn vẹn và chuỗi lưu giữ. Hãy cách ly, hạn chế truy cập, ghi nhận hash và người tiếp nhận theo quy trình; tạo bản sao đã làm sạch để chia sẻ cho nhóm xử lý defect. Việc giữ bản gốc phải có căn cứ, người chịu trách nhiệm và thời hạn.

## 11. Duy trì tính toàn vẹn và khả năng truy vết

Che dữ liệu không nên làm mất liên kết giữa lỗi, lần chạy và phiên bản mã nguồn. Mỗi artifact đã làm sạch nên có manifest hoặc metadata đi kèm, ví dụ:

| Trường | Mục đích |
|---|---|
| `evidence_id` | Định danh artifact. |
| `run_id`, `job_id`, `test_id` | Liên kết với lần chạy và test. |
| `commit_sha`, `environment` | Xác định mã nguồn và môi trường. |
| `captured_at` | Thời điểm thu thập. |
| `artifact_type` | Log, screenshot, HAR, report hoặc trace. |
| `redaction_policy_version` | Phiên bản quy tắc làm sạch đã áp dụng. |
| `redaction_status` | Kết quả kiểm tra tự động và thủ công. |
| `sha256` | Hash của artifact đã làm sạch để kiểm tra tính toàn vẹn. |
| `retention_until` | Thời điểm dự kiến hết hạn lưu. |

Hash nên được tính trên bản artifact cuối cùng sau khi làm sạch. Hash giúp phát hiện tệp thay đổi so với bản đã ghi nhận, nhưng không chứng minh nội dung ban đầu là an toàn và không thay thế quyền truy cập. Tránh tạo hash đơn giản từ dữ liệu cá nhân có không gian giá trị nhỏ để dùng làm mã giả danh.

Nếu cần chỉnh sửa bằng chứng sau khi tạo, tạo phiên bản mới với manifest mới và liên kết tới phiên bản trước trong vùng kiểm soát. Không âm thầm thay nội dung dưới cùng một định danh mà không ghi lại lịch sử. Với defect, lưu liên kết tới bản đã làm sạch, commit, test ID và correlation ID để người khác có thể tìm đúng nguồn trong môi trường có quyền.

## 12. Ví dụ quy trình xử lý một test thất bại

Giả sử một API test thất bại với HTTP 403. Test runner tạo log, báo cáo HTML và HAR. Request có bearer token, cookie phiên và email của tài khoản test.

Nhóm có thể thực hiện quy trình sau:

1. Test dùng tài khoản và email giả được tạo riêng cho lần chạy.
2. Logger ghi `run_id`, `test_id`, `error_code`, duration và correlation ID; không ghi header hoặc body.
3. HAR được tạo trong vùng tạm hạn chế, sau đó bộ xử lý xóa Authorization, cookie và các trường dữ liệu không cần thiết.
4. Báo cáo HTML chỉ hiển thị mã lỗi và assertion đã làm sạch; stdout không chứa cấu hình hoặc biến môi trường.
5. Scanner kiểm tra HAR, report, log và metadata; canary token giả phải biến mất khỏi mọi artifact chia sẻ.
6. Người phụ trách xem lại artifact rủi ro cao, sau đó tải bản đã làm sạch lên defect với manifest và liên kết `run_id`.
7. Artifact tạm được xóa theo chính sách; bản chia sẻ có quyền đọc giới hạn và retention phù hợp.

Trong defect, mô tả lỗi có thể là: “Test `payment.authorization.denied` nhận HTTP 403 tại staging; correlation ID `corr-71bd`; xảy ra trên commit `a1b2c3d4`; xem log và HAR đã làm sạch đính kèm.” Mô tả này cung cấp thông tin để truy vết mà không cần đưa token hoặc dữ liệu tài khoản vào nội dung ticket.

## 13. Các sai lầm thường gặp

1. **Chỉ che log chính:** quên HAR, report, screenshot, trace, cache và artifact tạm. Hãy kiểm kê mọi đầu ra của pipeline.
2. **Dựa hoàn toàn vào regex:** mẫu có thể bỏ sót định dạng mới hoặc che nhầm dữ liệu. Kết hợp allowlist, schema, kiểm tra theo định dạng và review.
3. **Chỉ che trên giao diện:** nội dung gốc vẫn còn trong file, layer, metadata hoặc thumbnail. Làm sạch bản xuất và mở lại để xác minh.
4. **Ghi raw exception để tiện debug:** exception có thể chứa URL, SQL, payload và đường dẫn. Dùng error code, correlation ID và stack trace đã kiểm soát.
5. **Dùng dữ liệu production trong test:** tăng rủi ro ở mọi log và artifact. Ưu tiên synthetic data và fixture giả lập.
6. **Băm dữ liệu cá nhân rồi coi là ẩn danh:** giá trị dễ đoán có thể bị dò ngược. Dùng cơ chế giả danh được quản lý hoặc loại bỏ.
7. **Chia sẻ link nội bộ quá rộng:** quyền kế thừa và link tồn tại lâu có thể làm tăng phạm vi lộ. Kiểm tra quyền, thời hạn và audit.
8. **Xóa log nhưng không thu hồi secret:** token đã lộ có thể vẫn dùng được. Revoke hoặc rotate theo quy trình.
9. **Không lưu phiên bản chính sách che:** khó biết artifact đã được xử lý theo quy tắc nào. Ghi `redaction_policy_version` và kết quả kiểm tra.
10. **Che quá mức làm mất khả năng tái hiện:** giữ lại mã lỗi, test ID, correlation ID, môi trường và cấu trúc kỹ thuật cần thiết.

## 14. Checklist trước khi lưu hoặc chia sẻ bằng chứng

### Trước khi chạy test

- [ ] Dùng tài khoản, fixture và dữ liệu tổng hợp dành cho kiểm thử.
- [ ] Xác định nguồn log, report, trace, screenshot và artifact sẽ được tạo.
- [ ] Cấu hình logger theo schema và allowlist đã duyệt.
- [ ] Tắt chế độ dump payload hoặc biến môi trường không cần thiết.
- [ ] Cấp secret qua secret manager với quyền tối thiểu và thời hạn phù hợp.

### Trước khi đính kèm defect hoặc chia sẻ

- [ ] Kiểm tra Authorization, cookie, password, token, API key và private key.
- [ ] Kiểm tra PII, dữ liệu thanh toán và dữ liệu nghiệp vụ.
- [ ] Kiểm tra URL, query parameter, request/response body và exception.
- [ ] Kiểm tra ảnh, video, metadata, PDF layer, HAR, trace và report.
- [ ] Chạy scanner trên bản xuất cuối cùng và xác nhận canary không còn xuất hiện.
- [ ] Mở lại artifact đã làm sạch để xác nhận nội dung vẫn đọc và dùng được.
- [ ] Xác định người nhận, quyền truy cập và thời hạn lưu.
- [ ] Tạo manifest, hash và liên kết run/test/commit phù hợp.

### Khi có sự cố lộ dữ liệu

- [ ] Cách ly artifact và hạn chế quyền đọc.
- [ ] Xác định phạm vi, bản sao và thời điểm lộ.
- [ ] Thu hồi hoặc luân chuyển secret có thể bị ảnh hưởng.
- [ ] Thực hiện quy trình thông báo và xử lý dữ liệu của tổ chức.
- [ ] Bảo toàn bằng chứng gốc trong vùng hạn chế nếu được yêu cầu.
- [ ] Khắc phục nguồn phát sinh và bổ sung kiểm tra phòng ngừa.

## 15. Kết quả cần lưu để truy vết

Một quy trình che thông tin tốt cần lưu được phiên bản schema logging, phiên bản chính sách redaction, cấu hình scanner, kết quả kiểm tra, manifest artifact, người phê duyệt ngoại lệ và thời hạn lưu. Khi thay đổi framework, plugin CI, report formatter hoặc cách thu thập screenshot/HAR, cần đánh giá lại các điểm có thể phát sinh dữ liệu mới.

Khi điều tra defect, người xử lý phải tìm được bằng chứng đã làm sạch theo `run_id`, `test_id`, commit và correlation ID. Khi kiểm toán hoặc điều tra sự cố, nhóm có thể xác định artifact được tạo ở đâu, ai truy cập, quy tắc che nào được áp dụng và dữ liệu được xóa khi nào. Nếu cần giữ bản gốc, việc truy cập phải được kiểm soát và ghi nhận riêng.

Che thông tin nhạy cảm trong log và bằng chứng lỗi là một phần của chất lượng vận hành kiểm thử. Thu thập đúng dữ liệu, làm sạch trước khi chia sẻ, bảo vệ kho lưu trữ và kiểm tra bộ lọc thường xuyên giúp nhóm giữ được bằng chứng có giá trị chẩn đoán mà vẫn bảo vệ bí mật, dữ liệu cá nhân và môi trường kiểm thử.
