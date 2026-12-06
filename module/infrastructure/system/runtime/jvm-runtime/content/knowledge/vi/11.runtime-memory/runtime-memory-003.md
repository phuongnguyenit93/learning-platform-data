# Program counter và trạng thái thực thi của mỗi luồng

## 1. Vì sao mỗi luồng cần một program counter riêng?

Một tiến trình Java có thể chạy nhiều luồng cùng lúc. Mỗi luồng có thể đang thực hiện một method khác nhau, ở một vị trí khác nhau trong method, hoặc đang chờ một điều kiện để tiếp tục. JVM cần giữ thông tin về vị trí thực thi của từng luồng để biết khi nào luồng tiếp tục, method nào đang hoạt động và lệnh nào sẽ được xử lý tiếp theo.

Thông tin đó được mô hình hóa bằng **program counter (PC) register**. Theo đặc tả JVM, mỗi JVM thread có PC register riêng. Khi luồng đang thực thi một method Java không phải native, PC register biểu diễn địa chỉ của lệnh JVM hiện đang được thực thi. Nếu method hiện tại là native, giá trị PC register của JVM được đặc tả là không xác định.

Điểm quan trọng là PC thuộc trạng thái riêng của từng luồng. Hai luồng có thể cùng chạy một method nhưng ở hai vị trí thực thi khác nhau. Nếu chỉ có một PC dùng chung cho toàn bộ JVM, luồng này sẽ ghi đè vị trí của luồng kia và JVM không thể tiếp tục đúng luồng sau khi chuyển đổi thực thi.

Cần phân biệt bốn khái niệm thường bị gọi chung là “program counter”:

- **JVM PC register:** vùng dữ liệu runtime riêng của mỗi JVM thread theo mô hình đặc tả.
- **Bytecode index (BCI):** chỉ số vị trí trong mảng bytecode của một method; công cụ Java thường dùng BCI để mô tả vị trí lệnh logic.
- **Native program counter:** vị trí lệnh máy đang chạy trong mã native đã biên dịch hoặc thư viện native.
- **CPU instruction pointer:** thanh ghi phần cứng của CPU, ví dụ RIP trên x86-64 hoặc PC trên ARM.

Các khái niệm này liên quan nhưng không đồng nhất. JVM có thể diễn giải bytecode hoặc chạy mã máy do JIT sinh ra; cách biểu diễn vị trí thực thi nội bộ phụ thuộc implementation.

## 2. PC register trong mô hình runtime của JVM

### 2.1. Định nghĩa ở mức đặc tả

JVMS mô tả PC register là vùng dữ liệu runtime riêng cho từng JVM thread. Tại một thời điểm, một JVM thread thực thi code của một method hiện hành. Nếu method đó không phải native, PC register chứa địa chỉ của lệnh JVM đang được thực thi. Nếu method là native, giá trị PC register không được xác định bởi đặc tả.

Điều này tạo ra một mô hình đơn giản:

- Mỗi luồng có một vị trí thực thi hiện hành.
- Vị trí đó gắn với method mà luồng đang thực thi.
- Khi luồng gọi method khác, method được gọi trở thành method hiện hành.
- Trạng thái của method gọi được lưu trong frame tương ứng để luồng có thể quay lại sau khi method được gọi kết thúc.

PC register không phải là một biến Java mà ứng dụng có thể đọc hoặc gán trực tiếp. Java không cung cấp API chuẩn để lấy địa chỉ lệnh đang chạy. Công cụ chẩn đoán thường biểu diễn vị trí này gián tiếp qua method, line number, bytecode index, stack frame hoặc native stack.

### 2.2. PC register là dữ liệu riêng của luồng

Giả sử có hai luồng cùng gọi một method:

```java
static void processOrder(Order order) {
    validate(order);
    calculateTotal(order);
    persist(order);
}
```

Tại cùng một thời điểm:

- Luồng order-101 có thể đang ở trong calculateTotal.
- Luồng order-102 có thể đang chờ bên trong persist.
- Luồng order-103 có thể đang thực hiện validate.

Mỗi luồng có stack và PC riêng, dù cùng thực thi bytecode của một class. Các luồng có thể chia sẻ heap, object và method code, nhưng vị trí thực thi của chúng là độc lập.

```mermaid
flowchart TB
    subgraph JVM["Một tiến trình JVM"]
      subgraph T1["JVM thread: order-101"]
        P1["PC riêng: calculateTotal"]
        S1["Stack riêng: processOrder → calculateTotal"]
      end
      subgraph T2["JVM thread: order-102"]
        P2["PC riêng: persist / chờ I/O"]
        S2["Stack riêng: processOrder → persist"]
      end
      subgraph T3["JVM thread: order-103"]
        P3["PC riêng: validate"]
        S3["Stack riêng: processOrder → validate"]
      end
      H["Heap và object dùng chung"]
      C["Class metadata / method code dùng chung"]
    end
    T1 --> H
    T2 --> H
    T3 --> H
    T1 --> C
    T2 --> C
    T3 --> C
```

Sơ đồ nhấn mạnh sự phân chia trạng thái: stack và PC thuộc từng luồng; heap và metadata class được chia sẻ theo mô hình runtime. Đồng bộ hóa vẫn cần thiết khi nhiều luồng cùng đọc hoặc sửa object dùng chung.

### 2.3. PC register không phải trạng thái của cả thread

PC trả lời câu hỏi “luồng đang ở vị trí thực thi nào?”. Nó không trả lời đầy đủ các câu hỏi:

- Luồng đang chạy trên CPU hay đang chờ được cấp CPU?
- Luồng đang đợi monitor, condition, I/O hay timer?
- Luồng có đang giữ lock nào không?
- Luồng đang tiêu thụ bao nhiêu CPU?
- Luồng có đang chờ một thread khác hoàn thành không?

Các thông tin đó cần kết hợp với trạng thái Thread.State, thread dump, lock information, JFR và dữ liệu của hệ điều hành.

## 3. Quan hệ giữa PC register và JVM stack frame

### 3.1. Mỗi lời gọi method tạo trạng thái thực thi riêng

JVM stack của một luồng lưu các frame tương ứng với những method invocation đang hoạt động. Khi một method được gọi, frame của method đó được tạo; khi method kết thúc bình thường hoặc do exception, frame được loại khỏi stack theo quy tắc thực thi.

Một frame thường chứa:

- **Local variables:** tham số và biến local của method.
- **Operand stack:** nơi bytecode lấy, lưu và thao tác các giá trị trung gian.
- **Reference đến runtime constant pool:** phục vụ dynamic linking và các thao tác cần thông tin symbol/constant của class.

Mỗi thread có JVM stack riêng. Khi method A gọi method B, frame của B nằm trên frame của A. B trở thành method hiện hành; khi B return, luồng tiếp tục ở vị trí sau lời gọi trong A.

### 3.2. PC và frame phối hợp như thế nào?

PC chỉ mô tả vị trí thực thi hiện hành của luồng, còn frame giữ trạng thái cần thiết của method đang hoạt động và các method gọi trước đó.

Ví dụ:

```java
static int calculate(int quantity, int unitPrice) {
    int subtotal = multiply(quantity, unitPrice);
    return applyTax(subtotal);
}

static int multiply(int left, int right) {
    return left * right;
}

static int applyTax(int subtotal) {
    return subtotal + subtotal / 10;
}
```

Khi calculate gọi multiply:

1. Frame của calculate vẫn giữ các local variable và trạng thái cần thiết.
2. JVM tạo frame cho multiply.
3. PC của luồng biểu diễn vị trí thực thi trong method hiện hành multiply.
4. Khi multiply return, frame của nó kết thúc.
5. Luồng tiếp tục ở vị trí sau lệnh gọi multiply trong calculate.

Khi calculate gọi applyTax, một frame khác được sử dụng cho method đó. PC lại biểu diễn vị trí thực thi hiện hành tương ứng.

PC register không phải danh sách tất cả vị trí của mọi method trong call stack. Các caller frame giữ trạng thái riêng của chúng; công cụ stack walking kết hợp frame, metadata method và thông tin runtime để dựng lại call path.

### 3.3. Stack frame không đồng nghĩa với object trên heap

Frame thuộc stack của thread và có vòng đời gắn với lời gọi method. Object được tạo bằng toán tử new thường được quản lý trên heap và có thể được nhiều luồng tham chiếu.

Ví dụ:

```java
static void handle() {
    Request request = new Request();
    process(request);
}
```

Biến local request là một reference trong trạng thái frame của method. Object Request là một object được quản lý bởi heap theo mô hình Java. Nếu method kết thúc nhưng reference đã được lưu vào một cấu trúc dùng chung, object vẫn có thể sống tiếp.

JIT có thể tối ưu allocation bằng escape analysis và scalar replacement, nên không phải mọi biểu thức new đều tạo allocation heap vật lý trong mã máy cuối cùng. Tuy nhiên, sự tối ưu đó không thay đổi mô hình ngữ nghĩa của chương trình.

## 4. Từ bytecode index đến vị trí lệnh đang chạy

### 4.1. Bytecode của method được lưu ở đâu?

Sau khi biên dịch, method Java được biểu diễn bằng bytecode trong class file. Một method có phần thân bytecode (không phải abstract hoặc native) có thuộc tính Code, chứa bytecode array, max stack, max locals, exception table và các thông tin liên quan.

Có thể xem bytecode bằng:

```bash
javac Counter.java
javap -c -l Counter
```

Ví dụ source:

```java
public final class Counter {
    public int next(int current) {
        int result = current + 1;
        return result;
    }
}
```

Bytecode minh họa có thể trông như sau:

```text
public int next(int);
  Code:
     0: iload_1
     1: iconst_1
     2: iadd
     3: istore_2
     4: iload_2
     5: ireturn
```

Các số 0, 1, 2... là bytecode index (BCI), tức offset trong bytecode array của method. BCI giúp công cụ mô tả vị trí logic trong method. Nó không phải địa chỉ bộ nhớ vật lý của CPU.

### 4.2. BCI không phải line number

Một dòng source có thể tương ứng với nhiều bytecode instruction. Ngược lại, compiler có thể tối ưu hoặc sắp xếp code khiến việc ánh xạ source line không đơn giản.

Class file có thể chứa LineNumberTable để ánh xạ BCI về số dòng source. Nếu compile thiếu debug metadata hoặc source không còn khớp với class file đang chạy, line number có thể là -1, không chính xác hoặc không có.

| Khái niệm | Đơn vị / ý nghĩa | Ví dụ |
|---|---|---|
| Source line | Dòng trong file .java | Dòng 42 |
| BCI | Offset trong bytecode array của method | BCI 5 |
| Native PC | Địa chỉ lệnh máy trong vùng mã đã biên dịch | Địa chỉ trong code cache |
| CPU instruction pointer | Vị trí lệnh máy của native thread trên CPU | RIP hoặc PC |

Không nên lấy line number trong stack trace để suy ra chính xác lệnh bytecode hoặc địa chỉ native đang chạy.

### 4.3. Quan sát vị trí logic bằng StackWalker

Từ Java 9, StackWalker cung cấp API để duyệt stack Java hiện tại. StackFrame có thể cung cấp tên class, method, file, line number và bytecode index khi runtime có thông tin phù hợp.

```java
import java.lang.StackWalker;

public final class StackLocation {
    private static final StackWalker WALKER =
        StackWalker.getInstance(StackWalker.Option.RETAIN_CLASS_REFERENCE);

    public static void printCurrentStack() {
        WALKER.walk(frames -> {
            frames.limit(12).forEach(frame -> System.out.printf(
                "%s.%s bci=%d line=%d%n",
                frame.getClassName(),
                frame.getMethodName(),
                frame.getByteCodeIndex(),
                frame.getLineNumber()
            ));
            return null;
        });
    }
}
```

getByteCodeIndex() trả về vị trí bytecode logic theo thông tin stack frame mà JVM cung cấp; nó không phải native PC hoặc CPU register. Với frame không có vị trí bytecode phù hợp, giá trị có thể không xác định. Không nên gọi StackWalker liên tục trong hot path vì stack walking có chi phí.

## 5. Native code và JIT làm thay đổi cách biểu diễn PC

### 5.1. Interpreter

Khi JVM diễn giải bytecode, interpreter thực thi các JVM instruction theo thứ tự. Implementation cần duy trì trạng thái để biết bytecode instruction hiện tại và trạng thái frame tương ứng.

Ở mức đặc tả, PC register đại diện vị trí JVM instruction. Cách interpreter lưu vị trí đó — ví dụ trong register máy, cấu trúc frame hoặc một dạng trạng thái nội bộ — phụ thuộc implementation.

### 5.2. JIT compiled code

Khi method đủ nóng, JIT có thể biên dịch bytecode thành mã máy. CPU lúc này thực thi native instruction trong vùng mã đã biên dịch, thay vì interpreter dispatch từng bytecode.

Trong thời gian compiled code chạy:

- CPU instruction pointer trỏ đến lệnh máy hiện hành.
- JVM cần metadata để ánh xạ địa chỉ mã máy về method Java, BCI và trạng thái Java phù hợp.
- Stack walker, profiler và debugger dùng metadata đó để biểu diễn call stack logic.
- Một compiled method có thể chứa mã của nhiều method Java do inlining.

Vì vậy, “PC của JVM thread” ở mức đặc tả không nên bị đồng nhất với một địa chỉ CPU đơn giản mà ứng dụng có thể đọc trực tiếp. Trên HotSpot, công cụ chẩn đoán có thể kết hợp native PC, code cache metadata và debug scope để suy ra vị trí Java.

### 5.3. Inlining và nhiều logical frame trong một physical frame

Giả sử:

```java
static int outer(int value) {
    return inner(value) + 1;
}

static int inner(int value) {
    return value * 2;
}
```

JIT có thể inline inner vào outer. CPU thực thi một vùng mã máy đã tối ưu; không nhất thiết có physical frame riêng cho inner. Tuy nhiên, JVM có thể giữ metadata để stack trace hoặc profiler hiển thị logical frame của inner.

Điều này giải thích vì sao stack trace Java có thể liệt kê method không tồn tại như một frame vật lý độc lập tại thời điểm quan sát. Stack trace thể hiện call path logic được runtime tái tạo, không phải ảnh chụp nguyên trạng CPU stack.

### 5.4. Deoptimization khôi phục trạng thái Java

Nếu giả định tối ưu của JIT không còn đúng, JVM có thể deoptimize compiled code hoặc một activation đang chạy. Runtime sử dụng metadata để khôi phục logical method, BCI, local state, operand stack và các object cần thiết.

Deoptimization không có nghĩa method bị chạy lại từ đầu. JVM khôi phục trạng thái tại điểm thích hợp để tiếp tục theo ngữ nghĩa Java. Sau deoptimization, stack walker có thể quan sát các interpreter frame được dựng lại.

Do đó, vị trí logic mà stack trace thể hiện có thể vẫn nhất quán về mặt chương trình dù physical execution đã chuyển từ compiled code sang interpreter hoặc một compiled version khác.

## 6. PC register và trạng thái Thread.State

### 6.1. Thread.State mô tả điều gì?

Java cung cấp Thread.State để biểu diễn trạng thái vòng đời hoặc trạng thái chờ của một thread. Các giá trị gồm:

| Trạng thái | Ý nghĩa |
|---|---|
| NEW | Thread đã được tạo nhưng chưa gọi start() |
| RUNNABLE | Thread đang thực thi trong JVM hoặc sẵn sàng/chờ tài nguyên hệ điều hành như CPU |
| BLOCKED | Thread đang chờ lấy intrinsic monitor lock |
| WAITING | Thread đang chờ vô thời hạn một thread khác thực hiện hành động |
| TIMED_WAITING | Thread đang chờ trong khoảng thời gian giới hạn |
| TERMINATED | Thread đã hoàn tất thực thi |

Thread.State không cho biết chính xác instruction pointer. Một thread RUNNABLE có thể đang chạy trên CPU hoặc đang chờ được scheduler cấp CPU. Vì vậy, trạng thái này không đủ để kết luận thread có đang tiêu thụ CPU hay không.

### 6.2. PC khi thread bị block hoặc waiting

Một thread không nhất thiết đang chạy CPU mới có vị trí thực thi logic. Khi thread gọi Object.wait(), Thread.sleep(), Thread.join() hoặc LockSupport.park(), nó có thể chuyển sang trạng thái chờ.

Ví dụ:

```java
synchronized (lock) {
    lock.wait();
}
```

Khi thread đang chờ trong wait(), nó không tiếp tục chạy bytecode phía sau lệnh gọi cho đến khi được notify hoặc interrupt và giành lại monitor theo quy tắc của Object.wait(). Vị trí logic trong stack vẫn có thể được công cụ biểu diễn là đang ở method chờ.

Một thread BLOCKED khi chờ intrinsic monitor thường xuất hiện tại method có lệnh vào synchronized block/method hoặc đang cố lấy monitor. Thread chờ ReentrantLock có thể được park qua cơ chế thư viện và thường được thể hiện bằng WAITING, không nhất thiết là BLOCKED.

### 6.3. RUNNABLE không có nghĩa đang chạy trên một core

RUNNABLE là trạng thái rộng của Java. Nó không phân biệt rõ:

- Đang được CPU thực thi.
- Đang sẵn sàng nhưng chờ scheduler.
- Đang ở một số thao tác native hoặc OS resource theo cách JVM vẫn báo RUNNABLE.

Nếu cần xác định thread có đang tiêu thụ CPU, hãy so sánh CPU time theo thread, xem JFR hoặc công cụ hệ điều hành. Stack trace chỉ cho biết vị trí logic được lấy tại thời điểm capture; nó không phải phép đo CPU utilization.

## 7. Thread dump cho biết vị trí thực thi như thế nào?

### 7.1. Lấy thread dump

Với HotSpot, có thể dùng:

```bash
jcmd <pid> Thread.print -l
```

Hoặc:

```bash
jstack -l <pid>
```

Thread dump thường chứa:

- Tên thread và thread ID.
- Trạng thái Java như RUNNABLE, WAITING, TIMED_WAITING, BLOCKED.
- Java stack trace của thread.
- Monitor/lock đang chờ hoặc đang giữ trong phạm vi công cụ hỗ trợ.
- Một số thông tin native hoặc runtime tùy JVM.

Stack frame đầu tiên thường là vị trí Java gần nhất mà stack walker quan sát được. Tuy nhiên, thread dump không phải bản ghi từng instruction và thường không hiển thị raw CPU PC cho mọi thread.

### 7.2. Đọc stack để hiểu PC logic

Ví dụ một thread dump rút gọn:

```text
"worker-17" #42 prio=5 os_prio=0 tid=0x... nid=0x... waiting on condition
   java.lang.Thread.State: WAITING (parking)
        at jdk.internal.misc.Unsafe.park(Native Method)
        at java.util.concurrent.locks.LockSupport.park(LockSupport.java:...)
        at java.util.concurrent.CountDownLatch.await(CountDownLatch.java:...)
        at com.acme.Worker.awaitSignal(Worker.java:58)
        at com.acme.Worker.run(Worker.java:31)
```

Có thể suy luận:

- Thread đang chờ, không chạy liên tục trong vòng tính toán.
- Stack cho thấy call path dẫn đến CountDownLatch.await.
- Vị trí gần nhất của code ứng dụng là Worker.awaitSignal.
- Cần tìm thread khác có trách nhiệm giảm latch hoặc giải phóng điều kiện chờ.

Không thể suy ra từ dump duy nhất rằng thread đã chờ bao lâu, nó đã tiêu thụ bao nhiêu CPU trước đó, hoặc chính xác CPU PC đang ở địa chỉ nào.

### 7.3. Lấy nhiều snapshot

Một thread dump là snapshot tức thời. Với sự cố gián đoạn hoặc nghi deadlock, hãy lấy nhiều dump cách nhau một khoảng ngắn:

```bash
jcmd <pid> Thread.print -l > thread-1.txt
jcmd <pid> Thread.print -l > thread-2.txt
jcmd <pid> Thread.print -l > thread-3.txt
```

So sánh:

- Thread có giữ nguyên stack qua nhiều snapshot không?
- Vị trí stack có tiến triển không?
- Thread có liên tục chờ cùng một monitor/condition không?
- Lock owner có thay đổi không?
- Nhiều thread có cùng bị chặn bởi một dependency không?

Một stack không đổi có thể là chờ hợp lệ, nhưng cũng có thể là deadlock hoặc một tác vụ bị kẹt. Cần đọc trạng thái lock, thời gian, log ứng dụng và các thread liên quan trước khi kết luận.

## 8. Quan sát stack và trạng thái bằng API Java

### 8.1. Thread.getState() và Thread.getStackTrace()

Có thể lấy trạng thái và stack của một thread:

```java
static void inspect(Thread thread) {
    System.out.println("Thread: " + thread.getName());
    System.out.println("State: " + thread.getState());

    for (StackTraceElement frame : thread.getStackTrace()) {
        System.out.printf(
            "  %s.%s(%s:%d)%n",
            frame.getClassName(),
            frame.getMethodName(),
            frame.getFileName(),
            frame.getLineNumber()
        );
    }
}
```

getState() trả về trạng thái tại thời điểm gọi; thread có thể chuyển trạng thái ngay sau đó. getStackTrace() trả về snapshot stack Java, không cung cấp raw PC. Một stack rỗng có thể xuất hiện khi thread chưa bắt đầu hoặc đã kết thúc.

### 8.2. StackWalker và BCI

Đối với thread hiện tại, StackWalker cho phép truy cập thông tin chi tiết hơn của logical Java frame:

```java
StackWalker walker = StackWalker.getInstance();

walker.walk(frames -> {
    frames.forEach(frame -> System.out.printf(
        "%s.%s bci=%d line=%d%n",
        frame.getClassName(),
        frame.getMethodName(),
        frame.getByteCodeIndex(),
        frame.getLineNumber()
    ));
    return null;
});
```

BCI là offset trong bytecode của method, không phải native PC. Khi method được JIT compile hoặc inline, runtime có thể dùng metadata để cung cấp logical frame và vị trí bytecode tương ứng.

### 8.3. Vì sao API Java không cung cấp địa chỉ PC thô?

Địa chỉ native phụ thuộc kiến trúc CPU, implementation JVM, code cache, compiler và thời điểm code được di chuyển hoặc thay thế. Nếu ứng dụng dựa vào địa chỉ này, nó sẽ rất dễ hỏng khi đổi JDK, CPU hoặc cấu hình runtime.

API Java ưu tiên các khái niệm ổn định hơn như method, class, line number, stack frame và thread state. Công cụ native/profiler chuyên dụng có thể thu thập instruction pointer hoặc native stack khi có quyền và hỗ trợ phù hợp, nhưng đó không phải API portable của Java.

## 9. Java Flight Recorder và profiling vị trí thực thi

### 9.1. Execution sampling

Java Flight Recorder (JFR) có thể thu thập mẫu stack của thread trong lúc ứng dụng chạy. Các mẫu execution giúp xác định method nào thường xuất hiện trong stack khi lấy mẫu, từ đó hỗ trợ phân tích CPU hot path và hoạt động của thread.

Bắt đầu recording trên HotSpot:

```bash
jcmd <pid> JFR.start name=thread-study settings=profile duration=60s filename=thread-study.jfr
```

Sau khi recording hoàn tất, xem tổng quan:

```bash
jfr summary thread-study.jfr
```

In các execution sample:

```bash
jfr print --events jdk.ExecutionSample thread-study.jfr
```

Tên event và trường dữ liệu có thể khác theo phiên bản JDK và cấu hình recording. Hãy kiểm tra metadata hoặc event settings của recording trước khi giả định một event có sẵn.

### 9.2. Sample không phải trace mọi instruction

Execution sampling lấy mẫu theo thời gian hoặc theo cơ chế profiler. Nó không ghi lại mọi bytecode hay mọi native instruction mà thread đã thực thi.

Một method không xuất hiện trong mẫu không có nghĩa method chưa chạy. Method có thể chạy quá ngắn giữa hai lần lấy mẫu, hoặc stack không được thu thập tại thời điểm đó.

JFR phù hợp để trả lời những câu hỏi như:

- Method nào chiếm nhiều mẫu CPU?
- Thread nào thường xuyên ở trạng thái chờ hoặc block?
- Có lock contention hoặc thread scheduling bất thường không?
- Hoạt động GC, allocation và compilation có trùng thời điểm với suy giảm hiệu năng không?

JFR không phải công cụ để lấy một địa chỉ PC duy nhất rồi kết luận toàn bộ lịch sử thực thi của thread.

### 9.3. CPU time và wall-clock time

CPU time đo thời gian thread thực sự tiêu thụ CPU. Wall-clock time đo thời gian trôi qua. Một thread có wall-clock time dài nhưng CPU time thấp thường dành nhiều thời gian chờ I/O, lock, timer hoặc một thread khác.

Khi điều tra:

- Wall time cao và CPU time cao có thể gợi ý tính toán nặng hoặc vòng lặp.
- Wall time cao nhưng CPU time thấp có thể gợi ý chờ, block hoặc I/O.
- Cả hai đều cần được đối chiếu với stack sample và thread state.

Không dùng một snapshot RUNNABLE để kết luận thread đang bận CPU. Hãy đo CPU time hoặc dùng JFR/OS profiler.

## 10. Luồng nền tảng và virtual thread

### 10.1. Platform thread

Platform thread thường gắn với một thread do hệ điều hành quản lý trong phần lớn vòng đời thực thi. JVM thread có stack và trạng thái riêng; hệ điều hành scheduler quyết định khi nào native thread được chạy trên CPU.

Khi OS context switch, hệ điều hành lưu và khôi phục CPU register context, bao gồm instruction pointer của native thread. Đây là trạng thái phần cứng/OS, khác với mô hình PC register trừu tượng của JVMS.

### 10.2. Virtual thread

Virtual thread là Java thread được JVM quản lý, có thể được mount lên một carrier platform thread để thực thi và unmount khi chờ trong những trường hợp runtime hỗ trợ.

Điều này tạo ra hai lớp trạng thái:

- **Virtual thread:** trạng thái và call stack logic của tác vụ Java.
- **Carrier thread:** platform thread thực thi virtual thread trong một khoảng thời gian cụ thể.

Khi virtual thread unmount, nó không tiếp tục chiếm carrier thread trong thời gian chờ. Khi được mount lại, runtime tiếp tục tác vụ từ trạng thái đã lưu. Vì vậy, native CPU PC của carrier không phải là một địa chỉ cố định đại diện cho toàn bộ vòng đời virtual thread.

Virtual thread vẫn là một Java Thread và có trạng thái logic riêng. Tuy nhiên, cách runtime lưu stack, mount/unmount và biểu diễn trong thread dump phụ thuộc phiên bản JDK. Khi chẩn đoán ứng dụng dùng virtual thread, hãy sử dụng công cụ có hỗ trợ virtual-thread-aware và phân biệt tên/ID của virtual thread với carrier thread.

### 10.3. Không suy luận một Java thread luôn bằng một OS thread

Với platform thread, quan hệ thường gần một-một trong HotSpot hiện đại. Với virtual thread, nhiều Java thread có thể luân phiên chạy trên một nhóm carrier thread nhỏ hơn.

Do đó:

- Số Java thread không nhất thiết bằng số OS thread.
- CPU register context của carrier không đại diện cho mọi virtual thread đang chờ.
- Thread dump và profiler cần phân biệt virtual thread với carrier.
- Một virtual thread đang chờ không nhất thiết giữ một OS thread trong suốt thời gian chờ.

## 11. Quy trình điều tra khi nghi ngờ thread bị kẹt hoặc chạy sai vị trí

Khi một thread có biểu hiện không tiến triển, hãy làm theo trình tự:

1. **Xác định thread:** ghi lại tên, ID, loại platform/virtual thread và thời điểm quan sát.
2. **Đọc Thread.State:** phân biệt RUNNABLE, BLOCKED, WAITING, TIMED_WAITING và TERMINATED.
3. **Lấy thread dump:** dùng lệnh jcmd với Thread.print -l hoặc công cụ phù hợp của JVM.
4. **Xác định frame ứng dụng đầu tiên:** tìm method và line number của code do ứng dụng sở hữu.
5. **Kiểm tra lock và dependency:** xem monitor owner, condition, latch, queue, socket hoặc I/O đang chờ.
6. **Lấy nhiều snapshot:** xác định stack có tiến triển hay lặp lại ở cùng vị trí.
7. **Đo CPU time:** so sánh CPU time và wall-clock time để phân biệt tính toán với chờ.
8. **Dùng JFR:** xem execution sample, thread park, monitor contention, I/O, GC và compilation nếu cần.
9. **Đối chiếu BCI/line:** nếu cần vị trí bytecode, dùng StackWalker hoặc metadata phù hợp; đừng nhầm BCI với native PC.
10. **Kiểm tra tầng OS khi cần:** với native crash, thread bị kẹt trong native call hoặc vấn đề scheduler, thu thập native stack và dữ liệu hệ điều hành bằng công cụ tương ứng.

Một kết luận điều tra nên ghi rõ dữ liệu nào là snapshot, dữ liệu nào là sample, thời điểm capture và giới hạn của công cụ. Không suy ra nguyên nhân từ một stack frame đơn lẻ.

## 12. Thực hành quan sát trạng thái riêng của từng luồng

Ví dụ sau tạo một luồng thực hiện tính toán và một luồng chờ CountDownLatch. Main thread chụp trạng thái và stack của cả hai.

```java
import java.util.concurrent.CountDownLatch;

public final class ProgramCounterDemo {
    private static volatile boolean stop;
    private static volatile long checksum;

    private static void cpuWork() {
        long value = 0;
        while (!stop) {
            value += 31;
        }
        checksum = value;
    }

    private static void waitingWork(CountDownLatch release)
            throws InterruptedException {
        release.await();
    }

    private static void inspect(Thread thread) {
        System.out.println();
        System.out.println("Thread: " + thread.getName());
        System.out.println("State: " + thread.getState());

        for (StackTraceElement frame : thread.getStackTrace()) {
            System.out.printf(
                "  %s.%s(%s:%d)%n",
                frame.getClassName(),
                frame.getMethodName(),
                frame.getFileName(),
                frame.getLineNumber()
            );
        }
    }

    public static void main(String[] args) throws Exception {
        CountDownLatch release = new CountDownLatch(1);

        Thread cpu = new Thread(
            ProgramCounterDemo::cpuWork,
            "worker-cpu"
        );
        Thread waiting = new Thread(
            () -> {
                try {
                    waitingWork(release);
                } catch (InterruptedException e) {
                    Thread.currentThread().interrupt();
                }
            },
            "worker-waiting"
        );

        cpu.start();
        waiting.start();

        Thread.sleep(200);

        inspect(cpu);
        inspect(waiting);

        stop = true;
        release.countDown();

        cpu.join();
        waiting.join();

        System.out.println();
        System.out.println("Checksum: " + checksum);
    }
}
```

Biên dịch và chạy:

```bash
javac ProgramCounterDemo.java
java ProgramCounterDemo
```

Kết quả cụ thể có thể thay đổi theo scheduler và thời điểm chụp. Thường sẽ quan sát được:

- worker-cpu ở trạng thái RUNNABLE, stack có cpuWork.
- worker-waiting ở trạng thái WAITING, stack có CountDownLatch.await và waitingWork.
- Main thread có stack riêng tại method inspect khi gọi API lấy stack.

Ví dụ này không đọc raw PC register. Nó cho thấy cách mỗi thread có call path và trạng thái riêng, còn API Java chỉ cung cấp snapshot logical stack và trạng thái tại thời điểm gọi.

## 13. Những ngộ nhận cần tránh

| Ngộ nhận | Thực tế |
|---|---|
| JVM chỉ có một PC cho toàn bộ process | Mỗi JVM thread có PC register riêng theo mô hình JVMS. |
| PC register là một field Java có thể đọc trực tiếp | Java không cung cấp API chuẩn để đọc raw PC register. |
| BCI là địa chỉ CPU | BCI là offset trong bytecode array của method. |
| Line number xác định chính xác instruction | Một source line có thể ánh xạ tới nhiều bytecode instruction hoặc không có metadata dòng. |
| RUNNABLE nghĩa là đang chạy trên CPU | RUNNABLE gồm cả thread đang thực thi và thread chờ được scheduler cấp CPU. |
| WAITING nghĩa là PC không tồn tại | Thread vẫn có trạng thái thực thi logic và stack; nó chỉ đang chờ thay vì tiến triển. |
| Thread dump hiển thị mọi native instruction | Thread dump chủ yếu biểu diễn logical Java stack và một phần thông tin native tùy runtime. |
| Một stack frame bằng một physical frame trong mọi trường hợp | JIT inlining có thể gộp nhiều logical method vào một compiled frame. |
| JFR ghi lại mọi instruction | Execution sampling là lấy mẫu, không phải instruction trace đầy đủ. |
| Mỗi Java thread luôn gắn với một OS thread | Virtual thread có thể mount/unmount trên carrier platform thread. |

## 14. Ghi nhớ

Mỗi JVM thread có PC register riêng để mô hình hóa vị trí thực thi hiện hành. Với method Java không phải native, PC biểu diễn vị trí lệnh JVM; với native method, giá trị PC register của JVM không được đặc tả. BCI, native PC và CPU instruction pointer là những khái niệm liên quan nhưng có đơn vị và tầng trừu tượng khác nhau.

PC phối hợp với JVM stack và frame để duy trì trạng thái method. Khi method gọi method khác, frame mới trở thành frame hiện hành; khi method return, luồng tiếp tục từ vị trí phù hợp trong caller. Các thread chia sẻ heap và method code nhưng có stack, trạng thái và vị trí thực thi riêng.

Khi điều tra, hãy kết hợp Thread.State, thread dump, StackWalker, JFR và dữ liệu OS. Stack trace cho biết call path logic, BCI mô tả vị trí bytecode, JFR cung cấp mẫu theo thời gian, còn CPU profiler/native debugger mới có thể quan sát native instruction pointer trong môi trường được hỗ trợ. Đừng dùng một trạng thái RUNNABLE hay một stack snapshot để kết luận toàn bộ hành vi thực thi của thread.
