# Classification và logging: liên hệ giữa phân loại dữ liệu và ghi log

**Data classification (phân loại dữ liệu)** xác định mức độ nhạy cảm và yêu cầu bảo vệ của dữ liệu. **Logging (ghi log)** ghi nhận sự kiện xảy ra trong hệ thống để vận hành, chẩn đoán lỗi, phát hiện bất thường và truy vết trách nhiệm. Hai hoạt động gắn bó trực tiếp: log có thể chứa dữ liệu được lấy từ ứng dụng, có thể tạo ra bản sao của thông tin nhạy cảm, và bản thân log cũng là tài sản cần được phân loại.

Một log “chỉ để debug” vẫn có thể chứa email khách hàng, token xác thực, nội dung yêu cầu HTTP, địa chỉ IP, mã định danh hoặc câu truy vấn có tham số nhạy cảm. Nếu log được gửi tới nền tảng giám sát, được sao lưu hoặc tải về máy cá nhân, dữ liệu đó có thêm đường truy cập và phạm vi lan truyền. Do vậy, không thể coi log là vùng dữ liệu ít quan trọng chỉ vì mục đích ban đầu của nó là hỗ trợ kỹ thuật.

Trong module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, việc kết nối classification với logging giúp thiết kế chính sách đi từ **kiểm kê và gắn nhãn**, xác định **mục đích xử lý và phạm vi chia sẻ**, tới **tối thiểu hóa dữ liệu** trong log. Người học sẽ áp dụng masking, giới hạn thông tin ghi nhận, retention, xóa và bảo vệ cả luồng log, bản sao, dữ liệu kiểm thử trong suốt vòng đời.

## 1. Vì sao log phải chịu chính sách phân loại dữ liệu?

Log thường được tạo ra bởi nhiều lớp: ứng dụng, thư viện, framework, gateway, reverse proxy, hệ điều hành, database, công cụ APM, hệ thống tracing và nền tảng giám sát. Mỗi lớp có thể ghi lại nội dung mà lớp khác không chủ động kiểm soát. Một lỗi cấu hình nhỏ có thể khiến dữ liệu vốn được bảo vệ trong database bị lặp lại tại một kho log có số lượng người dùng rộng hơn.

Ví dụ, bảng khách hàng chỉ được đọc bởi bộ phận hỗ trợ nhưng middleware lại ghi toàn bộ HTTP response:

~~~text
2026-11-30T10:15:22Z INFO GET /customers/123
response={"id":"123","email":"customer@example.test",
          "phone":"+84xxxxxxxxx","accessToken":"<token>"}
~~~

Log này mang nội dung có thể nhận diện khách hàng và cả thông tin xác thực. Nếu kho log được gán “nội bộ” chỉ vì là log kỹ thuật, tổ chức đã phân loại sai tài sản và có thể cấp quyền quá rộng.

Cần phân biệt hai câu hỏi:

1. **Có nên ghi dữ liệu đó không?** Đây là bài toán mục đích và tối thiểu hóa: trường dữ liệu có giúp chẩn đoán hoặc kiểm toán một sự kiện cụ thể không?
2. **Nếu đã ghi, phải bảo vệ thế nào?** Đây là bài toán phân loại: nội dung thực tế của bản ghi và tập log tạo ra rủi ro nào khi bị lộ, chỉnh sửa hoặc mất?

Quyết định tốt bắt đầu từ việc **không ghi dữ liệu không cần thiết**, sau đó bảo vệ dữ liệu được phép ghi bằng các kiểm soát tương ứng.

## 2. Phân loại nội dung log, không chỉ tên hệ thống

Một hệ thống có thể có nhiều tập log với mức nhạy cảm khác nhau. Tên nhãn dưới đây là mô hình **minh họa**, không phải chuẩn bắt buộc cho mọi tổ chức.

| Nhãn tham khảo | Nội dung log điển hình | Tác động và hướng xử lý |
| --- | --- | --- |
| **PUBLIC – Công khai** | Thông tin chẩn đoán đã chọn lọc và được phê duyệt công bố, không làm lộ thông tin nội bộ. | Chỉ xuất bản sau kiểm tra; bảo đảm tính đúng đắn của thông tin. |
| **INTERNAL – Nội bộ** | Trạng thái job, số lượng bản ghi xử lý, thời gian phản hồi, mã lỗi tổng quát. | Giới hạn trong đội vận hành có nhu cầu. |
| **CONFIDENTIAL – Mật** | Log chứa định danh khách hàng, IP có thể liên kết cá nhân, giao dịch, nội dung tương tác hoặc dữ liệu nghiệp vụ chưa công khai. | Phân quyền chặt hơn, hạn chế xuất, kiểm soát chia sẻ và lưu giữ. |
| **RESTRICTED – Hạn chế nghiêm ngặt** | Log vô tình chứa mật khẩu, token, khóa bí mật, thông tin định danh có rủi ro cao hoặc dữ liệu đặc biệt nhạy cảm theo bối cảnh. | Coi là sự cố cần xử lý; chặn nguồn phát sinh, giới hạn truy cập, đánh giá xoay vòng bí mật và xử lý bản sao. |

Không có quy tắc “mọi log đều INTERNAL”. **Mức bảo vệ thực tế phải phản ánh nội dung nhạy cảm nhất có thể truy cập được trong tập log hoặc bản xuất**, đồng thời xét rủi ro từ việc ghép nhiều dòng log.

Ví dụ, một dòng log chỉ có mã đơn có thể ít tiết lộ nếu đứng riêng. Khi nhiều dòng chứa mã đơn, định danh người dùng, IP, thời gian và hành vi, tập log có thể dựng lại lịch sử hoạt động của một cá nhân. Việc đánh giá mức bảo vệ phải tính đến khả năng liên kết và quy mô tập dữ liệu.

Phân loại cũng có thể xét **tính toàn vẹn** và **tính sẵn sàng**. Nhật ký kiểm toán ghi thao tác quản trị có thể không chứa dữ liệu nhạy cảm cao, nhưng nếu dễ bị sửa/xóa thì không còn đáng tin khi điều tra. Do đó cần bảo vệ chống chỉnh sửa trái phép bên cạnh bảo mật nội dung.

## 3. Từ mục đích logging đến danh mục trường được phép ghi

Mỗi loại log cần có mục đích rõ ràng. Không nên ghi “toàn bộ request cho tiện debug” rồi cố xóa bớt về sau. Ví dụ:

| Loại log | Mục đích | Dữ liệu nên cân nhắc ghi | Dữ liệu thường cần tránh |
| --- | --- | --- | --- |
| **Application event** | Theo dõi xử lý nghiệp vụ | Loại sự kiện, trạng thái, mã tương quan, thời lượng, mã lỗi đã chuẩn hóa | Toàn bộ request/response, địa chỉ, nội dung ticket |
| **Security event** | Phát hiện truy cập bất thường | Loại hành động, kết quả, mốc thời gian, actor reference, nguồn truy cập khi có căn cứ | Mật khẩu, token phiên, câu trả lời bảo mật |
| **Audit log** | Truy vết hành động có ý nghĩa | Ai thực hiện, hành động nào, loại tài nguyên, kết quả, thời gian, mã yêu cầu | Toàn bộ nội dung hồ sơ trước/sau thay đổi nếu không thực sự cần |
| **Performance log/trace** | Xác định điểm nghẽn | Tên thao tác, độ trễ, mã trạng thái, tên service, trace ID | Payload, query parameter nhạy cảm, SQL kèm giá trị nhạy cảm |
| **Access log** | Theo dõi truy cập | Phương thức, route template, status, thời gian, định danh tương quan | URL query chứa token, toàn bộ đường dẫn có mã bí mật |
| **Error log** | Điều tra lỗi | Mã lỗi ổn định, component, correlation ID, nhánh xử lý | Thông điệp exception chứa bí mật, bản dump dữ liệu người dùng |

Một trường có thể **phù hợp với mục đích an ninh** nhưng không phù hợp với mục đích phân tích hiệu năng. Chẳng hạn, IP nguồn đôi khi cần cho phát hiện truy cập bất thường; khi đo độ trễ API theo endpoint, IP có thể không cần thiết. Nếu quyết định ghi IP, vẫn cần xem xét khả năng nhận diện, quyền truy cập và thời hạn lưu giữ.

### Cách phê duyệt field theo mục đích

Với mỗi nhóm sự kiện, ghi lại:

- **Mục đích:** điều tra lỗi, giám sát hiệu năng, kiểm toán truy cập hay phát hiện tấn công.
- **Event schema:** tên sự kiện và danh sách trường được phép; kiểu dữ liệu, độ dài và mức phân loại.
- **Chủ sở hữu:** nhóm chịu trách nhiệm quy tắc ghi log và phê duyệt thay đổi.
- **Nguồn phát sinh, nơi nhận:** ứng dụng, agent, collector, SIEM/APM, bản xuất, backup.
- **Người đọc hợp lệ:** vai trò cụ thể và lý do truy cập.
- **Thời hạn retention:** dựa trên mục đích, yêu cầu pháp lý/hợp đồng và chính sách tổ chức.
- **Điều kiện rà soát:** thêm trường, tích hợp bên thứ ba, tăng độ chi tiết log hoặc đổi mục đích.

Nguyên tắc thực hiện: **danh sách cho phép (allowlist) của trường log** thường an toàn hơn dựa hoàn toàn vào danh sách từ khóa cần chặn. Danh sách chặn vẫn có vai trò phòng vệ bổ sung khi dữ liệu đến từ nguồn không đáng tin cậy.

## 4. Các điểm dễ làm rò rỉ dữ liệu vào log

Sự cố thường xuất phát từ chỗ dữ liệu đi vào hệ thống ghi log mà nhóm phát triển không để ý:

1. **Request/response logging:** middleware hoặc công cụ HTTP client log toàn bộ body, headers, cookies.
2. **Thông tin trong URL:** query string chứa email, token khôi phục mật khẩu, khóa truy cập hoặc tham số lọc nhạy cảm.
3. **Exception và stack trace:** thông điệp lỗi, đối tượng được in ra, lỗi validation hoặc truy vấn SQL kèm tham số.
4. **Object serialization:** logging trực tiếp đối tượng người dùng/đơn hàng, ví dụ in toàn bộ DTO hoặc gọi toString() mà không kiểm soát.
5. **MDC, baggage và tracing attributes:** đưa định danh cá nhân, token hoặc thông tin nghiệp vụ vào ngữ cảnh truyền qua nhiều service.
6. **Database, message broker, API gateway:** chế độ debug hoặc audit cấu hình rộng tự động ghi truy vấn, headers, payload.
7. **Crash dump và diagnostic snapshot:** ghi bộ nhớ, biến môi trường hoặc cấu hình có bí mật.
8. **Sao chép từ production sang test:** giữ nguyên log thật trong môi trường có ít kiểm soát hơn.

Đừng chỉ kiểm tra mã ứng dụng. Cần kiểm kê cả cấu hình logging của framework, proxy, thư viện, collector và dịch vụ giám sát ngoài tổ chức. Cần xem đường đi thực tế của dữ liệu thay vì chỉ xem các lệnh ghi log do nhóm chủ động viết.

### Log injection

Dữ liệu người dùng có thể chứa ký tự xuống dòng hoặc nội dung giả mạo cấp log, khiến chuỗi log bị tách thành nhiều dòng hoặc trông giống sự kiện do hệ thống tạo. Dùng logging có cấu trúc và cơ chế encoding phù hợp; giới hạn loại, độ dài và định dạng trường nhập từ bên ngoài. **Masking một phần giá trị không giải quyết được log injection**.

## 5. Ghi log theo schema và tối thiểu hóa từ nguồn

Giả sử service tiếp nhận khiếu nại giao hàng. Mục đích vận hành: biết request có được xử lý không, mất bao lâu, lỗi ở đâu. Mục đích đó thường không cần ghi địa chỉ, email hoặc nội dung khiếu nại.

**Cách ghi log không phù hợp:**

~~~java
// Ví dụ cần tránh: đối tượng có thể chứa PII hoặc token.
log.info("Create support ticket: {}", request);
log.error("Support request failed. body={}", requestBody, exception);
~~~

Cả hai câu lệnh đều có thể sao chép dữ liệu nhạy cảm vào log. Throwable cũng có thể chứa thông tin trong message, cause hoặc một số thuộc tính được thư viện log hiển thị.

**Cách ghi log theo mục đích:**

~~~java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

public final class DeliveryIssueLogger {
    private static final Logger log =
        LoggerFactory.getLogger(DeliveryIssueLogger.class);

    public void recordCompleted(String correlationId,
                                String resultCode,
                                long durationMs) {
        // Mã tương quan do hệ thống sinh, có định dạng được kiểm soát.
        // Mã kết quả lấy từ tập giá trị cố định của ứng dụng.
        String safeId = correlationId != null
            && correlationId.matches("[A-Za-z0-9_-]{1,64}")
            ? correlationId : "invalid-id";
        String safeResult = switch (resultCode) {
            case "CREATED" -> "CREATED";
            case "REJECTED" -> "REJECTED";
            default -> "FAILED";
        };
        long safeDuration = Math.max(0L, durationMs);

        log.info(
            "delivery_issue_completed correlationId={} result={} durationMs={}",
            safeId, safeResult, safeDuration
        );
    }
}
~~~

Đoạn code trên là ví dụ về **sự kiện có cấu trúc cố định và giá trị được kiểm soát**. Mã tương quan phải do hệ thống tạo hoặc kiểm tra chặt, không dùng email, số điện thoại hoặc token làm mã. Định dạng truyền ra tùy cấu hình logger; ở môi trường production có thể cấu hình đầu ra JSON có schema ổn định.

**Bản ghi JSON minh họa:**

~~~json
{
  "timestamp": "2026-11-30T10:15:22Z",
  "level": "INFO",
  "service": "delivery-support",
  "event": "delivery_issue_completed",
  "correlationId": "req_XY12abc",
  "result": "CREATED",
  "durationMs": 42
}
~~~

Những trường này giúp tìm một lần xử lý lỗi mà không phải ghi nguyên yêu cầu của khách hàng. Tuy nhiên, correlation ID, trace ID và user reference có thể liên kết đến thông tin cá nhân ở hệ thống khác, vì vậy **không mặc nhiên là dữ liệu ẩn danh**.

### Phân biệt masking, redaction và tokenization

| Biện pháp | Cách hoạt động | Giới hạn cần nhớ |
| --- | --- | --- |
| **Masking** | Che một phần giá trị khi hiển thị, ví dụ c***@example.test | Có thể vẫn nhận diện hoặc liên kết được; dữ liệu gốc có thể còn nguyên. |
| **Redaction** | Loại bỏ hoặc thay nội dung nhạy cảm trước khi ghi, ví dụ [REDACTED] | Hiệu quả phụ thuộc phạm vi được nhận diện; không nên là lớp kiểm soát duy nhất. |
| **Tokenization/bút danh hóa** | Thay định danh bằng mã tham chiếu và bảo vệ bảng ánh xạ | Nếu có thể liên kết lại, dữ liệu vẫn cần được bảo vệ theo ngữ cảnh. |
| **Aggregation** | Chỉ giữ số đếm, phân phối hoặc thống kê | Nhóm quá nhỏ vẫn có thể tiết lộ thông tin; cần đánh giá rủi ro suy luận. |

Ưu tiên **không tạo trường không cần thiết** trong event log. Nếu một định danh thực sự cần cho điều tra, cân nhắc mã tham chiếu nội bộ hoặc định danh đã kiểm soát, thay vì ghi dữ liệu gốc.

## 6. Chính sách phân loại phải đi xuyên suốt pipeline log

Một log vừa phát sinh thường tiếp tục qua nhiều khâu:

~~~mermaid
flowchart LR
    A["Ứng dụng / proxy / database"] --> B["Event schema và kiểm tra trường"]
    B --> C["Redaction / chuẩn hóa"]
    C --> D["Agent / collector"]
    D --> E["Kho log / SIEM / APM"]
    E --> F["Dashboard / tìm kiếm / cảnh báo"]
    E --> G["Export / archive / backup"]
    F --> H["Người dùng theo vai trò"]
    G --> I["Retention / xóa / khôi phục"]
~~~

Mỗi chặng có yêu cầu kiểm soát riêng:

| Chặng | Rủi ro | Biện pháp cần thiết |
| --- | --- | --- |
| **Ứng dụng** | Payload, headers, exception hoặc bí mật bị ghi vào log | Schema cho phép, không log đối tượng gốc, kiểm soát logging level. |
| **Agent/collector** | Bản sao tạm, retry queue, buffer trên đĩa chứa dữ liệu nhạy cảm | Giảm trường trước khi gửi; bảo vệ buffer, giới hạn truy cập và vòng đời. |
| **Truyền** | Bị nghe lén hoặc gửi sang hệ thống sai | Kênh truyền được bảo vệ, xác thực điểm nhận, kiểm soát endpoint. |
| **Kho lưu trữ** | Quyền tìm kiếm quá rộng, index chứa dữ liệu nhạy cảm | Phân quyền, mã hóa phù hợp, giới hạn query/export và cô lập dữ liệu khi cần. |
| **Dashboard/cảnh báo** | Tự động gửi dòng log chứa PII tới email, chat hoặc hệ thống khác | Cảnh báo dựa trên mã sự kiện, số lượng và tham chiếu an toàn. |
| **Export/backup** | Tải file CSV, đẩy sang đối tác, nhân bản ngoài kiểm soát | Ghi nhận mục đích và người nhận, bảo vệ bản xuất, retention và chính sách xóa. |
| **Lưu trữ lâu dài/xóa** | Log tồn tại sau khi không còn nhu cầu | TTL và chính sách luân chuyển, xem xét snapshot, backup, nghĩa vụ giữ bằng chứng. |

Nếu collector làm redaction sau khi nhận payload, dữ liệu nhạy cảm **đã đi qua mạng và có thể nằm trong buffer** trước thời điểm bị che. Vì vậy nên giảm dữ liệu **ngay từ nguồn sinh**, sau đó dùng kiểm soát ở collector như lớp phòng vệ bổ sung.

Trong hệ thống có nhiều môi trường, tránh gửi production log sang tài khoản hoặc dự án monitoring của development/test chỉ vì thuận tiện. Tập log đi theo nội dung thực tế, không tự giảm mức nhạy cảm khi đổi nơi lưu.

## 7. Logging và kiểm toán: bảo mật nhưng vẫn truy vết được

**Audit log** cần chứng minh các hành động có ý nghĩa: ai đã thực hiện, vào lúc nào, trên loại tài nguyên nào và kết quả ra sao. Phân loại dữ liệu giúp chọn trường phù hợp để điều tra mà không mặc định ghi toàn bộ hồ sơ được truy cập.

Ví dụ một sự kiện kiểm toán:

~~~json
{
  "event": "customer_record_access",
  "timestamp": "2026-11-30T10:16:00Z",
  "actorRef": "staff_204",
  "resourceType": "customer_profile",
  "resourceRef": "customer_581",
  "action": "READ",
  "outcome": "ALLOWED",
  "requestId": "req_Nk32a"
}
~~~

Đây là dữ liệu **có khả năng liên kết tới con người**, dù không chứa tên và email. Hệ thống phải bảo vệ actorRef/resourceRef, giới hạn người có thể tra cứu bảng ánh xạ và đặt thời hạn lưu giữ phù hợp. Nếu nội dung hành động có rủi ro cao, event cần nằm trong tập có mức bảo vệ tương ứng.

Để audit log đáng tin, cần thêm kiểm soát **tính toàn vẹn**: đồng bộ thời gian, cơ chế hạn chế sửa/xóa trái phép, theo dõi truy cập kho log, tách quyền vận hành khỏi quyền thay đổi bằng chứng khi phù hợp, và quy trình đối chiếu khi có sự cố. Mã hóa dữ liệu khi lưu chỉ giải quyết một phần vấn đề; nó không tự bảo đảm rằng không ai đã xóa hoặc sửa bản ghi.

Hạn chế bản ghi audit tới mức mất ý nghĩa điều tra cũng là sai lầm. Ví dụ chỉ ghi “có hành động đọc” mà không có actor hoặc tài nguyên nào thì khó phát hiện lạm dụng. Cần **đủ trường để truy vết theo mục đích được duyệt**, sau đó bảo vệ chúng theo phân loại.

## 8. Retention, quyền truy cập và xóa log

Log vận hành, log hiệu năng và log kiểm toán có thể cần thời hạn khác nhau. Không nên đặt thời hạn lưu giữ chỉ theo nhãn PUBLIC/INTERNAL/CONFIDENTIAL/RESTRICTED. **Mức phân loại quyết định mức bảo vệ; retention dựa vào mục đích, yêu cầu điều tra, nghĩa vụ áp dụng và chính sách tổ chức.**

Một chính sách vận hành nên nêu:

1. **Loại log và mục đích:** lỗi ứng dụng, hiệu năng, truy cập hay kiểm toán.
2. **Người quản lý và người truy cập:** vai trò được phép tìm kiếm, export hoặc thay đổi cấu hình retention.
3. **Thời gian lưu ở từng lớp:** lưu nóng để tìm kiếm, lưu trữ archive, bản sao lưu và buffer.
4. **Điều kiện xóa:** hết thời hạn hoặc mục đích; quy trình xử lý trường hợp phải giữ bằng chứng theo căn cứ hợp lệ.
5. **Cơ chế kiểm chứng:** theo dõi thực thi TTL/expiry, kiểm tra bản sao, giám sát lỗi xóa và quyền truy xuất sau thời hạn.

Log thường được tạo ra với lưu lượng lớn; giữ tất cả vô hạn tăng chi phí, diện tích tấn công và hậu quả khi bị lộ. Với dữ liệu nhạy cảm vô tình xuất hiện trong log, cần **ngăn phát sinh mới**, xác định các hệ thống đã nhận bản sao, rồi xử lý theo quy trình sự cố và các nghĩa vụ lưu chứng cứ. Không tự ý xóa mất dữ liệu cần cho điều tra hoặc che giấu sự cố.

### Chia sẻ và quyền truy cập

- Chỉ cấp quyền tìm kiếm/đọc log cho vai trò cần thiết; quản trị cấu hình khác với quyền đọc toàn bộ dữ liệu.
- Giới hạn quyền export, tải bản gốc và tạo dashboard chia sẻ.
- Kiểm soát việc gửi cảnh báo ra công cụ chat, email hoặc hệ thống bên thứ ba; payload cảnh báo nên chứa tham chiếu và thông tin cần thiết.
- Ghi nhận truy cập đặc quyền vào kho log khi có yêu cầu truy vết.
- Đánh giá định kỳ quyền của tài khoản nhân sự đã đổi vai trò, tài khoản dịch vụ và tích hợp ngoài tổ chức.

## 9. Khi phát hiện bí mật hoặc dữ liệu nhạy cảm trong log

Ví dụ đội vận hành phát hiện một bản ghi chứa Authorization header với bearer token. Đây không chỉ là lỗi định dạng logging; token có thể đã được gửi đến collector, search index, dashboard, archive và hệ thống cảnh báo.

Quy trình xử lý có thể bao gồm:

1. **Ngừng tạo bản ghi không phù hợp:** tắt chế độ ghi body/header nhạy cảm hoặc triển khai sửa lỗi tại nguồn.
2. **Đánh giá phạm vi:** xác định thời điểm bắt đầu, môi trường, loại dữ liệu, tập log, bản xuất và người đã được phép truy cập.
3. **Giảm tác động:** xử lý việc vô hiệu hóa/đổi token hoặc khóa bị lộ theo quy trình quản lý bí mật; thu hẹp quyền xem nếu cần.
4. **Bảo toàn chứng cứ đúng cách:** phối hợp nhóm phụ trách sự cố để tránh xóa dữ liệu cần cho điều tra, đồng thời hạn chế việc tiếp tục sao chép.
5. **Xử lý bản sao và thời hạn:** thực hiện xóa/khắc phục theo chính sách áp dụng đối với index, archive, backup và tích hợp có liên quan.
6. **Ngăn tái diễn:** bổ sung field allowlist, kiểm thử regression, rà soát cấu hình SDK/proxy và giám sát các dấu hiệu rò rỉ.

Không nên đưa chính token, mật khẩu hay thông tin nhạy cảm vào ticket xử lý sự cố hoặc nhóm chat để minh họa. Sử dụng mã tham chiếu, thời điểm và vị trí bản ghi được kiểm soát quyền truy cập.

## 10. Ví dụ chính sách logging theo mức phân loại

Giả sử ứng dụng hỗ trợ khách hàng đang vận hành ba luồng: hiển thị trạng thái ticket, truy xuất hồ sơ khách hàng và thực hiện thao tác quản trị. Một ma trận thực hành có thể là:

| Dữ liệu nguồn / event | Mức phân loại minh họa | Quyết định logging | Quyền truy cập / mục đích |
| --- | --- | --- | --- |
| Thời lượng xử lý request | INTERNAL | Ghi duration, route template, mã trạng thái | Nhóm vận hành phân tích hiệu năng |
| Mã ticket trong event | INTERNAL hoặc CONFIDENTIAL tùy khả năng liên kết | Chỉ ghi mã khi cần truy vết và giới hạn nơi xuất hiện | Người hỗ trợ và người điều tra được phép |
| Email khách hàng | CONFIDENTIAL | Không đưa vào log chung; dùng mã tham chiếu nếu đủ | Dữ liệu gốc chỉ qua chức năng nghiệp vụ có phân quyền |
| Nội dung ticket / file đính kèm | CONFIDENTIAL hoặc cao hơn theo nội dung | Không ghi nội dung vào log lỗi/trace mặc định | Truy cập theo chức năng hỗ trợ và nhu cầu |
| Access token / API secret | RESTRICTED | Không ghi; nếu vô tình ghi phải xử lý như sự cố | Quản lý trong nơi lưu bí mật chuyên dụng |
| Sự kiện quản trị quyền | Audit event, bảo vệ theo rủi ro của định danh và hệ thống | Ghi actorRef, action, resourceRef, outcome, timestamp | Nhóm an ninh/kiểm toán được ủy quyền |

Các nhãn trên là ví dụ. Một mã ticket có thể cho phép tra cứu đến hồ sơ khách hàng, nên cách xếp mức phụ thuộc bối cảnh. Nếu nhiều log có nhãn khác nhau được trộn vào một index mà người đọc có thể tìm toàn bộ, quyền và mức bảo vệ của index phải xét tới **dữ liệu nhạy cảm nhất có thể truy xuất**.

### Ví dụ cấu hình chính sách dạng YAML

Đây là **mô hình mô tả**, không phải cấu hình mặc định được một sản phẩm logging nào tự hiểu.

~~~yaml
loggingPolicy:
  owner: security-operations
  events:
    - name: delivery_issue_completed
      purpose: "Theo dõi kết quả xử lý và độ trễ"
      classification: INTERNAL
      allowedFields:
        - timestamp
        - event
        - correlationId
        - result
        - durationMs
      forbiddenFields:
        - authorizationHeader
        - requestBody
        - customerEmail
        - identityDocument
      retentionPolicyRef: APPLICATION_EVENTS_RETENTION
    - name: customer_record_access
      purpose: "Truy vết truy cập hồ sơ"
      classification: CONFIDENTIAL
      allowedFields:
        - timestamp
        - actorRef
        - resourceRef
        - action
        - outcome
        - requestId
      retentionPolicyRef: ACCESS_AUDIT_RETENTION
  reviewTriggers:
    - new_event_field
    - log_destination_change
    - access_role_change
    - new_external_processor
~~~

Mô hình giúp trao đổi giữa data owner, lập trình viên, bảo mật và vận hành. Để áp dụng thực tế, cần chuyển các quy tắc thành schema validation, cấu hình collector, phân quyền kho log và kiểm tra tuân thủ trong pipeline triển khai.

## 11. Các bài kiểm tra có ý nghĩa

Phân loại dữ liệu chỉ tạo ra kết quả nếu các giới hạn ghi log được kiểm chứng trên đường đi thực tế. Có thể tổ chức kiểm tra theo các tình huống sau:

| Tình huống | Kỳ vọng |
| --- | --- |
| Gửi request có email hoặc access token | Log ứng dụng, gateway và collector không ghi nguyên các giá trị đó. |
| Kích hoạt lỗi validation với input nhạy cảm | Log có mã lỗi/correlation ID; thông điệp không lặp lại dữ liệu nhạy cảm. |
| Lỗi từ thư viện hoặc database | Exception/stack trace không làm lộ SQL parameter, chuỗi kết nối hay bí mật. |
| Thêm trường vào event log | Bị phát hiện nếu chưa có trong schema và chưa được đánh giá/phê duyệt. |
| User có vai trò xem dashboard hiệu năng | Không truy cập được tập audit chứa định danh cá nhân khi không cần. |
| Cảnh báo chuyển ra email/chat | Không đính kèm body lỗi hoặc bản ghi chứa dữ liệu nhạy cảm. |
| Hết retention | Bản ghi hết thời hạn được xử lý tại các lớp theo chính sách; archive/backup có vòng đời xác định. |
| Khôi phục bản sao log | Quyền đọc, nhãn và thời hạn xử lý vẫn được áp dụng cho môi trường khôi phục. |
| Dữ liệu giả trong môi trường test | Không cần sao chép log production để kiểm tra chức năng thông thường. |

Khi kiểm thử dữ liệu nhạy cảm, ưu tiên **giá trị giả có thể nhận biết** (synthetic test markers) để phát hiện rò rỉ trên các tuyến ghi log. Không chèn mật khẩu hoặc dữ liệu cá nhân thật chỉ để kiểm tra cơ chế che.

### Bài tập tình huống

Một nhóm phát triển bật chế độ DEBUG để xử lý lỗi API cập nhật địa chỉ giao hàng. Sau đó nhóm nhận thấy hệ thống có những bản ghi:

~~~text
DEBUG request=/delivery/update?sessionToken=<secret>
DEBUG customer={"customerId":"C42","email":"user@example.test",
                "newAddress":"<full-address>"}
INFO update_done requestId=req_391 outcome=SUCCESS durationMs=52
~~~

Hãy phân tích:

1. **Trường nào cần bị ngừng ghi hoặc loại bỏ?** Token phiên không nên xuất hiện trong log; email và địa chỉ đầy đủ cần đánh giá và thường không phục vụ mục đích đo lỗi/độ trễ. Log kết quả có mã request và trạng thái thường hữu ích hơn.
2. **Phân loại log thế nào?** Log chứa token tạo ra rủi ro ở mức hạn chế nghiêm ngặt theo mô hình minh họa, dù file được đặt tên debug. Log có email/địa chỉ cần bảo vệ theo nội dung và khả năng liên kết của nó.
3. **Những đâu cần kiểm tra?** Ứng dụng, access log proxy, collector, index tìm kiếm, alert, export, archive và backup; việc xóa dòng log trên màn hình tìm kiếm không bảo đảm mọi bản sao đã được xử lý.
4. **Làm gì trước khi bật DEBUG lần sau?** Định nghĩa event schema, loại bỏ hoặc redaction trường nhạy cảm tại nguồn, bật chế độ tạm thời có người duyệt, giới hạn nơi nhận/quyền truy cập và kiểm thử bằng dữ liệu giả.
5. **Làm sao vẫn điều tra được lỗi?** Dùng request ID, mã lỗi ổn định, loại thao tác, outcome, thời lượng và dấu vết theo thành phần; truy cập thông tin gốc qua kênh nghiệp vụ được phân quyền khi có lý do hợp lệ.

## 12. Những nguyên tắc cần ghi nhớ

- **Nhãn dữ liệu đi theo nội dung:** log, index, export và bản sao vẫn cần phân loại theo dữ liệu thực tế, không theo tên công cụ.
- **Mục đích quyết định trường log:** ghi đủ để vận hành và kiểm toán, giới hạn mọi trường không có lý do cụ thể.
- **Không ghi bí mật:** mật khẩu, token và khóa truy cập phải bị loại khỏi log ngay từ nguồn; redaction ở collector chỉ là lớp bảo vệ bổ sung.
- **Ghi log có cấu trúc:** schema cho phép, giá trị được kiểm soát, không in nguyên đối tượng hoặc payload và chú ý log injection.
- **Bảo vệ toàn tuyến:** từ ứng dụng đến collector, dashboard, export, backup, retention và xóa.
- **Giữ tính toàn vẹn:** đặc biệt với audit log; ngăn chỉnh sửa hoặc xóa trái phép bên cạnh bảo vệ nội dung.
- **Đánh giá lại khi thay đổi:** thêm field, tăng mức DEBUG, đổi nơi nhận hoặc mở rộng đối tượng truy cập đều cần rà soát phân loại và tối thiểu hóa.

**Kết quả học tập mong đợi:** người học có thể lập sơ đồ luồng logging, xác định dữ liệu nào được phép ghi cho từng mục đích, gán mức phân loại theo nội dung thực, thiết kế event schema an toàn, áp dụng quyền truy cập và retention phù hợp, đồng thời kiểm chứng rằng log, bản sao và dữ liệu kiểm thử không vô tình trở thành đường rò rỉ dữ liệu.
