# Đánh giá tương thích Java, JUnit và agent trước khi giữ công cụ cũ

Một dự án Java có thể vẫn chạy hàng trăm unit test dùng **PowerMock, JMockit, EasyMock, Mockito phiên bản cũ** hoặc một công cụ tự viết để thay phương thức tĩnh, constructor và phụ thuộc khó cô lập. Khi đội phát triển muốn nâng JDK, chuyển JUnit 4 sang JUnit Jupiter, nâng Spring Boot hoặc thay bộ công cụ build, câu hỏi không chỉ là “test có biên dịch không?”. Cần kiểm tra cả **test discovery, runtime instrumentation, Java agent, class loader, module access, các dependency bytecode và hành vi kiểm thử thật**.

Giữ lại công cụ cũ đôi khi là lựa chọn hợp lý nếu dự án chưa thể sửa kiến trúc và có bằng chứng test ổn định. Nhưng giữ lại chỉ vì “CI đang xanh” có thể che chi phí vận hành: phải ghim JDK cũ, mở rộng quyền reflection, tắt instrumentation, dùng một JUnit runner riêng hoặc bỏ qua test bị lỗi trong quá trình nâng cấp.

Bài thuộc chương **Công cụ khác và mã cũ** của module thực hành test double và Mockito. Mục tiêu là **đánh giá tương thích trước khi quyết định giữ hay thay** công cụ mocking; biết tách lỗi Java/JUnit/agent với lỗi logic nghiệp vụ, ưu tiên test ổn định khi refactor và biết lúc nào nên thay việc mock static/constructor bằng dependency injection.

**Giới hạn quan trọng:** ma trận hỗ trợ của thư viện thay đổi theo từng phiên bản. Bài này hướng dẫn **cách xác minh**, không khẳng định một tổ hợp JDK–JUnit–mocking cụ thể được nhà phát hành hỗ trợ khi chưa biết version thật của dự án.

## 1. “Tương thích” có ít nhất năm lớp

Một test cũ chỉ đáng tin khi thỏa nhiều điều kiện liên tiếp:

~~~mermaid
flowchart TD
    A["1. Build & dependencies<br/>biên dịch đúng"] --> B["2. Discovery & lifecycle<br/>JUnit tìm và chạy test"]
    B --> C["3. Mock engine & bytecode<br/>tạo được test double"]
    C --> D["4. Agent / module / class loader<br/>instrumentation được phép"]
    D --> E["5. Business assertions<br/>test thật sự bảo vệ hành vi"]
    E --> F["CI: chạy ổn định<br/>trên JDK và môi trường mục tiêu"]
~~~

Ví dụ, một lớp test có `@RunWith(PowerMockRunner.class)` có thể **biên dịch** vì thư viện JUnit 4 vẫn nằm trên classpath nhưng không được **JUnit Platform tìm thấy** nếu thiếu engine phù hợp. Hoặc JUnit đã tìm thấy test nhưng thư viện bytecode cũ không xử lý được class file do JDK mới tạo. Hoặc mọi test chạy được nhưng dùng `createNiceMock`/stub quá rộng khiến một tác động ngoài không mong muốn vẫn không bị phát hiện.

Bảng kiểm chứng:

| Lớp | Câu hỏi cần trả lời | Dấu hiệu lỗi điển hình |
| --- | --- | --- |
| Java API / class file | Phiên bản tool có hiểu bytecode, reflection và class library của JDK mục tiêu? | `UnsupportedClassVersionError`, `Unsupported class file major version`, `NoSuchMethodError`. |
| Dependencies | Có xung đột giữa Mockito, Byte Buddy, Objenesis, ASM, Javassist, Spring Test, JaCoCo? | `NoClassDefFoundError`, `NoSuchMethodError`, linkage error. |
| Test engine | JUnit 4 runner, JUnit Jupiter extension và build test engine có kết hợp đúng không? | Test bị bỏ sót, `No tests found`, callback không chạy. |
| Agent / instrumentation | Mock engine cần redefine/retransform/load class hay attach Java agent động? | Lỗi agent attach, bytecode modification, `Could not initialize inline Byte Buddy mock maker`. |
| JPMS / reflective access | JDK đóng các package nội bộ hoặc module application không mở package cần thiết? | `InaccessibleObjectException`, `IllegalAccessError`. |
| Đúng nghĩa nghiệp vụ | Có assert output và tương tác quan trọng, tránh chỉ assert giá trị do mock trả? | CI xanh nhưng bug ghi dữ liệu/gửi sự kiện lọt qua. |

Cần đọc **nguyên nhân gốc** (*root cause*) trong stack trace, không chỉ dòng ngoại lệ cuối. Một lỗi “Mockito cannot mock this class” có thể là triệu chứng phía ngoài của một `NoClassDefFoundError`, module access hoặc agent attach bên trong.

## 2. Kiểm kê công cụ, phiên bản và kiểu test đang có

Trước khi thay framework, hãy thu thập bằng chứng ở **môi trường hiện tại** và **môi trường mục tiêu**:

- **JDK:** `java -version`, vendor, kiến trúc CPU, `JAVA_HOME` của IDE/CI/build daemon, chế độ classpath hay module path.
- **JUnit:** test đang dùng `org.junit.Test` (JUnit 4), `org.junit.jupiter.api.Test` (Jupiter) hay cả hai? Có `@RunWith`, `@Rule`, `@ClassRule`, `@ExtendWith`?
- **Mocking:** công cụ và version thực sự ở `testRuntimeClasspath`, không chỉ version khai báo trực tiếp; có nhiều `MockMaker`, plugin hoặc thư viện bytecode trùng nhau?
- **Agent:** có `-javaagent`, attach động, Java instrumentation, mock static/final/constructor, classloader riêng hoặc bytecode weaving?
- **Coverage:** JaCoCo hoặc agent observability có cùng sửa bytecode không? Thứ tự agent có được tài liệu hóa?
- **Khả năng cô lập:** test có mock static, constructor, `new`, final class, private method, singleton, thời gian hệ thống hoặc I/O ẩn?
- **CI:** Linux/Windows, container, JDK runtime image tối giản, quyền attach process, option JVM và test fork configuration.
- **Tính bảo trì:** thư viện có bản phát hành được kiểm chứng cho stack mục tiêu, bảo trì bảo mật và cách xử lý issue hay không?

Có thể tạo bảng kiểm kê cho nhóm:

| Test/nhóm test | Mocking API | JUnit integration | Instrumentation | Rủi ro |
| --- | --- | --- | --- | --- |
| `PriceServiceTest` | Mockito mock interface | Jupiter + MockitoExtension | Mock interface; tùy mock maker/version có thể dùng agent | Thấp, nếu dependency tương thích. |
| `LegacyDateTest` | PowerMock static method | JUnit 4 runner | Classloader/bytecode manipulation | Cao khi đổi JDK, engine, loader. |
| `LegacyConstructorTest` | Mock constructor | Runner/tool version-specific | Instrumentation hoặc classloader đặc thù | Cao nếu tool không hỗ trợ JDK mới. |
| `BillingAuditTest` | JMockit Expectations/Verifications | Tùy phiên bản & cách tích hợp | Thường cần Java agent | Cần xác minh startup và tương thích. |
| `GatewayTest` | EasyMock interface | JUnit thuần | Tùy loại mock và engine | Thường dễ giữ hơn static/constructor patching. |

**Đây là bảng phân loại để kiểm tra, không phải danh sách phiên bản được chứng nhận.** Cùng tên thư viện nhưng major version khác nhau có thể dùng cơ chế mock maker hoặc Byte Buddy hoàn toàn khác.

## 3. Java mới ảnh hưởng mocking ở đâu?

Ba thay đổi kiến trúc thường gây vấn đề:

### 3.1. Định dạng class file và thư viện bytecode

Một mocking framework có thể cần đọc, tạo hoặc biến đổi class file. Nếu JDK/compiler sinh class file mới hơn mức thư viện **Byte Buddy, ASM, Javassist hoặc engine tương ứng** hiểu được, test có thể lỗi trước khi vào assertion.

Lỗi ví dụ:

~~~text
Unsupported class file major version ...
Could not instrument class ...
java.lang.UnsupportedClassVersionError ...
~~~

Cách xử lý đúng là **xác định thư viện nào đang xử lý bytecode và bản nào hỗ trợ JDK mục tiêu**, rồi nâng đúng dependency hoặc thay công cụ. Không đổi JDK xuống tùy tiện rồi tuyên bố “đã tương thích”.

Đặc biệt, xem **dependency transitively resolved**: dự án có thể khai báo Mockito mới nhưng một plugin/test helper cũ kéo thêm một bản Byte Buddy hoặc ASM khác vào runtime.

### 3.2. Strong encapsulation và Java Platform Module System (JPMS)

Các JDK hiện đại giới hạn reflective access vào nhiều thành phần nội bộ. Công cụ cũ dùng `setAccessible(true)` vào package không mở có thể gặp `InaccessibleObjectException`.

Ví dụ một thông báo khái niệm:

~~~text
java.lang.reflect.InaccessibleObjectException:
module java.base does not "opens java.lang" to unnamed module ...
~~~

Không phải mọi lỗi reflection đều do Mockito: có thể là thư viện serialization, Spring, một mocking engine cũ hoặc đoạn test tự gọi reflection. Đọc stack trace để xác định **ai đang yêu cầu quyền truy cập**, package nào và cơ chế nào.

Tùy tình huống, các hướng xử lý:

1. Ưu tiên nâng phiên bản thư viện hỗ trợ JDK mục tiêu và dùng public API.
2. Thiết kế lại seam để không cần can thiệp private/JDK internals.
3. Nếu ứng dụng dùng `module-info.java`, mở **đúng package được yêu cầu** cho framework/module phù hợp khi thật sự cần.
4. `--add-opens` có thể là biện pháp **tạm thời, có phạm vi rõ ràng**, không phải giải pháp tương thích toàn diện.

Ví dụ JVM option **chỉ để minh họa cú pháp**, không nên copy vào mọi dự án:

~~~text
--add-opens=java.base/java.lang=ALL-UNNAMED
~~~

Option này mở một package cho các unnamed modules trong cùng JVM. Nó **không** sửa lỗi Byte Buddy không hỗ trợ class file, không biến JUnit 4 runner thành JUnit Jupiter extension và không tự cấp khả năng attach agent.

### 3.3. Dynamic agent loading và cảnh báo JDK

Một số kiểu mocking cần cơ chế `java.lang.instrument.Instrumentation`. Tùy mock maker, việc lấy Instrumentation có thể liên quan đến **Java agent cài từ lúc khởi động** hoặc **tự attach agent trong quá trình chạy**.

JDK 21 giới thiệu cảnh báo theo định hướng của **JEP 451 – Prepare to Disallow the Dynamic Loading of Agents**: việc tải agent động có thể sinh warning, hướng đến hạn chế trong tương lai. **Cảnh báo không đồng nghĩa mọi dynamic agent đã bị cấm trong mọi JDK 21**; hành vi cụ thể phụ thuộc JDK, tùy chọn và chính sách runtime.

Vì vậy, cần phân biệt:

| Hiện tượng | Ý nghĩa | Cách xử lý |
| --- | --- | --- |
| JVM in warning về agent tự attach | Có agent được tải động; chưa chắc test đã hỏng. | Xác định tool nào attach; đọc tài liệu chính thức cho JDK và phiên bản tool. |
| JVM từ chối dynamic attach | Công cụ không lấy được Instrumentation theo cách đang dùng. | Dùng cách cấu hình agent startup được tool/JDK hỗ trợ hoặc đổi mock maker/test design. |
| Agent tải thành công nhưng class không instrument được | Có thể do class file, class loader, module access hoặc giới hạn mock maker. | Phân tích cause; không chỉ thêm cờ JVM ngẫu nhiên. |
| `-javaagent` sai jar hoặc sai order | Premain không tương thích/không chạy như kỳ vọng. | Dùng jar và option đúng tài liệu phiên bản, kiểm tra test JVM arguments. |

**Nguyên tắc:** agent là một phần của cấu hình test runtime, không phải một “flag sửa tất cả lỗi mocking”.

## 4. Mockito: phân biệt mock maker và agent với công cụ legacy

Mockito có nhiều cơ chế tạo mock. Trong các phiên bản hiện đại, **inline mock maker** có thể mock nhiều final class/method và hỗ trợ static/construction mocking trong phạm vi được hỗ trợ; nó dựa trên instrumentation. Một số phiên bản/thiết lập dùng **subclass mock maker**, với các giới hạn khác đối với final/static.

Điểm thực tế quan trọng:

- Mockito **5** chọn inline mock maker theo mặc định trong cấu hình phổ biến. Một dự án cũ dùng Mockito 2/3/4 có thể có default và cách kích hoạt khác.
- `mockito-inline` là một artifact/tùy chọn gắn với một số phiên bản Mockito **trước đây**; không tự động bổ sung nó vào một bản Mockito hiện đại mà chưa kiểm tra tài liệu và dependency.
- Mockito có cơ chế plugin `org.mockito.plugins.MockMaker`. Một resource cấu hình còn sót từ project cũ hoặc một mocking tool phụ thuộc Mockito có thể thay đổi engine được dùng.
- Static/construction mocking là **phạm vi mocking nâng cao**, không có nghĩa nên dùng nó thay constructor injection trong mọi test.
- Không có engine nào bảo đảm mock mọi loại JDK class, native method hoặc tất cả trường hợp instrumentation. Phải đọc giới hạn của **đúng phiên bản**.

Kiến trúc cần phân biệt:

~~~mermaid
flowchart TB
    J["JUnit test"] --> M{"Mockito mock maker"}
    M --> S["Subclass mock maker<br/>tạo subclass"]
    M --> I["Inline mock maker<br/>có thể cần Instrumentation"]
    I --> A["Agent startup hoặc attach<br/>theo version/JVM"]
    S --> X["Các giới hạn final/static"]
    A --> Y["JPMS / classloader / bytecode<br/>JDK runtime"]
~~~

### Đừng giả định mock interface hoàn toàn không liên quan đến agent

Một test chỉ mock interface thường **không cần** static bytecode patching về mặt thiết kế. Tuy nhiên, **cấu hình mock maker mà project đang dùng** vẫn có thể khởi tạo agent ngay cả khi test chỉ mock interface. Nếu mục tiêu là chạy trong runtime cấm attach, hãy kiểm tra engine/test startup thực tế; có thể cân nhắc mock maker khác hoặc fake tự viết theo hướng dẫn phiên bản, không suy từ riêng kiểu Java của interface.

### Dùng static mock như cầu nối, không làm kiến trúc mặc định

Ví dụ một SDK cũ chỉ cung cấp static API:

~~~java
final class LegacyTaxSdk {
    private LegacyTaxSdk() {}

    static int percentageFor(String region) {
        // Minh họa dependency tĩnh khó cô lập; production có I/O thật.
        throw new UnsupportedOperationException(
            "SDK thật không chạy trong unit test"
        );
    }
}
~~~

Một test theo Mockito hiện đại **có hỗ trợ static mocking** có thể dùng scope:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mockStatic;

import org.junit.jupiter.api.Test;
import org.mockito.MockedStatic;

class LegacyTaxSdkBridgeTest {
    @Test
    void mockStaticTrongPhamViCoKiemSoat() {
        try (MockedStatic<LegacyTaxSdk> mocked =
                 mockStatic(LegacyTaxSdk.class)) {

            mocked.when(
                () -> LegacyTaxSdk.percentageFor("VN")
            ).thenReturn(10);

            assertEquals(
                10, LegacyTaxSdk.percentageFor("VN")
            );

            mocked.verify(
                () -> LegacyTaxSdk.percentageFor("VN")
            );
        }
        // Đóng scope để static mock không rò sang test khác
        // trong thread/scope đang dùng.
    }
}
~~~

Đây là ví dụ **về cú pháp static mocking và lifecycle**, chưa phải test nghiệp vụ hoàn chỉnh vì nó chỉ gọi SDK mock. Một test có giá trị hơn sẽ chạy **service thật gọi SDK** hoặc, tốt hơn, cho service phụ thuộc vào một adapter interface.

Nếu JDK, mock maker hoặc môi trường agent không hỗ trợ static mock, ví dụ có thể lỗi khi khởi tạo mock. **Không chuyển nguyên bài test sang PowerMock chỉ vì không muốn kiểm tra cấu hình Mockito**.

## 5. JUnit 4 runner và JUnit Jupiter extension không hoán đổi trực tiếp

Legacy mocking có thể phụ thuộc vào vòng đời của JUnit 4:

~~~java
// Trích dẫn phong cách JUnit 4 / PowerMock (ví dụ khái niệm).
// @RunWith(PowerMockRunner.class)
// @PrepareForTest({LegacyStaticApi.class})
// public class LegacyStaticApiTest {
//     @org.junit.Test public void scenario() { ... }
// }
~~~

Các annotation `@RunWith`, `@Rule`, `@ClassRule` và lifecycle `@Before`/`@After` là cơ chế **JUnit 4**. JUnit Jupiter lại dùng:

~~~java
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class ModernServiceTest {
    @Test
    void example() {
        // Mockito quản lý @Mock trong lifecycle Jupiter.
    }
}
~~~

**Không thay** `@RunWith(PowerMockRunner.class)` bằng `@ExtendWith(PowerMockRunner.class)`: JUnit runner và extension không có cùng interface hay lifecycle.

### JUnit Vintage có giúp chạy test cũ không?

**JUnit Vintage engine** có thể chạy các bài test viết theo JUnit 4 trên **JUnit Platform** khi dependency, engine discovery và cấu hình build phù hợp. Điều đó hữu ích để **chuyển dần** thay vì viết lại hàng loạt test trong một lần.

Nhưng cần hiểu hai lớp riêng:

1. **Khám phá và gọi JUnit 4 test:** Vintage có thể giúp nếu test phù hợp và được engine tìm thấy.
2. **Runner/mock engine bên trong test:** PowerMock/JMockit hoặc runner đặc thù **vẫn phải thực sự tương thích** với JDK, loader, bytecode, agent và công cụ build hiện tại.

Vì thế, **có Vintage không đồng nghĩa PowerMock hỗ trợ JUnit Jupiter API**, cũng không bảo đảm một `PowerMockRunner` cũ hoạt động trên JDK mục tiêu.

### Test discovery cần được kiểm tra, không chỉ “BUILD SUCCESSFUL”

Một pipeline có thể in “BUILD SUCCESSFUL” vì **không tìm thấy bài test nào** hoặc vì filter loại trừ cả thư mục legacy. Hãy so sánh **số test được discover/executed/skipped** trước và sau khi đổi engine, và chạy một tập test đại diện có assertion cố ý quan sát được.

## 6. So sánh các công cụ legacy theo rủi ro kỹ thuật

| Công cụ/cách dùng | Điểm cần kiểm tra trước khi giữ | Lựa chọn thay thế đáng cân nhắc |
| --- | --- | --- |
| **EasyMock** mock interface | API `record→replay→verify`, class mocking engine, version JDK, tương thích JUnit test harness. | Có thể **giữ** nếu mock interface ổn định; hoặc chuyển Mockito nếu giảm chi phí duy trì. |
| **Mockito cũ** | Byte Buddy/Objenesis, mock maker, JUnit 4 runner/rule, thiếu hỗ trợ tính năng JDK mới. | Nâng Mockito theo stack hỗ trợ, chuyển sang `MockitoExtension` và constructor injection. |
| **PowerMock** (static/constructor/private) | Phụ thuộc JUnit 4 runner, class loader/bytecode, tương thích Mockito/JDK, module access. | Tách wrapper/port; nếu cần cầu nối ngắn hạn, scoped static/construction mocking bằng tool hỗ trợ. |
| **JMockit** | Java agent, cách khai báo Expectations/Verifications, JUnit integration và version cụ thể. | Giữ có kiểm soát khi có bằng chứng; refactor để mock interface bằng Mockito/EasyMock nếu phù hợp. |
| **Mock framework tự viết** | Reflection vào private field, can thiệp classloader, global static state, cleanup. | Constructor injection, fake rõ ràng hoặc mocking API đang được bảo trì. |
| **Test dùng JDK-internal hacks** | `sun.*`, `jdk.internal.*`, `Unsafe`, `--add-opens`, biến đổi bytecode. | Public API và seam thiết kế; chỉ giữ workaround có phạm vi/thời hạn. |

Bảng này là **khung đánh giá**, không khẳng định phiên bản mới nhất, bản sửa lỗi hay tính trạng thái bảo trì ở thời điểm đọc. Phải kiểm chứng từ **release notes, support matrix, issue tracker và dependency lock của dự án** trước khi quyết định.

### Khi nào EasyMock có thể giữ mà không cần migration?

Nếu các test chỉ dùng `createMock(Interface.class)`, `expect(...).andReturn(...)`, `expectLastCall()`, `replay` và `verify`; có khả năng chạy trên JDK/JUnit mục tiêu và không phát sinh lỗi instrumentation, chi phí chuyển sang Mockito có thể lớn hơn lợi ích. **Không phải công cụ cũ nào cũng buộc phải thay ngay.**

Ngược lại, nếu một test phải mock constructor/static/private bằng classloader đặc thù và dùng nhiều option `--add-opens`, đó là ứng viên ưu tiên refactor hoặc cô lập thành nhóm test legacy riêng.

## 7. Agent khởi động và agent attach động: cần hỏi đúng câu

Trong Java, agent instrument có thể được kích hoạt ngay từ lúc JVM khởi động bằng option `-javaagent`:

~~~text
-javaagent:/duong-dan/den/agent-duoc-ho-tro.jar
~~~

Hoặc một thư viện có thể cố **attach động** vào JVM đã chạy. Hai cách có cùng mục tiêu rộng là truy cập Instrumentation, nhưng có yêu cầu startup, quyền và giới hạn khác nhau.

Với Mockito inline, các phiên bản gần đây có hướng dẫn đặt **Mockito artifact phù hợp làm Java agent lúc chạy test** trong một số môi trường JDK mới. Với JMockit, dự án có thể có cấu hình `-javaagent` riêng cho JMockit theo hướng dẫn phiên bản. Với JaCoCo, agent dùng để thu coverage có cấu hình khác.

**Không dùng cùng một đường dẫn agent jar cho tất cả các tool** và không tự suy ra một artifact bất kỳ có `Premain-Class` phù hợp. Đọc hướng dẫn và kiểm tra jar/phiên bản thực sự mà project đang dùng.

### Bảng chẩn đoán agent

| Quan sát | Cần kiểm tra |
| --- | --- |
| Warning dynamic agent loading | JDK phiên bản nào? Thư viện nào attach? Đã có hướng dẫn startup agent cho version đó chưa? |
| `Could not self-attach to current VM` | JVM, runtime image, container permission, attach availability, mock maker, chính sách bảo mật. |
| `Failed to load premain class` | Sai `-javaagent` jar/version, đường dẫn, manifest, dependency và startup option. |
| JaCoCo và mock tool lỗi khi chạy cùng nhau | Có cùng biến đổi class? Agent order? Tool versions? Chạy riêng để khoanh vùng và nâng bản tương thích. |
| Chạy từ IDE được nhưng CI lỗi | JVM args của test fork khác IDE; JDK vendor/architecture hoặc policy container khác. |
| Chạy với Maven được nhưng Gradle lỗi | Runtime dependency và test JVM args khác nhau; cache/daemon/fork và discovery configuration. |

### Quy tắc cho cấu hình tạm thời

Nếu bắt buộc thêm `--add-opens` hay startup agent để giữ test cũ, hãy ghi:

- **Vì sao cần** (stack trace/root cause liên quan).
- **Áp dụng ở đâu** (chỉ test JVM, không vô ý đưa vào production).
- **Version được kiểm chứng** (JDK, framework, mocking engine, agent).
- **Điều kiện bỏ đi** (nâng dependency hoặc refactor seam).
- **Người chịu trách nhiệm** và cách CI kiểm tra.

Một danh sách dài option `--add-opens` không rõ chủ sở hữu là **nợ kỹ thuật cần quản trị**, không phải tiêu chuẩn mặc định của dự án Java mới.

## 8. JaCoCo, Byte Buddy và nhiều bộ biến đổi class cùng lúc

Coverage và mocking đều có thể thao tác với bytecode, nhưng theo các cơ chế và thời điểm khác nhau. Ví dụ:

~~~mermaid
flowchart TD
    B["Build/CI chạy test JVM"] --> C["JaCoCo agent<br/>coverage instrumentation"]
    B --> M["Mock engine<br/>Byte Buddy / class loader"]
    C --> L["Class loading / retransformation"]
    M --> L
    L --> T["JUnit test execution"]
    T --> R["Reports + verification"]
~~~

Không phải mọi tổ hợp agent gây xung đột. Ngược lại, **thấy test fail chỉ khi bật coverage** là dấu hiệu cần so sánh:

1. Test không bật JaCoCo có pass không?
2. Test bật coverage có fail đúng **một class cụ thể** hay toàn suite?
3. Mock engine có instrument class trước/sau khi loader đặc thù biến đổi nó?
4. Bản JaCoCo có hiểu class file của JDK mục tiêu không?
5. Có plugin khác như profiling/monitoring agent hoặc bytecode enhancement của ORM cùng tác động không?

Phải kiểm tra khả năng tương thích phiên bản và stack trace, không vội thêm `--add-opens` hay tắt coverage để che lỗi. Nếu một tool cũ không thể đồng tồn tại với cấu hình test và coverage cần thiết, đó là **chi phí giữ công cụ cũ** phải tính vào quyết định.

## 9. Ví dụ migration nhỏ: từ static SDK sang interface được inject

Một lớp legacy có thể gọi API tĩnh trực tiếp:

~~~java
final class LegacyShippingApi {
    private LegacyShippingApi() {}

    static long quoteMinorUnits(String zone, int grams) {
        // Trong production: gọi SDK hoặc HTTP client thật.
        throw new UnsupportedOperationException(
            "Chỉ minh họa phụ thuộc external"
        );
    }
}

final class LegacyShippingService {
    long totalMinorUnits(String zone, int grams) {
        long shipping =
            LegacyShippingApi.quoteMinorUnits(zone, grams);
        return Math.addExact(shipping, 5_000L);
    }
}
~~~

Để unit test `LegacyShippingService` mà **không đổi production code**, công cụ cũ có thể dùng static mocking. Nhưng điều đó buộc test phụ thuộc vào khả năng can thiệp bytecode của tool.

Một cách refactor nhỏ: thêm interface cổng và adapter giữ riêng tương tác với SDK.

~~~java
interface ShippingRatePort {
    long rateMinorUnits(String zone, int grams);
}

final class LegacyShippingAdapter implements ShippingRatePort {
    @Override
    public long rateMinorUnits(String zone, int grams) {
        return LegacyShippingApi.quoteMinorUnits(zone, grams);
    }
}

record ShippingQuote(
    String zone,
    int grams,
    long shippingMinorUnits,
    long handlingMinorUnits,
    long totalMinorUnits
) {}

final class ShippingService {
    private final ShippingRatePort rates;

    ShippingService(ShippingRatePort rates) {
        this.rates = java.util.Objects.requireNonNull(rates);
    }

    ShippingQuote quote(String zone, int grams) {
        if (zone == null || !zone.matches("[A-Z]{2,6}")
                || grams <= 0) {
            throw new IllegalArgumentException(
                "Zone hoặc trọng lượng không hợp lệ"
            );
        }

        long rate = rates.rateMinorUnits(zone, grams);
        if (rate < 0) {
            throw new IllegalStateException("Phí vận chuyển âm");
        }

        long handling = 5_000L;
        return new ShippingQuote(
            zone, grams, rate, handling,
            Math.addExact(rate, handling)
        );
    }
}
~~~

Luồng mới:

~~~mermaid
flowchart LR
    T["JUnit Jupiter"] --> S["ShippingService thật"]
    S --> P["ShippingRatePort"]
    P --> A["LegacyShippingAdapter"]
    A --> SDK["LegacyShippingApi static"]
    T --> MM["Mockito mock ShippingRatePort"]
    MM -. "inject thay cho adapter" .-> S
~~~

**Lợi ích chính:** unit test quy tắc tính phí **không cần mock static**, không phụ thuộc vào classloader trick hay engine bắt buộc phải instrument SDK. Adapter nhỏ vẫn có thể cần kiểm thử tích hợp hoặc contract test riêng để xác nhận SDK/HTTP giao tiếp đúng.

## 10. Unit test sau refactor: JUnit Jupiter và Mockito

Service thật nhận một `ShippingRatePort` có thể mock bằng Mockito:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class ShippingServiceTest {
    @Mock ShippingRatePort rates;
    private ShippingService service;

    @BeforeEach
    void setUp() {
        service = new ShippingService(rates);
    }

    @Test
    void tinhDungTongPhiVoiGiaDaStub() {
        when(rates.rateMinorUnits("HCM", 750))
            .thenReturn(25_000L);

        ShippingQuote actual = service.quote("HCM", 750);

        assertEquals(
            new ShippingQuote(
                "HCM", 750, 25_000L, 5_000L, 30_000L
            ),
            actual
        );
        verify(rates).rateMinorUnits("HCM", 750);
    }

    @Test
    void inputSaiThiKhongGoiPhuThuoc() {
        assertThrows(
            IllegalArgumentException.class,
            () -> service.quote("HCM", 0)
        );
        verifyNoInteractions(rates);
    }

    @Test
    void giaAmThiBiTuChoi() {
        when(rates.rateMinorUnits("HCM", 750))
            .thenReturn(-1L);

        assertThrows(
            IllegalStateException.class,
            () -> service.quote("HCM", 750)
        );
    }
}
~~~

Bài test bảo vệ:

- Logic nghiệp vụ tính tổng **30_000** đơn vị tiền nhỏ nhất.
- Input sai dừng trước khi hỏi hệ thống giá.
- Giá âm bị từ chối.

Test không cần `PowerMockRunner`, `@PrepareForTest` hay static mocking chỉ để chạy `ShippingService`. Nhưng Mockito implementation mà project sử dụng vẫn phải **tương thích với JDK và mock maker đã cấu hình**; dependency injection giảm nhu cầu instrumentation phức tạp, chứ không có nghĩa “không còn bất kỳ liên quan nào đến agent”.

**Không nhầm:** unit test sau refactor không chứng minh `LegacyShippingAdapter` thực sự gọi SDK/remote đúng. Nếu ranh giới adapter có rủi ro contract, viết integration/contract test riêng thay vì kéo static mocking trở lại mọi service test.

## 11. Đánh giá đường chuyển JUnit 4 → JUnit Jupiter

Migration an toàn thường chia nhỏ:

| Giai đoạn | Mục tiêu | Bằng chứng cần có |
| --- | --- | --- |
| A. Đóng băng baseline | Biết số test cũ thực sự chạy, công cụ/agent/JDK hiện tại. | Test reports, dependency tree, JVM args. |
| B. Dùng JUnit Platform | Chạy cùng suite Jupiter và (nếu phù hợp) JUnit 4 qua Vintage. | Discovery đủ, runner cũ thực sự hoạt động. |
| C. Tách legacy runner | Nhóm test PowerMock/JMockit khó chuyển, tránh gây ảnh hưởng test khác. | CI có báo cáo riêng, không “skip im lặng”. |
| D. Chuyển test giá trị cao | Refactor static/constructor seam, thay bằng interface hoặc adapter. | Test nghiệp vụ Jupiter/Mockito xanh, hành vi tương đương. |
| E. Nâng JDK/toolchain | Kiểm tra lại Byte Buddy/agent/JPMS/coverage trên môi trường mục tiêu. | Matrix test chạy thật, có log và root cause rõ. |
| F. Loại công cụ cũ khi không còn phụ thuộc | Gỡ dependency, resource plugin, option JVM không cần thiết. | Dependency/report sạch và regression suite pass. |

### JUnit 4 và Jupiter có annotation trông giống nhau

~~~java
// JUnit 4:
import org.junit.Test;

// JUnit Jupiter:
import org.junit.jupiter.api.Test;
~~~

Cùng tên annotation nhưng **thuộc hai engine khác nhau**. Đừng chỉ đổi import rồi giả định `@RunWith`, `@Rule`, `ExpectedException` hoặc `@BeforeClass` tự chuyển sang semantics Jupiter. Cần chuyển đúng lifecycle, exception assertions và extension model.

Với test PowerMock phụ thuộc runner, một chuyển đổi sang Jupiter thường cần **thay cách mocking** hoặc chấp nhận **giữ test trong lớp JUnit 4** trong giai đoạn trung gian.

### Giữ hai engine mà vẫn có kiểm soát

Khi dự án dùng Gradle với JUnit Platform, cần có Jupiter engine cho bài test Jupiter và Vintage engine cho test JUnit 4 mà tổ chức quyết định giữ. **Có mặt jar JUnit 4 API trên classpath không đủ để bảo đảm JUnit Platform sẽ discover test JUnit 4.** Dependency và test runner phải được cấu hình tương ứng.

Ví dụ mô tả về dependency (không phải build script hoàn chỉnh):

~~~text
JUnit Jupiter API + Jupiter engine  -> chạy @org.junit.jupiter.api.Test
JUnit 4 API + Vintage engine        -> chạy @org.junit.Test
Mockito JUnit Jupiter integration   -> hỗ trợ @ExtendWith(MockitoExtension.class)
Legacy runner/agent dependencies    -> cần kiểm tra riêng tương thích runtime
~~~

Không đưa đồng thời mọi runner và mọi extension vào test chỉ để “đảm bảo tương thích”; điều đó có thể làm test trùng, không discover được hoặc tạo xung đột state.

## 12. Cách lập ma trận tương thích có chứng cứ

Ma trận nên dựa trên **cặp môi trường đang chạy / môi trường mục tiêu**, không chỉ danh sách “JDK 8 → JDK 21”.

Một mẫu:

| Hạng mục | Hiện tại | Mục tiêu | Kiểm chứng |
| --- | --- | --- | --- |
| Java runtime | Ghi `java -version` thực tế | JDK dự kiến | Biên dịch + chạy test thực với JDK đó. |
| Test engine | JUnit 4/Jupiter/Vintage | Engine dự kiến | Số test được discover/executed/skipped. |
| Mocking engine | Artifact + version đã resolve | Artifact + version dự kiến | Mock interface, final/static/constructor nếu dùng. |
| Bytecode deps | Byte Buddy/ASM/Javassist… | Các bản tương thích | Stack trace + dependency resolution. |
| Agent | Startup/dynamic/none | Chính sách test JVM | Agent attach/init, JVM warning/error. |
| JPMS | Classpath hay module path | Config mới | Reflection/module access. |
| Coverage | JaCoCo/version | JaCoCo version mới | Test chạy có/không coverage, report hợp lệ. |
| CI | OS, vendor JDK, container | OS/vendor mục tiêu | Test fork arguments và exit code tương ứng. |
| Kết luận | `PASS/FAIL/UNKNOWN` | `PASS/FAIL/UNKNOWN` | Link evidence nội bộ / release notes. |

**Chỉ ghi `PASS` khi có bằng chứng chạy thực** hoặc tài liệu chính thức khẳng định phạm vi tương thích mà test yêu cầu. Nếu mới đọc một bài blog hoặc thấy “có người chạy được”, ghi `UNKNOWN` và bổ sung thí nghiệm trên môi trường thật.

### Lệnh khảo sát có thể dùng khi đến bước kiểm chứng

Dưới đây là **lệnh tham khảo** trên môi trường Windows/Gradle, không được chạy trong bước tác giả Markdown này:

~~~powershell
java -version

# Xem các dependency thực tế của test runtime.
.\gradlew.bat dependencies --configuration testRuntimeClasspath

# Tìm dependency quan trọng và ai kéo vào.
.\gradlew.bat dependencyInsight --dependency mockito-core --configuration testRuntimeClasspath
.\gradlew.bat dependencyInsight --dependency byte-buddy --configuration testRuntimeClasspath

# Chạy một bài test đích; tên class phải thay theo dự án thật.
.\gradlew.bat test --tests "*ShippingServiceTest"
~~~

Với Maven, có thể dùng `mvn dependency:tree -Dscope=test` và lệnh test theo cơ chế Surefire/Failsafe mà project đã cấu hình. Không suy luận runtime compatibility chỉ từ `mvn compile` vì **test runtime classpath và JVM fork** có thể khác compiler classpath.

Nếu bài test legacy dùng class name hoặc package riêng, chạy **ít nhất một test đại diện cho từng cơ chế**: interface mock, static mock, constructor mock, runner JUnit 4, mock maker inline và bài test có coverage.

## 13. Cách đọc lỗi để chọn sửa đúng tầng

| Triệu chứng | Khả năng cao thuộc tầng nào | Hướng điều tra đầu tiên |
| --- | --- | --- |
| `No tests found` | Engine/discovery/filter | Kiểm tra Jupiter/Vintage engine, annotation import, `useJUnitPlatform`, exclude filter. |
| `ClassNotFoundException: PowerMockRunner` | Dependency/classpath | Kiểm tra jar test runtime, dependency resolution, package và version. |
| `Unsupported class file major version` | Bytecode tool/JDK | Xác định thư viện parse class file, nâng dependency tương thích. |
| `InaccessibleObjectException` | JPMS/reflective access | Xác định package và requester thực từ cause; ưu tiên nâng tool/refactor. |
| `Could not initialize inline Byte Buddy mock maker` | Mockito/agent/instrumentation | Kiểm tra mock maker, JDK, attach/startup agent, bytecode deps. |
| JVM warning dynamic agent | Policy JDK và startup | Xác định tool attach; dùng hướng dẫn JDK/tool phiên bản tương ứng. |
| Test fail chỉ khi JaCoCo bật | Nhiều engine instrument bytecode | So sánh test JVM config, agent order, JaCoCo/bytecode version. |
| `NoSuchMethodError` trên Mockito/Byte Buddy | Version conflict | Xem dependency tree, tránh nhiều bản không tương thích. |
| Mockito `UnnecessaryStubbingException` | Test logic/stubbing | Xóa stub thừa; không phải vấn đề JPMS/agent. |
| Mockito `Wanted but not invoked` | Branch/injection/verification | Kiểm tra SUT dùng đúng mock; không gắn với JDK chỉ vì vừa nâng. |
| `NullPointerException` ở test Spring | Fixture/injection | Phân biệt `@Mock` với bean override trong `ApplicationContext`. |
| Test pass riêng, fail khi chạy suite | Shared state, static mock scope, lifecycle, concurrency | Tìm mock không đóng, singleton, test order, agent/classloader global state. |

Một `--add-opens` không sửa được `UnnecessaryStubbingException`. Một nâng Mockito không sửa được việc SUT tự tạo adapter khác với mock trong test. **Chẩn đoán nguyên nhân gốc giúp tránh tạo nợ cấu hình JVM vô ích.**

## 14. Khi nào giữ, khi nào chuyển, khi nào tách nhóm legacy?

Đánh giá mỗi nhóm test theo bốn tiêu chí:

1. **Rủi ro kỹ thuật:** Cần agent, classloader riêng, internal JDK reflection, version ghim hoặc quyền attach đặc biệt đến mức nào?
2. **Giá trị kiểm thử:** Test đang bảo vệ output và side effect nghiệp vụ thật, hay chỉ verify method nội bộ và implementation detail?
3. **Chi phí chuyển:** Có thể thêm interface/adapter nhỏ mà không thay hành vi production? Có đủ test hồi quy để bảo vệ migration?
4. **Chi phí duy trì:** Mỗi lần nâng JDK, JaCoCo hoặc JUnit có phải viết workaround mới? Có đội chịu trách nhiệm?

~~~mermaid
flowchart TD
    A["Một nhóm test dùng công cụ cũ"] --> B{"Có chạy ổn định trên<br/>stack mục tiêu và có bằng chứng?"}
    B -->|Có| C{"Test có giá trị và chi phí giữ thấp?"}
    C -->|Có| K["Giữ có kiểm soát<br/>ghi version + CI evidence"]
    C -->|Không| M["Lên kế hoạch cải tiến<br/>tránh rewrite vô ích"]
    B -->|Không / chưa biết| D{"Có thể tách seam<br/>interface/adapter?"}
    D -->|Có| R["Refactor từng phần<br/>JUnit Jupiter + mock/fake"]
    D -->|Không| L["Cô lập legacy tests<br/>runtime riêng có theo dõi"]
    L --> N["Tạo kế hoạch bỏ tool<br/>hoặc thay kiến trúc"]
    R --> V["Regression + integration/contract<br/>theo ranh giới"]
~~~

### Giữ công cụ cũ là hợp lý khi

- Có bằng chứng thực tế chạy trên **JDK/JUnit/CI mục tiêu**.
- Test bảo vệ hành vi quan trọng và khó thay nhanh mà không gây rủi ro.
- Version và cách khởi động agent/runner có tài liệu rõ ràng.
- Không buộc production mở quyền quá rộng hoặc dùng bản JDK không đáp ứng chính sách bảo mật.
- Có chủ sở hữu, deadline xem xét lại và kế hoạch nâng cấp nếu stack thay đổi.

### Nên ưu tiên chuyển khi

- Test phụ thuộc vào PowerMock classloader hoặc nhiều `--add-opens` không còn ổn định.
- Hành vi chính có thể cô lập bằng **constructor injection** rất nhỏ.
- Phải tắt coverage/parallelism hoặc bỏ qua test để CI xanh.
- Một thư viện không còn cung cấp bằng chứng hỗ trợ cho JDK mới.
- Test quá giòn do verify private/static implementation mà không bảo vệ kết quả nghiệp vụ.

### Có thể tạm tách nhóm legacy khi

Đội cần nâng JDK production nhưng vài test khó chuyển ngay. Có thể duy trì một job riêng dùng runtime **được phép theo chính sách tổ chức** để chạy nhóm test legacy trong giai đoạn giới hạn. Tuy nhiên **không tự động coi nhóm đó là bằng chứng tương thích với JDK production mới**. Cần xây test mới ở ranh giới quan trọng trên JDK mục tiêu và theo dõi số test legacy còn lại.

Không nên dùng “tách job” làm lý do để **skip âm thầm** cả một tập test có giá trị mà không có người chịu trách nhiệm.

## 15. JUnit, mock static và vấn đề thứ tự/chạy song song

Các test thao tác static/global state có phạm vi ảnh hưởng rộng hơn mock interface local:

- Mockito scoped static mock cần được **đóng** đúng lúc, thường bằng `try-with-resources`.
- Công cụ cũ thay class loader hoặc global registry có thể ảnh hưởng test khác khi chạy chung.
- Test được lặp hoặc chạy parallel có thể bị tranh chấp state nếu thư viện/fixture không quản lý isolation đúng.
- Một `@TestInstance(PER_CLASS)` không tự reset state của singleton, fake repository hoặc static cache.
- `Thread.sleep(...)` không đảm bảo callback async đã hoàn tất trước khi verify/cleanup.

Nếu test pass khi chạy riêng nhưng fail khi chạy suite, hãy kiểm tra **lifetime của static mock, mock session, agent state và data fixture**, không kết luận ngay là Java runtime mới “bị lỗi”.

Một bài test nghiệp vụ có logic đồng bộ đơn giản không nên cần `createStrictMock`, PowerMock hoặc agent chỉ để xác nhận “hàm phụ được gọi đúng một lần” nếu **kết quả công khai đã đủ bảo vệ hợp đồng**. Dùng verification cho tương tác cần thiết (lưu, gửi sự kiện, không gọi cổng I/O khi validation fail), không khóa test vào private call order.

## 16. Bài tập tình huống: đánh giá dự án trước khi nâng JDK

Một dự án thanh toán có các nhóm test sau:

| Nhóm | Trạng thái hiện tại |
| --- | --- |
| A | 120 test Mockito mock interface, JUnit 4; dùng `@RunWith(MockitoJUnitRunner.class)`. |
| B | 25 test PowerMock, mock static `PaymentSdk.charge(...)`, JUnit 4 runner. |
| C | 15 test JMockit, có cấu hình `-javaagent` riêng. |
| D | 40 test JUnit Jupiter + MockitoExtension, không phụ thuộc PowerMock. |
| E | 10 integration test database có JaCoCo coverage. |

Đội chuẩn bị nâng từ một JDK cũ lên JDK mới được tổ chức lựa chọn và chuyển dần sang JUnit Jupiter.

**Yêu cầu:**

1. Tạo **compatibility matrix** cho từng nhóm: JDK hiện tại/mục tiêu, test engine, mocking engine/version, agent và coverage.
2. Nêu vì sao việc thêm **JUnit Vintage** có thể giúp chạy nhóm A/B theo JUnit 4, nhưng chưa bảo đảm nhóm B hoạt động trên JDK mới.
3. Nêu bằng chứng cần thu để chứng minh nhóm C dùng JMockit đã được **attach/startup agent** đúng ở test JVM.
4. Chọn một test nhóm B và refactor: `PaymentSdk` static → `PaymentGateway` interface → `PaymentService` nhận qua constructor. Viết test JUnit Jupiter Mockito cho nhánh thành công và từ chối.
5. Giải thích vì sao test nhóm A có thể giữ tạm JUnit 4 khi runtime tương thích, thay vì chuyển 120 test cùng một lúc.
6. Nếu nhóm E chỉ fail khi bật JaCoCo, hãy liệt kê cách khoanh vùng **coverage agent vs bytecode library vs database fixture**.
7. Khi test report không còn test nhóm B nhưng build vẫn xanh, trạng thái đánh giá là `PASS` hay `FAIL/UNKNOWN`? Vì sao?
8. Xác định khi nào cần integration/contract test thật cho `PaymentGateway` dù unit test đã dùng mock.
9. Đề xuất thứ tự ưu tiên dựa trên **rủi ro vận hành** và **giá trị hợp đồng nghiệp vụ**, không dựa đơn thuần vào số test.

### Mẫu bảng quyết định

| Câu hỏi | Bằng chứng cần nộp | Quyết định có thể đưa ra |
| --- | --- | --- |
| Test có được discover và execute? | Test count/report trước–sau. | Không được coi là pass khi engine bỏ sót test. |
| JDK mục tiêu hỗ trợ agent? | Runtime logs, agent config, test sample. | Giữ, thay startup mechanism hoặc refactor. |
| Mock tool hiểu bytecode mới? | Representative tests + dependency tree. | Nâng tool/bytecode libs, không thêm cờ JVM sai mục đích. |
| Có thể thay static bằng port? | PR refactor nhỏ + unit tests + adapter checks. | Bỏ dần PowerMock/agent phụ thuộc. |
| Có hợp đồng I/O cần bảo vệ? | Integration/contract test ở đúng ranh giới. | Không dừng ở Mockito mock. |
| Tool legacy có giá trị và chạy ổn định? | Support evidence + owner + CI matrix. | Có thể giữ có thời hạn và đánh giá lại. |

## 17. Checklist trước khi quyết định giữ công cụ mocking cũ

- **Nguồn bằng chứng:** Đã đọc đúng release notes/support matrix của thư viện và JDK/JUnit đang dùng, thay vì suy đoán từ tên tool?
- **Phiên bản thực:** Biết artifact và version **được resolve ở test runtime**, kể cả dependency transitively?
- **JDK:** Class file, reflection, module encapsulation và vendor/runtime image có được kiểm tra trên JDK mục tiêu?
- **JUnit:** Test `@org.junit.Test` có đúng engine Vintage/JUnit 4? Test Jupiter có đúng extension/lifecycle?
- **Discovery:** Số test được chạy/skip có được đối chiếu trước sau migration?
- **Mock maker:** Có biết project đang dùng inline/subclass/engine đặc thù và resource plugin nào không?
- **Agent:** Startup `-javaagent` và dynamic attach có rõ owner, jar version, JVM argument và chính sách runtime?
- **JPMS:** Nếu có `--add-opens`, có nguyên nhân cụ thể và kế hoạch loại bỏ?
- **Coverage:** Đã chạy đại diện cùng JaCoCo/tool instrumentation khác, không tắt coverage để che lỗi?
- **Tính cô lập:** Static/construction mocking có làm test phụ thuộc classloader, global state hoặc thứ tự chạy?
- **Giá trị test:** Có assert output và chỉ verify tương tác thuộc hợp đồng, tránh kiểm tra private implementation?
- **Khả năng refactor:** Có thể bọc SDK/static bằng interface hoặc adapter và dùng dependency injection?
- **Tài nguyên:** Có chấp nhận chi phí giữ tool cũ về security, CI matrix, bảo trì và kỹ năng đội ngũ?
- **Ranh giới ngoài:** Có integration/contract test cần thiết cho DB, HTTP, broker hoặc SDK thật?
- **Kết luận minh bạch:** Ghi `PASS` khi có bằng chứng; `FAIL` khi đã lỗi; `UNKNOWN` khi chưa xác minh, không mặc định “CI xanh = tương thích”.
- **Quản trị nợ kỹ thuật:** Ai sở hữu nhóm legacy, version nào sẽ bỏ và mốc nào cần đánh giá lại?

**Tài liệu nền tảng để đối chiếu khi triển khai:** [JUnit Jupiter User Guide](https://docs.junit.org/current/user-guide/), [JUnit Vintage Engine](https://docs.junit.org/current/user-guide/#migrating-from-junit4-running), [Mockito documentation](https://site.mockito.org/), [Mockito MockMaker Javadoc](https://javadoc.io/doc/org.mockito/mockito-core/latest/org/mockito/plugins/MockMaker.html), [JDK Instrumentation API](https://docs.oracle.com/en/java/javase/21/docs/api/java.instrument/java/lang/instrument/package-summary.html), [OpenJDK JEP 451](https://openjdk.org/jeps/451), [EasyMock documentation](https://easymock.org/), [JaCoCo documentation](https://www.jacoco.org/jacoco/trunk/doc/) và tài liệu/phát hành của **đúng phiên bản** PowerMock/JMockit trong dự án. Các đường dẫn “latest” chỉ phục vụ tra cứu; **không thay thế** việc kiểm tra hỗ trợ chính xác của một phiên bản đã khóa.

**Ghi nhớ:** Trước khi giữ một công cụ mocking legacy, hãy xác minh **JDK/class file, JUnit engine/runner, mock maker, agent/JPMS, coverage và hành vi nghiệp vụ** như các lớp độc lập. JUnit Vintage có thể chạy JUnit 4 test trên Platform nhưng không tự làm PowerMock/JMockit tương thích với JDK mới. Agent warning không đồng nghĩa mọi test đã hỏng; `--add-opens` cũng không sửa mọi lỗi bytecode. Khi có thể, chuyển logic khó mock sang **interface/adapter được inject**, giữ test nghiệp vụ nhanh bằng Mockito/EasyMock, và bổ sung integration/contract test tại ranh giới ngoài thực sự cần xác nhận. Chỉ quyết định **giữ, cô lập có thời hạn hoặc thay thế** dựa trên bằng chứng chạy thật và chi phí duy trì, không dựa vào giả định hay số lượng test xanh.

