# Giá trị mặc định của kiểu nguyên thủy và kiểu tham chiếu

## 1. Khi chưa stubbing, mock sẽ trả về gì?

Trong unit test Java, **mock** giúp cô lập phụ thuộc như repository, API client hoặc cổng gửi thông báo. Mockito cho phép test chủ động cấu hình kết quả trả về (*stubbing*), kiểm tra tham số bằng argument matcher và xác nhận tương tác bằng `verify` hoặc `ArgumentCaptor`. Trước khi dùng các kỹ thuật này, cần hiểu chuyện gì xảy ra khi test **không hề cấu hình một lời gọi**.

Với một mock Mockito thông thường, các phương thức chưa được stub **không chạy logic thật** của phụ thuộc. Thay vào đó, Mockito sử dụng câu trả lời mặc định, thường gọi là `RETURNS_DEFAULTS`. Câu trả lời này phụ thuộc vào **kiểu trả về được khai báo** của phương thức:

- Kiểu nguyên thủy như `int`, `boolean`, `double` nhận giá trị zero hoặc tương đương.
- Nhiều kiểu tham chiếu thông thường như `String` hoặc đối tượng nghiệp vụ nhận `null`.
- Một số kiểu tham chiếu **có ngoại lệ quan trọng**: các kiểu bao `Integer`, `Boolean` có giá trị mặc định tương ứng; nhiều collection và `Optional` có giá trị rỗng.
- Phương thức `void` mặc định không thực hiện tác động nào, nhưng Mockito vẫn ghi nhận lời gọi để có thể xác minh.

**Điểm mấu chốt:** đây là **hành vi mặc định của Mockito**, không phải hợp đồng của repository, API hay dịch vụ thật. Một test có thể pass do nhận `0`/`false`/`null` mặc định dù người viết đã quên stub trường hợp nghiệp vụ cần thiết.

## 2. Bảng giá trị trả về mặc định

Bảng dưới mô tả một mock thông thường với `RETURNS_DEFAULTS` ở Mockito hiện đại, khi phương thức **chưa được stub** và không có cấu hình câu trả lời riêng:

| Kiểu trả về của phương thức | Ví dụ khai báo | Kết quả thường nhận |
| --- | --- | --- |
| `boolean` | `boolean enabled()` | `false` |
| `byte`, `short`, `int`, `long` | `int count()` | `0` hoặc giá trị 0 tương ứng kiểu |
| `float`, `double` | `double amount()` | `0.0` tương ứng kiểu |
| `char` | `char category()` | Ký tự NUL, `'\u0000'` (không phải chữ số `'0'`) |
| Các wrapper nguyên thủy | `Integer countBoxed()`, `Boolean enabledBoxed()` | `0`, `false` theo kiểu wrapper tương ứng |
| Đối tượng nghiệp vụ tùy ý | `Product findById(String id)` | Thường là `null` |
| `String` | `String label()` | `null`, **không** tự biến thành chuỗi rỗng |
| Một số collection phổ biến | `List<String> tags()`, `Set<String> roles()`, `Map<String, String> headers()` | Collection rỗng thích hợp |
| `Optional<T>` | `Optional<Product> find(String id)` | `Optional.empty()` |
| `void` | `void notifyUser(String id)` | Không trả giá trị, mặc định không làm gì |

**Không thể áp dụng quy tắc “mọi kiểu tham chiếu đều trả `null`”.** Mockito có các xử lý riêng cho wrapper, collection, `Optional` và một số kiểu JDK khác. Hành vi chính xác của các kiểu ít gặp có thể phụ thuộc phiên bản Mockito hoặc Answer được chọn. Khi một giá trị là điều kiện nghiệp vụ quan trọng, nên stub tường minh.

### Phân biệt với giá trị mặc định của Java

Java cũng có giá trị mặc định cho *field* chưa khởi tạo: `int` là `0`, `boolean` là `false`, còn field kiểu tham chiếu là `null`. Tuy nhiên, đây là **quy tắc khởi tạo field của ngôn ngữ Java**; nó khác với cơ chế trả lời lời gọi phương thức trên mock của Mockito.

Ví dụ, biến cục bộ chưa khởi tạo trong Java không được dùng trước khi gán giá trị. Còn `inventory.count("BOOK")` trên mock có thể trả `0` vì Mockito đã xử lý lời gọi phương thức đó.

## 3. Ví dụ thực hành: quan sát các kiểu mặc định

Giả sử ứng dụng có cổng xem tồn kho. Ta muốn thực hành hành vi của `@Mock` trước khi thiết lập bất kỳ stub nào. Ví dụ dùng **JUnit Jupiter 5**, **MockitoExtension** và Java 17.

Một dự án Maven có thể khai báo các dependency kiểm thử:

~~~xml
<dependency>
    <groupId>org.junit.jupiter</groupId>
    <artifactId>junit-jupiter</artifactId>
    <version>5.11.4</version>
    <scope>test</scope>
</dependency>
<dependency>
    <groupId>org.mockito</groupId>
    <artifactId>mockito-junit-jupiter</artifactId>
    <version>5.15.2</version>
    <scope>test</scope>
</dependency>
~~~

Các phiên bản trên chỉ minh họa bộ dependency cụ thể; trong dự án thật, dùng phiên bản được quản lý tập trung và một test runner có hỗ trợ JUnit Platform.

Tạo file `src/test/java/demo/DefaultAnswerTest.java`:

~~~java
package demo;

import java.util.List;
import java.util.Optional;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

@ExtendWith(MockitoExtension.class)
class DefaultAnswerTest {

    record Product(String sku) {}

    interface InventoryPort {
        int quantity(String sku);
        long reserved(String sku);
        double price(String sku);
        boolean sellable(String sku);
        char shelfCode(String sku);

        Integer boxedQuantity(String sku);
        Boolean boxedSellable(String sku);
        String displayName(String sku);
        Product findProduct(String sku);
        List<String> tags(String sku);
        Optional<Product> findOptional(String sku);

        void auditLookup(String sku);
    }

    @Mock
    InventoryPort inventory;

    @Test
    void unstubbedPrimitiveMethodsReturnDefaultValues() {
        assertEquals(0, inventory.quantity("BOOK-01"));
        assertEquals(0L, inventory.reserved("BOOK-01"));
        assertEquals(0.0, inventory.price("BOOK-01"));
        assertFalse(inventory.sellable("BOOK-01"));
        assertEquals('\u0000', inventory.shelfCode("BOOK-01"));
    }

    @Test
    void unstubbedReferenceMethodsHaveTypeSpecificDefaults() {
        // Wrapper không nhất thiết là null.
        assertEquals(Integer.valueOf(0),
            inventory.boxedQuantity("BOOK-01"));
        assertEquals(Boolean.FALSE,
            inventory.boxedSellable("BOOK-01"));

        // Tham chiếu thông thường không tự tạo object thật.
        assertNull(inventory.displayName("BOOK-01"));
        assertNull(inventory.findProduct("BOOK-01"));

        // Collection và Optional phổ biến có giá trị rỗng.
        List<String> tags = inventory.tags("BOOK-01");
        assertNotNull(tags);
        assertTrue(tags.isEmpty());
        assertEquals(Optional.empty(),
            inventory.findOptional("BOOK-01"));
    }

    @Test
    void unstubbedVoidMethodDoesNothingButCanBeVerified() {
        inventory.auditLookup("BOOK-01");
        verify(inventory).auditLookup("BOOK-01");
    }
}
~~~

**Đọc kết quả:** các test này không stub phương thức nào; những assertion mô tả hành vi mặc định của Mockito. Trong test cuối, `auditLookup` không gọi hệ thống audit thật, nhưng Mockito vẫn lưu dấu vết tương tác để `verify` có thể kiểm chứng.

Chạy test với Maven Surefire đã cấu hình để hỗ trợ JUnit Jupiter:

~~~powershell
mvn -Dtest=DefaultAnswerTest test
~~~

Kết quả kỳ vọng là **3 test được thực thi và đều pass**. Nếu một assertion về kiểu thư viện không đúng ở phiên bản Mockito khác, đọc thông báo lỗi và kiểm tra Answer đang dùng trước khi suy ra hợp đồng nghiệp vụ.

## 4. Những hiểu lầm thường gặp với kiểu nguyên thủy

### `false` không đồng nghĩa với “phụ thuộc thật xác nhận không tồn tại”

Giả sử service có phương thức:

~~~java
interface UserRepository {
    boolean existsByEmail(String email);
    void save(String email);
}

class RegistrationService {
    private final UserRepository repository;

    RegistrationService(UserRepository repository) {
        this.repository = repository;
    }

    void register(String email) {
        if (repository.existsByEmail(email)) {
            throw new IllegalArgumentException("Email đã tồn tại");
        }
        repository.save(email);
    }
}
~~~

Nếu test chỉ tạo `@Mock UserRepository repository` rồi gọi `service.register("lan@example.com")`, phương thức `existsByEmail` **chưa stub** sẽ trả `false`. Service tiếp tục lưu tài khoản. Nếu ý định là kiểm thử tình huống email đã tồn tại, test như vậy đang kiểm tra sai kịch bản.

Hãy stub rõ ràng:

~~~java
when(repository.existsByEmail("lan@example.com"))
    .thenReturn(true);

assertThrows(IllegalArgumentException.class,
    () -> service.register("lan@example.com"));

verify(repository, never()).save(anyString());
~~~

Đoạn này được đặt trong test có `service` là `RegistrationService` thật và `repository` là mock mà service nhận qua constructor; import các hàm từ JUnit/Mockito tương ứng. Giả định “email tồn tại” trở nên hiển thị và test xác nhận tác động quan trọng: **không lưu**.

### `0` không tự chứng minh “đã hết hàng”

Một mock với phương thức `int quantity(String sku)` trả `0` mặc định có thể làm bộ tính toán khuyến nghị đặt thêm hàng đi vào nhánh hết tồn kho. Nhưng test chưa kiểm tra logic của adapter, chưa xác nhận SKU hợp lệ và cũng chưa chứng minh kết quả thực tế của database.

Nếu test thật sự muốn tình huống hết hàng, hãy viết `when(inventory.quantity("BOOK-01")).thenReturn(0)` để làm giả định rõ ràng. Nếu muốn tình huống còn hàng, hãy trả một lượng dương phù hợp. Test nên hỏng khi hành vi nghiệp vụ sai, không nên pass chỉ vì quên cấu hình mock.

### `char` NUL khác ký tự `'0'`

`'\u0000'` có mã ký tự bằng 0; `'0'` là ký tự chữ số, có mã Unicode U+0030. Nếu code phân nhánh dựa trên ký tự nghiệp vụ, cần stub đúng ký tự thay vì ngầm hiểu giá trị mặc định là chữ số.

## 5. Kiểu tham chiếu: `null`, rỗng và các trường hợp đặc biệt

Điểm dễ gây lỗi khi unit test Java dùng Mockito là xem tất cả reference type như nhau:

- **Đối tượng miền:** `Product findProduct(...)` chưa stub thường trả `null`. Truy cập `inventory.findProduct(sku).sku()` có thể gây `NullPointerException`.
- **`String`:** `displayName(...)` chưa stub thường trả `null`, không phải `""`. Gọi `trim()` hoặc `length()` trực tiếp có thể lỗi.
- **Primitive wrapper:** `Integer` và `Boolean` có giá trị mặc định được Mockito cung cấp theo kiểu, nhưng vẫn là **object** tại runtime. Không nên suy rằng mọi API thật đều trả số 0 hoặc `false`.
- **Collection:** `List`, `Set`, `Map` phổ biến có thể nhận giá trị rỗng để code gọi `isEmpty()` được. Điều đó **không xác nhận** hệ thống thật đã truy vấn và không có kết quả.
- **`Optional`:** `Optional.empty()` diễn tả “không có giá trị” theo API, nhưng ở mock nó có thể chỉ là một câu trả lời mặc định không được chủ đích.

Ví dụ mã nghiệp vụ:

~~~java
Product product = inventory.findProduct("BOOK-01");
String sku = product.sku(); // Có thể NullPointerException vì mock trả null.
~~~

Để mô phỏng phụ thuộc trả đối tượng thực sự có ý nghĩa, hãy stub:

~~~java
when(inventory.findProduct("BOOK-01"))
    .thenReturn(new Product("BOOK-01"));

Product product = inventory.findProduct("BOOK-01");
assertEquals("BOOK-01", product.sku());
~~~

Trong ví dụ, `Product` và `InventoryPort` được khai báo như ở phần trước. Test cần **tạo dữ liệu có chủ đích**, không phụ thuộc vào khả năng Mockito tự dựng đối tượng con.

## 6. Dùng `thenReturn` để ghi đè giá trị mặc định

Trong JUnit 5 với `MockitoExtension`, một test độc lập có thể cấu hình các kết quả mong muốn của mock:

~~~java
@Test
void explicitStubbingMakesScenarioClear() {
    when(inventory.quantity("BOOK-01")).thenReturn(12);
    when(inventory.sellable("BOOK-01")).thenReturn(true);
    when(inventory.displayName("BOOK-01"))
        .thenReturn("Java Testing");

    assertEquals(12, inventory.quantity("BOOK-01"));
    assertTrue(inventory.sellable("BOOK-01"));
    assertEquals("Java Testing",
        inventory.displayName("BOOK-01"));
}
~~~

Test này minh họa **stubbing** trực tiếp, có thể đặt trong lớp `DefaultAnswerTest`. `when(...).thenReturn(...)` ghi đè câu trả lời mặc định **cho các lời gọi khớp với điều kiện đã stub**. Nếu code gọi một SKU khác, stub trên không áp dụng và Mockito có thể trả giá trị mặc định cho lời gọi khác đó.

Trong trường hợp giá trị đầu vào ảnh hưởng đến nghiệp vụ, có thể dùng argument matcher:

~~~java
when(inventory.quantity(eq("BOOK-01"))).thenReturn(12);
~~~

Ở đây matcher `eq(...)` tương đương điều kiện khớp chính xác giá trị cho mục đích test. Với phương thức nhiều tham số, nếu đã dùng matcher cho một tham số thì phải dùng matcher cho **tất cả tham số** trong cùng lời gọi.

Khi cần kiểm tra tham số thực sự được chuyển qua ranh giới, `verify` hoặc `ArgumentCaptor` có thể giúp xác nhận yêu cầu nghiệp vụ. Đừng thêm verification vào mọi lời gọi nếu assertion kết quả đã đủ để kiểm tra hợp đồng quan sát được.

## 7. Phương thức `void` và hành vi trả lời mặc định

Với mock bình thường, lời gọi một phương thức `void` chưa cấu hình sẽ không thực thi phần thân của implementation thật. Vì không có giá trị trả về, ta không thể viết `when(mock.voidMethod()).thenReturn(...)`.

Ví dụ:

~~~java
inventory.auditLookup("BOOK-01");
verify(inventory).auditLookup("BOOK-01");
~~~

Đây là kiểm chứng **yêu cầu gọi cổng audit**; nó không chứng minh một bản ghi audit đã thực sự được lưu. Nếu muốn mô phỏng phụ thuộc báo lỗi, Mockito dùng cú pháp cho phương thức `void`:

~~~java
doThrow(new IllegalStateException("Audit unavailable"))
    .when(inventory).auditLookup("BOOK-01");

assertThrows(IllegalStateException.class,
    () -> inventory.auditLookup("BOOK-01"));
~~~

Đoạn mã đặt trong một test riêng, có import static `doThrow` và `assertThrows`. Ở đây `doThrow(...)` chủ động mô phỏng lỗi; khi không stub, `auditLookup` sẽ mặc định không làm gì. Nếu yêu cầu là kiểm tra giao dịch thật, dữ liệu thật hoặc ngoại lệ của adapter thật, cần integration test tại ranh giới đó.

## 8. Hành vi mặc định không đồng nghĩa với mock “thông minh”

Mockito có các chế độ trả lời khác nhau khi tạo mock. Không nên lẫn hành vi của mock mặc định với các chế độ được chọn riêng:

| Answer | Ý nghĩa thực hành | Khi cân nhắc |
| --- | --- | --- |
| `RETURNS_DEFAULTS` | Các kiểu nguyên thủy, tham chiếu, collection/Optional theo bảng giá trị mặc định. | Mặc định của `mock(...)` và `@Mock` thông thường. |
| `RETURNS_SMART_NULLS` | Cố gắng đưa ra một số giá trị giúp dễ phát hiện lời gọi chưa stub; với kiểu thích hợp có thể tạo SmartNull báo lỗi rõ hơn khi bị dùng. | Hỗ trợ tìm thiếu stubbing; không biến mock thành phụ thuộc thật. |
| `RETURNS_DEEP_STUBS` | Có thể tự tạo các mock con để cho phép stubbing chuỗi lời gọi sâu. | Chỉ trong tình huống đặc biệt; dễ khóa test vào cấu trúc bên trong. |
| `CALLS_REAL_METHODS` | Gọi phương thức thật khi có thể, thay vì trả lời hoàn toàn như mock mặc định. | Cần hiểu tác động thực tế và trạng thái đối tượng; không dùng như một bản thay thế an toàn cho mọi interface. |

Ví dụ chọn một Answer khác một cách tường minh:

~~~java
@Mock(answer = org.mockito.Answers.RETURNS_SMART_NULLS)
InventoryPort inventory;
~~~

Đây là **một lựa chọn thay thế** cho annotation `@Mock InventoryPort inventory;` ở các ví dụ trước, không phải một trường thứ hai đặt cạnh nó. Mỗi Answer có giới hạn; `RETURNS_SMART_NULLS` cũng có thể tiếp tục trả zero, collection rỗng hoặc `null` đối với những kiểu không tạo được SmartNull.

Với API Mockito, `mock(InventoryPort.class, Answers.RETURNS_DEFAULTS)` cũng có thể khai báo Answer rõ ràng, nhưng phần lớn unit test không cần làm vậy.

## 9. Cạm bẫy với strict stubbing và giá trị mặc định

`MockitoExtension` hỗ trợ chế độ strict stubbing. Nó có thể cảnh báo về stub thừa hoặc không khớp tham số trong một số trường hợp, song **không có nghĩa mọi lời gọi chưa stub đều là lỗi**. Trong nhiều tình huống, lời gọi chưa stub vẫn trả giá trị mặc định theo bảng ở trên.

Ví dụ:

~~~java
when(inventory.quantity("BOOK-01")).thenReturn(5);

int quantity = inventory.quantity("BOOK-02");
// Lời gọi BOOK-02 không khớp stub của BOOK-01.
~~~

Tùy ngữ cảnh và cấu hình strictness, Mockito có thể cảnh báo việc stubbing không khớp; cũng có tình huống lời gọi khác đối số nhận giá trị mặc định. **Không nên dựa vào strict stubbing như một bộ kiểm tra hợp đồng hoàn chỉnh.** Hãy chú ý rằng `quantity("BOOK-02")` không được định nghĩa có chủ đích trong kịch bản này.

Một số nguyên tắc giúp test ít bị vỡ khi refactor:

1. **Stub giá trị quyết định nhánh nghiệp vụ** ngay trong test tương ứng, kể cả khi trùng với giá trị mặc định. Điều này thể hiện rõ ý định.
2. **Không tạo stub cho phương thức không được sử dụng.** `UnnecessaryStubbingException` thường là dấu hiệu của setup dư hoặc kịch bản không đi qua nhánh đã tưởng tượng.
3. **Kiểm tra kết quả và tác động có ý nghĩa**, thay vì xác minh mọi getter, số lần gọi helper hoặc thứ tự nội bộ.
4. **Không coi kết quả mock là bằng chứng tích hợp.** `Optional.empty()` do mock trả không chứng minh repository thật không có bản ghi; mock `void` không chứng minh email đã được gửi.
5. **Sử dụng fake hoặc adapter thật khi cần trạng thái/tương tác thật.** Với logic lưu trữ hoặc giao thức, bổ sung contract test hay integration test thay vì cố mô phỏng mọi chi tiết vào một mock.

## 10. Bài luyện tập tự kiểm tra

Với `DefaultAnswerTest` ở phần 3, hãy thử:

1. Tạm đổi `assertEquals(0, inventory.quantity("BOOK-01"))` thành `assertEquals(5, ...)` và chạy lại để thấy test fail. Sau đó bổ sung `when(inventory.quantity("BOOK-01")).thenReturn(5)` ngay trước assertion: kết quả phải pass.
2. Quan sát khác biệt giữa `assertNull(inventory.displayName(...))` và `assertEquals("", inventory.displayName(...))`. Câu thứ hai sẽ thất bại khi phương thức chưa stub; stub `thenReturn("")` nếu chuỗi rỗng là dữ liệu cần kiểm tra.
3. Với `Optional<Product>`, thử `assertEquals(Optional.empty(), inventory.findOptional("BOOK-01"))` rồi stub `Optional.of(new Product("BOOK-01"))` trong test riêng. Xác minh sự khác biệt giữa *không có giá trị* và *có giá trị*.
4. Thử thêm `verify(inventory).auditLookup("OTHER")` vào test `void`. Mockito sẽ báo không thấy lời gọi mong đợi; đổi lại thành `"BOOK-01"` để test pass.

Các bài tập chỉ làm rõ hành vi của Mockito. Khi viết test nghiệp vụ thực tế, **không nên kiểm tra mọi giá trị mặc định của framework**: hãy kiểm tra kết quả nghiệp vụ với các dữ liệu và giả định được thiết lập rõ ràng.

**Ghi nhớ:** phương thức chưa stub trên mock Mockito không tự gọi phụ thuộc thật. Kiểu nguyên thủy thường nhận zero/`false`/NUL; kiểu tham chiếu có thể nhận `null` **hoặc** giá trị đặc biệt như wrapper bằng zero, collection rỗng và `Optional.empty()`. Cách viết unit test tin cậy là **stub rõ đầu vào liên quan đến quyết định nghiệp vụ**, dùng assertion và verification vừa đủ, đồng thời để integration test kiểm chứng hành vi của thành phần thật.
