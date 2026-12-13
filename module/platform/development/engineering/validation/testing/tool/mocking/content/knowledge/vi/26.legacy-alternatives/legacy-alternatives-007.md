# Chuyển kịch bản phù hợp sang Mockito hoặc test double tự viết

## 1. Mục tiêu: hiện đại hóa kiểm thử mà không thay đổi nghiệp vụ

Trong dự án Java lâu năm, unit test có thể dùng một hỗn hợp công cụ và kỹ thuật:

- Mock thủ công bằng class implements interface.
- Stub trả dữ liệu cố định.
- Fake repository lưu trong `HashMap`.
- Mockito mock và spy.
- Test sử dụng API record/replay từ công cụ khác.
- Framework can thiệp bytecode để mock static method hoặc constructor.
- Test integration kết nối một database thật, đôi khi được gọi nhầm là unit test.

Khi dự án chuyển sang JUnit Jupiter, cập nhật Java hoặc đơn giản muốn giảm thời gian bảo trì, câu hỏi thường là: **có nên chuyển toàn bộ test double sang Mockito không?**

Câu trả lời là **không**. Mockito phù hợp khi ta cần mô phỏng một collaborator và xác minh giao tiếp. Test double tự viết phù hợp khi cần trạng thái đơn giản, hành vi có quy tắc hoặc một fake được dùng xuyên nhiều thao tác nghiệp vụ. Một số thử nghiệm phải ở tầng integration, không thể chứng minh bằng mock. Trong code legacy, bước quan trọng nhất thường là **tạo một điểm thay thế dependency** để test chạy SUT thật, chứ không phải đổi tên API mocking.

Bài thuộc chương **Công cụ khác và mã cũ** của module **ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING**. Phạm vi module là thực hành test double và Mockito để cô lập phụ thuộc trong unit test Java, từ stubbing, argument matcher đến verify và ArgumentCaptor; phân biệt mock, stub, fake, spy; biết kiểm thử tương tác vừa đủ và tránh test dễ vỡ khi refactor. Chủ đề ở đây là **chuyển những kịch bản phù hợp sang Mockito hoặc test double tự viết**, vẫn bảo vệ hành vi đã tồn tại.

Sau bài, bạn có thể:

1. Phân loại test legacy theo **mục tiêu kiểm thử**, không theo tên công cụ.
2. Quyết định khi nào dùng Mockito mock, stub tự viết, fake in-memory, spy hoặc integration test.
3. Tạo **seam** để thay dependency mà không mock chính class cần kiểm thử.
4. Thực hiện migration theo từng kịch bản bằng **characterization test** và so sánh hành vi trước/sau.
5. Chuyển những test record/replay hoặc static/constructor mocking thành test phụ thuộc interface khi hợp lý.
6. Dùng `@Mock`, `when`, `verify` và `ArgumentCaptor` vừa đủ; không sao chép mọi lời gọi nội bộ.
7. Viết fake repository và fake inventory có state rõ ràng, được tạo mới cho mỗi test.
8. Nhận ra giới hạn transaction, idempotency, concurrency, thời gian và adapter thật mà unit test không thể chứng minh.

## 2. Từ “đổi framework” sang “đổi cách đặt ranh giới”

Hãy nhìn một test cũ có tên `shouldCreateOrder`. Nó khởi động database test, ghi bản ghi, gọi email client thử nghiệm và sau đó assert một cột trong bảng.

Có ít nhất ba mục tiêu khác nhau:

| Câu hỏi cần trả lời | Loại kiểm thử phù hợp | Double / công cụ |
| --- | --- | --- |
| Service có từ chối đơn sai hay không? | Unit test | SUT thật, mock/fake các phụ thuộc |
| Sau thanh toán thất bại, hàng đã giữ có được hoàn trả không? | Unit test với stateful fake hoặc mock | Fake inventory, Mockito payment |
| Lệnh ghi đơn có lưu chính xác qua JPA mapping và transaction không? | Integration test | Database test thật, không mock JPA để “chứng minh” mapping |
| Adapter HTTP có gửi đúng header và xử lý status code không? | Contract/integration test | HTTP stub server hoặc server thử nghiệm |
| Service chỉ gọi cổng thu tiền khi đủ hàng? | Unit test | Mockito `verify` / `never` hoặc fake ghi lịch sử |
| Hai lượt gọi phải chia sẻ state repository? | Unit test theo kịch bản | Fake in-memory rõ vòng đời |
| Mốc hết hạn token được tính đúng? | Unit test | Inject `Clock.fixed` |

Chuyển hết sang Mockito có thể khiến test nhanh hơn nhưng làm **mất bằng chứng về tích hợp thật**. Giữ tất cả ở tầng integration lại khiến các nhánh xử lý nhỏ trở nên chậm, khó dựng lỗi và khó debug.

Vì vậy, migration tốt **phân tầng**: bảo vệ logic nghiệp vụ bằng unit test, còn các tương tác vật lý cần thiết được giữ trong một tập integration/contract test độc lập.

### 2.1. Khái niệm seam

Một **seam** là chỗ code cho phép ta thay collaborator trong test mà không sửa core logic mỗi khi chạy thử.

Ví dụ:

~~~java
final class OrderService {
    private final PaymentGateway payments;

    OrderService(PaymentGateway payments) {
        this.payments = payments;
    }
}
~~~

Constructor injection là seam rõ ràng. Trong production, truyền adapter thanh toán thật. Trong test, truyền Mockito mock hoặc stub tự viết.

Ngược lại, nếu SUT tự gọi `new RealPaymentClient()` hoặc một static singleton khắp phương thức, test rất khó cô lập tác dụng ngoài mà không can thiệp bytecode.

### 2.2. Không nhầm seam với “mọi thứ đều phải interface”

Không phải mọi class đều cần interface chỉ để Mockito làm việc. Một class thuần thực hiện phép tính hoặc validation có thể được **khởi tạo thật** trong test. Interface hữu ích nhất tại **ranh giới hành vi có khả năng thay thế**: payment, repository, email, clock/ID generator, event publisher, external client.

Tạo hàng chục interface một method cho mọi helper private sẽ làm thiết kế phức tạp hơn mà không tăng độ tin cậy của test.

## 3. Phân biệt mock, stub, fake và spy trước khi quyết định

| Loại double | Đặc trưng | Ví dụ trong checkout | Lúc nên dùng |
| --- | --- | --- | --- |
| Stub | Cung cấp phản hồi được dựng sẵn | Cổng thanh toán trả `PAY-9` | Chỉ cần đầu vào cố định cho SUT |
| Mock theo nghĩa tương tác | Có cấu hình response và kiểm chứng lời gọi | `verify(payments).charge(...)` | Phải bảo vệ tác động ngoài hoặc hành vi không được phép |
| Fake | Implementation thay thế có quy tắc và state đơn giản | In-memory inventory, receipt repository | Nhiều bước cần cùng trạng thái nhất quán |
| Spy | Bao đối tượng thật, phần lớn method chạy thật | Spy một formatter thuần | Chỉ khi thực sự cần giữ một phần hành vi thật |
| Dummy | Đối tượng chỉ để lấp tham số không được dùng | Null-object/test fixture vô hại | Phụ thuộc không ảnh hưởng nhánh test |
| Adapter thật | Implementation nối hệ thống ngoài | JDBC, HTTP, message broker | Integration/contract test |

Mockito có thể tạo cả stub và mock tương tác; **tên loại double nói về vai trò trong test**, không nhất thiết về thư viện tạo ra nó. Một implementation tự viết có thể đóng vai trò stub trong một test, fake trong test khác.

### 3.1. Những tình huống Mockito là lựa chọn gọn nhất

- Phụ thuộc chỉ cần một response hoặc một exception cho một request.
- Muốn assert `charge` được gọi đúng order ID/amount.
- Muốn bảo đảm không gửi email khi input sai.
- Muốn dùng `ArgumentCaptor` kiểm tra payload được SUT tạo ra.
- Muốn dùng `InOrder` cho **thứ tự nghiệp vụ có ý nghĩa**.
- Nhánh lỗi của adapter khó tạo với instance thật.

Ví dụ:

~~~java
when(payments.charge(
        "ORD-7", new BigDecimal("30.00")))
        .thenReturn(new PaymentConfirmation("PAY-9"));

verify(payments).charge(
        "ORD-7", new BigDecimal("30.00"));
~~~

Nếu test không cần kiểm tra lịch sử lời gọi mà chỉ muốn có giá trị trả về cố định, một stub tự viết cũng hợp lý.

### 3.2. Những tình huống fake tự viết dễ hiểu hơn

- Cần thêm, tìm và đọc lại bản ghi qua nhiều thao tác trong cùng test.
- Cần thay đổi số lượng tồn kho sau reserve/release.
- Cần kịch bản “lần đầu lưu đơn, lần hai đọc lại đơn đã có”.
- Cần chứng minh bất biến trạng thái, không chỉ “method được gọi”.

Với fake, test có thể assert:

~~~java
assertEquals(3, inventory.available("BOOK-1"));
assertEquals(
        Optional.of(expectedReceipt),
        receipts.findByOrderId("ORD-7"));
~~~

Không cần dựng một chuỗi `when(repository.findById(...)).thenReturn(...)` để tái hiện một Map vốn rất dễ hiểu.

### 3.3. Khi nào không nên dùng spy

Spy giữ hành vi thật, nên có thể:

- Kết nối database hay HTTP không mong muốn.
- Gửi notification thật.
- Ghi file.
- Kích hoạt logic có state khó reset.

Không tạo spy của adapter production chỉ vì muốn “mock một method, chạy thật method khác”. Nếu được, tách dependency tại ranh giới có ý nghĩa và mock **port** ấy. Spy phù hợp hơn với logic thuần hoặc mã legacy chưa dễ refactor, khi tác dụng phụ được hiểu rõ.

## 4. Bảng quyết định migration theo tiêu chí

| Đặc điểm của kịch bản cũ | Lựa chọn ưu tiên | Điều cần giữ sau migration |
| --- | --- | --- |
| Service gọi một dependency đồng bộ trả giá trị | Mockito `@Mock` + `when/thenReturn` | Output, exception, đối số nghiệp vụ |
| Service gọi dependency gây tác động ngoài | Mockito + `verify/never` | Tác động đúng và tác động bị cấm |
| Repository in-memory phục vụ nhiều lần đọc/ghi | Fake tự viết | State nhất quán |
| Tồn kho được reserve rồi release khi lỗi | Fake inventory hoặc mock nếu chỉ quan tâm lời gọi | Hoàn trả trạng thái hoặc hợp đồng tương tác |
| API chỉ yêu cầu callback và trả `void` | Mockito `doAnswer` / captor | Callback success/failure, pending, completion |
| Code chỉ phụ thuộc `Instant.now()` | Inject `Clock` | Mốc trước/đúng/sau deadline |
| Static helper thuần, ổn định | Gọi method thật | Kết quả thuần, không cần mock |
| Code dựng client ngoài bằng `new` trong method | Tách adapter/constructor seam | Không làm I/O ngoài trong unit test |
| Test PowerMock/mockStatic trên global SDK | Ưu tiên adapter seam; scoped mock tạm nếu cần | Hành vi cũ và không rò rỉ instrumentation |
| Test cũ dựa vào DB transaction | Giữ integration test hoặc thay bằng test phân tầng | Bằng chứng về commit/mapping |
| Test có nhiều quy tắc state, dễ thành DSL mock phức tạp | Fake nhỏ có API minh bạch | Hợp đồng state, không tái tạo framework đầy đủ |
| Test hiện tại chạy ổn, không bị cản trở bởi nâng cấp | Có thể **giữ nguyên** | Không đổi chỉ để tăng số lượng Mockito test |

**Nguyên tắc:** chọn công cụ có mô hình hành vi đơn giản nhất nhưng vẫn bảo vệ được câu hỏi nghiệp vụ cần trả lời.

## 5. Đầu tiên hãy cố định hành vi bằng characterization test

Mã legacy đôi khi có hành vi không được viết thành tài liệu: mã lỗi, thứ tự xử lý hoặc nhánh validation. Khi refactor để tạo seam, một sự thay đổi tưởng tốt có thể làm sai hợp đồng hiện tại.

**Characterization test** quan sát và ghi lại **hành vi đang tồn tại** trước khi sửa. Nó khác việc khẳng định mọi hành vi cũ đều đúng; những điểm không rõ hoặc đáng ngờ phải được đánh dấu để xác nhận với người sở hữu nghiệp vụ.

Quy trình:

1. Liệt kê đầu vào có ý nghĩa: hợp lệ, không hợp lệ, biên, lỗi từ dependency.
2. Ghi nhận output, exception, state, tác dụng ngoài hiện có.
3. Tách những hành vi **được yêu cầu** khỏi hành vi chỉ là ngẫu nhiên của implementation.
4. Chọn một tập test ổn định để so sánh trước/sau migration.
5. Tạo seam **mà không đổi hợp đồng**; từng thay đổi có test phát hiện sai khác.
6. Chỉ sau khi migration ổn định mới sửa bug hoặc thay quy tắc nghiệp vụ theo yêu cầu riêng.

### 5.1. Không biến mọi bug cũ thành hợp đồng vĩnh viễn

Nếu code legacy thu tiền cả khi không đủ hàng, characterization test có thể ghi nhận bug, nhưng không nên đóng dấu nó là hành vi đúng. Ghi rõ:

- **Hành vi quan sát:** đã xảy ra trong hệ thống cũ.
- **Hợp đồng mong muốn:** quyết định từ product/domain.
- **Kế hoạch sửa:** migration trước hay đồng thời theo mức độ rủi ro.

Trong một đợt nâng cấp thư viện mocking, tốt nhất tránh trộn việc đổi framework với thay đổi chính sách sản phẩm nếu chưa có yêu cầu rõ ràng.

### 5.2. Không chỉ so sánh số lời gọi mock

Nếu test cũ verify theo đúng từng lệnh helper, migration sang Mockito có thể giữ nguyên độ giòn của test. Characterization cần ưu tiên **kết quả và tác động ngoài có ý nghĩa**:

~~~java
assertEquals(expectedReceipt, actual);
assertEquals(3, inventory.available("BOOK-1"));
verify(payments).charge("ORD-7", amount);
~~~

Không cần `verify` thứ tự tất cả mapper, logger, parser và helper nội bộ.

## 6. Nhận diện điểm kẹt trong code legacy

Một mẫu code trước khi tách seam:

~~~text
LegacyCheckout.checkout(command)
    -> gọi LegacyInventorySingleton.reserve(...) static
    -> new ProviderPaymentClient(config).charge(...)
    -> LegacyOrderDao.INSTANCE.insert(...)
    -> Instant.now() trực tiếp
    -> trả Receipt
~~~

Đây là **sơ đồ minh họa**, không phải API Java thực để copy chạy.

Vướng mắc chính:

- Phụ thuộc được khởi tạo **bên trong** SUT, test không truyền fake vào được.
- Singleton có thể giữ state giữa test, dẫn tới lỗi phụ thuộc thứ tự chạy.
- Static client thật có thể truy cập mạng, DB hoặc file.
- `Instant.now()` đưa thời gian thực vào kết quả.
- Method chứa cả nghiệp vụ lẫn I/O, khiến test phải can thiệp rộng.

Bước refactor có kiểm soát:

~~~mermaid
flowchart LR
    C["Caller"] --> S["CheckoutService thật"]
    S --> I["Inventory port"]
    S --> P["PaymentGateway port"]
    S --> R["ReceiptRepository port"]
    S --> T["Clock"]
    I -. "Unit test" .-> FI["Fake Inventory"]
    P -. "Unit test" .-> PM["Mockito mock"]
    R -. "Unit test" .-> FR["Fake Repository"]
    T -. "Unit test" .-> FC["Clock.fixed"]
    I -. "Production" .-> AI["Inventory adapter"]
    P -. "Production" .-> AP["Payment SDK adapter"]
    R -. "Production" .-> AR["DB adapter"]
~~~

Bên trong service, ta để các quyết định như **khi nào cần reserve, charge, save**. Các kết nối thực được đưa vào adapter phía ngoài.

### 6.1. Bọc client legacy thay vì rewrite SDK

Ví dụ:

~~~java
interface PaymentGateway {
    PaymentConfirmation charge(
            String orderId, BigDecimal amount);
}
~~~

Một adapter production có thể gọi SDK hiện tại:

~~~java
// Minh họa cấu trúc; LegacySdk là tên đại diện, không phải
// class thực nằm trong ví dụ compile của bài.
final class LegacyPaymentAdapter implements PaymentGateway {
    private final LegacySdk sdk;

    LegacyPaymentAdapter(LegacySdk sdk) {
        this.sdk = sdk;
    }

    @Override
    public PaymentConfirmation charge(
            String orderId, BigDecimal amount) {
        String paymentId = sdk.capture(orderId, amount);
        return new PaymentConfirmation(paymentId);
    }
}
~~~

Nếu adapter này phụ thuộc SDK thực, việc kiểm tra JSON mapping, headers, retry và status code thuộc **contract/integration test cho adapter**. Unit test `CheckoutService` chỉ cần `PaymentGateway`.

### 6.2. Bắt đầu từ constructor injection thay vì mock constructor

Thay:

~~~java
PaymentClient client = new PaymentClient();
client.charge(...);
~~~

bằng:

~~~java
private final PaymentGateway payments;

CheckoutService(PaymentGateway payments) {
    this.payments = Objects.requireNonNull(payments);
}
~~~

Khi chuyển đổi từng bước, có thể giữ constructor tương thích production thông qua composition root/factory hoặc cấu hình DI; không nên để test buộc SUT mỗi lần chạy phải biết API tạo mock.

## 7. Kịch bản xuyên suốt: checkout có trạng thái và thanh toán

Ta thiết kế một `CheckoutService` Java 17 để minh họa **kết hợp Mockito và test double tự viết**.

Các collaborator:

- `Inventory`: giữ/hoàn trả số lượng tồn kho. Unit test dùng **fake in-memory**.
- `ReceiptRepository`: tra/lưu biên nhận theo mã đơn. Unit test dùng **fake in-memory**.
- `PaymentGateway`: cổng thu tiền ngoài. Unit test dùng **Mockito mock**.
- `Clock`: nguồn thời gian ghi biên nhận. Unit test dùng **Clock.fixed** thật từ JDK.

### 7.1. Quy tắc nghiệp vụ được chọn cho ví dụ

1. Reject request nếu ID/SKU rỗng, số lượng không dương hoặc amount không dương.
2. Nếu mã đơn đã có biên nhận, trả biên nhận cũ; **không** giữ hàng hoặc charge thêm.
3. Nếu chưa có, giữ đủ hàng trước khi yêu cầu charge.
4. Nếu hết hàng, ném `OutOfStockException` và không charge.
5. Nếu cổng thanh toán báo `PaymentDeclinedException`, giải phóng hàng đã giữ, không lưu biên nhận.
6. Khi charge thành công, lưu `Receipt` bất biến với `paidAt` lấy từ `Clock`.
7. Trả đúng biên nhận đã lưu.

**Giới hạn:** `authorizedAmount` giả định đã được hệ thống upstream tin cậy/tính toán và kiểm tra; không để người dùng bên ngoài tự gửi amount để backend thu tiền mà không xác minh giá. Ví dụ tập trung vào lựa chọn test double, không triển khai toàn bộ quy trình định giá.

### 7.2. Tại sao chọn fake cho tồn kho và repository?

Với hai fake, kiểm thử có thể quan sát **state**:

- Sau checkout thành công, số hàng còn lại giảm.
- Khi thanh toán bị từ chối, lượng hàng trở lại như cũ.
- Khi cùng đơn được xử lý lại, biên nhận tồn tại được đọc lại và không charge lần nữa.

Nếu dùng Mockito mock cho hai cổng này, test phải tự mô phỏng state bằng nhiều stubbing, làm setup dài và dễ sai. Fake đơn giản biểu diễn hợp đồng tự nhiên hơn.

### 7.3. Tại sao chọn Mockito cho payment?

Payment là tác động ngoài mang rủi ro. Unit test muốn:

- Cung cấp một `PaymentConfirmation` cố định.
- Mô phỏng exception từ chối.
- Assert đúng `orderId` và `authorizedAmount`.
- Cấm `charge` khi chưa có hàng hoặc request sai.
- Bảo vệ không thu tiền lại khi một order đã có receipt.

Mockito cung cấp `when(...).thenReturn`, `thenThrow` và `verify/never/times` gọn hơn một fake payment có nhiều cờ.

### 7.4. Hai luồng chính

~~~mermaid
flowchart TD
    A["checkout(command)"] --> V{"Input hợp lệ?"}
    V -- "Không" --> X["IllegalArgumentException"]
    V -- "Có" --> R["Repo tìm Receipt theo orderId"]
    R --> EX{"Đã tồn tại?"}
    EX -- "Có" --> OLD["Trả receipt cũ, không charge"]
    EX -- "Chưa" --> I["Inventory.reserve"]
    I --> ST{"Còn đủ hàng?"}
    ST -- "Không" --> OUT["OutOfStockException"]
    ST -- "Có" --> P["PaymentGateway.charge"]
    P --> PC{"Provider từ chối?"}
    PC -- "Có" --> REL["Inventory.release"]
    REL --> FAIL["Ném PaymentDeclinedException"]
    PC -- "Không" --> T["Clock.instant"]
    T --> SAVE["ReceiptRepository.save"]
    SAVE --> OK["Trả Receipt"]
~~~

Trong service ví dụ, **chỉ lỗi PaymentDeclinedException** được bù trừ ngay. Các lỗi như timeout thanh toán có trạng thái chưa rõ, save failure hoặc lỗi release đòi hỏi chính sách riêng. Không sao chép kịch bản tối giản này như một giao dịch production hoàn chỉnh.

## 8. Mã Java 17 đầy đủ của SUT

Tạo `src/main/java/com/example/checkout/CheckoutService.java`:

~~~java
package com.example.checkout;

import java.math.BigDecimal;
import java.time.Clock;
import java.time.Instant;
import java.util.Objects;
import java.util.Optional;

public final class CheckoutService {
    private final Inventory inventory;
    private final PaymentGateway payments;
    private final ReceiptRepository receipts;
    private final Clock clock;

    public CheckoutService(
            Inventory inventory,
            PaymentGateway payments,
            ReceiptRepository receipts,
            Clock clock) {
        this.inventory = Objects.requireNonNull(inventory);
        this.payments = Objects.requireNonNull(payments);
        this.receipts = Objects.requireNonNull(receipts);
        this.clock = Objects.requireNonNull(clock);
    }

    public Receipt checkout(CheckoutCommand command) {
        if (command == null
                || command.orderId() == null
                || command.orderId().isBlank()
                || command.sku() == null
                || command.sku().isBlank()
                || command.quantity() <= 0
                || command.authorizedAmount() == null
                || command.authorizedAmount().signum() <= 0) {
            throw new IllegalArgumentException(
                    "Invalid checkout request");
        }

        Optional<Receipt> existing =
                receipts.findByOrderId(command.orderId());

        if (existing.isPresent()) {
            // Nghiệp vụ không charge lại đơn đã hoàn tất.
            return existing.get();
        }

        boolean reserved = inventory.reserve(
                command.sku(), command.quantity());

        if (!reserved) {
            throw new OutOfStockException(command.sku());
        }

        PaymentConfirmation payment;
        try {
            payment = Objects.requireNonNull(
                    payments.charge(
                            command.orderId(),
                            command.authorizedAmount()),
                    "Missing payment confirmation");
        } catch (PaymentDeclinedException declined) {
            inventory.release(
                    command.sku(), command.quantity());
            throw declined;
        }

        if (payment.paymentId() == null
                || payment.paymentId().isBlank()) {
            throw new IllegalStateException(
                    "Payment ID is required");
        }

        Instant paidAt = clock.instant();

        Receipt receipt = new Receipt(
                command.orderId(),
                command.sku(),
                command.quantity(),
                command.authorizedAmount(),
                paidAt,
                payment.paymentId());

        receipts.save(receipt);
        return receipt;
    }
}

record CheckoutCommand(
        String orderId,
        String sku,
        int quantity,
        BigDecimal authorizedAmount) {}

record PaymentConfirmation(String paymentId) {}

record Receipt(
        String orderId,
        String sku,
        int quantity,
        BigDecimal amount,
        Instant paidAt,
        String paymentId) {}

interface Inventory {
    boolean reserve(String sku, int quantity);
    void release(String sku, int quantity);
}

interface PaymentGateway {
    PaymentConfirmation charge(
            String orderId, BigDecimal amount);
}

interface ReceiptRepository {
    Optional<Receipt> findByOrderId(String orderId);
    void save(Receipt receipt);
}

final class OutOfStockException extends RuntimeException {
    OutOfStockException(String sku) {
        super("Out of stock: " + sku);
    }
}

final class PaymentDeclinedException extends RuntimeException {
    PaymentDeclinedException(String message) {
        super(message);
    }
}
~~~

Các interface/record package-private nằm cùng file với `public class CheckoutService` để bài tự chứa và dùng được với Java 17. Trong production, tách chúng thành các file riêng theo module nếu có nhu cầu tái sử dụng.

### 8.1. SUT phải là lớp thật

Không viết:

~~~java
CheckoutService service = mock(CheckoutService.class);
when(service.checkout(command)).thenReturn(expected);
~~~

Test như vậy chỉ chứng minh Mockito trả dữ liệu được stub. Nó không chạy validation, tra receipt, giữ hàng, charge, release hay save.

Thay vào đó:

~~~java
CheckoutService service = new CheckoutService(
        fakeInventory, paymentMock, fakeRepository, fixedClock);
~~~

Bất kỳ bug nào trong luồng thực của `CheckoutService` đều có thể được test phát hiện.

### 8.2. Biên giới mà ví dụ chưa bảo vệ

Để tránh hiểu nhầm, ví dụ **không** giải quyết đầy đủ:

- Hai checkout đồng thời cùng order ID.
- Timeout không biết provider đã charge hay chưa.
- Charge thành công nhưng save thất bại.
- Receipt có payment ID không hợp lệ khiến quy trình dừng sau khi reserve.
- Process crash giữa charge và ghi biên nhận.
- Hoàn trả hàng khi `release` cũng ném lỗi.

Các vấn đề này đòi hỏi transaction, idempotency key, reconciliation hoặc state machine production. Một fake đơn giản và một Mockito mock không tự chứng minh giao dịch phân tán đúng.

## 9. Gradle, JUnit Jupiter và Mockito 5

Ví dụ `build.gradle` theo Groovy DSL, Java 17:

~~~groovy
plugins {
    id 'java'
}

repositories {
    mavenCentral()
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

dependencies {
    testImplementation platform('org.junit:junit-bom:5.11.4')
    testImplementation 'org.junit.jupiter:junit-jupiter'
    testImplementation 'org.mockito:mockito-junit-jupiter:5.15.2'
    testRuntimeOnly 'org.junit.platform:junit-platform-launcher'
}

tasks.named('test', Test) {
    useJUnitPlatform()
}
~~~

Đây là cấu hình **cố định để minh họa**, không phải tuyên bố phiên bản mới nhất. Nếu đang dùng Spring Boot BOM, nên dùng bộ phiên bản Mockito/JUnit tương thích do dự án quản lý, không ghim riêng Mockito theo ví dụ mà gây lệch dependency.

Cấu trúc:

~~~text
src/
├── main/java/com/example/checkout/
│   └── CheckoutService.java
└── test/java/com/example/checkout/
    └── CheckoutServiceTest.java
~~~

Chạy theo class:

~~~powershell
# Windows PowerShell
.\gradlew.bat test --tests "com.example.checkout.CheckoutServiceTest"
~~~

~~~bash
# Linux/macOS
./gradlew test --tests 'com.example.checkout.CheckoutServiceTest'
~~~

Tất cả fake và test được đặt trong `CheckoutServiceTest.java`; không cần database, mạng, payment SDK hay Mockito static interception.

## 10. Tự viết fake inventory có trạng thái

Một fake không nhất thiết phải có hệ thống lưu trữ phức tạp. Với unit test `CheckoutService`, ta cần đúng ba hành vi:

1. Khởi tạo tồn kho cho SKU.
2. `reserve` chỉ thành công nếu lượng khả dụng đủ; nếu thành công, giảm số lượng.
3. `release` trả số lượng về tồn kho.

Một implementation test:

~~~java
final class InMemoryInventory implements Inventory {
    private final Map<String, Integer> available =
            new HashMap<>();

    InMemoryInventory(String sku, int initialQuantity) {
        available.put(sku, initialQuantity);
    }

    @Override
    public boolean reserve(String sku, int quantity) {
        int current = available.getOrDefault(sku, 0);

        if (quantity <= 0 || current < quantity) {
            return false;
        }

        available.put(sku, current - quantity);
        return true;
    }

    @Override
    public void release(String sku, int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException(
                    "Release quantity must be positive");
        }

        available.merge(sku, quantity, Integer::sum);
    }

    int available(String sku) {
        return available.getOrDefault(sku, 0);
    }
}
~~~

Đoạn code được đặt cùng file test đầy đủ ở mục 12, nơi đã có import `Map` và `HashMap`.

### 10.1. Fake có state nhưng không phải database thật

Fake này giúp test một quy tắc như:

~~~java
assertEquals(5, inventory.available("BOOK-1"));

service.checkout(command);

assertEquals(3, inventory.available("BOOK-1"));
~~~

Sau một PaymentDeclinedException:

~~~java
assertEquals(5, inventory.available("BOOK-1"));
~~~

Đó là **assertion trạng thái**, không phải `verify(inventory).release(...)`. Nó bảo vệ “đã hoàn trả số lượng” chứ không chỉ “đã gọi tên method release”.

**Giới hạn:** fake dùng `HashMap`, không an toàn khi nhiều thread cùng reserve; không mô phỏng lock, isolation, persistence, restart hoặc transaction. Không thể lấy kết quả test này làm bằng chứng hai đơn đồng thời không bán vượt tồn kho.

### 10.2. Không phát triển fake thành một sản phẩm phụ

Nếu phải thêm hàng chục flag như `simulateDeadlock`, `forceRollback`, `networkLatency`, `failOnThirdCall` vào fake, có thể bạn đang tái tạo cả hệ thống thật trong test.

Khi fake trở nên nặng, xem lại câu hỏi:

- Unit test chỉ cần **mock response** đơn giản?
- Nghiệp vụ thật đòi hỏi **integration test** với engine SQL/transaction?
- Có nên tách fake thành đối tượng nhỏ với một hợp đồng cụ thể?

Fake tốt thường có code **ít hơn đáng kể** so với implementation production và phản ánh đúng vài quy tắc được dùng trong test.

## 11. Tự viết fake receipt repository

Mục tiêu repository fake là **lưu, tìm và lấy lại cùng Receipt** trong một kịch bản. Nó không cố mô phỏng SQL, index, transaction hoặc ORM.

~~~java
final class InMemoryReceiptRepository
        implements ReceiptRepository {

    private final Map<String, Receipt> rows =
            new HashMap<>();

    @Override
    public Optional<Receipt> findByOrderId(String orderId) {
        return Optional.ofNullable(rows.get(orderId));
    }

    @Override
    public void save(Receipt receipt) {
        Objects.requireNonNull(receipt);

        Receipt previous = rows.putIfAbsent(
                receipt.orderId(), receipt);

        if (previous != null) {
            throw new IllegalStateException(
                    "Duplicate order ID");
        }
    }
}
~~~

Tại sao không stub repository bằng Mockito ở mọi test?

~~~java
when(receipts.findByOrderId("ORD-7"))
        .thenReturn(Optional.empty())
        .thenReturn(Optional.of(expectedReceipt));
~~~

Kiểu stubbing liên tiếp ở trên làm test **quy định số lượt đọc và thứ tự đọc**. Nếu SUT refactor để tránh đọc repository lặp hoặc đọc từ cache hợp lệ, test có thể fail không cần thiết.

Với fake, test gọi checkout lần đầu để lưu, rồi gọi lần hai; fake tự mang state đúng theo hợp đồng. Mockito vẫn được dùng ở cổng payment để bảo vệ quy tắc **không charge trùng**.

### 11.1. Receipt là record bất biến

`Receipt` là một Java record chứa `BigDecimal`, `Instant` và `String`, các kiểu thường được dùng theo cách bất biến trong ví dụ. Sau khi lưu, test không cần xử lý chuyện object bị sửa sau lời gọi.

Nếu domain có entity mutable và fake lưu **tham chiếu**, test có thể vô tình quan sát thay đổi nội bộ mà database thật sẽ không xử lý giống vậy. Khi cần mô phỏng save/load semantics của persistence, phải quyết định rõ copy, identity, versioning và round-trip. Không xem fake `HashMap` là tương đương JPA.

### 11.2. “Idempotency” trong demo không tương đương production

Fake lưu receipt theo order ID nên một lần checkout lặp lại trên **cùng service + fake** có thể trả kết quả cũ và không charge thêm.

Nhưng một hệ thống production có nhiều instance, DB transaction và payment provider có thể gặp race: hai request cùng lúc đều thấy chưa có receipt rồi cùng charge. Unit test của bài chỉ chứng minh **nhánh tuần tự**; để bảo vệ idempotency thật, cần unique key, durable request state, payment idempotency key và test concurrency/integration riêng.

## 12. Bộ test đầy đủ: Mockito cho payment, fake cho state

Tạo `src/test/java/com/example/checkout/CheckoutServiceTest.java`:

~~~java
package com.example.checkout;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertSame;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

import java.math.BigDecimal;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.HashMap;
import java.util.Map;
import java.util.Objects;
import java.util.Optional;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class CheckoutServiceTest {
    @Mock
    PaymentGateway payments;

    private InMemoryInventory inventory;
    private InMemoryReceiptRepository receipts;
    private CheckoutService service;

    private static final Instant FIXED_TIME =
            Instant.parse("2030-05-01T10:00:00Z");

    private static final BigDecimal AMOUNT =
            new BigDecimal("30.00");

    @BeforeEach
    void setUp() {
        // Fake và SUT đều mới cho từng test.
        inventory = new InMemoryInventory("BOOK-1", 5);
        receipts = new InMemoryReceiptRepository();

        Clock clock =
                Clock.fixed(FIXED_TIME, ZoneOffset.UTC);

        service = new CheckoutService(
                inventory, payments, receipts, clock);
    }

    private CheckoutCommand command() {
        return new CheckoutCommand(
                "ORD-7", "BOOK-1", 2, AMOUNT);
    }

    @Test
    void successfulCheckoutSavesReceiptAndReservesStock() {
        when(payments.charge("ORD-7", AMOUNT))
                .thenReturn(new PaymentConfirmation("PAY-9"));

        Receipt actual = service.checkout(command());

        Receipt expected = new Receipt(
                "ORD-7",
                "BOOK-1",
                2,
                AMOUNT,
                FIXED_TIME,
                "PAY-9");

        assertEquals(expected, actual);
        assertEquals(3, inventory.available("BOOK-1"));
        assertEquals(
                Optional.of(expected),
                receipts.findByOrderId("ORD-7"));

        verify(payments).charge("ORD-7", AMOUNT);
    }

    @Test
    void repeatedCheckoutDoesNotChargeTwice() {
        when(payments.charge("ORD-7", AMOUNT))
                .thenReturn(new PaymentConfirmation("PAY-9"));

        Receipt first = service.checkout(command());
        Receipt second = service.checkout(command());

        assertSame(first, second);
        assertEquals(3, inventory.available("BOOK-1"));

        verify(payments, times(1))
                .charge("ORD-7", AMOUNT);
    }

    @Test
    void soldOutDoesNotCallPayment() {
        CheckoutCommand largeOrder =
                new CheckoutCommand(
                        "ORD-7", "BOOK-1", 7, AMOUNT);

        OutOfStockException error = assertThrows(
                OutOfStockException.class,
                () -> service.checkout(largeOrder));

        assertEquals("Out of stock: BOOK-1",
                error.getMessage());

        assertEquals(5, inventory.available("BOOK-1"));
        assertEquals(
                Optional.empty(),
                receipts.findByOrderId("ORD-7"));

        verifyNoInteractions(payments);
    }

    @Test
    void declinedPaymentRestoresReservedStock() {
        PaymentDeclinedException failure =
                new PaymentDeclinedException(
                        "Card declined");

        when(payments.charge("ORD-7", AMOUNT))
                .thenThrow(failure);

        PaymentDeclinedException observed = assertThrows(
                PaymentDeclinedException.class,
                () -> service.checkout(command()));

        assertSame(failure, observed);
        assertEquals(5, inventory.available("BOOK-1"));
        assertEquals(
                Optional.empty(),
                receipts.findByOrderId("ORD-7"));

        verify(payments).charge("ORD-7", AMOUNT);
    }

    @Test
    void invalidRequestNeverTouchesDependencies() {
        CheckoutCommand invalid =
                new CheckoutCommand(
                        "ORD-7", "BOOK-1", 0, AMOUNT);

        assertThrows(
                IllegalArgumentException.class,
                () -> service.checkout(invalid));

        assertEquals(5, inventory.available("BOOK-1"));
        assertEquals(
                Optional.empty(),
                receipts.findByOrderId("ORD-7"));
        verifyNoInteractions(payments);
    }

    @Test
    void nonPositiveAuthorizedAmountIsRejected() {
        CheckoutCommand invalidAmount =
                new CheckoutCommand(
                        "ORD-7", "BOOK-1", 2,
                        BigDecimal.ZERO);

        assertThrows(
                IllegalArgumentException.class,
                () -> service.checkout(invalidAmount));

        assertEquals(5, inventory.available("BOOK-1"));
        verifyNoInteractions(payments);
    }

    @Test
    void existingReceiptWorksEvenWhenNoStockRemains() {
        Receipt previous = new Receipt(
                "ORD-7",
                "BOOK-1",
                2,
                AMOUNT,
                FIXED_TIME.minusSeconds(60),
                "PAY-OLD");

        receipts.save(previous);

        Receipt actual = service.checkout(command());

        assertSame(previous, actual);
        assertEquals(5, inventory.available("BOOK-1"));
        verifyNoInteractions(payments);
    }
}

final class InMemoryInventory implements Inventory {
    private final Map<String, Integer> available =
            new HashMap<>();

    InMemoryInventory(String sku, int initialQuantity) {
        available.put(sku, initialQuantity);
    }

    @Override
    public boolean reserve(String sku, int quantity) {
        int current = available.getOrDefault(sku, 0);

        if (quantity <= 0 || current < quantity) {
            return false;
        }

        available.put(sku, current - quantity);
        return true;
    }

    @Override
    public void release(String sku, int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException(
                    "Release quantity must be positive");
        }

        available.merge(sku, quantity, Integer::sum);
    }

    int available(String sku) {
        return available.getOrDefault(sku, 0);
    }
}

final class InMemoryReceiptRepository
        implements ReceiptRepository {

    private final Map<String, Receipt> rows =
            new HashMap<>();

    @Override
    public Optional<Receipt> findByOrderId(String orderId) {
        return Optional.ofNullable(rows.get(orderId));
    }

    @Override
    public void save(Receipt receipt) {
        Objects.requireNonNull(receipt);

        Receipt previous = rows.putIfAbsent(
                receipt.orderId(), receipt);

        if (previous != null) {
            throw new IllegalStateException(
                    "Duplicate order ID");
        }
    }
}
~~~

Bộ test gồm **bảy kịch bản**. Chỉ cổng thanh toán được mock bằng Mockito; tồn kho và receipt repository là fake tự viết. `Clock.fixed` làm thời gian trong receipt ổn định.

### 12.1. Khi nào verify, khi nào assert state?

Trong `successfulCheckoutSavesReceiptAndReservesStock`:

~~~java
assertEquals(expected, actual);
assertEquals(3, inventory.available("BOOK-1"));
assertEquals(
        Optional.of(expected),
        receipts.findByOrderId("ORD-7"));

verify(payments).charge("ORD-7", AMOUNT);
~~~

Mỗi assertion bảo vệ một phần khác của hợp đồng:

- `assertEquals(expected, actual)`: output của SUT.
- `inventory.available`: state bị thay đổi đúng.
- `receipts.findByOrderId`: dữ liệu đã được fake lưu.
- `verify(payments)`: đúng một yêu cầu charge có order ID và amount mong muốn.

**Không cần mock inventory chỉ để verify `reserve`** nếu mục tiêu thật sự là số lượng tồn kho đúng sau thao tác.

### 12.2. Test retry dùng state thật của fake

Trong `repeatedCheckoutDoesNotChargeTwice`, lượt đầu lưu biên nhận vào fake repository. Lượt hai tự đọc lại record, không cần viết kịch bản `thenReturn(empty, present)`.

Mockito chỉ được dùng để kiểm tra **không charge hai lần**. Đây là minh họa rõ về việc **mỗi dependency có thể dùng một loại double khác nhau** trong cùng test.

### 12.3. Test decline kiểm tra compensation

Khi gateway ném `PaymentDeclinedException`, SUT giải phóng hàng. Test assert số lượng từ 5 trở lại 5 và repository vẫn rỗng.

Nếu chỉ viết:

~~~java
verify(inventory).release("BOOK-1", 2);
~~~

thì muốn chạy được phải thay fake inventory bằng Mockito mock. Nhưng lúc ấy test chỉ chứng minh method được gọi, chưa chứng minh phép cộng tồn kho được xử lý hợp lý theo fake. Lựa chọn tùy câu hỏi: **interaction** hay **state**.

### 12.4. Không thiết lập stub payment ở @BeforeEach

Test sold-out, input sai và đơn đã tồn tại **không phải gọi thanh toán**. Nếu bạn stub payment trong setup chung, Mockito strict stubbing có thể báo `UnnecessaryStubbingException`. Vì vậy bộ test chỉ `when(payments.charge(...))` tại những test thực sự đi qua nhánh charge.

### 12.5. Test này bảo vệ hành vi tuần tự

Các fake dùng `HashMap`, không có lock. `repeatedCheckoutDoesNotChargeTwice` không chứng minh hai request đồng thời với cùng order ID sẽ chỉ charge một lần. Hãy giữ kết luận kỹ thuật đúng phạm vi test; các bất biến phân tán cần thiết kế và kiểm thử ở tầng phù hợp.

## 13. Khi không cần Mockito: stub payment tự viết

Giả sử dự án muốn một unit test **không phụ thuộc Mockito**, hoặc chỉ có một cổng đơn giản được tái sử dụng trong nhiều ví dụ. Ta có thể tự viết stub:

~~~java
final class StubPaymentGateway implements PaymentGateway {
    int calls;
    String lastOrderId;
    BigDecimal lastAmount;

    PaymentConfirmation nextResponse =
            new PaymentConfirmation("PAY-9");

    RuntimeException nextFailure;

    @Override
    public PaymentConfirmation charge(
            String orderId, BigDecimal amount) {
        calls++;
        lastOrderId = orderId;
        lastAmount = amount;

        if (nextFailure != null) {
            throw nextFailure;
        }

        return nextResponse;
    }
}
~~~

Ví dụ dùng cùng `InMemoryInventory`, `InMemoryReceiptRepository`:

~~~java
StubPaymentGateway payments = new StubPaymentGateway();
InMemoryInventory inventory =
        new InMemoryInventory("BOOK-1", 5);
InMemoryReceiptRepository receipts =
        new InMemoryReceiptRepository();

Clock clock = Clock.fixed(
        Instant.parse("2030-05-01T10:00:00Z"),
        ZoneOffset.UTC);

CheckoutService service = new CheckoutService(
        inventory, payments, receipts, clock);

Receipt actual = service.checkout(new CheckoutCommand(
        "ORD-7", "BOOK-1", 2,
        new BigDecimal("30.00")));

assertEquals("PAY-9", actual.paymentId());
assertEquals(1, payments.calls);
assertEquals("ORD-7", payments.lastOrderId);
assertEquals(new BigDecimal("30.00"), payments.lastAmount);
~~~

Đặt stub này trong source test nếu muốn thực hành. Ví dụ trên là **một đoạn trong test**; cần import các lớp `Clock`, `Instant`, `ZoneOffset`, `BigDecimal` và static `assertEquals` như ở bộ test đầy đủ.

### 13.1. So sánh hai cách

| Tiêu chí | Mockito payment mock | StubPaymentGateway tự viết |
| --- | --- | --- |
| Phản hồi cố định | `when(...).thenReturn(...)` | Gán `nextResponse` |
| Mô phỏng exception | `thenThrow(error)` | Gán `nextFailure` |
| Kiểm tra gọi đúng lần | `verify(payments, times(n))` | Assert `calls` |
| Kiểm tra đối số | `verify(payments).charge(id, amount)` | Assert `lastOrderId/lastAmount` |
| Nhiều method / nhiều nhánh | Linh hoạt, ít code fixture | Có thể nhanh chóng phình to |
| Phụ thuộc Mockito | Có | Không |
| Khả năng đọc với team mới | Tốt nếu biết Mockito | Tốt nếu stub thật sự nhỏ |
| Test dễ vỡ nếu kiểm tra quá nhiều interaction | Có thể | Cũng có thể |

Không phải stub tự viết luôn tốt hơn Mockito, hoặc ngược lại. **Độ rõ ràng của test và số lượng hành vi cần mô phỏng** mới là tiêu chí.

### 13.2. Đừng viết lại một Mockito framework mini

Nếu `StubPaymentGateway` phát triển thành:

~~~java
when("charge").withArgs(...).returnValue(...);
expect("charge").atLeast(2).inOrder(...);
verifyNoOtherCalls();
~~~

thì bạn đang tự tái tạo matcher, stubbing và verification. Khi test đã cần những năng lực ấy, Mockito thường là lựa chọn duy trì tốt hơn.

### 13.3. Stub có thể giữ state nhưng không phải fake production

`StubPaymentGateway` chỉ ghi lần gọi cuối và một số lượng call. Nó **không mô phỏng hệ thống thanh toán**, không có ledger và không đảm bảo chống charge trùng. Test dựa vào nó cần hiểu rõ phạm vi.

Nếu muốn kiểm tra ledger in-memory thật có hành vi, đó sẽ là một fake phức tạp hơn; chỉ làm khi giả lập state thực sự giúp trả lời câu hỏi nghiệp vụ.

## 14. Chuyển một test thuần tương tác sang Mockito

Giả sử test cũ tự đếm lời gọi trên một dependency:

~~~java
final class CountingNotifier implements Notifier {
    int calls;
    String lastMessage;

    @Override
    public void send(String message) {
        calls++;
        lastMessage = message;
    }
}
~~~

Khi mục tiêu chỉ là “notifier phải nhận đúng một thông điệp”, Mockito rõ hơn:

~~~java
Notifier notifier = mock(Notifier.class);

NotificationService service =
        new NotificationService(notifier);

service.notifyCustomer("ORD-7");

verify(notifier).send("Order ORD-7 created");
~~~

Đoạn này minh họa thiết kế; `Notifier` và `NotificationService` không thuộc ví dụ compile của checkout ở mục 8.

### 14.1. Không đổi mọi CountingFake sang mock ngay lập tức

Nếu CountingNotifier còn lưu lịch sử và một số test cần assert **tập các sự kiện có quy tắc** theo nhiều lần gửi, fake có thể phù hợp hơn.

Nếu test chỉ assert `calls == 1` và `lastMessage`, việc thay fake bằng Mockito có thể giảm code boilerplate. Đây là **chuyển đổi có chọn lọc**, không phải bắt buộc mọi fake biến mất khỏi repository.

## 15. Cách nhìn đúng với record/replay từ công cụ legacy

Một số thư viện mocking có phong cách **record → replay → verify**:

~~~text
Record expectations:
  payment.charge("ORD-7", 30.00) returns PAY-9

Replay mode:
  call service.checkout(command)

Verify expectations:
  required interaction occurred
~~~

Mockito thường sắp xếp code theo **Arrange → Act → Assert/Verify**:

~~~java
// Arrange
when(payments.charge("ORD-7", AMOUNT))
        .thenReturn(new PaymentConfirmation("PAY-9"));

// Act
Receipt receipt = service.checkout(command());

// Assert
assertEquals("PAY-9", receipt.paymentId());
verify(payments).charge("ORD-7", AMOUNT);
~~~

**Đừng dịch máy móc “expectation nào cũng phải được verify”.** Một test EasyMock/JMockit/JMock cũ có thể đang ép đúng thứ tự từng lời gọi vì cú pháp framework hoặc thói quen nhóm. Khi chuyển sang Mockito, hãy hỏi quan hệ đó có thuộc **hợp đồng nghiệp vụ** hay không.

### 15.1. Khi nào cần InOrder?

Nếu rule là “giữ hàng trước khi thu tiền”, hai thao tác có ý nghĩa cần verify thứ tự. Với fake inventory trong ví dụ, ta assert state thay vì verify method của fake. Nếu test orchestration thực sự muốn dùng `InOrder`, có thể dùng **Mockito mock cho inventory** trong một test chuyên biệt:

~~~java
Inventory inventory = mock(Inventory.class);
PaymentGateway payments = mock(PaymentGateway.class);
ReceiptRepository receipts = mock(ReceiptRepository.class);

when(receipts.findByOrderId("ORD-7"))
        .thenReturn(Optional.empty());
when(inventory.reserve("BOOK-1", 2))
        .thenReturn(true);
when(payments.charge("ORD-7", AMOUNT))
        .thenReturn(new PaymentConfirmation("PAY-9"));

CheckoutService service = new CheckoutService(
        inventory,
        payments,
        receipts,
        Clock.fixed(FIXED_TIME, ZoneOffset.UTC));

service.checkout(command());

InOrder order = inOrder(inventory, payments, receipts);
order.verify(inventory).reserve("BOOK-1", 2);
order.verify(payments).charge("ORD-7", AMOUNT);
order.verify(receipts).save(any(Receipt.class));
~~~

Đây là đoạn **đặt bên trong một test class đã có `AMOUNT`, `FIXED_TIME` và `command()`**; cần static import `mock`, `inOrder`, `any` và các matcher tương ứng. Nó minh họa test chuyên kiểm tra orchestration, không thay thế fake-state tests ở mục 12.

### 15.2. InOrder không chứng minh transaction commit

`order.verify(receipts).save(...)` chỉ xác minh mock nhận lời gọi, **không chứng minh** database đã commit. Với yêu cầu transaction, phải dùng integration test hoặc thiết kế outbox/transaction phù hợp.

### 15.3. Đừng dùng verifyNoMoreInteractions như phản xạ

Một test record/replay cũ có thể fail nếu thêm logging, cache hoặc telemetry. Khi chuyển, tránh:

~~~java
verifyNoMoreInteractions(allMocks);
~~~

trừ khi **không có tương tác nào khác** là một yêu cầu thực sự. Nếu đã assert kết quả và cấm các tác động sai quan trọng, việc “khóa mọi invocation” có thể khiến test mong manh.

## 16. Chuyển test phụ thuộc static method: seam trước, static mock khi cần

Trong code legacy, có thể gặp:

~~~java
boolean enabled = LegacyFlags.enabled("new-checkout");
~~~

Lời gọi static tự nó không phải vấn đề nếu đây là **hàm thuần**, không có tác dụng ngoài và không cần kiểm soát trạng thái. Nhưng một static method đọc môi trường, database, mạng hoặc global mutable state khiến unit test khó quyết định nhánh.

### 16.1. Hướng ưu tiên: đưa quyết định vào một port

Tạo một abstraction rất nhỏ tại ranh giới:

~~~java
interface FeatureFlags {
    boolean enabled(String key);
}
~~~

Adapter production gọi legacy static method:

~~~java
// LegacyFlags là API giả định có sẵn ở dự án cũ.
final class LegacyFeatureFlags implements FeatureFlags {
    @Override
    public boolean enabled(String key) {
        return LegacyFlags.enabled(key);
    }
}
~~~

SUT nhận `FeatureFlags` qua constructor và test có thể viết:

~~~java
FeatureFlags flags = mock(FeatureFlags.class);
when(flags.enabled("new-checkout")).thenReturn(true);
~~~

Bạn không phải sửa logic của SDK hay lắp bytecode instrumentation trong từng test service. Với static helper thuần như `Math.max` hoặc một hàm chuẩn hóa ổn định, hãy **gọi hàm thật**, không mock chỉ để đạt “100% mock”.

### 16.2. Scoped MockedStatic là đường chuyển tiếp

Trong Mockito hiện đại, API `MockedStatic` cho phép chặn một số static call trong scope có kiểm soát. Ví dụ minh họa với một class test-only:

~~~java
final class LegacyFlags {
    static boolean enabled(String key) {
        return false;
    }
}
~~~

Test có thể dùng:

~~~java
try (MockedStatic<LegacyFlags> flags =
             Mockito.mockStatic(LegacyFlags.class)) {

    flags.when(() -> LegacyFlags.enabled("new-checkout"))
            .thenReturn(true);

    assertTrue(LegacyFlags.enabled("new-checkout"));
}
~~~

Để chạy snippet, thêm import `org.mockito.MockedStatic`, `org.mockito.Mockito` và static import `assertTrue`. Đoạn này chỉ minh họa scope API; nó **không** thay cho kiểm tra hành vi của một SUT có logic nghiệp vụ.

Những giới hạn cần nhớ:

- Scope phải được đóng bằng `try-with-resources`.
- Mocking static theo Mockito có phạm vi **thread áp dụng**; không giả định nó tự lan sang worker thread của SUT.
- Static mock có thể làm test phụ thuộc vào **cách SUT gọi helper** thay vì đầu vào/đầu ra công khai.
- Không dùng nó để can thiệp bừa bãi vào class lõi của JDK hoặc các công cụ hệ thống có thể ảnh hưởng chính Mockito.
- Nếu API static là một dependency ngoài được gọi ở nhiều nơi, seam dạng adapter thường là lựa chọn bền hơn.

**Kết luận:** scoped static mock có thể hữu ích để bảo vệ một đoạn mã legacy chưa thể sửa ngay. Nó là **giải pháp chuyển tiếp**, không phải mục tiêu phải thay thế mọi constructor injection.

### 16.3. Không chuyển static helper thuần thành dependency chỉ để mock

Nếu method là:

~~~java
int bounded = Math.min(requested, maximum);
~~~

hãy giữ phép toán thật trong unit test. Mock một helper thuần như vậy có thể làm test chỉ chứng minh giá trị do stub trả về, không còn kiểm tra logic thật mà bạn muốn bảo vệ.

## 17. Constructor mocking: một cầu nối, không phải thiết kế đích

Một tình huống khó trong code cũ:

~~~java
final class LegacyService {
    String process() {
        LegacyClient client = new LegacyClient();
        return client.fetch();
    }
}
~~~

Ví dụ trên là một mẫu minh họa độc lập; `LegacyClient` có thể đại diện HTTP SDK hoặc JDBC client đang được tạo bên trong SUT.

### 17.1. Có thể can thiệp construction bằng Mockito

Mockito hỗ trợ `MockedConstruction` trong những tình huống tương thích với cơ chế mock maker:

~~~java
try (MockedConstruction<LegacyClient> construction =
             Mockito.mockConstruction(
                     LegacyClient.class,
                     (clientMock, context) -> {
                         when(clientMock.fetch())
                                 .thenReturn("TEST-VALUE");
                     })) {

    LegacyService sut = new LegacyService();

    assertEquals("TEST-VALUE", sut.process());
    assertEquals(1, construction.constructed().size());
}
~~~

Snippet cần import `org.mockito.MockedConstruction` và các API Mockito/JUnit tương ứng. Giả định `LegacyClient` có constructor mặc định và method `String fetch()`; nó không thuộc hai file compile chính ở mục 8–12.

Ở Mockito 5, cơ chế inline mock maker là mặc định trong những cấu hình được hỗ trợ; tuy nhiên, việc instrument class cụ thể còn phụ thuộc JVM, dependency và môi trường test. Không coi kỹ thuật này là bảo đảm sẽ mock được mọi constructor.

### 17.2. Rủi ro của constructor interception

- Test biết chính xác **class nào SUT new**, thay vì chỉ biết hợp đồng nghiệp vụ.
- Đổi cách khởi tạo SDK có thể làm test fail dù behavior không đổi.
- Scope phải đóng; không để mock constructor sống ngoài bài test.
- Không giả định interception thread-scoped áp dụng cho mọi thread bất đồng bộ.
- Nếu client thật được tạo trước scope, constructor mocking không “quay ngược thời gian” để thay object đã tồn tại.
- Verification về số object được tạo có thể quá mức nếu pooling/lazy construction không phải yêu cầu nghiệp vụ.

**Ưu tiên cuối cùng:** đưa `LegacyClient` vào một adapter được inject, rồi để test service mock **port**. Dành contract test riêng cho adapter.

### 17.3. Không rewrite SDK trong đợt chuyển mocking

Bạn không cần thay thế toàn bộ HTTP SDK bằng một framework mới để làm testable service. Một wrapper nhỏ có interface giúp chia một migration lớn thành bước ít rủi ro:

1. Wrap SDK hiện tại trong adapter.
2. Inject adapter/port vào service.
3. Bảo vệ behavior bằng unit test mới.
4. Giữ một số integration test cho adapter cũ.
5. Chỉ sau đó cân nhắc thay SDK nếu có nhu cầu khác.

## 18. PowerMock, JMockit, EasyMock và những lựa chọn legacy khác

Một repository có thể dùng nhiều thư viện kiểm thử lâu đời. Chúng không nên bị gọi “sai” chỉ vì khác Mockito. Cần đánh giá theo **phạm vi bài test** và **năng lực dự án đang cần**.

| Tình huống legacy | Rủi ro/chướng ngại | Hướng chuyển hợp lý |
| --- | --- | --- |
| EasyMock/JMock record–replay | Quá nhiều expectation gắn thứ tự từng method | Chuyển sang Arrange/Act/Assert + `verify` có chọn lọc |
| PowerMock để chặn static, constructor hoặc final | Instrumentation phức tạp, chặt vào JVM/test runner | Tạo seam, giữ scoped Mockito interception cho ca tạm thời cần thiết |
| JMockit thay global/static behavior | Test phụ thuộc instrumentation hoặc API thư viện | Tách adapter và test lại output/side effect bằng double thích hợp |
| Mockito mock trên interface đã injection tốt | Ít rào cản | Có thể **giữ nguyên**, chỉ nâng phiên bản nếu cần |
| Fake repository tự viết rõ state | Không có áp lực công nghệ | **Giữ**, bảo trì như một test fixture có hợp đồng rõ |
| Mock mọi DTO/helper và method thuần | Test bị khóa vào implementation | Dùng value object/class thật; chỉ mock boundary ngoài |
| Integration test dùng DB hoặc broker thật | Không thể thay bằng unit test mà giữ cùng chứng cứ | Giữ ở tầng integration và bổ sung unit test nhỏ hơn |
| Legacy test phụ thuộc `Thread.sleep` | Flaky và chậm | Inject clock/scheduler, chờ completion signal |

**Lưu ý:** phiên bản/khả năng hỗ trợ của các thư viện cũ và JVM có thể thay đổi. Migration phải đối chiếu dependency management và runner thực tế của dự án; không suy ra rằng mọi tổ hợp phiên bản đều tương thích chỉ vì một ví dụ dùng Mockito 5.

### 18.1. Dịch theo hành vi, không theo cú pháp

Một expectation trong thư viện cũ có thể:

- Chỉ **cung cấp dữ liệu** cho SUT.
- Chỉ **kiểm chứng một interaction**.
- Cả cung cấp dữ liệu và quy định thứ tự.
- Gắn với một side effect phải xảy ra chính xác một lần.

Đừng đổi tất cả thành `verify(times(1))` một cách máy móc. Hãy viết lại tên test và hợp đồng nghiệp vụ trước khi quyết định có cần verify không.

### 18.2. Không thay đổi major version và design refactor cùng lúc một cách không kiểm soát

Nếu một dự án nâng JUnit/JVM/Mockito đồng thời refactor toàn bộ cách gọi SDK, nguồn lỗi sẽ khó cô lập. Thực hiện theo nhóm nhỏ, có test characterization và chạy lại suite mục tiêu giữa các bước.

## 19. Thời gian, ID và global state trong mã cũ

Ngoài network/database, hai nguồn nondeterminism thường gặp:

~~~java
Instant createdAt = Instant.now();
String id = UUID.randomUUID().toString();
~~~

Nếu output hoặc hành vi nghiệp vụ phụ thuộc chúng, test khó dựng expected cố định.

### 19.1. Inject Clock cho thời gian

Trong `CheckoutService`, thời điểm biên nhận lấy từ:

~~~java
Instant paidAt = clock.instant();
~~~

Test truyền:

~~~java
Clock fixed = Clock.fixed(
        Instant.parse("2030-05-01T10:00:00Z"),
        ZoneOffset.UTC);
~~~

Không cần mock static `Instant.now()` hoặc `Thread.sleep` rồi mong timestamp khớp.

### 19.2. ID generator là một dependency riêng

Nếu service tự sinh ID, có thể tạo seam:

~~~java
interface IdGenerator {
    String nextId();
}
~~~

Test có thể dùng stub:

~~~java
IdGenerator ids = () -> "ORD-7";
~~~

hoặc Mockito:

~~~java
IdGenerator ids = mock(IdGenerator.class);
when(ids.nextId()).thenReturn("ORD-7");
~~~

Không cần mock `UUID.randomUUID()` ở cấp toàn JVM nếu nhiệm vụ chỉ là “SUT nhận một ID có thể xác định khi test”.

### 19.3. Không đổi global clock/timezone của JVM

Những cách như đổi system date hoặc gọi `TimeZone.setDefault` trong test có thể làm bẩn test chạy song song và các thư viện khác. Dùng `Clock`/`ZoneId` rõ ràng, cấp mới theo fixture.

Tương tự, tránh một `static Map` chứa session của test, một mutable singleton fake repository hoặc một counter `AtomicInteger` dùng chung nhiều test mà không có lý do.

## 20. Khi nào nên giữ hoặc viết thêm integration test?

Không có Mockito mock nào chứng minh:

- Schema/migration SQL tương thích với database production.
- Transaction commit thực sự bền vững.
- Repository xử lý optimistic lock/unique constraint đúng.
- HTTP client serialize JSON, ký request và đặt headers đúng.
- Gateway thanh toán hỗ trợ idempotency key như hợp đồng.
- Broker nhận event và consumer thấy trạng thái database đã commit.
- TTL, scheduled job và network retry vận hành đúng dưới hệ thống thật.

Sau khi tách `ReceiptRepository` và `PaymentGateway`, ta có thể bổ sung **contract test** ở lớp adapter:

~~~text
CheckoutServiceTest (unit)
    - Fake Inventory
    - Mockito PaymentGateway
    - Fake ReceiptRepository
    - Clock.fixed

ReceiptRepositoryAdapterTest (integration)
    - Database test
    - Kiểm tra mapping, transaction, unique key

PaymentGatewayAdapterTest (contract/integration)
    - HTTP stub server / provider sandbox phù hợp
    - Kiểm tra headers, serialization, lỗi và retry
~~~

Không gọi các test unit đã mock là “đã test thanh toán thật”. Unit test bảo vệ **quyết định nghiệp vụ**; integration test bảo vệ **giao kèo với hệ thống ngoài**.

### 20.1. Integration test không có nghĩa mọi test phải chậm

Một số lượng nhỏ test integration đặt ở ranh giới phù hợp có thể bao phủ hầu hết lỗi mapping/protocol. Phần lớn nhánh nghiệp vụ được test nhanh ở unit test bằng fake/mock. Cách phân tầng này thường rõ hơn một suite duy nhất vừa mock quá mức vừa khởi động toàn hệ thống.

## 21. Kịch bản nào cần ArgumentCaptor hoặc InOrder?

Mockito có nhiều API mạnh, nhưng migration chỉ nên dùng khi **hợp đồng thực sự đòi hỏi**.

### 21.1. ArgumentCaptor để kiểm tra payload SUT tạo

Nếu cổng `ReceiptRepository` được mock thay vì dùng fake:

~~~java
ArgumentCaptor<Receipt> captor =
        ArgumentCaptor.forClass(Receipt.class);

verify(receipts).save(captor.capture());

Receipt saved = captor.getValue();

assertEquals("ORD-7", saved.orderId());
assertEquals(new BigDecimal("30.00"), saved.amount());
~~~

Captor phù hợp khi output không chứa toàn bộ thông tin hoặc SUT tạo DTO phức tạp. Với `Receipt` là record bất biến, so sánh trực tiếp cũng rất rõ:

~~~java
verify(receipts).save(expectedReceipt);
~~~

### 21.2. InOrder để giữ quan hệ nhân quả quan trọng

Khi thực sự yêu cầu “reserve trước charge”, dùng `InOrder` trên các mock thích hợp như mục 15.1. Không đưa logger, mapper, config reader và mọi helper vào cùng InOrder chỉ vì code hiện tại gọi chúng theo một thứ tự.

### 21.3. Không dùng verify để kiểm tra kết quả thuần

Một method tính total thuần nên kiểm tra:

~~~java
assertEquals(
        new BigDecimal("30.00"),
        result.amount());
~~~

thay vì mock cả calculator rồi verify từng phép cộng/nhân. Nếu calculator là domain logic cần test, hãy chạy calculator thật.

## 22. Lộ trình migration an toàn theo từng nhóm nhỏ

### Giai đoạn A — Thống kê và chia loại

Với từng test legacy, ghi:

- Tên behavior được bảo vệ.
- Dependency nào là I/O hoặc global state.
- Double hiện dùng là stub, fake, mock, spy hay môi trường thật.
- Vì sao một tương tác hoặc thứ tự được verify.
- Test có đọc/ghi tài nguyên thật không.
- Rủi ro thay đổi khi nâng JVM/Mockito/JUnit.

### Giai đoạn B — Ghi nhận hành vi trước khi chuyển

Chạy hoặc xem baseline trong môi trường dự án hiện tại. Bổ sung characterization test cho đường chính, lỗi và các case biên. **Không bê nguyên output timestamp ngẫu nhiên** làm expected cứng.

Phân biệt bug lịch sử cần xử lý sau với behavior đã được phê duyệt.

### Giai đoạn C — Mở seam nhỏ nhất

Đưa **một** dependency ngoài khỏi SUT trước: ví dụ `PaymentGateway`. Giữ adapter production để code vẫn sử dụng SDK cũ. Cho phép test truyền mock.

Nếu cần, tiếp tục với `Inventory`, `ReceiptRepository` và `Clock`. Không rewrite toàn bộ service trong một commit chỉ để giảm số dòng test.

### Giai đoạn D — Chọn double theo contract

- Mockito cho phản hồi/exception và interaction ở boundary.
- Fake cho dữ liệu có state và quy tắc nhỏ.
- Stub tự viết cho giao diện tối giản cần ít kịch bản.
- Object thật cho logic thuần.
- Integration test cho hạ tầng, transaction hoặc adapter thật.

Mỗi test nên có **ít setup nhất đủ đi qua nhánh**.

### Giai đoạn E — Di chuyển từng test

Với một test:

1. Viết lại mục tiêu bằng ngôn ngữ nghiệp vụ.
2. Tạo fixture độc lập.
3. Stub chỉ dependency mà nhánh dùng.
4. Gọi SUT thật.
5. Assert output/state/exception.
6. Verify tác động ngoài bắt buộc hoặc bị cấm.
7. Chạy cả test class để kiểm tra state bleed.
8. So sánh với baseline, sau đó mới bỏ test cũ tương đương.

Không xóa integration test nếu unit test mới **không bảo vệ cùng một lớp rủi ro**.

### Giai đoạn F — Thu dọn kỹ thuật legacy

Khi không còn test cần một interception framework:

- Gỡ dependency test cũ theo kế hoạch build.
- Gỡ annotation/runner cũ trong các test đã chuyển.
- Xóa helper global không còn dùng.
- Không để lại các fake static có state bị chia sẻ.
- Đảm bảo một hệ thống quản lý phiên bản Mockito/JUnit nhất quán.

Không gỡ công cụ quá sớm nếu còn những kịch bản chưa có phương án test thay thế.

### Giai đoạn G — Kiểm tra độ bền sau refactor

Thử một refactor vô hại như đổi helper thuần, tách method dựng DTO hoặc thay cách caching hợp lệ. Một test nghiệp vụ tốt nên **vẫn xanh**. Sau đó thử gây một lỗi nghiệp vụ có chủ đích như charge trước reserve hoặc quên release; test liên quan phải **đỏ**.

Đó là tiêu chí tốt hơn số lượng `verify` trong bộ test.

## 23. Các sai lầm migration dễ gây mất chất lượng kiểm thử

### 23.1. Mock cả lớp đang cần kiểm tra

~~~java
CheckoutService service = mock(CheckoutService.class);
when(service.checkout(command)).thenReturn(expected);
~~~

Test không chạy logic thật. **Giữ SUT thật**, chỉ thay các dependency cần cô lập.

### 23.2. Đổi fake stateful thành chuỗi when/thenReturn mong manh

Khi một repository fake đã mô tả state rõ ràng, việc thay bằng:

~~~java
when(repo.findByOrderId(id))
        .thenReturn(Optional.empty())
        .thenReturn(Optional.of(saved));
~~~

có thể làm test phụ thuộc số lượt đọc. Nếu không có lý do phải kiểm tra số lượt, giữ fake.

### 23.3. Dùng spy để tránh tách dependency

Spy một service gọi HTTP thật có thể kích hoạt I/O ngoài ý muốn ngay cả khi test chỉ stub một method. Nếu cần stub spy, `doReturn(...).when(spy).method(...)` thường tránh gọi method thật lúc setup, nhưng **không** ngăn các method chưa stub chạy thật. Adapter seam vẫn là hướng tốt hơn cho I/O.

### 23.4. reset() để che fixture dùng chung

Không dùng:

~~~java
@BeforeEach
void setUp() {
    Mockito.reset(sharedMock);
}
~~~

để bù cho việc nhiều test dùng chung một singleton mock. Tạo mock/fake mới theo test. `reset` cũng không tự xóa state của fake `HashMap` hoặc Answer tự viết.

### 23.5. Mock static class hệ thống quá rộng

Can thiệp `System`, `Thread`, thời gian hoặc những class nền tảng có thể ảnh hưởng runtime/test framework. Với clock và ID, inject dependency rõ ràng. Scoped static mocking chỉ nên là cầu nối giới hạn.

### 23.6. Bỏ integration test vì unit test đã xanh

Mockito mock cổng repository không chứng minh SQL mapping, và mock payment không chứng minh HTTP payload. Giữ các test thật ở đúng tầng rủi ro.

### 23.7. Assert mọi interaction để “chặt chẽ”

Nếu refactor thêm metrics hay đổi vị trí helper mà test fail dù output không đổi, hãy kiểm tra xem test có đang sao chép implementation không. Verify **đủ để bảo vệ hợp đồng**, không tối đa hóa số lời gọi được khóa.

## 24. Troubleshooting khi chuyển từng kịch bản

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| Mockito mock không ảnh hưởng SUT | SUT tự `new` dependency hoặc gọi singleton khác | Tạo seam và inject đúng mock |
| Test dùng mock payment vẫn gửi network | SUT hoặc adapter thật vẫn có đường I/O ngoài mock | Kiểm tra wiring, tách port/adapter |
| `when(...).thenReturn` báo mismatch | Stub dùng sai argument hoặc object khác | Dùng value object ổn định, `eq` khi cần |
| Test validation báo unused stubbing | Setup dùng chung quá nhiều stub | Stub ngay trong test đi qua nhánh |
| Test cùng đơn charge hai lần | Fake không lưu state hoặc service không tra receipt | Giữ fake per-test, assert no second charge |
| Test decline pass nhưng inventory không hoàn trả | Chỉ verify method, không assert state | Dùng fake inventory và assert available |
| Test lẫn dữ liệu giữa các class | Fake/shared static map chưa được cô lập | Mỗi test một fake mới |
| Test chạy riêng được, toàn suite lỗi | Global mutable state, clock/timezone, static mock chưa đóng | Loại bỏ global state, dùng scope rõ |
| Test PowerMock cũ không chạy trên JVM mới | Instrumentation/runner không tương thích | Phân loại test, chuyển seam hoặc scoped Mockito interception |
| Mockito static mock không tác dụng trên worker | Scope không bao phủ thread thực thi | Inject dependency, không dựa scope xuyên thread |
| Mockito constructor mock không bắt được new | Object tạo ngoài scope, thread khác hoặc không tương thích | Thêm factory/constructor injection |
| Test hóa ra chỉ assert stub value | Mock chính SUT hoặc assert sai ranh giới | Gọi SUT thật, assert output/exception |
| Fake repository xử lý khác DB | Không có transaction/version/constraints | Đặt integration test cho adapter |
| Test verify toàn bộ lời gọi fail sau refactor | Over-verification | Chỉ bảo vệ tương tác nghiệp vụ |
| Test với Clock.fixed pass nhưng production lỗi ngày địa phương | Không xác định ZoneId | Test chính sách zone bằng Clock có vùng rõ |
| Payment timeout khiến hàng giữ bị treo | Chính sách bù trừ cho unknown outcome chưa có | Thiết kế reconciliation/idempotency, không tự đoán |
| Migrated unit test xanh nhưng CI integration đỏ | Đã bỏ bằng chứng về cấu hình hoặc I/O thật | Giữ test tầng tích hợp phù hợp |

### 24.1. Quy trình debug gọn

Khi test vừa chuyển bị lỗi, hỏi theo thứ tự:

1. SUT có thật sự chạy implementation không?
2. Dependency nào được inject và có đúng instance double không?
3. Stub có khớp argument, return type, exception không?
4. Fake có tạo mới cho từng test và giữ state hợp đồng không?
5. Assertion đang bảo vệ nghiệp vụ hay chi tiết triển khai?
6. Lỗi thuộc logic unit hay thuộc adapter/hạ tầng thật?
7. Có behavior cũ chưa được xác định là hợp đồng hợp lệ không?

Không chữa mọi test đỏ bằng `lenient()`, `reset()`, tăng `Thread.sleep` hoặc xóa verification.

## 25. Bài tập thực hành

### Bài 1 — Phân loại test cũ

Cho một test gọi DB thật, một test dùng fake `HashMap` và một test mock cổng email. Phân loại tầng test, loại double và câu hỏi hợp đồng từng test bảo vệ.

### Bài 2 — Chọn Mockito hay fake

Với `ReceiptRepository` được gọi nhiều lần trong một kịch bản, giải thích vì sao fake thường dễ đọc hơn chuỗi `thenReturn(empty, present)`.

### Bài 3 — Chuyển manual counting mock

Viết `CountingNotifier` có field `calls` và `lastMessage`. Sau đó chuyển sang Mockito `verify(notifier).send(expected)` và so sánh độ rõ ràng.

### Bài 4 — Checkout thành công

Dùng `InMemoryInventory`, `InMemoryReceiptRepository`, `Clock.fixed` và Mockito payment. Assert receipt, tồn kho, repository state và đối số charge.

### Bài 5 — Checkout trùng order

Gọi service hai lần cùng `orderId`. Giải thích tại sao fake repository phải có state; verify payment chỉ bị charge một lần. Nêu giới hạn của test khi hai request chạy song song.

### Bài 6 — Payment declined

Stub payment ném `PaymentDeclinedException`. Assert hàng trở lại lượng ban đầu, repository không có receipt và exception được truyền ra.

### Bài 7 — Chỉ dùng test double tự viết

Thay payment mock bằng `StubPaymentGateway`. Assert `calls`, `lastOrderId`, `lastAmount` và receipt. Khi nào bạn muốn chuyển trở lại Mockito?

### Bài 8 — Tạo seam cho mã new client

Cho method trong legacy SUT tự `new PaymentClient()`. Đề xuất một `PaymentGateway` adapter và constructor injection để unit test dùng mock mà không cần construction interception.

### Bài 9 — Scoped static mocking

Dùng một static helper có API nhỏ trong test cục bộ. Thử `MockedStatic` trong `try-with-resources`, rồi refactor SUT sang `FeatureFlags` interface. So sánh coupling và phạm vi mock.

### Bài 10 — Record/replay → Arrange/Act/Assert

Cho một test cũ có ba expectation theo thứ tự. Xác định expectation nào chỉ là stub, expectation nào là business interaction, và expectation nào không cần migrate.

### Bài 11 — Không mock logic thuần

Một service gọi một method thuần tính discount. Thử viết test dùng method thật, assert output, so sánh với việc mock calculator để luôn trả một số cố định.

### Bài 12 — Captor hoặc fake?

Với object `Receipt` được SUT tạo, viết một test dùng Mockito `ArgumentCaptor` và một test dùng fake repository. Giải thích phương án nào rõ hơn cho từng mục tiêu.

### Bài 13 — Idempotency thực tế

Cho hai checkout cùng order ID tới đồng thời ở hai instance. Vì sao test fake repository trong bài không chứng minh chỉ có một payment? Đề xuất unique constraint, payment idempotency key và integration/concurrency test.

### Bài 14 — Phân tầng lại một bộ legacy

Một bộ test cũ vừa kiểm tra validation, vừa JPA mapping, vừa HTTP gateway. Đề xuất ba nhóm unit/integration/contract tương ứng; mô tả các dữ kiện phải được bảo vệ ở từng tầng.

### Bài 15 — Test độ bền với refactor

Chuyển một phép tính thuần sang helper mới. Test nghiệp vụ nào nên tiếp tục xanh? Sau đó cố tình chuyển `charge` lên trước `reserve`; test nào phải đỏ và vì sao?

### Bài 16 — Kế hoạch migration theo nhóm

Lập checklist chuyển 30 test cũ trong ba batch nhỏ: chọn test đại diện, mở seam, áp dụng Mockito/fake, chạy suite, giữ integration, thu dọn dependency và kiểm tra lại trong CI. Ghi cách xử lý nếu phát hiện khác biệt behavior chưa được xác nhận.

## 26. Checklist hoàn thành

- [ ] Có thể giải thích vì sao không nên chuyển **mọi** test double sang Mockito.
- [ ] Phân biệt đúng mock, stub, fake, spy và adapter thật.
- [ ] Biết chọn công cụ theo **mục tiêu kiểm thử**, không theo tên thư viện cũ.
- [ ] Hiểu seam là điểm có thể thay collaborator bằng injection.
- [ ] Biết chạy **SUT thật**, không mock class cần test.
- [ ] Dùng characterization test để giảm rủi ro khi refactor legacy.
- [ ] Phân biệt behavior đã quan sát và hợp đồng nghiệp vụ mong muốn.
- [ ] Biết cách đưa client static/new bên ngoài vào adapter.
- [ ] Biết sử dụng Mockito cho response, exception và interaction có ý nghĩa.
- [ ] Biết viết fake in-memory với state nhỏ và quy tắc rõ ràng.
- [ ] Biết viết một stub tự tạo khi cấu hình quá đơn giản để cần framework.
- [ ] Biết không tái tạo cả mocking framework trong test helper.
- [ ] Biết tránh spy trên adapter có tác dụng ngoài chưa kiểm soát.
- [ ] Dùng `Clock.fixed` và dependency injection để kiểm soát thời gian.
- [ ] Biết dùng `MockedStatic`/`MockedConstruction` có scope khi thật cần, không là thiết kế đích mặc định.
- [ ] Không cho scoped interception rò rỉ giữa các test.
- [ ] Giữ `STRICT_STUBS` và setup riêng theo từng test.
- [ ] Không dùng `reset` để chữa shared mutable fixture.
- [ ] Kết hợp assertion state/output với Mockito verification vừa đủ.
- [ ] Không dùng `verifyNoMoreInteractions` hoặc `InOrder` để sao chép toàn bộ implementation.
- [ ] Không nhầm fake repository với DB có transaction.
- [ ] Không nhầm no-double-charge tuần tự với idempotency phân tán.
- [ ] Giữ integration/contract test cho adapter và hạ tầng thật.
- [ ] Biết chia migration thành batch nhỏ có thể so sánh behavior.
- [ ] Sau migration, refactor hợp lệ không làm test giòn; bug nghiệp vụ phải bị phát hiện.

## 27. Tóm tắt lựa chọn

Khi gặp một test Java legacy, đừng bắt đầu bằng câu hỏi “đổi PowerMock/EasyMock/JMockit sang Mockito bằng cú pháp nào?”. Hãy hỏi:

- **SUT thật là lớp nào?**
- **Điều gì phải đúng theo hợp đồng?**
- **Dependency nào làm test không xác định hoặc tạo I/O?**
- **Ta cần một response cố định, một state machine đơn giản hay một interaction quan trọng?**
- **Bằng chứng nào chỉ integration test mới cung cấp được?**

Từ đó:

- **Mockito** phù hợp cho cổng ngoài cần stub, throw, verify hoặc capture đối số.
- **Stub/fake tự viết** phù hợp cho behavior nhỏ, đặc biệt khi cần giữ state qua nhiều bước.
- **Object thật** phù hợp cho pure logic, value object và những helper ổn định.
- **Scoped static/constructor mocking** có thể làm cầu nối với legacy khó sửa ngay, nhưng nên hướng tới adapter/constructor injection.
- **Integration/contract test** phải được giữ ở những điểm cần chứng minh giao thức, mapping và giao dịch thật.

**Ghi nhớ:** mục tiêu của migration không phải “tất cả test đều dùng Mockito”, mà là **đưa dependency về đúng ranh giới, làm test rõ hợp đồng hơn, chạy ổn định hơn và vẫn cho phép refactor hợp lệ**. Một suite mạnh thường kết hợp Mockito, test double tự viết và integration test — mỗi công cụ dùng đúng việc.





