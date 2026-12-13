# TooManyActualInvocations và TooFewActualInvocations

Trong chương **Chẩn đoán lỗi** của module `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING`, chúng ta tập trung vào những trường hợp Mockito báo lỗi khi **số lần gọi thực tế không khớp số lần test yêu cầu**. Hai tên ngoại lệ dễ gặp là `TooManyActualInvocations` và `TooFewActualInvocations`. Chúng xuất hiện trong nhóm lỗi *verification*, thường sau khi bạn đã chạy SUT thật và dùng `verify(...)` để kiểm tra tương tác với mock.

Cả hai đều cung cấp một tín hiệu quan trọng, nhưng **không tự nói rằng production hay test đang sai**. Một test có thể đếm thừa những lần đọc không quan trọng; ngược lại, một bug có thể gọi cổng thanh toán hai lần, khiến verification “đúng một lần” phát hiện lỗi thật. Cách xử lý đúng là kiểm tra **hợp đồng nghiệp vụ, lời gọi nào được tính vào verification, và thời điểm bạn verify** trước khi quyết định sửa test hay SUT.

> **Phân biệt cốt lõi:** `TooManyActualInvocations` thường nghĩa là **có nhiều lời gọi khớp hơn số lần được yêu cầu**; `TooFewActualInvocations` thường nghĩa là **có ít lời gọi khớp hơn số lần được yêu cầu, nhưng đã có ít nhất một lời gọi khớp**. Trường hợp **không có lời gọi khớp nào** hoặc dùng một chế độ verification khác có thể cho ra **loại lỗi Mockito khác**. Hãy đọc thông báo thực tế thay vì dựa duy nhất vào tên exception.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Diễn giải ý nghĩa `Wanted n times`, `But was m times` và vị trí lời gọi được Mockito hiển thị trong thông báo lỗi.
2. Tái hiện và giải thích `TooManyActualInvocations` / `TooFewActualInvocations` khi dùng `verify(mock, times(n))`.
3. Hiểu `verify(mock)` mặc định tương đương `times(1)` đối với lời gọi được kiểm tra.
4. Xác định lời gọi **được tính theo method + argument matching**, không phải tổng số tương tác trên toàn bộ mock.
5. Phân biệt các lỗi số lần với `WantedButNotInvoked`, `ArgumentsAreDifferent`, `NeverWantedButInvoked`, `NoInteractionsWanted` và lỗi strict stubbing.
6. Dùng `ArgumentCaptor` và `mockingDetails(mock).getInvocations()` để chẩn đoán nhiều lời gọi hoặc sai đối số.
7. Xử lý nguyên nhân từ vòng lặp, retry, listener, spy, shared fixture và kiểm tra quá sớm trong tác vụ bất đồng bộ.
8. Chọn verification **vừa đủ theo nghiệp vụ**, tránh đổi sang `atLeastOnce()` hoặc `any()` chỉ để làm test xanh.

## 2. Verification đang đếm cái gì?

Một phép verification thường có dạng:

```java
verify(notificationPort, times(2))
        .send(anyString(), eq(expectedNotice));
```

Mockito tìm trong **lịch sử invocation** của `notificationPort` những lời gọi đáp ứng đủ hai điều kiện:

- **Đúng phương thức** `send(String, DispatchNotice)`.
- **Đối số khớp matcher**: tham số đầu là một `String` không null phù hợp `anyString()`, tham số thứ hai khớp `expectedNotice` bằng `equals` theo matcher `eq(...)`.

Sau đó Mockito so **số lời gọi khớp** với `times(2)`. Nó không mặc nhiên đếm tất cả phương thức trên mock, cũng không gộp các lời gọi của những mock khác nhau.

Ví dụ lịch sử:

| Lần gọi thực tế | Đối số | Có khớp `send(anyString(), eq(ready))`? |
| --- | --- | --- |
| 1 | `send("EMAIL", ready)` | Có |
| 2 | `send("SMS", ready)` | Có |
| 3 | `send("PUSH", otherNotice)` | Không |
| 4 | `send("EMAIL", otherNotice)` | Không |

Trong ví dụ này, `verify(port, times(2)).send(anyString(), eq(ready))` phải pass, dù lịch sử có **bốn** lời gọi `send`. Ngược lại, `verify(port, times(1)).send(anyString(), eq(ready))` sẽ thấy **hai** lời gọi khớp nên có thể báo `TooManyActualInvocations`.

**Chú ý:** `anyString()` trong Mockito hiện đại **không khớp `null`**. Nếu SUT truyền `null`, matcher này không đếm lời gọi ấy; khi muốn xem cả null cần chọn matcher/điều kiện thích hợp và xác minh rằng null có được nghiệp vụ cho phép hay không.

### Mặc định verify là một lần

```java
verify(port).send("EMAIL", expectedNotice);
```

Đối với method và đối số được ghi rõ, câu này có ý nghĩa tương đương:

```java
verify(port, times(1)).send("EMAIL", expectedNotice);
```

Nếu SUT gọi đúng cặp đối số đó **hai lần**, test không tự “chấp nhận đã gọi ít nhất một lần”. Nó yêu cầu **chính xác một lần**.

### Lược đồ đơn giản của lỗi đếm

```mermaid
flowchart TD
    A["SUT chạy thật, mock ghi invocation"] --> B["verify(mock, times(n)).method(args)"]
    B --> C["Lọc lời gọi đúng method + đối số khớp"]
    C --> D{"Số khớp m so với n?"}
    D -->|"m = n"| E["Verification pass"]
    D -->|"m > n"| F["Thường: TooManyActualInvocations"]
    D -->|"0 < m < n"| G["Thường: TooFewActualInvocations"]
    D -->|"m = 0, n > 0"| H["Thường: WantedButNotInvoked hoặc lỗi liên quan"]
```

Phân loại trong sơ đồ áp dụng chủ yếu cho `times(n)` thông thường. Với `never()`, `atMost(...)`, `InOrder` hoặc chế độ verification khác, Mockito có thể dùng **exception riêng**; không nên ép mọi lỗi số lần vào đúng hai tên trên.

## 3. Cách đọc thông báo TooManyActualInvocations

Giả sử test yêu cầu:

```java
verify(port, times(1))
        .send(anyString(), eq(ready));
```

Nhưng SUT đã gửi hai kênh `EMAIL` và `SMS` với cùng `ready`. Thông báo Mockito thường chứa những ý như sau (mẫu diễn giải, không phải bản sao cố định của một phiên bản):

```text
notificationPort.send(
    <any string>,
    expected DispatchNotice
);
Wanted 1 time
But was 2 times

Wanted at: ...Test...:line
Actually invoked at: ...DispatchNotificationService...:line
```

**Các thông tin phải phân biệt:**

- **Wanted:** test đang yêu cầu một lời gọi tương ứng với method/matcher.
- **Actual:** Mockito tìm thấy hai lời gọi khớp, có thể xuất phát từ cùng một dòng code trong vòng lặp chạy hai lượt.
- **Wanted at:** vị trí test viết `verify(...)`, không nhất thiết là vị trí code bị bug.
- **Actually invoked at:** vị trí SUT hoặc code production đi qua mock; nhiều lời gọi có thể trỏ cùng dòng nguồn nhưng xảy ra ở **những lần lặp khác nhau**.

Nếu hợp đồng là “gửi một thông báo cho **mỗi kênh khác nhau**”, hai lời gọi có thể hoàn toàn đúng và **verification `times(1)` quá rộng**. Nếu hợp đồng là “chỉ được xuất bản một sự kiện duy nhất”, hai lời gọi có thể là lỗi **duplicate side effect** cần sửa trong SUT.

**Không sửa vội bằng `times(2)`.** Đầu tiên phải quyết định hai lời gọi có được nghiệp vụ cho phép hay không.

## 4. Cách đọc thông báo TooFewActualInvocations

Giả sử test yêu cầu:

```java
verify(port, times(3))
        .send(anyString(), eq(ready));
```

Nhưng thực tế chỉ có hai lời gọi khớp. Thông báo thường cho biết:

```text
notificationPort.send(
    <any string>,
    expected DispatchNotice
);
Wanted 3 times
But was 2 times
```

Các hướng chẩn đoán:

- **Test đếm sai:** business rule chỉ đòi hai kênh duy nhất, nhưng test đếm ba phần tử input bao gồm một kênh trùng.
- **SUT bỏ sót:** pipeline dừng sớm, filter nhầm, điều kiện `if` sai, hoặc callback chưa hoàn tất.
- **Matcher quá hẹp:** SUT thực sự gọi phương thức ba lần nhưng một lần có đối số khác với expectation, nên chỉ **hai lời gọi được tính**.
- **Verification quá sớm:** lời gọi thứ ba chưa diễn ra khi test kiểm tra, nhất là khi callback chạy trên executor riêng.

Không nên dùng `atLeast(2)` thay `times(3)` trước khi biết hợp đồng là **ba lần bắt buộc hay hai lần cũng được**. Sửa verification mà không giải quyết căn nguyên có thể che lỗi thiếu thông báo.

## 5. Một SUT Java 17 để quan sát số lần gọi có ý nghĩa

Ta sử dụng một ví dụ thông báo giao hàng. Khi một kiện hàng chuyển sang trạng thái `READY`, ứng dụng gửi thông báo trên **mỗi kênh duy nhất** mà khách đã chọn. Input có thể lặp `EMAIL`; SUT phải loại trùng để tránh gửi hai lần tới cùng kênh.

**Hợp đồng nghiệp vụ của bài:**

1. `shipmentId` phải khác `null` hoặc chuỗi trắng; danh sách kênh không được `null` và không chứa chuỗi null/trắng.
2. Duyệt các kênh **theo thứ tự xuất hiện lần đầu**, loại bản sao trùng bằng `LinkedHashSet`.
3. Gọi `audit.recordPlan(shipmentId, uniqueChannelCount)` đúng một lần sau khi dữ liệu hợp lệ.
4. Gọi `port.send(channel, notice)` **một lần cho mỗi kênh duy nhất**, với `DispatchNotice(shipmentId, "READY")`.
5. Không có kênh thì vẫn ghi plan với số lượng 0, nhưng không gọi `send`.
6. Nếu một lần gửi ném lỗi đồng bộ, test xác minh lời gọi trước lỗi; các kênh phía sau không được gửi trong triển khai đồng bộ này.
7. Tóm tắt kết quả `DispatchSummary` cho biết số kênh duy nhất đã lên kế hoạch, **không khẳng định delivery ngoài đời thật đã thành công**.

### Các interface và SUT

```java
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Set;

record DispatchNotice(String shipmentId, String state) {}

record DispatchSummary(String shipmentId, int uniqueChannels) {}

interface NotificationPort {
    void send(String channel, DispatchNotice notice);
}

interface DispatchAudit {
    void recordPlan(String shipmentId, int uniqueChannelCount);
}

final class DispatchNotificationService {
    private final NotificationPort port;
    private final DispatchAudit audit;

    DispatchNotificationService(
            NotificationPort port, DispatchAudit audit) {
        this.port = port;
        this.audit = audit;
    }

    DispatchSummary announceReady(
            String shipmentId, List<String> requestedChannels) {
        if (shipmentId == null || shipmentId.isBlank()
                || requestedChannels == null) {
            throw new IllegalArgumentException("Invalid dispatch request");
        }

        Set<String> unique = new LinkedHashSet<>();
        for (String channel : requestedChannels) {
            if (channel == null || channel.isBlank()) {
                throw new IllegalArgumentException(
                        "Invalid notification channel");
            }
            unique.add(channel);
        }

        audit.recordPlan(shipmentId, unique.size());

        DispatchNotice notice =
                new DispatchNotice(shipmentId, "READY");

        for (String channel : unique) {
            port.send(channel, notice);
        }

        return new DispatchSummary(shipmentId, unique.size());
    }
}
```

**Đối tượng thật trong test:** `DispatchNotificationService`, `DispatchNotice`, `DispatchSummary` và `List`. **Mock:** `NotificationPort` thay kênh gửi ngoài và `DispatchAudit` thay điểm ghi log nghiệp vụ. Các record có `equals` theo giá trị nên matcher `eq(new DispatchNotice(...))` hoạt động theo nội dung.

**Giới hạn:** `port.send(...)` trả `void`; một lời gọi mock không chứng minh email/SMS hoặc broker thực sự nhận thông báo. Unit test chỉ kiểm tra logic chọn kênh và lời gọi đúng boundary; adapter/integration test cần thiết nếu mục tiêu là delivery thật.

## 6. Lớp kiểm thử hoàn chỉnh với MockitoExtension

Lớp sau có các test **pass khi SUT đúng theo hợp đồng**. Đây là baseline quan trọng: phải biết hành vi đúng trước khi cố tình tạo verification sai để học thông báo lỗi.

```java
import java.util.List;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.Captor;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.doThrow;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;

@ExtendWith(MockitoExtension.class)
class DispatchNotificationServiceTest {
    @Mock NotificationPort port;
    @Mock DispatchAudit audit;

    @Captor ArgumentCaptor<String> channelCaptor;
    @Captor ArgumentCaptor<DispatchNotice> noticeCaptor;

    private DispatchNotificationService sut;

    @BeforeEach
    void setUp() {
        sut = new DispatchNotificationService(port, audit);
    }

    @Test
    void sendsOnceToEachDistinctChannel() {
        // Arrange: ba phần tử đầu vào nhưng chỉ hai kênh duy nhất.
        DispatchNotice expected = new DispatchNotice("PK-101", "READY");

        // Act
        DispatchSummary actual = sut.announceReady(
                "PK-101", List.of("EMAIL", "SMS", "EMAIL"));

        // Assert kết quả nghiệp vụ.
        assertEquals(new DispatchSummary("PK-101", 2), actual);

        // Verify chính xác các tương tác thuộc hợp đồng.
        verify(audit).recordPlan("PK-101", 2);
        verify(port).send("EMAIL", expected);
        verify(port).send("SMS", expected);

        // Hai lời gọi khớp pattern tổng quát:
        verify(port, times(2))
                .send(anyString(), eq(expected));
    }

    @Test
    void emptyChannelListRecordsPlanButSendsNothing() {
        DispatchSummary actual =
                sut.announceReady("PK-102", List.of());

        assertEquals(new DispatchSummary("PK-102", 0), actual);
        verify(audit).recordPlan("PK-102", 0);
        verifyNoInteractions(port);
    }

    @Test
    void invalidInputStopsBeforeAnyCollaborator() {
        assertThrows(IllegalArgumentException.class,
                () -> sut.announceReady(
                        "PK-103", List.of("EMAIL", " ")));

        verifyNoInteractions(audit, port);
    }

    @Test
    void sendingFailureStopsLaterChannels() {
        DispatchNotice expected = new DispatchNotice("PK-104", "READY");

        // send(...) trả void: dùng doThrow, không dùng when(...).
        doThrow(new IllegalStateException("SMS adapter failed"))
                .when(port).send("SMS", expected);

        IllegalStateException error = assertThrows(
                IllegalStateException.class,
                () -> sut.announceReady(
                        "PK-104", List.of("EMAIL", "SMS", "PUSH")));

        assertEquals("SMS adapter failed", error.getMessage());
        verify(audit).recordPlan("PK-104", 3);

        // Một invocation vẫn được ghi nhận dù mock ném lỗi.
        verify(port).send("EMAIL", expected);
        verify(port).send("SMS", expected);
        verify(port, never())
                .send(eq("PUSH"), any(DispatchNotice.class));
    }

    @Test
    void capturesAllChannelsAndNoticesWhenDiagnosingBatch() {
        DispatchNotice expected = new DispatchNotice("PK-105", "READY");

        sut.announceReady(
                "PK-105", List.of("EMAIL", "SMS"));

        verify(port, times(2))
                .send(channelCaptor.capture(), noticeCaptor.capture());

        assertEquals(
                List.of("EMAIL", "SMS"),
                channelCaptor.getAllValues());
        assertEquals(
                List.of(expected, expected),
                noticeCaptor.getAllValues());
    }
}
```

**Năm ca test bảo vệ năm ý nghĩa khác nhau:**

- **Đúng hai kênh:** input lặp không được tạo notification trùng.
- **Danh sách rỗng:** không phát khi không có kênh, nhưng plan vẫn được ghi.
- **Đầu vào sai:** không gọi bất kỳ collaborator nào.
- **Gửi thất bại đồng bộ:** các kênh phía sau chưa được gửi; lời gọi gây exception vẫn được ghi nhận.
- **Chẩn đoán batch:** captor cho biết chính xác các giá trị đã truyền qua boundary.

Test `sendsOnceToEachDistinctChannel` vừa verify theo từng kênh vừa verify tổng số lần **để minh họa hai kiểu đối chiếu**. Trong test production thông thường, bạn có thể giữ những assertion thật sự cần, tránh xác minh lặp lại cùng hợp đồng nếu không tăng khả năng phát hiện bug.

## 7. Tái hiện TooManyActualInvocations một cách có kiểm soát

Chạy SUT với hai kênh duy nhất:

```java
DispatchNotice expected = new DispatchNotice("PK-201", "READY");

sut.announceReady("PK-201", List.of("EMAIL", "SMS"));

// PHẢN VÍ DỤ: verify sai, vì matcher khớp cả EMAIL và SMS.
verify(port, times(1)).send(anyString(), eq(expected));
```

Đây là **trích đoạn cố ý làm test fail**, không phải một assertion nên giữ trong suite. `anyString()` chấp nhận cả `EMAIL` và `SMS`, nên Mockito tìm thấy hai invocation khi test chỉ mong một. Với `times(1)` thông thường, kết quả là `TooManyActualInvocations`.

Nếu hợp đồng chỉ yêu cầu mỗi kênh được gọi một lần, sửa verification để biểu đạt **đúng ý định**:

```java
verify(port).send("EMAIL", expected);
verify(port).send("SMS", expected);
```

Nếu hợp đồng thực sự quan tâm có đúng hai lời gọi gửi với notice ấy:

```java
verify(port, times(2)).send(anyString(), eq(expected));
```

**Đừng đổi sang `atLeastOnce()` chỉ vì test đỏ.** Biểu thức ấy có thể cho qua ba, bốn hay hàng chục lời gọi trùng, làm mất khả năng phát hiện duplicate notification.

### Trường hợp TooMany là bug thật

Giả sử một refactor sai đã bỏ bước loại trùng và gọi:

```java
// PHẢN VÍ DỤ: đây là implementation sai với hợp đồng loại trùng.
for (String channel : requestedChannels) {
    port.send(channel, notice);
}
```

Với input `List.of("EMAIL", "SMS", "EMAIL")`, SUT gọi `EMAIL` **hai lần**. Test đúng phải phát hiện bằng:

```java
verify(port, times(1)).send("EMAIL", expected);
```

Nếu thấy `TooManyActualInvocations` lúc đó, **không sửa test thành `times(2)`**. Hãy khôi phục bước deduplication/đúng logic nghiệp vụ, hoặc thiết kế idempotency ở boundary cần thiết.

Lưu ý: chính một lời gọi ở dòng code trong vòng lặp có thể sinh nhiều invocation. Stack trace thường trỏ về **một dòng nguồn**, không nhất thiết là hai vị trí gọi khác nhau.

## 8. Tái hiện TooFewActualInvocations và xác định lời gọi bị thiếu

Với SUT gửi đúng hai kênh:

```java
DispatchNotice expected = new DispatchNotice("PK-202", "READY");
sut.announceReady("PK-202", List.of("EMAIL", "SMS"));

// PHẢN VÍ DỤ: test đếm ba phần tử dù chỉ có hai kênh.
verify(port, times(3)).send(anyString(), eq(expected));
```

Mockito chỉ thấy **hai** lời gọi khớp nên verification có thể ném `TooFewActualInvocations`. Trong trường hợp này, **test sai**: hợp đồng yêu cầu một lần cho mỗi kênh *duy nhất*, không phải số phần tử input trước khi loại trùng.

Cách sửa:

```java
verify(port, times(2)).send(anyString(), eq(expected));
```

Nhưng có những trường hợp `TooFewActualInvocations` phản ánh bug thật:

- Một kênh cần gửi bị loại bỏ nhầm do filter.
- Một nhánh `return` quá sớm khiến vòng lặp chỉ chạy một lần.
- Retry được yêu cầu hai lần nhưng SUT chỉ thực hiện một nỗ lực.
- Một callback còn pending khi test verify.
- Một invocation có đối số sai nên không khớp pattern test đang kiểm tra.

**Cẩn thận với retry:** không phải mọi thao tác nên được retry. Nếu yêu cầu “thử tối đa ba lần”, `times(3)` có thể **sai** khi lần đầu đã thành công. Hợp đồng “tối đa ba lần” khác hẳn “bắt buộc đúng ba lần”.

## 9. Không phải mọi lỗi số lần đều có cùng exception type

Khi chẩn đoán, đừng chỉ tìm tên `TooManyActualInvocations`/`TooFewActualInvocations`. Mockito có nhiều loại lỗi tùy verification mode và mức độ khớp:

| Tình huống | Ví dụ | Loại thông báo/exception thường gặp |
| --- | --- | --- |
| Yêu cầu đúng một lần, thấy hai lần khớp | `verify(mock).call(x)`, actual 2 | `TooManyActualInvocations` |
| Yêu cầu đúng ba lần, thấy hai lần khớp | `times(3)`, actual 2 | `TooFewActualInvocations` |
| Yêu cầu một lần, không có lời gọi khớp | `verify(mock).call(x)`, actual 0 | `WantedButNotInvoked` hoặc lỗi khác liên quan đối số |
| Có lời gọi cùng method nhưng khác argument | Wanted `call("A")`, actual `call("B")` | Có thể là `ArgumentsAreDifferent` hoặc wanted-but-not-invoked, tùy bối cảnh |
| Yêu cầu không được gọi nhưng đã gọi | `verify(mock, never()).call(x)` | `NeverWantedButInvoked` |
| Cấm tất cả tương tác, mock đã được gọi | `verifyNoInteractions(mock)` | `NoInteractionsWanted` |
| Cấm tương tác chưa verify, nhưng còn lời gọi | `verifyNoMoreInteractions(mock)` | `NoInteractionsWanted` |
| Dùng `atMost(...)` hoặc `InOrder` | Vượt giới hạn hoặc sai thứ tự | Có thể dùng loại exception riêng của verification mode |
| Stub không được dùng ở strict stubbing | `when(mock.call()).thenReturn(...)` nhưng SUT không dùng | `UnnecessaryStubbingException` — **không phải** lỗi số lần verify |
| Stub argument không khớp trong strict stubbing | Stub `call("A")`, SUT gọi `call("B")` | Có thể liên quan `PotentialStubbingProblem`, tùy thiết lập |

Đây là **bảng chẩn đoán thực hành**, không phải cam kết tên exception giống nhau giữa mọi phiên bản Mockito hoặc mọi chế độ verify. Hãy ưu tiên **Wanted/Actual**, argument, stack trace và loại verification mà test thực sự viết.

### Trường hợp không có lời gọi nào khác trường hợp có quá ít

Giả sử:

```java
verify(port, times(2))
        .send("PUSH", expected);
```

Nếu chưa từng gọi `send("PUSH", expected)`, Mockito có thể báo `WantedButNotInvoked`/mismatch. Nếu đã có **một** lời gọi `send("PUSH", expected)`, đó mới là tình huống điển hình của `TooFewActualInvocations` với `times(2)`.

Điều này giúp tránh suy diễn “mỗi khi wanted nhiều hơn actual thì chắc chắn exception `TooFewActualInvocations`”.

## 10. Matcher quyết định số invocation được tính

Cùng một lịch sử `send("EMAIL", ready)` và `send("SMS", ready)` nhưng các verification sau có thể cho kết quả khác nhau:

| Verification | Số match | Kết quả nếu mong một lần |
| --- | ---: | --- |
| `send("EMAIL", ready)` | 1 | Pass |
| `send("SMS", ready)` | 1 | Pass |
| `send(anyString(), eq(ready))` | 2 | TooMany nếu dùng mặc định `times(1)` |
| `send(eq("PUSH"), eq(ready))` | 0 | Thiếu lời gọi khớp |
| `send(anyString(), eq(otherNotice))` | 0 | Thiếu lời gọi khớp, không phải 2 |
| `send(anyString(), any(DispatchNotice.class))` | 2 | TooMany nếu mong một |

Một sai lầm nguy hiểm là đổi matcher thành `any()` sau khi gặp `TooFew`. Nếu event hoặc đối số bị sai, việc mở rộng matcher có thể biến **lỗi truyền dữ liệu** thành một lời gọi được tính, khiến test xanh nhưng hợp đồng vẫn bị vi phạm.

### Khi dùng một matcher, dùng matcher cho cả lời gọi

Trong Mockito, khi một method invocation có matcher ở một tham số, các tham số còn lại cũng cần được biểu diễn bằng matcher:

```java
// Đúng: cả hai đều là matcher.
verify(port, times(2))
        .send(anyString(), eq(expected));

// Đúng: không cần matcher.
verify(port).send("EMAIL", expected);

// Sai quy tắc matcher nếu phối hợp như sau:
// verify(port).send("EMAIL", any(DispatchNotice.class));
```

Trường hợp sai còn có thể gây `InvalidUseOfMatchersException`, là **lỗi cấu hình matcher**, không nên xem như `TooFewActualInvocations`. Việc gọi `eq(...)` trong câu hỏi không phải để “Mockito thấy đúng hơn”, mà để tuân thủ cách đăng ký matcher và giữ hợp đồng so sánh đối số.

### Equality của DTO ảnh hưởng số match

`DispatchNotice` ở ví dụ là Java `record`, có `equals` theo giá trị. Nếu dùng một class DTO không override `equals` và tạo `new Notice(...)` trong `verify`, đối tượng kỳ vọng có thể **không bằng** đối tượng SUT vừa tạo dù các field nhìn giống nhau.

Khi đó test có thể báo thiếu lời gọi khớp hoặc sai đối số, không phải SUT không gọi method. Các hướng xử lý:

- Sử dụng record/value object có equality đúng với miền dữ liệu.
- Dùng `ArgumentCaptor` để xem từng field.
- Dùng `argThat(...)` với một predicate nhỏ phản ánh hợp đồng.
- Đừng thêm `any()` rộng chỉ để bỏ qua việc thiếu `equals`.

## 11. ArgumentCaptor giúp thấy tất cả lời gọi thay vì đoán

Khi nghi ngờ SUT gửi trùng hoặc bỏ sót kênh, hãy bắt **toàn bộ đối số thực sự được truyền vào mock**:

```java
ArgumentCaptor<String> channels =
        ArgumentCaptor.forClass(String.class);
ArgumentCaptor<DispatchNotice> notices =
        ArgumentCaptor.forClass(DispatchNotice.class);

// Sau khi SUT đã chạy và hợp đồng kỳ vọng đúng hai lời gọi:
verify(port, times(2))
        .send(channels.capture(), notices.capture());

assertEquals(List.of("EMAIL", "SMS"), channels.getAllValues());

DispatchNotice expected = new DispatchNotice("PK-301", "READY");
assertEquals(
        List.of(expected, expected),
        notices.getAllValues());
```

Đây là **trích đoạn bên trong một test** đã dùng `sut.announceReady("PK-301", List.of("EMAIL", "SMS"))` và có các import cần thiết. `captor.getAllValues()` trả danh sách các giá trị được capture; `getValue()` chỉ trả đối số capture gần nhất.

**Trình tự cần tuân thủ:** chạy SUT → verify đủ số invocation → đọc captor. Đừng mong `captor.getValue()` cho thông tin khi `verify(...)` đã thất bại vì số match không đúng. Trong trường hợp số lần **chưa biết**, phương pháp chẩn đoán khác ở mục tiếp theo có thể giúp đọc lịch sử mà không cần giả định `times(n)` trước.

### Captor có tự snapshot đối tượng mutable không?

Không. Nếu SUT gửi cùng một object mutable hai lần và sửa nó ở giữa, captor có thể giữ hai **tham chiếu đến cùng object**. Khi đọc cuối test, cả hai có thể hiện trạng thái sau cùng. Muốn biết snapshot **tại thời điểm gọi**, dùng DTO bất biến hoặc một test fake/Answer sao chép field ngay khi nhận lời gọi.

Không nhầm `ArgumentCaptor` với `ArgumentMatcher`: captor để **quan sát đối số thực**, matcher để **chọn invocation phù hợp**. Một verification dùng captor mà sai số lần vẫn là verification sai.

## 12. Đọc lịch sử invocation bằng mockingDetails khi cần chẩn đoán

Khi chưa biết SUT đã gọi bao nhiêu lần hoặc đối số ra sao, bạn có thể xem lịch sử mock dưới dạng dữ liệu chẩn đoán:

```java
import static org.mockito.Mockito.mockingDetails;

// CHỈ DÙNG TẠM ĐỂ CHẨN ĐOÁN, không phải assertion ổn định.
mockingDetails(port)
        .getInvocations()
        .forEach(invocation -> System.out.println(
                invocation.getMethod().getName()
                + " args=" + java.util.Arrays.toString(
                        invocation.getArguments())
                + " at=" + invocation.getLocation()));
```

Kết quả có thể cho biết:

- Method `send` được gọi hai hay ba lần.
- Lần nào có channel `EMAIL`, `SMS`, `PUSH` hoặc null.
- Trường `DispatchNotice` nào khác với expectation.
- Cùng một dòng code trong vòng lặp đã tạo nhiều invocation hay không.

**Không biến log chẩn đoán thành API kiểm tra nghiệp vụ mặc định.** Sau khi xác định nguyên nhân, viết lại assertion rõ hợp đồng bằng `verify`, `ArgumentCaptor` hoặc assertion trạng thái. `mockingDetails` hữu ích khi phân tích, nhưng đọc toàn bộ lịch sử dễ ràng buộc test với cấu trúc implementation nếu lạm dụng.

### Tránh nhầm lịch sử stubbing và lịch sử invocation

`when(port.someMethod(...)).thenReturn(...)` trên Mockito mock là **thiết lập stubbing**, không có nghĩa ứng dụng đã thực hiện một tương tác nghiệp vụ như trong Act. Lời gọi **của SUT sau khi chạy** mới là điều ta cần verify.

Với **spy** hoặc object thật, bản thân cú pháp `when(spy.realMethod())` có thể thực thi method thật lúc Arrange, gây tác dụng phụ hoặc làm sinh thêm lời gọi trên các collaborator. Với spy, khi cần tránh method thật chạy lúc stub, ưu tiên `doReturn(value).when(spy).method()` trong tình huống thích hợp. Đừng quy mọi tương tác phát sinh trong setup thành một lần gọi do SUT thực hiện.

## 13. Một checklist chẩn đoán theo thứ tự, không sửa mò

Khi nhận `TooManyActualInvocations` hoặc `TooFewActualInvocations`, làm theo chuỗi sau:

1. **Đọc Wanted/Actual:** test mong `n` lần, Mockito thấy `m` lời gọi khớp. Đừng chỉ nhìn tiêu đề exception.
2. **Đọc method và matcher:** `anyString()` có đang gom nhiều kênh? `eq(expected)` có đang loại các DTO khác giá trị?
3. **Xác định hợp đồng:** nên gửi một lần cho mỗi kênh, đúng một lần cho toàn batch, hay tối đa một lần thanh toán?
4. **Kiểm tra đường đi của SUT:** vòng lặp, nhánh `if`, retry, xử lý exception, listener callback, hay hook lifecycle.
5. **Đọc stack trace/location:** nếu cùng một dòng xuất hiện nhiều lần, tìm lý do vòng lặp hoặc callback được thực thi lặp.
6. **Kiểm tra thời điểm:** nếu async, đã chờ future/stage cuối hoàn tất trước verify chưa?
7. **Kiểm tra fixture:** có mock dùng chung, test chạy lặp, `@BeforeEach` gửi sự kiện hoặc setup spy gọi method thật không?
8. **Đối chiếu bằng captor hoặc mockingDetails:** ghi nhận method, đối số, số lần và thứ tự thực tế.
9. **Sửa đúng tầng:** nếu SUT duplicate/omit thì sửa SUT; nếu test đếm sai/matcher rộng thì sửa assertion.
10. **Chạy lại test độc lập rồi cả nhóm liên quan:** bảo đảm không chỉ che triệu chứng bằng matcher hoặc verification mode yếu hơn.

```mermaid
flowchart TD
    E["Mockito báo sai số lần"] --> W["Đọc wanted / actual / matcher"]
    W --> K{"Hợp đồng cần mấy lần?"}
    K -->|"Test kỳ vọng sai"| T["Sửa verification theo nghiệp vụ"]
    K -->|"SUT thực thi sai"| S["Sửa loop / branch / retry / dedup"]
    K -->|"Chưa rõ"| I["Xem invocation args và location"]
    I --> C{"Có async / fixture chia sẻ?"}
    C -->|"Có"| A["Đồng bộ completion / cô lập mock"]
    C -->|"Không"| S
    T --> R["Chạy lại và kiểm tra kết quả"]
    S --> R
    A --> R
```

## 14. TooMany từ vòng lặp, retry và duplicate callback

Ba nguyên nhân phổ biến của số lần gọi **thừa** thường có cùng biểu hiện nhưng cách sửa khác nhau.

### 14.1. Vòng lặp xử lý dữ liệu trùng

Ví dụ input `["EMAIL", "SMS", "EMAIL"]` và production bỏ qua dedup. `verify(port).send("EMAIL", notice)` sẽ thấy hai lời gọi `EMAIL`. Nếu hợp đồng cấm gửi trùng, hãy sửa logic loại trùng.

**Đừng sửa `times(1)` thành `times(2)`** vì điều đó chấp nhận đúng bug cần phát hiện.

### 14.2. Retry hợp lệ

Một cổng gửi có thể được phép thử lại sau lỗi tạm thời:

```java
// Pseudocode minh họa yêu cầu retry:
attemptSend();
if (transientFailure) {
    attemptSend();
}
```

Nếu test mong một **attempt** nhưng hợp đồng cho phép hai attempt, `TooMany` có thể phản ánh kỳ vọng sai. Tuy nhiên, phải phân biệt:

- **Số lần gọi adapter**: có thể lớn hơn một do retry.
- **Số tác dụng phụ thành công**: có thể cần bảo đảm idempotency.
- **Số event cuối cùng được downstream xử lý**: không thể chứng minh bằng mock của producer.

Đặc biệt với **cổng thanh toán**, không nên nới lỏng verification trước khi xác định idempotency key và hậu quả khi request đầu tiên đã thành công nhưng phản hồi timeout.

### 14.3. Callback/listener được đăng ký hai lần

Một listener đăng ký lại ở mỗi lần khởi động hoặc một callback được attach lặp có thể phát hai event cho một completion. Nếu `verify(...times(1))` báo có hai interaction, kiểm tra:

- Có hai registration của cùng listener không?
- Code `thenApply(...)` hay `whenComplete(...)` được gắn hai lần không?
- Cùng một message bị consumer redeliver nhưng handler không idempotent?
- Có hai instance service cùng subscribe vào một nguồn và cùng gọi mock được chia sẻ?

Không đoán nguyên nhân chỉ từ `TooManyActualInvocations`. Dùng stack trace, correlation ID và test theo ranh giới thực tế để xác định duplications.

## 15. TooFew từ return sớm, filter và thời điểm bất đồng bộ

Số lần gọi **thiếu** có thể đến từ logic hoặc từ chính cách viết test.

### 15.1. SUT dừng sớm vì exception

Nếu vòng lặp gửi `EMAIL → SMS → PUSH` nhưng `send("SMS")` ném ngoại lệ đồng bộ, `PUSH` sẽ không được gọi. Test `verify(port, times(3)).send(...)` có thể báo chỉ thấy hai. Với hợp đồng “dừng khi adapter báo lỗi”, test nên assert exception, hai lời gọi đã thực hiện, và `never()` cho `PUSH` — **không yêu cầu ba lần**.

Nếu hợp đồng mới là “cố gắng mọi kênh dù một kênh lỗi”, production phải đổi chiến lược xử lý lỗi, không phải đơn giản sửa verify.

### 15.2. Logic lọc nhầm

Một điều kiện `if (channel.startsWith("E"))` không đúng có thể bỏ sót `SMS`. Khi đó test mong cả hai kênh hợp lệ sẽ phát hiện thiếu tương tác. Captor giúp nhận ra chính kênh nào không được gửi.

### 15.3. Verification trước khi future hoàn tất

Giả sử SUT trả `CompletableFuture<Void>`, còn callback gửi thông báo chạy sau:

```java
// TRÍCH ĐOẠN MINH HỌA cho một API bất đồng bộ khác:
CompletableFuture<Void> done = asyncSut.announceReadyAsync(...);

// Không nên verify ngay nếu callback vẫn còn chạy:
// verify(port, times(2)).send(anyString(), any(DispatchNotice.class));

// Chờ stage biểu diễn hoàn tất nghiệp vụ với giới hạn hợp lý
// hoặc điều khiển executor/future trong unit test, rồi verify.
done.join();
verify(port, times(2))
        .send(anyString(), any(DispatchNotice.class));
```

Đoạn này **không thuộc `DispatchNotificationService` đồng bộ ở mục 5**, mà minh họa phiên bản API khác có completion stage. Trong một test có nguy cơ không bao giờ hoàn tất, `join()` có thể chờ vô hạn; dùng future do test điều khiển hoặc `get(timeout, unit)` để giới hạn việc chờ. Cần bảo đảm `done` thực sự đại diện cho **tất cả lời gọi cần verify**, không chỉ việc xếp lịch.

**Tránh `Thread.sleep(...)`**: sleep không biết điều kiện nghiệp vụ nào đã xong và có thể khiến test flaky trên CI.

### 15.4. verify(timeout(...)) không chữa được mọi race

Mockito có `timeout(...)` để chờ tương tác trong giới hạn. Ví dụ `verify(port, timeout(500).times(2)).send(...)` có thể tiện khi không có tín hiệu completion tốt hơn. Nhưng đây là cơ chế dựa thời gian; nó không bảo đảm listener đã kết thúc, không khẳng định **không có lời gọi thứ ba sau khi verification thành công**, và không thay thế được future/scheduler kiểm soát được.

Nếu hệ thống cần chứng minh **đúng một** notification sau khi workflow đã hoàn tất, tốt hơn là chờ workflow đạt trạng thái cuối rồi verify dựa trên trạng thái ổn định.

## 16. atLeast, atMost, never và verifyNoMoreInteractions: dùng đúng ý nghĩa

Các verification mode không hoán đổi tùy ý:

| Câu Mockito | Ý nghĩa | Phù hợp khi |
| --- | --- | --- |
| `verify(mock).call()` | Chính xác 1 lần khớp | Một tác dụng phụ nghiệp vụ duy nhất. |
| `verify(mock, times(2)).call()` | Chính xác 2 lần khớp | Hợp đồng có 2 hành động/2 kênh. |
| `verify(mock, atLeastOnce()).call()` | Ít nhất 1 lần khớp | Chỉ cần hiện diện; số lần bổ sung thật sự được cho phép. |
| `verify(mock, atLeast(2)).call()` | Ít nhất 2 lần khớp | Hợp đồng cho phép nhiều hơn 2 lần. |
| `verify(mock, atMost(2)).call()` | Tối đa 2 lần khớp | Có thể không có lời gọi và được phép đến 2 lần. |
| `verify(mock, never()).call()` | Không có lời gọi khớp | Nhánh bị cấm tác dụng phụ cụ thể. |
| `verifyNoInteractions(mock)` | Không có interaction nào | Không được gọi collaborator ở mọi phương thức. |
| `verifyNoMoreInteractions(mock)` | Không còn invocation chưa được verify | Chỉ khi việc **cấm mọi tương tác bổ sung** thực sự là hợp đồng. |

**Phân biệt quan trọng:** `atMost(2)` cho phép cả **0**, **1** lẫn **2** lần. Nó không chứng minh “phải gọi hai lần”. `atLeastOnce()` cho phép gửi trùng. `never()` là yêu cầu cấm lời gọi phù hợp, nhưng nếu cần cấm mọi interaction lên mock, `verifyNoInteractions(...)` có nghĩa rộng hơn.

Đừng chữa `TooManyActualInvocations` bằng `atLeastOnce()` hoặc chữa `TooFewActualInvocations` bằng `atMost(n)` trừ khi chính **hợp đồng** cho phép sự linh hoạt ấy.

### verifyNoMoreInteractions không phải lớp bảo vệ mặc định

Ví dụ:

```java
verify(port).send("EMAIL", expected);
verifyNoMoreInteractions(port);
```

Câu thứ hai sẽ fail nếu còn một lời gọi `send("SMS", expected)` chưa verify. Điều này **có ích** khi hợp đồng là “chỉ kênh EMAIL được phép”. Nhưng nếu test chỉ cần chứng minh EMAIL đã được gửi đúng, việc cấm thêm mọi method khác có thể gây vỡ test khi refactor hợp lệ.

Chỉ thêm verification âm tính rộng khi **không có lời gọi bổ sung** là điều nghiệp vụ cần bảo vệ.

## 17. Phân biệt verification counts với strict stubbing

Nhiều người gặp test đỏ khi dùng `@ExtendWith(MockitoExtension.class)` rồi nghĩ mọi lỗi đều liên quan `times(n)`. Hai họ lỗi khác nhau:

- **Verification mismatch:** xảy ra khi test viết `verify(mock, times(n))` và lịch sử invocation không khớp. Ví dụ `TooManyActualInvocations`/`TooFewActualInvocations`.
- **Strict stubbing issue:** xảy ra khi một stub được cấu hình nhưng không dùng hoặc invocation không phù hợp với stub theo quy tắc strictness. Ví dụ `UnnecessaryStubbingException` hoặc `PotentialStubbingProblem`.

Ví dụ stub dư:

```java
// Trong một test validation, SUT không bao giờ gọi gateway:
when(gateway.fetchPrice("SKU-BAG")).thenReturn(150_000L);

// Khi dùng MockitoExtension strict stubbing, test có thể báo
// UnnecessaryStubbingException, dù bạn không hề gọi verify(times(n)).
```

Đây là **snippet minh họa** với một collaborator `gateway` khác, không thuộc SUT ở mục 5. Cách sửa là **không stub điều test không cần**, chứ không dùng `verify(mock, times(0))` để “sửa strictness”.

Đặt stubbing sát use case và tránh `lenient()` trên toàn bộ suite chỉ để bỏ qua cảnh báo hữu ích. Một stub thừa có thể chỉ ra test đã rẽ sang nhánh khác dự kiến, nhưng nó không phải cùng hiện tượng với TooFew verification.

## 18. Spy, method thật và lịch sử interaction gây bất ngờ

Một `spy` thường chạy method thật nếu không được stub. Điều đó làm lịch sử tương tác khó đoán hơn mock thuần:

```java
import static org.mockito.Mockito.spy;

// Ví dụ ý tưởng: một object thật có thể gọi helper bên trong.
AuditAccumulator spyAccumulator = spy(new AuditAccumulator());

// Nếu when(spyAccumulator.someMethod()) gọi method thật trong Arrange,
// nó có thể tạo tác dụng phụ trước khi SUT chạy.
```

Đây là đoạn **minh họa, không phải lớp test có thể biên dịch độc lập** vì `AuditAccumulator` là tên type tượng trưng. Điểm cần nhớ: `when(spy.method())` có thể chạy method thật ngay trong lúc stubbing. Khi muốn tránh hành vi ấy, có thể sử dụng `doReturn(...).when(spy).method(...)` theo hợp đồng.

Nếu bị `TooManyActualInvocations` trong test có spy, kiểm tra:

- Tương tác có phát sinh khi Arrange/stubbing không?
- Method thật có gọi một method khác trên cùng spy?
- Có gọi SUT hai lần trong một test?
- Có `@BeforeEach` setup dùng object thật đã tạo history không?

Không vì thế mà reset spy trước verify: reset có thể che chính lời gọi sai. **Ưu tiên mock collaborator tại ranh giới I/O** và chạy logic của SUT thật.

## 19. reset, clearInvocations và fixture dùng chung

Mockito cung cấp:

```java
clearInvocations(port); // xóa lịch sử lời gọi, giữ stubbing
reset(port);            // xóa cả stubbing lẫn lịch sử lời gọi
```

Đây là **cú pháp minh họa**, cần import tương ứng. Cả hai đều có thể làm một verification sau đó thấy **ít invocation hơn trước**. Nếu bạn gọi chúng trong một test trước khi assert, kết quả `TooFewActualInvocations` hoặc verification “không có tương tác” có thể không còn phản ánh hành vi thực từ đầu kịch bản.

Thực hành tốt hơn:

- Tạo mock mới cho **mỗi test method** bằng `MockitoExtension`.
- Cấu hình stubbing đúng cho use case hiện tại, không chia sẻ mock qua các test khác nhau.
- Khi test có nhiều pha, mô tả rõ điểm quan sát thay vì “xóa lịch sử để test xanh”.
- Không reset/clear mock trong khi asynchronous callback còn có thể gọi tới nó.

Nếu test chỉ pass khi chạy riêng nhưng fail khi chạy cả suite, kiểm tra shared static mock, context/cache, listener đăng ký toàn cục hoặc dữ liệu từ lượt trước **trước khi** nâng số lần kỳ vọng.

## 20. Chẩn đoán khi cùng method có nhiều overload hoặc nhiều đối số

Một phương thức có overload có thể khiến test verify **khác chữ ký method** với lời gọi production:

```java
interface EventBridge {
    void publish(String topic, DispatchNotice notice);
    void publish(DispatchNotice notice);
}
```

Lời gọi:

```java
bridge.publish(expectedNotice);
```

không được tính vào verification:

```java
verify(bridge).publish("dispatch-ready", expectedNotice);
```

Dù cùng tên `publish`, đây là **hai method signature khác nhau**. Đừng chỉ nhìn tên method trong log; kiểm tra đúng overload, kiểu đối số và matcher.

Tương tự, một kênh `"EMAIL"` và `"email"` sẽ không bằng nhau nếu không có bước chuẩn hóa. Nếu business rule quy định case-insensitive, nên có quy tắc chuẩn hóa tại SUT hoặc matcher phản ánh chính xác contract, không dùng `anyString()` bừa bãi.

### Varargs và collection cũng ảnh hưởng match

Nếu port nhận `List<String> channels` trong **một** lời gọi thay vì một lời gọi mỗi kênh, việc test kỳ vọng `times(2)` là sai phạm vi:

```java
interface BatchNotifier {
    void sendBatch(List<String> channels, DispatchNotice notice);
}
```

Với contract `sendBatch(List.of("EMAIL", "SMS"), notice)`, có **một** invocation chứa **hai** phần tử. Mockito đếm số lần **gọi method**, không đếm phần tử trong collection. Hãy tách rõ “số request” và “số item trong request”.

## 21. Một ví dụ kiểm tra chính lỗi Mockito để học, không đưa vào test nghiệp vụ

Trong bài học hoặc workshop, đôi khi hữu ích khi thấy trực tiếp hai exception type trên một mock. Đoạn dưới dùng Mockito độc lập, không gọi SUT, và **chỉ nhằm học cơ chế verification**:

```java
import org.junit.jupiter.api.Test;
import org.mockito.exceptions.verification.TooFewActualInvocations;
import org.mockito.exceptions.verification.TooManyActualInvocations;

import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;

class MockitoCountDiagnosticDemo {
    @Test
    void demonstratesBothMismatchTypes() {
        NotificationPort port = mock(NotificationPort.class);
        DispatchNotice notice = new DispatchNotice("PK-DEMO", "READY");

        port.send("EMAIL", notice);
        port.send("SMS", notice);

        assertThrows(TooManyActualInvocations.class,
                () -> verify(port, times(1))
                        .send(anyString(), eq(notice)));

        assertThrows(TooFewActualInvocations.class,
                () -> verify(port, times(3))
                        .send(anyString(), eq(notice)));
    }
}
```

**Không nên sao chép test này làm tiêu chí nghiệm thu sản phẩm.** Nó chỉ chứng minh Mockito phát ra loại lỗi nào khi lịch sử có hai lời gọi khớp nhưng test yêu cầu một hoặc ba lần. Trong unit test thực tế, mục tiêu là kiểm tra **SUT thật** và hợp đồng nghiệp vụ, không phải kiểm tra chính Mockito.

Một lưu ý thêm: khi học hoặc sửa code legacy, tên exception cụ thể có thể thay đổi theo **verification mode và phiên bản thư viện**. Đừng viết business tests phụ thuộc vào việc Mockito phải ném một subclass verification exception nếu bạn chỉ cần khẳng định hành vi của SUT.

## 22. Tình huống thực tế: đếm retry mà không che duplicate payment

Giả sử một `PaymentGateway.authorize(...)` có thể được gọi lại khi timeout. Cần tách ba quy tắc:

1. **Bao nhiêu lần thử được phép?** Ví dụ tối đa ba attempts.
2. **Trong hoàn cảnh nào retry?** Chỉ lỗi được xem là transient, không retry lỗi nghiệp vụ đã được xác nhận.
3. **Tác dụng phụ cuối cùng có được nhân đôi không?** Cần idempotency key và contract của gateway thật.

Nếu test ghi:

```java
verify(paymentGateway, times(1)).authorize(...);
```

nhưng implementation được phép thử hai lần sau timeout, `TooManyActualInvocations` có thể là do test cố định số attempt sai. Tuy nhiên, đổi sang:

```java
verify(paymentGateway, atLeastOnce()).authorize(...);
```

có thể bỏ lọt một vòng lặp retry vô hạn hoặc duplicate charge. Lựa chọn đúng là diễn đạt **retry policy** bằng test riêng cho success-first-attempt, transient-then-success, permanent-failure, retry-limit và idempotency khi cần; giữ mock ở tầng điều phối và bổ sung integration/contract test cho adapter thanh toán thật.

Các dòng trên là **minh họa cú pháp**, không phải code biên dịch độc lập vì `paymentGateway`/overload `authorize` phụ thuộc dự án. Đừng biến matcher `...` thành code thật; trong test triển khai hãy thay bằng đối số/verification cụ thể.

## 23. Bảng phân biệt cách sửa đúng và cách sửa gây nguy hiểm

| Khi thấy lỗi | Cách sửa đáng cân nhắc | Cách sửa dễ che bug |
| --- | --- | --- |
| TooMany khi input có channel trùng | Deduplicate input nếu hợp đồng yêu cầu một lần/kênh. | Đổi `times(1)` thành `times(2)` cho kênh bị gửi trùng. |
| TooMany do matcher `anyString()` gom hai kênh | Verify `"EMAIL"` và `"SMS"` riêng hoặc `times(2)` đúng hợp đồng. | Dùng `atLeastOnce()` mà không kiểm soát số lần. |
| TooFew khi test đếm raw list thay vì unique list | Sửa kỳ vọng từ 3 thành 2 theo hợp đồng. | Thêm lời gọi giả vào SUT cho đủ 3. |
| TooFew do callback chưa chạy | Chờ future/stage cuối hoặc manual executor, rồi verify. | Tăng thời gian `Thread.sleep` tùy ý. |
| TooFew vì đối số sai | Sửa mapping SUT hoặc expectation dữ liệu chính xác. | Đổi tất cả đối số thành `any()`. |
| Unexpected extra call do test dùng shared mock | Cô lập mock từng test, hoàn tất worker trước cleanup. | `reset` ngay trước verify. |
| TooMany do retry sai | Sửa điều kiện dừng/retry policy theo nghiệp vụ. | Cho phép vô hạn bằng `atLeastOnce()`. |
| TooFew do nhánh exception dừng sớm | Xác định hợp đồng “fail fast” hay “best effort”, test đúng nhánh. | Chỉ nâng/hạ `times(n)` mà không xem exception. |
| Nhầm lỗi strict stubbing với count verification | Sửa stub dư, kiểm tra đúng setup. | Bật `lenient()` cho toàn bộ test suite. |

Đây không phải luật “luôn sửa SUT” hay “luôn sửa test”. Cần đối chiếu **ý nghĩa nghiệp vụ** và bằng chứng thực tế trước.

## 24. Một quy trình thực hành có thể dùng khi debug trên CI

Khi một test Mockito đỏ trong CI với `TooManyActualInvocations` hoặc `TooFewActualInvocations`:

1. Lấy **tên test, thông báo wanted/actual, source location** và nhánh dữ liệu đầu vào.
2. Chạy test đơn lẻ để biết có phụ thuộc thứ tự test, shared fixture hay không.
3. Đọc `verify(...)`: method signature, matcher, `times(n)`, có dùng `never`/`atLeast` không.
4. Lấy danh sách lời gọi thực tế từ stack trace hoặc `mockingDetails(...)` nếu cần.
5. Phân biệt lời gọi do **Arrange**, do **SUT Act**, do **async callback**, hay do test khác.
6. Xem business rule: **per item, per unique key, per batch, per retry attempt, hay per transaction?**
7. Kiểm tra code đường đi: loop, dedup, mapping, return sớm, exception, retry hoặc subscription.
8. Nếu async, đợi completion có giới hạn và chỉ verify khi trạng thái cần quan sát đã ổn định.
9. Sửa tầng sai và thêm assertion đầu ra/tác dụng phụ quan trọng; không chỉ nới matcher.
10. Chạy lại test riêng và các test liên quan; kiểm tra có regression với input trùng, rỗng và lỗi adapter không.

**Dữ liệu đầu vào là chìa khóa.** Test với hai kênh khác nhau chưa chắc bắt được bug duplicate; test với `["EMAIL", "SMS", "EMAIL"]` bắt được việc SUT bỏ quên quy tắc loại trùng. Tương tự, chỉ test retry thành công ngay không phát hiện vòng lặp retry vô hạn trong nhánh timeout.

## 25. Bài tập tự kiểm tra

**Bài 1.** SUT gọi `port.send("EMAIL", ready)` hai lần. Test viết `verify(port).send("EMAIL", ready)`. Lỗi điển hình là gì?

**Đáp án:** `TooManyActualInvocations` vì `verify(mock)` mặc định yêu cầu đúng một lời gọi khớp, còn thực tế có hai.

**Bài 2.** SUT gọi `port.send("EMAIL", ready)` và `port.send("SMS", ready)`. Test viết `verify(port, times(3)).send(anyString(), eq(ready))`. Vấn đề gì?

**Đáp án:** Chỉ có hai lời gọi khớp nên có thể bị `TooFewActualInvocations`; hãy kiểm tra hợp đồng có thật sự cần ba kênh không.

**Bài 3.** Lịch sử có hai lời gọi khác kênh như trên. Vì sao `verify(port).send("EMAIL", ready)` vẫn pass?

**Đáp án:** Mockito đếm những invocation khớp **cả method lẫn đối số**, không đếm mọi lời gọi `send` trên mock. Chỉ một lời gọi `EMAIL` khớp.

**Bài 4.** Có một lời gọi `send("SMS", ready)` nhưng test muốn `send("PUSH", ready)` một lần. Đây có nhất thiết là `TooFewActualInvocations` không?

**Đáp án:** Không. Không có invocation nào khớp đối số `PUSH`; Mockito có thể báo `WantedButNotInvoked` hoặc `ArgumentsAreDifferent` tùy bối cảnh.

**Bài 5.** Gặp `TooManyActualInvocations` với kênh `EMAIL` trong list đầu vào có hai `EMAIL`, khi nghiệp vụ đòi một lần/kênh. Nên sửa gì?

**Đáp án:** Sửa SUT loại trùng hoặc cơ chế idempotency đúng ranh giới. Không đổi `times(1)` thành `times(2)` để che duplicate.

**Bài 6.** Vì sao không nên đổi `times(1)` thành `atLeastOnce()` cho một thao tác thu tiền?

**Đáp án:** Vì nó cho phép nhiều lần gọi và có thể bỏ lọt duplicate charge; phải xem retry policy, idempotency và hợp đồng nghiệp vụ.

**Bài 7.** Một method nhận `List.of("EMAIL", "SMS")` trong **một** lời gọi `sendBatch(...)`. Mockito đếm mấy invocation?

**Đáp án:** **Một** lời gọi `sendBatch`, không phải hai, vì phần tử trong collection không được tính như từng invocation riêng.

**Bài 8.** Dùng `verify(port, times(2)).send(captor.capture(), noticeCaptor.capture())`, nên đọc gì để xem cả hai lần?

**Đáp án:** `captor.getAllValues()` và `noticeCaptor.getAllValues()` sau khi verification pass; `getValue()` chỉ cho lần cuối.

**Bài 9.** SUT dùng `CompletableFuture` và callback gửi thông báo. Vì sao verify ngay sau khi gọi method có thể báo TooFew?

**Đáp án:** Lời gọi dự kiến có thể chưa xảy ra vì callback chưa được chạy. Chờ future/stage hoàn tất hoặc kiểm soát executor trước khi verify.

**Bài 10.** Test đỏ với `UnnecessaryStubbingException`, dù không có `verify(times(n))`. Đây có phải là `TooFewActualInvocations` không?

**Đáp án:** Không. Đó là strict stubbing báo stub không dùng, cần xem setup/stubbing của test.

**Bài 11.** Vì sao `clearInvocations(port)` trước `verifyNoInteractions(port)` nguy hiểm?

**Đáp án:** Nó xóa lịch sử, khiến verification có thể pass dù collaborator đã được gọi trước đó. Hãy verify trên mock mới, không xóa dấu vết để làm xanh test.

**Bài 12.** Một test thực hiện `verify(port, times(2)).send(anyString(), eq(ready))` và pass. Nó đã chứng minh chính hai kênh `EMAIL` và `SMS` được gửi chưa?

**Đáp án:** Chưa. Nó chỉ chứng minh có hai lời gọi khớp một chuỗi không null và `ready`; cả hai có thể là `EMAIL`. Nếu hai kênh cụ thể là hợp đồng, verify từng kênh hoặc capture danh sách.

**Bài 13.** Với `verify(port, never()).send("EMAIL", ready)` mà SUT gọi một lần, exception nhất thiết là `TooManyActualInvocations`?

**Đáp án:** Không. Mockito thường dùng `NeverWantedButInvoked` cho chế độ `never()`.

**Bài 14.** Khi nào `verifyNoMoreInteractions(port)` phù hợp?

**Đáp án:** Khi việc **không có bất kỳ lời gọi ngoài những lời đã verify** là yêu cầu thực sự; không phải bước mặc định để làm test “nghiêm ngặt hơn”.

**Bài 15.** Một test chỉ pass khi chạy riêng, thất bại trong suite với TooMany. Nên kiểm tra gì trước khi tăng `times(n)`?

**Đáp án:** Shared mock/fixture, listener bị đăng ký lặp, việc cleanup worker bất đồng bộ, code setup và trạng thái dùng chung; số lần kỳ vọng không nên phụ thuộc thứ tự chạy test.

## Ghi nhớ

**`TooManyActualInvocations` và `TooFewActualInvocations` là tín hiệu chênh lệch giữa số lời gọi *khớp verification* và số lần test yêu cầu.** Để chẩn đoán chính xác, hãy đọc `Wanted/Actual`, method signature, matcher, source location và hợp đồng nghiệp vụ. Với `verify(mock)` mặc định là **một** lần; `times(n)` đếm những invocation khớp method và đối số, không phải mọi tương tác hoặc mọi item trong payload. Nếu cần nhìn rõ các lời gọi, dùng `ArgumentCaptor.getAllValues()` hoặc `mockingDetails(...).getInvocations()`. Đừng nới `times(1)` thành `atLeastOnce()`, thay dữ liệu bằng `any()` hay xóa history bằng `reset` chỉ để che lỗi: hãy sửa đúng vấn đề ở SUT, test, fixture hoặc thời điểm đồng bộ. Kiểm chứng các tương tác **có ý nghĩa nghiệp vụ** mới là cách giữ unit test Mockito vừa chính xác vừa bền khi refactor.
