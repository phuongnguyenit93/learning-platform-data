# Kiểm thử ranh giới hữu hạn, luồng rỗng và dữ liệu rất lớn

## Mục tiêu học tập

Sau bài này, người học có thể:

- Phân biệt luồng hữu hạn, luồng rỗng, dữ liệu vắng mặt và luồng kết thúc do lỗi.
- Xây dựng test matrix cho cardinality 0, 1, đúng giới hạn và vượt giới hạn.
- Kiểm tra batch, chunk, page, partition và window tại các điểm ranh giới.
- Phát hiện lỗi off-by-one, mất phần tử cuối, phát trùng và bỏ sót phần tử.
- Kiểm tra overflow khi tính count, offset, sequence và aggregate.
- Thiết kế test dữ liệu lớn mà không materialize toàn bộ dữ liệu trong heap.
- Đo và kiểm soát memory, queue, in-flight item và backpressure.
- Kiểm tra hành vi của publisher khi nguồn rỗng và khi kết thúc bình thường.
- Dùng property-based và metamorphic testing để kiểm tra pipeline với nhiều kích thước dữ liệu.
- Phân biệt kiểm thử correctness, khả năng chịu tải và benchmark hiệu năng.

Trong **Dataflow Programming**, một pipeline thường được mô tả như luồng các phần tử đi qua source, transformation, aggregation và sink. Các lỗi khó phát hiện thường xuất hiện ở ranh giới: source không có phần tử, chỉ có một phần tử, batch vừa khít, batch cuối còn một phần tử, dữ liệu vượt giới hạn, hoặc lượng dữ liệu lớn hơn nhiều so với bộ nhớ.

Một pipeline xử lý đúng với 100 record chưa chắc đúng với 100 triệu record. Code có thể vô tình giữ toàn bộ dữ liệu trong một list, dùng int cho bộ đếm, quên flush batch cuối hoặc giả định publisher luôn phát ít nhất một item. Khi scale lên, những giả định đó biến thành lỗi mất dữ liệu, duplicate, overflow, memory pressure hoặc pipeline không kết thúc.

Bài này tập trung vào ba nhóm kiểm thử:

1. **Boundary correctness:** xác minh hành vi tại 0, 1, giới hạn, ngay dưới và ngay trên giới hạn.
2. **Finite/empty semantics:** xác minh cách pipeline biểu diễn nguồn rỗng, kết thúc bình thường và lỗi.
3. **Large-data behavior:** xác minh memory, buffering, backpressure, partitioning và khả năng xử lý dữ liệu lớn theo cách streaming.

## 1. Phân biệt empty, null, absent và error

Các trạng thái sau có ý nghĩa khác nhau:

| Trạng thái | Ý nghĩa | Cách biểu diễn thường gặp |
| --- | --- | --- |
| Empty collection/stream | Có nguồn hợp lệ nhưng không có item | `List.of()`, stream hoàn tất mà không phát item |
| Null value | Giá trị không được cung cấp hoặc biểu diễn sai contract | `null` |
| Absent/optional | Kết quả hợp lệ nhưng không có giá trị | `Optional.empty()` hoặc kiểu Result |
| Error | Không thể tạo kết quả theo contract | Exception, `onError` |
| Filtered to empty | Có input nhưng transformation loại bỏ hết | Output stream rỗng |
| Incomplete/pending | Chưa có kết quả, nguồn vẫn đang hoạt động | Future chưa hoàn tất hoặc subscription chưa terminal |

Không nên gộp tất cả thành null hoặc empty list. Ví dụ, “không tìm thấy customer” có thể là Optional.empty; “database không truy cập được” là error; “query hợp lệ nhưng không có row” là empty result.

### 1.1. Luồng rỗng vẫn là một luồng hợp lệ

Một finite stream rỗng có thể hoàn tất bình thường mà không phát onNext:

```text
onSubscribe(subscription)
onComplete()
```

Không có item không có nghĩa pipeline bị treo hoặc thiếu subscription. Với Flow/Reactive Streams, subscriber vẫn phải nhận onSubscribe và sau đó có thể nhận terminal signal.

### 1.2. Không dùng null làm item

Reactive Streams protocol không cho phép phát null qua onNext. Với Java collection hoặc API nội bộ, null cũng thường làm contract mơ hồ. Dùng Optional, record có trạng thái hoặc kiểu kết quả phân biệt rõ.

### 1.3. Empty không đồng nghĩa với zero

Một aggregate trên nguồn rỗng có thể có identity value:

- sum rỗng thường bằng 0.
- count rỗng bằng 0.
- min/max rỗng không có giá trị nếu không định nghĩa default.
- average rỗng không có giá trị số học hợp lệ.

Test phải xác định semantics của từng phép tổng hợp thay vì mặc định tất cả đều trả 0.

## 2. Test matrix cho cardinality và giới hạn

Với một giới hạn N, tối thiểu nên kiểm tra:

| Số phần tử | Mục tiêu |
| --- | --- |
| 0 | Empty input, không phát item, kết thúc đúng |
| 1 | Phần tử đơn lẻ, không bỏ sót |
| N-1 | Ngay dưới giới hạn |
| N | Vừa đúng giới hạn |
| N+1 | Vượt giới hạn đúng một phần tử |
| 2N-1 | Hai batch, batch cuối thiếu một |
| 2N | Hai batch đầy đủ |
| 2N+1 | Hai batch đầy và batch cuối một phần tử |

Nếu N có thể bằng 1, 0 hoặc giá trị rất lớn, kiểm tra riêng contract đầu vào. Batch size bằng 0 hoặc âm thường phải bị từ chối sớm.

### 2.1. Batch boundary

Với batch size B, test các kích thước:

\[
0,\ 1,\ B-1,\ B,\ B+1,\ 2B-1,\ 2B,\ 2B+1
\]

Các trường hợp này phát hiện:

- Batch cuối không được flush.
- Phần tử ở vị trí B bị bỏ qua hoặc lặp.
- Batch rỗng được phát không cần thiết.
- Off-by-one khi cập nhật index.
- Lỗi khi input chia hết cho B.

### 2.2. Page boundary

Với page size P, kiểm tra:

- Tổng record bằng 0.
- Tổng record nhỏ hơn P.
- Tổng record đúng P.
- Tổng record P+1.
- Nhiều page và page cuối ngắn.
- Page token/offset ở đầu, giữa và cuối.
- Record mới xuất hiện giữa hai lần đọc nếu nguồn không có snapshot consistency.

Nếu dùng offset pagination, phải kiểm tra overflow khi tính page * pageSize và sự dịch chuyển dữ liệu giữa các trang. Với dữ liệu thay đổi liên tục, cursor/keyset pagination thường có semantics ổn định hơn offset.

### 2.3. Partition boundary

Kiểm tra:

- Số record ít hơn số partition.
- Số record bằng số partition.
- Một partition nhận toàn bộ record do skew.
- Partition rỗng.
- Partition cuối chỉ có một record.
- Thay đổi số partition nhưng kết quả logic vẫn đúng.

### 2.4. Window boundary

Với window thời gian [start, end), kiểm tra event đúng tại:

- start: thường được tính vào window.
- end: thường thuộc window kế tiếp.
- ngay trước end.
- event đến muộn sau watermark.
- timestamp bằng nhau.
- timestamp ngoài phạm vi hoặc sai timezone.

Phải ghi rõ window là inclusive/exclusive theo contract. Không suy luận chỉ từ tên operator.

## 3. Kiểm thử nguồn hữu hạn và luồng rỗng

### 3.1. Empty source

Test nguồn rỗng cần xác minh:

- Không có onNext.
- Có onSubscribe nếu là Publisher.
- Có onComplete nếu nguồn kết thúc bình thường.
- Không phát onError nếu empty là trường hợp hợp lệ.
- Không tạo batch rỗng ở sink nếu contract không yêu cầu.
- Aggregate trả đúng identity/empty result.

### 3.2. Empty sau filter

Nguồn có item nhưng filter loại hết khác với nguồn ban đầu rỗng về nguyên nhân, nhưng downstream có thể nhận cùng một empty stream. Nếu metric nghiệp vụ cần phân biệt, ghi nhận count đầu vào và count sau filter.

### 3.3. Một phần tử

Một item là trường hợp quan trọng vì nhiều lỗi chỉ xuất hiện khi code giả định có ít nhất hai phần tử:

- Lấy phần tử đầu và cuối.
- So sánh cặp.
- Tính delta giữa hai event.
- Chia dữ liệu thành nhiều chunk.
- Khởi tạo accumulator từ phần tử đầu.

Test singleton để bảo đảm không truy cập index 1, không tạo chunk rỗng thừa và không làm mất item duy nhất.

### 3.4. Completion và flush cuối

Với batch/window operator, onComplete có thể là thời điểm cần flush batch cuối chưa đủ kích thước. Test:

- Batch đầy được phát trước completion.
- Batch cuối không rỗng được flush đúng một lần.
- Không phát batch rỗng sau batch đầy cuối cùng.
- Completion chỉ được phát sau khi output cuối đã được gửi theo contract.
- Lỗi không bị biến thành completion bình thường.

### 3.5. Empty future và empty stream khác nhau

CompletableFuture đã hoàn tất với một collection rỗng là một future có kết quả bình thường. Publisher rỗng là một stream không có item và phát terminal signal. Future chưa hoàn tất là trạng thái pending, không phải empty.

## 4. Kiểm tra batch, chunk và page

Một thuật toán chunk cần bảo đảm:

1. Mỗi input xuất hiện đúng một lần trong output.
2. Thứ tự phần tử được giữ nếu contract yêu cầu.
3. Không chunk nào vượt batch size.
4. Không có chunk rỗng.
5. Tổng số output bằng tổng input.
6. Batch cuối được phát khi source hoàn tất.

Với N input và batch size B > 0:

\[
chunkCount=\left\lceil\frac{N}{B}\right\rceil
\]

Với N = 0, chunkCount = 0.

### 4.1. Không để phép tính index overflow

Biểu thức `start + batchSize` có thể overflow int trong một số trường hợp biên. Dùng phép tính dựa trên phần còn lại:

```java
int remaining = input.size() - start;
int length = Math.min(batchSize, remaining);
int end = start + length;
```

Với page/offset có thể vượt int, dùng long và kiểm tra overflow bằng Math.addExact/Math.multiplyExact.

### 4.2. Kiểm thử tính đầy đủ và không trùng

Không chỉ kiểm tra số chunk. Một implementation có thể trả đúng số chunk nhưng lặp một record và bỏ một record khác. So sánh toàn bộ sequence hoặc multiset theo identity của record.

Nếu input có duplicate hợp lệ, dùng record ID hoặc occurrence index để phân biệt hai phần tử giống giá trị.

### 4.3. Kiểm thử tính thứ tự

Nếu pipeline yêu cầu ordering:

- Sequence output phải giữ đúng thứ tự input.
- Chunk thứ i phải đứng trước chunk i+1.
- Merge phải khôi phục sequence theo offset/sequence number.

Nếu contract không yêu cầu ordering toàn cục, test theo partition/key và kiểm tra tập kết quả thay vì assert thứ tự ngẫu nhiên.

## 5. Kiểm thử dữ liệu lớn và giới hạn bộ nhớ

Dữ liệu lớn cần được xử lý theo cách không giữ toàn bộ input và output trong heap nếu không cần thiết.

### 5.1. Materialization và streaming

Materialization:

```java
List<Record> all = source.collect(Collectors.toList());
process(all);
```

Streaming:

```java
source.forEach(this::processOne);
```

Materialization dễ dùng cho dữ liệu nhỏ và test logic, nhưng memory tăng theo tổng số record. Streaming xử lý từng phần tử hoặc từng batch và có thể giữ memory gần như bị giới hạn bởi buffer, batch và in-flight operations.

### 5.2. Ước lượng memory

Một mô hình đơn giản:

\[
M \approx S \times (Q + I + B) + O
\]

Trong đó:

- S là kích thước trung bình của một item trong memory.
- Q là số item trong queue/buffer.
- I là số item đang xử lý.
- B là số item giữ trong batch.
- O là overhead của object, reference, collection và runtime.

Đây chỉ là ước lượng. Object graph, String encoding, alignment, copy, compression và GC làm memory thực tế khác đáng kể. Hãy đo heap/allocation thay vì dùng công thức như cam kết chính xác.

### 5.3. Bounded memory là thuộc tính cần kiểm thử

Với một giới hạn queue Q và batch B, test nên xác minh số item pending không tăng không giới hạn khi consumer chậm. Tạo source nhanh, consumer chậm có điều khiển, rồi quan sát:

- queue depth.
- số item in-flight.
- số request/demand còn lại.
- thời gian producer bị block hoặc pause.
- overflow/drop/reject.
- heap và allocation.

### 5.4. Không dùng collect trong test tải lớn

Nếu test tạo hàng triệu record rồi collect vào list để assert, test đang kiểm tra cả khả năng chứa toàn bộ dữ liệu của JVM chứ không chỉ pipeline. Với large-data test, dùng counter, checksum, digest hoặc sink ghi tuần tự để xác minh kết quả mà không giữ toàn bộ record.

### 5.5. Chọn kích thước dữ liệu

Nên có nhiều cấp:

- Small: đủ để kiểm tra logic và debug.
- Medium: đủ để tạo nhiều partition/batch.
- Large: đủ để kích hoạt spill, queue pressure hoặc GC behavior.
- Stress: tăng tốc độ, thời gian và concurrency trong giới hạn môi trường test.

Kích thước phải dựa trên tài nguyên CI/cluster và mục tiêu kiểm thử. Không chọn một con số lớn tùy ý rồi làm test mất ổn định.

## 6. Overflow của count, offset và aggregate

Dữ liệu lớn có thể làm tràn các phép tính dù collection hiện tại vẫn xử lý được.

### 6.1. int và long

int có giới hạn nhỏ hơn long. Dùng int cho record count, byte offset hoặc sequence toàn cục có thể tràn trong hệ thống chạy lâu.

```java
int count = Integer.MAX_VALUE;
count++; // Tràn về giá trị âm
```

### 6.2. Math.addExact và multiplyExact

Khi overflow phải được phát hiện:

```java
long nextOffset = Math.addExact(currentOffset, pageSize);
long bytePosition = Math.multiplyExact(recordIndex, bytesPerRecord);
```

Math.addExact/ multiplyExact ném ArithmeticException khi kết quả không biểu diễn được trong kiểu số.

### 6.3. BigInteger cho tổng không có giới hạn long

Nếu tổng có thể vượt Long.MAX_VALUE và cần kết quả chính xác, dùng BigInteger:

```java
BigInteger total = values.stream()
    .map(BigInteger::valueOf)
    .reduce(BigInteger.ZERO, BigInteger::add);
```

Trong pipeline rất lớn, cần cân nhắc chi phí object và phép toán BigInteger. Nếu domain có giới hạn hợp lý, kiểm tra range và từ chối giá trị vượt giới hạn có thể phù hợp hơn.

### 6.4. Floating-point aggregation

Phép cộng floating-point không associative tuyệt đối:

\[
(a+b)+c \neq a+(b+c)
\]

do sai số làm tròn. Khi parallel aggregation thay đổi thứ tự kết hợp, kết quả có thể sai khác nhỏ. Test nên dùng tolerance phù hợp hoặc kiểu số thập phân/đơn vị nguyên nếu nghiệp vụ cần chính xác.

## 7. Kiểm thử partitioning, skew và phân phối dữ liệu

Large data thường được chia thành partition. Test nên kiểm tra cả tổng số record lẫn phân bố.

### 7.1. Empty partition

Partition rỗng không được làm task lỗi nếu empty là hợp lệ. Aggregator cần trả identity value hoặc empty result theo contract.

### 7.2. Một partition rất lớn

Tạo một key/partition chiếm phần lớn dữ liệu để kiểm tra skew. Xác minh pipeline không giả định mọi partition có kích thước bằng nhau và task cuối không kéo dài vô hạn.

### 7.3. Thay đổi số partition

Chạy cùng dữ liệu với 1, 2, nhiều partition và kiểm tra kết quả logic tương đương. Nếu phép toán phụ thuộc thứ tự hoặc floating-point, xác định tolerance/ordering contract.

### 7.4. Duplicate và missing record

Tạo input có ID duy nhất, sau khi xử lý so sánh:

- input ID set/multiset.
- output ID set/multiset.
- duplicate count.
- missing count.
- rejected/dropped count theo policy.

Không chỉ so sánh tổng count vì một record lặp và một record mất có thể triệt tiêu về số lượng.

### 7.5. Chunk retry

Nếu một batch bị retry, xác minh sink idempotent theo batch ID hoặc record ID. Batch cuối nhỏ hơn batch size cũng phải có identity ổn định để retry không tạo duplicate.

## 8. Property-based và metamorphic testing

Boundary test cố định rất quan trọng, nhưng không thể liệt kê mọi kích thước và nội dung dữ liệu. Property-based testing tạo nhiều input để kiểm tra invariant.

### 8.1. Property của chunking

Với mọi list L và batch size B > 0:

- Flatten(chunks(L, B)) bằng L.
- Mỗi chunk có size trong [1, B].
- Số chunk bằng ceil(L.size / B).
- Empty list tạo zero chunk.
- Thứ tự được giữ nguyên.

### 8.2. Property của aggregation

Với phép sum trên số nguyên không overflow:

- Tổng sau khi partition rồi merge bằng tổng tuần tự.
- Thay đổi số partition không đổi kết quả.
- Hoán vị input không đổi kết quả nếu phép toán commutative.

### 8.3. Metamorphic relation

Metamorphic test so sánh các cách chạy tương đương:

- Xử lý toàn bộ input một lần so với xử lý thành chunk rồi merge.
- Một partition so với nhiều partition.
- Sequential execution so với parallel execution.
- Batch size B so với batch size khác.
- Source có thêm record bị filter loại bỏ so với source ban đầu.

Kết quả phải tương đương theo semantics đã định nghĩa.

### 8.4. Deterministic data generator

Dùng seed cố định để sinh record có thể tái hiện. Ghi seed, kích thước, partition count, batch size và key distribution khi failure. Không dựa vào random không lưu seed.

## 9. Kiểm thử Reactive Streams với nguồn rỗng và nguồn lớn

### 9.1. Empty publisher

Một Publisher hữu hạn rỗng phải:

- Gọi onSubscribe.
- Không gọi onNext.
- Gọi onComplete đúng một lần nếu hoàn tất bình thường.
- Không giữ subscription/resource sau terminal signal.

Nếu nguồn lỗi trong lúc khởi tạo, contract có thể phát onSubscribe rồi onError. Không biến lỗi thành empty completion trừ khi nghiệp vụ yêu cầu fallback rõ ràng.

### 9.2. Demand nhỏ

Yêu cầu một item mỗi lần để kiểm tra publisher không phát vượt demand. Sau khi nhận item cuối, subscriber có thể không request thêm; publisher vẫn cần gửi terminal signal khi nguồn đã kết thúc theo protocol.

### 9.3. Slow subscriber

Tạo subscriber xử lý chậm bằng latch hoặc controlled executor, không dùng sleep để đoán thứ tự. Xác minh bounded buffer, submit blocking hoặc overflow policy đúng.

### 9.4. Cancellation ở ranh giới

Cancel:

- Trước item đầu tiên.
- Sau item đầu tiên.
- Đúng sau batch đầy.
- Trong khi batch cuối đang được xử lý.
- Sau khi source đã hoàn tất.

Kiểm tra không có item sau cancellation được xử lý theo contract, buffer được giải phóng và side effect đang chạy có policy riêng.

### 9.5. Terminal signal và flush

Kiểm tra onComplete không phát trước batch cuối cần flush. Không phát onNext sau onComplete hoặc onError. Nếu source error, xác định batch đang buffer được drop, flush hoặc lưu lại theo policy.

## 10. Java 17: kiểm thử batch boundary

Ví dụ dùng JUnit 5 để kiểm tra empty, singleton, vừa khít và batch cuối không đủ kích thước:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.ArrayList;
import java.util.List;
import org.junit.jupiter.api.Test;

class ChunkingTest {
    static <T> List<List<T>> chunks(List<T> input, int batchSize) {
        if (batchSize <= 0) {
            throw new IllegalArgumentException("batchSize must be positive");
        }

        List<List<T>> result = new ArrayList<>();
        int start = 0;
        while (start < input.size()) {
            int remaining = input.size() - start;
            int length = Math.min(batchSize, remaining);
            int end = start + length;
            result.add(List.copyOf(input.subList(start, end)));
            start = end;
        }
        return List.copyOf(result);
    }

    @Test
    void emptyInputProducesNoChunks() {
        assertEquals(List.of(), chunks(List.of(), 3));
    }

    @Test
    void singletonProducesOneSingleItemChunk() {
        assertEquals(List.of(List.of(7)), chunks(List.of(7), 3));
    }

    @Test
    void exactMultipleProducesFullChunks() {
        assertEquals(
            List.of(List.of(1, 2), List.of(3, 4)),
            chunks(List.of(1, 2, 3, 4), 2)
        );
    }

    @Test
    void finalPartialChunkIsPreserved() {
        assertEquals(
            List.of(List.of(1, 2), List.of(3, 4), List.of(5)),
            chunks(List.of(1, 2, 3, 4, 5), 2)
        );
    }

    @Test
    void invalidBatchSizeIsRejected() {
        assertThrows(
            IllegalArgumentException.class,
            () -> chunks(List.of(1), 0)
        );
    }
}
```

Chạy trong project đã cấu hình JUnit 5:

```bash
mvn test -Dtest=ChunkingTest
```

Các test này kiểm tra logic chunk trên input nhỏ. Chúng không chứng minh implementation streaming giữ memory hữu hạn; phần đó cần test với source lớn và quan sát resource.

## 11. Java 17: xử lý file lớn theo batch với memory hữu hạn

Ví dụ dưới đây đọc file theo stream, tạo từng batch giới hạn và gửi batch đến sink. Nó không tạo list chứa toàn bộ file:

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.atomic.AtomicLong;
import java.util.stream.Stream;

public class BoundedFilePipeline {
    private static final int BATCH_SIZE = 500;

    interface BatchSink {
        void write(List<String> batch) throws IOException;
    }

    static long process(Path path, BatchSink sink) throws IOException {
        AtomicLong processed = new AtomicLong();

        try (Stream<String> lines = Files.lines(path)) {
            var iterator = lines.iterator();

            while (iterator.hasNext()) {
                List<String> batch = new ArrayList<>(BATCH_SIZE);
                while (batch.size() < BATCH_SIZE && iterator.hasNext()) {
                    batch.add(iterator.next());
                }

                List<String> immutableBatch = List.copyOf(batch);
                sink.write(immutableBatch);
                processed.updateAndGet(
                    current -> Math.addExact(current, immutableBatch.size())
                );
            }
        }

        return processed.get();
    }
}
```

Các điểm cần kiểm thử:

- File rỗng trả count 0 và không gọi sink.
- File có 1 dòng tạo một batch một phần tử.
- File có đúng 500 dòng tạo một batch đầy.
- File có 501 dòng tạo batch 500 và batch cuối 1.
- Sink lỗi ở batch giữa phải được truyền thành lỗi; không báo pipeline thành công.
- Stream file luôn được đóng khi thành công hoặc lỗi.
- Số batch và processed count khớp với input.

Memory của ví dụ bị giới hạn gần với một batch cộng buffer nội bộ của file stream và object overhead. Nếu sink tự giữ tất cả batch vào một list, giới hạn memory bị phá ở phía sink; test phải quan sát toàn bộ pipeline chứ không chỉ source.

## 12. Java 17: kiểm tra overflow và offset

```java
public class BoundaryArithmetic {
    static long nextOffset(long current, long pageSize) {
        if (current < 0 || pageSize <= 0) {
            throw new IllegalArgumentException("Invalid pagination values");
        }
        return Math.addExact(current, pageSize);
    }

    static long pageOffset(long pageNumber, long pageSize) {
        if (pageNumber < 0 || pageSize <= 0) {
            throw new IllegalArgumentException("Invalid page values");
        }
        return Math.multiplyExact(pageNumber, pageSize);
    }

    public static void main(String[] args) {
        System.out.println(nextOffset(100, 50)); // 150
        System.out.println(pageOffset(3, 50));  // 150

        try {
            nextOffset(Long.MAX_VALUE - 2, 10);
        } catch (ArithmeticException error) {
            System.out.println("Offset overflow detected");
        }
    }
}
```

Không nên để overflow âm thầm biến offset lớn thành số âm hoặc quay về đầu dữ liệu. Nếu domain cho phép giá trị lớn hơn long, dùng BigInteger hoặc một representation phù hợp; nếu không, từ chối sớm và báo lỗi có cấu trúc.

## 13. Kiểm thử large-data và backpressure

### 13.1. Không chỉ tăng số lượng record

Dữ liệu lớn có thể tạo áp lực theo nhiều chiều:

- Nhiều record nhỏ.
- Ít record nhưng payload rất lớn.
- Nhiều key khác nhau.
- Một key chiếm phần lớn dữ liệu.
- Record đến theo burst.
- Consumer chậm hoặc sink tạm ngừng.

Mỗi hình dạng dữ liệu có thể tạo bottleneck khác nhau.

### 13.2. Test bounded in-flight

Nếu pipeline giới hạn tối đa C operation đang chạy, theo dõi active count và xác minh:

\[
0 \leq active \leq C
\]

Tạo source nhanh hơn consumer để kiểm tra queue không vượt capacity. Khi đầy, xác minh pause, block, reject hoặc drop đúng policy.

### 13.3. Test backpressure theo từng boundary

Một pipeline có thể có nhiều queue:

```mermaid
flowchart LR
    SRC["Source"] --> Q1["Ingress buffer"]
    Q1 --> OP1["Transform"]
    OP1 --> Q2["Async boundary"]
    Q2 --> OP2["Aggregate"]
    OP2 --> Q3["Sink buffer"]
    Q3 --> SINK["Sink"]
```

Chỉ kiểm tra buffer đầu vào không đủ. Một async operator có thể tạo queue nội bộ không giới hạn. Cần đo tổng in-flight và capacity ở từng boundary.

### 13.4. Test slow sink

Dùng sink có thể chặn theo latch để kiểm soát thời điểm tiếp tục. Xác minh source giảm tốc, queue không tăng quá giới hạn và timeout/cancellation hoạt động.

### 13.5. Test sink failure

Sink có thể fail:

- Trước khi ghi batch.
- Sau khi ghi một phần batch.
- Sau khi commit nhưng trước acknowledgement.

Kiểm tra retry có tạo duplicate không, batch ID có ổn định không và pipeline có thể reconcile unknown outcome không.

## 14. Đọc metric và tìm lỗi ở quy mô lớn

| Metric | Dấu hiệu cần xem |
| --- | --- |
| input_records_total | Tổng record source đã nhận |
| output_records_total | Tổng record sink đã ghi |
| dropped_records_total | Record bị drop theo policy |
| duplicate_records_total | Record được xử lý lặp |
| batch_size | Kích thước batch thực tế |
| partial_batch_total | Số batch cuối/partial |
| queue_depth | Backlog hiện tại |
| in_flight | Operation đang chạy |
| buffer_bytes | Memory payload đang giữ |
| processing_duration | Thời gian xử lý batch/item |
| sink_latency | Latency ghi output |
| backpressured_time | Thời gian upstream bị điều tiết |
| spill_bytes | Dữ liệu spill xuống disk |
| gc_pause | Thời gian JVM dừng do GC |
| partition_input_size | Phân bố dữ liệu giữa partition |

Không đưa record ID, user ID hoặc key có cardinality cao vào metric label. Dùng trace/log có kiểm soát để điều tra từng batch/partition.

### 14.1. Đối chiếu conservation

Với pipeline không drop và không duplicate:

\[
inputCount = outputCount
\]

Nếu có filter:

\[
inputCount = outputCount + filteredCount
\]

Nếu có drop/reject:

\[
inputCount = outputCount + filteredCount + droppedCount + rejectedCount
\]

Các phương trình này cần tính theo cùng phạm vi và cùng thời điểm. Với pipeline bất đồng bộ, chờ tất cả in-flight work hoàn tất trước khi đối chiếu.

## 15. Lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Không test empty input | NPE, không completion hoặc output sai | Test 0 item và terminal signal |
| Gộp null với empty | Mất nghĩa nghiệp vụ | Dùng Optional/Result và contract rõ |
| Chỉ test batch vừa khít | Bỏ sót batch cuối | Test B-1, B, B+1 và 2B+1 |
| Quên flush batch cuối | Mất record cuối | Flush khi completion và test partial batch |
| Phát batch rỗng | Sink xử lý thừa hoặc lỗi | Chỉ emit batch có item |
| Dùng int cho global offset/count | Overflow | Dùng long, addExact hoặc BigInteger |
| Dùng collect với dữ liệu lớn | Driver/heap OOM | Streaming, bounded batch và aggregate |
| Queue vô hạn | Memory tăng không giới hạn | Bounded buffer và overflow policy |
| Chỉ kiểm tra tổng count | Duplicate và missing có thể triệt tiêu | So sánh ID/multiset/checksum |
| Giả định partition cân bằng | Straggler do skew | Test key distribution và hot partition |
| Không đóng file stream | Rò rỉ file descriptor | try-with-resources |
| Test chỉ source, không test sink | Sink có thể materialize toàn bộ dữ liệu | Đo end-to-end memory và in-flight |
| Dùng sleep để làm consumer chậm | Test flaky | Latch hoặc controlled executor |
| Không test retry batch | Duplicate write | Stable batch ID và idempotent sink |
| Benchmark bằng test unit | Kết quả nhiễu và không đại diện | JMH/load test riêng |

## 16. Quy trình kiểm thử boundary và large data

1. **Đọc contract:** xác định empty, null, absent, error và completion semantics.
2. **Chọn các giới hạn:** batch size, page size, partition count, window boundary và numeric range.
3. **Lập test matrix:** 0, 1, N-1, N, N+1, 2N-1, 2N, 2N+1.
4. **Kiểm tra empty:** không item, completion, identity aggregate và resource cleanup.
5. **Kiểm tra partial cuối:** batch/window/page cuối được flush đúng một lần.
6. **Kiểm tra đầy đủ:** không missing, duplicate hoặc reorder ngoài contract.
7. **Kiểm tra số học:** count, offset, sequence, multiplication và aggregate overflow.
8. **Kiểm tra partition:** rỗng, lệch, một partition nóng và nhiều partition.
9. **Kiểm tra streaming:** không materialize toàn bộ input/output.
10. **Kiểm tra memory:** queue, batch, in-flight, byte budget và GC.
11. **Kiểm tra backpressure:** slow consumer, full buffer, reject/drop/spill.
12. **Kiểm tra failure:** sink partial commit, retry, cancellation và unknown outcome.
13. **Chạy property/metamorphic tests:** thay batch size, partition count và thứ tự input.
14. **Benchmark riêng:** throughput, p95/p99 latency, memory và spill trên workload đại diện.

## 17. Bài tập thực hành

### Bài 1: batch boundary

Batch size B = 4. Kiểm tra input có 0, 1, 3, 4, 5, 7, 8 và 9 item.

1. Mỗi input tạo bao nhiêu batch?
2. Trường hợp nào có batch cuối partial?
3. Vì sao cần test 8 và 9 cùng lúc?

### Bài 2: empty semantics

Một source query hợp lệ nhưng không có row; một source khác không kết nối được database.

1. Hai trường hợp có cùng là empty không?
2. Nên biểu diễn kết quả nào bằng empty stream?
3. Trường hợp nào phải là error?

### Bài 3: final flush

Batch operator có batch size 100 nhận 237 record rồi source complete.

1. Bao nhiêu batch đầy được phát?
2. Batch cuối có bao nhiêu record?
3. Điều gì xảy ra nếu onComplete không flush batch cuối?

### Bài 4: overflow

Page offset được tính bằng pageNumber * pageSize với kiểu int.

1. Rủi ro khi pageNumber lớn là gì?
2. Dùng API nào để phát hiện overflow?
3. Khi nào nên dùng BigInteger?

### Bài 5: large-data memory

Pipeline giữ 10.000 item trong queue, 500 item đang xử lý và batch size 200. Kích thước trung bình mỗi item trong heap là 2 KB.

1. Ước lượng payload memory theo mô hình đơn giản.
2. Vì sao memory thực tế lớn hơn?
3. Nêu hai cách giảm memory.

### Bài 6: conservation

Source nhận 10.000 record; filter loại 1.000; sink ghi 8.990; drop counter là 10.

1. Conservation equation có đúng không?
2. Nếu sink ghi 8.980 thì cần điều tra gì?
3. Vì sao chỉ xem output count chưa đủ?

### Bài 7: partition skew

Một partition chứa 60% dữ liệu còn các partition khác gần như rỗng.

1. Dấu hiệu runtime nào có thể xuất hiện?
2. Cần kiểm thử phân bố key như thế nào?
3. Nêu hai cách xử lý skew.

### Bài 8: reactive empty publisher

Publisher có zero item và hoàn tất bình thường.

1. Subscriber phải nhận signal nào?
2. Có onNext không?
3. Vì sao empty completion khác pending subscription?

### Đáp án tham khảo

- **Bài 1:** Số batch lần lượt là 0, 1, 1, 1, 2, 2, 2, 3. Batch cuối partial ở 1, 3, 5, 7 và 9 item. 8 kiểm tra chia hết; 9 kiểm tra thêm một item sau hai batch đầy.
- **Bài 2:** Không. Query không có row là empty result hợp lệ; database không kết nối được là error. Dùng empty stream cho trường hợp không có row; báo error cho lỗi kết nối.
- **Bài 3:** Hai batch đầy 100 và một batch cuối 37. Nếu không flush, 37 record cuối bị mất dù source đã complete.
- **Bài 4:** Phép nhân int có thể overflow và tạo offset âm/sai. Dùng long với Math.multiplyExact. Dùng BigInteger khi domain thực sự cần giá trị vượt Long.MAX_VALUE.
- **Bài 5:** Tổng item đang giữ là 10.700; payload xấp xỉ 10.700 × 2 KB = 21.400 KB, khoảng 20,9 MiB theo 1 MiB = 1.024 KiB. Memory thực tế lớn hơn do object header, reference, collection, buffer, allocator và các bản copy. Giảm queue/batch, giới hạn in-flight, xử lý streaming hoặc dùng payload representation gọn hơn.
- **Bài 6:** 10.000 = 8.990 + 1.000 + 10, đúng. Nếu sink ghi 8.980, còn thiếu 10 record cần điều tra pending, reject, failure hoặc metric không cùng thời điểm. Chỉ output count không phát hiện record duplicate bù cho record missing.
- **Bài 7:** Một task straggler, stage kéo dài, CPU/network/disk imbalance. Tạo test key skew và partition-size histogram. Có thể salting hot key, pre-aggregate hoặc đổi partition strategy.
- **Bài 8:** onSubscribe rồi onComplete; không có onNext. Empty completion là terminal success; pending subscription chưa có terminal signal và có thể còn item đến sau.

## Tổng kết

Kiểm thử ranh giới phải bao gồm empty, singleton, ngay dưới, đúng bằng và vượt giới hạn; với batch/page còn phải kiểm tra nhiều chu kỳ và batch cuối partial. Empty, null, absent, error và pending là các trạng thái khác nhau, cần contract riêng. Luồng hữu hạn phải flush phần cuối và phát terminal signal đúng một lần. Với dữ liệu lớn, không chỉ tăng số record trong test: cần kiểm tra streaming, bounded queue, batch, in-flight, byte budget, partition skew, overflow và sink behavior. Dùng Math.addExact/multiplyExact hoặc BigInteger khi phạm vi số học yêu cầu. Property-based và metamorphic testing giúp so sánh kết quả khi thay batch size, partition count hoặc execution mode. Cuối cùng, đối chiếu input/output/filter/drop/reject theo conservation equation và đo memory/latency trên workload đại diện. Các kiểm tra này giúp phát hiện lỗi off-by-one, mất dữ liệu cuối, duplicate, overflow và memory growth trước khi pipeline chạy ở quy mô production.
