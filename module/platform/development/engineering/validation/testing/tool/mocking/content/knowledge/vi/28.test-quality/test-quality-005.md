# Tránh verify mọi lời gọi hoặc dùng verifyNoMoreInteractions tràn lan

Một unit test Mockito có thể kiểm tra đúng một kết quả nghiệp vụ nhưng vẫn thất bại sau một lần refactor hoàn toàn hợp lệ. Nguyên nhân thường không nằm ở `when(...).thenReturn(...)` hay `ArgumentCaptor`, mà ở việc test **đòi kiểm soát từng tương tác nội bộ** của đối tượng đang kiểm thử (SUT): gọi repository bao nhiêu lần, theo thứ tự nào, có thêm lời gọi metrics hay không, và sau cùng áp dụng `verifyNoMoreInteractions(...)` trên tất cả mock “cho chắc”.

Mockito không chỉ là công cụ để đếm lời gọi. Một lời gọi được `verify` nên mang thông điệp: **nếu tương tác này sai, một hợp đồng quan sát được của hệ thống bị vi phạm**. Nếu test kiểm tra cả những chi tiết triển khai không liên quan đến yêu cầu, ta có một *overspecified test*: test đỏ dù sản phẩm vẫn đúng, buộc người phát triển liên tục sửa test khi tối ưu cache, thay logging hoặc tách helper.

Bài thuộc chương **Chất lượng bài kiểm thử** của module `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING`, hướng đến sử dụng test double và Mockito để cô lập dependency trong Java unit test: phân biệt mock, stub, fake, spy; dùng stubbing, argument matcher, `verify` và `ArgumentCaptor` đúng chỗ, tránh test dễ vỡ khi refactor. Ta sẽ thực hành Java 17, JUnit 5, Mockito và một service nghiệp vụ duy nhất để quyết định **khi nào nên verify, khi nào nên cấm tương tác, khi nào `verifyNoMoreInteractions` là quá mức, và khi nào nó thực sự cần thiết**.

## 1. Từ “mọi lời gọi phải đúng” sang “hợp đồng phải đúng”

Giả sử service duyệt một đơn hàng. Nó phải kiểm tra chính sách rủi ro, đánh dấu đơn đã được duyệt, gửi thông báo và ghi số liệu vận hành. Trong một test nghiệp vụ về **đơn được duyệt**, các hợp đồng quan trọng có thể là:

- Kết quả trả về là `APPROVED`.
- Thao tác ghi duyệt dùng đúng mã đơn và người phê duyệt.
- Thông báo được gửi tới cổng thông báo **đúng một lần**, có dữ liệu đơn chính xác.

Các chi tiết có thể **không thuộc hợp đồng của test này**:

- Một metric mới được thêm để quan sát thời gian xử lý.
- Một lời gọi tra cứu policy cache bổ sung trước khi quyết định.
- Một helper nội bộ được tách thành hai method.
- Thứ tự ghi hai loại metric không ảnh hưởng đến nghiệp vụ.

Nếu test đòi mọi lời gọi phải giống y chang lần triển khai ban đầu, **một cải tiến quan sát hệ thống cũng làm test đỏ**.

| Loại thay đổi | Có thể là bug nghiệp vụ? | Test nghiệp vụ có nên thất bại? |
| --- | --- | --- |
| Gửi thông báo tới sai đơn hàng | Có | **Có** |
| Gửi hai thông báo thay vì một | Có, nếu hợp đồng cấm gửi trùng | **Có** |
| Ghi duyệt trước khi chính sách cho phép | Có | **Có** |
| Gọi thêm metrics đo latency | Thường không | **Không**, trừ test chuyên biệt về telemetry |
| Gọi lại một hàm thuần không tác dụng phụ | Chưa chắc | **Không**, nếu số lần không quan trọng |
| Gọi gateway khi request bị từ chối | Có | **Có** |
| Thay tên method private hoặc tách formatter | Không | **Không** |

**Tư duy cần thay đổi:** thay vì hỏi “SUT gọi những gì?”, hỏi “một lỗi cụ thể nào sẽ lọt qua nếu tôi bỏ verification này?”. Nếu không trả lời được, verification có thể đang dư thừa.

## 2. Bốn loại bằng chứng trong unit test

Một bài test tốt không nhất thiết phải có nhiều `verify`. Nó có thể kết hợp nhiều kiểu bằng chứng khác nhau:

| Bằng chứng | Công cụ | Phù hợp để chứng minh |
| --- | --- | --- |
| **Giá trị trả về** | `assertEquals`, `assertTrue`, `assertThrows` | Kết quả, quyết định, lỗi nghiệp vụ |
| **Trạng thái cuối** | Assertion trên fake/in-memory model | Dữ liệu đã thay đổi đúng theo hành vi |
| **Tương tác với dependency** | `verify`, `ArgumentCaptor` | Lệnh gửi đi, gọi cổng thanh toán, nội dung message |
| **Không có tác dụng phụ bị cấm** | `verifyNoInteractions` hoặc `never()` | Không gửi, không ghi, không thực thi khi không được phép |

`verifyNoMoreInteractions` là một **công cụ bổ sung**, không phải “bước cuối bắt buộc”. Nó kiểm tra những tương tác **chưa được xác minh** trên các mock được chỉ định; nó không tự hiểu hợp đồng nghiệp vụ hay phân biệt metrics hợp lệ với giao dịch không được phép.

Sơ đồ lựa chọn:

```mermaid
flowchart TD
    A["Có yêu cầu cần kiểm tra"] --> B{"Có thể quan sát bằng return/state?"}
    B -- "Có" --> C["Ưu tiên assertion kết quả/trạng thái"]
    B -- "Không, là lệnh ra dependency" --> D["verify lời gọi/payload quan trọng"]
    C --> E{"Một tác dụng phụ có bị cấm?"}
    D --> E
    E -- "Có" --> F["verifyNoInteractions hoặc never đúng phạm vi"]
    E -- "Không" --> G{"Mọi tương tác khác trên mock đều bị cấm theo hợp đồng?"}
    F --> H["Test diễn đạt hợp đồng, không diễn đạt mọi helper"]
    G -- "Có" --> I["Cân nhắc verifyNoMoreInteractions trên mock hẹp"]
    G -- "Không" --> H
    I --> H
```

## 3. Thiết kế một SUT có hành vi cốt lõi và chi tiết phụ

Ta dùng một service duyệt đơn hàng. Chính sách rủi ro xác định được duyệt hay không; nếu được phép, service ghi kết quả vào store, gửi một thông báo và ghi metric. Metric là dữ liệu vận hành, **không phải tiêu chí của những test nghiệp vụ chính**.

```java
import java.util.Objects;

enum RiskDecision {
    ALLOW, DENY
}

enum ApprovalResult {
    APPROVED, REJECTED
}

record ApprovalCommand(String orderId, String reviewerId) {}

record ApprovalNotice(
    String orderId,
    String reviewerId,
    String message
) {}

interface RiskPolicy {
    RiskDecision assess(String orderId);
}

interface ApprovalStore {
    void markApproved(String orderId, String reviewerId);
}

interface ApprovalNoticeGateway {
    void send(ApprovalNotice notice);
}

interface MetricsSink {
    void count(String metricName);
}

final class OrderApprovalService {
    private final RiskPolicy risks;
    private final ApprovalStore store;
    private final ApprovalNoticeGateway notices;
    private final MetricsSink metrics;

    OrderApprovalService(
        RiskPolicy risks,
        ApprovalStore store,
        ApprovalNoticeGateway notices,
        MetricsSink metrics
    ) {
        this.risks = Objects.requireNonNull(risks);
        this.store = Objects.requireNonNull(store);
        this.notices = Objects.requireNonNull(notices);
        this.metrics = Objects.requireNonNull(metrics);
    }

    ApprovalResult approve(ApprovalCommand command) {
        if (command == null
                || command.orderId() == null
                || command.orderId().isBlank()
                || command.reviewerId() == null
                || command.reviewerId().isBlank()) {
            throw new IllegalArgumentException(
                "Order and reviewer are required");
        }

        // Không tự xem null/default answer là quyền cho phép.
        if (risks.assess(command.orderId()) != RiskDecision.ALLOW) {
            metrics.count("approval.denied");
            return ApprovalResult.REJECTED;
        }

        store.markApproved(command.orderId(), command.reviewerId());
        notices.send(new ApprovalNotice(
            command.orderId(),
            command.reviewerId(),
            "Đơn " + command.orderId() + " đã được duyệt"
        ));
        metrics.count("approval.accepted");
        return ApprovalResult.APPROVED;
    }
}
```

**Ranh giới của ví dụ:** `ApprovalStore`, `ApprovalNoticeGateway`, `RiskPolicy` và `MetricsSink` đều được thay bằng mock trong unit test. Không có database, hệ thống gửi thông báo hay metric server thật. `APPROVED` ở đây là kết quả của **SUT đang chạy**, không khẳng định một transaction phân tán đã commit hoặc thông báo đã được nhận bởi người dùng.

Lưu ý về chính sách lỗi: nếu `RiskPolicy.assess(...)` trả `null` do mock chưa stub, service chọn `REJECTED` theo hướng từ chối mặc định. Test nhánh được duyệt phải stub rõ `ALLOW`, và không nên dựa vào default answer `null` để mô tả cố ý `DENY`.

## 4. Test thành công: chỉ verify những ranh giới quan trọng

Test sau có cả assertion kết quả và verification cho **hai tác dụng phụ nghiệp vụ**. Nó không verify `MetricsSink` hay từng lời gọi nội bộ không cần thiết.

```java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class OrderApprovalServiceTest {
    @Mock RiskPolicy risks;
    @Mock ApprovalStore store;
    @Mock ApprovalNoticeGateway notices;
    @Mock MetricsSink metrics;

    OrderApprovalService service;

    @BeforeEach
    void setUp() {
        service = new OrderApprovalService(
            risks, store, notices, metrics);
    }

    @Test
    void approvesAndIssuesOneCorrectNotification() {
        when(risks.assess("O-42"))
            .thenReturn(RiskDecision.ALLOW);

        ApprovalResult actual = service.approve(
            new ApprovalCommand("O-42", "REVIEWER-7"));

        assertEquals(ApprovalResult.APPROVED, actual);
        verify(store).markApproved("O-42", "REVIEWER-7");

        ArgumentCaptor<ApprovalNotice> captured =
            ArgumentCaptor.forClass(ApprovalNotice.class);

        verify(notices, times(1)).send(captured.capture());
        ApprovalNotice sent = captured.getValue();
        assertEquals("O-42", sent.orderId());
        assertEquals("REVIEWER-7", sent.reviewerId());
        assertEquals("Đơn O-42 đã được duyệt", sent.message());

        // Không cần verify metrics hoặc mọi lời gọi tới risks.
    }
}
```

Tại sao đây là test có độ chặt **vừa đủ**?

1. `assertEquals(APPROVED, ...)` chứng minh nhánh ra quyết định.
2. `verify(store).markApproved(...)` bảo vệ lệnh ghi duyệt với ID đúng.
3. `verify(notices, times(1)).send(captured.capture())` kiểm tra **toàn bộ số lần gọi `send`**, không chỉ số lần khớp một payload cụ thể.
4. Các assertion trên captor bảo vệ trường nghiệp vụ mà người nhận cần.
5. `metrics.count(...)` không thuộc hợp đồng của test này; thêm một metric mới sẽ không làm test thất bại.

`times(1)` là giá trị mặc định của `verify(mock).method(...)`, nhưng viết tường minh tại đây để nhấn mạnh rằng **một thông báo, không gửi trùng** là yêu cầu. Ở những test không có ràng buộc số lần đặc biệt, `verify(mock).method(...)` thường dễ đọc hơn.

## 5. Anti-pattern: verify toàn bộ đường đi của SUT

Đoạn sau trông rất “đầy đủ” nhưng đã bắt đầu khóa test theo implementation:

```java
// Giả định service và mock đã được tạo, SUT đã chạy thành công.
verify(risks).assess("O-42");
verify(store).markApproved("O-42", "REVIEWER-7");
verify(notices).send(new ApprovalNotice(
    "O-42", "REVIEWER-7", "Đơn O-42 đã được duyệt"
));
verify(metrics).count("approval.accepted");
verifyNoMoreInteractions(risks, store, notices, metrics);
```

Vấn đề không phải mọi dòng `verify` đều sai. Vấn đề là **người viết test chưa phân biệt hợp đồng với chi tiết tiện lợi**:

- `store.markApproved` và `notices.send` có thể là tác dụng phụ thuộc yêu cầu.
- `risks.assess` thường là bước cần để ra quyết định, nhưng test nhánh `DENY` đã có thể bảo vệ việc không được duyệt sai; đếm thêm một lần đọc ở mọi test chưa chắc có giá trị.
- `metrics.count("approval.accepted")` có thể thuộc hợp đồng observability của **một test metrics riêng**, không nhất thiết thuộc test duyệt đơn.
- `verifyNoMoreInteractions(risks, store, notices, metrics)` cấm **mọi lời gọi chưa verify** trên toàn bộ các mock được truyền vào, kể cả một metric hợp lệ mới hoặc một lần đọc phụ không có tác dụng phụ.

Giả sử yêu cầu vận hành được cập nhật:

```java
metrics.count("approval.accepted");
metrics.count("approval.latency_observed");
```

Hợp đồng “đơn được duyệt và một thông báo chính xác” vẫn giữ nguyên. Nhưng test đã verify một metric rồi gọi `verifyNoMoreInteractions(metrics)` sẽ **báo lỗi vì metric bổ sung**, buộc sửa một test không có trách nhiệm kiểm tra metric đó.

Lâu dần, nhóm phát triển có thể phản ứng bằng cách thêm `verify(metrics).count(...)` cho mọi lời gọi mới. Test chuyển thành bản sao của implementation, khó đọc và tốn thời gian bảo trì mà không phát hiện được thêm bug nghiệp vụ.

## 6. `verifyNoMoreInteractions(...)` thực sự kiểm tra điều gì?

Mockito:

```java
verifyNoMoreInteractions(mockA, mockB);
```

kiểm tra rằng **không còn invocation chưa được xác minh** trên những mock được truyền vào, tại thời điểm dòng này chạy.

Đây không phải:

- Lệnh “không được gọi mock nào từ đầu”;
- Lệnh “cấm mọi lời gọi trong tương lai”;
- Lệnh “không được gọi method cụ thể”;
- Kiểm tra tổng quát mọi mock trong test khi chỉ truyền một số mock;
- Công cụ phân biệt lời gọi có hay không có ý nghĩa nghiệp vụ.

Ví dụ:

```java
interface EventPort {
    void publish(String id);
    void flush();
}
```

```java
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoMoreInteractions;

EventPort events = mock(EventPort.class);
events.publish("E-1");
events.flush();

verify(events).publish("E-1");

// Thất bại: flush() đã được gọi nhưng chưa được verify.
verifyNoMoreInteractions(events);
```

Đây là **ví dụ cố ý thất bại** về cách Mockito kiểm tra invocation history, không phải test cần chép nguyên vào suite sản phẩm.

Nếu trước đó cũng viết `verify(events).flush()`, lệnh `verifyNoMoreInteractions(events)` có thể đạt. Nhưng câu hỏi chất lượng vẫn còn: **flush có thực sự là một hành vi mà test phải quan tâm không?**

### Lưu ý về strict stubs

Với `Strictness.STRICT_STUBS` được quản lý bởi `MockitoExtension`/`MockitoSession`, một số invocation **khớp stubbing** được Mockito xem như đã verify cho mục đích `verifyNoMoreInteractions`. Vì vậy, không nên đoán cứng kết quả chỉ từ việc có một `when(...)` trong test; cách xử lý invocation đã stub tùy chính sách strictness. Điều đó **không làm `verifyNoMoreInteractions` trở thành kiểm tra hợp đồng tự động**, và cũng không biến mọi invocation chưa stub thành lỗi.

## 7. Phân biệt bốn kiểu kiểm tra phủ định

Mockito cung cấp nhiều lựa chọn; chúng **không thay thế nhau**:

| Cách kiểm tra | Ý nghĩa | Phạm vi |
| --- | --- | --- |
| `verifyNoInteractions(mock)` | Mock không có **bất kỳ invocation nào** | Mọi method trên mock |
| `verify(mock, never()).method(args)` | Method với đối số khớp **không được gọi** | Một invocation pattern |
| `verifyNoMoreInteractions(mock)` | Không còn invocation **chưa được verify** | Các method còn lại trên mock |
| `verify(mock, only()).method(args)` | Invocation khớp đã xảy ra và là **tương tác duy nhất** trên mock | Toàn bộ interaction history của mock |

Ví dụ:

```java
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.only;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.verifyNoMoreInteractions;

verifyNoInteractions(notices);

verify(notices, never()).send(any());

verify(notices).send(expected);
verifyNoMoreInteractions(notices);

verify(notices, only()).send(expected);
```

Các đoạn là **những phương án độc lập**, tùy kịch bản; không phải các assertion nên xếp nối tiếp trên một mock bất kỳ. `expected` đại diện một `ApprovalNotice` đã được tạo trong test có tương tác thích hợp.

**Phân biệt quan trọng:**

- `verifyNoInteractions(notices)` phù hợp khi **chưa được phép chạm tới cổng thông báo**.
- `never().send(any())` phù hợp khi **chỉ cấm gửi** nhưng những method khác có thể được phép gọi.
- `verifyNoMoreInteractions` phù hợp khi đã verify những lời gọi hợp lệ và hợp đồng thật sự cấm **mọi lời gọi bổ sung trên đúng mock đó**.
- `only()` còn mạnh hơn việc verify đúng một lời gọi `send`: nó đòi **không có tương tác nào khác** trên mock. Đừng dùng `only` chỉ vì muốn một notification, nếu gateway có method khác được phép.

### Matcher có thể làm verification phủ định quá hẹp

`verify(notices, never()).send(eq(expected))` chỉ cấm payload bằng `expected`. Một notification **khác** vẫn có thể được gửi và test vẫn đạt. Nếu hợp đồng là “không gửi bất kỳ thông báo nào”, `verifyNoInteractions(notices)` trên cổng chỉ gửi sẽ rõ ràng hơn.

Nếu cổng có method đọc trạng thái hợp lệ và chỉ cần cấm mọi `send`, dùng `verify(notices, never()).send(any())`. Matcher tổng quát `any()` có thể khớp `null`, còn `any(ApprovalNotice.class)` trong Mockito hiện đại không khớp `null`; điều này quan trọng khi test phải cấm cả việc gửi payload null.

## 8. Vì sao `verify(mock).method(expected)` chưa chắc cấm lời gọi trùng?

Một lỗi nguy hiểm là gửi **một thông báo đúng và một thông báo sai**:

```java
ApprovalNotice expected = new ApprovalNotice(
    "O-42", "REVIEWER-7", "Đơn O-42 đã được duyệt");
ApprovalNotice wrong = new ApprovalNotice(
    "O-99", "REVIEWER-7", "Đơn O-99 đã được duyệt");

notices.send(expected);
notices.send(wrong);

verify(notices).send(expected); // Có thể PASS.
```

Mockito `verify(notices).send(expected)` xác minh có đúng **một invocation khớp expected**. Invocation `send(wrong)` không khớp, nên **không được đếm** vào verification này.

Nếu yêu cầu là **một notification tổng cộng**, cách rõ ràng hơn là kiểm tra số lượng trên method `send` không phụ thuộc payload, rồi assert dữ liệu:

```java
ArgumentCaptor<ApprovalNotice> captor =
    ArgumentCaptor.forClass(ApprovalNotice.class);

verify(notices, times(1)).send(captor.capture());
assertEquals(expected, captor.getValue());
```

Ví dụ trên nằm trong test có các import `ArgumentCaptor`, `times`, `verify` và `assertEquals`, sau khi SUT chạy. Nếu SUT gọi `send` hai lần với hai payload khác nhau, verification `times(1)` **thất bại**. Với record nhỏ như `ApprovalNotice`, so sánh `equals` trên toàn record là hợp lý **nếu** mọi trường là phần của hợp đồng.

Không cần thêm `verifyNoMoreInteractions(notices)` để bắt duplicate **của chính method `send`** khi `times(1)` đã kiểm tra tổng số invocation đó. Nếu gateway có những method khác hợp lệ, việc thêm “no more” có thể gây thất bại không mong muốn.

## 9. Nhánh bị từ chối: dùng verification phủ định có chủ đích

Nếu `RiskPolicy` trả `DENY`, SUT phải **không được ghi duyệt và không gửi thông báo**. Đây là một ràng buộc nghiệp vụ quan trọng, không phải over-verification.

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

// Phương thức này thuộc OrderApprovalServiceTest ở mục 4.
@Test
void deniedOrderNeverWritesOrNotifies() {
    when(risks.assess("O-42"))
        .thenReturn(RiskDecision.DENY);

    ApprovalResult actual = service.approve(
        new ApprovalCommand("O-42", "REVIEWER-7"));

    assertEquals(ApprovalResult.REJECTED, actual);
    verifyNoInteractions(store, notices);
}
```

**Lưu ý cách đọc snippet:** phương thức `@Test` trên được thêm **bên trong** class `OrderApprovalServiceTest` đã có `@Mock` và `@BeforeEach` ở mục 4, không phải đặt ở cấp file độc lập.

Trong nhánh này:

- `risks.assess("O-42")` **đã được gọi** để quyết định; `verifyNoInteractions(risks)` sẽ là một assertion sai.
- `metrics.count("approval.denied")` được phép chạy để ghi telemetry; `verifyNoInteractions(metrics)` sẽ ràng buộc test vào một điều không thuộc yêu cầu “không duyệt”.
- `store` và `notices` là **hai cổng có tác dụng phụ bị cấm**, nên `verifyNoInteractions(store, notices)` truyền tải chính xác hợp đồng.

Đây là ví dụ quan trọng về **verification phủ định hẹp theo trách nhiệm**, thay vì cấm tất cả mock trong mọi nhánh.

## 10. Request không hợp lệ: không tra chính sách, không ghi, không gửi

Nếu command `null` hoặc thiếu mã đơn, service có thể từ chối **trước khi tra `RiskPolicy`**. Khi đó verification phủ định rộng hơn là hợp lý:

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.verifyNoInteractions;

// Thêm vào OrderApprovalServiceTest.
@Test
void invalidCommandFailsBeforeBusinessDependencies() {
    assertThrows(IllegalArgumentException.class,
        () -> service.approve(
            new ApprovalCommand(" ", "REVIEWER-7")));

    verifyNoInteractions(risks, store, notices);
}
```

Tại sao **không** mặc định thêm `metrics`? Vì về sau sản phẩm có thể yêu cầu đếm số request sai. Nếu hợp đồng thực sự cấm **mọi tác dụng phụ và kể cả ghi metric** khi input sai, lúc đó hãy đưa `metrics` vào verification. Với SUT hiện tại metric không được gọi trong nhánh này, nhưng test nghiệp vụ không cần khóa chính sách telemetry tương lai.

**Nguyên tắc:** xác định rõ “không tác dụng phụ” là không giao dịch, không gửi thông báo, không ghi database, hay thật sự không bất kỳ I/O nào. `verifyNoInteractions` rất hữu ích khi được áp lên **đúng các cổng bị cấm**.

## 11. Khi dependency thất bại: cấm tương tác phía sau điểm lỗi

Giả sử `ApprovalStore.markApproved` ném lỗi. Service không thể tiếp tục gửi thông báo “đã duyệt” nếu việc ghi trạng thái không thành công. Điều này thuộc hợp đồng nghiệp vụ.

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.doThrow;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

// Thêm vào OrderApprovalServiceTest.
@Test
void storeFailureMustNotEmitApprovalNotice() {
    when(risks.assess("O-42"))
        .thenReturn(RiskDecision.ALLOW);
    doThrow(new IllegalStateException("Store unavailable"))
        .when(store).markApproved("O-42", "REVIEWER-7");

    assertThrows(IllegalStateException.class,
        () -> service.approve(
            new ApprovalCommand("O-42", "REVIEWER-7")));

    verifyNoInteractions(notices);
}
```

Ở đây `store` được gọi thật ở mức mock, và lời gọi **bị stub để ném lỗi**; cấm `verifyNoInteractions(store)` là sai. Điều cần bảo vệ là **không phát thông báo sau khi lưu thất bại**.

Không tự suy rằng test này chứng minh transaction đã rollback hoặc không có một lệnh gửi được queue ở hệ thống thật. Nó chỉ chứng minh logic SUT **không gọi cổng thông báo sau exception**. Nếu cần tính nguyên tử giữa database và message broker, phải có thiết kế transaction/outbox và integration test phù hợp.

## 12. `STRICT_STUBS` không thay `verify` nghiệp vụ

Mockito `STRICT_STUBS` (thường do `MockitoExtension` hoặc `MockitoSession` quản lý) có thể phát hiện:

- Stub được tạo nhưng không được sử dụng: `UnnecessaryStubbingException`.
- Một số trường hợp mismatch giữa stubbing và invocation: `PotentialStubbingProblem`.
- Hỗ trợ auto-verification của các stubbed invocation khi dùng `verifyNoMoreInteractions`.

Nhưng `STRICT_STUBS` **không mặc định biến mọi lời gọi chưa stub thành lỗi**.

```java
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.junit.jupiter.MockitoExtension;
import org.mockito.junit.jupiter.MockitoSettings;
import org.mockito.quality.Strictness;

@ExtendWith(MockitoExtension.class)
@MockitoSettings(strictness = Strictness.STRICT_STUBS)
class StrictApprovalTest {
    // @Mock fields và @Test methods ở đây.
}
```

Ví dụ: nếu service gọi `notices.send(...)` dù rủi ro bị từ chối, việc `send` là method `void` không stub thường không làm `STRICT_STUBS` tự thất bại. Test phải kiểm tra:

```java
assertEquals(ApprovalResult.REJECTED, result);
verifyNoInteractions(notices);
```

**Không nhầm ba khái niệm:**

1. **Strict stubbing:** giảm stub thừa/sai và phát hiện một số vấn đề cấu hình mock.
2. **Behavior verification:** kiểm tra lời gọi quan trọng đã hoặc chưa xảy ra.
3. **`verifyNoMoreInteractions`:** đòi không còn lời gọi chưa verify trên mock đã chọn.

Có thể dùng strict stubs để cải thiện vệ sinh setup mà **không** cần biến tất cả test thành strict interaction tests.

### Stub tối thiểu để tránh cảnh báo không cần thiết

```java
// Tránh stub chung cho mọi test:
@BeforeEach
void setUp() {
    service = new OrderApprovalService(risks, store, notices, metrics);
    // Không đặt:
    // when(risks.assess("O-42")).thenReturn(RiskDecision.ALLOW);
}
```

Nhánh input sai không bao giờ gọi `risks.assess` nên một stub mặc định trong `@BeforeEach` sẽ thừa. Khai báo stub tại test cần nhánh `ALLOW` hoặc `DENY` thay vì dùng `lenient()` hàng loạt.

## 13. `verifyNoMoreInteractions` và `only()`: khi nào thực sự có ích?

Không cần “cấm tuyệt đối” trong mọi service. Nhưng đôi khi **tập tương tác được phép là một phần chính thức của protocol**.

Ví dụ một cổng dùng để phát đúng **một lệnh ký số** và không được gọi bất cứ method nào khác trong cùng operation:

```java
interface SignatureProtocol {
    void sign(String documentId);
    void revoke(String documentId);
}
```

Nếu yêu cầu ở tầng này là “phát đúng một `sign`, tuyệt đối không phát `revoke` hay lệnh khác”, test có thể viết:

```java
// Sau khi SUT đã thực hiện operation hợp lệ.
verify(protocol, only()).sign("DOC-9");
```

`only()` nghĩa là `sign("DOC-9")` là **lời gọi duy nhất trên mock `protocol`**, nên nếu production gọi thêm `revoke("DOC-9")` hay `sign("DOC-10")`, verification thất bại.

Một cách khác, khi muốn ghi rõ các bước cho phép:

```java
verify(protocol).sign("DOC-9");
verifyNoMoreInteractions(protocol);
```

**Điều kiện sử dụng hợp lý:**

1. Phạm vi là **một cổng protocol hẹp**, không phải toàn bộ dependency của service.
2. Hợp đồng nói rõ **mọi lệnh ngoài tập cho phép đều bị cấm**.
3. Bảo đảm worker của operation đã hoàn tất trước verification nếu có async.
4. Test không bị dùng để cấm metrics, cache, logging hoặc các phương thức phụ được phép khác.

Nếu hợp đồng chỉ là “phải ký một lần, không được thu hồi”, `verify(protocol).sign("DOC-9")` và `verify(protocol, never()).revoke(any())` có thể thể hiện đúng ý hơn. Đừng mặc định `only` mạnh hơn là tốt hơn.

## 14. Chọn phạm vi verification theo loại dependency

Một service thường có nhiều nhóm phụ thuộc, mỗi nhóm có ý nghĩa khác nhau:

| Phụ thuộc | Vai trò | Verification thường phù hợp |
| --- | --- | --- |
| **Query/lookup** `RiskPolicy` | Đọc dữ liệu để quyết định | Stub giá trị cần thiết; verify khi tra đúng ID hoặc số lần là hợp đồng |
| **Command/side-effect** `ApprovalStore` | Ghi trạng thái | Verify lệnh và tham số nghiệp vụ |
| **External notification** `ApprovalNoticeGateway` | Gửi thông báo | Verify số lần gửi, payload; không gửi khi bị cấm |
| **Telemetry** `MetricsSink` | Đo vận hành | Thường không verify trong test nghiệp vụ; kiểm tra ở test observability riêng nếu cần |
| **Pure formatter** | Biến dữ liệu thành chuỗi/DTO | Kiểm tra kết quả thuần Java; không nhất thiết mock/verify |
| **Clock/ID generator** | Cung cấp dữ liệu khó dự đoán | Stub nguồn quyết định để test ổn định; assert kết quả dùng nguồn đó |

Đây là **gợi ý thiết kế**, không phải luật rằng query không bao giờ được verify. Ví dụ, nếu nguồn dữ liệu có rate limit hoặc chứa thông tin nhạy cảm, việc không được đọc thừa có thể là một hợp đồng có ý nghĩa. Khi đó số lần truy vấn nên được bảo vệ bằng test riêng với tên giải thích rõ lý do.

## 15. Thứ tự lời gọi: `InOrder` cũng có thể tạo over-verification

Mockito `InOrder` rất hữu ích nếu hệ thống bắt buộc phải thực hiện A trước B. Ví dụ, **ghi duyệt trước khi gửi thông báo duyệt thành công** là hợp đồng có thể kiểm tra:

```java
import org.mockito.InOrder;
import static org.mockito.Mockito.inOrder;

// Đoạn này nằm trong test thành công, sau khi đã gọi SUT.
InOrder order = inOrder(store, notices);
order.verify(store).markApproved("O-42", "REVIEWER-7");
order.verify(notices).send(new ApprovalNotice(
    "O-42", "REVIEWER-7", "Đơn O-42 đã được duyệt"
));
```

**Không phải test nào cũng cần đoạn này.** Nếu một bài test khác đã xác minh rằng store lỗi thì không gửi thông báo, và happy-path test đã verify hai tác dụng phụ, có thể bộ test hiện tại đã đủ cho rủi ro được quan tâm.

Sai lầm là dùng `InOrder` trên `risks`, `store`, `notices`, `metrics` rồi ép mọi method phải chạy theo thứ tự cố định, kể cả telemetry. Một lần tối ưu hợp lệ như ghi metric sớm hơn có thể làm test đỏ vô ích.

Ngoài ra, `InOrder` kiểm tra thứ tự **invocation**, không tự chứng minh tác vụ bất đồng bộ A đã **hoàn tất** trước khi tác vụ B bắt đầu. Nếu hệ thống dùng `CompletableFuture` hoặc worker nhiều thread, cần cơ chế đồng bộ/happens-before và test completion riêng thay vì chỉ dựa vào thứ tự lời gọi mock.

## 16. Refactor cache, metrics và helper: test nào nên giữ màu xanh?

Một thước đo chất lượng quan trọng của test là **chịu được refactor không đổi hành vi quan sát được**.

Giả sử service thay đổi:

| Thay đổi | Hợp đồng cốt lõi còn đúng? | Test vừa đủ | Test verify mọi lời gọi |
| --- | --- | --- | --- |
| Thêm metric `approval.duration` | Có | Xanh | Có thể đỏ do `verifyNoMoreInteractions(metrics)` |
| Thêm trace log ở một port đọc | Có | Xanh | Có thể đỏ nếu cấm mọi interaction |
| Gộp hai lần tra policy thành một bằng cache | Có | Xanh | Đỏ nếu test đòi đúng hai lần đọc |
| Tách helper tạo `ApprovalNotice` | Có | Xanh | Đỏ nếu mock/verify method nội bộ |
| Đổi thứ tự hai metric độc lập | Có | Xanh | Đỏ nếu dùng `InOrder` tràn lan |
| Gửi hai notification thay vì một | Không | Đỏ nhờ `times(1)` | Đỏ |
| Bỏ bước ghi duyệt | Không | Đỏ nhờ `verify(store)` | Đỏ |
| Gửi ngay cả khi risk=DENY | Không | Đỏ nhờ negative verification | Đỏ |

Điều cần hướng tới không phải “test nào cũng phải xanh khi sửa production code”, mà là **test chỉ đỏ vì sai hợp đồng, không vì thay đổi vô hại**.

Trong code review, nếu một assertion mới được thêm sau một refactor chỉ để chấp nhận một lời gọi metrics mới, hãy xem xét **xóa `verifyNoMoreInteractions(metrics)`** thay vì thêm verify cho mọi metric. Làm vậy không hạ chất lượng nếu không có yêu cầu cấm metric bổ sung.

## 17. `ArgumentCaptor` giúp tránh assert toàn bộ object không cần thiết

Một dạng khác của over-verification là so sánh toàn bộ DTO với những trường không thuộc hợp đồng:

```java
// Có thể quá chặt nếu DTO có timestamp, traceId hoặc metadata biến thiên:
verify(notices).send(expectedWholeObject);
```

Khi đối tượng có nhiều trường, hãy kiểm tra **những thuộc tính mà test đang bảo vệ**:

```java
ArgumentCaptor<ApprovalNotice> captor =
    ArgumentCaptor.forClass(ApprovalNotice.class);

verify(notices, times(1)).send(captor.capture());

ApprovalNotice actual = captor.getValue();
assertEquals("O-42", actual.orderId());
assertEquals("REVIEWER-7", actual.reviewerId());
assertEquals("Đơn O-42 đã được duyệt", actual.message());
```

Trong ví dụ hiện tại, `ApprovalNotice` chỉ có ba field và cả ba đều có ý nghĩa nên kiểm tra đầy đủ là hợp lý. Nếu về sau thêm `traceId` phục vụ chẩn đoán, test nghiệp vụ chưa chắc cần biết giá trị chính xác.

`argThat(...)` là lựa chọn khác khi một predicate ngắn diễn đạt đủ điều kiện:

```java
import static org.mockito.ArgumentMatchers.argThat;

verify(notices).send(argThat((ApprovalNotice notice) ->
    notice != null
        && "O-42".equals(notice.orderId())
        && "REVIEWER-7".equals(notice.reviewerId())
));
```

Ví dụ `argThat` là **phương án thay thế** cho captor sau khi SUT chạy, không phải bắt buộc chạy đồng thời cả hai. Nếu nội dung `message` là hợp đồng quan trọng, predicate trên chưa đủ; cần bổ sung assertion hoặc dùng captor.

**Lưu ý về mutation:** captor thường giữ reference tới object đã truyền, không tự lưu snapshot bất biến; với DTO mutable bị sửa sau invocation, trạng thái đọc được có thể khác thời điểm gửi. Ưu tiên record/value object bất biến cho thông điệp hoặc kiểm tra snapshot có chủ đích.

## 18. Khi số lần gọi là yêu cầu, đừng ngại `times(n)`

Tránh over-verification **không có nghĩa bỏ hết kiểm tra số lần**. Có các trường hợp số lần là điều kiện cốt lõi:

- Không được gửi hóa đơn hai lần.
- Không được ghi sổ hai giao dịch cho cùng một command.
- Một webhook chỉ được phát một lần cho mỗi sự kiện khi contract quy định.
- Không được retry một lệnh thanh toán không có idempotency.
- Một tác vụ được phép retry tối đa hai lần vì rate limit.

Ví dụ:

```java
verify(notices, times(1)).send(any());
```

Đây là yêu cầu **một `send` tổng cộng**, bất kể payload. Nếu method nhận một object không-null và bạn dùng `any(ApprovalNotice.class)`, lời gọi `send(null)` có thể không khớp; để tính mọi invocation kể cả null, `any()` tổng quát thể hiện ý định rõ hơn.

Nếu hợp đồng chỉ yêu cầu gửi **ít nhất một** notification, `atLeastOnce()` có thể phù hợp, nhưng không dùng nó khi duplicate tạo lỗi nghiệp vụ. Nếu có retry hợp lệ, `times(1)` có thể quá chặt; chọn số lần/phạm vi theo contract cụ thể, không theo thói quen.

**Không đếm số lần lookup chỉ vì có thể đếm.** Một cache, batch hoặc memoization có thể thay số lần đọc mà không thay đổi kết quả. Hãy gắn verification số lần với rủi ro thật như chi phí, rate limit, tính nhất quán, quyền truy cập hoặc side effect.

## 19. `verifyNoMoreInteractions` không làm unit test thành integration test

Ngay cả khi ta verify mọi mock và `verifyNoMoreInteractions(...)` đạt, test vẫn chỉ chứng minh **SUT đã gọi các test double** theo lịch sử được Mockito ghi nhận.

Nó không chứng minh:

- Dữ liệu đã commit thành công vào database thật.
- Message đã được broker nhận hoặc người dùng đã đọc.
- Hai lệnh độc lập đã thực thi nguyên tử.
- Transaction rollback khi dependency bên ngoài lỗi.
- Thứ tự hoàn thành giữa hai worker thread.
- Một invocation muộn sẽ không xuất hiện sau khi test kết thúc.

Nếu yêu cầu là **transactional outbox**, idempotency hoặc delivery guarantee, cần thiết kế phù hợp và test ở tầng integration/contract. Việc thêm `verifyNoMoreInteractions` lên nhiều mock không thu hẹp khoảng cách giữa unit test và hạ tầng thật.

## 20. Async test: một lần verify có thể bỏ sót invocation tới muộn

Trong xử lý bất đồng bộ, việc “không có thêm tương tác” còn phụ thuộc **thời điểm test quan sát**. Giả sử SUT khởi động worker rồi trả về:

```java
service.startAsyncApproval("O-42");
verify(notices).send(expected);
verifyNoMoreInteractions(notices);
```

Đây là **snippet minh họa anti-pattern**, không phải method có sẵn trong `OrderApprovalService` ở mục 3. Nếu worker còn đang chạy, lời gọi thứ hai có thể đến **sau** khi `verifyNoMoreInteractions` đã đạt. Mockito không đóng băng tương lai.

Giải pháp thường tốt hơn:

```java
// Với SUT có completion handle phù hợp:
CompletionStage<Void> completed =
    asyncService.startAsyncApproval("O-42");

completed.toCompletableFuture()
    .get(1, TimeUnit.SECONDS);

verify(notices, times(1)).send(any());
```

Snippet giả định `asyncService` cung cấp `CompletionStage` đại diện cho **toàn bộ phạm vi công việc cần quan sát** và test đã import `CompletionStage`, `TimeUnit`. Nếu future chỉ đại diện “đã enqueue” trong khi worker gửi ở giai đoạn khác, phải chờ completion ở đúng tầng.

Mockito `timeout(...)` có thể chờ invocation xuất hiện; `after(...)` có thể kiểm tra số lần tại cuối cửa sổ thời gian. Tuy nhiên `timeout(...).times(1)` có thể pass ngay sau lần gửi đầu và bỏ sót duplicate muộn. `after(...).times(1)` không bảo đảm không có lời gọi **sau cửa sổ**. Dùng `Future`/`CountDownLatch`/kênh hoàn thành khi có thể và dọn executor trước khi kết thúc test.

## 21. Mock, stub, fake và spy: chọn đúng để tránh verify thừa

| Test double/cách test | Vai trò | Rủi ro nếu lạm dụng |
| --- | --- | --- |
| **Stub** từ `when(...).thenReturn(...)` | Cung cấp dữ liệu rủi ro để SUT quyết định | Verify luôn stub dù không thuộc hợp đồng |
| **Mock** `ApprovalNoticeGateway` | Ghi lại lệnh gửi và cho phép capture/verify | Verify cả log/health check không liên quan |
| **Fake** in-memory `ApprovalStore` | Lưu trạng thái để test assert kết quả | Biến fake thành bản sao database production |
| **Spy** trên object thật | Giữ logic thật, thay một phần có chủ đích | `when(spy.method())` chạy method thật, dễ phát sinh side effect |
| **Object thật thuần túy** | Formatter/validator/value object | Mock cả hàm thuần khiến test kiểm tra stub, không kiểm tra nghiệp vụ |

Không phải dependency nào cũng cần Mockito verification. Nếu dùng fake store có thể quan sát trạng thái cuối:

```java
import java.util.HashMap;
import java.util.Map;

final class InMemoryApprovalStore implements ApprovalStore {
    private final Map<String, String> approvedBy = new HashMap<>();

    @Override
    public void markApproved(String orderId, String reviewerId) {
        approvedBy.put(orderId, reviewerId);
    }

    String reviewerOf(String orderId) {
        return approvedBy.get(orderId);
    }
}
```

Test có thể assert:

```java
assertEquals("REVIEWER-7", fakeStore.reviewerOf("O-42"));
```

Sau khi chạy SUT với `fakeStore`, assertion trên trạng thái **có thể thay thế** `verify(store).markApproved(...)` nếu mục tiêu là kiểm tra kết quả lưu. Nhưng fake dùng `HashMap` không mô phỏng transaction, isolation, concurrency hay constraint của database thật; chọn fake khi hành vi đơn giản và đáng tin, không phải chỉ để né mock.

## 22. Fault matrix: test vừa đủ có bắt được bug quan trọng không?

Đánh giá chất lượng bằng **lỗi có thể phát hiện** thay vì đếm số dòng `verify`:

| Fault cố ý trong SUT | Hợp đồng bị vi phạm | Test vừa đủ nào phát hiện? | Có cần `verifyNoMoreInteractions`? |
| --- | --- | --- | --- |
| F1: Risk=DENY nhưng vẫn gửi | Không gửi khi bị từ chối | Test denied với `verifyNoInteractions(notices)` | Không |
| F2: Bỏ `markApproved` | Phải ghi duyệt | Happy path với `verify(store)` hoặc fake state | Không |
| F3: Gửi sai `orderId` | Payload phải chính xác | `ArgumentCaptor` assert orderId | Không |
| F4: Gửi hai lần, payload khác nhau | Chỉ một notification | `times(1)` trên toàn method `send` | Không |
| F5: Store lỗi nhưng vẫn gửi | Không phát thông báo khi ghi thất bại | Exception + `verifyNoInteractions(notices)` | Không |
| F6: Thêm metric latency hợp lệ | Không vi phạm nghiệp vụ | Test nên vẫn xanh | **Không nên** ép test đỏ |
| F7: Đổi thứ tự hai metric | Không vi phạm nghiệp vụ | Test nên vẫn xanh | Không |
| F8: Gửi trước khi kiểm tra risk | Vượt cổng phê duyệt | Denied test; hoặc `InOrder` chuyên biệt | Chỉ khi hợp đồng protocol đòi tuyệt đối |
| F9: Sai số lần gọi của cổng protocol strict | Vi phạm tập lệnh được phép | `only`/`verifyNoMoreInteractions` trên port hẹp | Có thể |

**F6–F7 là phép thử chống over-specification**, không phải những bug phải bị “giết”. Nếu test đỏ khi chỉ thêm một metric hợp lệ, xem lại việc verify metrics tràn lan thay vì sửa SUT để chiều lòng test.

Ma trận này mang tính hướng dẫn, **không phải báo cáo mutation testing đã chạy**. Muốn khẳng định fault bị phát hiện, phải tạo mutant hoặc sai lệch có kiểm soát trong môi trường riêng, chạy test và ghi lại kết quả thực tế. Coverage phần trăm hoặc một test xanh chưa đủ để suy luận độ nhạy với từng fault.

## 23. Quy trình review khi thấy `verifyNoMoreInteractions`

Khi review một dòng:

```java
verifyNoMoreInteractions(risks, store, notices, metrics);
```

đừng tự động xóa, cũng đừng tự động tán thành. Hãy hỏi theo trình tự:

1. **Vì sao cần cấm mọi lời gọi chưa verify?** Có quy tắc bảo mật, giao dịch một lần hoặc protocol strict không?
2. **Mock nào thực sự có tập tương tác đóng?** `notices`/`store` có thể có lệnh nguy hiểm; `metrics` thường được mở rộng tự do.
3. **Assertion cụ thể nào đã bảo vệ rủi ro?** `times(1).send(...)` có thể đã bắt mọi duplicate của `send`.
4. **Nếu ngày mai thêm một method read-only hợp lệ, test có đỏ không?** Nếu có và không ảnh hưởng hợp đồng, đang over-verify.
5. **Tương tác từ stubbing có bị strict mode auto-verify không?** Đừng dùng hành vi thư viện để suy luận sai về oracle nghiệp vụ.
6. **Test có worker async chưa kết thúc không?** “No more” chỉ nhìn tại thời điểm verification.
7. **Có thể thu hẹp từ toàn bộ mock sang một method?** Dùng `never().send(any())` hoặc `times(1)`.
8. **Có thể thay bằng assertion kết quả/trạng thái?** Nếu hành vi là pure logic hoặc fake state, không cần interaction test đầy đủ.

Một cách sửa thường gặp:

```java
// Quá rộng cho test nghiệp vụ thông thường:
verifyNoMoreInteractions(risks, store, notices, metrics);

// Tập trung đúng yêu cầu:
verify(store).markApproved("O-42", "REVIEWER-7");
verify(notices, times(1)).send(any());
```

Hai đoạn là phương án so sánh **sau khi SUT đã chạy trong một happy-path test**. Đoạn ngắn hơn không nên bị xem là yếu hơn chỉ vì ít dòng; chất lượng phụ thuộc xem nó có bắt được bug cần quan tâm hay không.

## 24. Cách viết tên test gắn với hợp đồng

Tên test là một công cụ chống over-verification. So sánh:

| Tên kém biểu đạt | Tên gắn với hợp đồng |
| --- | --- |
| `callsAllDependencies()` | `approvesAndIssuesOneCorrectNotification()` |
| `verifiesEveryInteraction()` | `deniedOrderNeverWritesOrNotifies()` |
| `shouldCallRiskThenStoreThenMetric()` | `storeFailureMustNotEmitApprovalNotice()` |
| `testVerifyNoMoreInteractions()` | `singleSignatureCommandProducesNoOtherProtocolCalls()` |
| `checkAllMethodsCalledOnce()` | `invalidCommandFailsBeforeBusinessDependencies()` |

Tên tốt giúp review nhận ra ngay: nếu một dòng `verify(metrics)` không có mối liên hệ với tên “không gửi khi bị từ chối”, có thể đó là lời gọi thừa.

Với một test có quá nhiều trách nhiệm, **tách test**: happy path bảo vệ kết quả và payload; denied test bảo vệ không ghi/gửi; failure test bảo vệ không gửi sau lỗi lưu; test chuyên biệt bảo vệ số lần/telemetry nếu thật sự quan trọng.

## 25. Checklist thực hành khi viết Mockito tests

1. **Xác định một hành vi nghiệp vụ quan trọng** bằng câu Given–When–Then.
2. **Tạo SUT thật**, mock dependency có I/O hoặc hành vi không kiểm soát được.
3. **Stub đúng dữ liệu cần cho kịch bản**, không setup chung mọi nhánh.
4. **Assert giá trị hoặc exception trước**, nếu đầu ra đã diễn đạt kết quả.
5. **Verify tác dụng phụ ở ranh giới** khi không thể quan sát đầy đủ qua return value.
6. **Đếm invocation khi số lần là hợp đồng**: chống gửi trùng, giao dịch lặp, retry có giới hạn.
7. **Nếu cần tổng số lần một method**, verify bằng matcher/captor bao phủ mọi payload có thể xuất hiện, không chỉ một `eq(expected)`.
8. **Dùng `verifyNoInteractions` ở đúng cổng bị cấm**, không cấm những cổng đọc cần thiết.
9. **Dùng `never()` khi chỉ một invocation pattern bị cấm**, không cần cấm toàn bộ mock.
10. **Chỉ dùng `verifyNoMoreInteractions`/`only()` trên scope có hợp đồng đóng**; viết lý do trong tên test hoặc review.
11. **Không verify metrics/cache/logging ở test nghiệp vụ** trừ khi chính chúng là yêu cầu.
12. **Không dùng `InOrder` tràn lan**; thứ tự invocation chỉ quan trọng khi hợp đồng yêu cầu.
13. **Để `STRICT_STUBS` giúp giữ fixture sạch**, không coi nó là thay thế assertion.
14. **Ưu tiên DTO bất biến và captor có mục đích**, tránh so sánh metadata biến thiên không liên quan.
15. **Chờ async completion trước khi kết luận về tương tác cuối**, không phụ thuộc `sleep` hoặc thời điểm ngẫu nhiên.
16. **Đánh giá test bằng fault matrix/refactor**, không bằng số lượng dòng `verify`.

## 26. Câu hỏi tự kiểm tra

**Câu 1.** `verifyNoMoreInteractions(mock)` có chứng minh mock chưa bao giờ được gọi không?

**Trả lời:** Không. Nó chỉ xác minh không còn invocation chưa được verify trên mock tại thời điểm kiểm tra. Muốn khẳng định chưa có bất kỳ invocation nào, dùng `verifyNoInteractions(mock)`.

**Câu 2.** Vì sao không nên thêm `verifyNoMoreInteractions(risks, store, notices, metrics)` ở cuối mọi happy-path test?

**Trả lời:** Vì nó cấm các lời gọi chưa verify trên **cả bốn dependency**, kể cả metrics hoặc truy vấn phụ hợp lệ sau refactor. Test có thể thất bại dù hợp đồng duyệt đơn vẫn đúng.

**Câu 3.** `verify(notices).send(expected)` có bảo đảm gateway chỉ gửi đúng một thông báo không?

**Trả lời:** Nó bảo đảm một lời gọi khớp `expected`, nhưng có thể bỏ sót lần gửi khác payload. Nếu hợp đồng cấm mọi lần gửi thêm, dùng `verify(notices, times(1)).send(captor.capture())` rồi kiểm tra nội dung.

**Câu 4.** Nếu risk=DENY, có nên `verifyNoInteractions(risks, store, notices)` không?

**Trả lời:** Không. Service phải gọi `risks` để biết quyết định từ chối. Cần `verifyNoInteractions(store, notices)` vì hai cổng ấy không được có tác dụng phụ.

**Câu 5.** `STRICT_STUBS` có tự bắt lời gọi `send` ngoài dự kiến trên mock `void` chưa stub không?

**Trả lời:** Không mặc định. Strict stubs chủ yếu kiểm tra việc sử dụng stubbing. Muốn bắt gửi sai, phải assert kết quả và verify tương tác nghiệp vụ được phép hoặc bị cấm.

**Câu 6.** Khi nào `verifyNoMoreInteractions` là lựa chọn hợp lý?

**Trả lời:** Khi hợp đồng của một cổng protocol hẹp quy định **chỉ đúng những lời gọi đã nêu mới được phép**; mọi lệnh khác trên cổng đó là vi phạm, và task đã kết thúc ở thời điểm verification.

**Câu 7.** Một refactor thêm metric thời gian xử lý làm test `approve` đỏ. Đó có nhất thiết là bug không?

**Trả lời:** Không. Nếu metric không thay đổi hợp đồng duyệt/gửi, test có thể đang verify thừa. Nên tách yêu cầu telemetry ra test riêng khi cần.

**Câu 8.** `verifyNoMoreInteractions` có chứng minh không có invocation sau khi test kết thúc không?

**Trả lời:** Không. Nó chỉ kiểm tra lịch sử được ghi nhận tại thời điểm gọi. Với async, cần chờ toàn bộ phạm vi công việc hoàn tất trước khi đưa ra kết luận.

**Câu 9.** Làm sao phân biệt verification quan trọng với verification thừa?

**Trả lời:** Nêu một bug cụ thể mà verification sẽ phát hiện. Nếu bỏ verification mà bug nghiệp vụ quan trọng lọt qua, nên giữ. Nếu nó chỉ bắt thêm metric, cache lookup hoặc thứ tự helper hợp lệ, nên cân nhắc bỏ hoặc chuyển sang test chuyên trách.

**Ghi nhớ:** Đừng biến Mockito thành “camera giám sát mọi lời gọi”. Một test tốt kiểm tra **kết quả, dữ liệu đi qua cổng và tác dụng phụ được phép hoặc bị cấm**. `verifyNoInteractions` phù hợp khi **không được chạm dependency**; `never()` khi **một hành vi bị cấm**; `times(n)` khi **số lần là hợp đồng**; `verifyNoMoreInteractions`/`only()` chỉ dành cho **tập tương tác đóng thật sự**. Để `STRICT_STUBS` giúp phát hiện stub thừa, dùng captor để kiểm tra trường nghiệp vụ và chấp nhận những thay đổi triển khai không ảnh hưởng người dùng. Như vậy, test Java vừa phát hiện lỗi quan trọng vừa **bền vững khi refactor**.
