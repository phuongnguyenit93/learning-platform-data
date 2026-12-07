# Giảm sao chép, cấp phát và tuần tự hóa không cần thiết

## Mục tiêu học tập

Sau bài này, người học có thể:

- Nhận diện các điểm copy, allocation và serialization trong một dataflow graph.
- Phân biệt deep copy, shallow copy, reference sharing và view/slice.
- Thiết kế ownership và lifetime cho buffer để tránh copy thừa mà không tạo data race.
- Giảm object allocation, boxing, temporary collection và closure capture trong hot path.
- Dùng batch và buffer reuse để giảm overhead trên từng record.
- Hiểu lợi ích và rủi ro của pooling, direct buffer và off-heap memory.
- Chọn serialization format và schema phù hợp với boundary của pipeline.
- Giảm encode/decode lặp lại và tránh serialization giữa các node cùng process khi không cần.
- Đánh giá trade-off giữa nén, kích thước payload, CPU và latency.
- Dùng Java ByteBuffer để minh họa ghi batch vào buffer có giới hạn.
- Đo allocation, GC, memory bandwidth, serialization time và throughput bằng công cụ phù hợp.

Trong **Dataflow Programming**, dữ liệu thường đi qua nhiều node: source, transform, aggregate, queue, network boundary và sink. Mỗi lần chuyển node có thể tạo object mới, copy payload, encode/decode hoặc chuyển dữ liệu giữa heap và direct memory. Những chi phí nhỏ trên một record có thể trở thành bottleneck lớn khi pipeline xử lý hàng triệu record mỗi giây.

Mục tiêu tối ưu là giảm công việc không tạo thêm giá trị cho kết quả: copy cùng payload nhiều lần, tạo wrapper tạm thời, boxing primitive, serialize rồi deserialize ngay trong cùng process hoặc cấp phát buffer mới cho từng record. Tuy nhiên, bỏ copy không phải lúc nào cũng tốt. Copy đôi khi là cách đơn giản để tách ownership, tránh data race và giải phóng bộ nhớ lớn đúng lúc.

Nguyên tắc xuyên suốt: **đo trước, xác định boundary tốn kém, rồi giảm copy/allocation trong khi giữ rõ ownership, lifetime và semantics của dữ liệu**.

## 1. Chi phí dữ liệu trong một pipeline

Một record có thể trải qua chuỗi:

```mermaid
flowchart LR
    SRC["Source bytes"] --> DEC["Decode"]
    DEC --> OBJ["Objects / transformations"]
    OBJ --> Q["Queue / buffer"]
    Q --> ENC["Encode"]
    ENC --> NET["Network / disk"]
    NET --> DEC2["Decode downstream"]
    DEC2 --> SINK["Sink"]
```

Ở mỗi boundary, runtime có thể thực hiện:

- Allocate object hoặc array.
- Copy field/payload sang representation khác.
- Convert primitive sang wrapper hoặc ngược lại.
- Serialize thành bytes.
- Compress hoặc decompress.
- Copy giữa heap buffer, direct buffer, native buffer và network buffer.
- Giữ reference lâu hơn khiến object không được garbage collect.

### 1.1. Cost model

Tổng thời gian của pipeline có thể bị chi phối bởi nhiều thành phần:

\[
T \approx T_{compute}+T_{allocation}+T_{copy}+T_{serialization}+T_{I/O}+T_{queue}
\]

Đây là mô hình tư duy, không phải công thức cộng chính xác cho pipeline song song vì nhiều chi phí có thể chồng lấp. Khi tối ưu, cần xem cả throughput, tail latency, CPU, allocation rate, GC và queue depth.

### 1.2. Copy nhân lên theo số stage

Nếu một payload 1 KB bị copy qua 8 stage, lượng byte memory traffic có thể lớn hơn nhiều so với kích thước input. Với tốc độ 500.000 record/giây, một lần copy toàn payload 1 KB tương đương khoảng 500 MB/giây payload được chuyển sang vùng đích. Một copy thường phải đọc vùng nguồn và ghi vùng đích, nên memory subsystem xử lý xấp xỉ 1 GB/giây read-plus-write traffic cho riêng thao tác này, chưa tính cache behavior, object overhead và các bản copy khác.

### 1.3. Allocation có chi phí ngoài thời điểm tạo object

Object mới cần memory, zeroing/initialization và theo dõi bởi garbage collector. Nhiều object ngắn hạn làm tăng allocation rate và GC work. Object sống lâu có thể promote sang old generation, làm tăng chi phí quản lý heap.

### 1.4. Serialization không chỉ là CPU

Serialization có thể gồm reflection/schema lookup, object traversal, encode/decode, buffer growth, copy, compression và network transfer. Một format nhỏ hơn chưa chắc nhanh hơn nếu CPU encode/decode quá tốn kém.

## 2. Phân biệt copy, reference và view

| Cách truyền dữ liệu | Có copy payload? | Ownership/lifetime |
| --- | --- | --- |
| Truyền reference object | Không copy object graph ngay lúc truyền | Bên nhận có thể nhìn thấy mutation của bên gửi |
| Shallow copy | Copy container/reference, thường không copy object con | Object con vẫn được chia sẻ |
| Deep copy | Copy object graph theo semantics được định nghĩa | Tách ownership tốt hơn nhưng tốn CPU/memory |
| Array/ByteBuffer slice | Tạo view chia sẻ backing storage | View phụ thuộc lifetime và mutation của buffer gốc |
| Immutable value | Thường chia sẻ reference an toàn | Không cần copy để ngăn mutation nếu thật sự immutable |
| Serialized bytes | Thường tạo representation bytes mới | Tách object graph nhưng tốn encode/decode và buffer |

### 2.1. Reference sharing

Truyền reference trong cùng process không tự copy payload. Nhưng nếu producer tiếp tục sửa object sau khi gửi vào queue, consumer có thể đọc dữ liệu đã thay đổi.

Ví dụ nguy hiểm:

```java
byte[] buffer = new byte[1024];
fill(buffer, firstRecord);
queue.put(buffer);

// Producer reuses the same array before consumer finishes.
fill(buffer, secondRecord);
```

Consumer có thể nhận reference tới cùng array nhưng thấy payload của record thứ hai. Cần chuyển ownership rõ ràng, dùng immutable payload, copy tại boundary hoặc pool có giao thức release/acquire.

### 2.2. Shallow copy không tách object con

Tạo list mới từ list cũ chỉ copy các reference phần tử. Nếu các phần tử mutable, hai list vẫn chia sẻ state.

### 2.3. Deep copy có thể quá đắt

Deep copy hữu ích khi cần snapshot độc lập hoặc chuyển ownership giữa các thành phần không tin cậy. Trong hot path, deep copy toàn object graph có thể tạo lượng allocation và memory traffic lớn. Hãy xác định phần dữ liệu thực sự cần tách.

### 2.4. View và slice

View cho phép nhiều đối tượng truy cập cùng vùng nhớ với position/limit riêng. Điều này giảm copy nhưng tăng trách nhiệm quản lý lifetime và mutation.

Trong Java NIO:

- duplicate() tạo buffer view với position/limit/mark riêng nhưng chia sẻ nội dung.
- slice() tạo view bắt đầu từ vùng remaining của buffer gốc và chia sẻ nội dung.
- asReadOnlyBuffer() tạo view chỉ đọc nhưng vẫn chia sẻ nội dung backing.

Read-only view ngăn ghi qua view đó; nó không ngăn một reference khác sửa backing storage.

### 2.5. Khi nào copy là lựa chọn đúng?

Copy có thể hợp lý khi:

- Consumer cần giữ payload lâu hơn producer buffer lifetime.
- Cần snapshot immutable để fan-out nhiều consumer.
- Buffer pool sẽ tái sử dụng vùng nhớ trước khi consumer hoàn tất.
- Cần cách ly dữ liệu không tin cậy.
- Payload nhỏ và chi phí copy thấp hơn chi phí lock/ownership coordination.

Không nên tối ưu số lần copy bằng mọi giá. So sánh tổng chi phí và độ phức tạp của ownership.

## 3. Ownership và lifetime của buffer

Giảm copy đòi hỏi xác định ai sở hữu buffer tại mỗi thời điểm.

Một mô hình ownership đơn giản:

1. Producer acquire một buffer còn trống.
2. Producer ghi payload.
3. Producer publish buffer cho consumer và chuyển ownership.
4. Consumer đọc/ghi trong phạm vi được phép.
5. Consumer hoàn tất I/O hoặc xử lý.
6. Consumer release buffer về pool.

```mermaid
stateDiagram-v2
    [*] --> Free
    Free --> ProducerOwned: acquire
    ProducerOwned --> ConsumerOwned: publish
    ConsumerOwned --> Free: release
    ProducerOwned --> Free: abort / release
```

### 3.1. Không tái sử dụng quá sớm

Nếu producer trả buffer về pool ngay sau khi gửi asynchronous write, network client có thể chưa đọc xong. Ghi record tiếp theo vào buffer sẽ làm payload đang truyền bị thay đổi.

Chỉ release sau khi completion signal xác nhận consumer đã hoàn tất việc sử dụng buffer.

### 3.2. Fan-out nhiều consumer

Nếu cùng buffer được gửi đến nhiều consumer, không consumer nào được release buffer khi consumer khác còn sử dụng. Cần reference count, lease hoặc copy riêng cho từng consumer tùy thiết kế.

### 3.3. Immutable boundary

Một chiến lược đơn giản là mutable trong phạm vi một stage, sau đó publish immutable payload qua queue. Consumer có thể chia sẻ payload an toàn nếu không ai sửa backing storage.

### 3.4. Thread safety

ByteBuffer không phải cấu trúc thread-safe cho thao tác ghi/đọc đồng thời. duplicate() tạo position/limit riêng nhưng không biến nội dung thành độc lập. Cần synchronization hoặc ownership độc quyền.

### 3.5. Backpressure và buffer lifetime

Khi downstream chậm, buffer đã publish có thể bị giữ lâu hơn dự kiến. Pool có capacity hữu hạn giúp giới hạn memory; khi pool cạn, producer phải chờ, giảm demand hoặc reject theo policy. Pool vô hạn chỉ chuyển vấn đề thành memory growth.

## 4. Giảm object allocation trong hot path

Một transformation có thể tạo nhiều object tạm:

```java
List<String> normalized = records.stream()
    .map(record -> record.customerId().trim())
    .filter(id -> !id.isEmpty())
    .map(id -> id.toLowerCase())
    .toList();
```

Đoạn code có thể tạo intermediate string và list. JIT có thể tối ưu một số allocation trong điều kiện nhất định, nhưng không nên giả định mọi object sẽ bị loại bỏ.

### 4.1. Tránh wrapper/boxing không cần thiết

Collection generic như List<Integer> lưu reference tới Integer, không phải mảng int liên tục. Khi xử lý số lượng lớn, boxing/unboxing và wrapper object có thể tăng allocation hoặc pointer chasing.

Nếu workload là số học dày đặc, cân nhắc:

- int[], long[], double[].
- Primitive collection chuyên dụng.
- Batch primitive thay vì một wrapper cho mỗi record.
- API nhận primitive thay vì generic object khi thiết kế phù hợp.

Không chuyển tất cả dữ liệu sang primitive nếu record cần nhiều field có quan hệ; chọn representation theo workload và readability.

### 4.2. Tránh temporary collection

Thay vì tạo nhiều list chỉ để nối kết quả, có thể dùng một accumulator có capacity dự kiến hoặc xử lý theo batch. Tuy nhiên, một mutable accumulator dùng chung giữa nhiều thread cần synchronization/partition-local state.

### 4.3. Pre-size collection

Nếu ước lượng được số phần tử, khởi tạo collection với capacity phù hợp để tránh nhiều lần resize và copy backing array.

```java
List<Record> batch = new ArrayList<>(expectedBatchSize);
```

Không cấp capacity quá lớn theo một ước lượng thiếu tin cậy; điều đó giữ memory không cần thiết.

### 4.4. Tái sử dụng object có chọn lọc

Reuse object có thể giảm allocation nhưng tạo mutable state tồn tại lâu, dễ bị rò rỉ giữa record hoặc thread. Ưu tiên reuse buffer lớn có ownership rõ; đừng vội pooling object nhỏ vì garbage collector của JVM thường xử lý object ngắn hạn hiệu quả.

### 4.5. Lambda và closure capture

Một lambda có capture có thể giữ reference đến object bên ngoài lâu hơn dự kiến. Nếu closure được gửi sang executor hoặc serialize trong framework phân tán, object graph được capture có thể rất lớn.

Tránh capture toàn bộ service/context nếu chỉ cần một giá trị nhỏ:

```java
String tenantId = request.tenantId();
CompletableFuture<Result> result =
    input.thenApplyAsync(
        value -> transform(tenantId, value),
        workerExecutor
    );
```

Đoạn code chỉ capture tenantId. Nếu lambda capture request lớn, connection, session hoặc object chứa nhiều field, closure có thể giữ các resource đó đến khi stage hoàn tất.

### 4.6. Partition-local aggregation

Trong pipeline phân tán, gom dữ liệu cục bộ theo partition trước khi shuffle có thể giảm record/network volume. Dùng accumulator cục bộ rồi merge kết quả thay vì cập nhật shared global map cho từng record.

## 5. Batch để giảm overhead trên mỗi record

Batching gom nhiều record vào một đơn vị xử lý:

```mermaid
flowchart LR
    R1["Record 1"] --> B["Batch of N"]
    R2["Record 2"] --> B
    R3["Record 3"] --> B
    RN["Record N"] --> B
    B --> ENC["Encode once"]
    ENC --> SEND["Send batch"]
```

Lợi ích:

- Giảm số lần gọi API/driver/network.
- Amortize header và framing overhead.
- Tăng hiệu quả compression.
- Giảm scheduling/callback overhead.
- Tạo điều kiện cho vectorized processing.

### 5.1. Batch quá lớn

Batch lớn làm tăng:

- Memory giữ payload.
- Latency chờ đủ batch.
- Chi phí retry một batch lỗi.
- Tail latency và thời gian GC.
- Khả năng một record lớn làm batch vượt byte budget.

### 5.2. Batch theo số lượng và byte size

Chỉ giới hạn số record có thể không đủ nếu payload kích thước khác nhau. Nên giới hạn cả:

- Max records per batch.
- Max bytes per batch.
- Max wait time trước khi flush.

### 5.3. Flush batch cuối

Khi source hoàn tất, flush batch cuối chưa đủ kích thước đúng một lần. Khi source lỗi, policy có thể flush, discard hoặc persist batch đang chờ; phải định nghĩa theo semantics của sink.

### 5.4. Backpressure theo batch

Subscriber có thể request số item theo capacity của batch buffer. Không request vô hạn rồi giữ toàn bộ record trong memory. Tính in-flight bytes, không chỉ in-flight count.

### 5.5. Chọn batch size bằng đo lường

Benchmark nhiều batch size và đo throughput, p95/p99 latency, memory và retry cost. Batch size tối ưu cho network sink có thể khác batch size tối ưu cho CPU transformation.

## 6. Buffer reuse, pooling và direct memory

### 6.1. Reuse buffer trong một worker

Nếu một worker xử lý tuần tự và hoàn tất việc dùng buffer trước record kế tiếp, có thể reuse một buffer cố định:

```java
ByteBuffer buffer = ByteBuffer.allocate(64 * 1024);

while (hasNextRecord()) {
    buffer.clear();
    encodeNextRecord(buffer);
    buffer.flip();
    writeSynchronously(buffer);
}
```

Ví dụ chỉ an toàn nếu writeSynchronously tiêu thụ buffer trước khi trả về. Với asynchronous write, phải giữ buffer đến completion.

### 6.2. Buffer pool

Pool có thể hữu ích với buffer lớn, allocation đắt hoặc direct memory. Pool cần:

- Capacity hữu hạn.
- Acquire/release rõ ràng.
- Reset position/limit trước khi reuse.
- Xử lý exception để không mất buffer.
- Theo dõi leak và thời gian buffer bị giữ.
- Không trả buffer về pool khi I/O còn sử dụng.

### 6.3. Rủi ro pooling

Pooling tăng độ phức tạp:

- Use-after-release: consumer dùng buffer sau khi trả pool.
- Double release: cùng buffer được trả hai lần.
- Retention: pool giữ quá nhiều memory nhàn rỗi.
- Cross-tenant data leak: buffer chưa được xóa trước khi giao cho consumer khác.
- Contention: nhiều thread tranh acquire/release.

Pool không phải lúc nào cũng nhanh hơn allocation mới. Benchmark trong workload thực tế.

### 6.4. Direct ByteBuffer

ByteBuffer.allocateDirect() cấp phát buffer ngoài heap. Direct buffer có thể phù hợp với I/O native vì giảm một số bước copy trong một số đường đi, nhưng:

- Không bảo đảm zero-copy end-to-end.
- Allocation và reclamation có thể đắt hơn heap buffer.
- Direct memory chịu giới hạn riêng và cần theo dõi.
- Việc thu hồi direct memory không nhất thiết diễn ra ngay khi buffer không còn được tham chiếu; allocation/reclamation pressure có thể tích lũy nếu tạo buffer liên tục.
- Không truy cập bằng array() như heap buffer.
- Vẫn cần ownership/lifetime và synchronization.

### 6.5. Zero-copy là thuộc tính của đường đi cụ thể

Zero-copy không có nghĩa hệ thống không copy ở bất kỳ đâu. Kernel, NIC, TLS, compression, serialization hoặc framework có thể vẫn tạo bản copy. Cần đo/đọc semantics của API và platform cụ thể trước khi kết luận.

## 7. Giảm serialization và deserialization

Serialization cần thiết tại boundary như network, disk, broker, checkpoint hoặc process boundary. Nhưng trong cùng một process, serialize rồi deserialize giữa hai operator thường là công việc thừa nếu không cần isolation hoặc persistence.

### 7.1. Giữ representation nội bộ ổn định

Trong một đoạn graph nội bộ, có thể truyền object immutable hoặc typed record thay vì encode thành bytes rồi decode ngay. Chỉ serialize khi đi qua boundary thật sự.

### 7.2. Encode một lần, fan-out bytes

Nếu nhiều consumer nhận cùng payload bytes, có thể encode một lần rồi chia sẻ immutable buffer/view. Cần bảo đảm mọi consumer hoàn tất trước khi buffer được reuse hoặc release.

### 7.3. Schema-based serialization

Các format phổ biến có trade-off:

| Format | Đặc điểm | Khi cân nhắc |
| --- | --- | --- |
| JSON | Dễ đọc, interoperable, thường nhiều byte và parse CPU hơn binary | API/debug/config |
| Protocol Buffers | Schema, compact binary, generated code | RPC/event contract có schema |
| Avro | Schema evolution và data-centric serialization | Event/data platform |
| CBOR/MessagePack | Binary representation gần JSON | Payload linh hoạt, compact |
| FlatBuffers | Truy cập một số field trực tiếp từ buffer theo layout | Read-heavy và yêu cầu truy cập ít copy |
| Custom binary | Có thể tối ưu rất sát workload | Chỉ khi có versioning, validation và owner rõ |

Không chọn format chỉ theo kích thước payload. Cần đo encode/decode CPU, allocation, compatibility, schema evolution và tooling.

### 7.4. Tránh Java native serialization cho data contract mới

Java Object Serialization gắn dữ liệu với class/object model, có chi phí và rủi ro compatibility/security. Với message contract cần dùng lâu dài hoặc qua service boundary, schema-based format thường dễ quản lý hơn.

### 7.5. Tránh encode/decode lặp lại

Một graph có thể vô tình:

1. Encode object thành JSON.
2. Đưa JSON vào queue.
3. Parse JSON thành object.
4. Encode lại thành JSON cho service khác.

Nếu boundary không yêu cầu thay schema hoặc trust domain, giữ representation phù hợp qua các stage và chỉ encode tại điểm gửi thật.

### 7.6. Compression

Compression giảm bytes qua network/disk nhưng tiêu thụ CPU và có thể tăng latency. Cần đo:

- Payload size trước/sau nén.
- Compression/decompression time.
- CPU utilization.
- Throughput và p95/p99.
- Batch size và compressibility.

Payload nhỏ hoặc đã nén có thể không có lợi khi nén thêm. Compression cũng có thể làm giảm hiệu quả random access.

## 8. Java 17: ghi nhiều record vào ByteBuffer

Ví dụ dưới đây encode một batch vào buffer đã cấp phát. Mỗi record gồm ID dạng long và amount dạng long:

```java
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.util.List;

public class BatchEncoder {
    record Payment(long id, long amountMinor) {}

    static ByteBuffer encode(
        List<Payment> payments,
        ByteBuffer target
    ) {
        target.clear();
        target.order(ByteOrder.BIG_ENDIAN);

        int required = Math.multiplyExact(payments.size(), Long.BYTES * 2);
        if (target.remaining() < required) {
            throw new IllegalArgumentException("Buffer capacity is too small");
        }

        for (Payment payment : payments) {
            target.putLong(payment.id());
            target.putLong(payment.amountMinor());
        }

        target.flip();
        return target.asReadOnlyBuffer();
    }

    public static void main(String[] args) {
        ByteBuffer reusable = ByteBuffer.allocateDirect(64 * 1024);
        List<Payment> batch = List.of(
            new Payment(101, 1250),
            new Payment(102, 990)
        );

        ByteBuffer encoded = encode(batch, reusable);
        System.out.println("Encoded bytes = " + encoded.remaining());
    }
}
```

Kết quả là 32 byte cho hai record. asReadOnlyBuffer() tạo view chỉ đọc chia sẻ nội dung với reusable; nó không copy payload. Vì vậy, caller phải hoàn tất việc gửi/đọc encoded trước khi gọi encode lần nữa trên cùng reusable buffer.

Ví dụ dùng fixed-width field nên decoder cần biết schema và byte order. Production format cần version, validation, framing, giới hạn kích thước và cách xử lý dữ liệu không hợp lệ.

## 9. Java 17: chuyển ownership buffer qua async boundary

Ví dụ này minh họa buffer chỉ được reuse sau khi asynchronous consumer hoàn tất:

```java
import java.nio.ByteBuffer;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionStage;

public class AsyncBufferHandoff {
    interface AsyncSink {
        CompletionStage<Void> write(ByteBuffer data);
    }

    static CompletableFuture<Void> send(
        ByteBuffer reusable,
        byte[] payload,
        AsyncSink sink
    ) {
        reusable.clear();
        if (reusable.remaining() < payload.length) {
            return CompletableFuture.failedFuture(
                new IllegalArgumentException("Payload exceeds buffer capacity")
            );
        }

        reusable.put(payload);
        reusable.flip();

        // The read-only view shares the backing memory.
        ByteBuffer ownedView = reusable.asReadOnlyBuffer();

        // Do not modify/reuse reusable until this stage completes.
        return sink.write(ownedView).toCompletableFuture();
    }
}
```

Caller phải serialize các lần gọi send trên cùng reusable buffer hoặc cấp một buffer cho mỗi operation in-flight. Nếu gọi send lần thứ hai trước khi lần đầu hoàn tất, payload của lần đầu có thể bị ghi đè.

Trong production, pool nên cấp buffer độc quyền cho từng write; completion callback release buffer về pool. Khi sink thất bại, vẫn phải release trong whenComplete/finally theo ownership contract.

## 10. Giảm copy trong các kiểu dataflow graph

### 10.1. Fuse transformation khi phù hợp

Nếu nhiều operator chỉ map/filter dữ liệu trong cùng process, runtime có thể pipeline/fuse để tránh intermediate collection hoặc queue. Fusion giảm overhead nhưng có thể ảnh hưởng isolation, scheduling và backpressure. Chỉ fuse khi semantics và khả năng quan sát vẫn phù hợp.

### 10.2. Combine trước shuffle

Với aggregation theo key, pre-aggregate cục bộ trước khi shuffle có thể giảm số record truyền qua network. Đây là dạng map-side combine:

```mermaid
flowchart LR
    A["Partition A records"] --> CA["Local combine"]
    B["Partition B records"] --> CB["Local combine"]
    CA --> SH["Shuffle partial aggregates"]
    CB --> SH
    SH --> FINAL["Final combine by key"]
```

Chỉ áp dụng nếu phép tổng hợp có thể merge đúng, thường cần associative combine và state phù hợp. Với floating-point hoặc logic phụ thuộc thứ tự, kết quả có thể thay đổi.

### 10.3. Tránh materialize giữa các node

Nếu node chỉ chuyển tiếp dữ liệu, cân nhắc stream/batch handoff thay vì tạo list toàn bộ. Nhưng queue vẫn cần bounded capacity và backpressure.

### 10.4. Locality và partitioning

Đặt dữ liệu gần node xử lý có thể giảm network transfer. Partition theo key phù hợp giúp các phép xử lý theo key tránh di chuyển dữ liệu nhiều lần. Tuy nhiên, partitioning sai có thể gây skew và hot partition.

### 10.5. CompletableFuture

Không tạo nhiều wrapper/stage thừa nếu có thể compose trực tiếp. Nhưng tránh gộp mọi công việc vào một callback khổng lồ khó debug. Tối ưu số stage chỉ sau khi đo allocation và scheduling overhead.

### 10.6. Reactive Streams

Dùng demand và bounded buffer để giới hạn số payload đang giữ. Không request Long.MAX_VALUE rồi chuyển mọi item vào một queue vô hạn; điều đó loại bỏ backpressure ở boundary nội bộ.

## 11. Kiểm thử correctness sau khi giảm copy

Tối ưu representation có thể tạo bug ownership, aliasing và lifetime.

### 11.1. Test aliasing

- Sửa buffer gốc có làm thay đổi view không?
- Consumer có đọc dữ liệu sau khi producer reuse buffer không?
- Read-only view có bị thay đổi qua reference khác không?
- Slice có đúng offset/limit không?

### 11.2. Test buffer lifecycle

- Acquire rồi release đúng một lần.
- Không double release.
- Exception không làm thất lạc buffer.
- Cancel/timeout vẫn giải phóng buffer.
- Async completion xảy ra trước khi reuse.
- Pool cạn có backpressure hoặc timeout rõ ràng.

### 11.3. Test serialization round-trip

\[
decode(encode(x)) \equiv x
\]

Equality cần xét đúng semantics: floating-point tolerance, null/optional, timestamp precision, field default và unknown field.

### 11.4. Test schema compatibility

Kiểm tra:

- Reader mới đọc dữ liệu writer cũ.
- Reader cũ đọc dữ liệu writer mới nếu contract yêu cầu.
- Field mới có default phù hợp.
- Enum/union unknown value.
- Payload thiếu field bắt buộc.
- Schema version không hỗ trợ.

### 11.5. Test concurrency

Nếu buffer được chia sẻ, chạy nhiều producer/consumer và kiểm tra record ID, checksum, ordering và duplicate. Không chỉ kiểm tra tổng byte.

## 12. Đo allocation, copy và serialization

Không nên tối ưu theo cảm giác. Trước/sau mỗi thay đổi, đo cùng workload.

| Chỉ số | Điều cần biết |
| --- | --- |
| Allocation rate | Bytes/second hoặc bytes/operation được cấp phát |
| Objects per operation | Số object tạo cho mỗi record/batch |
| GC frequency/pause | Tần suất và thời gian GC |
| CPU profile | Encode/decode, copy, compression chiếm bao nhiêu CPU |
| Memory bandwidth | Có bị giới hạn bởi copy/read/write memory không |
| Serialization latency | Thời gian encode/decode |
| Payload bytes | Kích thước trước/sau encode/compress |
| Queue depth/in-flight | Số payload đang giữ |
| Throughput | Record/second hoặc bytes/second |
| Tail latency | p95/p99 end-to-end |
| Direct memory | Dung lượng buffer ngoài heap |

### 12.1. Java Flight Recorder (JFR)

JFR có thể giúp quan sát allocation, GC, thread, lock và I/O event trong ứng dụng JVM. Dùng recording trên workload đại diện để xác định class nào cấp phát nhiều và thread nào bị block.

### 12.2. async-profiler

async-profiler có thể lấy CPU và allocation profile với overhead phù hợp cho profiling. Xem flame graph để tìm encode/decode, object construction, copy loop hoặc compression hot path.

### 12.3. JMH

JMH phù hợp benchmark micro cho:

- Encode/decode một record.
- Batch size khác nhau.
- Heap buffer so với direct buffer.
- Reuse buffer so với allocate mỗi lần.
- Primitive representation so với boxed representation.

Benchmark cần warmup, measurement iteration và tránh dead-code elimination. Không dùng một lần chạy System.nanoTime trong unit test để kết luận.

### 12.4. End-to-end load test

Microbenchmark không phản ánh network, broker, backpressure và sink. Chạy load test end-to-end để kiểm tra tối ưu cục bộ có cải thiện throughput/p99 hay chỉ chuyển bottleneck sang stage khác.

### 12.5. Kiểm soát môi trường

So sánh cùng JDK, heap, GC, CPU quota, input distribution, batch size, concurrency và network. Ghi cấu hình để kết quả có thể tái hiện.

## 13. Lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Copy payload qua mọi operator | Memory bandwidth và allocation tăng | Giữ representation nội bộ phù hợp |
| Chia sẻ mutable object không ownership | Data race và payload bị ghi đè | Chuyển ownership hoặc copy tại boundary |
| Dùng slice rồi reuse buffer gốc | Consumer đọc dữ liệu mới thay vì cũ | Giữ buffer đến completion |
| Dùng read-only view và nghĩ backing immutable | Reference khác vẫn có thể sửa data | Enforce ownership/immutability ở mọi reference |
| Pool vô hạn | Retention và direct memory growth | Pool bounded, đo acquire/release |
| Double release/use-after-release | Corruption và race | Lease/state rõ ràng, test lifecycle |
| Pool mọi object nhỏ | Tăng complexity/retention | Đo trước; để GC quản lý object ngắn hạn |
| Boxing primitive trên hot path | Allocation và pointer chasing | Primitive array/collection phù hợp |
| Capture object graph lớn trong lambda | Giữ resource lâu, closure serialization lớn | Capture giá trị nhỏ cần thiết |
| Batch quá lớn | Memory và tail latency tăng | Giới hạn records, bytes và wait time |
| Không flush batch cuối | Mất record cuối | Flush khi completion |
| Serialize rồi deserialize giữa node nội bộ | CPU và allocation thừa | Giữ typed/immutable representation |
| Chọn JSON/binary chỉ theo payload size | CPU/compatibility trade-off bị bỏ qua | Benchmark encode/decode và schema evolution |
| Nén payload nhỏ | CPU tăng nhưng bytes giảm ít | Đo compression ratio và latency |
| Giả định direct buffer là zero-copy | Kỳ vọng sai về I/O path | Profiling và kiểm tra API thực tế |
| Tối ưu trước khi đo | Code phức tạp mà không cải thiện | JFR/async-profiler/JMH và load test |

## 14. Quy trình tối ưu một dataflow pipeline

1. **Đo baseline:** throughput, p95/p99, allocation, GC, CPU, queue và bytes/record.
2. **Vẽ data path:** đánh dấu source, operator, queue, network, disk và sink.
3. **Đếm representation changes:** object-to-bytes, bytes-to-object, copy và compression.
4. **Tìm hot allocation:** class nào được tạo nhiều nhất và ở stage nào.
5. **Xác định ownership:** ai ghi, ai đọc, buffer được giữ đến khi nào.
6. **Loại bỏ copy thừa:** dùng reference/view khi lifetime và mutation được kiểm soát.
7. **Giảm object tạm:** primitive, pre-size collection, partition-local accumulator.
8. **Batch hợp lý:** giới hạn records, bytes và wait time.
9. **Reuse có kiểm soát:** buffer pool hữu hạn hoặc worker-local buffer.
10. **Tối ưu serialization:** encode một lần tại boundary, schema rõ và compression theo đo lường.
11. **Giữ backpressure:** bounded queues và giới hạn in-flight bytes.
12. **Kiểm thử correctness:** aliasing, ordering, checksum, round-trip và lifecycle.
13. **Profile lại:** xác minh bottleneck đã giảm hay chuyển sang stage khác.
14. **Benchmark end-to-end:** cùng workload và cấu hình để so sánh.
15. **Ghi trade-off:** memory retention, complexity, latency và owner của pool/format.

## 15. Bài tập thực hành

### Bài 1: copy cost

Một pipeline nhận 400.000 record/giây, payload trung bình 2 KB. Một stage copy toàn payload đúng một lần.

1. Ước lượng lượng byte được copy mỗi giây.
2. Vì sao con số này chưa phải tổng memory traffic?
3. Nêu hai cách giảm copy.

### Bài 2: slice và ownership

Producer tạo ByteBuffer, gửi slice() cho consumer rồi gọi clear() và ghi record mới.

1. Slice có copy payload không?
2. Consumer có thể đọc dữ liệu nào?
3. Sửa ownership thế nào?

### Bài 3: direct buffer

Một nhóm đề xuất chuyển mọi byte[] sang direct ByteBuffer vì nghĩ rằng sẽ zero-copy.

1. Vì sao kết luận đó không chính xác?
2. Direct memory có chi phí gì?
3. Cần đo chỉ số nào trước khi quyết định?

### Bài 4: allocation

Hot path dùng List<Integer> để xử lý 20 triệu giá trị số.

1. Chi phí nào có thể phát sinh từ boxing?
2. Khi nào int[] hoặc primitive collection phù hợp?
3. Vì sao cần benchmark thay vì giả định luôn nhanh hơn?

### Bài 5: batching

Sink nhận một request cho mỗi record. Batch size tăng từ 1 lên 1000.

1. Những overhead nào có thể giảm?
2. Những rủi ro nào tăng?
3. Nên giới hạn batch bằng những tiêu chí nào?

### Bài 6: async buffer reuse

Một asynchronous network write chưa hoàn tất nhưng producer đã reuse buffer.

1. Bug có thể xảy ra?
2. Khi nào buffer được release?
3. Làm sao giới hạn số buffer đang in-flight?

### Bài 7: serialization

Hai operator cùng process serialize object thành JSON rồi operator kế tiếp parse lại ngay.

1. Chi phí thừa có thể có?
2. Khi nào serialization vẫn cần thiết?
3. Đề xuất cách tổ chức representation.

### Bài 8: đo hiệu năng

Sau tối ưu, allocation giảm 40% nhưng p99 latency tăng 20%.

1. Có thể kết luận tối ưu thành công không?
2. Những nguyên nhân nào có thể làm p99 tăng?
3. Cần thêm phép đo nào?

### Đáp án tham khảo

- **Bài 1:** Nếu 2 KB được hiểu là 2.000 byte, 400.000 × 2.000 = 800 MB/giây payload được copy sang vùng đích. Vì copy thường đọc nguồn và ghi đích, memory traffic read-plus-write xấp xỉ 1,6 GB/giây. Nếu kích thước là 2 KiB thì payload copy là 819,2 MB/giây, tương đương khoảng 781,25 MiB/giây. Đây chưa tính cache behavior, object overhead và các copy khác. Có thể dùng immutable view/ownership transfer hoặc batch/encode một lần tại boundary.
- **Bài 2:** slice chia sẻ backing storage, không copy payload. Consumer có thể thấy nội dung mới sau khi producer ghi đè. Giữ ownership của buffer đến khi consumer hoàn tất, hoặc copy payload trước khi reuse.
- **Bài 3:** Direct buffer chỉ có thể tránh một số copy trên một số I/O path; TLS, kernel, framework hoặc serialization vẫn có thể copy. Allocation/reclamation đắt hơn và dùng direct memory riêng. Đo throughput, p99, CPU, allocation, GC, direct memory và bytes copied trên workload thật.
- **Bài 4:** Boxing tạo wrapper/reference, pointer chasing và có thể tăng allocation. int[]/primitive collection phù hợp với phép toán số dày đặc và representation có thể tách thành primitive. Benchmark với JMH và workload thật vì layout/cache/access pattern có thể thay đổi kết quả.
- **Bài 5:** Có thể giảm request/header/callback/scheduling overhead và tăng hiệu quả compression. Batch lớn tăng memory, wait latency, retry cost và tail latency. Giới hạn record count, byte size và max wait time.
- **Bài 6:** Consumer có thể đọc payload đã bị ghi đè. Release buffer sau completion của asynchronous write hoặc khi API xác nhận không còn truy cập. Dùng pool bounded, semaphore hoặc giới hạn in-flight operation.
- **Bài 7:** Encode/decode CPU, allocation, string conversion và buffer copy. Serialization cần ở network/disk/broker/checkpoint/process boundary. Giữ typed immutable object nội bộ, serialize một lần khi ra boundary.
- **Bài 8:** Chưa thể kết luận vì p99 xấu đi. Có thể do pool contention, batch wait, memory retention, direct memory, queueing hoặc CPU tăng ở stage khác. Đo p50/p95/p99 theo stage, queue depth, lock wait, GC, CPU, serialization time và end-to-end throughput.

## Tổng kết

Giảm copy, allocation và serialization có thể cải thiện throughput, giảm GC và giảm memory traffic trong dataflow graph. Trước tiên hãy xác định nơi payload bị copy hoặc đổi representation; sau đó xem có thể giữ typed/immutable data, dùng view, primitive representation, batch hoặc buffer reuse hay không. View và direct buffer không tự bảo đảm zero-copy; buffer pool cần ownership/lifetime rõ để tránh use-after-release, double release và memory retention. Serialization nên tập trung ở boundary thật sự, với schema và format được chọn theo compatibility, CPU và payload size. Batching giảm overhead nhưng phải giới hạn records, bytes và wait time. Cuối cùng, kiểm thử aliasing, round-trip, lifecycle và backpressure; đo allocation, GC, serialization, p99 và throughput bằng JFR, profiler, JMH và load test. Tối ưu chỉ có giá trị khi kết quả end-to-end tốt hơn mà semantics của graph vẫn đúng.
