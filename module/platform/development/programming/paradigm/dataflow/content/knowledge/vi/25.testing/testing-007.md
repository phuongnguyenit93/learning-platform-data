# Kiểm thử nguồn nhanh, nhánh chậm và đầy bộ đệm

## 1. Vì sao phải kiểm thử chênh lệch tốc độ?

Trong một pipeline dataflow, tốc độ phát dữ liệu của source hiếm khi luôn bằng tốc độ xử lý của mọi stage phía sau. Một API có thể trả về hàng nghìn record rất nhanh, trong khi nhánh ghi database chỉ xử lý được vài trăm record mỗi giây. Một nhánh phân tích có thể chạy CPU nặng, còn nhánh lưu trữ chỉ chậm vào một số thời điểm.

Nếu không có buffer và cơ chế điều tiết phù hợp, chênh lệch tốc độ sẽ làm queue tăng, độ trễ kéo dài, bộ nhớ cạn hoặc downstream bị quá tải. Nếu buffer đầy mà flow không có overflow policy rõ ràng, dữ liệu có thể bị mất, bị từ chối hoặc làm nghẽn toàn bộ pipeline.

Kiểm thử dataflow cần mô phỏng được các tình huống này. Ta phải chủ động điều khiển tốc độ producer và consumer, làm chậm một nhánh, lấp đầy queue, sau đó xác minh hành vi đúng với contract đã chọn.

Bài này thuộc chương **Kiểm thử** của module **DATAFLOW_PROGRAMMING**. Ta tập trung vào kiểm thử nguồn phát nhanh, nhánh xử lý chậm và buffer đầy trong pipeline đồng bộ, bất đồng bộ và phân tán.

Sau bài học, bạn có thể:

1. Xác định các invariant cần giữ khi tốc độ source lớn hơn tốc độ downstream.
2. Thiết kế test topology có nhánh nhanh, nhánh chậm và queue hữu hạn.
3. Phân biệt backpressure, blocking, reject, drop và spill-to-disk.
4. Viết kiểm thử concurrency xác định bằng latch, barrier và controlled executor.
5. Kiểm tra queue capacity, thứ tự, duplicate, loss và branch isolation.
6. Kiểm tra demand của Reactive Streams và giới hạn số phần tử in-flight.
7. Thiết kế load test, stress test, soak test và failure injection.
8. Đọc metrics để tìm bottleneck và chứng minh flow phục hồi sau overload.

## 2. Mô hình pipeline cần kiểm thử

Xét một source phát record nhanh rồi fork dữ liệu thành hai nhánh. Nhánh A xử lý nhanh; nhánh B gọi dịch vụ bên ngoài nên chậm hơn. Mỗi nhánh có queue hữu hạn.

```mermaid
flowchart LR
    S["Fast source"] --> F["Fork"]
    F --> QA["Queue A<br/>bounded"]
    F --> QB["Queue B<br/>bounded"]
    QA --> A["Fast branch"]
    QB --> B["Slow branch"]
    A --> OA["Output A"]
    B --> OB["Output B"]
```

Một bài test tốt phải kiểm tra được ít nhất bốn trạng thái:

- Source phát ít hơn khả năng xử lý: queue không tăng kéo dài.
- Source phát nhanh hơn consumer: queue tăng nhưng vẫn nằm trong giới hạn.
- Queue chạm capacity: policy đã chọn được thực thi.
- Consumer phục hồi: backlog giảm, dữ liệu còn hợp lệ tiếp tục được xử lý.

Không nên chỉ kiểm tra rằng pipeline cuối cùng trả về đúng một tổng số record. Một flow có thể cho ra tổng số đúng trong test nhỏ nhưng vẫn mất dữ liệu khi queue đầy hoặc tạo backlog không giới hạn dưới tải dài.

## 3. Xác định contract trước khi viết test

Trước khi mô phỏng overload, phải quyết định hệ thống hứa điều gì. Không có một overflow policy đúng cho mọi workload.

Các invariant thường gặp:

| Invariant | Câu hỏi kiểm thử |
|---|---|
| Bounded memory | Queue và số tác vụ in-flight có bị chặn trên không? |
| No loss | Record đã được chấp nhận có được xử lý hoặc lưu lại không? |
| No duplicate | Retry hoặc replay có tạo side effect trùng không? |
| Ordering | Có giữ thứ tự toàn cục, theo partition hay không cần thứ tự? |
| Backpressure | Source có chậm lại khi downstream hết capacity không? |
| Branch isolation | Nhánh chậm có làm dừng nhánh nhanh không? |
| Recovery | Khi consumer chạy lại, backlog có được tiêu thụ không? |
| Failure visibility | Record bị reject/drop có metric hoặc error route rõ ràng không? |

Viết contract thành assertion có thể kiểm tra được. Ví dụ: queue chứa tối đa 100 item; producer phải chờ khi queue đầy; không được bỏ record đã xác nhận accepted; hoặc nhánh analytics có thể drop record nhưng nhánh audit không được drop.

## 4. Tốc độ đến, tốc độ xử lý và thời gian đầy queue

Gọi:
- λ (lambda) là tốc độ record đến, tính bằng record/giây.
- μ (mu) là tốc độ consumer xử lý, tính bằng record/giây.
- Q là số slot còn trống trong queue.

Nếu λ lớn hơn μ trong một khoảng thời gian đủ dài, backlog tăng xấp xỉ theo chênh lệch λ − μ. Với tốc độ ổn định và queue ban đầu rỗng, thời gian ước lượng để lấp đầy queue là:

T_full ≈ Q / (λ − μ)

Đây là ước lượng đơn giản, không tính burst, scheduling jitter, batch size hay biến động thời gian xử lý. Nó hữu ích để chọn thời lượng load test và kiểm tra threshold.

Ví dụ source phát 1.000 record/giây, consumer xử lý 700 record/giây và queue có 6.000 slot trống. Backlog tăng khoảng 300 record/giây; queue có thể đầy sau khoảng 20 giây nếu các tốc độ giữ ổn định.

Buffer hấp thụ burst trong thời gian ngắn. Buffer không giải quyết được tình trạng source liên tục nhanh hơn consumer. Nếu overload kéo dài, hệ thống phải giảm tốc, tăng capacity hợp lý, reject, drop theo policy hoặc lưu vào một durable buffer.

## 5. Các overflow policy cần kiểm thử

Khi queue đầy, hệ thống có thể áp dụng một trong các hành vi sau:

| Policy | Hành vi khi đầy | Assertion cần có |
|---|---|---|
| Block/backpressure | Producer chờ đến khi có slot | Producer chưa hoàn tất submit; tiếp tục sau khi consumer lấy item |
| Reject | Từ chối item mới | Submit trả false hoặc phát lỗi đúng contract |
| Drop newest | Bỏ item vừa đến | Item cũ còn nguyên; drop counter tăng |
| Drop oldest | Bỏ item cũ nhất để nhận item mới | Item bị loại đúng theo policy |
| Spill-to-disk | Ghi backlog ra storage | Không vượt memory budget; dữ liệu có thể đọc lại |
| Fail pipeline | Chuyển stage sang trạng thái lỗi | Failure được phát hiện và báo cáo rõ |

Test phải xác nhận cả dữ liệu và tín hiệu vận hành. Ví dụ drop policy cần kiểm tra số record bị drop và lý do; reject policy cần xác minh caller nhận được rejection; spill-to-disk cần xác minh record có thể được phục hồi sau restart.

Không kiểm thử chỉ bằng cách xác nhận queue không vượt capacity. Một implementation có thể giữ queue nhỏ bằng cách âm thầm bỏ dữ liệu.

## 6. Kiểm thử concurrency có tính xác định

Kiểm thử bất đồng bộ dễ flaky nếu dựa vào thời gian chạy thực tế. Tránh viết test kiểu “submit một loạt record, sleep 500 ms, rồi kiểm tra queue”. Máy nhanh/chậm, scheduler và CI load có thể làm kết quả thay đổi.

Ưu tiên các công cụ đồng bộ hóa:
- CountDownLatch: đợi một sự kiện đã xác định, ví dụ consumer đã nhận item đầu tiên.
- CyclicBarrier: đồng bộ nhiều worker tại một điểm.
- Phaser: điều phối nhiều pha của test.
- Semaphore: giữ hoặc giải phóng một worker có chủ đích.
- Controlled executor: test tự quyết định task nào được chạy tiếp.
- CompletableFuture: biểu diễn completion của một bước test.
- Fake clock/virtual time: điều khiển timer, retry delay và timeout mà không phải chờ thật.

Mỗi latch nên có ý nghĩa cụ thể như “consumer đã vào handler” hoặc “ba item đã được xử lý”. Đặt timeout cho await để test thất bại rõ ràng nếu hệ thống treo.

### 6.1. Phân biệt timeout bảo vệ test và sleep tạo timing

await với deadline giúp test không treo vô hạn. Nó không yêu cầu consumer phải chạy trong đúng thời lượng đó; test chỉ thất bại nếu điều kiện không xảy ra trong giới hạn bảo vệ.

Thread.sleep không chứng minh consumer đã tới trạng thái cần kiểm tra. Sau khi sleep, test chỉ biết thời gian đã trôi qua.

### 6.2. Dọn dẹp executor

Test phải giải phóng latch trong finally và shutdown executor kể cả khi assertion thất bại. Nếu không, worker còn sống có thể làm treo suite hoặc ảnh hưởng test kế tiếp.

## 7. Ma trận test nguồn nhanh và nhánh chậm

Nên kiểm tra nhiều tổ hợp thay vì chỉ một tình huống overload.

| Source | Nhánh A | Nhánh B | Mục tiêu |
|---|---|---|---|
| Chậm | Nhanh | Nhanh | Baseline, queue gần rỗng |
| Nhanh | Nhanh | Nhanh | Throughput khi không có bottleneck |
| Nhanh | Nhanh | Chậm | Buffer của nhánh B tăng |
| Nhanh | Chậm | Chậm | Kiểm tra toàn pipeline overload |
| Burst rồi dừng | Chậm | Chậm | Kiểm tra khả năng hấp thụ burst |
| Nhanh | Một nhánh lỗi | Một nhánh bình thường | Kiểm tra branch failure policy |
| Nhanh | Consumer dừng rồi chạy lại | Consumer chậm | Kiểm tra recovery và backlog drain |

Mỗi test nên ghi rõ:
- Input count và tốc độ phát.
- Queue capacity.
- Tốc độ hoặc cơ chế giữ consumer.
- Overflow policy.
- Số record accepted, processed, rejected, dropped và còn pending.
- Thời gian backlog trở về mức bình thường.
## 8. Unit test queue hữu hạn với consumer bị giữ

Ví dụ JUnit 5 dưới đây dùng ArrayBlockingQueue có capacity bằng hai. Consumer lấy item đầu tiên rồi chờ latch. Test đưa thêm hai item vào queue và xác minh item thứ tư bị từ chối vì queue đã đầy.

```java
import static org.junit.jupiter.api.Assertions.*;

import java.util.List;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.CopyOnWriteArrayList;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

import org.junit.jupiter.api.Test;

class SlowConsumerBufferTest {

    @Test
    void rejectsNewItemWhenSlowConsumerFillsQueue() throws Exception {
        var queue = new ArrayBlockingQueue<Integer>(2);
        var consumerStarted = new CountDownLatch(1);
        var releaseConsumer = new CountDownLatch(1);
        var threeItemsProcessed = new CountDownLatch(3);
        var processed = new CopyOnWriteArrayList<Integer>();
        ExecutorService executor = Executors.newSingleThreadExecutor();

        Future<?> consumer = executor.submit(() -> {
            try {
                while (true) {
                    int item = queue.take();
                    if (item == -1) {
                        return;
                    }

                    if (item == 1) {
                        consumerStarted.countDown();
                        releaseConsumer.await();
                    }

                    processed.add(item);
                    threeItemsProcessed.countDown();
                }
            } catch (InterruptedException error) {
                Thread.currentThread().interrupt();
            }
        });

        try {
            assertTrue(queue.offer(1));
            assertTrue(consumerStarted.await(2, TimeUnit.SECONDS));

            // Consumer đang giữ item 1; hai slot queue còn lại được lấp đầy.
            assertTrue(queue.offer(2));
            assertTrue(queue.offer(3));

            // Queue đã đầy, policy của test là reject item mới.
            assertFalse(queue.offer(4));
            assertEquals(2, queue.size());

            releaseConsumer.countDown();
            assertTrue(threeItemsProcessed.await(2, TimeUnit.SECONDS));

            // Sentinel chỉ được gửi sau khi ba item nghiệp vụ đã được xử lý.
            assertTrue(queue.offer(-1));
            consumer.get(2, TimeUnit.SECONDS);

            assertEquals(List.of(1, 2, 3), processed);
        } finally {
            releaseConsumer.countDown();
            executor.shutdownNow();
        }
    }
}
```

Test này xác minh ba điều: consumer đã thực sự giữ item đầu tiên, queue không vượt capacity hai, và offer trả false khi không còn slot. Sau khi consumer được giải phóng, ba item đã accepted đều được xử lý.

Trong hệ thống thật, queue có thể là internal queue của framework hoặc broker. Hãy giữ cùng ý tưởng đồng bộ hóa, nhưng kiểm tra qua API/metric được hỗ trợ thay vì truy cập cấu trúc nội bộ.
## 9. Kiểm thử nhánh nhanh không bị nhánh chậm làm nghẽn

Khi fork một record sang nhiều nhánh, phải quyết định semantics nếu một nhánh không nhận được record.

Có hai mô hình phổ biến:

**Coupled backpressure:** record chỉ được coi là phát thành công khi mọi nhánh bắt buộc có capacity. Nếu nhánh B đầy, source bị pause hoặc toàn bộ lần dispatch chờ. Nhánh A có thể cũng chậm lại. Mô hình này phù hợp khi không được phép mất record ở bất kỳ nhánh bắt buộc nào.

**Independent branch buffering:** mỗi nhánh có queue và policy riêng. Nhánh A tiếp tục xử lý khi nhánh B chậm. Khi B đầy, flow có thể drop, reject, spill hoặc tạm dừng riêng nhánh B. Mô hình này cần quy định rõ việc một record đã vào A nhưng bị từ chối ở B có được xem là partial delivery hay không.

Test cần kiểm tra semantics đã chọn:

- Nếu coupled: giữ B ở trạng thái chậm, lấp queue B, xác minh source không xác nhận thêm record; sau khi B được giải phóng, source tiếp tục.
- Nếu independent và B có drop policy: xác minh A nhận đủ record, B drop đúng số lượng, drop metric tăng.
- Nếu independent nhưng không được mất dữ liệu: xác minh B chuyển backlog sang durable storage hoặc retry queue; không được âm thầm bỏ record.
- Nếu fan-out cần atomic acceptance: kiểm tra rollback/compensation khi chỉ một nhánh nhận được record.

Không giả định hai queue độc lập sẽ tự tạo thành một giao dịch nguyên tử. Nếu dispatch sang A thành công nhưng B thất bại, cần một protocol hoặc state machine để xử lý partial delivery.
## 10. Kiểm thử backpressure dạng blocking

Với policy blocking, producer phải dừng submit khi queue đầy và tiếp tục khi consumer giải phóng capacity.

Các điểm cần xác minh:

1. Lấp đầy queue bằng consumer đang bị giữ.
2. Khởi chạy producer thứ hai và đánh dấu thời điểm producer bắt đầu submit.
3. Xác minh producer chưa báo hoàn tất khi queue vẫn đầy.
4. Giải phóng consumer.
5. Xác minh producer tiếp tục và item mới được đưa vào queue.
6. Xác minh không có item bị mất hoặc phát trùng.
7. Xác minh producer không bị block vĩnh viễn khi pipeline shutdown hoặc consumer lỗi.

Trong test thực tế, dùng latch để đánh dấu “producer đã đến trước thao tác put” và latch khác để báo thao tác hoàn tất. Không dùng một sleep cố định để đo trạng thái block. Có thể dùng controlled executor hoặc test hook để xác nhận producer đã bước vào vùng chờ.

Cần kiểm tra cancellation và shutdown riêng: nếu consumer dừng mà producer đang chờ slot, hệ thống phải có cách đánh thức producer và trả kết quả dừng/lỗi phù hợp.
## 11. Kiểm thử reject, drop và spill policy

Mỗi overflow policy có contract khác nhau, do đó assertion cũng khác nhau.

### 11.1. Reject

- Submit item khi queue đầy phải trả kết quả reject hoặc exception đã quy định.
- Caller phải biết item chưa được nhận.
- Retry chỉ xảy ra theo policy có giới hạn.
- Rejection counter tăng đúng.
- Không được báo accepted khi item chưa được lưu.

### 11.2. Drop newest hoặc drop oldest

- Xác minh chính xác record nào bị loại.
- Kiểm tra drop counter và reason.
- Kiểm tra thứ tự của các record còn lại.
- Xác minh record thuộc nhánh bắt buộc không bị drop nếu contract cấm mất dữ liệu.
- Kiểm tra alert khi drop rate vượt ngưỡng.

### 11.3. Spill-to-disk hoặc durable queue

- Đưa queue đến ngưỡng memory.
- Xác minh payload được chuyển sang vùng lưu trữ dự kiến.
- Đọc lại record và so sánh ID/hash/content.
- Khởi động lại process hoặc node theo test plan.
- Xác minh backlog có thể được phục hồi và tiếp tục xử lý.
- Kiểm tra disk quota, retention và hành vi khi disk đầy.

Spill-to-disk chỉ giúp mở rộng buffer nếu storage có capacity và policy rõ. Disk đầy vẫn là một tình huống overload phải kiểm thử.
## 12. Kiểm thử demand và backpressure của Reactive Streams

Reactive Streams và java.util.concurrent.Flow có protocol demand. Subscriber gọi request(n) để báo rằng nó có thể nhận tối đa n phần tử tiếp theo.

Một contract test nên xác minh:
- Publisher không phát onNext trước khi có demand.
- Sau request(n), subscriber không nhận quá n phần tử nếu chưa request thêm.
- Nhiều request được cộng dồn theo protocol.
- cancel() dừng việc phát tiếp theo contract.
- onError hoặc onComplete chỉ phát terminal signal một lần.
- Không có onNext sau terminal signal.
- Adapter giữa callback, queue và Publisher không làm mất demand.

Ví dụ với Reactor và StepVerifier:

```java
Flux<Integer> source = Flux.range(1, 5);

StepVerifier.create(source, 0)
    .thenRequest(2)
    .expectNext(1, 2)
    .thenRequest(1)
    .expectNext(3)
    .thenCancel()
    .verify();
```

Test bắt đầu với demand bằng 0, sau đó yêu cầu hai phần tử, rồi yêu cầu thêm một phần tử và cuối cùng cancel. Cách này kiểm tra luồng phát theo demand mà không cần chờ thời gian thực.

Với thư viện triển khai Reactive Streams, có thể dùng Reactive Streams TCK để kiểm tra Publisher/Subscriber tuân thủ protocol. StepVerifier phù hợp để kiểm tra hành vi cụ thể của một pipeline Reactor; TCK kiểm tra contract tổng quát hơn.
## 13. Kiểm thử thứ tự và tính toàn vẹn dữ liệu

Khi nhánh chậm xử lý xong muộn hơn nhánh nhanh, output có thể hoàn tất không theo input order. Test cần phân biệt:
- Thứ tự nhận từ source.
- Thứ tự vào queue.
- Thứ tự consumer bắt đầu xử lý.
- Thứ tự xử lý hoàn tất.
- Thứ tự commit ở sink.

Dùng sequence number hoặc business key để đối chiếu. Với yêu cầu ordering, xác minh thứ tự tại đúng boundary mà contract cam kết. Không suy ra thứ tự commit chỉ từ việc queue là FIFO nếu có nhiều consumer chạy song song.

Kiểm tra loss và duplicate bằng tập ID:
- Input IDs.
- Accepted IDs.
- Processed IDs.
- Rejected IDs.
- Dropped IDs.
- Pending IDs.

Với policy không mất dữ liệu, mỗi ID đã accepted phải thuộc đúng một trạng thái cuối được quy định: processed, durable pending hoặc dead-letter. Không được biến một ID thành hai output nghiệp vụ nếu contract yêu cầu exactly-once effect. Trong hệ thống retry, thường cần idempotency ở sink thay vì giả định transport không bao giờ phát lại.
## 14. Kiểm thử lỗi của nhánh chậm

Một nhánh chậm có thể chuyển thành nhánh lỗi. Hãy kiểm tra các trường hợp:
- Consumer ném exception khi xử lý record.
- Service downstream timeout.
- Connection pool hết slot.
- Rate limit trả về lỗi tạm thời.
- Queue bị reject do đầy.
- Consumer bị restart trong khi có backlog.
- Retry vượt số lần cho phép.

Xác minh failure route giữ được record identity và nguyên nhân. Lỗi tạm thời có thể retry có giới hạn; lỗi dữ liệu cần reject/dead-letter; lỗi hệ thống kéo dài có thể cần circuit breaker hoặc pause source.

Không để retry vô hạn làm queue retry tự tăng không giới hạn. Test nên xác minh retry budget, backoff, jitter và dead-letter counter.

## 15. Kiểm thử phục hồi sau khi buffer đầy

Một bài test quan trọng là chứng minh hệ thống không chỉ dừng đúng khi overload mà còn phục hồi đúng.

Kịch bản:

1. Khởi động consumer chậm hoặc giữ consumer bằng latch.
2. Phát dữ liệu đến khi queue đầy.
3. Xác minh overflow policy được kích hoạt.
4. Ghi lại queue depth, accepted/rejected/dropped count.
5. Giải phóng hoặc khởi động lại consumer.
6. Chờ backlog giảm bằng điều kiện có deadline.
7. Xác minh record đã accepted được xử lý đúng theo contract.
8. Xác minh queue depth trở về mức bình thường.
9. Xác minh source tiếp tục phát và latency phục hồi.
10. Xác minh không có retry storm hoặc duplicate sau recovery.

Test phải bao gồm cả trạng thái “consumer đã hoạt động trở lại nhưng throughput vẫn thấp hơn arrival rate”. Trong tình huống đó queue sẽ tiếp tục tăng; chỉ restart consumer không có nghĩa bottleneck đã được giải quyết.
## 16. Load test, stress test và soak test

Ba loại test này trả lời những câu hỏi khác nhau.

| Loại test | Mục tiêu | Cách chạy |
|---|---|---|
| Load test | Xác minh hiệu năng ở tải dự kiến | Tăng dần đến throughput mục tiêu |
| Stress test | Tìm giới hạn và hành vi khi vượt tải | Tăng source rate đến khi queue/CPU/IO chạm ngưỡng |
| Soak test | Phát hiện suy giảm theo thời gian | Giữ tải dài để quan sát memory, queue và resource leak |

### 16.1. Load test

Tạo workload gần với phân bố production: payload size, key skew, tỷ lệ lỗi và thời gian xử lý. Đo throughput end-to-end, p95/p99 latency và queue age. Không chỉ đo tốc độ source phát.

### 16.2. Stress test

Tăng tốc source theo từng mức. Xác định điểm queue chạm backpressure, điểm reject bắt đầu tăng, mức CPU/heap/disk và hành vi của downstream. Test phải có stop condition để tránh làm sập môi trường dùng chung.

### 16.3. Soak test

Giữ tải trong thời gian dài để phát hiện:
- Queue tăng chậm nhưng liên tục.
- Heap không trở về baseline.
- Connection hoặc thread bị rò rỉ.
- Retry backlog tăng.
- Disk spill không được dọn.
- Latency tăng dần theo thời gian.

## 17. Failure injection và kiểm thử phân tán

Trong hệ thống phân tán, queue đầy có thể xuất hiện cùng lỗi mạng, node restart hoặc sink outage.

Các fault nên mô phỏng:
- Tạm ngắt network giữa stage.
- Tăng latency của downstream.
- Restart một worker khi queue có backlog.
- Làm broker/database từ chối request.
- Làm một partition chậm hơn các partition khác.
- Hết disk hoặc làm storage chậm.
- Làm coordinator/worker mất kết nối theo test environment.
- Gửi lại cùng event để kiểm tra idempotency.

Sau mỗi fault, xác minh:
- Source offset/acknowledgement có đúng không?
- Record nào đã commit và record nào còn pending?
- Recovery có tạo duplicate hoặc gap không?
- Queue có drain sau khi dependency phục hồi không?
- Một partition lỗi có làm nghẽn toàn bộ graph không?
- Metrics và alert có chỉ ra đúng node/branch không?

Chạy failure injection trong môi trường cô lập, với giới hạn tải và kế hoạch khôi phục rõ ràng. Không dùng production traffic để thử nghiệm tùy tiện.
## 18. Metrics và ngưỡng cần đưa vào assertion

Các metric hữu ích cho bài test overload:

| Metric | Ý nghĩa | Assertion mẫu |
|---|---|---|
| Queue depth | Số item đang chờ | Không vượt capacity đã cấu hình |
| Queue bytes | Dung lượng backlog | Không vượt budget |
| Oldest item age | Tuổi item chờ lâu nhất | Dưới SLA sau recovery |
| In-flight count | Item đang xử lý | Không vượt concurrency limit |
| Producer blocked time | Thời gian producer chờ | Tăng khi backpressure hoạt động |
| Rejected count | Item bị từ chối | Khớp số lần overflow |
| Dropped count | Item bị loại | Bằng 0 nếu contract cấm drop |
| Retry count | Số lần retry | Không vượt retry budget |
| Completion rate | Tốc độ hoàn tất | Phục hồi về mức mục tiêu |
| End-to-end latency | Độ trễ source-to-sink | Nằm trong SLO ở tải dự kiến |

Không đặt ngưỡng chỉ dựa vào một metric. Queue depth thấp nhưng queue age cao vẫn có thể là lỗi; throughput cao nhưng duplicate tăng cũng không phải thành công.

## 19. Chẩn đoán test thất bại

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| Queue không bao giờ đầy | Consumer không thực sự bị giữ hoặc producer quá chậm | Kiểm tra latch và tốc độ submit |
| Test thỉnh thoảng pass/fail | Race condition hoặc phụ thuộc sleep | Thay bằng latch/barrier và deadline |
| Producer block mãi | Consumer không được giải phóng hoặc shutdown không đánh thức producer | Kiểm tra finally, interrupt và cancellation |
| Queue vượt giới hạn kỳ vọng | Có nhiều queue hoặc buffer ẩn | Đếm toàn bộ in-flight và executor backlog |
| Fast branch cũng dừng | Backpressure coupling hoặc shared executor bị nghẽn | Kiểm tra policy fork và thread pool |
| Record mất sau overflow | Reject/drop không được xử lý ở caller | Kiểm tra accepted contract và error route |
| Duplicate sau recovery | Retry không idempotent hoặc ack sai thời điểm | Kiểm tra sink key và commit boundary |
| Queue drain quá chậm | Consumer throughput thấp hơn arrival rate | Đo service time và downstream limit |
| Memory tăng dù queue bounded | Future/task/result backlog ở nơi khác | Đo heap, queue executor và completed result |

Khi test thất bại, lưu lại input seed, tốc độ source, queue capacity, executor configuration và event timeline. Điều này giúp tái tạo lỗi.
## 20. Quy trình xây test plan

### Bước 1 — Vẽ topology

Đánh dấu source, fork, các nhánh, queue, consumer và sink. Ghi rõ queue nào bounded và queue nào có thể tăng không giới hạn.

### Bước 2 — Viết contract từng nhánh

Xác định branch bắt buộc, branch best-effort, overflow policy, ordering và retry.

### Bước 3 — Chọn điểm điều khiển test

Đặt latch hoặc test hook tại source, trước queue, trong consumer và trước sink để có thể giữ từng stage ở trạng thái xác định.

### Bước 4 — Kiểm tra baseline

Chạy source chậm hơn consumer để xác minh flow đúng trong điều kiện bình thường.

### Bước 5 — Tạo overload có kiểm soát

Tăng source rate hoặc giữ consumer để queue đầy. Kiểm tra backpressure/reject/drop theo contract.

### Bước 6 — Kiểm tra branch isolation

Làm chậm riêng từng nhánh và quan sát nhánh còn lại. Xác minh coupling hoặc isolation đúng thiết kế.

### Bước 7 — Kiểm tra recovery

Giải phóng consumer, drain backlog và đối chiếu ID, ordering, retry, duplicate.

### Bước 8 — Mở rộng sang load/stress/soak

Dùng workload và payload gần production; đo throughput, latency, memory và queue age.

### Bước 9 — Failure injection

Mô phỏng timeout, restart, network partition và sink failure trong môi trường kiểm thử.

### Bước 10 — Lưu bằng chứng

Lưu test result, metric snapshot, event timeline, configuration và seed để regression test có thể tái tạo.
## 21. Checklist trước khi chấp nhận pipeline

1. **Topology:** source, branch, queue và sink có được mô tả rõ?
2. **Capacity:** mỗi buffer có giới hạn object và byte?
3. **Rate mismatch:** test đã chạy với source nhanh hơn consumer?
4. **Slow branch:** đã làm chậm riêng từng nhánh?
5. **Full buffer:** đã xác minh chính xác overflow policy?
6. **Backpressure:** source có pause/block/reduce rate đúng contract?
7. **Branch policy:** coupled hay independent đã được kiểm tra?
8. **Loss:** mọi record accepted có trạng thái cuối xác định?
9. **Duplicate:** retry/replay có idempotent?
10. **Ordering:** thứ tự được kiểm tra tại đúng boundary?
11. **Concurrency:** số task in-flight không vượt giới hạn?
12. **Cancellation:** producer/consumer dừng an toàn khi shutdown?
13. **Recovery:** queue drain sau khi downstream phục hồi?
14. **Demand:** Reactive Streams không phát vượt request(n)?
15. **Metrics:** queue depth, bytes, age, blocked, rejected và dropped được quan sát?
16. **Load:** throughput và latency đạt mục tiêu ở tải dự kiến?
17. **Stress:** hệ thống có hành vi xác định khi vượt capacity?
18. **Soak:** không có backlog hoặc memory leak tăng kéo dài?
19. **Failure injection:** timeout, restart và network fault đã được thử?
20. **Reproducibility:** test không phụ thuộc sleep hoặc lịch chạy tình cờ?

Kiểm thử nguồn nhanh, nhánh chậm và buffer đầy phải chứng minh được contract của pipeline khi producer và consumer mất cân bằng. Queue hữu hạn cần có overflow policy rõ; fork nhiều nhánh cần xác định backpressure được ghép hay cô lập; test concurrency cần điều khiển bằng latch/barrier thay vì dựa vào sleep. Kết quả phải được đánh giá qua loss, duplicate, ordering, queue depth, queue age, in-flight count và khả năng recovery. Khi các invariant này được kiểm tra ở unit, integration, load và failure-injection levels, ta mới có cơ sở tin rằng dataflow hoạt động đúng khi tải tăng và một nhánh trở thành bottleneck.
