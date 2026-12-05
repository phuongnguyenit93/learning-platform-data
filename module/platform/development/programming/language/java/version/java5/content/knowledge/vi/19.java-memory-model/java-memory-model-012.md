# Quan hệ bộ nhớ do executor, future và collection đồng thời cung cấp

## 1. Vì sao API đồng thời phải có hợp đồng bộ nhớ?

Khi nhiều luồng trao đổi dữ liệu, việc đặt một đối tượng vào hàng đợi hoặc gửi một tác vụ cho executor không chỉ là chuyển tham chiếu. Luồng gửi thường khởi tạo dữ liệu trước khi gửi; luồng nhận cần được bảo đảm nhìn thấy những thay đổi đó. Nếu chỉ dựa vào việc “đã gọi submit” hoặc “đã put vào queue” mà không hiểu hợp đồng bộ nhớ, chương trình có thể chứa data race.

Java Memory Model (JMM) định nghĩa quan hệ **happens-before** (HB) để xác định những thao tác ghi nào được bảo đảm hiển thị cho thao tác đọc ở luồng khác. Ngoài monitor, volatile và thread lifecycle, thư viện đồng thời chuẩn của Java cũng định nghĩa các **memory consistency effects** cụ thể.

Bài này tập trung vào ba ranh giới trao đổi dữ liệu:

- **Executor / ExecutorService:** thao tác trước khi gửi tác vụ có quan hệ happens-before với thao tác thực thi tác vụ.
- **Future:** thao tác của tác vụ có quan hệ happens-before với thao tác sau khi lấy kết quả bằng get().
- **Concurrent collections:** thao tác trước khi đưa một phần tử vào collection đồng thời có quan hệ happens-before với thao tác truy cập hoặc lấy chính phần tử đó ở luồng khác.

Các hợp đồng này vẫn áp dụng trong Java hiện đại. Chúng giúp công bố dữ liệu giữa các luồng mà không cần tự thêm một biến volatile cho từng trường chỉ để truyền dữ liệu qua đúng ranh giới API.

Sau bài học, bạn có thể:

1. Giải thích hướng truyền dữ liệu từ luồng gửi sang task và từ task về luồng nhận.
2. Dùng Future.get() như một điểm nhận kết quả có bảo đảm hiển thị.
3. Dùng BlockingQueue, ConcurrentMap và concurrent collection để chuyển giao đối tượng.
4. Phân biệt công bố trạng thái trước khi gửi với các thay đổi tiếp diễn sau khi gửi.
5. Nhận diện những điều API không bảo đảm, như snapshot nguyên tử của iterator hay tính thread-safe của đối tượng được lưu trong collection.

## 2. Executor thiết lập happens-before khi bắt đầu task

Executor là abstraction nhận một Runnable và quyết định cách thực thi nó. ExecutorService mở rộng khả năng này bằng quản lý vòng đời, trả về Future, submit Callable và nhiều thao tác điều phối khác.

Hợp đồng memory consistency của Executor quy định: **các hành động trong một luồng trước khi gửi một Runnable cho Executor happens-before việc thực thi Runnable bắt đầu**. Vì vậy, dữ liệu được thiết lập trước lời gọi execute() hoặc submit() có thể được task đọc theo quan hệ bộ nhớ đã định nghĩa.

Ví dụ:

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class ExecutorPublicationDemo {
    static final class Request {
        int amount;
    }

    public static void main(String[] args) {
        ExecutorService executor = Executors.newSingleThreadExecutor();
        try {
            Request request = new Request();
            request.amount = 40; // Ghi trước khi gửi task

            executor.execute(() ->
                    System.out.println(request.amount)); // 40
        } finally {
            executor.shutdown();
        }
    }
}
```

Trường amount không cần khai báo volatile chỉ để task nhận được giá trị 40 trong ví dụ này. Ghi request.amount = 40 xảy ra trước execute(), và execute() thiết lập quan hệ happens-before với việc task bắt đầu chạy.

Điều này không biến Request thành một đối tượng tự động thread-safe. Hợp đồng bảo đảm **các thao tác trước khi gửi** được công bố cho task. Nếu luồng gửi tiếp tục sửa request.amount sau khi gửi trong khi task cũng đọc hoặc sửa trường đó, các thao tác mới có thể tạo data race và cần cơ chế đồng bộ riêng.

### 2.1. Submit Callable và nhận kết quả qua Future

ExecutorService.submit(Callable<T>) trả về Future<T>. Có thể xem đây là hai chiều truyền dữ liệu:

1. Luồng gọi thiết lập đầu vào rồi submit; các thao tác trước submit happens-before task thực thi.
2. Task thực hiện công việc và tạo kết quả; các thao tác của task happens-before các thao tác sau lần Future.get() tương ứng ở luồng nhận.

Ví dụ đầy đủ:

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

public class ExecutorFutureMemoryDemo {
    static final class Request {
        int amount;
    }

    static final class Result {
        int doubled;
    }

    public static void main(String[] args) throws Exception {
        ExecutorService executor = Executors.newSingleThreadExecutor();
        try {
            Request request = new Request();
            request.amount = 21;

            Result result = new Result();
            Future<?> future = executor.submit(() -> {
                result.doubled = request.amount * 2;
            });

            future.get(); // Chờ task hoàn tất và nhận bảo đảm bộ nhớ
            System.out.println(result.doubled); // 42
        } finally {
            executor.shutdown();
        }
    }
}
```

Trong ví dụ, request.amount được ghi trước submit nên task thấy 21. Task ghi result.doubled = 42; sau khi future.get() trở về bình thường, luồng chính được bảo đảm nhìn thấy ghi đó.

Future.get() vừa là thao tác chờ/lấy kết quả, vừa là **ranh giới đồng bộ bộ nhớ được tài liệu hóa**. Nếu task trả về một đối tượng, luồng nhận cũng có thể dùng kết quả trả về thay vì chia sẻ một biến mutable bên ngoài.

### 2.2. Future không tự làm mọi thao tác sau submit an toàn

Xét:

```java
Request request = new Request();
request.amount = 21;

Future<Integer> future = executor.submit(() -> request.amount * 2);
request.amount = 50; // Ghi sau submit, có thể cạnh tranh với task
```

Quan hệ happens-before từ submit chỉ bao phủ các thao tác trước khi gửi. Ghi request.amount = 50 xảy ra sau submit; nếu task có thể đọc cùng lúc, không có quan hệ nào trong ví dụ tự động sắp thứ tự lần ghi sau đó với lần đọc của task. Kết quả có thể phụ thuộc lịch chạy và đây là data race nếu không có đồng bộ khác.

Hãy áp dụng một trong các cách:

- Không sửa đầu vào sau khi submit; coi nó là snapshot bất biến.
- Sao chép dữ liệu đầu vào trước khi gửi task.
- Dùng đối tượng bất biến có trạng thái được thiết lập đầy đủ trong constructor.
- Nếu thật sự cần cập nhật trong lúc task chạy, đồng bộ hóa bằng lock, volatile, atomic hoặc một giao thức thread-safe phù hợp.

## 3. Future.get() công bố thao tác của task cho luồng nhận

Future đại diện cho kết quả của một computation có thể hoàn tất trong tương lai. Hợp đồng bộ nhớ của Future quy định: **các hành động được thực hiện bởi computation bất đồng bộ happens-before các hành động tiếp sau lần Future.get() tương ứng ở luồng khác**.

Điều này hữu ích ngay cả khi task ghi vào một đối tượng kết quả thay vì trả về trực tiếp:

```java
import java.util.concurrent.Callable;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

public class FutureResultDemo {
    static final class Report {
        String status;
        int processed;
    }

    public static void main(String[] args) throws Exception {
        ExecutorService executor = Executors.newSingleThreadExecutor();
        try {
            Callable<Report> task = () -> {
                Report report = new Report();
                report.status = "completed";
                report.processed = 128;
                return report;
            };

            Future<Report> future = executor.submit(task);
            Report report = future.get();

            System.out.println(report.status);    // completed
            System.out.println(report.processed); // 128
        } finally {
            executor.shutdown();
        }
    }
}
```

Đối tượng Report được tạo và thiết lập trong task; luồng chính lấy tham chiếu qua get(). Không cần đặt từng trường status và processed thành volatile chỉ để công bố kết quả theo luồng này.

### 3.1. Phân biệt get, isDone và shutdown

| Thao tác | Ý nghĩa chính | Dùng làm điểm nhận kết quả có bảo đảm bộ nhớ? |
| --- | --- | --- |
| Future.get() | Chờ nếu cần và lấy kết quả hoặc báo lỗi | **Có**, theo memory consistency effect của Future |
| Future.isDone() | Kiểm tra task đã hoàn tất hay chưa | Không thay thế hợp đồng lấy kết quả của get() |
| executor.shutdown() | Ngừng nhận task mới, cho task đã gửi tiếp tục chạy | Không có nghĩa mọi task đã hoàn tất |
| executor.awaitTermination(...) | Chờ executor kết thúc trong thời hạn | Dùng để chờ vòng đời executor; khi cần kết quả của task cụ thể, dùng Future.get() |

Không nên viết:

```java
if (future.isDone()) {
    // Đọc một biến kết quả chia sẻ mà không có ranh giới đồng bộ khác
}
```

rồi giả định isDone() tương đương get() về mọi bảo đảm bộ nhớ. Khi cần kết quả và muốn dựa vào hợp đồng của Future, hãy gọi get() và xử lý InterruptedException, ExecutionException hoặc CancellationException theo tình huống.

### 3.2. Task lỗi hoặc bị hủy

get() có thể:

- Trả kết quả khi task hoàn tất bình thường.
- Ném ExecutionException nếu computation kết thúc bằng exception.
- Ném CancellationException nếu task đã bị hủy.
- Ném InterruptedException nếu luồng đang chờ bị interrupt.

Không được bỏ qua các trường hợp này rồi coi kết quả là hợp lệ. Nếu cần tiếp tục dùng trạng thái mà task đã tạo trước khi lỗi, hãy xác định rõ hợp đồng ứng dụng và cách công bố trạng thái lỗi; đừng dựa vào một giá trị mặc định ngẫu nhiên.

### 3.3. Nối các task bằng Future

Nếu luồng điều phối lấy kết quả task A bằng get(), sau đó submit task B, có thể lập luận theo chuỗi happens-before:

```text
Task A ghi dữ liệu
      |
      v
Future A hoàn tất
      |
      v
Coordinator: FutureA.get() trở về
      |
      v
Coordinator submit Task B
      |
      v
Task B bắt đầu

Task A writes
  happens-before FutureA.get() returns
  happens-before submit Task B
  happens-before Task B execution
```

Nhờ tính bắc cầu của happens-before, Task B có thể quan sát các thao tác của Task A đã được công bố qua lần get() và lần submit tiếp theo. Chỉ việc dùng cùng một thread pool hoặc đoán hai task chạy trên cùng worker **không phải** cơ sở thay thế cho chuỗi đồng bộ này.

## 4. Concurrent collections công bố phần tử giữa các luồng

Các collection đồng thời trong java.util.concurrent được thiết kế để nhiều luồng truy cập theo hợp đồng riêng. Tài liệu package java.util.concurrent quy định memory consistency effect quan trọng: **các hành động trong một luồng trước khi đặt một đối tượng vào concurrent collection happens-before các hành động tiếp sau việc truy cập hoặc lấy chính phần tử đó từ collection ở luồng khác**.

Điều này áp dụng cho các tình huống trao đổi phần tử qua những cấu trúc như:

- BlockingQueue và các triển khai như ArrayBlockingQueue, LinkedBlockingQueue.
- ConcurrentMap và ConcurrentHashMap.
- ConcurrentLinkedQueue.
- CopyOnWriteArrayList và các concurrent collection khác.

### 4.1. Producer khởi tạo đối tượng rồi đưa vào BlockingQueue

```java
import java.util.concurrent.BlockingQueue;
import java.util.concurrent.LinkedBlockingQueue;

public class QueuePublicationDemo {
    static final class Message {
        String payload;
        int priority;
    }

    public static void main(String[] args) throws InterruptedException {
        BlockingQueue<Message> queue = new LinkedBlockingQueue<>();

        Thread consumer = new Thread(() -> {
            try {
                Message message = queue.take();
                System.out.println(message.payload); // ready
                System.out.println(message.priority); // 5
            } catch (InterruptedException ex) {
                Thread.currentThread().interrupt();
            }
        });

        consumer.start();

        Message message = new Message();
        message.payload = "ready";
        message.priority = 5;
        queue.put(message); // Công bố đối tượng sau khi khởi tạo

        consumer.join();
    }
}
```

Các thao tác gán payload và priority diễn ra trước queue.put(message). Khi consumer lấy chính phần tử đó bằng take(), các thao tác ghi trước khi đưa vào queue happens-before những thao tác tiếp sau việc lấy phần tử. Vì thế consumer thấy trạng thái đã được khởi tạo.

Không cần khai báo từng trường trong Message là volatile chỉ để truyền snapshot qua queue. Đây là một trong những mục đích chính của memory consistency effect của concurrent collection.

### 4.2. ConcurrentMap công bố giá trị qua put/get

```java
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;

public class MapPublicationDemo {
    static final class Configuration {
        String endpoint;
        int timeoutSeconds;
    }

    public static void main(String[] args) {
        ConcurrentMap<String, Configuration> configs =
                new ConcurrentHashMap<>();

        Configuration config = new Configuration();
        config.endpoint = "https://api.example";
        config.timeoutSeconds = 10;

        configs.put("orders", config);

        Configuration received = configs.get("orders");
        if (received != null) {
            System.out.println(received.endpoint);
            System.out.println(received.timeoutSeconds);
        }
    }
}
```

Các thao tác khởi tạo config trước put được công bố cho luồng khác truy cập mapping qua get. Trong ứng dụng thực tế, put và get có thể nằm ở hai luồng khác nhau; ví dụ trên đặt cùng một luồng để tập trung vào cấu trúc API.

ConcurrentMap còn cung cấp các thao tác nguyên tử theo hợp đồng như putIfAbsent, replace, remove(key, value) và các phương thức cập nhật tương ứng. Những thao tác đó giải quyết tính nguyên tử của cập nhật mapping; memory consistency effect giải quyết việc công bố dữ liệu. Đây là hai khía cạnh liên quan nhưng không nên gộp làm một.

## 5. Ranh giới công bố: trước khi đưa vào collection và sau khi đưa vào collection

Hợp đồng concurrent collection rất hữu ích, nhưng cần hiểu chính xác phạm vi. Nó công bố các thao tác **trước khi đặt phần tử vào collection** tới thao tác truy cập/lấy phần tử tương ứng ở luồng khác.

Ví dụ:

```java
Message message = new Message();
message.payload = "initial";
queue.put(message);             // Điểm công bố

message.payload = "changed";    // Ghi sau khi công bố
```

Lần ghi "changed" xảy ra sau thao tác put. Nó không được bao phủ bởi quan hệ happens-before phát sinh từ lần đưa phần tử ban đầu. Nếu consumer đọc payload đồng thời với lần ghi sau đó, ứng dụng cần thêm đồng bộ; nếu không, có thể xảy ra data race.

Các cách thiết kế tốt:

1. Khởi tạo hoàn chỉnh đối tượng rồi đưa vào queue/map; sau khi công bố, không sửa trạng thái của đối tượng.
2. Dùng đối tượng bất biến, trường final và không để tham chiếu mutable nội bộ thoát ra.
3. Nếu cần cập nhật sau công bố, dùng lock, volatile, atomic hoặc một giao thức trao đổi trạng thái riêng.
4. Nếu cần gửi phiên bản mới của cấu hình, tạo một snapshot mới rồi thay mapping thay vì sửa âm thầm đối tượng đang được nhiều luồng dùng.

### 5.1. Collection thread-safe không làm phần tử thread-safe

ConcurrentHashMap bảo vệ các thao tác mapping theo hợp đồng của nó. Nó không tự khóa tất cả trường của đối tượng Configuration được lưu làm value. Tương tự, BlockingQueue bảo vệ việc chuyển phần tử qua queue, không biến mọi phương thức của phần tử thành thread-safe.

Ví dụ, nếu hai luồng cùng gọi:

```java
received.timeoutSeconds++;
```

thì phép tăng vẫn là read-modify-write trên đối tượng Configuration; queue/map không tự bảo vệ thao tác này. Hãy dùng trạng thái bất biến, AtomicInteger, hoặc một khóa riêng cho đối tượng nếu cần cập nhật đồng thời.

## 6. Iterator của concurrent collection không nhất thiết là snapshot

Tính thread-safe của collection không có nghĩa mọi thao tác quan sát đều trả về một snapshot nguyên tử tại một thời điểm.

- Iterator của nhiều concurrent collection là **weakly consistent**: có thể phản ánh một số thay đổi diễn ra sau khi iterator được tạo, không nhất thiết phản ánh tất cả; không ném ConcurrentModificationException chỉ vì collection thay đổi đồng thời.
- Iterator của CopyOnWriteArrayList dựa trên snapshot của mảng tại thời điểm tạo iterator; nó không thấy những sửa đổi sau thời điểm đó.
- Một phép duyệt qua ConcurrentHashMap không phải giao dịch snapshot toàn bộ map; các mapping có thể thay đổi trong lúc duyệt.

Nếu nghiệp vụ cần snapshot nhất quán của nhiều mapping hoặc nhiều trường, cần thiết kế cơ chế snapshot/đồng bộ phù hợp. Đừng suy ra tính nguyên tử của toàn bộ lần duyệt chỉ từ việc collection được gọi là concurrent.

## 7. Kết hợp executor, future và concurrent collection

Trong hệ thống xử lý tác vụ, các hợp đồng bộ nhớ có thể nối tiếp nhau:

1. Luồng điều phối tạo và khởi tạo một task descriptor.
2. Luồng điều phối đưa descriptor vào BlockingQueue hoặc submit một task cho executor.
3. Worker lấy descriptor hoặc bắt đầu task; dữ liệu được công bố trước ranh giới gửi có thể được quan sát.
4. Worker xử lý và trả kết quả qua Future.
5. Luồng điều phối gọi Future.get() để nhận kết quả sau khi computation hoàn tất.

Ví dụ tổng hợp:

```java
import java.util.concurrent.BlockingQueue;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.LinkedBlockingQueue;

public class PipelineMemoryDemo {
    static final class Job {
        final int input;

        Job(int input) {
            this.input = input;
        }
    }

    static final class Result {
        final int output;

        Result(int output) {
            this.output = output;
        }
    }

    public static void main(String[] args) throws Exception {
        BlockingQueue<Job> queue = new LinkedBlockingQueue<>();
        ExecutorService executor = Executors.newSingleThreadExecutor();
        try {
            Job job = new Job(21);
            queue.put(job);

            Future<Result> future = executor.submit(() -> {
                Job received = queue.take();
                return new Result(received.input * 2);
            });

            Result result = future.get();
            System.out.println(result.output); // 42
        } finally {
            executor.shutdown();
        }
    }
}
```

Ví dụ dùng queue để minh họa ranh giới công bố phần tử và Future để nhận kết quả task. Trong hệ thống thực tế, producer và consumer thường là những luồng riêng; việc quản lý số worker, thông điệp dừng, timeout, lỗi và hủy task cần được thiết kế thêm.

Không phải cứ nối nhiều API đồng thời là toàn bộ pipeline tự động an toàn. Mỗi ranh giới cần được hiểu đúng:

- Trước put → sau khi take phần tử tương ứng.
- Trước submit → khi task bắt đầu thực thi.
- Trong task → sau Future.get() tương ứng.
- Các cập nhật khác diễn ra ngoài những ranh giới này vẫn cần quy tắc đồng bộ riêng.

## 8. Các bảo đảm không nên suy diễn

| Giả định sai | Bảo đảm thực tế |
| --- | --- |
| “Submit task xong, mọi thay đổi tương lai của đầu vào đều được công bố.” | Chỉ các thao tác trước khi submit được bao phủ bởi quan hệ executor → task. |
| “Task xong là luồng khác tự thấy mọi biến task đã sửa.” | Dùng Future.get() hoặc cơ chế đồng bộ khác có hợp đồng bộ nhớ để nhận kết quả. |
| “Chỉ cần future.isDone() là tương đương get().” | isDone() kiểm tra trạng thái; get() có hợp đồng lấy kết quả và memory consistency được tài liệu hóa. |
| “Gọi shutdown() nghĩa là task đã xong và dữ liệu đã được đọc.” | shutdown() chỉ bắt đầu quá trình ngừng nhận task mới; nó không thay thế chờ kết quả cụ thể. |
| “Đưa object vào ConcurrentMap làm mọi trường của object thread-safe.” | Nó công bố trạng thái trước khi put; sửa đổi sau đó cần đồng bộ riêng. |
| “Concurrent collection luôn trả snapshot nguyên tử khi duyệt.” | Nhiều iterator weakly consistent; một số kiểu có snapshot riêng như CopyOnWriteArrayList. |
| “Hai task trong cùng thread pool luôn nhìn thấy mọi ghi của nhau.” | Dựa vào hợp đồng submit/get hoặc cơ chế đồng bộ rõ ràng, không dựa vào việc đoán worker thread. |
| “ConcurrentHashMap làm thao tác nhiều khóa thành một giao dịch.” | Tính nguyên tử chủ yếu ở các thao tác/mapping được API quy định; nhiều thao tác cần giao thức bổ sung. |
| “BlockingQueue chỉ chuyển dữ liệu, không có ngữ nghĩa bộ nhớ.” | Việc đưa phần tử và lấy phần tử có memory consistency effect được tài liệu hóa. |

## 9. Chọn API theo kiểu trao đổi dữ liệu

| Nhu cầu | API phù hợp | Ranh giới bộ nhớ cần nhớ |
| --- | --- | --- |
| Gửi một công việc để executor thực thi | Executor.execute() | Trước execute happens-before task bắt đầu |
| Gửi công việc và nhận kết quả | ExecutorService.submit() + Future.get() | Trước submit → task; task → sau get |
| Trao đổi phần tử producer–consumer và có thể chờ | BlockingQueue.put/take | Trước khi put → sau khi lấy phần tử tương ứng |
| Trao đổi phần tử không chặn | ConcurrentLinkedQueue.offer/poll | Công bố phần tử qua concurrent collection |
| Lưu và đọc mapping đồng thời | ConcurrentMap / ConcurrentHashMap | Trước khi put key/value → sau khi truy cập mapping ở luồng khác |
| Duyệt danh sách với snapshot iterator | CopyOnWriteArrayList | Iterator giữ snapshot tại thời điểm tạo |
| Cần thay đổi trạng thái bên trong object sau khi công bố | Lock, volatile, atomic hoặc immutable replacement | Handoff ban đầu không đồng bộ các lần ghi sau |

Các API trên không thay thế lẫn nhau. Ví dụ, ConcurrentHashMap phù hợp cho mapping dùng chung, còn BlockingQueue phù hợp để chuyển từng phần tử giữa producer và consumer. Future phù hợp để nhận kết quả của một computation cụ thể.

## 10. Bài tập tự kiểm tra

1. Tạo một đối tượng request, thiết lập hai trường trước ExecutorService.submit(), rồi đọc chúng trong task. Giải thích vì sao task được bảo đảm thấy trạng thái trước submit.
2. Cho task ghi vào một đối tượng kết quả mutable. Gọi Future.get() rồi đọc trường kết quả; chỉ ra cạnh happens-before giữa task và luồng nhận.
3. So sánh Future.get() với Future.isDone() và ExecutorService.shutdown(). API nào dùng để nhận kết quả theo hợp đồng bộ nhớ?
4. Dùng BlockingQueue chuyển một message đã khởi tạo từ producer sang consumer. Giải thích vì sao consumer đọc được trường đã ghi trước put.
5. Sau queue.put(message), producer tiếp tục sửa message.payload. Vì sao thao tác sửa này cần đồng bộ bổ sung nếu consumer có thể đọc đồng thời?
6. Lưu một đối tượng cấu hình vào ConcurrentHashMap, đọc từ luồng khác. Phân biệt bảo đảm công bố của map với tính thread-safe của chính đối tượng cấu hình.
7. Duyệt ConcurrentHashMap trong lúc luồng khác cập nhật. Vì sao iterator không phải snapshot nguyên tử của toàn bộ map?
8. Xây chuỗi task A → Future.get() → submit task B. Dùng tính bắc cầu của happens-before để giải thích vì sao B thấy các ghi của A được công bố qua chuỗi này.

## 11. Quy tắc áp dụng trong hệ thống Java hiện đại

Khi chuyển dữ liệu giữa các luồng, hãy xác định chính xác **điểm công bố** và **điểm nhận**:

- Với executor, khởi tạo đầu vào trước khi submit.
- Với Future, lấy kết quả bằng get() và xử lý đầy đủ lỗi, hủy và interrupt.
- Với concurrent collection, hoàn tất trạng thái cần công bố trước khi đưa phần tử vào collection.
- Sau khi công bố, dùng đối tượng bất biến hoặc cơ chế đồng bộ riêng nếu cần sửa trạng thái.
- Không giả định iterator concurrent là snapshot, và không nhầm thread-safe collection với thread-safe element.

Những memory consistency effects này là một phần của hợp đồng API, không phải chi tiết phụ thuộc vào việc JVM tình cờ chạy task trên cùng CPU hay cùng worker thread. Dựa vào hợp đồng được tài liệu hóa giúp chương trình nhiều luồng dễ suy luận, kiểm thử và bảo trì hơn.

## Tài liệu tham khảo

- [Java SE 25 API – Executor](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Executor.html) — memory consistency effect từ thao tác trước khi gửi Runnable tới lúc task bắt đầu.
- [Java SE 25 API – ExecutorService](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ExecutorService.html) — hợp đồng submit task, lifecycle và quan hệ bộ nhớ.
- [Java SE 25 API – Future](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Future.html) — quan hệ bộ nhớ giữa computation bất đồng bộ và các thao tác sau get().
- [Java SE 25 API – BlockingQueue](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/BlockingQueue.html) — thao tác chặn, lấy/chèn phần tử và chính sách không nhận null.
- [Java SE 25 API – ConcurrentMap](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ConcurrentMap.html) và [ConcurrentHashMap](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ConcurrentHashMap.html) — thao tác mapping đồng thời và công bố key/value.
- [Java SE 25 API – Package java.util.concurrent](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/package-summary.html) — memory consistency effects của concurrent collections và tiện ích đồng thời.
- [Java Language Specification, Java SE 25 – §17.4 Memory Model](https://docs.oracle.com/javase/specs/jls/se25/html/jls-17.html#jls-17.4) — happens-before và quy tắc bộ nhớ nền tảng.
