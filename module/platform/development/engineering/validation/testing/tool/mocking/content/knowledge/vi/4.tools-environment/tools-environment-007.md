# Byte Buddy, instrumentation và vai trò của Java agent

Trong unit test Java, câu lệnh `Mockito.mock(PaymentGateway.class)` trông rất đơn giản: ta có một đối tượng thay thế để cấu hình kết quả bằng `when(...).thenReturn(...)` và kiểm tra tương tác bằng `verify(...)`. Đằng sau API đó, JVM phải tạo ra hoặc điều chỉnh một kiểu đối tượng sao cho lời gọi phương thức có thể được Mockito kiểm soát. **Byte Buddy** là thư viện sinh và biến đổi bytecode mà Mockito sử dụng để thực hiện phần công việc cấp thấp này. **Java agent** và API **`java.lang.instrument`** cung cấp khả năng tham gia vào quá trình nạp hoặc định nghĩa lại class bên trong JVM, đặc biệt hữu ích cho cơ chế *inline mocking*.

Bài học thuộc chương **Công cụ và môi trường** của module mocking: mục tiêu là hiểu quan hệ giữa Mockito, Byte Buddy, instrumentation và JVM agent; nhận biết khi nào cần cấu hình agent cho test; phân biệt giới hạn kỹ thuật với cách thiết kế unit test bền vững. Ví dụ sử dụng Java 17+ và Mockito 5, kèm lưu ý riêng cho JDK 21 trở lên.

## 1. Bức tranh tổng thể: ai làm việc gì?

~~~mermaid
flowchart TD
    T["JUnit Jupiter<br/>Chạy test, assertion"] --> M["Mockito<br/>mock / stub / verify"]
    M --> K["Mock maker<br/>chọn cơ chế tạo mock"]
    K --> B["Byte Buddy<br/>sinh / biến đổi bytecode"]
    B --> S["Tạo class mới<br/>subclass-based"]
    B --> I["Instrumentation<br/>inline / class transformation"]
    I --> A["Java agent<br/>cung cấp Instrumentation"]
    A --> J["JVM<br/>class loading / redefine / retransform"]
~~~

- **JUnit Jupiter** quản lý vòng đời test, `@Test` và các phép khẳng định. JUnit không tự tạo Mockito mock.
- **Mockito** cung cấp API hướng đến ý định kiểm thử: tạo double, stub đầu ra, matcher, `verify`, `ArgumentCaptor`.
- **Mock maker** là thành phần phía sau Mockito quyết định cách tạo mock. Các cơ chế khác nhau có phạm vi hỗ trợ khác nhau.
- **Byte Buddy** tạo hoặc thay đổi bytecode của class JVM. Thư viện này không tự biết kịch bản kiểm thử nghiệp vụ.
- **`java.lang.instrument.Instrumentation`** là giao diện do JVM cấp cho agent để đăng ký `ClassFileTransformer`, định nghĩa lại hoặc chuyển đổi lại class khi JVM hỗ trợ.
- **Java agent** là mã chạy trong cùng tiến trình JVM của chương trình hoặc test. Nó là một cách để có quyền truy cập `Instrumentation` và cài bộ biến đổi class.

**Điểm cần nhớ:** Mockito là API testing ở tầng cao; Byte Buddy và instrumentation là cơ chế ở tầng thấp. Viết unit test thông thường không đồng nghĩa với việc phải tự viết Java agent.

## 2. Bytecode, class loader và sinh class động

Java source được biên dịch thành bytecode trong file `.class`. JVM nạp class thông qua class loader, xác minh và thực thi bytecode. Byte Buddy cho phép tạo bytecode mới ngay lúc chạy mà lập trình viên không phải tự ghép từng opcode.

Ba thao tác thường được nhắc đến:

| Thao tác | Ý nghĩa | Điểm cần lưu ý |
| --- | --- | --- |
| **Subclassing** | Tạo class con mới kế thừa một class/triển khai một interface. | Có thể ghi đè phương thức phù hợp; không thể kế thừa class `final` hoặc ghi đè phương thức `final`. |
| **Redefinition** | Tạo định nghĩa bytecode mới thay cho một class. | Khi thay đổi class **đã nạp**, JVM thường giới hạn những thay đổi cấu trúc như thêm/bớt field hoặc method. |
| **Rebasing** | Biến đổi class và giữ đường truy cập đến một số triển khai phương thức gốc. | Không nên giả định rebasing có thể áp dụng tùy ý cho class đã nạp bởi giới hạn HotSwap của JVM. |

Ví dụ, Byte Buddy có thể sinh subclass cho một class Java thông thường mà **không cần agent**:

~~~java
// Greeting.java
public class Greeting {
    public String message() {
        return "Xin chào từ class gốc";
    }
}
~~~

~~~java
// ByteBuddyDemo.java
import net.bytebuddy.ByteBuddy;
import net.bytebuddy.implementation.FixedValue;

import static net.bytebuddy.matcher.ElementMatchers.named;

public class ByteBuddyDemo {
    public static void main(String[] args) throws Exception {
        Class<? extends Greeting> generated = new ByteBuddy()
            .subclass(Greeting.class)
            .method(named("message"))
            .intercept(FixedValue.value("Xin chào từ class sinh động"))
            .make()
            .load(Greeting.class.getClassLoader())
            .getLoaded();

        Greeting greeting = generated.getDeclaredConstructor().newInstance();

        System.out.println(greeting.message());
        // Xin chào từ class sinh động
        System.out.println(new Greeting().message());
        // Xin chào từ class gốc
    }
}
~~~

Để chạy ví dụ độc lập, cần dependency `net.bytebuddy:byte-buddy` với phiên bản tương thích JDK của dự án. Class `Greeting` phải có thể được subclass và phương thức `message()` phải có thể ghi đè. `.make()` tạo bytecode; `.load(...)` đưa kiểu mới vào JVM qua class loader; `getLoaded()` lấy đối tượng `Class`. Class gốc vẫn giữ nguyên, nên một `new Greeting()` không trở thành đối tượng mock.

Đây là một ví dụ về **code generation**, chưa phải instrumentation của class đã nạp. Với class `final`, chiến lược tạo subclass đơn thuần không đủ để chặn lời gọi phương thức — đây là lý do cơ chế inline và instrumentation quan trọng.

## 3. Instrumentation là gì?

Java cung cấp package chuẩn `java.lang.instrument` cho các công cụ muốn quan sát hoặc biến đổi định nghĩa class. Một agent nhận đối tượng `Instrumentation` từ JVM rồi có thể làm những việc như:

1. Đăng ký một `ClassFileTransformer` bằng `addTransformer(...)` để can thiệp bytecode tại thời điểm nạp class.
2. Yêu cầu `retransformClasses(...)` để chuyển đổi lại các class đã nạp, nếu JVM và cấu hình agent hỗ trợ.
3. Yêu cầu `redefineClasses(...)` để thay bytecode của class đã nạp, khi JVM cho phép.
4. Hỏi khả năng môi trường với `isRetransformClassesSupported()`, `isRedefineClassesSupported()` và `isModifiableClass(...)`.

~~~mermaid
sequenceDiagram
    participant VM as JVM
    participant AG as Java agent
    participant TR as ClassFileTransformer
    participant CL as Class loader
    VM->>AG: premain(..., Instrumentation)
    AG->>VM: addTransformer(...)
    CL->>VM: Yêu cầu nạp class
    VM->>TR: transform(bytecode)
    TR-->>VM: bytecode mới hoặc null
    VM-->>CL: Class được định nghĩa
~~~

Nếu transformer trả `null`, JVM có thể dùng bytecode chưa đổi từ transformer đó; nếu trả một mảng byte mới, JVM tiếp tục quy trình kiểm tra và nạp class theo quy tắc của nó.

**Class đang được nạp** và **class đã nạp** không giống nhau. Một transformer được đăng ký hôm nay thường ảnh hưởng các lần nạp class tương lai. Muốn thay đổi class đã nạp có thể cần chiến lược retransformation/redefinition, quyền phù hợp và hỗ trợ từ JVM. Một số thay đổi cấu trúc (ví dụ thêm field mới vào class đang chạy) không được HotSwap tiêu chuẩn cho phép. Không nên mặc định instrumentation làm được mọi sửa đổi bytecode trong mọi JVM.

## 4. Java agent: `premain`, `agentmain` và manifest

Một Java agent thường được đóng gói thành JAR có manifest khai báo entry point. Có hai đường khởi động quan trọng:

| Cách khởi động | Entry point | Thời điểm | Ý nghĩa với test |
| --- | --- | --- | --- |
| **Startup agent** với `-javaagent:path/to/agent.jar` | `premain(String, Instrumentation)` | JVM gọi trước `main` của ứng dụng. | Cách khởi động minh bạch; thích hợp cấu hình agent cho JVM chạy test. |
| **Dynamic attach** vào JVM đang chạy | `agentmain(String, Instrumentation)` | Sau khi tiến trình đã khởi động, nếu cơ chế attach được hỗ trợ và cho phép. | Thuận tiện cho công cụ nhưng phụ thuộc chính sách, quyền và phiên bản JVM. |

Ví dụ agent tối thiểu chỉ **đọc khả năng** instrumentation mà không thay bytecode:

~~~java
// src/demo/ProbeAgent.java
package demo;

import java.lang.instrument.Instrumentation;

public final class ProbeAgent {
    private ProbeAgent() {}

    public static void premain(String agentArgs, Instrumentation inst) {
        inspect("premain", inst);
    }

    public static void agentmain(String agentArgs, Instrumentation inst) {
        inspect("agentmain", inst);
    }

    private static void inspect(String entryPoint, Instrumentation inst) {
        System.out.println("Agent entry: " + entryPoint);
        System.out.println("Can redefine: "
            + inst.isRedefineClassesSupported());
        System.out.println("Can retransform: "
            + inst.isRetransformClassesSupported());
    }
}
~~~

~~~java
// src/demo/Main.java
package demo;

public class Main {
    public static void main(String[] args) {
        System.out.println("Application main");
    }
}
~~~

Manifest của JAR agent, ví dụ file `agent-manifest.mf` (giữ ký tự xuống dòng cuối file):

~~~text
Manifest-Version: 1.0
Premain-Class: demo.ProbeAgent
Agent-Class: demo.ProbeAgent
~~~

Có thể xây dựng và chạy minh họa ở thư mục chứa `src/demo`:

~~~bash
javac -d out src/demo/ProbeAgent.java src/demo/Main.java
jar cfm probe-agent.jar agent-manifest.mf -C out .
java -javaagent:probe-agent.jar -cp out demo.Main
~~~

Kết quả dự kiến: thông tin từ `premain` in trước dòng `Application main`; giá trị hỗ trợ `redefine/retransform` tùy JVM. Hai entry trong manifest được đưa ra để **minh họa** cả hai con đường. Lệnh trên chỉ sử dụng `premain`; việc khai báo `Agent-Class` không tự động thực hiện dynamic attach hay chạy `agentmain`.

Muốn agent thật sự hỗ trợ retransformation/redefinition cần khai báo khả năng tương ứng trong manifest (ví dụ `Can-Retransform-Classes` hoặc `Can-Redefine-Classes`) và JVM phải hỗ trợ. Không nên bật những quyền này nếu agent không sử dụng.

### Agent thay đổi bytecode như thế nào khi dùng Byte Buddy?

Thay vì tự triển khai `ClassFileTransformer` và xử lý bytecode thô, Byte Buddy cung cấp `AgentBuilder`. Ví dụ sau là **đoạn minh họa** đặt bên trong `premain` của một agent có dependency Byte Buddy:

~~~java
import net.bytebuddy.agent.builder.AgentBuilder;
import net.bytebuddy.implementation.FixedValue;

import static net.bytebuddy.matcher.ElementMatchers.named;

// Giả sử có class demo.StatusService với String status()
new AgentBuilder.Default()
    .type(named("demo.StatusService"))
    .transform((builder, type, classLoader, module, protectionDomain) ->
        builder.method(named("status"))
               .intercept(FixedValue.value("testing"))
    )
    .installOn(inst);
~~~

Agent này nhắm vào class có tên `demo.StatusService`, biến đổi phương thức `status()` phù hợp khi class được nạp. Đây **không phải** API Mockito; trong ứng dụng thật phải giới hạn phạm vi matcher và xử lý loại phương thức, class loader, khả năng tương thích, thứ tự các agent. Cấu hình `AgentBuilder` như trên mặc định nhằm vào những class được nạp sau khi transformer được cài; muốn tác động class đã nạp cần xem xét chiến lược riêng.

## 5. Mockito dùng Byte Buddy và agent ở đâu?

Giả sử có một cộng tác viên `final`:

~~~java
final class PricingGateway {
    String requestPrice(String sku) {
        throw new IllegalStateException(
            "Không được gọi hệ thống thật trong unit test"
        );
    }
}
~~~

Một unit test sử dụng Mockito như sau:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

import org.junit.jupiter.api.Test;

class PricingServiceTest {
    @Test
    void stubDuocLoiGoiTrenFinalClass() {
        PricingGateway gateway = mock(PricingGateway.class);
        when(gateway.requestPrice("SKU-7")).thenReturn("125000");

        assertEquals("125000", gateway.requestPrice("SKU-7"));
    }
}
~~~

Với **Mockito 5 và inline mock maker mặc định**, ví dụ này có thể mock class `final` trong môi trường JVM được hỗ trợ. Điều đó khác với subclassing thuần: Mockito có thể sử dụng instrumentation để xử lý lớp không thể kế thừa bình thường. Khi chỉ dùng `when` để cung cấp giá trị trả về, mock đang đảm nhiệm vai trò **stub**; `verify` chỉ cần thiết nếu bài test thực sự phải chứng minh một tương tác.

Không nên coi **Byte Buddy = Mockito**:

- Byte Buddy không tự quyết định lời gọi nào phải trả về `"125000"`. Mockito quản lý stubbing, matcher, lịch sử lời gọi và xác minh.
- Mockito thường sử dụng Byte Buddy bên dưới nhưng không yêu cầu người viết test gọi `AgentBuilder` hay sửa bytecode trực tiếp.
- `mockito-core` và `byte-buddy-agent` là những artifact có vai trò khác nhau. Không phải mọi thao tác tạo mock đều cần người dùng cấu hình riêng một Java agent.
- Những khả năng như mock static, constructor hoặc một số class `final` cần cơ chế tương thích; hỗ trợ thực tế còn tùy phiên bản Mockito, mock maker, JDK và môi trường triển khai (ví dụ Android khác JVM chuẩn).

Khi chương trình có thiết kế kiểm thử tốt, một interface nhỏ cấp qua constructor vẫn là ranh giới dễ đọc hơn việc mock mọi constructor hoặc static method. Việc inline mocking khả thi về kỹ thuật không đồng nghĩa đó là lựa chọn đầu tiên cho mọi test.

## 6. Vì sao JDK 21 trở lên có thể cảnh báo về dynamic agent?

Từ JDK 21, **JEP 451** đưa ra cảnh báo khi agent được **nạp động** vào JVM đang chạy. Mục đích là chuẩn bị cho chính sách bảo toàn tính toàn vẹn của JVM nghiêm ngặt hơn. Một bản Mockito sử dụng inline mock maker có thể cần instrumentation và thử cài agent khi chạy test; tùy cấu hình, việc này có thể sinh cảnh báo hoặc thất bại nếu JVM không cho phép attach.

Ví dụ thông điệp thường gặp có dạng:

~~~text
WARNING: A Java agent has been loaded dynamically (...)
WARNING: Dynamic loading of agents will be disallowed by default in a future release
~~~

Phân biệt chính xác:

- **`-javaagent:...`:** cho phép JVM khởi động cùng agent ngay từ đầu. Đây là cách cấu hình chủ động được tài liệu Mockito đề cập cho các test JVM cần inline instrumentation.
- **`-XX:+EnableDynamicAgentLoading`:** tùy JVM, cho phép/đồng ý rõ ràng với cơ chế *nạp agent động* và có thể làm biến mất cảnh báo liên quan. Cờ này **không thay thế** đường dẫn agent startup và không giải quyết mọi vấn đề tương thích.
- **`-XX:-EnableDynamicAgentLoading`:** dùng để kiểm tra môi trường khi không cho phép dynamic attach (nếu JVM hỗ trợ tùy chọn này).
- **`-Djdk.instrument.traceUsage`:** có thể giúp xác định nơi gọi API `Instrumentation` khi điều tra cấu hình; không phải cách tạo mock.
- **Thông báo cảnh báo khác lỗi:** nếu test chạy thành công thì cần xử lý cấu hình một cách có chủ đích; nếu Mockito ném lỗi khởi tạo mock maker hoặc agent attach, phải kiểm tra nguyên nhân cụ thể trước.

JEP 451 không tuyên bố rằng mọi `-javaagent` bị cấm. Cảnh báo nhắm tới **dynamic loading**; startup agent là trường hợp riêng. Lộ trình và mặc định chính xác có thể thay đổi theo bản JDK/vendor nên hãy kiểm tra tài liệu của runtime đang sử dụng.

### Ví dụ cấu hình Mockito như startup agent trong Gradle

Khi JDK hoặc chính sách CI yêu cầu, có thể cấp **JAR `mockito-core`** làm `-javaagent` cho **test JVM**. Ví dụ Gradle Kotlin DSL dưới đây thể hiện nguyên tắc; thay phiên bản minh họa bằng phiên bản đã được quản lý trong dự án:

~~~kotlin
// build.gradle.kts
plugins {
    java
}

repositories {
    mavenCentral()
}

val mockitoVersion = "5.18.0" // Ví dụ, không phải bản mới nhất
val mockitoAgent = configurations.create("mockitoAgent")

dependencies {
    testImplementation("org.junit.jupiter:junit-jupiter:5.12.2")
    testImplementation(
        "org.mockito:mockito-junit-jupiter:" + mockitoVersion
    )
    add(
        mockitoAgent.name,
        "org.mockito:mockito-core:" + mockitoVersion
    ) {
        isTransitive = false
    }
}

tasks.withType<Test>().configureEach {
    useJUnitPlatform()
    jvmArgs("-javaagent:" + mockitoAgent.singleFile.absolutePath)
}
~~~

Trong dự án dùng Gradle Configuration Cache, cách truyền đường dẫn bằng `CommandLineArgumentProvider` thường phù hợp hơn để quản lý input và khả năng tái sử dụng task. Đoạn trên tối giản để nhìn rõ **JAR được cấp cho JVM thực thi test**; chỉ thêm khi môi trường có nhu cầu, tránh cấu hình agent ở nhầm tiến trình Gradle daemon thay vì test worker.

Với Maven, nguyên tắc tương tự là cấu hình `-javaagent:/path/to/mockito-core.jar` qua `argLine` của Maven Surefire/Failsafe, bảo đảm không ghi đè các đối số JVM khác như agent coverage của JaCoCo. Không suy đoán đường dẫn Maven local cache cố định cho mọi máy.

## 7. Instrumentation và chất lượng unit test là hai vấn đề khác nhau

Có thể dùng Byte Buddy hoặc inline mock maker để kiểm soát những cấu trúc khó thay thế. Tuy vậy, nếu một service chỉ kiểm thử được khi phải mock các static call, constructor nội bộ và class `final` ở nhiều tầng, đó có thể là dấu hiệu phụ thuộc được tạo ở vị trí khó cô lập.

Ví dụ kém linh hoạt:

~~~java
class OrderService {
    boolean submit(Order order) {
        PaymentApiClient client = new PaymentApiClient();
        return client.charge(order.amount());
    }
}
~~~

Ví dụ dễ kiểm thử hơn:

~~~java
interface PaymentPort {
    boolean charge(long amount);
}

class OrderService {
    private final PaymentPort payment;

    OrderService(PaymentPort payment) {
        this.payment = payment;
    }

    boolean submit(Order order) {
        return payment.charge(order.amount());
    }
}
~~~

Khi ranh giới rõ ràng, Mockito chỉ cần `mock(PaymentPort.class)`, stub một kết quả cần thiết và assert đầu ra. Test tránh phụ thuộc vào cách service tạo HTTP client. Những kiểm chứng như HTTP header, timeout và response parsing nên có test riêng cho adapter thật.

| Mục tiêu | Cách thường phù hợp | Có cần agent riêng trong test? |
| --- | --- | --- |
| Mock interface để unit test service | Mockito hoặc stub tự viết | Thường không cần tự cấu hình agent; tùy mock maker/JDK. |
| Mock class `final` với Mockito 5 | Inline mock maker | Có thể cần instrumentation/agent phù hợp. |
| Tạo subclass động của class không `final` bằng Byte Buddy | `new ByteBuddy().subclass(...)` | Không cần Java agent chỉ để tạo class mới. |
| Chặn bytecode lúc class được nạp trong toàn JVM | `ClassFileTransformer` / Byte Buddy `AgentBuilder` | Cần agent hoặc nguồn `Instrumentation`. |
| Biến đổi lại class đã nạp | Retransformation/redefinition | Cần `Instrumentation` và hỗ trợ của JVM; bị giới hạn HotSwap. |
| Kiểm tra SQL, HTTP thật | Integration test với database/test server | Java agent mocking không thay thế kiểm thử tích hợp. |

## 8. Lỗi thường gặp và hướng chẩn đoán

| Dấu hiệu | Điều cần xem xét | Cách xử lý |
| --- | --- | --- |
| `MockitoInitializationException` hoặc lỗi khởi tạo inline mock maker | JVM không cho instrumentation, agent attach bị chặn, mock maker không tương thích | Đọc phần `Caused by` của stack trace; kiểm tra JDK, Mockito, Byte Buddy và cấu hình test JVM. |
| Cảnh báo `A Java agent has been loaded dynamically` | Agent được nạp sau khi JVM khởi động | Ưu tiên cấu hình startup `-javaagent` theo tài liệu phiên bản Mockito/JDK nếu cần. |
| `Could not modify all classes` khi mock final/static | Class không thể sửa hoặc giới hạn bytecode/JVM | Kiểm tra loại class, giới hạn mock maker và phương án cô lập qua interface. |
| `UnsupportedOperationException` khi retransformation | JVM hoặc agent chưa khai báo/hỗ trợ khả năng tương ứng | Kiểm tra `isRetransformClassesSupported()` và manifest agent. |
| `VerifyError` hoặc `LinkageError` sau biến đổi | Bytecode không hợp lệ, xung đột class loader hoặc biến đổi không tương thích | Giới hạn matcher, kiểm tra chuỗi transformer, class loader và log Byte Buddy/JVM. |
| Test fail khi thay đổi cài đặt JVM mặc dù code nghiệp vụ không đổi | Mock maker phụ thuộc instrumentation và chính sách runtime | Ghim/đồng bộ dependency tương thích; ghi lại JDK test; xác minh startup agent khi cần. |
| Test gãy sau refactor dù kết quả vẫn đúng | Mockito đang `verify` quá nhiều tương tác nội bộ | Chỉ verify tác động thuộc hợp đồng, dùng assertion cho kết quả công khai. |

Khi gặp lỗi mock maker, đừng vội thay bằng `-XX:+EnableDynamicAgentLoading` cho mọi môi trường. Trước hết xác định **JVM nào chạy test**, agent khởi động ở đâu, warning hay exception nào xuất hiện, và tổ hợp phiên bản có được hỗ trợ hay không. Một thay đổi cấu hình có thể sửa lỗi cục bộ nhưng không giải quyết được lý do vì sao mã cần instrument.

## 9. Bài tập tự kiểm tra

**Tình huống A.** Bạn cần stub một `InventoryGateway` là interface trong unit test của `OrderService`. Có nhất thiết phải viết Java agent riêng không?

**Tình huống B.** Bạn dùng `new ByteBuddy().subclass(FinalGateway.class)` và gặp lỗi. Vì sao lối tiếp cận đó không phù hợp? Nếu chọn Mockito thì điều kiện kỹ thuật nào có thể phát sinh?

**Tình huống C.** Trong JDK 21+, test có cảnh báo dynamic agent nhưng vẫn pass. Hãy phân biệt `-javaagent` với `-XX:+EnableDynamicAgentLoading` và giải thích vì sao cấu hình cần gắn vào JVM chạy test.

**Tình huống D.** Một class đã được JVM nạp. Bạn cài `AgentBuilder` chỉ để đón các lần nạp mới rồi mong class đó lập tức thay đổi. Giả định nào chưa đúng?

**Gợi ý đáp án:**

1. Không. Mockito hoặc stub Java tự viết có thể thay thế interface. Cơ chế agent là chi tiết triển khai/phụ thuộc môi trường, không phải yêu cầu bạn tự tạo agent cho từng unit test.
2. Class `final` không thể bị kế thừa. Mockito 5 có inline mock maker cho nhiều trường hợp `final` nhưng cần instrumentation được hỗ trợ; dự án có thể phải cấu hình startup Java agent.
3. `-javaagent` cài agent ngay lúc khởi động JVM; cờ `EnableDynamicAgentLoading` điều khiển khả năng nạp động. Gradle/Maven có thể có nhiều tiến trình JVM, nên cờ cho build tool không tự động áp dụng đúng test worker.
4. Transformer mới không mặc nhiên thay đổi class đã nạp. Cần chiến lược retransformation/redefinition khi có hỗ trợ, tuân thủ hạn chế của JVM và khả năng được khai báo trong agent.

## 10. Tài liệu gốc để tra cứu

- [Byte Buddy — giới thiệu và hướng dẫn sinh/biến đổi class](https://bytebuddy.net/)
- [Byte Buddy tutorial — agent, redefinition, rebasing và giới hạn HotSwap](https://bytebuddy.net/partial/tutorial.partial.html)
- [Java SE 26 API — `java.lang.instrument`](https://docs.oracle.com/en/java/javase/26/docs/api/java.instrument/java/lang/instrument/package-summary.html)
- [Mockito API — inline mock maker và cấu hình agent cho Java 21+](https://javadoc.io/doc/org.mockito/mockito-core/latest/org/mockito/Mockito.html)
- [OpenJDK JEP 451 — Prepare to Disallow the Dynamic Loading of Agents](https://openjdk.org/jeps/451)

**Kết luận:** Byte Buddy giúp tạo và biến đổi class; Java agent và `Instrumentation` mở đường cho can thiệp vào quá trình nạp hoặc tái định nghĩa bytecode của JVM; Mockito gói các cơ chế đó thành API kiểm thử dễ dùng. Hiểu tầng kỹ thuật này giúp chẩn đoán lỗi mock maker và JDK, đồng thời giữ trọng tâm của unit test ở hành vi nghiệp vụ: **stub để kiểm soát kịch bản, verify có chọn lọc, và ưu tiên ranh giới phụ thuộc rõ ràng để test không dễ vỡ khi refactor.**

