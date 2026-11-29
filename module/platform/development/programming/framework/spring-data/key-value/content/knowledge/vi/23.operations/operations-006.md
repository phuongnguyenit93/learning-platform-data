# Không đưa dữ liệu nhạy cảm hoặc biểu thức không tin cậy vào log và truy vấn

Ứng dụng dùng Spring Data KeyValue thường ghi nhận hoạt động lưu trữ để chẩn đoán lỗi, theo dõi hiệu năng và kiểm tra hành vi nghiệp vụ. Ứng dụng cũng nhận tham số từ API hoặc message để tạo điều kiện truy vấn. Hai việc này cần được thiết kế cẩn thận: log có thể làm lộ dữ liệu nhạy cảm, còn việc ghép trực tiếp biểu thức hoặc tên property do người dùng cung cấp vào truy vấn có thể làm thay đổi ý nghĩa truy vấn hoặc tạo tải không mong muốn.

Với Spring Data KeyValue, service thường thao tác qua `KeyValueTemplate` hoặc repository; query được mô tả bằng `KeyValueQuery` và `Criteria`, sau đó query engine cùng adapter thực thi trên keyspace. Cách xây dựng query bằng API có cấu trúc giúp tách giá trị đầu vào khỏi cấu trúc điều kiện. Tuy nhiên, ứng dụng vẫn phải kiểm soát property path, toán tử, sort, keyspace và các lệnh đặc thù nếu custom adapter gọi backend bằng command hoặc query language riêng.

## 1. Rủi ro khi ghi log và tạo truy vấn không an toàn

Log và query có mục đích khác nhau nhưng đều có thể nhận dữ liệu từ entity hoặc request:

| Vùng xử lý | Rủi ro | Ví dụ |
|---|---|---|
| Log ứng dụng | Lộ thông tin bí mật | Ghi toàn bộ entity chứa access token hoặc email |
| Log ứng dụng | Log forging | Input chứa CR/LF tạo thêm dòng log giả |
| Log ứng dụng | Tăng dung lượng và chi phí | Ghi payload lớn hoặc lặp log trong vòng lặp |
| Query | Thay đổi ý nghĩa điều kiện | Ghép chuỗi đầu vào vào biểu thức query tự xây dựng |
| Query | Truy cập property ngoài dự kiến | Dùng trực tiếp field path do client gửi |
| Query | Tạo tải lớn | Cho phép filter/sort tùy ý hoặc giới hạn không kiểm soát |
| Adapter tùy chỉnh | Command injection | Ghép giá trị vào câu lệnh riêng của backend |

Map adapter lưu dữ liệu trong JVM không làm các rủi ro này biến mất. Dữ liệu vẫn có thể xuất hiện trong log, và query vẫn có thể được xây dựng từ đầu vào không tin cậy. Nếu sau này thay Map adapter bằng backend khác, quy tắc an toàn ở tầng ứng dụng vẫn cần được giữ.

Entity dùng trong các ví dụ truy vấn:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("sessions")
public class Session {

    @Id
    private String id;
    private String customerName;
    private String status;
    private String state;
    private String accessToken;

    protected Session() {
    }

    public Session(String id, String customerName, String state) {
        this(id, customerName, state, null);
    }

    public Session(String id, String customerName, String state, String accessToken) {
        this.id = id;
        this.customerName = customerName;
        this.status = state;
        this.state = state;
        this.accessToken = accessToken;
    }

    public String getId() { return id; }
    public String getCustomerName() { return customerName; }
    public String getStatus() { return status; }
    public String getState() { return state; }
    public String getAccessToken() { return accessToken; }
}
```

## 2. Nhận diện dữ liệu không nên ghi vào log

Không ghi trực tiếp toàn bộ entity, request DTO, Map entry hoặc query object nếu chúng có thể chứa dữ liệu nhạy cảm. Các loại dữ liệu cần tránh ghi nguyên văn gồm:

- Mật khẩu, password hash, API key, access token, refresh token và session secret.
- Cookie, authorization header, private key, credential hoặc chuỗi kết nối có thông tin xác thực.
- Dữ liệu cá nhân hoặc dữ liệu nghiệp vụ nhạy cảm như địa chỉ, số điện thoại, email, thông tin thanh toán hay nội dung riêng tư.
- Payload đầy đủ, nội dung file, dữ liệu người dùng nhập và các trường không cần thiết để chẩn đoán.
- Query có chứa giá trị nhạy cảm hoặc biểu thức nội bộ của backend.

Ngay cả ID cũng có thể tiết lộ thông tin nếu ID chứa email, số điện thoại hoặc mã khách hàng có thể liên kết với một cá nhân. Hãy phân loại dữ liệu trước khi quyết định trường nào được phép xuất hiện trong log.

Thông tin thường đủ cho log vận hành là operation, loại entity, keyspace cố định, kết quả thành công/thất bại, thời gian thực thi, số lượng kết quả đã giới hạn và correlation ID được tạo cho request. Chỉ ghi ID nghiệp vụ khi chính sách dữ liệu cho phép và thực sự cần thiết.

## 3. Tránh log toàn bộ entity hoặc query

Ví dụ không an toàn:

```java
log.info("Saving session: {}", session);
log.debug("Executing query: {}", query);
log.error("Request failed: {}", requestDto, exception);
```

Các lệnh trên gọi `toString()` hoặc đưa object vào logging framework. Nếu `toString()` của entity chứa token, dữ liệu cá nhân hoặc payload, những giá trị đó có thể bị ghi vào log. Query object cũng có thể chứa các giá trị lọc cần giữ kín.

Nên log metadata đã chọn lọc:

```java
log.info(
    "key_value_operation operation={} entityType={} keyspace={} outcome={} durationMs={}",
    "update",
    "Session",
    "sessions",
    "success",
    durationMs
);
```

Ví dụ này ghi tên thao tác, kiểu entity, keyspace, kết quả và thời gian. Nó không ghi toàn bộ entity, session ID hay query value. Các trường như entity type và keyspace nên lấy từ cấu hình hoặc metadata đáng tin cậy, không lấy tùy tiện từ request.

### Placeholder không tự redaction

SLF4J placeholder (`{}`) giúp tránh nối chuỗi khi log level bị tắt, nhưng không tự che dữ liệu nhạy cảm. Lệnh `log.info("token={}", token)` vẫn ghi nguyên token nếu level INFO được bật. Redaction phải được thực hiện theo chính sách dữ liệu trước khi đưa giá trị vào logger; tốt hơn là không truyền secret vào logger ngay từ đầu.

## 4. Ghi log lỗi mà không làm lộ dữ liệu

Khi bắt exception, không nên tự động ghi request hoặc entity liên quan:

```java
try {
    template.update(session);
} catch (RuntimeException exception) {
    log.error("Update failed for session {}: {}", session.getId(), exception.getMessage());
    throw exception;
}
```

Ví dụ trên có thể làm lộ ID hoặc giá trị trong exception message, tùy adapter và loại lỗi. Cách an toàn hơn là ghi mã lỗi, loại exception và correlation ID; chỉ ghi stack trace theo chính sách logging đã đánh giá nội dung exception:

```java
try {
    template.update(session);
} catch (RuntimeException exception) {
    log.error(
        "key_value_operation_failed operation={} entityType={} errorType={} correlationId={}",
        "update",
        "Session",
        exception.getClass().getSimpleName(),
        correlationId
    );
    throw exception;
}
```

Nếu cần stack trace để điều tra, hãy bảo đảm exception từ adapter không chứa secret hoặc dữ liệu nhạy cảm trong message, và log sink có phân quyền, thời hạn lưu cùng chính sách truy cập phù hợp. Không nên nuốt exception chỉ để tránh log; cần truyền lỗi theo hợp đồng của service và ghi thông tin an toàn đủ để truy vết.

## 5. Ngăn log forging từ dữ liệu không tin cậy

Nếu log một chuỗi do client gửi, ký tự xuống dòng có thể làm giả cấu trúc log:

```text
input = "normal-value\nINFO authentication succeeded user=admin"
```

Nếu logger ghi nguyên văn input, một dòng dữ liệu có thể xuất hiện như hai dòng log riêng. Ưu tiên không ghi raw input. Nếu một trường không nhạy cảm bắt buộc phải log, hãy chuẩn hóa ký tự điều khiển và giới hạn độ dài:

```java
private String safeLogField(String value) {
    if (value == null) {
        return "null";
    }

    String normalized = value.replaceAll("[\\r\\n\\p{Cntrl}]", "_");
    return normalized.length() <= 80
        ? normalized
        : normalized.substring(0, 80);
}
```

Hàm này chỉ là biện pháp giảm nguy cơ log forging cho một trường văn bản; nó không phải cơ chế che secret. Không dùng nó để biến password/token thành dữ liệu “an toàn để log”. Secret vẫn phải bị loại khỏi log.

## 6. Xây dựng query bằng `Criteria`, không ghép biểu thức chuỗi

Với Spring Data KeyValue, nên tạo điều kiện bằng API có cấu trúc:

```java
import org.springframework.data.keyvalue.core.query.Criteria;
import org.springframework.data.keyvalue.core.query.KeyValueQuery;

String requestedStatus = request.status();

KeyValueQuery<Criteria> query = new KeyValueQuery<>(
    Criteria.where("status").is(requestedStatus)
);

Iterable<Session> sessions = template.find(query, Session.class);
```

`status` là property cố định do ứng dụng định nghĩa; `requestedStatus` là giá trị được truyền vào điều kiện. Query model giữ cấu trúc điều kiện tách biệt với giá trị so sánh. Một chuỗi có ký tự đặc biệt được truyền như value vẫn là dữ liệu cần so sánh, không phải một phần cú pháp được nối vào query string.

Không nên xây dựng một query language bằng cách nối trực tiếp đầu vào:

```java
// Pseudocode không an toàn cho một query parser tự xây dựng.
String expression = "status = '" + request.status() + "'";
executeExpression(expression);
```

Đây là ví dụ minh họa rủi ro của query parser hoặc command builder tự viết, không phải API `KeyValueTemplate`. Nếu custom adapter dùng backend command language, hãy dùng API parameter/binding của client backend hoặc cơ chế encode chính thức; không ghép giá trị thô vào command.

## 7. Property path và toán tử phải nằm trong allowlist

Giá trị so sánh có thể đến từ request sau khi validate. Nhưng tên property và toán tử quyết định cấu trúc truy vấn, nên không nên nhận trực tiếp các giá trị đó từ client:

```java
// Không an toàn: client kiểm soát cả cấu trúc query.
Criteria.where(request.field()).is(request.value());
```

Client có thể gửi property nội bộ, nested path không dự kiến hoặc field có chi phí truy vấn lớn. Thay vào đó, ánh xạ lựa chọn công khai sang property cố định:

```java
private String resolveSearchProperty(String requestedField) {
    return switch (requestedField) {
        case "status" -> "status";
        case "customerName" -> "customerName";
        default -> throw new IllegalArgumentException("Trường tìm kiếm không được hỗ trợ");
    };
}

public Iterable<Session> search(String field, String value) {
    String property = resolveSearchProperty(field);

    KeyValueQuery<Criteria> query = new KeyValueQuery<>(
        Criteria.where(property).is(value)
    );

    return template.find(query, Session.class);
}
```

Allowlist xác định chính xác những property nào được phép truy vấn. Nếu mỗi property có kiểu dữ liệu hoặc toán tử khác nhau, hãy ánh xạ thành nhánh xử lý riêng thay vì dùng một chuỗi chung cho mọi trường hợp.

Tương tự, sort field và direction cần được kiểm soát:

```java
private String resolveSortProperty(String requestedSort) {
    return switch (requestedSort) {
        case "createdAt" -> "createdAt";
        case "status" -> "status";
        default -> "createdAt";
    };
}
```

Sau đó tạo `Sort` từ property đã ánh xạ và chiều sắp xếp được validate. Không đưa trực tiếp tên class, tên keyspace, property path hoặc toán tử do client cung cấp vào reflection hay query engine.

## 8. Validate giá trị và giới hạn chi phí truy vấn

Tách value khỏi cấu trúc query không loại bỏ nhu cầu validate. Giá trị đầu vào vẫn có thể làm query quá rộng hoặc gây tải lớn:

- Giới hạn độ dài chuỗi tìm kiếm và kích thước tập giá trị trong `In`.
- Kiểm tra kiểu dữ liệu, khoảng số và định dạng ngày giờ.
- Giới hạn `offset`, `rows` hoặc `pageSize`; không cho phép client yêu cầu toàn bộ keyspace ngoài use case được phép.
- Chỉ cho phép toán tử và property phù hợp với chức năng API.
- Đặt timeout hoặc giới hạn tài nguyên ở tầng backend nếu adapter hỗ trợ.
- Cẩn trọng với regex hoặc biểu thức có thể gây thời gian xử lý tăng rất lớn.

Ví dụ validate giới hạn trang:

```java
private static final int MAX_PAGE_SIZE = 100;

private int validatePageSize(int requestedSize) {
    if (requestedSize < 1 || requestedSize > MAX_PAGE_SIZE) {
        throw new IllegalArgumentException("pageSize không hợp lệ");
    }
    return requestedSize;
}
```

Với Map adapter, query theo property có thể phải duyệt nhiều value. Một query hợp lệ về cú pháp vẫn có thể gây tải lớn nếu keyspace tăng nhanh. Validate phạm vi và giới hạn kết quả là một phần của bảo vệ vận hành.

## 9. Kiểm soát keyspace và ID

`@KeySpace` là metadata của entity, ví dụ:

```java
@KeySpace("sessions")
public class Session {
    @Id
    private String id;
}
```

Keyspace nên được xác định trong model/configuration của ứng dụng. Không nên để client truyền tên keyspace tùy ý rồi dùng trực tiếp trong `KeyValueOperations` hoặc custom adapter:

```java
// Không an toàn nếu request.keyspace() không được kiểm soát.
operations.findById(request.id(), request.keyspace());
```

Hãy ánh xạ lựa chọn nghiệp vụ sang tập keyspace cố định, hoặc để service gọi repository gắn với entity type đã biết. ID cũng cần kiểm tra độ dài, định dạng và quyền truy cập; biết ID không đồng nghĩa người gọi được phép đọc hoặc sửa entity đó.

## 10. Không thực thi biểu thức hoặc class name do người dùng cung cấp

Một custom adapter hoặc query service có thể có nhu cầu hỗ trợ bộ lọc linh hoạt. Không nên nhận một đoạn expression, tên class Java, property path hoặc đoạn script rồi thực thi trực tiếp.

Thay vào đó:

1. Định nghĩa request DTO có các trường được hỗ trợ rõ ràng.
2. Validate từng trường và kiểu dữ liệu.
3. Ánh xạ field/operator qua enum hoặc allowlist nội bộ.
4. Tạo `Criteria` từ các nhánh code đã kiểm soát.
5. Truyền value như dữ liệu, không ghép vào cú pháp backend.
6. Giới hạn số điều kiện, kích thước collection và độ sâu property path.

Nếu backend có query language riêng, dùng parameter binding hoặc API builder của backend. `KeyValueQuery` không phải bảo đảm rằng mọi adapter đều có cùng cơ chế binding hoặc cùng khả năng chống injection ở tầng command.

## 11. Log audit và log chẩn đoán có mục tiêu khác nhau

Log chẩn đoán giúp vận hành tìm lỗi và đo hiệu năng. Audit log ghi lại hành động có ý nghĩa bảo mật hoặc nghiệp vụ, ví dụ ai đã thay đổi trạng thái của một đối tượng và khi nào.

Không nên dùng log debug chứa toàn bộ entity để thay thế audit log. Audit event cần được thiết kế theo schema có kiểm soát, có phân quyền đọc, chính sách lưu giữ và khả năng phát hiện sửa đổi nếu yêu cầu nghiệp vụ cần. Nếu audit phải tồn tại sau khi tiến trình dừng, không lưu duy nhất trong Map adapter hoặc log buffer trong bộ nhớ.

Ví dụ payload audit tối thiểu:

```java
import java.time.Instant;

public record SessionStateChangedAudit(
    String eventId,
    String actorReference,
    String entityType,
    String operation,
    String outcome,
    Instant occurredAt
) {
}
```

`actorReference` nên là định danh nội bộ hoặc đã được pseudonymize theo chính sách. Không đưa token, mật khẩu hoặc toàn bộ session vào audit event. Nếu cần liên kết với entity cụ thể, dùng reference đã được đánh giá về mức độ nhạy cảm.

## 12. Kiểm thử log không chứa secret

Một kiểm thử có thể phát hiện secret bị ghi nhầm bằng cách dùng giá trị giả và xác minh output log không chứa giá trị đó. Ví dụ với Spring Boot `OutputCaptureExtension`:

```java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.boot.test.system.CapturedOutput;
import org.springframework.boot.test.system.OutputCaptureExtension;

@ExtendWith(OutputCaptureExtension.class)
class SessionLoggingTest {

    private static final Logger log = LoggerFactory.getLogger(SessionLoggingTest.class);

    @Test
    void doesNotWriteSessionSecretToLogs(CapturedOutput output) {
        String secret = "test-secret-do-not-log";

        Session session = new Session("s-log-1", "customer-1", "ACTIVE", secret);
        log.info("session_operation operation={} entityType={} outcome={}",
            "update", Session.class.getSimpleName(), "success");

        assertThat(session.getAccessToken()).isEqualTo(secret);
        assertThat(output.getAll())
            .doesNotContain(secret)
            .doesNotContain("Authorization:");
    }
}
```

Ví dụ gọi logger trực tiếp để minh họa rằng secret đang có trong entity nhưng không được đưa vào log. Trong test của ứng dụng, nên thay lời gọi logger bằng lời gọi service cần kiểm tra và giữ nguyên assertion rằng output không chứa secret. Ngoài secret, nên kiểm tra dữ liệu cá nhân, raw query và chuỗi chứa CR/LF không tạo log entry giả.

## 13. Kiểm thử value không bị diễn giải thành cấu trúc query

Với query được xây dựng bằng `Criteria`, hãy kiểm tra chuỗi giống biểu thức tấn công được xử lý như một giá trị thông thường:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.ArrayList;
import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.data.keyvalue.core.KeyValueTemplate;
import org.springframework.data.keyvalue.core.query.Criteria;
import org.springframework.data.keyvalue.core.query.KeyValueQuery;

@SpringBootTest
class SessionQuerySafetyTest {

    @Autowired
    KeyValueTemplate template;

@Test
void treatsExpressionLikeInputAsAValue() {
    String literal = "ACTIVE' OR status = 'ADMIN";

    template.insert(new Session("s-1", "customer-1", literal));
    template.insert(new Session("s-2", "customer-2", "ACTIVE"));

    KeyValueQuery<Criteria> query = new KeyValueQuery<>(
        Criteria.where("state").is(literal)
    );

    List<Session> result = new ArrayList<>();
    template.find(query, Session.class).forEach(result::add);

    assertThat(result).extracting(Session::getId).containsExactly("s-1");
}
}
```

Test này minh họa rằng giá trị chứa ký tự giống cú pháp được truyền vào `Criteria.is(...)` như dữ liệu so sánh. Hãy chạy test trên query engine/adapter thực tế. Nếu custom adapter chuyển Criteria thành command riêng, cần thêm integration test xác nhận adapter encode/bind value đúng cách.

Các test khác nên bao gồm:

1. Field ngoài allowlist bị từ chối trước khi query được tạo.
2. Toán tử không được hỗ trợ không thể được client bật tùy ý.
3. Page size, offset và kích thước tập giá trị nằm trong giới hạn.
4. Keyspace không được lấy tùy ý từ request.
5. Log không chứa password, token, payload hoặc raw query.
6. Chuỗi chứa CR/LF không thể giả mạo một log entry khác.
7. Exception message từ adapter không làm lộ secret qua log.

## 14. Lỗi thường gặp

**Log toàn bộ entity để debug.** `toString()` có thể chứa secret hoặc dữ liệu cá nhân. Hãy log metadata đã chọn lọc.

**Nghĩ rằng placeholder `{}` tự che dữ liệu.** Placeholder chỉ hỗ trợ định dạng log; nó không redaction.

**Log query để biết vì sao kết quả rỗng.** Query có thể chứa giá trị nhạy cảm. Hãy log tên operation, loại query và số lượng kết quả thay vì raw query.

**Cho client quyết định property path.** Tên field là cấu trúc truy vấn; dùng allowlist và ánh xạ nội bộ.

**Ghép chuỗi đầu vào vào backend command.** Dùng Criteria hoặc API parameter/binding của backend.

**Chỉ validate cú pháp mà không giới hạn chi phí.** Query đúng cú pháp vẫn có thể quét toàn keyspace hoặc xử lý quá nhiều phần tử.

**Cho rằng Map adapter không cần query safety.** Dữ liệu có thể vẫn bị truy vấn sai phạm vi hoặc gây tải lớn; adapter khác trong tương lai còn có command language riêng.

**Nuốt exception để tránh ghi dữ liệu nhạy cảm.** Hãy ghi metadata an toàn, giữ nguyên xử lý lỗi và kiểm soát exception message/stack trace.

## 15. Checklist vận hành an toàn

- Không log toàn bộ entity, DTO, Map entry, token hoặc query value.
- Chỉ ghi trường log đã được phân loại và cho phép.
- Dùng correlation ID và operation metadata để truy vết.
- Kiểm soát CR/LF, ký tự điều khiển và độ dài nếu phải log input không nhạy cảm.
- Không coi SLF4J placeholder là cơ chế redaction.
- Tạo Criteria bằng API có cấu trúc; truyền giá trị như data.
- Allowlist property, sort field và toán tử.
- Không thực thi expression, class name hoặc backend command do client cung cấp.
- Validate kiểu dữ liệu, độ dài, offset, page size và kích thước tập giá trị.
- Xác định keyspace từ entity metadata hoặc cấu hình đáng tin cậy.
- Kiểm tra quyền truy cập entity; ID không phải bằng chứng authorization.
- Tách audit log khỏi log chẩn đoán và áp dụng retention/access control.
- Kiểm thử log không chứa secret và query coi input đặc biệt là value.
- Kiểm thử custom adapter trên backend thực tế nếu có query/command riêng.

Không đưa dữ liệu nhạy cảm hoặc biểu thức không tin cậy vào log và truy vấn là nguyên tắc xuyên suốt từ service đến adapter. Hãy log metadata tối thiểu, xây query từ Criteria và property allowlist, validate giới hạn truy vấn, đồng thời kiểm thử cả rò rỉ log lẫn cách adapter xử lý value đầu vào.
