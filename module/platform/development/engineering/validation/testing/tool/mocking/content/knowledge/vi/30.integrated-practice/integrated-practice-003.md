# Mô phỏng thanh toán thất bại và kiểm tra nhánh bù trừ

## 1. Bài toán: thanh toán bị từ chối sau khi đã giữ hàng

Giả sử hệ thống checkout xử lý một đơn hàng theo trình tự:

1. Kiểm tra dữ liệu đặt hàng.
2. **Giữ trước** hai sản phẩm trong kho để tránh bán vượt tồn.
3. Gọi cổng thanh toán để thu số tiền được phép.
4. Nếu thanh toán thành công, trả về thông tin xác nhận.
5. Nếu cổng thanh toán **xác nhận chắc chắn giao dịch bị từ chối**, phải **giải phóng lượng hàng đã giữ** rồi báo lỗi.

Một unit test ngây thơ có thể chỉ viết:

~~~java
when(payments.charge("ORD-42", amount))
        .thenThrow(new PaymentDeclinedException("Declined"));

assertThrows(
        PaymentDeclinedException.class,
        () -> service.checkout(command));
~~~

Test này xác nhận có ngoại lệ, nhưng **chưa chứng minh nhánh bù trừ đã chạy**. Service vẫn có thể quên giải phóng hàng, giải phóng sai reservation, hoặc thực hiện bù trừ **trước** khi gửi thanh toán. Chỉ assert exception là không đủ để bảo vệ quy tắc nghiệp vụ quan trọng.

Một test tốt phải kiểm tra cả ba phần của hợp đồng:

- **Nguyên nhân:** mock cổng thanh toán ném đúng loại lỗi từ chối đã xác định.
- **Phản ứng của SUT thật:** gọi `InventoryReservations.release` với **reservation đã tạo**.
- **Kết quả và thứ tự:** giữ hàng trước, yêu cầu thanh toán sau, chỉ bù trừ nếu thanh toán từ chối; lỗi gốc không bị mất.

Bài thuộc chương **Thực hành tổng hợp** của module **ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING**. Mục tiêu module là thực hành sử dụng test double và Mockito để cô lập phụ thuộc trong unit test Java, từ stubbing, argument matcher đến `verify` và `ArgumentCaptor`; phân biệt mock, stub, fake, spy; kiểm thử tương tác vừa đủ để tránh test giòn khi refactor. Chủ đề trực tiếp của bài là **mô phỏng thanh toán thất bại và kiểm tra nhánh bù trừ**.

Hoàn thành bài, bạn có thể:

1. Xây dựng ranh giới `InventoryReservations` và `PaymentGateway` cho một SUT checkout Java 17.
2. Mô phỏng thanh toán bị từ chối bằng Mockito `thenThrow`.
3. Xác minh lệnh bù trừ trên phương thức `void` bằng `verify`; dùng `doThrow` khi chính lệnh bù trừ lỗi.
4. Dùng `InOrder` chỉ khi thứ tự reserve → charge → release là một phần của hợp đồng.
5. Dùng `ArgumentCaptor` hoặc `eq` để chắc chắn đúng reservation, mã đơn và số tiền.
6. Phân biệt lỗi **bị từ chối chắc chắn** với kết quả **chưa biết do timeout/network**.
7. Bảo toàn lỗi từ chối và ghi nhận lỗi bù trừ thứ cấp thay vì che mất nguyên nhân.
8. Kiểm tra cả đường thành công, thiếu hàng, input không hợp lệ, phản hồi mơ hồ và nhánh lỗi kép.
9. Đánh giá giới hạn của Mockito `verify` so với kiểm tra trạng thái fake và integration test thật.

## 2. “Bù trừ” là gì và không phải là gì?

Trong một quy trình nhiều bước, **compensation** là một hành động nghiệp vụ có ý định **đảo ngược một tác động trước đó** khi bước tiếp theo thất bại.

Trong ví dụ:

~~~text
Inventory.reserve(...)    -> giữ hàng
PaymentGateway.charge(...) -> thanh toán bị từ chối chắc chắn
Inventory.release(...)    -> giải phóng lượng hàng đã giữ
~~~

Hành động `release` có ý nghĩa nghiệp vụ; nó **không phải rollback transaction Java**, cũng không phải cách Mockito tự hủy việc đã xảy ra. Nếu hàng đã được giữ trong một dịch vụ kho khác, `release` cần được gửi tới dịch vụ đó và có thể tiếp tục thất bại.

**Ba khái niệm cần phân biệt:**

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| Rollback cục bộ | Cơ chế transaction hoàn tác thay đổi chưa commit trong cùng phạm vi quản lý | Rollback một SQL transaction |
| Compensation | Một lệnh nghiệp vụ ngược lại, có thể là I/O mới và có thể thất bại | Hủy một reservation đã được tạo |
| Retry | Thử lại một lệnh, có nguy cơ tạo tác động lặp nếu không idempotent | Gửi lại charge sau network timeout |

Bù trừ có thể **không** trả hệ thống về chính xác trạng thái trước đó. Một reservation hết hạn, tồn kho được phân phối lại, hoặc một tài nguyên đã được tiêu thụ có thể không hoàn nguyên được. Trong hệ thống phân tán, cần thiết kế **saga/workflow state**, idempotency và reconciliation; unit test Mockito chỉ bảo vệ một phần quyết định điều phối.

### 2.1. Không phải cứ có exception là được release

Một cổng thanh toán có thể ném ít nhất hai nhóm ngoại lệ:

**PaymentDeclinedException — kết quả xác định:** provider/adapter có bằng chứng giao dịch **không được chấp nhận**, nên bù trừ reservation theo chính sách ví dụ.

**PaymentOutcomeUnknownException — kết quả chưa biết:** network timeout hoặc kết nối đứt sau khi request có thể đã tới provider. Charge **có thể đã thành công**. Nếu tự động release ngay, sản phẩm có thể cấp hàng hoặc thu tiền không nhất quán.

Bài minh họa chính sách:

- Với **declined đã xác minh**: release reservation và ném lại lỗi gốc.
- Với **unknown**: **không release ngay**, truyền trạng thái chưa biết lên tầng điều phối để xác minh giao dịch trước khi quyết định; bản demo không triển khai workflow bền vững.
- Với **payment receipt không hợp lệ**: cũng xem là chưa xác định; không tự giải phóng hàng.
- Với **lỗi giải phóng reservation**: báo một lỗi bù trừ riêng, giữ lỗi payment decline gốc làm cause và lỗi release làm suppressed exception.

Đây là **chính sách được chọn cho bài thực hành**, không phải một quy tắc chung rằng mọi timeout phải giữ reservation mãi mãi. Hệ thống production cần deadline, trạng thái lưu bền, hỗ trợ tra cứu payment, hủy reservation có kiểm soát và điều phối retry.

## 3. Kịch bản nghiệp vụ và ranh giới test

Ta có:

- `CheckoutService` — **SUT thật**: nhận yêu cầu, kiểm tra dữ liệu, điều phối giữ hàng và thanh toán.
- `InventoryReservations` — port giữ và giải phóng tồn kho, có thể là HTTP/DB adapter trong production.
- `PaymentGateway` — port thu tiền, có thể là SDK/provider bên ngoài trong production.
- `CheckoutCommand` — dữ liệu đầu vào bất biến.
- `Reservation` — chứng từ giữ hàng bất biến, chứa reservation ID, order ID, SKU và quantity.
- `PaymentReceipt` — xác nhận payment ID khi thanh toán thành công.
- `CheckoutReceipt` — kết quả checkout thành công.
- Các loại exception riêng để phân biệt quyết định xử lý.

Trong unit test, chỉ mock **hai dependency ngoài**:

~~~java
@Mock InventoryReservations inventory;
@Mock PaymentGateway payments;

CheckoutService service =
        new CheckoutService(inventory, payments);
~~~

**Không mock `CheckoutService`**, vì nếu service là mock thì nhánh bù trừ sẽ không chạy.

### 3.1. Hợp đồng của một checkout

Với input hợp lệ:

1. `inventory.reserve(orderId, sku, quantity)` được gọi trước.
2. Nếu reserve thành công, trả một `Reservation` không null.
3. `payments.charge(orderId, amount)` được gọi sau reserve.
4. Nếu payment thành công và receipt có payment ID hợp lệ: trả `CheckoutReceipt`; **không release**.
5. Nếu `PaymentDeclinedException`: gọi `inventory.release(reservation)` một lần, sau đó ném **chính exception decline** ra caller.
6. Nếu release ném lỗi: phát `CompensationFailedException`, giữ thông tin cả hai lỗi.
7. Nếu kết quả payment không rõ hoặc response hỏng: **không tự coi payment đã thất bại**.
8. Nếu input sai hoặc reserve thất bại: không gọi payment, không tạo hành động bù trừ cho reservation chưa thành công.

### 3.2. Bảng trạng thái theo sự kiện

| Điều kiện | Reserve | Charge | Release | Kết quả tại caller |
| --- | --- | --- | --- | --- |
| Input không hợp lệ | Không | Không | Không | `IllegalArgumentException` |
| Reserve hết hàng, ném lỗi | Thử và thất bại | Không | Không | `OutOfStockException` |
| Reserve trả `null` | Một lần | Không | Không | `IllegalStateException` |
| Thanh toán thành công | Một lần | Một lần | Không | `CheckoutReceipt` |
| Payment decline xác định | Một lần | Một lần | Một lần | Lỗi decline gốc |
| Decline và release lỗi | Một lần | Một lần | Đã thử và lỗi | `CompensationFailedException` |
| Payment timeout/kết quả chưa biết | Một lần | Một lần | Không | `PaymentOutcomeUnknownException` |
| Payment trả null/ID trống | Một lần | Một lần | Không | `PaymentOutcomeUnknownException` |

**“Release một lần”** trong bảng là quy tắc điều phối của **một invocation** `checkout`; chưa bảo đảm provider xử lý hành động đúng một lần xuyên mạng hoặc nhiều instance.

### 3.3. Sơ đồ luồng

~~~mermaid
flowchart TD
    A["checkout(command)"] --> V{"Input hợp lệ?"}
    V -- "Không" --> BAD["IllegalArgumentException"]
    V -- "Có" --> R["InventoryReservations.reserve"]
    R --> RS{"Reservation thành công?"}
    RS -- "Không" --> NO["Dừng; không charge"]
    RS -- "Có" --> P["PaymentGateway.charge"]
    P --> PS{"Kết quả?"}
    PS -- "Confirmed success" --> C{"Receipt hợp lệ?"}
    C -- "Có" --> OK["Trả CheckoutReceipt; không release"]
    C -- "Không" --> UNKNOWN["PaymentOutcomeUnknownException; cần reconciliation"]
    PS -- "Confirmed decline" --> REL["InventoryReservations.release"]
    REL --> RELS{"Release thành công?"}
    RELS -- "Có" --> DECL["Ném lại PaymentDeclinedException"]
    RELS -- "Không" --> CF["CompensationFailedException; giữ cả hai lỗi"]
    PS -- "Unknown / timeout" --> UNKNOWN
~~~

Hãy chú ý **mỗi điểm dừng**. Nếu service trả lỗi trước reserve, không có gì để hoàn trả. Nếu payment thành công, release sẽ là tác động sai. Nếu payment chưa biết kết quả, release vội vàng có thể gây rủi ro thanh toán đã thực hiện nhưng hàng không còn được giữ.

## 4. Vì sao dùng Mockito cho hai port trong bài này?

Câu hỏi chính là **orchestration và các tương tác có tác động ngoài**:

- Service có giữ hàng trước khi yêu cầu thu tiền không?
- Khi có một lỗi decline cụ thể, service có gửi lệnh release đúng reservation không?
- Có gọi payment khi không giữ được hàng không?
- Có vô tình release sau payment thành công hoặc sau timeout không?
- Khi release lỗi, có bảo toàn nguyên nhân gốc không?

Mockito giải quyết hiệu quả bằng:

| API | Vai trò |
| --- | --- |
| `when(...).thenReturn(...)` | Reserve thành công và payment có receipt |
| `when(...).thenThrow(...)` | Payment decline, unknown outcome hoặc inventory hết hàng |
| `doThrow(...).when(mock).release(...)` | Mô phỏng lỗi từ method trả `void` |
| `verify(mock).method(...)` | Xác minh tương tác bắt buộc |
| `verify(mock, never()).method(...)` | Bảo vệ tương tác bị cấm |
| `verifyNoInteractions(mock)` | Chặn mọi tác động với dependency chưa đến lượt |
| `InOrder` | Bảo vệ thứ tự reserve → charge → release |
| `ArgumentCaptor<Reservation>` | Xem object reservation SUT truyền vào release |
| `assertThrows` / `assertSame` | Xác minh loại và **identity** của ngoại lệ |
| `getCause` / `getSuppressed` | Kiểm tra hai lỗi liên quan mà không làm mất nguyên nhân |

Trong bài, mock không thực sự làm thay đổi kho hoặc thu tiền. Đó là **độ cô lập có chủ đích** của unit test. Muốn kiểm tra **trạng thái kho đã khôi phục**, phải dùng một fake có state hoặc adapter/integration test; phần sau sẽ xây một fake nhỏ.

### 4.1. Phân biệt stub, mock, fake và spy trong tình huống này

Một Mockito `InventoryReservations` có thể dùng như **stub** khi chỉ trả `Reservation`, đồng thời dùng như **mock tương tác** khi được `verify(release)`. Tên gọi phụ thuộc vai trò trong test, không phải thư viện tạo object.

Một `FakeInventoryReservations` tự viết có thể giảm tồn kho khi reserve và tăng lại khi release, phù hợp để assert **trạng thái**. **Spy** trên inventory adapter thật thường rủi ro vì method chưa stub có thể chạm DB/network. Không cần spy để kiểm tra nhánh bù trừ.

## 5. Mã Java 17: domain model và các port

Toàn bộ phần code production được đặt trong **một file** để người học có thể làm theo mà không phải tìm thêm các class ngoài.

Tạo `src/main/java/com/example/checkout/CheckoutService.java`:

~~~java
package com.example.checkout;

import java.math.BigDecimal;
import java.util.Objects;

public final class CheckoutService {
    private final InventoryReservations inventory;
    private final PaymentGateway payments;

    public CheckoutService(
            InventoryReservations inventory,
            PaymentGateway payments) {
        this.inventory = Objects.requireNonNull(inventory);
        this.payments = Objects.requireNonNull(payments);
    }

    public CheckoutReceipt checkout(CheckoutCommand command) {
        validate(command);

        Reservation held = inventory.reserve(
                command.orderId(),
                command.sku(),
                command.quantity());

        if (held == null) {
            throw new IllegalStateException(
                    "Inventory returned no reservation");
        }

        PaymentReceipt payment;
        try {
            payment = payments.charge(
                    command.orderId(),
                    command.amount());

        } catch (PaymentDeclinedException declined) {
            // Chỉ bù trừ khi gateway xác nhận chắc chắn
            // không có khoản thanh toán thành công.
            try {
                inventory.release(held);
            } catch (RuntimeException releaseFailure) {
                throw new CompensationFailedException(
                        declined, releaseFailure);
            }

            // Bảo toàn chính exception mà gateway đã ném.
            throw declined;
        }

        if (payment == null
                || payment.paymentId() == null
                || payment.paymentId().isBlank()) {

            // Không biết chắc charge đã ghi nhận ở provider.
            // Không tự giải phóng reservation.
            throw new PaymentOutcomeUnknownException(
                    "No valid payment confirmation");
        }

        return new CheckoutReceipt(
                command.orderId(),
                held.reservationId(),
                payment.paymentId(),
                command.amount());
    }

    private static void validate(CheckoutCommand command) {
        if (command == null
                || command.orderId() == null
                || command.orderId().isBlank()
                || command.sku() == null
                || command.sku().isBlank()
                || command.quantity() <= 0
                || command.amount() == null
                || command.amount().signum() <= 0) {
            throw new IllegalArgumentException(
                    "Invalid checkout request");
        }
    }
}

record CheckoutCommand(
        String orderId,
        String sku,
        int quantity,
        BigDecimal amount) {}

record Reservation(
        String reservationId,
        String orderId,
        String sku,
        int quantity) {}

record PaymentReceipt(String paymentId) {}

record CheckoutReceipt(
        String orderId,
        String reservationId,
        String paymentId,
        BigDecimal amount) {}

interface InventoryReservations {
    Reservation reserve(
            String orderId, String sku, int quantity);

    void release(Reservation reservation);
}

interface PaymentGateway {
    PaymentReceipt charge(
            String orderId, BigDecimal amount);
}

final class OutOfStockException extends RuntimeException {
    OutOfStockException(String message) {
        super(message);
    }
}

final class PaymentDeclinedException
        extends RuntimeException {
    PaymentDeclinedException(String message) {
        super(message);
    }
}

final class PaymentOutcomeUnknownException
        extends RuntimeException {
    PaymentOutcomeUnknownException(String message) {
        super(message);
    }
}

final class CompensationFailedException
        extends RuntimeException {
    CompensationFailedException(
            PaymentDeclinedException declined,
            RuntimeException releaseFailure) {

        super(
                "Inventory release failed after payment decline",
                declined);

        addSuppressed(releaseFailure);
    }
}
~~~

Trong Java, một file có thể chứa một `public class` và nhiều kiểu top-level không public cùng package như ví dụ. Với dự án thực tế, có thể tách `record`, port và exception thành file riêng, giữ cấu trúc package rõ ràng.

### 5.1. SUT chỉ bắt loại lỗi có ý nghĩa chắc chắn

Trong code:

~~~java
} catch (PaymentDeclinedException declined) {
    inventory.release(held);
    throw declined;
}
~~~

Catch chỉ nhắm tới **definitive decline**. Nó không bắt `RuntimeException` chung từ payment để tự giải phóng hàng. Đây là một quyết định an toàn theo chính sách đã công bố.

Nếu provider **chỉ cung cấp IOException/TimeoutException** mà không phân biệt tình huống đã thu tiền hay chưa, **adapter không được tùy tiện biến tất cả lỗi thành PaymentDeclinedException**. Tầng adapter phải phân loại dựa trên bằng chứng/hợp đồng và trả `PaymentOutcomeUnknownException` khi chưa xác định.

### 5.2. Giữ lỗi gốc khi compensation thất bại

Cách triển khai mẫu:

~~~java
try {
    inventory.release(held);
} catch (RuntimeException releaseFailure) {
    throw new CompensationFailedException(
            declined, releaseFailure);
}
~~~

Trong `CompensationFailedException`:

- `getCause()` trỏ tới **PaymentDeclinedException** gốc.
- `getSuppressed()` chứa **releaseFailure**.
- Exception chính mới có tên thể hiện **compensation chưa chắc hoàn thành**, giúp caller định tuyến cho hoạt động khôi phục.

Một chính sách khác có thể chọn release failure làm cause và decline làm suppressed. Cách nào cũng phải giữ đủ cả hai lỗi, có chủ đích và được test. Bài chọn **decline là cause, release là suppressed** để dễ truy dấu lỗi ban đầu.

### 5.3. Lỗi thanh toán đến đúng lúc nào?

Scope `try` chỉ bao quanh:

~~~java
payment = payments.charge(...);
~~~

Như vậy **chỉ lỗi ném khi gọi cổng thanh toán** mới có thể kích hoạt catch decline. Nếu sau khi đã charge thành công, code lưu database hoặc publish event bị lỗi, đó là **một failure mode khác**: không thể tự động release, vì đã có thể có tiền được thu. Cần thiết kế refund/reconciliation riêng nếu nghiệp vụ yêu cầu, không dùng cùng một handler cho mọi RuntimeException.

### 5.4. Mẫu này cố ý không giải quyết giao dịch phân tán

SUT minh họa **một quyết định bù trừ trong bộ nhớ**, không có journal bền vững và không đảm bảo:

- Reservation được lưu qua restart.
- Release tới provider kho đúng một lần.
- Một order không bị charge hai lần khi có hai request đồng thời.
- Không mất thông tin sau khi charge thành công nhưng process crash trước khi trả receipt.
- Một failed release được scheduler thử lại.
- Payment refund nếu provider xử lý trễ.

Để production-ready, thường cần durable workflow state, idempotency keys, retry policy, reconciliation và contract/integration tests. **Không tuyên bố unit test Mockito đã chứng minh những bảo đảm đó.**

## 6. Cấu hình Gradle và cấu trúc bài thực hành

Ví dụ `build.gradle` theo Groovy DSL, Java 17, JUnit Jupiter và Mockito 5:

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

Các phiên bản trên được khóa **để minh họa cách học**, không phải tuyên bố phiên bản mới nhất. Nếu dự án dùng Spring Boot BOM hoặc quản lý dependency tập trung, chọn bộ phiên bản phù hợp với dự án.

Cấu trúc:

~~~text
src/
├── main/java/com/example/checkout/
│   └── CheckoutService.java
└── test/java/com/example/checkout/
    └── CheckoutServiceTest.java
~~~

Chạy sau khi tạo project theo ví dụ:

~~~powershell
# Windows PowerShell
.\gradlew.bat test --tests "com.example.checkout.CheckoutServiceTest"
~~~

~~~bash
# Linux / macOS
./gradlew test --tests 'com.example.checkout.CheckoutServiceTest'
~~~

Unit test trong bài **không mở kết nối thanh toán thật** và không ghi dữ liệu kho production. Chỉ mô phỏng hai port bằng Mockito. Không cần container hay server để kiểm tra nhánh điều phối.

## 7. Chiến lược Arrange → Act → Assert cho từng nhánh

Trong mỗi test:

**Arrange:** tạo `CheckoutService` thật; stub `inventory.reserve` tạo reservation; stub `payments.charge` success/decline/unknown; chỉ stub `inventory.release` khi cần giả lập bù trừ lỗi.

**Act:** gọi `service.checkout(command)`, thường bên trong `assertThrows` nếu kịch bản có exception.

**Assert:** kiểm tra cả kết quả và những tương tác có ý nghĩa. Với decline:

~~~java
PaymentDeclinedException observed = assertThrows(
        PaymentDeclinedException.class,
        () -> service.checkout(command));

assertSame(declined, observed);

InOrder sequence = inOrder(inventory, payments);
sequence.verify(inventory).reserve(
        "ORD-42", "SKU-7", 2);
sequence.verify(payments).charge(
        "ORD-42", new BigDecimal("30.00"));
sequence.verify(inventory).release(reservation);
~~~

Dạng kiểm tra trên làm rõ rằng **thứ tự** là một phần quan trọng của quy tắc; không phải mọi test Mockito đều nên dùng `InOrder`.

### 7.1. Mỗi test chỉ stub điều nó thực sự dùng

Nếu kiểm tra validation thất bại, SUT phải dừng **trước khi reserve**, nên không stub `reserve` hay `charge`. Với `MockitoExtension`, một stub được khai báo nhưng không dùng có thể gây `UnnecessaryStubbingException`.

Không đặt mọi stub trong `@BeforeEach` chỉ để “tiện”. Setup chung nên tạo SUT và các giá trị immutable; còn stubbing phụ thuộc **kịch bản** nên ở trong test.

### 7.2. Bảo vệ lỗi từ chối bằng identity

~~~java
assertSame(expectedDecline, observed);
~~~

mạnh hơn chỉ assert message `"Card declined"`, vì nó chứng minh service truyền **cùng object exception** gốc ra ngoài khi compensation thành công. Nhưng nếu contract của API yêu cầu wrap lỗi, nên assert `getCause()` thay vì bắt buộc identity; không cứng nhắc với một chính sách mà hệ thống không yêu cầu.

### 7.3. Không bắt buộc kiểm tra mọi helper nội bộ

Test cần xác nhận **reserve, charge, release** vì ba bước có tác động ngoài và thứ tự nghiệp vụ. Nó **không cần** verify validation helper, logger, DTO factory hay những method thuần bên trong SUT. Quá nhiều verification có thể khiến test dễ vỡ khi refactor hợp lệ.

## 8. Bộ kiểm thử JUnit 5/Mockito đầy đủ: thành công, từ chối, bù trừ

Tạo `src/test/java/com/example/checkout/CheckoutServiceTest.java`. Bộ test bên dưới có **11 kịch bản**, dùng JUnit Jupiter, `MockitoExtension`, các record bất biến và mock mới cho từng phương thức kiểm thử.

~~~java
package com.example.checkout;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertSame;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.Mockito.doThrow;
import static org.mockito.Mockito.inOrder;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

import java.math.BigDecimal;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.InOrder;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class CheckoutServiceTest {
    @Mock
    InventoryReservations inventory;

    @Mock
    PaymentGateway payments;

    private CheckoutService service;

    private static final BigDecimal AMOUNT =
            new BigDecimal("30.00");

    private static final CheckoutCommand COMMAND =
            new CheckoutCommand(
                    "ORD-42", "SKU-7", 2, AMOUNT);

    private static final Reservation HELD =
            new Reservation(
                    "RSV-99", "ORD-42", "SKU-7", 2);

    @BeforeEach
    void setUp() {
        service = new CheckoutService(
                inventory, payments);
    }

    private void givenReservationSucceeded() {
        when(inventory.reserve(
                "ORD-42", "SKU-7", 2))
                .thenReturn(HELD);
    }

    @Test
    void successfulChargeReturnsReceiptWithoutRelease() {
        givenReservationSucceeded();

        when(payments.charge("ORD-42", AMOUNT))
                .thenReturn(
                        new PaymentReceipt("PAY-10"));

        CheckoutReceipt result =
                service.checkout(COMMAND);

        assertEquals(
                new CheckoutReceipt(
                        "ORD-42",
                        "RSV-99",
                        "PAY-10",
                        AMOUNT),
                result);

        InOrder steps = inOrder(inventory, payments);
        steps.verify(inventory).reserve(
                "ORD-42", "SKU-7", 2);
        steps.verify(payments).charge(
                "ORD-42", AMOUNT);

        verify(inventory, never())
                .release(any(Reservation.class));
    }

    @Test
    void declinedChargeReleasesSameReservationAndRethrows() {
        givenReservationSucceeded();

        PaymentDeclinedException declined =
                new PaymentDeclinedException(
                        "Card declined");

        when(payments.charge("ORD-42", AMOUNT))
                .thenThrow(declined);

        PaymentDeclinedException observed =
                assertThrows(
                        PaymentDeclinedException.class,
                        () -> service.checkout(COMMAND));

        assertSame(declined, observed);

        InOrder steps = inOrder(inventory, payments);
        steps.verify(inventory).reserve(
                "ORD-42", "SKU-7", 2);
        steps.verify(payments).charge(
                "ORD-42", AMOUNT);
        steps.verify(inventory).release(HELD);

        // Mỗi thao tác có tác động ngoài được thực hiện
        // đúng một lần trong invocation này.
        verify(payments, times(1))
                .charge("ORD-42", AMOUNT);
        verify(inventory, times(1))
                .release(HELD);
    }

    @Test
    void failedCompensationKeepsBothFailuresVisible() {
        givenReservationSucceeded();

        PaymentDeclinedException declined =
                new PaymentDeclinedException(
                        "Provider rejected payment");

        IllegalStateException releaseFailure =
                new IllegalStateException(
                        "Inventory service unavailable");

        when(payments.charge("ORD-42", AMOUNT))
                .thenThrow(declined);

        // release là void, nên dùng doThrow.
        doThrow(releaseFailure)
                .when(inventory)
                .release(HELD);

        CompensationFailedException observed =
                assertThrows(
                        CompensationFailedException.class,
                        () -> service.checkout(COMMAND));

        // Có bằng chứng về cả lỗi gốc lẫn lỗi bù trừ.
        assertSame(declined, observed.getCause());
        assertEquals(
                1, observed.getSuppressed().length);
        assertSame(
                releaseFailure,
                observed.getSuppressed()[0]);

        InOrder steps = inOrder(inventory, payments);
        steps.verify(inventory).reserve(
                "ORD-42", "SKU-7", 2);
        steps.verify(payments).charge(
                "ORD-42", AMOUNT);
        steps.verify(inventory).release(HELD);
    }

    @Test
    void outOfStockDoesNotAttemptPaymentOrRelease() {
        OutOfStockException shortage =
                new OutOfStockException(
                        "Not enough units");

        when(inventory.reserve(
                "ORD-42", "SKU-7", 2))
                .thenThrow(shortage);

        OutOfStockException observed = assertThrows(
                OutOfStockException.class,
                () -> service.checkout(COMMAND));

        assertSame(shortage, observed);
        verifyNoInteractions(payments);

        verify(inventory, never())
                .release(any(Reservation.class));
    }

    @Test
    void missingReservationStopsBeforePayment() {
        when(inventory.reserve(
                "ORD-42", "SKU-7", 2))
                .thenReturn(null);

        IllegalStateException error = assertThrows(
                IllegalStateException.class,
                () -> service.checkout(COMMAND));

        assertEquals(
                "Inventory returned no reservation",
                error.getMessage());

        verifyNoInteractions(payments);

        verify(inventory, never())
                .release(any(Reservation.class));
    }

    @Test
    void invalidCommandDoesNotTouchExternalPorts() {
        assertThrows(
                IllegalArgumentException.class,
                () -> service.checkout(null));

        assertThrows(
                IllegalArgumentException.class,
                () -> service.checkout(
                        new CheckoutCommand(
                                " ", "SKU-7", 2, AMOUNT)));

        assertThrows(
                IllegalArgumentException.class,
                () -> service.checkout(
                        new CheckoutCommand(
                                "ORD-42", "SKU-7", 0, AMOUNT)));

        assertThrows(
                IllegalArgumentException.class,
                () -> service.checkout(
                        new CheckoutCommand(
                                "ORD-42", "SKU-7", 2,
                                BigDecimal.ZERO)));

        verifyNoInteractions(inventory, payments);
    }

    @Test
    void unknownPaymentOutcomeMustNotReleaseYet() {
        givenReservationSucceeded();

        PaymentOutcomeUnknownException unknown =
                new PaymentOutcomeUnknownException(
                        "Connection lost after sending charge");

        when(payments.charge("ORD-42", AMOUNT))
                .thenThrow(unknown);

        PaymentOutcomeUnknownException observed =
                assertThrows(
                        PaymentOutcomeUnknownException.class,
                        () -> service.checkout(COMMAND));

        assertSame(unknown, observed);

        verify(payments).charge("ORD-42", AMOUNT);

        verify(inventory, never())
                .release(any(Reservation.class));
    }

    @Test
    void nullPaymentReceiptRemainsUnconfirmed() {
        givenReservationSucceeded();

        when(payments.charge("ORD-42", AMOUNT))
                .thenReturn(null);

        PaymentOutcomeUnknownException error =
                assertThrows(
                        PaymentOutcomeUnknownException.class,
                        () -> service.checkout(COMMAND));

        assertEquals(
                "No valid payment confirmation",
                error.getMessage());

        verify(inventory, never())
                .release(any(Reservation.class));
    }

    @Test
    void blankPaymentIdDoesNotCauseRelease() {
        givenReservationSucceeded();

        when(payments.charge("ORD-42", AMOUNT))
                .thenReturn(
                        new PaymentReceipt(" "));

        assertThrows(
                PaymentOutcomeUnknownException.class,
                () -> service.checkout(COMMAND));

        verify(inventory, never())
                .release(any(Reservation.class));
    }

    @Test
    void unclassifiedGatewayErrorIsNotTreatedAsDecline() {
        givenReservationSucceeded();

        IllegalStateException error =
                new IllegalStateException(
                        "Unexpected gateway adapter failure");

        when(payments.charge("ORD-42", AMOUNT))
                .thenThrow(error);

        IllegalStateException observed = assertThrows(
                IllegalStateException.class,
                () -> service.checkout(COMMAND));

        assertSame(error, observed);

        verify(inventory, never())
                .release(any(Reservation.class));
    }

    @Test
    void captorChecksBusinessArgumentsSentToGateway() {
        givenReservationSucceeded();

        // Chỉ test này dùng matcher rộng để thu thập
        // argument thật rồi assert lại một cách cụ thể.
        when(payments.charge(
                anyString(), any(BigDecimal.class)))
                .thenReturn(
                        new PaymentReceipt("PAY-10"));

        CheckoutReceipt receipt =
                service.checkout(COMMAND);

        ArgumentCaptor<String> id =
                ArgumentCaptor.forClass(String.class);

        ArgumentCaptor<BigDecimal> amount =
                ArgumentCaptor.forClass(BigDecimal.class);

        verify(payments).charge(
                id.capture(),
                amount.capture());

        assertEquals("ORD-42", id.getValue());
        assertEquals(AMOUNT, amount.getValue());
        assertEquals("PAY-10", receipt.paymentId());

        verify(inventory, never())
                .release(any(Reservation.class));
    }
}
~~~

Bộ test này thực thi **đúng `CheckoutService` ở mục 5**. Nó không phụ thuộc kết nối HTTP, DB hoặc payment provider. Đặc biệt, **không** giả lập một giao dịch thanh toán thành công rồi “bù trừ” bằng release để thể hiện refund — đó là một quy trình khác.

### 8.1. Kịch bản trọng tâm: declinedChargeReleasesSameReservationAndRethrows

Đây là test cần hiểu kỹ nhất của bài:

1. `givenReservationSucceeded` stub inventory trả `HELD`.
2. `thenThrow(declined)` làm payment mock trả lời bằng **lỗi decline xác định**.
3. `service.checkout(COMMAND)` chạy SUT thật và vào nhánh catch.
4. `assertSame(declined, observed)` xác nhận lỗi gốc được truyền ra.
5. `InOrder` xác nhận reserve → charge → release với đúng tham số.
6. `verify(..., times(1))` khẳng định không charge hoặc release hai lần trong **một invocation**.

### 8.2. Tại sao InOrder được dùng ở đây?

Nếu implement sai:

~~~java
inventory.release(held);
payments.charge(orderId, amount);
~~~

thì dù một test chỉ verify rằng cả hai method **đều được gọi**, nó có thể vẫn pass trong một kịch bản mô phỏng. Nhưng release **trước** charge là sai hợp đồng. `InOrder` bảo vệ thứ tự chỉ tại ba tác động ngoài có ý nghĩa.

Không thêm tất cả helper, logger hoặc mapper vào một `InOrder` dài chỉ vì chúng hiện được thực thi theo thứ tự đó. Test nên bền khi refactor nội bộ không làm sai trình tự nghiệp vụ.

### 8.3. verifyNoInteractions và never khác nhau

~~~java
verifyNoInteractions(payments);
~~~

nghĩa là payment mock **không nhận lời gọi nào**. Dùng khi invalid request hoặc inventory reserve thất bại.

~~~java
verify(inventory, never())
        .release(any(Reservation.class));
~~~

nghĩa là **không có lời gọi release khớp matcher**, nhưng inventory **vẫn có thể đã nhận lời gọi reserve**. Dùng ở đường thành công hoặc khi payment outcome chưa xác định.

Đừng viết `verifyNoInteractions(inventory)` sau khi đã thực hiện reserve; đó là assertion không đúng với workflow mong đợi.

### 8.4. Vị trí của doThrow cho phương thức void

`InventoryReservations.release` trả `void` nên không thể viết:

~~~java
// KHÔNG BIÊN DỊCH: release(...) trả void.
when(inventory.release(HELD))
        .thenThrow(releaseFailure);
~~~

Đúng:

~~~java
doThrow(releaseFailure)
        .when(inventory)
        .release(HELD);
~~~

Khi payment bị từ chối, SUT thực sự gọi release, Mockito ném `releaseFailure` tại thời điểm đó. Nhánh catch thứ hai xây `CompensationFailedException` với **cause** là decline, **suppressed** là release error.

### 8.5. Test negative path cũng cần kiểm tra điều không được xảy ra

Trong một kịch bản lỗi, chất lượng test không chỉ nằm ở loại exception. Một hệ thống có thể **ném đúng lỗi nhưng vẫn tác động sai**:

- Input sai nhưng vẫn gọi cổng thanh toán.
- Không có hàng nhưng vẫn thu tiền.
- Payment thành công nhưng lại giải phóng kho.
- Timeout chưa biết kết quả nhưng tự release.
- Release được gọi trên reservation sai.

Vì vậy `verifyNoInteractions`, `never` và `InOrder` có giá trị khi chúng bảo vệ **tác động ngoài hoặc thứ tự có ý nghĩa**, không phải khi dùng để đếm mọi helper.

## 9. Vì sao PaymentOutcomeUnknownException phải có test riêng?

Một phản ví dụ nguy hiểm:

~~~java
try {
    payments.charge(orderId, amount);
} catch (RuntimeException anyError) {
    inventory.release(held);
    throw anyError;
}
~~~

Ở đây một **lỗi network không xác định kết quả** bị xử lý hệt như decline. Nếu provider đã thu tiền nhưng kết nối đứt trước khi trả response, inventory bị release dù payment có thể đã thành công.

Bài chọn:

~~~java
try {
    payment = payments.charge(orderId, amount);
} catch (PaymentDeclinedException confirmedDecline) {
    inventory.release(held);
    throw confirmedDecline;
}
~~~

Một `PaymentOutcomeUnknownException` không đi vào catch này. Như vậy test `unknownPaymentOutcomeMustNotReleaseYet` chứng minh điều kiện **không tự động hủy reservation** trong kịch bản chưa chắc chắn.

### 9.1. “Không release” không phải quy trình hoàn chỉnh

Hệ thống thật phải có một nhánh xử lý tiếp theo, ví dụ:

~~~mermaid
flowchart TD
    A["Charge gửi đi"] --> B["Timeout / mất kết nối"]
    B --> C["Ghi trạng thái PAYMENT_UNKNOWN bền vững"]
    C --> D["Tra cứu theo payment idempotency key"]
    D --> E{"Provider xác nhận gì?"}
    E -- "Thành công" --> F["Hoàn tất đơn, giữ reservation"]
    E -- "Không thành công" --> G["Hủy reservation idempotent"]
    E -- "Vẫn chưa rõ" --> H["Retry query / cảnh báo vận hành"]
~~~

Code mẫu không có kho lưu trạng thái bền vững hoặc API query provider, nên **không implement sơ đồ này** trong `CheckoutService`. Đó là chủ đề cần thiết kế và test bổ sung khi xây hệ thống production.

### 9.2. Không biến mọi exception thành PaymentDeclinedException

Adapter có thể chuyển HTTP `402`/mã lỗi provider từ chối xác định thành `PaymentDeclinedException` **nếu hợp đồng thực sự đảm bảo decline**. Nhưng không được chuyển lỗi connection reset, request timeout hoặc trạng thái mơ hồ thành decline chỉ để làm test bù trừ đi vào nhánh dễ kiểm tra.

Đặt tên và nghĩa của exception là một phần **hợp đồng giữa CheckoutService và PaymentGateway**.

### 9.3. Vì sao response null cũng được xem là chưa xác định?

`PaymentGateway.charge` trả null dù request có thể đã được gửi. Ta **không có bằng chứng** provider chưa thu tiền. Vì vậy SUT ném `PaymentOutcomeUnknownException`, không gọi release. Test không khẳng định provider thật đã thu hay chưa; nó chỉ bảo vệ quyết định thận trọng theo hợp đồng demo.

## 10. Giữ nguyên nhân gốc khi cả payment và bù trừ đều lỗi

Một anti-pattern:

~~~java
try {
    inventory.release(held);
} catch (RuntimeException releaseError) {
    throw releaseError;
}
~~~

Khi release lỗi, người điều tra chỉ thấy `releaseError` và có thể không biết trước đó payment bị decline. Một anti-pattern khác là nuốt lỗi:

~~~java
try {
    inventory.release(held);
} catch (RuntimeException ignored) {
    // Không báo và coi như đã bù trừ thành công.
}
throw declined;
~~~

Cả hai đều có vấn đề: một cách **che nguyên nhân gốc**, cách kia **che bù trừ thất bại**.

Bài dùng:

~~~java
final class CompensationFailedException
        extends RuntimeException {

    CompensationFailedException(
            PaymentDeclinedException declined,
            RuntimeException releaseFailure) {

        super(
                "Inventory release failed after payment decline",
                declined);

        addSuppressed(releaseFailure);
    }
}
~~~

Test xác nhận:

~~~java
assertSame(declined, observed.getCause());
assertEquals(1, observed.getSuppressed().length);
assertSame(
        releaseFailure,
        observed.getSuppressed()[0]);
~~~

Đây là một lựa chọn **báo lỗi rõ ràng**, chưa phải cơ chế tự khôi phục. Trong production, lỗi bù trừ cần ghi vào workflow state/outbox hoặc hệ thống điều phối phù hợp, đưa vào retry theo idempotency key và cảnh báo nếu quá hạn.

### 10.1. Phân biệt checked/unchecked exception

Ví dụ dùng `RuntimeException` để đoạn code tập trung vào Mockito và nhánh bù trừ. Nếu port production khai báo checked exception, chữ ký service và chiến lược xử lý phải được thiết kế tương ứng. Không dùng `catch (Throwable)` để gom mọi sự cố, vì `Error`/interrupt/cancellation có ngữ nghĩa khác biệt.

### 10.2. Đừng gọi bù trừ lần hai chỉ để “chắc ăn” trong một invocation

~~~java
inventory.release(held);
inventory.release(held);
~~~

Nếu release không idempotent, hai lần có thể cộng kho thừa. Bộ test dùng `times(1)` để bảo vệ quy tắc một lệnh bù trừ trong invocation. Tuy nhiên, trên mạng, client retry có thể gửi hai request dù service chỉ gọi method một lần; hợp đồng adapter/warehouse vẫn cần **idempotency key** và integration test.

### 10.3. Thứ tự exception được phát hiện phụ thuộc scope try/catch

Nếu bắt một exception bọc rộng cả reserve, charge, lưu order và publish event, có thể vô tình release khi payment **đã thành công** nhưng bước sau lỗi. Để giữ policy rõ, scope catch decline trong code mẫu chỉ bao quanh `payments.charge`.

Khi mở rộng workflow, hãy thiết kế thêm trạng thái và **hành động bù trừ phù hợp với mỗi giai đoạn** (ví dụ refund/void nếu đã capture), không “release kho cho mọi lỗi”.

## 11. Bổ sung fake tồn kho: verify(release) khác với khôi phục trạng thái

Mockito test ở mục 8 chứng minh service **đã yêu cầu** inventory release đúng reservation. Nhưng giả sử adapter kho production có bug:

~~~java
void release(Reservation reservation) {
    // Bug: gửi lệnh nhưng không cập nhật số lượng kho.
}
~~~

Unit test dùng mock inventory vẫn xanh, vì **implementation thật của inventory không được chạy**. Để bảo vệ logic thay đổi state trong một môi trường nhẹ, ta có thể dùng **fake tự viết**.

Fake này không thay thế database hoặc inventory service thật; nó chỉ tạo một mô hình **có state** với số lượng available và các reservation đang giữ.

### 11.1. Test bổ sung với fake trong cùng package

Tạo file `src/test/java/com/example/checkout/FakeInventoryCompensationTest.java`:

~~~java
package com.example.checkout;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import java.math.BigDecimal;
import java.util.HashMap;
import java.util.Map;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class FakeInventoryCompensationTest {
    @Mock
    PaymentGateway payments;

    private static final BigDecimal AMOUNT =
            new BigDecimal("30.00");

    private static final CheckoutCommand COMMAND =
            new CheckoutCommand(
                    "ORD-42", "SKU-7", 2, AMOUNT);

    @Test
    void declinedPaymentRestoresAvailableStock() {
        FakeInventoryReservations inventory =
                new FakeInventoryReservations("SKU-7", 5);

        CheckoutService service =
                new CheckoutService(inventory, payments);

        PaymentDeclinedException decline =
                new PaymentDeclinedException("Declined");

        when(payments.charge("ORD-42", AMOUNT))
                .thenThrow(decline);

        assertThrows(
                PaymentDeclinedException.class,
                () -> service.checkout(COMMAND));

        assertEquals(
                5, inventory.available("SKU-7"));

        assertFalse(
                inventory.hasReservation("RSV-1"));

        verify(payments).charge("ORD-42", AMOUNT);
    }

    @Test
    void successfulPaymentKeepsReservedStock() {
        FakeInventoryReservations inventory =
                new FakeInventoryReservations("SKU-7", 5);

        CheckoutService service =
                new CheckoutService(inventory, payments);

        when(payments.charge("ORD-42", AMOUNT))
                .thenReturn(
                        new PaymentReceipt("PAY-10"));

        CheckoutReceipt receipt =
                service.checkout(COMMAND);

        assertEquals("PAY-10", receipt.paymentId());

        assertEquals(
                3, inventory.available("SKU-7"));

        assertTrue(
                inventory.hasReservation("RSV-1"));

        verify(payments).charge("ORD-42", AMOUNT);
    }
}

final class FakeInventoryReservations
        implements InventoryReservations {

    private final Map<String, Integer> available =
            new HashMap<>();

    private final Map<String, Reservation> held =
            new HashMap<>();

    private int nextId = 1;

    FakeInventoryReservations(
            String sku, int initialQuantity) {

        if (initialQuantity < 0) {
            throw new IllegalArgumentException(
                    "Initial quantity cannot be negative");
        }

        available.put(sku, initialQuantity);
    }

    @Override
    public Reservation reserve(
            String orderId, String sku, int quantity) {

        int stock = available.getOrDefault(sku, 0);

        if (quantity <= 0 || stock < quantity) {
            throw new OutOfStockException(
                    "Not enough stock for " + sku);
        }

        available.put(sku, stock - quantity);

        Reservation reservation =
                new Reservation(
                        "RSV-" + nextId++,
                        orderId, sku, quantity);

        held.put(reservation.reservationId(), reservation);

        return reservation;
    }

    @Override
    public void release(Reservation reservation) {
        Reservation tracked =
                held.get(reservation.reservationId());

        if (tracked == null
                || !tracked.equals(reservation)) {
            throw new IllegalStateException(
                    "Unknown or already released reservation");
        }

        held.remove(reservation.reservationId());

        available.merge(
                reservation.sku(),
                reservation.quantity(),
                Integer::sum);
    }

    int available(String sku) {
        return available.getOrDefault(sku, 0);
    }

    boolean hasReservation(String reservationId) {
        return held.containsKey(reservationId);
    }
}
~~~

### 11.2. Hai loại bằng chứng bổ sung nhau

| Kiểu test | Quan sát được | Không chứng minh |
| --- | --- | --- |
| Mockito `verify(inventory).release(HELD)` | SUT gửi đúng lệnh release sau decline | Lệnh release làm thay đổi kho thật |
| Fake + `assertEquals(5, available)` | State của fake quay lại lượng ban đầu | DB/inventory service production thực sự được cập nhật |
| Integration với adapter kho thật | Giao thức/transaction/state thực theo môi trường test | Mọi race và sự cố production |
| End-to-end có kiểm soát | Một luồng liên hệ thống hoạt động | Mọi failure mode hiếm, exactly-once tuyệt đối |

**Không nên bỏ test Mockito** sau khi có fake. Test Mockito là nơi rõ nhất để bảo vệ thứ tự và sự tồn tại của lệnh release. Fake-state test giúp xác minh bù trừ có hiệu quả trên một mô hình trạng thái nhỏ.

### 11.3. Fake ở đây cố ý không hỗ trợ concurrency

`HashMap` và biến `nextId` không được đồng bộ, nên fake chỉ được dùng theo kiểu **tuần tự, một test một instance**. Hai request concurrent trên JVM có thể làm số lượng sai; đó không phải lời hứa của fake.

Nó cũng không có transaction, persistent storage, idempotent release, lock, retry hoặc event. Đừng xem fake này là bản sao đầy đủ của inventory service production.

### 11.4. Gọi release hai lần trong fake có ý nghĩa gì?

Fake chọn **ném lỗi** cho reservation đã release. Điều đó khiến một lệnh release trùng trong cùng test dễ bị phát hiện.

Một inventory API production có thể quy định release theo idempotency key và trả thành công dù request trùng, hoặc trả trạng thái `ALREADY_RELEASED`. Khi kiểm thử adapter thật, phải theo **hợp đồng thực tế**, không áp chính sách của fake lên hệ thống ngoài chỉ vì nó thuận tiện để test.

## 12. Assertion trạng thái, assertion kết quả và kiểm tra tương tác

Trong một kịch bản thất bại, ba hình thức assertion bảo vệ **ba mặt khác nhau**.

**Kết quả với caller:**

~~~java
PaymentDeclinedException observed =
        assertThrows(
                PaymentDeclinedException.class,
                () -> service.checkout(command));

assertSame(expectedDecline, observed);
~~~

**Tương tác ra boundary:**

~~~java
verify(inventory).release(expectedReservation);
~~~

**State của một fake:**

~~~java
assertEquals(
        initialQuantity,
        fakeInventory.available("SKU-7"));
~~~

Đừng chỉ chọn một kỹ thuật cho tất cả mục tiêu.

### 12.1. Khi nào cần ArgumentCaptor cho reservation?

Với code ở mục 8, ta đã giữ một record `HELD`, nên:

~~~java
verify(inventory).release(HELD);
~~~

là đủ khi `Reservation` immutable và `equals` phản ánh những field quan trọng.

Nếu SUT dựng object khác hoặc chuyển đổi dữ liệu trước khi release, captor có thể giúp chẩn đoán:

~~~java
ArgumentCaptor<Reservation> captor =
        ArgumentCaptor.forClass(Reservation.class);

verify(inventory).release(captor.capture());

Reservation sent = captor.getValue();

assertEquals("RSV-99", sent.reservationId());
assertEquals("ORD-42", sent.orderId());
assertEquals("SKU-7", sent.sku());
assertEquals(2, sent.quantity());
~~~

Captor trả **argument đã truyền vào mock**, không tự snapshot một DTO mutable. Trong ví dụ dùng Java record, object immutable giúp tránh sai khác do mutation sau invocation.

### 12.2. equals khác identity

`verify(inventory).release(HELD)` so khớp theo semantics Mockito/`equals` của record; nếu SUT tạo một `Reservation` mới có **cùng field** thay vì truyền chính instance `HELD`, verification vẫn có thể pass.

Nếu contract bắt buộc **cùng instance object** (hiếm ở boundary phân tán), dùng `same(HELD)`:

~~~java
verify(inventory).release(same(HELD));
~~~

Đoạn này cần static import `org.mockito.ArgumentMatchers.same`. Nhưng hầu hết hợp đồng HTTP/DB dựa trên **reservation ID và dữ liệu**, không dựa trên identity của object Java, vì sau serialization provider nhận một instance khác. Không ép identity khi không có yêu cầu.

### 12.3. Khi nào nên verify never()?

Bảo vệ **những tác động ngoài bị cấm**, ví dụ:

~~~java
verify(inventory, never())
        .release(any(Reservation.class));
~~~

ở happy path và unknown outcome. Không nên `verifyNoMoreInteractions(inventory, payments)` mọi test chỉ để “thêm độ nghiêm”; test sẽ bị gắn quá chặt vào implementation nếu sau này thêm một metric/audit hợp lệ.

### 12.4. Strict stubbing hỗ trợ chất lượng fixture

Với `MockitoExtension`, stub chưa dùng có thể gây `UnnecessaryStubbingException`. Test invalid input không nên stub reserve/charge vì chúng phải **không được gọi**. Sửa fixture thay vì bật `lenient()` toàn class.

## 13. Nhánh lỗi và thứ tự: một ma trận kiểm thử có thể review

Một cách review coverage cho checkout:

| Test case | Dữ liệu mock được cấu hình | Assertion quan trọng | Tương tác bắt buộc/bị cấm |
| --- | --- | --- | --- |
| Thành công | Reserve trả reservation; charge trả receipt | `CheckoutReceipt` đúng | reserve → charge; **never release** |
| Decline | Reserve trả reservation; charge ném decline | Cùng exception decline | reserve → charge → release |
| Release lỗi | Charge decline; `doThrow` ở release | `CompensationFailedException` giữ cả hai lỗi | đã thử release |
| Kho hết | Reserve ném `OutOfStockException` | Exception kho đúng | **không charge, không release** |
| Reserve trả null | Reserve trả null | `IllegalStateException` | **không charge** |
| Input sai | Không cần stub | `IllegalArgumentException` | **không tương tác port** |
| Timeout/unknown | Charge ném `PaymentOutcomeUnknownException` | Same exception | **không release** |
| Receipt null | Charge trả null | Unknown error | **không release** |
| Payment ID rỗng | Charge trả receipt hỏng | Unknown error | **không release** |
| Gateway lỗi khác decline | Charge ném lỗi phân loại khác | Không nuốt/mask lỗi | **không tự release** |
| Đối số payment | Charge phản hồi theo matcher, captor argument | Order ID/amount đúng | Không giải phóng sau success |
| State với fake | Charge decline/success | Lượng hàng và reservation state đúng | Fake cập nhật state theo business |

Một bài thực hành tổng hợp tốt **không chỉ liệt kê happy path và exception**, mà còn có những **negative assertions** bảo vệ side effect bị cấm.

## 14. Sửa một implementation có bug: bù trừ bị bỏ qua

Phản ví dụ:

~~~java
try {
    payment = payments.charge(
            command.orderId(), command.amount());
} catch (PaymentDeclinedException declined) {
    // BUG: không giải phóng reservation.
    throw declined;
}
~~~

Những test chỉ assert:

~~~java
assertThrows(
        PaymentDeclinedException.class,
        () -> service.checkout(COMMAND));
~~~

vẫn có thể pass. Nhưng:

~~~java
verify(inventory).release(HELD);
~~~

sẽ fail, và fake-state test sẽ thấy available còn **3** thay vì **5**. Cả hai cung cấp bằng chứng bổ sung cho cùng failure mode.

### 14.1. Bù trừ sai đối tượng

Phản ví dụ:

~~~java
inventory.release(
        new Reservation(
                "RSV-OTHER", "ORD-42", "SKU-7", 2));
~~~

Nếu test chỉ `verify(inventory).release(any())`, nó có thể pass vì chỉ xác nhận **có lời gọi**. Dùng `verify(inventory).release(HELD)` hoặc captor assert reservation ID để bảo vệ hợp đồng.

### 14.2. Bù trừ sai thứ tự

Phản ví dụ:

~~~java
inventory.release(held);
payments.charge(
        command.orderId(), command.amount());
~~~

Test chỉ verify từng method có thể bỏ qua thứ tự. `InOrder` trong bài bảo vệ reserve → charge → release **cho kịch bản decline**.

### 14.3. Bù trừ sau thanh toán thành công

Phản ví dụ:

~~~java
PaymentReceipt payment = payments.charge(...);
inventory.release(held); // BUG: happy path không được release.
return receipt;
~~~

Test `successfulChargeReturnsReceiptWithoutRelease` có assertion `never().release` nên sẽ đỏ. Một test chỉ assert `CheckoutReceipt` có thể không phát hiện được side effect sai này.

### 14.4. Bắt mọi RuntimeException

Phản ví dụ:

~~~java
try {
    payment = payments.charge(...);
} catch (RuntimeException error) {
    inventory.release(held);
    throw error;
}
~~~

Test `unknownPaymentOutcomeMustNotReleaseYet` hoặc `unclassifiedGatewayErrorIsNotTreatedAsDecline` sẽ phát hiện release ngoài chính sách. Đây không phải “Mockito khó tính”; đó là một bug điều phối có thể khiến tình trạng tiền/kho mâu thuẫn.

### 14.5. Nuốt lỗi bù trừ

Phản ví dụ:

~~~java
try {
    inventory.release(held);
} catch (RuntimeException ignored) {
    // Giả vờ release đã hoàn tất.
}
throw declined;
~~~

Test `failedCompensationKeepsBothFailuresVisible` bắt buộc nhận `CompensationFailedException` với cả hai lỗi, nên cách nuốt exception sẽ không pass.

## 15. Từ unit test sang integration test: khoảng trống còn lại

Mockito verification cho service biết `release` **được yêu cầu**; fake-state test biết lượng hàng **trong fake** được hoàn lại. Nhưng muốn tuyên bố inventory production đã được giải phóng, phải kiểm tra adapter thật hoặc trạng thái từ hệ thống ngoài trong môi trường thử nghiệm.

| Khoảng trống | Hướng kiểm thử bổ sung |
| --- | --- |
| Adapter gửi đúng `reservationId`, HTTP verb/path, header | Adapter/contract test dùng server thử nghiệm |
| Kho lưu reservation trong DB, có transaction/unique constraint | DB integration test |
| Release được gửi nhưng response bị mất | Idempotency/reconciliation contract test |
| Hai worker đồng thời reserve/charge cùng order | Concurrency + durable state/unique key |
| Release bị từ chối hoặc provider down | Error mapping + retry policy + workflow test |
| Charge timeout có thể đã thành công | Payment lookup/idempotency contract test |
| Crash sau reserve nhưng trước charge | Durable saga state + recovery test |
| Receipt đã phát nhưng DB ghi đơn lỗi | Transaction/outbox/refund design test |

### 15.1. Không dùng mock PaymentGateway để chứng minh payment thật đã thất bại

~~~java
when(payments.charge(...))
        .thenThrow(new PaymentDeclinedException("Declined"));
~~~

là **giả định đầu vào của test**, không phải bằng chứng một provider thật sẽ luôn dùng cùng exception hay không bao giờ charge trước khi decline.

Adapter cần test mapping từ mã trạng thái/error body thực sang `PaymentDeclinedException` hoặc `PaymentOutcomeUnknownException`; trường hợp chưa rõ phải có chiến lược xử lý theo hợp đồng provider.

### 15.2. Kiểm tra idempotency ở boundary

Một inventory adapter production có thể nhận:

~~~text
POST /reservations/RSV-99/release
Idempotency-Key: release:ORD-42:RSV-99
~~~

Đây là **định dạng minh họa**, không phải API thực của nhà cung cấp. Một contract test có thể xác minh key ổn định khi retry và provider không cộng hàng hai lần. Unit test chỉ verify `release(HELD)` một lần **không chứng minh** behavior này.

### 15.3. Không xem transaction rollback là tương đương compensation

Nếu inventory reserve và payment charge nằm ở hai dịch vụ khác nhau, rollback một transaction database cục bộ của checkout **không rollback giao dịch phía provider**. Nhánh bù trừ là một tương tác nghiệp vụ riêng, có thể cần saga/outbox và retry lâu dài.

## 16. Bất đồng bộ, callback và phạm vi bài thực hành

Mã chính ở mục 5 dùng `PaymentGateway.charge` **đồng bộ** để kịch bản bù trừ dễ theo dõi. Nhưng API production có thể dùng callback hoặc `CompletableFuture`.

Ví dụ giao diện khác:

~~~java
interface AsyncPaymentGateway {
    CompletableFuture<PaymentReceipt> chargeAsync(
            String orderId, BigDecimal amount);
}
~~~

Một unit test có thể mô phỏng future đã lỗi:

~~~java
PaymentDeclinedException declined =
        new PaymentDeclinedException("Declined");

when(asyncPayments.chargeAsync("ORD-42", AMOUNT))
        .thenReturn(
                CompletableFuture.failedFuture(declined));
~~~

Đây là **ví dụ rời cho một SUT async khác**, không phải method hiện có trong `CheckoutService` của bài. Với API future, service phải có handler theo từng kết quả, và test cần đợi đúng completion signal thay vì giả định exception từ worker xuất hiện trực tiếp ở caller.

### 16.1. Một Future bị complete exceptionally được quan sát khác sync exception

~~~java
CompletionException completion = assertThrows(
        CompletionException.class,
        () -> future.join());

assertSame(declined, completion.getCause());
~~~

Với `future.get(timeout)`, wrapper thường là `ExecutionException`. Không khẳng định `join` và `get` ném cùng class. Nếu cần kiểm tra callback release ở worker, **chờ future của toàn bộ workflow hoàn tất** trước khi verify.

### 16.2. Không dùng Thread.sleep thay completion

~~~java
Thread.sleep(100);
verify(inventory).release(HELD);
~~~

có thể flaky: callback chưa chạy, hoặc release còn đang chờ I/O. Với unit test async, dùng `CompletableFuture`, `CountDownLatch`, executor có thể điều khiển hoặc scheduler fake để tạo thứ tự xác định.

### 16.3. Tránh chia sẻ mock giữa các worker còn chạy

Nếu test kết thúc trước khi callback hoàn tất, worker có thể tiếp tục gọi mock sau khi fixture đã bị dọn hoặc trong lúc test khác đang chạy. Không re-stub/reset mock khi thread khác còn sử dụng. Thiết lập stubbing trước, chạy SUT, chờ completion và mới assert/verify.

## 17. Khi nào nên dùng fake, stub, spy hoặc object thật?

| Phụ thuộc | Mục tiêu test | Lựa chọn hợp lý |
| --- | --- | --- |
| `PaymentGateway` | Thu tiền thành công, decline, timeout, verify request | Mockito mock |
| `InventoryReservations` | Order of calls, release đúng reservation | Mockito mock |
| `InventoryReservations` | Lượng stock tăng giảm trong một kịch bản | Fake in-memory nhỏ |
| `CheckoutCommand`, `Reservation` | Dữ liệu bất biến | Record **thật** |
| Bộ tính tiền/validation thuần | Kiểm tra logic tính toán | Object **thật** |
| Adapter inventory HTTP/DB | URL, serialization, transaction và state thật | Integration/contract test |
| Một service production có nhiều I/O | Muốn chạy một phần method thật | Tránh spy nếu có thể; tách port rồi mock |

**Không có quy tắc “tất cả dependency phải mock”.** Hãy thay những phần gây I/O hoặc nondeterminism theo đúng câu hỏi kiểm thử. Giữ SUT và value object thật là điều quan trọng nhất để bài thực sự kiểm tra nghiệp vụ.

## 18. Kiểm tra chất lượng: test phải bắt được các thay đổi sai có ý nghĩa

Một test có thể có rất nhiều `verify` nhưng vẫn không bảo vệ hành vi cốt lõi. Cách rà lại bộ test là thử nghĩ về **một mutation** làm sai nghiệp vụ:

| Thay đổi sai có chủ đích trong SUT | Test nào nên đỏ? | Vì sao? |
| --- | --- | --- |
| Bỏ `inventory.release(held)` trong catch decline | `declinedChargeReleasesSameReservationAndRethrows` | Thiếu interaction bù trừ |
| Release trước khi gọi charge | Test decline dùng `InOrder` | Thứ tự nghiệp vụ sai |
| Release cả khi charge thành công | `successfulChargeReturnsReceiptWithoutRelease` | Side effect bị cấm |
| Catch mọi RuntimeException và release | `unknownPaymentOutcomeMustNotReleaseYet` | Bù trừ sai khi chưa biết payment |
| Release một reservation khác ID | Test decline với `release(HELD)` | Chọn nhầm tài nguyên |
| Nuốt lỗi release và ném decline như bình thường | `failedCompensationKeepsBothFailuresVisible` | Che sự cố compensation |
| Thử charge thêm lần thứ hai sau decline | `times(1)` ở test decline | Có thể gây tác dụng thanh toán trùng |
| Bỏ validation amount dương | `invalidCommandDoesNotTouchExternalPorts` | Input sai vẫn đi tới I/O |
| Charge dù reserve ném `OutOfStockException` | `outOfStockDoesNotAttemptPaymentOrRelease` | Thu tiền khi không có hàng |
| Trả success với `paymentId` rỗng | `blankPaymentIdDoesNotCauseRelease` | Không có xác nhận hợp lệ |
| Không truyền đúng order ID/amount vào gateway | `captorChecksBusinessArgumentsSentToGateway` | Vi phạm identity/số tiền |
| Bỏ cập nhật stock trong fake.release | `declinedPaymentRestoresAvailableStock` | State không hồi phục trong mô hình |

Đây là **mutation review thủ công**, không phải bằng chứng đã chạy mutation tool. Trong STEP 4, mục tiêu là viết tri thức và tình huống test; việc chạy Gradle và Content QA thuộc các bước kiểm tra sau.

### 18.1. Một mutation có thể bị bắt bởi nhiều assertion

Ví dụ bỏ release sẽ làm cả `verify(inventory).release(HELD)` và fake-state test đỏ. Hai test có thể trùng failure mode nhưng vẫn cung cấp **hai mức bằng chứng khác nhau**. Khi suite quá lớn, có thể giữ test trọng tâm và giảm các test có cùng mục tiêu để tránh chi phí dư thừa.

### 18.2. Không lấy coverage làm bằng chứng duy nhất

Line coverage có thể đạt mức cao với một test chỉ chạy qua catch rồi assert exception. Nhưng nếu test không xác minh compensation, lỗi bỏ release vẫn lọt. Hãy tự hỏi:

> Nếu tôi cố tình xóa lệnh release, test nào thất bại và thông báo có giúp tìm đúng nguyên nhân không?

Nếu câu trả lời là “không test nào”, bộ test vẫn thiếu hợp đồng quan trọng dù coverage cao.

## 19. Bẫy argument matcher trong kịch bản bù trừ

### 19.1. Matcher quá rộng có thể che release sai reservation

~~~java
verify(inventory).release(any(Reservation.class));
~~~

chỉ bảo đảm đã có một release nhận object kiểu `Reservation` không null. Nếu SUT truyền reservation của **đơn hàng khác**, test vẫn có thể xanh.

Ưu tiên khi contract yêu cầu exact resource:

~~~java
verify(inventory).release(HELD);
~~~

hoặc dùng captor để assert `reservationId` và `orderId`. Không dùng `any()` chỉ vì nó làm một test sai dữ liệu trở nên xanh.

### 19.2. Không trộn raw argument với matcher

Ví dụ một port khác:

~~~java
when(payments.charge(
        eq("ORD-42"),
        any(BigDecimal.class)))
        .thenReturn(new PaymentReceipt("PAY-10"));
~~~

Khi một argument trong cùng method invocation dùng matcher, những argument còn lại cũng phải có matcher như `eq(...)`.

Phản ví dụ:

~~~java
// SAI: raw "ORD-42" trộn với matcher.
when(payments.charge(
        "ORD-42",
        any(BigDecimal.class)))
        .thenReturn(new PaymentReceipt("PAY-10"));
~~~

Mockito có thể báo `InvalidUseOfMatchersException`, không phải lỗi nghiệp vụ checkout. Với một test chỉ có một order, literal chính xác ở cả hai argument thường rõ hơn.

### 19.3. BigDecimal.equals có xét scale

~~~java
new BigDecimal("30.0").equals(
        new BigDecimal("30.00")); // false
~~~

Nếu SUT truyền amount từ DTO có scale khác, literal `AMOUNT = new BigDecimal("30.00")` có thể không khớp. Trước khi nới matcher bằng `argThat(a -> a.compareTo(AMOUNT) == 0)`, cần biết **scale có phải hợp đồng thanh toán hay không**. Nếu amount phải có hai chữ số thập phân, hãy giữ yêu cầu scale và sửa normalization ở đúng nơi.

### 19.4. any(Class) không phải matcher cho null

`any(Reservation.class)` chỉ khớp object `Reservation` không null trong Mockito hiện đại. Nếu cần kiểm tra rằng **không có lời gọi release nào kể cả null**, cân nhắc `verify(inventory, never()).release(any())` vì `any()` không giới hạn kiểu và có thể khớp null, hoặc dùng `nullable(Reservation.class)`; điều nào phù hợp phụ thuộc chữ ký và mục tiêu test.

Ví dụ hiện tại **không bao giờ hợp lệ khi release null**, nhưng negative assertion muốn bảo vệ mọi release. Có thể dùng:

~~~java
verify(inventory, never()).release(any());
~~~

để cấm mọi argument, kể cả null. Trong bộ test chính, matcher `any(Reservation.class)` đã đủ để chứng minh không có lệnh release với reservation hợp lệ, nhưng nó **không có cùng phạm vi** với lời khẳng định “không có invocation release nào”. Với quy tắc nghiêm ngặt, hãy chọn matcher theo phạm vi thực sự cần bảo vệ.

### 19.5. Khi có nhiều invocation trên cùng mock

Mockito `verify(inventory).release(HELD)` mặc định kiểm tra đúng **một invocation khớp**. Nó không cấm thêm release với object khác. Nếu nghiệp vụ yêu cầu tuyệt đối không có một release nào khác trong cùng kịch bản, có thể:

~~~java
verify(inventory, times(1)).release(HELD);
verify(inventory, times(1)).reserve(
        "ORD-42", "SKU-7", 2);
verifyNoMoreInteractions(inventory);
~~~

Nhưng `verifyNoMoreInteractions` có thể làm test giòn nếu sau này thêm method hợp lệ không liên quan bù trừ. Chỉ dùng khi **không có thêm interaction trên inventory** là một phần của contract; không sử dụng nó theo phản xạ trên mọi mock.

## 20. Kiểm thử lỗi kép và chính sách xử lý sự cố

Có ba trường hợp thường bị gộp sai:

**A. Payment decline và release thành công**

- Payment có bằng chứng từ chối.
- Release đã được gọi và không ném exception theo mock.
- SUT ném lại `PaymentDeclinedException` gốc.
- Không tuyên bố kho production đã được hoàn trả chỉ vì mock return.

**B. Payment decline và release thất bại**

- Payment vẫn là decline xác định.
- Hành động bù trừ đã thử nhưng không thành công.
- SUT ném `CompensationFailedException` với cause và suppressed.
- Hệ thống thật cần durable state/alert và có thể retry release theo idempotency key.

**C. Payment chưa biết kết quả**

- Không có bằng chứng charge đã thành công hay chắc chắn bị từ chối.
- Không tự release theo chính sách bài.
- Cần payment lookup và trạng thái `PAYMENT_UNKNOWN` được điều phối.
- Retry charge mù quáng có thể dẫn tới double-charge.

### 20.1. Nhật ký vận hành không nên chứa bí mật

Khi thiết kế logging production cho lỗi kép, chỉ ghi những trường được phép như:

~~~text
orderId=ORD-42
reservationId=RSV-99
workflowState=COMPENSATION_REQUIRED
paymentErrorType=PaymentDeclinedException
compensationErrorType=InventoryUnavailableException
~~~

Không tự log card number, token xác thực, toàn bộ request body hoặc raw payment response nếu không có chính sách xử lý dữ liệu nhạy cảm. Test fixture dùng mã giả, không đưa dữ liệu khách hàng thật vào Markdown.

### 20.2. Không xem swallowed exception là xử lý “resilient”

Nuốt lỗi release rồi coi như không có gì xảy ra chỉ giảm tiếng ồn của test, **không khôi phục tài nguyên**. Một hệ thống resilient cần biết workflow nào đang pending, có khả năng truy vấn/retry an toàn và có cảnh báo khi không đạt deadline.

## 21. Thiết kế idempotency và durable workflow cho bước tiếp theo

Mã demo là một **unit-test seam**, không phải một saga engine hoàn chỉnh. Nếu phát triển thành production, cần quyết định rõ ba ID:

- **Order ID**: định danh nghiệp vụ của yêu cầu checkout.
- **Reservation ID**: định danh lần giữ hàng để release đúng tài nguyên.
- **Payment idempotency key**: khóa mà provider hỗ trợ để cùng một yêu cầu charge bị gửi lại không dẫn đến nhiều khoản thu, theo contract provider.

Một mô hình workflow tối thiểu:

~~~mermaid
stateDiagram-v2
    [*] --> VALIDATING
    VALIDATING --> RESERVING: request hợp lệ
    RESERVING --> RESERVED: reserve success
    RESERVING --> FAILED: out of stock
    RESERVED --> CHARGING: gọi provider
    CHARGING --> PAID: confirmed success
    CHARGING --> RELEASE_REQUIRED: confirmed decline
    CHARGING --> PAYMENT_UNKNOWN: timeout / ambiguous
    RELEASE_REQUIRED --> DECLINED: confirmed release
    RELEASE_REQUIRED --> COMPENSATION_PENDING: release failed
    PAYMENT_UNKNOWN --> PAID: query confirms paid
    PAYMENT_UNKNOWN --> RELEASE_REQUIRED: query confirms not paid
    COMPENSATION_PENDING --> DECLINED: retry release idempotent
    PAID --> [*]
    DECLINED --> [*]
    FAILED --> [*]
~~~

Sơ đồ này mô tả **thiết kế mở rộng đề xuất**, không phải state machine đã được implement trong `CheckoutService` ở mục 5. Nếu sử dụng thực tế:

1. Lưu trạng thái trước/sau tác động ngoài với commit rõ.
2. Khi charge chưa xác định, truy vấn status theo idempotency key.
3. Không tự động charge lại khi không biết request trước đã thành công chưa.
4. Dùng workflow/outbox để khởi động lại sau crash.
5. Bảo vệ concurrent requests cùng order ID bằng unique constraint/lock phù hợp.
6. Thiết kế release idempotent hoặc phát hiện duplicate bằng reservation ID.
7. Thử các failure mode bằng integration/concurrency tests với adapter thật.

Không phải chỉ thêm một `AtomicBoolean` hay `verify(times(1))` là đã có exactly-once processing xuyên nhiều JVM.

## 22. Hướng tổ chức kiểm thử theo rủi ro

| Loại kiểm thử | Câu hỏi cần trả lời | Công cụ/môi trường |
| --- | --- | --- |
| Unit service | Decline có gọi đúng release sau charge không? | Mockito + JUnit Jupiter |
| Unit service | Unknown outcome có bị release nhầm không? | Mockito `thenThrow` + `never` |
| Unit state | Sau decline, tồn kho trong mô hình có về mức trước không? | Fake inventory tự viết |
| Adapter contract | Payment error code nào được coi definitive decline? | HTTP stub server / provider contract |
| Inventory contract | Release ID đúng và có idempotent không? | Test adapter/provider sandbox |
| DB integration | Workflow state được ghi bền và có unique order không? | DB test phù hợp |
| Concurrency | Hai checkout đồng thời có double-charge không? | Latch/barrier + DB/idempotency |
| E2E | Một order quan trọng đi qua nhiều hệ thống được không? | Môi trường thử nghiệm riêng, dữ liệu an toàn |
| Resilience | Timeout, retry, crash và recovery hoạt động theo chính sách? | Controlled failure injection, scheduler, integration |

**Chọn một test đúng lớp để bảo vệ một rủi ro**, thay vì biến mọi test thành E2E hoặc mock mọi thứ đến mức không còn code thật cần kiểm tra.

### 22.1. Phân lớp CI

Có thể chạy unit Mockito và fake-state test trong mỗi PR. Chạy adapter/DB contract test trong pipeline tích hợp thích hợp, và provider sandbox/smoke test theo lịch hoặc khi thay hợp đồng. Không gửi payment thật từ unit suite. Đây là gợi ý tổ chức, phải điều chỉnh theo CI, quyền truy cập, quota và rủi ro của dự án.

### 22.2. Không bỏ unit test khi đã có E2E

E2E có thể kiểm tra một luồng thành công nhưng khó tạo ổn định các tình huống payment decline + release lỗi. Unit test chủ động tạo chính xác lỗi kép và cung cấp thông báo rõ nguyên nhân. Hai lớp test bổ sung nhau.

## 23. Troubleshooting: triệu chứng và cách xác minh

| Triệu chứng | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| `verify(inventory).release` thất bại | SUT không release khi decline | Kiểm tra catch đúng loại exception |
| `assertThrows(PaymentDeclinedException)` pass nhưng hàng không hồi | Test chỉ kiểm tra lỗi | Verify release; thêm fake-state test |
| Release được gọi với ID khác | SUT tạo/copy nhầm reservation | `verify(HELD)` hoặc `ArgumentCaptor` |
| Payment được gọi dù không có hàng | Service charge trước/không xử lý reserve failure | `verifyNoInteractions(payments)` |
| Release xảy ra trước charge | Sai orchestration | `InOrder` reserve → charge → release |
| Payment thành công vẫn release | Catch/finally sai phạm vi | `never().release(...)` ở happy path |
| Mockito báo `UnnecessaryStubbingException` | Stub chung không dùng trong test lỗi sớm | Stub trong test tương ứng |
| Mockito báo `InvalidUseOfMatchersException` | Trộn literal với `any/eq` | Dùng matcher nhất quán |
| Mockito báo `PotentialStubbingProblem` | Stub argument khác invocation trong strict mode | Kiểm tra order ID, amount scale, matcher |
| `when(inventory.release(...))` không biên dịch | release là method `void` | Dùng `doThrow(...).when(...)` |
| Test có lỗi nhưng nhận exception type khác | Release cũng lỗi hoặc SUT bọc exception | Assert cause và suppressed theo contract |
| Timeout lại làm release | Catch `RuntimeException` quá rộng | Phân loại definitive decline vs unknown |
| Mockito mock release pass nhưng kho thật không thay đổi | Adapter thực bị mock | Thêm contract/integration test |
| Test riêng pass, cả suite fail | State/mock dùng chung hoặc parallel race | Fixture mới mỗi test, dọn async work |
| Test flaky trên CI | Callback chưa hoàn tất, `Thread.sleep` | Future/latch có deadline rõ |
| Fake stock trở thành số âm | Fake không kiểm tra reserve hoặc có race | Sửa fake, tăng test invariant, integration concurrency |
| Test chứng minh charge một lần nhưng production charge hai lần | Retry/multi-instance và idempotency chưa được bảo vệ | Payment key + durable workflow |
| Lỗi recovery không tái hiện được | Chưa có durable state/failure injection | Bổ sung test state machine ở tầng thích hợp |

### 23.1. Quy trình debug bảy câu hỏi

1. **Điểm lỗi ở đâu?** Input validation, inventory reserve, payment charge hay inventory release?
2. **Payment có chắc chắn bị decline không?** Nếu chỉ timeout, không dùng test decline.
3. **Đúng reservation nào phải được release?** Kiểm tra ID và quantity.
4. **Tương tác có đúng thứ tự không?** Reserve → charge → release.
5. **Ngoại lệ nào tới caller?** Decline gốc hay compensation failure? Hai lỗi có được giữ lại không?
6. **Test đang kiểm tra interaction hay state?** Mockito verify khác fake available count và khác DB commit.
7. **Có rủi ro mạng/concurrency ngoài unit test không?** Ghi vào kế hoạch integration và recovery.

Không bắt đầu bằng `lenient()`, `reset(mock)` hoặc bỏ `verify` chỉ để làm suite xanh.

## 24. Bài tập thực hành theo mức độ

### Bài 1 — Tự dựng fixture

Tạo `CheckoutService` thật với hai mock, một `CheckoutCommand` hợp lệ và một `Reservation` có ID cố định. Giải thích vì sao không mock SUT.

### Bài 2 — Happy path

Stub inventory trả reservation, payment trả `PAY-10`. Assert `CheckoutReceipt` đúng và verify inventory **không release**.

### Bài 3 — Decline cơ bản

Dùng `thenThrow(new PaymentDeclinedException(...))`, gọi SUT và assert exception. Thêm verification release đúng reservation.

### Bài 4 — Thứ tự bù trừ

Dùng `InOrder` xác minh reserve → charge → release. Cố ý đổi SUT để release trước charge và quan sát test đỏ.

### Bài 5 — Không được charge khi thiếu hàng

Stub `inventory.reserve` ném `OutOfStockException`. Assert `verifyNoInteractions(payments)` và không release.

### Bài 6 — Input sai dừng sớm

Thử order ID rỗng, SKU null, quantity 0, amount âm. Không khai báo stub nào; assert không có tương tác port.

### Bài 7 — doThrow cho void

Stub `inventory.release` bằng `doThrow`, sau đó cho payment decline. Assert `CompensationFailedException`.

### Bài 8 — Bảo toàn cả hai lỗi

Trong bài 7, assert `getCause()` là object decline gốc, `getSuppressed()[0]` là object release error gốc.

### Bài 9 — Unknown outcome

Stub payment ném `PaymentOutcomeUnknownException`, assert service **không release**. Giải thích vì sao không thể coi network timeout là decline.

### Bài 10 — Phản hồi payment không hợp lệ

Cho payment trả null và trả receipt có payment ID trống. Assert `PaymentOutcomeUnknownException`, kiểm tra không release.

### Bài 11 — ArgumentCaptor

Dùng hai captor thu order ID và amount mà SUT gửi payment gateway. Assert chính xác `ORD-42` và `30.00`.

### Bài 12 — Reservation ID sai

Cố tình sửa SUT để release một reservation ID khác. Viết một assertion đủ chặt để phát hiện bug; vì sao `any(Reservation.class)` chưa đủ?

### Bài 13 — Fake inventory

Tạo fake có Map và reservation map. Với decline, assert lượng stock trở về ban đầu; với success, assert stock giảm và reservation còn active.

### Bài 14 — Mutation kiểm thử

Thử bỏ release, release sau success, bắt mọi RuntimeException và release hai lần. Test nào bắt được từng mutation?

### Bài 15 — Retry và idempotency

Một charge request có thể đã thành công trước khi timeout. Thiết kế idempotency key và workflow lookup; đề xuất test không cho phép charge mù quáng lần hai.

### Bài 16 — Callback bất đồng bộ

Đề xuất `AsyncPaymentGateway` trả `CompletableFuture`. Mô phỏng failure bằng `failedFuture`; đợi completion và verify release chỉ sau definitive decline. Không dùng sleep.

### Bài 17 — Recovery từ compensation failure

Thiết kế một trạng thái durable `COMPENSATION_PENDING`, retry theo reservation ID và test khởi động lại workflow sau crash. Chỉ ra những assertion không thể thực hiện bằng unit mock đơn thuần.

### Bài 18 — Review ranh giới kiểm thử

Lập bảng: hành vi nào kiểm tra được bằng Mockito, hành vi nào cần fake, hành vi nào cần adapter/DB/provider test. Giải thích vì sao unit xanh không có nghĩa kho/payment production chắc chắn đúng.

### Bài 19 — Bảo vệ dữ liệu nhạy cảm

Thiết kế event log khi decline/release failure chỉ giữ order ID, reservation ID, error type và trạng thái workflow, không in token/thẻ/payment payload.

### Bài 20 — Đánh giá test sau refactor

Refactor logic validation hoặc tách một mapper thuần bên trong service nhưng giữ contract. Test nào nên tiếp tục xanh? Giải thích vì sao không verify mọi helper nội bộ.

## 25. Tiêu chí tự đánh giá bài thực hành

Một lời giải có thể được review theo ma trận sau:

| Tiêu chí | Đạt yêu cầu khi |
| --- | --- |
| SUT thật | Test khởi tạo `new CheckoutService(...)` và chỉ double các port |
| Stub đúng nhánh | `thenThrow` cho decline, `doThrow` cho release void error |
| Kết quả | Assert đúng receipt/exception/cause/suppressed |
| Compensation | Verify release đúng reservation **sau** payment decline |
| Ngăn side effect | Never release sau success/unknown; không charge khi invalid/out of stock |
| Thứ tự nghiệp vụ | `InOrder` chỉ bảo vệ reserve → charge → release |
| Data contract | Order ID và amount được stub/verify/capture chính xác |
| Vòng đời test | Mock/fake mới mỗi test, không để state tràn |
| Rủi ro unknown outcome | Không diễn giải timeout như decline chắc chắn |
| Giới hạn bằng chứng | Phân biệt verify mock, fake state và integration thật |
| Độ bền | Không over-verify helper; test bắt bug hành vi sau mutation |
| Tài liệu | Có lý do rõ cho chính sách bù trừ và cách recovery |

Không chấm bài bằng “càng nhiều mock càng tốt”. Một test đủ tốt là test **đọc lên thấy rõ điều kiện, kết quả và side effect quan trọng**, phát hiện được lỗi nghiệp vụ và không lệ thuộc vào chi tiết implementation không được yêu cầu.

## 26. Checklist trước khi kết thúc

- [ ] Biết định nghĩa hành vi bù trừ sau payment decline xác định.
- [ ] Phân biệt compensation với SQL rollback và retry.
- [ ] Biết lý do không tự release khi payment outcome còn unknown.
- [ ] Xác định rõ các port có thể mock: `InventoryReservations` và `PaymentGateway`.
- [ ] Chạy `CheckoutService` thật trong test.
- [ ] Tạo fixture với order ID, amount và reservation ID nhất quán.
- [ ] Dùng `when(...).thenReturn` cho reserve thành công.
- [ ] Dùng `when(...).thenThrow` mô phỏng payment decline.
- [ ] Dùng `doThrow(...).when(...)` mô phỏng lỗi release method void.
- [ ] Assert cùng exception decline khi release thành công.
- [ ] Assert cả decline cause và release suppressed khi bù trừ thất bại.
- [ ] Dùng `InOrder` kiểm tra reserve → charge → release nếu đó là contract.
- [ ] Kiểm tra release đúng reservation, không chỉ matcher `any()` quá rộng.
- [ ] Biết `never()` khác `verifyNoInteractions`.
- [ ] Không gọi payment khi validation hoặc reserve thất bại.
- [ ] Không release sau payment thành công.
- [ ] Không release ngay nếu payment chưa biết kết quả.
- [ ] Không coi receipt null/ID rỗng là decline chắc chắn.
- [ ] Biết dùng `ArgumentCaptor` cho order ID, amount và reservation.
- [ ] Không trộn raw argument với Mockito matcher trong cùng invocation.
- [ ] Chỉ khai báo stub cần dùng trong từng test; giữ strict stubbing.
- [ ] Không dùng `Mockito.reset` để che fixture dùng chung.
- [ ] Dùng fake state khi muốn chứng minh available stock đổi trong mô hình test.
- [ ] Không coi Mockito `verify(release)` là bằng chứng kho production đã cập nhật.
- [ ] Biết idempotency key, durable workflow và reconciliation là việc cần thiết ở hệ thống thật.
- [ ] Không dùng `Thread.sleep` để đoán callback đã hoàn tất.
- [ ] Không lưu card number, access token hoặc raw payment body trong log test.
- [ ] Test vẫn bền khi refactor nội bộ hợp lệ.
- [ ] Có thể chỉ ra ít nhất một mutation mà mỗi test quan trọng sẽ bắt được.

## 27. Tóm tắt: bù trừ phải được quan sát như một hành vi, không chỉ một ngoại lệ

**Điểm cốt lõi của bài** là: khi thanh toán bị từ chối sau khi giữ hàng, test phải chứng minh **bù trừ đã được yêu cầu với đúng reservation và đúng thứ tự**, chứ không chỉ thấy `assertThrows(PaymentDeclinedException.class)` thành công.

Với Mockito:

- `thenThrow` tạo **lỗi decline chắc chắn** từ cổng thanh toán.
- `verify` và `InOrder` bảo vệ reserve → charge → release.
- `never`/`verifyNoInteractions` bảo vệ các tác động **không được phép xảy ra**.
- `doThrow` đưa lỗi vào phương thức bù trừ `void`.
- `assertSame`, `getCause` và `getSuppressed` kiểm tra mất mát thông tin khi có lỗi kép.
- `ArgumentCaptor` giúp quan sát chính xác dữ liệu tại ranh giới.
- Fake inventory bổ sung kiểm tra **trạng thái mô hình** sau compensation.

Điều quan trọng hơn cú pháp là **phân loại đúng kết quả thanh toán**: *definitive decline* khác *unknown outcome*. Trường hợp unknown cần theo dõi/reconciliation, không tự xử lý như decline. Một hệ thống production còn cần durability, idempotency và integration tests; Mockito chỉ kiểm tra logic điều phối bên trong ranh giới đã mô phỏng.

**Ghi nhớ:** kiểm thử tổng hợp tốt không mô phỏng cho mọi thứ “đều thành công”, cũng không coi mọi exception là cùng một lỗi. Nó tạo đúng failure mode, gọi **SUT thật**, kiểm tra tác dụng bù trừ và những tác động bị cấm, đồng thời mô tả trung thực điều mà các double không thể chứng minh.




