# `invokeAny` và lựa chọn một kết quả thành công

## 1. Bối cảnh và mục tiêu

Java 5 đưa `Callable`, `Future` và `ExecutorService` vào thư viện chuẩn để tổ chức công việc bất đồng bộ có kết quả. Bên cạnh việc gửi từng tác vụ bằng `submit()`, `ExecutorService` còn có `invokeAny()`: gửi một nhóm tác vụ và nhận kết quả của **một tác vụ hoàn tất thành công**.

API này phù hợp khi có nhiều cách độc lập để tạo ra cùng một loại kết quả, chẳng hạn hỏi nhiều replica của dịch vụ và dùng phản hồi hợp lệ đầu tiên, thử nhiều nguồn dữ liệu dự phòng, chạy nhiều chiến lược tìm kiếm hoặc gửi yêu cầu tới nhiều nhà cung cấp có cùng hợp đồng.

`invokeAny()` không đơn giản là “chạy tác vụ đầu tiên trong danh sách”. Nó thực thi các `Callable` được cung cấp, chờ một tác vụ hoàn tất thành công, trả về kết quả của tác vụ đó và yêu cầu hủy những tác vụ chưa hoàn tất. Nếu mọi tác vụ đều thất bại, lời gọi ném `ExecutionException`.

Sau bài học, bạn có thể:

- Dùng hai overload `invokeAny()` có và không có timeout.
- Hiểu “một kết quả thành công” và cách các tác vụ thất bại được xử lý.
- Phân biệt `invokeAny()` với `invokeAll()`, `submit()` và `ExecutorCompletionService`.
- Xử lý `InterruptedException`, `ExecutionException`, `TimeoutException` và tác vụ bị hủy.
- Thiết kế tác vụ có thể hủy, tránh side effect không kiểm soát và tránh deadlock khi gọi từ worker của cùng executor.

## 2. Chữ ký và cách hoạt động

`ExecutorService` cung cấp hai dạng:

~~~java
<T> T invokeAny(Collection<? extends Callable<T>> tasks)
        throws InterruptedException, ExecutionException;

<T> T invokeAny(
        Collection<? extends Callable<T>> tasks,
        long timeout,
        TimeUnit unit)
        throws InterruptedException, ExecutionException, TimeoutException;
~~~

| Thành phần | Vai trò |
| --- | --- |
| `Collection<? extends Callable<T>> tasks` | Nhóm tác vụ có thể tạo ra kết quả kiểu `T`. |
| `T` | Kiểu kết quả của một tác vụ thành công. |
| Overload không timeout | Chờ đến khi có một tác vụ thành công hoặc mọi tác vụ đều thất bại. |
| Overload có timeout | Chỉ chờ tối đa thời gian chỉ định; nếu chưa có tác vụ thành công, ném `TimeoutException`. |
| Giá trị trả về | Kết quả của một tác vụ hoàn tất thành công. |

Có thể hình dung quy trình:

~~~text
Caller
  |
  | invokeAny(tasks)
  v
ExecutorService gửi các Callable
  |
  +------ Task A -------- thất bại
  |
  +------ Task B -------- chạy tiếp
  |
  +------ Task C -------- thành công: trả kết quả C
  |                         |
  |                         +--> yêu cầu hủy tác vụ chưa hoàn tất
  |
  +------ Task D -------- bị yêu cầu hủy nếu chưa hoàn tất
  |
  v
Caller nhận kết quả của C
~~~

Đây là sơ đồ khái niệm. Thứ tự chạy thực tế phụ thuộc executor, số worker và thời gian của từng tác vụ. Các tác vụ có thể bắt đầu gần như đồng thời; thứ tự trong collection không xác định tác vụ nào thắng.

### Một kết quả thành công, không nhất thiết là tác vụ gửi đầu tiên

Giả sử collection chứa A, B và C theo thứ tự đó:

- A bắt đầu trước nhưng mất nhiều thời gian.
- B hoàn tất nhanh nhưng ném exception.
- C hoàn tất sau B và trả về kết quả hợp lệ.

`invokeAny()` có thể trả kết quả của C. Thất bại của B không làm lời gọi kết thúc ngay nếu vẫn còn tác vụ khác có thể thành công.

Nếu nhiều tác vụ hoàn tất thành công gần nhau, API chỉ cam kết trả về kết quả của **một tác vụ thành công**; không nên dựa vào quy tắc tie-break hoặc thứ tự cụ thể giữa các tác vụ đồng thời.

## 3. Ví dụ hoàn chỉnh: chọn phản hồi thành công đầu tiên

Ví dụ sau dùng cú pháp Java 5 với anonymous class và `Callable<String>`. Ba replica được hỏi song song: replica đầu tiên chậm, replica thứ hai thất bại nhanh, replica thứ ba trả kết quả hợp lệ.

~~~java
import java.util.ArrayList;
import java.util.Collection;
import java.util.concurrent.Callable;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;
import java.util.concurrent.ExecutionException;

public class InvokeAnyDemo {
    public static void main(String[] args) {
        ExecutorService executor = Executors.newFixedThreadPool(3);
        Collection<Callable<String>> candidates =
                new ArrayList<Callable<String>>();

        candidates.add(new Callable<String>() {
            public String call() throws Exception {
                return queryReplica("replica-A", 700, false);
            }
        });
        candidates.add(new Callable<String>() {
            public String call() throws Exception {
                return queryReplica("replica-B", 100, true);
            }
        });
        candidates.add(new Callable<String>() {
            public String call() throws Exception {
                return queryReplica("replica-C", 250, false);
            }
        });

        try {
            String response = executor.invokeAny(
                    candidates, 2, TimeUnit.SECONDS);
            System.out.println("Kết quả được chọn: " + response);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            System.err.println("Luồng gọi bị interrupt");
        } catch (ExecutionException e) {
            System.err.println("Không có replica nào thành công: "
                    + e.getCause());
        } catch (TimeoutException e) {
            System.err.println("Hết thời gian chờ kết quả");
        } finally {
            executor.shutdownNow();
        }
    }

    private static String queryReplica(
            String replica, long delayMillis, boolean fail)
            throws Exception {
        try {
            Thread.sleep(delayMillis);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            throw e;
        }
        if (fail) {
            throw new Exception(replica + " không phản hồi hợp lệ");
        }
        return "Dữ liệu từ " + replica;
    }
}
~~~

Trong tình huống thời gian minh họa:

1. `replica-B` thất bại sau khoảng 100 ms. `invokeAny()` ghi nhận thất bại và tiếp tục chờ.
2. `replica-C` thành công sau khoảng 250 ms. Kết quả của C được trả về.
3. `replica-A` chưa hoàn tất nên bị yêu cầu hủy.

Thời gian trong ví dụ chỉ để minh họa. Trong ứng dụng thực, độ trễ mạng và lịch chạy thread không cố định; không viết kiểm thử phụ thuộc vào đúng thứ tự mili giây này.

### Ví dụ ngắn bằng lambda trong Java hiện đại

Với Java 8 trở lên, có thể viết gọn:

~~~java
Collection<Callable<String>> candidates = Arrays.asList(
        () -> queryPrimary(),
        () -> queryReplica(),
        () -> queryBackup()
);

String result = executor.invokeAny(candidates, 1, TimeUnit.SECONDS);
~~~

Lambda chỉ rút gọn cách tạo `Callable`; ngữ nghĩa lựa chọn kết quả, thất bại và hủy tác vụ vẫn như nhau.

## 4. Thất bại được xử lý như thế nào?

`invokeAny()` tìm một tác vụ hoàn tất **mà không ném exception**. Một tác vụ thất bại không nhất thiết làm cả lời gọi thất bại:

| Kết quả từng tác vụ | Hành vi của `invokeAny()` |
| --- | --- |
| Một tác vụ thành công, các tác vụ khác đang chạy | Trả kết quả thành công đó; yêu cầu hủy các tác vụ chưa hoàn tất. |
| Một tác vụ thất bại, tác vụ khác chưa hoàn tất | Tiếp tục chờ tác vụ còn lại. |
| Một số tác vụ thất bại, một tác vụ thành công | Trả kết quả thành công. |
| Tất cả tác vụ đều thất bại | Ném `ExecutionException`; nguyên nhân của một thất bại được giữ trong `getCause()`. |
| Không tác vụ nào thành công trước timeout | Overload có timeout ném `TimeoutException`. |
| Luồng đang chờ bị interrupt | Ném `InterruptedException`. |

Ví dụ xử lý khi tất cả nguồn đều thất bại:

~~~java
try {
    String result = executor.invokeAny(candidates);
    use(result);
} catch (ExecutionException e) {
    Throwable cause = e.getCause();
    logFailure("Tất cả nguồn đều thất bại", cause);
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();
    return;
}
~~~

`ExecutionException` là lỗi ở cấp lời gọi `invokeAny()`: không có tác vụ nào cung cấp kết quả thành công. `getCause()` cho phép xem nguyên nhân của một lỗi tác vụ; không nên giả định nó tổng hợp toàn bộ exception từ tất cả tác vụ.

### Giá trị null vẫn có thể là một kết quả thành công

`Callable<T>` có thể trả `null`. Nếu một tác vụ kết thúc bình thường và trả `null`, đó vẫn là **thành công** theo hợp đồng của `invokeAny()`. Vì vậy:

- `null` trả về không đồng nghĩa tất cả tác vụ thất bại.
- Nếu nghiệp vụ cần phân biệt “không có dữ liệu” với “tác vụ thành công”, hãy dùng kiểu kết quả rõ ràng như `Optional<T>` (Java 8+) hoặc một đối tượng kết quả có trạng thái.
- Đừng dùng riêng giá trị `null` làm tín hiệu suy đoán rằng không tác vụ nào thành công.

## 5. Overload có timeout

Khi một nhóm tác vụ có thể bị chậm hoặc không phản hồi, overload có timeout giúp caller không chờ vô hạn:

~~~java
try {
    String result = executor.invokeAny(
            candidates,
            500,
            TimeUnit.MILLISECONDS);
    System.out.println(result);
} catch (TimeoutException e) {
    System.err.println("Không có kết quả thành công trong thời hạn");
} catch (ExecutionException e) {
    System.err.println("Tất cả tác vụ đều thất bại: " + e.getCause());
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();
}
~~~

Timeout áp dụng cho **toàn bộ lời gọi chờ kết quả**, không phải timeout riêng cho từng `Callable`. Nếu hết thời hạn mà chưa có tác vụ thành công, `invokeAny()` ném `TimeoutException` và yêu cầu hủy những tác vụ chưa hoàn tất.

Các điểm cần nhớ:

- `timeout` và `unit` cùng mô tả một thời hạn; dùng `TimeUnit` để tránh tự đổi đơn vị.
- Timeout bằng hoặc nhỏ hơn 0 không tạo thời gian chờ hữu ích; nếu không có kết quả thành công sẵn sàng, lời gọi hết hạn.
- Timeout không đảm bảo mọi hoạt động bên ngoài dừng ngay tại đúng thời điểm đó.
- Nếu tác vụ đang gọi API mạng hoặc I/O, hãy đặt timeout ở chính API đó nữa. Interrupt không phải mọi thư viện I/O đều xử lý giống nhau.

Không dùng timeout quá ngắn đến mức phần lớn tác vụ luôn bị hủy trước khi có cơ hội hoàn thành. Hãy chọn thời hạn theo SLA và đo độ trễ thực tế của hệ thống.

## 6. Hủy tác vụ còn lại: best-effort, không phải rollback

Khi `invokeAny()` có kết quả thành công hoặc kết thúc bằng lỗi/timeout, các tác vụ chưa hoàn tất được yêu cầu hủy. Cơ chế hủy của `Future` thường dựa trên interrupt đối với tác vụ đang chạy.

Điều đó **không có nghĩa tác vụ bị hủy chắc chắn dừng ngay**:

- Tác vụ đang chờ trong thao tác interruptible như `Thread.sleep()` thường nhận `InterruptedException`.
- Tác vụ có vòng lặp dài nên kiểm tra `Thread.currentThread().isInterrupted()` định kỳ.
- Tác vụ gọi thư viện bên ngoài có thể không phản ứng với interrupt đúng thời điểm.
- Tác vụ đã ghi dữ liệu ra database, gửi email hoặc tạo side effect trước khi bị hủy thì side effect đó không tự được hoàn tác.

Ví dụ một tác vụ hợp tác với interrupt:

~~~java
Callable<String> cancellable = new Callable<String>() {
    public String call() throws Exception {
        while (!Thread.currentThread().isInterrupted()) {
            doOneSmallStep();
        }
        throw new InterruptedException("Đã nhận yêu cầu hủy");
    }
};
~~~

Nếu `doOneSmallStep()` có thể chặn lâu, nó cũng cần có timeout hoặc cơ chế hủy phù hợp. Chỉ kiểm tra cờ interrupt sau một lời gọi có thể treo vô hạn là chưa đủ.

### Side effect của các tác vụ thua cuộc

Giả sử ba tác vụ đều ghi vào cùng một hệ thống bên ngoài trước khi trả kết quả. `invokeAny()` có thể trả kết quả từ tác vụ C, nhưng A hoặc B có thể đã hoàn tất một side effect trước khi lệnh hủy đến.

Do đó, mô hình “race nhiều nguồn, lấy một kết quả” phù hợp nhất khi tác vụ:

- Chủ yếu đọc dữ liệu hoặc tính toán độc lập.
- Có thể hủy an toàn.
- Không tạo side effect, hoặc side effect có tính idempotent và được kiểm soát.
- Có timeout cho I/O và tài nguyên bên ngoài.

Nếu tác vụ thực hiện thanh toán, gửi lệnh hoặc cập nhật trạng thái không thể lặp lại, không nên nhân bản tác vụ chỉ để chọn kết quả nhanh nhất nếu chưa có cơ chế idempotency, khóa nghiệp vụ hoặc điều phối giao dịch.

## 7. So sánh invokeAny, invokeAll, submit và CompletionService

Các API này giải quyết những nhu cầu khác nhau:

| API | Kết quả nhận được | Khi nào caller tiếp tục? | Tác vụ còn lại |
| --- | --- | --- | --- |
| `submit(callable)` | Một `Future<T>` cho một tác vụ. | Khi submit trả về; chờ kết quả sau bằng `get()`. | Chỉ quản lý tác vụ đã gửi. |
| `invokeAny(tasks)` | Một giá trị `T` thành công. | Khi có một tác vụ thành công hoặc tất cả thất bại. | Tác vụ chưa hoàn tất được yêu cầu hủy. |
| `invokeAll(tasks)` | `List<Future<T>>`. | Khi tất cả tác vụ hoàn tất, hoặc timeout ở overload có thời hạn. | Với overload timeout, tác vụ chưa hoàn tất bị hủy. |
| `ExecutorCompletionService<T>` | `Future<T>` theo thứ tự hoàn tất qua queue. | Caller tự lấy từng kết quả bằng `take()`/`poll()`. | Caller tự quyết định dừng, hủy hoặc tiếp tục thu kết quả. |

### Khi nào dùng invokeAny?

Dùng khi chỉ cần **một kết quả thành công** và không cần biết chính xác tác vụ nào đã tạo ra nó. Đây là API gọn cho “first successful result”.

### Khi nào dùng invokeAll?

Dùng khi cần kết quả của tất cả tác vụ, chẳng hạn truy vấn nhiều phần độc lập rồi tổng hợp:

~~~java
List<Future<String>> futures = executor.invokeAll(candidates);
for (Future<String> future : futures) {
    try {
        System.out.println(future.get());
    } catch (ExecutionException e) {
        logFailure("Một tác vụ thất bại", e.getCause());
    }
}
~~~

`invokeAll()` chờ toàn bộ nhóm hoàn tất; nó không dừng khi vừa có một tác vụ thành công.

### Khi cần biết tác vụ nào hoàn thành

`invokeAny()` chỉ trả giá trị `T`, không trả `Future` của tác vụ thắng. Nếu cần biết nguồn, metadata hoặc thứ tự hoàn tất, `ExecutorCompletionService` phù hợp hơn:

~~~java
ExecutorCompletionService<String> completion =
        new ExecutorCompletionService<String>(executor);

List<Future<String>> submitted = new ArrayList<Future<String>>();
for (Callable<String> task : candidates) {
    submitted.add(completion.submit(task));
}

int remaining = candidates.size();
String winner = null;
boolean found = false;

while (remaining > 0 && !found) {
    Future<String> completed = completion.take();
    remaining--;
    try {
        winner = completed.get();
        found = true; // Kể cả khi kết quả hợp lệ là null
    } catch (ExecutionException e) {
        logFailure("Tác vụ vừa hoàn tất thất bại", e.getCause());
    }
}

if (found) {
    for (Future<String> future : submitted) {
        if (!future.isDone()) {
            future.cancel(true);
        }
    }
    use(winner);
} else {
    logFailure("Không có tác vụ nào thành công", null);
}
~~~

Đoạn ví dụ chỉ lấy một completion; ứng dụng đầy đủ cần tiếp tục lấy các completion khác, xử lý lỗi, xác định điều kiện dừng và hủy `Future` còn lại nếu chỉ cần một thành công. `CompletionService` cho quyền kiểm soát chi tiết hơn, đổi lại caller phải tự quản lý vòng đời các tác vụ.

## 8. Tránh deadlock khi gọi invokeAny từ chính executor

Một lỗi thiết kế dễ gặp là một tác vụ đang chạy trong executor lại gọi `invokeAny()` trên **chính executor đó** để gửi các tác vụ con.

Ví dụ nguy hiểm với single-thread executor:

~~~java
final Collection<Callable<String>> childTasks =
        Collections.<Callable<String>>singletonList(
                new Callable<String>() {
                    public String call() {
                        return "child result";
                    }
                });

ExecutorService executor = Executors.newSingleThreadExecutor();

executor.submit(new Runnable() {
    public void run() {
        // Tác vụ cha đang chiếm worker duy nhất.
        // Các Callable con được gửi vào cùng executor nhưng không có worker chạy.
        // Lời gọi invokeAny sẽ chờ các tác vụ con và có thể deadlock.
        try {
            executor.invokeAny(childTasks);
        } catch (Exception e) {
            throw new RuntimeException(e);
        }
    }
});
~~~

Worker duy nhất đang bị chặn bên trong `invokeAny()`, trong khi các task con nằm trong hàng đợi và không có worker rảnh để chạy. Với fixed pool, vấn đề tương tự có thể xảy ra nếu tất cả worker đều bị các tác vụ cha chiếm và mỗi tác vụ cha chờ các tác vụ con trên cùng pool.

Cách tránh:

- Gọi `invokeAny()` từ luồng điều phối bên ngoài executor đang chạy các tác vụ con.
- Dùng executor riêng cho nhóm tác vụ con nếu thực sự cần mô hình lồng nhau.
- Tránh để toàn bộ worker của một pool chờ công việc chỉ có thể chạy trên chính pool đó.
- Khi có thể, thiết kế luồng xử lý phẳng hơn thay vì lồng lời gọi blocking.

## 9. Lỗi đầu vào và các ngoại lệ cần biết

| Ngoại lệ | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| `InterruptedException` | Luồng caller bị interrupt trong lúc chờ. | Khôi phục cờ interrupt nếu không xử lý tiếp; kết thúc hoặc truyền tín hiệu hủy lên tầng gọi. |
| `ExecutionException` | Tất cả tác vụ đều thất bại, không có kết quả thành công. | Kiểm tra `getCause()` và áp dụng chính sách fallback. |
| `TimeoutException` | Overload có timeout hết hạn trước khi có tác vụ thành công. | Trả trạng thái timeout, thử lại có giới hạn hoặc dùng nguồn dự phòng khác. |
| `RejectedExecutionException` | Executor không nhận tác vụ, ví dụ đã shutdown hoặc chính sách từ chối kích hoạt. | Kiểm tra vòng đời executor và xử lý tải/từ chối. |
| `IllegalArgumentException` | Collection tác vụ rỗng. | Kiểm tra danh sách đầu vào trước khi gọi. |
| `NullPointerException` | Collection, phần tử tác vụ hoặc `TimeUnit` không hợp lệ theo hợp đồng API. | Xác thực đầu vào; không đưa `null` vào collection tác vụ. |

`invokeAny()` cần ít nhất một `Callable`. Nếu danh sách rỗng, không có ứng viên nào có thể thành công nên API báo `IllegalArgumentException`. Một `Callable` trả `null` vẫn là hoàn tất bình thường, khác với một phần tử tác vụ `null` trong collection đầu vào.

## 10. Thiết kế nhóm tác vụ cạnh tranh an toàn

Trước khi gửi cùng một loại yêu cầu tới nhiều nguồn, hãy xác định:

1. **Kết quả nào được xem là thành công?** `Callable.call()` phải trả về bình thường chỉ khi kết quả đáp ứng điều kiện hợp lệ.
2. **Lỗi nào có thể bỏ qua?** Ví dụ một replica lỗi tạm thời có thể được xem là ứng viên thất bại; lỗi cấu hình hoặc lỗi bảo mật có thể cần báo ngay ở tầng nghiệp vụ.
3. **Có thể hủy an toàn không?** Tác vụ phải phản ứng với interrupt hoặc có timeout I/O.
4. **Có side effect không?** Đảm bảo các tác vụ cạnh tranh không cùng thực hiện một thao tác không thể lặp lại.
5. **Có deadline tổng thể không?** Dùng overload timeout và đặt timeout tương ứng ở client mạng/database.
6. **Có cần biết nguồn thắng không?** Nếu cần, trả về một đối tượng chứa cả source và value, hoặc dùng `ExecutorCompletionService`.
7. **Ai sở hữu executor?** Thành phần tạo executor thường chịu trách nhiệm shutdown; không đóng một executor dùng chung do thành phần khác quản lý.

Ví dụ có thể gói nguồn và kết quả trong cùng kiểu:

~~~java
final class LookupResult {
    private final String source;
    private final String value;

    LookupResult(String source, String value) {
        this.source = source;
        this.value = value;
    }

    String source() {
        return source;
    }

    String value() {
        return value;
    }
}
~~~

Mỗi `Callable<LookupResult>` trả cả nguồn và dữ liệu. `invokeAny()` vẫn chỉ chọn một kết quả thành công, nhưng caller có thể biết nguồn thắng thông qua trường `source`.

## 11. Bài tập tự kiểm tra

**Câu 1.** Ba `Callable` được gửi theo thứ tự A, B, C. A hoàn tất sau 500 ms, B thất bại sau 100 ms, C thành công sau 200 ms. `invokeAny()` có thể trả kết quả nào?

**Đáp án:** Kết quả của C. B thất bại nên không kết thúc lời gọi; C là tác vụ thành công đầu tiên trong tình huống này.

**Câu 2.** Nếu một tác vụ trả `null` mà không ném exception, đó có được tính là thành công không?

**Đáp án:** Có. `null` là một giá trị trả về bình thường; caller cần kiểu kết quả rõ ràng nếu muốn phân biệt trạng thái không có dữ liệu.

**Câu 3.** Khi tất cả `Callable` đều ném exception, `invokeAny()` ném gì?

**Đáp án:** `ExecutionException`. Có thể xem một nguyên nhân lỗi qua `getCause()`.

**Câu 4.** `invokeAny(tasks, 300, TimeUnit.MILLISECONDS)` có timeout riêng 300 ms cho từng tác vụ không?

**Đáp án:** Không. Đây là thời hạn chờ tổng thể của lời gọi `invokeAny()`.

**Câu 5.** Sau khi một tác vụ thành công, các tác vụ còn lại có chắc chắn đã dừng ngay không?

**Đáp án:** Không. Chúng được yêu cầu hủy; tác vụ đang chạy phải hợp tác với interrupt hoặc cơ chế timeout. Side effect đã xảy ra không tự rollback.

**Câu 6.** Vì sao `invokeAny()` không phù hợp nếu caller cần danh sách tất cả kết quả?

**Đáp án:** Nó chỉ trả về một giá trị thành công và hủy các tác vụ chưa hoàn tất. Dùng `invokeAll()` nếu cần kết quả của toàn bộ nhóm.

**Câu 7.** Vì sao một tác vụ trong single-thread executor gọi `invokeAny()` trên chính executor đó có thể deadlock?

**Đáp án:** Tác vụ cha giữ worker duy nhất và chờ các task con; task con nằm trong hàng đợi nhưng không có worker rảnh để chạy.

## Ghi nhớ

`ExecutorService.invokeAny()` chạy một nhóm `Callable<T>` và trả kết quả của **một tác vụ hoàn tất thành công**. Tác vụ thất bại không ngăn các ứng viên còn lại tiếp tục; chỉ khi mọi tác vụ đều thất bại mới nhận `ExecutionException`. Overload có timeout giới hạn thời gian chờ bằng `TimeoutException`. Khi lời gọi kết thúc, tác vụ chưa hoàn tất được yêu cầu hủy, nhưng interrupt không rollback side effect và không buộc mọi tác vụ dừng ngay. Dùng `invokeAny()` khi chỉ cần một kết quả; chọn `invokeAll()` nếu cần tất cả kết quả, hoặc `ExecutorCompletionService` nếu cần xử lý theo thứ tự hoàn tất và nhận diện từng tác vụ.

### Tài liệu tham khảo

- [Java SE API — `ExecutorService.invokeAny`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ExecutorService.html#invokeAny(java.util.Collection)): overload không timeout, kết quả thành công và hủy tác vụ chưa hoàn tất.
- [Java SE API — `ExecutorService.invokeAny` có timeout](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ExecutorService.html#invokeAny(java.util.Collection,long,java.util.concurrent.TimeUnit)): timeout và ngoại lệ.
- [Java SE API — `Callable`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Callable.html): tác vụ có kết quả và có thể ném exception.
- [Java SE API — `ExecutorCompletionService`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ExecutorCompletionService.html): thu kết quả theo thứ tự tác vụ hoàn tất.
- [Java SE API — `Future`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Future.html): trạng thái, lấy kết quả và yêu cầu hủy tác vụ.
