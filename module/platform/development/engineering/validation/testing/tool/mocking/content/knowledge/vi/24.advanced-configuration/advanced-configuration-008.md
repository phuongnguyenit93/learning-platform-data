# Mock có khả năng tuần tự hóa và các ràng buộc liên quan

## 1. Vì sao Mockito có tùy chọn serializable?

Trong module **ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING**, ta học sử dụng test double và Mockito để cô lập dependency trong unit test Java: cấu hình stubbing, chọn argument matcher, dùng `verify` và `ArgumentCaptor`, phân biệt mock, stub, fake, spy và tránh làm test dễ vỡ khi refactor. Ở chương **Cấu hình nâng cao**, một tùy chọn ít dùng nhưng đáng hiểu là **mock có khả năng tuần tự hóa** (*serializable mock*).

Giả sử một hệ thống web cũ có thành phần trong HTTP session. Framework cần tuần tự hóa session để lưu, chuyển hoặc phục hồi trạng thái. Nếu một object trong session chứa mock do test tạo ra, việc tuần tự hóa Java có thể thất bại. Mockito cho phép chủ động tạo mock với `withSettings().serializable()` để đáp ứng những kịch bản đặc biệt ấy.

Nhưng đây **không phải lựa chọn mặc định cho mọi mock**. Nếu đang test một service tính giá bằng cách gọi `PriceCatalog`, bạn thường chỉ cần:

~~~java
PriceCatalog catalog = mock(PriceCatalog.class);
~~~

Không có lý do để làm mock có khả năng tuần tự hóa chỉ vì unit test dùng Mockito. Tài liệu Mockito cũng nhấn mạnh tính năng này **hiếm khi cần trong unit test**. Chỉ bật nó khi **đối tượng chứa mock thật sự phải trải qua cơ chế Java serialization** trong kịch bản test.

### Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích `java.io.Serializable` là gì và phân biệt **đánh dấu serializable** với **round-trip thành công**.
- Tạo mock bằng `mock(Type.class, withSettings().serializable())` hoặc `@Mock(serializable = true)`.
- Viết test dùng `ObjectOutputStream`, `ObjectInputStream` và dữ liệu byte trong bộ nhớ.
- Phân biệt `SerializableMode.BASIC` và `SerializableMode.ACROSS_CLASSLOADERS`.
- Phân tích tại sao object graph, stubbing, `Answer`, spy và phụ thuộc lồng nhau có thể khiến quá trình tuần tự hóa thất bại.
- Nhận biết các giới hạn khi dùng mock maker inline, class `final`, classloader và thư viện khác phiên bản.
- Tách bài kiểm tra business logic khỏi bài kiểm tra passivation/session/serialization.
- Đọc lỗi như `NotSerializableException` và chọn giải pháp đơn giản hơn: dùng DTO/value object thật, fake rõ ràng hoặc thiết kế lại ranh giới.

> Các ví dụ hướng tới **Java 17+, JUnit Jupiter, Mockito 5.x**. Java native serialization, classloader và cơ chế mock maker phụ thuộc cấu hình runtime. Các đoạn code đơn giản minh họa nguyên lý; các kịch bản cross-classloader, session replication và compatibility phải được kiểm tra bằng môi trường tương ứng, không thể suy ra chỉ từ một round-trip trong cùng JVM.

## 2. Java serialization khác với JSON serialization

**Java native serialization** là cơ chế của `java.io.ObjectOutputStream` và `java.io.ObjectInputStream`. Nó chuyển một object graph thích hợp thành dạng byte rồi tái tạo object qua Java runtime.

Ví dụ một value object có thể tuần tự hóa:

~~~java
import java.io.Serial;
import java.io.Serializable;

record OrderSnapshot(
    String orderId,
    int quantity
) implements Serializable {
    @Serial
    private static final long serialVersionUID = 1L;
}
~~~

Khi `OrderSnapshot` được ghi bằng `ObjectOutputStream`, các trường `String` và `int` có thể được xử lý theo cơ chế Java serialization. Dạng byte này **không phải** JSON và không phải hợp đồng API cho client JavaScript.

Đối chiếu:

| Công nghệ | Dữ liệu đầu ra | Câu hỏi cần kiểm tra |
| --- | --- | --- |
| `ObjectOutputStream` | Java serialization stream | Object graph có serialize/deserialize được trong runtime mục tiêu? |
| Jackson `ObjectMapper` | JSON (hoặc định dạng mapper cấu hình) | API JSON có field, định dạng, converter đúng không? |
| Protobuf/Avro | Dữ liệu theo schema | Schema và khả năng tương thích phiên bản thế nào? |
| Cache/session store | Có thể là Java bytes, JSON hoặc định dạng khác | Serializer thực được cấu hình là gì? |

Gắn `Serializable` lên một mock không bảo đảm Jackson sẽ chuyển nó thành JSON hữu ích. Ngược lại, một record được Jackson chuyển thành JSON thành công **không có nghĩa** nó tự động hợp lệ với Java native serialization.

**Hãy xác nhận hệ thống thật đang dùng serializer nào trước khi chọn tùy chọn Mockito.**

## 3. Serializable là điều kiện cần, không phải lời bảo đảm

`Serializable` là marker interface của Java. Một class khai báo `implements Serializable` cho phép cơ chế Java serialization xem xét instance của nó, nhưng việc ghi thành công còn phụ thuộc **toàn bộ object graph được duyệt**.

~~~java
import java.io.Serializable;

final class CartState implements Serializable {
    private static final long serialVersionUID = 1L;

    String orderId;
    Object collaborator;
}
~~~

Nếu `collaborator` là một object không serializable, quá trình ghi `CartState` có thể ném `NotSerializableException`, dù bản thân `CartState` có `implements Serializable`.

Điều tương tự áp dụng cho mock:

- Mock được tạo với chế độ serializable có thể mang marker/cơ chế hỗ trợ serialization.
- Nhưng những giá trị tham gia stubbing, các `Answer`, state của spy hoặc các tham chiếu liên quan vẫn có thể không serializable.
- Nếu một class hay thư viện không có sẵn khi deserialize, có thể xuất hiện `ClassNotFoundException`.
- Nếu hai phía không tương thích về định nghĩa class/schema, có thể xảy ra `InvalidClassException` hoặc lỗi tương thích khác.
- Việc kiểm tra `mock instanceof Serializable` chỉ kiểm tra một thuộc tính cục bộ, không thay thế phép round-trip thật.

Vì vậy, khi yêu cầu là **“mock phải đi qua serialization boundary”**, hãy kiểm tra *thao tác serialize và deserialize thật* thay vì chỉ gọi `instanceof`.

## 4. Bật tính năng với withSettings().serializable()

API cơ bản của Mockito:

~~~java
import static org.mockito.Mockito.*;

PriceCatalog catalog = mock(
    PriceCatalog.class,
    withSettings().serializable()
);
~~~

`withSettings().serializable()` yêu cầu Mockito tạo mock với hỗ trợ Java serialization theo chế độ cơ bản. Tùy chọn này được áp dụng **khi tạo mock**, không phải khi bạn gọi `when` hay `verify`.

Ví dụ interface đơn giản:

~~~java
package example.serialization;

interface PriceCatalog {
    int unitPriceCents(String sku);
}
~~~

Với một mock serializable:

~~~java
PriceCatalog catalog = mock(
    PriceCatalog.class,
    withSettings().serializable()
);

when(catalog.unitPriceCents("SKU-BOOK"))
    .thenReturn(1_250);
~~~

`thenReturn(1_250)` dùng giá trị `Integer` thông thường; đây là ví dụ stub đơn giản, dễ hiểu và có thể kiểm tra round-trip.

### So sánh cấu hình

~~~java
// Mock thông thường: không chủ động yêu cầu Serializable.
PriceCatalog ordinary = mock(PriceCatalog.class);

// Mock cần đi qua Java serialization boundary.
PriceCatalog serializable = mock(
    PriceCatalog.class,
    withSettings().serializable()
);
~~~

Không nên suy ra `ordinary` luôn thất bại với mọi serializer trong mọi môi trường: kiểu được mock, mock maker và cấu hình có thể khác nhau. Điểm cần hiểu là Mockito **không mặc định hứa** mọi mock có khả năng round-trip như một dependency serializable; khi có yêu cầu đặc biệt, cần cấu hình và kiểm tra một cách tường minh.

## 5. Test round-trip trong bộ nhớ bằng ObjectOutputStream

Ta có thể kiểm tra một mock thật sự đi qua Java serialization trong **cùng JVM**, không cần tạo file hoặc mạng.

Helper dưới đây hỗ trợ round-trip cho đối tượng phù hợp:

~~~java
package example.serialization;

import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.ObjectInputStream;
import java.io.ObjectOutputStream;

final class JavaSerialization {
    private JavaSerialization() {}

    static byte[] write(Object value) throws IOException {
        try (ByteArrayOutputStream bytes =
                    new ByteArrayOutputStream();
             ObjectOutputStream output =
                    new ObjectOutputStream(bytes)) {
            output.writeObject(value);
            output.flush();
            return bytes.toByteArray();
        }
    }

    static Object read(byte[] bytes)
            throws IOException, ClassNotFoundException {
        try (ByteArrayInputStream input =
                    new ByteArrayInputStream(bytes);
             ObjectInputStream objectInput =
                    new ObjectInputStream(input)) {
            return objectInput.readObject();
        }
    }
}
~~~

Trong production, **không deserialize dữ liệu Java native serialization từ nguồn không đáng tin cậy**. Helper này chỉ đọc bytes do chính test tạo, phục vụ kịch bản kiểm thử. Java deserialization có nguy cơ bảo mật nghiêm trọng nếu ứng dụng nhận dữ liệu không kiểm soát; dùng serializer/schema an toàn và bộ lọc class theo thiết kế an ninh thực tế.

### Test JUnit Jupiter và Mockito

~~~java
package example.serialization;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

import java.io.Serializable;

import org.junit.jupiter.api.Test;

class SerializableMockTest {
    @Test
    void configuredMockSurvivesBasicRoundTrip()
            throws Exception {
        PriceCatalog catalog = mock(
            PriceCatalog.class,
            withSettings().serializable()
        );
        when(catalog.unitPriceCents("SKU-BOOK"))
            .thenReturn(1_250);

        // Kiểm tra marker, nhưng KHÔNG dừng ở marker.
        assertInstanceOf(Serializable.class, catalog);

        byte[] bytes = JavaSerialization.write(catalog);

        // Đây là instance được tái tạo, không phải cùng reference.
        PriceCatalog restored =
            (PriceCatalog) JavaSerialization.read(bytes);

        assertNotSame(catalog, restored);
        assertTrue(mockingDetails(restored).isMock());

        // Chỉ kiểm tra stub đơn giản sau khi deserialize.
        assertEquals(
            1_250,
            restored.unitPriceCents("SKU-BOOK")
        );

        // Verify invocation diễn ra SAU khi restore.
        verify(restored).unitPriceCents("SKU-BOOK");
    }
}
~~~

Cách đọc test:

1. `mock(..., withSettings().serializable())` chủ động yêu cầu mock có khả năng tuần tự hóa.
2. `thenReturn` gắn hành vi cố định.
3. `write` ghi Java object stream vào byte array.
4. `read` tạo lại một instance.
5. `assertNotSame` bảo đảm không phải chỉ kiểm tra lại chính reference ban đầu.
6. `mockingDetails(restored).isMock()` cho biết instance được tái tạo vẫn được Mockito nhận diện như mock trong kịch bản này.
7. Stub được gọi **sau deserialize** để kiểm tra hành vi mong muốn.
8. `verify(restored)` quan sát invocation trên **mock được phục hồi**, không nhầm với mock gốc.

Test này kiểm tra round-trip **trong cùng JVM và classloader thực tế của test**. Nó **chưa chứng minh** hệ thống session replication trên server khác hoặc phiên bản ứng dụng khác hoạt động.

## 6. Mock với @Mock(serializable = true)

Ngoài `MockSettings`, Mockito còn hỗ trợ khai báo annotation:

~~~java
package example.serialization;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class AnnotatedSerializableMockTest {
    @Mock(serializable = true)
    PriceCatalog catalog;

    @Test
    void fieldMockCanBeRoundTripped() throws Exception {
        when(catalog.unitPriceCents("SKU-PEN"))
            .thenReturn(275);

        PriceCatalog restored = (PriceCatalog)
            JavaSerialization.read(
                JavaSerialization.write(catalog)
            );

        assertEquals(
            275,
            restored.unitPriceCents("SKU-PEN")
        );
    }
}
~~~

`@Mock(serializable = true)` là tùy chọn của annotation Mockito, khác với Java `@Serial`. Trong JUnit Jupiter, `MockitoExtension` xử lý field `@Mock` và quản lý mock theo test.

**Không nên bật `serializable = true` cho mọi `@Mock` theo thói quen.** Nó là một yêu cầu kỹ thuật riêng và có thể làm phát sinh ràng buộc mock maker, stubbing, cấu trúc object graph. Nếu unit test service không đi qua serialization boundary, `@Mock` thông thường rõ ràng hơn.

### Constructor injection vẫn là ưu tiên

`@Mock(serializable = true)` không làm thay đổi cách service nhận dependency:

~~~java
PriceService service = new PriceService(catalog);
~~~

Nếu `PriceService` không được tạo để serialize, test chỉ nên dùng mock theo nhu cầu nghiệp vụ. Không cần ép service hoặc graph của nó trở thành serializable chỉ vì một mock có cấu hình như vậy.

## 7. BASIC và ACROSS_CLASSLOADERS: hai chế độ khác nhau

Mockito cung cấp `org.mockito.mock.SerializableMode`:

- `NONE`: không yêu cầu hỗ trợ serialization.
- `BASIC`: chế độ serialization cơ bản của mock.
- `ACROSS_CLASSLOADERS`: chế độ hỗ trợ trường hợp mock phải deserialize trong bối cảnh **classloader khác**; là opt-in và phức tạp hơn.

Cú pháp:

~~~java
import static org.mockito.Mockito.*;

import org.mockito.mock.SerializableMode;

PriceCatalog basic = mock(
    PriceCatalog.class,
    withSettings().serializable()
);

PriceCatalog explicitBasic = mock(
    PriceCatalog.class,
    withSettings().serializable(SerializableMode.BASIC)
);

PriceCatalog crossLoader = mock(
    PriceCatalog.class,
    withSettings().serializable(
        SerializableMode.ACROSS_CLASSLOADERS
    )
);
~~~

Chọn chế độ theo yêu cầu:

| Trường hợp | Chế độ thường cân nhắc | Điều cần xác minh |
| --- | --- | --- |
| Unit test không serialize mock | `NONE` / mock mặc định | Kết quả service và tương tác ở port |
| Round-trip Java serialization cùng classloader | `BASIC` | `ObjectOutputStream`/`ObjectInputStream` thực |
| Session replication hoặc deserialization qua classloader khác | `ACROSS_CLASSLOADERS` | Test trong đúng cấu hình classloader/JVM/ứng dụng |
| Chuyển DTO qua JSON hoặc HTTP | Không nên serialize Mockito mock | JSON contract của DTO và adapter thật |

**ACROSS_CLASSLOADERS không phải “bật là portable khắp mọi nơi”.** Các class/interface liên quan phải tồn tại và tương thích ở nơi deserialize; các `Answer` và thành phần tham gia object graph vẫn phải đáp ứng điều kiện serialization. Khác biệt giữa ứng dụng, classpath, version Mockito/Byte Buddy và Java runtime có thể ảnh hưởng kết quả.

### Vì sao không dùng ACROSS_CLASSLOADERS cho mọi test?

Chế độ này cần xử lý nhiều hơn và tài liệu Mockito coi là tùy chọn nâng cao. Nó có ý nghĩa khi **classloader boundary thực sự là một yêu cầu**. Nếu không có yêu cầu ấy, chọn một mock thường hoặc chế độ BASIC sẽ làm test dễ đọc và có ít giả định hơn.

## 8. Round-trip trong cùng JVM chưa chứng minh qua classloader

Hai đoạn test sau kiểm tra các mức khác nhau:

~~~java
// Kiểm tra cùng tiến trình/classloader thông thường.
byte[] bytes = JavaSerialization.write(mock);
Object restored = JavaSerialization.read(bytes);
~~~

và:

~~~text
Web node A / classloader A
    -> serialize session object graph
        -> byte stream
            -> web node B / classloader B
                -> deserialize
                    -> restore state + dependencies
~~~

Bài test đầu có thể pass vì mọi class của Mockito, của ứng dụng và của stub đều đã được nạp trong cùng môi trường. Trong môi trường thứ hai có thể xảy ra:

- Class không có trong classpath node B.
- Một class có `serialVersionUID` hoặc cấu trúc không tương thích.
- Classloader B không nạp đúng type mà stream cần.
- Java modules, class visibility hoặc mock maker không tương thích.
- `Answer` hoặc collaborator trong graph không serializable.
- Khác phiên bản ứng dụng/framework tạo ra đồ thị không còn phù hợp.

Nếu mục tiêu là replication thực, hãy viết **integration test gần đúng hệ thống triển khai**, chứ không suy ra từ `assertNotSame` và `instanceof Serializable`.

### Không biến serialized mock thành hợp đồng lâu dài

Một mock chứa trạng thái triển khai Mockito và có thể chứa thông tin stubbing. Nó không phải DTO ổn định để lưu năm này sang năm khác, làm message public, hoặc gửi giữa những dịch vụ có vòng đời release khác nhau.

Khi cần dữ liệu trao đổi bền vững, ưu tiên schema như JSON/Protobuf/Avro hoặc value object thích hợp, rồi tái tạo dependency từ container/DI sau khi nhận dữ liệu.

## 9. Object graph: điểm thất bại nằm ngoài mock

Giả sử session chứa cả thông tin đơn hàng và một collaborator:

~~~java
package example.serialization;

import java.io.Serial;
import java.io.Serializable;

final class SessionState implements Serializable {
    @Serial
    private static final long serialVersionUID = 1L;

    private final String sessionId;
    private final PriceCatalog catalog;

    SessionState(String sessionId, PriceCatalog catalog) {
        this.sessionId = sessionId;
        this.catalog = catalog;
    }

    String sessionId() {
        return sessionId;
    }

    PriceCatalog catalog() {
        return catalog;
    }
}
~~~

Có thể test toàn bộ graph:

~~~java
@Test
void sessionGraphUsesSerializableCatalogMock()
        throws Exception {
    PriceCatalog catalog = mock(
        PriceCatalog.class,
        withSettings().serializable()
    );
    when(catalog.unitPriceCents("SKU-PEN"))
        .thenReturn(275);

    SessionState state = new SessionState(
        "SESSION-1", catalog
    );

    SessionState restored = (SessionState)
        JavaSerialization.read(
            JavaSerialization.write(state)
        );

    assertEquals("SESSION-1", restored.sessionId());
    assertEquals(
        275,
        restored.catalog().unitPriceCents("SKU-PEN")
    );
}
~~~

Việc mock `catalog` có thể serialize **không tự đủ**: mọi field không `transient` khác trong `SessionState` cũng cần đáp ứng các yêu cầu. Ví dụ nếu thêm `Thread worker`, `ExecutorService` hoặc object I/O không serializable làm field, `SessionState` có thể không còn round-trip được.

### Ví dụ lỗi NotSerializableException có thể tái hiện

~~~java
import java.io.NotSerializableException;
import java.io.Serial;
import java.io.Serializable;

final class BrokenState implements Serializable {
    @Serial
    private static final long serialVersionUID = 1L;

    private final Object nonSerializable = new Object();
}

@Test
void graphFailsBecauseNestedFieldIsNotSerializable() {
    assertThrows(
        NotSerializableException.class,
        () -> JavaSerialization.write(new BrokenState())
    );
}
~~~

Test này cho thấy một object `implements Serializable` vẫn có thể lỗi khi graph chứa field không serializable. Đó chính là điều phải cảnh giác với graph chứa Mockito mock, spy, `Answer` hoặc collaborator phức tạp.

## 10. Stubbing và Answer: mọi thành phần liên quan phải thích hợp

Ví dụ stub đơn giản:

~~~java
when(catalog.unitPriceCents("SKU-PEN"))
    .thenReturn(275);
~~~

Giá trị `275` được boxed thành `Integer`, vốn serializable. Với trường hợp cơ bản, việc cấu hình stub theo kiểu này đơn giản hơn một callback giữ trạng thái ngoài.

Trong khi đó:

~~~java
Map<String, Integer> prices =
    new HashMap<>(Map.of("SKU-PEN", 275));

when(catalog.unitPriceCents(anyString()))
    .thenAnswer(invocation ->
        prices.getOrDefault(
            invocation.getArgument(0, String.class), 0
        )
    );
~~~

Callback `thenAnswer` có thể giữ tham chiếu tới `prices` hoặc object ngoài. Dù `HashMap` có hỗ trợ serialization khi các phần tử hợp lệ, **lambda Answer không mặc nhiên có khả năng serialize**. Các closure, object bị capture và lớp triển khai Answer đều cần được xem xét.

Nếu mock phải serialize, đừng mặc định một `thenAnswer(inv -> ...)` đang chạy tốt trước serialization sẽ vẫn hoạt động sau round-trip.

### Answer không có Serializable

Một class triển khai `Answer` nhưng không `implements Serializable`:

~~~java
import org.mockito.invocation.InvocationOnMock;
import org.mockito.stubbing.Answer;

final class FixedPriceAnswer implements Answer<Integer> {
    @Override
    public Integer answer(InvocationOnMock invocation) {
        return 275;
    }
}
~~~

Khi callback này trở thành thành phần của stubbing graph, nó có thể khiến Java serialization thất bại. Không nên biến test thành bài tập đánh đố Mockito bằng cách bảo rằng mọi Answer đều serializable.

Một phiên bản được thiết kế rõ ràng hơn:

~~~java
import java.io.Serial;
import java.io.Serializable;

import org.mockito.invocation.InvocationOnMock;
import org.mockito.stubbing.Answer;

final class SerializableFixedPriceAnswer
        implements Answer<Integer>, Serializable {
    @Serial
    private static final long serialVersionUID = 1L;

    @Override
    public Integer answer(InvocationOnMock invocation) {
        return 275;
    }
}
~~~

Cấu hình:

~~~java
when(catalog.unitPriceCents(anyString()))
    .thenAnswer(new SerializableFixedPriceAnswer());
~~~

Việc `Answer` implement `Serializable` **vẫn chưa bảo đảm** thành công nếu chính Answer lưu field không serializable hoặc graph còn thành phần khác. Vì thế phải kiểm tra round-trip của **cấu hình thực tế**.

### Không lạm dụng custom Answer để cứu thiết kế test

Nếu mục đích chỉ là giá trị 275 cho SKU-PEN, `thenReturn(275)` gọn và ít rủi ro hơn. Nếu cần quy tắc giá phức tạp và stateful, hãy cân nhắc fake `InMemoryPriceCatalog` hoặc test implementation thật, thay vì thiết kế callback lớn chỉ để nó có thể được serialize.

## 11. Khi exception, ArgumentCaptor hoặc invocation history tham gia graph

Mock có thể ghi lại invocation và stubbing. Trong một test:

~~~java
when(catalog.unitPriceCents("SKU-PEN"))
    .thenReturn(275);

catalog.unitPriceCents("SKU-PEN");
~~~

Mockito có lịch sử tương tác trên mock. Khi serializing mock sau khi nhiều invocation/stub phức tạp, **các tham số, giá trị liên quan và thành phần Mockito ghi nhận** có thể làm graph phức tạp hơn.

Một số lưu ý:

- Đừng giả định mọi argument tùy ý đều serializable.
- Tránh serialize mock có graph lớn chỉ vì muốn giữ `verify` giữa hai test.
- Không dựa vào số lượng invocation **trước serialization** được giữ nguyên qua mọi mock maker, classloader và version nếu không có hợp đồng và kiểm thử tương thích cụ thể.
- Sau round-trip, test nên verify **lời gọi mới trên mock phục hồi** nếu đó là mục tiêu kiểm chứng.
- `ArgumentCaptor` phục vụ quan sát tham số trong test, không phải một DTO để lưu vào session hoặc trao đổi qua mạng.

**Mục tiêu của serializable mock là thỏa một nhu cầu serialization đặc biệt**, không biến mock thành cơ sở dữ liệu lưu lịch sử tương tác.

## 12. Spy có thể serialize nhưng phức tạp hơn mock thuần

`spy(real)` tạo test double có thể chạy phương thức thật theo mặc định. Khi muốn **spy serializable**, API `spy(real)` không có overload nhận `MockSettings`. Mockito cho phép cách tạo nâng cao:

~~~java
import static org.mockito.Mockito.*;

import java.util.ArrayList;
import java.util.List;

@SuppressWarnings("unchecked")
List<String> spiedList = mock(
    ArrayList.class,
    withSettings()
        .spiedInstance(
            new ArrayList<>(List.of("A", "B"))
        )
        .defaultAnswer(CALLS_REAL_METHODS)
        .serializable()
);
~~~

Tuy nhiên:

1. State của object được spy có thể chứa tham chiếu tới những class không serializable.
2. Lời gọi method thật có thể tạo side effect trong lúc test thực thi.
3. `spy(real)` nói chung **không chỉ là một wrapper chuyển tiếp** đến object `real`; nó có quy tắc sao chép/trạng thái riêng.
4. Khi stub một spy, `when(spy.method())` có thể gọi method thật lúc Arrange; nên dùng `doReturn(...).when(spy)...` khi không được phép chạy method thật.
5. Mock maker và kiểu class (đặc biệt class final) có thể giới hạn khả năng kết hợp serialization.

**Mặc định khuyến nghị:** nếu code cần dữ liệu serializable, hãy tạo **value object thật** và mock các collaborator ở nơi khác. Đừng dùng spy serializable chỉ vì test đã có spy.

## 13. Giới hạn với final class, mock maker inline và subclass

Mockito có nhiều cơ chế tạo mock (*mock maker*). Với Mockito 5, inline mock maker được dùng mặc định trong các cấu hình phổ biến và hỗ trợ mock nhiều class/method `final`. Tuy nhiên, **khả năng mock một class final** khác với **khả năng kết hợp mock class final và chế độ serializable**.

Theo tài liệu Mockito, inline mock maker **không hỗ trợ kết hợp mock kiểu final/enum với yêu cầu serialization tường minh** như `withSettings().serializable()`. Đừng viết:

~~~java
// Không xem đây là cấu hình được bảo đảm:
final class FinalCatalog {
    int unitPriceCents(String sku) {
        return 275;
    }
}

// Một số môi trường/mock maker sẽ từ chối cấu hình này.
FinalCatalog catalog = mock(
    FinalCatalog.class,
    withSettings().serializable()
);
~~~

rồi giả định nó chắc chắn chạy trong mọi runtime. Khi Mockito ném exception ở lúc tạo mock, cần đọc thông báo để xác định **mock maker, kiểu dữ liệu và cài đặt cụ thể**.

### Chọn mock maker có ý nghĩa gì?

Các lựa chọn built-in thường gặp:

| Mock maker | Đặc điểm cơ bản | Hệ quả với serializable mock |
| --- | --- | --- |
| `INLINE` | Intercept nhiều kiểu `final`, dùng instrumentation | Một số tổ hợp final + serialization không hỗ trợ |
| `SUBCLASS` | Tạo subclass để mock | Không mock được final class; serialization còn phụ thuộc class/graph |
| `PROXY` | Dành cho interface | Không áp dụng cho arbitrary concrete class |

Mockito có `org.mockito.MockMakers` và `MockSettings.mockMaker(...)` trong các version hỗ trợ để chọn mock maker cụ thể. Ví dụ cho một interface:

~~~java
import org.mockito.MockMakers;

PriceCatalog catalog = mock(
    PriceCatalog.class,
    withSettings()
        .mockMaker(MockMakers.SUBCLASS)
        .serializable()
);
~~~

Đây là **cấu hình có chủ đích khi môi trường hỗ trợ**, không phải một mẹo luôn sửa mọi lỗi. `SUBCLASS` không biến final class thành subclass được. Và đổi mock maker không tự làm các `Answer`/state không serializable trở nên serializable.

### Đừng nhầm mock final với mock value object

Ngay cả khi một version có thể mock `String`/`BigDecimal`/record hoặc final DTO trong một hoàn cảnh nào đó, **không nên mock chúng để làm dữ liệu fixture**. Dùng object thật và test business behavior; phần lớn bài unit test không cần serializable mock ngay từ đầu.

## 14. Classloader, JVM và tương thích phiên bản

`SerializableMode.ACROSS_CLASSLOADERS` dành cho trường hợp deserialization diễn ra dưới classloader khác. Nhưng trong các hệ thống thực còn có nhiều yếu tố:

- Class hierarchy và định nghĩa interface phải tương thích.
- Version Mockito, Byte Buddy, JVM và các dependency có thể khác nhau.
- Module system, class visibility, security policy có thể cản việc nạp class.
- `serialVersionUID` và cấu trúc object graph của các class tự định nghĩa có thể thay đổi.
- Code được dùng khi restore có thể không tương thích với stub cũ.
- Nếu session chứa bean/proxy/container object, các lớp/proxy liên quan cũng cần thích hợp.

Đừng dùng một test JUnit đơn tiến trình để tuyên bố session có thể di chuyển giữa node A và node B khác version. Khi có yêu cầu như vậy, thiết kế **integration test với đúng cơ chế passivation/replication** và triển khai version matrix phù hợp.

### serialVersionUID không phải giải pháp vạn năng

Một class implements `Serializable` có thể khai báo:

~~~java
@Serial
private static final long serialVersionUID = 1L;
~~~

Điều này giúp quản lý một phần tương thích class do bạn kiểm soát. Nó **không** bảo đảm mọi thay đổi cấu trúc đều tương thích, và không sửa được việc Mockito-generated class, stubbing hoặc dependency đã đổi giữa hai runtime.

## 15. Java serialization và ranh giới an toàn

Java native deserialization có nguy cơ bảo mật nếu nhận byte stream từ nguồn không đáng tin cậy. Việc thêm `withSettings().serializable()` chỉ thay đổi khả năng tuần tự hóa mock; nó **không làm byte stream an toàn hơn**.

Đối với ứng dụng thật:

- Tránh dùng Java native serialization cho payload không tin cậy.
- Ưu tiên định dạng dựa trên schema/data như JSON/Protobuf/Avro cho giao tiếp dịch vụ.
- Nếu buộc dùng Java deserialization, cần kiểm soát nguồn dữ liệu và áp dụng cơ chế lọc/allowlist class phù hợp như `ObjectInputFilter` theo chính sách bảo mật của dự án.
- Không đặt secret, session token hoặc dữ liệu nhạy cảm trong object graph test/mock một cách không cần thiết.
- Không log nội dung serialized bytes hay dump toàn bộ graph nếu chúng có thể chứa thông tin nhạy cảm.
- Không dựa vào `Serializable` như một cơ chế ký, mã hóa hoặc xác thực.

Bài học này dùng byte array do test tự tạo, không hướng dẫn mở endpoint nhận serialized object từ người dùng.

## 16. Có nên serialize service hay dependency trong session?

Một sai lầm thiết kế hay gặp là đưa cả **service object và collaborator** vào session khi thứ thực sự cần lưu chỉ là **dữ liệu của phiên**.

Ví dụ không phù hợp:

~~~java
// Không nên đưa cả gateway/repository/mock vào session
// chỉ để ghi nhớ giỏ hàng của người dùng.
class UserSession {
    PriceCatalog catalog;
    PlaceOrderService service;
    String cartId;
}
~~~

Thiết kế tốt hơn là tách **session snapshot** khỏi service:

~~~java
package example.serialization;

import java.io.Serial;
import java.io.Serializable;

record CartSnapshot(
    String cartId,
    String sku,
    int quantity
) implements Serializable {
    @Serial
    private static final long serialVersionUID = 1L;
}
~~~

Session chỉ chứa `CartSnapshot`. Khi request mới đến, application service nhận snapshot và dependency được quản lý bởi Spring/DI hoặc tầng ứng dụng, **không cần serialize collaborator**.

Ưu điểm:

- Dữ liệu cần lưu đơn giản và có thể kiểm chứng bằng object thật.
- Không mang theo Mockito internals, proxy, connection hoặc thread.
- Dễ versioning/di chuyển giữa node hơn so với serializing toàn bộ service graph.
- Test serialization không phụ thuộc số lần gọi `when/verify`.
- Unit test service vẫn dùng mock port bình thường.

**Giải pháp thường đúng là thiết kế object graph gọn hơn, không phải bật serializable cho tất cả mock.**

## 17. Tách hai nhóm test: nghiệp vụ và khả năng serialization

Một service tính tiền dùng `PriceCatalog` có hai trách nhiệm test khác nhau.

### Nhóm A: unit test nghiệp vụ

~~~java
PriceCatalog catalog = mock(PriceCatalog.class);

when(catalog.unitPriceCents("SKU-BOOK"))
    .thenReturn(1_250);

PriceService service = new PriceService(catalog);

assertEquals(3_750, service.total("SKU-BOOK", 3));

verify(catalog).unitPriceCents("SKU-BOOK");
~~~

Không cần `Serializable` vì mục tiêu là phép tính và tương tác với collaborator.

### Nhóm B: kiểm tra snapshot/session data

~~~java
CartSnapshot original =
    new CartSnapshot("CART-1", "SKU-BOOK", 3);

CartSnapshot restored = (CartSnapshot)
    JavaSerialization.read(
        JavaSerialization.write(original)
    );

assertEquals(original, restored);
~~~

Chỉ khi ứng dụng thực sự giữ mock trong graph qua serialization boundary (thường là một tình huống legacy hoặc test đặc biệt), mới cần thêm test `withSettings().serializable()` như mục 5 hoặc 9.

### PriceService tối giản để minh họa

~~~java
package example.serialization;

final class PriceService {
    private final PriceCatalog catalog;

    PriceService(PriceCatalog catalog) {
        this.catalog = catalog;
    }

    int total(String sku, int quantity) {
        if (sku == null || sku.isBlank() || quantity <= 0) {
            throw new IllegalArgumentException(
                "Invalid price request"
            );
        }
        return Math.multiplyExact(
            catalog.unitPriceCents(sku), quantity
        );
    }
}
~~~

Service thật chạy phép nhân thật; `PriceCatalog` là port mock. Nhóm A không cần mạng hay Java serialization. Nhóm B kiểm tra chính dữ liệu được lưu. Tách như vậy giúp test nhanh, rõ và không phụ thuộc vào chi tiết Mockito generated classes.

## 18. Phân biệt round-trip mock với clone, JSON và lưu lâu dài

| Thao tác | Đối tượng nhận được | Có bảo đảm? |
| --- | --- | --- |
| Gán `PriceCatalog b = a` | Cùng reference | Không tạo bản sao, không serialize |
| `ObjectOutputStream` rồi `ObjectInputStream` | Object tái tạo từ Java stream | Cần graph và runtime tương thích |
| `withSettings().serializable()` | Mock được cấu hình cho Java serialization | Không bảo đảm mọi graph, answer, classloader đều hợp lệ |
| Jackson serialize DTO | Dữ liệu JSON theo mapper | Không suy ra native Java Serializable |
| `SerializableMode.ACROSS_CLASSLOADERS` | Cấu hình Mockito hỗ trợ tình huống classloader khác | Không tự bảo đảm cross-version, cross-node production |
| Snapshot DTO thật | Giá trị nghiệp vụ | Thường ổn định hơn lưu mock/proxy |

Ngoài ra, deserialization **không phải** một cơ chế gọi constructor như `new` thông thường, không mặc định bảo đảm lifecycle của bean DI, listener hoặc resource được tái tạo theo cách ứng dụng kỳ vọng. Cần test lifecycle thực sự nếu object graph có logic khởi tạo.

## 19. Quy trình chẩn đoán NotSerializableException

Khi gặp lỗi `java.io.NotSerializableException`, xử lý theo thứ tự sau:

1. **Xác nhận serializer:** có thật sự dùng `ObjectOutputStream` không, hay là Jackson/Kryo/Redis serializer khác?
2. **Xác định object gốc:** đang serialize mock trực tiếp, một session state, hay toàn bộ object graph?
3. **Đọc tên class trong exception:** lỗi chỉ ra class không serializable, nhưng gốc tham chiếu có thể nằm sâu trong graph.
4. **Kiểm tra mock settings:** mock được tạo với `serializable()`/`@Mock(serializable=true)` chưa?
5. **Kiểm tra stubbing:** `thenReturn` có trả object hợp lệ? `thenAnswer` có capture lambda, state, callback hoặc collaborator?
6. **Kiểm tra spy:** có state thật hoặc collaborator không serializable bị giữ lại không?
7. **Kiểm tra class final/mock maker:** có tổ hợp inline + final + serializable không được hỗ trợ?
8. **Kiểm tra classloader/version:** lỗi xảy ra lúc write, read hay khởi tạo lại class?
9. **Thu nhỏ case:** dùng interface mock đơn giản + `thenReturn` primitive/String để xác nhận cơ chế nền.
10. **Đánh giá lại thiết kế:** có cần serialize mock không, hay chỉ nên serialize DTO?

### Những lỗi khác cần phân biệt

| Biểu hiện | Ý nghĩa phổ biến | Hướng điều tra |
| --- | --- | --- |
| `NotSerializableException` khi write | Có thành phần không serializable trong graph | Tìm field, stub, Answer và collaborator |
| `ClassNotFoundException` khi read | Không giải quyết được class từ stream | Classpath/classloader và version |
| `InvalidClassException` | Class không tương thích với stream hoặc điều kiện JVM | Kiểm tra class, serialVersionUID, định nghĩa phiên bản |
| Mockito exception khi mock final | Tổ hợp mock maker/settings không được hỗ trợ | Kiểm tra kiểu final, serialization settings |
| `ClassCastException` sau read | Kiểu đã restore không tương thích tại điểm cast | Classloader và type identity |
| Unit test pass, session test fail | Graph/serializer/session lifecycle khác unit test | Test đúng ranh giới session |
| JSON test pass, Java stream fail | Hai serializer có hợp đồng khác nhau | Chọn test cho đúng serializer |

Không nuốt exception rồi đánh dấu test pass. Nếu yêu cầu thực sự là round-trip, test phải **fail khi serialization không thành công** và phải báo rõ thành phần gây lỗi.

## 20. Những anti-pattern thường gặp

| Anti-pattern | Vì sao nguy hiểm | Cách thay thế |
| --- | --- | --- |
| Bật `serializable()` cho mọi mock | Thêm ràng buộc không cần thiết | Chỉ bật cho boundary yêu cầu |
| Chỉ assert `instanceof Serializable` | Không kiểm tra object graph thực tế | Serialize + deserialize + assert |
| Serialize mock vào session production | Mang theo framework internals và dependency | Lưu DTO/snapshot nghiệp vụ |
| Dùng `ACROSS_CLASSLOADERS` như mẹo sửa mọi lỗi | Không giải quyết class thiếu, Answer/graph không hợp lệ | Test classloader thực; sửa đúng nguyên nhân |
| Mock class final rồi yêu cầu serializable bất chấp mock maker | Có tổ hợp không được hỗ trợ | Dùng interface port hoặc value object thật |
| `thenAnswer` lambda capture service/thread | Có thể không serializable và mang state ngoài | `thenReturn` hoặc Answer được thiết kế/test phù hợp |
| Spy có resource I/O thật và serializable | Graph phức tạp, side effect, lifecycle khó kiểm soát | Test object thật/port mock, tách state |
| Serialize mock để “giữ lịch sử verify” giữa test | Test phụ thuộc framework internals | Mỗi test fixture mới, verify trong test |
| Dùng Java serialization cho API công khai | Coupling JVM/class và rủi ro bảo mật | JSON/Protobuf/Avro/schema |
| Giả định cùng-JVM round-trip chứng minh multi-node | Khác classloader/version/hạ tầng | Integration test theo deployment |
| Bỏ qua cleanup session/cache giữa test | Dữ liệu rò rỉ làm flaky | Fixture và storage riêng từng test |
| Test serialization đồng thời kiểm tra business logic phức tạp | Khó biết lỗi thuộc tầng nào | Chia thành test nhỏ theo ranh giới |

## 21. Tình huống thực tế: web session passivation

Một ứng dụng web cần ghi session ra lưu trữ rồi phục hồi sau khi worker bị thay thế. Trong một thiết kế cũ, session có field `PriceCatalog`.

Có hai hướng.

**Hướng A — giữ graph có mock để characterization test legacy:**

1. Tạo `PriceCatalog` mock với `serializable()`.
2. Dùng stub đơn giản, bảo đảm graph serializable.
3. Đưa mock vào một `SessionState` tương thích.
4. Serialize và deserialize `SessionState`.
5. Kiểm tra state được phục hồi và hành vi stub tối thiểu.
6. Nếu hệ thống thực dùng classloader khác, chạy integration test classloader phù hợp, cân nhắc `ACROSS_CLASSLOADERS`.
7. Ghi rõ giới hạn: test không chứng minh session production an toàn hoặc thích hợp cho lưu lâu dài.

**Hướng B — thiết kế lại session để chỉ giữ dữ liệu:**

1. Session chứa `CartSnapshot` với `cartId`, `sku`, `quantity`.
2. `PlaceOrderService` và `PriceCatalog` được cung cấp bởi DI ở request mới.
3. Unit test service không cần serializable mock.
4. Test snapshot serialization dùng value object thật.
5. Integration test session kiểm tra passivation/restore bằng serializer thực của framework.

Trong đa số ứng dụng mới, **hướng B dễ vận hành, dễ versioning và ít coupling hơn**. Tính năng serializable mock chủ yếu tồn tại để hỗ trợ những bối cảnh đặc biệt, không phải một mô hình truyền dependency lý tưởng.

## 22. Bài tập thực hành

**Bài A — tạo mock:** Viết `PriceCatalog catalog = mock(PriceCatalog.class, withSettings().serializable());`. Stub `unitPriceCents("SKU-PEN")` trả 275. Điều này khác `mock(PriceCatalog.class)` ở đâu?

**Bài B — round-trip:** Dùng `JavaSerialization.write` và `read`, phục hồi mock rồi assert `unitPriceCents("SKU-PEN") == 275`. Vì sao chỉ kiểm tra `instanceof Serializable` là chưa đủ?

**Bài C — annotation:** Với JUnit Jupiter, khai báo `@Mock(serializable = true)` và `@ExtendWith(MockitoExtension.class)`. Field mock được tạo ở thời điểm nào trong vòng đời test?

**Bài D — object graph:** Một `SessionState implements Serializable` chứa `Object nonSerializable = new Object()`. Dự đoán lỗi khi serialize. Vì sao sửa mock khác trong session không giải quyết lỗi này?

**Bài E — Answer:** Stub `thenAnswer` bằng lambda capture `Thread` và map. Vì sao không nên khẳng định graph đã serializable, kể cả khi map có thể được serialize? Hãy đề xuất cách đơn giản hơn.

**Bài F — SerializableMode:** So sánh BASIC và ACROSS_CLASSLOADERS. Round-trip cùng classloader có chứng minh khả năng phục hồi ở một classloader khác không?

**Bài G — final class:** Với mock maker inline, tại sao yêu cầu mock class `final` và `serializable()` có thể không được hỗ trợ? Hướng thiết kế nào phù hợp hơn nếu class này chỉ là DTO?

**Bài H — spy:** Mô tả cách tạo spy có settings bằng `mock(..., withSettings().spiedInstance(real).defaultAnswer(CALLS_REAL_METHODS).serializable())`. Vì sao cần xét state của object thật?

**Bài I — lưu session:** Một team đặt `OrderService` và `CatalogHttpClient` vào HTTP session rồi cố bật serializable cho mọi mock. Hãy thiết kế `CartSnapshot` lưu dữ liệu cần thiết và tái tạo dependency ở request mới.

**Bài J — bảo mật:** Tại sao không nên cho phép endpoint nhận arbitrary `ObjectInputStream` bytes từ internet? Gợi ý serializer/schema và validation thích hợp cho API.

**Bài K — hai loại kiểm thử:** Viết một unit test `PriceService.total` với mock bình thường và một test `CartSnapshot` round-trip bằng Java stream. Mỗi test đang chứng minh điều gì?

**Bài L — chẩn đoán:** Một test basic mock serialize được trên máy dev, nhưng `ClassNotFoundException` ở một server khác. Hãy lập checklist về classpath, classloader, version và compatibility; tại sao `serializable()` không đủ?

### Gợi ý đáp án

| Bài | Điểm cần đạt |
| --- | --- |
| A | `serializable()` cấu hình mock hỗ trợ Java serialization; không cần cho unit test thường |
| B | Thao tác write/read thực, assert instance phục hồi và behavior |
| C | MockitoExtension khởi tạo mock theo lifecycle test trước khi test code dùng nó |
| D | `NotSerializableException` do field Object; cả graph phải hợp lệ |
| E | Answer/lambda/captured state không mặc nhiên Serializable; ưu tiên `thenReturn` hoặc Answer được kiểm tra |
| F | BASIC cho tình huống cơ bản; ACROSS_CLASSLOADERS là opt-in; cần test khác classloader thật |
| G | Inline final mocking có giới hạn với serializable; ưu tiên DTO thật hoặc interface port |
| H | Phải xét field và dependency của spy; không nhầm spy với wrapper |
| I | Session giữ value object, service được cấp lại từ DI |
| J | Rủi ro Java deserialization; dùng JSON/schema, kiểm soát type và dữ liệu |
| K | Một test bảo vệ nghiệp vụ/cổng, một test bảo vệ dữ liệu được lưu |
| L | Type/classpath/classloader/version phải tương thích; mock settings chỉ là một điều kiện |

## 23. Checklist trước khi chọn serializable mock

- [ ] Tôi đã xác định **serializer thực** của hệ thống có phải Java native serialization không.
- [ ] Tôi chỉ bật `serializable()` khi mock **thật sự phải đi qua serialization boundary**.
- [ ] Tôi phân biệt Java `Serializable` với JSON serialization.
- [ ] Tôi kiểm tra round-trip thật bằng `ObjectOutputStream` và `ObjectInputStream`, không chỉ `instanceof`.
- [ ] Tôi hiểu việc serializable của mock không bảo đảm **toàn bộ object graph** hợp lệ.
- [ ] Các giá trị trong stubbing và `Answer` có thể serialize khi test yêu cầu.
- [ ] Tôi không dùng lambda capture một resource phức tạp rồi mặc định nó serializable.
- [ ] Tôi đã cân nhắc interface port thay vì mock class `final` có chế độ không hỗ trợ.
- [ ] Tôi biết `BASIC` và `ACROSS_CLASSLOADERS` khác nhau.
- [ ] Tôi không coi same-JVM round-trip là bằng chứng multi-node/classloader compatibility.
- [ ] Tôi kiểm tra version Mockito, JVM, mock maker và classpath khi lỗi phát sinh.
- [ ] Tôi không giả định invocation history hoặc identity được bảo toàn theo mọi môi trường.
- [ ] Tôi không đưa Mockito mock/proxy vào dữ liệu lưu bền vững nếu có thể chỉ lưu DTO.
- [ ] Tôi chỉ verify lời gọi thuộc hợp đồng, tránh dùng serialization để lưu lịch sử test.
- [ ] Tôi không deserialize Java bytes từ nguồn không tin cậy.
- [ ] Tôi tách unit test service khỏi test snapshot/session/serialization.
- [ ] Tôi dùng object thật cho record/value object và mock collaborator ở ranh giới nghiệp vụ.
- [ ] Tôi biết khi nào cần integration test cho passivation, classloader hoặc hệ thống phân tán.

### Tài liệu tham khảo

- [Mockito 5 — API `MockSettings.serializable()`](https://javadoc.io/doc/org.mockito/mockito-core/latest/org.mockito/org/mockito/MockSettings.html)
- [Mockito 5 — `SerializableMode`](https://javadoc.io/doc/org.mockito/mockito-core/latest/org.mockito/org/mockito/mock/SerializableMode.html)
- [Mockito 5 — `MockMakers`](https://javadoc.io/doc/org.mockito/mockito-core/latest/org.mockito/org/mockito/MockMakers.html)
- [Mockito 5 — `@Mock` annotation](https://javadoc.io/doc/org.mockito/mockito-core/latest/org.mockito/org/mockito/Mock.html)
- [Mockito 5 — Mockito API (serializable mocks, spies, inline maker)](https://javadoc.io/doc/org.mockito/mockito-core/latest/org.mockito/org/mockito/Mockito.html)
- [Java SE 17 — `Serializable`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/io/Serializable.html)
- [Java SE 17 — `ObjectOutputStream`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/io/ObjectOutputStream.html)
- [Java SE 17 — `ObjectInputFilter`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/io/ObjectInputFilter.html)
- [JUnit Jupiter User Guide](https://docs.junit.org/current/user-guide/)

---

**Ghi nhớ:** `withSettings().serializable()` và `@Mock(serializable = true)` phục vụ một nhu cầu **đặc biệt**: Mockito mock phải đi qua Java native serialization. Cấu hình ấy **không bảo đảm** mọi `Answer`, spy, class final, object graph hoặc classloader đều tương thích. Hãy kiểm tra round-trip thực, chỉ dùng `ACROSS_CLASSLOADERS` khi có yêu cầu liên quan, và ưu tiên lưu **DTO/value object thật** thay vì serialize mock hoặc service. Trong phần lớn unit test, mock thông thường ở ranh giới collaborator và assertion hành vi nghiệp vụ đã là lựa chọn tốt hơn.
