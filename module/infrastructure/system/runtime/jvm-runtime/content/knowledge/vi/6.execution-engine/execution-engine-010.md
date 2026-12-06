# Đọc thông tin frame bằng javap, StackWalker và công cụ chẩn đoán

Khi một ứng dụng Java gặp lỗi, bị treo hoặc có một method chạy chậm, stack frame cho biết luồng thực thi đang đi qua những method nào. Mỗi frame gắn với một lần gọi method và cung cấp ngữ cảnh để JVM tiếp tục thực thi: biến cục bộ, operand stack và thông tin liên kết của method. Đọc đúng frame giúp lần theo đường gọi, xác định vị trí lỗi, nhận diện lock đang chờ và kết nối dữ liệu runtime với bytecode.

Có ba góc nhìn bổ trợ nhau:

- **javap** đọc cấu trúc method và metadata trong class file, giúp hiểu frame cần những local slot, operand stack và vị trí bytecode nào.
- **StackWalker** quan sát call stack của thread hiện tại từ bên trong chương trình.
- **Thread dump, JFR và công cụ chẩn đoán JDK** quan sát stack của nhiều thread hoặc các stack trace được ghi nhận trong lúc ứng dụng chạy.

Các công cụ này trả lời những câu hỏi khác nhau. javap không đọc frame đang sống trong một tiến trình; StackWalker không đọc biến cục bộ của frame; thread dump và JFR cung cấp ảnh chụp hoặc mẫu thực thi ở runtime.

## 1. Stack frame là gì?

Trong mô hình JVM, mỗi lần gọi method tạo một frame mới cho thread đang thực thi. Frame tồn tại trong suốt thời gian method đó chạy và bị loại bỏ khi method kết thúc bình thường hoặc thoát do exception chưa được xử lý trong method.

Một frame có ba phần quan trọng:

1. **Local variable array:** lưu tham số và biến cục bộ của method.
2. **Operand stack:** nơi các instruction lấy toán hạng và đặt kết quả trung gian.
3. **Liên kết với runtime constant pool:** cung cấp thông tin cần thiết để phân giải các tham chiếu symbol của class hiện tại.

Mỗi thread có luồng thực thi và ngăn xếp JVM riêng. Khi method A gọi method B, frame của B nằm trên frame của A. Khi B trả về, frame B được bỏ đi và luồng thực thi tiếp tục ở A.

~~~mermaid
flowchart TB
    subgraph T["Call stack của một thread"]
      direction TB
      F3["Frame: Repository.find()"]
      F2["Frame: Service.load()"]
      F1["Frame: Controller.handle()"]
      F0["Frame: Thread.run()"]
      F3 --- F2
      F2 --- F1
      F1 --- F0
    end
    X["Method hiện đang chạy"] --> F3
~~~

Sơ đồ thể hiện quan hệ lời gọi: frame trên cùng là method đang thực thi hoặc đang chờ hoàn tất; các frame bên dưới là những caller đang chờ method con trả về.

Cần phân biệt **JVM stack frame** với stack frame vật lý của CPU hoặc native thread. JVM specification mô tả frame theo mô hình trừu tượng. JVM hiện thực chúng bằng cách riêng; JIT có thể inline method, tối ưu biến hoặc tái cấu trúc mã máy. Vì vậy, không nên giả định mỗi frame Java luôn tương ứng một vùng nhớ native độc lập có bố cục cố định.

Với native method, cách lưu và quản lý trạng thái thực thi phụ thuộc JVM implementation. Thread dump có thể hiển thị cả Java frame và native frame để giúp điều tra lời gọi đi qua ranh giới JNI hoặc thư viện native.

## 2. Đọc thông tin frame tĩnh bằng javap

javap không hiển thị call stack của tiến trình. Nó phân tích class file để cho biết bytecode của method, số slot local, độ sâu operand stack và metadata có thể dùng để diễn giải một frame khi method đó chạy.

Tạo ví dụ:

~~~java
package com.example;

public class OrderService {
    private int tax(int amount) {
        return amount / 10;
    }

    public int calculate(int amount) {
        int total = amount + tax(amount);
        return total;
    }
}
~~~

Biên dịch và giữ thông tin debug:

~~~shell
javac -g -d build/classes src/com/example/OrderService.java
~~~

Đọc class:

~~~shell
javap -classpath build/classes -c -p -l -s -v com.example.OrderService
~~~

Các tùy chọn thường dùng:

| Tùy chọn | Thông tin |
|---|---|
| -c | Instruction bytecode của từng method |
| -p | Hiển thị cả method và field private |
| -l | LineNumberTable và LocalVariableTable nếu có |
| -s | Descriptor của field và method |
| -v | Constant pool, Code attribute, exception table, StackMapTable và các metadata khác |

Trong phần Code của một method, có thể thấy:

~~~text
public int calculate(int);
  descriptor: (I)I
  Code:
    stack=2, locals=3, args_size=2
       0: aload_0
       1: iload_1
       2: aload_0
       3: iload_1
       4: invokespecial #...  // tax:(I)I
       7: iadd
       8: istore_2
       9: iload_2
      10: ireturn
    LineNumberTable:
      line 9: 0
      line 10: 8
    LocalVariableTable:
      Start  Length  Slot  Name
          0      11     0  this
          0      11     1  amount
          9       2     2  total
~~~

Đây là output minh họa đã rút gọn. Offset, độ dài và cách compiler sắp xếp instruction có thể khác theo phiên bản JDK hoặc tùy chọn biên dịch.

### 2.1. Hiểu max_stack, max_locals và args_size

- max_stack là độ sâu tối đa của operand stack cần cho method.
- max_locals là số slot trong local variable array.
- args_size phản ánh số slot tham số, gồm cả this trong instance method.

Trong ví dụ, calculate(int amount) là instance method:

| Slot | Nội dung |
|---:|---|
| 0 | this |
| 1 | amount |
| 2 | total sau khi được lưu |

Do đó output ví dụ cần locals=3 để chứa ba slot. Khi đọc output thực tế, hãy dùng số locals do compiler ghi. Các kiểu long và double chiếm hai slot trong local variable array; biến có thể được compiler tái sử dụng slot khi phạm vi sống không còn giao nhau.

### 2.2. Đọc LineNumberTable và LocalVariableTable

LineNumberTable ánh xạ offset bytecode (BCI) tới số dòng nguồn. Ví dụ line 10: 8 nghĩa là instruction ở offset 8 được gắn với dòng 10 theo metadata compiler đã ghi.

LocalVariableTable cho biết tên biến, descriptor, slot và khoảng offset mà biến có hiệu lực. Bảng này chỉ có khi class file được biên dịch với thông tin debug thích hợp. Nếu bảng không tồn tại, JVM vẫn có local slot; chỉ là công cụ không thể lấy tên biến nguồn từ class file.

Một dòng Java có thể sinh nhiều instruction. Nhiều instruction cũng có thể cùng ánh xạ về một dòng. Vì vậy, số dòng trong stack trace là chỉ dẫn định vị, không phải bằng chứng rằng chỉ một instruction được thực thi ở dòng đó.

### 2.3. Liên hệ frame với bytecode index

Một frame đang chạy có vị trí bytecode tương ứng trong method. StackWalker.StackFrame.getByteCodeIndex() có thể cung cấp BCI của frame. Đối chiếu BCI với javap -c giúp nhận diện instruction gần vị trí thực thi; đối chiếu thêm LineNumberTable giúp tìm dòng nguồn.

Việc đối chiếu chỉ chính xác khi đang phân tích đúng phiên bản class file mà tiến trình đã nạp. Nếu JAR đã được thay thế sau khi process khởi động, nếu class loader nạp một bản khác hoặc nếu agent đã instrument class, file hiện tại có thể không khớp bytecode trong bộ nhớ.

## 3. Quan sát call stack hiện tại bằng StackWalker

StackWalker được giới thiệu từ Java 9. API này cho phép code Java quan sát stack trace của thread hiện tại mà không cần tạo exception để lấy stack.

Ví dụ in các frame của luồng đang gọi:

~~~java
import java.lang.StackWalker;

public final class StackInspector {
    private static final StackWalker WALKER = StackWalker.getInstance();

    private StackInspector() {}

    public static void printCurrentStack() {
        WALKER.walk(frames -> {
            frames.limit(20).forEach(frame ->
                System.out.printf(
                    "%s.%s (%s:%d, bci=%d)%n",
                    frame.getClassName(),
                    frame.getMethodName(),
                    frame.getFileName(),
                    frame.getLineNumber(),
                    frame.getByteCodeIndex()
                )
            );
            return null;
        });
    }
}
~~~

walk nhận một hàm xử lý stream StackFrame. Stream này chỉ có hiệu lực trong callback của walk; hãy xử lý ngay trong callback và không lưu stream để dùng sau. Dùng limit để giới hạn số frame khi chỉ cần caller gần nhất, giảm chi phí duyệt stack sâu.

Các thông tin thường hữu ích trên StackFrame:

| Phương thức | Ý nghĩa |
|---|---|
| getClassName() | Tên class chứa method |
| getMethodName() | Tên method |
| getFileName() | Tên file nguồn nếu có |
| getLineNumber() | Dòng nguồn nếu xác định được; có thể là giá trị âm nếu không có |
| getByteCodeIndex() | Vị trí bytecode của frame; có thể không có với một số frame |
| isNativeMethod() | Cho biết frame có đại diện native method không |
| toStackTraceElement() | Chuyển thành StackTraceElement |

getDescriptor() có từ Java 10, hữu ích để phân biệt overload có cùng tên. getDeclaringClass() cần tạo StackWalker với tùy chọn RETAIN_CLASS_REFERENCE.

~~~java
import java.lang.StackWalker;
import java.util.Set;

public final class DetailedStackInspector {
    private static final StackWalker WALKER =
        StackWalker.getInstance(Set.of(StackWalker.Option.RETAIN_CLASS_REFERENCE));

    public static void printFrames() {
        WALKER.walk(frames -> {
            frames.limit(15).forEach(frame -> {
                Class<?> declaringClass = frame.getDeclaringClass();

                System.out.printf(
                    "%s.%s%s | module=%s | line=%d | bci=%d%n",
                    declaringClass.getName(),
                    frame.getMethodName(),
                    frame.getDescriptor(),
                    declaringClass.getModule().getName(),
                    frame.getLineNumber(),
                    frame.getByteCodeIndex()
                );
            });
            return null;
        });
    }
}
~~~

Ví dụ thứ hai dùng getDescriptor(), vì vậy cần JDK 10 trở lên. StackWalker API cơ bản có từ JDK 9.

### 3.1. Chọn frame nào cần hiển thị?

StackWalker mặc định ẩn một số frame nội bộ, chẳng hạn frame liên quan đến reflection hoặc hidden frame của JVM. Có thể điều chỉnh bằng các option:

| Option | Tác dụng |
|---|---|
| RETAIN_CLASS_REFERENCE | Cho phép lấy đối tượng Class từ frame qua getDeclaringClass() |
| SHOW_REFLECT_FRAMES | Hiển thị thêm frame của reflection |
| SHOW_HIDDEN_FRAMES | Hiển thị cả hidden frame mà mặc định thường được lọc |

Ví dụ:

~~~java
StackWalker walker = StackWalker.getInstance(
    Set.of(StackWalker.Option.SHOW_REFLECT_FRAMES)
);
~~~

Chỉ bật các frame nội bộ khi điều tra cần biết đường gọi qua reflection hoặc runtime. Nếu không, chúng có thể làm stack dài và che khuất đường gọi nghiệp vụ.

### 3.2. Lấy caller gần nhất

Khi một utility cần biết class gọi nó, có thể bỏ qua frame của chính utility:

~~~java
private static final StackWalker WALKER = StackWalker.getInstance();

static String findCallerClassName() {
    return WALKER.walk(frames ->
        frames.skip(1)
              .findFirst()
              .map(StackWalker.StackFrame::getClassName)
              .orElse("<unknown>")
    );
}
~~~

Trong ví dụ, frame đầu tiên là method chứa lời gọi walk; skip(1) bỏ qua method đó để lấy caller. Nếu thêm wrapper method hoặc helper, cần điều chỉnh số frame bỏ qua theo call path thực tế. Không nên dựa vào chỉ số frame cố định như một giao thức ổn định giữa các phiên bản code.

StackWalker.getCallerClass() cũng có thể dùng trong một số tình huống lấy caller trực tiếp, nhưng có ràng buộc về cách gọi và không thay thế cho việc duyệt stack khi cần nhiều frame.

### 3.3. Giới hạn của StackWalker

StackWalker quan sát stack của thread đang gọi nó. API này không cho phép:

- Đọc giá trị của biến cục bộ trong từng frame.
- Đọc operand stack của frame.
- Sửa instruction pointer hoặc thay đổi frame đang chạy.
- Trực tiếp duyệt stack của một thread khác.
- Khôi phục chính xác mọi chi tiết native frame hoặc trạng thái đã được tối ưu hóa.

Nếu cần xem giá trị biến cục bộ và từng bước thực thi, hãy dùng debugger qua JDWP/JDI. Nếu cần quan sát thread khác, dùng thread dump, JFR hoặc API quản lý thread phù hợp.

## 4. So sánh StackWalker, Throwable và Thread.getStackTrace

Có nhiều API Java có thể trả về stack trace, nhưng cách sử dụng và chi phí khác nhau.

| Cơ chế | Phạm vi | Đặc điểm |
|---|---|---|
| StackWalker | Thread hiện tại | Duyệt frame theo stream, có thể giới hạn số frame và chọn option |
| new Throwable().getStackTrace() | Stack tại thời điểm tạo Throwable | Tạo đối tượng Throwable và lấy mảng StackTraceElement |
| Thread.currentThread().getStackTrace() | Thread hiện tại | Trả về mảng StackTraceElement |
| Thread.getAllStackTraces() | Nhiều thread | Lấy snapshot stack của các thread mà API hỗ trợ |

Ví dụ dùng Throwable:

~~~java
StackTraceElement[] trace = new Throwable("diagnostic").getStackTrace();

for (StackTraceElement frame : trace) {
    System.out.printf(
        "%s.%s (%s:%d)%n",
        frame.getClassName(),
        frame.getMethodName(),
        frame.getFileName(),
        frame.getLineNumber()
    );
}
~~~

Throwable thường phù hợp khi exception thực sự là một phần của luồng xử lý lỗi. Không nên tạo exception liên tục trong đường chạy nóng chỉ để lấy stack trace, vì việc thu thập stack có chi phí.

StackWalker phù hợp khi cần quan sát có chọn lọc, ví dụ chỉ lấy caller hoặc một số frame đầu. Thread dump phù hợp khi cần điều tra trạng thái của nhiều thread cùng lúc.

## 5. Đọc thread dump để phân tích frame của nhiều thread

Thread dump là ảnh chụp trạng thái các thread tại một thời điểm. Nó thường chứa tên thread, thread state, stack frame, thông tin monitor hoặc lock và một số thông tin runtime khác.

Với HotSpot, có thể lấy thread dump bằng:

~~~shell
jcmd <pid> Thread.print
~~~

Thêm thông tin lock:

~~~shell
jcmd <pid> Thread.print -l
~~~

Hoặc:

~~~shell
jstack -l <pid>
~~~

jcmd thường là lựa chọn thuận tiện để yêu cầu chẩn đoán một tiến trình HotSpot đang chạy. Công cụ cần quyền truy cập tiến trình phù hợp; nên dùng JDK và tài khoản có quyền tương thích với tiến trình đích.

Một đoạn thread dump minh họa:

~~~text
"worker-3" #42 prio=5 os_prio=0 tid=0x... nid=0x... waiting on condition
   java.lang.Thread.State: WAITING (parking)
        at jdk.internal.misc.Unsafe.park(Native Method)
        at java.util.concurrent.locks.LockSupport.park(LockSupport.java:...)
        at java.util.concurrent.locks.AbstractQueuedSynchronizer.acquire(...)
        at java.util.concurrent.ThreadPoolExecutor.getTask(...)
        at java.util.concurrent.ThreadPoolExecutor.runWorker(...)
        at java.util.concurrent.ThreadPoolExecutor$Worker.run(...)
        at java.lang.Thread.run(...)
~~~

Đọc từ trên xuống dưới: frame gần đầu là vị trí thread đang dừng hoặc đang chờ; các frame phía dưới là caller. Trong ví dụ, worker đang chờ lấy task từ thread pool. Trạng thái WAITING (parking) không tự động có nghĩa là lỗi; worker nhàn rỗi thường chờ task theo cách này.

### 5.1. Các trạng thái thread cần phân biệt

| Trạng thái | Ý nghĩa thực tế thường gặp |
|---|---|
| RUNNABLE | Đang thực thi trong JVM hoặc chờ tài nguyên hệ điều hành như CPU; một số tình huống native/I/O cũng có thể xuất hiện ở trạng thái này |
| BLOCKED | Đang chờ lấy monitor lock để vào synchronized block/method |
| WAITING | Đang chờ một thread khác thực hiện hành động, không có timeout |
| TIMED_WAITING | Đang chờ với timeout, ví dụ sleep, timed wait hoặc park có thời hạn |
| TERMINATED | Thread đã kết thúc; thread dump thường tập trung vào thread còn sống |

Không nên kết luận một thread bị treo chỉ vì thấy WAITING hoặc TIMED_WAITING. Cần xem method đang chờ, lock hoặc condition liên quan và trạng thái của thread khác.

### 5.2. Tìm deadlock và lock contention

Khi một thread ở trạng thái BLOCKED, xem frame đầu tiên dẫn đến vùng synchronized và thông tin monitor đang chờ. Với thread dump có lock information, tìm các dòng waiting to lock và locked.

Một deadlock thường tạo thành chu trình:

- Thread A giữ lock L1 và chờ L2.
- Thread B giữ lock L2 và chờ L1.

HotSpot có thể phát hiện và in phần Found one Java-level deadlock. Nếu dump chưa cho thấy chu trình rõ, lấy nhiều thread dump cách nhau một khoảng ngắn để xem trạng thái có thay đổi hay không.

Có thể kiểm tra bằng ThreadMXBean trong ứng dụng:

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.ThreadInfo;
import java.lang.management.ThreadMXBean;

public final class ThreadDiagnostics {
    public static void inspect() {
        ThreadMXBean bean = ManagementFactory.getThreadMXBean();

        ThreadInfo[] infos = bean.dumpAllThreads(true, true);
        for (ThreadInfo info : infos) {
            if (info != null) {
                System.out.println(info);
            }
        }

        long[] deadlocked = bean.findDeadlockedThreads();
        if (deadlocked != null) {
            System.out.println("Deadlocked thread ids:");
            for (long id : deadlocked) {
                System.out.println(id);
            }
        }
    }
}
~~~

dumpAllThreads(true, true) yêu cầu thêm thông tin monitor và ownable synchronizer nếu JVM hỗ trợ. Việc lấy dump có chi phí và quyền truy cập có thể bị giới hạn; không nên gọi liên tục trong đường xử lý request.

ThreadMXBean là công cụ quản lý thread của JVM. Hỗ trợ và khả năng quan sát virtual thread có thể khác theo phiên bản JDK và API; khi ứng dụng dùng nhiều virtual thread, hãy xác nhận công cụ dump/JFR tương ứng của JDK mục tiêu có thể hiển thị chúng.

## 6. Dùng Java Flight Recorder để quan sát stack theo thời gian

Thread dump là snapshot tại một thời điểm. Nếu vấn đề chỉ xuất hiện thoáng qua hoặc cần biết method nào tiêu tốn CPU trong một khoảng thời gian, Java Flight Recorder (JFR) có thể cung cấp chuỗi sự kiện kèm stack trace.

JFR có thể ghi nhận các loại sự kiện như:

- Execution samples: mẫu stack của thread đang thực thi.
- Thread park và monitor contention: thời gian chờ hoặc tranh chấp lock.
- Allocation samples: mẫu hoạt động cấp phát.
- Exception events: sự kiện exception theo cấu hình recording.
- GC và safepoint events: hoạt động runtime có liên quan.

Ví dụ bắt đầu recording trong khoảng 60 giây:

~~~shell
jcmd <pid> JFR.start name=frame-diagnosis settings=profile duration=60s filename=frame-diagnosis.jfr
~~~

Sau khi recording hoàn tất:

~~~shell
jfr summary frame-diagnosis.jfr
jfr print --events jdk.ExecutionSample frame-diagnosis.jfr
~~~

Các event và tùy chọn cụ thể phụ thuộc phiên bản JDK và recording settings. Có thể kiểm tra event khả dụng bằng công cụ jfr của đúng JDK. JFR thường được thiết kế để có overhead thấp, nhưng vẫn cần chọn thời lượng và settings phù hợp với môi trường production.

Execution sample là dữ liệu lấy mẫu, không phải danh sách đầy đủ mọi lần gọi method. Một method xuất hiện nhiều trong sample có thể tiêu tốn nhiều thời gian CPU hoặc nằm trên đường thực thi nóng, nhưng không thể suy ra chính xác số lần gọi chỉ từ số sample.

JFR hữu ích khi cần trả lời:

- Thread nào dành nhiều thời gian ở một call path?
- Method nào xuất hiện thường xuyên trong execution sample?
- Có thời gian chờ monitor hoặc park bất thường không?
- Stack nào gắn với allocation hoặc exception event?
- Vấn đề xảy ra trong khoảng thời gian nào?

## 7. Kết nối ba góc nhìn khi điều tra một method

Giả sử một API OrderService.calculate() bị chậm khi production có tải cao. Có thể điều tra theo trình tự:

1. **Xác định class file thực tế:** tìm đúng JAR, phiên bản build và class loader liên quan.
2. **Dùng javap:** đọc calculate() bằng javap -c -l -p -v; kiểm tra instruction, descriptor, BCI, line number và lời gọi method.
3. **Dùng StackWalker:** thêm chẩn đoán có chọn lọc trong thread hiện tại để ghi call path khi một điều kiện được thỏa mãn.
4. **Lấy thread dump:** khi API chậm hoặc service có dấu hiệu nghẽn, dùng jcmd <pid> Thread.print -l để xem thread đang chạy, chờ hay bị block.
5. **Ghi JFR:** nếu vấn đề khó tái hiện trong snapshot, thu recording ngắn có execution sample và sự kiện lock liên quan.
6. **Đối chiếu thời điểm và frame:** nối tên method, class, line number và call path giữa các nguồn dữ liệu.
7. **Kiểm tra giả thuyết:** xác định bottleneck là CPU, lock, I/O, pool cạn hay dependency chậm trước khi thay đổi code.

Ví dụ bảng đối chiếu:

| Nguồn | Thông tin thu được | Câu hỏi cần trả lời |
|---|---|---|
| javap -c -l -v | BCI, instruction, line table, local slot | Method được compiler biểu diễn thế nào? |
| StackWalker | Class, method, descriptor, line, BCI của thread hiện tại | Call path hiện tại là gì? |
| Thread dump | Stack và trạng thái của nhiều thread | Thread đang chạy, chờ hay tranh chấp lock? |
| JFR | Stack sample và sự kiện theo thời gian | Call path nào tiêu tốn thời gian hoặc có contention? |
| Debugger JDI | Giá trị biến cục bộ và trạng thái frame khi dừng | Dữ liệu cụ thể tại điểm lỗi là gì? |

Không có một công cụ nào thay thế toàn bộ các công cụ còn lại. Kết hợp chúng giúp tránh suy luận quá mức từ một snapshot hoặc một dòng stack trace.

## 8. Phân biệt frame Java, frame native và frame đã tối ưu

Một stack trace không phải lúc nào cũng thể hiện toàn bộ chi tiết thực thi ở mức máy.

- **Java frame:** đại diện cho method Java đang chạy hoặc nằm trên call path.
- **Native frame:** đại diện cho lời gọi native hoặc đoạn mã ngoài bytecode Java.
- **Reflection/hidden frame:** có thể bị lọc trong stack thông thường; StackWalker có option để hiển thị khi cần.
- **Frame liên quan JIT:** method có thể được inline hoặc tối ưu; JVM có thể tái dựng thông tin frame logic để phục vụ exception, stack trace hoặc deoptimization.

JIT có thể inline một method nhỏ vào caller. Vì thế, stack logic được JVM hiển thị có thể chứa method đã inline dù không có lời gọi native riêng tương ứng. Ngược lại, một số frame nội bộ có thể bị ẩn để stack dễ đọc hơn.

Khi phân tích stack trace, hãy coi nó là biểu diễn call path mà JVM cung cấp tại thời điểm quan sát. Nếu cần điều tra native code hoặc JIT compilation, kết hợp JFR, compilation log và profiler phù hợp; javap chỉ mô tả bytecode của class file.

## 9. Những lỗi thường gặp khi đọc frame và công cụ chẩn đoán

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| javap hiển thị frame đang chạy | javap đọc class file; frame runtime cần StackWalker hoặc công cụ chẩn đoán |
| BCI là số dòng nguồn | BCI là offset instruction trong method; dùng LineNumberTable để ánh xạ |
| LocalVariableTable luôn tồn tại | Metadata này có thể bị thiếu nếu không biên dịch với debug info |
| StackWalker đọc được biến cục bộ | StackWalker chỉ cung cấp metadata frame, không cung cấp giá trị local variable |
| Mọi WAITING đều là treo | Worker nhàn rỗi hoặc thread chờ condition có thể ở trạng thái WAITING bình thường |
| Một thread dump đủ kết luận deadlock | Có thể cần nhiều snapshot và phân tích quan hệ lock |
| Execution sample là số lần gọi method | Sample là mẫu theo thời gian, không phải bộ đếm invocation chính xác |
| Stack trace luôn phản ánh từng lời gọi native | JIT, inlining, hidden frame và native boundary làm biểu diễn khác với source call graph |

## 10. Quy trình thực hành

Có thể luyện tập bằng một chương trình có nhiều tầng gọi:

~~~java
public class FrameDemo {
    static void repository() {
        StackInspector.printCurrentStack();
    }

    static void service() {
        repository();
    }

    public static void main(String[] args) {
        service();
    }
}
~~~

Thực hiện:

1. Biên dịch chương trình với javac -g.
2. Chạy javap -c -l -p -v trên FrameDemo và StackInspector.
3. Ghi lại descriptor, BCI và LineNumberTable của các method.
4. Chạy chương trình, quan sát stack do StackWalker in ra.
5. Thêm một worker thread chờ trong executor và lấy thread dump bằng jcmd.
6. Tạo một recording JFR ngắn và xem execution sample.
7. Đối chiếu tên class/method và line number giữa output của javap, StackWalker, thread dump và JFR.

Khi so sánh, hãy đảm bảo các công cụ đang quan sát cùng bản build. Nếu chạy từ JAR, hãy dùng classpath đúng JAR; nếu dùng class loader tùy chỉnh, hãy xác minh nguồn class thực tế. Ghi lại phiên bản JDK và thời điểm chụp để tránh ghép nhầm dữ liệu từ các lần chạy khác nhau.

## 11. Ghi nhớ

- Frame là ngữ cảnh của một lần gọi method, gồm local variable array, operand stack và liên kết tới runtime constant pool.
- javap -c -l -v giúp đọc bytecode, BCI, Code attribute và metadata cần để hiểu frame.
- StackWalker quan sát stack của thread hiện tại; stream phải được xử lý trong callback và có thể giới hạn độ sâu.
- RETAIN_CLASS_REFERENCE, SHOW_REFLECT_FRAMES và SHOW_HIDDEN_FRAMES điều chỉnh thông tin frame được giữ hoặc hiển thị.
- Thread dump cho biết trạng thái và call stack của nhiều thread; jcmd <pid> Thread.print -l là lệnh hữu ích trên HotSpot.
- JFR ghi nhận stack sample và sự kiện runtime theo thời gian, hữu ích khi snapshot đơn lẻ chưa đủ.
- Muốn xem giá trị biến cục bộ, dùng debugger/JDI; StackWalker và javap không cung cấp dữ liệu đó.
- Luôn đối chiếu đúng artifact, JDK, class loader và thời điểm ghi nhận trước khi kết luận.

Khi một method gặp lỗi hoặc chậm bất thường, hãy dùng javap để hiểu bytecode và metadata, StackWalker để quan sát call path tại chỗ, rồi dùng thread dump hoặc JFR để xác định điều gì đang xảy ra trên các thread của tiến trình. Việc ghép các góc nhìn này giúp biến stack frame thành bằng chứng hữu ích cho chẩn đoán runtime.

