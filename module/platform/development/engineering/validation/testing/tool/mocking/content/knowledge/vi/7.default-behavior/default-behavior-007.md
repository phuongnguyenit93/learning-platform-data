# Phân biệt không khai báo hành vi với khai báo trả về `null`

## 1. Hai cách tạo cùng một kết quả, nhưng khác ý nghĩa trong unit test

Với Mockito, khi tạo `mock(...)` mà **không cấu hình lời gọi**, Mockito vẫn phải trả về một giá trị phù hợp với kiểu dữ liệu của phương thức. Giá trị đó được quyết định bởi *default answer* của mock. Với cấu hình mặc định thông dụng (`RETURNS_DEFAULTS`), một phương thức trả về đối tượng nghiệp vụ như `Customer` thường nhận `null`.

Ngược lại, khi viết `when(repository.findById("C-1")).thenReturn(null)`, ta đang **chủ động khai báo một phản hồi** cho lời gọi khớp điều kiện. Trong trường hợp cụ thể này, kết quả mà code đang kiểm thử (SUT) nhận được cũng có thể là `null`, nhưng ý nghĩa test và tác dụng của cơ chế stubbing khác nhau.

```java
CustomerRepository repository = mock(CustomerRepository.class);

// Không stub: Mockito dùng default answer.
Customer a = repository.findById("C-1"); // Thường là null.

// Stub rõ một tình huống nghiệp vụ: khách hàng C-1 không tồn tại.
when(repository.findById("C-1")).thenReturn(null);
Customer b = repository.findById("C-1"); // null do stub được khai báo.
```

Trong ví dụ này, `CustomerRepository` là interface có phương thức `Customer findById(String id)` và `Customer` là kiểu dữ liệu nghiệp vụ. **Không thể nhìn riêng hai giá trị `a` và `b` để biết giá trị nào đến từ stub.** Muốn hiểu sự khác nhau, phải xét cách mock được cấu hình, tham số lời gọi và hợp đồng của phương thức.

## 2. Cơ chế trả về mặc định của Mockito

Một mock tạo bằng `mock(CustomerRepository.class)` thường dùng default answer `Answers.RETURNS_DEFAULTS`, trừ khi bạn thay cấu hình bằng `withSettings().defaultAnswer(...)` hoặc một cách thiết lập khác.

Với Mockito hiện đại, các phản hồi phổ biến khi **chưa có stubbing khớp** là:

| Kiểu trả về của phương thức | Giá trị mặc định thường gặp | Điều dễ hiểu sai |
| --- | --- | --- |
| `Customer`, một đối tượng nghiệp vụ | `null` | Test có thể đi vào nhánh "không tìm thấy" dù quên stub |
| `boolean` / `Boolean` | `false` | Không đồng nghĩa hệ thống thật đã trả lời "không tồn tại" |
| `int`, `long` và các kiểu số nguyên thủy | `0` hoặc `0L` tương ứng | Có thể che lỗi thiếu giá trị tồn kho hoặc số lượng |
| `List<Customer>`, `Set<Customer>` và một số collection thông dụng | Collection rỗng | Không nên giả định thiếu stub sẽ tạo `null` |
| `Optional<Customer>` | `Optional.empty()` | Khác hẳn với một stub cố ý trả `null` cho `Optional` |
| `void` | Không làm gì | Không có nghĩa tác vụ gửi email/ghi database đã xảy ra thật |

Đây là **hành vi của test double**, không phải quy tắc của hệ thống thật. Một mock được cấu hình bằng `RETURNS_SMART_NULLS`, `RETURNS_DEEP_STUBS` hoặc một `Answer` tự định nghĩa có thể phản hồi khác. Vì thế, không nên xây dựng ý nghĩa nghiệp vụ của test chỉ từ việc Mockito ngầm trả một giá trị thuận tiện.

### Sơ đồ lựa chọn phản hồi

```mermaid
flowchart TD
    A[SUT gọi phương thức trên mock] --> B{Có stubbing khớp lời gọi?}
    B -->|Có| C[Trả lời theo thenReturn / thenThrow / Answer]
    B -->|Không| D[Áp dụng default answer của mock]
    C --> E[SUT xử lý kết quả]
    D --> E
```

**Điểm mấu chốt:** `thenReturn(null)` là một cấu hình cho một lời gọi cụ thể; còn không khai báo gì khiến Mockito tự tìm câu trả lời mặc định theo kiểu trả về và thiết lập của mock.

## 3. Ví dụ Java tự chứa: tra cứu khách hàng

Giả sử một dịch vụ hiển thị tên khách hàng. Hợp đồng **cũ** của repository là `findById(id)` trả về `null` khi không tồn tại. Trong thiết kế mới, `Optional<Customer>` thường diễn đạt trạng thái không tìm thấy rõ hơn; ta sẽ quay lại lựa chọn đó ở phần sau.

Ví dụ dùng Java 17, JUnit Jupiter và Mockito. Từng khai báo `public` được đặt ở file `.java` cùng tên trong package `com.example.customer`.

### 3.1. Model và repository

```java
// Customer.java
package com.example.customer;

public record Customer(String id, String name) {}
```

```java
// CustomerRepository.java
package com.example.customer;

import java.util.List;
import java.util.Optional;

public interface CustomerRepository {
    // Hợp đồng ví dụ: trả null khi không tìm thấy khách hàng.
    Customer findById(String id);

    // Các phương thức bổ sung để quan sát các default answer khác.
    List<Customer> findActive();
    Optional<Customer> findOptionalById(String id);
    long countActive();
    boolean existsById(String id);
}
```

### 3.2. SUT: `CustomerDisplayService`

```java
// CustomerDisplayService.java
package com.example.customer;

import java.util.Objects;

public final class CustomerDisplayService {
    private final CustomerRepository repository;

    public CustomerDisplayService(CustomerRepository repository) {
        this.repository = Objects.requireNonNull(repository, "repository");
    }

    public String displayName(String customerId) {
        if (customerId == null || customerId.isBlank()) {
            throw new IllegalArgumentException("customerId is required");
        }

        Customer customer = repository.findById(customerId);
        return customer == null ? "Khách chưa xác định" : customer.name();
    }
}
```

Lớp nghiệp vụ chỉ cần interface `CustomerRepository`, vì thế unit test có thể tiêm mock qua constructor và kiểm tra logic mà không truy cập database.

## 4. So sánh trực tiếp hai test JUnit

Giả sử `@ExtendWith(MockitoExtension.class)` được dùng để khởi tạo trường `@Mock`. Với ví dụ này, test **chưa cấu hình** và test **cấu hình trả `null`** đều có thể vượt qua assertion về chuỗi dự phòng:

```java
// CustomerDisplayServiceTest.java
package com.example.customer;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class CustomerDisplayServiceTest {
    @Mock CustomerRepository repository;

    @Test
    void noStubCanAccidentallyPassMissingCustomerScenario() {
        CustomerDisplayService service = new CustomerDisplayService(repository);

        // Không sắp đặt dữ liệu nào cho findById("C-1").
        assertEquals("Khách chưa xác định", service.displayName("C-1"));
    }

    @Test
    void explicitNullDocumentsMissingCustomerScenario() {
        when(repository.findById("C-1")).thenReturn(null);
        CustomerDisplayService service = new CustomerDisplayService(repository);

        assertEquals("Khách chưa xác định", service.displayName("C-1"));
    }

    @Test
    void existingCustomerUsesStubbedValue() {
        when(repository.findById("C-1"))
                .thenReturn(new Customer("C-1", "Lan"));
        CustomerDisplayService service = new CustomerDisplayService(repository);

        assertEquals("Lan", service.displayName("C-1"));
    }
}
```

Hãy đọc tên các test và phần **Arrange**:

- Test `noStubCanAccidentallyPassMissingCustomerScenario` được đưa ra như một **tình huống cảnh báo**. Assertion thành công nhờ mock mặc định trả `null`; người viết test có thể vô tình bỏ quên dữ liệu test và vẫn thấy màu xanh.
- Test `explicitNullDocumentsMissingCustomerScenario` nói rõ tình huống **khách hàng C-1 vắng mặt** theo hợp đồng repository. Đó là dữ liệu gián tiếp có chủ đích.
- Test `existingCustomerUsesStubbedValue` minh họa chiều ngược lại: nếu thiếu stubbing, nó sẽ nhận `null`, trả chuỗi dự phòng và thất bại thay vì hiển thị tên khách hàng.

**Về kết quả runtime:** Trong cấu hình `RETURNS_DEFAULTS`, nếu cùng một lời gọi `findById("C-1")` trả `null` ở cả hai trường hợp, SUT không nhận được một dấu hiệu nào cho biết `null` là mặc định hay được cấu hình. Mockito ghi nhận lời gọi của mock ở cả hai trường hợp. Sự khác nhau nằm ở cách test chuẩn bị tình huống và ở cơ chế quản lý stubbing.

## 5. `thenReturn(null)` chỉ áp dụng khi lời gọi khớp

Một stub có thể ràng buộc với đối số cụ thể:

```java
CustomerRepository repository = org.mockito.Mockito.mock(CustomerRepository.class);
org.mockito.Mockito.when(repository.findById("C-1")).thenReturn(null);

Customer first = repository.findById("C-1");  // Theo stub: null.
Customer second = repository.findById("C-2"); // Không có stub khớp: mặc định null.
```

Trong đoạn trên, hai lần gọi trả `null` nhưng có **nguồn phản hồi khác nhau**. Lời gọi cho `"C-2"` vẫn chưa được cấu hình. Không nên suy luận rằng một câu lệnh `thenReturn(null)` áp dụng cho mọi giá trị `id`.

Nếu yêu cầu không quan tâm định danh và muốn một phản hồi chung cho mọi mã khách hàng không-null, có thể dùng matcher:

```java
import static org.mockito.ArgumentMatchers.anyString;

when(repository.findById(anyString())).thenReturn(null);
```

Tuy nhiên, dùng `anyString()` quá rộng có thể che lỗi SUT truyền sai ID. Khi ID quan trọng đối với nghiệp vụ, dùng đối số cụ thể `"C-1"` hoặc `eq("C-1")` giúp diễn đạt kỳ vọng chính xác hơn.

**Lưu ý về strict stubbing:** Khi sử dụng `MockitoExtension` với strict stubs mặc định, gọi bằng đối số khác stub đã khai báo có thể bị phát hiện là stubbing argument mismatch (`PotentialStubbingProblem`) trong một số tình huống. Vì vậy, đoạn ví dụ trên dùng mock tạo thủ công, không đặt trong ngữ cảnh extension nghiêm ngặt. Không nên phụ thuộc vào việc "sai tham số vẫn rơi về null" để kiểm thử; hãy cấu hình đúng dữ liệu và để cơ chế strictness hỗ trợ phát hiện sai sót.

## 6. Với `List`, `Optional` và primitive, sự khác biệt rõ hơn

Không phải mọi lời gọi chưa stub đều trả `null`. Đây là lý do quan trọng để phân biệt **không khai báo** với **cố ý trả `null`**:

```java
CustomerRepository repository = org.mockito.Mockito.mock(CustomerRepository.class);

// Với default answer thông dụng của Mockito hiện đại:
repository.findActive();                 // Danh sách rỗng, không phải null.
repository.findOptionalById("C-1");     // Optional.empty().
repository.countActive();                // 0L.
repository.existsById("C-1");           // false.

// Cố ý ghi đè phản hồi mặc định bằng null:
org.mockito.Mockito.when(repository.findActive()).thenReturn(null);
org.mockito.Mockito.when(repository.findOptionalById("C-1"))
        .thenReturn(null);

repository.findActive();                 // null.
repository.findOptionalById("C-1");     // null, KHÔNG phải Optional.empty().
```

Nếu SUT gọi `findActive().size()`, default list rỗng có thể cho kết quả `0`, còn stub `thenReturn(null)` gây `NullPointerException`. Với phương thức trả `Optional<Customer>`, `null` vi phạm mục đích của `Optional`: biểu diễn khả năng thiếu giá trị bằng `Optional.empty()`.

Ưu tiên mô phỏng hợp đồng đúng kiểu dữ liệu:

```java
when(repository.findActive()).thenReturn(java.util.List.of());
when(repository.findOptionalById("C-1"))
        .thenReturn(java.util.Optional.empty());
when(repository.countActive()).thenReturn(0L);
when(repository.existsById("C-1")).thenReturn(false);
```

Những câu lệnh trên có thể bằng giá trị mặc định hiện tại, nhưng giúp trình bày rõ ý định kiểm thử khi chúng thật sự cần thiết. Không nên thêm stubbing cho mọi phương thức mà SUT không gọi, vì chúng khiến setup nhiễu và có thể bị cảnh báo là không sử dụng.

Đối với primitive như `int` hoặc `boolean`, **`null` không phải giá trị hợp lệ của kiểu trả về**. Không dùng `thenReturn(null)` để biểu diễn trạng thái "không có" trên những phương thức đó; thay vào đó, thiết kế hợp đồng bằng `Optional`, kiểu đối tượng phù hợp hoặc exception nếu nghiệp vụ cần phân biệt giữa thiếu dữ liệu và giá trị `0`/`false`.

## 7. Strict stubbing, `verify` và nguy cơ test xanh giả

`MockitoExtension` thường áp dụng strict stubbing. Khi khai báo một phản hồi nhưng không có lời gọi nào dùng đến, Mockito có thể báo `UnnecessaryStubbingException`:

```java
@Test
void invalidIdDoesNotUseRepository() {
    // Stubbing này thừa: SUT ném exception trước khi gọi repository.
    when(repository.findById("C-1")).thenReturn(null);

    CustomerDisplayService service = new CustomerDisplayService(repository);
    assertThrows(IllegalArgumentException.class,
            () -> service.displayName(" "));
}
```

Ví dụ cần `import static org.junit.jupiter.api.Assertions.assertThrows;` nếu ghép vào class test ở mục 4. Trong một test thực tế, **hãy xóa câu `when(...)` thừa**. Mockito không có stubbing để đánh giá nếu bạn hoàn toàn không khai báo gì; vì thế strictness không thể tự biết bạn đã **quên** chuẩn bị một tình huống trả `null`.

`verify(repository).findById("C-1")` chỉ xác minh SUT đã gọi đúng phương thức và đối số. Nó **không phân biệt** lời gọi trả `null` nhờ default answer hay nhờ `thenReturn(null)`. Cũng không cần thêm `verify(...)` cho mọi test chỉ để xác minh một chi tiết đã được chứng minh đầy đủ bằng kết quả nghiệp vụ. Chỉ xác minh tương tác khi chính việc gọi phụ thuộc là hợp đồng cần bảo đảm.

Khi muốn kiểm tra xem một mock đã được cấu hình chưa trong quá trình chẩn đoán, có thể dùng API quan sát stubbing của Mockito như `mockingDetails(repository).getStubbings()`; đó là công cụ tìm lỗi setup, **không nên biến nó thành assertion nghiệp vụ**. Test tốt nên mô tả tình huống qua dữ liệu và kết quả người dùng quan sát được.

## 8. Khi cần nhận ra ngay lời gọi chưa được stub

Với ranh giới mà mọi lời gọi phải có phản hồi xác định trong test, bạn có thể dùng **default answer tùy chỉnh** để fail-fast thay vì im lặng trả `null`:

```java
import static org.mockito.Mockito.doReturn;
import static org.mockito.Mockito.mock;

CustomerRepository repository = mock(CustomerRepository.class, invocation -> {
    throw new AssertionError(
            "Unstubbed call: " + invocation.getMethod().getName());
});

// Khi mọi lời gọi chưa được cấu hình đều ném lỗi,
// dùng doReturn(...).when(...) để tránh gọi mock khi thiết lập stub.
doReturn(null).when(repository).findById("C-1");

CustomerDisplayService service = new CustomerDisplayService(repository);
assertEquals("Khách chưa xác định", service.displayName("C-1"));
```

Nếu SUT gọi `findById("C-2")` hoặc một phương thức khác chưa được cấu hình, default answer này sẽ ném `AssertionError` và giúp phát hiện thiếu setup. Đây là một **kỹ thuật chẩn đoán có chủ đích**, không phải cấu hình phù hợp với mọi unit test. Có những test cố ý chỉ kiểm tra kết quả dù collaborator có lời gọi phụ không quan trọng; default answer quá nghiêm có thể khiến chúng dễ vỡ khi refactor.

Ngoài ra, Mockito có `RETURNS_SMART_NULLS` để hỗ trợ truy vết một số lần sử dụng đối tượng chưa được stub; nó có giới hạn theo kiểu trả về và khả năng tạo mock. Không nên xem smart null là giá trị nghiệp vụ hay giả định nó hoạt động như nhau với mọi class.

## 9. Cách chọn stubbing phù hợp với hợp đồng

| Mục tiêu của test | Cách làm khuyến nghị | Lý do |
| --- | --- | --- |
| Phải kiểm thử nhánh "khách hàng không tồn tại" với API cũ trả `null` | `when(repository.findById("C-1")).thenReturn(null)` | Diễn đạt rõ đầu vào gián tiếp mong muốn |
| Phải kiểm thử nhánh "khách hàng tồn tại" | `thenReturn(new Customer(...))` | Kiểm chứng đường chạy có dữ liệu thật |
| Phương thức có hợp đồng `Optional<Customer>` | `thenReturn(Optional.empty())` | Không phá vỡ hợp đồng `Optional` |
| Phương thức trả collection khi không có phần tử | `thenReturn(List.of())` nếu cần làm rõ kịch bản | Tránh nhầm collection rỗng với `null` |
| Dependency không tham gia đường chạy đang kiểm thử | Không cần stub | Tránh `UnnecessaryStubbingException` và setup thừa |
| Phải phát hiện mọi lời gọi chưa được cấu hình | Cân nhắc default answer fail-fast | Phát hiện thiếu dữ liệu test ngay khi gọi |
| Chỉ muốn kiểm tra output nghiệp vụ, không có yêu cầu tương tác | Assert output, không thêm verify máy móc | Test ít bị ảnh hưởng bởi refactor |

Một lưu ý thiết kế: đừng chọn `null` chỉ vì Mockito trả về mặc định như vậy. **Hợp đồng của phụ thuộc** phải quyết định ý nghĩa của `null`, danh sách rỗng, `Optional.empty()` hoặc exception. Với API mới, `Optional<Customer>` là cách thể hiện rõ trạng thái "không tìm thấy" nếu phù hợp với quy ước dự án; với API cũ có thể cần tiếp tục stub `null` để tái hiện hành vi thực tế.

## 10. Bài tập tự kiểm tra

1. **Phát hiện test xanh giả:** Xóa dòng `when(repository.findById("C-1")).thenReturn(null)` khỏi test `explicitNullDocumentsMissingCustomerScenario`. Test còn xanh không? Giải thích vì sao điều đó không chứng minh tình huống đã được thiết lập rõ.
2. **Kiểm tra giá trị không khớp stub:** Tạo `mock(CustomerRepository.class)` thủ công, chỉ stub `findById("C-1")`, sau đó gọi `findById("C-2")`. Nguồn của giá trị trả về thứ hai là gì? Kết quả sẽ thay đổi thế nào nếu default answer được thay bằng fail-fast?
3. **Phân biệt collection rỗng và `null`:** Quan sát `repository.findActive()` trên mock chưa stub rồi cấu hình `thenReturn(null)`. Nếu SUT gọi `.size()`, hai trường hợp khác nhau ra sao?
4. **Tôn trọng `Optional`:** Viết stub cho `findOptionalById("C-9")` khi không tồn tại. Vì sao `Optional.empty()` phù hợp hơn `null`?
5. **Dùng strict stubs đúng chỗ:** Viết test gọi `service.displayName(" ")` và vô tình stub repository. Quan sát stubbing thừa, rồi xóa dòng `when(...)` và chạy lại.

**Ghi nhớ:** Trong Mockito, không khai báo hành vi là để *default answer* quyết định kết quả; `thenReturn(null)` là phản hồi `null` **được sắp đặt có chủ đích cho lời gọi khớp**. Hai cách đôi khi tạo ra cùng một giá trị khi chạy, nhưng không có cùng ý nghĩa trong thiết kế test. Hãy bám vào hợp đồng của dependency, khai báo những đầu vào gián tiếp quan trọng và loại bỏ stubbing không liên quan để tránh test xanh giả hoặc dễ vỡ.
