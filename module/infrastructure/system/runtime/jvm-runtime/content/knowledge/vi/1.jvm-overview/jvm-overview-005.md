# Phân biệt đặc tả JVM với triển khai HotSpot và các JVM khác

Java Virtual Machine (JVM) thường được nhắc đến như thể đó là một sản phẩm duy nhất. Trên thực tế, **JVM Specification** mô tả một máy tính trừu tượng và các quy tắc mà môi trường thực thi phải tuân theo; **HotSpot**, **Eclipse OpenJ9** và các runtime khác là những chương trình hiện thực hóa các quy tắc đó. Chúng có thể dùng thuật toán thu gom rác, bộ biên dịch JIT, cách bố trí bộ nhớ và công cụ chẩn đoán khác nhau, nhưng vẫn phải giữ hành vi mà đặc tả yêu cầu.

Phân biệt hai khái niệm này giúp đọc tài liệu kỹ thuật chính xác hơn, chọn runtime phù hợp và tránh phụ thuộc vào một chi tiết chỉ có ở một nhà cung cấp. Một ứng dụng Java có thể chạy trên nhiều JVM nếu bytecode, thư viện và cách sử dụng tài nguyên của nó tương thích với các runtime đó.

## 1. Bốn lớp khái niệm cần phân biệt

Khi nói về Java, cần phân biệt ngôn ngữ, đặc tả máy ảo, triển khai JVM và bản phân phối JDK.

| Khái niệm | Vai trò | Ví dụ nội dung được quy định hoặc cung cấp |
|---|---|---|
| Java Language Specification (JLS) | Định nghĩa ngôn ngữ Java và ngữ nghĩa của chương trình Java. | Cú pháp, kiểu dữ liệu, biểu thức, điều khiển luồng, quy tắc lớp và Java Memory Model. |
| Java Virtual Machine Specification (JVMS) | Định nghĩa định dạng class file và hành vi của máy ảo trừu tượng. | Bytecode, kiểu dữ liệu runtime, vùng dữ liệu runtime, nạp/liên kết/khởi tạo lớp, lời gọi phương thức và xử lý ngoại lệ. |
| Java SE API Specification | Định nghĩa các thư viện và API chuẩn mà ứng dụng có thể gọi. | `java.lang`, collections, I/O, networking, concurrency, management và các API nền tảng khác. |
| JVM implementation và JDK distribution | Cung cấp chương trình thực thi cùng các thư viện, công cụ và thành phần native cụ thể. | HotSpot hoặc OpenJ9, GC cụ thể, JIT, launcher, `javac`, công cụ chẩn đoán và cách đóng gói. |

JLS, JVMS và Java SE API Specification bổ sung cho nhau. Ví dụ, mã nguồn `synchronized` được hiểu theo quy tắc của ngôn ngữ và Java Memory Model; trình biên dịch chuyển mã đó thành bytecode; JVM thực thi bytecode theo JVMS; các lớp thư viện được cung cấp bởi runtime tương ứng.

```mermaid
flowchart TD
    A[Mã nguồn Java] --> B[JLS: ngữ nghĩa ngôn ngữ]
    B --> C[Compiler tạo class file]
    C --> D[JVMS: class file và hành vi máy ảo]
    E[Java SE API Specification] --> F[Thư viện chuẩn của runtime]
    D --> G[JVM implementation]
    F --> G
    G --> H[HotSpot, OpenJ9 hoặc runtime tương thích]
    H --> I[Hệ điều hành và phần cứng]
```

Sơ đồ thể hiện các lớp trách nhiệm ở mức khái niệm. Một JDK distribution thường cung cấp cả launcher, JVM implementation, thư viện Java và các công cụ phát triển; vì thế tên sản phẩm JDK không nhất thiết là tên của một JVM implementation riêng.

## 2. Đặc tả JVM quy định điều gì?

JVMS mô tả một máy ảo trừu tượng đủ rõ để các triển khai độc lập có thể chạy cùng một định dạng bytecode với hành vi tương thích. Đặc tả tập trung vào những gì chương trình có thể quan sát được khi tương tác với máy ảo.

### 2.1 Định dạng class file và tập lệnh bytecode

Trình biên dịch Java thường tạo file `.class`. JVMS quy định cấu trúc của class file, bao gồm phiên bản định dạng, constant pool, thông tin lớp, trường, phương thức, thuộc tính và mã bytecode.

JVMS cũng định nghĩa ý nghĩa của các lệnh bytecode như:

- `iload`, `istore`: đọc và ghi biến cục bộ kiểu `int`.
- `getfield`, `putfield`: đọc và ghi trường của đối tượng.
- `invokevirtual`, `invokestatic`, `invokeinterface`: gọi phương thức theo các cơ chế tương ứng.
- `new`, `checkcast`, `instanceof`: tạo đối tượng hoặc kiểm tra kiểu.
- `athrow`: ném ngoại lệ.

Một JVM implementation có thể diễn giải các lệnh này, biên dịch chúng thành mã máy hoặc kết hợp nhiều kỹ thuật. Dù dùng cách nào, kết quả quan sát được phải tuân theo ngữ nghĩa bytecode đã quy định.

### 2.2 Các vùng dữ liệu runtime ở mức trừu tượng

JVMS mô tả những vùng dữ liệu mà chương trình thực thi cần có. Một số vùng được chia sẻ giữa các luồng, một số gắn với từng luồng:

| Vùng dữ liệu theo JVMS | Phạm vi | Mục đích |
|---|---|---|
| Heap | Chia sẻ giữa các luồng | Cấp phát đối tượng và mảng. |
| Method area | Chia sẻ giữa các luồng | Lưu cấu trúc theo lớp như metadata, mã phương thức và runtime constant pool theo mô hình trừu tượng. |
| Runtime constant pool | Gắn với lớp hoặc interface | Lưu hằng số và tham chiếu biểu tượng dùng trong class file và khi thực thi. |
| JVM stack | Riêng cho từng luồng | Lưu frame cho các lần gọi phương thức, gồm biến cục bộ, operand stack và dữ liệu hỗ trợ thực thi. |
| PC register | Riêng cho từng luồng | Theo dõi vị trí lệnh bytecode đang thực thi theo mô hình của JVM. |
| Native method stack | Theo luồng, tùy hỗ trợ của JVM | Hỗ trợ thực thi phương thức native. |

Các vùng trên là **mô hình logic**, không phải sơ đồ bắt buộc về cách bố trí byte trong bộ nhớ vật lý. Ví dụ, JVMS có khái niệm method area nhưng không bắt buộc một triển khai phải đặt mọi dữ liệu tương ứng vào một vùng liên tục có tên như vậy. HotSpot thường dùng Metaspace cho metadata lớp; tên gọi và cách quản lý cụ thể thuộc về triển khai.

Tương tự, heap là vùng logic chứa đối tượng, nhưng JVMS không bắt buộc đối tượng phải có object header theo một định dạng cụ thể, không quy định địa chỉ của từng trường, cũng không bắt buộc cách chia heap thành các generation.

### 2.3 Nạp, liên kết và khởi tạo lớp

JVMS quy định các bước chính trong vòng đời lớp:

1. **Loading:** tìm biểu diễn nhị phân của lớp và tạo đối tượng `Class` tương ứng trong runtime.
2. **Linking:** kiểm tra bytecode (verification), chuẩn bị cấu trúc cần thiết (preparation) và phân giải tham chiếu biểu tượng (resolution). Resolution có thể được thực hiện sớm hoặc trì hoãn đến khi cần, trong giới hạn đặc tả cho phép.
3. **Initialization:** thực thi mã khởi tạo lớp, gồm việc thiết lập các trường `static` và khối `static` thông qua phương thức khởi tạo lớp `<clinit>`.

Các quy tắc này giúp ứng dụng có hành vi nhất quán khi truy cập lớp, trường và phương thức. Tuy nhiên, thuật toán tìm kiếm lớp, cấu trúc cache, cách tối ưu liên kết và thời điểm thực hiện một số công việc nội bộ có thể khác nhau.

### 2.4 Ngữ nghĩa thực thi và tương tác giữa các luồng

JVMS quy định cách bytecode thao tác trên frame, operand stack, đối tượng, lời gọi phương thức và ngoại lệ. JLS quy định Java Memory Model (JMM), trong đó có quan hệ *happens-before*, tác động của `volatile`, monitor và các quy tắc về khả năng quan sát dữ liệu giữa các luồng.

Ví dụ, nếu một luồng ghi vào biến `volatile` và một luồng khác đọc giá trị đó theo quan hệ được JMM quy định, chương trình phải quan sát hành vi tương ứng. Một JVM có thể dùng memory barrier, lệnh atomic, khóa hoặc tối ưu khác để thực hiện cam kết này. Cách dùng lệnh máy cụ thể không phải là hợp đồng của ứng dụng.

## 3. Đặc tả không bắt buộc một thuật toán nội bộ duy nhất

Đặc tả xác định kết quả và các ràng buộc mà chương trình có thể quan sát. Nó để lại không gian thiết kế cho triển khai nhằm thích ứng với phần cứng, hệ điều hành, mục tiêu hiệu năng và giới hạn tài nguyên.

| Chủ đề | Điều đặc tả yêu cầu hoặc mô tả | Phần triển khai có thể lựa chọn |
|---|---|---|
| Thực thi bytecode | Ngữ nghĩa của từng lệnh và kết quả thực thi hợp lệ. | Interpreter, JIT, tối ưu hóa hoặc kết hợp các cách thực thi. |
| Garbage collection | Đối tượng không còn reachable có thể được thu hồi; API và quy tắc tham chiếu vẫn phải được tôn trọng. | Thuật toán GC, chu kỳ thu gom, cách chia vùng nhớ, chiến lược pause và mức độ đồng thời. |
| Bố trí đối tượng | Hành vi truy cập trường, mảng, tham chiếu và đồng bộ hóa. | Object header, alignment, compressed references, thứ tự trường vật lý và cách cấp phát. |
| Quản lý luồng | Hành vi đồng bộ hóa và quan hệ bộ nhớ theo JMM/JVMS. | Cách ánh xạ luồng Java sang luồng hệ điều hành, cơ chế lập lịch và triển khai monitor. |
| Biên dịch | Bytecode phải giữ ngữ nghĩa chương trình. | Mức tối ưu, profiling, thời điểm biên dịch, inline và deoptimization. |
| Quản lý lớp | Quy tắc loading, linking, initialization và truy cập lớp. | Cấu trúc metadata, cache, class unloading và tối ưu nội bộ phù hợp đặc tả. |
| Chẩn đoán | Các API chuẩn được cung cấp theo đặc tả API tương ứng. | Định dạng GC log, công cụ dump, tên cờ, giao diện quản trị và công cụ vendor-specific. |

Một ví dụ quan trọng là GC. Java không bảo đảm một đối tượng sẽ được thu hồi ngay sau khi không còn biến nào trỏ trực tiếp đến nó. Thời điểm thu gom phụ thuộc runtime. Ứng dụng có thể yêu cầu GC qua `System.gc()`, nhưng đây là lời gợi ý và không phải cam kết rằng một chu kỳ thu gom cụ thể sẽ xảy ra ngay.

Một ví dụ khác là hiệu năng. Đặc tả không quy định một phương thức phải chạy trong bao nhiêu microsecond hoặc GC phải dừng tối đa bao nhiêu mili giây. Các mục tiêu đó thuộc về lựa chọn runtime, cấu hình, phần cứng và cách ứng dụng được tải.

## 4. HotSpot là một cách hiện thực hóa JVM

**HotSpot** là một JVM implementation phổ biến trong hệ sinh thái OpenJDK và Oracle JDK. Nhiều JDK distribution khác nhau đóng gói các bản dựng HotSpot. Chúng có thể khác về bản vá, lịch phát hành, hỗ trợ nền tảng hoặc công cụ đi kèm nhưng cùng thuộc họ HotSpot.

Một số đặc điểm thường gặp của HotSpot:

- Có interpreter để thực thi bytecode và các tầng biên dịch JIT. Trong cấu hình tiered compilation phổ biến, C1 và C2 có thể tham gia ở các mức tối ưu khác nhau.
- Có nhiều bộ thu gom rác, chẳng hạn Serial, Parallel, G1, ZGC hoặc Shenandoah tùy phiên bản, nền tảng và bản dựng.
- Có các khái niệm triển khai như Metaspace, code cache, safepoint, compressed ordinary object pointers (Compressed Oops) và các cờ `-XX`.
- Cung cấp những công cụ và cơ chế chẩn đoán quen thuộc trong hệ sinh thái HotSpot, như `jcmd`, `jstack`, unified logging và Java Flight Recorder ở các bản hỗ trợ.

Các chi tiết như tên cờ `-XX`, cấu trúc object header hoặc lựa chọn GC mặc định có thể thay đổi giữa phiên bản, kiến trúc và cấu hình. Không nên coi một tùy chọn HotSpot là một phần của JVMS hoặc giả định rằng mọi JVM đều nhận tùy chọn đó.

## 5. Các triển khai và runtime khác

### 5.1 Eclipse OpenJ9

**Eclipse OpenJ9** là một JVM implementation độc lập, không phải một bản đổi tên của HotSpot. Nó thực thi bytecode Java theo các đặc tả liên quan nhưng có kiến trúc nội bộ, JIT, GC, tùy chọn và công cụ chẩn đoán riêng.

Một số khả năng thường được nhắc đến trong OpenJ9 gồm:

- JIT và AOT (Ahead-of-Time) compilation để giảm chi phí biên dịch trong những lần chạy sau hoặc trong những kịch bản phù hợp.
- Shared Classes Cache để chia sẻ một số dữ liệu lớp đã xử lý giữa các tiến trình.
- Các chính sách GC có tên và mục tiêu riêng, ví dụ `gencon`, `balanced` hoặc `optthruput`, tùy phiên bản và cấu hình.
- Hệ thống dump và verbose logging riêng, với các tùy chọn như `-Xdump` hoặc `-Xverbosegclog` trong những bản hỗ trợ.

Vì vậy, một lệnh cấu hình GC dành cho HotSpot có thể không hợp lệ trên OpenJ9. Khi chuyển runtime, cần đọc hướng dẫn của đúng phiên bản OpenJ9 và ánh xạ mục tiêu vận hành (throughput, latency, footprint) sang chính sách mà runtime đó cung cấp.

### 5.2 GraalVM và Native Image

GraalVM cần được hiểu theo hai chế độ khác nhau:

**GraalVM JDK** cung cấp môi trường chạy Java dựa trên HotSpot trong các bản phân phối phổ biến, đồng thời có thể tích hợp Graal compiler để biên dịch JIT. Khi chạy theo chế độ JVM thông thường, ứng dụng vẫn chạy trong một JVM và tuân theo các đặc tả Java tương ứng.

**GraalVM Native Image** phân tích ứng dụng và các thư viện lúc build để tạo executable native. Executable này chạy bằng runtime hỗ trợ của Native Image (SubstrateVM), với mô hình khởi động và quản lý tài nguyên khác với một tiến trình HotSpot truyền thống. Một số khả năng phụ thuộc vào phân tích reachability, cấu hình build-time và hỗ trợ của phiên bản Native Image.

Do đó, không nên gọi mọi sản phẩm GraalVM là một JVM implementation hoàn toàn độc lập với HotSpot. Cần xác định đang nói đến GraalVM JDK chạy trên HotSpot hay executable được tạo bằng Native Image.

### 5.3 Bản phân phối JDK không đồng nghĩa với JVM implementation

Các tên như Oracle JDK, Eclipse Temurin, Amazon Corretto hoặc Microsoft Build of OpenJDK thường chỉ một bản phân phối JDK. Nhiều bản phân phối này dùng HotSpot làm JVM implementation. Khác biệt có thể nằm ở quy trình build, bản vá, lịch hỗ trợ, chứng nhận, công cụ và chính sách cập nhật.

Khi so sánh hai sản phẩm, hãy xác minh `java.vm.name`, `java.vm.vendor` và phiên bản VM thay vì suy ra kiến trúc máy ảo chỉ từ tên nhà cung cấp JDK.

### 5.4 Android Runtime không phải JVM theo JVMS

Android Runtime (ART) thường được nhắc cùng Java vì ứng dụng Android có thể được viết bằng Java hoặc Kotlin. Tuy nhiên, ART không phải một triển khai JVM thông thường nhằm thực thi trực tiếp class file theo JVMS. Toolchain Android chuyển mã sang định dạng DEX và ART thực thi định dạng đó bằng cơ chế riêng.

Vì vậy, kinh nghiệm về Java language hoặc một phần API có thể hữu ích khi phát triển Android, nhưng không thể mặc định rằng mọi hành vi runtime, công cụ hoặc bytecode trên Android giống HotSpot/OpenJ9.

## 6. Vì sao cùng một ứng dụng có thể chạy trên nhiều JVM?

Một ứng dụng Java thông thường được biên dịch thành class file. Nếu class file dùng phiên bản định dạng mà runtime hỗ trợ, chỉ dựa vào bytecode không yêu cầu ứng dụng phải biết runtime dùng interpreter hay JIT nào. Khi ứng dụng chỉ dựa vào ngữ nghĩa Java và API được cung cấp, nhiều JVM có thể thực thi cùng chương trình.

Tuy nhiên, khả năng chạy được còn phụ thuộc vào các yếu tố khác:

1. **Phiên bản class file:** runtime phải hỗ trợ phiên bản class file mà compiler tạo ra. Nếu không, ứng dụng có thể gặp `UnsupportedClassVersionError`.
2. **API có sẵn:** runtime phải cung cấp các lớp và phương thức mà ứng dụng liên kết đến. Bytecode tương thích không tự động bảo đảm API của một phiên bản Java cũ hơn có đủ mọi API mới.
3. **Module và thư viện phụ thuộc:** module path, class path, service provider, native library và cấu hình đóng gói phải phù hợp.
4. **Tùy chọn JVM:** các cờ riêng HotSpot hoặc OpenJ9 phải được thay thế bằng cấu hình tương ứng khi chuyển runtime.
5. **Hành vi ngoài đặc tả:** ứng dụng có thể đang vô tình phụ thuộc vào thời điểm GC, thứ tự thread scheduling, object layout, API nội bộ hoặc một lỗi riêng của runtime.
6. **Nền tảng native:** JNI library phải tương thích với hệ điều hành, kiến trúc CPU và ABI của tiến trình.

Khi dùng `javac` từ JDK 9 trở lên, tùy chọn `--release` giúp biên dịch với mức ngôn ngữ, phiên bản class file và tập API chuẩn của một phiên bản Java đích:

```bash
# Biên dịch mã theo API và bytecode Java 17
javac --release 17 -d out src/com/example/Main.java

# Chạy trên một runtime tương thích với Java 17
java -cp out com.example.Main
```

`--release` hỗ trợ kiểm soát tương thích ở thời điểm biên dịch. Nó không thay thế việc kiểm thử trên runtime, thư viện native, module và cấu hình triển khai thực tế.

## 7. Quan sát JVM đang chạy

Đừng chỉ dựa vào tên lệnh `java` trong PATH. Có thể ghi nhận thông tin VM ngay trong chương trình:

```java
public class RuntimeInfo {
    public static void main(String[] args) {
        String[] properties = {
            "java.version",
            "java.runtime.version",
            "java.vm.name",
            "java.vm.vendor",
            "java.vm.version",
            "os.name",
            "os.arch"
        };

        for (String key : properties) {
            System.out.printf("%s = %s%n", key, System.getProperty(key));
        }

        Runtime runtime = Runtime.getRuntime();
        System.out.println("available processors = " + runtime.availableProcessors());
        System.out.println("max heap = " + runtime.maxMemory());
        System.out.println("total heap = " + runtime.totalMemory());
        System.out.println("free heap = " + runtime.freeMemory());
    }
}
```

Các giá trị này mô tả runtime và môi trường hiện tại. `java.vm.name`, `java.vm.vendor` và `java.vm.version` hữu ích để nhận diện VM; `Runtime.maxMemory()` cho biết giới hạn heap mà JVM báo cáo, không phải tổng giới hạn bộ nhớ tiến trình.

Có thể lấy thêm tên các GC mà runtime công bố qua API quản lý chuẩn:

```java
import java.lang.management.GarbageCollectorMXBean;
import java.lang.management.ManagementFactory;

public class GcInfo {
    public static void main(String[] args) {
        for (GarbageCollectorMXBean gc : ManagementFactory.getGarbageCollectorMXBeans()) {
            System.out.printf("GC=%s, collections=%d, time=%d ms%n",
                    gc.getName(), gc.getCollectionCount(), gc.getCollectionTime());
        }
    }
}
```

Tên GC và các bộ đếm có thể khác nhau giữa runtime. Giá trị `-1` có thể biểu thị một bộ đếm không được hỗ trợ hoặc không xác định. API quản lý cung cấp góc nhìn chuẩn hóa ở mức nhất định; nó không làm cho tên GC, thuật toán hoặc mọi chỉ số trở nên đồng nhất giữa các nhà cung cấp.

## 8. Chuyển ứng dụng giữa HotSpot và JVM khác

Khi chuyển ứng dụng từ HotSpot sang OpenJ9 hoặc một runtime khác, nên bắt đầu bằng cách xác định những giả định mà ứng dụng đang dựa vào.

| Kiểm tra | Câu hỏi cần trả lời | Hành động |
|---|---|---|
| Nhận diện runtime | VM name, vendor và version đang chạy là gì? | Ghi lại `java -version` và các system property của VM. |
| Cờ khởi động | Có `-XX`, `-X` hoặc tùy chọn GC riêng của vendor không? | Tra tài liệu đúng runtime; thay bằng tùy chọn tương đương hoặc bỏ nếu không cần. |
| Bộ nhớ | Heap, stack, direct buffer và native memory được giới hạn ra sao? | Đặt lại ngân sách bộ nhớ theo mô hình và cách tính của runtime đích. |
| GC và latency | Ứng dụng cần throughput hay độ trễ pause thấp? | Chọn chính sách GC phù hợp rồi đo dưới tải đại diện. |
| Chẩn đoán | Quy trình hiện tại dùng JFR, `jcmd`, `jmap` hay GC log riêng? | Xác minh công cụ có trên runtime đích và chuẩn hóa cách thu thập dữ liệu. |
| Thư viện native | Có JNI hoặc native agent không? | Kiểm tra ABI, kiến trúc, thư viện phụ thuộc và hỗ trợ của runtime. |
| API nội bộ | Có dùng `sun.*`, `jdk.internal.*`, reflection sâu hoặc `Unsafe` không? | Ưu tiên API chuẩn; kiểm tra quyền truy cập module và mức hỗ trợ. |

Không nên chọn JVM chỉ từ một kết quả benchmark đơn lẻ. Hiệu năng phụ thuộc phiên bản runtime, cấu hình GC, kích thước heap, số luồng, warm-up, tải, phần cứng và cách đo. Một bài đánh giá có ý nghĩa cần giữ môi trường tương đương, chạy nhiều lần, đo cả throughput, latency và footprint, đồng thời kiểm tra tính đúng đắn của kết quả.

## 9. Ví dụ: cùng mã nguồn, khác tùy chọn và công cụ

Giả sử ứng dụng được triển khai bằng lệnh HotSpot:

```bash
java -Xms512m -Xmx2g -XX:+UseG1GC \
  -Xlog:gc*:file=gc.log:time,uptime,level,tags \
  -jar service.jar
```

Lệnh trên kết hợp các tùy chọn heap, GC và unified logging thuộc hệ sinh thái HotSpot/OpenJDK. Khi chuyển sang OpenJ9, không nên sao chép nguyên các cờ `-XX` và `-Xlog` rồi kỳ vọng chúng có cùng ý nghĩa. Cần xác định mục tiêu của từng cờ, ví dụ giới hạn heap, lựa chọn GC hoặc ghi log, rồi cấu hình bằng tùy chọn được OpenJ9 hỗ trợ.

Quy trình chuyển đổi hợp lý là:

1. Chạy `java -version` và chương trình `RuntimeInfo` để xác nhận đúng VM đích.
2. Tách các cờ thành nhóm: heap, GC, logging, JIT, module và system property.
3. Tra tài liệu của phiên bản runtime đích để chọn cờ tương ứng.
4. Chạy bộ kiểm thử chức năng và kiểm thử tải trên runtime đích.
5. Thu thập GC log, thread dump, heap dump hoặc JFR bằng công cụ mà runtime đích hỗ trợ.
6. So sánh kết quả theo cùng điều kiện đo, rồi mới chốt cấu hình triển khai.

Nếu ứng dụng chạy đúng trên cả hai runtime nhưng tốc độ hoặc mức sử dụng bộ nhớ khác nhau, đó chưa phải bằng chứng một runtime vi phạm đặc tả. Trước hết cần kiểm tra cấu hình, workload, GC, JIT và cách đo.

## 10. Những nguyên tắc giúp viết ứng dụng portable

- Dựa vào ngữ nghĩa JLS, JVMS và Java SE API; tránh phụ thuộc vào cấu trúc bộ nhớ nội bộ.
- Không giả định một GC cụ thể, thời điểm GC chạy hoặc thứ tự lập lịch luồng.
- Tránh sử dụng API nội bộ của JDK nếu có API chuẩn thay thế.
- Không đưa cờ JVM riêng của một nhà cung cấp vào script dùng chung mà không kiểm tra runtime.
- Kiểm soát phiên bản class file và API đích bằng cấu hình build phù hợp, chẳng hạn `javac --release`.
- Kiểm thử trên các JVM thực sự được hỗ trợ, đặc biệt khi ứng dụng dùng JNI, agent, reflection hoặc thư viện phụ thuộc sâu vào runtime.
- Tách cấu hình theo môi trường/runtime và ghi lại VM name, vendor, version cùng các cờ quan trọng khi vận hành.

## 11. Những điểm cần ghi nhớ

- JVMS là hợp đồng về class file và hành vi của máy ảo trừu tượng; HotSpot và OpenJ9 là các chương trình hiện thực hóa hợp đồng đó.
- JLS định nghĩa ngôn ngữ Java và Java Memory Model; Java SE API Specification định nghĩa các thư viện chuẩn. Không nên gộp tất cả thành JVMS.
- Đặc tả mô tả các vùng dữ liệu runtime và ngữ nghĩa bytecode, nhưng không bắt buộc một object layout, GC algorithm, JIT compiler hay cách ánh xạ luồng cụ thể.
- HotSpot có các công cụ, cờ và subsystem riêng. OpenJ9 có kiến trúc JIT/GC và công cụ riêng. GraalVM JDK thường chạy trên HotSpot với Graal compiler; Native Image là mô hình build và runtime khác.
- Tên JDK distribution không tự cho biết JVM implementation. Hãy kiểm tra VM name, vendor và version.
- Khả năng tương thích cần xét class file, API, module, native library, tùy chọn khởi động và các giả định ngoài đặc tả.
- Ứng dụng portable dựa vào hợp đồng chuẩn, còn hiệu năng phải được đo trên đúng runtime và workload triển khai.
