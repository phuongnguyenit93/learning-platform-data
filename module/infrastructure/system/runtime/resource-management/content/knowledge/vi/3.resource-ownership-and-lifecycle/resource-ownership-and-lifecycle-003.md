# Chuyển giao ownership qua API và qua ranh giới bất đồng bộ

Một tài nguyên runtime có thể được truyền qua nhiều hàm, lớp và thread trong suốt quá trình xử lý. Điều đó không có nghĩa mọi nơi giữ tham chiếu đều có quyền giải phóng tài nguyên. Nếu không xác định rõ ai chịu trách nhiệm kết thúc vòng đời, ứng dụng dễ gặp hai lỗi đối nghịch: đóng tài nguyên quá sớm khiến nơi khác sử dụng một đối tượng đã hết hiệu lực, hoặc không đóng tài nguyên vì mỗi thành phần đều nghĩ thành phần khác sẽ làm việc đó.

Trong module **RUNTIME_RESOURCE_MANAGEMENT**, ownership là một phần của việc kiểm soát vòng đời CPU, heap và off-heap, thread, file, socket, connection pool và bộ đệm. Khi chuyển giao tài nguyên qua API hoặc ranh giới bất đồng bộ, hợp đồng cần trả lời được: ai đang sở hữu tài nguyên, thời điểm chuyển giao có hiệu lực, ai phải giải phóng khi thành công, thất bại, timeout hoặc hủy tác vụ.

## 1. Ownership là trách nhiệm quản lý vòng đời

Ownership (quyền sở hữu tài nguyên) là trách nhiệm quản lý việc sử dụng và kết thúc vòng đời của một tài nguyên. Chủ sở hữu phải biết tài nguyên còn hợp lệ trong khoảng nào, có thể chuyển cho ai và phải giải phóng nó vào thời điểm nào.

Cần phân biệt ba khái niệm:

- **Tham chiếu (reference):** một biến hoặc đối tượng có thể truy cập tài nguyên. Có tham chiếu không tự động có nghĩa là có quyền đóng hoặc giải phóng tài nguyên.
- **Sử dụng mượn (borrow):** một thành phần được phép sử dụng tài nguyên trong một khoảng thời gian đã thỏa thuận nhưng không nhận trách nhiệm kết thúc vòng đời.
- **Chuyển giao ownership (transfer):** một thành phần bàn giao trách nhiệm quản lý vòng đời cho thành phần khác. Sau thời điểm chuyển giao, bên cũ không được tiếp tục sử dụng hoặc giải phóng tài nguyên theo hợp đồng thông thường.

Ví dụ, một hàm nhận `InputStream` để đọc dữ liệu có thể chỉ mượn stream. Nếu hàm tự đóng stream trong khi caller vẫn cần đọc tiếp, API đã vi phạm hợp đồng. Ngược lại, một hàm nhận stream để xử lý trọn vẹn và cam kết đóng nó khi kết thúc có thể nhận ownership từ caller.

Một tài nguyên nên có một chủ sở hữu logic tại mỗi thời điểm. Có thể có nhiều nơi giữ tham chiếu để đọc hoặc thao tác, nhưng quyền đóng cần rõ ràng. Nếu tài nguyên được chia sẻ thật sự, cần một giao thức chia sẻ riêng như reference counting, lease hoặc một đối tượng quản lý trung tâm.

## 2. Mô hình ownership qua vòng đời

Một vòng đời phổ biến có thể mô tả như sau:

1. **Cấp phát:** một thành phần tạo file handle, socket, buffer, connection hoặc tài nguyên khác và trở thành chủ sở hữu ban đầu.
2. **Sử dụng cục bộ:** chủ sở hữu dùng tài nguyên hoặc cho thành phần khác mượn trong phạm vi hợp đồng.
3. **Chuyển giao:** chủ sở hữu chuyển trách nhiệm cho API, task, queue hoặc consumer.
4. **Sử dụng sau chuyển giao:** bên nhận tiếp tục xử lý và quản lý tài nguyên.
5. **Giải phóng:** chủ sở hữu cuối cùng đóng, trả về pool hoặc giảm reference count theo đúng giao thức.

Có thể hình dung các trạng thái cơ bản:

| Trạng thái | Chủ thể chịu trách nhiệm | Quyền sử dụng |
|---|---|---|
| Vừa cấp phát | Thành phần tạo tài nguyên | Được sử dụng |
| Đang cho mượn | Chủ sở hữu ban đầu | Bên mượn được dùng trong phạm vi đã thỏa thuận |
| Đang chuyển giao | Theo hợp đồng của API | Cần xác định rõ giao dịch đã được chấp nhận hay chưa |
| Đã chuyển giao | Bên nhận | Bên nhận được sử dụng và chịu trách nhiệm giải phóng |
| Đã đóng/thu hồi | Không còn chủ sở hữu sử dụng | Mọi thao tác sử dụng tiếp đều không hợp lệ |

Chuyển giao không nhất thiết tạo ra một bản sao. Với một stream, socket hoặc direct buffer, bên nhận thường tiếp tục làm việc trên cùng tài nguyên. Vì vậy, bên gửi phải ngừng sử dụng tài nguyên sau khi bàn giao thành công.

Một quy tắc hữu ích là: **mỗi tài nguyên phải có một đường đi rõ ràng từ lúc được tạo đến đúng một điểm kết thúc vòng đời**. Nếu có nhiều đường thoát như thành công, exception, timeout và cancellation, tất cả đều phải hội tụ vào cơ chế giải phóng phù hợp.

## 3. Thiết kế hợp đồng ownership cho API đồng bộ

API đồng bộ có thể quy định một trong ba hợp đồng chính.

### 3.1. API chỉ mượn tài nguyên

Bên gọi giữ ownership và chịu trách nhiệm đóng. API chỉ sử dụng tài nguyên trong thời gian lời gọi đang chạy, không lưu tham chiếu để dùng sau khi trả về.

Ví dụ:

```java
static long countBytes(InputStream input) throws IOException {
    // Hàm chỉ mượn input và không đóng nó.
    long total = 0;
    byte[] buffer = new byte[8192];

    int read;
    while ((read = input.read(buffer)) != -1) {
        total += read;
    }
    return total;
}

try (InputStream input = Files.newInputStream(path)) {
    long size = countBytes(input);
    // Caller vẫn có thể tiếp tục sử dụng input ở đây.
}
```

Hợp đồng của `countBytes` cần nói rõ hàm không đóng stream và không giữ stream sau khi trả về. Caller đóng stream bằng try-with-resources.

### 3.2. API nhận ownership

Bên gọi chuyển ownership cho API. API chịu trách nhiệm giải phóng tài nguyên kể cả khi xử lý thành công hay phát sinh exception.

```java
static long countBytesAndClose(InputStream input) throws IOException {
    try (InputStream owned = input) {
        long total = 0;
        byte[] buffer = new byte[8192];

        int read;
        while ((read = owned.read(buffer)) != -1) {
            total += read;
        }
        return total;
    }
}
```

Sau khi gọi `countBytesAndClose`, caller không được đọc hoặc đóng stream theo luồng sử dụng thông thường nữa. Tên hàm và tài liệu cần thể hiện rõ rằng hàm nhận ownership. Trong thực tế, nên ưu tiên API có hợp đồng dễ nhận biết thay vì để người dùng phải suy luận từ cách triển khai.

### 3.3. API tạo và trả tài nguyên

Khi API tự cấp phát rồi trả tài nguyên cho caller, ownership chuyển từ API sang caller tại thời điểm kết quả được trả thành công.

```java
static InputStream openReport(Path path) throws IOException {
    return Files.newInputStream(path);
}

try (InputStream report = openReport(path)) {
    consume(report);
}
```

Tài liệu cần nói caller phải đóng stream được trả về. Nếu API trả về một wrapper, cần nêu rõ đóng wrapper có đóng tài nguyên nền hay không. Ví dụ, đóng `BufferedInputStream` thường đóng stream nền mà nó bọc; người gọi cần biết wrapper đó sở hữu vòng đời của stream nền.

### 3.4. Bảng hợp đồng để tránh mơ hồ

| Dạng API | Ownership sau khi gọi thành công | Ai đóng hoặc giải phóng? | Có được giữ tham chiếu sau khi hàm trả về? |
|---|---|---|---|
| `read(input)` chỉ mượn | Caller vẫn sở hữu | Caller | Không, trừ khi hợp đồng nói rõ thời hạn mượn dài hơn |
| `consumeAndClose(input)` nhận ownership | API nhận | API | Có thể giữ trong lúc xử lý; phải giải phóng trước khi hoàn tất hợp đồng |
| `openResource()` trả tài nguyên mới | Caller nhận | Caller | Có, trong vòng đời caller quản lý |
| `submit(resource)` nhận ownership bất đồng bộ | Task/queue nhận sau khi được chấp nhận | Task hoặc thành phần dọn task bị loại bỏ | Có, trong phạm vi xử lý bất đồng bộ |

Không nên dùng chung một phương thức cho cả hai ý nghĩa “mượn” và “nhận ownership” mà không có quy ước tài liệu rõ ràng. Một API dễ hiểu cần xác định cả hành vi khi thành công lẫn khi thất bại.

## 4. Tổ chức giải phóng trong Java

Java không có hệ thống kiểu ownership tĩnh giống một số ngôn ngữ có borrow checker. Vì vậy, trách nhiệm thường được thể hiện qua interface, tên API, tài liệu và cấu trúc điều khiển.

### try-with-resources cho tài nguyên do scope sở hữu

Với tài nguyên triển khai `AutoCloseable`, try-with-resources giúp bảo đảm `close()` được gọi khi thoát scope, kể cả khi có exception.

```java
try (Socket socket = new Socket(host, port)) {
    InputStream input = socket.getInputStream();
    OutputStream output = socket.getOutputStream();
    handle(input, output);
}
```

Cần chú ý quan hệ sở hữu giữa wrapper và tài nguyên nền. Nếu đóng một wrapper sẽ đóng stream bên dưới, không nên để hai thành phần độc lập cùng nhận trách nhiệm đóng mà không có hợp đồng. Việc đóng lặp lại chỉ an toàn nếu loại tài nguyên và API cam kết điều đó; không nên mặc định mọi `close()` đều idempotent.

### Trả tài nguyên về pool

Với connection pool, giải phóng thường có nghĩa là trả connection về pool thay vì đóng socket vật lý. Chủ sở hữu của connection lease phải gọi `close()` đúng lúc để pool thu hồi quyền sử dụng và tái sử dụng connection.

```java
try (Connection connection = dataSource.getConnection()) {
    runQuery(connection);
} // Connection được trả về pool theo hợp đồng của JDBC pool.
```

Nếu connection bị giữ qua nhiều tầng API, cần nói rõ tầng nào chịu trách nhiệm đóng. Giữ connection trong lúc chờ một công việc bất đồng bộ không cần thiết có thể làm pool cạn dù CPU vẫn thấp.

### Dùng wrapper để thể hiện ownership

Có thể tạo kiểu bao bọc tài nguyên để tên và API thể hiện trách nhiệm:

```java
final class OwnedInput implements AutoCloseable {
    private final InputStream input;

    OwnedInput(InputStream input) {
        this.input = Objects.requireNonNull(input);
    }

    InputStream stream() {
        return input;
    }

    @Override
    public void close() throws IOException {
        input.close();
    }
}
```

Wrapper này không tự động ngăn người gọi giữ lại `InputStream` bên trong sau khi đóng. Nó chỉ làm hợp đồng ownership rõ hơn; tài liệu vẫn cần cấm sử dụng sau khi `OwnedInput` đã đóng. Trong thiết kế thực tế, có thể giới hạn API truy cập hoặc kiểm tra trạng thái đóng để phát hiện lỗi sớm.

## 5. Chuyển ownership qua ranh giới bất đồng bộ

Ranh giới bất đồng bộ xuất hiện khi một hàm gửi công việc sang executor, thread khác, hàng đợi nội bộ, message broker hoặc callback được gọi ở thời điểm sau. Khác biệt quan trọng là thời gian sống của tài nguyên có thể vượt quá scope của hàm gửi công việc.

Ví dụ, caller mở một file trong try-with-resources, đưa stream vào executor rồi thoát khỏi scope. Khi worker bắt đầu đọc, stream có thể đã bị đóng. Đây là lỗi use-after-close do vòng đời tài nguyên ngắn hơn vòng đời công việc.

```java
try (InputStream input = Files.newInputStream(path)) {
    executor.execute(() -> process(input));
}
// Scope kết thúc và input đóng; worker có thể vẫn chưa đọc xong.
```

Để chuyển giao đúng, cần xác định chính xác thời điểm bên nhận chấp nhận công việc. Một quy ước thường dùng là:

- Nếu thao tác gửi trả về thành công, task hoặc queue nhận ownership.
- Nếu thao tác gửi bị từ chối trước khi chấp nhận, caller vẫn giữ ownership và phải quyết định retry hoặc giải phóng.
- Sau khi đã nhận ownership, task phải giải phóng tài nguyên dù xử lý thành công hay thất bại.
- Nếu task bị hủy hoặc bị loại khỏi queue trước khi chạy, thành phần loại bỏ task phải giải phóng tài nguyên mà task đang giữ.

Quy tắc này cần được ghi thành hợp đồng API, vì không phải mọi thư viện hoặc queue đều có cùng ngữ nghĩa về việc chấp nhận, hủy và dọn task.

### 5.1. Chuyển ownership cho executor

Ví dụ dưới đây dùng `ExecutorService.submit` và mô tả hợp đồng: nếu `submit` trả về một `Future` thì task đã được chấp nhận và nhận ownership; nếu executor từ chối và ném `RejectedExecutionException`, caller vẫn sở hữu tài nguyên. Dùng `Callable` giúp exception trong lúc xử lý được lưu vào `Future` thay vì bị nhầm với lỗi từ chối submit.

Giả định này yêu cầu chính sách từ chối của executor phải báo lỗi khi không nhận task, chẳng hạn `AbortPolicy`. Một số chính sách như `DiscardPolicy`, `DiscardOldestPolicy` hoặc `CallerRunsPolicy` khi executor đã shutdown có thể bỏ task mà không ném exception. Khi dùng các chính sách đó, cần có cơ chế cleanup cho task bị bỏ; không thể suy ra task đã nhận ownership chỉ từ việc `submit` trả về.

```java
static Future<Void> submitOwned(
        ExecutorService executor,
        InputStream input) {
    Objects.requireNonNull(executor);
    Objects.requireNonNull(input);

    return executor.submit(() -> {
        try (InputStream owned = input) {
            process(owned);
            return null;
        }
    });
}
```

Caller cần xử lý trường hợp bị từ chối:

```java
InputStream input = Files.newInputStream(path);
try {
    Future<Void> result = submitOwned(executor, input);
    input = null; // Ownership đã chuyển; caller không dùng lại.
} finally {
    if (input != null) {
        input.close(); // Chỉ đóng nếu việc chuyển giao thất bại.
    }
}
```

Ví dụ minh họa nguyên tắc chuyển giao, nhưng trong code production nên đóng gói trạng thái ownership vào một kiểu rõ ràng thay vì dùng biến có thể gán `null`. Điểm cốt lõi là caller chỉ từ bỏ ownership sau khi thao tác gửi được chấp nhận. Worker đóng tài nguyên trong `finally` hoặc try-with-resources để bảo đảm cleanup khi xử lý lỗi.

### 5.2. Task bị hủy trước khi chạy

Đóng tài nguyên trong `finally` của hàm `run()` chỉ xử lý được task đã bắt đầu chạy. Nếu task đã nằm trong queue nhưng bị hủy, bị loại bỏ hoặc bị trả về từ `shutdownNow()`, hàm `run()` có thể không bao giờ được gọi. Khi đó, tài nguyên task đang giữ vẫn cần được giải phóng.

Một task sở hữu tài nguyên nên có hai đường kết thúc:

1. **Đã chạy:** worker dùng tài nguyên và đóng trong `finally`.
2. **Bị loại bỏ trước khi chạy:** thành phần quản lý queue gọi thao tác cleanup dành cho task chưa bắt đầu.

Nếu có thể xảy ra race giữa bắt đầu chạy và hủy, cần đồng bộ trạng thái để chỉ một bên giành quyền kết thúc vòng đời. Một mô hình trạng thái đơn giản là `QUEUED → RUNNING → DONE` hoặc `QUEUED → CANCELLED`. Chỉ chuyển từ `QUEUED` sang `RUNNING` mới cho phép worker dùng tài nguyên; chỉ chuyển từ `QUEUED` sang `CANCELLED` mới cho phép đường hủy giải phóng trước khi chạy. Nếu task đã ở `RUNNING`, đường hủy không được đóng tài nguyên đang được worker sử dụng trừ khi có giao thức hủy phối hợp riêng.

Với executor có `shutdownNow()`, các task được trả về trong danh sách chưa bắt đầu cần được xử lý theo hợp đồng cleanup của ứng dụng. Đừng giả định executor tự biết cách đóng file, buffer hoặc connection mà task đang giữ.

## 6. Ownership trong CompletableFuture và chuỗi callback

Với `CompletableFuture`, công việc có thể chạy sau khi phương thức gửi đã trả về. Tài nguyên cần còn hợp lệ đến khi stage cuối cùng sử dụng xong. Nếu nhiều stage cùng truy cập một tài nguyên, phải xác định stage nào sở hữu và stage nào chỉ mượn.

Một lỗi thường gặp là mở stream trong một scope ngắn rồi capture stream trong lambda. Scope đóng trước khi lambda chạy. Một lỗi khác là đóng tài nguyên ở một callback hoàn tất quá sớm trong khi một stage khác vẫn đang đọc.

Cần phân biệt:

- **Hoàn tất xử lý:** stage đã kết thúc việc sử dụng tài nguyên.
- **Hoàn tất Future:** Future đã chuyển sang trạng thái kết quả, lỗi hoặc bị hủy.
- **Hủy Future:** không nhất thiết đồng nghĩa với việc thread đang chạy bị dừng hoặc tài nguyên đang sử dụng được giải phóng ngay lập tức.

Đặc biệt, `CompletableFuture.cancel()` không phải cơ chế đóng tài nguyên tổng quát. Việc hủy một Future không bảo đảm supplier đang chạy bị interrupt; nếu công việc còn nằm trong hàng đợi và không chạy, callback xử lý trong supplier cũng có thể không được gọi. Do đó, cleanup phải được gắn với vòng đời task và trạng thái queue, không chỉ gắn với một callback `whenComplete` ở nơi gọi.

Một thiết kế tốt cần quy định:

1. Ai sở hữu tài nguyên trước khi submit stage?
2. Stage nào nhận ownership khi được executor chấp nhận?
3. Nếu executor từ chối, ai đóng hoặc giữ lại để retry?
4. Nếu stage thất bại, ai đóng?
5. Nếu Future bị hủy trước khi chạy, ai dọn task trong queue?
6. Nếu hủy khi đang chạy, worker dừng sử dụng và giải phóng theo cơ chế nào?

Với pipeline có nhiều stage, cách an toàn thường là chuyển một kết quả độc lập đã được materialize giữa các stage, hoặc dùng một đối tượng quản lý vòng đời chung có quy tắc rõ ràng. Không nên truyền một stream hoặc buffer có thời hạn ngắn qua nhiều callback nếu không kiểm soát được stage cuối cùng sử dụng nó.

## 7. Ownership qua queue và message broker

Queue và message broker kéo dài khoảng cách thời gian giữa producer và consumer. Ownership của dữ liệu và tài nguyên phải được định nghĩa riêng ở hai phía.

### Producer

Producer có thể giữ ownership của payload cho đến khi queue xác nhận đã nhận dữ liệu. Sau khi queue đã tạo bản sao hoặc lưu payload theo hợp đồng, producer có thể giải phóng buffer gốc. Nếu producer gửi một tham chiếu tới bộ nhớ dùng chung hoặc zero-copy buffer, chỉ có xác nhận gửi chưa chắc đã cho phép giải phóng ngay; cần tuân theo hợp đồng retain/release hoặc lease của thư viện truyền tải.

### Consumer

Khi consumer nhận message, consumer chịu trách nhiệm giải phóng các tài nguyên cục bộ được tạo ra để xử lý message, ví dụ buffer giải mã hoặc file tạm. Acknowledge message cho broker và giải phóng tài nguyên cục bộ là hai thao tác khác nhau:

- **Ack:** xác nhận trạng thái giao nhận để broker biết có thể hoàn tất hoặc xóa delivery theo chính sách.
- **Close/release:** giải phóng tài nguyên runtime mà consumer đang giữ.

Nếu consumer ack quá sớm rồi lỗi trước khi hoàn tất công việc, message có thể không được xử lý lại dù tài nguyên cục bộ đã đóng. Nếu consumer giữ message hoặc buffer quá lâu trước khi ack, số delivery đang xử lý và bộ nhớ có thể tăng. Thứ tự cần phù hợp với ngữ nghĩa giao nhận và tính idempotent của nghiệp vụ.

### Chuyển qua ranh giới process

Giữa hai process hoặc hai máy, thường không thể chuyển trực tiếp ownership của một object Java hay file descriptor như khi gọi hàm trong cùng process. Hệ thống chuyển một biểu diễn có thể truyền được, chẳng hạn byte đã serialize, object storage key, message ID hoặc thông tin về một tài nguyên dùng chung.

Nếu message chỉ chứa URI hoặc ID trỏ đến file/object bên ngoài, cần xác định ai sở hữu dữ liệu gốc, thời hạn lưu, quyền truy cập, lease và thời điểm xóa. Việc gửi thành công một tham chiếu không đồng nghĩa dữ liệu gốc đã được chuyển ownership.

## 8. Chia sẻ tài nguyên có kiểm soát: reference counting và lease

Không phải tài nguyên nào cũng có thể chuyển cho một chủ sở hữu duy nhất. Một số thư viện cho phép nhiều thành phần cùng giữ quyền sử dụng thông qua reference counting.

Với reference counting:

- Thành phần nhận thêm một quyền sử dụng phải tăng bộ đếm theo API, thường bằng thao tác như `retain()`.
- Mỗi quyền sử dụng phải được kết thúc đúng một lần bằng thao tác như `release()`.
- Khi bộ đếm về 0, vùng nhớ hoặc tài nguyên nền có thể được giải phóng.
- Không được sử dụng sau khi quyền tham chiếu của mình đã được release.

Ví dụ, Netty `ByteBuf` có thể dùng reference counting. Khi chuyển một buffer cho một task bất đồng bộ, cần theo đúng hợp đồng của pipeline để task có một reference hợp lệ và release khi hoàn tất. Không thể chỉ capture buffer vào lambda rồi giả định nó vẫn còn sống.

Reference counting làm rõ việc chia sẻ nhưng tăng độ phức tạp: release thiếu gây rò rỉ; release thừa gây lỗi truy cập sau giải phóng. Cần kiểm tra mọi nhánh thành công, exception, cancellation và từ chối gửi.

Lease là một cách khác để quản lý quyền sử dụng có thời hạn. Một thành phần được phép dùng connection, lock hoặc tài nguyên chia sẻ trong khoảng lease; hết hạn hoặc thu hồi lease thì quyền sử dụng kết thúc. Thành phần sử dụng phải dừng thao tác khi lease hết hiệu lực và không giả định quyền sở hữu là vĩnh viễn.

Chuyển ownership và chia sẻ bằng reference counting là hai hợp đồng khác nhau. Không nên dùng cả hai một cách lẫn lộn cho cùng tài nguyên nếu không định nghĩa rõ mỗi lần retain/release hoặc điểm chuyển giao.

## 9. Timeout, lỗi và cancellation phải có đường cleanup

Vòng đời bất đồng bộ có nhiều nhánh hơn một lời gọi đồng bộ. Bảng sau là điểm bắt đầu để thiết kế hợp đồng:

| Sự kiện | Ownership thường thuộc về ai? | Việc cần làm |
|---|---|---|
| Tạo tài nguyên thành công | Caller | Sử dụng hoặc chuẩn bị chuyển giao |
| API từ chối trước khi nhận | Caller | Retry, đóng hoặc trả về pool theo quyết định của caller |
| Queue/executor chấp nhận task | Task/queue | Bên nhận bảo đảm cleanup khi chạy hoặc bị loại bỏ |
| Xử lý thành công | Task/consumer | Đóng, release hoặc trả tài nguyên về pool |
| Xử lý phát sinh exception | Task/consumer | Cleanup trong đường finally và ghi nhận lỗi |
| Task bị hủy trước khi chạy | Thành phần loại bỏ task | Giải phóng tài nguyên task đang giữ |
| Timeout trong khi đang chạy | Worker đang dùng tài nguyên | Hủy có phối hợp, dừng sử dụng rồi cleanup |
| Shutdown khi còn task chờ | Thành phần quản lý shutdown | Dọn các task chưa bắt đầu và tài nguyên của chúng |

Timeout cần được đặt theo thời gian hữu ích của công việc và giới hạn tài nguyên. Một timeout ở caller không tự động dừng công việc phía sau. Nếu caller ngừng chờ nhưng worker vẫn chạy, worker vẫn phải giữ ownership cho đến khi hoàn tất hoặc dừng an toàn.

Tương tự, việc đóng một connection đang được worker sử dụng từ một thread khác có thể gây lỗi hoặc hành vi không mong muốn nếu API không hỗ trợ. Cần có cơ chế hủy hợp tác: đặt tín hiệu cancellation, ngừng nhận thêm dữ liệu, kết thúc vòng lặp I/O hoặc dùng API có thể đóng để đánh thức thao tác đang chờ. Sau khi worker không còn dùng tài nguyên, nó mới thực hiện cleanup theo hợp đồng.

Một số nguyên tắc triển khai:

- Mỗi đường thoát phải có chủ thể chịu trách nhiệm cleanup.
- Dùng `finally` hoặc try-with-resources cho tài nguyên mà task đã nhận ownership.
- Không đóng tài nguyên đang được worker khác mượn nếu không có giao thức đồng bộ.
- Phân biệt timeout của việc chờ kết quả với timeout của chính thao tác I/O.
- Đặt giới hạn thời gian giữ connection, socket và buffer để tài nguyên không bị giữ vô hạn.
- Ghi log hoặc metric khi task bị từ chối, bị loại bỏ, hết hạn hoặc cleanup thất bại.

## 10. Tác động đến ngân sách tài nguyên runtime

Ownership không rõ ràng làm thay đổi trực tiếp mức sử dụng tài nguyên.

**Rò rỉ do thiếu cleanup:** nếu task bị loại khỏi queue nhưng buffer không được release, bộ nhớ off-heap có thể tăng dù số task đang chạy đã giảm. Nếu connection không được trả về pool, số connection khả dụng giảm và request mới phải chờ.

**Đóng quá sớm:** nếu caller đóng stream ngay sau khi enqueue, worker gặp lỗi đọc. Retry có thể tạo thêm tải, giữ thread và làm latency tăng.

**Giữ tài nguyên quá lâu:** nếu task chờ trong queue nhưng đã giữ connection hoặc file handle, tài nguyên bị chiếm trong thời gian không tạo ra tiến triển xử lý. Một queue sâu có thể biến thành một pool cạn.

**Chuyển giao không có giới hạn:** nếu hệ thống nhận vô hạn task và mỗi task giữ buffer hoặc payload, memory tăng theo queue depth. Backpressure và giới hạn queue giúp kiểm soát số tài nguyên được giữ đồng thời.

Có thể theo dõi các chỉ số sau:

| Nhóm | Metric hoặc dấu hiệu | Điều cần phát hiện |
|---|---|---|
| Queue/task | Queue depth, tuổi task, số task bị từ chối hoặc hủy | Công việc giữ tài nguyên quá lâu hoặc backlog tăng |
| Heap/off-heap | Heap live after GC, direct memory, buffer đang được giữ | Cleanup thiếu hoặc thời gian giữ buffer quá dài |
| Connection pool | Active, idle, pending, thời gian giữ connection | Connection chưa trả về hoặc bị giữ qua tác vụ chờ |
| File/socket | Số handle mở, số socket, thời gian sống | Thiếu close hoặc task bị bỏ quên |
| Thread | Số thread, trạng thái blocked/waiting, task đang chạy | Thread bị giữ trong lúc chờ tài nguyên hoặc dependency |
| Cleanup | Số lần close/release, lỗi cleanup, số tài nguyên đang mở | Nhánh kết thúc vòng đời chưa được xử lý |

Nên gắn metric với loại task hoặc thành phần sở hữu để tìm ra nơi giữ tài nguyên. Một con số tổng của toàn JVM có thể không cho biết queue hoặc consumer nào đang làm tăng thời gian giữ.

## 11. Tình huống thực tế và cách xử lý

### Tình huống A: API trả về nhưng worker vẫn đọc stream

Caller mở file trong try-with-resources, submit lambda rồi kết thúc scope. Worker đọc sau đó và nhận lỗi stream đã đóng.

**Nguyên nhân:** caller vẫn đóng tài nguyên dù task cần dùng nó sau khi hàm trả về.

**Cách sửa:** chuyển ownership cho task khi executor chấp nhận; caller chỉ đóng nếu submit bị từ chối. Task đóng trong finally. Nếu executor có thể loại bỏ task trước khi chạy, cần thêm đường cleanup cho task bị loại bỏ.

### Tình huống B: Connection pool cạn dù throughput không cao

Một API lấy connection, tạo task bất đồng bộ rồi trả response. Task chờ trong queue vài phút trước khi chạy; connection đã bị giữ trong toàn bộ thời gian chờ.

**Nguyên nhân:** ownership của connection bị chuyển quá sớm hoặc tài nguyên được giữ trong thời gian không cần thiết.

**Cách sửa:** chỉ lấy connection khi worker thực sự bắt đầu xử lý, hoặc giới hạn rõ thời gian giữ connection. Không truyền một connection đang mượn từ request thread sang worker nếu hợp đồng và pool không cho phép.

### Tình huống C: Direct memory tăng sau khi hủy nhiều task

Các task giữ pooled buffer. Khi hủy Future, supplier không chạy nên finally trong supplier không được thực thi.

**Nguyên nhân:** cleanup chỉ gắn với đường chạy thành công của task; cancellation trước khi chạy không đi qua đường đó.

**Cách sửa:** quản lý trạng thái task trong queue và release buffer khi task bị loại bỏ trước khi chạy. Nếu task đã chạy, worker chịu trách nhiệm release khi ngừng sử dụng.

### Tình huống D: Buffer bị release hai lần

Producer release buffer sau khi enqueue, consumer cũng release sau khi xử lý. Queue thực tế chỉ chuyển tham chiếu mà không tăng reference count hoặc tạo bản sao.

**Nguyên nhân:** hai thành phần cùng nghĩ mình có quyền kết thúc cùng một ownership.

**Cách sửa:** xác định queue có copy payload, nhận ownership hay chỉ mượn tham chiếu. Với buffer đếm tham chiếu, tăng reference đúng lúc chuyển cho consumer và release đúng một lần cho mỗi reference.

### Tình huống E: Consumer ack message nhưng dữ liệu tạm vẫn tăng

Consumer ack sớm rồi tiếp tục xử lý buffer hoặc file tạm. Broker đã hoàn tất delivery, nhưng tài nguyên runtime của consumer vẫn đang mở.

**Nguyên nhân:** nhầm lẫn acknowledgement với giải phóng tài nguyên.

**Cách sửa:** quản lý riêng trạng thái delivery và vòng đời tài nguyên cục bộ. Chỉ ack theo ngữ nghĩa xử lý của hệ thống, đồng thời bảo đảm file, buffer và connection có đường cleanup độc lập.

## 12. Kiểm thử hợp đồng ownership

Không chỉ kiểm thử kết quả nghiệp vụ. Cần xác minh tài nguyên được đóng đúng lúc và đúng một lần trên các đường đi quan trọng.

Một bộ kiểm thử nên bao gồm:

1. **Thành công đồng bộ:** API nhận ownership và giải phóng sau khi xử lý xong.
2. **Exception:** giả lập lỗi giữa quá trình xử lý và xác minh cleanup vẫn xảy ra.
3. **Mượn tài nguyên:** API không đóng tài nguyên của caller khi chỉ được mượn.
4. **Submit bị từ chối:** caller vẫn có quyền sử dụng hoặc giải phóng tài nguyên theo hợp đồng.
5. **Task chạy thành công:** worker giải phóng sau khi hoàn tất.
6. **Task bị hủy khi còn trong queue:** tài nguyên được cleanup dù `run()` chưa được gọi.
7. **Shutdown:** task bị trả về hoặc loại bỏ được dọn đúng cách.
8. **Cancellation khi đang chạy:** worker dừng sử dụng an toàn rồi giải phóng.
9. **Reference counting:** số lần retain và release cân bằng trên mọi nhánh.
10. **Tải kéo dài:** số connection, file, socket và buffer đang mở không tăng vô hạn.

Có thể dùng fake resource đếm số lần `close()` hoặc `release()` để phát hiện đóng thiếu và đóng lặp. Với pool, quan sát số resource active/idle trước và sau bài kiểm thử. Với task queue, đo số task đang chờ, số task bị loại bỏ và số tài nguyên gắn với các task đó.

## 13. Quy trình thiết kế ownership cho một API bất đồng bộ

Khi thêm một API nhận tài nguyên và chuyển việc xử lý sang nơi khác, hãy làm theo trình tự:

1. **Liệt kê tài nguyên:** stream, buffer, connection, socket, file handle, thread hoặc lease nào được giữ trong task?
2. **Xác định chủ sở hữu ban đầu:** thành phần nào cấp phát hoặc nhận tài nguyên?
3. **Chọn hợp đồng:** API mượn, nhận ownership hay tạo và trả tài nguyên?
4. **Định nghĩa thời điểm chuyển giao:** task được nhận khi enqueue thành công, khi broker xác nhận hay khi consumer bắt đầu?
5. **Định nghĩa thất bại trước chuyển giao:** caller giữ tài nguyên, retry hay giải phóng?
6. **Định nghĩa cleanup sau chuyển giao:** thành công, exception, timeout, cancellation, queue removal và shutdown đều có chủ thể chịu trách nhiệm.
7. **Kiểm tra thời hạn sống:** tài nguyên có còn hợp lệ trong toàn bộ thời gian worker cần dùng không?
8. **Đặt giới hạn:** queue, pool, concurrency và thời gian giữ có giới hạn để ngân sách runtime không tăng vô hạn.
9. **Đo và kiểm thử:** theo dõi tài nguyên đang mở, thời gian giữ và các nhánh cleanup.

Trước khi phát hành API, hãy viết được một câu rõ ràng cho cả hai phía: “Sau khi lời gọi được chấp nhận, bên nào sở hữu tài nguyên?” và “Nếu lời gọi không được chấp nhận hoặc task không bao giờ chạy, bên nào giải phóng?”. Nếu không thể trả lời hai câu này, hợp đồng ownership vẫn chưa hoàn chỉnh.

Chuyển giao ownership đúng giúp các thành phần phối hợp mà không đóng tài nguyên quá sớm hoặc giữ tài nguyên vô thời hạn. Khi ranh giới API, queue và callback đều xác định rõ chủ sở hữu, ứng dụng có thể quản lý nhất quán vòng đời file, socket, connection, heap/off-heap buffer và các tài nguyên runtime khác, kể cả khi công việc kết thúc bằng lỗi hoặc bị hủy.

