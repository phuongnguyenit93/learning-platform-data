# Thay API preview cũ bằng hợp đồng API hiện hành đã chọn

Khi nâng cấp Java, không thể chỉ đổi JDK rồi kỳ vọng mã dùng preview hoặc incubator API sẽ tiếp tục biên dịch và chạy. Preview API có thể đổi chữ ký, ngữ nghĩa hoặc bị rút; incubator API được cung cấp qua module riêng và cũng có thể thay đổi hoặc bị loại bỏ. Cách migration an toàn là xác định vòng đời của từng JEP, chọn API final phù hợp với JDK đích, chuyển đổi ngữ nghĩa, cập nhật module/dependency và kiểm tra lại trên chính runtime sẽ triển khai.

Phạm vi bài này là quy trình nâng cấp các hướng cải tiến quanh Java 23 còn có giá trị trên JDK 27. Một số API đã final ở JDK mới hơn Java 23; một số vẫn đang preview/incubator trên JDK 27; một số đã bị rút. Trạng thái được xác định theo tài liệu JDK 27, không suy luận từ tên JEP hoặc từ việc một JEP đã được tích hợp vào một bản JDK.

## 1. Phân biệt vòng đời JEP và trạng thái API

JEP (JDK Enhancement Proposal) mô tả một thay đổi được đề xuất cho JDK. JEP giúp theo dõi thiết kế, mục tiêu và lịch sử, nhưng chỉ đọc tiêu đề hoặc trạng thái của JEP chưa đủ để kết luận API có ổn định hay không. Cần kiểm tra cả release notes và API specification của JDK mục tiêu.

| Trạng thái | Ý nghĩa khi migration | Cách quyết định |
| --- | --- | --- |
| **Final / permanent** | Được đưa vào Java SE hoặc JDK API ổn định; API có thể tiếp tục được mở rộng nhưng không còn là preview/incubator | Dùng hợp đồng của release final; biên dịch theo baseline đích và bỏ cờ preview nếu không còn preview khác |
| **Preview** | Được triển khai đầy đủ trong một release để lấy phản hồi, nhưng có thể thay đổi hoặc bị rút | Chỉ dùng khi chấp nhận rủi ro; cần `--enable-preview` khi biên dịch và chạy đúng release đó |
| **Incubator** | API thử nghiệm thường được đặt trong module `jdk.incubator.*`; có thể thay đổi hoặc bị loại bỏ | Cần thêm module khi biên dịch/chạy; giữ API sau một ranh giới nội bộ và chuẩn bị phương án thay thế |
| **Withdrawn** | Đề xuất đã bị rút, không được phát hành như tính năng của release dự kiến | Xóa cách dùng preview đó và thiết kế lại bằng API ổn định hoặc thư viện phù hợp |
| **Deprecated / for removal** | API vẫn tồn tại nhưng được khuyến nghị ngừng dùng hoặc dự kiến loại bỏ | Chuyển sang API thay thế được tài liệu chỉ định; không nhầm trạng thái này với preview |

Một JEP có thể được giao vào một JDK nhưng tính năng vẫn là preview. Ví dụ Structured Concurrency trong JDK 27 là preview lần thứ bảy; việc JEP 533 có trong JDK 27 không biến API đó thành final. Tương tự, Vector API trong JDK 27 vẫn là incubator lần thứ mười hai.

## 2. Xác định đúng trạng thái trên JDK 27

Trước khi sửa mã, lập bảng kiểm kê cho từng API đang dùng. Những ví dụ sau là các mốc quan trọng của nhóm tính năng được giới thiệu hoặc phát triển quanh Java 23:

| Tính năng | Lịch sử liên quan | Trạng thái trên JDK 27 | Hướng migration |
| --- | --- | --- | --- |
| Class-File API | Preview JDK 22 (JEP 457), preview lần hai JDK 23 (JEP 466), final JDK 24 (JEP 484) | Final, package `java.lang.classfile`, `Since: 24` | Chuyển sang API final; bỏ `--enable-preview` nếu không còn preview khác |
| Stream Gatherers | Preview JDK 22 (JEP 461), preview lần hai JDK 23 (JEP 473), final JDK 24 (JEP 485) | Final, `java.util.stream.Gatherer` và `Gatherers`, `Since: 24` | Chuyển sang API final; bỏ preview flag nếu không còn preview khác |
| Scoped Values | Trải qua các vòng preview trước Java 25; final Java 25 (JEP 506) | Final, `java.lang.ScopedValue`, `Since: 25` | Dùng API final; đánh giá lại ngữ nghĩa trước khi thay `ThreadLocal` |
| Foreign Function & Memory API | Các vòng incubator/preview trước Java 22; final Java 22 (JEP 454) | Final, `java.lang.foreign`, `Since: 22` | Dùng `Arena`, `MemorySegment`, `Linker`; vẫn cấp native access cho restricted methods |
| Structured Concurrency | Preview nhiều lần; JDK 27 là preview lần thứ bảy (JEP 533) | Vẫn là preview API | Giữ `--enable-preview` trên đúng JDK 27 hoặc dùng `ExecutorService`/`CompletableFuture` ổn định |
| Vector API | Incubator qua nhiều release; JDK 27 là incubator lần thứ mười hai (JEP 537) | Vẫn là incubator module `jdk.incubator.vector` | Giữ module flag và cô lập dependency, hoặc dùng scalar Java/giải pháp khác |
| Primitive Types in Patterns | JDK 27 là preview lần thứ năm (JEP 532) | Vẫn là preview language feature | Chỉ dùng với preview flags của JDK 27; nếu cần mã ổn định, viết kiểm tra wrapper/unboxing tường minh |
| Lazy Constants | JDK 27 là preview lần thứ ba (JEP 531) | Vẫn là preview API | Dùng `static final` hoặc initialization-on-demand holder nếu ngữ nghĩa phù hợp |
| String Templates | Preview JDK 21 (JEP 430), preview lần hai JDK 22 (JEP 459); dự kiến preview lần ba JDK 23 nhưng đã bị rút | Không được đưa vào JDK 23; không có API String Template final trên JDK 27 | Dùng concatenation/formatting cho văn bản; dùng API tham số hóa như `PreparedStatement` cho SQL |

Các mốc `Since:` trong JDK 27 API specification là bằng chứng hữu ích cho API final. Với preview, xem trang preview features và release notes của đúng JDK; với incubator, xem module summary và nhãn `Incubating Feature`. Không lấy trạng thái của một bản ad-hoc build hoặc một JDK khác làm trạng thái phát hành GA.

## 3. Quy trình migration có thể lặp lại

Thực hiện theo thứ tự sau cho từng nhóm API. Không sửa cờ build trước khi xác định code nào thực sự phụ thuộc vào cờ đó.

### Bước 1: Chốt JDK đích và baseline hỗ trợ

Ghi rõ JDK dùng để build, JDK dùng để test và phiên bản runtime thấp nhất mà sản phẩm phải hỗ trợ. API final ở JDK 24 vẫn không thể dùng nếu sản phẩm phải chạy trên JDK 21. Nếu cần hỗ trợ nhiều runtime, chọn API có mặt trong baseline thấp nhất hoặc tách implementation theo runtime.

Kiểm tra toolchain đang dùng:

```bash
java -version
javac -version
mvn -version
```

Với Gradle, kiểm tra cả Gradle JVM và Java toolchain. Build tool, compiler, test worker và tiến trình chạy ứng dụng có thể đang dùng các JDK khác nhau.

### Bước 2: Tìm toàn bộ nơi phụ thuộc vào preview/incubator

Tìm trong source, module descriptor, cấu hình build, script chạy, container image và pipeline triển khai. Ví dụ các lệnh tìm kiếm trong repository:

```bash
rg -n --glob "*.java" "StructuredTaskScope|ScopedValue|Gatherer|ClassFile|java\.lang\.foreign|jdk\.incubator\.vector|StringTemplate|LazyConstant" .
rg -n "enable-preview|add-modules|enable-native-access|jdk\.incubator|preview" -g "pom.xml" -g "build.gradle" -g "build.gradle.kts" -g "module-info.java" -g "Dockerfile" -g "*.sh" -g "*.ps1" .
```

Tìm cả dependency và module descriptor. Một thư viện có thể dùng preview/incubator API dù source của ứng dụng không import trực tiếp. Dùng dependency tree của Maven/Gradle và `jdeps` để tìm phụ thuộc trong JAR:

```bash
jdeps --jdk-internals --multi-release 27 application.jar
jdeps --print-module-deps --multi-release 27 application.jar
```

`jdeps` là phân tích tĩnh; nó không phát hiện đầy đủ mọi đường gọi reflection, cấu hình hoặc tên class được tạo động. Kết hợp kết quả với tìm kiếm source, dependency tree và kiểm thử runtime.

### Bước 3: Xác nhận lifecycle bằng tài liệu chính thức

Với mỗi API được tìm thấy:

1. Tìm JEP gốc và các JEP preview/incubator tiếp theo.
2. Mở JDK 27 Release Notes và mục Language/Library Updates để biết tính năng có trong release hay không.
3. Mở API specification JDK 27; kiểm tra package, module, nhãn `PREVIEW`/`Incubating Feature` và thẻ `Since:`.
4. Với tính năng đã bị rút, kiểm tra ghi chú của release rút tính năng; không tiếp tục dùng class file preview cũ chỉ vì một JDK trước đó từng biên dịch được.
5. Ghi lại trạng thái của **JDK đích**, không chỉ trạng thái của JDK nơi code ban đầu được viết.

### Bước 4: Chọn một trong ba hướng

- **Dùng API final:** thay import, chữ ký, kiểu dữ liệu và xử lý lỗi theo API final; sau đó bỏ preview flag nếu không còn preview khác.
- **Giữ API đang preview/incubator:** chỉ giữ khi có lý do rõ ràng và chấp nhận nâng cấp theo từng release. Cô lập API trong module/package nội bộ, không để kiểu preview/incubator lọt vào public API hoặc serialized contract dài hạn.
- **Thay bằng API ổn định khác:** viết lại hành vi bằng API Java SE đã final hoặc thư viện có chính sách tương thích phù hợp. Không giả định có một thay thế một-một cho mọi tính năng.

### Bước 5: Chuyển đổi ngữ nghĩa, không chỉ đổi tên class

Đọc kỹ hợp đồng API mới. Kiểm tra kiểu trả về, exception, cancellation, ownership/lifetime, thread-safety, thứ tự xử lý, khả năng chạy song song và các giới hạn mới. Thêm test cho hành vi cũ trước khi thay code; sau migration, dùng cùng test để xác nhận hành vi mới đáp ứng yêu cầu.

### Bước 6: Cập nhật module flags và dependency

Phân biệt ba cờ thường bị nhầm:

| Cờ | Dùng cho | Khi nào bỏ |
| --- | --- | --- |
| `--enable-preview` | Preview feature của đúng release | Chỉ bỏ khi toàn bộ source và dependency không còn dùng preview API/language feature |
| `--add-modules jdk.incubator.*` | Module incubator không được resolve mặc định | Bỏ khi không còn tham chiếu tới module đó; nếu giữ API incubator, giữ cờ cả compile và runtime |
| `--enable-native-access=...` | Cho phép module gọi restricted native methods, ví dụ một số thao tác FFM | Chỉ bỏ khi module không còn thực hiện native access cần cấp quyền |

Stable API trong `java.base`, như `java.lang.classfile`, `java.lang.foreign`, `java.lang.ScopedValue` và `java.util.stream.Gatherer`, không cần `--add-modules` hay `requires java.base`; mọi named module đều đọc `java.base` mặc định. Tuy nhiên, FFM vẫn có thể cần `--enable-native-access` vì native access là một điều kiện riêng.

### Bước 7: Build, kiểm thử và xác minh trên runtime đích

Biên dịch bằng `--release` đúng baseline để compiler không vô tình cho phép API mới hơn runtime. Chạy test bằng đúng JDK đích, sau đó kiểm tra JAR, module graph, log cảnh báo và class file preview. Với preview, compiler và runtime phải cùng release; không chỉ bật cờ ở một phía.

## 4. Migration các API đã trở thành final

### 4.1 Class-File API: preview JDK 23 sang final JDK 24+

Class-File API được preview trong JDK 22 và JDK 23; JEP 484 hoàn tất API trong JDK 24. Trên JDK 27, package `java.lang.classfile` thuộc `java.base` và có `Since: 24`.

Nếu dự án đang dùng preview Class-File API của JDK 23:

- Cập nhật code theo chữ ký final của JDK 24+; không giữ source hoặc class file được biên dịch từ preview cũ.
- Bỏ `--enable-preview` nếu không còn preview feature khác.
- Bỏ các dependency ASM/Byte Buddy hoặc công cụ khác chỉ khi dự án đã chuyển hết các use case tương ứng và không còn module khác cần chúng.
- Không thêm `requires java.lang.classfile`; package thuộc module `java.base`.

Ví dụ đọc class file bằng API final:

```java
import java.io.IOException;
import java.lang.classfile.ClassFile;
import java.lang.classfile.ClassModel;
import java.nio.file.Path;

public class InspectClass {
    public static void main(String[] args) throws IOException {
        ClassModel model = ClassFile.of().parse(Path.of(args[0]));
        System.out.println(model.thisClass().asInternalName());
        model.methods().forEach(method ->
                System.out.println(method.methodName().stringValue()));
    }
}
```

API final vẫn có các điều kiện kỹ thuật riêng: model được inflate lazy, vì vậy lỗi class file sai định dạng có thể chỉ xuất hiện khi gọi accessor; model có thể không thread-safe do lazy parsing. Migration không có nghĩa là có thể bỏ qua việc kiểm tra file đầu vào.

### 4.2 Stream Gatherers: preview JDK 23 sang final JDK 24+

Stream Gatherers được preview trong JDK 22 và preview lần hai trong JDK 23; JEP 485 hoàn tất API trong JDK 24. Trên JDK 27, `Gatherer` và `Gatherers` là API final trong `java.util.stream`.

Ví dụ dùng `windowFixed`:

```java
import java.util.List;
import java.util.stream.Gatherers;

List<List<Integer>> batches = List.of(1, 2, 3, 4, 5, 6, 7)
        .stream()
        .gather(Gatherers.windowFixed(3))
        .toList();

// [[1, 2, 3], [4, 5, 6], [7]]
```

Khi chuyển từ preview, kiểm tra lại các thay đổi chữ ký và generic type của custom gatherer. Với gatherer song song, cần kiểm tra `combiner` có thực sự kết hợp được state của các partition; nếu không, chỉ dùng sequential gatherer. Không đổi một pipeline đang phụ thuộc thứ tự hoặc side effect sang parallel chỉ vì Gatherer có hỗ trợ combiner.

API final nằm trong `java.base`; không cần preview flag hoặc module flag.

### 4.3 Scoped Values: preview sang final Java 25+

Scoped Values trải qua nhiều vòng preview trước khi JEP 506 hoàn tất API trong Java 25. Trên JDK 27, `java.lang.ScopedValue` là API final và có `Since: 25`.

Ví dụ truyền request context qua call stack:

```java
import java.lang.ScopedValue;

final class RequestContext {
    static final ScopedValue<String> REQUEST_ID = ScopedValue.newInstance();

    static void handle(String requestId) {
        ScopedValue.where(REQUEST_ID, requestId).run(() -> service());
    }

    static void service() {
        System.out.println("request=" + REQUEST_ID.get());
    }
}
```

Khi chuyển từ preview, dùng đúng API final và bỏ `--enable-preview` nếu không còn preview khác. Không thay mọi `ThreadLocal` bằng `ScopedValue` một cách máy móc:

- `ScopedValue` phù hợp cho truyền dữ liệu một chiều, bất biến trong một dynamic scope.
- `ThreadLocal` vẫn có trường hợp dùng hợp lý khi cần mutable state gắn với thread hoặc API hiện có yêu cầu nó.
- Binding của `ScopedValue` kết thúc khi scope thực thi kết thúc, kể cả khi có exception; không có thao tác `remove()` như `ThreadLocal`.
- Khi chia sẻ giá trị sang thread con, giá trị nên immutable hoặc phải đồng bộ mọi truy cập.

`ScopedValue` final không làm Structured Concurrency final theo. Trên JDK 27, Scoped Values đã final nhưng `StructuredTaskScope` vẫn là preview; hai API có lifecycle riêng.

### 4.4 Foreign Function & Memory API: final từ Java 22, nhưng native access vẫn cần cấp quyền

JEP 454 hoàn tất Foreign Function & Memory API trong Java 22. Trên JDK 27, package `java.lang.foreign` thuộc `java.base`; các API chính gồm `Arena`, `MemorySegment`, `MemoryLayout`, `FunctionDescriptor`, `Linker` và `SymbolLookup`.

Ví dụ cấp phát native memory có lifetime rõ ràng:

```java
import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;

public class NativeMemoryExample {
    public static void main(String[] args) {
        try (Arena arena = Arena.ofConfined()) {
            MemorySegment segment = arena.allocate(10 * ValueLayout.JAVA_INT.byteSize());

            for (int i = 0; i < 10; i++) {
                segment.setAtIndex(ValueLayout.JAVA_INT, i, i);
            }

            System.out.println(segment.getAtIndex(ValueLayout.JAVA_INT, 9));
        } // Arena đóng và vùng native memory được giải phóng.
    }
}
```

Nếu gọi native function hoặc load native library, các restricted methods có thể yêu cầu native access. Ví dụ gọi `strlen` trên Linux/x64:

```java
import java.lang.foreign.Arena;
import java.lang.foreign.FunctionDescriptor;
import java.lang.foreign.Linker;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.SymbolLookup;
import java.lang.foreign.ValueLayout;
import java.lang.invoke.MethodHandle;

public class NativeCallExample {
    public static void main(String[] args) throws Throwable {
        Linker linker = Linker.nativeLinker();
        SymbolLookup libc = linker.defaultLookup();
        MethodHandle strlen = linker.downcallHandle(
                libc.findOrThrow("strlen"),
                FunctionDescriptor.of(
                        ValueLayout.JAVA_LONG,
                        ValueLayout.ADDRESS));

        try (Arena arena = Arena.ofConfined()) {
            MemorySegment text = arena.allocateFrom("Hello");
            long length = (long) strlen.invokeExact(text);
            System.out.println(length);
        }
    }
}
```

Ví dụ dùng `JAVA_LONG` cho `size_t` trên Linux/x64; khi viết code đa nền tảng, lấy canonical layout của ABI từ `linker.canonicalLayouts()` thay vì giả định kích thước C type giống nhau trên mọi hệ điều hành.

Chạy mã trên classpath cần cấp native access cho unnamed module:

```bash
java --enable-native-access=ALL-UNNAMED NativeCallExample
```

Với named module, dùng tên module thực tế, ví dụ `--enable-native-access=com.example.app`. Đây không phải preview flag và **không được xóa chỉ vì FFM đã final**. Các restricted methods có thể ném `IllegalCallerException` nếu module gọi chúng chưa được cấp native access. FFM là API ổn định nhưng việc gọi native vẫn không an toàn nếu mô tả ABI sai hoặc quản lý lifetime của memory segment không đúng; có thể gây crash hoặc memory corruption.

## 5. API vẫn preview/incubator trên JDK 27

Không phải mọi tính năng mới đều đã có bản final. Nếu target là JDK 27, hãy quyết định rõ giữ preview/incubator trong một vùng thử nghiệm hay chuyển sang cách triển khai ổn định.

### 5.1 Structured Concurrency: JDK 27 vẫn là preview lần thứ bảy

JEP 533 đưa Structured Concurrency vào JDK 27 ở trạng thái preview lần thứ bảy. API `StructuredTaskScope` vẫn được đánh dấu preview trong JDK 27 API preview list. Không coi nó là stable chỉ vì đã trải qua nhiều vòng preview.

Nếu cần thử nghiệm API JDK 27, phải dùng compiler và runtime JDK 27:

```bash
javac --enable-preview --release 27 -d out src/App.java
java --enable-preview -cp out App
```

Nếu ứng dụng cần một hợp đồng ổn định, có thể dùng `ExecutorService` và `Future`. Đây không phải thay thế một-một: ứng dụng phải tự quản lý cancellation, gom kết quả, timeout và exception propagation.

```java
import java.util.List;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

record User(String id) { }
record Order(String id) { }
record Dashboard(User user, List<Order> orders) { }

static Dashboard loadDashboard(String id)
        throws InterruptedException, ExecutionException {
    try (ExecutorService executor = Executors.newVirtualThreadPerTaskExecutor()) {
        Future<User> user = executor.submit(() -> findUser(id));
        Future<List<Order>> orders = executor.submit(() -> findOrders(id));

        try {
            return new Dashboard(user.get(), orders.get());
        } catch (InterruptedException | ExecutionException failure) {
            user.cancel(true);
            orders.cancel(true);
            throw failure;
        }
    }
}
```

`newVirtualThreadPerTaskExecutor()` là API final từ Java 21. `ExecutorService` đóng bằng try-with-resources; khi một task thất bại, ví dụ chủ động cancel các task còn lại. Task phải phản hồi interruption để dừng kịp thời. Nếu ứng dụng cần chính sách fail-fast, timeout và join semantics giống Structured Concurrency, hãy viết test riêng cho từng trường hợp; không giả định executor tự cung cấp cùng hợp đồng.

### 5.2 Vector API: incubator module, không phải preview

Trong JDK 27, Vector API tiếp tục là incubator lần thứ mười hai theo JEP 537 và nằm trong module `jdk.incubator.vector`. Module summary ghi rõ đây là incubating feature có thể bị loại khỏi một release tương lai.

Nếu tiếp tục thử nghiệm Vector API, thêm module ở cả compile và runtime:

```bash
javac --add-modules jdk.incubator.vector -d out src/VectorKernel.java
java --add-modules jdk.incubator.vector -cp out VectorKernel
```

Với named module, khai báo:

```java
module com.example.vectorapp {
    requires jdk.incubator.vector;
}
```

Không cần `--enable-preview` chỉ vì dùng Vector API; incubator module và preview feature là hai trạng thái khác nhau. Nếu cần API ổn định dài hạn, hiện không có Vector API final tương đương trong Java SE 27. Có thể dùng vòng lặp scalar Java để JIT tự tối ưu, hoặc chọn thư viện/native implementation có cam kết tương thích phù hợp. Nếu giữ Vector API, chỉ để các kiểu `jdk.incubator.vector` bên trong implementation và không đưa chúng ra public API.

### 5.3 Primitive Types in Patterns: JDK 27 vẫn preview

Primitive Types in Patterns, `instanceof`, and `switch` là preview lần thứ năm trong JDK 27 theo JEP 532. Nếu mã dùng primitive pattern preview, không thể bỏ `--enable-preview` rồi kỳ vọng source đó trở thành Java ổn định.

Khi cần mã ổn định, dùng kiểm tra wrapper và unboxing tường minh:

```java
static String describe(Object value) {
    if (value instanceof Integer number) {
        int primitive = number;
        return "int=" + primitive;
    }
    if (value instanceof Long number) {
        long primitive = number;
        return "long=" + primitive;
    }
    return "other";
}
```

Nếu dữ liệu đã có kiểu primitive, dùng `switch` trên biến primitive theo cú pháp ổn định hiện hành. Nếu dữ liệu là `Object`, việc kiểm tra `Integer`, `Long`, `Double` và unbox phải phản ánh đúng chính sách nghiệp vụ; đừng tự thêm chuyển đổi số học hoặc narrowing conversion mà preview pattern trước đó không thực hiện.

### 5.4 Lazy Constants: preview, không có thay thế một-một

Lazy Constants là preview API lần thứ ba trong JDK 27 theo JEP 531. Nếu cần lazy initialization bằng API ổn định, cân nhắc initialization-on-demand holder:

```java
final class ExpensiveConfig {
    private ExpensiveConfig() { }

    private static class Holder {
        static final ExpensiveConfig INSTANCE = load();
    }

    static ExpensiveConfig get() {
        return Holder.INSTANCE;
    }

    private static ExpensiveConfig load() {
        return new ExpensiveConfig();
    }
}
```

Class initialization được JVM đồng bộ và chỉ diễn ra khi holder được sử dụng lần đầu. Đây là lazy singleton theo cơ chế class initialization, không phải hợp đồng giống hệt Lazy Constants; đặc biệt cần xem xét failure của static initializer và việc không thể reset giá trị sau khi khởi tạo.

### 5.5 String Templates: đã bị rút khỏi JDK 23

String Templates được preview trong Java 21 và preview lần hai trong Java 22. Dự kiến preview lần ba trong Java 23 nhưng bị rút sau phản hồi và thảo luận thiết kế; JDK 23 không phát hành tính năng này. Không tiếp tục dùng `STR`, `StringTemplate` hoặc `Processor` từ class file preview cũ.

Với văn bản hiển thị, dùng concatenation, `String.formatted()` hoặc `String.format()`:

```java
String message = "Hello, %s. You have %d messages.".formatted(name, count);
```

Với SQL, không thay template processor bằng nối chuỗi. Dùng parameterized query để tách dữ liệu khỏi câu lệnh:

```java
String sql = "SELECT name FROM users WHERE id = ?";
try (var statement = connection.prepareStatement(sql)) {
    statement.setLong(1, userId);
    try (var result = statement.executeQuery()) {
        // Đọc kết quả.
    }
}
```

Với JSON, HTML, shell command hoặc nội dung có quy tắc escaping riêng, chọn thư viện/encoder chuyên dụng. String concatenation chỉ ghép text; nó không tự tạo escaping an toàn cho ngữ cảnh.

## 6. Cập nhật build configuration

### 6.1 Maven: bật preview khi thực sự còn dùng preview

Nếu project còn dùng preview feature của JDK 27, cấu hình compiler và JVM chạy test cùng bật preview:

```xml
<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-compiler-plugin</artifactId>
    <configuration>
        <release>27</release>
        <compilerArgs>
            <arg>--enable-preview</arg>
        </compilerArgs>
    </configuration>
</plugin>

<plugin>
    <groupId>org.apache.maven.plugins</groupId>
    <artifactId>maven-surefire-plugin</artifactId>
    <configuration>
        <argLine>--enable-preview</argLine>
    </configuration>
</plugin>
```

Nếu đã chuyển hết sang API final, xóa `--enable-preview` khỏi compiler và mọi test/runtime task. Không xóa cờ ở compiler nhưng quên Surefire/Failsafe hoặc lệnh chạy production; cũng không giữ cờ chỉ vì một module khác không liên quan còn có cấu hình cũ.

### 6.2 Maven: incubator module và native access

Nếu còn dùng Vector API incubator trên classpath, thêm module ở compiler và JVM chạy test:

```xml
<compilerArgs>
    <arg>--add-modules</arg>
    <arg>jdk.incubator.vector</arg>
</compilerArgs>
```

```xml
<argLine>--add-modules=jdk.incubator.vector</argLine>
```

Nếu đồng thời còn preview, incubator và native access, hợp nhất các cờ cần thiết vào đúng tiến trình thay vì ghi đè `argLine` từ plugin khác. Với FFM, dùng `--enable-native-access=ALL-UNNAMED` cho code trên classpath hoặc tên module cho named module.

### 6.3 Gradle: preview feature

Ví dụ với Gradle Groovy DSL khi còn preview JDK 27:

```groovy
tasks.withType(JavaCompile).configureEach {
    options.release = 27
    options.compilerArgs += ['--enable-preview']
}

tasks.withType(Test).configureEach {
    jvmArgs '--enable-preview'
}

tasks.withType(JavaExec).configureEach {
    jvmArgs '--enable-preview'
}
```

Khi migration sang final API, bỏ các dòng thêm `--enable-preview`, giữ `options.release` theo baseline cần hỗ trợ. Nếu còn incubator module hoặc FFM native access, cấu hình riêng `--add-modules` hoặc `--enable-native-access` cho compiler/runtime tương ứng.

### 6.4 Cập nhật `module-info.java` và dependency

Khi thay incubator API bằng API final trong `java.base`, xóa `requires jdk.incubator...` nếu module không còn dùng. Nếu giữ Vector API, giữ `requires jdk.incubator.vector;`. Không thêm `requires` cho package `java.lang.foreign`, `java.lang.classfile`, `java.lang.ScopedValue` hoặc `java.util.stream` vì chúng thuộc `java.base`.

Chỉ xóa dependency bên ngoài sau khi kiểm tra toàn bộ source, module graph, service provider, reflection/configuration và các module con. Một dependency có thể vẫn được dùng cho chức năng khác dù phần preview API đã được thay thế.

## 7. Loại bỏ cờ cũ đúng cách

Sau khi code đã migrate, kiểm tra lại từng cờ:

```bash
rg -n "enable-preview|add-modules|enable-native-access|add-exports|add-opens" .
```

Quy tắc:

- Xóa `--enable-preview` khỏi compiler, test, dev run, container và production command chỉ khi không còn preview feature nào trong code hoặc dependency.
- Xóa `--add-modules jdk.incubator.vector` và `requires jdk.incubator.vector` chỉ khi không còn tham chiếu module đó.
- Giữ `--enable-native-access` nếu module vẫn gọi restricted native methods của FFM; API final không tự động cấp quyền native.
- Không dùng `--add-exports` hoặc `--add-opens` như một cách thay thế API ổn định. Chúng mở quyền truy cập vào package/module và có thể tạo phụ thuộc implementation khó nâng cấp.
- Không xóa cờ chỉ vì source hiện tại không có import; kiểm tra dependency JAR, service loader, reflection và script khởi động.

## 8. Xác minh class file và compatibility trên JDK đích

Preview class file bị gắn với release đã biên dịch. JVM Specification quy định class file dùng preview có minor version `65535`; nó chỉ được nạp với đúng release Java mà preview đó thuộc về. Bật `--enable-preview` trên JDK mới hơn không làm class file preview cũ trở nên tương thích.

Kiểm tra bytecode bằng `javap`:

```bash
javap -verbose -classpath target/classes com.example.MyClass
```

Nếu class file có minor version `65535`, xác minh nó có chủ ý dùng preview của đúng JDK đó hay không. Sau migration, biên dịch lại toàn bộ source bằng compiler đích; không giữ class file preview được tạo bởi pipeline cũ.

Build stable code theo target release:

```bash
javac --release 27 -d out src/com/example/App.java
java -cp out com.example.App
```

Nếu sản phẩm cần chạy trên Java 25, dùng `--release 25` và chỉ dùng API có mặt trong Java 25. Ví dụ Scoped Values final từ Java 25 có thể dùng ở baseline này; Class-File API và Gatherers final từ Java 24 cũng có thể dùng; FFM final từ Java 22 cũng có thể dùng. Nếu chọn API chỉ có từ Java 27, không thể tuyên bố tương thích với runtime 25 chỉ vì code đã biên dịch thành công trên JDK 27.

Sau khi build:

1. Chạy unit/integration tests trên đúng JDK đích và trên JDK thấp nhất được hỗ trợ.
2. Chạy smoke test trong môi trường module path/classpath gần production.
3. Chạy `jdeps --jdk-internals` để phát hiện phụ thuộc JDK internal API; thay bằng API được hỗ trợ nếu có.
4. Chạy `jdeprscan --release 27` trên JAR để rà soát deprecated API cần migration.
5. Kiểm tra log khởi động để tìm cảnh báo preview, incubator, native access, obsolete VM option hoặc module resolution.
6. Kiểm tra hành vi thực tế, không chỉ việc ứng dụng khởi động thành công.

## 9. Kiểm thử ngữ nghĩa sau migration

Các API cùng giải quyết một nhu cầu có thể có hợp đồng khác nhau. Chọn test theo đặc tính của API đã thay:

| Nhóm migration | Những điều cần kiểm thử |
| --- | --- |
| Class-File API | Class/field/method metadata, attributes, bytecode transformation, verifier, class file version và class loader đích |
| Stream Gatherers | Thứ tự encounter, state, finisher, short-circuit, parallel combiner và kích thước window cuối |
| Scoped Values | Binding lồng nhau, exception khi scope kết thúc, thread inheritance và tính immutable/synchronization của value |
| FFM | ABI, layout, alignment, pointer lifetime, arena close, native access permission, lỗi native và xử lý resource |
| Structured Concurrency sang ExecutorService | Cancel sibling khi lỗi, interrupt, timeout, exception propagation, task không phản hồi interrupt và shutdown |
| Vector API sang scalar/library | Độ chính xác số học, overflow, NaN, infinity, hiệu năng trên CPU đích và kích thước dữ liệu biên |
| String Templates sang formatting | Locale, escaping, null handling, định dạng số/ngày giờ và chống SQL injection/XSS theo ngữ cảnh |
| Primitive Patterns sang wrapper checks | Boxing/unboxing, null, kiểu wrapper được chấp nhận, widening/narrowing và thứ tự nhánh |
| Lazy Constants sang holder/static final | Thời điểm khởi tạo, thread safety, exception khởi tạo và lifetime của giá trị |

Đặc biệt, kiểm thử failure path. Một migration có thể giữ kết quả thành công nhưng thay đổi exception type, thời điểm ném exception, cancellation hoặc cleanup. Những thay đổi đó thường gây lỗi vận hành dù unit test chỉ kiểm tra happy path vẫn xanh.

## 10. Các lỗi migration thường gặp

| Sai lầm | Hậu quả | Cách tránh |
| --- | --- | --- |
| Nghĩ JEP đã delivered nghĩa là API final | Source vẫn cần preview flag hoặc module incubator | Kiểm tra release notes, preview list và API specification |
| Chỉ xóa `--enable-preview` ở lệnh `java` | Compiler/test worker vẫn không nhất quán hoặc không build được | Cập nhật cả compile, test, dev run và production run |
| Giữ class file preview cũ | JVM đích từ chối nạp do preview bytecode gắn với release cũ | Recompile toàn bộ bằng target JDK |
| Nhầm incubator với preview | Bật sai cờ; module không được resolve | Dùng `--add-modules`/`requires` cho incubator |
| Xóa native access flag sau khi FFM final | `IllegalCallerException` khi gọi restricted methods | Giữ `--enable-native-access` cho module cần quyền |
| Thay API nhưng không đổi ngữ nghĩa | Sai cancellation, lifetime, ordering hoặc error handling | Viết test hợp đồng trước/sau migration |
| Dùng API final mới hơn baseline runtime | `NoSuchMethodError`, `NoClassDefFoundError` hoặc không biên dịch theo release | Chọn `--release` theo runtime thấp nhất cần hỗ trợ |
| Xóa dependency chỉ vì một import đã biến mất | Module khác hoặc service loader vẫn cần dependency | Kiểm tra dependency graph và toàn bộ module |
| Coi `String.formatted()` là SQL template an toàn | Có nguy cơ SQL injection | Dùng `PreparedStatement` và bind parameter |
| Giả định scalar loop luôn chậm hơn Vector API | Tối ưu phức tạp mà không có lợi ích đo được | Benchmark trên phần cứng đích; JIT có thể tự vectorize |

## 11. Checklist migration trước khi phát hành

- [ ] Đã chốt JDK build, runtime thấp nhất và toolchain trong CI.
- [ ] Đã kiểm kê preview/incubator APIs trong source, dependencies, module descriptors và startup scripts.
- [ ] Đã kiểm tra JEP lifecycle cùng release notes và API specification JDK đích.
- [ ] Mỗi API được phân loại final, preview, incubator, withdrawn hoặc deprecated.
- [ ] Đã chọn API final hoặc ghi rõ lý do tiếp tục dùng preview/incubator.
- [ ] Đã chuyển đổi semantics và cập nhật exception/cancellation/resource lifetime.
- [ ] Đã cập nhật `--release`, `--enable-preview`, `--add-modules`, `requires` và dependencies.
- [ ] Đã giữ `--enable-native-access` khi FFM vẫn gọi restricted methods.
- [ ] Đã biên dịch lại toàn bộ source; không dùng class file preview của release cũ.
- [ ] Đã chạy tests trên target JDK và runtime thấp nhất hỗ trợ.
- [ ] Đã chạy `jdeps`/`jdeprscan` và xem cảnh báo lúc khởi động.
- [ ] Đã kiểm tra module graph, service loading, reflection và cấu hình triển khai.
- [ ] Đã lưu lại quyết định migration và phiên bản JDK/API dùng làm baseline.

## Tài liệu tham khảo

- [Oracle JDK 27 Migration Guide](https://docs.oracle.com/en/java/javase/27/migrate/index.html): quy trình chạy thử trên JDK mới, cập nhật third-party libraries, compile và dùng `jdeps`.
- [Preparing for Migration — JDK 27](https://docs.oracle.com/en/java/javase/27/migrate/preparing-migration.html): `--release`, kiểm tra thư viện và tìm JDK internal API.
- [Preview Features — Java SE 27](https://docs.oracle.com/en/java/javase/27/language/preview-language-vm-features.html): lifecycle preview, cách bật ở compiler/runtime và khả năng bị thay đổi hoặc rút.
- [JDK 27 Significant Changes](https://docs.oracle.com/en/java/javase/27/migrate/significant-changes-jdk-27-release.html): Primitive Types in Patterns, Lazy Constants và Structured Concurrency vẫn preview trong JDK 27.
- [JDK 27 Preview API List](https://docs.oracle.com/en/java/javase/27/docs/api/preview-list.html): danh sách API preview trong Java SE 27.
- [JEP 484: Class-File API](https://openjdk.org/jeps/484): Class-File API final trong Java 24.
- [Class-File API — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/package-summary.html): API final `java.lang.classfile`, đọc/ghi/biến đổi class file.
- [JEP 485: Stream Gatherers](https://openjdk.org/jeps/485): Stream Gatherers final trong Java 24.
- [Gatherer — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Gatherer.html): hợp đồng Gatherer final từ Java 24.
- [Gatherers — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/stream/Gatherers.html): các gatherer dựng sẵn và hành vi window/fold/scan/mapConcurrent.
- [JEP 506: Scoped Values](https://openjdk.org/jeps/506): Scoped Values final trong Java 25.
- [ScopedValue — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/ScopedValue.html): API final, dynamic scope, binding và inheritance.
- [JEP 454: Foreign Function & Memory API](https://openjdk.org/jeps/454): FFM API final trong Java 22.
- [Foreign Function & Memory API — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/foreign/package-summary.html): Arena, MemorySegment, Linker và SymbolLookup.
- [Linker — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/foreign/Linker.html): restricted methods và yêu cầu native access.
- [JEP 533: Structured Concurrency (Seventh Preview)](https://openjdk.org/jeps/533): trạng thái preview của Structured Concurrency trong JDK 27.
- [JEP 537: Vector API (Twelfth Incubator)](https://openjdk.org/jeps/537): trạng thái incubator của Vector API trong JDK 27.
- [Vector API module — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.incubator.vector/module-summary.html): module `jdk.incubator.vector` và cảnh báo incubator.
- [JDK 27 Java Language Changes](https://docs.oracle.com/en/java/javase/27/language/java-language-changes-summary.html): lịch sử preview, permanent và withdrawn của các language feature.
- [JDK 23 Significant Changes](https://docs.oracle.com/en/java/javase/23/migrate/significant-changes-jdk-release.html): ghi nhận String Templates bị rút khỏi JDK 23.
- [JVM Specification — Preview Features](https://docs.oracle.com/en/java/javase/27/docs/specs/jvms/jvms-1.html): class file preview gắn với major/minor version của release tương ứng.
- [The javac Command — JDK 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/javac.html): `--release`, `--enable-preview` và module options.
- [The java Command — JDK 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html): `--enable-preview`, `--add-modules` và `--enable-native-access`.
