# JMockit: phạm vi khả năng và điều kiện tích hợp theo phiên bản

> **Chương:** Công cụ khác và mã cũ. **Module:** `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING`. Bài học giới thiệu **JMockit 1.x** trong bối cảnh kiểm thử Java bằng test double và Mockito: thư viện có thể tạo mock, ghi kỳ vọng, xác minh tương tác, can thiệp vào lời gọi `static`/`final`/constructor và sử dụng `MockUp` để thay một phần hành vi. Trọng tâm là **biết khả năng nào thuộc phiên bản nào, cần JVM agent/JUnit/JDK như thế nào, và khi nào nên giữ hoặc thay thế một test legacy**, thay vì tìm cách mock mọi thứ chỉ vì công cụ cho phép.

## 1. Vì sao cần hiểu JMockit khi module tập trung vào Mockito?

Trong nhiều dự án Java tồn tại trước thời kỳ constructor injection, unit test có thể phụ thuộc một lớp gọi thẳng:

- `new LegacyHttpClient(...)` giữa phương thức nghiệp vụ;
- `static LegacyClock.now()` để lấy thời gian;
- Một SDK có phương thức `final` hoặc quy trình khởi tạo phức tạp;
- Repository hay message publisher được tạo qua factory/static singleton không thể thay bằng một field `@Mock` đơn giản.

**JMockit** được thiết kế để hỗ trợ kiểm thử cả những trường hợp ấy bằng cách thay đổi hành vi của các lớp được JVM nạp. Nó có mô hình **Expectations**, **Verifications**, **MockUp/Faking** và **@Tested** hỗ trợ thiết lập đối tượng cần test.

Nhưng một khả năng kỹ thuật rộng hơn không đồng nghĩa lựa chọn thiết kế tốt hơn. Với code mới, ta thường ưu tiên:

1. Chạy **SUT thật** và các quy tắc nghiệp vụ thuần.
2. Đưa HTTP, SQL, đồng hồ, random hoặc messaging ra một interface/adapter/factory có thể inject.
3. Dùng Mockito `mock`/`when`/`verify`, fake có trạng thái hoặc object thật tùy mục tiêu.
4. Chỉ duy trì JMockit ở nơi có **nhu cầu legacy cụ thể**, đã xác nhận cấu hình JDK và test runner.

Bài này giúp đọc được test JMockit cũ, nhận diện các giới hạn phiên bản và quyết định phạm vi sử dụng. **Không có mục tiêu khuyến khích can thiệp private method hoặc thay thế thuật toán đang được kiểm tra.**

## 2. Bản đồ khả năng của JMockit

JMockit 1.x thường được mô tả bằng ba nhóm API:

| Nhóm | API tiêu biểu | Phục vụ việc gì? | Cảnh báo |
| --- | --- | --- | --- |
| **Mocking / Expectations** | `@Mocked`, `@Injectable`, `new Expectations() {{ ... }}` | Điều khiển phản hồi của collaborator, đặt số lượt gọi dự kiến | Có thể ảnh hưởng cả một **kiểu** thay vì chỉ một instance khi dùng `@Mocked`. |
| **Verifications** | `new Verifications() {{ ... }}`, `VerificationsInOrder`, `withCapture()` | Kiểm tra các lời gọi sau khi SUT chạy, thu đối số và xác minh thứ tự có ý nghĩa | Verify toàn bộ lời gọi nội bộ khiến test rất dễ gãy. |
| **Faking / MockUp** | `new MockUp<T>() { @Mock ... }`, `Invocation` | Thay implementation của một số method, constructor hoặc static method trong phạm vi áp dụng | Thực hiện qua instrumentation; sai phạm vi có thể gây tác động tới test khác. |

Ngoài ra, `@Tested` có thể khởi tạo và lắp ghép SUT theo khả năng thư viện. JMockit cũng có công cụ code coverage, nhưng **coverage là một chức năng độc lập**, không phải bằng chứng test nghiệp vụ đã đúng.

### 2.1. Mock không phải stub, fake và spy theo cùng một nghĩa

- **Mock:** đối tượng/kiểu được thay hành vi, có thể ghi lại và kiểm tra interaction.
- **Stub:** phản hồi dựng sẵn từ expectation, chẳng hạn một cổng thanh toán trả mã giao dịch.
- **Fake:** một implementation hoạt động được nhưng giản lược, ví dụ repository in-memory.
- **Spy hoặc partial mock:** một số lời gọi được thay thế, phần còn lại có thể thực hiện thật.

Trong JMockit, **`MockUp` là tên một API faking đặc biệt**, không có nghĩa mọi object áp dụng `MockUp` đều là một fake có trạng thái như `InMemoryRepository`. Nó thường là **thay phương thức bằng bytecode instrumentation**, chứ không phải một implementation `Map` được inject bình thường.

## 3. @Mocked, @Injectable và @Tested: đừng trộn phạm vi

Ba annotation thường gặp trong mã JMockit cũ:

| Annotation | Vai trò | Điều cần nhớ |
| --- | --- | --- |
| `@Mocked` | Áp dụng mock trên **kiểu**; có thể ảnh hưởng các instance của kiểu đó, bao gồm instance SUT tự tạo | Phạm vi rộng; phải hiểu những đối tượng nào bị can thiệp. |
| `@Injectable` | Mock cho **một instance** có thể inject/truyền vào SUT | Thích hợp hơn khi test chủ động truyền collaborator qua constructor. |
| `@Tested` | Tạo/chuẩn bị đối tượng cần kiểm thử; có cơ chế injection theo phiên bản | SUT được kỳ vọng **chạy code thật**, không phải mock SUT. |

Ví dụ một service nhận dependency qua constructor:

```java
class CheckoutService {
    private final PaymentGateway gateway;

    CheckoutService(PaymentGateway gateway) {
        this.gateway = gateway;
    }
}
```

Nếu test dùng `@Injectable PaymentGateway gateway` rồi tạo `new CheckoutService(gateway)`, ranh giới và đối tượng đang theo dõi khá rõ. Ngược lại, `@Mocked SomeConcreteClient` có thể can thiệp cả các instance mới mà test không trực tiếp giữ reference.

**Không xem `@Tested` là bản sao hoàn toàn của Mockito `@InjectMocks`.** Hai thư viện có quy tắc injection/khởi tạo khác nhau và đã thay đổi theo phiên bản. Trong ví dụ học tập, tạo SUT qua constructor là cách minh bạch để người đọc biết instance nào thật, instance nào được giả lập.

## 4. Ví dụ Java: kiểm thử service qua collaborator được inject

Ta dùng một service xác nhận đơn đặt chỗ. Nó tính phí bổ sung bằng một dependency, rồi gửi xác nhận. Bài toán cố ý đơn giản để **không phải mock static hoặc constructor**.

### 4.1. Mã production

Dùng Java 17 cho record; các công cụ biên dịch có thể thay record bằng class thường nếu dự án legacy chạy JDK cũ. Đặt `src/main/java/training/jmockitlegacy/BookingService.java`:

```java
package training.jmockitlegacy;

import java.util.Objects;

record BookingRequest(String bookingId, String region, long baseCents) {}

record BookingReceipt(String bookingId, long totalCents) {}

interface FeePort {
    long feeCents(String region);
}

interface BookingPublisher {
    void publish(BookingReceipt receipt);
}

public final class BookingService {
    private final FeePort fees;
    private final BookingPublisher publisher;

    public BookingService(FeePort fees, BookingPublisher publisher) {
        this.fees = Objects.requireNonNull(fees, "fees");
        this.publisher = Objects.requireNonNull(publisher, "publisher");
    }

    public BookingReceipt confirm(BookingRequest request) {
        if (request == null
                || request.bookingId() == null
                || request.bookingId().isBlank()
                || request.region() == null
                || request.region().isBlank()
                || request.baseCents() <= 0) {
            throw new IllegalArgumentException("Invalid booking");
        }

        long fee = fees.feeCents(request.region());
        if (fee < 0) {
            throw new IllegalStateException("Invalid fee");
        }

        long total = Math.addExact(request.baseCents(), fee);
        BookingReceipt receipt =
                new BookingReceipt(request.bookingId(), total);
        publisher.publish(receipt);
        return receipt;
    }
}
```

Service thật chịu trách nhiệm **kiểm tra input**, **cộng phí**, **tạo receipt** và **chỉ publish sau khi có kết quả hợp lệ**. `FeePort` và `BookingPublisher` là hai dependency có thể liên hệ hệ thống ngoài nên được kiểm soát trong unit test.

### 4.2. Test JUnit Jupiter dùng JMockit Expectations/Verifications

Đặt `src/test/java/training/jmockitlegacy/BookingServiceJMockitTest.java`:

```java
package training.jmockitlegacy;

import mockit.Expectations;
import mockit.Injectable;
import mockit.Verifications;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class BookingServiceJMockitTest {

    @Test
    void tinhPhiVaGuiXacNhan(
            @Injectable FeePort fees,
            @Injectable BookingPublisher publisher
    ) {
        BookingService sut = new BookingService(fees, publisher);

        // RECORD: phản hồi dependency trong nhánh thành công.
        new Expectations() {{
            fees.feeCents("VN");
            result = 2_500L;
            times = 1;
        }};

        // ACT: chạy SUT thật.
        BookingReceipt actual =
                sut.confirm(new BookingRequest("BK-1", "VN", 100_000L));

        // ASSERT: đầu ra nghiệp vụ do JUnit kiểm tra.
        BookingReceipt expected = new BookingReceipt("BK-1", 102_500L);
        assertEquals(expected, actual);

        // VERIFY: kiểm tra side effect thuộc hợp đồng.
        new Verifications() {{
            publisher.publish(expected);
            times = 1;
        }};
    }

    @Test
    void phiAmKhongDuocPublish(
            @Injectable FeePort fees,
            @Injectable BookingPublisher publisher
    ) {
        BookingService sut = new BookingService(fees, publisher);

        new Expectations() {{
            fees.feeCents("VN");
            result = -1L;
        }};

        assertThrows(IllegalStateException.class,
                () -> sut.confirm(
                        new BookingRequest("BK-2", "VN", 50_000L)
                ));

        new Verifications() {{
            publisher.publish((BookingReceipt) any);
            times = 0;
        }};
    }
}
```

**Điều kiện để ví dụ chạy:** JUnit Jupiter engine phải được cấu hình và phiên bản JMockit đang dùng phải hỗ trợ JUnit/JDK tương ứng, đồng thời test JVM phải khởi động với agent theo yêu cầu phiên bản. Bài học chỉ cung cấp source minh họa; **chưa chạy bộ test này trên máy dự án**.

### Giải thích các chi tiết JMockit

- `@Injectable` tạo collaborator dành cho test; ta truyền trực tiếp vào constructor SUT.
- `new Expectations() {{ ... }}` lập phản hồi cho lời gọi `fees.feeCents("VN")` trước khi chạy SUT.
- `result = 2_500L` đặt kết quả của lời gọi mock.
- `times = 1` có nghĩa kỳ vọng lời gọi khớp đúng một lần. Trong JMockit, đếm lời gọi có thể được áp dụng khi record hoặc verify.
- `new Verifications() {{ ... }}` kiểm tra rằng publisher đã nhận dữ liệu mà SUT tạo ra.
- `publisher.publish((BookingReceipt) any); times = 0;` bảo vệ nhánh lỗi: không được publish.
- `assertEquals` và `assertThrows` là **JUnit**, không phải API của JMockit.

Chỉ mock collaborator, không mock `BookingService`. Nếu `BookingService` cũng là mock, phép cộng, validation và điều kiện publish không còn được kiểm tra.

**Chú ý về ranh giới:** giá trị `2_500L` là stub của test, không chứng minh implementation thật của `FeePort` tính phí đúng. Logic tính phí thật phải có test riêng.

## 5. Cách đọc Expectations: record, replay và verify

JMockit sử dụng mô hình record–replay–verify, nhưng không yêu cầu gọi `replay(mock)` tường minh như EasyMock.

```text
             RECORD
    new Expectations() {{
        dependency.call(...);
        result = value;
        times = 1;
    }};
             |
             v
       SUT THẬT CHẠY
    sut.execute(...);
             |
             v
            VERIFY
    new Verifications() {{
        collaborator.notify(...);
        times = 1;
    }};
             |
             v
    JUnit kết luận PASS / FAIL
```

Các expectation được ghi qua việc **gọi method trên đối tượng đã bị JMockit mock** bên trong initializer block của lớp `Expectations`. Các field đặc biệt như `result`, `times`, `minTimes`, `maxTimes` chỉ có ý nghĩa trong ngữ cảnh API đó.

### Không nhầm cú pháp JMockit với Mockito

| Nhiệm vụ | JMockit | Mockito |
| --- | --- | --- |
| Mock dependency | `@Injectable` / `@Mocked` | `@Mock` / `mock(Type.class)` |
| Đặt phản hồi | `new Expectations() {{ port.call(); result = value; }}` | `when(port.call()).thenReturn(value)` |
| Ném ngoại lệ | `result = new IllegalStateException(...)` trong expectation phù hợp | `thenThrow(...)`, `doThrow(...)` |
| Đếm lời gọi | `times = 1` / `minTimes` / `maxTimes` | `verify(port, times(1))` |
| Verify đối số | `new Verifications() {{ port.call(expected); }}` | `verify(port).call(expected)` |
| Kiểm tra thứ tự | `VerificationsInOrder` | `InOrder` |
| Thu đối số | `withCapture()` | `ArgumentCaptor` |

Cả hai thư viện đều **không thay thế JUnit assertion**: test vẫn phải xác nhận kết quả, ngoại lệ hoặc trạng thái quan sát được của SUT.

Đừng copy lẫn cú pháp giữa hai API. `org.mockito.Mock` là annotation khác `mockit.Mock` được dùng trong `MockUp`; `@Mocked` thuộc JMockit. Nếu dự án dùng cả hai, tránh static import khó phân biệt và ghi rõ thư viện trong mỗi test.

## 6. Phạm vi mở rộng: static, final, constructor và object tự new

Điểm từng khiến JMockit phổ biến trong dự án legacy là khả năng can thiệp các lời gọi khó thay bằng injection:

| Mục tiêu | Điều JMockit 1.x có thể hỗ trợ | Vì sao cần thận trọng |
| --- | --- | --- |
| **Interface hoặc class thông thường** | Mock lời gọi trên instance, record response/verification | Thường có thể thay bằng Mockito mock/injection dễ hơn. |
| **`final` method/class** | Có khả năng instrumentation để mock một số loại `final` | Phụ thuộc version/JDK và class loading; không phải loại nào cũng luôn được hỗ trợ. |
| **`static` method** | Record expectation hoặc fake một phương thức static có implementation | Dễ ảnh hưởng rộng, đặc biệt nếu static method chứa state hoặc global side effect. |
| **Constructor** | Mock expectation hoặc fake constructor theo signature | Logic validation/khởi tạo thật có thể không chạy; test không bảo vệ constructor thật. |
| **Đối tượng được `new` trong SUT** | Mock theo kiểu, không buộc SUT inject instance từ test | Mở rộng vùng ảnh hưởng của test double ra ngoài một object cụ thể. |
| **Class initializer `static { ... }`** | Faking có API đặc biệt trong một số phiên bản | Class initialization xảy ra một lần/JVM; rủi ro trạng thái không thể khôi phục dễ dàng. |
| **Private method** | API/hành vi đã bị **hạn chế và loại bỏ dần** theo phiên bản | Không xem đây là khả năng đáng dựa vào trong JMockit hiện hành 1.x. |

Ví dụ một SUT tự tạo client:

```java
package training.jmockitlegacy;

class LegacyDispatchClient {
    LegacyDispatchClient(String endpoint) {}

    String send(String payload) {
        throw new UnsupportedOperationException("Real remote call");
    }
}

final class LegacyDispatchService {
    String dispatch(String payload) {
        return new LegacyDispatchClient("https://legacy.invalid")
                .send(payload);
    }
}
```

Với một mock kiểu `@Mocked LegacyDispatchClient`, JMockit có thể can thiệp các instance thuộc kiểu này, kể cả instance mới được SUT tạo. Cú pháp minh họa:

```java
import mockit.Expectations;
import mockit.Mocked;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class LegacyDispatchServiceTest {
    @Test
    void khongGoiRemoteThat(@Mocked LegacyDispatchClient client) {
        new Expectations() {{
            client.send("HELLO");
            result = "ACK";
        }};

        assertEquals(
                "ACK",
                new LegacyDispatchService().dispatch("HELLO")
        );
    }
}
```

Tác dụng của test là **kiểm tra LegacyDispatchService lấy phản hồi và trả ra như mong đợi khi client bị mock**. Nó **không kiểm tra** constructor thực sự đã thiết lập endpoint đúng hoặc remote API đã chấp nhận request.

Nếu endpoint là một phần contract, cần bổ sung một test có khả năng quan sát đối số constructor hoặc **refactor để inject một factory** rồi verify `factory.create(endpoint)`. Đừng suy diễn từ kết quả `"ACK"` rằng endpoint thật đúng.

## 7. Faking API: MockUp và @Mock

`MockUp<T>` dùng để định nghĩa một số phương thức giả trên class mục tiêu. Method trong lớp fake được đánh dấu bằng `mockit.Mock` (không phải `org.mockito.Mock`).

Ví dụ một lớp lấy thời gian hệ thống:

```java
package training.jmockitlegacy;

final class LegacyTime {
    static long nowMillis() {
        return System.currentTimeMillis();
    }
}

final class ExpiryService {
    boolean isExpired(long deadlineMillis) {
        return LegacyTime.nowMillis() > deadlineMillis;
    }
}
```

Test minh họa thay một static method:

```java
package training.jmockitlegacy;

import mockit.Mock;
import mockit.MockUp;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

class LegacyTimeFakeTest {
    @Test
    void dungThoiGianXacDinhThayChoDongHoHeThong() {
        new MockUp<LegacyTime>() {
            @Mock
            long nowMillis() {
                return 1_500L;
            }
        };

        ExpiryService sut = new ExpiryService();

        assertTrue(sut.isExpired(1_400L));
        assertFalse(sut.isExpired(1_500L));
    }
}
```

`MockUp` có thể phù hợp với một mã cũ chưa có seam cho đồng hồ, nhưng trong code mới nên cân nhắc:

```java
// Phác thảo hướng thiết kế thay thế:
import java.time.Clock;
import java.time.Instant;

Clock fixed = Clock.fixed(
        Instant.parse("2026-01-01T00:00:00Z"),
        java.time.ZoneOffset.UTC
);
```

Đưa `Clock` vào constructor của `ExpiryService` giúp test dùng đồng hồ cố định mà **không instrument static method**. Đó là thiết kế rõ trách nhiệm hơn khi có thể sửa code.

### 7.1. Fake constructor bằng $init

JMockit Faking API có tên method đặc biệt `$init` để nhắm tới constructor có signature tương ứng. Ví dụ phác thảo:

```java
new MockUp<LegacyDispatchClient>() {
    @Mock
    void $init(String endpoint) {
        // Constructor thật có thể không được thực thi.
        // Ở đây chỉ minh họa chặn lời gọi và đọc đối số.
        if (endpoint == null) {
            throw new IllegalArgumentException("endpoint required");
        }
    }

    @Mock
    String send(String payload) {
        return "ACK:" + payload;
    }
};
```

Đây là snippet áp dụng cho `LegacyDispatchClient` ở mục 6, không phải một class test đầy đủ. **Không lấy test fake constructor làm bằng chứng constructor thật validate đúng hoặc tạo trạng thái hợp lệ.**

### 7.2. Invocation và gọi tiếp method thật

Một fake method có thể nhận tham số đầu tiên kiểu `mockit.Invocation`, truy cập đối số/instance và trong một số trường hợp gọi `invocation.proceed()` để đi tới implementation thật. Nhưng khả năng này làm tăng coupling với bytecode và side effect thật.

Nếu một test phải fake nhiều bước nội bộ rồi `proceed()` tùy nhánh, hãy xem lại **ranh giới của SUT**: có thể tách HTTP client, clock hoặc builder factory ra một collaborator rõ nghĩa để test bình thường hơn.

### 7.3. Không fake tùy tiện class initializer

JMockit có cơ chế faking `$clinit` ở một số phiên bản, nhưng static initializer của JVM chỉ được thực thi một lần. Nếu bạn thay nó bằng code giả trong lần class được nạp, các static field vốn được gán khi khởi tạo thật có thể không bao giờ nhận giá trị thông thường trong JVM test hiện tại.

Vì vậy không dùng faking `$clinit` như một cách sửa nhanh cho test khó cấu hình; ưu tiên thiết kế lại initialization hoặc chạy test cô lập với lifecycle thực sự được hiểu rõ.

## 8. Version matrix: các mốc làm thay đổi cách tích hợp

**Không được nhìn tên `jmockit` rồi tự cho rằng mọi code/tutorial đều dùng chung API.** Lịch sử chính thức của dòng 1.x ghi nhận một số thay đổi đáng chú ý:

| Mốc JMockit 1.x | Thông tin từ development history chính thức | Hệ quả khi đọc / nâng cấp test |
| --- | --- | --- |
| **1.23 — 04/2016** | Bỏ hỗ trợ mock `private` methods/constructors qua Expectations API; `NonStrictExpectations` bị deprecated | Đừng sao chép ví dụ private mocking hoặc `NonStrictExpectations` từ tutorial rất cũ. |
| **1.26 — 07/2016** | Bổ sung hỗ trợ JUnit 5 ở mốc **5.0.0-M1** | Đây là hỗ trợ phiên bản milestone, **không** bảo đảm mọi JUnit Jupiter hiện đại. |
| **1.40 — 06/2018** | Yêu cầu JDK 7+ cho chạy test; bỏ JDK 6 | Thư viện phải được đối chiếu với JDK dự án, không chỉ với source level của bài. |
| **1.42 — 08/2018** | `-javaagent` trở thành tham số khởi động JVM **bắt buộc** | Chỉ khai báo dependency chưa đủ: Maven/Gradle/IDE phải chạy test JVM với agent. |
| **1.45 — 01/2019** | Không còn cho annotation mocking trên các interface collection/map của Java SE | Cẩn thận với test cũ `@Mocked List`/`@Injectable Map`. |
| **1.46 — 03/2019** | Thêm hỗ trợ cho **JUnit 5.4.0** | Với JUnit mới hơn, cần kiểm tra thực tế thay vì suy rằng luôn tương thích. |
| **1.47 — 06/2019** | Xóa `Deencapsulation`; fake `@Mock` nhắm private method/constructor bị coi là lỗi | Nhiều bài viết cũ về bypass private không còn đúng cho mốc này. |
| **1.48 — 08/2019** | Bỏ partial mocking **class** qua `new Expectations(TargetClass.class)` | Với trường hợp cần fake một phần method/static/constructor, tài liệu hướng sang `MockUp`. |
| **1.49 — 29/12/2019** | Trang development history chính thức vẫn ghi là **current release** của dòng công bố ở đó | Không coi mốc 2019 là xác nhận tương thích JDK 17/21+ hoặc JUnit hiện tại. |

Bảng này là **mốc thay đổi API/giới hạn theo phát hành** của dự án JMockit 1.x được trang chính thức ghi lại, không phải ma trận đã chạy thử với mọi JDK/framework. Các **fork hoặc artifact cùng tên từ nhà phát hành khác** có thể có version mới hơn và lịch sử hỗ trợ khác; phải kiểm tra chính xác `groupId:artifactId:version` trước khi đưa vào build.

**Điểm đặc biệt:** JMockit 1.47 không phải là “bản đầu tiên biết mock private”, mà là mốc **siết chặt việc fake private**. Khi đọc mã legacy, cần phân biệt *khả năng kỹ thuật từng tồn tại* và *API được khuyến nghị/còn hoạt động*.

Nguồn cho các mốc: [JMockit Development history](https://jmockit.github.io/changes.html).

## 9. Ma trận tương thích phải được kiểm chứng, không được tự suy ra

Một bản JMockit muốn chạy trong dự án phải tương thích **đồng thời** với nhiều tầng:

```text
        Source/test code
              |
              v
  JMockit API version / artifact
              |
              v
     JUnit 4 / Jupiter / TestNG
              |
              v
  JDK & JVM instrumentation rules
              |
              v
  Maven Surefire / Gradle Test / IDE runner
              |
              v
  Other javaagent (JaCoCo, Mockito/Byte Buddy ...)
              |
              v
  Real runtime behavior of test suite
```

| Tầng | Câu hỏi cần xác nhận | Dấu hiệu không tương thích |
| --- | --- | --- |
| **JMockit version** | API `Expectations`/`MockUp` có còn signature như test đang viết? | Lỗi biên dịch, `NoSuchMethodError` hoặc annotation không còn được hỗ trợ. |
| **JUnit/TestNG version** | Runner/engine có nhận dạng và thực thi hook của JMockit không? | `@Mocked`/`@Injectable` không được khởi tạo, test parameter injection lỗi. |
| **JDK** | Class instrumentation có hoạt động trên bytecode/JVM/module mới? | `IllegalAccessError`, `InaccessibleObjectException`, biến đổi class lỗi. |
| **Java agent** | JVM test có nạp JMockit agent **trước khi test framework chạy**? | `JMockit didn't get initialized`, instrumentation chưa có. |
| **Coverage agent** | Có xung đột khi nhiều agent transform cùng class không? | Lỗi transform class, coverage sai hoặc test fail chỉ khi bật JaCoCo. |
| **Mockito inline mocking** | Có xung đột mock maker/bytecode instrumentation trên cùng kiểu không? | Test pass riêng nhưng fail khi chạy chung suite. |
| **Build runner/IDE** | Cấu hình run của IDE có cùng JVM args với Gradle/Maven? | CLI pass nhưng IDE fail, hoặc ngược lại. |

### 9.1. Java 17/21 không được bảo đảm chỉ vì “Java 7+”

Trang tutorial JMockit nói JDK 7+ là yêu cầu tối thiểu theo thời điểm tài liệu, **không** chứng nhận rằng JMockit 1.49 đã được kiểm thử và hoạt động với mọi phiên bản Java phát hành nhiều năm sau 2019.

Đã có báo cáo cộng đồng về tổ hợp **JMockit 1.49 + JaCoCo + Java 17** gặp xung đột class instrumentation. Đây là **báo cáo sự cố**, không phải khẳng định mọi dự án Java 17 đều thất bại. Với JDK mới, bắt buộc thử trên chính cấu hình thực tế của dự án. Tham khảo: [JMockit issue #729](https://github.com/jmockit/jmockit1/issues/729).

**Không tự thêm hàng loạt `--add-opens` hoặc đổi thứ tự agent theo bài blog** khi chưa xem lỗi cụ thể. Mỗi tham số mở module phải có lý do an toàn và vận hành. Việc vượt lỗi module không có nghĩa mọi API mock đều chạy đúng.

## 10. Điều kiện tích hợp: dependency và -javaagent

### 10.1. Maven — khai báo artifact theo version đã chọn

Ví dụ cấu hình **minh họa cho dòng chính thức 1.49**:

```xml
<properties>
    <jmockit.version>1.49</jmockit.version>
</properties>

<dependencies>
    <dependency>
        <groupId>org.jmockit</groupId>
        <artifactId>jmockit</artifactId>
        <version>${jmockit.version}</version>
        <scope>test</scope>
    </dependency>
</dependencies>
```

Trong Maven Surefire/Failsafe, JVM chạy test cần được cấu hình agent. Mô tả sơ đồ:

```xml
<configuration>
    <argLine>
        -javaagent:"${settings.localRepository}/org/jmockit/jmockit/${jmockit.version}/jmockit-${jmockit.version}.jar"
    </argLine>
</configuration>
```

**Không copy phần `argLine` vào build thật mà quên cấu hình khác.** Dự án có thể đã dùng `argLine` do JaCoCo/Surefire set; ghi đè nó sẽ vô tình tắt agent khác. Phải phối hợp các tùy chọn và kiểm tra thứ tự load theo tài liệu của đúng phiên bản plugin/JDK.

JUnit engine và Surefire provider cũng phải tương thích; JMockit **không tự cung cấp JUnit Jupiter test engine** cho dự án nếu build chưa có.

### 10.2. Gradle — agent nằm trong JVM của tác vụ Test

Ví dụ Groovy DSL dưới đây cho thấy **cách nạp agent**, không tuyên bố tổ hợp phiên bản nhất định sẽ chạy tốt trên JDK mới:

```groovy
def jmockitVersion = "1.49"

repositories {
    mavenCentral()
}

configurations {
    jmockitAgent
}

dependencies {
    // Bổ sung JUnit Jupiter API/engine và các version
    // phù hợp với dependency management của dự án.
    testImplementation "org.jmockit:jmockit:$jmockitVersion"
    jmockitAgent "org.jmockit:jmockit:$jmockitVersion"
}

tasks.withType(Test).configureEach {
    useJUnitPlatform()

    doFirst {
        def agentJar = configurations.jmockitAgent.singleFile
        jvmArgs "-javaagent:${agentJar.absolutePath}"
    }
}
```

**Lưu ý:** Java agent phải có hiệu lực **khi JVM khởi động**. Với Gradle, JVM args của test process phải được cấu hình trước khi test JVM được fork; việc đặt `doFirst` ở đây là một ví dụ cấu hình trước khi test task thực thi, nhưng dự án vẫn nên kiểm chứng JVM args thực tế hoặc chuyển cấu hình sang nơi tập trung phù hợp để tránh xung đột với những cấu hình task khác.

Đừng dùng `System.setProperty("javaagent", ...)` trong test như một cách thay cho `-javaagent`; điều đó không khiến JVM tự động nạp premain agent.

### 10.3. IDE và CI phải dùng cấu hình tương đương

Trong IDE, chạy một test bằng cấu hình JUnit riêng có thể **không kế thừa** JVM args từ Gradle/Maven. Trước khi kết luận JMockit lỗi:

1. Xem IDE chạy qua Gradle/Maven hay runner JUnit tích hợp.
2. Xác nhận `-javaagent` thực sự được truyền vào test JVM.
3. Xác nhận file JAR của agent là đúng version trong test classpath.
4. Chạy một test rất nhỏ có `@Injectable` và `Expectations` để xác nhận instrumentation.
5. Lặp lại trên CI với cùng JDK, runner và các agent coverage.

Không nên duy trì một “hướng dẫn chạy bằng tay” không được đưa vào cấu hình build chuẩn. Nếu CI cần thêm JVM args, hãy cấu hình theo quy ước bảo trì của dự án và lưu lý do tương thích.

## 11. Bài kiểm tra smoke-test tối thiểu trước khi giữ JMockit

Khi nâng từ JDK 8 hoặc 11 lên JDK 17/21, đừng lập tức chạy cả suite rồi quy mọi lỗi vào application. Hãy chuẩn bị **một nhóm test nhỏ, độc lập** để xác nhận từng khả năng cần dùng.

| Smoke test | Điều cần thấy | Nếu thất bại, nghĩ tới |
| --- | --- | --- |
| **JUnit discovery** | `@Test` được runner phát hiện và chạy | JUnit Platform/Jupiter engine hoặc provider. |
| **JMockit initialization** | `@Injectable` được cung cấp instance mock | Agent thiếu, test runner không tích hợp, version lệch. |
| **Expectations + verification** | Stub đúng được áp dụng, số lần verify đúng | Lỗi API, JUnit integration, class transformation. |
| **MockUp static** | Static method bị fake trong scope test hợp lệ | Instrumentation, class loading, module permission. |
| **Constructor interception** | SUT tự `new` class legacy nhưng test kiểm soát được hành vi | Constructor signature, mock scope/version. |
| **JaCoCo + JMockit** | Test chạy và báo coverage mà không lỗi transform | Xung đột agent/bytecode, thứ tự/cấu hình. |
| **Mockito + JMockit** | Test của hai thư viện chạy riêng và cùng suite | Hai cơ chế instrumentation tác động chồng nhau. |
| **IDE và CI** | Kết quả tương đương nhau | JVM args/JDK/test runner khác. |

Nếu một tính năng advanced **không được dùng trong codebase**, đừng đưa nó vào smoke matrix chỉ vì JMockit có khả năng đó. Ngược lại, nếu suite phụ thuộc nhiều vào fake static hoặc constructor, phải kiểm chứng chính các kịch bản ấy.

Đối với dự án có nhiều phiên bản JDK, nên dùng **ma trận pipeline**: một trục là JDK/test runner, trục còn lại là JMockit artifact đã chốt. Lưu kết quả pass/fail và nguyên nhân cụ thể; không suy diễn “chạy được trên Java 11” thành “sẽ chạy được trên Java 21”.

## 12. Những giới hạn không nên giải quyết bằng “mock sâu hơn”

### 12.1. Private method là chi tiết triển khai

JMockit từng hỗ trợ những lối can thiệp private trong các version cũ, nhưng lịch sử API đã **loại bỏ/hạn chế dần**: Expectations không còn hỗ trợ private method từ 1.23, và việc fake `@Mock` nhắm private method/constructor bị coi là lỗi từ 1.47.

Vì vậy không giới thiệu mẹo `Deencapsulation` cho code mới. `Deencapsulation` cũng đã bị xóa trong 1.47. Test nên gọi **public behavior**, để logic private chạy thật và khẳng định output/side effect.

Nếu một private method quá phức tạp, có vòng đời thay đổi riêng, hãy cân nhắc tách ra collaborator nghiệp vụ rồi test trực tiếp API của collaborator. Đừng tăng visibility chỉ để test “chạm vào” helper.

### 12.2. Static helper thuần không cần bị fake

Nếu static method chỉ tính một công thức thuần, hãy chạy thật và assert kết quả. Faking static nên dành cho phụ thuộc khó kiểm soát như thời gian hệ thống hoặc global SDK **khi chưa có đường thiết kế hợp lý hơn**.

### 12.3. Constructor thật không được kiểm tra khi đã bị thay thế

Nếu fake một constructor vốn kiểm tra endpoint không null, test constructor bị fake có thể pass mà implementation thật vẫn đang sai. Cần test riêng constructor thật hoặc integration/contract test cho adapter.

### 12.4. Không mock value object, collections hoặc record theo thói quen

Một `BookingRequest` hay `BookingReceipt` có giá trị rõ ràng nên được tạo thật. JMockit 1.45 thậm chí đã giới hạn annotation mocking với một số collection/map interface của Java SE. Mock những dữ liệu thuần khiến test rối và làm mất lợi thế assert theo giá trị.

## 13. So sánh JMockit với Mockito hiện đại theo mục tiêu test

| Mục tiêu | JMockit 1.x | Mockito hiện đại | Điều nên cân nhắc |
| --- | --- | --- | --- |
| Mock một interface đã được inject | `@Injectable` + `Expectations` | `@Mock`/`mock` + stubbing | Thường chọn công cụ đang được dự án chuẩn hóa. |
| Stub phản hồi | `result = ...` | `thenReturn` / `thenThrow` | Giữ assertion về SUT, không chỉ kiểm tra stub. |
| Verify tương tác | `Verifications`, `times` | `verify`, `times` | Chỉ khóa interaction thuộc contract. |
| Bắt đối số | `withCapture` | `ArgumentCaptor` | Dùng khi output không đủ quan sát side effect. |
| Xác minh thứ tự | `VerificationsInOrder` | `InOrder` | Chỉ khi thứ tự là yêu cầu thật. |
| Mock static | JMockit Expectations/Faking theo version | `mockStatic` với mock maker phù hợp | Đòi hỏi kiểm soát scope, instrumentation và JDK. |
| Can thiệp `new` | Mocking constructor/type, `MockUp` | `mockConstruction` khi mock maker hỗ trợ | Tốt nhất là inject factory nếu được. |
| Mock/fake một phần | `MockUp` + `Invocation` | `spy`/`doReturn` hoặc refactor | Tránh side effect và coupling với code nội bộ. |
| Test thuần | Không cần cả hai | Không cần cả hai | JUnit + object thật thường gọn nhất. |

**Điểm quan trọng:** Mockito cũng có khả năng mock nhiều phương thức static, constructor và final trong những cấu hình hiện đại. Vì thế không còn hợp lý khi kết luận “phải dùng JMockit vì Mockito tuyệt đối không mock được static/constructor”. Tuy nhiên, chi tiết mock maker và khả năng hỗ trợ luôn phải được xác nhận theo **version Mockito/JDK của dự án**.

### Khi nào giữ JMockit?

Có thể giữ một nhóm test JMockit legacy nếu:

- Bài test thật sự cần chặn dependency không thể inject ngay.
- Tổ hợp version **đã được smoke-test trên JDK hiện hành**.
- Có người bảo trì hiểu agent, faking scope và cách chẩn đoán lỗi.
- Test đang bảo vệ hành vi công khai chứ không chỉ “test pass nhờ mock mọi helper”.

### Khi nào nên chuyển dần sang Mockito hoặc fake/injection?

Đáng cân nhắc chuyển nếu:

- Java/JUnit/coverage đã nâng cấp, JMockit agent gây lỗi hoặc cản trở pipeline.
- Nhiều test phải fake private/static state, khiến refactor nào cũng gãy.
- Code production đã có seam rõ: constructor injection, Clock, interface client, repository.
- Người bảo trì khó hiểu double-brace `Expectations`/`Verifications` và phụ thuộc framework ít được duy trì.
- Một test có thể đơn giản hóa thành JUnit + object thật + một hoặc hai Mockito mock.

Không cần chuyển toàn bộ suite trong một commit. Chọn những test có rủi ro instrumentation hoặc giá trị bảo vệ hợp đồng rõ nhất rồi chuyển theo từng cụm.

## 14. Di chuyển một test JMockit sang Mockito có kiểm soát

Giả sử SUT đã nhận `FeePort` và `BookingPublisher` qua constructor như mục 4. Không cần JMockit static/construction mocking nữa. Ta có thể viết phiên bản Mockito:

```java
package training.jmockitlegacy;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

class BookingServiceMockitoTest {
    @Test
    void tinhPhiVaPublishBienNhan() {
        FeePort fees = mock(FeePort.class);
        BookingPublisher publisher = mock(BookingPublisher.class);
        BookingService sut = new BookingService(fees, publisher);

        when(fees.feeCents("VN")).thenReturn(2_500L);

        BookingReceipt expected =
                new BookingReceipt("BK-1", 102_500L);

        BookingReceipt actual = sut.confirm(
                new BookingRequest("BK-1", "VN", 100_000L)
        );

        assertEquals(expected, actual);
        verify(publisher).publish(expected);
    }
}
```

**Điều giữ nguyên:** SUT thật, dữ liệu đầu vào, kết quả mong đợi, side effect publish và quy tắc “phí phụ thuộc region”.

**Điều thay đổi:** công cụ tạo mock và cú pháp stubbing/verification. Đây là **dịch chuyển test double**, không phải thay đổi hành vi sản phẩm.

Một quy trình di chuyển an toàn:

1. **Chụp hợp đồng** bằng assertion hiện có: đầu ra, ngoại lệ, side effect.
2. Xác định cái gì bị JMockit mock ở phạm vi **type** và cái gì chỉ là một collaborator.
3. Thêm seam qua constructor/factory nếu cần, nhưng không refactor cả nghiệp vụ cùng lúc.
4. Viết test Mockito tương đương rồi chạy so sánh trên JDK mục tiêu.
5. Chạy integration test của adapter thật để tránh false confidence do cả hai bộ mock cùng che I/O.
6. Kiểm tra không còn test nào cần JMockit trước khi xóa `-javaagent` khỏi build.
7. Kiểm tra coverage/runner sau khi bỏ agent, vì việc tháo agent có thể thay đổi hành vi khác của suite.

### Trường hợp không chuyển máy móc được

Nếu test cũ dùng `MockUp` để fake `static` hoặc constructor trong code không inject được, chuyển trực tiếp sang Mockito `when` sẽ **không** chặn được lời gọi static/new. Phải chọn một trong hai hướng:

- Dùng `mockStatic` hoặc `mockConstruction` với mock maker, scope và runtime tương thích; hoặc
- **Refactor seam** để inject một `Clock`/`ClientFactory` rồi dùng mock bình thường.

Với static/construction mocking, cả hai thư viện đều có thể bị giới hạn bởi JDK/agent. Refactor thiết kế thường là phương án bền hơn.

## 15. Những lỗi thường gặp khi tích hợp hoặc nâng cấp

| Triệu chứng | Nguyên nhân có thể | Bước xử lý ưu tiên |
| --- | --- | --- |
| `JMockit didn't get initialized` | Test JVM chưa nạp agent phù hợp | Kiểm tra `-javaagent` trong Maven/Gradle/IDE và JAR thực. |
| Test chạy với JUnit 4 nhưng không chạy Jupiter | JUnit engine hoặc JMockit version/hook không khớp | Kiểm tra lịch sử JUnit 5 support và runner/engine hiện tại. |
| `@Mocked`/`@Injectable` không được áp dụng | Agent/extension/hook không chạy hoặc sai phiên bản | Test smoke nhỏ nhất; xác nhận init trước khi điều tra SUT. |
| Fake `@Mock` nhắm private method báo lỗi | JMockit 1.47+ loại bỏ kiểu mục tiêu này | Test public behavior hoặc trích xuất collaborator, không dùng mẹo private. |
| `Deencapsulation` không biên dịch | API đã bị xóa ở 1.47 | Bỏ phụ thuộc private reflection; dùng constructor injection/thiết kế lại. |
| `NonStrictExpectations` không biên dịch | API cũ đã bị bỏ sau deprecation | Chuyển sang `Expectations`/`Verifications` theo version. |
| `new Expectations(SomeClass.class)` lỗi | Partial mocking trên **class** bị bỏ từ 1.48 | Nếu hợp lý, dùng `MockUp` hoặc refactor. |
| Java 17 + coverage lỗi transform class | Agent/JaCoCo/bytecode không tương thích trong tổ hợp đó | Tách smoke test có/không coverage, xem log/issue đúng version. |
| IDE pass nhưng CI fail | JVM args/JDK/test runner khác nhau | So sánh command-line và effective test JVM args. |
| Test fail khi chạy chung với Mockito | Cơ chế mock/instrumentation chồng lấn hoặc state bị rò | Chạy từng nhóm riêng, xác định class bị biến đổi, xem xét tách fork. |
| Mock class rộng ảnh hưởng test khác | `@Mocked` hoặc fake áp dụng ngoài phạm vi mong muốn | Giảm phạm vi, dùng `@Injectable`/factory injection, tránh global fake. |
| Test xanh dù behavior thật bị hỏng | Mock cả logic SUT hoặc fake constructor/helper quan trọng | Chạy implementation thật ở tầng phù hợp và bổ sung integration test. |
| `withCapture` nhận không đúng dữ liệu | Đối số/kiểu/lời gọi không khớp hoặc verify đặt sai | Đối chiếu invocation thực, giữ capture chỉ cho boundary cần quan sát. |
| Thêm `--add-opens` khiến một test qua nhưng test khác vẫn fail | Nhiều vấn đề khác nhau bị gom thành “JPMS” | Xác minh chính xác nguyên nhân instrumentation và phiên bản. |

**Cách debug đúng thứ tự:** (1) JDK nào? (2) artifact và version JMockit nào? (3) runner JUnit/TestNG nào? (4) test JVM có agent không? (5) có agent khác không? (6) mock API nào đang được dùng? Sau khi các tầng công cụ rõ ràng, mới kiểm tra logic và dữ liệu của SUT.

## 16. Bài thực hành

### Bài A — Xác định phạm vi khả năng

Cho một `OrderService` phụ thuộc `PaymentGateway` được inject, nhưng dùng thêm `LegacyClock.nowMillis()` và `new AuditClient()`.

Hãy chia thành ba bài test: nghiệp vụ thanh toán, xử lý thời gian và ghi audit. Nêu test nào có thể dùng Mockito mock bình thường, test nào có thể cần MockUp/static/construction mocking nếu chưa refactor, và test nào nên bổ sung integration test.

### Bài B — Đọc một test Expectations

Trong ví dụ `BookingServiceJMockitTest` ở mục 4, hãy giải thích ý nghĩa của `@Injectable`, `result`, `times = 1`, `Verifications`. Xác định logic nào chạy thật và logic nào bị stub.

### Bài C — Phân biệt JUnit 5 milestone và runtime hiện tại

Dự án đang có JUnit Jupiter phiên bản mới hơn 5.4, JDK 17 và JMockit 1.49. Có nên kết luận tổ hợp này tương thích chỉ vì lịch sử ghi nhận hỗ trợ JUnit 5 ở 1.26 và JUnit 5.4.0 ở 1.46?

**Yêu cầu:** đề xuất smoke matrix và ghi rõ lý do kết luận **chưa thể bảo đảm** nếu chưa chạy trên tổ hợp thật.

### Bài D — Sửa lỗi agent thiếu

Một test Gradle nhận thông báo JMockit không khởi tạo, dù dependency `org.jmockit:jmockit` đã có trong test runtime classpath. Chỉ ra sự khác nhau giữa **test dependency** và **JVM premain agent**. Viết cấu hình `-javaagent` cho test task và mô tả cách đối chiếu IDE/CI.

### Bài E — Xác định API cũ không còn đúng

Đọc bốn đoạn mã giả:

```text
NonStrictExpectations
Deencapsulation.setField(...)
new Expectations(LegacyClient.class) { ... }
new MockUp<LegacyClient>() { @Mock void privateHelper() { ... } }
```

Dùng bảng version ở mục 8 để xác định vì sao cần thay đổi trên JMockit 1.49. Không tìm cách tái tạo private mocking bằng reflection chỉ để test cũ xanh.

### Bài F — Bắt đối số

Viết một verification cho `BookingPublisher.publish(BookingReceipt)`, dùng `withCapture()` để lấy receipt gửi ra và assert `bookingId`, `totalCents` bằng JUnit. So sánh với Mockito `ArgumentCaptor`: khác cú pháp, cùng mục tiêu quan sát đối số ở boundary.

### Bài G — Lập kế hoạch chuyển test legacy

Một suite có 200 test JMockit, trong đó 160 test chỉ mock interface đã inject, 30 test fake static clock và 10 test fake constructor của SDK.

Đề xuất kế hoạch theo từng nhóm: chuyển interface trước, đưa `Clock` vào constructor khi có thể, xử lý SDK qua factory hoặc scoped construction mocking, chạy test song song phiên bản cũ/mới và chỉ xóa agent khi không còn test phụ thuộc.

### Bài H — Tìm false confidence

Một test mock `FeePort` trả 2.500 xu, assert `BookingReceipt.totalCents()` đúng, rồi kết luận “hệ thống thanh toán thật đã thu 102.500 xu”. Giải thích vì sao kết luận sai và nêu tầng contract/integration test cần thiết để kiểm tra gateway thật.

## 17. Checklist kiểm tra điều kiện tích hợp theo phiên bản

- [ ] Tôi biết **groupId:artifactId:version** chính xác của JMockit, không trộn lịch sử fork với dòng chính thức.
- [ ] Tôi đã đối chiếu version API đang dùng: `@Mocked`, `@Injectable`, `Expectations`, `MockUp`.
- [ ] Tôi nhớ các mốc JUnit 5 M1 (1.26), JUnit 5.4.0 (1.46), `-javaagent` bắt buộc (1.42).
- [ ] Tôi không dùng `Deencapsulation` hoặc private faking kiểu cũ trên 1.47+.
- [ ] Tôi không mặc định `new Expectations(TargetClass.class)` còn hỗ trợ class partial mocking từ 1.48.
- [ ] Tôi không xem JMockit 1.49 là lời bảo đảm tương thích JDK 17/21+.
- [ ] Tôi đã kiểm tra runner JUnit Jupiter/TestNG phù hợp và các annotation được khởi tạo đúng.
- [ ] Tôi đã xác nhận test JVM khởi động với `-javaagent` đúng JAR và không chỉ có dependency trong classpath.
- [ ] Tôi không ghi đè cấu hình `argLine` hoặc JVM args của coverage agent một cách tùy tiện.
- [ ] Tôi có smoke test riêng cho khả năng static/constructor/faking đang thật sự sử dụng.
- [ ] Tôi kiểm tra xung đột với JaCoCo/Mockito inline nếu suite dùng chung instrumentation.
- [ ] Tôi giữ SUT và logic nghiệp vụ quan trọng chạy thật; chỉ mock dependency cần cô lập.
- [ ] Tôi chỉ verify tương tác thuộc contract, không cố khóa mọi helper hoặc thứ tự không cần thiết.
- [ ] Tôi hiểu test dùng mock không chứng minh adapter hoặc dịch vụ ngoài hoạt động đúng.
- [ ] Tôi có phương án dùng constructor/factory injection hoặc Mockito thay thế khi JMockit cản trở nâng cấp.
- [ ] Tôi không coi một test pass trên IDE hay một JDK là bằng chứng cho mọi môi trường CI.

## 18. Nguồn đối chiếu và kết luận

Các nguồn phù hợp để kiểm tra những khác biệt theo phiên bản:

- [JMockit — Introduction / Running tests](https://jmockit.github.io/tutorial/Introduction.html): quy trình cấu hình dependency và yêu cầu `-javaagent`.
- [JMockit — Mocking](https://jmockit.github.io/tutorial/Mocking.html): `@Mocked`, `@Injectable`, `Expectations`, `Verifications`, argument capturing và mocking scope.
- [JMockit — Faking](https://jmockit.github.io/tutorial/Faking.html): `MockUp<T>`, `@Mock`, `$init`, `$clinit` và `Invocation`.
- [JMockit — Development history](https://jmockit.github.io/changes.html): các mốc chính thức của 1.x từ hỗ trợ JUnit đến thay đổi API/private mocking.
- [JMockit GitHub issue #729](https://github.com/jmockit/jmockit1/issues/729): ví dụ báo cáo cộng đồng về khó khăn khi kết hợp JMockit/JaCoCo/Java 17; cần xem là evidence của một tình huống, không phải ma trận hỗ trợ chính thức.

**Kết luận:** JMockit 1.x có khả năng mạnh khi phải cô lập các phụ thuộc legacy mà code tự tạo bằng `new`, dùng `static` hoặc có API khó inject. Nhưng **mỗi khả năng phải được đánh giá trong giới hạn API theo phiên bản và cấu hình JVM thực tế**, đặc biệt với JUnit Jupiter, JDK mới và các Java agent cùng chạy. Với mã nguồn có thể thiết kế lại, dùng SUT thật, constructor/factory injection, Mockito/fake phù hợp và integration test cho adapter thường cho bộ test dễ hiểu, ít phụ thuộc instrumentation và bền hơn khi refactor.

