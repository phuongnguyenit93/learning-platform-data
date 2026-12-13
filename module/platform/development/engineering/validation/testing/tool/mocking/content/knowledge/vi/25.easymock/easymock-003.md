# Phân biệt mock mặc định, strict mock và nice mock

> **Chương:** EasyMock. **Module:** `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING`. Bài này giúp người học nhận biết sự khác nhau giữa `EasyMock.createMock(...)`, `createStrictMock(...)` và `createNiceMock(...)`: loại nào kiểm tra **thứ tự gọi**, loại nào từ chối **lời gọi không được ghi nhận**, và loại nào cho phép lời gọi bất ngờ mà không báo lỗi ngay. Qua ví dụ Java 17 và JUnit Jupiter, người học thực hành chu trình **record → replay → verify**, kiểm tra đối số, thu dữ liệu bằng `Capture` và quyết định mức độ kiểm chứng tương tác vừa đủ. Bài đặt EasyMock trong ngữ cảnh học test double/Mockito, không đánh đồng “strict” hay “nice” của hai thư viện.

## 1. Ba chế độ trả lời ba câu hỏi khác nhau

EasyMock là thư viện tạo test double, thường cho interface hoặc dependency được SUT gọi. Với EasyMock, test có thể **ghi lại những lời gọi mong đợi**, chuyển mock sang trạng thái thực thi, sau đó xác minh lời gọi đã xảy ra.

Ba loại mock thường gặp:

- **Mock mặc định** (`createMock`): những lời gọi đã được ghi nhận phải xảy ra đúng số lần và với đối số phù hợp; **không yêu cầu thứ tự** giữa các lời gọi dự kiến. Lời gọi không được mong đợi thường gây lỗi ngay trong giai đoạn replay.
- **Strict mock** (`createStrictMock`): như mock mặc định, nhưng **thứ tự lời gọi được kiểm tra**. Khi SUT gọi một phương thức lệch vị trí so với kỳ vọng đã ghi, test thất bại.
- **Nice mock** (`createNiceMock`): không bắt buộc thứ tự các lời gọi được ghi nhận, và **cho phép lời gọi không mong đợi**, trả giá trị mặc định phù hợp với kiểu trả về thay vì thất bại ngay. Tuy nhiên, **những kỳ vọng đã ghi vẫn phải được thỏa mãn** khi `verify`.

| Tình huống | `createMock` — mặc định | `createStrictMock` | `createNiceMock` |
| --- | --- | --- | --- |
| Lời gọi đúng method, đối số, số lần | Chấp nhận | Chấp nhận nếu **đúng thứ tự** | Chấp nhận |
| Hai lời gọi dự kiến xảy ra **ngược thứ tự ghi nhận** | Thường chấp nhận | **Thất bại** | Thường chấp nhận |
| Gọi thêm method **không ghi kỳ vọng** | Thường **thất bại ngay** | Thường **thất bại ngay** | Chấp nhận, trả **default value** nếu có return |
| Thiếu lời gọi đã ghi là bắt buộc | `verify` thất bại | `verify` thất bại | **`verify` vẫn thất bại** |
| Mục tiêu chính | Bảo vệ những tương tác được khai báo, không khóa thứ tự | Bảo vệ trình tự là **contract** | Cho phép tương tác phụ/không quan trọng có chủ đích |

**Từ khóa đáng nhớ:** *Default kiểm tra lời gọi; strict kiểm tra cả thứ tự; nice dung thứ lời gọi không mong đợi.*

Đừng suy ra từ chữ “nice” rằng test không còn kiểm tra gì. Nó vẫn kiểm tra các expectation đã đặt, nhưng dễ bỏ sót những lời gọi phụ đáng lẽ phải bị cấm. Ngược lại, đừng dùng strict chỉ để test có vẻ “mạnh”: nếu thứ tự không nằm trong yêu cầu, test strict dễ gãy sau refactor hợp lệ.

## 2. Chu trình record → replay → verify của EasyMock

Khác với kiểu sử dụng Mockito phổ biến, EasyMock cổ điển tổ chức mock qua ba giai đoạn rõ:

```text
                1. RECORD
  createMock(...)/createStrictMock(...)/createNiceMock(...)
              |
     Ghi expectation bằng lời gọi method trên mock
     expect(...).andReturn(...)      <- method có giá trị trả
     mock.voidMethod(...)            <- method void
     expectLastCall().once()         <- số lần/điều kiện
              |
              v
                 2. REPLAY
            replay(mock)
              |
     SUT thật gọi dependency mock
     EasyMock đối chiếu lời gọi thực tế với kỳ vọng
              |
              v
                 3. VERIFY
            verify(mock)
              |
     Kiểm tra các expectation bắt buộc đã được đáp ứng
```

Một ví dụ nhỏ với method trả kết quả:

```java
import static org.easymock.EasyMock.*;

interface StockPort {
    boolean reserve(String sku, int quantity);
}

StockPort stock = createMock(StockPort.class);

// RECORD: lời gọi này phải trả true và được gọi một lần.
expect(stock.reserve("PEN", 2)).andReturn(true).once();

replay(stock); // Chuyển sang REPLAY.

boolean reserved = stock.reserve("PEN", 2);

org.junit.jupiter.api.Assertions.assertTrue(reserved);
verify(stock); // Đảm bảo kỳ vọng đã được đáp ứng.
```

Đoạn trên là snippet minh họa đặt trong method Java/JUnit; phần `interface` cần được khai báo ở vị trí phù hợp trong source file thật.

**Ý nghĩa của từng công cụ:**

- `expect(...).andReturn(...)`: lập phản hồi và expectation cho method **có kiểu trả về**.
- `expectLastCall()`: thao tác với kỳ vọng cuối cùng, đặc biệt hữu ích cho method `void`. `once()` quy định gọi một lần; cũng có các cấu hình số lần khác.
- `replay(...)`: kết thúc record, chuyển sang giai đoạn SUT sử dụng mock.
- `verify(...)`: xác minh các expectation bắt buộc đã xảy ra đủ lần.
- `reset(...)`: đưa mock về trạng thái ghi kỳ vọng mới, nhưng thường **không cần** nếu mỗi test tạo mock riêng.

**Lỗi dễ mắc:** quên `replay(mock)` rồi gọi SUT. Khi đó lời gọi có thể đang được diễn giải như đang ghi expectation, khiến kết quả hoặc thông báo lỗi rất khó hiểu. Quên `verify(mock)` có thể làm test không phát hiện các expectation bắt buộc bị bỏ qua, nhất là với nice mock.

### Method void được record thế nào?

```java
interface AuditPort {
    void write(String event);
}

AuditPort audit = createMock(AuditPort.class);

audit.write("SENT"); // Ghi method void trong RECORD.
expectLastCall().once();

replay(audit);
audit.write("SENT"); // Lời gọi trong REPLAY.
verify(audit);
```

Không viết `expect(audit.write("SENT"))` vì `write` trả `void`, không có biểu thức giá trị để truyền vào `expect`. Đây là khác biệt cú pháp, không liên quan việc chọn default, strict hay nice.

## 3. Ví dụ production: một service có tương tác bắt buộc và một tương tác phụ

Ta dùng một service gửi lời chào tới người dùng. Contract nghiệp vụ:

1. Từ chối command có email/tên rỗng trước khi gọi dependency.
2. Chuẩn hóa email/tên, tạo message.
3. Gọi `NotificationPort.prepare(email)` rồi `NotificationPort.submit(message)`.
4. Tùy cấu hình, có thể ghi thêm metric `WELCOME_SENT`.
5. Trả message đã tạo.

SUT luôn phải là **đối tượng thật**. Test sẽ mock `NotificationPort`, là dependency ở ranh giới giao tiếp bên ngoài.

Đặt `src/main/java/training/easymockmodes/WelcomeNotificationService.java`:

```java
package training.easymockmodes;

import java.util.Objects;

record WelcomeCommand(String email, String displayName) {}

record NotificationMessage(
        String recipient,
        String subject,
        String body
) {}

interface NotificationPort {
    void prepare(String normalizedEmail);
    void submit(NotificationMessage message);
    void metric(String eventName);
}

public final class WelcomeNotificationService {
    private final NotificationPort port;

    public WelcomeNotificationService(NotificationPort port) {
        this.port = Objects.requireNonNull(port, "port");
    }

    public NotificationMessage send(
            WelcomeCommand command,
            boolean collectMetrics
    ) {
        if (command == null
                || command.email() == null
                || command.email().isBlank()
                || command.displayName() == null
                || command.displayName().isBlank()) {
            throw new IllegalArgumentException(
                    "Invalid welcome command"
            );
        }

        String email = command.email().trim();
        String name = command.displayName().trim();

        NotificationMessage message = new NotificationMessage(
                email,
                "Chào mừng",
                "Xin chào " + name
        );

        port.prepare(email);
        port.submit(message);

        if (collectMetrics) {
            port.metric("WELCOME_SENT");
        }

        return message;
    }
}
```

Các `record` và `interface` package-private để có thể đặt cùng file với một lớp `public`. Dùng Java 17+ để có record, và tạo test trong cùng package `training.easymockmodes` để truy cập chúng.

**Quan trọng:** bài dùng `metric` làm một tương tác *tùy chọn trong kịch bản* để minh họa nice mock. Trong sản phẩm thực, nếu metric là yêu cầu bắt buộc hoặc cấm phát sinh trên một nhánh nào đó, **không nên âm thầm bỏ qua** lời gọi ấy.

## 4. Mock mặc định: kiểm tra lời gọi, không khóa thứ tự

`createMock(NotificationPort.class)` tạo mock có kiểm tra kỳ vọng nhưng **không kiểm tra thứ tự mặc định**.

Test sau cố ý ghi hai expectation **ngược với thứ tự SUT gọi thật**, để thấy default mock vẫn chấp nhận khi cả hai đều xảy ra đủ số lần và đúng đối số.

Đặt `src/test/java/training/easymockmodes/DefaultMockTest.java`:

```java
package training.easymockmodes;

import org.junit.jupiter.api.Test;

import static org.easymock.EasyMock.createMock;
import static org.easymock.EasyMock.expectLastCall;
import static org.easymock.EasyMock.replay;
import static org.easymock.EasyMock.verify;
import static org.junit.jupiter.api.Assertions.assertEquals;

class DefaultMockTest {

    @Test
    void mockMacDinhKhongBatThuTuGhiExpectation() {
        NotificationPort port = createMock(NotificationPort.class);
        WelcomeNotificationService sut =
                new WelcomeNotificationService(port);

        WelcomeCommand command =
                new WelcomeCommand(" a@example.test ", " An ");
        NotificationMessage expected = new NotificationMessage(
                "a@example.test", "Chào mừng", "Xin chào An"
        );

        // RECORD: cố ý ghi submit trước prepare.
        port.submit(expected);
        expectLastCall().once();
        port.prepare("a@example.test");
        expectLastCall().once();

        replay(port);

        // Code thật gọi prepare trước submit.
        NotificationMessage actual = sut.send(command, false);

        assertEquals(expected, actual);
        verify(port);
    }
}
```

Tại đây:

- Dù ghi `submit` trước `prepare`, default mock không bắt buộc thứ tự giữa các expectation.
- `expectLastCall().once()` làm rõ mỗi lời gọi cần xuất hiện một lần; mặc định một expectation thông thường cũng là một lần.
- `verify(port)` xác nhận cả hai expectation đã được đáp ứng.
- `assertEquals(expected, actual)` của JUnit kiểm tra dữ liệu do SUT tạo, **không chỉ** kiểm tra EasyMock.

**Default không có nghĩa “nice”:** nếu `sut.send(command, true)` gọi thêm `metric("WELCOME_SENT")` trong cùng test trên, lời gọi metric chưa được ghi kỳ vọng và default mock sẽ báo lỗi. Đó là sự khác biệt căn bản giữa default và nice.

### Một test cố ý minh họa unexpected call

```java
@Test
void mockMacDinhTuChoiLoiGoiMetricKhongDuocGhi() {
    NotificationPort port = createMock(NotificationPort.class);
    WelcomeNotificationService sut =
            new WelcomeNotificationService(port);

    NotificationMessage expected = new NotificationMessage(
            "a@example.test", "Chào mừng", "Xin chào An"
    );
    port.prepare("a@example.test");
    expectLastCall().once();
    port.submit(expected);
    expectLastCall().once();

    replay(port);

    org.junit.jupiter.api.Assertions.assertThrows(
            AssertionError.class,
            () -> sut.send(
                    new WelcomeCommand("a@example.test", "An"),
                    true
            )
    );
}
```

Snippet này có thể thêm vào `DefaultMockTest` và dùng các import đã có. `assertThrows(AssertionError.class, ...)` dùng để **dạy cơ chế**; trong test nghiệp vụ thường không cố tạo ra một expectation thiếu để xem framework ném lỗi. Không cần gọi `verify` sau một replay đã cố ý thất bại vì unexpected call.

## 5. Strict mock: thứ tự thực sự được kiểm tra

`createStrictMock(...)` giữ yêu cầu về method, đối số và số lần của mock mặc định, đồng thời thực thi **thứ tự ghi nhận kỳ vọng**.

Với `WelcomeNotificationService`, nếu API `NotificationPort` thực sự yêu cầu `prepare` trước `submit` (ví dụ mở transaction trước khi ghi), thứ tự ấy có thể là contract.

Đặt `src/test/java/training/easymockmodes/StrictMockTest.java`:

```java
package training.easymockmodes;

import org.junit.jupiter.api.Test;

import static org.easymock.EasyMock.createStrictMock;
import static org.easymock.EasyMock.expectLastCall;
import static org.easymock.EasyMock.replay;
import static org.easymock.EasyMock.verify;
import static org.junit.jupiter.api.Assertions.assertEquals;

class StrictMockTest {

    @Test
    void strictMockChapNhanThuTuPrepareRoiSubmit() {
        NotificationPort port =
                createStrictMock(NotificationPort.class);

        WelcomeCommand command =
                new WelcomeCommand("a@example.test", "An");
        NotificationMessage expected = new NotificationMessage(
                "a@example.test", "Chào mừng", "Xin chào An"
        );

        // RECORD đúng thứ tự hợp đồng.
        port.prepare("a@example.test");
        expectLastCall().once();
        port.submit(expected);
        expectLastCall().once();

        replay(port);

        WelcomeNotificationService sut =
                new WelcomeNotificationService(port);
        assertEquals(expected, sut.send(command, false));
        verify(port);
    }
}
```

Nếu recording ghi `submit` rồi `prepare` nhưng code thật vẫn gọi `prepare` trước, strict mock phát hiện sai thứ tự ngay trong replay. Đoạn test minh họa thất bại:

```java
@Test
void strictMockPhatHienThuTuExpectationBiNguoc() {
    NotificationPort port =
            createStrictMock(NotificationPort.class);

    NotificationMessage expected = new NotificationMessage(
            "a@example.test", "Chào mừng", "Xin chào An"
    );

    // RECORD đảo thứ tự so với đường chạy SUT.
    port.submit(expected);
    expectLastCall().once();
    port.prepare("a@example.test");
    expectLastCall().once();

    replay(port);

    WelcomeNotificationService sut =
            new WelcomeNotificationService(port);

    org.junit.jupiter.api.Assertions.assertThrows(
            AssertionError.class,
            () -> sut.send(
                    new WelcomeCommand("a@example.test", "An"),
                    false
            )
    );
}
```

Snippet thứ hai đặt trong `StrictMockTest` có các import đã khai báo. Đừng dùng loại test cố ý thất bại này làm “kiểm tra chất lượng” chính cho sản phẩm: mục tiêu là minh họa **strict khác default ở việc kiểm tra thứ tự**.

### Thứ tự nào thật sự đáng kiểm tra?

Thứ tự phù hợp để khóa trong test:

- `beginTransaction` phải xảy ra trước `commit`.
- `authenticate` phải xảy ra trước `sendSensitiveData`.
- `reserve` phải xảy ra trước `publishConfirmed` nếu đây là yêu cầu hệ thống.
- `prepare` phải có trước `submit` nếu API collaborator quy định.

Thứ tự thường **không** nên khóa:

- Gọi getter A trước getter B.
- Đọc cấu hình trước/ sau khi tạo một biến tạm.
- Hai lời gọi độc lập có thể hoán đổi mà không ảnh hưởng kết quả.
- Chi tiết helper nội bộ bị thay đổi khi refactor.

**Strict mock không tự làm test tốt hơn**. Nó chỉ làm điều kiện tương tác chặt hơn. Nếu điều kiện đó không thuộc contract, test sẽ giòn.

## 6. Nice mock: chấp nhận lời gọi bất ngờ nhưng không bỏ expectation đã ghi

`createNiceMock(...)` khác default/strict ở cách xử lý **lời gọi không mong đợi**: thay vì ném lỗi ngay, mock cho phép lời gọi đó và trả về giá trị mặc định phù hợp. Với method `void` như `metric(...)`, lời gọi bất ngờ được chấp nhận mà không cần phản hồi.

Đặt `src/test/java/training/easymockmodes/NiceMockTest.java`:

```java
package training.easymockmodes;

import org.junit.jupiter.api.Test;

import static org.easymock.EasyMock.createNiceMock;
import static org.easymock.EasyMock.expectLastCall;
import static org.easymock.EasyMock.replay;
import static org.easymock.EasyMock.verify;
import static org.junit.jupiter.api.Assertions.assertEquals;

class NiceMockTest {

    @Test
    void niceMockChoPhepMetricPhuNgoaiExpectation() {
        NotificationPort port =
                createNiceMock(NotificationPort.class);

        NotificationMessage expected = new NotificationMessage(
                "a@example.test", "Chào mừng", "Xin chào An"
        );

        // Hai lời gọi này vẫn BẮT BUỘC xảy ra một lần.
        port.prepare("a@example.test");
        expectLastCall().once();
        port.submit(expected);
        expectLastCall().once();

        replay(port);

        WelcomeNotificationService sut =
                new WelcomeNotificationService(port);
        NotificationMessage actual = sut.send(
                new WelcomeCommand("a@example.test", "An"),
                true // SUT có gọi thêm metric("WELCOME_SENT").
        );

        assertEquals(expected, actual);
        verify(port);
    }
}
```

`verify(port)` vẫn đảm bảo `prepare` và `submit` đã xảy ra như đã record. Lời gọi `metric("WELCOME_SENT")` không có expectation nhưng **nice mock bỏ qua** vì đó là một interaction chưa được ghi.

Cần phân biệt hai việc:

- **Lời gọi bất ngờ:** nice mock có thể dung thứ.
- **Lời gọi mong đợi nhưng không xảy ra:** `verify` vẫn có thể fail.

Nếu test đã yêu cầu `port.submit(expected)` nhưng SUT không thực hiện hoặc gọi `submit(other)` thay vào đó, kỳ vọng `submit(expected)` vẫn chưa được đáp ứng. Nice mock không miễn trách nhiệm của các expectation đã ghi.

### Vì sao nice mock có thể nguy hiểm?

Giả sử ta chỉ viết:

```java
NotificationPort port = createNiceMock(NotificationPort.class);
replay(port);

// Không ghi bất kỳ expectation nào cho prepare/submit/metric.
WelcomeNotificationService sut =
        new WelcomeNotificationService(port);

NotificationMessage actual = sut.send(
        new WelcomeCommand("a@example.test", "An"), true
);
assertEquals("a@example.test", actual.recipient());
verify(port);
```

Test có thể pass dù **không kiểm tra** rằng `submit` được gọi với request đúng. Đây là *false confidence*: API mock chấp nhận tất cả interaction, test chỉ assert đầu ra SUT. Nếu việc thực sự gửi thông điệp là contract quan trọng, phải ghi expectation `submit(expected)` (hoặc dùng cách quan sát tương đương).

**Quy tắc:** nice mock chỉ thích hợp khi các tương tác phụ không quan trọng được phép thay đổi, nhưng vẫn có assertion/expectation mạnh ở ranh giới nghiệp vụ.

## 7. Giá trị mặc định của nice mock và rủi ro che nhánh lỗi

EasyMock nice mock trả giá trị mặc định khi nhận lời gọi chưa được kỳ vọng. Ví dụ với interface đơn giản:

```java
interface PricingDirectory {
    int feeCents(String sku);
    boolean supported(String sku);
    String providerName(String sku);
}
```

Test minh họa:

```java
package training.easymockmodes;

import org.junit.jupiter.api.Test;

import static org.easymock.EasyMock.createNiceMock;
import static org.easymock.EasyMock.replay;
import static org.easymock.EasyMock.verify;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertNull;

class NiceReturnValuesTest {
    @Test
    void loiGoiKhongGhiKyVongNhanDefaultValue() {
        PricingDirectory prices =
                createNiceMock(PricingDirectory.class);

        replay(prices);

        assertEquals(0, prices.feeCents("SKU-1"));
        assertFalse(prices.supported("SKU-1"));
        assertNull(prices.providerName("SKU-1"));

        verify(prices);
    }
}
```

Với kiểu `int`, giá trị mặc định là `0`; với `boolean` là `false`; với `String` là `null` trong ví dụ. Không nên mặc nhiên suy ra rằng mọi kiểu phức tạp đều có default value thích hợp cho domain model.

**Bẫy nguy hiểm:** Nếu SUT dùng `feeCents` và nice mock trả `0` dù test quên record, bài test có thể xanh nhờ “phí bằng 0” đúng tình cờ. Nhưng production có thể phải thu phí thật. Tương tự, `supported` trả `false` có thể khiến service bỏ qua một nhánh mà test tưởng đã thực hiện.

Để kiểm tra nhánh nghiệp vụ dựa vào giá trị từ dependency, hãy **ghi expectation có phản hồi rõ**:

```java
PricingDirectory prices =
        createNiceMock(PricingDirectory.class);

org.easymock.EasyMock.expect(prices.feeCents("SKU-1"))
        .andReturn(2_500)
        .once();

replay(prices);
assertEquals(2_500, prices.feeCents("SKU-1"));
verify(prices);
```

Test này vẫn không thay cho kiểm thử logic tính phí thật: `2_500` là số mà test tự cấu hình. Nó chỉ minh họa cách tạo phản hồi có kiểm soát; test tốt phải gọi **SUT thật** và assert hành vi được suy ra từ phản hồi đó.

## 8. Nice không làm expectation bắt buộc biến mất

Một ngộ nhận phổ biến: “Nice mock không cần `verify` và sẽ không báo lỗi khi thiếu lời gọi.” Điều đó **sai** đối với expectation bắt buộc đã được ghi.

Ví dụ:

```java
@Test
void niceMockVanPhatHienExpectationBiThieu() {
    NotificationPort port =
            createNiceMock(NotificationPort.class);

    // Test đòi submit một message khác với message SUT tạo.
    NotificationMessage required = new NotificationMessage(
            "other@example.test", "Chào mừng", "Xin chào An"
    );

    port.submit(required);
    expectLastCall().once();

    replay(port);

    WelcomeNotificationService sut =
            new WelcomeNotificationService(port);
    sut.send(
            new WelcomeCommand("a@example.test", "An"),
            true
    );

    // Các lời gọi không khớp được nice mock dung thứ,
    // nhưng expectation submit(required) vẫn chưa xảy ra.
    org.junit.jupiter.api.Assertions.assertThrows(
            AssertionError.class,
            () -> verify(port)
    );
}
```

Đoạn này đặt trong `NiceMockTest`, dùng import `createNiceMock`, `expectLastCall`, `replay`, `verify` đã có. Nó minh họa hậu quả của một expectation chưa thỏa mãn; trong test nghiệp vụ, hãy viết expectation đúng và để test fail một cách tự nhiên nếu SUT vi phạm.

**Phân biệt rõ:** nice mock **cho phép lời gọi không mong đợi**, chứ **không tuyên bố tất cả expectation tùy chọn**.

Nếu muốn kỳ vọng **một lời gọi có thể có hoặc không**, EasyMock có cấu hình số lần phù hợp như `anyTimes()` khi đúng contract. Nhưng `anyTimes()` và nice mock là hai khái niệm khác: một cái định nghĩa phạm vi số lần của **một expectation**; cái kia ảnh hưởng cách mock xử lý **lời gọi bất ngờ**.

## 9. Sự khác nhau khi SUT thêm một lời gọi mới

Giả sử ban đầu SUT chỉ gọi:

```java
port.prepare(email);
port.submit(message);
```

Sau một refactor hợp lệ, hệ thống bổ sung:

```java
port.prepare(email);
port.submit(message);
port.metric("WELCOME_SENT");
```

Điều gì xảy ra nếu test chỉ ghi expectation cho `prepare` và `submit`?

| Mock | Kết quả | Điều test đang ngầm yêu cầu |
| --- | --- | --- |
| **Default** | Thất bại khi gặp `metric` không được ghi | Không có interaction nào ngoài expectation đã khai báo. |
| **Strict** | Thất bại khi gặp `metric`, đồng thời yêu cầu thứ tự đã ghi | Không có interaction thêm **và** đúng trình tự. |
| **Nice** | Cho phép `metric`, `verify` vẫn kiểm tra `prepare`/`submit` | Những interaction phụ không ghi có thể xuất hiện. |

Nếu metric thực sự là nghiệp vụ bắt buộc (ví dụ audit pháp lý), nice mock có thể che lỗi. Nếu đó chỉ là quan sát hệ thống không liên quan yêu cầu của test, default mock có thể khiến test gãy mỗi khi implementation thay đổi. Khi ấy một nice mock **có chủ đích và expectation cụ thể** có thể là lựa chọn thực tế.

Trước khi đổi mock từ default sang nice chỉ vì một lời gọi mới khiến test fail, hãy xác nhận:

1. Lời gọi mới có được phép xảy ra trong kịch bản không?
2. Nó có side effect không được phép, chi phí cao hoặc làm thay đổi hợp đồng không?
3. Test hiện tại có đang xác minh điều quan trọng nhất không?
4. Có thể thiết kế dependency tách bạch hơn để metric/audit không làm tất cả test bám vào một interface quá lớn không?

## 10. EasyMock strict không đồng nghĩa Mockito STRICT_STUBS

Vì module học tập chủ yếu thực hành Mockito, rất dễ mang nhầm ý nghĩa của chữ “strict” sang EasyMock.

| Khái niệm | EasyMock | Mockito |
| --- | --- | --- |
| Mock cơ bản | `EasyMock.createMock(Type.class)` với **record → replay → verify** | `Mockito.mock(Type.class)`; thường stub bằng `when(...).thenReturn(...)` và dùng `verify(...)` trực tiếp. |
| Kiểm tra thứ tự | `createStrictMock(...)`: kiểm tra thứ tự expectation của mock | Dùng `InOrder` khi thực sự cần thứ tự; `Mockito.mock(...)` không tự trở thành strict-order mock. |
| Unused stubbing | Không cùng cơ chế/thuật ngữ với Mockito `STRICT_STUBS` | `STRICT_STUBS` giúp phát hiện unused stubs và một số mismatch tùy cấu hình. |
| Lời gọi chưa stub/chưa kỳ vọng | Default EasyMock thường thất bại trong replay | Mock thông thường của Mockito thường trả default answer, ghi invocation; test phải verify nếu điều đó quan trọng. |
| Cho phép unexpected calls | `createNiceMock(...)` | Không có tương đương một-một qua `Mockito.lenient()`. |
| Theo dõi đối số | `Capture<T>` và `capture(...)` | `ArgumentCaptor<T>` và `capture()`. |

**Đặc biệt:** `Mockito.lenient()` chủ yếu nới lỏng **kiểm tra nghiêm ngặt liên quan tới stubbing**. Nó **không phải** bản dịch tương đương của `EasyMock.createNiceMock()`. Nice mock của EasyMock quyết định cách xử lý lời gọi không mong đợi **ngay trong replay**.

### So sánh phong cách code

Cùng một ranh giới `reserve`:

```java
// EasyMock:
StockPort easy = EasyMock.createMock(StockPort.class);
EasyMock.expect(easy.reserve("PEN", 2)).andReturn(true);
EasyMock.replay(easy);

boolean result = easy.reserve("PEN", 2);

EasyMock.verify(easy);
```

```java
// Mockito:
StockPort mockito = Mockito.mock(StockPort.class);
Mockito.when(mockito.reserve("PEN", 2)).thenReturn(true);

boolean result = mockito.reserve("PEN", 2);

Mockito.verify(mockito).reserve("PEN", 2);
```

Hai ví dụ này minh họa API, **không thay thế test nghiệp vụ** vì chúng chỉ gọi lại chính mock. Trong test thật, bước Act phải gọi SUT, còn mock chỉ đóng vai trò collaborator.

Nhận xét quan trọng: EasyMock kỳ vọng được ghi **trước** khi gọi `replay`; Mockito cho phép stubbing và verification theo API riêng. Không trộn lẫn `EasyMock.replay(mockitoMock)` hoặc `Mockito.verify(easyMock)` rồi kỳ vọng thư viện hiểu chung trạng thái của nhau.

## 11. Thu đối số trong EasyMock: Capture tương tự vai trò ArgumentCaptor

Nếu SUT tạo một đối tượng phức tạp và gọi `port.submit(message)`, ta có thể muốn kiểm tra từng field của message thực tế thay vì chỉ so sánh object.

EasyMock cung cấp `Capture<T>` và matcher `capture(...)`:

```java
package training.easymockmodes;

import org.easymock.Capture;
import org.junit.jupiter.api.Test;

import static org.easymock.EasyMock.capture;
import static org.easymock.EasyMock.createMock;
import static org.easymock.EasyMock.expectLastCall;
import static org.easymock.EasyMock.newCapture;
import static org.easymock.EasyMock.replay;
import static org.easymock.EasyMock.verify;
import static org.junit.jupiter.api.Assertions.assertEquals;

class CapturingMessageTest {

    @Test
    void layMessageDuocSutTaoVaGuiRa() {
        NotificationPort port = createMock(NotificationPort.class);
        WelcomeNotificationService sut =
                new WelcomeNotificationService(port);

        Capture<NotificationMessage> messageCapture = newCapture();

        // RECORD: prepare có đối số cụ thể; submit thu đối số thực.
        port.prepare("a@example.test");
        expectLastCall().once();

        port.submit(capture(messageCapture));
        expectLastCall().once();

        replay(port);

        sut.send(
                new WelcomeCommand(" a@example.test ", " An "),
                false
        );

        verify(port);

        NotificationMessage sent = messageCapture.getValue();
        assertEquals("a@example.test", sent.recipient());
        assertEquals("Chào mừng", sent.subject());
        assertEquals("Xin chào An", sent.body());
    }
}
```

**Tác dụng:** `Capture` thu dữ liệu từ **invocation thật trên mock** trong lúc SUT chạy. Nó không thể đọc trạng thái bên trong SUT hoặc chứng minh một gateway HTTP thật đã gửi thành công.

Trong ví dụ record `NotificationMessage` có `equals` theo giá trị, cách đơn giản cũng có thể là:

```java
port.submit(new NotificationMessage(
        "a@example.test", "Chào mừng", "Xin chào An"
));
expectLastCall().once();
```

Dùng `Capture` khi cần inspect vài trường, dữ liệu tạo động hoặc kiểu phức tạp khó so sánh trực tiếp. Không biến mọi test thành bài tập captor nếu expected object đã rõ.

## 12. Matcher và số lần gọi: mức độ nghiêm ngặt không thay quy tắc

EasyMock hỗ trợ matcher cho các expectation, ví dụ `eq(...)`, `anyString()`, `anyInt()` và matcher theo kiểu. Khi record một method có nhiều tham số, nếu dùng matcher cho một đối số, hãy dùng matcher nhất quán cho các đối số còn lại của cùng lời gọi.

Ví dụ:

```java
interface MessageQueue {
    boolean enqueue(String topic, String payload);
}

MessageQueue queue = EasyMock.createMock(MessageQueue.class);

EasyMock.expect(queue.enqueue(
        EasyMock.eq("notifications"),
        EasyMock.anyString()
)).andReturn(true).once();

EasyMock.replay(queue);
```

Snippet này là phần Arrange của test, chưa gọi SUT và chưa xác minh đủ kỳ vọng. Một test đúng phải gọi SUT thực sự enqueue, sau đó assert output và `verify(queue)`.

**Tránh matcher quá rộng:** `anyString()` có thể làm test không phát hiện payload sai nếu không có assertion hoặc captor bổ sung. Với payload cố định thuộc contract, dùng `eq(expectedPayload)` thường mạnh hơn.

### Cấu hình số lần

```java
port.metric("WELCOME_SENT");
expectLastCall().once();       // Gọi một lần.

port.metric("HEARTBEAT");
expectLastCall().anyTimes();   // Cho phép 0 hoặc nhiều lần.
```

Đây là ví dụ code trong **giai đoạn record** trên mock `port` chưa gọi `replay`. `once()` và `anyTimes()` áp dụng cho **các expectation cụ thể**; không biến toàn bộ mock từ default sang nice hoặc strict.

Nếu metric được phép phát tùy ý nhưng các thao tác khác vẫn phải đúng, cân nhắc `anyTimes()` cho metric thay vì chuyển **toàn bộ** mock sang nice. Cách này chỉ nới lỏng điều kiện đúng ở một tương tác đã biết, giữ khả năng bắt những lời gọi bất ngờ khác.

### Strictness nên đặt đúng ý nghĩa nghiệp vụ

Một cách chọn:

- Test cần đúng **đối số và số lần**, không quan tâm thứ tự → default mock.
- Test thực sự cần đúng **thứ tự giao thức** → strict mock hoặc một kiểm tra thứ tự được thiết kế cho boundary đó.
- Test cho phép **những lời gọi khác ngoài expectation** vì chúng không liên quan contract → nice mock có chủ đích, nhưng vẫn phải ghi các expectation bắt buộc.
- Chỉ **một lời gọi** là tùy chọn/cho phép nhiều lần → cân nhắc expectation `anyTimes()` thay vì nice cho cả mock.

## 13. Những lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| `Unexpected method call` ngay lúc gọi SUT | Default/strict mock nhận lời gọi chưa record, sai đối số hoặc quá số lần | Xem SUT có sai contract không, rồi sửa expectation hoặc chọn mức phù hợp. |
| Test fail khi đổi thứ tự hai lời gọi độc lập | Dùng strict mock để khóa thứ tự không quan trọng | Dùng default mock nếu thứ tự không thuộc contract. |
| Test nice pass dù SUT quên gọi một collaborator quan trọng | Không hề record expectation bắt buộc | Ghi expectation `submit(expected)` và luôn `verify`. |
| `verify` fail trên nice mock | Expectation bắt buộc chưa xảy ra dù mock dung thứ lời gọi khác | Xem đối số và số lần thực tế; không cho rằng nice bỏ kiểm tra. |
| Lời gọi kiểu `int` trả `0` làm test xanh bất ngờ | Nice mock dùng giá trị mặc định cho method chưa record | Ghi expectation và phản hồi cụ thể nếu kết quả là đầu vào quan trọng. |
| Gọi SUT trước `replay` | Mock còn trong record mode | Hoàn tất Arrange/expectation, gọi `replay`, rồi mới Act. |
| Quên `verify` | Kỳ vọng còn thiếu có thể không bị phát hiện ở cuối test | Gọi `verify` sau khi SUT chạy, trừ test cố ý chứng minh replay thất bại. |
| Dùng `expect(mock.voidMethod())` | Java method void không trả giá trị | Gọi method void trong record rồi dùng `expectLastCall()`. |
| `AssertionError` khi kỳ vọng quá chặt | SUT refactor hợp lệ nhưng test bám chi tiết | Chỉ record các interaction thuộc contract; không khóa getter/helper tùy tiện. |
| Lẫn EasyMock strict và Mockito STRICT_STUBS | Hai thuật ngữ bảo vệ điều khác nhau | EasyMock strict kiểm tra thứ tự; Mockito strict stubs kiểm tra stubbing. |
| Test gọi lại mock thay vì gọi SUT | Test chỉ xác nhận framework trả đúng stub | Tạo SUT thật, để SUT gọi collaborator và assert behavior. |
| Hai test ảnh hưởng lẫn nhau | Dùng chung mock hoặc quên thiết lập/đóng đúng vòng đời | Tạo mock mới trong mỗi test; tránh shared mutable state. |
| Capture không có giá trị | Lời gọi được record chưa xảy ra đúng như kỳ vọng | Kiểm tra invocation và `verify` trước khi `getValue()`. |
| Matcher che sai dữ liệu | Dùng matcher quá rộng cho field quan trọng | Dùng `eq(...)` cụ thể hoặc `Capture` để assert nội dung. |

**Cách debug có thứ tự:** kiểm tra mock được tạo từ factory nào; các expectation đã record là gì; SUT có chạy sau `replay` không; lỗi nằm ở **unexpected call trong replay**, **wrong order**, hay **unmet expectation khi verify**. Mỗi loại nói về một vấn đề khác nhau.

## 14. Khi nào không nên chọn một trong ba loại EasyMock?

Dù EasyMock cho phép mock interface hoặc nhiều class cụ thể theo khả năng phiên bản/runtime, không phải dependency nào cũng nên bị mock.

### Logic thuần → dùng lớp thật

Một `ShippingFeeCalculator` tính theo cân nặng hoặc tổng tiền mà không có I/O thường nên được tạo thật và kiểm tra bằng JUnit assertions. Mock nó rồi tự trả con số kỳ vọng chỉ kiểm tra dữ liệu test đã cung cấp.

### Repository cần trạng thái → cân nhắc fake

Một fake repository dùng `Map` trong bộ nhớ có thể mô phỏng `save` và `find` qua nhiều bước, giúp test workflow rõ hơn nhiều expectation rời rạc. Tuy nhiên, fake không chứng minh SQL/transaction thật đúng.

### HTTP/database/queue thật → mock tại ranh giới

Đây là nơi default/nice/strict mock có thể hữu ích trong unit test của service. Nhưng để kiểm tra chính adapter HTTP hoặc JDBC, cần contract/integration test riêng với hệ thống giả lập thích hợp hoặc môi trường test thật.

### Spy/partial mocking → có rủi ro side effect

Một partial mock hoặc spy (tùy công cụ) có thể chạy method thật và side effect khi setup/gọi. Đừng chọn spy chỉ vì mock default quá nghiêm; xem lại trách nhiệm và cấu trúc dependency. Mục tiêu là giữ SUT chạy thật và cô lập ranh giới ngoài, không phải mô phỏng toàn bộ thuật toán đang kiểm tra.

## 15. Bài thực hành tự kiểm tra

### Bài A — Dự đoán kết quả ba chế độ

Cho hai lời gọi được record theo thứ tự `port.submit(message)` rồi `port.prepare(email)`, trong khi SUT thực tế gọi `prepare` rồi `submit`, không có metric.

Hãy dự đoán test sẽ ra sao khi tạo mock bằng:

1. `createMock`.
2. `createStrictMock`.
3. `createNiceMock`.

Giải thích dựa vào **quy tắc thứ tự**, không chỉ dựa vào “mức nghiêm khắc”.

### Bài B — Thêm một lời gọi metric

SUT từ hai lời gọi `prepare`/`submit` được bổ sung `metric("WELCOME_SENT")`. Test chỉ record hai lời gọi cũ. Dự đoán điều xảy ra với default, strict và nice.

Sau đó quyết định: nếu metric là **tương tác phụ được phép**, nên dùng nice, expectation `anyTimes()` cho metric, hay cập nhật contract test theo hướng khác? Nêu lý do chọn phương án hẹp nhất có ý nghĩa.

### Bài C — Nice không bỏ expectation

Tạo nice mock và record một kỳ vọng `submit(expected)`. Sau replay, SUT lại gọi `submit(other)`. Dự đoán hành vi trong replay và ở `verify`. Giải thích vì sao test không nên bỏ `verify`.

### Bài D — Phân biệt method void và method có return

Tạo interface:

```java
interface ShippingPort {
    boolean reserve(String sku, int count);
    void publish(String orderId);
}
```

Dùng `expect(...).andReturn(true)` cho `reserve` và `expectLastCall().once()` cho `publish`. Gọi `replay`, cho SUT thật dùng hai method rồi `verify`. Không được viết `expect(port.publish(...))`.

### Bài E — Capture dữ liệu được tạo

Dùng `Capture<NotificationMessage>` trong `NotificationPort.submit`. Sau khi SUT gửi command có email và tên dư khoảng trắng, kiểm tra recipient, subject và body của message đã capture. Giải thích test này mạnh hơn cách chỉ gọi `verify` với matcher quá rộng.

### Bài F — Chọn strict theo contract

Một service gọi `validate` rồi `persist` theo yêu cầu rõ ràng; service khác gọi `lookupConfig` và `lookupFeatureFlag` độc lập. Với mỗi tình huống, hãy chọn strict hay default và giải thích vì sao một refactor đổi thứ tự chỉ được phép ở trường hợp thứ hai.

### Bài G — So sánh với Mockito

Cho hai test tương đương về ý định nghiệp vụ: một dùng EasyMock default, một dùng Mockito `mock`. Nêu khác biệt khi SUT gọi thêm một method chưa dự kiến. Giải thích vì sao `Mockito.lenient()` **không** là bản dịch trực tiếp của `EasyMock.createNiceMock()` và vì sao `Mockito.InOrder` gần với yêu cầu thứ tự hơn `Mockito.STRICT_STUBS`.

### Bài H — Phát hiện test xanh giả

Một test dùng `createNiceMock` nhưng không record `submit`, gọi SUT, assert message trả về có email đúng và kết luận “notification đã gửi thành công”. Chỉ ra bước kiểm chứng thiếu và bổ sung expectation có ý nghĩa cho side effect gửi.

### Đáp án định hướng

- **A:** Default và nice không khóa thứ tự giữa expectation; strict kiểm tra thứ tự record.
- **B:** Default/strict báo unexpected call; nice bỏ qua metric. Nếu chỉ metric tùy chọn, expectation `anyTimes()` có thể rõ hơn khi muốn giữ default mock.
- **C:** Nice chấp nhận lời gọi sai như một unexpected interaction nhưng expectation `submit(expected)` vẫn thiếu; `verify` thất bại.
- **D:** Method void dùng `expectLastCall`, method có return dùng `expect(...).andReturn(...)`.
- **E:** Capture thu đúng object SUT truyền, giúp assert các field nội dung.
- **F:** Strict chỉ dành cho trình tự là hợp đồng; default tốt cho hai truy vấn độc lập.
- **G:** EasyMock default từ chối lời gọi chưa ghi; Mockito mock thường trả default và cần verification phù hợp. EasyMock strict-order khác Mockito strict stubs.
- **H:** Test cần expectation cho `submit(expected)` và `verify(port)`; giá trị trả về của SUT không chứng minh side effect đã xảy ra.

## 16. Checklist trước khi chọn default, strict hay nice mock

- [ ] Tôi đã xác định đúng **SUT thật** và collaborator cần thay bằng test double.
- [ ] Tôi hiểu **record → replay → verify** của EasyMock.
- [ ] Tôi phân biệt method có return (`expect`) với method void (`expectLastCall`).
- [ ] Tôi biết **default mock** yêu cầu method/đối số/số lần nhưng không mặc định bắt thứ tự.
- [ ] Tôi chỉ chọn **strict mock** khi thứ tự invocation thuộc contract.
- [ ] Tôi hiểu **nice mock** dung thứ unexpected calls nhưng **không bỏ** expectation đã ghi.
- [ ] Tôi luôn `verify` các expectation cần kiểm tra, trừ minh họa cố ý ném lỗi trong replay.
- [ ] Tôi không dựa vào giá trị `0`, `false` hoặc `null` của nice mock như dữ liệu nghiệp vụ có thật.
- [ ] Tôi không dùng nice để che side effect trái phép hoặc bỏ sót thao tác bắt buộc.
- [ ] Tôi cân nhắc `anyTimes()` cho một interaction tùy chọn thay vì nới lỏng toàn mock.
- [ ] Tôi kiểm tra đối số quan trọng bằng expectation cụ thể hoặc `Capture`.
- [ ] Tôi không nhầm EasyMock strict với Mockito `STRICT_STUBS` hay nice với `lenient()`.
- [ ] Tôi không dùng `createStrictMock` chỉ để “test nghiêm khắc hơn”.
- [ ] Tôi không mock chính thuật toán SUT, tránh kiểm tra lại giá trị test tự stub.
- [ ] Tôi để các unit test độc lập, tạo mock riêng theo từng test.
- [ ] Tôi chỉ bổ sung integration/contract test ở nơi cần kiểm tra adapter và hệ thống thật.

**Kết luận:** Với EasyMock, **default mock** từ chối lời gọi không được ghi nhưng không khóa thứ tự; **strict mock** kiểm tra thêm thứ tự gọi; **nice mock** bỏ qua lời gọi bất ngờ và trả giá trị mặc định, trong khi các expectation bắt buộc vẫn phải được đáp ứng ở `verify`. Chọn loại mock theo **hợp đồng tương tác** chứ không theo cảm giác “mạnh” hay “dễ”. Giữ SUT chạy thật, record những lời gọi thực sự quan trọng, kiểm tra đầu ra bằng JUnit và dùng `Capture` khi cần đọc dữ liệu truyền ra ngoài. Cách làm này giúp test phát hiện lỗi nghiệp vụ mà không trở nên giòn khi refactor.

