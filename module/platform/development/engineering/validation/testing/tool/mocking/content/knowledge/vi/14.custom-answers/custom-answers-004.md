# `returnsFirstArg` và các tiện ích `AdditionalAnswers` phù hợp

## Mục tiêu học tập

Khi stub một phương thức bằng Mockito, đôi khi kết quả trả về không phải một hằng số cố định. Có trường hợp repository trả lại đúng object vừa nhận, một factory chọn một trong các đối số, hoặc một nguồn trạng thái trả các kết quả theo thứ tự. Ta có thể viết callback `Answer` tùy biến cho từng trường hợp, nhưng Mockito đã cung cấp các tiện ích có sẵn trong **`AdditionalAnswers`**.

Trong chương **Answer tùy biến** của module thực hành test double và Mockito, bài học này giúp bạn:

- Dùng `thenAnswer(AdditionalAnswers.returnsFirstArg())` khi kết quả cần chính là đối số đầu tiên.
- Chọn `returnsSecondArg()`, `returnsLastArg()` hoặc `returnsArgAt(index)` khi cần lấy một đối số khác.
- Dùng `returnsElementsOf(...)` để mô phỏng một chuỗi phản hồi xác định.
- Hiểu khi nào cần viết `Answer<T>` tùy biến bằng `InvocationOnMock`.
- Nhận biết giới hạn của `AdditionalAnswers`: tương thích kiểu trả về, thứ tự lời gọi, trạng thái object và side effect.
- Giữ test rõ ràng bằng cách chỉ mô phỏng hành vi của phụ thuộc mà SUT thực sự cần.

## 1. `Answer` và `thenAnswer` là gì?

Stubbing thông thường khai báo một kết quả cụ thể:

```java
when(repository.findById("USR-7")).thenReturn(Optional.of(user));
```

Khi cần kết quả phụ thuộc vào **lời gọi hiện tại**, ta có thể dùng `thenAnswer(...)`. Một `Answer<T>` là callback mà Mockito gọi khi mock nhận lời gọi khớp với stub. Callback nhận một `InvocationOnMock`, từ đó có thể đọc các đối số và quyết định kết quả.

```java
when(gateway.echo(anyString())).thenAnswer(invocation -> {
    String value = invocation.getArgument(0);
    return value;
});
```

Ví dụ trên trả lại chuỗi được truyền vào. Mockito có tiện ích dựng sẵn cho đúng hành vi đó: `AdditionalAnswers.returnsFirstArg()`.

```java
when(gateway.echo(anyString()))
    .thenAnswer(AdditionalAnswers.returnsFirstArg());
```

Hai cách có kết quả tương tự trong trường hợp này. Cách dùng tiện ích dựng sẵn ngắn hơn và cho người đọc biết ngay ý định: **trả lại đối số đầu tiên**.

## 2. Ví dụ thực tế: repository trả lại entity vừa lưu

Một repository thường nhận entity từ service và trả lại entity đã lưu. Trong production, repository có thể ghi database, sinh khóa hoặc áp dụng quy tắc persistence. Trong unit test của service, ta chỉ muốn mô phỏng hợp đồng đơn giản: repository trả lại **chính object đã nhận**.

**Mã ứng dụng (Java 17+):**

```java
record User(String email, String displayName) {}

interface UserRepository {
    User save(User user);
}

final class RegistrationService {
    private final UserRepository users;

    RegistrationService(UserRepository users) {
        this.users = users;
    }

    User register(String email, String displayName) {
        if (email == null || email.isBlank()
                || displayName == null || displayName.isBlank()) {
            throw new IllegalArgumentException("Email and name are required");
        }

        User user = new User(email.trim(), displayName.trim());
        return users.save(user);
    }
}
```

**Unit test dùng `returnsFirstArg()`:**

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertSame;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.AdditionalAnswers;
import org.mockito.ArgumentCaptor;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class RegistrationServiceTest {
    @Mock UserRepository users;

    @Test
    void returnsTheUserPassedToRepository() {
        when(users.save(any(User.class)))
            .thenAnswer(AdditionalAnswers.returnsFirstArg());
        RegistrationService service = new RegistrationService(users);

        User result = service.register("  an@example.com  ", "  An  ");

        ArgumentCaptor<User> captor = ArgumentCaptor.forClass(User.class);
        verify(users).save(captor.capture());

        assertEquals(new User("an@example.com", "An"), captor.getValue());
        assertSame(captor.getValue(), result);
    }
}
```

Đọc test theo ba pha:

1. **Given:** mock `users` được cấu hình để `save(user)` trả lại đối số đầu tiên. SUT `RegistrationService` vẫn là đối tượng thật.
2. **When:** gọi `register(...)`; service chuẩn hóa email/tên, tạo một `User` mới và chuyển nó cho repository.
3. **Then:** captor thu đối số thực tế đã truyền. `assertEquals` kiểm tra nội dung, còn `assertSame` kiểm tra kết quả service trả về chính là cùng một tham chiếu mà repository nhận.

Ở đây `any(User.class)` khớp một `User` không null; `capture()` là matcher trong `verify`, nên chỉ có một đối số và không cần `eq(...)` bổ sung.

### Điều `returnsFirstArg()` không làm

`returnsFirstArg()` **không ghi database**, không tạo ID, không sao chép object và không thêm giá trị mặc định vào entity. Nó chỉ trả về đúng đối số đầu tiên của lời gọi mock. Nếu repository thật có trách nhiệm sinh ID hoặc cập nhật thời gian tạo, test cần stub mô phỏng hành vi đó hoặc kiểm tra riêng adapter persistence.

Vì trả lại cùng tham chiếu, thay đổi object sau khi gọi mock có thể được quan sát qua cả biến ban đầu và biến kết quả. Nếu cần snapshot bất biến, hãy dùng value object bất biến hoặc tự tạo bản sao trong custom `Answer`.

## 3. Các tiện ích trả về một đối số khác

Ngoài `returnsFirstArg()`, Mockito cung cấp những tiện ích cùng nhóm:

| Tiện ích | Hành vi |
|---|---|
| `returnsFirstArg()` | Trả đối số ở vị trí đầu tiên (index `0`) |
| `returnsSecondArg()` | Trả đối số thứ hai (index `1`) |
| `returnsLastArg()` | Trả đối số cuối cùng |
| `returnsArgAt(index)` | Trả đối số tại vị trí được chỉ định, index bắt đầu từ `0` |

**Ví dụ chọn đối số dự phòng:**

```java
interface LabelSelector {
    String choose(String preferred, String fallback);
}
```

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

import org.junit.jupiter.api.Test;
import org.mockito.AdditionalAnswers;

class LabelSelectorTest {
    @Test
    void returnsSecondArgument() {
        LabelSelector selector = mock(LabelSelector.class);
        when(selector.choose(anyString(), anyString()))
            .thenAnswer(AdditionalAnswers.returnsSecondArg());

        assertEquals("backup", selector.choose("primary", "backup"));
    }
}
```

Nếu dùng `returnsArgAt(1)`, kết quả tương tự:

```java
when(selector.choose(anyString(), anyString()))
    .thenAnswer(AdditionalAnswers.returnsArgAt(1));
```

Các tiện ích này chỉ phù hợp khi **kiểu đối số được chọn tương thích với kiểu trả về của phương thức**. Ví dụ `String choose(String, String)` có thể trả một đối số `String`; còn `String format(User user)` không thể an toàn khi yêu cầu trả trực tiếp một `User`.

Đối với API có nhiều đối số cùng kiểu, `returnsArgAt(index)` giúp nêu rõ lựa chọn theo vị trí. Tuy nhiên, nếu thứ tự đối số khó nhớ hoặc ý nghĩa nghiệp vụ không rõ, hãy cân nhắc viết một custom `Answer` có tên biến dễ hiểu thay vì rải các con số `0`, `1`, `2` trong test.

## 4. `returnsElementsOf(...)`: cấp kết quả theo chuỗi

Một số phụ thuộc được gọi nhiều lần và mỗi lần trả một phần tử tiếp theo, ví dụ nguồn trạng thái giả lập hoặc bộ cấp mã thử nghiệm. `AdditionalAnswers.returnsElementsOf(collection)` cung cấp câu trả lời tuần tự từ một collection:

```java
interface StatusFeed {
    String nextStatus();
}
```

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import java.util.List;
import org.junit.jupiter.api.Test;
import org.mockito.AdditionalAnswers;

class StatusFeedTest {
    @Test
    void returnsConfiguredElementsInSequence() {
        StatusFeed feed = mock(StatusFeed.class);
        when(feed.nextStatus()).thenAnswer(
            AdditionalAnswers.returnsElementsOf(
                List.of("UP", "DEGRADED", "UP")
            )
        );

        assertEquals("UP", feed.nextStatus());
        assertEquals("DEGRADED", feed.nextStatus());
        assertEquals("UP", feed.nextStatus());
        verify(feed, times(3)).nextStatus();
    }
}
```

Ở ví dụ này, test điều khiển ba kết quả theo thứ tự, không cần đồng hồ thật hoặc một dịch vụ giám sát thật. Theo hành vi của tiện ích, khi collection đã được dùng hết, phần tử cuối tiếp tục được trả về ở các lần gọi sau. Vì vậy, nếu test quan tâm số lần gọi, hãy xác minh số lần mong đợi bằng `times(n)`; đừng giả định collection cạn thì mock tự ném ngoại lệ.

**Phân biệt với `thenReturn(a, b, c)`:** cả hai đều có thể tạo chuỗi câu trả lời. `thenReturn(a, b, c)` phù hợp với một số ít giá trị viết trực tiếp; `returnsElementsOf(collection)` hữu ích khi dữ liệu đã nằm trong một collection được chuẩn bị trước. Với kịch bản dài hoặc phụ thuộc vào đối số từng lần gọi, một custom `Answer` có thể dễ đọc hơn.

## 5. Khi nào nên viết custom `Answer`?

Các tiện ích có sẵn đủ tốt cho những hành vi đơn giản: trả một đối số, chọn một vị trí, hoặc phát chuỗi giá trị. Khi kết quả cần **được tính từ nhiều đối số**, tạo object mới hoặc tuân theo quy tắc cụ thể, viết lambda `thenAnswer(...)` sẽ rõ ràng hơn.

Ví dụ một cổng tạo hóa đơn nhận mã đơn và tổng tiền, rồi trả về hóa đơn có ID do phía persistence tạo:

```java
record Invoice(String id, String orderId, long total) {}

interface InvoiceGateway {
    Invoice create(String orderId, long total);
}
```

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.ArgumentMatchers.anyLong;
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

import org.junit.jupiter.api.Test;
import org.mockito.invocation.InvocationOnMock;

class InvoiceGatewayTest {
    @Test
    void createsDeterministicInvoiceFromInvocationArguments() {
        InvoiceGateway gateway = mock(InvoiceGateway.class);
        when(gateway.create(anyString(), anyLong())).thenAnswer(
            (InvocationOnMock invocation) -> {
                String orderId = invocation.getArgument(0);
                Long total = invocation.getArgument(1);
                return new Invoice("INV-100", orderId, total);
            }
        );

        Invoice invoice = gateway.create("ORD-42", 250_000L);

        assertEquals(
            new Invoice("INV-100", "ORD-42", 250_000L),
            invoice
        );
    }
}
```

Trong callback:

- `invocation.getArgument(0)` lấy đối số đầu tiên theo vị trí, ở đây là `orderId`.
- `invocation.getArgument(1)` lấy đối số thứ hai; giá trị `long` được boxing thành `Long`.
- Lambda trả một `Invoice` mới, phù hợp với kiểu trả về của `InvoiceGateway.create(...)`.

Đây là **Answer của mock**, không phải logic persistence thật. Nếu callback bắt đầu chứa nhiều quy tắc tính hóa đơn, thuế, chiết khấu hoặc trạng thái, test có thể đang lặp lại logic production và trở nên khó tin cậy. Hãy giữ Answer ngắn, xác định và chỉ mô phỏng phần hợp đồng của phụ thuộc mà SUT cần.

## 6. `delegatesTo(...)`: ủy quyền cho một implementation khác

`AdditionalAnswers.delegatesTo(delegate)` tạo một `Answer` chuyển lời gọi tới một object khác. Nó có thể hữu ích khi muốn mock một interface nhưng để các phương thức mặc định được xử lý bởi một implementation cụ thể:

```java
interface GreetingFormatter {
    String format(String name);
}

final class DefaultGreetingFormatter implements GreetingFormatter {
    @Override
    public String format(String name) {
        return "Hello, " + name;
    }
}
```

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;

import org.junit.jupiter.api.Test;
import org.mockito.AdditionalAnswers;

class DelegatingFormatterTest {
    @Test
    void delegatesCallsToConfiguredImplementation() {
        GreetingFormatter delegate = new DefaultGreetingFormatter();
        GreetingFormatter formatter = mock(
            GreetingFormatter.class,
            AdditionalAnswers.delegatesTo(delegate)
        );

        assertEquals("Hello, An", formatter.format("An"));
        verify(formatter).format("An");
    }
}
```

Khác với `returnsFirstArg()`, `delegatesTo(...)` thực sự gọi implementation được ủy quyền. Vì vậy, side effect và trạng thái của delegate vẫn có thể xảy ra. Đây là một cách tạo mock có **default answer** chuyển tiếp, không phải cách cô lập hoàn toàn phụ thuộc. Chỉ sử dụng khi việc ủy quyền là có chủ đích; với unit test thông thường, mock một dependency và stub rõ phương thức cần dùng thường dễ đọc hơn.

## 7. Khi nào không nên dùng Answer tùy biến?

Không phải mọi stub đều cần `thenAnswer`. Nếu đầu vào và kết quả đã biết, `thenReturn` thường ngắn và dễ hiểu hơn:

```java
when(repository.findById("USR-7"))
    .thenReturn(Optional.of(new User("an@example.com", "An")));
```

Hãy chọn API đơn giản nhất diễn đạt đúng hành vi:

| Nhu cầu | Cách viết nên ưu tiên |
|---|---|
| Một đầu vào cố định, kết quả cố định | `when(...).thenReturn(value)` |
| Một lời gọi trả lại đối số đầu tiên | `thenAnswer(AdditionalAnswers.returnsFirstArg())` |
| Trả lại đối số thứ hai hoặc vị trí khác | `returnsSecondArg()`, `returnsArgAt(index)` |
| Trả các phần tử theo thứ tự | `returnsElementsOf(collection)` hoặc `thenReturn(a, b, c)` |
| Tính kết quả từ nhiều đối số | Lambda `thenAnswer(invocation -> ...)` |
| Chuyển lời gọi sang implementation khác | `delegatesTo(delegate)`, nếu side effect được chấp nhận |
| Phương thức `void` cần hành vi có điều kiện | `doAnswer(...).when(mock)...` hoặc `doThrow(...)` |

### `returnsFirstArg()` không dành cho phương thức `void`

Một phương thức `void` không có giá trị trả về để nhận kết quả từ `returnsFirstArg()`. Nếu cần mô phỏng side effect hoặc quan sát đối số của phương thức `void`, có thể dùng `doAnswer(...).when(mock)...`, hoặc thường đơn giản hơn là dùng `ArgumentCaptor` trong verification:

```java
interface AuditSink {
    void record(String event);
}

AuditSink audit = org.mockito.Mockito.mock(AuditSink.class);
audit.record("USER_REGISTERED");

org.mockito.ArgumentCaptor<String> eventCaptor =
    org.mockito.ArgumentCaptor.forClass(String.class);
org.mockito.Mockito.verify(audit).record(eventCaptor.capture());
org.junit.jupiter.api.Assertions.assertEquals(
    "USER_REGISTERED",
    eventCaptor.getValue()
);
```

Ví dụ trên kiểm tra đối số đã gửi tới mock; không cần tạo Answer chỉ để thu thập một tham số.

## 8. Các giới hạn và lỗi thường gặp

| Hiện tượng | Nguyên nhân | Cách xử lý |
|---|---|---|
| `ClassCastException` khi gọi stub `returnsFirstArg()` | Kiểu đối số đầu tiên không tương thích kiểu trả về | Chỉ dùng khi hai kiểu tương thích; nếu cần chuyển đổi, viết custom Answer rõ ràng |
| Kết quả không phải object đã lưu trong database | `returnsFirstArg()` chỉ trả tham số, không thực hiện persistence | Stub ID/kết quả persistence rõ ràng hoặc kiểm thử adapter riêng |
| Test thấy object đã thay đổi sau khi capture | Captor/Answer giữ tham chiếu, không tự copy | Dùng immutable object hoặc sao chép rõ ràng |
| Kết quả chuỗi lặp lại sau phần tử cuối | `returnsElementsOf` tiếp tục trả phần tử cuối khi collection cạn | Xác minh số lần gọi hoặc dùng custom Answer nếu muốn hành vi khác |
| `getArgument(index)` lấy nhầm dữ liệu | Nhầm thứ tự tham số hoặc index | Nhớ index bắt đầu từ `0`; đặt biến có tên ngay trong callback |
| Stub khó hiểu với nhiều điều kiện | Answer chứa quá nhiều logic nghiệp vụ | Chuyển quy tắc vào SUT thật hoặc một fake nhỏ, stub phản hồi đơn giản |
| Dùng `delegatesTo` nhưng vẫn có I/O thật | Lời gọi được chuyển sang implementation thật | Chỉ delegate khi đã kiểm soát side effect; dùng mock thuần nếu cần cô lập |

### Chú ý với matcher và kiểu dữ liệu

Ví dụ `when(repository.save(any(User.class)))` chỉ khớp `User` không null. Nếu phương thức có overload hoặc đối số generic, hãy làm rõ kiểu matcher để Java chọn đúng overload. Khi một lời gọi dùng matcher, tất cả đối số còn lại trong cùng lời gọi phải dùng matcher tương ứng, ví dụ `eq(...)`.

Không dùng `any()` làm giá trị thật để gọi một object Java không phải mock. Matcher chỉ có ý nghĩa trong stubbing/verification Mockito. Đối với primitive, dùng matcher đúng kiểu như `anyLong()` thay vì cast placeholder có thể là `null` rồi bị unbox.

## 9. Một test tốt cần kiểm tra điều gì?

Khi dùng `AdditionalAnswers`, hãy nhớ ba lớp trách nhiệm:

1. **SUT thật** quyết định hành vi nghiệp vụ, chẳng hạn chuẩn hóa dữ liệu trước khi lưu.
2. **Mock và Answer** mô phỏng phản hồi của phụ thuộc, chẳng hạn repository trả lại entity vừa nhận.
3. **Assertion và verification** chứng minh kết quả hoặc tương tác thuộc hợp đồng, chẳng hạn object đã được chuẩn hóa và truyền tới repository.

Đừng coi việc cấu hình `returnsFirstArg()` là bằng chứng service hoạt động đúng. Nếu service quên gọi repository, Answer không được thực thi; nếu service truyền dữ liệu sai, Answer có thể trả lại chính dữ liệu sai ấy. Hãy kiểm tra cả **đầu ra SUT** và **đối số tại ranh giới** khi cả hai đều thuộc yêu cầu.

Một cách tự kiểm tra hữu ích là thay đổi tạm một quy tắc: bỏ bước `trim()` trong `RegistrationService.register(...)`. Test cần phát hiện sự thay đổi bằng assertion trên user đã capture. Sau khi quan sát, khôi phục mã đúng. Đây là cách đánh giá test có thực sự bảo vệ dữ liệu gửi tới dependency hay chỉ đang nhận một kết quả mặc định.

## 10. Tự kiểm tra kiến thức

**Câu 1.** `when(repository.save(any(User.class))).thenAnswer(AdditionalAnswers.returnsFirstArg())` sẽ trả về gì?

**Đáp án:** Chính đối tượng `User` ở đối số đầu tiên của lời gọi `save` khớp với stub, cùng tham chiếu, không tự sao chép hoặc ghi database.

**Câu 2.** Một phương thức `String choose(String preferred, String fallback)` cần trả đối số thứ hai. Tiện ích nào phù hợp?

**Đáp án:** `AdditionalAnswers.returnsSecondArg()` hoặc `AdditionalAnswers.returnsArgAt(1)`; index của `returnsArgAt` bắt đầu từ `0`.

**Câu 3.** Muốn một mock trả lần lượt `"UP"`, `"DOWN"`, `"UP"` qua ba lời gọi, có thể dùng gì?

**Đáp án:** `AdditionalAnswers.returnsElementsOf(List.of("UP", "DOWN", "UP"))`, rồi kiểm tra số lần gọi nếu giới hạn lượt gọi là hợp đồng.

**Câu 4.** `returnsFirstArg()` có phù hợp khi phương thức nhận `User` nhưng trả về `String` không?

**Đáp án:** Không. Kiểu đối số và kiểu trả về không tương thích; hãy viết custom Answer để tạo chuỗi phù hợp hoặc stub một giá trị cụ thể.

**Câu 5.** `returnsElementsOf(...)` hết phần tử thì tự ném `NoSuchElementException` phải không?

**Đáp án:** Không. Tiện ích tiếp tục trả phần tử cuối cùng. Nếu yêu cầu là báo lỗi khi cạn, cần custom Answer có kiểm tra chỉ số và ném lỗi theo chủ đích.

**Câu 6.** Dùng `delegatesTo(realObject)` có còn nguy cơ chạy code thật không?

**Đáp án:** Có. Mục đích của `delegatesTo` là chuyển lời gọi sang implementation khác; side effect của implementation đó vẫn có thể xảy ra.

### Ghi nhớ

- `thenAnswer(...)` dùng khi kết quả phụ thuộc vào lời gọi; `AdditionalAnswers.returnsFirstArg()` trả lại đối số đầu tiên.
- `returnsSecondArg()`, `returnsLastArg()`, `returnsArgAt(index)` chọn đối số theo vị trí; kiểu đó phải tương thích với kiểu trả về.
- `returnsElementsOf(collection)` cấp câu trả lời theo thứ tự và tiếp tục dùng phần tử cuối khi collection cạn.
- Viết custom `Answer<T>` khi cần đọc nhiều đối số hoặc tạo kết quả mới; giữ callback ngắn, xác định và tránh lặp logic production.
- `delegatesTo(...)` gọi implementation được ủy quyền, vì vậy vẫn có thể tạo side effect.
- Answer và stubbing chỉ điều khiển mock; **assertion/verify mới kiểm tra hợp đồng** của SUT. Chỉ dùng tiện ích nào làm test rõ hơn và bền vững hơn.
