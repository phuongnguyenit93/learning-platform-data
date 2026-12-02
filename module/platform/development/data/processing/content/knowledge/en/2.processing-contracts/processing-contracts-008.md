# Quy định độ trễ, thời hạn hoàn thành và mức tài nguyên

Trong một pipeline **DATA_PROCESSING**, việc chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp dữ liệu chỉ được xem là đáp ứng yêu cầu vận hành khi kết quả **đúng**, **xuất hiện đủ sớm** và **được tạo ra trong giới hạn tài nguyên cho phép**. Một luồng xử lý chạy chính xác nhưng cập nhật báo cáo chậm 15 phút, hoặc một batch hoàn tất đúng giờ bằng cách sử dụng hết bộ nhớ của máy chủ, đều có thể vi phạm hợp đồng xử lý.

Chủ đề này thuộc chương **Hợp đồng xử lý**: cách chuyển yêu cầu chung như “xử lý nhanh, không quá tải” thành điều khoản đo được, có điểm bắt đầu/kết thúc, ngưỡng chấp nhận, cơ chế xử lý khi vi phạm và phép kiểm chứng. Các quy tắc áp dụng cho chương trình Java sử dụng Collections, Stream API, cho batch định kỳ, streaming và pipeline chạy phân tán.

## 1. Phân biệt ba loại cam kết

| Điều khoản | Câu hỏi cần trả lời | Cách biểu diễn | Điều kiện vi phạm điển hình |
|---|---|---|---|
| **Độ trễ (latency)** | Một bản ghi hoặc yêu cầu phải chờ bao lâu từ lúc được nhận đến lúc kết quả có thể sử dụng? | p95 ≤ 2 giây; p99 ≤ 5 giây trong mỗi cửa sổ đo 1 giờ | Nhiều bản ghi bị tồn trong hàng đợi hoặc đợi ghi kết quả |
| **Thời hạn hoàn thành (deadline)** | Công việc hoặc một lần chạy phải kết thúc trước mốc nào? | Batch 02:00 phải hoàn tất trước 02:10, múi giờ Asia/Ho_Chi_Minh | Batch vẫn đang chạy sau 02:10 dù tốc độ xử lý trung bình đạt yêu cầu |
| **Ngân sách tài nguyên (resource budget)** | Pipeline được phép dùng tối đa bao nhiêu CPU, RAM, dung lượng đĩa, kết nối và tác vụ đồng thời? | Tối đa 4 vCPU, 4 GiB RAM và 16 kết nối đến nguồn đích trên mỗi instance | Tăng song song làm vượt RAM hoặc số kết nối cho phép |

Những đại lượng liên quan nhưng **không thay thế cho nhau**:

- **Throughput** là số bản ghi xử lý được trong một đơn vị thời gian, ví dụ 2.000 bản ghi/giây. Throughput cao không bảo đảm từng bản ghi có độ trễ thấp.
- **Queueing delay** là thời gian chờ trước khi được xử lý. **Processing time** là thời gian thực thi công việc; **sink/commit delay** là thời gian để đầu ra được ghi và có thể đọc. Hợp đồng độ trễ đầu cuối thường bao gồm cả ba.
- **Lag/backlog** thể hiện khối lượng hoặc độ tuổi dữ liệu chưa theo kịp nguồn vào. Lag thường là chỉ báo sớm cho nguy cơ vi phạm độ trễ.
- **Timeout** là giới hạn chờ của một thao tác cụ thể. **Deadline** là thời điểm cuối cùng mà *toàn bộ công việc* phải hoàn thành; thêm nhiều timeout không được làm vượt deadline chung.
- **Freshness** là mức độ mới của dữ liệu mà người dùng thấy. Với tổng hợp theo cửa sổ, thời điểm có kết quả tạm thời và thời điểm có kết quả cuối cùng có thể khác nhau.

Với luồng sự kiện, cần tách **độ trễ xử lý** (từ lúc hệ thống nhận bản ghi đến khi cập nhật đầu ra) khỏi **độ trễ theo thời gian sự kiện** (từ timestamp thực sự phát sinh sự kiện đến đầu ra). Nếu thiết bị ngoại tuyến và gửi sự kiện trễ 10 phút, pipeline xử lý bản ghi trong 300 ms vẫn không khiến dữ liệu “mới” so với thời điểm sự kiện.

## 2. Xác định ranh giới phép đo trước khi chọn ngưỡng

Một hợp đồng có thể kiểm thử cần nêu rõ **đối tượng đo**, **điểm bắt đầu**, **điểm kết thúc**, **đơn vị**, **cửa sổ thống kê** và **cách tính khi lỗi**.

| Kiểu xử lý | Điểm bắt đầu đề xuất | Điểm kết thúc đề xuất | Điểm dễ bị bỏ sót |
|---|---|---|---|
| Batch theo lịch | Thời điểm batch được lịch trình kích hoạt | Kết quả đã commit và sẵn sàng cho bên sử dụng | Chờ tài nguyên, đọc input, ghi kết quả, retry |
| Batch theo lô nhận vào | Thời điểm lô được chấp nhận | Toàn bộ lô được commit hoặc được đánh dấu thất bại | Một số bản ghi thành công nhưng lô chưa hoàn tất |
| Streaming từng sự kiện | Sự kiện hợp lệ được ingress chấp nhận | Cập nhật tương ứng đã commit/hiển thị ở sink | Chờ hàng đợi, batch nội bộ, cập nhật trạng thái, ghi sink |
| Streaming theo cửa sổ | Một cửa sổ đủ điều kiện đóng theo chính sách event-time/watermark | Kết quả cuối cùng của cửa sổ đã ghi xong | Allowed lateness và thời gian chờ watermark |
| Pipeline phân tán | Mốc nhận yêu cầu ở biên hệ thống | Tất cả công đoạn cần thiết đã xác nhận kết quả | Chuyển mạng, shuffle, retries, dữ liệu lệch partition |

Ví dụ với pipeline đơn hàng:

```text
Nguồn sự kiện
    |
    v
[Nhận/ack] -> [Hàng đợi] -> [Chuẩn hóa/lọc] -> [Join dữ liệu tham chiếu]
                                                |
                                                v
                              [Gom nhóm/tổng hợp trạng thái]
                                                |
                                                v
                                      [Ghi & commit kết quả]
                                                |
                                                v
                                        [Có thể truy vấn]
```

Nếu hợp đồng nói “độ trễ từ lúc nhận đến khi có thể truy vấn”, đồng hồ bắt đầu ở **nhận/ack** và kết thúc ở **commit/có thể truy vấn**. Chỉ đo thời gian chạy `map` hoặc `collect` trong Java sẽ thiếu thời gian xếp hàng, đọc/ghi và các phụ thuộc bên ngoài.

**Quy tắc đo thời gian:**

1. Trong **một tiến trình**, đo khoảng thời gian bằng đồng hồ đơn điệu như `System.nanoTime()`; không dùng `System.currentTimeMillis()` để suy diễn khoảng thời gian nếu đồng hồ hệ thống có thể được chỉnh.
2. Qua **nhiều máy**, cần gắn correlation ID/trace ID và timestamp từ các đồng hồ được đồng bộ; theo dõi sai lệch đồng hồ. Không trừ trực tiếp giá trị `System.nanoTime()` của hai tiến trình/máy khác nhau.
3. Ghi metric cho **toàn bộ tập bản ghi thuộc phạm vi**. Nếu chỉ tính bản ghi thành công, những bản ghi bị rơi, timeout hoặc không bao giờ có kết quả sẽ bị che khuất; cần đo riêng tỷ lệ thành công, kết quả thiếu và deadline miss.
4. Xác định cách tính percentile và kỳ đo (ví dụ nearest-rank trên mọi sự kiện hợp lệ được nhận trong 1 giờ, có ít nhất 10.000 mẫu). p95 ≤ 2 giây chỉ nói ít nhất khoảng 95% mẫu nằm trong ngưỡng, **không** cam kết mọi mẫu đều ≤ 2 giây.

## 3. Viết điều khoản thành hợp đồng kiểm chứng được

Giả sử một dịch vụ tổng hợp đơn hàng nhận trung bình **2.000 sự kiện/giây**, có lúc đạt **5.000 sự kiện/giây trong 30 giây**. Kết quả là tổng doanh thu theo nhóm đã được chuẩn hóa, lọc, join dữ liệu danh mục, tổng hợp và ghi vào một nơi truy vấn được.

Một mô tả hợp đồng minh họa:

```yaml
contract: order-summary-v1
mode: streaming
input_scope: accepted_valid_order_events
output: committed_queryable_aggregates
measurement:
  start: ingress_accepted
  end: aggregate_committed
  period: rolling_1h
  latency_percentile_method: nearest_rank
  min_samples: 10000
latency_slo:
  p95_ms: 2000
  p99_ms: 5000
  missing_or_failed_result: count_as_failure_separately
load_envelope:
  sustained_events_per_second: 2000
  burst_events_per_second: 5000
  max_burst_seconds: 30
resource_limit_per_instance:
  cpu_vcpu: 4
  resident_memory_mib: 4096
  max_in_flight_tasks: 8
  max_queued_events: 10000
  max_spill_disk_gib: 20
  max_sink_connections: 16
overload_policy:
  action: backpressure_or_explicit_rejection
  retries: bounded_and_idempotent
```

Đây là **cấu trúc tham khảo để trao đổi yêu cầu**, không phải cú pháp cấu hình mặc định của Java Stream API hay của một nền tảng cụ thể. Các con số là **giả định thiết kế cần được đo tải xác nhận**, không phải năng lực đã được chứng minh.

Trong hợp đồng thực tế, cần bổ sung chủ sở hữu SLO, nơi ghi nhận metric, thời gian bắt đầu áp dụng, chính sách downtime, tỷ lệ lỗi cho phép, cách phân biệt sự kiện hợp lệ/bị từ chối và tổng số instance được cấp. Giới hạn CPU/RAM “trên mỗi instance” phải đi cùng giới hạn số instance nếu cần ràng buộc **tổng chi phí**.

### Hợp đồng riêng cho batch

Ví dụ batch đối soát tối đa 2 triệu dòng, chạy hằng ngày lúc **02:00 Asia/Ho_Chi_Minh**:

| Thuộc tính | Quy định minh họa |
|---|---|
| Kích hoạt | 02:00 mỗi ngày, theo lịch đã cấu hình |
| Deadline | 02:10 cùng ngày, gồm cả chờ xếp lịch, đọc dữ liệu, xử lý, ghi và commit |
| Điều kiện thành công | Toàn bộ dữ liệu thuộc snapshot đầu vào đã được kiểm tra và kết quả được commit atomically hoặc theo cơ chế bảo đảm nhất quán đã định |
| Giới hạn tài nguyên của job | Tối đa 4 vCPU, 4 GiB bộ nhớ cư trú, 20 GiB đĩa spill/checkpoint |
| Quá deadline | Đánh dấu lần chạy thất bại/late, phát cảnh báo, giữ kết quả đã công bố trước đó theo chính sách; retry chỉ khi còn thời gian và bảo đảm idempotency |

Batch “đọc xong 2 triệu dòng” chưa phải là “hoàn thành” nếu bảng kết quả chưa commit. Nếu hệ thống cho phép công bố từng phần, phải mô tả rõ mức độ nhất quán và cách người đọc nhận biết phần thiếu.

## 4. Phân bổ ngân sách thời gian theo từng công đoạn

Giả sử mục tiêu vận hành là độ trễ đầu cuối khoảng **2.000 ms**. Một bảng ngân sách ban đầu có thể dùng để tìm nút thắt:

| Công đoạn | Ngân sách tham khảo |
|---|---:|
| Ingress và chờ hàng đợi | 250 ms |
| Chuẩn hóa, lọc, biến đổi | 200 ms |
| Join dữ liệu tham chiếu | 400 ms |
| Gom nhóm và cập nhật trạng thái | 350 ms |
| Ghi, commit, xác nhận đầu ra | 600 ms |
| Dự phòng biến động | 200 ms |
| **Tổng** | **2.000 ms** |

Bảng này là **phân bổ mục tiêu kỹ thuật**, không chứng minh được p95 đầu cuối ≤ 2.000 ms chỉ bằng cách cộng các p95 riêng lẻ: percentile của tổng không nhất thiết bằng tổng percentile. Hãy đo độ trễ đầu cuối thực tế, đồng thời dùng từng công đoạn để tìm nguyên nhân.

Nếu một công đoạn gọi dịch vụ ngoài, timeout của nó cần được ràng buộc vào **thời gian còn lại**. Ví dụ từ deadline 2.000 ms, sau khi đã tiêu 1.550 ms thì chỉ còn 450 ms cho mọi thao tác còn lại (kể cả ghi kết quả). Không hợp lý khi bắt đầu một retry mất tối đa 1 giây chỉ vì timeout mặc định của HTTP client là 1 giây.

Trong xử lý phân tán, ngân sách phải tính cả network hop, serialize/deserialize, shuffle, barrier, checkpoint và skew giữa các partition. Thời gian hoàn tất của một stage thường bị quyết định bởi worker chậm nhất, không phải trung bình tất cả worker.

## 5. Ràng buộc tài nguyên vào thuật toán và tải thực tế

Với Java Collections và Stream API, các lời gọi `filter`, `map`, `groupingBy` và `joining` có hành vi tài nguyên khác nhau:

| Cách xử lý | Đặc tính tài nguyên cần xem xét | Rủi ro thường gặp |
|---|---|---|
| `filter` / `map` tuần tự | Thường xử lý tuyến tính theo số phần tử; vẫn phải lưu ý bộ sưu tập đầu vào/đầu ra | `toList()` vật chất hóa kết quả trong RAM |
| `groupingBy` / `toMap` | Bộ nhớ tăng theo số khóa phân biệt và trạng thái tích lũy | Cardinality cao làm đầy heap |
| Join in-memory bằng hash map | Cần bộ nhớ cho tập được đánh chỉ mục | Hai tập lớn hơn dự tính, khóa lệch hoặc giá trị trùng |
| `parallelStream()` | Dùng nhiều luồng trong common ForkJoinPool; hiệu quả phụ thuộc chi phí xử lý và tính kết hợp của phép toán | Tranh chấp CPU, tăng áp lực cấp phát/GC, can thiệp công việc khác |
| Batch chia trang/chunk | Giới hạn số bản ghi giữ cùng lúc nếu thuật toán hỗ trợ | Chunk quá lớn gây áp lực bộ nhớ; quá nhỏ tăng overhead |
| Streaming có state/window | Bộ nhớ phụ thuộc số khóa, số cửa sổ đang mở, TTL và dữ liệu trễ | State phình ra khi watermark không tiến hoặc thiếu cleanup |

Ví dụ: với **100.000 khóa**, **3 cửa sổ còn hoạt động** và giả định **300 byte trạng thái hữu dụng cho mỗi cặp khóa–cửa sổ**, riêng phần trạng thái ước tính:

```text
100.000 khóa × 3 cửa sổ × 300 byte = 90.000.000 byte
                                     ≈ 85,8 MiB
```

Đó **không phải** lượng RAM thực sử dụng: phải cộng overhead object/hash table của JVM, buffer, GC, serialization, metadata, bộ nhớ off-heap và state của các phép join. Phải đo bằng profiling/metric trên dữ liệu có cardinality tương tự sản xuất và có biên an toàn.

Một giới hạn tài nguyên hữu ích phải mô tả cả **giới hạn cứng**, **ngưỡng cảnh báo** và **cách phản ứng**. Chẳng hạn:

- Memory RSS cảnh báo ở 75% và 90% giới hạn 4 GiB; khi gần ngưỡng, giảm concurrency hoặc chuyển sang xử lý theo chunk/spill có kiểm soát.
- Giới hạn 16 kết nối sink; dùng connection pool và hàng đợi có kích thước cố định để không tăng kết nối theo số sự kiện.
- Cấu hình tối đa 8 tác vụ đang xử lý đồng thời; kiểm chứng rằng 8 tác vụ cùng lúc vẫn nằm trong ngân sách CPU/RAM.
- Giới hạn hàng đợi 10.000 sự kiện; khi đầy, kích hoạt backpressure hoặc từ chối rõ ràng. Không tự động coi “đưa vào queue thành công” là “đã xử lý thành công”.

Việc tăng thêm thread/worker đôi khi làm **độ trễ cao hơn** do contention, GC hoặc nghẽn hệ thống đích. Thay vì tăng song song vô hạn, tối ưu thuật toán, kích thước batch và dung lượng downstream dựa trên số liệu.

### Ví dụ tính backlog khi nguồn vào tăng đột biến

Giả sử nguồn vào tăng lên 5.000 sự kiện/giây, nhưng pipeline chỉ xử lý bền vững được 4.000 sự kiện/giây. Sau 30 giây:

```text
Tốc độ backlog tăng = 5.000 - 4.000 = 1.000 sự kiện/giây
Backlog mới sau 30 giây = 1.000 × 30 = 30.000 sự kiện
Thời gian phục vụ 30.000 sự kiện ở 4.000/s ≈ 7,5 giây
```

Đây là phép tính giản lược (giả sử không có thay đổi công suất và không tính lượng sự kiện mới tiếp tục đến). Nó cho thấy backlog mới **vượt giới hạn queue 10.000** và riêng thời gian chờ có thể đã phá SLO 2 giây. Hệ thống cần backpressure, cấp thêm năng lực xử lý trong hạn mức, điều chỉnh hợp đồng tải hoặc từ chối có ghi nhận; không thể chỉ tăng timeout để giải quyết.

Định luật Little `L = λ × W` (khi hệ thống ổn định, trung bình dài hạn) cũng hữu ích để ước lượng số yêu cầu đang nằm trong hệ thống: nếu thông lượng 2.000/s và **độ trễ trung bình** 0,3 s, số yêu cầu đang xử lý/chờ trung bình khoảng 600. Không thay `W` bằng p95 hoặc áp dụng định luật cho tình huống backlog đang tăng không ổn định.

## 6. Thực thi deadline trong Java

Ví dụ dưới đây cho thấy một **bước tổng hợp trong batch** phải tôn trọng ngân sách thời gian từ lúc gửi tác vụ đến lúc trả kết quả. Nó lọc bản ghi không hợp lệ rồi cộng giá trị theo khóa bằng Stream API:

```java
import java.time.Duration;
import java.util.List;
import java.util.Map;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;
import java.util.stream.Collectors;

public final class BoundedAggregation {
    record Item(String group, long amount) {}

    static Map<String, Long> aggregate(
            List<Item> items,
            Duration budget)
            throws InterruptedException, ExecutionException, TimeoutException {

        long budgetNs = budget.toNanos();
        if (budgetNs <= 0) {
            throw new IllegalArgumentException("Budget must be positive");
        }

        ExecutorService executor = Executors.newSingleThreadExecutor();
        long startedNs = System.nanoTime(); // Bao gồm cả thời gian xếp hàng.
        Future<Map<String, Long>> task = executor.submit(() ->
                items.stream()
                     .filter(it -> it.group() != null && it.amount() >= 0)
                     .collect(Collectors.groupingBy(
                             Item::group,
                             Collectors.summingLong(Item::amount))));

        try {
            long elapsedNs = System.nanoTime() - startedNs;
            long remainingNs = budgetNs - elapsedNs;
            if (remainingNs <= 0) {
                throw new TimeoutException("Aggregation deadline exceeded");
            }
            return task.get(remainingNs, TimeUnit.NANOSECONDS);
        } catch (TimeoutException ex) {
            task.cancel(true); // Yêu cầu hủy khi hết thời gian.
            throw ex;
        } catch (InterruptedException ex) {
            task.cancel(true);
            Thread.currentThread().interrupt();
            throw ex;
        } finally {
            executor.shutdownNow();
        }
    }
}
```

**Giới hạn của ví dụ:** `Future.cancel(true)` chỉ gửi tín hiệu ngắt; một phép tính hoặc lời gọi I/O không hỗ trợ interruption có thể tiếp tục chạy. `shutdownNow()` cũng không bảo đảm luồng dừng tức thì. Trong sản xuất nên chia công việc thành các phần có thể hủy, kiểm tra interruption định kỳ, đặt timeout riêng cho I/O và giới hạn số task/queue bằng executor dùng chung được cấu hình. Với toán tử tổng hợp rất lớn, cần kiểm soát memory/state thay vì kỳ vọng deadline tự hạn chế RAM.

Đồng hồ ví dụ bắt đầu khi tác vụ được submit, **chưa bao gồm** bước tải `items` từ nguồn. Để đo deadline batch đầu cuối, khởi tạo deadline từ mốc kích hoạt thật, truyền thời gian còn lại qua mọi bước đọc → biến đổi → join → ghi/commit. Trong hệ thống thực, thời gian đo còn cần được ghi vào metric/histogram.

Một cách tránh sai lầm phổ biến: khi job có deadline 02:10, job retry lúc 02:09:59 không được nhận lại timeout mặc định 10 phút. Nó chỉ còn khoảng 1 giây (trừ thời gian commit dự kiến); hệ thống nên quyết định bỏ retry, đánh dấu late/failure và đưa bản ghi vào luồng xử lý lại có kiểm soát.

## 7. Với streaming: trạng thái, cửa sổ và backpressure

Trong streaming, deadline thường là cam kết **liên tục trên từng sự kiện hoặc kết quả cửa sổ**, không có một “job kết thúc” như batch:

- Với **cập nhật tức thời**, có thể cam kết “p95 sự kiện hợp lệ được nhận đến khi trạng thái tổng hợp có thể đọc ≤ 2 giây”.
- Với **kết quả cửa sổ cuối cùng**, phải mô tả kích thước cửa sổ, thời gian sự kiện (event time), chính sách watermark và allowed lateness. Ví dụ cửa sổ 1 phút, được phép nhận sự kiện trễ thêm 30 giây thì thời gian công bố kết quả cuối có thể lớn hơn 2 giây sau sự kiện; không dùng SLO cập nhật tạm thời để cam kết kết quả đã chốt.
- Khi **watermark đứng yên** vì một partition không tiến, state có thể bị giữ lâu, tăng memory và đẩy lùi thời hạn kết quả cửa sổ. Hợp đồng phải quy định giới hạn chờ, idle-partition handling và hành vi với bản ghi quá trễ.
- Khi downstream chậm, dùng **bounded queue và backpressure** để tốc độ nhận dữ liệu phù hợp năng lực xử lý. Nếu không thể nhận thêm, phản hồi lỗi/từ chối minh bạch hoặc chuyển vào nơi lưu bền vững theo thỏa thuận; không âm thầm bỏ bản ghi đã xác nhận tiếp nhận.
- Dữ liệu trùng do retry cần xử lý qua event ID, idempotent sink hoặc cơ chế dedup có phạm vi xác định. Hạn chế retry và checkpoint phải cùng tôn trọng deadline, throughput và dung lượng state.

Trong xử lý phân tán, bổ sung các giới hạn **theo partition**, **theo worker** và **toàn cụm**. Một partition mang 80% khóa nóng có thể làm chậm đầu cuối dù CPU trung bình toàn cụm còn thấp. Theo dõi p95/p99 theo partition, queue age, thời gian shuffle, số lần retry, trạng thái checkpoint và GC pause giúp phát hiện tình huống này.

## 8. Đo lường và cảnh báo

Các metric tối thiểu nên có:

| Metric | Loại | Dùng để |
|---|---|---|
| `end_to_end_latency_seconds` | Histogram | Tính p50/p95/p99 theo cửa sổ và theo loại dữ liệu |
| `queue_wait_seconds`, `processing_seconds`, `sink_commit_seconds` | Histogram | Chỉ ra phần làm tăng độ trễ |
| `records_accepted_total`, `records_committed_total`, `records_failed_total` | Counter | Đối soát đầu vào/đầu ra, tránh bỏ sót trường hợp lỗi |
| `deadline_miss_total`, `timeout_total` | Counter | Đánh giá số lần vi phạm và hiệu quả chính sách retry |
| `queue_depth`, `oldest_event_age_seconds`, `consumer_lag` | Gauge | Cảnh báo nguy cơ nghẽn và dữ liệu lỗi thời |
| `process_cpu_usage`, `process_resident_memory_bytes`, `jvm_gc_pause_seconds` | Gauge/histogram | Kiểm soát CPU/RAM và ảnh hưởng của GC |
| `spill_disk_bytes`, `state_size_bytes`, `sink_connections_active` | Gauge | Giám sát tài nguyên không thể hiện chỉ qua heap |
| `window_finalization_delay_seconds`, `late_event_total` | Histogram/counter | Xác minh chính sách event-time/window |

Không gắn `event_id` hoặc `order_id` vào **nhãn metric** vì cardinality rất cao; dùng log/trace có giới hạn lấy mẫu và correlation ID khi cần truy vết. Ngược lại, nhãn có cardinality thấp như pipeline, stage, outcome hoặc lớp partition có thể giúp phân tích.

Cảnh báo nên kết hợp **nguyên nhân sớm** (queue age tăng, RAM gần giới hạn, sink chậm) với **vi phạm trực tiếp** (p95/p99 vượt ngưỡng, deadline miss, bản ghi không commit). Kiểm tra cả tỷ lệ lỗi/mất dữ liệu: một pipeline có thể trông rất nhanh nếu nó từ chối mọi sự kiện chậm hoặc chỉ báo cáo latency của kết quả thành công.

## 9. Kiểm chứng hợp đồng bằng các tình huống cụ thể

Một bảng nghiệm thu tham khảo:

| Tình huống | Thao tác kiểm thử | Điều cần xác minh |
|---|---|---|
| Tải ổn định | Đưa vào 2.000 sự kiện/giây đủ lâu để đo kỳ 1 giờ | p95/p99 đầu cuối đúng ngưỡng, không thiếu kết quả, không vượt giới hạn instance |
| Burst | Đưa 5.000 sự kiện/giây trong 30 giây | Backpressure/từ chối đúng hợp đồng; queue không tăng vô hạn; thống kê rõ độ trễ và tỷ lệ thành công |
| Sink chậm | Tăng độ trễ commit hoặc giới hạn kết nối sink | Timeout tuân theo thời gian còn lại, retry có giới hạn, không ghi trùng |
| Batch chậm | Cố tình làm công đoạn join hoặc commit kéo dài qua 02:10 | Đánh dấu deadline miss; không công bố kết quả thiếu theo cách gây hiểu nhầm |
| State nhiều khóa | Tăng số khóa phân biệt, nhiều cửa sổ cùng tồn tại | Bộ nhớ, spill, checkpoint, GC nằm trong ngưỡng và có hành vi khi gần đầy |
| Dữ liệu muộn/trùng | Gửi sự kiện event-time cũ và duplicate ID | Chính sách watermark, dedup, allowed lateness và kết quả cuối nhất quán |
| Lỗi worker/partition | Ngắt worker, làm lệch tải giữa các partition | Khôi phục đúng chính sách, không mất/nhân đôi kết quả, quan sát được latency tail |

Khi thực hiện load test, cố định kích thước bản ghi, phân bố khóa, tỷ lệ bản ghi bị lọc, hit/miss của join, cấu hình JVM/GC, số partition, cấu hình sink và thời lượng warm-up. Chỉ so sánh hai lần đo khi những yếu tố này đủ tương đương. Đặt **ngưỡng cảnh báo dưới ngưỡng vi phạm** để có thời gian điều chỉnh.

## 10. Những lỗi thiết kế thường gặp

1. **Đo mỗi thời gian CPU hoặc riêng hàm `collect`.** Cần đo từ ingress đến sink commit để phản ánh trải nghiệm thực tế.
2. **Đặt p95 nhưng bỏ p99 và tỷ lệ lỗi.** Tail latency, timeout và bản ghi không có kết quả có thể vẫn gây gián đoạn nghiêm trọng.
3. **Nhầm timeout cục bộ với deadline tổng.** Mỗi bước phải nhận ngân sách thời gian còn lại; retry không được làm quá thời hạn chung.
4. **Tăng `parallelStream()` để chữa mọi vấn đề.** Vấn đề có thể nằm ở cardinality, join, dữ liệu lệch partition, GC hoặc giới hạn sink.
5. **Dùng queue không giới hạn để hấp thu burst.** Queue chỉ chuyển áp lực thành memory và thời gian chờ nếu tốc độ vào liên tục cao hơn tốc độ ra.
6. **Giữ state mãi khi cửa sổ chưa đóng.** Phải có watermark, TTL, xử lý partition idle và chính sách sự kiện muộn phù hợp tính đúng đắn.
7. **Đánh dấu thành công trước khi commit.** Kết quả phải sẵn sàng theo đúng tiêu chí đầu ra của hợp đồng; batch/stream không được lẫn giữa “đã tính” và “đã công bố”.

## 11. Checklist trước khi chấp nhận một hợp đồng xử lý

- [ ] Đã nêu rõ pipeline, phiên bản, chủ sở hữu, loại batch/streaming/phân tán, tập input hợp lệ và đầu ra cần có.
- [ ] Có mốc bắt đầu/kết thúc quan sát được; xác định rõ timezone hoặc nguồn đồng hồ, phạm vi queue/network/retry/commit.
- [ ] Có latency SLI, ngưỡng p95/p99, kỳ đo, cách tính percentile và chính sách bản ghi lỗi/mất.
- [ ] Với batch, có mốc deadline và tiêu chí hoàn thành/commit; với window, có watermark, allowed lateness và thời điểm kết quả cuối.
- [ ] Có envelope tải bình thường/burst và hạn mức CPU, bộ nhớ, disk, kết nối, concurrency, queue (theo instance và toàn hệ thống nếu cần).
- [ ] Có phản ứng rõ ràng khi quá tải/quá hạn: backpressure, từ chối, retry, cancel, cảnh báo, giữ nhất quán và phục hồi.
- [ ] Có metric, trace, kiểm thử tải/burst/lỗi, đối soát bản ghi và số liệu chứng minh các giới hạn đạt được.

**Kết luận:** Hợp đồng xử lý hữu ích khi một yêu cầu như “dữ liệu phải có nhanh” được diễn đạt thành **độ trễ đo từ đâu đến đâu**, **kết quả phải hoàn tất trước mốc nào**, **pipeline được phép dùng bao nhiêu tài nguyên**, và **điều gì xảy ra khi không đáp ứng**. Cần đo những ràng buộc này trên toàn pipeline chuẩn hóa → lọc → biến đổi → join → tổng hợp → commit, trong cả điều kiện bình thường lẫn tải tăng đột biến.
