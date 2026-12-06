# Phân biệt JNI, thư viện cầu nối và API truy cập native chuẩn

## Mục tiêu bài học

Java có thể gọi mã C/C++ và thư viện hệ thống để tận dụng thư viện hiện có, tương tác với thiết bị hoặc thực hiện công việc mà Java API không cung cấp trực tiếp. Có nhiều cách kết nối Java với mã native, nhưng chúng khác nhau về mức độ kiểm soát, tính portable, chi phí runtime và cách quản lý bộ nhớ.

Ba nhóm thường được nhắc đến là:

- **JNI (Java Native Interface):** giao diện native chuẩn của nền tảng Java, cho phép mã native gọi vào JVM và Java gọi sang native code.
- **Thư viện cầu nối (bridge/FFI libraries):** thư viện như JNA hoặc JNR-FFI giúp ánh xạ lời gọi Java sang hàm native, giảm lượng mã JNI phải viết và biên dịch.
- **Foreign Function & Memory API (FFM):** API chuẩn trong Java SE để gọi hàm native và thao tác vùng nhớ ngoài heap bằng các abstraction như `Linker`, `SymbolLookup`, `FunctionDescriptor`, `MemorySegment` và `Arena`.

Không có lựa chọn nào tốt nhất cho mọi trường hợp. JNI phù hợp khi cần kiểm soát sâu và tích hợp native phức tạp; bridge library phù hợp khi muốn gọi thư viện C với ít mã glue; FFM là lựa chọn chuẩn hiện đại cho downcall/upcall và native memory trên JDK hỗ trợ.

Bài học này giúp bạn chọn đúng cơ chế và tránh các lỗi phổ biến như sai ABI, giải phóng pointer sai vòng đời, rò rỉ JNI reference, crash do native memory corruption hoặc phụ thuộc vào một bridge không có trong Java SE.

Sau bài học, bạn có thể:

- Giải thích vai trò và ranh giới của JNI, bridge library và FFM.
- Phân biệt downcall và upcall.
- Hiểu ABI, calling convention, native symbol và data layout.
- Viết một JNI method đơn giản và hiểu cách tạo header.
- Mô tả cách JNA/JNR-FFI ánh xạ Java interface sang native function.
- Dùng `Linker`, `SymbolLookup`, `FunctionDescriptor` và `Arena` để gọi C function với FFM.
- Chọn API phù hợp theo độ phức tạp, hiệu năng, khả năng portable và lifecycle.
- Quản lý native memory, thread, callback và exception an toàn.
- Chẩn đoán lỗi native bằng JVM log, core dump, debugger và profiler.

## 1. Ba cách kết nối Java với native code

### 1.1. JNI: giao diện native của Java

JNI là một phần của nền tảng Java. Nó định nghĩa quy tắc để native code truy cập JVM, gọi Java method, đọc/ghi field, tạo object, quản lý reference và trao đổi dữ liệu.

Java khai báo native method bằng từ khóa `native`. Phần triển khai được viết bằng ngôn ngữ native, thường là C hoặc C++, rồi biên dịch thành shared library phù hợp với OS và CPU architecture.

JNI cung cấp khả năng kiểm soát sâu nhưng có nhiều chi tiết cần xử lý:

- JNI types và mapping giữa Java/native types.
- `JNIEnv` và `JavaVM`.
- Local, global và weak global references.
- Exception pending và exception propagation.
- Thread attach/detach.
- String/array access và release mode.
- Native library loading và symbol naming.
- Memory ownership và ABI.

### 1.2. Bridge library: lớp cầu nối

Bridge library là thư viện Java hoặc runtime hỗ trợ ánh xạ lời gọi Java sang native function. Thay vì viết JNI implementation cho từng method, lập trình viên mô tả function signature, struct hoặc interface; thư viện xử lý phần lớn việc tìm symbol, chuyển kiểu và gọi native ABI.

Một số ví dụ:

- **JNA (Java Native Access):** ánh xạ Java interface và type mapping sang native library.
- **JNR-FFI:** cung cấp FFI dựa trên interface/signature, thường được dùng để gọi C library mà không viết JNI wrapper riêng.
- Một số framework có native binding riêng cho codec, database, networking hoặc cryptography.

Bridge library không phải API được Java SE bảo đảm. Nó là dependency bên ngoài, có version, platform support và runtime implementation riêng. Bridge thường dựa vào JNI, libffi hoặc cơ chế native runtime khác ở bên dưới; chi tiết tùy thư viện.

### 1.3. FFM: API native chuẩn trong Java

Foreign Function & Memory API (FFM) là API của Java SE để gọi foreign function và thao tác foreign memory. API được hoàn thiện trong JDK 22 theo JEP 454.

FFM cung cấp abstraction tường minh:

- `Linker`: tạo method handle gọi theo native ABI.
- `SymbolLookup`: tìm symbol trong thư viện native hoặc symbol scope.
- `FunctionDescriptor`: mô tả kiểu tham số và kiểu trả về của native function.
- `MemorySegment`: biểu diễn vùng memory với kích thước và scope.
- `Arena`: quản lý vòng đời của một hoặc nhiều segment.
- `MemoryLayout`: mô tả layout và alignment của dữ liệu.

FFM thuộc Java SE ở các JDK có API này, nhưng vẫn cần native library đúng OS/architecture và ABI tương thích. API chuẩn không làm cho mã native trở nên portable tự động.

## 2. Downcall và upcall

Hai hướng gọi cần phân biệt:

- **Downcall:** Java gọi một hàm native, ví dụ gọi `compress()` trong thư viện C.
- **Upcall:** native code gọi ngược vào Java, ví dụ thư viện C gọi callback Java khi một sự kiện hoàn tất.

~~~mermaid
flowchart LR
    J["Java application"] -->|"Downcall"| N["Native function / C library"]
    N -->|"Upcall / callback"| J
    J -->|"FFM, JNI hoặc bridge"| N
~~~

JNI hỗ trợ cả hai hướng. JNA/JNR-FFI có cơ chế callback tùy thư viện. FFM cung cấp downcall handle và upcall stub để native code có thể gọi một Java method handle theo ABI được mô tả.

### 2.1. Ví dụ downcall

Một Java service gọi hàm `add(int, int)` trong thư viện C:

~~~c
int add(int left, int right) {
    return left + right;
}
~~~

Java có thể gọi qua JNI, JNA/JNR-FFI hoặc FFM. Phần C function vẫn có cùng ý nghĩa, nhưng cách khai báo signature, tải thư viện và chuyển dữ liệu khác nhau.

### 2.2. Ví dụ upcall

Một native library nhận function pointer callback:

~~~c
typedef void (*event_callback)(int code);

void register_callback(event_callback callback);
~~~

Java cần cung cấp một callback tương thích với ABI native. Callback có thể được gọi từ một native thread khác với thread đã đăng ký. Vì vậy phải xác định rõ thread attachment, concurrency, exception handling và thời điểm callback hết hiệu lực.

Không giữ function pointer hoặc callback handle sau khi Java-side arena/library scope đã đóng. Với FFM, upcall stub phải sống ít nhất bằng thời gian native code có thể gọi nó.

## 3. So sánh tổng quan

| Tiêu chí | JNI | Bridge library (JNA/JNR-FFI) | FFM |
|---|---|---|---|
| Chuẩn Java SE | Có | Không; dependency ngoài | Có từ JDK 22 |
| Native wrapper | Tự viết C/C++ | Thường không cần viết wrapper cho API được hỗ trợ | Thường không cần JNI wrapper |
| Khai báo function | Native method và JNI signature | Java interface/annotation/signature | `FunctionDescriptor` và `MethodHandle` |
| Tìm symbol | Native implementation / dynamic loading | Bridge xử lý theo API thư viện | `SymbolLookup` |
| Native memory | Tự quản lý qua JNI/C allocator hoặc API khác | Có mapping/wrapper, lifecycle tùy thư viện | `MemorySegment` và `Arena` |
| Callback | JNI callback qua `JNIEnv` | Cơ chế callback riêng của bridge | Upcall stub |
| Kiểm soát thấp tầng | Rất cao | Phụ thuộc abstraction của thư viện | Cao, với API tường minh |
| Độ phức tạp ban đầu | Cao | Thấp đến vừa | Vừa |
| Hiệu năng | Có thể tối ưu sát use case | Có chi phí mapping/dispatch tùy bridge | Có thể tối ưu tốt; phải benchmark |
| Portability | Phải build native library theo platform | Bridge có thể hỗ trợ nhiều platform nhưng phụ thuộc package | API portable, native ABI/library vẫn phụ thuộc platform |
| Phụ thuộc runtime | JNI/JVM và native binary | JVM, bridge jar và native runtime dependencies nếu có | JDK có FFM và native library |
| Phù hợp | Native integration phức tạp, wrapper riêng | Gọi C library phổ biến nhanh, giảm glue code | API chuẩn hiện đại, FFI và memory lifecycle rõ |

Không nên chọn theo bảng mà không đo. Bridge library có thể đủ nhanh cho một binding đơn giản; JNI có thể cần thiết cho callback phức tạp hoặc tận dụng API JVM sâu; FFM có thể giảm lượng glue code nhưng vẫn yêu cầu hiểu ABI và memory lifetime.

## 4. ABI, symbol và data layout

Dù dùng JNI, bridge hay FFM, lời gọi native phải tuân thủ Application Binary Interface (ABI) của platform.

ABI quy định các chi tiết như:

- C calling convention và cách truyền tham số.
- Cách trả kết quả.
- Register và stack usage.
- Kích thước, alignment và padding của kiểu dữ liệu.
- Tên symbol được export.
- Quy tắc tương tác giữa compiler và runtime.

### 4.1. Kiểu dữ liệu không tự động tương đương

Java `long` là số nguyên 64-bit có dấu. C `long` có thể là 32-bit trên một số ABI Windows và 64-bit trên nhiều ABI Unix 64-bit. Vì vậy không nên map C `long` sang Java `long` chỉ dựa trên tên.

Tương tự:

- C `size_t` có kích thước phụ thuộc kiến trúc.
- C `char` có signedness phụ thuộc compiler/platform.
- C `wchar_t` có kích thước khác nhau giữa platform.
- C `struct` có padding/alignment theo ABI.
- C enum có representation phụ thuộc compiler/options.

Dùng kiểu canonical của FFM hoặc mapping được bridge/JNI quy định. Khi có struct, kiểm tra `sizeof`, `alignof`, `offsetof` phía C và layout tương ứng phía Java.

### 4.2. Native symbol

Symbol phải tồn tại và được export trong thư viện. Một số lỗi phổ biến:

- Tên library sai hoặc không nằm trong search path.
- Symbol bị đổi tên do C++ name mangling.
- Function không được export.
- Gọi nhầm phiên bản thư viện.
- Symbol có mặt nhưng signature/ABI không tương thích.

Với C++ library, thường cần một C-compatible wrapper dùng `extern "C"` để tránh name mangling khi muốn lookup theo tên C ổn định.

### 4.3. Struct layout

Một struct C:

~~~c
struct Point {
    int x;
    int y;
};
~~~

không nên được map bằng cách đoán offset. Padding và alignment có thể thay đổi theo ABI. FFM cung cấp `MemoryLayout` để mô tả struct, sequence và padding; JNA/JNR-FFI có mapping structure riêng; JNI có thể đọc/ghi field hoặc nhận buffer theo một layout đã thỏa thuận.

Nếu hai phía không đồng nhất layout, lỗi có thể biểu hiện thành số liệu sai, ghi đè memory hoặc crash.

## 5. JNI thực hành: khai báo và triển khai native method

### 5.1. Java declaration

Ví dụ class có native method cộng hai số:

~~~java
package com.example;

public final class NativeMath {
    static {
        System.loadLibrary("nativemath");
    }

    private NativeMath() {}

    public static native int add(int left, int right);

    public static void main(String[] args) {
        System.out.println(add(20, 22));
    }
}
~~~

`System.loadLibrary("nativemath")` yêu cầu JVM tải thư viện theo quy tắc đặt tên/search path của platform. Ví dụ file có thể là `nativemath.dll`, `libnativemath.so` hoặc `libnativemath.dylib`.

### 5.2. Sinh JNI header

Dùng `javac -h` để sinh header theo đúng tên package, class và method:

~~~bash
javac -h native -d out src/com/example/NativeMath.java
~~~

Header sinh ra chứa prototype JNI với tên symbol và kiểu tham số tương ứng. Ưu tiên dùng header sinh bởi compiler thay vì tự đoán tên JNI function.

### 5.3. C implementation

Ví dụ triển khai:

~~~c
#include "com_example_NativeMath.h"

JNIEXPORT jint JNICALL
Java_com_example_NativeMath_add(JNIEnv *env, jclass clazz,
                                jint left, jint right) {
    return left + right;
}
~~~

- `JNIEXPORT` và `JNICALL` cung cấp macro theo platform.
- `JNIEnv *env` là interface JNI của thread hiện tại.
- `jclass clazz` là class truyền vào vì method là static.
- `jint` tương ứng Java `int`.

Native function không được giữ `JNIEnv*` để dùng từ thread khác. `JNIEnv` gắn với thread hiện tại; nếu native code tạo thread riêng, thread đó cần attach vào JVM và lấy `JNIEnv` riêng.

### 5.4. Biên dịch và nạp library

Lệnh compiler cụ thể phụ thuộc OS, compiler toolchain, JDK include directory và architecture. Cần include thư mục `include` của JDK cùng thư mục platform tương ứng, rồi tạo shared library đúng tên và ABI.

Sau khi build, đặt library trong native library search path hoặc dùng `System.load(absolutePath)` trong cấu hình deployment có kiểm soát.

Nếu library không được tìm thấy, lỗi thường là `UnsatisfiedLinkError`. Nếu library được tìm thấy nhưng thiếu symbol hoặc ABI sai, lỗi có thể xảy ra khi resolve method hoặc khi native function được gọi.

## 6. JNI reference và exception

JNI không cho phép xem Java object như raw C pointer. Native code truy cập object qua JNI references và API.

### 6.1. Local reference

Local reference thường chỉ hợp lệ trong native call hiện tại và được JVM thu hồi khi native method kết thúc. Nếu một native method chạy vòng lặp dài và tạo rất nhiều local reference, hãy xóa reference theo từng batch bằng `DeleteLocalRef` hoặc dùng local frame APIs.

### 6.2. Global và weak global reference

- `NewGlobalRef` tạo global reference giữ object reachable cho đến khi gọi `DeleteGlobalRef`.
- `NewWeakGlobalRef` tạo weak global reference, không ngăn GC thu hồi object.
- Cần quản lý cleanup và đồng bộ access khi nhiều thread dùng cùng reference.

Quên xóa global reference có thể giữ cả object graph Java lâu dài, tạo heap retention dù native memory không tăng.

### 6.3. Pending exception

Một số JNI operation có thể làm Java exception pending. Native code cần kiểm tra `ExceptionCheck`/`ExceptionOccurred` và xử lý theo JNI contract.

Khi exception đang pending, không được tiếp tục gọi tùy tiện mọi JNI function như thể không có lỗi. Thường cần trả quyền điều khiển về Java để exception được ném ở phía caller, hoặc xử lý exception theo API được phép.

### 6.4. String và array access

JNI có API lấy nội dung string và array. Một số API trả pointer có thể là copy hoặc pointer tạm; phải gọi release tương ứng theo contract.

Ví dụ khái niệm:

~~~c
const char *chars = (*env)->GetStringUTFChars(env, text, NULL);
if (chars == NULL) {
    return; // exception có thể đã pending
}

/* Dùng chars trong thời gian hợp lệ. */

(*env)->ReleaseStringUTFChars(env, text, chars);
~~~

Không giữ pointer sau release. Không giả định mọi string được trả về là UTF-8 tiêu chuẩn; JNI Modified UTF-8 có quy tắc riêng.

Các API `GetPrimitiveArrayCritical`/`ReleasePrimitiveArrayCritical` có ràng buộc nghiêm ngặt. Giữ critical pointer quá lâu hoặc gọi thao tác blocking/arbitrary JNI trong critical region có thể làm GC/runtime bị ảnh hưởng. Chỉ dùng khi hiểu rõ contract.

## 7. Bridge library: JNA và JNR-FFI

Bridge library giảm phần mã JNI cần viết bằng cách ánh xạ Java method sang native symbol.

### 7.1. JNA interface

Một ví dụ đơn giản với JNA:

~~~java
import com.sun.jna.Library;
import com.sun.jna.Native;

public interface MathLibrary extends Library {
    MathLibrary INSTANCE = Native.load("nativemath", MathLibrary.class);

    int add(int left, int right);
}
~~~

Khi gọi:

~~~java
int result = MathLibrary.INSTANCE.add(20, 22);
~~~

JNA chịu trách nhiệm tìm library, resolve symbol và chuyển các kiểu được hỗ trợ. Với struct, pointer, callback hoặc custom type, cần khai báo mapping đúng theo tài liệu JNA.

### 7.2. JNR-FFI

JNR-FFI cũng cung cấp cơ chế khai báo interface/signature để gọi native function. Nó có thể hữu ích khi ứng dụng muốn gọi C library mà không tự viết JNI glue cho từng function.

API cụ thể, dependency và cách cấu hình native library thay đổi theo phiên bản. Không trộn annotation hoặc type mapping của JNA với JNR-FFI; đọc tài liệu đúng artifact/version.

### 7.3. Khi nào bridge library phù hợp?

- Cần gọi một C API tương đối ổn định.
- Muốn giảm native source và build pipeline.
- Type mapping có thể biểu diễn bằng API bridge.
- Dependency bridge đã được chấp nhận và hỗ trợ trên các platform mục tiêu.
- Hiệu năng đã được benchmark và đạt yêu cầu.

### 7.4. Chi phí và giới hạn

Bridge library có thể thêm dependency runtime, version compatibility, reflection/proxy hoặc dynamic dispatch overhead, native runtime dependency như libffi tùy implementation, quy tắc mapping struct/pointer/callback riêng và khác biệt behavior giữa OS/architecture.

Không mặc định JNA chậm hoặc JNR nhanh hơn JNI. Chi phí phụ thuộc call frequency, signature, data copying, marshalling và bridge implementation. Với call nhỏ được gọi hàng triệu lần, benchmark thực tế là cần thiết.

## 8. FFM: gọi native function bằng Java API chuẩn

FFM được hoàn thiện trong JDK 22. Nó cho phép mô tả native ABI và tạo `MethodHandle` để gọi hàm native mà không phải viết JNI wrapper riêng.

### 8.1. Các thành phần chính

- `Linker.nativeLinker()`: lấy linker cho native ABI của process.
- `SymbolLookup.libraryLookup(...)`: tải thư viện và tra symbol.
- `FunctionDescriptor`: mô tả return layout và argument layouts.
- `Linker.downcallHandle(...)`: tạo method handle cho lời gọi Java → native.
- `Arena`: quản lý vòng đời library lookup và memory segment.
- `MemorySegment`: đại diện vùng memory native hoặc Java memory.

### 8.2. Ví dụ downcall với C int

Giả sử thư viện C export function:

~~~c
int add(int left, int right) {
    return left + right;
}
~~~

Ví dụ Java trên JDK 22+:

~~~java
import java.lang.foreign.Arena;
import java.lang.foreign.FunctionDescriptor;
import java.lang.foreign.Linker;
import java.lang.foreign.MemoryLayout;
import java.lang.foreign.SymbolLookup;
import java.lang.invoke.MethodHandle;

public class FfmMath {
    public static void main(String[] args) throws Throwable {
        Linker linker = Linker.nativeLinker();
        MemoryLayout cInt = Linker.canonicalLayouts().get("int");

        try (Arena arena = Arena.ofConfined()) {
            SymbolLookup lookup =
                    SymbolLookup.libraryLookup("nativemath", arena);

            var symbol = lookup.find("add").orElseThrow();

            FunctionDescriptor descriptor =
                    FunctionDescriptor.of(cInt, cInt, cInt);

            MethodHandle add =
                    linker.downcallHandle(symbol, descriptor);

            int result = (int) add.invokeExact(20, 22);
            System.out.println(result);
        }
    }
}
~~~

Dùng canonical layout cho C `int` để bám theo native ABI của process thay vì đoán layout. Kiểu carrier Java của canonical C int là `int` trên ABI được hỗ trợ. Signature của `MethodHandle` phải khớp chính xác descriptor; `invokeExact` kiểm tra kiểu ở runtime.

Ví dụ giả định thư viện `nativemath` có thể được load và export symbol `add`. Đường tìm thư viện và tên file cụ thể phụ thuộc OS. Trên JDK/module có chính sách native access, ứng dụng cần được cấp quyền native access theo hướng dẫn của JDK, ví dụ `--enable-native-access` cho module phù hợp.

### 8.3. MemorySegment và Arena

FFM dùng `MemorySegment` để biểu diễn vùng nhớ có bounds và lifetime. `Arena` gom các allocation vào một scope có thể đóng.

~~~java
import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;

try (Arena arena = Arena.ofConfined()) {
    MemorySegment data = arena.allocate(1024);
    data.set(ValueLayout.JAVA_INT, 0, 42);

    int value = data.get(ValueLayout.JAVA_INT, 0);
}
~~~

Khi arena đóng, segment thuộc arena không còn được truy cập hợp lệ. Đây là cách quản lý lifecycle rõ ràng hơn so với raw pointer tự do, nhưng không tự ngăn native code giữ pointer và dùng sau khi arena đã đóng.

Chọn arena theo ownership:

- `Arena.ofConfined()`: segment được truy cập theo thread confinement.
- `Arena.ofShared()`: segment có thể được chia sẻ giữa các thread theo quy tắc đồng bộ phù hợp.
- `Arena.global()`: lifetime gắn với process/runtime và không đóng theo scope thông thường; dùng cẩn thận vì memory có thể sống rất lâu.

### 8.4. Upcall stub

FFM có thể tạo function pointer để native code gọi ngược vào Java. Khái niệm:

~~~java
MemorySegment callbackStub =
        linker.upcallStub(javaMethodHandle, callbackDescriptor, arena);
~~~

`callbackStub` là địa chỉ native đại diện cho Java callback. Phải giữ arena sống trong toàn bộ thời gian native library có thể gọi callback. Khi callback hết hiệu lực, unregister ở native library trước khi đóng arena.

Callback có thể chạy trên native thread. Cần xác định behavior thread, exception boundary và synchronization. Không để Java exception thoát qua native ABI như một C exception thông thường.

## 9. So sánh quản lý bộ nhớ và vòng đời

| Tình huống | JNI | Bridge library | FFM |
|---|---|---|---|
| Cấp phát native | C/C++ allocator hoặc API riêng | API bridge/wrapper hoặc native library | `Arena.allocate`, native API hoặc segment mapping |
| Giải phóng | `free`/API tương ứng do code chịu trách nhiệm | Tùy bridge và object/lifecycle API | Đóng arena hoặc scope phù hợp |
| Bounds | Native code tự kiểm tra | Phụ thuộc mapping/wrapper | MemorySegment có bounds cho Java access; native code vẫn có thể vi phạm |
| Pointer lifetime | Tự thiết kế và kiểm soát | Phụ thuộc bridge contract | Scope/lifetime được biểu diễn rõ qua segment/arena |
| Double-free/use-after-free | Có thể xảy ra nếu quản lý sai | Vẫn có thể xảy ra qua pointer/native API | Scope giảm lỗi phía Java nhưng không bảo vệ native code dùng pointer đã hết hạn |
| Leak detection | Native profiler, allocator stats, NMT một phần | Công cụ tương tự, phụ thuộc bridge | NMT/JFR/OS và lifecycle segment |

Không có API Java nào tự động sửa lỗi memory ownership ở thư viện C. Nếu native code giữ pointer sau khi owner giải phóng, vẫn có thể xảy ra use-after-free, corruption hoặc crash.

## 10. Threading và callback safety

Native integration thường gặp lỗi khi callback hoặc pointer được dùng từ thread khác.

### 10.1. JNI thread attachment

Một native-created thread muốn gọi JNI phải attach vào JVM bằng `AttachCurrentThread` hoặc API phù hợp. Khi thread kết thúc, cần detach theo JNI contract nếu thread đã được attach bởi native code.

`JNIEnv*` là thread-specific. Không lưu một `JNIEnv*` toàn cục để dùng từ nhiều thread. Có thể giữ `JavaVM*` để thread lấy `JNIEnv*` riêng khi cần.

### 10.2. Callback concurrency

Nếu native library gọi callback đồng thời từ nhiều thread:

- Java callback có thể chạy song song.
- Shared state phải thread-safe.
- Không giữ lock Java trong khi native code gọi callback nếu có nguy cơ lock inversion.
- Không giả định callback chạy trên thread đã đăng ký.
- Phải unregister callback trước khi giải phóng handle hoặc arena.

### 10.3. Reentrancy và deadlock

Native code có thể gọi Java callback trong lúc Java đang chờ native call hoàn tất. Nếu callback gọi lại cùng native library hoặc lấy lock đang được giữ bởi outer call, có thể gây deadlock hoặc reentrancy bug.

Thiết kế callback nên giới hạn công việc, tránh giữ lock xuyên biên giới Java/native và xác định rõ thứ tự shutdown.

## 11. Error handling và failure modes

### 11.1. Lỗi load library

`UnsatisfiedLinkError` có thể xuất hiện khi:

- Không tìm thấy thư viện.
- Architecture không khớp.
- Thiếu dependency native.
- Symbol không tồn tại.
- Native method chưa có implementation.
- Library đã được load theo classloader khác hoặc xung đột tên/path.

Kiểm tra file binary, dependency chain, search path, symbol export và full JDK/OS architecture.

### 11.2. Lỗi ABI hoặc type mapping

Sai calling convention, size, alignment hoặc struct layout có thể làm tham số bị đọc sai, return value sai hoặc ghi đè memory. Đây là nhóm lỗi nguy hiểm vì có thể không phát sinh exception Java rõ ràng.

Xác minh prototype C, compiler flags, ABI documentation và layout ở phía Java. Với FFM, descriptor phải mô tả đúng function signature; với bridge, dùng mapping đúng phiên bản.

### 11.3. Native crash

Segmentation fault, access violation, heap corruption hoặc stack corruption có thể làm sập toàn bộ JVM process. Java exception handler không thể khôi phục an toàn từ mọi memory corruption.

Thu hs_err log, core dump hoặc Windows crash dump; symbolicate native stack bằng symbol/debug information và xác định library/frame gây lỗi.

### 11.4. Native resource leak

Dấu hiệu:

- Heap used ổn định nhưng RSS tăng.
- Direct buffer hoặc native pool metrics tăng.
- NMT tăng ở category được HotSpot theo dõi.
- Native allocator stats cho thấy allocated bytes tăng.
- Thread count/TLS hoặc native handles tăng theo thời gian.

Không kết luận leak chỉ từ RSS; allocator có thể giữ arena để tái sử dụng. So sánh live allocation, retained allocation và process memory qua nhiều chu kỳ.

## 12. Hiệu năng và cách benchmark

Không nên khẳng định JNI, JNA, JNR hay FFM nhanh nhất mà không xét workload.

Các yếu tố ảnh hưởng:

- Số lần crossing Java/native boundary.
- Số tham số và kiểu tham số.
- Chi phí marshalling/copy.
- String/array conversion.
- Struct layout và pointer indirection.
- Callback/upcall frequency.
- Native function duration.
- Allocation và cleanup.
- Warmup/JIT compilation.
- Library loading và symbol lookup có nằm trong hot path không.

### 12.1. Batch dữ liệu thay vì gọi native quá nhỏ

Nếu Java gọi native function cho từng phần tử nhỏ, overhead crossing có thể chiếm phần lớn thời gian. Có thể cải thiện bằng cách batch nhiều phần tử vào một buffer/segment và gọi native một lần.

Ví dụ, thay vì gọi `transformOne(value)` một triệu lần, truyền một segment chứa một batch và gọi `transformBatch(pointer, count)`.

### 12.2. Đo đúng

Benchmark nên:

1. Dùng cùng native algorithm và cùng dữ liệu.
2. Tách thời gian library load khỏi thời gian call.
3. Warm up Java path và native library.
4. Đo throughput và latency distribution.
5. Đo allocation/copy bytes.
6. Đo CPU và RSS.
7. Chạy trên từng OS/architecture mục tiêu.
8. Lặp lại với production-like concurrency.
9. Ghi JDK vendor/version và bridge library version.

JMH có thể hữu ích để benchmark Java-side call overhead, nhưng cần thiết kế cẩn thận để tránh dead-code elimination, constant folding và đo nhầm thời gian setup.

## 13. Chọn cơ chế nào?

### Chọn JNI khi

- Cần API JVM thấp tầng hoặc tích hợp native phức tạp.
- Đã có native code và muốn kiểm soát chính xác lifecycle/ABI.
- Cần callback hoặc xử lý đặc thù không thuận tiện qua bridge.
- Có đội ngũ duy trì C/C++ build và kiểm thử đa platform.
- Hiệu năng hoặc control requirement đã được đo chứng minh.

### Chọn bridge library khi

- Chỉ cần gọi một tập C function tương đối ổn định.
- Muốn tránh viết và build JNI wrapper cho từng API.
- Mapping types/struct/callback của bridge đáp ứng yêu cầu.
- Dependency và platform matrix của bridge được chấp nhận.
- Hiệu năng đạt mục tiêu sau benchmark.

### Chọn FFM khi

- Dùng JDK 22+ có FFM finalized.
- Muốn API Java SE chuẩn cho downcall/upcall và foreign memory.
- Muốn lifetime/bounds thể hiện rõ qua MemorySegment/Arena.
- Muốn giảm JNI glue code và tránh dependency bridge cho các binding phù hợp.
- Đội ngũ hiểu ABI, native layout, thread và native access policy.

### Giữ logic trong Java khi

- Java API đã cung cấp chức năng tương đương.
- Native integration chỉ nhằm tối ưu mà chưa có benchmark chứng minh.
- Chi phí build/support nhiều platform lớn hơn lợi ích.
- Native library không có maintenance/security support đáng tin cậy.

## 14. Quy trình triển khai native integration an toàn

1. **Xác định nhu cầu:** API native nào thật sự cần và vì sao Java API không đáp ứng?
2. **Chọn cơ chế:** JNI, bridge hoặc FFM dựa trên control, portability, dependency và JDK baseline.
3. **Xác định ABI:** OS, architecture, calling convention, type sizes, alignment và symbol.
4. **Định nghĩa ownership:** ai cấp phát, ai giải phóng, lifetime của pointer/segment/callback.
5. **Thiết kế thread behavior:** thread nào gọi native, callback chạy ở đâu, attach/detach thế nào.
6. **Định nghĩa error contract:** native error code, Java exception, pending exception và failure propagation.
7. **Tạo build pipeline:** compile/package đúng platform, kiểm tra dependency và symbol.
8. **Viết test biên:** null, empty, size 0, size lớn, overflow, invalid handle, concurrent close và callback shutdown.
9. **Benchmark:** call overhead, batch size, throughput, p99, CPU và memory.
10. **Quan sát production:** GC/JFR, NMT, RSS, native profiler, crash log và library metrics.
11. **Lập kế hoạch nâng cấp:** kiểm tra JDK, ABI, bridge library và native binary khi nâng phiên bản.

## 15. Checklist review code Java/native

- Java/native signature có khớp hoàn toàn không?
- C data type có đúng canonical ABI layout không?
- Struct size, alignment và field offset đã được xác nhận chưa?
- Native symbol có export và lookup đúng không?
- Library binary có đúng OS/architecture không?
- Pointer/segment có owner và lifetime rõ ràng không?
- Có đường cleanup khi exception/early return không?
- Có double-free, use-after-free hoặc stale handle risk không?
- JNI local/global references có được quản lý đúng không?
- Native-created thread có attach/detach đúng không?
- Callback có thể chạy đồng thời hoặc reentrant không?
- Native access có được bật/ủy quyền đúng theo JDK module policy không?
- Test có cover invalid input và concurrent shutdown không?
- Có native symbols/debug info để điều tra crash không?
- Benchmark có đo cả latency, throughput, CPU và memory không?

## 16. Bài thực hành

### Bài 1: Cùng một C function qua JNI và FFM

Dùng C function `int add(int, int)`:

1. Viết Java native declaration và dùng `javac -h` tạo JNI header.
2. Viết C implementation, build shared library trên một platform.
3. Chạy Java program và xác nhận kết quả.
4. Dùng FFM trên JDK 22+ để lookup cùng symbol và tạo downcall handle.
5. So sánh lượng code glue, cách load library, signature và lifecycle.
6. Ghi lại khác biệt khi chạy trên OS/architecture khác.

### Bài 2: Gọi qua bridge library

1. Thêm JNA hoặc JNR-FFI dependency vào project thử nghiệm.
2. Khai báo interface map tới cùng `add` function.
3. Gọi function với dữ liệu giống JNI/FFM.
4. Kiểm tra dependency và native library search path.
5. Đo thời gian sau warmup.
6. So sánh độ phức tạp và portability.

### Bài 3: Struct và layout

Tạo C struct gồm integer và một field khác có alignment khác nhau. Dùng `sizeof`, `alignof`, `offsetof` phía C để ghi layout thực tế. Mô tả cùng layout bằng FFM `MemoryLayout` hoặc mapping structure của bridge. Kiểm tra round-trip dữ liệu để phát hiện offset/padding sai.

### Bài 4: Native memory lifetime

1. Cấp phát một vùng memory native.
2. Ghi/đọc dữ liệu.
3. Xác định owner và cleanup path.
4. Thử đóng arena hoặc release native pointer.
5. Xác minh không còn truy cập sau close.
6. Quan sát RSS/NMT/direct buffer metrics theo thời gian.
7. Thêm test cho double close, concurrent close và exception path.

### Bài 5: Callback và shutdown

1. Đăng ký callback Java với native library.
2. Cho native code gọi callback từ worker thread.
3. Ghi thread name và concurrency.
4. Unregister callback trước khi giải phóng stub/arena.
5. Thử shutdown khi callback đang chạy.
6. Xác nhận không có callback vào function pointer hết lifetime.

## 17. Những ngộ nhận cần tránh

| Ngộ nhận | Cách hiểu đúng |
|---|---|
| JNI là cách duy nhất gọi native code | Có bridge libraries và FFM |
| JNA/JNR là chuẩn Java SE | Đây là dependency bên ngoài, API và support phụ thuộc thư viện |
| FFM loại bỏ mọi rủi ro native | ABI, pointer lifetime, data race và native crash vẫn có thể xảy ra |
| Java `long` luôn tương đương C `long` | Kích thước C long phụ thuộc ABI |
| Library load thành công nghĩa signature đúng | Symbol có thể tồn tại nhưng ABI/type layout vẫn sai |
| GC giải phóng mọi native pointer | Native resource cần owner và cleanup riêng |
| JNI local reference sống mãi | Local reference có scope; global reference cần delete |
| Có thể dùng chung JNIEnv giữa thread | JNIEnv gắn với thread hiện tại |
| Callback luôn chạy trên thread đăng ký | Native library có thể gọi từ thread khác |
| Bridge luôn chậm hơn JNI | Hiệu năng phụ thuộc mapping, call pattern và implementation |
| FFM tự động làm code portable | Native library và ABI vẫn phụ thuộc OS/architecture |
| Heap dump cho thấy native payload đầy đủ | Heap dump chủ yếu phản ánh Java heap và wrapper/reference |

## Ghi nhớ

JNI là giao diện native chuẩn nhưng đòi hỏi quản lý reference, exception, thread và memory thủ công. Bridge library như JNA/JNR-FFI giảm mã glue bằng cách ánh xạ Java signature sang native function, đổi lại ứng dụng phụ thuộc vào thư viện và mapping rules của nó. FFM là API Java SE chuẩn từ JDK 22, cung cấp `Linker`, `SymbolLookup`, `FunctionDescriptor`, `MemorySegment` và `Arena` cho downcall, upcall và foreign memory. Dù chọn cách nào, native call vẫn phải tuân thủ ABI, symbol và layout chính xác; pointer/callback cần lifetime rõ; thread và exception cần contract cụ thể. Hãy chọn theo JDK baseline, platform matrix, mức kiểm soát, lifecycle và benchmark thực tế thay vì mặc định một cơ chế luôn nhanh hoặc an toàn nhất.



