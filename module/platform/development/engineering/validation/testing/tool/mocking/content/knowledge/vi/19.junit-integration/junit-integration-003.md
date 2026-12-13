# @Nested và cách tổ chức nhiều ngữ cảnh kiểm thử

## 1. Vì sao nên nhóm unit test theo ngữ cảnh?

Khi dùng **JUnit Jupiter (JUnit 5)** và **Mockito** để kiểm thử Java, một service thường có nhiều nhánh: dữ liệu đầu vào không hợp lệ, không tìm thấy đối tượng, đối tượng chưa sẵn sàng, phụ thuộc trả kết quả thành công hoặc thất bại. Nếu dồn mọi test vào một lớp phẳng với cùng một `@BeforeEach`, phần chuẩn bị dữ liệu có thể dài, khó tìm và dễ tạo **stubbing không được dùng**.

`@Nested` của JUnit Jupiter cho phép tổ chức những trường hợp kiểm thử theo **ngữ cảnh phân cấp**: lớp ngoài chứa các thành phần dùng chung, lớp con biểu diễn điều kiện, lớp lồng sâu hơn biểu diễn một kết quả cụ thể. Mỗi nhánh có thể có `@BeforeEach` riêng để chuẩn bị những thứ thật sự cần thiết.

Ví dụ về ý định:

~~~text
CheckoutService
├── Khi mã đơn không hợp lệ
│   ├── Mã rỗng → từ chối trước khi gọi repository
│   └── Mã null → từ chối trước khi gọi repository
├── Khi đơn tồn tại và sẵn sàng
│   ├── Cổng thanh toán chấp nhận → phát sự kiện đã thanh toán
│   └── Cổng thanh toán từ chối → không phát sự kiện
├── Khi đơn chưa sẵn sàng
│   └── Không gọi cổng thanh toán
└── Khi không tìm thấy đơn
    └── Trả lỗi không tồn tại
~~~

Đây không chỉ là cách làm đẹp báo cáo. **Cấu trúc test mô tả các tiền điều kiện và kết quả nghiệp vụ**, giảm số lần lặp lại setup và cho phép Mockito kiểm tra đúng tương tác ở ranh giới phụ thuộc.

Sau bài này, bạn sẽ biết:

- Tạo `@Nested` đúng cách trong JUnit Jupiter và đặt tên ngữ cảnh dễ hiểu bằng `@DisplayName`.
- Phân biệt vòng đời `@BeforeEach` của lớp ngoài và lớp lồng nhau.
- Kết hợp `@ExtendWith(MockitoExtension.class)`, `@Mock` và service thật trong các ngữ cảnh.
- Đặt stubbing theo từng nhánh để tránh `UnnecessaryStubbingException` dưới strict stubbing.
- Viết test xác minh **kết quả và tương tác quan trọng**, không khóa vào toàn bộ chi tiết triển khai.

## 2. `@Nested` hoạt động thế nào?

Một lớp được đánh dấu `@Nested` là **lớp thành viên bên trong không phải `static`** của lớp test JUnit Jupiter:

~~~java
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Nested;
import org.junit.jupiter.api.Test;

@DisplayName("Đặt hàng")
class CheckoutTest {

    @Nested
    @DisplayName("Khi đầu vào không hợp lệ")
    class InvalidRequest {

        @Test
        @DisplayName("Từ chối mã đơn rỗng")
        void rejectsBlankOrderId() {
            // Act + Assert.
        }
    }
}
~~~

`InvalidRequest` không có từ khóa `static`. Vì vậy, nó có thể truy cập các trường và phương thức của `CheckoutTest`, ví dụ service thật hoặc các trường `@Mock` của lớp ngoài.

JUnit Jupiter phát hiện `@Test` bên trong `@Nested` như những test thông thường, nhưng biểu diễn tên và vòng đời theo cấu trúc lớp cha–con. Với `@Nested` nhiều tầng, mỗi tầng có thể thêm phần ngữ cảnh để báo cáo rõ hơn.

| Thành phần | Vai trò | Khuyến nghị |
| --- | --- | --- |
| Lớp test ngoài | Chứa service, các mock và setup thực sự dùng chung. | Không stub dữ liệu nghiệp vụ cho mọi nhánh nếu một số nhánh không cần. |
| `@Nested class` | Tạo một nhóm kịch bản có cùng tiền điều kiện. | Đặt tên mô tả điều kiện, ví dụ `WhenOrderExists`. |
| `@DisplayName` | Đặt tên hiển thị thân thiện trong kết quả test. | Viết như câu hành vi, không chỉ tên phương thức kỹ thuật. |
| `@BeforeEach` ở lớp ngoài | Chạy trước mỗi test, kể cả test trong các lớp lồng nhau. | Thường chỉ tạo đối tượng đang kiểm thử bằng constructor injection. |
| `@BeforeEach` trong nhóm | Chạy trước mỗi test thuộc nhóm và các nhóm con của nó. | Chỉ cấu hình stubbing mà **mọi** test con thật sự dùng. |
| `@Test` | Xác minh một kịch bản cụ thể. | Tách rõ Arrange–Act–Assert. |

**Đừng nhầm `@Nested` với nested static class thông thường.** Một `static class` chỉ được khai báo bên trong file Java không tự tạo phân cấp test theo cơ chế `@Nested` của JUnit Jupiter.

## 3. Vòng đời và thứ tự setup: ngoài trước, trong sau

Với cấu hình vòng đời mặc định của JUnit Jupiter (`PER_METHOD`), mỗi phương thức test dùng các instance test phù hợp với ngữ cảnh của nó. Khi test nằm trong một `@Nested`, JUnit tạo cấu trúc instance của lớp ngoài và lớp bên trong tương ứng.

Trước một test lồng nhau, JUnit thực hiện các phương thức `@BeforeEach` theo thứ tự **từ lớp ngoài vào lớp trong**. Với các callback `@AfterEach`, thứ tự tương ứng thường là **từ trong ra ngoài**.

Ví dụ rút gọn:

~~~java
class CheckoutTest {

    @BeforeEach
    void setUpOuter() {
        // 1. Tạo service từ mock.
    }

    @Nested
    class WithExistingOrder {

        @BeforeEach
        void setUpOrder() {
            // 2. Stub repository trả đơn tồn tại.
        }

        @Nested
        class WhenPaymentAccepted {

            @BeforeEach
            void setUpPayment() {
                // 3. Stub payment trả thành công.
            }

            @Test
            void publishesPaidEvent() {
                // 4. Chạy service và assert.
            }
        }
    }
}
~~~

Thứ tự cho riêng test `publishesPaidEvent` là:

~~~text
MockitoExtension khởi tạo mock và quản lý phiên test
   ↓
CheckoutTest.setUpOuter()
   ↓
WithExistingOrder.setUpOrder()
   ↓
WhenPaymentAccepted.setUpPayment()
   ↓
WhenPaymentAccepted.publishesPaidEvent()
   ↓
Các bước @AfterEach nếu có, rồi extension kết thúc phiên test
~~~

`@BeforeEach` của `WithExistingOrder` **không chạy** cho test trong nhóm `InvalidRequest` ở nhánh ngang hàng. Đây là lý do `@Nested` giúp cô lập stubbing theo ngữ cảnh.

**Lưu ý:** nhiều phương thức `@BeforeEach` cùng nằm ở một lớp không nên được viết theo giả định về thứ tự tùy ý. Nếu setup phải có trình tự, hãy diễn đạt bằng một phương thức setup rõ ràng hoặc tách tiền điều kiện thành các mức nested có quan hệ cha–con.

## 4. Ví dụ hoàn chỉnh với JUnit 5 và Mockito

Ta kiểm thử `CheckoutService` có ba phụ thuộc:

- `OrderRepository` cung cấp dữ liệu đơn hàng.
- `PaymentGateway` xác nhận khoản thanh toán.
- `EventPublisher` phát thông báo đã thanh toán.

**Đối tượng thật được kiểm thử là `CheckoutService`**. Ba cộng tác viên được thay bằng Mockito mock. Các nhánh nghiệp vụ:

1. Mã đơn hàng `null` hoặc rỗng → ném `IllegalArgumentException` **trước** khi gọi phụ thuộc.
2. Không tìm thấy đơn → ném `IllegalArgumentException`.
3. Đơn chưa sẵn sàng → ném `IllegalStateException` và **không gọi thanh toán**.
4. Đơn sẵn sàng nhưng cổng từ chối → trả `false`, không phát sự kiện.
5. Cổng chấp nhận → trả `true` và phát đúng một sự kiện.

### 4.1. Dependency kiểm thử

Với Java 17, một dự án Maven có JUnit Platform/Surefire tương thích có thể khai báo dependency minh họa:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.junit.jupiter</groupId>
        <artifactId>junit-jupiter</artifactId>
        <version>5.11.4</version>
        <scope>test</scope>
    </dependency>
    <dependency>
        <groupId>org.mockito</groupId>
        <artifactId>mockito-junit-jupiter</artifactId>
        <version>5.15.2</version>
        <scope>test</scope>
    </dependency>
</dependencies>
~~~

Các số phiên bản là ví dụ được ghim, không phải khẳng định bản phát hành mới nhất. `mockito-junit-jupiter` cung cấp `MockitoExtension`; test runner cần phát hiện test JUnit Jupiter.

### 4.2. File test tự chứa

Tạo file `src/test/java/demo/NestedMockitoContextsTest.java`:

~~~java
package demo;

import java.util.Optional;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Nested;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

@ExtendWith(MockitoExtension.class)
@DisplayName("CheckoutService")
class NestedMockitoContextsTest {

    record Order(String id, long amountCents, boolean ready) {}

    interface OrderRepository {
        Optional<Order> findById(String orderId);
    }

    interface PaymentGateway {
        boolean charge(String orderId, long amountCents);
    }

    interface EventPublisher {
        void publishPaid(String orderId);
    }

    static final class CheckoutService {
        private final OrderRepository orders;
        private final PaymentGateway payments;
        private final EventPublisher events;

        CheckoutService(OrderRepository orders,
                        PaymentGateway payments,
                        EventPublisher events) {
            this.orders = orders;
            this.payments = payments;
            this.events = events;
        }

        boolean checkout(String orderId) {
            if (orderId == null || orderId.isBlank()) {
                throw new IllegalArgumentException(
                    "Mã đơn hàng không hợp lệ");
            }

            Order order = orders.findById(orderId)
                .orElseThrow(() ->
                    new IllegalArgumentException(
                        "Không tìm thấy đơn hàng"));

            if (!order.ready()) {
                throw new IllegalStateException(
                    "Đơn hàng chưa sẵn sàng");
            }

            boolean paid =
                payments.charge(order.id(), order.amountCents());
            if (!paid) {
                return false;
            }

            events.publishPaid(order.id());
            return true;
        }
    }

    @Mock
    OrderRepository orders;

    @Mock
    PaymentGateway payments;

    @Mock
    EventPublisher events;

    private CheckoutService service;

    @BeforeEach
    void createService() {
        // Setup chung nhẹ: tạo service thật, chưa stub gì.
        service = new CheckoutService(orders, payments, events);
    }

    @Nested
    @DisplayName("Khi mã đơn không hợp lệ")
    class InvalidOrderId {

        @Test
        @DisplayName("Mã rỗng bị từ chối trước khi gọi phụ thuộc")
        void rejectsBlankId() {
            assertThrows(IllegalArgumentException.class,
                () -> service.checkout(" "));

            verifyNoInteractions(orders, payments, events);
        }

        @Test
        @DisplayName("Mã null bị từ chối trước khi gọi phụ thuộc")
        void rejectsNullId() {
            assertThrows(IllegalArgumentException.class,
                () -> service.checkout(null));

            verifyNoInteractions(orders, payments, events);
        }
    }

    @Nested
    @DisplayName("Khi đơn đã tồn tại và sẵn sàng")
    class WithReadyOrder {

        @BeforeEach
        void existingReadyOrder() {
            // Mọi test con trong nhóm này đều cần đơn ORD-7.
            when(orders.findById("ORD-7"))
                .thenReturn(Optional.of(
                    new Order("ORD-7", 125_000L, true)));
        }

        @Nested
        @DisplayName("Khi cổng thanh toán chấp nhận")
        class WhenPaymentAccepted {

            @BeforeEach
            void successfulPayment() {
                when(payments.charge("ORD-7", 125_000L))
                    .thenReturn(true);
            }

            @Test
            @DisplayName("Phát đúng một sự kiện đã thanh toán")
            void publishesPaidEvent() {
                assertTrue(service.checkout("ORD-7"));

                verify(payments).charge("ORD-7", 125_000L);
                verify(events).publishPaid("ORD-7");
            }
        }

        @Nested
        @DisplayName("Khi cổng thanh toán từ chối")
        class WhenPaymentRejected {

            @BeforeEach
            void unsuccessfulPayment() {
                when(payments.charge("ORD-7", 125_000L))
                    .thenReturn(false);
            }

            @Test
            @DisplayName("Trả false và không phát sự kiện")
            void doesNotPublishPaidEvent() {
                assertFalse(service.checkout("ORD-7"));

                verify(payments).charge("ORD-7", 125_000L);
                verifyNoInteractions(events);
            }
        }
    }

    @Nested
    @DisplayName("Khi đơn chưa sẵn sàng")
    class WithUnreadyOrder {

        @BeforeEach
        void unreadyOrder() {
            when(orders.findById("ORD-8"))
                .thenReturn(Optional.of(
                    new Order("ORD-8", 80_000L, false)));
        }

        @Test
        @DisplayName("Không gọi thanh toán hay phát sự kiện")
        void refusesWithoutPayment() {
            assertThrows(IllegalStateException.class,
                () -> service.checkout("ORD-8"));

            verifyNoInteractions(payments, events);
        }
    }

    @Nested
    @DisplayName("Khi không tìm thấy đơn")
    class WithMissingOrder {

        @Test
        @DisplayName("Báo lỗi và không gọi cổng bên ngoài")
        void throwsForUnknownOrder() {
            when(orders.findById("ORD-404"))
                .thenReturn(Optional.empty());

            assertThrows(IllegalArgumentException.class,
                () -> service.checkout("ORD-404"));

            verifyNoInteractions(payments, events);
        }
    }
}
~~~

Lớp này có **sáu test**: hai test ID không hợp lệ, một test thanh toán được chấp nhận, một test thanh toán bị từ chối, một test đơn chưa sẵn sàng và một test không tìm thấy đơn.

Điểm quan trọng không nằm ở số lượng test mà ở cấu trúc:

- `@ExtendWith(MockitoExtension.class)` đặt ở lớp ngoài; JUnit Jupiter áp dụng cấu hình extension cho các ngữ cảnh `@Nested` bên trong. Các trường `@Mock` của lớp ngoài được sử dụng khi chạy test con.
- `createService()` chỉ tạo **service thật** bằng các mock. Nó không giả định mọi nhánh đều truy vấn repository hoặc gọi thanh toán.
- `WithReadyOrder.existingReadyOrder()` chỉ áp dụng cho hai nhóm con xử lý `ORD-7`; các nhánh kiểm tra mã rỗng không nhận stub đó.
- `WhenPaymentAccepted` và `WhenPaymentRejected` có stubbing **khác nhau**, không đè lẫn nhau.
- `verify(events).publishPaid("ORD-7")` mặc định kiểm tra đúng **một** lần gọi khớp; `verifyNoInteractions(events)` kiểm tra không có bất kỳ tương tác nào với publisher trong nhánh từ chối.
- Test đơn chưa sẵn sàng chỉ stub repository và không stub `payments`, vì service phải từ chối **trước** khi gọi cổng này.

Trong dự án Maven có Surefire phù hợp, có thể chạy:

~~~powershell
mvn -Dtest=NestedMockitoContextsTest test
~~~

Kết quả kỳ vọng của mã là **6 tests, 0 failures, 0 errors**. Đây là dự kiến dựa trên ví dụ, không phải kết quả build đã được thực thi trong quá trình viết bài.

## 5. MockitoExtension và phạm vi của `@Mock` trong `@Nested`

JUnit Jupiter hỗ trợ kế thừa cấu hình extension theo cấu trúc nested test. Vì vậy, khai báo:

~~~java
@ExtendWith(MockitoExtension.class)
class OuterTest {
    @Mock OrderRepository orders;

    @Nested
    class WhenFound {
        @Test
        void testSomething() {
            // Truy cập trường orders từ enclosing instance.
        }
    }
}
~~~

là một cách phổ biến để mọi test con dùng chung **khai báo** mock nhưng không mặc định chia sẻ **lịch sử lời gọi** giữa các test. Với vòng đời `PER_METHOD`, các test được tạo và quản lý độc lập; MockitoExtension xử lý việc khởi tạo mock theo phiên của từng test.

**“Dùng chung khai báo” khác với “dùng chung cùng instance toàn suite”.** `@Mock` được khai báo một lần ở lớp ngoài để giảm trùng mã; việc một test đã stub hay verify mock không phải lý do để test khác dựa vào lịch sử đó.

Nếu chỉ một nhóm cần một dependency bổ sung, có thể đặt mock trong ngữ cảnh thích hợp:

~~~java
@Nested
class WhenSendingNotifications {
    @Mock NotificationGateway notifications;

    @Test
    void sendsNotice() {
        // Mock ở mức ngữ cảnh này do MockitoExtension quản lý.
    }
}
~~~

Đoạn trên chỉ minh họa cách khai báo, không phải một test chạy độc lập vì thiếu `NotificationGateway` và hành động của service. Trong trường hợp đơn giản, đặt mock ở lớp ngoài dễ đọc hơn; chia nhỏ chỉ khi thật sự giúp các nhóm độc lập.

### Có cần gọi `MockitoAnnotations.openMocks(this)` không?

Thông thường **không**, nếu `MockitoExtension` đã quản lý việc tạo mock. Tự gọi `openMocks(...)` lặp lại có thể tạo mock không như kỳ vọng hoặc làm test khó quản lý lifecycle. Chọn một cơ chế khởi tạo mock rõ ràng, nhất quán cho toàn lớp test.

## 6. Strict stubbing: vì sao setup ở lớp ngoài dễ gây lỗi?

Khi dùng `MockitoExtension`, chế độ strict stubbing thường phát hiện những stubbing không được sử dụng. Một cách tổ chức **không nên làm** là khai báo mọi phản hồi ở `@BeforeEach` lớp ngoài:

~~~java
@BeforeEach
void setUpEverything() {
    service = new CheckoutService(orders, payments, events);

    // SAI về thiết kế chung: test ID rỗng không cần stub này.
    when(orders.findById("ORD-7"))
        .thenReturn(Optional.of(new Order("ORD-7", 125_000L, true)));

    // Cả test đơn chưa sẵn sàng cũng không dùng stub payment này.
    when(payments.charge("ORD-7", 125_000L))
        .thenReturn(true);
}
~~~

Với test mã rỗng, service ném lỗi trước khi gọi `orders` hoặc `payments`. Hai stub trên không được dùng và có thể dẫn đến `UnnecessaryStubbingException` khi MockitoExtension kết thúc phiên test, **dù assertion về exception đã pass**.

Cách tổ chức tốt hơn:

~~~text
Outer @BeforeEach:
    new CheckoutService(orders, payments, events)

WithReadyOrder @BeforeEach:
    repository tìm thấy ORD-7

WhenPaymentAccepted @BeforeEach:
    payment trả true

WhenPaymentRejected @BeforeEach:
    payment trả false

InvalidOrderId:
    không có stubbing
~~~

**Điều kiện để đưa stub vào `@BeforeEach` của một nhóm:** mọi test con sử dụng setup ấy phải thực sự đi qua lời gọi khớp stub. Nếu nhóm con mới được thêm vào nhưng rẽ nhánh trước khi gọi repository, bạn nên chuyển stubbing vào test cụ thể hoặc một nhóm con hẹp hơn.

Đừng sửa `UnnecessaryStubbingException` bằng cách tự động thêm `lenient()` cho toàn bộ fixture. `lenient()` có giá trị trong một số tình huống đặc biệt, nhưng việc xóa hoặc đặt đúng vị trí stub không dùng vừa giữ nghiêm ngặt vừa làm test dễ hiểu hơn.

## 7. Thiết kế tên nhóm theo hành vi, không theo implementation

`@Nested` có thể biến bài test thành một bản đặc tả hành vi có điều kiện:

| Tên nhóm nên dùng | Điều kiện mô tả | Mục tiêu |
| --- | --- | --- |
| “Khi mã đơn không hợp lệ” | Validation không cho phép xử lý tiếp. | Ném exception và không chạm phụ thuộc. |
| “Khi đơn tồn tại và sẵn sàng” | Repository trả một đơn hợp lệ. | Kiểm tra các kết quả từ cổng thanh toán. |
| “Khi cổng từ chối” | `PaymentGateway.charge` trả `false`. | Không phát sự kiện đã thanh toán. |
| “Khi không tìm thấy đơn” | Repository trả `Optional.empty()`. | Báo lỗi và không thanh toán. |

Nên tránh một cây nhóm chỉ phản ánh trình tự method nội bộ như “sau khi gọi `normalize`”, “trước khi gọi `helperB`”, trừ khi thứ tự ấy chính là hợp đồng cần bảo vệ. Khi refactor từ hai helper thành một helper khác, nghiệp vụ có thể không đổi nhưng test theo implementation lại vỡ.

Độ sâu lồng nhau **không phải thước đo độ tốt**. Hai tầng ngữ cảnh thường đủ; nếu báo cáo test biến thành những tên dài, có nhiều trạng thái ẩn, hoặc người đọc phải lần theo bốn đến năm `@BeforeEach`, nên đơn giản hóa.

Một tiêu chí hữu ích: chỉ cần nhìn tên lớp `@Nested` cùng tên `@Test`, người đọc dự đoán được *với tiền điều kiện nào, hành vi nào sẽ xảy ra*.

## 8. `@Nested` không làm thay đổi các quy tắc Mockito

Các API Mockito hoạt động như trong test phẳng:

- `when(...).thenReturn(...)` là stubbing, không phải hành động của service.
- `verify(mock).method(...)` mặc định xác minh **một** lời gọi khớp.
- `verify(mock, never()).method(...)` xác nhận không có lời gọi khớp điều kiện; `verifyNoInteractions(mock)` xác nhận không có tương tác nào.
- Nếu một đối số dùng argument matcher như `anyString()` hoặc `eq(...)`, mọi đối số khác **trong cùng lời gọi mock** cũng phải dùng matcher.
- `ArgumentCaptor` vẫn có thể lấy payload thực sự service gửi tới mock; chỉ dùng khi cần kiểm tra dữ liệu phức tạp.
- `InOrder` vẫn có thể xác minh thứ tự khi nghiệp vụ đòi hỏi; `@Nested` tự nó không kiểm tra thứ tự.

Ví dụ muốn xác nhận một request phức tạp:

~~~java
record PaymentRequest(String orderId, long amountCents) {}

// Trong một test riêng có mock paymentRequestGateway:
ArgumentCaptor<PaymentRequest> captor =
    ArgumentCaptor.forClass(PaymentRequest.class);

verify(paymentRequestGateway).charge(captor.capture());
assertEquals("ORD-7", captor.getValue().orderId());
assertEquals(125_000L, captor.getValue().amountCents());
~~~

Đoạn này minh họa kỹ thuật **không thuộc chữ ký `PaymentGateway` trong ví dụ chính**. Nếu payload chỉ có hai field và kiểu `record` có `equals` theo giá trị, `verify(gateway).charge(expectedRequest)` thường còn đơn giản hơn captor.

Không biến `@Nested` thành lý do kiểm tra thêm mọi tương tác: test cấp unit nên bảo vệ **kết quả và các tương tác có ý nghĩa** tại ranh giới phụ thuộc, không phải toàn bộ chuỗi method call.

## 9. Các bẫy vòng đời thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| JUnit không phát hiện test trong lớp lồng | Lớp không phải `@Nested` hợp lệ hoặc test runner chưa hỗ trợ Jupiter. | Dùng `@Nested` trên inner class không `static`; kiểm tra cấu hình JUnit Platform. |
| Test con không dùng đúng mock | Tự tạo mock khác rồi inject nhầm, hoặc kết hợp nhiều cơ chế khởi tạo. | Inject các trường `@Mock` thực sự thuộc phiên test và dùng `MockitoExtension` thống nhất. |
| Assertion pass nhưng test vẫn báo `UnnecessaryStubbingException` | Stub ở `@BeforeEach` lớp ngoài/cha không được nhánh test sử dụng. | Di chuyển stub vào nhóm hoặc test thực sự cần nó. |
| Một test phụ thuộc kết quả chạy trước | Dùng state `static`, `PER_CLASS` hoặc cache mutable dùng chung thiếu kiểm soát. | Giữ test độc lập; không dựa vào thứ tự chạy. |
| Test đổi thứ tự chạy thì fail | Fixture có state chia sẻ hoặc giả định `@Test` theo thứ tự. | Tách trạng thái, làm rõ setup; không dùng `@Nested` để ép thứ tự. |
| `@BeforeEach` nhóm con đè stub của nhóm cha | Nhiều stub có phạm vi quá rộng hoặc điều kiện trùng nhau. | Chỉ stub ở một mức thật sự cần; tránh setup chồng chéo. |
| Một lớp nested quá sâu khó đọc | Quá nhiều tiền điều kiện hoặc nhóm theo chi tiết implementation. | Giảm độ sâu; chuyển dữ liệu lặp thành factory hoặc test helper đơn giản. |
| Test pass với mock nhưng adapter thật lỗi | Mock phản hồi theo giả định test dựng, không chạy I/O thật. | Thêm integration/contract test cho cổng thực tế. |

### Chú ý với `@TestInstance(PER_CLASS)` và state chia sẻ

JUnit Jupiter mặc định tạo instance test theo từng test (`PER_METHOD`). `@TestInstance(TestInstance.Lifecycle.PER_CLASS)` cho phép tái sử dụng một instance của lớp test trong một số cấu hình; điều đó có thể hữu ích với setup tốn kém hoặc một số yêu cầu lifecycle. Tuy nhiên, khi kết hợp `@Nested`, mock, mutable fixture và parallel execution, **việc chia sẻ state** dễ khiến các test phụ thuộc nhau.

Trong unit test Mockito thông thường, không cần đổi lifecycle chỉ để dùng `@Nested`. Nếu phải dùng `PER_CLASS`, hãy kiểm tra chính xác phạm vi state và cách MockitoExtension làm mới mock giữa các test, tránh giả định mọi trường sẽ tự reset theo cách test mong muốn.

### Không nhầm `@BeforeAll` với `@BeforeEach`

`@BeforeAll` dùng cho setup cấp lớp; `@BeforeEach` dùng cho setup trước từng test. Trong nested class không `static`, khả năng dùng `@BeforeAll` dạng instance phụ thuộc phiên bản JUnit và cấu hình lifecycle thích hợp; với ví dụ này **không cần `@BeforeAll`** vì các stub có phạm vi theo từng test.

Đừng đưa mock stubbing có trạng thái vào setup cấp suite chỉ để tiết kiệm vài dòng: lợi ích nhỏ có thể đánh đổi bằng test khó độc lập, rò tương tác hoặc lỗi strictness.

## 10. Một quy trình tổ chức lại test phẳng sang `@Nested`

Nếu đang có một lớp `CheckoutServiceTest` với nhiều test phẳng và một `@BeforeEach` rất dài, hãy chỉnh theo trình tự:

1. **Liệt kê hành vi:** đầu vào không hợp lệ, không tìm thấy, chưa sẵn sàng, thanh toán thành công, thanh toán thất bại.
2. **Xác định tiền điều kiện chung thật sự:** mọi test đều cần service được tạo bằng mock; chỉ những test dùng repository mới cần stub dữ liệu.
3. **Tạo một `@Nested` cho mỗi trạng thái nghiệp vụ chính.** Dùng thêm một tầng nếu cùng trạng thái có nhiều kết quả khác nhau.
4. **Di chuyển stub đến phạm vi nhỏ nhất mà mọi test con đều dùng.** Không giữ setup thừa ở lớp ngoài.
5. **Đọc lại assertion và verification:** kết quả cần đúng là gì, tác động bên ngoài nào phải có hoặc không được có?
6. **Chạy toàn bộ test khi ở dự án thực tế** để xác nhận không có lỗi vòng đời, stub chưa dùng hoặc phát hiện test bị bỏ sót.
7. **Xem lại mức độ lồng nhau:** nếu một nhóm chỉ chứa một test mà không có lợi ích về cách trình bày hoặc setup, có thể giữ test phẳng.

Với nhiều tổ hợp dữ liệu **không tạo ra các ngữ cảnh nghiệp vụ khác biệt**, `@ParameterizedTest` với `@CsvSource` hay `@MethodSource` có thể phù hợp hơn. `@Nested` dùng để diễn đạt **các nhóm điều kiện và hành vi**, không phải thay thế mọi bảng dữ liệu tham số.

## 11. Bài luyện tập

Hãy thử các thay đổi độc lập trên `NestedMockitoContextsTest`:

1. **Quan sát vòng đời:** thêm log tạm thời vào `createService`, `existingReadyOrder` và `successfulPayment`; xác nhận các bước được gọi từ ngoài vào trong cho test thanh toán chấp nhận, nhưng `existingReadyOrder` không chạy ở nhóm mã rỗng.
2. **Tạo stub thừa có chủ ý:** chuyển `when(orders.findById("ORD-7"))` lên `@BeforeEach` của lớp ngoài. Quan sát test mã rỗng không sử dụng stub và có thể bị `UnnecessaryStubbingException`. Chuyển nó về `WithReadyOrder`.
3. **Thay đổi trạng thái cổng:** trong nhóm `WhenPaymentRejected` đổi stub thành `thenReturn(true)` nhưng giữ kỳ vọng `assertFalse` và không phát sự kiện. Giải thích vì sao test thất bại, rồi khôi phục.
4. **Thêm một nhánh:** trong nhóm `WithMissingOrder`, thử một ID khác và stub repository trả `Optional.empty()` đúng ID đó. Chỉ giữ verification phản ánh hợp đồng không gọi payment/event.
5. **So sánh `verify`:** thay `verify(events).publishPaid("ORD-7")` thành `verify(events, times(1)).publishPaid("ORD-7")` và giải thích vì sao hai cách tương đương.
6. **Tổ chức lại:** viết phiên bản các test dưới dạng lớp phẳng, so sánh số dòng setup trùng lặp, khả năng đọc báo cáo và nguy cơ stubbing thừa.
7. **Cân nhắc parameterized test:** với nhiều giá trị ID không hợp lệ như `null`, `""` và `"   "`, xác định khi nào dùng `@NullAndEmptySource` hoặc `@MethodSource` sẽ rõ hơn việc tạo quá nhiều lớp nested.

**Tiêu chí hoàn thành:** người học tạo được ít nhất hai nhóm `@Nested` có ý nghĩa, giải thích được `@BeforeEach` ngoài–trong, kết hợp đúng `MockitoExtension` và `@Mock`, đặt stub vừa phạm vi mỗi nhánh, đồng thời chỉ verify các tương tác thuộc hợp đồng.

**Ghi nhớ:** `@Nested` giúp kể câu chuyện **“trong điều kiện nào thì hành vi gì xảy ra”**. Kết hợp `@Nested` với Mockito hiệu quả nhất khi lớp ngoài chỉ giữ setup cần cho tất cả test, mỗi nhóm con chỉ tạo stubbing thật sự được sử dụng, và các assertion/verification bảo vệ hành vi nghiệp vụ thay vì chi tiết cài đặt. Cấu trúc đó tạo bộ unit test dễ đọc, độc lập và ít vỡ khi refactor.
