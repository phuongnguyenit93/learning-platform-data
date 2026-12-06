# Lưu trạng thái stack và ảnh hưởng đến tiêu thụ bộ nhớ

Luồng ảo (virtual thread) cho phép một ứng dụng Java duy trì số lượng lớn tác vụ đồng thời mà không cần tạo một platform thread riêng cho từng tác vụ. Cơ chế này thay đổi cách JVM lưu trạng thái thực thi: stack của virtual thread được biểu diễn bằng các stack chunk trên Java heap, có thể tăng hoặc giảm theo nhu cầu. Khi virtual thread tạm dừng tại một thao tác blocking mà JVM có thể unmount, trạng thái stack được giữ lại để thread tiếp tục sau đó trên một carrier thread phù hợp.

Cách lưu này giúp tránh việc dành trước một native stack cố định cho từng virtual thread, nhưng không làm virtual thread miễn phí về bộ nhớ. Một virtual thread đang parked vẫn cần giữ trạng thái để tiếp tục; stack frame có thể giữ reference tới object; ThreadLocal và dữ liệu gắn với request có thể làm tăng heap; và số lượng lớn tác vụ đang chờ vẫn có thể gây áp lực GC hoặc OutOfMemoryError.

Bài học giải thích cách stack chunk được dùng khi mount/unmount, vì sao trạng thái stack còn tồn tại trong lúc chờ, cách reference trong frame ảnh hưởng tới reachability, sự khác nhau giữa heap và native memory, cùng phương pháp đo bằng thread dump, JFR, heap dump và Native Memory Tracking.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Mô tả cách virtual thread sử dụng continuation và stack chunk để lưu trạng thái thực thi.
2. Phân biệt stack của virtual thread với native stack của platform/carrier thread.
3. Giải thích mount, unmount, park và resume.
4. Phân tích vì sao virtual thread đang chờ vẫn có thể giữ một lượng heap đáng kể.
5. Nhận diện reference trong stack frame có thể giữ object sống qua điểm blocking.
6. Phân biệt stack memory, ThreadLocal state, task context và application payload.
7. Hiểu tác động của số lượng virtual thread đồng thời lên heap, GC và native memory.
8. Sử dụng thread dump, JFR, heap dump và Native Memory Tracking để quan sát.
9. Thiết kế code giảm dữ liệu sống lâu trong stack và tránh ThreadLocal quá lớn.
10. Lập kế hoạch kiểm thử bộ nhớ với số lượng virtual thread và workload đại diện.

## 1. Kiến trúc bộ nhớ của virtual thread

### 1.1. Platform thread và virtual thread

Platform thread là abstraction gắn với một native operating-system thread. JVM thường cần một native stack cho mỗi platform thread. Bộ nhớ stack này nằm trong native memory, có giới hạn và cách cấp phát phụ thuộc JVM, hệ điều hành và cấu hình như `-Xss`.

Virtual thread là đối tượng `Thread` được JVM quản lý và lập lịch trên một tập platform thread được gọi là carrier thread. Nhiều virtual thread có thể dùng luân phiên một số lượng carrier thread nhỏ hơn.

~~~text
Ứng dụng Java
  Virtual thread A ----\
  Virtual thread B -----+----> Scheduler ----> Carrier 1 (platform thread)
  Virtual thread C -----+                    \-> Carrier 2 (platform thread)
  Virtual thread D ----/                     \-> Carrier 3 (platform thread)
~~~

Virtual thread không giữ độc quyền một carrier trong toàn bộ vòng đời. Khi đang chạy, nó được mount lên carrier. Khi đến một điểm blocking có thể unmount, nó nhường carrier để scheduler có thể chạy virtual thread khác.

### 1.2. Vì sao không cấp native stack cố định cho mỗi virtual thread?

Nếu mỗi tác vụ đồng thời phải có một platform thread và một native stack riêng, bộ nhớ native sẽ tăng theo số thread. Native stack thường được đặt trước một vùng địa chỉ và có thể commit thêm theo cách triển khai của JVM/OS.

Virtual thread dùng stack chunk trên Java heap. Stack có thể tăng theo độ sâu lời gọi và giảm khi các frame được trả về. Vì stack chunk là object thuộc heap, chúng được quản lý bởi garbage collector và có thể được thu hồi khi không còn reachable.

Điều này giúp giảm chi phí native stack cho từng tác vụ, nhưng heap vẫn phải chứa trạng thái của các virtual thread đang tồn tại.

### 1.3. Continuation và stack chunk

JVM biểu diễn trạng thái thực thi của virtual thread bằng continuation. Continuation giữ khả năng tạm dừng và tiếp tục một chuỗi thực thi. Stack của continuation được lưu trong các stack chunk trên heap.

Một stack chunk chứa trạng thái frame cần thiết để tiếp tục thực thi. JVM có thể cấp thêm chunk khi stack sâu hơn và thu hồi hoặc tái sử dụng phần stack khi frame kết thúc, tùy cách triển khai.

Không nên dựa vào kích thước chunk, layout object hoặc tên class nội bộ cố định. Đây là chi tiết triển khai của JVM và có thể thay đổi giữa các phiên bản.

### 1.4. Stack chunk không phải object ứng dụng thông thường

Stack chunk là cấu trúc runtime do JVM quản lý. Ứng dụng không tạo hoặc chỉnh sửa trực tiếp chunk, cũng không nên phụ thuộc vào class nội bộ để tính bộ nhớ.

Từ góc nhìn vận hành, điều cần quan sát là:

- Số virtual thread đang sống và đang parked.
- Độ sâu call stack và số frame còn hoạt động.
- Các reference còn live trong frame.
- Dữ liệu gắn với ThreadLocal hoặc task context.
- Heap occupancy, allocation rate và GC pause.
- Số carrier/platform thread và native stack tương ứng.

## 2. Mount, unmount, park và resume

### 2.1. Mount lên carrier

Khi scheduler chọn một virtual thread để chạy, JVM mount nó lên một carrier thread. Carrier thực thi bytecode của virtual thread.

~~~text
Virtual thread A: READY
       |
       v
Scheduler chọn A
       |
       v
A được mount lên Carrier 1
       |
       v
A thực thi Java code
~~~

Trong lúc mounted, virtual thread sử dụng tài nguyên thực thi của carrier. Carrier là platform thread nên vẫn có native stack và các tài nguyên OS tương ứng.

### 2.2. Unmount khi blocking

Khi virtual thread gọi một thao tác blocking mà JVM có thể hỗ trợ unmount, virtual thread có thể park và nhường carrier. Trạng thái continuation/stack được giữ trong heap để có thể tiếp tục sau này.

~~~text
Virtual thread A đang chạy trên Carrier 1
       |
       v
A chờ I/O hoặc một thao tác blocking hỗ trợ
       |
       v
JVM lưu trạng thái stack và unmount A
       |
       +----> Carrier 1 được scheduler dùng cho thread khác
       |
       v
A ở trạng thái PARKED
~~~

Không phải mọi lời gọi blocking trong mọi thư viện đều chắc chắn unmount. Native/foreign call hoặc một số trường hợp pinning theo phiên bản JDK có thể giữ virtual thread gắn với carrier. Hành vi cụ thể cần được kiểm tra theo JDK đang chạy.

### 2.3. Resume và mount lại

Khi sự kiện chờ hoàn tất, virtual thread trở nên runnable. Scheduler có thể mount nó lên một carrier khác, khôi phục trạng thái continuation và tiếp tục từ vị trí đã tạm dừng.

~~~text
Virtual thread A: PARKED
       |
       v
Sự kiện chờ hoàn tất
       |
       v
A trở thành RUNNABLE
       |
       v
Scheduler chọn carrier khả dụng
       |
       v
A được mount và tiếp tục
~~~

Carrier sau khi resume có thể khác carrier trước khi park. Vì vậy, không được dựa vào thread-local state của carrier để lưu dữ liệu nghiệp vụ của virtual thread.

### 2.4. Park không đồng nghĩa với kết thúc

Một virtual thread parked vẫn là thread đang sống. Nó vẫn giữ trạng thái để tiếp tục và có thể còn reference tới dữ liệu ứng dụng.

Nếu một server có hàng trăm nghìn request đang chờ, mỗi virtual thread có thể giữ:

- Stack chunk của các frame đang hoạt động.
- Request context và các object còn được tham chiếu.
- ThreadLocal values.
- Closure hoặc task state.
- Các resource handle như channel, future hoặc object quản lý timeout.

Vì thế, "không chiếm carrier" không đồng nghĩa "không chiếm heap".

### 2.5. Hoàn tất và thu hồi trạng thái

Khi virtual thread kết thúc, continuation stack không còn cần cho việc resume. Các stack chunk và object liên quan trở thành ứng viên thu hồi khi không còn reference giữ chúng.

Nếu ứng dụng giữ reference tới Thread, Future, task result, listener hoặc context sau khi công việc hoàn tất, những object khác vẫn có thể còn reachable. Cần phân biệt vòng đời của thread với vòng đời của object ứng dụng được thread tham chiếu.

## 3. Stack tăng, giảm và độ sâu lời gọi

### 3.1. Stack phát triển theo nhu cầu

Stack của virtual thread không phải một native stack có kích thước cố định dành riêng cho mỗi thread. JVM lưu frame trong stack chunk và có thể cấp thêm dung lượng khi call depth tăng.

~~~java
void handle(Request request) {
    validate(request);
    loadProfile(request);
    calculateResponse(request);
    writeResponse(request);
}
~~~

Mỗi lời gọi có thể thêm frame vào stack. Một call chain sâu hoặc recursion lớn làm tăng trạng thái stack cần giữ.

### 3.2. Stack giảm khi frame kết thúc

Khi method return, frame không còn cần cho việc tiếp tục thực thi. Stack có thể giảm hoặc các chunk có thể được tái sử dụng/thu hồi theo chính sách runtime.

Điều này khác với việc giữ một vùng stack native lớn cố định cho mỗi platform thread. Tuy nhiên, không nên giả định mọi byte của chunk được trả ngay cho hệ điều hành sau mỗi lần return.

### 3.3. Recursion sâu vẫn có rủi ro

Virtual thread không có stack vô hạn. Đệ quy sâu, call chain bất thường hoặc dữ liệu đầu vào tạo ra nhiều frame có thể dẫn đến stack overflow hoặc tăng heap pressure.

~~~java
int recurse(int depth) {
    if (depth == 0) {
        return 0;
    }
    return 1 + recurse(depth - 1);
}
~~~

Nếu độ sâu phụ thuộc dữ liệu bên ngoài, hãy đặt giới hạn hoặc chuyển thuật toán sang dạng lặp/stack tường minh khi phù hợp. Không dùng khả năng tăng stack chunk làm lý do bỏ qua giới hạn recursion.

### 3.4. -Xss và stack của virtual thread

`-Xss` chủ yếu cấu hình kích thước stack cho platform thread, bao gồm carrier thread. Stack chunk của virtual thread được lưu trên Java heap và không được điều khiển như một native stack riêng cho từng virtual thread.

Do đó, tăng `-Xss` không phải cách chung để cấp thêm stack cho virtual thread. Nếu gặp `StackOverflowError`, hãy kiểm tra call depth, recursion và phiên bản JVM; nếu gặp heap pressure, kiểm tra số virtual thread đang sống và trạng thái stack được giữ.

## 4. Reference trong stack frame và reachability

### 4.1. Stack frame có thể giữ object sống

Một frame có thể chứa reference tới object mà code sẽ sử dụng sau khi resume. Nếu virtual thread park khi reference đó còn live, object có thể tiếp tục reachable thông qua trạng thái stack.

Ví dụ:

~~~java
void handleRequest() throws Exception {
    byte[] body = readWholeRequest();
    waitForRemoteService();
    sendBody(body);
}
~~~

Trong thời gian chờ remote service, `body` vẫn cần cho lời gọi `sendBody`. Vì vậy reference tới array có thể được giữ trong trạng thái stack của virtual thread. Nếu nhiều request lớn cùng chờ, các array đó có thể chiếm phần đáng kể của heap.

### 4.2. Biến local không phải lúc nào cũng được giữ đến hết method

JVM/JIT có thể phân tích liveness và loại bỏ reference không còn được sử dụng. Không phải mọi biến local từng xuất hiện trong source code đều được giữ trong stack chunk suốt thời gian method còn chạy.

Điều quan trọng là reference còn live tại điểm suspension và cần cho phần thực thi tiếp theo. Nếu một object không còn được sử dụng, compiler/runtime có thể không cần giữ reference đó, dù source scope của biến chưa kết thúc.

### 4.3. Rút ngắn thời gian sống của dữ liệu lớn

Có thể chia method thành các bước nhỏ để dữ liệu lớn không còn live khi thread bước vào thời gian chờ:

~~~java
void handleRequest() throws InterruptedException {
    RequestMetadata metadata = parseMetadata(readHeader());
    processMetadata(metadata);

    waitForRemoteService();
    writeResponse();
}
~~~

Nếu payload lớn chỉ cần cho bước xử lý trước khi chờ, hãy hoàn tất bước đó trong method riêng hoặc scope riêng để reference không còn live qua điểm blocking.

Đừng chỉ gán biến bằng null với kỳ vọng chắc chắn giảm heap; tối ưu liveness phụ thuộc compiler và cách code được sử dụng. Thiết kế scope và ownership rõ ràng thường dễ reasoning hơn.

### 4.4. Không giữ payload khi chỉ cần metadata

Một request có thể chứa payload lớn nhưng phần code đang chờ chỉ cần request ID hoặc trạng thái nhỏ. Hãy tách metadata khỏi payload, xử lý/stream payload sớm hoặc lưu ở nơi phù hợp rồi giữ một handle nhỏ.

~~~java
String requestId = request.id();
processPayload(request.bodyStream());
awaitResult(requestId);
~~~

Ví dụ này chỉ phù hợp khi payload đã được xử lý trước khi chờ. Nếu logic cần payload sau đó, hãy dùng streaming hoặc chunking để kiểm soát phần dữ liệu còn live.

## 5. Các thành phần bộ nhớ của một ứng dụng dùng virtual thread

### 5.1. Java heap

Heap chứa các object do ứng dụng và runtime tạo ra, bao gồm:

- Object đại diện cho virtual thread và task state.
- Stack chunk lưu trạng thái continuation.
- ThreadLocal map và giá trị gắn với virtual thread.
- Request context, closure, future và object được frame tham chiếu.
- Buffer, payload, collection và object nghiệp vụ.

Các stack chunk trên heap được garbage collector quản lý. Khi virtual thread còn parked và reachable, các chunk cần cho resume không thể bị thu hồi.

### 5.2. Native memory

Native memory vẫn được sử dụng cho:

- Carrier/platform thread và native stack của chúng.
- JVM runtime structures.
- Native library, direct buffer và các vùng native khác.
- Thread scheduler và hạ tầng hệ điều hành.

Số carrier thường nhỏ hơn nhiều so với số virtual thread, vì vậy số native stack không tăng theo từng virtual thread đang sống. Tuy nhiên, carrier count và cấu hình stack của platform thread vẫn ảnh hưởng native memory.

### 5.3. Không quy toàn bộ bộ nhớ về stack

Một virtual thread có thể giữ ít stack nhưng tham chiếu một object graph lớn. Ngược lại, một call chain sâu có thể giữ nhiều stack state dù payload ứng dụng nhỏ.

Khi điều tra, cần tách:

| Thành phần | Nơi tiêu thụ chính | Yếu tố ảnh hưởng |
|---|---|---|
| Stack chunk | Java heap | Call depth, frame còn live, số VT đang sống |
| Thread object/task state | Java heap | Số VT, task metadata, scheduler state |
| ThreadLocal values | Java heap | Số VT có value, kích thước value, thời gian sống |
| Request payload/context | Java heap hoặc native/direct memory | Số request đang hoạt động, buffering, retention |
| Carrier native stack | Native memory | Số carrier và cấu hình platform thread |
| Direct/native buffer | Native memory | Số lượng, capacity, vòng đời buffer |

### 5.4. Mô hình ước lượng định tính

Có thể dùng mô hình sau để xác định các biến cần đo:

~~~text
Heap pressure
  ~= virtual-thread objects
   + live stack chunks
   + ThreadLocal/context values
   + task/closure objects
   + application objects còn reachable

Native memory
  ~= carrier/platform thread stacks
   + JVM native structures
   + direct/native buffers
   + native libraries
~~~

Đây là mô hình phân tích, không phải công thức sizing chính xác. Không có một số byte cố định cho mỗi virtual thread áp dụng cho mọi JDK và mọi workload.

## 6. Tác động của số lượng virtual thread đang parked

### 6.1. Số thread đồng thời khác số carrier

Một ứng dụng có thể tạo nhiều virtual thread hơn số carrier. Khi phần lớn thread đang chờ I/O hoặc synchronization có thể unmount, số carrier cần thiết có thể thấp hơn số task đồng thời.

Nhưng nếu tất cả virtual thread giữ payload lớn trong stack hoặc ThreadLocal, heap vẫn tăng theo số thread đang sống và dữ liệu còn reachable.

### 6.2. Ví dụ nhiều request cùng chờ

Giả sử mỗi request:

1. Đọc toàn bộ payload vào một byte array.
2. Gọi dịch vụ bên ngoài và chờ.
3. Sau khi nhận phản hồi, mới xử lý payload.

Khi hàng chục nghìn request cùng chờ, mỗi virtual thread có thể giữ array và stack state của request. Carrier được giải phóng để chạy thread khác, nhưng payload vẫn nằm trong heap.

Triệu chứng có thể là:

- Heap occupancy tăng trong lúc throughput không tăng tương ứng.
- GC chạy thường xuyên hơn.
- Live set sau GC tăng theo số request đang chờ.
- Tail latency tăng do GC hoặc allocation pressure.
- OOME dù số carrier/platform thread khá thấp.

### 6.3. Giới hạn tài nguyên nghiệp vụ

Virtual thread giúp biểu diễn concurrency với chi phí thread thấp hơn, nhưng không làm dịch vụ bên ngoài có thêm capacity.

Nếu database chỉ cho phép một số kết nối giới hạn, hãy giới hạn số request đồng thời tới database bằng connection pool hoặc semaphore. Nếu không, ứng dụng có thể tạo rất nhiều virtual thread cùng chờ permit, đồng thời giữ context và payload trong heap.

~~~java
private final Semaphore databaseSlots = new Semaphore(40);

void queryDatabase() throws InterruptedException {
    databaseSlots.acquire();
    try {
        runQuery();
    } finally {
        databaseSlots.release();
    }
}
~~~

Semaphore giới hạn số truy cập database đồng thời. Số virtual thread chờ permit vẫn có thể lớn, vì vậy hãy kiểm soát dữ liệu mà chúng giữ trong lúc chờ.

### 6.4. Virtual thread per task, không phải virtual thread pool

Thông thường, tạo một virtual thread cho mỗi task là mô hình phù hợp. Không cần pool virtual thread để tái sử dụng thread như cách thường làm với platform thread.

Hãy giới hạn tài nguyên thực sự cần giới hạn: database connections, API rate, file descriptors, memory buffer hoặc CPU-heavy workload. Pooling virtual thread thường làm mất lợi ích của mô hình task-per-thread và có thể làm phức tạp quản lý trạng thái.

## 7. ThreadLocal và context retention

### 7.1. ThreadLocal gắn với từng virtual thread

Một ThreadLocal value được lưu theo thread. Nếu mỗi request chạy trong một virtual thread riêng và mỗi thread tạo một giá trị ThreadLocal lớn, số lượng value có thể tăng theo số request đang sống.

~~~java
static final ThreadLocal<byte[]> SCRATCH =
        ThreadLocal.withInitial(() -> new byte[1024 * 1024]);
~~~

Nếu nhiều virtual thread cùng truy cập ThreadLocal này, mỗi thread có thể giữ một array riêng. Giá trị 1 MiB trong ví dụ chỉ để minh họa; kích thước thực tế phụ thuộc ứng dụng.

### 7.2. Dọn dữ liệu khi không còn cần

Nếu ThreadLocal chứa dữ liệu lớn hoặc gắn với resource, hãy dọn sau khi sử dụng:

~~~java
try {
    CONTEXT.set(createContext());
    handleRequest();
} finally {
    CONTEXT.remove();
}
~~~

Virtual thread thường kết thúc sau task, nhưng trong thời gian thread còn sống hoặc parked, ThreadLocal value vẫn có thể được giữ. `remove()` giúp kết thúc vòng đời sớm khi phù hợp.

### 7.3. Không dùng ThreadLocal như cache toàn cục

ThreadLocal phù hợp với trạng thái gắn với một luồng thực thi. Với virtual thread per task, nó không còn mang đặc tính tái sử dụng lâu dài của worker pool platform thread.

Nếu cần cache chia sẻ, dùng cấu trúc cache có giới hạn và chính sách eviction. Nếu cần context bất biến theo phạm vi lời gọi, xem xét API context theo scope mà JDK/framework hỗ trợ, đồng thời kiểm tra phiên bản và trạng thái hỗ trợ.

### 7.4. InheritableThreadLocal và context propagation

InheritableThreadLocal có thể truyền giá trị từ thread cha sang thread con. Nếu tạo nhiều virtual thread và mỗi thread nhận context lớn, dữ liệu có thể bị nhân bản hoặc giữ lâu hơn dự kiến tùy cách value được chia sẻ/copy.

Không nên lưu object graph lớn trong inherited context. Chỉ truyền thông tin cần thiết và hiểu rõ value là chia sẻ reference hay được tạo mới.

## 8. Stack memory, pinning và carrier occupancy

### 8.1. Stack được giữ không có nghĩa carrier bị giữ

Một virtual thread có thể unmount và vẫn giữ stack chunk trên heap. Carrier sau đó có thể chạy virtual thread khác.

Đây là khác biệt quan trọng giữa stack state và carrier occupancy: stack state vẫn tồn tại để resume, còn carrier được tái sử dụng.

### 8.2. Pinning

Trong một số trường hợp, virtual thread không thể unmount khỏi carrier tại điểm blocking. Khi đó virtual thread bị pinned và carrier tiếp tục bị chiếm dụng.

Native/foreign calls và một số đường gọi phụ thuộc runtime có thể gây pinning. Cơ chế pinning và các trường hợp monitor đã thay đổi giữa các phiên bản JDK; ví dụ, JDK 24 cải thiện khả năng unmount khi blocking bên trong synchronized. Hãy kiểm tra phiên bản thực tế thay vì mặc định mọi synchronized block đều pin virtual thread.

Pinning chủ yếu ảnh hưởng khả năng tái sử dụng carrier và concurrency. Nó không đồng nghĩa stack chunk biến thành một native stack riêng cho mỗi virtual thread.

### 8.3. Quan sát pinning

JFR có các event liên quan vòng đời và pinning của virtual thread trên các JDK hỗ trợ, chẳng hạn event `jdk.VirtualThreadPinned`. Có thể dùng recording để xác định stack trace và thời điểm virtual thread bị pin.

~~~bash
jcmd PID JFR.start name=vt settings=profile duration=60s filename=virtual-threads.jfr
jfr summary virtual-threads.jfr
~~~

Tên event, cấu hình và mức chi tiết phụ thuộc phiên bản JDK. Hãy kiểm tra event metadata của recording trước khi kết luận không có pinning.

## 9. Đo và quan sát bộ nhớ của virtual thread

### 9.1. Thread dump cho virtual thread

Có thể yêu cầu JVM ghi thread dump ra file:

~~~bash
jcmd PID Thread.dump_to_file -format=json virtual-threads.json
~~~

Định dạng JSON hữu ích khi có số lượng virtual thread lớn. Kiểm tra:

- Số virtual thread đang sống.
- Trạng thái RUNNABLE, WAITING hoặc PARKED.
- Stack trace của các nhóm thread có cùng call path.
- Những frame giữ trạng thái trong lúc chờ.
- Thread nào bị pinned hoặc đang chạy lâu.

Thread dump là snapshot tại một thời điểm. Nó không cho biết trực tiếp kích thước stack chunk hay retained size của object được tham chiếu.

### 9.2. JFR cho vòng đời và hoạt động thread

JFR có thể ghi event liên quan virtual thread start/end, pinning, scheduling và allocation tùy JDK/configuration.

Dùng recording để trả lời:

- Virtual thread được tạo với tốc độ nào?
- Bao nhiêu thread đang hoạt động hoặc kết thúc?
- Có nhóm thread bị pin không?
- Thời gian chờ và scheduling có bất thường không?
- Allocation rate có tăng theo concurrency không?

JFR giúp tìm xu hướng và stack trace, nhưng không thay thế heap dump khi cần biết object nào đang giữ heap.

### 9.3. Heap summary và histogram

Có thể xem heap summary:

~~~bash
jcmd PID GC.heap_info
~~~

Có thể lấy class histogram:

~~~bash
jcmd PID GC.class_histogram
~~~

Histogram cho số lượng và shallow size theo class. Nó có thể giúp phát hiện số lượng lớn ThreadLocal value, request object, byte array hoặc cấu trúc runtime. Histogram không trực tiếp cho biết retained size của từng object graph.

Một số lệnh chẩn đoán có thể gây pause hoặc overhead đáng kể. Hãy cân nhắc môi trường và thời điểm chạy.

### 9.4. Heap dump và retained object graph

Heap dump hữu ích khi heap sau GC tăng. Dùng công cụ phân tích heap để xem:

- Virtual thread hoặc task object nào còn reachable.
- Stack/continuation-related objects nào đang giữ trạng thái.
- ThreadLocal values nào chiếm nhiều heap.
- Request context hoặc payload nào còn được tham chiếu.
- Đường đi từ GC root tới các array/object lớn.
- Object nào có retained size lớn và vì sao chưa thể thu hồi.

Không phụ thuộc vào tên class nội bộ của stack chunk. Tên và layout có thể thay đổi giữa các bản HotSpot.

### 9.5. Native Memory Tracking

Nếu Native Memory Tracking (NMT) đã được bật khi khởi động JVM, có thể xem tổng quan native memory:

~~~bash
jcmd PID VM.native_memory summary
~~~

NMT hỗ trợ xem native memory của thread, code cache, class metadata và các nhóm runtime khác. Carrier/platform thread có native stack; stack chunk của virtual thread nằm trên Java heap nên cần xem heap metrics và heap dump để đánh giá.

NMT không thay thế heap analysis và không phải mọi native allocation đều được NMT theo dõi trong mọi cấu hình.

## 10. Phân biệt heap pressure và native memory pressure

| Triệu chứng | Vùng cần điều tra | Dữ liệu nên xem |
|---|---|---|
| Heap sau GC tăng theo số request đang chờ | Stack chunk, ThreadLocal, payload và context | GC log, heap dump, dominator tree |
| Native memory tăng theo số carrier | Native stack và thread runtime | NMT, thread count, JVM flags |
| Nhiều virtual thread parked, heap ổn định | Có thể chỉ là trạng thái chờ nhẹ | Thread dump, JFR |
| Ít carrier nhưng heap OOME | Nhiều VT giữ object graph lớn | Heap histogram, heap dump |
| Carrier bị chiếm dụng trong lúc blocking | Pinning hoặc blocking path không unmount | JFR virtual thread pinned, thread dump |
| Allocation rate cao nhưng live set thấp | Object churn ngắn hạn | JFR allocation, GC log |

Không kết luận bộ nhớ stack là nguyên nhân chỉ từ số virtual thread. Hãy xem heap retained bởi stack và các object mà stack tham chiếu.

## 11. Thực hành: một request giữ payload qua điểm blocking

### 11.1. Mẫu có thể giữ payload lớn

~~~java
void handle(Request request) throws Exception {
    byte[] body = request.readAllBytes();

    RemoteResult result = remoteService.submitAndWait();
    responseWriter.write(body, result);
}
~~~

Trong lúc `submitAndWait()` chờ, `body` vẫn cần cho phần code sau đó. Nếu virtual thread unmount, stack state và reference cần thiết được giữ để tiếp tục. Nhiều request đồng thời có thể giữ nhiều array lớn.

### 11.2. Streaming và xử lý theo chunk

~~~java
void handle(Request request) throws Exception {
    try (InputStream input = request.openBodyStream()) {
        byte[] buffer = new byte[64 * 1024];
        int length;

        while ((length = input.read(buffer)) >= 0) {
            processChunk(buffer, length);
        }
    }

    RemoteResult result = remoteService.submitAndWait();
    responseWriter.writeResult(result);
}
~~~

Ví dụ này xử lý payload trước khi chờ remote service. Buffer có kích thước giới hạn và không cần giữ toàn bộ body trong một array lớn.

Nếu nghiệp vụ cần payload sau khi chờ, có thể ghi vào file/object storage hoặc một backing store phù hợp, rồi giữ handle nhỏ thay vì giữ toàn bộ byte array trong stack state.

### 11.3. Không giữ context lớn trong ThreadLocal

~~~java
void handle(Request request) {
    REQUEST_CONTEXT.set(buildLargeContext(request));
    try {
        process(request);
        awaitCompletion();
    } finally {
        REQUEST_CONTEXT.remove();
    }
}
~~~

`remove()` chỉ giải phóng tham chiếu ThreadLocal khi không còn reference khác. Nếu `process()` hoặc task khác lưu context ở nơi khác, object graph vẫn có thể sống.

Hãy xác định context thực sự cần thiết trong thời gian chờ và chỉ giữ phần dữ liệu tối thiểu.

## 12. Quy trình điều tra heap tăng khi dùng virtual thread

### Bước 1: Xác định số virtual thread đang sống

Lấy thread dump JSON hoặc quan sát JFR. Phân biệt thread đang chạy, đang parked và đã kết thúc.

### Bước 2: Tìm nhóm thread có cùng stack trace

Nhiều thread cùng parked tại một API có thể cho biết ứng dụng đang chờ một dependency. Xác định chúng giữ request payload hoặc context nào.

### Bước 3: So sánh heap trước và sau GC

Nếu heap occupancy sau GC tăng theo concurrency, có thể object graph đang được giữ bởi virtual thread, ThreadLocal, queue hoặc task registry.

Nếu allocation rate tăng nhưng live set ổn định, vấn đề có thể là allocation churn thay vì retention.

### Bước 4: Lấy histogram và heap dump

Tìm class có shallow size lớn, sau đó dùng dominator tree và path to GC roots để xác định object nào giữ heap.

### Bước 5: Kiểm tra local reference và ThreadLocal

Tìm payload, buffer, request context hoặc resource được giữ qua điểm blocking. Kiểm tra ThreadLocal có tạo một value lớn cho mỗi virtual thread hay không.

### Bước 6: Kiểm tra carrier và pinning

Dùng JFR event pinning và thread dump để xác định virtual thread có giữ carrier khi blocking không. Phân biệt vấn đề carrier starvation với heap retention.

### Bước 7: Thay đổi một yếu tố và đo lại

Thử streaming, chunking, rút ngắn lifetime của local reference, giới hạn concurrency tới dependency hoặc dọn ThreadLocal. So sánh heap after GC, allocation rate, p95/p99 latency và số thread parked.

## 13. Tuning và thiết kế bộ nhớ

### 13.1. Đặt giới hạn cho dữ liệu, không chỉ thread

Virtual thread làm chi phí thread thấp hơn, nhưng không làm payload, buffer hay connection trở nên miễn phí.

Đặt giới hạn cho:

- Request body và kích thước message.
- Số buffer lớn đang hoạt động.
- Số thao tác database đồng thời.
- Số request gọi API bên ngoài đồng thời.
- Queue capacity và thời gian chờ.
- Số tác vụ giữ kết quả hoặc context lâu dài.

### 13.2. Giảm dữ liệu sống qua thời gian chờ

Nếu một method giữ object lớn rồi block, hãy xem có thể:

- Xử lý dữ liệu trước khi chờ.
- Chuyển sang streaming/chunking.
- Lưu dữ liệu ở backing store và chỉ giữ handle.
- Tách method để kết thúc scope của reference không còn cần.
- Giữ metadata nhỏ thay vì giữ toàn bộ request.
- Xóa ThreadLocal sau khi sử dụng.

### 13.3. Dùng heap sizing dựa trên live set

Stack chunk và object liên quan virtual thread dùng Java heap. Nếu số virtual thread parked lớn, cần tính phần heap dành cho trạng thái đó cùng payload/context.

Không tăng `-Xmx` ngay khi thấy OOME. Trước tiên xác định heap bị giữ bởi stack, ThreadLocal, payload, queue hay leak. Heap lớn hơn có thể trì hoãn lỗi nếu ứng dụng giữ object vô hạn.

### 13.4. Tuning carrier và native stack

Số carrier và native stack ảnh hưởng native memory cùng khả năng thực thi song song. Không tăng carrier count chỉ vì số virtual thread lớn. Hãy đo CPU utilization, blocking, pinning và throughput.

`-Xss` tác động platform/carrier thread stack; không phải tham số trực tiếp để tăng stack chunk của virtual thread.

## 14. Những nhầm lẫn cần tránh

1. **Cho rằng mỗi virtual thread có một native stack riêng.** Trạng thái stack của virtual thread được lưu bằng stack chunk trên Java heap.
2. **Cho rằng virtual thread parked không tiêu thụ bộ nhớ.** Nó vẫn giữ stack state và các object còn reachable.
3. **Cho rằng số virtual thread bằng số carrier.** Nhiều virtual thread có thể dùng luân phiên một tập carrier nhỏ hơn.
4. **Cho rằng stack chunk có kích thước cố định cho mọi thread.** Stack phát triển theo call depth và cách triển khai JVM.
5. **Cho rằng stack chunk được thu hồi ngay khi thread park.** Nó phải được giữ để resume.
6. **Cho rằng mọi biến local đều được giữ trong stack chunk.** JVM có thể loại bỏ reference không còn live; chỉ các reference cần cho thực thi tiếp theo mới phải được bảo toàn.
7. **Cho rằng stack memory là toàn bộ chi phí của virtual thread.** ThreadLocal, task object, payload và context có thể lớn hơn stack.
8. **Cho rằng -Xss tăng stack chunk của virtual thread.** Đây chủ yếu là cấu hình native stack cho platform/carrier thread.
9. **Cho rằng virtual thread không thể StackOverflowError.** Recursion sâu và call chain lớn vẫn có thể vượt giới hạn.
10. **Cho rằng ThreadLocal rẻ vì virtual thread nhẹ.** Một value lớn cho mỗi virtual thread có thể làm heap tăng nhanh.
11. **Cho rằng queue đã publish object thì producer có thể tiếp tục mutate tự do.** Mutation sau handoff cần protocol đồng bộ riêng.
12. **Cho rằng ít carrier nghĩa là ít heap.** Số virtual thread đang sống và object graph chúng giữ mới quyết định phần heap này.
13. **Cho rằng mọi blocking operation đều unmount.** Một số native/foreign/runtime-specific path có thể pin virtual thread tùy JDK.
14. **Cho rằng pinning và stack retention là cùng một vấn đề.** Pinning giữ carrier; stack retention giữ trạng thái và reference trên heap.
15. **Cho rằng thread dump cho biết chính xác số byte stack chunk.** Thread dump cho stack trace và trạng thái, không phải retained-size report.
16. **Cho rằng NMT hiển thị toàn bộ bộ nhớ stack của virtual thread.** Stack chunk nằm trên heap; NMT chủ yếu theo dõi native memory.
17. **Cho rằng tăng -Xmx luôn sửa được OOME.** Nếu virtual thread giữ payload hoặc ThreadLocal không giới hạn, tăng heap chỉ trì hoãn lỗi.
18. **Cho rằng virtual thread pool là cách bắt buộc để kiểm soát concurrency.** Nên giới hạn tài nguyên nghiệp vụ và dùng task-per-virtual-thread khi phù hợp.

## Kết luận

Virtual thread lưu trạng thái thực thi bằng continuation stack chunk trên Java heap. Khi được mount, nó chạy trên carrier platform thread; khi gặp điểm blocking có thể unmount, trạng thái stack được giữ để thread tiếp tục sau đó, trong khi carrier được tái sử dụng. Stack chunk có thể tăng và giảm theo nhu cầu, nhưng virtual thread parked vẫn tiêu thụ heap nếu còn giữ stack state, ThreadLocal values hoặc object graph của request.

Khi đánh giá bộ nhớ, hãy tách Java heap khỏi native memory. Stack chunk, thread state, ThreadLocal và payload nằm trên heap; native stack gắn với carrier/platform thread và các cấu trúc JVM/native khác. `-Xss` không phải cách trực tiếp để tăng stack chunk của virtual thread.

Nếu heap tăng khi có nhiều virtual thread chờ, hãy kết hợp thread dump, JFR, heap histogram và heap dump để tìm frame, ThreadLocal hoặc task đang giữ object lớn. Streaming, chunking, giảm lifetime của reference, giới hạn tài nguyên dependency và dọn context giúp kiểm soát live set. Mục tiêu là giữ trạng thái cần thiết để resume nhưng không giữ dữ liệu lớn lâu hơn vòng đời nghiệp vụ cần thiết.
