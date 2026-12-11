# Thực thi test có tham số, test lồng nhau và test động

JUnit Jupiter cung cấp nhiều cách tổ chức và sinh test để kiểm tra một chức năng trong các điều kiện khác nhau. `@ParameterizedTest` chạy cùng một phương thức kiểm thử với nhiều bộ dữ liệu; `@Nested` nhóm các test theo ngữ cảnh hoặc trạng thái nghiệp vụ; `@TestFactory` tạo test động tại thời điểm thực thi khi danh sách tình huống chỉ được biết lúc chạy. Chọn đúng cơ chế giúp test dễ đọc, dễ bảo trì và tạo kết quả riêng cho từng tình huống.

Ba cơ chế này có cách tương tác với vòng đời khác nhau. Đặc biệt, mỗi lần gọi của parameterized test có lifecycle như một lần thực thi test thông thường, trong khi các dynamic test do một factory sinh ra không nhận riêng cặp callback `@BeforeEach`/`@AfterEach` cho từng dynamic test. Nếu không hiểu điểm khác biệt này, fixture có thể bị dùng chung ngoài ý muốn, dữ liệu rò rỉ giữa các lần chạy hoặc teardown không được thực hiện như mong đợi.

## 1. Khi nào dùng từng cơ chế?

| Cơ chế | Mục đích | Khi nên dùng | Kết quả được báo cáo |
|---|---|---|---|
| `@ParameterizedTest` | Chạy cùng một logic với nhiều bộ tham số | Các trường hợp có cấu trúc đầu vào tương tự, chẳng hạn nhiều giá trị hợp lệ/không hợp lệ | Mỗi invocation có kết quả riêng |
| `@Nested` | Nhóm test theo ngữ cảnh, trạng thái hoặc nhánh nghiệp vụ | Một đối tượng có nhiều trạng thái hoặc cùng tiền điều kiện nhưng có nhóm hành vi khác nhau | Các test bên trong vẫn là test độc lập |
| `@TestFactory` và `DynamicTest` | Sinh test trong thời gian chạy | Danh sách tình huống được đọc từ file, schema, API hoặc dữ liệu phát hiện lúc chạy | Mỗi dynamic node có kết quả riêng trong cây test |

Ví dụ, kiểm tra hàm tính giảm giá với nhiều mã coupon thường phù hợp với `@ParameterizedTest`. Nhóm các test về đơn hàng `PENDING`, `PAID` và `CANCELLED` có thể được tổ chức bằng `@Nested`. Nếu cần đọc danh sách endpoint từ OpenAPI hoặc các file cấu hình có trong workspace rồi tạo một test cho từng endpoint, `@TestFactory` có thể phù hợp.

Không nên chọn dynamic test chỉ vì có thể tạo nhiều test. Nếu dữ liệu đầu vào có cấu trúc ổn định và chỉ thay đổi giá trị, parameterized test thường thể hiện ý định rõ hơn và tận dụng lifecycle chuẩn cho từng invocation.

## 2. Cấu trúc cơ bản của JUnit Jupiter

Các ví dụ trong bài sử dụng JUnit Jupiter, thuộc JUnit 5. Những annotation thường gặp gồm:

- `@Test`: khai báo một test thông thường.
- `@ParameterizedTest`: khai báo một test được gọi nhiều lần với tham số khác nhau.
- `@TestFactory`: khai báo phương thức tạo một hoặc nhiều dynamic node.
- `@Nested`: khai báo lớp test lồng bên trong lớp test khác.
- `@BeforeAll` và `@AfterAll`: callback chạy một lần trước/sau toàn bộ test trong phạm vi tương ứng.
- `@BeforeEach` và `@AfterEach`: callback chạy trước/sau từng lần thực thi test thông thường hoặc từng invocation của parameterized test.
- `@DisplayName`: đặt tên dễ đọc cho test hoặc lớp test.
- `@TestInstance`: điều khiển vòng đời của instance chứa test.

Một lớp test có thể kết hợp các annotation này. Cần xác định rõ phạm vi của từng callback và trạng thái instance trước khi thêm dữ liệu dùng chung.

## 3. Thực thi test có tham số với `@ParameterizedTest`

Parameterized test cho phép dùng một phương thức kiểm thử để xác minh nhiều bộ dữ liệu. Mỗi bộ dữ liệu tạo ra một invocation riêng, có kết quả và thông tin lỗi riêng trong báo cáo. Cách này tránh sao chép nhiều phương thức chỉ khác nhau ở đầu vào.

### 3.1. Ví dụ với `@ValueSource`

`@ValueSource` cung cấp danh sách giá trị đơn giản cho tham số của test.

```java
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;

import static org.junit.jupiter.api.Assertions.assertTrue;

class UsernameValidatorTest {

    @ParameterizedTest(name = "Tên đăng nhập hợp lệ: {0}")
    @ValueSource(strings = {"linh", "qa_user", "customer2026"})
    void acceptsValidUsernames(String username) {
        assertTrue(UsernameValidator.isValid(username));
    }
}
```

JUnit gọi `acceptsValidUsernames` một lần cho mỗi chuỗi trong nguồn dữ liệu. Nếu chỉ một giá trị gây lỗi, báo cáo chỉ ra invocation tương ứng. Thuộc tính `name` cho phép đặt display name có chứa chỉ số hoặc tham số như `{index}` và `{0}`.

`@ValueSource` phù hợp với một tham số có kiểu được hỗ trợ như chuỗi, số nguyên, số thực, boolean, ký tự hoặc class. Khi cần nhiều tham số, dùng nguồn dữ liệu khác.

### 3.2. Dùng `@CsvSource` cho nhiều tham số

`@CsvSource` biểu diễn mỗi dòng dữ liệu như một bộ tham số. Cách này phù hợp khi các trường hợp nhỏ, dễ đọc và không cần logic sinh dữ liệu riêng.

```java
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

import static org.junit.jupiter.api.Assertions.assertEquals;

class DiscountCalculatorTest {

    @ParameterizedTest(name = "Mã {0}: tổng {1} thành {2}")
    @CsvSource({
        "PROMO10, 100000, 90000",
        "PROMO20, 100000, 80000",
        "NO_DISCOUNT, 100000, 100000"
    })
    void calculatesExpectedTotal(
            String coupon,
            int subtotal,
            int expectedTotal) {

        assertEquals(
            expectedTotal,
            DiscountCalculator.totalAfterDiscount(coupon, subtotal)
        );
    }
}
```

Mỗi dòng có số trường và thứ tự tương ứng với tham số phương thức. JUnit thực hiện chuyển đổi kiểu phù hợp cho các kiểu dữ liệu thông dụng. Khi dùng dữ liệu có dấu phẩy, dấu nháy hoặc giá trị rỗng, cần đọc quy tắc quoting/delimiter của `@CsvSource` và ghi dữ liệu sao cho không mơ hồ.

Không nên nhồi nhiều trường hợp phức tạp vào một chuỗi CSV dài. Nếu dữ liệu cần tên trường rõ ràng, tạo object hoặc dùng `@MethodSource`.

### 3.3. Chọn nguồn dữ liệu phù hợp

JUnit Jupiter cung cấp nhiều argument source:

| Annotation | Nguồn dữ liệu | Trường hợp phù hợp |
|---|---|---|
| `@ValueSource` | Một giá trị trên mỗi invocation | Danh sách giá trị đơn giản |
| `@NullSource` | Giá trị `null` | Kiểm tra xử lý null |
| `@EmptySource` | Giá trị rỗng của kiểu được hỗ trợ | Chuỗi, collection hoặc kiểu rỗng tương ứng |
| `@NullAndEmptySource` | Kết hợp null và empty | Kiểm tra đầu vào thiếu hoặc rỗng |
| `@EnumSource` | Các hằng enum | Kiểm tra từng trạng thái hoặc loại |
| `@CsvSource` | Các dòng CSV viết trực tiếp trong mã | Bộ tham số ngắn, dễ đọc |
| `@CsvFileSource` | Dữ liệu từ file CSV | Bộ dữ liệu dài hoặc được quản lý riêng |
| `@MethodSource` | Dữ liệu do phương thức Java cung cấp | Object, dữ liệu tính toán hoặc cấu trúc phức tạp |
| `@ArgumentsSource` | Provider tùy chỉnh | Nguồn dữ liệu tái sử dụng hoặc cần logic riêng |

Có thể kết hợp một số nguồn như `@NullAndEmptySource` với `@ValueSource` trên cùng parameterized test khi phù hợp. Nên đặt tên test và mô tả dữ liệu để người đọc hiểu mỗi invocation kiểm tra điều gì.

### 3.4. Dùng `@EnumSource`

Khi cần kiểm tra các trạng thái enum, `@EnumSource` giúp tránh viết lại danh sách giá trị trong nhiều test.

```java
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.EnumSource;

import static org.junit.jupiter.api.Assertions.assertNotNull;

class OrderStatusTest {

    enum OrderStatus {
        PENDING, PAID, CANCELLED
    }

    @ParameterizedTest
    @EnumSource(OrderStatus.class)
    void everyStatusHasDisplayLabel(OrderStatus status) {
        assertNotNull(OrderLabels.displayName(status));
    }
}
```

`@EnumSource` có thể chọn hoặc loại trừ các hằng theo cấu hình. Khi chỉ muốn kiểm tra một nhóm trạng thái, khai báo rõ các giá trị hoặc chế độ lọc để phạm vi test không thay đổi bất ngờ khi enum được mở rộng.

### 3.5. Dùng `@MethodSource` cho dữ liệu phức tạp

`@MethodSource` cho phép phương thức Java trả về các bộ tham số. Đây là lựa chọn tốt khi mỗi trường hợp cần nhiều trường, object hoặc dữ liệu được tạo theo quy tắc.

```java
import java.util.stream.Stream;

import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.Arguments;
import org.junit.jupiter.params.provider.MethodSource;

import static org.junit.jupiter.api.Assertions.assertEquals;

class ShippingFeeTest {

    static Stream<Arguments> shippingCases() {
        return Stream.of(
            Arguments.of("HCM", 2.0, 20000),
            Arguments.of("HN", 2.0, 30000),
            Arguments.of("HCM", 10.0, 35000)
        );
    }

    @ParameterizedTest(name = "Khu vực {0}, khối lượng {1} kg")
    @MethodSource("shippingCases")
    void calculatesShippingFee(
            String region,
            double weightKg,
            int expectedFee) {

        assertEquals(
            expectedFee,
            ShippingCalculator.fee(region, weightKg)
        );
    }
}
```

Nếu phương thức nguồn nằm trong cùng lớp, có thể tham chiếu bằng tên phương thức. Theo mặc định, method source thường là `static`. Khi lớp test dùng `@TestInstance(TestInstance.Lifecycle.PER_CLASS)`, method source có thể là instance method. Nếu nguồn nằm ở lớp khác, có thể tham chiếu bằng tên đầy đủ theo cú pháp JUnit hỗ trợ.

Nguồn dữ liệu nên trả về tập hợp hữu hạn và có thể đóng khi cần. JUnit hỗ trợ các kiểu như `Stream`, `Collection`, `Iterable`, `Iterator` và mảng argument tương ứng. Với stream, JUnit đóng stream sau khi sử dụng. Tránh nguồn vô hạn hoặc nguồn phụ thuộc trạng thái thay đổi giữa các invocation.

### 3.6. Dùng `@CsvFileSource` khi dữ liệu nằm trong file

Với bảng dữ liệu dài, có thể lưu CSV trong `src/test/resources` và đọc bằng `@CsvFileSource`.

```java
@ParameterizedTest(name = "Đầu vào {0} cho kết quả {1}")
@CsvFileSource(resources = "/username-cases.csv", numLinesToSkip = 1)
void validatesUsername(String input, boolean expected) {
    assertEquals(expected, UsernameValidator.isValid(input));
}
```

File `username-cases.csv` có thể gồm header và các dòng dữ liệu. Cần version hóa file cùng mã test, kiểm tra encoding/delimiter và tránh đưa dữ liệu thật hoặc thông tin cá nhân vào test resource. Nếu file lớn hoặc được tạo bên ngoài, ghi revision hoặc checksum để truy vết bộ dữ liệu đã dùng.

### 3.7. Kiểm tra dependency của JUnit

Các annotation `@ParameterizedTest` và argument source thuộc module `junit-jupiter-params`. Nếu dự án chỉ khai báo `junit-jupiter-api` riêng lẻ, cần thêm dependency này với cùng phiên bản JUnit. Nếu dùng dependency tổng hợp `junit-jupiter`, module params đã được kéo vào cùng các thành phần Jupiter cần thiết. Nên quản lý phiên bản các module JUnit đồng bộ qua BOM hoặc version catalog để tránh lệch API và engine.

## 4. Chuyển đổi và gom tham số

JUnit Jupiter hỗ trợ chuyển đổi ngầm cho nhiều kiểu dữ liệu cơ bản. Khi định dạng đầu vào khác kiểu tham số hoặc cần quy tắc chuyển đổi cụ thể, có thể dùng converter.

### 4.1. Chuyển đổi tường minh

`@ConvertWith` cho phép chỉ định converter tùy chỉnh. Converter nên tập trung vào việc chuyển đổi một giá trị và báo lỗi rõ ràng khi dữ liệu không hợp lệ.

```java
import org.junit.jupiter.params.converter.ArgumentConversionException;
import org.junit.jupiter.params.converter.SimpleArgumentConverter;
import org.junit.jupiter.params.converter.ConvertWith;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;

import static org.junit.jupiter.api.Assertions.assertTrue;

class EmailAddressTest {

    static class EmailConverter extends SimpleArgumentConverter {
        @Override
        protected Object convert(Object source, Class<?> targetType)
                throws ArgumentConversionException {
            if (targetType != EmailAddress.class) {
                throw new ArgumentConversionException("Kiểu đích không hỗ trợ");
            }
            return EmailAddress.parse(String.valueOf(source));
        }
    }

    @ParameterizedTest
    @ValueSource(strings = {"qa@example.test", "user@example.test"})
    void acceptsValidEmail(
            @ConvertWith(EmailConverter.class) EmailAddress email) {
        assertTrue(email.isValid());
    }
}
```

Ví dụ giả định `EmailAddress.parse` trả về một object domain. Converter không nên âm thầm thay dữ liệu sai thành giá trị mặc định, vì điều đó có thể khiến test pass với đầu vào khác ý định.

### 4.2. Gom nhiều cột thành object

Khi `@CsvSource` có nhiều cột, phương thức test có thể trở nên khó đọc. Có thể dùng `ArgumentsAccessor` hoặc `@AggregateWith` để gom các cột thành object đại diện cho một test case. Nên chọn cách gom khi object giúp diễn đạt ý nghĩa nghiệp vụ, chẳng hạn `ShippingCase`, `CustomerInput` hoặc `ExpectedValidation`.

Không tạo lớp abstraction chỉ để tránh một vài tham số đơn giản. Cấu trúc dữ liệu cần giúp người đọc hiểu bộ trường hợp và dễ cập nhật khi yêu cầu thay đổi.

## 5. Vòng đời của parameterized test

Mỗi invocation của `@ParameterizedTest` được JUnit xem như một lần thực thi riêng. Các callback `@BeforeEach` và `@AfterEach` được gọi cho từng invocation, tương tự test thông thường. Đây là điểm quan trọng khi setup tạo dữ liệu hoặc cấp tài nguyên cần được làm mới cho mỗi bộ tham số.

Ví dụ:

```java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;

import static org.junit.jupiter.api.Assertions.assertTrue;

class AccountValidatorTest {

    private AccountService service;

    @BeforeEach
    void setUp() {
        service = new AccountService(new InMemoryAccountRepository());
    }

    @AfterEach
    void tearDown() {
        service.close();
    }

    @ParameterizedTest
    @ValueSource(strings = {"active", "pending", "suspended"})
    void handlesKnownStates(String state) {
        // Mỗi invocation có setUp và tearDown riêng.
        assertTrue(service.supports(state));
    }
}
```

Trong ví dụ, mỗi trạng thái chạy trên một instance service mới do setup tạo. Nếu dùng `@TestInstance(PER_CLASS)`, cùng một test instance có thể được dùng cho nhiều phương thức và invocation; khi đó cần quản lý trạng thái mutable cẩn thận, tránh để invocation trước ảnh hưởng invocation sau.

### 5.1. Phân biệt `PER_METHOD` và `PER_CLASS`

Mặc định, JUnit Jupiter dùng lifecycle `PER_METHOD`: một instance test class được tạo cho mỗi test method invocation. Với `PER_CLASS`, một instance được dùng chung cho các test trong lớp. Có thể cấu hình bằng `@TestInstance`:

```java
import org.junit.jupiter.api.TestInstance;

@TestInstance(TestInstance.Lifecycle.PER_CLASS)
class SharedFixtureTest {
    // Một instance được dùng cho các test trong lớp.
}
```

`PER_CLASS` cho phép dùng `@BeforeAll`/`@AfterAll` instance method và có thể giảm chi phí khởi tạo fixture. Tuy nhiên, field mutable có thể tồn tại qua nhiều test và gây phụ thuộc thứ tự. Nếu bật chạy song song, trạng thái dùng chung cần thread-safe hoặc được cô lập.

### 5.2. Tách dữ liệu invocation khỏi trạng thái dùng chung

Mỗi bộ tham số nên độc lập. Không dùng một object mutable duy nhất rồi sửa field cho từng invocation nếu test có thể chạy song song hoặc nếu dữ liệu còn được tham chiếu sau khi invocation kết thúc. Tạo object mới cho từng bộ dữ liệu hoặc dùng cấu trúc immutable.

Nếu setup gọi database hoặc dịch vụ bên ngoài, dùng khóa dữ liệu riêng cho mỗi invocation hoặc transaction có phạm vi rõ. Callback teardown cần giải phóng đúng tài nguyên do invocation hiện tại tạo ra.

## 6. Tổ chức test bằng `@Nested`

`@Nested` cho phép nhóm test trong các lớp lồng nhau không static. Cấu trúc này giúp biểu diễn ngữ cảnh chung và chia test theo trạng thái hoặc hành vi mà không phải tạo nhiều lớp test rời rạc.

Ví dụ, một đơn hàng có các hành vi khác nhau tùy trạng thái:

```java
import org.junit.jupiter.api.Nested;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class OrderLifecycleTest {

    private Order order;

    @BeforeEach
    void createOrder() {
        order = Order.pending();
    }

    @Nested
    class WhenPending {

        @Test
        void canBeCancelled() {
            order.cancel();
            assertEquals(OrderStatus.CANCELLED, order.status());
        }

        @Test
        void canBePaid() {
            order.pay();
            assertEquals(OrderStatus.PAID, order.status());
        }
    }

    @Nested
    class WhenPaid {

        @BeforeEach
        void markAsPaid() {
            order.pay();
        }

        @Test
        void cannotBeCancelledDirectly() {
            assertThrows(InvalidOrderTransition.class, order::cancel);
        }
    }
}
```

Đây là ví dụ minh họa cấu trúc; các lớp `Order`, `OrderStatus` và exception thuộc domain của ứng dụng. Test trong lớp lồng có thể dùng trạng thái hoặc helper được chuẩn bị ở lớp ngoài. Trong ví dụ, `WhenPaid` chuyển đơn hàng sang trạng thái đã thanh toán trong setup riêng của nhóm.

### 6.1. Quy tắc lớp lồng

- Lớp chứa `@Nested` phải là lớp thành viên không `static` để giữ quan hệ với instance lớp ngoài.
- Có thể lồng nhiều cấp, nhưng nên giữ cấu trúc đủ nông để người đọc tìm test dễ dàng.
- `@BeforeEach` của lớp ngoài được thực hiện trước callback `@BeforeEach` của lớp lồng.
- `@AfterEach` chạy theo chiều ngược lại: callback của lớp lồng trước, sau đó đến lớp ngoài.
- Các test bên trong vẫn được JUnit khám phá và báo cáo riêng.

Lớp lồng không phải cách chia sẻ trạng thái giữa test. Nếu một test trong nhóm thay đổi object dùng chung, test khác có thể bị ảnh hưởng tùy lifecycle. Hãy tạo trạng thái mới trong `@BeforeEach` hoặc dùng fixture riêng cho từng test.

### 6.2. Dùng `@BeforeAll` và `@AfterAll` trong lớp lồng

Vì lớp `@Nested` là inner class không static, các phương thức static không phù hợp để làm callback trong lớp đó. Nếu cần callback `@BeforeAll` hoặc `@AfterAll` ở cấp lớp lồng, có thể dùng `@TestInstance(TestInstance.Lifecycle.PER_CLASS)` cho lớp lồng để khai báo callback instance. Chỉ dùng khi tài nguyên thực sự cần tồn tại xuyên suốt nhóm test và có teardown rõ ràng.

Không dùng `PER_CLASS` chỉ để tránh tạo object nhỏ. Nếu tài nguyên mutable được chia sẻ giữa nhiều test, cần có reset hoặc fixture tách riêng và xem xét khả năng chạy song song.

### 6.3. Chọn ranh giới nested class

Nên tạo nhóm lồng khi có một ngữ cảnh chung có ý nghĩa:

- Một trạng thái domain: `WhenPending`, `WhenPaid`, `WhenCancelled`.
- Một vai trò: `AsAdmin`, `AsCustomer`.
- Một điều kiện: `WithValidToken`, `WithExpiredToken`.
- Một thao tác: `WhenCreating`, `WhenUpdating`, `WhenDeleting`.

Không tạo lớp lồng chỉ để thêm một tầng tên hoặc chia test theo file dữ liệu. Nếu các test không có tiền điều kiện hoặc ngữ cảnh chung, lớp test riêng có thể dễ hiểu hơn.

## 7. Sinh test động với `@TestFactory`

Dynamic test được tạo trong thời gian chạy bởi một phương thức có `@TestFactory`. Factory trả về một hoặc nhiều `DynamicNode`, thường là `DynamicTest` hoặc `DynamicContainer`. Cơ chế này hữu ích khi danh sách test không được cố định hoàn toàn trong mã nguồn.

### 7.1. Tạo các `DynamicTest` cơ bản

```java
import java.util.stream.Stream;

import org.junit.jupiter.api.DynamicTest;
import org.junit.jupiter.api.TestFactory;

import static org.junit.jupiter.api.Assertions.assertTrue;

class EndpointContractTest {

    @TestFactory
    Stream<DynamicTest> createsEndpointChecks() {
        return Stream.of("/health", "/version", "/catalog")
            .map(path -> DynamicTest.dynamicTest(
                "Endpoint " + path + " trả về thành công",
                () -> assertTrue(ApiProbe.isSuccessful(path))
            ));
    }
}
```

Factory tạo một dynamic test cho mỗi endpoint. Tên hiển thị mô tả endpoint đang được kiểm tra; executable chứa assertion thực tế. Nếu `/catalog` fail, báo cáo chỉ ra dynamic test tương ứng.

Phương thức `@TestFactory` có thể trả về `Stream`, `Collection`, `Iterable`, `Iterator`, mảng `DynamicNode` hoặc một `DynamicNode` theo kiểu được JUnit Jupiter hỗ trợ. Nên tạo tập hữu hạn và có thể xác định; tránh stream vô hạn hoặc nguồn dữ liệu có thể thay đổi trong khi test đang chạy.

Phương thức factory không được khai báo `private` hoặc `static`. Nó có thể nhận tham số nếu tham số đó được một `ParameterResolver` đã đăng ký cung cấp. Factory nên tập trung vào việc phát hiện và mô tả tình huống; phần assertion thực tế nằm trong executable của từng `DynamicTest`.

### 7.2. Nhóm dynamic test bằng `DynamicContainer`

`DynamicContainer` tạo cấu trúc phân cấp trong cây test. Có thể dùng để nhóm các kiểm tra theo dịch vụ, endpoint, file hoặc nhóm dữ liệu được phát hiện khi chạy.

```java
import java.util.List;
import java.util.stream.Stream;

import org.junit.jupiter.api.DynamicContainer;
import org.junit.jupiter.api.DynamicNode;
import org.junit.jupiter.api.DynamicTest;
import org.junit.jupiter.api.TestFactory;

import static org.junit.jupiter.api.Assertions.assertTrue;

class ServiceDiscoveryTest {

    @TestFactory
    Stream<DynamicNode> serviceChecks() {
        return Stream.of(
            DynamicContainer.dynamicContainer(
                "Catalog service",
                List.of(
                    DynamicTest.dynamicTest("health endpoint", () ->
                        assertTrue(ServiceProbe.isHealthy("catalog"))),
                    DynamicTest.dynamicTest("version endpoint", () ->
                        assertTrue(ServiceProbe.hasVersion("catalog")))
                )
            ),
            DynamicContainer.dynamicContainer(
                "Order service",
                List.of(
                    DynamicTest.dynamicTest("health endpoint", () ->
                        assertTrue(ServiceProbe.isHealthy("orders")))
                )
            )
        );
    }
}
```

Dynamic container giúp report thể hiện nhóm cha/con, thuận tiện khi số lượng test được sinh từ nhiều nguồn. Cấu trúc nên có tên ổn định, dễ tìm và không chứa thông tin nhạy cảm từ dữ liệu runtime.

### 7.3. Sinh test từ file hoặc dữ liệu được phát hiện

Factory có thể đọc file JSON/YAML/CSV hoặc truy vấn metadata để tạo test. Ví dụ, mỗi cấu hình endpoint trong một file có thể trở thành một dynamic test. Cần xác minh nguồn dữ liệu trước khi sinh test: file có tồn tại, schema hợp lệ, không rỗng ngoài dự kiến và các định danh không trùng nhau.

Nếu nguồn dữ liệu không hợp lệ, báo lỗi ở factory với thông tin đủ để sửa dữ liệu. Không âm thầm bỏ qua các dòng lỗi vì điều đó khiến số lượng test thực thi thấp hơn phạm vi dự kiến mà báo cáo không giải thích.

### 7.4. Lifecycle của dynamic test

Đây là điểm cần chú ý nhất khi dùng `@TestFactory`: `@BeforeEach` và `@AfterEach` không được gọi riêng cho từng dynamic test được sinh ra. Các callback này bao quanh việc thực thi phương thức factory; chúng không tạo một vòng setup/teardown riêng cho mỗi dynamic node.

Vì vậy, không nên đặt fixture mutable dùng chung trong `@BeforeEach` rồi giả định nó sẽ được reset trước từng dynamic test. Nếu mỗi dynamic test cần tài nguyên riêng, hãy tạo tài nguyên bên trong executable và tự quản lý cleanup bằng `try/finally` hoặc `try-with-resources`.

```java
@TestFactory
Stream<DynamicTest> customerChecks() {
    return Stream.of("customer-a", "customer-b")
        .map(customerKey -> DynamicTest.dynamicTest(
            "Kiểm tra hồ sơ " + customerKey,
            () -> {
                try (TestCustomer customer =
                         TestCustomer.create(customerKey)) {
                    assertTrue(CustomerProbe.canReadProfile(customer.id()));
                }
            }
        ));
}
```

Ví dụ giả định `TestCustomer` triển khai `AutoCloseable` và `close()` chỉ dọn tài nguyên do chính instance tạo. Mỗi executable tạo và đóng tài nguyên riêng. Nếu test cần giữ tài nguyên để điều tra khi fail, dùng cơ chế giữ lại có chủ đích và thời hạn thu hồi thay vì bỏ cleanup không kiểm soát.

## 8. So sánh lifecycle giữa ba cơ chế

| Callback hoặc hành vi | `@ParameterizedTest` | Test trong `@Nested` | `@TestFactory` / dynamic test |
|---|---|---|---|
| `@BeforeAll` / `@AfterAll` | Theo lifecycle lớp chứa test | Theo lớp ngoài và lớp lồng, với điều kiện lifecycle phù hợp | Theo lớp test chứa factory, không lặp cho từng dynamic node |
| `@BeforeEach` / `@AfterEach` | Chạy cho từng invocation | Chạy cho từng test; callback ngoài và trong được áp dụng theo thứ tự | Không chạy riêng cho từng dynamic test; callback bao quanh factory method |
| Instance test | Theo `PER_METHOD` hoặc `PER_CLASS` | Lớp lồng gắn với instance lớp ngoài | Factory tạo dynamic node; node không có test instance riêng theo cách test method thông thường |
| Dữ liệu đầu vào | Argument source | Setup hoặc fixture của nhóm | Được factory khám phá và đóng vào executable |
| Cách phù hợp | Cùng logic, nhiều dữ liệu | Cùng ngữ cảnh, nhiều hành vi | Test case được sinh tại runtime |

Trong mọi trường hợp, cần kiểm tra phiên bản JUnit Jupiter đang dùng và extension của dự án vì extension có thể bổ sung callback hoặc tham số. Tuy nhiên, không nên dựa vào extension để giả định dynamic test có lifecycle giống parameterized invocation.

## 9. Kết hợp parameterized, nested và dynamic test

Ba cơ chế có thể cùng xuất hiện trong một test class, miễn là mỗi cơ chế có mục đích rõ.

Ví dụ, lớp ngoài tạo ngữ cảnh kiểm tra đơn hàng; nhóm `@Nested` chia theo trạng thái; trong nhóm `WhenPending`, một parameterized test kiểm tra nhiều phương thức thanh toán. Một `@TestFactory` riêng có thể sinh kiểm tra cho danh sách phương thức được cấu hình từ runtime.

```java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Nested;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.EnumSource;

import static org.junit.jupiter.api.Assertions.assertTrue;

class OrderPaymentTest {

    private OrderService service;

    @BeforeEach
    void setUp() {
        service = new OrderService();
    }

    @Nested
    class WhenOrderIsPending {

        @ParameterizedTest
        @EnumSource(PaymentMethod.class)
        void acceptsSupportedPaymentMethods(PaymentMethod method) {
            Order order = service.createPendingOrder();
            assertTrue(service.canPay(order, method));
        }
    }
}
```

Ví dụ trên minh họa việc dùng nested class làm ngữ cảnh và parameterized test làm bộ dữ liệu. Nếu cần thêm test động, đặt factory ở lớp có trách nhiệm rõ ràng và xử lý lifecycle của tài nguyên bên trong từng executable.

Không nên lồng nhiều cơ chế đến mức tên test dài và khó đọc. Nếu một test cần nhiều lớp điều kiện, cân nhắc tạo object test case có tên rõ ràng hoặc tách nhóm test thành lớp riêng.

## 10. Tên hiển thị, định danh và báo cáo kết quả

Tên hiển thị là phần quan trọng khi test được sinh từ dữ liệu. Một report chỉ hiển thị `invocation 4` hoặc `dynamic test 12` sẽ khó hỗ trợ triage.

Với parameterized test, dùng `name` để đưa tham số quan trọng vào display name:

```java
@ParameterizedTest(name = "[{index}] {0} -> {1}")
@CsvSource({
    "PENDING, true",
    "PAID, true",
    "CANCELLED, false"
})
void checksRefundEligibility(String status, boolean expected) {
    assertEquals(expected, RefundPolicy.isEligible(status));
}
```

Với dynamic test, đặt tên từ dữ liệu nhưng tránh đưa payload lớn hoặc thông tin cá nhân vào display name. Nên dùng mã tham chiếu ổn định như endpoint ID, case key hoặc schema name. Nếu tên được tạo từ nguồn bên ngoài, chuẩn hóa ký tự và giới hạn độ dài.

Mỗi invocation hoặc dynamic test cần có đủ thông tin để liên kết với Test Run ID, Test Case ID hoặc dữ liệu nguồn. Nếu test được sinh từ file, lưu revision/checksum của file trong metadata của test run để có thể biết tập test nào đã được tạo.

## 11. Chạy song song và quản lý trạng thái

JUnit Jupiter hỗ trợ thực thi song song khi được cấu hình. Khi bật parallel execution, không được giả định test luôn chạy tuần tự theo thứ tự khai báo. Parameterized invocation, nested tests và dynamic tests có thể cùng chịu ảnh hưởng bởi cấu hình điều phối và extension của dự án.

Trước khi chạy song song, kiểm tra:

- Test có dùng field mutable trong instance `PER_CLASS` hay không.
- Nhiều invocation có ghi vào cùng một database row, file, queue hoặc tài khoản không.
- Dynamic executable có dùng chung collection hoặc object mutable do factory tạo không.
- Fixture có thread-safe và cleanup có đúng quyền sở hữu không.
- Tài nguyên có quota đủ cho số worker đồng thời không.
- Tên hoặc ID dữ liệu có duy nhất theo test run, worker và invocation không.

Nếu nhiều dynamic test đóng vào cùng một object mutable, chúng có thể làm thay đổi trạng thái của nhau. Hãy tạo bản sao riêng hoặc dùng dữ liệu immutable. Nếu tài nguyên độc quyền không thể nhân bản, dùng pool/lease hoặc giới hạn concurrency ở phạm vi cần thiết.

## 12. Lỗi thường gặp khi triển khai

| Lỗi | Nguyên nhân | Cách xử lý |
|---|---|---|
| Parameterized test không nhận đủ tham số | Số cột hoặc thứ tự argument không khớp method signature | Đối chiếu từng nguồn dữ liệu với kiểu và thứ tự tham số |
| `@MethodSource` không tìm thấy phương thức | Sai tên, sai scope hoặc method không static khi cần | Kiểm tra tên nguồn và quy tắc static/`PER_CLASS` |
| Chuyển đổi dữ liệu thất bại | Giá trị CSV không đúng định dạng hoặc converter sai | Kiểm tra dữ liệu đầu vào và cung cấp converter có lỗi rõ |
| Test lồng không truy cập được trạng thái ngoài | Lớp nested không được khai báo đúng hoặc cấu trúc instance sai | Dùng inner class không static với `@Nested` |
| `@BeforeAll` trong nested class không hợp lệ | Dùng static callback trong inner class hoặc lifecycle không phù hợp | Dùng `PER_CLASS` nếu thực sự cần instance callback |
| Dynamic test không được reset fixture giữa các node | Kỳ vọng `@BeforeEach`/`@AfterEach` chạy cho từng dynamic test | Tạo và dọn tài nguyên trong executable của từng node |
| Dynamic test có tên khó hiểu | Display name chỉ là số thứ tự hoặc payload dài | Tạo tên ngắn, ổn định từ case key |
| Test fail khi bật parallel | Dùng chung state, dữ liệu hoặc tài nguyên độc quyền | Cô lập dữ liệu, dùng lock/pool hoặc sửa fixture |
| Số dynamic test ít hơn dự kiến | Factory âm thầm bỏ qua dữ liệu lỗi hoặc nguồn không đầy đủ | Kiểm tra đầu vào và xác nhận số node được sinh |
| Retry tạo dữ liệu trùng | Setup không idempotent hoặc dùng ID không ổn định | Dùng idempotency key và attempt metadata phù hợp |

## 13. Quy trình thiết kế test có tham số, nested và dynamic

1. **Xác định cấu trúc tình huống.** Nếu các trường hợp chỉ khác dữ liệu, ưu tiên parameterized test. Nếu khác ngữ cảnh hoặc trạng thái, cân nhắc nested class. Nếu danh sách test chỉ được phát hiện lúc chạy, cân nhắc dynamic test.
2. **Chọn nguồn dữ liệu.** Dùng `ValueSource`, `CsvSource`, `EnumSource`, `MethodSource` hoặc file source theo độ phức tạp và khả năng quản lý dữ liệu.
3. **Định nghĩa lifecycle.** Xác định fixture nào chạy mỗi invocation, fixture nào dùng chung và tài nguyên nào phải được dọn.
4. **Đặt tên test rõ ràng.** Tên cần chỉ ra giá trị hoặc ngữ cảnh đang được kiểm tra.
5. **Kiểm tra tính độc lập.** Chạy riêng từng invocation hoặc dynamic node nếu có thể; xác minh không phụ thuộc thứ tự.
6. **Kiểm tra khi chạy song song.** Đánh giá state, dữ liệu, tài nguyên và concurrency trước khi bật parallel.
7. **Xác minh báo cáo.** Mỗi invocation/node phải có kết quả riêng và liên kết được với nguồn dữ liệu, test run và bằng chứng.
8. **Bảo trì khi yêu cầu thay đổi.** Cập nhật nguồn dữ liệu, test case và tên hiển thị; loại bỏ trường hợp lỗi thời có kiểm soát.

## 14. Ví dụ chọn cơ chế theo tình huống

| Tình huống | Cơ chế phù hợp | Lý do |
|---|---|---|
| Kiểm tra hàm tính phí với 20 bộ đầu vào/đầu ra | `@ParameterizedTest` + `@CsvSource` hoặc `@MethodSource` | Cùng logic, nhiều dữ liệu |
| Kiểm tra mọi giá trị của enum trạng thái | `@ParameterizedTest` + `@EnumSource` | Dữ liệu có kiểu và nguồn rõ |
| Nhóm hành vi của đơn hàng theo trạng thái | `@Nested` | Mỗi nhóm có tiền điều kiện và hành vi riêng |
| Kiểm tra endpoint được liệt kê trong cấu hình runtime | `@TestFactory` | Danh sách endpoint được khám phá khi chạy |
| Tạo nhóm test theo từng service được phát hiện | `DynamicContainer` | Báo cáo có cấu trúc phân cấp |
| Chạy nhiều test giống nhau nhưng mỗi test cần setup/teardown riêng | `@ParameterizedTest` | Lifecycle chạy cho từng invocation |
| Chạy nhiều kiểm tra runtime có resource riêng | `@TestFactory` với cleanup trong từng executable | Chủ động quản lý vòng đời của mỗi dynamic node |

## 15. Checklist trước khi đưa vào CI

- [ ] Đã chọn cơ chế dựa trên cấu trúc test case và nguồn dữ liệu.
- [ ] Mỗi parameterized invocation nhận đúng số lượng và kiểu tham số.
- [ ] Nguồn dữ liệu có tên, revision và phạm vi rõ ràng.
- [ ] `@MethodSource` tuân theo quy tắc static hoặc `PER_CLASS`.
- [ ] Converter báo lỗi rõ và không âm thầm sửa dữ liệu sai.
- [ ] Nested class là inner class không static và có ranh giới nghiệp vụ hợp lý.
- [ ] Callback ngoài và trong nested class được hiểu đúng thứ tự.
- [ ] `@BeforeEach`/`@AfterEach` không bị kỳ vọng chạy riêng cho từng dynamic node.
- [ ] Dynamic executable tự quản lý tài nguyên cần scope riêng.
- [ ] Stream hoặc collection sinh dynamic test là hữu hạn và được kiểm tra đầy đủ.
- [ ] Display name ngắn, có ý nghĩa và không chứa dữ liệu nhạy cảm.
- [ ] Trạng thái mutable không bị chia sẻ ngoài ý muốn giữa invocation hoặc node.
- [ ] Test được chạy riêng, theo thứ tự khác và song song khi dự án hỗ trợ.
- [ ] Report phân biệt kết quả từng invocation/dynamic test và liên kết được với Test Run ID.
- [ ] Retry không ghi đè kết quả cũ và setup có thể khôi phục an toàn.

`@ParameterizedTest`, `@Nested` và `@TestFactory` giải quyết ba nhu cầu khác nhau: lặp cùng logic qua nhiều dữ liệu, tổ chức test theo ngữ cảnh và sinh test trong thời gian chạy. Khi chọn đúng cơ chế và hiểu lifecycle tương ứng, nhóm có thể giảm trùng lặp mã, giữ test độc lập, tạo báo cáo dễ đọc và duy trì khả năng tái lập trong CI/CD.
