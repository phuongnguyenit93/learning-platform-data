# Kiến thức Java nền tảng cần có trước khi học thay đổi của Java 24

> **Phạm vi học:** `JAVA_VERSION_JAVA24` — chuẩn bị kiến thức để tìm hiểu Stream Gatherers, Class-File API, những thay đổi đối với virtual threads, AOT và mật mã hậu lượng tử trong JDK 24. Các khái niệm và ví dụ dưới đây ưu tiên API chuẩn, cách làm vẫn phù hợp với các JDK mới hơn; những cơ chế phụ thuộc phiên bản sẽ được ghi rõ.

Java 24 (JDK 24, phát hành ngày 18/03/2025) nằm trong chu kỳ phát hành tính năng sáu tháng của Java và **không phải bản LTS**. Học Java 24 nên bắt đầu từ những phần Java đã ổn định ở các phiên bản trước: ngôn ngữ, thư viện chuẩn, cách JVM chạy bytecode, lập trình đồng thời, bảo mật và công cụ biên dịch. Có nền tảng này mới đánh giá được một thay đổi có giải quyết vấn đề thực tế hay chỉ bổ sung cách viết khác.

Trong môi trường hiện tại, không nên mặc định Java 24 là phiên bản để triển khai mới: lựa chọn phiên bản JDK phải xét chính sách hỗ trợ, lịch vá bảo mật, khả năng tương thích của framework và yêu cầu vận hành. Phần lớn kiến thức cốt lõi bên dưới cũng áp dụng khi học các JDK sau Java 24.

## 1. Bản đồ kiến thức tiên quyết

| Nền tảng cần nắm | Tối thiểu cần hiểu và tự làm được | Dùng để tìm hiểu trong Java 24 |
| --- | --- | --- |
| Ngôn ngữ Java hiện đại | Class, interface, generics, lambda, `record`, `sealed`, `switch` và xử lý ngoại lệ | Đọc ví dụ API mới, nhận diện tính năng ngôn ngữ đã chuẩn hóa và tính năng preview |
| Collections và Stream API | `List`/`Map`, `filter`, `map`, `flatMap`, `reduce`, `collect`, thứ tự và trạng thái | Hiểu lý do xuất hiện **Stream Gatherers** (JEP 485) |
| JVM và bytecode | JDK/JVM, `.java` → `.class`, class loading/linking, class path/module path | Hiểu **Class-File API** (JEP 484) và tác động của AOT |
| Luồng và đồng bộ | Platform thread, virtual thread, blocking I/O, `synchronized`, lock, chia sẻ trạng thái | Hiểu **Synchronize Virtual Threads without Pinning** (JEP 491) |
| Hiệu năng Java | JIT, khởi động (startup), làm nóng (warmup), benchmark, class data sharing | Hiểu **Ahead-of-Time Class Loading & Linking** (JEP 483) |
| Mật mã ứng dụng | Khóa công khai/bí mật, chữ ký số, chia sẻ khóa, JCA/JCE, provider | Phân biệt **ML-KEM** (JEP 496) và **ML-DSA** (JEP 497) |
| Công cụ và vòng đời phiên bản | `java`, `javac`, `--release`, Maven/Gradle toolchain, test trên JDK mục tiêu | Nâng cấp có kiểm soát và phân biệt API chuẩn/preview/incubator |

**Đầu ra mong đợi:** sau bài này, người học đọc hiểu được ví dụ Java 21–24, giải thích vấn đề mà năm nhóm thay đổi chính của Java 24 nhắm đến, và biết kiểm tra trạng thái tính năng trước khi sử dụng trong một dự án thực tế.

## 2. Hiểu đường đi từ mã Java đến chương trình chạy

Một chương trình Java thông thường đi qua các bước:

```text
Mã nguồn .java
     │ javac (kiểm tra cú pháp, kiểu, API)
     ▼
Bytecode .class / thư viện .jar
     │ class loading → verification → linking → initialization
     ▼
JVM thực thi (interpreter và JIT khi thích hợp)
     │
     ▼
Ứng dụng chạy trên hệ điều hành
```

- **JDK** gồm compiler, công cụ chẩn đoán, thư viện và runtime để phát triển/chạy Java. **JVM** thực thi bytecode; ứng dụng cũng có thể được đóng gói thành runtime image tùy chỉnh. Không cần giả định luôn tồn tại một bản JRE cài riêng.
- **Biên dịch** chuyển mã nguồn thành bytecode cùng thông tin kiểu, method, constant pool, attributes...; JVM phải nạp, xác minh và liên kết lớp trước khi sử dụng. Vì vậy thông tin trong file `.class` có giá trị đối với compiler, framework, agent và công cụ phân tích.
- **JIT** có thể biên dịch các đoạn mã được chạy nhiều lần thành mã máy trong quá trình thực thi. Nó khác với **AOT class loading/linking**, vốn chuẩn bị một phần công việc nạp và liên kết lớp trước khi ứng dụng chạy; AOT cache không đồng nghĩa với tạo native executable.
- **Class path** thường dùng cho ứng dụng/thư viện truyền thống; **module path** liên quan Java Platform Module System (JPMS), `module-info.java` và các phụ thuộc module. Chỉ cần hiểu hai cơ chế và biết ứng dụng đang sử dụng cơ chế nào trước khi làm việc với bytecode.

Ví dụ file `HelloJava.java` dùng những API đã có trước Java 24:

```java
import java.util.List;

public class HelloJava {
    public static void main(String[] args) {
        List<String> names = List.of("An", "Bình");
        names.stream()
             .map(String::toUpperCase)
             .forEach(System.out::println);
    }
}
```

```bash
java --version
javac --version
javac --release 21 HelloJava.java
java HelloJava
javap -c HelloJava
```

`--release 21` yêu cầu compiler dùng bộ quy tắc ngôn ngữ, định dạng class file và API công khai tương ứng Java 21. Biên dịch được với `--release` **không thay thế** việc chạy kiểm thử thực tế trên JDK đích. `javap -c` giúp quan sát bytecode mà không cần thư viện phân tích ngoài; sau đó mới học cách đọc/biến đổi class file bằng API chuẩn của Java 24.

## 3. Nắm Java hiện đại trước khi học API mới

### 3.1. OOP, interface và generic

Hãy phân biệt *kiểu* (`class`, `interface`, `record`) với *đối tượng*, hiểu tính đóng gói và đa hình; có khả năng đọc `List<Order>`, `Optional<Customer>` hoặc `Function<T, R>`. Generic giúp kiểm tra kiểu ở lúc biên dịch nhưng phần lớn thông tin kiểu generic bị xóa (*type erasure*) khi chạy. Điều này quan trọng khi đọc chữ ký của `Stream`, `Gatherer` và thư viện xử lý class file.

Nên làm chủ `equals`/`hashCode`, tính bất biến của dữ liệu, `null`, ngoại lệ checked/unchecked, `try`-with-resources và vòng đời tài nguyên. `List.of(...)` tạo danh sách không cho phép thêm/xóa phần tử; `Stream.toList()` trả về danh sách không thể sửa cấu trúc. Tuy nhiên, danh sách bất biến không tự làm các đối tượng nằm trong nó trở nên bất biến.

### 3.2. Record, sealed type và pattern matching

`record` đã là tính năng chuẩn từ Java 16; `sealed class`/`sealed interface` từ Java 17; record pattern và pattern matching cho `switch` đã chuẩn từ Java 21. Đây là kiến thức nền, **không phải tính năng mới của Java 24**.

```java
sealed interface PaymentResult permits Success, Failure {}

record Success(String transactionId) implements PaymentResult {}
record Failure(String reason) implements PaymentResult {}

public class PaymentExample {
    static String describe(PaymentResult result) {
        return switch (result) {
            case Success(var id) -> "Thành công: " + id;
            case Failure(var reason) -> "Thất bại: " + reason;
        };
    }

    public static void main(String[] args) {
        System.out.println(describe(new Success("TX-001")));
    }
}
```

Ví dụ trên minh họa `record` chứa dữ liệu, `sealed interface` giới hạn các kiểu triển khai và `switch` xử lý đầy đủ các trường hợp. Một `record` có *shallow immutability*: field không thể gán lại sau khi khởi tạo, nhưng giá trị field có thể tham chiếu tới đối tượng vẫn sửa được. Khi học thêm các đề xuất Java 24 về pattern hoặc constructor, cần đối chiếu trạng thái cụ thể của đề xuất theo từng phiên bản.

## 4. Collections, Stream API và tư duy xử lý dữ liệu

### 4.1. Stream hoạt động thế nào?

`Stream<T>` mô tả một pipeline xử lý các phần tử: **source → thao tác trung gian → thao tác kết thúc**. Các phép như `filter`, `map`, `flatMap`, `sorted` là trung gian; `toList`, `count`, `reduce`, `collect`, `forEach` là kết thúc. Phần lớn thao tác trung gian được đánh giá lười (*lazy*): pipeline chưa chạy cho đến khi có thao tác kết thúc.

Ví dụ:

```java
import java.util.List;

public class StreamBasics {
    record Order(String id, long amount) {}

    public static void main(String[] args) {
        var orders = List.of(
            new Order("A", 90_000),
            new Order("B", 150_000),
            new Order("C", 200_000)
        );

        List<String> ids = orders.stream()
            .filter(order -> order.amount() >= 100_000)
            .map(Order::id)
            .toList();

        System.out.println(ids); // [B, C]
    }
}
```

Những nguyên tắc cần nhớ:

1. Một stream thường chỉ được tiêu thụ một lần; muốn chạy lại thì tạo stream mới từ nguồn.
2. Tránh sửa collection nguồn hoặc biến chia sẻ bên trong các lambda; thao tác có side effect làm pipeline khó kiểm tra và khó song song hóa.
3. Phân biệt `map` (một phần tử thành một kết quả), `flatMap` (một phần tử thành một stream kết quả), `reduce` (gộp về giá trị) và `collect` (tích lũy vào cấu trúc kết quả).
4. `parallelStream()` không bảo đảm tăng tốc: còn phụ thuộc kích thước dữ liệu, chi phí thao tác, thứ tự, trạng thái chia sẻ và overhead. Nó cũng không phải cách thay thế tổng quát cho các tác vụ blocking I/O.

### 4.2. Vì sao Java 24 có Stream Gatherers?

Các thao tác dựng sẵn như `map` và `filter` rất thuận tiện nhưng không trực tiếp mô tả mọi phép biến đổi có trạng thái, ví dụ **gom phần tử thành từng cửa sổ**, **tính tổng lũy tiến** hoặc **biến đổi đồng thời có giới hạn**. JEP 485 đưa `Stream.gather(...)` và `java.util.stream.Gatherers` thành **API chuẩn trong Java 24**.

```java
import java.util.List;
import java.util.stream.Gatherers;

public class GathererExample {
    public static void main(String[] args) {
        List<List<Integer>> batches = List.of(10, 20, 30, 40, 50)
            .stream()
            .gather(Gatherers.windowFixed(2))
            .toList();

        System.out.println(batches); // [[10, 20], [30, 40], [50]]
    }
}
```

Tên class ở ví dụ chỉ mô tả bài minh họa; **`Gatherers` không còn là preview khi dùng JDK 24**. Ví dụ cần JDK 24 trở lên vì API này chưa có trong Java 21. `windowFixed(2)` xuất từng nhóm tối đa hai phần tử; nhóm cuối có thể ngắn hơn. Trước khi tự viết `Gatherer` tùy chỉnh, hãy chắc rằng yêu cầu không giải quyết được bằng một phép `map`, `flatMap`, `reduce` hay collector đơn giản.

## 5. Bytecode và phản chiếu: nền tảng của Class-File API

Java có hai nhóm công cụ phục vụ những mục đích khác nhau:

| Công cụ | Trả lời câu hỏi | Lưu ý |
| --- | --- | --- |
| **Reflection** (`java.lang.reflect`) | Khi chạy, class này có field, method hay annotation nào? | Chủ yếu tương tác với mô hình class đã được nạp; có ràng buộc truy cập/module |
| **`javap`** | Bytecode và cấu trúc của class đã biên dịch ra sao? | Hữu ích để quan sát và học tập, không phải API lập trình để tạo class |
| **Class-File API** (`java.lang.classfile`) | Làm thế nào đọc, sinh hoặc biến đổi cấu trúc `.class`? | API **chuẩn từ JDK 24** theo JEP 484; phù hợp công cụ bytecode, instrumentation, compiler |

Ví dụ, `javac` có thể sinh một lời gọi method, một biểu thức lambda có cơ chế `invokedynamic` hoặc các attribute phục vụ record/pattern. Cấu trúc `.class` không trùng hoàn toàn với mã nguồn ban đầu. Vì thế khi phân tích hoặc biến đổi bytecode phải hiểu type descriptor, method, constant pool, version class file và nguyên tắc JVM xác minh tính hợp lệ.

**Tình huống thực tế:** một công cụ kiểm tra thư viện cần duyệt các class trong JAR để phát hiện tham chiếu API bị cấm; một công cụ build cần tạo/biến đổi class. Reflection không thay cho việc đọc trực tiếp các file `.class` trong những trường hợp này. JDK 24 cung cấp API chuẩn cho tác vụ tương ứng, nhưng việc sửa bytecode vẫn phải được thử nghiệm với class loading, module và hệ thống build mục tiêu.

## 6. Đồng thời: platform thread, virtual thread và khóa

### 6.1. Khái niệm cần phân biệt

- **Platform thread** gắn với luồng hệ điều hành; tạo rất nhiều luồng như vậy tốn tài nguyên.
- **Virtual thread** (tính năng chuẩn từ Java 21, JEP 444) do JVM lập lịch và có thể tạm rời (*unmount*) luồng nền tảng (*carrier*) khi gặp một số thao tác chờ, đặc biệt blocking I/O. Nhờ vậy có thể phục vụ rất nhiều yêu cầu đồng thời theo lối viết tuần tự dễ đọc.
- **Concurrency** là quản lý nhiều công việc chồng lấp; **parallelism** là thực thi nhiều công việc đồng thời trên nhiều đơn vị tính toán. Virtual threads hữu ích nhất khi có nhiều tác vụ chờ I/O; chúng không tự làm tác vụ CPU-bound nhanh hơn.

Ví dụ dùng `Executors.newVirtualThreadPerTaskExecutor()` (có từ Java 21):

```java
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

public class VirtualThreadBasics {
    public static void main(String[] args) throws Exception {
        try (var executor = Executors.newVirtualThreadPerTaskExecutor()) {
            Future<String> task = executor.submit(() -> {
                Thread.sleep(100); // minh họa tác vụ phải chờ
                return "Hoàn tất";
            });
            System.out.println(task.get());
        }
    }
}
```

`Future.get()` đợi kết quả, có thể ném ngoại lệ; khối `try` đóng executor và bảo đảm quản lý vòng đời tác vụ. Trong ứng dụng thực, cần thiết kế timeout, hủy tác vụ, xử lý ngắt luồng (*interruption*) và giới hạn tài nguyên bên ngoài (connection pool, rate limit). Không nên tạo **pool virtual threads** chỉ để giới hạn số lượng; giới hạn hệ thống đích bằng semaphore hoặc cơ chế backpressure khi cần.

### 6.2. Chia sẻ trạng thái và pinning

Mọi luồng đều có rủi ro race condition nếu truy cập dữ liệu chia sẻ mà không đồng bộ. `volatile` giúp việc đọc/ghi biến được quan sát theo quy tắc bộ nhớ Java, nhưng phép tăng `counter++` vẫn không trở thành thao tác nguyên tử; cân nhắc `AtomicInteger`, lock hoặc cấu trúc concurrent phù hợp.

Trước JDK 24, một virtual thread có thể bị **pinning** khi bị blocking bên trong `synchronized`, khiến carrier không phục vụ được virtual thread khác trong thời gian đó. **JEP 491 (JDK 24)** thay đổi cách virtual threads đồng bộ với monitor để bỏ phần lớn trường hợp pinning này. Từ JDK 24, không nên lặp lại nguyên xi lời khuyên cũ rằng cứ gặp `synchronized` thì phải đổi sang `ReentrantLock` để tránh pinning: hãy đo đạc và đọc tài liệu đúng JDK. Một số pinning vẫn có thể xảy ra, chẳng hạn khi gọi native/foreign code. `synchronized` vẫn cần dùng đúng quy tắc an toàn dữ liệu; JEP 491 không tự sửa race condition, deadlock hoặc việc giữ khóa quá lâu.

## 7. Hiệu năng: startup, warmup và AOT

Ba phép đo thường bị nhầm lẫn:

| Đại lượng | Ý nghĩa | Ví dụ nên đo |
| --- | --- | --- |
| **Startup** | Từ lúc khởi động process đến khi sẵn sàng phục vụ | Thời gian ứng dụng mở cổng/đạt readiness |
| **Warmup** | Giai đoạn hiệu năng chưa ổn định do nạp lớp, JIT, cache... | Độ trễ các request đầu so với sau khi chạy ổn định |
| **Steady-state throughput/latency** | Khả năng xử lý khi đã chạy ổn định | Request/giây, p95/p99, CPU và bộ nhớ |

**JEP 483** trong JDK 24 giới thiệu **Ahead-of-Time Class Loading & Linking**: thu thập thông tin từ một lần chạy huấn luyện, tạo AOT cache và sử dụng cache ở lần chạy tiếp theo để giảm một phần chi phí startup. Có thể hình dung luồng công việc như sau:

```text
Chạy huấn luyện với workload đại diện
                 ↓
          Ghi cấu hình AOT
                 ↓
          Xây dựng AOT cache
                 ↓
     Chạy ứng dụng với AOT cache
                 ↓
Đo lại startup, warmup, CPU, bộ nhớ
```

Cache gắn với **phiên bản JDK, hệ điều hành/kiến trúc và cấu hình ứng dụng**; không thể giả định một cache sử dụng cho mọi nơi triển khai. Quy trình và các cờ JVM được bổ sung hoặc thay đổi ở những JDK sau Java 24, vì vậy trước khi thao tác hãy mở tài liệu `java` của **chính phiên bản JDK đang chạy**. Không áp dụng máy móc hướng dẫn cờ AOT của JDK 24 cho JDK mới hơn. Cũng cần phân biệt với GraalVM Native Image, vốn có mô hình biên dịch/đóng gói và đánh đổi khác.

**Cách đánh giá phù hợp:** đặt một baseline chạy không có AOT cache, chạy cùng workload và tài nguyên với bản có cache, lặp lại nhiều lần, thu thập độ trễ khởi động và mức tiêu thụ tài nguyên. Nếu ứng dụng chạy lâu và startup không quan trọng, lợi ích AOT có thể không lớn bằng các tối ưu thực sự khác.

## 8. Mật mã cơ bản trước khi tìm hiểu hậu lượng tử

Trong bảo mật ứng dụng, cần phân biệt đúng chức năng:

| Khái niệm | Công dụng chính | Ví dụ liên quan |
| --- | --- | --- |
| **Mã hóa đối xứng** | Mã hóa/giải mã dữ liệu bằng khóa bí mật chung | AES-GCM |
| **Trao đổi/thiết lập khóa** | Hai phía thiết lập vật liệu khóa bí mật qua kênh không an toàn | KEM; trong JDK 24 có ML-KEM |
| **Chữ ký số** | Chứng minh dữ liệu được ký bằng khóa bí mật tương ứng, phát hiện sửa đổi | Signature; trong JDK 24 có ML-DSA |
| **Hàm băm/KDF** | Tạo digest hoặc dẫn xuất khóa cho một mục tiêu cụ thể | SHA-256; các cơ chế KDF phù hợp giao thức |

Java sử dụng kiến trúc **JCA/JCE** với những API như `KeyPairGenerator`, `KeyFactory`, `Signature`, `Cipher` và `javax.crypto.KEM`; triển khai thuật toán do **security provider** cung cấp. API, thuật toán, provider và giao thức (chẳng hạn TLS) là các tầng khác nhau: việc JDK hỗ trợ một thuật toán không tự động chứng minh giao thức, chứng chỉ và toàn bộ hệ thống đã chuyển đổi an toàn sang hậu lượng tử.

Từ **JDK 24**, JEP 496 bổ sung triển khai chuẩn **ML-KEM** (FIPS 203) để đóng gói vật liệu khóa; JEP 497 bổ sung **ML-DSA** (FIPS 204) để tạo/xác minh chữ ký số. Hai mục đích này **không thể dùng thay cho nhau**. Khi xây dựng hệ thống thực, cần chọn tham số, vòng đời khóa, provider, khả năng tương tác và chính sách mã hóa theo chuẩn bảo mật đang áp dụng; không tự thiết kế giao thức mật mã từ các primitive riêng lẻ.

Đây là kiến thức vẫn còn cần thiết khi JDK bổ sung cơ chế bảo mật hậu lượng tử ở các phiên bản tiếp theo. Đặc biệt, **có ML-KEM/ML-DSA trong provider không đồng nghĩa kết nối TLS đã tự động chuyển sang PQC**; phải kiểm tra chính sách và triển khai TLS theo phiên bản JDK thực tế.

## 9. Phân biệt tính năng chuẩn, preview, incubator và experimental

Đừng đánh đồng một JEP được liệt kê trong release notes với một API có thể dùng lâu dài theo cùng một cách. **Trạng thái gắn với phiên bản JDK**, có thể thay đổi ở bản sau.

| Trạng thái tại **JDK 24** | Ý nghĩa khi quyết định sử dụng | Ví dụ |
| --- | --- | --- |
| **Final / Standard** | Đã tích hợp thành tính năng/API chuẩn của release; vẫn phải xét API level và chính sách hỗ trợ | Stream Gatherers (485), Class-File API (484), cải tiến virtual threads (491), AOT class loading/linking (483), ML-KEM (496), ML-DSA (497) |
| **Preview** | Được đưa ra để thử nghiệm và thu thập phản hồi; có thể sửa giao diện hoặc ngữ nghĩa ở bản sau | Scoped Values (487), Structured Concurrency (499), Key Derivation Function API (478) trong JDK 24 |
| **Incubator** | API thử nghiệm đặt trong module incubator, yêu cầu cấu hình/module tương ứng; không coi là cam kết API ổn định | Vector API (489) trong JDK 24 |
| **Experimental** | Cơ chế JVM thử nghiệm, thường cần bật cờ riêng và cần đánh giá rủi ro vận hành | Compact Object Headers (450) tại JDK 24 |

**Ví dụ bật preview với đúng JDK 24** (chỉ dành cho mã thực sự sử dụng preview của bản 24):

```bash
javac --enable-preview --release 24 Feature24.java
java --enable-preview Feature24
```

Trong ví dụ, hai lệnh phải dùng **JDK 24**. Khi tính năng đã trở thành chuẩn ở một JDK khác, cú pháp và nhu cầu bật preview có thể thay đổi. Không cần `--enable-preview` cho `Gatherers` hay `java.lang.classfile` trên JDK 24. Với API incubator, thường cần thêm module tương ứng và phải đối chiếu tài liệu đúng phiên bản; không sử dụng `--enable-preview` như một cách bật tất cả API incubator.

## 10. Công cụ, cách nâng cấp và thực hành kiểm chứng

### 10.1. Những công cụ nên biết

| Công cụ | Khi nào dùng |
| --- | --- |
| `java --version`, `javac --version` | Xác nhận JDK chạy và JDK biên dịch, đặc biệt trong IDE/CI/container |
| `javac --release <n>` | Chỉ định API và bytecode mục tiêu khi biên dịch bằng một JDK hỗ trợ `n` |
| `javap -c -p <ClassName>` | Xem bytecode và method của class đã biên dịch |
| `jdeps` | Xem phụ thuộc ở mức package/module, phát hiện phụ thuộc API JDK nội bộ |
| `jlink`, `jpackage` | Tạo runtime image hoặc gói ứng dụng khi phù hợp quy trình phân phối |
| Java Flight Recorder (JFR), `jcmd`, logs của JVM | Chẩn đoán hiệu năng và hành vi runtime bằng dữ liệu đo thực tế |

Trong Maven hoặc Gradle, cần thống nhất **JDK dùng để chạy công cụ build**, **mức `--release`/toolchain để biên dịch** và **JDK dùng trong runtime/CI**. Kiểm tra phiên bản hỗ trợ của framework, dependency, test runner, plugin build trước khi nâng cấp. Một thư viện biên dịch với Java 24 có thể không chạy trên runtime cũ hơn nếu class file hoặc API không tương thích.

### 10.2. Bài thực hành nhỏ

1. **Java nền tảng:** tạo `record Order` và pipeline `filter` → `map` → `toList`; giải thích pipeline chạy lúc nào, kết quả có thể sửa được hay không.
2. **Stream Gatherers:** chạy `Gatherers.windowFixed(2)` với năm phần tử trên JDK 24 trở lên, đối chiếu nhóm cuối; thử giải thích vì sao `map` một-một không trực tiếp biểu diễn thao tác nhóm này.
3. **Bytecode:** biên dịch ví dụ có `record` và chạy `javap -c -p`; mô tả điểm khác giữa mã nguồn và `.class`; giải thích khi nào cần Class-File API thay vì reflection.
4. **Virtual threads:** chạy tác vụ `Thread.sleep` bằng virtual-thread executor; so sánh tác vụ I/O-bound và CPU-bound; giải thích vì sao thay đổi về pinning của JDK 24 không làm khóa trở nên không cần thiết.
5. **AOT và bảo mật:** phác thảo phương pháp đo startup bằng/không bằng AOT cache; phân loại một yêu cầu “thiết lập khóa an toàn hậu lượng tử” và một yêu cầu “ký chứng từ số” tương ứng với ML-KEM hay ML-DSA.

### 10.3. Tự kiểm tra trước khi chuyển bài

Hãy tự trả lời được các câu hỏi sau mà không dựa vào tên JEP:

- Java 21 đã có những phần nào trong ví dụ và những API nào bắt đầu từ Java 24?
- `Stream.gather(...)` bổ sung khả năng nào so với `map` và `filter`?
- Reflection và Class-File API khác nhau ở đối tượng dữ liệu và mục đích sử dụng ra sao?
- Tại sao virtual threads giảm chi phí chờ I/O nhưng không tự gia tăng năng lực CPU? Pinning sau JDK 24 còn có thể xuất hiện khi nào?
- AOT class loading/linking và JIT khác nhau như thế nào; vì sao cache cần gắn với môi trường chạy?
- ML-KEM dùng để làm gì, ML-DSA dùng để làm gì; tại sao hỗ trợ thuật toán không đảm bảo TLS đã an toàn hậu lượng tử?
- Khi gặp một blog cũ ghi “preview” hoặc “phải tránh `synchronized`”, cần kiểm tra thông tin theo JDK nào trước khi áp dụng?

## 11. Tài liệu chính thức để tra cứu và xác minh phiên bản

Các nguồn sau mô tả **trạng thái tại JDK 24** và API liên quan; khi triển khai trên một JDK mới hơn, cần mở thêm API documentation, release notes và migration guide của chính JDK đó:

- [OpenJDK — dự án JDK 24 và danh sách JEP](https://openjdk.org/projects/jdk/24/)
- [Oracle — Significant Changes in JDK 24](https://docs.oracle.com/en/java/javase/24/migrate/significant-changes-jdk-24.html)
- [Oracle — Preview Features and how to enable them](https://docs.oracle.com/en/java/javase/24/language/preview-language-and-vm-features.html)
- [JEP 485 — Stream Gatherers](https://openjdk.org/jeps/485) và [API `Gatherers` của JDK 24](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/stream/Gatherers.html)
- [JEP 484 — Class-File API](https://openjdk.org/jeps/484)
- [JEP 444 — Virtual Threads](https://openjdk.org/jeps/444), [JEP 491 — Synchronize Virtual Threads without Pinning](https://openjdk.org/jeps/491)
- [JEP 483 — Ahead-of-Time Class Loading & Linking](https://openjdk.org/jeps/483)
- [JEP 496 — ML-KEM](https://openjdk.org/jeps/496), [JEP 497 — ML-DSA](https://openjdk.org/jeps/497)

Nắm được những nền tảng này, người học có thể tiếp cận thay đổi của Java 24 theo ba câu hỏi nhất quán: **vấn đề trước đó là gì, cơ chế/API mới giải quyết như thế nào, và ràng buộc phiên bản nào quyết định khả năng áp dụng trong hệ thống hiện tại?**
