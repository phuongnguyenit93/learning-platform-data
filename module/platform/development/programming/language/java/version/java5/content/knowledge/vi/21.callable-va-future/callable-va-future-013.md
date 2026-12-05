# Quan hệ bộ nhớ sau khi Future.get hoàn tất

`Callable` và `Future` giúp một thread giao công việc cho executor và nhận kết quả từ thread thực thi. Ngoài việc chờ kết quả, `Future.get()` còn có ý nghĩa quan trọng đối với **Java Memory Model (JMM)**: các hành động của phép tính bất đồng bộ happens-before các hành động tiếp theo sau lần `get()` tương ứng ở thread nhận kết quả.

Bảo đảm này giúp thread gửi tác vụ có thể đọc trạng thái mà task đã ghi trước khi hoàn tất, kể cả khi các trường đó không khai báo `volatile`. Tuy nhiên, nó không biến mọi đối tượng trả về thành immutable, không bảo vệ các thay đổi tiếp diễn sau khi task hoàn tất và không áp dụng theo cách mà lập trình viên thường suy đoán từ `isDone()` hoặc một lần timeout.

Bài học tập trung vào cách dùng hợp đồng memory consistency của `Future`: công bố dữ liệu đầu vào khi submit, đọc kết quả sau `get()`, xử lý task thất bại hoặc bị hủy, hiểu giới hạn của đối tượng mutable và thiết kế test không dựa vào độ trễ.

## 1. Hợp đồng bộ nhớ của Future

Từ Java 5, `Future<V>` đại diện cho kết quả của một tác vụ bất đồng bộ. Thread gọi `get()` có thể phải chờ task hoàn tất; sau khi kết quả được trả về, nó có thể sử dụng dữ liệu do task tạo ra theo hợp đồng bộ nhớ của API.

Hợp đồng memory consistency của `Future` nêu rằng:

> Các hành động được thực hiện bởi phép tính bất đồng bộ happens-before các hành động tiếp theo sau lần `Future.get()` tương ứng ở một thread khác.

Diễn giải:

- Task thực hiện các thao tác ghi trong lúc chạy.
- Task hoàn tất và kết quả được công bố qua `Future`.
- Thread nhận gọi `get()` và lấy kết quả.
- Các thao tác đọc sau `get()` có thể quan sát các hiệu ứng bộ nhớ của task xảy ra trước khi task hoàn tất theo quan hệ happens-before.

Đây là một bảo đảm đồng bộ được ghi rõ trong API, không phụ thuộc vào việc thread pool có chạy trên cùng CPU hay không.

```text
Thread submitter                     Worker thread
----------------                     -------------
prepare input
    |
    | submit(task)
    |  happens-before
    +--------------------------------> execute Callable.call()
                                       write result fields
                                       return result
    <--------------------------------+
    | Future.get() returns
    |
    v
read result fields

Các hành động trong task
    happens-before
các hành động sau Future.get() trả kết quả
```

Sơ đồ này biểu diễn hai chiều quan hệ bộ nhớ:

1. Theo hợp đồng của `ExecutorService`, hành động trong thread submitter trước khi submit happens-before hành động trong task được thực thi.
2. Theo hợp đồng của `Future`, hành động của phép tính bất đồng bộ happens-before hành động tiếp theo sau `Future.get()` ở thread nhận.

Vì vậy, `submit()` và `get()` tạo thành một ranh giới công bố dữ liệu hữu ích cho mô hình producer/worker/consumer.

## 2. Ví dụ: đọc trường không volatile sau Future.get

Giả sử một task tạo báo cáo gồm nhiều trường. Thread gọi submit task, chờ `get()` rồi đọc kết quả:

```java
import java.util.concurrent.Callable;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

public class FutureVisibilityDemo {
    static final class Report {
        int total;
        String status;
    }

    public static void main(String[] args) throws Exception {
        final int input = 40;
        ExecutorService executor = Executors.newSingleThreadExecutor();

        try {
            Future<Report> future = executor.submit(
                    new Callable<Report>() {
                        public Report call() {
                            Report report = new Report();
                            report.total = input + 2;
                            report.status = "READY";
                            return report;
                        }
                    });

            Report report = future.get();
            System.out.println(report.total);  // 42
            System.out.println(report.status); // READY
        } finally {
            executor.shutdown();
        }
    }
}
```

Trong ví dụ:

- `Report.total` và `Report.status` không cần khai báo `volatile` chỉ để công bố các giá trị được ghi trong task cho thread đọc sau `future.get()`.
- `get()` trả về sau khi phép tính hoàn tất bình thường; các thao tác ghi trường trước khi task hoàn tất happens-before các thao tác đọc sau `get()`.
- `Future<Report>` giữ kết quả có kiểu, nên caller không phải ép kiểu từ `Object`.
- Biến `input` là `final` để có thể được anonymous inner class sử dụng theo cú pháp Java 5.

**Điều kiện:** không có thread khác đồng thời sửa `report.total` hoặc `report.status` sau khi task hoàn tất. `Future.get()` công bố trạng thái được tạo trước khi hoàn tất; nó không tự đồng bộ mọi thay đổi trong tương lai.

### 2.1. Không cần thêm volatile chỉ để đọc kết quả đã hoàn tất

Ví dụ này không cần:

```java
static final class Result {
    int value;
}

// Callable ghi result.value rồi return result.
// Caller gọi Future.get(), sau đó đọc result.value.
```

Nếu mọi lần ghi được thực hiện trong task trước khi hoàn tất và caller chỉ đọc sau `get()`, quan hệ happens-before đã công bố dữ liệu. Thêm `volatile` vào từng trường thường không cần thiết cho đường truyền kết quả này.

Điều đó **không có nghĩa volatile vô dụng trong đối tượng kết quả**. Nếu sau khi trả kết quả vẫn có nhiều thread cập nhật cùng trường, cần một cơ chế đồng bộ phù hợp cho các cập nhật tiếp theo.

## 3. ExecutorService.submit cũng công bố dữ liệu đầu vào

Quan hệ bộ nhớ không chỉ đi từ worker về caller. Hợp đồng của `ExecutorService` quy định hành động trong thread gọi trước khi submit `Runnable` hoặc `Callable` happens-before hành động trong task đó.

Ví dụ:

```java
final class Request {
    String customerId;
    int quantity;
}

final Request request = new Request();
request.customerId = "C-100";
request.quantity = 3;

Future<Integer> future = executor.submit(new Callable<Integer>() {
    public Integer call() {
        // Các giá trị đã thiết lập trước submit được công bố cho task.
        return request.quantity;
    }
});

Integer quantity = future.get();
```

Các trường được gán trước `submit()` được công bố cho task theo memory consistency effect của executor. Không cần đặt từng trường đầu vào thành `volatile` chỉ để truyền dữ liệu bất biến sau khi submit.

Tuy nhiên, nếu thread submitter tiếp tục sửa `request` đồng thời trong lúc task đọc, đó là một tương tác khác. Quan hệ trước-submit chỉ công bố những thao tác xảy ra trước submit; nó không bảo vệ các lần ghi đồng thời hoặc sau submit.

### 3.1. Chọn một trong hai hợp đồng sở hữu dữ liệu

Để tránh race trên input:

- **Chuyển quyền sử dụng:** sau khi submit, caller không sửa đối tượng đầu vào cho đến khi task hoàn tất.
- **Snapshot:** tạo bản sao phù hợp trước khi submit để task dùng dữ liệu riêng.

Với đối tượng mutable lồng nhau, sao chép tham chiếu ngoài cùng chưa chắc tạo snapshot độc lập. Cần xem xét các phần tử mutable bên trong và quyền sở hữu của chúng.

## 4. Chuỗi happens-before đầy đủ: chuẩn bị, thực thi và đọc kết quả

Với một task được gửi qua `ExecutorService` rồi nhận kết quả bằng `Future.get()`, có thể suy luận:

```text
Submitter thread:
  write input fields
       |
       | program order
       v
  executor.submit(callable)
       |
       | memory consistency effect
       v
Worker thread:
  Callable.call()
  read input fields
  write output fields
  complete computation
       |
       | Future memory consistency effect
       v
Submitter thread:
  Future.get() returns
  read output fields
```

Chuỗi này có hai ranh giới:

1. **Trước task:** submit công bố các hành động đã xảy ra trước khi gửi task cho worker.
2. **Sau task:** `get()` công bố các hành động trong task cho thread nhận kết quả.

Nhờ đó, một pipeline bất đồng bộ có thể truyền dữ liệu giữa các giai đoạn mà không cần tự tạo cờ `volatile` chỉ để báo task hoàn tất.

Không được suy ra rằng `submit()` đồng bộ mọi thay đổi xảy ra sau lời gọi, hoặc `get()` làm các thread khác nhìn thấy mọi thay đổi về sau. Mỗi cạnh HB chỉ bao phủ các hành động nằm đúng phía trước và sau ranh giới theo hợp đồng.

## 5. get() khác isDone(): kiểm tra trạng thái không thay thế nhận kết quả

`Future.isDone()` trả `true` khi task đã hoàn tất, dù hoàn tất bình thường, bằng exception hay bị hủy. Phương thức này hữu ích để kiểm tra trạng thái, nhưng không thay thế thao tác lấy kết quả.

```java
if (future.isDone()) {
    // Chưa lấy kết quả hoặc exception.
    // Gọi get() để nhận kết quả và sử dụng hợp đồng publication.
    Integer result = future.get();
}
```

Khi cần đọc kết quả và dựa vào memory consistency guarantee của `Future`, hãy gọi `get()`. Đừng thiết kế cơ chế công bố dữ liệu bằng cách chỉ polling `isDone()` rồi đọc một biến chia sẻ không có đồng bộ riêng.

### 5.1. Polling isDone không phải cách chờ được ưu tiên

Mẫu sau thường không cần thiết:

```java
while (!future.isDone()) {
    // Lặp và kiểm tra liên tục.
}
Integer result = future.get();
```

Vòng lặp bận tiêu tốn CPU và không mang lại lợi ích so với gọi `get()` nếu caller có thể chờ. Nếu cần chờ có giới hạn, dùng `get(timeout, unit)`; nếu cần phản ứng khi nhiều task hoàn tất, xem xét `CompletionService` hoặc API phù hợp.

`isDone()` phù hợp cho giao diện hiển thị trạng thái, quan sát tiến độ hoặc nhánh logic không cần lấy kết quả ngay. Nó không phải primitive đồng bộ để bảo vệ một giao thức dữ liệu tùy ý.

## 6. get() có thể chờ, trả kết quả hoặc ném exception

`Future.get()` có ba nhóm kết quả quan trọng:

| Trạng thái task | Hành vi của `get()` | Ý nghĩa |
| --- | --- | --- |
| Hoàn tất bình thường | Trả kết quả kiểu `V` | Caller có thể đọc kết quả sau khi nhận |
| Hoàn tất bằng exception | Ném `ExecutionException` | Nguyên nhân gốc nằm trong `getCause()` |
| Bị hủy | Ném `CancellationException` | Không có kết quả bình thường để nhận |

Ngoài ra, nếu thread đang chờ bị interrupt, `get()` có thể ném `InterruptedException`. Đây là trạng thái của **thread chờ**, khác với exception do task ném ra.

### 6.1. Task thất bại: đọc nguyên nhân từ ExecutionException

```java
Future<Integer> future = executor.submit(new Callable<Integer>() {
    public Integer call() {
        throw new IllegalStateException("invalid input");
    }
});

try {
    Integer result = future.get();
} catch (java.util.concurrent.ExecutionException ex) {
    Throwable cause = ex.getCause();
    System.err.println("Task failed: " + cause);
}
```

Khi `get()` báo `ExecutionException`, phép tính đã hoàn tất bất thường. Các hành động mà task thực hiện trước khi ném lỗi thuộc quá trình tính toán đã hoàn tất; caller có thể xử lý lỗi sau khi `get()` trả exception. Không nên nhầm `ExecutionException` với `IllegalStateException` được ném trực tiếp bởi thread gọi `get()`.

### 6.2. InterruptedException thuộc thread chờ

```java
try {
    Integer result = future.get();
    use(result);
} catch (InterruptedException ex) {
    Thread.currentThread().interrupt();
    // Chuyển tín hiệu dừng lên tầng gọi hoặc kết thúc xử lý.
} catch (java.util.concurrent.ExecutionException ex) {
    handleTaskFailure(ex.getCause());
}
```

Khi `get()` bị interrupt trong lúc chờ, caller chưa nhận được kết quả bình thường. Nếu không truyền `InterruptedException` lên, khôi phục trạng thái interrupt để tầng cao hơn còn có thể nhận biết tín hiệu dừng.

## 7. get(timeout, unit): timeout không đồng nghĩa task đã dừng

Overload có timeout giúp caller không chờ vô hạn:

```java
try {
    Integer result = future.get(2, java.util.concurrent.TimeUnit.SECONDS);
    use(result);
} catch (java.util.concurrent.TimeoutException ex) {
    // Chưa có kết quả trong 2 giây.
}
```

Nếu `get(timeout, unit)` trả kết quả, caller nhận kết quả hoàn tất và được hưởng memory consistency guarantee của `get()`. Nếu nó ném `TimeoutException`, task có thể vẫn đang chạy; timeout chỉ nói rằng caller chưa nhận được kết quả trong thời hạn.

Không được coi timeout như lệnh cancel:

- Task vẫn có thể tiếp tục và ghi dữ liệu sau khi caller đã timeout.
- Caller có thể quyết định chờ tiếp, hủy task hoặc trả trạng thái pending.
- Nếu hủy, cần xét `cancel()` có thành công hay không và task có hợp tác với interrupt không.
- Không đóng tài nguyên mà task vẫn có thể đang dùng chỉ vì `get(timeout)` đã timeout.

### 7.1. Timeout rồi get lần nữa

```java
try {
    Integer result = future.get(100, TimeUnit.MILLISECONDS);
    use(result);
} catch (TimeoutException firstTimeout) {
    // Có thể chờ thêm theo chính sách khác.
    Integer result = future.get(2, TimeUnit.SECONDS);
    use(result);
}
```

Nếu lần `get()` thứ hai trả kết quả, các hành động sau lần gọi đó được bảo đảm theo hợp đồng Future. Không dựa vào thời điểm timeout đầu tiên để đọc biến kết quả mà task có thể vẫn đang cập nhật.

## 8. cancel và giới hạn của bảo đảm publication

`Future.cancel(mayInterruptIfRunning)` yêu cầu hủy một tác vụ:

- `cancel(false)` không yêu cầu interrupt task đang chạy; nó có thể hủy task chưa bắt đầu.
- `cancel(true)` có thể gửi interrupt tới thread thực thi nếu task đang chạy.
- Kết quả `true` có nghĩa yêu cầu hủy được chấp nhận theo trạng thái Future, không đảm bảo code đang chạy đã dừng ngay.
- `get()` trên Future đã bị hủy ném `CancellationException`.

Một điểm dễ nhầm: nếu `cancel(true)` xảy ra trong khi task đang chạy, `get()` có thể ném `CancellationException` trước khi code của task thực sự thoát. Task có thể còn chạy trong thời gian xử lý interrupt và tiếp tục thực hiện một số thao tác dọn dẹp.

Do đó:

- Không dùng `get()` ném `CancellationException` như bằng chứng mọi side effect của task đã kết thúc.
- Nếu cần xác nhận worker đã dừng, thiết kế một tín hiệu hoàn tất riêng có hợp đồng rõ ràng, hoặc quản lý vòng đời executor/task theo cách phù hợp.
- Không đọc trạng thái mutable mà task vẫn có thể ghi sau cancellation nếu không có đồng bộ riêng.

Ví dụ task hợp tác với interruption:

```java
Callable<Void> task = new Callable<Void>() {
    public Void call() throws Exception {
        try {
            while (!Thread.currentThread().isInterrupted()) {
                doOneUnitOfWork();
            }
            return null;
        } finally {
            releaseResources();
        }
    }
};
```

Task nên có điểm kiểm tra interrupt, dùng API blocking phản ứng với interrupt và giải phóng tài nguyên trong `finally`. Không dùng `Thread.stop()` để cưỡng chế kết thúc; đây không phải cách quản lý cancellation an toàn trong Java hiện đại.

## 9. Future công bố dữ liệu, không biến kết quả thành immutable

`Future.get()` trả về tham chiếu tới đối tượng kết quả. Nó không tự tạo bản sao sâu:

```java
final class MutableReport {
    int total;
}

Future<MutableReport> future = executor.submit(
        new Callable<MutableReport>() {
            public MutableReport call() {
                MutableReport report = new MutableReport();
                report.total = 10;
                return report;
            }
        });

MutableReport report = future.get();
report.total = 20; // Caller có thể sửa object nếu API cho phép.
```

Sau `get()`, caller nhìn thấy giá trị `total = 10` mà task đã ghi trước khi hoàn tất. Nhưng `MutableReport` vẫn là đối tượng mutable; caller có thể sửa nó, và nếu tiếp tục chia sẻ cho thread khác thì cần đồng bộ cho các lần sửa/đọc đó.

### 9.1. Thiết kế kết quả immutable

Một cách đơn giản là tạo kết quả chỉ có trường `final`, không cung cấp setter và không làm lộ tham chiếu mutable:

```java
final class ReportResult {
    private final int total;
    private final String status;

    ReportResult(int total, String status) {
        this.total = total;
        this.status = status;
    }

    int total() {
        return total;
    }

    String status() {
        return status;
    }
}
```

Đối tượng immutable giảm nhu cầu đồng bộ sau khi công bố. Nếu kết quả chứa collection hoặc object mutable, cần sao chép phù hợp hoặc trả một representation bất biến; chỉ đặt trường tham chiếu là `final` không làm đối tượng mà nó trỏ tới trở nên immutable.

### 9.2. Không để kết quả thoát ra trước khi Future hoàn tất

Nếu task lưu đối tượng kết quả vào một biến static hoặc callback bên ngoài trước khi `call()` hoàn tất, thread khác có thể quan sát object qua một đường chia sẻ khác không được bảo vệ bởi `Future.get()`.

Hãy chọn một đường công bố rõ ràng:

- Trả kết quả qua `Future` và đọc sau `get()`.
- Đưa kết quả qua concurrent queue có memory consistency contract.
- Công bố qua volatile reference hoặc cùng monitor/lock.

Không vừa trả qua Future vừa đọc sớm qua một biến thường rồi giả định cả hai đường có cùng bảo đảm.

## 10. FutureTask cũng tuân theo hợp đồng Future

`FutureTask<V>` là implementation của `RunnableFuture<V>`: có thể được thực thi bởi thread hoặc executor và cho phép lấy kết quả qua `get()`.

```java
import java.util.concurrent.Callable;
import java.util.concurrent.FutureTask;

Callable<String> callable = new Callable<String>() {
    public String call() {
        return "completed";
    }
};

FutureTask<String> task = new FutureTask<String>(callable);
Thread worker = new Thread(task);
worker.start();

String result = task.get();
System.out.println(result); // completed
```

`FutureTask` cung cấp cơ chế trạng thái và hoàn tất của Future. Khi `get()` trả kết quả, caller dùng được memory consistency guarantee của `Future`. Không cần tự thêm cờ thường để thông báo task đã xong.

`FutureTask` cũng hỗ trợ `cancel()`; những lưu ý về cancellation và task đang thực sự dừng ở phần 8 vẫn áp dụng.

## 11. Dùng Future để kiểm thử publication đúng cách

Một test có thể kiểm tra dữ liệu task trả về mà không cần thêm `sleep`:

```java
import java.util.concurrent.Callable;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

class FuturePublicationCheck {
    static final class State {
        int code;
        String message;
    }

    public static void main(String[] args) throws Exception {
        ExecutorService executor = Executors.newSingleThreadExecutor();
        try {
            Future<State> future = executor.submit(new Callable<State>() {
                public State call() {
                    State state = new State();
                    state.code = 200;
                    state.message = "OK";
                    return state;
                }
            });

            State state = future.get();
            if (state.code != 200 || !"OK".equals(state.message)) {
                throw new AssertionError("Incorrect task result");
            }
        } finally {
            executor.shutdown();
        }
    }
}
```

Test này xác nhận:

- Task đã hoàn tất bình thường.
- Kết quả được lấy qua Future.
- Caller quan sát được các trường mà task đã thiết lập trước khi return.

Nó không chứng minh rằng một biến chia sẻ bất kỳ khác Future cũng an toàn. Nếu test harness thêm latch hoặc synchronized bao quanh đường dữ liệu, phải xác định các cạnh HB mà harness tạo ra trước khi rút ra kết luận về cơ chế sản phẩm.

## 12. Các nhầm lẫn thường gặp

| Nhầm lẫn | Thực tế | Cách xử lý |
| --- | --- | --- |
| `get()` chỉ lấy giá trị trả về | `get()` còn là ranh giới memory consistency | Đọc dữ liệu task ghi sau khi `get()` hoàn tất |
| `isDone()` tương đương `get()` | `isDone()` chỉ báo trạng thái; không lấy kết quả/exception | Gọi `get()` khi cần kết quả và publication guarantee |
| `get(timeout)` timeout nghĩa task đã dừng | Task có thể tiếp tục chạy | Xử lý timeout riêng; chỉ cancel khi chính sách yêu cầu |
| `cancel(true)` giết thread ngay | Nó yêu cầu interrupt, task phải hợp tác | Kiểm tra interrupt và giải phóng tài nguyên |
| `CancellationException` chứng minh task đã thoát | Future có thể chuyển sang cancelled trước khi code task thoát | Có tín hiệu dừng riêng nếu cần xác nhận termination |
| Trường kết quả phải volatile | `get()` công bố các thao tác của task trước khi hoàn tất | Không thêm volatile chỉ để thay thế cạnh HB đã có |
| `get()` làm object trả về immutable | Nó trả tham chiếu; object vẫn có thể mutable | Dùng immutable result hoặc đồng bộ cho thay đổi sau đó |
| Submit công bố cả thay đổi sau submit | Chỉ các hành động trước submit được công bố cho task theo hợp đồng | Không sửa input đồng thời sau khi submit |
| `ExecutionException` là lỗi của thread gọi get | Nó bao bọc lỗi do task ném | Đọc `getCause()` và xử lý lỗi gốc |
| `InterruptedException` là lỗi task | Nó báo thread chờ bị interrupt | Truyền exception hoặc khôi phục interrupt |
| Future hoàn tất đồng nghĩa executor terminated | Future chỉ đại diện cho một task | Quản lý shutdown/await của executor riêng |

## 13. Bài tập thực hành

### Bài 1 — Trường không volatile có đọc được không?

Một `Callable` tạo object có trường `int value`, gán `value = 42` rồi trả object. Thread gọi `Future.get()` và đọc `value`. Có cần khai báo `value` là volatile chỉ để đọc sau `get()` không?

**Đáp án:** không. Các hành động trong task trước khi hoàn tất happens-before các hành động sau `get()` tương ứng. Nếu không có thread khác sửa trường sau khi task hoàn tất, caller đọc được giá trị đã công bố.

### Bài 2 — isDone có đủ không?

Thread A polling `future.isDone()`. Khi thấy `true`, nó đọc một biến thường mà task đã cập nhật.

**Đáp án:** không dùng `isDone()` làm cơ chế công bố dữ liệu tùy ý. Hãy gọi `future.get()` để nhận kết quả và dựa vào memory consistency contract của Future; nếu đọc qua đường chia sẻ khác, cần đồng bộ riêng.

### Bài 3 — Timeout có dừng task không?

`future.get(100, MILLISECONDS)` ném `TimeoutException`. Caller đóng database connection mà task đang dùng.

**Đáp án:** không an toàn nếu task vẫn đang chạy. Timeout không tự cancel task. Cần quyết định chờ tiếp hoặc hủy theo chính sách, xác nhận task đã dừng trước khi đóng resource mà nó còn sử dụng.

### Bài 4 — Cancellation và Future.get

Task đang chạy, caller gọi `future.cancel(true)`. Sau đó `future.get()` ném `CancellationException`. Có thể kết luận `finally` trong task đã chạy xong không?

**Đáp án:** không. Future có thể báo cancelled trước khi worker thực sự thoát. Nếu cần xác nhận dọn dẹp hoàn tất, dùng một tín hiệu completion riêng hoặc quản lý termination ở cấp executor/task.

### Bài 5 — Mutable result

Task trả về `List<String>` rồi caller nhận qua `get()`. Một thread khác tiếp tục sửa list trong lúc caller đọc. Future có bảo vệ list khỏi race không?

**Đáp án:** không. Future công bố trạng thái trước khi task hoàn tất, không biến list thành immutable và không đồng bộ các thay đổi về sau. Trả snapshot/collection bất biến hoặc dùng một cơ chế đồng bộ/concurrent collection phù hợp.

## Ghi nhớ

- Hành động của phép tính bất đồng bộ happens-before hành động tiếp theo sau `Future.get()` tương ứng ở thread nhận.
- `ExecutorService.submit()` công bố cho task các hành động trong thread gửi xảy ra trước khi submit; `Future.get()` công bố các hành động của task trước khi hoàn tất.
- Sau `get()` trả kết quả, caller có thể đọc trạng thái task đã ghi mà không cần thêm `volatile` chỉ cho đường truyền kết quả đó.
- `isDone()` không thay thế `get()` khi cần lấy kết quả và dựa vào memory consistency contract; timeout không có nghĩa task đã dừng.
- `ExecutionException`, `CancellationException` và `InterruptedException` biểu diễn các tình huống khác nhau; xử lý đúng nguyên nhân và trạng thái interrupt.
- `cancel(true)` chỉ yêu cầu interrupt; task phải hợp tác dừng. Future bị cancelled không nhất thiết có nghĩa code worker đã thoát.
- Future công bố tham chiếu và trạng thái trước khi hoàn tất, không làm object mutable trở thành immutable và không bảo vệ các thay đổi sau đó.
