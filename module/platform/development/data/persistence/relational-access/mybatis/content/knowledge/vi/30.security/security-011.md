# Che thông tin nhạy cảm trong SQL log và thông báo lỗi

SQL log giúp giải thích MyBatis đã gọi statement nào và mất bao lâu. Thông báo lỗi JDBC giúp tìm vấn đề về cú pháp, ràng buộc hoặc kết nối. Nhưng cùng các cơ chế đó cũng có thể đưa mật khẩu, token, dữ liệu cá nhân, nội dung hồ sơ hoặc thông tin kết nối vào log và phản hồi API.

Mục tiêu không phải xóa mọi dấu vết chẩn đoán. Cần giữ thông tin đủ để vận hành như statement ID, thời gian, mã lỗi đã chuẩn hóa và mã tương quan, đồng thời kiểm soát những dữ liệu không được phép rời khỏi luồng nghiệp vụ. Với MyBatis, phải xem cả log SQL, tham số, kết quả, exception chain và các công cụ quan sát bên ngoài lõi.

## 1. Dữ liệu có thể xuất hiện ở nhiều nơi

Một truy vấn dùng binding đúng vẫn có thể tạo log dạng:

```text
Preparing: SELECT id FROM customer WHERE email = ?
Parameters: demo.person@example.test(String)
```

Câu SQL không bị nối trực tiếp giá trị, nhưng dòng tham số vẫn chứa dữ liệu. Binding và bảo vệ log là hai vấn đề khác nhau.

| Nguồn | Dữ liệu có thể bị lộ |
|---|---|
| SQL text | Literal, comment, tên bảng/schema, nội dung chèn bằng `${...}` |
| Parameter log | Email, số điện thoại, token, dữ liệu tìm kiếm, JSON |
| Result log | Nội dung hàng dữ liệu, thông tin liên hệ, dữ liệu trả về không được phép ghi log |
| Exception message | SQL, giá trị vi phạm constraint, tên cột/bảng, thông tin kết nối |
| Stack trace và cause | Thông điệp của wrapper và driver ở nhiều tầng |
| `toString()` của request/DTO | Toàn bộ object, field lồng nhau hoặc collection |
| JDBC proxy/APM | SQL đã ghép giá trị, thuộc tính span, query parameter |
| stdout/stderr | Log bỏ qua cấu hình logger và được hệ thống container thu gom |

Một cấu hình MyBatis đúng không tự che được dữ liệu do P6Spy, datasource proxy, driver hoặc một appender khác ghi lại.

## 2. Xác định dữ liệu nào được phép ghi

Cách dễ kiểm soát là lập danh sách metadata được phép, thay vì ghi toàn bộ rồi cố xóa một số tên field nhạy cảm.

Ví dụ một event vận hành:

```json
{
  "event": "db_operation_failed",
  "mapper": "OrderMapper.create",
  "operation": "insert",
  "elapsedMs": 18,
  "sqlState": "23505",
  "incidentId": "example-incident-id"
}
```

Đây là dữ liệu minh họa. Event không chứa request body, giá trị bind hoặc thông điệp driver.

| Dữ liệu | Hướng xử lý thường phù hợp |
|---|---|
| Mật khẩu, access token, refresh token, private key | Không ghi, không giữ một phần làm mặc định |
| Email, điện thoại, địa chỉ, nội dung cá nhân | Mặc định không ghi; chỉ biểu diễn đã được phê duyệt nếu có nhu cầu rõ |
| Số tài khoản, dữ liệu thanh toán | Theo chính sách phân loại; không suy luận vài ký tự cuối luôn được phép |
| Statement ID do mã nguồn quy định | Thường hữu ích để tìm SQL mà không ghi tham số |
| Thời gian, loại thao tác, thành công/thất bại | Thường phù hợp cho log hoặc metric |
| SQLSTATE đã kiểm tra định dạng | Có thể cung cấp phân loại lỗi mà không cần message |
| ID người dùng/tenant | Cân nhắc nhu cầu và chính sách; không mặc định mọi ID đều vô hại |
| Incident/trace ID | Dùng để tương quan; nguồn và định dạng phải được kiểm soát |

Phân loại phụ thuộc hệ thống và loại dữ liệu. Một giá trị không phải mật khẩu vẫn có thể là dữ liệu cần bảo vệ hoặc có thể kết hợp với dữ liệu khác để xác định một người.

## 3. Cấu hình log MyBatis theo đúng logger thực tế

Khi dùng logging backend như SLF4J, MyBatis có thể ghi SQL và tham số ở DEBUG; TRACE có thể ghi chi tiết hơn, gồm từng hàng kết quả. Không bật TRACE rộng cho toàn bộ mapper trên dữ liệu thật chỉ để tìm một lỗi ở một chức năng.

Ví dụ cấu hình Spring Boot với SLF4J:

```yaml
mybatis:
  configuration:
    log-impl: org.apache.ibatis.logging.slf4j.Slf4jImpl

logging:
  level:
    com.example.shop.order.persistence.mybatis: INFO
    com.example.shop.customer.persistence.mybatis: INFO
    com.example.shop.persistence.generated.mapper: INFO
    org.apache.ibatis: WARN
```

Các namespace/package trong ví dụ phải được thay bằng namespace thật của Mapper. Mapped statement thường dùng category liên quan đến namespace hoặc statement ID, nên chỉ đặt `org.apache.ibatis` về WARN chưa chắc đã tắt SQL log ở category của mapper.

Nếu cấu hình có log prefix hoặc quy ước category khác, cần kiểm tra đúng tên logger được phát ra. Không chỉ nhìn file cấu hình rồi kết luận tham số đã được tắt.

### Tránh nhầm StdOutImpl với logger được quản lý

`org.apache.ibatis.logging.stdout.StdOutImpl` ghi ra stdout theo cơ chế của nó. Cấu hình level cho SLF4J không tự kiểm soát đầy đủ một nguồn đang ghi thẳng stdout.

Một lựa chọn khác, nếu muốn tắt log do MyBatis phát ra, là chọn:

```yaml
mybatis:
  configuration:
    log-impl: org.apache.ibatis.logging.nologging.NoLoggingImpl
```

Đây là lựa chọn thay cho cấu hình `Slf4jImpl`, không phải hai giá trị cùng bật. Nó không tắt các log từ JDBC proxy, ứng dụng, driver, APM hoặc database server.

Sau khi hạn chế SQL log, vẫn có thể quan sát hiệu năng bằng metric và log metadata được thiết kế riêng.

## 4. Đừng chỉ che dòng Parameters

Ngay cả khi bỏ dòng tham số, SQL text vẫn có thể chứa dữ liệu:

```xml
WHERE email = '${email}'
```

Đoạn này vừa có vấn đề về cách dựng SQL vừa làm email xuất hiện trong văn bản câu lệnh. Cần sửa luồng thành binding phù hợp:

```xml
WHERE email = #{email}
```

rồi kiểm soát parameter log riêng.

Dữ liệu cũng có thể được đưa vào comment phục vụ tracing:

```text
/* customerEmail=... */ SELECT ...
```

Không thêm thông tin cá nhân hoặc token vào comment SQL. Comment có thể đi qua application log, driver, APM và slow-query log của database.

SQL tự viết còn có thể chứa literal nhạy cảm ngay trong mã hoặc template. Vì vậy, chỉ thay `Parameters:` bằng một chuỗi khác không phải giải pháp tổng thể.

## 5. Masking ở lớp quan sát không được làm đổi dữ liệu thực thi

Một interceptor muốn ghi log an toàn có thể tạo một biểu diễn chẩn đoán riêng. Không nên sửa đối tượng tham số gốc thành `***` rồi gọi `invocation.proceed()`.

Nếu làm vậy:

- Database có thể nhận giá trị đã che thay vì giá trị thật.
- Cache key và giá trị thực thi có thể không còn nhất quán.
- Một object được dùng tiếp trong nghiệp vụ có thể bị thay đổi ngoài ý muốn.
- Request đồng thời có thể bị ảnh hưởng nếu object hoặc cấu trúc dùng chung bị sửa.

Cần tách:

```text
Tham số thật → MyBatis/JDBC thực thi.

Metadata hoặc biểu diễn được phép → hệ thống log.
```

Nếu không có nhu cầu đọc giá trị tham số để vận hành, không resolve chúng chỉ để đưa vào một hàm che. Ghi statement ID và thời gian thường đơn giản và ít rủi ro hơn.

### Che theo tên field không luôn đầy đủ

MyBatis có thể nhận DTO, scalar, map do `@Param`, collection, additional parameters của SQL động hoặc giá trị do `TypeHandler` xử lý. Một blacklist chỉ tìm các key `password`, `token`, `email` có thể bỏ sót alias, thuộc tính lồng nhau và giá trị được ghi qua `toString()`.

Đây là lý do allowlist metadata thường dễ kiểm chứng hơn một serializer ghi mọi object rồi xóa vài field.

## 6. Không dùng regex như bộ hiểu SQL tổng quát

Một regex có thể hỗ trợ che một định dạng đã biết, nhưng SQL và log thực tế có nhiều dạng:

- Literal và escape phụ thuộc dialect.
- JSON chứa dấu nháy và giá trị lồng nhau.
- SQL nhiều dòng hoặc comment.
- Giá trị kiểu ngày, nhị phân hoặc array.
- Thông điệp lỗi driver có cấu trúc riêng.
- Dữ liệu đã bị ghép thành SQL bởi một proxy.

Xử lý “thay mọi chuỗi trong dấu nháy thành `***`” có thể bỏ sót dữ liệu hoặc làm mất thông tin cú pháp cần chẩn đoán mà vẫn chưa an toàn.

Nếu có một pipeline redaction chuyên dụng, nó cần được kiểm chứng với đúng các nguồn log và định dạng được hỗ trợ. Chỉ gọi một hàm tên `sanitize()` không chứng minh nội dung đã được xử lý đầy đủ.

Che một phần cũng không tự làm dữ liệu vô danh. Hash trực tiếp email hoặc số điện thoại có thể bị đối chiếu với tập giá trị dự đoán. Nếu cần một giá trị tương quan ổn định, phải thiết kế cơ chế, quyền truy cập và vòng đời phù hợp, không mặc định hash là đủ.

## 7. Exception thường chứa dữ liệu nhiều hơn người viết dự đoán

Một lỗi vi phạm unique constraint có thể chứa giá trị khóa bị trùng. Lỗi SQL có thể chứa statement. Lỗi kết nối có thể chứa host hoặc URL. Các wrapper như MyBatis exception hoặc Spring `DataAccessException` có thể đưa thông tin cause vào message.

Các mẫu sau có thể làm lộ nội dung:

```java
log.error("Database failed: {}", exception.getMessage());
```

```java
log.error("Database failed", exception);
```

Mẫu thứ hai hữu ích cho chẩn đoán nhưng thường ghi cả message và cause chain. Nó không tự an toàn chỉ vì không nối chuỗi bằng `+`.

Tương tự, trả trực tiếp:

```java
return exception.getMessage();
```

cho client có thể đưa SQL, tên constraint và dữ liệu bind ra khỏi hệ thống.

Cần có hai hợp đồng riêng:

- Phản hồi công khai chứa mã lỗi và thông tin phù hợp với người dùng.
- Chẩn đoán nội bộ chứa metadata được phép và khả năng tương quan để điều tra.

Nếu tổ chức cần giữ chẩn đoán chi tiết hơn, kênh đó phải có chính sách dữ liệu, redaction, quyền truy cập và thời gian lưu rõ ràng. “Chỉ là log nội bộ” không đủ để bỏ qua phân loại dữ liệu.

## 8. Ví dụ phản hồi lỗi có incident ID

Ví dụ sau dành cho Spring Framework 6/Spring Boot 3 trở lên với Java 17. Nó xử lý một lỗi dữ liệu chưa được phân loại thành lỗi nghiệp vụ, trả phản hồi chung và chỉ ghi metadata giới hạn.

```java
package com.example.web;

import java.sql.SQLException;
import java.util.UUID;

import org.springframework.dao.DataAccessException;
import org.springframework.http.HttpStatus;
import org.springframework.http.ProblemDetail;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice
public class DatabaseErrorHandler {
    private static final System.Logger LOG =
        System.getLogger(DatabaseErrorHandler.class.getName());

    @ExceptionHandler(DataAccessException.class)
    public ResponseEntity<ProblemDetail> handle(DataAccessException error) {
        String incidentId = UUID.randomUUID().toString();
        String sqlState = safeSqlState(error);

        LOG.log(
            System.Logger.Level.ERROR,
            "event=db_failure"
                + " incidentId=" + incidentId
                + " exceptionType=" + error.getClass().getSimpleName()
                + " sqlState=" + sqlState
        );

        ProblemDetail body = ProblemDetail.forStatusAndDetail(
            HttpStatus.INTERNAL_SERVER_ERROR,
            "Không thể hoàn tất yêu cầu. Hãy dùng mã sự cố khi liên hệ hỗ trợ."
        );
        body.setTitle("Không thể xử lý yêu cầu");
        body.setProperty("incidentId", incidentId);

        return ResponseEntity
            .status(HttpStatus.INTERNAL_SERVER_ERROR)
            .body(body);
    }

    private static String safeSqlState(Throwable error) {
        Throwable current = error;
        for (int depth = 0; current != null && depth < 12; depth++) {
            if (current instanceof SQLException sqlError) {
                String state = sqlError.getSQLState();
                if (state != null && state.matches("[0-9A-Z]{5}")) {
                    return state;
                }
            }
            current = current.getCause();
        }
        return "unknown";
    }
}
```

Các lựa chọn đáng chú ý:

- Incident ID được sinh phía server, không lấy nguyên chuỗi tùy ý từ request.
- Không gọi `getMessage()` để tạo log hoặc response.
- Không truyền exception làm đối số throwable của logger trong ví dụ.
- Chỉ giữ SQLSTATE khi đúng định dạng đã chọn; không biến một chuỗi tùy ý thành trường log.
- Không bắt lỗi trong service rồi trả thành công, nên không chủ động che thất bại của use case bằng một kết quả giả.

Handler này không bao phủ mọi lỗi của mọi tích hợp. Dự án dùng MyBatis thuần, exception khác hoặc pipeline HTTP khác cần có xử lý tương ứng. Nếu đã có lỗi nghiệp vụ được phân loại như xung đột dữ liệu, có thể trả mã HTTP và mã nghiệp vụ phù hợp bằng một handler riêng.

Không nên dùng mọi nội dung constraint từ driver làm thông điệp công khai. Nếu cần nhận diện một constraint, dùng một bảng ánh xạ hẹp sang mã nghiệp vụ đã định nghĩa và vẫn kiểm soát dữ liệu trả về.

## 9. Cấu hình phản hồi lỗi mặc định

Một cấu hình Spring Boot có thể hạn chế các trường lỗi mặc định:

```yaml
server:
  error:
    include-message: never
    include-binding-errors: never
    include-stacktrace: never
    include-exception: false
```

Các thiết lập này không tự sửa một `@ExceptionHandler` đang trả `exception.getMessage()`, một filter tự ghi response hoặc một controller trả nguyên request/exception object.

Cần kiểm tra cả:

- Lỗi từ endpoint thông thường.
- Lỗi trước khi vào controller.
- Validation error có rejected value nhạy cảm.
- Authentication/authorization handler tùy biến.
- Async task hoặc export có cơ chế báo lỗi riêng.

Một trang lỗi không có stack trace vẫn có thể chứa dữ liệu nhạy cảm nếu phần `detail` được lấy trực tiếp từ driver.

## 10. Thiết kế quan sát đủ dùng mà không ghi payload

Một interceptor đo hiệu năng thường có thể chỉ giữ:

```text
MappedStatement ID
Loại thao tác
Thời gian đã trôi qua
Thành công/thất bại
Loại lỗi hoặc mã lỗi đã chuẩn hóa
Incident/trace ID theo hợp đồng
```

Statement ID giúp người vận hành tìm SQL trong mã nguồn. Metric theo loại thao tác hoặc statement ID có thể giúp phát hiện truy vấn chậm mà không cần giá trị bind.

Không dùng email, token, raw SQL hoặc incident ID riêng cho từng request làm nhãn metric. Ngoài vấn đề dữ liệu, số lượng nhãn có thể tăng không kiểm soát.

Nếu cần chẩn đoán một lỗi cụ thể, có thể dùng dữ liệu tổng hợp, fixture giả hoặc một kênh điều tra được cấp quyền và giới hạn thời gian. Không bật log tham số toàn hệ thống trong thời gian dài chỉ vì một use case đang gặp lỗi.

Khi truyền correlation ID từ client, cần kiểm tra định dạng và độ dài theo hợp đồng hoặc thay bằng ID do server sinh. Chuỗi không kiểm soát có thể tạo log nhiều dòng, làm khó tìm kiếm hoặc gây tải cho hệ thống log.

## 11. Xem toàn bộ đường đi của log

```mermaid
flowchart LR
    A[MyBatis và ứng dụng] --> C[stdout hoặc appender]
    B[JDBC proxy / APM] --> C
    C --> D[Collector]
    D --> E[Kho log / trace]
    E --> F[Dashboard / export / hệ thống cảnh báo]
```

Che dữ liệu sau khi nó đã được gửi qua nhiều hệ thống có thể quá muộn. Ưu tiên giảm nội dung nhạy cảm ngay tại nguồn, rồi dùng các lớp kiểm soát bổ sung ở pipeline nếu cần.

Những nơi cần rà soát gồm:

- Cấu hình logging trong từng profile.
- SQL logger của datasource proxy hoặc driver.
- Thuộc tính SQL/parameter của trace span.
- Slow-query log và audit log của database.
- Công cụ support có quyền export log.
- File log cũ, bản sao lưu và môi trường staging.

Môi trường development không tự làm dữ liệu an toàn. Một database sao chép từ production vẫn có thể chứa dữ liệu thật, còn stdout trên container có thể được thu gom vào kho log tập trung.

## 12. Quyền truy cập và vòng đời dữ liệu log

Ngay cả khi đã giảm dữ liệu, log vận hành vẫn cần được kiểm soát:

- Quyền đọc theo vai trò và nhu cầu công việc.
- Quyền export và chia sẻ được quản lý.
- Thời gian lưu phù hợp với mục đích.
- Bảo vệ dữ liệu khi truyền và lưu theo hạ tầng của hệ thống.
- Cơ chế ghi nhận thay đổi cấu hình logging khi có yêu cầu vận hành.

Không đưa một log chứa dữ liệu thật vào ticket, ảnh chụp hoặc đoạn chat rộng hơn chỉ vì log gốc nằm trong hệ thống nội bộ. Khi tạo ví dụ hỗ trợ, dùng dữ liệu giả hoặc một bản đã xử lý theo chính sách.

Một debug switch cần có phạm vi, người chịu trách nhiệm và thời điểm kết thúc rõ ràng. Kiểm soát này giúp tránh việc log chi tiết được bật tạm rồi trở thành cấu hình lâu dài.

## 13. Kiểm thử bằng dữ liệu mồi tổng hợp

Có thể dùng các giá trị giả dễ nhận diện, chẳng hạn một chuỗi token thử nghiệm hoặc email ở miền dành cho ví dụ, rồi chủ động gây các tình huống:

- Query thành công với tham số nhạy cảm giả.
- Vi phạm unique constraint.
- Lỗi mapping hoặc `TypeHandler`.
- SQL động có collection/JSON.
- Lỗi kết nối trong cấu hình kiểm thử.
- Validation error.

Thu thập các kênh liên quan và kiểm tra dữ liệu mồi không xuất hiện ở nơi bị cấm:

```text
Application log
stdout/stderr
HTTP response body
Trace attributes trong môi trường kiểm thử
Log của proxy/driver nếu có
```

Đồng thời kiểm tra metadata cần thiết vẫn còn: incident ID khớp giữa response và event, statement ID hoặc loại thao tác có thể tìm được theo thiết kế, mã lỗi công khai ổn định.

### Các lỗi kiểm thử dễ bỏ qua

- Chỉ kiểm tra config level, không kiểm tra output thật.
- Chỉ kiểm tra tham số, bỏ qua kết quả TRACE.
- Chỉ kiểm tra exception ngoài cùng, bỏ qua cause chain.
- Chỉ che email, không phát hiện JSON hoặc alias tham số.
- Test handler trực tiếp nhưng không đi qua lỗi driver thật.
- Tắt log MyBatis nhưng quên proxy vẫn ghi SQL đã ghép giá trị.

Không dùng secret thật để kiểm chứng việc che secret. Dữ liệu mồi tổng hợp giúp phát hiện rò rỉ mà không tạo thêm một lần lộ dữ liệu thật.

## 14. Ranh giới cần duy trì

SQL log và thông báo lỗi là đầu ra của hệ thống, cần có hợp đồng dữ liệu giống những đầu ra khác. Chỉ ghi những metadata được phép, giữ dữ liệu thật trong luồng binding, và phân tách phản hồi công khai khỏi chẩn đoán nội bộ.

Với MyBatis, điều đó có nghĩa kiểm soát namespace logger, parameter/result logging, exception chain và các lớp quan sát JDBC bên ngoài. Một incident ID cùng metadata phù hợp thường giúp điều tra sự cố mà không cần đưa toàn bộ SQL, tham số và thông điệp driver vào log hoặc phản hồi cho người dùng.