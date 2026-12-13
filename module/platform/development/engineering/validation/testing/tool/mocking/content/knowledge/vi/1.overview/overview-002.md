# Đối tượng đang kiểm thử và các đối tượng cộng tác

Trong module `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING`, chúng ta thực hành dùng **test double** và **Mockito** để cô lập phụ thuộc khi viết unit test Java: từ stubbing, argument matcher đến `verify` và `ArgumentCaptor`. Trước khi chọn kỹ thuật Mockito, cần xác định rõ **đối tượng nào đang được kiểm thử** và **đối tượng nào chỉ hỗ trợ nó thực hiện công việc**. Ranh giới này quyết định test có phát hiện đúng lỗi nghiệp vụ hay chỉ lặp lại cách mã nguồn đang được viết.

Sau bài này, bạn có thể:

- Xác định *system under test* (SUT) và các *collaborator* trong một luồng xử lý Java.
- Nhận ra phụ thuộc nào nên dùng thật và phụ thuộc nào có thể thay bằng mock, stub hoặc fake.
- Viết unit test quan sát kết quả và tương tác quan trọng mà không phụ thuộc quá mức vào chi tiết triển khai.
- Giải thích vì sao mock, stub, fake và spy là những vai trò/cách triển khai khác nhau của test double.

## 1. SUT là gì? Collaborator là gì?

**SUT (System Under Test)** là phần hành vi mà một ca kiểm thử có trách nhiệm chứng minh là đúng. SUT có thể là một hàm, một đối tượng, hoặc một cụm đối tượng nhỏ tùy vào ranh giới của test. Trong unit test hướng đối tượng, SUT thường là một đối tượng thật được tạo bằng constructor.

**Collaborator (đối tượng cộng tác)** là bất kỳ đối tượng/phụ thuộc nào SUT sử dụng để hoàn thành tác vụ: truy vấn dữ liệu, tính toán, gọi cổng thanh toán, phát sự kiện hoặc gửi thông báo. Collaborator không đồng nghĩa với mock: nó có thể là đối tượng thật, test double, hoặc một giá trị được cấu hình cố định.

| Vai trò | Câu hỏi cần trả lời | Ví dụ trong quy trình thanh toán |
| --- | --- | --- |
| SUT | Hành vi nào đang được kiểm thử? | `CheckoutService` xử lý yêu cầu thanh toán |
| Collaborator thuần (pure) | Tính toán nào có thể chạy thật, nhanh và xác định? | `PricePolicy` tính tổng tiền |
| Collaborator có ranh giới bên ngoài | Phần nào liên quan đến mạng, cơ sở dữ liệu, dịch vụ khác? | `StockGateway`, `PaymentGateway` |
| Collaborator tạo tác dụng phụ | Phần nào phát thông báo, ghi log nghiệp vụ, gửi sự kiện? | `ReceiptSender` |
| Dữ liệu đầu vào/đầu ra | Giá trị nào được truyền qua ranh giới? | Mã sản phẩm, số lượng, `Receipt` |

Một lớp **không có vai trò SUT hoặc collaborator cố định**: khi kiểm thử `CheckoutService`, `PricePolicy` là collaborator; khi kiểm thử thuật toán định giá, chính `PricePolicy` lại là SUT. Đừng nhầm đối tượng dữ liệu như `Receipt` với dịch vụ cần mock: thông thường nên tạo giá trị thật và so sánh trực tiếp.

## 2. Vẽ ranh giới trước khi viết test

Giả sử chức năng đặt hàng cần kiểm tra tồn kho, tính tiền, trừ tiền và gửi biên lai:

```mermaid
flowchart LR
    T["JUnit test"] --> S["CheckoutService<br/>(SUT thật)"]
    S --> P["PricePolicy<br/>(đối tượng thật)"]
    S --> K["StockGateway<br/>(test double)"]
    S --> G["PaymentGateway<br/>(test double)"]
    S --> R["ReceiptSender<br/>(test double)"]
    K -.-> DB[("Kho dữ liệu thật")]
    G -.-> API["Dịch vụ thanh toán thật"]
    R -.-> EXT["Hệ thống gửi biên lai"]
```

Các mũi tên nét đứt biểu thị hệ thống thật **đằng sau** các cổng tích hợp; unit test ở đây không gọi đến chúng. SUT vẫn chạy logic thật. Việc thay `StockGateway` hoặc `PaymentGateway` bằng test double giúp test có thể chủ động tạo tình huống "còn hàng", "hết hàng", "thanh toán thành công" mà không phụ thuộc mạng, tài khoản thử nghiệm hay dữ liệu của môi trường dùng chung.

Ranh giới hợp lý phụ thuộc vào điều muốn chứng minh:

- Nếu mục tiêu là **quy tắc thanh toán**, chọn `CheckoutService` làm SUT, thay thế các cổng I/O.
- Nếu mục tiêu là **truy vấn SQL đúng**, đối tượng truy vấn/repository là SUT; kiểm tra với cơ sở dữ liệu kiểm thử phù hợp thay vì mock chính câu truy vấn.
- Nếu mục tiêu là **HTTP endpoint và mapping request/response**, chọn bài kiểm thử tích hợp hoặc slice test; mock mọi lớp dưới controller có thể bỏ lọt lỗi wiring hay serialization.

Unit test cô lập tốt không có nghĩa là bắt buộc mock mọi phụ thuộc. Các đối tượng thuần, rẻ và có hành vi ổn định thường có ích hơn khi chạy thật.

## 3. Ví dụ Java: SUT thật, collaborator được tiêm qua constructor

Ví dụ sau dùng Java 17. Để dễ đọc, các kiểu được đặt cạnh nhau và lược bỏ `package`; trong dự án thật có thể tách chúng thành các file tương ứng.

```java
interface StockGateway {
    boolean isAvailable(String sku, int quantity);
}

interface PaymentGateway {
    String charge(String customerId, long amountVnd);
}

interface ReceiptSender {
    void send(Receipt receipt);
}

record Receipt(String customerId, String transactionId, long amountVnd) {}

// Đối tượng thuần: không truy cập mạng/DB và không giữ trạng thái thay đổi.
final class PricePolicy {
    long totalVnd(int quantity, long unitPriceVnd) {
        return Math.multiplyExact((long) quantity, unitPriceVnd);
    }
}

// SUT: hành vi điều phối nghiệp vụ cần được kiểm thử.
final class CheckoutService {
    private final StockGateway stock;
    private final PaymentGateway payment;
    private final ReceiptSender receiptSender;
    private final PricePolicy pricePolicy;

    CheckoutService(
            StockGateway stock,
            PaymentGateway payment,
            ReceiptSender receiptSender,
            PricePolicy pricePolicy) {
        this.stock = stock;
        this.payment = payment;
        this.receiptSender = receiptSender;
        this.pricePolicy = pricePolicy;
    }

    String checkout(
            String customerId, String sku, int quantity, long unitPriceVnd) {
        if (quantity <= 0 || unitPriceVnd <= 0) {
            throw new IllegalArgumentException("Invalid quantity or price");
        }

        long total = pricePolicy.totalVnd(quantity, unitPriceVnd);
        if (!stock.isAvailable(sku, quantity)) {
            throw new IllegalStateException("Out of stock");
        }

        String transactionId = payment.charge(customerId, total);
        receiptSender.send(new Receipt(customerId, transactionId, total));
        return transactionId;
    }
}
```

Ở đây **`CheckoutService` là SUT**, còn bốn đối tượng trong constructor là collaborator. `PricePolicy` được dùng thật vì phép tính có thể chạy ổn định trong bộ nhớ. Ba interface còn lại là **điểm nối (seam)** cho phép test thay thế kết nối bên ngoài. Constructor injection giúp nhìn thấy các phụ thuộc, tạo SUT dễ dàng và tránh phải can thiệp vào trường `private` bằng reflection.

Ví dụ tập trung vào cách chia ranh giới; trong hệ thống sản xuất, giá bán cần được xác định từ nguồn dữ liệu đáng tin cậy, và quy trình thanh toán còn phải xử lý lỗi, giao dịch, idempotency.

## 4. Kiểm thử hành vi bằng JUnit 5 và Mockito

Giả sử dự án đã khai báo phụ thuộc JUnit Jupiter, `mockito-core` và `mockito-junit-jupiter`. Test bên dưới đặt trong cùng package với mã mẫu để truy cập các lớp không khai báo `public`.

```java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class CheckoutServiceTest {
    @Mock StockGateway stock;
    @Mock PaymentGateway payment;
    @Mock ReceiptSender receiptSender;

    private CheckoutService sut;

    @BeforeEach
    void setUp() {
        // Chạy logic thật của SUT và PricePolicy.
        sut = new CheckoutService(
                stock, payment, receiptSender, new PricePolicy());
    }

    @Test
    void chargesAndSendsReceiptWhenStockIsAvailable() {
        // Arrange: kiểm soát phản hồi từ các collaborator bên ngoài.
        when(stock.isAvailable("BOOK-01", 2)).thenReturn(true);
        when(payment.charge("C-01", 300_000L)).thenReturn("TX-09");

        // Act: gọi phương thức THẬT của SUT.
        String transactionId =
                sut.checkout("C-01", "BOOK-01", 2, 150_000L);

        // Assert: kết quả trả về và hiệu ứng nghiệp vụ quan trọng.
        assertEquals("TX-09", transactionId);
        verify(payment).charge("C-01", 300_000L);

        ArgumentCaptor<Receipt> receiptCaptor =
                ArgumentCaptor.forClass(Receipt.class);
        verify(receiptSender).send(receiptCaptor.capture());
        assertEquals(
                new Receipt("C-01", "TX-09", 300_000L),
                receiptCaptor.getValue());
    }

    @Test
    void doesNotChargeOrSendReceiptWhenOutOfStock() {
        when(stock.isAvailable("BOOK-01", 2)).thenReturn(false);

        assertThrows(
                IllegalStateException.class,
                () -> sut.checkout("C-01", "BOOK-01", 2, 150_000L));

        // Đây là ràng buộc nghiệp vụ: không được thu tiền/gửi biên lai.
        verifyNoInteractions(payment, receiptSender);
    }
}
```

Đọc test theo bốn bước:

1. **Arrange:** `@Mock` tạo các đối tượng thay thế. `when(...).thenReturn(...)` thiết lập câu trả lời để SUT đi qua một nhánh nghiệp vụ cụ thể. Những cuộc gọi chưa stub trả về giá trị mặc định theo Mockito.
2. **Act:** chỉ gọi `sut.checkout(...)` trên **đối tượng thật**. Nếu mock luôn SUT rồi stub `checkout`, test chỉ chứng minh Mockito trả lại giá trị đã cấu hình, không kiểm tra logic của `CheckoutService`.
3. **Assert:** `assertEquals` và `assertThrows` kiểm tra các kết quả mà bên gọi quan sát được. Đây thường là phần ưu tiên trước.
4. **Verify khi cần:** `verify(payment).charge(...)` kiểm tra số tiền cần thu; `ArgumentCaptor` bắt `Receipt` do SUT tạo để kiểm tra dữ liệu gửi ra. Ở nhánh hết hàng, `verifyNoInteractions` chứng minh hai tác dụng phụ nguy hiểm không xảy ra.

Trong ca thành công, các đối số truyền cho `charge` là giá trị cụ thể. Khi đối số được tạo động, có thể dùng argument matcher (`eq`, `any`, `argThat`) hoặc `ArgumentCaptor`. Không cần dùng matcher hay captor chỉ để kiểm tra một giá trị đã có thể so sánh trực tiếp.

**Điểm cốt lõi:** mock nằm ở ranh giới phụ thuộc; lời khẳng định phải thể hiện hành vi của SUT. Một test không cần `verify` tất cả lời gọi chỉ vì Mockito cho phép làm vậy.

## 5. Mock, stub, fake, spy khác nhau thế nào?

**Test double** là tên chung cho các đối tượng thay thế được dùng trong kiểm thử. Các thuật ngữ dưới đây nói về **vai trò trong test**, còn Mockito là một thư viện có thể giúp hiện thực nhiều vai trò đó.

| Loại | Cách hoạt động | Dùng khi nào | Lưu ý |
| --- | --- | --- | --- |
| **Dummy** | Chỉ được truyền vào để đủ tham số, test không sử dụng hành vi của nó. | Tham số không liên quan đến ca kiểm thử. | Không nên tạo dummy nếu giá trị thật đơn giản hơn. |
| **Stub** | Trả dữ liệu/phản hồi đã định trước. | Cần cho SUT thấy "còn hàng", "không tìm thấy", lỗi từ cổng ngoài. | `when(...).thenReturn(...)` trên Mockito mock là một cách tạo stub. |
| **Fake** | Có logic đơn giản nhưng hoạt động thật, thường lưu trong bộ nhớ. | Thay repository bằng kho dữ liệu in-memory cho nhiều tình huống. | Fake có thể khác DB thật về transaction, constraint hoặc truy vấn. |
| **Mock** (theo vai trò kiểm tra tương tác) | Ghi nhận các lời gọi để test khẳng định một tương tác có ý nghĩa đã xảy ra. | Phải gửi sự kiện, thu tiền một lần, không gửi thông báo khi thất bại. | `verify` quá chi tiết làm test dễ vỡ khi refactor. |
| **Spy** | Bọc đối tượng thật, có thể gọi logic thật và đồng thời quan sát/stub một số phương thức. | Cần giữ phần lớn hành vi thật của một collaborator. | Phương thức thật có thể chạy và tạo tác dụng phụ; chỉ dùng khi có lý do rõ ràng. |

Ví dụ một đối tượng `@Mock StockGateway` **đóng vai stub** khi ta dùng `when(stock.isAvailable(...))`. Cũng là đối tượng Mockito đó, nếu test thêm `verify(stock).isAvailable(...)` thì nó **đóng vai mock để xác minh tương tác**. Bởi vậy, đừng kết luận rằng cứ tạo bằng `Mockito.mock()` là mục tiêu của test phải kiểm tra mọi lời gọi.

Một fake tồn kho có thể dùng một `Map<String, Integer>` thật trong bộ nhớ để trả lời `isAvailable`. Nó hữu ích khi nhiều test cần trạng thái tồn kho nhất quán, nhưng một stub trực tiếp thường rõ hơn cho đúng hai ca "còn hàng/hết hàng" ở ví dụ trên.

## 6. Chọn collaborator nào để thay thế?

Quy tắc thực hành: **giữ thật phần logic đơn giản mà ta cần kiểm chứng cùng SUT; thay thế ranh giới chậm, không xác định, khó điều khiển hoặc gây tác dụng phụ**.

| Collaborator | Lựa chọn thường hợp lý trong unit test | Lý do |
| --- | --- | --- |
| Bộ tính giá, formatter, validator thuần | Dùng thật | Nhanh, không I/O, góp phần kiểm tra hành vi xuyên suốt. |
| HTTP client, cổng thanh toán, dịch vụ gửi email | Mock/stub qua interface | Tránh mạng và tác dụng phụ; tạo được các nhánh lỗi. |
| Repository phụ thuộc DB thật | Mock/stub khi test service; DB kiểm thử khi test repository | Mỗi loại test nhắm vào một ranh giới khác nhau. |
| Đồng hồ hoặc nguồn số ngẫu nhiên | Tiêm `Clock.fixed(...)` hoặc nguồn có seed cố định | Có thể điều khiển kết quả bằng đối tượng thật, không bắt buộc mock. |
| Entity, record, DTO bất biến | Tạo đối tượng thật | So sánh giá trị trực tiếp giúp test dễ hiểu. |
| Collaborator có trạng thái phức tạp | Fake nếu hành vi in-memory đủ đáng tin | Cần kiểm thử tính nhất quán giữa nhiều thao tác. |

Ví dụ, test quy tắc "đơn đặt sau 17 giờ thì xử lý hôm sau" nên tiêm `java.time.Clock` cố định. Nếu để SUT tự gọi `LocalDateTime.now()`, test có thể thành công vào buổi sáng và thất bại vào buổi tối. Việc kiểm soát thời gian thường quan trọng hơn việc sử dụng thêm một mock.

## 7. Tránh kiểm thử quá sát cách triển khai

Hai ca test đều có thể "xanh", nhưng chỉ một ca thực sự bảo vệ hợp đồng nghiệp vụ:

| Test dễ vỡ | Test tập trung vào hành vi |
| --- | --- |
| `verify(stock, times(1)).isAvailable(...)` trong mọi test dù số lần gọi không quan trọng. | Kiểm tra kết quả checkout và việc **không thu tiền khi hết hàng**. |
| `InOrder` để bắt buộc từng bước tính giá, kiểm tra kho, ghi log theo thứ tự nội bộ. | Chỉ kiểm tra thứ tự nếu thứ tự là hợp đồng nghiệp vụ, ví dụ phải xác nhận thanh toán trước khi phát biên lai. |
| `verifyNoMoreInteractions` với tất cả collaborator sau mọi test. | Chỉ cấm một tương tác khi việc tương tác đó gây sai nghiệp vụ hoặc tác dụng phụ nguy hiểm. |
| Mock chính `CheckoutService` và stub `checkout` để trả về `"TX-09"`. | Tạo `new CheckoutService(...)`, stub collaborator, rồi gọi `checkout` thật. |
| Chụp và so sánh cả đối tượng phụ trợ chỉ vì có thể làm vậy. | So sánh các trường/giá trị quan trọng của hợp đồng gửi ra ngoài. |

Một thay đổi nội bộ như tách `PricePolicy` thành hai hàm, thêm cache tồn kho hoặc gộp bước tính tiền **không nên** buộc phải sửa test nếu kết quả và tác dụng phụ nghiệp vụ vẫn giữ nguyên. Trái lại, nếu thay đổi làm gửi biên lai sai số tiền, test phải thất bại.

Không phải xác minh tương tác nào cũng mong manh. `verify(payment).charge("C-01", 300_000L)` thể hiện một hợp đồng quan trọng: đúng khách hàng được thu đúng số tiền. Với hệ thống có retry/idempotency, số lần charge có thể là một phần hợp đồng; khi đó `times(1)` hoặc một phép kiểm tra chính xác tương đương là hợp lý. Cần dựa trên rủi ro nghiệp vụ để quyết định mức độ verify.

## 8. Cách tự xác định SUT và collaborator khi đọc code lạ

Lấy ví dụ một lớp service có constructor nhận năm phụ thuộc. Trước khi mở Mockito, hãy trả lời tuần tự:

1. **Hành vi cần bảo vệ là gì?** Viết một câu quan sát được: "Nếu hết hàng, khách không bị thu tiền".
2. **Ai chịu trách nhiệm quyết định hành vi đó?** Đối tượng/hàm chịu trách nhiệm là SUT của ca test.
3. **SUT gọi ra đâu?** Liệt kê phụ thuộc qua constructor và các lời gọi tĩnh, mạng, DB, đồng hồ, file, message broker.
4. **Phụ thuộc nào có thể chạy thật một cách ổn định?** Giữ chúng thật; tạo test double cho ranh giới cần kiểm soát.
5. **Test cần khẳng định điều gì?** Ưu tiên giá trị trả về, trạng thái và ngoại lệ; verify chỉ các tương tác tạo thành hợp đồng.

Nếu để kiểm thử một quy tắc đơn giản mà phải mock hàng chục đối tượng và cấu hình chuỗi `when(a.getB().getC()...)`, đó có thể là dấu hiệu SUT đang ôm quá nhiều trách nhiệm hoặc đang phụ thuộc sâu vào cấu trúc của collaborator. Cân nhắc trích một đối tượng nghiệp vụ thuần, định nghĩa interface ở ranh giới I/O hoặc chuyển sang một test tích hợp phù hợp hơn.

## Tự kiểm tra

**Tình huống A.** `RegistrationService` gọi `PasswordHasher` thuần, `UserRepository` lưu DB và `WelcomeEmailSender` gửi thư. Bạn muốn chứng minh email chỉ gửi sau khi tạo tài khoản thành công. Chọn SUT và collaborator nào?

**Gợi ý trả lời:** `RegistrationService` là SUT thật; `PasswordHasher` có thể dùng thật nếu nhanh, ổn định; `UserRepository` được stub để mô phỏng lưu thành công/thất bại; `WelcomeEmailSender` là mock để verify sự kiện gửi email hoặc xác minh không gửi khi thất bại. Với bài test cần chứng minh unique constraint hay transaction của DB, phải dùng test repository với cơ sở dữ liệu phù hợp.

**Tình huống B.** Bạn đã xác minh `checkout` trả về mã giao dịch chính xác. Có cần `verify` tất cả lời gọi tới `PricePolicy` không?

**Gợi ý trả lời:** Không. Việc gọi nội bộ `PricePolicy` bao nhiêu lần không phải hợp đồng của người mua. Hãy verify những tác dụng phụ có ý nghĩa như số tiền được thu và biên lai được gửi.

**Ghi nhớ:** SUT là hành vi thật đang được kiểm chứng; collaborator là những đối tượng nó dựa vào. Chọn test double theo **ranh giới và rủi ro**, rồi khẳng định **kết quả cùng những tương tác nghiệp vụ quan trọng**. Đây là nền tảng để sử dụng Mockito hiệu quả mà vẫn giữ được test vững khi refactor.
