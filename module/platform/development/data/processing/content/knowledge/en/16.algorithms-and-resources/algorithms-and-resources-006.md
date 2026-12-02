# Chia dữ liệu thành lô và chọn kích thước phù hợp

## 1. Vì sao cần chia dữ liệu thành lô?

Trong module **DATA_PROCESSING**, pipeline thường phải đọc dữ liệu từ collection, tệp, truy vấn hoặc nguồn sự kiện, sau đó chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp bằng Java Collections, Stream API hoặc các hệ thống batch, streaming và xử lý phân tán. Nếu đưa toàn bộ dữ liệu vào bộ nhớ trước khi xử lý, một tệp lớn hoặc một luồng không giới hạn có thể khiến JVM tăng heap, tạo áp lực garbage collector và cuối cùng hết tài nguyên. Ngược lại, nếu gửi từng bản ghi đến database hoặc dịch vụ từ xa, mỗi bản ghi phải gánh chi phí gọi hàm, round-trip, transaction hoặc network không cần thiết.

**Chia dữ liệu thành lô** (*batching/chunking*) là gom một số lượng phần tử có giới hạn thành một đơn vị xử lý. Ví dụ với 10.003 bản ghi và giới hạn 1.000 bản ghi/lô, ta có **10 lô đủ 1.000 bản ghi và một lô cuối 3 bản ghi**. Lô cuối tuy nhỏ vẫn phải được xử lý hoặc đưa vào trạng thái lỗi rõ ràng, không được bỏ qua.

Một lô có thể là:

- **Lô đọc:** số hàng nhận từ JDBC, số dòng tệp đọc vào buffer hoặc số message lấy từ broker mỗi lượt.
- **Lô biến đổi:** đơn vị đầu vào của một phép parse, normalize, filter hoặc enrichment.
- **Lô tổng hợp:** tập các thay đổi được kết hợp thành partial aggregate hoặc state update.
- **Lô ghi:** số hàng trong một lần JDBC batch, số record trong một lần gọi API hoặc một tệp output.
- **Lô commit/checkpoint:** phạm vi đã xác nhận đầu ra bền vững để có thể resume/retry.
- **Micro-batch theo thời gian:** dữ liệu tích lũy trong một khoảng ngắn trước khi chạy một lượt xử lý.

Các lô này **không nhất thiết cùng kích thước và không tự có cùng ranh giới**. Ví dụ JDBC có thể fetch 500 hàng mỗi lần nhưng xử lý theo lô 2.000 bản ghi và ghi sink 250 bản ghi một lần. Cần phân biệt từng tầng để không hiểu nhầm ý nghĩa của một tham số `batchSize`.

### 1.1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt batching theo **số bản ghi, số byte, thời gian chờ** và micro-batch theo cửa sổ xử lý.
2. Ước lượng ngân sách bộ nhớ khi có nhiều lô và nhiều tác vụ chạy đồng thời.
3. Chọn kích thước lô dựa trên **throughput, latency, chi phí retry, giới hạn sink** và tính đúng đắn dữ liệu.
4. Viết mã Java 17 đọc `Iterable` thành các lô có giới hạn mà không giữ toàn bộ nguồn trong RAM.
5. Sử dụng Collections, Stream API, JDBC và mô hình xử lý sự kiện mà không tạo các buffer tăng vô hạn.
6. Ghi kết quả và checkpoint an toàn khi lô có thể xử lý lại, có lỗi một phần hoặc có dữ liệu trùng.
7. Thiết kế phép đo/benchmark để điều chỉnh `batchSize` theo dữ liệu thực, tránh chọn bằng cảm tính.

## 2. Một ví dụ: từ xử lý từng bản ghi đến xử lý theo lô

Giả sử cần ghi 10.003 giao dịch vào một sink. Mỗi lần gọi sink có chi phí khởi tạo/round-trip cố định, ngoài chi phí xử lý từng bản ghi.

| Chiến lược | Số bản ghi/lô | Số lần gọi sink | Lưu ý |
| --- | ---: | ---: | --- |
| Từng bản ghi | 1 | 10.003 | Overhead theo lượt gọi lớn |
| Lô nhỏ | 100 | 101 | Giảm lời gọi, còn lô cuối 3 bản ghi |
| Lô vừa | 1.000 | 11 | Giảm số lời gọi, cần RAM và thời gian lưu lô lâu hơn |
| Lô rất lớn | 10.000 | 2 | Có thể tốn RAM, kéo dài transaction, retry nhiều khi lỗi |
| Toàn bộ dữ liệu | 10.003 | 1 | Không an toàn với nguồn lớn/không giới hạn |

Ở bảng trên, số lần gọi được tính bằng:

\[
N_{\text{batches}} = \left\lceil \frac{N_{\text{records}}}{B} \right\rceil,
\]

trong đó `B > 0` là số bản ghi tối đa/lô. Công thức chỉ đúng cho **chia lô theo số lượng**, không phải khi lô còn bị giới hạn byte, thời gian hoặc khóa nhóm.

Không thể kết luận lô 10.000 tốt hơn 1.000 chỉ vì cần ít lần gọi hơn. Một lần gọi lớn có thể vượt giới hạn payload, giữ khóa database lâu, tạo heap spike, làm tăng độ trễ bản ghi đầu lô hoặc khiến một lần retry phải xử lý lại gần như toàn bộ 10.000 bản ghi.

### 2.1. Ba mục tiêu hay xung đột

- **Thông lượng (*throughput*):** số bản ghi xử lý thành công mỗi giây.
- **Độ trễ (*latency*):** thời gian từ lúc bản ghi đến đến khi được xử lý/ghi bền vững.
- **Chi phí tài nguyên và phục hồi:** RAM, CPU, I/O, transaction, số phần tử phải retry và phạm vi lỗi.

Tăng batch size thường làm **giảm overhead cố định trên mỗi bản ghi**, nhưng không đảm bảo latency tốt hơn; đặc biệt đối với dữ liệu thưa, bản ghi có thể phải đợi đủ lô. Phải xác định ưu tiên của workload: nhập dữ liệu lịch sử có thể ưu tiên throughput, còn cập nhật giá theo sự kiện có thể ưu tiên latency.

## 3. Các cách định nghĩa ranh giới lô

### 3.1. Theo số bản ghi (*count-based batching*)

Một lô nhận tối đa `maxRecords` phần tử. Đây là cách dễ viết nhất khi dữ liệu đồng đều về kích thước và chi phí xử lý.

~~~text
B = 4
Input:  a b c d e f g h i j
Batches:
  #1:  a b c d
  #2:  e f g h
  #3:  i j
~~~

Điểm yếu: 100 bản ghi JSON nhỏ có thể chỉ vài KB, trong khi 100 bản ghi chứa mảng hoặc chuỗi lớn có thể nhiều MB. Chỉ giới hạn số lượng **không đủ bảo đảm giới hạn byte**.

### 3.2. Theo số byte (*byte-based batching*)

Chỉ gom tới khi tổng kích thước ước lượng/serialized bytes đạt `maxBytes`. Cách này hữu ích khi API, broker hoặc network có giới hạn kích thước request.

Cần phân biệt:

- Kích thước **payload đã serialize** trên wire.
- Kích thước **object trong heap Java**, gồm header, tham chiếu, String, map và overhead của cấu trúc.
- Kích thước **sau nén**, thường không thể suy từ dữ liệu chưa nén bằng một hằng số cố định.
- Kích thước **request thực tế**, gồm header, metadata, framing và batch envelope.

Nếu hợp đồng sink giới hạn **kích thước request sau serialize**, kiểm tra ước lượng byte trong RAM chưa đủ; cần chừa overhead hoặc đo trực tiếp kích thước request trước khi gửi. Với các bản ghi quá lớn để nằm trong một lô, phải có đường xử lý **oversized record** rõ ràng; không tạo một lô vượt giới hạn chỉ để cố gắng gửi.

### 3.3. Theo thời gian chờ (*time-based batching*)

Phát lô khi đạt `maxWait` kể từ mốc hợp đồng (ví dụ lúc phần tử đầu tiên vào buffer), ngay cả khi chưa đủ `maxRecords`. Mục tiêu là giới hạn thời gian giữ bản ghi trong hàng chờ.

~~~text
Flush nếu:
  số bản ghi >= maxRecords
  HOẶC số bytes >= maxBytes
  HOẶC thời gian chờ >= maxWait
~~~

Một hệ thống streaming thường cần **kết hợp cả ba**. Phải định nghĩa rõ time trigger, độ chính xác của timer, điều kiện empty batch và xử lý bản ghi đến sát deadline.

### 3.4. Theo khóa hoặc ranh giới nghiệp vụ

Một số sink đòi lô chứa các bản ghi cùng partition/customer hoặc cùng transaction. Khi đó giới hạn còn phụ thuộc **khóa phân nhóm** hay **ranh giới giao dịch**. Nhưng không vì muốn “giữ mọi bản ghi của một khách hàng trong một lô” mà tạo buffer vô hạn cho hot key.

Nếu phép toán phải nhìn toàn bộ nhóm, có thể dùng external aggregation, state store, partial aggregates hoặc chiến lược chia nhóm có thể hợp nhất, thay vì coi một batch vô hạn là giải pháp.

### 3.5. Batching khác event-time window

**Batch** là đơn vị thực thi/ghi, còn **window** là tập dữ liệu theo ngữ nghĩa thời gian.

Ví dụ cửa sổ event time `[10:00,10:05)` có thể nhận hàng triệu sự kiện và phải xử lý qua nhiều batch. Ngược lại, một micro-batch lấy dữ liệu mỗi 1 giây có thể chứa event từ nhiều event-time window vì dữ liệu đến muộn.

Đừng dùng thời điểm flush một batch để tự suy ra bản ghi thuộc ngày/cửa sổ nghiệp vụ nào. Việc gán cửa sổ phải theo `eventTime`, timezone, watermark và chính sách late event được công bố.

## 4. Ước lượng ngân sách bộ nhớ

Để quyết định batch size, trước hết phải biết chương trình có bao nhiêu buffer có thể tồn tại **đồng thời**.

Gọi:

- `M_budget`: ngân sách bộ nhớ tổng được cấp **cho phần xử lý đang xét**, nhỏ hơn giới hạn bộ nhớ của toàn tiến trình/JVM; từ ngân sách này phải trừ phần nền và phần tạm thời trước khi phân bổ cho các batch buffer.
- `M_fixed`: chi phí nền của tiến trình, state store, cache, kết nối, index, GC headroom và dữ liệu khác.
- `P`: số lô đang xử lý đồng thời.
- `Q`: số lô tối đa đang xếp hàng chờ.
- `s`: bytes bộ nhớ dự phòng trên một bản ghi, gồm object và cấu trúc buffer.
- `B`: số bản ghi tối đa mỗi lô.

Một xấp xỉ thô để thiết kế:

\[
M_{\text{peak}}
\approx M_{\text{fixed}} + (P+Q)\times B \times s
+ M_{\text{temporary}}.
\]

Với `M_available = M_budget - M_fixed - M_temporary`, ta cần điều kiện bảo thủ:

\[
B \le \left\lfloor
\frac{M_{\text{available}}}{(P+Q)\times s}
\right\rfloor.
\]

Công thức **không phải dự đoán chính xác heap Java**: object graph có sharing, GC generations, serialization, thread stack và state khác nhau. Nó là phương tiện kiểm tra xem thiết kế có nguy cơ vượt ngân sách ngay từ đầu hay không.

### 4.1. Ví dụ tính

Giả sử dành tối đa **256 MiB** cho bộ đệm sau khi đã trừ nền, tạm thời và headroom. Có `P=4` lô đang chạy và `Q=4` lô chờ, mỗi bản ghi được dự phòng **8 KiB** trong RAM.

\[
B_{\max} \le \frac{256\times 1024\ \text{KiB}}{8\times 8\ \text{KiB}}
=4096\ \text{records}.
\]

Đây là **cận trên xấp xỉ** từ giả định, không phải kích thước được khuyến nghị mặc định. Có thể bắt đầu benchmark ở 256, 512, 1.024, 2.048 và quan sát heap, GC, p95 latency và retry trước khi tăng.

Nếu bản ghi có kích thước đuôi dài, không dùng **trung bình** duy nhất. Cần xem phân phối p95/p99, giới hạn kích thước từng bản ghi, thử worst-case, hoặc kết hợp **maxRecords + maxBytes** để tránh một payload khổng lồ phá vỡ ngân sách.

### 4.2. Giới hạn số lượng lô đang chờ

Một lỗi phổ biến:

~~~java
for (List<Row> batch : batches) {
    executor.submit(() -> send(batch));
}
~~~

Nếu `executor` nhận task không giới hạn hoặc queue không bounded, tốc độ đọc nguồn cao hơn tốc độ ghi sink sẽ khiến queue giữ ngày càng nhiều batch. Dù **mỗi batch có kích thước nhỏ**, tổng bộ nhớ vẫn tăng không giới hạn.

Cần giới hạn **concurrency và queue capacity**, chẳng hạn `ThreadPoolExecutor` với queue bounded cùng chính sách khi đầy, hoặc `Semaphore` giới hạn số task inflight. Khi chạm hạn mức, giảm tốc/pause upstream theo **backpressure** thay vì thêm buffer vô hạn.

### 4.3. Ngân sách ngoài heap

Đối với một số JDBC driver, network client, thư viện nén hoặc hệ thống streaming, dữ liệu còn tiêu thụ native/direct memory, socket buffers, file cache và bộ nhớ của tiến trình bên ngoài. Dùng `-Xmx` để xác định heap không đủ để suy ra tổng RSS của tiến trình. Cần theo dõi **heap, GC, direct/native memory, RSS và dung lượng state store** theo kiến trúc thực.

## 5. Chi phí thời gian: vì sao kích thước lô tối ưu không phải lớn nhất?

Một mô hình đơn giản:

\[
T(B) \approx T_0 + B\times t_r,
\]

trong đó:

- `T_0`: overhead cố định cho một batch, ví dụ network round-trip hoặc setup transaction.
- `t_r`: thời gian xử lý trung bình mỗi record.
- `B`: số record trong batch.

Thông lượng trên một worker nếu xử lý tuần tự và không có giới hạn khác là:

\[
Throughput(B) \approx
\frac{B}{T_0 + B\times t_r}.
\]

Khi tăng B, overhead `T_0/B` trên mỗi record giảm. Nhưng mô hình bỏ qua khóa database, tail latency, contention, nén, CPU spike, memory pressure, lỗi và throttling. Trong thực tế throughput có thể **đạt đỉnh rồi giảm** khi B quá lớn.

### 5.1. Latency có phần thời gian chờ lấp đầy lô

Nếu nguồn đến đều với tốc độ `r` bản ghi/giây, thời gian lấp đầy một batch khoảng:

\[
T_{\text{fill}}\approx \frac{B}{r},
\]

theo xấp xỉ thô. Một bản ghi đến sớm trong lô phải chờ các bản ghi đến sau; vì vậy độ trễ end-to-end gồm:

\[
Latency \approx WaitInBuffer + ProcessingTime + SinkAckTime.
\]

Với nguồn thưa, batch 1.000 có thể mất lâu mới đủ. `maxWait` giúp phát lô chưa đủ phần tử, nhưng timer không loại bỏ thời gian xử lý và queue backlog phía sau. Cần đo p95/p99 theo **bản ghi**, không chỉ thời gian của một batch.

### 5.2. Retry làm thay đổi bài toán tối ưu

Nếu sink thất bại ở cuối một batch 10.000 bản ghi và API chỉ cho phép retry **cả batch**, chi phí reprocess có thể lớn hơn lô 500. Nếu sink hỗ trợ nhận diện lỗi theo từng item, có thể retry subset — nhưng phải biết **mục nào đã commit** để không nhân đôi.

Một batch lớn làm tăng *failure blast radius* nếu ranh giới commit nằm ở batch. Lựa chọn phải cân bằng throughput với **retry cost, rollback cost, lock time và recovery time objective (RTO)**.

### 5.3. Điều kiện về SLA

Giả sử SLA yêu cầu phần lớn bản ghi được xác nhận trong vòng 200 ms. Nếu riêng việc đợi đủ batch đã có thể kéo dài 500 ms, kích thước batch không đáp ứng mục tiêu, dù throughput trung bình rất cao. Khi đó cần batch nhỏ hơn, timer flush ngắn hơn hoặc giảm số batch đang queue, thay vì chỉ tăng concurrency.

## 6. Java 17: chia lô theo số bản ghi mà không giữ toàn bộ nguồn

Ví dụ dưới đây dùng `Iterable<T>` và `Iterator<T>`, không cần tạo một `List` khổng lồ từ tệp hoặc kết quả truy vấn. Mỗi lô được chuyển tới một `BatchSink` đồng bộ. Nếu sink ném lỗi, phương thức dừng và **không tự xác nhận tiến độ nguồn**.

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

public class FixedSizeBatchExample {

    @FunctionalInterface
    interface BatchSink<T> {
        void accept(long batchNumber, List<T> rows)
                throws Exception;
    }

    static <T> void processBatches(
            Iterable<T> source,
            int maxRecords,
            BatchSink<T> sink) throws Exception {

        Objects.requireNonNull(source, "source");
        Objects.requireNonNull(sink, "sink");
        if (maxRecords <= 0) {
            throw new IllegalArgumentException(
                "maxRecords must be positive");
        }

        List<T> buffer = new ArrayList<>(maxRecords);
        long batchNumber = 0L;

        for (T row : source) {
            // Chính sách minh họa: bản ghi null không được phép.
            Objects.requireNonNull(row, "source row");
            buffer.add(row);

            if (buffer.size() == maxRecords) {
                batchNumber = Math.addExact(batchNumber, 1L);
                // Bản snapshot không đổi; sink không nhận mutable buffer.
                sink.accept(batchNumber, List.copyOf(buffer));
                // Chỉ giải phóng buffer sau khi sink trả về thành công.
                buffer.clear();
            }
        }

        if (!buffer.isEmpty()) {
            batchNumber = Math.addExact(batchNumber, 1L);
            sink.accept(batchNumber, List.copyOf(buffer));
        }
    }

    public static void main(String[] args) throws Exception {
        List<String> source = List.of(
            "e-1", "e-2", "e-3", "e-4", "e-5",
            "e-6", "e-7", "e-8", "e-9", "e-10"
        );

        processBatches(source, 4, (number, batch) ->
            System.out.println(number + ": " + batch));

        // 1: [e-1, e-2, e-3, e-4]
        // 2: [e-5, e-6, e-7, e-8]
        // 3: [e-9, e-10]
    }
}
~~~

### 6.1. Những đặc điểm đúng của ví dụ

- **Không giữ toàn bộ nguồn ở bộ đệm của thuật toán:** buffer tối đa `maxRecords`; dù ví dụ `main` tạo `List` nhỏ, `processBatches` có thể nhận `Iterable` từ nguồn đọc tuần tự.
- **Không bỏ phần đuôi:** sau vòng lặp, lô còn lại được flush.
- **Không tạo lô rỗng:** với input rỗng, sink không được gọi.
- **Kiểm tra giới hạn:** `maxRecords <= 0` bị từ chối ngay.
- **Không chia sẻ buffer mutable với sink:** `List.copyOf(buffer)` tạo snapshot chỉ đọc, phù hợp với nội dung phần tử được giả định không bị thay đổi sau đó.
- **Bảo toàn thứ tự duyệt của nguồn:** nếu `Iterable` có thứ tự xác định, các lô giữ thứ tự tương ứng; không suy ra thứ tự nghiệp vụ nếu nguồn vốn unordered.
- **Dừng khi sink lỗi:** không có khối `catch` lặng lẽ bỏ qua lô thất bại.

### 6.2. Những giới hạn cần bổ sung ở production

Ví dụ chỉ kiểm soát **số lượng**, không kiểm soát byte hoặc thời gian. Nó cũng không tự tạo transaction và không có offset/checkpoint.

`batchNumber` theo thứ tự trong **một lần duyệt** không phải khóa idempotency ổn định nếu đọc lại đầu vào theo thứ tự khác hoặc có bản ghi mới chen vào. Với source có phân vùng, nên dùng `sourceSnapshotId`, `partitionId`, `startOffset/endOffset` hoặc các `eventId` có thẩm quyền để xác định phạm vi lô và chống ghi lại.

Một `BatchSink` có thể đã ghi một phần rồi ném lỗi; vì vậy “sink ném exception” không chứng minh rằng không có dữ liệu nào đã commit. Cần **transaction**, idempotent item keys hoặc giao thức phân biệt phần đã commit trước khi retry.

### 6.3. Vì sao không dùng subList để giả định đã tiết kiệm bộ nhớ?

~~~java
List<Row> batch = allRows.subList(from, to);
~~~

`subList` thường là **view của danh sách gốc**, không phải bản sao độc lập. Nếu `allRows` chứa hàng triệu bản ghi, việc giữ các subList không giúp giải phóng danh sách gốc; thay đổi danh sách gốc còn có thể làm view lỗi hoặc thay đổi dữ liệu bất ngờ.

Nếu source đã là `List` cần chia để xử lý tại chỗ, `subList` có thể hữu ích trong phạm vi sống ngắn và không sửa list gốc. Nếu muốn lô độc lập, dùng `List.copyOf(allRows.subList(from,to))` và bảo đảm source được giải phóng khi không dùng nữa. Với đầu vào rất lớn, tốt hơn là **đọc từng phần từ đầu** như ví dụ trước.

## 7. Java 17: giới hạn đồng thời số record và byte

Với record có kích thước thay đổi mạnh, nên áp dụng **ít nhất hai ngưỡng**: số record tối đa và số byte tối đa. Bản ghi có kích thước vượt `maxBytes` phải bị từ chối hoặc đưa qua đường riêng; không được phát lô quá giới hạn.

Ví dụ sau sử dụng kích thước **payload UTF-8 của một trường dữ liệu** để minh họa. Trong sản xuất phải tính/đo **toàn bộ request đã serialize và overhead** theo contract của sink.

~~~java
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;
import java.util.function.ToLongFunction;

public class SizeBoundedBatchExample {

    @FunctionalInterface
    interface Sink<T> {
        void write(List<T> batch) throws Exception;
    }

    static <T> void sendBounded(
            Iterable<T> rows,
            int maxRecords,
            long maxBytes,
            ToLongFunction<T> sizeInBytes,
            Sink<T> sink) throws Exception {

        Objects.requireNonNull(rows, "rows");
        Objects.requireNonNull(sizeInBytes, "sizeInBytes");
        Objects.requireNonNull(sink, "sink");
        if (maxRecords <= 0 || maxBytes <= 0) {
            throw new IllegalArgumentException("Invalid limits");
        }

        List<T> batch = new ArrayList<>(maxRecords);
        long bytes = 0L;

        for (T row : rows) {
            Objects.requireNonNull(row, "row");
            long rowBytes = sizeInBytes.applyAsLong(row);
            if (rowBytes < 0 || rowBytes > maxBytes) {
                throw new IllegalArgumentException(
                    "OVERSIZED_OR_INVALID_RECORD");
            }

            boolean countFull = batch.size() == maxRecords;
            boolean byteFull = rowBytes > maxBytes - bytes;
            if (!batch.isEmpty() && (countFull || byteFull)) {
                sink.write(List.copyOf(batch));
                batch.clear();
                bytes = 0L;
            }

            batch.add(row);
            bytes = Math.addExact(bytes, rowBytes);
        }

        if (!batch.isEmpty()) {
            sink.write(List.copyOf(batch));
        }
    }

    record Payload(String id, String body) {}

    public static void main(String[] args) throws Exception {
        List<Payload> events = List.of(
            new Payload("e-1", "abc"),
            new Payload("e-2", "12345"),
            new Payload("e-3", "x"),
            new Payload("e-4", "yz")
        );

        sendBounded(
            events,
            3,   // maxRecords
            6L,  // maxBytes, chỉ tính bytes của body trong ví dụ
            p -> p.body().getBytes(StandardCharsets.UTF_8).length,
            batch -> System.out.println(
                batch.stream().map(Payload::id).toList()
            )
        );

        // [e-1]
        // [e-2, e-3]
        // [e-4]
    }
}
~~~

### 7.1. Tại sao kiểm tra `rowBytes > maxBytes - bytes`?

Trong khi `bytes` được giữ từ 0 đến `maxBytes`, biểu thức trừ tránh làm phép cộng `bytes + rowBytes` tràn `long` trong điều kiện kiểm tra. Khi đã có chỗ trong lô, `Math.addExact` là hàng rào phụ để phát hiện bất nhất số học.

Nếu record có `rowBytes == 0`, giới hạn count vẫn ngăn batch giữ vô hạn các record không chứa payload. Nhưng đây chỉ là ước lượng payload: **0 byte payload không đồng nghĩa 0 byte RAM** vì object và metadata vẫn có overhead.

### 7.2. Tại sao không lặng lẽ gửi oversized record?

Nếu một record 12 MiB nhưng sink chỉ cho request 8 MiB, tăng buffer hoặc thêm concurrency không giải quyết lỗi. Các lựa chọn cần công bố:

- **Reject/quarantine:** ghi nguồn, reason code `RECORD_TOO_LARGE`, kích thước và schema version.
- **Externalize:** đưa payload lớn vào object storage, chỉ gửi tham chiếu nếu hợp đồng sink hỗ trợ.
- **Split record:** chỉ khi định dạng và nghiệp vụ thực sự hỗ trợ chia một record thành nhiều phần và lắp lại chính xác.
- **Thay đổi giới hạn sink:** cần đánh giá giới hạn chính thức, hạ tầng và quyền thay đổi.

Không tùy ý cắt chuỗi UTF-8 tại byte bất kỳ hoặc làm mất field để ép một sự kiện hợp lệ vào batch.

## 8. Chia lô và Java Stream API

Java `Stream` cung cấp `map`, `filter`, `flatMap`, `collect`, `reduce`, `groupingBy` và nhiều thao tác khác. Nhưng **Stream API không tự bảo đảm batching có giới hạn tài nguyên**, nhất là khi dùng collector giữ toàn bộ dữ liệu.

### 8.1. Collector có thể giữ tất cả record

~~~java
List<Payment> all = payments.stream()
    .filter(this::isValid)
    .toList();
~~~

Nếu `payments` là nguồn rất lớn, `toList()` giữ mọi kết quả trong RAM. Tương tự:

~~~java
Map<String, List<Payment>> byCustomer =
    payments.stream().collect(
        Collectors.groupingBy(Payment::customerId)
    );
~~~

`groupingBy` mặc định tạo danh sách từng nhóm, và tổng bộ nhớ có thể tăng theo **N record**. Trong khi đó, nếu chỉ cần sum/count theo khách hàng, downstream `reducing`, `counting` hoặc `toMap(..., merge)` có thể chỉ cần state theo **K khóa**, nhưng vẫn cần xử lý K rất lớn.

### 8.2. Stream không thay thế cursor và checkpoint

Một `Stream` thường được tiêu thụ một lần; nó không tự có giao thức resume sau crash, offset broker hay transaction sink. Có thể dùng các thao tác Stream **bên trong mỗi batch**:

~~~java
for (List<Payment> batch : batches) {
    List<Payment> normalized = batch.stream()
        .map(this::normalize)
        .filter(this::valid)
        .toList();

    writeBatch(normalized);
}
~~~

Đoạn trên chỉ minh họa phương pháp (giả định `batches`, `Payment`, `normalize`, `valid`, `writeBatch` đã định nghĩa). Nếu nhóm chứa bản ghi cùng key trải qua nhiều batch, aggregate theo từng batch sẽ tạo **partial aggregate** và phải merge chính xác ở bước tiếp theo; không được xem mỗi batch là một nhóm hoàn chỉnh.

### 8.3. Parallel Stream và an toàn trạng thái

`parallelStream()` có thể thay đổi lịch thực thi và thứ tự xử lý side effects. Không nên sử dụng `parallelStream().forEach(batch -> writeBatch(batch))` khi sink cần thứ tự, idempotency và checkpoint theo nguồn mà không có giao thức riêng. Nếu cần song song, nên định nghĩa rõ:

- Tác vụ nào độc lập theo key/partition.
- Concurrency và queue bounded.
- Cách giữ thứ tự sự kiện **trong cùng key**.
- Cách hợp nhất kết quả partial và xử lý error.
- Cách commit progress sau khi task liên quan thực sự hoàn tất.

Một `ConcurrentHashMap` giải quyết một số race condition **trong cùng JVM**, nhưng không tạo exactly-once end-to-end giữa nhiều node và nhiều sink.

## 9. Chọn batch size cho JDBC và database

Database là một nơi batching đem lại lợi ích rõ nhờ giảm số lần round-trip và có thể tận dụng prepared statement. Nhưng cần tách **fetch size** khi đọc và **write batch size** khi ghi.

### 9.1. Khi đọc JDBC

`Statement.setFetchSize(n)` là một **gợi ý** cho JDBC driver về số hàng lấy mỗi lượt. Hành vi thực tế phụ thuộc driver, chế độ cursor, autocommit, database và cấu hình kết nối.

~~~java
try (PreparedStatement st = connection.prepareStatement(
        "SELECT id, amount FROM payments WHERE id > ? ORDER BY id")) {
    st.setLong(1, lastSeenId);
    st.setFetchSize(500);

    try (ResultSet rs = st.executeQuery()) {
        while (rs.next()) {
            long id = rs.getLong("id");
            BigDecimal amount = rs.getBigDecimal("amount");
            // Xử lý theo luồng hoặc đưa vào batch có giới hạn.
        }
    }
}
~~~

Đây là đoạn minh họa giả định `connection`, `lastSeenId` và các import JDBC đã có. `setFetchSize(500)` **không đảm bảo** driver chỉ giữ 500 hàng trong RAM. Cần xác minh thông số của driver thật và đo heap khi truy vấn lớn.

`ORDER BY id` có thể tạo thứ tự xác định nếu `id` là khóa duy nhất ổn định. Với bảng đang thay đổi, cần snapshot hoặc keyset pagination có ranh giới thích hợp để tránh bỏ sót/đọc trùng. Chỉ lưu `lastSeenId` không phát hiện các INSERT/UPDATE/DELETE ở ID cũ, nên không thay thế CDC.

### 9.2. Khi ghi JDBC bằng batch

Mẫu ghi cơ bản sau sử dụng transaction do caller quản lý:

~~~java
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.util.List;

record PaymentRow(String eventId, BigDecimal amount) {}

static void insertBatch(Connection connection,
                        List<PaymentRow> rows)
        throws SQLException {

    String sql = """
        INSERT INTO payments(event_id, amount)
        VALUES (?, ?)
        """;

    try (PreparedStatement ps =
             connection.prepareStatement(sql)) {
        for (PaymentRow row : rows) {
            ps.setString(1, row.eventId());
            ps.setBigDecimal(2, row.amount());
            ps.addBatch();
        }
        ps.executeBatch();
    }
}
~~~

**Đây không phải giao thức hoàn chỉnh tự commit/retry.** Nếu caller cần atomicity cho cả lô trong một database, phải cấu hình `autoCommit=false`, commit khi thành công và rollback khi thất bại, đồng thời biết trạng thái của transaction. `executeBatch()` có thể báo **partial update counts** khi lỗi tùy driver; cần kiểm tra tài liệu JDBC và ranh giới transaction thật, không mặc định thất bại là “không hàng nào được ghi”.

Ví dụ transaction minh họa:

~~~java
boolean previous = connection.getAutoCommit();
try {
    connection.setAutoCommit(false);
    insertBatch(connection, batch);
    // Có thể ghi checkpoint/outbox trong cùng transaction DB.
    connection.commit();
} catch (SQLException | RuntimeException ex) {
    connection.rollback();
    throw ex;
} finally {
    connection.setAutoCommit(previous);
}
~~~

Đoạn mã giả định caller **sở hữu transaction và connection**, không có transaction bao ngoài hoặc connection pool đang quản lý giao dịch. Trong production phải cân nhắc lỗi khi `rollback()`/`setAutoCommit()`, transaction timeout, deadlock và việc khôi phục trạng thái kết nối an toàn. Tránh kéo dài transaction qua nhiều lời gọi mạng không liên quan.

### 9.3. Tác động của kích thước JDBC batch

Batch quá nhỏ: nhiều round-trip và transaction.

Batch quá lớn: có thể gây transaction log tăng, giữ khóa lâu, tăng chi phí rollback, timeout và memory. Database có thể giới hạn số tham số, kích thước statement/request hoặc tốc độ ghi.

Một bài benchmark hợp lý có thể thử **100, 250, 500, 1.000, 2.000** hàng/lô, nhưng **đây chỉ là các mốc thử nghiệm, không phải chuẩn áp dụng chung**. Phải đo trên cùng database/driver, schema, index, mức concurrency và phân phối kích thước record như production.

## 10. Chọn batch size cho API, broker và sink khác

### 10.1. HTTP/gRPC và các API nhiều phần tử

Nếu đích có endpoint nhận danh sách, batching có thể giảm request overhead. Nhưng phải xem:

- `maxItemsPerRequest`, `maxRequestBytes`, timeout, rate limit.
- Semantics trả về: thành công toàn bộ hay kết quả riêng mỗi item.
- Phân biệt lỗi `429/503` có thể retry với lỗi validation `400` có thể cần cách ly record.
- Cách xử lý partial success và idempotency keys.
- Thứ tự xử lý: API có đảm bảo thứ tự thành viên trong batch hay không.

Tăng batch size để giảm số request nhưng tạo request vượt giới hạn là **đi ngược mục tiêu**. Nên có giới hạn byte, count, wait và concurrency, đồng thời điều chỉnh theo phản hồi backpressure.

### 10.2. Message broker và micro-batching

Một consumer có thể poll nhiều message rồi xử lý theo batch. Nhưng một message batch có thể chứa **nhiều partition** với tiến độ khác nhau. Cần giữ metadata `topic/partition/offset` của từng record, không sử dụng một số thứ tự batch chung để commit tiến độ cho mọi partition.

Ví dụ nếu partition 0 đã xử lý offset 101–120 nhưng partition 1 mới xử lý 51–55, tiến độ phải phản ánh các **phạm vi liên tục đã hoàn thành riêng cho từng partition**. Commit offset 120 cho partition 1 là sai dù hai tập message nằm trong cùng micro-batch.

Micro-batch có thể được kích hoạt bởi số message, số byte hoặc timer, nhưng **event-time window** vẫn được xác định độc lập theo timestamp nghiệp vụ và watermark.

### 10.3. Object storage và file output

Ghi một file cho mỗi bản ghi thường tạo quá nhiều file nhỏ; ghi một file khổng lồ có thể tăng thời gian hoàn tất và khó retry. Có thể dùng kích thước file mục tiêu theo byte, phân vùng theo ngày/currency và manifest.

Một file output được ghi xong chưa chắc đã có thể công bố: cần kiểm tra checksum, row count, schema, partition và tập file bắt buộc. Có thể ghi các file tạm và chỉ công bố manifest hoặc snapshot version khi toàn bộ batch/job đạt điều kiện.

## 11. Commit, checkpoint, retry và idempotency theo lô

**Một batch là đơn vị thuận tiện để vận hành, không tự động là transaction nguyên tử.** Muốn chạy lại an toàn, phải phân biệt:

1. **Đã đọc:** nguồn trả record vào bộ đệm.
2. **Đã tính:** parse/transform/aggregate xong trong RAM.
3. **Đã ghi:** sink nhận dữ liệu; chưa chắc đã commit bền vững.
4. **Đã commit:** đầu ra đủ điều kiện bền vững theo hợp đồng.
5. **Đã checkpoint:** tiến độ nguồn được lưu, có thể resume đúng ranh giới.

Nếu cập nhật checkpoint ngay sau khi `readBatch()` mà trước khi `writeBatch()` hoàn tất, crash có thể làm mất cả lô. Nếu ghi sink thành công nhưng crash trước checkpoint, source có thể phát lại lô; vì thế sink hoặc bộ xử lý phải hỗ trợ idempotency.

### 11.1. Crash timeline

~~~text
t0  Đọc source positions 100..199
t1  Chuẩn hóa, validate, dedup
t2  Ghi 100 bản ghi vào sink
t3  Sink trả kết quả thành công và commit bền vững
t4  Crash trước khi checkpoint source=199
t5  Restart: đọc lại 100..199
~~~

Kết quả ở t5 **không được nhân đôi**. Có thể dùng unique `eventId`, `INSERT ... ON CONFLICT` có chính sách, upsert theo version hoặc outbox/checkpoint chung phạm vi transaction. Nếu các phần tử trong lô có khả năng khác nhau về kết quả, phải lưu/tra **trạng thái từng item** hoặc nguồn metadata đủ để retry phần chưa hoàn tất.

### 11.2. Khóa idempotency

Một khóa batch kiểu:

~~~text
(batchJobId, snapshotId, partitionId, startOffset, endOffset, policyVersion)
~~~

có thể giúp nhận diện một lô **nếu ranh giới và thứ tự đầu vào ổn định**. Nhưng khi thay batch size từ 1.000 sang 500, các batch ID thay đổi dù cùng sự kiện. Vì vậy với nghiệp vụ có tác dụng một lần (ghi nhận giao dịch, thanh toán), **khóa idempotency của từng sự kiện hoặc thực thể** thường là lớp bảo vệ quan trọng hơn một batch ID thuần túy.

Phải phân biệt:

- **Message occurrence:** vị trí nguồn cụ thể của lần đọc.
- **Logical event identity:** một sự kiện nghiệp vụ có thể xuất hiện lại ở vị trí khác khi republish.
- **Batch execution identity:** lần gom các occurrence để gửi tới sink.

Nhầm ba định danh này có thể làm replay sau khi thay kích thước lô bị ghi trùng.

### 11.3. Partial success

Nếu một batch có 100 record và sink báo 95 thành công, 5 lỗi:

- Nếu API có per-item status ổn định và thành công đã commit bền vững, ghi lại 5 item chưa thành công hoặc retry cả batch qua item-level idempotency.
- Nếu trạng thái không rõ do timeout, phải **reconcile** theo khóa idempotency trước khi gửi lại.
- Nếu một lỗi dữ liệu không thể retry, đưa item sang quarantine với reason code theo chính sách.
- Không coi 95 thành công là batch hoàn tất nếu hợp đồng yêu cầu tất cả 100 record được lưu hoặc xử lý lỗi rõ ràng.

Một chiến lược khác là transaction toàn lô khi sink hỗ trợ và yêu cầu tính nguyên tử; không đánh đổi tính nhất quán lấy throughput mà không có hợp đồng.

### 11.4. Retry với backoff

Retry nên có giới hạn lần thử, `exponential backoff` và jitter khi phù hợp, phân biệt lỗi tạm thời với lỗi vĩnh viễn, và không tăng vô hạn concurrency. Lỗi retry của batch lớn có thể tạo **thundering herd** hoặc tăng tải trên dịch vụ vốn đang yếu. Có thể giảm batch size khi nhận lỗi kích thước request hoặc dấu hiệu overload, nhưng chỉ khi việc chia lại lô **không phá vỡ transaction/ordering**.

## 12. Batch và streaming: cách chọn lô khác nhau

| Chủ đề | Batch hữu hạn | Streaming liên tục |
| --- | --- | --- |
| Điểm kết thúc | Có snapshot/manifest cuối | Thường không có kết thúc tự nhiên |
| Động cơ chia lô | Giảm RAM, chia công việc, ghi hiệu quả | Cân bằng throughput/latency và backpressure |
| Ranh giới input | File range, query partition, snapshot | Partition offset, poll, event stream |
| Flush cuối | Bắt buộc xử lý remainder | Timer/điều kiện dừng hoặc shutdown có kiểm soát |
| State | Có thể lưu partial/aggregate theo lô | Cần keyed state/window/timer/checkpoint |
| Retry | Có thể chạy lại batch/file partition | Có thể replay từng offset/partition |
| Latency | Thường ưu tiên throughput/RTO | Có thể có SLA p95/p99 rất chặt |
| Đối soát | Row counts và manifest đầu-cuối | Checkpoint, lag, watermark, dedup và metric theo kỳ |

### 12.1. Các bước có trạng thái không thể tùy tiện chia lô

**Dedup:** nếu cùng `eventId` nằm ở hai batch khác nhau, dedup chỉ bên trong từng batch sẽ không loại bản trùng xuyên batch. Cần state hoặc unique key bền vững theo phạm vi dedup.

**Grouping:** nếu một khách hàng có record trong nhiều batch, từng batch tạo partial summary; phải merge partial theo khóa và bảo vệ khỏi retry.

**Join:** nếu bản ghi hai phía xuất hiện ở hai batch khác nhau, join chỉ trong từng batch có thể bỏ sót; cần state, index, cửa sổ/TTL hoặc database join phù hợp.

**Sorting/top-K:** sort từng batch rồi nối danh sách không tạo thứ tự toàn cục. Cần merge sort hoặc thuật toán external/top-K phù hợp.

**Event-time windows:** cận cửa sổ dựa trên thời gian sự kiện, không phải giới hạn batch; bản ghi đến muộn có thể điều chỉnh trạng thái của cửa sổ trước.

### 12.2. Partial aggregates khi batch nhỏ

Với phép tổng `SUM` và `COUNT`, mỗi batch có thể tạo:

~~~text
partial[batchId, groupKey] = {sum, count}
~~~

Sau đó gộp theo `groupKey`. Nhưng nếu phát lại cùng `batchId` và merge lại partial, tổng bị nhân đôi. Cần cơ chế chỉ áp dụng mỗi partial đã commit **một lần**, hoặc tái tính/ghi đè theo manifest version.

Với `AVG`, giữ `sum + count` rồi chia ở cuối; không lấy trung bình của các trung bình batch nếu số record mỗi batch khác nhau. Với `MIN/MAX`, cần comparator và tie-breaker; với `DISTINCT COUNT` hoặc median, cần state/thuật toán phù hợp hơn.

## 13. Khi nào chia lô theo byte có ích hơn số lượng?

Có những workload mà số record không phản ánh tiêu thụ thực tế:

| Workload | Phân phối kích thước | Chiến lược khuyến nghị |
| --- | --- | --- |
| Giao dịch chuẩn schema nhỏ và đều | Thường ổn định | Count + maxWait; thêm byte limit nếu sink quy định |
| Log JSON có payload biến thiên | Có tail dài | Count + serialized bytes + maxWait |
| Hình/attachment hoặc binary lớn | Chênh lệch nhiều bậc | Record-level size limit, object storage, không ép vào batch lớn |
| JDBC hàng rộng chứa text/array | Heap và network khó đo bằng row count | Đo row size, fetch size, batch buffer bytes |
| File output sang object store | Muốn tránh tiny files | Mục tiêu bytes/file và commit manifest |
| Streaming latency-sensitive | Luồng đến không đều | Count nhỏ hoặc time flush thấp, bounded queue |
| Phân tán nhiều partition | Mỗi partition tốc độ khác nhau | Per-partition progress và giới hạn inflight riêng |

Nếu áp dụng cả count, bytes và time, phải xác định **lý do flush** để giám sát. Ví dụ metric `batch_flush_reason=COUNT|BYTES|TIME|SHUTDOWN` giúp nhận biết cấu hình không phù hợp: nếu 95% batch flush do timer với size rất nhỏ, tăng `maxRecords` sẽ không giúp giảm số lượt gọi.

## 14. Điều chỉnh kích thước lô dựa trên đo tải

Không có con số cố định phù hợp cho mọi pipeline. Một phép benchmark cần điều khiển biến số và so sánh kết quả trên dữ liệu đủ đại diện.

### 14.1. Lập kế hoạch thử nghiệm

1. **Chốt workload:** kích thước payload, số key, mức skew, tỷ lệ lỗi, concurrency, source rate và sink behavior gần production.
2. **Chọn baseline:** ví dụ batch 250 record, maxWait 100 ms, concurrency 4, byte cap theo giới hạn sink.
3. **Thử một biến mỗi lần:** 100 → 250 → 500 → 1.000 → 2.000 record; giữ các tham số còn lại cố định.
4. **Warm up:** loại bỏ sai lệch do JVM JIT, connection establishment, cache và khởi tạo driver.
5. **Chạy nhiều lượt:** lấy trung vị và phân phối, tránh kết luận từ một lần chạy bất thường.
6. **Đo cả kết quả nghiệp vụ:** row counts, duplicates, missing records, sum/count sau aggregate, số lỗi retry.
7. **Kiểm tra khi lỗi:** timeout, partial success, một sink chậm, crash sau write trước checkpoint, record lớn bất thường.
8. **Chọn cấu hình đáp ứng mọi SLO**, không chỉ throughput cao nhất.
9. **Triển khai có kiểm soát:** canary/ramp-up, quan sát metrics và có khả năng rollback.

Các giá trị 100–2.000 chỉ là **ví dụ bộ tham số thử nghiệm**. Với một số API giới hạn vài chục item, hoặc một DB tối ưu tới hàng nghìn item, dải thử phải khác.

### 14.2. Bộ metric cần đo

| Nhóm | Metric | Câu hỏi |
| --- | --- | --- |
| Thông lượng | `records_committed_per_sec`, `bytes_committed_per_sec` | Thực sự xử lý được bao nhiêu kết quả bền vững? |
| Kích thước | `batch_records_p50/p95/p99`, `batch_bytes_p95/p99` | Lô có thật sự đạt ngưỡng đã cấu hình? |
| Độ trễ | `record_end_to_end_p95/p99`, `batch_processing_p95` | Bản ghi chờ bao lâu? |
| Tài nguyên | `heap_used`, `rss`, `gc_pause`, `direct_memory` | Có đệm vượt ngân sách không? |
| Đồng thời | `inflight_batches`, `queue_depth`, `blocked_upstream_time` | Có backpressure hay queue vô hạn? |
| Sink | `sink_round_trips`, `sink_timeout_count`, `partial_failures` | Batch lớn có làm sink quá tải? |
| Retry | `retry_batches`, `retry_records`, `duplicate_attempts` | Có tăng chi phí phục hồi? |
| Kết quả | `input_count`, `committed_count`, `quarantined_count`, `sum_by_currency` | Có mất hoặc nhân đôi dữ liệu? |
| Tiến độ | `checkpoint_age`, `source_lag`, `last_durable_offset` | Sau crash có resume an toàn không? |
| Cấu hình | `batch_policy_version`, `maxRecords`, `maxBytes`, `maxWait` | Lần chạy nào dùng cấu hình nào? |

Metric `processing_attempts` có thể tăng khi retry; không dùng nó làm `unique_committed_records`. Với nhiều currency, tổng tiền phải được đối soát theo currency, không cộng các đơn vị khác nhau.

### 14.3. Lô lớn hơn nhưng hệ thống chậm hơn: đọc metric thế nào?

Giả sử tăng batch size từ 500 lên 5.000:

- Round-trip giảm 10 lần.
- Heap peak tăng mạnh, p99 GC pause tăng.
- Sink lock transaction kéo dài và conflict tăng.
- Retry của một batch 5.000 record mất nhiều thời gian.
- P99 end-to-end latency tăng dù throughput trung bình không tăng.

Đây là tín hiệu **batch size quá lớn** cho workload hiện tại. Điều chỉnh có thể là giảm batch size, hạn chế concurrency, kiểm soát byte cap, cải thiện sink hoặc chia partition, thay vì tăng batch size nữa.

### 14.4. Batch size động (*adaptive batching*)

Một số hệ thống có thể điều chỉnh:

- Giảm `maxRecords` khi sink trả `429`, timeout hoặc độ trễ tăng.
- Tăng có giới hạn khi sink ổn định, queue có backlog và memory headroom đủ.
- Giữ `maxBytes` dưới giới hạn request.
- Giữ `maxWait` để không vi phạm latency SLO.
- Đặt cận trên/dưới, thời gian ổn định và hysteresis để tránh cấu hình dao động liên tục.

Thay batch size lúc chạy có thể làm thay đổi **ranh giới batch**; vì vậy idempotency không nên phụ thuộc vào batch number tạm thời. Nếu tính toán partial hoặc checkpoint dùng batch ID, cần định nghĩa lại khóa logic hoặc dùng event-level dedup/manifest rõ ràng.

## 15. Lỗi thiết kế thường gặp

**Đọc toàn bộ nguồn rồi mới chia.** Gọi `readAllLines()` hoặc `toList()` trên dữ liệu lớn, sau đó `partition()`, không giảm peak RAM đầu vào.

**Bỏ lô cuối nhỏ hơn giới hạn.** Chỉ flush khi `size == maxRecords` rồi kết thúc vòng lặp khiến remainder mất. Cần flush khi nguồn kết thúc/shutdown theo hợp đồng.

**Chỉ giới hạn số record.** Một payload cực lớn vẫn vượt memory/HTTP request limits; cần byte cap và record-level size limit.

**Tạo queue không giới hạn.** Buffer mỗi batch nhỏ nhưng hàng chục nghìn batch xếp hàng vẫn gây OOM.

**Dùng batch ID là chỉ số vòng lặp để chống trùng.** Khi đổi batch size hoặc thứ tự input, batch ID thay đổi và không bảo vệ event-level side effects.

**Commit offset sau khi đọc thay vì sau khi ghi bền vững.** Crash có thể gây mất kết quả.

**Retry toàn batch không có idempotency.** Gửi lại các item đã thành công tạo giao dịch hoặc tổng tiền trùng.

**Coi JDBC fetch size là write batch size.** Chúng là hai tham số ở hai phía và có tác động khác nhau; fetch size còn phụ thuộc driver.

**Lấy micro-batch processing time làm event-time window.** Sự kiện đến muộn bị gán sai cửa sổ.

**Tách một group thành nhiều batch rồi tính riêng không merge.** Báo cáo nhóm bị thiếu hoặc nhân đôi.

**Tăng concurrency mà không tính tổng buffer.** `P × B × s` cùng queue có thể vượt heap dù mỗi batch vừa với RAM.

**Giữ transaction quá lâu.** Batch rất lớn có thể kéo dài lock, transaction log và rollback time.

**Thấy throughput cao liền kết luận tốt.** Cần kiểm tra p99 latency, error rate, queue depth, memory và số record thực sự committed.

## 16. Ma trận kiểm thử batching

| Test | Tình huống | Kết quả kỳ vọng |
| --- | --- | --- |
| T01 | Input rỗng | Không phát batch rỗng |
| T02 | 1 record, `maxRecords=4` | Một batch chứa 1 record |
| T03 | 4 record, `maxRecords=4` | Một batch đúng 4 record |
| T04 | 10 record, `maxRecords=4` | Các batch 4, 4, 2; không mất phần đuôi |
| T05 | 10.003 record, `maxRecords=1.000` | 11 batch; 10 batch đủ, một batch 3 |
| T06 | `maxRecords=0` hoặc âm | Từ chối cấu hình |
| T07 | Một record có kích thước lớn hơn `maxBytes` | Reject/quarantine có reason, không gửi request quá giới hạn |
| T08 | Record vừa chạm `maxBytes` | Có thể gửi riêng một batch nếu overhead hợp đồng cho phép |
| T09 | Nhiều record kích thước 0 | Count cap vẫn ngăn batch vô hạn |
| T10 | Size estimator trả số âm | Bị từ chối |
| T11 | Bản ghi null khi hợp đồng không cho phép | Từ chối/route lỗi rõ, không mất âm thầm |
| T12 | Sink ném lỗi tại batch thứ 2 | Ngừng/đánh dấu lỗi, không checkpoint vượt dữ liệu chưa commit |
| T13 | Sink ghi 95/100 rồi timeout | Retry/reconcile có idempotency, không ghi trùng 95 item |
| T14 | Crash sau sink commit nhưng trước source checkpoint | Replay không nhân đôi kết quả |
| T15 | Đổi batch size sau restart | Event-level idempotency vẫn đúng |
| T16 | Nhiều partition trộn vào micro-batch | Offset được commit riêng theo partition đã hoàn tất liên tục |
| T17 | Nguồn thưa, maxWait nhỏ | Flush lô chưa đủ để đáp ứng latency SLO |
| T18 | Nguồn lớn, sink chậm | Queue bounded kích hoạt backpressure, memory không tăng vô hạn |
| T19 | 100 record JSON có vài payload rất lớn | Byte cap flush sớm hơn count cap |
| T20 | 8 worker cùng batch 4.000 record | Tính tổng buffer và đo GC/RSS đúng ngân sách |
| T21 | Dedup ID nằm ở hai batch khác nhau | Không cộng trùng nếu dedup scope là toàn bộ nguồn |
| T22 | Một khóa group nằm ở nhiều batch | Partial aggregates được merge đúng |
| T23 | Event đến muộn qua nhiều micro-batch | Vẫn thuộc event-time window đúng |
| T24 | JDBC batch thất bại một phần | Có transaction/rollback hoặc xử lý theo per-row status |
| T25 | Snapshot/file thay đổi khi retry | Phát hiện mismatch ranh giới, tránh dùng lại batch ID sai |
| T26 | Batch size lớn gây p99 tăng | Benchmark phát hiện và không chọn cấu hình vi phạm SLO |
| T27 | Shutdown khi buffer còn record | Flush an toàn hoặc checkpoint/rerun theo hợp đồng |
| T28 | Group skew/hot key | Không giữ một nhóm vô hạn, có state/partition/partial phù hợp |

### 16.1. Đối soát số lượng

Với input hữu hạn, sau khi phân loại thành các nhánh loại trừ nhau:

\[
N_{\text{input}}
= N_{\text{committed}}
+ N_{\text{rejected}}
+ N_{\text{pending}},
\]

**chỉ khi** các nhóm này cùng đếm theo một định nghĩa occurrence duy nhất, không đếm các attempt retry như record mới. Trong một job hoàn tất, `pending=0` nếu hợp đồng yêu cầu toàn bộ record được giải quyết. Nếu một record có thể phát sinh nhiều output do `flatMap` hoặc join một-nhiều, cần đối soát theo **phép biến đổi cụ thể**, không áp đặt phương trình input=output.

Với dữ liệu giao dịch, thêm bất biến theo currency:

\[
\sum_{\text{valid unique source}} amount
=
\sum_{\text{committed aggregate}} amount
\]

trên cùng snapshot, cùng policy, cùng đơn vị và cùng ranh giới event time. Không thể suy ra độ chính xác từ số batch hoặc số record đã gửi request; cần kết quả đã commit và bước đối soát.

## 17. Bài tập vận dụng: nạp giao dịch từ nhiều nguồn

Một nền tảng thương mại điện tử xây dựng pipeline:

~~~text
CSV lịch sử + JDBC + Kafka
    -> parse + normalize
    -> validate + dedup
    -> transform + join
    -> aggregate theo (customerId, currency, businessDate)
    -> ghi database + audit/quarantine
~~~

Dữ liệu lịch sử có **12 triệu giao dịch**, payload từ 500 bytes tới 200 KiB. Có một số khách hàng rất lớn, broker có thể phát lại sự kiện và API ghi đích giới hạn **8 MiB/request**, đồng thời yêu cầu p95 end-to-end latency cho luồng sự kiện dưới 500 ms. Batch lịch sử cần hoàn tất nhanh nhưng không được vượt ngân sách heap đã cấu hình.

**Yêu cầu thiết kế:**

1. Xác định **ba loại giới hạn**: `maxRecords`, `maxSerializedBytes`, `maxWait`.
2. Giải thích vì sao không dùng một batch duy nhất cho 12 triệu record và vì sao record 200 KiB ảnh hưởng byte cap nhiều hơn count cap.
3. Với ngân sách buffer 256 MiB, 4 batch đang chạy và 4 batch chờ, giả định 8 KiB RAM/record: tính cận trên theo mô hình và đề xuất dải benchmark bảo thủ.
4. Viết hàm Java đọc từng record và flush batch theo count/byte; bảo đảm không bỏ phần cuối.
5. Thiết kế đường xử lý oversized record và invalid JSON, có reason code và truy vết nguồn.
6. Quy định khóa idempotency của từng giao dịch; nêu rủi ro nếu chỉ dùng `batchNumber`.
7. Thiết kế checkpoint riêng cho từng Kafka partition và manifest cho batch từ tệp.
8. Phân biệt JDBC fetch size với kích thước batch ghi; chỉ ra cách benchmark cả hai.
9. Nếu một event cùng `eventId` xuất hiện trong hai batch, đưa ra giải pháp dedup xuyên batch.
10. Nếu một khách hàng xuất hiện trong nhiều batch, thiết kế partial aggregate chính xác và merge không nhân đôi khi retry.
11. Đề xuất dashboard đo records committed/sec, heap/RSS, p95/p99 latency, GC pause, queue depth, batch size histogram và replay.
12. Thử thay đổi batch size động khi sink trả `429` và chứng minh vẫn đúng số liệu khi đọc lại.

**Gợi ý lời giải:**

- Bắt đầu benchmark trong dải **vài trăm đến vài nghìn record** nhưng không coi đó là cấu hình cuối; dùng byte cap **thấp hơn giới hạn API thực** sau khi trừ metadata/envelope.
- Đọc nguồn qua cursor/iterator hoặc consumer poll; không gọi `readAll` trước.
- Dùng buffer bounded và concurrency/queue bounded; khi đầy phải có backpressure.
- Dùng transaction hoặc idempotent upsert ở sink; ghi manifest/checkpoint sau khi dữ liệu và audit cần thiết đã bền vững.
- Với tiền, cộng bằng `BigDecimal` và giữ currency trong khóa nhóm; merge partial có tracking theo batch/snapshot version.
- Với streaming, maxWait đặt theo latency SLO thực tế, không phụ thuộc thời điểm đóng event-time window.

### 17.1. Bài tập nhỏ bằng Java

Dùng `FixedSizeBatchExample`:

1. Thay source thành 11 phần tử và `maxRecords=4`; kiểm tra batch size `4, 4, 3`.
2. Kiểm tra input rỗng và `maxRecords=1`.
3. Tạo sink ném ngoại lệ ở batch thứ hai; chứng minh phương thức không tiếp tục batch thứ ba.
4. Thêm đếm số record đã được sink xác nhận nhưng không nhầm với số record **đã commit durable**.
5. Tạo một `Iterable` giả lập đọc một record mỗi lượt, đo peak buffer và chứng minh không cần tạo danh sách toàn bộ input.
6. Đổi sang `SizeBoundedBatchExample`; đo nguyên nhân flush theo COUNT/BYTES và bổ sung timer flush nếu triển khai thành consumer thực.

## 18. Checklist trước khi triển khai

- [ ] Đã phân biệt batch đọc, batch xử lý, batch ghi, commit/checkpoint và event-time window.
- [ ] Có giới hạn count, bytes và thời gian chờ phù hợp với nguồn/sink.
- [ ] Có quy tắc cho input rỗng, lô cuối, record null và oversized record.
- [ ] Đã ước lượng tổng bộ nhớ từ batch size, concurrency, queue và kích thước record p95/p99.
- [ ] Không cần giữ toàn bộ nguồn trong `List` trước khi chia lô; có cursor/iterator/stream phù hợp.
- [ ] Có bounded queue và backpressure khi sink chậm.
- [ ] Đã đo throughput **committed**, p95/p99 latency, heap, GC, RSS và tỷ lệ lỗi.
- [ ] Không dùng batch number không ổn định làm bảo vệ idempotency duy nhất.
- [ ] Batch ghi và checkpoint có quy tắc atomicity/recovery đã công bố.
- [ ] Có xử lý partial success, retry có backoff, dead-letter/quarantine và retry horizon.
- [ ] Đã kiểm chứng dedup, join, grouping và aggregate qua ranh giới nhiều batch.
- [ ] Streaming giữ progress theo partition, quản lý watermark, late events và trạng thái theo key/window.
- [ ] Benchmark dùng dữ liệu đại diện, có test trường hợp lỗi, skew và thay đổi batch size.
- [ ] Khi có adaptive batching, cấu hình có giới hạn và version, không làm thay đổi kết quả nghiệp vụ âm thầm.

**Kết luận:** Chia dữ liệu thành lô giúp cân bằng **bộ nhớ, số lần I/O, thông lượng và độ trễ**, nhưng không có một `batchSize` tối ưu cho mọi workload. Một thiết kế đáng tin cậy phải kết hợp giới hạn record/byte/time, ngân sách bộ nhớ của tất cả lô đồng thời, backpressure và đo tải thực tế; đồng thời bảo vệ tính đúng đắn qua dedup, partial aggregation, checkpoint, idempotency và xử lý lỗi. Trong DATA_PROCESSING, Java Collections và Stream API hỗ trợ xử lý bên trong lô, còn pipeline batch/streaming phân tán cần thêm ranh giới nguồn và sink bền vững để có thể chạy lại mà không mất hoặc nhân đôi dữ liệu.
