# Nhận diện phụ thuộc cần thay thế trong một lớp Java

## 1. Vì sao phải nhận diện phụ thuộc trước khi viết unit test?

Một lớp Java hiếm khi làm việc một mình. Nó có thể đọc dữ liệu từ repository, gọi API thanh toán, gửi thông báo, lấy thời gian hiện tại, tạo mã ngẫu nhiên hoặc dùng một lớp tính toán khác. Những đối tượng và nguồn dữ liệu mà lớp cần để hoàn thành công việc được gọi là **phụ thuộc** (dependency).

Khi viết unit test, câu hỏi đầu tiên không phải là “mock tất cả các đối tượng nào?”, mà là:

**Phần nào của hành vi đang kiểm thử cần được giữ thật, phần nào cần được kiểm soát để test chạy độc lập và xác định?**

Nhận diện đúng phụ thuộc giúp bạn cô lập logic cần kiểm tra mà vẫn giữ được ý nghĩa của nghiệp vụ. Nếu thay thế quá ít, test có thể gọi mạng, cơ sở dữ liệu, đồng hồ hệ thống hoặc tạo dữ liệu ngẫu nhiên. Nếu thay thế quá nhiều, test chỉ xác nhận các mock trả về đúng giá trị mà chính test đã cấu hình, trong khi logic thật không được thực thi.

Trong module **ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING**, bài này tập trung vào bước thiết kế trước khi dùng test double và Mockito: đọc một lớp Java, lần theo các phụ thuộc, xác định ranh giới cần thay thế và chọn cách đưa phụ thuộc vào lớp để unit test có thể điều khiển chúng.

Sau bài học, bạn có thể:

- Phân biệt phụ thuộc hạ tầng, nguồn không xác định, logic nghiệp vụ và đối tượng dữ liệu.
- Tìm các phụ thuộc bị che giấu trong phương thức, lời gọi static, khởi tạo trực tiếp và trạng thái toàn cục.
- Quyết định phụ thuộc nào nên được thay bằng mock, stub, fake hoặc một implementation xác định.
- Thiết kế constructor injection để test có thể cung cấp các phụ thuộc thay thế.
- Tránh tạo interface và mock không cần thiết cho mọi lớp.

## 2. Phụ thuộc nằm ở đâu trong một lớp Java?

Hãy bắt đầu bằng cách đọc lớp từ bên ngoài vào trong. Mỗi nơi lớp lấy dữ liệu hoặc yêu cầu một đối tượng khác thực hiện công việc đều có thể là một phụ thuộc.

### 2.1. Phụ thuộc được khai báo trực tiếp

Đây là trường hợp dễ thấy nhất: một lớp có field hoặc constructor parameter mang kiểu của lớp khác.

~~~java
public final class InvoiceService {
    private final InvoiceRepository repository;
    private final PaymentGateway payments;

    public InvoiceService(
            InvoiceRepository repository,
            PaymentGateway payments) {
        this.repository = repository;
        this.payments = payments;
    }
}
~~~

**InvoiceRepository** và **PaymentGateway** là hai phụ thuộc trực tiếp. Chúng được truyền từ bên ngoài vào nên test có thể cung cấp mock hoặc fake. Tuy nhiên, việc một đối tượng xuất hiện trong constructor chưa tự động có nghĩa phải mock nó. Cần xét trách nhiệm và tính xác định của hành vi mà nó cung cấp.

### 2.2. Phụ thuộc bị che giấu trong phương thức

Một lớp có thể không khai báo phụ thuộc ở field nhưng vẫn tạo hoặc gọi chúng bên trong phương thức:

~~~java
public Invoice issue(InvoiceRequest request) {
    String invoiceId = java.util.UUID.randomUUID().toString();
    java.time.Instant issuedAt = java.time.Instant.now();

    PaymentGateway payments = new HttpPaymentGateway();
    InvoiceRepository repository = new JdbcInvoiceRepository();

    String paymentId = payments.charge(
            request.customerId(), request.total());

    Invoice invoice = new Invoice(invoiceId, issuedAt, paymentId);
    repository.save(invoice);
    new SmtpInvoiceNotifier().send(invoice);

    return invoice;
}
~~~

Đây là một ví dụ minh họa về thiết kế khó kiểm thử. Test không thể truyền vào gateway, repository hoặc notifier của riêng nó. Mỗi lần chạy phương thức có thể tạo kết nối thật, truy cập môi trường bên ngoài, gửi email thật và lấy giá trị thời gian hoặc mã định danh khác nhau.

Lệnh **new** không phải lúc nào cũng là dấu hiệu xấu. Tạo một đối tượng dữ liệu nhỏ như **new Invoice(...)** thường hoàn toàn phù hợp. Vấn đề nằm ở việc lớp nghiệp vụ tự tạo đối tượng thực hiện I/O hoặc phụ thuộc môi trường, khiến test không có điểm để thay thế.

### 2.3. Phụ thuộc qua lời gọi static hoặc trạng thái toàn cục

Các nguồn sau cũng là phụ thuộc dù không xuất hiện trong constructor:

~~~java
Instant issuedAt = Instant.now();
String id = UUID.randomUUID().toString();
String region = System.getenv("APP_REGION");
FeatureFlags.isEnabled("new-invoice-flow");
LegacyPaymentClient.charge(customerId, amount);
~~~

Không phải lời gọi static nào cũng cần thay thế. Một hàm static thuần, chỉ tính toán từ tham số và luôn trả cùng kết quả với cùng đầu vào, thường nên giữ thật. Nhưng thời gian hệ thống, biến môi trường, feature flag toàn cục có thể thay đổi theo môi trường; static client gọi mạng có tác dụng phụ. Chúng làm kết quả test khó dự đoán và cần một ranh giới điều khiển nếu nằm trong phạm vi hành vi đang kiểm thử.

### 2.4. Phụ thuộc gián tiếp

Ví dụ, **InvoiceService** gọi **CustomerService**, rồi **CustomerService** truy cập HTTP. InvoiceService không trực tiếp giữ HTTP client, nhưng hành vi của nó vẫn có thể phụ thuộc vào mạng thông qua chuỗi lời gọi.

~~~mermaid
flowchart TD
    A["InvoiceService"] --> B["CustomerService"]
    B --> C["HttpCustomerClient"]
    A --> D["InvoiceRepository"]
    A --> E["PaymentGateway"]
    A --> F["Clock"]
~~~

Khi lần theo một luồng nghiệp vụ, đừng dừng lại ở danh sách field. Hãy mở các phương thức được gọi trong đường chạy đó để xác định phụ thuộc gián tiếp nào có thể khiến unit test chạm vào môi trường thật. Không cần mô phỏng mọi lớp bên dưới nếu một test ở cấp khác đã kiểm tra hợp đồng tích hợp của chúng; mục tiêu là xác định đúng ranh giới của unit đang kiểm thử.

## 3. Phân loại phụ thuộc để quyết định có thay thế hay không

Một cách thực tế là phân loại theo hành vi mà phụ thuộc cung cấp, thay vì chỉ nhìn tên class.

| Nhóm phụ thuộc | Ví dụ | Đặc điểm khi kiểm thử | Hướng xử lý thường phù hợp |
| --- | --- | --- | --- |
| Hạ tầng và I/O | Repository dùng JDBC, HTTP client, file system, email sender, message broker | Có truy cập tài nguyên ngoài tiến trình hoặc tác dụng phụ | Thay bằng mock, stub hoặc fake tùy điều cần xác minh |
| Nguồn không xác định | Đồng hồ hệ thống, UUID ngẫu nhiên, số ngẫu nhiên | Cùng đầu vào nhưng kết quả có thể khác theo thời điểm hoặc lần chạy | Tiêm Clock, ID generator hoặc nguồn giá trị xác định |
| Logic nghiệp vụ thuần | Hàm tính thuế, quy tắc giảm giá, bộ chuyển đổi đơn giản | Kết quả xác định theo đầu vào, không I/O | Thường giữ implementation thật |
| Đối tượng dữ liệu | Record, DTO, value object, collection | Chứa dữ liệu và quy tắc nhỏ, dễ tạo trực tiếp | Tạo đối tượng thật trong test |
| Cấu hình bất biến | InvoicePolicy, EmailSettings đã được nạp lúc khởi động | Giá trị cố định trong vòng đời test | Truyền cấu hình thật, thường là object/record bất biến |
| Dịch vụ nghiệp vụ cộng tác | TaxPolicy, CustomerEligibilityPolicy | Có thể là logic quan trọng cần thực thi thật hoặc một unit độc lập | Quyết định theo phạm vi test và trách nhiệm nghiệp vụ |

### 3.1. Phụ thuộc hạ tầng

Repository, cổng thanh toán, dịch vụ gửi thông báo và client HTTP thường nằm ngoài logic cần xác minh trong một unit test. Test của InvoiceService không cần kiểm tra driver JDBC có ghi dữ liệu thật hay API thanh toán có sẵn sàng hay không. Nó cần xác minh rằng InvoiceService yêu cầu đúng hành động với đúng dữ liệu.

Nếu cần xác minh truy vấn SQL, mapping, serialization hoặc hợp đồng HTTP, hãy viết integration test hoặc contract test phù hợp. Một mock không chứng minh được cấu hình kết nối hay truy vấn thật hoạt động.

### 3.2. Phụ thuộc không xác định

Thời gian và tính ngẫu nhiên thường gây lỗi khó tái hiện:

- Assertion so sánh timestamp với thời điểm hiện tại có thể chênh lệch do độ trễ.
- Test hết hạn sau một khoảng thời gian có thể phụ thuộc múi giờ hoặc tốc độ máy.
- Mã UUID khác nhau ở mỗi lần chạy làm assertion khó ổn định.
- Random retry/backoff khiến test không còn kiểm soát được số lần chờ.

Không nhất thiết phải mock lớp hệ thống. Java đã có abstraction **java.time.Clock** để cung cấp thời gian. Với ID, có thể dùng một functional interface nhỏ hoặc một hàm sinh mã được truyền vào. Test cung cấp giá trị cố định để kiểm tra logic.

### 3.3. Logic thuần và đối tượng dữ liệu

Một hàm tính tiền thuần, một record InvoiceRequest hoặc một value object Money thường không cần mock. Dùng implementation thật cho phép test kiểm tra hành vi có ý nghĩa.

Ví dụ, nếu **TaxRules.calculate(subtotal, rate)** chỉ nhân hai giá trị và làm tròn theo quy tắc rõ ràng, việc mock TaxRules sẽ khiến test của InvoiceService bỏ qua phép tính mà nó có thể cần kiểm tra. Chỉ tách TaxRules thành phụ thuộc độc lập khi có lý do thiết kế, chẳng hạn chính sách thuế thay đổi theo vùng hoặc được cung cấp từ một nguồn khác.

### 3.4. Cấu hình và dịch vụ nghiệp vụ

Cấu hình bất biến thường nên được truyền như dữ liệu thật. Mock một record chỉ để trả về một tỷ lệ thuế cố định làm test khó hiểu hơn.

Với một dịch vụ nghiệp vụ như **CustomerEligibilityPolicy**, hãy hỏi test hiện tại có đang kiểm tra chính sách đó không. Nếu có, dùng implementation thật để bảo vệ quy tắc. Nếu mục tiêu chỉ là xác minh InvoiceService phản ứng đúng khi khách đủ hoặc không đủ điều kiện, có thể thay bằng stub nhỏ để điều khiển kết quả. Một phụ thuộc có thể được giữ thật ở unit test này và được thay ở unit test khác vì hai test có mục tiêu khác nhau.

## 4. Quy trình nhận diện phụ thuộc cần thay thế

Thực hiện theo trình tự dưới đây trước khi viết test:

1. **Xác định hành vi đang kiểm thử.** Chọn một phương thức công khai và mô tả kết quả nghiệp vụ cần bảo vệ, ví dụ “phát hành hóa đơn sau khi thanh toán thành công”.
2. **Lần theo đường chạy.** Ghi lại các field được đọc, phương thức được gọi, object được tạo và lời gọi static xuất hiện trong nhánh đó.
3. **Đánh dấu ranh giới bên ngoài.** Tìm DB, mạng, file, email, message broker, thời gian, random, biến môi trường và trạng thái toàn cục.
4. **Đánh giá tính xác định.** Với cùng đầu vào, phụ thuộc có cho kết quả ổn định và chạy nhanh trong tiến trình test không? Có tác dụng phụ không?
5. **Quyết định điều cần kiểm soát.** Nếu test cần xác minh yêu cầu gửi ra ngoài, mock có thể phù hợp. Nếu cần dữ liệu phản hồi cố định, stub là đủ. Nếu cần một trạng thái đơn giản để đọc lại, fake có thể rõ ràng hơn.
6. **Giữ phần logic có giá trị.** Để quy tắc nghiệp vụ và đối tượng dữ liệu thật chạy khi chúng nằm trong phạm vi test.
7. **Tạo điểm tiêm phụ thuộc.** Đưa các ranh giới cần điều khiển qua constructor hoặc một abstraction phù hợp.
8. **Kiểm tra lại độ phức tạp.** Nếu phải mock quá nhiều đối tượng để chạy một hành vi đơn giản, xem xét tách trách nhiệm hoặc giảm phụ thuộc của lớp.

Một bảng ghi nhanh có thể giúp việc rà soát nhất quán:

| Câu hỏi | Nếu câu trả lời là “Có” | Hành động gợi ý |
| --- | --- | --- |
| Có gọi DB, HTTP, filesystem hoặc hệ thống gửi message? | Unit test có thể chạm tài nguyên thật | Tạo port và thay bằng double |
| Có đọc thời gian hoặc giá trị ngẫu nhiên? | Kết quả test khó lặp lại | Tiêm nguồn thời gian/ID xác định |
| Có phụ thuộc vào biến môi trường hoặc singleton mutable? | Test phụ thuộc cấu hình và trạng thái dùng chung | Đưa cấu hình vào object bất biến hoặc cô lập nguồn trạng thái |
| Có chỉ thực hiện phép tính thuần? | Không cần môi trường bên ngoài | Giữ implementation thật |
| Có chỉ là DTO/value object? | Dễ tạo và kiểm soát trực tiếp | Dùng object thật |
| Có cần kiểm tra tương tác với phụ thuộc? | Tương tác là một phần hợp đồng | Verify đúng hành động và đối số cần thiết |
| Chỉ cần một phản hồi để chạy nhánh? | Không cần xác minh chi tiết tương tác | Stub phản hồi, tránh verify thừa |

## 5. Chuyển từ phụ thuộc ẩn sang constructor injection

Xét một dịch vụ phát hành hóa đơn. Ví dụ sau minh họa thiết kế khó kiểm thử vì lớp nghiệp vụ tự tạo các đối tượng hạ tầng và tự đọc thời gian:

~~~java
import java.time.Instant;
import java.util.UUID;

public final class InvoiceService {
    public Invoice issue(InvoiceRequest request) {
        String id = UUID.randomUUID().toString();
        Instant issuedAt = Instant.now();

        PaymentGateway payments = new HttpPaymentGateway();
        InvoiceRepository repository = new JdbcInvoiceRepository();
        InvoiceNotifier notifier = new SmtpInvoiceNotifier();

        String paymentId = payments.charge(
                request.customerId(), request.total());

        Invoice invoice = new Invoice(
                id, request.customerId(), request.total(),
                issuedAt, paymentId);

        repository.save(invoice);
        notifier.send(invoice);
        return invoice;
    }
}
~~~

Các vấn đề thiết kế có thể nhận diện ngay:

- **HttpPaymentGateway**, **JdbcInvoiceRepository** và **SmtpInvoiceNotifier** được khởi tạo bên trong phương thức nên test không thể thay chúng.
- **Instant.now()** lấy thời gian hệ thống trực tiếp.
- **UUID.randomUUID()** tạo mã khác nhau ở mỗi lần chạy.
- Phương thức vừa điều phối nghiệp vụ vừa quyết định cách tạo và cấu hình hạ tầng.

Ta đưa các phụ thuộc cần điều khiển vào constructor:

~~~java
import java.math.BigDecimal;
import java.time.Clock;
import java.time.Instant;
import java.util.Objects;

public final class InvoiceService {
    private final InvoiceRepository repository;
    private final PaymentGateway payments;
    private final InvoiceNotifier notifier;
    private final Clock clock;
    private final InvoiceIdGenerator ids;

    public InvoiceService(
            InvoiceRepository repository,
            PaymentGateway payments,
            InvoiceNotifier notifier,
            Clock clock,
            InvoiceIdGenerator ids) {
        this.repository = Objects.requireNonNull(repository);
        this.payments = Objects.requireNonNull(payments);
        this.notifier = Objects.requireNonNull(notifier);
        this.clock = Objects.requireNonNull(clock);
        this.ids = Objects.requireNonNull(ids);
    }

    public Invoice issue(InvoiceRequest request) {
        Objects.requireNonNull(request, "request");

        if (request.customerId() == null
                || request.customerId().isBlank()
                || request.total() == null
                || request.total().signum() <= 0) {
            throw new IllegalArgumentException("Invalid invoice request");
        }

        String paymentId = payments.charge(
                request.customerId(), request.total());

        Invoice invoice = new Invoice(
                ids.nextId(),
                request.customerId(),
                request.total(),
                Instant.now(clock),
                paymentId);

        repository.save(invoice);
        notifier.send(invoice);
        return invoice;
    }
}

record InvoiceRequest(String customerId, BigDecimal total) {}

record Invoice(
        String id,
        String customerId,
        BigDecimal total,
        Instant issuedAt,
        String paymentId) {}

interface InvoiceRepository {
    void save(Invoice invoice);
}

interface PaymentGateway {
    String charge(String customerId, BigDecimal amount);
}

interface InvoiceNotifier {
    void send(Invoice invoice);
}

@FunctionalInterface
interface InvoiceIdGenerator {
    String nextId();
}
~~~

Điểm quan trọng của thay đổi:

- **InvoiceService** chỉ biết các hợp đồng cần dùng; nó không tự quyết định kết nối JDBC, HTTP hay SMTP được tạo ra như thế nào.
- **Clock** là abstraction có sẵn trong Java. Production có thể dùng **Clock.systemUTC()**, còn test có thể dùng **Clock.fixed(...)**.
- **InvoiceIdGenerator** là một functional interface nhỏ. Production có thể triển khai bằng UUID; test truyền lambda trả về một mã cố định.
- **Invoice**, **InvoiceRequest** và **BigDecimal** vẫn là object thật. Không cần tạo mock cho dữ liệu.
- Logic kiểm tra đầu vào và điều phối vẫn chạy thật trong unit test.

Các interface hạ tầng được khai báo ở ví dụ để làm rõ ranh giới. Trong một dự án thực tế, hãy đặt interface ở nơi phù hợp với kiến trúc hiện có; không cần tạo interface mới chỉ để thay một class đơn giản, thuần và ổn định.

### 5.1. Tạo implementation thật ở composition root

Ứng dụng cần một nơi ghép các implementation cụ thể, thường là cấu hình dependency injection hoặc composition root. Phần đó có thể tạo client, repository và notifier thật:

~~~java
InvoiceService invoiceService = new InvoiceService(
        new JdbcInvoiceRepository(dataSource),
        new HttpPaymentGateway(httpClient),
        new SmtpInvoiceNotifier(mailClient),
        Clock.systemUTC(),
        () -> java.util.UUID.randomUUID().toString());
~~~

Đây là ví dụ lắp ráp minh họa; các lớp hạ tầng và biến cấu hình phụ thuộc vào ứng dụng cụ thể. Việc tạo đối tượng hạ tầng ở composition root giúp trách nhiệm khởi tạo nằm ngoài logic nghiệp vụ. Trong unit test, test tạo InvoiceService với những implementation thay thế của riêng nó.

### 5.2. Kiểm thử với phụ thuộc xác định

Một test thành công có thể dùng mock cho các cổng I/O, Clock cố định và ID generator trả về mã ổn định:

~~~java
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

import java.math.BigDecimal;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class InvoiceServiceTest {
    @Mock InvoiceRepository repository;
    @Mock PaymentGateway payments;
    @Mock InvoiceNotifier notifier;

    @Test
    void issuesInvoiceWithControlledTimeAndId() {
        Clock clock = Clock.fixed(
                Instant.parse("2026-04-15T10:00:00Z"),
                ZoneOffset.UTC);

        InvoiceService service = new InvoiceService(
                repository,
                payments,
                notifier,
                clock,
                () -> "inv-001");

        BigDecimal total = new BigDecimal("110.00");
        when(payments.charge("customer-01", total))
                .thenReturn("payment-001");

        Invoice result = service.issue(
                new InvoiceRequest("customer-01", total));

        Invoice expected = new Invoice(
                "inv-001",
                "customer-01",
                total,
                Instant.parse("2026-04-15T10:00:00Z"),
                "payment-001");

        assertEquals(expected, result);
        verify(repository).save(expected);
        verify(notifier).send(expected);
    }
}
~~~

Test trên kiểm tra logic thật của InvoiceService: xác thực yêu cầu, gọi thanh toán, dựng hóa đơn với thời gian và mã đã kiểm soát, lưu hóa đơn và gửi thông báo. Mock thay thế các ranh giới có tác dụng phụ; Clock và ID generator cung cấp dữ liệu xác định.

Không cần mock Clock vì **Clock.fixed(...)** đã là một implementation thật, đơn giản và xác định. Đây là ví dụ cho thấy thay thế phụ thuộc không đồng nghĩa phải dùng Mockito cho mọi thứ.

## 6. Chọn đúng test double cho từng phụ thuộc

Sau khi đã xác định ranh giới, chọn double theo câu hỏi test cần trả lời:

| Mục đích | Cách thay thế | Ví dụ trong InvoiceService |
| --- | --- | --- |
| Cung cấp phản hồi để chạy một nhánh | Stub | PaymentGateway trả về mã giao dịch cố định |
| Xác minh yêu cầu gửi ra ranh giới | Mock | Verify repository lưu hóa đơn, notifier gửi đúng hóa đơn |
| Mô phỏng trạng thái đơn giản có thể đọc lại | Fake | In-memory repository giữ các hóa đơn đã lưu |
| Giữ implementation thật nhưng cần quan sát có chọn lọc | Spy | Theo dõi một fake repository trong trường hợp cụ thể |
| Kiểm soát thời gian | Implementation cố định | Clock.fixed(...) |
| Kiểm soát mã định danh | Fake/lambda nhỏ | ID generator trả về "inv-001" |

Một fake repository có thể hữu ích nếu mục tiêu là đọc lại trạng thái sau khi gọi service:

~~~java
import java.util.HashMap;
import java.util.Map;

final class InMemoryInvoiceRepository implements InvoiceRepository {
    private final Map<String, Invoice> invoices = new HashMap<>();

    @Override
    public void save(Invoice invoice) {
        invoices.put(invoice.id(), invoice);
    }

    Invoice findById(String id) {
        return invoices.get(id);
    }
}
~~~

Fake này phù hợp với unit test cần một repository tối giản. Nó không mô phỏng transaction, khóa đồng thời, truy vấn hoặc ràng buộc của cơ sở dữ liệu thật. Chọn fake vì trạng thái trong bộ nhớ đủ cho mục tiêu test, không phải vì fake có thể đại diện đầy đủ cho hạ tầng production.

## 7. Dấu hiệu một lớp đang khó kiểm thử

Một số dấu hiệu thường xuất hiện cùng nhau:

- Constructor không nhận phụ thuộc nhưng phương thức lại tạo nhiều client, repository hoặc service.
- Một phương thức gọi trực tiếp **Instant.now()**, **new Date()**, **UUID.randomUUID()** hoặc API random.
- Lớp đọc biến môi trường, system property, singleton mutable hoặc static service locator ở nhiều nơi.
- Unit test phải khởi động database, server HTTP hoặc dịch vụ message chỉ để kiểm tra một nhánh logic.
- Test thất bại theo thứ tự chạy vì các test chia sẻ trạng thái static hoặc tài nguyên dùng chung.
- Muốn kiểm tra một hành vi đơn giản phải cấu hình rất nhiều mock, stub sâu qua nhiều tầng gọi.
- Một lớp vừa chứa quy tắc nghiệp vụ, vừa quản lý kết nối, định dạng giao thức, retry và gửi thông báo.

Những dấu hiệu này không tự động có nghĩa phải thêm một interface cho từng lời gọi. Chúng gợi ý rằng cần xem lại ranh giới trách nhiệm. Có thể đưa I/O vào một adapter, truyền Clock vào constructor, tách một chính sách nghiệp vụ thuần, hoặc chia một service quá lớn thành các phần có mục tiêu rõ ràng.

### 7.1. Khi nào không nên thay thế?

Không thay thế một phụ thuộc chỉ vì nó là một class khác. Hãy cân nhắc giữ thật khi:

- Đối tượng là record, DTO, value object hoặc collection dễ tạo.
- Hàm chỉ tính toán thuần và kết quả xác định.
- Hành vi thật của collaborator là một phần quan trọng mà unit test cần bảo vệ.
- Việc tạo đối tượng có chi phí nhỏ, không I/O và không gắn với môi trường.
- Mock sẽ buộc test lặp lại chính logic của implementation, làm test mất giá trị.

Ví dụ, mock **BigDecimal**, **List**, **InvoiceRequest** hoặc một đối tượng Money đơn giản thường làm test phức tạp hơn mà không tạo thêm khả năng cô lập hữu ích.

### 7.2. Khi nào nên tách interface?

Một interface hữu ích khi nó biểu diễn một ranh giới có thể thay implementation: lưu dữ liệu, thu tiền, gửi thông báo, truy vấn dịch vụ ngoài hoặc cung cấp nguồn dữ liệu không xác định. Interface cũng hữu ích khi có nhiều implementation hợp lệ hoặc khi hợp đồng cần được chia sẻ giữa các module.

Không cần interface chỉ để Mockito có thể mock một class. Mockito có thể mock class trong nhiều trường hợp; quyết định tạo abstraction nên xuất phát từ thiết kế và ranh giới nghiệp vụ/hạ tầng, không phải từ giới hạn của công cụ.

## 8. Các lỗi thiết kế và kiểm thử thường gặp

| Lỗi | Hệ quả | Cách điều chỉnh |
| --- | --- | --- |
| Mock tất cả dependency theo danh sách constructor | Test không chạy logic thật của collaborator quan trọng | Giữ domain logic và value object thật; thay đúng ranh giới |
| Tự tạo repository/client trong phương thức | Test không thể truyền implementation thay thế | Constructor injection hoặc factory/port phù hợp |
| Dùng static mock cho Clock hoặc UUID ở mọi test | Test phụ thuộc cơ chế mock static và dễ khó đọc | Tiêm Clock hoặc ID generator |
| Tạo interface cho từng class nhỏ | Nhiều abstraction không có ý nghĩa | Chỉ tạo seam tại ranh giới cần thay implementation |
| Dùng mock repository để giả lập mọi hành vi dữ liệu phức tạp | Stub trở thành bản sao mong manh của repository | Dùng fake phù hợp hoặc integration test |
| Verify mọi lời gọi nội bộ | Test dễ vỡ khi refactor | Verify tác động và tương tác thuộc hợp đồng |
| Chia sẻ mock/static state giữa nhiều test | Test phụ thuộc thứ tự và có thể không ổn định | Tạo double riêng cho mỗi test, loại bỏ trạng thái dùng chung |

Một unit test tốt thường chỉ cần một số ít phụ thuộc được thay thế. Nếu một lớp có quá nhiều ranh giới cần stub, hãy xem xét liệu nó có đang điều phối quá nhiều trách nhiệm. Giảm phụ thuộc thường cải thiện cả khả năng kiểm thử lẫn khả năng đọc hiểu của code.

## 9. Bài tập thực hành

Dùng ví dụ InvoiceService trong bài để thực hiện các bài tập:

1. Đọc một lớp service trong dự án của bạn. Liệt kê field, constructor parameter, lời gọi **new**, lời gọi static và nguồn trạng thái toàn cục được dùng trong một phương thức công khai.
2. Phân loại từng mục thành hạ tầng/I/O, nguồn không xác định, logic nghiệp vụ thuần, đối tượng dữ liệu hoặc cấu hình bất biến.
3. Với mỗi phụ thuộc, viết một câu giải thích vì sao cần thay thế hoặc vì sao nên giữ implementation thật.
4. Refactor một lời gọi lấy thời gian hệ thống thành phụ thuộc **Clock**. Viết test dùng **Clock.fixed(...)** và xác nhận timestamp không đổi giữa các lần chạy.
5. Thay một client được tạo bên trong phương thức bằng một interface/port truyền qua constructor. Viết test chứng minh service gửi đúng dữ liệu tới port.
6. Thử giữ một calculator thuần ở implementation thật. So sánh test này với phương án mock calculator; xác định phương án nào bảo vệ được quy tắc tính toán.
7. Nếu cần fake repository, viết implementation in-memory tối thiểu và ghi rõ hành vi nào của database thật mà fake không mô phỏng.

### Tự đánh giá

Bạn đã nhận diện đúng phụ thuộc nếu có thể giải thích rõ:

- Đâu là logic của lớp đang kiểm thử và đâu là công việc được giao cho thành phần khác?
- Phụ thuộc nào truy cập môi trường hoặc tạo kết quả không xác định?
- Test cần điều khiển phản hồi, xác minh tương tác hay đọc lại trạng thái?
- Phần nào nên giữ thật để test vẫn kiểm tra logic nghiệp vụ?
- Điểm tiêm phụ thuộc nào làm lớp dễ kiểm thử mà không tạo abstraction thừa?

Khi trả lời được các câu hỏi này trước khi viết Mockito stubbing, bạn sẽ chọn test double có chủ đích, giảm phụ thuộc vào môi trường và tạo unit test ổn định hơn khi code được refactor.
