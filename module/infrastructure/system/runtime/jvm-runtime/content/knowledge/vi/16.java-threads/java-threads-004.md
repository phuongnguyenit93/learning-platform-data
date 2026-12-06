# Stack mỗi luồng, ngữ cảnh thực thi và chi phí chuyển ngữ cảnh

Mỗi Java thread cần một trạng thái thực thi riêng để biết đang chạy lệnh nào, đang ở những lời gọi phương thức nào và giữ các giá trị tạm thời ra sao. JVM mô tả trạng thái đó bằng program counter và JVM stack của từng thread. Khi thread chạy mã native, runtime còn phải phối hợp với native stack và trạng thái của hệ điều hành.

Hiểu stack theo từng thread giúp giải thích vì sao lỗi `StackOverflowError` thường gắn với đệ quy sâu, vì sao số lượng platform thread ảnh hưởng đến memory của tiến trình, và vì sao thread dump có thể cho biết một luồng đang chạy, chờ monitor hay bị park. Tuy nhiên, stack frame của JVMS là mô hình logic; JIT có thể inline nhiều phương thức, giữ giá trị trong register và tái tạo frame khi cần.

Chuyển ngữ cảnh (context switch) là một khái niệm khác. Một lần gọi phương thức tạo frame mới trong cùng thread; context switch xảy ra khi CPU hoặc JVM scheduler chuyển việc thực thi sang thread khác. Việc chuyển đổi có chi phí lưu/khôi phục trạng thái, lập lịch và có thể làm giảm hiệu quả cache. Với virtual thread, JVM còn có thể mount/unmount một luồng nhẹ trên carrier thread mà không cần đổi OS thread ở mỗi lần chuyển.

Bài học thuộc chương **Luồng Java** của module RUNTIME_JVM_RUNTIME. Trọng tâm là phân biệt stack logic và stack vật lý, hiểu platform/virtual threads, nhận diện nguồn chi phí chuyển ngữ cảnh và dùng thread dump, JFR cùng công cụ hệ điều hành để điều tra.

Sau bài học, bạn có thể:

- Mô tả JVM stack, frame, local variables, operand stack và PC register của từng thread.
- Phân biệt JVM stack logic với native stack và cách HotSpot triển khai trên platform thread.
- Giải thích vòng đời frame, stack overflow và memory budget cho thread.
- So sánh platform thread với virtual thread và vai trò của carrier thread.
- Phân biệt method call, thread scheduling, OS context switch và virtual-thread mount/unmount.
- Phân tích chi phí save/restore, scheduler, cache/TLB, migration và contention.
- Đọc trạng thái thread trong thread dump và chọn JFR/OS counters phù hợp để chẩn đoán.
- Nhận diện oversubscription và chọn mô hình thread phù hợp với workload CPU-bound hoặc I/O-bound.

## 1. Mỗi thread có trạng thái thực thi riêng

Một JVM có thể chạy nhiều Java threads đồng thời. Theo mô hình của JVMS, mỗi thread có các vùng dữ liệu riêng, trong đó quan trọng nhất khi phân tích lời gọi phương thức là:

- **PC register:** biểu diễn vị trí lệnh đang thực thi của thread.
- **JVM stack:** chứa các frame tương ứng với các lần gọi phương thức Java.
- **Native method stack:** hỗ trợ thực thi native methods theo cách implementation lựa chọn.

Các vùng như heap và method area được chia sẻ ở cấp JVM, trong khi stack và PC gắn với từng thread. Vì vậy, hai thread có stack riêng nhưng vẫn có thể cùng giữ reference đến một object trên heap.

```mermaid
flowchart TB
    subgraph JVM[Java Virtual Machine]
        H[Heap dùng chung]
        M[Method area và runtime metadata]
        subgraph T1[Java thread A]
            P1[PC register A]
            S1[JVM stack A: frame A1, A2]
            N1[Native execution state A]
        end
        subgraph T2[Java thread B]
            P2[PC register B]
            S2[JVM stack B: frame B1]
            N2[Native execution state B]
        end
        S1 --> H
        S2 --> H
        M --> S1
        M --> S2
    end
```

Đây là sơ đồ logic. Nó không khẳng định mỗi vùng luôn là một đoạn RAM riêng biệt hoặc mỗi Java frame luôn tương ứng một block vật lý.

## 2. JVM stack và stack frame

Mỗi thread có một JVM stack logic. Mỗi lần gọi một phương thức Java, JVM tạo một frame cho lần gọi đó. Khi phương thức kết thúc bình thường hoặc ném exception ra ngoài, frame được loại khỏi stack theo thứ tự gọi.

Một frame có ba thành phần chính theo JVMS:

1. **Local variables array:** chứa tham số và biến cục bộ dưới dạng các slot.
2. **Operand stack:** nơi bytecode đẩy và lấy toán hạng để thực hiện phép tính, truy cập field và gọi phương thức.
3. **Reference đến run-time constant pool:** liên kết frame với constant pool của class hiện tại để hỗ trợ linking và dynamic resolution.

Ví dụ:

```java
static int calculate(int base) {
    int doubled = base * 2;
    return doubled + 3;
}
```

Khi `calculate()` chạy, frame của nó giữ trạng thái tham số `base`, local `doubled`, operand stack dùng trong các phép toán và thông tin runtime liên quan. Nếu `calculate()` gọi phương thức khác, một frame mới được tạo cho lần gọi đó.

### 2.1. Local variables array

Local variables array chứa tham số và local variables theo slot. Với instance method, slot đầu tiên thường dành cho `this`; các slot tiếp theo dành cho tham số. Static method không có `this`.

Một số điểm ở mức bytecode:

- Primitive và reference đều được biểu diễn trong local variable slots.
- `long` và `double` chiếm hai slot liên tiếp trong mô hình JVMS.
- Compiler có thể tái sử dụng slot cho các local có lifetime không chồng nhau.
- Khi JIT biên dịch, local có thể nằm trong CPU register, được tính lại hoặc bị loại bỏ nếu không còn cần thiết.

Vì vậy, local variable trong sơ đồ frame là trạng thái logic, không bảo đảm có một ô RAM riêng cho từng biến trong mã máy đã tối ưu.

### 2.2. Operand stack

Bytecode là máy stack-based: nhiều lệnh lấy toán hạng từ operand stack, thực hiện thao tác rồi đẩy kết quả trở lại. Ví dụ, phép cộng số nguyên có thể dùng các lệnh `iload`, `iadd`, `istore`.

Đọc bytecode:

```bash
javap -c -p Example
```

Output giúp quan sát các thao tác load/store và operand stack ở mức bytecode. JIT có thể chuyển các thao tác này thành register operations hoặc mã máy khác; operand stack không nhất thiết tồn tại như một stack vật lý trong code đã biên dịch.

### 2.3. PC register

Mỗi JVM thread có PC register theo mô hình JVMS. Khi thực thi phương thức Java, PC biểu diễn vị trí lệnh bytecode đang được thực hiện hoặc vị trí tương ứng. Khi thread thực thi native method, giá trị PC theo JVMS không được định nghĩa theo cùng cách.

PC register không phải biến Java có thể đọc trực tiếp. Nó là một phần trạng thái thực thi mà JVM quản lý.

### 2.4. Frame được đẩy và lấy ra như thế nào?

```mermaid
sequenceDiagram
    participant A as Thread
    participant S as JVM stack
    A->>S: gọi main()
    S->>S: push frame main
    A->>S: main gọi process()
    S->>S: push frame process
    A->>S: process gọi parse()
    S->>S: push frame parse
    A->>S: parse trả về
    S->>S: pop frame parse
    A->>S: process trả về
    S->>S: pop frame process
```

Frame được tạo và hủy theo lời gọi phương thức trong cùng thread. Việc push/pop frame không phải context switch giữa hai thread.

## 3. Stack logic và stack vật lý không hoàn toàn giống nhau

JVMS định nghĩa cách chương trình Java được quan sát ở mức trừu tượng. JVM cụ thể được quyền chọn cách triển khai miễn giữ đúng ngữ nghĩa. Trên HotSpot, cách biểu diễn stack còn phụ thuộc phương thức đang chạy bằng interpreter, C1 hay C2.

### 3.1. Interpreter frame và compiled frame

Interpreter cần lưu trạng thái để thực thi từng bytecode. Compiled code thường dùng CPU registers, stack slots và metadata để biểu diễn trạng thái. Một compiled frame có thể không giống cấu trúc frame logic mà ta vẽ trong giáo trình.

### 3.2. Inlining làm nhiều method không cần frame vật lý riêng

Nếu JIT inline một method con vào method gọi, phần thân của method con có thể được thực thi trực tiếp trong mã máy của caller. Không nhất thiết có một call/return vật lý và một frame native riêng cho method con.

Ví dụ:

```java
static int twice(int value) {
    return value * 2;
}

static int calculate(int input) {
    return twice(input) + 1;
}
```

Nếu `twice()` được inline, mã máy có thể tương đương phép nhân và cộng trong cùng đoạn compiled code. Stack trace hoặc debugger vẫn có thể hiển thị logical frame `twice()` nhờ metadata của compiler, dù không có call frame vật lý độc lập như lời gọi chưa inline.

### 3.3. Deoptimization có thể tái tạo logical frames

JIT có thể tối ưu local variables, inline method và loại bỏ một số object. Nếu giả định tối ưu không còn đúng, JVM có thể deoptimize. Runtime dùng metadata để tái tạo trạng thái Java cần thiết, bao gồm logical frames và giá trị local đã được tối ưu.

Đây là lý do stack trace của một thread không phải lúc nào cũng là bản đồ trực tiếp của native stack. Nó là góc nhìn Java mà JVM tái dựng được tại thời điểm quan sát.

## 4. JVM stack, native stack và OS thread stack

Các thuật ngữ “Java stack”, “JVM stack” và “native stack” thường bị dùng lẫn nhau, nhưng chúng mô tả các lớp khác nhau:

| Khái niệm | Ý nghĩa |
|---|---|
| JVM stack | Vùng dữ liệu logic riêng cho từng thread theo JVMS, chứa các frame Java. |
| Native method stack | Vùng hỗ trợ thực thi native method; cách tổ chức phụ thuộc JVM. |
| OS thread stack | Stack do hệ điều hành/runtime cấp cho native thread, chứa trạng thái gọi native và runtime. |
| Compiled frame | Trạng thái frame của mã máy đã biên dịch, có thể dùng register và stack slots theo ABI/implementation. |

Trên HotSpot với platform threads, Java thread thường gắn một-một với OS thread. Các Java frames được runtime quản lý trên stack thực thi của thread theo cách triển khai HotSpot; native frames và Java frames có thể cùng xuất hiện trong stack trace. JVMS không yêu cầu mọi JVM phải triển khai các vùng này thành các stack vật lý riêng biệt.

Khi Java gọi JNI/native code, thread có thể đi qua các native frames. Lỗi trong native library, stack corruption hoặc native recursion có thể ảnh hưởng đến native stack và không nhất thiết xuất hiện như một Java `StackOverflowError` theo cùng cách.

## 5. Stack overflow và giới hạn stack

Mỗi thread cần không gian stack cho các frame và native calls. Nếu lời gọi lồng nhau quá sâu hoặc stack không thể mở rộng thêm, JVM có thể ném `StackOverflowError`.

Ví dụ đệ quy không có điều kiện dừng:

```java
public class StackOverflowDemo {
    static long recurse(long value) {
        return recurse(value + 1);
    }

    public static void main(String[] args) {
        recurse(0);
    }
}
```

Chạy chương trình có thể kết thúc bằng `StackOverflowError`. Độ sâu trước khi lỗi xảy ra không phải hằng số: nó phụ thuộc JDK, compiler, stack size, frame layout, kiến trúc và cách tối ưu.

### 5.1. `-Xss` điều chỉnh stack size của platform thread

Trên HotSpot, `-Xss` đặt kích thước stack cho mỗi platform thread theo implementation:

```bash
java -Xss1m StackOverflowDemo
```

Giảm `-Xss` có thể làm lỗi xảy ra sớm hơn; tăng nó có thể cho phép call depth lớn hơn nhưng tăng memory budget cần thiết cho thread. Không nên tăng stack size chỉ để che một lỗi đệ quy không giới hạn.

`-Xss` không phải một phép đo chính xác số byte mà mọi frame đang sử dụng. Runtime có thể reserve và commit stack pages theo cách riêng; một số vùng chỉ được chạm/commit khi cần.

### 5.2. Stack exhaustion khác thread creation failure

Hai lỗi có thể bị nhầm:

- `StackOverflowError`: một thread đã vượt giới hạn stack khi thực thi.
- `OutOfMemoryError: unable to create native thread` hoặc thông báo tương tự: JVM/OS không thể tạo thêm native thread do giới hạn tài nguyên, địa chỉ bộ nhớ, OS limits hoặc native memory.

Giảm số platform threads, điều chỉnh stack size sau khi đo, kiểm tra giới hạn process/container và tìm thread leak là những hướng điều tra phù hợp với lỗi tạo thread. Tăng `-Xmx` thường không giải quyết trực tiếp native thread exhaustion.

## 6. Memory budget khi tạo nhiều platform threads

Platform thread thường cần native thread và stack tương ứng. Nếu ứng dụng tạo hàng nghìn thread, tổng memory dành cho stack có thể đáng kể ngay cả khi các thread ít hoạt động.

Ước lượng tư duy:

\[
\text{Stack reservation budget} \approx
\text{platform thread count} \times \text{configured stack size}
\]

Đây chỉ là ước lượng cho vùng stack được reserve, không phải RSS thực tế. Memory đã commit, guard pages, native thread structures, allocator overhead và cách OS quản lý địa chỉ có thể làm con số thực tế khác đi.

Ngoài stack, mỗi thread còn có:

- Native thread control structures và trạng thái scheduler.
- JVM thread structures, TLS và metadata liên quan.
- Một phần chi phí cho monitor, synchronization hoặc runtime bookkeeping.
- Working set của code và dữ liệu mà thread đang truy cập.

Vì vậy, số thread có thể tạo không chỉ phụ thuộc heap. Một ứng dụng có heap còn trống vẫn có thể không tạo được thêm platform thread.

### 6.1. Thread pool giúp giới hạn tài nguyên

Thay vì tạo một thread mới cho mỗi request, ứng dụng thường dùng executor để kiểm soát số worker và hàng đợi:

```java
ExecutorService pool = Executors.newFixedThreadPool(8);
try {
    for (Task task : tasks) {
        pool.submit(() -> process(task));
    }
} finally {
    pool.shutdown();
}
```

Số worker nên được chọn theo loại workload, số CPU khả dụng, tỷ lệ thời gian chờ I/O, latency mục tiêu và khả năng chịu tải. Một pool cố định không phải lúc nào cũng tối ưu, nhưng nó giúp đặt giới hạn rõ ràng thay vì để thread count tăng không kiểm soát.

## 7. Platform threads và virtual threads

Java platform thread thường được ánh xạ một-một với OS thread trong các JVM phổ biến. OS scheduler quyết định thread nào được chạy trên core nào. Mỗi platform thread cần native thread stack và tài nguyên OS tương ứng.

Virtual thread (được chuẩn hóa trong Java 21) là thread nhẹ do JVM quản lý. Nhiều virtual threads có thể được multiplex trên một tập nhỏ platform threads gọi là **carrier threads**.

```mermaid
flowchart TB
    subgraph V[Virtual threads]
        V1[Virtual thread A]
        V2[Virtual thread B]
        V3[Virtual thread C]
        V4[Virtual thread D]
    end
    subgraph C[Carrier platform threads]
        C1[Carrier 1]
        C2[Carrier 2]
    end
    OS[OS scheduler và CPU cores]
    V1 -. mount .-> C1
    V2 -. mount .-> C2
    V3 -. mount .-> C1
    V4 -. mount .-> C2
    C1 --> OS
    C2 --> OS
```

Virtual thread không gắn cố định với một carrier trong suốt vòng đời. Khi virtual thread thực hiện thao tác có thể park, JVM có thể unmount nó khỏi carrier để carrier chạy virtual thread khác. Khi tiếp tục, virtual thread có thể mount lên một carrier khác.

### 7.1. Stack của virtual thread

Stack của virtual thread được quản lý dưới dạng các stack chunks trên heap và có thể tăng/giảm theo nhu cầu. Nó không cần một native stack cố định dành riêng như platform thread. Vì vậy, không diễn giải `-Xss` thành dung lượng native stack được cấp riêng cho từng virtual thread; carrier platform threads vẫn có native stack của chúng.

Điều này giúp tạo số lượng lớn virtual threads cho workload có nhiều tác vụ chờ I/O. Tuy nhiên, virtual thread vẫn cần memory cho stack chunks, object, task state và các tài nguyên ứng dụng khác. Hàng triệu virtual threads không miễn phí và vẫn có thể gây memory pressure nếu mỗi task giữ nhiều dữ liệu.

### 7.2. Carrier thread và native stack

Carrier là platform thread thực thi virtual thread tại một thời điểm. Carrier vẫn cần native stack và tài nguyên OS. Số carrier thường được JVM quản lý theo scheduler và cấu hình runtime.

Một virtual thread không chiếm một carrier trong toàn bộ thời gian sống. Khi nó bị park đúng cách, carrier có thể được giải phóng để chạy tác vụ khác. Nếu virtual thread thực hiện thao tác blocking không thể unmount hoặc bị pin theo quy tắc runtime, carrier có thể bị giữ lâu hơn dự kiến.

### 7.3. Pinning và khác biệt phiên bản JDK

Trong các bản JDK đầu tiên hỗ trợ virtual threads (đặc biệt Java 21–23), một số tình huống như blocking operation bên trong `synchronized` hoặc native/foreign call có thể pin virtual thread vào carrier. Khi đó carrier không được giải phóng như trường hợp park thông thường.

JDK 24 cải thiện mạnh hành vi monitor để virtual threads có thể unmount khi bị block trong nhiều trường hợp `synchronized`; vẫn cần kiểm tra tài liệu của JDK cụ thể cho native/foreign calls và các tình huống pinning còn lại. Không áp dụng chẩn đoán pinning của Java 21 nguyên xi cho mọi phiên bản mới hơn.

JFR có thể cung cấp event liên quan virtual thread như start/end/pinned tùy JDK. Kiểm tra metadata và event list của runtime trước khi dựa vào tên event cụ thể.

## 8. Context switch là gì?

Context switch là quá trình scheduler chuyển CPU từ một execution context sang context khác. Với OS threads, hệ điều hành cần lưu trạng thái của thread đang rời CPU và khôi phục trạng thái của thread tiếp theo.

Trạng thái có thể gồm:

- Program counter hoặc instruction pointer.
- Stack pointer.
- CPU registers cần được bảo toàn.
- Trạng thái scheduling và thông tin quản lý thread.
- Một số trạng thái kiến trúc liên quan như floating-point/vector registers hoặc address-space context tùy nền tảng.

Context switch có thể xảy ra khi thread tự nhường CPU, block chờ I/O/lock/timer, bị preempt bởi scheduler hoặc kết thúc. Chi phí phụ thuộc CPU, OS, workload, cache locality và việc chuyển giữa process hay giữa các thread cùng process.

### 8.1. Voluntary và involuntary context switches

- **Voluntary context switch:** thread tự block hoặc nhường CPU, ví dụ chờ I/O, monitor, condition hoặc sleep.
- **Involuntary context switch:** scheduler preempt thread đang chạy để dành CPU cho thread khác, ví dụ hết time slice hoặc có thread ưu tiên khác cần chạy.

Các công cụ OS có thể thống kê hai nhóm này. Nhiều voluntary switches có thể phản ánh blocking/lock/I/O; nhiều involuntary switches có thể phản ánh cạnh tranh CPU hoặc oversubscription. Cần xem workload và CPU utilization trước khi kết luận.

### 8.2. Context switch có chi phí gì?

Chi phí thường đến từ nhiều thành phần:

1. **Save/restore state:** lưu và khôi phục register, stack pointer và scheduler state.
2. **Scheduler work:** chọn thread tiếp theo, cập nhật run queue và accounting.
3. **Cache locality:** thread mới có thể cần dữ liệu khác, làm mất lợi ích của cache lines đang nóng.
4. **TLB/address translation:** chuyển giữa process hoặc address-space context có thể ảnh hưởng TLB; mức ảnh hưởng phụ thuộc CPU/OS và cơ chế như PCID/ASID.
5. **Pipeline effects:** CPU có thể cần nạp lại instruction/data working set và phục hồi nhịp thực thi.
6. **Migration:** nếu thread chạy trên core khác, cache locality có thể kém hơn và dữ liệu phải được truy cập qua cache hierarchy/interconnect.

Không có một con số cố định cho chi phí context switch. Chuyển giữa hai thread cùng process thường không cần đổi address space như chuyển process, nhưng vẫn có chi phí scheduler, register state và cache effects.

## 9. Phân biệt method call, OS context switch và virtual-thread switch

Ba sự kiện này có bản chất khác nhau:

| Sự kiện | Điều xảy ra | Có bắt buộc đổi OS thread không? |
|---|---|---:|
| Method call | JVM tạo logical frame hoặc chuyển đến compiled code trong cùng thread. | Không |
| OS thread context switch | OS scheduler đổi thread đang chạy trên CPU. | Có, theo nghĩa thread thực thi trên CPU thay đổi |
| Virtual-thread unmount/mount | JVM lưu/khôi phục virtual-thread continuation trên carrier threads. | Không nhất thiết; carrier có thể tiếp tục chạy trên cùng OS thread |

Gọi một phương thức Java không phải context switch. `Thread.yield()` là gợi ý scheduler và không bảo đảm thread khác sẽ chạy. `Thread.sleep()` làm thread hiện tại tạm dừng; OS/JVM có thể lập lịch thread khác. `LockSupport.park()` và các thao tác chờ có thể park thread hoặc virtual thread theo khả năng runtime.

Với virtual threads, một tác vụ có thể nhường carrier khi park rồi tiếp tục trên carrier khác. Đây là chuyển đổi execution context do JVM quản lý; không nên đếm mỗi lần mount/unmount như một OS context switch.

## 10. Vì sao quá nhiều runnable threads làm hiệu năng giảm?

Nếu số thread runnable lớn hơn nhiều so với số CPU cores khả dụng, scheduler phải luân phiên nhiều thread trên cùng tài nguyên. Khi đó:

- Thread dành thời gian chờ trong run queue thay vì chạy.
- Context switch và scheduler overhead tăng.
- Working set của nhiều thread cạnh tranh cache.
- Lock contention có thể tăng vì nhiều thread cùng tranh một tài nguyên.
- Tail latency biến động do thời gian chờ được lập lịch.
- CPU có thể bận nhưng throughput không tăng tương ứng.

Đây là hiện tượng oversubscription. Với workload CPU-bound, tạo nhiều platform threads hơn số CPU có thể làm throughput giảm. Với workload I/O-bound, nhiều thread hơn số core có thể hữu ích vì nhiều thread thường chờ I/O; virtual threads giúp quản lý mô hình này với chi phí thấp hơn cho mỗi task.

### 10.1. CPU-bound workload

Ví dụ: tính toán mã hóa, nén, xử lý ảnh hoặc phép tính số. Thread thường xuyên runnable và tiêu thụ CPU. Số worker thường được bắt đầu quanh số CPU khả dụng rồi benchmark để điều chỉnh.

```java
int workers = Runtime.getRuntime().availableProcessors();
ExecutorService pool = Executors.newFixedThreadPool(workers);
```

Đây chỉ là điểm bắt đầu. CPU quota/container limits, SMT, GC threads và các tiến trình khác có thể làm số worker tối ưu khác đi.

### 10.2. I/O-bound workload

Ví dụ: gọi HTTP service, truy vấn database hoặc đọc file. Nhiều tác vụ dành phần lớn thời gian chờ. Virtual threads cho phép viết code blocking-style mà vẫn có thể multiplex số lượng lớn task trên một nhóm carrier threads.

```java
try (ExecutorService executor = Executors.newVirtualThreadPerTaskExecutor()) {
    for (Request request : requests) {
        executor.submit(() -> callRemoteService(request));
    }
}
```

Virtual threads không làm một phép tính CPU-bound chạy nhanh hơn số core hiện có. Chúng giảm chi phí quản lý nhiều tác vụ chờ và giúp tăng concurrency khi bottleneck là I/O, nhưng vẫn cần giới hạn tải vào database, connection pool, remote service và memory.

## 11. Blocking, parking, spinning và lock contention

Thread có thể không chạy vì nhiều lý do. Cách nó chờ ảnh hưởng đến CPU và context switching.

| Cách chờ | Hành vi khái quát | Chi phí/đánh đổi |
|---|---|---|
| Blocking I/O | Thread chờ kết quả từ thiết bị hoặc network. | Có thể nhường CPU; platform thread vẫn giữ tài nguyên thread trong lúc chờ. |
| `Thread.sleep()` | Thread tạm dừng trong khoảng thời gian yêu cầu. | Không bảo đảm chính xác thời điểm thức dậy; không tạo happens-before. |
| `Object.wait()` | Thread nhả monitor và chờ notify/timeout/interruption. | Có thể được lập lịch lại khi được đánh thức; cần kiểm tra điều kiện trong vòng lặp. |
| `LockSupport.park()` | Thread bị park cho đến khi unpark/interrupt hoặc điều kiện khác. | Thường dùng trong synchronizer và concurrent utilities. |
| Spinning | Thread lặp kiểm tra điều kiện trong khi vẫn runnable. | Tránh block trong một số tình huống ngắn nhưng tiêu thụ CPU và có thể làm tăng contention. |
| Monitor/lock contention | Thread chờ lấy khóa đang do thread khác giữ. | Có thể tạo blocking, park và context switch; cần tìm lock owner và critical section. |

Không phải mọi thao tác block đều có cùng hành vi trên platform thread và virtual thread. Với virtual threads, nhiều blocking operations được tích hợp để unmount khỏi carrier; native calls hoặc các tình huống pinning tùy phiên bản có thể làm carrier bị giữ.

## 12. Trạng thái Java thread trong thread dump

`Thread.State` có các trạng thái chính:

| Trạng thái | Ý nghĩa |
|---|---|
| `NEW` | Thread đã được tạo nhưng chưa gọi `start()`. |
| `RUNNABLE` | Thread đang chạy hoặc sẵn sàng chạy; không đồng nghĩa chắc chắn đang chiếm CPU tại đúng thời điểm dump. |
| `BLOCKED` | Thread đang chờ lấy intrinsic monitor (`synchronized`). |
| `WAITING` | Thread chờ vô thời hạn một thread/action khác, ví dụ `join()` không timeout, `wait()` hoặc `park()`. |
| `TIMED_WAITING` | Thread chờ có timeout, ví dụ `sleep()`, `wait(timeout)` hoặc `join(timeout)`. |
| `TERMINATED` | Thread đã kết thúc. |

Java state không ánh xạ một-một với mọi trạng thái kernel. Một thread `RUNNABLE` có thể đang chạy hoặc nằm trong OS run queue. Một thread `WAITING` có thể đang park. Thread dump là snapshot tại một thời điểm, nên cần nhiều dump cách nhau một khoảng ngắn để phân biệt trạng thái tạm thời và tình trạng kéo dài.

### 12.1. Lấy thread dump bằng `jcmd`

```bash
jcmd <pid> Thread.print -l
```

Hoặc:

```bash
jstack -l <pid>
```

Thread dump thường cho biết tên thread, Java state, stack trace, monitor/synchronizer mà thread đang giữ hoặc chờ, và một số thông tin runtime khác. Cú pháp/chi tiết có thể khác theo JDK; kiểm tra `jcmd <pid> help Thread.print` nếu cần.

### 12.2. Đọc thread dump theo nhóm

Khi ứng dụng chậm, phân nhóm thread:

- Nhiều thread `RUNNABLE` cùng ở một method CPU-heavy: kiểm tra CPU usage và execution samples.
- Nhiều thread `BLOCKED` chờ cùng monitor: tìm thread giữ lock và critical section.
- Nhiều thread `WAITING` tại queue/park: có thể là worker idle hoặc đang chờ task; không tự động là lỗi.
- Nhiều thread `TIMED_WAITING` trong sleep/polling: kiểm tra chu kỳ polling và khả năng tạo độ trễ.
- Nhiều thread native đang chờ I/O: kiểm tra network/database/file latency và native stack.

Không kết luận deadlock chỉ vì thấy thread `BLOCKED`. Hãy tìm chu trình lock dependency hoặc phần deadlock report của JVM.

## 13. Đo context switching và thread activity

Không có một Java API chuẩn nào cung cấp đầy đủ số OS context switch cho từng Java thread trên mọi JVM. Cần kết hợp Java diagnostics và công cụ hệ điều hành.

### 13.1. Linux

`pidstat` có thể hiển thị voluntary/involuntary context switches theo process:

```bash
pidstat -w -p <pid> 1
```

Có thể xem counters trong `/proc`:

```bash
grep -E 'voluntary_ctxt_switches|nonvoluntary_ctxt_switches' /proc/<pid>/status
```

Để đếm context switches và CPU migrations trong một khoảng đo:

```bash
perf stat -e context-switches,cpu-migrations -p <pid>
```

Để kết thúc phép đo, nhấn Ctrl+C sau khoảng thời gian mong muốn. Các lệnh phụ thuộc Linux distribution, kernel, quyền perf và công cụ được cài đặt. Counter ở cấp process không tự chỉ ra Java method nào gây chuyển đổi; cần đối chiếu với JFR và thread dump.

### 13.2. Windows

Trên Windows, Performance Monitor có thể theo dõi các counter như:

- `Process\Thread Count` để xem số thread của tiến trình.
- `Process\% Processor Time` để xem mức CPU của tiến trình.
- `Thread\Context Switches/sec` để xem tốc độ chuyển ngữ cảnh ở mức thread instance.
- `System\Context Switches/sec` để xem hoạt động toàn hệ thống.

Chọn instance đúng tiến trình/thread và ghi cùng khoảng thời gian với JFR. Tên counter có thể được bản địa hóa theo Windows locale.

### 13.3. Java Flight Recorder

JFR có thể cung cấp các event hữu ích:

| Event | Câu hỏi hỗ trợ |
|---|---|
| `jdk.ThreadStart` / `jdk.ThreadEnd` | Thread được tạo/kết thúc khi nào? |
| `jdk.ThreadPark` | Thread bị park ở đâu và trong bao lâu? |
| `jdk.JavaMonitorEnter` | Thread chờ intrinsic monitor ở đâu? |
| `jdk.ThreadSleep` | Thread sleep trong khoảng thời gian nào? |
| `jdk.ExecutionSample` | Thread thường thực thi ở stack nào khi được lấy mẫu? |
| `jdk.CPULoad` / `jdk.ThreadCPULoad` | CPU load của process/thread thay đổi thế nào nếu runtime cung cấp? |
| Virtual-thread events | Theo dõi start/end/pinning hoặc scheduler behavior nếu JDK hỗ trợ. |

Event name, field và default thresholds phụ thuộc JDK/recording profile. Dùng `jfr metadata` và `jfr summary` để xác nhận event có trong recording.

Bắt recording:

```bash
jcmd <pid> JFR.start name=thread-study settings=profile duration=60s filename=thread-study.jfr
```

Đọc tổng quan:

```bash
jfr summary thread-study.jfr
```

In các event liên quan nếu có:

```bash
jfr print --events jdk.ThreadPark,jdk.JavaMonitorEnter,jdk.ThreadSleep,jdk.ExecutionSample thread-study.jfr
```

JFR không phải bộ đếm OS context switch đầy đủ. Hãy dùng JFR để xác định Java-level blocking/parking và dùng OS counters để đo scheduling activity.

## 14. Quy trình điều tra context-switch overhead

Khi nghi ngờ ứng dụng mất hiệu năng do quá nhiều thread hoặc context switches:

1. **Ghi baseline:** số thread, CPU usage, throughput, latency và số context switches trong cùng cửa sổ.
2. **Lấy thread dump nhiều lần:** xác định thread runnable, blocked, waiting và stack lặp lại.
3. **Thu JFR:** tìm park, monitor contention, sleep, execution samples và thread start/end.
4. **Đo OS counters:** phân biệt voluntary/involuntary switches và CPU migrations.
5. **Kiểm tra oversubscription:** so số runnable workers với CPU quota/cores khả dụng.
6. **Tìm lock contention:** xác định lock owner, độ dài critical section và tần suất tranh chấp.
7. **Phân loại workload:** CPU-bound, I/O-bound hay mixed; kiểm tra thời gian chờ so với thời gian chạy.
8. **Thử thay đổi nhỏ:** giới hạn worker, thay polling bằng blocking queue, rút ngắn critical section hoặc dùng virtual threads cho tác vụ I/O phù hợp.
9. **Đo lại cùng workload:** so throughput, p95/p99 latency, CPU, context switches và memory.

Một số dấu hiệu và giả thuyết:

| Dấu hiệu | Giả thuyết cần kiểm tra |
|---|---|
| Context switches tăng mạnh, CPU cao, throughput không tăng | Quá nhiều runnable threads/oversubscription hoặc lock contention. |
| Voluntary switches cao, CPU thấp | Nhiều thread đang chờ I/O, lock, queue hoặc timer; có thể là bình thường. |
| Involuntary switches cao | Cạnh tranh CPU, time slicing hoặc scheduler preemption tăng. |
| Nhiều thread `BLOCKED` trên cùng monitor | Critical section dài hoặc lock dùng chung quá nóng. |
| Thread count tăng liên tục | Thread leak, tạo thread theo request hoặc executor không được giới hạn. |
| Nhiều virtual threads nhưng ít carrier hoạt động | Có thể phần lớn task đang chờ; kiểm tra I/O và queue, không chỉ nhìn tổng số thread. |
| Carrier bị giữ trong native/synchronized blocking | Kiểm tra pinning và hành vi theo phiên bản JDK. |

Các dấu hiệu này chỉ tạo giả thuyết. Context switch count cao không tự chứng minh đó là bottleneck; phải xem CPU, latency, throughput và stack evidence.

## 15. Bài thực hành: so sánh platform threads và virtual threads

Mục tiêu là quan sát khác biệt giữa số task, số thread nền tảng, thời gian chờ và context-switch activity. Thực hành dùng Java 21 trở lên để có virtual threads chuẩn.

### 15.1. Tạo workload chờ I/O giả lập

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class ThreadModelDemo {
    static void handle(int id) {
        try {
            Thread.sleep(5_000 + (id % 3));
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
        }
    }

    static void runPlatform(int tasks) throws InterruptedException {
        try (ExecutorService executor = Executors.newFixedThreadPool(100)) {
            for (int i = 0; i < tasks; i++) {
                int id = i;
                executor.submit(() -> handle(id));
            }
        }
    }

    static void runVirtual(int tasks) throws InterruptedException {
        try (ExecutorService executor = Executors.newVirtualThreadPerTaskExecutor()) {
            for (int i = 0; i < tasks; i++) {
                int id = i;
                executor.submit(() -> handle(id));
            }
        }
    }

    public static void main(String[] args) throws InterruptedException {
        int tasks = 300;
        runPlatform(tasks);
        runVirtual(tasks);
    }
}
```

Đây là workload sleep giả lập, không phải benchmark I/O thực. Với 300 task, pool platform có 100 worker nên cần nhiều đợt thực thi; virtual-thread executor tạo một virtual thread cho mỗi task. Thời gian chờ đủ dài để attach và chụp thread dump ở từng giai đoạn. Mục tiêu là quan sát số task và thread; khi chạy thực tế cần giới hạn tải và tránh tạo quá nhiều task giữ memory.

### 15.2. Quan sát thread count và stack

Trong lúc chương trình chạy, lấy PID và dùng:

```bash
jcmd <pid> Thread.print -l
```

Ghi số platform threads, carrier threads và virtual threads mà runtime hiển thị. Cách thread dump trình bày virtual threads thay đổi theo JDK; kiểm tra hỗ trợ của bản đang dùng.

### 15.3. Đo OS context switches

Trên Linux, dùng `pidstat -w -p <pid> 1` hoặc `perf stat` trong cùng cửa sổ workload. Trên Windows, dùng Performance Monitor. So sánh platform pool với virtual thread executor, nhưng giữ nguyên số task, thời gian chờ và tài nguyên hệ thống.

### 15.4. Thử workload CPU-bound

Thay lệnh `Thread.sleep(5_000 + (id % 3))` trong `handle()` bằng phép tính CPU có kết quả được sử dụng. So sánh throughput khi số worker gần số CPU khả dụng và khi tạo nhiều worker hơn đáng kể.

Virtual threads không tạo thêm CPU cores. Với workload CPU-bound, quá nhiều runnable virtual threads vẫn phải tranh carrier threads và CPU; lợi thế chính của virtual threads nằm ở quản lý nhiều tác vụ có thời gian chờ.

### 15.5. Bảng kết quả cần ghi

| Chỉ số | Platform thread pool | Virtual thread per task |
|---|---|---|
| Số task hoàn thành | Đo thực tế | Đo thực tế |
| Peak platform/carrier threads | Đo bằng thread dump/JMX | Đo bằng thread dump/JMX |
| Tổng Java threads hiển thị | Ghi theo runtime | Ghi theo runtime |
| Context switches/sec | Đo bằng OS tool | Đo bằng OS tool |
| CPU utilization | Đo bằng OS/JFR | Đo bằng OS/JFR |
| p95/p99 latency | Đo từ workload | Đo từ workload |
| Memory footprint | Đo heap/native/thread count | Đo heap/native/thread count |

Không suy luận rằng virtual threads luôn nhanh hơn chỉ từ một lần chạy. Kết quả phụ thuộc workload, JDK, scheduler, I/O provider, memory footprint và giới hạn dịch vụ bên ngoài.

## 16. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| Mỗi method call là một context switch. | Method call tạo frame trong cùng thread; context switch đổi execution context đang chạy trên CPU. |
| JVM stack luôn là một vùng RAM độc lập với OS stack. | JVMS mô tả stack logic; cách HotSpot triển khai platform thread có thể dùng native thread stack cho Java/native frames. |
| Mỗi biến local luôn có một ô stack vật lý. | JIT có thể giữ local trong register, inline method hoặc loại bỏ biến. |
| `RUNNABLE` nghĩa là thread đang chiếm CPU. | Nó có thể đang chạy hoặc sẵn sàng chạy; thread dump không cho biết chính xác scheduler state của OS. |
| `-Xss` là giới hạn memory tổng của tiến trình. | Nó điều chỉnh stack size của platform thread theo JVM; còn nhiều nguồn native memory khác. |
| Tăng `-Xss` luôn sửa được `StackOverflowError`. | Nó có thể cho phép depth lớn hơn nhưng tăng memory; cần sửa recursion hoặc frame growth nếu không hợp lý. |
| Virtual thread có một native stack cố định như platform thread. | Stack chunks của virtual thread được quản lý trên heap; carrier vẫn là platform thread có native stack. |
| Mỗi virtual-thread mount/unmount là một OS context switch. | JVM có thể đổi virtual thread trên cùng carrier mà không đổi OS thread. |
| Virtual threads làm CPU-bound code nhanh hơn. | Chúng giúp scale nhiều tác vụ chờ; throughput CPU-bound vẫn bị giới hạn bởi cores và carrier scheduling. |
| Context switch count cao luôn là nguyên nhân gốc. | Nó là một tín hiệu; cần correlation với CPU, latency, lock, blocking và workload. |
| `Thread.sleep()` tạo happens-before. | Sleep không tạo quan hệ happens-before; nó chỉ làm thread tạm dừng. |

## 17. Checklist thiết kế và chẩn đoán thread

Khi chọn mô hình thread hoặc điều tra hiệu năng, hãy kiểm tra:

1. Workload chủ yếu CPU-bound, I/O-bound hay mixed?
2. Số platform threads có bị tạo không giới hạn không?
3. `-Xss` và native memory budget có phù hợp với thread count không?
4. Stack trace có đệ quy sâu hoặc native recursion bất thường không?
5. Nhiều thread có tranh cùng monitor/lock hoặc queue không?
6. Thread dump có được chụp nhiều lần để thấy trạng thái kéo dài không?
7. JFR có event park, monitor enter, execution sample và thread lifecycle cần thiết không?
8. OS counters cho thấy voluntary/involuntary context switches và CPU migrations ra sao?
9. Nếu dùng virtual threads, có carrier pinning hoặc blocking operation không unmount được không?
10. Sau khi thay đổi worker count hoặc thread model, throughput, p95/p99, CPU và memory có cải thiện không?

## 18. Tự kiểm tra

**Tình huống 1:** Một thread gọi `calculate()`, rồi `calculate()` gọi `parse()`. Có xảy ra context switch không?

**Gợi ý:** Không nhất thiết. JVM tạo frame cho các lời gọi trong cùng thread; context switch chỉ xảy ra nếu scheduler chuyển CPU sang execution context khác.

**Tình huống 2:** Thread dump hiển thị một thread ở trạng thái `RUNNABLE`. Có thể kết luận nó đang chạy trên core không?

**Gợi ý:** Không. `RUNNABLE` gồm cả đang chạy và sẵn sàng chạy; cần thêm OS scheduling/CPU evidence.

**Tình huống 3:** Ứng dụng có 3.000 platform threads, `-Xss1m`, nhưng heap chỉ dùng 40%. Vì sao vẫn có thể không tạo thêm thread?

**Gợi ý:** Mỗi platform thread cần native thread/stack và tài nguyên OS. Native memory, address space, process limits hoặc container limits có thể cạn trước heap.

**Tình huống 4:** Một virtual thread bị park khi chờ socket. Điều gì có thể xảy ra với carrier?

**Gợi ý:** Nếu thao tác được runtime hỗ trợ unmount, virtual thread có thể nhường carrier để carrier chạy virtual thread khác.

**Tình huống 5:** Một ứng dụng CPU-bound tăng worker từ 8 lên 200 và throughput giảm. Giả thuyết nào cần kiểm tra?

**Gợi ý:** Oversubscription, context switching, cache contention, lock contention và số CPU cores/quota khả dụng.

**Tình huống 6:** `StackOverflowError` xảy ra trong một phương thức đệ quy. Có nên chỉ tăng `-Xss` không?

**Gợi ý:** Trước tiên kiểm tra điều kiện dừng và độ sâu đệ quy. Tăng stack chỉ phù hợp nếu depth hợp lệ và memory budget cho phép.

**Tình huống 7:** OS context-switch counter tăng nhưng JFR không có nhiều `ThreadPark`. Điều đó có chứng minh JFR sai không?

**Gợi ý:** Không. OS counter đếm scheduling switches ở cấp hệ điều hành; JFR ghi Java-level events theo profile và có thể không phản ánh mọi preemption.

## Kết luận

Mỗi thread có trạng thái thực thi riêng gồm PC và JVM stack logic với các frame cho lời gọi phương thức. Cách HotSpot biểu diễn frame thay đổi giữa interpreter và compiled code; inlining và deoptimization khiến stack trace Java không phải bản sao trực tiếp của native stack. Platform threads thường gắn với OS threads và cần native stack, trong khi virtual threads dùng stack chunks trên heap và được multiplex trên carrier threads. Context switch của OS có chi phí lưu/khôi phục trạng thái, scheduler và cache locality; virtual-thread mount/unmount là cơ chế JVM khác và không phải lúc nào cũng đổi OS thread. Muốn giảm overhead, hãy xác định workload, tránh oversubscription, giới hạn tài nguyên thread, rút ngắn contention và đối chiếu thread dump/JFR với OS counters cùng metrics ứng dụng.
