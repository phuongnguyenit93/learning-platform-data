# Thành phần dùng chung và thành phần gắn với từng luồng

## Mục tiêu bài học

Sau bài này, bạn có thể:

- Phân biệt vùng dữ liệu dùng chung trong một JVM với vùng dữ liệu riêng của từng thread.
- Giải thích vai trò của heap, method area, runtime constant pool, code cache, JVM stack, PC register và native method stack.
- Mô tả cách nhiều thread cùng truy cập một object trên heap trong khi mỗi thread vẫn có stack và luồng thực thi riêng.
- Nhận biết các cấu trúc thường gặp của HotSpot như Metaspace, TLAB và JIT code cache, đồng thời phân biệt chúng với mô hình được đặc tả bởi JVM.
- Hiểu quan hệ giữa dữ liệu dùng chung, `ThreadLocal`, đồng bộ hóa và Java Memory Model.
- Dùng thread dump, heap dump và Java Flight Recorder để tìm dấu hiệu nghẽn, tranh chấp và sử dụng tài nguyên theo thread.

## 1. Vì sao JVM vừa có thành phần dùng chung vừa có thành phần riêng theo thread?

Một tiến trình Java thường có nhiều thread cùng thực hiện công việc. Chúng có thể xử lý các request khác nhau, chạy tác vụ nền, thực hiện GC hoặc biên dịch method bằng JIT. Để những thread này cùng sử dụng một chương trình, JVM cần những vùng dữ liệu chung; để mỗi thread có thể thực thi độc lập, JVM cũng cần trạng thái riêng cho từng thread.

Hãy hình dung một web server có nhiều request đồng thời. Các thread xử lý request thường cùng sử dụng những class đã được nạp, cùng đọc cấu hình, cùng truy cập cache và có thể cùng cập nhật một object nghiệp vụ. Những object đó thường nằm trên heap dùng chung. Trong khi đó, mỗi thread có luồng lời gọi method, biến cục bộ, operand stack và vị trí thực thi riêng. Khi một thread gọi method, frame mới được tạo trên stack của chính thread đó; frame của thread khác không bị trộn vào.

Điểm quan trọng là **stack riêng không đồng nghĩa với object riêng**. Một biến cục bộ có thể chứa tham chiếu đến object dùng chung trên heap. Hai thread có hai biến cục bộ khác nhau nhưng cả hai tham chiếu cùng một object. Nếu object có trạng thái mutable và hai thread cùng thay đổi mà không phối hợp, race condition có thể xảy ra.

Các vùng runtime được mô tả trong Java Virtual Machine Specification (JVMS) thường được chia thành hai nhóm:

- **Chia sẻ giữa các thread trong một JVM:** heap và method area. Runtime constant pool là cấu trúc gắn với từng class hoặc interface nhưng thuộc method area, nên cũng nằm trong nhóm dữ liệu runtime dùng chung.
- **Gắn với từng thread:** PC register, JVM stack và native method stack.

Đây là mô hình logic của JVM. Một implementation cụ thể như HotSpot có thể chia nhỏ, đặt hoặc quản lý các cấu trúc vật lý theo cách riêng. Vì vậy, không nên đồng nhất tên vùng trong JVMS với một vùng bộ nhớ vật lý duy nhất trong mọi JVM.

## 2. Bức tranh tổng thể

Sơ đồ sau minh họa các thành phần thường gặp trong một JVM. Các vùng nằm trong khung JVM được nhiều thread sử dụng theo cách khác nhau; mỗi cột thread có trạng thái thực thi riêng.

```mermaid
flowchart TB
    subgraph JVM[Mot JVM instance]
        subgraph SHARED[Thanh phan dung chung]
            H[Heap - objects va arrays]
            M[Method area - class metadata]
            R[Runtime constant pools]
            C[JIT code cache]
            G[GC va runtime services]
        end
        subgraph THREADS[Trang thai theo tung thread]
            T1[Thread A]
            T2[Thread B]
            T3[Thread C]
            T1 --> P1[PC register]
            T1 --> S1[JVM stack va frames]
            T1 --> N1[Native method stack]
            T2 --> P2[PC register]
            T2 --> S2[JVM stack va frames]
            T2 --> N2[Native method stack]
            T3 --> P3[PC register]
            T3 --> S3[JVM stack va frames]
            T3 --> N3[Native method stack]
        end
        T1 -. tham chieu .-> H
        T2 -. tham chieu .-> H
        T3 -. tham chieu .-> H
        T1 -. su dung class .-> M
        T2 -. su dung class .-> R
        T3 -. chay code .-> C
        G -. quan ly .-> H
    end
```

Sơ đồ là mô hình khái niệm. Ví dụ, runtime constant pool không phải một bảng duy nhất tách rời method area: mỗi class hoặc interface có runtime constant pool của riêng nó. Tương tự, code cache là cấu trúc triển khai thường thấy trong HotSpot, không phải một vùng dữ liệu runtime được JVMS định nghĩa như heap hay JVM stack.

## 3. Các thành phần dùng chung trong JVM

### 3.1. Heap: nơi chứa object và array

Heap là vùng runtime được chia sẻ giữa các thread. Các object và array được cấp phát trong heap; một thread có thể tạo object rồi chuyển tham chiếu cho thread khác, hoặc nhiều thread có thể cùng truy cập object thông qua một cấu trúc dùng chung.

Ví dụ:

```java
final class SharedState {
    int requestCount;
}

public class Example {
    private static final SharedState STATE = new SharedState();

    static void handleRequest() {
        // Nhiều thread có thể cùng truy cập STATE.
        STATE.requestCount++;
    }
}
```

`STATE` là một tham chiếu được chia sẻ. Object `SharedState` mà nó trỏ đến được lưu trên heap. Nếu nhiều thread cùng gọi `handleRequest()`, phép tăng `requestCount++` có thể mất cập nhật vì đây là thao tác đọc, cộng và ghi, không phải một thao tác nguyên tử. Việc object nằm trên heap dùng chung không tự động làm cho thao tác trên object an toàn giữa các thread.

Heap không nhất thiết là một dải địa chỉ liên tục. Garbage collector có thể tổ chức heap thành các vùng hoặc thế hệ, di chuyển object, thu hồi vùng nhớ và điều chỉnh cách cấp phát. Các chi tiết như young generation, old generation, region hoặc humongous object phụ thuộc collector và implementation.

Trong HotSpot, nhiều collector chia heap thành các vùng quản lý khác nhau. Tuy vậy, ở góc nhìn của ứng dụng, các object vẫn thuộc heap dùng chung của JVM. GC có thể phải phối hợp với nhiều thread ứng dụng để xác định object còn sống và thu hồi vùng không còn được sử dụng. Một số pha GC dừng các thread ứng dụng tại safepoint; một số pha khác có thể chạy đồng thời với ứng dụng. Không nên suy ra rằng mọi hoạt động GC đều dừng toàn bộ thread trong cùng một khoảng thời gian.

### 3.2. Method area và metadata của class

Method area là vùng logic dùng chung, chứa cấu trúc theo lớp như thông tin về class, method, field, runtime constant pool và mã của method theo mô hình JVM. Nó lưu metadata cần thiết để JVM hiểu kiểu, quan hệ kế thừa, chữ ký method và các thuộc tính của lớp.

Method area là khái niệm của JVMS; specification không bắt buộc mọi JVM phải hiện thực nó thành một vùng vật lý cụ thể. Trong HotSpot hiện đại, phần lớn metadata của class được quản lý trong **Metaspace**, vùng native memory nằm ngoài Java heap. Vì vậy:

- Không nên gọi Metaspace là một phần của Java heap.
- Không nên cho rằng mọi dữ liệu liên quan đến class đều nằm trong Metaspace. Ví dụ, object `java.lang.Class` đại diện cho lớp là một object trên heap; một số dữ liệu liên quan có thể được quản lý ở các vùng khác.
- Không nên xem method area và Metaspace là hai tên đồng nghĩa tuyệt đối. Method area là khái niệm đặc tả; Metaspace là cách HotSpot hiện thực phần lớn class metadata.

Metadata của lớp được chia sẻ để nhiều thread có thể sử dụng cùng định nghĩa class. Khi một class đã được nạp và liên kết, các thread có thể gọi method của class đó. Việc nạp class còn gắn với class loader. Hai class có cùng tên nhị phân nhưng được định nghĩa bởi hai class loader khác nhau có thể là hai kiểu khác nhau trong JVM.

Class metadata có thể được thu hồi khi class được unload. Khả năng unload thường phụ thuộc việc class loader định nghĩa class có thể được thu gom hay không và implementation có điều kiện unload phù hợp. Một ứng dụng giữ class loader lâu dài, chẳng hạn qua tham chiếu tĩnh hoặc thread sống lâu, có thể giữ lại metadata của nhiều class và góp phần gây áp lực Metaspace.

### 3.3. Runtime constant pool

Mỗi class hoặc interface có runtime constant pool riêng, được tạo từ constant pool trong class file khi lớp được nạp. Nó chứa literal và các symbolic reference phục vụ runtime, chẳng hạn tham chiếu đến class, field và method. Trong quá trình linking và thực thi, một số symbolic reference được phân giải thành tham chiếu trực tiếp hoặc dạng nội bộ phù hợp với JVM.

Runtime constant pool thuộc method area trong mô hình JVMS, vì vậy đây không phải stack riêng của từng thread. Nhiều thread có thể cùng sử dụng lớp và các hằng số runtime của lớp đó. Tuy nhiên, trạng thái thực thi của từng lời gọi method vẫn nằm trong frame riêng trên stack của thread gọi.

Không nên nhầm ba khái niệm:

| Khái niệm | Vai trò |
|---|---|
| Constant pool trong class file | Bảng entry nhị phân được lưu trong file `.class` |
| Runtime constant pool | Cấu trúc runtime tương ứng với từng class hoặc interface sau khi nạp |
| String pool / interned strings | Cơ chế dùng chung các chuỗi đã intern; trong HotSpot hiện đại, các đối tượng String liên quan nằm trên heap |

Chúng có liên hệ nhưng không phải cùng một cấu trúc. Ví dụ, một chuỗi literal có thể được biểu diễn qua constant pool và được runtime xử lý theo cơ chế string interning; điều đó không có nghĩa toàn bộ constant pool chính là String pool.

### 3.4. JIT code cache

JIT compiler có thể biên dịch bytecode của method nóng thành mã máy để giảm chi phí diễn giải. Trong HotSpot, mã máy đã biên dịch thường được lưu trong **code cache**, một vùng native memory dùng chung cho mã được sinh ra trong JVM.

Nhiều thread ứng dụng có thể gọi cùng một method đã được JIT biên dịch. Chúng cùng sử dụng mã máy trong code cache, nhưng mỗi lần gọi vẫn có stack frame và trạng thái thực thi riêng. Code cache không phải nơi lưu object Java và cũng không phải heap.

Khi code cache thiếu chỗ hoặc bị phân mảnh theo cách ảnh hưởng đến hoạt động của runtime, JIT có thể gặp khó khăn khi lưu mã mới. HotSpot có thể phát ra cảnh báo liên quan đến code cache đầy; mức độ ảnh hưởng phụ thuộc phiên bản JVM và cấu hình. Khi điều tra, hãy xem log compilation, JFR và các cờ quản lý code cache thay vì mặc định quy mọi vấn đề hiệu năng về heap.

JIT compiler cũng có các thread nội bộ để biên dịch. Đây là thread do JVM quản lý, khác với thread ứng dụng gọi method. Việc một thread JIT biên dịch method không làm cho stack của thread ứng dụng trở thành vùng dùng chung.

### 3.5. GC và các dịch vụ runtime dùng chung

Garbage collector quản lý heap của JVM. Nó theo dõi object còn được tham chiếu, xác định vùng có thể thu hồi và thực hiện các bước cần thiết theo thuật toán của collector. Các thread GC là thread nội bộ của JVM; chúng làm việc trên heap dùng chung và phối hợp với thread ứng dụng theo cơ chế của collector.

Một số dịch vụ runtime khác cũng phục vụ toàn JVM, chẳng hạn hệ thống quản lý class, liên kết symbolic reference, bộ quản lý mã JIT, cấu trúc theo dõi monitor và hệ thống quản lý native resource. Cách tổ chức cụ thể thay đổi theo JVM. Điều cần nhớ là chúng phục vụ trạng thái hoặc tài nguyên chung; không phải mỗi thread ứng dụng sở hữu một bản heap hay một bản method area độc lập.

### 3.6. Object monitor và các cơ chế khóa

Object trên heap có thể được nhiều thread truy cập. Khi dùng `synchronized`, thread cần giành quyền vào monitor gắn với object hoặc class tương ứng. Monitor điều phối quyền truy cập đồng thời; nó không biến object thành dữ liệu riêng của thread đang giữ khóa.

Nếu thread A giữ monitor của một object, thread B muốn vào vùng `synchronized` dùng cùng monitor phải chờ cho đến khi có thể lấy khóa. Thread đang giữ khóa có trạng thái thực thi riêng, còn object và monitor là tài nguyên phối hợp giữa các thread. Các chi tiết như object header, thin lock, inflated monitor hoặc cách lưu trạng thái khóa là chi tiết implementation, không phải bố cục bắt buộc của JVMS.

`java.util.concurrent.locks.ReentrantLock`, semaphore, queue và các primitive đồng bộ khác cung cấp cơ chế phối hợp ở mức thư viện. Những object này thường được chia sẻ qua tham chiếu; trạng thái khóa và hàng đợi của chúng được thư viện cùng runtime quản lý.

## 4. Các thành phần gắn với từng thread

### 4.1. PC register

Mỗi thread JVM có một **PC register** (program counter register) riêng. Nó biểu diễn vị trí của instruction JVM mà thread đang thực thi. Khi thread đang thực thi method Java, PC xác định instruction tiếp theo theo mô hình của JVM. Khi thread đang thực thi native method, giá trị PC của JVM theo đặc tả là không xác định.

PC register cho phép nhiều thread có vị trí thực thi độc lập. Thread A có thể đang ở instruction trong `OrderService.process()`, còn thread B đang ở instruction trong `PaymentService.charge()`. Khi CPU chuyển quyền thực thi giữa các thread, runtime và hệ điều hành duy trì đủ trạng thái để mỗi thread tiếp tục đúng vị trí của nó.

PC register là một vùng logic theo thread, không phải một biến Java có thể đọc trực tiếp bằng mã ứng dụng. Thread dump thường cho biết thread đang ở method và dòng nào, nhưng không hiển thị một giá trị PC register thô như trường trong object Java.

### 4.2. JVM stack

Mỗi thread có JVM stack riêng. Stack chứa các frame tương ứng với những method invocation đang hoạt động của thread đó. Khi thread gọi method, JVM tạo frame; khi method kết thúc bình thường hoặc ném exception làm thoát method, frame được loại khỏi stack.

Một frame thường có các thành phần:

- **Local variables:** vùng chứa tham số và biến cục bộ được method sử dụng. Với instance method, một vị trí được dùng cho `this`.
- **Operand stack:** vùng stack trung gian mà bytecode dùng để lấy toán hạng, thực hiện phép toán và đặt kết quả.
- **Thông tin liên kết và trả về:** dữ liệu nội bộ phục vụ việc liên kết động, kết thúc lời gọi và chuyển kết quả về caller theo mô hình JVM.

Ví dụ:

```java
static int calculate(int price, int quantity) {
    int subtotal = price * quantity;
    return subtotal;
}

static void processOrder() {
    int total = calculate(120, 3);
    System.out.println(total);
}
```

Khi `processOrder()` gọi `calculate()`, stack của thread có frame cho `processOrder()` và frame mới cho `calculate()`. Tham số `price`, `quantity` và biến `subtotal` thuộc frame của `calculate()`. Khi method này trả về, frame của nó kết thúc và giá trị trả về được caller nhận. Một thread khác gọi `calculate()` có frame độc lập trên stack của chính nó.

Biến cục bộ kiểu primitive chứa giá trị trong frame. Biến cục bộ kiểu reference chứa tham chiếu; object được tham chiếu thường nằm trên heap. Vì vậy, việc một biến reference nằm trong stack không có nghĩa object mà nó trỏ đến cũng nằm trên stack.

```java
final class Cart {
    int quantity;
}

static void update(Cart cart) {
    cart.quantity++;
}
```

Tham số `cart` nằm trong local variables của frame khi `update()` chạy. Object `Cart` được tham chiếu thường nằm trên heap. Nếu hai thread nhận cùng một tham chiếu `Cart`, mỗi thread có biến tham số trong frame riêng nhưng cùng thao tác trên một object.

JVM stack có thể có kích thước cố định hoặc được mở rộng, tùy implementation và cấu hình. Nếu thread cần stack sâu hơn mức cho phép, JVM có thể ném `StackOverflowError`. Nếu JVM không thể cấp phát stack mới cho thread, có thể xảy ra `OutOfMemoryError`. Đây là các lỗi khác nhau: một lỗi do vượt giới hạn độ sâu/kích thước stack, lỗi kia do không cấp phát được tài nguyên cần thiết.

### 4.3. Native method stack

Thread có thể gọi native method, chẳng hạn mã được viết bằng C/C++ thông qua JNI. JVM có thể sử dụng native method stack để hỗ trợ việc thực thi native code. JVMS cho phép implementation tổ chức native method stack theo cách riêng; một JVM có thể dùng stack native riêng hoặc không tách nó thành cấu trúc độc lập theo cách dễ quan sát.

Native stack không phải JVM stack. Khi điều tra lỗi liên quan đến JNI, thư viện native, I/O hoặc lời gọi hệ điều hành, cần xem cả stack Java và stack native nếu công cụ cung cấp. Một thread có thể có frame Java gọi xuống native code; native code có thể tiếp tục gọi ngược vào JVM hoặc Java theo quy tắc JNI.

Native code cũng có thể cấp phát bộ nhớ ngoài heap, giữ handle hoặc tạo thread native. Các tài nguyên này không nhất thiết được GC quản lý trực tiếp như object Java. Vì thế, heap còn nhiều chỗ không đồng nghĩa tiến trình không thể hết native memory hoặc cạn tài nguyên hệ điều hành.

### 4.4. TLAB: vùng cấp phát nhanh theo thread trong heap dùng chung

Trong HotSpot, **Thread-Local Allocation Buffer (TLAB)** là một vùng nhỏ dành cho từng thread để cấp phát object nhanh hơn. Mỗi TLAB là một phần của heap dùng chung. Thread thường có thể cấp phát object trong TLAB của mình mà không cần tranh chấp một điểm cấp phát chung cho mỗi object.

Điểm dễ nhầm:

- TLAB gắn với thread nhưng object được cấp phát từ TLAB vẫn là object trên heap.
- TLAB không phải JVM stack và không chứa các biến cục bộ theo nghĩa frame.
- Khi object thoát khỏi phạm vi sử dụng của thread hoặc được chia sẻ sang thread khác, nó vẫn là object heap bình thường.
- TLAB là tối ưu hóa của HotSpot; không phải một vùng bắt buộc được JVMS đặt tên trong runtime data areas.

Một số object quá lớn hoặc trường hợp không phù hợp có thể được cấp phát theo đường khác thay vì TLAB. Cách cấp phát cụ thể phụ thuộc collector, kích thước object và implementation.

### 4.5. ThreadLocal và trạng thái theo thread

`ThreadLocal<T>` cho phép mỗi thread có một giá trị riêng khi truy cập cùng một biến `ThreadLocal`. Cơ chế này hữu ích cho dữ liệu ngữ cảnh gắn với lần xử lý của thread, chẳng hạn correlation ID, định dạng hoặc đối tượng hỗ trợ một thao tác không an toàn khi dùng đồng thời.

```java
private static final ThreadLocal<String> REQUEST_ID = new ThreadLocal<>();

static void handle(String requestId) {
    REQUEST_ID.set(requestId);
    try {
        processRequest();
    } finally {
        REQUEST_ID.remove();
    }
}
```

Mỗi thread nhận giá trị riêng từ `REQUEST_ID`. Tuy nhiên, `ThreadLocal` không phải một vùng nhớ JVM mới được đặc tả ngang hàng với heap hay stack. Trong HotSpot và các JDK thông dụng, dữ liệu được quản lý qua cấu trúc gắn với object `Thread`; giá trị mà nó giữ vẫn là object trên heap.

Trong thread pool, một platform thread có thể xử lý nhiều request theo thời gian. Nếu không gọi `remove()` hoặc ghi đè giá trị đúng cách, dữ liệu của request trước có thể tồn tại khi thread được tái sử dụng, gây rò rỉ tham chiếu hoặc lẫn ngữ cảnh. Hãy đặt giá trị trong `try` và xóa trong `finally` khi vòng đời dữ liệu kết thúc.

`ThreadLocal` tạo sự tách biệt theo thread, nhưng không bảo đảm object được lưu là bất biến. Nếu một thread đặt vào `ThreadLocal` một tham chiếu đến object rồi chuyển cùng object đó cho thread khác, object vẫn có thể bị chia sẻ và cần đồng bộ hóa như bình thường.

### 4.6. Thread object, trạng thái và tài nguyên của thread

Mỗi thread Java được biểu diễn bởi object thuộc kiểu `java.lang.Thread` hoặc một lớp con. Object `Thread` là object Java trên heap và có thể được các thread khác tham chiếu để gọi `join()`, kiểm tra trạng thái hoặc thực hiện các thao tác được API cho phép.

Không nên đồng nhất object `Thread` trên heap với toàn bộ trạng thái thực thi của thread. PC, stack frame, native stack, trạng thái lập lịch và nhiều cấu trúc nội bộ do JVM hoặc hệ điều hành quản lý nằm ngoài object Java đó. Một thread có thể giữ tham chiếu đến object dùng chung; các thread khác có thể giữ tham chiếu đến chính object `Thread` ấy.

Thread còn có thể giữ tài nguyên theo vòng đời riêng như thread-local values, context class loader, trạng thái interrupt và các thông tin phục vụ đồng bộ. Một thread sống lâu có thể kéo dài vòng đời của những object hoặc class loader mà nó còn tham chiếu.

## 5. Platform thread và virtual thread

Với platform thread, một Java thread thường được ánh xạ tương đối trực tiếp với một native thread của hệ điều hành. Native thread có stack và tài nguyên hệ điều hành riêng; JVM duy trì JVM stack và PC state theo mô hình thread.

Virtual thread, được đưa vào Java 21, cho phép tạo số lượng lớn thread Java nhẹ hơn để xử lý nhiều tác vụ chờ I/O. JVM lập lịch nhiều virtual thread trên một nhóm platform thread, thường gọi là carrier thread. Khi virtual thread bị tạm dừng ở điểm có thể unmount, nó có thể nhường carrier để một virtual thread khác tiếp tục chạy. Stack và trạng thái logic vẫn thuộc virtual thread; carrier là thread nền thực hiện nó tại một thời điểm.

Vì vậy, khi làm việc với virtual thread, cần phân biệt:

- **Virtual thread:** đơn vị concurrency mà ứng dụng tạo và quản lý; có trạng thái thực thi, stack logic và ngữ cảnh riêng.
- **Carrier/platform thread:** native thread thực hiện virtual thread trong một khoảng thời gian; một carrier có thể phục vụ nhiều virtual thread theo thời gian.
- **Heap và metadata:** vẫn là vùng dùng chung của JVM. Virtual thread không nhận một heap riêng.
- **ThreadLocal:** ngữ nghĩa gắn với virtual thread khi truy cập từ virtual thread; không nên coi dữ liệu ThreadLocal của carrier là dữ liệu riêng của virtual thread.

Virtual thread thay đổi cách lập lịch và chi phí duy trì thread, nhưng không loại bỏ các vấn đề chia sẻ mutable state. Nếu nhiều virtual thread cùng cập nhật một object heap, vẫn cần áp dụng quy tắc an toàn đồng thời như với platform thread.

## 6. Khi dữ liệu dùng chung được truy cập bởi nhiều thread

Chia sẻ bộ nhớ giúp các thread trao đổi dữ liệu nhanh, nhưng cũng tạo ra rủi ro khi có nhiều thao tác đọc/ghi đồng thời. Cần phân biệt ba khái niệm:

- **Atomicity:** một thao tác có được thực hiện như một đơn vị không thể bị xen giữa hay không.
- **Visibility:** thay đổi do thread này thực hiện có được thread khác nhìn thấy đúng lúc hay không.
- **Ordering:** các thao tác có thể bị compiler hoặc CPU sắp xếp lại trong giới hạn nào.

Java Memory Model (JMM) quy định quan hệ giữa các thao tác bộ nhớ của thread. Việc cùng tham chiếu đến một object trên heap không tự tạo ra quan hệ happens-before.

### 6.1. Race condition với trạng thái mutable

```java
final class Counter {
    private int value;

    void increment() {
        value++;
    }

    int get() {
        return value;
    }
}
```

Nếu nhiều thread cùng gọi `increment()` trên một instance `Counter`, kết quả có thể nhỏ hơn tổng số lần gọi. Phép `value++` về bản chất gồm đọc giá trị, cộng một và ghi lại. Hai thread có thể cùng đọc một giá trị rồi ghi cùng kết quả, làm mất một lần tăng.

Có thể bảo vệ trạng thái bằng monitor:

```java
final class SynchronizedCounter {
    private int value;

    synchronized void increment() {
        value++;
    }

    synchronized int get() {
        return value;
    }
}
```

Hoặc dùng kiểu nguyên tử:

```java
import java.util.concurrent.atomic.AtomicInteger;

final class AtomicCounter {
    private final AtomicInteger value = new AtomicInteger();

    void increment() {
        value.incrementAndGet();
    }

    int get() {
        return value.get();
    }
}
```

Lựa chọn phụ thuộc vào invariant của dữ liệu. `AtomicInteger` phù hợp với một giá trị độc lập; nếu nhiều field cần được cập nhật như một giao dịch thống nhất, khóa hoặc một thiết kế đồng bộ phù hợp có thể cần thiết.

### 6.2. Happens-before và visibility

Một số quan hệ happens-before quan trọng:

- Một thread gọi `Thread.start()` happens-before mọi hành động trong thread được khởi chạy.
- Mọi hành động trong một thread happens-before thread khác hoàn tất thành công `join()` trên thread đó.
- Một lần unlock monitor happens-before lần lock tiếp theo trên cùng monitor.
- Một lần ghi vào biến `volatile` happens-before lần đọc tiếp theo của cùng biến đó theo thứ tự đồng bộ hóa.

Những quan hệ này cho phép thread phối hợp việc công bố và quan sát dữ liệu. Chỉ dùng biến thường để chia sẻ cờ hoặc trạng thái mà không có quan hệ đồng bộ phù hợp có thể dẫn đến thread khác không nhìn thấy thay đổi đúng như mong đợi.

Ví dụ công bố trạng thái bằng `volatile`:

```java
final class Worker {
    private volatile boolean running = true;

    void stop() {
        running = false;
    }

    void runLoop() {
        while (running) {
            doOneUnitOfWork();
        }
    }

    private void doOneUnitOfWork() {
        // Thực hiện một phần công việc.
    }
}
```

`volatile` bảo đảm visibility và một số quy tắc ordering cho biến `running`; nó không làm cho mọi phép toán kết hợp nhiều bước trở thành atomic. Nếu cần tăng biến đếm an toàn, hãy dùng atomic type hoặc đồng bộ hóa thích hợp.

### 6.3. Thread confinement và immutable object

Không phải mọi dữ liệu đều cần khóa. Có hai cách giảm tranh chấp:

- **Thread confinement:** giữ object chỉ được một thread sử dụng trong suốt vòng đời cần thiết, không chia sẻ tham chiếu mutable ra ngoài.
- **Immutability:** dùng object không thể thay đổi trạng thái sau khi tạo và công bố object đúng cách. Nhiều thread có thể đọc chung object immutable mà không cần khóa cho từng lần đọc.

Ví dụ, một object cấu hình bất biến có thể được chia sẻ giữa nhiều request. Ngược lại, một builder mutable nên được giữ cục bộ trong thread hoặc bảo vệ nếu nhiều thread thực sự cần dùng chung.

Thread confinement là thuộc tính của cách thiết kế và luồng tham chiếu, không phải bảo đảm tự động chỉ vì biến được khai báo local. Một biến local có thể chứa tham chiếu được đưa vào field tĩnh hoặc gửi sang executor khác; object khi đó đã thoát khỏi phạm vi confinement.

## 7. Vòng đời khi thread sử dụng thành phần chung

Hãy theo dõi một request qua các bước:

1. JVM đã nạp class của controller, service và repository. Metadata của các class được quản lý trong method area theo mô hình JVM; trong HotSpot, phần lớn class metadata nằm trong Metaspace.
2. Thread nhận request có PC register và JVM stack riêng. Khi gọi từng method, nó tạo các frame tương ứng.
3. Frame giữ tham số và biến local. Nếu một biến local tham chiếu đến request object, object đó thường nằm trên heap dùng chung.
4. Service có thể đọc cấu hình bất biến hoặc truy cập cache dùng chung. Nếu cập nhật cache, nó cần dùng cấu trúc thread-safe hoặc cơ chế đồng bộ phù hợp.
5. Nếu method đủ nóng, JIT có thể biên dịch method thành mã máy và đặt mã trong code cache. Thread tiếp tục thực thi với trạng thái riêng của nó.
6. Khi request kết thúc, các frame của request được loại khỏi stack. Object chỉ có thể được GC thu hồi khi không còn đường tham chiếu sống nào giữ nó.

```mermaid
sequenceDiagram
    participant A as Thread A
    participant B as Thread B
    participant S as Shared heap object
    participant C as Class metadata / code cache
    A->>C: Goi method da nap
    B->>C: Goi cung method
    A->>S: Doc hoac cap nhat object
    B->>S: Doc hoac cap nhat object
    Note over A,B: Moi thread co PC va JVM stack rieng
    Note over S: Object van duoc chia se tren heap
```

Hai thread có thể gọi cùng method và truy cập cùng object. Điều quyết định an toàn không phải số lượng stack, mà là object có bị thay đổi đồng thời và các thao tác có được phối hợp theo JMM hay không.

## 8. Đọc dấu hiệu từ công cụ quan sát JVM

Khi điều tra hiệu năng hoặc lỗi đồng thời, hãy chọn công cụ theo loại trạng thái cần quan sát. Không có một dump nào mô tả đầy đủ mọi vùng runtime.

### 8.1. Thread dump: quan sát trạng thái theo thread

Thread dump cho biết các thread đang tồn tại, trạng thái của chúng, stack trace và một số thông tin khóa hoặc chờ. Nó hữu ích khi:

- Nhiều thread ở trạng thái `BLOCKED` và cùng chờ một monitor.
- Nhiều thread ở `WAITING` hoặc `TIMED_WAITING` do chờ queue, condition, I/O hoặc timer.
- Nhiều thread cùng có stack trace giống nhau, gợi ý một điểm nghẽn hoặc vòng lặp nóng.
- Một thread giữ khóa trong khi nhiều thread khác chờ khóa đó.
- Có quá nhiều thread hoặc thread sống lâu bất thường.

Ví dụ một đoạn stack trace giả định:

```text
"http-worker-17" BLOCKED
    at com.example.Cache.update(Cache.java:42)
    - waiting to lock <0x00000000abc123>

"http-worker-03" RUNNABLE
    at com.example.Cache.rebuild(Cache.java:88)
    - locked <0x00000000abc123>
```

Đoạn này gợi ý `http-worker-03` đang giữ monitor mà `http-worker-17` cần. Cần xem thêm các thread và nhiều lần dump cách nhau một khoảng thời gian để xác định khóa bị giữ lâu hay chỉ là chờ ngắn bình thường. Một thread ở trạng thái `RUNNABLE` cũng có thể đang chờ tài nguyên native hoặc I/O; trạng thái này không luôn có nghĩa thread đang tiêu thụ CPU.

Có thể lấy thread dump bằng các công cụ như `jcmd`:

```bash
jcmd <pid> Thread.print
```

Trong môi trường production, hãy xác định đúng PID và cân nhắc thời điểm lấy dump. Một lần chụp chỉ là ảnh trạng thái tại một thời điểm; nhiều dump có khoảng cách thời gian thường giúp phân biệt chờ ngắn với deadlock hoặc nghẽn kéo dài.

### 8.2. Heap dump: quan sát object dùng chung

Heap dump ghi lại các object và quan hệ tham chiếu trong heap tại thời điểm chụp. Nó hữu ích khi điều tra:

- Object nào chiếm nhiều heap.
- Vì sao một object không được GC thu hồi.
- Cache hoặc collection dùng chung tăng kích thước bất thường.
- Một object giữ tham chiếu đến class loader hoặc dữ liệu request quá lâu.
- Các đường tham chiếu từ GC root đến object nghi gây memory leak.

Heap dump không thay thế thread dump. Nó cho biết object và tham chiếu, nhưng không phải bản ghi đầy đủ về frame hiện tại của mọi thread. Một số công cụ có thể hiển thị root liên quan đến thread hoặc stack local, nhưng mục tiêu chính của heap dump vẫn là đồ thị object trên heap.

### 8.3. GC log: quan sát quản lý heap

GC log giúp theo dõi thời điểm và thời lượng GC, dung lượng heap trước/sau collection, mục tiêu hoặc nguyên nhân collection, cùng thông tin vùng nhớ theo collector. Khi nhiều thread tạo object trên heap dùng chung, tốc độ cấp phát và vòng đời object ảnh hưởng đến tần suất GC.

GC log không cho biết đầy đủ thread nào đang giữ từng object. Nếu cần tìm đường tham chiếu giữ object, hãy kết hợp heap dump. Nếu cần tìm thread nào tạo tải CPU hoặc chờ khóa, hãy xem thread dump hoặc JFR.

### 8.4. Java Flight Recorder: kết hợp thời gian, thread và allocation

Java Flight Recorder (JFR) ghi lại các event runtime theo thời gian. Tùy cấu hình và loại event, dữ liệu có thể giúp quan sát:

- CPU usage và thời gian thread chạy.
- Thread park, monitor contention và các sự kiện đồng bộ.
- Allocation theo thread hoặc stack trace.
- GC pause, heap usage và hoạt động của collector.
- Class loading, compilation và một số hoạt động runtime khác.

JFR phù hợp khi cần tìm mối liên hệ giữa hoạt động theo thread và tác động lên tài nguyên dùng chung. Ví dụ, một số thread có thể dành nhiều thời gian chờ cùng monitor; hoặc một thread liên tục cấp phát object khiến áp lực GC tăng. Hãy xem event có được bật và ghi nhận trong recording hay không trước khi kết luận dữ liệu không tồn tại.

Có thể bắt đầu một recording bằng `jcmd` trong môi trường hỗ trợ:

```bash
jcmd <pid> JFR.start name=runtime-diagnosis settings=profile duration=60s filename=runtime-diagnosis.jfr
```

Lệnh minh họa recording trong 60 giây với cấu hình `profile`. Hãy kiểm tra cú pháp và quyền của JDK đang triển khai; recording profile có thể tạo thêm overhead và file đầu ra cần được bảo vệ như dữ liệu vận hành nhạy cảm.

### 8.5. Bản đồ chọn công cụ

| Câu hỏi điều tra | Công cụ nên bắt đầu | Lý do |
|---|---|---|
| Thread nào đang chờ khóa hoặc bị kẹt? | Thread dump | Hiển thị trạng thái thread, stack trace và thông tin monitor |
| Object nào giữ heap hoặc không được thu hồi? | Heap dump | Cho phép phân tích object graph và đường tham chiếu |
| GC diễn ra bao lâu và heap biến động thế nào? | GC log | Ghi nhận collection, pause và dung lượng heap |
| Thread nào tiêu thụ CPU, cấp phát hoặc tranh chấp theo thời gian? | JFR | Liên kết event runtime với thread và stack trace |
| Class nào được nạp hoặc metadata tăng bất thường? | JFR, class-loading log và số liệu Metaspace | Theo dõi hoạt động nạp class và vùng metadata |
| Có dấu hiệu code cache hoặc JIT bất thường? | JFR, compilation log và số liệu JVM | Quan sát biên dịch, hoạt động code cache và runtime |

## 9. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| Mỗi thread có heap riêng | Heap được chia sẻ trong một JVM; object có thể được nhiều thread tham chiếu |
| Biến local nằm trên stack nên object của nó cũng nằm trên stack | Biến local reference nằm trong frame; object được tham chiếu thường nằm trên heap |
| Method area chính là Metaspace | Method area là khái niệm JVMS; Metaspace là cách HotSpot quản lý phần lớn class metadata |
| Runtime constant pool là String pool | Runtime constant pool gắn với từng class/interface; String pool là cơ chế intern chuỗi |
| TLAB là một heap riêng | TLAB là buffer cấp phát theo thread nhưng thuộc heap dùng chung |
| ThreadLocal làm object trở thành thread-safe | ThreadLocal tách giá trị theo thread; object vẫn có thể được chia sẻ nếu tham chiếu thoát ra ngoài |
| `volatile` làm mọi phép toán atomic | `volatile` cung cấp visibility và ordering; phép toán kết hợp như `count++` vẫn không atomic |
| GC thread là thread ứng dụng | GC thread là thread nội bộ runtime, phối hợp trên heap dùng chung |
| Thread dump cho biết toàn bộ object trên heap | Thread dump tập trung vào trạng thái và stack của thread; heap dump tập trung vào object graph |
| Virtual thread có heap hoặc runtime data area riêng | Virtual thread có trạng thái thực thi logic riêng nhưng vẫn chia sẻ heap và class metadata của JVM |

## 10. Hướng dẫn phân tích một sự cố thực tế

Giả sử một dịch vụ Java có độ trễ tăng cao khi lượng request tăng. CPU không luôn ở mức cao, số thread chờ tăng và heap dao động mạnh. Có thể điều tra theo các bước sau:

1. **Xác định phạm vi:** ghi lại phiên bản JVM, loại thread đang dùng (platform hay virtual), collector, cấu hình heap và thời điểm bắt đầu độ trễ.
2. **Lấy nhiều thread dump:** so sánh trạng thái thread, stack trace và monitor giữa các thời điểm. Tìm nhóm thread cùng chờ một khóa hoặc cùng mắc ở một lời gọi.
3. **Kiểm tra JFR:** xem thời gian CPU, monitor contention, thread park, allocation theo stack trace và GC event quanh khoảng thời gian sự cố.
4. **Đọc GC log:** xác định collection có thường xuyên, kéo dài hoặc gây pause trùng với thời điểm độ trễ tăng hay không.
5. **Chụp heap dump nếu nghi giữ object:** phân tích dominator tree, retained size và đường tham chiếu từ GC root để tìm cache hoặc collection tăng bất thường.
6. **Đối chiếu vùng runtime:** phân biệt heap pressure với Metaspace, code cache hoặc native memory; heap còn chỗ không loại trừ việc tiến trình cạn native memory.
7. **Sửa nguyên nhân và đo lại:** nếu có tranh chấp, giảm vùng critical section hoặc đổi cấu trúc đồng thời; nếu cấp phát quá nhiều, giảm object churn hoặc điều chỉnh vòng đời dữ liệu; nếu giữ class loader, sửa tham chiếu làm ngăn class unloading.

Không nên tăng số thread ngay khi thấy request chậm. Nếu nguyên nhân là tranh chấp một object dùng chung, thêm thread có thể làm số thread chờ tăng và giảm throughput. Tương tự, tăng heap không giải quyết được lock contention, Metaspace leak hay native memory exhaustion.

## 11. Tự kiểm tra sau bài học

1. Trong mô hình JVMS, những runtime data area nào được chia sẻ giữa các thread và những area nào gắn với từng thread?
2. Hai thread có hai biến local `cart` riêng nhưng cùng tham chiếu một object `Cart`. Object đó thuộc vùng nào? Vì sao stack riêng không ngăn race condition?
3. Method area và Metaspace khác nhau ở điểm nào? Vì sao không nên coi chúng là hai tên đồng nghĩa?
4. TLAB có liên quan đến thread nhưng vì sao object cấp phát trong TLAB vẫn là object heap dùng chung?
5. `ThreadLocal` giúp tách dữ liệu theo thread như thế nào? Vì sao cần gọi `remove()` khi dùng thread pool?
6. Một thread dump có nhiều thread `BLOCKED` trên cùng monitor. Bạn sẽ tìm thêm bằng chứng gì để xác định thread đang giữ khóa và thời gian chờ?
7. Khi heap vẫn còn dung lượng nhưng tiến trình gặp lỗi cấp phát native memory, những vùng hoặc tài nguyên nào cần được kiểm tra?
8. Virtual thread thay đổi cách lập lịch như thế nào và những quy tắc nào về chia sẻ object vẫn giữ nguyên?

## Ghi nhớ

Trong một JVM, heap và method area là các vùng dùng chung theo mô hình đặc tả; runtime constant pool thuộc method area. Mỗi thread có PC register, JVM stack và native method stack riêng. HotSpot bổ sung các cơ chế triển khai như Metaspace, TLAB và JIT code cache, nhưng không nên nhầm các cơ chế này với những vùng được JVMS định nghĩa. Biến local có thể nằm trong stack frame trong khi object mà nó tham chiếu nằm trên heap dùng chung. Vì thế, hiểu ranh giới giữa trạng thái theo thread và dữ liệu chia sẻ là nền tảng để phân tích race condition, lock contention, memory pressure và các sự cố runtime bằng thread dump, heap dump, GC log và JFR.
