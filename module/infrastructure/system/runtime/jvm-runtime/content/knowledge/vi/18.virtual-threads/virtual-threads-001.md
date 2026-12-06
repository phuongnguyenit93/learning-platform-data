# Luồng ảo là gì và bài toán mở rộng tác vụ chờ I/O

Một ứng dụng server thường xử lý nhiều request đồng thời. Mỗi request có thể phải chờ database, gọi HTTP service khác, đọc file hoặc chờ một hàng đợi. Trong mô hình truyền thống, ứng dụng thường gắn mỗi tác vụ đồng thời với một platform thread. Platform thread là thread Java được ánh xạ gần như một-một với thread của hệ điều hành. Cách làm này dễ hiểu nhưng số lượng thread lớn có thể tiêu tốn nhiều bộ nhớ stack native, chi phí lập lịch và tài nguyên hệ điều hành, kể cả khi phần lớn thread chỉ đang chờ I/O.

**Virtual thread** là thread nhẹ được JVM quản lý và lập lịch trên một tập platform thread gọi là carrier thread. Khi virtual thread thực hiện một thao tác blocking được runtime hỗ trợ, JVM có thể tạm tháo (unmount) virtual thread khỏi carrier để carrier chạy virtual thread khác. Khi thao tác chờ hoàn tất, virtual thread có thể được lập lịch lại và gắn (mount) lên một carrier để tiếp tục.

Nhờ vậy, ứng dụng có thể dùng mô hình lập trình thread-per-task hoặc thread-per-request với số lượng tác vụ chờ I/O rất lớn mà không cần tạo một platform thread cho mỗi tác vụ. Virtual thread không làm CPU chạy nhanh hơn và không tạo thêm năng lực xử lý cho database, socket hay dịch vụ bên ngoài. Nó giúp sử dụng hiệu quả hơn các platform thread khi nhiều tác vụ dành phần lớn thời gian để chờ.

Bài học thuộc phần Luồng ảo của module RUNTIME_JVM_RUNTIME. Nội dung tập trung vào bài toán mở rộng tác vụ chờ I/O, cách virtual thread hoạt động, giới hạn tài nguyên và cách quan sát trên JDK hỗ trợ virtual thread.

## Mục tiêu

Sau bài học, bạn có thể:

- Giải thích vấn đề mở rộng của mô hình một platform thread cho mỗi tác vụ I/O.
- Phân biệt platform thread, virtual thread và carrier thread.
- Mô tả quá trình mount, unmount và lập lịch virtual thread.
- Tạo và quản lý virtual thread bằng API chuẩn từ Java 21.
- Chọn virtual thread cho workload phù hợp và nhận biết trường hợp CPU-bound không được tăng tốc.
- Giới hạn tài nguyên bên ngoài bằng backpressure và semaphore thay vì pool virtual thread.
- Giải thích pinning và khác biệt giữa các phiên bản JDK.
- Chẩn đoán virtual thread bằng thread dump, JFR và các công cụ của JDK.

## 1. Bài toán thread-per-request khi tác vụ chủ yếu chờ I/O

Hãy hình dung một dịch vụ nhận request, truy vấn database, gọi một dịch vụ thanh toán rồi trả kết quả. Phần xử lý CPU có thể chỉ mất vài mili giây, trong khi tổng thời gian chờ I/O có thể lên đến hàng chục hoặc hàng trăm mili giây.

Với mô hình thread-per-request truyền thống:

1. Server nhận request và giao request cho một platform thread.
2. Thread thực hiện logic ứng dụng.
3. Khi gọi database hoặc HTTP service đồng bộ, thread có thể bị block trong lúc chờ.
4. Trong thời gian chờ, thread đó không thể xử lý một request khác.
5. Khi I/O hoàn tất, thread tiếp tục xử lý và trả response.

Mô hình này dễ viết vì mã xử lý có thể tuần tự theo luồng điều khiển thông thường. Tuy nhiên, nếu có hàng chục nghìn request đồng thời và mỗi request giữ một platform thread trong lúc chờ, ứng dụng cần rất nhiều thread của hệ điều hành.

### 1.1. Chi phí của số lượng platform thread lớn

Platform thread cần tài nguyên hệ điều hành. Một số chi phí thường gặp:

- Mỗi thread có stack native với kích thước được cấu hình hoặc cấp phát theo cơ chế của runtime và hệ điều hành.
- Hệ điều hành phải quản lý và lập lịch số lượng thread lớn.
- Chuyển ngữ cảnh giữa nhiều thread có thể làm tăng chi phí CPU.
- Thread pool có giới hạn; khi tất cả worker đều đang chờ I/O, request mới có thể phải xếp hàng.
- Tăng số thread không làm database hoặc dịch vụ bên ngoài xử lý nhanh hơn.

Điều này đặc biệt đáng chú ý ở workload có tỷ lệ thời gian chờ I/O cao. Nếu mỗi request chỉ dùng CPU trong thời gian ngắn nhưng giữ thread lâu để chờ, tài nguyên thread trở thành giới hạn trước khi CPU thực sự bận.

### 1.2. Vì sao không chỉ tăng kích thước thread pool?

Tăng pool có thể giúp tăng concurrency đến một mức nào đó. Nhưng nếu tăng quá lớn:

- Stack và metadata của nhiều platform thread làm tăng tiêu thụ bộ nhớ.
- Hệ điều hành phải lập lịch nhiều thread hơn.
- Context switching tăng.
- Tài nguyên downstream như connection pool hoặc giới hạn request có thể trở thành nút thắt.

Giảm pool thì lại có thể làm nhiều request phải chờ ngay trong ứng dụng dù hệ thống còn khả năng xử lý các tác vụ khác. Cần tách vấn đề quản lý thread khỏi vấn đề giới hạn tài nguyên thực tế.

## 2. Platform thread và virtual thread

Từ Java 21, virtual thread là tính năng chuẩn của Java. Hai loại thread đều dùng API java.lang.Thread và đều có thể chạy Runnable hoặc Callable thông qua executor, nhưng cách JVM lập lịch và ánh xạ chúng xuống hệ điều hành khác nhau.

| Đặc điểm | Platform thread | Virtual thread |
|---|---|---|
| Quan hệ với OS thread | Thường ánh xạ một-một với OS thread | Được JVM lập lịch trên carrier platform thread |
| Quản lý | Chủ yếu dựa trên thread của hệ điều hành và JVM | JVM quản lý vòng đời và scheduler |
| Chi phí tạo | Cao hơn tương đối; bị giới hạn bởi tài nguyên OS | Nhẹ hơn đáng kể, có thể tạo số lượng lớn |
| Blocking I/O được hỗ trợ | Thread OS bị block trong lúc chờ | Nhiều thao tác blocking có thể unmount virtual thread, nhường carrier |
| Phù hợp | Công việc CPU-bound, thread gắn với native hoặc yêu cầu OS thread | Nhiều tác vụ đồng thời chủ yếu chờ I/O |
| Tăng tốc CPU | Không áp dụng | Không làm một tác vụ CPU-bound chạy nhanh hơn |

Virtual thread vẫn là một đối tượng Thread. Có thể gọi Thread.currentThread(), lấy tên, kiểm tra trạng thái và dùng interruption. Điểm khác biệt nằm ở cách runtime thực thi và lập lịch thread.

### 2.1. Carrier thread là gì?

Carrier thread là platform thread mà JVM dùng để chạy virtual thread tại một thời điểm. Một carrier có thể lần lượt chạy nhiều virtual thread trong suốt vòng đời ứng dụng.

Virtual thread không bị gắn cố định với một carrier. Khi virtual thread thực hiện thao tác blocking mà JVM có thể tháo nó khỏi carrier, carrier được giải phóng để chạy virtual thread khác. Khi virtual thread sẵn sàng tiếp tục, scheduler có thể đưa nó lên một carrier khác.

Điều này có nghĩa:

- Không được giả định một virtual thread luôn chạy trên cùng một OS thread.
- Thread-local của virtual thread gắn với virtual thread, không phải carrier.
- Mã native có yêu cầu thread affinity cần được xem xét cẩn thận.
- Số lượng virtual thread có thể lớn hơn nhiều số lượng carrier thread.

## 3. Mount, unmount và scheduler

Virtual thread được tạo và quản lý bởi JVM. Khi scheduler chọn nó để thực thi, JVM mount virtual thread lên một carrier platform thread. Khi virtual thread hoàn thành hoặc đi vào một thao tác blocking có thể unmount, JVM có thể trả carrier về scheduler.

Sơ đồ khái quát:

~~~text
Request / Task
     |
     v
Virtual thread được tạo
     |
     v
Scheduler chọn virtual thread
     |
     v
Mount lên carrier platform thread
     |
     v
Chạy mã Java
     |
     +---- thao tác blocking có thể unmount ----+
     |                                          |
     v                                          v
I/O đang chờ                              Carrier được giải phóng
     |                                          |
     v                                          v
I/O hoàn tất                         Scheduler chạy virtual thread khác
     | 
     v
Virtual thread sẵn sàng
     |
     v
Mount lên một carrier phù hợp
     |
     v
Tiếp tục thực thi
     |
     v
Task hoàn tất -> TERMINATED
~~~

Đây là mô hình khái niệm. Cơ chế thực tế phụ thuộc scheduler và API blocking cụ thể.

### 3.1. Scheduler của virtual thread

HotSpot dùng scheduler nội bộ để lập lịch virtual thread trên các carrier platform thread. Scheduler mặc định được xây dựng dựa trên cơ chế work-stealing. Số carrier được dùng song song thường được điều chỉnh theo số bộ xử lý khả dụng và các tùy chọn JVM.

Ứng dụng thông thường không cần tự quản lý carrier thread. Không nên xây một thread pool platform riêng chỉ để làm scheduler cho virtual thread, trừ khi có yêu cầu đặc biệt đã được đo và hiểu rõ.

Scheduler có thể chạy nhiều virtual thread hơn số carrier. Khi một virtual thread block theo cách có thể unmount, carrier được dùng cho virtual thread khác. Đây là điểm tạo khả năng mở rộng cho workload chờ I/O.

### 3.2. Stack của virtual thread

Virtual thread không cần một stack native lớn cố định như mô hình platform thread truyền thống. Stack frame của virtual thread được quản lý theo cách phù hợp với JVM và có thể được lưu thành các stack chunk trong heap khi virtual thread không được mount.

Vì stack chunk nằm trong heap, số lượng virtual thread lớn vẫn tiêu thụ bộ nhớ. Virtual thread nhẹ hơn platform thread nhưng không miễn phí. Nếu tạo hàng triệu tác vụ giữ nhiều object hoặc dữ liệu lớn trong local variables, heap vẫn có thể tăng đáng kể.

## 4. Tạo virtual thread bằng API chuẩn

Java 21 cung cấp các API tạo virtual thread trực tiếp.

### 4.1. Thread.startVirtualThread

~~~java
public class VirtualThreadHello {
    public static void main(String[] args) throws InterruptedException {
        Thread thread = Thread.startVirtualThread(() -> {
            System.out.println("Hello from " +
                    Thread.currentThread());
        });

        thread.join();
    }
}
~~~

startVirtualThread tạo virtual thread, bắt đầu thực thi task và trả về đối tượng Thread.

### 4.2. Thread.ofVirtual

Thread.Builder cho phép cấu hình tên hoặc thuộc tính trước khi bắt đầu:

~~~java
public class NamedVirtualThreads {
    public static void main(String[] args) throws InterruptedException {
        Thread thread = Thread.ofVirtual()
                .name("request-handler")
                .start(() -> handleRequest());

        thread.join();
    }

    static void handleRequest() {
        System.out.println(
                Thread.currentThread().getName() +
                " virtual=" +
                Thread.currentThread().isVirtual()
        );
    }
}
~~~

isVirtual() trả về true với virtual thread và false với platform thread. Tên thread hữu ích khi log và chẩn đoán.

### 4.3. Tạo nhiều virtual thread

~~~java
for (int i = 0; i < 10_000; i++) {
    int taskId = i;
    Thread.startVirtualThread(() -> process(taskId));
}
~~~

Ví dụ cho thấy có thể tạo nhiều virtual thread mà không cần tạo 10.000 platform thread tương ứng. Tuy nhiên, tạo nhiều task cùng lúc không đồng nghĩa tài nguyên bên ngoài có thể xử lý tất cả cùng lúc. Ứng dụng vẫn cần giới hạn concurrency khi downstream có giới hạn.

## 5. Thread-per-task với ExecutorService

Trong ứng dụng thực tế, thường nên dùng ExecutorService để quản lý task và vòng đời công việc. Java 21 cung cấp:

~~~java
Executors.newVirtualThreadPerTaskExecutor()
~~~

Executor này tạo một virtual thread cho mỗi task được submit. Nó không phải một pool tái sử dụng một số virtual thread cố định.

Ví dụ:

~~~java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.List;

public class RequestFanOut {
    public static void main(String[] args) throws Exception {
        try (ExecutorService executor =
                     Executors.newVirtualThreadPerTaskExecutor()) {

            List<Future<String>> results = List.of(
                    executor.submit(() -> callService("profile")),
                    executor.submit(() -> callService("inventory")),
                    executor.submit(() -> callService("pricing"))
            );

            for (Future<String> result : results) {
                System.out.println(result.get());
            }
        }
    }

    static String callService(String name) throws InterruptedException {
        Thread.sleep(100);
        return "response from " + name;
    }
}
~~~

try-with-resources đóng ExecutorService khi rời phạm vi. Với executor này, việc đóng sẽ chờ các task đã submit hoàn tất theo quy tắc của ExecutorService; task có thể bị interrupt nếu dùng phương thức shutdownNow hoặc cơ chế hủy phù hợp.

### 5.1. Vì sao không nên pool virtual thread?

Virtual thread được thiết kế theo mô hình một thread cho một task. Chi phí tạo virtual thread thấp hơn platform thread đáng kể, nên thường không cần pool để tái sử dụng chúng.

Nếu pool virtual thread với số lượng nhỏ như pool platform thread truyền thống:

- Task có thể phải chờ một virtual thread rảnh dù việc tạo thread mới rất rẻ.
- Pool che khuất mô hình thread-per-task.
- Việc tái sử dụng thread có thể làm trạng thái ThreadLocal tồn tại lâu hơn dự kiến.

Hãy tạo virtual thread cho mỗi task và dùng semaphore, rate limiter hoặc connection pool để giới hạn tài nguyên thực sự cần giới hạn.

## 6. Tác vụ chờ I/O là trường hợp sử dụng chính

Virtual thread đặc biệt hữu ích khi tác vụ có nhiều thời gian chờ:

- Gọi HTTP service đồng bộ.
- Truy vấn database qua driver thực hiện blocking I/O.
- Đọc/ghi socket.
- Chờ BlockingQueue hoặc các primitive đồng bộ hóa.
- Chờ một tác vụ khác hoàn tất.

Khi thao tác blocking được JVM hỗ trợ unmount, virtual thread có thể nhường carrier. Nhờ đó, một số ít carrier có thể phục vụ một số lượng lớn tác vụ đang chờ.

### 6.1. Ví dụ mô hình xử lý request

~~~java
import java.util.concurrent.Executors;
import java.util.concurrent.ExecutorService;

public class RequestServerModel {
    private final ExecutorService executor =
            Executors.newVirtualThreadPerTaskExecutor();

    public void onRequest(Request request) {
        executor.submit(() -> {
            User user = loadUser(request.userId());
            Payment payment = callPaymentService(user);
            saveResult(payment);
        });
    }

    public void close() {
        executor.close();
    }
}
~~~

Mã xử lý vẫn tuần tự và dễ đọc. Khi loadUser hoặc callPaymentService thực hiện blocking I/O được hỗ trợ, virtual thread có thể unmount trong thời gian chờ, cho carrier chạy task khác.

Ví dụ này chỉ minh họa mô hình. Server thật cần quản lý vòng đời executor, xử lý exception, timeout, hủy task, backpressure và giới hạn tài nguyên.

### 6.2. Vì sao mô hình đồng bộ vẫn có thể mở rộng?

Với asynchronous callback, ứng dụng có thể giải phóng thread trong khi chờ I/O, nhưng mã điều khiển có thể bị chia thành nhiều callback hoặc stage. Virtual thread cho phép viết logic đồng bộ tuần tự trong khi JVM xử lý việc nhường carrier cho nhiều tác vụ chờ.

Điều này không làm I/O biến thành non-blocking ở mọi lớp. Một số API vẫn dùng blocking semantics; khác biệt là JVM có thể quản lý việc chờ mà không giữ carrier trong nhiều trường hợp.

## 7. Virtual thread không làm CPU-bound task nhanh hơn

Virtual thread chủ yếu cải thiện khả năng mở rộng khi nhiều task chờ. Nếu task liên tục tính toán và không block, virtual thread vẫn cần thời gian CPU trên carrier.

Ví dụ:

~~~java
long checksum = 0;
for (long i = 0; i < 10_000_000_000L; i++) {
    checksum += i;
}
~~~

Một số lượng lớn virtual thread chạy vòng lặp CPU-bound có thể cạnh tranh cùng số carrier hữu hạn. Chúng không tạo thêm core CPU và có thể làm scheduling phức tạp hơn.

Với CPU-bound work:

- Dùng số worker phù hợp với số CPU khả dụng.
- Có thể dùng ForkJoinPool hoặc fixed thread pool theo đặc điểm workload.
- Đo throughput và CPU saturation trước khi tăng concurrency.
- Tách task CPU-bound khỏi task I/O-bound nếu chúng có chính sách tài nguyên khác nhau.

Virtual thread và platform thread có thể cùng tồn tại trong một ứng dụng. Chọn loại thread theo bản chất công việc thay vì chuyển toàn bộ thread sang virtual một cách máy móc.

## 8. Giới hạn tài nguyên bằng backpressure

Virtual thread giúp tạo nhiều tác vụ đồng thời, nhưng không tăng giới hạn của database, API bên ngoài hoặc file descriptor. Nếu 50.000 virtual thread cùng truy vấn một database chỉ cho phép 100 connection, ứng dụng vẫn cần giới hạn số truy vấn đồng thời.

### 8.1. Dùng Semaphore để giới hạn concurrency

~~~java
import java.util.concurrent.Semaphore;

public class DatabaseGate {
    private final Semaphore permits = new Semaphore(100);

    public Result query(Query query) throws InterruptedException {
        permits.acquire();
        try {
            return executeDatabaseQuery(query);
        } finally {
            permits.release();
        }
    }
}
~~~

Virtual thread chờ permit có thể park mà không cần giữ một carrier trong phần lớn trường hợp. Semaphore giới hạn số truy vấn đang chạy đồng thời, còn virtual thread giúp quản lý số lượng tác vụ đang chờ.

Trong ứng dụng thực tế, hãy đảm bảo permit luôn được release trong finally. Cần chọn timeout hoặc chính sách hủy nếu việc chờ permit kéo dài.

### 8.2. Phân biệt concurrency với throughput

- **Concurrency** là số tác vụ đang hoạt động hoặc đang chờ cùng lúc.
- **Throughput** là số tác vụ hoàn tất trong một đơn vị thời gian.
- **Latency** là thời gian một tác vụ cần để hoàn tất.

Tăng concurrency có thể tăng throughput khi tài nguyên còn dư, nhưng sau một điểm có thể chỉ làm hàng đợi dài hơn và latency tăng. Virtual thread giúp chi phí quản lý tác vụ chờ thấp hơn; nó không loại bỏ giới hạn throughput của hệ thống.

### 8.3. Các tài nguyên nên giới hạn riêng

Hãy áp dụng backpressure theo tài nguyên thực:

- Connection pool cho database.
- Semaphore hoặc bulkhead cho downstream HTTP.
- Rate limit cho API có quota.
- Bounded queue hoặc admission control khi hệ thống quá tải.
- Giới hạn số tác vụ giữ file descriptor hoặc tài nguyên native.

Không dùng số lượng platform thread làm giới hạn gián tiếp cho mọi tài nguyên. Khi chuyển sang virtual thread, giới hạn đó có thể biến mất và làm lộ ra nút thắt downstream.

## 9. Pinning: khi virtual thread không thể nhường carrier

Trong nhiều thao tác blocking, virtual thread có thể unmount khỏi carrier. Nhưng có tình huống nó bị **pin**: virtual thread tiếp tục chiếm carrier trong khi đang chờ, làm carrier không thể chạy virtual thread khác.

Pinning có thể làm giảm lợi ích mở rộng nếu xảy ra thường xuyên hoặc kéo dài.

### 9.1. synchronized trên JDK 21 đến JDK 23

Trong JDK 21–23, virtual thread có thể bị pin nếu thực hiện thao tác blocking khi đang giữ intrinsic monitor, ví dụ đang ở trong synchronized block hoặc synchronized method. Trong trường hợp này, JVM không thể unmount virtual thread khỏi carrier theo cơ chế thông thường.

Ví dụ:

~~~java
class LegacyClient {
    synchronized Response callRemote() throws IOException {
        return blockingHttpCall();
    }
}
~~~

Nếu blockingHttpCall chờ mạng trong khi monitor đang được giữ, virtual thread có thể pin carrier trên các phiên bản JDK này.

Trong code nhắm đến JDK 21–23, tránh giữ monitor trong thời gian gọi I/O kéo dài. Có thể thu hẹp vùng synchronized để chỉ bảo vệ cập nhật trạng thái ngắn, rồi thực hiện I/O bên ngoài monitor nếu ngữ nghĩa cho phép.

### 9.2. JDK 24 trở lên và JEP 491

JDK 24 triển khai JEP 491, cải thiện việc đồng bộ hóa để virtual thread có thể unmount ngay cả khi đang giữ monitor trong synchronized block hoặc method. Điều này loại bỏ phần lớn tình huống pinning vốn gắn với intrinsic monitor trên các JDK trước.

Tuy nhiên, vẫn cần chú ý các trường hợp thực thi native method hoặc foreign function call mà virtual thread không thể unmount trong lúc bị block. Một số thao tác native hoặc hoạt động hệ thống phụ thuộc nền tảng cũng có thể giữ carrier.

Vì vậy, khi chẩn đoán pinning, luôn ghi rõ phiên bản JDK. Khuyến nghị dành cho JDK 21–23 không nên áp dụng nguyên xi cho JDK 24 trở lên.

### 9.3. Pinning ảnh hưởng thế nào?

Nếu nhiều virtual thread cùng bị pin trong các thao tác chờ kéo dài:

- Carrier thread bị chiếm dụng.
- Virtual thread khác khó được chạy hơn.
- Throughput có thể giảm dù số virtual thread lớn.
- Latency tăng do scheduler thiếu carrier khả dụng.

Một lần pin ngắn không nhất thiết là vấn đề. Hãy xem thời lượng, tần suất và tương quan với tải trước khi thay đổi thiết kế.

## 10. ThreadLocal và context trong virtual thread

Virtual thread hỗ trợ ThreadLocal và InheritableThreadLocal như platform thread. Vì mỗi virtual thread thường tương ứng một task, cách dùng ThreadLocal để lưu request context hoặc thông tin giao dịch có thể dễ hiểu hơn mô hình pool platform thread tái sử dụng worker.

Tuy nhiên, số lượng virtual thread có thể rất lớn. Nếu mỗi virtual thread giữ nhiều object trong ThreadLocal, tổng bộ nhớ sử dụng có thể tăng đáng kể.

Một số lưu ý:

- Không dùng ThreadLocal để lưu cache lớn trên hàng triệu virtual thread.
- Dọn dữ liệu ThreadLocal khi vòng đời task kết thúc nếu có thể giữ tham chiếu lâu.
- Kiểm tra việc kế thừa InheritableThreadLocal khi tạo virtual thread con.
- Cân nhắc Scoped Values trên các JDK hỗ trợ và theo trạng thái chuẩn hóa của phiên bản đang dùng nếu cần truyền context theo cấu trúc lời gọi.

Không nên dùng ThreadLocal để nhận diện carrier thread. Virtual thread có thể chuyển sang carrier khác sau khi unmount và mount lại.

## 11. Interrupt, timeout và hủy virtual thread

Virtual thread vẫn hỗ trợ interrupt. Khi task đang chờ ở một thao tác interruptible, interrupt có thể đánh thức nó và khiến API ném InterruptedException hoặc kết thúc thao tác theo hợp đồng API.

Ví dụ:

~~~java
Thread task = Thread.startVirtualThread(() -> {
    try {
        performBlockingWork();
    } catch (InterruptedException e) {
        Thread.currentThread().interrupt();
        cleanup();
    }
});

// Khi cần yêu cầu task dừng:
task.interrupt();
~~~

Interrupt là tín hiệu yêu cầu hủy, không phải lệnh cưỡng bức kết thúc. Mã ứng dụng cần xử lý InterruptedException đúng cách, khôi phục interrupt status nếu không truyền exception lên caller và giải phóng tài nguyên trong finally hoặc try-with-resources.

Với request server, nên đặt timeout cho thao tác downstream và có chính sách hủy rõ ràng. Virtual thread giúp chi phí chờ thấp hơn nhưng không nên để task chờ vô hạn và giữ tham chiếu request hoặc tài nguyên mãi mãi.

## 12. Virtual thread là daemon thread

Virtual thread luôn là daemon thread. JVM có thể thoát khi không còn platform thread non-daemon nào đang chạy, dù virtual thread vẫn chưa hoàn tất.

Vì vậy, không nên khởi chạy một virtual thread nền rồi giả định nó sẽ giữ JVM sống. Nếu công việc phải hoàn tất trước khi chương trình thoát, hãy giữ Future, join thread hoặc quản lý task qua ExecutorService và đóng executor đúng cách.

## 13. Quan sát và chẩn đoán virtual thread

Các công cụ thread truyền thống được thiết kế trong thời kỳ số lượng platform thread thường nhỏ. Với hàng chục nghìn hoặc hàng triệu virtual thread, cần dùng công cụ có khả năng quan sát virtual thread và phân biệt chúng với carrier.

### 13.1. Kiểm tra trong mã Java

~~~java
Thread current = Thread.currentThread();

System.out.println("name = " + current.getName());
System.out.println("virtual = " + current.isVirtual());
System.out.println("state = " + current.getState());
~~~

isVirtual() có từ Java 21. Thread.State vẫn dùng các trạng thái Java thông thường, nhưng trạng thái đó không mô tả đầy đủ việc virtual thread đang mounted hay unmounted.

### 13.2. Thread dump trên JDK 21+

HotSpot cung cấp lệnh dump có thể ghi cả virtual thread:

~~~bash
jcmd <pid> Thread.dump_to_file -format=json threads.json
~~~

Thay PID bằng tiến trình cần kiểm tra. Có thể dùng định dạng text nếu phiên bản hỗ trợ:

~~~bash
jcmd <pid> Thread.dump_to_file threads.txt
~~~

Kiểm tra lệnh và tùy chọn bằng:

~~~bash
jcmd <pid> help Thread.dump_to_file
~~~

Thread dump truyền thống có thể không biểu diễn đầy đủ số lượng virtual thread lớn. Hãy dùng cơ chế dump dành riêng cho virtual thread của JDK đang chạy và lưu ý khác biệt định dạng giữa các phiên bản.

### 13.3. Java Flight Recorder

JFR có thể ghi các sự kiện liên quan virtual thread, tùy JDK và cấu hình recording:

- jdk.VirtualThreadStart: virtual thread bắt đầu.
- jdk.VirtualThreadEnd: virtual thread kết thúc.
- jdk.VirtualThreadPinned: virtual thread bị pin trong một khoảng thời gian.
- jdk.VirtualThreadSubmitFailed: scheduler không thể submit virtual thread trong một số tình huống lỗi.

Ví dụ bắt đầu recording trên HotSpot:

~~~bash
jcmd <pid> JFR.start name=virtual-threads settings=profile duration=60s filename=virtual-threads.jfr
~~~

Mở recording bằng JDK Mission Control để xem vòng đời virtual thread và các sự kiện pinning nếu chúng được ghi. Tên event, ngưỡng ghi và trường dữ liệu phụ thuộc JDK; kiểm tra metadata của recording trước khi kết luận không có event.

### 13.4. Phân biệt virtual thread và carrier

Khi đọc dữ liệu, hãy hỏi:

- Thread nào là virtual thread đang thực hiện request?
- Carrier platform thread nào đang chạy nó tại thời điểm snapshot?
- Virtual thread đang RUNNABLE, chờ I/O, park hay bị pin?
- Có nhiều virtual thread cùng chờ một downstream resource không?
- Carrier có bị giữ trong native call hoặc thao tác blocking không unmount được không?

Nếu nhiều virtual thread đang chờ cùng database hoặc API, nguyên nhân có thể là downstream quá tải chứ không phải scheduler virtual thread.

## 14. Khi nào nên dùng virtual thread?

Virtual thread phù hợp khi:

- Ứng dụng có nhiều request đồng thời.
- Mỗi request thường chờ I/O trong thời gian đáng kể.
- Mã hiện tại dùng blocking API và muốn giữ cấu trúc tuần tự dễ đọc.
- Chi phí tạo và quản lý platform thread là giới hạn.
- Tài nguyên bên ngoài có thể được giới hạn độc lập bằng semaphore, pool hoặc rate limiter.

Virtual thread không phải lựa chọn tự động tốt hơn trong mọi trường hợp:

- Công việc CPU-bound cần số worker phù hợp với số core.
- Thư viện native hoặc foreign function giữ carrier trong thời gian dài.
- Ứng dụng phụ thuộc vào thread affinity hoặc API yêu cầu một OS thread cụ thể.
- Mã giữ ThreadLocal lớn trên rất nhiều task.
- Workload không bị giới hạn bởi thread và không có lợi ích đo được khi chuyển đổi.

## 15. Quy trình chuyển ứng dụng sang virtual thread

Khi chuyển một service hiện có, hãy thực hiện từng bước:

1. **Xác định workload:** phân loại thời gian CPU, I/O, lock và thời gian chờ của request.
2. **Kiểm tra JDK:** dùng JDK 21 trở lên để sử dụng virtual thread chuẩn; ghi rõ khác biệt pinning giữa JDK 21–23 và JDK 24+.
3. **Thử thread-per-task:** thay executor xử lý request bằng newVirtualThreadPerTaskExecutor trong một môi trường thử nghiệm.
4. **Kiểm tra thư viện:** xác định driver database, HTTP client, logging và native library có blocking hoặc pinning đặc biệt không.
5. **Giới hạn downstream:** dùng connection pool, semaphore, rate limiter và timeout cho tài nguyên thực tế.
6. **Kiểm tra ThreadLocal:** đánh giá kích thước context, dữ liệu kế thừa và khả năng giữ tham chiếu.
7. **Đo trước và sau:** so sánh throughput, p95/p99 latency, CPU, heap, số platform thread, số virtual thread và mức sử dụng downstream.
8. **Quan sát pinning:** dùng JFR hoặc công cụ JDK phù hợp để xác định carrier có bị giữ lâu không.
9. **Kiểm tra hủy và shutdown:** xác nhận interrupt, timeout, exception và đóng executor hoạt động đúng.
10. **Triển khai theo giai đoạn:** bắt đầu với một nhóm workload phù hợp, theo dõi rồi mở rộng.

Không nên chỉ so sánh số thread trước và sau. Mục tiêu là cải thiện khả năng phục vụ concurrency và latency trong khi giữ hệ thống ổn định.

## 16. Những nhầm lẫn thường gặp

1. **“Virtual thread là một OS thread nhẹ hơn.”** Không đúng. Virtual thread được JVM lập lịch trên carrier platform thread; nó không có OS thread riêng trong suốt vòng đời.
2. **“Virtual thread làm CPU-bound code chạy nhanh hơn.”** Không đúng. Nó chủ yếu giảm chi phí quản lý tác vụ chờ; CPU vẫn là tài nguyên hữu hạn.
3. **“Có thể tạo vô hạn virtual thread mà không tốn bộ nhớ.”** Không đúng. Virtual thread, stack chunk, local variables và object được giữ bởi task đều tiêu thụ bộ nhớ.
4. **“Nên pool virtual thread như platform thread.”** Thường không cần. Tạo một virtual thread cho mỗi task; giới hạn tài nguyên bằng semaphore hoặc cơ chế backpressure.
5. **“Virtual thread luôn unmount khi block.”** Không đúng. Một số thao tác native, foreign function hoặc hoạt động phụ thuộc runtime có thể pin carrier.
6. **“synchronized luôn pin virtual thread trên mọi JDK.”** Không đúng. JDK 21–23 có trường hợp pinning khi block trong monitor; JDK 24 với JEP 491 loại bỏ phần lớn pinning do synchronized.
7. **“Carrier thread và virtual thread có cùng ThreadLocal.”** Không đúng. ThreadLocal gắn với đối tượng thread; không nên dùng nó để lưu trạng thái carrier.
8. **“Thread.State cho biết virtual thread đang mounted hay unmounted.”** Không đúng. Thread.State không biểu diễn đầy đủ trạng thái mount.
9. **“Virtual thread không cần timeout vì chờ rất rẻ.”** Không đúng. Tác vụ chờ vô hạn vẫn giữ object, context và có thể giữ tài nguyên ứng dụng.
10. **“Virtual thread tự giới hạn số truy vấn database.”** Không đúng. Ứng dụng vẫn phải giới hạn connection và concurrency của downstream.
11. **“Virtual thread nền sẽ giữ JVM sống.”** Không đúng. Virtual thread là daemon thread; cần quản lý vòng đời công việc rõ ràng.

## Kết luận

Virtual thread là thread nhẹ do JVM quản lý, được lập lịch trên carrier platform thread. Khi thực hiện thao tác blocking có hỗ trợ unmount, virtual thread có thể nhường carrier để JVM chạy task khác. Điều này giúp mô hình thread-per-task mở rộng tốt hơn cho ứng dụng có nhiều request chủ yếu chờ I/O mà vẫn giữ mã đồng bộ dễ đọc.

Virtual thread không làm tăng năng lực CPU và không loại bỏ giới hạn database, HTTP service hay tài nguyên hệ điều hành. Hãy tạo virtual thread cho từng task, giới hạn tài nguyên downstream bằng backpressure, xử lý timeout và interruption, đồng thời kiểm tra pinning theo phiên bản JDK. Thread dump và JFR giúp quan sát virtual thread, carrier và các điểm chờ. Đánh giá bằng throughput, latency, CPU, heap và tải downstream sẽ cho biết việc chuyển đổi có thực sự cải thiện khả năng mở rộng hay không.
