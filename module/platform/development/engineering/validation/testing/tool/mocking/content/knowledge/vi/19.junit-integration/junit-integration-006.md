# `@TestInstance` và ảnh hưởng tới trạng thái được dùng lại

Trong JUnit Jupiter (JUnit 5), `@TestInstance` xác định **vòng đời đối tượng test class**. Mặc định, JUnit tạo một test instance mới cho mỗi phương thức hoặc lượt chạy test (`PER_METHOD`); nếu chọn `@TestInstance(TestInstance.Lifecycle.PER_CLASS)`, JUnit sử dụng **cùng một instance** cho nhiều phương thức trong test class.

Sự khác biệt tưởng nhỏ này ảnh hưởng trực tiếp đến những field có trạng thái: đối tượng SUT được giữ ở field, danh sách dữ liệu thử nghiệm, fake trong bộ nhớ, bộ đếm, cache, spy, captor hoặc mock được tạo thủ công. Một bài test độc lập có thể bắt đầu phụ thuộc vào test chạy trước nếu chuyển sang `PER_CLASS` mà không xem lại cách dựng và dọn fixture.

Bài thuộc chương **Kết hợp JUnit** trong module thực hành test double và Mockito để cô lập phụ thuộc trong unit test Java. Ta sẽ so sánh hai lifecycle, tích hợp `MockitoExtension`, dùng constructor injection để tạo SUT rõ ràng, kiểm chứng hành vi nghiệp vụ vừa đủ và tránh tạo test dễ vỡ khi refactor.

## 1. Hai chế độ vòng đời của JUnit Jupiter

| Đặc điểm | `PER_METHOD` (mặc định) | `PER_CLASS` |
| --- | --- | --- |
| Số test instance | Instance mới cho mỗi lần thực thi test. | Một instance được dùng lại trong test class. |
| Field do test class khởi tạo | Được tạo lại khi instance mới được dựng. | Giữ giá trị, trừ khi code chủ động gán lại/clear. |
| `@BeforeEach` / `@AfterEach` | Chạy cho từng test/lượt thực thi. | **Vẫn chạy** cho từng test/lượt thực thi. |
| `@BeforeAll` / `@AfterAll` | Thường phải là `static`. | Có thể là instance method (không `static`). |
| Khả năng rò trạng thái giữa test | Thấp hơn đối với instance field. | Cao hơn nếu có mutable field dùng chung. |
| Thứ tự chạy phương thức | Không nên dựa vào thứ tự để bảo vệ độc lập. | **Cũng không nên** dựa vào thứ tự. |
| Mục đích phù hợp | Unit test thông thường, fixture riêng. | Fixture chung đắt đỏ hoặc trường hợp cần instance-level `@BeforeAll`. |

Cách khai báo tường minh:

~~~java
import org.junit.jupiter.api.TestInstance;

@TestInstance(TestInstance.Lifecycle.PER_METHOD)
class IsolatedLifecycleTest {
    // Mỗi test invocation có test instance riêng.
}

@TestInstance(TestInstance.Lifecycle.PER_CLASS)
class SharedLifecycleTest {
    // Các test invocation dùng chung một test instance.
}
~~~

Nếu không khai báo annotation, JUnit Jupiter mặc định dùng `PER_METHOD`, trừ khi cấu hình mặc định của test platform đã thay đổi. Dù dùng `PER_CLASS`, JUnit **không tự động reset từng field** trước test mới: trách nhiệm thiết kế fixture độc lập vẫn thuộc về tác giả test.

### Hình dung thời điểm tạo instance

~~~mermaid
flowchart TB
    subgraph A["PER_METHOD"]
      A1["new TestClass #1"] --> A2["@BeforeEach #1"]
      A2 --> A3["@Test A"]
      A3 --> A4["@AfterEach #1"]
      A5["new TestClass #2"] --> A6["@BeforeEach #2"]
      A6 --> A7["@Test B"]
      A7 --> A8["@AfterEach #2"]
    end
    subgraph B["PER_CLASS"]
      B1["new TestClass #1"] --> B2["@BeforeAll"]
      B2 --> B3["@BeforeEach A"]
      B3 --> B4["@Test A"]
      B4 --> B5["@AfterEach A"]
      B5 --> B6["@BeforeEach B"]
      B6 --> B7["@Test B"]
      B7 --> B8["@AfterEach B"]
      B8 --> B9["@AfterAll"]
    end
~~~

Sơ đồ mô tả trình tự khái niệm khi chạy tuần tự. JUnit không cam kết tên test A phải chạy trước B nếu ta không cấu hình thứ tự; và nếu bật thực thi song song thì các lượt test có thể xen kẽ theo cấu hình tương ứng.

## 2. Trạng thái field nào sẽ được giữ lại?

Xét một test class có field:

~~~java
private final java.util.List<String> processedIds =
    new java.util.ArrayList<>();

private int successCount = 0;
~~~

Với `PER_METHOD`, mỗi instance có `processedIds` ban đầu rỗng và `successCount == 0`. Với `PER_CLASS`, **chính hai field đó** có thể còn dữ liệu sau test đầu và được test tiếp theo nhìn thấy.

Ví dụ **cố ý có vấn đề**:

~~~java
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.ArrayList;
import java.util.List;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.TestInstance;

@TestInstance(TestInstance.Lifecycle.PER_CLASS)
class BadSharedFixtureTest {
    private final List<String> published = new ArrayList<>();

    @Test
    void firstScenario() {
        published.add("EVENT-1");
    }

    @Test
    void anotherScenario() {
        // Không bảo đảm vì list có thể đã bị test khác sửa.
        assertTrue(published.isEmpty());
    }
}
~~~

Đây không phải ví dụ nên chạy làm test chính thức. Nó minh họa **phụ thuộc vào trạng thái chia sẻ và thứ tự thực thi**: `anotherScenario` có thể cho kết quả khác nhau tùy trường hợp chạy riêng hoặc cùng suite, theo thứ tự nào, hay có chạy song song không.

**Không sửa bằng `@TestMethodOrder` chỉ để làm test xanh.** Việc ép một test “dọn đường” cho test khác thường che giấu lỗi thiết kế. Chọn `PER_METHOD` hoặc chủ động khởi tạo lại fixture ở `@BeforeEach` là giải pháp phù hợp hơn cho các kịch bản độc lập.

## 3. Bài toán Mockito: service có trạng thái riêng

Giả sử `ReservationService` dùng hai cổng ngoài: `SeatPort` kiểm tra/giữ chỗ và `ReservationPublisher` phát sự kiện. Service còn có bộ đếm số lần giữ chỗ thành công trong **đời sống của chính service instance**.

~~~java
import java.util.Objects;

interface SeatPort {
    boolean hold(String reservationId);
}

interface ReservationPublisher {
    void publish(String reservationId);
}

record ReservationOutcome(boolean accepted, int acceptedSoFar) {}

final class ReservationService {
    private final SeatPort seats;
    private final ReservationPublisher publisher;
    private int acceptedCount;

    ReservationService(SeatPort seats, ReservationPublisher publisher) {
        this.seats = Objects.requireNonNull(seats);
        this.publisher = Objects.requireNonNull(publisher);
    }

    ReservationOutcome reserve(String reservationId) {
        if (reservationId == null || reservationId.isBlank()) {
            throw new IllegalArgumentException("reservationId rỗng");
        }

        if (!seats.hold(reservationId)) {
            return new ReservationOutcome(false, acceptedCount);
        }

        acceptedCount++;
        publisher.publish(reservationId);
        return new ReservationOutcome(true, acceptedCount);
    }
}
~~~

`ReservationService` là SUT thật. `SeatPort` và `ReservationPublisher` là các interface cộng tác viên; trong production, chúng có thể giao tiếp với hệ thống chỗ ngồi hoặc message broker. Với unit test, ta thay chúng bằng Mockito mock, không gọi hạ tầng thật.

Giá trị `acceptedSoFar` giúp nhìn thấy ngay rủi ro tái sử dụng **SUT có trạng thái**. Nếu SUT bị giữ qua hai test, kết quả `acceptedSoFar` của test sau có thể chịu ảnh hưởng test trước.

## 4. Lựa chọn mặc định: `PER_METHOD` với `MockitoExtension`

Với JUnit Jupiter, `@ExtendWith(MockitoExtension.class)` tích hợp Mockito để khởi tạo `@Mock` và quản lý stubbing/verification trong vòng đời mỗi lượt test. Bản thân annotation `@Mock` không đủ nếu không có một cơ chế khởi tạo phù hợp.

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class ReservationServicePerMethodTest {
    @Mock SeatPort seats;
    @Mock ReservationPublisher publisher;

    private ReservationService service;

    @BeforeEach
    void setUp() {
        service = new ReservationService(seats, publisher);
    }

    @Test
    void giuChoThanhCongThiTraCountMotVaPhatSuKien() {
        when(seats.hold("R-1")).thenReturn(true);

        ReservationOutcome actual = service.reserve("R-1");

        assertEquals(new ReservationOutcome(true, 1), actual);
        verify(publisher).publish("R-1");
    }

    @Test
    void tuChoiGiuChoThiKhongPhatSuKien() {
        when(seats.hold("R-2")).thenReturn(false);

        ReservationOutcome actual = service.reserve("R-2");

        assertEquals(new ReservationOutcome(false, 0), actual);
        verifyNoInteractions(publisher);
    }
}
~~~

Test class không khai báo `@TestInstance`, vì thế dùng **`PER_METHOD` mặc định**. JUnit tạo instance mới cho từng test, rồi `MockitoExtension` khởi tạo các mock cần thiết. `@BeforeEach` dựng **SUT mới** bằng đúng hai mock của test hiện tại.

Điểm đáng chú ý:

- Hai bài test đều kỳ vọng bộ đếm bắt đầu từ `0` vì chúng có SUT riêng.
- `when(...)` nằm trong bài test dùng nó, không đặt ở `@BeforeEach` một cách tràn lan. Điều này giảm stub dư và tránh `UnnecessaryStubbingException` khi strict stubbing được bật.
- `assertEquals(...)` kiểm chứng kết quả nghiệp vụ, còn `verify(publisher)` hoặc `verifyNoInteractions(publisher)` chỉ bảo vệ tác động quan trọng.
- Không cần `reset(seats, publisher)` cuối test. Vòng đời tách biệt đã giúp các kịch bản độc lập.

### Vì sao không nên tạo SUT bằng `@BeforeAll`?

Ở chế độ `PER_METHOD`, `@BeforeAll` không phải nơi thích hợp để dựng SUT chứa state dành riêng cho một test, vì nó chạy **một lần cho test class**. Với `MockitoExtension`, các `@Mock` field được chuẩn bị quanh từng lượt test; **đừng giả định** field mock đã sẵn sàng ở `@BeforeAll`. Cách nhất quán nhất là dựng SUT trong `@BeforeEach` hoặc ngay thân test.

## 5. Dùng `PER_CLASS` nhưng vẫn giữ các test độc lập

`PER_CLASS` không bắt buộc mọi bài test chia sẻ trạng thái nghiệp vụ. Ta có thể cho JUnit tái sử dụng **test class instance**, nhưng tạo lại **SUT và fixture mutable ở `@BeforeEach`**.

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.TestInstance;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@TestInstance(TestInstance.Lifecycle.PER_CLASS)
@ExtendWith(MockitoExtension.class)
class ReservationServicePerClassSafeTest {
    @Mock SeatPort seats;
    @Mock ReservationPublisher publisher;

    private ReservationService service;

    @BeforeEach
    void setUp() {
        // Cực kỳ quan trọng: tạo một SUT mới cho mỗi test.
        service = new ReservationService(seats, publisher);
    }

    @Test
    void requestA() {
        when(seats.hold("R-A")).thenReturn(true);

        assertEquals(
            new ReservationOutcome(true, 1),
            service.reserve("R-A")
        );
        verify(publisher).publish("R-A");
    }

    @Test
    void requestB() {
        when(seats.hold("R-B")).thenReturn(true);

        assertEquals(
            new ReservationOutcome(true, 1),
            service.reserve("R-B")
        );
        verify(publisher).publish("R-B");
    }
}
~~~

Cả hai phương thức kỳ vọng `acceptedSoFar == 1`. Vì `setUp()` chạy trước **mỗi test**, field `service` được thay bằng SUT mới dù test instance của JUnit là một đối tượng chung.

Điều cần hiểu đúng: `MockitoExtension` quản lý lifecycle Mockito của từng test, nhưng **không thể bảo đảm mọi field tùy ý của test class đều trở về trạng thái ban đầu**. Chẳng hạn `private final List<String> history`, một fake trong bộ nhớ hay đối tượng SUT do bạn tự tạo có thể tiếp tục tồn tại trong `PER_CLASS` nếu không được thay mới.

### Cách tái lập fixture rõ ràng

| Field | Rủi ro với `PER_CLASS` | Cách xử lý |
| --- | --- | --- |
| `ReservationService service` có bộ đếm | Bộ đếm từ test trước còn giữ | `service = new ReservationService(...)` trong `@BeforeEach`. |
| `List<Event> emitted` | Dữ liệu cũ còn trong list | Tạo list mới hoặc `clear()` nếu không có luồng khác sử dụng. |
| Fake repository có `Map` mutable | Bản ghi từ test trước ảnh hưởng kết quả | Fake mới cho từng test hoặc reset state có chủ đích. |
| `Clock.fixed(...)` immutable | Dùng chung thường an toàn | Có thể tạo một lần nếu dữ liệu đó thật sự bất biến. |
| Mock tự tạo bằng `Mockito.mock(...)` ở field | Lịch sử tương tác/stub có thể tồn tại nếu tái dùng chính instance | Tạo mock mới trong `@BeforeEach`, đừng phụ thuộc `reset(...)`. |
| `@Spy` / `@InjectMocks` | Đối tượng thật có thể còn state; phụ thuộc cơ chế khởi tạo và việc tái sử dụng | Kiểm tra vòng đời và ưu tiên tự dựng SUT mới, thay vì cho rằng annotation tự reset state nghiệp vụ. |

## 6. Bẫy thường gặp: dùng `@BeforeAll` để dựng SUT với field `@Mock`

Vì `PER_CLASS` cho phép `@BeforeAll` không `static`, ta dễ viết:

~~~java
// Ví dụ CỐ Ý SAI về thời điểm dựng fixture:
@TestInstance(TestInstance.Lifecycle.PER_CLASS)
@ExtendWith(MockitoExtension.class)
class PrematureInitializationTest {
    @Mock SeatPort seats;
    @Mock ReservationPublisher publisher;

    private ReservationService service;

    @BeforeAll
    void initializeOnce() {
        // Đừng giả định @Mock field đã được extension
        // khởi tạo trước thời điểm @BeforeAll.
        service = new ReservationService(seats, publisher);
    }
}
~~~

Với quy trình thông thường của `MockitoExtension`, field `@Mock` được xử lý trong lifecycle của mỗi test; tại `@BeforeAll` chúng có thể vẫn là `null`. Ví dụ này có thể ném `NullPointerException` từ constructor trước khi test chạy, hoặc để lại các tham chiếu không đúng về sau.

**Cách sửa:** `@BeforeEach` dựng service bằng mock đang sẵn sàng của test hiện tại. Nếu muốn làm thiết lập dùng chung ở `@BeforeAll`, nên giới hạn nó vào tài nguyên **không phụ thuộc mock per-test**, như một cấu hình bất biến hoặc dữ liệu chỉ đọc:

~~~java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;

@TestInstance(TestInstance.Lifecycle.PER_CLASS)
class SharedImmutableFixtureTest {
    private Clock fixedClock;

    @BeforeAll
    void initializeOnce() {
        fixedClock = Clock.fixed(
            Instant.parse("2026-01-01T00:00:00Z"),
            ZoneOffset.UTC
        );
    }

    @Test
    void usesFixedClock() {
        assertEquals(
            Instant.parse("2026-01-01T00:00:00Z"),
            fixedClock.instant()
        );
    }
}
~~~

Đoạn trên giả định các import `@Test`, `@BeforeAll`, `@TestInstance` và `assertEquals` đã được thêm trong file test. Mục đích minh họa là **một cấu hình bất biến được tạo một lần**, không phải khởi tạo cộng tác viên trạng thái dùng chung.

## 7. `@InjectMocks`, `@Spy` và `@Captor` dưới `PER_CLASS`

Mockito cung cấp nhiều annotation:

- `@Mock` đánh dấu cộng tác viên cần tạo mock.
- `@Spy` đánh dấu đối tượng có thể gọi code thật ở các method chưa stub.
- `@InjectMocks` yêu cầu Mockito thử tạo hoặc gắn phụ thuộc mock/spy vào SUT.
- `@Captor` đánh dấu captor để thu đối số trong verification.

Chúng **không thay đổi vòng đời test instance** do JUnit chọn. `MockitoExtension` có nhiệm vụ mở/đóng session và xử lý các annotation của Mockito theo lifecycle, nhưng điều đó không tương đương với lời hứa rằng **mọi đối tượng ứng dụng** được reset hoàn toàn trước mỗi test.

Ví dụ có rủi ro khi test class `PER_CLASS` giữ SUT mutable ở field và chỉ dựa vào `@InjectMocks`:

~~~java
// Ví dụ thảo luận, không phải quy ước khuyến nghị:
@TestInstance(TestInstance.Lifecycle.PER_CLASS)
@ExtendWith(MockitoExtension.class)
class RiskyInjectMocksTest {
    @Mock SeatPort seats;
    @Mock ReservationPublisher publisher;

    @InjectMocks ReservationService service;

    // Đừng mặc định service được dựng mới và
    // acceptedCount quay về 0 trước mọi test.
}
~~~

`@InjectMocks` không phải một dependency-injection container hoàn chỉnh và không phải API reset đối tượng. Nếu object đã tồn tại, hoặc có trường mutable được tạo qua một đường khác, mức độ tái sử dụng/injection phụ thuộc trạng thái field và cơ chế Mockito. Với SUT có trạng thái, cách ít bất ngờ hơn:

~~~java
@Mock SeatPort seats;
@Mock ReservationPublisher publisher;
private ReservationService service;

@BeforeEach
void setUp() {
    service = new ReservationService(seats, publisher);
}
~~~

**Spy:** phương thức thật trên spy có thể thay đổi trạng thái. Đừng suy ra nó tự quay về mặc định chỉ vì JUnit gọi một phương thức test khác.

**Captor:** `capture()` thu dữ liệu từ các lời gọi được verify; nếu tự tạo captor rồi giữ nó ở field `PER_CLASS`, dữ liệu capture có thể tồn tại nếu tái dùng instance ấy. Dùng captor local hoặc tạo captor mới trong `@BeforeEach`. Với `@Captor` do Mockito quản lý, vẫn nên tránh viết test phụ thuộc vào lịch sử capture của test trước.

## 8. Vì sao `Mockito.reset(mock)` không phải giải pháp mặc định?

Đôi khi test dùng `PER_CLASS` giữ một mock tự tạo ở field:

~~~java
@TestInstance(TestInstance.Lifecycle.PER_CLASS)
class SharedMockTest {
    private final SeatPort seats = Mockito.mock(SeatPort.class);

    // Các test dùng cùng mock nếu không thay bằng instance mới.
}
~~~

Khi hai test dùng chung mock, stubbing, lời gọi đã ghi nhận và kết quả của `verify(...)` có thể ảnh hưởng nhau. Có thể gọi `Mockito.reset(seats)`, nhưng cách này thường che giấu vấn đề **dùng chung fixture không cần thiết**.

Ưu tiên:

~~~java
private SeatPort seats;
private ReservationPublisher publisher;
private ReservationService service;

@BeforeEach
void setUp() {
    seats = Mockito.mock(SeatPort.class);
    publisher = Mockito.mock(ReservationPublisher.class);
    service = new ReservationService(seats, publisher);
}
~~~

Ví dụ cuối là một cách tạo mock **thủ công**, không kết hợp thêm `@Mock` trên cùng field. Mỗi lần chạy test, cả mock lẫn SUT đều mới. Nếu đã dùng `MockitoExtension` và `@Mock`, để extension quản lý mock, còn tự dựng SUT trong `@BeforeEach` là đủ.

Hạn chế sử dụng `lenient()` hoặc tắt strict stubbing chỉ để không thấy lỗi stub thừa từ fixture chia sẻ. Kiểm tra lại đường gọi test và chỉ stub những hành vi liên quan.

## 9. `@BeforeEach`, `@AfterEach` và thứ tự test

### `@BeforeEach` vẫn luôn chạy ở `PER_CLASS`

Sự hiểu lầm phổ biến là `PER_CLASS` khiến `@BeforeEach` chỉ chạy một lần. Không đúng: `@BeforeEach` vẫn chạy trước **mỗi lượt test**, và `@AfterEach` vẫn chạy sau mỗi lượt. Chỉ `@BeforeAll` và `@AfterAll` là callback ở mức toàn bộ test class.

### `@TestMethodOrder` không khắc phục rò trạng thái

JUnit có `@TestMethodOrder` và `@Order` nếu hệ thống thật sự cần thứ tự. Tuy nhiên, test nghiệp vụ độc lập không nên cần test A tạo state để test B pass. Một suite như vậy dễ thất bại khi chỉ chạy riêng một phương thức hoặc khi đội phát triển thêm test mới.

Nếu bạn cần kiểm tra **chuỗi thao tác** (đặt lần 1 rồi đặt lần 2), hãy đặt cả chuỗi đó **trong một test duy nhất**:

~~~java
@Test
void haiLanGiuChoThanhCongTrongCungMotKichBan() {
    when(seats.hold("R-1")).thenReturn(true);
    when(seats.hold("R-2")).thenReturn(true);

    assertEquals(
        new ReservationOutcome(true, 1),
        service.reserve("R-1")
    );
    assertEquals(
        new ReservationOutcome(true, 2),
        service.reserve("R-2")
    );

    verify(publisher).publish("R-1");
    verify(publisher).publish("R-2");
}
~~~

Đoạn trên nằm trong class có `seats`, `publisher` và `service` được tạo mới cho test như các ví dụ trước. Nó cố ý kiểm tra state tăng trong **một kịch bản**, thay vì dùng hai test khác nhau để xây state tuần tự.

## 10. Chạy song song: `PER_CLASS` làm shared mutable state nguy hiểm hơn

Với cấu hình JUnit Jupiter chạy song song, các test có thể truy cập cùng mutable fixture ở `PER_CLASS`. Nếu hai test cùng gọi `service.reserve(...)` trên một SUT dùng `acceptedCount++`, ta có thể gặp race condition hoặc kết quả không xác định.

Theo thiết lập mặc định của JUnit Jupiter, test class dùng `PER_CLASS` không nhất thiết chạy các test method đồng thời chỉ vì project bật parallel; JUnit có những quy tắc bảo vệ mặc định, và `@Execution(CONCURRENT)` hoặc cấu hình liên quan mới làm mức song song thay đổi. **Không nên dựa vào giả định mọi lượt test đều tuần tự** nếu codebase đã bật extension/custom configuration.

Một ví dụ rủi ro:

~~~java
@TestInstance(TestInstance.Lifecycle.PER_CLASS)
@Execution(ExecutionMode.CONCURRENT)
class ConcurrentSharedStateTest {
    private final java.util.ArrayList<String> events =
        new java.util.ArrayList<>();

    // Nhiều @Test có thể cùng sửa events:
    // unsafe nếu không đồng bộ và không chủ động cô lập.
}
~~~

Đoạn minh họa cần import `org.junit.jupiter.api.parallel.Execution` và `ExecutionMode` nếu dùng thực tế. Không nên giải quyết mọi test bằng `synchronized` hoặc `@ResourceLock` chỉ để cho phép SUT dùng chung; thông thường **fixture riêng mỗi test** là cách đơn giản và đáng tin cậy hơn.

Khi thật sự cần tài nguyên dùng chung ngoài JVM (ví dụ một database thử nghiệm), quản lý quyền truy cập, cleanup và cách ly dữ liệu bằng cơ chế phù hợp. Vòng đời test instance không đồng nghĩa với vòng đời hay tính an toàn của tài nguyên bên ngoài.

## 11. `@ParameterizedTest`, `@RepeatedTest` và `@Nested`

Một “test” không nhất thiết chỉ chạy một lần. JUnit Jupiter có test template:

~~~java
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;

class ReservationIdValidationTest {
    @ParameterizedTest
    @ValueSource(strings = {"R-A", "R-B", "R-C"})
    void reservationIdHopLe(String reservationId) {
        assertTrue(!reservationId.isBlank());
    }
}
~~~

Với lifecycle `PER_METHOD`, mỗi **lượt gọi** của parameterized test có instance mới. Với `PER_CLASS`, các lượt gọi có thể dùng chung test instance và các field mutable. Điều tương tự cần cân nhắc với `@RepeatedTest`: đừng cho rằng mỗi lần lặp tự bắt đầu với field sạch nếu class là `PER_CLASS`.

Với `@Nested`, mỗi nested test class có lifecycle và test instance liên quan theo cơ chế của JUnit. Field thuộc outer class có thể được nested tests truy cập; nếu outer class được giữ lại, mutable state chung có thể ảnh hưởng các nested scenarios. Hãy đặt fixture ở mức scope **thấp nhất** phù hợp, tránh biến outer class thành nơi chứa tất cả mock và state của nhiều ngữ cảnh không liên quan.

**Gợi ý:** nếu cần chạy cùng một bộ dữ liệu nhiều lần để kiểm tra business rule, dùng parameterized test nhưng thiết kế Arrange độc lập cho từng lượt. Nếu cần kiểm tra một state machine nhiều bước, gom các bước thành một kịch bản có thứ tự rõ, thay vì trông chờ vào lần lặp trước.

## 12. Lỗi thường gặp khi kết hợp JUnit và Mockito

| Dấu hiệu | Nguyên nhân có thể gặp | Cách xử lý |
| --- | --- | --- |
| Test pass riêng nhưng fail khi chạy cả class | `PER_CLASS` giữ mutable field hoặc một mock/SUT được tạo một lần. | Tạo fixture mới trong `@BeforeEach`; không dựa vào test trước. |
| Bộ đếm SUT không quay về 0 | SUT được tái dùng giữa các test. | Dùng `PER_METHOD` hoặc `new SUT(...)` ở `@BeforeEach`. |
| `NullPointerException` trong `@BeforeAll` | Dùng field `@Mock` trước khi extension khởi tạo theo vòng đời test. | Đưa việc dựng SUT dùng mock xuống `@BeforeEach`. |
| `Wanted but not invoked` hoặc số lần verify bất ngờ | Dùng nhầm mock, hoặc lịch sử tương tác của mock thủ công còn lưu. | Xác định đúng mock được inject; dùng mock mới theo mỗi test. |
| `UnnecessaryStubbingException` | Stub dùng chung không được một số test sử dụng. | Chỉ stub trong bài test cần điều kiện đó. |
| Captor trả dữ liệu từ kịch bản khác | Captor tự tạo được giữ qua nhiều test. | Tạo captor local hoặc tạo mới mỗi test. |
| `@InjectMocks` không cho SUT sạch như mong đợi | Annotation không phải cơ chế reset mutable state. | Dựng SUT qua constructor trong `@BeforeEach`. |
| Test đôi lúc fail khi chạy parallel | Mutable field/tài nguyên dùng chung bị truy cập đồng thời. | Cô lập fixture, thiết kế thread-safe hoặc hạn chế song song có chủ đích. |
| Test trở nên phụ thuộc thứ tự | Test A thiết lập dữ liệu cho test B. | Chuyển chuỗi hành vi vào một test, hoặc thiết lập lại trạng thái mỗi test. |
| Mockito unit test xanh nhưng DB/API thật lỗi | Các cổng I/O đã được mock, không chạy adapter thật. | Viết integration/contract test riêng cho adapter. |

Cần phân biệt **lifecycle của test instance** với **lifecycle của ứng dụng và tài nguyên bên ngoài**. Ví dụ, framework DI có thể cache application context bất kể test instance mới hay cũ. `@TestInstance` không tự reset database, singleton service hay static field. Với unit test Mockito, cách ly SUT và test doubles tại ranh giới constructor giúp kiểm soát vấn đề dễ hơn.

## 13. Bài tập thực hành

Một `PaymentService` nhận `PaymentGateway` và `PaymentStore`. Service có field `attemptCount` tăng khi gọi `pay(...)`; kết quả trả về gồm status và số lần thử. Test class dùng:

~~~java
@TestInstance(TestInstance.Lifecycle.PER_CLASS)
@ExtendWith(MockitoExtension.class)
class PaymentServiceTest {
    @Mock PaymentGateway gateway;
    @Mock PaymentStore store;

    private PaymentService service;

    @BeforeAll
    void setUpOnce() {
        service = new PaymentService(gateway, store);
    }

    // Hai test độc lập kiểm tra hai phương thức pay.
}
~~~

Ví dụ này **cố ý thiết kế không phù hợp**; các interface và `PaymentService` là các kiểu được nêu trong bài tập, không phải một file Java độc lập hoàn chỉnh.

**Yêu cầu:**

1. Chỉ ra hai rủi ro khi dựng `PaymentService` ở `@BeforeAll`: thời điểm `@Mock` được khởi tạo và `attemptCount` có thể bị chia sẻ.
2. Viết lại class với `@BeforeEach` để mỗi test có `PaymentService` mới.
3. Khi payment thành công, dùng `assertEquals(...)` cho kết quả và `verify(store)` cho thao tác lưu nếu đó là hợp đồng.
4. Khi payment bị từ chối, assert status và xác minh không có thao tác lưu nào nếu yêu cầu cấm tác động đó.
5. Thay một mock bằng fake repository có `Map` mutable. Nêu cách tránh dữ liệu từ test trước rò vào test sau.
6. Giải thích vì sao `@TestMethodOrder` hoặc `Mockito.reset(...)` không phải giải pháp mặc định.

**Khung đáp án cho phần dựng fixture:**

~~~java
@TestInstance(TestInstance.Lifecycle.PER_CLASS)
@ExtendWith(MockitoExtension.class)
class PaymentServiceIndependentTest {
    @Mock PaymentGateway gateway;
    @Mock PaymentStore store;

    private PaymentService service;

    @BeforeEach
    void setUp() {
        service = new PaymentService(gateway, store);
    }

    // Mỗi test tự stub nhánh mình cần, rồi gọi SUT thật.
}
~~~

Đoạn khung giả định các import JUnit/Mockito và các kiểu domain đã được định nghĩa. Với dự án không có nhu cầu `PER_CLASS`, lựa chọn đơn giản hơn là **bỏ `@TestInstance`** để dùng `PER_METHOD` mặc định.

## 14. Checklist trước khi chọn `PER_CLASS`

1. **Lý do thật:** Có cần instance-level `@BeforeAll` hoặc fixture chung đắt đỏ không?
2. **Trạng thái test class:** Có field mutable nào có thể bị test khác thay đổi?
3. **SUT:** Mỗi test có được tạo SUT mới nếu SUT giữ cache/counter/session?
4. **Mocks:** MockitoExtension đã được cấu hình đúng chưa? Có tránh tự tạo và tái dùng mock cùng instance qua nhiều test?
5. **Spies/fakes/captors:** Các đối tượng có state đã được tái tạo hoặc cô lập cho từng test?
6. **Stubbing:** `when(...)` có được đặt trong test thực sự dùng nó, tránh stub thừa?
7. **Fixture hooks:** `@BeforeEach` vẫn chạy mỗi lượt; có đang lạm dụng `@BeforeAll` để dựng object phụ thuộc mock?
8. **Thứ tự:** Các test có pass khi chạy riêng và không đòi test khác chạy trước?
9. **Song song:** Có shared mutable state dễ gây race khi bật parallel hoặc `@Execution(CONCURRENT)`?
10. **Parameterized/repeated/nested:** Có hiểu scope state ở từng lượt test và nested class?
11. **Bằng chứng nghiệp vụ:** Assertion kiểm tra kết quả công khai; verification chỉ bảo vệ tương tác thực sự quan trọng?
12. **Kiểm thử tích hợp:** Có phân biệt state của test instance với database, static singleton, application context và adapter thật?

**Tài liệu tham khảo:** [JUnit Jupiter User Guide — Test Instance Lifecycle](https://docs.junit.org/current/user-guide/#writing-tests-test-instance-lifecycle), [JUnit Jupiter — Parallel Execution](https://docs.junit.org/current/user-guide/#writing-tests-parallel-execution), và [MockitoExtension Javadoc](https://javadoc.io/doc/org.mockito/mockito-junit-jupiter/latest/org.mockito.junit.jupiter/org/mockito/junit/jupiter/MockitoExtension.html). Cách dùng nên được đối chiếu với phiên bản JUnit/Mockito trong dự án.

**Ghi nhớ:** `@TestInstance(PER_METHOD)` tạo test instance mới cho từng lượt test, giúp instance field tách biệt theo mặc định. `PER_CLASS` tái sử dụng test instance và vì vậy **có thể tái sử dụng cả trạng thái mutable**, dù `@BeforeEach` vẫn chạy mỗi test. MockitoExtension không tự reset mọi SUT, fake hay field tùy ý của bạn. Hãy ưu tiên fixture riêng, khởi tạo SUT tường minh trong `@BeforeEach` và chỉ verify những tác động nghiệp vụ cần thiết: đó là nền tảng cho unit test Java dễ đọc, độc lập và ít vỡ khi refactor.

