# Compressed ordinary object pointers và compressed class pointers

## 1. Vì sao HotSpot nén con trỏ trên JVM 64-bit?

Trên JVM 64-bit, một địa chỉ con trỏ thông thường có thể chiếm 8 byte. Nếu mọi tham chiếu đến object và mọi con trỏ đến metadata lớp đều phải lưu đủ 8 byte, heap và cấu trúc runtime có thể tốn thêm nhiều bộ nhớ. HotSpot có hai cơ chế nén khác nhau để giảm chi phí đó:

- **Compressed ordinary object pointers (compressed oops):** nén tham chiếu đến object trên Java heap.
- **Compressed class pointers:** nén con trỏ đến metadata lớp của HotSpot, thường gọi là `Klass` metadata.

Hai cơ chế có mục tiêu gần nhau nhưng tham chiếu đến hai loại dữ liệu khác nhau. Compressed oops giúp giảm kích thước tham chiếu object trong trường, mảng và các cấu trúc heap phù hợp. Compressed class pointers giúp giảm kích thước con trỏ lớp trong object header và các cấu trúc runtime liên quan.

Các cơ chế này là chi tiết triển khai của HotSpot, không phải yêu cầu bắt buộc của JVM Specification. Tên cờ, mặc định và khả năng sử dụng phụ thuộc phiên bản JVM, kiến trúc, kích thước heap và cấu hình.

## 2. Phân biệt object reference và class metadata pointer

Một object Java có thể tham chiếu đến object khác, đồng thời JVM cần biết object đó thuộc lớp nào. Hai loại thông tin này khác nhau:

```text
Java heap
┌──────────────────────────────────────────────┐
│ Object A                                     │
│  object header                               │
│   ├── mark word                              │
│   └── class pointer  ───────────────┐        │
│  fields                             │        │
│   └── reference to Object B ────┐   │        │
└─────────────────────────────────│───│────────┘
                                  │   │
                                  v   v
                             Object B Klass metadata
                             (Java heap) (Metaspace)
```

- Tham chiếu từ trường của `Object A` đến `Object B` là **object reference**. Compressed oops có thể lưu tham chiếu này bằng dạng hẹp.
- Con trỏ từ object header đến metadata mô tả lớp của `Object A` là **class pointer**. Compressed class pointers có thể lưu con trỏ này bằng dạng hẹp.

Không nên nhầm class pointer với object `java.lang.Class`. Mỗi lớp có một class mirror dạng object `java.lang.Class` ở Java heap; metadata nội bộ `Klass` của HotSpot được lưu trong vùng metadata native. Object `Class` và `Klass` metadata có quan hệ với nhau nhưng không phải cùng một vùng nhớ.

## 3. Compressed ordinary object pointers (compressed oops)

### 3.1. Compressed oops lưu gì?

Compressed oops là cách HotSpot biểu diễn một số tham chiếu object bằng giá trị hẹp 32-bit thay vì con trỏ 64-bit đầy đủ. Thay vì lưu trực tiếp địa chỉ tuyệt đối của object, JVM lưu một giá trị đã mã hóa rồi giải mã khi cần truy cập object.

Điều này thường có lợi cho:

- Trường tham chiếu trong object.
- Phần tử tham chiếu trong object array.
- Các cấu trúc heap khác dùng compressed oop theo cách triển khai của HotSpot.

Ví dụ, lớp sau có hai trường tham chiếu:

```java
class Order {
    Customer customer;
    Address shippingAddress;
}
```

Nếu compressed oops được bật, các trường `customer` và `shippingAddress` có thể được lưu bằng dạng tham chiếu hẹp trong object layout. Điều này làm giảm dung lượng mỗi tham chiếu so với cách lưu con trỏ 64-bit đầy đủ.

Compressed oops không có nghĩa mọi biến tham chiếu Java ở mọi nơi đều luôn là một ô 32-bit. Biến cục bộ có thể được compiler giữ trong thanh ghi hoặc stack theo cách thực thi; cơ chế nén chủ yếu mô tả biểu diễn tham chiếu object mà HotSpot sử dụng trong heap và các cấu trúc liên quan.

### 3.2. Cách mã hóa và giải mã

Mô hình khái quát của compressed oop có thể biểu diễn như sau:

\[
\text{address} = \text{base} + (\text{narrowOop} \ll \text{shift})
\]

Trong đó:

- `narrowOop` là giá trị tham chiếu hẹp được lưu.
- `base` là địa chỉ nền của vùng heap được dùng trong phép giải mã.
- `shift` biểu diễn số bit dịch trái, gắn với căn chỉnh object.

Trong biểu diễn compressed oop của HotSpot, giá trị hẹp bằng `0` được dành cho tham chiếu `null`; bộ giải mã xử lý trường hợp này riêng. Công thức trên mô tả cách giải mã một tham chiếu khác `null` ở mức khái quát.

Vì object được căn chỉnh theo ranh giới nhất định, một số bit thấp của địa chỉ luôn bằng 0. HotSpot có thể bỏ các bit này khi lưu tham chiếu và khôi phục chúng bằng phép dịch trái khi giải mã. Khi heap nằm trong một vùng địa chỉ phù hợp, base có thể bằng 0 (zero-based mode); trong trường hợp khác, JVM có thể dùng base khác 0. Cách chọn mode phụ thuộc nền tảng, địa chỉ heap và cấu hình runtime.

Đây là mô hình giải thích, không phải hợp đồng API để ứng dụng tự mã hóa địa chỉ. Không được tự xử lý giá trị narrow oop trong code Java thông thường.

### 3.3. Vì sao 32-bit có thể biểu diễn vùng heap lớn hơn 4 GB?

Một giá trị 32-bit có (2^{32}) tổ hợp. Nếu dùng trực tiếp làm địa chỉ byte, nó chỉ biểu diễn được một phạm vi 4 GiB. Nhưng compressed oops không nhất thiết ánh xạ một giá trị sang đúng một byte. Khi các object được căn chỉnh, JVM có thể dịch trái giá trị hẹp để khôi phục địa chỉ, nhờ đó một giá trị 32-bit có thể bao phủ một vùng địa chỉ lớn hơn 4 GiB.

Ví dụ khái niệm: nếu mỗi địa chỉ object hợp lệ cách nhau theo bội số 8 byte, ba bit thấp luôn bằng 0. Lưu phần còn lại và dịch trái 3 bit khi giải mã giúp mở rộng phạm vi địa chỉ có thể biểu diễn. Phạm vi thực tế còn phụ thuộc base, mode, alignment và giới hạn địa chỉ của nền tảng.

Trên HotSpot, compressed oops thường được bật tự động trên JVM 64-bit khi ergonomics đánh giá heap và nền tảng phù hợp. Với cấu hình căn chỉnh 8 byte phổ biến, phạm vi heap thường được nhắc đến quanh 32 GiB; tăng alignment có thể mở rộng phạm vi biểu diễn nhưng làm tăng padding. Địa chỉ heap thực tế, mode mã hóa, phiên bản và nền tảng cũng ảnh hưởng quyết định, nên 32 GiB không phải ngưỡng tuyệt đối cho mọi máy.

## 4. Compressed class pointers

### 4.1. Class pointer trỏ đến đâu?

HotSpot cần metadata để biết một object thuộc lớp nào, lớp có superclass/interface nào và cách dispatch phương thức ra sao. Metadata nội bộ này được biểu diễn bằng cấu trúc `Klass` và các cấu trúc liên quan trong Metaspace.

Trong object header kiểu truyền thống của HotSpot, có một trường class pointer trỏ đến `Klass` metadata. Trên JVM 64-bit, trường này có thể được biểu diễn bằng **compressed class pointer** (còn gọi là `narrowKlass`) thay vì con trỏ 64-bit đầy đủ.

Compressed class pointers có thể giúp giảm kích thước object header và các cấu trúc runtime chứa class pointer. Nó không nén tham chiếu từ object này sang object khác; đó là vai trò của compressed oops.

### 4.2. Compressed Class Space

Để giải mã narrowKlass, HotSpot cần một vùng địa chỉ class metadata có thể được tham chiếu bằng dạng nén. Vùng địa chỉ này được gọi là **Compressed Class Space**. Khi compressed class pointers được bật, một phần class metadata được cấp phát trong vùng này; phần metadata khác nằm trong Metaspace ngoài class space.

Mô hình khái quát:

```text
HotSpot native memory
└── Metaspace
    ├── Compressed Class Space
    │   └── Klass metadata có thể được tham chiếu bằng narrowKlass
    └── Metaspace khác
        └── Các metadata và cấu trúc liên quan khác

Java heap
├── Object và array
├── Các trường reference (có thể dùng compressed oops)
└── Class mirror: java.lang.Class

Object header (mô hình HotSpot truyền thống)
├── Mark word
└── Klass pointer (có thể là compressed class pointer)
```

Compressed Class Space là vùng địa chỉ thuộc tổ chức Metaspace của HotSpot, không phải một Java heap thứ hai. Kích thước vùng reserve không đồng nghĩa toàn bộ vùng đó đã được commit thành RAM.

### 4.3. Mô hình mã hóa narrowKlass

Tương tự compressed oop, narrowKlass là giá trị hẹp được giải mã thành địa chỉ metadata. Mô hình khái quát:

\[
\text{Klass address} = \text{classBase} + (\text{narrowKlass} \ll \text{classShift})
\]

`classBase` và `classShift` thuộc cách triển khai HotSpot trên nền tảng cụ thể. Class space được bố trí để các địa chỉ metadata phù hợp với biểu diễn hẹp. Công thức giúp hiểu cơ chế tiết kiệm bit; ứng dụng không được dựa vào địa chỉ nội bộ hoặc tự giải mã narrowKlass.

## 5. So sánh compressed oops và compressed class pointers

| Tiêu chí | Compressed oops | Compressed class pointers |
|---|---|---|
| Tên biểu diễn hẹp | `narrowOop` | `narrowKlass` |
| Trỏ đến | Object trên Java heap | `Klass` metadata của HotSpot |
| Vùng liên quan | Java heap | Metaspace, đặc biệt Compressed Class Space |
| Vị trí dễ hình dung | Trường reference và object array | Class pointer trong object header/cấu trúc runtime |
| Cờ HotSpot | `UseCompressedOops` | `UseCompressedClassPointers` |
| Mục tiêu | Giảm kích thước object reference | Giảm kích thước class metadata pointer |
| Lỗi bộ nhớ đặc trưng | Không có OOME riêng chỉ dành cho compressed oop; heap allocation vẫn có thể thất bại | Có thể gặp `OutOfMemoryError: Compressed class space` khi class space cạn |

Hai cơ chế có thể cùng được bật trên JVM 64-bit, nhưng cần kiểm tra trạng thái thực tế. Bật compressed oops không chứng minh compressed class pointers cũng bật và ngược lại.

## 6. Object header và tác động đến kích thước object

Trong layout HotSpot 64-bit truyền thống, object header thường gồm:

- **Mark word:** chứa thông tin runtime như trạng thái khóa, hash code identity hoặc dữ liệu GC tùy trạng thái object.
- **Klass word:** con trỏ đến metadata lớp; có thể được nén nếu compressed class pointers đang bật.

Array còn có thông tin độ dài. Sau header là các field instance và padding cần thiết để đáp ứng căn chỉnh object.

Với một số cấu hình HotSpot 64-bit truyền thống, mark word thường chiếm 8 byte và compressed klass word chiếm 4 byte; nếu class pointer không nén, trường này có thể cần 8 byte. Đây chỉ là mô hình minh họa. Layout thực tế phụ thuộc phiên bản HotSpot, kiến trúc, tùy chọn VM, loại object, field layout và các tính năng object header mới hơn.

Ví dụ:

```java
class Point {
    int x;
    int y;
}

class Node {
    Node next;
    Object value;
}
```

Với `Point`, phần dữ liệu chủ yếu là hai trường nguyên thủy. Với `Node`, ngoài header còn có hai trường tham chiếu; compressed oops có thể giảm kích thước lưu các tham chiếu này. Kích thước cuối cùng còn chịu ảnh hưởng của padding và alignment, vì vậy không thể chỉ cộng kích thước kiểu Java để suy ra object size.

### 6.1. Alignment và padding

HotSpot thường căn chỉnh object theo bội số của `ObjectAlignmentInBytes`. Giá trị phổ biến là 8 byte, nhưng có thể được cấu hình theo các giá trị hợp lệ mà JVM hỗ trợ. Padding làm cho object bắt đầu ở địa chỉ phù hợp và có thể khiến kích thước object lớn hơn tổng kích thước header cộng field.

Alignment có hai ảnh hưởng:

- Nó có thể tạo khoảng trống giữa cuối dữ liệu object và ranh giới object tiếp theo.
- Nó quyết định có thể bỏ bao nhiêu bit thấp khi mã hóa tham chiếu nén.

Tăng alignment có thể mở rộng phạm vi địa chỉ mà compressed reference biểu diễn được, nhưng cũng có thể tăng padding và dung lượng heap thực tế. Vì vậy, thay `ObjectAlignmentInBytes` không phải cách tối ưu miễn phí.

## 7. Ergonomics: vì sao JVM tự bật hoặc tắt nén?

HotSpot thường tự chọn trạng thái hai cơ chế dựa trên các điều kiện khác nhau. Compressed oops phụ thuộc nền tảng, vùng địa chỉ heap, kích thước heap và object alignment. Compressed class pointers phụ thuộc khả năng bố trí/reserve vùng Compressed Class Space và các điều kiện của implementation. Đây là một phần của JVM ergonomics.

Các tình huống có thể ảnh hưởng đến lựa chọn:

- JVM 64-bit trên nền tảng hỗ trợ thường có thể bật compressed oops và compressed class pointers theo mặc định.
- Heap quá lớn so với phạm vi biểu diễn nén có thể khiến HotSpot tắt compressed oops hoặc chọn mode khác.
- `ObjectAlignmentInBytes` ảnh hưởng đến căn chỉnh object, padding và phạm vi biểu diễn compressed oops.
- `CompressedClassSpaceSize` ảnh hưởng đến vùng địa chỉ dành cho compressed class space khi cơ chế class pointer nén được sử dụng.
- Cờ bật/tắt tường minh có thể thay đổi quyết định ergonomics, nhưng chỉ hợp lệ khi JVM và nền tảng hỗ trợ.

Không nên suy ra trạng thái chỉ từ kích thước heap hoặc từ việc JVM là 64-bit. Hãy xem cờ hiệu lực của đúng tiến trình.

## 8. Các cờ HotSpot cần biết

| Cờ | Ý nghĩa | Tác động cần hiểu |
|---|---|---|
| `-XX:+UseCompressedOops` | Bật compressed ordinary object pointers | Giảm kích thước một số tham chiếu object trên heap |
| `-XX:-UseCompressedOops` | Tắt compressed oops | Tham chiếu object dùng biểu diễn rộng hơn theo layout runtime |
| `-XX:+UseCompressedClassPointers` | Bật compressed class pointers | Dùng narrowKlass cho class metadata pointer khi hỗ trợ |
| `-XX:-UseCompressedClassPointers` | Tắt compressed class pointers | Class pointer dùng biểu diễn không nén; object header có thể lớn hơn |
| `-XX:ObjectAlignmentInBytes=<size>` | Cấu hình căn chỉnh object | Ảnh hưởng padding và phạm vi mã hóa compressed oops |
| `-XX:CompressedClassSpaceSize=<size>` | Kích thước vùng địa chỉ Compressed Class Space | Liên quan đến khả năng chứa metadata được tham chiếu bằng narrowKlass |
| `-Xmx<size>` | Giới hạn heap tối đa | Có thể ảnh hưởng quyết định ergonomics của compressed oops |

Ví dụ xem các cờ mặc định/hiệu lực trong JVM mới:

```bash
java -XX:+PrintFlagsFinal -version
```

Tìm các dòng `UseCompressedOops`, `UseCompressedClassPointers`, `ObjectAlignmentInBytes` và `CompressedClassSpaceSize`. Đây là tùy chọn chẩn đoán HotSpot; output có thể khác giữa các phiên bản và nhà cung cấp.

Với tiến trình đang chạy, dùng `jcmd`:

```bash
jcmd -l
jcmd 24680 VM.flags -all
jcmd 24680 VM.info
```

Thay `24680` bằng PID thực tế. `VM.flags -all` cho biết giá trị cờ của tiến trình; `VM.info` cung cấp thêm thông tin runtime theo implementation. Kiểm tra `jcmd PID help` nếu một diagnostic command không có trong phiên bản đang dùng.

## 9. Lợi ích và chi phí của compressed pointers

### 9.1. Lợi ích về bộ nhớ

Khi object reference được lưu bằng 4 byte thay vì 8 byte, một object có nhiều trường tham chiếu có thể nhỏ hơn. Object array chứa nhiều phần tử reference cũng có thể tiết kiệm đáng kể dung lượng. Khi số object lớn, mức giảm footprint có thể giúp:

- Heap chứa được nhiều object hơn trong cùng giới hạn RAM.
- Giảm lượng dữ liệu phải đọc/ghi qua cache và memory bus.
- Giảm áp lực bộ nhớ và trong một số workload có thể giảm công việc GC do heap footprint thấp hơn.

Compressed class pointers có thể giảm kích thước class word trong object header và các cấu trúc runtime liên quan. Lợi ích tổng thể phụ thuộc số lượng object, kiểu layout và số lớp.

### 9.2. Chi phí giải mã

JVM phải giải mã giá trị hẹp thành địa chỉ để truy cập object hoặc metadata. Việc này có thể cần phép cộng base và dịch bit. JIT thường tối ưu các phép toán này, nên chi phí trên mỗi lần truy cập thường nhỏ trong nhiều workload, nhưng không nên giả định nén luôn nhanh hơn trong mọi tình huống.

Nếu tắt nén, con trỏ có thể được dùng trực tiếp ở dạng rộng hơn, nhưng object/metadata structures có thể chiếm nhiều bộ nhớ hơn. Hiệu năng cuối cùng phụ thuộc CPU, cache, heap layout, workload và GC.

### 9.3. Đánh đổi khi tăng heap

Tăng `-Xmx` có thể làm JVM thay đổi quyết định compressed oops. Nếu nén bị tắt, mỗi tham chiếu object có thể chiếm nhiều byte hơn, khiến heap lớn hơn nhưng số object chứa được trong cùng dung lượng lại giảm tương đối.

Điều này không có nghĩa phải giữ heap dưới một ngưỡng cố định. Ứng dụng cần heap đủ lớn để tránh GC quá thường xuyên hoặc OOME. Hãy benchmark với workload đại diện và kiểm tra cờ hiệu lực trước/sau khi thay đổi `-Xmx`.

## 10. Kiểm tra object layout bằng công cụ

### 10.1. Java Object Layout (JOL)

JOL là thư viện hỗ trợ quan sát layout object của JVM đang chạy. Có thể dùng `ClassLayout` để in header, field và padding của một instance:

```java
import org.openjdk.jol.info.ClassLayout;

public class LayoutDemo {
    static class Node {
        int id;
        Object value;
        Node next;
    }

    public static void main(String[] args) {
        Node node = new Node();
        System.out.println(ClassLayout.parseInstance(node).toPrintable());
    }
}
```

JOL là thư viện bên ngoài JDK, cần thêm dependency phù hợp vào dự án. Kết quả phản ánh runtime, phiên bản, kiến trúc và cờ JVM đang chạy. Một số thông tin có thể cần quyền truy cập nội bộ hoặc hỗ trợ từ JVM; hãy đọc cảnh báo trong output.

JOL hữu ích để so sánh object layout khi bật/tắt compressed oops hoặc compressed class pointers trong các lần chạy riêng. Không nên lấy một con số từ máy này làm kích thước cố định cho mọi JVM.

### 10.2. Đọc cờ runtime và heap info

Kết hợp:

```bash
jcmd 24680 VM.flags -all
jcmd 24680 VM.info
jcmd 24680 GC.heap_info
```

`VM.flags -all` xác nhận cờ nén và alignment; `VM.info` cung cấp thông tin tổng hợp; `GC.heap_info` cho biết trạng thái heap theo khả năng của JVM. Các lệnh này giúp giải thích vì sao hai môi trường có object layout hoặc footprint khác nhau.

## 11. Tình huống phân tích: heap tăng và object footprint thay đổi

Giả sử một ứng dụng xử lý hàng triệu object `Node`, mỗi object chứa hai tham chiếu. Khi so sánh hai lần chạy:

| Thuộc tính | Lần chạy A | Lần chạy B |
|---|---|---|
| JVM | HotSpot 64-bit | HotSpot 64-bit |
| Compressed oops | Enabled | Disabled |
| Compressed class pointers | Enabled | Enabled |
| Alignment | 8 byte | 8 byte |
| Heap max | 4 GiB | 40 GiB |

Đây là bộ số liệu giả định để minh họa, không phải dự đoán mặc định cho mọi HotSpot. Nếu lần chạy B dùng tham chiếu rộng hơn, các trường reference trong object có thể tăng footprint. Với số object rất lớn, chênh lệch nhỏ trên mỗi object có thể cộng thành nhiều dung lượng heap.

Quy trình phân tích:

1. Xác nhận cờ thực tế bằng `jcmd PID VM.flags -all`.
2. Dùng JOL để so sánh layout của cùng một class trong hai lần chạy.
3. Dùng heap histogram hoặc heap dump để kiểm tra số lượng object và retained size.
4. Đo GC pause, throughput và CPU bằng cùng một workload.
5. So sánh cả RAM tiến trình, không chỉ `-Xmx`, vì native memory và Metaspace cũng góp vào footprint.

Không kết luận compressed oops là nguyên nhân duy nhất nếu hai lần chạy còn khác GC, JDK, heap occupancy, dữ liệu đầu vào hoặc mức warm-up.

## 12. Các lỗi và dấu hiệu cần chú ý

| Triệu chứng | Điều cần kiểm tra |
|---|---|
| Heap footprint tăng sau khi nâng `-Xmx` | Compressed oops có bị thay đổi trạng thái không; alignment và object layout có khác không |
| `OutOfMemoryError: Compressed class space` | Class space, `CompressedClassSpaceSize`, số lớp và class loader; đây không phải lỗi compressed oops |
| `OutOfMemoryError: Metaspace` | Metaspace used/committed, class unloading và loader retention |
| RSS cao hơn nhiều so với heap used | Native memory, Metaspace, thread stack, code cache, direct buffer và vùng đã commit |
| Object size khác giữa hai máy | JDK/vendor, CPU architecture, compressed flags, object alignment và layout implementation |

Compressed oops không có một loại OOME riêng tương đương `Compressed class space`. Nếu heap không thể cấp phát object, lỗi thường được báo theo dạng heap OOME; nguyên nhân có thể là heap limit, fragmentation hoặc không đủ vùng cấp phát phù hợp.

## 13. Quy trình chẩn đoán compressed pointers

1. Xác định đúng JVM đang chạy: phiên bản, vendor, kiến trúc và PID.
2. Lấy `VM.flags -all`; ghi trạng thái `UseCompressedOops`, `UseCompressedClassPointers`, `ObjectAlignmentInBytes`, `CompressedClassSpaceSize` và `MaxHeapSize`.
3. Dùng `VM.info` và `GC.heap_info` để hiểu cấu hình heap và runtime.
4. Nếu cần biết kích thước object, dùng JOL trên đúng JVM và cùng class.
5. Nếu nghi ngờ class space cạn, xem `VM.metaspace`, class loader stats và thông báo OOME cụ thể.
6. Nếu heap footprint thay đổi, so sánh object count, retained size, alignment và compressed oops giữa các lần chạy.
7. Benchmark cùng workload, cùng JDK và cấu hình gần tương đương; chỉ thay một nhóm cờ trong mỗi lần thử.
8. Ghi lại cả heap, native memory, GC và throughput trước khi quyết định giữ cấu hình.

Không nên tắt compressed pointers chỉ vì muốn đơn giản hóa cách đọc địa chỉ. Việc tắt nén có thể tăng footprint và thay đổi hiệu năng; chỉ thử khi có giả thuyết cụ thể và phép đo xác nhận.

## 14. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| Compressed oops nén con trỏ đến class metadata | Nó nén tham chiếu đến object trên heap |
| Compressed class pointers nén object references | Nó nén con trỏ đến `Klass` metadata của HotSpot |
| `java.lang.Class` object chính là `Klass` metadata | Class mirror nằm trên heap; `Klass` metadata là cấu trúc nội bộ trong Metaspace |
| Giá trị 32-bit chỉ có thể trỏ đến 4 GiB | Với base và shift dựa trên alignment, compressed reference có thể bao phủ vùng địa chỉ lớn hơn |
| JVM 64-bit luôn bật cả hai cơ chế nén | Trạng thái phụ thuộc ergonomics, nền tảng, heap và cờ hiệu lực |
| Tăng alignment luôn tiết kiệm bộ nhớ | Alignment lớn hơn có thể mở rộng phạm vi nén nhưng tăng padding |
| `CompressedClassSpaceSize` là kích thước Java heap | Đây là vùng địa chỉ của compressed class space trong Metaspace |
| Tắt compressed oops chỉ ảnh hưởng CPU | Nó có thể làm object footprint tăng vì reference rộng hơn |
| Một layout đo được là cố định cho mọi JDK | Layout phụ thuộc HotSpot version, flags, kiến trúc và loại object |

## 15. Tự kiểm tra kiến thức

1. Compressed oops và compressed class pointers trỏ đến hai loại dữ liệu nào?
2. Vì sao một giá trị 32-bit có thể biểu diễn tham chiếu trong vùng địa chỉ lớn hơn 4 GiB?
3. `base` và `shift` có vai trò gì trong mô hình giải mã narrowOop?
4. Compressed Class Space liên quan thế nào đến narrowKlass và Metaspace?
5. Phân biệt `UseCompressedOops` và `UseCompressedClassPointers`.
6. Vì sao object header của HotSpot có thể nhỏ hơn khi compressed class pointers được bật?
7. `ObjectAlignmentInBytes` ảnh hưởng đến object padding và pointer encoding như thế nào?
8. Vì sao tăng `-Xmx` có thể làm thay đổi trạng thái compressed oops và footprint object?
9. JOL và `jcmd VM.flags -all` cung cấp hai loại bằng chứng nào?
10. Khi gặp `OutOfMemoryError: Compressed class space`, cần kiểm tra những vùng và cờ nào?

## 16. Ghi nhớ

Compressed oops nén tham chiếu đến object trên Java heap; compressed class pointers nén con trỏ đến `Klass` metadata trong HotSpot. Hai cơ chế dùng các vùng địa chỉ và cờ riêng, có thể cùng được bật nhưng phải kiểm tra trạng thái thực tế. Base, shift và object alignment cho phép giá trị hẹp biểu diễn một phạm vi địa chỉ lớn hơn kích thước thô của nó. Khi phân tích footprint hoặc lỗi bộ nhớ, hãy xác nhận cờ runtime, đo object layout bằng công cụ phù hợp và đối chiếu heap với Metaspace/native memory trước khi thay đổi cấu hình.
