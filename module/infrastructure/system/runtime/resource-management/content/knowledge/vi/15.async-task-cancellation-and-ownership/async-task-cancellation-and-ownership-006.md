# Chuyển giao và thu hồi tài nguyên qua callback

Trong xử lý bất đồng bộ, một phương thức có thể trả về trước khi công việc thật sự hoàn tất. File, socket, database connection hoặc buffer mà công việc đang sử dụng vẫn phải còn hợp lệ cho đến khi callback cuối cùng kết thúc. Nếu caller đóng tài nguyên ngay khi phương thức trả về, callback có thể đọc một stream đã đóng hoặc ghi vào channel không còn hiệu lực. Nếu không ai nhận ownership và chịu trách nhiệm thu hồi, tài nguyên có thể bị rò rỉ.

Vì vậy, mỗi ranh giới bất đồng bộ cần có một hợp đồng rõ ràng: ai sở hữu tài nguyên, callback được mượn hay nhận quyền sở hữu, khi nào quyền đó kết thúc và ai đóng tài nguyên khi thành công, thất bại, timeout hoặc cancellation. Trong module **RUNTIME_RESOURCE_MANAGEMENT**, đây là một phần của quản lý vòng đời file, socket, connection pool, buffer, heap và tiến triển của task.

## 1. Ownership là gì?

Ownership là trách nhiệm quản lý vòng đời của một tài nguyên. Owner quyết định khi nào tài nguyên được tạo, ai được sử dụng, khi nào không còn cần thiết và ai phải thu hồi nó.

Một reference tới resource không tự động có nghĩa người giữ reference sở hữu resource. Nhiều thành phần có thể cùng nhìn thấy một object, nhưng chỉ một thành phần có quyền đóng nó.

Cần phân biệt ba vai trò:

- **Owner:** chịu trách nhiệm cuối cùng về việc release/close.
- **Borrower:** được phép sử dụng trong một khoảng thời gian đã thỏa thuận, nhưng không được tự ý đóng resource thuộc owner khác.
- **Recipient sau transfer:** nhận ownership và tiếp tục chịu trách nhiệm cleanup theo hợp đồng mới.

Ví dụ, một service mở file rồi truyền InputStream cho callback. Nếu callback chỉ được mượn stream trong lúc thực thi, service vẫn là owner và phải đợi callback hoàn tất rồi mới đóng. Nếu API chuyển quyền sở hữu stream cho callback, callback phải đóng stream và service không được đóng lần nữa.

Hợp đồng ownership cần được ghi rõ trong tên API, tài liệu và kiểu dữ liệu nếu có thể. Những tên như borrow, withResource, transferTo hoặc takeOwnership giúp người gọi nhận ra trách nhiệm của mình.

## 2. Vì sao callback làm vòng đời tài nguyên khó hơn?

Với code đồng bộ, phạm vi try-with-resources thường bao trùm toàn bộ thao tác:

~~~java
try (InputStream input = Files.newInputStream(path)) {
    return parse(input);
}
~~~

Khi parse trả về, stream được đóng. Vòng đời sử dụng nằm trong cùng call stack.

Với code bất đồng bộ, callback có thể được gọi sau khi phương thức khởi tạo đã trả về:

~~~java
InputStream input = Files.newInputStream(path);

startAsyncRead(input, result -> {
    parse(result);
});

input.close(); // Có thể đóng quá sớm.
~~~

Lệnh close() có thể chạy trước callback. Việc startAsyncRead trả về chỉ cho biết công việc đã được khởi tạo hoặc đăng ký; nó không chứng minh resource không còn được sử dụng.

Nguyên tắc quan trọng: **phạm vi lexical của caller không còn đại diện cho thời gian sử dụng resource sau khi ownership được chuyển qua callback**. Cần gắn cleanup với tín hiệu hoàn tất thật sự của thao tác bất đồng bộ.

## 3. Chọn rõ một trong các hợp đồng ownership

Có một số mô hình phổ biến:

| Mô hình | Ai sở hữu resource? | Ai cleanup? | Callback được làm gì? |
|---|---|---|---|
| Borrow trong callback | Thành phần gọi API | Thành phần gọi API sau khi callback hoàn tất | Dùng tạm, không đóng |
| Transfer ownership | Callback/recipient sau transfer | Recipient | Dùng và đóng khi xong |
| Shared ownership có reference count | Nhóm owner theo hợp đồng | Thành phần release reference cuối cùng | Giữ/release reference theo API |
| Resource do framework quản lý | Framework | Framework | Tuân thủ thời hạn và quy tắc framework |

Không nên để hợp đồng ở trạng thái mơ hồ như "callback nhận stream và tự xử lý nếu cần". Hai phía có thể cùng đóng hoặc đều nghĩ phía kia sẽ đóng.

Nếu API không thể biểu đạt ownership bằng type system, hãy ghi rõ trong Javadoc hoặc tài liệu: resource được borrow hay transfer, callback có thể giữ reference sau khi trả về hay không, và cleanup diễn ra ở terminal event nào.

## 4. Borrow resource trong callback đồng bộ

Với callback được gọi đồng bộ và API bảo đảm callback hoàn tất trước khi trả về, owner có thể đóng resource sau callback:

~~~java
static <T> T withInput(
        Path path,
        Function<InputStream, T> action) throws IOException {

    try (InputStream input = Files.newInputStream(path)) {
        return action.apply(input);
    }
}
~~~

Hợp đồng của withInput phải quy định action chỉ được sử dụng stream trong thời gian gọi. Callback không được lưu stream để dùng sau khi trả về hoặc khởi chạy tác vụ bất đồng bộ còn sử dụng stream đó.

Nếu callback tạo một tác vụ bất đồng bộ và trả về ngay, try-with-resources vẫn đóng stream ngay khi callback trả về. Trong trường hợp đó, API cần trả về một completion stage đại diện cho toàn bộ thời gian sử dụng resource hoặc chuyển ownership rõ ràng.

## 5. Transfer ownership cho callback

Khi callback nhận ownership, bên chuyển giao không còn được sử dụng hoặc đóng resource. Recipient chịu trách nhiệm cleanup trên mọi đường kết thúc.

Ví dụ API nhận một stream và chuyển quyền sở hữu cho consumer:

~~~java
void processOwnedStream(InputStream input) {
    executor.execute(() -> {
        try (input) {
            parseAndStore(input);
        } catch (IOException failure) {
            reportFailure(failure);
        }
    });
}
~~~

Hợp đồng trong ví dụ này là ownership chỉ chuyển khi execute trả về bình thường. Caller không được đóng stream sau khi lời gọi thành công. Nếu execute ném RejectedExecutionException, caller vẫn là owner và phải đóng stream. Executor cần dùng AbortPolicy hoặc một policy có hành vi rejection được xử lý tường minh. Không dùng DiscardPolicy im lặng cho API transfer ownership nếu không có hook cleanup cho task bị bỏ; execute có thể trả về bình thường dù task sẽ không chạy.

Một biến thể an toàn hơn là nhận một factory để task tạo resource bên trong phạm vi của nó:

~~~java
void processFile(Path path) {
    executor.execute(() -> {
        try (InputStream input = Files.newInputStream(path)) {
            parseAndStore(input);
        } catch (IOException failure) {
            reportFailure(failure);
        }
    });
}
~~~

Ở đây task tạo và sở hữu stream. Nếu executor từ chối task trước khi chạy, không có stream nào được mở. Nếu mở stream thất bại, exception được xử lý tại task. Đây thường là cách đơn giản khi resource có thể được mở tại worker.

## 6. Transfer phải có thời điểm hiệu lực xác định

Một API chuyển ownership nên xác định thời điểm chuyển quyền. Ví dụ:

- Khi phương thức được gọi.
- Khi task được enqueue thành công.
- Khi callback bắt đầu.
- Khi recipient gọi take() hoặc claim().
- Khi một stage cụ thể hoàn tất.

Nếu thời điểm chuyển giao không rõ, hai bên có thể cùng nghĩ mình là owner trong một khoảng thời gian hoặc không bên nào cleanup khi lỗi xảy ra.

Với task queue, cần tính cả trường hợp task chưa bao giờ chạy: queue bị hủy, executor shutdown, rejection hoặc task bị loại bỏ. Nếu resource đã được acquire trước khi enqueue, thành phần sở hữu task pending vẫn phải đóng resource khi task bị bỏ.

Một cách giảm rủi ro là chỉ acquire resource sau khi task bắt đầu. Nếu bắt buộc phải acquire trước enqueue, task cần có đường discard/cancel để trả resource.

## 7. Dùng CompletionStage để biểu diễn thời gian sử dụng resource

Một callback bất đồng bộ nên trả về một CompletionStage đại diện cho toàn bộ công việc sử dụng resource. Owner có thể gắn cleanup vào completion của stage đó.

Ví dụ, resource được mượn cho operation bất đồng bộ và owner đóng khi operation hoàn tất:

~~~java
static <R extends AutoCloseable, T> CompletionStage<T> useAsync(
        R resource,
        Function<R, ? extends CompletionStage<T>> operation) {

    final CompletionStage<T> work;
    try {
        work = Objects.requireNonNull(operation.apply(resource));
    } catch (RuntimeException | Error failure) {
        closePreservingFailure(resource, failure);
        throw failure;
    }

    return work.whenComplete(
            (value, failure) -> closePreservingFailure(resource, failure)
    );
}

static void closePreservingFailure(
        AutoCloseable resource,
        Throwable originalFailure) {

    try {
        resource.close();
    } catch (Exception closeFailure) {
        if (originalFailure != null) {
            originalFailure.addSuppressed(closeFailure);
        } else {
            throw new CompletionException(closeFailure);
        }
    }
}
~~~

Ví dụ lược bỏ import và phần tạo resource. useAsync giữ ownership trong suốt stage mà operation trả về. Khi stage hoàn tất bình thường hoặc exceptional, whenComplete chạy cleanup. Nếu gọi operation.apply ném lỗi đồng bộ, resource cũng được đóng trước khi lỗi được ném lại.

Hàm closePreservingFailure giữ exception của operation làm lỗi chính và gắn lỗi close bằng addSuppressed. Nếu operation thành công nhưng close thất bại, stage kết quả sẽ hoàn tất exceptional với lỗi close.

Hợp đồng quan trọng: stage trả về từ operation phải chỉ hoàn tất sau khi mọi callback còn sử dụng resource đã dừng. Nếu operation trả về stage hoàn tất quá sớm rồi tiếp tục dùng resource ở một tác vụ detached khác, cleanup vẫn có thể xảy ra quá sớm.

## 8. thenApply, thenCompose và whenComplete có vai trò khác nhau

Các callback trong CompletionStage có mục đích khác nhau:

- thenApply: biến đổi giá trị kết quả đồng bộ trong stage tiếp theo.
- thenCompose: nối một stage mới được tạo từ kết quả trước đó, giúp biểu diễn chuỗi bất đồng bộ.
- whenComplete: quan sát kết quả hoặc lỗi và thường dùng cho cleanup/metrics mà không đổi giá trị kết quả khi action thành công.
- handle: xử lý cả kết quả và lỗi rồi tạo ra một giá trị kết quả mới.

Ví dụ nối các thao tác dùng chung resource:

~~~java
CompletionStage<Parsed> result =
        readHeaderAsync(channel)
                .thenCompose(header -> readBodyAsync(channel, header))
                .thenApply(this::parse);
~~~

Nếu channel được dùng trong cả ba stage, owner chỉ được đóng sau stage cuối cùng. Đóng channel sau readHeaderAsync sẽ làm stage đọc body thất bại. Có thể gắn whenComplete vào stage cuối cùng để release channel.

Không nên gắn cleanup vào một stage trung gian nếu các stage sau vẫn cần resource. Hãy xác định stage nào đại diện cho toàn bộ lifetime.

## 9. Callback có thể chạy trên thread nào?

Không nên giả định callback luôn chạy trên thread gọi API hoặc trên một executor cụ thể. Tùy trạng thái stage và phương thức đăng ký, callback có thể chạy ngay trên thread hoàn tất stage hoặc thread đăng ký khi stage đã hoàn tất.

Các phương thức có hậu tố Async thường cho phép chỉ định executor:

~~~java
stage.thenApplyAsync(this::transform, cpuExecutor);
~~~

Cleanup callback cần được thiết kế phù hợp với thread thực thi:

- Không giả định thread-local context luôn tồn tại.
- Không giữ lock của caller khi đăng ký callback nếu callback có thể chạy inline.
- Không thực hiện công việc blocking nặng trên completion thread nhạy latency.
- Không chuyển cleanup sang executor có thể đã shutdown mà không có fallback, nếu việc đó làm resource không được release.

Đóng file descriptor hoặc release lease thường là thao tác ngắn, nhưng close network/native resource có thể có hành vi blocking tùy API. Đọc hợp đồng resource cụ thể và chọn executor cleanup nếu cần.

## 10. Callback thành công, thất bại và ném exception

Mỗi callback sử dụng resource phải có đường cleanup cho cả thành công và thất bại. Nếu callback ném exception trước khi đăng ký stage tiếp theo, resource vẫn phải được đóng hoặc transfer cho một owner khác.

Với CompletionStage, exceptional completion truyền qua chuỗi stage cho đến khi được xử lý. whenComplete thích hợp để cleanup bất kể thành công hay lỗi; handle thích hợp khi muốn chuyển lỗi thành kết quả thay thế theo chính sách nghiệp vụ.

Không nuốt exception chỉ để cleanup:

~~~java
stage.whenComplete((value, failure) -> {
    try {
        resource.close();
    } catch (Exception closeFailure) {
        if (failure != null) {
            failure.addSuppressed(closeFailure);
        } else {
            throw new CompletionException(closeFailure);
        }
    }
});
~~~

Nếu callback cleanup tự ném lỗi, stage có thể hoàn tất exceptional. Cần giữ exception gốc và không để lỗi cleanup che mất lỗi chính. Nếu resource close không thể thất bại theo contract, vẫn cần ghi nhận các lỗi runtime bất ngờ.

## 11. Cancellation không đồng nghĩa resource đã ngừng được sử dụng

Cancellation thường là một yêu cầu dừng, không phải bằng chứng rằng task đã kết thúc. Với Future.cancel(true), thread đang chạy được yêu cầu interrupt; task phải hợp tác bằng cách kiểm tra interrupt hoặc gọi API blocking có phản ứng với interrupt.

Ví dụ:

~~~java
void copy(InputStream input, OutputStream output) throws IOException {
    byte[] buffer = new byte[8192];

    while (!Thread.currentThread().isInterrupted()) {
        int count = input.read(buffer);
        if (count < 0) {
            return;
        }
        output.write(buffer, 0, count);
    }

    throw new CancellationException("Copy interrupted");
}
~~~

Ví dụ chỉ minh họa kiểm tra interrupt giữa các lần đọc. Nếu read() bị block và không phản ứng với interrupt, task có thể không dừng ngay. Cần dùng timeout hoặc cơ chế close/cancel riêng theo contract của stream/channel.

Không đóng resource ngay khi nhận cancellation request nếu task vẫn có thể đang dùng nó và close có thể gây race không an toàn. Owner cần biết operation đã thực sự kết thúc hoặc resource API quy định việc close là cơ chế hủy an toàn. Khi đó cleanup phải đồng bộ với terminal state.

## 12. Timeout không tự động dừng operation nền

Timeout của caller và thời điểm operation dừng là hai sự kiện khác nhau. Ví dụ orTimeout có thể làm một CompletableFuture hoàn tất exceptional sau thời hạn, nhưng không tự bảo đảm I/O hoặc task nền đã ngừng sử dụng resource.

Tương tự, CompletionStage không định nghĩa một giao thức cancel chung. Hủy một stage dẫn xuất không mặc nhiên hủy stage nguồn hoặc interrupt task đang chạy. Với CompletableFuture được tạo từ tác vụ executor, cancel cũng không phải bằng chứng chắc chắn rằng code nền đã dừng. Cần giữ tín hiệu hoàn tất của operation thực sự đang dùng resource và nối cleanup vào tín hiệu đó; timeout-facing stage chỉ nên báo kết quả timeout cho caller.

Nếu caller timeout rồi đóng resource trong khi operation vẫn chạy, có thể tạo race: operation đang đọc/ghi đúng lúc resource bị đóng. Nếu không đóng resource, task có thể tiếp tục chạy và giữ file/socket/connection sau khi caller đã bỏ cuộc.

Một chính sách timeout đầy đủ cần xác định:

1. Deadline được truyền tới operation.
2. Cơ chế hủy được gửi tới underlying task hoặc I/O.
3. Cách unblock operation đang chờ.
4. Tín hiệu xác nhận operation đã dừng.
5. Thời điểm release resource.
6. Cách xử lý nếu operation không dừng trong thời gian cho phép.

Ưu tiên timeout ở API I/O thực tế (connect/read/write/statement timeout) và truyền cancellation tới task. Không xem việc hoàn tất một future timeout như xác nhận tài nguyên đã an toàn để đóng.

## 13. Bảo đảm release đúng một lần khi có nhiều terminal signal

Một operation có thể nhận nhiều tín hiệu gần nhau: callback hoàn tất, cancellation, timeout hoặc shutdown. Nếu mỗi đường đều gọi close độc lập, resource có thể bị đóng nhiều lần hoặc trả lease hai lần.

Một guard đơn giản có thể bảo vệ thao tác cleanup idempotent:

~~~java
final class OnceClose implements AutoCloseable {
    private final AutoCloseable resource;
    private final AtomicBoolean closed = new AtomicBoolean();

    OnceClose(AutoCloseable resource) {
        this.resource = resource;
    }

    @Override
    public void close() throws Exception {
        if (closed.compareAndSet(false, true)) {
            resource.close();
        }
    }
}
~~~

OnceClose bảo đảm chỉ một caller thử thực hiện thao tác close. Cờ được đặt trước khi gọi close, nên nếu close ném exception thì guard không tự thử lại ở lần gọi sau. Cần xác định chính sách cho close failure riêng. Guard cũng không tự làm cho việc đóng resource an toàn trong khi thread khác vẫn đang sử dụng. Đồng bộ lifetime vẫn phải bảo đảm release chỉ xảy ra sau khi mọi borrower hoàn tất hoặc API resource hỗ trợ close concurrent.

Với resource pool, release lease hai lần có thể khiến cùng một connection được giao cho hai borrower. Guard one-shot hoặc lease object có trạng thái giúp phát hiện lỗi, nhưng không thay thế ownership contract.

## 14. Dùng lease cho tài nguyên mượn từ pool

Khi resource đến từ pool, caller thường không sở hữu connection/socket gốc; caller sở hữu một lease đại diện cho quyền sử dụng trong một khoảng thời gian. Đóng lease thường có nghĩa trả resource về pool.

Một API tốt làm rõ điều này:

~~~java
try (ConnectionLease lease = pool.acquire(timeout)) {
    Connection connection = lease.connection();
    return executeQuery(connection);
}
~~~

Trong code đồng bộ, lease được trả khi scope kết thúc. Với callback bất đồng bộ, lease phải sống đến khi toàn bộ operation hoàn tất:

~~~java
ConnectionLease lease = pool.acquire(timeout);

CompletionStage<Result> query;
try {
    query = executeAsync(lease.connection());
} catch (RuntimeException | Error failure) {
    closePreservingFailure(lease, failure);
    throw failure;
}

return query.whenComplete(
        (value, failure) -> closePreservingFailure(lease, failure)
);
~~~

Ví dụ giả định executeAsync hoàn tất sau khi driver không còn dùng connection và ConnectionLease.close() trả connection về pool. Ví dụ dùng helper closePreservingFailure ở mục CompletionStage trước đó; helper giữ exception gốc và gắn lỗi close thành suppressed exception. Phải kiểm tra contract của driver/pool: một số API yêu cầu connection còn mở đến khi callback hoàn tất; một số API có callback terminal riêng. Không trả lease khi driver vẫn đang đọc/ghi.

Nếu executeAsync có thể trả về null hoặc có callback đăng ký thất bại, cần xử lý như lỗi đồng bộ và trả lease. Nếu lease close có thể ném exception, áp dụng quy tắc giữ lỗi chính và ghi nhận lỗi cleanup.

## 15. Tài nguyên tham chiếu đếm và buffer được chia sẻ

Một số thư viện dùng reference counting cho buffer hoặc message. Một thành phần nhận quyền giữ thêm reference phải gọi retain theo API; mỗi owner phải release đúng một lần.

Ví dụ phổ biến trong hệ sinh thái Netty là ByteBuf: reference count quyết định khi nào backing memory có thể được giải phóng. Khi callback giữ buffer sau khi callback hiện tại trả về, phải tuân thủ contract retain/release của thư viện. Chỉ giữ Java reference không nhất thiết tăng reference count của tài nguyên native.

Các quy tắc cần nhớ:

- Không release buffer đang được callback khác sử dụng.
- Không retain nếu không có đường release tương ứng.
- Mỗi lần retain phải có owner rõ ràng chịu trách nhiệm release.
- Không dùng buffer sau khi reference count đã về 0.
- Nếu API chỉ cho phép sử dụng buffer trong callback, hãy copy dữ liệu cần giữ thay vì giữ reference.

Với ByteBuffer heap, lifetime thường theo GC của object và backing array. Với direct buffer, native memory có vòng đời và cơ chế thu hồi riêng; giữ reference lâu có thể làm direct memory tăng. Không giả định mọi buffer đều có cùng contract.

## 16. Ownership trong stream callback

Với stream xử lý nhiều phần tử, callback có thể được gọi nhiều lần (onNext) rồi kết thúc bằng onComplete, onError hoặc cancellation. Cần xác định ownership ở hai cấp:

- **Stream/subscription:** ai đóng channel hoặc subscription khi toàn bộ stream kết thúc?
- **Mỗi item:** item được borrow trong callback hay có thể giữ lại sau khi callback trả về?

Nếu item là buffer có reference count, callback muốn lưu item để xử lý sau phải retain hoặc copy theo contract. Nếu item chỉ hợp lệ trong thời gian callback, không được đưa reference đó vào queue để worker khác dùng sau khi callback kết thúc.

Terminal callback cần cleanup đúng một lần. Nếu subscription bị cancel, cleanup phải giải phóng tài nguyên stream và mọi item đang được giữ. Với backpressure, không request thêm item khi consumer chưa có capacity xử lý; nếu không, queue nội bộ có thể giữ nhiều item và kéo dài lifetime của buffer.

## 17. Không giữ resource trong callback detached

Một lỗi thường gặp là callback nhận resource rồi tạo tác vụ mới nhưng không gắn lifetime của tác vụ mới vào stage gốc:

~~~java
stage.thenAccept(value -> {
    executor.execute(() -> use(resource, value));
});
~~~

Callback thenAccept kết thúc ngay sau khi enqueue task. Stage gốc có thể hoàn tất và owner đóng resource trong khi task mới vẫn đang dùng nó.

Nếu cần nối tác vụ, hãy trả về stage của tác vụ đó bằng thenCompose:

~~~java
CompletionStage<Void> result =
        stage.thenCompose(value ->
                CompletableFuture.runAsync(
                        () -> use(resource, value),
                        executor
                )
        );
~~~

Bây giờ stage kết quả đại diện cho task được enqueue. Owner có thể gắn cleanup vào result.whenComplete(...), miễn là task thực sự hoàn tất trước khi stage hoàn tất và cancellation semantics đã được xác định.

Nếu executor từ chối task, stage tạo bởi runAsync hoàn tất exceptional; cleanup gắn ở stage cuối vẫn có cơ hội chạy. Nếu API tự enqueue qua callback mà không trả stage hoặc terminal signal, owner không thể biết chính xác khi nào resource hết được sử dụng.

## 18. Không thực hiện cleanup nặng trong completion callback

Completion callback có thể chạy trên thread hoàn tất I/O hoặc worker đang xử lý chuỗi stage. Nếu cleanup thực hiện network call, chờ lock lâu hoặc flush dữ liệu lớn, callback có thể chặn tiến độ của các công việc khác.

Nên:

- Đóng/release nhanh nếu contract cho phép.
- Tách cleanup nặng sang executor riêng có giới hạn.
- Giữ fallback nếu executor cleanup đã shutdown hoặc từ chối task.
- Không để cleanup task bị bỏ mà không có cơ chế cuối cùng thu hồi resource.
- Đếm cleanup pending, cleanup failure và thời gian close.

Nếu cleanup phải được chạy bất kể executor đang shutdown, cần có chiến lược shutdown: ngừng nhận công việc mới, chờ cleanup đang pending và sau đó đóng tài nguyên cấp cao hơn. Một executor cleanup không được quản lý vòng đời có thể trở thành nguồn leak mới.

## 19. Quan sát ownership và cleanup trong runtime

Để phát hiện resource bị giữ quá lâu, nên ghi nhận:

- Resource type và pool/owner name.
- Thời điểm acquire hoặc mở.
- Task ID/correlation ID trong log hoặc trace.
- Thời điểm transfer/borrow bắt đầu.
- Thời điểm callback hoặc operation hoàn tất.
- Thời điểm close/release.
- Thời lượng lease và số lease đang active.
- Cancellation/timeout/rejection trước khi resource được sử dụng.
- Cleanup failure và số lần release bất thường.

Không dùng resource ID, request ID hoặc user ID làm metric label nếu cardinality có thể tăng không giới hạn. Chi tiết từng operation nên nằm trong log/trace; metric tổng hợp theo resource type, pool và outcome.

Với connection pool, theo dõi active/idle/pending, acquire wait và thời gian giữ connection. Với file/socket, theo dõi số handle mở và thời gian tồn tại. Với direct buffer, theo dõi direct memory và số buffer đang giữ. Ghép các số liệu này với task age, queue depth, cancellation và heap live set để tìm resource bị giữ bởi callback chậm.

## 20. Kiểm thử transfer, cancellation và cleanup

Cần kiểm thử các đường kết thúc khác nhau, không chỉ happy path:

1. Callback hoàn tất bình thường và resource được close/release một lần.
2. Callback ném exception đồng bộ trước khi trả stage.
3. Stage hoàn tất exceptional sau khi callback đã trả về.
4. Callback được gọi nhưng task tiếp theo bị executor từ chối.
5. Caller yêu cầu cancellation trong khi operation đang chạy.
6. Timeout xảy ra nhưng underlying I/O chưa dừng.
7. Shutdown xảy ra khi task đang chạy và khi task còn trong queue.
8. Callback bị gọi đồng thời với cancellation hoặc timeout.
9. Cleanup tự ném exception và exception gốc vẫn được giữ.
10. Resource lease không bị trả hai lần hoặc dùng sau khi release.

Dùng CountDownLatch, barrier hoặc future có thể điều khiển thứ tự sự kiện trong test. Tránh dùng Thread.sleep() để giả định race đã xảy ra. Có thể dùng fake resource đếm số lần close để xác minh exactly-once, và fake operation có thể trì hoãn completion để kiểm tra resource vẫn mở trong thời gian callback còn dùng.

Kiểm thử cả trường hợp task bị từ chối trước khi chạy. Nếu ownership đã chuyển trước enqueue, test phải xác minh resource được đóng khi rejection xảy ra. Nếu ownership chỉ chuyển sau khi enqueue thành công, test phải xác minh caller vẫn chịu trách nhiệm khi submit thất bại.

## 21. Quy trình thiết kế ownership qua callback

1. **Xác định resource:** file, socket, connection lease, buffer hay native handle.
2. **Chọn owner:** chỉ định một thành phần chịu trách nhiệm cuối cùng.
3. **Định nghĩa quyền callback:** borrow, transfer hoặc retain theo reference-count contract.
4. **Định nghĩa lifetime:** callback nào đánh dấu operation thật sự kết thúc?
5. **Nối toàn bộ async work:** dùng stage/callback terminal để bao trùm mọi tác vụ còn sử dụng resource.
6. **Xử lý failure path:** lỗi đồng bộ, exceptional completion, rejection và cleanup failure.
7. **Xử lý cancellation/timeout:** phân biệt yêu cầu dừng với xác nhận đã dừng.
8. **Bảo vệ release:** bảo đảm cleanup đúng một lần và không xảy ra khi borrower vẫn đang dùng.
9. **Quan sát:** đo thời gian giữ resource, active lease và cleanup failure.
10. **Kiểm thử race:** xác minh completion, cancellation, shutdown và rejection không làm leak hoặc double release.

## 22. Checklist review

- [ ] API nói rõ callback borrow hay nhận ownership.
- [ ] Có một owner chịu trách nhiệm cleanup cuối cùng.
- [ ] Không đóng resource khi async operation vẫn đang sử dụng.
- [ ] try-with-resources chỉ bao trùm công việc thực sự đồng bộ.
- [ ] CompletionStage đại diện cho toàn bộ lifetime của resource.
- [ ] thenCompose được dùng khi cần nối task bất đồng bộ; không detach task khỏi stage.
- [ ] Có cleanup cho callback throw, exceptional completion và rejection.
- [ ] Cancellation request không bị nhầm với operation đã dừng.
- [ ] Timeout không bị xem là bằng chứng underlying I/O đã kết thúc.
- [ ] Resource lease được trả đúng một lần.
- [ ] Reference-counted buffer tuân thủ retain/release contract.
- [ ] Cleanup failure không che mất exception gốc.
- [ ] Cleanup callback không block completion thread quá lâu.
- [ ] Có metric/log cho acquire, transfer, lifetime, release và failure.
- [ ] Đã kiểm thử completion, cancellation, timeout, shutdown và race.

Chuyển giao tài nguyên qua callback chỉ an toàn khi quyền sử dụng và trách nhiệm cleanup được chuyển cùng một hợp đồng rõ ràng. Hãy để completion signal đại diện cho thời điểm resource thực sự hết được sử dụng, xử lý riêng cancellation và timeout, rồi bảo đảm release đúng một lần. Cách làm này giữ file, socket, connection và buffer tồn tại đúng vòng đời, đồng thời tránh cả đóng quá sớm lẫn rò rỉ do không ai nhận ownership.

