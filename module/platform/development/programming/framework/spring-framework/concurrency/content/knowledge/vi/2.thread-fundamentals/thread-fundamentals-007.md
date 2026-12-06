# Chờ tài nguyên khác với sử dụng CPU

Một request mất 800 ms chưa chắc đã dùng CPU trong 800 ms. Nó có thể chỉ tính toán 20 ms, sau đó dành phần lớn thời gian chờ truy vấn cơ sở dữ liệu hoặc phản hồi HTTP. Nếu coi toàn bộ 800 ms là công việc của CPU, ta sẽ chọn sai số thread và thường xử lý sai điểm nghẽn.

Trong chương **Nền tảng luồng** của **Spring Concurrency (`SPRING_CONCURRENCY`)**, sự phân biệt này là cơ sở để hiểu `TaskExecutor`, `@Async`, `CompletableFuture`, lập lịch và virtual threads. Trước khi chọn cơ chế chạy đồng thời, cần biết tác vụ cần CPU, đang chờ điều gì và tài nguyên nào giới hạn số công việc có thể tiến triển cùng lúc.

Sau bài này, bạn có thể:

- Phân biệt thời gian trôi qua, thời gian CPU và thời gian chờ.
- Nhận diện tác vụ thiên về tính toán, thiên về chờ và tác vụ hỗn hợp.
- Giải thích vì sao tăng số thread có thể giúp một hệ thống nhưng làm hệ thống khác chậm hơn.
- Chọn điểm quan sát và giới hạn đồng thời phù hợp cho một luồng xử lý trong Spring.

## 1. Ba đại lượng không được đánh đồng

### 1.1. Thời gian trôi qua

**Elapsed time**, thường gọi là wall-clock time, là khoảng thời gian từ lúc bắt đầu đến lúc kết thúc một thao tác. Với phép đo khoảng thời gian trong Java, `System.nanoTime()` phù hợp hơn việc lấy hiệu hai lần đọc đồng hồ lịch vì nó phục vụ đo thời lượng.

Người dùng cảm nhận thời gian này. Nó có thể bao gồm:

- Chờ được nhận và chờ trong hàng đợi executor.
- Chờ hệ điều hành cấp CPU cho thread.
- Thực thi mã Java hoặc mã native.
- Chờ khóa, connection, dữ liệu từ mạng hoặc thiết bị lưu trữ.
- Những lần dừng ảnh hưởng đến quá trình thực thi, chẳng hạn pause của JVM.

Ranh giới phép đo quyết định phần nào được tính. Nếu bắt đầu đo bên trong `Runnable`, thời gian tác vụ nằm trong hàng đợi trước đó sẽ không xuất hiện trong số đo.

### 1.2. Thời gian CPU

**CPU time** là lượng thời gian bộ xử lý thực sự thực thi công việc được quy cho thread hoặc tiến trình. Khi một thread dừng để chờ dữ liệu mạng, phần thời gian chờ đó không được tính như thể thread vẫn liên tục chạy lệnh trên CPU.

Ví dụ về công việc thường tiêu thụ CPU:

- Tính toán số học, xử lý thuật toán và tìm kiếm trong bộ nhớ.
- Nén dữ liệu, tính hàm băm hoặc xử lý ảnh.
- Phân tích, biến đổi và tuần tự hóa một lượng dữ liệu lớn.

Một request có thể dùng nhiều thread. Vì vậy, CPU time của riêng thread tiếp nhận request không đại diện cho toàn bộ chi phí CPU của request nếu nó giao việc sang executor khác.

### 1.3. Thời gian chờ

Thời gian chờ xuất hiện khi công việc chưa thể tiếp tục dù chưa có thêm phép tính hữu ích để thực hiện tại thời điểm đó. Nguyên nhân có thể nằm ở trong hoặc ngoài tiến trình:

| Đang chờ gì? | Ví dụ | Tài nguyên hoặc điều kiện cần kiểm tra |
|---|---|---|
| Dữ liệu bên ngoài | JDBC đọc kết quả truy vấn, HTTP client chờ phản hồi | Database, mạng, dịch vụ đích, timeout |
| Suất sử dụng tài nguyên | Chờ mượn một connection từ pool | Giới hạn pool, thời gian giữ connection |
| Quyền truy cập trạng thái chung | Chờ monitor của `synchronized` hoặc một lock | Vùng găng, thứ tự khóa, mức tranh chấp |
| Thời điểm trong tương lai | `Thread.sleep`, tác vụ chưa tới lịch chạy | Thiết kế lịch, thời hạn, cơ chế đánh thức |
| Kết quả công việc khác | `Future.get()`, `CompletableFuture.join()` | Phụ thuộc giữa tác vụ, executor thực thi |
| CPU để được chạy | Thread có thể chạy nhưng chưa được scheduler chọn | Mức cạnh tranh CPU, số thread có thể chạy |

Một thread có thể chờ mà gần như không dùng CPU. Tuy nhiên, **chờ không có nghĩa là miễn phí**: nó vẫn có thể giữ bộ nhớ, connection, transaction, lock hoặc một vị trí trong giới hạn đồng thời của ứng dụng.

## 2. Cùng một độ trễ, hai loại nhu cầu tài nguyên

Xét hai tác vụ đều có elapsed time gần 500 ms khi chạy riêng lẻ:

```text
Tác vụ A: [================ CPU 500 ms ================]
Tác vụ B: [CPU 10 ms][-------- chờ HTTP 480 ms --------][CPU 10 ms]
```

Nếu máy chỉ có một CPU hiệu dụng và có hai tác vụ A, chúng không thể cùng nhận 500 ms năng lực tính toán trong cùng một khoảng 500 ms. Hai thread chỉ giúp xen kẽ việc thực thi; chúng vẫn chia sẻ cùng năng lực CPU.

Với hai tác vụ B, khoảng chờ HTTP của tác vụ này có thể trùng với khoảng chờ của tác vụ kia. CPU có thể xử lý tác vụ khác khi một thread đang chờ. Cho phép nhiều tác vụ B cùng tồn tại có thể tăng thông lượng nếu HTTP server và các tài nguyên liên quan còn khả năng phục vụ.

Phân loại thường dùng:

| Loại tác vụ | Đặc điểm chính | Khi tăng số thread |
|---|---|---|
| Thiên về CPU, hay CPU-bound | Thời gian chủ yếu dành cho tính toán | Nhanh chóng chạm giới hạn CPU; thêm thread có thể chỉ tăng cạnh tranh |
| Thiên về chờ, thường gọi I/O-bound khi chờ I/O | Phần lớn thời gian đợi dữ liệu hoặc dịch vụ | Có thể che lấp thời gian chờ, đến khi chạm giới hạn khác |
| Hỗn hợp | Xen kẽ tính toán, I/O và truy cập trạng thái chung | Phải đo từng giai đoạn và kiểm tra tài nguyên hạ nguồn |

Đây là cách mô tả hành vi của workload dưới điều kiện cụ thể, không phải nhãn cố định của một method. Một thao tác đọc file có thể chuyển từ chờ thiết bị sang chủ yếu xử lý dữ liệu trong bộ nhớ khi cache nóng. Một HTTP client cũng có thể dùng đáng kể CPU để giải mã, giải nén và parse nội dung phản hồi.

## 3. Một request Spring thường đi qua nhiều giai đoạn

Giả sử một API tạo báo cáo thực hiện các bước sau:

```text
Nhận request
    -> chờ trong executor
    -> kiểm tra dữ liệu: CPU
    -> chờ lấy connection
    -> chạy truy vấn và chờ kết quả
    -> dựng báo cáo: CPU
    -> gọi dịch vụ lưu trữ và chờ phản hồi
    -> trả kết quả
```

Không nên quyết định “API này cần pool lớn” chỉ vì nó có một lần gọi HTTP. Cần biết:

1. Bao nhiêu thời gian dành cho từng giai đoạn?
2. Thread nào thực hiện từng giai đoạn?
3. Trong lúc chờ, tác vụ còn giữ tài nguyên nào?
4. Bao nhiêu tác vụ có thể cùng truy cập tài nguyên đó?
5. Khi hết khả năng tiếp nhận, công việc bị từ chối hay tiếp tục tích lũy ở đâu?

Ví dụ, một tác vụ giữ transaction và connection trong khi chờ dịch vụ lưu trữ có thể làm cạn connection pool dù CPU còn nhàn. Thêm thread cho executor sẽ khiến nhiều tác vụ cùng chờ connection hơn; nó không trực tiếp làm truy vấn hoặc dịch vụ lưu trữ nhanh hơn.

Với singleton bean trong Spring, các method của cùng một bean cũng có thể được nhiều thread gọi đồng thời. Nếu mọi request phải đi qua một vùng `synchronized` dài, trạng thái chung trở thành điểm tuần tự hóa. Tăng executor không làm vùng găng đó chạy song song; việc cần xem xét là phạm vi khóa và cách tổ chức trạng thái.

## 4. Quan sát sự khác biệt bằng một chương trình Java nhỏ

Ví dụ dưới đây so sánh elapsed time với CPU time của **chính thread đang chạy phép đo**. Nó dùng `Thread.sleep` để mô phỏng một khoảng tạm dừng; `sleep` không thay thế phép thử HTTP hay JDBC thật.

```java
import java.lang.management.ManagementFactory;
import java.lang.management.ThreadMXBean;
import java.util.function.LongSupplier;

public class CpuVsWaitDemo {
    private static final ThreadMXBean THREADS =
            ManagementFactory.getThreadMXBean();

    public static void main(String[] args) {
        if (!THREADS.isCurrentThreadCpuTimeSupported()) {
            System.out.println("JVM này không hỗ trợ CPU time của thread hiện tại");
            return;
        }
        if (!THREADS.isThreadCpuTimeEnabled()) {
            THREADS.setThreadCpuTimeEnabled(true);
        }

        measure("tinh-so-nguyen-to", () -> countPrimes(400_000));
        measure("tam-dung", CpuVsWaitDemo::pause);
    }

    private static void measure(String name, LongSupplier work) {
        long cpuStart = THREADS.getCurrentThreadCpuTime();
        long elapsedStart = System.nanoTime();

        long result = work.getAsLong();

        long elapsedNanos = System.nanoTime() - elapsedStart;
        long cpuNanos = THREADS.getCurrentThreadCpuTime() - cpuStart;
        System.out.printf(
                "%s: elapsed=%.2f ms, cpu=%.2f ms, result=%d%n",
                name,
                elapsedNanos / 1_000_000.0,
                cpuNanos / 1_000_000.0,
                result);
    }

    private static long countPrimes(int limit) {
        long count = 0;
        for (int n = 2; n <= limit; n++) {
            boolean prime = true;
            for (int divisor = 2; divisor <= n / divisor; divisor++) {
                if (n % divisor == 0) {
                    prime = false;
                    break;
                }
            }
            if (prime) {
                count++;
            }
        }
        return count;
    }

    private static long pause() {
        try {
            Thread.sleep(300);
            return 0;
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException("Phép đo bị ngắt", ex);
        }
    }
}
```

Chạy bằng JDK có hỗ trợ API đo CPU time của platform thread:

```shell
javac CpuVsWaitDemo.java
java CpuVsWaitDemo
```

Điều cần quan sát là **hình dạng kết quả**, không phải một con số cố định:

- Tác vụ đếm số nguyên tố dùng CPU đáng kể; elapsed time còn chịu ảnh hưởng của việc tranh CPU và môi trường chạy.
- Tác vụ tạm dừng có elapsed time ít nhất xấp xỉ khoảng yêu cầu ngủ, thường lớn hơn CPU time rất nhiều. Thời điểm được chạy lại phụ thuộc scheduler.
- CPU time và elapsed time của một thread được đo ở hai thời điểm hơi khác nhau, nên không nên dùng sai số rất nhỏ để suy ra kết luận.

Đây là minh họa khái niệm, không phải benchmark đáng tin cậy để chốt kích thước pool. JIT, warm-up, tải máy và chi phí đo đều ảnh hưởng kết quả. Với virtual threads, không được mặc nhiên coi API đo CPU time theo thread này là một phép đo tương đương; cần chọn công cụ và kiểm tra khả năng hỗ trợ của JVM đang sử dụng.

## 5. Vì sao thêm thread có lúc hữu ích, có lúc gây hại?

### 5.1. Với công việc thiên về CPU

Nếu các core CPU hiệu dụng đều bận tính toán hữu ích, thêm thread không sinh thêm năng lực tính toán. Các thread tranh nhau thời gian chạy và có thể làm tăng:

- Chuyển ngữ cảnh giữa các thread.
- Tranh chấp bộ nhớ, cache và băng thông bộ nhớ.
- Tranh chấp lock hoặc cấu trúc dữ liệu chung.
- Độ trễ của request khác đang dùng chung CPU.

Số worker xấp xỉ năng lực CPU khả dụng là một điểm bắt đầu để thử nghiệm cho công việc CPU tương đối độc lập. Đây không phải quy tắc cứng. Giới hạn CPU của container, GC, các thread khác trong JVM và tải của tiến trình khác đều ảnh hưởng lựa chọn.

Một máy có nhiều core không đảm bảo một tác vụ đơn lẻ chạy nhanh tương ứng. Tác vụ phải được chia thành các phần có thể chạy song song, và chi phí phối hợp phải đủ nhỏ.

### 5.2. Với công việc chờ I/O

Nếu một worker đang chờ HTTP, worker khác có thể thực thi phần CPU của một tác vụ khác. Do đó, số công việc đang được xử lý đồng thời có thể lớn hơn số core mà CPU chưa bão hòa.

Nhưng mỗi hệ thống có thêm các trần năng lực:

- Số connection tới database hoặc HTTP server.
- Giới hạn request đồng thời, quota hoặc tốc độ của dịch vụ đích.
- File descriptor, bộ nhớ và giới hạn socket.
- Khả năng xử lý của database, đĩa hoặc mạng.
- Thời hạn chấp nhận được của công việc và dung lượng hàng đợi.

Nếu database chỉ phục vụ ổn định ở mức đồng thời hiện tại, tăng từ 20 lên 200 thread có thể làm các truy vấn tranh chấp và chậm hơn. Khi đó, thời gian chờ dài thêm dẫn tới nhiều công việc tồn đọng hơn, rồi chính lượng tồn đọng tiếp tục gây áp lực lên hệ thống.

### 5.3. Chờ lock không có cùng cách xử lý với chờ mạng

Một tác vụ chờ HTTP có thể tiến triển độc lập với tác vụ khác nếu dịch vụ đích đủ khả năng phục vụ. Ngược lại, 100 thread cùng chờ một lock vẫn phải lần lượt qua cùng vùng găng.

Cũng cần phân biệt **chờ có nhường CPU** với **chờ bận**. Vòng lặp liên tục kiểm tra một điều kiện có thể tiêu thụ CPU dù về mặt nghiệp vụ nó chỉ đang “đợi”:

```java
// Trạng thái phải được công bố an toàn giữa các thread.
// Dù giả sử ready là volatile, vòng lặp này vẫn có thể đốt CPU.
while (!ready) {
    // Không có công việc hữu ích.
}
```

`volatile` có thể liên quan đến tính hiển thị của trạng thái nhưng không biến vòng lặp này thành cơ chế chờ tiết kiệm CPU. Trong ứng dụng thông thường, hãy dùng cơ chế phối hợp phù hợp như blocking queue, latch hoặc future thay vì tự viết vòng lặp thăm dò vô hạn. Thiết kế phối hợp cần đồng thời bảo đảm tính đúng đắn và cách thức chờ.

## 6. Dùng số đo để ước lượng, không dùng công thức thay cho kiểm chứng

Một mô hình khởi đầu thường dùng cho workload có phần CPU và phần chờ là:

```text
N ≈ P × U × (1 + W / C)
```

Trong đó:

- `N`: số worker đồng thời ước lượng.
- `P`: số CPU hiệu dụng dành cho workload.
- `U`: mức sử dụng CPU mục tiêu, biểu diễn bằng tỷ lệ từ 0 đến 1.
- `C`: thời gian CPU trung bình của một tác vụ.
- `W`: thời gian chờ trung bình của tác vụ trong mô hình.

Ví dụ giả định `P = 4`, `U = 0,75`, mỗi tác vụ dùng CPU `C = 10 ms` và chờ I/O `W = 90 ms`:

```text
N ≈ 4 × 0,75 × (1 + 90 / 10) = 30
```

Con số 30 chỉ cho biết khoảng đồng thời có thể đủ để che lấp phần chờ theo các giả định đã chọn. Nó **không xác nhận** database, HTTP server hoặc bộ nhớ có thể chịu 30 tác vụ.

Các giả định dễ bị phá vỡ:

- Tăng đồng thời làm thời gian I/O tăng, nên `W` không còn giữ nguyên.
- Thời gian chờ chủ yếu do tranh lock hoặc chờ tài nguyên đã bão hòa.
- Có nhiều workload cùng chia sẻ CPU và connection pool.
- `C` hoặc `W` biến động mạnh giữa các loại request.
- Lấy thời gian xếp hàng do quá tải cộng vào `W`, rồi tăng thread theo chính thời gian xếp hàng đó.

Cách cuối cùng dễ tạo vòng phản hồi sai: hệ thống chậm vì tài nguyên đã đầy, nhưng ta lại coi độ chậm đó là lý do để đưa thêm công việc vào hệ thống.

### Liên hệ giữa thông lượng và số công việc đang tồn tại

Trong một hệ thống ổn định, với cùng một ranh giới đo, định luật Little cho biết:

```text
Số công việc trung bình trong hệ thống
    = Thông lượng trung bình × Thời gian tồn tại trung bình
```

Nếu một giai đoạn xử lý ổn định 100 tác vụ/giây và mỗi tác vụ ở trong giai đoạn đó trung bình 0,2 giây, số tác vụ trung bình đang tồn tại ở đó là khoảng 20.

Đây là số công việc trong ranh giới được đo, có thể gồm cả công việc đang chờ. Nó không tự động đồng nghĩa với 20 thread đang dùng CPU, 20 connection hoặc cấu hình executor phải đúng 20 worker. Nếu hàng đợi tăng mãi vì tốc độ đến vượt năng lực phục vụ, không nên áp dụng giả định hệ thống ổn định để suy ra một cấu hình an toàn.

## 7. Áp dụng khi cấu hình TaskExecutor trong Spring

`@Async` chuyển việc thực thi qua một executor theo cấu hình của ứng dụng. Nó không tự biến JDBC hoặc một HTTP client blocking thành non-blocking, và không loại bỏ nhu cầu CPU của công việc được giao.

Một cấu hình minh họa tách hai nhóm workload:

```java
import java.util.concurrent.ThreadPoolExecutor;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.annotation.EnableAsync;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration
@EnableAsync
public class WorkExecutors {
    @Bean("cpuExecutor")
    public ThreadPoolTaskExecutor cpuExecutor() {
        return executor("cpu-", 4, 4, 16);
    }

    @Bean("remoteIoExecutor")
    public ThreadPoolTaskExecutor remoteIoExecutor() {
        return executor("remote-", 12, 24, 48);
    }

    private ThreadPoolTaskExecutor executor(
            String prefix, int core, int max, int queueCapacity) {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setThreadNamePrefix(prefix);
        executor.setCorePoolSize(core);
        executor.setMaxPoolSize(max);
        executor.setQueueCapacity(queueCapacity);
        executor.setRejectedExecutionHandler(
                new ThreadPoolExecutor.AbortPolicy());
        return executor;
    }
}
```

Các số trên chỉ là ví dụ cấu hình, không phải khuyến nghị dung lượng. Spring quản lý vòng đời của các bean executor này. Khi dùng `@Async("remoteIoExecutor")`, lời gọi cần đi qua Spring proxy để được xử lý bất đồng bộ trong cơ chế proxy thông thường; gọi trực tiếp một method khác trên cùng đối tượng không tạo lần chuyển executor đó.

Ba điểm cần hiểu trong cấu hình:

1. **Pool có hàng đợi hữu hạn.** Với cơ chế của `ThreadPoolExecutor` bên dưới, khi đã có số worker core, công việc mới được thử đưa vào queue trước khi pool tăng tới max. Vì vậy `maxPoolSize = 24` không có nghĩa executor lập tức tạo 24 worker.
2. **Khi hết chỗ, việc nhận thêm có thể thất bại.** Với `AbortPolicy`, submission bị từ chối bằng exception; lớp `ThreadPoolTaskExecutor` dùng cơ chế báo từ chối của Spring. Code gọi phải xử lý đường thất bại này, chẳng hạn trả trạng thái bận hoặc dùng một hàng đợi bền vững phù hợp yêu cầu nghiệp vụ. Chỉ bắt lỗi bên trong thân method `@Async` không xử lý được trường hợp tác vụ chưa được nhận để chạy.
3. **Tách executor giúp đặt giới hạn riêng.** Nó có thể ngăn nhóm HTTP đang chờ chiếm hết worker của nhóm CPU. Tuy nhiên, hai executor vẫn dùng chung CPU, bộ nhớ và có thể dùng chung database; việc tách pool không tự tạo cách ly hoàn toàn.

Nếu chọn `CallerRunsPolicy` để tạo sức ép ngược, tác vụ có thể chạy ngay trên thread gọi khi bị quá tải trong điều kiện policy cho phép. Khi thread gọi là request thread, độ trễ request sẽ tăng và tính chất thực thi thay đổi. Cần chọn chính sách vì hiểu tác động đó, không chỉ vì muốn tránh exception.

Với tác vụ lập lịch, vấn đề tương tự cũng xuất hiện: một tác vụ blocking kéo dài có thể chiếm thread scheduler và làm công việc khác chạy muộn. Nếu chuyển phần việc dài sang executor khác, phải kiểm soát số lần chạy chồng lấn và khả năng tích lũy công việc.

## 8. CompletableFuture và virtual threads thay đổi điều gì?

### 8.1. CompletableFuture mô tả sự phối hợp, không xóa công việc

`CompletableFuture` giúp biểu diễn phụ thuộc và kết hợp kết quả. Tác vụ vẫn cần một nơi thực thi:

- `supplyAsync` cần executor; nếu không truyền executor, nó dùng cơ chế mặc định của API.
- Gọi `join()` hoặc `get()` trước khi kết quả sẵn sàng có thể khiến thread gọi chờ.
- Dùng chung một pool hữu hạn cho cả tác vụ cha đang chờ và các tác vụ con mà nó cần có thể gây cạn worker, thậm chí không tiến triển nếu mọi worker đều bị giữ bởi các tác vụ cha.

Do đó, một chuỗi future nhìn có vẻ bất đồng bộ vẫn có thể chứa I/O blocking và những điểm chờ quan trọng. Cần xem cả đồ thị phụ thuộc lẫn executor thực thi từng giai đoạn.

### 8.2. Virtual threads làm nhẹ chi phí thread khi chờ phù hợp

Virtual threads phù hợp với cách viết tuần tự cho nhiều tác vụ đồng thời dành phần lớn thời gian chờ I/O được runtime hỗ trợ. Trong những trường hợp chờ phù hợp, runtime có thể giải phóng carrier thread để chạy việc khác.

Nhưng virtual threads không:

- Tạo thêm core CPU cho thuật toán tính toán.
- Tăng dung lượng connection pool hoặc quota của dịch vụ đích.
- Làm một vùng găng được bảo vệ bởi cùng lock chạy song song.
- Đảm bảo mọi thao tác blocking trong mọi thư viện đều có chi phí giống nhau.

Chi tiết hành vi blocking và khả năng quan sát phụ thuộc phiên bản JDK cùng thư viện đang dùng. Không nên chốt thiết kế chỉ từ số lượng virtual thread mà ứng dụng có thể tạo. Nếu tài nguyên đắt là connection hoặc API từ xa, giới hạn đồng thời cần đặt quanh chính tài nguyên hoặc thao tác đó, ví dụ bằng semaphore hay cơ chế giới hạn số lời gọi đang diễn ra.

## 9. Đọc dấu hiệu vận hành cho đúng

Một ảnh chụp trạng thái thread chỉ là bằng chứng tại một thời điểm. Đặc biệt, `RUNNABLE` trong Java không đảm bảo thread đang dùng CPU tại thời điểm quan sát; thread có thể chờ tài nguyên hệ điều hành trong trạng thái được Java thể hiện như vậy. `WAITING` và `TIMED_WAITING` cũng không tự chứng minh hệ thống đang khỏe.

Nên kết hợp nhiều nguồn quan sát:

| Dấu hiệu | Giả thuyết cần kiểm tra | Quan sát tiếp theo |
|---|---|---|
| CPU cao, queue tăng | Năng lực tính toán đã đầy hoặc có vòng lặp bận | CPU profile, loại method đang chạy, CPU quota |
| CPU thấp, độ trễ cao | Chờ I/O, connection, lock hoặc giới hạn bên ngoài | Thời gian chờ pool, trace HTTP/JDBC, nhiều thread dump theo thời gian |
| Nhiều worker bận, thông lượng không tăng | Worker có thể đang chờ cùng một điểm nghẽn | Tài nguyên đang giữ, lock contention, dịch vụ hạ nguồn |
| Queue dài nhưng worker chưa đạt max | Chính sách queue trước khi tăng pool có thể đang hoạt động | Core, max, queue capacity và tuổi tác vụ trong queue |
| Connection pool đầy | Connection bị giữ lâu hoặc nhu cầu vượt năng lực | Thời gian acquire, thời gian giữ, transaction, truy vấn chậm |
| Tăng thread làm p99 xấu hơn | Cạnh tranh tài nguyên hoặc hàng đợi đã tăng | So sánh đồng thời, timeout, lỗi và throughput ở cùng mức tải |

“Worker bận” của executor thường nghĩa là worker đang thực hiện một tác vụ theo vòng đời executor. Nó không có nghĩa worker đang tính toán trên CPU trong toàn bộ khoảng đó.

Cũng không nên gọi mọi khoảng `elapsed - CPU` là “thời gian I/O”. Hiệu này có thể bao gồm chờ lock, chờ được scheduler chọn, pause và các dạng chờ khác. Cần trace hoặc profiler để quy nguyên nhân cụ thể.

## 10. Quy trình ra quyết định thực tế

Khi một endpoint Spring chậm, có thể làm theo thứ tự sau:

1. **Xác định ranh giới đo.** Phân biệt thời gian người dùng chờ, thời gian ở queue và thời gian thực hiện từng giai đoạn.
2. **Đo CPU cùng tài nguyên hạ nguồn.** Ghi nhận CPU, thông lượng, latency, lỗi, queue, active worker và thời gian chờ connection trong cùng khoảng tải.
3. **Tìm phần đang giới hạn tiến triển.** Phân biệt CPU bão hòa, I/O chậm, tranh khóa, cạn connection hoặc tác vụ phụ thuộc lẫn nhau.
4. **Đặt giới hạn tại tài nguyên cần bảo vệ.** Chọn pool, queue hoặc giới hạn lời gọi đồng thời theo năng lực thực tế và yêu cầu độ trễ.
5. **Thử tải với mức đồng thời tăng dần.** Quan sát điểm thông lượng ngừng tăng trong khi latency hoặc lỗi tăng nhanh.
6. **Thiết kế đường quá tải và timeout.** Công việc hết giá trị phải có cách kết thúc hoặc được loại bỏ theo hợp đồng của hệ thống. Timeout ở future không tự đảm bảo thao tác I/O bên dưới đã dừng; client và tài nguyên liên quan cần timeout phù hợp.

Nếu chuyển công việc sang thread khác, cũng cần xét ngữ cảnh như log correlation, security và transaction. Thread mới không mặc nhiên có mọi ngữ cảnh của thread gọi. Đây là một yêu cầu độc lập với việc tác vụ dùng CPU hay chờ I/O, nhưng nó thường xuất hiện ngay khi tối ưu bằng executor hoặc `@Async`.

## 11. Tình huống tự kiểm tra

### Tình huống A: CPU gần đầy khi tạo báo cáo

Pool có 8 worker, máy có 4 CPU hiệu dụng, phần lớn CPU profile nằm ở mã dựng và nén báo cáo. Khi tăng pool lên 40, thông lượng gần như giữ nguyên nhưng p99 tăng.

**Cách hiểu:** công việc có dấu hiệu bị giới hạn bởi CPU. Cần xem thuật toán, mức song song hữu ích và lượng công việc nhận vào. Chỉ tăng worker chưa giải quyết được năng lực tính toán.

### Tình huống B: CPU còn thấp nhưng request chậm

Có 80 worker đang thực hiện tác vụ, connection pool có 10 connection đều đang được dùng, nhiều tác vụ chờ acquire connection.

**Cách hiểu:** 80 worker không tương đương 80 truy vấn đang tiến triển. Cần kiểm tra thời gian giữ connection, truy vấn, transaction và năng lực database. Tăng thread có thể chỉ kéo dài hàng chờ acquire.

### Tình huống C: Dùng virtual threads nhưng API đích trả lỗi quá tải

Ứng dụng tạo được nhiều tác vụ hơn và bộ nhớ thread giảm, nhưng dịch vụ đích chỉ chịu được số lượng lời gọi đồng thời nhỏ hơn nhiều.

**Cách hiểu:** đã giảm một chi phí ở phía ứng dụng nhưng chưa kiểm soát tài nguyên đích. Cần giới hạn lời gọi đồng thời và chọn timeout, chính sách từ chối phù hợp.

### Tình huống D: Tác vụ “chỉ chờ” nhưng CPU tăng vọt

Một method lặp liên tục để kiểm tra trạng thái hoàn thành của tác vụ khác, không có cơ chế blocking.

**Cách hiểu:** về nghiệp vụ nó đang chờ, nhưng về thực thi nó đang chạy lệnh và dùng CPU. Cần thay cách phối hợp thay vì phân loại nó là I/O-bound chỉ vì chưa tạo ra kết quả.

## 12. Những điều cần ghi nhớ

- Elapsed time phản ánh thời gian tồn tại của công việc trong ranh giới đo; CPU time phản ánh lượng thực thi trên CPU được quy cho đối tượng đo.
- Tác vụ đang chờ có thể ít dùng CPU nhưng vẫn giữ tài nguyên quan trọng.
- Thêm thread có thể che lấp thời gian chờ khi tài nguyên còn dung lượng; nó không tạo thêm CPU hoặc làm tài nguyên đã bão hòa phục vụ nhanh hơn.
- `@Async`, future, scheduler và virtual threads thay đổi cách tổ chức thực thi. Chúng vẫn cần giới hạn đồng thời, hàng đợi, timeout và đường xử lý quá tải.
- Chọn cấu hình bằng số đo toàn bộ luồng xử lý và tài nguyên hạ nguồn, không chỉ bằng số thread hoặc một ảnh chụp CPU.