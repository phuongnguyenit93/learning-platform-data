# Pinning và khác biệt khi dùng synchronized giữa các phiên bản JDK

Virtual thread cho phép ứng dụng Java tạo rất nhiều luồng logic với chi phí thấp hơn đáng kể so với việc tạo một platform thread cho mỗi tác vụ. Khi một virtual thread chờ ở một thao tác blocking được JVM hỗ trợ, runtime thường có thể **unmount** virtual thread khỏi platform thread đang mang nó (carrier thread). Carrier được giải phóng để chạy virtual thread khác trong lúc tác vụ trước chờ I/O, timer hoặc tín hiệu.

**Pinning** xảy ra khi virtual thread không thể unmount khỏi carrier trong một khoảng thời gian. Carrier vẫn bị giữ bởi virtual thread đó, kể cả khi virtual thread đang chờ. Nếu nhiều virtual thread cùng pin và chờ, số carrier khả dụng giảm; ứng dụng có thể mất lợi ích về khả năng mở rộng mà virtual thread mang lại.

Một thay đổi quan trọng xuất hiện ở JDK 24: JEP 491 cho phép virtual thread unmount khi bị block trong synchronized method/block hoặc khi chờ lấy monitor. Trên JDK 21–23, blocking trong những tình huống này có thể pin virtual thread vào carrier. Từ JDK 24, monitor không còn là nguyên nhân pinning theo cách đó. Tuy nhiên, khi virtual thread thực thi native method hoặc foreign function, carrier vẫn có thể bị giữ cho tới khi lời gọi native kết thúc.

Bài học này thuộc chương **Luồng ảo** của module RUNTIME_JVM_RUNTIME. Nội dung tập trung vào cơ chế mount/unmount, pinning trước và sau JDK 24, cách chẩn đoán và cách thiết kế code để giữ khả năng mở rộng.

## 1. Virtual thread, carrier thread và mount/unmount

### 1.1 Virtual thread không phải một OS thread riêng

Virtual thread là đối tượng Thread do JVM quản lý. JVM lập lịch virtual thread lên các platform thread, thường được gọi là **carrier threads**. Carrier thread là OS thread thực sự được hệ điều hành lập lịch.

Mô hình khái quát:

~~~text
Application tasks
   |       |       |
   v       v       v
Virtual thread 1  Virtual thread 2  Virtual thread 3
          \          |          /
           \         |         /
            JVM virtual-thread scheduler
                    |
          Carrier platform threads
                    |
               OS scheduler
~~~

Một carrier có thể lần lượt chạy nhiều virtual thread. Virtual thread không gắn vĩnh viễn với một carrier; nó có thể được mount khi bắt đầu chạy và unmount khi chờ ở một thao tác mà JVM có thể quản lý.

### 1.2 Mount và unmount

- **Mount:** JVM gắn virtual thread vào một carrier để thực thi Java code.
- **Unmount:** JVM lưu trạng thái tiếp tục của virtual thread và giải phóng carrier để chạy virtual thread khác.
- **Remount:** khi điều kiện chờ được đáp ứng, scheduler có thể mount virtual thread lên một carrier để tiếp tục.

Ví dụ, một virtual thread thực hiện socket read có thể phải chờ dữ liệu. Với API I/O được tích hợp với virtual-thread scheduler, JVM có thể unmount virtual thread trong lúc chờ. Khi dữ liệu sẵn sàng, virtual thread được lập lịch chạy tiếp.

Điều này khác với platform thread truyền thống: nếu platform thread chặn trong I/O, OS thread thường bị giữ trong trạng thái chờ. Virtual thread cho phép JVM tách trạng thái chờ của tác vụ khỏi carrier trong nhiều tình huống.

### 1.3 Scheduler và carrier pool

Trong HotSpot, virtual-thread scheduler thường được triển khai dựa trên ForkJoinPool. Số carrier song song và cách scheduler hoạt động chịu ảnh hưởng của cấu hình JVM và runtime. Carrier pool không phải một thread pool mà ứng dụng cần tự quản lý cho từng request.

Virtual thread phù hợp với workload có nhiều tác vụ đồng thời nhưng phần lớn thời gian chờ I/O hoặc tài nguyên. Chúng không làm CPU-bound computation chạy nhanh hơn một cách tự động. Nếu tạo hàng triệu virtual thread để chạy phép tính nặng liên tục, giới hạn CPU vẫn là số lõi và năng lực xử lý của máy.

## 2. Pinning là gì?

Pinning là trạng thái virtual thread không thể unmount khỏi carrier tại thời điểm cần chờ. Khi virtual thread bị pin, carrier tương ứng vẫn bị chiếm dụng cho đến khi virtual thread có thể tiếp tục và rời khỏi vùng gây pin.

Pinning không làm chương trình sai về mặt ngữ nghĩa. Nó chủ yếu ảnh hưởng khả năng mở rộng: carrier bị giữ bởi tác vụ đang chờ, khiến scheduler có ít carrier hơn để chạy các virtual thread khác.

### 2.1 Điều gì xảy ra khi không pin?

~~~mermaid
sequenceDiagram
    participant VT as Virtual thread
    participant S as Scheduler
    participant C as Carrier
    participant IO as I/O system

    S->>C: Mount VT lên carrier
    VT->>IO: Thực hiện socket read
    IO-->>VT: Chưa có dữ liệu, cần chờ
    VT->>S: Unmount và park
    Note over C: Carrier được giải phóng
    S->>C: Mount virtual thread khác
    IO-->>S: Dữ liệu đã sẵn sàng
    S->>C: Remount VT để tiếp tục
~~~

Trong trường hợp unmount thành công, carrier có thể tiếp tục phục vụ công việc khác trong khi virtual thread đang chờ.

### 2.2 Điều gì xảy ra khi bị pin?

~~~mermaid
sequenceDiagram
    participant VT as Virtual thread
    participant C as Carrier
    participant IO as Native/blocking operation
    participant S as Scheduler

    S->>C: Mount VT lên carrier
    VT->>IO: Gọi thao tác có thể block
    Note over VT,C: VT bị pin; không thể unmount
    IO-->>VT: Hoàn tất sau một khoảng chờ
    VT->>C: Tiếp tục rồi thoát vùng pin
    C->>S: Carrier trở lại scheduler
~~~

Khi nhiều virtual thread bị pin đồng thời, các carrier có thể bị giữ hết. Những virtual thread khác phải chờ carrier dù bản thân chúng chỉ cần chạy một đoạn Java code ngắn.

### 2.3 Pinning khác với monitor contention

Monitor contention xảy ra khi một thread muốn vào synchronized region nhưng monitor đang do thread khác giữ. Pinning là vấn đề gắn với khả năng virtual thread unmount khỏi carrier.

Hai vấn đề có thể cùng xuất hiện, nhưng không giống nhau:

- Monitor contention có thể làm thread phải chờ lock và giảm throughput do critical section bị tuần tự hóa.
- Pinning làm carrier bị giữ trong lúc virtual thread chờ, khiến các tác vụ khác khó được chạy.

JDK 24 giảm pinning liên quan monitor, nhưng không biến monitor thành lock không tranh chấp. Nếu một thread giữ monitor trong thời gian dài, các thread khác vẫn phải chờ monitor.

## 3. Vì sao synchronized từng gây pinning?

### 3.1 Hành vi trên JDK 21–23

Virtual threads được chuẩn hóa trong JDK 21. Trên JDK 21, 22 và 23, virtual thread có thể bị pin khi nó block trong một synchronized method hoặc synchronized block, hoặc khi phải chờ để lấy monitor. Trong các tình huống này, JVM không thể unmount virtual thread khỏi carrier theo cách triển khai khi đó.

Điều kiện quan trọng là virtual thread phải thực sự cần chờ trong lúc nằm trong vùng synchronized hoặc đang chờ monitor. Chỉ đi vào synchronized rồi thực hiện vài phép tính ngắn, không block, không có nghĩa carrier bị pin trong toàn bộ thời gian method.

Ví dụ:

~~~java
final class RemoteCache {
    private final Object lock = new Object();
    private final RemoteClient client;

    RemoteCache(RemoteClient client) {
        this.client = client;
    }

    Response load(String key) throws IOException {
        synchronized (lock) {
            // Có thể block khi chờ network response.
            return client.fetch(key);
        }
    }
}
~~~

Nếu fetch thực hiện blocking I/O được hỗ trợ bởi virtual-thread runtime, nhưng virtual thread đang giữ monitor, trên JDK 21–23 nó có thể bị pin vào carrier trong thời gian chờ. Nếu rất nhiều request cùng đi qua đường code này, carrier pool có thể bị chiếm dụng.

### 3.2 Chờ lấy monitor cũng có thể pin

Giả sử virtual thread A giữ monitor và bị block. Virtual thread B chạy tới cùng synchronized block và phải chờ A nhả monitor. Trên JDK 21–23, việc chờ monitor cũng có thể làm B bị pin. Vì vậy một critical section giữ monitor lâu có thể làm nhiều carrier bị chiếm dụng: một carrier cho thread đang giữ monitor và các carrier khác cho thread đang chờ monitor.

### 3.3 synchronized không tự động gây pinning

Các trường hợp sau không nên bị đánh đồng:

| Tình huống | Trên JDK 21–23 |
|---|---|
| Vào synchronized, cập nhật vài field rồi thoát ngay | Không có pinning chỉ vì dùng synchronized; thread không bị block trong vùng đó. |
| Gọi Thread.sleep() khi đang giữ monitor | Virtual thread bị pin trong thời gian block. |
| Chờ I/O có thể unmount khi đang giữ monitor | Virtual thread có thể bị pin do đang trong synchronized region. |
| Chờ lấy monitor do thread khác đang giữ | Virtual thread có thể bị pin khi chờ monitor. |
| Block ngoài synchronized ở API hỗ trợ virtual thread | Thường có thể unmount nếu không có nguyên nhân pinning khác. |

Pinning là thuộc tính của một tình huống thực thi, không phải nhãn cố định của method chỉ vì method có từ khóa synchronized.

## 4. JDK 24 và JEP 491: synchronized không còn pin virtual thread

### 4.1 Thay đổi chính

JEP 491, **Synchronize Virtual Threads without Pinning**, được đưa vào JDK 24. JVM thay đổi cách quản lý monitor để virtual thread có thể unmount khi:

- Đang thực thi bên trong synchronized method hoặc synchronized block và gặp thao tác blocking.
- Đang chờ để acquire một monitor đang được thread khác giữ.

JVM vẫn bảo toàn monitor ownership và semantics của synchronized khi virtual thread unmount rồi remount. Virtual thread có thể tiếp tục sở hữu monitor trong lúc không được mount trên carrier. Carrier được giải phóng để scheduler sử dụng cho virtual thread khác.

### 4.2 Monitor ownership vẫn được giữ

Unmount không có nghĩa virtual thread nhả monitor. Nếu virtual thread A đang giữ monitor rồi block, monitor vẫn thuộc về A. Thread B muốn vào cùng synchronized region vẫn phải chờ A nhả monitor.

Khác biệt nằm ở carrier:

- Trước JDK 24, A có thể giữ cả monitor lẫn carrier khi block.
- Từ JDK 24, A có thể giữ monitor nhưng unmount khỏi carrier khi block.
- B vẫn chờ monitor, nhưng JVM có thể unmount B trong lúc chờ, giải phóng carrier của B.

Vì vậy JEP 491 giải quyết pinning do monitor; nó không làm critical section chạy song song và không loại bỏ lock contention.

### 4.3 Ví dụ trước và sau JDK 24

~~~java
final class ReportService {
    private final Object lock = new Object();
    private final RemoteClient client;
    private Report cached;

    ReportService(RemoteClient client) {
        this.client = client;
    }

    Report refresh() throws IOException {
        synchronized (lock) {
            cached = client.fetchReport();
            return cached;
        }
    }
}
~~~

| Runtime | Hành vi khi fetchReport block trong synchronized |
|---|---|
| JDK 21–23 | Virtual thread có thể bị pin vào carrier cho tới khi blocking operation hoàn tất. |
| JDK 24 trở lên | Virtual thread có thể unmount dù vẫn giữ monitor; carrier có thể chạy virtual thread khác. |

Code có thể giữ nguyên giữa hai phiên bản và vẫn đúng về monitor semantics. Tuy nhiên, hiệu năng và khả năng mở rộng dưới tải có thể khác nhau.

### 4.4 Không nên hiểu JEP 491 là loại bỏ mọi pinning

JEP 491 loại bỏ nguồn pinning lớn liên quan tới monitor. Virtual thread vẫn có thể bị pin khi thực thi native code, chẳng hạn native method hoặc foreign function call. Cần tiếp tục kiểm tra các ranh giới native trong ứng dụng.

## 5. Những trường hợp vẫn có thể pin sau JDK 24

### 5.1 Native methods

Khi virtual thread đang thực thi native method, JVM không thể tùy ý lưu trạng thái continuation và unmount nó giữa chừng như khi block ở một API Java được hỗ trợ. Carrier thường phải ở lại gắn với virtual thread cho tới khi native call trả về.

Ví dụ:

~~~java
final class NativeLibrary {
    static native int readFromDevice();
}

int read() {
    // Native method có thể block trong thư viện native.
    return NativeLibrary.readFromDevice();
}
~~~

Nếu native method mất nhiều thời gian chờ thiết bị hoặc I/O, carrier bị giữ. Trên JDK 24, JEP 491 không loại bỏ giới hạn này.

### 5.2 Foreign Function & Memory API

Foreign Function & Memory (FFM) API cho phép Java gọi native function qua downcall handle. Trong khi thực thi foreign function, virtual thread có thể bị pin cho tới khi lời gọi native kết thúc.

~~~java
// Minh họa: gọi native function thông qua FFM downcall handle.
int result = (int) nativeHandle.invokeExact(argument);
~~~

Đoạn code chỉ minh họa điểm gọi; cách tạo Linker, FunctionDescriptor và MethodHandle phụ thuộc chữ ký native thực tế. Nếu native function có thể block lâu, hãy xem đây là ranh giới có nguy cơ giữ carrier.

### 5.3 Native code gọi ngược vào Java

Một số thư viện native gọi callback Java trong lúc native frame vẫn còn hoạt động. Cấu trúc call stack và trạng thái native có thể làm virtual thread không thể unmount như một đường Java blocking thông thường. Cần kiểm tra toàn bộ thời gian native call và callback, không chỉ nhìn method Java được gọi sau cùng.

### 5.4 Pinning khác với CPU-bound execution

Một virtual thread chạy phép tính CPU-bound liên tục vẫn chiếm carrier vì nó đang chạy, nhưng đó không nhất thiết là pinning. Pinning nói về việc không thể unmount khi cần nhường carrier. CPU-bound task có thể làm carrier bận do không có điểm chờ; native call hoặc monitor blocking có thể giữ carrier trong khi tác vụ đang chờ.

Phân biệt hai trường hợp giúp chọn giải pháp đúng: giới hạn concurrency cho CPU-bound work, còn pinning cần tìm đường blocking không thể unmount.

## 6. Tác động của pinning tới khả năng mở rộng

### 6.1 Carrier starvation

Giả sử scheduler có một số lượng carrier hữu hạn. Nếu nhiều virtual thread cùng bị pin khi chờ I/O hoặc monitor, carrier pool có thể không còn carrier rảnh để chạy virtual thread khác.

Ví dụ một dịch vụ nhận hàng nghìn request:

1. Mỗi request chạy trong một virtual thread.
2. Nhiều request đi vào synchronized region.
3. Mỗi request gọi một API blocking trong khi giữ monitor.
4. Trên JDK 21–23, các virtual thread có thể pin carrier.
5. Carrier bị giữ trong lúc request chờ; request mới khó được chạy dù chúng chỉ cần một đoạn Java ngắn.

Đây là lý do một ứng dụng có thể tạo rất nhiều virtual thread nhưng không đạt khả năng mở rộng như kỳ vọng.

### 6.2 Pinning có thể làm tăng latency mà không làm CPU cao

Khi carrier bị giữ bởi virtual thread đang chờ, CPU có thể không sử dụng hết. Những request khác vẫn bị trì hoãn vì thiếu carrier để chạy. Do đó, CPU utilization thấp không loại trừ carrier starvation.

Hãy quan sát đồng thời:

- Số virtual thread đang runnable, parked và pinned.
- Carrier thread activity.
- Thời gian chờ I/O, lock và native call.
- Request queue depth, throughput và p95/p99 latency.
- Sự kiện JFR về virtual thread pinning.

### 6.3 Monitor contention vẫn tồn tại trên JDK 24

JDK 24 cho phép virtual thread unmount trong lúc chờ monitor, nhưng monitor vẫn là khóa độc quyền. Nếu một thread giữ monitor trong 500 ms vì gọi remote service, các thread khác muốn vào vùng đó vẫn phải chờ 500 ms hoặc lâu hơn.

JEP 491 giải phóng carrier trong lúc chờ; nó không làm critical section ngắn hơn, không tăng tính song song của tài nguyên được bảo vệ và không giải quyết thiết kế khóa quá rộng.

## 7. Thiết kế code cho JDK 21–23

Nếu ứng dụng phải chạy trên JDK 21, 22 hoặc 23, hãy giảm khả năng virtual thread block trong monitor.

### 7.1 Không giữ synchronized qua I/O

Thiết kế có nguy cơ:

~~~java
synchronized (lock) {
    Response response = remoteClient.fetch();
    cache.put(response.id(), response);
}
~~~

Nếu fetch block, virtual thread có thể pin carrier. Ngoài ra, giữ lock trong suốt network call làm các thread khác chờ lâu.

Một hướng thiết kế tốt hơn là tách thao tác I/O khỏi critical section:

~~~java
Response response = remoteClient.fetch();

synchronized (lock) {
    cache.put(response.id(), response);
}
~~~

Ví dụ này chỉ đúng nếu nghiệp vụ cho phép fetch bên ngoài lock và dữ liệu vẫn được xác thực khi cập nhật. Nếu cần bảo đảm một invariant giữa việc kiểm tra và fetch, hãy thiết kế protocol rõ ràng thay vì chỉ di chuyển code ra ngoài lock một cách máy móc.

### 7.2 Dùng ReentrantLock khi cần lock có thể park

ReentrantLock dựa trên cơ chế đồng bộ của Java và có thể phối hợp với virtual thread scheduler khi thread park chờ lock. Trên JDK 21–23, đây có thể là lựa chọn khi code phải chờ trong lúc đang giữ một lock logic, nhưng cần cân nhắc semantics và luôn unlock trong finally.

~~~java
private final ReentrantLock lock = new ReentrantLock();

Response refresh() throws IOException {
    lock.lock();
    try {
        return remoteClient.fetch();
    } finally {
        lock.unlock();
    }
}
~~~

Đây chỉ là ví dụ về API lock có thể park; việc giữ ReentrantLock qua network I/O vẫn làm critical section dài và tuần tự hóa các caller. Nếu có thể, hãy tránh giữ bất kỳ lock nào qua I/O.

Không thay toàn bộ synchronized bằng ReentrantLock chỉ để né pinning. Hãy thay khi cần khả năng như timed tryLock, interruptible acquisition, fairness hoặc condition variables và hiểu rõ hợp đồng.

### 7.3 Giữ critical section ngắn

Các thao tác phù hợp bên trong synchronized thường là:

- Đọc/ghi một nhóm field nhỏ để giữ invariant.
- Cập nhật cấu trúc dữ liệu nội bộ.
- Chụp một snapshot nhỏ.
- Kiểm tra và thay đổi trạng thái trong thời gian ngắn.

Tránh thực hiện trong critical section:

- Socket/database/network I/O.
- Chờ queue, semaphore hoặc Future.
- Sleep hoặc chờ timer.
- Gọi native library có thể block.
- Gọi callback bên ngoài mà không kiểm soát được hành vi.
- Thực hiện tính toán dài không cần bảo vệ bởi monitor.

## 8. Thiết kế code cho JDK 24 trở lên

### 8.1 synchronized vẫn là lựa chọn hợp lệ

Sau JDK 24, không cần thay synchronized chỉ vì lo pinning khi virtual thread block trong monitor. JEP 491 thay đổi cách JVM quản lý monitor để virtual thread có thể unmount trong các trường hợp đó.

Hãy tiếp tục dùng synchronized nếu:

- Monitor thể hiện rõ ownership và invariant.
- Critical section nhỏ và dễ đọc.
- Không cần tính năng bổ sung của Lock API.
- Code cần tương thích rộng với các thư viện Java thông thường.

### 8.2 Vẫn tránh giữ lock qua I/O

Mặc dù JDK 24 loại bỏ pinning do synchronized, giữ monitor qua I/O vẫn có nhược điểm:

- Thread khác vẫn không thể vào critical section.
- Một request chậm có thể giữ lock lâu.
- Throughput của tài nguyên được bảo vệ vẫn bị giới hạn.
- Deadlock có thể xảy ra nếu lock order không nhất quán.
- Tail latency của các caller có thể tăng.

JEP 491 giải quyết việc giữ carrier, không biến việc giữ monitor lâu thành thiết kế tốt.

### 8.3 Không phụ thuộc JDK 24 nếu thư viện phải chạy trên JDK cũ

Nếu thư viện được phân phối cho nhiều ứng dụng chạy JDK 21–23, hãy tiếp tục thiết kế theo giới hạn của các runtime đó hoặc xác định rõ phiên bản tối thiểu. Một code path chỉ được kiểm thử trên JDK 24 có thể che giấu pinning trên JDK 21–23.

## 9. Bảng khác biệt theo phiên bản JDK

| Phiên bản | Virtual thread | Blocking trong synchronized | Native/foreign call |
|---|---|---|---|
| JDK 19–20 | Virtual threads ở giai đoạn preview; không nên xem là baseline ổn định cho ứng dụng mới. | Có thể pin khi block trong synchronized hoặc chờ monitor. | Có thể giữ carrier khi native code đang thực thi. |
| JDK 21–23 | Virtual threads đã được chuẩn hóa. | Có thể pin khi block trong synchronized method/block hoặc chờ monitor. | Vẫn có thể pin. |
| JDK 24 trở lên | Virtual threads tiếp tục được hỗ trợ; JEP 491 thay đổi monitor handling. | Không còn pin chỉ vì block trong synchronized hoặc chờ monitor. | Vẫn có thể pin khi thực thi native method/foreign function. |

Các bản cập nhật JDK có thể bổ sung thay đổi runtime khác. Khi phân tích production, xác định chính xác vendor, phiên bản update và VM flags thay vì chỉ ghi “Java 21” hoặc “Java 24”.

## 10. Chẩn đoán virtual-thread pinning

### 10.1 Java Flight Recorder

JFR có event **jdk.VirtualThreadPinned** để ghi nhận các trường hợp virtual thread bị pin trong thời gian đủ dài theo threshold của event/recording. Event thường bao gồm thông tin thread và stack trace giúp xác định vùng code liên quan.

Khởi động recording cùng ứng dụng:

~~~bash
java -XX:StartFlightRecording=filename=virtual-threads.jfr,settings=profile,duration=120s -jar service.jar
~~~

Hoặc attach vào tiến trình đang chạy:

~~~bash
jcmd <pid> JFR.start name=virtual-threads settings=profile duration=120s filename=virtual-threads.jfr
~~~

In các event pinning nếu recording có ghi:

~~~bash
jfr print --events jdk.VirtualThreadPinned virtual-threads.jfr
~~~

Trong Java Mission Control, tìm event VirtualThreadPinned và xem stack trace. Đối chiếu với các event thread park, socket I/O, native method, lock contention và request latency.

Event là công cụ quan sát theo cấu hình recording; không thấy event không chứng minh ứng dụng không pin. Kiểm tra event có được bật, threshold có phù hợp và workload có tái hiện tình huống hay không.

### 10.2 Diagnostic property trên JDK 21–23

Trên các JDK đầu tiên có virtual threads, có thể dùng:

~~~bash
java -Djdk.tracePinnedThreads=full -jar service.jar
~~~

Property này có thể in stack trace khi virtual thread bị pin trong các tình huống được runtime hỗ trợ chẩn đoán. Có thể dùng giá trị short để rút gọn output trên một số phiên bản.

Đây là cơ chế diagnostic phụ thuộc phiên bản và không nên coi là API ổn định. Trên JDK mới hơn, ưu tiên JFR và kiểm tra tài liệu/runtime hiện tại để biết property còn tác dụng ra sao. JDK 24 loại bỏ pinning do monitor, nên không còn kỳ vọng property sẽ báo các trường hợp synchronized pinning như ở JDK 21–23; native/foreign pinning vẫn cần được quan sát.

### 10.3 Thread dump

Thread dump giúp xem platform thread/carrier đang chạy hoặc bị giữ ở đâu và virtual thread nào có stack liên quan. Cách hiển thị virtual thread phụ thuộc phiên bản JDK và định dạng dump.

Có thể dùng:

~~~bash
jcmd <pid> Thread.dump_to_file -format=json threads.json
~~~

JSON thread dump trên các JDK hỗ trợ có thể giúp phân tích số lượng và trạng thái virtual thread. Đừng giả định một lệnh hoặc schema dump có mặt giống nhau trên mọi phiên bản; kiểm tra jcmd help của runtime đang chạy.

### 10.4 Phân biệt pinning với các nguyên nhân chậm khác

| Dấu hiệu | Khả năng | Cách xác minh |
|---|---|---|
| JFR có VirtualThreadPinned và stack trong synchronized trên JDK 21–23 | Pinning do monitor. | Nâng lên JDK 24+ hoặc thay đổi critical section/lock design; so sánh carrier utilization. |
| JFR có pinning trong native method | Native call giữ carrier. | Kiểm tra thư viện native, thời gian call và khả năng dùng API non-blocking/asynchronous. |
| CPU cao, carrier chạy liên tục, ít park | CPU-bound workload. | CPU profile; giới hạn parallelism cho tác vụ tính toán. |
| Nhiều thread chờ cùng monitor nhưng không có pin event | Lock contention. | Xem monitor/lock profiling; rút ngắn critical section. |
| Virtual thread parked trên I/O, carrier vẫn phục vụ tác vụ khác | Blocking đã unmount thành công. | Đối chiếu JFR và throughput; đây là hành vi mong muốn. |

## 11. Ví dụ điều tra và sửa một endpoint

Giả sử endpoint tạo một virtual thread cho mỗi request:

~~~java
try (var executor = Executors.newVirtualThreadPerTaskExecutor()) {
    server.handleRequests(request -> executor.submit(() -> service.handle(request)));
}
~~~

Service:

~~~java
final class InventoryService {
    private final Object lock = new Object();
    private final DatabaseClient database;
    private Map<String, Item> cache = new HashMap<>();

    Item find(String id) throws SQLException {
        synchronized (lock) {
            Item item = cache.get(id);
            if (item != null) {
                return item;
            }

            Item loaded = database.load(id);
            cache.put(id, loaded);
            return loaded;
        }
    }
}
~~~

### 11.1 Trên JDK 21–23

Khi cache miss, virtual thread gọi database.load() trong synchronized block. Nếu driver thực hiện blocking I/O qua đường được hỗ trợ bởi virtual-thread runtime, virtual thread vẫn có thể bị pin vì nó đang giữ monitor.

Nhiều cache miss đồng thời có thể dẫn tới:

- Một virtual thread giữ monitor trong lúc chờ database.
- Các virtual thread khác chờ cùng monitor.
- Các carrier bị pin trong các tình huống chờ monitor.
- Các request khác khó được scheduler chạy dù chúng không cần database ngay.

### 11.2 Trên JDK 24+

JEP 491 cho phép virtual thread unmount khi chờ monitor hoặc khi block trong synchronized region. Carrier được giải phóng trong khi virtual thread vẫn giữ monitor hoặc chờ monitor.

Tuy nhiên, chỉ một thread có thể vào critical section tại một thời điểm. Cache miss đầu tiên vẫn giữ lock qua database I/O; những request khác vẫn phải chờ. Latency và throughput của cache path vẫn có thể kém.

### 11.3 Thiết kế lại để không giữ lock qua I/O

Một cách tiếp cận là dùng concurrent map và computeIfAbsent nếu loader có semantics phù hợp:

~~~java
final class InventoryService {
    private final DatabaseClient database;
    private final ConcurrentMap<String, Item> cache = new ConcurrentHashMap<>();

    Item find(String id) {
        return cache.computeIfAbsent(id, key -> {
            try {
                return database.load(key);
            } catch (SQLException e) {
                throw new CompletionException(e);
            }
        });
    }
}
~~~

Đây là ví dụ thiết kế, không phải thay thế máy móc cho mọi cache. Mapping function của ConcurrentHashMap cần ngắn và không được cập nhật đệ quy cùng map theo cách vi phạm hợp đồng. Nếu database I/O kéo dài, giữ computation trong map update có thể tạo contention cho key/bin liên quan. Cần cân nhắc cache library có loading semantics, single-flight request, asynchronous loading hoặc một protocol tách I/O khỏi cập nhật state.

Một thiết kế khác:

1. Đọc cache dưới cơ chế bảo vệ ngắn.
2. Nếu miss, thực hiện database I/O ngoài lock.
3. Quay lại vùng bảo vệ ngắn để cập nhật cache.
4. Xử lý race khi nhiều request cùng tải một key, nếu nghiệp vụ yêu cầu chỉ một lần load.

Điểm quan trọng là phải định nghĩa rõ consistency, duplicate load và ownership. Tránh giữ monitor qua I/O chỉ để đơn giản hóa một đoạn code nếu điều đó làm mọi request tuần tự hóa.

## 12. Migration khi nâng cấp JDK

Khi nâng từ JDK 21–23 lên JDK 24 hoặc mới hơn:

1. Ghi nhận baseline pinning events và carrier utilization trên phiên bản cũ.
2. Kiểm tra release notes và xác nhận runtime thực sự là JDK 24+ với JEP 491.
3. Chạy lại workload đại diện; so sánh JFR VirtualThreadPinned và latency.
4. Xác định pinning còn lại trong native methods hoặc foreign function calls.
5. Giữ các tối ưu thiết kế đã giảm lock contention và thời gian giữ monitor.
6. Kiểm tra thư viện bên thứ ba có native call dài hoặc callback native hay không.
7. Đo lại p95/p99, throughput, số carrier bận và queue depth.

Không cần thay toàn bộ synchronized chỉ vì ứng dụng sử dụng virtual threads. Nếu JDK tối thiểu của ứng dụng vẫn là 21–23, cần giữ khả năng chạy tốt trên các phiên bản đó hoặc nâng baseline một cách có chủ đích.

## 13. Những hiểu lầm thường gặp

| Hiểu lầm | Cách hiểu đúng |
|---|---|
| Dùng synchronized ở bất kỳ đâu cũng pin virtual thread. | Trên JDK 21–23, pinning xảy ra khi virtual thread bị block trong synchronized hoặc chờ monitor; chỉ vào/ra vùng ngắn không tự gây pinning. |
| JDK 24 làm synchronized không còn khóa. | Monitor vẫn độc quyền và contention vẫn tồn tại; chỉ thay đổi khả năng unmount của virtual thread. |
| JDK 24 loại bỏ mọi pinning. | Native methods và foreign function calls vẫn có thể giữ carrier. |
| Pinning làm code sai. | Pinning chủ yếu ảnh hưởng scalability và carrier availability, không tự thay đổi semantics Java. |
| Virtual thread bị block luôn giữ carrier. | Nhiều blocking API được tích hợp có thể unmount virtual thread khỏi carrier. |
| CPU thấp nghĩa là virtual thread scheduler không có vấn đề. | Carrier có thể bị giữ bởi các virtual thread đang chờ/pinned, làm giảm throughput dù CPU không cao. |
| Thay synchronized bằng ReentrantLock luôn tốt hơn. | Lựa chọn phụ thuộc JDK, semantics, lock scope và profiling; JDK 24 đã loại bỏ monitor pinning. |
| JEP 491 làm việc giữ lock qua network I/O trở nên tốt. | Carrier có thể được giải phóng, nhưng lock vẫn bị giữ và các caller vẫn phải chờ. |
| JFR không có pin event nghĩa là chắc chắn không pin. | Event có thể chưa bật, threshold chưa phù hợp hoặc workload chưa tái hiện. |
| CPU-bound task cũng là pinning. | CPU-bound task giữ carrier vì đang chạy; pinning là không thể unmount khi cần chờ. |

## 14. Checklist thiết kế và vận hành

- Xác định JDK tối thiểu và JDK thực tế của production.
- Phân biệt virtual thread với carrier platform thread.
- Tìm blocking operation nằm bên trong synchronized region trên JDK 21–23.
- Không giữ monitor qua network/database I/O nếu có thể tránh.
- Trên JDK 24+, không thay synchronized chỉ vì lo monitor pinning; vẫn tối ưu lock scope và contention.
- Kiểm tra native methods và FFM downcalls vì chúng vẫn có thể giữ carrier.
- Dùng JFR VirtualThreadPinned và thread dump để xác định stack gây pin.
- Không kết luận từ CPU utilization đơn lẻ; đối chiếu carrier availability, queue depth và latency.
- Đo trước/sau trên workload có concurrency và blocking behavior đại diện.
- Giữ đúng semantics của monitor, lock ordering, cache consistency và error handling khi refactor.

## 15. Những điểm cần ghi nhớ

- Virtual thread chạy trên carrier platform thread và có thể mount/unmount khi blocking operation được JVM hỗ trợ.
- Pinning giữ virtual thread gắn với carrier trong lúc nó không thể unmount; nhiều trường hợp pin có thể làm cạn carrier khả dụng.
- Trên JDK 21–23, virtual thread có thể pin khi block trong synchronized method/block hoặc khi chờ monitor.
- JEP 491 trong JDK 24 cho phép virtual thread unmount khi block trong synchronized hoặc chờ acquire monitor, trong khi monitor ownership vẫn được giữ.
- JDK 24 không loại bỏ monitor contention: các thread khác vẫn phải chờ monitor được nhả.
- Native methods và foreign function calls vẫn có thể pin virtual thread vì JVM không thể unmount tùy ý trong khi native code đang thực thi.
- CPU-bound execution giữ carrier vì đang chạy, nhưng không đồng nghĩa với pinning.
- Trên JDK 21–23, tránh blocking khi giữ monitor; cân nhắc ReentrantLock khi cần semantics phù hợp, nhưng ưu tiên rút ngắn critical section.
- Trên JDK 24+, synchronized vẫn là lựa chọn hợp lệ; không cần thay hàng loạt chỉ để tránh monitor pinning.
- Dùng JFR event jdk.VirtualThreadPinned, diagnostic tools và thread dump để tìm nguyên nhân; kiểm tra threshold và khả năng hỗ trợ của đúng JDK.
- Đánh giá khả năng mở rộng bằng throughput, tail latency, carrier utilization và lock contention, không chỉ bằng số lượng virtual thread.
