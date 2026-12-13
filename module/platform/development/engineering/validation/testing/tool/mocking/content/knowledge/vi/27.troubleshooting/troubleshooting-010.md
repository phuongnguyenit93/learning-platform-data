# NullPointerException do phụ thuộc chưa tiêm hoặc hành vi chưa khai báo

`NullPointerException` (NPE) là một lỗi phổ biến trong unit test Java với Mockito, nhưng **không phải NPE nào cũng có cùng nguyên nhân**. Khi một bài test đỏ ở dòng `repository.findById(...)`, lỗi có thể xuất phát từ field `repository` thực sự bằng `null` do Mockito chưa khởi tạo mock. Nhưng khi bài test đỏ ở dòng `repository.findById(...).name()`, mock `repository` có thể hoàn toàn tồn tại: chính **kết quả trả về** của method chưa stub mới là `null`.

Hai lỗi trông giống nhau nhưng cần hai cách sửa khác nhau. Ngoài ra còn có stubbing không khớp đối số, tạo nhầm instance của dependency, dùng `@InjectMocks` như một container DI đầy đủ, và spy chạy method thật trong giai đoạn thiết lập test.

Bài thuộc chương **Chẩn đoán lỗi** trong nội dung thực hành test double, Mockito và unit test Java. Mục tiêu là xác định **đối tượng nào null tại thời điểm nào**, tìm đúng lý do thay vì thêm `lenient()` hoặc `RETURNS_DEEP_STUBS` một cách máy móc, và viết test bền khi refactor.

> **Quy tắc đầu tiên:** xác định **biểu thức nào thực sự là `null`**. Không kết luận “Mockito không hoạt động” chỉ vì stack trace có `NullPointerException`. Hãy kiểm tra quá trình khởi tạo, stubbing, đối số, luồng thực thi và hợp đồng nullability.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **mock/port bằng `null`** với **giá trị do mock trả về bằng `null`**.
2. Đọc stack trace và thông báo Helpful NullPointerException của Java 17 để định vị biểu thức lỗi.
3. Khởi tạo mock đúng vòng đời JUnit Jupiter bằng `@ExtendWith(MockitoExtension.class)`.
4. Hiểu giới hạn của `@Mock`, `@InjectMocks`, `Mockito.mock(...)` và `MockitoAnnotations.openMocks(...)`.
5. Stub đúng phản hồi của method được SUT dùng, gồm DTO, `Optional` và exception.
6. Xác định stubbing không khớp vì ID khác, matcher sai hoặc SUT dùng mock instance khác.
7. Tránh NPE do gọi method thật trên `spy` khi dùng `when(spy.method())`.
8. Phân biệt lỗi xuất hiện trong **Arrange**, **Act**, **Assert**, **Verify** và khi worker async hoàn tất.
9. Không che lỗi bằng deep stubs, `RETURNS_SMART_NULLS`, null check bừa bãi hay nới lỏng strict stubbing.
10. Viết test minh chứng cách sửa, kiểm tra kết quả nghiệp vụ và interaction vừa đủ.

## 2. Một NPE có thể xuất hiện ở bốn tầng khác nhau

| Vị trí null | Biểu thức điển hình | Nguyên nhân | Câu hỏi chẩn đoán |
| --- | --- | --- | --- |
| **SUT hoặc dependency field** | `service.approve(...)`, `users.get(...)` | Chưa tạo SUT/mock, inject thiếu dependency | Field này có được khởi tạo trước Act không? |
| **Kết quả của mock** | `users.get(id).id()` | Mock tồn tại nhưng method chưa stub, mặc định trả `null` | `users.get(id)` trả gì với đúng ID này? |
| **Mắt xích của chain** | `client.session().plans().price()` | Method trung gian trả `null` | Đã stub từng mắt xích hoặc tách port chưa? |
| **Hành vi thật/side effect** | `when(spy.load())` | Spy gọi method thật lúc Arrange, state chưa sẵn sàng | Stack trace nằm ở setup hay lúc gọi SUT? |

Một trường hợp thứ năm thường bị lẫn là **dữ liệu hợp lệ về kiểu nhưng thiếu trường bắt buộc**, chẳng hạn `new UserRecord("U-7", null)`. Đây không phải “Mockito trả `null`” ở cấp mock, mà là dữ liệu đầu vào cho logic nghiệp vụ không hợp lệ. Nó cần một hợp đồng validation và test riêng.

### NPE không phải lúc nào cũng là kết quả cuối của bug

Nếu test bật strict stubbing của `MockitoExtension` và gọi method với đối số khác stubbing đã ghi, Mockito có thể báo `PotentialStubbingProblem` **trước khi** code dereference `null`. Nếu stub không được dùng, lỗi `UnnecessaryStubbingException` có thể được báo khi test kết thúc. Cả hai là tín hiệu hữu ích để tìm lỗi gốc, không nên tự động tắt strictness.

## 3. Hình dung vòng đời của một unit test Mockito

```mermaid
flowchart TD
    A["JUnit Jupiter tạo test instance"] --> B{"MockitoExtension được đăng ký?"}
    B -- "Có" --> C["@Mock được khởi tạo trước @BeforeEach"]
    B -- "Không" --> D["Field @Mock có thể vẫn null"]
    C --> E["@BeforeEach tạo SUT và inject dependency"]
    D --> E
    E --> F["Arrange: khi cần, stub đúng method/đối số"]
    F --> G["Act: gọi method THẬT của SUT"]
    G --> H{"Có NPE?"}
    H -- "Có" --> I["Xác định receiver null, return null, spy hay chain"]
    H -- "Không" --> J["Assert kết quả và verify tương tác"]
```

Lưu ý thứ tự khi dùng `MockitoExtension`: các field `@Mock` được chuẩn bị trước khi `@BeforeEach` chạy. Vì vậy tạo service trong `@BeforeEach` là phù hợp. Ngược lại, tạo service **trong field initializer** trước khi extension điền mock thường làm constructor nhận `null`.

Nếu không dùng extension và chỉ có `@Mock` trên field, Java **không tự khởi tạo object** chỉ vì có annotation. Cần `Mockito.mock(...)` hoặc một cách quản lý annotation rõ ràng.

## 4. Ví dụ xuyên suốt: duyệt hồ sơ khách hàng

Ta viết Java 17 và JUnit 5. Service thật lấy hồ sơ từ kho, hỏi cổng đánh giá điều kiện và gửi thông báo nếu được chấp thuận.

### Các kiểu nghiệp vụ

```java
record UserRecord(String id, String tier) {}

record EligibilityDecision(boolean accepted, String reason) {}

interface UserStore {
    UserRecord get(String userId);
}

interface EligibilityClient {
    EligibilityDecision evaluate(UserRecord user);
}

interface ApprovalNotice {
    void approved(String userId);
}

final class UserNotFoundException extends RuntimeException {
    UserNotFoundException(String userId) {
        super("Không tìm thấy hồ sơ: " + userId);
    }
}
```

Trong thiết kế này:

- `UserStore` là dependency có thể đọc database.
- `EligibilityClient` có thể gọi một dịch vụ đánh giá ngoài.
- `ApprovalNotice` phát một event/notification.
- SUT là class sử dụng ba dependency để **đưa ra quyết định nghiệp vụ**.

Các `record` đại diện dữ liệu, có `equals/hashCode` theo giá trị và thường **không cần mock**. Khi test, hai cổng I/O và cổng thông báo sẽ là Mockito mock; service vẫn chạy thật.

## 5. SUT dễ bị NPE: một ví dụ cần chẩn đoán

Đây là code **cố ý thiếu phòng vệ**, dùng để thấy rõ các nguồn `null`:

```java
final class FragileApprovalService {
    private final UserStore users;
    private final EligibilityClient eligibility;

    FragileApprovalService(
            UserStore users,
            EligibilityClient eligibility) {
        this.users = users;
        this.eligibility = eligibility;
    }

    boolean approve(String userId) {
        UserRecord user = users.get(userId);
        String actualId = user.id();
        if (!userId.equals(actualId)) {
            return false;
        }
        return eligibility.evaluate(user).accepted();
    }
}
```

Xét lần lượt:

1. `users == null` → NPE ngay tại `users.get(userId)`.
2. `users` là mock thật, **`users.get(userId)` trả `null`** → NPE tại `user.id()`.
3. `eligibility == null` → NPE tại `eligibility.evaluate(user)` sau khi qua bước đọc hồ sơ.
4. `eligibility` là mock thật, **`evaluate(user)` trả `null`** → NPE tại `.accepted()`.
5. `userId == null` nhưng `user` không-null → NPE tại `userId.equals(actualId)`; đó là lỗi validation input.

Nhìn vào một stack trace ở `FragileApprovalService.approve` chưa đủ để kết luận lỗi thuộc Mockito hay production. Cần biết **chính xác receiver hoặc giá trị return nào là `null`**.

### Cách viết tương đương mà báo lỗi kém rõ

```java
return eligibility.evaluate(users.get(userId)).accepted();
```

Một dòng có ba lời gọi lồng nhau làm việc debug khó hơn. Tách thành biến cục bộ `user` và `decision` không thay đổi business behavior nhưng khiến stack trace, breakpoint và log giá trị dễ đọc hơn.

## 6. Lỗi 1 — @Mock chưa được khởi tạo

Một bài test sai thường trông như sau:

```java
import org.junit.jupiter.api.Test;
import org.mockito.Mock;

class MissingMockitoSetupTest {
    @Mock UserStore users;
    @Mock EligibilityClient eligibility;

    @Test
    void thisTestFailsWithNpe() {
        // Hai field chỉ được gắn annotation; chưa có cơ chế init.
        FragileApprovalService service =
                new FragileApprovalService(users, eligibility);

        service.approve("U-7");
    }
}
```

Không có `MockitoExtension`, không có `MockitoAnnotations.openMocks(...)` và không có `mock(UserStore.class)`. Hai field vẫn có giá trị mặc định `null`. Khi `approve(...)` truy cập `users.get(...)`, NPE xuất hiện **trước cả chuyện stubbing**.

**Cách sửa ưu tiên với JUnit Jupiter:**

```java
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class WithMockitoSetupTest {
    @Mock UserStore users;
    @Mock EligibilityClient eligibility;

    @Test
    void fieldsAreMocks() {
        org.junit.jupiter.api.Assertions.assertNotNull(users);
        org.junit.jupiter.api.Assertions.assertNotNull(eligibility);
    }
}
```

Snippet này chỉ chứng minh annotation đã được quản lý. Để kiểm tra nghiệp vụ, còn cần tạo SUT thật, stub các phản hồi cần thiết, và assert kết quả.

**Chú ý:** `@ExtendWith(MockitoExtension.class)` đến từ `mockito-junit-jupiter`, không phải `org.mockito.junit.MockitoJUnitRunner` của JUnit 4. Không dùng annotation của JUnit 4 lẫn Jupiter mà không rõ engine đang chạy.

## 7. Lỗi 2 — Khởi tạo SUT quá sớm, trước khi field @Mock sẵn sàng

Ngay cả khi đã đăng ký `MockitoExtension`, code này vẫn có thể sai:

```java
@ExtendWith(MockitoExtension.class)
class EarlyConstructionTest {
    @Mock UserStore users;
    @Mock EligibilityClient eligibility;

    // Field initializer chạy khi tạo test object,
    // TRƯỚC thời điểm MockitoExtension khởi tạo @Mock.
    FragileApprovalService service =
            new FragileApprovalService(users, eligibility);
}
```

`service` đã được tạo với hai tham chiếu `null`. MockitoExtension gán mock cho các field `users`/`eligibility` **sau đó** cũng không làm object `service` tự thay đổi tham chiếu constructor đã nhận.

**Cách sửa:**

```java
@ExtendWith(MockitoExtension.class)
class CorrectConstructionOrderTest {
    @Mock UserStore users;
    @Mock EligibilityClient eligibility;

    FragileApprovalService service;

    @BeforeEach
    void setUp() {
        service = new FragileApprovalService(users, eligibility);
    }
}
```

Trong snippet cần import `org.junit.jupiter.api.BeforeEach`. `@BeforeEach` chạy **sau khi** MockitoExtension đã chuẩn bị các mock của lượt test tương ứng.

**Chẩn đoán nhanh:** đặt breakpoint trong constructor SUT và quan sát các tham số. Nếu `@Mock` ở field nhìn thấy non-null trong test method nhưng dependency được lưu trong SUT vẫn là `null`, hãy kiểm tra **thời điểm tạo SUT**.

## 8. SUT đúng: dependency bắt buộc và hợp đồng trả null được kiểm tra

Ta chuyển sang bản service có hợp đồng rõ ràng. Các guard ở đây là **chính sách cụ thể** của ví dụ, không phải quy tắc bắt buộc cho mọi ứng dụng:

```java
import java.util.Objects;

final class ApprovalService {
    private final UserStore users;
    private final EligibilityClient eligibility;
    private final ApprovalNotice notice;

    ApprovalService(
            UserStore users,
            EligibilityClient eligibility,
            ApprovalNotice notice) {
        this.users = Objects.requireNonNull(users, "users");
        this.eligibility =
                Objects.requireNonNull(eligibility, "eligibility");
        this.notice = Objects.requireNonNull(notice, "notice");
    }

    boolean approve(String userId) {
        if (userId == null || userId.isBlank()) {
            throw new IllegalArgumentException(
                    "Mã hồ sơ không hợp lệ");
        }

        UserRecord user = users.get(userId);
        if (user == null) {
            throw new UserNotFoundException(userId);
        }
        if (!userId.equals(user.id())) {
            throw new IllegalStateException(
                    "UserStore trả hồ sơ không khớp ID");
        }

        EligibilityDecision decision = eligibility.evaluate(user);
        if (decision == null) {
            throw new IllegalStateException(
                    "EligibilityClient trả null thay kết quả");
        }

        if (decision.accepted()) {
            notice.approved(userId);
            return true;
        }
        return false;
    }
}
```

Ý nghĩa của ba nhóm kiểm tra:

- `Objects.requireNonNull(...)` trong constructor phát hiện **thiếu injection** ngay khi tạo service, thay vì đợi tới một nhánh nghiệp vụ sâu.
- `users.get(userId) == null` trong ví dụ có nghĩa **không tìm thấy hồ sơ**; đó là nhánh được hợp đồng cho phép.
- `eligibility.evaluate(user) == null` được coi là **vi phạm hợp đồng của dependency**; không giả vờ rằng hồ sơ bị từ chối.

Đây là điểm quan trọng: **không phải cứ gặp `null` là thêm một `if (x == null) return false`**. Một `null` có thể là kết quả hợp lệ, lỗi cấu hình test, hoặc vi phạm contract hạ tầng. Cách xử lý đúng phụ thuộc vai trò của dữ liệu.

## 9. Fixture JUnit Jupiter đúng với MockitoExtension

Đây là bộ fixture dùng cho các test hoàn chỉnh ở mục tiếp theo:

```java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class ApprovalServiceTest {
    @Mock UserStore users;
    @Mock EligibilityClient eligibility;
    @Mock ApprovalNotice notice;

    ApprovalService service;

    @BeforeEach
    void setUp() {
        service = new ApprovalService(users, eligibility, notice);
    }

    // Đặt các @Test của mục 10-12 vào lớp này.
}
```

**Không cần** thêm `MockitoAnnotations.openMocks(this)` trong cùng class khi đã sử dụng `MockitoExtension`. Quản lý cùng annotation bằng hai cơ chế một lúc gây fixture khó theo dõi.

Các test phía dưới là **method đặt bên trong `ApprovalServiceTest`**, không phải code top-level độc lập.

## 10. Test thành công: stub cả hai phản hồi mà SUT sẽ đọc

```java
@Test
void duyetThanhCongKhiDuThongTinVaDuDieuKien() {
    UserRecord row = new UserRecord("U-7", "GOLD");

    when(users.get("U-7")).thenReturn(row);
    when(eligibility.evaluate(row))
            .thenReturn(new EligibilityDecision(true, "OK"));

    boolean actual = service.approve("U-7");

    assertTrue(actual);
    verify(users).get("U-7");
    verify(eligibility).evaluate(row);
    verify(notice).approved("U-7");
}
```

Ở đây **cả hai method có giá trị return được SUT sử dụng** đều có stubbing:

1. `users.get("U-7")` → `UserRecord` không-null.
2. `eligibility.evaluate(row)` → `EligibilityDecision` không-null.
3. `notice.approved("U-7")` là method `void` trên mock: không cần `doNothing()` vì mặc định Mockito không làm gì với void mock thông thường.

Test assert kết quả nghiệp vụ `true`, không chỉ xác minh dependency đã được gọi. Nhờ đó nếu service luôn trả `false` dù có sự chấp thuận, test vẫn thất bại.

### Test bị từ chối hợp lệ

```java
@Test
void khongDuDieuKienThiKhongGuiNotice() {
    UserRecord row = new UserRecord("U-7", "BASIC");
    when(users.get("U-7")).thenReturn(row);
    when(eligibility.evaluate(row))
            .thenReturn(new EligibilityDecision(false, "LOW_TIER"));

    assertFalse(service.approve("U-7"));
    verifyNoInteractions(notice);
}
```

Đây là **kết quả từ chối nghiệp vụ** rõ ràng, khác việc mock vô tình trả `null`. Một test không được dùng default `null` như đại diện cho `new EligibilityDecision(false, ...)`.

## 11. Test không tìm thấy khác test thiếu stubbing

Nếu hợp đồng `UserStore.get(...)` quy định trả `null` khi không tìm thấy, hãy viết kịch bản **tường minh**:

```java
@Test
void hoSoKhongTonTaiThiBaoNotFoundVaKhongDanhGia() {
    when(users.get("U-404")).thenReturn(null);

    assertThrows(UserNotFoundException.class,
            () -> service.approve("U-404"));

    verify(users).get("U-404");
    verifyNoInteractions(eligibility, notice);
}
```

Mockito mock chưa stub một method trả reference cũng **có thể trả `null` mặc định**. Test không tìm thấy có thể vô tình xanh ngay cả khi người viết **quên cấu hình kịch bản**. Dù `thenReturn(null)` trông dư thừa, nó thể hiện rõ chủ ý rằng **not-found được mong đợi theo hợp đồng**.

Nếu dự án đã dùng `Optional<UserRecord>`, hãy ưu tiên trả `Optional.empty()`/`Optional.of(row)` theo API của port, không đổi `Optional.empty()` thành chính `null`.

### Test input không hợp lệ

```java
@Test
void idRongThiKhongGoiDependency() {
    assertThrows(IllegalArgumentException.class,
            () -> service.approve("   "));

    verifyNoInteractions(users, eligibility, notice);
}
```

Không stub `users` hoặc `eligibility` trong test này: service phải dừng **trước mọi I/O**. Nếu bạn đặt stubbing trong `@BeforeEach`, Mockito strict stubbing có thể báo nó không được dùng.

## 12. Lỗi 3 — Mock tồn tại nhưng kết quả chưa được stub

Một test có thể khởi tạo đúng cả hai mock:

```java
UserStore users = org.mockito.Mockito.mock(UserStore.class);
EligibilityClient eligibility =
        org.mockito.Mockito.mock(EligibilityClient.class);

UserRecord row = new UserRecord("U-7", "GOLD");
org.mockito.Mockito.when(users.get("U-7")).thenReturn(row);

FragileApprovalService fragile =
        new FragileApprovalService(users, eligibility);

// Không stub eligibility.evaluate(row).
// Mockito default answer thường trả null cho EligibilityDecision.
fragile.approve("U-7"); // NPE ở .accepted() trên null.
```

**Chẩn đoán:** kiểm tra `users` và `eligibility` sẽ thấy **cả hai không-null**. NPE nằm ở **giá trị trả về** của `evaluate(row)`, không nằm ở field mock.

**Cách sửa:** stub đúng phản hồi:

```java
org.mockito.Mockito.when(eligibility.evaluate(row))
        .thenReturn(new EligibilityDecision(true, "OK"));

assertTrue(fragile.approve("U-7"));
```

Trong test đầy đủ, đặt stubbing **trước lần gọi `fragile.approve(...)`**. Hai đoạn phía trên minh họa một lần gọi lỗi rồi một lần sửa; đừng dán chúng nguyên vẹn vào cùng một test như một happy path vì NPE đầu tiên sẽ khiến test dừng.

### Không stub method void chỉ vì bạn thấy một NPE

Trên một Mockito mock thuần, `void send(...)` chưa stub thường **không thực thi logic** và không tự ném NPE. Nếu stack trace nằm trong `send(...)` thật, hãy xem bạn đang gọi **real object, spy, default method hoặc delegate**, không suy rằng mọi method chưa stub đều trả một object null.

## 13. Lỗi 4 — Stub đúng tên method nhưng sai đối số

Giả sử fixture tạo `new UserRecord("U-7", "GOLD")` nhưng test stub:

```java
when(eligibility.evaluate(
        new UserRecord("U-7", "SILVER")))
        .thenReturn(new EligibilityDecision(true, "OK"));
```

Nếu SUT truyền `UserRecord("U-7", "GOLD")`, stubbing trên **không khớp** vì `record.equals(...)` so sánh giá trị của cả hai component. Trên mock không strict, kết quả chưa stub có thể là `null`; `FragileApprovalService` dereference sẽ ném NPE.

**Trong MockitoExtension strict mode**, bạn có thể nhận `PotentialStubbingProblem` khi invocation có đối số khác expectation, hoặc `UnnecessaryStubbingException` nếu stub không được dùng. Đây đều là tín hiệu cần kiểm tra **actual arguments**, không phải lý do để tắt strict mode.

### Cách sửa đúng

Sử dụng **dữ liệu nhất quán** giữa repository và cổng đánh giá:

```java
UserRecord row = new UserRecord("U-7", "GOLD");
when(users.get("U-7")).thenReturn(row);
when(eligibility.evaluate(row))
        .thenReturn(new EligibilityDecision(true, "OK"));
```

Đừng sửa bằng cách đổi mọi thứ thành `any()` mà không kiểm tra liệu tier hoặc user ID có thực sự quan trọng với nghiệp vụ hay không.

### Thứ tự debug stubbing mismatch

1. Xác minh SUT gọi đúng mock instance.
2. So sánh giá trị **expected và actual** từng tham số.
3. Kiểm tra `equals(...)` của DTO: record so sánh theo giá trị, object thường có thể chỉ so sánh reference.
4. Kiểm tra matcher có khớp `null`/kiểu giá trị thật hay không.
5. Xem strict stubbing đang báo mismatch hay unused stubbing.
6. Chỉ nới matcher nếu hợp đồng không yêu cầu giá trị chính xác.

## 14. Matcher có thể là nguyên nhân gián tiếp gây null

Mockito có các matcher như:

```java
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.ArgumentMatchers.isNull;
import static org.mockito.ArgumentMatchers.nullable;
```

Ý nghĩa cần nhớ:

| Matcher | Khớp gì theo Mockito hiện đại? | Lưu ý |
| --- | --- | --- |
| `eq("U-7")` | Giá trị bằng `"U-7"` | Bảo vệ input cụ thể |
| `any()` | Bất kỳ object, bao gồm `null` | Quá rộng nếu ID có ý nghĩa |
| `anyString()` | Chuỗi `String` không-null | **Không khớp null** |
| `any(UserRecord.class)` | Instance kiểu `UserRecord` không-null | Không khớp null |
| `nullable(UserRecord.class)` | Instance tương ứng hoặc `null` | Chỉ dùng nếu contract cho phép null |
| `isNull()` | Chính `null` | Thử nhánh input null có chủ đích |

Vì vậy, code:

```java
when(eligibility.evaluate(any(UserRecord.class)))
        .thenReturn(new EligibilityDecision(true, "OK"));
```

**không** có nghĩa stubbing sẽ hoạt động nếu SUT thực sự gửi `null`. Nếu `UserStore` chưa stub, nó có thể trả `null`, SUT có thể truyền `null` xuống `eligibility` và matcher typed `any(UserRecord.class)` sẽ không khớp.

Một cách sửa sai là đổi thành `any()` để test xanh. Cách sửa đúng là **hỏi vì sao SUT lại có `UserRecord == null`**, rồi chọn kịch bản tìm thấy/không tìm thấy phù hợp.

Khi dùng nhiều argument matchers trong cùng một `when(...)`/`verify(...)` của Mockito, hãy dùng matcher cho **tất cả tham số**:

```java
// Interface ví dụ độc lập:
interface AccountLookup {
    UserRecord find(String tenant, String userId);
}

when(lookup.find(eq("tenant-vn"), anyString()))
        .thenReturn(new UserRecord("U-7", "GOLD"));
```

Đoạn trên giả định `lookup` là mock `AccountLookup` đã khai báo; nó minh họa quy tắc matcher, không thuộc fixture `ApprovalServiceTest`.

## 15. Lỗi 5 — Đã stub, nhưng SUT dùng một instance khác

Test có thể cấu hình một mock đúng nhưng lại inject **mock khác**:

```java
UserStore stubbed = mock(UserStore.class);
UserStore injected = mock(UserStore.class);
EligibilityClient eligibility = mock(EligibilityClient.class);

when(stubbed.get("U-7"))
        .thenReturn(new UserRecord("U-7", "GOLD"));

FragileApprovalService service =
        new FragileApprovalService(injected, eligibility);

// service sử dụng injected, còn stubbing nằm trên stubbed.
// injected.get("U-7") trả null theo mặc định.
```

**Nguyên nhân không nằm ở `thenReturn(...)`**. Stubbing được ghi vào một đối tượng mock **không phải** đối tượng SUT đang dùng.

Một biến thể khác:

```java
class WrongInstanceFixture {
    @Mock UserStore users;

    @BeforeEach
    void setUp() {
        // Nếu làm như thế này, đang tạo object khác và bỏ qua field @Mock:
        UserStore users = mock(UserStore.class);
        // 'users' cục bộ che khuất field this.users.
    }
}
```

Đoạn cuối chỉ minh họa **variable shadowing**, không phải một test hoàn chỉnh. Đừng dùng cùng tên cho field mock và biến local khi điều đó khiến nguồn dependency khó theo dõi.

### Cách chẩn đoán

Đặt breakpoint ở constructor SUT; so sánh `this.users` với mock đã stub. Nếu cần, dùng `assertSame(...)` trong fixture hoặc injection seam để bảo đảm **cùng tham chiếu**. Không đưa xác minh identity nội bộ vào mọi test nghiệp vụ nếu constructor injection đã rõ ràng.

## 16. Lỗi 6 — @InjectMocks không thay thế dependency injection đầy đủ

`@InjectMocks` của Mockito cố tạo hoặc inject mock/spy vào một field SUT bằng constructor/setter/field injection theo những quy tắc của framework. Nó **không** là Spring container, không tự khởi tạo mọi dependency trong application graph và không tự bảo đảm các tham số constructor bắt buộc đều được thỏa.

Một ví dụ dễ sai:

```java
@ExtendWith(MockitoExtension.class)
class PartialInjectionTest {
    @Mock UserStore users;
    // Thiếu @Mock EligibilityClient eligibility;
    // Thiếu @Mock ApprovalNotice notice;

    @InjectMocks ApprovalService service;
}
```

Tùy constructor và khả năng khởi tạo, Mockito có thể truyền `null` cho tham số không tìm được mock phù hợp; ở `ApprovalService` có `Objects.requireNonNull(...)`, quá trình tạo SUT sẽ thất bại sớm. Với class không kiểm tra constructor, lỗi có thể chỉ xuất hiện khi chạy nhánh dùng dependency thiếu.

**Không nên sửa bằng cách xóa `requireNonNull`** để làm việc khởi tạo không báo lỗi. Nó đang chỉ đúng một lỗi cấu hình test.

### Cách viết ít bất ngờ hơn cho SUT có ba dependency

```java
@ExtendWith(MockitoExtension.class)
class ExplicitConstructorTest {
    @Mock UserStore users;
    @Mock EligibilityClient eligibility;
    @Mock ApprovalNotice notice;

    ApprovalService service;

    @BeforeEach
    void setUp() {
        service = new ApprovalService(users, eligibility, notice);
    }
}
```

Constructor injection tường minh cho thấy **dependency nào bắt buộc**. `@InjectMocks` vẫn hữu ích trong một số bài test, nhưng cần hiểu nó là cơ chế tiện ích của Mockito, không phải phép bảo đảm mọi collaborator đều đã được inject.

**Cẩn trọng với nhiều dependency cùng type:** khi có hai field của cùng interface, matching theo kiểu/tên có thể khó đọc. Nếu test phụ thuộc tên field/bean ngầm, việc refactor dễ gây sai injection. Constructor tường minh và port có tên rõ thường tốt hơn.

## 17. Khi không dùng extension: openMocks phải có vòng đời rõ

Không phải môi trường nào cũng đăng ký `MockitoExtension`. Khi muốn tự quản lý annotation:

```java
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.mockito.MockitoAnnotations;

class ManualMockitoLifecycleTest {
    @Mock UserStore users;
    @Mock EligibilityClient eligibility;

    private AutoCloseable mocks;
    private FragileApprovalService service;

    @BeforeEach
    void setUp() {
        mocks = MockitoAnnotations.openMocks(this);
        service = new FragileApprovalService(users, eligibility);
    }

    @AfterEach
    void tearDown() throws Exception {
        mocks.close();
    }
}
```

`openMocks(this)` khởi tạo các annotation mock trong test instance, còn `AutoCloseable` cần được đóng đúng lifecycle. Đoạn mã trên chỉ minh họa setup/cleanup; để có unit test hoàn chỉnh còn cần stubbing và assertions như các mục trước.

Nếu **không cần annotation**, có thể tạo trực tiếp:

```java
UserStore users = mock(UserStore.class);
EligibilityClient eligibility = mock(EligibilityClient.class);
```

Đừng kết hợp `MockitoExtension` **và** `openMocks(this)` một cách ngẫu nhiên: bạn có thể làm các field được tạo lại, còn SUT giữ instance cũ, khiến stubbing và injection trở nên khó hiểu.

## 18. Lỗi 7 — Chained call: mắt xích giữa trả null

Một API SDK có thể có chuỗi:

```java
record PriceResult(long amountMinor) {}

interface RateClient {
    ZoneRoutes routes();
}

interface ZoneRoutes {
    ZoneRate forZone(String zone);
}

interface ZoneRate {
    PriceResult quote(int packages);
}
```

Nếu chỉ tạo:

```java
RateClient client = mock(RateClient.class);
long price = client.routes()
        .forZone("HCM")
        .quote(2)
        .amountMinor();
```

thì `client.routes()` chưa stub thường trả `null`. NPE nằm ở `.forZone("HCM")`, không phải do `quote(2)` không có giá trị.

### Khai báo đúng từng mắt xích

```java
RateClient client = mock(RateClient.class);
ZoneRoutes routes = mock(ZoneRoutes.class);
ZoneRate rate = mock(ZoneRate.class);

when(client.routes()).thenReturn(routes);
when(routes.forZone("HCM")).thenReturn(rate);
when(rate.quote(2))
        .thenReturn(new PriceResult(20_000L));
```

**Đây là sửa đúng về mặt stubbing**, nhưng nếu service nghiệp vụ phải biết nhiều tầng SDK, test vẫn dễ vỡ khi API đổi. Thiết kế bền hơn là inject một port đơn giản:

```java
interface ShippingQuotePort {
    PriceResult quoteFor(String zone, int packages);
}
```

Service test giờ có thể stub một lời gọi `quoteFor("HCM", 2)` bằng một record thật. Adapter riêng chịu trách nhiệm chuỗi `routes().forZone().quote()` và được kiểm thử ở cấp adapter.

## 19. RETURNS_DEEP_STUBS có chữa được NPE không?

Mockito có:

```java
import static org.mockito.Answers.RETURNS_DEEP_STUBS;

RateClient client =
        mock(RateClient.class, RETURNS_DEEP_STUBS);

when(client.routes().forZone("HCM").quote(2))
        .thenReturn(new PriceResult(20_000L));
```

Deep stubs có thể tạo các mock trung gian cho return type **có thể mock**, giúp không phải tự dựng `ZoneRoutes` và `ZoneRate`. Tuy nhiên:

1. Nó **không sửa** việc SUT nhận một dependency field `null`.
2. Nó **không tự cung cấp** business value đúng cho primitive/`String`/DTO.
3. Nó có giới hạn với return type như `Optional`, các kiểu không mock được và generic signature phức tạp.
4. Nó làm test phụ thuộc **chuỗi lời gọi nội bộ** của SDK.
5. Nó có thể che một thiếu stubbing mà test nên phát hiện bằng assertion.

**Đừng áp `RETURNS_DEEP_STUBS` cho mọi mock chỉ để tránh NPE.** Trong unit test service, hãy hỏi tại sao service cần biết các tầng của collaborator thay vì một port.

### RETURNS_SMART_NULLS dùng để chẩn đoán, không phải giải pháp nghiệp vụ

`RETURNS_SMART_NULLS` có thể cung cấp thông báo dễ hiểu hơn trong một số trường hợp method chưa stub trả reference có thể được thay bằng SmartNull. Nó **không** hoạt động cho mọi kiểu trả về, và không bảo đảm tránh NPE.

Ví dụ thiết lập:

```java
import static org.mockito.Answers.RETURNS_SMART_NULLS;

EligibilityClient eligibility =
        mock(EligibilityClient.class, RETURNS_SMART_NULLS);
```

Nếu đang debug một reference không được stub, cấu hình này có thể giúp chỉ ra lời gọi gốc. Nhưng bản sửa cuối vẫn là **stub phản hồi phù hợp hoặc sửa cấu trúc phụ thuộc**, không dựa vào SmartNull như dữ liệu domain thật.

## 20. Spy: NPE xuất hiện ngay trong giai đoạn Arrange

Với Mockito **mock thuần**, `when(mock.load()).thenReturn(value)` thường không chạy implementation thật. Nhưng với **spy**, lời gọi trong `when(spy.load())` có thể thực thi method thật ngay lúc thiết lập stubbing:

```java
class LocalCache {
    private java.util.Map<String, String> entries;

    String load(String key) {
        return entries.get(key); // entries chưa khởi tạo -> NPE.
    }
}
```

Ví dụ gây lỗi:

```java
LocalCache spyCache = spy(new LocalCache());

// SAI cho spy có method thật nguy hiểm:
when(spyCache.load("A")).thenReturn("VALUE");
```

Lỗi ném tại **Arrange**, dù SUT chưa được gọi. Đối với spy, dùng cú pháp không thực thi method thật lúc khai báo:

```java
LocalCache spyCache = spy(new LocalCache());
doReturn("VALUE").when(spyCache).load("A");
```

Các snippet cần static imports `spy`, `when`, `doReturn` của `org.mockito.Mockito`. Đây là tình huống minh họa để học kỹ thuật stubbing spy; ở production/test thật, hãy cân nhắc sửa `LocalCache` để có state hợp lệ hoặc mock **dependency ngoài** thay vì spy một object chưa được khởi tạo.

### Vì sao spy dễ làm test giòn?

Spy mặc định chạy method thật trên những lời gọi chưa stub. Nếu real method truy cập database, filesystem, network hoặc field chưa khởi tạo, nó có thể tạo side effect/NPE bất ngờ. Dùng spy khi **thật sự cần kiểm tra một phần hành vi thật**, không coi nó là phương pháp chung để chữa null.

## 21. Spring: @Mock không tự thay bean trong ApplicationContext

Một lỗi hay gặp trong test Spring:

```java
@SpringBootTest
class ApprovalSpringTest {
    @Autowired ApprovalService service;
    @Mock EligibilityClient eligibility;
}
```

Đoạn trên chỉ là **sơ đồ minh họa**, cần imports và cấu hình context Spring Boot thích hợp. `@Mock` thuộc Mockito tạo một mock cho **fixture test** nếu annotation được khởi tạo; nó **không tự thay** `EligibilityClient` mà Spring đã inject cho `ApprovalService`.

Nếu Spring context tự tạo `ApprovalService` với bean `EligibilityClient` thật hoặc một bean khác, stubbing `eligibility` trong test có thể **không ảnh hưởng gì** đến service. Nếu context thiếu bean, Spring thường báo lỗi khởi tạo context; nếu constructor cho phép null hoặc logic tự tạo object, NPE có thể xuất hiện sau đó.

### Chọn đúng cơ chế theo phiên bản

| Môi trường | Cách làm đúng khi cần mock **Spring bean** |
| --- | --- |
| Unit test thuần JUnit 5 | `@Mock` + `MockitoExtension`; tạo SUT bằng constructor |
| Spring Framework 6.2+ / Boot hỗ trợ | `@MockitoBean` của Spring TestContext |
| Dự án Spring Boot 3.x legacy | Có thể đang dùng `@MockBean` của Spring Boot |
| Spring Boot 4.x | Dùng `@MockitoBean`/`@MockitoSpyBean`, annotation Boot cũ đã bị loại bỏ |

Không được đồng nhất `@MockitoBean` và `@Mock`. Với `@MockitoBean`, Spring TestContext quản lý **bean override** khi xây context; với `@Mock`, Mockito quản lý **field hoặc parameter của test**.

**Quy trình debug:** nếu test stub đã đúng nhưng service vẫn gọi bean thật, xác nhận service được lấy từ **context nào**, bean name/qualifier nào đã được inject, có nhiều bean cùng type không, và annotation override có đúng phiên bản không.

## 22. Asynchronous: NPE nằm trong worker chứ không ở dòng gọi

Khi SUT trả `CompletableFuture<T>`, method có thể trả ngay trong khi một worker tiếp tục chạy. Nếu worker dereference `null`, test không nhất thiết nhận NPE trực tiếp tại `service.runAsync()`.

Ví dụ:

```java
CompletableFuture<Boolean> future =
        CompletableFuture.supplyAsync(
                () -> eligibility.evaluate(row).accepted(),
                executor);
```

Nếu `eligibility.evaluate(row)` trả `null`, supplier phát sinh NPE, còn `future` thường **hoàn tất ngoại lệ**. Khi test gọi:

```java
ExecutionException failure = assertThrows(
        ExecutionException.class,
        () -> future.get(5, TimeUnit.SECONDS));

assertInstanceOf(
        NullPointerException.class,
        failure.getCause());
```

thì `ExecutionException.getCause()` chỉ ra lỗi gốc. Snippet này cần imports `CompletableFuture`, `ExecutionException`, `TimeUnit` và assertions của JUnit.

**Không dùng `Thread.sleep(200)` rồi `verify(...)`** để sửa một NPE async. Hãy dùng `get(timeout)`, latch hoặc completion signal phù hợp, đọc nguyên nhân của worker và dọn executor sau test. Nếu một `@Mock`/static mock có scope riêng thread, cũng cần xác minh worker có thực sự sử dụng đúng object/scope không.

## 23. Helpful NullPointerException của Java 17: đọc thông báo thế nào?

Trên Java hiện đại, stack trace NPE thường có thông báo giải thích biểu thức nào là `null`, ví dụ **minh họa**:

```text
java.lang.NullPointerException:
  Cannot invoke "EligibilityDecision.accepted()"
  because the return value of "EligibilityClient.evaluate(UserRecord)" is null
    at FragileApprovalService.approve(FragileApprovalService.java:18)
```

Thông báo này cho biết **`EligibilityClient.evaluate(...)` trả `null`**, chứ không cho biết biến `eligibility` là `null`.

Trong trường hợp dependency field chưa được inject, thông báo có thể gần như:

```text
java.lang.NullPointerException:
  Cannot invoke "UserStore.get(String)"
  because "this.users" is null
    at FragileApprovalService.approve(FragileApprovalService.java:13)
```

**Hai thông báo dẫn đến hai cách sửa khác nhau:**

- `this.users is null` → xem constructor, `@Mock` initialization, `@BeforeEach`, `@InjectMocks`.
- `return value of evaluate(...) is null` → xem `when(...).thenReturn(...)`, argument matching, mock instance và hợp đồng trả kết quả.

Thông điệp chi tiết thực tế phụ thuộc vào JDK, cách compile, biểu thức source và cấu hình VM; **đừng viết test assert nguyên văn thông điệp NPE của JVM**. Trong test nghiệp vụ, ưu tiên assert exception type và mã/thông điệp do **chính ứng dụng** định nghĩa.

### Luôn xem frame đầu tiên thuộc code mình sở hữu

Stack trace có thể đi qua JUnit, Mockito, Spring hoặc proxy. Hãy tìm frame đầu tiên thuộc SUT/adapter/fixture của bạn, sau đó kiểm tra:

1. Dòng gây lỗi trong **Arrange hay Act**?
2. Receiver của invocation là object nào?
3. Nó có phải là mock không?
4. Nếu mock không-null, method vừa gọi trả gì?
5. Test đã cấu hình đúng đối số/instance chưa?

Đừng đọc duy nhất dòng cuối của stack trace rồi sửa dependency không liên quan.

## 24. Luồng quyết định khi gặp NPE trong test Mockito

```mermaid
flowchart TD
    A["Test ném NPE"] --> B{"NPE ở giai đoạn nào?"}
    B -- "Arrange / when(spy.method())" --> C["Kiểm tra spy gọi method thật; cân nhắc doReturn"]
    B -- "Constructor / @BeforeEach" --> D{"Mock field hoặc tham số có null?"}
    D -- "Có" --> E["Đăng ký MockitoExtension; tạo SUT sau init; đủ dependency"]
    D -- "Không" --> F["Kiểm tra @InjectMocks, constructor, wrong instance"]
    B -- "Act trong SUT" --> G{"Receiver field null hay return value null?"}
    G -- "Field null" --> E
    G -- "Return null" --> H{"Đúng method, đối số và mock instance?"}
    H -- "Không" --> I["Sửa stubbing/matcher/injection"]
    H -- "Có nhưng chưa stub" --> J["Stub value theo hợp đồng hoặc test not-found rõ ràng"]
    B -- "Worker async" --> K["Chờ Future.get(timeout); đọc cause; kiểm tra executor"]
    I --> L["Chạy lại test hành vi có assertion"]
    J --> L
    E --> L
    F --> L
    C --> L
    K --> L
```

Sơ đồ ưu tiên **cô lập nguồn `null`** trước khi chọn giải pháp. Nếu một NPE xuất hiện khi SUT xử lý một input thực sự không hợp lệ, test có thể cần kiểm tra validation của production thay vì chỉ thêm stubbing.

## 25. Bảng chẩn đoán nhanh

| Triệu chứng | Nguyên nhân thường gặp | Cách xác minh | Hướng sửa |
| --- | --- | --- | --- |
| `this.users is null` | `@Mock` chưa init | Assert field/constructor arg | `MockitoExtension` hoặc `mock(...)` |
| `this.users is null` dù field test có mock | SUT được tạo quá sớm | Xem field initializer/`@BeforeEach` | Tạo SUT sau init mocks |
| Constructor ném `NullPointerException: eligibility` | Thiếu dependency bắt buộc | Xem `@InjectMocks`/constructor | Inject đủ mock hoặc dùng constructor tường minh |
| `Cannot invoke ... because return value ... is null` | Method mock chưa stub | Kiểm tra `when(...)` | Stub đúng giá trị |
| Cùng method nhưng ID khác | Stubbing không khớp | So sánh arguments | Sửa bug hoặc `eq(...)` đúng |
| `PotentialStubbingProblem` | Invocation khác stubbing trong strict mode | Đọc mismatch | Giữ strictness, sửa stub/actual |
| `UnnecessaryStubbingException` | Stub không được dùng | Xem nhánh/fixture | Stub trong test cần dùng |
| `get(...).name()` ném NPE | `get(...)` trả `null` | Breakpoint ở return | Xử lý not-found hoặc stub đúng |
| `client.routes().forZone(...)` ném NPE | Mắt xích trung gian thiếu stub | Kiểm tra `routes()` | Stub các tầng hoặc tách port |
| `when(spy.method())` ném ngay | Method thật chạy lúc setup | Xem stack trace Arrange | `doReturn(...)` hoặc thiết kế khác |
| Mock đã stub nhưng service gọi thật | Wrong instance hoặc Spring bean khác | Kiểm tra constructor/bean | Inject đúng mock / bean override |
| `anyString()` không khớp `null` | Matcher loại giá trị null | So sánh actual args | Sửa nguồn null, chỉ `isNull/nullable` khi contract cho phép |
| NPE bị bọc trong `ExecutionException` | Worker async lỗi | `getCause()` | Chờ future, sửa stubbing/state |
| `NotAMockException` khi verify | Đang verify real object/proxy không phải mock | Kiểm tra object/Mockito.mockingDetails | Verify đúng mock, xem AOP |
| Test pass nhưng behavior sai | Default value của mock che thiếu setup | Assert output cụ thể | Stub tường minh, assert domain result |

**Không xem bảng này là cách thay stack trace.** Nhiều dấu hiệu có thể đồng thời xuất hiện: ví dụ thiếu stubbing vì SUT dùng mock khác, hoặc nhiều dependency cùng type được inject nhầm.

## 26. Phân biệt lỗi Mockito với NPE thật

Một số exception của Mockito giúp chẩn đoán cấu hình sai:

- `InvalidUseOfMatchersException`: trộn matcher với literal trong cùng invocation hoặc dùng matcher sai chỗ.
- `PotentialStubbingProblem`: lời gọi thực tế không phù hợp với stubbing nghiêm ngặt.
- `UnnecessaryStubbingException`: stubbing được ghi nhưng không sử dụng.
- `UnfinishedStubbingException`: bắt đầu `when(...)` nhưng chưa hoàn tất cấu hình, hoặc setup lồng nhau sai.
- `WrongTypeOfReturnValue`: stub giá trị không tương thích return type hoặc dùng cách stubbing không phù hợp trong một số trường hợp.
- `NotAMockException`: sử dụng thao tác dành cho mock trên object không phải Mockito mock.

**Những lỗi này không phải `NullPointerException`**, dù tất cả có thể bắt nguồn từ fixture được thiết kế kém hoặc API đang bị dùng sai.

Ví dụ `InvalidUseOfMatchersException`:

```java
// SAI nếu lookup là Mockito mock:
when(lookup.find("tenant-vn", anyString()))
        .thenReturn(new UserRecord("U-7", "GOLD"));

// ĐÚNG: cả hai đối số dùng matcher:
when(lookup.find(eq("tenant-vn"), anyString()))
        .thenReturn(new UserRecord("U-7", "GOLD"));
```

`lookup` ở đây là mock của `AccountLookup` đã giới thiệu ở mục 14. Đừng tự động bắt các exception này rồi trả `null` trong fixture, vì điều đó chỉ **biến lỗi cấu hình thành một NPE khó hiểu hơn**.

### Đọc root cause thay vì sửa theo exception bề mặt

Trong Spring test hoặc CompletableFuture, một NPE có thể nằm trong `BeanCreationException`, `CompletionException` hoặc `ExecutionException`. Hãy lần theo chuỗi `getCause()`/stack trace cho tới frame thuộc mã đang kiểm tra. Tránh nuốt exception trong `catch (Exception ignored)` vì nó có thể làm test xanh sai.

## 27. Dùng một vài assertion chẩn đoán, nhưng đừng biến thành test vô nghĩa

Khi nghi ngờ lifecycle, có thể thêm tạm:

```java
assertNotNull(users, "UserStore mock chưa khởi tạo");
assertNotNull(eligibility, "EligibilityClient mock chưa khởi tạo");
assertNotNull(service, "SUT chưa tạo");
```

Nhưng ba dòng này **chưa chứng minh service hoạt động**. Đó là **assertion hỗ trợ debug**, không thay cho:

```java
assertTrue(service.approve("U-7"));
verify(notice).approved("U-7");
```

Tương tự, có thể kiểm tra object có phải Mockito mock:

```java
boolean isMockitoMock =
        org.mockito.Mockito.mockingDetails(users).isMock();
```

Method này chỉ trả thông tin về object được truyền; nó **không xác nhận** SUT đang sử dụng cùng object, và không chứng minh mọi method đã stub. Khi SUT dùng dependency sai, xác minh **injected instance**, không chỉ kiểm tra annotation.

Nếu cần debug một tương tác, `ArgumentCaptor` hoặc `verify(users).get("U-7")` có thể giúp kiểm tra đối số thật. Tuy vậy, hãy ưu tiên assertion trên **hành vi nghiệp vụ** và chỉ verify lời gọi quan trọng, tránh khóa test vào mọi bước nội bộ.

## 28. Khi nào nên sửa production thay vì sửa test?

Không phải mọi NPE đều là lỗi fixture:

| Tình huống | Ưu tiên |
| --- | --- |
| SUT nhận dependency bắt buộc bằng `null` | Sửa cách inject trong test; constructor production nên fail-fast |
| Mock trả `null` vì chưa stub happy path | Sửa Arrange theo hợp đồng |
| SUT truyền sai ID khiến stubbing không khớp | **Sửa logic SUT**, không nới matcher để che bug |
| API repository định nghĩa `null` = not-found | SUT phải xử lý not-found theo hợp đồng |
| API `Optional<T>` lại trả chính `null` | Sửa adapter/contract, không đánh đồng với `Optional.empty()` |
| SUT dereference field của dữ liệu hỏng | Bổ sung validation hoặc biểu diễn kết quả lỗi theo domain |
| Spy gọi method thật khi đối tượng chưa ready | Tránh spy, sửa state hoặc dùng `doReturn` lúc setup |
| SUT tự `new Client(...)` thay vì dùng mock đã inject | Sửa thiết kế bằng port/factory nếu có thể |
| Worker dùng state chia sẻ không đồng bộ | Sửa concurrency/visibility và test bằng completion signal |

**Điểm khó nhất là không che bug thật bằng stubbing quá rộng.** Nếu SUT truyền `null` xuống `eligibility.evaluate(...)` vì bỏ qua validation hồ sơ, việc đổi matcher sang `any()` để trả `approved=true` sẽ làm test xanh nhưng che vi phạm nghiệp vụ.

Mỗi lần sửa hãy tự hỏi: **giá trị `null` xuất hiện vì mock chưa được chuẩn bị, hay vì production lẽ ra không được tạo ra giá trị đó?**

## 29. Anti-pattern: các cách “chữa” NPE làm test kém tin cậy

| Cách làm sai | Vì sao nguy hiểm | Cách thay thế |
| --- | --- | --- |
| Thêm `lenient()` cho mọi stubbing | Che mismatch/unused stub; không khởi tạo mock còn null | Sửa fixture và đối số |
| Bật `RETURNS_DEEP_STUBS` cho toàn bộ mock | Che chain, tăng coupling; không tạo dữ liệu domain đúng | Mock port cấp 1, stub đúng value |
| Dùng `any()` cho mọi tham số | Che ID/tier sai hoặc dữ liệu null bất hợp lệ | Matcher cụ thể, kiểm tra actual args |
| Bỏ `Objects.requireNonNull` trong constructor | Dời lỗi thiếu DI tới runtime sâu hơn | Inject đủ collaborator, giữ fail-fast |
| `catch (NullPointerException) { return false; }` | Biến lỗi lập trình/hạ tầng thành từ chối nghiệp vụ | Phân loại lỗi tại ranh giới thích hợp |
| Mock luôn trả đối tượng rỗng mà không assert fields | Có thể pass dù dữ liệu sai | Dùng record/DTO thật với giá trị cụ thể |
| Sử dụng `spy(realHttpClient)` để tránh mock | Method thật có thể truy cập mạng | Tạo port hoặc stub HTTP ở test adapter |
| Gọi `Mockito.reset(mock)` giữa Act và Verify | Xóa lịch sử tương tác, che lời gọi | Fixture mới cho mỗi test |
| Trộn `MockitoExtension` và `openMocks` không kiểm soát | Có thể sinh mock instance mới | Chọn một cơ chế lifecycle |
| Khởi tạo SUT bằng field initializer khi field mock chưa sẵn | Constructor giữ dependency null | Tạo SUT trong `@BeforeEach` |
| Stub field mock nhưng SUT gọi instance khác | Stubbing không bao giờ được dùng | Kiểm tra constructor injection |
| Thấy `ExecutionException` nên tăng sleep | Bỏ qua lỗi thật trong worker | Đọc `getCause()` sau `get(timeout)` |
| Tắt strict stubbing toàn bộ suite | Mất tín hiệu cấu hình sai | Sửa từng stubbing theo test |
| Chỉ `assertNotNull(mock)` rồi coi test pass | Không bảo vệ business behavior | Assert output và tác dụng phụ |

**Một bài test tốt nên thất bại vì quyết định nghiệp vụ sai**, không vì lifecycle chưa rõ hoặc dữ liệu giả chưa được định nghĩa; đồng thời nó không được xanh bằng cách che một lỗi thật.

## 30. Bài tập 1 — Khoanh vùng nguồn NPE

Với SUT `FragileApprovalService` ở mục 5, phân tích các fixture:

### A. Mock field chưa được khởi tạo

```java
@Mock UserStore users;
@Mock EligibilityClient eligibility;

FragileApprovalService service =
        new FragileApprovalService(users, eligibility);
```

Không có extension và cả hai field được dùng ngay trong initializer.

**Yêu cầu:** chỉ ra hai lý do khiến SUT có thể giữ `null`, bổ sung `@ExtendWith(MockitoExtension.class)` và chuyển tạo SUT vào `@BeforeEach`.

### B. Mock đúng nhưng chưa có giá trị trả về

```java
when(users.get("U-7"))
        .thenReturn(new UserRecord("U-7", "GOLD"));

// Chưa stub eligibility.evaluate(...).
FragileApprovalService service =
        new FragileApprovalService(users, eligibility);
```

**Yêu cầu:** dự đoán NPE nằm tại biểu thức nào; stub `EligibilityDecision` hợp lệ, assert `true` khi approved và `false` khi declined.

### C. Stub sai đối số

```java
when(users.get("U-7"))
        .thenReturn(new UserRecord("U-7", "GOLD"));
when(eligibility.evaluate(
        new UserRecord("U-7", "SILVER")))
        .thenReturn(new EligibilityDecision(true, "OK"));
```

**Yêu cầu:** so sánh expected/actual, giải thích vì sao stubbing không khớp và vì sao Mockito strict có thể báo lỗi khác NPE. Sửa **dữ liệu đối số**, không thay thành `any()` mà không suy xét.

### D. Spy chạy method thật

```java
LocalCache cache = spy(new LocalCache());
when(cache.load("A")).thenReturn("READY");
```

**Yêu cầu:** giải thích vì sao lỗi xảy ra ngay ở Arrange; chuyển sang `doReturn("READY").when(cache).load("A")` và đề xuất một thiết kế tránh spy object có state chưa hợp lệ.

## 31. Bài tập 2 — Viết lại một service và test vững trước refactor

Giả sử có hệ thống tra cứu phiếu giảm giá:

```java
record Coupon(String code, long discountMinor) {}

interface CouponRepository {
    Coupon find(String code);
}

interface CouponAudit {
    void applied(String code);
}
```

Thiết kế `CouponService.apply(code)` với hợp đồng:

1. `code == null` hoặc blank → `IllegalArgumentException` và **không gọi port nào**.
2. Repository trả `null` → `CouponNotFoundException` (một domain exception tự viết), không audit.
3. Trả `Coupon` có discount âm → `IllegalStateException`, không audit.
4. Trả coupon hợp lệ → audit một lần và trả discount.
5. Repository ném exception → không ghi audit; giữ/ánh xạ lỗi theo hợp đồng rõ ràng.

**Các bài test cần thực hiện:**

- Dùng `MockitoExtension` và tạo SUT trong `@BeforeEach`.
- Stub coupon hợp lệ bằng `when(repository.find("OFF-7")).thenReturn(new Coupon("OFF-7", 5_000L))`.
- Assert kết quả cụ thể và verify `audit.applied("OFF-7")`.
- Stub `thenReturn(null)` tường minh cho kịch bản not-found.
- Test input sai và `verifyNoInteractions(repository, audit)`.
- Test repository trả dữ liệu âm và exception.
- Tạo cố ý một test thiếu stubbing để xem Helpful NPE hoặc lỗi domain từ guard.
- Thử stub một code nhưng gọi code khác; đọc thông báo mismatch trong strict mode.

Sau cùng, đổi cách triển khai validation bên trong `CouponService` mà giữ nguyên hợp đồng. Các test **không nên** bị ảnh hưởng chỉ vì helper nội bộ đổi tên.

## 32. Checklist trước khi đánh dấu đã sửa NPE

Hãy kiểm tra theo trình tự:

1. **Lỗi nằm ở bước nào?** Arrange, constructor, Act, Assert, Verify hay worker async?
2. **Biểu thức chính xác nào là `null`?** Field, return value, chain, DTO field?
3. Nếu field `@Mock` null, đã đăng ký `MockitoExtension`/`openMocks` đúng cách chưa?
4. Có tạo SUT **sau khi** các field mock được khởi tạo chưa?
5. Constructor có nhận **đủ collaborator bắt buộc** không?
6. Có dùng `@InjectMocks` khiến dependency chưa được cung cấp hoặc inject nhầm không?
7. Stubbing có nằm trên **cùng mock instance** mà SUT dùng không?
8. Tên method, đối số, matcher và `equals(...)` có khớp invocation thật không?
9. Có vô tình dùng `anyString()`/`any(Type.class)` cho giá trị `null` không?
10. Với method trả DTO/record, đã stub **giá trị hợp lệ** trước khi dereference chưa?
11. Với `Optional`, bạn có phân biệt `Optional.empty()` với `null` không?
12. Nếu có chain, đã biết **mắt xích nào** trả null chưa?
13. Nếu là spy, `when(spy.method())` có đang chạy method thật trong Arrange không?
14. Nếu là Spring test, `@Mock` có thực sự thay bean trong context không?
15. Nếu là async, đã quan sát exception qua future/cause sau completion chưa?
16. Lỗi `PotentialStubbingProblem`/`UnnecessaryStubbingException` có bị che bởi lenient không?
17. Cách sửa có giữ nguyên logic nghiệp vụ, hay chỉ làm mock trả “bất cứ thứ gì”?
18. Đã assert **kết quả và tác dụng phụ quan trọng** sau sửa, không chỉ `assertNotNull(mock)`?
19. Test có chạy độc lập, không phụ thuộc thứ tự hoặc state test khác?
20. Cách sửa có giảm coupling để test không dễ vỡ khi refactor?

Nếu chưa trả lời được câu hỏi đầu tiên — **đối tượng/biểu thức nào null** — hãy quay lại stack trace và mốc khởi tạo, đừng thêm stubbing dự đoán.

## 33. Tổng kết

`NullPointerException` trong unit test Mockito thường bắt nguồn từ hai nhóm cần phân biệt: **phụ thuộc chưa được tiêm/khởi tạo** và **method của mock trả `null` vì chưa stub hoặc không khớp invocation**. Các biến thể khác gồm SUT được tạo quá sớm, `@InjectMocks` thiếu collaborator, spy gọi real method lúc Arrange, chain có mắt xích chưa stub, Spring bean không phải mock trong fixture và exception phát sinh ở worker bất đồng bộ.

Cách sửa bền vững là **đọc đúng biểu thức null**, khởi tạo mock bằng lifecycle rõ ràng, tạo SUT thật sau khi dependency sẵn sàng, stub phản hồi **theo hợp đồng**, dùng matcher đủ chính xác và kiểm tra output cùng tác dụng phụ quan trọng. `RETURNS_DEEP_STUBS`, `lenient()`, `any()` hoặc thêm null check bừa bãi không thể thay thế việc tìm đúng nguyên nhân.

Khi đã phân biệt được **thiếu injection**, **thiếu stubbing** và **bug nghiệp vụ tạo ra dữ liệu sai**, bạn sẽ sửa NPE nhanh hơn mà không biến test thành một tập hợp mock chỉ để “chạy xanh”.
