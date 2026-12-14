# Phân biệt hành vi do ngôn ngữ quy định và giả định từ framework

Trong phân tích tĩnh Java, việc suy luận “điều gì chắc chắn xảy ra?” phải bắt đầu từ **ngữ nghĩa của chương trình**. Một phép cộng `int` có cách xử lý tràn số được ngôn ngữ xác định; một lời gọi trên tham chiếu `null` có thể ném `NullPointerException`. Ngược lại, một phương thức gắn `@Transactional` chỉ được quản lý giao dịch theo cơ chế, cấu hình và đường gọi của framework; tên annotation tự nó không khiến máy ảo Java mở giao dịch.

Đó là trọng tâm của bài **“Phân biệt hành vi do ngôn ngữ quy định và giả định từ framework”** thuộc chương **Kiểu và ngữ nghĩa**, trong module `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS`. Phân biệt các tầng ngữ nghĩa giúp công cụ đọc mã nguồn hoặc bytecode xây dựng CFG, phân tích luồng dữ liệu, diễn giải trừu tượng và áp dụng quy tắc phát hiện lỗi với những giả định minh bạch. Đây cũng là nền tảng để phân loại cảnh báo đúng, tránh false positive và đưa phân tích Java vào IDE, build, CI.

Sau bài này, bạn có thể:
- Chỉ ra kết luận nào xuất phát từ quy tắc của Java/JVM, kết luận nào phụ thuộc vào thư viện chuẩn, framework và cấu hình chạy.
- Phân tích tình huống với `null`, số nguyên, kiểu dữ liệu, exception, luồng và annotation một cách có điều kiện.
- Giải thích vì sao cùng mã Spring hoặc Jakarta Validation có thể hành xử khác nhau khi gọi qua container so với gọi trực tiếp.
- Xây dựng và kiểm chứng giả định của analyzer về framework trước khi dùng chúng để giảm cảnh báo.
- Đọc một cảnh báo theo cấu trúc **sự thật ngôn ngữ → giả định môi trường → đường đi dữ liệu → kết luận và độ tin cậy**.

## 1. Những tầng ngữ nghĩa không được đánh đồng

Khi nói “Java bảo đảm điều này”, cần xác định **tầng nào** tạo ra bảo đảm:

| Tầng | Nguồn xác định hành vi | Ví dụ | Hệ quả đối với phân tích tĩnh |
| --- | --- | --- | --- |
| **Ngôn ngữ Java** | Quy tắc cú pháp, kiểu, biểu thức, câu lệnh, exception và mô hình bộ nhớ Java (JLS) | `int` có số bit cố định; thứ tự đánh giá toán hạng; tham chiếu có thể là `null` | Có thể áp dụng quy tắc này khi phân tích mã Java hợp lệ, theo phiên bản/ngữ nghĩa tương ứng |
| **Máy ảo Java / bytecode** | Đặc tả JVM, kiểm tra và thực thi bytecode | `invokevirtual`, `checkcast`, `monitorenter`, class initialization | Phân tích bytecode cần mô hình hóa chính xác stack, opcode, liên kết và ngoại lệ |
| **API thư viện chuẩn** | Hợp đồng của JDK API | `Objects.requireNonNull`, `Math.addExact`, `List.get` | Phải dùng hợp đồng API tương ứng, không chỉ suy từ tên phương thức |
| **Framework/thư viện ngoài** | Hợp đồng của framework và bản phát hành, cơ chế tích hợp, cấu hình ứng dụng | Spring `@Transactional`, `@Async`, Jakarta Bean Validation, dependency injection | Kết luận chỉ đúng **nếu** điều kiện framework đã được xác nhận |
| **Ứng dụng và môi trường** | Ràng buộc nghiệp vụ, invariant, dữ liệu, cấu hình, container, proxy, hệ thống ngoài | “Mọi request đều qua controller”, “mọi repository đều có transaction” | Là **giả định cần chứng cứ**, không phải hệ quả tự động của cú pháp Java |

Các tầng tương tác với nhau. Java xác định cách gọi một phương thức; nhưng **phương thức nào thật sự được gọi** có thể tùy dispatch động, proxy, reflection hoặc cấu hình dependency injection. Đặc tả framework cũng không thể thay thế ngữ nghĩa ngôn ngữ: một annotation được framework đọc vẫn là metadata theo quy tắc Java, trừ khi có công cụ tạo mã, compiler plugin, agent hoặc runtime xử lý metadata ấy.

Đặc biệt, cụm từ “ngôn ngữ quy định” không có nghĩa “mọi lần chạy giống hệt”: Java Memory Model cho phép nhiều thứ tự quan sát hợp lệ trong chương trình đa luồng, và thư viện có thể cho kết quả khác nhau theo đầu vào hoặc môi trường. **Bảo đảm** ở đây là tập quy tắc và những hành vi được phép theo mô hình, không phải một đầu ra duy nhất trong mọi hoàn cảnh.

## 2. Ví dụ về hành vi Java tự xác định

### 2.1. Giá trị `null` và dereference

~~~java
static int countLetters(String text) {
    return text.length();
}
~~~

Tham số `text` mang kiểu tham chiếu `String`; khai báo kiểu này **không tự bảo đảm khác `null`**. Nếu `text == null` và thực thi tới lời gọi `text.length()`, thao tác dereference ném `NullPointerException`. Bộ phân tích nullness có thể đưa ra cảnh báo trên cơ sở ngôn ngữ, không cần framework.

Điểm quan trọng là phân biệt:

- **Có thể là null:** chưa có chứng cứ loại trừ null.
- **Chắc chắn null:** điều kiện đường đi đã xác định null, ví dụ trong nhánh `if (text == null)`, miễn không có thay đổi liên quan.
- **Chắc chắn không null:** có kiểm tra, gán hoặc ràng buộc đáng tin cậy loại trừ null trên đường đi tương ứng.

~~~java
static int safeCount(String text) {
    if (text == null) {
        return 0;
    }
    return text.length(); // text khác null trên đường đi tới đây
}
~~~

Trong ví dụ này, kết luận sau `return 0` dựa trên **luồng điều khiển và ngữ nghĩa điều kiện Java**, không dựa vào annotation framework. Với chương trình có alias, field mutable hoặc concurrency, phân tích sâu hơn có thể phải xét trạng thái thay đổi giữa các lần đọc.

### 2.2. Số nguyên có dấu và tràn số

~~~java
static int increment(int value) {
    return value + 1;
}

int result = increment(Integer.MAX_VALUE);
// result == Integer.MIN_VALUE
~~~

Với phép cộng `int` thông thường, Java dùng số nguyên có dấu 32 bit và kết quả phép cộng lấy theo miền 32 bit; **không tự ném exception khi tràn**. Đây là quy tắc ngôn ngữ mà analyzer có thể dùng để nhận ra nguy cơ tràn số.

Nếu mong muốn từ chối tràn số, dùng một API với hợp đồng khác:

~~~java
static int checkedIncrement(int value) {
    return Math.addExact(value, 1);
}
// Math.addExact(Integer.MAX_VALUE, 1) ném ArithmeticException.
~~~

`Math.addExact` là **hợp đồng API thư viện chuẩn**, không phải thay đổi ngữ nghĩa toán tử `+`. Khi phân tích, không được coi mọi phép cộng như `addExact`, cũng không coi mọi phương thức có tên “add” đều kiểm tra tràn số.

### 2.3. Thứ tự đánh giá và biểu thức ngắn mạch

~~~java
static boolean valid(String input) {
    return input != null && !input.isBlank();
}
~~~

Java đánh giá toán hạng bên trái của `&&` trước; nếu vế trái `false`, vế phải **không được đánh giá**. Vì vậy, lời gọi `input.isBlank()` không chạy khi `input == null`. Đây là ví dụ điển hình mà một quy tắc chỉ tìm “lời gọi phương thức trên biến có thể null” nhưng bỏ qua **short-circuit control flow** dễ tạo false positive.

Nếu thay `&&` bằng `&` trên hai toán hạng kiểu `boolean`, cả hai toán hạng đều được đánh giá; trường hợp `input == null` sẽ gọi `isBlank()` và phát sinh lỗi. Thay đổi một token đã thay đổi nghĩa của đường chạy.

### 2.4. Kiểu, ép kiểu và giới hạn của generics

~~~java
Object value = "hello";
String text = (String) value;    // Thành công ở lần chạy này.
Integer number = (Integer) value; // ClassCastException.
~~~

Java kiểm tra ép kiểu tham chiếu lúc chạy khi cần; một phép ép kiểu về mặt cú pháp hợp lệ **không bảo đảm thành công**. Trong khi đó, hệ thống generics Java chủ yếu kiểm tra kiểu lúc biên dịch và dùng **type erasure**. Không nên suy ra rằng máy ảo tự kiểm tra mọi phần tử theo tham số kiểu `List<String>` trong mọi con đường dữ liệu: raw type, reflection hoặc mã không an toàn có thể gây *heap pollution*.

Một số kết luận dựa vào kiểu chỉ có hiệu lực khi analyzer biết **kiểu chính xác**, quan hệ subtype và những nơi mã có thể phá vỡ ràng buộc. Khi có bytecode từ thư viện không cùng cấu hình biên dịch, kiểm tra cần dựa trên thông tin thực sự có sẵn.

### 2.5. Đồng bộ hóa không có nghĩa mọi phép toán đều nguyên tử

~~~java
class Counter {
    volatile int value;

    void increment() {
        value++; // Đọc, cộng, ghi: không phải một cập nhật nguyên tử.
    }
}
~~~

`volatile` có các bảo đảm về visibility và thứ tự theo Java Memory Model, nhưng **không biến phép `value++` thành một thao tác tăng nguyên tử**. Nhiều luồng có thể mất cập nhật. Để bảo đảm cập nhật nguyên tử, có thể dùng `AtomicInteger.incrementAndGet()` hoặc cơ chế khóa phù hợp.

Khi analyzer kết luận mã “thread-safe”, nó phải xét cả ngôn ngữ/JMM lẫn thiết kế đồng bộ của ứng dụng; không được dựa vào việc lớp được framework đăng ký làm singleton rồi mặc định rằng mọi field được bảo vệ.

## 3. Annotation có thể là metadata, không phải điều kiện Java tự thực thi

Annotation trong Java có thể được compiler, annotation processor, công cụ phân tích, thư viện hoặc framework xử lý. Sự hiện diện của annotation **không đồng nghĩa** JVM sẽ tự động thực thi chính sách mà tên annotation gợi ý.

| Annotation/hợp đồng | Điều Java trực tiếp bảo đảm | Điều có thể xảy ra nếu công cụ/framework hỗ trợ |
| --- | --- | --- |
| `@Override` | Compiler kiểm tra khai báo có thực sự override/implement hợp lệ | Không cần container runtime để thực hiện kiểm tra này |
| `@Deprecated` | Metadata và cơ chế cảnh báo tương ứng với compiler/công cụ | Công cụ có thể cảnh báo tại vị trí gọi API |
| `@Nullable` / `@NonNull` (nhiều thư viện) | Không biến một kiểu tham chiếu thành kiểu non-null theo hệ kiểu Java phổ thông | Analyzer/IDE có thể sử dụng annotation làm nullness contract; một số processor có thể sinh kiểm tra runtime |
| `@NotNull` / `@NotBlank` của Jakarta Validation | Java không tự quét và kiểm tra đối tượng khi nó được tạo | Validation provider có thể kiểm tra ràng buộc **khi được gọi** theo cơ chế tích hợp |
| `@Transactional` của Spring | Chỉ annotation không buộc JVM tự mở/commit/rollback giao dịch | Transaction interceptor có thể bao lời gọi theo cơ chế proxy hoặc weaving được cấu hình |
| `@Async` của Spring | Java không tự chuyển lời gọi sang thread khác | Framework có thể đưa lời gọi đủ điều kiện tới executor theo cấu hình |

Một nuance quan trọng: có những annotation **thực sự dẫn tới kiểm tra biên dịch hoặc mã sinh ra**, như `@Override` được compiler hiểu và một số annotation được annotation processor xử lý. Vì thế quy tắc đúng không phải “mọi annotation chỉ là tài liệu”, mà là **phải xác định ai tiêu thụ annotation, ở pha nào và với bảo đảm cụ thể nào**.

### Ví dụ: Jakarta Bean Validation chỉ có hiệu lực khi được kích hoạt

~~~java
import jakarta.validation.constraints.NotBlank;

class CreateUserInput {
    @NotBlank
    public String username;
}

static int usernameLength(CreateUserInput input) {
    return input.username.length();
}
~~~

`@NotBlank` mô tả ràng buộc cho một validator hỗ trợ Bean Validation. Java **không tự gọi validator** mỗi khi một đối tượng `CreateUserInput` được khởi tạo hoặc truyền vào hàm. Với `new CreateUserInput()`, field `username` có giá trị mặc định `null`; nếu gọi `usernameLength` ngay sẽ ném `NullPointerException`.

Một ứng dụng Spring MVC có thể viết:

~~~java
@PostMapping("/users")
void create(@Valid @RequestBody CreateUserInput input) {
    service.create(input.username);
}
~~~

Nếu endpoint thực sự đi qua pipeline xử lý request được cấu hình đúng và validation chạy thành công, ràng buộc trên `username` có thể được xác thực **trước** khi thân handler thực thi. Nhưng đó là kết luận **có điều kiện**: cần có validation provider, tích hợp Spring MVC, việc gọi đúng handler qua framework và xử lý phù hợp với phiên bản/cấu hình. Một lời gọi trực tiếp `create(input)` từ mã Java không tự động đi qua HTTP binding hoặc validation.

Ngoài ra, **“đã được validation” không bằng “đã được làm sạch cho mọi sink”**: `@NotBlank` chỉ kiểm tra ràng buộc nội dung không rỗng/khoảng trắng, không tự bảo vệ khỏi SQL injection, XSS hay mọi điều kiện nghiệp vụ khác.

## 4. Trường hợp điển hình: `@Transactional` và đường gọi qua Spring proxy

Trong một ứng dụng Spring sử dụng cơ chế quản lý transaction bằng **proxy**, annotation thường được một interceptor đọc và áp dụng **khi lời gọi đi qua proxy phù hợp**. Xét ví dụ minh họa:

~~~java
@Service
class OrderService {
    private final OrderRepository repository;

    OrderService(OrderRepository repository) {
        this.repository = repository;
    }

    @Transactional
    public void saveOne(Order order) {
        repository.save(order);
    }

    public void saveTwo(Order first, Order second) {
        this.saveOne(first);
        this.saveOne(second);
    }
}
~~~

Nếu một thành phần khác gọi `orderService.saveOne(order)` thông qua Spring-managed proxy và các điều kiện transaction được đáp ứng, interceptor có thể tạo hoặc tham gia giao dịch theo thuộc tính đã cấu hình. Nhưng lời gọi `this.saveOne(...)` trong `saveTwo` **không đi qua proxy bên ngoài**; trong chế độ proxy thông thường, `@Transactional` gắn trên `saveOne` **không tự kích hoạt interception cho lời gọi nội bộ**.

Cần diễn đạt kết luận chính xác: “Annotation trên `saveOne` không tạo **một bước interception mới** trong lời gọi nội bộ” **không đồng nghĩa** “mã chắc chắn không chạy trong bất kỳ transaction nào”. Có thể đã có transaction bao ngoài do caller hoặc hạ tầng khác; repository hay cơ chế transaction khác cũng có thể tác động. Nếu dùng weaving/AspectJ hoặc phương án cấu hình khác, đường interception có thể khác proxy mặc định.

Các yếu tố phải xác minh trước khi coi một lời gọi là giao dịch:
- Bean có thật sự được Spring quản lý không, có được gọi qua proxy phù hợp không?
- Transaction management đã bật và có transaction manager thích hợp chưa?
- Annotation đặt trên vị trí và phương thức mà proxy/interceptor áp dụng được không?
- Có propagation, isolation, read-only, rollback rules hoặc transaction đang hoạt động từ trước không?
- Có khác biệt do phiên bản, cấu hình, cách gọi nội bộ, thread hoặc executor không?

Theo quy tắc mặc định thường dùng của Spring, lỗi kiểu `RuntimeException` và `Error` kích hoạt rollback, còn checked exception không mặc định kích hoạt rollback trừ khi được cấu hình khác. Đây là **hợp đồng Spring theo chế độ và cấu hình**, không phải quy tắc của `throw` hay `try/catch` trong Java.

### Vì sao điều này quan trọng với analyzer?

Một quy tắc AST đơn giản có thể nhìn thấy `@Transactional` và gắn nhãn cả phương thức là “được bảo vệ bằng transaction”. Nếu dựa vào nhãn đó để **bỏ cảnh báo** (ví dụ “hai lệnh ghi này chắc chắn nguyên tử”), quy tắc có thể đưa ra false negative. Ngược lại, nếu analyzer không hiểu container và báo mọi thao tác repository đều “không có transaction”, nhiều cảnh báo có thể là false positive.

Muốn kết luận đáng tin cậy, cần mô hình hóa:
1. **Điểm vào:** caller thực tế, khả năng đi qua proxy.
2. **Cấu hình:** transaction manager, propagation, các cơ chế interception.
3. **Đường gọi:** dispatch, self-invocation, gọi ngoài bean, qua thread khác.
4. **Tác động:** thuộc tính transaction nào thực sự cần cho quy tắc đang kiểm tra.

Không nên cố suy ra toàn bộ hành vi runtime chỉ từ một annotation ở AST.

## 5. Dependency injection, lifecycle và đa luồng: những giả định dễ bị ẩn

### 5.1. Injection không phải một quy tắc khởi tạo biến của Java

~~~java
class NotificationService {
    @Autowired
    MailSender sender;

    void notifyUser(String address) {
        sender.send(address);
    }
}
~~~

Nếu đối tượng do container tạo và injection hợp lệ được thực hiện, `sender` có thể có giá trị như cấu hình mong muốn. Nhưng trong mã Java thuần:

~~~java
NotificationService service = new NotificationService();
service.notifyUser("a@example.com"); // sender vẫn null nếu không gán.
~~~

Đối tượng tạo bằng `new` như trên không tự trải qua quá trình field injection của Spring. Phân tích nullness phải xem **đường khởi tạo thực tế**, vòng đời bean và khả năng đối tượng xuất hiện ngoài container. Nếu dự án luôn chỉ dùng Spring-managed bean, đó là *invariant kiến trúc* cần chứng minh hoặc ghi thành giả định của mô hình; ngôn ngữ không bảo đảm điều đó.

Để giảm lệ thuộc vào trạng thái injection bị ẩn, mã ứng dụng có thể ưu tiên constructor injection và kiểm tra đối số:

~~~java
class NotificationService {
    private final MailSender sender;

    NotificationService(MailSender sender) {
        this.sender = java.util.Objects.requireNonNull(sender);
    }
}
~~~

Ở đây, lời gọi `Objects.requireNonNull` và phép gán vào `final` tạo một cơ sở suy luận rõ hơn. Trong điều kiện constructor hoàn tất bình thường và không có can thiệp bất thường qua reflection/unsafe hoặc deserialization, `sender` không null sau khởi tạo. Nó không tự bảo đảm rằng mọi thành phần bên trong `MailSender` đã được cấu hình đúng hoặc việc gửi email thành công.

### 5.2. Singleton không tự bảo đảm thread safety

Bean mặc định singleton trong một số phạm vi cấu hình Spring có thể được nhiều request sử dụng đồng thời. Việc “chỉ tạo một instance” khác với “mọi truy cập được đồng bộ”. Khi xem field mutable trên service:

~~~java
@Service
class RequestCounter {
    private int hits;

    public void record() {
        hits++; // Không an toàn trước các cập nhật đồng thời.
    }
}
~~~

Một analyzer không được biến thông tin “singleton bean” thành kết luận “không có data race”. Cần xét Java Memory Model, khả năng nhiều luồng cùng gọi, và cơ chế đồng bộ hóa. Nếu service có state cho từng request, cách lưu state và scope của bean cũng là thông tin môi trường cần đưa vào mô hình.

### 5.3. Context không nhất thiết truyền qua luồng mới

Transaction context, request context, security context hoặc logging context thường có cách liên kết với luồng/luồng thực thi theo framework. Một phương thức được đánh dấu `@Async` chỉ có hiệu lực theo cấu hình và cơ chế interception; lời gọi nội bộ có thể không chuyển sang executor trong proxy mode. Ngược lại, khi thực sự chuyển thread, không nên tự suy ra mọi context của thread gọi được kế thừa. Cần xem contract của executor và công cụ truyền context nếu có.

## 6. Cùng một đoạn mã: sự thật, giả định và độ tin cậy

Xét đoạn code:

~~~java
static String formatUsername(String input) {
    return input.trim().toLowerCase();
}
~~~

Một quy tắc nullness có thể làm việc ở các mức độ khác nhau:

| Thông tin sẵn có | Kết luận hợp lý | Giới hạn |
| --- | --- | --- |
| Chỉ có AST/method signature | `input` là tham chiếu `String`, có thể `null`; dereference xảy ra ở `trim()` | Chưa biết tất cả caller và hợp đồng đầu vào |
| Có một caller `formatUsername(null)` chắc chắn được chạy | Có một đường đi làm `trim()` ném `NullPointerException` | Còn cần chứng minh caller có thể tiếp cận nếu phân tích reachability |
| Có kiểm tra `if (input == null) return ...;` trong hàm | Trên đường đi còn lại, `input` không null | Cần phân tích CFG và trạng thái sau điều kiện |
| Tham số gắn `@NotNull` của validation framework | Có một khai báo hợp đồng bên ngoài Java | Chưa chứng minh validation đã chạy trên mọi đường gọi |
| Handler HTTP có `@Valid` và validation được cấu hình | Framework có thể chặn request không hợp lệ trước khi vào handler | Caller khác có thể gọi trực tiếp; phụ thuộc cấu hình/version |
| Đầu vào được lọc qua `Objects.requireNonNull(input)` trước khi gọi | Caller đó chỉ gọi phương thức với giá trị không null nếu bước lọc hoàn tất bình thường | Không bảo đảm cho mọi caller khác |

Có hai kiểu lỗi mô hình đối nghịch:

**Quá bi quan (over-approximation):** coi tham số luôn có thể null mặc dù mọi đường đi được kiểm chứng đã loại null. Cảnh báo có thể là **false positive** cần triage.

**Quá lạc quan (unsound assumption):** tin rằng annotation luôn được framework xử lý và tự động coi tham số không null, dù caller có thể bỏ qua container. Có thể dẫn tới **false negative**, nguy hiểm vì công cụ im lặng khi lỗi thực sự tồn tại.

Ở mức lý thuyết, phân tích trừu tượng có thể đặt giá trị vào một miền như `NULL`, `NON_NULL`, `MAYBE_NULL`. Đối với hợp đồng framework chưa được chứng minh, nên giữ trạng thái **không xác định** hoặc đưa ra các giả định rõ ràng. Không nên âm thầm chuyển `MAYBE_NULL` thành `NON_NULL` chỉ vì tên annotation dễ gây tin tưởng.

## 7. Thiết kế mô hình phân tích: giả định phải có nguồn gốc

Khi xây dựng hoặc cấu hình quy tắc SAST cho Java, hãy phân tách **luật chắc chắn**, **hợp đồng thư viện**, và **giả định theo ứng dụng**.

~~~text
RULE JavaNullDereference
  language_fact:
    dereference(null) can throw NullPointerException

  standard_library_models:
    Objects.requireNonNull(x) either throws or returns non-null x

  framework_models:
    @Valid may cause validation when an applicable framework
    invocation and validator integration are verified

  app_assumptions:
    entrypoints, DI bindings, proxy routes, configuration

  decision:
    report a path and its assumptions;
    do not silently mark an unknown framework path as safe
~~~

Khối trên là **giả mã mô tả mô hình**, không phải cú pháp của một SAST engine cụ thể. Khi áp dụng với SpotBugs, PMD, Error Prone hoặc một công cụ SAST có phân tích luồng dữ liệu sâu hơn, cơ chế extension, mức mô hình hóa và tập rule khác nhau. Không phải công cụ nào cũng có thể chứng minh mọi giả định trên.

Một mô hình framework tốt cần:
1. **Nguồn tin cậy:** dựa trên contract/bytecode/cấu hình của framework đang sử dụng, kèm phạm vi phiên bản.
2. **Điều kiện kích hoạt:** annotation được xử lý bởi thành phần nào, ở compile time, startup hay runtime?
3. **Điểm vào và đường gọi:** có thật sự đi qua interceptor, proxy hoặc validator?
4. **Đường đi thay thế:** gọi trực tiếp, reflective call, test tự tạo object, asynchronous call, integration path.
5. **Điều kiện ngoại lệ:** cơ chế rollback, lỗi validation, null return, binding, propagation, biến đổi dữ liệu.
6. **Cách xử lý khi không biết:** giữ trạng thái unknown và hiển thị giả định thay vì khẳng định chắc chắn.
7. **Kiểm thử mô hình:** có những ca tối thiểu chứng minh trạng thái có/không có framework và sự khác nhau giữa các đường gọi.

Mô hình tốt có thể khiến cảnh báo rõ nghĩa hơn; mô hình sai hoặc áp dụng quá phạm vi lại che khuất lỗi.

## 8. Phân biệt ảnh hưởng của framework tới luồng điều khiển và luồng dữ liệu

### 8.1. Framework thay đổi những gì analyzer nhìn thấy?

Mã Java nguồn có thể trông như một lời gọi trực tiếp, trong khi runtime sử dụng proxy, dependency injection, callback hoặc lớp được sinh tự động. Một số tình huống:

- **Framework gọi mã của bạn (callback):** controller handler, listener, scheduled method, lifecycle hook. Nếu analyzer chỉ lần theo các lời gọi tường minh trong source, handler có thể trông như “không có caller”.
- **Framework cấp giá trị đầu vào:** request binding, injected dependency, resolved configuration. Một tham số được gán qua framework cần được mô hình hóa như nguồn dữ liệu, thường là dữ liệu không tin cậy nếu đến từ request.
- **Framework bao quanh lời gọi:** AOP proxy, transaction interceptor, security interceptor. Phần trước/sau lời gọi không hiện rõ trong thân phương thức được đánh dấu annotation.
- **Framework biến đổi điều kiện kết thúc:** exception có thể được chuyển thành HTTP response, transaction rollback hoặc retry tùy chính sách. Java vẫn quy định cách exception được ném trong phương thức; phần diễn giải ở biên ứng dụng là trách nhiệm framework.
- **Framework tương tác với cấu hình ngoài mã:** route mapping, bean profiles, property sources, validation provider. Một source file không nhất thiết chứa toàn bộ bằng chứng runtime.

### 8.2. Ví dụ với dữ liệu HTTP và sink cơ sở dữ liệu

~~~java
@GetMapping("/lookup")
String lookup(@RequestParam String username) throws SQLException {
    String sql = "SELECT name FROM users WHERE username = '" + username + "'";
    try (Statement statement = connection.createStatement();
         ResultSet rows = statement.executeQuery(sql)) {
        return rows.next() ? rows.getString(1) : "missing";
    }
}
~~~

Đoạn trên cố ý minh họa cách ghép SQL không an toàn. Một static analyzer cần kết hợp:
- **Java semantics:** nối chuỗi tạo SQL bằng dữ liệu `username`; `Statement.executeQuery` được gọi với chuỗi đó trên đường đi thích hợp.
- **Framework model:** `@RequestParam` trong endpoint HTTP thường nhận dữ liệu đầu vào từ client khi request đi qua cơ chế binding; đây là **source** có độ tin cậy thấp.
- **Library model:** `Statement.executeQuery(sql)` là một **sink** có ý nghĩa bảo mật đối với chuỗi SQL.
- **Data flow:** giá trị từ source đi qua biểu thức nối chuỗi đến sink, không được ràng buộc bằng parameterization.

Về mặt bảo mật, mẫu này có nguy cơ **SQL injection**. Nhưng chỉ nhìn thấy tên `username` hay annotation `@GetMapping` chưa đủ; công cụ cần đường đi liên quan, ngữ cảnh và mô hình của sink. Cách sửa là dùng `PreparedStatement` với placeholder cho giá trị:

~~~java
String sql = "SELECT name FROM users WHERE username = ?";
try (PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setString(1, username);
    try (ResultSet rows = statement.executeQuery()) {
        return rows.next() ? rows.getString(1) : "missing";
    }
}
~~~

Placeholder tách **giá trị** khỏi **cấu trúc SQL** ở vị trí tham số. Đó là hợp đồng API JDBC/driver trong cách dùng đúng, không phải “Spring tự làm sạch đầu vào”. Nếu dùng tên bảng/cột động, không thể thay trực tiếp bằng placeholder theo cùng cơ chế; cần danh sách cho phép và xử lý riêng.

## 9. Đọc cảnh báo để nhận ra giả định ẩn

Một cảnh báo phân tích tĩnh có thể được tóm tắt thành bốn phần:

> **Kết luận:** nguy cơ gì? **Đường đi:** lệnh nào, nhánh nào, nguồn–đích nào? **Cơ sở:** quy tắc Java, hợp đồng API hay mô hình framework nào? **Giả định:** bean, proxy, entrypoint, cấu hình và môi trường nào phải đúng?

Bảng triage dưới đây giúp tránh xử lý máy móc:

| Cảnh báo hoặc kết luận | Điều phải kiểm tra | Phản hồi nên ghi |
| --- | --- | --- |
| “Có thể dereference null dù đã gắn `@NotNull`” | Annotation được công cụ/runtime nào xử lý? Caller nào đi trực tiếp? | Dẫn đường đi thực tế và điều kiện validation/constructor |
| “`@Transactional` bảo đảm hai thao tác ghi là nguyên tử” | Lời gọi có đi qua proxy? Có transaction bao ngoài? Propagation và manager là gì? | Ghi phạm vi transaction đã chứng minh; nếu chưa biết thì không khẳng định |
| “Bean singleton nên không xảy ra race” | Field có mutable không? Có bao nhiêu thread? Đồng bộ bằng gì? | Đối chiếu Java Memory Model và concurrency thực tế |
| “Mọi input HTTP đã được validation nên an toàn” | Annotation kiểm tra thuộc tính nào? Validator đã chạy chưa? Có sanitizer/encoding phù hợp với sink không? | Phân tách validation nghiệp vụ với bảo vệ SQL/XSS |
| “Không thấy caller của handler nên code không thể chạy” | Framework có thể gọi qua reflection, route, event, lifecycle hook? | Thêm entrypoint model hoặc chứng minh không được đăng ký |
| “Không có lỗi vì unit test xanh” | Test có chạy đường gọi qua container và đường gọi trực tiếp không? | Ghi rõ môi trường, coverage và dữ liệu test |

**False positive** có thể do công cụ không hiểu contract đã được kiểm chứng của framework. **False negative** có thể xuất hiện khi công cụ tin một contract quá rộng, hoặc bỏ qua đường khởi tạo ngoài framework. Khi cần suppress một cảnh báo, hãy lưu nguồn gốc điều kiện bảo đảm và đặt suppression hẹp; không nên tắt toàn bộ rule chỉ vì vài trường hợp hợp lệ.

### Một checklist ngắn khi review

1. **Điểm phát hiện:** câu lệnh/biểu thức nào gây cảnh báo?
2. **Tính chắc chắn của Java:** ngôn ngữ hoặc JVM bảo đảm điều gì trên đường đi?
3. **Hợp đồng thư viện/framework:** ai thực hiện điều kiện bổ sung, vào thời điểm nào?
4. **Đường gọi:** có qua proxy/container/validator, hay có lối gọi trực tiếp?
5. **Cấu hình và version:** kết luận có phụ thuộc cấu hình không?
6. **Dữ liệu:** có thể đến từ request, DB, file, reflection, annotation processor hoặc thread khác không?
7. **Bằng chứng kiểm chứng:** test tích hợp, trace, cấu hình, mô hình tool hoặc phản ví dụ có xác nhận kết luận không?
8. **Quyết định:** sửa code, bổ sung model/test, ghi nhận false positive có căn cứ hay để trạng thái chưa xác định?

## 10. Đưa bài học vào IDE, build và CI

Cách dùng hợp lý trong dự án Java không cần đồng loạt bật mọi quy tắc phức tạp:

- **IDE:** bật kiểm tra kiểu, nullness, cảnh báo dereference, ràng buộc luồng điều khiển. Xem annotation nullability là contract của một hệ sinh thái cụ thể, đừng mặc nhiên coi nó được runtime thực thi.
- **Build:** biên dịch cùng phiên bản Java và annotation processing mong muốn; chạy các công cụ kiểm tra mã nguồn hoặc bytecode như PMD, Error Prone, SpotBugs theo khả năng và cấu hình riêng. Chú ý bytecode sau quá trình sinh mã có thể khác mã nguồn ban đầu.
- **CI cho pull request:** chạy unit test của logic Java và integration test những phần thực sự phụ thuộc container: validation, proxy transaction, security filter, callback và injection. So sánh lời gọi qua Spring bean với lời gọi tạo bằng `new` ở các ca phù hợp.
- **Cấu hình analyzer:** kiểm tra các framework models, library summaries và entrypoints được bật; lưu phiên bản và giả định của chúng cùng cấu hình chạy để kết quả tái lập.
- **Triage tập trung:** phân biệt lỗi chắc chắn theo ngôn ngữ, nguy cơ khả dĩ do chưa biết đường dữ liệu, và cảnh báo cần xác minh cấu hình framework. Theo dõi cảnh báo mới, có tác động cao trước khi chặn merge.

**Một test tích hợp không biến giả định framework thành quy tắc của ngôn ngữ.** Nó chỉ cung cấp bằng chứng thực nghiệm cho bản build, cấu hình và đường gọi được test. Kết hợp test với mô hình phân tích tĩnh giúp khẳng định hoặc điều chỉnh những giả định quan trọng và giảm báo nhầm mà không che khuất lỗi.

## 11. Tự kiểm tra hiểu biết

**Tình huống A.** Java method nhận `String name` không có kiểm tra null và gọi `name.length()`. Một controller truyền vào tham số từ HTTP với `@NotBlank`. Có thể kết luận lời gọi luôn an toàn vì Java đã kiểm tra annotation không?

**Tình huống B.** Một lớp Spring gắn `@Transactional` trên phương thức `write()`. Phương thức `run()` trong cùng lớp gọi `this.write()`. Trong proxy mode thông thường, interception của `write()` có xảy ra tại lời gọi đó không? Có được kết luận chắc chắn không có transaction nào đang hoạt động không?

**Tình huống C.** Một analyzer thấy `int x = Integer.MAX_VALUE; int y = x + 1;`. Đây là hành vi do framework hay ngôn ngữ xác định? `y` bằng bao nhiêu?

**Tình huống D.** Một bean singleton có `volatile int count` rồi thực thi `count++` từ hai luồng. Vì sao singleton và `volatile` chưa bảo đảm giá trị đếm chính xác?

**Tình huống E.** Công cụ SAST đánh dấu dữ liệu `@RequestParam` là untrusted source rồi theo dõi đến `Statement.executeQuery`. Kết luận của công cụ dựa trên những tầng thông tin nào? Nếu thiếu mô hình Spring, điều gì có thể xảy ra?

**Đáp án gợi ý:**

1. **Không.** Java cho phép tham chiếu `String` là null. `@NotBlank` chỉ được thực thi khi có Bean Validation phù hợp; gọi trực tiếp có thể bỏ qua validation.
2. Trong Spring proxy mode thông thường, `this.write()` không đi qua proxy nên không có **interception mới cho lời gọi đó**. Nhưng transaction do caller bao ngoài hoặc cơ chế khác vẫn có thể tồn tại; cần kiểm tra bối cảnh.
3. Do **ngôn ngữ Java** quy định. Phép cộng `int` tràn tạo `Integer.MIN_VALUE`, không tự ném exception.
4. Singleton mô tả số instance trong một scope; `volatile` bảo đảm một số quan hệ visibility/order nhưng `count++` vẫn là read–modify–write không nguyên tử; cần đồng bộ hoặc atomic operation.
5. Kết luận kết hợp **framework source model**, **luồng dữ liệu Java** và **hợp đồng JDBC sink**. Không có mô hình Spring, analyzer có thể bỏ sót request entrypoint/source và tạo false negative; nếu suy quá rộng, cũng có thể có false positive.

**Ghi nhớ:** Muốn suy luận đúng về mã Java, trước tiên xác định phần **được ngôn ngữ/JVM bảo đảm**, tiếp theo xác định **hợp đồng API**, rồi mới áp các **điều kiện framework và cấu hình thực sự được kiểm chứng**. Phân tích tĩnh đáng tin cậy khi mọi kết luận về nullness, transaction, injection hay security đều nêu rõ tầng ngữ nghĩa và giả định đã được sử dụng.
