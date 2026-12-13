# Chọn khởi tạo tường minh hay annotation để bài kiểm thử dễ đọc

Khi viết unit test Java với Mockito, ta thường tạo cùng một cộng tác viên giả theo hai cách: gọi trực tiếp `Mockito.mock(SomePort.class)` trong bài test hoặc khai báo `@Mock SomePort port` để Mockito khởi tạo qua JUnit extension. **Cả hai tạo mock có khả năng stubbing và verification; khác biệt chủ yếu nằm ở cách bộc lộ cấu hình và phạm vi sử dụng trong test.**

Một bài test dễ đọc cần trả lời nhanh ba câu hỏi: **đơn vị nào đang được kiểm thử, phụ thuộc nào được thay thế, và điều kiện nào làm phát sinh hành vi cần xác nhận?** Cách khởi tạo mock nên giúp người đọc tìm được các câu trả lời đó mà không phải lần theo nhiều lớp thiết lập ẩn.

Bài học thuộc chương **Khởi tạo mock** của module thực hành test double và Mockito trên Java/JUnit. Ta sẽ dùng cùng một bài toán đặt chỗ để đối chiếu `mock(...)`, `@Mock` và `@Mock` trên tham số, sau đó chọn cách viết hợp lý theo độ phức tạp của test.

## 1. Tình huống chung: cô lập service khỏi các cộng tác viên

Một `BookingService` giữ chỗ, lưu đơn đặt chỗ rồi gửi thông báo xác nhận. Trong môi trường thật, các cổng có thể truy cập hệ thống tồn kho, cơ sở dữ liệu và dịch vụ thông báo. Khi unit test quy tắc của service, ta cần điều khiển phản hồi của cổng giữ chỗ và quan sát tác động gửi tới các cổng còn lại.

~~~mermaid
flowchart LR
    T["JUnit Jupiter test"] --> S["BookingService<br/>SUT thực"]
    S --> A["SeatAllocator<br/>test double"]
    S --> R["BookingRepository<br/>test double"]
    S --> N["ConfirmationGateway<br/>test double"]
    A -. "production" .-> X["Tồn kho từ hệ thống ngoài"]
    R -. "production" .-> D["Database"]
    N -. "production" .-> E["Email / message broker"]
~~~

**SUT** (*system under test*) là `BookingService`. Ba cổng ở bên phải là **phụ thuộc trực tiếp** của SUT. Dù chúng được khởi tạo bằng tay hay qua annotation, bài test vẫn phải dùng **đúng các mock mà SUT nhận được**.

Định nghĩa các kiểu dùng chung trong ví dụ (Java 17+, sử dụng `record`):

~~~java
// Các kiểu minh họa nằm trong cùng package.
// Mỗi public top-level type trong dự án thật đặt ở file riêng.
interface SeatAllocator {
    boolean hold(String eventId, int seats);
}

interface BookingRepository {
    void save(Booking booking);
}

interface ConfirmationGateway {
    void notifyBooked(String bookingId);
}

record Booking(String id, String eventId, int seats) {}

enum BookingOutcome {
    CONFIRMED,
    UNAVAILABLE
}

final class BookingService {
    private final SeatAllocator allocator;
    private final BookingRepository repository;
    private final ConfirmationGateway confirmation;

    BookingService(SeatAllocator allocator,
                   BookingRepository repository,
                   ConfirmationGateway confirmation) {
        this.allocator = java.util.Objects.requireNonNull(allocator);
        this.repository = java.util.Objects.requireNonNull(repository);
        this.confirmation = java.util.Objects.requireNonNull(confirmation);
    }

    BookingOutcome book(String bookingId, String eventId, int seats) {
        if (seats <= 0) {
            throw new IllegalArgumentException("Số ghế phải dương");
        }

        if (!allocator.hold(eventId, seats)) {
            return BookingOutcome.UNAVAILABLE;
        }

        repository.save(new Booking(bookingId, eventId, seats));
        confirmation.notifyBooked(bookingId);
        return BookingOutcome.CONFIRMED;
    }
}
~~~

Đây là ví dụ cô lập quy tắc đặt chỗ, chưa bao quát các trường hợp production như retry, lỗi gửi thông báo sau khi lưu, idempotency hay transaction. Những hành vi đó cần yêu cầu và kịch bản riêng.

## 2. Cách A: khởi tạo tường minh bằng `Mockito.mock(...)`

Với cách tường minh, mọi mock và SUT được tạo ngay trong bài test. Người đọc có thể thấy quan hệ phụ thuộc mà không mở `@BeforeEach` hoặc tìm annotation ở đầu class.

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import org.junit.jupiter.api.Test;

class BookingServiceExplicitMockTest {

    @Test
    void giuChoThanhCongThiLuuVaGuiThongBao() {
        // Arrange: ba cộng tác viên được thay bằng mock.
        SeatAllocator allocator = mock(SeatAllocator.class);
        BookingRepository repository = mock(BookingRepository.class);
        ConfirmationGateway confirmation =
            mock(ConfirmationGateway.class);

        BookingService service =
            new BookingService(allocator, repository, confirmation);
        when(allocator.hold("event-42", 2)).thenReturn(true);

        // Act: chạy logic thật của SUT.
        BookingOutcome outcome =
            service.book("booking-17", "event-42", 2);

        // Assert: xác nhận kết quả và hai tác động nghiệp vụ.
        assertEquals(BookingOutcome.CONFIRMED, outcome);
        verify(repository).save(
            new Booking("booking-17", "event-42", 2)
        );
        verify(confirmation).notifyBooked("booking-17");
    }
}
~~~

Những điểm hữu ích của cách tường minh:

- **Nhìn thấy mọi đối tượng tại chỗ:** `mock(...)` chỉ rõ kiểu được thay thế, `new BookingService(...)` cho thấy mock được đưa vào đâu.
- **Phạm vi ngắn:** biến mock nằm trong phương thức test; mỗi lần chạy test tạo một bộ mới và không chia sẻ trạng thái với test khác.
- **Không cần `MockitoExtension` để tạo mock:** `Mockito.mock(...)` hoạt động nếu đã có dependency Mockito phù hợp. JUnit Jupiter vẫn cần để chạy `@Test`.
- **Dễ điều chỉnh theo kịch bản:** có thể dùng một fake repository thật sự lưu trạng thái ở test này và mock ở test khác mà không phải sửa các field chung.

Đổi lại, nếu một class có nhiều test cùng dùng ba đến năm phụ thuộc, các dòng tạo mock/khởi tạo SUT sẽ lặp lại. Việc lặp một vài dòng vẫn có thể đáng giá khi nó giúp mỗi test độc lập và tự giải thích.

### Dùng hàm helper khi thật sự lặp lại nhiều

Có thể gom phần khởi tạo SUT thành helper:

~~~java
private BookingService service(
        SeatAllocator allocator,
        BookingRepository repository,
        ConfirmationGateway confirmation) {
    return new BookingService(allocator, repository, confirmation);
}
~~~

Tuy vậy, helper trên chỉ đổi chỗ gọi constructor mà không giảm số dòng đáng kể. Tránh viết một `createService()` ẩn bên trong cả loạt mock và stubbing mặc định nếu người đọc phải mở helper mới biết điều kiện nào đang tác động lên kết quả test.

## 3. Cách B: `@Mock` cùng `MockitoExtension` của JUnit Jupiter

Khi nhiều bài test dùng **cùng tập phụ thuộc**, khai báo mock ở mức field giúp phần thân mỗi test tập trung vào điều kiện và kết quả. Với JUnit Jupiter, `@ExtendWith(MockitoExtension.class)` là cách phổ biến để Mockito khởi tạo các field `@Mock`.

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
class BookingServiceAnnotatedMockTest {

    @Mock SeatAllocator allocator;
    @Mock BookingRepository repository;
    @Mock ConfirmationGateway confirmation;

    private BookingService service;

    @BeforeEach
    void setUp() {
        // MockitoExtension đã khởi tạo field @Mock trước @BeforeEach.
        service = new BookingService(
            allocator, repository, confirmation
        );
    }

    @Test
    void khongDuChoThiKhongLuuVaKhongGuiThongBao() {
        when(allocator.hold("event-42", 3)).thenReturn(false);

        BookingOutcome outcome =
            service.book("booking-18", "event-42", 3);

        assertEquals(BookingOutcome.UNAVAILABLE, outcome);
        verifyNoInteractions(repository, confirmation);
    }

    @Test
    void giuChoThanhCongThiGuiThongBao() {
        when(allocator.hold("event-42", 1)).thenReturn(true);

        BookingOutcome outcome =
            service.book("booking-19", "event-42", 1);

        assertEquals(BookingOutcome.CONFIRMED, outcome);
        verify(repository).save(
            new Booking("booking-19", "event-42", 1)
        );
        verify(confirmation).notifyBooked("booking-19");
    }
}
~~~

Với vòng đời mặc định **`PER_METHOD`** của JUnit Jupiter, mỗi phương thức test có test instance riêng. `MockitoExtension` khởi tạo các mock cho từng lần chạy test, nên các lời gọi/stub từ `giuChoThanhCongThiGuiThongBao` (hoặc test khác) không bị kế thừa một cách vô ý. Trong ví dụ, `@BeforeEach` chỉ dựng SUT; **stubbing đặt trong test nào cần nó**.

Lưu ý rằng tên test được dùng làm ví dụ có thể tự do viết theo quy ước của đội; không có ràng buộc Mockito đối với cách đặt tên phương thức.

### `@Mock` trên field không tự hoạt động

Annotation chỉ đánh dấu vị trí cần tạo mock. Nếu viết:

~~~java
class IncompleteTest {
    @Mock SeatAllocator allocator;

    @Test
    void example() {
        allocator.hold("event-42", 2); // Có thể NullPointerException
    }
}
~~~

mà **không bật extension hoặc cơ chế khởi tạo annotation khác**, `allocator` có thể vẫn là `null`. Đây là lỗi cấu hình thường gặp khi sao chép một test có `@Mock` nhưng bỏ sót `@ExtendWith(MockitoExtension.class)`.

### Không dùng `@BeforeEach` để stub mọi nhánh

Ví dụ sau khó bảo trì:

~~~java
@BeforeEach
void setUp() {
    when(allocator.hold("event-42", 1)).thenReturn(true);
    // Những test kiểm tra input sai hoặc event khác không dùng stub này.
}
~~~

Khi dùng `MockitoExtension` với strict stubbing, một stub không được sử dụng trong test có thể gây `UnnecessaryStubbingException`. Ngay cả khi không có exception, cấu hình ngầm làm test khó đọc. Hãy để `@BeforeEach` dựng fixture ổn định và đặt `when(...)` **sát bài test** thể hiện nhánh tương ứng.

## 4. Cách C: `@Mock` ngay trên tham số phương thức test

MockitoExtension còn hỗ trợ `@Mock` trên tham số do JUnit Jupiter resolve. Cách này phù hợp khi chỉ một test đặc biệt cần các cộng tác viên mock hoặc muốn tránh khai báo field dùng ở một nơi.

~~~java
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.verifyNoInteractions;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class BookingServiceParameterMockTest {

    @Test
    void soGheKhongHopLeThiKhongGoiCongTacVien(
            @Mock SeatAllocator allocator,
            @Mock BookingRepository repository,
            @Mock ConfirmationGateway confirmation) {

        BookingService service =
            new BookingService(allocator, repository, confirmation);

        assertThrows(
            IllegalArgumentException.class,
            () -> service.book("booking-20", "event-42", 0)
        );

        verifyNoInteractions(allocator, repository, confirmation);
    }
}
~~~

Điểm mạnh là **khả năng nhìn thấy phạm vi mock ngay trong chữ ký test**. Tuy nhiên, có ba tham số kèm annotation sẽ làm chữ ký dài; nếu mỗi test đều lặp cùng bộ tham số, field `@Mock` có thể dễ đọc hơn.

**Quan trọng:** `@Mock` trên tham số và `@Mock` trên field là **những đối tượng mock riêng**, kể cả khi có cùng kiểu hoặc tên. Đừng khai báo đồng thời rồi stub mock của field nhưng truyền mock của tham số vào SUT. Khi test thất bại, việc `verify(...)` nhầm đối tượng có thể rất khó phát hiện.

## 5. Còn `@InjectMocks` thì sao?

Mockito có thêm `@InjectMocks` để thử đặt các mock/spy vào đối tượng được đánh dấu thông qua constructor, setter hoặc field tùy trường hợp. Ví dụ:

~~~java
import org.mockito.InjectMocks;
import org.mockito.Mock;

@Mock SeatAllocator allocator;
@Mock BookingRepository repository;
@Mock ConfirmationGateway confirmation;

@InjectMocks BookingService service;
~~~

Đoạn trên minh họa các field **bên trong một test class được khởi tạo bằng MockitoExtension**; không phải các khai báo top-level hợp lệ trong một file Java độc lập.

Nếu constructor phù hợp và Mockito có đủ cộng tác viên, `@InjectMocks` có thể tạo `BookingService` và gán các mock. Nhưng nó không biến `BookingService` thành mock và không cung cấp cơ chế dependency injection hoàn chỉnh như Spring:

- Nếu thiếu một phụ thuộc, cách lựa chọn constructor hoặc injection có thể khiến một giá trị không được cấp đúng; lỗi có thể lộ ra khi chạy SUT.
- Nếu có nhiều mock cùng kiểu, phân giải có thể phức tạp hơn mong muốn, đặc biệt khi rơi vào setter/field injection.
- Người đọc ít thấy rõ constructor nào và phụ thuộc nào tạo nên SUT.

Với các service nghiệp vụ nhỏ và constructor injection rõ ràng, lựa chọn dễ kiểm tra hơn thường là:

~~~java
@Mock SeatAllocator allocator;
@Mock BookingRepository repository;
@Mock ConfirmationGateway confirmation;

private BookingService service;

@BeforeEach
void setUp() {
    service = new BookingService(
        allocator, repository, confirmation
    );
}
~~~

`@InjectMocks` vẫn hữu ích trong codebase có quy ước sử dụng ổn định hoặc cấu trúc khởi tạo phức tạp đã được kiểm soát. **Tiêu chí là sự rõ ràng của bài test**, không phải số dòng ngắn nhất bằng mọi giá.

## 6. So sánh trực tiếp theo khả năng đọc hiểu

| Góc nhìn | `mock(Class)` trong test | Field `@Mock` + `MockitoExtension` | Tham số `@Mock` |
| --- | --- | --- | --- |
| Nơi thấy khai báo phụ thuộc | Ngay trong thân test | Đầu test class | Trong chữ ký phương thức test |
| Nơi thấy tạo SUT | Thường ngay trong test | Có thể ở `@BeforeEach` hoặc test | Ngay trong test |
| Dùng lại cho nhiều test | Phải viết lại hoặc dùng helper | Thuận tiện khi nhiều test dùng cùng bộ cổng | Mỗi test khai báo tham số phù hợp |
| Yêu cầu khởi tạo annotation | Không | Có | Có |
| Khi thêm một test riêng biệt | Dễ thay loại double / mock | Có thể phải thêm field cả class | Dễ cô lập phạm vi test |
| Nguy cơ khó đọc | Lặp nhiều dòng setup | Cấu hình ẩn trong field/`@BeforeEach` | Chữ ký dài, trùng mock field |
| Nhận biết mock được truyền vào SUT | Rõ nhất nếu viết constructor tại chỗ | Rõ nếu constructor ở `@BeforeEach` | Rõ nếu constructor ở thân test |

Về khả năng mocking, cả ba cách đều hỗ trợ `when`, matcher, `verify`, `ArgumentCaptor`, spy/fake kết hợp ở các vị trí khác nhau. **Annotation không làm mock mạnh hơn và `mock(...)` không làm mock thật hơn**.

Một ví dụ định hướng:

- **Một hoặc hai test độc lập, mỗi test dùng bộ double khác nhau:** tạo tường minh ngay trong phương thức.
- **Nhiều test cùng một service và cùng bộ dependency:** field `@Mock`, constructor SUT tại `@BeforeEach` là lựa chọn hợp lý.
- **Một bài test với mock chỉ phục vụ trường hợp đặc biệt:** tham số `@Mock` nếu chữ ký không quá dài.
- **Service có thể dùng đối tượng thật thuần hoặc fake trong bộ nhớ:** đừng biến tất cả thành `@Mock`; dùng double đúng với mục tiêu chứng minh hành vi.

## 7. Vòng đời và quản lý trạng thái mock

Dù chọn cách khởi tạo nào, nguyên tắc là **mỗi kịch bản test phải có trạng thái stub và lịch sử tương tác độc lập**.

### Khởi tạo thủ công annotation khi không dùng extension

Nếu môi trường không sử dụng `MockitoExtension`, có thể tự khởi tạo các field `@Mock`:

~~~java
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.mockito.Mock;
import org.mockito.MockitoAnnotations;

class ManualAnnotationLifecycleTest {
    @Mock SeatAllocator allocator;

    private AutoCloseable openMocksHandle;

    @BeforeEach
    void initMocks() {
        openMocksHandle = MockitoAnnotations.openMocks(this);
    }

    @AfterEach
    void releaseMocks() throws Exception {
        openMocksHandle.close();
    }
}
~~~

`openMocks(this)` trả về một `AutoCloseable` để đóng sau bài test; một số mock maker/extension cần bước dọn dẹp tài nguyên. Khi đã dùng `MockitoExtension`, **không cần** gọi thêm `openMocks(this)` cho cùng các field.

### Không chia sẻ hoặc reset mock để tránh tạo mới

Đặt mock vào static field và dùng xuyên các test có thể khiến lịch sử verify hoặc stubbing của bài này tác động bài khác. `Mockito.reset(mock)` có tồn tại, nhưng nếu dùng nó liên tục chỉ để tách các test, giải pháp thường dễ hiểu hơn là tạo mock mới cho từng bài test.

Với JUnit Jupiter mặc định, field `@Mock` trong test instance riêng hoặc mock local trong test đều thuận tiện. Nếu dự án đổi sang `@TestInstance(PER_CLASS)`, chạy song song hay dùng fixture nâng cao, cần hiểu vòng đời extension và tránh chia sẻ đối tượng có trạng thái ngoài phạm vi chủ định.

### Sự khác biệt nhỏ nhưng đáng biết về strict stubbing

`MockitoExtension` thường dùng **strict stubbing**, giúp phát hiện stub không được sử dụng hoặc stub sai tình huống. Khi chỉ dùng `Mockito.mock(...)` mà không có MockitoExtension/MockitoSession quản lý, ta không nhất thiết có cùng các kiểm tra nghiêm ngặt ở cuối mỗi test. **Đây là khác biệt về môi trường quản lý test**, không phải mock tạo bằng tay có ngữ nghĩa `when`/`verify` khác.

Không vội thêm `lenient()` chỉ để làm im `UnnecessaryStubbingException`. Hãy kiểm tra stub có thật sự được dùng hay không, rồi đưa nó vào đúng test đang cần.

## 8. Các lỗi khiến bài test khó đọc hoặc dễ vỡ

### (1) Stub một mock nhưng truyền một mock khác vào SUT

~~~java
@Mock SeatAllocator allocator; // do MockitoExtension tạo

@Test
void example() {
    SeatAllocator localAllocator = Mockito.mock(SeatAllocator.class);
    BookingService service =
        new BookingService(localAllocator, repository, confirmation);

    // Sai đối tượng: SUT nhận localAllocator.
    Mockito.when(allocator.hold("event-42", 1)).thenReturn(true);
}
~~~

Đây là ví dụ **cố ý sai** để minh họa. Vì service nhận `localAllocator`, stub trên field `allocator` không tác động đến service. Với `boolean`, mock chưa stub thường trả `false` nên test có thể chạy vào nhánh `UNAVAILABLE` mà không rõ lý do. Chỉ tạo mock một lần cho mỗi vai trò trong mỗi bài test, hoặc phân biệt rõ khi có lý do dùng nhiều mock cùng kiểu.

### (2) Dùng `@InjectMocks` để che cấu trúc phụ thuộc

Nếu một test chỉ đọc thấy `@InjectMocks BookingService service` nhưng phải lần theo constructor và nhiều annotation mới hiểu service được xây bằng gì, có thể chuyển sang `new BookingService(allocator, repository, confirmation)`. Một vài dòng khởi tạo rõ ràng thường có ích trong review.

### (3) Mock mọi lớp, kể cả dữ liệu và thuật toán thuần

Không cần `mock(Booking.class)` nếu `Booking` là record dữ liệu đơn giản. Dùng `new Booking(...)` giúp test so sánh giá trị ổn định; tránh stub từng getter hoặc verify các method của value object.

### (4) Đặt toàn bộ `when(...)` vào setup chung

Các test chạy nhánh lỗi đầu vào có thể không chạm tới cộng tác viên nào. Stub thừa vừa gây cảnh báo strictness vừa khiến test khó nhìn ra dữ liệu điều khiển nhánh. Hãy để stubbing ở thân test có nhu cầu cụ thể.

### (5) Xác minh quá nhiều tương tác

Những kiểm tra như số lần đọc dữ liệu nội bộ hoặc thứ tự từng lời gọi thường làm test gãy khi refactor. Ưu tiên kết quả công khai, sau đó chỉ `verify` những tác động là yêu cầu: ví dụ “đặt chỗ thành công thì lưu và gửi xác nhận”, “không đủ ghế thì không lưu”.

### (6) Giấu mọi thứ trong helper toàn cục

Một helper khởi tạo hàng loạt mock rồi ngầm stub mặc định có thể làm test ngắn hơn nhưng khó lý giải thất bại. Nếu sử dụng fixture, ưu tiên tên có ý nghĩa và phân biệt rõ thao tác “tạo đối tượng” với thao tác “chuẩn bị tình huống”.

## 9. Quy trình chọn cách khởi tạo cho một test mới

Trước khi viết annotation hoặc `mock(...)`, hãy tự hỏi:

1. **Test này cần thay những cổng nào?** Chỉ mock các phụ thuộc có tác động ngoài hoặc những tương tác cần kiểm soát; giữ dữ liệu/logic thuần khi thích hợp.
2. **Cộng tác viên được dùng trong bao nhiêu bài test?** Nếu chỉ một vài test với bộ phụ thuộc khác nhau, khởi tạo local dễ hiểu. Nếu nhiều test dùng cùng bộ, `@Mock` field giảm lặp.
3. **Người đọc thấy SUT được dựng ở đâu?** Với constructor injection, cho thấy `new Service(...)` trực tiếp hoặc trong `@BeforeEach` dễ lần theo hơn.
4. **Ai quản lý vòng đời mock?** `Mockito.mock(...)` tạo trực tiếp; `@Mock` cần MockitoExtension hoặc `openMocks(...)`/cơ chế tương ứng.
5. **Mỗi test tự nêu kịch bản chưa?** Đưa `when(...)` vào test tương ứng; giữ `@BeforeEach` cho thiết lập chung ổn định.
6. **Kiểm chứng có vừa đủ chưa?** Assert kết quả trả về và verify đúng tác động nghiệp vụ; tránh gắn test với chi tiết triển khai.

### Bài tập thực hành

Giả sử `ReportService` nhận ba phụ thuộc: `Clock`, `ReportRepository` và `ReportPublisher`. `Clock` có thể dùng `Clock.fixed(...)` là đối tượng thật, repository cần fake trong bộ nhớ cho một nhóm test, publisher cần mock để xác minh chỉ publish khi lưu thành công.

Hãy quyết định cách viết cho ba trường hợp:

- **Kịch bản A:** Một test duy nhất chứng minh “báo cáo rỗng thì không publish”.
- **Kịch bản B:** Một class có mười test đều dùng cùng mock publisher và cùng fake repository.
- **Kịch bản C:** Một test kiểm tra trường hợp riêng, cần mock một cổng dự phòng mà các test khác không dùng.

**Gợi ý đáp án:** A có thể dùng local `Mockito.mock(ReportPublisher.class)` để thấy rõ phụ thuộc bị cô lập. B thích hợp để khai báo field `@Mock` cho publisher, tạo fake và SUT theo quy ước setup của test class, nhưng vẫn để từng test định nghĩa phản hồi riêng. C có thể dùng local mock hoặc tham số `@Mock` của test đó. Trong cả ba, không cần mock `Clock.fixed(...)`; chất lượng test được đánh giá bằng hành vi và khả năng đọc hiểu, không phải số annotation.

## 10. Checklist trước khi gửi code review

| Câu hỏi | Dấu hiệu đạt |
| --- | --- |
| SUT có được chỉ ra rõ? | `new BookingService(...)` hoặc setup đơn giản, dễ tìm. |
| Mock có đúng vai trò? | Các cổng I/O được cô lập, value object giữ thật. |
| Phạm vi mock có rõ? | Local, field hoặc parameter được chọn có lý do. |
| Annotation đã được khởi tạo? | Có `MockitoExtension` hoặc cơ chế tương ứng. |
| Stubbing có gắn với bài test? | `when(...)` chỉ phục vụ nhánh đang kiểm tra. |
| Có dùng đúng cùng mock để stub và inject? | Không tạo nhầm hai mock cho một phụ thuộc. |
| Assertion và verification có nói lên hành vi? | Kiểm tra đầu ra và tác động nghiệp vụ cần thiết. |
| Test chịu được refactor nội bộ? | Không verify các lời gọi trung gian không phải hợp đồng. |

**Ghi nhớ:** `Mockito.mock(...)` và `@Mock` tạo cùng loại công cụ thay thế cộng tác viên, nhưng phân bố mã khác nhau. **Khởi tạo tường minh** thuận tiện cho test nhỏ, độc lập và cần thấy ngay toàn bộ setup; **annotation** thuận tiện cho nhiều test chia sẻ cấu trúc phụ thuộc khi extension được cấu hình đúng. Hãy chọn hình thức giúp người đọc nhận ra *điều kiện → hành vi → bằng chứng kiểm thử* rõ ràng nhất, đồng thời giữ các test ít phụ thuộc vào chi tiết triển khai để có thể refactor an toàn.

