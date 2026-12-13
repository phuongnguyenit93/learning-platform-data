# Thay mock có trạng thái phức tạp bằng fake nhỏ

## Mục tiêu học tập

Trong unit test Java, Mockito rất phù hợp để **cô lập dependency** và quan sát tương tác: `when(repository.find(...)).thenReturn(...)`, `verify(publisher).publish(...)` hoặc `ArgumentCaptor` để kiểm tra dữ liệu gửi ra ngoài. Tuy nhiên, khi một kịch bản nghiệp vụ cần **nhiều lời gọi liên tiếp có trạng thái**, test đôi khi biến một Mockito mock thành một kho dữ liệu thu nhỏ bằng `thenAnswer`, `doAnswer`, `Map`, bộ đếm và nhiều quy tắc phản hồi theo thứ tự. Lúc đó, cấu hình mock có thể dài và khó hiểu hơn chính logic cần kiểm thử.

Trong chương **Tái cấu trúc và bảo trì** của module thực hành test double, Mockito, stubbing, argument matcher và verification, bài này giúp bạn:

- Nhận diện dấu hiệu **mock có trạng thái phức tạp**: `Answer` cập nhật dữ liệu, chuỗi `thenReturn`, bộ đếm invocation, `reset` và fixture dùng chung.
- Phân biệt **stub**, **mock**, **fake** và **spy** theo vai trò, không chỉ theo tên thư viện được sử dụng.
- Thiết kế một **fake in-memory nhỏ** thực hiện cùng interface với dependency thật, chỉ giữ những quy tắc cần cho unit test.
- Chuyển từ `when(...).thenAnswer(...)` và `doAnswer(...)` sang fake bằng `Map`, trong khi vẫn dùng Mockito mock cho side effect khác.
- Kiểm thử các luồng **lần đầu, lặp yêu cầu, dữ liệu xung đột, yêu cầu độc lập, input sai và lỗi downstream**.
- Viết test JUnit 5 dùng **SUT thật** và kết hợp assertion trạng thái với `verify(...)` có ý nghĩa.
- Tránh làm fake trở thành **một bản sao database hoặc SDK** với query, transaction, lock và hành vi không cần thiết.
- Nhìn rõ giới hạn của fake: nó **không chứng minh transaction, concurrency, persistence sau restart hoặc hệ thống ngoài**.
- Sử dụng mutation và review checklist để bảo vệ nghiệp vụ mà không tạo test dễ vỡ khi refactor.

Ví dụ dùng **Java 17+, JUnit Jupiter 5 và Mockito**; `record` được dùng làm dữ liệu immutable. Hợp đồng lưu trữ được định nghĩa rõ để mọi ví dụ có thể đọc độc lập trong cùng bài.

## 1. Khi nào Mockito mock bắt đầu “ôm quá nhiều trạng thái”?

Một mock đơn giản chỉ cần trả kết quả cố định cho một lời gọi:

```java
when(repository.findByRequestId("REQ-7"))
    .thenReturn(Optional.empty());
```

Nó hữu ích nếu SUT chỉ đọc một lần và trả kết quả. Nhưng trong một kịch bản thực tế, SUT có thể:

1. Tra xem request đã từng được xử lý chưa.
2. Ghi một bản ghi mới nếu request chưa có.
3. Tra lại cùng request khi caller retry.
4. Từ chối retry với payload khác.
5. Bảo đảm side effect không bị lặp.

Để mô phỏng những bước đó, người viết test có thể thiết lập:

- `when(find(...)).thenAnswer(...)` đọc `Map` trong test.
- `doAnswer(...).when(repository).insert(...)` ghi vào `Map`.
- Một bộ đếm để phân biệt lần gọi đầu và lần gọi sau.
- Một danh sách ghi lại các payload đã insert.
- Nhiều `verify(..., times(n))` hoặc `InOrder` để đo chuỗi thao tác.
- `reset(repository)` giữa các giai đoạn rồi stub lại dựa trên state cũ.

Không phải `thenAnswer` luôn xấu. Vấn đề xuất hiện khi **test đang tự triển khai một kho trạng thái bằng cú pháp Mockito**, thay vì có một đối tượng fake nhỏ với hành vi dễ đọc.

### Các dấu hiệu trong code review

| Dấu hiệu | Rủi ro | Câu hỏi nên hỏi |
|---|---|---|
| Nhiều `Answer` đọc/ghi chung một `Map` | Quy tắc lưu trữ nằm rải trong fixture | Có thể gom vào `InMemoryRepository` không? |
| `AtomicInteger` chỉ để đo thứ tự phản hồi | Test gắn với số lần gọi nội bộ | Trạng thái nghiệp vụ cuối cùng mới là điều cần bảo vệ? |
| `thenReturn(empty, existing, existing)` | Test giả định đúng số lần đọc | Nếu SUT đọc thêm để kiểm tra lại thì test có vỡ không? |
| `reset(mock)` giữa cùng một kịch bản | Mất lịch sử interaction và có thể che lỗi | Có đang dùng reset để mô phỏng thay đổi state? |
| `verifyNoMoreInteractions` cho mọi dependency | Test dễ thất bại khi thêm metrics/cache | Tương tác nào thật sự thuộc hợp đồng? |
| Fixture test chứa logic duplicate/insert | Một implementation ẩn, khó kiểm tra | Có nên tạo fake explicit với contract rõ? |
| Test thay `Map` global qua nhiều `@Test` | Kết quả phụ thuộc thứ tự test | Fake mới trong từng test có giải quyết được không? |

**Mục tiêu refactor:** chuyển phần “dependency giữ trạng thái” thành một fake có tên và hợp đồng rõ ràng, để test tập trung vào **hành vi nghiệp vụ của SUT**.

## 2. Chọn test double theo câu hỏi cần trả lời

| Loại | Hành vi | Phù hợp nhất khi |
|---|---|---|
| **Stub** | Trả kết quả đã sắp sẵn | Chỉ cần một hoặc vài câu trả lời độc lập |
| **Mock** | Có thể stub và ghi nhận lời gọi để `verify` | Hợp đồng quan trọng là **đã gọi port nào, với dữ liệu gì** |
| **Fake** | Một implementation đơn giản nhưng có hành vi/trạng thái thật | Cần test chuỗi **ghi → đọc → retry → đổi trạng thái** |
| **Spy** | Quan sát/can thiệp vào một object có method thật | Có lý do rõ để giữ call-through; hiểu rủi ro method thật chạy |

Đây là các **vai trò trong kiểm thử**, không phải phân loại tuyệt đối theo công cụ. Một Mockito mock dùng `doAnswer` để giữ `Map` thực chất đã được làm cho **có hành vi kiểu fake**; việc di chuyển hành vi ấy sang một class nhỏ không phải thay mục tiêu test, mà là làm rõ cấu trúc.

**Nguyên tắc thực dụng:** mock những gì muốn **quan sát lời gọi**, fake những gì cần **quan sát trạng thái**. Có thể kết hợp cả hai trong **cùng một test**.

## 3. Hợp đồng mẫu: giữ chỗ theo request ID và tránh xử lý trùng

Ta xét một nghiệp vụ giữ chỗ cho sự kiện. Caller có thể gửi lại cùng request nếu mạng timeout; service phải xử lý **lặp an toàn**:

- Request mới với `requestId` hợp lệ sẽ tạo đúng một `SeatHold`.
- Request ID đã có với **cùng event và số ghế** trả bản ghi hiện có, không cấp phát/không publish lần nữa.
- Cùng request ID nhưng **payload khác** phải bị từ chối.
- Hai request ID khác nhau có thể tạo hai bản ghi khác nhau.
- Input không hợp lệ phải bị từ chối **trước khi chạm dependency**.

### Dữ liệu và các port

```java
import java.util.Optional;

record SeatHold(
    String requestId,
    String eventId,
    int seats
) {}

interface HoldRepository {
    Optional<SeatHold> findByRequestId(String requestId);

    // Hợp đồng: thêm mới, không được ghi đè một requestId đã tồn tại.
    void insert(SeatHold hold);
}

interface InventoryPort {
    // Tương tác với hệ thống cấp phát ghế bên ngoài.
    void allocate(String eventId, int seats);
}

interface HoldPublisher {
    // Công bố một bản ghi giữ chỗ đã tạo.
    void published(SeatHold hold);
}
```

Hợp đồng `insert` **khác** `save` kiểu upsert: insert cho cùng request ID đã tồn tại phải bị từ chối. Ta quyết định điều này **trước khi tạo fake**, để fake không tự phát minh semantics riêng.

Các port là ranh giới dependency; unit test không cần biết database sử dụng JPA, JDBC, Redis hay SDK nào.

### SUT thật

```java
import java.util.Optional;
import java.util.Objects;

final class SeatHoldService {
    private final HoldRepository repository;
    private final InventoryPort inventory;
    private final HoldPublisher publisher;

    SeatHoldService(
            HoldRepository repository,
            InventoryPort inventory,
            HoldPublisher publisher) {
        this.repository = Objects.requireNonNull(repository);
        this.inventory = Objects.requireNonNull(inventory);
        this.publisher = Objects.requireNonNull(publisher);
    }

    SeatHold placeHold(
            String requestId,
            String eventId,
            int seats) {
        if (requestId == null
                || !requestId.matches("[A-Z0-9-]+")
                || eventId == null
                || eventId.isBlank()
                || seats <= 0) {
            throw new IllegalArgumentException("Invalid hold request");
        }

        Optional<SeatHold> previous =
            repository.findByRequestId(requestId);

        if (previous.isPresent()) {
            SeatHold existing = previous.get();

            if (!existing.eventId().equals(eventId)
                    || existing.seats() != seats) {
                throw new IllegalArgumentException(
                    "Request ID conflicts with existing hold"
                );
            }

            // Retry cùng payload: không side effect lần thứ hai.
            return existing;
        }

        inventory.allocate(eventId, seats);

        SeatHold created =
            new SeatHold(requestId, eventId, seats);
        repository.insert(created);
        publisher.published(created);

        return created;
    }
}
```

**Lưu ý quan trọng về phạm vi ví dụ:** SUT trên có logic idempotency trong luồng **tuần tự** và không thiết lập transaction phân tán. Hai request đồng thời vẫn có thể cùng thấy `Optional.empty()` trước khi một request insert; việc cấp phát và publish có thể gặp vấn đề khi I/O lỗi. Ta sẽ phân biệt rõ giới hạn đó ở các mục sau, thay vì coi fake là lời bảo đảm atomicity.

## 4. Cách cũ: biến Mockito mock thành repository có trạng thái

Một bài test có thể xây cả trạng thái giả trực tiếp bằng `Answer`:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.Mockito.doAnswer;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import java.util.HashMap;
import java.util.Map;
import java.util.Optional;
import org.junit.jupiter.api.Test;

class StatefulMockitoRepositoryTest {
    @Test
    void replayReturnsPreviouslyInsertedHold() {
        Map<String, SeatHold> state = new HashMap<>();

        HoldRepository repository = mock(HoldRepository.class);
        InventoryPort inventory = mock(InventoryPort.class);
        HoldPublisher publisher = mock(HoldPublisher.class);

        // Trả lời mỗi lần đọc dựa trên Map hiện tại.
        when(repository.findByRequestId(anyString()))
            .thenAnswer(call -> Optional.ofNullable(
                state.get(call.getArgument(0, String.class))
            ));

        // Mỗi lần insert sẽ thay đổi Map của test.
        doAnswer(call -> {
            SeatHold hold = call.getArgument(0, SeatHold.class);
            SeatHold previous =
                state.putIfAbsent(hold.requestId(), hold);

            if (previous != null) {
                throw new IllegalStateException(
                    "Duplicate request ID"
                );
            }
            return null; // Method insert(...) là void.
        }).when(repository).insert(any(SeatHold.class));

        SeatHoldService service =
            new SeatHoldService(repository, inventory, publisher);

        SeatHold first =
            service.placeHold("REQ-7", "EVENT-A", 2);
        SeatHold replay =
            service.placeHold("REQ-7", "EVENT-A", 2);

        assertEquals(first, replay);
        assertEquals(1, state.size());
        verify(repository).insert(first);
        verify(inventory).allocate("EVENT-A", 2);
        verify(publisher).published(first);
    }
}
```

Test này **có thể hoàn toàn đúng** và kiểm thử được kịch bản. Nhưng hãy xem phần **Arrange**:

- Một `Map` phải tồn tại trong test.
- `thenAnswer` phải biết cách đọc khóa từ `InvocationOnMock`.
- `doAnswer` phải biết cách lấy `SeatHold`, kiểm tra duplicate, ghi `Map` và trả `null` vì method `void`.
- Logic lưu trữ bị trộn với stubbing và verification của Mockito.
- Nếu thêm nhiều test tương tự, mỗi test có nguy cơ **chép lại hoặc chỉnh khác quy tắc của repository**.

Lúc này, test không còn chỉ mô tả “Given một repository đang rỗng”. Nó đang **lập trình một repository nhỏ bên trong câu lệnh Mockito**.

### Khi nào vẫn giữ `Answer`?

`thenAnswer` hoặc `doAnswer` vẫn phù hợp nếu hành vi giả chỉ là một dòng tính toán, một callback hoặc một phản hồi dựa trên đối số **không cần duy trì trạng thái phức tạp**. Không bắt buộc tạo fake cho mọi phép biến đổi nhỏ.

Refactor thành fake trở nên có ích khi **hành vi có tên, có state và được nhiều kịch bản sử dụng**.

## 5. Bẫy của stubbing theo thứ tự: không giống lưu trạng thái

Một cách khác dễ gây hiểu lầm:

```java
when(repository.findByRequestId("REQ-7"))
    .thenReturn(
        Optional.empty(),
        Optional.of(new SeatHold("REQ-7", "EVENT-A", 2))
    );
```

Ý định là “lần đầu chưa có, lần thứ hai đã có”. Nhưng đây là một **kịch bản trả lời theo số lần gọi**, không phải repository có state thật.

Nếu SUT refactor để đọc hai lần nhằm xác minh consistency, câu trả lời thứ hai bị tiêu thụ **trước khi insert**, khiến test phản ánh một thế giới sai. Ngược lại, nếu SUT bỏ một lần đọc, test có thể nhận sai câu trả lời ở bước sau.

**Khác biệt cốt lõi:**

- Chuỗi `thenReturn(a, b)` dựa trên **số lần gọi**.
- Fake dựa trên **những gì đã được insert**.
- Nếu mục tiêu test là “ghi rồi đọc lại cùng request”, state fake thể hiện điều ấy trực tiếp hơn thứ tự stubbing.

Không phải mọi chuỗi `thenReturn` đều sai: khi bạn đang test một **hợp đồng retry với phản hồi thay đổi theo lần gọi**, stubbing tuần tự có thể rất phù hợp. Chỉ đừng dùng nó như thay thế mơ hồ cho persistence state.

## 6. Fake nhỏ: implementation in-memory đúng một hợp đồng

Ta trích behavior về lưu trữ thành một class test-only:

```java
import java.util.HashMap;
import java.util.Map;
import java.util.Objects;
import java.util.Optional;

final class InMemoryHoldRepository implements HoldRepository {
    private final Map<String, SeatHold> holds = new HashMap<>();
    private int successfulInserts;

    @Override
    public Optional<SeatHold> findByRequestId(String requestId) {
        return Optional.ofNullable(holds.get(requestId));
    }

    @Override
    public void insert(SeatHold hold) {
        Objects.requireNonNull(hold, "hold");

        if (holds.containsKey(hold.requestId())) {
            throw new IllegalStateException(
                "Duplicate request ID"
            );
        }

        holds.put(hold.requestId(), hold);
        successfulInserts++;
    }

    // Những phép quan sát test-only; không phải API production.
    int size() {
        return holds.size();
    }

    int successfulInsertCount() {
        return successfulInserts;
    }
}
```

**Đây là một fake, không phải Mockito mock:**

- Nó **thực thi** `findByRequestId` bằng `Map`.
- Nó **thực thi** `insert` và thay đổi state thật trong RAM.
- Nó giữ ràng buộc **không ghi đè** theo hợp đồng đã nêu.
- Nó không cần `when`, `doAnswer`, `reset` hoặc `verify` để thể hiện việc ghi rồi đọc.
- `SeatHold` là Java `record` immutable, nên trả lại cùng bản ghi không làm lộ một entity mutable phức tạp.

Fake chỉ có hai thao tác thuộc port, một `Map` và một counter test-only. Không có SQL parser, transaction manager, background worker, retry engine hay HTTP client.

### Vì sao counter được đặt trong fake?

Counter là **phép quan sát nhẹ** để thấy số lần insert thành công, có ích nếu hợp đồng là “không tạo bản ghi lần hai”. Tuy nhiên, không nên thêm hàng chục counter như `findCount`, `insertAttemptCount`, `hashCount`, `cacheHitCount` chỉ để bắt chước mọi call của SUT.

Khi `size()==1` và dữ liệu đúng đã đủ làm bằng chứng, có thể bỏ `successfulInsertCount()` để fake nhỏ hơn nữa.

## 7. Đổi test sang fake: Arrange ngắn hơn, mục tiêu rõ hơn

Ví dụ JUnit 5 + MockitoExtension dùng fake cho repository và mock cho side effects:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class SeatHoldServiceWithFakeTest {
    @Mock InventoryPort inventory;
    @Mock HoldPublisher publisher;

    private InMemoryHoldRepository repository;
    private SeatHoldService service;

    @BeforeEach
    void setUp() {
        // Một fake MỚI cho MỖI test.
        repository = new InMemoryHoldRepository();
        service = new SeatHoldService(
            repository, inventory, publisher
        );
    }

    @Test
    void firstSubmissionAndReplayKeepOneHold() {
        SeatHold first =
            service.placeHold("REQ-7", "EVENT-A", 2);
        SeatHold replay =
            service.placeHold("REQ-7", "EVENT-A", 2);

        SeatHold expected =
            new SeatHold("REQ-7", "EVENT-A", 2);

        assertEquals(expected, first);
        assertEquals(first, replay);
        assertEquals(
            java.util.Optional.of(expected),
            repository.findByRequestId("REQ-7")
        );
        assertEquals(1, repository.size());
        assertEquals(1, repository.successfulInsertCount());

        // Tương tác bên ngoài chỉ xảy ra đúng một lần.
        verify(inventory, times(1)).allocate("EVENT-A", 2);
        verify(publisher, times(1)).published(expected);
    }
}
```

Test có ba lớp bằng chứng:

1. **Đầu ra nghiệp vụ:** hai lời gọi trả cùng bản ghi hợp lệ.
2. **Trạng thái fake:** repository còn một bản ghi sau replay.
3. **Side effect qua mock:** inventory và publisher mỗi bên nhận đúng một lần gọi theo hợp đồng.

Trong test này, chúng ta **không verify repository.findByRequestId được gọi bao nhiêu lần**. Một refactor đọc lại để kiểm tra nội bộ không nên làm test thất bại nếu hành vi nghiệp vụ vẫn giữ nguyên.

Không nhất thiết phải viết `verifyNoMoreInteractions(inventory, publisher)` sau mỗi test. Chỉ bổ sung nếu hợp đồng thực sự cấm **mọi** tương tác khác, không phải chỉ cấm lặp thao tác cấp phát/publish.

## 8. Test cùng key nhưng payload khác: bảo vệ xung đột

Thêm phương thức sau vào `SeatHoldServiceWithFakeTest` đã khai báo ở mục 7:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;

import org.junit.jupiter.api.Test;

@Test
void sameRequestIdWithDifferentPayloadIsRejected() {
    SeatHold existing =
        service.placeHold("REQ-7", "EVENT-A", 2);

    IllegalArgumentException error = assertThrows(
        IllegalArgumentException.class,
        () -> service.placeHold("REQ-7", "EVENT-B", 2)
    );

    assertEquals(
        "Request ID conflicts with existing hold",
        error.getMessage()
    );
    assertEquals(1, repository.size());
    assertEquals(1, repository.successfulInsertCount());
    assertEquals(
        java.util.Optional.of(existing),
        repository.findByRequestId("REQ-7")
    );

    // Side effect ở request đầu hợp lệ, không có lần hai.
    verify(inventory, times(1)).allocate("EVENT-A", 2);
    verify(publisher, times(1)).published(existing);
}
```

Trong thực tế có thể thêm test cùng key nhưng **số ghế khác**. Quan trọng là test kiểm tra **nội dung hợp đồng idempotency**, không cần mô phỏng database transaction thật.

Nếu SUT bỏ logic kiểm tra payload, test sẽ không còn ném exception và có thể trả bản ghi cũ sai mục đích. Assertion trên exception phát hiện lỗi đó.

## 9. Test hai request ID độc lập: fake ghi hai bản ghi

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;

import org.junit.jupiter.api.Test;

// Thêm vào SeatHoldServiceWithFakeTest.
@Test
void differentRequestsCreateTwoIndependentHolds() {
    SeatHold first =
        service.placeHold("REQ-7", "EVENT-A", 2);
    SeatHold second =
        service.placeHold("REQ-8", "EVENT-A", 2);

    assertEquals(2, repository.size());
    assertEquals(2, repository.successfulInsertCount());
    assertEquals(
        java.util.Optional.of(first),
        repository.findByRequestId("REQ-7")
    );
    assertEquals(
        java.util.Optional.of(second),
        repository.findByRequestId("REQ-8")
    );

    verify(inventory, times(2)).allocate("EVENT-A", 2);
    verify(publisher).published(first);
    verify(publisher).published(second);
}
```

**Lưu ý về phép verification:** ở kịch bản này có **hai request độc lập**, do đó service thực hiện `inventory.allocate("EVENT-A", 2)` **hai lần**. Mockito `verify(inventory).allocate("EVENT-A", 2)` mặc định tương đương `times(1)` và sẽ FAIL với SUT đúng. Dùng `verify(inventory, times(2))` như trong test, vì số lượt cấp phát là một phần hợp đồng của hai request độc lập. Với publisher, hai lời gọi có **payload khác nhau** theo request ID, nên `verify(publisher).published(first)` và `verify(publisher).published(second)` mỗi lời đếm một lần.

Ví dụ này nhắc rằng bản thân test cũng có thể sai do giả định về số lượt tương tác; đừng thêm `times(n)` theo thói quen mà không dựa trên yêu cầu.

## 10. Test input sai: không tạo trạng thái và không phát side effect

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.verifyNoInteractions;

import org.junit.jupiter.api.Test;

// Thêm vào SeatHoldServiceWithFakeTest.
@Test
void invalidRequestNeverAllocatesOrPublishes() {
    assertThrows(
        IllegalArgumentException.class,
        () -> service.placeHold(" ", "EVENT-A", 2)
    );

    assertEquals(0, repository.size());
    assertEquals(0, repository.successfulInsertCount());
    verifyNoInteractions(inventory, publisher);
}
```

Khi input sai, test không cần stub repository hay side-effect mocks. `SeatHoldService` từ chối request trước khi chạm bất kỳ dependency nào.

Nếu logic validation bị bỏ, service có thể ghi vào fake và gọi mock; test FAIL vì không còn exception đúng hoặc các assertion state/interaction không đạt.

## 11. Một lỗi dễ bỏ sót: giá trị mặc định của mock có thể tạo thành công giả

Giả sử không dùng fake mà chỉ tạo một Mockito mock repository:

```java
HoldRepository repository = mock(HoldRepository.class);

SeatHoldService service = new SeatHoldService(
    repository, inventory, publisher
);

service.placeHold("REQ-7", "EVENT-A", 2);
service.placeHold("REQ-7", "EVENT-A", 2);
```

Nếu không stub `findByRequestId(...)`, Mockito có thể trả giá trị mặc định phù hợp với `Optional`, thường là `Optional.empty()` trong cấu hình hiện đại. Lúc đó **hai lần gọi đều có thể đi theo nhánh request mới**, dẫn đến allocate/publish trùng.

Fake hoạt động khác: sau `insert`, lần `findByRequestId("REQ-7")` tiếp theo **thực sự thấy bản ghi**. Vì vậy, fake phù hợp hơn cho test mô tả **state progression**.

**Dù vậy, fake không tự chứng minh SUT đúng nếu test chỉ assert fake có một phần tử nhưng không kiểm tra side effect.** Luôn xác định điều gì là hợp đồng cần bảo vệ.

## 12. Test trực tiếp hợp đồng fake: tránh fake “nói dối”

Nếu fake được dùng trong nhiều unit test, bản thân nó nên có vài bài test **rất nhỏ** để đảm bảo đúng semantics của port.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.Optional;
import org.junit.jupiter.api.Test;

class InMemoryHoldRepositoryContractTest {
    @Test
    void insertedHoldCanBeReadByRequestId() {
        InMemoryHoldRepository repository =
            new InMemoryHoldRepository();

        assertEquals(
            Optional.empty(),
            repository.findByRequestId("REQ-7")
        );

        SeatHold hold = new SeatHold("REQ-7", "EVENT-A", 2);
        repository.insert(hold);

        assertEquals(
            Optional.of(hold),
            repository.findByRequestId("REQ-7")
        );
        assertEquals(1, repository.size());
    }

    @Test
    void duplicateInsertDoesNotOverwriteExistingHold() {
        InMemoryHoldRepository repository =
            new InMemoryHoldRepository();

        SeatHold first = new SeatHold("REQ-7", "EVENT-A", 2);
        SeatHold conflict = new SeatHold("REQ-7", "EVENT-B", 4);

        repository.insert(first);

        assertThrows(
            IllegalStateException.class,
            () -> repository.insert(conflict)
        );

        assertEquals(
            Optional.of(first),
            repository.findByRequestId("REQ-7")
        );
        assertEquals(1, repository.successfulInsertCount());
    }
}
```

Nếu fake bỏ duplicate check và `put(...)` ghi đè dữ liệu, test sẽ phát hiện khác biệt với hợp đồng `insert` đã quyết định.

**Nhưng không nên phóng đại bộ contract test này:** nó chứng minh fake giữ đúng semantics tối thiểu trên **một thread trong RAM**. Muốn chứng minh adapter database thật giữ unique constraint, cần test với database/schema thật hoặc môi trường tích hợp phù hợp.

## 13. Mô phỏng lỗi downstream: fake lưu trạng thái vẫn không phải transaction

Một test khác cần hiểu rõ giới hạn. Trong SUT, thứ tự là:

```text
inventory.allocate(...)
repository.insert(...)
publisher.published(...)
```

Nếu `publisher.published(...)` ném exception **sau khi repository insert**, fake đã ghi bản ghi trong memory. Một test có thể quan sát điều đó:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.doThrow;
import static org.mockito.Mockito.verify;

import org.junit.jupiter.api.Test;

// Thêm vào SeatHoldServiceWithFakeTest.
@Test
void publisherFailureDoesNotMagicallyRollBackFakeState() {
    doThrow(new IllegalStateException("broker unavailable"))
        .when(publisher).published(any(SeatHold.class));

    assertThrows(
        IllegalStateException.class,
        () -> service.placeHold("REQ-7", "EVENT-A", 2)
    );

    assertEquals(1, repository.size());
    assertEquals(
        java.util.Optional.of(
            new SeatHold("REQ-7", "EVENT-A", 2)
        ),
        repository.findByRequestId("REQ-7")
    );
    verify(inventory).allocate("EVENT-A", 2);
}
```

Test trên **không chứng minh transaction rollback**. Ngược lại, nó thể hiện giới hạn của SUT mẫu: publisher có thể thất bại sau khi inventory đã được cấp phát và bản ghi đã insert.

Có nhiều hướng production tùy nghiệp vụ:

- Transaction nội bộ bảo vệ những thay đổi **trong cùng database**.
- **Transactional outbox** để ghi trạng thái và event cần publish trong một transaction, sau đó publisher gửi riêng.
- Thiết kế **idempotent consumer/publisher** và retry có kiểm soát.
- Compensation/saga nếu thao tác ngoài transaction đã xảy ra.
- Unique constraint hoặc atomic insert để ngăn ghi trùng trong điều kiện cạnh tranh.

Fake đơn giản ở đây không thử mô phỏng tất cả lựa chọn đó. Nếu cần bằng chứng rollback, outbox hoặc concurrency, phải dùng **integration test** ở ranh giới thực.

## 14. Fake khác database thật như thế nào?

| Đặc tính | `InMemoryHoldRepository` trong bài | Repository/DB production |
|---|---|---|
| Tra theo request ID | `Map.get` | SQL/NoSQL query hoặc key lookup |
| Insert unique | `containsKey` rồi `put` | Unique index/constraint hoặc atomic write tùy DB |
| Dữ liệu khi restart | Mất khi object bị bỏ | Có thể bền trên ổ đĩa, tùy cấu hình |
| Transaction rollback | **Không có** | Phụ thuộc transaction manager và boundary |
| Isolation giữa transaction | **Không có** | Phụ thuộc isolation level |
| Race condition | `HashMap` không thread-safe | Cần cơ chế đồng bộ của DB/ứng dụng |
| Validation schema | Không có trừ những gì fake tự khai báo | Constraints, kiểu cột, migration |
| Query sort/filter | Không có nếu port không yêu cầu | DB có thể hỗ trợ |
| Lỗi I/O, connection pool | Không mô phỏng | Có thể xảy ra |
| Kiểm soát trạng thái test | **Rất tốt, nhanh, xác định** | Cần setup/cleanup dữ liệu và hạ tầng |

**Nguyên tắc:** fake chỉ phải đủ trung thực với **hợp đồng port mà unit test dựa vào**. Nó không phải một database emulator tổng quát.

Nếu port sau này thêm `delete` hoặc `findAllByEvent`, chỉ thêm hành vi vào fake khi các test thực sự cần và hợp đồng đã rõ. Đừng đi trước production bằng cách tự thiết kế một lớp persistence lớn trong test.

## 15. Chỗ đứng đúng của Mockito: kiểm tra các tác dụng phụ

Ngay cả khi repository dùng fake, Mockito vẫn rất hữu ích cho `InventoryPort` và `HoldPublisher`.

### Vì sao dùng mock cho publisher?

Giả sử nghiệp vụ yêu cầu **chỉ publish một lần** khi request mới được tạo. Publisher là cổng có side effect; test không cần broker thật, chỉ cần quan sát liệu SUT gọi đúng:

```java
SeatHold expected =
    new SeatHold("REQ-7", "EVENT-A", 2);

SeatHold result =
    service.placeHold("REQ-7", "EVENT-A", 2);

assertEquals(expected, result);
verify(publisher).published(expected);
```

Đây là một verification có ý nghĩa. Nếu SUT bỏ publish, assertion kết quả vẫn có thể PASS, nhưng `verify(publisher)` sẽ FAIL.

### Dùng `ArgumentCaptor` khi dữ liệu gửi ra được tạo mới

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.verify;

import org.mockito.ArgumentCaptor;

// Sau khi service.placeHold("REQ-7", "EVENT-A", 2):
ArgumentCaptor<SeatHold> captor =
    ArgumentCaptor.forClass(SeatHold.class);

verify(publisher).published(captor.capture());

SeatHold sent = captor.getValue();
assertEquals("REQ-7", sent.requestId());
assertEquals("EVENT-A", sent.eventId());
assertEquals(2, sent.seats());
```

Đây là đoạn **Then** của một test đã có `service` và `publisher`. `SeatHold` là record có `equals` theo giá trị, nên `verify(publisher).published(expected)` thường **ngắn hơn captor**. Captor hữu ích khi payload nhiều trường hoặc cần kiểm tra từng điều kiện riêng.

**Không dùng captor để thay fake lưu trữ:** captor chỉ ghi nhận **đối số của lời gọi mock**, không tạo ra state để một lời `findByRequestId` sau đó tự nhìn thấy.

## 16. Fake nhỏ không nên tự xác minh interaction bên trong

Một mùi thiết kế khi viết fake:

```java
class OverEngineeredFakeRepository {
    // Không nên thêm những thứ này mặc định:
    int findCallCount;
    int insertCallCount;
    java.util.List<String> exactMethodOrder;
    java.util.List<String> stackTraces;
    boolean simulateTransactionRollback;
    // ... nhiều trạng thái chỉ phục vụ verify implementation ...
}
```

Nếu fake có nhiều trường hơn repository thật hoặc cần một DSL để lập expectation, có thể bạn chỉ chuyển **mock phức tạp sang fake phức tạp**.

Một fake tốt:

- Có **một mục đích**: lưu bản ghi giữ chỗ theo request ID.
- Có một state tối thiểu: `Map<String, SeatHold>`.
- Thực hiện đúng các method trên `HoldRepository`.
- Không tự quản lý scheduler, database transaction hoặc HTTP.
- Không cần biết `SeatHoldService` gọi `find` bao nhiêu lần.
- Mỗi test tạo fake mới, không chia sẻ state qua suite.

Nếu cần quan sát “insert lần đầu đã diễn ra”, `size()` hoặc đọc theo key thường đủ. Counter `successfulInsertCount()` chỉ nên giữ khi số lần **tạo mới** là điều cần mô tả rõ.

## 17. Khi fake cũng có thể tạo test dễ vỡ

Fake không phải lựa chọn tối ưu cho mọi trường hợp. Những rủi ro cần cân nhắc:

1. **Fake quá thông minh:** tự mô phỏng rollback, retry, cache hoặc clock bằng các quy tắc khác production.
2. **Contract drift:** port thật là upsert nhưng fake lại từ chối duplicate, hoặc ngược lại.
3. **Trạng thái chia sẻ:** một singleton fake dùng qua nhiều test khiến kết quả phụ thuộc thứ tự.
4. **Đưa assertion vào fake:** fake tự ném lỗi khi caller dùng method chưa “đúng thứ tự” dù hợp đồng không quy định.
5. **Test assert object identity:** `assertSame` khi hợp đồng chỉ yêu cầu dữ liệu bằng nhau; DB thật có thể trả object instance mới.
6. **Dùng giả lập lỗi ngoài khả năng:** fake `HashMap` không chứng minh deadlock/timeout/serialization.
7. **Fake vô tình che state toàn cục:** nếu có static `Map`, request có thể rò sang test khác.

Trong ví dụ `SeatHold` là record immutable, nên `assertEquals` phù hợp hơn `assertSame`. Một repository thật có thể tạo instance mới với dữ liệu tương đương mà vẫn đúng hợp đồng.

**Fake nhỏ ≠ fake được phép sai hợp đồng.** Nó phải đơn giản nhưng những điều nó tuyên bố thực hiện cần nhất quán với port.

## 18. Đảm bảo isolation: tạo fake mới cho mỗi test

`@BeforeEach` trong `SeatHoldServiceWithFakeTest`:

```java
@BeforeEach
void setUp() {
    repository = new InMemoryHoldRepository();
    service = new SeatHoldService(
        repository, inventory, publisher
    );
}
```

đảm bảo state bắt đầu rỗng trong mỗi test. Với `MockitoExtension`, các mock field cũng được khởi tạo theo lifecycle của mỗi bài test.

**Không nên:**

```java
static final InMemoryHoldRepository SHARED =
    new InMemoryHoldRepository();
```

rồi dùng chung qua mọi test. Nếu test A insert `"REQ-7"` và test B cũng dùng `"REQ-7"`, test B có thể đi vào nhánh replay dù nó dự định kiểm tra lần đầu. Chạy riêng PASS nhưng chạy suite FAIL là dấu hiệu của state leak.

### Một fake chung trong cùng một test có đúng không?

**Có**, nếu mục tiêu test là chuỗi thao tác liên tiếp như **insert rồi retry**. Fake giữ trạng thái **trong phạm vi một test**, nhưng không lan sang một kịch bản độc lập khác.

Đây là sự khác biệt giữa **trạng thái có chủ ý** trong một scenario và **trạng thái ngoài ý muốn** giữa nhiều test.

## 19. Phân biệt “fake có trạng thái” với “mock có trạng thái”

Một Mockito mock cũng có thể dùng `thenAnswer` để đọc `Map`, vì vậy ranh giới không nằm ở chữ `Map`.

| Tiêu chí | Mock + `Answer` giữ state | Fake class in-memory |
|---|---|---|
| Nơi đặt hành vi | DSL stubbing trong test | Method của một class thực hiện port |
| Mục đích hiển thị | Test vừa mô tả tình huống vừa triển khai lưu trữ | Test chỉ chọn một implementation đơn giản |
| Tái sử dụng qua test | Dễ copy/paste logic `Answer` | Có thể dùng cùng class fake, mỗi test instance mới |
| Khả năng unit test fake riêng | Khó nếu logic nằm trong mỗi lambda | Rõ ràng với test contract của fake |
| Quan sát invocation | Mockito tự ghi nhận | Fake không tự ghi interaction như Mockito |
| Phù hợp khi | Một callback/response ngắn, đơn lẻ | Nhiều lời gọi cần chuyển trạng thái |
| Nguy cơ | Stubbing lệ thuộc số lần và implementation | Contract drift hoặc over-engineering |

**Khuyến nghị:** không bắt buộc loại bỏ mọi `Answer`. Chuyển sang fake khi hành vi lưu trữ đủ lớn để có **tên, bất biến và kiểm tra riêng**.

## 20. Vì sao `reset` và `lenient` không phải giải pháp cho stateful mock?

Một test gặp lỗi stubbing hoặc verification có thể thử:

```java
reset(repository);
```

Sau khi reset, Mockito xóa stubbing và lịch sử tương tác của mock. Nhưng `Map` nằm bên ngoài mock trong `thenAnswer` **không tự bị rollback**. Test có thể ở trạng thái khó hiểu: fake state ngoài mock vẫn giữ dữ liệu, còn mock không còn logic đọc/ghi map như trước.

Tương tự, `lenient()` hoặc hạ strictness có thể tắt cảnh báo về stub không sử dụng, nhưng **không làm một chuỗi `thenReturn` trở thành repository lưu trạng thái**.

Nếu test cần một repository có state, hãy mô tả state bằng fake. Nếu test chỉ cần một stub không dùng ở nhánh này, hãy **bỏ stub thừa** thay vì thay đổi strictness của cả suite.

**Không dùng reset như “chuyển trạng thái giả”.** Thay đổi trạng thái phải là một thao tác có ý nghĩa theo port, chẳng hạn `repository.insert(hold)`.

## 21. Thứ tự lời gọi: khi nào cần `InOrder`?

Một test interaction có thể viết:

```java
InOrder order = inOrder(inventory, publisher);
order.verify(inventory).allocate("EVENT-A", 2);
order.verify(publisher).published(expected);
```

Nếu nghiệp vụ yêu cầu “phải cấp phát trước khi công bố”, việc kiểm tra thứ tự ở **hai side-effect ports** có thể có ý nghĩa.

Nhưng giả sử người viết test cố ép cả thứ tự truy cập repository:

```java
// Không dùng được với InMemoryHoldRepository là fake thật,
// vì Mockito InOrder chỉ verify Mockito mocks:
// order.verify(repository).findByRequestId("REQ-7");
// order.verify(repository).insert(expected);
```

Đó là thiết kế test khác: ngoài thứ tự side effects, nó còn phụ thuộc thứ tự **những phương thức nội bộ của repository**. Nếu không phải hợp đồng cần bảo vệ, bỏ bớt để test bền hơn.

Trong ví dụ một fake repository không phải Mockito mock, bạn **không thể truyền nó cho `inOrder(...)` như một mock** rồi mong Mockito ghi nhận invocation. Điều này là một tính năng chủ ý: fake khuyến khích bạn kiểm tra **trạng thái cuối** thay vì mọi bước truy cập storage.

Nếu thứ tự giữa insert và publish là hợp đồng quan trọng, cần test phù hợp với design thật hoặc một observer có chủ đích — đừng tự thêm toàn bộ call log vào fake chỉ để giả lập `InOrder`.

## 22. Test concurrency: fake `HashMap` không bảo đảm idempotency song song

Hai request chạy trên hai thread có thể cùng thấy:

```text
Thread A: findByRequestId("REQ-7") → empty
Thread B: findByRequestId("REQ-7") → empty
Thread A: inventory.allocate(...)
Thread B: inventory.allocate(...)
Thread A: repository.insert(...)
Thread B: repository.insert(...) // Có thể lỗi duplicate hoặc race
```

Ngay cả khi fake `insert` dùng `containsKey` rồi `put`, hai thao tác này không atomic trên `HashMap` dưới cạnh tranh. Kể cả thay `HashMap` bằng `ConcurrentHashMap` và `putIfAbsent`, **toàn bộ quy trình “check → allocate → insert → publish” vẫn không atomic**.

Vì thế, test fake tuần tự không chứng minh:

- Hai request cạnh tranh chỉ allocate đúng một lần.
- SUT giữ đúng unique constraint trong database thật.
- Không có race khi publisher thực thi song song.
- Operation có rollback trong transaction hoặc sau process crash.

Với yêu cầu concurrency, cần thiết kế phù hợp: atomic insert/constraint, reservation token, transaction boundary, outbox, trạng thái `PENDING/COMPLETED` hoặc cơ chế idempotency ngoài tiến trình. Kiểm thử ở cấp phù hợp với primitive đồng bộ và hạ tầng thực.

**Không tự mở rộng fake thành một bộ điều phối transaction** chỉ để làm test concurrency PASS. Điều đó có thể che vấn đề production thay vì phát hiện.

## 23. Bảo vệ hợp đồng fake và repository thật ở đúng cấp

Một chiến lược tốt có ba lớp:

| Cấp test | SUT thực sự chạy | Dependency thay bằng gì? | Bằng chứng |
|---|---|---|---|
| **Unit test nghiệp vụ** | `SeatHoldService` thật | Fake `HoldRepository`; mock inventory/publisher | Idempotency tuần tự, validation, state và side effect |
| **Contract test của fake** | `InMemoryHoldRepository` thật | Không cần Mockito | Fake giữ đúng insert/find/duplicate tối thiểu |
| **Integration test repository** | Adapter/repository DB thật | Test database có schema/constraints tương ứng | Persistence, unique key và semantics thật |
| **Workflow integration** | Service/adapter thật với cấu hình transaction/outbox | Các phần hạ tầng phù hợp | Atomicity, retries, message delivery theo hợp đồng |

Nếu có một contract suite chung cho cả fake và adapter, chỉ tái sử dụng **các phép kiểm tra mà cả hai có thể thực hiện đúng nghĩa**. Không ép fake chứng minh deadlock hoặc tính bền sau restart.

Fake chỉ làm unit test nhanh và xác định; nó **không giảm trách nhiệm** kiểm tra implementation repository thật ở chỗ cần thiết.

## 24. Khi nào nên giữ mock thay vì tạo fake?

Nếu SUT chỉ cần một lần đọc:

```java
when(repository.findByRequestId("REQ-7"))
    .thenReturn(Optional.of(
        new SeatHold("REQ-7", "EVENT-A", 2)
    ));
```

và test chỉ kiểm tra xử lý một bản ghi có sẵn, Mockito mock là lựa chọn tốt. Không cần một class fake chỉ để trả một giá trị.

Tương tự, nếu test muốn biết SUT **không được gọi** một cổng gửi email khi input sai, mock và `verifyNoInteractions` rõ hơn việc viết fake publisher với một mảng lịch sử riêng.

Hãy chọn fake khi **thao tác trước thay đổi câu trả lời của thao tác sau**, chứ không chỉ vì thấy vài dòng `when(...)` trong test.

### Quy tắc hai câu hỏi

1. **Tôi cần điều khiển câu trả lời/lời gọi hay cần kiểm tra trạng thái biến đổi?**
2. **Nếu refactor SUT đổi số lần gọi nhưng giữ hành vi nghiệp vụ, test có nên tiếp tục PASS không?**

Nếu câu trả lời là “trạng thái biến đổi” và “có”, fake nhỏ có thể làm test dễ đọc và ít mong manh hơn.

## 25. Lộ trình refactor từ stateful mock sang fake

Không cần đổi cả bộ test một lần. Có thể chuyển từng bước:

1. **Tìm một bài test tiêu biểu** có `thenAnswer`/`doAnswer` và `Map` chung.
2. **Ghi lại hợp đồng thực sự của port**: find, insert, duplicate, giá trị null/empty và lỗi phải có.
3. **Tách implementation tối thiểu** ra `InMemoryHoldRepository implements HoldRepository`.
4. **Không chuyển verification vô tội vạ**: bỏ `verify(repository).find(...)` nếu thứ tự/số lần đọc không phải hợp đồng.
5. **Giữ mock cho side effects**: publisher, HTTP client, external inventory.
6. **Giữ SUT thật**; chỉ thay fixture của repository, không thay logic nghiệp vụ.
7. **Chuyển assertions sang state và output**: `Optional.of(expected)`, `size()`, kết quả trả về.
8. **Thêm test contract nhỏ cho fake** khi nó được nhiều bài test sử dụng.
9. **Kiểm tra negative paths**: input sai, cùng key khác payload, lỗi publisher.
10. **Thử mutation có chủ đích** để đánh giá test bắt bug hay chỉ theo implementation.
11. **Kiểm tra cấp tích hợp** với unique constraint/transaction/outbox nếu yêu cầu sản phẩm có những bảo đảm đó.
12. **Xóa stubbing cũ, reset không cần thiết và fixture thừa** sau khi chuyển xong.

Không thay đổi public port chỉ để thuận tiện cho test. Nếu test cần quan sát state, ưu tiên cung cấp **phương thức test-only trên fake** như `size()`, thay vì thêm `size()` vào production repository interface khi nghiệp vụ không cần.

## 26. Những điều nên tránh khi thiết kế fake dùng lại

**Tránh tạo “mini database” trong test:**

```java
// Quá nhiều trách nhiệm đối với mục tiêu giữ chỗ:
final class GiantFakeDatabase {
    // Transaction, locks, query language, indexes, retry,
    // background replication, pool, cache, schema migration...
}
```

Một fake càng cố mô phỏng nhiều thứ, nó càng có thể sai khác production theo những cách khó thấy. Test suite sẽ phải bảo trì **hai implementation lớn**: một production, một giả lập.

**Tránh static global state:**

```java
// Anti-pattern: dữ liệu rò giữa các test.
private static final Map<String, SeatHold> HOLDS =
    new HashMap<>();
```

**Tránh dùng identity của object để chứng minh persistence:**

```java
// Fragile nếu contract chỉ yêu cầu cùng dữ liệu:
assertSame(first, replay);
```

Một repository thật có thể deserialize bản ghi thành object khác. Với record immutable, dùng `assertEquals(first, replay)` để kiểm tra semantic equality.

**Tránh để fake âm thầm bỏ qua lỗi quan trọng:**

Nếu port quy định `insert` phải từ chối duplicate, fake cũng phải từ chối. Nếu fake chỉ `holds.put(...)` ghi đè, test có thể PASS dù SUT tạo hai bản ghi cùng request ID một cách sai hợp đồng.

## 27. Bảng chẩn đoán khi refactor test

| Hiện tượng | Nguyên nhân thường gặp | Cách xử lý |
|---|---|---|
| Test dùng hàng chục `doAnswer` và `Map` | Test đang tự implement storage trong Mockito | Trích fake nhỏ thực hiện port |
| Test PASS dù không insert | Chuỗi `thenReturn` giả có state không phụ thuộc SUT | Fake với state cập nhật bởi `insert` |
| Test vỡ khi SUT đọc thêm một lần | Stub theo số lần gọi | Dùng fake cho hành vi ghi/đọc |
| Fake bị rò dữ liệu giữa test | Static/singleton Map hoặc dùng chung instance | Tạo fake mới trong `@BeforeEach` |
| Test verify fail dù state đúng | Đếm mọi lần đọc/ghi nội bộ | Kiểm tra kết quả/state và side effect thuộc hợp đồng |
| Fake và DB khác nhau khi duplicate | Semantics `insert` không nhất quán | Định nghĩa port contract, test fake và adapter |
| Test chạy tuần tự PASS nhưng song song lỗi | Fake/SUT không có atomicity | Thiết kế concurrency riêng, integration test |
| Publisher fail nhưng fake vẫn lưu bản ghi | Không có rollback/outbox trong SUT mẫu | Không gọi đó là transaction; thiết kế workflow phù hợp |
| `reset(mock)` không làm state rỗng | `Map` nằm ngoài Mockito mock | Tạo fake mới hoặc test rõ thao tác xóa nếu port có |
| Quá nhiều counter trong fake | Đang biến fake thành mock verification engine | Giữ state tối thiểu, dùng Mockito cho side effects |
| Test cần biết SQL/DTO SDK khi kiểm tra nghiệp vụ | Ranh giới dependency quá rộng | Tách port/adapter, fake tại port |
| Captor trả đúng payload nhưng lần retry vẫn lặp | Captor chỉ quan sát lời gọi, không duy trì state | Dùng fake để kiểm tra replay và mock để đếm side effect |

## 28. Bài tập mutation: test có thực sự phát hiện lỗi?

### Mutation A — bỏ insert khỏi SUT

```diff
  inventory.allocate(eventId, seats);
  SeatHold created = new SeatHold(requestId, eventId, seats);
- repository.insert(created);
  publisher.published(created);
  return created;
```

Test `firstSubmissionAndReplayKeepOneHold` phải FAIL: fake không lưu gì, `repository.size()==0` và lần gọi thứ hai có thể cấp phát/publish lại.

Một test chỉ assert rằng lần đầu trả về đúng `SeatHold` có thể bỏ sót lỗi này.

### Mutation B — bỏ kiểm tra payload khi replay

```diff
- if (!existing.eventId().equals(eventId)
-         || existing.seats() != seats) {
-     throw new IllegalArgumentException(
-         "Request ID conflicts with existing hold"
-     );
- }
  return existing;
```

Test `sameRequestIdWithDifferentPayloadIsRejected` phải FAIL vì request xung đột không còn bị từ chối. Đây là lỗi nghiệp vụ rõ ràng.

### Mutation C — publish cả khi replay

```diff
  if (previous.isPresent()) {
      SeatHold existing = previous.get();
      // ... kiểm tra payload ...
+     publisher.published(existing);
      return existing;
  }
```

Test replay phải FAIL ở `verify(publisher, times(1)).published(expected)`: lời gọi lặp tạo side effect trùng. Fake vẫn có thể giữ `size()==1`, vì thế cần **cả assertion state và verification side effect**.

### Mutation D — thay một lần đọc bằng hai lần đọc

Ví dụ SUT refactor thêm một lần `repository.findByRequestId(requestId)` để log hoặc kiểm tra nội bộ mà không thay kết quả. Test fake theo state **có thể vẫn PASS**; test dùng `thenReturn(empty, existing)` có nguy cơ FAIL vì lần đọc thứ hai nhận giá trị “đã tồn tại” trước khi insert.

Khi thêm logging hoặc readback như vậy, cần đánh giá nó có thực sự hợp lệ, an toàn và không thay side effect. Đây là minh họa **độ bền của test trước refactor**, không phải lời khuyên đọc DB nhiều lần không cần thiết.

### Mutation E — fake ghi đè duplicate

```diff
- if (holds.containsKey(hold.requestId())) {
-     throw new IllegalStateException("Duplicate request ID");
- }
  holds.put(hold.requestId(), hold);
```

Test contract `duplicateInsertDoesNotOverwriteExistingHold` phải FAIL. Điều đó bảo vệ **hành vi fake dựa trên hợp đồng port**, chứ không chỉ bảo vệ test SUT.

**Sau mỗi mutation, khôi phục mã đúng.** Đừng giữ test cố ý FAIL trong suite thông thường.

## 29. Checklist review trước khi hoàn thành refactor test

1. **Xác định hợp đồng nghiệp vụ**: replay cùng key/cùng payload, conflict và side effect nào không được lặp.
2. **Giữ SUT thật**: không mock `SeatHoldService` để tự trả đúng kết quả.
3. **Viết port rõ semantics**: `findByRequestId` và `insert` khác upsert; duplicate phải được định nghĩa.
4. **Tách fake nhỏ cho state**, không sao chép database/SDK hoặc transaction manager.
5. **Dùng Mockito cho external side effects**, như inventory/publisher; verify số lần có giá trị nghiệp vụ.
6. **Bỏ stubbing theo thứ tự** nếu thứ tự gọi không phải điều đang kiểm tra.
7. **Không dùng `reset` làm chuyển trạng thái**, không gọi lenient chỉ để im lặng lỗi fixture.
8. **Tạo fake mới cho từng test**, giữ state chỉ trong scenario cần nhiều bước.
9. **Dùng record/value object thật**, assert equality theo nội dung thay vì identity.
10. **Kiểm tra missing/conflicting/different IDs và validation**, không chỉ happy path.
11. **Test fake riêng khi được dùng lại**, ít nhất insert/find và duplicate semantics.
12. **Không over-verify repository**: khi kết quả/state đã bảo vệ hành vi, đừng ép đúng số lần đọc.
13. **Không suy luận transaction/concurrency** từ fake `HashMap` hoặc Mockito mock.
14. **Bổ sung integration test đúng chỗ** cho DB unique constraint, rollback, broker/outbox.
15. **Thử mutation**: test phải FAIL khi thiếu insert, publish trùng hoặc bỏ kiểm tra conflict.
16. **Kiểm tra độ bền khi refactor**: đổi implementation nhưng giữ contract thì test nên tiếp tục PASS.

## 30. Tự kiểm tra kiến thức

**Câu 1.** Vì sao `when(repository.find(...)).thenReturn(empty, existing)` không nhất thiết mô phỏng repository có trạng thái?

**Đáp án:** Vì nó trả theo **số lần gọi**, không theo việc đã có một lời `insert` nào được thực hiện. Một lần đọc thêm có thể làm test nhận dữ liệu sai thời điểm.

**Câu 2.** Khi nào nên chuyển `thenAnswer/doAnswer` sang fake?

**Đáp án:** Khi nhiều expectation có chung state, các lời gọi cần ghi rồi đọc, và test phải tái triển khai hành vi dependency bằng nhiều lambda. Nếu chỉ cần callback nhỏ, `Answer` vẫn có thể phù hợp.

**Câu 3.** Vì sao vẫn cần Mockito mock cho `HoldPublisher` khi repository đã dùng fake?

**Đáp án:** Fake repository giúp quan sát **trạng thái lưu trữ**, còn mock publisher giúp kiểm tra **side effect**: publish đúng payload và không lặp trên retry.

**Câu 4.** Nên kiểm tra `assertSame(first, replay)` hay `assertEquals(first, replay)`?

**Đáp án:** Thường dùng `assertEquals` vì hợp đồng là **cùng dữ liệu**, không phải cùng instance Java. Repository thật có thể tạo một instance khác khi đọc lại.

**Câu 5.** Tại sao fake `insert` nên từ chối duplicate thay vì luôn `put`?

**Đáp án:** Vì port đã quy định insert-only theo request ID. Fake cần giữ semantics tối thiểu đó để không che bug ghi trùng hoặc ghi đè.

**Câu 6.** `verify(repository).findByRequestId(...)` có cần trong mọi test sử dụng fake không?

**Đáp án:** Không. Fake không phải Mockito mock; quan trọng hơn là **đầu ra/state**. Chỉ kiểm tra lời gọi khi chính nó thuộc hợp đồng, và dùng một observer thích hợp nếu thật sự cần.

**Câu 7.** Fake `HashMap` có chứng minh yêu cầu đồng thời chỉ cấp phát một lần không?

**Đáp án:** Không. `HashMap` không thread-safe, và chuỗi check/allocate/insert/publish không atomic. Cần thiết kế và kiểm thử concurrency/transaction ở cấp phù hợp.

**Câu 8.** Test publisher ném lỗi nhưng fake vẫn có bản ghi chứng minh điều gì?

**Đáp án:** Nó chứng minh **trạng thái in-memory của fake vẫn giữ insert** ở thứ tự SUT mẫu. Không chứng minh DB production sẽ commit hay rollback; cần integration test cho transaction thực.

**Câu 9.** Vì sao không nên thêm hàng chục counter và call log vào fake?

**Đáp án:** Vì fake sẽ biến thành một bộ máy verification phức tạp, kéo test trở lại việc kiểm tra implementation. Fake nên giữ state tối thiểu, còn tương tác side effect có thể dùng Mockito.

**Câu 10.** `reset(repositoryMock)` có xóa `Map` bên ngoài mà `doAnswer` đang sử dụng không?

**Đáp án:** Không. Nó chỉ reset stubbing/invocation trên Mockito mock; `Map` độc lập vẫn tồn tại, dễ khiến fixture không nhất quán. Tạo fake mới cho từng test rõ hơn.

**Câu 11.** Khi refactor thêm một lần đọc repository không làm đổi kết quả, loại test nào dễ bền hơn?

**Đáp án:** Test dựa trên **state fake và hợp đồng kết quả** thường bền hơn test dùng `thenReturn` theo thứ tự và verify mọi lượt đọc, miễn refactor thực sự giữ nguyên behavior.

**Câu 12.** Mục tiêu cuối cùng của việc thay stateful mock bằng fake nhỏ là gì?

**Đáp án:** Làm **hành vi giả có trạng thái trở nên minh bạch**, tập trung test vào logic SUT thật và side effect thuộc hợp đồng. Không phải thay mọi mock bằng fake hay loại bỏ Mockito khỏi dự án.

### Ghi nhớ

- Khi `thenAnswer/doAnswer`, `Map`, counter và `reset` làm fixture phức tạp, hãy cân nhắc **trích một fake in-memory nhỏ** thực hiện đúng port.
- **Mock cho tương tác; fake cho trạng thái; stub cho phản hồi đơn giản; spy khi thực sự cần call-through** — chọn theo câu hỏi test phải trả lời.
- Một fake tốt giữ **hợp đồng tối thiểu**, ví dụ `findByRequestId` và `insert` với unique key, không mô phỏng toàn bộ database.
- Test replay có chất lượng cần **assert state, output và side effect quan trọng**, không chỉ verify số lần SUT đọc repository.
- **Tạo fake mới cho mỗi test**, tránh state rò giữa các kịch bản; không dùng `reset` để giả lập persistence.
- **Fake không chứng minh transaction, thread safety hay delivery bên ngoài**; các bảo đảm đó cần design và integration test tương ứng.
- Tái cấu trúc test thành công khi **test bắt lỗi nghiệp vụ thật nhưng không vỡ bởi refactor nội bộ hợp lệ**.
