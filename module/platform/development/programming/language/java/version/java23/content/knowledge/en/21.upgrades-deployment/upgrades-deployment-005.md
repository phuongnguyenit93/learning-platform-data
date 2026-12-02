# Phát hiện API nội bộ và chuyển sang API công khai

Một ứng dụng Java có thể chạy ổn định nhiều năm nhưng vẫn phụ thuộc vào các lớp, field hoặc phương thức bên trong JDK. Những dependency này thường xuất hiện trong thư viện hiệu năng cao, framework, công cụ bytecode, agent, serializer hoặc mã native. Khi nâng JDK, chúng có thể không biên dịch được, bị chặn bởi module system, phát cảnh báo hoặc bị loại bỏ.

Mục tiêu của migration là tìm ra dependency đó, xác định chính xác nó thuộc JDK, API JDK công khai hay thư viện bên thứ ba, rồi thay bằng API có hợp đồng hỗ trợ rõ ràng. Với JDK 27, các lựa chọn quan trọng gồm `VarHandle`, Foreign Function & Memory API, Class-File API, `MethodHandles.Lookup` và các API chuẩn trong Java SE.

## 1. Phân biệt API công khai, API JDK và API nội bộ

Không nên kết luận một API là internal chỉ dựa vào tên package. Cần xem module sở hữu package, package có được export hay không, tài liệu API có công khai hay không và JDK có cam kết hỗ trợ API đó không.

| Nhóm | Ví dụ | Hợp đồng và cách xử lý |
| --- | --- | --- |
| Java SE public API | `java.lang.invoke.VarHandle`, `java.nio.file.Files`, `java.util.Base64` | API chuẩn của Java SE; ưu tiên khi có thể đáp ứng yêu cầu |
| Public JDK-specific API | Một số package được export trong module `jdk.*`, ví dụ `com.sun.management` | Có tài liệu và được JDK cung cấp, nhưng không nhất thiết có trên mọi implementation Java SE; chỉ dùng khi đã chấp nhận phụ thuộc JDK cụ thể |
| JDK internal API | `jdk.internal.*`, các package nội bộ không được export, implementation class của JDK | Không có hợp đồng tương thích công khai; có thể thay đổi hoặc bị loại bỏ giữa các release; phải loại bỏ dependency |
| Critical internal API được giữ để tương thích | `sun.misc.Unsafe` trong module `jdk.unsupported` | Vẫn có thể truy cập trong JDK 27, nhưng không phải API được hỗ trợ; các memory-access methods đã deprecated for removal và có cảnh báo runtime |
| Third-party API | `org.objectweb.asm`, `net.bytebuddy`, `com.google.*` | Không phải JDK internal chỉ vì tên package; kiểm tra version, license, compatibility và tài liệu của nhà cung cấp |

JDK 27 phân biệt Java SE APIs và JDK APIs. Java SE API được định nghĩa trong các module có tên bắt đầu bằng `java`; JDK-specific API nằm trong các module có tên bắt đầu bằng `jdk` và không nhất thiết được cung cấp bởi mọi implementation Java SE. Một JDK-specific API được export và có Javadoc vẫn khác với một implementation detail không được export.

Các package `sun.*`, `jdk.internal.*` và một số `com.sun.*` là dấu hiệu cần kiểm tra. Tuy nhiên, không phải mọi package có tên `com.sun` đều là internal. Hãy dùng module descriptor, Javadoc và kết quả `jdeps` để phân loại thay vì áp dụng quy tắc tên package một cách máy móc.

## 2. Strong encapsulation từ JDK 17

Java Platform Module System được giới thiệu trong JDK 9. Từ JDK 9 đến JDK 16, JDK cho phép một số truy cập reflection không hợp lệ để hỗ trợ migration, đồng thời phát cảnh báo. JEP 403 đưa strong encapsulation thành mặc định trong JDK 17: các package nội bộ của JDK không còn tự động mở cho code bên ngoài.

Hệ quả thường gặp:

- Mã nguồn tham chiếu một type nội bộ không được export có thể không biên dịch được.
- Truy cập tới type hoặc member không được module export có thể thất bại khi liên kết hoặc thực thi.
- Reflection dùng `setAccessible(true)` để truy cập member không public của package `java.*` bị đóng có thể ném `InaccessibleObjectException`.
- Các thư viện cũ có thể chạy trên JDK 8 nhưng thất bại khi chạy trên JDK 17 trở lên.

Strong encapsulation không có nghĩa mọi package `sun.*` đều đã biến mất. Oracle ghi rõ `sun.misc` và `sun.reflect` không bị strong encapsulation giống các package `java.*`; `sun.misc.Unsafe` vẫn hiện diện vì lý do tương thích. Nhưng khả năng truy cập không đồng nghĩa với cam kết hỗ trợ hoặc bảo đảm tồn tại trong tương lai.

### `--illegal-access` đã lỗi thời

Tùy chọn `--illegal-access=permit`, `warn`, `debug` và `deny` thuộc giai đoạn chuyển tiếp JDK 9–16. Từ JDK 17, `--illegal-access` đã obsolete và không mở lại các package nội bộ. Khi chạy JDK 17 trở lên, tùy chọn này chỉ phát cảnh báo và không khôi phục hành vi cũ.

### Phân biệt `--add-exports` và `--add-opens`

Hai tùy chọn sau vẫn tồn tại để hỗ trợ migration có giới hạn:

| Tùy chọn | Cho phép | Không cho phép |
| --- | --- | --- |
| `--add-exports module/package=target` | Code trong target module truy cập các type và member `public` của package được export | Không cấp quyền reflection vào private field hoặc method |
| `--add-opens module/package=target` | Reflection sâu vào member không public của package được mở | Không làm cho package được export ở compile time |

Ví dụ cú pháp:

```bash
# Cho phép code trong module ứng dụng truy cập public types của package.
java '--add-exports=java.base/<internal-package>=com.example.app' -m com.example.app/com.example.Main

# Cho phép reflection sâu từ module ứng dụng vào package.
java '--add-opens=java.base/<package>=com.example.app' -m com.example.app/com.example.Main
```

Các placeholder trên phải được thay bằng module và package thực tế đã xác định. Không sao chép một flag rộng như `ALL-UNNAMED` vào production nếu chưa hiểu tất cả code trên classpath sẽ nhận quyền gì.

`--add-exports` và `--add-opens` chỉ nên là cầu nối tạm thời cho một dependency cũ chưa thể thay ngay. Chúng không biến internal API thành API được hỗ trợ. Khi JDK thay đổi hoặc package bị loại bỏ, ứng dụng vẫn có thể hỏng.

## 3. Dùng `jdeps --jdk-internals` để tìm dependency trong bytecode

`jdeps` là công cụ phân tích dependency của class file, directory và JAR. Trên JDK 27, tùy chọn `--jdk-internals` (viết ngắn `-jdkinternals`) tìm các dependency cấp class tới JDK internal APIs.

Kiểm tra một JAR:

```bash
jdeps --jdk-internals application.jar
```

Kiểm tra cả dependency trên classpath và các dependency được tham chiếu đệ quy:

```bash
jdeps --jdk-internals \
  --recursive \
  --class-path "lib/*" \
  application.jar
```

Nếu JAR là multi-release JAR, chỉ định version cần phân tích:

```bash
jdeps --jdk-internals \
  --multi-release 27 \
  --recursive \
  --class-path "lib/*" \
  application.jar
```

Trên Windows, danh sách nhiều phần tử trong classpath dùng dấu chấm phẩy (`;`); trên Linux/macOS dùng dấu hai chấm (`:`). Đặt đường dẫn có wildcard trong dấu nháy để shell không xử lý sai.

`jdeps` cũng nhận đường dẫn đến class file hoặc thư mục chứa class:

```bash
jdeps --jdk-internals build/classes/java/main
jdeps --jdk-internals build/classes/java/main/com/example/LegacyAdapter.class
```

Kết quả có thể chỉ ra class nội bộ được tham chiếu, JAR hoặc class chứa dependency và đôi khi có gợi ý API thay thế. Ví dụ lịch sử của Oracle là thay `sun.misc.BASE64Encoder` bằng `java.util.Base64`.

### Hiểu giới hạn của jdeps

`jdeps` phân tích dependency có thể nhận diện từ class file. Đây là bước quan trọng nhưng không phải inventory hoàn chỉnh. Nó có thể không phát hiện:

- Reflection tìm class/member bằng chuỗi, ví dụ `Class.forName("jdk.internal...")`.
- `MethodHandles.Lookup`, `privateLookupIn`, `getDeclaredField`, `setAccessible` hoặc `trySetAccessible` được dùng để tìm member động.
- Tên class hoặc method được ghép từ nhiều chuỗi tại runtime.
- Bytecode được sinh sau khi chạy, plugin tải động, agent hoặc code tải từ network.
- Truy cập internal API bên trong native library hoặc qua JNI.
- API không phải internal nhưng đã deprecated for removal, nếu nó không nằm trong nhóm internal mà `jdeps` tìm.

Vì vậy, không được coi báo cáo `jdeps` rỗng là bằng chứng duy nhất rằng ứng dụng không còn dependency rủi ro.

## 4. Quét source code và các đường truy cập động

Kết hợp `jdeps` với tìm kiếm source code, cấu hình build và các thư viện đóng gói. Ví dụ dùng ripgrep:

```bash
rg -n "jdk\.internal\.|sun\.misc\.|sun\.reflect\.|com\.sun\." src test
rg -n "Unsafe|setAccessible|trySetAccessible|privateLookupIn|Class\.forName|getDeclared(Field|Method|Constructor)" src test
rg -n -e "--add-exports|--add-opens|--illegal-access|sun-misc-unsafe-memory-access" .
```

Các pattern chỉ tạo danh sách cần xem xét. Một kết quả `com.sun.*` có thể là API JDK công khai; một tên `Unsafe` có thể nằm trong comment hoặc thư viện bên thứ ba. Hãy mở code và xác định class thực sự được nạp.

Kiểm tra thêm:

- `module-info.java`, `MANIFEST.MF`, file cấu hình launcher và script deploy.
- Maven/Gradle dependency tree, plugin build, annotation processor, code generator và test fixture.
- Java agent, instrumentation agent, profiler, mocking framework, serializer và ORM.
- Service provider configuration trong `META-INF/services`.
- Reflection configuration, native-image metadata hoặc file cấu hình framework.
- Các JAR lồng trong fat JAR, plugin directory và thư viện được tải theo extension mechanism riêng của ứng dụng.

Phân tích cả dependency trực tiếp lẫn dependency bắc cầu. Nếu internal API nằm trong một thư viện bên thứ ba, ưu tiên nâng cấp thư viện lên version đã migrate. Tránh tự sửa bytecode hoặc copy implementation nội bộ của JDK vào ứng dụng.

Có thể bổ sung `jdeprscan` để tìm các API Java SE đã deprecated, đặc biệt những API deprecated for removal:

```bash
jdeprscan --for-removal --class-path "lib/*" application.jar
```

`jdeprscan` và `jdeps --jdk-internals` có phạm vi khác nhau. `jdeprscan` quét các deprecated API được định nghĩa trong Java SE; nó không thay thế việc tìm JDK internal APIs và không báo deprecated API của thư viện bên thứ ba. Dùng hai công cụ như các lớp kiểm tra bổ sung, không gộp kết quả của chúng thành một loại dependency.

## 5. Kiểm tra việc sử dụng `sun.misc.Unsafe` trên JDK 27

`sun.misc.Unsafe` là critical internal API từng được nhiều framework sử dụng để thao tác memory, field offset, atomic update và native memory. Class này vẫn tồn tại trong JDK 27, nhưng không phải API được hỗ trợ cho ứng dụng mới.

Các mốc cần phân biệt:

| JDK | JEP | Thay đổi |
| --- | --- | --- |
| JDK 9 | JEP 193 | Có VarHandle, API chuẩn cho truy cập biến, atomic operation và memory ordering; `sun.misc.BASE64Encoder`/`BASE64Decoder` đã bị loại bỏ, thay bằng `java.util.Base64` |
| JDK 11 | — | `sun.misc.Unsafe.defineClass` đã bị loại bỏ; dùng `MethodHandles.Lookup.defineClass` |
| JDK 15–17 | JEP 371 | Hidden Classes xuất hiện trong JDK 15; `sun.misc.Unsafe.defineAnonymousClass` bị loại bỏ trong JDK 17, thay bằng `Lookup.defineHiddenClass` |
| JDK 17 | JEP 403 | Strong encapsulation trở thành mặc định; một số critical internal API như `sun.misc.Unsafe` vẫn là ngoại lệ |
| JDK 22 | JEP 454 | Foreign Function & Memory API trở thành API ổn định; `Unsafe.shouldBeInitialized` và `ensureClassInitialized` bị loại bỏ; `park`/`unpark`, `getLoadAverage` và các fence methods bị deprecated for removal |
| JDK 23 | JEP 471 | Các memory-access methods của `sun.misc.Unsafe` bị terminally deprecated for removal |
| JDK 24 | JEP 498 | JVM phát cảnh báo runtime khi memory-access methods của `sun.misc.Unsafe` được gọi lần đầu |
| JDK 24 | JEP 472 | Bắt đầu cảnh báo về native access qua JNI; FFM restricted operations cũng chịu native-access restrictions |
| JDK 27 | — | Các phương thức vẫn hiện diện nhưng unsupported/deprecated for removal; launcher cung cấp chế độ `warn`, `debug`, `deny` |

Không nên viết rằng toàn bộ class `sun.misc.Unsafe` đã bị xóa trong JDK 27. Điều được JEP 471 và JEP 498 nhắm tới là các memory-access methods; từng helper method khác có lịch sử deprecation/removal riêng. Cần đọc đúng Javadoc và release notes của method cụ thể thay vì suy rộng trạng thái của toàn bộ class.

### Bật cảnh báo và chế độ deny

JDK 27 có tùy chọn:

```bash
java --sun-misc-unsafe-memory-access=debug -jar application.jar
```

Các giá trị được hỗ trợ:

| Giá trị | Hành vi |
| --- | --- |
| `allow` | Cho phép memory-access methods mà không cảnh báo |
| `warn` | Cho phép và phát cảnh báo ở lần sử dụng đầu tiên; đây là mặc định |
| `debug` | Cho phép, phát cảnh báo kèm stack trace để tìm call site |
| `deny` | Từ chối memory-access methods bằng `UnsupportedOperationException` mỗi khi được gọi |

Sau khi xử lý các cảnh báo, chạy test suite với chế độ deny:

```bash
java --sun-misc-unsafe-memory-access=deny -jar application.jar
```

Chế độ deny là phép thử migration mạnh, hữu ích trong CI hoặc staging. Nó chỉ kiểm tra nhóm memory-access methods được tùy chọn này điều khiển; không thay thế `jdeps`, source scan hoặc test reflection. Không dùng `allow` làm giải pháp lâu dài chỉ để che cảnh báo.

## 6. Chọn API thay thế theo mục đích, không theo tên method

`Unsafe` tập hợp nhiều khả năng ở mức thấp. Không có một API duy nhất thay thế tất cả. Hãy xác định thao tác thật sự cần làm rồi chọn API phù hợp.

| Nhu cầu cũ | API được hỗ trợ nên xem xét | Lưu ý migration |
| --- | --- | --- |
| Đọc/ghi field hoặc phần tử array bằng offset | `VarHandle` | Dùng handle có kiểu và coordinate rõ ràng; không tính offset byte thủ công |
| Volatile read/write, CAS, compare-and-exchange, atomic add | `VarHandle` hoặc `java.util.concurrent.atomic` | Chọn access mode đúng memory semantics; không thay CAS bằng cặp get/set |
| Memory fence | Các fence methods của `VarHandle` | Chọn `acquireFence`, `releaseFence`, `fullFence`, `loadLoadFence` hoặc `storeStoreFence` theo ordering thực sự cần; không ánh xạ chỉ theo tên |
| Cấp phát, đọc/ghi, copy hoặc giải phóng native memory | FFM: `Arena`, `MemorySegment`, `ValueLayout` | Quản lý lifetime, bounds, alignment và thread access |
| Gọi hàm native | FFM: `Linker`, `SymbolLookup`, `FunctionDescriptor`, `MethodHandle` | Phải kiểm tra ABI, native library và native-access restrictions |
| Đọc, sinh hoặc biến đổi class file | Class-File API (`java.lang.classfile`) | API chuẩn từ JDK 24; không dùng `jdk.internal.org.objectweb.asm` |
| Định nghĩa class trong runtime package | `MethodHandles.Lookup.defineClass` | Lookup cần quyền PACKAGE; class bytes phải cùng package |
| Tạo helper class không cần tên binary thông thường | `MethodHandles.Lookup.defineHiddenClass` | Chỉ phù hợp hidden-class semantics; không phải thay thế tổng quát cho mọi ClassLoader |
| Khởi tạo class | `MethodHandles.Lookup.ensureInitialized` | Cần lookup có quyền truy cập class |
| Park/unpark thread | `LockSupport.park` và `LockSupport.unpark` | Phải kiểm tra điều kiện trong loop vì park có thể return spuriously |
| Base64 | `java.util.Base64` | API chuẩn từ Java 8 |
| Tạo instance theo constructor | Constructor, factory hoặc `MethodHandles.Lookup.findConstructor` | Không có thay thế tổng quát an toàn cho việc cố ý bỏ qua constructor |

## 7. Dùng VarHandle cho truy cập field và atomic operation

VarHandle được giới thiệu từ JDK 9 theo JEP 193. Nó là reference có kiểu mạnh tới field, array element hoặc thành phần của một cấu trúc dữ liệu ngoài heap. Các access mode bao gồm plain, opaque, acquire/release, volatile, compare-and-set, compare-and-exchange và numeric/bitwise atomic update.

Ví dụ thay việc lấy object field offset và cập nhật bằng Unsafe:

```java
import java.lang.invoke.MethodHandles;
import java.lang.invoke.VarHandle;

final class Counter {
    private int value;

    private static final VarHandle VALUE;

    static {
        try {
            VALUE = MethodHandles.lookup().findVarHandle(
                Counter.class, "value", int.class
            );
        } catch (ReflectiveOperationException e) {
            throw new ExceptionInInitializerError(e);
        }
    }

    int incrementAndGet() {
        return (int) VALUE.getAndAdd(this, 1) + 1;
    }

    int readVolatile() {
        return (int) VALUE.getVolatile(this);
    }
}
```

`VarHandle` loại bỏ việc lưu và truyền raw object offset. Kiểu field và tọa độ truy cập được kiểm tra thông qua access mode type. Với field `private`, tạo handle trong class có quyền truy cập phù hợp rồi giữ handle ở phạm vi tin cậy; không phát tán handle có quyền đọc/ghi private field cho code không tin cậy.

Nếu chỉ cần counter hoặc reference atomics thông thường, `AtomicInteger`, `AtomicLong`, `AtomicReference` và các lớp trong `java.util.concurrent.atomic` thường dễ đọc hơn. Dùng VarHandle khi cần truy cập trực tiếp field/array, điều khiển memory ordering hoặc xây dựng cấu trúc dữ liệu cấp thấp.

### Không thay raw offset bằng một con số khác

`Unsafe.objectFieldOffset`, `arrayBaseOffset` và `arrayIndexScale` thường được dùng để tự tính vị trí dữ liệu. Với Java heap, hãy thao tác qua field, array hoặc VarHandle. JVM có thể thay đổi object layout, compressed references và cách bố trí dữ liệu; raw offset không phải hợp đồng ổn định của Java object model.

## 8. Dùng Foreign Function & Memory API cho native memory

FFM API ổn định từ JDK 22 theo JEP 454. Hai abstraction quan trọng là:

- `MemorySegment`: biểu diễn vùng nhớ liên tục, có thể nằm trong Java heap hoặc ngoài heap.
- `Arena`: quản lý lifetime và khả năng truy cập theo thread của native memory segment.

Ví dụ cấp phát native memory, đọc/ghi và giải phóng tự động:

```java
import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;

public class NativeMemoryExample {
    public static void main(String[] args) {
        try (Arena arena = Arena.ofConfined()) {
            MemorySegment segment = arena.allocate(ValueLayout.JAVA_LONG);

            segment.set(ValueLayout.JAVA_LONG, 0, 42L);
            long value = segment.get(ValueLayout.JAVA_LONG, 0);

            System.out.println(value);
        }
        // Arena đóng: segment hết hiệu lực và vùng native memory được giải phóng.
    }
}
```

`Arena.ofConfined()` giới hạn truy cập segment vào thread sở hữu arena. Nếu cần chia sẻ segment giữa nhiều thread, chọn shared arena và thiết kế đồng bộ phù hợp. Không dùng global arena cho allocation cần giải phóng có thời hạn vì vùng nhớ của global arena không được giải phóng.

FFM cung cấp spatial safety (kiểm tra truy cập ngoài bounds) và temporal safety (không cho truy cập segment sau khi arena đã đóng). Đây là khác biệt quan trọng so với raw pointer và native address của Unsafe. Tuy vậy, FFM không tự làm cho mọi thuật toán native an toàn: phải chọn đúng layout, alignment, byte order, ABI và lifetime.

### Copy và gọi hàm native

`MemorySegment.copyFrom(...)` hoặc các overload `MemorySegment.copy(...)` xử lý bulk copy giữa các segment. `Linker`, `SymbolLookup` và `FunctionDescriptor` cho phép liên kết foreign function và gọi qua `MethodHandle`, thay vì phải viết JNI cho các trường hợp phù hợp.

Khi gọi native function hoặc dùng restricted FFM operations, cần tuân thủ native-access restrictions của JDK 27. Bật native access cho đúng module triển khai, rồi chạy test với chế độ deny để phát hiện module còn truy cập native không được cấp quyền:

```bash
java \
  --enable-native-access=com.example.app \
  --illegal-native-access=deny \
  -m com.example.app/com.example.Main
```

`--illegal-native-access=warn` là mặc định của JDK 27; `deny` ném `IllegalCallerException` cho native access không được cho phép. Không dùng `ALL-UNNAMED` nếu chỉ một module cần quyền. Đây là kiểm tra native access riêng, không thay cho `--sun-misc-unsafe-memory-access=deny`.

## 9. Dùng Class-File API thay cho implementation nội bộ

Một số framework từng dùng `jdk.internal.org.objectweb.asm` hoặc các class nội bộ khác để parse, sinh hay biến đổi bytecode. Đây là implementation detail của JDK và không phải ASM public API.

Class-File API trong package `java.lang.classfile` được chuẩn hóa từ JDK 24 theo JEP 484. Trên JDK 27, API công khai hỗ trợ parse, generate và transform class file. Ví dụ đọc class bytes thành model:

```java
import java.lang.classfile.ClassFile;
import java.lang.classfile.ClassModel;
import java.nio.file.Files;
import java.nio.file.Path;

byte[] bytes = Files.readAllBytes(Path.of("Example.class"));
ClassModel model = ClassFile.of().parse(bytes);

System.out.println(model.thisClass().asInternalName());
System.out.println("Methods: " + model.methods().size());
```

API mô hình hóa class, field, method, attributes và bytecode dưới dạng immutable models/elements. Parsing lazy, nên chỉ những phần được truy cập mới cần giải mã. Class-File API phù hợp khi muốn xây dựng công cụ phân tích hoặc biến đổi class file mà không phụ thuộc implementation nội bộ của JDK.

Phân biệt hai nhiệm vụ:

- **Class-File API** đọc, sinh hoặc biến đổi bytecode.
- **`MethodHandles.Lookup.defineClass` / `defineHiddenClass`** định nghĩa class trong JVM từ class bytes.

Nếu framework cần tạo class thông thường trong cùng runtime package, `Lookup.defineClass` có thể phù hợp. Nếu cần helper class không được tìm theo binary name thông thường, xem `defineHiddenClass`. Các API này có điều kiện quyền truy cập và semantics riêng; không phải drop-in replacement cho mọi cách dùng `Unsafe.defineClass` hoặc anonymous class.

Nếu ứng dụng đang dùng thư viện ASM bên thứ ba (`org.objectweb.asm`), đó là dependency riêng, không phải JDK internal API. Có thể tiếp tục dùng version được nhà cung cấp hỗ trợ, hoặc chuyển sang Class-File API khi tính năng và hệ sinh thái đáp ứng yêu cầu.

## 10. Các standard API thay thế khác

Không phải mọi dependency internal đều cần VarHandle, FFM hoặc Class-File API. Nhiều API chuẩn đã có sẵn:

| API nội bộ/cũ | API chuẩn nên dùng | Ghi chú |
| --- | --- | --- |
| `sun.misc.BASE64Encoder` / `BASE64Decoder` | `java.util.Base64` | Có encoder/decoder cho basic, URL và MIME |
| `Unsafe.park` / `Unsafe.unpark` (deprecated for removal từ JDK 22) | `LockSupport.park` / `LockSupport.unpark` | Dùng trong synchronization primitive; phải lặp kiểm tra điều kiện sau `park` |
| `Unsafe.loadFence`, `storeFence`, `fullFence` (deprecated for removal từ JDK 22) | Các fence methods của `VarHandle` | Chọn `acquireFence`, `releaseFence`, `fullFence`, `loadLoadFence` hoặc `storeStoreFence` sau khi đối chiếu ordering; ưu tiên access mode acquire/release nếu phù hợp |
| `Unsafe.ensureClassInitialized` (đã bị loại bỏ JDK 22) | `MethodHandles.Lookup.ensureInitialized` | Cần lookup có quyền truy cập class |
| `Unsafe.defineClass` (đã bị loại bỏ JDK 11) | `MethodHandles.Lookup.defineClass` hoặc class loader có chủ đích | Lookup cần PACKAGE access và class bytes cùng package |
| `Unsafe.defineAnonymousClass` (đã bị loại bỏ JDK 17) | `MethodHandles.Lookup.defineHiddenClass` | Hidden class không có binary name thông thường; cần xem xét unloading và nest access |
| `sun.misc.BASE64Encoder` / `BASE64Decoder` (đã bị loại bỏ JDK 9) | `java.util.Base64` | Dùng encoder/decoder basic, URL hoặc MIME theo định dạng cần thiết |
| `Unsafe.getLoadAverage` (deprecated for removal từ JDK 22) | `OperatingSystemMXBean.getSystemLoadAverage()` | Giá trị có thể là số âm nếu hệ điều hành không cung cấp load average |

Một số thao tác không có replacement tương đương hoàn toàn. Ví dụ `Unsafe.allocateInstance` cố ý tạo object mà không chạy constructor. Không nên thay bằng reflection hoặc method handle rồi tiếp tục bỏ qua invariant của object. Hãy sửa thiết kế để dùng constructor, factory, builder hoặc một abstraction serialization được hỗ trợ. Nếu thật sự cần semantics đặc biệt, cần chứng minh tính đúng đắn và đánh giá lại kiến trúc thay vì tìm một API nội bộ khác.

## 11. Không nhầm JDK internal API với third-party library

Ví dụ `org.objectweb.asm` là thư viện ASM độc lập; `net.bytebuddy` là thư viện Byte Buddy. Chúng không phải internal API chỉ vì làm việc với bytecode hoặc reflection. Ngược lại, `jdk.internal.org.objectweb.asm` là bản ASM được đóng gói bên trong JDK và không có hợp đồng công khai.

Khi phát hiện dependency:

1. Xác định class đến từ JDK module, application module hay JAR bên thứ ba.
2. Xem package có được export trong module descriptor hay không.
3. Kiểm tra Javadoc và chính sách tương thích của nhà cung cấp.
4. Với thư viện bên thứ ba, kiểm tra release notes và version hỗ trợ JDK 27.
5. Với internal JDK API, loại bỏ dependency hoặc chuyển sang API công khai tương ứng.

Không thay một internal dependency bằng một thư viện bên thứ ba mà không đánh giá license, security update, support lifecycle và compatibility. Mục tiêu là có hợp đồng rõ ràng, không phải chỉ đổi tên package.

## 12. Kế hoạch migration theo inventory

Tạo một inventory có thể theo dõi từng phát hiện:

| Trường | Nội dung cần ghi |
| --- | --- |
| Dependency | Class, method, field hoặc package bị sử dụng |
| Origin | Module JDK, application code hay third-party artifact |
| Detection | `jdeps`, source scan, reflection scan, runtime warning hoặc test |
| Caller | Class/call site và feature đang cần dependency đó |
| Risk | Compile failure, runtime access failure, deprecation/removal, behavior change |
| Replacement | VarHandle, FFM, Class-File API, MethodHandles hoặc API chuẩn khác |
| Owner | Team hoặc vendor chịu trách nhiệm thay đổi |
| Target version | Version thư viện/JDK có migration |
| Verification | Unit/integration tests, JDK 27 runtime và deny-mode result |
| Temporary flags | `--add-exports`, `--add-opens` hoặc Unsafe warning mode còn cần không |
| Status | Open, in progress, migrated, verified hoặc exception có thời hạn |

Ưu tiên các dependency:

- Đã bị loại bỏ hoặc không biên dịch trên JDK 27.
- Đang phát cảnh báo deprecated for removal.
- Được sử dụng trong code chạy ở startup, serialization, class loading hoặc concurrency.
- Xuất hiện trong thư viện phổ biến ảnh hưởng nhiều module.
- Chỉ có thể chạy nhờ `--add-exports` hoặc `--add-opens` rộng.

Nếu dependency nằm trong third-party library, cập nhật thư viện trước khi tự viết workaround. Nếu nhà cung cấp chưa có version tương thích, ghi nhận blocker, pin version hiện tại và flag hẹp như giải pháp chuyển tiếp có thời hạn.

## 13. Kiểm thử sau khi thay API

Thay API low-level có thể làm thay đổi memory ordering, object lifetime, class loading hoặc native behavior. Không chỉ kiểm tra compile thành công.

### Kiểm thử truy cập field và atomic operation

- Kiểm tra kết quả đọc/ghi, CAS thành công/thất bại và contention giữa nhiều thread.
- Xác nhận access mode tương ứng với volatile/acquire/release semantics cũ.
- Kiểm tra array bounds, primitive/reference type và visibility giữa producer/consumer.
- Không so sánh chỉ bằng benchmark; test tính đúng trước, đo hiệu năng sau.

### Kiểm thử FFM/native memory

- Kiểm tra bounds, alignment, byte order và layout.
- Kiểm tra segment không được dùng sau khi arena đóng.
- Kiểm tra confined/shared arena đúng với thread access.
- Kiểm tra native library trên từng OS/architecture được hỗ trợ.
- Chạy test với native-access warnings để xác định restricted operation và module cần quyền.

### Kiểm thử class generation

- Parse, transform và verify class file được sinh.
- Chạy class được định nghĩa trong class loader/module mục tiêu.
- Kiểm tra package, nestmate, hidden class visibility, linkage và unloading nếu framework phụ thuộc các hành vi đó.
- Kiểm tra bytecode trên JDK mục tiêu và class-file version phù hợp.

## 14. Quy trình rollout và ngăn dependency quay lại

1. Chạy ứng dụng và test suite trên JDK 27 trước khi sửa để thu thập lỗi và warning baseline.
2. Chạy `jdeps --jdk-internals` trên ứng dụng, thư viện trực tiếp và dependency bắc cầu.
3. Quét source, build files, reflection paths, agents, plugins và generated code.
4. Phân loại từng kết quả: Java SE public, JDK-specific public, JDK internal, Unsafe memory method hoặc third-party API.
5. Cập nhật third-party libraries trước; sau đó thay các dependency trong source code theo use case.
6. Chạy unit, integration, serialization, concurrency, startup và native tests.
7. Chạy JDK 27 với `--sun-misc-unsafe-memory-access=debug`; sau đó dùng `deny` trong CI/staging để xác nhận không còn memory-access method của Unsafe.
8. Gỡ dần `--add-exports` và `--add-opens`; xác nhận ứng dụng chạy được với module encapsulation mặc định.
9. Kiểm tra trên các OS, architecture và JDK vendor nằm trong support matrix.
10. Lưu inventory, JDK build, dependency versions, test results và flags cuối cùng.

Để ngăn regression, thêm một CI job chạy `jdeps --jdk-internals` trên artifact release và fail nếu xuất hiện dependency mới chưa được review. Giữ source scan cho reflection/dynamic lookup và runtime test với Unsafe deny. Khi nâng JDK hoặc thư viện lớn, chạy lại inventory thay vì dựa vào kết quả của lần migration trước.

## 15. Checklist hoàn tất migration

- [ ] Đã phân loại mọi kết quả `jdeps` theo origin và mức hỗ trợ.
- [ ] Đã rà source code, reflection, method handles, agent và code generation.
- [ ] Đã kiểm tra cả dependency trực tiếp và bắc cầu.
- [ ] Đã nâng cấp hoặc thay thư viện dùng JDK internal API.
- [ ] Đã thay Unsafe memory access bằng VarHandle hoặc FFM phù hợp.
- [ ] Đã thay bytecode tooling nội bộ bằng Class-File API hoặc thư viện bên thứ ba được hỗ trợ.
- [ ] Đã xem xét các standard APIs như `Base64`, `LockSupport`, `MethodHandles.Lookup`.
- [ ] Đã chạy test trên JDK 27 với Unsafe `debug` và `deny`.
- [ ] Đã loại bỏ các `--add-exports`/`--add-opens` không còn cần.
- [ ] Đã xác nhận không phụ thuộc `--illegal-access`.
- [ ] Đã kiểm tra behavior, concurrency, native memory, class loading và performance.
- [ ] Đã ghi inventory, exception còn lại, owner và thời hạn xử lý.

Migration khỏi JDK internal APIs không chỉ là sửa một import để code biên dịch lại. Cần xác định chính xác contract mà code cũ đang dựa vào, chọn API công khai có semantics tương ứng và kiểm tra hành vi trên runtime mục tiêu. JDK 27 đã cung cấp các lựa chọn trưởng thành như VarHandle, FFM và Class-File API; dùng chúng cùng các standard APIs giúp giảm rủi ro khi tiếp tục nâng cấp JDK.

## Tài liệu tham khảo

- [Preparing for Migration — Oracle JDK 27](https://docs.oracle.com/en/java/javase/27/migrate/preparing-migration.html) — quy trình migration, nâng cấp third-party libraries và chạy `jdeps`.
- [Migrating from JDK 8 to Later JDK Releases — Oracle JDK 27](https://docs.oracle.com/en/java/javase/27/migrate/migrating-from-jdk-8-later-jdk-releases.html) — strong encapsulation, `--add-exports`, `--add-opens` và kế hoạch loại bỏ Unsafe.
- [The `jdeps` Command — Oracle JDK 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jdeps.html) — `--jdk-internals`, classpath, module path, multi-release JAR và recursive analysis.
- [The `jdeprscan` Command — Oracle JDK 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jdeprscan.html) — quét deprecated Java SE APIs và `--for-removal`.
- [The `java` Command — Oracle JDK 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html) — Unsafe memory-access modes, `--enable-native-access` và `--illegal-native-access`.
- [VarHandle — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/invoke/VarHandle.html) — access modes, atomic operations, fences và memory ordering.
- [Foreign Function & Memory API — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/foreign/package-summary.html) — MemorySegment, Arena, Linker, foreign memory và foreign functions.
- [MemorySegment — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/foreign/MemorySegment.html) — bounds, lifetime, access operations và copy.
- [Arena — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/foreign/Arena.html) — lifetime, confined/shared access và deallocation.
- [Class-File API — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/classfile/package-summary.html) — parse, generate và transform class files.
- [MethodHandles.Lookup — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/invoke/MethodHandles.Lookup.html) — defineClass, defineHiddenClass và ensureInitialized.
- [LockSupport — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/locks/LockSupport.html) — park/unpark và synchronization semantics.
- [JEP 403: Strongly Encapsulate JDK Internals by Default](https://openjdk.org/jeps/403) — strong encapsulation từ JDK 17.
- [JEP 471: Deprecate the Memory-Access Methods in sun.misc.Unsafe for Removal](https://openjdk.org/jeps/471) — deprecated for removal từ JDK 23.
- [JEP 498: Warn upon Use of Memory-Access Methods in sun.misc.Unsafe](https://openjdk.org/jeps/498) — cảnh báo runtime từ JDK 24.
- [JEP 472: Prepare to Restrict the Use of JNI](https://openjdk.org/jeps/472) — cảnh báo và lộ trình giới hạn native access.
- [JEP 193: Variable Handles](https://openjdk.org/jeps/193) — VarHandle từ JDK 9.
- [JEP 454: Foreign Function & Memory API](https://openjdk.org/jeps/454) — FFM API ổn định từ JDK 22.
- [JEP 484: Class-File API](https://openjdk.org/jeps/484) — Class-File API ổn định từ JDK 24.
- [JEP 371: Hidden Classes](https://openjdk.org/jeps/371) — hidden classes và dynamic class generation.
