# Giới hạn của future một kết quả đối với luồng nhiều bản ghi

## 1. Một future biểu diễn một lần hoàn tất

CompletableFuture rất hữu ích khi một tác vụ bất đồng bộ tạo ra một kết quả: tải một hồ sơ, tính một báo cáo, xác nhận một giao dịch hoặc gọi một service. Khi future hoàn tất, caller nhận một giá trị hoặc một lỗi. Các stage như thenApply, thenCompose và thenCombine cho phép nối dependency giữa những kết quả đó.

Nhưng nhiều pipeline dataflow không xử lý một kết quả đơn lẻ. Chúng xử lý hàng nghìn hoặc hàng triệu bản ghi, liên tục nhận event, phân vùng dữ liệu, giữ state và phát output theo tốc độ mà downstream có thể tiếp nhận. Khi dùng CompletableFuture cho bài toán nhiều bản ghi, cần hiểu rõ ranh giới của abstraction này.

**Một CompletableFuture<T> đại diện cho một completion duy nhất với kết quả T hoặc exception.** T có thể là một record, một List gồm nhiều record, một trang dữ liệu hoặc một summary. Dù T là List<Record>, future vẫn chỉ hoàn tất một lần với cả danh sách. Nó không phát từng record dần dần theo demand của consumer.

Ví dụ:

```java
CompletableFuture<List<Order>> ordersFuture =
    CompletableFuture.supplyAsync(repository::loadAllOrders);
```

Caller chỉ nhận List khi loadAllOrders trả về. Nếu cần xử lý từng order ngay khi đọc được, giữ toàn bộ kết quả trong List có thể làm tăng memory và latency.

Bài này thuộc chương **CompletableFuture** của module **DATAFLOW_PROGRAMMING**. Ta sẽ phân tích sự khác nhau giữa một future và một luồng nhiều bản ghi, cách fan-out/fan-in bằng nhiều future, giới hạn của allOf, áp lực bộ nhớ và concurrency, thứ tự kết quả, lỗi từng bản ghi, cancellation và backpressure. Sau đó, ta sẽ chọn cách xử lý phù hợp: future cho một tác vụ, batch có giới hạn cho nhóm hữu hạn, hoặc Reactive Streams/Dataflow runtime cho luồng liên tục và phân tán.

Sau bài học, bạn có thể:

1. Giải thích vì sao CompletableFuture là abstraction cho một lần completion.
2. Phân biệt CompletableFuture<Record>, CompletableFuture<List<Record>> và Publisher<Record>.
3. Mô tả fan-out/fan-in và giới hạn của CompletableFuture.allOf.
4. Nhận diện rủi ro khi tạo một future cho mỗi record mà không giới hạn concurrency.
5. Thiết kế batch/window hữu hạn để giới hạn số tác vụ đang chạy.
6. Giữ thứ tự đầu vào khi các future hoàn tất không theo thứ tự.
7. Xử lý partial failure và kết quả lỗi theo từng record.
8. Hiểu giới hạn của cancellation, timeout và retry trong một nhóm future.
9. Chọn giữa CompletableFuture, Flow/Reactive Streams và dataflow engine theo semantics của workload.

## 2. Future chứa một giá trị, không phải một chuỗi sự kiện

Một future có thể chứa nhiều cấu trúc dữ liệu, nhưng chỉ có một điểm hoàn tất.

| Kiểu | Ý nghĩa |
|---|---|
| CompletableFuture<Order> | Một kết quả Order |
| CompletableFuture<List<Order>> | Một kết quả là cả List<Order> |
| CompletableFuture<Map<String, Long>> | Một kết quả là Map tổng hợp |
| CompletableFuture<Void> | Một completion không mang giá trị hữu ích |
| Flow.Publisher<Order> | Có thể phát nhiều Order theo protocol subscription/demand |

### 2.1. Một List lớn vẫn là một kết quả lớn

```java
CompletableFuture<List<Event>> eventsFuture =
    CompletableFuture.supplyAsync(() -> readAllEvents());

List<Event> events = eventsFuture.join();
```

Nếu có 10 triệu event, caller chỉ nhận kết quả khi readAllEvents tạo xong List. Future không tự chia List thành các phần tử phát dần. Bộ nhớ phải giữ dữ liệu theo cách mà readAllEvents và caller yêu cầu.

### 2.2. thenApply biến đổi cả kết quả, không lặp cho từng phần tử

```java
CompletableFuture<List<Event>> eventsFuture = loadEventsAsync();

CompletableFuture<Integer> countFuture =
    eventsFuture.thenApply(List::size);
```

Đây là phép biến đổi từ một List sang một Integer. Nó không tạo một stage được gọi lặp lại cho từng Event. Nếu muốn xử lý mỗi event, function phải duyệt List hoặc gọi một API khác cung cấp semantics nhiều phần tử.

### 2.3. Một future có thể đại diện cho cả workflow

Một workflow có nhiều bước vẫn có thể được biểu diễn bằng một CompletableFuture cuối cùng. Ví dụ tải order, tải customer, tính tổng và lưu receipt. Điều đó phù hợp vì workflow có một kết quả cuối cùng. Nếu workflow cần phát liên tục từng order đã xử lý, mô hình một kết quả cuối cùng sẽ không đáp ứng yêu cầu incremental delivery.

## 3. Fan-out và fan-in: một future cho mỗi tác vụ

Một cách thường gặp để xử lý nhiều bản ghi là tạo một future cho mỗi record, sau đó gom các future lại.

- **Fan-out:** chia một nhóm input thành nhiều tác vụ độc lập.
- **Fan-in:** đợi hoặc kết hợp kết quả của các tác vụ đó.

Ví dụ, mỗi order cần gọi một service tính điểm:

```java
List<CompletableFuture<Score>> futures = orders.stream()
    .map(order -> CompletableFuture.supplyAsync(
        () -> scoringService.score(order)
    ))
    .toList();

CompletableFuture<Void> all =
    CompletableFuture.allOf(
        futures.toArray(CompletableFuture[]::new)
    );

CompletableFuture<List<Score>> scoresFuture =
    all.thenApply(ignored ->
        futures.stream()
            .map(CompletableFuture::join)
            .toList()
    );
```

Sau khi tất cả future hoàn tất bình thường, thenApply đọc kết quả từng future và tạo List. Đây là mẫu fan-out/fan-in cho một nhóm hữu hạn.

### 3.1. Fan-out không tự giới hạn concurrency

Đoạn code trên tạo một future cho mọi order ngay lập tức. Nếu có một triệu order, ứng dụng có thể tạo một triệu future và enqueue một lượng công việc rất lớn.

Điều đó có thể gây:
- Tăng heap do future, lambda, task và dữ liệu được capture.
- Queue executor tăng không kiểm soát.
- Quá nhiều request đồng thời đến database/API.
- Connection pool cạn.
- Timeout dây chuyền và retry storm.
- Khó dừng hoặc hủy một phần công việc.

Số future đang tồn tại không đồng nghĩa số task đang chạy. Executor có thể chỉ chạy một số task nhưng giữ phần còn lại trong queue. Vì vậy, cần kiểm soát cả concurrency đang chạy và công việc đang chờ.

### 3.2. Fan-in chờ một tập hợp đã biết

Fan-in bằng allOf phù hợp khi số future hữu hạn và đã biết tại thời điểm tạo nhóm. Nó không phải một cơ chế đăng ký subscriber để nhận event mới liên tục.

Nếu source vô hạn, không thể tạo xong danh sách tất cả future rồi gọi allOf. Nếu cố gom một stream vô hạn thành List, thao tác gom sẽ không bao giờ hoàn tất.

## 4. CompletableFuture.allOf làm gì và không làm gì?

CompletableFuture.allOf(...) nhận nhiều CompletableFuture và trả về một CompletableFuture<Void>. Future tổng hợp hoàn tất khi tất cả future đầu vào hoàn tất; nếu có future hoàn tất bất thường, future tổng hợp cũng hoàn tất bất thường.

### 4.1. allOf không trả về List kết quả

```java
CompletableFuture<Void> all =
    CompletableFuture.allOf(first, second, third);
```

Kết quả của allOf là Void. Nó chỉ đại diện cho trạng thái hoàn tất của nhóm. Muốn lấy giá trị, phải giữ các future ban đầu rồi đọc kết quả sau khi all hoàn tất.

### 4.2. allOf không giới hạn số tác vụ

allOf không điều khiển số task được submit, không giới hạn số request in-flight và không tạo queue có capacity. Nếu đã tạo quá nhiều future trước khi gọi allOf, việc gom chúng lại không giải quyết được overload.

### 4.3. allOf không phải cơ chế phát kết quả từng phần

Nếu một future hoàn tất sớm, caller vẫn chờ future tổng hợp cho đến khi mọi future trong nhóm hoàn tất. Nếu cần xử lý mỗi kết quả ngay khi nó sẵn sàng, cần một cơ chế completion-order như CompletionService, callback riêng hoặc một stream API.

### 4.4. allOf không tự hủy các future còn lại

Nếu future tổng hợp bị cancel, các future thành phần không tự động bị hủy theo một chính sách fan-out. CompletableFuture cancellation chủ yếu hoàn tất future đó bất thường; nó không bảo đảm underlying HTTP request, database query hoặc tác vụ đã chạy dừng lại.

Nếu cần hủy nhóm, ứng dụng phải giữ reference đến từng task và gọi cancellation API thích hợp cho từng dependency. Ngay cả vậy, việc dừng I/O thực sự phụ thuộc client và executor.

### 4.5. anyOf không có nghĩa là lấy kết quả thành công đầu tiên

CompletableFuture.anyOf(...) trả về một CompletableFuture<Object> hoàn tất khi một future đầu vào hoàn tất đầu tiên, dù kết quả đó là thành công hay exception. Nó không đợi future thành công đầu tiên và cũng không tự hủy các future còn lại.

Nếu yêu cầu nghiệp vụ là lấy response thành công đầu tiên trong khi bỏ qua lỗi từ các replica khác, cần tự xây logic phân loại success/failure, đếm số nhánh đã hoàn tất và quyết định khi nào không còn khả năng có kết quả thành công. Không nên dùng anyOf rồi mặc định kết quả đầu tiên luôn hợp lệ.

## 5. Fan-in theo thứ tự đầu vào và theo thứ tự hoàn tất

Khi chạy nhiều future song song, chúng có thể hoàn tất theo thứ tự khác thứ tự input.

Ví dụ input là A, B, C nhưng thời gian xử lý là:
- B hoàn tất trước.
- C hoàn tất thứ hai.
- A hoàn tất cuối.

Có hai semantics khác nhau:

- **Input order:** kết quả giữ A, B, C.
- **Completion order:** xử lý kết quả theo B, C, A ngay khi từng task hoàn tất.

### 5.1. Giữ input order bằng danh sách future

Nếu tạo List future theo thứ tự input rồi gọi join theo chính danh sách đó sau allOf, danh sách kết quả giữ input order. Việc join sau allOf không block lâu vì các future đã hoàn tất.

```java
CompletableFuture<List<Result>> orderedResults =
    CompletableFuture.allOf(
        futures.toArray(CompletableFuture[]::new)
    ).thenApply(ignored ->
        futures.stream()
            .map(CompletableFuture::join)
            .toList()
    );
```

Đổi lại, phần tử hoàn tất sớm có thể phải chờ phần tử chậm nhất trước khi cả nhóm được trả về.

### 5.2. Xử lý theo completion order

Nếu mỗi kết quả cần được ghi hoặc xử lý ngay khi hoàn tất, không nên đợi toàn bộ nhóm. Có thể dùng ExecutorCompletionService cho nhóm tác vụ đồng bộ hoặc dùng Publisher/Subscriber cho luồng bất đồng bộ liên tục.

Completion order có thể giảm thời gian chờ ở consumer, nhưng kết quả có thể không theo thứ tự input. Nếu downstream yêu cầu thứ tự, cần sequence number và buffer reorder có giới hạn.

### 5.3. Reorder buffer cũng cần giới hạn

Nếu phần tử đầu tiên xử lý rất chậm nhưng hàng nghìn phần tử sau đã xong, giữ chúng để chờ phần tử đầu tiên có thể làm bộ đệm tăng. Giữ order luôn có thể tạo head-of-line blocking; cần cân nhắc timeout, partitioned ordering hoặc cho phép xử lý unordered nếu nghiệp vụ cho phép.

## 6. Giới hạn bộ nhớ và số future đang chờ

Một future thường giữ tham chiếu đến:
- Completion state và kết quả/exception.
- Continuation đã đăng ký.
- Lambda và dữ liệu mà lambda capture.
- Các future phụ thuộc hoặc node liên kết trong completion graph.

Một future không nhất thiết lớn, nhưng hàng triệu future cùng lúc có thể tạo áp lực heap đáng kể. Ngoài future còn có task queue, request context, response body và kết quả đã hoàn tất nhưng chưa được tiêu thụ.

### 6.1. Bộ nhớ không chỉ là số record

Một ước lượng khái niệm:

\[
Memory_{inflight}
\approx
N_{tasks}\times
(Memory_{future}+Memory_{task}+Memory_{capturedData})
\]

Cộng thêm response buffer, connection state, queue, kết quả và object overhead. Dữ liệu capture có thể lớn hơn chính future.

### 6.2. Kết quả hoàn tất nhưng chưa được tiêu thụ

Nếu producer tạo future nhanh hơn consumer xử lý kết quả, completed future vẫn có thể giữ result trong heap. Đây là backlog ở phía kết quả.

Cần đo:
- Số future đang chạy.
- Số future đang chờ executor.
- Số future đã hoàn tất nhưng chưa consume.
- Kích thước payload in-flight.
- Queue age và thời gian từ completion đến consumption.

### 6.3. Giới hạn số task không đồng nghĩa giới hạn toàn bộ memory

Giới hạn worker threads giúp giới hạn số task chạy đồng thời, nhưng nếu submit một triệu task vào executor có queue không giới hạn thì backlog vẫn có thể tăng. Cần giới hạn cả số task đang chờ hoặc chỉ tạo một cửa sổ future nhỏ tại mỗi thời điểm.

## 7. Backpressure: điều CompletableFuture không cung cấp sẵn

Backpressure là cơ chế để consumer báo cho producer biết khả năng tiếp nhận hiện tại. Producer giảm tốc hoặc chỉ phát thêm dữ liệu khi có demand/capacity.

CompletableFuture không có protocol request(n) cho một chuỗi phần tử. Nó biểu diễn completion của từng tác vụ. Khi tạo một triệu future, API không tự yêu cầu producer chậm lại vì downstream đang bận.

### 7.1. Queue executor không tự trở thành backpressure đúng nghĩa

Executor có queue hữu hạn có thể từ chối task khi đầy. Đây là một cơ chế admission control. Ứng dụng phải quyết định:
- Block producer để chờ capacity.
- Chạy task trên caller thread.
- Reject và trả lỗi.
- Retry submit sau một khoảng thời gian.
- Ghi vào durable queue.
- Giảm tốc source.

Nếu chỉ để RejectedExecutionException lan ra mà không có policy, pipeline có thể mất một phần công việc đã định submit.

### 7.2. Semaphore và giới hạn in-flight

Semaphore có thể giới hạn số tác vụ đang chiếm một tài nguyên. Nhưng nếu acquire semaphore bên trong một worker task và phải chờ, các thread trong executor có thể bị giữ chỉ để đợi permit. Cần đặt giới hạn ở nơi admission phù hợp hoặc dùng executor có queue/capacity được thiết kế rõ.

### 7.3. Bounded window

Một cách dễ hiểu là chỉ tạo tối đa N future tại một thời điểm, đợi/consume nhóm đó, rồi mới lấy nhóm kế tiếp. Cách này giới hạn số future và task đang chờ trong ứng dụng.

N là một giới hạn concurrency/window, không phải tốc độ phát record theo demand chi tiết. Nếu cần điều tiết liên tục giữa nhiều stage, Reactive Streams phù hợp hơn.

## 8. Batch hữu hạn để giới hạn fan-out

Nếu source là một tập hữu hạn hoặc được đọc theo trang, có thể chia input thành batch nhỏ. Mỗi batch chỉ tạo tối đa N future; sau khi batch hoàn tất, ứng dụng thu kết quả rồi mới xử lý batch tiếp theo.

```java
List<Result> results = new ArrayList<>();

for (int start = 0; start < inputs.size(); start += batchSize) {
    int end = Math.min(start + batchSize, inputs.size());
    List<CompletableFuture<Result>> batch = inputs.subList(start, end)
        .stream()
        .map(input -> CompletableFuture.supplyAsync(
            () -> process(input),
            executor
        ))
        .toList();

    CompletableFuture.allOf(
        batch.toArray(CompletableFuture[]::new)
    ).join();

    batch.stream()
        .map(CompletableFuture::join)
        .forEach(results::add);
}
```

### 8.1. Lợi ích

- Giới hạn số future được tạo trong một lượt.
- Giới hạn số task submit cùng lúc.
- Dễ đo latency và lỗi theo batch.
- Có điểm rõ để ghi progress hoặc commit output theo batch.
- Giữ input order nếu thu kết quả theo danh sách future ban đầu.

### 8.2. Đánh đổi

- Batch kế tiếp đợi batch hiện tại hoàn tất; một task chậm có thể làm cả batch chờ.
- Nếu batch size quá nhỏ, scheduling overhead tăng.
- Nếu batch size quá lớn, memory và số request in-flight tăng.
- Nếu gom tất cả kết quả vào results, output cuối vẫn chiếm O(N) memory.
- Nếu batch lỗi, cần quyết định retry cả batch hay xử lý từng record lỗi.

### 8.3. Không nhất thiết phải giữ toàn bộ output

Nếu kết quả được ghi vào sink theo batch, có thể ghi xong batch rồi giải phóng list kết quả và tiếp tục. Điều này giữ memory gần với kích thước batch thay vì tổng số record. Sink cần có idempotency hoặc transaction nếu batch có thể được retry.

## 9. Xử lý lỗi toàn nhóm và lỗi từng record

Khi dùng allOf, cần phân biệt:
- Lỗi một tác vụ làm future tổng hợp hoàn tất bất thường.
- Các tác vụ khác vẫn có thể đang chạy hoặc đã hoàn tất.
- Caller cần quyết định có giữ kết quả thành công hay bỏ cả batch.

### 9.1. Fail the whole batch

Nếu mọi record cần thành công cùng nhau, có thể để lỗi truyền ra khỏi allOf và không commit batch. Đây là cách đơn giản khi sink hỗ trợ transaction hoặc batch có thể retry an toàn.

Nhưng phải lưu ý các task khác có thể đã tạo side effect trước khi một task thất bại. CompletableFuture không rollback các side effect đó.

### 9.2. Partial success

Nếu từng record độc lập, có thể chuyển mỗi future thành một Outcome để lỗi của một record không làm mất kết quả của record khác.

```java
record Outcome<T>(T value, Throwable error) {
    boolean succeeded() {
        return error == null;
    }
}

CompletableFuture<Outcome<Result>> safeFuture =
    CompletableFuture.supplyAsync(() -> process(input), executor)
        .handle((value, error) ->
            new Outcome<>(value, unwrap(error))
        );
```

Sau khi mỗi future đã được chuyển thành Outcome, allOf có thể đợi nhóm outcome hoàn tất bình thường. Caller phân loại success và failure rồi quyết định commit, retry hoặc dead-letter.

### 9.3. Phân loại exception

Không nên biến mọi lỗi thành một giá trị mặc định. Phân biệt:
- Lỗi dữ liệu không hợp lệ: thường đưa vào reject/dead-letter.
- Lỗi tạm thời như timeout hoặc throttling: có thể retry có giới hạn.
- Lỗi xác thực/quyền: cần sửa cấu hình hoặc credential.
- Lỗi lập trình/invariant: thường phải fail và điều tra.
- Cancellation: phản ánh workflow bị dừng theo yêu cầu hoặc timeout.

Giữ nguyên cause và record identity để có thể điều tra.

## 10. allOf không phải fail-fast hoặc transaction

allOf là phép hội tụ completion của một nhóm future. Nó đợi toàn bộ future đầu vào hoàn tất rồi mới hoàn tất future tổng hợp; nếu một hoặc nhiều future lỗi, kết quả tổng hợp là exceptional. Nó không phải transaction coordinator hay cơ chế fail-fast.

- Nó không rollback side effect đã xảy ra.
- Nó không tự hủy các task còn lại khi một task lỗi.
- Nó không bảo đảm các tác vụ hoàn tất theo thứ tự input.
- Nó không commit nhiều sink một cách nguyên tử.
- Nó không tự retry một record lỗi.
- Nó không tạo checkpoint bền vững cho nhóm.

Nếu nghiệp vụ yêu cầu tất cả hoặc không có gì, cần transaction ở nơi có hỗ trợ, idempotency key, staging output rồi commit, hoặc protocol điều phối phù hợp.

Nếu nghiệp vụ cho phép partial success, hãy lưu trạng thái theo từng record và có cơ chế retry/reconciliation.

## 11. Cancellation và timeout trong nhóm future

Timeout có thể được áp dụng cho từng future hoặc cho future tổng hợp. Hai lựa chọn có semantics khác nhau.

### 11.1. Timeout từng record

```java
CompletableFuture<Response> response =
    callServiceAsync(record)
        .orTimeout(2, TimeUnit.SECONDS);
```

Một record vượt timeout sẽ hoàn tất bất thường. Các record khác có thể vẫn thành công.

### 11.2. Timeout toàn nhóm

```java
CompletableFuture<Void> all =
    CompletableFuture.allOf(
        futures.toArray(CompletableFuture[]::new)
    ).orTimeout(10, TimeUnit.SECONDS);
```

Timeout của all không tự bảo đảm các future thành phần dừng. Chúng có thể tiếp tục chạy và tạo side effect sau khi caller đã coi batch thất bại.

### 11.3. Thiết kế cancellation đúng

Cần quản lý task handle và cancellation API của dependency. Ví dụ HTTP client có thể hỗ trợ cancel request; database driver có thể có query cancellation; executor task có thể phản ứng với interrupt. Không phải API nào cũng dừng ngay khi future bị cancel.

Nếu retry sau timeout, cần idempotency để lần thực thi cũ và lần retry không cùng ghi side effect hai lần.

## 12. Thứ tự, partition và head-of-line blocking

Một nhóm future có thể được xử lý theo input order hoặc completion order. Nếu cần thứ tự theo key, có thể phân vùng theo key rồi giữ thứ tự trong từng partition.

### 12.1. Global ordering đắt

Nếu mọi record phải phát đúng input order, một record chậm có thể giữ tất cả kết quả phía sau trong reorder buffer. Đây là head-of-line blocking.

### 12.2. Partitioned ordering

Nếu nghiệp vụ chỉ cần giữ thứ tự theo account ID, có thể chia input thành partition theo account và xử lý song song giữa các account, tuần tự bên trong từng account. Cách này tăng concurrency nhưng cần quản lý key affinity và state.

### 12.3. Không tự suy ra thứ tự từ List future

List future giữ thứ tự reference trong List; nó không có nghĩa các tác vụ hoàn tất hoặc side effect theo thứ tự đó. Nếu sink cần thứ tự commit, phải điều phối commit riêng.

## 13. Xử lý nhiều bản ghi theo trang (pagination)

Khi nguồn là API/database có pagination, không nên tải toàn bộ dữ liệu rồi tạo một future cho từng record. Có thể tải một page, xử lý page bằng số future giới hạn, ghi kết quả, rồi tải page tiếp theo.

```java
CompletableFuture<Void> processPages(
        String cursor,
        Executor continuationExecutor) {
    return fetchPageAsync(cursor)
        .thenComposeAsync(page ->
            processPageAsync(page.items())
                .thenComposeAsync(ignored -> {
                    if (page.nextCursor() == null) {
                        return CompletableFuture.completedFuture(null);
                    }
                    return processPages(
                        page.nextCursor(),
                        continuationExecutor
                    );
                }, continuationExecutor),
            continuationExecutor
        );
}
```

Đây là sơ đồ điều phối tuần tự theo page: page sau chỉ được tải sau khi page hiện tại đã xử lý xong. thenComposeAsync đưa continuation sang executor chỉ định, tránh gọi chuỗi đệ quy đồng bộ quá sâu khi các future hoàn tất sẵn. Executor phải còn hoạt động trong toàn bộ quá trình. Bên trong processPageAsync, có thể dùng batch/fan-out có giới hạn.

Cần chú ý:
- Cursor phải ổn định và có semantics rõ khi dữ liệu nguồn thay đổi.
- Có checkpoint hoặc progress marker nếu job có thể bị restart.
- Không commit cursor trước khi output của page đã durable theo contract.
- Nếu page lỗi, retry page theo idempotency key hoặc version.
- Với nguồn liên tục, pagination có thể không thay thế được streaming subscription.

## 14. Ví dụ Java 17: fan-out có giới hạn và giữ lỗi từng record

Ví dụ sau xử lý input theo từng batch. Mỗi batch tạo tối đa batchSize future. Mỗi future được chuyển thành Outcome bằng handle, nên một record lỗi không làm mất các kết quả thành công khác trong batch.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.function.Function;

public class BoundedFutureBatchDemo {
    record Outcome<T>(T value, Throwable error) {
        boolean succeeded() {
            return error == null;
        }
    }

    static Throwable unwrap(Throwable error) {
        if (error instanceof java.util.concurrent.CompletionException
                && error.getCause() != null) {
            return error.getCause();
        }
        return error;
    }

    static <I, O> List<Outcome<O>> processInBatches(
            List<I> inputs,
            int batchSize,
            Function<I, O> operation,
            Executor executor) {

        if (batchSize <= 0) {
            throw new IllegalArgumentException("batchSize must be positive");
        }

        List<Outcome<O>> allOutcomes = new ArrayList<>();

        for (int start = 0; start < inputs.size(); start += batchSize) {
            int end = Math.min(start + batchSize, inputs.size());
            List<CompletableFuture<Outcome<O>>> batch = new ArrayList<>();

            for (I input : inputs.subList(start, end)) {
                CompletableFuture<Outcome<O>> future =
                    CompletableFuture.supplyAsync(
                        () -> operation.apply(input),
                        executor
                    ).handle((value, error) ->
                        new Outcome<>(value, unwrap(error))
                    );

                batch.add(future);
            }

            CompletableFuture.allOf(
                batch.toArray(CompletableFuture[]::new)
            ).join();

            for (CompletableFuture<Outcome<O>> future : batch) {
                allOutcomes.add(future.join());
            }
        }

        return allOutcomes;
    }

    public static void main(String[] args) {
        ExecutorService executor = Executors.newFixedThreadPool(4);

        try {
            List<Integer> inputs = List.of(
                10, 20, 0, 40, 50, 0, 70, 80, 90
            );

            List<Outcome<Integer>> outcomes = processInBatches(
                inputs,
                3,
                value -> 100 / value,
                executor
            );

            for (int index = 0; index < outcomes.size(); index++) {
                Outcome<Integer> outcome = outcomes.get(index);

                if (outcome.succeeded()) {
                    System.out.printf(
                        "input[%d]=%d result=%d%n",
                        index, inputs.get(index), outcome.value()
                    );
                } else {
                    System.out.printf(
                        "input[%d]=%d failed=%s%n",
                        index, inputs.get(index),
                        outcome.error().getClass().getSimpleName()
                    );
                }
            }
        } finally {
            executor.shutdown();
        }
    }
}
```

Lưu thành **BoundedFutureBatchDemo.java**, biên dịch bằng **javac BoundedFutureBatchDemo.java** và chạy **java BoundedFutureBatchDemo** với JDK 17 trở lên.

### 14.1. Vì sao ví dụ có giới hạn?

- batchSize giới hạn số future được tạo trong mỗi lượt.
- newFixedThreadPool(4) giới hạn số worker thực thi đồng thời ở mức bốn.
- Chỉ submit batch kế tiếp sau khi batch hiện tại đã được thu kết quả.
- Danh sách future của batch giữ thứ tự input; kết quả được thu theo cùng thứ tự.
- handle biến lỗi thành Outcome để các record khác vẫn có thể trả kết quả.

### 14.2. Những giới hạn vẫn còn

- Ví dụ giữ allOutcomes cho toàn bộ input, nên bộ nhớ kết quả vẫn tăng theo tổng số record. Production có thể ghi từng batch vào sink rồi giải phóng kết quả.
- newFixedThreadPool dùng queue nội bộ không giới hạn; ví dụ chỉ submit tối đa một batch tại một thời điểm nên lượng task chờ bị giới hạn bởi batch size. Nếu nhiều producer cùng submit vào executor này, cần giới hạn tổng admission.
- join đợi toàn batch, nên một record chậm làm các kết quả khác phải chờ trước khi batch kế tiếp bắt đầu.
- Ví dụ không lưu checkpoint hoặc progress bền vững.
- shutdown không phải cơ chế hủy request bên ngoài đã chạy; cancellation cần tích hợp với client tương ứng.

## 15. Bounded executor và admission control

Trong server, nhiều request có thể cùng submit tác vụ vào một executor. Chỉ dùng fixed thread pool vẫn chưa đủ nếu queue không giới hạn.

Có thể dùng ThreadPoolExecutor với bounded queue:

```java
ThreadPoolExecutor executor = new ThreadPoolExecutor(
    4,
    4,
    0L,
    TimeUnit.MILLISECONDS,
    new ArrayBlockingQueue<>(100),
    new ThreadPoolExecutor.CallerRunsPolicy()
);
```

Trong cấu hình này:
- Tối đa bốn worker thực thi task cùng lúc.
- Queue giữ tối đa 100 task đang chờ.
- Khi queue đầy, CallerRunsPolicy có thể chạy task trên thread submitter, làm chậm producer và tạo một dạng feedback pressure.

CallerRunsPolicy không phù hợp với mọi context. Nếu submitter là event-loop thread, chạy blocking task trên thread đó có thể gây vấn đề. Có thể chọn reject có kiểm soát, trả HTTP 429/503, retry sau hoặc ghi vào durable queue.

### 15.1. Bounded queue cần overflow policy

| Policy | Hành vi | Phù hợp khi |
|---|---|---|
| Caller runs | Thread submitter thực hiện task | Submitter có thể chịu tải và không phải event loop |
| Abort/reject | Ném RejectedExecutionException | Caller có thể trả lỗi hoặc retry |
| Discard | Bỏ task | Chỉ khi mất task được phép rõ ràng |
| Discard oldest | Bỏ task cũ trong queue | Chỉ cho workload có policy thay thế dữ liệu |
| Durable queue | Lưu công việc để xử lý sau | Cần không mất work và chấp nhận latency |

Không dùng discard cho giao dịch hoặc event bắt buộc phải xử lý. Overflow policy là một phần của contract dữ liệu.

## 16. Retry và idempotency khi xử lý nhiều record

Retry một future có thể tạo thêm tác vụ; retry cả batch có thể chạy lại cả record đã thành công. Cần biết đơn vị retry là request, record, partition hay batch.

### 16.1. Retry theo record

Mỗi record có ID ổn định. Khi một record lỗi tạm thời, retry riêng record đó với exponential backoff, jitter và giới hạn số lần thử.

### 16.2. Idempotency

Nếu lần thử đầu đã ghi side effect nhưng response timeout, retry có thể ghi trùng. Dùng idempotency key, upsert, unique constraint hoặc transaction phù hợp.

### 16.3. Retry budget và overload

Retry làm tăng tải đúng lúc dependency đang gặp sự cố. Cần giới hạn:
- Số lần retry.
- Tổng thời gian retry.
- Số request retry đồng thời.
- Tỷ lệ retry so với request mới.
- Circuit breaker hoặc load shedding.

Không tạo một future retry mới không giới hạn cho mọi lỗi. Điều đó có thể biến outage ngắn thành retry storm.

## 17. Khi nào nên dùng Flow hoặc Reactive Streams?

Java có java.util.concurrent.Flow từ Java 9, dựa trên mô hình Publisher–Subscriber với Subscription và demand. Subscriber có thể gọi request(n) để yêu cầu tối đa n phần tử tiếp theo. Publisher cần tôn trọng demand theo contract.

Khác biệt chính:

| Năng lực | CompletableFuture | Flow / Reactive Streams |
|---|---|---|
| Một kết quả hoàn tất | Có | Không phải mô hình chính |
| Nhiều phần tử theo thời gian | Phải tự xây dựng | Có |
| Demand request(n) | Không có sẵn | Có |
| Backpressure theo phần tử | Không có sẵn | Có |
| Kết thúc/error signal của stream | Một completion của future | onComplete/onError |
| Transform từng phần tử | Tự lặp hoặc tạo future | Operator trong stream library |
| Window/buffer | Tự xây dựng | Thường có operator trong thư viện |
| Checkpoint phân tán | Không tự có | Không tự có chỉ vì dùng Reactive Streams |

Flow cung cấp interface và protocol; JDK không cung cấp một bộ operator đầy đủ như một reactive library. Có thể dùng thư viện triển khai Reactive Streams/Flow để có map, filter, flatMap, buffer, retry và các operator khác.

### 17.1. Demand tạo điều tiết giữa producer và consumer

Nếu subscriber chỉ request 20 phần tử, publisher không được tùy ý phát vô hạn phần tử vượt demand. Khi consumer xử lý xong, nó có thể request thêm.

Điều này giúp giới hạn số phần tử in-flight qua một pipeline, miễn là mọi operator và adapter tôn trọng protocol.

### 17.2. Backpressure không giải quyết mọi vấn đề

Backpressure không tự làm source chậm được nếu source không hỗ trợ pause, cũng không tự lưu dữ liệu bền vững. Nếu nguồn là callback không thể điều tiết, cần buffer hữu hạn, drop policy, durable queue hoặc load shedding.

## 18. Khi nào cần dataflow engine phân tán?

Nếu workload cần xử lý liên tục trên nhiều worker/host, stateful window, event-time, watermark, checkpoint, replay và recovery, CompletableFuture không phải runtime điều phối đầy đủ.

Dataflow engine thường cung cấp:
- Graph operator và execution plan.
- Partitioning, shuffle và scheduling.
- State backend, keyed state và timer.
- Backpressure giữa stage.
- Checkpoint barrier và recovery.
- Source offset, replay và sink coordination.
- Metrics và vận hành worker.

Có thể dùng CompletableFuture bên trong một service hoặc operator để compose một vài thao tác async. Nhưng không nên dùng một future cho mỗi event rồi tự xây toàn bộ distributed runtime nếu workload đã cần các semantics nói trên.

## 19. Chọn abstraction theo workload

| Tình huống | Lựa chọn phù hợp | Lý do |
|---|---|---|
| Một request tải một hồ sơ | CompletableFuture<T> | Một kết quả |
| Một workflow có vài bước async | thenCompose/thenCombine | Dependency graph hữu hạn |
| Một nhóm 20 file tải song song | Fan-out + allOf | Tập hữu hạn, số lượng nhỏ |
| Vài nghìn record theo batch | Bounded batches | Giới hạn in-flight work |
| API nhận event liên tục | Flow/Reactive Streams | Demand và backpressure |
| Pipeline có window/event-time | Stream processing engine | State và time semantics |
| Job phân tán qua nhiều host | Dataflow engine | Partition, shuffle và recovery |
| Batch cần partial success | Outcome per record + retry policy | Giữ kết quả tốt và phân loại lỗi |
| Tất cả record phải commit cùng nhau | Transaction/staging protocol | allOf không phải transaction |

### 19.1. Câu hỏi quyết định

- Nguồn có hữu hạn không?
- Caller cần một kết quả tổng hợp hay từng record khi sẵn sàng?
- Số tác vụ tối đa có thể biết trước không?
- Concurrency và queue có giới hạn không?
- Producer có thể pause hoặc nhận demand không?
- Có cần giữ thứ tự toàn cục hay theo key?
- Lỗi một record có làm hỏng cả nhóm không?
- Có cần durable replay, checkpoint hoặc exactly-once không?

## 20. Quy trình thiết kế pipeline nhiều bản ghi với CompletableFuture

### Bước 1 — Xác định semantics output

Chọn một kết quả tổng hợp, kết quả theo record hay chuỗi output liên tục. Nếu cần phát dần, đừng thiết kế API chỉ trả một List lớn.

### Bước 2 — Đo kích thước input và payload

Ước lượng record count, bytes/record, response size và số object được capture trong lambda.

### Bước 3 — Chọn đơn vị concurrency

Xác định giới hạn theo worker, request, connection pool, rate limit và tài nguyên downstream. Không chỉ đặt số thread mà bỏ qua queue.

### Bước 4 — Chọn fan-in

Dùng allOf cho nhóm hữu hạn khi có thể đợi tất cả. Dùng completion-order khi muốn consume từng kết quả sớm. Dùng Outcome khi partial success là hợp đồng.

### Bước 5 — Giới hạn in-flight

Chia batch hoặc dùng bounded window. Không tạo future cho toàn bộ nguồn lớn trước khi có capacity.

### Bước 6 — Xác định ordering

Giữ input order nếu nghiệp vụ cần; nếu không, có thể xử lý theo completion order hoặc partitioned order.

### Bước 7 — Thiết kế failure policy

Quy định timeout, retry, dead-letter, cancellation và idempotency theo record/batch.

### Bước 8 — Chọn commit boundary

Ghi kết quả theo batch hoặc record. Chỉ tiến source cursor/checkpoint sau khi output tương ứng đã durable theo contract.

### Bước 9 — Quan sát backlog

Theo dõi active tasks, executor queue, completed-but-unconsumed results, queue age, rejection, retry và downstream latency.

### Bước 10 — Chuyển abstraction khi semantics vượt giới hạn

Nếu cần demand, event stream liên tục, window, checkpoint hoặc distributed recovery, chuyển sang Flow/Reactive Streams hoặc dataflow runtime phù hợp.

## 21. Các lỗi thiết kế thường gặp

**Tạo một future cho mọi record cùng lúc.** Heap, executor queue và downstream có thể bị quá tải.

**Cho rằng allOf trả về danh sách kết quả.** allOf trả CompletableFuture<Void>; phải giữ và đọc future thành phần.

**Cho rằng allOf xử lý từng kết quả ngay khi xong.** Caller thường đợi cả nhóm; completion-order cần cơ chế khác.

**Dùng fixed thread pool nhưng bỏ quên queue.** Executors.newFixedThreadPool dùng queue không giới hạn; số worker hữu hạn không có nghĩa backlog hữu hạn.

**Coi timeout của future tổng hợp là cancellation toàn nhóm.** Các tác vụ con có thể vẫn chạy.

**Coi allOf là transaction.** Side effect đã ghi không được rollback tự động.

**Retry cả batch sau lỗi một record.** Có thể chạy lại side effect của record đã thành công.

**Giữ tất cả kết quả trong List.** Dù concurrency bị giới hạn, output tổng thể vẫn có thể làm đầy heap.

**Giữ global order không cần thiết.** Một record chậm có thể chặn toàn bộ kết quả phía sau.

**Dùng semaphore sai vị trí.** Worker có thể bị giữ chỉ để đợi permit.

**Không có overflow policy.** Queue đầy khiến task bị reject hoặc mất mà caller không có quy trình xử lý.

**Dùng CompletableFuture như một event bus.** Future không cung cấp subscription, demand hay nhiều lần onNext.

**Tự xây checkpoint bằng cách giữ List future.** Danh sách future trong memory không phải recovery point bền vững.

**Không kiểm tra side effect sau cancellation/timeout.** Tác vụ cũ có thể hoàn tất sau khi caller đã retry.

## 22. Checklist trước khi chọn CompletableFuture cho nhiều bản ghi

1. **Completion model:** cần một kết quả hay nhiều record phát dần?
2. **Input size:** số record và tổng payload có giới hạn không?
3. **Materialization:** có đang tải toàn bộ List vào memory không?
4. **Fan-out:** số future tối đa được tạo cùng lúc là bao nhiêu?
5. **Executor:** worker count và queue capacity có giới hạn không?
6. **Admission:** queue đầy thì block, reject, caller-run hay durable enqueue?
7. **Fan-in:** allOf có phù hợp với semantics đợi toàn nhóm?
8. **Consumption:** có cần xử lý kết quả theo completion order không?
9. **Ordering:** cần global order, per-key order hay không cần order?
10. **Partial failure:** một record lỗi có làm fail cả batch?
11. **Retry:** retry theo record hay batch; có budget và backoff?
12. **Idempotency:** side effect có an toàn khi chạy lại?
13. **Cancellation:** task, HTTP request hoặc DB query có thực sự dừng?
14. **Timeout:** timeout đặt ở từng record hay toàn workflow?
15. **Memory:** future, task queue, payload và kết quả chờ consume chiếm bao nhiêu?
16. **Backpressure:** producer có thể nhận demand hoặc pause không?
17. **Recovery:** source cursor, output commit và checkpoint được lưu ở đâu?
18. **Scale:** có cần partition, window, watermark hoặc chạy nhiều host?
19. **Observability:** có metric active/queued/completed/rejected/retried và queue age?
20. **Abstraction:** CompletableFuture, Flow/Reactive Streams hay dataflow engine đáp ứng đúng semantics?

CompletableFuture mô hình hóa một lần hoàn tất, dù giá trị cuối cùng là một record hay một cấu trúc chứa nhiều record. Nó rất phù hợp để nối các tác vụ bất đồng bộ có kết quả hữu hạn. Khi fan-out cho nhiều bản ghi, allOf chỉ hội tụ trạng thái hoàn tất; nó không giới hạn concurrency, phát kết quả từng phần, cung cấp backpressure hay tạo transaction/recovery. Với tập hữu hạn, batch hoặc bounded window giúp kiểm soát số future và tài nguyên. Với luồng liên tục cần demand, thứ tự, state và phục hồi, hãy chọn Reactive Streams hoặc dataflow runtime có các semantics tương ứng.
