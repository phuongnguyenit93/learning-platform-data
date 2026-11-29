# Rà soát dependency dùng API nội bộ và chọn bản thay thế

Một thư viện có thể chạy ổn trên JDK hiện tại nhưng vẫn phụ thuộc vào package hoặc class chỉ dành cho phần triển khai bên trong JDK. Các phụ thuộc này có thể bị đóng gói module, đổi cấu trúc hoặc loại bỏ khi JDK nâng cấp. Nếu một thư viện trong dependency tree sử dụng chúng, ứng dụng cũng chịu rủi ro dù mã nguồn ứng dụng không gọi API đó trực tiếp.

Quy trình an toàn là kiểm kê dependency, quét class file bằng công cụ của JDK, kiểm tra thêm các đường truy cập động, xác định API thay thế theo mục đích sử dụng rồi kiểm thử trên JDK mục tiêu. Đặc biệt, không nên đánh đồng mọi package bắt đầu bằng `com.sun` với API nội bộ và cũng không nên xem mọi API nằm trong package `sun.misc` là đã bị xóa.

## 1. API nội bộ của JDK là gì?

JDK có các API công khai được đặc tả trong Java SE, các API mở rộng được tài liệu hóa riêng và nhiều package chỉ phục vụ việc triển khai bên trong. Một dependency có thể truy cập được một class ở runtime không có nghĩa class đó là API được hỗ trợ cho ứng dụng.

| Nhóm API | Đặc điểm | Cách xử lý |
|---|---|---|
| Java SE API | Được đặc tả và công bố trong Java SE, ví dụ `java.util`, `java.lang.invoke` | Ưu tiên sử dụng |
| JDK-specific public API | Có Javadoc và được export trong module JDK nhưng không thuộc Java SE | Chỉ dùng khi chấp nhận phụ thuộc vào JDK cụ thể |
| Internal JDK API | Package không được export hoặc class/method chỉ phục vụ triển khai, thường gặp ở `jdk.internal.*` và một số package `sun.*` | Loại bỏ phụ thuộc và chuyển sang API được hỗ trợ |
| API đã deprecated for removal | Có thể vẫn còn tồn tại nhưng được đánh dấu sẽ loại bỏ | Lập kế hoạch thay thế trước khi bị xóa |
| API bên thứ ba | Thuộc thư viện ứng dụng hoặc framework, không phải JDK | Kiểm tra phiên bản, hợp đồng và chính sách hỗ trợ của nhà cung cấp |

Không nên chỉ nhìn vào tiền tố package để kết luận. Ví dụ, `com.sun.net.httpserver` là API được tài liệu hóa trong module `jdk.httpserver`; nó không cùng loại với package triển khai nội bộ như `jdk.internal.*`. Hãy kiểm tra Javadoc, module descriptor và kết quả `jdeps` thay vì áp dụng quy tắc máy móc cho mọi tên bắt đầu bằng `com.sun`.

### Strong encapsulation trong các JDK hiện đại

Từ Java 9, Java Platform được chia thành các module. Package không được module export sẽ không thể được truy cập như API thông thường từ module khác. JDK 16 chuyển sang strong encapsulation mặc định; JDK 17 hoàn tất việc đóng gói mạnh các thành phần nội bộ theo JEP 403.

Hệ quả thường gặp:

- Mã nguồn tham chiếu trực tiếp package nội bộ có thể không biên dịch được.
- Reflection truy cập field hoặc method không public trong package `java.*` có thể ném `InaccessibleObjectException`.
- Thư viện cũ có thể chạy trên một phiên bản JDK nhưng lỗi khi chạy trên JDK mới hơn.
- Một số API nội bộ quan trọng vẫn còn tồn tại vì lý do tương thích, nhưng sự tồn tại đó không tạo ra cam kết ổn định.

Tùy tình huống, `--add-exports` cho phép module đích truy cập các kiểu public trong package được chỉ định; `--add-opens` cho phép reflection truy cập thành viên không public trong package đó. Đây là cơ chế mở quyền truy cập có phạm vi cụ thể để hỗ trợ chuyển đổi tạm thời. Chúng không biến API nội bộ thành API được hỗ trợ và không ngăn JDK thay đổi hoặc xóa API đó.

Tùy chọn `--illegal-access` đã lỗi thời và không còn tác dụng từ JDK 17. Không thêm tùy chọn này vào cấu hình chạy mới.

## 2. Riêng với sun.misc.Unsafe: vẫn tồn tại nhưng các memory-access methods đã bị terminally deprecated

`sun.misc.Unsafe` là trường hợp cần phân biệt rõ. Package này không bị strong encapsulation giống các package nội bộ khác, nên class `Unsafe` vẫn có thể được tìm thấy trên các JDK hiện đại. Tuy nhiên, nhiều memory-access methods của nó là API không được hỗ trợ.

| Phiên bản | Thay đổi |
|---|---|
| Java 9 | VarHandle được chuẩn hóa theo JEP 193 |
| Java 17 | JEP 403 hoàn tất strong encapsulation mặc định cho phần lớn JDK internals; `sun.misc.Unsafe` là ngoại lệ quan trọng |
| Java 22 | Foreign Function & Memory API được chuẩn hóa theo JEP 454 |
| Java 23 | Các memory-access methods của `sun.misc.Unsafe` bị terminally deprecated for removal theo JEP 471 |
| Java 24 trở lên | JEP 498 phát cảnh báo runtime ở lần đầu gọi memory-access method của `Unsafe` |
| Java 27 | Các memory-access methods vẫn có thể còn trong JDK nhưng không nên dùng trong mã mới; runtime mặc định cảnh báo |

Trên JDK 27, tùy chọn runtime `--sun-misc-unsafe-memory-access` hỗ trợ bốn chế độ:

| Giá trị | Hành vi |
|---|---|
| `allow` | Cho phép gọi mà không phát cảnh báo |
| `warn` | Cho phép gọi và phát tối đa một cảnh báo |
| `debug` | Cho phép gọi, phát cảnh báo và stack trace |
| `deny` | Từ chối mỗi lần gọi bằng `UnsupportedOperationException` |

Giá trị mặc định là `warn`. Trong môi trường kiểm thử sau khi đã cập nhật các thư viện, có thể chạy:

    java --sun-misc-unsafe-memory-access=debug -jar target/app.jar

Để kiểm tra chặt hơn trong CI hoặc staging, có thể chạy:

    java --sun-misc-unsafe-memory-access=deny -jar target/app.jar

Chế độ `deny` có thể làm lộ ngay dependency chưa di chuyển. Hãy dùng nó như một phép kiểm tra có chủ đích sau khi đã chuẩn bị phiên bản thư viện phù hợp; không dùng `allow` để che cảnh báo trong cấu hình production lâu dài.

Lưu ý: tùy chọn trên chỉ kiểm soát nhóm memory-access methods của `sun.misc.Unsafe`. Nó không thay thế việc rà soát các JDK internals khác, reflection hoặc native code.

## 3. Lập danh sách dependency trực tiếp và gián tiếp

Trước khi tìm API nội bộ, cần biết ứng dụng thực sự chạy với những thư viện nào. Một dependency gián tiếp có thể kéo theo framework hoặc thư viện bytecode cũ dù mã nguồn ứng dụng không khai báo trực tiếp.

Với Maven:

    mvn dependency:tree -Dscope=runtime

Với Gradle:

    gradlew.bat dependencies --configuration runtimeClasspath

Đối chiếu danh sách với các JAR được đóng gói trong artifact triển khai. Một dependency chỉ xuất hiện trong test scope có thể không nằm trong runtime production, nhưng vẫn cần kiểm tra nếu nó chạy trong pipeline kiểm thử hoặc công cụ build.

Với từng thư viện có rủi ro:

1. Xác định dependency nào kéo thư viện vào graph.
2. Kiểm tra version đang dùng và version mới nhất có hỗ trợ JDK mục tiêu.
3. Đọc release notes để xem nhà cung cấp đã thay API nội bộ hay chưa.
4. Xác định thư viện có được đóng gói lại hoặc shade vào JAR khác không.
5. Ghi nhận phiên bản thay thế và kiểm thử tương thích trước khi nâng cấp.

Không chỉ kiểm tra tên artifact. Hai version của cùng một thư viện có thể dùng cách triển khai rất khác nhau.

## 4. Quét class file bằng jdeps

`jdeps` là Java Dependency Analysis Tool đi kèm JDK. Công cụ phân tích dependency ở mức package hoặc class của file `.class`, thư mục class và JAR. Để tìm dependency tới JDK internal APIs, dùng `--jdk-internals` hoặc dạng ngắn `-jdkinternals`.

Ví dụ trên Windows, giả sử ứng dụng có class đã biên dịch trong `target/classes` và các dependency runtime trong `lib`:

    jdeps --jdk-internals --recursive --multi-release 27 --class-path "target/classes;lib/*" target/app.jar

Trên Linux hoặc macOS, dấu phân cách class path là dấu hai chấm:

    jdeps --jdk-internals --recursive --multi-release 27 --class-path "target/classes:lib/*" target/app.jar

Ý nghĩa các tùy chọn:

| Tùy chọn | Tác dụng |
|---|---|
| `--jdk-internals` | Tìm tham chiếu tới JDK internal APIs |
| `--recursive` | Duyệt các dependency runtime một cách đệ quy |
| `--class-path` | Cung cấp thư mục và JAR cần thiết để phân giải dependency |
| `--multi-release 27` | Chọn nội dung phù hợp của multi-release JAR cho JDK 27 |

Nếu dự án dùng module path, cung cấp dependency bằng `--module-path` thay cho `--class-path`. Với multi-release JAR, chọn đúng version runtime mục tiêu; nếu không cần phân tích entry theo version, có thể bỏ `--multi-release`.

`jdeps` có thể phân tích các class được chỉ định trong input và classpath. Hãy cung cấp đầy đủ dependency runtime để kết quả có ý nghĩa; nếu thiếu JAR, công cụ có thể không phân giải được một số class. Khi dùng `--recursive`, công cụ tiếp tục duyệt dependency runtime.

### Đọc kết quả và tìm đúng chủ sở hữu

Khi `jdeps` phát hiện một tham chiếu:

1. Xác định class trong ứng dụng hay class trong JAR bên thứ ba tạo tham chiếu.
2. Nếu tham chiếu đến từ JAR, dùng dependency tree để tìm thư viện cha kéo nó vào.
3. Kiểm tra xem tham chiếu có nằm trong code path đang chạy hay chỉ nằm ở một adapter tùy chọn.
4. Tìm version mới của thư viện đã chuyển sang API công khai.
5. Nếu không có bản thay thế, đánh giá việc đổi thư viện hoặc cô lập phần phụ thuộc trong một module riêng.

Không nên chỉ xóa JAR bị báo cáo khi chưa hiểu vai trò của nó. Dependency đó có thể cung cấp chức năng mà ứng dụng vẫn cần.

## 5. Những giới hạn của jdeps

`jdeps` là công cụ phân tích tĩnh. Nó phát hiện tham chiếu class-level trong bytecode nhưng không thể lập danh sách đầy đủ mọi cách chương trình truy cập một API nội bộ.

Các trường hợp có thể bị bỏ sót:

- Reflection với tên class hoặc tên member được tạo từ chuỗi.
- `Class.forName(...)` hoặc `MethodHandles` nhận tên động.
- Cấu hình XML, properties hoặc service metadata chứa tên class.
- JNI hoặc thư viện native gọi trực tiếp tới mã bên ngoài JVM.
- Dependency chỉ được tải trong một plugin hoặc profile triển khai không có trong classpath đã quét.

Do đó, kết quả không có cảnh báo không đồng nghĩa hệ thống hoàn toàn không phụ thuộc vào JDK internals.

### Rà soát bổ sung trong source và cấu hình

Tìm những điểm truy cập reflection và tên package đáng ngờ:

    rg -n "setAccessible|trySetAccessible|getDeclaredField|getDeclaredMethod|Class[.]forName|jdk[.]internal|sun[.]" src

Kiểm tra thêm:

- Các chỗ gọi `MethodHandles.privateLookupIn(...)`.
- Cấu hình JVM có `--add-opens`, `--add-exports`, `--patch-module` hoặc `--illegal-access`.
- Tên class trong file properties, XML, JSON, service loader và plugin descriptor.
- Các đoạn code dùng JNI hoặc nạp thư viện native.
- Log runtime khi chạy trên đúng JDK mục tiêu.

Không phải mọi lần dùng reflection đều là vấn đề. Reflection trên class của ứng dụng hoặc API công khai có thể hợp lệ. Mục tiêu là xác định code đang truy cập thành viên không public hoặc package nội bộ của JDK.

## 6. Dùng jdeprscan để kiểm tra API deprecated for removal

`jdeprscan` là công cụ bổ sung cho `jdeps`. Nó quét các class file và JAR để tìm API Java SE đã deprecated. Với JDK 27, có thể tập trung vào API bị đánh dấu để loại bỏ:

    jdeprscan --for-removal --class-path "target/classes;lib/*" target/app.jar

Trên Linux/macOS, thay dấu phân cách class path bằng dấu hai chấm.

Phân biệt hai công cụ:

| Công cụ | Phát hiện |
|---|---|
| `jdeps --jdk-internals` | Tham chiếu tới JDK internal APIs |
| `jdeprscan --for-removal` | API Java SE được đánh dấu deprecated for removal |

`jdeprscan` không báo các API deprecated chỉ thuộc thư viện bên thứ ba và cũng không thay thế `jdeps`. Hai công cụ giải quyết hai câu hỏi khác nhau; nên chạy cả hai trong một đợt rà soát nâng cấp JDK.

## 7. Chọn API thay thế theo mục đích sử dụng

Không có một API duy nhất thay thế toàn bộ `sun.*`, `jdk.internal.*` hoặc mọi phương thức của `Unsafe`. Hãy xác định thao tác mà dependency cần thực hiện rồi chọn abstraction công khai tương ứng.

| Cách dùng nội bộ thường gặp | API thay thế được hỗ trợ | Ghi chú |
|---|---|---|
| Mã hóa hoặc giải mã Base64 qua `sun.misc.BASE64Encoder` / `BASE64Decoder` | `java.util.Base64` | Có encoder/decoder cho basic, URL-safe và MIME |
| Truy cập field hoặc phần tử array bằng offset và thao tác atomic | `VarHandle`, `AtomicInteger`, `AtomicLong`, `AtomicReference` | Ưu tiên lớp atomic cấp cao nếu đủ nhu cầu |
| Đọc/ghi volatile, compare-and-set hoặc memory fence | `VarHandle` | Có các access mode như `getVolatile`, `setRelease`, `compareAndSet` và fence methods |
| Cấp phát và giải phóng vùng nhớ native | `MemorySegment` và `Arena` | Arena quản lý lifetime và deallocation |
| Truy cập struct, layout hoặc vùng nhớ mapped file | `MemoryLayout`, `MemorySegment`, `Arena` | Có kiểm tra bounds, alignment và lifetime |
| Gọi hàm C hoặc trao đổi function pointer | FFM `Linker`, `FunctionDescriptor`, `MemorySegment` | Các downcall/upcall là restricted methods, cần native access |
| Chờ hoặc đánh thức thread bằng `Unsafe.park/unpark` | `LockSupport.park/unpark` | Dùng API concurrency công khai |
| Định nghĩa class động | `ClassLoader.defineClass(...)` hoặc `MethodHandles.Lookup.defineClass(...)` | Chọn theo class loader và package cần định nghĩa |
| Dọn tài nguyên khi object không còn được tham chiếu | `java.lang.ref.Cleaner` hoặc `AutoCloseable` | Ưu tiên đóng tài nguyên tường minh bằng try-with-resources |
| Reflection vào implementation class của JDK | API công khai được tài liệu hóa | Không có cách mở quyền truy cập nào biến member nội bộ thành hợp đồng ổn định |

Nếu một thư viện dùng `Unsafe.allocateInstance(...)` để tạo object mà không chạy constructor, không có một thay thế tổng quát an toàn cho mọi trường hợp. Hãy xem lại mô hình khởi tạo, factory, serialization framework hoặc đổi thư viện. Không nên thay bằng reflection để vượt qua constructor mà không hiểu invariant của object.

`ClassLoader.defineClass(...)` là phương thức protected, thường được dùng qua một class loader tùy biến. `MethodHandles.Lookup.defineClass(...)` định nghĩa class trong cùng runtime package với lookup class và vẫn tuân theo quyền truy cập của Lookup. Chọn cơ chế theo class loader, package và module của class được sinh ra.

## 8. VarHandle thay cho thao tác field và array cấp thấp

VarHandle được chuẩn hóa từ Java 9 theo JEP 193. Nó cung cấp một tham chiếu có kiểu tới field instance, static field, phần tử array hoặc một vùng dữ liệu được mô hình hóa. Các access mode bao gồm đọc/ghi thường, volatile, acquire/release và atomic update.

Ví dụ, thay một đoạn thao tác kiểu `Unsafe.getAndAddInt(object, offset, delta)` bằng VarHandle:

    import java.lang.invoke.MethodHandles;
    import java.lang.invoke.VarHandle;

    final class Counter {
        private int value;

        private static final VarHandle VALUE;

        static {
            try {
                VALUE = MethodHandles.lookup().findVarHandle(
                        Counter.class,
                        "value",
                        int.class);
            } catch (ReflectiveOperationException e) {
                throw new ExceptionInInitializerError(e);
            }
        }

        int incrementAndGet() {
            return (int) VALUE.getAndAdd(this, 1) + 1;
        }

        boolean compareAndSet(int expected, int update) {
            return VALUE.compareAndSet(this, expected, update);
        }
    }

Lookup ở đây được thực hiện trong chính lớp Counter nên có quyền truy cập field private của lớp đó. VarHandle giữ kiểu dữ liệu và kiểm tra access mode; không cần tự tính offset field.

Nếu chỉ cần bộ đếm hoặc tham chiếu atomic đơn giản, hãy cân nhắc `AtomicInteger`, `AtomicLong` hoặc `AtomicReference` trước. VarHandle phù hợp hơn khi cần kiểm soát memory ordering hoặc truy cập field/array trực tiếp.

Không trộn lẫn các access mode có memory semantics khác nhau một cách tùy tiện. Ví dụ, `getAcquire` và `setRelease` có hợp đồng ordering khác với `getVolatile` và `setVolatile`; hãy chọn theo Java Memory Model và thuật toán đồng bộ thực tế.

## 9. Foreign Function & Memory API thay cho quản lý native memory bằng Unsafe

Foreign Function & Memory API (FFM) được chuẩn hóa từ Java 22 theo JEP 454. API nằm trong `java.lang.foreign` của `java.base`, không cần module incubator hoặc preview flag trên JDK 22 trở lên.

Các abstraction chính:

| Kiểu | Vai trò |
|---|---|
| `MemorySegment` | Đại diện cho một vùng nhớ liên tục trong heap hoặc ngoài heap |
| `Arena` | Quản lý vòng đời và việc giải phóng vùng nhớ native |
| `MemoryLayout` | Mô tả kích thước, alignment và cấu trúc dữ liệu |
| `ValueLayout` | Mô tả giá trị primitive như int, long, float và double |
| `Linker` | Kết nối Java với foreign function theo ABI của nền tảng |
| `FunctionDescriptor` | Mô tả kiểu tham số và kiểu trả về của native function |

Ví dụ cấp phát vùng nhớ native, ghi và đọc một số nguyên:

    import java.lang.foreign.Arena;
    import java.lang.foreign.MemorySegment;
    import java.lang.foreign.ValueLayout;

    public class NativeMemoryExample {
        public static void main(String[] args) {
            try (Arena arena = Arena.ofConfined()) {
                MemorySegment memory = arena.allocate(
                        2L * Integer.BYTES,
                        Integer.BYTES);

                memory.set(ValueLayout.JAVA_INT, 0, 123);
                memory.set(ValueLayout.JAVA_INT, Integer.BYTES, 456);

                int first = memory.get(ValueLayout.JAVA_INT, 0);
                int second = memory.get(
                        ValueLayout.JAVA_INT,
                        Integer.BYTES);

                System.out.println(first + second); // 579
            }
        }
    }

Khi khối try kết thúc, Arena đóng và vùng nhớ được giải phóng. Các MemorySegment gắn với arena đó không còn được truy cập sau khi scope hết hiệu lực. Cơ chế này giúp quản lý lifetime rõ ràng hơn việc gọi allocateMemory/freeMemory thủ công.

MemorySegment có spatial bounds và temporal bounds. Truy cập vượt kích thước hoặc truy cập sau khi arena đóng sẽ bị phát hiện. Arena confined giới hạn truy cập vào thread sở hữu; Arena shared dành cho trường hợp cần chia sẻ segment giữa nhiều thread.

### Gọi native function bằng Linker

Nếu dependency dùng native function pointer hoặc JNI để gọi hàm C, FFM Linker có thể cung cấp downcall handle và upcall stub theo ABI. Khi dùng các restricted methods như `Linker.downcallHandle(...)` hoặc `Linker.upcallStub(...)`, module phải được cấp native access.

Ví dụ ứng dụng chạy trên classpath:

    java --enable-native-access=ALL-UNNAMED -jar target/app.jar

Trong ứng dụng module hóa, nên chỉ cấp native access cho module thực sự cần nó thay vì mở cho toàn bộ classpath. Cần kiểm tra đúng function descriptor, calling convention, layout và lifetime của pointer. Native access được bật không đồng nghĩa lời gọi native đã an toàn; descriptor sai vẫn có thể làm hỏng bộ nhớ hoặc crash JVM.

## 10. Reflection và MethodHandles: không dùng quyền mở module làm API

Một số dependency cũ dùng `setAccessible(true)` để đọc private field hoặc gọi method nội bộ trong JDK. Trước khi thêm `--add-opens`, hãy tìm API công khai thực hiện cùng mục đích.

Ví dụ:

- Dùng `java.lang.management` thay cho implementation class của HotSpot nếu chỉ cần thông tin quản lý JVM được chuẩn hóa.
- Dùng JCA/JCE như `java.security` và `javax.crypto` thay vì gọi trực tiếp class triển khai provider.
- Dùng `MethodHandles.Lookup` hoặc `VarHandle` cho member thuộc class của ứng dụng mà caller có quyền truy cập.
- Dùng API logging, file, network hoặc process công khai thay cho helper nội bộ trong JDK.

`MethodHandles.privateLookupIn(...)` vẫn tuân theo quyền truy cập của module. Nó không phải cách vượt qua strong encapsulation. Nếu module không mở package cho caller, thao tác lookup sẽ thất bại thay vì cấp quyền truy cập tùy ý.

Với framework cần truy cập class của ứng dụng, cấu hình module có thể chủ động export hoặc open package ứng dụng cho framework. Điều này khác với việc mở package nội bộ của JDK.

## 11. Phân biệt workaround với migration hoàn chỉnh

Các tùy chọn module có thể giúp thư viện cũ chạy tạm thời:

    --add-exports java.management/sun.management=ALL-UNNAMED
    --add-opens java.base/java.lang=ALL-UNNAMED

Hai ví dụ trên chỉ minh họa cú pháp, không phải cấu hình nên sao chép cho mọi ứng dụng. Chúng mở rộng quyền truy cập tới package cụ thể và làm tăng phụ thuộc vào cấu trúc JDK.

| Cơ chế | Dùng khi | Giới hạn |
|---|---|---|
| `--add-exports` | Tạm thời cho phép truy cập public type trong package chưa export | Không làm API nội bộ trở thành API ổn định |
| `--add-opens` | Tạm thời cho phép reflection vào member không public | Không giải quyết việc API bị đổi hoặc xóa |
| `--sun-misc-unsafe-memory-access=debug` | Tìm call site của memory-access methods Unsafe | Chỉ bao phủ nhóm method Unsafe tương ứng |
| `--sun-misc-unsafe-memory-access=deny` | Kiểm tra rằng không còn code path gọi nhóm method đó | Có thể làm ứng dụng lỗi nếu dependency chưa di chuyển |
| Nâng version dependency | Dùng bản thư viện đã chuyển sang API công khai | Cần kiểm tra thay đổi behavior và binary compatibility |

Nếu bắt buộc phải giữ workaround trong một giai đoạn chuyển tiếp:

1. Chỉ mở đúng module/package và target module cần thiết.
2. Ghi rõ dependency và version nào yêu cầu quyền đó.
3. Đặt thời hạn loại bỏ và issue theo dõi.
4. Chạy test với JDK mới nhất trong CI.
5. Không thêm `--illegal-access`; tùy chọn này đã không còn hiệu lực từ JDK 17.

## 12. Quy trình migration đề xuất

### Bước 1: Chọn JDK mục tiêu

Ghi rõ JDK production, JDK tối thiểu mà thư viện hỗ trợ và các phiên bản cần kiểm thử. JDK 27 hiện cung cấp công cụ và tài liệu để rà soát; nếu sản phẩm vẫn phải chạy trên JDK LTS cũ hơn, hãy kiểm tra API thay thế có tồn tại ở phiên bản đó hay không.

### Bước 2: Thu thập dependency graph

Xuất dependency tree runtime của Maven hoặc Gradle. Lưu danh sách JAR triển khai thực tế, kể cả plugin và thư viện được shade.

### Bước 3: Quét bằng jdeps

Chạy `jdeps --jdk-internals` trên artifact ứng dụng, cung cấp đầy đủ classpath hoặc module path. Với multi-release JAR, chọn đúng version. Ghi nhận class tham chiếu và artifact sở hữu nó.

### Bước 4: Quét API deprecated for removal

Chạy `jdeprscan --for-removal` để phát hiện các Java SE API đã bị đánh dấu loại bỏ. Phân loại riêng kết quả này với kết quả JDK internal APIs.

### Bước 5: Rà soát dynamic access

Tìm `setAccessible`, `trySetAccessible`, `getDeclaredField`, `getDeclaredMethod`, `Class.forName`, tên package `sun.*` và `jdk.internal.*` trong source, resource, plugin descriptor và cấu hình. Đọc log khi chạy test trên JDK mục tiêu.

### Bước 6: Chọn replacement theo semantics

- Field/array/atomic access: ưu tiên API atomic cấp cao; nếu cần kiểm soát chi tiết, dùng VarHandle.
- Native/off-heap memory: dùng MemorySegment, Arena và MemoryLayout.
- Native function: dùng FFM Linker và bật native access cho module cần thiết.
- Reflection vào JDK: tìm API công khai hoặc nâng cấp framework.
- Utility đã có Java SE replacement: dùng API chuẩn như Base64.
- Không có replacement trực tiếp: thay đổi thiết kế hoặc thay dependency.

### Bước 7: Nâng dependency trước khi tự vá

Nếu thư viện bên thứ ba đang dùng API nội bộ, ưu tiên nâng lên version đã hỗ trợ JDK mục tiêu. Nếu không có bản mới, liên hệ nhà cung cấp, chọn thư viện thay thế hoặc cô lập chức năng trong adapter có phạm vi nhỏ.

Không nên fork một thư viện lớn chỉ để sửa một dòng Unsafe nếu bản mới đã giải quyết vấn đề. Ngược lại, cũng không nên nâng dependency mà không đọc release notes và kiểm thử compatibility.

### Bước 8: Kiểm thử trên JDK mới

Biên dịch bằng compiler mới và dùng `--release` để xác định rõ Java SE API mục tiêu:

    javac --release 27 -d out @sources.txt

`--release` giúp kiểm soát API Java SE mà source được phép tham chiếu. Nó không quét reflection, không phân tích toàn bộ dependency binary và không thay thế `jdeps`.

Chạy test tích hợp trên JDK production và JDK mới nhất. Trong CI/staging, có thể chạy thêm với:

    java --sun-misc-unsafe-memory-access=deny -jar target/app.jar

Nếu dùng FFM restricted methods, cấu hình native access có chủ đích và kiểm thử cả đường native.

### Bước 9: Xóa workaround

Khi dependency đã được thay thế và test đạt:

- Xóa các cờ `--add-opens` và `--add-exports` không còn cần.
- Xóa tùy chọn `--illegal-access` cũ.
- Không dùng `--sun-misc-unsafe-memory-access=allow` để tắt cảnh báo.
- Giữ báo cáo jdeps và jdeprscan trong quy trình nâng cấp JDK định kỳ.

## 13. Tiêu chí hoàn tất rà soát

| Tiêu chí | Bằng chứng |
|---|---|
| Dependency graph đã được kiểm kê | Báo cáo Maven/Gradle runtime dependency |
| Không còn tham chiếu JDK internals đã biết | Báo cáo `jdeps --jdk-internals` được xử lý |
| API deprecated for removal đã được đánh giá | Báo cáo `jdeprscan --for-removal` |
| Reflection và dynamic loading đã được kiểm tra | Kết quả source/config review và test runtime |
| Unsafe memory access đã được xử lý | Test trên JDK 27 với chế độ debug hoặc deny sau migration |
| Replacement đúng semantics | Unit/integration tests và benchmark khi có yêu cầu hiệu năng |
| Không còn module-opening workaround thừa | Danh sách JVM flags sau migration |
| Dependency hỗ trợ JDK mục tiêu | Release notes và compatibility matrix của nhà cung cấp |

Không nên đánh giá migration chỉ bằng việc ứng dụng khởi động thành công. Một nhánh code ít chạy, plugin tùy chọn hoặc đường xử lý lỗi có thể vẫn gọi API nội bộ. Hãy kết hợp static scan với kiểm thử trên các chức năng thực tế.

## 14. Những sai lầm cần tránh

- Cho rằng package `sun.*` hoặc `com.sun.*` đều có cùng trạng thái hỗ trợ.
- Cho rằng `sun.misc.Unsafe` đã bị xóa khỏi JDK 23; các memory-access methods bị terminally deprecated, còn runtime JDK 24+ phát cảnh báo khi được gọi.
- Chỉ quét source code mà bỏ qua JAR dependency gián tiếp.
- Xem `jdeps` không có kết quả là bằng chứng không có reflection hoặc dynamic access.
- Dùng `--add-opens` hoặc `--add-exports` như giải pháp lâu dài.
- Dùng `--illegal-access` trên JDK 17 trở lên.
- Thay toàn bộ Unsafe bằng FFM dù thao tác thực tế chỉ cần VarHandle hoặc AtomicInteger.
- Dùng FFM mà bỏ qua lifetime của Arena, alignment, bounds và restricted methods.
- Chọn API thay thế chỉ vì tên tương tự mà không giữ nguyên memory ordering, atomicity hoặc semantics của code cũ.

## 15. Tài liệu tham khảo

1. [JEP 403: Strongly Encapsulate JDK Internals](https://openjdk.org/jeps/403) — strong encapsulation mặc định từ JDK 17.
2. [JEP 471: Deprecate the Memory-Access Methods in sun.misc.Unsafe for Removal](https://openjdk.org/jeps/471) — trạng thái memory-access methods của Unsafe từ JDK 23.
3. [JEP 498: Warn upon Use of Memory-Access Methods in sun.misc.Unsafe](https://openjdk.org/jeps/498) — cảnh báo runtime từ JDK 24.
4. [JEP 193: Variable Handles](https://openjdk.org/jeps/193) — VarHandle ổn định từ Java 9.
5. [JEP 454: Foreign Function & Memory API](https://openjdk.org/jeps/454) — FFM API ổn định từ Java 22.
6. [Oracle JDK 27 Migration Guide — Preparing for Migration](https://docs.oracle.com/en/java/javase/27/migrate/preparing-migration.html) — quy trình nâng cấp dependency, biên dịch và chạy jdeps.
7. [Oracle JDK 27 Migration Guide — Strong Encapsulation and Unsafe](https://docs.oracle.com/en/java/javase/27/migrate/migrating-from-jdk-8-later-jdk-releases.html) — giới hạn truy cập JDK internals và kế hoạch loại bỏ Unsafe methods.
8. [Oracle JDK 27 — jdeps command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jdeps.html) — `--jdk-internals`, classpath/module path, recursive scan và multi-release JAR.
9. [Oracle JDK 27 — jdeprscan command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jdeprscan.html) — quét API Java SE deprecated.
10. [Oracle Java SE 27 — VarHandle API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/invoke/VarHandle.html) — access modes, atomic update và memory fences.
11. [Oracle Java SE 27 — Arena API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/foreign/Arena.html) và [MemorySegment API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/foreign/MemorySegment.html) — quản lý native memory với lifetime và bounds.
12. [Oracle Java SE 27 — Linker API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/foreign/Linker.html) — downcall/upcall và function descriptors.
13. [Oracle JDK 27 — Restricted Methods](https://docs.oracle.com/en/java/javase/27/core/restricted-methods.html) — native access và các FFM methods có giới hạn.
14. [Oracle Java SE 27 — Base64 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/Base64.html) — encoder/decoder Java SE thay thế helper Base64 nội bộ.
