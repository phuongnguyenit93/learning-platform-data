# Thứ tự tương tác khi nào là một phần của hợp đồng nghiệp vụ

## 1. Có lời gọi đúng chưa đủ: đôi khi thứ tự cũng là hành vi

Trong module **ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING**, chúng ta dùng test double và Mockito để cô lập phụ thuộc khi kiểm thử Java. Những công cụ như `when(...).thenReturn(...)`, `verify(...)`, argument matcher và `ArgumentCaptor` giúp trả lời câu hỏi **đối tượng đã gọi cộng tác viên nào, với dữ liệu gì và bao nhiêu lần**. Nhưng có những yêu cầu cần thêm một chiều quan sát: **lời gọi nào phải xảy ra trước lời gọi nào?**

Hãy xét một hệ thống xóa tài khoản:

1. Kiểm tra người thao tác có quyền xóa tài khoản.
2. Chỉ khi được phép, yêu cầu xóa tài khoản.
3. Chỉ sau khi thao tác xóa không báo lỗi, công bố sự kiện `AccountDeleted`.

Nếu hệ thống gọi xóa **trước khi kiểm tra quyền**, đó là lỗi bảo mật dù cuối cùng trả về một exception. Nếu công bố sự kiện **trước khi yêu cầu xóa**, hệ thống khác có thể xử lý một sự kiện về tài khoản chưa được xóa. Hai lời gọi có thể đều đã xảy ra **đúng một lần**, nhưng quy trình vẫn sai.

Mockito hỗ trợ `InOrder` để kiểm tra thứ tự đã ghi nhận trên một hoặc nhiều mock:

~~~java
InOrder ordered = inOrder(accessPolicy, accounts, eventPublisher);

ordered.verify(accessPolicy).mayDelete("operator", "ACC-42");
ordered.verify(accounts).deleteById("ACC-42");
ordered.verify(eventPublisher).publishDeleted("ACC-42");
~~~

Tuy nhiên, `InOrder` **không nên xuất hiện trong mọi unit test**. Nếu hai phép tính/đọc dữ liệu độc lập có thể đổi vị trí mà kết quả nghiệp vụ không đổi, việc khóa thứ tự của chúng chỉ biến test thành bản ghi chi tiết triển khai và khiến nó dễ vỡ khi refactor.

### Kết quả học tập

Sau bài này, bạn có thể:

- Nhận biết khi thứ tự lời gọi thuộc **hợp đồng nghiệp vụ, bảo mật hoặc giao thức tương tác**.
- Phân biệt `verify` thông thường với `InOrder.verify` trên nhiều mock.
- Viết test JUnit Jupiter + Mockito cho chuỗi **kiểm tra quyền → xóa → phát sự kiện**.
- Kiểm tra nhánh bị từ chối và nhánh lỗi mà hành động phía sau **không được phép xảy ra**.
- Hiểu `InOrder` kiểm tra thứ tự **các lời gọi được chọn**, không mặc nhiên kiểm tra toàn bộ lịch sử.
- Chọn giữa `InOrder`, `never()`, `verifyNoInteractions(...)`, assertion trạng thái và integration test.
- Tránh verify thứ tự của getter, helper và các truy vấn độc lập không thuộc hợp đồng.

> Các ví dụ sử dụng **Java 17+**, **JUnit Jupiter** và **Mockito**. Test chạy lớp dịch vụ thật với mock ở ranh giới; không cần khởi động Spring context hay kết nối database/message broker.

## 2. Cách xác định thứ tự có phải hợp đồng

Trước khi viết `InOrder`, hỏi: **nếu đảo hai bước mà kết quả trả về trông vẫn giống nhau, có vi phạm một cam kết quan sát được không?**

| Tình huống | Thứ tự có quan trọng? | Vì sao? |
| --- | --- | --- |
| Kiểm tra quyền trước khi xóa dữ liệu | **Có** | Xóa trước rồi mới từ chối là vi phạm an toàn/bảo mật |
| Xác thực đầu vào trước khi yêu cầu thu tiền | **Có** | Không được tạo tác dụng phụ trên đầu vào chưa hợp lệ |
| Gửi biên nhận chỉ sau khi thanh toán được chấp nhận | **Có** | Tránh xác nhận sai một giao dịch chưa thành công |
| Công bố sự kiện sau khi hoàn thành thao tác ghi theo hợp đồng | **Có** | Consumer không nên thấy sự kiện về thay đổi chưa được thực hiện |
| Gọi `getTaxRate()` rồi `getShippingRate()`, cả hai độc lập | Thường **không** | Đảo vị trí không đổi kết quả cuối cùng |
| Gọi hai helper thuần túy để tính tổng và chuẩn hóa dữ liệu | Thường **không** | Đây là chi tiết tổ chức thuật toán |
| Ghi metric trước hoặc sau phép tính khi hợp đồng không quy định | Thường **không** | Test khóa thứ tự telemetry dễ gãy không cần thiết |
| Chuỗi giao thức `begin → write → commit` | **Có**, nếu đó là giao thức cổng đã định | Đảo thứ tự làm thao tác không hợp lệ |

**Không phải mọi thứ tự có trong code đều là thứ tự hợp đồng.** Một test tốt diễn đạt quy tắc mà nghiệp vụ cần bảo vệ; nó không bắt mọi lần refactor phải giữ nguyên thứ tự từng statement.

Ba dấu hiệu mạnh để xem thứ tự là hợp đồng:

1. **Có tác dụng phụ khó đảo ngược:** xóa dữ liệu, thu tiền, phát thông báo, công bố event.
2. **Có điều kiện tiền đề bắt buộc:** phải kiểm tra quyền, tồn tại, trạng thái hoặc kết quả được chấp thuận trước khi thực hiện hành động nguy hiểm.
3. **Có giao thức liên hệ giữa các cộng tác viên:** tài nguyên phải được tạo rồi mới sử dụng; trạng thái phải được lưu trước khi phát tín hiệu phụ thuộc vào trạng thái đó.

Ngược lại, với logic thuần túy, thường nên kiểm tra **giá trị trả về** thay vì thứ tự các helper.

## 3. Ba dạng kiểm tra khác nhau, đừng trộn mục tiêu

Hãy phân biệt rõ mục tiêu và công cụ:

| Câu hỏi của test | Công cụ phù hợp | Điều không được tự suy diễn |
| --- | --- | --- |
| Phương thức A có được gọi với đúng dữ liệu không? | `verify(mock).A(args)` | Không chứng minh A diễn ra trước B |
| A phải xảy ra **trước** B trên các mock | `InOrder` | Không tự cấm mọi lời gọi khác |
| Ở nhánh lỗi B tuyệt đối không được gọi | `verifyNoInteractions(mockB)` hoặc `never()` đúng phạm vi | Không chứng minh rollback hoặc dữ liệu thật |
| Dịch vụ phải trả kết quả cụ thể | `assertEquals`, `assertThrows` | Không chứng minh side effect ngoài hệ thống |
| Database đã commit hay message đã được broker nhận | Integration/contract test phù hợp | Mockito chỉ thấy invocation trên test double |

### Vì sao verify thông thường chưa đủ?

Giả sử trong code thực tế xảy ra:

~~~text
1. eventPublisher.publishDeleted("ACC-42")
2. accounts.deleteById("ACC-42")
~~~

Sau khi Act, hai kiểm tra này vẫn có thể thành công:

~~~java
verify(accounts).deleteById("ACC-42");
verify(eventPublisher).publishDeleted("ACC-42");
~~~

Mockito chỉ xác minh từng lời gọi **đã xảy ra** với tham số đúng, không biết test có muốn ràng buộc thứ tự hay không. Việc viết `verify(accounts)` trước `verify(eventPublisher)` trong **mã test** không làm Mockito áp dụng thứ tự đó lên lịch sử runtime.

Cùng tình huống nhưng dùng `InOrder`:

~~~java
InOrder sequence = inOrder(accounts, eventPublisher);
sequence.verify(accounts).deleteById("ACC-42");
sequence.verify(eventPublisher).publishDeleted("ACC-42");
~~~

Nếu ứng dụng gọi publisher trước repository, phép kiểm tra theo thứ tự mong đợi sẽ thất bại. **Đây là lúc InOrder giải quyết một thiếu sót thật của verify thông thường.**

## 4. Mã ứng dụng: kiểm tra quyền, xóa rồi công bố sự kiện

Giả sử API nghiệp vụ là `AccountDeletionService.deleteAccount(actorId, accountId)`. Hợp đồng của ví dụ:

1. ID người thao tác và tài khoản không được null/rỗng.
2. Hỏi `AccessPolicy` trước khi tạo bất kỳ tác dụng phụ nào.
3. Nếu bị cấm, ném `DeletionForbiddenException` và **không** gọi repository hoặc publisher.
4. Nếu được phép, yêu cầu `AccountRepository.deleteById(accountId)`.
5. Chỉ sau khi `deleteById` hoàn tất **không ném exception**, yêu cầu `DeletionEventPublisher.publishDeleted(accountId)`.

Các kiểu dưới đây có thể đặt trong package `example.account`. Ta dùng các interface đơn giản để quan sát ranh giới nghiệp vụ.

~~~java
package example.account;

interface AccessPolicy {
    boolean mayDelete(String actorId, String accountId);
}

interface AccountRepository {
    void deleteById(String accountId);
}

interface DeletionEventPublisher {
    void publishDeleted(String accountId);
}

final class DeletionForbiddenException extends RuntimeException {
    DeletionForbiddenException(String accountId) {
        super("Deletion forbidden: " + accountId);
    }
}

final class AccountStorageException extends RuntimeException {
    AccountStorageException(String message) {
        super(message);
    }
}
~~~

Implementation thật đang kiểm thử:

~~~java
package example.account;

final class AccountDeletionService {
    private final AccessPolicy access;
    private final AccountRepository accounts;
    private final DeletionEventPublisher events;

    AccountDeletionService(
        AccessPolicy access,
        AccountRepository accounts,
        DeletionEventPublisher events
    ) {
        this.access = access;
        this.accounts = accounts;
        this.events = events;
    }

    void deleteAccount(String actorId, String accountId) {
        if (actorId == null || actorId.isBlank()
                || accountId == null || accountId.isBlank()) {
            throw new IllegalArgumentException(
                "Actor and account are required"
            );
        }

        if (!access.mayDelete(actorId, accountId)) {
            throw new DeletionForbiddenException(accountId);
        }

        accounts.deleteById(accountId);
        events.publishDeleted(accountId);
    }
}
~~~

### Sơ đồ tương tác thuộc hợp đồng

~~~mermaid
sequenceDiagram
    participant T as JUnit test
    participant S as AccountDeletionService thật
    participant A as AccessPolicy mock
    participant R as AccountRepository mock
    participant E as DeletionEventPublisher mock
    T->>A: stub mayDelete(actor, account) = true
    T->>S: deleteAccount(actor, account)
    S->>A: mayDelete(actor, account)
    A-->>S: true
    S->>R: deleteById(account)
    R-->>S: Hoàn tất không lỗi
    S->>E: publishDeleted(account)
    S-->>T: void
    T->>T: InOrder.verify(A), verify(R), verify(E)
~~~

**Lưu ý quan trọng:** ở unit test này, `deleteById` là phương thức `void` trên **mock**, nên việc nó trả về bình thường chỉ nói rằng invocation không bị stub để ném lỗi. Nó **không chứng minh database thật đã xóa/commit**. Tương tự, `publishDeleted` được gọi trên mock không chứng minh broker nhận sự kiện. Để bảo vệ cam kết ở ranh giới thật (nhất là giao dịch và outbox), cần integration test.

## 5. Unit test đầu tiên dùng InOrder qua ba mock

Ta dùng `@ExtendWith(MockitoExtension.class)`, tạo ba mock và khởi tạo **dịch vụ thật**. Đặt test trong `src/test/java/example/account/AccountDeletionServiceTest.java`:

~~~java
package example.account;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.InOrder;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class AccountDeletionServiceTest {
    @Mock
    AccessPolicy access;

    @Mock
    AccountRepository accounts;

    @Mock
    DeletionEventPublisher events;

    private AccountDeletionService service;

    @BeforeEach
    void setUp() {
        service = new AccountDeletionService(
            access, accounts, events
        );
    }

    @Test
    void checksPermissionBeforeDeletingAndPublishing() {
        when(access.mayDelete("operator", "ACC-42"))
            .thenReturn(true);

        // Act: chạy code thật, không phải gọi mock thủ công.
        service.deleteAccount("operator", "ACC-42");

        // Assert/Verify: ba cột mốc đúng thứ tự nghiệp vụ.
        InOrder sequence = inOrder(access, accounts, events);

        sequence.verify(access)
            .mayDelete("operator", "ACC-42");
        sequence.verify(accounts)
            .deleteById("ACC-42");
        sequence.verify(events)
            .publishDeleted("ACC-42");
    }
}
~~~

Cách đọc:

- `when(access.mayDelete(...)).thenReturn(true)` là **stubbing**: quyết định nhánh được phép cho test.
- `service.deleteAccount(...)` là bước **Act**, nơi code thật gọi ba mock.
- `inOrder(access, accounts, events)` tạo một đối tượng xác minh **theo thời gian lời gọi** trên các mock chỉ định. **Thứ tự liệt kê mock trong `inOrder(...)` không phải chính thứ tự kỳ vọng**; các lời gọi `sequence.verify(...)` sau đó mới quy định thứ tự kiểm tra.
- `sequence.verify(access)...` xác minh lời gọi kiểm tra quyền trước.
- `sequence.verify(accounts)...` xác minh yêu cầu xóa sau khi kiểm tra quyền.
- `sequence.verify(events)...` xác minh yêu cầu công bố sự kiện sau xóa.

**Một kỹ thuật bảo trì:** đặt tên test theo hợp đồng `checksPermissionBeforeDeletingAndPublishing` thay vì `callsFirstMethodSecondMethodThirdMethod`. Tên thứ nhất giải thích được vì sao cần InOrder.

### Vì sao test trên kiểm chứng đủ nhưng không quá nhiều?

Nó chỉ kiểm tra **ba ranh giới có ý nghĩa nghiệp vụ**. Nếu sau này service dùng thêm một value object, gọi hàm chuẩn hóa ID hoặc thu thập metric ở giữa, test không nên bắt buộc cập nhật thứ tự helper vì hợp đồng chưa thay đổi.

Nếu hệ thống có quy tắc độc lập như "không được xóa hai lần", cần bổ sung phép kiểm tra số lần riêng; `InOrder` không tự đảm bảo không còn lời gọi ngoài các lời gọi được chọn.

## 6. Đảo thứ tự để thấy InOrder thực sự bắt lỗi gì

Thử hình dung implementation bị sửa nhầm:

~~~java
// Lỗi minh họa: công bố sự kiện trước khi yêu cầu xóa.
events.publishDeleted(accountId);
accounts.deleteById(accountId);
~~~

Khi đó:

~~~java
verify(accounts).deleteById("ACC-42");
verify(events).publishDeleted("ACC-42");
~~~

vẫn có thể **pass** vì cả hai lời gọi đều tồn tại.

Nhưng đoạn test:

~~~java
InOrder order = inOrder(accounts, events);
order.verify(accounts).deleteById("ACC-42");
order.verify(events).publishDeleted("ACC-42");
~~~

sẽ **fail** nếu sự kiện đã được gửi trước yêu cầu xóa. Đó là thay đổi sai về thứ tự mà test cần phát hiện.

Một lỗi khác nghiêm trọng hơn:

~~~java
// Lỗi minh họa: xóa trước, kiểm tra quyền sau.
accounts.deleteById(accountId);
if (!access.mayDelete(actorId, accountId)) {
    throw new DeletionForbiddenException(accountId);
}
events.publishDeleted(accountId);
~~~

Nếu actor được phép, một test chỉ verify rằng ba phương thức đều được gọi có thể xanh. InOrder bắt việc `deleteById` xảy ra trước `mayDelete`. Nhưng để bảo vệ **hành vi khi bị từ chối**, còn cần một test riêng ở mục tiếp theo; một test chỉ chạy nhánh được phép không tự chứng minh nhánh từ chối an toàn.

## 7. Nhánh từ chối: đôi khi "không được gọi" quan trọng hơn thứ tự

Với người thao tác không có quyền, dịch vụ phải ném ngoại lệ và **không** xóa hoặc công bố sự kiện:

~~~java
@Test
void deniedActorCannotDeleteOrPublish() {
    when(access.mayDelete("visitor", "ACC-42"))
        .thenReturn(false);

    DeletionForbiddenException thrown = assertThrows(
        DeletionForbiddenException.class,
        () -> service.deleteAccount("visitor", "ACC-42")
    );

    assertEquals(
        "Deletion forbidden: ACC-42", thrown.getMessage()
    );
    verify(access).mayDelete("visitor", "ACC-42");
    verifyNoInteractions(accounts, events);
}
~~~

**Vì sao không cần InOrder ở đây?** Chỉ có một tương tác được phép (`AccessPolicy`), còn repository và publisher **không được gọi lần nào**. `verifyNoInteractions(accounts, events)` diễn đạt chính xác yêu cầu này. Viết `InOrder` cho ba mock trong test bị từ chối không cung cấp thêm thông tin hữu ích bằng việc cấm tác dụng phụ.

**Đừng dựa ngầm vào giá trị `false` mặc định của mock.** Trong bài, `thenReturn(false)` cho thấy test đang chủ động dựng một trường hợp *bị từ chối* chứ không phải vô tình quên stub.

Nếu một cộng tác viên có cả lời gọi được phép và hành động bị cấm, chọn `never()` với matcher đủ rộng để cấm **đúng hành động nguy hiểm**. `verifyNoInteractions(mock)` chỉ phù hợp khi mock đó tuyệt đối không được nhận bất kỳ lời gọi nào.

## 8. Nhánh lỗi repository: không được công bố sự kiện

Giả sử quyền đã được cấp, nhưng repository báo lỗi trong lúc xóa. Ta muốn biết publisher **không được gọi sau một lần xóa thất bại**.

Vì `AccountRepository.deleteById(...)` trả `void`, dùng `doThrow(...)`:

~~~java
@Test
void storageFailureDoesNotPublishDeletionEvent() {
    when(access.mayDelete("operator", "ACC-42"))
        .thenReturn(true);

    doThrow(new AccountStorageException("database unavailable"))
        .when(accounts).deleteById("ACC-42");

    AccountStorageException thrown = assertThrows(
        AccountStorageException.class,
        () -> service.deleteAccount("operator", "ACC-42")
    );

    assertEquals("database unavailable", thrown.getMessage());

    InOrder order = inOrder(access, accounts);
    order.verify(access)
        .mayDelete("operator", "ACC-42");
    order.verify(accounts)
        .deleteById("ACC-42");

    verifyNoInteractions(events);
}
~~~

Ở đây:

- `doThrow(...).when(accounts).deleteById(...)` mô phỏng lỗi từ phương thức `void`. Không dùng `when(accounts.deleteById(...))` vì lời gọi void không có giá trị để truyền vào `when`.
- Khi service gọi `deleteById(...)`, Mockito ghi nhận lời gọi rồi ném exception; vì vậy vẫn có thể verify lời gọi đó.
- `assertThrows(...)` cho thấy exception được truyền tới caller theo hợp đồng ví dụ.
- `verifyNoInteractions(events)` trực tiếp bảo vệ quy tắc: **không phát `AccountDeleted` nếu yêu cầu xóa báo lỗi**.

**Nhớ phân biệt:** mock trả về không lỗi không đảm bảo database đã commit, và một exception không chứng minh database thật hoàn toàn không thay đổi. Các trường hợp lỗi sau commit hoặc tính nguyên tử giữa database và message broker phải được kiểm thử ở mức tích hợp/thiết kế giao dịch.

## 9. Đầu vào không hợp lệ: mọi phụ thuộc đều không được gọi

Một tiền đề quan trọng hơn thứ tự là **không thực hiện tác dụng phụ khi đầu vào chưa hợp lệ**:

~~~java
@Test
void rejectsInvalidIdentifiersBeforeAnyDependencyCall() {
    assertThrows(
        IllegalArgumentException.class,
        () -> service.deleteAccount(" ", "ACC-42")
    );

    verifyNoInteractions(access, accounts, events);
}
~~~

Trong trường hợp này, không cần stub bất kỳ mock nào, vì code phải dừng trước khi gọi `AccessPolicy`. Nếu stub `mayDelete` nhưng không dùng, MockitoExtension trong strict stubbing có thể báo setup thừa.

Test này nên có cùng với test kiểm tra thứ tự thành công. Một test duy nhất với `InOrder` trên nhánh hợp lệ **không thay thế** các test bảo vệ ranh giới lỗi.

## 10. InOrder là kiểm tra thứ tự tương đối, không phải bản ghi toàn bộ

Mockito được thiết kế để `InOrder` cho phép xác minh **một số lời gọi đáng quan tâm**, không bắt bạn phải verify từng tương tác.

Giả sử một đối tượng có các phương thức:

~~~java
interface Reporter {
    void debug();
    void markStarted();
    void markCompleted();
}
~~~

Một lịch sử tương tác:

~~~java
Reporter reporter = mock(Reporter.class);

reporter.debug();         // Có thể chỉ là telemetry
reporter.markStarted();   // Cột mốc hợp đồng
reporter.markCompleted(); // Cột mốc hợp đồng

InOrder order = inOrder(reporter);
order.verify(reporter).markStarted();
order.verify(reporter).markCompleted();
~~~

Đoạn này **pass**, dù `debug()` xảy ra trước `markStarted()`. Vì `debug` không thuộc quan hệ thứ tự mà test cần bảo vệ, ta không nhất thiết phải verify nó.

**Nhưng chú ý:** `InOrder` không phải một phép chứng minh rằng **không có lời gọi khác** hay **tất cả lời gọi đều xảy ra đúng một lần**. Nếu hệ thống thật sự cấm một hành động nào đó, bổ sung một kiểm tra rõ ràng cho hành động ấy. Không dùng `InOrder` thay cho `verifyNoInteractions` hoặc assertion trạng thái.

### Một hay nhiều mock?

- `inOrder(oneMock)`: có ích khi **hai thao tác khác nhau trên cùng cộng tác viên** phải theo trình tự, chẳng hạn `begin() → commit()`.
- `inOrder(firstMock, secondMock)`: có ích khi **thứ tự qua ranh giới khác nhau** mới là hợp đồng, ví dụ repository xóa rồi event publisher công bố.
- `inOrder(access, accounts, events)`: chỉ nên bao gồm các cộng tác viên có cột mốc thuộc hợp đồng.

Không cần đưa mọi mock trong test vào `inOrder(...)`. Nếu một mock chỉ dùng để lấy cấu hình hoặc ghi telemetry và thứ tự của nó không liên quan, thường có thể bỏ khỏi kiểm tra thứ tự.

## 11. InOrder.verifyNoMoreInteractions khác verifyNoMoreInteractions thế nào?

Hai API dễ nhầm:

- `Mockito.verifyNoMoreInteractions(mock)`: kiểm tra **không còn lời gọi nào trên mock chưa được verify** (theo phạm vi các mock truyền vào).
- `InOrder.verifyNoMoreInteractions()`: kiểm tra **không có lời gọi chưa được verify ở phía sau vị trí xác minh cuối cùng** trong chuỗi thứ tự; nó **không nhất thiết phát hiện lời gọi đứng trước các lời gọi đã verify**.

Ví dụ minh họa:

~~~java
Reporter reporter = mock(Reporter.class);

reporter.debug();         // Lời gọi 1
reporter.markStarted();   // Lời gọi 2
reporter.markCompleted(); // Lời gọi 3

InOrder order = inOrder(reporter);
order.verify(reporter).markStarted();
order.verify(reporter).markCompleted();

// Có thể pass: không còn lời gọi sau markCompleted().
order.verifyNoMoreInteractions();

// Nhưng kiểm tra không còn tương tác chưa verify trên cả mock
// sẽ fail vì debug() chưa được verify:
// Mockito.verifyNoMoreInteractions(reporter);
~~~

Sự khác biệt này được Mockito mô tả ngay trong [Javadoc `InOrder.verifyNoMoreInteractions()`](https://javadoc.io/static/org.mockito/mockito-core/5.24.0/org.mockito/org/mockito/InOrder.html).

**Không nên thêm cả hai chỉ để "chắc chắn".** Những phép kiểm tra "không còn tương tác" chỉ hữu ích khi **số lượng và phạm vi các tương tác bổ sung** thực sự bị cấm bởi hợp đồng. Nếu thêm một bước logging hợp lệ khiến test fail, test có thể đang siết chặt chi tiết triển khai không cần thiết.

### Chế độ xác minh số lần

`order.verify(mock).method()` mặc định kiểm tra một lần theo chế độ verify hiện tại. Khi có một yêu cầu rõ ràng về số lượt, có thể dùng:

~~~java
InOrder order = inOrder(reporter);
order.verify(reporter, times(1)).markStarted();
order.verify(reporter, times(1)).markCompleted();
~~~

Tuy nhiên, `times(1)` trong chuỗi thứ tự không tự thay thế ràng buộc "tổng số lần gọi của phương thức trong toàn lịch sử" nếu có những lời gọi nằm ngoài phần đã xác minh. Nếu mỗi thao tác xóa phải chỉ xảy ra một lần, hãy kết hợp kiểm tra số lần/phạm vi phù hợp, thay vì đoán mọi lần gọi bổ sung đã được InOrder phát hiện.

## 12. Bài học phản ví dụ: các phép đọc độc lập không cần khóa thứ tự

Xét một dịch vụ tính giá bán từ hai nguồn thông tin:

- `TaxRateClient` cung cấp mức thuế.
- `DeliveryPriceClient` cung cấp phí vận chuyển.

Giả sử hai phép đọc **độc lập**: không phép nào thay đổi trạng thái, không có yêu cầu truy vấn nguồn A trước B.

~~~java
interface TaxRateClient {
    long taxCents(String region);
}

interface DeliveryPriceClient {
    long deliveryCents(String postalCode);
}

final class TotalCalculator {
    private final TaxRateClient tax;
    private final DeliveryPriceClient delivery;

    TotalCalculator(TaxRateClient tax, DeliveryPriceClient delivery) {
        this.tax = tax;
        this.delivery = delivery;
    }

    long total(
        String region, String postalCode, long subtotalCents
    ) {
        long taxAmount = tax.taxCents(region);
        long shippingAmount = delivery.deliveryCents(postalCode);
        return Math.addExact(
            subtotalCents,
            Math.addExact(taxAmount, shippingAmount)
        );
    }
}
~~~

Test phù hợp:

~~~java
@Test
void computesTotalFromTwoIndependentSources() {
    TaxRateClient tax = mock(TaxRateClient.class);
    DeliveryPriceClient delivery =
        mock(DeliveryPriceClient.class);

    when(tax.taxCents("VN")).thenReturn(1_000L);
    when(delivery.deliveryCents("700000"))
        .thenReturn(2_000L);

    TotalCalculator calculator =
        new TotalCalculator(tax, delivery);

    long total = calculator.total("VN", "700000", 10_000L);

    assertEquals(13_000L, total);
}
~~~

Nếu implementation đổi thành gọi phí giao hàng **trước khi** lấy thuế, kết quả vẫn là 13.000 cent; từ góc nhìn hợp đồng đã mô tả, hành vi không đổi. Vì vậy, test **không cần**:

~~~java
// Không nên khóa thứ tự nếu không có ràng buộc nghiệp vụ:
InOrder order = inOrder(tax, delivery);
order.verify(tax).taxCents("VN");
order.verify(delivery).deliveryCents("700000");
~~~

Nếu từng cổng phải được gọi đúng một lần vì giới hạn phí dịch vụ/caching, có thể kiểm tra **số lần** với `verify(...)` mà không ràng buộc **thứ tự**. Hai yêu cầu này khác nhau.

Các ví dụ `TotalCalculator` trong mục này là minh họa độc lập, không đặt trực tiếp các phương thức vào `AccountDeletionServiceTest` nếu chưa tạo các kiểu/import tương ứng.

## 13. "Cần sắp xếp" khác với "cần kiểm tra InOrder"

Không phải mọi yêu cầu có chữ "trước" hay "sau" đều nên test bằng thứ tự tương tác.

### Thứ tự dữ liệu

Ví dụ "sản phẩm phải sắp xếp theo giá tăng dần" là yêu cầu về **thứ tự các phần tử trong kết quả**. Nếu dịch vụ trả một `List<Product>` đã sắp xếp, hãy assert danh sách kết quả:

~~~java
assertEquals(expectedSortedProducts, actualProducts);
~~~

Không cần dùng `InOrder` để verify dịch vụ đã gọi `sort()` trước `map()`. Người dùng quan tâm danh sách cuối, không quan tâm thuật toán nội bộ thực hiện qua những helper nào.

### Thứ tự giữa tác dụng phụ bên ngoài

Ví dụ "không gửi thông báo xóa khi yêu cầu xóa chưa hoàn tất" là yêu cầu về **thứ tự lời gọi qua các cổng có side effect**. Đây là trường hợp `InOrder` có ý nghĩa trong unit test. Nhưng nếu cần đảm bảo thông báo chỉ xuất hiện sau **commit** thành công trong database, `InOrder` chỉ là một phần nhỏ của hệ thống kiểm thử; cần test tích hợp và thiết kế phù hợp.

### Thứ tự giao thức hoặc giao dịch

Nếu một adapter phải gọi `begin → write → commit` trên một interface giao thức, InOrder có thể kiểm chứng chuỗi API. Nhưng test nên ở lớp chịu trách nhiệm **điều phối giao thức**, thay vì lan việc verify đó sang mọi service chỉ tình cờ sử dụng adapter.

## 14. Những giới hạn của InOrder cần biết

### 14.1. Một InOrder không chứng minh transaction hay commit thật

~~~java
sequence.verify(accounts).deleteById("ACC-42");
sequence.verify(events).publishDeleted("ACC-42");
~~~

Chỉ nói rằng mock repository nhận lệnh `deleteById` **trước** mock publisher nhận lệnh `publishDeleted`. Nó không cho biết:

- Database đã commit chưa hoặc transaction có rollback không.
- Event đã tới message broker hay consumer chưa.
- Cơ chế outbox có ghi message nguyên tử với bản ghi dữ liệu hay không.
- Một lần chạy khác có thể gặp race condition không.

Hệ thống thật nên cân nhắc transaction/outbox hoặc cơ chế nhất quán phù hợp, cộng với integration test. Đừng xem thứ tự gọi hai mock là bằng chứng về tính nguyên tử của hai hệ thống phân tán.

### 14.2. Gọi bất đồng bộ làm kiểm tra thứ tự phức tạp hơn

Nếu service fire-and-forget một event trong thread riêng, `verify` chạy ngay sau phương thức service có thể đến quá sớm. Dù InOrder có thể ghi nhận thứ tự invocation đã xảy ra, nó không tự bảo đảm các tác vụ bất đồng bộ **đã hoàn tất**.

Khi API có thể trả `CompletionStage` hoặc `CompletableFuture`, test nên chờ completion một cách có kiểm soát trước khi verify. Với hệ thống event thực, hợp đồng có thể chỉ hứa thứ tự gửi yêu cầu, không hứa thứ tự consumer nhận/hoàn tất. Cần xác định **mốc thời gian** nào là điều nghiệp vụ yêu cầu.

Tránh `Thread.sleep(...)` tùy ý để test "may mắn" chạy qua; độ trễ máy CI có thể khác máy phát triển.

### 14.3. Bổ sung helper hợp lệ không nên làm test đỏ

Nếu thêm một lời gọi `metrics.record("deletion_attempt")` trước hoặc giữa các bước, một test chỉ kiểm tra ba cột mốc quan trọng vẫn nên pass. Khi một bước telemetry được thêm hợp lệ, đó không phải lý do bắt buộc thay đổi test nghiệp vụ.

Điều tương tự áp dụng với `logger.debug(...)`, getter, mapper hoặc formatter bên trong code. Những thứ này không tự động trở thành một phần của hợp đồng chỉ vì `InOrder` có thể quan sát một số trong đó.

### 14.4. Chọn mock và instance cho đúng

`InOrder` chỉ thấy tương tác trên **đúng mock được truyền vào**. Nếu bạn verify mock `accounts` nhưng service được tạo bằng một instance repository khác, test có thể báo "wanted but not invoked". Kiểm tra constructor injection, `@Mock`/`@InjectMocks` và ranh giới test.

Trong bài, ta cố ý tạo `AccountDeletionService` trực tiếp để thấy ba mock nào được sử dụng; không cần `spy` hoặc mock chính lớp dịch vụ.

## 15. Lỗi thường gặp khi kiểm tra thứ tự

| Triệu chứng | Nguyên nhân thường gặp | Hướng xử lý |
| --- | --- | --- |
| Hai `verify` riêng lẻ pass dù quy trình đảo thứ tự | Verify thông thường không kiểm tra chronological order | Dùng `InOrder` cho hai ranh giới mà thứ tự thuộc hợp đồng |
| `InOrder` fail sau khi đảo hai phép đọc độc lập | Test khóa chi tiết triển khai | Bỏ InOrder, assert kết quả/số lần gọi khi cần |
| Test xóa bị từ chối vẫn có event | Chỉ assert exception, không cấm side effect | Thêm `verifyNoInteractions(events)` hoặc verification âm phù hợp |
| Test fail khi thêm logging hợp lệ | `verifyNoMoreInteractions` quá rộng | Chỉ kiểm tra cột mốc và tương tác bị cấm |
| Verify thứ tự cả chục helper | Không phân biệt hợp đồng với implementation | Giữ các ranh giới quan trọng: quyền, xóa, event |
| Thứ tự mock trong `inOrder(a, b)` bị hiểu nhầm là kỳ vọng | Thứ tự tham số chỉ chọn mock tham gia | Kỳ vọng nằm ở thứ tự `order.verify(...)` |
| `order.verifyNoMoreInteractions()` pass dù có lời gọi sớm chưa verify | Chỉ kiểm tra không còn lời gọi sau vị trí verify cuối | Dùng API đúng mục tiêu; đừng xem hai chế độ là tương đương |
| `Wanted but not invoked` | Sai mock hoặc sai tham số | Kiểm tra object inject và đối số thực |
| Test async đôi khi xanh, đôi khi đỏ | Verify trước khi task hoàn tất hoặc thứ tự không xác định | Chờ completion/giao thức đồng bộ, kiểm tra đúng mốc cần bảo vệ |
| InOrder pass nhưng event không xuất hiện trên broker | Mock chỉ ghi nhận lời gọi local | Integration test adapter, outbox, transaction và broker |
| Không phát hiện lần gọi delete thứ hai | Chỉ kiểm tra một lời gọi khớp trong chuỗi | Bổ sung ràng buộc số lần/tương tác thừa có ý nghĩa nghiệp vụ |

Hãy đọc thông báo Mockito cùng ba câu hỏi: **đúng instance mock chưa, đúng tham số chưa và thứ tự mong đợi có thực sự là cam kết của hệ thống không?** Không nên sửa bằng cách đảo thứ tự các dòng `order.verify(...)` chỉ để test xanh, nếu code đã vi phạm quy trình.

## 16. Quy trình thiết kế test thứ tự vừa đủ

Một quy trình thực hành ngắn giúp tránh khóa thứ tự không cần thiết:

1. **Ghi yêu cầu:** "Chỉ khi có quyền mới được xóa; chỉ sau khi xóa không lỗi mới được phát event."
2. **Liệt kê ranh giới có side effect:** `AccessPolicy`, `AccountRepository` và `DeletionEventPublisher`.
3. **Chọn những quan hệ thứ tự phải bảo vệ:** `mayDelete → deleteById → publishDeleted`.
4. **Stub tối thiểu điều kiện nhánh:** `mayDelete(...)=true` cho luồng được phép; không cần stub hai phương thức void mặc định.
5. **Act đúng một lần:** gọi `service.deleteAccount(...)`.
6. **Verify thứ tự có ý nghĩa:** `InOrder` cho các cột mốc.
7. **Thêm test nhánh âm:** khi bị cấm hoặc xóa lỗi, publisher/repository không được gọi theo hợp đồng.
8. **Không khóa thứ tự phụ:** logging, metric, getter và phép đọc độc lập.
9. **Đánh giá giới hạn:** nếu yêu cầu thực sự nói tới commit, transaction hoặc consumer, có integration test tương ứng.

### Ma trận lựa chọn công cụ

| Rủi ro cần bảo vệ | Kiểm tra được khuyến nghị |
| --- | --- |
| Xóa trước khi kiểm tra quyền | `InOrder(access, accounts)` |
| Event trước khi yêu cầu xóa | `InOrder(accounts, events)` |
| Không có quyền nhưng vẫn xóa | `verifyNoInteractions(accounts, events)` |
| Xóa ném lỗi nhưng vẫn phát sự kiện | `assertThrows` + `verifyNoInteractions(events)` |
| Gọi repository hai lần gây tác dụng phụ lặp | `verify(accounts, times(1))` với tham số phù hợp và kiểm tra tương tác dư cần thiết |
| Tổng tiền/danh sách đầu ra sai | Assertion trạng thái/kết quả, không phải InOrder |
| Ghi dữ liệu chưa commit mà đã có event trên broker | Integration/transaction/outbox test; unit test InOrder không đủ |

## 17. Bài tập thực hành

**Bài A — nhận diện hợp đồng:** Trong các cặp hành động "kiểm tra quyền/xóa", "lấy thuế/lấy phí vận chuyển", "lưu đơn/phát sự kiện", "đọc hai cấu hình độc lập", hãy chọn cặp nào có thứ tự bắt buộc theo yêu cầu giả định. Giải thích hậu quả nếu đảo thứ tự.

**Bài B — InOrder cơ bản:** Với `AccountDeletionService`, tạo ba mock rồi stub `mayDelete("operator", "ACC-42")` trả `true`. Viết test kiểm tra quyền trước, xóa sau, phát event cuối cùng.

**Bài C — đổi code có lỗi:** Trong service, đảo `deleteById` và `publishDeleted`. Dự đoán kết quả của hai phép `verify` riêng lẻ và kết quả của `InOrder.verify`. Giải thích vì sao một cách bỏ sót lỗi nghiệp vụ.

**Bài D — nhánh bị từ chối:** `AccessPolicy` trả `false`. Viết test `assertThrows(DeletionForbiddenException.class, ...)` và kiểm tra repository/publisher không được gọi. Có cần `InOrder` cho nhánh này không?

**Bài E — repository lỗi:** Dùng `doThrow` khiến `accounts.deleteById("ACC-42")` ném `AccountStorageException`. Viết test kiểm tra publisher không được gọi. Vì sao một thao tác void đã ném lỗi vẫn có thể `verify`?

**Bài F — InOrder.verifyNoMoreInteractions:** Cho một mock `Reporter` nhận `debug → markStarted → markCompleted`. Xác minh chỉ `markStarted` và `markCompleted` bằng InOrder. `order.verifyNoMoreInteractions()` và `Mockito.verifyNoMoreInteractions(reporter)` có cùng kết quả không? Vì sao?

**Bài G — test dễ vỡ:** Một nhóm muốn kiểm tra `normalizeId → readConfig → mayDelete → mapDto → deleteById → metrics → publishDeleted` bằng InOrder. Hãy chọn **ít nhất ba cột mốc** thực sự thuộc hợp đồng và bỏ những ràng buộc chi tiết triển khai không cần thiết.

**Bài H — bất đồng bộ:** `publishDeleted` được lên lịch qua queue async. `deleteAccount` trả về trước khi worker gọi publisher. Cần bổ sung điều gì trong API/test để một verify thứ tự không phụ thuộc tốc độ máy chạy? Mức test nào kiểm tra event đã được broker nhận?

**Bài I — thứ tự và idempotency:** Một lần xóa vô tình gọi `deleteById` hai lần nhưng chỉ publish event một lần. Một test InOrder xác minh ba cột mốc có thể bắt chắc lỗi xóa lặp không? Đề xuất phép kiểm tra bổ sung theo hợp đồng.

### Đáp án định hướng

| Bài | Nội dung cần có |
| --- | --- |
| A | Kiểm tra quyền trước xóa và xóa/lưu trước event là thứ tự nghiệp vụ; hai phép đọc độc lập thường không |
| B | `InOrder order = inOrder(access, accounts, events)` rồi `order.verify(...)` theo ba cột mốc |
| C | Verify riêng lẻ có thể pass; InOrder bắt event diễn ra trước xóa |
| D | `assertThrows` + `verifyNoInteractions(accounts, events)`, không cần InOrder nếu chỉ một tương tác được phép |
| E | `doThrow(...).when(accounts).deleteById(...)`, verify được vì lời gọi vẫn được Mockito ghi nhận |
| F | InOrder có thể pass vì không còn lời gọi sau `markCompleted`; kiểm tra toàn bộ mock fail do `debug` chưa verify |
| G | Cột mốc cốt lõi: `mayDelete → deleteById → publishDeleted`; helper/metric không tự động là hợp đồng |
| H | Chờ `CompletionStage`/tín hiệu hoàn tất có kiểm soát; adapter/broker thật cần integration test |
| I | Không mặc định; bổ sung kiểm tra số lần hoặc tương tác bổ sung và các test idempotency ở ranh giới thực |

## 18. Checklist trước khi thêm InOrder vào test

- [ ] Tôi đã giải thích được **hậu quả nghiệp vụ** nếu đảo thứ tự hai lời gọi.
- [ ] Các lời gọi cần verify thuộc ranh giới có ý nghĩa: bảo mật, tác dụng phụ hoặc giao thức.
- [ ] Tôi biết `verify` thông thường **không** kiểm tra thứ tự lời gọi.
- [ ] Tôi tạo `InOrder` cho đúng các mock có liên quan, không đưa mọi helper vào cho đủ.
- [ ] Tôi hiểu thứ tự trong danh sách `inOrder(a, b)` **không tự đặt thứ tự kỳ vọng**.
- [ ] Tôi chỉ `verify` các cột mốc cần thiết, tránh ép test khớp mọi bước nội bộ.
- [ ] Nhánh bị cấm có kiểm tra **không xảy ra tác dụng phụ** thay vì chỉ kiểm tra exception.
- [ ] Nếu lời gọi xóa/bên ngoài ném lỗi, tôi kiểm tra hành động phía sau không được kích hoạt.
- [ ] Tôi không nhầm `InOrder.verifyNoMoreInteractions` với kiểm tra mọi tương tác chưa verify.
- [ ] Nếu số lần gọi có rủi ro (xóa/thu tiền lặp), tôi đã kiểm tra **số lần** theo hợp đồng.
- [ ] Tôi không xem `InOrder` là bằng chứng transaction commit, rollback hoặc broker delivery.
- [ ] Với xử lý bất đồng bộ, test đồng bộ hóa ở mốc hoàn tất phù hợp.
- [ ] Một refactor thay đổi helper nhưng giữ đúng cột mốc nghiệp vụ sẽ không làm test hỏng.
- [ ] Test có assertion đầu ra/trạng thái khi đó mới là hành vi người dùng quan tâm.

### Tài liệu tham khảo

- [Mockito Javadoc — `InOrder` và `verifyNoMoreInteractions()`](https://javadoc.io/static/org.mockito/mockito-core/5.24.0/org.mockito/org/mockito/InOrder.html)
- [Mockito Javadoc — `inOrder(...)`, `verify(...)` và verification modes](https://javadoc.io/static/org.mockito/mockito-core/5.22.0/org.mockito/org/mockito/Mockito.html)
- [Mockito — tổng quan stubbing và verification](https://site.mockito.org/)
- [JUnit Jupiter User Guide — exceptions, assertions và test lifecycle](https://docs.junit.org/current/user-guide/)

---

**Ghi nhớ:** Chỉ dùng `InOrder` khi **thứ tự tương tác là một điều kiện đúng/sai của hợp đồng**: kiểm tra quyền trước khi tạo tác dụng phụ, hoàn thành bước bắt buộc trước khi gửi tín hiệu tiếp theo, hoặc tuân thủ một giao thức. Chọn ít cột mốc có ý nghĩa, kết hợp `verifyNoInteractions` ở nhánh lỗi, và đừng khóa thứ tự các helper/truy vấn độc lập. Unit test với Mockito xác minh **thứ tự lời gọi trên mock**, không chứng minh commit hay giao nhận thật của hệ thống bên ngoài.
