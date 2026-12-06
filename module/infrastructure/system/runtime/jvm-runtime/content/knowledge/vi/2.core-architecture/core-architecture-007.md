# Phân biệt mô hình logic trong JVMS với bố trí bộ nhớ thực tế

Đặc tả máy ảo Java (*Java Virtual Machine Specification – JVMS*) mô tả các vùng dữ liệu runtime để định nghĩa cách chương trình Java được thực thi. Những vùng như JVM stack, heap, method area và runtime constant pool là một **mô hình logic**: chúng xác định dữ liệu nào phải tồn tại và hành vi mà JVM phải bảo đảm. Đặc tả không yêu cầu mọi JVM phải đặt từng thành phần vào một vùng địa chỉ vật lý cố định hay dùng cùng một cấu trúc nội bộ.

Khi phân tích một tiến trình Java, cần tách hai câu hỏi. Câu hỏi thứ nhất là “theo JVMS, dữ liệu và hành vi này thuộc vùng runtime nào?”. Câu hỏi thứ hai là “JVM đang dùng, chẳng hạn HotSpot, hiện thực vùng đó bằng cấu trúc và bộ nhớ nào?”. Nếu đồng nhất hai câu hỏi, bạn dễ kết luận sai rằng mọi object luôn có một vùng nhớ vật lý riêng trên heap, mọi stack frame luôn tương ứng một frame native, hoặc method area chính là một vùng tên `Metaspace` trên mọi JVM.

Bài học này thuộc chương **Kiến trúc lõi** của module RUNTIME_JVM_RUNTIME. Trọng tâm là đọc đúng mô hình trong JVMS, nhận diện các khác biệt triển khai, rồi chọn công cụ phù hợp để quan sát heap, stack, metadata lớp và native memory.

Sau bài học, bạn có thể:

- Liệt kê các runtime data areas trong JVMS và phân biệt vùng dùng chung với vùng riêng từng luồng.
- Giải thích dữ liệu chính được lưu trong JVM stack, frame, heap, method area và runtime constant pool.
- Phân biệt yêu cầu ngữ nghĩa của đặc tả với chi tiết bố trí bộ nhớ của một JVM cụ thể.
- Mô tả một số ánh xạ thường gặp trong HotSpot như Java heap, Metaspace, code cache và native thread stack.
- Hiểu vì sao JIT, inlining và escape analysis khiến frame hoặc object logic không nhất thiết có một bản sao vật lý tương ứng.
- Chọn heap dump, thread dump, GC log, JFR và Native Memory Tracking để kiểm chứng giả thuyết.

## 1. Mô hình logic và bố trí vật lý là hai lớp mô tả khác nhau

JVMS định nghĩa một máy ảo trừu tượng. Đặc tả nói JVM phải thể hiện hành vi nào, bytecode được hiểu ra sao và các runtime data areas phải cung cấp những khả năng gì. Một JVM hiện thực đặc tả có thể chọn cấu trúc dữ liệu, thuật toán cấp phát, cách quản lý bộ nhớ và cách tối ưu mã phù hợp với nền tảng.

Ví dụ, JVMS quy định mỗi lần gọi phương thức có một frame logic trên JVM stack của luồng thực thi. Frame có local variables, operand stack và tham chiếu đến runtime constant pool của lớp hiện tại. Điều đó không có nghĩa mọi JVM phải tạo một cấu trúc C/C++ giống hệt nhau hoặc mọi frame logic phải chiếm một khối native stack với cùng layout.

Tương tự, JVMS mô tả heap là vùng dữ liệu runtime nơi các instance và array được cấp phát theo mô hình máy ảo. JVM có thể dùng TLAB, nhiều vùng heap, region, collector khác nhau và các tối ưu hóa để hiện thực việc cấp phát. Những chi tiết này không thay đổi ngữ nghĩa Java mà chương trình được phép quan sát.

### Đừng nhầm JVMS với Java Memory Model

Hai khái niệm có tên gần nhau nhưng giải quyết hai vấn đề khác nhau:

| Khái niệm | Câu hỏi chính |
|---|---|
| **JVMS runtime data areas** | JVM cần những vùng dữ liệu logic nào để thực thi class file và phương thức? |
| **Java Memory Model (JMM)** | Các luồng nhìn thấy thao tác đọc/ghi bộ nhớ của nhau như thế nào; quan hệ happens-before và tính hợp lệ của tối ưu hóa đồng thời được xác định ra sao? |

JVMS giúp hiểu stack, heap, frame, method area và constant pool. JMM giúp hiểu visibility, ordering, `volatile`, `synchronized`, data race và happens-before. Khi điều tra một lỗi đồng thời, có thể cần cả hai, nhưng không nên dùng sơ đồ runtime data areas để suy ra trực tiếp mọi quy tắc visibility giữa các luồng.

## 2. Các runtime data areas theo JVMS

JVMS phân chia runtime data areas thành vùng được chia sẻ giữa các luồng và vùng gắn với từng luồng. Sơ đồ sau thể hiện quan hệ logic, không phải sơ đồ địa chỉ bộ nhớ của một tiến trình HotSpot.

```mermaid
flowchart TB
    subgraph Shared[Được chia sẻ giữa các luồng]
        H[Heap\nInstances và arrays]
        M[Method area\nPer-class structures, methods, fields]
        R[Runtime constant pool\nMột pool cho mỗi class/interface]
        M --> R
    end
    subgraph T1[Luồng A]
        P1[PC register]
        S1[JVM stack]
        F1[Frame hiện hành\nLocals + operand stack + pool reference]
        S1 --> F1
    end
    subgraph T2[Luồng B]
        P2[PC register]
        S2[JVM stack]
        F2[Frame hiện hành]
        S2 --> F2
    end
    N1[Native method stack nếu được triển khai]
    N2[Native method stack nếu được triển khai]
```

| Runtime data area | Phạm vi trong mô hình JVMS | Vai trò |
|---|---|---|
| PC register | Riêng từng luồng | Giữ địa chỉ hoặc vị trí của lệnh JVM hiện tại đối với phương thức đang thực thi. |
| JVM stack | Riêng từng luồng | Chứa các frame của những lần gọi phương thức đang hoạt động trên luồng. |
| Heap | Chia sẻ | Vùng runtime dùng cho các instance và array. |
| Method area | Chia sẻ | Lưu cấu trúc theo lớp, dữ liệu phương thức, trường và runtime constant pool. |
| Runtime constant pool | Theo từng class/interface; thuộc method area trong mô hình | Chứa các hằng và tham chiếu biểu tượng phục vụ liên kết, phân giải và thực thi. |
| Native method stack | Theo luồng nếu JVM hỗ trợ/triển khai | Hỗ trợ thực thi native method; có thể được tổ chức theo cách riêng của JVM. |

Các vùng này là những thành phần của mô hình đặc tả. Chúng không bắt buộc phải ánh xạ thành các vùng vật lý tách biệt, có tên giống hệt, hoặc được quản lý bởi cùng một bộ cấp phát trong mọi JVM.

## 3. Các vùng riêng theo luồng

### 3.1. PC register

Mỗi luồng có một PC register riêng. Khi luồng đang thực thi một phương thức Java, PC register biểu diễn vị trí lệnh JVM hiện tại. Nếu luồng đang thực thi native method, giá trị của PC register theo mô hình JVMS là không được xác định.

PC register giúp mô hình hóa việc một luồng có thể tạm dừng ở một lệnh và tiếp tục sau đó. Nó không phải một bộ đếm chương trình toàn cục dùng chung cho cả JVM. Mỗi luồng có tiến trình thực thi độc lập nên cần vị trí lệnh riêng.

### 3.2. JVM stack và stack frame

Mỗi luồng có JVM stack riêng. Stack lưu frame; mỗi frame tương ứng với một lần gọi phương thức. Khi gọi phương thức, frame mới được tạo cho lần gọi đó. Khi phương thức trả về bình thường hoặc kết thúc bất thường do ngoại lệ không được xử lý trong frame, frame được loại khỏi stack.

Một frame theo mô hình JVMS có ba thành phần chính:

1. **Local variables:** mảng các slot chứa tham số và biến cục bộ mà bytecode sử dụng. Với phương thức instance, slot đầu thường chứa `this`; phương thức `static` không có slot `this`. `long` và `double` chiếm hai slot liên tiếp trong mô hình biến cục bộ.
2. **Operand stack:** ngăn xếp toán hạng mà bytecode dùng để tính toán, truyền đối số và nhận kết quả. Các lệnh như `iload`, `iadd`, `invokevirtual` và `ireturn` thao tác trên stack này.
3. **Tham chiếu runtime constant pool:** cho phép frame truy cập các hằng và tham chiếu biểu tượng của lớp chứa phương thức đang chạy.

`max_locals` và `max_stack` trong `Code` attribute của phương thức cung cấp kích thước tối đa cần thiết cho local variables và operand stack trong mô hình bytecode. Đây là metadata phục vụ xác minh và thực thi bytecode, không phải cam kết về số byte native memory mà một frame sẽ chiếm.

Ví dụ:

```java
class OrderService {
    int calculate(int quantity, int price) {
        int total = quantity * price;
        return total;
    }

    static int normalize(int value) {
        return Math.max(value, 0);
    }
}
```

Trong frame của `calculate`, `this` và các tham số có vị trí trong local variables; phép nhân dùng operand stack để lấy hai toán hạng và đẩy kết quả. Frame của `normalize` không có `this`. Khi `calculate` gọi một phương thức khác, frame gọi vẫn tồn tại và giữ trạng thái cần để tiếp tục sau lời gọi.

JVM stack có thể có giới hạn cố định hoặc được mở rộng theo cách triển khai. Nếu một luồng cần stack sâu hơn mức cho phép, JVM có thể ném `StackOverflowError`; nếu không thể cấp phát hoặc mở rộng stack theo điều kiện đặc tả, có thể xảy ra `OutOfMemoryError`. Cấu hình như `-Xss` là tùy chọn của một số JVM, chẳng hạn HotSpot, chứ không phải một tham số bắt buộc có cùng ý nghĩa vật lý ở mọi triển khai.

### 3.3. Native method stack

Native method stack hỗ trợ phương thức native, thường là mã được viết bằng C/C++ thông qua JNI hoặc cơ chế native tương đương. JVMS cho phép JVM triển khai native method stack theo cách phù hợp với nền tảng; một số JVM có thể dùng stack native riêng, một số có thể tích hợp cách quản lý với stack của luồng.

Vì thế, khi xem một thread dump hoặc native memory report, không nên giả định ranh giới giữa Java frame và native frame luôn là một vùng nhớ đơn giản, cố định. Một luồng có thể đi qua Java code, native code rồi quay lại Java code trong cùng một chuỗi thực thi.

## 4. Các vùng được chia sẻ

### 4.1. Heap

Trong mô hình JVMS, heap được chia sẻ giữa các luồng và dùng để cấp phát các instance của lớp và array. Heap được tạo khi JVM khởi động; việc thu hồi bộ nhớ của đối tượng không còn được tham chiếu có thể do garbage collector thực hiện.

Do heap được chia sẻ, nhiều luồng có thể giữ tham chiếu đến cùng một đối tượng. Quy tắc truy cập đồng thời và visibility của thay đổi được xác định bởi ngữ nghĩa Java và JMM; việc đối tượng nằm trên heap tự nó không bảo đảm truy cập an toàn giữa các luồng.

Heap trong đặc tả không bắt buộc có một sơ đồ thế hệ duy nhất. Một collector có thể dùng young/old generations, một collector khác có thể dùng region, còn cách chia vùng và thuật toán cụ thể là chi tiết triển khai. Khi đọc GC log, cần biết collector và phiên bản JVM đang dùng trước khi diễn giải tên vùng hoặc sự kiện.

### 4.2. Method area

Method area là vùng logic được chia sẻ, lưu cấu trúc theo lớp như runtime constant pool, dữ liệu trường và phương thức, cùng mã cho phương thức và constructor. JVMS mô tả method area là một phần logic của heap, nhưng không buộc cách triển khai phải dùng cùng cơ chế cấp phát, thu gom hay nén như vùng chứa object.

Điểm quan trọng là **method area là khái niệm của đặc tả**, không phải tên một vùng vật lý mà mọi JVM đều phải có. Một triển khai có thể đặt metadata lớp trong native memory; triển khai khác có thể chọn cấu trúc khác mà vẫn tuân thủ ngữ nghĩa của JVMS.

### 4.3. Runtime constant pool

Mỗi class hoặc interface có runtime constant pool tương ứng. Pool này được tạo từ constant pool trong class file khi lớp hoặc interface được tạo bởi JVM. Nó chứa các hằng literal, thông tin kiểu và các tham chiếu biểu tượng đến lớp, trường, phương thức hoặc call site.

Các tham chiếu biểu tượng có thể được phân giải thành tham chiếu trực tiếp hơn trong quá trình linking hoặc khi cần dùng, tùy cơ chế mà đặc tả cho phép. Runtime constant pool hỗ trợ dynamic linking: bytecode có thể tham chiếu đến thành viên bằng chỉ mục trong pool thay vì phải chứa địa chỉ bộ nhớ vật lý cố định.

Không nên đánh đồng runtime constant pool với mọi vùng cache nội bộ mà JVM dùng để tăng tốc truy cập. Ví dụ, một triển khai có thể có cache đã phân giải hoặc cấu trúc phụ trợ riêng; các cấu trúc đó là chi tiết triển khai.

## 5. Ánh xạ sang một triển khai thực tế: ví dụ HotSpot

HotSpot là một triển khai JVM phổ biến. Bảng dưới đây đưa ra ánh xạ khái quát thường gặp để giúp đọc công cụ chẩn đoán. Đây là ví dụ triển khai, không phải yêu cầu của JVMS; tên gọi, bố trí và chi tiết có thể thay đổi theo phiên bản, kiến trúc, flags và cấu hình.

| Thành phần logic trong JVMS | Ví dụ hiện thực trong HotSpot | Điều cần nhớ |
|---|---|---|
| Heap | Java heap chứa object và array; thường có các vùng/region do collector quản lý. | Đây là vùng mà heap dump và GC log tập trung quan sát. |
| Method area | Phần lớn class metadata nằm trong Metaspace, được quản lý bằng native memory. | Metaspace là thuật ngữ HotSpot; không phải tên chuẩn trong JVMS. |
| Runtime constant pool | Metadata constant pool và các cấu trúc liên quan được quản lý cùng class metadata; một số dữ liệu tham chiếu đã phân giải có thể nằm trong object phụ trợ trên heap. | Không giả định toàn bộ pool vật lý nằm trong một mảng Java duy nhất. |
| JVM stack / frame | Stack của luồng platform cùng các frame interpreter, compiled và native theo quy ước nội bộ. | Layout frame phụ thuộc kiến trúc và trạng thái biên dịch. |
| PC register | Trạng thái thực thi được duy trì trong runtime/CPU theo cách triển khai. | Không nhất thiết là một ô nhớ có thể xem trực tiếp như biến Java. |
| Native method stack | Native stack gắn với luồng hệ điều hành trong trường hợp platform thread. | Stack native còn chứa frame và dữ liệu phục vụ mã native. |
| Mã phương thức đã JIT | Code cache chứa mã máy được biên dịch và một số metadata liên quan. | Code cache không phải Java heap và không phải method area theo nghĩa vật lý. |
| Đối tượng đại diện lớp | Đối tượng `java.lang.Class` (*class mirror*) nằm trên Java heap. | Đối tượng mirror và metadata lớp trong Metaspace là hai khái niệm khác nhau. |

### 5.1. Heap và Metaspace không phải hai tên cho cùng một vùng

Trong HotSpot, Java heap chứa các object và array của ứng dụng. Metaspace lưu nhiều cấu trúc metadata phục vụ định nghĩa và thực thi lớp, thường nằm trong native memory. Do đó, một ứng dụng có thể có heap còn dư nhưng vẫn gặp áp lực Metaspace, hoặc tiến trình có RSS cao do native memory dù heap đã ổn định.

Metaspace thay thế PermGen trong HotSpot từ Java 8. PermGen là chi tiết lịch sử của các bản HotSpot cũ, không phải vùng được JVMS bắt buộc. Khi đọc bài viết hoặc log cũ, cần kiểm tra phiên bản JDK trước khi áp dụng khái niệm hoặc flag.

Một class mirror là đối tượng `java.lang.Class` đại diện cho lớp trong Java và nằm trên heap. HotSpot lưu class metadata trong Metaspace và có các liên kết giữa metadata với mirror; một số dữ liệu như giá trị static field được tổ chức qua mirror theo cách triển khai. Vì thế, không nên kết luận rằng mọi dữ liệu liên quan đến lớp đều nằm trong Metaspace hoặc mọi thứ liên quan đến lớp đều nằm trên heap.

### 5.2. Code cache và mã đã biên dịch

JIT compiler tạo mã máy cho các phương thức hoặc đoạn mã được chọn để tối ưu. Trong HotSpot, mã máy đã biên dịch được quản lý trong code cache, một vùng bộ nhớ native riêng. Nó không phải object Java trên heap và cũng không phải bytecode nguyên bản trong file class.

Một phương thức có thể có nhiều phiên bản mã theo các mức biên dịch hoặc bị biên dịch lại khi thông tin profile thay đổi. Khi một giả định tối ưu không còn đúng, JVM có thể deoptimize và quay lại thực thi ở mức phù hợp, đồng thời tái dựng trạng thái logic cần thiết.

## 6. Vì sao ánh xạ logic không phải lúc nào cũng một-một?

JIT và các tối ưu hóa runtime có thể thay đổi cách dữ liệu được lưu vật lý mà không làm thay đổi hành vi Java quan sát được.

### 6.1. Inlining và frame logic

Inlining là việc JIT chèn thân một phương thức được gọi vào mã của phương thức gọi. Khi đó, một lời gọi logic trong Java có thể không còn tương ứng với một frame máy riêng. Stack trace vẫn cần thể hiện đường gọi logic phù hợp; runtime có thể dùng metadata để tái dựng thông tin frame khi cần, ví dụ trong deoptimization hoặc khi lấy stack trace.

Vì vậy, số frame nhìn thấy trong stack trace không phải lúc nào cũng bằng số frame vật lý đang tồn tại trong native stack. Stack trace mô tả góc nhìn logic của chương trình, có thể đã được điều chỉnh theo thông tin debug và trạng thái tối ưu hóa.

### 6.2. Escape analysis và scalar replacement

JIT có thể phân tích một object có thoát khỏi phạm vi sử dụng cục bộ hay không. Nếu object không thoát và các điều kiện tối ưu phù hợp, JVM có thể loại bỏ việc cấp phát object hoặc thay object bằng các giá trị trường riêng lẻ (*scalar replacement*).

Điều này không có nghĩa JVMS bảo đảm object được cấp phát trên stack. JVMS mô tả ngữ nghĩa cấp phát và hành vi của object; việc loại bỏ allocation là tối ưu hóa của JVM. Không nên dựa vào giả định “object nhỏ sẽ nằm trên stack” để giải thích bộ nhớ hoặc viết mã phụ thuộc vào layout vật lý.

### 6.3. TLAB và cấp phát heap

Trong HotSpot, nhiều lần cấp phát object có thể dùng *Thread-Local Allocation Buffer* (TLAB): mỗi luồng có một vùng cấp phát nhỏ trong Java heap để cấp phát nhanh mà ít tranh chấp. TLAB không phải một runtime data area riêng trong JVMS; nó là kỹ thuật triển khai heap allocation.

Khi TLAB hết chỗ hoặc object không phù hợp với cơ chế này, JVM có thể dùng đường cấp phát khác. Do đó, số lần gọi `new` trong mã nguồn không nhất thiết tương ứng một lần gọi bộ cấp phát dùng chung hoặc một thao tác hệ điều hành.

### 6.4. Stack logic và native stack

Frame theo JVMS là đơn vị logic của lần gọi phương thức. Trong HotSpot, stack của platform thread có thể chứa frame interpreter, frame mã đã biên dịch, frame native và các vùng hỗ trợ chuyển tiếp. Cấu trúc và kích thước của frame thay đổi theo kiến trúc CPU, compiler, mức tối ưu và phiên bản JVM.

Với virtual thread, cách lưu và thực thi stack còn phụ thuộc cơ chế của runtime. Trong HotSpot hiện đại, stack của virtual thread được quản lý theo các stack chunk và có thể được lưu trong heap khi virtual thread bị unmount khỏi carrier thread. Đây là chi tiết triển khai thay đổi theo phiên bản; không nên suy ra từ mô hình JVM stack trong JVMS rằng mỗi virtual thread phải chiếm một native OS stack cố định trong suốt vòng đời.

## 7. Đọc các công cụ chẩn đoán theo đúng lớp mô hình

Mỗi công cụ quan sát một phần trạng thái runtime. Hãy xác định dữ liệu thuộc lớp logic nào và giới hạn vật lý nào trước khi đưa ra kết luận.

| Công cụ/dữ liệu | Quan sát tốt nhất | Không nên suy ra |
|---|---|---|
| `javap -c -v` | Bytecode, method descriptor, constant pool và metadata class file. | Layout object hoặc địa chỉ native memory khi chương trình chạy. |
| Thread dump | Stack trace logic, trạng thái luồng, monitor và một số thông tin khóa. | Mọi frame logic đều là một frame vật lý riêng hoặc mọi biến nguồn đều có giá trị hiển thị. |
| Heap dump | Object/array trong heap tại thời điểm chụp và đồ thị tham chiếu. | Toàn bộ native memory, code cache hoặc lịch sử cấp phát. |
| GC log | Sự kiện GC, pause, heap occupancy và thông tin collector theo cấu hình log. | Toàn bộ nguyên nhân bộ nhớ tiến trình tăng hoặc mọi chi tiết method area. |
| JFR | Sự kiện runtime theo thời gian và stack trace gắn với các sự kiện được thu thập. | Nhật ký đầy đủ mọi lệnh bytecode hoặc mọi lần cấp phát nếu sự kiện không được ghi. |
| Native Memory Tracking | Một số nhóm native memory mà HotSpot theo dõi khi NMT được bật. | Toàn bộ mọi allocation native của thư viện bên thứ ba hoặc mọi byte RSS đều được phân loại chính xác. |

### 7.1. Kiểm tra heap và object graph

Có thể yêu cầu HotSpot tạo heap dump bằng:

```bash
jcmd <pid> GC.heap_dump heap.hprof
```

Mở file bằng một công cụ như Eclipse Memory Analyzer (MAT). Xem histogram, dominator tree, retained size và đường tham chiếu từ GC root. Heap dump trả lời câu hỏi “object nào đang được giữ sống trong heap tại thời điểm chụp?”. Nó không trả lời đầy đủ “native memory của tiến trình đang nằm ở đâu?” hoặc “method nào đã tạo object này trong quá khứ?”.

### 7.2. Kiểm tra thread và stack

Lấy thread dump bằng:

```bash
jcmd <pid> Thread.print
```

Stack trace hiển thị đường gọi logic và vị trí luồng đang thực thi hoặc chờ tại thời điểm chụp. Đối chiếu nhiều dump có thể cho thấy một luồng tiếp tục tiến triển, chờ lâu hay mắc trong cùng một đường gọi. Nếu JIT inline phương thức, biểu diễn stack trace có thể bao gồm các frame logic được runtime tái dựng.

### 7.3. Kiểm tra native memory trong HotSpot

Nếu ứng dụng được khởi động với Native Memory Tracking, có thể xem tổng hợp bằng:

```bash
java -XX:NativeMemoryTracking=summary -jar app.jar
jcmd <pid> VM.native_memory summary
```

NMT cần được bật khi khởi động JVM; không thể bật hồi tố đầy đủ cho tiến trình đã chạy. Chế độ `detail` cung cấp thêm thông tin nhưng có thể tăng chi phí theo dõi. NMT phân loại các nhóm native memory mà HotSpot quản lý; nó không phải bộ đo RSS phổ quát và không nhất thiết bao phủ mọi thư viện native bên ngoài JVM.

### 7.4. Kết hợp GC log và JFR

Trên HotSpot, unified logging có thể bật GC log theo dạng:

```bash
java -Xlog:gc*:file=gc.log:time,uptime,level,tags -jar app.jar
```

JFR có thể ghi một profile trong khoảng thời gian giới hạn:

```bash
jcmd <pid> JFR.start name=runtime-check settings=profile duration=60s filename=runtime-check.jfr
```

GC log cho biết hoạt động collector và thay đổi heap qua các sự kiện. JFR bổ sung góc nhìn theo thời gian về execution samples, allocation, lock contention và stack trace. Khi heap ổn định nhưng RSS tăng, hãy xem xét Metaspace, code cache, thread stack, direct buffer và native allocation; GC log một mình không đủ để kết luận.

Các tùy chọn trên là ví dụ cho HotSpot và có thể phụ thuộc phiên bản JDK. Hãy kiểm tra `jcmd <pid> help` và tài liệu đúng bản dựng trước khi dùng trong môi trường vận hành.

## 8. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu chính xác |
|---|---|
| Method area luôn là một vùng vật lý có tên `Metaspace`. | Method area là mô hình logic của JVMS; Metaspace là cách HotSpot lưu phần lớn class metadata trong native memory. |
| JVMS yêu cầu object phải nằm tại một địa chỉ cố định trên Java heap. | JVMS quy định ngữ nghĩa object và heap; JVM có thể di chuyển object khi GC và cập nhật tham chiếu theo cách triển khai. |
| Mọi object nhỏ đều được cấp phát trên stack. | JVMS không quy định stack allocation như một bảo đảm. JIT có thể loại bỏ allocation hoặc scalar-replace object khi phù hợp. |
| Mỗi stack frame logic luôn có một frame native tương ứng. | Inlining và các mức thực thi khác nhau làm quan hệ giữa frame logic và frame vật lý không phải một-một. |
| Heap là toàn bộ bộ nhớ của tiến trình Java. | Tiến trình còn dùng Metaspace, code cache, native stack, direct buffer và các vùng native khác. |
| Runtime constant pool là một object Java duy nhất. | Đó là cấu trúc logic theo từng class/interface; triển khai có thể dùng metadata và cấu trúc phụ trợ khác nhau. |
| Mỗi Java thread luôn chiếm một native stack cố định trong suốt vòng đời. | Điều này thường đúng với platform thread theo cách triển khai phổ biến; virtual thread có cơ chế lưu stack khác và phụ thuộc runtime. |
| Thread dump, heap dump và GC log có thể thay thế cho nhau. | Mỗi loại dữ liệu trả lời câu hỏi khác nhau: luồng, object graph hoặc hoạt động collector. |

## 9. Bài thực hành: từ mô hình JVMS đến quan sát HotSpot

Mục tiêu của bài thực hành là tạo một bảng đối chiếu giữa khái niệm trong đặc tả và dữ liệu thực tế. Dùng một ứng dụng Java nhỏ có một số phương thức gọi lồng nhau, tạo object, giữ tham chiếu trong collection và chạy một tác vụ nền.

### Bước 1: Quan sát class file và bytecode

```bash
javac RuntimeLayoutDemo.java
javap -c -v RuntimeLayoutDemo
```

Ghi lại các method descriptor, `max_locals`, `max_stack`, lệnh gọi phương thức, lệnh return và constant pool entry liên quan. Chỉ ra đâu là thông tin class file và đâu là cấu trúc runtime được JVM tạo khi lớp được nạp.

### Bước 2: Quan sát stack logic

Chạy ứng dụng, tạo một chuỗi lời gọi lồng nhau có thời gian chờ đủ dài, rồi lấy thread dump:

```bash
jcmd <pid> Thread.print
```

Đối chiếu các frame trong stack trace với đường gọi trong mã nguồn. Ghi chú rằng thread dump cho biểu diễn logic tại thời điểm chụp; nó không cung cấp địa chỉ hay kích thước vật lý của từng frame.

### Bước 3: Quan sát heap

Giữ một nhóm object trong collection, tạo thêm object ngắn hạn và lấy heap dump:

```bash
jcmd <pid> GC.heap_dump runtime-layout.hprof
```

Mở dump, tìm collection đang giữ object và xem đường tham chiếu từ GC root. Phân biệt shallow size với retained size. Không suy luận rằng object được giữ trong collection sẽ tồn tại ở một địa chỉ cố định; GC có thể di chuyển object.

### Bước 4: Quan sát vùng native của HotSpot

Khởi động ứng dụng với NMT:

```bash
java -XX:NativeMemoryTracking=summary RuntimeLayoutDemo
```

Trong một phiên chạy phù hợp, dùng `jcmd <pid> VM.native_memory summary` để xem các nhóm native memory. So sánh tổng quan với heap usage; lưu ý NMT có overhead và phạm vi theo dõi của nó.

### Bước 5: Ghi sự kiện runtime

Ghi JFR và bật GC logging trong lần chạy khác để tránh thay đổi quá nhiều điều kiện trong cùng một phép đo. Liên hệ thời gian cấp phát, GC và execution sample với hành vi của ứng dụng.

### Bảng kết quả cần hoàn thành

| Khái niệm JVMS | Dữ liệu quan sát được | Cách HotSpot hiện thực (nếu xác định được) | Giới hạn kết luận |
|---|---|---|---|
| JVM stack/frame | Thread dump, stack trace | Native stack/frame layout theo trạng thái interpreter/JIT | Không suy ra kích thước chính xác của từng frame từ stack trace. |
| Heap | Heap dump, GC log | Java heap, collector và các vùng/region | Heap dump không bao gồm toàn bộ native memory. |
| Method area | Class metadata, NMT, class loader stats | Phần lớn metadata trong Metaspace | Không có một vùng JVMS vật lý mang tên method area. |
| Runtime constant pool | `javap -v`, metadata lớp | Metadata constant pool và cấu trúc phụ trợ | Không đồng nhất với cache nội bộ hoặc object phụ trợ. |
| Native method stack | Thread dump và native memory | Native stack của platform thread, tùy nền tảng | Chi tiết phụ thuộc OS, JVM và loại thread. |

## 10. Quy trình suy luận khi số liệu không khớp trực giác

Khi thấy một chỉ số không giống điều mong đợi từ mô hình logic, hãy kiểm tra theo trình tự:

1. **Xác định đang nói về khái niệm nào.** Đó là heap, method area, JVM stack, native stack, code cache hay RSS của tiến trình?
2. **Xác định nguồn số liệu.** Heap dump, GC log, thread dump, JFR, NMT hay công cụ hệ điều hành đang đo gì và ở thời điểm nào?
3. **Gắn với JVM cụ thể.** Ghi nhà cung cấp, phiên bản JDK, collector, loại thread, kiến trúc và các flags liên quan.
4. **Tách yêu cầu đặc tả khỏi chi tiết triển khai.** Hành vi nào được JVMS/JMM bảo đảm; hành vi nào chỉ là cách HotSpot hiện thực?
5. **Đưa ra giả thuyết có thể kiểm tra.** Ví dụ RSS tăng nhưng heap ổn định có thể liên quan đến Metaspace, code cache, thread stack, direct buffer hoặc native library.
6. **Thu thập nguồn dữ liệu bổ sung.** Dùng NMT, thread dump, heap dump hoặc JFR theo giả thuyết; không dùng một chỉ số thay thế cho tất cả.
7. **Ghi rõ giới hạn.** Nêu phần nào đã được quan sát, phần nào là suy luận và phần nào chưa đủ bằng chứng.

Ví dụ: heap usage sau GC ổn định nhưng RSS của tiến trình tăng. Kết luận “GC không thu gom được object” chưa có cơ sở, vì RSS bao gồm nhiều loại bộ nhớ ngoài heap. Hãy kiểm tra NMT nếu đã bật, số lượng thread và stack, Metaspace, code cache, direct buffer cùng các thư viện native. Chỉ khi có bằng chứng về object graph giữ object sống mới nên kết luận vấn đề nằm ở heap retention.

## 11. Tự kiểm tra

**Tình huống 1:** JVMS mô tả method area là vùng chia sẻ. Điều đó có bắt buộc mọi JVM phải tạo một vùng bộ nhớ vật lý tên `MethodArea` không?

**Gợi ý:** Không. Đây là vùng logic trong đặc tả; cách lưu class metadata và dữ liệu liên quan là chi tiết triển khai.

**Tình huống 2:** Thread dump hiển thị một chuỗi frame Java. Bạn có thể kết luận mỗi frame chiếm một khối native stack riêng có kích thước cố định không?

**Gợi ý:** Không. Stack trace biểu diễn đường gọi logic; interpreter, JIT, inlining và kiến trúc nền tảng ảnh hưởng layout vật lý.

**Tình huống 3:** Heap sau GC không tăng nhưng RSS tăng. Có thể kết luận heap leak không?

**Gợi ý:** Chưa. Cần xem Metaspace, code cache, native stack, direct buffer và native allocation; RSS không đồng nhất với heap usage.

**Tình huống 4:** Một object cục bộ không xuất hiện như một object riêng trong heap dump. Điều đó có chứng minh mã nguồn không tạo object không?

**Gợi ý:** Không nhất thiết. JIT có thể loại bỏ allocation hoặc scalar-replace object nếu không làm thay đổi hành vi có thể quan sát. Cần xét trạng thái biên dịch và cách thu thập dữ liệu.

**Tình huống 5:** Bạn cần tìm nguyên nhân một đối tượng vẫn còn sống sau khi tác vụ kết thúc. Nên bắt đầu từ công cụ nào?

**Gợi ý:** Heap dump để xem đường tham chiếu và GC root; có thể kết hợp JFR hoặc profiler allocation để hiểu object được tạo trong luồng thực thi nào.

## Kết luận

JVMS mô tả các runtime data areas như một mô hình logic để xác định hành vi của JVM. JVM triển khai có quyền chọn cách bố trí vật lý, cấp phát, quản lý và tối ưu dữ liệu miễn là giữ đúng ngữ nghĩa được đặc tả. Trong HotSpot, heap, Metaspace, code cache và native thread stack là những ví dụ hiện thực thường gặp, nhưng không phải bản đồ bắt buộc của mọi JVM. Khi đọc dump và log, hãy luôn phân biệt điều đặc tả bảo đảm với điều công cụ đang quan sát; sự phân biệt đó giúp tránh suy luận sai về bộ nhớ và đưa ra chẩn đoán runtime có cơ sở.
