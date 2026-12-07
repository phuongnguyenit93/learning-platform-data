# Kiểm tra thứ tự chỉ ở những nơi hợp đồng yêu cầu

## 1. Vì sao kiểm thử thứ tự dễ sai?

Trong **Dataflow Programming**, dữ liệu đi qua nhiều node và edge. Một số pipeline phải giữ thứ tự vì thứ tự là một phần của ý nghĩa nghiệp vụ; một số pipeline chỉ cần xử lý đủ dữ liệu và tạo kết quả tương đương, bất kể các task hoàn tất theo thứ tự nào.

Nếu test luôn giả định output phải xuất hiện đúng theo thứ tự input, test có thể thất bại khi runtime hợp lệ chạy song song, đổi partition hoặc hoàn tất tác vụ bất đồng bộ theo lịch khác. Ngược lại, nếu bỏ qua thứ tự ở nơi hợp đồng yêu cầu, test có thể bỏ lọt lỗi làm sai trạng thái hoặc kết quả.

Nguyên tắc cốt lõi:

**Chỉ khẳng định thứ tự mà hợp đồng của source, operator, edge hoặc sink đã cam kết. Với phần còn lại, kiểm tra nội dung, số lượng, quan hệ phụ thuộc hoặc các bất biến của kết quả.**

```mermaid
flowchart TB
    C["Ordering contract"] --> D{"Có bảo đảm thứ tự?"}
    D -->|"Có"| O["Assert đúng thứ tự đã cam kết"]
    D -->|"Không"| U["Assert tập kết quả / invariant"]
    D -->|"Chỉ một phần"| P["Assert partial order / per-key order"]
    O --> R["Test đúng semantics"]
    U --> R
    P --> R
```

Test không nên suy ra một guarantee chỉ vì một lần chạy quan sát được thứ tự ổn định. Thứ tự tình cờ có thể biến mất khi thay đổi thread count, partition count, batch size, executor hoặc phiên bản runtime.

## 2. Phân biệt các loại thứ tự

Từ "order" có nhiều nghĩa. Trước khi viết assertion, hãy xác định đang kiểm tra loại nào.

| Loại thứ tự | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| Source/encounter order | Thứ tự phần tử được nguồn cung cấp. | Phần tử trong List. |
| Emission order | Thứ tự operator phát output. | Một Publisher phát item A rồi B. |
| Completion order | Thứ tự các tác vụ bất đồng bộ hoàn tất. | Request B trả về trước request A. |
| Per-key order | Thứ tự event của cùng một key. | Các lệnh trên cùng account. |
| Partition order | Thứ tự trong một partition/shard. | Offset trong một Kafka partition. |
| Global order | Thứ tự duy nhất trên toàn bộ dữ liệu. | Sequence toàn hệ thống. |
| Event-time order | Thứ tự theo timestamp sự kiện. | Event 10:01 tới sau event 10:02. |
| Causal/partial order | Quan hệ trước-sau do dependency. | B chỉ chạy sau khi A hoàn tất. |

Các loại thứ tự này không tự động kéo theo nhau. Ví dụ, một source có encounter order không bảo đảm các request async downstream hoàn tất theo thứ tự đó. Một Reactive Streams subscription tuần tự hóa callback cũng không khôi phục thứ tự source đã bị thay đổi trước khi item tới Publisher.

## 3. Hợp đồng thứ tự nằm ở đâu?

Thứ tự có thể được quy định ở nhiều lớp:

1. **Source contract:** nguồn có encounter order, offset hoặc sequence nào?
2. **Operator contract:** map/filter có bảo toàn thứ tự? flatMap có giữ thứ tự hay không?
3. **Partition contract:** cùng key có được gửi tới cùng partition không?
4. **Scheduler contract:** task có dependency nào bắt buộc chạy trước?
5. **Transport contract:** channel có bảo toàn thứ tự gửi/nhận không?
6. **Sink contract:** output được ghi theo thứ tự nào và commit ra sao?
7. **Business contract:** kết quả có cần thứ tự theo thời gian, version hoặc sequence nghiệp vụ không?

Một test đúng phải gắn assertion với lớp đã đưa ra guarantee đó.

### 3.1. Không biến implementation detail thành contract

Ví dụ một test hiện luôn thấy map output theo input order. Nếu API hoặc runtime không cam kết điều đó, assertion thứ tự đang kiểm tra chi tiết implementation. Khi runtime tối ưu bằng parallel execution, test có thể fail dù kết quả hợp lệ.

### 3.2. Ghi rõ guarantee trong thiết kế

Thay vì nói "stream giữ thứ tự", hãy ghi cụ thể:

- Giữ encounter order của source.
- Giữ thứ tự event trong từng accountId.
- Không bảo đảm thứ tự giữa các account khác nhau.
- Chỉ bảo đảm output sau khi dependency hoàn tất.
- Không bảo đảm thứ tự completion của các remote request.

Mô tả rõ phạm vi giúp cả implementation lẫn test tránh diễn giải quá rộng.

## 4. Ordered và unordered trong Java Stream

Một Stream có thể có encounter order tùy nguồn và các intermediate operation.

- List stream có encounter order theo vị trí phần tử.
- HashSet không cung cấp một thứ tự iteration ổn định được bảo đảm.
- **unordered()** cho runtime biết downstream không cần giữ encounter order.
- **forEachOrdered()** yêu cầu action được thực hiện theo encounter order khi stream có order.
- **forEach()** trên parallel stream không bảo đảm action chạy theo encounter order.

### 4.1. Khi nào dùng forEachOrdered?

```java
List<Integer> values = List.of(1, 2, 3, 4, 5);

values.parallelStream()
        .map(value -> value * 10)
        .forEachOrdered(System.out::println);
```

Nếu stream có encounter order, forEachOrdered thực hiện action theo thứ tự đó. Tuy nhiên, việc giữ thứ tự có thể hạn chế một phần khả năng song song của terminal action. Chỉ dùng khi output order thực sự là yêu cầu.

### 4.2. Khi thứ tự không quan trọng

```java
long total = values.parallelStream()
        .unordered()
        .mapToLong(Integer::longValue)
        .sum();
```

Với phép tổng hợp phù hợp, thứ tự phần tử không ảnh hưởng ý nghĩa kết quả. Không cần ép runtime giữ order chỉ để test một dãy output trung gian.

### 4.3. Kiểm tra kết quả không thứ tự

Nếu hợp đồng chỉ yêu cầu đúng tập phần tử, hãy so sánh theo multiset hoặc đếm tần suất thay vì sort rồi so sánh một cách máy móc.

Ví dụ:

```java
assertEquals(
        Map.of("a", 2L, "b", 1L),
        actual.stream().collect(Collectors.groupingBy(
                Function.identity(),
                Collectors.counting()
        ))
);
```

Cách này xác minh cả nội dung lẫn số lần xuất hiện, nên không bỏ qua duplicate như khi chuyển thẳng sang Set.

## 5. Thứ tự trong CompletableFuture

CompletableFuture biểu diễn dependency completion, không mặc định bảo đảm thứ tự hoàn tất giữa các tác vụ độc lập.

### 5.1. Dependency chain có thứ tự nhân quả

```java
CompletableFuture<String> result =
        loadCustomerAsync()
                .thenCompose(customer -> loadOrdersAsync(customer.id()))
                .thenApply(this::summarize);
```

loadOrdersAsync chỉ được gọi sau khi loadCustomerAsync hoàn tất thành công và cung cấp Customer. summarize chỉ chạy sau khi danh sách đơn hàng sẵn sàng.

Đây là quan hệ causal order do dependency, không phải cam kết rằng callback chạy trên cùng một thread.

### 5.2. Hai tác vụ độc lập không có completion order cố định

```java
CompletableFuture<String> profile = loadProfileAsync();
CompletableFuture<String> recommendations = loadRecommendationsAsync();

CompletableFuture<String> combined =
        profile.thenCombine(
                recommendations,
                (p, r) -> p + " | " + r
        );
```

profile và recommendations có thể hoàn tất theo bất kỳ thứ tự nào. thenCombine chỉ yêu cầu cả hai hoàn tất trước khi tạo kết quả kết hợp.

Test không nên yêu cầu profile hoàn tất trước recommendations nếu không có dependency contract như vậy.

### 5.3. allOf không sắp xếp kết quả theo completion time

allOf đợi mọi future hoàn tất. Nó không cung cấp danh sách kết quả theo thứ tự hoàn tất. Nếu cần giữ thứ tự input, giữ list future ban đầu rồi đọc kết quả theo chính list đó sau khi allOf hoàn tất.

Nếu nghiệp vụ cần completion order, phải xây cơ chế thu thập completion event riêng và test đúng semantics đó.

## 6. Thứ tự trong Reactive Streams

Reactive Streams có quy tắc tuần tự hóa signal cho cùng một subscription. Điều đó có nghĩa Subscriber không nhận nhiều onNext đồng thời trên cùng subscription.

Nhưng cần phân biệt:

- Signal serialization: callback không chạy đồng thời trên cùng Subscriber.
- Emission order: thứ tự Publisher phát item.
- Source order: thứ tự ban đầu trước các operator.
- Business order: thứ tự mà nghiệp vụ cần giữ.

Một operator async có thể làm các công việc xử lý item song song rồi phát kết quả theo completion order nếu implementation có semantics như vậy. Protocol không tự yêu cầu mọi operator giữ source order.

### 6.1. Test signal serialization

Có thể dùng cờ atomic để phát hiện onNext bị gọi đồng thời:

```java
AtomicBoolean inOnNext = new AtomicBoolean();

void onNext(Item item) {
    if (!inOnNext.compareAndSet(false, true)) {
        throw new AssertionError("Concurrent onNext");
    }
    try {
        process(item);
    } finally {
        inOnNext.set(false);
    }
}
```

Đây là minh họa cho protocol contract. Test thực tế nên ghi nhận lỗi vào test harness thay vì ném exception ra một thread bất kỳ rồi hy vọng framework test bắt được.

### 6.2. Test demand và thứ tự độc lập

Một Subscriber có thể yêu cầu batch item và xác minh không nhận vượt demand. Nếu contract không cam kết thứ tự payload, assertion nên kiểm tra số lượng và nội dung theo multiset, không khẳng định sequence.

## 7. Thứ tự theo key và partition

Nhiều hệ thống không cần global order. Chúng chỉ cần giữ thứ tự của các event có cùng key.

Ví dụ:

```text
Input:
  account-A: deposit 100 (seq 1)
  account-B: deposit  50 (seq 1)
  account-A: withdraw 30 (seq 2)
  account-B: withdraw 10 (seq 2)

Required:
  account-A: seq 1 before seq 2
  account-B: seq 1 before seq 2

Not required:
  relative order between account-A and account-B
```

### 7.1. Vì sao per-key order quan trọng?

Với số dư tài khoản, lệnh rút tiền có thể phụ thuộc vào lệnh nạp trước đó. Nếu cùng account bị xử lý sai thứ tự, state có thể sai dù mỗi record riêng lẻ hợp lệ.

### 7.2. Không over-specify giữa các key

Nếu account-A và account-B độc lập, test không nên yêu cầu toàn bộ event account-A xuất hiện trước account-B. Điều đó hạn chế parallelism và kiểm tra một bảo đảm mà nghiệp vụ không cần.

### 7.3. Test per-key order

Nhóm output theo key, sau đó kiểm tra sequence trong từng nhóm:

```java
Map<String, List<Long>> sequencesByAccount =
        output.stream().collect(Collectors.groupingBy(
                Event::accountId,
                Collectors.mapping(Event::sequence, Collectors.toList())
        ));

assertEquals(List.of(1L, 2L), sequencesByAccount.get("account-A"));
assertEquals(List.of(1L, 2L), sequencesByAccount.get("account-B"));
```

Ví dụ này giả định output trong từng key được thu thập theo emission order. Nếu API chỉ cung cấp tập output không thứ tự, cần dùng sequence metadata và kiểm tra logic state/order ở đúng boundary.

## 8. Event time không phải arrival order

Trong stream processing, event có thể tới sai thứ tự so với timestamp nghiệp vụ:

```text
Arrival order:
  event-time 10:02
  event-time 10:01
  event-time 10:03

Event-time order:
  10:01 -> 10:02 -> 10:03
```

Watermark cho biết tiến độ event time theo một giả định về độ trễ. Nó không tự sắp xếp lại mọi record.

### 8.1. Những điều cần test

- Timestamp được gán từ đúng field.
- Watermark generator phản ánh out-of-order bound đã chọn.
- Window phát kết quả đúng theo event time.
- Late event được xử lý theo allowed lateness/side output policy.
- Event đến sau watermark không bị âm thầm xem như event đúng hạn.

### 8.2. Không assert arrival order khi contract là event time

Nếu source có thể phát event 10:02 trước 10:01, test yêu cầu callback nhận 10:01 trước 10:02 là sai ở source boundary. Hãy test kết quả window hoặc ordering guarantee mà operator thực sự cung cấp sau watermark.

### 8.3. Watermark và tie

Hai event có cùng timestamp có thể không có thứ tự tương đối được bảo đảm. Nếu nghiệp vụ cần deterministic tie-break, bổ sung sequence hoặc unique event ID và đưa nó vào comparator/contract.

## 9. Global order là yêu cầu đắt đỏ

Global order yêu cầu một thứ tự duy nhất giữa tất cả partition. Trong hệ thống phân tán, điều này có thể cần:

- Một sequence allocator/coordinator.
- Single partition hoặc single writer.
- Reorder buffer.
- Barrier hoặc synchronization giữa partition.
- Serialization của output commit.

Các cơ chế này tăng latency, memory và giảm khả năng xử lý song song.

Trước khi yêu cầu global order, hãy hỏi liệu per-key order hoặc causal order có đủ không.

### 9.1. Test global order chỉ khi có contract

Ví dụ một log append-only có global sequence do một sequencer cấp. Khi đó test có thể xác minh sequence tăng nghiêm ngặt:

```java
for (int i = 1; i < output.size(); i++) {
    assertTrue(output.get(i - 1).sequence()
            < output.get(i).sequence());
}
```

Nếu hệ thống không có sequencer hoặc global-order contract, assertion này đang tự tạo ra một yêu cầu mới.

## 10. Partial order và happens-before

Nhiều hệ thống không cần tổng thứ tự mà cần một số quan hệ trước-sau.

Ví dụ:

- A phải hoàn tất trước B.
- B và C độc lập.
- D chỉ chạy sau cả B và C.

```mermaid
flowchart LR
    A["A"] --> B["B"]
    B --> D["D"]
    A --> C["C"]
    C --> D
```

Các quan hệ bắt buộc:

- A trước B.
- A trước C.
- B trước D.
- C trước D.

Không có yêu cầu B phải trước C hoặc C phải trước B.

### 10.1. Test quan hệ thay vì sequence đầy đủ

Ghi nhận timestamp hoặc event marker tại các boundary rồi kiểm tra các quan hệ cần thiết. Tránh so sánh toàn bộ trace nếu contract chỉ quy định dependency.

### 10.2. Happens-before trong Java

Java Memory Model định nghĩa các quan hệ happens-before qua synchronization actions như lock/unlock, volatile, thread start/join và các concurrency utility. Thứ tự thời gian quan sát trên log không thay thế happens-before.

Nếu test concurrency cần chứng minh visibility hoặc coordination, hãy dùng synchronization primitive có semantics rõ như CountDownLatch, CyclicBarrier, Semaphore hoặc BlockingQueue.

## 11. Tránh kiểm thử bằng Thread.sleep

Một test kiểu:

```java
startPipeline();
Thread.sleep(500);
assertEquals(expected, output);
```

không chứng minh pipeline đã hoàn tất. Máy chậm có thể cần hơn 500 ms; máy nhanh có thể hoàn tất sớm. Test có thể flaky hoặc chờ lâu không cần thiết.

Thay vào đó, chờ điều kiện hoàn tất:

```java
CompletableFuture<Result> result = startPipeline();

Result actual = result.get(2, TimeUnit.SECONDS);
assertEquals(expected, actual);
```

Timeout ở đây là giới hạn thời gian test để phát hiện pipeline treo; nó không phải cách điều khiển thứ tự thực thi.

### 11.1. Dùng CountDownLatch

Khi kiểm tra callback:

```java
CountDownLatch completed = new CountDownLatch(1);

publisher.subscribe(new Flow.Subscriber<>() {
    @Override
    public void onSubscribe(Flow.Subscription subscription) {
        subscription.request(1);
    }

    @Override
    public void onNext(Item item) {
        observed.add(item);
    }

    @Override
    public void onError(Throwable error) {
        failure.set(error);
        completed.countDown();
    }

    @Override
    public void onComplete() {
        completed.countDown();
    }
});

assertTrue(completed.await(2, TimeUnit.SECONDS));
```

Trong test đầy đủ, observed và failure cần thread-safe hoặc chỉ được đọc sau khi latch tạo synchronization boundary. Không gọi assertion trực tiếp trong callback thread nếu test framework không bảo đảm báo lỗi đúng về test thread.

## 12. Dùng executor có thể kiểm soát để test async order

Muốn test rằng B chỉ chạy sau A, không cần dựa vào timing ngẫu nhiên. Có thể dùng future thủ công:

```java
CompletableFuture<String> source = new CompletableFuture<>();
List<String> trace = new CopyOnWriteArrayList<>();

CompletableFuture<String> result = source.thenCompose(value -> {
    trace.add("next-started");
    return CompletableFuture.completedFuture(value + "-done");
});

assertTrue(trace.isEmpty());
source.complete("source");

assertEquals("source-done", result.join());
assertEquals(List.of("next-started"), trace);
```

Future thủ công cho phép test quyết định lúc nào dependency hoàn tất. Với callback Async, có thể truyền executor điều khiển được hoặc executor đơn luồng để tạo lịch thực thi xác định.

### 12.1. Executor đơn luồng không chứng minh thread safety

Executor đơn luồng hữu ích để test logic theo một lịch rõ ràng, nhưng không tạo concurrency thật. Cần thêm test với nhiều thread hoặc stress test khi muốn kiểm tra race condition.

### 12.2. Không phụ thuộc common pool trong unit test

Nếu test phụ thuộc ForkJoinPool.commonPool(), thứ tự và timing có thể bị ảnh hưởng bởi workload test khác. Truyền executor riêng giúp cô lập và kiểm soát tốt hơn.

## 13. Test partial order bằng event trace

Một cách thực tế là ghi lại các event marker rồi kiểm tra chỉ các quan hệ được yêu cầu:

```java
record TraceEvent(String name, long sequence) {}

Map<String, Long> positions = trace.stream().collect(
        Collectors.toMap(TraceEvent::name, TraceEvent::sequence)
);

assertTrue(positions.get("A-complete") < positions.get("B-start"));
assertTrue(positions.get("B-complete") < positions.get("D-start"));
assertTrue(positions.get("C-complete") < positions.get("D-start"));
```

Không assert B-start trước C-start hoặc ngược lại nếu B và C độc lập.

Trong hệ thống phân tán, sequence local của mỗi process không tạo thành global clock. Nếu cần causal tracing, dùng correlation/parent span hoặc logical sequence phù hợp thay vì so sánh timestamp wall-clock giữa máy.

## 14. Kiểm thử order với operator có buffering/reordering

Một số operator cố ý giữ hoặc thay đổi thứ tự:

| Operator | Hành vi có thể có |
| --- | --- |
| map/filter tuần tự | Thường giữ encounter order nếu API contract yêu cầu. |
| flatMap | Có thể interleave output từ các inner stream. |
| async enrichment | Có thể emit theo completion order hoặc giữ input order tùy implementation. |
| batch | Gom nhiều input và phát theo batch boundary. |
| window | Phát khi trigger/window condition thỏa mãn, không nhất thiết theo arrival order. |
| merge | Interleave nhiều source theo thời điểm phát. |
| sort/reorder buffer | Chủ động sắp xếp theo comparator/sequence. |

### 14.1. Test operator theo contract

Nếu async enrichment cam kết giữ input order, test phải tạo completion đảo ngược có chủ đích rồi xác minh output vẫn theo input order.

Nếu operator cam kết completion order, test nên xác minh item được phát khi tác vụ tương ứng hoàn tất, không áp đặt input order.

Nếu operator không cam kết một trong hai, test nội dung và cardinality, không khóa implementation vào một lịch cụ thể.

## 15. Deterministic test cho completion đảo thứ tự

Ví dụ test hai tác vụ async hoàn tất theo thứ tự ngược input:

```java
CompletableFuture<String> first = new CompletableFuture<>();
CompletableFuture<String> second = new CompletableFuture<>();

List<String> completionOrder = new CopyOnWriteArrayList<>();
first.thenAccept(completionOrder::add);
second.thenAccept(completionOrder::add);

second.complete("second");
first.complete("first");

assertEquals(List.of("second", "first"), completionOrder);
```

Test này kiểm tra completion order của hai future được điều khiển thủ công. Nó không nói rằng mọi pipeline phải phát theo completion order. Nếu operator cần giữ input order, test adapter của operator với hai future này và kiểm tra kết quả theo contract của adapter.

## 16. Property-based testing cho ordering invariant

Với dữ liệu lớn hoặc nhiều key, viết một số example cố định có thể bỏ sót trường hợp. Property-based testing có thể sinh:

- Nhiều key và sequence.
- Event đến đảo thứ tự.
- Duplicate sequence.
- Partition có kích thước khác nhau.
- Tác vụ hoàn tất ngẫu nhiên.
- Batch rỗng hoặc batch cuối chưa đầy.

Các property có thể kiểm tra:

1. Với mỗi key, sequence output tăng theo contract.
2. Không mất hoặc nhân event nếu contract yêu cầu exactly-once observable.
3. Các dependency predecessor luôn xảy ra trước successor.
4. Output unordered vẫn chứa đúng multiset input.
5. Window result không chứa event ngoài time range.

Property test nên dùng seed có thể tái tạo để khi fail có thể lặp lại case gây lỗi.

## 17. Concurrency stress test và giới hạn của nó

Stress test chạy nhiều lần với thread count, scheduling và input khác nhau có thể giúp phát hiện race/order bug. Tuy nhiên:

- Một test pass nhiều lần không chứng minh không có race.
- Một lịch chạy không đại diện mọi interleaving.
- Stress test không thay thế xác định contract và kiểm tra invariant.
- Nếu dùng timeout quá ngắn, test có thể fail vì máy bận thay vì logic sai.

Kết hợp deterministic unit test, property-based test và stress test. Với Java concurrency phức tạp, có thể cân nhắc công cụ kiểm tra concurrency chuyên dụng trong dự án.

## 18. Thứ tự và retry/replay

Retry có thể làm một event xuất hiện nhiều lần hoặc tới muộn hơn event tiếp theo. Checkpoint/replay trong stream processor có thể khôi phục state nhưng không nhất thiết giữ cùng lịch thực thi vật lý.

Test cần phân biệt:

- Thứ tự event được source cấp.
- Thứ tự event được xử lý.
- Thứ tự side effect được commit.
- Thứ tự record quan sát tại sink.

Nếu contract yêu cầu sink commit theo sequence, hãy kiểm tra tại sink boundary. Kiểm tra callback operator thôi chưa đủ.

### 18.1. Idempotency và sequence

Một consumer có thể dùng event ID để deduplicate và sequence để phát hiện gap/reorder. Đây là logic nghiệp vụ cần test độc lập với thứ tự callback.

### 18.2. Exactly-once không đồng nghĩa với global order

Exactly-once nói về kết quả quan sát/commit không bị mất hoặc nhân theo semantics. Nó không tự bảo đảm tất cả record được commit theo một thứ tự toàn cục.

## 19. Ví dụ Java 17: test per-key order nhưng không ép global order

Giả sử output là các event đã xử lý. Contract yêu cầu giữ sequence trong từng account, nhưng account khác nhau có thể interleave.

Mã minh họa, lưu thành PerKeyOrderAssertions.java:

```java
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

public final class PerKeyOrderAssertions {
    record Event(String accountId, long sequence, String action) {}

    static void assertPerKeySequence(List<Event> output) {
        Map<String, List<Long>> byAccount = output.stream()
                .collect(Collectors.groupingBy(
                        Event::accountId,
                        Collectors.mapping(
                                Event::sequence,
                                Collectors.toList()
                        )
                ));

        byAccount.forEach((account, sequence) -> {
            for (int i = 1; i < sequence.size(); i++) {
                if (sequence.get(i - 1) >= sequence.get(i)) {
                    throw new AssertionError(
                            "Out-of-order events for " + account
                                    + ": " + sequence);
                }
            }
        });
    }
}
```

Test này không yêu cầu account A phải xuất hiện trước account B. Nó chỉ kiểm tra sequence tăng bên trong từng account.

Nếu output collection không giữ emission order, cần sắp xếp theo sequence rồi xác minh tính duy nhất/gap theo contract; không thể dùng thứ tự iteration ngẫu nhiên của collection làm bằng chứng.

## 20. Ví dụ Java 17: test partial order với CompletableFuture

Ví dụ dưới đây chứng minh D chỉ được bắt đầu sau khi cả B và C hoàn tất. Không yêu cầu B và C hoàn tất theo thứ tự nào.

```java
import java.util.List;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CopyOnWriteArrayList;

public final class PartialOrderTest {
    public static void main(String[] args) {
        CompletableFuture<String> source = new CompletableFuture<>();
        CompletableFuture<String> branchB = new CompletableFuture<>();
        CompletableFuture<String> branchC = new CompletableFuture<>();
        List<String> trace = new CopyOnWriteArrayList<>();

        CompletableFuture<String> result = source.thenCompose(value -> {
            trace.add("A-complete");
            return branchB.thenCombine(branchC, (b, c) -> {
                trace.add("D-start");
                return b + c;
            });
        });

        source.complete("A");
        branchC.complete("C");
        if (trace.contains("D-start")) {
            throw new AssertionError("D started before B completed");
        }

        branchB.complete("B");

        if (!"BC".equals(result.join())) {
            throw new AssertionError("Unexpected result");
        }
        if (trace.indexOf("A-complete") > trace.indexOf("D-start")) {
            throw new AssertionError("Dependency order violated");
        }
    }
}
```

Test điều khiển rõ thời điểm hoàn tất của từng nhánh. C hoàn tất trước B, nhưng D chỉ chạy sau khi cả hai hoàn tất. Không cần sleep và không cần giả định thread cụ thể.

## 21. Checklist viết assertion về thứ tự

Trước khi thêm assertion thứ tự, hãy trả lời:

1. Hợp đồng nào cam kết thứ tự này?
2. Phạm vi là toàn cục, theo key, theo partition hay chỉ quan hệ causal?
3. Thứ tự đang nói tới là arrival, emission, completion hay commit?
4. Operator có buffering, concurrency hoặc reorder không?
5. Source có encounter order không?
6. Có thể kiểm tra invariant thay cho sequence đầy đủ không?
7. Test có phụ thuộc sleep, common pool hoặc scheduler mặc định không?
8. Khi test fail, có thể tái tạo lịch chạy gây lỗi không?

Nếu không tìm được guarantee cụ thể, không nên assert thứ tự tuyệt đối.

## 22. Các lỗi kiểm thử thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Assert toàn bộ output theo input order dù contract không yêu cầu | Test flaky khi parallelism thay đổi. | Kiểm tra multiset hoặc invariant. |
| Nhầm signal serialization với source order | Bỏ sót reorder trước Subscriber. | Test từng boundary theo contract. |
| Assert completion order của tác vụ độc lập | Khóa test vào scheduler tình cờ. | Chỉ kiểm tra dependency hoặc kết quả cuối. |
| Ép global order khi chỉ cần per-key | Hạn chế concurrency và tạo coupling. | Nhóm theo key rồi kiểm tra sequence từng nhóm. |
| Dùng Set để so sánh kết quả | Không phát hiện duplicate. | So sánh multiset/count map. |
| Dùng Thread.sleep để chờ pipeline | Flaky trên máy chậm/bận. | Future, latch, barrier và timeout. |
| Chỉ test một lịch chạy | Bỏ sót interleaving khác. | Điều khiển completion và thêm stress/property test. |
| Dùng wall-clock timestamp làm global order | Clock giữa máy có thể lệch. | Sequence hoặc causal metadata. |
| Bỏ qua late event | Window/order theo event time sai. | Test watermark và late policy. |
| Không test retry/replay tại sink | Duplicate hoặc commit sai thứ tự. | Test delivery và idempotency ở sink boundary. |
| Assert thứ tự từ HashSet iteration | Dựa vào thứ tự không được bảo đảm. | So sánh nội dung không thứ tự. |
| Dùng executor đơn luồng để kết luận thread-safe | Không tạo concurrency thực. | Bổ sung concurrent/stress test. |

## 23. Quy trình thiết kế test order-aware

### Bước 1 — Trích xuất ordering contract

Đọc source/operator/edge/sink contract và ghi rõ phạm vi thứ tự. Phân biệt source order, per-key, global, event-time và causal order.

### Bước 2 — Chọn boundary kiểm tra

Kiểm tra thứ tự ở nơi guarantee được tạo ra hoặc nơi nó phải được bảo toàn. Không kiểm tra một guarantee ở boundary không chịu trách nhiệm cho nó.

### Bước 3 — Chọn assertion phù hợp

- Exact sequence khi có total order.
- Sequence theo key khi có per-key order.
- Partial-order assertions khi chỉ có dependency.
- Multiset/count khi không có order.
- Window/invariant khi semantics dựa trên event time.

### Bước 4 — Điều khiển lịch chạy

Dùng CompletableFuture thủ công, executor kiểm soát được, latch/barrier hoặc test scheduler. Tránh sleep và timing giả định.

### Bước 5 — Test các trường hợp đảo thứ tự

Cho tác vụ sau hoàn tất trước tác vụ trước; tạo event đến trễ; tạo nhiều key interleave; kiểm tra operator có giữ đúng contract.

### Bước 6 — Test concurrency và retry

Chạy nhiều worker, duplicate/replay, cancellation và failure tại các điểm khác nhau. Kiểm tra output commit, không chỉ callback.

### Bước 7 — Đảm bảo test có thể tái tạo

Lưu seed, trace event và input khi property/stress test fail. Timeout phải đủ rộng để tránh phụ thuộc tốc độ máy.

## 24. Bài tập tự đánh giá

**Bài A — Contract.** Một parallel stream xử lý List nhưng API chỉ cam kết tổng số. Có nên assert thứ tự output của forEach không?

**Gợi ý:** Không. forEach trên parallel stream không cam kết encounter order; hãy kiểm tra nội dung/count hoặc dùng forEachOrdered nếu order thực sự cần.

**Bài B — CompletableFuture.** Hai future độc lập hoàn tất theo thứ tự nào?

**Gợi ý:** Không có thứ tự cố định. Test không nên giả định một future hoàn tất trước future kia.

**Bài C — Per-key.** Hai account độc lập có cần global order không nếu mỗi account phải giữ sequence?

**Gợi ý:** Không. Chỉ kiểm tra thứ tự trong từng account.

**Bài D — Reactive Streams.** Signal onNext được tuần tự hóa có đồng nghĩa event theo source order không?

**Gợi ý:** Không. Operator trước đó có thể đã reorder; protocol chỉ quy định signal serialization trên subscription.

**Bài E — Event time.** Event 10:01 tới sau event 10:02. Test nào phù hợp?

**Gợi ý:** Test timestamp, watermark, window và late-event policy thay vì yêu cầu source phát lại theo event-time order.

**Bài F — Partial order.** A phải trước B và C; D phải sau cả B và C. Có cần B trước C không?

**Gợi ý:** Không. B và C độc lập; chỉ kiểm tra các quan hệ dependency được nêu.

**Bài G — Test synchronization.** Vì sao Thread.sleep(1000) không chứng minh callback đã hoàn tất?

**Gợi ý:** Sleep chỉ chờ thời gian, không đồng bộ với trạng thái hoàn tất. Dùng future/latch với timeout.

**Bài H — Duplicate.** Vì sao chuyển output sang Set rồi so sánh có thể che lỗi?

**Gợi ý:** Set loại duplicate; dùng multiset hoặc map đếm số lần xuất hiện để phát hiện mất/nhân event.

## 25. Ghi nhớ

**Kiểm thử thứ tự phải phản ánh đúng ordering contract, không phản ánh lịch chạy tình cờ.** Hãy phân biệt encounter, emission, completion, per-key, partition, global, event-time và causal order. Khi hợp đồng chỉ quy định một phần thứ tự, hãy kiểm tra partial order hoặc invariant thay vì ép toàn bộ output thành một sequence duy nhất.

Dùng future, latch, barrier và executor có thể kiểm soát để tạo test xác định; tránh Thread.sleep và phụ thuộc common pool. Với dữ liệu không có order guarantee, kiểm tra multiset/count để vẫn phát hiện duplicate và mất record. Test riêng protocol, operator và sink boundary để xác minh thứ tự ở đúng nơi hợp đồng yêu cầu.
