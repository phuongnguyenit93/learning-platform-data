# Rà soát bộ test: độ rõ ràng, độ cô lập và khả năng phát hiện lỗi

Một bộ unit test Java có thể có hàng trăm dòng `when(...).thenReturn(...)` và `verify(...)` mà vẫn bỏ lọt lỗi nghiệp vụ. Ngược lại, một suite ít test nhưng chọn đúng hành vi, cô lập đúng ranh giới và kiểm tra các bất biến quan trọng có thể bảo vệ refactor tốt hơn nhiều. Vì thế, trước khi công nhận bộ test “đã hoàn chỉnh”, hãy **rà soát chất lượng bằng bằng chứng**, không chỉ nhìn số bài test xanh hay tỷ lệ bao phủ dòng lệnh.

Bài này là phần thực hành tổng hợp của module **ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING**: sử dụng test double và Mockito để cô lập phụ thuộc trong unit test Java, từ stubbing, argument matcher đến `verify` và `ArgumentCaptor`; phân biệt mock, stub, fake, spy; kiểm thử tương tác vừa đủ và tránh làm test dễ vỡ khi refactor.

Ta sẽ review một nhóm test cho **dịch vụ hủy đơn hàng có hoàn tiền**. Trước tiên đọc những test **xanh nhưng yếu**, sau đó dựng SUT thật, test lại các nhánh nghiệp vụ, chấm ba tiêu chí **rõ ràng – cô lập – phát hiện lỗi**, và lập kế hoạch cải thiện theo mức rủi ro. Ví dụ dùng **Java 17, JUnit Jupiter (JUnit 5), Mockito**, không yêu cầu Spring context hay kết nối cơ sở dữ liệu.

> **Phạm vi:** “Rà soát” ở đây là quy trình kỹ thuật để học viên tự thực hiện với mã test. Ví dụ không mặc định chứng minh một hệ thống phân tán có transaction, hoàn tiền hoặc phát message “exactly once”; những bảo đảm đó cần thiết kế và test bổ sung ở đúng ranh giới.

## 1. Ba câu hỏi quyết định chất lượng bộ test

Đọc mỗi test và trả lời ba câu hỏi:

| Trục đánh giá | Câu hỏi trọng tâm | Bằng chứng mong muốn |
| --- | --- | --- |
| **Độ rõ ràng** (*clarity*) | Người đọc có biết *Given–When–Then* và quy tắc nào đang được bảo vệ mà không phải lần theo nhiều helper? | Tên test mô tả tình huống, setup gọn, output/exception và side effect thể hiện rõ. |
| **Độ cô lập** (*isolation*) | Có chạy **SUT thật** mà không phụ thuộc mạng, DB, giờ thực, lịch thread, test khác hoặc global state ngoài ý muốn? | Dependency inject qua interface; mock/fake/clock được tạo lại mỗi test; lifecycle và cleanup xác định. |
| **Khả năng phát hiện lỗi** (*fault detection*) | Nếu SUT có lỗi có ý nghĩa với người dùng, test nào sẽ đỏ? | Assertion output đủ mạnh, kiểm chứng hành động cần/bị cấm, dữ liệu phân biệt, ví dụ mutation cụ thể. |

Ba trục liên quan nhưng **không thay thế nhau**. Một test dễ đọc mà mock chính SUT thì thiếu khả năng phát hiện lỗi. Một test cô lập tốt nhưng chỉ `assertNotNull(result)` có thể quá yếu. Một test rất nhiều `verifyNoMoreInteractions(...)` có thể bắt mọi thay đổi chi tiết triển khai nhưng thiếu độ bền vững.

~~~mermaid
flowchart TD
    R["Review một unit test"] --> C{"Rõ contract và kịch bản?"}
    C -->|Không| CR["Sửa tên, Given–When–Then,<br/>fixture/helper"]
    C -->|Có| I{"SUT thật và phụ thuộc<br/>được cô lập đúng?"}
    I -->|Không| IR["Sửa wiring, mock/fake,<br/>clock/lifecycle"]
    I -->|Có| D{"Có bắt được sai lệch<br/>nghiệp vụ cụ thể?"}
    D -->|Không| DR["Bổ sung assertion,<br/>nhánh âm, mutation probe"]
    D -->|Có| P["Test đáng tin hơn<br/>và có lý do để giữ"]
~~~

**Mục tiêu của review không phải tăng số lượng verification**, mà là lựa chọn một tập kiểm chứng rõ nghĩa, độc lập và đủ nhạy với lỗi quan trọng.

## 2. Quy trình review trong 15 phút cho một lớp test

Có thể review theo **hai lượt**, thay vì đọc liên tục từ đầu đến cuối:

**Lượt 1 – hiểu hợp đồng, không nhìn API Mockito trước.** Xem tên bài test, dữ liệu vào, kết quả, exception và các hành động phải xảy ra hoặc bị cấm. Ghi các trường hợp chưa có test. Xác định lớp nào thực sự cần chạy code production.

**Lượt 2 – kiểm tra cơ chế.** Xem `@Mock`, `@InjectMocks`, constructor wiring, stubbing, matcher, `@BeforeEach`, `@TestInstance`, spy, fake, nguồn thời gian và cleanup. Với mỗi `verify` hỏi: “đây là hợp đồng hay chỉ là chi tiết triển khai?”.

Một checklist đọc nhanh:

1. **SUT** là object thật hay lại là `mock(Sut.class)`?
2. **Act** có gọi một API của SUT, không chỉ gọi mock rồi assert chính dữ liệu stub?
3. **Stubbing** có đúng các dependency nhánh đó sử dụng; không thừa hoặc quá rộng?
4. **Assert** có kiểm tra kết quả chứa thông tin phân biệt, không chỉ “không null”?
5. **Verify** có đúng cổng/đối số, đặt sau SUT hoàn tất và không kiểm soát cả implementation?
6. **Isolation** có tránh static mutable state, real time, external I/O, test order và task nền?
7. **Phạm vi** có nhầm “Mockito đã nhận invocation” với “DB/provider thật đã commit”?
8. **Bug giả định** nào sẽ khiến test đỏ? Nếu không nêu được, test cần cải thiện.

Đừng chấm ngay “có 10 test → tốt”. Một lớp có 10 test đặt tên khác nhau nhưng tất cả cùng stub SUT và assert kết quả tự đặt vẫn **không bảo vệ implementation**.

## 3. Mẫu phiếu review có thể dùng ngay

Chấm mỗi tiêu chí **0–2** để ưu tiên cải thiện; đây là thang **nội bộ phục vụ học tập**, không phải chuẩn công nghiệp bắt buộc:

| Điểm | Rõ ràng | Cô lập | Phát hiện lỗi |
| --- | --- | --- | --- |
| **0** | Không rõ hành vi, helper giấu Act/assert. | Mock SUT hoặc chạm I/O/global state không kiểm soát. | Chỉ kiểm tra stub, assertion vô nghĩa hoặc thiếu hẳn. |
| **1** | Hiểu được nhưng có setup thừa, dữ liệu khó theo dõi. | Có test double nhưng còn thời gian thật, shared fixture hoặc teardown mơ hồ. | Bắt được một số lỗi, nhưng bỏ qua nhánh quan trọng hoặc payload. |
| **2** | Given–When–Then và kỳ vọng đọc được độc lập. | SUT thật, dependency được cô lập đúng, per-test state và đồng bộ hóa rõ. | Có assertion kết quả + bất biến tác động, bắt được các mutation rủi ro cao. |

**Không cộng điểm để tuyên bố test “hoàn hảo”.** Nếu trục phát hiện lỗi là 0 dù hai trục khác đạt 2, test vẫn cần sửa. Kết quả nên kèm **một bằng chứng** và **một hành động**:

~~~text
Test: thanhToanTuChoiThiKhongLuuVaKhongGui
Clarity: 2 — Given payment=false, Then DECLINED; nhìn thấy ngay.
Isolation: 2 — SUT thật, gateway/store/publisher mock; fixed clock.
Fault detection: 2 — assert outcome; verifyNoInteractions(store, events).
Action: giữ; không thêm verify private helper.
~~~

Khi review cả suite, thêm hai cột “rủi ro nghiệp vụ nếu bug lọt” và “chi phí sửa”. Ưu tiên những test thanh toán, lưu trạng thái và xuất sự kiện trước test chỉ đọc dữ liệu phụ.

## 4. SUT mẫu: dịch vụ hủy đơn có hoàn tiền

Để đánh giá chất lượng thực sự, ta cần một câu chuyện nghiệp vụ:

- Người dùng yêu cầu hủy một đơn đã thanh toán.
- Nếu dữ liệu yêu cầu sai, không được gọi dependency.
- Đơn không tồn tại → trả `NOT_FOUND`.
- Đơn đã hủy → trả `ALREADY_CANCELLED`, **không hoàn tiền lần nữa**.
- Đơn đã gửi hàng → trả `NOT_CANCELLABLE`.
- Đơn xác nhận, số tiền thanh toán hợp lệ → yêu cầu hoàn tiền.
- Refund bị từ chối → trả `REFUND_DECLINED`, không lưu hủy/không phát sự kiện.
- Refund được chấp nhận → ghi trạng thái hủy, phát sự kiện với thời điểm từ `Clock` và trả `CANCELLED`.
- Exception của cổng refund, lưu hoặc publish được **lan ra** trong service minh họa; service không được tự trả kết quả thành công giả.

~~~mermaid
flowchart TD
    A["Cancel request"] --> V{"Input hợp lệ?"}
    V -->|Không| E["IllegalArgumentException<br/>không gọi cổng"]
    V -->|Có| L{"OrderLookup.find"}
    L -->|Không có| N["NOT_FOUND"]
    L -->|Đã hủy| C["ALREADY_CANCELLED<br/>không refund lần 2"]
    L -->|Đã gửi hàng| H["NOT_CANCELLABLE"]
    L -->|CONFIRMED| P{"Số tiền > 0?"}
    P -->|Không| X["IllegalStateException"]
    P -->|Có| R{"RefundPort.refund"}
    R -->|false| D["REFUND_DECLINED"]
    R -->|true| S["CancellationStore.save"]
    S -->|Lỗi| SE["Exception lan ra<br/>chưa gọi publish"]
    S -->|OK| U["CancellationPublisher.publish"]
    U -->|Lỗi| UE["Exception lan ra<br/>save đã được gọi"]
    U -->|OK| F["CANCELLED"]
~~~

Đây là mô hình **đồng bộ để thực hành unit test**, không tự xử lý idempotency trên nhiều request đồng thời hoặc transaction phân tán giữa refund–database–broker. Những giới hạn này cần xuất hiện trong review để tránh tuyên bố vượt quá bằng chứng.

## 5. Domain Java 17 và cổng phụ thuộc

Các kiểu sau có thể được đặt trong package `example.cancellation` ở `src/main/java`. Nếu gom vào cùng một file, chỉ một kiểu `public` trùng tên file; các kiểu khác để package-private cho bài tập.

~~~java
package example.cancellation;

import java.time.Instant;
import java.util.Optional;

record CancelRequest(String orderId, String reason) {}

enum OrderState {
    CONFIRMED,
    SHIPPED,
    CANCELLED
}

record OrderSnapshot(
    String orderId,
    OrderState state,
    long paidMinorUnits
) {}

enum CancelStatus {
    CANCELLED,
    NOT_FOUND,
    ALREADY_CANCELLED,
    NOT_CANCELLABLE,
    REFUND_DECLINED
}

record CancelOutcome(
    String orderId,
    CancelStatus status,
    long refundedMinorUnits
) {}

record CancelledRecord(
    String orderId,
    String reason,
    long refundMinorUnits
) {}

record OrderCancelledEvent(
    String orderId,
    String reason,
    long refundMinorUnits,
    Instant occurredAt
) {}

interface OrderLookup {
    Optional<OrderSnapshot> findById(String orderId);
}

interface RefundPort {
    boolean refund(String orderId, long amountMinorUnits);
}

interface CancellationStore {
    void save(CancelledRecord record);
}

interface CancellationPublisher {
    void publish(OrderCancelledEvent event);
}

final class RefundUnavailableException
        extends RuntimeException {
    RefundUnavailableException(String message) {
        super(message);
    }
}

final class StorageUnavailableException
        extends RuntimeException {
    StorageUnavailableException(String message) {
        super(message);
    }
}

final class PublishUnavailableException
        extends RuntimeException {
    PublishUnavailableException(String message) {
        super(message);
    }
}
~~~

**Điểm đáng review:** `RefundPort.refund(...)` là method trả `boolean`; `CancellationStore.save(...)` và `CancellationPublisher.publish(...)` là method `void`. Do đó stubbing lỗi tương ứng dùng `thenThrow(...)` và `doThrow(...)`. `OrderCancelledEvent.occurredAt` là `Instant` lấy từ **Clock được inject**, giúp test kiểm soát thời gian.

`Optional<OrderSnapshot>` trong interface `findById` phải được implementation thật trả **không null**; dùng `Optional.empty()` khi không tìm thấy. Không viết fake adapter trả `null` rồi nhầm lỗi của contract với lỗi Mockito.

## 6. Implementation thật để kiểm thử

`CancelOrderService` là SUT. Nếu tách file `CancelOrderService.java` riêng, bắt đầu bằng `package example.cancellation;`, rồi đặt các import trước khai báo class.

~~~java
import java.time.Clock;
import java.util.Objects;
import java.util.Optional;

public final class CancelOrderService {
    private final OrderLookup orders;
    private final RefundPort refunds;
    private final CancellationStore store;
    private final CancellationPublisher publisher;
    private final Clock clock;

    public CancelOrderService(
            OrderLookup orders,
            RefundPort refunds,
            CancellationStore store,
            CancellationPublisher publisher,
            Clock clock) {
        this.orders = Objects.requireNonNull(orders);
        this.refunds = Objects.requireNonNull(refunds);
        this.store = Objects.requireNonNull(store);
        this.publisher = Objects.requireNonNull(publisher);
        this.clock = Objects.requireNonNull(clock);
    }

    public CancelOutcome cancel(CancelRequest request) {
        if (request == null
                || request.orderId() == null
                || request.orderId().isBlank()
                || request.reason() == null
                || request.reason().isBlank()) {
            throw new IllegalArgumentException(
                "Thông tin hủy đơn không hợp lệ"
            );
        }

        String orderId = request.orderId().trim();
        String reason = request.reason().trim();

        Optional<OrderSnapshot> found =
            orders.findById(orderId);

        if (found.isEmpty()) {
            return new CancelOutcome(
                orderId, CancelStatus.NOT_FOUND, 0L
            );
        }

        OrderSnapshot order = found.get();

        if (order.state() == OrderState.CANCELLED) {
            return new CancelOutcome(
                orderId, CancelStatus.ALREADY_CANCELLED, 0L
            );
        }

        if (order.state() == OrderState.SHIPPED) {
            return new CancelOutcome(
                orderId, CancelStatus.NOT_CANCELLABLE, 0L
            );
        }

        if (order.paidMinorUnits() <= 0L) {
            throw new IllegalStateException(
                "Số tiền hoàn không hợp lệ"
            );
        }

        long amount = order.paidMinorUnits();
        if (!refunds.refund(orderId, amount)) {
            return new CancelOutcome(
                orderId, CancelStatus.REFUND_DECLINED, 0L
            );
        }

        store.save(new CancelledRecord(
            orderId, reason, amount
        ));

        publisher.publish(new OrderCancelledEvent(
            orderId, reason, amount, clock.instant()
        ));

        return new CancelOutcome(
            orderId, CancelStatus.CANCELLED, amount
        );
    }
}
~~~

Bài này giả định `OrderSnapshot.state()` thuộc ba giá trị enum đã nêu, và lookup cung cấp snapshot phù hợp orderId; để đơn giản hóa, service chưa đối chiếu `found.get().orderId()` với key được hỏi. Nếu hợp đồng của dự án yêu cầu bảo vệ trước dữ liệu lookup sai ID/null state, bổ sung validation và test riêng thay vì tự mặc định adapter không bao giờ sai.

**Cảnh báo tính toàn vẹn nghiệp vụ:** `refunds.refund(...)` được gọi **trước** `store.save(...)` và `publisher.publish(...)`. Nếu save hoặc publish lỗi, refund có thể đã diễn ra. Unit test chỉ chứng minh **thứ tự lời gọi trong một SUT đồng bộ**, không chứng minh compensating transaction/outbox hay hoàn tiền exactly-once. Review phải đánh dấu đây là **rủi ro kiến trúc**, không gọi một bộ mock test là bằng chứng hệ thống giao dịch an toàn.

## 7. Một bài test xanh nhưng yếu: cách review phát hiện nhanh

Ví dụ cố ý sai mục tiêu:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import org.junit.jupiter.api.Test;

class WeakCancelOrderTest {
    @Test
    void cancelSuccessful() {
        CancelOrderService service =
            mock(CancelOrderService.class);

        CancelRequest request =
            new CancelRequest("ORD-17", "customer");

        CancelOutcome expected = new CancelOutcome(
            "ORD-17", CancelStatus.CANCELLED, 5_000L
        );

        when(service.cancel(request)).thenReturn(expected);

        assertEquals(expected, service.cancel(request));
        verify(service).cancel(request);
    }
}
~~~

Test này có thể xanh ngay cả khi implementation `CancelOrderService.cancel(...)` **xóa mất lệnh refund hoặc lưu hủy**, vì **không có dòng implementation nào được chạy**. Test chỉ kiểm tra Mockito trả đúng giá trị do chính test thiết lập.

Chấm thử:

| Tiêu chí | Điểm | Bằng chứng |
| --- | --- | --- |
| Rõ ràng | 1/2 | Có tên thành công và expected, nhưng không thấy điều kiện có đơn hay refund. |
| Cô lập | 0/2 | Mock **chính SUT** thay vì dependency; không còn unit code để kiểm tra. |
| Phát hiện lỗi | 0/2 | Không nhạy với bug trong logic `cancel`. |

**Sửa có ý nghĩa:** tạo `CancelOrderService` thật với `OrderLookup`, `RefundPort`, `CancellationStore` và `CancellationPublisher` mock; dùng `Clock.fixed(...)` để không lệ thuộc thời gian thật. Sau đó assert output **và** xác minh các tác động nghiệp vụ.

Một test khác cũng yếu dù đã có SUT thật:

~~~java
// Anti-pattern: assertion quá yếu cho kịch bản refund.
CancelOutcome result = service.cancel(request);
assertNotNull(result);
~~~

Nếu service trả `REFUND_DECLINED` thay vì `CANCELLED`, test vẫn pass. **Có chạy SUT thật là điều kiện cần, chưa phải điều kiện đủ.**

## 8. Viết lại happy path: rõ Given–When–Then và cô lập đúng

Một lớp test với JUnit Jupiter và MockitoExtension:

~~~java
package example.cancellation;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.Optional;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class CancelOrderServiceHappyPathTest {
    @Mock OrderLookup orders;
    @Mock RefundPort refunds;
    @Mock CancellationStore store;
    @Mock CancellationPublisher publisher;

    private CancelOrderService service;

    private final Instant now =
        Instant.parse("2026-01-10T10:00:00Z");

    @BeforeEach
    void setUp() {
        Clock clock = Clock.fixed(now, ZoneOffset.UTC);
        service = new CancelOrderService(
            orders, refunds, store, publisher, clock
        );
    }

    @Test
    void daThanhToanVaRefundDuocThiHuyLuuVaPhatEvent() {
        // GIVEN — chỉ khai báo những phản hồi nhánh thành công cần.
        when(orders.findById("ORD-17"))
            .thenReturn(Optional.of(new OrderSnapshot(
                "ORD-17", OrderState.CONFIRMED, 5_000L
            )));
        when(refunds.refund("ORD-17", 5_000L))
            .thenReturn(true);

        // WHEN — SUT thật, reason có khoảng trắng để kiểm tra trim.
        CancelOutcome actual = service.cancel(
            new CancelRequest(" ORD-17 ", " customer asked ")
        );

        // THEN — cả kết quả và tác động quan trọng.
        assertEquals(
            new CancelOutcome(
                "ORD-17", CancelStatus.CANCELLED, 5_000L
            ),
            actual
        );
        verify(refunds).refund("ORD-17", 5_000L);
        verify(store).save(new CancelledRecord(
            "ORD-17", "customer asked", 5_000L
        ));
        verify(publisher).publish(new OrderCancelledEvent(
            "ORD-17", "customer asked", 5_000L, now
        ));
    }
}
~~~

Bài test mạnh ở chỗ:

- **SUT thật:** `new CancelOrderService(...)`, không mock `cancel`.
- **Stub cụ thể:** refund đúng `5_000L`, không dùng `anyLong()` che lỗi tính tiền.
- **Input phân biệt:** request có khoảng trắng; kỳ vọng normalized ID/reason.
- **Clock cố định:** event timestamp luôn bằng `now` dù chạy trên máy khác.
- **Output và side effect:** cả kết quả caller nhận được và lệnh refund/lưu/phát sự kiện đều được kiểm tra.

Bộ test mới **không cần spy**, không cần static mocking, không gọi dịch vụ payment thật và không sleep. Đây là điểm xuất phát hợp lý cho review các nhánh tiếp theo.

## 9. Cấu hình test tối thiểu, không mang stubbing từ kịch bản này sang kịch bản khác

Một bài review cần xem đặc biệt kỹ `@BeforeEach`. Dạng sau dễ gây nhiễu:

~~~java
@BeforeEach
void setUp() {
    service = new CancelOrderService(
        orders, refunds, store, publisher, clock
    );

    // Cấu hình cho happy path nhưng bị áp vào mọi test:
    when(orders.findById("ORD-17"))
        .thenReturn(Optional.of(
            new OrderSnapshot(
                "ORD-17", OrderState.CONFIRMED, 5_000L
            )
        ));
    when(refunds.refund("ORD-17", 5_000L))
        .thenReturn(true);
}
~~~

Test “request không hợp lệ” sẽ không gọi `orders`; test “không tìm thấy” không gọi refund. Dưới strict stubbing, các stub thừa có thể gây `UnnecessaryStubbingException`. **Không giải quyết bằng việc đánh dấu mọi stub `lenient()`.**

Gợi ý fixture cân bằng:

~~~java
private CancelRequest validRequest() {
    return new CancelRequest(
        " ORD-17 ", " customer asked "
    );
}

private void givenConfirmedOrder(long paidMinorUnits) {
    when(orders.findById("ORD-17"))
        .thenReturn(Optional.of(
            new OrderSnapshot(
                "ORD-17", OrderState.CONFIRMED, paidMinorUnits
            )
        ));
}
~~~

Helper trên phù hợp khi nhiều test dùng cùng một trạng thái và key; nhưng **không gọi** trong test `NOT_FOUND` hoặc `ALREADY_CANCELLED`. Các test đó cần stub đúng trạng thái khác. Cùng lắm lặp vài dòng khi tiền điều kiện quyết định nhánh cần thể hiện rõ.

`@BeforeEach` chỉ nên dựng SUT và các đối tượng có trạng thái ổn định như `Clock.fixed(...)`; các stubbing phục vụ nhánh nên nằm tại bài test cụ thể hoặc helper `given...` có tên rõ nghĩa.

## 10. Ma trận review coverage theo **hợp đồng**, không theo số test

Một suite cần bao phủ các nhánh có tác động khác nhau. Ma trận dành cho `CancelOrderService`:

| Kịch bản | Stub tối thiểu | Output/exception | Tương tác phải kiểm tra |
| --- | --- | --- | --- |
| Request `null` hoặc orderId/reason trắng | Không stub | `IllegalArgumentException` | Không gọi bất kỳ cổng nào. |
| Không tìm thấy đơn | Lookup trả `Optional.empty()` | `NOT_FOUND` | Không refund/save/publish. |
| Đã hủy | Lookup trả `CANCELLED` | `ALREADY_CANCELLED` | Không refund lần nữa. |
| Đã gửi hàng | Lookup trả `SHIPPED` | `NOT_CANCELLABLE` | Không refund/save/publish. |
| Số tiền đã trả `0`/âm | Lookup trả `CONFIRMED` với tiền sai | `IllegalStateException` | Không refund/save/publish. |
| Refund từ chối | Lookup trả `CONFIRMED`, refund trả `false` | `REFUND_DECLINED` | Không save/publish. |
| Refund lỗi hạ tầng | Lookup có đơn, refund ném exception | Exception lan ra | Không save/publish. |
| Save lỗi | Lookup/refund thành công; store ném exception | Exception lan ra | Không publish. |
| Publish lỗi | Lookup/refund/save thành công; publisher ném exception | Exception lan ra | Save **đã được gọi**. |
| Thành công | Lookup có đơn, refund `true` | `CANCELLED` với tổng đúng | Refund một lần, save và event đúng payload/thời gian. |

Ma trận buộc người review hỏi: **“Bài test này bảo vệ bất biến nào?”** Nếu một tình huống khác nhau về nghiệp vụ chỉ được test bằng cùng một `assertNotNull(...)`, chưa đủ bằng chứng.

## 11. Bộ test mẫu sau khi rà soát

Đây là lớp mở rộng happy path, sử dụng cùng các kiểu Java 17 ở mục 5–6. Trong dự án thực, nên chọn **một bộ test cuối cùng**, không cần giữ lại cả bản happy path riêng và bản đầy đủ trùng lặp.

~~~java
package example.cancellation;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.doThrow;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.Optional;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class CancelOrderServiceTest {
    @Mock OrderLookup orders;
    @Mock RefundPort refunds;
    @Mock CancellationStore store;
    @Mock CancellationPublisher publisher;

    private final Instant now =
        Instant.parse("2026-01-10T10:00:00Z");

    private CancelOrderService service;

    @BeforeEach
    void setUp() {
        service = new CancelOrderService(
            orders,
            refunds,
            store,
            publisher,
            Clock.fixed(now, ZoneOffset.UTC)
        );
    }

    private CancelRequest validRequest() {
        return new CancelRequest(
            " ORD-17 ", " customer asked "
        );
    }

    private void givenOrder(
            OrderState state, long amount) {
        when(orders.findById("ORD-17"))
            .thenReturn(Optional.of(
                new OrderSnapshot("ORD-17", state, amount)
            ));
    }

    @Test
    void requestSaiThiKhongGoiCongNgoai() {
        assertThrows(
            IllegalArgumentException.class,
            () -> service.cancel(
                new CancelRequest("ORD-17", "  ")
            )
        );

        verifyNoInteractions(
            orders, refunds, store, publisher
        );
    }

    @Test
    void khongTimThayThiKhongRefund() {
        when(orders.findById("ORD-17"))
            .thenReturn(Optional.empty());

        CancelOutcome result =
            service.cancel(validRequest());

        assertEquals(
            new CancelOutcome(
                "ORD-17", CancelStatus.NOT_FOUND, 0L
            ),
            result
        );
        verifyNoInteractions(refunds, store, publisher);
    }

    @Test
    void daHuyThiKhongRefundLanHai() {
        givenOrder(OrderState.CANCELLED, 5_000L);

        CancelOutcome result =
            service.cancel(validRequest());

        assertEquals(
            new CancelOutcome(
                "ORD-17", CancelStatus.ALREADY_CANCELLED, 0L
            ),
            result
        );
        verifyNoInteractions(refunds, store, publisher);
    }

    @Test
    void daGiaoHangThiKhongDuocHuy() {
        givenOrder(OrderState.SHIPPED, 5_000L);

        CancelOutcome result =
            service.cancel(validRequest());

        assertEquals(
            new CancelOutcome(
                "ORD-17", CancelStatus.NOT_CANCELLABLE, 0L
            ),
            result
        );
        verifyNoInteractions(refunds, store, publisher);
    }

    @Test
    void tienDaTraKhongHopLeThiKhongRefund() {
        givenOrder(OrderState.CONFIRMED, 0L);

        assertThrows(
            IllegalStateException.class,
            () -> service.cancel(validRequest())
        );
        verifyNoInteractions(refunds, store, publisher);
    }

    @Test
    void refundTuChoiThiKhongLuuKhongPhatEvent() {
        givenOrder(OrderState.CONFIRMED, 5_000L);
        when(refunds.refund("ORD-17", 5_000L))
            .thenReturn(false);

        CancelOutcome result =
            service.cancel(validRequest());

        assertEquals(
            new CancelOutcome(
                "ORD-17", CancelStatus.REFUND_DECLINED, 0L
            ),
            result
        );
        verifyNoInteractions(store, publisher);
    }

    @Test
    void refundNemExceptionThiKhongLuuKhongPhatEvent() {
        givenOrder(OrderState.CONFIRMED, 5_000L);
        when(refunds.refund("ORD-17", 5_000L))
            .thenThrow(
                new RefundUnavailableException("Provider down")
            );

        RefundUnavailableException thrown = assertThrows(
            RefundUnavailableException.class,
            () -> service.cancel(validRequest())
        );

        assertEquals("Provider down", thrown.getMessage());
        verifyNoInteractions(store, publisher);
    }

    @Test
    void saveNemExceptionThiKhongPhatEvent() {
        givenOrder(OrderState.CONFIRMED, 5_000L);
        when(refunds.refund("ORD-17", 5_000L))
            .thenReturn(true);

        doThrow(new StorageUnavailableException("DB down"))
            .when(store).save(new CancelledRecord(
                "ORD-17", "customer asked", 5_000L
            ));

        StorageUnavailableException thrown = assertThrows(
            StorageUnavailableException.class,
            () -> service.cancel(validRequest())
        );

        assertEquals("DB down", thrown.getMessage());
        verifyNoInteractions(publisher);
    }

    @Test
    void publishNemExceptionThiSaveDaDuocYeuCau() {
        givenOrder(OrderState.CONFIRMED, 5_000L);
        when(refunds.refund("ORD-17", 5_000L))
            .thenReturn(true);

        doThrow(new PublishUnavailableException("Broker down"))
            .when(publisher).publish(new OrderCancelledEvent(
                "ORD-17", "customer asked", 5_000L, now
            ));

        PublishUnavailableException thrown = assertThrows(
            PublishUnavailableException.class,
            () -> service.cancel(validRequest())
        );

        assertEquals("Broker down", thrown.getMessage());

        // Không khẳng định đã commit DB hoặc đã rollback.
        verify(store).save(new CancelledRecord(
            "ORD-17", "customer asked", 5_000L
        ));
    }

    @Test
    void refundDuocThiLuuPhatEventVaTraCancelled() {
        givenOrder(OrderState.CONFIRMED, 5_000L);
        when(refunds.refund("ORD-17", 5_000L))
            .thenReturn(true);

        CancelOutcome actual =
            service.cancel(validRequest());

        assertEquals(
            new CancelOutcome(
                "ORD-17", CancelStatus.CANCELLED, 5_000L
            ),
            actual
        );
        verify(refunds).refund("ORD-17", 5_000L);
        verify(store).save(new CancelledRecord(
            "ORD-17", "customer asked", 5_000L
        ));
        verify(publisher).publish(new OrderCancelledEvent(
            "ORD-17", "customer asked", 5_000L, now
        ));
    }
}
~~~

**Nhận xét review của bộ test trên:**

- Mỗi test gọi **`CancelOrderService.cancel(...)` trên SUT thật**.
- Có **một fixture chung tối thiểu**: wiring và clock cố định; mỗi test tạo stubbing theo nhánh.
- `givenOrder(...)` chỉ stub lookup; không tự thêm refund `true` cho những test cần trả `false` hoặc ném exception.
- Nhánh “không tìm thấy”, “đã hủy” và “đã gửi hàng” đều cấm refund, store, publisher.
- Exception ở method `void` dùng `doThrow(...)`; không viết `when(store.save(...))` vì method đó không có return value.
- `verify(refunds).refund(...)` dùng có chủ đích: **số lần/amount hoàn tiền** là rủi ro nghiệp vụ cần bảo vệ.
- Clock cố định giúp event có expected `Instant` chính xác; test không đo khoảng thời gian hay `Thread.sleep`.

Đây là **mẫu để người học review**, không phải bộ kiểm chứng toàn bộ sản phẩm production. Nếu thực tế refund mang trạng thái “chưa xác định kết quả”, hoặc cancellation có nhiều bước giao dịch, hợp đồng phải được mở rộng và test điều chỉnh tương ứng.

## 12. Khả năng phát hiện lỗi: tưởng tượng các mutation có ý nghĩa

Một cách kiểm tra test có *thực sự bảo vệ logic* là đặt câu hỏi giả định ngược:

> “Nếu ai đó sửa một dòng production sai về nghiệp vụ, test nào sẽ đỏ?”

| Mutation giả định trên `CancelOrderService` | Test có thể phát hiện | Loại bằng chứng |
| --- | --- | --- |
| Bỏ `request.reason().isBlank()` validation | `requestSaiThiKhongGoiCongNgoai`. | Exception + cấm cổng ngoài. |
| Không trim orderId | Test lookup stub `"ORD-17"` và kiểm tra output; happy path. | Dữ liệu phân biệt. |
| Hủy đơn `SHIPPED` | `daGiaoHangThiKhongDuocHuy`. | Status + không refund. |
| Hoàn tiền lần nữa cho đơn `CANCELLED` | `daHuyThiKhongRefundLanHai`. | Negative verification. |
| Hoàn số tiền `4_000` thay vì `5_000` | Happy path với stub cụ thể + `verify(refunds)`. | Interaction argument. |
| Refund trả `false` nhưng vẫn save | `refundTuChoiThiKhongLuuKhongPhatEvent`. | Negative verification. |
| Save lỗi nhưng vẫn publish | `saveNemExceptionThiKhongPhatEvent`. | Exception + negative verification. |
| Quên gọi publisher | Happy path `verify(publisher)`. | Interaction quan trọng. |
| Publish event với reason chưa trim | Happy path `verify(publisher).publish(expected)`. | Payload theo giá trị record. |
| Sử dụng `Instant.now()` thay clock inject | Happy path expected event timestamp `now`; có thể fail. | Kiểm soát thời gian. |
| Nuốt lỗi refund và trả `CANCELLED` | `refundNemExceptionThiKhongLuuKhongPhatEvent`. | Exception + side effect. |

Bảng này không đồng nghĩa **đã chạy mutation testing**. Đây là **mutation review thủ công**: người đọc dự đoán cách test phản ứng nếu implementation sai. Nếu có công cụ như PIT trong dự án, có thể kiểm chứng thực tế bằng workflow riêng. Không nên dùng kết quả lý thuyết để tuyên bố đã chạy mutation tool.

### “Có coverage” không đồng nghĩa “bắt được bug”

Một test chạy qua `if (order.state() == SHIPPED)` có thể đạt line/branch coverage, nhưng nếu chỉ `assertNotNull(result)` thì một status sai vẫn có thể lọt. **Coverage cho biết code nào đã chạy; khả năng phát hiện lỗi phụ thuộc vào assertion và oracle của test.**

Không nên chạy cả suite hoặc build trong bước viết bài này; khi áp dụng thực tế, test reports/mutation results sẽ là **bằng chứng bổ sung**, không thay thế việc đọc hợp đồng.

## 13. Độ rõ ràng: đặt tên, dữ liệu và mức trừu tượng hóa vừa đủ

So sánh:

~~~java
// Quá mơ hồ:
@Test
void test1() {
    prepare(1, true, false);
    runAndCheck(4);
}
~~~

với:

~~~java
@Test
void refundTuChoiThiKhongLuuKhongPhatEvent() {
    givenOrder(OrderState.CONFIRMED, 5_000L);
    when(refunds.refund("ORD-17", 5_000L))
        .thenReturn(false);

    CancelOutcome result = service.cancel(validRequest());

    assertEquals(CancelStatus.REFUND_DECLINED, result.status());
    verifyNoInteractions(store, publisher);
}
~~~

Bản thứ hai dài hơn một chút nhưng người review thấy đầy đủ **Given (đơn đã thanh toán, refund false)**, **When (cancel)** và **Then (không lưu/không publish)**. Helper có tên `givenOrder` minh bạch hơn `prepare(1, true, false)`.

Một số cách cải thiện:

1. **Tên test = hoàn cảnh + hành vi mong đợi**, không chỉ “shouldWork”.
2. **Dữ liệu có tính phân biệt:** `5_000L` cho tiền refund, `ORD-17` cho ID, reason có khoảng trắng để kiểm tra trim.
3. **Không giấu Act** vào helper `executeAndAssertEverything()`.
4. **Assertions quan trọng ở ngay test**, thay vì chỉ dùng một helper `verifyStandardThings()` không rõ nội dung.
5. **Trích wiring và fixture ổn định**, nhưng giữ những stub quyết định nhánh tại test hoặc helper ngắn.

Không cố áp dụng DRY đến mức xóa mọi câu `when(...)`. Bộ test là tài liệu thực thi, cần tự giải thích được.

## 14. Độ cô lập: không chỉ là có `@Mock`

**Độ cô lập** có nhiều tầng:

| Yếu tố | Rủi ro | Thực hành tốt |
| --- | --- | --- |
| **Object under test** | Mock chính SUT, không thực thi logic. | Tạo SUT thật bằng constructor/`@InjectMocks` có kiểm soát. |
| **I/O** | Gọi HTTP/DB/broker thật ngoài mục tiêu unit test. | Mock interface ở ranh giới; integration test adapter riêng. |
| **Thời gian** | `Instant.now()`/`Thread.sleep(...)` gây sai khác. | Inject `Clock` hoặc scheduler giả khi contract cần thời gian. |
| **Random/UUID** | Mỗi lần chạy dữ liệu khác nhau làm expected khó đoán. | Inject nguồn ID, dùng seed/fake phù hợp mục tiêu. |
| **Thread** | Verify trước khi callback hoàn tất; task rò sau test. | Chờ future/latch hoặc executor điều khiển được; cleanup. |
| **Test order** | Bài A tạo state khiến bài B pass/fail. | Fixture mới mỗi test, không dựa thứ tự. |
| **Global/static** | MockedStatic, singleton cache, system properties rò state. | Scope rõ và `try-with-resources`/restore trong `finally`. |
| **Spring context** | `@Mock` local không thay bean SUT dùng. | Dùng bean override đúng phiên bản, hoặc JUnit + Mockito thuần. |

Trong ví dụ, tất cả cổng ra ngoài là mock tạo riêng cho từng lượt test, còn `Clock.fixed(...)` là nguồn thời gian bất biến. **Không có network, database, broker hoặc sleep thật**.

Tuy nhiên, **cô lập không phải xóa hết logic của collaborator**. Nếu mục tiêu là kiểm tra HTTP adapter xây request, **chính adapter phải chạy thật** với test server/contract harness thích hợp; mock adapter sẽ làm test vô nghĩa. Xác định SUT trước khi xác định thứ được thay.

## 15. Chọn mock, stub, fake, spy dựa trên điều cần kiểm tra

| Test double | Điểm mạnh | Nên dùng khi | Dấu hiệu lạm dụng |
| --- | --- | --- | --- |
| **Stub** (có thể là Mockito mock chỉ được stubbing) | Cung cấp dữ liệu xác định. | Lookup trả `Optional.of(...)`, refund trả `false`. | Test chỉ gọi stub rồi assert giá trị do test tự đặt. |
| **Mock** | Ghi nhận interaction để `verify`, `ArgumentCaptor`. | Cần chứng minh không refund hoặc lưu/publish đúng payload. | Verify mọi lời gọi nội bộ, làm test giòn. |
| **Fake** | Implementation nhẹ có state, thường in-memory. | Muốn assert trạng thái cuối hoặc cần nhiều thao tác đọc/ghi kết hợp. | Fake mô phỏng cả database production phức tạp. |
| **Spy** | Chạy implementation thật với khả năng chặn vài lời gọi. | Mã legacy có partial mock thật sự cần thiết, được kiểm soát. | Spy chính SUT rồi stub method đang kiểm tra. |

Ví dụ một fake lưu bản ghi:

~~~java
import java.util.ArrayList;
import java.util.List;

final class InMemoryCancellationStore
        implements CancellationStore {
    private final List<CancelledRecord> saved =
        new ArrayList<>();

    @Override
    public void save(CancelledRecord record) {
        saved.add(record);
    }

    List<CancelledRecord> savedRecords() {
        return List.copyOf(saved);
    }
}
~~~

Test sử dụng fake mới mỗi lượt:

~~~java
InMemoryCancellationStore fakeStore =
    new InMemoryCancellationStore();

CancelOrderService service = new CancelOrderService(
    orders, refunds, fakeStore, publisher,
    Clock.fixed(now, ZoneOffset.UTC)
);

// Sau Arrange + service.cancel(validRequest()) thành công:
assertEquals(
    List.of(new CancelledRecord(
        "ORD-17", "customer asked", 5_000L
    )),
    fakeStore.savedRecords()
);
~~~

Đây là **đoạn trích thuộc một test đã được chuẩn bị mock `orders/refunds/publisher` và `now`**, không phải file chạy độc lập. Nó cho phép kiểm tra **state của fake**, không chứng minh SQL/transaction thật.

Với một method `save(...)` và record có `equals`, mock `verify(store).save(expected)` có thể đơn giản hơn fake. Không cần tạo fake chỉ để thể hiện mình biết nhiều loại test double.

## 16. Tương tác và `ArgumentCaptor`: đủ để bảo vệ contract

Trong happy path, vì `CancelledRecord` và `OrderCancelledEvent` đều là `record`, verification với expected value tương đối rõ:

~~~java
verify(store).save(new CancelledRecord(
    "ORD-17", "customer asked", 5_000L
));

verify(publisher).publish(new OrderCancelledEvent(
    "ORD-17", "customer asked", 5_000L, now
));
~~~

Khi payload có nhiều trường thay đổi, timestamp hoặc không có `equals` thích hợp, `ArgumentCaptor` giúp đọc dữ liệu được SUT tạo.

~~~java
import static org.junit.jupiter.api.Assertions.assertAll;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.verify;

import org.mockito.ArgumentCaptor;

// Đặt sau khi service.cancel(validRequest()) hoàn tất thành công:
ArgumentCaptor<OrderCancelledEvent> captor =
    ArgumentCaptor.forClass(OrderCancelledEvent.class);

verify(publisher).publish(captor.capture());

OrderCancelledEvent event = captor.getValue();
assertAll(
    () -> assertEquals("ORD-17", event.orderId()),
    () -> assertEquals("customer asked", event.reason()),
    () -> assertEquals(5_000L, event.refundMinorUnits()),
    () -> assertEquals(now, event.occurredAt())
);
~~~

Đây là **phương án thay thế** cho `verify(publisher).publish(expectedEvent)`, không bắt buộc dùng cả hai. Captor đọc invocation trên **mock publisher** sau khi SUT thật chạy, không “tự bắt” dữ liệu từ phương thức production.

### Có cần `InOrder`?

Nếu hợp đồng yêu cầu **không publish trước khi yêu cầu lưu**, có thể viết một test chuyên biệt:

~~~java
import static org.mockito.Mockito.inOrder;

import org.mockito.InOrder;

// Sau khi đã gọi SUT ở happy path:
InOrder order = inOrder(store, publisher);
order.verify(store).save(new CancelledRecord(
    "ORD-17", "customer asked", 5_000L
));
order.verify(publisher).publish(new OrderCancelledEvent(
    "ORD-17", "customer asked", 5_000L, now
));
~~~

Nhưng đừng luôn ép toàn bộ thứ tự `lookup → refund → save → publish` chỉ để test “chặt”. Khi nghiệp vụ cho phép đọc/caching thay đổi mà kết quả không đổi, những verification thừa khiến refactor hợp lệ làm test đỏ.

**Số lần refund** có ý nghĩa tài chính; việc `verify(refunds).refund("ORD-17", 5_000L)` ở happy path và `verifyNoInteractions(refunds)` ở nhánh đã hủy là có cơ sở. Điều này khác với đếm số lần gọi getter hoặc logger.

## 17. Argument matcher và default answer: test có thể xanh giả thế nào?

Trong Mockito, nhiều kiểu primitive nhận default value khi chưa stub, ví dụ `boolean` là `false`. Nếu quên:

~~~java
when(refunds.refund("ORD-17", 5_000L))
    .thenReturn(false);
~~~

thì test `REFUND_DECLINED` vẫn có thể pass do default `false` — dù phần Arrange không nói rõ “provider từ chối”. Vì vậy, **ghi stub cụ thể** giúp kịch bản tự mô tả. Kiểm tra đủ kết quả và tương tác để không dựa vào tình cờ.

Matcher quá rộng cũng có thể làm test bỏ lọt sai lệch:

~~~java
import static org.mockito.ArgumentMatchers.anyLong;
import static org.mockito.ArgumentMatchers.anyString;

// Rủi ro nếu amount phải đúng:
when(refunds.refund(anyString(), anyLong()))
    .thenReturn(true);
~~~

Nếu service vô tình refund `4_000L` thay vì `5_000L`, stub vẫn trả `true`. Nếu test chỉ assert status `CANCELLED`, lỗi amount có thể lọt. Trong test nghiệp vụ hoàn tiền, ưu tiên:

~~~java
when(refunds.refund("ORD-17", 5_000L))
    .thenReturn(true);

verify(refunds).refund("ORD-17", 5_000L);
~~~

Khi cần matcher, phải tuân thủ quy tắc tất cả tham số cùng lời gọi dùng matcher:

~~~java
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.ArgumentMatchers.anyString;

// Nếu test không quan tâm orderId nhưng cần đúng tiền:
when(refunds.refund(anyString(), eq(5_000L)))
    .thenReturn(true);
~~~

**Không** viết `when(refunds.refund(anyString(), 5_000L))` trộn matcher/literal. Và không dùng matcher như một giá trị nghiệp vụ để dựng `CancelRequest`.

## 18. Strict stubbing, lifecycle và setup dùng chung

`MockitoExtension` cung cấp lifecycle quản lý `@Mock` trong JUnit Jupiter. Với strict stubbing, Mockito có thể phát hiện:

| Triệu chứng | Ý nghĩa thường gặp | Cách sửa ưu tiên |
| --- | --- | --- |
| `UnnecessaryStubbingException` | Stub đã khai báo nhưng nhánh test không dùng. | Xóa hoặc chuyển stub từ `@BeforeEach` vào đúng test. |
| `PotentialStubbingProblem` | Lời gọi tới mock có đối số không phù hợp với stubbing trong điều kiện strictness. | Kiểm tra ID, amount, method/overload, đúng mock được inject. |
| `Wanted but not invoked` | `verify(...)` kỳ vọng invocation chưa quan sát thấy. | Xem SUT dừng nhánh nào, wiring, hoặc async completion. |
| `InvalidUseOfMatchersException` | Dùng matcher sai ngữ cảnh hoặc trộn literal/matcher. | Dùng `eq(...)` hoặc bỏ matcher không cần. |
| `NoInteractionsWanted` | Cổng bị cấm thực sự đã nhận invocation. | Phân biệt bug production với verification quá rộng. |

Ví dụ **đáng tránh**:

~~~java
@BeforeEach
void prepareAll() {
    // Dù test invalid input không dùng các stub dưới:
    when(orders.findById("ORD-17"))
        .thenReturn(Optional.of(...));
    when(refunds.refund("ORD-17", 5_000L))
        .thenReturn(true);
}
~~~

`Optional.of(...)` ở trên là ký hiệu rút gọn để minh họa cấu hình dùng chung, **không phải Java có thể biên dịch nguyên xi**; hãy thay bằng `OrderSnapshot` thật nếu tự chạy ví dụ. Cách sửa là bỏ các stub khỏi `prepareAll`, không đánh dấu tất cả `lenient()` hoặc `Mockito.reset(mock)` sau mỗi test.

### `@InjectMocks` và Spring không đồng nghĩa mock SUT

`@InjectMocks CancelOrderService service` thường nhằm khởi tạo/inject một **SUT thật** bằng mock dependency; nó **khác** `@Mock CancelOrderService service`. Dùng constructor tường minh khi cần thấy rõ dependency và `Clock.fixed(...)` được inject đúng.

Trong `@SpringBootTest`, `@Mock` local không tự thay thế Spring bean; cơ chế bean override như `@MockitoBean` (Spring Framework 6.2+) hoặc API cũ tùy phiên bản được dùng khi kiểm thử context. **Không mock chính bean service nếu mục tiêu là business logic của service.** Nếu SUT là controller, mock service như một dependency lại có thể hoàn toàn phù hợp.

## 19. Review các trường hợp bất đồng bộ và lỗi tài nguyên

Một bộ test đồng bộ tốt không tự bảo đảm an toàn khi service chuyển sang `CompletionStage` hoặc worker thread. Khi review test async, hỏi:

- **Có future/completion signal** thể hiện toàn bộ công việc được kiểm thử hay không?
- `verifyNoInteractions(...)` có chạy **sau** khi workflow kết thúc, thay vì sau `submit(...)` khi callback chưa có cơ hội chạy?
- Có `Thread.sleep(...)` tùy ý dùng để “đợi worker” không?
- Có executor/thread/socket/global mock còn hoạt động sau khi test kết thúc không?
- Có timeout **giới hạn việc đợi** nhằm tránh treo, không coi wall-clock là business oracle?
- Có yêu cầu kiểm tra interleaving/race thật hay chỉ logic async? Fake executor không tự chứng minh thread safety.

Khung chờ hoàn tất đúng ý:

~~~java
import java.util.concurrent.TimeUnit;

// Chỉ là minh họa cho một SUT async khác có hợp đồng này:
CancelOutcome actual = asyncService.cancelAsync(request)
    .toCompletableFuture()
    .get(2, TimeUnit.SECONDS);

// Khi future đại diện toàn bộ workflow đã hoàn tất:
assertEquals(CancelStatus.CANCELLED, actual.status());
verify(publisher).publish(expectedEvent);
~~~

`asyncService`, `request` và `expectedEvent` thuộc fixture async **riêng**, không phải các biến đã khai báo trong `CancelOrderService` đồng bộ ở mục 6.

Nếu future chỉ xác nhận “đã tiếp nhận request” nhưng event vẫn chạy *fire-and-forget*, `get(...)` của future đó **chưa đủ** để kết luận không còn tương tác phía sau. Hãy thiết kế tín hiệu hoàn tất thích hợp hoặc inject executor/scheduler điều khiển được.

### Cleanup phải hoạt động cả khi assertion fail

Với pool thật:

~~~java
ExecutorService pool = Executors.newSingleThreadExecutor();
try {
    // Điều phối worker bằng Future/CountDownLatch có timeout.
    // Assert sau khi workflow được xác nhận đã hoàn tất.
} finally {
    pool.shutdownNow();
}
~~~

Đây là **khung minh họa**, yêu cầu import `java.util.concurrent.ExecutorService` và `Executors` khi dùng. Trong các test thực, có thể cần giải phóng latch trong `finally` và `awaitTermination(...)` có giới hạn; không để thread nền ảnh hưởng test tiếp theo.

## 20. Ranh giới phát hiện lỗi của unit test và nguy cơ hệ thống

Đừng tuyên bố một unit test cho `CancelOrderService` đã xác minh hoàn tiền thực hoặc transaction thật chỉ vì mọi mock đều được gọi đúng. Phân biệt:

| Rủi ro | Unit test Mockito có thể chứng minh | Test bổ sung cần thiết |
| --- | --- | --- |
| Service hoàn nhầm tiền dù đơn `CANCELLED` | Không gọi mock refund ở nhánh này. | Kiểm tra idempotency/cạnh tranh khi nhiều request đồng thời. |
| Service gửi sai amount | Argument của `RefundPort.refund` đúng với trạng thái được cấp. | Contract của payment provider: units, request ID, status/error mapping. |
| Refund thành công nhưng DB save thất bại | Exception lan ra, không publish tiếp trong luồng sync mẫu. | Transaction/saga/compensation/reconciliation theo kiến trúc thật. |
| Lưu thành công nhưng broker lỗi | Java mock đã nhận `save`, publisher mock ném lỗi. | Outbox và retry/consumer contract nếu kiến trúc yêu cầu. |
| Timestamp event không đúng | `Clock.fixed` + verify payload timestamp. | Serializer/timezone/schema ở adapter/event contract. |
| HTTP endpoint trả mã sai | Logic service trả đúng `CancelStatus`. | Controller/MVC test với mapping thật. |
| Duplicate event khi retry | SUT được gọi một lần; chỉ quan sát số invocation trong test đó. | Idempotent publisher/consumer + integration/load/concurrency tests. |

Ranh giới là **nguyên tắc đánh giá chứng cứ**: test chỉ chứng minh điều thực sự chạy/quan sát được. Không thể chứng minh một lỗi ở adapter thật khi adapter đã bị thay bằng mock.

## 21. Chấm lại và ưu tiên cải thiện theo rủi ro

Một đề xuất thứ tự review:

| Mức ưu tiên | Vấn đề phát hiện | Lý do |
| --- | --- | --- |
| **P0** | Mock chính SUT; test không chạy logic thật. | Test xanh giả, mất toàn bộ bằng chứng nghiệp vụ. |
| **P0** | Hoàn tiền/lưu/phát không có negative verification ở nhánh bị cấm. | Có thể gây tác động tài chính hoặc thông báo sai. |
| **P1** | Assert status nhưng không kiểm tra amount/payload quan trọng. | Lỗi dữ liệu lọt dù output status đúng. |
| **P1** | Test gọi I/O thật, phụ thuộc clock/thread/test order. | Flakiness và rủi ro dữ liệu; suite không độc lập. |
| **P1** | Fixture chung làm stub thừa hoặc ghi đè kết quả. | Test khó hiểu, đôi khi che branch sai. |
| **P2** | Tên test mơ hồ, helper quá trừu tượng, duplicated wiring. | Chi phí đọc và bảo trì tăng. |
| **P2** | Verify thứ tự, số lần read/log không có yêu cầu. | Refactor hợp lệ làm test đỏ. |

Ưu tiên dựa trên **mức tác động lỗi và khả năng lọt**, không chỉ số dòng test sửa được. Một bug hoàn tiền hai lần có trọng số cao hơn việc đổi tên helper `givenOrder(...)`.

### Trước và sau review

| Phép đánh giá | Trước: `WeakCancelOrderTest` | Sau: `CancelOrderServiceTest` |
| --- | --- | --- |
| SUT thật | Không | Có. |
| Setup cho nhánh | Stub trực tiếp kết quả của SUT | Stub lookup/refund theo từng nhánh. |
| Độ phân biệt dữ liệu | Yếu | Amount, ID, reason, timestamp rõ. |
| Các nhánh thất bại | Không | Validation, not found, shipped, already cancelled, declined, exceptions. |
| Tác động bị cấm | Không | Có negative verification trên đúng cổng. |
| Thời gian | Không kiểm tra | Fixed clock, event timestamp có oracle. |
| Ranh giới hạ tầng | Không nêu | Nhận diện giới hạn DB/provider/broker. |
| Độ bền refactor | Không phát hiện thay đổi logic | Bảo vệ output và tác động nghiệp vụ thay vì private calls. |

Không có nghĩa mọi lớp test đều phải có nhiều test như ví dụ. Một pure function có thể chỉ cần assertions giá trị; một transaction adapter cần integration test thật. **Rà soát theo hợp đồng của đúng SUT.**

## 22. Bài tập thực hành: tự review một bộ test có vấn đề

### Bài tập A — đánh giá test xanh nhưng sai mục tiêu

Cho code:

~~~java
@Test
void cancelled() {
    CancelOrderService sut = mock(CancelOrderService.class);

    when(sut.cancel(new CancelRequest("ORD-17", "customer")))
        .thenReturn(new CancelOutcome(
            "ORD-17", CancelStatus.CANCELLED, 5_000L
        ));

    assertEquals(
        CancelStatus.CANCELLED,
        sut.cancel(new CancelRequest(
            "ORD-17", "customer"
        )).status()
    );
}
~~~

**Yêu cầu:** chấm ba trục 0–2, nêu một mutation production mà test không bắt được, rồi viết lại bằng SUT thật và mock các cổng. **Gợi ý:** lỗi “bỏ refund” không thể làm test gốc fail; khi viết lại, assert kết quả và `verify(refunds).refund("ORD-17", 5_000L)`.

### Bài tập B — loại bỏ setup chung dư thừa

Fixture sau được dùng cho cả test input sai và test thành công:

~~~java
@BeforeEach
void setUp() {
    service = new CancelOrderService(
        orders, refunds, store, publisher, clock
    );
    when(orders.findById("ORD-17"))
        .thenReturn(Optional.of(new OrderSnapshot(
            "ORD-17", OrderState.CONFIRMED, 5_000L
        )));
    when(refunds.refund("ORD-17", 5_000L))
        .thenReturn(true);
}
~~~

**Yêu cầu:** chuyển hai stubbing vào đúng test sử dụng; giải thích vì sao test input sai không cần stub và vì sao `lenient()` trên mọi stub không phải giải pháp ưu tiên.

### Bài tập C — bảo vệ bất biến không hoàn tiền lần hai

Viết test cho đơn `OrderState.CANCELLED`:

1. Lookup trả snapshot đã hủy.
2. `service.cancel(validRequest())` trả `ALREADY_CANCELLED`.
3. `verifyNoInteractions(refunds, store, publisher)`.
4. Mô tả một mutation khiến test đỏ: bỏ nhánh `ALREADY_CANCELLED`.

**Nâng cao:** Khi hai request đồng thời cùng nhìn thấy `CONFIRMED`, test đồng bộ này có đủ chứng minh không refund hai lần không? **Không.** Cần idempotency/locking và test concurrency/integration đúng thiết kế.

### Bài tập D — phân biệt `ArgumentCaptor` và expected record

Thử hai cách kiểm tra `OrderCancelledEvent`: (1) `verify(publisher).publish(new OrderCancelledEvent(...))` và (2) `ArgumentCaptor<OrderCancelledEvent>` rồi assert từng trường. Chọn cách dễ đọc nhất nếu `record.equals` đã đủ, và nêu trường hợp payload động không có `equals` phù hợp khiến captor đáng dùng.

### Bài tập E — sửa matcher quá rộng

Test hiện tại:

~~~java
when(refunds.refund(anyString(), anyLong()))
    .thenReturn(true);
assertEquals(
    CancelStatus.CANCELLED,
    service.cancel(validRequest()).status()
);
~~~

**Yêu cầu:** thêm điều kiện lookup phù hợp, stub refund với `"ORD-17"` và `5_000L`, assert tổng hoàn tiền và verify payload store/publisher. Cho ví dụ bug “refund 4_000 thay vì 5_000” mà bản gốc có thể bỏ lọt.

### Bài tập F — review độ cô lập

Một suite dùng `Clock.systemUTC()` để assert timestamp bằng `Instant.now()`, dùng `Thread.sleep(200)` để chờ event async, và có `static List<CancelledRecord> saved` được sửa bởi nhiều test.

**Yêu cầu:** chỉ ra từng nguồn flakiness và đề xuất `Clock.fixed`, completion signal, fixture state per-test cùng cleanup thích hợp. Phân biệt unit test nghiệp vụ và integration test event adapter.

### Bài tập G — chấm điểm và trình bày bằng chứng

Chọn ba bài test của chính bạn. Với mỗi test, ghi:

~~~text
Tên test:
Hợp đồng:
SUT thật:
Dependency được thay:
Assertion/verification chính:
Mutation nguy hiểm sẽ bị phát hiện:
Nguồn không xác định / shared state:
Clarity / Isolation / Fault detection (0..2):
Thay đổi duy nhất cần làm trước:
~~~

Nếu đánh giá “2/2” cho khả năng phát hiện lỗi, phải chỉ được **ít nhất một bug có ý nghĩa** và assertion tương ứng. Đừng dùng “test đang xanh” làm bằng chứng duy nhất.

## 23. Checklist nghiệm thu khi rà soát bộ unit test

- **Mục tiêu:** Có phát biểu được một hợp đồng nghiệp vụ cho mỗi test?
- **SUT thật:** Test chạy implementation cần kiểm tra, không stub chính method của SUT?
- **Đặt tên:** Tên test nói rõ *khi nào → kỳ vọng gì*, không chỉ `test1`/`success`?
- **Given–When–Then:** Điều kiện nhánh, Act và expected có nhìn thấy trong cùng test?
- **Fixture:** `@BeforeEach` chủ yếu tạo SUT/wiring, không stub tất cả tình huống?
- **Dữ liệu:** Có dùng giá trị phân biệt để sai tính toán, ID hay normalization làm test đỏ?
- **Dependencies:** Mock/stub/fake/spy được chọn theo đúng trách nhiệm?
- **Không I/O ngoài:** Test unit không gọi HTTP, DB, broker thật ngoài chủ đích?
- **Clock/ID:** Nguồn thời gian/ngẫu nhiên có được kiểm soát nếu là phần contract?
- **Độc lập:** Mock/fake có state mới mỗi test, không phụ thuộc test order?
- **Async:** Có đợi completion signal và cleanup thread/executor thay vì `sleep`?
- **Assertions:** Có assert status, amount, exception hoặc state thực sự quan trọng?
- **Side effect:** Có verify refund/save/event đúng amount, payload và điều kiện cần?
- **Negative paths:** Đơn không có/đã hủy/đã gửi hàng/refund từ chối có cấm đúng các tương tác?
- **Captor:** Chỉ dùng khi cần quan sát payload phức tạp, không vì công cụ có sẵn?
- **Matcher:** Không quá rộng đến mức sai amount/ID vẫn pass?
- **Strictness:** Stub thừa/mismatch được sửa tận gốc, không bật lenient toàn cục?
- **Verification:** Không dùng `verifyNoMoreInteractions` và `InOrder` để đóng băng mọi implementation?
- **Khả năng phát hiện:** Có nêu được bug/mutation cụ thể mà test sẽ bắt?
- **Giới hạn:** Không tuyên bố DB commit, refund exactly-once hay broker delivery từ mock unit test?
- **Review theo rủi ro:** Ưu tiên mất tiền, trạng thái sai, gửi sai event trước khi chỉnh hình thức nhỏ?
- **Hồi quy:** Khi áp dụng trên repo thật, có chạy test riêng, toàn suite và đọc test report/discovery?
- **Bảo trì:** Refactor hợp lệ không đổi hợp đồng có thể diễn ra mà test không đỏ vô cớ?

**Tài liệu tham khảo:** [JUnit Jupiter User Guide](https://docs.junit.org/current/user-guide/), [Mockito API](https://javadoc.io/doc/org.mockito/mockito-core/latest/org/mockito/Mockito.html), [Mockito `ArgumentCaptor`](https://javadoc.io/doc/org.mockito/mockito-core/latest/org/mockito/ArgumentCaptor.html), [Mockito `MockitoExtension`](https://javadoc.io/doc/org.mockito/mockito-junit-jupiter/latest/org/mockito/junit/jupiter/MockitoExtension.html), [Mockito `Strictness`](https://javadoc.io/doc/org.mockito/mockito-core/latest/org/mockito/quality/Strictness.html) và [Java 17 `Clock.fixed`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/time/Clock.html#fixed(java.time.Instant,java.time.ZoneId)). Đối chiếu tài liệu với đúng phiên bản dependency của dự án khi áp dụng.

**Ghi nhớ:** Rà soát bộ test cần kết hợp **rõ ràng** (đọc được hợp đồng), **cô lập** (SUT thật, phụ thuộc và thời gian được kiểm soát, không rò state) và **khả năng phát hiện lỗi** (assert output đủ mạnh, verify side effect quan trọng và nhánh bị cấm). Một test xanh nhưng chỉ tự khẳng định dữ liệu đã stub không bảo vệ code production. Một test verify mọi chi tiết triển khai cũng có thể gây khó bảo trì. Hãy dùng bảng kịch bản, thử dự đoán mutation có ý nghĩa và chọn test double đúng ranh giới: bộ test Mockito sẽ **bắt được lỗi thực tế mà vẫn ít vỡ khi refactor**.

