# Lời gọi đa hình, callback, lambda và phương thức được ghi đè

Trong phân tích tĩnh Java, không thể chỉ đọc từng phương thức riêng lẻ rồi mặc định rằng mọi lời gọi `x.execute()` đều dẫn tới một thân phương thức duy nhất. Một biến có kiểu interface có thể trỏ đến nhiều lớp triển khai; một lambda có thể được tạo ở nơi này nhưng được gọi ở nơi khác; một callback có thể chạy sau khi phương thức đăng ký đã kết thúc. Công cụ cần nối các điểm gọi với **những đích gọi khả dĩ** và truyền thông tin qua ranh giới phương thức.

Bài học thuộc chương **Liên phương thức** của mô-đun **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS**. Mục tiêu là hiểu lời gọi đa hình (*polymorphic dispatch*), phương thức được ghi đè (*overriding*), callback, lambda và method reference trong phân tích mã nguồn/bytecode Java. Những cơ chế này là cơ sở của phân tích luồng điều khiển, luồng dữ liệu, diễn giải trừu tượng, phát hiện lỗi và nguy cơ bảo mật, đồng thời giải thích nhiều cảnh báo hoặc false positive trong IDE, build và CI.

## 1. Đồ thị lời gọi nối những gì?

**CFG** (*Control-Flow Graph*) biểu diễn đường thực thi **bên trong** một phương thức. **Call graph** (*đồ thị lời gọi*) biểu diễn phương thức nào **có thể** gọi phương thức nào. Phân tích liên phương thức (*interprocedural analysis*) sử dụng call graph kết hợp CFG và trạng thái dữ liệu để suy luận xuyên qua nhiều thân phương thức.

~~~java
final class MathService {
    static int twice(int value) {
        return value * 2;
    }

    static int compute(int input) {
        int doubled = twice(input);
        return doubled + 1;
    }
}
~~~

Call graph đơn giản:

~~~mermaid
flowchart LR
    C["MathService.compute(int)"] --> T["MathService.twice(int)"]
~~~

Tại `twice(input)`, **caller** là `compute`, **callee** là `twice` và dòng chứa lời gọi là **call site**. Trạng thái của đối số `input` được chuyển sang tham số `value`, còn giá trị trả về của `twice` chuyển về biến `doubled`. Một phép phân tích muốn biết giá trị `compute` trả về có thể cần đi qua lời gọi này.

| Thuật ngữ | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Caller** | Phương thức thực hiện lời gọi | `MathService.compute` |
| **Callee** | Phương thức có thể được gọi | `MathService.twice` |
| **Call site** | Vị trí gọi cụ thể | `twice(input)` |
| **Call edge** | Cạnh caller → callee | `compute → twice` |
| **Actual argument** | Giá trị truyền tại điểm gọi | `input` |
| **Formal parameter** | Tham số nhận ở callee | `value` |
| **Return flow** | Luồng giá trị quay về caller | Kết quả `value * 2` gán cho `doubled` |

Một call graph trong phân tích tĩnh thường là **xấp xỉ tập lời gọi có thể xảy ra**, không phải log những lời gọi đã thực thi. Nó có thể chứa cạnh chưa chắc xảy ra trong môi trường thực tế, hoặc thiếu cạnh khi công cụ không mô hình hóa đầy đủ runtime/framework.

## 2. Overriding khác overloading như thế nào?

Hai khái niệm Java dễ gây nhầm lẫn nhưng ảnh hưởng khác nhau đến phân tích:

- **Overriding (ghi đè):** một lớp con hoặc lớp triển khai interface cung cấp triển khai riêng của phương thức instance có thể ghi đè. Khi gọi qua reference của lớp cha/interface, đích có thể phụ thuộc kiểu **runtime** của receiver.
- **Overloading (nạp chồng):** nhiều phương thức cùng tên nhưng khác danh sách tham số. Việc chọn chữ ký overload được giải quyết lúc **biên dịch** theo kiểu khai báo và quy tắc overload, không tự chọn lại dựa trên lớp runtime của đối số.
- **Static method hiding:** phương thức `static` ở lớp con có thể che phương thức `static` của lớp cha, nhưng đó không phải override động.

~~~java
class Formatter {
    String format(String value) {
        return "base:" + value;
    }

    String format(int value) {         // Overloading
        return "number:" + value;
    }
}

class UpperFormatter extends Formatter {
    @Override
    String format(String value) {      // Overriding
        return value.toUpperCase();
    }
}

class Example {
    static String run() {
        Formatter f = new UpperFormatter();
        return f.format("hello");
    }
}
~~~

Trình biên dịch chọn chữ ký `format(String)` do đối số `"hello"` là `String`. Khi chạy, `f` trỏ tới `UpperFormatter`, nên triển khai `UpperFormatter.format(String)` được gọi và kết quả là `"HELLO"`.

**Quy tắc kiểm tra:** kiểu tĩnh cho biết phương thức nào *được phép gọi* và chữ ký nào được chọn; kiểu runtime của receiver có thể quyết định *thân phương thức nào thực thi* đối với lời gọi đa hình.

### Không phải mọi lời gọi đều dispatch động

| Hình thức | Ví dụ | Đích gọi được xác định ra sao? |
| --- | --- | --- |
| Phương thức instance thông thường | `f.format("x")` | Có thể dispatch đến phương thức override ở lớp runtime |
| Gọi qua interface | `policy.normalize(x)` | Có thể có nhiều implementation |
| Phương thức `static` | `Math.abs(x)` | Không override theo kiểu runtime |
| Constructor | `new UpperFormatter()` | Constructor không bị override |
| Phương thức `private` | Lời gọi phương thức private | Không bị lớp con override |
| Phương thức `final` | Lời gọi instance final | Không có implementation override hợp lệ |
| Lời gọi `super` | `super.format("x")` | Dùng cơ chế gọi đặc biệt tới implementation phù hợp của lớp cha |

Trường (*field*) trong Java cũng không có cơ chế dispatch override giống phương thức instance. Khi phân tích, không được đồng nhất che khuất trường với ghi đè phương thức.

## 3. Ví dụ trọng tâm: một call site có nhiều callee

Xét interface và hai cách triển khai:

~~~java
interface NamePolicy {
    String normalize(String raw);
}

final class DefaultPolicy implements NamePolicy {
    @Override
    public String normalize(String raw) {
        return raw == null ? "guest" : raw.trim();
    }
}

final class StrictPolicy implements NamePolicy {
    @Override
    public String normalize(String raw) {
        return raw.trim();
    }
}

final class NameService {
    static int length(String input, NamePolicy policy) {
        String normalized = policy.normalize(input);
        return normalized.length();
    }
}
~~~

Ở điểm gọi `policy.normalize(input)`, kiểu tĩnh của `policy` là `NamePolicy`, nhưng receiver có thể là `DefaultPolicy` hoặc `StrictPolicy`. Nếu bộ phân tích không biết thêm điều kiện, tập callee có thể gồm:

~~~text
DefaultPolicy.normalize(String)
StrictPolicy.normalize(String)
~~~

~~~mermaid
flowchart TD
    CALL["NameService.length(input, policy)"] --> DISP{"policy.normalize(input)"}
    DISP --> DEF["DefaultPolicy.normalize"]
    DISP --> STRICT["StrictPolicy.normalize"]
    DEF --> RET["Kết quả trả về cho normalized"]
    STRICT --> RET
    RET --> USE["normalized.length()"]
~~~

Sơ đồ có các cạnh quay về để **minh họa luồng kết quả**; một call graph thuần thường chỉ chứa cạnh giữa phương thức gọi và phương thức đích. Phân tích luồng dữ liệu liên phương thức cần thêm mối liên hệ về tham số, trả về và ngoại lệ.

### Cùng một API, hai hành vi

~~~java
int a = NameService.length(null, new DefaultPolicy()); // Trả 5
int b = NameService.length(null, new StrictPolicy());  // Ném NPE
~~~

Ở trường hợp thứ nhất, `DefaultPolicy.normalize(null)` trả `"guest"`, nên `a == 5`. Ở trường hợp thứ hai, `StrictPolicy.normalize(null)` gọi `raw.trim()` khi `raw == null` và gây `NullPointerException` **bên trong callee**. Phép `normalized.length()` của caller chưa được thực hiện trên đường lỗi đó.

Đây là lý do công cụ phải xác định đúng **implementation** trước khi kết luận về giá trị và khả năng ném exception.

### Ba vị trí khác nhau có thể gây lỗi

| Vị trí | Câu hỏi phân tích | Hậu quả nếu câu trả lời là "có thể null" |
| --- | --- | --- |
| Receiver `policy` tại điểm gọi | `policy` có thể null không? | NPE ngay khi gọi `policy.normalize(...)` |
| `raw` trong `StrictPolicy` | Tham số nhận từ `input` có thể null không? | NPE tại `raw.trim()` |
| `normalized` sau lời gọi bình thường | Callee có thể trả null không? | NPE tại `normalized.length()` |

Hai triển khai trong ví dụ **trả non-null khi hoàn thành bình thường**, nhưng interface không bảo đảm mọi implementation tương lai đều làm vậy. Nếu một plugin có thể cài implementation khác trả `null`, cần mô hình hóa khả năng ấy khi phân tích trong phạm vi mở.

Không được nhầm **callee ném ngoại lệ trước khi trả về** với **callee trả null khiến caller gặp lỗi**.

## 4. Công cụ tìm tập callee bằng cách nào?

Việc một interface có nhiều implementation không có nghĩa mọi implementation đều có thể tới được từ mọi call site. Phân tích đích gọi cần xác định phạm vi và bằng chứng.

### Class Hierarchy Analysis (CHA)

**CHA** sử dụng hệ phân cấp class/interface và những implementation tương thích với chữ ký được gọi. Nó tương đối dễ áp dụng nhưng có thể thêm các target **không hề được khởi tạo hoặc không thể tới trong chương trình thực**.

Ví dụ, nếu `StrictPolicy` có trên classpath nhưng ứng dụng thực sự chỉ khởi tạo `DefaultPolicy`, CHA vẫn có thể đưa `StrictPolicy.normalize` vào tập callee của một số call site. Điều này có thể khiến phân tích nullness báo thừa.

### Rapid Type Analysis (RTA)

**RTA** dựa trên hệ phân cấp kiểu cùng tập các class **có thể được khởi tạo trong phần chương trình tới được**. Nếu trong một phạm vi phân tích đóng chỉ có `new DefaultPolicy()`, RTA có thể thu hẹp tập target cho phù hợp.

Nhưng nếu ứng dụng dùng reflection, plugin, DI hoặc nạp class động, không thấy `new StrictPolicy()` trong mã nguồn hiện tại **không chứng minh** không thể có instance `StrictPolicy` tại runtime. RTA cần những giả định về điểm vào và phạm vi phân tích.

### Points-to / alias analysis

Phân tích **points-to** tính tập vị trí cấp phát hoặc đối tượng mà một reference có thể trỏ tới:

~~~java
NamePolicy policy;
if (strict) {
    policy = new StrictPolicy();
} else {
    policy = new DefaultPolicy();
}
NameService.length(input, policy);
~~~

Tại điểm gọi, `policy` có thể trỏ tới instance của một trong hai class. Nếu phân tích có bằng chứng `strict == false` trên đường đang xét, tập target có thể thu hẹp còn `DefaultPolicy`.

Khi reference đi qua field, collection, factory hoặc nhiều phương thức, công cụ cần tính cả quan hệ **alias** và trạng thái heap để tìm những implementation có thể được dùng.

| Cách tiếp cận | Thông tin chính | Đánh đổi |
| --- | --- | --- |
| CHA | Cây kế thừa/interface | Nhanh, có thể tạo nhiều cạnh dư |
| RTA | Các kiểu có thể được khởi tạo trong mã tới được | Hẹp hơn nếu phạm vi closed-world đầy đủ |
| Points-to | Những đối tượng/vị trí cấp phát mà reference có thể trỏ tới | Chính xác hơn trong nhiều trường hợp, chi phí cao hơn |
| Context-sensitive | Một số ngữ cảnh gọi cụ thể | Giảm gộp dữ liệu từ các caller khác nhau |
| Path-sensitive | Điều kiện nhánh trên từng đường | Thu hẹp target/fact nhưng dễ tăng số trạng thái |

Các phương pháp có thể được **kết hợp**. Một bộ phân tích có thể cập nhật call graph theo điểm cố định: phương thức mới tới được làm phát hiện thêm lớp được khởi tạo, lớp mới lại làm xuất hiện target virtual khác.

## 5. Callback: đăng ký ở một nơi, thực thi ở nơi khác

**Callback** là hành vi được truyền cho thành phần khác để thành phần đó có thể gọi theo sự kiện hoặc điều kiện được xác định. Với Java, callback có thể là instance của interface, lớp ẩn danh, lambda hoặc method reference.

Ví dụ tự chứa:

~~~java
import java.util.ArrayList;
import java.util.List;

@FunctionalInterface
interface MessageHandler {
    void onMessage(String text);
}

final class EventBus {
    private final List<MessageHandler> handlers = new ArrayList<>();

    void subscribe(MessageHandler handler) {
        handlers.add(handler);
    }

    void publish(String text) {
        for (MessageHandler handler : handlers) {
            handler.onMessage(text);
        }
    }
}

final class Client {
    static void register(EventBus bus) {
        bus.subscribe(message -> {
            System.out.println(message.trim());
        });
    }
}
~~~

Một lần sử dụng:

~~~java
EventBus bus = new EventBus();
Client.register(bus); // Chỉ đăng ký, không gọi trim()
bus.publish(null);    // Gọi callback; trim() trên null gây NPE
~~~

`Client.register` tạo lambda rồi chuyển cho `EventBus.subscribe`. Thân lambda chỉ chạy khi `EventBus.publish` duyệt `handlers` và gọi `handler.onMessage(text)`.

~~~mermaid
flowchart TD
    R["Client.register(bus)"] --> S["EventBus.subscribe(callback)"]
    S --> STORE["Lưu callback trong handlers"]
    P["EventBus.publish(text)"] --> LOOP["Duyệt handlers"]
    LOOP --> INVOKE["handler.onMessage(text)"]
    INVOKE --> L["Thân lambda Client.register"]
    L --> TRIM["message.trim()"]
~~~

Điểm quan trọng: **nơi đăng ký callback không phải nơi thực thi callback**. Để phát hiện NPE trong ví dụ, call graph và phân tích luồng dữ liệu phải kết nối `publish(null) → handler.onMessage(null) → lambda → trim()`.

Nếu chỉ theo `register → subscribe` mà không mô hình hóa phép gọi `onMessage`, công cụ có thể bỏ sót đường lỗi. Với framework thực, nơi kích hoạt callback có thể nằm trong thư viện, container hoặc mã sinh mà công cụ chưa có thân phương thức để đọc.

### Thời gian và số lần gọi callback

| Câu hỏi | Phụ thuộc vào |
| --- | --- |
| Callback chạy ngay không? | API gọi lại đồng bộ, đăng ký sự kiện hoặc lập lịch |
| Callback có chắc được gọi không? | Sự kiện, trạng thái đăng ký, hủy bỏ hoặc từ chối |
| Callback có thể chạy nhiều lần không? | Thiết kế subscription, event loop, retry |
| Callback chạy ở thread nào? | Framework, executor và hợp đồng threading |
| Tham số callback từ đâu? | Sự kiện, HTTP, file, kết quả tác vụ hoặc dữ liệu nội bộ |

Không nên giả định mọi callback luôn chạy đúng một lần, đồng bộ hoặc cùng thread. Mô hình sai về thời điểm gọi có thể tạo false positive hoặc bỏ sót lỗi liên quan đến trạng thái chia sẻ.

## 6. Lambda và functional interface

Một **lambda expression** cung cấp triển khai cho phương thức chức năng của một **functional interface** theo các quy tắc của Java.

~~~java
import java.util.function.Function;

Function<String, Integer> length = text -> text.length();
int n = length.apply("Java"); // n = 4
~~~

`text -> text.length()` tạo một giá trị hàm. Lời gọi `length.apply("Java")` kích hoạt thân lambda. Nếu `length.apply(null)` được gọi, lambda sẽ dereference `text == null` và có thể ném NPE.

Khi xây call graph, công cụ cần nối `Function.apply` trên đối tượng chức năng cụ thể tới hành vi lambda mà đối tượng mang theo, thay vì dừng ở tên interface `Function`.

### Method reference

Một **method reference** dùng phương thức đã tồn tại làm hành vi cho functional interface:

~~~java
import java.util.function.Function;

Function<String, String> clean = String::trim;
String result = clean.apply("  Java  "); // "Java"
~~~

`String::trim` trong ví dụ là method reference tới instance method dạng **không ràng buộc receiver**. Đối số `apply` trở thành receiver của `trim()`. Nếu gọi `clean.apply(null)`, lời gọi `trim()` gây NPE.

Các kiểu method reference còn có dạng phương thức static như `Integer::parseInt`, instance method trên receiver cố định, hoặc constructor reference như `ArrayList::new`. Phân tích cần xác định target và cách truyền đối số/receiver tương ứng.

### Lambda và lớp ẩn danh không đồng nhất hoàn toàn

~~~java
MessageHandler handler = new MessageHandler() {
    @Override
    public void onMessage(String msg) {
        System.out.println(msg.trim());
    }
};
~~~

Dạng lambda tương ứng về mục đích:

~~~java
MessageHandler handler = msg -> System.out.println(msg.trim());
~~~

Cả hai tạo hành vi có thể gọi qua `onMessage`, nhưng không được mặc định chúng có mọi chi tiết ngữ nghĩa giống nhau. Phạm vi `this`, cách capture tên, chi tiết object identity và biểu diễn bytecode có thể khác. Công cụ cần tuân theo ngữ nghĩa Java chứ không chỉ tìm từ khóa `lambda`.

## 7. Capture không đồng nghĩa bất biến

Lambda có thể capture biến cục bộ `final` hoặc **effectively final**:

~~~java
String prefix = "event:";
MessageHandler handler = msg -> System.out.println(prefix + msg);
~~~

Ở đây `prefix` không bị gán lại. Nhưng nếu lambda capture tham chiếu đến một **đối tượng mutable**, nội dung đối tượng có thể thay đổi:

~~~java
StringBuilder builder = new StringBuilder("A");
Runnable task = () -> System.out.println(builder.toString());
builder.append("B");
task.run(); // In "AB"
~~~

Biến cục bộ `builder` vẫn giữ cùng tham chiếu; chính trạng thái trong đối tượng `StringBuilder` thay đổi. Phân tích liên phương thức phải xét **alias** và **heap effects** khi kết luận về dữ liệu được lambda đọc.

Nếu callback chạy trên thread khác, dữ liệu chia sẻ còn chịu ảnh hưởng của đồng bộ và Java Memory Model. Một CFG đơn luồng không đủ để chứng minh mọi lần đọc thấy cùng một trạng thái.

## 8. Lambda qua Stream và Executor

### Stream: thao tác trung gian thường lazy

~~~java
import java.util.List;

List<String> names = List.of(" An ", " Binh ");
var pipeline = names.stream().map(s -> s.trim());
List<String> cleaned = pipeline.toList();
~~~

`map(s -> s.trim())` là thao tác **trung gian** trong Stream API và thường được đánh giá **lazily**. Terminal operation `toList()` mới buộc đánh giá pipeline theo hợp đồng áp dụng.

`Stream.toList()` có từ Java 16; dự án Java cũ có thể dùng `collect(Collectors.toList())`. Hành vi từng lambda còn tùy terminal operation, short-circuit, tối ưu hóa hợp lệ và chế độ chạy song song. Vì vậy không được mặc định tất cả lambda đã đăng ký trong pipeline đều sẽ chạy cho mọi phần tử.

### Executor: callback có thể chạy ở thời điểm hoặc thread khác

~~~java
import java.util.concurrent.Executor;

static void schedule(Executor executor, String value) {
    executor.execute(() -> System.out.println(value.trim()));
}
~~~

`Runnable` được chuyển vào `Executor.execute`. Tùy implementation, tác vụ có thể chạy ngay, trên thread khác hoặc bị từ chối theo hợp đồng. Interface `Executor` tự nó không bắt buộc mọi implementation luôn bất đồng bộ.

Nếu `value` là `null`, NPE xảy ra **khi thân Runnable thực sự chạy**. Một công cụ bỏ qua callback có thể bỏ sót lỗi; một công cụ giả định sai thứ tự chạy có thể phát cảnh báo không khả thi.

| Mẫu code | Khi nào hành vi được thực thi? |
| --- | --- |
| `policy.normalize(x)` | Khi call site được thực thi và dispatch chọn target |
| `bus.subscribe(handler)` | `subscribe` đăng ký; callback chạy khi có nơi invoke |
| `Function f = x -> ...` | Khi gọi phương thức chức năng như `f.apply(...)` |
| `String::trim` | Khi method reference được gọi qua functional interface |
| `stream.map(lambda)` | Khi pipeline được đánh giá theo terminal operation và contract |
| `executor.execute(runnable)` | Khi executor thực hiện `Runnable.run()`, có thể khác thread |

## 9. Truyền facts xuyên qua lời gọi

Phân tích liên phương thức cần theo dõi nhiều kênh dữ liệu:

1. **Actual → formal parameter:** `input` ở `NameService.length` truyền sang `raw` của `normalize`.
2. **Callee → return value:** giá trị `return` bình thường của `normalize` gán cho `normalized`.
3. **Side effects lên đối tượng:** callee có thể sửa field, array, collection hoặc đối tượng mà caller cũng giữ tham chiếu.
4. **Ngoại lệ:** callee có thể không trả về bình thường; caller có thể bắt hoặc tiếp tục truyền ngoại lệ.
5. **Tương tác callback:** lời gọi có thể xảy ra ở một phương thức khác sau khi giá trị hàm được lưu hoặc chuyển tiếp.

Java truyền tham số **theo giá trị** (*pass-by-value*). Với kiểu reference, giá trị tham chiếu được sao chép, nhưng các bản sao có thể trỏ tới cùng đối tượng. Vì vậy callee không thể làm biến tham chiếu cục bộ của caller tự đổi sang object khác chỉ bằng gán lại tham số, nhưng vẫn có thể thay đổi nội dung object được chia sẻ.

### Summary của phương thức

Để tránh phân tích lại cùng một callee mỗi lần gọi, công cụ có thể lưu **method summary** (tóm tắt hiệu ứng) gồm điều kiện đầu vào, kết quả, side effects và ngoại lệ.

Ví dụ summary khái niệm:

~~~text
DefaultPolicy.normalize(raw):
    - raw có thể null
    - nếu return bình thường: kết quả NON_NULL

StrictPolicy.normalize(raw):
    - nếu raw == null: có thể ném NullPointerException
    - nếu return bình thường: kết quả NON_NULL
~~~

Đây là bản tóm tắt suy ra từ ví dụ, không phải đầu ra cụ thể của một công cụ. Summary thật có thể biểu diễn bằng quy tắc truyền facts, contract, annotation hay công thức trừu tượng khác.

### Context sensitivity

~~~java
NameService.length("Alice", new StrictPolicy());
NameService.length(null, new StrictPolicy());
~~~

Hai điểm gọi có ngữ cảnh khác nhau. Một phân tích **context-insensitive** gộp chúng và có thể thấy tham số `raw = MAYBE_NULL` ở mọi phân tích của `StrictPolicy.normalize`, gây cảnh báo thừa ở lời gọi `"Alice"`. Một phân tích **context-sensitive** phân biệt một số ngữ cảnh caller có thể cho kết quả chính xác hơn.

Cần cân bằng chi phí: nhiều ngữ cảnh, nhiều target đa hình và nhiều nhánh tạo thêm trạng thái cần tính. Không phải lúc nào phân tích nhạy ngữ cảnh cũng loại được hết false positive nếu mô hình heap, thư viện hoặc đường điều khiển vẫn chưa đủ.

## 10. Taint và bảo mật qua callback đa hình

Một nguy cơ bảo mật thường có đường **source → propagation → sink**:

- **Source:** nguồn dữ liệu có thể không tin cậy, ví dụ tham số HTTP.
- **Propagation:** phép gán, truyền tham số, callback, ghi field, trả về hay nối chuỗi.
- **Sink:** thao tác nhạy cảm, chẳng hạn thực thi SQL hoặc lệnh hệ thống.

Đoạn mã dưới đây minh họa callback được đăng ký làm điểm xử lý truy vấn:

~~~java
@FunctionalInterface
interface QueryAction {
    void accept(String value);
}

static void registerSearch(SearchFramework framework,
                           QueryAction action) {
    framework.onSearch(action);
}

// Ở nơi cấu hình:
QueryAction action = value -> {
    String sql = "SELECT * FROM users WHERE name = '" + value + "'";
    statement.executeQuery(sql);
};
registerSearch(framework, action);
~~~

`SearchFramework` và `statement` là đối tượng do ứng dụng cung cấp; đoạn mã mang tính **minh họa luồng gọi**, không phải chương trình độc lập để biên dịch ngay.

Để báo SQL injection có căn cứ, công cụ cần hiểu:

1. Framework có thể gọi `QueryAction.accept` khi có sự kiện tìm kiếm.
2. `value` có thể đến từ nguồn chưa tin cậy.
3. Dữ liệu chưa tin cậy được ghép thành cú pháp SQL.
4. `executeQuery` là sink thực thi truy vấn, theo model API và kiểu receiver tương ứng.

Nếu thiếu cạnh callback, luồng từ source đến sink có thể bị **đứt**, gây false negative. Nếu công cụ mặc định callback luôn nhận dữ liệu chưa tin cậy mà API thực tế đã bảo đảm dữ liệu được chuyển đổi phù hợp, có thể tạo cảnh báo thừa.

Với JDBC, biện pháp sửa phù hợp thường là dùng **PreparedStatement** và placeholder/bind parameter, không ghép trực tiếp giá trị người dùng vào câu SQL. Sự hiện diện của interface hoặc tên biến không đủ để quyết định một đường là nguy hiểm.

## 11. Mã nguồn Java và bytecode thể hiện lời gọi ra sao?

Công cụ đọc `.java` có thể tận dụng AST, cú pháp lambda và thông tin phân giải kiểu. Công cụ đọc `.class` nhìn thấy lệnh JVM, constant pool, liên kết phương thức và metadata còn được giữ sau biên dịch.

| Lệnh JVM | Ý nghĩa khái quát | Liên hệ phân tích |
| --- | --- | --- |
| `invokevirtual` | Lời gọi instance với cơ chế dispatch virtual | Đích có thể là override của receiver runtime |
| `invokeinterface` | Lời gọi qua interface | Cần xét những implementation khả dĩ |
| `invokestatic` | Lời gọi phương thức static | Đích thường xác định trực tiếp |
| `invokespecial` | Lời gọi đặc biệt: constructor, `super` và các trường hợp JVM quy định | Không dispatch như lời gọi virtual thông thường |
| `invokedynamic` | Liên kết call site qua bootstrap method | Compiler Java phổ biến sử dụng cho lambda/method reference |

**Không phải mọi `invokedynamic` đều là lambda**, và không có cam kết tất cả compiler/JDK biểu diễn lambda theo đúng cùng một hình thức. Bộ phân tích cần đọc dữ liệu bootstrap và mô hình target được tạo ra phù hợp.

Compiler cũng có thể sinh **bridge methods** trong các trường hợp liên quan đến generic hoặc covariant return. Nếu bỏ qua bridge hoặc nhầm đích của nó, call graph trên bytecode có thể thừa, thiếu hoặc nối sai target. Thông tin nguồn gốc và vị trí dòng trong `.class` phụ thuộc metadata/debug attributes còn được giữ.

## 12. Những lý do khiến call graph không đầy đủ

Một số cơ chế Java/runtime có thể làm lời gọi khó xác định chỉ từ mã đã thấy:

- **Reflection:** `Class.forName`, `Method.invoke` và tên lấy từ cấu hình.
- **Dependency injection:** container có thể tạo implementation, gọi lifecycle hook hoặc listener.
- **ServiceLoader và plugin:** implementation được chọn/nạp trong runtime.
- **Dynamic proxy và mã sinh:** lời gọi được chuyển qua proxy, invocation handler hoặc các class phát sinh.
- **Native code:** thân hành vi có thể không nằm trong Java source/bytecode đang phân tích.
- **Dynamic class loading:** class có thể không thuộc bộ class đã quét ban đầu.
- **Framework callback:** framework gọi handler mà mã của framework không có trong phạm vi phân tích.

Trong giả định **closed-world**, công cụ coi tập lớp và điểm vào đã biết là đầy đủ. Điều này hữu ích để thu hẹp target nhưng chỉ đáng tin nếu phù hợp môi trường triển khai. Với **open-world**, phải thừa nhận có thể có class/implementation từ ngoài phạm vi đang xét.

Ví dụ, khi kiểm tra một thư viện công khai nhận tham số `NamePolicy`, không thể mặc định chỉ hai implementation nằm trong source thư viện mới tồn tại. Ứng dụng sử dụng thư viện có thể cung cấp implementation riêng.

## 13. Cảnh báo sai và đường lỗi bị bỏ sót

### False positive vì target dư

Giả sử ở một ứng dụng đóng, đã chứng minh chỉ `DefaultPolicy` được tạo và truyền vào `NameService.length`. Nếu CHA vẫn giữ `StrictPolicy.normalize` làm target, một cảnh báo NPE từ nhánh `StrictPolicy` có thể là **false positive**.

Muốn kết luận như vậy, cần xem cả classpath, factory, dependency injection, reflection và các đường tạo instance khác, không chỉ tìm thấy hoặc không thấy một dòng `new StrictPolicy()`.

### False negative vì target hoặc callback thiếu

Ngược lại, nếu công cụ chỉ thấy `DefaultPolicy` nhưng runtime có thể nạp plugin `StrictPolicy`, nó có thể bỏ sót NPE khi `normalize(null)` được gọi.

Tương tự, nếu framework nhận đầu vào HTTP rồi gọi callback qua cơ chế chưa được mô hình hóa, đường taint đến SQL sink có thể biến mất khỏi call graph. **Không có finding không đồng nghĩa chương trình an toàn tuyệt đối.**

### Phạm vi kết luận

Một kết quả phân tích tĩnh thường nói rằng **có thể tồn tại** đường thực thi dẫn đến lỗi theo mô hình và các giả định đã xét, không phải lỗi xảy ra ở mọi lần chạy. Phân tích bảo thủ có thể giữ thêm target dẫn đến cảnh báo thừa; phân tích cắt bỏ target thiếu căn cứ có thể gây bỏ sót.

Ngay cả call graph chính xác cũng chưa đủ: độ chính xác còn phụ thuộc luồng dữ liệu, alias, ngoại lệ, điều kiện nhánh, đa luồng và model thư viện.

## 14. Quy trình điều tra finding liên phương thức

Khi IDE hoặc CI chỉ ra vấn đề ở một lời gọi hoặc callback:

1. **Tìm call site:** đoạn mã nào có thể gọi tới vị trí cảnh báo?
2. **Xác định kiểu tĩnh và runtime của receiver:** lời gọi qua interface hoặc lớp cha nào?
3. **Liệt kê candidate callees:** CHA, RTA, points-to hoặc trace thực tế cho thấy target nào?
4. **Lần dữ liệu qua ranh giới:** tham số nào truyền vào, giá trị nào trả về, callee sửa object nào và có thể ném ngoại lệ gì?
5. **Kiểm tra callback/lambda:** được đăng ký ở đâu, API gọi nó lúc nào, chạy bao nhiêu lần và thread nào?
6. **Đối chiếu framework và cấu hình:** classpath, các module plugin, DI config, JDK, artifact nguồn/bytecode có khớp điều kiện phân tích không?
7. **Đánh giá khả thi:** có dữ liệu đầu vào và receiver thực sự dẫn tới đường lỗi đã báo không?
8. **Sửa nguyên nhân và xác minh:** chạy kiểm thử, phân tích lại và chỉ suppress khi có bằng chứng đây là false positive.

Một trace chỉ hiển thị sink chưa chứng minh chắc chắn mọi bước `source → callback → callee → sink` đều được mô hình hóa đầy đủ. Khi thiếu chi tiết, hãy xem mô tả rule, summary thư viện và giới hạn phân tích của công cụ.

## 15. Những ngộ nhận cần tránh

| Ngộ nhận | Cách hiểu đúng |
| --- | --- |
| “Một dòng gọi luôn có đúng một callee.” | Call site đa hình có thể tương ứng nhiều implementation. |
| “Overload được chọn theo kiểu runtime của đối số.” | Overload resolution dựa trên kiểu tại compile time; override là dispatch runtime của receiver. |
| “Đăng ký callback nghĩa là callback đã chạy.” | Đăng ký thường chỉ lưu hành vi; lần gọi thực tế có thể xảy ra về sau. |
| “Lambda thực thi ngay tại nơi khai báo.” | Thân lambda chạy khi được gọi theo contract functional interface/API. |
| “Effectively final nghĩa là object không đổi.” | Reference có thể giữ nguyên nhưng nội dung object mutable vẫn thay đổi. |
| “`invokeinterface` chỉ đến một class duy nhất.” | Cần phân tích kiểu runtime có thể có của receiver. |
| “Call graph càng ít cạnh càng đúng.” | Ít cạnh có thể do chứng minh target không khả thi, hoặc do bỏ sót reflection/callback. |
| “Chỉ cần tìm callee là phát hiện được SQL injection.” | Cần mô hình dữ liệu source, lan truyền, sink và biện pháp bảo vệ. |
| “Chỉ báo ở một phương thức nghĩa là lỗi nằm hoàn toàn trong phương thức đó.” | Trạng thái nguy hiểm có thể được truyền từ caller hoặc callback ở nơi khác. |

## 16. Bài tập tự kiểm tra

### Bài 1: ghi đè hay nạp chồng?

~~~java
class Base {
    String value() { return "base"; }
}
class Child extends Base {
    @Override String value() { return "child"; }
}
Base x = new Child();
System.out.println(x.value());
~~~

**Hỏi:** In ra gì?

**Đáp án:** `"child"`. Kiểu runtime của receiver là `Child` nên lời gọi instance dispatch tới phương thức ghi đè.

### Bài 2: chọn overload

~~~java
class Printer {
    void print(Object x) { System.out.println("Object"); }
    void print(String x) { System.out.println("String"); }
}
Object item = "hello";
new Printer().print(item);
~~~

**Hỏi:** In `Object` hay `String`?

**Đáp án:** `Object`. Chữ ký `print(Object)` được chọn ở compile time theo kiểu khai báo `Object` của `item`; runtime object là chuỗi không làm chọn lại overload.

### Bài 3: callback được gọi lúc nào?

~~~java
MessageHandler h = msg -> System.out.println(msg.length());
bus.subscribe(h);
bus.publish(null);
~~~

**Hỏi:** Dựa trên `EventBus` đã mô tả, NPE xảy ra ở `subscribe` hay `publish`?

**Đáp án:** Ở `publish(null)` khi nó gọi `handler.onMessage(null)`; `subscribe` chỉ lưu handler.

### Bài 4: method reference

~~~java
java.util.function.Function<String, String> clean = String::trim;
clean.apply(null);
~~~

**Hỏi:** Có nguy cơ NPE không?

**Đáp án:** Có. Tham số `null` trở thành receiver của `String.trim()` tại lúc `apply` được gọi.

### Bài 5: hai ngữ cảnh

~~~java
NameService.length("Alice", new StrictPolicy());
NameService.length(null, new StrictPolicy());
~~~

**Hỏi:** Vì sao phân tích không nhạy ngữ cảnh có thể báo thừa ở call site đầu?

**Đáp án:** Nó có thể gộp tham số `raw` thành `MAYBE_NULL` cho cả hai call site. Trong ngữ cảnh `"Alice"`, tham số chắc chắn non-null; ngữ cảnh `null` mới có đường lỗi trong `StrictPolicy.normalize`.

### Bài 6: captured object

~~~java
StringBuilder buffer = new StringBuilder("A");
Runnable task = () -> System.out.println(buffer);
buffer.append("B");
task.run();
~~~

**Hỏi:** Vì sao có thể in `AB` khi `buffer` effectively final?

**Đáp án:** Biến tham chiếu không bị gán lại nhưng đối tượng `StringBuilder` được thay đổi trước khi chạy callback.

### Bài 7: phạm vi phân tích

**Hỏi:** Công cụ không tìm thấy `new StrictPolicy()` trong repo nhưng ứng dụng có thể nạp plugin triển khai `NamePolicy`. Có được loại `StrictPolicy` khỏi mọi call site không?

**Đáp án:** Không, trừ khi giả định phạm vi phân tích đã có bằng chứng loại được đường plugin. Thiếu đích gọi runtime có thể dẫn đến false negative.

## 17. Ghi nhớ

**Phân tích liên phương thức** không chỉ biết lời gọi có tên gì mà còn phải xác định **tập callee khả dĩ**, truyền thông tin qua tham số/return/heap/exception và xử lý lời gọi xảy ra gián tiếp. Với **overriding**, đích instance phụ thuộc receiver runtime; với **callback, lambda và method reference**, hành vi được chuyển qua giá trị hàm và có thể chạy tại nơi hoặc thời điểm khác.

CHA, RTA, points-to, summary và phân tích nhạy ngữ cảnh giúp xác định đường gọi chính xác hơn. Nhưng reflection, DI, plugin, dynamic proxy và callback do framework kích hoạt có thể nằm ngoài phạm vi nhìn thấy, nên khi đọc finding cần hiểu rõ giới hạn mô hình.

Khi gặp cảnh báo phân tích tĩnh Java trong IDE, build hoặc CI, hãy hỏi: **“Lời gọi này đi tới những triển khai nào, dữ liệu truyền qua callback bằng đường nào, và điều gì quay lại caller?”** Đó là cơ sở để phân biệt lỗi thực, false positive và rủi ro bảo mật bị bỏ sót.
