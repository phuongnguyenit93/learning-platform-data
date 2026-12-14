# Ảnh hưởng của reflection, mã sinh và hành vi framework

## 1. Vấn đề: cảnh báo có thể sai vì công cụ chưa nhìn đúng chương trình

Một ứng dụng Java hiện đại ít khi chỉ gồm các lời gọi được viết trực tiếp trong `main`. Framework có thể khởi tạo đối tượng, gán dependency, gọi controller theo request, thực hiện validation, tạo proxy và gọi callback. Một số lớp hoặc phương thức được sinh ra trong quá trình build hay ngay lúc chạy. Ngoài ra, **reflection** cho phép chọn và gọi phương thức từ tên lớp, tên method hoặc metadata runtime.

Các khả năng đó tạo ra một khoảng cách quan trọng:

- **Chương trình thực thi** gồm code người viết, code được sinh, thư viện, framework và những hành vi được liên kết động.
- **Chương trình trong mô hình phân tích** chỉ gồm các lớp, cạnh call graph, tác dụng phụ, entry point và hợp đồng mà analyzer biết hoặc xấp xỉ.

Nếu hai phạm vi không khớp, kết quả có thể sai theo hai hướng: **false positive** (cảnh báo một đường lỗi không thể xảy ra trong phạm vi thực được xét) hoặc **false negative** (không báo lỗi dù có đường lỗi thực tế). Một lần quét không phát hiện gì cũng có thể là **`UNKNOWN` hoặc chưa đầy đủ**, chứ không đồng nghĩa đã chứng minh an toàn.

Bài **Ảnh hưởng của reflection, mã sinh và hành vi framework** thuộc chương **Cảnh báo sai và bỏ sót**, trong module `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS`. Chúng ta sẽ vận dụng CFG, data flow, symbolic execution/diễn giải trừu tượng, mô hình thư viện và phân tích liên phương thức trên Java source/bytecode để giải thích sai lệch, tìm bằng chứng và xử lý cảnh báo trong IDE, build và CI.

**Sau bài này, bạn có thể:**

1. Phân biệt *lỗi của code* với *giới hạn mô hình* khi gặp reflection, generated code, dependency injection, AOP hoặc callback.
2. Chỉ ra những cạnh call graph và luồng dữ liệu có thể bị thiếu hoặc bị thêm quá rộng.
3. Phân biệt mã **sinh tại build**, **sinh tại runtime** và **được framework tự động gọi**.
4. Xây ví dụ Java minh họa cảnh báo sai về nullness, luồng taint bị bỏ sót và hiệu ứng của validation/proxy.
5. Viết ghi chú triage nêu rõ *đường thực thi, cấu hình, artifact, giả định và mức độ chắc chắn*, thay vì suppress theo cảm tính.

## 2. Định nghĩa false positive và false negative có điều kiện

Đầu tiên phải xác định **thuộc tính** mà rule kiểm tra, ví dụ "receiver có thể `null` tại lời gọi `length()`" hoặc "dữ liệu không tin cậy có thể tới SQL sink qua đường khả thi".

| Kết quả phân tích | Lỗi thuộc loại đang xét thực sự khả thi | Lỗi đó không khả thi |
| --- | --- | --- |
| **Công cụ báo nguy cơ/lỗi** | *True positive* nếu mô tả đúng. | *False positive*. |
| **Công cụ không báo nguy cơ/lỗi** | *False negative* nếu rule được kỳ vọng bao phủ trường hợp ấy. | *True negative* trong phạm vi đã xét. |

**Bảng chỉ áp dụng khi biết phạm vi và tiêu chí của rule.** Một lỗ hổng thuộc loại công cụ không hỗ trợ không phải bằng chứng công cụ đã "chứng minh không lỗi". Nếu phân tích dừng vì timeout, bỏ qua file hoặc gặp target chưa phân giải, kết quả cần được ghi là **không hoàn tất/không kết luận** ở vùng tương ứng; không nên tự chuyển sang *true negative*.

### 2.1. Xấp xỉ call graph và trạng thái chương trình

Gọi `CG_real` là các quan hệ gọi có thể xảy ra trong một tập deployment/entry point cụ thể, `CG_model` là đồ thị analyzer sử dụng. Hai dạng sai lệch khái niệm:

```text
CG_real có cạnh e nhưng CG_model không có e:
    -> analyzer có thể bỏ sót method, sanitizer, source hay sink ở đích e.

CG_model có cạnh f nhưng f không thể xảy ra trong runtime thực:
    -> analyzer có thể giữ trạng thái hoặc sink giả, gây cảnh báo thừa.
```

Không được kết luận "thiếu cạnh luôn tạo false negative" hoặc "thừa cạnh luôn tạo false positive". Tùy thuộc **mục tiêu và mô hình tiếp theo**, thiếu cạnh có thể khiến analyzer bỏ qua một sanitizer và báo thừa; thêm cạnh giả có thể làm dữ liệu bị hợp thành trạng thái không chính xác. Cần **truy dấu cụ thể** xem dữ liệu/điều kiện nào thay đổi.

### 2.2. Cùng một warning có thể hợp lý ở một deployment, sai ở deployment khác

Nếu một interface có hai implementation, một trả `null` và một không, cảnh báo NPE có thể là **đúng** khi runtime cho phép cả hai, nhưng là **false positive** trong cấu hình chỉ có implementation khác `null` và receiver không thể đến implementation còn lại. Vì thế, một nhận xét "đây là FP" nên ghi rõ **classpath, plugin, module, configuration, entry point và assumptions**, không chỉ trỏ vào một dòng Java.

## 3. Bức tranh tổng thể: ba nguồn động làm biến dạng call graph

```mermaid
flowchart TD
    A["Java source người viết"] --> B["Biên dịch / generated source / bytecode"]
    B --> C["Artifacts: class, JAR, module"]
    C --> D["Analyzer: CFG, call graph, summaries"]
    C --> E["JVM runtime + framework + class loader"]
    R["Reflection: tên class/method động"] --> E
    G["Runtime proxies, callback, DI"] --> E
    R -. "cần mô hình hoá target" .-> D
    G -. "cần entry points/framework summaries" .-> D
    E --> F["Đường chạy thực có thể xảy ra"]
    D --> H["Các đường được analyzer suy luận"]
    F -. "so sánh theo thuộc tính" .-> H
```

Ba câu hỏi chẩn đoán là:

1. **Ai tạo ra code?** Lập trình viên, annotation processor, generator, runtime proxy, dynamic compiler hoặc native component?
2. **Ai gọi code?** Lời gọi tĩnh trong Java, reflective invocation, framework dispatcher, scheduler, container, event bus hoặc JNI callback?
3. **Analyzer biết những gì?** Source sau generation, classfile được quét, classpath/module path, cấu hình framework, entry points, summaries và ngân sách phân tích?

Nếu không trả lời được ba câu ấy, chưa thể phân loại một cảnh báo thành FP hoặc FN một cách đáng tin.

## 4. Reflection làm đích gọi không hiện rõ trên cú pháp

### 4.1. Lời gọi trực tiếp so với lời gọi phản chiếu

Với lời gọi trực tiếp:

```java
static String direct(String text) {
    return text.trim();
}
```

Analyzer thường có thể nhận ra signature `String.trim()` từ AST hoặc bytecode `invokevirtual`. Với reflection:

```java
import java.lang.reflect.Method;

static Object reflect(Object receiver, String methodName, String argument)
        throws ReflectiveOperationException {
    Method method = receiver.getClass().getMethod(methodName, String.class);
    return method.invoke(receiver, argument);
}
```

Tên `methodName` có thể là biến nhận từ cấu hình. Trong bytecode, lời gọi được thấy rõ là `getMethod(...)` và `Method.invoke(...)`; đích nghiệp vụ **không xuất hiện như một callsite trực tiếp tới `SomeService.handle`**. Muốn nối được target, analyzer phải theo dõi giá trị `receiver`, tên phương thức, overload và kiểu tham số, rồi mô hình hóa `invoke`.

### 4.2. Khi tên target là hằng hoặc tập hữu hạn

```java
Method method = Handler.class.getMethod("handle", String.class);
method.invoke(handler, userInput);
```

Khi `Handler.class`, tên `handle` và descriptor được biết, analyzer hỗ trợ reflection/constant propagation có thể dựng cạnh tới đúng method hoặc một tập implementation phù hợp. Trái lại, nếu tên class lấy từ plugin configuration:

```java
Class<?> type = Class.forName(configuredClassName);
Object target = type.getDeclaredConstructor().newInstance();
type.getMethod("handle", String.class).invoke(target, userInput);
```

tập ứng viên phụ thuộc **giá trị cấu hình và những class thực sự có thể nạp**. Nếu artifact plugin chưa có khi quét, analyzer không thể mặc định biết đủ đích. Một số công cụ sẽ giữ `unknown target` hoặc gọi mọi class khả dĩ; một số có cấu hình **reflection hints** hoặc special models. Không có chính sách chung cho mọi tool.

### 4.3. Reflection còn tạo cạnh ngoại lệ

`Method.invoke` có thể ném lỗi do tra cứu/truy cập, hoặc bọc ngoại lệ do target ném trong `InvocationTargetException`. Một analyzer chỉ nhìn đường trả bình thường có thể bỏ sót đường qua `catch`, cleanup hay rollback. Khi triage một cảnh báo liên quan reflection, hãy xem **cả target, receiver, data-flow và exceptional CFG**, không chỉ việc một chuỗi tên lớp có vẻ hợp lý.

### 4.4. Hành vi nạp lớp không chỉ dựa trên tên nhị phân

Hai class có cùng tên nhị phân nhưng được định nghĩa bởi **hai class loader khác nhau** không tự động là cùng class runtime. Khả năng nạp và sử dụng lớp còn bị chi phối bởi module access, class loader hierarchy và deployment. Ghép mọi method chỉ bằng chuỗi `com.example.Plugin.run` có thể liên kết **sai implementation** hoặc tạo target giả. Một model reflection cần xét giới hạn thực tế của loader và module trong phạm vi nó cam kết.

## 5. False negative điển hình: reflection che khuất đường taint tới SQL sink

Giả sử HTTP handler nhận chuỗi do bên ngoài kiểm soát, chọn plugin xử lý rồi gọi plugin bằng reflection. Plugin thực sự có thể xây SQL bằng nối chuỗi:

```java
import java.lang.reflect.Method;

class ReflectiveRouter {
    static void dispatch(Object plugin, String userInput)
            throws ReflectiveOperationException {
        Method m = plugin.getClass().getMethod("handle", String.class);
        m.invoke(plugin, userInput);
    }
}
```

Một plugin minh họa:

```java
import java.sql.SQLException;
import java.sql.Statement;

class UnsafePlugin {
    private final Statement statement;

    UnsafePlugin(Statement statement) {
        this.statement = statement;
    }

    public void handle(String input) throws SQLException {
        statement.executeQuery(
            "SELECT id FROM users WHERE name = '" + input + "'");
    }
}
```

Nếu `userInput` thật sự là source không tin cậy, và runtime tạo `UnsafePlugin`, đường dữ liệu là:

```text
HTTP userInput [untrusted]
   -> ReflectiveRouter.dispatch(plugin, userInput)
   -> Method.invoke(plugin, userInput)
   -> UnsafePlugin.handle(input)
   -> String concatenation
   -> Statement.executeQuery(sql) [SQL sink]
```

Nếu call graph chỉ có cạnh tới `java.lang.reflect.Method.invoke` rồi **dừng**, analyzer không thấy `UnsafePlugin.handle` và có thể không báo **SQL injection**. Với một rule taint được kỳ vọng bao phủ plugin này, đó là nguy cơ **false negative do thiếu reflective target**.

**Điều kiện quan trọng:** đoạn code minh họa chỉ nguy hiểm nếu `handle` thực sự được gọi trên một đường khả thi và đối số SQL nhận dữ liệu không tin cậy. Nếu `plugin` không bao giờ là `UnsafePlugin` hoặc source đã bị giới hạn an toàn đúng loại sink trước đó, cảnh báo về chính đích ấy có thể không đúng. Không được gọi "FN" chỉ vì tồn tại một phương thức nguy hiểm ở một class chưa dùng.

### 5.1. Tăng độ bao phủ reflection bằng những thông tin nào?

| Mảnh thông tin | Lợi ích cho analyzer | Giới hạn còn lại |
| --- | --- | --- |
| Tên class/method hằng hoặc tập hữu hạn | Có thể phân giải các target trực tiếp. | Cần đúng overload, receiver và đường khả thi. |
| JAR/plugin artifact thực tế | Thấy thân `handle`, method summaries và sink. | Plugin có thể thay đổi theo deployment. |
| Cấu hình class loader và module path | Giới hạn đúng những lớp có thể nạp/truy cập. | Custom loader và runtime conditions có thể phức tạp. |
| Reflection/framework model | Nối `Method.invoke` đến đích có thể. | Chỉ đúng với những API/mẫu được hỗ trợ. |
| Taint propagation qua invoke | Truyền source vào tham số của target. | Cần cả hiệu ứng heap, ngoại lệ và đường gọi tiếp theo. |

### 5.2. Nếu không phân giải được đích, phản ứng đúng là gì?

Một analyzer có thể **ghi nhận target chưa biết**, áp dụng summary bảo thủ hoặc phát warning về unresolved reflection. Không có cảnh báo SQL injection **không có nghĩa** đường SQL đã được chứng minh an toàn. Ngược lại, việc chọn quá nhiều target cho mọi `Method.invoke` cũng không tự bảo đảm chính xác: nó có thể tạo **cảnh báo thừa** từ những handler không thể được nạp.

## 6. False positive do reflection được xấp xỉ quá rộng

Xét ứng dụng có một interface handler và những implementation khác nhau:

```java
enum Action { PRINT, COUNT }

interface Handler {
    String handle(String input);
}

class PrintHandler implements Handler {
    public String handle(String input) { return input == null ? "" : input; }
}

class NullHandler implements Handler {
    public String handle(String input) { return null; }
}

static Handler select(Action action) {
    if (action == Action.PRINT) return new PrintHandler();
    return new PrintHandler(); // Cả hai nhánh đều chọn cùng implementation.
}

static int length(Action action, String input) {
    return select(action).handle(input).length();
}
```

Trong code hiển thị, nếu `action` là một giá trị enum bất kỳ hoặc `null`, `select` luôn tạo `PrintHandler`, và `handle` luôn trả chuỗi khác `null`. Do đó, `length` **không gặp NPE tại phép dereference của kết quả `handle`** trong mô hình tuần tự này.

Nhưng một analyzer chỉ lấy **mọi implementation của `Handler` trên classpath** làm target của `handle` có thể giữ cả `NullHandler.handle`, kết quả trừu tượng thành `MaybeNull` và báo NPE. Nếu chứng minh được receiver trong đường này **không thể** là `NullHandler`, cảnh báo là **false positive do call graph quá rộng**.

**Không nên** suy rằng một công cụ báo mọi implementation luôn sai: khi ứng dụng nhận `Handler` từ container hoặc có thể nạp plugin, tập target thực tế có thể rộng hơn. Cần chứng minh **receiver points-to** tại callsite, không chỉ đếm class kế thừa cùng interface.

### 6.1. Khi nhiều đường được join, tương quan có thể bị mất

Một ví dụ khác về false positive không cần reflection:

```java
static int correlated(boolean enabled) {
    String value;
    int state;
    if (enabled) {
        value = "ok";
        state = 1;
    } else {
        value = null;
        state = 0;
    }
    return state == 1 ? value.length() : 0;
}
```

Join độc lập có thể giữ `value = MaybeNull`, `state ∈ [0,1]` và tạo tổ hợp giả `state == 1 && value == null`. Cảnh báo này do **mất tương quan khi hợp nhánh**, không phải reflection. Khi điều tra, phải xác định chính xác nguồn xấp xỉ: *target set*, *heap*, *branch*, hay *library summary*, tránh quy mọi FP cho framework một cách vội vàng.

### 6.2. Vì sao tăng độ nhạy không phải lúc nào cũng tốt nhất?

`points-to analysis`, path sensitivity và context sensitivity có thể thu hẹp tập đích, nhưng tốn thời gian/bộ nhớ và còn phụ thuộc dynamic configuration. Khi tập class/plugin thay đổi theo môi trường, biện pháp mạnh hơn đôi khi là **khai báo phạm vi deployment chính xác** hoặc phân tích bổ sung artifact, thay vì chỉ tăng solver timeout.

## 7. Mã sinh (*generated code*): phải xác định **thời điểm và nguồn gốc**

Mã sinh không phải một cơ chế duy nhất. Trong Java thường gặp ba tình huống:

| Loại | Được tạo khi nào? | Ví dụ khái niệm | Tác động đến phân tích |
| --- | --- | --- | --- |
| **Build-time generation** | Trước hoặc trong build. | DTO, client API, mapper, serializer, code từ schema. | Source tree ban đầu có thể thiếu; artifact sau build có thể chứa. |
| **Compile-time transformation** | Trong bước biên dịch hoặc plugin compiler. | Sinh constructor/getter, thay đổi AST/bytecode. | Analyzer source chạy trước transformation có thể không thấy code cuối. |
| **Runtime generation/proxy** | Khi ứng dụng đang chạy. | Dynamic proxy, class subclass được framework tạo, bytecode động. | Artifact tại thời điểm quét có thể không chứa class runtime thực. |

Ngoài ra, code có thể được **framework tự động gọi** mà **không cần sinh method mới** (chẳng hạn gọi một callback do người viết khai báo). Đây là hiện tượng **control inversion**, không nên gộp nhầm với code generation.

### 7.1. Mã sinh ở build có thể tạo implementation quan trọng

Giả sử build sinh `GeneratedUserMapper` từ một interface, và code ứng dụng gọi:

```java
interface UserMapper {
    UserDto map(UserEntity source);
}

// UserMapper mapper được cung cấp bởi DI hoặc factory.
UserDto dto = mapper.map(entity);
```

`UserDto` và `UserEntity` là các kiểu ứng dụng minh họa. Nếu analyzer quét **trước khi generation hoàn tất**, nó có thể chỉ thấy interface mà **không thấy thân của implementation** `GeneratedUserMapper`. Lúc đó nó khó chứng minh `map` có trả `null`, có gán trường không an toàn hay có chuyển một dữ liệu tainted sang DTO hay không.

Một kết quả "unresolved implementation" cần dẫn đến kiểm tra **thứ tự build, output generated source, compiled class và analyzer inputs**, không phải sửa interface theo suy đoán.

## 8. Generated code có thể dẫn tới cả FP và FN

### 8.1. False negative khi đường dữ liệu đi qua mapper được sinh

Giả sử giao diện mapper nhận một DTO có trường do HTTP client nhập và trả object được truyền tiếp tới database:

```java
class InputDto {
    String name;
}

class QueryDto {
    String searchName;
}

interface QueryMapper {
    QueryDto map(InputDto input);
}

static String buildQuery(QueryDto dto) {
    return "SELECT id FROM users WHERE name = '" + dto.searchName + "'";
}
```

Giả sử **implementation được sinh ở build** thực hiện `out.searchName = input.name`. Nếu analyzer chỉ thấy interface `QueryMapper` và không biết quan hệ trường `name → searchName`, nó có thể không đánh dấu `dto.searchName` là tainted, rồi **bỏ sót** một đường từ input bên ngoài tới SQL sink khi câu SQL được thực thi.

Đường thực cần được mô hình hóa:

```text
HTTP input.name [Untrusted]
   -> GeneratedQueryMapper.map(input)
   -> QueryDto.searchName [Untrusted]
   -> buildQuery(dto)
   -> Statement.executeQuery(sql) [SQL sink]
```

**Điều kiện:** `buildQuery` chỉ tạo chuỗi SQL; để thành nguy cơ tại runtime, chuỗi ấy phải được đưa vào API thực thi SQL như `Statement.executeQuery` trên đường có thể chạy. Chỉ thấy hàm xây chuỗi chưa tự là lỗ hổng SQL injection đã được xác nhận.

### 8.2. False positive vì analyzer không thấy runtime guard được sinh

Giả sử một công cụ build được cấu hình **sinh câu lệnh kiểm tra khác `null`** ở đầu method:

```java
// Mã nguồn trước transformation (minh họa):
@GeneratedNonNullCheck
static int length(String input) {
    return input.length();
}
```

Sau transformation, phần bytecode tương đương:

```java
static int length(String input) {
    java.util.Objects.requireNonNull(input, "input");
    return input.length();
}
```

`@GeneratedNonNullCheck` là **annotation giả định do dự án tự quy ước**; **không phải annotation JDK chuẩn** và không tự sinh mã nếu không có plugin tương ứng. Một analyzer source nhìn bản chưa transformation có thể báo "dereference của input không được kiểm tra"; analyzer bytecode sau build có thể nhận ra nhánh `requireNonNull` và không báo **NPE tại `input.length()` trên đường tiếp tục bình thường**.

Tuy nhiên, **không được kết luận method `length(null)` sẽ hoàn tất an toàn**: với input `null`, runtime guard vẫn ném NPE, chỉ là **tại vị trí khác**. Nếu rule kiểm tra "API có thể ném NPE khi nhận `null`", cảnh báo **vẫn có thể đúng**. Phân loại FP phải gắn với **rule và điểm lỗi**, không chỉ có mặt của guard.

### 8.3. Source analyzer, bytecode analyzer và thứ tự pipeline

| Lượt quét | Những gì có thể nhìn thấy | Vấn đề cần xét |
| --- | --- | --- |
| Source trước generation | Source người viết, interface, annotation. | Thiếu generated implementation hoặc generated guard. |
| Source sau generation | Thêm source tạo ra trong bước build. | Có thể vẫn chưa thấy compiler/bytecode transformation. |
| Bytecode sau compile | Classfile, bridge/synthetic method, generated class đã biên dịch. | Cần classfile parser phù hợp; runtime proxies vẫn có thể chưa tồn tại. |
| Runtime deployment | Framework có thể tạo proxy, nạp plugin và gọi callback. | Trạng thái thực phụ thuộc cấu hình, class loader, môi trường và input. |

Một cách triage thực tế là xác nhận **analyzer quét ở giai đoạn nào**, thay vì giả định "quét source" hoặc "quét bytecode" luôn phản ánh cùng một chương trình.

### 8.4. Annotation processor không phải luôn là code transformer

**Annotation processing chuẩn của Java** có thể tạo source/class mới hoặc phát diagnostic, nhưng không nên đồng nhất nó với mọi cơ chế **chỉnh sửa AST/bytecode hiện có**. Một thư viện code generation có thể dùng compiler plugin hoặc công cụ build riêng; một framework khác tạo proxy ở runtime. Hãy xác nhận **công cụ nào thực sự tạo mã, phiên bản nào, artifact nào và ở thời điểm nào**.

Nếu một annotation chỉ là metadata cho static checker mà không có mã kiểm tra runtime, không thể nói "guard đã được sinh" chỉ vì source có `@NonNull`.

## 9. Framework và inversion of control: code được gọi mà source không gọi trực tiếp

Với **inversion of control (IoC)**, framework chọn thời điểm gọi code ứng dụng. Ví dụ callback được đăng ký từ trước có thể được thực thi khi một request, sự kiện, lịch hẹn hoặc message xuất hiện.

```java
interface EventHandler {
    void onEvent(String payload);
}

class AuditHandler implements EventHandler {
    public void onEvent(String payload) {
        System.out.println(payload.length());
    }
}
```

Đoạn code này không chứa `main` gọi `onEvent`. Nhưng runtime framework có thể gọi nó với `payload` từ event broker. Analyzer chỉ chọn `main` của ứng dụng làm **entry point** và không có model event dispatcher có thể coi `onEvent` là không reachable, rồi bỏ qua NPE ở `payload.length()` hoặc taint flow trong handler.

**Không phải thiếu lời gọi tường minh trong source là bằng chứng không có lời gọi runtime.** Một framework model có thể khai báo `onEvent` là entry point và gắn source cho tham số `payload` theo threat model của ứng dụng.

### 9.1. Mối liên hệ entry point – source – sink

```text
Event/message nhận từ ngoài
    -> framework dispatcher
    -> AuditHandler.onEvent(payload)     [application entry point]
    -> String.length() / xử lý dữ liệu
```

Để một cảnh báo bảo mật có căn cứ, analyzer cần xác định **tham số nào là dữ liệu ngoài**, luồng dữ liệu đi qua method nào và nơi nào là sink. **Entry point modeling** và **taint source modeling** có liên hệ nhưng **không phải cùng một thao tác**: việc cho phép đi vào handler chưa tự đánh dấu mọi tham số là nguy hiểm cho mọi rule.

### 9.2. Framework lifecycle có thể cung cấp những bảo đảm thật

Một framework có thể khởi tạo dependency và điền field trước khi gọi lifecycle method, hoặc xác thực request trước khi chuyển tới business logic. Nếu analyzer không biết hành vi này, nó có thể coi field **`MaybeNull`** hoặc input **chưa được kiểm tra**, dẫn tới cảnh báo thừa.

Ngược lại, nếu framework **không** đảm bảo điều đó ở mọi đường gọi hoặc cấu hình runtime không kích hoạt validation, một model lạc quan tự tin rằng field luôn `NonNull` hay input luôn hợp lệ có thể bỏ sót lỗi. Không được suy từ **tên annotation** hoặc **có một cấu hình mẫu trên mạng** rằng vòng đời framework ở ứng dụng hiện tại đã được thiết lập đúng.

## 10. Dependency injection: false positive và false negative theo cấu hình container

Một tình huống quen thuộc là dependency không được khởi tạo trực tiếp bằng `new` trong class, mà do framework/container cấp.

```java
interface MessageClient {
    String read();
}

class MessageService {
    private final MessageClient client;

    MessageService(MessageClient client) {
        this.client = java.util.Objects.requireNonNull(client);
    }

    int readLength() {
        return client.read().length();
    }
}
```

Ở ví dụ thuần Java, constructor guard đảm bảo **field `client` khác `null` sau khi constructor trả bình thường**. Nhưng **không** đảm bảo `client.read()` trả chuỗi khác `null`. Một nullness analyzer phân biệt **receiver nullness** và **return nullness** có thể báo tại kết quả `read()` nếu thiếu hợp đồng.

### 10.1. Field injection hoặc setter injection cần model vòng đời

Ví dụ sau mô tả một class **phụ thuộc framework**, annotation chỉ mang ý nghĩa minh họa:

```java
class FrameworkManagedService {
    @Injected // annotation minh họa, không phải JDK
    MessageClient client;

    int readLength() {
        return client.read().length();
    }
}
```

Nếu container **bảo đảm** gán `client` trước khi gọi `readLength()` và không cho code dùng instance ngoài container, một cảnh báo NPE cho **`client`** có thể là FP vì analyzer không hiểu lifecycle. Nhưng nếu code dùng `new FrameworkManagedService()` trực tiếp, field có thể vẫn `null` và cảnh báo là **lỗi có thật**. Không thể phân loại chỉ dựa vào sự xuất hiện của `@Injected`.

### 10.2. Hai implementation khác nhau dưới profile/config

Giả sử DI container có `SafeClient` trả `NonNull` và `NullableClient` có thể trả `null`. Environment A chỉ đăng ký `SafeClient`, còn environment B đăng ký `NullableClient`.

| Giả định analyzer | Runtime A | Runtime B |
| --- | --- | --- |
| Chỉ xét `SafeClient` | Có thể đủ cho A nếu các giả định khác đúng. | Có nguy cơ **FN** nếu bỏ qua `NullableClient`. |
| Xét cả hai client | Có thể báo **FP** cho A nếu `NullableClient` thật sự không thể được tạo. | Có cơ sở cảnh báo cho B. |
| Không biết implementation nào | Kết quả phụ thuộc cách xử lý unknown. | Cần thêm cấu hình hoặc mô hình bảo thủ. |

**Phạm vi deployment** phải nêu rõ profile, property, bean definitions và bất kỳ plugin/provider nào được đăng ký. CI chỉ có thể chứng minh cho tập cấu hình mà nó đã phân tích hoặc mô hình hóa.

### 10.3. Constructor injection thường giúp tạo bằng chứng dễ đọc hơn

Trong ví dụ, `MessageService(MessageClient client)` với `Objects.requireNonNull` thể hiện rõ **precondition runtime** ở object creation. Điều này thường đơn giản hóa nullness reasoning hơn một field được điền ngầm sau constructor. Tuy nhiên, đây không phải lập luận rằng **mọi field injection là sai** hoặc constructor injection tự giải quyết lỗi taint, concurrency và return nullness. Chọn kiến trúc theo yêu cầu ứng dụng; công cụ phân tích cần mô hình đúng kiến trúc đang dùng.

## 11. Dynamic proxy và AOP: lời gọi đi qua logic không hiện rõ ở callsite

Java hỗ trợ **dynamic proxy** theo interface bằng `java.lang.reflect.Proxy`. Nhiều framework cũng sử dụng proxy hoặc bytecode-generated subclass để thực hiện cross-cutting concerns như transaction, logging, authorization, validation hoặc retry.

### 11.1. Proxy có thể thực hiện logic thay vì gọi implementation gốc

```java
import java.lang.reflect.Proxy;

interface Greeting {
    String say(String name);
}

static Greeting makeProxy() {
    return (Greeting) Proxy.newProxyInstance(
        Greeting.class.getClassLoader(),
        new Class<?>[] { Greeting.class },
        (proxy, method, args) -> "Hello " + args[0]
    );
}

static String call() {
    return makeProxy().say("An");
}
```

Runtime tạo một object thực hiện `Greeting`; lời gọi `say` được điều hướng tới `InvocationHandler.invoke(...)`. Trong ví dụ này, handler **không ủy quyền tới một lớp `GreetingImpl` nào**. Nếu analyzer gắn một cạnh giả tới tất cả implementation của `Greeting` trên classpath, nó có thể thêm trạng thái hay sink không thể xảy ra. Nếu không nối được handler, nó có thể bỏ sót logic trong lambda.

### 11.2. Một proxy có thể bảo vệ, sửa dữ liệu hoặc gây thêm hiệu ứng

Giả sử ứng dụng có proxy được cấu hình để kiểm tra quyền trước khi gọi implementation. Một analyzer chỉ mở thân implementation có thể báo "đầu vào chưa được xác thực" dù trong **đường chỉ có thể tới implementation qua proxy**, guard đã thực sự chạy trước đó. Đó là một **ứng viên FP**, nhưng phải chứng minh **không tồn tại đường khác** bỏ qua proxy.

Ngược lại, nếu analyzer giả định proxy bảo vệ **mọi lời gọi**, nhưng code có thể gọi implementation trực tiếp, tự tạo instance hoặc gọi nội bộ không đi qua interception, nó có thể **loại nhầm đường nguy hiểm** và tạo FN.

Điểm cần mô hình hóa là **call boundary**:

```text
Caller -> Proxy -> Interceptor/Guard -> Target method
                         |
                         +-> Có thể ném lỗi/trả sớm, không gọi target

Caller -> Target trực tiếp (nếu đường này tồn tại)
```

### 11.3. Self-invocation trong cơ chế proxy-based AOP

Trong một số framework cấu hình **proxy-based interception** (ví dụ cách vận hành phổ biến của Spring AOP), lời gọi từ một method của object **đến method khác trên chính `this`** không đi qua proxy bên ngoài, nên một advice chỉ áp dụng ở ranh giới proxy **có thể không chạy**.

```java
class OrderService {
    void outer() {
        inner(); // lời gọi trực tiếp trong cùng object
    }

    void inner() {
        // Giả sử interceptor được cấu hình cho lời gọi inner qua proxy.
    }
}
```

Ví dụ **không tự chứa một interceptor thật**; nó minh họa quan hệ lời gọi. Nếu analyzer coi lời gọi `inner()` luôn đi qua authentication/transaction interceptor, nó có thể suy ra một bảo đảm runtime **không thực sự áp dụng** trong cấu hình self-invocation ấy. Với cơ chế khác (ví dụ weaving ở bytecode) hoặc proxy đặc biệt, kết quả có thể khác; **không được khái quát cho mọi framework**.

### 11.4. Exception và retry làm tăng số đường

Một interceptor có thể **retry** lời gọi target sau ngoại lệ, chuyển loại ngoại lệ, hoặc rollback thay đổi. Analyzer chỉ xem target như được gọi **đúng một lần** có thể bỏ sót side effects hoặc trạng thái khác giữa các lần gọi. Ngược lại, analyzer giả định mọi call đều retry có thể báo lỗi ở đường không có thật nếu cấu hình retry không bật.

Để phân tích chính xác phải xác định **interceptor nào được gắn, thứ tự advice, ngoại lệ nào được bắt và điều kiện nào làm retry**. Thông tin ấy thường phụ thuộc annotation lẫn cấu hình framework ở build/deployment.

## 12. Framework validation: giả định quá yếu sinh FP, giả định quá mạnh sinh FN

Annotation ràng buộc đầu vào là nguồn thông tin quan trọng, nhưng **annotation không đồng nghĩa guard runtime**. Với thư viện validation như Jakarta Validation, cần có **provider và invocation/interception thực sự được kích hoạt** để đánh giá constraint.

### 12.1. Hai đường vào cùng một service

Giả sử request DTO có trường `name` được đánh dấu `@NotNull` theo Jakarta Validation:

```java
// Yêu cầu dependency Jakarta Validation API/provider phù hợp.
class CreateRequest {
    @jakarta.validation.constraints.NotNull
    public String name;
}

class CreateService {
    int size(CreateRequest request) {
        return request.name.length();
    }
}
```

Một controller có thể gọi validator trước khi gọi `CreateService.size()`, còn một scheduled job có thể **tạo `CreateRequest` trực tiếp** rồi gọi service mà không chạy validation. Vì vậy:

| Đường gọi | Có runtime validation? | Hệ quả của `name == null` |
| --- | --- | --- |
| Controller qua bước `validator.validate(...)` và từ chối mọi violation | Có, nếu đúng đường và rule hoạt động. | Không đi tới service với `name == null` trên đường đã từ chối. |
| Scheduled job tự tạo DTO rồi gọi service trực tiếp | Không có bằng chứng validator đã chạy. | Có thể NPE tại `request.name.length()`. |
| Framework annotation có mặt nhưng validator không được kích hoạt | Chưa có kiểm tra runtime tương ứng. | Annotation một mình không chặn `null`. |

Nếu analyzer **không mô hình hóa validator** trên controller, nó có thể báo thừa cho **riêng đường controller**. Nếu analyzer gắn `@NotNull` như tiên đề tại **mọi callsite**, nó có thể bỏ sót lỗi ở scheduled job. Muốn kết luận cần **truy tất cả entry points** và biết đường validation có thể bị bỏ qua hay không.

### 12.2. `@NotNull`, `@Size` và security sanitizer là các khái niệm khác nhau

Một giá trị `String` được validation thành khác `null` và có độ dài phù hợp vẫn có thể chứa dữ liệu ảnh hưởng tới cú pháp SQL nếu nối trực tiếp vào query. Trong Jakarta Validation, `@Size` thông thường **coi `null` hợp lệ**; muốn cấm `null` cần constraint phù hợp, ví dụ `@NotNull`.

Do đó, không được gắn metadata validation là **"clean for SQL"**. Nullness checker, taint analyzer và security sink model có những mục tiêu khác nhau. Model quá lạc quan về sanitizer là nguyên nhân nguy hiểm của **false negative SQL injection**.

### 12.3. Annotation ở boundary khác hợp đồng đã được chứng minh

Một static checker có thể hiểu `@NotNull` như **giả định** (caller tuân thủ), **đích cần kiểm tra** (chứng minh caller tuân thủ), hoặc **thông tin về runtime validation** (nếu framework model hỗ trợ). Ba cách diễn giải **không tương đương**. Trước khi tin nhãn `SAFE`, hãy xác định **độ mạnh kết luận và nơi thực hiện kiểm tra**.

## 13. Framework-generated entry point và security taint

Trong một framework web, controller handler có thể được gọi bởi dispatcher dựa trên annotation/route configuration. Source thực tế có thể là query parameter, request body, header hoặc trường DTO được binder điền.

Ví dụ khái niệm, **không phải ứng dụng Spring chạy độc lập**:

```java
// Các annotation và API sau thuộc framework tương ứng.
@RestController
class SearchController {
    private final SearchService service;

    SearchController(SearchService service) {
        this.service = service;
    }

    @GetMapping("/search")
    String search(@RequestParam String name) {
        return service.find(name);
    }
}
```

Một bộ phân tích source chỉ thấy `search(name)` là method, **không thấy lời gọi Java tường minh** từ một `main` đến đó. Framework route model phải khai báo **`SearchController.search` là một entry point**, và `name` là **dữ liệu có thể bị client kiểm soát**, nếu threat model coi HTTP request là không đáng tin.

Nếu analyzer không gắn source cho `name`, một đường từ `name` qua `SearchService.find` đến `Statement.executeQuery` có thể **không được nhận diện**. Đó là **false negative do source/entry-point modeling thiếu**, khác với lỗi do reflective target bị thiếu trong phần 5.

### 13.1. Data binder có thể truyền taint qua field thay vì tham số trực tiếp

```text
HTTP JSON field "filter"
    -> framework body parser / data binder
    -> SearchRequest.filter
    -> service.search(request)
    -> request.filter
    -> SQL builder
    -> Statement.executeQuery(sql)
```

Một analyzer chỉ đánh dấu các lời gọi `request.getParameter()` là source có thể bỏ qua dữ liệu qua **deserialization/binding** tự động. Mô hình framework cần biết **field nào được điền**, các nested object/collection và những đường validation hoặc transformation thực tế.

### 13.2. Route không được đăng ký: một ứng viên false positive

Nếu analyzer quét toàn bộ class được annotate nhưng một controller chỉ tồn tại trong **module không được bật** hoặc profile khiến route không được đăng ký, nó có thể phân tích một entry point **không hoạt động** trong deployment cụ thể. Một cảnh báo source→sink dựa riêng trên route đó có thể là FP trong deployment ấy, **nếu chứng minh được không có entry point khác gọi method và target không thể được đăng ký**.

Ngược lại, nếu route được bật trong môi trường production nhưng tắt ở CI, một cấu hình analyzer chỉ dựa vào CI profile có thể **bỏ sót** luồng production. Việc đặt đúng **phạm vi deployment** và các profile được hỗ trợ là quyết định bảo mật, không chỉ một lựa chọn giảm số cảnh báo.

## 14. ServiceLoader, MethodHandle và framework metadata mở rộng tập đích

Reflection không phải cơ chế duy nhất làm một lời gọi Java có đích chưa biết ở thời điểm phân tích.

### 14.1. `ServiceLoader` tìm implementation theo provider configuration

```java
import java.util.ServiceLoader;

interface Decoder {
    String decode(String text);
}

static String decodeFirst(String raw) {
    for (Decoder decoder : ServiceLoader.load(Decoder.class)) {
        return decoder.decode(raw);
    }
    return raw;
}
```

Các provider có thể được đóng gói trong những JAR/module khác nhau; việc phát hiện provider phụ thuộc **metadata dịch vụ**, module/classpath và cấu hình runtime. Một analyzer chỉ thấy interface `Decoder` mà không có provider artifact có thể **bỏ sót** implementation trả `null`, truyền taint hoặc gọi sink. Ngược lại, analyzer giữ mọi provider có trong toàn bộ workspace dù deployment chỉ chứa một tập con có thể tạo **đích giả**.

Trong ví dụ, nếu không có provider, hàm trả `raw`; nếu có provider, giá trị return phụ thuộc **implementation đầu tiên thực sự được duyệt**. Đừng giả định thứ tự provider cố định trên mọi môi trường hoặc mặc định mọi provider đều được gọi trong một lần chạy — vòng lặp **trả ngay ở phần tử đầu tiên**.

### 14.2. `MethodHandle` và `invokedynamic`

Java có `java.lang.invoke.MethodHandle`; compiler có thể dùng `invokedynamic` và bootstrap method cho lambda/method reference hoặc những cơ chế liên kết động khác. Điều này đặt yêu cầu **phân giải liên kết và dữ liệu** cho call graph.

```java
import java.lang.invoke.MethodHandle;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;

class HandleExample {
    public static String echo(String text) {
        return text;
    }

    static String call(String input) throws Throwable {
        MethodHandle h = MethodHandles.lookup().findStatic(
            HandleExample.class, "echo",
            MethodType.methodType(String.class, String.class)
        );
        return (String) h.invokeExact(input);
    }
}
```

Trong ví dụ hằng, đích `echo` có thể được khôi phục. Nếu handle được truyền qua nhiều method, lưu trong field hoặc do framework dựng động, độ chính xác phụ thuộc **data-flow và points-to**. Không nên đồng nhất `MethodHandle` với `Method.invoke`: cơ chế liên kết khác nhau và analyzer có thể hỗ trợ chúng ở mức khác nhau.

### 14.3. Metadata khai báo không nhất thiết đủ để kết nối đường gọi

Annotation như route mapping, event listener, scheduler, dependency declaration hoặc provider metadata có thể giúp analyzer nhận ra **entry point/callback**. Nhưng một tên annotation chỉ là **đầu mối**: cần biết framework có nhận diện nó không, package được scan hay không, bean có được khởi tạo không, profile nào đang bật, và có điều kiện runtime nào ngăn method được gọi hay không.

Khi metadata hoặc framework version thay đổi, một model cũ có thể vừa **bỏ sót method mới**, vừa **báo thừa với method không hoạt động**. Cần đối chiếu chính xác **version và cấu hình** thay vì suy luận theo tên API chung chung.

## 15. Phân tích source và bytecode có thể nhìn thấy những thế giới khác nhau

Khi có code generation và framework, **thời điểm** quét quan trọng không kém **kiểu** quét.

| Vấn đề | Quét source trước build | Quét bytecode sau build |
| --- | --- | --- |
| Code được sinh bằng generator | Có thể chưa có. | Thường thấy class nếu đã sinh/biên dịch thành công. |
| AST/bytecode transformations | Có thể chưa áp dụng. | Có thể thấy bytecode đã biến đổi tùy bước quét. |
| Class được proxy sinh **ở runtime** | Thường chưa có. | Cũng có thể chưa có khi artifact được tạo. |
| Callback qua framework | Cần model route/lifecycle. | Vẫn cần model entry points/callback. |
| Reflection với target động | Cần string/points-to/reflection model. | Vẫn cần target resolution; opcode chỉ hiện API reflection. |
| Generic và annotation | Thường có cú pháp/metadata nguồn đầy đủ hơn. | Có type erasure và metadata signature/annotation tùy retention. |
| Mapping về dòng nguồn | Có source location. | Cần debug info/source mapping phù hợp. |

### 15.1. Phạm vi compiler có thể khác phạm vi analyzer

Một project có thể tạo source tại `generated-sources`, biên dịch bằng một JDK nhất định và quét source bằng IDE trước khi generator chạy. Nếu analyzer dùng **classpath** hoặc **JDK model** khác compiler, nó có thể không đọc được lớp, không nhận annotation hoặc không phân giải overload. Khi ấy, **cảnh báo do thiếu symbol** thường nên được xử lý như vấn đề về **phạm vi và môi trường**, trước khi đánh giá đúng/sai của rule bảo mật.

### 15.2. Không phải quét bytecode lúc nào cũng tốt hơn

Bytecode sau build có thể chứa generated implementation mà source analyzer không thấy. Nhưng một bộ phân tích bytecode cũng có thể thiếu **tên biến nguồn, hợp đồng ở annotation chỉ giữ trong source, metadata framework ngoài classfile hoặc hiểu biết về request binding**. Một số tool đọc cả source và bytecode; khả năng hỗ trợ thực tế phụ thuộc **phiên bản tool, rule và cấu hình**.

Không nên chuyển sang bytecode scanner **chỉ để xóa một cảnh báo** mà không kiểm tra tại sao cảnh báo đó xuất hiện. Mục tiêu là phân tích **đúng artifact/runtime cần bảo vệ**, không phải tối thiểu hóa số findings.

### 15.3. Kết quả khi generated method gọi native hoặc thư viện ngoài

Một phương thức được sinh có thể gọi native, API C/C++ qua JNI hoặc thư viện bên ngoài không có thân Java. Thấy bytecode của **generated wrapper** chưa bảo đảm thấy tác dụng của lời gọi **bên trong wrapper**. Method summary cần mô tả return, heap mutation, exceptions, callback và taint propagation, nếu rule phụ thuộc các hiệu ứng ấy.

## 16. Tác động của mô hình quá lạc quan và quá bảo thủ

Với một **unknown call**, analyzer phải lựa chọn cách xấp xỉ. Hai cực đoan đều có rủi ro:

| Chính sách đối với lời gọi chưa biết | Điều analyzer giả định | Nguy cơ |
| --- | --- | --- |
| **No-op / không có side effects** | Heap, dữ liệu và callback quan trọng không đổi. | **FN** nếu method thực sự sửa trạng thái, truyền taint, gọi sink. |
| **Havoc rộng / unknown effects** | Những vùng trạng thái liên quan có thể thay đổi tùy ý. | Có thể **FP** vì analyzer giữ trạng thái không thể xảy ra. |
| **Method summary có bằng chứng** | Chỉ thay đổi/lan truyền theo hợp đồng đã mô hình hóa. | Tốt hơn nếu summary đúng; sai version có thể tạo FP/FN. |

Một bộ phân tích **sound theo hướng may-analysis** thường phải đảm bảo không loại trạng thái thực trong phạm vi giả định. Nhưng mức bảo đảm của từng công cụ/rule có thể khác, và nhiều công cụ thực tế có giới hạn depth, timeout hoặc mô hình không đầy đủ. Không thể suy từ chữ *static* rằng toàn bộ Java/bytecode/framework đều được chứng minh không bỏ sót.

### 16.1. False positive khi sanitizer/guard có thực nhưng không được mô hình hóa

```java
static int safeAfterRequireNonNull(String text) {
    String checked = java.util.Objects.requireNonNull(text);
    return checked.length();
}
```

Nếu analyzer không hiểu hậu điều kiện **"trả bình thường thì `checked != null`"** của `Objects.requireNonNull`, nó có thể báo NPE ở `checked.length()`. Với code hiển thị, **không có đường đến chính phép dereference đó với `checked == null`**; cảnh báo tại vị trí ấy là FP. Tuy nhiên `safeAfterRequireNonNull(null)` vẫn **ném NPE ở `requireNonNull`**, nên không được phát biểu "method này không bao giờ ném NPE".

Trong framework, một validator/interceptor có thể đóng vai trò guard tương tự trên những đường đã được cấu hình. Cần chứng minh **guard chạy trước sink/dereference**, không chỉ thấy annotation.

### 16.2. False negative khi sanitizer được tin nhầm

```java
static void unsafeSql(java.sql.Statement statement, String input)
        throws java.sql.SQLException {
    String text = java.util.Objects.requireNonNull(input).trim();
    statement.executeQuery(
        "SELECT id FROM users WHERE name = '" + text + "'");
}
```

`Objects.requireNonNull` chỉ kiểm tra nullness, `trim()` chỉ chuẩn hóa một phần chuỗi. **Không phép nào tách giá trị khỏi cú pháp SQL**. Nếu model framework/library coi các phép này như sanitizer cho mọi taint, analyzer có thể bỏ sót SQL injection. Với giá trị SQL, nên dùng **`PreparedStatement` có placeholder và setter phù hợp**, thay vì nối chuỗi.

### 16.3. Phân tích tính khả thi vẫn cần thiết

```java
static void unreachableSink(java.sql.Statement statement, String input, int level)
        throws java.sql.SQLException {
    if (level <= 0) return;
    if (level < 0) {
        statement.executeQuery(
            "SELECT id FROM users WHERE name = '" + input + "'");
    }
}
```

Điều kiện tới sink là `level > 0 ∧ level < 0`, **UNSAT** với cùng giá trị `int` không bị gán lại. Một analyzer chỉ nối source→sink qua CFG nhưng không xét điều kiện đường có thể báo thừa. Đây là **FP do thiếu path sensitivity**, không nhất thiết do reflection hay framework. Phải xác định **đúng cơ chế sai lệch** trước khi quyết định sửa model.

### 16.4. `UNKNOWN` do chưa giải được khác `UNSAT` đã chứng minh

Nếu analyzer hết thời gian khi cố phân giải class loader, không tìm thấy generated class hay solver trả `UNKNOWN`, không được gọi đường đó **không khả thi**. Một chứng minh `UNSAT` trên path condition đúng với ngữ nghĩa Java là mạnh hơn hẳn một trạng thái "chưa đủ thông tin". Trong CI, cần tách **incomplete findings** khỏi *verified safe* nếu workflow có chính sách dựa vào mức bảo đảm.

## 17. Quy trình phân loại cảnh báo do reflection, mã sinh và framework

Một quy trình thực tế nên bắt đầu **từ dòng được báo** rồi truy ngược tới **giả định bị nghi ngờ**. Không nên bắt đầu bằng hành động suppress hoặc nâng mọi giới hạn phân tích cùng lúc.

### 17.1. Chín bước điều tra

| Bước | Câu hỏi điều tra | Bằng chứng cần tìm |
| --- | --- | --- |
| 1. Xác định thuộc tính | Rule kiểm tra nullness, taint, index, exception, unreachable code hay thứ khác? | Rule ID, sink, dòng, mức độ, bản mô tả. |
| 2. Kiểm tra đường báo | Có chuỗi source→sink hoặc CFG/path condition không? | Call chain, taint trace, witness, branch guards. |
| 3. Xác định cơ chế động | Có `Method.invoke`, proxy, `ServiceLoader`, callback, DI hay codegen? | Callsite, annotation, factory, metadata dịch vụ. |
| 4. Xác định artifact | Generated source/class, plugin JAR và dependency có được phân tích không? | Build output, analyzer inputs, classpath/module path. |
| 5. Kiểm tra lifecycle | Framework có khởi tạo/validate/intercept trước method không? | Configuration, route, profile, entry points, proxy mode. |
| 6. Xem model/summary | Analyzer hiểu return, heap effects, taint kinds và exceptions đúng không? | API contract, model version, unresolved call report. |
| 7. Kiểm tra tính khả thi | Receiver có thể là target ấy không? Guard có chạy? PC có nghiệm không? | Points-to, path conditions, trường hợp đầu vào cụ thể. |
| 8. Kiểm tra giới hạn | Có timeout, code bị skip hoặc depth budget khiến phần đường chưa xét không? | Diagnostics, coverage/incomplete logs. |
| 9. Kết luận có dẫn chứng | TP, FP, FN hay `UNKNOWN`? Hành động phù hợp là gì? | Mã tái hiện, proof, cấu hình deployment, review record. |

### 17.2. Ví dụ ghi chú false positive có thể kiểm tra được

Giả sử một analyzer báo NPE tại `PrintHandler.handle(input).length()` vì đưa thêm `NullHandler` vào call graph:

```text
Rule: POSSIBLE_NULL_DEREFERENCE
Site: result.length() sau Handler.handle()
Runtime receiver tại site: luôn do new PrintHandler() trong select()
Target giả: NullHandler.handle() chỉ tồn tại trên classpath, không có đường tạo
Điều kiện: không có DI/plugin/reflection thay đổi receiver trong phạm vi đã xét
Kết luận: false positive theo deployment và call graph đã xác minh
Khắc phục: thu hẹp points-to/call graph hoặc model factory; suppress có ghi lý do
```

Một kết luận như vậy chỉ đúng nếu **thực sự đã xác minh những ràng buộc nêu trên**. Nếu runtime có factory khác hay custom loader, bằng chứng phải được xem lại. Nên chọn suppress **đúng rule và vị trí hẹp**, nếu công cụ hỗ trợ, thay vì tắt toàn bộ rule nullness.

### 17.3. Ví dụ ghi chú false negative cần được xử lý

```text
Rule: SQL_INJECTION
Observed: 0 findings trong scan
Runtime path: HTTP parameter -> router.invoke -> plugin.handle -> SQL string
Analyzer: Method.invoke có unknown target; plugin JAR không có trong inputs
Kết luận: kết quả scan không bao phủ đường thật; nguy cơ false negative
Hành động: thêm plugin artifact/reflection model; quét plugin và sửa SQL bằng parameterization
```

**Không nên** làm model báo được rồi mới bắt đầu sửa code nếu đường thực đã xác định nguy hiểm. Việc sửa SQL nối chuỗi bằng `PreparedStatement` với placeholder có thể được thực hiện độc lập với cải thiện khả năng quét, miễn là thao tác sửa có bằng chứng và test phù hợp.

### 17.4. Một cảnh báo ở generated code xử lý ở đâu?

Nếu lỗi nằm trong **source được sinh**, không nên sửa trực tiếp file generated rồi coi hoàn tất: lần build sau có thể ghi đè. Hãy xác định **nguồn sinh** (schema, template, interface, processor configuration), chỉnh đúng nguồn hoặc báo lỗi lên thư viện/generator, rồi build lại và quét artifact mới.

Đồng thời cần tránh suppress mọi thứ trong thư mục generated: code sinh có thể thực sự chứa **lỗi bảo mật** hoặc truyền taint không an toàn. Chỉ giảm mức độ ưu tiên các finding được chứng minh không khả thi hoặc không thuộc phạm vi trách nhiệm theo chính sách rõ ràng.

## 18. Cách giảm sai lệch mà không làm mù bộ phân tích

### 18.1. Khôi phục đúng chương trình cần bảo vệ

1. Quét **đúng source revision**, JDK/release và dependency mà build/deploy dùng.
2. Chạy **annotation processors/code generators** ở bước cần thiết và cung cấp generated source/class cho analyzer.
3. Cung cấp **plugin JAR, module path, provider descriptors** và những artifact runtime đã biết.
4. Ghi rõ **entry points ngoài `main`**: HTTP handlers, event listeners, scheduled jobs, message consumers.
5. Dùng **framework models** phù hợp version cho DI, proxies, request binding, validators và interceptors.
6. Cấu hình **reflection/dynamic target hints** nếu analyzer hỗ trợ và đã có bằng chứng về tập target.

Mục tiêu không phải thêm mọi class trong mọi deployment tưởng tượng vào call graph, mà là xây một **scope có định nghĩa**: ví dụ một image sản phẩm, những profile được hỗ trợ hoặc một tập plugin được cho phép. Với hệ thống thực sự mở ở runtime, cần ghi rõ **phần không thể liệt kê trước**.

### 18.2. Model các hiệu ứng đúng mức độ cần thiết

| API/hành vi | Thông tin analyzer có thể cần |
| --- | --- |
| `Method.invoke` | Target, receiver, arguments, return, ngoại lệ bọc. |
| DI container | Bean definitions, scope, lifecycle, initialization order. |
| Validation | Constraint nào được áp dụng, trên đường gọi nào, từ chối input thế nào. |
| Proxy/AOP | Interceptor chạy trước/sau, guard, retry, exception và self-invocation. |
| Generated mapper | Dữ liệu truyền từ field input sang field output, null handling. |
| Collection/DTO binding | Access paths qua field, map entry, list element và aliases. |
| Native/JNI | Heap mutation, callback, return nullness, taint propagation. |
| JDBC | `Statement.executeQuery(String)` nhận SQL text; `PreparedStatement` tham số hóa giá trị. |

Với công cụ có **custom models**, nên kiểm thử mỗi model bằng **ca nguy hiểm** và **ca an toàn**. Một model chỉ tạo thêm findings mà không giảm trường hợp báo sai có thể cần thu hẹp; một model xóa hết findings khi không có bằng chứng về hiệu ứng thực là rủi ro false negative.

### 18.3. Dùng các ca kiểm thử đối chứng để bảo vệ model khỏi hồi quy

| Ca thử | Kỳ vọng của rule | Điều kiểm tra |
| --- | --- | --- |
| Source HTTP → reflection → plugin nối SQL vào `Statement` | Có cảnh báo khi đường khả thi. | Reflection edge và taint propagation. |
| Source HTTP → proxy → method dùng SQL placeholder đúng | Không cảnh báo SQL injection qua **giá trị** ấy. | Proxy flow và JDBC model. |
| Handler không được đăng ký trong deployment cố định | Không báo đường chỉ đi qua handler ấy, nếu scope được chứng minh. | Entry-point precision. |
| Scheduled job gọi service bỏ qua validation controller | Có thể cảnh báo vi phạm input/nullness. | Phạm vi validator và nhiều entry points. |
| Generated mapper chép untrusted field sang output | Phải tiếp tục giữ taint trên field tương ứng. | Generated code hoặc method summary. |
| DI field chắc chắn được gán trước lifecycle call | Không cảnh báo field `null` giả, khi bảo đảm thật sự đúng. | Framework initialization model. |
| Proxy self-invocation không đi qua advice trong proxy mode | Không được giả định guard/advice đã chạy. | Tính đúng của proxy boundary. |
| Reflection target không xác định vì plugin ngoài scope | Phải ghi nhận `UNKNOWN`/phạm vi chưa đủ theo chính sách. | Không được gộp unresolved thành proven safe. |

### 18.4. IDE, build và CI có thể dùng phạm vi khác nhau

| Môi trường | Đặc điểm thường gặp | Điều cần xác minh |
| --- | --- | --- |
| **IDE** | Quét tăng dần, có thể chạy trước generation hoàn tất. | Generated source đã nạp? Profile và rule nào bật? |
| **Build** | Biên dịch source và generated code theo cấu hình project. | Processor và compiler options thực chạy? Artifact chính xác? |
| **CI** | Có thể quét nhiều module/artifact hoặc chỉ phần thay đổi. | Dependency, runtime profile, rule version, timeout, baseline? |
| **Production** | Nạp plugin, thiết lập DI, tạo proxy và nhận dữ liệu thực. | Các đường nào khác môi trường quét? Có class loader/cấu hình động? |

Một trạng thái CI "xanh" có thể chỉ có nghĩa **những quy tắc đã được thực thi** không chặn pipeline. Nó không chứng minh mọi lớp runtime, mọi plugin và mọi đường framework đã được kiểm tra. Nếu scan không hoàn tất, nên ghi nhận **`INCOMPLETE`/`UNKNOWN`** trong báo cáo hoặc chính sách chất lượng theo khả năng công cụ.

### 18.5. Tăng ngân sách solver không thay thế bổ sung artifact

Nếu nguyên nhân là **thiếu plugin JAR, class được sinh, framework entry point hoặc reflection summary**, tăng `solver timeout` không làm những cạnh không được mô hình hóa **tự xuất hiện**. Ngược lại, nếu mọi method đã được phân giải nhưng analyzer không chứng minh được path condition do hết thời gian, tăng ngân sách hoặc dùng trace partitioning có thể giúp.

Nguyên tắc là **phân loại đúng nguyên nhân trước khi chọn biện pháp**. Thay đổi **một yếu tố tại một thời điểm**, kiểm tra số trạng thái/đích được phân giải, findings, độ bao phủ và chi phí quét, tránh dùng số lượng warning giảm làm thước đo chất lượng duy nhất.

## 19. Thí nghiệm Java độc lập: khi reflection chọn target an toàn hoặc lỗi

Đoạn code sau **chỉ dùng JDK**, không cần Spring, Servlet hay database. Nó mô phỏng một ứng dụng chọn plugin theo **cấu hình runtime**, nạp class bằng `Class.forName`, tạo object và gọi `handle` qua reflection. Nó cũng cho thấy một lời gọi dereference là **an toàn trong cấu hình cụ thể nhưng nguy hiểm nếu cho phép plugin khác**.

Lưu thành `DynamicScopeDemo.java`:

```java
import java.lang.reflect.Method;

public class DynamicScopeDemo {
    public interface Handler {
        String handle(String input);
    }

    public static class SafePlugin implements Handler {
        public SafePlugin() {}

        @Override
        public String handle(String input) {
            return input == null ? "" : input.trim();
        }
    }

    public static class NullPlugin implements Handler {
        public NullPlugin() {}

        @Override
        public String handle(String input) {
            return null;
        }
    }

    static Handler loadPlugin(String className)
            throws ReflectiveOperationException {
        Class<?> type = Class.forName(className);
        Object created = type.getDeclaredConstructor().newInstance();
        return Handler.class.cast(created);
    }

    static String invokePlugin(Handler handler, String input)
            throws ReflectiveOperationException {
        Method method = handler.getClass().getMethod("handle", String.class);
        return (String) method.invoke(handler, input);
    }

    static int run(String className, String input)
            throws ReflectiveOperationException {
        Handler handler = loadPlugin(className);
        String output = invokePlugin(handler, input);
        return output.length();
    }

    public static void main(String[] args)
            throws ReflectiveOperationException {
        boolean chooseNullPlugin = args.length > 0
                && "null".equalsIgnoreCase(args[0]);

        String className = chooseNullPlugin
                ? NullPlugin.class.getName()
                : SafePlugin.class.getName();

        System.out.println("Plugin: " + className);
        try {
            System.out.println("Length: " + run(className, " demo "));
        } catch (NullPointerException ex) {
            System.out.println("Caught NPE from plugin return");
        }
    }
}
```

Biên dịch và chạy trong thư mục thực hành:

```bash
javac DynamicScopeDemo.java

# Chọn SafePlugin:
java DynamicScopeDemo

# Chọn NullPlugin bằng đối số:
java DynamicScopeDemo null
```

Kết quả dự kiến ở **lần chạy mặc định**:

```text
Plugin: DynamicScopeDemo$SafePlugin
Length: 4
```

Kết quả dự kiến khi **truyền `null` làm đối số chọn plugin** (đây là chuỗi tên chế độ, không phải tham số Java `null`):

```text
Plugin: DynamicScopeDemo$NullPlugin
Caught NPE from plugin return
```

### 19.1. Ba cách analyzer có thể xử lý chương trình

| Cách dựng call graph | Kết luận về `output.length()` | Đánh giá |
| --- | --- | --- |
| Nối đúng cả `SafePlugin` và `NullPlugin` khi args có thể là bất kỳ giá trị nào | Có đường NPE qua `NullPlugin`. | **Cảnh báo có cơ sở** vì `java DynamicScopeDemo null` tái hiện được. |
| Chỉ nối `SafePlugin` vì giả định không kiểm chứng rằng args luôn rỗng | Không báo NPE. | Có nguy cơ **FN** nếu runtime được phép truyền `null`. |
| Giữ cả hai plugin trong một deployment có hợp đồng **đã được kiểm chứng** chỉ chạy không đối số | Báo NPE vì có `NullPlugin`. | **FP đối với deployment bị ràng buộc ấy**, nếu không có đường khác tới `NullPlugin`. |

Điểm quan trọng: **một cảnh báo có thể đúng trong tập đầu vào mở nhưng sai khi tập đầu vào được giới hạn chính thức**. Không nên đổi nhãn của công cụ chỉ bằng việc chạy một lần mặc định; phải chứng minh **cấu hình và mọi điểm gọi** thực sự giới hạn input như dự kiến.

### 19.2. Đường lỗi và đường ngoại lệ khác nhau

NPE ở `run` phát sinh **sau khi `invokePlugin` trả về `null`**, tại `output.length()`. Nó không phải `InvocationTargetException`, vì target `NullPlugin.handle` **trả `null` bình thường**. Nếu chính `handle` ném ngoại lệ, `Method.invoke` có thể bọc ngoại lệ đó trong `InvocationTargetException` theo hợp đồng reflection API. Một analyzer hiểu đúng luồng ngoại lệ mới phân loại đúng vị trí lỗi.

### 19.3. Từ ví dụ sang hệ thống plugin/framework thật

Trong sản phẩm, tên class có thể đến từ file cấu hình, database, module provider hoặc container. Khi đó analyzer cần **tập class có thể nạp, phiên bản artifact, module permissions, receiver types và các đường kích hoạt plugin**. Thí nghiệm chỉ mô phỏng **một cơ chế reflection**; nó không tự tái hiện mọi yếu tố của Spring, Jakarta Validation, `ServiceLoader`, AOP hay dynamic bytecode generation.

## 20. Bài tập tự kiểm tra

Với mỗi trường hợp, hãy xác định **đường nào có thể chạy**, **thông tin nào analyzer đang thiếu/thừa**, **có đủ bằng chứng phân loại FP/FN hay vẫn `UNKNOWN`**. Các ví dụ độc lập; code có thể cần đặt trong class/import phù hợp nếu muốn biên dịch.

### Bài 1 — Reflection target thiếu

```java
Class<?> type = Class.forName(pluginName);
Object plugin = type.getDeclaredConstructor().newInstance();
type.getMethod("process", String.class).invoke(plugin, userInput);
```

Analyzer chỉ thấy `Method.invoke`, không tìm thấy `process`, và không báo đường tới SQL sink có trong plugin runtime. Có thể kết luận gì? Thông tin nào cần bổ sung?

### Bài 2 — Có nhiều implementation nhưng receiver cố định

```java
Handler handler = new SafeHandler();
String output = handler.handle(input);
return output.length();
```

Giả sử `SafeHandler.handle` luôn trả `NonNull`; một class `NullableHandler` khác cũng implement `Handler` trên classpath. Analyzer báo NPE vì gộp cả hai. Trong điều kiện nào đây là FP?

### Bài 3 — Generated mapper mất dấu taint

`GeneratedMapper.map(request)` chép `request.userName` từ HTTP DTO vào `query.name`. Analyzer chỉ biết signature của mapper và coi `query.name` là sạch, không báo SQL injection khi ghép trường ấy vào SQL. Đây là nguy cơ gì? Cần model luồng dữ liệu nào?

### Bài 4 — Generated guard có thực không?

Source chứa annotation giả định `@GenerateCheck` trước method. Nhóm phát triển tin rằng plugin sẽ chèn `Objects.requireNonNull`, nhưng CI không chạy plugin. Có thể suppress NPE warning dựa vào annotation không? Kiểm tra bằng chứng nào?

### Bài 5 — `@NotNull` và entry point khác

Controller dùng validator trước khi gọi service; scheduled job gọi service trực tiếp với một DTO có field `null`. Analyzer tin `@NotNull` là điều luôn đúng ở mọi caller nên không báo NPE. Vì sao đây có thể là FN?

### Bài 6 — Framework callback không xuất hiện dưới `main`

Một event listener nhận chuỗi từ message queue nhưng không có lời gọi trực tiếp nào từ `main` tới `onEvent`. Analyzer chỉ dùng `main` làm entry point và bỏ qua listener. Rủi ro là gì? Phải bổ sung loại thông tin nào?

### Bài 7 — Self-invocation với proxy-based AOP

```java
void outer() { inner(); }
void inner() { sensitiveOperation(); }
```

Giả sử một security interceptor chỉ áp dụng cho lời gọi `inner` **qua proxy**. Có thể khẳng định `outer()` luôn được interceptor bảo vệ khi gọi `inner()` không? Những ngoại lệ kiến trúc nào cần lưu ý?

### Bài 8 — Hai profile DI khác nhau

Profile `prod` đăng ký implementation trả `null` trong một trường hợp; profile `test` chỉ đăng ký implementation luôn non-null. CI chạy analyzer với profile `test` và báo không có NPE. Có đủ cơ sở tuyên bố `prod` an toàn không? Cần thay đổi scope thế nào?

### Bài 9 — `ServiceLoader` và provider JAR

Một service interface có hai provider, nhưng JAR của provider thứ hai chỉ có tại runtime. Analyzer không thấy JAR đó, trong khi provider thứ hai có thể gọi sink. "Không có cảnh báo" có ý nghĩa gì? Cần ghi nhận metadata nào?

### Bài 10 — Proxy thực thi handler thay vì implementation

Một dynamic proxy của interface `Greeting` trả chuỗi do `InvocationHandler` tự tạo; analyzer giả định mọi lời gọi đều tới `GreetingImpl` có sẵn trên classpath. Kết quả có thể sai theo những hướng nào?

### Bài 11 — Reflection ngoại lệ và null return

`Method.invoke` gọi một target **trả `null` bình thường**, sau đó caller thực hiện `result.length()`; một target khác **ném NPE bên trong thân**. Hai lỗi đi qua reflection có cơ chế ngoại lệ giống nhau không?

### Bài 12 — Một đường source→sink có điều kiện mâu thuẫn

```java
if (access <= 0) return;
if (access < 0) statement.executeQuery(sqlFromUser);
```

Nếu analyzer báo injection ở sink này, cần kiểm tra path condition gì? Đây là vấn đề bắt buộc phải do framework/reflection không?

### Bài 13 — Hai bộ phân tích ở hai giai đoạn build

Analyzer A quét source trước annotation processing; analyzer B quét bytecode sau khi generated code đã có. Cả hai cùng dự án nhưng báo khác nhau. Hãy nêu ít nhất hai lý do **không nên quyết định ai đúng chỉ bằng số findings**.

### Bài 14 — Chỉ tăng solver timeout

Một rule không theo được source HTTP tới sink vì analyzer thiếu JAR plugin. Nhóm định tăng timeout từ 30 giây lên 10 phút. Đây có phải cách khôi phục phần call graph thiếu không? Hành động nào hợp lý hơn?

### Bài 15 — CI 0 findings nhưng incomplete

Một báo cáo ghi `0 findings`, `4 unresolved reflective targets`, `2 missing generated classes`, `12 truncated paths`. Có thể ghi "đã chứng minh không có lỗi" không? Nên phát biểu thế nào?

<details>
<summary>Đáp án và giải thích</summary>

1. Không thể tuyên bố đường SQL an toàn. Đó là **target chưa phân giải**, có nguy cơ FN nếu sink thực sự tồn tại và có đường khả thi. Cần plugin JAR/runtime config, tên class/method/overload, loader/module scope và model reflection/taint qua `invoke`.
2. Nếu receiver thực sự luôn là `SafeHandler` ở callsite, không bị DI, alias, callback hoặc mutation đổi đích và method luôn trả `NonNull`, việc đưa `NullableHandler` vào target set gây **FP do call graph quá rộng**.
3. Có nguy cơ **FN do thiếu propagation qua generated mapper**. Cần theo taint từ `request.userName` tới `query.name` qua source/class được sinh hoặc method summary có field mapping phù hợp.
4. Không. Annotation giả định không phải runtime guard. Cần xác minh plugin/processor **đã thực sự chạy** và artifact/bytecode chứa `requireNonNull`, cùng rule đang kiểm tra lỗi ở **vị trí nào**.
5. Validation controller không bảo vệ đường scheduled job. Nếu job có thể truyền field `null`, việc analyzer tin `@NotNull` ở mọi callsite sẽ **bỏ sót NPE thật**; cần kiểm tra/cưỡng chế hợp đồng trên tất cả đường gọi liên quan.
6. Có thể **FN do bỏ sót entry point và source**. Cần model event dispatcher/callback registration, entry point `onEvent`, tham số payload từ message queue và luồng tới sink nếu có.
7. Không. Trong **proxy-based interception** thông thường, lời gọi qua `this` có thể bỏ qua proxy và advice. Các cơ chế weaving hoặc cấu hình đặc biệt có thể khác; cần xác minh chính xác framework/mode và đường gọi.
8. Không. `prod` có implementation khác có thể trả `null`. Analyzer cần phân tích **cấu hình production** hoặc một tập profile được định nghĩa bao gồm `prod`, cùng provider artifact và receiver mapping.
9. `0 findings` chỉ phản ánh phần đã được mô hình hóa; provider runtime chưa có trong scan có thể chứa sink. Cần provider JAR, service descriptors/module metadata, classpath/module path và tập deployment được hỗ trợ.
10. Model có thể **bỏ sót handler** và side effects/sink trong `InvocationHandler` (**FN**), đồng thời tạo các đường giả tới implementation không chạy (**FP**). Cần mô hình hóa `Proxy.newProxyInstance`, handler và ủy quyền thật.
11. Khác nhau. Target trả `null` bình thường khiến caller NPE **tại dereference sau `invoke`**. Nếu target ném NPE trong thân, `Method.invoke` thường bọc ngoại lệ đó trong **`InvocationTargetException`**; caller cần unwrap nếu muốn xử lý nguyên nhân bên trong.
12. PC `access > 0 ∧ access < 0` là **UNSAT** trên cùng giá trị không bị đổi. Cảnh báo có thể là FP do **thiếu path sensitivity**, hoàn toàn không đòi hỏi framework/reflection.
13. A có thể thiếu generated implementation/guard; B có thể có code sau transformation nhưng thiếu source metadata hoặc framework runtime proxies. Khác biệt còn đến từ **rule versions, classpath, entry points và models**. Phải so sánh bằng chứng đường và môi trường.
14. Không. Tăng timeout không tự cung cấp **JAR hoặc target summary**. Nên bổ sung plugin artifact vào scope, reflection model, đúng class loader/configuration; sau đó mới điều chỉnh budget nếu còn vấn đề solver.
15. Không. Phải ghi **`INCOMPLETE`/`UNKNOWN`** với phần scan chưa có: reflective targets, generated classes và đường bị cắt. Có thể nói **chưa có findings trong phần đã thực thi**, không được tuyên bố chứng minh toàn bộ phạm vi an toàn.

</details>

## 21. Tổng kết: phải nhìn được đúng runtime trước khi tin cảnh báo

**Reflection** làm target phụ thuộc dữ liệu, class loader và môi trường; **generated code** tạo implementation/guard mà source analyzer có thể chưa thấy; **framework** đưa thêm lifecycle, dependency injection, proxy và callback nằm ngoài chuỗi lời gọi trực tiếp. Nếu call graph hoặc data flow **thiếu cạnh** quan trọng, công cụ có thể **bỏ sót** lỗi; nếu mô hình bao gồm những target/trạng thái **không thể chạy**, công cụ có thể **báo thừa**. Hợp đồng validation hoặc security advice cũng chỉ có hiệu lực khi **cơ chế tương ứng thực sự chạy trên đường gọi đó**.

Phân loại FP/FN cần dựa trên **một thuộc tính cụ thể, đường đi có thể xảy ra, target set, artifact, cấu hình deployment và bằng chứng về model**, không dựa vào việc cảnh báo xuất hiện hay biến mất sau thay đổi công cụ. `UNKNOWN`, timeout hoặc code chưa được quét **không đồng nghĩa** `SAFE`. Quét source trước generation, bytecode sau build và runtime có proxy/plugin là **những góc nhìn khác nhau** của cùng hệ thống.

Khi đưa phân tích tĩnh Java vào **IDE, build và CI**, hãy giữ build/analyzer đồng nhất về JDK, classpath, generated artifacts, entry points, framework models và phạm vi triển khai. Với cảnh báo sai có chứng cứ, ưu tiên sửa model hoặc suppress có giải thích hẹp; với đường lỗi thật bị bỏ sót, vừa **sửa code nguy hiểm**, vừa **bổ sung khả năng nhận diện** để tránh hồi quy. Đó là cách sử dụng static analysis như công cụ kiểm chứng có giới hạn rõ ràng, thay vì coi số lượng cảnh báo là thước đo tuyệt đối của chất lượng phần mềm.
