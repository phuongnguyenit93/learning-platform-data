# Điểm vào và giả định về thành phần có thể được gọi

Một công cụ phân tích tĩnh Java có thể tìm thấy câu lệnh `userInput.length()`, phép chia với mẫu số có thể bằng 0 hoặc dữ liệu HTTP được ghép vào SQL. Tuy nhiên, để biết **cảnh báo có liên quan tới ứng dụng đang chạy hay không**, công cụ còn phải trả lời một câu hỏi quan trọng: **chương trình có thể bắt đầu thực thi từ đâu, và những thành phần nào có thể được gọi từ các điểm ấy?**

Đây là chủ đề **“Điểm vào và giả định về thành phần có thể được gọi”** trong chương **Phạm vi phân tích** của module `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS`. Kiến thức này kết nối các khái niệm phân tích tĩnh mã nguồn/bytecode, đồ thị gọi hàm, luồng điều khiển và luồng dữ liệu, diễn giải trừu tượng, phân tích bảo mật, đọc cảnh báo và cấu hình công cụ Java trong IDE, build, CI.

Điều quan trọng cần nhớ ngay từ đầu: **không tìm thấy đường gọi từ một tập điểm vào không đồng nghĩa phương thức không thể được gọi trong mọi tình huống**. Một ứng dụng Java có thể nhận lời gọi từ HTTP framework, message broker, scheduler, dependency injection, reflection, plugin, native code, test harness hoặc một ứng dụng bên ngoài sử dụng thư viện. Nếu bộ phân tích chỉ coi `main` là điểm vào, nó có thể bỏ qua một phần lớn hành vi thực tế.

Sau bài này, bạn có thể:

- Định nghĩa **entry point**, **root**, **reachability**, **call graph** và **phạm vi phân tích**.
- Phân biệt phạm vi **closed-world** và **open-world**, cùng những giả định về thành phần có thể được gọi.
- Nhận diện điểm vào trực tiếp, điểm vào do framework kích hoạt, callback, asynchronous task và public library API.
- Hiểu cách chọn điểm vào làm thay đổi call graph, phân tích liên thủ tục, kết quả SAST và khả năng gặp **false positive/false negative**.
- Đánh giá một cảnh báo theo **khả năng được gọi**, **điều kiện đường đi**, **đầu vào** và **mô hình môi trường**, thay vì chỉ nhìn một method có xuất hiện trong mã nguồn hay không.
- Thiết kế một checklist cấu hình và xác minh phạm vi cho IDE, build, CI.

## 1. Điểm vào là gì?

**Điểm vào phân tích** (*analysis entry point*, đôi khi gọi là *root* hoặc *entry method*) là một vị trí mà công cụ xem như **có thể được khởi động từ bên ngoài phần đồ thị đang phân tích**, nên không đòi hỏi phải tìm được một caller bên trong phạm vi để bắt đầu truy vết.

Trong ứng dụng command-line Java, `public static void main(String[] args)` thường là điểm bắt đầu trực tiếp do launcher lựa chọn:

```java
public final class App {
    public static void main(String[] args) {
        OrderService service = new OrderService();
        service.process(args);
    }
}

final class OrderService {
    void process(String[] input) {
        System.out.println(input.length);
    }
}
```

Nếu phân tích một ứng dụng CLI chạy từ `App.main`, ta có đường gọi:

```text
App.main(String[])
    └── OrderService.process(String[])
          └── System.out.println(int)
```

Một phân tích **từ trên xuống** (*top-down analysis*) có thể dùng `App.main` làm gốc, duyệt những lời gọi có thể tới và tính trạng thái liên thủ tục theo các cạnh đó.

Nhưng entry point ở đây là **lựa chọn của bài toán phân tích**, không phải thuộc tính cố định duy nhất của mọi mã Java. Nếu `OrderService` được đưa thành thư viện và client bên ngoài có quyền gọi một method public khác, tập gốc cần thay đổi. Nếu ứng dụng chạy trong container HTTP, JVM có thể khởi chạy qua launcher/framework, nhưng handler ứng dụng được framework gọi mà không có lời gọi tường minh từ `App.main` trong source của dự án.

### Ba điều khác nhau không nên đánh đồng

| Khái niệm | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Entry point** | Phân tích bắt đầu xét lời gọi từ đâu? | `main`, HTTP handler, message listener, API public |
| **Call graph reachability** | Từ các root đã chọn, có đường lời gọi **khả dĩ theo đồ thị** tới method không? | `main → service → repository` |
| **Path feasibility** | Có **đầu vào và trạng thái** thật khiến toàn bộ các nhánh/điều kiện trên đường đó xảy ra không? | Cần `id == null` và một guard đã bác bỏ `null` thì đường có thể bất khả thi |

Một method **có mặt trong call graph** không chứng minh có lần chạy thực sự tới nó. Ngược lại, method **vắng mặt khỏi call graph** chỉ là kết luận đáng tin nếu tập entry points và các cạnh có thể gọi đã được mô hình hóa đủ cho phạm vi công bố.

## 2. Mô hình bằng đồ thị gọi hàm

Đặt:

\[
G=(V,E)
\]

với `V` là tập các method hoặc các nút theo ngữ cảnh gọi, và `E` là tập cạnh có thể gọi. Một cạnh `(m,n)` nghĩa là trong mô hình, khi đang ở `m`, chương trình **có thể** gọi `n`. Cạnh không nhất thiết có nghĩa lời gọi xảy ra trên mọi lần chạy.

Gọi `R` là tập gốc. Tập method **reachable theo đồ thị** được tính bằng cách bắt đầu từ `R` rồi lặp theo các cạnh:

\[
Reach_G(R)=\mu X.\;(R\cup Succ_G(X))
\]

Ký hiệu `\mu` chỉ **điểm cố định nhỏ nhất**: tập nhỏ nhất chứa các root và tất cả method có thể đi tới qua những cạnh của đồ thị. Với call graph hữu hạn, có thể tìm bằng DFS/BFS/worklist.

```mermaid
flowchart TD
    A["main() — root"] --> B["OrderService.handle()"]
    B --> C["Repository.save()"]
    D["WebhookController.receive() — root HTTP"] --> E["WebhookService.verify()"]
    E --> C
    X["DebugHelper.unsafe()"]:::extra
    classDef extra fill:#eee,stroke:#999,color:#222
```

Ở sơ đồ:
- Nếu chỉ chọn `main()` làm root, các node theo nhánh `WebhookController` có thể không được khám phá.
- Nếu thêm `WebhookController.receive()` làm root, ta bao phủ thêm đường HTTP tới `Repository.save()`.
- `DebugHelper.unsafe()` không có cạnh vào trong đồ thị **đang xét**, nhưng chưa thể nói nó không được gọi ở bất kỳ môi trường, cấu hình hay client nào.

**Cảnh báo quan trọng:** `Reach_G(R)` là tập **reachable theo call graph được xây dựng**, không tự bằng tập method thực tế có thể chạy. Độ tin cậy phụ thuộc vào độ đầy đủ của root và cạnh, đặc biệt với virtual dispatch, reflection, thư viện và native.

### Hai hướng phân tích

- **Reachability-driven/top-down:** đi từ root theo call graph. Thường giúp tập trung nguồn lực vào mã có khả năng tham gia ứng dụng đang xét, nhưng dễ bỏ sót khi root hoặc cạnh chưa đầy đủ.
- **Whole-module/bottom-up hoặc per-method:** phân tích mọi method trong artifact theo một giả định đầu vào rộng. Có thể tìm vấn đề trong API chưa được gọi nội bộ, nhưng đôi khi tạo cảnh báo không liên quan tới workload cụ thể.

Hai hướng có thể được kết hợp: chạy kiểm tra cục bộ trên mọi method và dùng reachability từ root để **xếp hạng/ưu tiên** thay vì bỏ hết cảnh báo ngoài đồ thị.

## 3. Một ứng dụng Java có nhiều kiểu điểm vào

Không có quy tắc rằng chỉ method có tên `main` mới có thể là entrypoint.

| Bối cảnh chạy | Vị trí có thể là root | Ai thực sự gọi? | Điều kiện cần kiểm tra |
| --- | --- | --- | --- |
| **Ứng dụng CLI** | `public static void main(String[])` của class được chọn chạy | Java launcher hoặc bootstrap | Main class, args, launcher, classpath/module path |
| **Ứng dụng HTTP** | Controller/servlet handler hoặc route callback | Web server/framework | Route mapping, HTTP method, filter/security, binding |
| **Message consumer** | Listener/handler nhận message | Broker client/framework | Subscription/topic, deserializer, retry, cấu hình consumer |
| **Scheduler** | Task/callback theo lịch | Scheduler/executor/framework | Job có đăng ký không, trigger, instance, concurrency |
| **Event system** | Listener/callback | Event dispatcher | Listener có đăng ký không, event nào có thể phát |
| **Test** | Method test và lifecycle hooks | JUnit/TestNG/test runner | Engine, discovery, test profile/fixtures |
| **Library/JAR** | Public/exported API hoặc SPI callback | Ứng dụng tiêu thụ thư viện | Hợp đồng, classpath, package/module export, API client |
| **Plugin** | Extension interface, `ServiceLoader` provider | Host/plugin framework | Provider được discover/enable, service descriptor |
| **Native/JNI** | Callback từ native vào Java hoặc lời gọi native | Native runtime/host | Signature, registration, native summary |
| **Async** | `Runnable.run`, `Callable.call`, continuation callback | Executor/completion framework | Task được submit, future hoàn tất, lifecycle |

Có những **entry point gián tiếp**: method là root trong mô hình của thành phần ứng dụng, dù một framework ngoài repository mới là caller thực. Đây là một quyết định **mở ranh giới phân tích**: phần mã ngoài được biểu diễn bằng giả định rằng nó có thể kích hoạt callback.

## 4. Ví dụ: chỉ nhìn `main` sẽ bỏ sót HTTP handler

Xét một lớp Spring Web minh họa:

```java
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@RestController
final class ReportController {
    @GetMapping("/reports/length")
    int length(@RequestParam(required = false) String text) {
        return text.length();
    }
}
```

Đây là **ví dụ cần Spring và cấu hình web phù hợp**, không phải mã Java SE có thể tự chạy độc lập. Trên một đường request mà framework binding cho phép `text == null`, lời gọi `text.length()` sẽ gây `NullPointerException`. Việc `required = false` làm câu hỏi về khả năng `null` trở nên quan trọng, nhưng kết luận cuối cùng cần xét phiên bản/cấu hình binding và mọi giá trị mặc định.

Nếu analyzer chỉ tìm lời gọi từ `main` trong **mã ứng dụng** mà không mô hình hóa cách Spring đăng ký route, có thể nó **không thêm** `ReportController.length` vào tập reachable. Khi đó:
- Một phép quét **chỉ method reachable** có thể bỏ sót cảnh báo thật tại handler.
- Một phép quét **mọi method độc lập** có thể vẫn báo NPE, dù call graph từ `main` không chứa handler.
- Một bộ phân tích **framework-aware** có thể chọn controller method như một root và thêm precondition/binding model phù hợp.

Vậy câu hỏi triage không chỉ là “công cụ có tìm ra NPE không?” mà là **“nó đã biết entrypoint HTTP này và mô hình tham số của nó chưa?”**

### Không suy luận root chỉ từ annotation một cách vô điều kiện

Một method có `@GetMapping` không tự bảo đảm route **đang được đăng ký** ở một bản deploy cụ thể. Nó có thể nằm trong module không được load, controller không được component scan, route bị điều kiện cấu hình vô hiệu, hoặc profile không bật. Ngược lại, route có thể được đăng ký **lập trình bằng code** mà không có annotation. Một mô hình sound theo hướng bảo thủ đôi khi coi mọi controller ứng viên là có thể gọi; kết quả sẽ rộng hơn workload thực.

Để kết luận về một bản triển khai, cần ghi **Spring config, component scan, dependency, profile, security filter, route registry và artifact được deploy** khi những điều ấy ảnh hưởng reachability.

## 5. Callback, listener và code bị gọi ngược từ framework

Xét code Java thuần:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.function.Consumer;

final class EventBus {
    private final List<Consumer<String>> listeners = new ArrayList<>();

    void register(Consumer<String> listener) {
        listeners.add(listener);
    }

    void emit(String event) {
        for (Consumer<String> listener : listeners) {
            listener.accept(event);
        }
    }
}
```

Ứng dụng có thể làm:

```java
EventBus bus = new EventBus();
bus.register(value -> System.out.println(value.length()));
bus.emit("hello");
```

Ở ví dụ này, lời gọi trực tiếp là `bus.emit(...)`; callback thực tế nằm trong lambda được truyền vào `register`. Muốn vẽ call graph, công cụ cần biết dữ liệu callback được lưu trong collection, lấy ra và gọi qua `Consumer.accept`.

Nếu `EventBus` là một framework/library ngoài phạm vi và analyzer chỉ biết chữ ký `register`/`emit`, nó có thể **không nhìn thấy** đường gọi từ dispatcher tới callback. Có thể cần **library summary** hoặc giả định mọi callback đã đăng ký có thể được gọi.

Điều này ảnh hưởng cả luồng dữ liệu: callback nhận `event` từ dispatcher, nên muốn phân tích nullness/taint trong lambda phải biết **điều kiện về dữ liệu event**. Chỉ đánh dấu lambda là một root với đối số “tự do” có thể sound theo hướng bảo thủ trong một số mô hình, nhưng dễ cho false positive nếu event framework luôn bảo đảm non-null.

### “Có thể đăng ký” khác “đã đăng ký”

Một method implementing `Listener` không tự được gọi nếu không có instance được đăng ký theo đường thực. Mặt khác, library public API có thể cho phép client bên ngoài đăng ký listener ở runtime. **Một kết luận đúng cho ứng dụng closed-world chưa chắc đúng cho thư viện open-world.**

## 6. Task bất đồng bộ, scheduler và luồng thực thi

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

ExecutorService executor = Executors.newSingleThreadExecutor();
try {
    executor.submit(() -> {
        System.out.println("Run from worker");
    });
} finally {
    executor.shutdown();
}
```

Đoạn code gửi một `Runnable` cho executor. Tại source, caller trực tiếp gọi `submit`; **thân lambda** được chạy sau đó qua cơ chế thread/executor. Một call graph không mô hình hóa hành vi `ExecutorService.submit` có thể bỏ sót cạnh kích hoạt `Runnable.run`.

Cũng cần phân biệt:
- **Task được tạo:** lambda hoặc object `Runnable` tồn tại.
- **Task được đăng ký/submit:** hệ thống đã nhận yêu cầu thực thi.
- **Task thực sự chạy:** phụ thuộc lifecycle, trạng thái executor, hủy task và scheduler.
- **Task chạy xong:** còn phụ thuộc exception, blocking và điều kiện dừng.

Một analyzer ưu tiên **bao phủ an toàn** thường coi callback đã submit là có thể chạy; nó không nhất thiết chứng minh scheduler sẽ cho nó chạy trên mọi lần thực thi. Cần xem thêm **happens-before, đồng thời và shared state** khi cảnh báo liên quan race hoặc thứ tự chạy.

Với framework scheduler, một method mang annotation hẹn giờ có thể cần được đưa thành root nếu scheduler thực sự bật. Không nên kết luận “method không có caller trong mã ứng dụng nên là dead code” nếu framework có thể gọi nó theo lịch.

## 7. Library API và giả định thế giới mở

Đối với một **ứng dụng cụ thể**, bộ phân tích có thể xem toàn bộ mã được deploy và một tập điểm vào xác định: đây là mô hình **closed-world** có điều kiện.

Đối với một **thư viện công khai**, client ngoài repository có thể gọi các phương thức được cung cấp bởi API. Nếu chỉ lấy lời gọi nội bộ làm gốc, tool sẽ dễ bỏ sót vấn đề trong các method mà người sử dụng thư viện có thể gọi.

```java
package example.library;

public final class TextUtilities {
    public static int length(String input) {
        return input.length();
    }

    public static String fixedName() {
        return "sample";
    }
}
```

Phân tích thư viện nên cân nhắc `TextUtilities.length` như một entrypoint **có thể được gọi từ bên ngoài** tùy khả năng truy cập thực tế. Nếu hợp đồng không cấm `null`, `length(null)` có thể gây NPE; nếu hợp đồng yêu cầu non-null, analyzer có thể phát hiện **caller vi phạm** khi phân tích client.

**Không nên mặc định mọi method `public` đều được gọi trong mọi ứng dụng.** Nhưng khi cung cấp **bảo đảm về thư viện**, không thể chỉ dựa trên “không có caller trong source của thư viện” để loại method public.

### Closed-world và open-world theo phạm vi bảo đảm

| | **Closed-world assumption** | **Open-world assumption** |
| --- | --- | --- |
| **Giả định** | Tập class, entrypoint và cơ chế gọi cần xét đã đóng/đủ trong mô hình | Có thể có client, subclass, plugin hoặc lời gọi từ bên ngoài |
| **Reachability** | Có thể prune method không reachable từ roots đã xác định | Cần bảo thủ với public/exported API, override và callback |
| **Ưu điểm** | Giảm phạm vi, đỡ tốn chi phí, ít cảnh báo không liên quan workload | Phù hợp phân tích thư viện/khả năng mở rộng trong tương lai |
| **Rủi ro** | Thiếu root/framework/native sẽ tạo false negative | Quá nhiều root/đích gọi có thể gây false positive, chi phí tăng |
| **Kết luận phù hợp** | “Trong bản triển khai và entrypoint A, không thấy đường đến B” | “Không loại trừ client bên ngoài gọi B nếu API cho phép” |

Thế giới đóng **không có nghĩa mã được chứng minh không thể có plugin/reflection**. Nó là **lựa chọn mô hình**: tất cả những cách kích hoạt trong phạm vi đang được giả định đã biết. Nếu giả định ấy sai thì kết luận reachability dựa trên nó không còn đáng tin.

### Public API còn phụ thuộc module và môi trường

Java có `public`, `protected`, package-private, `private`; JPMS có `exports`, `opens`; reflection và method handles có quy tắc truy cập riêng. Một method `public` trong class của package không được export không giống public API dễ tiếp cận từ mọi module. Nhưng cũng không nên suy ngược rằng private method **không thể chạy**: nó có thể được gọi từ code cùng class, reflective access được cấp quyền hoặc code được sinh thích hợp.

Khi thiết lập root cho thư viện, nên dùng **API surface thực sự** và các **extension point** được công bố, thay vì chỉ lọc từ khóa `public` hoặc đếm caller nội bộ.

## 8. Virtual dispatch: một lời gọi có thể tới nhiều implementation

Xét Java:

```java
interface Notifier {
    void send(String message);
}

final class EmailNotifier implements Notifier {
    public void send(String message) {
        System.out.println("email: " + message);
    }
}

final class LogNotifier implements Notifier {
    public void send(String message) {
        System.out.println("log: " + message);
    }
}

static void notifyOnce(Notifier notifier) {
    notifier.send("ready");
}
```

Ở source, `notifyOnce` gọi `Notifier.send`. Runtime có thể dispatch đến `EmailNotifier.send`, `LogNotifier.send` hoặc implementation hợp lệ khác. **Call graph** cần một tập đích có thể gọi; các thuật toán thường khác nhau về cách xấp xỉ.

| Cách tiếp cận (khái niệm) | Cách xác định ứng viên đích | Đánh đổi |
| --- | --- | --- |
| **CHA — Class Hierarchy Analysis** | Dựa trên quan hệ kế thừa/implements và tập class đã biết | Có thể bao gồm implementation không bao giờ được tạo; nếu classpath thiếu hoặc open-world chưa được xử lý, có nguy cơ thiếu đích |
| **RTA — Rapid Type Analysis** | Thường lọc theo các kiểu được thấy là khởi tạo trong phạm vi đang xét | Ít cạnh giả hơn nhưng phụ thuộc root và mô hình cấp phát; reflection/DI chưa thấy có thể bị bỏ sót |
| **Points-to analysis** | Dùng tập đối tượng/kiểu receiver tại call site | Có thể chính xác hơn, chi phí tăng và vẫn dựa vào mô hình heap |
| **Context-sensitive analysis** | Phân biệt một số ngữ cảnh caller/receiver | Giảm trộn đường gọi nhưng tốn thời gian/bộ nhớ hơn |

Nếu analyzer không thấy `new EmailNotifier()` trong source vì instance được **framework tạo bằng reflection**, một call graph dựa đơn thuần trên những class được cấp phát tường minh có thể bỏ sót `EmailNotifier.send`.

Ngược lại, một phân tích bao toàn bộ implementation trong classpath có thể báo lỗi trên một nhánh mà bản deploy không bao giờ chọn, tạo **cảnh báo tiềm năng** cần kiểm tra cấu hình.

### Một cạnh call graph không tự chứng minh nhánh khả thi

Giả sử một method có thể gọi `dangerous()` về mặt kiểu, nhưng luôn có guard phủ định một trạng thái. Call graph thường chứa cạnh vì nó xấp xỉ lời gọi **có thể xảy ra** mà không giải mọi ràng buộc đường đi. Để xác minh khả năng tới đúng câu lệnh gây lỗi, có thể cần **path-sensitive data-flow**, SMT hoặc test cụ thể.

## 9. Reflection, ServiceLoader và plugin

### Reflection

```java
Class<?> type = Class.forName(className);
Object instance = type.getDeclaredConstructor().newInstance();
type.getMethod(methodName).invoke(instance);
```

`className` và `methodName` được quyết định tại runtime. Nếu công cụ không biết tập giá trị có thể có của hai chuỗi này, nó có thể không xác định chính xác method nào được gọi.

Một số chiến lược phân tích:
- **String/constant propagation:** khi tên class/method là hằng hoặc được suy ra từ dữ liệu có giới hạn.
- **Reflection modeling:** tóm tắt các API reflection và các đường phát sinh đối tượng.
- **Conservative fallback:** giả định thêm nhiều target khả dĩ khi thông tin không rõ.
- **Configuration hints:** cho phép người dùng kê khai các entrypoint, class, field hoặc callback được runtime truy cập.

**Đánh đổi:** mở rộng quá nhiều target có thể làm tăng false positive; bỏ qua reflection có thể gây false negative.

### ServiceLoader

```java
import java.util.ServiceLoader;

for (PaymentProvider provider : ServiceLoader.load(PaymentProvider.class)) {
    provider.pay();
}
```

`PaymentProvider` ở ví dụ là một interface giả định. Provider có thể được khai báo qua metadata dịch vụ trong JAR hoặc module. Nếu chỉ tìm `new ProviderImpl()` trong source, công cụ có thể không phát hiện implementation được `ServiceLoader` tạo.

Việc bảo đảm provider nào thực sự khả dụng phụ thuộc **artifact được đóng gói, module/service descriptor, class loader và cấu hình deploy**. Với plugin system, tập implementation còn có thể thay đổi mà không sửa source chính.

Không nên xem một implementation `implements PaymentProvider` là chắc chắn được gọi, cũng không nên loại nó chỉ vì không có lệnh `new` nội bộ.

## 10. Initialization, constructor và lifecycle cũng thuộc phạm vi

Công cụ có thể phân tích một method `run` nhưng bỏ qua **trạng thái được thiết lập trước khi run**.

```java
final class Settings {
    private static final String DEFAULT_REGION = chooseRegion();

    private static String chooseRegion() {
        return System.getProperty("region", "ap-southeast");
    }

    static String region() {
        return DEFAULT_REGION;
    }
}
```

Java có quy tắc **class initialization**: `<clinit>` được thực thi ở những thời điểm khởi tạo lớp theo ngữ nghĩa JVM, không nhất thiết chỉ vì class đã được tải hoặc tham chiếu kiểu xuất hiện trong source. Lời gọi `Settings.region()` có thể kích hoạt khởi tạo lớp trước khi trả kết quả, với phụ thuộc vào property môi trường.

Để mô hình chính xác `region()`, analyzer cần tính đến:
- Constructor và instance initializer có tạo state nào.
- Static initialization và thứ tự khởi tạo class.
- Lazy initialization hoặc việc singleton được framework thiết lập.
- Trạng thái cấu hình và input môi trường được đọc trong quá trình khởi tạo.

**Một điểm vào không chỉ là tên method**: còn có **trạng thái ban đầu** được giả định ở thời điểm method được gọi. Một helper có vẻ an toàn khi object đã khởi tạo đầy đủ có thể không an toàn nếu được gọi trong constructor trước khi tất cả field hợp lệ.

## 11. Phân tích theo method độc lập và phân tích từ entrypoint cho kết quả khác nhau

Xét helper:

```java
final class ArrayAccess {
    static int at(int[] values, int index) {
        return values[index];
    }
}
```

Nếu phân tích **method độc lập**, các tham số có thể được coi là **đầu vào tự do** theo kiểu:
- `values` có thể `null`;
- `index` có thể âm hoặc ≥ độ dài mảng;
- từ đó có thể phát sinh NPE hoặc `ArrayIndexOutOfBoundsException`.

Nếu chỉ xét một caller:

```java
static int fromValidatedRequest(int[] values, int index) {
    if (values == null || index < 0 || index >= values.length) {
        return -1;
    }
    return ArrayAccess.at(values, index);
}
```

Trên đường caller thực sự gọi `ArrayAccess.at`, guard bảo đảm mảng khác null và chỉ số nằm trong đoạn hợp lệ. Phân tích **liên thủ tục có xét điều kiện từ caller** có thể chứng minh không có NPE/index exception ở lời gọi helper ấy.

**Đừng vội suppress** phát hiện tại `ArrayAccess.at` chỉ vì caller này an toàn: nếu `at` còn được gọi từ public API, test khác, framework callback hoặc client thư viện, tham số tự do vẫn có thể được truyền trực tiếp.

### Hai phạm vi đúng nhưng trả lời hai câu hỏi khác nhau

1. **Method-local safety:** helper có an toàn với **mọi input được hợp đồng cho phép** không?
2. **Application-entrypoint safety:** từ các root và caller trong bản deploy đã xác định, có đường hợp lệ tới lỗi không?

Nếu muốn thiết kế thư viện chắc chắn, thường cần quan tâm câu (1). Nếu muốn giảm ưu tiên cảnh báo trong một workload cụ thể, có thể quan tâm câu (2), miễn những giới hạn được ghi rõ.

### Không đánh đồng loại cảnh báo

Trong ví dụ này, một analyzer có thể:
- Báo **possible NPE** vì chưa có hợp đồng non-null.
- Báo **possible out-of-bounds** vì thiếu range constraint.
- Không báo gì nếu được cung cấp precondition chính xác.
- Báo “method unreachable từ root hiện tại” nếu chỉ có một root và call graph thiếu caller.

Bốn kết quả không mâu thuẫn nếu chúng được tạo dưới **những bộ giả định khác nhau**.

## 12. Điểm vào trong kiểm thử không nhất thiết là điểm vào production

JUnit có thể tạo instance, chạy lifecycle hooks và gọi method test mà không cần một `main` do người dùng viết:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;

class CalculatorTest {
    @Test
    void verifiesAddition() {
        assertEquals(5, Calculator.add(2, 3));
    }
}
```

Nếu công cụ phân tích cả test source, cần phân biệt:
- **Production application roots:** từ launcher/HTTP/message/scheduler thực sự deploy.
- **Test roots:** các method do test engine khám phá và kích hoạt cùng fixture/hook.
- **Build-time roots:** annotation processor, code generator, plugin chạy trong quá trình build; không nhất thiết có mặt ở runtime sản phẩm.

Method chỉ được gọi trong test **không tự trở thành đường thực thi production**. Nhưng code production cũng có thể được test gọi với input rộng hơn workload bình thường; đây là lợi thế để kiểm thử API ở biên và phát hiện lỗi trước khi có caller mới.

Một số test sử dụng reflection hoặc framework lifecycle, nên nếu analyzer chỉ suy call graph từ lời gọi tường minh trong source test, nó vẫn có thể bỏ sót những method test thực sự được thực thi.

## 13. Entry point và phân tích bảo mật source–sink

Trong **taint analysis**, câu hỏi không chỉ là “sink có xuất hiện?” mà là:
1. **Source** dữ liệu không tin cậy có thể xuất hiện ở entrypoint nào?
2. Dữ liệu đi qua những lời gọi, field và phép gán nào?
3. Có **guard/sanitization/parameterization** nào làm thay đổi điều kiện an toàn?
4. **Sink** có thể được gọi trên đường đó không?
5. Môi trường/đối tượng nào làm đường thực sự khả thi?

Ví dụ controller:

```java
// Ví dụ cần Spring Web và JDBC đã được cấu hình.
@GetMapping("/find")
List<String> find(@RequestParam String q) throws SQLException {
    String sql = "SELECT name FROM users WHERE name = '" + q + "'";
    try (Statement s = connection.createStatement();
         ResultSet rows = s.executeQuery(sql)) {
        // Chuyển ResultSet thành List<String>...
    }
    return List.of();
}
```

Đoạn này là **mã minh họa rút gọn**: `connection` giả định đã được cung cấp, phần chuyển kết quả chưa được triển khai và trả về danh sách rỗng. Ý nghĩa phân tích là **dữ liệu HTTP `q` chảy vào chuỗi SQL trước `executeQuery`**; cách ghép chuỗi tạo nguy cơ SQL injection nếu route/call path thực sự hoạt động.

Nếu engine chỉ biết `main`, có thể bỏ cả **source HTTP** và **path đến sink**. Nếu engine coi mọi method là root nhưng không gắn dữ liệu HTTP vào tham số `q`, nó cũng có thể **bỏ lỡ taint** dù nhìn thấy sink.

Một mô hình framework tốt cần **cặp thông tin**:
- **Root/callability:** controller method có thể được framework gọi.
- **Input/source semantics:** tham số `@RequestParam` đến từ request, thường là dữ liệu không tin cậy.

Vì thế, **thêm entrypoint không tự động đủ** cho SAST bảo mật. Cần cả mô hình nguồn dữ liệu và các điều kiện an toàn ở API nhạy cảm.

## 14. Security filter, route và quyền truy cập: reachability không đồng nghĩa khai thác

Một route có thể tồn tại và được gọi nhưng bị **authentication/authorization middleware** chặn trước khi vào handler, hoặc chỉ mở cho một vai trò cụ thể.

Phân biệt:

| Cấp độ | Ý nghĩa | Chưa chứng minh điều gì? |
| --- | --- | --- |
| **Method declared** | Có khai báo method trong artifact | Method được đăng ký/có caller không |
| **Reachable in call graph** | Có đường cạnh từ root đã chọn trong đồ thị | Request thật có qua guard/filter không |
| **Route registered** | Framework có mapping cho method | Mọi request/role có quyền truy cập không |
| **Path feasible** | Có trạng thái/input vượt qua các guard trong mô hình | Đường đã chạy và gây lỗi theo runtime chưa |
| **Concrete replay** | Một môi trường thử nghiệm quan sát được hành vi | Mức độ ảnh hưởng hoặc khai thác trong production có giống không |

**Ví dụ:** controller nhận input bất kỳ nhưng security filter chỉ cho phép admin truy cập. Một báo cáo SAST có thể vẫn đúng rằng **admin input** có thể đến sink; nhưng nói “người dùng không xác thực chắc chắn khai thác được” sẽ là kết luận quá mức nếu chưa chứng minh đường vượt filter.

Ngược lại, không nên đánh dấu một sink an toàn chỉ vì có một annotation security mà analyzer **chưa xác nhận** nó được thực thi đúng đường gọi, proxy/filter và cấu hình. Hợp đồng framework phải được kiểm tra cùng bản deploy và giả định phân tích.

## 15. Khi nào tập điểm vào quá hẹp hoặc quá rộng?

### Tập điểm vào quá hẹp

```text
Roots = {App.main}
Bỏ qua:
  - Spring controller
  - scheduled job
  - Kafka listener
  - public library API dùng bởi client khác
```

**Hệ quả có thể có:** call graph thiếu cạnh, data-flow bị cắt, vulnerability ở callback không được quét trong chế độ reachable-only. Đây là nguy cơ **false negative do thiếu phạm vi**.

### Tập điểm vào quá rộng

```text
Roots = mọi method trong tất cả dependency JAR
Input = bất kỳ giá trị hợp kiểu
Mọi virtual target = có thể chạy
```

**Hệ quả có thể có:** số lượng path/state rất lớn, cảnh báo ở code không được deploy/có thể không bao giờ được gọi, false positive do thiếu precondition và môi trường. Đây là đánh đổi thường gặp của **open-world/bảo thủ**.

### Cân bằng theo mục tiêu

- **Ứng dụng backend cụ thể:** seed từ route, listener, scheduler, startup hook và các public interface được hệ ngoài gọi.
- **Thư viện dùng chung:** seed từ public/exported API, SPI và extension points; không loại method chỉ vì không có caller nội bộ.
- **Phân tích bảo mật:** ưu tiên entrypoint mang input không tin cậy và những path tới sink quan trọng, nhưng không bỏ các callback không nằm trong request HTTP.
- **Kiểm tra style hoặc pattern AST cục bộ:** có thể quét toàn module không cần call graph; vì thế thiếu root không ảnh hưởng mọi loại rule như nhau.
- **Code review một thay đổi:** tập trung method thay đổi và caller/callee liên quan, song vẫn lưu những giả định chưa bao phủ.

Một quyết định “không quét test” khác với quyết định “test không là root production”; cả hai có thể hợp lý, nhưng phải phân biệt **bỏ file khỏi quét** và **loại method khỏi đường reachable**.

## 16. Giới hạn của kết luận “không reachable”

Một số công cụ báo **dead code/unreachable method**. Cần phân biệt:

1. **Unreachable statement trong CFG của một method:** ví dụ sau `return` vô điều kiện (nếu ngôn ngữ cho phép thể hiện/biên dịch). Đây là phân tích luồng điều khiển nội bộ.
2. **Unreachable method từ tập root:** method không có đường trong **call graph đã dựng**.
3. **Never executed in tests:** không được quan sát trong tập test cụ thể.
4. **Cannot be called by any client:** khẳng định mạnh về toàn bộ môi trường/ứng dụng, cần chứng minh phạm vi đầy đủ.

Các khái niệm này không tương đương. Một method không có coverage trong test vẫn có thể được chạy production; một method vắng khỏi graph từ `main` vẫn có thể được framework gọi; một method nằm trong graph vẫn có thể nằm trên đường đi bất khả thi.

**Đặc biệt với việc xóa mã:** chỉ nên xóa method được coi là dead khi đã xem:
- Các gọi bằng reflection/JNI, serialization, plugin hoặc cấu hình.
- API public và backward compatibility.
- Test/runtime discovery và framework convention.
- Khả năng module/JAR được tiêu thụ bởi client khác.
- Config của các environment khác nhau, các feature flag và job chạy theo lịch.

Một báo cáo “unreachable from configured roots” là bằng chứng hữu ích cho **một phạm vi**, không phải giấy phép tự động xóa API.

## 17. Sai lệch phạm vi tạo false positive và false negative

| Giả định hoặc thiếu sót | Ví dụ | Tác động có thể có |
| --- | --- | --- |
| **Thiếu entrypoint thật** | Không seed `@RestController` | Bỏ sót path thật đến lỗi → false negative trong reachable-only analysis |
| **Thiếu callback edges** | `Executor.submit` không nối tới `Runnable.run` | Bỏ sót luồng dữ liệu/exception trong task |
| **Bỏ qua reflection** | `Class.forName` tạo handler từ config | Không thấy implementation được chạy |
| **Giả định mọi public method được gọi với input bất kỳ** | Helper chỉ được gọi sau guard từ một app đóng | Có thể báo lỗi không khả thi trong app ấy |
| **CHA quá rộng** | Bao gồm implementation không bao giờ được instantiate ở deploy này | Có thể cho false positive và tăng chi phí |
| **RTA quá hẹp vì thiếu cấp phát động** | Bean tạo qua DI/reflection không thấy `new` | Có thể bỏ sót target thật |
| **Thiếu precondition môi trường** | Tưởng user không xác thực có thể qua admin-only route | Đánh giá mức độ khai thác quá cao |
| **Tin annotation sai** | Tưởng validation/transaction luôn chạy | Có thể bỏ sót lỗi hoặc đánh giá sai đường |
| **Chỉ nhìn bytecode trong artifact cũ** | CI quét version chưa chứa code mới | Phạm vi mã thực bị lệch |
| **Classpath thiếu dependency** | Method resolution bị thiếu | Cả cảnh báo giả và bỏ sót cạnh, tùy engine |

**Không phải mọi lỗi nằm ngoài root đều là false positive.** Nếu một thư viện đang cung cấp API cho client khác, cảnh báo trong method ấy có thể rất quan trọng dù ứng dụng nội bộ không gọi. Trước khi phân loại, phải xác định **đối tượng được bảo vệ là bản deploy nào hay API thư viện nào**.

Một kỹ thuật triage hữu ích là để mỗi cảnh báo kèm **nhãn phạm vi**:
- `REACHABLE_FROM_CONFIGURED_ENTRYPOINT`;
- `LOCAL_ISSUE_IN_METHOD`;
- `PUBLIC_API_POTENTIAL`;
- `UNREACHABLE_IN_CURRENT_MODEL`;
- `FRAMEWORK_OR_REFLECTION_UNKNOWN`.

Các nhãn này là **ví dụ thiết kế báo cáo**, không phải chuẩn được mọi công cụ sử dụng. Chúng giúp người đọc hiểu **lý do** một finding có hoặc không có đường gọi.

## 18. Phạm vi phân tích là nhiều chiều, không chỉ danh sách root

Một cấu hình phân tích Java gồm nhiều quyết định liên quan:

| Chiều phạm vi | Câu hỏi |
| --- | --- |
| **Artifacts/source sets** | Quét `src/main/java`, bytecode build, generated code, test hay dependency nào? |
| **Entrypoints** | Root là CLI, HTTP, scheduled job, message listener, public API, test hay plugin callback? |
| **Call graph model** | Có virtual dispatch, reflection, dynamic loading, native callbacks và framework edges không? |
| **Input assumptions** | Tham số có thể null? Dữ liệu từ HTTP/DB/broker có thuộc miền đầu vào không tin cậy? |
| **Environment assumptions** | Profile, route registration, roles, config, DB state, Java version nào? |
| **Analysis sensitivity** | Flow/path/context/field/object sensitivity mức nào? |
| **Library summaries** | Những API nào có contract non-null, taint source/sink, resource effects? |
| **Resources** | Timeout, recursion depth, loop unrolling, solver budget, memory limit? |
| **Properties** | Đang kiểm tra nullness, resource, security, taint hay chỉ style/metrics? |

Một thay đổi ở root có thể tác động mạnh đến những rule liên thủ tục nhưng **không thay đổi** rule kiểm tra tên biến. Tương tự, thêm dependency JAR có thể bổ sung call target cho một lời gọi ảo, nhưng không thay đổi AST source code của method đang xét.

Khi so hai lần quét CI, cần giữ/ghi lại những chiều này. Nếu số cảnh báo giảm từ 300 xuống 50 sau khi thay call graph configuration, chưa thể kết luận code đã an toàn hơn: có thể engine đã **mất entrypoints hoặc bỏ qua modules**.

## 19. Quy trình xác định entrypoints cho một ứng dụng Java

Một cách làm có thể kiểm tra lại:

1. **Xác định mục tiêu:** kiểm tra một bản deploy backend, một thư viện API, một ứng dụng CLI hay một artifact thử nghiệm?
2. **Liệt kê artifact trong phạm vi:** module được build, generated bytecode, dependency cần mô hình và profile chạy.
3. **Liệt kê nguồn kích hoạt bên ngoài:** HTTP route, broker topic, scheduler, servlet lifecycle, plugin loader, test runner và public API.
4. **Định nghĩa root hoặc harness:** thêm framework callback tương ứng; nếu không có hỗ trợ trực tiếp thì tạo summary/harness do công cụ hỗ trợ, không tự coi mọi method là root một cách thiếu giải thích.
5. **Mô tả input và trạng thái ban đầu:** parameter binding, nullable, authentication, lifecycle, class initialization, object construction.
6. **Xây/kiểm tra call graph:** tìm các callback, virtual target, reflection/service provider/native edges quan trọng.
7. **Kiểm tra các đường mẫu:** chọn một route và lần đến business service, repository, sink; đối chiếu với luồng chạy/test nếu khả thi.
8. **Ghi ngoại lệ/giới hạn:** dynamic plugin chưa biết, thư viện thiếu source, environment khác với production.
9. **Chạy phân tích và phân loại finding:** tách local warning, reachable warning, public API concern và unknown.
10. **Lưu cấu hình trong CI:** gắn phiên bản analyzer, commit, artifact, source set và các assumptions theo báo cáo.

### Hai loại kiểm chứng cần kết hợp

- **Static sanity check:** xem những handler quan trọng có trong root list và những service chính có reachable không.
- **Dynamic smoke/integration check:** gọi một số route/job/listener trong môi trường thử nghiệm để thấy các path quan trọng thật sự hoạt động, rồi đối chiếu với model.

Test không chứng minh mọi path được bao phủ; nhưng nó có thể phát hiện **một lỗi cấu hình nghiêm trọng** khi framework thực sự gọi handler mà analyzer coi không thể reachable.

## 20. Ví dụ cấu hình phạm vi cho ba mục tiêu

### 20.1. CLI batch application

```text
Artifact: batch.jar
Roots: BatchMain.main(String[])
Input model: command-line args, environment variables
Callbacks: Executor/Runnable if batch uses worker threads
External effects: file, database, network
Goal: NPE, resource leak, argument validation
```

Lỗi thường gặp: chỉ seed `main` nhưng bỏ việc chạy job qua một framework scheduler thay vì CLI trong bản deploy khác.

### 20.2. Spring web service

```text
Artifact: service classes and selected dependencies
Roots: registered HTTP handlers, scheduled jobs, message listeners
Input model: request params/body, headers, broker messages
Framework model: binding, validation, filters, DI, proxies
Dynamic calls: reflection and generated/proxy components
Goal: nullness, taint source-to-sink, resource/contract checks
```

Lỗi thường gặp: nhận diện controller method nhưng không đánh dấu request value là **tainted**, hoặc không biết handler được đăng ký qua route động.

### 20.3. Public Java library

```text
Artifact: library classes/API surface
Roots: exported public API, extension points and SPI callbacks
Input model: callers may supply any value allowed by declared contracts
World assumption: open to unknown client implementations
Goal: API pre/postconditions, nullness, resource safety
```

Lỗi thường gặp: loại toàn bộ method không được gọi từ source thư viện; điều này sẽ làm mất khả năng phát hiện vấn đề cho các client tương lai.

Ba cấu hình trên là **mẫu tư duy**, không phải nội dung file cấu hình hợp lệ cho một công cụ cụ thể. Mỗi engine có syntax riêng để khai báo root, library model hoặc custom source/sink.

## 21. Khi đọc cảnh báo trong IDE, build và CI

Một cảnh báo có thể viết:

```text
Potential null dereference
Location: ReportController.length(String)
Receiver: text
Reachability: unknown from configured main()
Framework route: GET /reports/length (not modeled)
```

Đừng lập tức kết luận “không reachable nên không cần sửa”. Hãy trả lời:

1. `ReportController` có được **đăng ký** ở bản deploy liên quan không?
2. Request có thể cung cấp hoặc bỏ qua `text` theo binding/config không?
3. Có validation/guard nào chạy trước `length()` không?
4. Công cụ có seed HTTP handler và mô hình parameter nullness không?
5. Có integration test cho request thiếu tham số ở route này không?
6. Cảnh báo áp dụng cho **production workload**, thư viện công khai hay một method-local contract?
7. Nếu chưa đủ thông tin, trạng thái nên là **needs verification** thay vì false positive.

**Trong IDE**, một phân tích cục bộ vẫn giúp tìm mẫu nullness ngay cả khi chưa có call graph ứng dụng hoàn chỉnh. **Trong build**, việc phân tích đúng bytecode/dependency giúp call resolution tốt hơn. **Trong CI**, nên kiểm tra thay đổi root/model để tránh việc giảm cảnh báo vì vô tình bỏ sót một nhóm endpoint.

Các công cụ Java như Error Prone, PMD, SpotBugs và SAST engine chuyên sâu có **mức hỗ trợ call graph, framework entrypoint và nguồn dữ liệu khác nhau**. Một số rule không dùng reachability, một số rule liên thủ tục phụ thuộc mạnh vào nó. Khi thiết lập policy, hãy tham chiếu **khả năng thực tế của rule và phiên bản công cụ**, không giả định mọi analyzer đều hoạt động như một bộ kiểm chứng toàn chương trình.

## 22. Những ngộ nhận phổ biến

| Ngộ nhận | Diễn giải chính xác hơn |
| --- | --- |
| “Java chỉ có một điểm vào là `main`.” | CLI thường dùng `main`; framework, test runner, host và client thư viện có thể kích hoạt các method khác. |
| “Không ai gọi method trong source nên method chết.” | Callback, reflection, generated code và client ngoài repository có thể gọi. |
| “Method public chắc chắn sẽ được gọi.” | Public là một điều kiện truy cập, không phải bằng chứng về đường chạy cụ thể. |
| “Có `@GetMapping` thì route chắc chắn mở trên production.” | Phụ thuộc registration, profile, security và artifact deploy. |
| “Có đường trong call graph tức bug sẽ xảy ra.” | Call graph là xấp xỉ lời gọi; cần xét path constraints và contract. |
| “Không có đường trong call graph nghĩa là không thể chạy.” | Chỉ đáng tin với roots/call targets đầy đủ trong phạm vi. |
| “RTA luôn đúng hơn CHA.” | RTA có thể chính xác hơn trong closed world, nhưng dễ thiếu đích do cấp phát động/reflection chưa mô hình. |
| “Mọi method là root sẽ bảo đảm không bỏ sót lỗi.” | Root rộng không bù được sai semantic, thiếu source/sink, mô hình heap hoặc giới hạn tìm kiếm. |
| “Test không chạy method tức production cũng không chạy.” | Coverage test là bằng chứng của tập test, không phải toàn bộ workload. |
| “Route có filter nên mọi cảnh báo bảo mật bên trong đều sai.” | Cần xác định quyền truy cập, đường đi cụ thể và tác động; admin hoặc các tác nhân được phép vẫn có thể gây lỗi. |
| “Thêm root là đủ cho taint analysis.” | Cần cả input model, source, propagation, sink và path semantics. |
| “Cảnh báo giảm sau đổi scope nghĩa code tốt lên.” | Có thể engine đã mất artifact, entrypoints hoặc target trong call graph. |

## 23. Bài tập tự kiểm tra

**Bài 1 — Chọn root cho CLI.** Một ứng dụng có `BatchMain.main` gọi `JobService.run`. Một method `DebugTools.reset` chỉ được định nghĩa nhưng không có caller trong tập artifact. Có thể kết luận `DebugTools.reset` tuyệt đối không thể chạy không? Vì sao?

**Bài 2 — Spring handler.** Một controller có `@PostMapping("/orders")` nhưng source không chứa lời gọi trực tiếp đến method handler. Analyzer chỉ bắt đầu từ `main` và đánh dấu handler unreachable. Hãy nêu hai lý do cần kiểm tra lại kết luận đó.

**Bài 3 — Closed-world vs open-world.** Một utility public trong thư viện có thể ném NPE khi input null, nhưng không có caller nội bộ. Tập root thích hợp khi bảo đảm an toàn của **thư viện** là gì?

**Bài 4 — Callback.** Chương trình gọi `executor.submit(task)`, nhưng tool không mô hình hóa `Runnable.run`. Việc bỏ cạnh gọi này có thể ảnh hưởng những cảnh báo nào? Có thể khẳng định task chắc chắn chạy ngay sau khi submit không?

**Bài 5 — CHA và RTA.** Một interface có ba implementation, nhưng mã ứng dụng chỉ có một `new` tường minh. CHA có thể tạo bao nhiêu target so với RTA? Vì sao dùng RTA có thể không sound nếu DI tạo một implementation khác bằng reflection?

**Bài 6 — Method-local khác application-level.**

```java
static int at(int[] a, int i) {
    return a[i];
}

static int checked(int[] a, int i) {
    if (a == null || i < 0 || i >= a.length) {
        return -1;
    }
    return at(a, i);
}
```

Nếu chỉ có caller `checked` trong ứng dụng closed-world, liệu báo cáo “possible out-of-bounds” trong `at` có nhất thiết là bug reachable? Nếu `at` là public API có client ngoài thì sao?

**Bài 7 — Source và entrypoint.** Một tool đã đưa HTTP controller vào root nhưng không coi `@RequestParam` là dữ liệu không tin cậy. Tại sao vẫn có thể bỏ sót đường SQL injection?

**Bài 8 — Không reachable.** Một method chỉ được gọi qua `ServiceLoader`. Công cụ không đọc service metadata và coi method là dead. Bạn cần xem những thành phần nào trước khi đồng ý xóa code?

**Bài 9 — Phân loại kết luận.** Phân biệt “method thuộc call graph”, “đường đi khả thi theo điều kiện”, “test đã thực thi method” và “lỗi nghiệp vụ đã được xác nhận”.

**Bài 10 — Scope trong CI.** Sau nâng cấp cấu hình analyzer, số cảnh báo giảm mạnh. Đề xuất một checklist ngắn để xác định đây là cải thiện độ chính xác hay do rơi mất root/artifact.

### Gợi ý đáp án

1. Không. Chỉ có thể nói method không reachable từ tập root/cạnh đang mô hình hóa. Client, plugin, reflection hoặc một profile khác có thể gọi nó.
2. Framework có thể **đăng ký và gọi** method từ HTTP dù không có lời gọi trực tiếp; cần kiểm tra route registration, dependency, profile, caller framework và input binding.
3. Nên coi **public/exported API và extension points** là các root tiềm năng theo hợp đồng, không chỉ những caller nội bộ của thư viện.
4. Có thể bỏ sót NPE, resource leak, taint hoặc exception trong `task.run`. Submit không bảo đảm task chạy ngay hoặc hoàn tất trên mọi lần thực thi.
5. CHA có thể bao gồm nhiều implementation hợp lệ theo hierarchy, còn RTA thường lọc theo kiểu thấy được cấp phát. DI/reflection có thể tạo implementation không xuất hiện trong các lệnh `new` tường minh, khiến tập RTA thiếu target.
6. Với caller `checked`, guard loại null và index ngoài biên trước lời gọi; finding method-local không tự là lỗi application-reachable từ caller ấy. Nếu `at` được client thư viện gọi trực tiếp, input sai vẫn là mối quan tâm cần hợp đồng hoặc guard.
7. Root chỉ trả lời **có thể gọi từ đâu**, không tự đánh dấu request value tainted hay theo dõi nó đến sink. Thiếu source model có thể gây false negative dù có call path.
8. Xem service descriptors, module declaration, class loader, provider đăng ký/enable, host client và runtime/test sử dụng plugin trước khi xóa.
9. Call graph chứa **cạnh mô hình**; feasible path cần ràng buộc thỏa được; test execution là bằng chứng động với input cụ thể; confirmed defect cần thêm đối chiếu hợp đồng/thuộc tính an toàn.
10. So artifact/source set, roots, classpath/dependency, framework models, reflection/virtual edges, rule config, ngân sách, phiên bản công cụ, những route mẫu và coverage test. Không kết luận chất lượng tăng chỉ từ tổng cảnh báo giảm.

**Ghi nhớ:** **Điểm vào** là nơi phân tích giả định chương trình có thể bắt đầu nhận quyền điều khiển từ bên ngoài phạm vi; **call graph** giúp suy ra những method có thể được gọi; **path feasibility** và hợp đồng quyết định đường nào thực sự có thể dẫn tới lỗi. Tập root quá hẹp hoặc mô hình callback/reflection thiếu có thể gây **false negative**, còn phạm vi quá rộng và giả định input tự do có thể tăng **false positive**. Khi dùng static analysis Java trong IDE, build và CI, phải công bố **ứng dụng hay thư viện nào, entrypoints nào, môi trường nào và mức bảo đảm nào** trước khi diễn giải một method là reachable, unreachable hoặc an toàn.
