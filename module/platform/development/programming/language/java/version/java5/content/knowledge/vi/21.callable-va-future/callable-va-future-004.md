# ExecutionException và cách truy nguyên lỗi gốc từ Future

Khi một tác vụ chạy bất đồng bộ qua ExecutorService, lỗi phát sinh bên trong tác vụ không nhất thiết được ném trực tiếp trên luồng gửi tác vụ. Với Future, luồng nhận kết quả thường quan sát lỗi thông qua **ExecutionException khi gọi Future.get()**. Ngoại lệ này đóng vai trò lớp bao để báo rằng computation đã hoàn tất nhưng thất bại; nguyên nhân do tác vụ ném ra có thể được lấy bằng getCause().

Để xử lý đúng, cần phân biệt lỗi của tác vụ với việc luồng chờ bị interrupt, hết thời gian chờ hoặc future bị hủy. Đây là kỹ năng quan trọng khi dùng Callable, ExecutorService và Future trong Java hiện đại.

Bài thuộc chương **Callable và Future** của module JAVA_VERSION_JAVA5. Các API này có từ Java 5 và vẫn còn được sử dụng. Nội dung tập trung vào cách đọc cause chain, giữ stack trace, phân loại lỗi và đưa ra chính sách retry/hủy phù hợp.

## 1. Vì sao Future.get() ném ExecutionException?

Callable<V> có thể trả về giá trị hoặc ném exception:

```java
Callable<String> task = () -> {
    throw new IOException("Không đọc được dữ liệu");
};
```

Khi task chạy trong executor, luồng worker thực thi call(). Nếu call() ném exception, kết quả của computation được đánh dấu hoàn tất bất thường. Khi luồng khác gọi future.get(), nó nhận ExecutionException thay vì nhận trực tiếp IOException.

```java
ExecutorService executor = Executors.newSingleThreadExecutor();

try {
    Future<String> future = executor.submit(() -> {
        throw new IOException("Không đọc được dữ liệu");
    });

    future.get();
} catch (ExecutionException e) {
    System.out.println(e.getClass().getSimpleName());
    System.out.println(e.getCause().getClass().getSimpleName());
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();
} finally {
    executor.shutdown();
}
```

Kết quả minh họa:

```text
ExecutionException
IOException
```

ExecutionException là ngoại lệ có kiểm tra được Future.get() dùng để biểu diễn rằng **tác vụ đã kết thúc do lỗi**. Nó giữ nguyên exception gây lỗi làm cause để bên gọi có thể phân tích.

Điểm quan trọng:

- get() có thể chờ task hoàn tất; khi task thất bại, nó ném ExecutionException.
- getCause() trả về exception hoặc throwable đã làm computation thất bại.
- ExecutionException không đồng nghĩa task bị interrupt hay bị hủy.
- Nếu task hoàn tất bình thường, get() trả về kết quả; không có ExecutionException.

## 2. Đọc lỗi gốc bằng getCause()

ExecutionException kế thừa cơ chế cause từ Throwable. Vì vậy, thao tác đầu tiên khi xử lý là đọc:

```java
catch (ExecutionException e) {
    Throwable cause = e.getCause();
    // Phân loại lỗi do task gây ra.
}
```

Ví dụ một task gọi tầng dịch vụ khác:

```java
Callable<String> task = () -> {
    try {
        return readRemoteData();
    } catch (IOException e) {
        throw new IllegalStateException("Không thể tải cấu hình", e);
    }
};
```

Chuỗi lỗi có thể có dạng:

```text
ExecutionException
    └── IllegalStateException: Không thể tải cấu hình
            └── IOException: Connection reset
```

Trong trường hợp này:

- future.get() ném ExecutionException.
- e.getCause() trả về IllegalStateException.
- e.getCause().getCause() trả về IOException.

**Cause trực tiếp** và **root cause sâu nhất** là hai khái niệm khác nhau. getCause() chỉ lấy nguyên nhân trực tiếp. Nếu ứng dụng có nhiều tầng bọc exception, phải đi tiếp theo chuỗi getCause() để tìm nguyên nhân sâu hơn.

Không nên mặc định throwable sâu nhất luôn là lỗi cần hiển thị cho người dùng. Các lớp bao có thể bổ sung ngữ cảnh nghiệp vụ quan trọng như thao tác nào thất bại, ID tài nguyên nào liên quan hoặc boundary nào đã gặp lỗi.

## 3. Cause chain: giữ ngữ cảnh qua nhiều tầng

Một ứng dụng thường có nhiều lớp:

```text
HTTP/API layer
    |
    v
Service layer
    |
    v
Repository layer
    |
    v
Database / File / Remote service
```

Mỗi tầng có thể bổ sung ngữ cảnh bằng cách bọc exception gốc:

```java
try {
    return repository.loadConfig();
} catch (SQLException e) {
    throw new ConfigurationException(
        "Không thể tải cấu hình ứng dụng", e
    );
}
```

Khi task này được submit và lỗi đi qua Future.get(), cause chain có thể là:

```text
ExecutionException
  -> ConfigurationException
       -> SQLException
```

Tầng gọi có thể:

1. Dùng ConfigurationException để quyết định chính sách nghiệp vụ ở tầng dịch vụ.
2. Dùng SQLException để phân loại nguyên nhân hạ tầng hoặc mã lỗi database.
3. Ghi log toàn bộ chuỗi để không mất ngữ cảnh.

Chỉ lấy message của exception sâu nhất có thể làm mất thông tin mà tầng trên đã bổ sung. Ngược lại, chỉ log ExecutionException.getMessage() thường chưa đủ để chẩn đoán vì message của lớp bao không nhất thiết chứa đầy đủ nguyên nhân.

## 4. Phân biệt ExecutionException với các exception khác từ Future.get()

Future.get() có thể ném nhiều loại exception, mỗi loại thể hiện một tình huống khác nhau:

| Exception | Ý nghĩa | Task có nhất thiết thất bại không? |
| --- | --- | --- |
| ExecutionException | Computation đã kết thúc bất thường do lỗi bên trong task | Có, task hoàn tất với lỗi |
| InterruptedException | Luồng đang gọi get() bị interrupt trong lúc chờ | Không; task có thể vẫn đang chạy |
| TimeoutException | Hết thời hạn của get(timeout, unit) trước khi có kết quả | Không; task có thể tiếp tục chạy |
| CancellationException | Future đã bị hủy | Future đã ở trạng thái cancelled; task có thể đã dừng hoặc đang phản ứng với interrupt |

Ví dụ:

```java
try {
    Result result = future.get(2, TimeUnit.SECONDS);
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();
} catch (ExecutionException e) {
    handleTaskFailure(e.getCause());
} catch (TimeoutException e) {
    handleWaitTimeout();
} catch (CancellationException e) {
    handleCancellation();
}
```

Không nên gộp tất cả vào một nhánh “task lỗi”. InterruptedException nói về **luồng chờ**, TimeoutException nói về **thời hạn chờ**, còn ExecutionException nói về **kết quả computation**.

## 5. InterruptedException không phải lỗi gốc của task

Khi một luồng gọi future.get(), nó có thể đang chờ. Nếu một luồng khác gọi interrupt() trên luồng chờ đó, get() ném InterruptedException.

```java
try {
    Result result = future.get();
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();
    return;
} catch (ExecutionException e) {
    handleTaskFailure(e.getCause());
}
```

Việc luồng chờ bị interrupt **không tự chứng minh computation bên trong future đã thất bại**. Future có thể vẫn đang chạy và có thể hoàn tất sau đó. Nếu chính sách yêu cầu dừng task, bên gọi phải yêu cầu hủy riêng bằng future.cancel(true) hoặc dùng cơ chế dừng phù hợp.

Khi bắt InterruptedException mà không truyền tiếp, cần khôi phục trạng thái interrupt bằng Thread.currentThread().interrupt() sau khi thực hiện cleanup phù hợp. Không nên chuyển InterruptedException thành ExecutionException hoặc coi nó là cause của lỗi task.

## 6. TimeoutException không có nghĩa task đã thất bại

get(timeout, unit) giới hạn thời gian **luồng gọi chờ kết quả**:

```java
try {
    Result result = future.get(3, TimeUnit.SECONDS);
} catch (TimeoutException e) {
    System.out.println("Chưa có kết quả trong 3 giây");
}
```

Hết ba giây, future không tự động bị hủy. Task có thể:

- Đang thực thi bình thường và hoàn tất sau đó.
- Đang chờ I/O hoặc tài nguyên khác.
- Đã hoàn tất ngay sau khi luồng gọi hết thời gian chờ.
- Bị treo do lỗi thiết kế hoặc phụ thuộc bên ngoài.

Nếu ứng dụng muốn hủy task sau timeout, cần gọi riêng future.cancel(true) và hiểu rằng interrupt là yêu cầu hợp tác, không phải bảo đảm dừng tức thì.

**Cẩn trọng khi retry:** timeout của get không chứng minh lần thực hiện đầu đã thất bại. Nếu gửi lại một giao dịch không idempotent, hệ thống có thể thực hiện thao tác hai lần. Cần có request ID/idempotency key hoặc cơ chế xác nhận trạng thái trước khi retry.

## 7. CancellationException khác với ExecutionException

Một future có thể bị hủy:

```java
Future<String> future = executor.submit(longRunningTask);

boolean cancelled = future.cancel(true);
```

Sau khi future ở trạng thái cancelled, gọi get() sẽ ném CancellationException trực tiếp; không phải ExecutionException bọc một lỗi cancellation.

Phân biệt:

- ExecutionException: task đã chạy và computation kết thúc bất thường.
- CancellationException: bên gọi quan sát một future đã bị hủy.
- cancel(true): yêu cầu interrupt nếu task đang chạy; task cần hợp tác để kết thúc.
- cancel(false): yêu cầu hủy nhưng không yêu cầu interrupt worker đang chạy.

Hủy future không đồng nghĩa nghiệp vụ bên trong đã rollback. Nếu task đã gửi request đến hệ thống ngoài hoặc ghi dữ liệu, hủy future không tự hoàn tác tác dụng phụ đã xảy ra.

## 8. Phân tích cause theo kiểu exception

Sau khi lấy cause trực tiếp, hãy phân loại theo **kiểu lỗi có ý nghĩa với ứng dụng**:

```java
try {
    return future.get();
} catch (ExecutionException e) {
    Throwable cause = e.getCause();

    if (cause instanceof IOException) {
        IOException io = (IOException) cause;
        throw new ServiceUnavailableException(
            "Không thể đọc dữ liệu từ nguồn ngoài", io
        );
    }

    if (cause instanceof IllegalArgumentException) {
        throw new InvalidRequestException(
            "Tham số tác vụ không hợp lệ", cause
        );
    }

    throw new TaskFailedException(
        "Tác vụ bất đồng bộ thất bại", cause
    );
}
```

Ví dụ dùng cú pháp instanceof cổ điển để có thể đọc trên nhiều phiên bản Java. Với JDK mới, có thể dùng pattern matching for instanceof để giảm ép kiểu thủ công.

Khi phân loại:

- Ưu tiên các exception nghiệp vụ mà API đã định nghĩa.
- Phân biệt lỗi đầu vào, lỗi hạ tầng và lỗi không mong đợi.
- Giữ cause khi tạo exception ở tầng trên bằng constructor nhận cause.
- Không chuyển mọi lỗi thành một thông báo chung nếu hệ thống cần retry hoặc phản hồi khác nhau.

Nếu getCause() trả null (có thể gặp với một ExecutionException được tạo thủ công), hãy xử lý như một lỗi không có cause thay vì gọi tiếp getCause() và phát sinh NullPointerException.

## 9. Truy nguyên root cause sâu nhất

Nếu cần hiển thị hoặc phân loại lỗi ở tầng sâu, có thể duyệt chuỗi cause. Ví dụ helper:

```java
import java.util.Collections;
import java.util.IdentityHashMap;
import java.util.Set;

static Throwable rootCause(Throwable error) {
    if (error == null) {
        return null;
    }

    Set<Throwable> seen =
        Collections.newSetFromMap(new IdentityHashMap<>());
    Throwable current = error;

    while (current != null && seen.add(current)) {
        Throwable next = current.getCause();
        if (next == null || seen.contains(next)) {
            return current;
        }
        current = next;
    }
    return current;
}
```

Với cause chain thông thường không có vòng lặp, helper trả về throwable sâu nhất. Tập hợp identity là biện pháp phòng vệ khi làm việc với exception tùy chỉnh có cause graph bất thường; nó tránh duyệt vô hạn nếu chuỗi có chu trình.

Sử dụng:

```java
catch (ExecutionException e) {
    Throwable directCause = e.getCause();
    Throwable root = rootCause(directCause);

    logger.error("Tác vụ xử lý dữ liệu thất bại", e);
    if (root != null) {
        logger.error("Nguyên nhân sâu nhất: {}", root.toString());
    }
}
```

Nên ghi log toàn bộ ExecutionException để giữ stack trace và ngữ cảnh các lớp bao. Dòng log root cause chỉ là thông tin bổ sung; không thay thế stack trace đầy đủ.

### Root cause không phải lúc nào cũng là chẩn đoán tốt nhất

Ví dụ:

```text
ExecutionException
  -> PaymentProcessingException: Thanh toán đơn ORD-42 thất bại
       -> SocketTimeoutException: Read timed out
```

Root cause là SocketTimeoutException, nhưng thông tin ORD-42 trong PaymentProcessingException có giá trị để điều tra nghiệp vụ. Khi log, nên giữ cả chuỗi; khi quyết định retry, cần xem cả loại lỗi hạ tầng lẫn trạng thái nghiệp vụ.

## 10. Exception gốc, suppressed exception và stack trace

Cause chain không phải nơi chứa mọi lỗi xảy ra trong quá trình xử lý. Java còn có **suppressed exceptions** thông qua Throwable.getSuppressed().

Ví dụ try-with-resources:

```java
try (InputStream input = Files.newInputStream(path)) {
    throw new IOException("Lỗi khi đọc nội dung");
}
```

Nếu việc đóng resource cũng thất bại, exception phát sinh trong quá trình đóng có thể được đính kèm như suppressed exception trên exception chính. Khi task này thất bại qua Future:

- ExecutionException.getCause() trả exception chính của task.
- cause.getSuppressed() có thể chứa lỗi phát sinh trong quá trình cleanup.
- Stack trace của exception chính và suppressed exceptions giúp xác định cả lỗi thao tác lẫn lỗi giải phóng tài nguyên.

Khi ghi log, truyền toàn bộ throwable cho logging framework:

```java
catch (ExecutionException e) {
    logger.error("Tác vụ bất đồng bộ thất bại", e);
}
```

Tránh chỉ ghi:

```java
logger.error(e.getMessage());
```

Chỉ log message sẽ làm mất stack trace và có thể làm mất cause chain, khiến việc truy nguyên lỗi khó hơn. Cũng tránh log cùng một throwable ở mọi tầng mà không có ngữ cảnh mới, vì có thể tạo log trùng lặp.

## 11. Lỗi khi task được gửi bằng submit và execute

Hai cách giao task cho executor có cách quan sát exception khác nhau:

| Cách gửi | Task lỗi | Cách bên gọi quan sát |
| --- | --- | --- |
| submit(Callable) | Exception được lưu trong computation của Future | Gọi Future.get() nhận ExecutionException |
| submit(Runnable) | Exception được lưu trong Future | Gọi Future.get() nhận ExecutionException |
| execute(Runnable) | Unchecked exception có thể thoát khỏi task trên worker thread | Không có Future; xử lý qua cơ chế uncaught exception/handler và hook của executor |

Với task gửi qua submit, nếu không có ai gọi get() hoặc kiểm tra trạng thái kết quả theo cách khác, lỗi có thể không được ghi nhận trong luồng gọi. Đó là lý do các hệ thống thường lưu và thu thập future, hoặc thiết kế callback/monitoring riêng.

Với ThreadPoolExecutor, hook afterExecute(Runnable, Throwable) có thể nhận Throwable trực tiếp khi task thực thi bằng execute bị ném lỗi. Với task gửi bằng submit, exception thường được FutureTask giữ bên trong; tham số Throwable của hook có thể là null dù task thất bại. Nếu cần quan sát lỗi từ task submitted trong hook, cần kiểm tra future đã hoàn tất và lấy exception theo cách không chặn worker.

Không nên dựa vào log của worker thread để thay thế cơ chế quản lý kết quả ở tầng gọi.

## 12. So sánh Future.get() với CompletableFuture

CompletableFuture bổ sung cách kết hợp nhiều giai đoạn bất đồng bộ. Nó vẫn hỗ trợ Future, nhưng API quan sát lỗi có một khác biệt quan trọng:

| Cách lấy kết quả | Khi computation thất bại |
| --- | --- |
| Future.get() | Ném ExecutionException |
| CompletableFuture.get() | Ném ExecutionException theo hợp đồng Future |
| CompletableFuture.join() | Ném CompletionException (unchecked) |

Ví dụ:

```java
CompletableFuture<String> future =
    CompletableFuture.supplyAsync(() -> {
        throw new IllegalStateException("Dữ liệu không hợp lệ");
    });

try {
    future.join();
} catch (CompletionException e) {
    Throwable cause = e.getCause();
    System.out.println(cause);
}
```

join() không khai báo checked exception nên tiện khi kết hợp pipeline, nhưng lỗi được báo qua CompletionException. Nếu dùng get() trên cùng future, caller làm việc theo hợp đồng Future và xử lý ExecutionException.

Các giai đoạn như exceptionally, handle và whenComplete cho phép xử lý lỗi trong pipeline. Khi nhận exception, có thể gặp lớp bao CompletionException; cần kiểm tra cause chain trước khi quyết định chuyển tiếp, khôi phục hoặc chuyển đổi lỗi.

Không nên gỡ mọi lớp exception một cách mù quáng. Một lớp bao có thể chứa ngữ cảnh hoặc biểu thị ranh giới API quan trọng. Chỉ unwrap những wrapper mà hợp đồng ứng dụng xác định là wrapper kỹ thuật.

## 13. Chính sách retry dựa trên cause

Không phải lỗi nào trong ExecutionException cũng nên retry. Quyết định cần dựa trên **loại lỗi**, **tính idempotent của thao tác** và **trạng thái đã xảy ra ở hệ thống ngoài**.

| Nhóm lỗi | Hành động thường phù hợp |
| --- | --- |
| Lỗi đầu vào/validation | Không retry; sửa dữ liệu hoặc trả lỗi cho caller |
| Lỗi cấu hình hoặc quyền truy cập | Không retry liên tục; cần sửa cấu hình/quyền |
| Lỗi kết nối tạm thời, timeout dịch vụ ngoài | Có thể retry có giới hạn nếu thao tác idempotent và có backoff |
| Conflict do cập nhật đồng thời | Đọc lại trạng thái và áp dụng chính sách nghiệp vụ; không retry vô hạn |
| Lỗi lập trình như NullPointerException | Không retry như lỗi hạ tầng; ghi nhận và sửa nguyên nhân |
| InterruptedException ở luồng chờ | Tôn trọng interrupt; không tự coi là task failure để retry |
| TimeoutException từ Future.get(timeout, ...) | Task có thể vẫn chạy; xác định trạng thái trước khi gửi lại |
| CancellationException | Xử lý theo yêu cầu hủy; không tự động chạy lại nếu chưa có chính sách |

Một mẫu retry phải đặt giới hạn:

```java
int maxAttempts = 3;

for (int attempt = 1; attempt <= maxAttempts; attempt++) {
    try {
        return executor.submit(callable).get();
    } catch (ExecutionException e) {
        Throwable cause = e.getCause();
        if (!isTransient(cause) || attempt == maxAttempts) {
            throw new TaskFailedException("Task thất bại", cause);
        }
        backoff(attempt);
    } catch (InterruptedException e) {
        Thread.currentThread().interrupt();
        throw new TaskInterruptedException(e);
    }
}
```

Đoạn mã là khung minh họa; isTransient và backoff phải được định nghĩa theo hệ thống. Trong triển khai thật, cần quản lý executor, timeout, cancellation và tránh gửi lại khi task trước có thể vẫn đang chạy.

**Đặc biệt với thao tác ghi hoặc thanh toán:** nếu không biết task trước đã thực hiện thành công ở hệ thống ngoài hay chưa, retry có thể tạo tác dụng phụ lặp. Dùng idempotency key, transaction ID hoặc cơ chế truy vấn trạng thái để giải quyết sự không chắc chắn.

## 14. Một hàm xử lý lỗi tập trung

Ứng dụng có thể gom logic phân loại lỗi ở một nơi thay vì lặp lại ở mọi chỗ gọi get():

```java
static RuntimeException translateExecutionFailure(
        String operation, ExecutionException failure) {
    Throwable cause = failure.getCause();

    if (cause instanceof IOException) {
        return new ExternalServiceException(
            operation + " thất bại do lỗi I/O", cause
        );
    }

    if (cause instanceof IllegalArgumentException) {
        return new InvalidTaskInputException(
            operation + " nhận dữ liệu không hợp lệ", cause
        );
    }

    return new AsyncTaskException(
        operation + " thất bại", cause == null ? failure : cause
    );
}
```

Các lớp ExternalServiceException, InvalidTaskInputException và AsyncTaskException là exception nghiệp vụ do ứng dụng tự định nghĩa. Hàm giữ cause để stack trace tiếp tục truy nguyên được lỗi gốc.

Ở nơi gọi:

```java
try {
    return future.get();
} catch (ExecutionException e) {
    logger.error("Operation thất bại", e);
    throw translateExecutionFailure("load-customer", e);
}
```

Chỉ chuyển exception sang unchecked exception khi chữ ký API hoặc tầng gọi phù hợp. Nếu tầng hiện tại có thể khai báo checked exception nghiệp vụ, có thể trả về hoặc ném checked exception thay vì ép mọi lỗi thành runtime exception.

## 15. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Chỉ đọc ExecutionException.getMessage() | Mất thông tin lỗi gốc và stack trace | Đọc getCause() và log toàn bộ throwable |
| Nhầm InterruptedException là lỗi task | Xử lý sai luồng chờ và có thể mất tín hiệu dừng | Khôi phục interrupt hoặc truyền tiếp |
| Nhầm TimeoutException là task thất bại | Retry có thể chạy trùng tác dụng phụ | Kiểm tra trạng thái task và idempotency |
| Nhầm CancellationException với ExecutionException | Sai chính sách hủy và xử lý lỗi | Phân loại riêng trạng thái cancelled |
| Chỉ lấy root cause rồi bỏ exception bao | Mất ngữ cảnh nghiệp vụ ở các tầng | Giữ cause chain và log throwable ban đầu |
| Bắt ExecutionException rồi trả null | Che giấu lỗi, caller tưởng task thành công | Ném lỗi nghiệp vụ hoặc trả kiểu kết quả thể hiện failure rõ ràng |
| Retry mọi exception | Lặp lỗi validation hoặc lỗi lập trình | Chỉ retry lỗi tạm thời theo chính sách |
| Không gọi Future.get() và không quan sát task | Lỗi từ submit có thể bị bỏ sót | Thu thập future hoặc có cơ chế quan sát completion |
| Cho rằng cancel là rollback | Tác dụng phụ ngoài hệ thống có thể đã xảy ra | Thiết kế cancellation và compensation riêng |
| Bọc lại exception mà bỏ cause | Mất chuỗi truy nguyên | Dùng constructor nhận cause |

## 16. Bài thực hành

### Bài 1: Xác định cause trực tiếp

```java
Future<String> future = executor.submit(() -> {
    throw new IllegalStateException(
        "Service lỗi", new IOException("Connection reset")
    );
});
```

Khi future.get() ném ExecutionException:

1. getCause() trả về loại exception nào?
2. Root cause sâu nhất là gì?

**Đáp án:** cause trực tiếp là IllegalStateException; cause sâu hơn là IOException với message Connection reset.

### Bài 2: Phân loại exception

Một luồng gọi future.get(1, TimeUnit.SECONDS) và nhận TimeoutException. Có thể kết luận task đã thất bại không?

**Đáp án:** Không. Chỉ có thời gian chờ của caller hết hạn. Task có thể vẫn chạy hoặc hoàn tất sau đó. Muốn dừng phải yêu cầu hủy riêng và xử lý khả năng tác dụng phụ đã xảy ra.

### Bài 3: Khôi phục interrupt

```java
try {
    future.get();
} catch (InterruptedException e) {
    // TODO
}
```

**Đáp án:** nếu không truyền exception lên tầng gọi, thực hiện cleanup phù hợp rồi gọi Thread.currentThread().interrupt(). Không coi exception này là cause của computation.

### Bài 4: Chọn lỗi cần retry

Một task có thể ném IOException, IllegalArgumentException hoặc NullPointerException.

**Gợi ý đáp án:** chỉ xem xét retry IOException nếu đó là lỗi I/O tạm thời và thao tác có thể retry an toàn. Không retry mặc định lỗi dữ liệu đầu vào hoặc lỗi lập trình. Cần giới hạn số lần và backoff.

## 17. Quy tắc áp dụng trong Java hiện đại

1. Khi Future.get() ném ExecutionException, đọc getCause() để lấy throwable trực tiếp do task gây ra.
2. Phân biệt cause trực tiếp với root cause sâu nhất; giữ lại các lớp bao mang ngữ cảnh nghiệp vụ.
3. Phân loại riêng ExecutionException, InterruptedException, TimeoutException và CancellationException.
4. Khi bắt InterruptedException, truyền tiếp hoặc khôi phục cờ interrupt; không quy nó thành lỗi của task.
5. Khi hết timeout, không giả định task đã dừng; cân nhắc cancellation, trạng thái hệ thống ngoài và idempotency trước khi retry.
6. Log throwable đầy đủ để giữ stack trace, cause chain và suppressed exceptions; tránh chỉ log message.
7. Chỉ retry lỗi tạm thời theo chính sách có giới hạn, backoff và bảo vệ tác dụng phụ lặp.
8. Với CompletableFuture, hiểu khác biệt giữa get() và join(); kiểm tra ExecutionException hoặc CompletionException theo API đã gọi.
9. Quản lý future và executor có chủ đích để lỗi bất đồng bộ không bị bỏ sót và tài nguyên được đóng đúng vòng đời.

ExecutionException là ranh giới thông báo lỗi giữa computation bất đồng bộ và luồng nhận kết quả. Đọc đúng getCause(), bảo toàn cause chain và phân biệt lỗi task với trạng thái chờ/hủy giúp ứng dụng Java xử lý lỗi chính xác, dễ điều tra và tránh retry gây tác dụng phụ ngoài ý muốn.
