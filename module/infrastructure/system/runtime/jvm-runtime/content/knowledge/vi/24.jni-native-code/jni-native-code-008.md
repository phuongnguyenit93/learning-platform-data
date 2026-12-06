# Foreign Function and Memory API theo trạng thái hỗ trợ của từng JDK

Foreign Function and Memory API (FFM) là API Java hiện đại để gọi hàm native và truy cập vùng nhớ ngoài Java heap. API này cung cấp mô hình bộ nhớ có vòng đời rõ ràng, kiểm tra phạm vi truy cập và mô tả dữ liệu bằng layout. Nó hướng tới việc thay thế nhiều trường hợp phải dùng JNI hoặc các API nội bộ như Unsafe, đồng thời giúp Java tương tác với thư viện C và hệ thống native theo cách dễ kiểm soát hơn.

FFM đã trải qua nhiều vòng incubator và preview trước khi được chuẩn hóa trong JDK 22. Vì vậy, khi đọc ví dụ cũ hoặc nâng cấp ứng dụng, phải phân biệt mã dành cho JDK 17–21 với API ổn định từ JDK 22. Các bản preview đã thay đổi đáng kể về tên kiểu, cách quản lý lifetime và cách tạo linker; mã preview không thể mặc định biên dịch nguyên vẹn trên JDK 22.

Bài học này giải thích lịch sử hỗ trợ FFM theo JDK, các thành phần chính như MemorySegment, Arena, MemoryLayout và Linker, cách gọi hàm native, cách tạo callback từ Java, các giới hạn an toàn và native-access policy, cùng quy trình chọn FFM hay JNI cho một ứng dụng JVM.

## 1. FFM giải quyết bài toán gì?

Java thường cần tương tác với mã ngoài JVM trong các tình huống:

- Gọi thư viện C/C++ để dùng thuật toán, codec hoặc driver hiện có.
- Tương tác với hệ điều hành hoặc thư viện native.
- Truyền buffer lớn giữa Java và native I/O.
- Đọc/ghi cấu trúc dữ liệu theo ABI của nền tảng.
- Cho phép thư viện native gọi ngược vào Java.
- Quản lý vùng nhớ native có vòng đời khác với object Java.

Trước FFM, JNI là cơ chế tiêu chuẩn để Java gọi native code. JNI mạnh và ổn định, nhưng thường cần viết C/C++ glue code, khai báo native method, tạo header hoặc đăng ký method, quản lý JNI references và chuyển đổi dữ liệu giữa hai phía.

FFM cung cấp các abstraction Java để mô tả lời gọi native và vùng nhớ trực tiếp:

- **MemorySegment** biểu diễn một vùng nhớ có kích thước và lifetime xác định.
- **Arena** quản lý vòng đời của các vùng nhớ native được cấp phát.
- **MemoryLayout** mô tả kích thước, alignment và cấu trúc dữ liệu.
- **Linker** kết nối Java với native function theo ABI của nền tảng.
- **SymbolLookup** tìm địa chỉ symbol trong thư viện hoặc phạm vi symbol có sẵn.
- **FunctionDescriptor** mô tả kiểu tham số và giá trị trả về của hàm native.

FFM giúp giảm lượng glue code, nhưng không biến native code thành code Java an toàn. Một hàm C sai con trỏ hoặc ghi vượt vùng nhớ vẫn có thể làm hỏng tiến trình JVM.

## 2. Trạng thái hỗ trợ FFM theo từng JDK

FFM đã thay đổi qua nhiều phiên bản. Mốc quan trọng của OpenJDK:

| JDK | Trạng thái | JEP | Ghi chú |
|---|---|---|---|
| JDK 17 | Incubator lần đầu | JEP 412 | API thử nghiệm trong module incubator |
| JDK 18 | Incubator lần hai | JEP 419 | API tiếp tục được điều chỉnh |
| JDK 19 | Preview lần đầu | JEP 424 | Chuyển sang API preview |
| JDK 20 | Preview lần hai | JEP 434 | Tiếp tục thay đổi thiết kế |
| JDK 21 | Preview lần ba | JEP 442 | Một số kiểu và cách dùng vẫn chưa ổn định |
| JDK 22 | Final / chuẩn hóa | JEP 454 | API ổn định trong java.lang.foreign |
| JDK 23 trở lên | API chuẩn | — | Dùng API Java SE đã hoàn tất; vẫn theo dõi thay đổi và native-access policy của từng bản |

### 2.1. JDK 17–18: incubator API

Ở giai đoạn incubator, API nằm trong module incubator và cần được bật tường minh khi biên dịch/chạy. Ví dụ cấu hình lịch sử có dạng:

~~~shell
javac --add-modules jdk.incubator.foreign ...
java --add-modules jdk.incubator.foreign ...
~~~

Tên package, class và method của incubator API không giống hoàn toàn API cuối cùng. Không lấy ví dụ JDK 17/18 rồi sửa một vài import để chạy trên JDK 22; cần chuyển đổi theo tài liệu migration của từng JEP.

### 2.2. JDK 19–21: preview API

Các bản preview yêu cầu bật preview feature khi biên dịch và chạy. Ví dụ tổng quát:

~~~shell
javac --enable-preview --release 21 ...
java --enable-preview ...
~~~

Mỗi bản preview có thể đổi cách tạo segment, arena, linker, descriptor hoặc symbol lookup. Một ứng dụng dùng preview API còn phụ thuộc đúng JDK release để biên dịch và chạy. Không nên xem preview API là hợp đồng ổn định cho thư viện dùng chung nhiều phiên bản.

### 2.3. JDK 22: API được chuẩn hóa

JEP 454 hoàn tất FFM API trong JDK 22. Các package chính:

- **java.lang.foreign**: Arena, MemorySegment, MemoryLayout, Linker, SymbolLookup, FunctionDescriptor và các kiểu liên quan.
- **java.lang.invoke**: MethodHandle dùng để gọi downcall và tạo upcall target.

Với JDK 22, không cần **--enable-preview** cho FFM API chuẩn. Mã mới nên dùng API cuối cùng, không dùng import hoặc class từ incubator/preview cũ.

### 2.4. JDK 23 trở lên: API chuẩn và native-access policy

Từ JDK 22, FFM là API chuẩn, nhưng việc gọi mã native vẫn chịu chính sách native access của JVM. JDK 24 đưa vào giai đoạn cảnh báo cho một số thao tác native access chưa được cho phép tường minh. Cấu hình cần được kiểm tra theo JDK vendor và version đang chạy.

Với ứng dụng classpath, tùy chọn thường dùng để cho phép native access là:

~~~shell
java --enable-native-access=ALL-UNNAMED -jar service.jar
~~~

Với ứng dụng module, chỉ định tên module cần quyền:

~~~shell
java --enable-native-access=com.example.nativebridge -m com.example.app/com.example.Main
~~~

Tùy chọn này không biến native code thành sandbox an toàn. Nó khai báo module nào được phép dùng các API cần native access. JDK có thể thay đổi chính sách mặc định theo lộ trình cảnh báo và hạn chế; kiểm tra release notes của JDK mục tiêu trước khi nâng cấp.

## 3. MemorySegment: biểu diễn vùng nhớ có phạm vi

MemorySegment là abstraction trung tâm để truy cập vùng nhớ. Segment có một phạm vi địa chỉ, kích thước byte và lifetime. Nó có thể đại diện cho:

- Native memory được cấp phát từ Arena.
- Một phần của native memory khác mà API cho phép biểu diễn.
- Một Java array hoặc vùng nhớ heap.
- Một ByteBuffer.
- Một vùng file được ánh xạ.

Không phải segment nào cũng có thể truyền thẳng thành con trỏ native. Native function cần địa chỉ native hợp lệ; segment backed bởi Java heap không tự động trở thành native pointer.

### 3.1. Bounds checking

Mỗi thao tác đọc/ghi qua MemorySegment được kiểm tra phạm vi. Ví dụ:

~~~java
import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;

try (Arena arena = Arena.ofConfined()) {
    MemorySegment segment = arena.allocate(16);

    segment.set(ValueLayout.JAVA_INT, 0, 42);
    int value = segment.get(ValueLayout.JAVA_INT, 0);

    System.out.println(value);
}
~~~

Đoạn code cấp phát 16 byte, ghi một int tại offset 0 rồi đọc lại. Nếu đọc/ghi vượt quá kích thước segment hoặc truy cập sau khi arena đã đóng, API phát hiện lỗi theo hợp đồng và ném exception thay vì cho phép code Java tùy ý dereference một địa chỉ không hợp lệ.

Bounds checking giúp ngăn nhiều lỗi trong Java-side memory access. Nó không thể bảo vệ mọi thao tác mà native function tự thực hiện sau khi nhận pointer.

### 3.2. Slice và offset

Có thể tạo segment con để giới hạn một phần vùng nhớ:

~~~java
MemorySegment header = segment.asSlice(0, 8);
MemorySegment payload = segment.asSlice(8, 8);
~~~

Slice chia sẻ storage gốc và lifetime; nó không nhất thiết cấp phát vùng native mới. Kích thước slice tạo ra giới hạn truy cập hẹp hơn, hữu ích khi truyền một phần dữ liệu cho code khác.

Không được giả định slice là bản sao độc lập. Nếu hai segment cùng trỏ tới storage, thay đổi qua một segment có thể được nhìn thấy qua segment còn lại.

### 3.3. Heap segment và native segment

Ví dụ:

~~~java
MemorySegment heapSegment = MemorySegment.ofArray(new byte[128]);

try (Arena arena = Arena.ofConfined()) {
    MemorySegment nativeSegment = arena.allocate(128);
}
~~~

Heap segment được backing bởi Java array; native segment được cấp phát ngoài heap. Cả hai có thể dùng API MemorySegment để đọc/ghi, nhưng không có cùng khả năng tương tác với native linker.

Nếu cần truyền dữ liệu từ Java array tới C function, có thể copy sang native segment do Arena quản lý, gọi native function, rồi copy kết quả trở lại. Việc copy tốn thời gian nhưng có lifetime rõ ràng và tránh truyền địa chỉ của object heap cho native code.

## 4. Arena: quản lý lifetime của native memory

Arena là allocator và lifetime scope cho MemorySegment. Khi arena đóng, các segment native do arena sở hữu hết hiệu lực và vùng nhớ có thể được giải phóng.

Cách dùng phổ biến nhất là try-with-resources:

~~~java
try (Arena arena = Arena.ofConfined()) {
    MemorySegment buffer = arena.allocate(4096);
    // Dùng buffer trong phạm vi này.
}
// Arena đóng; buffer không còn được truy cập hợp lệ.
~~~

Điều này tạo ra vòng đời deterministic hơn việc chờ GC phát hiện object không còn reachable rồi chạy Cleaner.

### 4.1. Các loại Arena

| API | Đặc điểm | Trường hợp dùng |
|---|---|---|
| **Arena.ofConfined()** | Chỉ thread tạo arena được truy cập segment; đóng tường minh | Xử lý native memory trong một thread hoặc một scope |
| **Arena.ofShared()** | Nhiều thread có thể truy cập segment; đóng tường minh | Chia sẻ vùng nhớ giữa các thread với đồng bộ phù hợp |
| **Arena.ofAuto()** | Lifetime gắn với quản lý tự động; không đóng tường minh | Trường hợp cần lifetime tự động và chấp nhận cleanup không deterministic |
| **Arena.global()** | Lifetime gần như toàn bộ vòng đời tiến trình; không đóng | Dữ liệu native thực sự cần tồn tại toàn cục |

Ưu tiên confined hoặc shared arena có đóng tường minh khi cần quản lý resource rõ ràng. Auto và global arena có thể giữ native memory lâu hơn mong muốn nếu ứng dụng không thiết kế lifecycle cẩn thận.

### 4.2. Confined arena

Confined arena gắn với thread tạo nó. Truy cập segment từ thread khác sẽ không hợp lệ. Điều này giúp phát hiện một số lỗi chia sẻ memory và đơn giản hóa ownership.

~~~java
try (Arena arena = Arena.ofConfined()) {
    MemorySegment segment = arena.allocate(1024);
    // Chỉ thread sở hữu arena truy cập segment này.
}
~~~

Nếu cần chuyển dữ liệu sang thread khác, hãy copy dữ liệu, dùng shared arena hoặc chuyển quyền sở hữu theo protocol phù hợp. Không chia sẻ một confined segment rồi hy vọng API tự đồng bộ.

### 4.3. Shared arena

Shared arena cho phép nhiều thread truy cập segment, nhưng không tự biến dữ liệu thành thread-safe. Nếu hai thread cùng ghi một vùng hoặc một thread đọc trong khi thread khác ghi, ứng dụng vẫn cần lock, VarHandle hoặc protocol native phù hợp.

~~~java
try (Arena arena = Arena.ofShared()) {
    MemorySegment shared = arena.allocate(1024);
    // Có thể truyền shared segment tới thread khác.
    // Tự đồng bộ các thao tác đọc/ghi dùng chung.
}
~~~

Shared chỉ nói về quyền truy cập theo thread và lifetime, không phải cơ chế mutual exclusion.

### 4.4. Không đóng arena khi native code vẫn giữ pointer

Nếu native function lưu pointer để dùng sau khi lời gọi trả về, arena phải còn sống trong toàn bộ thời gian native code có thể dereference pointer đó. Đóng arena quá sớm khiến native code giữ địa chỉ đã hết lifetime và có thể truy cập memory không hợp lệ.

Hãy xác định rõ:
- Ai sở hữu vùng nhớ?
- Native code có giữ pointer sau khi return không?
- Callback có thể xảy ra sau khi method Java kết thúc không?
- Sự kiện nào bảo đảm native code ngừng sử dụng pointer?
- Khi nào arena được đóng an toàn?

## 5. MemoryLayout mô tả cấu trúc dữ liệu

Native ABI quy định kích thước và alignment của kiểu dữ liệu. Một Java int không phải lúc nào cũng tương đương mọi kiểu integer trong C; long, size_t, pointer và wchar_t có thể khác theo OS và ABI.

MemoryLayout mô tả dữ liệu mà segment chứa:

- **ValueLayout:** giá trị nguyên thủy như int, long, float, double hoặc address.
- **SequenceLayout:** dãy phần tử có cùng layout.
- **GroupLayout:** cấu trúc gồm nhiều member, thường tương ứng struct hoặc union.
- **PaddingLayout:** vùng đệm cần thiết để đáp ứng alignment hoặc layout ABI.

### 5.1. Layout của struct

Ví dụ một C struct đơn giản:

~~~c
#include <stdint.h>

struct Point {
    int32_t x;
    int32_t y;
};
~~~

Mô tả tương ứng trong Java:

~~~java
import java.lang.foreign.GroupLayout;
import java.lang.foreign.MemoryLayout;
import java.lang.foreign.ValueLayout;

GroupLayout POINT_LAYOUT = MemoryLayout.structLayout(
    ValueLayout.JAVA_INT.withName("x"),
    ValueLayout.JAVA_INT.withName("y")
);
~~~

Với hai trường int32 liên tiếp, layout minh họa có kích thước 8 byte. Với struct phức tạp hơn, phải mô tả padding, alignment, nested struct và array đúng theo compiler/ABI của native library.

Không giả định mọi struct C có thể mô tả bằng cách nối các field theo thứ tự mà không có padding. Compiler C có thể chèn padding giữa field hoặc cuối struct.

### 5.2. Đọc/ghi struct bằng offset

~~~java
try (Arena arena = Arena.ofConfined()) {
    MemorySegment point = arena.allocate(POINT_LAYOUT);

    point.set(ValueLayout.JAVA_INT, 0, 10);
    point.set(ValueLayout.JAVA_INT, 4, 20);

    int x = point.get(ValueLayout.JAVA_INT, 0);
    int y = point.get(ValueLayout.JAVA_INT, 4);
}
~~~

Ví dụ này dùng offset để dễ nhìn. Trong code production, nên dùng layout path hoặc VarHandle được tạo từ layout để tránh rải magic number offset. Khi mô tả struct ABI thực tế, đối chiếu sizeof, alignof và offsetof ở phía C.

### 5.3. C canonical layouts

Linker cung cấp canonical layouts cho các kiểu C theo ABI nền tảng. Có thể lấy:

~~~java
var linker = java.lang.foreign.Linker.nativeLinker();
var cLayouts = linker.canonicalLayouts();

var cInt = cLayouts.get("int");
var cLong = cLayouts.get("long");
var sizeT = cLayouts.get("size_t");
var cPointer = java.lang.foreign.ValueLayout.ADDRESS;
~~~

Tên key được định nghĩa bởi API của JDK. Dùng canonical layout giúp tránh giả định sai rằng C long luôn 64-bit hoặc size_t luôn giống Java long trên mọi nền tảng.

Đặc biệt trên Windows 64-bit dùng LLP64, C long thường 32-bit trong khi pointer và size_t là 64-bit. Trên nhiều Unix 64-bit dùng LP64, C long và pointer thường 64-bit. Không hard-code layout nếu thư viện phải chạy đa nền tảng.

## 6. Linker, SymbolLookup và FunctionDescriptor

Linker kết nối Java với native ABI. Các thành phần thường dùng:

1. Linker.nativeLinker() lấy linker cho ABI native của hệ thống.
2. SymbolLookup tìm symbol trong thư viện hoặc phạm vi symbol được runtime cung cấp.
3. FunctionDescriptor mô tả kiểu trả về và tham số của native function.
4. Linker.downcallHandle() tạo MethodHandle để gọi hàm native từ Java.
5. Linker.upcallStub() tạo function pointer để native code gọi ngược vào Java.

### 6.1. Tìm symbol trong thư viện

Có thể nạp một thư viện theo đường dẫn:

~~~java
try (Arena arena = Arena.ofConfined()) {
    SymbolLookup lookup = SymbolLookup.libraryLookup(
        Path.of("libmathops.so"), arena);

    MemorySegment symbol = lookup.find("add_ints").orElseThrow();
}
~~~

Tên file thay đổi theo nền tảng, ví dụ .so trên Linux, .dylib trên macOS hoặc .dll trên Windows. Đường dẫn phải trỏ tới thư viện tương thích kiến trúc và ABI của tiến trình.

SymbolLookup.libraryLookup gắn lifetime lookup với arena trong ví dụ. Đóng arena sẽ kết thúc lifetime tương ứng của lookup/library handle theo hợp đồng API. Không đóng arena khi còn downcall hoặc callback có thể sử dụng symbol.

### 6.2. FunctionDescriptor

Giả sử thư viện native có hàm:

~~~c
#include <stdint.h>

int32_t add_ints(int32_t left, int32_t right) {
    return left + right;
}
~~~

FunctionDescriptor tương ứng:

~~~java
FunctionDescriptor descriptor = FunctionDescriptor.of(
    ValueLayout.JAVA_INT,
    ValueLayout.JAVA_INT,
    ValueLayout.JAVA_INT
);
~~~

Tham số đầu của FunctionDescriptor.of là return layout. Các tham số sau là argument layouts. Nếu hàm native trả void, dùng FunctionDescriptor.ofVoid(...).

Descriptor phải khớp chữ ký native thực tế. Sai kiểu, thứ tự tham số, calling convention hoặc layout có thể dẫn tới kết quả sai, crash hoặc hỏng dữ liệu.

## 7. Downcall: Java gọi hàm native

**Downcall** là lời gọi từ Java sang native function. Ví dụ hoàn chỉnh:

~~~java
import java.lang.foreign.Arena;
import java.lang.foreign.FunctionDescriptor;
import java.lang.foreign.Linker;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.SymbolLookup;
import java.lang.foreign.ValueLayout;
import java.lang.invoke.MethodHandle;
import java.nio.file.Path;

public class NativeAdd {
    public static void main(String[] args) throws Throwable {
        Linker linker = Linker.nativeLinker();

        try (Arena arena = Arena.ofConfined()) {
            SymbolLookup library = SymbolLookup.libraryLookup(
                Path.of("libmathops.so"), arena);

            MemorySegment address =
                library.find("add_ints").orElseThrow();

            FunctionDescriptor descriptor = FunctionDescriptor.of(
                ValueLayout.JAVA_INT,
                ValueLayout.JAVA_INT,
                ValueLayout.JAVA_INT
            );

            MethodHandle addInts =
                linker.downcallHandle(address, descriptor);

            int result = (int) addInts.invokeExact(20, 22);
            System.out.println(result);
        }
    }
}
~~~

Chương trình tạo linker, mở thư viện, tìm symbol add_ints, mô tả ABI bằng FunctionDescriptor và tạo MethodHandle. invokeExact gọi native function với chữ ký đã mô tả.

### 7.1. Biên dịch thư viện C

Trên Linux, ví dụ tạo shared library:

~~~shell
cc -fPIC -shared -o libmathops.so mathops.c
~~~

Trên macOS, dùng tùy chọn tạo dynamic library phù hợp như -dynamiclib; trên Windows, dùng compiler C/C++ và cấu hình export symbol đúng cách. Tên symbol và calling convention phải khớp với Java descriptor.

### 7.2. Cấu hình native access

Nếu chạy classpath trên JDK có native-access warning, cấu hình:

~~~shell
java --enable-native-access=ALL-UNNAMED NativeAdd
~~~

Nếu chạy module, cho phép module gọi native API thay vì mở rộng quyền cho toàn bộ unnamed modules. Chỉ cấp quyền cho thành phần cần thiết.

### 7.3. C descriptor phải khớp ABI

Không dùng Java long thay cho C long theo thói quen. C long có kích thước phụ thuộc ABI. Tương tự, size_t, intptr_t, pointer và struct alignment cần canonical layouts hoặc layout được xác minh theo header/compiler của thư viện.

Với API native có variadic arguments, struct truyền by value, union hoặc calling convention đặc biệt, hãy đọc tài liệu Linker và ABI. Không suy ra descriptor từ tên method hoặc source Java.

## 8. Upcall: native code gọi ngược vào Java

**Upcall** là callback từ native code vào Java. FFM có thể tạo function pointer trỏ tới một MethodHandle Java bằng Linker.upcallStub.

Ví dụ callback:

~~~java
import java.lang.foreign.Arena;
import java.lang.foreign.FunctionDescriptor;
import java.lang.foreign.Linker;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;
import java.lang.invoke.MethodHandles;
import java.lang.invoke.MethodType;

static int doubleValue(int value) {
    return value * 2;
}

MethodHandle target = MethodHandles.lookup().findStatic(
    NativeCallbacks.class,
    "doubleValue",
    MethodType.methodType(int.class, int.class)
);

try (Arena arena = Arena.ofShared()) {
    MemorySegment callbackPointer = Linker.nativeLinker().upcallStub(
        target,
        FunctionDescriptor.of(
            ValueLayout.JAVA_INT,
            ValueLayout.JAVA_INT
        ),
        arena
    );

    // Truyền callbackPointer tới native function theo ABI đã khai báo.
}
~~~

Native code có thể gọi function pointer này theo chữ ký C tương ứng. Ví dụ trên minh họa tạo stub; để sử dụng thực tế, cần một native function nhận function pointer và gọi nó.

### 8.1. Lifetime của upcall stub

Upcall stub có lifetime gắn với arena. Nếu native code lưu callback pointer rồi gọi sau khi arena đã đóng, con trỏ không còn hợp lệ. Arena phải tồn tại tới khi native code bảo đảm không còn gọi callback.

Với callback bất đồng bộ, cần có protocol unregister hoặc shutdown để xác nhận native side ngừng gọi trước khi đóng arena.

### 8.2. Exception không được vượt qua ranh giới native tùy tiện

Không để exception Java thoát khỏi callback qua ABI native như thể C hiểu Java exception. Callback nên bắt và xử lý exception bên trong Java, ghi nhận trạng thái lỗi hoặc truyền mã lỗi theo hợp đồng native.

Tương tự, native function cần có quy ước rõ cho lỗi: return code, errno, output parameter hoặc callback. FFM không tự chuyển mọi lỗi C/C++ thành exception Java theo semantics của thư viện.

## 9. FFM và JNI khác nhau thế nào?

| Tiêu chí | FFM | JNI |
|---|---|---|
| Mục đích | Gọi native function và truy cập native memory qua API Java | Cầu nối tổng quát giữa Java VM và native code |
| Glue code | Có thể mô tả function/layout trực tiếp trong Java | Thường cần C/C++ JNI implementation |
| Memory model | MemorySegment, Arena, MemoryLayout | JNI pointers, primitive arrays, object references và native allocation |
| Lifetime | Arena/segment scope rõ ràng | Phải quản lý JNI references và native resource theo API |
| Callback | Upcall stub từ MethodHandle | Native method hoặc callback qua JNI references |
| Tương thích cũ | API chuẩn từ JDK 22; preview cũ thay đổi | JNI tồn tại lâu và tương thích rộng |
| Kiểm tra phạm vi | Segment bounds/lifetime checks ở Java API | Nhiều thao tác pointer/native do lập trình viên tự quản lý |
| Native access policy | Chịu native-access restrictions của JDK | Cũng chịu chính sách native access theo JDK mới |
| Trường hợp phù hợp | Gọi C ABI, memory segment, thư viện native có giao diện phù hợp | Thư viện JNI hiện có, tích hợp VM sâu hoặc API cần JNI semantics |

### 9.1. Khi nên chọn FFM

FFM phù hợp khi:

- Cần gọi một số hàm C ABI mà không muốn viết JNI glue.
- Muốn mô tả struct và vùng nhớ bằng layout.
- Muốn quản lý native memory theo Arena.
- Muốn tạo callback từ Java qua upcall stub.
- Dự án có thể yêu cầu JDK 22 trở lên.
- Thư viện native có ABI ổn định, dễ mô tả bằng FunctionDescriptor.

### 9.2. Khi nên giữ JNI

JNI vẫn phù hợp khi:

- Ứng dụng có code JNI lớn đã được kiểm thử và vận hành ổn định.
- Thư viện cần thao tác sâu với Java objects, arrays, exceptions hoặc VM callbacks theo JNI.
- Có dependency không thể thay thế ngay.
- Cần hỗ trợ JDK cũ hơn JDK 22 mà FFM final chưa có.
- Native interface không thuận tiện biểu diễn bằng C ABI/FFM hoặc cần glue logic phức tạp.

Không cần rewrite toàn bộ JNI chỉ vì FFM đã final. Có thể chuyển dần từng native boundary, đo chi phí và giữ JNI cho những phần chưa có lợi ích rõ ràng.

## 10. Quản lý lỗi và an toàn bộ nhớ

FFM tăng khả năng kiểm tra ở phía Java nhưng native boundary vẫn là vùng rủi ro cao.

### 10.1. Sai FunctionDescriptor

Nếu Java khai báo tham số là int trong khi native function mong pointer, ABI có thể truyền giá trị sai. Sai return layout có thể khiến Java đọc register hoặc stack không đúng. Hậu quả có thể là crash, dữ liệu sai hoặc memory corruption.

Đối chiếu:
- Header C/C++ thực tế.
- Compiler flags và calling convention.
- Kích thước, signedness và alignment.
- Return type và thứ tự argument.
- ABI của OS/architecture.

### 10.2. Use-after-free

Nếu segment đã hết lifetime hoặc arena đã đóng, truy cập từ Java qua segment sẽ bị kiểm tra. Nhưng nếu native code giữ raw pointer rồi dùng sau khi arena đóng, lỗi xảy ra trong native side và có thể làm hỏng process.

Thiết kế ownership rõ ràng và không đóng arena trước khi native consumer hoàn tất.

### 10.3. Buffer overflow trong native code

Bounds checks của MemorySegment áp dụng cho thao tác truy cập qua API Java. Một hàm C nhận pointer có thể ghi vượt kích thước segment nếu chính hàm đó sai hoặc descriptor/length truyền vào sai.

Trước khi gọi native function, xác minh:
- Buffer có đủ byte cho operation?
- Length truyền sang C có đúng đơn vị byte hay element?
- Native code có ghi thêm terminator hoặc padding không?
- Function có lưu pointer sau khi return không?
- Có kiểm tra null pointer và error return không?

### 10.4. Native function có thể làm JVM crash

FFM không cô lập native function trong process riêng. Segmentation fault, illegal instruction, stack corruption hoặc ghi sai địa chỉ có thể kết thúc cả JVM. Nếu native library không đáng tin cậy hoặc có độ ổn định thấp, cân nhắc chạy trong process riêng qua IPC.

## 11. Threading và chia sẻ native memory

Arena xác định ai có quyền truy cập segment và lifetime của vùng nhớ, nhưng không tự đồng bộ nội dung.

### 11.1. Confined memory

Dùng confined arena cho vùng nhớ chỉ một thread thao tác. Đây là lựa chọn dễ suy luận và phù hợp cho downcall đồng bộ:

~~~java
try (Arena arena = Arena.ofConfined()) {
    MemorySegment input = arena.allocate(1024);
    callNativeSynchronously(input);
}
~~~

Chỉ đóng arena sau khi native function đã trả về và không còn giữ pointer.

### 11.2. Shared memory

Dùng shared arena khi nhiều thread cần truy cập cùng segment:

~~~java
try (Arena arena = Arena.ofShared()) {
    MemorySegment shared = arena.allocate(4096);
    // Truyền segment cho các thread được phép truy cập.
}
~~~

Cần lock, atomic protocol hoặc cơ chế đồng bộ native để tránh data race. Shared arena chỉ cho phép truy cập từ nhiều thread; nó không bảo đảm hai thao tác ghi không xung đột.

### 11.3. Native side và Java Memory Model

Java Memory Model điều phối các truy cập Java. Nếu native code đọc/ghi cùng vùng nhớ, cần một hợp đồng đồng bộ xuyên ranh giới. Không giả định việc gọi native function tự động tạo mọi quan hệ happens-before mà ứng dụng cần.

Hãy quy định rõ ai ghi trước, ai đọc sau, cách publish dữ liệu, cách báo hoàn tất và cách tránh truy cập đồng thời khi một bên đang giải phóng memory.

## 12. Native access restrictions và quyền module

Từ JDK 24, native access policy được đưa vào giai đoạn cảnh báo để chuẩn bị hạn chế việc gọi native code từ module chưa được cấp quyền tường minh. Điều này liên quan cả FFM và JNI.

Các cấu hình thường gặp:

~~~shell
# Tất cả code trên classpath (unnamed modules)
java --enable-native-access=ALL-UNNAMED -jar app.jar

# Chỉ module có tên được chỉ định
java --enable-native-access=com.example.nativebridge -m com.example.app/com.example.Main
~~~

Nên cấp quyền cho module chứa native bridge thay vì mở rộng quyền cho toàn bộ ứng dụng khi có thể. Với module path, xác minh tên module thực tế. Với classpath, code nằm trong unnamed module nên ALL-UNNAMED thường được dùng.

Chính sách cảnh báo/hạn chế có thể tiến triển ở các JDK sau. Hãy kiểm tra startup warnings và release notes. Không tắt cảnh báo một cách máy móc; xác định module nào đang gọi native access và cấp quyền có chủ đích.

## 13. Chẩn đoán FFM và native memory

### 13.1. Ghi nhận runtime

Bắt đầu bằng:

~~~shell
java -version
jcmd <pid> VM.version
jcmd <pid> VM.flags -all
~~~

Ghi lại:
- JDK vendor/version/build.
- Native-access flags.
- OS và architecture.
- Đường dẫn, version và architecture của thư viện native.
- Các cờ heap, direct memory và NMT.

### 13.2. Native Memory Tracking

NMT có thể giúp quan sát một số nhóm native memory do HotSpot quản lý:

~~~shell
java -XX:NativeMemoryTracking=summary --enable-native-access=ALL-UNNAMED -jar app.jar
~~~

Sau đó:

~~~shell
jcmd <pid> VM.native_memory summary scale=MB
jcmd <pid> VM.native_memory baseline
jcmd <pid> VM.native_memory summary.diff scale=MB
~~~

NMT không phải bản kê đầy đủ mọi allocation từ JNI, thư viện native hoặc allocator bên thứ ba. Không kết luận native memory không tăng chỉ vì NMT không thể hiện một category tương ứng.

### 13.3. BufferPoolMXBean không đo mọi FFM allocation

BufferPoolMXBean hữu ích để đo NIO direct và mapped buffers. Native memory được cấp phát qua Arena/MemorySegment không tự động được tính là direct-buffer pool. Hãy kết hợp NMT, process RSS, OS mapping và metrics của chính thư viện native.

### 13.4. JFR và crash diagnostics

JFR có thể giúp ghép native method samples, thread activity, allocation và GC trong timeline. Khi JVM crash trong native code, xem fatal error log (thường là hs_err_pid file), native stack, library list và core dump theo cấu hình OS.

Không phải mọi native allocation hoặc memory corruption đều có event JFR trực tiếp. JFR là một phần của chẩn đoán, không thay thế debugger, sanitizer hoặc crash dump.

## 14. Quy trình tích hợp FFM vào ứng dụng

1. **Chốt baseline JDK:** ưu tiên JDK 22+ để dùng API final; nếu dùng JDK 17–21, ghi rõ incubator/preview release và chấp nhận migration.
2. **Xác định native boundary:** liệt kê hàm, struct, callback và vùng memory cần trao đổi.
3. **Đọc header/ABI:** xác minh kiểu C, calling convention, alignment, ownership và error contract.
4. **Chọn lifetime:** confined hay shared arena; xác định ai đóng arena và khi nào native side ngừng dùng pointer.
5. **Mô tả layout:** dùng canonical C layouts khi phù hợp; kiểm tra struct size/alignment/offset với compiler native.
6. **Tạo symbol lookup và descriptor:** kiểm tra symbol name, function signature và return semantics.
7. **Cấp native access:** chỉ bật cho module cần thiết theo JDK policy.
8. **Kiểm thử biên:** null, length 0, kích thước lớn, alignment, error return, timeout và concurrent access.
9. **Kiểm tra lifecycle:** không use-after-free, không leak arena, callback stub sống đủ lâu và native resource được giải phóng.
10. **Đo hiệu năng:** so sánh FFM với JNI hiện tại trên cùng workload; đo call overhead, copy, allocation và CPU.
11. **Triển khai theo giai đoạn:** canary, crash monitoring, native memory metrics và rollback plan.
12. **Nâng cấp có kiểm soát:** loại bỏ preview flags/imports, kiểm tra native-access warnings và build cho từng JDK mục tiêu.

## 15. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| FFM final từ JDK 17 | JDK 17/18 là incubator; JDK 19–21 là preview; JDK 22 mới final |
| Mã preview JDK 21 chạy nguyên vẹn trên JDK 22 | API đã thay đổi; phải migrate sang java.lang.foreign final API |
| FFM thay thế JNI trong mọi trường hợp | FFM phù hợp nhiều C ABI boundary; JNI vẫn cần cho legacy và tích hợp sâu |
| MemorySegment nào cũng là native pointer | Segment có thể backed bởi Java heap hoặc ByteBuffer; không phải segment nào cũng truyền được cho native linker |
| Bounds checking bảo vệ cả native code | Kiểm tra Java-side segment access không ngăn C function ghi vượt pointer |
| Arena.ofShared tự đồng bộ dữ liệu | Shared chỉ cho phép nhiều thread truy cập; vẫn cần synchronization |
| Đóng arena chỉ giải phóng object Java | Arena đóng làm native segment hết lifetime và native storage được giải phóng theo hợp đồng |
| Native code có thể giữ pointer sau khi arena đóng | Đây là use-after-free; arena phải sống tới khi native side ngừng dùng pointer |
| C long luôn là Java long | Kích thước C long phụ thuộc ABI; dùng canonical layouts |
| MaxDirectMemorySize giới hạn FFM native allocations | FFM Arena allocations không thuộc NIO direct-buffer cap chỉ vì đều ở ngoài heap |
| FFM làm native code an toàn tuyệt đối | Native function vẫn có thể crash hoặc corrupt toàn bộ JVM |
| Không cần native-access flag sau JDK 22 | API final vẫn chịu native-access policy của JDK; JDK 24 đưa vào cảnh báo |
| JFR/NMT ghi mọi native allocation | Các công cụ có phạm vi đo riêng; cần kết hợp OS và library metrics |

## 16. Ghi nhớ

- FFM là API Java để gọi native function và truy cập native memory bằng các abstraction có layout và lifetime.
- JDK 17–18: incubator; JDK 19–21: preview; JDK 22: final theo JEP 454.
- JDK 22+ dùng package java.lang.foreign; không dùng lại API incubator/preview cũ.
- MemorySegment biểu diễn vùng nhớ có kích thước và lifetime; thao tác Java-side có bounds/lifetime checks.
- Arena quản lý allocation và giải phóng native memory; ưu tiên confined/shared arena có đóng tường minh.
- Shared arena không tự cung cấp mutual exclusion; native và Java side cần protocol đồng bộ.
- MemoryLayout mô tả primitive, sequence, struct, padding và alignment.
- Dùng canonical C layouts để xử lý khác biệt LP64/LLP64, size_t, long và pointer.
- Linker, SymbolLookup và FunctionDescriptor tạo downcall; upcallStub tạo callback từ native về Java.
- Native code vẫn có thể crash hoặc corrupt process nếu pointer, descriptor hoặc lifetime sai.
- JDK 24 đưa native-access warnings vào lộ trình hạn chế; cấp quyền tường minh cho module cần native access.
- FFM native allocation không đồng nghĩa NIO direct-buffer memory; MaxDirectMemorySize không phải tổng native cap.
- Dùng JNI khi có lý do tương thích hoặc tích hợp sâu; chọn FFM khi C ABI và lifetime có thể mô tả rõ.
- Khi tích hợp, xác minh ABI, lifetime, error contract, native-access flags và đo trên đúng JDK/OS.

Khi chọn FFM, hãy xác định trước JDK mục tiêu và ABI của thư viện native. Từ JDK 22, MemorySegment, Arena, MemoryLayout và Linker cung cấp API chuẩn để quản lý native memory và gọi hàm C. Thành công của tích hợp phụ thuộc vào descriptor đúng, lifetime không bị rút ngắn, native access được cấp đúng module và phép đo trên môi trường triển khai thực tế.

## Tài liệu phiên bản tham khảo

- JEP 412 — Foreign Function & Memory API (Incubator): https://openjdk.org/jeps/412
- JEP 419 — Foreign Function & Memory API (Second Incubator): https://openjdk.org/jeps/419
- JEP 424 — Foreign Function & Memory API (Preview): https://openjdk.org/jeps/424
- JEP 434 — Foreign Function & Memory API (Second Preview): https://openjdk.org/jeps/434
- JEP 442 — Foreign Function & Memory API (Third Preview): https://openjdk.org/jeps/442
- JEP 454 — Foreign Function & Memory API: https://openjdk.org/jeps/454
- JEP 472 — Prepare to Restrict the Use of JNI: https://openjdk.org/jeps/472
- Java 22 Foreign Function & Memory API package: https://docs.oracle.com/en/java/javase/22/docs/api/java.base/java/lang/foreign/package-summary.html

