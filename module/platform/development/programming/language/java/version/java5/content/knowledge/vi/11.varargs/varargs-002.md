# Vị trí cuối cùng của tham số varargs trong Java

## 1. Mục tiêu và bối cảnh

Trong Java, **varargs** (*variable-length arguments*) cho phép một phương thức nhận số lượng đối số thay đổi ở cuối lời gọi. Tính năng này xuất hiện từ Java 5 và vẫn được dùng trong Java hiện đại, ví dụ khi ghi log, tạo danh sách, định dạng chuỗi hoặc truyền một tập khóa cần xử lý.

Tuy nhiên, cú pháp varargs có quy tắc bắt buộc:

> **Tham số varargs phải là tham số cuối cùng trong danh sách tham số hình thức của một phương thức hoặc constructor. Mỗi khai báo chỉ có tối đa một tham số varargs.**

Ví dụ hợp lệ:

```java
static void publish(String topic, int priority, String... subscribers) {
    System.out.println("Topic: " + topic);
    System.out.println("Priority: " + priority);
    System.out.println("Subscribers: " + subscribers.length);
}
```

Ví dụ không hợp lệ:

```java
// KHÔNG BIÊN DỊCH: sau varargs vẫn còn tham số khác.
static void publish(String... subscribers, String topic) {
}

// KHÔNG BIÊN DỊCH: có hai tham số varargs.
static void publish(String... subscribers, int... priorities) {
}
```

Bài học giải thích **tại sao phải đặt cuối**, cách phối hợp với tham số cố định, các tình huống gây nhầm khi gọi phương thức, và cách thiết kế API dễ sử dụng. Phạm vi chỉ gồm kiến thức varargs vẫn hữu ích trong Java ngày nay.

## 2. Cú pháp khai báo: vị trí cuối cùng là ràng buộc của ngôn ngữ

Cú pháp khái quát:

```java
returnType methodName(
        Type1 fixed1,
        Type2 fixed2,
        ElementType... remainingValues) {
    // Xử lý remainingValues.
}
```

Trong đó:

- `fixed1` và `fixed2` là các tham số có số lượng cố định, nếu có.
- `ElementType... remainingValues` là **một** tham số varargs.
- Dấu ba chấm `...` là một phần cú pháp khai báo tham số; viết sau kiểu phần tử, trước tên biến.
- Nếu có tham số varargs, **sau nó không thể xuất hiện tham số nào khác**.
- Không bắt buộc phải có tham số cố định trước varargs. Phương thức chỉ có một tham số varargs hoàn toàn hợp lệ.

```java
static int sum(int... numbers) {
    int total = 0;
    for (int number : numbers) {
        total += number;
    }
    return total;
}

static String join(String separator, String... parts) {
    return String.join(separator, parts);
}
```

Dưới đây là so sánh các chữ ký phương thức:

| Chữ ký | Hợp lệ? | Lý do |
|---|---|---|
| `void f(String... values)` | Có | Varargs là tham số duy nhất và cuối cùng |
| `void f(int id, String... values)` | Có | Tham số cố định đứng trước |
| `void f(int id, boolean active, String... values)` | Có | Varargs vẫn ở cuối |
| `void f(String... values, int id)` | Không | Có tham số sau varargs |
| `void f(int... ids, String... values)` | Không | Có hai varargs |
| `void f(String[] values, int id)` | Có | `String[]` là tham số mảng thông thường, không phải varargs |

**Điểm phân biệt:** mảng `String[]` có thể đặt ở bất kỳ vị trí nào trong danh sách tham số. Quy tắc “phải cuối cùng” áp dụng cho **tham số khai báo bằng `...`**.

## 3. Vì sao Java yêu cầu varargs đứng cuối?

Hãy xem lời gọi:

```java
publish("news", 2, "alice", "bob", "charlie");
```

Với chữ ký:

```java
static void publish(String topic, int priority, String... subscribers)
```

Java xác định ngay:

1. Đối số thứ nhất `"news"` thuộc tham số cố định `topic`.
2. Đối số thứ hai `2` thuộc tham số cố định `priority`.
3. **Tất cả đối số còn lại** thuộc varargs `subscribers`.

Có thể minh họa việc ánh xạ đối số:

```text
publish("news", 2, "alice", "bob", "charlie")
         |    |      \       |       /
         |    |       \      |      /
         |    |        subscribers
         |    +-------- priority
         +------------- topic

Bên trong phương thức:
topic       = "news"
priority    = 2
subscribers = String[] {"alice", "bob", "charlie"}
```

Nếu varargs ở giữa, sẽ không còn một quy tắc đơn giản kiểu “mọi đối số còn lại” để xác định đâu là phần của mảng và đâu là tham số sau đó. Java chọn một cú pháp nhất quán, dễ đọc và dễ phân giải lời gọi: **các tham số cố định đi trước, phần biến thiên đi sau**.

Đây là **quy tắc cú pháp và phân giải lời gọi tại thời điểm biên dịch**, không phải một giới hạn do JVM không thể xử lý mảng. Trong bytecode, tham số varargs được biểu diễn thông qua một tham số mảng kèm thông tin về tính chất varargs.

## 4. Gọi phương thức có varargs: 0, 1, nhiều phần tử hoặc một mảng

Với cùng một định nghĩa:

```java
static void printTags(String label, String... tags) {
    System.out.println(label + ": " + tags.length);
    for (String tag : tags) {
        System.out.println(" - " + tag);
    }
}
```

Các lời gọi dưới đây đều hợp lệ:

```java
printTags("No tags");                         // 0 phần tử
printTags("One tag", "java");                  // 1 phần tử
printTags("Two tags", "java", "generics");     // 2 phần tử

String[] existing = {"enum", "varargs"};
printTags("From array", existing);            // Truyền sẵn một mảng
```

Khi gọi với 0 phần tử, Java cung cấp mảng rỗng cho tham số varargs. Khi truyền nhiều phần tử rời, compiler chuyển lời gọi sang hình thức tương ứng với một đối số mảng. Với lời gọi truyền thẳng `String[]` tương thích, có thể dùng chính mảng đó làm đối số, không cần thêm một mảng bao ngoài.

Ví dụ cách hiểu về mặt ngữ nghĩa:

```java
printTags("Two tags", "java", "generics");

// Tương đương về ý nghĩa truyền đối số:
printTags("Two tags", new String[] {"java", "generics"});
```

**Quan trọng:** “Tương đương về ý nghĩa” không có nghĩa mọi lời gọi varargs đều tạo mảng mới trong tất cả tình huống. Khi đã có mảng tương thích, phương thức có thể nhận chính tham chiếu mảng do người gọi cung cấp.

### 4.1. Bên trong phương thức, varargs là mảng

```java
static void inspect(String... values) {
    System.out.println(values.length);
    System.out.println(values.getClass().isArray()); // true

    for (int index = 0; index < values.length; index++) {
        System.out.println(values[index]);
    }
}
```

Ta có thể dùng `length`, truy cập theo chỉ số, vòng lặp `for-each` và các thao tác mảng. Tham số `String... values` **không phải** một collection tự động mở rộng hay một chuỗi các biến độc lập.

Khi yêu cầu truy cập theo thứ tự hoặc số lượng phần tử thay đổi, việc nghĩ về varargs như một **mảng do bên gọi cung cấp hoặc được compiler chuẩn bị** giúp tránh nhiều lỗi thiết kế.

## 5. Tham số cố định nằm trước varargs: quy tắc đếm đối số

Một chữ ký có `k` tham số cố định và một varargs ở cuối thường được gọi với ít nhất `k` đối số, khi lời gọi được phân giải theo chế độ varargs. Phần cuối có thể có **0 hoặc nhiều** phần tử.

```java
static void send(String channel, int retryLimit, String... recipients) {
    System.out.println("channel = " + channel);
    System.out.println("retryLimit = " + retryLimit);
    System.out.println("recipients = " + recipients.length);
}
```

```java
send("email", 3);                       // Hợp lệ: 0 recipient
send("email", 3, "a@example.test");     // Hợp lệ: 1 recipient
send("email", 3, "a", "b", "c");         // Hợp lệ: 3 recipient
send("email", 3, new String[]{"a", "b"}); // Hợp lệ: truyền mảng
```

Các lời gọi sau sai kiểu hoặc thiếu tham số:

```java
// KHÔNG BIÊN DỊCH:
send();                  // Thiếu channel và retryLimit
send("email");           // Thiếu retryLimit
send("email", "alice");  // "alice" không thể làm int retryLimit
```

Chính vị trí cuối cùng làm cho cách ghép tham số rõ ràng: `channel` và `retryLimit` luôn là hai đối số đầu, còn `recipients` nhận phần còn lại.

Đối với một API dùng trong nhiều nơi, nên đặt các thông tin **đơn lẻ, bắt buộc** ở phía trước và phần danh sách **không xác định độ dài** ở cuối. Việc chọn thứ tự có ý nghĩa sẽ giúp IDE gợi ý chữ ký và người đọc mã hiểu nhanh hơn.

## 6. Nếu yêu cầu nghiệp vụ muốn có tham số sau danh sách thì làm sao?

Giả sử một API phải nhận nhiều đường dẫn tệp, kèm tùy chọn `overwrite`. Chữ ký sau **không hợp lệ**:

```java
// KHÔNG BIÊN DỊCH:
static void upload(String... paths, boolean overwrite) {
}
```

Có ba cách thiết kế thường gặp.

### 6.1. Chuyển tùy chọn cố định lên trước

```java
static void upload(boolean overwrite, String... paths) {
    for (String path : paths) {
        System.out.println(overwrite + " -> " + path);
    }
}

upload(true, "a.txt", "b.txt");
```

Đây là lựa chọn ngắn gọn khi số tùy chọn cố định ít, dễ hiểu và danh sách vẫn là thành phần cuối.

### 6.2. Dùng mảng hoặc collection thông thường

Nếu hợp đồng phương thức **thực sự cần** nhận danh sách trước, sau đó mới nhận tùy chọn, hãy khai báo danh sách là mảng hoặc collection thông thường:

```java
import java.util.List;

static void upload(List<String> paths, boolean overwrite) {
    for (String path : paths) {
        System.out.println(overwrite + " -> " + path);
    }
}

upload(List.of("a.txt", "b.txt"), true); // List.of có từ Java 9.
```

`List<String>` được đặt trước `boolean` mà không vi phạm quy tắc, vì nó không phải varargs. Nó còn giúp API nhận trực tiếp danh sách đã được tạo hoặc lọc ở nơi khác.

### 6.3. Gói các tùy chọn thành một đối tượng

Khi số tùy chọn tăng, có thể dùng một lớp/record cấu hình để giữ chữ ký rõ ràng:

```java
record UploadOptions(boolean overwrite, int maxRetries) {
}

// Trong một lớp dịch vụ:
static void upload(UploadOptions options, String... paths) {
    System.out.println("Retries: " + options.maxRetries());
    for (String path : paths) {
        System.out.println(path);
    }
}

upload(new UploadOptions(true, 3), "a.txt", "b.txt");
```

`record` là tính năng Java hiện đại (chính thức từ Java 16); dùng ở đây để minh họa một **cách tổ chức tham số**. Với code cần chạy trên Java 5, dùng class thông thường để mô hình hóa `UploadOptions`, còn quy tắc đặt varargs cuối vẫn hoàn toàn giống nhau.

Khi cần hệ thống tùy chọn có tên, tùy chọn mặc định và nhiều điều kiện kiểm tra, API dựa trên object cấu hình hoặc builder thường dễ bảo trì hơn danh sách dài các tham số `boolean`, `int` và `String`.

## 7. Constructor cũng phải tuân theo quy tắc này

Varargs không chỉ dành cho phương thức tĩnh hoặc instance method. Constructor có thể nhận varargs, nhưng nó **vẫn phải là tham số cuối**.

```java
import java.util.ArrayList;
import java.util.List;

public final class Batch {
    private final String name;
    private final List<String> tasks;

    public Batch(String name, String... tasks) {
        this.name = name;
        this.tasks = new ArrayList<>(List.of(tasks));
    }

    public String name() {
        return name;
    }

    public List<String> tasks() {
        return List.copyOf(tasks);
    }
}
```

```java
Batch empty = new Batch("daily");
Batch withTasks = new Batch("daily", "import", "validate", "report");
```

Vì constructor có chữ ký `Batch(String, String...)`, đối số `name` đứng đầu và phần số lượng thay đổi nằm cuối. `List.of` và `List.copyOf` là API Java 9 và Java 10; trong Java 5 có thể sử dụng `Arrays.asList` cùng sao chép phòng vệ nếu cần tương thích ngược. Ví dụ đang minh họa tư duy viết Java hiện đại, không yêu cầu dùng API cũ đã lạc hậu.

**Lưu ý giá trị null:** Các factory `List.of` và `List.copyOf` không chấp nhận phần tử null. Nếu nghiệp vụ cho phép null, cần tự xác định chính sách kiểm tra và sao chép phù hợp.

## 8. Vì sao không được khai báo hai varargs?

Thử tưởng tượng một phương thức muốn nhận các mã sản phẩm và các số lượng:

```java
// KHÔNG BIÊN DỊCH:
static void reserve(String... productCodes, int... quantities) {
}
```

Nếu gọi `reserve("A", "B", 1, 2)`, compiler không có cơ chế varargs độc lập cho hai danh sách. Về mặt cú pháp, Java chỉ cho **một** tham số varargs và đặt nó cuối cùng.

Một cách thay thế dễ kiểm soát là gói dữ liệu có liên hệ thành một phần tử:

```java
record ItemRequest(String productCode, int quantity) {
}

static void reserve(ItemRequest... items) {
    for (ItemRequest item : items) {
        System.out.println(item.productCode() + " x " + item.quantity());
    }
}

reserve(new ItemRequest("A", 1), new ItemRequest("B", 2));
```

Cách này còn tránh mất đồng bộ giữa hai mảng song song: mỗi mã sản phẩm luôn đi kèm chính xác một số lượng. `record` là cú pháp Java hiện đại; trên Java 5 có thể thay bằng class chứa hai trường bất biến.

Nếu hai nhóm thực sự độc lập, hãy truyền hai collection/mảng thường và đặt tên rõ nghĩa:

```java
static void processAll(List<String> productCodes, int[] quantities) {
    // Xác thực kích thước và mối liên hệ nếu nghiệp vụ yêu cầu.
}
```

## 9. Varargs và kiểu mảng: giống tham số bên trong, khác cách gọi

Hai khai báo sau **không thể cùng tồn tại dưới một tên và cùng các kiểu tham số còn lại**:

```java
// KHÔNG ĐƯỢC KHAI BÁO CÙNG LÚC TRONG MỘT LỚP:
static void audit(String... events) { }
static void audit(String[] events) { }
```

Lý do: với hệ thống kiểu và chữ ký phương thức, tham số `String...` có kiểu mảng `String[]`. Hai khai báo sẽ có chữ ký trùng nhau.

Sự khác nhau chủ yếu nằm ở **lời gọi nguồn**:

```java
static void auditVarargs(String... events) {
    System.out.println(events.length);
}

static void auditArray(String[] events) {
    System.out.println(events.length);
}

auditVarargs("login", "logout");         // Hợp lệ
auditVarargs(new String[]{"login"});      // Hợp lệ

auditArray(new String[]{"login"});        // Hợp lệ
// auditArray("login", "logout");          // KHÔNG BIÊN DỊCH
```

Không nên kỳ vọng đổi `String[]` sang `String...` tạo thành một overload khác. Đó là thay đổi cách gọi được chấp nhận ở mã nguồn, vẫn dựa trên kiểu tham số mảng.

## 10. Null không phải “không truyền đối số”

Một điều rất quan trọng khi gọi varargs là phân biệt **0 đối số**, **một phần tử null** và **mảng null**.

```java
static void inspectNames(String... names) {
    if (names == null) {
        System.out.println("null array");
        return;
    }

    System.out.println("count=" + names.length);
    for (String name : names) {
        System.out.println(name);
    }
}
```

```java
inspectNames();                    // count=0: mảng rỗng
inspectNames((String) null);       // count=1, một phần tử null
inspectNames((String[]) null);     // null array
```

Với `inspectNames(null)`, compiler có thể cảnh báo vì lời gọi dễ gây nhầm giữa một phần tử null và cả mảng null. Trong trường hợp tham số `String...` ở trên, `inspectNames(null)` được phân giải thành lời gọi truyền **mảng null** (tương đương `inspectNames((String[]) null)`), còn `inspectNames((String) null)` truyền một **phần tử null**. Cast tường minh giúp **ý định của người gọi rõ ràng**.

Khi triển khai API, hãy quyết định dứt khoát:

- **Cho phép danh sách rỗng:** `inspectNames()` là trường hợp bình thường.
- **Cho phép phần tử null hay không:** nếu không, dùng `Objects.requireNonNull` khi duyệt hoặc kiểm tra đầu vào.
- **Cho phép cả mảng null hay không:** thông thường nên từ chối rõ ràng, ví dụ `Objects.requireNonNull(names, "names")`.

Không được mặc định xem “không có đối số varargs” là `null`. Thực tế khi gọi `method()` hợp lệ, tham số thường nhận **mảng rỗng**, không phải null.

## 11. Kết hợp varargs với overload: ưu tiên lời gọi có số đối số cố định

Java có các quy tắc chọn overload theo từng giai đoạn. Khi có một overload phù hợp theo cách gọi có số đối số cố định, Java sẽ xét những ứng viên đó trước khi dùng khả năng mở rộng của varargs.

```java
static void log(String message) {
    System.out.println("single: " + message);
}

static void log(String message, Object... details) {
    System.out.println("varargs: " + message
            + " (" + details.length + " details)");
}
```

```java
log("started");               // Gọi log(String)
log("user", 42, true);         // Gọi log(String, Object...)
```

Cẩn thận với các overload có nhiều varargs cạnh tranh:

```java
static void collect(String... texts) { }
static void collect(Integer... numbers) { }

// KHÔNG BIÊN DỊCH: lời gọi không có đối số là mơ hồ.
// collect();
```

Trong ví dụ này, khi gọi `collect()`, cả hai overload đều có thể nhận 0 phần tử và `String[]` không phải kiểu con của `Integer[]` (hay ngược lại), nên compiler không chọn được một phương thức phù hợp nhất.

Đó không phải lỗi do tham số varargs đặt sai vị trí: **cả hai khai báo đều hợp lệ**. Lỗi xuất hiện khi gọi do không thể chọn overload.

**Gợi ý thiết kế:** tránh overload varargs mà bên gọi phải đoán kiểu, nhất là khi có `null` hoặc số lượng đối số bằng 0. Dùng tên phương thức riêng, overload nhận kiểu cụ thể hoặc đối tượng cấu hình để làm rõ ý định.

## 12. Generic varargs và cảnh báo an toàn kiểu

Khai báo `T...` cũng phải đứng cuối:

```java
static <T> void showAll(String label, T... values) {
    System.out.println(label + ": " + values.length);
}
```

Chữ ký trên hợp lệ, nhưng cần lưu ý **generic varargs liên quan đến mảng**, và việc tạo mảng chứa kiểu generic không *reifiable* có thể gây cảnh báo unchecked hoặc nguy cơ *heap pollution*.

Ví dụ:

```java
import java.util.List;

static void printGroups(List<String>... groups) {
    for (List<String> group : groups) {
        System.out.println(group.size());
    }
}
```

Phương thức kiểu này có thể nhận cảnh báo từ compiler vì mảng của các kiểu generic có giới hạn an toàn kiểu. **Không nên xóa cảnh báo bằng cách tùy tiện gắn `@SafeVarargs`.** Chỉ dùng annotation khi đã chứng minh code an toàn, không ghi vào mảng varargs theo cách gây ô nhiễm kiểu, không để mảng lọt ra ngoài cho mã không tin cậy thao tác, và phương thức thuộc dạng được phép gắn annotation (ví dụ `static` hoặc `final`, cùng những trường hợp được đặc tả hỗ trợ).

Một mẫu an toàn hơn khi chỉ cần danh sách là dùng tham số collection thông thường:

```java
static void printGroups(List<List<String>> groups) {
    for (List<String> group : groups) {
        System.out.println(group.size());
    }
}
```

Phần cảnh báo generic là một cân nhắc bổ sung. **Nó không thay đổi quy tắc cốt lõi:** nếu dùng varargs, tham số đó vẫn bắt buộc đứng ở cuối.

## 13. Hiệu năng, aliasing và các thao tác với mảng đầu vào

Varargs làm mã gọi gọn hơn, nhưng về mặt thực thi vẫn dựa trên mảng. Trong các đường xử lý gọi rất nhiều lần, việc tạo mảng mới và boxing kiểu nguyên thủy khi dùng `Object...` có thể gây chi phí.

```java
static long sum(long... values) {
    long total = 0;
    for (long value : values) {
        total = Math.addExact(total, value);
    }
    return total;
}
```

```java
long a = sum(1L, 2L, 3L);
long[] values = {1L, 2L, 3L};
long b = sum(values);
```

Trong ví dụ, `sum(values)` nhận trực tiếp một mảng có sẵn. Trong đoạn mã nhạy hiệu năng, hãy đo thực tế trước khi thay API; JVM có thể tối ưu một số lời gọi nên không nên khẳng định mọi varargs chắc chắn phải cấp phát heap.

Cũng cần tránh sửa mảng đầu vào nếu phương thức chỉ định đọc:

```java
static void normalize(String... labels) {
    for (int i = 0; i < labels.length; i++) {
        labels[i] = labels[i].trim();
    }
}

String[] original = {" java "};
normalize(original);
System.out.println(original[0]); // "java" — mảng gốc đã bị sửa.
```

Khi truyền một mảng hiện có, phương thức varargs có thể thấy **cùng mảng đó**. Nếu cần tránh tác dụng phụ, nên sao chép mảng trước khi sửa hoặc biến đổi ra một mảng mới. Hạn chế này liên quan tới tính mutable của mảng, không phải việc varargs đứng cuối, nhưng rất đáng nhớ khi thiết kế phương thức công khai.

## 14. Một số quy tắc thiết kế API thực tế

| Nhu cầu | Thiết kế đề xuất | Lý do |
|---|---|---|
| Một tùy chọn cố định, sau đó là nhiều phần tử | `search(int limit, String... keywords)` | Phần có độ dài thay đổi luôn ở cuối |
| Một tập phần tử có sẵn, sau đó là tùy chọn | `search(List<String> keywords, int limit)` | Collection không bị ràng buộc ở vị trí cuối |
| Nhiều tham số cấu hình có thể tăng theo thời gian | `search(SearchOptions options, String... keywords)` | Tránh chữ ký dài và nhiều cờ boolean |
| Hai chuỗi phần tử có quan hệ một-một | `reserve(ItemRequest... items)` | Gói dữ liệu liên quan vào cùng một đối tượng |
| Nhiều phần tử generic lồng nhau | `process(List<List<T>> groups)` | Tránh tạo mảng generic thiếu an toàn |
| Chỉ có đúng một phần tử bắt buộc rồi thêm lựa chọn | `accept(String first, String... rest)` | Không vô tình chấp nhận lời gọi 0 phần tử |

Có thể dùng cú pháp `accept(String first, String... rest)` để diễn đạt yêu cầu **ít nhất một phần tử**. Khác với `accept(String... all)`, lời gọi `accept()` sẽ không biên dịch được vì thiếu `first`:

```java
static void accept(String first, String... rest) {
    System.out.println(first);
    for (String value : rest) {
        System.out.println(value);
    }
}

accept("one");
accept("one", "two", "three");
// accept(); // KHÔNG BIÊN DỊCH
```

Quy tắc này cũng làm rõ hơn mục đích của API khi số phần tử hợp lệ bắt đầu từ 1 thay vì 0.

## 15. Bài tập vận dụng

**Bối cảnh:** Một dịch vụ xuất báo cáo nhận định dạng đầu ra, cấu hình nén và danh sách tên báo cáo cần xuất. Số tên báo cáo có thể thay đổi từ một đến nhiều giá trị.

1. Viết phương thức `export(String format, boolean compress, String firstReport, String... otherReports)`. Duyệt toàn bộ tên báo cáo và bảo đảm lời gọi không có tên báo cáo nào sẽ bị compiler từ chối.
2. Thử viết `export(String... reports, String format, boolean compress)` và ghi lại thông báo lỗi của compiler. Giải thích vì sao các đối số cố định phải đứng trước.
3. Viết constructor `ExportJob(String destination, String... reportNames)`; tạo đối tượng với không có tên báo cáo, với một tên và với mảng `String[]` có sẵn. Nêu cách kiểm tra và báo lỗi nếu nghiệp vụ yêu cầu ít nhất một tên.
4. Tạo hai overload `filter(String... names)` và `filter(Integer... codes)`. Quan sát lỗi khi gọi `filter()`; sau đó đề xuất lại API để không mơ hồ.
5. Gọi `inspectNames()`, `inspectNames((String) null)`, `inspectNames((String[]) null)` rồi ghi lại kết quả; xác định chính sách xử lý null phù hợp.
6. Nêu một trường hợp nên chuyển từ varargs sang `List<T>` và lý do.

**Gợi ý kiểm tra:** Không có tham số nào sau `...`; mỗi khai báo chỉ có một varargs; có các lời gọi minh họa 0/1/nhiều đối số; những lỗi cố ý không bị nhầm thành mã chạy được; khi cần danh sách trước tùy chọn cuối, chuyển sang mảng hoặc collection thông thường.

## 16. Ghi nhớ

- Trong Java 5 đến Java hiện đại, `Type... args` **chỉ hợp lệ ở vị trí tham số cuối cùng** của phương thức hoặc constructor; **mỗi khai báo có tối đa một varargs**.
- Các đối số cố định luôn xuất hiện trước, phần biến thiên được truyền vào mảng ở cuối. Lời gọi không cung cấp phần tử varargs vẫn hợp lệ khi các tham số cố định đã đủ.
- `String...` về cơ bản là tham số `String[]` bên trong phương thức, nhưng cho phép cú pháp lời gọi linh hoạt hơn. Không thể overload chỉ bằng cách đổi `[]` thành `...`.
- Khi muốn có tùy chọn phía sau danh sách, hãy **đổi thứ tự các tham số**, chuyển sang **mảng/collection thường**, hoặc **đóng gói cấu hình thành object**.
- Phân biệt mảng rỗng, một phần tử null và cả mảng null; chú ý overload mơ hồ, cảnh báo generic varargs và tác dụng phụ lên mảng có sẵn.
- Chỉ chọn varargs khi nó làm cho hợp đồng API rõ hơn. Những dữ liệu có cấu trúc hoặc nhóm giá trị độc lập thường phù hợp với đối tượng hoặc collection chuyên biệt.

### Tài liệu tham khảo

- [Java Language Specification, §8.4.1 — Formal Parameters](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.4.1)
- [Java Language Specification, §15.12.2 — Compile-Time Step 2: Determine Method Signature](https://docs.oracle.com/javase/specs/jls/se25/html/jls-15.html#jls-15.12.2)
- [Java Language Specification, §9.6.4.7 — @SafeVarargs](https://docs.oracle.com/javase/specs/jls/se25/html/jls-9.html#jls-9.6.4.7)
