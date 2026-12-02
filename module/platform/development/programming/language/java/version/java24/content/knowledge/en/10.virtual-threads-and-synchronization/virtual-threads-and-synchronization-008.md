# Thiết kế phép đo tác vụ I/O có khóa để đối chiếu hành vi

## 1. Mục tiêu: đo đúng tác động của `synchronized` trên virtual threads

**Virtual threads** là các thread nhẹ do JVM quản lý, hữu ích khi ứng dụng có nhiều tác vụ chờ I/O. Khi một virtual thread chờ socket, nó thường được **unmount** khỏi *carrier* (platform thread đang thực thi nó), giải phóng carrier cho virtual thread khác. Virtual threads **không làm một yêu cầu I/O riêng lẻ nhanh hơn**; lợi ích chủ yếu là khả năng xử lý nhiều yêu cầu đồng thời mà không cần một platform thread cho mỗi yêu cầu.

**JEP 491 — Synchronize Virtual Threads without Pinning** là cải tiến chính thức của **JDK 24**. Trên **JDK 21–23**, khi virtual thread chờ I/O bên trong `synchronized`, nó có thể bị **pin** vào carrier; carrier không được giải phóng trong lúc chờ. Từ **JDK 24**, việc giữ Java monitor thông thường khi chờ I/O **không còn là nguyên nhân pinning**; virtual thread có thể unmount. Chờ để vào monitor và `Object.wait()` cũng được cải thiện. Đây là thay đổi triển khai JVM, không yêu cầu cú pháp Java mới hay cờ `--enable-preview`.

Đề bài của chương **Virtual thread và synchronized** là thiết kế phép đo có thể tái lập cho ba trường hợp:

1. **I/O không có khóa**: đường cơ sở để biết giới hạn của socket, máy chủ và scheduler.
2. **I/O trong `synchronized`**: quan sát mức độ ảnh hưởng của monitor đến carrier trên JDK 21 và JDK 24.
3. **I/O trong `ReentrantLock`**: đối chứng cơ chế khóa không dựa trên Java monitor, vẫn bảo đảm loại trừ lẫn nhau.

Phép đo phải phân biệt **pinning của carrier** với **lock contention** (nhiều tác vụ tranh cùng khóa), bởi JEP 491 chỉ giải quyết cơ chế pinning do monitor; **không** loại bỏ giới hạn tuần tự hóa do chính khóa đặt ra.

> **Phạm vi phiên bản, cập nhật 11/2026:** Virtual threads là tính năng chuẩn từ Java 21 (JEP 444); cải tiến monitor của JEP 491 là tính năng chuẩn từ Java 24, tiếp tục có trong JDK mới hơn như Java 25 LTS. JDK 24 đã qua vòng cập nhật thông thường của Oracle và là bản non-LTS: sử dụng để đối chiếu hành vi lịch sử, sau đó ưu tiên triển khai trên một JDK đang được hỗ trợ (chẳng hạn 25 LTS) và đo lại với workload thật. Không áp dụng lời khuyên cũ “phải thay tất cả `synchronized` bằng `ReentrantLock` để tránh pinning” cho JDK 24+.

## 2. Hai loại chờ có thể khiến một phép đo gây hiểu nhầm

Giả sử 20 yêu cầu cùng truy cập mã sau:

```java
synchronized (sharedLock) {
    fetchFromRemoteService(); // I/O chặn
}
```

Cho dù JDK 24 giải phóng được carrier trong lúc chờ, **mỗi lần chỉ một yêu cầu giữ `sharedLock`**. Nếu I/O tốn 50 ms thì tổng thời gian hoàn thành 20 yêu cầu có thể gần 20 × 50 ms chỉ vì lock giữ suốt thời gian chờ. Không nên dùng ví dụ **một khóa toàn cục** để kết luận hiệu năng của JEP 491.

Để phân biệt hai tác động, hãy dùng **nhiều khóa độc lập** (ví dụ theo mã khách hàng hoặc các *stripe*) và giữ nguyên chính sách khóa giữa các lần chạy:

```text
                       96 tác vụ virtual thread
                                |
                      phân luồng theo key
                                |
                +---------------+---------------+
                |               |               |
             khóa #0         khóa #1         khóa #23
                |               |               |
           Socket.read()   Socket.read()   Socket.read()
                |               |               |
               I/O             I/O             I/O
                +---------------+---------------+
                         máy chủ loopback
```

Mỗi khóa vẫn bảo vệ tuần tự các tác vụ thuộc **cùng key**, nhưng các key khác có thể xử lý I/O song song. Trên JDK 21, nhiều virtual thread đang chờ I/O trong các `synchronized` độc lập có thể đồng thời **chiếm carrier**. Trên JDK 24, các tác vụ đang chờ có thể **nhường carrier**, cho phép tác vụ khác bắt đầu.

| Khái niệm | Triệu chứng | JDK 24 có tự khắc phục? |
| --- | --- | --- |
| **Pinning do `synchronized`** | Carrier bị giữ dù virtual thread đang chờ một phép I/O có thể unmount | **Có**, nhờ JEP 491 |
| **Lock contention** | Nhiều tác vụ phải đợi cùng một lock, chỉ một tác vụ vào critical section mỗi lần | **Không**; vẫn là quy tắc loại trừ lẫn nhau |
| **Máy chủ/DB quá tải** | Đầu vào nhiều hơn năng lực máy chủ, pool connection, rate limit hoặc DB | **Không**; cần giới hạn tải, backpressure |
| **Pinning trong native/FFM code** | JVM không thể unmount trong một số call native/foreign | **Chưa loại bỏ hoàn toàn**; cần kiểm tra bằng JFR |
| **CPU-bound** | Thread thực sự tính toán, ít chờ | Virtual thread không tăng tốc CPU |

## 3. Thiết kế thí nghiệm có đối chứng

Để kết quả có ý nghĩa, **giữ nguyên workload, code, cấu hình khóa và máy chủ**, chỉ thay đổi **JDK chạy phía client**. Các tham số khởi đầu:

| Tham số | Giá trị mẫu | Vai trò |
| --- | ---: | --- |
| Tổng yêu cầu mỗi lượt đo | 480 | Đủ nhiều để áp lực scheduler xuất hiện |
| Số yêu cầu tối đa đồng thời | 96 | Giới hạn socket, bộ nhớ và tải máy chủ |
| Số nhóm khóa (*stripes*) | 24 | Có nhiều vùng loại trừ nhau thay vì một khóa toàn cục |
| Độ trễ máy chủ giả lập | 40 ms | Tạo thời gian chờ I/O đủ dài để quan sát |
| Scheduler parallelism phía client | 4 carriers | Làm khác biệt carrier dễ thấy hơn trong thí nghiệm |
| Warm-up | 64 yêu cầu / chế độ | Giảm phần sai lệch do khởi tạo đầu tiên |
| Số lần đo mỗi chế độ | 3 | Báo cáo **trung vị**, tránh kết luận từ một lần |

**Ba chế độ đo chính** được chạy trên đúng một nguồn Java:

| Chế độ | Mô tả | Điều kiện bất biến |
| --- | --- | --- |
| `NO_LOCK` | Yêu cầu socket trực tiếp | Không có critical section |
| `SYNC_STRIPED` | `synchronized(monitors[key]) { socketRequest(); }` | 24 object monitors; cùng key vẫn tuần tự |
| `REENTRANT_STRIPED` | `lock[key].lock(); try { socketRequest(); } finally { unlock(); }` | Cùng key và phạm vi khóa như `SYNC_STRIPED` |

**Máy chủ và client ở hai JVM riêng biệt** để việc client bị pin trên Java 21 **không làm nghẽn luôn các thread phục vụ phản hồi của máy chủ**. Máy chủ chỉ nhận một byte, chờ 40 ms (mô phỏng dịch vụ ở xa) rồi trả một byte. Phía client **thật sự chờ bằng `Socket.getInputStream().read()`**. Không gọi `Thread.sleep()` trong client thay cho “I/O”: sleep là phép chờ thời gian, chỉ là phép thử bổ sung để cô lập cơ chế scheduling chứ không đo socket I/O.

**Lưu ý:** `Thread.sleep(40)` ở máy chủ là cách **mô phỏng thời gian xử lý từ xa**, trong khi client dùng **blocking network I/O thật qua TCP loopback**. Thí nghiệm này giúp quan sát cơ chế JVM nhưng không thay thế load test HTTP/JDBC thật với mạng, cơ sở dữ liệu và connection pool thật.

## 4. Chương trình Java dùng chung trên JDK 21 và JDK 24

Tạo tệp **`LockedIoBenchmark.java`**. Mã chỉ dùng API chuẩn có từ **Java 21**, nên có thể biên dịch một lần với `--release 21` rồi chạy cùng bytecode trên cả hai JVM. Nó không phụ thuộc JEP preview.

```java
import java.io.IOException;
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.net.ServerSocket;
import java.net.Socket;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Comparator;
import java.util.List;
import java.util.Locale;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.Semaphore;
import java.util.concurrent.locks.ReentrantLock;

public class LockedIoBenchmark {
    private static final int REQUESTS = 480;
    private static final int CONCURRENCY = 96;
    private static final int STRIPES = configuredStripes();
    private static final int DELAY_MS = 40;
    private static final int WARMUP_REQUESTS = 64;
    private static final int RUNS = 3;

    private static final Object[] MONITORS = new Object[STRIPES];
    private static final ReentrantLock[] LOCKS =
            new ReentrantLock[STRIPES];

    private static int configuredStripes() {
        int value = Integer.getInteger("bench.stripes", 24);
        if (value < 1) {
            throw new IllegalArgumentException("bench.stripes must be >= 1");
        }
        return value;
    }

    static {
        for (int i = 0; i < STRIPES; i++) {
            MONITORS[i] = new Object();
            LOCKS[i] = new ReentrantLock();
        }
    }

    private enum Mode {
        NO_LOCK, SYNC_STRIPED, REENTRANT_STRIPED
    }

    private record Result(
            Mode mode,
            double wallSeconds,
            double requestsPerSecond,
            double p50Millis,
            double p95Millis) {
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 2) {
            throw new IllegalArgumentException(
                    "Usage: java LockedIoBenchmark server|client <port>");
        }
        int port = Integer.parseInt(args[1]);
        if ("server".equals(args[0])) {
            runServer(port);
        } else if ("client".equals(args[0])) {
            runClient(port);
        } else {
            throw new IllegalArgumentException("Choose server or client");
        }
    }

    // Chạy trong JVM RIÊNG, có scheduler virtual thread của máy chủ.
    private static void runServer(int port) throws IOException {
        InetAddress loopback = InetAddress.getByName("127.0.0.1");
        try (ServerSocket listener = new ServerSocket(port, 256, loopback);
             ExecutorService workers =
                     Executors.newVirtualThreadPerTaskExecutor()) {
            System.out.println("Server ready on 127.0.0.1:" + port);
            while (true) {
                Socket accepted = listener.accept();
                workers.submit(() -> serveOne(accepted));
            }
        }
    }

    private static void serveOne(Socket accepted) {
        try (Socket socket = accepted) {
            if (socket.getInputStream().read() < 0) {
                return;
            }
            Thread.sleep(DELAY_MS); // Giả lập độ trễ xử lý bên server
            socket.getOutputStream().write(7);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
        } catch (IOException e) {
            System.err.println("Server I/O: " + e.getMessage());
        }
    }

    private static void request(InetSocketAddress address)
            throws IOException {
        try (Socket socket = new Socket()) {
            socket.connect(address, 3000);
            socket.setSoTimeout(15000);
            socket.getOutputStream().write(1);
            int response = socket.getInputStream().read(); // BLOCKING I/O
            if (response != 7) {
                throw new IOException("Invalid response: " + response);
            }
        }
    }

    private static void perform(
            Mode mode, int key, InetSocketAddress address)
            throws IOException {
        switch (mode) {
            case NO_LOCK -> request(address);
            case SYNC_STRIPED -> {
                synchronized (MONITORS[key]) {
                    request(address); // I/O trong Java monitor
                }
            }
            case REENTRANT_STRIPED -> {
                ReentrantLock lock = LOCKS[key];
                lock.lock();
                try {
                    request(address); // I/O trong lock tương đương
                } finally {
                    lock.unlock();
                }
            }
        }
    }

    private static Result measure(
            Mode mode, int count, InetSocketAddress address)
            throws Exception {
        Semaphore permits = new Semaphore(CONCURRENCY);
        long[] durations = new long[count];
        long wallStart = System.nanoTime();

        try (ExecutorService executor =
                     Executors.newVirtualThreadPerTaskExecutor()) {
            List<Future<?>> futures = new ArrayList<>(count);
            for (int i = 0; i < count; i++) {
                final int requestId = i;
                futures.add(executor.submit(() -> {
                    permits.acquire();
                    try {
                        long start = System.nanoTime();
                        perform(mode, requestId % STRIPES, address);
                        durations[requestId] = System.nanoTime() - start;
                    } finally {
                        permits.release();
                    }
                    return null;
                }));
            }
            // Future.get() ném lỗi nếu có request thất bại;
            // không in throughput như thể các request đều thành công.
            for (Future<?> future : futures) {
                future.get();
            }
        }

        double elapsed =
                (System.nanoTime() - wallStart) / 1_000_000_000.0;
        Arrays.sort(durations);
        double p50 = durations[(int) Math.ceil(count * 0.50) - 1] / 1e6;
        double p95 = durations[(int) Math.ceil(count * 0.95) - 1] / 1e6;
        return new Result(mode, elapsed, count / elapsed, p50, p95);
    }

    private static void runClient(int port) throws Exception {
        InetSocketAddress address =
                new InetSocketAddress("127.0.0.1", port);

        System.out.println("JDK = " + Runtime.version());
        System.out.println("Scheduler parallelism = "
                + System.getProperty(
                        "jdk.virtualThreadScheduler.parallelism",
                        "(default)"));
        System.out.println("STRIPES = " + STRIPES
                + ", CONCURRENCY = " + CONCURRENCY
                + ", REQUESTS = " + REQUESTS);

        for (Mode mode : Mode.values()) {
            measure(mode, WARMUP_REQUESTS, address);

            List<Result> samples = new ArrayList<>();
            for (int i = 0; i < RUNS; i++) {
                samples.add(measure(mode, REQUESTS, address));
            }
            samples.sort(Comparator.comparingDouble(Result::wallSeconds));
            Result median = samples.get(RUNS / 2);
            System.out.printf(Locale.ROOT,
                    "%-20s wall=%.3fs  rps=%.1f  "
                            + "p50=%.1fms  p95=%.1fms%n",
                    median.mode(), median.wallSeconds(),
                    median.requestsPerSecond(),
                    median.p50Millis(), median.p95Millis());
        }
    }
}
```

### Vì sao mã này tạo được phép đo tương đối công bằng?

- Cùng **`LockedIoBenchmark.class`** chạy ở mọi client JDK, không thay thuật toán theo phiên bản.
- Mỗi request có cùng giao thức TCP: kết nối loopback, gửi 1 byte, chờ phản hồi 1 byte; server dùng virtual thread độc lập và chờ 40 ms **ngoài khóa**.
- Với hai chế độ khóa, **cùng phép ánh xạ `requestId % STRIPES`** và cùng thời gian giữ khóa; khác biệt chính là monitor với `ReentrantLock`.
- `Semaphore(CONCURRENCY)` giới hạn số request đang được phục vụ; `ExecutorService` vẫn tạo virtual thread theo tác vụ, không xây một pool virtual thread tái sử dụng.
- `Future.get()` buộc mọi request kết thúc thành công. Nếu socket timeout, kết nối bị từ chối hoặc task lỗi, **phép đo thất bại** thay vì xuất số đẹp sai.
- Sử dụng `System.nanoTime()` cho khoảng thời gian, không dùng `currentTimeMillis()` để đo duration.
- `p50` và `p95` đo **thời gian từ sau khi giành permit tới lúc I/O hoàn thành**, nên bao gồm **thời gian đợi lock và chờ socket**, nhưng **không bao gồm** thời gian xếp hàng chờ `Semaphore`. `wall` và `rps` bao gồm toàn bộ lượt đo. Nếu cần *end-to-end response latency* tại hệ thống thật, phải bắt đầu thời gian trước hàng chờ admission.

## 5. Cách chạy và so sánh Java 21 với Java 24/25

### Bước 1 – Biên dịch một lần cho Java 21

Chọn compiler JDK 21 trở lên; dùng `--release 21` để sinh class tương thích với cả JDK 21 và JDK 24:

```bash
javac --release 21 LockedIoBenchmark.java
```

Java 21 đã hỗ trợ `Executors.newVirtualThreadPerTaskExecutor()`, `Thread.ofVirtual()` và try-with-resources đối với `ExecutorService`. **Không cần `--enable-preview`** cho chương trình đo. Có thể dùng `javap -verbose LockedIoBenchmark` để xem bytecode major version **65** (Java 21); chạy đúng cùng class file giúp tránh khác biệt compiler.

### Bước 2 – Khởi chạy server trong terminal riêng

Dùng **JDK 24 hoặc 25** cho máy chủ, để scheduler của máy chủ không cùng tiến trình với client bị pin của JDK 21:

```bash
java LockedIoBenchmark server 9090
```

Đợi thông báo:

```text
Server ready on 127.0.0.1:9090
```

Giữ terminal server hoạt động trong suốt các lượt đo. Server chỉ bind `127.0.0.1`, **không mở cổng ra mạng bên ngoài**. Nếu cổng 9090 bận, chọn một cổng loopback trống rồi dùng **cùng cổng** ở lệnh client.

### Bước 3 – Chạy client với JDK 21 (đối chứng pinning cũ)

Trong terminal khác, chọn `java` của **JDK 21**; xác thực bằng `java -version` trước khi chạy:

```bash
java -Djdk.virtualThreadScheduler.parallelism=4 \
     -Dbench.stripes=24 \
     LockedIoBenchmark client 9090
```

Trên **Windows PowerShell**, dùng **một dòng**, không dùng dấu `\` để tiếp tục dòng:

```powershell
java -Djdk.virtualThreadScheduler.parallelism=4 -Dbench.stripes=24 LockedIoBenchmark client 9090
```

### Bước 4 – Chạy cùng client bằng JDK 24, rồi JDK 25

Đổi **`java` trỏ tới JDK 24**, xác nhận `java -version`, rồi chạy **y nguyên** lệnh client (giữ số tasks, scheduler parallelism, stripes và server):

```bash
java -Djdk.virtualThreadScheduler.parallelism=4 -Dbench.stripes=24 LockedIoBenchmark client 9090
```

Có thể lặp lại với JDK 25 LTS hoặc JDK đang được hỗ trợ ở môi trường triển khai. Không nên giả định JDK 24 thắng mọi phiên bản/việc dùng JDK mới luôn nhanh hơn: JIT, GC, OS, driver và tài nguyên có thể thay đổi.

### Bước 5 – Thử tình huống khóa toàn cục

Đổi **chỉ số stripe** từ 24 xuống **1**, giữ nguyên mọi cấu hình khác:

```bash
java -Djdk.virtualThreadScheduler.parallelism=4 -Dbench.stripes=1 LockedIoBenchmark client 9090
```

Với một stripe, mọi yêu cầu trong `SYNC_STRIPED` hoặc `REENTRANT_STRIPED` phải **đi qua cùng một critical section**. Nếu I/O mỗi yêu cầu cần khoảng 40 ms, chỉ riêng tuần tự hóa có thể làm tổng wall-time tăng mạnh **trên cả hai JDK**. Đây là mẫu đối chứng quan trọng chứng minh **đã hết pinning không đồng nghĩa hết bottleneck do khóa**.

**Lưu ý khi chạy:** Lệnh shell dùng tên `java` đang có trên `PATH`. Nếu cài nhiều JDK, có thể chỉ rõ đường dẫn tới `bin/java` của từng bản để tránh chạy nhầm; luôn ghi lại kết quả `java -version` và giá trị `JDK = ...` mà chương trình in ra.

## 6. Cách lập bảng kết quả và đọc dữ liệu

Chương trình in số **được đo trên máy thực**, không có thời gian/throughput cố định được bảo đảm. Dùng bảng sau để điền kết quả từ mỗi lần chạy:

| JDK client | Stripes | Chế độ | Wall (s) | Requests/s | p50 (ms) | p95 (ms) |
| --- | ---: | --- | ---: | ---: | ---: | ---: |
| JDK 21 | 24 | `NO_LOCK` | (đo) | (đo) | (đo) | (đo) |
| JDK 21 | 24 | `SYNC_STRIPED` | (đo) | (đo) | (đo) | (đo) |
| JDK 21 | 24 | `REENTRANT_STRIPED` | (đo) | (đo) | (đo) | (đo) |
| JDK 24 | 24 | `NO_LOCK` | (đo) | (đo) | (đo) | (đo) |
| JDK 24 | 24 | `SYNC_STRIPED` | (đo) | (đo) | (đo) | (đo) |
| JDK 24 | 24 | `REENTRANT_STRIPED` | (đo) | (đo) | (đo) | (đo) |
| JDK 24 | 1 | `SYNC_STRIPED` | (đo) | (đo) | (đo) | (đo) |

**Diễn giải kết quả thường kỳ vọng**, chưa phải số liệu đo:

- `NO_LOCK`: cho biết throughput mà workload và server có thể đạt khi không có critical section. Đây là **đường cơ sở** cho cả hai JDK.
- `SYNC_STRIPED` trên JDK 21: nhiều I/O đang chờ **giữ carrier**; khi scheduler parallelism nhỏ, wall-time và độ trễ có thể tăng rõ.
- `REENTRANT_STRIPED` trên JDK 21: khóa vẫn tuần tự theo key nhưng **không pin carrier theo cơ chế monitor cũ**; thường thể hiện tốt hơn `SYNC_STRIPED` khi thời gian chờ I/O dài.
- `SYNC_STRIPED` trên JDK 24+: sự khác biệt do **pinning của monitor** về cơ bản biến mất; thông lượng thường tiến gần đối chứng `REENTRANT_STRIPED`, nhưng có thể còn khác biệt về chi phí lock và contention.
- `SYNC_STRIPED` khi `stripes=1`: chậm do **một khóa toàn cục**, không thể quy mọi khác biệt cho pinning.

**Không kết luận từ một con số rps.** Kiểm tra cả p95, tỷ lệ request thành công, số lỗi timeout, CPU của cả hai tiến trình, thời gian GC, số kết nối đang mở và mức tải của server. Nên lặp lại với thứ tự chạy chế độ được **đảo/luân phiên** để giảm thiên lệch do JIT, CPU turbo, cache hoặc máy nóng dần. Thí nghiệm trên dùng 3 lần theo cùng thứ tự để dễ hiểu; khi báo cáo kết quả chuyên nghiệp cần tăng số lượt/đổi thứ tự và dùng công cụ benchmark/load testing phù hợp.

### Giới hạn lý thuyết hữu ích để tự kiểm tra

Với `stripes = 24` và mỗi request giữ khóa khoảng 40 ms, **giới hạn lý tưởng do lock** ở hai chế độ có khóa là xấp xỉ `24 / 0,040 = 600 requests/s`; trên thực tế thấp hơn do tạo kết nối, scheduler, lệch tải theo key và máy chủ. `NO_LOCK` có thể cao hơn vì không bị 24 khóa giới hạn. Khi `stripes = 1`, giới hạn do critical section khoảng `1 / 0,040 = 25 requests/s`. Các con số này **chỉ minh họa giới hạn lý thuyết, không phải kết quả benchmark hay cam kết hiệu năng**.

## 7. Dùng Java Flight Recorder (JFR) để kiểm chứng pinning

Chỉ nhìn rps không chứng minh được pinning. **JFR** cung cấp sự kiện `jdk.VirtualThreadPinned` khi virtual thread bị giữ trên carrier quá ngưỡng. Tài liệu Java 24/25 nêu ngưỡng mặc định **20 ms**; sự kiện vẫn tồn tại để phát hiện các trường hợp pinning **còn lại**, đặc biệt liên quan native/foreign code.

Trên **client JDK 21**, có thể ghi một lượt đo:

```bash
java -Djdk.virtualThreadScheduler.parallelism=4 \
     -Dbench.stripes=24 \
     -XX:StartFlightRecording=filename=client21.jfr,settings=profile,dumponexit=true \
     LockedIoBenchmark client 9090

jfr print --events jdk.VirtualThreadPinned,jdk.VirtualThreadSubmitFailed client21.jfr
```

Trên **client JDK 24** cùng thông số:

```bash
java -Djdk.virtualThreadScheduler.parallelism=4 \
     -Dbench.stripes=24 \
     -XX:StartFlightRecording=filename=client24.jfr,settings=profile,dumponexit=true \
     LockedIoBenchmark client 9090

jfr print --events jdk.VirtualThreadPinned,jdk.VirtualThreadSubmitFailed client24.jfr
```

Khi dùng Windows PowerShell, viết mỗi lệnh `java ...` trên **một dòng**. Nếu muốn giảm nhiễu, ghi các bản JFR riêng cho từng chế độ bằng cách tách chế độ chạy trong chương trình trước khi đo chuyên sâu; file JFR ở đây chứa **cả ba chế độ**.

**Cách đọc đúng:**

- JDK 21 có thể ghi nhiều `jdk.VirtualThreadPinned` trong thời gian `SYNC_STRIPED` nếu việc chờ đủ lâu; stack trace gợi ý vị trí gây pinning. JDK 24 không còn pin chỉ vì Java monitor trong cùng tình huống.
- **Không có event** không chứng minh chắc chắn “không có pinning” vì còn ngưỡng thời gian, cấu hình JFR và phạm vi phát hiện sự kiện. Kết hợp stack trace, throughput, độ trễ và thread dump.
- `jdk.VirtualThreadSubmitFailed` cho biết vấn đề scheduler/submit, không phải tên gọi khác của pinning.
- Cờ lịch sử `-Djdk.tracePinnedThreads=full` từng hữu ích trên **JDK 21–23** nhưng **đã bị loại bỏ từ JDK 24**. **Không áp dụng nó như hướng dẫn chẩn đoán hiện tại**; dùng JFR hoặc JDK Mission Control trên JDK mới.

Để kiểm tra số virtual thread đang chờ socket và trạng thái scheduler, có thể lấy thread dump:

```bash
jcmd <PID> Thread.dump_to_file -format=text threads.txt
```

Thay `<PID>` bằng PID của **client đang chạy**. Thread dump là ảnh chụp tại thời điểm lấy, không thay thế kết quả thống kê của nhiều lượt benchmark.

## 8. Các sai lầm trong thiết kế benchmark và cách sửa

| Sai lầm | Vì sao sai | Sửa như thế nào |
| --- | --- | --- |
| Dùng một `static synchronized` bao toàn bộ request | Tất cả request tuần tự; che mất khác biệt do pinning | Thử nhiều monitor độc lập để quan sát carrier, sau đó thêm thí nghiệm một monitor để đo contention |
| Chỉ dùng `Thread.sleep` và gọi đó là benchmark I/O | Sleep không thực hiện network/disk I/O | Dùng `Socket.read`, HTTP hoặc JDBC thật; có thể dùng sleep bổ sung để cô lập scheduler |
| Chạy server và client cùng JVM trên Java 21 | Carrier bị pin ở client có thể làm server không có thread phản hồi, dẫn tới kết quả khó diễn giải | Chạy server trên JVM riêng; nếu có thể tách cả host máy chủ |
| So sánh với pool platform thread 4 thread rồi kết luận “virtual luôn nhanh hơn” | Đã đồng thời thay loại thread và giới hạn concurrency | Giữ nguyên loại thread trong benchmark pinning; tạo bài đo riêng nếu cần so platform vs virtual |
| Không giới hạn concurrency | Cạn file descriptor/socket, server quá tải, timeout nhiều | Dùng `Semaphore`, đo tỷ lệ lỗi và nâng concurrency có kiểm soát |
| Không chờ `Future.get()` | Có thể in xong trong lúc request vẫn đang chạy hoặc exception bị bỏ qua | Chờ toàn bộ Future; coi bất kỳ lỗi request nào là kết quả không hợp lệ |
| Đo bằng `currentTimeMillis` hoặc thời gian mỗi request đã xếp hàng nhưng không ghi chú | Đồng hồ hệ thống và ngữ nghĩa latency không rõ | Dùng `nanoTime`; công bố latency có/không có thời gian chờ admission |
| Dùng các JDK khác nhau và biên dịch nguồn bằng mỗi JDK ở mức release khác | Khác classfile/API/cú pháp có thể làm đối chứng thay đổi | Biên dịch một lần với `--release 21`, chạy cùng class trên JDK 21 và 24 |
| Báo cáo một lần đo và bỏ qua JIT/GC | Noise dễ lớn hơn khác biệt muốn quan sát | Warm-up, chạy nhiều lần, dùng median/p95 và quan sát GC/CPU |
| Thấy JDK 24 không còn pin do monitor rồi giữ lock xuyên I/O ở mọi nơi | Lock contention và giữ tài nguyên vẫn có thể gây bottleneck | Chỉ khóa phần cập nhật trạng thái thật sự cần thiết; xem xét tách I/O ra ngoài critical section khi bảo toàn đúng tính nhất quán |
| Áp dụng `-Djdk.tracePinnedThreads` cho JDK 24+ | Cờ chẩn đoán đã được bỏ khỏi JDK 24 | Dùng JFR `jdk.VirtualThreadPinned` và thread dumps trên JDK hiện tại |

## 9. Đưa kết quả vào quyết định thiết kế hệ thống

### 9.1. Sau Java 24, có cần thay `synchronized` bằng `ReentrantLock`?

**Không bắt buộc.** Chọn dựa trên **ngữ nghĩa khóa**:

- `synchronized` ngắn và rõ ràng, tự nhả monitor khi thoát block, phù hợp với nhiều đoạn bảo vệ trạng thái bộ nhớ.
- `ReentrantLock` hữu ích khi cần `tryLock`, timeout khi lấy khóa, `lockInterruptibly`, nhiều `Condition` hoặc chính sách fairness. Phải `unlock` trong `finally`.
- Nếu cả hai loại đều giữ khóa qua I/O chậm, **cả hai vẫn serialize request cùng key**. Cách cải thiện hiệu quả hơn có thể là giảm phạm vi critical section, chia nhỏ khóa theo key thực hoặc thay đổi mô hình phối hợp, nhưng phải bảo vệ đúng invariant.
- Dù JEP 491 giải quyết pinning của **Java monitor**, JNI, native code, foreign function và một số đường đi JVM đặc thù vẫn có thể làm virtual thread pin carrier. Kiểm tra bằng JFR thay vì khẳng định mọi đường gọi đều có thể unmount.

### 9.2. Hiệu năng tốt không có nghĩa hệ thống chịu tải vô hạn

Virtual threads làm việc chờ I/O trở nên rẻ hơn về phía JVM, nhưng **downstream connection pool, max connections, rate limit, số file descriptor, băng thông và thời gian phản hồi dịch vụ** vẫn tạo giới hạn thực. Dùng `Semaphore` hoặc cơ chế admission/backpressure ở **ranh giới tài nguyên khan hiếm**, không cố “pool virtual threads” vì virtual threads được thiết kế để tạo theo tác vụ và kết thúc sau tác vụ.

### 9.3. Mở rộng benchmark khi chuyển sang ứng dụng thật

Trong ứng dụng HTTP/JDBC, tạo các kịch bản:

1. **Một khóa toàn cục** bảo vệ cache/connection pool; đo lock contention và tail latency.
2. **Khóa theo key** cho dữ liệu độc lập; đo mức tăng throughput khi tăng số key/stripes.
3. **Không giữ khóa trong I/O**, chỉ giữ lock khi đọc/sửa trạng thái chia sẻ nếu thiết kế cho phép; đo lại tỷ lệ lỗi/invariant đúng.
4. **JDBC/HTTP thực** với connection pool giới hạn và timeout; ghi p50/p95/p99, tỷ lệ lỗi, GC, CPU và JFR.

Một cải tiến throughput chỉ có ý nghĩa khi **nghiệp vụ đúng**, số request hoàn thành không thiếu và mức sử dụng tài nguyên nằm trong giới hạn. Không suy luận về production dựa trên server loopback giả lập 40 ms.

## 10. Checklist và bài tự kiểm tra

- [ ] Phân biệt **carrier pinning**, **monitor contention**, **network I/O latency** và **downstream saturation**.
- [ ] Chạy cùng bytecode Java 21 trên client JDK 21, 24 hoặc JDK LTS hiện tại; xác nhận `java -version`.
- [ ] Đặt server trong JVM riêng; giữ cùng server, request count, concurrency, stripes và delay giữa các lượt.
- [ ] Thử `NO_LOCK`, `SYNC_STRIPED` và `REENTRANT_STRIPED` với nhiều khóa độc lập.
- [ ] Đo wall-time, requests/s, p50/p95; thu lỗi/timeouts, ghi JFR khi cần kiểm chứng nguyên nhân.
- [ ] Đổi số stripe thành **1** để chứng minh bottleneck do một lock vẫn tồn tại ở JDK 24.
- [ ] Không phụ thuộc vào `-Djdk.tracePinnedThreads` trên JDK 24+; dùng `jdk.VirtualThreadPinned` của JFR.
- [ ] Khi đề xuất chỉnh sửa `synchronized`, cân nhắc giữ tính đúng đắn của dữ liệu và giảm critical section trước khi chọn loại khóa mới.

**Câu hỏi:** Nếu JDK 24 cho phép virtual thread unmount ngay trong `synchronized`, tại sao 100 request dùng cùng một khóa vẫn chậm? **Vì khóa chỉ cho phép một request vào critical section tại một thời điểm**, bất kể carrier có bị pin hay không.

**Câu hỏi:** Nếu trên JDK 21, `REENTRANT_STRIPED` tốt hơn `SYNC_STRIPED` nhưng trên JDK 24 gần tương đương, điều đó gợi ý gì? **Phù hợp với giả thuyết pinning do Java monitor đã được khắc phục**, nhưng cần xác nhận bằng JFR và loại trừ sự khác biệt tài nguyên/máy chủ.

**Câu hỏi:** Dùng một `Thread.sleep(40)` trong client có đo được hiệu năng socket read của JDK 24 không? **Không.** Nó chỉ đo sự chờ scheduler; thí nghiệm chính phải thực hiện I/O chặn thật như `Socket.read`.

## Tài liệu tham khảo chính thức và cập nhật

- [OpenJDK — JEP 491: Synchronize Virtual Threads without Pinning](https://openjdk.org/jeps/491): thay đổi chính thức từ Java 24 đối với monitor, chờ monitor và `Object.wait()`.
- [OpenJDK — JEP 444: Virtual Threads](https://openjdk.org/jeps/444): virtual threads trở thành tính năng chính thức từ Java 21.
- [Oracle Java 21 — Virtual Threads](https://docs.oracle.com/en/java/javase/21/core/virtual-threads.html): mô tả giới hạn pinning do `synchronized` trong Java 21; dùng làm **đối chứng phiên bản cũ**, không phải hướng dẫn áp dụng lại workaround cũ trên JDK 24.
- [Oracle Java 24 — Virtual Threads](https://docs.oracle.com/en/java/javase/24/core/virtual-threads.html): virtual threads, carrier, residual pinning, JFR, thread dump và nguyên tắc vận hành trên Java 24.
- [Oracle Java 25 — Virtual Threads](https://docs.oracle.com/en/java/javase/25/core/virtual-threads.html): đối chiếu tài liệu của JDK LTS mới hơn.
- [Oracle Java SE 24 — `Executors.newVirtualThreadPerTaskExecutor()`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/concurrent/Executors.html#newVirtualThreadPerTaskExecutor()): executor tạo virtual thread mới cho mỗi tác vụ.
- [Oracle Java SE 24 — `Semaphore`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/concurrent/Semaphore.html) và [`ReentrantLock`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/concurrent/locks/ReentrantLock.html): giới hạn concurrency, tính chất khóa và xử lý `unlock`.
