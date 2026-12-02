# Đánh giá chi phí làm nóng, tuần tự hóa và truyền dữ liệu

## 1. Vì sao pipeline nhanh trên dữ liệu nhỏ nhưng chậm khi chạy thật?

Trong module **DATA_PROCESSING**, một pipeline có thể đọc dữ liệu, chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp bằng Java Collections hoặc Stream API. Sau đó, dữ liệu có thể được ghi ra file, database, message broker hoặc chuyển sang một tiến trình khác để tiếp tục xử lý. Bên cạnh thời gian thực thi các phép toán, hệ thống còn phải trả những chi phí dễ bị bỏ sót:

- **Làm nóng (warm-up):** khởi tạo JVM, nạp class, biên dịch JIT, thiết lập kết nối, nạp schema, tạo cache hoặc khởi tạo tài nguyên xử lý.
- **Tuần tự hóa (serialization) và giải tuần tự hóa (deserialization):** chuyển object thành bytes hoặc định dạng lưu trữ rồi khôi phục lại dữ liệu.
- **Truyền dữ liệu (data transfer):** vận chuyển bytes giữa bộ nhớ, ổ đĩa, tiến trình, máy chủ hoặc các partition; bao gồm thời gian chờ, giao thức, hàng đợi và giới hạn băng thông.

Ba nhóm chi phí này đặc biệt quan trọng khi so sánh **batch, streaming và xử lý phân tán**. Batch ngắn có thể chịu chi phí khởi tạo lớn; streaming cần giữ độ trễ thấp khi gửi nhiều thông điệp nhỏ; còn xử lý phân tán phải chuyển dữ liệu giữa các node, đặc biệt ở các bước shuffle, join và group by.

Mục tiêu của bài học là biết **đo, tách và diễn giải** các khoản chi phí trước khi tối ưu. Người học cần xác định bottleneck dựa trên số liệu, kiểm chứng sự đánh đổi giữa CPU, bộ nhớ, throughput và latency, đồng thời bảo đảm kết quả nghiệp vụ không thay đổi.

## 2. Mô hình thời gian: đừng chỉ đo mỗi hàm xử lý

Một luồng xử lý có thể được quan sát như sau:

~~~mermaid
flowchart LR
    A["Khởi tạo<br/>JVM, class, JIT, kết nối"] --> B["Đọc / decode"]
    B --> C["Chuẩn hóa, lọc,<br/>join, tổng hợp"]
    C --> D["Encode / nén"]
    D --> E["Truyền / ghi / chờ"]
    E --> F["Nhận / decode<br/>ở phía đích"]
~~~

Với **một yêu cầu tuần tự, không chồng lấp công việc**, có thể mô tả gần đúng:

\[
T_{\mathrm{end-to-end}}
=T_{\mathrm{startup}}+T_{\mathrm{read}}+T_{\mathrm{decode}}
+T_{\mathrm{process}}+T_{\mathrm{encode}}+T_{\mathrm{transfer}}
+T_{\mathrm{destination}}.
\]

Ở đây:

- `T_startup` bao gồm khởi tạo một lần hoặc khởi tạo lại khi tiến trình hay kết nối thay đổi.
- `T_encode` và `T_decode` tiêu thụ CPU và thường tạo thêm object, buffer.
- `T_transfer` có thể gồm thời gian ghi/đọc, mạng, giao thức, đợi hàng, retry và backpressure; cần xác định rõ điểm bắt đầu/kết thúc khi đo.
- `T_destination` có thể là ghi bền vững, xử lý tại consumer, flush hoặc commit tùy hợp đồng.

**Đây là mô hình chia giai đoạn để phân tích, không phải công thức cộng máy móc cho mọi pipeline.** Nếu các stage chạy bất đồng bộ, sử dụng buffering hoặc nhiều node, chúng có thể chồng lấp thời gian. Khi đó, latency của một bản ghi, thời gian hoàn thành cả batch và throughput ổn định là ba đại lượng khác nhau. Ở trạng thái ổn định, năng lực của stage chậm nhất hoặc tài nguyên dùng chung thường giới hạn throughput; backpressure, partition skew và overhead phối hợp vẫn có thể làm throughput thấp hơn giới hạn lý thuyết.

### Các chỉ số nên thu thập

| Chỉ số | Ý nghĩa | Ghi chú khi đo |
|---|---|---|
| Cold-start / time-to-first-result | Từ lúc bắt đầu chạy mới đến khi có kết quả hợp lệ đầu tiên | Phân biệt khởi động tiến trình, mở kết nối và nạp dữ liệu |
| Warm latency p50/p95/p99 | Phân bố độ trễ khi hệ thống đã ổn định | Dùng histogram hoặc mẫu đủ lớn, không chỉ lấy trung bình |
| Throughput | Records/s, bytes/s hoặc batches/s | Nêu rõ đầu vào, đầu ra và khoảng đo |
| Encode/decode time | Thời gian CPU/wall clock theo chiều chuyển đổi | Đo cả hai chiều; theo dõi allocation và GC |
| Payload size | Byte đã encode; byte đã nén và byte thực sự truyền | Đừng đồng nhất số bản ghi với dung lượng |
| Network / I/O time | Đợi kết nối, gửi, nhận, flush, ack, commit | Ghi lại ranh giới đo và các bước bất đồng bộ |
| CPU, heap, allocation, GC | Chi phí tài nguyên và áp lực bộ nhớ | Chú ý peak heap khi có buffer và batch lớn |
| Queue depth, retry, backpressure | Triệu chứng đầu ra không theo kịp đầu vào | Đo cả số lỗi, số lần gửi lại và độ trễ hàng đợi |

Kết quả chỉ có ý nghĩa khi mỗi con số gắn với **workload, cấu hình và điểm đo** cụ thể.

## 3. Chi phí làm nóng: phân biệt cold run và warm run

### 3.1. Điều gì xảy ra trong lần chạy đầu?

Ở Java, thời gian ban đầu có thể đến từ:

1. Khởi động tiến trình JVM, nạp class và kiểm tra/khởi tạo các class được sử dụng.
2. JIT biên dịch và tối ưu các đoạn code đủ nóng; hiệu năng có thể thay đổi khi quá trình chạy tiếp diễn.
3. Khởi tạo serializer, nạp schema, reflection metadata, class mapper hoặc code được sinh.
4. Tạo thread pool, khởi tạo Stream pipeline, buffer, cache, state store và các cấu trúc dữ liệu.
5. Phân giải DNS, TLS handshake, tạo connection pool và thiết lập session với database hoặc broker.
6. Nạp dữ liệu vào page cache hoặc cache ứng dụng, khiến lần đọc tiếp theo khác lần đầu.

Không nên mặc định mọi chênh lệch lần đầu/lần sau đều do JIT. Trong hệ thống xử lý dữ liệu, cache, kết nối mạng, disk I/O, GC và lazy initialization cũng có thể là nguyên nhân.

### 3.2. Hai câu hỏi hiệu năng khác nhau

**Cold-path:** nếu một batch chạy theo lịch và tạo tiến trình mới mỗi lần, người dùng phải trả chi phí khởi động mỗi lần. Khi đó thời gian từ lúc khởi chạy đến kết quả cuối là số đo chính.

**Steady-state:** nếu streaming job sống hàng ngày và xử lý liên tục, thông lượng và latency sau warm-up quan trọng hơn. Tuy vậy, khi scale out, deploy hoặc khôi phục sau lỗi, cold-path có thể quay lại.

Một ví dụ minh họa: batch xử lý trong 200 ms nhưng cần 900 ms để khởi tạo tiến trình và tài nguyên. Với batch rất ngắn, tối ưu 20% thời gian xử lý chỉ tiết kiệm 40 ms; tái sử dụng kết nối hoặc tiến trình có thể đem lại tác động lớn hơn. Các số này là **giả định minh họa**, không phải đặc tính chung của Java.

### 3.3. Cách tổ chức phép đo warm-up

- Chạy **cold run** trong các tiến trình mới độc lập; ghi time-to-first-result và tổng thời gian. Cần nêu rõ có làm sạch OS page cache hoặc cache dịch vụ hay không.
- Với warm run, chạy cùng khối lượng đủ nhiều lần để quan sát latency/throughput ổn định; không chọn số vòng warm-up tùy ý rồi mặc định đã ổn định.
- Tách việc khởi tạo serializer/schema, mở kết nối và xử lý dữ liệu thành các span/metric riêng khi có thể.
- Nếu warm-up làm thay đổi state, sink hoặc dữ liệu tích lũy, hãy reset/khởi tạo lại state đúng cách trước phần đo. Không dùng kết quả warm-up làm dữ liệu kiểm thử chính.
- Đo nhiều fork/process độc lập khi kết luận về hiệu năng JVM; giữ cùng JDK, GC, heap, CPU limit và cấu hình worker.

Đối với benchmark **một phương thức Java**, dùng JMH với warm-up, measurement iterations, forks và cơ chế chống tối ưu sai. Đối với **latency toàn pipeline**, dùng workload chạy thực từ nguồn đến đích, ghi cả thời điểm bắt đầu lẫn thời điểm kết quả được xác nhận tại nơi ghi.

## 4. Chi phí tuần tự hóa: từ object sang bytes và ngược lại

Tuần tự hóa không chỉ là chọn JSON hay binary. Tổng chi phí bao gồm:

~~~text
Đọc object / ánh xạ schema
    → encode dữ liệu
    → cấp phát và sao chép buffer
    → (nén, checksum, mã hóa nếu dùng)
    → gửi / ghi bytes
    → giải nén
    → decode / cấp phát object mới
    → tiếp tục xử lý
~~~

Trong pipeline nhiều bước, dữ liệu có thể bị encode/decode **nhiều lần** khi đi qua file trung gian, message broker, network shuffle hoặc API. Cộng dồn chi phí ở mọi ranh giới đó thay vì chỉ đo một lần ở đầu.

### 4.1. Những yếu tố cần khảo sát

| Yếu tố | Ảnh hưởng có thể có | Cách đánh giá |
|---|---|---|
| Định dạng JSON | Dễ đọc và tích hợp; có thể tốn byte, parse chuỗi và allocation | Đo encode/decode và kích thước byte UTF-8 |
| Avro / Protobuf | Có schema, thường gọn hơn trên dữ liệu phù hợp | Đo hiệu quả trên schema và dữ liệu **thực tế** |
| Parquet / định dạng cột | Thuận lợi cho batch phân tích theo cột và nén | So sánh toàn bộ thời gian đọc/ghi, row group và thao tác cần thiết |
| Kiểu dữ liệu và schema | String dài, nested data, null, trường tùy chọn, đổi schema | Dùng dữ liệu phân bố gần production |
| Buffer và object allocation | Sao chép bytes, object tạm, GC, peak heap | Đo allocated bytes/op, GC time, heap peak |
| Nén | Giảm byte cần truyền/ghi nhưng tốn CPU hai chiều | Đo đồng thời CPU, size và end-to-end latency |
| Batch size | Giảm overhead per-record nhưng tăng bộ nhớ và thời gian chờ gom batch | So sánh nhiều kích cỡ và độ trễ đuôi |

**Không giả định binary luôn nhanh hơn JSON hoặc nén luôn tốt.** Kết quả phụ thuộc schema, thư viện codec, tỷ lệ nén, payload size, CPU, thiết bị và băng thông. Cũng không nên sử dụng `ObjectOutputStream` của Java như mặc định cho giao tiếp giữa các dịch vụ: định dạng phụ thuộc cơ chế serialization của Java và thường khó kiểm soát schema, tính tương thích cũng như tính an toàn của luồng dữ liệu từ bên ngoài.

### 4.2. Đo cả tính đúng đắn

Sau khi encode rồi decode, cần kiểm tra round-trip theo hợp đồng:

- Giá trị, thứ tự bản ghi nếu có cam kết, null, timezone, precision và scale của số thập phân.
- Khả năng đọc schema cũ/mới nếu hệ thống có yêu cầu schema evolution.
- Dữ liệu rỗng, bản ghi rất lớn, ký tự Unicode, dữ liệu hỏng hoặc thiếu byte.
- Không mất bản ghi khi chia batch/chunk; không tự ý đổi khóa join hay cách xác định record trùng.

Một codec giảm 30% thời gian nhưng làm tròn sai tiền hoặc đổi khóa dữ liệu là không đạt yêu cầu tối ưu hóa.

## 5. Chi phí truyền dữ liệu: nhiều hơn băng thông

Với một lượng dữ liệu đã encode, có thể ước lượng **giới hạn dưới đơn giản** của thời gian truyền:

\[
T_{\mathrm{payload}} \approx \frac{\mathrm{bytes\ sent}}{\mathrm{effective\ bandwidth}}.
\]

Khi có request/response, các yếu tố bổ sung gồm:

\[
T_{\mathrm{transfer}}
\approx T_{\mathrm{handshake}} + N_{\mathrm{roundtrip}}\cdot RTT
+ T_{\mathrm{payload}} + T_{\mathrm{queue}} + T_{\mathrm{retry}}.
\]

Đây là mô hình trực giác. Trên mạng thật, có pipelining, nhiều luồng song song, giao thức điều tiết, congestion, TCP/TLS overhead, giới hạn server và overlap giữa encode và network. Các số đo phải lấy từ kết quả thực tại ranh giới mong muốn: **gửi xong bytes, được server xác nhận, dữ liệu bền vững**, hoặc **consumer đã xử lý**, vì các mốc này không tương đương.

### 5.1. Ví dụ ước lượng nhanh

Giả sử một batch gồm **200.000 bản ghi**:

| Cách encode | Byte trung bình/bản ghi | Tổng payload | Thời gian truyền lý tưởng tại 80 MB/s |
|---|---:|---:|---:|
| Phương án A | 180 B | 36 MB | 450 ms |
| Phương án B | 80 B | 16 MB | 200 ms |

Giả định MB là 1.000.000 byte, băng thông **hữu dụng** là 80 MB/s, dữ liệu được gửi liên tục, bỏ qua RTT, queuing và các overhead khác. Tiết kiệm truyền tải lý tưởng là khoảng **250 ms/batch**.

Nhưng nếu phương án B tăng tổng thời gian encode/decode lên 300 ms và hai công đoạn này không chồng lấp với truyền tải, tổng latency sẽ **tăng** khoảng 50 ms. Nếu encode/decode và network được pipeline song song, phải đo lại end-to-end thay vì cộng các đại lượng độc lập.

Đây là lý do cần đo đủ **CPU + bytes + latency**, thay vì kết luận định dạng có payload nhỏ hơn luôn nhanh hơn.

### 5.2. Hệ quả với batch, streaming và phân tán

- **Batch:** gửi theo batch có thể giảm số lần gọi API và round trip nhưng tăng peak memory, thời gian tích lũy dữ liệu và chi phí retry khi batch lỗi.
- **Streaming:** gửi từng record giảm thời gian chờ gom nhóm nhưng tăng header, request overhead và áp lực lên broker/network. Batching nhỏ có giới hạn thời gian thường là một phương án cân bằng.
- **Distributed processing:** group by và join có thể kích hoạt shuffle giữa worker. Số byte **sau** lọc, kích thước trạng thái, key skew và số lần truyền qua mạng quan trọng không kém CPU xử lý.
- **Backpressure:** nếu sink tiếp nhận chậm, hàng đợi tăng có thể khiến latency tăng mạnh dù encode nhanh và băng thông chưa chạm giới hạn.

Trong một phép join, giảm lượng dữ liệu cần shuffle bằng lọc/chiếu cột sớm hoặc đưa dữ liệu tham chiếu nhỏ đến gần nơi xử lý có thể hiệu quả hơn chỉ đổi codec. Tuy nhiên, cần bảo đảm tính tương đương của phép biến đổi và cân nhắc dữ liệu tham chiếu có thực sự đủ nhỏ để broadcast hay không.

## 6. Thực hành Java 17: đo encode, decode và aggregate riêng biệt

Ví dụ sau dùng **codec nhị phân minh họa** dựa trên `DataOutputStream`/`DataInputStream`, không phụ thuộc thư viện ngoài. Nó đo thời gian encode object thành bytes, decode lại và gom nhóm bằng Java Collections. Phép thử **không truyền bytes qua mạng**, nên tuyệt đối không diễn giải thời gian này là network latency.

Ví dụ được đặt trong tệp `PerformanceCostsDemo.java` và chạy với Java 17:

~~~java
import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.DataInputStream;
import java.io.DataOutputStream;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.function.ToLongFunction;
import java.util.stream.IntStream;

public class PerformanceCostsDemo {
    record Event(String customer, long amountCents) {}

    record Trial(long encodeNs, long decodeNs, long aggregateNs,
                 int payloadBytes, long checksum) {}

    // Cho kết quả tính toán được sử dụng bên ngoài method đo.
    private static volatile long observedChecksum;

    static byte[] encode(List<Event> events) throws IOException {
        ByteArrayOutputStream buffer = new ByteArrayOutputStream();
        try (DataOutputStream output = new DataOutputStream(buffer)) {
            output.writeInt(events.size());
            for (Event event : events) {
                byte[] key = event.customer()
                        .getBytes(StandardCharsets.UTF_8);
                output.writeInt(key.length);
                output.write(key);
                output.writeLong(event.amountCents());
            }
        }
        return buffer.toByteArray();
    }

    static List<Event> decode(byte[] bytes) throws IOException {
        try (DataInputStream input = new DataInputStream(
                new ByteArrayInputStream(bytes))) {
            int count = input.readInt();
            if (count < 0 || count > 1_000_000) {
                throw new IOException("Invalid record count");
            }

            List<Event> result = new ArrayList<>(count);
            for (int i = 0; i < count; i++) {
                int len = input.readInt();
                if (len < 0 || len > 4096) {
                    throw new IOException("Invalid customer length");
                }
                byte[] keyBytes = input.readNBytes(len);
                if (keyBytes.length != len) {
                    throw new IOException("Truncated customer");
                }
                String customer = new String(
                        keyBytes, StandardCharsets.UTF_8);
                result.add(new Event(customer, input.readLong()));
            }
            if (input.read() != -1) {
                throw new IOException("Trailing bytes");
            }
            return result;
        }
    }

    static Trial measure(List<Event> events) throws IOException {
        long t0 = System.nanoTime();
        byte[] payload = encode(events);
        long t1 = System.nanoTime();

        List<Event> restored = decode(payload);
        long t2 = System.nanoTime();

        Map<String, Long> totals = new HashMap<>();
        for (Event event : restored) {
            totals.merge(event.customer(), event.amountCents(),
                    Long::sum);
        }
        long t3 = System.nanoTime();

        if (restored.size() != events.size()) {
            throw new AssertionError("Record count changed");
        }
        long checksum = totals.values().stream()
                .mapToLong(Long::longValue).sum();

        return new Trial(t1 - t0, t2 - t1, t3 - t2,
                payload.length, checksum);
    }

    static double medianMs(List<Trial> samples,
                           ToLongFunction<Trial> metric) {
        long[] sorted = samples.stream().mapToLong(metric)
                .sorted().toArray();
        return sorted[sorted.length / 2] / 1_000_000.0;
    }

    public static void main(String[] args) throws IOException {
        List<Event> fixture = IntStream.range(0, 20_000)
                .mapToObj(i -> new Event(
                        "customer-" + (i % 100), (i % 7) + 1L))
                .toList();

        // Các vòng này chỉ giúp quan sát chênh lệch warm/cold;
        // muốn benchmark Java nghiêm túc cần dùng JMH và nhiều fork.
        for (int i = 0; i < 20; i++) {
            observedChecksum = measure(fixture).checksum();
        }

        List<Trial> samples = new ArrayList<>();
        for (int i = 0; i < 30; i++) {
            Trial trial = measure(fixture);
            observedChecksum = trial.checksum();
            samples.add(trial);
        }

        System.out.printf(Locale.ROOT,
                "records=%d, payload=%d bytes, "
                + "encode median=%.3f ms, "
                + "decode median=%.3f ms, "
                + "aggregate median=%.3f ms, checksum=%d%n",
                fixture.size(), samples.get(0).payloadBytes(),
                medianMs(samples, Trial::encodeNs),
                medianMs(samples, Trial::decodeNs),
                medianMs(samples, Trial::aggregateNs),
                observedChecksum);
    }
}
~~~

### Cách hiểu và giới hạn ví dụ

1. `encodeNs` là wall-clock time để tạo byte array; gồm cấp phát/sao chép buffer và các chi phí phát sinh trong method.
2. `decodeNs` gồm đọc bytes, cấp phát danh sách, object và chuỗi.
3. `aggregateNs` đo vòng lặp dùng `HashMap.merge`; phần tính checksum diễn ra sau mốc `t3`.
4. `payloadBytes` là số byte của codec minh họa, **chưa** tính framing, nén, TLS, protocol header hay chi phí truyền mạng.
5. Các vòng warm-up và phép lấy median giúp quan sát, nhưng không thay thế một benchmark được kiểm soát bằng JMH. JVM, GC, JIT, OS scheduling và kích thước dữ liệu sẽ làm số đo dao động.

Trong một kiểm thử hiệu năng thực, bổ sung assert về giá trị tổng hợp và so sánh round-trip với dữ liệu kỳ vọng. Codec minh họa đã kiểm tra số bản ghi, độ dài trường và phần bytes thừa; ở production còn phải kiểm soát **tổng kích thước**, checksum/integrity, tương thích schema, giới hạn cấp phát và tính hợp lệ của UTF-8 theo hợp đồng.

### Đo truyền dữ liệu thật bằng cách nào?

Giữ logic encode/decode và workload tương đương, rồi gửi payload tới **sink được cô lập** qua protocol thật (HTTP, JDBC, broker hoặc object storage test). Đặt thời điểm đo tại những ranh giới được định nghĩa:

~~~text
client: encode_start
client: encode_done
client: send_start
client: response_ack_received
server: receive_complete
server: persist_or_commit_complete
consumer: processing_complete  (nếu có)
~~~

Nếu sử dụng callback/`CompletableFuture`, đo tới lúc future hoàn thành tương ứng với **loại xác nhận đang cần**, không chỉ tới lúc gọi hàm gửi. Đồng hồ `System.nanoTime()` thích hợp tính khoảng thời gian **trong cùng tiến trình**; không trực tiếp trừ timestamp `nanoTime` giữa hai máy. Muốn ghép trace qua nhiều node, dùng tracing/span với clock đồng bộ và diễn giải cẩn thận sai lệch thời gian.

Đo cả kích thước wire thực (request/response hoặc số byte đã gửi/nhận), số round trip, số retry và độ dài queue. Dùng throughput hiệu dụng tại application level vì băng thông danh nghĩa của card mạng không phản ánh mọi overhead.

## 7. Thiết kế thí nghiệm có thể so sánh công bằng

### Bước 1: Đặt câu hỏi và tiêu chí

Ví dụ: *“Đổi format từ JSON sang binary có giảm p95 end-to-end latency cho batch 100.000 records, trong khi checksum, schema và kết quả tổng hợp giữ nguyên không?”*

Xác định trước workload, SLA/SLO, ngưỡng CPU/heap, độ đúng dữ liệu và tiêu chí ra quyết định. Không chọn metric sau khi đã nhìn thấy kết quả.

### Bước 2: Ghi rõ điều kiện thử nghiệm

Ghi JDK/GC/heap, số core và giới hạn container, schema, phiên bản codec, phân bố độ dài field, payload size, batch size, concurrency, số partition, tốc độ đầu vào, kết nối, compression, cấu hình sink và network environment. Lặp lại với **cùng dữ liệu logic và cùng mức tải**; nếu fixture dùng dữ liệu ngẫu nhiên, hãy cố định seed.

### Bước 3: Tách cold/warm và lấy baseline

Đo đường cold bằng nhiều lần khởi chạy mới. Với đường warm, để hệ thống đạt trạng thái ổn định rồi lấy phân bố metric trong cùng khoảng tải. Tránh để test khác chia sẻ CPU/network/sink làm méo kết quả.

### Bước 4: Chỉ thay đổi một nhóm biến mỗi lần

| Phép thử | Biến thay đổi | Metric cần đọc | Cảnh báo diễn giải |
|---|---|---|---|
| Cold vs warm | Mới khởi tạo / đã ổn định | Time-to-first-result, throughput | Cache và connection pool có thể ảnh hưởng |
| JSON vs binary | Codec / schema tương đương | CPU, allocated bytes, size, p95 | So sánh tính đúng đắn và evolution |
| Nén bật/tắt | Codec nén và mức nén | Bytes, CPU hai phía, latency | CPU có thể vượt lợi ích tiết kiệm mạng |
| Batch 1/100/1000 records | Kích cỡ batch, giới hạn đợi | Req/s, p95/p99, heap peak | Batching lớn tăng latency đợi |
| Local vs remote | Vị trí nguồn/đích | RTT, network bytes, queue | Máy đích và cấu hình phải tương đương |
| Một vs nhiều worker | Parallelism/partition | Throughput, skew, shuffle bytes | Tranh chấp tài nguyên có thể làm chậm |
| Dataset nhỏ/lớn | Số records, độ dài field | Per-record cost, GC, heap | CPU cache/GC có thể gây phi tuyến |
| Có lỗi/retry | Tỷ lệ lỗi và chính sách retry | Attempt, bytes thực gửi, p99 | Retry thêm tải và có thể ghi lặp |

### Bước 5: Đối chiếu với số liệu end-to-end

Khi tối ưu một stage, đừng dừng ở benchmark stage đó. Chạy lại toàn luồng với workload và correctness checks không đổi; so sánh throughput, tail latency, CPU, memory, kích thước dữ liệu và số retry. Tối ưu một stage có thể chuyển bottleneck sang nơi khác.

## 8. Nhận diện bottleneck từ kết quả đo

| Triệu chứng | Giả thuyết cần kiểm tra | Hướng thử nghiệm |
|---|---|---|
| First result chậm, chạy dài ổn định | Khởi tạo class/JIT, connection hoặc cache | Tách startup spans, thử tái sử dụng tiến trình/kết nối |
| CPU cao khi encode/decode, network rảnh | Codec, reflection, cấp phát object | So sánh codec, profiler allocation, giảm chuyển đổi lặp |
| Payload lớn, CPU còn dư, network gần giới hạn | Truyền bytes tốn thời gian | Giảm field không dùng, batch, nén, thay representation |
| Tail latency tăng cùng queue depth | Sink chậm hoặc backpressure | Đo sức chứa sink, điều tiết nguồn, thử batch/concurrency phù hợp |
| Chỉ vài partition chậm | Skew ở key, join/grouping hoặc phân phối dữ liệu | Đo phân bố records/bytes/key, thiết kế lại partitioning |
| GC time cao, heap peak tăng | Buffer lớn và object tạm | Profile allocations, thay đổi batch size, buffer lifecycle |
| Throughput tăng nhưng p99 xấu | Batching/queueing hoặc contention | Kiểm tra SLA tail latency, giới hạn queue, concurrency |

Ví dụ: Nếu JSON chỉ chiếm 8% thời gian xử lý và network chiếm phần lớn latency, việc làm encoder nhanh gấp đôi có thể không tạo cải thiện end-to-end lớn. Đây là cách áp dụng tư duy **Amdahl's law**: phần việc không được tối ưu vẫn giới hạn mức cải thiện tổng thể. Với pipeline chồng lấp hoặc nhiều tài nguyên, dùng số liệu tải thực để kiểm chứng thay cho áp dụng công thức máy móc.

## 9. Các sai lầm khi đo hiệu năng

**Đo một lần rồi kết luận.** Kết quả duy nhất chịu ảnh hưởng bởi JIT, GC, scheduling và cache. Cần nhiều mẫu, độ phân tán và fork thích hợp.

**Không tách cold với warm.** Dùng kết quả warm để cam kết SLA cho job khởi chạy theo lịch có thể bỏ qua phần lớn latency thực; ngược lại, lấy cold result áp cho streaming chạy lâu dễ đánh giá sai.

**Đo payload trong bộ nhớ rồi gọi đó là thời gian truyền mạng.** `byte[].clone()` hoặc `ByteArrayOutputStream` chỉ đo thao tác copy/encode trong process. Truyền thật cần sink thật trong môi trường cô lập cùng protocol và ranh giới xác nhận rõ ràng.

**Đọc clock trước khi gọi async method rồi dừng lúc method trả về.** Đây thường chỉ là thời gian submit. Cần đo lúc callback, future hoặc acknowledgement hoàn tất theo điều kiện mong muốn.

**Thử trên dữ liệu quá “đẹp”.** Chuỗi ngắn, một khóa duy nhất và dữ liệu dễ nén có thể làm sai dự báo khi đưa vào production. Cần histogram kích thước records, phân bố keys, độ sâu schema và tỷ lệ null thực tế.

**Tối ưu bytes nhưng bỏ qua CPU hoặc GC.** Nén mạnh có thể giảm network nhưng tăng chi phí encode/decode, peak memory hoặc p99. Đánh giá theo mục tiêu hệ thống.

**Chạy benchmark với output không được sử dụng.** JIT có thể bỏ phần tính toán vô dụng. Dùng JMH/`Blackhole` cho microbenchmark và kiểm tra kết quả nghiệp vụ ở toàn luồng.

**Thay đổi nhiều yếu tố cùng lúc.** Đổi codec, tăng worker và đổi batch size khiến không biết yếu tố nào tạo cải thiện. Giữ baseline, chạy thí nghiệm có kiểm soát và lưu cấu hình.

## 10. Bài tập vận dụng

Một pipeline đọc 500.000 sự kiện, chuẩn hóa mã khách hàng, lọc sự kiện không hợp lệ, gom nhóm bằng Java Streams và gửi bản tổng hợp đến một dịch vụ khác.

1. Thiết kế ba nhóm phép đo: **cold start**, **encode/decode**, **truyền đến khi nhận ack**. Nêu ranh giới bắt đầu/kết thúc của từng phép đo.
2. Chuẩn bị hai fixture có số records bằng nhau nhưng phân bố độ dài chuỗi và số keys khác nhau. Giải thích vì sao throughput và payload size có thể khác.
3. So sánh JSON và một codec binary trên cùng schema; ghi thời gian encode/decode, payload bytes, p95 end-to-end, CPU và GC.
4. Thử ba cỡ batch và hai mức concurrency; vẽ đồ thị throughput và p95/p99 latency để tìm điểm đánh đổi.
5. Thêm trường hợp sink phản hồi chậm hoặc trả lỗi; kiểm tra retry, queue depth và tính đúng của kết quả sau retry.
6. Viết kết luận bằng số liệu: bottleneck hiện tại, thay đổi được đề xuất, lợi ích đo được và giới hạn của thí nghiệm.

## 11. Checklist trước khi chốt kết luận

- [ ] Định nghĩa rõ cold-start, warm-up, steady-state và thời gian end-to-end.
- [ ] Có số đo encode, decode, bytes thực truyền và thời gian xác nhận từ sink.
- [ ] Có latency p50/p95/p99, throughput và các metric CPU/heap/GC/queue liên quan.
- [ ] Fixture phản ánh kích thước bản ghi, schema, phân bố key và tải thực tế.
- [ ] Đã chạy nhiều mẫu, giữ điều kiện thử nghiệm ổn định và phân biệt các fork/process.
- [ ] Cơ chế timestamp đúng cho synchronous, asynchronous và multi-node.
- [ ] Không đánh đổi tính đúng của chuẩn hóa, lọc, tổng hợp, join và xuất dữ liệu.
- [ ] Quyết định tối ưu dựa trên cải thiện **end-to-end** và SLO, không chỉ tốc độ của một hàm.

Đánh giá chi phí làm nóng, tuần tự hóa và truyền dữ liệu giúp giải thích vì sao một phép biến đổi Java có vẻ rất nhanh nhưng pipeline hoàn chỉnh vẫn chậm. Đo theo từng ranh giới, phân biệt cold/warm, ghi nhận byte và tài nguyên thực dùng, sau đó kiểm chứng toàn luồng sẽ giúp lựa chọn đúng giữa cải thiện codec, giảm dữ liệu trung gian, điều chỉnh batch, quản lý kết nối hoặc thay đổi chiến lược phân tán.
