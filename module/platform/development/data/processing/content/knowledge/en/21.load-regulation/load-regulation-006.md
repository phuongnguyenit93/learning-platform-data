# Chọn kích thước bộ đệm theo bộ nhớ và độ trễ

Một pipeline DATA_PROCESSING đọc bản ghi từ nguồn, chuẩn hóa mã hàng, lọc dữ liệu lỗi, tra cứu thông tin sản phẩm, ghép, gom nhóm và ghi tổng hợp xuống database. Khi tốc độ đọc cao hơn tốc độ xử lý ở phía sau, dữ liệu bắt đầu xếp hàng. **Bộ đệm** (*buffer*) có thể hấp thụ một đợt tăng tải ngắn, gom bản ghi thành batch để ghi hiệu quả hơn và tách nhịp hoạt động giữa các công đoạn. Nhưng bộ đệm quá lớn làm tăng RAM và thời gian chờ; bộ đệm quá nhỏ có thể khiến CPU hoặc sink không được cung cấp đủ công việc, tăng số lần flush và kích hoạt backpressure liên tục.

Vì thế, **chọn kích thước bộ đệm** không đơn giản là đặt `ArrayBlockingQueue(10000)`. Cần đồng thời trả lời: bộ đệm chứa bao nhiêu **byte thực tế**, có bao nhiêu bản ghi **đang chờ và đang xử lý**, mất bao lâu để một bản ghi đi qua hàng đợi, sink có công suất bao nhiêu, và khi bộ đệm đầy thì **hệ thống phải làm gì để không mất dữ liệu**.

Bài thuộc chương **Điều tiết tải** trong module **DATA_PROCESSING**. Nội dung kết nối Java Collections/Stream API với thiết kế pipeline chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp; đồng thời so sánh batch, streaming, xử lý phân tán, state, cửa sổ thời gian, backpressure, lỗi và kiểm chứng kết quả.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **buffer**, **queue**, **batch**, **in-flight request**, **state** và **backlog lưu bền vững**.
2. Xác định giới hạn bộ nhớ của buffer từ byte payload, overhead đối tượng, dữ liệu đang xử lý, JVM heap, native memory và vùng dự phòng.
3. Ước lượng số phần tử được phép xếp hàng theo **ngân sách độ trễ**, công suất downstream và định luật Little, đồng thời nêu rõ điều kiện áp dụng.
4. Tính khả năng hấp thụ burst ngắn và giải thích vì sao buffer không giải quyết được tình trạng `arrivalRate > serviceRate` kéo dài.
5. Chọn ngưỡng flush batch theo **số bản ghi**, **số byte** và **thời gian chờ tối đa**.
6. Viết Java 17 dùng `ArrayBlockingQueue` cùng `Semaphore` để giới hạn cả **số task** lẫn **byte payload chưa hoàn tất**.
7. Thiết kế backpressure, timeout, retry và phương án từ chối/giữ dữ liệu khi bộ đệm đã đầy.
8. Đánh giá batch, streaming và phân tán bằng throughput, p95/p99 latency, queue depth, memory usage, checkpoint, lỗi và đối soát dữ liệu.

## 2. Bộ đệm nằm ở đâu trong pipeline?

Một pipeline thường có **nhiều nơi giữ dữ liệu**, không chỉ một hàng đợi Java.

```mermaid
flowchart LR
    A[File / message broker / API] --> B[Input buffer]
    B --> C[Parse, normalize, filter]
    C --> D[Queue chờ join / enrichment]
    D --> E[Join và aggregate state]
    E --> F[Batch buffer]
    F --> G[In-flight request]
    G --> H[Database / sink]
    I[Backpressure / capacity limits] -.-> B
    I -.-> D
    I -.-> F
    I -.-> G
```

| Thành phần | Vì sao tồn tại? | Nguy cơ nếu không giới hạn |
|---|---|---|
| **Input buffer** | Tách nhịp đọc từ nguồn và nhịp xử lý | Producer tạo nhiều record hơn tốc độ downstream |
| **Queue giữa stage** | Cho phép parse và join hoạt động khác tốc độ | Bản ghi, Future hoặc closure tích tụ trong RAM |
| **Batch buffer** | Gom nhiều record thành một lần ghi | Bản ghi đầu batch chờ lâu nếu lưu lượng thấp |
| **In-flight requests** | Giữ yêu cầu đang chờ phản hồi sink | Pool/connection/memory cạn khi latency tăng |
| **Keyed state** | Lưu thông tin dedup, join, window, aggregate | Tăng theo số khóa/cửa sổ hoặc watermark chậm |
| **Backlog bền vững** | Giữ dữ liệu chưa thể xử lý khi job dừng/chậm | Hết quota ổ đĩa, retention, hoặc thời gian replay |

**Buffer khác state.** Một `HashMap<customerId, Sum>` lưu tổng hợp của toàn phiên không nên bị coi là queue có thể xóa phần tử cũ khi đầy. Xóa state aggregate có thể làm sai kết quả; xóa một bản ghi trong queue có thể làm **mất dữ liệu chưa xử lý**. Chúng đều tiêu tốn RAM nhưng có hợp đồng vòng đời khác nhau.

### Đơn vị đo phải rõ ràng

Thuật ngữ “buffer size = 1000” có thể có nghĩa:

- 1.000 **record** đang xếp hàng;
- 1.000 **byte** hoặc 1.000 KiB dữ liệu đã mã hóa;
- 1.000 **request in flight**, chưa chắc đã nằm trong queue;
- 1.000 **batch** có thể mỗi batch chứa nhiều record;
- 1.000 **khóa state**, với mỗi khóa giữ danh sách dài.

Tất cả khác nhau. Trong tài liệu thiết kế và metric, nên ghi rõ `queue_capacity_records`, `queue_payload_bytes`, `batch_max_bytes`, `outstanding_requests` hoặc `state_bytes`.

## 3. Vì sao buffer lớn không đồng nghĩa throughput lớn?

Giả sử nguồn tạo `λ = 5.000` bản ghi/giây nhưng sink chỉ có thể commit `μ = 4.000` bản ghi/giây.

```text
Tốc độ backlog tăng xấp xỉ:
  λ - μ = 1.000 record/giây

Sau 60 giây:
  khoảng 60.000 record chưa được sink xử lý

Sau 10 phút:
  khoảng 600.000 record chưa được xử lý
```

Nếu một buffer trong RAM có sức chứa 60.000 record, nó chỉ hấp thụ chênh lệch trên trong **khoảng một phút** khi các tốc độ được giữ nguyên. Tăng lên 600.000 record sẽ kéo dài thời gian trước khi đầy nhưng không thay đổi công suất sink.

**Điều tiết tải** là quản lý tốc độ và công suất, không phải kéo dài vô hạn thời gian trước khi lỗi. Cần có backpressure, tăng công suất downstream, giảm công việc mỗi bản ghi, ghi batch hiệu quả hơn hoặc đưa backlog sang hệ lưu trữ bền vững đã có quota/retention phù hợp.

### Đường truyền không cần đầy mới có vấn đề

Ngay cả khi heap chưa hết, queue sâu làm **độ trễ từ lúc ingest đến lúc kết quả xuất hiện** tăng. Với hệ có SLA kết quả trong 200 ms, một buffer giữ nhiều giây công việc là không phù hợp dù còn hàng chục GiB RAM.

Một cách thiết kế tốt là kiểm tra **hai trần độc lập**:

1. **Trần byte/RAM:** không để JVM cạn bộ nhớ khi burst hoặc payload lớn.
2. **Trần độ trễ:** không để bản ghi hợp lệ chờ sau hàng nghìn phần tử nếu kết quả cần gần thời gian thực.

Sau đó phải xét thêm trần **tài nguyên đích**, số partition có thể xử lý và sự biến động của tải.

## 4. Đo dữ liệu trước khi tính dung lượng

Đừng ước lượng một record chỉ bằng kích thước chuỗi JSON trên wire. Sau parse, một record Java có thể bao gồm object, `String`, mảng, danh sách, key của map, metadata và reference tới bảng tra cứu.

| Dữ liệu cần đo | Dùng để làm gì? |
|---|---|
| `record_bytes_p50/p95/p99/max` | Biết sự phân bố kích thước, không chỉ trung bình |
| `queue_payload_bytes` | Theo dõi byte đang chờ |
| `inflight_payload_bytes` | Tính cả bản ghi đã lấy khỏi queue nhưng chưa hoàn tất |
| `object_overhead` / bytes allocated per record | Ước lượng heap thực, GC pressure |
| `input_rate` và `sink_rate` theo khoảng ngắn | Nhận biết burst và chênh lệch cung–cầu |
| `queue_wait_p50/p95/p99` | Đo ngân sách độ trễ bị tiêu thụ trước processing |
| `sink_service_time_p95/p99` | Hiểu khi nào sink làm backlog tăng |
| `gc_pause`, `heap_used`, `process_rss` | Tránh nhầm heap với toàn bộ RAM tiến trình |
| `retry_count`, `timeout_count` | Xác định việc buffer đang che giấu lỗi downstream |

Đo kích thước ở **đúng representation cần giữ trong buffer**. Nếu queue chứa `byte[]`, đo byte mảng kèm overhead; nếu chứa `Sale` với các trường chuỗi, cần profile heap hoặc ước lượng cấu trúc object. Một queue giữ reference đến object khác có thể làm object lớn không được GC dù bản thân queue chỉ có vài byte reference.

### Trung bình và p99 không phải trần

Ví dụ phân bố:

```text
90% record: khoảng 1 KiB
 9% record: khoảng 8 KiB
 1% record: từ 32 KiB đến vài MiB
```

Nhân `bufferCapacity × averageBytes` có thể đánh giá quá thấp bộ nhớ trong một burst chứa nhiều record lớn. Dùng `p99` cũng **không bảo đảm tuyệt đối** vì vẫn có record lớn hơn p99. Nếu yêu cầu trần RAM cứng, phải có **giới hạn byte đang giữ**, giới hạn kích thước record hoặc cơ chế spill/chunk cho record quá lớn.

## 5. Tính ngân sách bộ nhớ cho buffer

Giả sử tiến trình có giới hạn RAM và heap. Không dành toàn bộ bộ nhớ cho queue: pipeline còn code/JIT, thread stack, GC, state của join/dedup/window, buffer của network client, kết quả đang chờ commit, checkpoint và các thư viện.

Ký hiệu:

- `M_limit`: giới hạn bộ nhớ thực cho tiến trình.
- `M_base`: bộ nhớ tối thiểu khi không có backlog.
- `M_state`: state nghiệp vụ và dữ liệu tham chiếu.
- `M_active`: batch đang xử lý, request đang gửi, serialization, checkpoint.
- `M_headroom`: vùng dự phòng cho GC, biến động payload và tải.
- `M_buffer`: ngân sách **còn lại** để chứa queue/buffer.

```text
M_buffer <= M_limit
            - M_base
            - M_state
            - M_active
            - M_headroom
```

Với Java, còn phải kiểm tra **giới hạn heap**, native memory và RSS riêng; không được giả định `-Xmx` bằng toàn bộ memory limit của container. Mỗi nhóm bộ nhớ có giới hạn và cách đo khác nhau; phép trừ trên là **sơ đồ lập ngân sách**, cần làm trên vùng nhớ tương ứng để tránh cộng sai.

### Ví dụ

| Hạng mục | Ngân sách minh họa |
|---|---:|
| Bộ nhớ dành cho nhóm heap/đối tượng đang xét | 512 MiB |
| Dữ liệu nền, schema, reference cache | 110 MiB |
| Dedup/aggregate/window state | 140 MiB |
| Batch đang xử lý, request, serialization | 70 MiB |
| Dự phòng cho biến động và GC | 64 MiB |
| **Ngân sách còn cho queue** | **128 MiB** |

Nếu mỗi record chiếm trung bình 6 KiB trong queue:

```text
N_avg ≈ floor(128 MiB / 6 KiB)
      ≈ 21.845 record
```

Đây chỉ là phép chia **theo trung bình**. Nếu tải có thể gồm toàn record 24 KiB:

```text
N_24KiB ≈ floor(128 MiB / 24 KiB)
         ≈ 5.461 record
```

Với payload biến đổi mạnh, một thiết kế **giới hạn theo byte thực tế** tin cậy hơn chỉ đếm số record. Cũng có thể dùng **cả trần byte và trần số record** để tránh hàng triệu đối tượng rất nhỏ làm tăng overhead metadata.

### Bộ đệm nhiều tầng không được tính trùng hoặc bỏ sót

```text
TotalBufferedMemory =
    inputQueueBytes
  + enrichmentQueueBytes
  + batchBufferBytes
  + inFlightPayloadBytes
  + serializationCopies
  + overhead
```

Một đối tượng có thể chuyển qua nhiều stage. Nếu mỗi stage giữ bản sao, phải tính **các bản sao tồn tại đồng thời**. Nếu chỉ di chuyển reference, cần bảo đảm không tính hai lần cùng object nhưng cũng không được bỏ metadata, queue node và bộ đệm sinh bởi API client.

## 6. Chọn kích thước theo độ trễ

Với một hệ đang ổn định, **định luật Little** cho mối quan hệ:

```text
L = λ × W
```

Trong đó:

- `L`: số công việc trung bình **ở trong ranh giới đang xét**.
- `λ`: tốc độ công việc hoàn thành/đi qua ranh giới ổn định (record/giây).
- `W`: thời gian trung bình một record ở trong ranh giới ấy (giây).

Nếu chỉ đo **queue trước sink**, có thể viết:

```text
L_queue = λ_effective × W_queue
```

**Cần tách queue wait khỏi service time.** Một bản ghi có thể chờ 80 ms trong queue rồi mất 40 ms để được xử lý và commit. Tổng 120 ms, chưa tính các stage trước. Không thể dùng cả 120 ms làm ngân sách queue.

### Ví dụ: từ SLA ra số phần tử

Giả sử:

```text
SLA end-to-end:       200 ms
Các stage khác:        70 ms
Sink + commit:         50 ms
Ngân sách queue:       80 ms
Sink xả ổn định:    2.000 record/giây
```

Ở mức xấp xỉ theo throughput, `2.000 × 0,080 = 160` record đại diện cho **80 ms công việc** của sink. Do đó, có thể bắt đầu **thử** một hàng đợi quanh 160 record hoặc nhỏ hơn, chứ không chọn ngay 21.845 record chỉ vì còn RAM.

**Không được hứa “queue 160 phần tử bảo đảm p99 chờ ≤ 80 ms”.** Đây chỉ là ước lượng theo tốc độ xả trung bình, không kể phân bố thời gian service, thứ tự ưu tiên, số sink worker, batch flush, GC, pause hoặc retry. p95/p99 chỉ có thể xác nhận qua đo tải đúng workload và cơ chế lập lịch.

### Độ trễ chờ khi queue gần đầy

Nếu có `N` record đứng trước một record mới và downstream xử lý bền vững ở tốc độ `μ`:

```text
W_queue_rough ≈ N / μ
```

Với `N = 400`, `μ = 2.000/s`, thời gian chờ sơ bộ khoảng `0,2 s`, chưa tính xử lý chính bản ghi, batching hay những stage khác. Nếu `μ` giảm khi database nghẽn, thực tế có thể lâu hơn nhiều. Công thức hữu ích để **đặt giả thuyết thử tải**, không phải một bound toán học cho từng request.

### Độ trễ cuối đuôi và head-of-line blocking

Một queue FIFO có thể bị chặn bởi một tác vụ đặc biệt chậm hoặc một batch cần retry. Khi đó các record đứng sau phải chờ dù phần lớn record xử lý nhanh. Có thể cân nhắc:

- Hàng đợi riêng cho task ngắn/dài nếu business semantics cho phép;
- Giới hạn thời gian gọi sink, retry và in-flight;
- Phân vùng theo khóa hoặc tenant để một hot key không chặn mọi khóa;
- Batch giới hạn cả byte và số record;
- Đo `p99_queue_wait`, không chỉ `average_queue_wait`.

Nếu xử lý yêu cầu thứ tự chặt theo từng khóa, không được phá thứ tự chỉ để giảm độ trễ bằng cách gửi các bản sửa song song không có revision/sequence.

## 7. Buffer hấp thụ burst trong bao lâu?

Nếu nguồn đến nhanh hơn downstream trong một khoảng ngắn:

```text
BacklogGrowthRate = max(0, λ_in - μ_out)

T_fill ≈ AvailableBufferRecords / (λ_in - μ_out)
  khi λ_in > μ_out
```

Giả sử:

```text
λ_in = 2.600 record/s
μ_out = 2.000 record/s
Buffer còn 160 slot

T_fill ≈ 160 / 600 ≈ 0,267 s
```

Buffer 160 record chỉ chịu được khoảng **267 ms chênh lệch** theo mô hình tốc độ cố định. Nếu burst kéo dài 10 giây, phải **điều tiết nguồn**, tăng hiệu quả downstream hoặc lưu backlog ở nơi phù hợp; không thể chỉ dựa vào một hàng đợi nhỏ để làm cả hai.

Khi sink dừng hoàn toàn, `μ_out = 0`. Với nguồn 1.000 record/s và 160 slot trống:

```text
T_fill ≈ 160 / 1.000 = 0,16 s
```

Kết quả cho thấy **buffer là bộ giảm chấn**, không phải hệ thống lưu trữ đảm bảo vô hạn. Mỗi công thức chỉ đúng nếu không có cơ chế ngừng đọc/khác dạng burst; trong thực tế backpressure sẽ thay đổi `λ_in` khi queue gần đầy.

### Burst tính theo byte

Khi payload khác kích thước, phải xét tốc độ byte:

```text
ByteBacklogGrowth = inputBytesPerSecond - outputBytesPerSecond

T_fill_bytes ≈ availableByteBudget / positiveByteBacklogGrowth
```

Không nên ước lượng bằng record/s nếu một đợt tải có toàn payload ảnh/video hoặc JSON lớn hơn gấp nhiều lần bình thường. Với dữ liệu lớn bất thường, có thể chuyển sang xử lý chunk/streaming serialization, giới hạn kích thước đầu vào hoặc đẩy sang storage bền vững.

## 8. Phải chọn cả kích thước batch và thời hạn flush

Trong pipeline, **queue capacity** và **batch size** là hai tham số khác nhau:

- Queue capacity quyết định bao nhiêu công việc có thể **chờ**.
- Batch size quyết định một lần gọi sink xử lý bao nhiêu bản ghi/byte.
- Flush timeout quyết định record đầu batch có thể chờ bao lâu trước khi đóng batch dù chưa đủ kích thước.

| Batch | Ưu điểm | Rủi ro |
|---|---|---|
| Rất nhỏ | Chờ gom ít, dễ retry từng phần | Nhiều call/transaction, overhead lớn |
| Vừa đủ | Amortize overhead của sink | Cần đo throughput và latency |
| Rất lớn | Ít lời gọi, đôi khi ghi tuần tự hiệu quả | Latency đầu batch tăng, memory burst và transaction kéo dài |
| Chỉ flush khi đủ số record | Đơn giản | Có thể **không bao giờ flush** khi lưu lượng thấp |
| Flush theo count/bytes/time | Cân bằng throughput và độ trễ | Cần code timer, shutdown và retry đúng |

### 8.1. Ba trigger thường dùng

Một microbatch nên có thể flush khi **bất kỳ** điều kiện nào đạt:

```text
batch.records >= maxBatchRecords
OR batch.bytes >= maxBatchBytes
OR elapsedSinceFirstRecord >= maxBatchWait
```

Ví dụ:

```text
maxBatchRecords = 500
maxBatchBytes   = 2 MiB
maxBatchWait    = 40 ms
```

Nếu tốc độ thấp, hết 40 ms kể từ **record đầu batch** thì flush thay vì chờ đủ 500. Nếu record rất lớn, dừng gom ở ngưỡng byte dù chưa đủ count. Nếu sink có kích thước request tối đa, không được tạo batch vượt trần đó.

### 8.2. Ước lượng thời gian gom batch

Với tốc độ nguồn khoảng `λ` record/giây và batch yêu cầu `b` record, record đầu tiên có thể phải chờ gần:

```text
T_fill_batch ≈ (b - 1) / λ
```

Ví dụ `b = 100`, `λ = 50/s`, thời gian gom đủ có thể gần `99/50 = 1,98 s` nếu không có flush timeout. Không phù hợp SLA 200 ms. Với `maxBatchWait = 40 ms`, batch nhỏ hơn sẽ được flush khi lưu lượng thưa.

Đây là xấp xỉ cho luồng đến đều. Khi bursty, thời gian gom khác nhiều; **mốc flush phải dùng đồng hồ đo khoảng thời gian đơn điệu** để tránh điều chỉnh đồng hồ hệ thống làm timer chạy sai.

### 8.3. Cần tính byte của batch đang xử lý

Nếu consumer lấy 500 record khỏi queue rồi giữ chúng trong batch để gọi sink, bộ nhớ chưa được giải phóng chỉ vì `queue.size()` giảm. Một metric tốt phải tính:

```text
outstandingBytes =
    queuedBytes
  + batchBytes
  + inFlightRequestBytes
  + serializationCopies
```

Vì thế, **chỉ trả lại ngân sách byte khi downstream đã hoàn tất hoặc payload thực sự được giải phóng**, không trả lúc vừa `take()` khỏi queue. Nếu downstream thất bại, phải có cơ chế retry/khôi phục thay vì coi dữ liệu đã được xử lý.

## 9. Java 17: queue giới hạn cả số record và số byte

Ví dụ sau sử dụng một producer và một consumer trong một JVM:

1. Producer đọc một danh sách mô phỏng nguồn gồm ID, số byte payload và số tiền cent; **chưa tạo `byte[]`** cho tới khi lấy được ngân sách.
2. `Semaphore` thứ nhất giới hạn số record **chưa hoàn tất**; semaphore thứ hai giới hạn tổng byte payload của các record ấy.
3. `ArrayBlockingQueue` giữ những event đang chờ; consumer gom tối đa ba event hoặc flush sau 50 ms kể từ event đầu tiên.
4. Sau khi xử lý batch thành công trong mô phỏng, consumer mới trả các permit để producer được nạp thêm.
5. Một thông điệp sentinel đánh dấu hết input. Dữ liệu đã nhận được xử lý hết trước khi consumer kết thúc.

Hợp đồng giới hạn minh họa là **4 record chưa hoàn tất và 4 KiB payload**. Byte ở đây là kích thước `byte[]`, chưa tính toàn bộ object overhead hoặc bản sao serialization; trong hệ thật phải có vùng dự phòng và bộ đo chi phí thực.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.Callable;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

public class BoundedBufferDemo {
    private static final int MAX_OUTSTANDING = 4;
    private static final int MAX_PAYLOAD_BYTES = 4096;
    private static final int MAX_BATCH_RECORDS = 3;
    private static final long MAX_BATCH_WAIT_MS = 50;

    record SourceRow(String id, int payloadBytes, long cents) {}
    record Event(String id, byte[] payload, long cents) {}
    record Report(long records, long totalCents, int batchCount) {}

    // Sentinel duy nhất; so sánh bằng identity, không theo id.
    private static final Event END =
            new Event("__END__", new byte[0], 0L);

    static final class Budget {
        private final Semaphore slots =
                new Semaphore(MAX_OUTSTANDING, true);
        private final Semaphore bytes =
                new Semaphore(MAX_PAYLOAD_BYTES, true);

        void acquire(int payloadBytes) throws InterruptedException {
            if (payloadBytes <= 0
                    || payloadBytes > MAX_PAYLOAD_BYTES) {
                throw new IllegalArgumentException(
                        "Một event vượt byte budget");
            }

            slots.acquire();
            boolean bytesAcquired = false;
            try {
                bytes.acquire(payloadBytes);
                bytesAcquired = true;
            } finally {
                if (!bytesAcquired) {
                    slots.release();
                }
            }
        }

        void release(int payloadBytes) {
            bytes.release(payloadBytes);
            slots.release();
        }
    }

    static void produce(
            List<SourceRow> source,
            ArrayBlockingQueue<Event> queue,
            Budget budget
    ) throws InterruptedException {
        for (SourceRow row : source) {
            if (row == null || row.id() == null
                    || row.id().isBlank()) {
                throw new IllegalArgumentException("Record không hợp lệ");
            }

            // Reserve trước khi cấp phát payload và enqueue.
            budget.acquire(row.payloadBytes());
            boolean enqueued = false;
            try {
                Event event = new Event(
                        row.id(),
                        new byte[row.payloadBytes()],
                        row.cents()
                );
                queue.put(event);
                enqueued = true;
            } finally {
                // Nếu bị interrupt trước khi put thành công,
                // hoàn trả permit đã giữ.
                if (!enqueued) budget.release(row.payloadBytes());
            }
        }
        // Sentinel không chiếm ngân sách payload của event.
        // Nó đi vào queue sau toàn bộ event của producer.
        queue.put(END);
    }

    static Report consume(
            ArrayBlockingQueue<Event> queue,
            Budget budget
    ) throws InterruptedException {
        long total = 0L;
        long count = 0L;
        int batches = 0;
        boolean finished = false;

        while (!finished) {
            Event first = queue.take();
            if (first == END) break;

            List<Event> batch = new ArrayList<>();
            batch.add(first);
            long deadline = System.nanoTime()
                    + TimeUnit.MILLISECONDS.toNanos(MAX_BATCH_WAIT_MS);

            while (batch.size() < MAX_BATCH_RECORDS) {
                long remainingNanos = deadline - System.nanoTime();
                if (remainingNanos <= 0L) break;

                Event next = queue.poll(
                        remainingNanos, TimeUnit.NANOSECONDS);
                if (next == null) break; // Hết thời hạn gom.
                if (next == END) {
                    finished = true; // Đã hết input; flush batch.
                    break;
                }
                batch.add(next);
            }

            try {
                long batchTotal = 0L;
                for (Event event : batch) {
                    batchTotal = Math.addExact(
                            batchTotal, event.cents());
                }
                long nextTotal = Math.addExact(total, batchTotal);
                long nextCount = Math.addExact(
                        count, (long) batch.size());

                // Mô phỏng sink xác nhận thành công sau 10 ms.
                // Thực tế cần timeout/transaction/idempotency.
                Thread.sleep(10);
                total = nextTotal;
                count = nextCount;
                batches++;
            } finally {
                // Giải phóng payload của batch đã được lấy ra.
                // Nếu lỗi, toàn bộ demo sẽ báo thất bại: không
                // có sink ngoài hay commit marker được ghi.
                for (Event event : batch) {
                    budget.release(event.payload().length);
                }
            }
        }

        return new Report(count, total, batches);
    }

    public static void main(String[] args)
            throws InterruptedException, ExecutionException,
                   TimeoutException {
        List<SourceRow> source = List.of(
                new SourceRow("E1", 1024, 1200),
                new SourceRow("E2", 2048, 2500),
                new SourceRow("E3", 1024, 300),
                new SourceRow("E4", 512, -100),
                new SourceRow("E5", 1024, 400),
                new SourceRow("E6", 2048, 200),
                new SourceRow("E7", 1024, 700),
                new SourceRow("E8", 1024, -50)
        );

        ArrayBlockingQueue<Event> queue =
                new ArrayBlockingQueue<>(MAX_OUTSTANDING);
        Budget budget = new Budget();
        ExecutorService executor = Executors.newFixedThreadPool(2);

        Future<?> producer = executor.submit((Callable<Void>) () -> {
            produce(source, queue, budget);
            return null;
        });
        Future<Report> consumer = executor.submit(
                () -> consume(queue, budget));

        try {
            // Deadline chỉ bảo vệ ví dụ, không phải SLA production.
            producer.get(30, TimeUnit.SECONDS);
            Report result = consumer.get(30, TimeUnit.SECONDS);
            System.out.println("records=" + result.records());
            System.out.println("totalCents=" + result.totalCents());
            System.out.println("batches=" + result.batchCount());
        } finally {
            producer.cancel(true);
            consumer.cancel(true);
            executor.shutdownNow();
        }
    }
}
```

Kết quả ổn định về mặt nghiệp vụ:

```text
records=8
totalCents=5150
```

`batches` có thể khác nhau theo lịch chạy của producer/consumer vì consumer flush khi đủ ba record hoặc hết thời hạn 50 ms, nhưng **số record và tổng cent cuối phải luôn đúng** khi không có lỗi. Dữ liệu minh họa gồm tám event với tổng:

```text
1200 + 2500 + 300 - 100 + 400 + 200 + 700 - 50
  = 5150 cent
```

### Vì sao trần bộ nhớ không mất khi consumer lấy event khỏi queue?

Producer gọi `budget.acquire()` **trước** khi cấp phát `byte[]`. Khi consumer gọi `queue.take()`, event chuyển từ queue sang `batch` nhưng **không trả permit ngay**. Permit chỉ được trả sau khi batch được xử lý trong mô hình. Như vậy, tổng byte payload **đang xếp hàng cộng đang xử lý** vẫn bị khống chế bởi 4 KiB.

Nếu chỉ nhìn `queue.size()`, ta có thể thấy số lượng nhỏ trong khi consumer đang giữ một batch lớn. Do đó, trong production cần theo dõi cả `queuedBytes` và `inFlightBytes` hoặc một **outstanding byte budget** bao phủ toàn bộ thời gian sống cần thiết.

### Giới hạn cần biết trước khi áp dụng thật

1. Đây là **một producer, một consumer, một JVM và nguồn hữu hạn**. Danh sách `SourceRow` đã nằm trong RAM để mô phỏng; khi đọc nguồn thật phải điều tiết cả buffer ở client/connector và số bản ghi chưa được tạo thành `Event`.
2. Byte budget chỉ tính `byte[].length`, chưa gồm `Event`, chuỗi ID, `List`, đối tượng `Future`, network serialization, heap overhead, thread stack hay native memory. Vẫn cần **headroom** và profile heap/RSS.
3. `Semaphore.acquire(n)` giới hạn permit theo `int`; ngân sách hàng GiB hoặc payload vượt giới hạn phải dùng bộ quản lý byte `long` phù hợp hoặc chunking, không cố ép vào số permit nguyên có thể overflow.
4. Một event lớn hơn 4 KiB bị từ chối rõ ràng; production cần quyết định trả lỗi/quarantine hoặc xử lý streaming chunk **không bỏ mất event hợp lệ**.
5. Nếu consumer/sink lỗi, code hủy cả demo và không công bố kết quả. Với dữ liệu thật, không được trả permit đồng nghĩa **ack thành công** khi sink chưa commit; cần timeout, huỷ phối hợp, replay, checkpoint và xử lý partial commit.
6. `finally` trả permit để dọn resource khi demo thất bại, không phải xác nhận ghi thành công. Một queue RAM **không bền vững sau crash**; nguồn phải giữ dữ liệu có thể đọc lại.
7. `System.nanoTime()` dùng cho deadline flush tương đối; `Thread.sleep(10)` chỉ mô phỏng thời gian sink, không đo hiệu năng database.
8. Mã không dedup các `eventId`, không xử lý thay đổi revision hay đa currency. Các quy tắc này phải được đảm bảo upstream hoặc thêm state/logic chính xác.
9. Một producer mà chờ sau khi giữ slot và trước khi lấy byte permit có thể gây head-of-line blocking khi chuyển sang nhiều producer. Production cần cân nhắc cách cấp ngân sách thống nhất và fairness, không mặc định copy nguyên nhiều semaphore cho hàng trăm thread.
10. Giới hạn số bản ghi ở queue **không phải** trần các request ngoài JVM, nếu các stage sau tự tạo request/queue bổ sung; phải điều tiết theo mọi công đoạn.

## 10. Nếu muốn giới hạn thời gian chờ chặt hơn

Một hàng đợi chỉ có `capacity = 160` không tự buộc từng bản ghi chờ dưới 80 ms. Khi downstream giảm công suất, phải có **điều kiện phát hiện và phản ứng**:

- Ghi timestamp **khi enqueue** và **khi dequeue**, dùng đồng hồ đơn điệu để đo `queueWaitMillis`.
- Đặt ngưỡng cảnh báo cho p95/p99 queue wait và tuổi bản ghi lớn nhất, không chỉ số phần tử.
- Nếu độ trễ vượt ngân sách, giảm số job phát vào queue, giảm batch wait, ưu tiên luồng có SLA khác hoặc tăng công suất sink nếu khả thi.
- Với dữ liệu có hạn chót xử lý, quyết định timeout/reject/quarantine phải gắn với hợp đồng; không đơn giản xóa record im lặng.
- Nếu cần ưu tiên task, dùng hàng đợi có chính sách priority/fairness, nhưng phải kiểm chứng đó là thứ tự được phép, không phá keyed ordering của dedup/CEP/CDC.

### Tail latency khi service time biến động

Giả sử 99% request sink mất 10 ms nhưng 1% mất vài giây. Một batch hoặc request chậm có thể kéo theo nhiều bản ghi sau trong queue, khiến **p99 end-to-end latency tăng mạnh** dù thời gian trung bình nhỏ. Cần đưa phân bố service time và retry vào thử nghiệm; không chọn buffer chỉ theo `avgSinkLatency`.

Khi timeout tăng, retry cũng tạo thêm lưu lượng. Nếu mỗi event được retry nhiều lần, `λ_in` hữu hiệu đối với sink có thể cao hơn lượng event nghiệp vụ ban đầu. Backpressure và rate limiter cần giới hạn **cả retry**, không để lỗi kéo theo vòng lặp tăng tải.

## 11. Backpressure khi buffer đầy

Khi không còn slot/byte, hệ thống cần có chính sách rõ ràng:

| Hành vi | Điều xảy ra | Dùng khi nào? |
|---|---|---|
| **Block producer** | Producer chờ cho tới khi còn capacity | Nguồn file/broker có thể tạm dừng an toàn |
| **Pause poll / giảm prefetch** | Giảm tốc đọc dữ liệu vào RAM | Connector hỗ trợ điều tiết nhưng vẫn phải duy trì lease/heartbeat |
| **Reject với tín hiệu retry** | Không nhận thêm request; upstream biết cần gửi lại | API có hợp đồng retry, không xác nhận giả |
| **Durable queue / spill** | Đưa backlog sang disk/object store/broker | Cần giữ dữ liệu khi burst dài; phải có quota/retention |
| **Drop/sampling** | Bỏ bớt record theo chính sách | Chỉ với telemetry được phép mất mẫu, không áp vào tiền/giao dịch |
| **Autoscale/scale sink** | Tăng năng lực tiêu thụ | Khi hạ tầng, state partition và nguồn cho phép |

**Không dùng hàng đợi không giới hạn làm phương án xử lý quá tải.** Trong JVM, điều đó có thể dẫn đến GC kéo dài hoặc `OutOfMemoryError`, khiến tất cả công đoạn và checkpoint cùng thất bại.

### Rate limit và concurrency limit khác nhau

Một API có quota 600 request/phút không thể được bảo vệ chỉ bằng semaphore 10 request đồng thời: nếu mỗi request rất nhanh, tổng request/s vẫn có thể vượt quota. Cần:

- **Concurrency limiter** cho số request đang thực hiện;
- **Rate limiter/token bucket** cho số request khởi tạo theo thời gian;
- **Bounded queue/byte budget** cho số request/payload đang chờ;
- **Timeout/retry budget** để tránh storm khi đích trả 429/503.

Đo connection pool wait, API throttling, sink commit latency và số request retry để biết bottleneck thật, không chỉ CPU của producer.

## 12. Buffer trong batch, streaming và phân tán

### 12.1. Batch hữu hạn

Batch có điểm kết thúc và có thể chia nguồn thành các chunk:

```text
Chunk 1 -> parse -> normalize -> partial aggregate -> commit
Chunk 2 -> parse -> normalize -> partial aggregate -> commit
Chunk 3 -> ...
```

- Dùng chunk theo **số byte hoặc số record**, tránh một file lớn chiếm hết heap.
- Nếu mỗi chunk là đơn vị retry, cần ID, fingerprint nguồn, logic version và kết quả được commit an toàn.
- Khi cuối file còn ít record, **flush phần batch chưa đầy**; không để chúng bị mắc kẹt vì chưa đạt ngưỡng.
- Nếu có xử lý song song, giới hạn số chunk/task outstanding bằng ngân sách byte, không submit cả triệu chunk vào executor.
- Merge partial aggregate **mỗi committed chunk đúng một lần**; nếu source trùng xuyên chunk thì cần dedup theo hợp đồng.

Một batch có thể cho phép buffer lớn hơn vì không có SLA per-event vài chục mili-giây, nhưng vẫn cần kiểm soát checkpoint, RAM và thời gian chạy lại khi lỗi. Không nên chỉ tối đa hóa throughput mà khiến một job bị kill phải xử lý lại cả ngày.

### 12.2. Streaming liên tục

Streaming không có end-of-input tự nhiên. Queue có thể tăng không giới hạn nếu upstream duy trì tốc độ cao hơn sink. Cần:

- Giới hạn input prefetch, số message unacked và request in flight.
- Gắn buffer với backpressure tới source/connector.
- Theo dõi **event-time watermark lag** và **processing lag**, không đồng nhất chúng với queue size.
- Giữ state cửa sổ/join/CEP theo watermark/TTL và allowed lateness; đừng dọn sớm state hợp lệ để nhường RAM cho queue.
- Checkpoint trạng thái, vị trí nguồn và tiến độ sink đủ để khôi phục; queue RAM có thể mất khi crash và nguồn phải replay được.

Một watermark chậm có thể khiến state mở nhiều cửa sổ. Khi đó tổng bộ nhớ dùng không chỉ là queue: **queue + keyed state + timer + snapshot copy** đều cần ngân sách. Giảm queue size có thể làm backpressure xuất hiện sớm hơn, giúp tránh tình trạng state và queue cùng phình quá mức.

### 12.3. Xử lý phân tán

Nếu có 8 worker, mỗi worker cho phép 64 MiB buffer:

```text
Tổng byte buffer theo cấu hình:
  8 × 64 MiB = 512 MiB
```

Nhưng khi autoscale lên 32 worker:

```text
32 × 64 MiB = 2 GiB
```

Tổng yêu cầu đến database/sink cũng tăng. Mỗi worker “chưa đầy queue” **không đảm bảo** hệ thống đích còn khả năng nhận. Cần ngân sách cấp cụm cho RAM, connection/QPS và output throughput.

Đối với keyed stream, một key nóng có thể khiến chỉ một worker đầy buffer, trong khi các worker khác rảnh. Tăng tổng số queue slot không giải quyết được hot key nếu không có thay đổi partitioning hoặc thuật toán partial aggregation giữ đúng ngữ nghĩa. Giám sát p99 queue depth và state theo partition, không chỉ số trung bình toàn cụm.

## 13. Bộ đệm và tính đúng nghiệp vụ

Bộ đệm không được làm thay đổi ý nghĩa của các bước xử lý:

| Công đoạn | Vấn đề khi điều tiết/buffering |
|---|---|
| Chuẩn hóa, lọc thuần | Có thể batch/parallel nếu input và logic version cố định |
| Dedup | Retry hoặc buffer nhiều partition có thể đưa cùng ID đến nhiều lần; cần dedup state/idempotency |
| Join | Cặp đến ở hai queue khác nhau; cần giữ state theo khóa và thời gian, không bỏ vì một queue đầy |
| GroupBy/SUM | Có thể partial aggregate nhưng mỗi record hợp lệ chỉ đóng góp một lần |
| AVG | Phải merge `sum` và `count`, không lấy trung bình các AVG batch |
| COUNT(DISTINCT) | Không cộng distinct của hai batch có trùng ID |
| FIRST/LAST, CEP | Thứ tự hoàn thành batch khác thứ tự event time; cần sequencing |
| Window | Late event, watermark, timer và update/retraction không tự sửa nhờ buffer |
| Sink | Sau timeout có thể đã ghi; retry phải idempotent hoặc có transaction |

Một producer trả permit ngay khi `queue.take()` thành công nhưng consumer chưa ghi sink xong có thể tiếp tục tạo thêm record; nếu buffer downstream không bị giới hạn, số payload vẫn tăng. Tốt hơn là định nghĩa **ranh giới “outstanding” từ lúc tạo record đến lúc được xác nhận** và giới hạn phù hợp với hợp đồng.

### Tránh xác nhận nguồn quá sớm

Đối với message broker, không được ack/commit offset chỉ vì đã đưa message vào một queue RAM. Nếu tiến trình crash, queue biến mất nhưng nguồn có thể tin rằng message đã được xử lý. Thời điểm ack phải theo bảo đảm xử lý nguồn–state–sink, hoặc dữ liệu phải được ghi bền vững vào tầng trung gian trước.

## 14. Sizing theo cả số record, byte, latency và burst

Một cách chọn ứng viên ban đầu:

```text
N_memory = floor(M_buffer / estimatedBytesPerRecord)
N_latency ≈ drainRate × queueWaitBudget
N_target = trần task/connection mà đích chấp nhận

N_candidate <= min(N_memory, N_latency, N_targetOrPolicy)
```

Đây là **bản đồ quyết định sơ bộ**. `N_target` thường là giới hạn **request in flight**, không thể luôn so trực tiếp với số **record đang queue**, nhất là khi mỗi request mang một batch nhiều record. Cần quy đổi về cùng loại đơn vị trước khi lấy `min`.

### Ví dụ tổng hợp

Giả sử:

| Thông số | Giá trị |
|---|---:|
| Queue RAM budget | 128 MiB |
| Record trung bình | 6 KiB |
| Record ở kích thước cao dùng để thử | 24 KiB |
| Sink commit ổn định | 2.000 record/s |
| Queue wait budget (ước lượng) | 80 ms |
| Số record theo RAM trung bình | Khoảng 21.845 |
| Số record theo RAM 24 KiB | Khoảng 5.461 |
| Số record tương ứng 80 ms công việc | Khoảng 160 |

**Ứng viên để thử tải là một buffer nhỏ quanh 160 record**, kết hợp giới hạn byte và flush timeout phù hợp, **không** mặc định lấy 5.461 hoặc 21.845 chỉ vì đủ RAM. Tiếp theo, đo p95/p99 queue wait, số batch và độ trễ ghi thực tế. Nếu burst thường vượt 160 record, phải có backpressure/durable backlog; tăng queue chỉ được cân nhắc khi SLA/latency budget cho phép.

### Không có công thức cố định cho mọi hệ

Khi sink service time thay đổi theo batch size hoặc concurrency, `μ_out` không phải hằng số. Việc tăng batch size từ 100 lên 500 có thể làm throughput tốt hơn nhưng p99 commit tăng, hoặc gây DB transaction lock. Đo dưới đúng phân bố workload, pool, retry và giới hạn production mới xác định được điểm cân bằng.

## 15. Kế hoạch thử nghiệm thực tế

### 15.1. Tạo workload đại diện

Tối thiểu gồm:

1. **Tải ổn định dưới công suất sink:** queue phải không tăng liên tục.
2. **Burst ngắn:** xác nhận buffer hấp thụ tới mức nào, backpressure kích hoạt đúng.
3. **Burst kéo dài hơn sức chứa:** hệ thống chặn/giảm tải hoặc đưa sang durable backlog, không OOM.
4. **Payload lệch kích thước:** gồm record gần trần và record vượt trần; không dựa vào trung bình.
5. **Lưu lượng thấp:** batch phải flush khi hết max wait, không chờ đủ số record.
6. **Sink chậm/thất bại:** timeout, retry và dọn resource không gây mất/hồi sinh record.
7. **Nhiều partition và hot key:** queue bị skew, watermark lag và state không được bỏ sớm.
8. **Crash/restart:** dữ liệu đã ack được lưu/commit theo hợp đồng; dữ liệu chưa ack có thể replay.

### 15.2. Ma trận thử cấu hình

| Cấu hình | Queue records | Byte budget | Batch records | Max wait |
|---|---:|---:|---:|---:|
| A — độ trễ thấp | 64 | 8 MiB | 50 | 20 ms |
| B — cân bằng | 160 | 16 MiB | 200 | 40 ms |
| C — ưu tiên throughput | 512 | 32 MiB | 500 | 100 ms |
| D — thử burst có kiểm soát | 1.024 | 64 MiB | 500 | 40 ms |

Các con số trên **chỉ là phương án thử**. Không có bảo đảm rằng A luôn thấp latency hơn B khi overhead ghi mỗi batch quá lớn; cũng không có bảo đảm D có throughput tốt nhất. Nếu batch size lớn hơn queue capacity, vẫn có thể gom đủ batch theo dòng producer/consumer chạy đồng thời, nhưng cách điều phối phải cho phép; trong nhiều kiến trúc nên đặt batch size phù hợp số phần tử/outstanding thực tế.

### 15.3. Điều kiện chọn cấu hình

Không chỉ chọn cấu hình có record/s lớn nhất. Một tiêu chí đủ tốt có thể là:

- `p99_end_to_end_latency` không vượt SLA;
- `p99_queue_wait` nằm trong ngân sách được phân;
- `process_rss`, heap và GC còn headroom;
- Sink không vượt connection/rate/transaction quota;
- Không có backlog tăng kéo dài ở tải mục tiêu;
- Khi sink lỗi, hệ thống phát tín hiệu backpressure/từ chối đúng;
- Số lượng và tổng dữ liệu cuối đối soát chính xác với nguồn.

Phải thử trong giai đoạn đủ dài để thấy GC, leak, watermark stall và tải biến động. Một lần đo vài giây với bộ dữ liệu nhỏ có thể không phản ánh khi chạy cả ngày.

## 16. Các metric quan trọng

| Metric | Câu hỏi cần trả lời |
|---|---|
| `queue_depth_records` | Có bao nhiêu phần tử đang chờ? |
| `queue_bytes` | Byte payload đang chờ có tăng bất thường? |
| `outstanding_bytes` | Tính cả payload đang chạy và batch chưa commit? |
| `queue_wait_p95/p99` | Buffer tiêu thụ bao nhiêu SLA? |
| `oldest_queue_item_age` | Có item bị kẹt lâu do head-of-line? |
| `input_records_per_second` | Tốc độ nguồn tại các đợt burst |
| `sink_committed_records_per_second` | Công suất thực của đích |
| `batch_records_p50/p99` / `batch_bytes` | Batch có thường quá nhỏ/lớn? |
| `batch_fill_timeout_count` | Bao nhiêu batch flush vì deadline? |
| `producer_block_time` | Backpressure đang ảnh hưởng nguồn bao lâu? |
| `pool_wait` / `sink_latency_p99` | Sink đang nghẽn ở đâu? |
| `retry_rate` / `timeout_rate` | Có retry storm hoặc lỗi dây chuyền? |
| `heap_used` / `rss` / `gc_pause` | Có nguy cơ cạn RAM? |
| `watermark_lag` / `open_windows` | Buffer/backpressure có giữ state streaming? |
| `checkpoint_duration` / `restore_duration` | State và backlog ảnh hưởng khôi phục ra sao? |
| `reconciliation_diff` | Có mất, trùng hoặc nhân bản record? |

Khi đo queue wait, nên ghi timestamp ở đúng thời điểm **được nhận vào queue**. Không lấy event time của dữ liệu làm thời gian enqueue: một giao dịch xảy ra hôm qua nhưng mới được ingest hôm nay không có nghĩa nó đã chờ một ngày **trong queue Java**. Event-time lag và queue-wait là hai metric khác nhau.

**Tránh cardinality quá cao**: không dùng từng `eventId`, `customerId` hoặc payload size duy nhất làm nhãn metric. Dùng histogram/bucket và audit log khi cần truy vết một ID.

## 17. Sai lầm thường gặp

1. **Coi số phần tử là số byte.** Một queue 1.000 record có thể từ vài MiB đến hàng GiB.
2. **Dùng kích thước trung bình làm trần RAM.** Burst gồm nhiều payload lớn vượt ngân sách.
3. **Dành hết heap cho queue.** Quên state, batch, request in flight, GC và checkpoint.
4. **Trả permit ngay khi dequeue.** Batch và sink vẫn giữ payload, tổng outstanding vượt budget.
5. **Tăng buffer để chữa tình trạng sink luôn chậm hơn nguồn.** Chỉ trì hoãn thời điểm đầy.
6. **Áp định luật Little cho hàng đợi đang tăng vô hạn.** Quan hệ trạng thái ổn định không phải công thức giải quyết overload.
7. **Chọn queue theo RAM mà quên SLA.** Đủ bộ nhớ nhưng record chờ nhiều giây.
8. **Cam kết p99 từ phép tính `N/μ` trung bình.** Bỏ biến động service, retry và head-of-line blocking.
9. **Chỉ flush batch khi đủ kích thước.** Record cuối/ít lưu lượng chờ vô hạn.
10. **Chỉ flush theo thời gian, không giới hạn byte.** Một batch vài record khổng lồ vượt request/heap limit.
11. **Dùng queue không giới hạn giữa các stage.** Backpressure bị vô hiệu hóa và GC/OOM.
12. **Chỉ giới hạn request concurrency mà bỏ rate limit.** Có thể vẫn vượt quota API.
13. **Ack message khi mới enqueue vào RAM.** Crash làm mất message đã được xác nhận nhưng chưa xử lý.
14. **Bỏ bản ghi khi queue đầy mà không có hợp đồng mất dữ liệu.** Làm sai tổng hợp, đối soát.
15. **Không tính tổng budget khi autoscale.** Nhiều instance đồng thời làm quá tải sink.
16. **Xóa keyed state để nhường chỗ cho queue.** Join/dedup/window mất dữ liệu còn hiệu lực.
17. **Không phân biệt burst với bottleneck dài hạn.** Chọn buffer quá lớn nhưng không cải thiện công suất.
18. **Chỉ kiểm tra throughput, không so kết quả final.** Retry/overflow/late event làm sai dữ liệu dù hệ thống “nhanh”.

## 18. Bài tập vận dụng

**Bài 1 — Bộ nhớ.** Một pipeline dành 96 MiB cho queue, mỗi payload trung bình 3 KiB nhưng đôi lúc 48 KiB. Tính số record tương ứng theo hai giả định và giải thích vì sao cần byte budget cứng.

**Bài 2 — Ngân sách độ trễ.** SLA end-to-end 300 ms. Parse/normalize cần 40 ms, join trung bình 60 ms, sink 80 ms. Ngân sách queue còn bao nhiêu? Nếu sink xử lý 1.500 record/s, có thể bắt đầu thử queue khoảng bao nhiêu record theo công suất trung bình? Vì sao không phải bảo đảm p99?

**Bài 3 — Burst.** Nguồn 3.500 event/s, sink 2.800 event/s trong năm giây. Có bao nhiêu event backlog tăng theo mô hình tốc độ cố định? Buffer 1.000 record đầy sau bao lâu khi ban đầu rỗng?

**Bài 4 — Sink dừng.** Nguồn 800 event/s, sink ngừng trong hai giây, buffer còn 1.200 slot. Có đủ không? Nếu không, chính sách nào giúp giữ dữ liệu mà không OOM?

**Bài 5 — Microbatch.** `maxBatchRecords=200`, `maxBatchWait=50 ms`, nguồn đều 20 event/s. Vì sao sẽ hiếm khi đủ 200 record trong một lần flush? Thiết kế cách flush phần cuối khi nguồn kết thúc.

**Bài 6 — Java.** Trong `BoundedBufferDemo`, tăng kích thước payload của một record lên 5.000 byte. Chương trình phản ứng thế nào? Đề xuất phương án đọc streaming theo chunk cho payload lớn hợp lệ.

**Bài 7 — Byte vs record.** Một queue còn 100 slot nhưng chỉ còn 8 KiB byte permits. Hai record tiếp theo có payload 6 KiB và 4 KiB. Nếu record 6 KiB chiếm budget trước, điều gì xảy ra với record 4 KiB? Nêu vai trò của fairness, thứ tự lấy permit và backpressure.

**Bài 8 — Permit lifetime.** Consumer lấy ba record 1 KiB ra khỏi queue, đang chờ database commit. Vì sao không nên trả ba KiB permit ngay sau `take()` nếu mục tiêu là giới hạn byte chưa hoàn tất?

**Bài 9 — Đa tầng.** Một pipeline có input queue 32 MiB, enrichment queue 64 MiB, batch buffer 16 MiB và serialization có thể tạo thêm một bản sao 16 MiB. Tính ngân sách tối thiểu theo giả định các vùng cùng đầy và nêu các overhead chưa tính.

**Bài 10 — Little.** Tốc độ ổn định 2.000 event/s, trung bình 150 event đang chờ queue. Ước lượng thời gian chờ trung bình. Vì sao không suy ngay ra p99?

**Bài 11 — Streaming.** Một partition bị chậm làm watermark đứng yên, state của cửa sổ tăng. Vì sao giảm queue không đồng nghĩa có thể xóa state? Nêu metric cần quan sát và hướng điều tiết.

**Bài 12 — Nhiều instance.** Có 10 worker mỗi worker 64 MiB queue, autoscale lên 25 worker. Tổng budget queue thay đổi ra sao? Nếu sink vẫn chỉ nhận 2.000 event/s, scale worker có chắc cải thiện độ trễ không?

**Bài 13 — Tính đúng.** Sink đã ghi 100 record nhưng client timeout trước khi xác nhận. Nếu cả batch được gửi lại, điều gì có thể xảy ra? Thiết kế idempotency key/transaction/checkpoint để retry an toàn.

**Bài 14 — Thử tải.** Xây dựng ma trận 4 cấu hình queue size/batch size/flush timeout; chọn metric để kết luận cấu hình tối ưu dưới SLA p99 250 ms và heap budget 256 MiB.

**Bài 15 — Dedup xuyên stage.** Nguồn có cùng `eventId` ở hai partition. Hai queue riêng được xả theo thứ tự khác nhau. Tại sao việc mỗi queue giới hạn byte không bảo đảm dedup chính xác? Nêu state/partitioning cần thiết.

**Bài 16 — Ưu tiên và fairness.** Cùng một queue chứa thanh toán cần xác nhận trong 100 ms và báo cáo telemetry có SLA 5 giây. Thiết kế hàng đợi riêng hoặc scheduler để không làm mất thứ tự bắt buộc theo ID và không khiến nhóm telemetry bị đói hoàn toàn.

### Gợi ý bài 2 và bài 3

Với bài 2:

```text
Queue budget = 300 - 40 - 60 - 80 = 120 ms
1.500 record/s × 0,120 s ≈ 180 record
```

`180` là ứng viên sơ bộ. Phải đo p95/p99 thực tế và có headroom; nếu 60/80 ms là thời gian trung bình trong khi SLA là p99, phép trừ ấy **không** tạo một ngân sách p99 chính xác.

Với bài 3:

```text
Chênh lệch = 3.500 - 2.800 = 700 event/s
Backlog sau 5 s = 700 × 5 = 3.500 event
Buffer 1.000 record đầy sau ≈ 1.000/700 = 1,43 s
```

Nếu upstream có backpressure, tốc độ nhận hiệu dụng có thể giảm trước thời điểm trên. Khi queue đầy, cần điều tiết thay vì tiếp tục đặt dữ liệu vào RAM không giới hạn.

## 19. Ghi nhớ

**Bộ đệm tốt là bộ đệm bảo vệ đồng thời độ trễ và bộ nhớ, không chỉ có nhiều slot.** Hãy đo byte record (kể cả phần đuôi lớn), state và payload đang xử lý; dành một ngân sách RAM có dự phòng; ước lượng mức chờ theo throughput trong điều kiện ổn định và kiểm chứng bằng p95/p99 trên workload thực. Bộ đệm có thể hấp thụ burst nhưng **không tạo công suất mới** khi sink liên tục chậm hơn nguồn.

Trong module **DATA_PROCESSING**, nên giới hạn **cả số phần tử và byte outstanding**, lựa chọn batch theo **records/bytes/maxWait**, trả ngân sách sau khi payload được xử lý đúng và dùng backpressure tới nguồn khi downstream không đủ khả năng. Với batch phải flush phần cuối; với streaming cần giữ state/window và offset đúng hợp đồng; với phân tán phải tính quota toàn cụm và hot partition. Cuối cùng, kiểm chứng không chỉ throughput/RAM mà còn **tổng hợp, dedup, join, retry, checkpoint và kết quả đã commit** để bảo đảm pipeline vẫn đúng khi buffer đầy, sink chậm hoặc hệ thống phải khôi phục sau lỗi.
