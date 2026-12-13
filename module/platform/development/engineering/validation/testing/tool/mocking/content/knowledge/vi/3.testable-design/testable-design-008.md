# Thiết kế lại chuỗi truy cập dài và phụ thuộc khó thay thế

Một lớp Java có thể chạy đúng trong production nhưng rất khó viết unit test. Hai dấu hiệu thường gặp là:

- **Chuỗi truy cập dài**: service liên tục đi qua cấu trúc đối tượng của lớp khác, chẳng hạn `order.getCustomer().getProfile().getContacts().getPrimaryEmail()`.
- **Phụ thuộc khó thay thế**: service tự tạo HTTP client, SMTP client, repository hoặc lấy dependency từ static singleton, biến môi trường hay đồng hồ hệ thống.

Khi kiểm thử những lớp này bằng Mockito, ta có thể phải mock nhiều tầng đối tượng, dùng `RETURNS_DEEP_STUBS` hoặc mô phỏng những API hệ thống vốn không phải mục tiêu của bài test. Đó thường là tín hiệu cần xem lại **thiết kế ranh giới và trách nhiệm**, chứ không chỉ cần viết thêm `when(...)`.

Bài học này hướng dẫn cách nhận diện vấn đề, refactor thành thiết kế dễ kiểm thử và giữ unit test tập trung vào hành vi nghiệp vụ. Mục đích không phải tạo interface cho mọi class; mục đích là đặt sự phụ thuộc vào đúng chỗ để cả production lẫn test có thể lắp ghép và hiểu được.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích vì sao chuỗi truy cập nhiều tầng làm service phụ thuộc vào cấu trúc nội bộ của đối tượng cộng tác.
2. Nhận diện dependency bị che giấu bởi `new`, truy cập static, singleton, biến môi trường hoặc thời gian hệ thống.
3. Thiết kế lại chuỗi truy cập bằng thao tác có ý nghĩa nghiệp vụ hoặc một cổng truy vấn trả về dữ liệu vừa đủ.
4. Áp dụng **constructor injection** và interface ở ranh giới với I/O để thay dependency trong unit test Java.
5. Viết test với Mockito mà không phải dựng một đồ thị mock nhiều tầng; biết lúc nào cần verify tương tác.
6. Phân biệt refactor có giá trị với việc tạo abstraction hoặc mock quá mức.

## 2. Vì sao chuỗi truy cập dài gây vấn đề?

Xét mã minh họa sau. Các getter và `SmtpClient` là API giả định của một ứng dụng quản lý đơn hàng:

```java
final class LegacyOrderReminderService {
    void remind(Order order) {
        String email = order.getCustomer()
                .getProfile()
                .getContacts()
                .getPrimaryEmail();

        boolean enabled = order.getCustomer()
                .getProfile()
                .getPreferences()
                .isReminderEnabled();

        if (enabled) {
            SmtpClient client = new SmtpClient(System.getenv("SMTP_HOST"));
            client.send(email, "Nhắc đơn hàng", order.getId());
        }
    }
}
```

Để kiểm thử hành vi “gửi email khi khách hàng bật nhắc đơn”, bài test sẽ gặp nhiều tầng cấu trúc cần sắp đặt. Ví dụ, `getCustomer()` phải trả về customer, `getProfile()` phải trả về profile, rồi mới đến contacts và preferences. Đồng thời, `SmtpClient` được khởi tạo bên trong hàm khiến test không có nơi thuận tiện để thay bằng mock.

Hãy nhìn vào hai loại coupling:

| Dấu hiệu | Service biết quá nhiều điều gì? | Khi nào dễ phát sinh lỗi? |
| --- | --- | --- |
| `a.getB().getC().getD()` | Cấu trúc và thứ tự lồng nhau của các object | Thay cấu trúc profile/contacts thì service và test cùng phải sửa |
| Nhiều `when(...)` cho các getter trung gian | Cách lấy dữ liệu, dù test chỉ quan tâm kết quả cuối | Test dài, thiếu ổn định khi refactor |
| `new SmtpClient(...)` trong service | Cách cấu hình và khởi tạo hạ tầng | Khó cô lập I/O, nguy cơ gọi thật trong unit test |
| `System.getenv(...)` hoặc `Singleton.getInstance()` | Trạng thái cấu hình toàn cục | Khó dựng kịch bản độc lập giữa các test |
| `Instant.now()` hoặc tạo thời gian trực tiếp | Thời gian hiện tại | Test phụ thuộc thời điểm chạy, khó kiểm thử hạn chót |

Chuỗi gọi dài tự nó không luôn là lỗi. Một chuỗi trên **dữ liệu bất biến** nhỏ, hoặc API fluent/builder được thiết kế để nối phương thức, có thể hoàn toàn hợp lý. Vấn đề xuất hiện khi một lớp phải hiểu nhiều tầng cấu trúc **không thuộc trách nhiệm của nó** và khi thay đổi các tầng đó buộc lớp phải sửa.

## 3. “Nói với cộng tác viên việc cần làm” thay vì đi sâu vào cấu trúc

Nguyên tắc *Law of Demeter* (nguyên tắc hạn chế hiểu biết về cấu trúc nội bộ của object khác) gợi ý rằng đối tượng nên trao đổi qua những collaborator trực tiếp, thay vì lần lượt kéo nhiều object trung gian rồi gọi phương thức của chúng.

Trong tình huống nhắc đơn, `OrderReminderService` cần biết **khách hàng nhận nhắc đơn ở địa chỉ nào và có đồng ý nhận không**. Nó không nhất thiết cần biết profile đang chứa contacts ở nhánh nào.

Có ít nhất hai cách xử lý hợp lý:

**Cách A — Đưa hành vi về đúng đối tượng sở hữu dữ liệu.** Nếu domain model sở hữu toàn bộ quy tắc và thông tin liên hệ, có thể cung cấp phương thức có ý nghĩa:

```java
// Minh họa API nghiệp vụ, không phải toàn bộ implementation.
ReminderRecipient recipient = customer.reminderRecipient();
```

Object `Customer` tự quyết định cách tìm email và cờ cho phép nhận nhắc, thay vì để mọi service duyệt cấu trúc bên trong. Phù hợp khi dữ liệu đã ở trong bộ nhớ, nằm trong cùng một ranh giới domain và hành vi thuộc trách nhiệm của `Customer`.

**Cách B — Đưa truy vấn ra một dependency có mục đích rõ ràng.** Nếu dữ liệu khách hàng đến từ database, API hoặc hệ thống khác, tạo cổng truy vấn trực tiếp:

```java
ReminderRecipient recipient = recipientDirectory.findByCustomerId(customerId);
```

Giá trị trả về chỉ chứa thông tin cần thiết cho tác vụ. Phần truy vấn dữ liệu phức tạp nằm trong adapter thực thi interface. Đây là lựa chọn sẽ dùng trong ví dụ bên dưới.

Không nên áp dụng máy móc bằng cách gom mọi chuỗi gọi vào một class `Util` khổng lồ. Một API tốt cần thể hiện trách nhiệm thật, trả về dữ liệu vừa đủ và có chủ sở hữu rõ ràng.

## 4. Refactor phụ thuộc khó thay thế bằng constructor injection

`LegacyOrderReminderService` tự khởi tạo `SmtpClient` và tự đọc cấu hình SMTP. Vì vậy, để kiểm thử, ta phải né hoặc can thiệp vào quá trình khởi tạo thật. Cách thiết kế thuận tiện hơn là:

1. Xác định **đầu vào và quy tắc nghiệp vụ** thuộc về service.
2. Xác định **tác động bên ngoài** như tìm dữ liệu khách hàng hoặc gửi email.
3. Định nghĩa interface nhỏ theo nhu cầu của service (port).
4. Truyền các dependency qua constructor; để điểm khởi tạo ứng dụng chọn implementation thật.
5. Trong unit test, truyền mock hoặc fake cho các port; để service thực thi logic thật.

```mermaid
flowchart LR
    T["JUnit + Mockito"] --> S["OrderReminderService thật"]
    S --> D["RecipientDirectory (port)"]
    S --> M["ReminderSender (port)"]
    D -. "Test: mock" .-> DM["RecipientDirectory mock"]
    M -. "Test: mock" .-> MM["ReminderSender mock"]
    D -. "Production: adapter" .-> DB["Database/API"]
    M -. "Production: adapter" .-> SMTP["SMTP provider"]
```

Đây là ứng dụng thực tế của *Dependency Inversion*: logic nghiệp vụ phụ thuộc vào những hợp đồng phù hợp với nó, còn chi tiết kỹ thuật được lắp vào từ bên ngoài. Constructor injection làm rõ những thứ service cần để hoạt động và dễ phát hiện cấu hình thiếu.

## 5. Mẫu thiết kế sau refactor: Java 17+

Ví dụ sau là phần logic nghiệp vụ tự chứa. Các implementation kết nối database và SMTP không nằm trong unit test; chúng có thể được kiểm tra riêng bằng integration test.

```java
import java.util.Objects;

record Order(String id, String customerId, long totalVnd) {}

record ReminderRecipient(String email, boolean reminderEnabled) {}

record ReminderEmail(String to, String orderId, long totalVnd) {}

interface RecipientDirectory {
    ReminderRecipient findByCustomerId(String customerId);
}

interface ReminderSender {
    void send(ReminderEmail email);
}

final class OrderReminderService {
    private final RecipientDirectory directory;
    private final ReminderSender sender;

    OrderReminderService(RecipientDirectory directory, ReminderSender sender) {
        this.directory = Objects.requireNonNull(directory, "directory");
        this.sender = Objects.requireNonNull(sender, "sender");
    }

    void remind(Order order) {
        Objects.requireNonNull(order, "order");

        ReminderRecipient recipient =
                directory.findByCustomerId(order.customerId());

        if (recipient == null) {
            throw new IllegalStateException("Không tìm thấy người nhận");
        }
        if (!recipient.reminderEnabled()) {
            return;
        }

        ReminderEmail email =
                new ReminderEmail(recipient.email(), order.id(), order.totalVnd());
        sender.send(email);
    }
}
```

Nhìn vào `remind(...)`, người đọc thấy ngay quy tắc: tìm người nhận, báo lỗi nếu không tìm thấy, bỏ qua nếu người nhận từ chối, còn lại gửi nhắc đơn. Service không phụ thuộc cấu trúc `Customer → Profile → Contacts` và không cần biết SMTP client được khởi tạo thế nào.

**Lựa chọn cần giải thích:** ví dụ quy định “không tìm thấy người nhận” là lỗi; hệ thống khác có thể chọn bỏ qua hoặc ghi log. Unit test phải bám theo hợp đồng nghiệp vụ của hệ thống, không coi hành vi xử lý `null` này là quy tắc chung.

Một cấu hình chạy thật sẽ xây các adapter bên ngoài rồi truyền chúng vào service, chẳng hạn:

```java
// Ví dụ minh họa tại composition root; các adapter là lớp của ứng dụng.
RecipientDirectory directory = new DatabaseRecipientDirectory(dataSource);
ReminderSender sender = new SmtpReminderSender(smtpClient);
OrderReminderService service = new OrderReminderService(directory, sender);
```

Các tên `DatabaseRecipientDirectory`, `SmtpReminderSender`, `dataSource` và `smtpClient` là thành phần giả định tại điểm lắp ghép, không phải phần của đoạn mã nghiệp vụ tự chứa phía trên. Việc đưa `new` ra composition root không cấm tạo đối tượng; nó đặt việc **chọn dependency** ở nơi chịu trách nhiệm cấu hình ứng dụng.

## 6. Kiểm thử hành vi sau refactor với Mockito và JUnit 5

Giả sử dự án dùng JUnit Jupiter, `mockito-core` và `mockito-junit-jupiter` trong test dependencies. Ví dụ kiểm thử bên dưới chạy đối tượng `OrderReminderService` thật, chỉ thay hai port bằng mock.

```java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class OrderReminderServiceTest {
    @Mock
    RecipientDirectory directory;

    @Mock
    ReminderSender sender;

    OrderReminderService service;

    @BeforeEach
    void setUp() {
        service = new OrderReminderService(directory, sender);
    }

    @Test
    void guiNhacDonKhiKhachHangDongY() {
        Order order = new Order("O-101", "C-10", 250_000L);
        when(directory.findByCustomerId("C-10"))
                .thenReturn(new ReminderRecipient("buyer@example.test", true));

        service.remind(order);

        verify(sender).send(
                new ReminderEmail("buyer@example.test", "O-101", 250_000L));
    }

    @Test
    void khongGuiKhiKhachHangTatThongBao() {
        Order order = new Order("O-102", "C-11", 90_000L);
        when(directory.findByCustomerId("C-11"))
                .thenReturn(new ReminderRecipient("buyer@example.test", false));

        service.remind(order);

        verifyNoInteractions(sender);
    }

    @Test
    void khongGuiKhiKhongTimThayNguoiNhan() {
        Order order = new Order("O-103", "C-404", 90_000L);
        when(directory.findByCustomerId("C-404")).thenReturn(null);

        assertThrows(IllegalStateException.class, () -> service.remind(order));

        verifyNoInteractions(sender);
    }
}
```

Với `ReminderEmail` là `record`, Mockito so sánh nội dung đối số theo `equals`. Bài test đầu xác minh **đúng dữ liệu gửi đi**, không cần capture rồi đọc lại mọi trường nếu đã có đối tượng kỳ vọng. `verify(sender).send(...)` mặc định kiểm tra lời gọi với đối số khớp xảy ra đúng một lần; đây là tương tác quan trọng vì gửi nhắc đơn trùng lặp có thể gây phiền cho khách hàng.

Hai bài test còn lại xác minh không xảy ra tác dụng phụ gửi email ở những nhánh không được phép. Không test nào phải stub `getCustomer()`, `getProfile()`, `getContacts()` hoặc chạm vào SMTP thật.

Khi cần kiểm tra một đối số phức tạp có các trường biến đổi, có thể dùng `ArgumentCaptor<ReminderEmail>` và assert những trường thực sự quan trọng. Trong ví dụ hiện tại, verify bằng `new ReminderEmail(...)` ngắn và rõ hơn. Tránh dùng matcher `any()` cho toàn bộ đối số nếu điều cần bảo vệ chính là địa chỉ người nhận hoặc mã đơn hàng.

## 7. Vì sao không giải quyết mọi thứ bằng deep stubs?

Mockito hỗ trợ `RETURNS_DEEP_STUBS` để thiết lập giá trị trả về cho những chuỗi lời gọi nhiều tầng. Đoạn sau minh họa cú pháp với kiểu domain giả định:

```java
import static org.mockito.Mockito.RETURNS_DEEP_STUBS;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

LegacyOrder order = mock(LegacyOrder.class, RETURNS_DEEP_STUBS);
when(order.getCustomer().getProfile().getContacts().getPrimaryEmail())
        .thenReturn("buyer@example.test");
```

Deep stubs có thể hữu ích trong các tình huống giới hạn khi không thể sửa một API bên ngoài. Tuy nhiên, chúng kéo theo những nhược điểm:

- Test phải biết **đúng thứ tự và cấu trúc đường đi** qua object; đổi `getProfile()` thành API khác sẽ làm test hỏng.
- Một kịch bản nghiệp vụ đơn giản có thể trở thành bộ thiết lập dài cho các getter không liên quan tới hành vi cần kiểm tra.
- Việc cấu hình nhiều mock trung gian có thể che khuất dependency thật và khiến test xanh dù thiết kế vẫn gắn chặt vào đối tượng hạ tầng.
- Deep stub không tự giải quyết việc service tạo client thật, đọc môi trường hay gọi API ngoài.

Vì vậy, deep stubs nên được xem là công cụ có giới hạn, không phải mặc định để chữa thiết kế có chuỗi truy cập dài. Nếu một bài test phải stub cả một cây object mới đến được dữ liệu đầu vào nhỏ, hãy hỏi liệu service có thể nhận một API gần với yêu cầu nghiệp vụ hơn không.

## 8. Những phụ thuộc ẩn khác cần đưa ra ranh giới

### 8.1. Truy cập thời gian và dữ liệu ngẫu nhiên

Giả sử service quyết định gửi nhắc đơn dựa trên `Instant.now()`. Khi thời điểm chạy thay đổi, test có thể thất bại gần ranh giới hạn chót. Thay vì mock phương thức static của JDK cho trường hợp thường gặp, có thể truyền `Clock`:

```java
import java.time.Clock;
import java.time.Instant;

final class ReminderDeadline {
    private final Clock clock;

    ReminderDeadline(Clock clock) {
        this.clock = clock;
    }

    boolean hasExpired(Instant deadline) {
        return !clock.instant().isBefore(deadline);
    }
}
```

Trong test, dùng:

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;

Clock fixedClock = Clock.fixed(
        Instant.parse("2026-04-05T10:00:00Z"),
        ZoneOffset.UTC
);
ReminderDeadline deadline = new ReminderDeadline(fixedClock);
```

Đồng hồ cố định là dependency thật, đơn giản và có tính quyết định; bài test không cần `mock(Clock.class)` nếu không có lý do khác. Ý tưởng tương tự áp dụng cho nguồn số ngẫu nhiên, mã định danh và việc đọc cấu hình có ảnh hưởng tới kết quả xử lý.

### 8.2. Static singleton và global state

Các cách viết như `ClientRegistry.getInstance().getHttpClient()` hay `Config.get("SMTP_HOST")` đặt dependency trong nơi khó quan sát. Test có thể phải thay đổi trạng thái toàn cục, gây rò rỉ giữa các test chạy song song. Đưa dependency hoặc cấu hình đã xử lý qua constructor làm cho hợp đồng rõ hơn:

```java
final class EmailConfig {
    final String senderAddress;

    EmailConfig(String senderAddress) {
        this.senderAddress = senderAddress;
    }
}
```

Đối với giá trị cấu hình đơn giản, cũng có thể truyền trực tiếp một `String` hoặc dùng `record` thay vì tạo class mới. Mục tiêu là không buộc unit test phụ thuộc vào môi trường chạy.

### 8.3. Dependency được tạo trực tiếp

Khi service gọi `new ExternalApiClient(...)` trong mỗi phương thức, thay đổi cách tạo client và cấu hình hạ tầng sẽ ảnh hưởng trực tiếp logic nghiệp vụ. Nên chuyển việc xây client đến composition root hoặc factory có mục đích rõ ràng. Không phải mọi `new` đều sai: tạo `new ReminderEmail(...)` — một value object thuần, rẻ và không có I/O — là cách làm hợp lý.

## 9. Chọn đúng mức abstraction

Tách dependency phải giúp code dễ hiểu hơn. Việc tạo interface cho mọi `record`, mọi hàm thuần hoặc mọi class nhỏ có thể làm thiết kế phức tạp mà không tăng giá trị kiểm thử.

| Trường hợp | Lựa chọn thường hợp lý | Lý do |
| --- | --- | --- |
| HTTP API, database, SMTP, message broker | Port/interface và adapter thật; mock/fake trong unit test | Có I/O, độ trễ và tác dụng phụ |
| Chuỗi getter sâu trên domain object | Phương thức nghiệp vụ trên chủ sở hữu dữ liệu hoặc cổng truy vấn phù hợp | Giấu cấu trúc nội bộ không cần lộ ra |
| DTO/record bất biến, object kết quả | Dùng object thật | Tạo đơn giản, dễ so sánh theo giá trị |
| Thuật toán tính tiền, quy đổi dữ liệu thuần | Kiểm thử trực tiếp, không mock | Cần chạy chính logic ấy |
| Đồng hồ hệ thống | Tiêm `Clock`, test bằng `Clock.fixed(...)` | Có kết quả lặp lại được |
| Thư viện bên thứ ba khó sửa | Adapter mỏng tại ranh giới; cân nhắc deep stub khi bắt buộc | Hạn chế lan truyền chi tiết vendor |

Cũng cần phân biệt hai nhu cầu kiểm thử. Unit test của `OrderReminderService` chứng minh **service đã yêu cầu gửi đúng dữ liệu**. Nó không chứng minh `SmtpReminderSender` thật gửi được email qua mạng. Điều đó cần integration test hoặc contract test tương ứng.

## 10. Quy trình refactor an toàn

1. **Xác định hành vi cần giữ.** Ví dụ: người nhận bật thông báo thì gửi đúng một email; tắt thông báo thì không gửi; thiếu người nhận thì báo lỗi theo hợp đồng.
2. **Khoanh vùng chuỗi truy cập và dependency ẩn.** Ghi lại dữ liệu service thực sự cần và những tác động bên ngoài nó tạo ra.
3. **Đặt abstraction đúng chỗ.** Chọn phương thức nghiệp vụ trên object sở hữu dữ liệu hoặc định nghĩa một port truy vấn có ý nghĩa. Đưa hạ tầng ra khỏi logic nghiệp vụ.
4. **Tiêm dependency từ constructor.** Các adapter thực được lắp ở composition root; service chỉ sử dụng hợp đồng cần thiết.
5. **Viết hoặc cập nhật unit test quanh hành vi.** Stub ít dữ liệu nhất có thể, kiểm tra đầu ra và chỉ verify những tương tác thuộc hợp đồng.
6. **Giữ kiểm thử tích hợp cho adapter.** Kiểm tra riêng truy vấn database, kết nối API, SMTP và mapping dữ liệu thực.
7. **Rà soát độ bền sau refactor.** Thử hình dung thay đổi cấu trúc profile hoặc cách gọi hạ tầng; unit test của service có còn giữ nguyên không?

### Bài tập tự thực hành

Cho một `InvoiceService` vừa gọi `invoice.getOrder().getBuyer().getBillingProfile().getEmail()`, vừa tự `new PdfRenderer()` và `new EmailClient()` để gửi hóa đơn.

Hãy đề xuất thiết kế mới sao cho:

- Service chỉ biết dữ liệu người nhận hóa đơn và thao tác gửi cần thiết, không biết `BillingProfile` được lồng ở đâu.
- Thành phần kết xuất PDF và gửi email có thể thay bằng mock trong unit test.
- Unit test xác minh đúng người nhận và hóa đơn được yêu cầu gửi một lần; khi hóa đơn không hợp lệ thì không gửi.
- Integration test vẫn kiểm tra PDF và email adapter với những dependency thật phù hợp.

Điều cần tự đánh giá là **liệu thay đổi cấu trúc buyer/billing profile có còn buộc test của `InvoiceService` sửa theo hay không**. Nếu có, ranh giới mới có thể vẫn lộ quá nhiều chi tiết.

## 11. Những điều nên ghi nhớ

Thiết kế dễ kiểm thử bắt đầu từ việc phân chia trách nhiệm, không bắt đầu từ số lượng mock. Chuỗi truy cập nhiều tầng có thể là dấu hiệu lớp đang biết quá nhiều về cấu trúc cộng tác viên; dependency được tạo sâu bên trong service có thể khiến bài test phải xử lý I/O hoặc trạng thái toàn cục. Refactor sang hành vi có nghĩa, dữ liệu đầu vào vừa đủ và constructor injection giúp Mockito chỉ cần thay các ranh giới thật sự quan trọng.

Hãy ưu tiên kiểm tra **kết quả và tương tác nghiệp vụ** hơn là đường đi qua nhiều getter, số lời gọi nội bộ hoặc cách khởi tạo hạ tầng. Khi refactor thay đổi cấu trúc triển khai nhưng hành vi vẫn giữ nguyên, những unit test tốt nên tiếp tục cung cấp tín hiệu đáng tin cậy.
