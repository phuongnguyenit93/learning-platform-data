# Ví dụ dữ liệu cá nhân trong ứng dụng Java

> **Chương:** Dữ liệu cá nhân  
> **Phạm vi:** Nhận diện và bảo vệ dữ liệu cá nhân trong mã Java, API, cơ sở dữ liệu, log, hệ thống phân tích và các tích hợp; áp dụng giới hạn mục đích, tối thiểu hóa, thông báo minh bạch, quyền của chủ thể, Privacy by Design, quản lý chia sẻ, lưu giữ, xóa và đánh giá tác động quyền riêng tư.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Nhận diện **dữ liệu cá nhân trực tiếp, gián tiếp, dữ liệu suy luận và dữ liệu được gắn định danh giả** trong một ứng dụng Java.
2. Tìm được những nơi dữ liệu xuất hiện ngoài entity database: HTTP request, JSON response, log, exception, cache, queue, bản sao lưu và SDK bên thứ ba.
3. Thiết kế một luồng xử lý dữ liệu cá nhân theo mục đích đã xác định với DTO, giới hạn trường và kiểm soát truy cập.
4. Hiểu các biện pháp thực hành để hạn chế vô tình tiết lộ dữ liệu qua log, serialization, phân tích hành vi và chia sẻ đối tác.
5. Mô tả cách thực thi thời hạn lưu giữ, yêu cầu truy cập/sửa/xóa, cũng như đánh giá tác động quyền riêng tư cho tính năng Java.

## 1. Dữ liệu cá nhân trong Java không chỉ là trường `name` hay `email`

Trong một hệ thống phần mềm, **dữ liệu cá nhân** là thông tin liên quan đến một cá nhân đã được nhận diện hoặc có thể được nhận diện, kể cả khi việc nhận diện cần kết hợp nhiều dữ liệu hoặc nguồn thông tin. Phạm vi chính xác phụ thuộc quy định và ngữ cảnh áp dụng; đội phát triển không nên chỉ tìm những trường tên `firstName`, `phone`, `citizenId` rồi coi mọi trường còn lại là vô hại.

Một mã định danh nội bộ có thể trở thành dữ liệu cá nhân vì hệ thống có bảng ánh xạ mã đó đến tài khoản. Địa chỉ IP, mã thiết bị, định danh cookie và vị trí có thể liên kết với một người trong ngữ cảnh nhất định. Dữ liệu tổng hợp cũng cần xem xét khả năng suy ra một cá nhân khi nhóm thống kê quá nhỏ.

### 1.1. Các ví dụ thực tế

| Giá trị xuất hiện trong ứng dụng | Ví dụ trong Java hoặc JSON | Vì sao cần xem xét quyền riêng tư? |
| --- | --- | --- |
| Họ tên | `fullName = "Nguyễn Văn A"` | Nhận diện trực tiếp hoặc kết hợp với bối cảnh |
| Email | `email = "a@example.test"` | Liên hệ cá nhân, có thể đăng nhập và ghép với các nguồn khác |
| Điện thoại | `phoneNumber = "+84..."` | Liên hệ trực tiếp, dễ bị dùng sai mục đích hoặc lừa đảo |
| Ngày sinh | `dateOfBirth = LocalDate.of(...)` | Có thể dùng nhận diện, suy ra tuổi, thuộc tính cá nhân |
| Địa chỉ giao hàng | `shippingAddress` | Cho biết nơi sống hoặc nơi thường xuyên có mặt |
| Tọa độ vị trí | `latitude`, `longitude` | Có thể tiết lộ sinh hoạt, địa điểm nhạy cảm, lịch di chuyển |
| ID tài khoản | `customerId = UUID` | Vẫn liên kết được tới người thông qua hệ thống ánh xạ |
| Mã đơn hàng | `orderId` | Dữ liệu liên quan một người nếu tra được chủ đơn hàng |
| IP và user agent | `request.getRemoteAddr()`, header `User-Agent` | Có thể liên kết thiết bị, phiên sử dụng, vị trí tương đối |
| ID thiết bị hoặc cookie | `deviceId`, `sessionId` | Nhận dạng hoặc theo dõi hành vi theo thời gian |
| Lịch sử giao dịch | `List<Order>` | Tiết lộ sở thích, thói quen, tình trạng hoặc mối quan hệ |
| Thông tin sức khỏe | `medicalCondition`, `prescription` | Có thể có mức độ nhạy cảm và yêu cầu bảo vệ cao hơn |
| Số giấy tờ định danh | `identityDocumentNumber` | Có nguy cơ giả mạo, lạm dụng danh tính |
| Điểm đánh giá/suy luận | `riskScore`, `predictedIncome` | Là thông tin suy ra về người, có thể ảnh hưởng quyết định |
| Email đã băm | `sha256(normalizedEmail)` | Thường vẫn có thể dò, đối chiếu hoặc liên kết; không mặc định là ẩn danh |

**Phân biệt quan trọng:**

- **Định danh trực tiếp:** email, số điện thoại, số giấy tờ khi gắn với người cụ thể.
- **Định danh gián tiếp:** UUID tài khoản, cookie ID, IP, mã đơn hàng, tổ hợp vị trí và thời gian.
- **Dữ liệu suy luận:** điểm tín dụng nội bộ, khu vực làm việc suy từ GPS, phân khúc hành vi; không phải dữ liệu người dùng trực tiếp khai báo nhưng vẫn liên quan đến họ.
- **Dữ liệu được bí danh hóa (pseudonymized):** thông tin nhận diện được thay bằng mã, nhưng bên nắm khóa/bảng ánh xạ hoặc khả năng kết hợp vẫn có thể liên kết về chủ thể. Vì vậy thường tiếp tục cần biện pháp bảo vệ dữ liệu cá nhân.
- **Dữ liệu ẩn danh (anonymized):** được xử lý để không còn khả năng nhận diện bằng phương tiện có thể được sử dụng một cách hợp lý trong bối cảnh tương ứng. Xóa tên hoặc băm email **chưa đủ** để kết luận là ẩn danh.

Lưu ý rằng các giá trị ví dụ trong bài là minh họa và không đại diện cho người thật.

## 2. Dữ liệu cá nhân nằm ở đâu trong một ứng dụng Java?

Một ứng dụng **Spring Boot** điển hình có nhiều điểm thu, xử lý và phát tán dữ liệu:

```mermaid
flowchart LR
    U[Người dùng] -->|Form / JSON / cookie| HTTP[Spring MVC API]
    HTTP --> VALIDATE[Validation và Service]
    VALIDATE --> JPA[JPA Repository]
    JPA --> DB[(Database)]
    VALIDATE --> QUEUE[Queue / Event Bus]
    QUEUE --> EMAIL[Đối tác gửi email]
    VALIDATE -.-> LOG[Application Log / APM]
    HTTP -.-> LOG
    VALIDATE -.-> CACHE[(Cache)]
    DB --> BACKUP[(Backup)]
    VALIDATE -.-> ANALYTICS[Analytics / SDK]
    USER_RIGHTS[Yêu cầu của chủ thể] --> VALIDATE
```

Mũi tên nét đứt minh họa những luồng có thể có tùy ứng dụng. Log, cache, thông tin lỗi và hệ thống giám sát thường bị bỏ sót khi kiểm kê dữ liệu.

| Vị trí kỹ thuật | Ví dụ dữ liệu thực tế | Sai sót thường gặp |
| --- | --- | --- |
| HTTP body | Email, tên, số điện thoại trong POST JSON | Log nguyên request body hoặc cho phép nhận quá nhiều trường |
| URL và query string | `?email=...`, `?phone=...` | URL lọt vào browser history, access log, hệ thống theo dõi |
| HTTP headers và cookie | Authorization token, session ID, IP, user agent | Ghi header nhạy cảm, truyền token sang dịch vụ khác |
| DTO và Java record | `UserRequest`, `ProfileResponse` | Tái sử dụng entity làm response, xuất thừa trường |
| JPA entity | Email, địa chỉ, thông tin định danh | Lưu trường không cần thiết hoặc không có chính sách xóa |
| Cache | Hồ sơ/phiên người dùng, kết quả tìm kiếm | TTL quá dài, không xóa cache khi cập nhật/xóa dữ liệu |
| Queue và dead-letter queue | Payload gửi email, sự kiện tạo đơn | Sao chép nguyên hồ sơ, thông điệp lỗi tồn tại lâu |
| Application log / tracing | Exception, MDC, request ID, email | Ghi PII trong thông điệp hoặc span attributes |
| File và báo cáo | CSV, Excel xuất danh sách khách | Đặt tệp ở nơi công khai hoặc chia sẻ không giới hạn |
| Backup | Bản sao database và object storage | Chỉ xóa bản ghi chính, không quản lý vòng đời bản sao |
| Nhà cung cấp | Email delivery, thanh toán, analytics | Không xác định dữ liệu chia sẻ và mục đích của bên nhận |

**Đường đi của dữ liệu** là yếu tố quan trọng: một trường `email` có thể tồn tại trong entity, mail queue, job retry, log lỗi và hệ thống email của đối tác dù ứng dụng chỉ có một màn hình nhập email.

## 3. Ví dụ xuyên suốt: ứng dụng Java đăng ký hội thảo

Giả sử nhóm xây hệ thống cho phép người dùng đăng ký một hội thảo và nhận vé điện tử qua email. Có thêm chức năng đăng ký bản tin **tùy chọn**.

Yêu cầu nghiệp vụ:

- Để gửi vé, hệ thống cần **mã sự kiện** và **email nhận vé**.
- Người dùng không cần cung cấp số điện thoại, ngày sinh, địa chỉ nhà để hoàn thành bước đăng ký thông thường.
- Đăng ký bản tin là **mục đích xử lý riêng** với việc gửi vé. Không mặc định tham gia bản tin.
- Hệ thống có hạn lưu dữ liệu đăng ký, bảo vệ log và có thể đáp ứng yêu cầu của chủ thể dữ liệu theo phạm vi áp dụng.

### 3.1. Bước 1 — Đặt câu hỏi mục đích trước khi viết entity

| Trường đề xuất | Mục đích | Bắt buộc cho gửi vé? | Hướng xử lý |
| --- | --- | --- | --- |
| `eventId` | Xác định hội thảo | Có | Lưu cùng bản ghi đăng ký |
| `email` | Gửi mã vé và trao đổi liên quan đến đăng ký | Có | Chỉ dùng trong luồng sự kiện đã xác định |
| `phone` | Chưa có nhu cầu cụ thể | Không | Không đưa vào API/DB |
| `dateOfBirth` | Chưa có nhu cầu cụ thể | Không | Không thu thập |
| `newsletterOptIn` | Ghi nhận lựa chọn đăng ký bản tin | Không | Luồng lựa chọn riêng; mặc định `false` |
| `registrationId` | Tra cứu, đối chiếu vé | Hệ thống tự sinh | Mã khó đoán, kiểm soát truy cập theo đối tượng |
| `requestIp` | Có thể phục vụ bảo vệ hệ thống theo nhu cầu được đánh giá | Không cần cho gửi vé | Chỉ thu/lưu nếu có mục đích, thời hạn và biện pháp phù hợp |

Không nên thêm `String phone` vào entity chỉ vì “có thể sau này cần gửi SMS”. **Thiết kế bảng dữ liệu cũng là quyết định quyền riêng tư.**

### 3.2. Bước 2 — Sử dụng request DTO với các trường cho phép

Ví dụ Java 17 và Spring Boot (mã minh họa, giả định đã có các dependency Web và Bean Validation):

```java
import jakarta.validation.constraints.Email;
import jakarta.validation.constraints.NotBlank;

public record RegistrationRequest(
    @NotBlank String eventId,
    @NotBlank @Email String email,
    boolean newsletterOptIn
) {}
```

DTO chỉ có ba thuộc tính nghiệp vụ. Việc không có trường `birthDate`, `homeAddress` giúp hạn chế khả năng nhận và sử dụng dữ liệu ngoài mục đích. **Tuy nhiên, DTO chưa tự bảo đảm request từ chối các trường JSON không khai báo**: hành vi với trường lạ tùy cấu hình Jackson. Nếu yêu cầu đầu vào phải thật chặt, cấu hình `FAIL_ON_UNKNOWN_PROPERTIES` cho luồng liên quan, kiểm tra validation và viết kiểm thử theo hợp đồng API.

Các điểm cần nhớ:

- `@Email` và `@NotBlank` giúp kiểm tra dữ liệu nhập, **không phải** một biện pháp bảo mật hoặc cơ sở pháp lý để xử lý email.
- `boolean newsletterOptIn` mặc định là `false` khi không truyền trong ví dụ này; giao diện cũng phải biểu đạt lựa chọn rõ ràng, tránh ô chọn bật sẵn.
- Tránh tiếp nhận toàn bộ payload vào `Map<String, Object>` rồi lưu nguyên `Map` cho mục đích “debug”.

### 3.3. Bước 3 — Chỉ trả response cần thiết

```java
import java.util.UUID;

public record RegistrationResponse(UUID registrationId) {}
```

Một controller có thể trông như sau:

```java
import jakarta.validation.Valid;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/api/registrations")
public class RegistrationController {

    private final RegistrationService registrationService;

    public RegistrationController(RegistrationService registrationService) {
        this.registrationService = registrationService;
    }

    @PostMapping
    public ResponseEntity<RegistrationResponse> register(
            @Valid @RequestBody RegistrationRequest request) {

        var id = registrationService.register(request);
        return ResponseEntity.status(HttpStatus.CREATED)
                .body(new RegistrationResponse(id));
    }
}
```

Trong ví dụ, `RegistrationService` là thành phần nghiệp vụ giả định, thực hiện lưu đăng ký và gửi vé theo mục đích. Kết quả chỉ trả `registrationId`; không vô tình phản hồi lại email hoặc thông tin nội bộ.

**Không dùng trực tiếp JPA entity làm API response.** Thao tác như `return ResponseEntity.ok(repository.findById(id))` có thể khiến Jackson tuần tự hóa nhiều trường hơn dự định, bao gồm quan hệ entity hoặc cột bổ sung trong tương lai. DTO phản hồi là một allowlist cho giao diện công khai, nhưng vẫn phải có **kiểm tra quyền** trước khi đọc bản ghi thuộc người khác.

### 3.4. Bước 4 — Lưu dữ liệu trong entity có chủ đích

Một ví dụ đơn giản về entity JPA:

```java
import jakarta.persistence.*;
import java.time.Instant;
import java.util.UUID;

@Entity
@Table(name = "event_registration")
public class EventRegistration {

    @Id
    @GeneratedValue(strategy = GenerationType.UUID)
    private UUID id;

    @Column(nullable = false)
    private String eventId;

    @Column(nullable = false)
    private String email;

    @Column(nullable = false)
    private Instant createdAt;

    @Column(nullable = false)
    private Instant deleteAfter;

    @Column(nullable = false)
    private boolean legalHold = false;

    protected EventRegistration() {}

    // Constructor/getters được lược bớt trong ví dụ.
    // Không tự sinh toString() chứa toàn bộ trường cá nhân.
}
```

`deleteAfter` là thời điểm dự kiến hết thời hạn lưu giữ theo chính sách đã xác định. `legalHold` chỉ minh họa ngoại lệ tạm giữ theo nghĩa vụ hợp lệ; không nên để nhãn này thành cách trì hoãn xóa vô hạn và phải quản lý nguyên nhân, thời hạn, người phê duyệt.

Một số lựa chọn thiết kế:

- Tránh `@Data` hoặc `toString()` tự động đưa tất cả trường nhạy cảm vào log; khi cần `toString()`, chỉ đưa trường được đánh giá an toàn.
- Không xem UUID là dữ liệu ẩn danh. Khi có bảng ánh xạ từ ID sang email, UUID vẫn có thể là dữ liệu cá nhân.
- Không đặt mật khẩu, token phiên hoặc khóa API vào entity dành cho mục đích khác chỉ vì tiện.
- Với dữ liệu cần bảo vệ cao, cân nhắc mã hóa trường phù hợp, bảo vệ khóa, kiểm soát truy vấn và quyền truy cập. Mã hóa không thay thế giới hạn mục đích.

### 3.5. Bước 5 — Tách luồng gửi vé và bản tin

Giả sử service thực hiện:

```java
import java.util.Locale;
import java.util.UUID;

public class RegistrationService {

    private final RegistrationWriter registrationWriter;
    private final TicketDelivery ticketDelivery;
    private final NewsletterPreference newsletterPreference;

    // Constructor được lược bớt.
    public UUID register(RegistrationRequest request) {
        String email = request.email().strip()
                .toLowerCase(Locale.ROOT);

        UUID id = registrationWriter.create(
                request.eventId(), email);

        ticketDelivery.scheduleTicket(id, email);

        if (request.newsletterOptIn()) {
            newsletterPreference.recordOptIn(
                    email, "event_registration");
        }

        return id;
    }
}
```

`RegistrationWriter`, `TicketDelivery`, `NewsletterPreference` là các giao diện minh họa, không phải API sẵn có của Spring. Thành phần ghi đăng ký phải xác định `createdAt` và `deleteAfter` theo thời điểm và chính sách đã phê duyệt. Đoạn mã thể hiện nguyên tắc nghiệp vụ, **chưa hoàn chỉnh để chạy sản xuất**: cần kiểm tra địa chỉ email và quyền đăng ký theo bối cảnh, giới hạn tần suất, xử lý lỗi, nhất quán giao dịch, gửi job bằng outbox hoặc cơ chế tin cậy phù hợp.

Dòng `recordOptIn` mới chỉ minh họa rẽ nhánh. Nếu cơ sở xử lý bản tin dựa vào đồng ý, hệ thống phải ghi nhận thông tin cần thiết về **phạm vi, nội dung thông báo/phiên bản, thời điểm, bằng chứng và việc rút lại**; không thể coi một giá trị boolean duy nhất là toàn bộ hệ thống quản lý đồng ý.

Điểm đáng chú ý về quyền riêng tư: email ở `ticketDelivery.scheduleTicket` có thể trở thành **bản sao trong queue, retry và dead-letter queue**. Cần quy định chỉ truyền trường cần thiết, quyền đọc queue, TTL/hạn lưu, xử lý lỗi và điều kiện chuyển cho nhà cung cấp gửi thư.

## 4. Những ví dụ dễ bỏ sót trong Spring Boot

### 4.1. Ghi toàn bộ request vào log

Mã dễ gây lộ thông tin:

```java
// Không nên:
log.info("Register request: {}", request);
log.error("Cannot register user with email " + request.email(), ex);
```

Với Java `record`, `toString()` mặc định có thể bao gồm toàn bộ các thành phần của record, ví dụ `email`. Log thường được đẩy đến hệ thống quan sát, nhân bản, lưu theo chính sách riêng và mở cho nhóm người rộng hơn dữ liệu nghiệp vụ.

Thay bằng sự kiện đã giới hạn thông tin:

```java
// Tốt hơn: ghi loại sự kiện và mã tương quan đã đánh giá.
log.info("registration_received eventId={} requestId={}",
        safeEventId, requestId);
```

`requestId` hay `eventId` **không tự động là dữ liệu vô danh**. Nếu có thể truy ngược đến chủ thể, chúng vẫn cần phân quyền, hạn lưu và kiểm soát sử dụng. Đừng ghi `Authorization`, cookie, token reset mật khẩu, nội dung biểu mẫu hoặc đối tượng ngoại lệ có trường nhạy cảm vào log. Cần cấu hình lọc dữ liệu ở request logging, tracing, APM và hệ thống thu thập exception chứ không chỉ sửa một câu lệnh `log.info`.

### 4.2. Địa chỉ IP và dữ liệu HTTP

Ví dụ trong servlet:

```java
import jakarta.servlet.http.HttpServletRequest;

public String clientAddress(HttpServletRequest request) {
    return request.getRemoteAddr();
}
```

Giá trị trả về có thể là IP của proxy; không phải lúc nào cũng là IP của thiết bị người dùng. Header như `X-Forwarded-For` có thể bị giả mạo nếu không được xử lý qua hạ tầng proxy tin cậy.

IP, `User-Agent`, cookie ID, session ID, URL và thời điểm truy cập có thể liên hệ tới người hoặc tạo dấu vết hành vi. Nếu dùng để chống lạm dụng hoặc hỗ trợ vận hành, cần ghi rõ mục đích, hạn lưu và quyền truy cập; khi không cần thiết, tránh lưu vĩnh viễn hoặc gửi sang hệ thống phân tích thứ ba.

### 4.3. Token, xác thực và thông tin trong JWT

JWT thường có `sub`, `email`, `roles`, `iat`, `exp`; dù chỉ chứa mã tài khoản, `sub` có thể liên kết đến người. Chữ ký JWT đảm bảo tính toàn vẹn/xác thực theo cách dùng đúng, **không mặc định mã hóa nội dung**. Vì thế:

- Không đặt thông tin cá nhân nhạy cảm không cần thiết trong token.
- Tránh đưa token vào URL, log hoặc nội dung lỗi.
- Giới hạn các claim theo mục đích và đối tượng nhận.
- Kiểm tra thời gian sống và quyền của token; tránh suy ra rằng một ID hợp lệ cho phép đọc dữ liệu của mọi người.

### 4.4. `@JsonIgnore`, serialization và DTO

```java
import com.fasterxml.jackson.annotation.JsonIgnore;

public class UserEntity {
    private String email;

    @JsonIgnore
    private String internalNotes;
}
```

`@JsonIgnore` giúp Jackson bỏ một trường trong một số luồng serialization/deserialization; **không** ngăn câu lệnh log, SQL, xuất CSV, mapping thủ công hoặc thư viện khác đọc trường đó. Việc thêm `@JsonIgnore` cũng không chứng minh đã kiểm soát quyền đọc các thuộc tính còn lại.

Cách ưu tiên là **dùng DTO phản hồi được thiết kế theo từng mục đích**, với danh sách trường được phép công bố rõ ràng, kết hợp kiểm soát quyền, cấu hình serialization và kiểm thử hợp đồng API.

### 4.5. Dữ liệu nhạy cảm trong exception và đường dẫn lỗi

Ví dụ phản hồi nguy hiểm:

```java
// Không nên: tiết lộ lỗi thô và dữ liệu đầu vào cho client.
return ResponseEntity.badRequest()
        .body("Failed to save " + request.email() + ": " + ex);
```

Một API nên trả lỗi có mã ổn định và nội dung phù hợp cho người dùng, còn log nội bộ chỉ chứa chi tiết cần thiết sau khi lọc dữ liệu nhạy cảm. Không mở stack trace đầy đủ hoặc giá trị SQL parameter chứa dữ liệu cá nhân cho client. Cấu hình HTTP access log, framework exception handler và hệ thống giám sát phải nhất quán.

### 4.6. Cache, sự kiện và nền tảng phân tích

`Redis`, local cache, Kafka, RabbitMQ và các dịch vụ tương đương có thể lưu thông tin cá nhân lâu hơn vòng đời API:

- Cache hồ sơ có `TTL`, quyền truy cập và chính sách invalidation khi hồ sơ bị sửa hoặc xóa.
- Sự kiện Kafka không nên chứa toàn bộ entity khi consumer chỉ cần `registrationId` và `eventId`; nếu consumer thực sự cần email để gửi vé, chỉ cung cấp email trên luồng được kiểm soát.
- Dead-letter queue thường chứa nguyên payload lỗi; cần kiểm soát quyền, hạn lưu và xóa khi không còn mục đích.
- Tránh gửi email, tên đầy đủ, GPS chính xác hoặc ID có thể liên kết vào analytics nếu mục tiêu chỉ là đếm số lượng theo sự kiện.

Một mẫu sự kiện phân tích tối giản:

```java
import java.time.LocalDate;

public record EventRegistrationMetric(
    String eventId,
    LocalDate registrationDate
) {}
```

Mẫu này không chứa email hoặc mã cá nhân. Tuy vậy, khi chỉ có một lượt đăng ký trong một sự kiện rất nhỏ, thống kê vẫn có thể gián tiếp suy ra ai đã tham dự; cần đánh giá ngữ cảnh trước khi công bố hoặc chia sẻ.

## 5. Vấn đề “đã băm email nên không còn dữ liệu cá nhân”

Trong hệ thống Java, đội kỹ thuật có thể dùng `MessageDigest` với SHA-256 để băm email:

```java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.HexFormat;

public static String sha256(String value) throws Exception {
    byte[] digest = MessageDigest.getInstance("SHA-256")
            .digest(value.getBytes(StandardCharsets.UTF_8));
    return HexFormat.of().formatHex(digest);
}
```

Mã chỉ minh họa cách băm; **không phải công thức ẩn danh hóa email**. Địa chỉ email có thể được đoán từ danh sách phổ biến và băm để so khớp; việc dùng cùng thuật toán, cùng chuẩn hóa đầu vào có thể khiến cùng email có cùng giá trị băm trên nhiều hệ thống. Vì vậy:

1. Không mặc định email đã SHA-256 là dữ liệu ẩn danh.
2. Nếu cần so khớp định danh mà giảm khả năng dò trực tiếp, cân nhắc kỹ thuật có khóa như HMAC, quản lý khóa và quyền sử dụng phù hợp. Kết quả HMAC vẫn có thể là dữ liệu cá nhân nếu tổ chức còn khả năng liên kết.
3. Nếu mục tiêu chỉ là báo cáo số lượng, ưu tiên **tổng hợp đếm** thay vì giữ từng mã định danh đã băm.
4. Đánh giá rủi ro tái nhận diện thông qua các trường khác, thời gian, tập dữ liệu nhỏ và khả năng ghép với nguồn ngoài.

Tương tự, việc mã hóa email trong database chỉ giúp bảo vệ một số kịch bản tiết lộ. Ứng dụng còn khóa giải mã và dùng email để gửi vé thì vẫn đang xử lý dữ liệu cá nhân.

## 6. Bảo vệ quyền riêng tư trong toàn bộ vòng đời dữ liệu

| Giai đoạn | Ví dụ Java | Câu hỏi phải trả lời |
| --- | --- | --- |
| **Thiết kế mục đích** | Chọn trường cho `RegistrationRequest` | Cần email để làm gì? Trường nào là tùy chọn? |
| **Thu thập** | `@RequestBody`, validation, cookie | Thông báo nào được cung cấp? Có nhận dữ liệu thừa? |
| **Lưu trữ** | JPA entity, database, object storage | Có giới hạn trường và quyền truy cập, mã hóa phù hợp? |
| **Sử dụng** | Service, batch, tìm kiếm, phân tích | Có dùng sai mục đích ban đầu hoặc ghép dữ liệu không? |
| **Chia sẻ** | REST client, queue, email provider, SDK | Đối tác nhận trường nào và có quyền dùng vào mục đích gì? |
| **Lưu giữ** | `deleteAfter`, TTL, lịch xử lý batch | Thời hạn được thiết kế theo mục đích và nghĩa vụ nào? |
| **Xóa / quyền chủ thể** | API yêu cầu quyền, job xóa, event thu hồi | Đã xử lý DB, cache, log, queue, sao lưu và đối tác? |
| **Rà soát** | Code review, test, PIA/DPIA | Cấu hình thực tế có đúng với thiết kế và thông báo? |

### 6.1. Ví dụ Java về hạn lưu và xóa

Giả sử chính sách của hệ thống hội thảo quy định xóa thông tin đăng ký **30 ngày sau khi kết thúc sự kiện**, trừ trường hợp có nghĩa vụ lưu giữ hợp lệ. Đây là **giả định để học thiết kế**, không phải một thời hạn pháp luật áp dụng chung.

Có thể thiết kế repository:

```java
import java.time.Instant;
import org.springframework.data.jpa.repository.*;
import org.springframework.data.repository.query.Param;

public interface RegistrationRepository
        extends JpaRepository<EventRegistration, java.util.UUID> {

    @Modifying
    @Query("""
        delete from EventRegistration r
        where r.deleteAfter <= :now
          and r.legalHold = false
        """)
    int deleteExpired(@Param("now") Instant now);
}
```

Và một tác vụ có lịch:

```java
import java.time.Clock;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class RegistrationRetentionJob {
    private final RegistrationRepository repository;
    private final Clock clock;

    public RegistrationRetentionJob(
            RegistrationRepository repository, Clock clock) {
        this.repository = repository;
        this.clock = clock;
    }

    @Scheduled(cron = "0 0 3 * * *")
    @Transactional
    public void deleteExpired() {
        int count = repository.deleteExpired(clock.instant());
        // Chỉ ghi số lượng đã xử lý; tránh log danh sách email.
        retentionMetrics(count);
    }

    private void retentionMetrics(int count) {
        // Minh họa; triển khai bằng metrics không chứa PII.
    }
}
```

Muốn chạy, ứng dụng phải cung cấp bean `Clock`, bật scheduling khi phù hợp, và định nghĩa đúng entity/repository. Ví dụ trên trình bày ý tưởng về điểm hết hạn; việc triển khai thực tế cần thêm:

- Xác định nguồn thời gian đáng tin cậy, thời điểm sự kiện kết thúc và chính sách tính `deleteAfter`.
- Đánh giá tương tác với ràng buộc khóa ngoại, dữ liệu phụ thuộc, tải hệ thống và cơ chế thử lại.
- Chú ý bulk JPQL delete có thể **bỏ qua entity callbacks và cơ chế cascade thông thường**; phải xử lý quan hệ và hệ thống phụ trợ có chủ đích.
- Không xem việc xóa một hàng DB là đã hoàn tất: cần xóa/giới hạn dữ liệu tương ứng trong cache, tìm kiếm, queue, analytics và hệ thống bên ngoài.
- Với sao lưu không thể sửa từng bản ghi, cần thiết kế thời hạn vòng đời sao lưu và quy trình không đưa dữ liệu đã bị xóa quay lại môi trường hoạt động khi khôi phục.
- Có bằng chứng chạy tác vụ, lỗi, ngoại lệ lưu giữ và người chịu trách nhiệm; chính bằng chứng đó cũng phải tối thiểu hóa dữ liệu cá nhân.

### 6.2. Xử lý yêu cầu của chủ thể dữ liệu

Tùy quy định áp dụng và bối cảnh, chủ thể có thể yêu cầu được thông tin, truy cập, sửa, xóa, hạn chế xử lý, phản đối hoặc rút lại sự đồng ý trong phạm vi tương ứng. Các quyền có thể có điều kiện hoặc ngoại lệ hợp lệ.

Giả sử API xử lý yêu cầu xóa:

```java
// Pseudocode kiểu Java: các service thể hiện trách nhiệm, không phải API framework sẵn có.
public ErasureReceipt requestErasure(
        UUID accountId, AuthenticatedUser actor) {

    authorizationService.requireAccountOwner(actor, accountId);

    UUID requestId = rightsWorkflow.openErasureRequest(accountId);

    // Workflow kiểm tra phạm vi và nghĩa vụ giữ lại,
    // sau đó xử lý các kho dữ liệu và bên nhận phù hợp.
    rightsWorkflow.enqueueReview(requestId);

    return new ErasureReceipt(requestId, "RECEIVED");
}
```

Điểm quan trọng là **không trả `DELETED` ngay khi mới tạo yêu cầu**. Quy trình đúng cần:

1. Tiếp nhận và xác minh danh tính phù hợp, tránh đòi thêm tài liệu nhạy cảm khi không cần.
2. Xác định dữ liệu và các hệ thống liên quan qua bản đồ dữ liệu.
3. Kiểm tra căn cứ xử lý, ngoại lệ hoặc nghĩa vụ lưu giữ hợp lệ.
4. Thực hiện xóa, chỉnh sửa hoặc ngừng xử lý theo quyết định tại DB và các hệ thống phụ thuộc.
5. Chuyển yêu cầu đến bên nhận/xử lý liên quan khi cần theo trách nhiệm áp dụng.
6. Phản hồi kết quả, phần chưa thể thực hiện và lý do tương ứng trong thời hạn áp dụng.
7. Giữ dấu vết tối thiểu để giải trình, không để workflow trở thành kho lưu dữ liệu cá nhân mới không kiểm soát.

**Đối với rút lựa chọn nhận bản tin:** có thể cần dừng gửi quảng cáo trong khi email dùng để xử lý giao dịch vẫn được giữ trong thời gian phù hợp. Không nên thiết kế “một checkbox cho phép xóa hoặc giữ toàn bộ dữ liệu” vì từng mục đích có căn cứ và vòng đời khác nhau.

### 6.3. Bản đồ dữ liệu cho ví dụ

| Dữ liệu | Nguồn | Nơi có thể tồn tại | Mục đích | Điểm cần kiểm soát |
| --- | --- | --- | --- | --- |
| Email | Form đăng ký | DB, queue, dịch vụ gửi thư | Gửi vé, hỗ trợ đăng ký | Chia sẻ tối thiểu, hạn lưu, yêu cầu quyền |
| Mã sự kiện | Form | DB, queue, báo cáo | Xác định sự kiện | Kết hợp mã đăng ký có thể liên hệ cá nhân |
| Mã đăng ký | Backend sinh | DB, QR vé, log nghiệp vụ | Đối chiếu vé | Chống đoán, hạn chế tra cứu chéo tài khoản |
| Lựa chọn bản tin | Form riêng | Preference service | Quản lý đăng ký bản tin | Trạng thái, phạm vi, bằng chứng, rút lại |
| IP (nếu cần) | Hạ tầng HTTP | Access log, bảo vệ chống lạm dụng | An ninh/điều tra theo mục đích đã xác định | Hạn lưu riêng, kiểm soát quyền tra cứu |
| Số liệu đăng ký | Tính từ DB | Báo cáo | Đo sức chứa sự kiện | Tổng hợp, tránh suy ra cá nhân từ nhóm quá nhỏ |

Bản đồ này phải được sửa theo luồng dữ liệu **thực tế** của sản phẩm, kể cả nhà cung cấp, vị trí lưu trữ và các hệ thống dự phòng. Không thể mặc định rằng mọi hệ thống Java đều chứa các trường trên.

## 7. Ví dụ sai và cách sửa trong code review

| Đoạn mã / quyết định | Rủi ro | Cách sửa |
| --- | --- | --- |
| `log.info("{}", user)` | Entity/record có thể in email, ngày sinh, token | Ghi sự kiện theo allowlist; dùng ID tương quan được kiểm soát |
| `return userEntity` từ controller | Jackson xuất thêm trường nội bộ hoặc quan hệ trong tương lai | DTO phản hồi cho từng mục đích, kiểm soát quyền và hợp đồng API |
| `save(requestBodyMap)` | Nhận và lưu trường không dự kiến | DTO input chặt, validation, mapping theo allowlist |
| `analytics.send(user)` | Đẩy toàn bộ hồ sơ sang bên thứ ba | Xác định chỉ số cần đo, gửi thuộc tính tối thiểu hoặc số liệu tổng hợp |
| `cache.put(userId, fullProfile)` không TTL | Bản sao sống lâu ngoài chính sách | Cache dữ liệu tối thiểu, TTL, invalidation và quyền truy cập |
| URL `/reset?token=...` rồi log URL | Token lọt vào log/history/referrer | Thiết kế token và luồng reset phù hợp, bảo vệ log/URL và thời hạn |
| `select * from users` để xuất báo cáo số đếm | Xuất thừa PII, tăng quyền truy cập | Query tổng hợp hoặc projection đúng trường |
| Xóa tài khoản chỉ bằng `repository.deleteById` | Cache, queue, analytics và đối tác còn dữ liệu | Workflow xử lý quyền xuyên hệ thống, kiểm chứng trạng thái |
| Băm email rồi gắn nhãn “anonymous” | Có thể dò/ghép nối | Đánh giá khả năng liên kết; tổng hợp hoặc kỹ thuật giảm rủi ro phù hợp |
| Dùng dữ liệu sản xuất thật trong test | Sao chép PII sang môi trường ít kiểm soát | Dữ liệu giả lập hoặc đã xử lý phù hợp, phân quyền và hạn lưu |

### 7.1. Kiểm thử hợp đồng JSON phản hồi

Một kiểm thử nhỏ có thể giúp ngăn thêm trường dữ liệu cá nhân vào response mà không chủ ý:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.util.Set;
import java.util.UUID;
import org.junit.jupiter.api.Test;

class RegistrationResponseTest {
    private final ObjectMapper mapper = new ObjectMapper();

    @Test
    void onlyRegistrationIdIsSerialized() throws Exception {
        var response = new RegistrationResponse(
                UUID.fromString("11111111-1111-4111-8111-111111111111"));

        var tree = mapper.readTree(mapper.writeValueAsString(response));
        Set<String> fields = new java.util.HashSet<>();
        tree.fieldNames().forEachRemaining(fields::add);

        assertEquals(Set.of("registrationId"), fields);
    }
}
```

Kiểm thử này chỉ đảm bảo **hình dạng JSON** của một DTO. Nó không kiểm tra xác thực, quyền truy cập, dữ liệu trong log hay việc chia sẻ sang dịch vụ khác. Cần có các kiểm thử tích hợp tương ứng với rủi ro thực tế.

### 7.2. Các kịch bản kiểm thử quyền riêng tư

- Gửi request với trường `homeAddress` không khai báo: API có từ chối hoặc bỏ qua theo chính sách đã quyết định và không lưu/ghi log giá trị này?
- Một tài khoản yêu cầu đọc `registrationId` của tài khoản khác: endpoint có kiểm tra quyền theo đối tượng?
- Người dùng không chọn bản tin: có bản ghi opt-in hoặc lệnh gửi quảng cáo nào được tạo không?
- Người dùng rút lựa chọn: queue, job đang chờ và bên gửi bản tin có phản ánh trạng thái mới?
- Người dùng yêu cầu xóa: DB, cache, search index, kho phân tích, queue và nhà cung cấp có được xử lý đúng phạm vi?
- Phát sinh lỗi validation hoặc exception: log/APM có chứa email, token, số điện thoại hoặc request body?
- Sau khi hết `deleteAfter`: tác vụ lưu giữ có chạy, xử lý được ngoại lệ, ghi nhận kết quả và không hồi sinh dữ liệu qua restore?

## 8. Khi nào cần đánh giá tác động quyền riêng tư?

Với chức năng gửi vé bằng email, nhóm vẫn cần kiểm kê dữ liệu, mục đích, hạn lưu và quyền truy cập. Nếu ứng dụng Java mở rộng sang **theo dõi GPS liên tục**, **phân tích dữ liệu nhạy cảm**, **liên kết hồ sơ nhiều nguồn**, **chấm điểm người dùng** hoặc **chia sẻ dữ liệu có rủi ro cao cho bên thứ ba**, phải đánh giá sâu hơn và xác định các nghĩa vụ đánh giá tác động theo pháp luật áp dụng.

**PIA/DPIA** nên ghi nhận:

1. Mục đích, luồng xử lý dữ liệu, nhóm người bị ảnh hưởng và đối tác.
2. Căn cứ xử lý và tính cần thiết, tương xứng; phương án ít xâm lấn hơn.
3. Rủi ro đối với người dùng: theo dõi ngoài kỳ vọng, mất quyền kiểm soát, lộ dữ liệu, sai lệch và phân biệt đối xử.
4. Khả năng xảy ra, mức ảnh hưởng, nhóm dễ bị tổn thương và bất định.
5. Biện pháp giảm thiểu: thay đổi thiết kế, giảm dữ liệu, phân quyền, mã hóa, thời hạn, thông báo và xử lý quyền.
6. Rủi ro còn lại, chủ sở hữu quyết định, kế hoạch kiểm chứng và thời điểm đánh giá lại.

Một hệ thống Spring Boot có HTTPS, Spring Security và database mã hóa vẫn có thể gây rủi ro quyền riêng tư nếu thu thập **nhiều dữ liệu hơn nhu cầu** hoặc dùng dữ liệu sang **mục đích khác**. Kiểm soát an toàn thông tin là cần thiết nhưng chưa giải quyết toàn bộ câu hỏi quyền riêng tư.

## 9. Bài tập thực hành

### Bài tập 1 — Phân loại dữ liệu trong model Java

Xem model:

```java
import java.time.LocalDate;
import java.util.UUID;

public record DeliveryCustomer(
    UUID customerId,
    String fullName,
    String email,
    String phone,
    String deliveryAddress,
    LocalDate birthDate,
    String preferredCuisine,
    String deviceId,
    double lastKnownLatitude,
    double lastKnownLongitude,
    int loyaltyPoints
) {}
```

**Yêu cầu:** Xác định trường nào có thể là dữ liệu cá nhân, trường nào có thể nhạy cảm theo ngữ cảnh, và những trường nào thực sự cần cho một chức năng chỉ gửi hóa đơn email.

**Gợi ý:** Hầu hết trường trên có thể liên hệ tới cá nhân khi gắn cùng `customerId`; vị trí và lịch sử sở thích có thể làm lộ hành vi riêng tư. Nếu chức năng chỉ gửi hóa đơn, `email` và thông tin hóa đơn phù hợp có thể cần; `birthDate`, `deviceId`, tọa độ GPS, `preferredCuisine` và số điểm tích lũy không nên tự động được đưa vào payload gửi hóa đơn.

### Bài tập 2 — Kiểm tra một sự cố log

Một lập trình viên nhận được lỗi tạo đơn hàng và thêm:

```java
logger.error("Order failed for customer={}", customer, exception);
```

**Hãy chỉ ra ít nhất bốn việc cần làm.**

*Đáp án tham khảo:* xem `toString()` của `customer` có chứa dữ liệu cá nhân không; kiểm tra exception và stack trace có request body/SQL parameter không; giới hạn trường được log; kiểm tra quyền đọc, hạn lưu và nơi xuất log; điều chỉnh monitoring để không chuyển PII ngoài dự kiến; kiểm tra dữ liệu đã lỡ phát tán và xử lý theo quy trình sự cố nếu cần.

### Bài tập 3 — Thiết kế hành trình xóa

Một người dùng đã đăng ký sự kiện, tham gia bản tin và yêu cầu xóa dữ liệu. Thông tin xuất hiện ở PostgreSQL, Redis, Kafka, hệ thống gửi email và backup.

**Yêu cầu:** Thiết kế bảng theo dõi gồm: hệ thống, loại dữ liệu, mục đích, thao tác tương ứng, ngoại lệ hợp lệ, trạng thái, người chịu trách nhiệm và bằng chứng. Giải thích vì sao không thể hứa “xóa hoàn toàn ngay lập tức” nếu chưa kiểm tra các kho lưu và nghĩa vụ liên quan.

*Gợi ý:* tách luồng đăng ký vé và bản tin, đối chiếu phạm vi quyền/yêu cầu lưu giữ, xử lý Redis và thông điệp queue, liên hệ nhà cung cấp trong phạm vi cần thiết, quản lý vòng đời backup và phản hồi kết quả trung thực.

## 10. Checklist dành cho người viết Java

- [ ] Mọi trường cá nhân trong request/entity/response đều có **mục đích cụ thể**.
- [ ] API request sử dụng DTO và validation; xử lý trường lạ phù hợp với hợp đồng.
- [ ] API response có allowlist trường và kiểm soát quyền theo chủ sở hữu/đối tượng.
- [ ] Không log nguyên request, entity, DTO, token, cookie hoặc dữ liệu nhạy cảm.
- [ ] Exception, tracing, APM, access log và audit log đã được kiểm tra dữ liệu phát sinh thực tế.
- [ ] Dữ liệu trong cache, hàng đợi, dead-letter queue, báo cáo và backup đã nằm trong bản đồ dữ liệu.
- [ ] SDK/đối tác chỉ nhận trường dữ liệu và sử dụng trong mục đích đã xác định; có giới hạn lưu và trách nhiệm tương ứng.
- [ ] Tùy chọn tiếp thị và các mục đích phụ được tách khỏi luồng giao dịch.
- [ ] `deleteAfter`, TTL và cơ chế xóa/ngoại lệ có chủ sở hữu và bằng chứng kiểm chứng.
- [ ] Người dùng có quy trình thực hiện các quyền tương ứng; không tuyên bố xóa xong khi mới nhận yêu cầu.
- [ ] Hash, token, UUID và mã giả danh không bị gắn nhãn “ẩn danh” khi vẫn có thể liên kết.
- [ ] Đã cân nhắc PIA/DPIA khi thay đổi mục đích, quy mô, độ nhạy cảm, cách suy luận hoặc bên chia sẻ.
- [ ] Có kiểm thử kỹ thuật về DTO, phân quyền, hạn lưu và luồng quyền riêng tư theo rủi ro thực tế.

## 11. Ghi nhớ

Một class Java chỉ chứa `UUID userId` cũng có thể xử lý dữ liệu cá nhân; một ứng dụng không có trường `fullName` vẫn có thể theo dõi hành vi bằng cookie, IP, ID thiết bị và dữ liệu suy luận. Vì vậy:

- **Nhận diện:** kiểm kê cả dữ liệu trực tiếp, gián tiếp, suy luận và bản sao ở các thành phần phụ.
- **Giảm thiểu:** chỉ thu, truyền, lưu và phản hồi thông tin cần cho mục đích rõ ràng.
- **Bảo vệ:** kết hợp phân quyền, bảo vệ đường truyền/lưu trữ và kiểm soát log với thông báo, lựa chọn và quyền của chủ thể.
- **Quản lý vòng đời:** có thời hạn lưu, cách xóa hoặc xử lý tiếp, cách kiểm chứng và trách nhiệm của các bên nhận dữ liệu.

> **Quy tắc thực hành:** Mỗi khi thêm một trường vào Java DTO, entity, event, log hoặc payload gửi đối tác, hãy hỏi: “Trường này nói gì về một người, ai sẽ nhận được, dùng cho mục đích gì, giữ đến khi nào và xóa được ở đâu?”
