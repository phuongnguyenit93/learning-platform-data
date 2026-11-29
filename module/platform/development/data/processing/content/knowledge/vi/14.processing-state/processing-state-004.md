# Bộ đệm, bảng băm và hàng đợi trong xử lý dữ liệu

## 1. Vì sao pipeline cần giữ trạng thái trong khi xử lý?

Trong module **DATA_PROCESSING**, dữ liệu được đọc từ nguồn rồi đi qua chuẩn hóa, lọc, biến đổi, sắp xếp, join, gom nhóm và tổng hợp bằng Java Collections, Stream API hoặc công cụ xử lý batch, streaming và phân tán. Không phải bước nào cũng có thể hoàn tất ngay khi nhận một bản ghi. Đôi khi pipeline phải **giữ tạm dữ liệu**, **ghi nhớ một khóa đã thấy** hoặc **chờ tài nguyên xử lý**.

Ví dụ dịch vụ tiếp nhận sự kiện đơn hàng:

- Nguồn phát sự kiện nhanh hơn tốc độ ghi xuống database; cần một **hàng đợi có giới hạn** để tách nhịp đọc và ghi.
- Mỗi đơn có thể được gửi lại sau retry; cần một **bảng băm** theo `eventId` hoặc khóa nghiệp vụ để nhận diện bản sao.
- Hệ thống muốn ghi 100 bản ghi trong một lần thay vì ghi từng bản; cần một **bộ đệm theo lô** để gom dữ liệu trước khi flush.
- Doanh thu phải được tổng hợp theo `region`; cần **bảng trạng thái theo khóa** lưu tổng và số lượng trước khi công bố kết quả.
- Khi service dừng giữa chừng, nội dung trong RAM có thể mất; cần cơ chế **checkpoint, lưu bền vững và phát lại** độc lập với ba cấu trúc trên.

Những tình huống này liên quan với nhau nhưng có **nhiệm vụ khác nhau**. Dùng một cấu trúc cho mọi mục đích thường gây tăng RAM, mất thứ tự, khó kiểm soát tải hoặc tạo kết quả trùng khi khởi động lại.

Bài học tập trung vào ba công cụ: **bộ đệm (buffer)**, **bảng băm (hash table)** và **hàng đợi (queue)**. Mục tiêu là biết chọn và phối hợp chúng, hiểu trạng thái sống bao lâu, và xác định điều kiện để pipeline vẫn đúng khi batch, streaming hoặc nhiều worker xử lý đồng thời.

## 2. Phân biệt bộ đệm, bảng băm và hàng đợi

| Cấu trúc | Câu hỏi chính | Hoạt động thường gặp | Java tiêu biểu | Điều **không** tự bảo đảm |
| --- | --- | --- | --- | --- |
| **Bộ đệm** | Giữ tạm những bản ghi nào trước khi xử lý/chuyển tiếp? | Thêm, lấy theo lô, flush, giải phóng | `ArrayList`, `ByteBuffer`, bộ đệm I/O | Không tự lưu bền vững hay khử trùng |
| **Bảng băm** | Trạng thái của **khóa K** hiện là gì? | `put`, `get`, `compute`, `remove` | `HashMap`, `ConcurrentHashMap` | Không tự có thứ tự nghiệp vụ, TTL hay transaction |
| **Hàng đợi** | Đơn vị công việc nào **đang chờ** xử lý? | `offer`, `put`, `poll`, `take` | `ArrayDeque`, `ArrayBlockingQueue` | Không tự chống mất dữ liệu khi crash hay bảo đảm hoàn tất theo FIFO |

**Buffer** mô tả vai trò giữ tạm dữ liệu; **queue** mô tả cơ chế chuyển giao công việc theo thứ tự phục vụ; **hash table** tối ưu việc truy cập theo khóa. Một queue nằm trong RAM cũng có thể đóng vai trò là một bộ đệm giữa hai stage, nhưng không đồng nghĩa mọi buffer đều có ngữ nghĩa FIFO hay mỗi phần tử trong buffer đều là một “job”.

### 2.1. Ví dụ luồng xử lý

~~~mermaid
flowchart LR
    S["Nguồn dữ liệu"] --> R["Đọc + kiểm tra schema"]
    R --> Q["Queue có giới hạn"]
    Q --> W["Worker chuẩn hóa / lọc"]
    W --> H["Hash table: dedup, state theo khóa"]
    H --> B["Buffer gom batch đầu ra"]
    B --> K["Sink bền vững"]
    H -. "Checkpoint nhất quán" .-> C["Kho trạng thái / checkpoint"]
    K -. "Commit kết quả" .-> C
~~~

Đây là **sơ đồ chức năng**, không phải bảo đảm rằng đặt các hộp theo thứ tự như trên sẽ có exactly-once. Trình tự commit dữ liệu đầu ra và vị trí nguồn phải được thiết kế riêng: không được ghi checkpoint “đã xong” nếu dữ liệu tương ứng vẫn còn nằm trong bộ đệm chưa được lưu bền vững.

## 3. Bộ đệm: gom dữ liệu để giảm chi phí và cân bằng nhịp

Một **bộ đệm** giữ dữ liệu trong khoảng thời gian ngắn trước khi xử lý hàng loạt hoặc chuyển sang bước sau.

Các mục tiêu thường gặp:

1. **Giảm số lần I/O:** gom nhiều bản ghi rồi ghi một lần.
2. **Chuyển đổi theo block:** đọc từng khối byte, giải mã và phân tích các bản ghi có thể vượt ranh giới block.
3. **Điều tiết tạm thời:** hấp thụ một đợt tăng tải ngắn khi downstream chưa kịp nhận.
4. **Chuẩn bị phép biến đổi:** giữ đủ dữ liệu cần thiết cho một bước tính toán, ví dụ tập con của một cửa sổ.

### 3.1. Buffer theo số dòng và thời gian

Một writer có thể flush khi đạt một trong hai ngưỡng:

- `maxBatchRecords = 100`: đã có đủ 100 bản ghi.
- `maxWait = 200 ms`: batch chưa đầy nhưng một bản ghi đã chờ quá lâu.

Cần cân đối **throughput**, **độ trễ** và **bộ nhớ**. Batch lớn thường giảm chi phí gọi sink trên mỗi dòng, nhưng tăng mức dữ liệu có thể phải làm lại sau crash. Batch rất nhỏ giảm độ trễ nhưng có thể làm số request quá nhiều.

Nếu xử lý tệp theo byte, một buffer chỉ chứa **một phần của bản ghi CSV hoặc JSON**, nên bước parse phải giữ dữ liệu dở dang giữa các lần đọc. Không thể tự coi mỗi block đọc được là một bản ghi hoàn chỉnh.

### 3.2. Bộ đệm phải có giới hạn rõ ràng

Giả sử buffer chứa tối đa 5.000 bản ghi, kích thước trung bình mỗi bản ghi sau parse là 2 KiB. **Dung lượng payload ước tính**:

\[
5{,}000\times2\ \mathrm{KiB}
=10{,}000\ \mathrm{KiB}\approx9.77\ \mathrm{MiB}
\]

Đây **chỉ là kích thước payload ước lượng**, chưa tính overhead object Java, tham chiếu, bảng băm, array backing, chuỗi, bộ đệm phụ và các bản sao trung gian. Trong thực tế cần đo memory/heap bằng dữ liệu đại diện; số lượng phần tử giới hạn chưa chắc giới hạn số byte nếu kích thước mỗi phần tử dao động mạnh.

Buffer nên có chính sách khi đầy: **chờ**, giảm tốc nguồn, spill ra đĩa đã quản lý, hoặc từ chối dữ liệu một cách có dấu vết theo hợp đồng. Tăng kích thước buffer vô hạn chỉ chuyển lỗi từ “sink chậm” sang “hết RAM”.

### 3.3. Flush khác với commit

~~~text
đã nhận vào buffer ≠ đã xử lý xong
đã chuyển từ buffer sang sink ≠ đã commit bền vững
đã commit output ≠ đã lưu checkpoint nguồn
~~~

Nếu writer đã thêm 100 dòng vào `ArrayList` nhưng tiến trình chết trước khi flush, 100 dòng có thể mất khỏi RAM. Nếu nguồn có thể phát lại từ offset đã commit an toàn, job có thể đọc và xử lý lại. Ngược lại, nếu pipeline đã xác nhận offset vượt quá những dòng chưa flush, dữ liệu có thể bị mất.

Với sink hỗ trợ giao dịch, cần chốt quy tắc flush, xác nhận ghi và checkpoint. Với file, cần xét việc flush buffer ứng dụng, flush buffer hệ điều hành, đóng file, atomic rename hoặc cơ chế commit manifest theo mục tiêu độ bền. **Gọi `flush()` không mặc nhiên tương đương commit transaction hoặc bảo đảm dữ liệu đã xuống thiết bị lưu trữ bền vững.**

## 4. Bảng băm: lưu trạng thái theo khóa

**Bảng băm** hỗ trợ tra cứu theo khóa nhanh trong trường hợp phổ biến. Trong Java, `HashMap<K,V>` dùng `hashCode()` để phân vùng và `equals()` để xác định các khóa bằng nhau. Các thao tác cơ bản thường có chi phí trung bình gần `O(1)` với phân bố khóa phù hợp, nhưng không phải cam kết thời gian hằng số trong mọi trường hợp hoặc dưới tải va chạm bất thường.

Ba kiểu sử dụng phổ biến trong pipeline:

| Nhiệm vụ | Khóa K | Giá trị V | Điều cần bảo đảm |
| --- | --- | --- | --- |
| **Khử bản gửi lại** | `eventId` | Payload/đánh dấu đã xử lý | Không trộn hai event ID khác nhau; kiểm tra xung đột cùng ID |
| **GroupBy/aggregation** | `(region, windowId)` | `(sum, count)` | Mỗi đóng góp được tính đúng theo hợp đồng |
| **Join/làm giàu** | `(tenantId, customerId)` | Customer tham chiếu | Một khóa khớp đúng một bản có hiệu lực nếu join N:1 |

### 4.1. Khóa đúng: không tự nối chuỗi gây va chạm

Ví dụ `(tenantId, customerId)` nên được biểu diễn bằng một record:

~~~java
record CustomerKey(String tenantId, String customerId) {}

CustomerKey a = new CustomerKey("AB", "C");
CustomerKey b = new CustomerKey("A", "BC");
System.out.println(a.equals(b)); // false
~~~

Nối trực tiếp hai trường thành `tenantId + customerId` sẽ tạo cùng chuỗi `"ABC"` cho cả hai trường hợp, làm sai tra cứu. Nên xác định khóa ghép có kiểu rõ ràng, quy tắc chuẩn hóa từng thành phần và miền giá trị bất biến.

**Không sử dụng đối tượng có các trường tham gia `hashCode()/equals()` bị thay đổi sau khi đưa vào `HashMap`.** Khóa có thể không còn được tìm thấy trong bucket ban đầu. Java `record` với các thành phần bất biến là lựa chọn tốt; nếu thành phần tham chiếu đến một đối tượng mutable, vẫn cần đảm bảo nội dung dùng để so khóa không bị đổi.

### 4.2. `HashMap` không dành cho cập nhật đồng thời không bảo vệ

Trong một luồng tuần tự:

~~~java
Map<String, Long> counts = new HashMap<>();

for (String region : List.of("HCM", "HN", "HCM")) {
    counts.merge(region, 1L, Long::sum);
}
// HCM=2, HN=1
~~~

Đoạn này phù hợp khi chỉ một luồng sở hữu map và không có thay đổi đồng thời. **HashMap không thread-safe**; nếu nhiều worker cùng cập nhật, có thể mất cập nhật hoặc gặp hành vi không xác định. `Collections.synchronizedMap` chỉ bảo vệ từng phương thức riêng lẻ; chuỗi nhiều bước “đọc rồi tăng” vẫn cần đồng bộ bao quanh cả thao tác.

Với worker đồng thời, `ConcurrentHashMap.compute` hoặc `merge` có thể cập nhật **nguyên tử theo một khóa**:

~~~java
ConcurrentHashMap<String, Long> counts = new ConcurrentHashMap<>();
counts.merge("HCM", 1L, Math::addExact);
~~~

Đây không phải transaction nhiều khóa. Chuyển một đơn từ HCM sang HN bằng cách trừ và cộng hai khóa trong hai lời gọi riêng có thể khiến người đọc snapshot đồng thời thấy trạng thái **giữa hai bước**. Nếu yêu cầu ảnh nhất quán, phải có cách đọc/ghi được đồng bộ, hoặc sử dụng state store/checkpoint của engine.

### 4.3. Khóa bị phình: bộ nhớ và thời gian sống trạng thái

Một map lưu `eventId -> seen` mà không xóa sẽ tăng theo số event từng xuất hiện. Trong streaming vô hạn, đây là lỗi kiến trúc. Cần xác định:

- **Phạm vi dedup:** toàn bộ vòng đời, 24 giờ, một cửa sổ event time, hay thời gian retention của nguồn?
- **TTL và dọn dẹp:** khi nào được xóa một khóa? Có chấp nhận bản gửi lại sau TTL được coi là mới không?
- **Giới hạn khóa:** số tenant, region, device hay nhóm cửa sổ tối đa.
- **Checkpoint:** trạng thái nào cần lưu bền vững để sau restart không xử lý lại như mới?
- **Dữ liệu đến trễ:** có ảnh hưởng cửa sổ hoặc state đã hết hạn không?

Map trong RAM không tự có TTL; cần chính sách eviction hoặc state store hỗ trợ TTL. Dọn state quá sớm có thể làm tái xuất các event cũ, dọn quá muộn có thể cạn heap. Chính sách bộ nhớ vì vậy là **một phần của hợp đồng nghiệp vụ và vận hành**, không chỉ tối ưu hiệu năng.

## 5. Hàng đợi: tách tốc độ nguồn và worker

**Queue** quản lý những đơn vị công việc đang chờ xử lý. Trong một FIFO queue, phần tử vào trước được lấy ra trước. Tuy nhiên, **thứ tự lấy ra** không đồng nghĩa **thứ tự hoàn thành** nếu có nhiều worker.

| Cấu trúc Java | Đặc điểm | Tình huống sử dụng |
| --- | --- | --- |
| `ArrayDeque` | Deque trên một luồng; không thread-safe, không giới hạn dung lượng tự động theo hợp đồng | Xử lý BFS hoặc hàng đợi cục bộ |
| `ArrayBlockingQueue` | Queue FIFO có **capacity cố định**, thao tác chặn khi đầy/rỗng | Producer–consumer trong một JVM với backpressure |
| `LinkedBlockingQueue` | Queue liên kết; có thể đặt capacity, mặc định capacity rất lớn | Chuyển giao giữa các luồng, cần cấu hình bounded |
| `ConcurrentLinkedQueue` | Queue không chặn cho các thao tác cơ bản; không có backpressure tích hợp | Khối lượng có giới hạn bằng cơ chế ngoài và cần concurrent access |
| `PriorityBlockingQueue` | Lấy theo thứ tự ưu tiên comparator, **không FIFO**; thường không giới hạn số phần tử | Công việc có mức ưu tiên, có kiểm soát dung lượng bổ sung |
| Broker bên ngoài | Queue/log bền vững tùy cấu hình và giao thức ack/offset | Worker nhiều tiến trình/máy, khôi phục qua restart |

**Đừng dùng queue trong RAM làm bằng chứng đã xử lý.** Khi `take()` trả về một phần tử, phần tử đó rời queue; nếu worker chết trước khi ghi kết quả, phần tử không tự xuất hiện lại. Một message broker có cơ chế ack/redelivery có ngữ nghĩa khác, cần thiết kế idempotency và thời điểm xác nhận.

### 5.1. Những thao tác quan trọng

~~~java
ArrayBlockingQueue<String> queue = new ArrayBlockingQueue<>(2);

queue.put("E01");             // Chờ nếu đầy.
boolean accepted = queue.offer("E02"); // Trả true nếu thêm được.
String first = queue.take();  // Chờ nếu rỗng.
String next = queue.poll();   // Trả null nếu không có phần tử.
~~~

Với bản ghi nguồn, **`offer` trả false không được hiểu là xử lý thành công**. Nếu hệ thống quyết định loại bỏ phần tử khi quá tải, đó phải là chính sách mất dữ liệu có kiểm soát và được cho phép; với giao dịch nghiệp vụ thông thường nên **chờ**, retry hoặc trả tín hiệu quá tải cho upstream.

Có thể dùng `offer(item, timeout, unit)` để chờ hữu hạn, giám sát timeout và quyết định retry hoặc ngừng đọc; không nên chặn vô thời hạn nếu cần yêu cầu dừng hệ thống hoặc phát hiện worker lỗi.

### 5.2. Queue có giới hạn tạo backpressure

Giả sử nguồn phát trung bình 1.000 sự kiện/giây, trong khi sink chỉ xử lý được 700 sự kiện/giây. Nếu không điều tiết, backlog tăng khoảng **300 sự kiện/giây**. Sau 60 giây có thêm khoảng **18.000 sự kiện** chờ, giả định tốc độ giữ ổn định.

Nếu queue có dung lượng 2.000 và ban đầu rỗng, mức tăng chênh lệch này sẽ lấp đầy trong khoảng:

\[
\frac{2{,}000}{1{,}000-700}\approx6.67\ \text{giây}
\]

Đó là **ước lượng đơn giản** chưa tính dao động thời gian xử lý, burst hoặc nguồn thay đổi. Queue bounded **không làm sink nhanh hơn**: nó chỉ giới hạn backlog trong RAM và tạo điều kiện để nguồn giảm tốc hoặc tạm dừng an toàn.

Nếu upstream vẫn tiếp tục nhận dữ liệu nhưng bỏ phần tử vì queue đầy, hệ thống đã biến vấn đề hiệu năng thành vấn đề **mất dữ liệu**. Với nguồn có thể phát lại, nên dừng/pause việc nhận hoặc không commit vị trí đọc vượt quá phần đã xử lý. Với HTTP ingestion, có thể trả trạng thái quá tải/throttling theo giao thức và chính sách retry.

### 5.3. FIFO không phải thứ tự kết quả toàn cục

Hai worker lấy hai event liên tiếp E01, E02. Worker xử lý E01 mất 200 ms, E02 mất 10 ms. **E02 có thể ghi kết quả trước E01**, dù E01 được lấy ra trước. Nếu nghiệp vụ đòi cập nhật trạng thái theo thứ tự **cho từng orderId**, cần:

- Partition theo khóa để mọi cập nhật cùng thực thể đến cùng một worker có thứ tự;
- Hoặc số phiên bản có thẩm quyền, kiểm tra version và bỏ cập nhật cũ;
- Hoặc ràng buộc tuần tự hóa/transaction cho một khóa ở sink.

Không mặc định một queue có FIFO bảo đảm kết quả toàn hệ thống được ghi theo FIFO với nhiều consumer.

## 6. Ví dụ Java 17: phối hợp queue bounded và bảng băm trạng thái

Bài toán minh họa: nhận danh sách **sự kiện đã parse**, mỗi event có `eventId`, `region` và `amountCents`. Một event có thể xuất hiện hai lần do retry. Pipeline sẽ:

1. Kiểm tra các trường bắt buộc và dedup theo `eventId` trong producer tuần tự.
2. Đưa từng event hợp lệ vào **`ArrayBlockingQueue` dung lượng 3** bằng `put` để không âm thầm bỏ vì queue đầy.
3. Hai worker lấy công việc ra và cập nhật **`ConcurrentHashMap<String, Stats>`** theo `region`.
4. Kết thúc input bằng một thông điệp **Stop cho mỗi worker**; chờ worker hoàn tất, rồi công bố snapshot tổng hợp.

Các phép tính dùng `long` ở **đơn vị cent** được giả định thống nhất; `Math.addExact` giúp phát hiện tràn thay vì cộng sai ngầm.

~~~java
import java.util.*;
import java.util.concurrent.*;

public final class QueueAndHashStateExample {
    private QueueAndHashStateExample() {}

    public record Order(String eventId, String region, long amountCents) {}

    public record Stats(long sumCents, long count) {
        public Stats add(long amount) {
            return new Stats(
                    Math.addExact(sumCents, amount),
                    Math.addExact(count, 1L));
        }
    }

    private sealed interface Work permits Data, Stop {}
    private record Data(Order order) implements Work {}
    private enum Stop implements Work { END }

    private static void consume(
            BlockingQueue<Work> queue,
            ConcurrentHashMap<String, Stats> totals)
            throws InterruptedException {
        while (true) {
            Work item = queue.take();
            if (item instanceof Stop) return;

            Data data = (Data) item;
            Order order = data.order();
            totals.compute(order.region(), (key, prior) ->
                    (prior == null ? new Stats(0L, 0L) : prior)
                            .add(order.amountCents()));
        }
    }

    public static SortedMap<String, Stats> run(List<Order> source)
            throws InterruptedException, ExecutionException {
        Objects.requireNonNull(source, "source");

        final int workers = 2;
        BlockingQueue<Work> queue = new ArrayBlockingQueue<>(3);
        ConcurrentHashMap<String, Stats> totals =
                new ConcurrentHashMap<>();
        ExecutorService pool = Executors.newFixedThreadPool(workers);
        List<Future<?>> futures = new ArrayList<>();
        Set<String> validRegions = Set.of("HCM", "HN");

        try {
            for (int i = 0; i < workers; i++) {
                futures.add(pool.submit(() -> {
                    try {
                        consume(queue, totals);
                    } catch (InterruptedException e) {
                        Thread.currentThread().interrupt();
                        throw new IllegalStateException(
                                "Consumer interrupted", e);
                    }
                }));
            }

            // Producer chạy tuần tự: trùng cùng ID/payload là retry.
            Map<String, Order> seen = new HashMap<>();
            for (Order order : source) {
                Objects.requireNonNull(order, "order");
                if (order.eventId() == null || order.eventId().isBlank()
                        || !validRegions.contains(order.region())
                        || order.amountCents() < 0) {
                    throw new IllegalArgumentException(
                            "Invalid order: " + order);
                }

                Order earlier = seen.putIfAbsent(order.eventId(), order);
                if (earlier != null) {
                    if (!earlier.equals(order)) {
                        throw new IllegalArgumentException(
                                "Conflicting eventId: " + order.eventId());
                    }
                    continue; // Cùng ID và payload: bản gửi lại.
                }
                queue.put(new Data(order)); // Backpressure khi đầy.
            }

            for (int i = 0; i < workers; i++) {
                queue.put(Stop.END);
            }

            // Không công bố trước khi mọi worker đã hoàn thành.
            for (Future<?> future : futures) {
                future.get();
            }
            return Collections.unmodifiableSortedMap(
                    new TreeMap<>(totals));
        } finally {
            pool.shutdownNow();
        }
    }

    public static void main(String[] args) throws Exception {
        List<Order> input = List.of(
                new Order("E01", "HCM", 10000),
                new Order("E02", "HCM", 20000),
                new Order("E03", "HN", 5000),
                new Order("E02", "HCM", 20000), // Retry giống hệt.
                new Order("E04", "HN", 7000),
                new Order("E05", "HCM", 3000));

        SortedMap<String, Stats> result = run(input);
        result.forEach((region, stats) -> System.out.println(
                region + " -> sum=" + stats.sumCents()
                        + ", count=" + stats.count()));
    }
}
~~~

Kết quả kỳ vọng, bất kể hai worker hoàn tất theo thứ tự nào:

~~~text
HCM -> sum=33000, count=3
HN -> sum=12000, count=2
~~~

**Giải thích các ranh giới:**

- `HashMap<String, Order> seen` chỉ có **producer tuần tự** truy cập, nên phù hợp để giữ event ID trong vòng chạy minh họa.
- `ArrayBlockingQueue` chỉ giữ tối đa 3 phần tử đang chờ trong queue; các worker có thể đang xử lý thêm phần tử đã lấy ra, và `seen`/`totals` vẫn tiêu tốn bộ nhớ riêng.
- `ConcurrentHashMap.compute` cập nhật một `Stats` bất biến **nguyên tử cho từng region**; hai worker không làm mất lần tăng `count` trên cùng region.
- Lệnh `Stop.END` được gửi đúng **một lần cho mỗi worker** sau các dữ liệu, và `Future.get()` buộc phải chờ trước khi tạo snapshot cuối. Đây chỉ là cách **đóng luồng hữu hạn**. Một streaming job chạy liên tục cần giao thức dừng và phục hồi riêng.
- Khi gặp cùng `eventId` với payload **khác nhau**, producer báo lỗi thay vì giữ ngẫu nhiên một bản. Trong hệ thống thật, có thể cần `revision` hoặc chính sách update riêng; không coi mọi event cùng entity ID là bản sao.

### 6.1. Giới hạn của ví dụ

Đây là **minh họa trong một JVM, trên đầu vào hữu hạn**. Nó chưa có cơ chế durable queue, retry item sau khi worker chết, rollback, lưu checkpoint, ack hay giao dịch với sink. Trong ví dụ nhỏ và hợp lệ, worker hoàn thành; ở hệ thống thật, nếu worker thất bại khi producer đang `put` vào queue bounded, producer có thể bị chặn. Cần giám sát health, dùng timeout/cancellation, truyền lỗi giữa producer–consumer và chỉ công bố/commit khi mọi phần tử đã được xử lý đúng.

Ngoài ra, `seen` đang lưu toàn bộ eventId và payload; nó không phù hợp với stream vô hạn. Nên dùng cơ chế dedup có **retention** tương ứng và kho state phục hồi được. Một `ConcurrentHashMap` trong RAM không tự phục hồi sau crash và cũng không bảo đảm tính nguyên tử giữa cập nhật tổng, ghi sink và xác nhận offset nguồn.

### 6.2. Nếu cần buffer ghi batch bên cạnh queue

Sau khi xử lý, worker có thể gửi bản ghi đã chuẩn hóa sang một stage writer. Writer gom tối đa 100 dòng trong `ArrayList` rồi ghi một lần. Nhưng **buffer ghi** khác với **queue chờ việc**:

- Queue chứa **công việc chưa được worker hoàn tất**; cần quản lý sự kiện được lấy ra nhưng chưa xác nhận thành công.
- Buffer writer chứa **dữ liệu chờ sink commit**; chỉ được xác nhận thành công nguồn khi sink đạt độ bền được cam kết.
- Nếu nhiều worker cùng ghi vào một `ArrayList`, phải đồng bộ hoặc dùng queue đầu ra và một writer sở hữu buffer; `ArrayList` không thread-safe.

Cách tách vai trò này giúp xử lý thứ tự, retry, checkpoint và backpressure rõ ràng hơn.

## 7. Chọn cấu trúc theo yêu cầu

| Yêu cầu | Lựa chọn khả thi | Bẫy cần tránh |
| --- | --- | --- |
| Gom 500 dòng rồi ghi một lần | `ArrayList`, byte buffer hoặc batch của sink | Ghi checkpoint trước khi flush/commit |
| Lưu trạng thái mỗi mã vùng | `HashMap` hoặc state store theo khóa | Không chuẩn hóa khóa; không giới hạn số khóa |
| Hai luồng trao đổi công việc trong một JVM | `ArrayBlockingQueue` bounded | Dùng queue vô hạn gây OOM |
| Nhiều worker cùng cộng tổng theo vùng | `ConcurrentHashMap.compute` | Dùng `HashMap` chia sẻ không đồng bộ |
| Nhiều worker nhưng yêu cầu thứ tự theo orderId | Partition theo khóa, một xử lý tuần tự mỗi khóa | Tin rằng FIFO queue toàn cục đủ bảo đảm thứ tự ghi |
| Khôi phục job sau mất điện | Broker/state store/checkpoint bền vững | Chỉ dựa vào buffer/HashMap trong RAM |
| Chống trùng trong 24 giờ | Store theo eventId với retention ≥ cửa sổ đã chốt | Xóa TTL sớm nhưng vẫn tuyên bố dedup vô hạn |
| Ưu tiên theo deadline | Priority queue hoặc bộ chọn có comparator | Giả định priority queue giữ FIFO |
| Join nhiều–một với bảng tham chiếu nhỏ | Hash index theo khóa ghép có kiểm tra uniqueness | `put` đè bản trùng mà không phát hiện |
| Tạo danh sách sắp xếp cuối kỳ | Sort trên bản kết quả hoàn tất, không dùng `HashMap` iteration order | Xem thứ tự duyệt map là thứ tự nghiệp vụ |

Một hash table có hiệu năng tra cứu tốt nhưng không phải nơi lưu tất cả dữ liệu lịch sử khi RAM hữu hạn. Một queue hữu hạn tạo backpressure nhưng **không** làm chậm tốc độ event ở nguồn bên ngoài nếu connector vẫn tiếp tục nhận và xác nhận dữ liệu. Cần đưa giới hạn trở lại đúng ranh giới ingestion.

## 8. Trạng thái tạm và trạng thái bền vững: checkpoint ở đâu?

Để xử lý đúng sau lỗi, hãy phân biệt ba loại trạng thái:

1. **Trạng thái vận chuyển tạm thời:** phần tử trong queue, byte trong buffer, batch đang được xây.
2. **Trạng thái nghiệp vụ:** dedup set, tổng/số lượng theo khóa, nội dung cửa sổ, kết quả join đang chờ nguồn thứ hai.
3. **Trạng thái phục hồi:** checkpoint/offset nguồn đã cam kết và ảnh state tương ứng, phiên bản logic và thông tin sink commit.

Một hệ thống muốn bảo đảm không mất dữ liệu phải có cách **phát lại những phần chưa được cam kết**. Một hệ thống muốn tránh cộng trùng phải bảo đảm việc phát lại không làm tăng kết quả thêm lần nữa: dedup theo event ID, state/checkpoint nhất quán, sink idempotent hoặc giao dịch với ngữ nghĩa được hỗ trợ.

~~~text
Nguồn đã đọc đến offset 120
Queue đang chứa dữ liệu 116, 117, 118
Worker đang xử lý 115
Sink chỉ commit đến 114
Checkpoint bền vững vẫn ở vị trí kế tiếp 115
~~~

Nếu crash xảy ra, khôi phục từ 115 có thể **đọc lại 115–119**. Đó là hành vi đúng nếu các phần chưa được cam kết chưa được xác nhận hoàn tất. Nếu sink đã ghi một phần nhưng checkpoint chưa kịp cập nhật, cần tránh side effect trùng khi replay.

Ngược lại, lưu checkpoint 120 chỉ vì reader đã lấy xong các dòng đến 119 sẽ **bỏ qua** những phần đang chờ queue/buffer và có thể làm mất dữ liệu. Điểm tiếp tục không được đi trước phần đầu ra được chứng minh đã commit bền vững theo hợp đồng.

### 8.1. Tính nhất quán của snapshot state

Trong ví dụ code, `totals` được đọc sau khi toàn bộ worker hoàn tất. Nếu một dashboard đọc `totals` ngay lúc hai worker đang cập nhật, các giá trị theo từng khóa có thể được đọc ở **những thời điểm khác nhau**. `ConcurrentHashMap` bảo vệ các thao tác theo khóa nhưng không tự cung cấp một snapshot nguyên tử của **toàn bộ map**.

Để checkpoint tổng hợp theo nhiều khóa, cần chốt ảnh nhất quán của state cùng vị trí nguồn: khóa đầu vào, trạng thái cửa sổ, bộ dedup và thay đổi chưa được ghi. Các engine streaming thường có cơ chế checkpoint phối hợp giữa task; snapshot một map bất kỳ trong khi worker đang chạy **không đủ** để tuyên bố phục hồi chính xác.

## 9. Batch, streaming và phân tán áp dụng các cấu trúc khác nhau thế nào?

### 9.1. Batch hữu hạn

Trong batch, buffer thường dùng để đọc/ghi từng lô, queue để phân việc giữa thread và hash table để gom nhóm/join. Có thể chia tệp thành những chunk rồi mỗi worker tính `Map<Key, Aggregate>` cục bộ, sau đó gộp các map theo khóa.

Nếu trạng thái aggregate là `(sum, count)` với số học chính xác, phép gộp có tính kết hợp; khi đổi kích thước batch hoặc số worker vẫn cho cùng tổng **nếu dữ liệu không bị trùng hoặc bỏ sót**. Với `double`, thứ tự merge có thể tạo sai khác số học; cần mức dung sai hoặc thuật toán ổn định. Nếu bước xử lý đòi thứ tự tổng, việc xử lý nhiều chunk song song phải có bước sắp xếp/merge tương ứng.

Lúc kết thúc batch phải flush các phần còn trong buffer chưa đạt ngưỡng. Không chỉ flush khi đủ 100 dòng, vì batch cuối có thể chỉ có 17 dòng; nếu bỏ quên sẽ mất các dòng cuối.

### 9.2. Streaming liên tục

Trong streaming, số event có thể không có giới hạn, nên queue và bảng trạng thái phải có **giới hạn hoặc chính sách retention**. Với aggregation theo `(key, timeWindow)`, có thể lưu tổng/số lượng đến khi watermark và quy tắc late-event cho phép đóng cửa sổ. Nếu lưu mọi cửa sổ từ trước đến nay, state tiếp tục tăng.

Một event có thể đến trễ hoặc lặp; buffer không tự giải quyết **event time**, watermark không tự chống trùng, và queue FIFO không xác định “sự kiện xảy ra trước”. Cần tách thứ tự nhận, thời gian sự kiện, phiên bản dữ liệu và chính sách cập nhật cửa sổ.

Nếu nguồn có tốc độ cao hơn downstream, backpressure cần lan tới consumer/connector; với Kafka, có thể điều chỉnh việc `poll`/pause theo thiết kế và chỉ commit offset khi xử lý đạt điều kiện an toàn. Hệ thống log và queue broker cụ thể có ngữ nghĩa retention, partition và ack riêng; không suy diễn từ queue nội bộ của Java sang tất cả broker.

### 9.3. Xử lý phân tán

Trong hệ phân tán, mỗi máy có RAM riêng. Một `HashMap` trên worker A không tự được nhìn thấy từ worker B; một `ArrayBlockingQueue` trong JVM cũng không tự chia sẻ giữa các máy. Muốn state và công việc nhất quán, phải có cơ chế **phân vùng khóa, truyền dữ liệu, quản lý sở hữu partition và checkpoint**.

Ví dụ tính doanh thu theo khu vực:

1. Chọn khóa phân vùng `region` hoặc khóa thích hợp để các đóng góp liên quan được đưa tới đúng state.
2. Mỗi worker giữ một phần map/aggregate và queue nội bộ bounded.
3. Nếu cần kết quả toàn cục, gộp các state theo đúng phép kết hợp.
4. Khi thay đổi số worker, **chuyển quyền sở hữu và trạng thái cùng vị trí nguồn**; không giữ cả worker cũ và mới cập nhật cùng một khóa mà không có fencing/version.
5. Với dữ liệu lệch phân bố (`skew`), một khóa có khối lượng rất lớn có thể làm tắc một worker dù tổng các worker còn rảnh.

Có thể dùng gộp cục bộ (*local pre-aggregation*) để giảm dữ liệu truyền mạng khi phép tổng hợp cho phép kết hợp, nhưng phải giải quyết **khử trùng, thay đổi trạng thái và tính duy nhất** theo hợp đồng. Trạng thái phân tán không tự có tính nhất quán chỉ vì mọi worker sử dụng cùng kiểu Java.

## 10. Dung lượng, lưu lượng và giám sát vận hành

Đừng chỉ quan sát CPU; hãy đo cả tốc độ phát sinh và tốc độ xử lý:

| Metric | Ý nghĩa |
| --- | --- |
| `input_rate` | Số bản ghi hoặc byte nguồn đưa vào mỗi giây |
| `processed_rate` | Số bản ghi hoàn thành xử lý mỗi giây |
| `queue_depth` / `queue_capacity` | Số phần tử đang chờ và mức đầy |
| `queue_wait_time` | Thời gian event chờ trước khi worker nhận |
| `worker_busy_ratio` | Mức bận của worker, hỗ trợ phát hiện downstream chậm |
| `buffer_records` / `buffer_bytes` | Số dòng/byte đang giữ trước flush |
| `flush_latency` / `flush_failure_count` | Thời gian và lỗi khi ghi batch |
| `state_key_count` / `state_size_bytes` | Số khóa và bộ nhớ trạng thái theo khóa |
| `dedup_hit_count` / `state_eviction_count` | Bản sao đã nhận diện và state đã bị dọn |
| `checkpoint_age` / `checkpoint_duration` | Độ trễ và chi phí chốt trạng thái |
| `source_lag` | Tiến độ đọc đã cam kết so với nguồn; theo partition nếu cần |
| `quarantine_count` / `retry_count` | Bản ghi lỗi và số lần xử lý lại |

**Một queue gần đầy liên tục** có thể cho thấy downstream không theo kịp, không phải dấu hiệu hệ thống đang “tận dụng RAM hiệu quả”. Nếu `state_key_count` tăng mãi trong khi số cửa sổ hoạt động phải hữu hạn, có thể đang thiếu TTL/eviction. Nếu `checkpoint_age` tăng, lượng dữ liệu cần replay sau crash cũng có thể tăng.

Chọn cấu hình capacity theo nhiều kịch bản: tải thường, burst ngắn, sink chậm một phần, sink dừng hẳn, và tốc độ phục hồi sau sự cố. Chỉ tăng queue size khi đã hiểu hành vi lúc nó đầy và giới hạn RAM thực tế.

## 11. Những lỗi thiết kế thường gặp

| Lỗi | Hệ quả | Hướng xử lý |
| --- | --- | --- |
| Dùng queue không giới hạn vì “chưa biết tải” | Heap tăng, OOM khi downstream chậm | Bounded queue và backpressure |
| Reader xác nhận offset ngay khi enqueue | Crash làm mất các phần chưa commit | Checkpoint gắn với output/state đã commit |
| Worker lấy item rồi chết, nghĩ queue sẽ tự phát lại | Mất công việc trong queue RAM | Durable broker hoặc replay từ source |
| Dùng một `HashMap` chung cho nhiều worker | Race, mất cập nhật | State owner theo khóa hoặc cấu trúc đồng thời |
| Dùng `get` rồi `put` để tăng bộ đếm concurrent | Hai worker cùng đọc giá trị cũ và ghi đè | `compute`/`merge`/atomic update theo khóa |
| Dùng iteration order của HashMap làm thứ tự nghiệp vụ | Thứ tự xuất thay đổi giữa lần chạy | Sort rõ khóa hoặc cấu trúc có thứ tự |
| Map dedup không có TTL/retention | State tăng vô hạn | Chốt dedup horizon và eviction |
| TTL quá ngắn so với thời gian retry | Event cũ được tính lại như mới | Cân đối retention, replay và idempotent sink |
| Buffer chỉ flush khi đủ batch size | Mất/giữ vô hạn batch cuối | Flush khi kết thúc hoặc đạt timeout |
| Đổi số worker mà không chuyển state/checkpoint | Mất/lặp đóng góp khi rebalance | Chuyển quyền sở hữu có fencing/checkpoint |
| Coi timeout tra cứu là “không tìm thấy” | Làm sai enrichment và chất lượng dữ liệu | Phân biệt lỗi kỹ thuật với thiếu khóa |
| Dùng cùng một con số chỉ số cho nhiều khóa/group | Nhầm đơn vị quan sát hoặc trùng nhóm | Chốt grain, key và quy tắc aggregate |

## 12. Kiểm thử từng cấu trúc và toàn pipeline

### 12.1. Ma trận kiểm thử

| Tình huống | Kỳ vọng |
| --- | --- |
| Buffer chưa đầy nhưng batch đã kết thúc | Phần dữ liệu còn lại vẫn được flush |
| Buffer có bản ghi rất lớn | Không vượt giới hạn byte hoặc có phương án xử lý rõ |
| Queue bounded bị đầy | Producer chờ hoặc báo quá tải an toàn; **không bỏ im lặng** |
| Queue rỗng | Consumer chờ hoặc timeout theo chính sách |
| Hai worker lấy FIFO nhưng hoàn thành đảo thứ tự | Không giả định thứ tự ghi giống thứ tự lấy |
| Hai worker cập nhật cùng region | Tổng và count khớp, không mất cập nhật |
| Key ghép `(AB,C)` và `(A,BC)` | Không va chạm khi dùng record |
| Trùng `eventId` và payload giống | Không tính đóng góp hai lần |
| Trùng `eventId` nhưng payload khác | Phát hiện xung đột, không chọn ngẫu nhiên |
| State map tăng qua nhiều cửa sổ | TTL/retention hoạt động theo hợp đồng |
| Restart khi item đang ở queue | Đọc lại từ checkpoint, không mất hoặc nhân đôi kết quả |
| Sink ghi xong, checkpoint chưa lưu | Replay không tạo duplicate side effect |
| Sink chậm kéo dài | Backpressure lan tới upstream, RAM không tăng vô hạn |
| Chuyển partition giữa worker | Trạng thái/key ownership nhất quán |
| Thay kích thước batch hoặc số worker | Kết quả tương đương theo khóa nghiệp vụ |
| Dòng bị cách ly | Được đếm và giữ dấu vết, không tự bỏ qua |

### 12.2. Bất biến đối soát

Với ví dụ Java ở phần 6:

\[
N_{\text{physical}}=6,\qquad
N_{\text{unique events}}=5
\]

\[
N_{\text{aggregated}}=
N_{\text{HCM}}+N_{\text{HN}}=3+2=5
\]

\[
S_{\text{aggregated}}=
33{,}000+12{,}000=45{,}000\ \text{cents}
\]

Cần kiểm tra **cả số lượng và tổng**, không chỉ một trong hai. Nếu một event giá trị 0 được tính hai lần, tổng có thể không đổi nhưng count sẽ sai. Với dữ liệu lỗi, bất biến phải bổ sung số bị cách ly hoặc từ chối, không được âm thầm bỏ qua.

Một số bất biến vận hành quan trọng:

1. **Queue không vượt capacity** được cấu hình; xử lý đầy/rỗng có hành vi dự kiến.
2. **Checkpoint không đi trước dữ liệu đã commit** theo hợp đồng nguồn–đích.
3. **Không có event hợp lệ bị bỏ im lặng** khi buffer/queue đầy.
4. **Mỗi khóa aggregation có một chính sách ownership và cập nhật** rõ ràng.
5. **Cùng tập đầu vào, cùng rule version và cùng phạm vi dedup** cho kết quả tương đương sau retry.
6. **Trạng thái không phát triển vô hạn** khi nghiệp vụ có cửa sổ/retention hữu hạn.
7. **Đếm số dữ liệu đầu vào, dữ liệu hợp lệ, dữ liệu lỗi và kết quả đã commit** đối soát được theo đơn vị quan sát.

### 12.3. Kiểm thử Java minh họa

~~~java
// Đặt trong phương thức kiểm thử cùng class hoặc package phù hợp.
var input = java.util.List.of(
        new QueueAndHashStateExample.Order("E01", "HCM", 10000),
        new QueueAndHashStateExample.Order("E02", "HCM", 20000),
        new QueueAndHashStateExample.Order("E03", "HN", 5000),
        new QueueAndHashStateExample.Order("E02", "HCM", 20000),
        new QueueAndHashStateExample.Order("E04", "HN", 7000),
        new QueueAndHashStateExample.Order("E05", "HCM", 3000));

var results = QueueAndHashStateExample.run(input);

if (results.get("HCM").sumCents() != 33000
        || results.get("HCM").count() != 3
        || results.get("HN").sumCents() != 12000
        || results.get("HN").count() != 2) {
    throw new AssertionError("Wrong aggregation state");
}
~~~

Đoạn test cần đặt trong một phương thức có khai báo `throws Exception` (hoặc xử lý ngoại lệ) vì `run` có thể chờ/lỗi từ worker. Khi triển khai thực, nên dùng JUnit, lặp lại kiểm thử với nhiều lịch thực thi, chèn lỗi worker/sink, giới hạn bộ nhớ và xác minh phục hồi từ checkpoint. **Các phép kiểm tra minh họa ở đây không thay thế vòng Content QA chuyên môn hoặc kiểm thử tích hợp toàn hệ thống.**

## 13. Bài thực hành: chọn cấu trúc và thời điểm cam kết

Một hệ thống nhận sự kiện từ một log theo partition; event có `eventId`, `orderId`, `region` và `amountCents`. Yêu cầu: ghi kết quả theo batch 100 dòng, khử bản gửi lại trong một khoảng retention được chốt, tổng hợp theo khu vực, chịu được downstream chậm và khởi động lại mà không bỏ sót.

**Câu hỏi 1.** Dùng cấu trúc nào cho các thao tác này?

- **Hàng đợi bounded:** chuyển công việc từ reader sang worker, thực hiện backpressure.
- **Bảng trạng thái theo khóa:** dedup theo `eventId` và aggregate theo `region` hoặc `(region, window)`, gắn với cơ chế lưu trạng thái phù hợp.
- **Bộ đệm batch writer:** giữ tối đa 100 dòng trước khi ghi; cũng flush khi kết thúc hoặc đạt thời gian chờ.

**Câu hỏi 2.** Queue có capacity 1.000, nguồn 500 event/giây, downstream 400 event/giây. Sau 10 giây, backlog lý tưởng tăng bao nhiêu nếu bắt đầu từ 0? — Khoảng **1.000 event**; lúc này queue chạm capacity và phải áp backpressure hoặc chính sách quá tải an toàn. Đó là ước lượng theo tốc độ không đổi, không phải bảo đảm thời điểm thực tế.

**Câu hỏi 3.** Worker lấy event E17 ra khỏi queue rồi lỗi trước khi ghi. Queue có tự trả E17 lại không? — **Không**, với `ArrayBlockingQueue` trong RAM. Cần replay nguồn theo checkpoint, durable broker hoặc cơ chế retry đã thiết kế.

**Câu hỏi 4.** Hai worker cùng cập nhật `sumHCM` từ 100 lên thêm lần lượt 20 và 30 bằng `HashMap.get` rồi `put`. Có thể xảy ra gì? — Cả hai cùng đọc 100 và ghi 120/130, **mất một cập nhật**. Cần một owner theo khóa hoặc cập nhật atomic như `ConcurrentHashMap.compute`.

**Câu hỏi 5.** Tại sao không commit offset ngay sau khi đưa E17 vào queue? — Vì event có thể còn chờ hoặc đang xử lý; crash sẽ làm queue RAM mất dữ liệu trong khi nguồn đã được xác nhận. Offset cần gắn với kết quả/state đã commit an toàn.

**Câu hỏi 6.** Nếu bộ dedup chỉ giữ 24 giờ nhưng nguồn có thể phát lại sự kiện 3 ngày trước, có bảo đảm phát lại không tạo trùng không? — **Không chỉ nhờ bộ dedup đó**. Phải mở rộng phạm vi retention hoặc dùng khóa idempotent tại sink và chính sách phát lại tương ứng.

Khi thiết kế **trạng thái xử lý**, hãy chọn **buffer để giữ tạm, hash table để ghi nhớ theo khóa và queue để chuyển giao công việc có kiểm soát**, nhưng luôn thiết kế thêm **giới hạn bộ nhớ, thứ tự cần bảo toàn, retention, backpressure, thời điểm xác nhận và phục hồi sau lỗi**. Ba cấu trúc này phối hợp tốt với Java Collections/Stream API, batch, streaming và hệ thống phân tán khi vai trò cùng ranh giới commit của mỗi cấu trúc được kiểm chứng rõ ràng.
