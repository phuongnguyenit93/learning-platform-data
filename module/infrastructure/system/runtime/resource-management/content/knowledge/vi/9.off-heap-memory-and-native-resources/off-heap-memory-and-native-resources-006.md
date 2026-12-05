# Foreign Function and Memory API theo phiên bản JDK sử dụng

Ứng dụng Java đôi khi cần làm việc với bộ nhớ ngoài heap hoặc gọi hàm từ thư viện native viết bằng C/C++. Các tình huống thường gặp gồm xử lý ảnh/video, nén dữ liệu, mã hóa, driver, thư viện khoa học, networking và tích hợp với hệ thống cũ. Trước đây, Java thường dùng JNI hoặc các API native riêng của thư viện. JNI có thể làm được nhiều việc nhưng yêu cầu mã native, quy trình build theo nền tảng và quy tắc quản lý con trỏ, bộ nhớ khá phức tạp.

Foreign Function and Memory API (FFM) cung cấp một mô hình Java thống nhất để cấp phát, truy cập và giải phóng native memory, mô tả bố cục dữ liệu, tra cứu symbol trong thư viện native và gọi hàm theo ABI của nền tảng. API cũng cung cấp cơ chế quản lý vòng đời và kiểm tra giới hạn truy cập cho các vùng nhớ được biểu diễn bằng MemorySegment.

Điều quan trọng là FFM đã thay đổi qua nhiều phiên bản JDK. Code dùng jdk.incubator.foreign của JDK 17–20 không thể được coi là code tương thích trực tiếp với API java.lang.foreign đã ổn định từ JDK 22. Khi xây dựng hoặc nâng cấp ứng dụng, cần xác định JDK mục tiêu trước, sau đó chọn đúng package, kiểu quản lý vòng đời và cách bật quyền truy cập native.

Bài học thuộc phạm vi **RUNTIME_RESOURCE_MANAGEMENT**: quản lý CPU, heap và off-heap, thread, file, socket, connection pool và buffer; kiểm soát vòng đời cấp phát/thu hồi, đặt timeout, giới hạn tải và theo dõi JVM/container. Trọng tâm là dùng FFM theo đúng phiên bản JDK để làm việc với native memory an toàn hơn và tránh rò rỉ hoặc truy cập vùng nhớ đã hết vòng đời.

## 1. Foreign Function and Memory API giải quyết vấn đề gì?

FFM gồm hai nhóm năng lực có liên quan:

- **Memory API:** biểu diễn vùng nhớ bằng MemorySegment, mô tả cấu trúc bằng MemoryLayout, truy cập dữ liệu theo kiểu và quản lý thời gian sống bằng Arena.
- **Foreign Function API:** liên kết với hàm native thông qua Linker, tra cứu địa chỉ hàm bằng SymbolLookup, mô tả chữ ký C bằng FunctionDescriptor và gọi hàm thông qua MethodHandle.

Các năng lực này cho phép Java:

- Cấp phát vùng nhớ native ngoài heap và giải phóng theo một ranh giới vòng đời xác định.
- Đọc/ghi dữ liệu native có kiểm tra giới hạn và alignment theo layout.
- Mô tả struct, union, array và kiểu dữ liệu có kích thước cụ thể.
- Gọi hàm trong thư viện native mà không cần viết lớp JNI wrapper cho từng hàm.
- Tạo callback để mã native gọi ngược vào Java thông qua upcall stub.
- Làm việc với vùng nhớ được ánh xạ từ file hoặc được chia sẻ từ API khác.

FFM không biến native memory thành heap do GC quản lý. MemorySegment là đối tượng Java đại diện cho một vùng nhớ; dữ liệu native mà segment trỏ tới vẫn có vòng đời riêng. Nếu arena đã đóng hoặc native allocation đã được giải phóng, việc truy cập segment có thể thất bại hoặc gây lỗi nghiêm trọng nếu vùng nhớ được quản lý sai bên ngoài API.

FFM cũng không tự động làm một thư viện native trở nên an toàn. Người phát triển vẫn phải hiểu ABI, kích thước kiểu C, alignment, ownership của con trỏ, quy tắc giải phóng và thread-safety của thư viện.

## 2. Các mốc API theo phiên bản JDK

Đây là điểm đầu tiên cần xác định trước khi viết code.

| Phiên bản JDK | Trạng thái FFM | Package/mô hình đáng chú ý |
|---|---|---|
| JDK 17 | Incubator đầu tiên | jdk.incubator.foreign; API và mô hình scope còn thử nghiệm |
| JDK 18 | Incubator tiếp theo | Tiếp tục thay đổi API trong module incubator |
| JDK 19–20 | Incubator | Các bản cập nhật tiếp tục hoàn thiện Memory/Linker API; tên kiểu và vòng đời vẫn khác bản ổn định |
| JDK 21 | Preview | API chuyển sang java.lang.foreign, dùng Arena, MemorySegment, Linker |
| JDK 22 | Final | FFM được hoàn thiện qua JEP 454; java.lang.foreign là API ổn định |
| JDK 23 trở đi | API đã final | Dùng nền tảng API java.lang.foreign; kiểm tra release notes nếu phụ thuộc tính năng mới hoặc hành vi theo JDK |

### 2.1. JDK 17–20: incubator API

Các bản JDK 17–20 cung cấp FFM dưới dạng incubator trong module jdk.incubator.foreign. Code cần bật module khi biên dịch/chạy, ví dụ:

~~~bash
javac --add-modules jdk.incubator.foreign Example.java
java --add-modules jdk.incubator.foreign Example
~~~

Trong các phiên bản này, API đã thay đổi qua từng lần incubate. Những ví dụ cũ có thể dùng các kiểu như CLinker, ResourceScope, MemoryAddress, MemoryAccess hoặc cách tạo segment khác với API hiện tại. Không lấy code từ JDK 17/18 rồi chỉ đổi import để chạy trên JDK 22.

Khi phải duy trì ứng dụng trên JDK 17–20, hãy đọc tài liệu đúng phiên bản và cố định JDK/module trong build. Nếu đang lên kế hoạch nâng cấp, nên tạo một lớp adapter nội bộ để cô lập API incubator, sau đó chuyển adapter sang API final khi nâng JDK.

### 2.2. JDK 21: preview API

JDK 21 chuyển API sang package java.lang.foreign và giới thiệu mô hình dựa trên Arena, MemorySegment, Linker và SymbolLookup. Tuy nhiên, đây vẫn là preview feature. Khi biên dịch và chạy cần bật preview tương ứng:

~~~bash
javac --release 21 --enable-preview Example.java
java --enable-preview Example
~~~

Preview API không phải hợp đồng ổn định. Một bản preview sau có thể thay đổi chữ ký hoặc cách sử dụng so với bản trước. Code JDK 21 cần được kiểm tra và chuyển đổi trước khi build trên JDK 22.

### 2.3. JDK 22 trở đi: API final

FFM được hoàn thiện trong JDK 22 theo JEP 454. Với JDK 22 trở đi, dùng package java.lang.foreign và mô hình Arena/MemorySegment/Linker ổn định:

~~~java
import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;

try (Arena arena = Arena.ofConfined()) {
    MemorySegment segment = arena.allocate(1024);
    // Sử dụng segment trong thời gian arena còn mở.
}
// Arena đóng; segment native do arena quản lý hết hiệu lực.
~~~

Ví dụ trên dùng API final từ JDK 22. Không cần --enable-preview để sử dụng FFM final. Với code trên classpath hoặc module chưa được cấp quyền native access, một số thao tác liên kết/gọi native cần bật quyền tương ứng; phần này được trình bày ở mục native access.

Đối với JDK mới hơn, nên lấy tài liệu API của đúng JDK đang triển khai. Các khái niệm và API final nêu trong bài là nền tảng, nhưng tùy chọn JVM, giới hạn native access và chi tiết triển khai có thể thay đổi theo release.

## 3. Chọn chiến lược theo JDK mục tiêu

Trước khi viết hoặc nâng cấp FFM, hãy trả lời:

1. Ứng dụng phải chạy trên JDK nào ở production?
2. Build có thể yêu cầu đúng JDK đó hay phải hỗ trợ nhiều phiên bản?
3. API FFM đang dùng là incubator, preview hay final?
4. Thư viện native có sẵn cho các hệ điều hành và kiến trúc CPU cần hỗ trợ không?
5. Ai sở hữu vùng nhớ và ai chịu trách nhiệm giải phóng?
6. Module/classpath có được cấp quyền native access theo chính sách triển khai không?

Nếu dự án còn chạy JDK 17, không thể sử dụng API final java.lang.foreign như thể có sẵn trong JDK đó. Có thể tiếp tục dùng JNI hoặc API incubator với sự chấp nhận rõ ràng về rủi ro nâng cấp; với dự án mới, nên cân nhắc nâng lên JDK có FFM final nếu yêu cầu sản phẩm cho phép.

Không nên duy trì nhiều nhánh code FFM khác nhau rải rác khắp ứng dụng. Hãy cô lập tương tác native sau một interface Java, ví dụ NativeImageCodec, NativeCompressor hoặc NativeCryptoProvider. Các thành phần nghiệp vụ gọi interface; lớp triển khai riêng chịu trách nhiệm về phiên bản API, thư viện, layout và vòng đời.

## 4. Các thành phần cốt lõi trong API final

| Kiểu | Vai trò |
|---|---|
| Arena | Quản lý vòng đời của các segment được cấp phát hoặc liên kết với arena |
| MemorySegment | Đại diện cho một vùng nhớ có kích thước và phạm vi truy cập xác định |
| MemoryLayout | Mô tả cấu trúc, kích thước, alignment và thành phần dữ liệu |
| ValueLayout | Mô tả kiểu giá trị như byte, short, int, long, float, double và địa chỉ |
| Linker | Liên kết chữ ký Java với calling convention của nền tảng |
| SymbolLookup | Tra cứu symbol/hàm trong thư viện hoặc môi trường native |
| FunctionDescriptor | Mô tả kiểu trả về và tham số của hàm native |
| MethodHandle | Đại diện lời gọi hàm đã liên kết để gọi từ Java |

Các kiểu này phối hợp với nhau. Arena kiểm soát lifetime; MemorySegment xác định vùng nhớ; MemoryLayout xác định cách diễn giải byte; Linker và FunctionDescriptor mô tả lời gọi; SymbolLookup tìm địa chỉ hàm.

## 5. Arena và vòng đời native memory

Native memory không được GC thu hồi giống object heap. Vì vậy, FFM đưa ra Arena để xác định ai sở hữu vùng nhớ và khi nào vùng nhớ hết hiệu lực.

Các kiểu arena phổ biến trong API final:

| Arena | Đặc điểm | Trường hợp sử dụng |
|---|---|---|
| Arena.ofConfined() | Arena có thread owner; thao tác truy cập/đóng tuân theo confinement | Request hoặc thao tác đồng bộ trong một thread |
| Arena.ofShared() | Có thể truy cập từ nhiều thread; caller tự đồng bộ dữ liệu dùng chung | Vùng nhớ dùng chung giữa các worker |
| Arena.global() | Vòng đời gắn với tiến trình; không đóng tường minh | Dữ liệu native cần tồn tại suốt thời gian JVM |
| Arena.ofAuto() | Vòng đời được quản lý tự động; không phù hợp khi cần thời điểm giải phóng xác định | Trường hợp chấp nhận thu hồi không xác định thời điểm |

### 5.1. Arena.ofConfined()

Đây thường là lựa chọn tốt cho vùng nhớ chỉ dùng trong một luồng xử lý:

~~~java
import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;

void processRequest() {
    try (Arena arena = Arena.ofConfined()) {
        MemorySegment scratch = arena.allocate(64 * 1024);
        performNativeWork(scratch);
    }
}
~~~

Khi rời khỏi try-with-resources, arena đóng và các allocation do arena quản lý được giải phóng. Segment không còn được phép truy cập sau khi arena đóng. Cách này tạo ranh giới lifetime dễ đọc và giảm nguy cơ quên giải phóng.

Không trả một segment thuộc confined arena ra ngoài phạm vi đã đóng. Nếu cần kết quả tồn tại lâu hơn, hãy sao chép dữ liệu cần thiết sang heap object hoặc cấp phát trong arena có vòng đời phù hợp.

### 5.2. Arena.ofShared()

Dùng shared arena khi nhiều thread cần truy cập cùng segment:

~~~java
try (Arena arena = Arena.ofShared()) {
    MemorySegment shared = arena.allocate(4096);
    executor.submit(() -> updateNativeBuffer(shared));
    executor.submit(() -> inspectNativeBuffer(shared));
    waitForTasksToFinish();
}
~~~

Đây là ví dụ minh họa; waitForTasksToFinish() phải bảo đảm mọi tác vụ đã hoàn tất trước khi đóng arena. Shared arena cho phép truy cập từ nhiều thread nhưng không tự đồng bộ dữ liệu. Nếu hai thread ghi cùng vị trí hoặc một thread đọc khi thread khác đang ghi, ứng dụng vẫn cần lock, atomic protocol hoặc quy tắc ownership phù hợp.

Không đóng shared arena khi vẫn còn thread có thể truy cập segment. Đóng arena là ranh giới thu hồi; cần dừng/đợi worker, callback và native call hoàn tất trước.

### 5.3. Arena.global() và Arena.ofAuto()

Arena.global() phù hợp với dữ liệu có vòng đời bằng JVM, nhưng allocation trong arena này không được giải phóng tường minh trước khi tiến trình kết thúc. Không dùng global arena cho request hoặc buffer có thể tạo thường xuyên vì native memory có thể tích lũy trong suốt vòng đời tiến trình.

Arena.ofAuto() dùng cơ chế thu hồi tự động khi arena không còn được giữ tham chiếu. Cách này có thể hữu ích khi chấp nhận lifetime không xác định, nhưng không thay thế quản lý tài nguyên tường minh cho socket, buffer hoặc vùng nhớ lớn cần giải phóng sớm. Với server xử lý tải liên tục, arena có ranh giới đóng rõ ràng thường dễ dự đoán hơn.

## 6. Cấp phát và truy cập MemorySegment

Với API final, có thể cấp phát native memory từ arena:

~~~java
import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;

try (Arena arena = Arena.ofConfined()) {
    MemorySegment segment = arena.allocate(16);
    segment.set(ValueLayout.JAVA_INT, 0, 42);
    segment.set(ValueLayout.JAVA_LONG, 8, 9000L);

    int count = segment.get(ValueLayout.JAVA_INT, 0);
    long timestamp = segment.get(ValueLayout.JAVA_LONG, 8);
}
~~~

Mỗi thao tác truy cập chỉ định layout và offset. FFM kiểm tra giới hạn segment và các ràng buộc alignment của layout; truy cập vượt kích thước hoặc sai alignment sẽ phát sinh lỗi thay vì âm thầm đọc/ghi một vùng không thuộc segment.

Khi cấp phát, có thể chỉ định alignment:

~~~java
MemorySegment aligned = arena.allocate(256, 16);
~~~

Alignment cần phù hợp với cấu trúc mà native library mong đợi. Không tự chọn alignment tùy ý nếu dữ liệu sẽ được truyền sang C; hãy dùng layout hoặc ABI tương ứng.

### 6.1. MemorySegment không đồng nghĩa với native memory

MemorySegment là abstraction cho vùng nhớ, không phải mọi segment đều được cấp phát ngoài heap. API có thể tạo segment từ heap array, ByteBuffer, file mapping hoặc native allocation. Cần xác định nguồn và ownership của segment trước khi quyết định ai được đóng hoặc giữ nó.

Ví dụ:

~~~java
byte[] bytes = new byte[1024];
MemorySegment heapSegment = MemorySegment.ofArray(bytes);
~~~

Segment trên đại diện cho mảng byte trên heap. Không thể giải phóng nó bằng cách đóng một arena native. Tương tự, segment tạo từ buffer hoặc file mapping phải tuân theo vòng đời của nguồn tương ứng.

## 7. MemoryLayout, kiểu dữ liệu và ABI

Native code nhìn dữ liệu theo quy tắc ABI của nền tảng: kích thước kiểu C, alignment, padding, byte order và cách truyền tham số. Không được giả định long trong Java luôn tương ứng với long trong C hoặc mọi struct có thể được mô tả bằng cách nối các field liên tục.

MemoryLayout mô tả bố cục dữ liệu:

- ValueLayout: kiểu scalar như byte, short, int, long, float, double, address.
- SequenceLayout: dãy phần tử cùng kiểu, thường dùng cho array.
- GroupLayout: nhóm các field theo thứ tự với structLayout(), hoặc mô tả các field dùng chung vùng byte với unionLayout(); cần chú ý padding/alignment.
- paddingLayout: khoảng trống cần thiết để khớp layout native.

Ví dụ mô tả struct đơn giản:

~~~java
import java.lang.foreign.MemoryLayout;
import java.lang.foreign.ValueLayout;

MemoryLayout pointLayout = MemoryLayout.structLayout(
        ValueLayout.JAVA_INT.withName("x"),
        ValueLayout.JAVA_INT.withName("y")
);
~~~

Struct trên có hai trường int. Với struct C thực tế, cần xác minh kích thước và alignment theo compiler/ABI. Dùng Linker.nativeLinker().canonicalLayouts() để tham chiếu các layout C canonical mà linker cung cấp, thay vì tự giả định mọi kiểu C có cùng kích thước trên mọi nền tảng.

Các kiểu như size_t, long, wchar_t, pointer và struct có thể khác nhau giữa LP64, LLP64 và các ABI khác. Ví dụ, C long là 64-bit trên nhiều Unix 64-bit nhưng thường 32-bit trên Windows 64-bit. Java long luôn là 64-bit; vì vậy, không ánh xạ máy móc.

## 8. Đọc/ghi field theo layout

Sau khi có layout, có thể lấy offset của field và truy cập segment. Ví dụ dưới đây minh họa struct gồm hai số nguyên:

~~~java
import java.lang.foreign.Arena;
import java.lang.foreign.MemoryLayout;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;

MemoryLayout pointLayout = MemoryLayout.structLayout(
        ValueLayout.JAVA_INT.withName("x"),
        ValueLayout.JAVA_INT.withName("y")
);

long xOffset = pointLayout.byteOffset(
        MemoryLayout.PathElement.groupElement("x"));
long yOffset = pointLayout.byteOffset(
        MemoryLayout.PathElement.groupElement("y"));

try (Arena arena = Arena.ofConfined()) {
    MemorySegment point = arena.allocate(pointLayout);
    point.set(ValueLayout.JAVA_INT, xOffset, 10);
    point.set(ValueLayout.JAVA_INT, yOffset, 20);
}
~~~

Đoạn code minh họa truy cập field theo offset được layout tính. Nếu struct C có padding, hãy thêm padding layout hoặc dùng canonical layout phù hợp. Không dùng JAVA_INT thay cho C int trong mọi trường hợp nếu ABI cần được mô tả chính xác; xác minh layout canonical của linker và tài liệu thư viện.

## 9. Gọi hàm native bằng Linker

Linker.nativeLinker() cung cấp linker tương ứng với ABI native của tiến trình. SymbolLookup tìm symbol trong thư viện đã nạp; FunctionDescriptor mô tả kiểu trả về và tham số; downcallHandle tạo MethodHandle để gọi hàm từ Java. Với chữ ký C, ưu tiên lấy layout từ linker.canonicalLayouts() để khớp ABI của nền tảng.

Ví dụ giả sử thư viện C có hàm:

~~~c
int add(int left, int right);
~~~

Code Java theo API final:

~~~java
import java.lang.foreign.Arena;
import java.lang.foreign.FunctionDescriptor;
import java.lang.foreign.Linker;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.SymbolLookup;
import java.lang.invoke.MethodHandle;
import java.nio.file.Path;

static int callAdd() throws Throwable {
    Linker linker = Linker.nativeLinker();
    try (Arena arena = Arena.ofConfined()) {
        SymbolLookup library = SymbolLookup.libraryLookup(
                Path.of("/opt/app/lib/libsample.so"), arena);
        MemorySegment addSymbol = library.find("add")
                .orElseThrow(() -> new IllegalStateException("Không tìm thấy add"));

        var cInt = linker.canonicalLayouts().get("int");
        FunctionDescriptor descriptor = FunctionDescriptor.of(cInt, cInt, cInt);
        MethodHandle add = linker.downcallHandle(addSymbol, descriptor);
        return (int) add.invokeExact(10, 20);
    }
}
~~~

Đường dẫn trong ví dụ là đường dẫn tuyệt đối đến thư viện Linux; Windows và macOS có quy tắc đặt tên khác. Thư viện phải được build cho đúng hệ điều hành, kiến trúc CPU và ABI của tiến trình. Chữ ký descriptor phải khớp chính xác với hàm C; sai kiểu trả về hoặc tham số có thể gây kết quả sai hoặc crash JVM.

invokeExact là lời gọi có kiểu tĩnh chính xác. Kiểu biến nhận kết quả và kiểu tham số phải khớp method type của handle. Vì lời gọi native có thể ném Throwable, method bao quanh cần khai báo hoặc xử lý phù hợp.

Không truyền con trỏ, struct hoặc chuỗi tùy ý chỉ vì chúng có thể biểu diễn thành MemorySegment. Phải hiểu quy ước truyền tham số và ownership mà thư viện native yêu cầu.

## 10. Tra cứu thư viện và symbol

Các nguồn tra cứu thường dùng:

- SymbolLookup.libraryLookup(path, arena): nạp/tra cứu symbol từ thư viện cụ thể; vòng đời lookup gắn với arena.
- SymbolLookup.loaderLookup(): tra cứu symbol từ thư viện đã được nạp qua class loader hoặc cơ chế tương ứng.
- SymbolLookup.systemLookup(): tra cứu symbol từ các thư viện hệ thống mà JVM cung cấp cho lookup.

Nên dùng đường dẫn thư viện đã được kiểm soát bởi ứng dụng hoặc môi trường triển khai. Không nhận đường dẫn tùy ý từ request bên ngoài rồi nạp thư viện native; việc đó có thể thực thi mã tùy ý với quyền của tiến trình.

Symbol có thể không tồn tại hoặc tên bị thay đổi do name mangling, visibility hoặc cách build. Với C++, cần cung cấp C ABI ổn định, thường thông qua extern "C" ở phía thư viện, hoặc dùng một lớp C wrapper nhỏ để tránh phụ thuộc vào ABI C++ cụ thể.

## 11. Native access và quyền của JVM

Một số thao tác FFM có thể truy cập native memory hoặc thực thi native code và được xem là restricted operations. Tùy JDK, JVM có thể phát cảnh báo hoặc yêu cầu cấp quyền native access rõ ràng.

Với code trên classpath, cấu hình thường dùng:

~~~bash
java --enable-native-access=ALL-UNNAMED -jar service.jar
~~~

Với ứng dụng dùng named module, chỉ định module được phép:

~~~bash
java --enable-native-access=com.example.nativebridge -m com.example.app/com.example.Main
~~~

Chỉ cấp quyền cho module thực sự cần native access. Không bật rộng cho toàn bộ ứng dụng nếu có thể cô lập lớp native bridge. Hãy đọc cảnh báo của JDK mục tiêu và tài liệu bảo mật của release đang chạy vì chính sách native access có thể thay đổi theo phiên bản.

Native access là ranh giới bảo mật, không phải kiểm tra an toàn cho dữ liệu. Khi đã được cấp quyền, code vẫn phải xác thực đường dẫn thư viện, giới hạn kích thước, kiểm soát con trỏ và bảo đảm lifetime.

## 12. Upcall: native code gọi ngược vào Java

FFM hỗ trợ tạo upcall stub để native code gọi một MethodHandle Java theo function descriptor. Stub này thường cần sống trong suốt thời gian native library có thể gọi nó, vì vậy phải gắn với arena có vòng đời đủ dài.

Các trường hợp sử dụng:

- Thư viện C yêu cầu callback khi hoàn tất thao tác bất đồng bộ.
- Native library thông báo tiến độ hoặc sự kiện.
- API C nhận function pointer làm callback handler.

Khi thiết kế callback:

- Không đóng arena chứa upcall stub khi native code vẫn có thể gọi.
- Không giữ lock lâu hoặc thực hiện công việc blocking trong callback nếu native library gọi từ thread riêng.
- Xác định rõ thread nào thực hiện callback và có được phép gọi API Java liên quan hay không.
- Bắt và xử lý exception trong callback; không để exception Java thoát tùy tiện qua ranh giới native.
- Có cơ chế unregister callback và chờ callback đang chạy kết thúc trước khi giải phóng stub.

Vòng đời callback là một phần của quản lý native resource. Một stub bị giải phóng trong khi native code vẫn giữ function pointer có thể gây crash hoặc hành vi không xác định.

## 13. Ownership: ai giải phóng native memory?

Đây là nguyên tắc quan trọng nhất khi làm việc với con trỏ và vùng nhớ native. Có ba tình huống thường gặp:

1. **Java cấp phát qua Arena:** arena sở hữu allocation và giải phóng khi đóng. Không gọi thêm free() từ C cho cùng vùng nhớ.
2. **Thư viện native cấp phát và trả con trỏ:** thư viện thường quy định hàm giải phóng tương ứng. Đóng arena không tự động giải phóng allocation mà thư viện đã tạo.
3. **Java chỉ mượn vùng nhớ do bên ngoài sở hữu:** Java không được giải phóng vùng nhớ; cần biết thời điểm chủ sở hữu bên ngoài có thể thu hồi.

Không gọi free() hai lần, không dùng allocator khác với allocator đã cấp phát, và không giữ segment sau khi chủ sở hữu đã giải phóng vùng nhớ. free() của C runtime không nhất thiết tương thích với allocator của một thư viện khác hoặc allocator riêng của framework.

Nếu thư viện cung cấp cặp hàm create/destroy, allocate/release hoặc open/close, hãy dùng đúng cặp đó. Gói thao tác tạo và hủy trong một class Java triển khai AutoCloseable để ownership rõ ràng:

~~~java
final class NativeHandle implements AutoCloseable {
    private final MemorySegment handle;
    private boolean closed;

    NativeHandle(MemorySegment handle) {
        this.handle = handle;
    }

    MemorySegment handle() {
        if (closed) {
            throw new IllegalStateException("Handle đã đóng");
        }
        return handle;
    }

    @Override
    public void close() {
        if (!closed) {
            destroyNativeHandle(handle);
            closed = true;
        }
    }
}
~~~

Đây là cấu trúc minh họa. destroyNativeHandle phải gọi đúng hàm hủy của thư viện và cần xử lý lỗi theo chữ ký thật. Nếu thao tác hủy thất bại, trạng thái closed cần phản ánh hợp đồng của thư viện; không đánh dấu đã giải phóng thành công khi chưa biết kết quả. Nếu class được dùng đồng thời nhiều thread, cần đồng bộ hóa ownership và đóng.

## 14. Giới hạn kích thước và alignment khi dùng native memory

Native memory có thể làm tiến trình OOM dù heap còn dư. Vì vậy, áp dụng các giới hạn giống như với heap:

- Giới hạn tổng byte native được cấp phát cho một request hoặc một tác vụ.
- Giới hạn số segment/buffer sống đồng thời.
- Đặt giới hạn payload và kích thước dữ liệu truyền sang native library.
- Đặt timeout cho native call nếu thư viện hỗ trợ cancellation hoặc timeout.
- Không cấp phát dựa trên kích thước do client gửi mà chưa kiểm tra overflow và maximum.

Khi tính kích thước array hoặc struct, tránh tràn số nguyên:

~~~java
if (elementCount < 0 || elementSize <= 0) {
    throw new IllegalArgumentException("Kích thước phần tử không hợp lệ");
}
long bytes = Math.multiplyExact((long) elementCount, elementSize);
if (bytes > MAX_NATIVE_BYTES) {
    throw new IllegalArgumentException("Native allocation vượt giới hạn");
}
MemorySegment data = arena.allocate(bytes, alignment);
~~~

Math.multiplyExact phát sinh ArithmeticException nếu phép nhân tràn. Cần kiểm tra elementCount không âm, elementSize hợp lệ và alignment phù hợp trước khi cấp phát.

Không cấp phát native memory theo kích thước chưa giới hạn từ request, file header hoặc dữ liệu từ native library. Một giá trị length sai có thể khiến ứng dụng cấp phát quá lớn hoặc truy cập ngoài vùng dữ liệu hợp lệ.

## 15. Thread-safety và chia sẻ segment

Confined arena chỉ cho phép truy cập từ thread sở hữu. Shared arena cho phép nhiều thread, nhưng không tự làm dữ liệu an toàn khi truy cập đồng thời.

Hãy chọn mô hình:

- Mỗi request/thread có arena riêng và không chia sẻ segment.
- Một shared arena được quản lý bởi component sở hữu, có synchronization rõ ràng.
- Sao chép dữ liệu nhỏ sang heap để chuyển qua thread khác nếu chi phí copy chấp nhận được.

Không đưa segment từ confined arena sang worker khác rồi đóng arena khi worker vẫn đang dùng. Với asynchronous native call, arena phải sống đến khi callback hoặc completion stage xác nhận native operation đã hoàn tất.

Nếu native library giữ pointer sau khi hàm trả về, segment phải sống lâu hơn thời gian native library giữ pointer. Hãy kiểm tra hợp đồng thư viện: hàm có copy dữ liệu ngay hay giữ lại pointer để dùng sau? Đây là khác biệt quan trọng giữa API đồng bộ và API bất đồng bộ.

## 16. Memory mapping và file-backed segment

FFM có thể làm việc với vùng nhớ ánh xạ từ file. Memory mapping hữu ích khi xử lý file lớn hoặc cần chia sẻ dữ liệu giữa Java và native code mà không đọc toàn bộ file vào heap.

Tuy nhiên, mapping không có nghĩa dữ liệu miễn phí hoặc không tiêu thụ memory. Các trang file được truy cập có thể trở thành resident trong bộ nhớ; container và hệ điều hành có cách accounting page cache riêng. File mapping cũng cần vòng đời, quyền truy cập và xử lý lỗi.

Khi dùng mapped segment:

- Đóng mapping/arena theo API và JDK đang dùng.
- Không xóa hoặc thay thế file khi mapping vẫn được sử dụng nếu hệ điều hành không hỗ trợ hành vi đó an toàn.
- Đồng bộ việc ghi và flush theo yêu cầu tính bền vững.
- Giới hạn kích thước file và vùng mapping.
- Theo dõi RSS, page fault và container memory.

## 17. So sánh FFM với JNI

| Tiêu chí | FFM API | JNI |
|---|---|---|
| Cách gọi native | Linker, symbol lookup, MethodHandle | Native method và JNI function table |
| Truy cập bộ nhớ | MemorySegment và MemoryLayout | Pointer và JNI APIs |
| Vòng đời | Arena và segment scope | Do code JNI/native tự quản lý |
| Kiểm tra giới hạn | Segment có bounds và lifetime checks trong API | Phụ thuộc code native |
| Build | Không cần viết JNI wrapper cho từng hàm, nhưng vẫn cần thư viện native | Cần build/duy trì native binding |
| Tính tương thích | Phụ thuộc JDK và ABI/thư viện | Phụ thuộc JNI và ABI/thư viện |
| Độ an toàn | Giảm một số lỗi nhờ abstraction, không loại bỏ lỗi native | Dễ phát sinh lỗi con trỏ nếu code không chặt |

FFM phù hợp khi muốn gọi C ABI, làm việc với native memory có cấu trúc và giảm lượng mã JNI glue. JNI vẫn có thể cần thiết cho API đặc thù, tích hợp cũ hoặc khi thư viện phụ thuộc sâu vào JNI. Không nên chuyển đổi chỉ vì FFM mới hơn; cần đánh giá hiệu năng, khả năng tương thích, quyền native access và chi phí vận hành.

## 18. Quy trình triển khai FFM theo phiên bản JDK

Một quy trình thực tế:

1. **Chốt JDK production:** xác định version/vendor và module/classpath; không suy đoán từ máy phát triển.
2. **Chọn đúng API:** incubator cho JDK 17–20 nếu buộc phải dùng, preview cho JDK 21, API final cho JDK 22 trở đi.
3. **Đọc ABI của thư viện:** xác định kiểu C, calling convention, struct layout, ownership và thread-safety.
4. **Thiết kế lớp native bridge:** cô lập Linker, SymbolLookup, MethodHandle và MemoryLayout khỏi code nghiệp vụ.
5. **Định nghĩa ownership:** xác định Arena nào sở hữu segment, ai đóng arena và native library có giữ pointer sau khi trả về không.
6. **Đặt giới hạn:** byte budget, số segment, concurrency, timeout và kích thước input/output.
7. **Cấp quyền native access:** chỉ cho module cần thiết và ghi lại cấu hình JVM trong deployment.
8. **Kiểm thử theo nền tảng:** chạy trên từng OS/architecture/ABI được hỗ trợ, kiểm tra kiểu dữ liệu, alignment và symbol.
9. **Kiểm tra lỗi:** thử symbol thiếu, thư viện không load, native call thất bại, callback đến muộn và đóng arena khi có công việc đang chạy.
10. **Đo tài nguyên:** theo dõi heap, direct/native memory, RSS, allocation, thời gian native call và số handle đang mở.
11. **Kiểm thử tải và vòng đời:** chạy nhiều request đồng thời, lặp create/destroy, timeout và shutdown; xác nhận native memory không tăng không giới hạn.
12. **Ghi rõ yêu cầu JDK:** tài liệu build/run phải nêu module, preview flag nếu có và native access flag.

Khi nâng từ JDK 21 lên JDK 22, không chỉ bỏ --enable-preview. Hãy kiểm tra lại code preview với API final, cập nhật import/chữ ký thay đổi và chạy test trên đúng JDK mục tiêu.

## 19. Các lỗi thường gặp

1. **Dùng package sai phiên bản:** code incubator, preview và final không tương thích trực tiếp.
2. **Không đóng Arena:** native allocation tồn tại lâu hơn cần thiết và có thể làm RSS tăng dần.
3. **Đóng Arena quá sớm:** native call hoặc worker còn dùng segment đã hết lifetime.
4. **Dùng global arena cho dữ liệu ngắn hạn:** bộ nhớ chỉ được thu hồi khi JVM kết thúc.
5. **Coi shared arena là tự thread-safe:** lifetime có thể chia sẻ nhưng dữ liệu vẫn cần synchronization.
6. **Ánh xạ kiểu Java sang kiểu C theo tên:** bỏ qua khác biệt kích thước, alignment và ABI.
7. **Không kiểm tra symbol và thư viện theo nền tảng:** lỗi load hoặc gọi nhầm ABI có thể làm JVM crash.
8. **Giải phóng sai allocator:** gọi free() cho vùng nhớ không được cấp bởi allocator tương ứng.
9. **Giữ pointer sau khi native call kết thúc:** không hiểu thư viện có copy hay giữ pointer bất đồng bộ.
10. **Bỏ qua native access policy:** deployment phát cảnh báo hoặc chặn restricted operation.
11. **Cấp phát theo size từ bên ngoài:** overflow hoặc payload lớn làm cạn native memory.
12. **Để exception thoát qua callback native:** làm hỏng giao thức gọi giữa Java và native.
13. **Không chờ callback/worker trước khi đóng arena:** giải phóng segment khi vẫn có thao tác đang chạy.
14. **Chỉ theo dõi heap:** bỏ sót native memory, direct buffer, mapping và RSS.

## 20. Tiêu chí hoàn thành

Một triển khai FFM có thể đưa vào vận hành khi:

- JDK mục tiêu và trạng thái API (incubator, preview, final) được xác định chính xác.
- Code dùng đúng package và cờ build/run của phiên bản JDK.
- ABI, kiểu C, layout, alignment và calling convention đã được xác minh.
- Mỗi native allocation có chủ sở hữu và thời điểm giải phóng rõ ràng.
- Arena được chọn theo đúng mô hình thread/lifetime; không đóng khi còn tác vụ sử dụng.
- Native access chỉ được cấp cho module cần thiết.
- Symbol/library được nạp từ nguồn tin cậy và đúng nền tảng.
- Native pointer không bị giải phóng hai lần hoặc sử dụng sau khi hết lifetime.
- Kích thước allocation, concurrency và timeout được giới hạn.
- Callback/upcall có quy tắc unregister, xử lý lỗi và shutdown.
- Dashboard có heap, direct/native memory, RSS, số handle và thời gian native call.
- Load test xác nhận native memory không tăng không giới hạn và JVM không crash khi lỗi hoặc shutdown.

Foreign Function and Memory API giúp Java quản lý native memory và gọi hàm native bằng các abstraction có kiểm tra giới hạn, layout và lifetime. Khi chọn đúng API theo JDK, hiểu ABI, xác định ownership và dùng Arena để đóng vùng nhớ đúng thời điểm, ứng dụng có thể tích hợp native code với ít lỗi vòng đời hơn, đồng thời giữ mức tiêu thụ off-heap trong ngân sách runtime.
