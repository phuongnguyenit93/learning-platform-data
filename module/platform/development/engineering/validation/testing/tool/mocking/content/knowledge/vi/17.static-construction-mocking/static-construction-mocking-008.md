# Kiểm tra danh sách `constructed` và các tương tác liên quan trong Mockito

## 1. Khi đối tượng được tạo bằng `new` ngay trong SUT

Trong unit test Java, cách cô lập phụ thuộc được ưu tiên là truyền collaborator qua constructor hoặc một factory. Tuy nhiên, nhiều đoạn mã legacy tự tạo đối tượng bằng `new` trong phương thức nghiệp vụ. Khi đó test không dễ truyền một mock có sẵn vào đúng vị trí.

Ví dụ, một dịch vụ cần tạo hai bộ kết xuất biên nhận độc lập cho hai ngôn ngữ:

```java
ReceiptRenderer vi = new ReceiptRenderer("vi");
ReceiptRenderer en = new ReceiptRenderer("en");

String vietnamese = vi.render(orderId);
String english = en.render(orderId);
```

Ta muốn kiểm tra **đã tạo những instance nào**, **đã truyền tham số khởi tạo nào**, và **mỗi instance nhận lời gọi `render(...)` nào**, mà không cần thực thi thuật toán kết xuất hay phụ thuộc hạ tầng thật.

Mockito cung cấp **constructor mocking** bằng `mockConstruction(...)`. Khác với mocking một đối tượng đã có, API này tạm thời chặn những lần tạo instance phù hợp bằng `new`, trả về các mock và lưu chúng trong danh sách:

```java
try (MockedConstruction<ReceiptRenderer> construction =
        Mockito.mockConstruction(ReceiptRenderer.class)) {

    // Các lần new ReceiptRenderer(...) trong scope tạo ra mock.
    List<ReceiptRenderer> created = construction.constructed();
}
```

**Điểm chính của bài:** `constructed()` giúp ta kiểm tra **những mock được tạo trong phạm vi constructor mocking**, nhưng **không tự chứng minh** các phương thức nghiệp vụ đã được gọi. Sau khi lấy từng mock trong danh sách, dùng `verify(...)` để kiểm chứng tương tác trên đúng instance đó.

Trong chương **Static và khởi tạo** của module test double/Mockito, đây là kỹ thuật hữu ích để xử lý mã chưa thể refactor. Không nên dùng nó như lựa chọn mặc định cho mọi class có constructor.

## 2. Phân biệt ba loại quan sát

| Điều muốn biết | Mockito API | Ý nghĩa |
| --- | --- | --- |
| Có bao nhiêu instance đã được tạo trong scope? | `construction.constructed().size()` | Đếm các **mock được tạo** bởi constructor mocking |
| Instance nào được tạo trước, sau? | `construction.constructed().get(index)` | Danh sách theo **thứ tự tạo** |
| Constructor nhận argument nào? | `context.arguments()` | Quan sát giá trị tham số của từng lần tạo |
| Đây là lần tạo thứ mấy? | `context.getCount()` | Thứ tự đếm trong context (lần đầu là 1) |
| Đã gọi method gì trên instance cụ thể? | `verify(created.get(index)).method(...)` | Kiểm chứng invocation của **mock đó** |
| Method của mock sẽ trả gì? | `when(mock.method(...)).thenReturn(...)` trong initializer | **Stub** phản hồi, không phải verification |

Ba câu hỏi khác nhau thường bị nhầm:

1. **Khởi tạo:** SUT có thực hiện `new ReceiptRenderer(...)` không?
2. **Stubbing:** Khi SUT gọi `render(...)` trên mock, mock trả gì?
3. **Verification:** SUT đã thực sự gọi `render(...)` trên instance nào, với đối số gì, bao nhiêu lần?

Danh sách `constructed()` chỉ giải quyết câu hỏi (1). Để kiểm tra (2) hoặc (3), ta phải chủ động stub và verify.

```mermaid
flowchart TD
    A["Mở try-with-resources: mockConstruction"] --> B["SUT chạy và gọi new ReceiptRenderer('vi')"]
    B --> C["Mockito tạo mock #1, chạy initializer"]
    C --> D["SUT gọi new ReceiptRenderer('en')"]
    D --> E["Mockito tạo mock #2, chạy initializer"]
    E --> F["SUT gọi render(...) trên từng mock"]
    F --> G["constructed() → [mock #1, mock #2]"]
    G --> H["assert số lượng, tham số constructor"]
    H --> I["verify(mock #1), verify(mock #2)"]
    I --> J["Đóng scope để phục hồi hành vi new bình thường"]
```

## 3. Phạm vi và đặc điểm của `mockConstruction`

`MockedConstruction<T>` là một **phạm vi có thể đóng** (`AutoCloseable`). Thực hành an toàn nhất là:

```java
try (MockedConstruction<ReceiptRenderer> construction =
        Mockito.mockConstruction(ReceiptRenderer.class)) {
    // Act và Assert ở đây.
}
// Ra khỏi khối try: constructor mocking đã được đóng.
```

Các đặc điểm quan trọng:

- **Có phạm vi thời gian:** Chỉ những lần khởi tạo diễn ra trong scope đang mở mới được thay thế. Instance tạo trước scope không tự biến thành mock.
- **Có phạm vi luồng:** Constructor mocking dùng cơ chế scoped theo **thread**. Nếu SUT tạo đối tượng ở thread khác, test không được mặc nhiên trông đợi scope hiện tại sẽ chặn lời gọi đó.
- **Bỏ qua xử lý constructor thật cho object được mock:** Dù context chứa các argument đã truyền tới `new`, Mockito tạo mock thay cho instance bình thường; test này **không kiểm chứng** việc constructor thật thực thi, validation trong constructor hay side effect của constructor.
- **Có thể có nhiều instance:** Mỗi lần khởi tạo bị chặn tạo ra một mock khác nhau và được đưa vào danh sách `constructed()` theo thứ tự.
- **Không tự mock phương thức static:** `mockConstruction(...)` áp dụng cho đối tượng mới; `mockStatic(...)` và `MockedStatic<T>` là cơ chế khác dành cho static method.

Mockito 5 sử dụng inline mock maker theo mặc định trong môi trường JVM hỗ trợ; dự án dùng Mockito 4 thường cần cấu hình inline mock maker để mock constructor. Khả năng hoạt động còn phụ thuộc JVM, Java agent/instrumentation, test runner và môi trường; không giả định API sẽ hoạt động như nhau trên mọi runtime Android hoặc cấu hình giới hạn instrumentation.

## 4. Ví dụ Java hoàn chỉnh: hai renderer, hai mock được constructed

Để kết quả quan sát có ý nghĩa nghiệp vụ, đặt hợp đồng giả định:

- Với mã đơn hợp lệ, dịch vụ phải tạo **hai bộ renderer riêng**: một cho tiếng Việt (`vi`), một cho tiếng Anh (`en`).
- Mỗi renderer nhận mã đơn giống nhau qua `render(orderId)`.
- Dịch vụ trả hai chuỗi theo thứ tự tiếng Việt trước, tiếng Anh sau.
- Với mã đơn rỗng, dịch vụ phải từ chối và **không tạo** renderer nào.

Chúng ta kiểm tra cả output lẫn ranh giới tạo đối tượng. Nếu ứng dụng **không có** yêu cầu tạo hai instance riêng, chỉ cần assert output có thể tốt hơn; việc buộc `constructed().size() == 2` khi đó khiến test lệ thuộc implementation.

### 4.1. Class có constructor sẽ được mock

File `src/main/java/com/example/receipt/ReceiptRenderer.java`:

```java
package com.example.receipt;

import java.util.Objects;

public final class ReceiptRenderer {
    private final String language;

    public ReceiptRenderer(String language) {
        this.language = Objects.requireNonNull(language, "language");
        if (!language.equals("vi") && !language.equals("en")) {
            throw new IllegalArgumentException("Unsupported language");
        }
    }

    public String render(String orderId) {
        Objects.requireNonNull(orderId, "orderId");
        return language.equals("vi")
                ? "Biên nhận " + orderId
                : "Receipt " + orderId;
    }
}
```

Constructor thật xác thực ngôn ngữ và ghi vào field. Trong test dùng constructor mocking, những bước đó **không phải là code đang được kiểm thử**; chúng bị thay thế bởi hành vi tạo mock. Cần test riêng cho constructor và phương thức `render` thật nếu muốn đảm bảo logic của `ReceiptRenderer`.

### 4.2. SUT tự gọi `new`

File `src/main/java/com/example/receipt/ReceiptService.java`:

```java
package com.example.receipt;

import java.util.List;

public final class ReceiptService {
    public List<String> renderBilingual(String orderId) {
        if (orderId == null || orderId.isBlank()) {
            throw new IllegalArgumentException("orderId is required");
        }

        ReceiptRenderer vi = new ReceiptRenderer("vi");
        ReceiptRenderer en = new ReceiptRenderer("en");

        String first = vi.render(orderId);
        String second = en.render(orderId);
        return List.of(first, second);
    }
}
```

Đây là ví dụ chủ động dùng `new` trực tiếp để thực hành constructor mocking. Trong codebase dễ bảo trì, có thể tách việc tạo renderer qua factory được truyền vào SUT thay vì phải chặn constructor.

### 4.3. Test tạo hai mock và kiểm chứng từng mock

File `src/test/java/com/example/receipt/ReceiptServiceTest.java`:

```java
package com.example.receipt;

import org.junit.jupiter.api.Test;
import org.mockito.MockedConstruction;

import java.util.ArrayList;
import java.util.List;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.Mockito.mockConstruction;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

class ReceiptServiceTest {
    @Test
    void tracksConstructedRenderersAndVerifiesEachInvocation() {
        ReceiptService service = new ReceiptService();

        // Dữ liệu đọc từ constructor context.
        List<String> languages = new ArrayList<>();
        List<Integer> creationNumbers = new ArrayList<>();

        try (MockedConstruction<ReceiptRenderer> construction =
                mockConstruction(ReceiptRenderer.class, (mock, context) -> {
                    String language = (String) context.arguments().get(0);
                    languages.add(language);
                    creationNumbers.add(context.getCount());

                    // Stub phản hồi theo đối số constructor thực tế.
                    if (language.equals("vi")) {
                        when(mock.render("ORD-7"))
                                .thenReturn("Biên nhận ORD-7");
                    } else if (language.equals("en")) {
                        when(mock.render("ORD-7"))
                                .thenReturn("Receipt ORD-7");
                    } else {
                        throw new IllegalArgumentException(
                                "Unexpected renderer language: " + language);
                    }
                })) {

            // Act: chạy SUT thật bên trong phạm vi chặn new.
            List<String> actual = service.renderBilingual("ORD-7");

            // Assert output nghiệp vụ.
            assertEquals(
                    List.of("Biên nhận ORD-7", "Receipt ORD-7"),
                    actual);

            // Assert constructor call count và arguments.
            List<ReceiptRenderer> created = construction.constructed();
            assertEquals(2, created.size());
            assertEquals(List.of("vi", "en"), languages);
            assertEquals(List.of(1, 2), creationNumbers);

            // Verify tương tác trên CHÍNH mỗi instance đã constructed.
            verify(created.get(0)).render("ORD-7");
            verify(created.get(1)).render("ORD-7");
        }
    }

    @Test
    void invalidOrderDoesNotConstructAnyRenderer() {
        ReceiptService service = new ReceiptService();

        try (MockedConstruction<ReceiptRenderer> construction =
                mockConstruction(ReceiptRenderer.class)) {

            assertThrows(IllegalArgumentException.class,
                    () -> service.renderBilingual(" "));
            assertTrue(construction.constructed().isEmpty());
        }
    }
}
```

Không cần `MockitoExtension` trong ví dụ này vì các mock được tạo bởi chính `mockConstruction(...)`, không dùng trường `@Mock` hoặc `@Captor`. Test vẫn là JUnit Jupiter với Mockito; các phụ thuộc phải có sẵn trên test classpath.

## 5. Đọc kết quả test theo từng lớp ý nghĩa

### 5.1. `constructed()` nói lên số lượng và thứ tự tạo

```java
List<ReceiptRenderer> created = construction.constructed();

assertEquals(2, created.size());
ReceiptRenderer first = created.get(0);
ReceiptRenderer second = created.get(1);
```

Danh sách này chứa hai **mock** sinh ra do hai lần `new ReceiptRenderer(...)` trong scope; không phải các renderer thật. `first` là object được tạo đầu tiên, `second` là object được tạo tiếp theo.

**Không suy ra ngôn ngữ chỉ từ chỉ số.** Test minh họa biết thứ tự từ hợp đồng; khi cần xác minh constructor argument thật, hãy đọc `context.arguments()`. Nếu SUT đảo `new ReceiptRenderer("en")` và `new ReceiptRenderer("vi")`, danh sách vẫn có hai instance, nhưng kiểm tra `languages` phải phát hiện thay đổi đó.

### 5.2. `Context.arguments()` cho biết điều đã truyền vào constructor

Trong initializer:

```java
mockConstruction(ReceiptRenderer.class, (mock, context) -> {
    String language = (String) context.arguments().get(0);
    // ... stub mock theo language.
});
```

Context giữ các argument của lần khởi tạo hiện tại. Đây là cách kiểm tra **đầu vào khởi tạo**, thay vì hy vọng getter `language()` trên một mock chưa stub tự trả dữ liệu được gán bởi constructor thật. **Constructor thật không chạy**, nên các field của mock không được khởi tạo theo luồng bình thường.

Nếu class có nhiều constructor overload, `context.constructor()` cho biết constructor nào đã được gọi về mặt cú pháp. Ví dụ trong initializer có thể kiểm tra:

```java
Class<?>[] parameterTypes =
        context.constructor().getParameterTypes();
assertArrayEquals(
        new Class<?>[] {String.class},
        parameterTypes);
```

Đoạn bổ sung cần `import static org.junit.jupiter.api.Assertions.assertArrayEquals;` nếu đặt trong class test. Chỉ kiểm tra chữ ký constructor khi overload được chọn là **yêu cầu quan trọng**; nếu không, test có thể trở nên quá nhạy khi refactor.

### 5.3. `Context.getCount()` và index không giống nhau

Trong ví dụ:

| Lần tạo | `context.getCount()` | Chỉ số trong `constructed()` | Constructor argument |
| --- | ---: | ---: | --- |
| Đầu tiên | 1 | 0 | `"vi"` |
| Thứ hai | 2 | 1 | `"en"` |

`getCount()` bắt đầu từ **1**; index của `List` bắt đầu từ **0**. Nếu chuyển `getCount()` trực tiếp thành index mà không trừ 1, rất dễ chọn sai mock. Trong test thực hành, thường chỉ cần dựa vào `constructed()` và lưu các argument theo thứ tự.

### 5.4. `verify(...)` phải dùng đúng instance

```java
verify(created.get(0)).render("ORD-7");
verify(created.get(1)).render("ORD-7");
```

Đây là hai verification **độc lập**. Lời gọi trên mock thứ nhất không làm verification của mock thứ hai thành công. Tương tự,:

```java
verify(created.get(0)).render("ORD-7");
```

không chứng minh mock thứ hai đã được sử dụng. Một danh sách có hai phần tử chỉ chứng minh **đã tạo hai mock**, không đảm bảo mỗi mock có lời gọi `render`.

Không cần `verifyNoMoreInteractions(...)` với mọi mock chỉ để ép SUT không thay đổi các thao tác phụ. Hãy kiểm tra đúng những tương tác quan trọng: ví dụ mỗi renderer phải nhận đúng mã đơn **một lần** nếu đó là hợp đồng.

## 6. Phân biệt stubbing trong initializer với verify sau Act

Initializer này:

```java
mockConstruction(ReceiptRenderer.class, (mock, context) -> {
    when(mock.render("ORD-7")).thenReturn("Receipt ORD-7");
});
```

chỉ có nghĩa là **nếu** SUT gọi `render("ORD-7")` trên mock được tạo thì mock trả chuỗi đã stub. Nó **không chứng minh** SUT đã gọi phương thức.

Trong test hoàn chỉnh:

- `when(...).thenReturn(...)` xảy ra trong **Arrange**, từng lần constructor bị chặn.
- `service.renderBilingual(...)` là **Act**, chạy logic thật của SUT.
- `assertEquals(...)` và `verify(...)` diễn ra **sau Act**, kiểm tra kết quả cùng các tương tác quan trọng.

Nếu thiếu stubbing, phương thức `render(...)` của mock (trả `String`) có thể nhận default answer `null`; sau đó `List.of(...)` trong SUT sẽ ném `NullPointerException`. Điều này không có nghĩa renderer thật không xử lý được: object đã constructed là mock, và phản hồi phải được thiết lập phù hợp với kịch bản.

## 7. Kiểm tra hai lần tạo nhưng một instance không được dùng

Giả sử một bản sửa lỗi sai khiến SUT:

```java
ReceiptRenderer vi = new ReceiptRenderer("vi");
ReceiptRenderer en = new ReceiptRenderer("en");

return List.of(
        vi.render(orderId),
        vi.render(orderId)); // Sai: dùng vi hai lần, bỏ qua en.
```

`construction.constructed().size() == 2` **vẫn đúng**, vì hai object vẫn được tạo. Nhưng:

```java
verify(construction.constructed().get(0)).render("ORD-7");
verify(construction.constructed().get(1)).render("ORD-7");
```

sẽ thất bại ở mock thứ hai vì không có invocation nào. Nếu business yêu cầu mỗi renderer phải được dùng một lần, có thể thêm:

```java
verify(construction.constructed().get(0), times(1))
        .render("ORD-7");
verify(construction.constructed().get(1), times(1))
        .render("ORD-7");
```

Với code bổ sung này cần import `times`, nhưng `verify(mock).method(...)` **đã tương đương `times(1)`**; cách dài chỉ dùng để nhấn mạnh số lần. Kiểm tra số lượng constructed và verify lời gọi là **hai khía cạnh bổ sung nhau**, không thể thay thế nhau.

## 8. Scope đóng đúng cách, giới hạn thread và tránh rò rỉ test

### 8.1. Vì sao dùng `try-with-resources`?

```java
try (MockedConstruction<ReceiptRenderer> construction =
        mockConstruction(ReceiptRenderer.class)) {
    // Constructor mocking chỉ hoạt động tại đây.
}
// Không còn chặn new sau khi scope đóng.
```

Phạm vi sẽ được đóng kể cả khi assertion ném lỗi. Nếu tự mở mà quên gọi `close()`, những test sau trong cùng thread có thể tiếp tục bị ảnh hưởng bởi construction mocking, gây lỗi khó truy tìm. Không giữ `MockedConstruction` trong static field dùng chung giữa test.

### 8.2. Constructor trên thread khác

Constructor mocking là scoped theo thread; test:

```java
try (MockedConstruction<ReceiptRenderer> construction =
        mockConstruction(ReceiptRenderer.class)) {
    // Nếu service thực hiện new trong CompletableFuture.runAsync(...),
    // không được giả định thread nền cũng nằm trong scope này.
}
```

Nếu nghiệp vụ có executor, event loop hoặc xử lý bất đồng bộ, hãy ưu tiên **tiêm factory/client mock vào luồng chạy**, hoặc dùng executor có thể kiểm soát trong test. Đừng chuyển mock scope qua thread và giả định nó được dùng an toàn. Việc một invocation bất đồng bộ diễn ra sau khi scope đóng cũng không được chặn.

### 8.3. Những đối tượng có trước scope

```java
ReceiptRenderer before = new ReceiptRenderer("vi");

try (MockedConstruction<ReceiptRenderer> construction =
        mockConstruction(ReceiptRenderer.class)) {
    // 'before' vẫn là object thật đã tạo trước đó.
    // Chỉ các lời new phù hợp trong scope được thêm vào constructed().
}
```

Tương tự, việc gọi method trên `before` không phải là verification đối với những mock trong `constructed()`.

## 9. Kiểm thử constructor thật là một việc khác

Một điểm cực kỳ quan trọng: khi Mockito thay thế `new ReceiptRenderer("bad-language")` bằng mock trong scope, **validation thật của constructor không phải thứ đang chạy**. Nếu muốn kiểm tra constructor từ chối ngôn ngữ không hỗ trợ, hãy viết test **ngoài constructor-mocking scope**:

```java
@Test
void realConstructorRejectsUnsupportedLanguage() {
    assertThrows(IllegalArgumentException.class,
            () -> new ReceiptRenderer("fr"));
}
```

Test trên xác minh constructor thật. Test `mockConstruction` xác minh cách **ReceiptService** tạo và sử dụng collaborator của nó. Hai test bảo vệ hai hợp đồng khác nhau.

Tương tự, constructor thật có thể đăng ký listener, kết nối mạng hoặc tạo resource; constructor mocking không chứng minh các side effect đó hoạt động. Nếu muốn kiểm tra tích hợp thật, cần một test ở tầng phù hợp, không sử dụng mock thay constructor.

## 10. Khi nào không nên dựa vào `constructed()`?

Constructor mocking hữu ích với legacy code, nhưng cần cân nhắc test dễ vỡ:

| Trường hợp | Rủi ro | Lựa chọn tốt hơn |
| --- | --- | --- |
| SUT được phép dùng một renderer hoặc tái sử dụng object | Assertion `size() == 2` khóa một chi tiết triển khai | Assert kết quả người dùng nhận được |
| Thứ tự tạo object không phải yêu cầu | `get(0)`/`get(1)` làm test đỏ khi đổi thứ tự tạo | Kiểm tra output; hoặc xác minh theo argument mà không ép thứ tự |
| SUT tạo object trên nhiều thread | Scoped mocking không áp dụng tự động xuyên thread | Tiêm factory hoặc dependency qua constructor |
| Mock constructor dùng rộng trong nhiều test | Tăng coupling với `new` nội bộ và instrumentation | Refactor sang factory/interface |
| Muốn kiểm tra logic constructor thật | Constructor thật bị bỏ qua | Viết unit test trực tiếp trên class thật |
| Chỉ cần stub kết quả một collaborator | Mock construction có thể là công cụ quá mạnh | Dependency injection với `@Mock`/`mock()` |

Một thiết kế dễ kiểm thử hơn là truyền factory:

```java
interface ReceiptRendererFactory {
    ReceiptRenderer create(String language);
}

// Trong SUT được refactor:
ReceiptRenderer vi = factory.create("vi");
ReceiptRenderer en = factory.create("en");
```

Đây là **phác thảo refactor**, không phải thay thế trực tiếp các file code hoàn chỉnh ở mục 4: cần thêm constructor nhận `ReceiptRendererFactory` và triển khai factory ở production. Khi đó test có thể stub `factory.create("vi")`, `factory.create("en")` và verify những tương tác thực sự là hợp đồng, không phải chặn cú pháp `new`.

## 11. Các lỗi thường gặp khi kiểm tra constructed

| Triệu chứng | Nguyên nhân thường gặp | Cách khắc phục |
| --- | --- | --- |
| `constructed()` rỗng | SUT không chạy nhánh `new`, object tạo trước scope hoặc ở thread khác | Đặt Act trong scope, kiểm tra control flow và thread |
| Có hai mock nhưng verify mock thứ hai thất bại | SUT tạo nhưng không gọi method trên mock đó | Kiểm tra từng instance và đường chạy |
| `render(...)` trả `null`, SUT lỗi | Constructor-mocked object dùng default answer, method chưa stub | Stub phản hồi cần thiết trong initializer |
| Muốn kiểm tra language nhưng getter mock trả null | Constructor thật không khởi tạo field trên mock | Dùng `context.arguments()` thay vì field/getter chưa stub |
| Dùng `getCount()` làm index | `getCount()` 1-based, danh sách 0-based | Dùng `constructed().get(0)` cho lần tạo đầu |
| Test vô tình giả định số instance cố định | Đang xác minh chi tiết implementation không thuộc hợp đồng | Chỉ assert count nếu số lần tạo có ý nghĩa |
| Constructor mock vẫn ảnh hưởng test khác | Quên đóng scope | Dùng `try-with-resources` |
| Mockito báo không hỗ trợ constructor mocking | Mock maker/JVM không hỗ trợ instrumentation | Kiểm tra Mockito và cấu hình inline mock maker/JVM |
| Test chỉ assert danh sách mà không assert business output | Có thể tạo đúng số mock nhưng tính sai dữ liệu | Assert kết quả SUT và tương tác quan trọng |
| Verify nhầm instance | Chỉ gọi `verify` trên mock đầu tiên hoặc object thật bên ngoài | Dùng đúng mock từ `constructed()` theo ngữ cảnh |

## 12. Bài tập thực hành

1. **Đếm số lần tạo:** Thay SUT để chỉ tạo một `ReceiptRenderer("vi")`. Dự đoán `constructed().size()`; assertion nào phát hiện thay đổi?
2. **Sai ngôn ngữ:** Đảo hai lần `new` từ `vi, en` thành `en, vi`. Kiểm tra danh sách `languages`, output và liệu việc đảo thứ tự có vi phạm hợp đồng đã nêu không.
3. **Tạo nhưng không sử dụng:** Giữ hai lần `new` nhưng gọi `render` hai lần trên mock đầu. Tại sao assertion count vẫn xanh, còn `verify` trên mock thứ hai lại thất bại?
4. **Context:** Bổ sung assertion `context.constructor().getParameterTypes()` có đúng một tham số `String.class`. Khi nào kiểm tra overload này là cần thiết, khi nào nó làm test quá chặt?
5. **Scope:** Tạo object ngoài `try` trước và sau construction mocking. Giải thích object nào là instance thật, object nào đi vào `constructed()`.
6. **Refactor:** Đề xuất interface factory cho `ReceiptRenderer` và viết lại test bằng dependency injection. Test nào trở nên ít phụ thuộc vào cú pháp `new` hơn?

### Checklist tự đánh giá

- [ ] Tôi biết `MockedConstruction.constructed()` chứa các mock đã tạo trong scope theo thứ tự.
- [ ] Tôi phân biệt danh sách constructed với việc stub phản hồi và verify invocation.
- [ ] Tôi dùng `context.arguments()` để đọc constructor argument thực tế.
- [ ] Tôi không nhầm `getCount()` bắt đầu từ 1 với chỉ số `List` bắt đầu từ 0.
- [ ] Tôi đặt Act, assert output và verify trên các mock được constructed trong phạm vi `try-with-resources`.
- [ ] Tôi hiểu constructor thật không chạy cho những instance được mocked construction.
- [ ] Tôi không mặc nhiên giả định scope áp dụng cho thread khác.
- [ ] Tôi chỉ kiểm tra số lượng/thứ tự khởi tạo khi đó là yêu cầu có ý nghĩa.
- [ ] Tôi ưu tiên factory/dependency injection khi có thể thay vì lạm dụng constructor mocking.

**Ghi nhớ:** `constructed()` trả về các **mock được tạo** trong phạm vi `mockConstruction`. Nó giúp đếm và nhận diện từng instance, nhưng **không tự xác nhận invocation**: phải lấy đúng mock từ danh sách rồi dùng `verify(...)` cho những tương tác thuộc hợp đồng. Kết hợp `context.arguments()`, assertion trên output của SUT và `try-with-resources` giúp test rõ ràng; sử dụng kỹ thuật này có chọn lọc để tránh test dễ vỡ khi refactor.
