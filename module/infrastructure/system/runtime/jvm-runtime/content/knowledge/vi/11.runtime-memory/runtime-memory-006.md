# Metaspace, compressed class space và metadata trong HotSpot

## 1. Metaspace giải quyết vấn đề gì?

Mỗi lớp Java được JVM nạp cần metadata để runtime hiểu cấu trúc và thực thi lớp đó. Metadata mô tả tên lớp, lớp cha, interface, trường, phương thức, bytecode liên quan, runtime constant pool, thông tin generic, annotation và nhiều cấu trúc nội bộ khác.

Trong HotSpot, phần lớn metadata của lớp được lưu trong vùng bộ nhớ native gọi là **Metaspace**. Metaspace được giới thiệu từ Java 8 để thay thế Permanent Generation (PermGen) của các phiên bản HotSpot cũ. Vì vậy, khi ứng dụng nạp nhiều lớp hoặc tạo lớp động, mức sử dụng Metaspace có thể tăng dù Java heap vẫn còn nhiều dung lượng.

Điểm cần phân biệt:

- **Java heap** chủ yếu chứa object và array của ứng dụng, bao gồm object `java.lang.Class` (class mirror) đại diện cho lớp ở phía Java.
- **Metaspace** chứa metadata nội bộ của lớp trong HotSpot và được cấp phát từ native memory.
- **Compressed Class Space** là một vùng địa chỉ dành cho class metadata khi HotSpot sử dụng compressed class pointers trên nền tảng phù hợp.

Metaspace là chi tiết triển khai của HotSpot, không phải tên một vùng bắt buộc trong JVM Specification. Đặc tả JVM định nghĩa vùng trừu tượng Method Area; mỗi JVM có thể tổ chức metadata theo cách riêng.

## 2. Metadata của lớp gồm những gì?

Khi HotSpot định nghĩa một lớp, nó cần lưu các cấu trúc runtime để hỗ trợ kiểm tra kiểu, liên kết, dispatch phương thức, reflection và thực thi bytecode. Các cấu trúc tiêu biểu gồm:

- Metadata mô tả lớp, superclass, interface và modifier.
- Thông tin trường và phương thức, bao gồm tên, descriptor và access flags.
- Runtime constant pool và các tham chiếu ký hiệu cần cho liên kết.
- Metadata liên quan đến method, vtable/itable và dispatch.
- Thông tin generic, annotation, nestmate, record hoặc cấu trúc ngôn ngữ khác tùy phiên bản Java.

Không phải mọi dữ liệu có liên quan đến lớp đều nằm trong Metaspace. Ví dụ:

- Object `java.lang.Class` (class mirror) nằm trên Java heap.
- Các object được tạo từ lớp nằm trên heap.
- Giá trị object mà trường static tham chiếu đến thường là object trên heap; metadata mô tả trường vẫn thuộc metadata lớp.
- Chuỗi được intern và nhiều object runtime khác được quản lý trên heap.
- Mã máy JIT thường nằm trong code cache, một vùng native memory khác.

Vì vậy, heap dump và Metaspace statistics trả lời các câu hỏi khác nhau. Heap dump cho biết object nào đang được giữ lại; thống kê Metaspace cho biết lượng metadata lớp và cách các class loader sử dụng vùng này.

## 3. Từ PermGen đến Metaspace

Ở các phiên bản HotSpot trước Java 8, nhiều metadata lớp được lưu trong PermGen, một vùng thuộc cấu trúc quản lý bộ nhớ của JVM và có giới hạn cấu hình riêng. Ứng dụng nạp nhiều lớp có thể gặp `OutOfMemoryError: PermGen space`.

Từ Java 8, HotSpot loại bỏ PermGen và chuyển metadata lớp sang native memory trong Metaspace. Điều này thay đổi cách cấp phát và cấu hình:

- Metadata không còn chiếm một vùng PermGen cố định trong Java heap.
- Metaspace có thể tăng theo nhu cầu, chịu giới hạn native memory của tiến trình và giới hạn cấu hình nếu được đặt.
- Có thể đặt `-XX:MaxMetaspaceSize` để giới hạn mức sử dụng Metaspace.
- Lớp có thể được unload khi class loader định nghĩa lớp không còn reachable và JVM thực hiện class unloading.

Việc chuyển sang Metaspace không làm cho bộ nhớ metadata trở nên vô hạn. Nếu ứng dụng liên tục tạo lớp hoặc giữ class loader cũ, tiến trình vẫn có thể hết native memory hoặc gặp `OutOfMemoryError: Metaspace`.

## 4. Metaspace và Compressed Class Space

### 4.1. Vì sao cần compressed class pointers?

Trên JVM 64-bit, một số con trỏ metadata có thể cần 64 bit. HotSpot có thể mã hóa con trỏ đến metadata lớp bằng dạng hẹp hơn, thường gọi là **compressed class pointers** (narrow Klass pointers). Cách này giảm kích thước tham chiếu lớp trong object header và có thể cải thiện hiệu quả bộ nhớ/cache.

Để mã hóa/giải mã các con trỏ này, HotSpot cần một vùng địa chỉ có tổ chức phù hợp. Vùng đó được gọi là **Compressed Class Space**. Khi tính năng compressed class pointers được bật, metadata lớp thuộc nhóm phù hợp được cấp phát trong class space; các metadata khác được cấp phát ở phần Metaspace còn lại.

Mô hình khái quát:

```text
HotSpot native memory
└── Metaspace
    ├── Compressed Class Space
    │   └── Class metadata có thể tham chiếu bằng compressed class pointers
    └── Non-class Metaspace
        └── Metadata khác của lớp và cấu trúc runtime liên quan

Java heap
└── Object, array và java.lang.Class mirror

Code cache (native memory riêng)
└── Mã máy được JIT biên dịch
```

Sơ đồ mô tả các vùng khái niệm trong HotSpot; chi tiết cấp phát và phân loại có thể thay đổi theo phiên bản và nền tảng.

### 4.2. Compressed class pointers khác compressed oops

Hai tính năng có tên gần giống nhau nhưng phục vụ các loại tham chiếu khác nhau:

| Tính năng | Tham chiếu được nén | Mục đích |
|---|---|---|
| Compressed ordinary object pointers (compressed oops) | Tham chiếu đến object trên Java heap | Giảm kích thước tham chiếu object |
| Compressed class pointers | Tham chiếu đến metadata lớp (Klass metadata) | Giảm kích thước con trỏ lớp trong cấu trúc object/runtime |

`UseCompressedOops` và `UseCompressedClassPointers` là hai cờ khác nhau. Việc bật một cờ không nên được diễn giải như bằng chứng rằng cờ còn lại chắc chắn có cùng trạng thái. Giá trị mặc định và khả năng bật phụ thuộc kiến trúc, phiên bản, kích thước heap và implementation.

### 4.3. Compressed Class Space là vùng địa chỉ, không phải heap thứ hai

`CompressedClassSpaceSize` điều khiển kích thước vùng địa chỉ được dành cho compressed class space trong HotSpot. Vùng này thuộc Metaspace, không phải Java heap. Việc reserve một vùng địa chỉ ảo không có nghĩa toàn bộ dung lượng đó đã được commit thành RAM vật lý.

Nếu compressed class space cạn, HotSpot có thể ném:

```text
java.lang.OutOfMemoryError: Compressed class space
```

Lỗi này khác `OutOfMemoryError: Metaspace`. Cả hai đều liên quan đến metadata native, nhưng chỉ số và vùng cần kiểm tra khác nhau. Tăng `-Xmx` không trực tiếp giải quyết việc class space bị đầy.

## 5. Reserved, committed và used: đọc số liệu đúng cách

Khi xem thống kê Metaspace, cần hiểu ba trạng thái bộ nhớ:

- **Reserved:** vùng địa chỉ ảo đã được JVM giữ chỗ cho mục đích sử dụng. Chỉ reserve không có nghĩa toàn bộ vùng đã chiếm RAM vật lý.
- **Committed:** phần vùng đã được commit/cung cấp cho allocator hoặc runtime sử dụng. Đây là dung lượng đã được cấp phát ở mức hệ điều hành/runtime, nhưng không nhất thiết bằng resident set size (RSS) tại mọi thời điểm.
- **Used:** phần metadata thực tế đang được sử dụng trong các block/chunk đã cấp phát.

Thông thường, `used` không vượt quá `committed`, và `committed` không vượt quá `reserved` trong cùng phạm vi đo. Tuy nhiên, số liệu tổng hợp có thể gồm nhiều loại chunk, free space, fragmentation hoặc vùng class/non-class khác nhau. Cần đọc đúng nhãn của công cụ thay vì cộng các cột không cùng phạm vi.

Ví dụ minh họa:

| Chỉ số | Giá trị giả định | Cách hiểu |
|---|---:|---|
| Reserved | 512 MB | JVM giữ chỗ một vùng địa chỉ ảo |
| Committed | 180 MB | 180 MB đã được commit cho Metaspace |
| Used | 132 MB | Metadata đang sử dụng khoảng 132 MB |
| Free trong committed | 48 MB | Phần đã commit nhưng chưa được dùng cho metadata |

Các con số trên chỉ để giải thích khái niệm, không phải giá trị mặc định của HotSpot. Phần committed còn trống có thể được tái sử dụng cho lần nạp lớp tiếp theo; tùy phiên bản JVM, một phần có thể được trả lại cho hệ điều hành khi không còn cần.

Từ JDK 16, HotSpot giới thiệu thiết kế Elastic Metaspace để cải thiện quản lý chunk và khả năng trả lại bộ nhớ native không sử dụng. Hành vi và mức độ trả bộ nhớ phụ thuộc phiên bản, trạng thái allocator và cấu hình. Không nên kỳ vọng `committed` luôn giảm ngay sau mỗi lần unload lớp.

## 6. Các cờ JVM liên quan đến Metaspace

Một số cờ HotSpot thường gặp:

| Cờ | Vai trò | Lưu ý |
|---|---|---|
| `-XX:MetaspaceSize=<size>` | Ngưỡng high-water mark ban đầu liên quan đến việc kích hoạt GC để thu hồi metadata | Không phải giới hạn tối đa; JVM có thể điều chỉnh ngưỡng theo hành vi runtime |
| `-XX:MaxMetaspaceSize=<size>` | Giới hạn tổng dung lượng Metaspace mà JVM được phép sử dụng theo chính sách HotSpot | Khi gần hoặc chạm giới hạn, JVM có thể cố unload lớp; nếu không đủ, có thể OOME |
| `-XX:CompressedClassSpaceSize=<size>` | Kích thước vùng địa chỉ compressed class space | Không đồng nghĩa dung lượng RAM đã commit |
| `-XX:+UseCompressedClassPointers` | Bật compressed class pointers nếu nền tảng/implementation hỗ trợ | Cờ HotSpot; mặc định tùy môi trường |
| `-XX:-UseCompressedClassPointers` | Tắt compressed class pointers | Có thể thay đổi cách bố trí metadata và chi phí bộ nhớ |
| `-XX:+UseCompressedOops` | Bật compressed ordinary object pointers | Liên quan đến object reference trên heap, không đồng nhất với class pointers |
| `-XX:+ClassUnloading` | Cho phép class unloading trong các collector/phiên bản hỗ trợ | Khả năng và mặc định phụ thuộc collector, phiên bản và cấu hình |

Ví dụ giới hạn Metaspace:

```bash
java -XX:MetaspaceSize=128m -XX:MaxMetaspaceSize=512m -jar app.jar
```

`MetaspaceSize` trong ví dụ là ngưỡng ban đầu có thể khiến JVM xem xét GC metadata, không phải cam kết rằng Metaspace sẽ luôn giữ đúng 128 MB. `MaxMetaspaceSize` đặt giới hạn trên theo cấu hình. Hãy đo workload thực tế trước khi chọn giới hạn; đặt quá thấp có thể làm GC/class unloading xảy ra thường xuyên hoặc khiến ứng dụng OOME.

Ví dụ đặt kích thước class space:

```bash
java -XX:CompressedClassSpaceSize=256m -jar app.jar
```

Chỉ điều chỉnh khi đã xác nhận compressed class pointers đang được sử dụng và class space là vùng bị giới hạn. Không tăng `CompressedClassSpaceSize` theo cảm tính: vùng reserve lớn hơn không tự động cải thiện hiệu năng và vẫn chịu giới hạn địa chỉ ảo của tiến trình.

## 7. Vì sao Metaspace tăng?

Metaspace tăng khi JVM nạp thêm định nghĩa lớp hoặc cần thêm metadata cho các lớp đang được giữ lại. Các nguyên nhân phổ biến:

- Ứng dụng có nhiều thư viện, framework và module nên tổng số lớp lớn.
- Framework tạo proxy, subclass hoặc adapter động khi khởi tạo bean, mapping hoặc client.
- Bytecode generation (ví dụ proxy, ORM, mocking, serialization) tạo nhiều lớp mới.
- Plugin system hoặc application server nạp các ứng dụng bằng class loader riêng.
- Nhiều lần redeploy tạo class loader mới nhưng loader cũ vẫn bị giữ tham chiếu.
- Một luồng, ThreadLocal, TCCL, static cache, callback hoặc JNI global reference giữ object/class loader cũ.
- Class unloading bị tắt, không được collector hỗ trợ trong cấu hình hiện tại hoặc chưa có chu kỳ GC phù hợp để thực hiện.

Metaspace tăng trong lúc ứng dụng khởi động có thể là bình thường. Dấu hiệu đáng quan tâm là mức used tiếp tục tăng qua các chu kỳ tải/redeploy và không ổn định sau khi workload hoặc số lượng ứng dụng đã ổn định.

## 8. Class unloading và mối liên hệ với class loader

Trong HotSpot, metadata của các lớp được tổ chức gắn với class loader data. Một lớp thường có thể được unload khi defining class loader của nó trở nên không còn reachable và JVM thực hiện một chu kỳ GC có hỗ trợ class unloading.

Có thể hình dung:

```text
GC roots
  |
  +--> Thread / static field / JNI global ref / cache
           |
           +--> ClassLoader
                    |
                    +--> Class metadata và các lớp đã định nghĩa

Nếu ClassLoader vẫn reachable từ GC roots:
    lớp do loader định nghĩa thường vẫn được giữ.

Nếu ClassLoader không còn reachable:
    JVM có thể thu hồi loader, class metadata và các cấu trúc liên quan
    trong chu kỳ GC có class unloading.
```

Class unloading không giống thu gom từng class độc lập theo cách tùy ý. Khả năng thu hồi gắn chặt với defining loader và các tham chiếu còn sống đến loader/lớp. Một loader vẫn được giữ bởi một thread hoặc cache có thể khiến toàn bộ nhóm lớp của nó tiếp tục tồn tại.

Các tham chiếu thường gây giữ loader ngoài ý muốn:

- Thread pool sống lâu giữ context class loader của ứng dụng đã undeploy.
- `ThreadLocal` trên worker thread giữ object của ứng dụng cũ.
- Static registry hoặc cache toàn cục giữ `Class`, `ClassLoader`, `Method` hoặc proxy.
- Listener, callback, shutdown hook hoặc timer chưa được hủy.
- JNI global reference giữ object hoặc class.
- Framework giữ metadata reflection hoặc đối tượng cấu hình trong cache không được xóa.

Khi undeploy/redeploy, cần dừng executor, hủy timer, xóa ThreadLocal, unregister listener, khôi phục TCCL và xóa cache thuộc quyền sở hữu của ứng dụng.

## 9. Phân biệt Metaspace OOME và Compressed Class Space OOME

| Thông báo | Ý nghĩa thường gặp | Vùng cần kiểm tra |
|---|---|---|
| `OutOfMemoryError: Metaspace` | HotSpot không thể cấp thêm metadata trong giới hạn Metaspace hoặc native memory phù hợp | Metaspace used/committed, `MaxMetaspaceSize`, class unloading và native memory |
| `OutOfMemoryError: Compressed class space` | Vùng compressed class space không còn chỗ phù hợp cho metadata lớp | Class space usage/reservation, `CompressedClassSpaceSize`, số lớp và loader |
| `OutOfMemoryError: Java heap space` | Không cấp phát được object/array trên heap | Heap dump, object retention, allocation và heap sizing |
| Tiến trình bị OS/container kill | Có thể vượt giới hạn tổng RAM/native memory dù chưa có Java OOME | RSS, cgroup/container memory, NMT, heap và native allocations |

Tăng `-Xmx` không trực tiếp làm tăng Metaspace. Heap và Metaspace là các vùng khác nhau; cả hai cùng tiêu thụ bộ nhớ tiến trình và phải nằm trong giới hạn RAM của máy/container.

## 10. Quan sát Metaspace bằng công cụ HotSpot

### 10.1. Xác nhận cờ và trạng thái JVM

Với tiến trình đang chạy, dùng `jcmd`:

```bash
jcmd -l
jcmd 24680 VM.version
jcmd 24680 VM.flags -all
```

Thay `24680` bằng PID thật. Tìm các cờ như `MetaspaceSize`, `MaxMetaspaceSize`, `CompressedClassSpaceSize`, `UseCompressedClassPointers`, `UseCompressedOops` và `ClassUnloading` nếu phiên bản JVM hiển thị chúng.

Các diagnostic command có thể khác nhau theo phiên bản và vendor. Kiểm tra lệnh hỗ trợ trước:

```bash
jcmd 24680 help
```

### 10.2. Xem thống kê Metaspace và class loader

Trên HotSpot có hỗ trợ các diagnostic command tương ứng:

```bash
jcmd 24680 VM.metaspace
jcmd 24680 VM.classloader_stats
```

`VM.metaspace` cung cấp thống kê vùng metadata, chunk và mức sử dụng theo khả năng của phiên bản. `VM.classloader_stats` giúp nhìn số lớp, chunk hoặc dung lượng metadata gắn với các class loader. Tên lệnh và định dạng output có thể thay đổi; dùng `jcmd PID help` nếu lệnh không có.

Khi có nhiều loader, hãy tìm loader có số lớp hoặc lượng metadata tăng bất thường. Một class loader có số liệu cao chưa chắc là leak: framework có thể hợp lệ khi nạp nhiều lớp. Cần so sánh trước/sau redeploy hoặc qua các chu kỳ tải tương đương.

### 10.3. ClassLoadingMXBean

Java cung cấp `ClassLoadingMXBean` để quan sát số lớp đã nạp và đã unload:

```java
import java.lang.management.ClassLoadingMXBean;
import java.lang.management.ManagementFactory;

public class ClassLoadingMetrics {
    public static void main(String[] args) {
        ClassLoadingMXBean bean =
                ManagementFactory.getClassLoadingMXBean();

        System.out.println("loaded=" + bean.getLoadedClassCount());
        System.out.println("totalLoaded=" + bean.getTotalLoadedClassCount());
        System.out.println("unloaded=" + bean.getUnloadedClassCount());
    }
}
```

`getLoadedClassCount()` là số lớp hiện đang được nạp; `getTotalLoadedClassCount()` là tổng số lớp đã được nạp kể từ khi JVM bắt đầu; `getUnloadedClassCount()` là tổng số lớp đã unload. Nếu tổng loaded tiếp tục tăng trong khi unloaded gần như không tăng, cần điều tra nguồn tạo lớp và class loader. Các bộ đếm này là tín hiệu, không tự chứng minh có leak.

## 11. Native Memory Tracking (NMT)

Metaspace là native memory, nên Native Memory Tracking của HotSpot có thể giúp phân tích mức sử dụng bộ nhớ theo nhóm. NMT phải được bật khi khởi động JVM; không thể bật đầy đủ hồi tố cho một tiến trình đã chạy mà trước đó chưa bật.

Khởi chạy với chế độ summary:

```bash
java -XX:NativeMemoryTracking=summary -jar app.jar
```

Hoặc dùng `detail` khi cần phân tích sâu hơn, chấp nhận thêm overhead:

```bash
java -XX:NativeMemoryTracking=detail -jar app.jar
```

Sau khi tiến trình khởi động, lấy baseline:

```bash
jcmd 24680 VM.native_memory baseline
jcmd 24680 VM.native_memory summary
```

Sau khi chạy workload hoặc redeploy, so sánh:

```bash
jcmd 24680 VM.native_memory summary.diff
```

NMT thường có nhóm `Class` để báo bộ nhớ liên quan đến class metadata, cùng các nhóm khác như Thread, Code, GC và Internal tùy phiên bản. Đừng nhầm NMT `Class` với toàn bộ bộ nhớ Java heap. NMT cũng có overhead và không nhất thiết bao phủ mọi allocation native do thư viện bên thứ ba thực hiện.

## 12. Đọc GC log và class unloading log

Trên JDK 9 trở lên, unified logging cho phép bật log liên quan đến Metaspace và class unloading:

```bash
java -Xlog:gc*,gc+metaspace=debug,class+unload=info:file=gc-metaspace.log:time,uptime,level,tags -jar app.jar
```

Khi đọc log, chú ý:

- Metaspace used/committed trước và sau GC.
- Số lớp được unload và thời điểm class unloading diễn ra.
- Tần suất GC liên quan đến metadata.
- Mức sử dụng class space nếu runtime hiển thị.
- Xu hướng sau mỗi lần deploy/undeploy hoặc sau một chu kỳ workload.

Trên JDK 8, cú pháp GC log và log class unloading khác với unified logging. Cần dùng tùy chọn phù hợp phiên bản và nhà cung cấp; không sao chép nguyên cú pháp `-Xlog` của JDK 9+ sang JDK 8.

Một lần GC không làm Metaspace used giảm không nhất thiết chứng minh class unloading bị hỏng. Có thể class loader vẫn reachable, collector chưa thực hiện unloading ở chu kỳ đó, hoặc phần metadata chưa được trả lại allocator/hệ điều hành ngay.

## 13. Quy trình điều tra Metaspace tăng liên tục

1. **Xác nhận loại lỗi:** phân biệt `Metaspace`, `Compressed class space`, Java heap OOME và tiến trình bị hệ điều hành/container kill.
2. **Ghi nhận cờ runtime:** dùng `jcmd PID VM.flags -all` để xem giới hạn Metaspace, class space và trạng thái compressed class pointers.
3. **Lấy baseline:** thu `VM.metaspace`, `VM.classloader_stats`, class loading counters và NMT nếu đã bật.
4. **Tái hiện workload có kiểm soát:** thực hiện cùng một chu kỳ tải hoặc redeploy và ghi số lớp được nạp/unload.
5. **Tìm loader tăng bất thường:** so sánh số lớp và metadata theo từng loader trước/sau chu kỳ.
6. **Kiểm tra class unloading:** xem GC log và `class+unload`; xác nhận collector/configuration có hỗ trợ unloading.
7. **Tìm tham chiếu giữ loader:** kiểm tra thread, TCCL, ThreadLocal, static cache, listener, timer, callback và JNI reference.
8. **Sửa vòng đời:** dừng worker, hủy scheduler, unregister listener, xóa cache và khôi phục context loader khi undeploy.
9. **Đo lại:** so sánh used/committed, số lớp loaded/unloaded và NMT diff sau nhiều chu kỳ.
10. **Chỉ điều chỉnh giới hạn sau khi hiểu xu hướng:** tăng `MaxMetaspaceSize` hoặc `CompressedClassSpaceSize` có thể trì hoãn OOME nhưng không sửa class-loader leak.

## 14. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| Metaspace là một phần của Java heap | Trong HotSpot, Metaspace dùng native memory; object `Class` mirror vẫn ở heap |
| Metaspace là vùng bắt buộc theo JVM Specification | Đây là cách triển khai của HotSpot; đặc tả mô tả Method Area trừu tượng |
| Tăng `-Xmx` sẽ giải quyết Metaspace OOME | Heap và Metaspace là các vùng khác nhau |
| `MetaspaceSize` là giới hạn tối đa | Đây là ngưỡng high-water mark ban đầu liên quan đến GC metadata; `MaxMetaspaceSize` mới là giới hạn cấu hình |
| `CompressedClassSpaceSize` là RAM đã dùng | Nó điều khiển vùng địa chỉ reserve cho compressed class space |
| Compressed class pointers và compressed oops giống nhau | Một loại nén class metadata pointer, loại kia nén object reference trên heap |
| Class unloading xảy ra ngay khi một lớp không còn được gọi | Lớp có thể unload khi defining loader không còn reachable và JVM thực hiện class unloading |
| Metaspace committed phải giảm ngay sau GC | Chunk/allocator và phiên bản JVM quyết định khi nào vùng committed có thể được tái sử dụng hoặc trả lại |
| Số lớp loaded tăng là chắc chắn có leak | Framework có thể nạp lớp hợp lệ; cần xem xu hướng unload và loader retention qua nhiều chu kỳ |
| Bật NMT sau khi ứng dụng chạy là đủ | NMT cần được bật khi JVM khởi động để thu thập dữ liệu phù hợp |

## 15. Tự kiểm tra kiến thức

1. Metaspace khác PermGen ở điểm nào và được giới thiệu trong phiên bản Java nào của HotSpot?
2. Vì sao Metaspace không thuộc Java heap dù vẫn lưu metadata của lớp?
3. Phân biệt metadata lớp, object `java.lang.Class`, static field value và mã máy JIT được lưu ở đâu.
4. Compressed class pointers có mục tiêu gì? Chúng khác compressed oops như thế nào?
5. Compressed Class Space là vùng gì? Vì sao reserved size không bằng RAM đã commit?
6. Phân biệt `MetaspaceSize`, `MaxMetaspaceSize` và `CompressedClassSpaceSize`.
7. Điều kiện quan trọng để class loader và các lớp do nó định nghĩa có thể được unload là gì?
8. Những loại tham chiếu nào thường giữ class loader cũ sau khi redeploy?
9. Khi gặp `OutOfMemoryError: Compressed class space`, nên kiểm tra vùng nào và vì sao tăng `-Xmx` không trực tiếp giải quyết?
10. `VM.metaspace`, `VM.classloader_stats`, ClassLoadingMXBean và NMT bổ sung cho nhau như thế nào?

## 16. Ghi nhớ

Trong HotSpot, Metaspace lưu metadata lớp bằng native memory; object `Class` mirror và object ứng dụng vẫn nằm trên heap. Khi compressed class pointers được bật, Compressed Class Space là vùng địa chỉ dành cho một phần class metadata và có giới hạn riêng. Muốn điều tra Metaspace tăng, hãy phân biệt used/committed/reserved, kiểm tra class loader và class unloading, đối chiếu GC log, `jcmd` và NMT. Tăng giới hạn bộ nhớ chỉ có ý nghĩa sau khi đã hiểu số lớp và vòng đời loader; nó không thay thế việc sửa tham chiếu giữ class loader ngoài ý muốn.
