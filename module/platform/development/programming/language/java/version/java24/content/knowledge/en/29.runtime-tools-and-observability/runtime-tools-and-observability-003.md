# Chẩn đoán bằng jcmd Thread.vthread_scheduler và Thread.vthread_pollers

## 1. Vấn đề thực tế: virtual threads rất nhiều, vậy đang nghẽn ở đâu?

Virtual threads đã là tính năng chính thức từ **JDK 21 (JEP 444)**. Chúng giúp ứng dụng Java triển khai mô hình *một thread cho mỗi tác vụ* với số lượng đồng thời lớn mà không phải tạo một platform thread cho mỗi kết nối. Tuy nhiên, một dịch vụ có hàng nghìn virtual threads chưa chắc xử lý nhanh: tác vụ có thể phải **chờ được scheduler cấp carrier thread**, đang **chờ socket I/O**, mắc kẹt trong ứng dụng, hoặc bị nghẽn CPU, database, downstream service.

Hai triệu chứng có thể trông giống nhau từ phía người dùng:

- **Yêu cầu xếp hàng để được chạy tiếp:** nhiều virtual threads đã sẵn sàng chạy nhưng scheduler chưa có đủ cơ hội thực thi chúng.
- **Yêu cầu chưa có dữ liệu mạng:** virtual threads đang chờ socket đọc/ghi; thông thường JDK có thể **unmount** chúng để giải phóng carrier thay vì tiêu tốn một OS thread cho mỗi socket.

Nếu chỉ nhìn `Thread.activeCount()`, số carrier threads hoặc log HTTP, ta khó phân biệt hai trạng thái này.

**JDK 24 bổ sung hai diagnostic commands vào `jcmd`** theo **JDK-8337199**, và chúng vẫn được tài liệu hóa trong **JDK 25, 26, 27**:

```bash
jcmd <PID> Thread.vthread_scheduler
jcmd <PID> Thread.vthread_pollers
```

- **`Thread.vthread_scheduler`:** in thông tin về **virtual-thread scheduler**, gồm mức song song mục tiêu, trạng thái worker/counters của scheduler và những *delayed task schedulers* hỗ trợ các thao tác có thời hạn.
- **`Thread.vthread_pollers`:** in các **I/O pollers** phục vụ virtual threads đang chờ hoạt động **socket/network I/O**, như poller dành cho **read** và **write**.

Cả hai được Oracle phân loại **Impact: Low** đối với HotSpot, nên thích hợp để quan sát chẩn đoán với tần suất hợp lý. **Low impact không phải zero impact**, và output là snapshot nội bộ **không phải bộ số liệu SLA được chuẩn hóa theo Java SE**.

Bài thuộc chương **Công cụ và quan sát runtime** của module `JAVA_VERSION_JAVA24`. Nội dung tập trung vào **cách chạy, cách đọc, giới hạn và cách kết hợp hai lệnh để điều tra sự cố**; đồng thời tôn trọng yêu cầu chỉ dùng kiến thức **còn áp dụng đến JDK 27 (29/11/2026)**, không khuyến nghị workaround virtual-thread pinning hoặc cờ nội bộ đã lỗi thời.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích quan hệ **virtual thread → scheduler → carrier platform thread** và **I/O poller**.
2. Chạy đúng `jcmd <PID> Thread.vthread_scheduler`, `jcmd <PID> Thread.vthread_pollers` trên một JVM đang hoạt động.
3. Phân biệt **parallelism**, **pool size**, **mounted virtual threads**, **queued runnable tasks** với số **I/O registrations**.
4. Nhận ra điều gì **không thể suy ra** từ mỗi lệnh, tránh kết luận sai về deadlock, pinning hoặc network leak.
5. Tạo workload Java dùng **virtual threads + socket loopback** để quan sát pollers mà không cần server bên ngoài.
6. Sử dụng thêm **`VirtualThreadSchedulerMXBean`, `Thread.dump_to_file` và JFR** khi cần tìm tác vụ/stack trace hoặc nguyên nhân latency.
7. Khắc phục lỗi attach trong container, quyền người dùng, PID namespace và runtime image thiếu công cụ.
8. Lập quy trình thu thập bằng chứng trước/sau khi tối ưu scheduler hoặc phụ thuộc I/O.

## 2. Trạng thái các công cụ theo JDK

| Phiên bản | Tình trạng | Điều cần nhớ |
| --- | --- | --- |
| **JDK 21** | Virtual threads **final** (JEP 444); các lệnh `Thread.vthread_scheduler`/`Thread.vthread_pollers` **chưa được bổ sung**. | Vẫn có virtual threads; dùng những cơ chế giám sát tương ứng JDK 21. |
| **JDK 22–23** | Các lệnh chẩn đoán mới này **chưa xuất hiện** trong `jcmd` upstream. | Không nhầm “có virtual threads” với “có cả hai lệnh jcmd”. |
| **JDK 24** | **JDK-8337199** bổ sung cả hai lệnh; đồng thời bổ sung **`jdk.management.VirtualThreadSchedulerMXBean`** (JDK-8338890). | Đây là mốc của bài học. |
| **JDK 25 LTS** | Tiếp tục có cả hai lệnh và MXBean trong JDK có hỗ trợ. | Không cần preview/incubator flag cho các diagnostic commands. |
| **JDK 26–27** | Hai lệnh vẫn được mô tả trong `jcmd` và tài liệu Virtual Threads hiện hành. | Dùng cú pháp hiện hành; **không hardcode cấu trúc output** qua nhiều JDK builds. |

**Phân biệt API chuẩn và implementation:**

- **`Thread.ofVirtual()`** và `Executors.newVirtualThreadPerTaskExecutor()` là **Java SE API chính thức**.
- **`jcmd`** và `Thread.vthread_*` là **công cụ/diagnostic commands của JDK/HotSpot**, không phải method có thể gọi trên `java.lang.Thread`.
- **`jdk.management.VirtualThreadSchedulerMXBean`** là **JDK-specific API**, không phải cam kết mọi JVM triển khai Java SE đều có module `jdk.management`.
- JFR và `Thread.dump_to_file` là các công cụ quan sát bổ sung; phạm vi thông tin và chi phí khác hai lệnh nêu trên.

Nguồn kiểm chứng: [Oracle JDK 24 Release Notes — JDK-8337199, JDK-8338890](https://www.oracle.com/java/technologies/javase/24all-relnotes.html), [Oracle JDK 24 `jcmd`](https://docs.oracle.com/en/java/javase/24/docs/specs/man/jcmd.html), [Oracle JDK 27 Virtual Threads](https://docs.oracle.com/en/java/javase/27/core/virtual-threads.html).

## 3. Mô hình mental model: scheduler khác poller

```mermaid
flowchart LR
    A["Ứng dụng tạo virtual thread"] --> B["Virtual thread sẵn sàng RUN"]
    B --> C["Virtual-thread scheduler"]
    C --> D["Carrier platform thread"]
    D --> E{"Tác vụ làm gì?"}
    E -->|"CPU / Java code"| F["Chạy trên carrier"]
    E -->|"Socket read chưa có dữ liệu"| G["Unmount / chờ I/O"]
    G --> H["Read I/O poller"]
    H -->|"Socket ready"| I["Tiếp tục xếp lịch"]
    I --> C
    E -->|"Socket write chưa sẵn sàng"| J["Write I/O poller"]
    J -->|"Có thể ghi tiếp"| I
    E -->|"Sleep / timed park"| K["Delayed task scheduler"]
    K -->|"Hết thời hạn"| I
```

Sơ đồ trên là mô hình khái niệm, **không phải mọi syscall/socket ở mọi OS đều đi chính xác cùng nhánh**. JDK có thể thay đổi implementation I/O pollers và scheduler theo JDK build/nền tảng.

### 3.1. Virtual thread không tương đương carrier

- **Virtual thread:** đối tượng `Thread` nhẹ do JDK điều phối; nhiều tác vụ có thể cùng tồn tại.
- **Carrier:** platform thread đang *mount* và thực thi một virtual thread ở một thời điểm.
- **Scheduler:** sắp xếp công việc bắt đầu hoặc tiếp tục thực thi virtual threads, mặc định dựa trên `ForkJoinPool` trong HotSpot.
- **Unmount:** virtual thread nhường carrier khi chờ một thao tác có hỗ trợ; carrier có thể phục vụ virtual thread khác.
- **Remount:** sau khi I/O/timer/condition sẵn sàng, virtual thread được đưa lại vào lịch chạy.

**Không có công thức “10.000 virtual threads = 10.000 carrier threads”.** Lợi ích chính của virtual threads là khả năng mở rộng các tác vụ **thường xuyên chờ I/O**, không phải làm thuật toán CPU-bound chạy nhanh hơn.

### 3.2. Scheduler queue khác network I/O wait

Một virtual thread có thể:

1. **Đang chạy** Java code trên carrier.
2. **Sẵn sàng chạy tiếp** nhưng đang chờ lượt trong scheduler queue.
3. **Đang chờ socket I/O** chưa sẵn sàng, được poller theo dõi.
4. **Đang ngủ hoặc đợi timeout** theo timer/delayed scheduler.
5. **Đang đợi lock/monitor/condition**, không nhất thiết ở network poller.
6. **Đang chạy trong native/VM frame**, có thể phát sinh những hạn chế đặc biệt.

Do đó, **số poller registrations không đại diện cho toàn bộ số virtual threads bị chặn**, còn **scheduler queue không bằng số tác vụ đang chờ socket**. Muốn biết một request cụ thể đang ở đâu, phải đối chiếu **thread dump, JFR, traces và metrics ứng dụng**.

## 4. Preflight: tìm đúng JVM, đúng PID, đúng tool

Hai diagnostic commands tác động đến **JVM đã chạy**, nên bạn cần một **JDK chứa `jcmd`**, tiến trình đích và quyền truy cập phù hợp. Đây không phải flag khởi động như `java -XX:...`.

### 4.1. Xác định JDK và PID

```bash
java -version
jcmd -l
```

`jcmd -l` liệt kê những Java processes mà công cụ có thể nhìn thấy, cùng PID và mô tả class/JAR khi có. Sau đó:

```bash
jcmd <PID> VM.version
jcmd <PID> VM.command_line
jcmd <PID> help
```

Thay **`<PID>`** bằng **số PID thật** (ví dụ `12345`) chứ không nhập nguyên dấu `<`/`>` vào shell. `VM.version`/`VM.command_line` hữu ích để bảo đảm bạn đang quan sát đúng **JVM trong server/container** thay vì một tiến trình Java khác.

**Lưu ý quyền và môi trường:**

- `jcmd` cần chạy **cùng máy** với target JVM và thường phải có **cùng effective user và group identifiers**; hoạt động qua cơ chế attach/diagnostic do JVM cung cấp.
- Trong container, **`jcmd -l` từ host có thể không thấy tiến trình** đang ở PID namespace riêng; chạy công cụ trong container hoặc từ namespace/điểm attach thích hợp.
- Nếu runtime image tối giản không chứa `jcmd`/module `jdk.jcmd`, cần **diagnostics image/JDK toolchain phù hợp**, không giả định một JRE tối giản có sẵn mọi công cụ.
- JVM được khởi động với **`-XX:+DisableAttachMechanism`** hoặc trong môi trường bảo mật hạn chế có thể từ chối attach. Đừng tùy tiện vô hiệu hóa bảo vệ production chỉ để chạy demo.
- Ưu tiên công cụ **tương thích vendor/JDK build** của tiến trình đích, nhất là khi có custom runtime hoặc JDK patch updates.

### 4.2. Xác minh hai lệnh có trong JVM thực tế

```bash
jcmd <PID> help Thread.vthread_scheduler
jcmd <PID> help Thread.vthread_pollers
```

Nếu JVM hỗ trợ, `help` cho biết mô tả và mức tác động. Nếu báo “Unknown diagnostic command”, kiểm tra **JDK version** và **JVM implementation** trước khi tìm lỗi từ ứng dụng.

Cả hai lệnh của HotSpot/JDK 24–27 **không yêu cầu `--enable-preview`, `--add-modules jdk.incubator.vector` hoặc `--enable-native-access`**. Đây không phải preview/incubator feature, và cũng không phải API load native code.

### 4.3. Chạy hai lệnh chính

```bash
jcmd <PID> Thread.vthread_scheduler
jcmd <PID> Thread.vthread_pollers
```

Chạy trên tiến trình **còn sống và đang có workload**. Với ứng dụng đã thoát thì không còn scheduler/poller để kiểm tra; với ứng dụng chưa tạo virtual threads hoặc chưa làm network I/O thì có thể **chưa có dữ liệu đáng kể**.

## 5. `Thread.vthread_scheduler` in những gì?

Lệnh:

```bash
jcmd <PID> Thread.vthread_scheduler
```

in **scheduler mặc định cho virtual threads** và các bộ lịch cho **delayed/timed operations** (như ngủ hoặc park có thời hạn) của JVM.

Trong các phiên bản HotSpot, phần scheduler thường có dạng đối tượng `ForkJoinPool` kèm những thông tin trạng thái nội bộ. Để đọc, đừng gắn vào một chuỗi output chính xác; xem **những nhóm thông tin**:

| Trường / nhóm | Ý nghĩa | Điều không được suy ra |
| --- | --- | --- |
| **Parallelism / target parallelism** | Mục tiêu số platform threads hoạt động đồng thời để thực thi virtual threads theo scheduler. | Không phải số virtual threads tối đa. |
| **Pool size / worker threads** | Số carrier/platform worker threads được scheduler tạo ra và chưa kết thúc. | Không phải tổng số tác vụ; có thể lớn hơn target parallelism. |
| **Active / running workers** | Chỉ số hoạt động tại thời điểm chụp (tên và số có thể thay đổi theo JDK). | Không phải CPU utilization % của process. |
| **Queued tasks/submissions** | Tác vụ đang chờ scheduler khởi động hoặc **resume**. | Không phải tổng số network sockets đang đợi. |
| **Work steals / internal counters** | Chỉ báo hoạt động work-stealing của `ForkJoinPool` khi implementation hiển thị. | Không trực tiếp chứng minh deadlock hay throughput thấp. |
| **Delayed task schedulers** | Những thành phần hỗ trợ đánh thức virtual threads theo deadline/timer. | Không phải tất cả socket I/O pollers; không nên cộng mọi queue vào một “thread count”. |

Ví dụ **mô tả ý nghĩa, không phải output nguyên văn**:

```text
Virtual thread scheduler (ForkJoinPool)
    target parallelism  -> giới hạn song song mục tiêu
    workers/pool size   -> số platform worker threads hiện có
    queued work         -> tác vụ đang chờ chạy hoặc resume
Delayed task schedulers
    timer queues        -> tác vụ chờ thời hạn
```

Khi quan sát output thật, bạn có thể thấy một dòng `ForkJoinPool[...]` chứa các nhãn `parallelism`, `size`, `active`, `running`, `tasks`, `submissions`, `steals` và những dòng về schedulers phụ trợ. **Không viết parser production phụ thuộc nguyên văn các nhãn này qua JDK 24–27**. Nếu cần dữ liệu có contract API hơn, xem **`VirtualThreadSchedulerMXBean`** ở mục 8.

### 5.1. “Queued” không phải “các virtual threads đang ngủ”

Khi một virtual thread đang chờ I/O mà **chưa có dữ liệu**, nó có thể đang được **poller** quản lý. Khi socket sẵn sàng, tác vụ **được đưa vào scheduler** để tiếp tục. Vì thế:

- Số tác vụ queued **cao kéo dài** có thể cho thấy cạnh tranh carrier/CPU hoặc scheduler không bắt kịp tốc độ ready tasks.
- Số socket read pending **cao** có thể là trạng thái bình thường của server giữ nhiều kết nối idle.
- Một lần đo **`queued=0`** không chứng minh không có virtual threads đang chờ I/O, timer hoặc lock.
- Một lần đo **`queued>0`** không đủ chứng minh scheduler lỗi hoặc cần tăng số carrier.

Cần **chuỗi snapshots, throughput/latency, CPU và workload context** để kết luận.

### 5.2. Tại sao pool size có thể khác parallelism?

Theo Javadoc `VirtualThreadSchedulerMXBean`, pool size là số worker đã tạo và chưa kết thúc, **có thể lớn hơn target parallelism**. Target parallelism là **mục tiêu điều phối**, không phải luôn là giới hạn cứng số worker đã tồn tại trong process.

Nếu thấy pool size tăng:

- Kiểm tra tình huống **blocking**, tính chất scheduler và bối cảnh load.
- Không suy ngay “thread leak” chỉ từ pool size > parallelism.
- Đối chiếu CPU, native memory, thread count của OS, số virtual threads đang mount và GC pressure.
- Không dùng `poolSize` như phép đo tổng số virtual threads của ứng dụng.

## 6. `Thread.vthread_pollers` in những gì?

Lệnh:

```bash
jcmd <PID> Thread.vthread_pollers
```

cho biết **các pollers hỗ trợ blocking socket/network I/O cho virtual threads**. Output có thể gồm các nhóm:

```text
Read I/O pollers:
    [0] <loại poller> [registered = <số đăng ký>, owner = <thread>]
    ...

Write I/O pollers:
    [0] <loại poller> [registered = <số đăng ký>, owner = <thread>]
    ...
```

Đây là **khung output minh họa dựa trên cấu trúc phổ biến của OpenJDK**, không phải snapshot đã chạy hay cam kết tên lớp poller cụ thể. Trên một số cấu hình/JDK có thể có **Master I/O poller** hoặc cách trình bày khác. Hãy chạy `jcmd` trên JVM thật để biết các trường có sẵn.

### 6.1. Ý nghĩa “read” và “write” ở đây

| Trường | Diễn giải đúng |
| --- | --- |
| **Read I/O pollers** | Những thành phần chờ sự kiện đọc từ descriptors/channels mà virtual threads cần. |
| **Write I/O pollers** | Những thành phần chờ sự kiện có thể ghi, thường khi socket output không còn khả năng ghi ngay. |
| **registered = N** | Số đăng ký I/O đang được poller quản lý ở snapshot (mang tính triển khai). |
| **owner = ...** | Thread/đối tượng quản lý poller theo cấu hình runtime, không phải “owner” của HTTP request. |
| **[0], [1], ...** | Chỉ mục poller trong danh sách được in, không phải virtual thread ID. |
| **Master poller** (nếu có) | Thành phần poller cấp trên trong một số chế độ/nền tảng. |

**Ba điều không được suy ra:**

1. **`registered=N` không chắc bằng N virtual threads.** Một registration liên quan đến descriptor/event; không phải tổng số futures, HTTP requests hay mọi đối tượng `Socket`.
2. **Poller không đại diện cho mọi hoạt động I/O** của ứng dụng: filesystem I/O, JDBC driver native blocking, locks, DNS và nhiều thao tác khác có cơ chế riêng.
3. **Có read registrations không có nghĩa scheduler bị starvation.** Một server có nhiều connection keep-alive idle có thể có nhiều socket chờ đọc trong khi CPU rảnh và scheduler queue rất thấp.

### 6.2. Khi nào read/write khác nhau?

- Nhiều virtual threads gọi `Socket.getInputStream().read()` và peer chưa gửi dữ liệu: có thể thấy nhiều **read registrations**.
- Khi ứng dụng ghi vào socket nhưng send buffer chưa có chỗ: có thể thấy **write registrations**.
- Với những thao tác mạng kết thúc tức thì, số registrations có thể bằng 0 trong snapshot, dù ứng dụng đã dùng network I/O.
- Implementation/poller provider có thể khác giữa Linux, macOS và Windows. Đừng hardcode tên class `sun.nio.ch.*`/`epoll`/`kqueue` trong báo cáo portable.

**Không nhìn con số poller để đo throughput HTTP trực tiếp**. Dùng request metrics và số kết nối/bytes từ ứng dụng/network stack để biết tải thật.

## 7. Demo Java: tạo virtual threads chờ socket loopback

Chúng ta có thể tạo một workload không phụ thuộc database, HTTP server hay hệ thống bên ngoài. Chương trình mở `ServerSocket` ở **loopback interface**, tạo nhiều **virtual threads** kết nối tới server rồi chờ **đọc một byte** mà server cố ý không gửi trong khoảng quan sát. Trong thời gian đó, một terminal khác chạy hai lệnh `jcmd`.

**Mục đích:** tạo những socket reads thực sự có khả năng sử dụng pollers; không phải benchmark tối ưu hay mô phỏng trực tiếp load production.

### 7.1. Tệp `VirtualThreadPollerDemo.java`

```java
import java.io.IOException;
import java.io.UncheckedIOException;
import java.net.InetAddress;
import java.net.ServerSocket;
import java.net.Socket;
import java.time.Duration;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

public final class VirtualThreadPollerDemo {
    public static void main(String[] args) throws Exception {
        int clients = args.length >= 1
                ? Integer.parseInt(args[0]) : 48;
        int holdSeconds = args.length >= 2
                ? Integer.parseInt(args[1]) : 90;

        if (clients < 1 || clients > 256
                || holdSeconds < 10 || holdSeconds > 300) {
            throw new IllegalArgumentException(
                    "clients=1..256, holdSeconds=10..300");
        }

        InetAddress loopback = InetAddress.getLoopbackAddress();
        CountDownLatch connected = new CountDownLatch(clients);
        List<Socket> peers = new ArrayList<>();
        List<Future<Integer>> results = new ArrayList<>();

        try (ServerSocket server =
                     new ServerSocket(0, clients, loopback);
             ExecutorService tasks =
                     Executors.newVirtualThreadPerTaskExecutor()) {

            // Acceptor cũng là virtual thread, chạy trong JVM này.
            Thread acceptor = Thread.ofVirtual()
                    .name("demo-acceptor")
                    .start(() -> {
                        try {
                            for (int i = 0; i < clients; i++) {
                                peers.add(server.accept());
                            }
                        } catch (IOException e) {
                            throw new UncheckedIOException(e);
                        }
                    });

            for (int i = 0; i < clients; i++) {
                results.add(tasks.submit(() -> {
                    try (Socket client = new Socket(loopback,
                            server.getLocalPort())) {
                        connected.countDown();

                        // Server giữ socket mở nhưng KHÔNG gửi bytes.
                        // Trên HotSpot, virtual thread thường được
                        // unmount để chờ network I/O poller.
                        return client.getInputStream().read();
                    }
                }));
            }

            // Chỉ đọc danh sách peers sau khi acceptor.join().
            acceptor.join();
            connected.await();

            // Một virtual thread ngủ tạo timed operation.
            Thread timer = Thread.ofVirtual()
                    .name("demo-timer")
                    .start(() -> {
                        try {
                            Thread.sleep(Duration.ofSeconds(holdSeconds));
                        } catch (InterruptedException e) {
                            Thread.currentThread().interrupt();
                        }
                    });

            System.out.println("PID = "
                    + ProcessHandle.current().pid());
            System.out.println("Connected clients = " + clients);
            System.out.println("Observation window = "
                    + holdSeconds + " seconds");
            System.out.flush();

            Thread.sleep(Duration.ofSeconds(holdSeconds));

            // Đóng server-side sockets: các reads bên client nhận EOF.
            for (Socket peer : peers) {
                peer.close();
            }
            for (Future<Integer> task : results) {
                int received = task.get();
                if (received != -1) {
                    throw new AssertionError("Unexpected input byte");
                }
            }
            timer.join();
            System.out.println("Done");
        }
    }
}
```

**Lưu ý về tính chất demo:**

- `newVirtualThreadPerTaskExecutor()` tạo **một virtual thread mới cho mỗi task**, không phải giới hạn pool ở 48 OS threads.
- `getInputStream().read()` chờ byte từ peer trong cửa sổ quan sát; server-side sockets vẫn mở và không gửi byte. Trên HotSpot thường tạo các **read I/O registrations**.
- `Thread.sleep(Duration)` ở một virtual thread khác minh họa **timed operation** cho scheduler, không phải socket poller.
- `peers` chỉ được đọc/đóng bởi main sau `acceptor.join()`, nên ví dụ không truy cập đồng thời vào `ArrayList` đang sửa.
- `Connected clients` nghĩa là socket đã connect và tasks đã đi tới vị trí trước `read()`; trong khoảnh khắc rất ngắn có thể có client chưa hoàn toàn parked, vì vậy đọc snapshot **sau khi chương trình in PID**.
- Chương trình thử nghiệm sử dụng **kết nối loopback, không ghi dữ liệu nhạy cảm**, và giới hạn 256 clients để tránh tạo hàng nghìn file descriptors tùy tiện.
- Sau cửa sổ quan sát, đóng server-side sockets khiến các client reads nhận **EOF (`-1`)**; chương trình chờ tasks hoàn tất và kết thúc bình thường.
- Nếu OS/container giới hạn số file descriptors thấp hoặc loopback không khả dụng, demo có thể thất bại trước giai đoạn quan sát; giảm clients và kiểm tra OS.

### 7.2. Compile và chạy trên JDK 24–27

Trong **terminal A**, sử dụng JDK có virtual threads:

```bash
javac --release 24 VirtualThreadPollerDemo.java
java VirtualThreadPollerDemo 48 90
```

Output chương trình sẽ có dạng:

```text
PID = 12345
Connected clients = 48
Observation window = 90 seconds
... chương trình còn chạy trong lúc quan sát ...
Done
```

**`12345` chỉ là số minh họa.** Lấy **PID thật** từ output, không sao chép số mẫu.

Trong **terminal B** (cùng máy/container, cùng quyền):

```bash
jcmd 12345 help Thread.vthread_scheduler
jcmd 12345 Thread.vthread_scheduler
jcmd 12345 Thread.vthread_pollers
```

Thay `12345` bằng PID thực. Có thể gọi lần thứ hai sau vài giây để so sánh snapshot:

```bash
jcmd 12345 Thread.vthread_scheduler
jcmd 12345 Thread.vthread_pollers
```

**Kỳ vọng định tính, không phải số đo cố định:**

- Scheduler có thể báo **queue nhỏ hoặc bằng 0** bởi phần lớn clients đang **unmounted chờ I/O**, không phải sẵn sàng CPU.
- Read pollers thường có **nonzero registrations** khi các socket reads đang chờ.
- Write pollers có thể không có registration nếu chương trình **không thử ghi vào socket bị đầy buffer**.
- Phần delayed/timed scheduler có thể hiển thị hoạt động hỗ trợ `Thread.sleep` của virtual thread demo.
- Sau khi chương trình đóng sockets và kết thúc, không còn tiến trình để attach; **`jcmd` sẽ thất bại** nếu tiếp tục dùng PID cũ.

**Đừng lấy “48 clients → đúng 48 read registrations” làm assertion tự động.** Con số phụ thuộc OS, JDK, socket implementation và thời điểm chụp; phải kiểm tra output thực.

### 7.3. Windows PowerShell

Các lệnh `java`/`javac` ở đây đều là một dòng, nên có thể dùng trên Windows PowerShell nếu đúng JDK và compiler. Ví dụ:

```powershell
javac --release 24 VirtualThreadPollerDemo.java
java VirtualThreadPollerDemo 24 90
```

Ở cửa sổ PowerShell khác:

```powershell
jcmd 12345 Thread.vthread_scheduler
jcmd 12345 Thread.vthread_pollers
```

Windows có thể có implementation poller khác Linux, vì vậy **không assert lớp cụ thể hay một số poller cố định**.

## 8. Đối chiếu scheduler bằng `VirtualThreadSchedulerMXBean` (JDK 24+)

JDK 24 cũng bổ sung interface **`jdk.management.VirtualThreadSchedulerMXBean`** trong module **`jdk.management`**. Đây là lựa chọn khi cần công cụ JMX/metrics giám sát scheduler **định kỳ** thay vì dùng `jcmd` snapshot thủ công.

**Javadoc chính thức:** [VirtualThreadSchedulerMXBean, Since 24](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.management/jdk/management/VirtualThreadSchedulerMXBean.html).

| Phương thức MXBean | Ý nghĩa |
| --- | --- |
| `getParallelism()` | Target parallelism của scheduler. |
| `getPoolSize()` | Số platform worker threads đã khởi tạo và chưa kết thúc; có thể lớn hơn parallelism; `-1` nếu không biết. |
| `getMountedVirtualThreadCount()` | Ước lượng số virtual threads đang mount trên carrier; `-1` nếu không biết; **có thể ước lượng cao**. |
| `getQueuedVirtualThreadCount()` | Ước lượng số virtual threads queued để bắt đầu/tiếp tục chạy; `-1` nếu không biết; **có thể ước lượng cao**. |
| `setParallelism(int)` | **Thay đổi target** trong runtime có hỗ trợ, không nên gọi tự động trong giám sát. |

MBean có tên **`jdk.management:type=VirtualThreadScheduler`**. Với chương trình Java, có thể lấy bằng **`ManagementFactory.getPlatformMXBean(...)`**.

### 8.1. Ví dụ đọc metrics, không đổi cấu hình

Tạo file **`VirtualSchedulerMXBeanDemo.java`**:

```java
import java.lang.management.ManagementFactory;
import jdk.management.VirtualThreadSchedulerMXBean;

public final class VirtualSchedulerMXBeanDemo {
    public static void main(String[] args) throws Exception {
        // Khởi tạo scheduler bằng một virtual thread ngắn.
        Thread starter = Thread.startVirtualThread(() -> {});
        starter.join();

        VirtualThreadSchedulerMXBean bean =
                ManagementFactory.getPlatformMXBean(
                        VirtualThreadSchedulerMXBean.class);

        if (bean == null) {
            throw new IllegalStateException(
                    "VirtualThreadSchedulerMXBean unavailable");
        }

        System.out.println("parallelism = " + bean.getParallelism());
        System.out.println("poolSize = " + bean.getPoolSize());
        System.out.println("mounted = "
                + bean.getMountedVirtualThreadCount());
        System.out.println("queued = "
                + bean.getQueuedVirtualThreadCount());
    }
}
```

Biên dịch/chạy trên **JDK 24–27 có module `jdk.management`**:

```bash
javac --add-modules jdk.management VirtualSchedulerMXBeanDemo.java
java --add-modules jdk.management VirtualSchedulerMXBeanDemo
```

**Không có giá trị output cố định:** số CPU/container limit và workload làm parallelism/poolSize khác nhau; số mount/queue có thể bằng 0 ngay sau khi thread demo đã hoàn tất.

Đây là **JDK-specific management API**, không phải dependency bắt buộc cho một thư viện thuần Java SE. Nếu deploy với `jlink` custom image, đảm bảo `jdk.management` có trong runtime nếu code cần. Nếu muốn giám sát dài hạn bằng JMX, cân nhắc security controls và số lần lấy mẫu.

### 8.2. `jcmd` và MXBean khác nhau ở điểm nào?

- `jcmd Thread.vthread_scheduler`: **snapshot chẩn đoán** từ một tiến trình đang chạy; hữu ích khi xử lý incident mà ứng dụng chưa có metrics.
- `VirtualThreadSchedulerMXBean`: **giao diện management** có tên/phương thức ổn định hơn để lấy metrics/điều chỉnh target parallelism.
- **Cả hai không thay thế application tracing**: chúng mô tả scheduler của JVM, không chỉ ra endpoint nào, SQL query nào hoặc external API nào gây request latency.
- `Thread.vthread_pollers` không có một mục **đồng nghĩa 1:1** trong `VirtualThreadSchedulerMXBean`; để theo dõi socket cụ thể còn cần I/O metrics/tracing khác.

**Không tự gọi `setParallelism` khi queued tăng một nhịp.** Việc điều chỉnh scheduler có thể làm tăng contention, CPU throttling và làm sai baseline. Đây là hành động tuning cần phép thử, đo CPU/latency và khả năng rollback.

## 9. Đọc hai lệnh cùng lúc để định hướng chẩn đoán

Bảng tình huống dưới đây là **giả thuyết cần xác minh**, không phải thuật toán kết luận nguyên nhân chỉ từ hai snapshot.

| Scheduler | Pollers | Giả thuyết hợp lý | Bước tiếp theo |
| --- | --- | --- | --- |
| **Queue cao kéo dài** | Read/write thấp | Nhiều runnable tasks cạnh tranh CPU/carrier; CPU-bound work hoặc contention. | CPU/JFR profile, dump stack, theo dõi queue nhiều lần và p99. |
| Queue thấp | **Read registrations cao** | Nhiều connections đang chờ dữ liệu; có thể bình thường với keep-alive hoặc downstream chậm. | Socket/network metrics, request traces, timeouts, số kết nối thực tế. |
| Queue thấp | **Write registrations cao** | Backpressure ở network send path, peer đọc chậm/buffer đầy. | Output buffer metrics, network throughput, client behavior, timeouts. |
| Queue cao | Poller registrations cao | Tải nhiều kết nối đồng thời, event ready nhiều hoặc CPU không theo kịp. | So sánh CPU quota, arrival rate, p95/p99, poller/scheduler time series. |
| Queue thấp | Pollers thấp | Không có chứng cứ nghẽn ở scheduler hay network poller tại thời điểm đó. | Điều tra lock, DB, OS, downstream, memory/GC; chụp lại khi lỗi tái diễn. |
| Pool size lớn hơn parallelism | Bất kỳ | Có thể do quản lý worker/compensation; **không tự là leak**. | Quan sát pool trend, carrier stacks, native memory, CPU. |
| Scheduler bình thường | Pollers bình thường nhưng p99 cao | Nghẽn ngoài phạm vi hai lệnh: DB, disk, TLS, locks, GC, application queues. | Distributed tracing, thread dump, JFR, dependency metrics. |

### 9.1. Mẫu lấy snapshots có kiểm soát

Trong giai đoạn điều tra, lấy snapshot:

1. **Baseline nhẹ tải**, ghi JDK vendor/build, `java -version`, cấu hình CPU/cgroup.
2. **Khi tải tăng hoặc p99 xấu**, chạy hai lệnh **liên tiếp trong cùng khoảng thời gian**.
3. **Sau 5–10 giây**, chạy lại; so sánh xu hướng thay vì tin một số đo tức thời.
4. Đối chiếu với **metrics requests/s, error rate, CPU throttling, active connections và GC**.
5. Nếu có queue cao kéo dài hoặc poller registrations bất thường, mới chuyển sang dump/JFR/tracing sâu hơn.

Các counters nội bộ có thể tăng từ lúc khởi động hoặc có đơn vị khác nhau, **không cộng trực tiếp** thành “số virtual threads toàn hệ thống”.

### 9.2. Nhận diện starvation và backpressure

**Scheduler starvation** có thể xảy ra khi runnable work phải chờ lâu vì CPU/carriers bị chiếm. Dấu hiệu gián tiếp là **queue tồn đọng và độ trễ thực tăng**, nhưng cần stack/CPU profile để biết vì sao.

**I/O backpressure** xuất hiện khi peer/network/producer/consumer không theo kịp. Dấu hiệu có thể là write registrations hoặc read waits kéo dài, nhưng **pollers không có per-request latency**. Cần đo bytes, read/write durations, socket timeouts và downstream queue depth.

**Không sửa một hàng đợi network bằng cách mặc định tăng scheduler parallelism**, và cũng không tăng số socket chỉ vì queue đang cao mà chưa hiểu CPU budget.

## 10. Khi cần stack trace: `Thread.dump_to_file` thay vì `Thread.print` đơn thuần

Hai lệnh chuyên biệt chỉ tóm tắt scheduler/pollers, **không liệt kê từng virtual thread đang ở Java method nào**.

Khi nghi deadlock, một request bị treo hoặc virtual thread vòng lặp, có thể cần thread dump.

### 10.1. Dump bao gồm virtual threads

```bash
jcmd <PID> Thread.dump_to_file -format=plain /tmp/vthreads.txt
jcmd <PID> Thread.dump_to_file -format=json /tmp/vthreads.json
```

**Lưu ý:** Cú pháp `-format=plain` hoặc `json` được liệt kê trong manpage `jcmd`; một số trang hướng dẫn Virtual Threads dùng chữ `text` cho plain text. **Kiểm tra `jcmd <PID> help Thread.dump_to_file` trên chính runtime**, ưu tiên những giá trị thực sự được hỗ trợ. Với `-format=json`, output phù hợp để phân tích có cấu trúc.

Các file này được tạo **trên filesystem mà tiến trình JVM nhìn thấy**, không nhất thiết cùng đường dẫn trên host nếu JVM nằm trong container. Chọn vị trí có phân quyền/đủ dung lượng; dump có thể chứa tên thread, stack frames và dữ liệu vận hành nhạy cảm.

Một dump `Thread.dump_to_file`:

- Bao gồm **platform và virtual threads**.
- Có thông tin trạng thái, stack và dữ liệu khóa phù hợp.
- **Không nhất thiết là snapshot nhất quán tức thời**; JVM không phải dừng toàn bộ tiến trình để ghi dạng dump này.
- **Không tự thực hiện deadlock detection** chỉ vì có trường lock.
- Có thể khá lớn với hàng trăm nghìn virtual threads; chi phí cao hơn hai lệnh `vthread_*`.

### 10.2. `Thread.print` không giống toàn bộ virtual-thread dump

```bash
jcmd <PID> Thread.print
```

Theo hướng dẫn JDK hiện hành, `Thread.print` mô tả **platform threads và các virtual threads đang mounted** trong VM dump. Nó có thể hữu ích khi muốn xem **carrier đang chạy gì**, nhưng **không phải cách đầy đủ để liệt kê mọi virtual thread đã unmount chờ socket**.

Nếu mục tiêu là **mọi virtual thread với Java stack**, ưu tiên `Thread.dump_to_file` trên JDK hỗ trợ. Nếu mục tiêu là quan sát worker-level nhanh, bắt đầu từ `Thread.vthread_scheduler` và `Thread.vthread_pollers` để tránh tạo dump quá lớn.

### 10.3. Tại sao không dùng heap dump ngay?

`jcmd <PID> GC.heap_dump` có thể xuất HPROF và lưu được virtual threads/objects, nhưng có **chi phí bộ nhớ, disk, pause và rủi ro lộ dữ liệu lớn hơn** so với hai lệnh ở đầu bài. Chỉ làm khi cần phân tích **retention/leak**, với quyền truy cập và ngân sách vận hành phù hợp.

## 11. Dùng JFR để tìm nguyên nhân vượt phạm vi scheduler/pollers

**Java Flight Recorder (JFR)** cung cấp sự kiện về virtual threads, socket I/O, lock, GC, CPU... Khi scheduler queue hoặc poller output gợi ý bất thường, hãy ghi JFR và đối chiếu request spans.

### 11.1. Recording tối giản trong môi trường thử nghiệm

```bash
java -XX:StartFlightRecording=filename=virtual-threads.jfr,dumponexit=true \
     -jar app.jar
```

Nếu ứng dụng đang chạy, có thể dùng một command JFR phù hợp:

```bash
jcmd <PID> JFR.start name=vt-check settings=profile duration=60s \
     filename=virtual-threads.jfr
```

Dòng trên minh họa shell Linux/macOS; `profile`, `duration` và các event được bật phụ thuộc JDK/JFR configuration. **Không mặc định mọi event/stack trace đã bật** nếu recording được cấu hình tối giản.

Xem một số loại event:

```bash
jfr print --events \
  jdk.VirtualThreadPinned,jdk.VirtualThreadSubmitFailed,jdk.SocketRead,jdk.SocketWrite \
  virtual-threads.jfr
```

### 11.2. Các event hữu ích

| JFR event | Đọc gì? | Giới hạn |
| --- | --- | --- |
| **`jdk.VirtualThreadPinned`** | Virtual thread bị pinned khiến carrier không thể giải phóng trong một tình huống blocking, khi event được bật. | Không phải mọi tình huống chờ; threshold/settings ảnh hưởng số event. |
| **`jdk.VirtualThreadSubmitFailed`** | Có sự cố khi submit/resume virtual thread, có thể liên quan thiếu tài nguyên. | Không phải tổng số queued tasks. |
| **`jdk.VirtualThreadStart` / `End`** | Vòng đời virtual threads khi các event được bật chủ động. | Thường **tắt mặc định** vì có thể tạo rất nhiều event. |
| **`jdk.SocketRead` / `SocketWrite`** | Thời lượng socket operations và stack/correlation nếu event được cấu hình. | Không tự phân loại mọi network wait trong tất cả API/providers. |
| GC, CPU, lock/monitor events | Kiểm tra các nguyên nhân ngoài network pollers. | Phải phân tích cùng application traces và workload. |

### 11.3. Chú ý thay đổi quan trọng từ JDK 24: synchronized không còn pinning theo kiểu cũ

**JEP 491 — Synchronize Virtual Threads without Pinning** được triển khai ở **JDK 24**. Kể từ đó, `synchronized` thông thường **không còn gây carrier pinning như trước JDK 24** khi virtual thread chặn tại monitor. Vì vậy đừng dùng những hướng dẫn cũ kiểu “thấy `synchronized` là bắt buộc đổi sang `ReentrantLock` để chữa mọi pinning”.

Tuy nhiên, **pinning vẫn có thể xuất hiện** trong những tình huống khác như đang ở **native/foreign/VM frames**, một số trạng thái VM đặc biệt hoặc chờ trong hoàn cảnh có hạn chế. JFR `jdk.VirtualThreadPinned` trên JDK hiện hành vẫn hữu ích khi điều tra các trường hợp có bằng chứng.

**Phân biệt:** pinned carrier có thể ảnh hưởng scheduler availability, nhưng không thể được xác nhận chỉ bằng `Thread.vthread_scheduler`. Cần **JFR stack trace và điều kiện blocking**.

## 12. Cấu hình scheduler: quan sát trước, không tối ưu mù

Trong HotSpot, target scheduler parallelism thường bắt đầu gần **`Runtime.getRuntime().availableProcessors()`** và chịu ảnh hưởng container CPU/cgroup configuration. Javadoc `Thread` mô tả những **implementation-specific system properties**:

```text
-Djdk.virtualThreadScheduler.parallelism=<N>
-Djdk.virtualThreadScheduler.maxPoolSize=<N>
```

Các properties này được cung cấp cho một số tình huống cấu hình runtime, **không phải API Java SE với cam kết giống nhau trên mọi JVM**.

### 12.1. Khi nào không nên đổi parallelism?

- Queue tăng trong **một snapshot duy nhất**.
- CPU quota container đã bão hòa, tăng carriers có thể tăng context switching/throttling.
- Nhiều socket reads đang chờ I/O, queue scheduler vẫn thấp.
- p99 cao do downstream DB/network chậm.
- Chưa biết latency budget, throughput và số CPU thực tế được cấp.
- Chưa có baseline/rollback hoặc app chưa được test khi thay scheduler.

**Đừng nghĩ tăng parallelism là tăng giới hạn số virtual threads.** Một scheduler có ít carrier vẫn có thể quản lý hàng nghìn virtual threads đang unmounted chờ I/O. Đổi parallelism tác động đến số lượng tác vụ **chạy đồng thời trên CPU**, không trực tiếp giải quyết latency I/O.

### 12.2. Khi cần benchmark một thay đổi

Giả sử JDK vendor/build hỗ trợ property nêu trên:

```bash
# Đối chứng mặc định.
java -jar app.jar

# Thử nghiệm: đặt target parallelism riêng.
java -Djdk.virtualThreadScheduler.parallelism=4 \
     -jar app.jar
```

Lệnh trên **chỉ minh họa A/B test**, không khuyến nghị `4` cho tất cả server. Cần cố định workload, `-Xmx`, CPU quota, JDK, GC và đo CPU/throughput/p95/p99. Nếu dùng JMX, có thể quan sát target qua `VirtualThreadSchedulerMXBean.getParallelism()`.

Việc tăng `maxPoolSize` không nên được coi như cách giải quyết tổng quát cho native blocking hoặc resource exhaustion; phải nắm chính xác cơ chế, giới hạn hệ điều hành và rủi ro tăng số platform threads.

## 13. Production runbook: ba mức độ quan sát

### 13.1. Mức 1 — snapshot nhẹ, không đụng heap dump

```bash
jcmd <PID> VM.version
jcmd <PID> Thread.vthread_scheduler
jcmd <PID> Thread.vthread_pollers
```

Ghi:

- Thời gian và timezone đo.
- PID, JDK vendor/build, VM version và container/pod ID phù hợp.
- Scheduler target parallelism, pool/queue/counters nếu output có.
- Read/write poller registrations và số pollers nếu output có.
- CPU/quota, requests/s, p95/p99, socket counts, error/timeouts ở cùng khoảng thời gian.

**Làm ít nhưng lặp lại có ý nghĩa**, không dùng command ở tần suất cao vô hạn trên production.

### 13.2. Mức 2 — cần stack traces hoặc chuỗi metrics

Khi hai snapshot cho thấy nghẽn kéo dài, chọn:

- **`Thread.dump_to_file -format=json`** để xem virtual threads/stack/locks.
- **`VirtualThreadSchedulerMXBean`** để lấy parallelism, pool, mounted/queued counts định kỳ.
- **JFR** với các event virtual threads, socket I/O, native frames, CPU và GC.
- **Application tracing** để liên kết virtual thread/request với network, SQL và dependencies.

Lưu ý điều kiện bảo mật: thread dumps có thể chứa **tên người dùng, SQL, URL, đường dẫn, tên package và giá trị nghiệp vụ** tùy stack/metadata. Kiểm soát lưu trữ/quyền truy cập.

### 13.3. Mức 3 — nguyên nhân sâu và hành động thay đổi

Sau khi có bằng chứng:

1. Nếu **runnable queue** cao trong khi CPU saturated: xem lại CPU-bound work, algorithmic hotspots, thread contention, CPU quota, GC/JIT.
2. Nếu **socket read waits** tăng theo p99 downstream: xem timeouts, pool/connection lifetime, remote service latency và network health.
3. Nếu **socket write waits** tăng: kiểm tra peer backpressure, kernel send buffers, băng thông và protocol framing.
4. Nếu **native/VM pinning** xảy ra: điều tra JFR call stacks, JNI/FFM, library implementation và phương án giảm blocking.
5. Nếu **virtual threads bị giữ lâu không cần thiết**: tìm lock, unbounded queues, resource lifecycle và cancellation.
6. Nếu chỉ số scheduler/poller vẫn bình thường: chuyển sang DB traces, locks, GC, OS scheduling, disk I/O, heap retention hoặc service dependencies.

**Mỗi thay đổi** phải có test trước/sau và phương án rollback. Mục tiêu cuối cùng là **throughput, latency và độ ổn định nghiệp vụ**, không phải chỉ làm một counter trong `jcmd` về 0.

## 14. Khắc phục những lỗi thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| `Unknown diagnostic command 'Thread.vthread_scheduler'` | JDK quá cũ (trước 24), VM không hỗ trợ, runtime vendor khác. | Kiểm tra `VM.version`, `jcmd <PID> help`; dùng JDK 24+ phù hợp. |
| `jcmd -l` không thấy JVM trong Docker/Kubernetes | PID namespace khác, công cụ chạy không cùng môi trường. | Chạy trong namespace/container phù hợp, lấy PID từ process thực. |
| Attach báo thiếu quyền | User/group khác, attach bị khóa hoặc quyền OS hạn chế. | Dùng quyền phù hợp theo policy; không vô hiệu hóa hardening tùy tiện. |
| Container có `java` nhưng không có `jcmd` | JRE/custom `jlink` image đã loại diagnostic tooling. | Dùng JDK/diagnostics image tương thích theo quy trình được phê duyệt. |
| `jcmd` báo process không tồn tại | PID sai hoặc chương trình đã kết thúc. | Kiểm tra lifecycle/PID mới, tăng cửa sổ demo trong phạm vi cho phép. |
| `scheduler` output chưa có pool hoạt động | JVM chưa tạo virtual threads hoặc workload rất nhẹ. | Chạy một virtual thread trước, đo trong cửa sổ có tải thật. |
| Scheduler queue bằng 0 trong demo socket | Clients **unmounted chờ I/O**, không cần CPU ngay. | Xem `Thread.vthread_pollers`/thread dump; đây có thể là kết quả đúng. |
| Poller registrations bằng 0 dù service có virtual threads | Không có socket đang chờ ở thời điểm đo, hoặc tác vụ chờ điều kiện khác. | Kích hoạt read wait thực, kiểm tra I/O path và thu nhiều snapshots. |
| Có nhiều read registrations mà CPU thấp | Socket idle/keep-alive hoặc chờ peer, không nhất thiết starvation. | So sánh remote latency, socket lifetimes, timeouts và tracing. |
| Không thấy write registrations | Ứng dụng chưa gặp send-buffer backpressure. | Không tự coi đó là lỗi poller; xem workload write. |
| `registered = N` khác số HTTP requests | Registration liên quan descriptor/event, không phải request counter. | Dùng metrics kết nối và application request metrics. |
| Pool size lớn hơn parallelism | Scheduler có thể tạo/giữ workers khác target. | Quan sát xu hướng và stack/CPU, không kết luận leak từ một mẫu. |
| `Thread.print` không liệt kê virtual threads đang chờ | VM dump không thay thế `Thread.dump_to_file` bao gồm virtual threads. | Dùng dump-to-file JSON/plain hoặc JFR cho mức chi tiết hơn. |
| JFR không ghi `VirtualThreadPinned` | Không có event vượt threshold, event chưa bật hoặc nguyên nhân không phải pinning. | Kiểm tra settings và JFR stack/tracing, không suy từ việc thiếu event. |
| Thấy `synchronized` rồi kết luận pinning của JDK 21 | Hướng dẫn cũ bỏ qua JEP 491 (JDK 24). | Đánh giá cơ chế runtime mới, điều tra JFR native/VM frames. |
| Chỉnh parallelism nhưng p99 tệ hơn | CPU contention/throttling hoặc nghẽn gốc ở I/O. | Rollback, đo cùng workload và CPU budget. |
| Không thể đọc output bằng parser cũ | Text format/nội bộ thay đổi qua JDK updates. | Ưu tiên MXBean cho metrics, test parser theo version nếu bắt buộc. |

## 15. Bài tập thực hành và checklist

### 15.1. Bài tập

1. Tìm trong [JDK 24 Release Notes](https://www.oracle.com/java/technologies/javase/24all-relnotes.html) mục **JDK-8337199**; xác nhận chính xác hai tên `Thread.vthread_scheduler` và `Thread.vthread_pollers`.
2. Giải thích sự khác biệt giữa **virtual thread**, **carrier**, **scheduler**, **I/O poller** và **timed scheduler**.
3. Dùng `jcmd <PID> help` trên JVM JDK 24+, ghi **Impact** của hai lệnh; giải thích vì sao không tương đương với `GC.heap_dump`.
4. Chạy `VirtualThreadPollerDemo` với 24 và 48 clients. So sánh read poller registrations **tại cùng thời điểm tương ứng**, giải thích tại sao không phải lúc nào cũng bằng đúng số clients.
5. Trong demo, tìm tình huống scheduler queue thấp nhưng read registrations lớn; giải thích vì sao ứng dụng vẫn có thể hoạt động bình thường.
6. Thay đổi demo để server **gửi một byte** cho mỗi client sau một khoảng thời gian; quan sát read registrations giảm và client task hoàn tất. Giữ resource lifecycle rõ ràng.
7. Viết hai bảng nhỏ: một bảng **scheduler parallelism/pool/queued**, một bảng **poller read/write/registered**. Vì sao không cộng hai bảng thành “tổng số virtual threads”?
8. Chạy `VirtualSchedulerMXBeanDemo`, đối chiếu parallelism/pool size với `Thread.vthread_scheduler`. Giải thích ý nghĩa giá trị `-1` của các metrics ước lượng.
9. Chụp `Thread.dump_to_file -format=json` và tìm các virtual threads đang chờ `SocketInputStream.read`; kiểm tra rằng dump không phải snapshot STW nhất quán.
10. Ghi JFR cho một workload test; giải thích tại sao một `jdk.VirtualThreadPinned` event không đồng nghĩa mọi lần `synchronized` trong JDK 27 đều pin carrier.
11. Lập quy trình xử lý incident: p99 tăng, scheduler queue cao, read poller registrations gần bằng 0. Bạn sẽ quan sát gì trước khi đổi parallelism?
12. Thử `java -Djdk.virtualThreadScheduler.parallelism=2` **trên test machine**, đo CPU/latency và rollback; vì sao con số 2 không phải khuyến nghị production chung?
13. Mô tả cách lấy PID từ container/Kubernetes, quyền user/group khi attach và chính sách giữ file `.jfr`/dump.
14. Đọc manpage `jcmd` của JDK 27, phân biệt `Thread.print` với `Thread.dump_to_file` và hai diagnostic commands của bài.
15. Lập ma trận **JDK 21, 24, 25 LTS, 27** về sự tồn tại của virtual threads, hai lệnh `jcmd` và MXBean.

### 15.2. Checklist kiểm thử quan sát trước khi kết luận

- [ ] Đã xác minh **JDK build và vendor** trong runtime target, không chỉ trên laptop.
- [ ] Đã xác nhận hai lệnh xuất hiện trong `jcmd <PID> help` của JVM đó.
- [ ] Đã phân biệt **scheduler queue** với **network poller registrations**.
- [ ] Đã lấy snapshots **nhiều thời điểm** khi p95/p99 hoặc throughput biến động.
- [ ] Đã kiểm tra CPU/cgroup quota, số requests và trạng thái downstream trước khi tuning.
- [ ] Không coi `queued=0` là không còn virtual threads chờ I/O.
- [ ] Không coi `registered=N` là N virtual threads, N requests hay N connections chắc chắn.
- [ ] Không coi `poolSize > parallelism` một mình là platform-thread leak.
- [ ] Đã dùng `Thread.dump_to_file`/JFR khi cần stack traces hoặc điều tra pinning.
- [ ] Đã đọc trạng thái JDK 24+ với JEP 491 thay vì khuyến nghị pinning workaround của JDK 21.
- [ ] Không hardcode định dạng text của diagnostic commands vào production parser.
- [ ] Đã bảo vệ quyền truy cập diagnostics outputs, JFR và thread dumps.
- [ ] Có kế hoạch benchmark/rollback nếu thay scheduler properties hoặc I/O timeouts.
- [ ] Đã kiểm tra tình trạng attach và sự hiện diện của `jdk.jcmd` trong runtime image.

## 16. Tài liệu chính thức và kết luận

### 16.1. Nguồn có thể đối chiếu

- [Oracle — Consolidated JDK 24 Release Notes, JDK-8337199](https://www.oracle.com/java/technologies/javase/24all-relnotes.html): **hai `jcmd` commands mới**; scheduler, delayed tasks và I/O pollers.
- [Oracle — Consolidated JDK 24 Release Notes, JDK-8338890](https://www.oracle.com/java/technologies/javase/24all-relnotes.html): **VirtualThreadSchedulerMXBean** bổ sung trong JDK 24.
- [Oracle JDK 24 — `jcmd` command](https://docs.oracle.com/en/java/javase/24/docs/specs/man/jcmd.html): cú pháp, quyền, PID, help, mức tác động **Low** của cả hai lệnh.
- [Oracle JDK 25 — `jcmd` command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jcmd.html): xác nhận hai commands tiếp tục được hỗ trợ.
- [Oracle JDK 27 — `jcmd` command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jcmd.html): cú pháp hiện hành của `Thread.vthread_scheduler`, `Thread.vthread_pollers`, `Thread.dump_to_file`.
- [Oracle JDK 27 — Virtual Threads](https://docs.oracle.com/en/java/javase/27/core/virtual-threads.html): mô hình scheduler, pollers, thread dumps, JFR và JMX.
- [Oracle JDK 24 — `VirtualThreadSchedulerMXBean`](https://docs.oracle.com/en/java/javase/24/docs/api/jdk.management/jdk/management/VirtualThreadSchedulerMXBean.html): API **Since 24**, target parallelism/worker/queued metrics.
- [Oracle JDK 27 — `VirtualThreadSchedulerMXBean`](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.management/jdk/management/VirtualThreadSchedulerMXBean.html): các methods/semantics hiện hành, số liệu ước lượng và `-1` sentinel.
- [OpenJDK JEP 444 — Virtual Threads](https://openjdk.org/jeps/444): Virtual Threads final từ JDK 21, ý nghĩa carrier/thread-per-task.
- [OpenJDK JEP 491 — Synchronize Virtual Threads without Pinning](https://openjdk.org/jeps/491): thay đổi pinning do monitor từ JDK 24, tránh dùng lời khuyên cũ.
- [Oracle JDK 27 — `Thread`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Thread.html): system properties scheduler của JDK implementation và `Thread.ofVirtual`.
- [Oracle JDK 27 — `jfr` command](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jfr.html): truy xuất virtual thread events từ recording.
- [Oracle JDK 27 — JSON Thread Dump Format](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.management/com/sun/management/doc-files/threadDump.html): schema/format của JSON dump khi xây tooling quan sát.

### 16.2. Kết luận

**Ghi nhớ:** Từ **JDK 24 (JDK-8337199)**, `jcmd <PID> Thread.vthread_scheduler` và `jcmd <PID> Thread.vthread_pollers` giúp **chẩn đoán virtual threads mà không phải lập tức tạo heap/thread dump nặng**. Lệnh đầu cho biết **scheduler, carrier workers, parallelism/queued tasks và delayed scheduling**, còn lệnh sau cho biết **read/write network I/O pollers và các registrations đang được quản lý**. **Scheduler queue không phải số virtual threads đang chờ socket, và poller registrations không phải tổng số virtual threads.** Hai lệnh vẫn hữu ích trên **JDK 25–27**; nên lấy **nhiều snapshots**, kết hợp **`VirtualThreadSchedulerMXBean`, thread dump, JFR, CPU và application tracing**, phân biệt trạng thái chờ I/O bình thường với starvation/backpressure thật, rồi mới quyết định thay scheduler hoặc code. Trên JDK 24+ còn phải cập nhật hiểu biết về **JEP 491**, không áp dụng máy móc lời khuyên pinning cũ từ JDK 21.
