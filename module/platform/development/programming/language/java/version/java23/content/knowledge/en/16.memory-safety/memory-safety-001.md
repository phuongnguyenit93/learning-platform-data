# Java 23 thúc đẩy thay truy cập bộ nhớ nội bộ bằng API công khai

Java 23 đánh dấu một bước quan trọng trong quá trình loại bỏ dần cách truy cập bộ nhớ phụ thuộc vào chi tiết triển khai của JVM. Các phương thức truy cập bộ nhớ trong **sun.misc.Unsafe** được deprecated for removal theo JEP 471. Việc thay thế đã có nền tảng từ trước: VarHandle được chuẩn hóa từ Java 9, còn Foreign Function & Memory API (FFM) trở thành API chính thức từ Java 22.

Hướng dẫn này lấy Java 23 làm mốc lịch sử và đối chiếu với tài liệu JDK 27. Các ví dụ dùng API FFM đã ổn định trong Java 22 trở lên; không cần bật preview. Mục tiêu là chọn đúng API cho từng loại thao tác, quản lý vòng đời bộ nhớ rõ ràng và giảm nguy cơ truy cập sai vùng nhớ.

## Vì sao cần thay đổi cách truy cập bộ nhớ?

Java quản lý vòng đời đối tượng trên heap thông qua garbage collector. Khi chương trình chỉ thao tác với đối tượng Java thông thường, lập trình viên không phải tự tính địa chỉ vật lý hay gọi hàm giải phóng bộ nhớ.

Một số thư viện hiệu năng cao, cơ sở dữ liệu, bộ xử lý ảnh, hệ thống lưu trữ và ứng dụng tích hợp C/C++ vẫn cần làm việc với bộ nhớ ngoài heap. Các nhu cầu thường gặp gồm:

- Cấp phát vùng nhớ native để trao đổi dữ liệu với thư viện C.
- Đọc và ghi dữ liệu nhị phân có cấu trúc, chẳng hạn header, record hoặc cấu trúc tương ứng với một struct trong C.
- Chia sẻ vùng nhớ giữa Java và tiến trình hoặc thư viện native.
- Thực hiện thao tác nguyên tử trên field, phần tử mảng hoặc dữ liệu dùng chung giữa nhiều luồng.

Trong nhiều năm, một số thư viện dùng **sun.misc.Unsafe** để thực hiện những thao tác này. API đó cho phép làm việc ở mức thấp như đọc/ghi theo offset, cấp phát và giải phóng bộ nhớ native, sao chép vùng nhớ hoặc thực hiện compare-and-set. Tuy nhiên, mã gọi thường phải tự chịu trách nhiệm về kích thước, offset, alignment, địa chỉ và thời điểm giải phóng.

Một offset sai có thể đọc hoặc ghi ra ngoài vùng nhớ dự kiến. Giải phóng bộ nhớ quá sớm có thể tạo lỗi use-after-free. Giữ con trỏ sau khi vùng nhớ đã được giải phóng có thể làm JVM sập hoặc gây hỏng dữ liệu. Các thao tác này còn có thể phụ thuộc vào cách JVM biểu diễn đối tượng, vốn không phải hợp đồng API ổn định cho ứng dụng.

Vấn đề không nằm ở việc truy cập bộ nhớ native luôn sai. Vấn đề là mã ứng dụng cần một giao diện được chuẩn hóa, thể hiện rõ vùng nhớ, kiểu dữ liệu, giới hạn truy cập và vòng đời tài nguyên.

## Các mốc phát triển liên quan

| Phiên bản | Thay đổi | Ý nghĩa khi phát triển hiện nay |
|---|---|---|
| Java 9 — JEP 193 | Giới thiệu VarHandle | Dùng API chuẩn để truy cập field, phần tử mảng và thao tác nguyên tử với các chế độ bộ nhớ xác định |
| Java 22 — JEP 454 | FFM API trở thành API chính thức | Dùng MemorySegment, Arena, MemoryLayout và Linker cho bộ nhớ ngoài heap và tương tác với mã native |
| Java 23 — JEP 471 | Deprecated for removal các phương thức truy cập bộ nhớ của sun.misc.Unsafe | Thư viện nên chuyển sang API chuẩn trước khi các phương thức cũ bị loại bỏ trong một bản JDK tương lai |
| Java 24 — JEP 498 | Phát cảnh báo khi các phương thức truy cập bộ nhớ của sun.misc.Unsafe được gọi | Có thể phát hiện thư viện hoặc đường chạy còn phụ thuộc vào các phương thức này |
| Java 24 trở lên — JEP 472 | Chuẩn bị siết quyền truy cập JNI và FFM vào mã native | Ứng dụng cần khai báo rõ module được phép thực hiện native access |

JEP 471 chỉ nhắm đến nhóm phương thức truy cập bộ nhớ của **sun.misc.Unsafe**; không nên diễn giải thành việc toàn bộ lớp Unsafe đã bị xóa trong Java 23. Theo tài liệu di trú JDK 27, nhóm phương thức này vẫn được đánh dấu deprecated for removal và việc gọi chúng từ JDK 24 trở lên phát cảnh báo lúc chạy. Vì vậy, mã mới nên dùng API chuẩn và mã cũ cần có kế hoạch chuyển đổi.

## Chọn API thay thế theo loại công việc

Không có một API duy nhất thay thế mọi trường hợp dùng Unsafe. Hãy xác định dữ liệu đang nằm ở đâu và thao tác cần thực hiện là gì.

| Nhu cầu | API nên xem xét | Lý do |
|---|---|---|
| Đọc/ghi field hoặc phần tử mảng; compare-and-set; cập nhật nguyên tử | VarHandle, hoặc AtomicInteger, AtomicLong, AtomicReference | Kiểu dữ liệu và chế độ truy cập được mô tả rõ; không cần tự tính offset của field |
| Cấp phát và truy cập vùng nhớ native | FFM: Arena và MemorySegment | Vùng nhớ có kích thước, giới hạn truy cập và vòng đời gắn với arena |
| Mô tả struct, mảng hoặc dữ liệu nhị phân có alignment | FFM: MemoryLayout | Kích thước, offset, alignment và cấu trúc dữ liệu được mô tả bằng layout |
| Gọi hàm trong thư viện native | FFM: SymbolLookup, FunctionDescriptor, Linker | Khai báo symbol và chữ ký hàm để liên kết trực tiếp từ Java |
| Xử lý dữ liệu chỉ dùng trong Java | Mảng, collection, ByteBuffer hoặc API Java cấp cao phù hợp | Không cần đưa dữ liệu ra native memory nếu không có yêu cầu tích hợp hoặc hiệu năng đã được đo chứng minh |

### VarHandle cho field, mảng và thao tác nguyên tử

**VarHandle** là tham chiếu có kiểu đến một biến hoặc một nhóm biến, ví dụ field của đối tượng, field static hay phần tử mảng. API cung cấp nhiều chế độ đọc/ghi, gồm plain, opaque, acquire/release và volatile, cùng các thao tác nguyên tử như compare-and-set và get-and-add.

Ví dụ dưới đây tạo một VarHandle cho field **value** và tăng giá trị một cách nguyên tử:

    import java.lang.invoke.MethodHandles;
    import java.lang.invoke.VarHandle;

    final class Counter {
        private int value;
        private static final VarHandle VALUE;

        static {
            try {
                VALUE = MethodHandles.lookup()
                        .findVarHandle(Counter.class, "value", int.class);
            } catch (ReflectiveOperationException e) {
                throw new ExceptionInInitializerError(e);
            }
        }

        int incrementAndGet() {
            return (int) VALUE.getAndAdd(this, 1) + 1;
        }
    }

**getAndAdd** trả về giá trị trước khi tăng và thực hiện cập nhật nguyên tử. Nếu nhu cầu chỉ là một bộ đếm đơn giản, **AtomicInteger** thường dễ đọc hơn. VarHandle phù hợp khi cần kiểm soát trực tiếp field, mảng hoặc chế độ thứ tự bộ nhớ.

VarHandle không phải lựa chọn thay thế cho mọi con trỏ native. Với vùng nhớ ngoài heap, có thể dùng VarHandle được tạo từ layout của FFM, nhưng phần quản lý vùng nhớ vẫn thuộc về **MemorySegment** và **Arena**.

### FFM cho bộ nhớ ngoài heap

FFM nằm trong package **java.lang.foreign**. Những thành phần chính gồm:

- **MemorySegment:** biểu diễn một vùng nhớ liên tục. Segment có thể dựa trên mảng Java trong heap hoặc vùng nhớ native ngoài heap.
- **Arena:** cấp phát và quản lý vòng đời các native segment. Khi arena được đóng, những segment gắn với arena đó không còn truy cập được và vùng nhớ native được giải phóng.
- **MemoryLayout:** mô tả kiểu dữ liệu, chuỗi phần tử, struct, union, kích thước và alignment.
- **SymbolLookup**, **FunctionDescriptor** và **Linker:** tìm symbol trong thư viện native, mô tả chữ ký hàm và tạo liên kết để gọi hàm đó từ Java.

Ví dụ cấp phát một vùng nhớ native chứa 10 số nguyên:

    import java.lang.foreign.Arena;
    import java.lang.foreign.MemorySegment;
    import java.lang.foreign.ValueLayout;

    public class NativeMemoryDemo {
        public static void main(String[] args) {
            try (Arena arena = Arena.ofConfined()) {
                MemorySegment values =
                        arena.allocate(10L * Integer.BYTES, Integer.BYTES);

                for (long i = 0; i < 10; i++) {
                    values.setAtIndex(ValueLayout.JAVA_INT, i, (int) (i * 10));
                }

                int total = 0;
                for (long i = 0; i < 10; i++) {
                    total += values.getAtIndex(ValueLayout.JAVA_INT, i);
                }

                System.out.println(total); // 450
                // values.getAtIndex(ValueLayout.JAVA_INT, 10);
                // Index 10 nằm ngoài segment nên thao tác sẽ thất bại.
            }
        }
    }

Trong ví dụ:

1. **Arena.ofConfined()** tạo arena chỉ cho phép thread sở hữu arena truy cập segment.
2. **arena.allocate(...)** cấp phát 40 byte, căn chỉnh theo 4 byte để lưu 10 giá trị int.
3. **ValueLayout.JAVA_INT** khai báo kiểu dữ liệu của mỗi phần tử; **setAtIndex** và **getAtIndex** thao tác theo chỉ số.
4. Khối try-with-resources tự đóng arena. Sau khi đóng, segment không còn hợp lệ để đọc hoặc ghi.

Khi cần truy cập cùng một segment từ nhiều thread, dùng **Arena.ofShared()** và tự thiết kế cơ chế đồng bộ phù hợp. Arena shared cho phép nhiều thread truy cập; nó không tự biến các thao tác đọc/ghi thành thao tác nguyên tử.

### Vòng đời của Arena

| Loại arena | Quyền truy cập | Vòng đời | Trường hợp sử dụng |
|---|---|---|---|
| Arena.ofConfined() | Chỉ thread tạo arena | Đóng tường minh bằng close() | Công việc native memory trong một thread hoặc một phạm vi xử lý |
| Arena.ofShared() | Nhiều thread | Đóng tường minh bằng close() | Chia sẻ segment giữa các thread khi đã có quy tắc đồng bộ |
| Arena.ofAuto() | Nhiều thread | Thu hồi tự động sau khi arena và các segment không còn reachable | Trường hợp cần vòng đời do runtime quản lý; thời điểm thu hồi không xác định chính xác |
| Arena.global() | Nhiều thread | Không đóng được; vùng nhớ không được thu hồi | Dữ liệu có vòng đời toàn ứng dụng và có chủ đích giữ đến khi JVM kết thúc |

Với tài nguyên cần giải phóng đúng thời điểm, ưu tiên arena có thể đóng tường minh và đặt nó trong try-with-resources. Không chọn arena global chỉ để tránh viết mã đóng tài nguyên: vùng nhớ được cấp phát từ arena này không được thu hồi trong suốt vòng đời JVM.

## Những bảo đảm an toàn mà MemorySegment cung cấp

FFM làm cho các giới hạn của vùng nhớ trở thành một phần của mô hình API. Khi truy cập một segment, JVM kiểm tra các điều kiện chính sau:

**An toàn không gian (spatial safety).** Segment có kích thước xác định. Offset và kích thước dữ liệu của thao tác phải nằm trong vùng đó. Truy cập vượt giới hạn sẽ thất bại, thường bằng **IndexOutOfBoundsException**, thay vì âm thầm đọc hoặc ghi sang vùng nhớ kế bên.

**An toàn thời gian (temporal safety).** Segment chỉ được truy cập khi scope của nó còn sống. Sau khi arena đã đóng, thao tác đọc/ghi qua segment sẽ thất bại. Điều này giúp ngăn lỗi use-after-free trong các thao tác được thực hiện qua API segment.

**Kiểm tra thread.** Segment thuộc confined arena chỉ được truy cập bởi thread sở hữu arena. Nếu truy cập từ thread không phù hợp, API phát hiện vi phạm. Shared arena cho phép truy cập từ nhiều thread nhưng không thay thế đồng bộ hóa.

**Kiểm tra kiểu và alignment.** ValueLayout mô tả kiểu dữ liệu, kích thước và yêu cầu alignment. Thao tác không tương thích với alignment của segment sẽ thất bại. MemoryLayout cho phép mô tả cấu trúc phức tạp thay vì tự cộng các offset rời rạc.

Các bảo đảm này áp dụng cho thao tác qua API FFM với segment và layout hợp lệ. Chúng không chứng minh thư viện C/C++ được gọi là an toàn. Mã native vẫn có thể ghi sai địa chỉ, dùng con trỏ hết hạn hoặc làm hỏng dữ liệu bên trong chính thư viện đó.

## Ranh giới an toàn khi gọi mã native

FFM giảm nhu cầu viết lớp JNI trung gian cho nhiều trường hợp, nhưng gọi mã native vẫn là thao tác có rủi ro. Chữ ký hàm, quy ước gọi (ABI), kiểu dữ liệu, alignment, quyền sở hữu con trỏ và thời điểm giải phóng phải khớp với thư viện native.

Một số thao tác FFM được đánh dấu là restricted, ví dụ các thao tác liên kết hàm native hoặc mở rộng một segment từ địa chỉ con trỏ không có kích thước. Nếu dùng sai, chúng vẫn có thể làm JVM sập hoặc gây hỏng bộ nhớ. Đặc biệt, không tự ý dùng **MemorySegment.reinterpret** để gán kích thước cho một con trỏ nếu không có hợp đồng rõ ràng về kích thước và vòng đời vùng nhớ mà con trỏ trỏ tới.

Từ JDK 24, ứng dụng cần bật native access cho module thực hiện các thao tác bị giới hạn. Ví dụ, ứng dụng chạy trên class path có thể dùng:

    java --enable-native-access=ALL-UNNAMED -jar app.jar

Với ứng dụng module, nên chỉ định tên module cần quyền native access thay vì bật cho toàn bộ class path. JDK 24 trở lên cũng có tùy chọn **--illegal-native-access**; chế độ **deny** giúp kiểm tra các thao tác native chưa được cấp quyền. Tài liệu JDK 27 ghi nhận **warn** là chế độ mặc định hiện tại và **deny** sẽ trở thành mặc định trong một bản JDK tương lai.

Ngoài ra, memory model thông thường của Java không tự áp dụng đầy đủ cho vùng nhớ native. Khi nhiều thread cùng đọc hoặc ghi một segment, ứng dụng cần xác định rõ quyền sở hữu, đồng bộ hóa và thứ tự truy cập.

## Lộ trình chuyển đổi khỏi Unsafe

Có thể thực hiện chuyển đổi theo từng nhóm thao tác:

1. **Tìm điểm phụ thuộc.** Quét mã nguồn và bytecode của ứng dụng cùng các thư viện phụ thuộc. Công cụ **jdeps** có tùy chọn **--jdk-internals** để tìm tham chiếu tới API nội bộ. Kiểm tra cả các thư viện bọc gián tiếp việc gọi Unsafe.
2. **Phân loại mục đích.** Xác định thao tác đang làm việc với field/mảng Java, bộ nhớ native, cấu trúc dữ liệu nhị phân hay lời gọi hàm native.
3. **Chọn API đúng.** Dùng VarHandle hoặc lớp Atomic* cho thao tác biến và cập nhật nguyên tử; dùng FFM cho native memory và foreign function; dùng cấu trúc dữ liệu Java thông thường nếu không có yêu cầu truy cập native.
4. **Nâng cấp thư viện phụ thuộc.** Nếu mã gọi trực tiếp không dùng Unsafe nhưng một thư viện bên thứ ba còn dùng, hãy tìm phiên bản đã chuyển sang API chuẩn. Tránh tự viết lớp truy cập thay thế bằng địa chỉ thô.
5. **Kiểm tra trên JDK mới.** Chạy ứng dụng và các luồng xử lý quan trọng với cảnh báo chi tiết hoặc chế độ từ chối truy cập bộ nhớ của Unsafe. Ví dụ trên JDK hỗ trợ tùy chọn này:

       java --sun-misc-unsafe-memory-access=debug -jar app.jar
       java --sun-misc-unsafe-memory-access=deny -jar app.jar

   Chế độ **debug** giúp tìm stack trace của nơi gọi; chế độ **deny** làm thao tác truy cập bộ nhớ qua Unsafe thất bại để lộ các đường chạy còn phụ thuộc. Chỉ dùng chế độ này trong quá trình kiểm tra có kiểm soát vì thư viện cũ có thể phát sinh lỗi lúc chạy.
6. **Đo lại hiệu năng và kiểm thử vòng đời.** Kiểm tra trường hợp biên, kích thước bằng 0, alignment, đóng arena, truy cập sai thread, nhiều thread và lỗi khi gọi thư viện native. Benchmark bằng workload thực tế trước khi kết luận API mới nhanh hoặc chậm hơn.

Không nên thay toàn bộ mọi lời gọi Unsafe bằng FFM một cách máy móc. JEP 471 tập trung vào các phương thức truy cập bộ nhớ. Mỗi trường hợp cần được chuyển sang API có cùng ngữ nghĩa và phạm vi trách nhiệm.

## Những điều cần ghi nhớ khi viết mã mới

- Dùng API chuẩn: VarHandle cho thao tác biến và FFM cho vùng nhớ native.
- Ưu tiên quản lý vòng đời tường minh bằng Arena và try-with-resources.
- Dùng MemoryLayout để mô tả dữ liệu có cấu trúc và alignment.
- Giữ phần gọi native ở ranh giới nhỏ, kiểm tra kỹ chữ ký hàm, quyền sở hữu con trỏ và quyền native access.
- Không coi FFM là lớp bảo vệ cho lỗi bên trong thư viện native; mã native vẫn cần được kiểm tra và kiểm thử riêng.
- Không dùng các mẫu FFM preview cũ từ JDK 19–21 cho dự án hiện đại. Ví dụ và chữ ký API ở đây dựa trên API đã ổn định từ Java 22, với các kiểu như Arena và MemorySegment.

Java 23 thể hiện rõ định hướng chuyển khỏi các thao tác bộ nhớ không được hỗ trợ trong sun.misc.Unsafe. Với JDK hiện đại, lựa chọn thực tế là dùng VarHandle cho truy cập biến có kiểu và ngữ nghĩa nguyên tử, dùng FFM cho bộ nhớ native và tương tác với mã ngoài JVM, đồng thời kiểm soát rõ vòng đời và quyền native access.

## Tài liệu tham khảo

1. [JEP 193: Variable Handles](https://openjdk.org/jeps/193) — VarHandle được đưa vào JDK 9.
2. [JEP 454: Foreign Function & Memory API](https://openjdk.org/jeps/454) — FFM API được chuẩn hóa trong JDK 22.
3. [JEP 471: Deprecate the Memory-Access Methods in sun.misc.Unsafe for Removal](https://openjdk.org/jeps/471) — thay đổi trọng tâm của Java 23.
4. [JEP 498: Warn upon Use of Memory-Access Methods in sun.misc.Unsafe](https://openjdk.org/jeps/498) — cảnh báo lúc chạy từ JDK 24.
5. [JEP 472: Prepare to Restrict the Use of JNI](https://openjdk.org/jeps/472) — chuẩn bị siết quyền truy cập native.
6. [Java SE 27 — VarHandle API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/invoke/VarHandle.html) — các chế độ truy cập và thao tác nguyên tử.
7. [Java SE 26 — MemorySegment API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/foreign/MemorySegment.html) và [Arena API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/foreign/Arena.html) — giới hạn truy cập và quản lý vòng đời segment.
8. [Oracle JDK 27 — Foreign Function and Memory API](https://docs.oracle.com/en/java/javase/27/core/foreign-function-and-memory-api.html) — hướng dẫn sử dụng FFM hiện hành.
9. [Oracle JDK 27 — Migrating from JDK 8 to Later JDK Releases](https://docs.oracle.com/en/java/javase/27/migrate/migrating-from-jdk-8-later-jdk-releases.html) — native access, Unsafe và các công cụ kiểm tra.
