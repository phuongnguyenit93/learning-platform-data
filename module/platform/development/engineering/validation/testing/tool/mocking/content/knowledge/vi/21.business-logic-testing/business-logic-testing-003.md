# Mô phỏng tìm thấy, không tìm thấy và dữ liệu không hợp lệ

Trong unit test Java với Mockito, một thao tác tìm kiếm như `repository.findById(id)` không chỉ có kết quả “tìm thấy”. Cùng một phương thức có thể trả về bản ghi hợp lệ, không có bản ghi, bản ghi hỏng hoặc ném lỗi do hạ tầng. Bên cạnh đó, **đầu vào của người dùng có thể không hợp lệ ngay từ trước khi truy vấn**. Nếu test gộp các tình huống này, lỗi nghiệp vụ rất dễ bị che bởi phản hồi mặc định của mock.

Bài này hướng dẫn viết các kịch bản rõ ràng với `Optional.of(...)`, `Optional.empty()`, `thenThrow(...)` và assertions của JUnit 5, đồng thời dùng `verify(...)` và `verifyNoInteractions(...)` để bảo vệ các tác dụng phụ. Trọng tâm không nằm ở việc tạo càng nhiều mock càng tốt, mà là **đưa service thật đi qua từng nhánh nghiệp vụ một cách có chủ đích**.

> Quy tắc thực hành: **“Không tìm thấy” là một kết quả hợp lệ của truy vấn; “dữ liệu không hợp lệ” thường là một vấn đề khác cần chính sách xử lý riêng.** Đừng dùng `null`, `Optional.empty()` và exception thay thế cho nhau nếu hợp đồng API không cho phép.

## 1. Mục tiêu học tập

Sau khi học, bạn có thể:

1. Phân loại đầu vào sai, tìm thấy, không tìm thấy, bản ghi trả về không hợp lệ và dependency bị lỗi.
2. Stub một phương thức `Optional<T>` bằng `Optional.of(row)` hoặc `Optional.empty()` theo đúng kịch bản.
3. Kiểm tra kết quả trên **service thật**, không chỉ xác nhận mock trả dữ liệu đã stub.
4. Dùng `assertThrows` để kiểm tra dữ liệu sai và ngoại lệ từ phụ thuộc; không nhầm các lỗi này với trường hợp không tìm thấy.
5. Kiểm chứng **không truy vấn repository** khi đầu vào bị từ chối sớm.
6. Kiểm chứng **không phát tác dụng phụ** khi không tìm thấy hoặc dữ liệu lưu trữ bị hỏng.
7. Sử dụng `@ParameterizedTest` cho lớp dữ liệu không hợp lệ và các giá trị biên.
8. Nhận diện false positive do phản hồi mặc định của Mockito, matcher quá rộng hoặc stub thừa.
9. Biết khi nào nên dùng fake in-memory thay vì hàng chục stubbing rời rạc.
10. Thiết kế test vừa đủ chi tiết để phát hiện lỗi thật mà vẫn bền vững khi refactor.

## 2. Phân biệt năm kết cục thường gặp

Xét yêu cầu `findProfile(customerId)`:

| Kịch bản | Dữ liệu đầu vào | Phản hồi của repository | Hành vi mong đợi của service |
| --- | --- | --- | --- |
| Tìm thấy hợp lệ | `"C-42"` | `Optional.of(validRow)` | Trả `Optional.of(profile)` và ghi nhận lượt xem |
| Không tìm thấy | `"C-404"` | `Optional.empty()` | Trả `Optional.empty()`, không ghi nhận lượt xem thành công |
| Đầu vào sai | `null`, `""`, chỉ có khoảng trắng | **Không được gọi** | Ném `IllegalArgumentException` trước mọi I/O |
| Bản ghi không hợp lệ | `"C-42"` | `Optional.of(row)` nhưng thiếu tên/email hoặc sai ID | Ném lỗi dữ liệu; không công bố hồ sơ đã hợp lệ |
| Lỗi phụ thuộc | `"C-42"` | Repository ném exception hoặc vi phạm hợp đồng trả `null` thay `Optional` | Báo lỗi phù hợp; không biến thành “không tìm thấy” |

Ở đây lựa chọn **trả `Optional.empty()` khi không tìm thấy** là hợp đồng cụ thể của ví dụ. API khác có thể dùng `NotFoundException` hoặc kết quả kiểu `Result`; test phải bám theo hợp đồng thật của ứng dụng, không mặc định mọi hệ thống trả `Optional`.

Một sơ đồ quyết định đơn giản:

```mermaid
flowchart TD
    A["Service nhận customerId"] --> B{"Input hợp lệ?"}
    B -- "Không" --> C["IllegalArgumentException; không gọi port"]
    B -- "Có" --> D["repository.findById(id)"]
    D --> E{"Phản hồi?"}
    E -- "Optional.empty()" --> F["Trả Optional.empty(); không audit"]
    E -- "Optional.of(row)" --> G{"Bản ghi hợp lệ?"}
    G -- "Không" --> H["InvalidCustomerDataException; không audit"]
    G -- "Có" --> I["Tạo profile, audit và trả Optional.of(profile)"]
    E -- "Repository exception/null Optional" --> J["Báo lỗi phụ thuộc/hợp đồng"]
```

Sơ đồ là **đặc tả của bài tập**, không phải quy định bắt buộc của Mockito. Cần lựa chọn trước hành vi nghiệp vụ, rồi mới viết stubbing.

## 3. Xác định đâu là SUT và đâu là test double

Giả sử ta có ba thành phần:

- `CustomerProfileService`: chứa validation, ánh xạ dữ liệu và quyết định ghi audit. Đây là **SUT**, phải chạy thật.
- `CustomerRepository`: thường truy vấn database. Trong unit test nó là **mock**.
- `ProfileAudit`: thường gửi event hoặc ghi log nghiệp vụ. Trong unit test nó cũng là **mock**.

Tách dependency qua constructor:

```text
JUnit 5 test
    |
    v
CustomerProfileService (instance THẬT)
    |                   |
    v                   v
CustomerRepository   ProfileAudit
(Mockito mock)       (Mockito mock)
```

Việc xác minh repository được gọi là có ích, nhưng **assertion kết quả của service mới cho biết nhánh nghiệp vụ hoạt động đúng**. Nếu mock luôn trả `Optional.empty()`, một test chỉ `verify(repository).findById(...)` không thể chứng minh logic “không tìm thấy” đã xử lý chính xác.

### Mock, stub và fake trong ngữ cảnh này

| Loại test double | Minh họa | Lý do dùng |
| --- | --- | --- |
| Mock | `mock(CustomerRepository.class)` | Thay repository và kiểm chứng lời gọi |
| Stub | `when(repo.findById("C-42")).thenReturn(Optional.of(row))` | Điều khiển dữ liệu của một kịch bản |
| Fake | `MapBackedCustomerRepository` | Lưu dữ liệu trong memory, có hành vi tương đối thật |
| Spy | `spy(realRepository)` | Chạy implementation thật trừ một số lời gọi; thường **không cần** ở đây |

**Một mock có thể được dùng như stub**: khi bạn dùng `when(...).thenReturn(...)`, bạn đang cấu hình hành vi trả lời của mock. Đừng hiểu mock và stub luôn là hai kiểu Java/API tách biệt.

## 4. Mô hình dữ liệu Java 17

Ta dùng hai `record`: bản ghi từ repository và hồ sơ công khai do service trả về.

```java
record CustomerRow(String id, String fullName, String email) {
}

record CustomerProfile(String id, String displayName, String email) {
}

interface CustomerRepository {
    java.util.Optional<CustomerRow> findById(String customerId);
}

interface ProfileAudit {
    void profileViewed(String customerId);
}

final class InvalidCustomerDataException extends RuntimeException {
    InvalidCustomerDataException(String message) {
        super(message);
    }
}
```

Các `record` có `equals(...)` và `hashCode()` theo giá trị của các component, giúp assertion `assertEquals(new CustomerProfile(...), actual)` ngắn gọn và rõ ràng.

**Hợp đồng của `CustomerRepository.findById`:**

1. Có khách hàng → trả `Optional.of(CustomerRow)`.
2. Không có khách hàng → trả `Optional.empty()`.
3. **Không bao giờ trả `null` thay cho `Optional`**.
4. Khi hạ tầng không thể phục vụ truy vấn → ném một lỗi thích hợp hoặc dùng loại kết quả lỗi được hợp đồng cho phép; không giả vờ “không tìm thấy”.

Service sẽ kiểm tra cả **ID của bản ghi khớp ID được hỏi**, tên không rỗng và email không rỗng. Đây là quy tắc dữ liệu đủ đơn giản để minh họa. Trong sản phẩm thật, kiểm tra định dạng email, quyền truy cập PII và quy tắc chuẩn hóa cần đặc tả riêng.

## 5. SUT thật: phân nhánh rõ ba trường hợp chính

```java
import java.util.Objects;
import java.util.Optional;

final class CustomerProfileService {
    private final CustomerRepository repository;
    private final ProfileAudit audit;

    CustomerProfileService(
            CustomerRepository repository,
            ProfileAudit audit) {
        this.repository = Objects.requireNonNull(repository);
        this.audit = Objects.requireNonNull(audit);
    }

    Optional<CustomerProfile> findProfile(String customerId) {
        // 1. Từ chối input sai trước khi chạm dependency.
        if (customerId == null || customerId.isBlank()) {
            throw new IllegalArgumentException("Mã khách hàng không hợp lệ");
        }

        // 2. Repository trả Optional, không được trả null.
        Optional<CustomerRow> result = repository.findById(customerId);
        if (result == null) {
            throw new IllegalStateException(
                    "Repository vi phạm hợp đồng Optional");
        }

        // 3. Không tìm thấy là một kết quả hợp lệ.
        if (result.isEmpty()) {
            return Optional.empty();
        }

        // 4. Tìm thấy: kiểm tra dữ liệu trước khi công bố hồ sơ.
        CustomerRow row = result.orElseThrow();
        if (!customerId.equals(row.id())
                || row.fullName() == null || row.fullName().isBlank()
                || row.email() == null || row.email().isBlank()) {
            throw new InvalidCustomerDataException(
                    "Bản ghi khách hàng bị lỗi: " + customerId);
        }

        CustomerProfile profile = new CustomerProfile(
                row.id(),
                row.fullName().trim(),
                row.email().trim());

        // Chỉ ghi nhận một lượt xem hồ sơ hợp lệ.
        audit.profileViewed(profile.id());
        return Optional.of(profile);
    }
}
```

**Các quyết định quan trọng của SUT:**

- Validation input được thực thi **trước** repository. Điều này làm kịch bản invalid input không cần tạo stubbing.
- Không tìm thấy **không phải lỗi dữ liệu**: trả `Optional.empty()`.
- Tìm thấy nhưng các trường quan trọng không hợp lệ: ném `InvalidCustomerDataException`.
- Repository trả `null` thay `Optional`: đây là **vi phạm hợp đồng phụ thuộc**, khác không tìm thấy.
- Audit chỉ được gọi **sau khi dữ liệu hợp lệ**. Bài test có thể kiểm chứng không có event “đã xem” khi hồ sơ thiếu hoặc hỏng.

Với domain khác, dữ liệu lỗi có thể được loại bỏ, đưa vào dead-letter hoặc trả mã lỗi đặc thù thay vì ném exception. Điều quan trọng là test **không gộp dữ liệu hỏng thành không tìm thấy nếu hợp đồng không quy định như vậy**.

## 6. Thiết lập JUnit 5 và Mockito cho từng kịch bản

Ta dùng JUnit Jupiter cùng `MockitoExtension`. Mỗi test có các mock được chuẩn bị trước `@BeforeEach`; `CustomerProfileService` được tạo mới với đúng hai dependency.

```java
import java.util.Optional;
import java.util.stream.Stream;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.Arguments;
import org.junit.jupiter.params.provider.MethodSource;
import org.junit.jupiter.params.provider.NullAndEmptySource;
import org.junit.jupiter.params.provider.ValueSource;

import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class CustomerProfileServiceTest {
    @Mock CustomerRepository repository;
    @Mock ProfileAudit audit;

    CustomerProfileService service;

    @BeforeEach
    void setUp() {
        service = new CustomerProfileService(repository, audit);
    }

    // Các phương thức @Test được trình bày ở những mục kế tiếp.
}
```

Khi đưa các ví dụ phía dưới vào IDE, hãy đặt **các method test bên trong class `CustomerProfileServiceTest`**, và đặt `invalidRows()` là một static method trong cùng class. Các đoạn import ở đây gom các API cần dùng trong các ví dụ; không cần lặp `@ExtendWith` trong từng method.

Lưu ý rằng `@BeforeEach` **không stub phản hồi nào**. Mỗi method test sẽ tự khai báo hành vi repository cần thiết. Điều này tránh `UnnecessaryStubbingException` khi test invalid input không hề gọi repository.

## 7. Kịch bản 1 — Tìm thấy bản ghi hợp lệ

### Arrange: trả Optional.of(row)

```java
@Test
void timThayHoSoHopLeThiTraProfileVaGhiAudit() {
    CustomerRow stored = new CustomerRow(
            "C-42", " Lan Nguyen ", " lan@example.test ");

    when(repository.findById("C-42"))
            .thenReturn(Optional.of(stored));

    // Act: chạy logic thật của service.
    Optional<CustomerProfile> actual =
            service.findProfile("C-42");

    // Assert kết quả, bao gồm quy tắc trim tên/email.
    assertEquals(
            Optional.of(new CustomerProfile(
                    "C-42", "Lan Nguyen", "lan@example.test")),
            actual);

    // Verify hai tương tác quan trọng của nhánh thành công.
    verify(repository).findById("C-42");
    verify(audit).profileViewed("C-42");
}
```

Điểm đáng chú ý:

1. `Optional.of(stored)` bảo đảm trường hợp “tìm thấy” đã được thiết lập **tường minh**.
2. `CustomerProfileService.findProfile(...)` không bị mock; nó thực sự kiểm tra bản ghi, trim và tạo DTO.
3. `assertEquals(Optional.of(expected), actual)` kiểm tra nội dung **và** việc kết quả có mặt, không cần gọi `actual.get()` một cách mù quáng.
4. `verify(audit).profileViewed(...)` xác nhận tác dụng phụ chỉ có ở nhánh thành công.

**Không nên thay bằng** test chỉ:

```java
verify(repository).findById("C-42");
```

vì một service bị lỗi, luôn trả `Optional.empty()` nhưng vẫn gọi repository đúng ID, có thể vượt qua verification ấy. Cần **assert output**.

## 8. Kịch bản 2 — Không tìm thấy

```java
@Test
void khongTimThayThiTraEmptyVaKhongGhiAudit() {
    when(repository.findById("C-404"))
            .thenReturn(Optional.empty());

    Optional<CustomerProfile> actual =
            service.findProfile("C-404");

    assertTrue(actual.isEmpty());
    verify(repository).findById("C-404");
    verifyNoInteractions(audit);
}
```

Test kiểm tra **hai lớp hành vi khác nhau**:

- **Kết quả:** service trả `Optional.empty()` theo hợp đồng “không tìm thấy”.
- **Tác dụng phụ:** không ghi lượt xem hồ sơ thành công.

Ở đây `verifyNoInteractions(audit)` phù hợp vì hợp đồng quy định không được ghi event thành công ở nhánh thiếu dữ liệu. Nó không áp đặt thứ tự của hai thao tác độc lập hay yêu cầu kiểm chứng mọi getter.

### Vì sao phải stub Optional.empty() rõ ràng?

Trong nhiều phiên bản Mockito hiện đại, các method trả `Optional` **có thể nhận `Optional.empty()` từ default answer dù không stub**. Khi đó test thiếu `when(...).thenReturn(Optional.empty())` vẫn có thể xanh, che việc test đang dựa vào phản hồi mặc định.

Viết stub tường minh giúp diễn đạt chủ ý:

```java
when(repository.findById("C-404"))
        .thenReturn(Optional.empty());
```

Đừng dùng việc một mock “tình cờ trả empty” làm đặc tả nghiệp vụ. Strict stubbing cũng giúp phát hiện những stubbing khai báo nhưng code chưa bao giờ sử dụng.

## 9. Kịch bản 3 — Đầu vào không hợp lệ, không gọi repository

Input sai là lỗi **của request**, không phải kết quả “không tìm thấy”. Trong ví dụ, `null`, chuỗi rỗng và chuỗi toàn whitespace đều bị từ chối:

```java
@ParameterizedTest
@NullAndEmptySource
@ValueSource(strings = {" ", "  ", "\t"})
void idKhongHopLeThiDungTruocKhiGoiPort(String invalidId) {
    assertThrows(IllegalArgumentException.class,
            () -> service.findProfile(invalidId));

    verifyNoInteractions(repository, audit);
}
```

Khi chạy, mỗi tham số là một lượt thực thi của `@ParameterizedTest`. MockitoExtension chuẩn bị lifecycle phù hợp cho từng lượt; test **không được giữ state tương tác từ input trước**.

**Điểm mạnh của test:** nó xác nhận service **không truy cập database/audit** với một input đã biết là vô hiệu. Nếu developer chuyển câu lệnh `repository.findById(customerId)` lên trước validation, test sẽ thất bại.

Không cần stub repository:

```java
// Không nên thêm vào @BeforeEach cho mọi test:
when(repository.findById("C-42"))
        .thenReturn(Optional.empty());
```

Stubbing đó không được dùng ở test invalid input và có thể bị báo unused stubbing theo strictness của MockitoExtension.

### Không nhầm “không hợp lệ” với “không tồn tại”

`"C-404"` là chuỗi ID **có thể hợp lệ về cú pháp** nhưng không tồn tại trong dữ liệu → `Optional.empty()`.

`"   "` không có ID hữu ích để truy vấn → `IllegalArgumentException`.

Nên có test riêng cho hai nhóm vì chúng có **điều kiện đầu vào và đường đi tương tác khác nhau**.

## 10. Kịch bản 4 — Repository trả bản ghi có dữ liệu không hợp lệ

Tìm thấy một hàng dữ liệu **không đồng nghĩa** bản ghi đó hợp lệ. Một số dữ liệu có thể hỏng do migration, thao tác sửa thủ công hoặc lỗi adapter.

Ta dùng `@MethodSource` để chạy một nhóm bản ghi sai với cùng kỳ vọng: exception và **không ghi audit**.

```java
static Stream<Arguments> invalidRows() {
    return Stream.of(
            Arguments.of(new CustomerRow(
                    "C-42", "", "lan@example.test")),
            Arguments.of(new CustomerRow(
                    "C-42", "   ", "lan@example.test")),
            Arguments.of(new CustomerRow(
                    "C-42", "Lan Nguyen", null)),
            Arguments.of(new CustomerRow(
                    "C-42", "Lan Nguyen", " ")),
            Arguments.of(new CustomerRow(
                    "C-99", "Lan Nguyen", "lan@example.test"))
    );
}

@ParameterizedTest
@MethodSource("invalidRows")
void timThayNhungBanGhiHongThiKhongGhiAudit(
        CustomerRow invalidRow) {
    when(repository.findById("C-42"))
            .thenReturn(Optional.of(invalidRow));

    assertThrows(InvalidCustomerDataException.class,
            () -> service.findProfile("C-42"));

    verify(repository).findById("C-42");
    verifyNoInteractions(audit);
}
```

Năm dữ liệu đại diện:

| Bản ghi | Lỗi cần phát hiện |
| --- | --- |
| `fullName = ""` | Tên rỗng |
| `fullName = "   "` | Tên chỉ có khoảng trắng |
| `email = null` | Thiếu email |
| `email = " "` | Email chỉ có khoảng trắng |
| `row.id = "C-99"` nhưng truy vấn `"C-42"` | Kết quả không khớp ID yêu cầu |

Test chỉ nêu **tính chất dữ liệu bắt buộc**, không ép service phải triển khai theo một thứ tự `if` nhất định. Khi refactor validation thành một helper riêng nhưng kết quả và tác dụng phụ giữ nguyên, các test này vẫn nên xanh.

**Không dùng `thenReturn(Optional.empty())` để mô phỏng bản ghi hỏng.** Làm như vậy sẽ chạy nhánh “không tìm thấy” và **không kiểm tra code validation bản ghi**.

### Cẩn trọng với Optional.of(null)

`Optional.of(null)` tự ném `NullPointerException` khi cấu hình fixture, **trước khi service chạy**. Nếu cần mô phỏng “repository trả về không có dữ liệu”, dùng `Optional.empty()`. Nếu cần mô phỏng dependency vi phạm hợp đồng, xem mục 11 về việc trả `null` cho **chính Optional**.

## 11. Repository vi phạm hợp đồng: trả null thay Optional

Một phương thức khai báo `Optional<CustomerRow>` phải trả **một đối tượng Optional không-null**. Repository trả `null` là vi phạm hợp đồng, không nên diễn giải nó thành kết quả không tìm thấy.

Ta chủ động test khả năng phát hiện phản hồi sai:

```java
@Test
void repositoryTraNullOptionalThiBaoLoiHopDong() {
    when(repository.findById("C-42"))
            .thenReturn(null);

    IllegalStateException failure = assertThrows(
            IllegalStateException.class,
            () -> service.findProfile("C-42"));

    assertTrue(failure.getMessage().contains("Optional"));
    verifyNoInteractions(audit);
}
```

Đây là **một tình huống lỗi hợp đồng của dependency**, khác kịch bản `Optional.empty()`. Không phải ứng dụng nào cũng cần một test riêng cho trường hợp này: nếu bạn tin cậy adapter đã được kiểm thử bằng contract test và muốn tránh nhánh phòng vệ không cần thiết, có thể đơn giản hóa service. Nhưng nếu code có quy tắc fail-fast trước phản hồi sai, hãy kiểm chứng nó có chủ đích.

**Lưu ý:** `thenReturn(null)` ở ví dụ này trả `null` từ một method có kiểu trả về `Optional<CustomerRow>`. Nó **không** giống `Optional.of(null)` và không nên áp dụng ngoài bài test mô phỏng vi phạm hợp đồng.

## 12. Repository bị lỗi: exception không phải “không tìm thấy”

Không lấy được dữ liệu do database ngừng hoạt động không có nghĩa khách hàng không tồn tại. Nếu repository ném lỗi, service ví dụ để lỗi truyền ra; ít nhất, nó **không được ghi audit thành công**.

```java
@Test
void repositoryBiLoiThiKhongGhiAudit() {
    when(repository.findById("C-42"))
            .thenThrow(new IllegalStateException("Database unavailable"));

    IllegalStateException error = assertThrows(
            IllegalStateException.class,
            () -> service.findProfile("C-42"));

    assertEquals("Database unavailable", error.getMessage());
    verify(repository).findById("C-42");
    verifyNoInteractions(audit);
}
```

Trong hệ thống thật, có thể muốn ánh xạ lỗi repository sang `ServiceUnavailableException` hoặc một lỗi domain có mã ổn định. Khi đó test cần kiểm tra **lỗi được ánh xạ**, không nhất thiết khớp chuỗi thông báo của driver/database. Đoạn trên chỉ dùng một exception rõ ràng để mô phỏng lỗi từ dependency.

**Tránh anti-pattern:**

```java
try {
    return repository.findById(id);
} catch (RuntimeException ignored) {
    return Optional.empty(); // Có thể che outage thành "không tìm thấy".
}
```

Nếu hợp đồng không cho phép đổi lỗi truy vấn thành “không tìm thấy”, test lỗi dependency cần phát hiện nhánh bắt lỗi sai này.

## 13. Kiểm tra các tác dụng phụ bị cấm bằng verify/never

Trong ví dụ, `ProfileAudit.profileViewed(id)` chỉ được gọi sau khi một hồ sơ hợp lệ đã được tạo. Có ba cách xác minh phủ định với **độ rộng khác nhau**:

```java
// Không được có bất kỳ tương tác nào trên audit.
verifyNoInteractions(audit);

// Không được có lời gọi đúng method và ID này.
verify(audit, never()).profileViewed("C-42");

// Không được có lời gọi profileViewed với một ID bất kỳ.
verify(audit, never()).profileViewed(anyString());
```

Cần static imports khi sử dụng hai dòng sau:

```java
import static org.mockito.Mockito.never;
import static org.mockito.ArgumentMatchers.anyString;
```

**Phân biệt:**

- `verifyNoInteractions(audit)` cấm **mọi** lời gọi trên mock đó.
- `never().profileViewed("C-42")` chỉ cấm **lời gọi khớp**; một lời gọi `profileViewed("C-99")` không bị dòng này phát hiện.
- `never().profileViewed(anyString())` cấm các lời gọi khớp `anyString()`, nhưng matcher `anyString()` **không khớp `null`** trên những phiên bản Mockito hiện đại. Nếu cần cấm hoàn toàn method bất kể giá trị, dùng chiến lược matcher phù hợp hoặc `verifyNoInteractions` nếu không một lời gọi nào được phép.

Nếu audit còn có method `recordRejected(...)` được phép xảy ra ở nhánh lỗi, `verifyNoInteractions(audit)` sẽ **quá chặt**. Lúc đó nên verify riêng method bị cấm và method được phép.

Đừng thêm `verifyNoMoreInteractions(repository, audit)` chỉ để “khóa” toàn bộ implementation khi hợp đồng cho phép logging hoặc các thao tác phụ khác.

## 14. ArgumentCaptor có bắt buộc trong test này không?

Không. Với đối số đơn giản, `verify(audit).profileViewed("C-42")` thường dễ đọc nhất.

Nhưng nếu muốn thực hành `ArgumentCaptor` để kiểm tra dữ liệu **sau khi SUT chạy**, có thể viết:

```java
import org.mockito.ArgumentCaptor;

@Test
void captureIdTruyenSangAudit() {
    when(repository.findById("C-42"))
            .thenReturn(Optional.of(new CustomerRow(
                    "C-42", "Lan Nguyen", "lan@example.test")));

    service.findProfile("C-42");

    ArgumentCaptor<String> idCaptor =
            ArgumentCaptor.forClass(String.class);
    verify(audit).profileViewed(idCaptor.capture());

    assertEquals("C-42", idCaptor.getValue());
}
```

Ví dụ này kiểm tra cùng hợp đồng với verify literal. `ArgumentCaptor` có giá trị lớn hơn khi event chứa nhiều field, ví dụ `ProfileViewedEvent(customerId, occurredAt, actorId)`: khi ấy test có thể capture DTO rồi assert từng thuộc tính quan trọng.

**Không dùng captor làm cơ chế stubbing mặc định** để vào một nhánh. Stubbing xác định **phản hồi của repository**; captor xác minh **thứ đã được SUT gửi ra** sau Act.

## 15. Matcher phải giúp test đúng, không che bug

Đối với test tra cứu cụ thể:

```java
when(repository.findById("C-42"))
        .thenReturn(Optional.of(row));
```

thường tốt hơn:

```java
when(repository.findById(anyString()))
        .thenReturn(Optional.of(row));
```

nếu điều đang kiểm tra là service **truy vấn đúng customerId**. Matcher `anyString()` rộng hơn, có thể cho phép SUT truyền nhầm ID mà test vẫn đi qua nhánh “tìm thấy”.

Nếu có nhiều tham số và cần matcher cho một tham số:

```java
// API minh họa riêng; không thuộc CustomerRepository của ví dụ chính.
when(searchPort.lookup(eq("C-42"), anyString()))
        .thenReturn(Optional.of(row));
```

Khi một lời gọi Mockito dùng matcher, hãy dùng matcher cho **tất cả tham số** trong lời gọi ấy (như `eq(...)` cho giá trị cố định). Đoạn trên giả định một `searchPort.lookup(String, String)` có kiểu trả `Optional<CustomerRow>`; không được dán nó vào class test chính khi chưa khai báo port tương ứng.

Ở nhánh “không tìm thấy”, đôi khi muốn test **nhiều ID khác nhau**:

```java
when(repository.findById(anyString()))
        .thenReturn(Optional.empty());
```

Điều này có thể hợp lý cho test kiểm chứng “mọi ID cú pháp hợp lệ nhưng không có bản ghi”. Tuy vậy, hãy **verify ID thực tế** được truyền nếu tính đúng đắn của ID là một phần hợp đồng.

## 16. thenAnswer khi cần phản hồi khác nhau theo ID

Nếu một test cần tra cứu nhiều khách hàng trong **cùng một lượt chạy**, có thể dùng một Answer đơn giản đọc tham số:

```java
java.util.Map<String, CustomerRow> rows = java.util.Map.of(
        "C-42", new CustomerRow(
                "C-42", "Lan Nguyen", "lan@example.test"),
        "C-43", new CustomerRow(
                "C-43", "Minh Tran", "minh@example.test"));

when(repository.findById(anyString()))
        .thenAnswer(invocation -> {
            String id = invocation.getArgument(0, String.class);
            return Optional.ofNullable(rows.get(id));
        });

assertEquals(
        Optional.of(new CustomerProfile(
                "C-42", "Lan Nguyen", "lan@example.test")),
        service.findProfile("C-42"));

assertTrue(service.findProfile("C-404").isEmpty());
```

Trong đoạn này:

- `getArgument(0, String.class)` đọc ID thực của lời gọi.
- `Map.get(id)` trả bản ghi hoặc `null`.
- `Optional.ofNullable(rows.get(id))` tạo `Optional.of(row)` khi có dữ liệu và `Optional.empty()` khi vắng.
- Các assertion chạy **service thật**, không phải chỉ kiểm tra hành vi Map hoặc mock.

**Chỉ nên dùng Answer nếu phản hồi động làm test rõ hơn.** Với một ID tìm thấy và một ID không tìm thấy, hai stubbing tường minh thường đơn giản hơn. Khi tập dữ liệu phức tạp hoặc cần trạng thái thay đổi, fake in-memory có thể dễ bảo trì hơn một lambda dài.

## 17. Fake in-memory: thay cho nhiều stubbing rời rạc

Khi logic tra cứu cần nhiều khóa và trạng thái, có thể viết một fake thật sự lưu dữ liệu trong memory:

```java
import java.util.HashMap;
import java.util.Map;
import java.util.Optional;

final class InMemoryCustomerRepository implements CustomerRepository {
    private final Map<String, CustomerRow> rows = new HashMap<>();

    void put(CustomerRow row) {
        rows.put(row.id(), row);
    }

    @Override
    public Optional<CustomerRow> findById(String id) {
        return Optional.ofNullable(rows.get(id));
    }
}
```

Test có thể tạo:

```java
InMemoryCustomerRepository fake = new InMemoryCustomerRepository();
fake.put(new CustomerRow(
        "C-42", "Lan Nguyen", "lan@example.test"));

ProfileAudit audit = mock(ProfileAudit.class);
CustomerProfileService service =
        new CustomerProfileService(fake, audit);

assertTrue(service.findProfile("C-42").isPresent());
assertTrue(service.findProfile("C-404").isEmpty());
```

**Trade-off:**

- Mock/stub: rất tốt khi chỉ cần vài phản hồi cố định và muốn kiểm tra một số lời gọi.
- Fake: tốt khi cần tra cứu nhiều bản ghi, thêm/xóa hoặc mô phỏng state ổn định.
- Integration test: cần thiết nếu muốn kiểm tra SQL, constraints, serialization và transaction của repository thật.

Fake in-memory **không tự động chứng minh database thật có cùng semantics**. Ví dụ behavior khi trùng khóa, collation hoặc transaction có thể khác. Hãy giữ fake đơn giản và viết contract/integration tests cho adapter quan trọng.

## 18. Lập ma trận test theo dữ liệu đầu vào và dữ liệu trả về

Một bảng quyết định giúp tránh bỏ sót nhánh:

| Input | Repository | Kết quả | Audit thành công |
| --- | --- | --- | --- |
| `"C-42"` | Hàng hợp lệ | `Optional.of(profile)` | 1 lần |
| `"C-404"` | `Optional.empty()` | `Optional.empty()` | Không |
| `null` | Không gọi | `IllegalArgumentException` | Không |
| `""` | Không gọi | `IllegalArgumentException` | Không |
| `"  "` | Không gọi | `IllegalArgumentException` | Không |
| `"C-42"` | Hàng thiếu tên | `InvalidCustomerDataException` | Không |
| `"C-42"` | Hàng thiếu email | `InvalidCustomerDataException` | Không |
| `"C-42"` | Hàng sai ID | `InvalidCustomerDataException` | Không |
| `"C-42"` | `null` thay `Optional` | `IllegalStateException` | Không |
| `"C-42"` | Ném exception | Lỗi được giữ hoặc ánh xạ rõ | Không |

Đây là **mẫu coverage có chủ đích**, không cần một test hoàn toàn giống nhau cho mỗi dòng nếu có thể gom bằng `@ParameterizedTest` mà test vẫn dễ đọc. Tuy nhiên, tránh một test “siêu tổng hợp” nhiều nhánh khiến khi fail khó biết dữ liệu nào gây lỗi.

### Thiết kế dữ liệu biên

- Đầu vào `"C-42"`: hợp lệ.
- Đầu vào `""`/`"   "`: không hợp lệ.
- Tên `"Lan Nguyen"`: hợp lệ.
- Tên `"  Lan Nguyen  "`: hợp lệ, được trim theo hợp đồng.
- Tên `null`/`""`/`"   "`: hỏng.
- Email `"lan@example.test"`: không rỗng, hợp lệ theo **quy tắc tối thiểu của ví dụ**.
- Email `" "` hoặc `null`: hỏng.
- ID của hàng không bằng ID truy vấn: hỏng, dù các trường còn lại hợp lệ.

**Cẩn thận:** `String.isBlank()` xử lý whitespace theo định nghĩa Java; nếu domain còn yêu cầu ID theo regex, chuẩn hóa chữ hoa/chữ thường hoặc email đúng RFC, hãy bổ sung test tương ứng và tránh dùng matcher quá rộng.

## 19. Strict stubbing làm test kịch bản rõ hơn

`MockitoExtension` thường dùng strict stubbing để phát hiện lời khai báo stub không được sử dụng hoặc mismatch đối số. Điều này đặc biệt hữu ích cho các kịch bản validation sớm.

### Anti-pattern: stub mọi nhánh trong @BeforeEach

```java
@BeforeEach
void setUp() {
    service = new CustomerProfileService(repository, audit);
    when(repository.findById("C-42"))
            .thenReturn(Optional.empty());
}
```

Test input `null` sẽ không gọi repository. Stubbing này có thể gây `UnnecessaryStubbingException` sau khi test kết thúc, vì nó không được dùng.

### Cách làm tốt

```java
@BeforeEach
void setUp() {
    service = new CustomerProfileService(repository, audit);
}

@Test
void khongTimThay() {
    when(repository.findById("C-404"))
            .thenReturn(Optional.empty());
    assertTrue(service.findProfile("C-404").isEmpty());
}
```

Trong mỗi test chỉ tạo **stubbing phục vụ nhánh đang kiểm tra**. Nếu mismatch xuất hiện, trước tiên hãy hỏi service có truyền đúng ID không, thay vì thay literal bằng `anyString()` để làm test xanh.

`lenient()` có chỗ đứng khi một stubbing dùng chung không thể tách hợp lý, nhưng không nên bật chế độ lenient trên toàn bộ lớp test chỉ để bỏ qua fixture dư thừa.

## 20. Sai lầm phổ biến khi mô phỏng tìm kiếm

| Sai lầm | Vì sao nguy hiểm | Cách sửa |
| --- | --- | --- |
| Không stub not-found, dựa vào Mockito tự trả `Optional.empty()` | Test có thể xanh nhờ default answer, không biểu đạt kịch bản | Stub `Optional.empty()` tường minh |
| Dùng `thenReturn(null)` để mô phỏng không tìm thấy | Vi phạm hợp đồng method trả `Optional` | Dùng `Optional.empty()` |
| Dùng `Optional.of(null)` | Ném NPE ngay lúc Arrange | Dùng `Optional.empty()` hoặc bản ghi cụ thể |
| Dùng `Optional.empty()` cho hàng dữ liệu hỏng | Không hề chạy validation bản ghi | Trả `Optional.of(invalidRow)` |
| Coi mọi repository exception là not-found | Có thể che outage hoặc lỗi dữ liệu | Phân loại lỗi dependency riêng |
| Chỉ `verify(repository).findById(...)` | Không chứng minh kết quả mapping/validation | Thêm `assertEquals`/`assertThrows` |
| Mock cả `CustomerProfileService` | Business logic không chạy | Dùng service thật, mock repository/audit |
| `anyString()` cho mọi truy vấn | Có thể che ID bị truyền sai | Dùng literal/`eq` hoặc verify ID |
| Gọi `actual.get()` trước kiểm tra | Test fail bằng `NoSuchElementException` khó hiểu | So sánh `Optional.of(expected)` hoặc `isPresent` rồi kiểm tra |
| Ghi audit cả khi dữ liệu hỏng | Công bố thành công giả | Verify không có audit khi lỗi |
| Dùng `verifyNoInteractions(repository)` ở nhánh not-found | Nhầm với nhánh invalid input | Not-found **phải gọi** repository |
| Stub trong setup chung, nhiều test không dùng | Bị strict stubbing cảnh báo, fixture khó đọc | Stub trong từng method |
| `verifyNoMoreInteractions` ở mọi nơi | Test dễ vỡ khi thêm hoạt động hợp lệ | Chỉ cấm tương tác theo hợp đồng |
| Dùng dữ liệu trùng nhau cho mọi nhánh | Không phát hiện nhầm ID/kết quả | Dùng dữ liệu đối lập và bản ghi sai có chủ đích |
| Chỉ test found/not-found, bỏ trường hợp corrupted data | Lỗi dữ liệu không được bảo vệ | Thêm test bản ghi thiếu trường hoặc không khớp ID |

**Khi một test đỏ**, phân biệt lỗi xảy ra ở đâu:

1. **Arrange:** `Optional.of(null)`, dữ liệu test sai, hoặc stubbing sai.
2. **Act:** service ném sai exception, gọi sai ID hoặc chạy nhánh sai.
3. **Assert:** output/mapping không đúng.
4. **Verify:** thiếu hoặc thừa tác dụng phụ.
5. **Teardown/strictness:** có stub không dùng hoặc mismatch do cấu hình.

Đọc lỗi gốc trước khi thay matcher hay chuyển `@Mock` sang spy.

## 21. Kiểm chứng nghiệp vụ thay vì khóa chi tiết triển khai

Một test tốt nên **thất bại khi nghiệp vụ sai**, nhưng **không thất bại chỉ vì refactor vô hại**.

| Thay đổi production | Test nên thất bại? | Lý do |
| --- | --- | --- |
| Service ngừng kiểm tra email rỗng trên bản ghi tìm thấy | **Có** | Có thể trả hồ sơ hỏng |
| Service gửi audit khi không tìm thấy | **Có** | Vi phạm hợp đồng tác dụng phụ |
| Service gọi repository trước khi từ chối ID rỗng | **Có** | Vi phạm validation sớm |
| Service trả `Optional.empty()` khi repository báo lỗi | **Có** nếu hợp đồng cấm | Che hạ tầng lỗi |
| Service đổi helper trim tên/email nhưng output vẫn như cũ | **Không** | Logic nội bộ thay, hợp đồng giữ |
| Service đổi thứ tự hai phép validation cùng kết quả, không có tác dụng phụ | **Không nhất thiết** | Không cần khóa thứ tự nội bộ |
| Repository được thay từ JDBC sang HTTP adapter | **Không** cho unit test service | Service chỉ biết `CustomerRepository` |
| Thêm metric độc lập không bị cấm | **Không nhất thiết** | Không dùng `verifyNoMoreInteractions` rộng |

Một cách kiểm tra sức mạnh của suite là tưởng tượng **mutation**:

- Xóa dòng `if (result.isEmpty()) return Optional.empty();`.
- Bỏ validation `row.email().isBlank()`.
- Gọi `audit.profileViewed(...)` trước validation.
- Thay `repository.findById(customerId)` bằng một ID cố định.
- Đổi exception repository thành empty.

Test nên có ít nhất một assertion/verification phát hiện từng mutation **nếu** nó vi phạm hợp đồng. Đây là cách đánh giá chất lượng test tốt hơn việc đếm số dòng `verify(...)`.

## 22. Bài tập thực hành: kiểm thử tra cứu đơn hàng

Cho interface và model:

```java
record OrderRow(
        String orderId,
        String buyerEmail,
        long amountVnd) {
}

interface OrderRepository {
    Optional<OrderRow> findById(String orderId);
}

interface OrderReadAudit {
    void orderRead(String orderId);
}

record OrderView(
        String orderId,
        String buyerEmail,
        long amountVnd) {
}
```

Hãy viết `OrderQueryService.find(String orderId)` nhận repository và audit qua constructor, trả `Optional<OrderView>` theo hợp đồng:

1. `orderId` là `null`, rỗng hoặc chỉ whitespace → `IllegalArgumentException` và không gọi bất kỳ port nào.
2. `OrderRepository.findById(...)` trả `Optional.empty()` → trả `Optional.empty()`, không gọi audit.
3. Trả `Optional.of(row)` hợp lệ (ID trùng, email không blank, `amountVnd > 0`) → trả `Optional.of(view)` và gọi `orderRead(orderId)` một lần.
4. Trả hàng có `amountVnd <= 0`, email blank hoặc ID sai → ném `InvalidOrderDataException`, không gọi audit.
5. Repository ném lỗi → không đổi thành “không tìm thấy”; không gọi audit.
6. Repository trả `null` thay `Optional` → fail-fast theo chính sách của bạn, không báo “không tìm thấy”.

### Các bài test cần có

- **Found:** stub `findById("O-7")` trả một `OrderRow` hợp lệ, assert đầy đủ `OrderView` và verify audit.
- **Not found:** stub `findById("O-404")` trả `Optional.empty()`, assert empty và không audit.
- **Invalid input:** `@ParameterizedTest` cho `null`, `""` và `" "`; verify không tương tác với repository/audit.
- **Invalid row:** `@MethodSource` cho số tiền `0`, số tiền âm, email blank và ID không khớp; assert exception và không audit.
- **Dependency error:** stub `thenThrow(...)` và xác nhận ngoại lệ/ánh xạ lỗi phù hợp.
- **Null Optional:** kiểm tra cách service phát hiện dependency vi phạm hợp đồng.

### Câu hỏi tự kiểm tra

1. Vì sao `Optional.empty()` khác `null` từ method trả `Optional<T>`?
2. Vì sao cần mock **repository**, nhưng không mock class chứa logic `OrderQueryService`?
3. `verifyNoInteractions(repository)` hợp lý ở nhánh nào, và sai ở nhánh nào?
4. Nếu một bản ghi tồn tại nhưng amount bằng 0, bạn nên stub `Optional.empty()` hay `Optional.of(invalidRow)` để kiểm tra validation?
5. `@MethodSource` giúp ích gì khi nhiều bản ghi sai phải có cùng kết quả?
6. Nếu gọi repository đúng nhưng ánh xạ sai email, verification nào **không đủ** và assertion nào sẽ bắt lỗi?
7. Khi danh sách dữ liệu kiểm thử lớn, lúc nào fake in-memory rõ ràng hơn nhiều stubbing?

## 23. Checklist trước khi hoàn thành một bài test tra cứu

Hãy tự rà soát:

1. **Kịch bản được đặt tên theo kết quả nghiệp vụ**, không phải theo API Mockito?
2. **Input hợp lệ/không hợp lệ được tách rõ**?
3. **Not-found được stub tường minh** bằng `Optional.empty()`?
4. **Found được stub bằng bản ghi phù hợp** và có assertion trên DTO sau mapping?
5. **Corrupted row thực sự được trả về** để chạy validation, không bị trá hình thành empty?
6. **Dependency error có đường đi riêng**, không bị nuốt?
7. **Các port không đáng gọi** được kiểm chứng phủ định ở nhánh invalid/not-found?
8. **Mock chỉ thay dependency**, còn service thật được gọi ở Act?
9. **Không có stub chung dư thừa**, không dùng matcher quá rộng?
10. **Test phản ánh hợp đồng**, không bắt buộc thứ tự các thao tác không liên quan?

Nếu một câu hỏi chưa có lời giải rõ, hãy xác định lại hợp đồng nghiệp vụ hoặc bổ sung một test nhỏ đúng nhánh, thay vì tăng độ phức tạp của mock.

## 24. Tổng kết

Trong kiểm thử nghiệp vụ, **tìm thấy**, **không tìm thấy** và **dữ liệu không hợp lệ** là những kịch bản khác nhau và phải được mô phỏng bằng dữ liệu khác nhau. `Optional.of(validRow)` đưa service vào nhánh thành công; `Optional.empty()` kích hoạt nhánh không tìm thấy; `Optional.of(invalidRow)` buộc service chạy validation dữ liệu đã lưu. Đầu vào sai nên bị chặn trước I/O, còn exception hoặc `null` từ repository là **lỗi phụ thuộc/hợp đồng**, không phải không tìm thấy.

Mockito cung cấp `when(...).thenReturn(...)`, `thenThrow(...)` và `verify(...)` để tạo các nhánh có kiểm soát. JUnit 5 cung cấp `assertEquals`, `assertThrows` và parameterized tests để khẳng định kết quả. Kết hợp chúng trên **SUT thật**, với assertion đầu ra và kiểm chứng tác dụng phụ vừa đủ, sẽ tạo bộ test vừa bắt được bug nghiệp vụ vừa bền khi thay đổi adapter hoặc refactor code.
