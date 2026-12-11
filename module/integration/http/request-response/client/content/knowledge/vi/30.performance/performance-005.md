# Đo chi phí tuần tự hóa, giải tuần tự, nén và sao chép bộ nhớ

Trong module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**, hiệu năng của HTTP client không chỉ phụ thuộc thời gian TCP/TLS, số connection trong pool hay số HTTP requests đồng thời. Với một ứng dụng gọi nhiều dịch vụ bên ngoài, CPU và bộ nhớ còn bị tiêu thụ ở các bước: **biến Java object thành JSON**, **giải mã JSON thành object**, **nén/giải nén dữ liệu**, **chuyển đổi byte[]/String/ByteBuffer**, và **sao chép payload giữa các buffers**. Một response mạng nhỏ nhưng có cấu trúc phức tạp có thể tốn nhiều CPU để parse; ngược lại, một response rất lớn có thể tiết kiệm băng thông nhờ gzip nhưng tăng CPU và allocations.

Bài thuộc chương **Hiệu năng**, chủ đề **Đo chi phí tuần tự hóa, giải tuần tự, nén và sao chép bộ nhớ**. Ta sẽ đo riêng từng thành phần bằng Java Microbenchmark Harness (JMH), phân biệt **wire size** và **decoded size**, so sánh buffering với streaming trong JDK HttpClient, Spring RestClient và WebClient, và xây quy trình đo end-to-end có thể tái lập trong môi trường kiểm soát.

Các ví dụ dùng **Java 17+**, Jackson, `java.util.zip`, JMH và các API HTTP client của JDK 11+/Spring Framework 6.1+ khi được nhắc tới. Không có một “con số chuẩn” về throughput/latency cho mọi hệ thống: mọi giá trị số trong bài, trừ phép đổi đơn vị và công thức, chỉ là **minh họa**, không phải kết quả benchmark đã chạy.

> **Nguyên tắc quan trọng:** Không chọn nén, streaming hoặc “zero-copy” chỉ từ suy đoán. Hãy xác định rõ **đo gì, trên payload nào, ở ranh giới nào, trong bao lâu**, rồi báo cáo đồng thời **latency/throughput, bytes, allocations, GC và CPU**. Microbenchmark đo hoạt động cục bộ; HTTP load test mới phản ánh tổng chi phí trên đường đi thật.

## 1. Mục tiêu học tập

Kết thúc bài, bạn có thể:

1. Vẽ đường đi của payload qua Java objects, UTF-8 JSON, compression, HTTP body và buffers.
2. Phân biệt serialization, deserialization, compression, decompression, character decoding và memory copy.
3. Đo từng operation bằng JMH thay vì dùng vòng lặp đo `System.nanoTime()` thiếu warmup.
4. Chuẩn bị payload fixtures có size, entropy và cấu trúc gần dữ liệu production.
5. Đọc kết quả `ns/op`, `us/op`, `ops/s`, `B/op`, `gc.alloc.rate.norm` đúng đơn vị.
6. Đánh giá lợi ích nén theo wire bytes tiết kiệm so với CPU và allocations tăng thêm.
7. Phân biệt buffered `byte[]`/`String` với `InputStream`/streaming data buffers.
8. Nhận ra copy phát sinh ở `toByteArray()`, `Arrays.copyOf()` và các bước transform.
9. Hiểu vì sao `ByteBuffer.wrap` không copy payload nhưng cũng không đảm bảo toàn pipeline zero-copy.
10. Tránh gzip bomb và memory exhaustion bằng giới hạn compressed/decompressed bytes.
11. Instrument JDK HttpClient theo các mốc encode, network, decompress và decode.
12. Diễn giải đặc điểm Spring RestClient/WebClient codec và connector.
13. Kết hợp JMH với JFR, async-profiler, GC và HTTP loopback tests.
14. Thiết kế thử nghiệm A/B có baseline, kiểm soát concurrency, warmup và percentile latency.
15. Ra quyết định tối ưu theo SLO, tài nguyên và chi phí vận hành thay vì chỉ nhìn một con số.

## 2. Payload đi qua những bước nào?

Một HTTP request JSON có thể đi qua:

~~~mermaid
flowchart LR
    A["Java DTO/records"] --> B["JSON serialization"]
    B --> C["UTF-8 byte array / DataBuffer"]
    C --> D["Optional gzip/deflate"]
    D --> E["HTTP client buffers"]
    E --> F["TLS + connection + network"]
    F --> G["Remote server"]
~~~

Một response đi theo chiều ngược:

~~~mermaid
flowchart RL
    A["Partner response objects"] --> B["JSON UTF-8 bytes"]
    B --> C["Optional gzip"]
    C --> D["HTTP wire"]
    D --> E["Client body buffers"]
    E --> F["Decompress (if encoded)"]
    F --> G["JSON deserialize"]
    G --> H["Application DTO + collections"]
~~~

Các mốc có thể bị gộp hoặc thay đổi tùy client engine:

- Một serializer có thể **ghi thẳng** vào output stream thay vì tạo `String` rồi encode UTF-8.
- Một HTTP engine có thể buffer, copy, aggregate hoặc slice chunks theo nội bộ.
- Connector có thể hỗ trợ transparent decompression theo cấu hình; không giả định mọi engine đều giống nhau.
- TLS record processing, HTTP/1.1 framing và HTTP/2 multiplexing có overhead riêng.
- Reactive pipeline có thể stream từng item nhưng vẫn buffer theo codec/prefetch.
- GC diễn ra bất đồng bộ, nên thời gian quan sát một request không nhất thiết bao hết chi phí cấp phát do request đó gây ra.

### 2.1. Tách đúng đơn vị công việc

Phải nói rõ bạn đang đo:

| Operation | Input | Output | Cost chủ yếu |
| --- | --- | --- | --- |
| JSON serialization | Java objects | UTF-8 JSON bytes | CPU, new buffers |
| UTF-8 encode | Java String | byte[] | CPU, allocation |
| UTF-8 decode | byte[] | Java String | CPU, allocation |
| JSON deserialization | JSON bytes | Java objects | CPU, allocations, reflection/cache |
| gzip compression | Uncompressed bytes | Compressed bytes | CPU, temporary buffers, output |
| gzip decompression | Compressed bytes | Uncompressed bytes | CPU, output buffer hoặc streaming |
| Array copy | Source byte[] | New byte[] | Memory bandwidth, allocation |
| Heap ByteBuffer wrap | byte[] | ByteBuffer view | Small wrapper, không copy payload |
| Buffer-to-string-to-DTO | byte[] | String + DTO | Một bước chuyển đổi trung gian |
| Full HTTP exchange | Request → response | DTO/result | Các bước trên + transport/queue/pool |

Nếu benchmark riêng JSON decode từ `byte[]`, đừng gọi kết quả đó là “full response latency”. Nếu benchmark gzip mà không bao gồm deserialization, đừng kết luận tổng HTTP latency chắc chắn tăng hoặc giảm bằng chính thời gian gzip.

## 3. Định nghĩa latency, throughput và allocations

### 3.1. Latency theo một logical operation

Có thể mô hình hóa:

\[
T_{\mathrm{total}}
\approx T_{\mathrm{queue}} + T_{\mathrm{serialize}} +
T_{\mathrm{requestCompress}} + T_{\mathrm{clientIO}} +
T_{\mathrm{upstream}} + T_{\mathrm{responseDecompress}} +
T_{\mathrm{deserialize}} + T_{\mathrm{application}}
\]

Đây là sơ đồ gần đúng, **không phải luôn là tổng độc lập**:

- Network và CPU có thể overlap khi stream.
- Compression và serialization có thể pipeline mà không tạo full intermediate buffer.
- Client I/O có thể bao gồm pool acquire, connect, TLS, response wait và body download.
- Với response đã được transparent decompression, không thể tách cost chỉ bằng một timestamp ở application boundary.
- Concurrent requests có thể cạnh tranh CPU, heap, connection pool và event loops.

### 3.2. Throughput và giới hạn tài nguyên

Throughput có thể biểu diễn:

- Operations/second.
- Records/second.
- Raw JSON MiB/second.
- Compressed payload MiB/second.
- Network wire MiB/second.

Không so sánh hai benchmark chỉ bằng “MB/s” nếu mẫu số dùng kích thước khác nhau. Ví dụ gzip throughput thường báo **input uncompressed bytes/sec**; network throughput thường báo bytes truyền trên wire.

### 3.3. Percentile và tail latency

Một hệ thống production cần quan sát ít nhất **p50, p95, p99** cho end-to-end HTTP operation cùng với throughput và error rate. Average time từ JMH hữu ích để so sánh operation nhỏ, nhưng không thay thế tail latency của một dịch vụ chịu tải hỗn hợp.

Cần giữ tách biệt:

- **Per-attempt latency:** mỗi HTTP call.
- **Logical operation latency:** bao gồm retries/backoff.
- **Service latency:** có thêm business processing.
- **Client queue/pool acquire latency:** đặc biệt quan trọng dưới tải.
- **GC pauses:** có thể làm p99 tệ dù benchmark trung bình đẹp.

## 4. Byte, KiB, MB và UTF-8

Các đơn vị phải nhất quán:

- `1 KiB = 1024 bytes`.
- `1 MiB = 1024 × 1024 bytes`.
- `1 MB = 1,000,000 bytes`.
- `1 Gbit/s` trên đường truyền lý tưởng xấp xỉ `125 MB/s` trước overhead.

Một chuỗi Java không có kích thước cố định `2 × số ký tự` ở mọi JVM. HotSpot hỗ trợ compact strings cho một số chuỗi Latin-1, còn UTF-8 dùng số bytes thay đổi theo ký tự. Object headers, array headers, alignment, references và GC implementation làm heap cost phức tạp hơn byte count.

Không suy kích thước JSON từ `String.length()`:

~~~java
import java.nio.charset.StandardCharsets;

String payload = "{\"message\":\"Xin chào Việt Nam\"}";

int utf16CodeUnits = payload.length();
int utf8Bytes = payload.getBytes(StandardCharsets.UTF_8).length;

System.out.println("String.length = " + utf16CodeUnits);
System.out.println("UTF-8 bytes    = " + utf8Bytes);
~~~

`String.length()` đếm UTF-16 code units, không phải Unicode code points hay network bytes. HTTP body JSON UTF-8 nên đo `byte[].length` thực tế.

## 5. Những giả thuyết cần kiểm tra trước tối ưu

Một nhóm kỹ thuật nên viết thành giả thuyết **có thể bác bỏ bằng phép đo**:

| Giả thuyết | Phép đo phản biện |
| --- | --- |
| JSON serialization đang chiếm phần lớn request time | JMH serialize + JFR CPU profile + application timing |
| Tạo `String` trung gian gây thêm allocation | So sánh `writeValueAsBytes` với `writeValueAsString` + UTF-8 encode |
| gzip có lợi trên WAN | Bytes saved + compress/decompress CPU + HTTP load test |
| gzip không có lợi với payload nhỏ | So sánh size 1 KiB, 8 KiB, 64 KiB ở băng thông khác nhau |
| Bước `toByteArray()` tạo copy lớn | JMH allocation/op + heap/JFR allocations |
| Streaming giảm peak heap | Peak memory và live set dưới tải so với buffering |
| Streaming luôn giảm latency | Đo TTFB/first item và total completion, không giả định |
| Tăng connection pool giúp giảm deserialization CPU | Đo pool pending riêng, không trộn với codec CPU |
| gzip level cao luôn nhanh hơn | Đo ratio, CPU, throughput ở levels khác nhau |
| `ByteBuffer` luôn zero-copy | Kiểm tra pipeline thực và allocation/copy ở các boundaries |

Mỗi giả thuyết cần baseline, một biến thay đổi mỗi lượt, kết quả có đơn vị và giới hạn áp dụng.

## 6. Thiết kế workload đại diện

Benchmark dữ liệu quá dễ nén hoặc quá đơn giản dẫn tới quyết định sai.

### 6.1. Ba kích thước payload

Một ma trận tối thiểu:

- **Nhỏ:** khoảng 1–8 KiB JSON.
- **Trung bình:** khoảng 64–256 KiB JSON.
- **Lớn:** từ 1–10 MiB hoặc tương đương nhu cầu thực.

Không dùng số records làm đại diện duy nhất cho bytes; một record 100 bytes và một record chứa 10 KiB text có cost khác nhau.

### 6.2. Hai mức entropy

- **Repeated/low entropy:** nhiều field hoặc nội dung lặp, gzip ratio rất tốt.
- **Varied/high entropy:** text/IDs/nội dung thay đổi, khó nén hơn.

Dữ liệu random base64 cũng là fixture có tính chất riêng: nó có thể làm payload lớn và khó nén hơn text ứng dụng thông thường. Tốt nhất dùng dữ liệu thật đã **ẩn danh hóa**, phân phối field lengths và Unicode gần production.

### 6.3. Độ sâu và cấu trúc DTO

Thử thêm:

- Flat records, nhiều field primitive.
- Nested objects và arrays.
- Optional/null fields.
- Enum và timestamps.
- Unicode tiếng Việt/CJK.
- Số lượng records rất lớn.
- Unknown fields và schema evolution khi thực tế có.

Jackson serializer và deserializer có chi phí khác nhau với object graph phức tạp. Không rút kết luận từ `Map<String,String>` 3 keys để áp dụng cho JSON 100 tầng.

### 6.4. Warm vs cold behavior

Đo hai loại riêng:

- **Steady state:** ObjectMapper đã khởi tạo, JIT warm, connection reused.
- **Cold start/first call:** JVM startup, class loading, Jackson introspection/cache, DNS/TCP/TLS và TLS handshake.

Đừng gộp first-call startup vào benchmark codec steady state. Nếu mục tiêu là serverless cold start, thiết kế bài đo cold start riêng.

## 7. Vì sao không tự viết microbenchmark bằng vòng for?

Ví dụ dễ sai:

~~~java
long start = System.nanoTime();

for (int i = 0; i < 1_000_000; i++) {
    mapper.writeValueAsBytes(order);
}

System.out.println(System.nanoTime() - start);
~~~

Những lỗi có thể gặp:

- Không có JIT warmup.
- Garbage collector chạy ở thời điểm khó lặp lại.
- Dữ liệu quá cố định, JVM tối ưu khác production.
- Không tiêu thụ kết quả, có thể dẫn tới dead-code elimination trong những benchmark khác.
- Cache và compilation state thay đổi dần theo iteration.
- Không tách fork/measurement iterations.
- Một phép đo đơn lẻ không có ước lượng độ biến thiên.
- Không ghi payload bytes hoặc allocations.
- Trong cùng benchmark, thay đổi nhiều variables mà không tách test.

`System.nanoTime()` vẫn hữu ích để instrument **một stage trong HTTP operation**, nhưng không đủ thay cho JMH khi cần so sánh micro-level performance đáng tin.

## 8. JMH: thiết lập benchmark có thể tái lập

JMH là Java Microbenchmark Harness. Một benchmark đúng cần cấu hình:

- `@State` cho fixtures.
- `@Param` cho kích thước/entropy.
- `@Setup(Level.Trial)` tạo input **ngoài measurement**.
- `@Warmup` trước đo.
- `@Measurement` sau warmup.
- `@Fork` để giảm tác động state từ một JVM run.
- `@BenchmarkMode` và `@OutputTimeUnit` rõ ràng.
- Return value/`Blackhole` để JVM không bỏ qua computation.
- GC/allocation profiler khi phân tích heap.

### 8.1. Dependencies

Có thể dùng JMH Maven plugin hoặc Gradle JMH plugin. Các coordinates cần thiết:

~~~text
org.openjdk.jmh:jmh-core
org.openjdk.jmh:jmh-generator-annprocess
com.fasterxml.jackson.core:jackson-databind
~~~

Plugin/annotation processor phải được cấu hình đúng để JMH sinh benchmark metadata. Dùng dependency management tương thích với Java/Jackson version của dự án; ví dụ dưới đây không yêu cầu chạy Gradle/Maven trong quá trình viết bài.

Khi đã đóng gói benchmark jar theo cấu hình build của bạn, lệnh điển hình là:

~~~shell
java -jar target/benchmarks.jar OrdersCodecBenchmark -f 2 -wi 3 -i 5 -prof gc
~~~

`-prof gc` bổ sung allocation/GC stats trên JVM hỗ trợ. Tên jar và command phụ thuộc build plugin, không mặc nhiên có file `target/benchmarks.jar` nếu chưa cấu hình plugin.

## 9. DTO fixture và benchmark đầy đủ

Ví dụ sau tách **serialize JSON, deserialize JSON, UTF-8 decode, gzip, gunzip và copy**. Gzip input luôn là JSON bytes tạo trước benchmark; vì vậy phép đo gzip **không tính JSON serialization**. Tương tự, decode JSON bytes không tính network/download.

~~~java
package example.bench;

import com.fasterxml.jackson.databind.JavaType;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.openjdk.jmh.annotations.Benchmark;
import org.openjdk.jmh.annotations.BenchmarkMode;
import org.openjdk.jmh.annotations.Fork;
import org.openjdk.jmh.annotations.Level;
import org.openjdk.jmh.annotations.Measurement;
import org.openjdk.jmh.annotations.Mode;
import org.openjdk.jmh.annotations.OutputTimeUnit;
import org.openjdk.jmh.annotations.Param;
import org.openjdk.jmh.annotations.Scope;
import org.openjdk.jmh.annotations.Setup;
import org.openjdk.jmh.annotations.State;
import org.openjdk.jmh.annotations.Warmup;

import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Base64;
import java.util.List;
import java.util.Random;
import java.util.concurrent.TimeUnit;
import java.util.zip.GZIPInputStream;
import java.util.zip.GZIPOutputStream;

@State(Scope.Thread)
@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.MICROSECONDS)
@Warmup(iterations = 3, time = 1, timeUnit = TimeUnit.SECONDS)
@Measurement(iterations = 5, time = 1, timeUnit = TimeUnit.SECONDS)
@Fork(2)
public class OrdersCodecBenchmark {

    public record OrderRow(
            long id,
            String sku,
            int quantity,
            long amountMinor,
            String note) {}

    @Param({"100", "1000", "10000"})
    public int rowsCount;

    @Param({"REPEATED", "VARIED"})
    public String contentShape;

    private ObjectMapper mapper;
    private JavaType rowsType;
    private List<OrderRow> rows;
    private byte[] jsonBytes;
    private String jsonString;
    private byte[] gzipBytes;

    @Setup(Level.Trial)
    public void setup() throws IOException {
        mapper = new ObjectMapper();
        rowsType = mapper.getTypeFactory()
                .constructCollectionType(List.class, OrderRow.class);

        Random random = new Random(20261211L);
        rows = new ArrayList<>(rowsCount);

        for (int i = 0; i < rowsCount; i++) {
            String note;
            if ("REPEATED".equals(contentShape)) {
                note = "standard-order-note-".repeat(6);
            } else {
                byte[] randomBytes = new byte[60];
                random.nextBytes(randomBytes);
                note = Base64.getEncoder()
                        .encodeToString(randomBytes);
            }

            rows.add(new OrderRow(
                    i + 1L,
                    "SKU-" + (i % 17),
                    1 + (i % 5),
                    1000L + (i % 31),
                    note));
        }

        jsonBytes = mapper.writeValueAsBytes(rows);
        jsonString = new String(
                jsonBytes, StandardCharsets.UTF_8);
        gzipBytes = gzip(jsonBytes);
    }

    private static byte[] gzip(byte[] input)
            throws IOException {
        ByteArrayOutputStream out =
                new ByteArrayOutputStream(input.length);

        try (GZIPOutputStream gz = new GZIPOutputStream(out)) {
            gz.write(input);
        }
        return out.toByteArray();
    }

    private static byte[] gunzip(byte[] input)
            throws IOException {
        try (GZIPInputStream gz = new GZIPInputStream(
                new ByteArrayInputStream(input))) {
            // Chỉ dùng readAllBytes với fixture có size cố định.
            return gz.readAllBytes();
        }
    }

    @Benchmark
    public byte[] serializeJson() throws IOException {
        return mapper.writeValueAsBytes(rows);
    }

    @Benchmark
    public List<OrderRow> deserializeJsonBytes()
            throws IOException {
        return mapper.readValue(jsonBytes, rowsType);
    }

    @Benchmark
    public List<OrderRow> deserializeJsonString()
            throws IOException {
        return mapper.readValue(jsonString, rowsType);
    }

    @Benchmark
    public String decodeUtf8Bytes() {
        return new String(jsonBytes, StandardCharsets.UTF_8);
    }

    @Benchmark
    public byte[] compressGzip() throws IOException {
        return gzip(jsonBytes);
    }

    @Benchmark
    public byte[] decompressGzip() throws IOException {
        return gunzip(gzipBytes);
    }

    @Benchmark
    public byte[] arrayCopy() {
        return Arrays.copyOf(jsonBytes, jsonBytes.length);
    }

    @Benchmark
    public ByteBuffer readonlyByteBufferView() {
        // Không copy payload, nhưng vẫn tạo wrapper/view object.
        return ByteBuffer.wrap(jsonBytes).asReadOnlyBuffer();
    }

    @Benchmark
    public byte[] bufferThenCopy() throws IOException {
        ByteArrayOutputStream out =
                new ByteArrayOutputStream(jsonBytes.length);
        out.write(jsonBytes);
        return out.toByteArray();
    }
}
~~~

### 9.1. Đọc đúng dữ liệu benchmark

- `serializeJson`: đo Jackson serialize Java list → byte[].
- `deserializeJsonBytes`: đo Jackson parse bytes → Java list.
- `deserializeJsonString`: đo Jackson parse **String đã tồn tại** → Java list.
- `decodeUtf8Bytes`: đo bytes → String, **không parse JSON**.
- `compressGzip`: nén JSON bytes → gzip bytes, **không serialize**.
- `decompressGzip`: gzip → raw bytes, **không deserialize**.
- `arrayCopy`: một bước copy payload mới.
- `readonlyByteBufferView`: tạo ByteBuffer view, **không copy payload**, nhưng vẫn có wrapper allocation.
- `bufferThenCopy`: ghi vào ByteArrayOutputStream rồi trả `toByteArray()`, tạo thêm bản sao.

JMH tiêu thụ giá trị trả về. Nếu chỉ gọi hàm mà không trả kết quả hoặc Blackhole, có nguy cơ đo một phép tính bị JVM tối ưu bỏ.

### 9.2. Điều benchmark này **không đo**

- TCP/TLS/connect time.
- HTTP client connection pool.
- Jackson trong Spring codecs/converters với full framework setup.
- Transparent compression/decompression do connector thực hiện.
- Streaming JSON parse từng record.
- Actual bytes do TLS/HTTP framing sinh trên wire.
- Real production concurrency, database writes hay backend response time.
- Memory peak từ hàng nghìn concurrent HTTP responses.

Những phần đó cần các phép đo ở tầng khác, không suy ngược từ JMH.

### 9.3. Benchmark serialization bằng String có thêm bước

Trong JMH trên, `deserializeJsonString` parse String đã tạo trong fixture, nên **không tính chi phí tạo String**. Nếu application thực sự tạo `String` rồi parse, phải đo cả pipeline đó:

~~~java
@Benchmark
public List<OrderRow> bytesViaStringThenParse()
        throws IOException {
    String intermediate = new String(
            jsonBytes, StandardCharsets.UTF_8);
    return mapper.readValue(intermediate, rowsType);
}
~~~

Nếu thêm method này vào `OrdersCodecBenchmark`, so sánh `bytesViaStringThenParse` với `deserializeJsonBytes` để đo tác động của bước trung gian. Không cộng hai con số độc lập rồi coi chắc chắn là latency thật vì cache, CPU pipelines và memory pressure có thể tương tác.

## 10. Chạy benchmark đúng điều kiện

Một quy trình kiểm soát:

1. Ghi lại CPU model, core count, RAM, OS, JDK vendor/version và GC.
2. Chạy trên máy ít background load, cố định CPU governor/container limits nếu có.
3. Dùng cùng JDK, heap flags, JMH forks/iterations cho A/B.
4. Warmup đủ để JIT ổn định.
5. Chạy nhiều forks và báo variance/confidence, không chọn lần chạy nhanh nhất.
6. Ghi input sizes **thực tế** và nén ratio cho từng param.
7. Bật `-prof gc` để xem allocations/GC, không chỉ score us/op.
8. Chạy thứ tự A/B cân bằng hoặc lặp lại để tránh bias nhiệt độ/CPU throttling.
9. Không chạy JMH trong JUnit `@Test` thông thường.
10. Nếu kết quả thay đổi bất thường, profile và tái đo trước khi tối ưu.

### 10.1. Hiểu score và unit

Giả sử một phép đo minh họa báo:

~~~text
Benchmark                         (rowsCount)  Mode  Score   Units
serializeJson                           1000  avgt   95.0   us/op
deserializeJsonBytes                    1000  avgt  142.0   us/op
compressGzip                            1000  avgt  350.0   us/op
decompressGzip                          1000  avgt   90.0   us/op
arrayCopy                               1000  avgt    6.0   us/op
~~~

**Đây là số giả định để luyện cách đọc, không phải benchmark đã chạy.** `avgt` là average time/operation. Không cộng vô điều kiện vì các phép đo có thể dùng different input shapes và runtime scheduling; khi cần tổng pipeline hãy đo toàn pipeline riêng.

Nếu `serializeJson=95 us/op`, throughput lý thuyết một worker chỉ làm operation đó là khoảng `1/0.000095 ≈ 10,526 ops/s` khi không có overhead khác. Đó **không phải throughput** của HTTP service có network và upstream.

### 10.2. Allocation/operation

JMH GC profiler có thể cho metric `gc.alloc.rate.norm` (thường là B/op). Ví dụ hoàn toàn minh họa:

~~~text
Benchmark                  gc.alloc.rate.norm
serializeJson              230000 B/op
deserializeJsonBytes       610000 B/op
compressGzip               285000 B/op
arrayCopy                  178000 B/op
~~~

Đọc giá trị này như số bytes cấp phát **xấp xỉ** mỗi operation được profiler/JVM báo, không phải live heap còn giữ sau GC. Đừng nhầm với object size của output cuối cùng. Một deserialize có thể cấp phát nhiều objects ngắn hạn; chúng bị thu gom sau đó nhưng vẫn tạo GC pressure.

### 10.3. Allocation rate và throughput

Nếu operation cấp phát 500 KiB/op và service thực hiện 1,000 ops/s, allocation rate sơ bộ có thể xấp xỉ:

\[
500\ \mathrm{KiB/op}\times 1000\ \mathrm{ops/s}
\approx 488\ \mathrm{MiB/s}.
\]

Đây là áp lực lên allocator/GC, không có nghĩa heap live set tăng vĩnh viễn 488 MiB mỗi giây. GC có thể thu gom objects ngắn hạn, nhưng CPU và tail latency vẫn chịu ảnh hưởng.

## 11. Đo kích thước JSON và gzip ratio

Một phép đo dung lượng đơn giản **không cần JMH**, chỉ đọc bytes fixtures:

~~~java
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.util.zip.GZIPOutputStream;

static byte[] gzip(byte[] json) throws IOException {
    ByteArrayOutputStream buffer = new ByteArrayOutputStream();
    try (GZIPOutputStream out =
                 new GZIPOutputStream(buffer)) {
        out.write(json);
    }
    return buffer.toByteArray();
}

byte[] raw = mapper.writeValueAsBytes(orders);
byte[] compressed = gzip(raw);

double ratio = (double) compressed.length / raw.length;
double saved = 100.0 * (1.0 - ratio);

System.out.printf(
        "raw=%d, gzip=%d, ratio=%.3f, saved=%.1f%%%n",
        raw.length, compressed.length, ratio, saved);
~~~

Kết quả quan trọng:

- **Compression ratio:** `compressedBytes / originalBytes`; càng nhỏ thì tiết kiệm bandwidth càng nhiều.
- **Space saving %:** `100×(1−ratio)`.
- **Compression CPU:** thời gian hoặc cycles/op.
- **Decompression CPU:** phía nhận, đôi khi khác xa compression.
- **Temporary allocations:** output buffer và intermediate copies.
- **Peak memory:** đặc biệt khi nén đồng thời nhiều bodies.

Với payload nhỏ, gzip header/trailer và framing có thể làm compressed body **lớn hơn raw**. Nhiều field lặp có thể giúp ratio tốt; dữ liệu đã nén/encrypted/high entropy thường có ratio xấu.

### 11.1. Đừng chỉ đo byte array length sau khi decompress

Nếu thư viện/connector tự giải nén, `response.body().length` có thể là **decoded bytes**, không phải wire bytes. Phải phân biệt:

- Raw HTTP body on wire (compressed representation).
- Decoded body sau Content-Encoding.
- Java String/chars.
- Jackson-created objects.
- TLS/network frames overhead.

`Content-Length` nếu có mô tả encoded HTTP representation length theo HTTP semantics; với chunked transfer/HTTP2 streaming có thể không có `Content-Length`. Nó không đo bytes TLS handshake/framing và không thay thế network capture/connector byte counters.

## 12. Khi nào gzip đáng giá?

Giả sử response chưa nén có size `R` bytes, gzip size `C`, effective network bandwidth `B` bytes/s. Khi bỏ qua queuing/pipeline:

\[
\text{Network time saved}\approx \frac{R-C}{B}.
\]

Compression có lợi về total latency nếu:

\[
T_{\text{compress}}+T_{\text{decompress}}
<\frac{R-C}{B}
\]

và các chi phí khác không đảo ngược kết quả. Đây chỉ là điều kiện gần đúng, vì server/client CPU có thể chạy song song với network streaming, còn connection reuse, proxy và TLS có ảnh hưởng riêng.

### 12.1. Ví dụ minh họa

- Raw response: **1 MiB = 1,048,576 bytes**.
- Gzip response: **200 KiB = 204,800 bytes**.
- Bytes tiết kiệm: **843,776 bytes**, khoảng 80.5% raw body.
- Effective bandwidth: **10 MiB/s**.
- Thời gian truyền tiết kiệm xấp xỉ **80.5 ms**.
- Nếu compression + decompression cost giả định chỉ **5 ms**, nén có thể đáng giá ở điều kiện này.

Với băng thông rất cao và response nhỏ hơn, network time saved có thể thấp hơn CPU/memory cost. Không lấy ví dụ này làm số liệu production; phải đo actual payload distribution và downstream topology.

### 12.2. Giới hạn về CPU, pinning và saturation

Gzip có thể giảm bandwidth nhưng tăng CPU trên cả server và client. Khi CPU gần giới hạn, tăng concurrency có thể làm:

- CPU queue dài.
- p95/p99 tăng.
- GC pressure tăng do buffers.
- Event-loop starvation nếu code nén blocking chạy trên reactive event-loop.
- Throughput tổng giảm dù bandwidth tiết kiệm.

Nên đo **trên cùng throughput goal**, không chỉ đo một request đơn lẻ trong môi trường rảnh. Nếu server-side compression chiếm CPU đáng kể, quyết định cần xem cả tài nguyên phía upstream.

## 13. Phân biệt Content-Encoding và Transfer-Encoding

Hai lớp thường bị nhầm:

| Header | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| `Content-Encoding: gzip` | Representation HTTP body được gzip | Body cần decode theo content coding |
| `Accept-Encoding: gzip` | Client quảng bá encoding response chấp nhận | Server có thể trả gzip |
| `Transfer-Encoding: chunked` | Cách đóng khung HTTP/1.1 message | Không phải gzip |
| `Content-Type: application/json` | Media type sau khi decode content coding | JSON UTF-8 |
| `Content-Length` | Length của encoded representation nếu có | Không bao gồm TCP/TLS overhead |

Ví dụ response gzip:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: gzip
Vary: Accept-Encoding
Content-Length: 204800

...gzip binary data...
~~~

Response này có thể là HTTP/1.1 content-length hoặc streaming/chunked tùy server. Trong HTTP/2, DATA frames chở body; `Transfer-Encoding: chunked` không dùng theo cách HTTP/1.1. Đừng suy một response có `chunked` tức là gzip hoặc streaming JSON ở mức record.

### 13.1. Transparent decompression khác theo HTTP engine

Trong thực tế:

- Một số HTTP engines/connectors có thể tự thêm Accept-Encoding và giải nén response.
- Một số yêu cầu application cấu hình rõ.
- Tùy wrapper/library, headers sau transparent decoding có thể được giữ hoặc sửa.
- JDK HttpClient, Apache HttpClient 5, OkHttp, Spring request factories và Reactor Netty có defaults/cấu hình khác nhau; đừng giả định hành vi giống nhau giữa versions.

**Cách xác minh:** dùng local test server gửi gzip bytes và header `Content-Encoding: gzip`, quan sát **body application nhận** có còn gzip magic bytes `1F 8B` hay đã là raw JSON; kiểm tra response headers và actual wire traffic. Không giải nén lần hai khi connector đã giải nén.

### 13.2. Request body compression phải được partner hỗ trợ

Nếu muốn nén JSON request:

~~~http
POST /v1/orders HTTP/1.1
Content-Type: application/json
Content-Encoding: gzip
Idempotency-Key: idem-001

...gzip compressed JSON bytes...
~~~

Body trước khi HTTP Content-Encoding decode vẫn là JSON. Không gửi gzip bytes mà quên `Content-Encoding`, và không tự thêm request gzip nếu upstream contract không hỗ trợ. Retry của POST cần body **replayable** và key ổn định.

## 14. Memory copy: bản sao payload phát sinh ở đâu?

Một pipeline có thể chứa những bước sau:

~~~text
Java DTO
  -> ObjectMapper.writeValueAsString()
  -> Java String
  -> getBytes(UTF_8)
  -> byte[] JSON
  -> HTTP client buffers
  -> TLS engine / socket

HTTP response
  -> byte[] đã thu thập toàn bộ body
  -> Java String
  -> JsonNode
  -> DTO
~~~

Đây là **ví dụ các bước có thể tạo thêm allocations** nếu application đi qua đủ representations. Không khẳng định mọi Spring/JDK HTTP client đều dùng đúng pipeline này. Serializer và connector có thể viết trực tiếp vào output stream hoặc tái sử dụng buffers.

### 14.1. Copy, view và ownership

~~~java
import java.nio.ByteBuffer;
import java.util.Arrays;

byte[] json = new byte[1024 * 1024];

byte[] copied = Arrays.copyOf(
        json, json.length);                  // Sao chép 1 MiB.

ByteBuffer view = ByteBuffer.wrap(json);     // Không copy payload.
ByteBuffer readOnly = view.asReadOnlyBuffer(); // View khác.

// readOnly cấm write qua view, nhưng byte[] gốc vẫn mutable.
json[0] = 42;
~~~

`ByteBuffer.wrap` không copy payload tại bước wrap, nhưng **không đảm bảo end-to-end zero-copy**. TLS, heap↔direct memory, socket write, Netty event loops và context boundaries có thể tạo copy. `ByteBuffer.allocateDirect` cũng không mặc nhiên tốt hơn heap buffers: native memory có chi phí cấp phát/cleanup và có thể cần copy đến/from application arrays.

### 14.2. ByteArrayOutputStream thường có nhiều copies

~~~java
ByteArrayOutputStream buffer =
        new ByteArrayOutputStream(estimatedBytes);

buffer.write(jsonBytes);
byte[] body = buffer.toByteArray();
~~~

Thông thường:

- `write(byte[])` copy payload vào internal buffer.
- `toByteArray()` trả về **một mảng mới** chứa bản sao.
- Khi buffer phải grow, nó có thể cấp phát mảng lớn hơn và copy nội dung.
- Pre-sizing có thể giảm số lần grow nhưng không loại bỏ copy của `toByteArray()`.

JMH `arrayCopy` và `bufferThenCopy` ở mục 9 giúp đo khác biệt. Dùng JFR/GC profiler để kiểm tra B/op khi cả service chịu tải.

### 14.3. String trung gian có thể không cần

~~~java
// Dành cho HTTP body JSON bytes.
byte[] direct = mapper.writeValueAsBytes(order);

// Có thêm String và UTF-8 conversion.
String text = mapper.writeValueAsString(order);
byte[] fromString = text.getBytes(StandardCharsets.UTF_8);
~~~

Đo cả hai trên cùng DTO và charset. Đường trực tiếp bytes thường tránh intermediate String không cần thiết, nhưng performance thực tế vẫn phụ thuộc payload/JVM/Jackson version. Không bỏ String nếu application thật sự cần text transformations.

### 14.4. Không hy sinh tính đúng đắn để giảm một copy

Khi reuse mutable buffers:

- Không sửa buffer khi HTTP engine vẫn đang đọc.
- Không giữ pooled buffer ngoài vòng đời đã quy định.
- Không làm lộ dữ liệu tenant khác từ buffer chưa được overwrite.
- Không dùng DataBuffer/ByteBuf sau khi release.
- Không tạo data race vì nhiều requests dùng chung một byte[].
- Không bỏ qua UTF-8 validation/JSON framing.

Tối ưu zero-copy cần chứng minh **ownership và lifecycle an toàn**, không chỉ kết quả ns/op đẹp.

## 15. JDK HttpClient: đo từng stage ở application boundary

`java.net.http.HttpClient` hỗ trợ:

- `HttpResponse.BodyHandlers.ofByteArray()`: thu body thành byte[].
- `BodyHandlers.ofString()`: chuyển body thành String.
- `BodyHandlers.ofInputStream()`: đọc body stream.
- `BodyHandlers.ofFile(path)`: ghi body ra file.

Các body handlers khác nhau tạo **memory profile khác nhau**. `ofByteArray()` dễ dùng nhưng thu toàn body trước khi application xử lý. Với response lớn/không tin cậy, cần streaming và limits.

### 15.1. Ví dụ instrument encode, send, decompress, decode

~~~java
import com.fasterxml.jackson.databind.ObjectMapper;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.List;

public record CreateOrder(String customerId, long amountMinor) {}
public record OrderView(String id, String status) {}
public record OrdersResponse(List<OrderView> items) {}

public final class HttpCodecMeasure {
    private final HttpClient http;
    private final ObjectMapper mapper;

    public HttpCodecMeasure(
            HttpClient http, ObjectMapper mapper) {
        this.http = http;
        this.mapper = mapper;
    }

    public OrdersResponse call(URI endpoint) throws Exception {
        long t0 = System.nanoTime();

        byte[] json = mapper.writeValueAsBytes(
                new CreateOrder("C-7", 12000));

        long t1 = System.nanoTime();

        HttpRequest request = HttpRequest.newBuilder(endpoint)
                .timeout(Duration.ofSeconds(5))
                .header("Content-Type", "application/json")
                .header("Accept", "application/json")
                .header("Accept-Encoding", "gzip")
                .POST(HttpRequest.BodyPublishers.ofByteArray(json))
                .build();

        HttpResponse<byte[]> response = http.send(
                request, HttpResponse.BodyHandlers.ofByteArray());

        long t2 = System.nanoTime();

        if (response.statusCode() / 100 != 2) {
            throw new IllegalStateException(
                    "Upstream HTTP " + response.statusCode());
        }

        byte[] encoded = response.body();
        String coding = response.headers()
                .firstValue("Content-Encoding")
                .orElse("identity");

        byte[] decoded;
        if ("gzip".equalsIgnoreCase(coding)) {
            decoded = GzipLimits.gunzipBounded(
                    encoded, 8 * 1024 * 1024);
        } else if ("identity".equalsIgnoreCase(coding)) {
            decoded = encoded;
        } else {
            throw new IllegalStateException(
                    "Unexpected encoding: " + coding);
        }

        long t3 = System.nanoTime();

        OrdersResponse result = mapper.readValue(
                decoded, OrdersResponse.class);

        long t4 = System.nanoTime();

        System.out.printf(
                "serialize=%.3fms http+body=%.3fms " +
                "decompress=%.3fms deserialize=%.3fms " +
                "request=%d receivedBody=%d decoded=%d bytes%n",
                (t1 - t0) / 1_000_000.0,
                (t2 - t1) / 1_000_000.0,
                (t3 - t2) / 1_000_000.0,
                (t4 - t3) / 1_000_000.0,
                json.length, encoded.length, decoded.length);

        return result;
    }
}
~~~

Đây là ví dụ minh họa, sử dụng helper `GzipLimits` ở mục 16. Các public records/classes trong Java phải ở những file riêng khi triển khai thật. Không dùng `System.out` trong mỗi production HTTP call; dùng metric histograms/sampling để tránh logging ảnh hưởng phép đo.

### 15.2. Diễn giải đúng các timestamps

- `t0→t1`: Jackson serialize request object thành JSON bytes.
- `t1→t2`: tạo request, chờ pool/DNS/TLS/network/upstream, đọc toàn bộ response body; **không chỉ là network latency**.
- `t2→t3`: giải nén nếu body còn mang content coding gzip.
- `t3→t4`: Jackson parse decoded bytes thành object graph.

Lưu ý: `receivedBody` là số bytes mà client API giao cho application, **không mặc định bằng wire bytes** nếu connector đã transparent decompress/transform. TCP/TLS/HTTP framing cũng không được tính trong `body.length`.

### 15.3. Reuse ObjectMapper và HTTP client

- Cấu hình `ObjectMapper` xong **trước khi** share giữa threads, không mutate configuration giữa các calls.
- Tái sử dụng `ObjectReader`/`ObjectWriter` theo DTO nếu đo cho thấy lợi ích.
- Tái sử dụng `HttpClient`/Spring client và connection pool; không tạo engine mới mỗi request.
- Không benchmark object mapper creation trong mỗi JSON operation nếu steady state production reuse.
- Nếu cold startup là mục tiêu, đo first-call riêng (class loading, Jackson caches, DNS/TCP/TLS).

## 16. Giải nén phải giới hạn decoded size

Gzip ratio cao có thể dẫn đến **decompression bomb**: compressed bytes nhỏ nhưng giải nén thành rất nhiều bytes. Chỉ giới hạn `Content-Length` hoặc compressed body size là chưa đủ.

Một helper an toàn hơn `GZIPInputStream.readAllBytes()` đối với output size:

~~~java
import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.util.zip.GZIPInputStream;

public final class GzipLimits {
    private GzipLimits() {}

    public static byte[] gunzipBounded(
            byte[] compressed,
            int maxUncompressedBytes) throws IOException {

        if (maxUncompressedBytes < 0) {
            throw new IllegalArgumentException(
                    "maxUncompressedBytes must be nonnegative");
        }

        ByteArrayOutputStream out =
                new ByteArrayOutputStream();

        try (GZIPInputStream in = new GZIPInputStream(
                new ByteArrayInputStream(compressed))) {

            byte[] chunk = new byte[8192];
            int total = 0;
            int n;

            while ((n = in.read(chunk)) != -1) {
                if (n > maxUncompressedBytes - total) {
                    throw new IOException(
                            "Decoded body exceeds allowed bytes");
                }

                out.write(chunk, 0, n);
                total += n;
            }
        }

        return out.toByteArray();
    }
}
~~~

Helper áp dụng limit trong lúc giải nén, trước khi giữ toàn bộ decoded body quá lớn. Nhưng nó:

- **Đã nhận compressed byte[] từ trước**; tầng HTTP cần max encoded body size riêng.
- Vẫn buffer decoded bytes và tạo copy ở `toByteArray()`.
- Chưa giới hạn JSON nesting, number of objects/records, field lengths.
- Chưa giới hạn total operation deadline/CPU spent decompressing.
- Không thay thế streaming decode/bounded buffers cho bodies rất lớn.

Thêm max expansion ratio khi phù hợp, response/cancellation deadlines và circuit/bulkhead để hạn chế nhiều gzip bombs đồng thời.

## 17. Streaming: bỏ full byte[] nhưng chưa chắc bỏ full DTO graph

JDK HttpClient có thể trả `InputStream` để application xử lý dần:

~~~java
HttpResponse<InputStream> response = http.send(
        request, HttpResponse.BodyHandlers.ofInputStream());

try (InputStream body = response.body()) {
    if (response.statusCode() / 100 != 2) {
        throw new IllegalStateException(
                "HTTP " + response.statusCode());
    }

    String coding = response.headers()
            .firstValue("Content-Encoding")
            .orElse("identity");

    if ("gzip".equalsIgnoreCase(coding)) {
        try (GZIPInputStream decoded = new GZIPInputStream(body)) {
            return mapper.readValue(
                    decoded, OrdersResponse.class);
        }
    }

    if (!"identity".equalsIgnoreCase(coding)) {
        throw new IOException(
                "Unsupported encoding: " + coding);
    }

    return mapper.readValue(body, OrdersResponse.class);
}
~~~

Code này là **fragment trong method trả OrdersResponse** (imports `InputStream`, `GZIPInputStream`, `HttpResponse`, `IOException` cần có). Response body được đóng trong mọi nhánh; lifecycle quan trọng để trả connection về pool. Tuy nhiên, vì `OrdersResponse` chứa `List<OrderView>`, Jackson vẫn có thể cấp phát toàn bộ DTO graph trong heap.

**Production cần thêm:** giới hạn bytes trên InputStream compressed/decompressed, overall/idle timeout, JSON depth/records limits, cancellation, và kiểm tra transparent decompression từ connector. `InputStream` một mình không phải giải pháp chống OOM.

### 17.1. Parse từng record bằng Jackson streaming

Nếu upstream trả top-level JSON array:

~~~json
[
  {"id":"A-1","status":"PAID"},
  {"id":"A-2","status":"PENDING"}
]
~~~

Có thể stream từng object vào bounded sink:

~~~java
import com.fasterxml.jackson.core.JsonParser;
import com.fasterxml.jackson.core.JsonToken;
import java.io.IOException;
import java.io.InputStream;
import java.util.function.Consumer;

static long consumeOrders(
        InputStream source,
        ObjectMapper mapper,
        Consumer<OrderView> sink,
        long maxRecords) throws IOException {

    long count = 0;

    try (JsonParser parser = mapper.getFactory()
            .createParser(source)) {
        if (parser.nextToken() != JsonToken.START_ARRAY) {
            throw new IOException("Expected JSON array");
        }

        JsonToken token;
        while ((token = parser.nextToken())
                != JsonToken.END_ARRAY) {

            if (token == null) {
                throw new IOException("Truncated JSON array");
            }
            if (token != JsonToken.START_OBJECT) {
                throw new IOException("Expected object item");
            }
            if (count >= maxRecords) {
                throw new IOException("Record count limit exceeded");
            }

            OrderView item = mapper.readValue(
                    parser, OrderView.class);
            sink.accept(item);
            count++;
        }
    }

    return count;
}
~~~

Với production, giới hạn thêm record size/nesting, kiểm tra trailing tokens theo contract và error handling của sink. Nếu sink chậm, response stream/connection có thể bị giữ lâu; đo **time to first item, total completion, peak heap, pool occupancy và sink throughput**.

Nếu upstream dùng NDJSON, cần parser record framing theo newline hoặc streaming JSON sequence đúng media type. **HTTP/1.1 chunk boundaries và HTTP/2 DATA frame boundaries không phải ranh giới JSON records.**

### 17.2. Buffering vs streaming

| Thuộc tính | Toàn body `byte[]` | Streaming `InputStream`/Flux |
| --- | --- | --- |
| API sử dụng | Dễ | Phức tạp hơn |
| Peak intermediate bytes | Có thể cao | Có thể thấp |
| Time to first item | Thường sau full body | Có thể sớm hơn |
| Connection occupancy | Thường đến khi body buffered | Có thể dài nếu consumer chậm |
| Cancellation | Dễ quản lý sau nhận xong | Phải đóng/hủy active stream |
| Error sau một phần dữ liệu | Thường toàn response chưa trả caller | Có thể đã xử lý một phần |
| Memory safety | Cần max body bytes | Cần streaming limits/backpressure |
| Zero-copy | Không đảm bảo | Cũng không đảm bảo |

## 18. Spring RestClient: ranh giới đo và converter

Spring RestClient thường dùng `HttpMessageConverter` để serialize/deserialize JSON:

~~~java
OrderView order = restClient.get()
        .uri("/v1/orders/{id}", "A-101")
        .retrieve()
        .body(OrderView.class);
~~~

Timer quanh call này đo từ lúc gọi application đến khi DTO trả về, có thể bao gồm:

- Request builder.
- Pool acquire.
- Connect/TLS/HTTP.
- Response body read.
- Jackson conversion.
- Status handling.

Nó **không tách riêng** JSON parse nếu không có thêm instrumentation.

### 18.1. Exchange callback đo đọc body + parse

~~~java
OrderView result = restClient.get()
        .uri("/v1/orders/{id}", "A-101")
        .exchange((request, response) -> {
            if (!response.getStatusCode().is2xxSuccessful()) {
                throw new IllegalStateException(
                        "HTTP " + response.getStatusCode().value());
            }

            long started = System.nanoTime();
            OrderView parsed = mapper.readValue(
                    response.getBody(), OrderView.class);

            metrics.recordDecodeNanos(
                    System.nanoTime() - started);

            return parsed;
        });
~~~

`metrics` là abstraction do ứng dụng cung cấp. Khi dùng `exchange`, **callback tự xử lý status và body**, không có `retrieve().onStatus` tự làm thay.

**Quan trọng:** `mapper.readValue(response.getBody(), ...)` có thể vừa chờ network bytes vừa parse, nên timer này không phải chỉ là Jackson CPU time. Để đo CPU-only parse, dùng JMH fixture trong memory. Muốn biết time-to-first-byte/response read riêng, cần HTTP engine instrumentation.

### 18.2. Transparent gzip phụ thuộc request factory

Spring RestClient có thể dựa trên JDK HttpClient, Apache HttpClient 5, SimpleClientHttpRequestFactory hoặc engine khác. Request/response compression và connection reuse có behavior khác nhau theo configuration/version. Đừng khẳng định RestClient luôn tự thêm `Accept-Encoding` hoặc luôn tự decode gzip. Xác minh với MockWebServer và kiểm tra bytes/body actual.

## 19. Spring WebClient: codec, DataBuffer và backpressure

WebClient là reactive HTTP client. Ví dụ:

~~~java
WebClient client = WebClient.builder()
        .baseUrl("https://partner.example")
        .codecs(configurer -> configurer.defaultCodecs()
                .maxInMemorySize(256 * 1024))
        .build();

Mono<OrdersResponse> response = client.get()
        .uri("/v1/orders")
        .retrieve()
        .bodyToMono(OrdersResponse.class);
~~~

`maxInMemorySize` giới hạn một số codec aggregation operations **theo framework semantics**, không phải global heap cap và không chứng minh toàn bộ response/DTO graph ở dưới limit.

Nếu server gửi JSON array hoặc streaming JSON theo một decoder hỗ trợ, có thể dùng:

~~~java
Flux<OrderView> items = client.get()
        .uri("/v1/orders/stream")
        .retrieve()
        .bodyToFlux(OrderView.class);
~~~

Không lập tức `collectList()` nếu mục tiêu là tránh giữ tất cả records. Cần chọn bounded downstream sink và biết backpressure/prefetch/decoder buffering behavior.

### 19.1. DataBuffer ownership

Trong WebFlux/Reactor Netty, một số `DataBuffer` backed bởi reference-counted `ByteBuf`. Khi thao tác raw DataBuffer:

- Consumer phải release theo API contract nếu đã lấy ownership.
- Dùng `DataBufferUtils.release(...)` ở điểm phù hợp.
- Không dùng DataBuffer sau release.
- Không giữ buffer qua async boundary khi không retain/copy đúng.
- Kiểm thử cancellation/error/discard để tránh leak.
- `DataBufferUtils.join(...)` aggregate body và có thể tốn memory; nó không biến full buffering thành streaming.
- Không biến DataBuffer thành String rồi parse lại JSON nếu codec chuẩn đã xử lý.

### 19.2. CPU nặng trên event-loop

Gzip/JSON parse với payload lớn có thể chiếm CPU và làm p99 tăng nếu xảy ra ở event-loop. Cân nhắc scheduler offload phù hợp với concurrency/bounded queue và đo overhead thread switching. Không tự động gọi `subscribeOn(boundedElastic())` cho mọi HTTP call mà không xác định stage CPU-bound hay blocking.

## 20. HTTP loopback test: xác minh Content-Encoding trên đường thực

JMH không chạy HTTP; cần một local server để xác minh connector nhận representation nào. Với MockWebServer 4.x, có thể gửi gzip bytes thật:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.io.ByteArrayOutputStream;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.util.zip.GZIPOutputStream;

import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.RecordedRequest;
import okio.Buffer;
import org.junit.jupiter.api.Test;

class GzipHttpClientTest {

    @Test
    void decodesCompressedResponseFromLocalServer()
            throws Exception {

        byte[] original = """
                {"id":"A-101","status":"PAID"}
                """.getBytes(StandardCharsets.UTF_8);

        ByteArrayOutputStream bytes = new ByteArrayOutputStream();
        try (GZIPOutputStream gzip =
                     new GZIPOutputStream(bytes)) {
            gzip.write(original);
        }

        MockWebServer upstream = new MockWebServer();
        upstream.start();

        try {
            upstream.enqueue(new MockResponse()
                    .setResponseCode(200)
                    .setHeader("Content-Type", "application/json")
                    .setHeader("Content-Encoding", "gzip")
                    .setBody(new Buffer().write(bytes.toByteArray())));

            HttpRequest req = HttpRequest.newBuilder(
                    URI.create(upstream.url("/orders").toString()))
                    .header("Accept-Encoding", "gzip")
                    .GET()
                    .build();

            HttpResponse<byte[]> received =
                    HttpClient.newHttpClient().send(
                            req,
                            HttpResponse.BodyHandlers.ofByteArray());

            assertEquals(200, received.statusCode());
            assertEquals("gzip",
                    received.headers()
                            .firstValue("Content-Encoding")
                            .orElse(null));

            byte[] decoded = GzipLimits.gunzipBounded(
                    received.body(), 1024 * 1024);
            assertArrayEquals(original, decoded);

            RecordedRequest recorded = upstream.takeRequest();
            assertEquals("gzip",
                    recorded.getHeader("Accept-Encoding"));
        } finally {
            upstream.shutdown();
        }
    }
}
~~~

Test này nhắm tới JDK HttpClient configuration **nhận gzip representation chưa được transparent decode**. Nếu engine/version đang dùng tự giải nén hoặc chỉnh headers, cần thay assertions tương ứng; **không giải nén hai lần**.

### 20.1. Kiểm thử correctness khác benchmark

Test `assertArrayEquals(original,decoded)` chứng minh decoding functional. Nó **không chứng minh gzip nhanh hơn**; performance test cần warmup, nhiều requests, throughput/latency distributions và kiểm soát băng thông/RTT.

MockWebServer đi qua TCP loopback thật nhưng bandwidth và latency có thể khác WAN rất nhiều. Với kết luận về gzip trên Internet, cần network emulation/test environment có RTT/bandwidth/loss gần topology mục tiêu.

## 21. Metrics và các ranh giới đo

| Metric minh họa | Đơn vị | Phạm vi |
| --- | --- | --- |
| `http.client.request.serialize.duration` | ms | DTO → JSON bytes |
| `http.client.request.raw.bytes` | bytes | Request trước compression |
| `http.client.request.encoded.bytes` | bytes | Body sau compression |
| `http.client.response.received.bytes` | bytes | Body tại instrumentation point |
| `http.client.response.decoded.bytes` | bytes | Body sau decompression |
| `http.client.response.decompress.duration` | ms | Stage giải nén |
| `http.client.response.deserialize.duration` | ms | JSON parse (nếu đã buffer) |
| `http.client.operation.duration` | ms | Logical call, có thể gồm retries |
| `http.client.attempt.duration` | ms | Một HTTP attempt |
| `http.client.pool.acquire.duration` | ms | Chờ connection |
| `http.client.pending.requests` | count | Requests pending |
| `http.client.gc.pause` | ms | GC pauses |
| `http.client.codec.allocations` | B/op | JMH/profiler |
| `http.client.cpu.utilization` | % | CPU capacity |

Đây là **tên minh họa** không mặc định có trong Micrometer/OpenTelemetry. Cần chọn timers/counters tương ứng và document boundaries. Không gắn raw URL, access token, idempotency key, customer/order ID hoặc payload vào metric labels.

### 21.1. End-to-end operation và HTTP attempt khác nhau

Logical operation gồm retries/backoff, nhưng attempt duration chỉ đo một HTTP request. Nếu p99 logical calls tăng do 429/Retry-After, tối ưu Jackson có thể không làm hết đuôi chậm. Cần đặt request attempts, retry delay, upstream status và pool pending lên cùng dashboard.

### 21.2. Timestamps chỉ là instrumentation boundary

Nếu đo `System.nanoTime()` trước `send()` và sau `send()`, nó thường bao gồm cả pool wait, DNS/connect/TLS, upstream processing và body read. Không gọi nó là “network time” thuần. Muốn tách từng phase, dùng HTTP engine event listeners/metrics, JFR hoặc instrumentation thích hợp với version client.

## 22. JFR, allocation profiler và GC

JMH với `-prof gc` giúp xem bytes allocated/op. Ở application thực, bổ sung:

- **Java Flight Recorder (JFR)**: CPU samples, allocation samples, GC, thread states và socket events tùy settings.
- **async-profiler**: CPU/alloc/lock sampling khi môi trường hỗ trợ.
- **GC logs**: pause times, heap occupancy, allocation pressure.
- **Heap dumps**: objects còn retained; khác với bytes đã allocate.
- **Micrometer/OTel**: latency histograms, attempts, pool pending và service spans.
- **HTTP engine stats**: connection pool/queue/bytes khi được hỗ trợ.

Ví dụ lệnh JFR trong môi trường kiểm soát:

~~~shell
java -XX:StartFlightRecording=filename=http-client.jfr,settings=profile,dumponexit=true -jar app.jar
~~~

Đây là minh họa vận hành, **không chạy trong quá trình tạo bài**. Profiling có overhead, có thể thu dữ liệu nhạy cảm; cần quyền truy cập, retention và policy bảo mật.

### 22.1. Hot spots đáng kiểm tra

- Jackson serializers/deserializers.
- UTF-8 encode/decode.
- gzip Deflater/Inflater.
- `System.arraycopy` và `Arrays.copyOf`.
- `ByteArrayOutputStream` growth/copy.
- JSON tree/DTO allocations.
- Netty DataBuffer/ByteBuf xử lý.
- TLS cipher suites.
- GC pressure và CPU contention.

Một method xuất hiện nhiều trong profiler **không tự động là bug**: nó có thể là công việc cần thiết. Mục tiêu là xác định copies/transformations dư thừa hoặc cơ hội dùng streaming/batching.

### 22.2. Allocated bytes khác retained heap

`gc.alloc.rate.norm` là chỉ báo allocations per operation, không phải live heap sau GC. Heap dump trả lời object nào đang còn reachable tại một thời điểm; JFR allocation profile trả lời chỗ nào đang tạo nhiều objects. Một service có thể cấp phát rất nhanh nhưng giữ ít objects, vẫn chịu GC CPU/tail latency.

## 23. Ma trận thí nghiệm cần giữ cố định

| Biến | Các mức thử | Điều phải giữ cố định |
| --- | --- | --- |
| Payload size | 1KiB, 8KiB, 64KiB, 1MiB, 10MiB | Schema/entropy |
| Entropy | Low, realistic, varied | Raw bytes gần nhau |
| Jackson input | byte[], String, InputStream | Model/ObjectMapper |
| Compression | identity, gzip | Payload/HTTP engine |
| gzip level | low/default/high nếu hỗ trợ | Codec/data |
| Body handler | ofByteArray, ofInputStream | Same response |
| Concurrency | 1,4,16,64 | Request rate goal |
| Network | loopback, WAN-like | Payload/headers |
| Connection | cold, warmed | HTTP config |
| JVM | JDK version/GC/heap flags | CPU/host |
| Consumer | fast, slow | Stream content |
| Errors | 0%, 429/503 mix | Retry policy |

Không thay payload, JDK, concurrency, gzip level và network cùng lúc rồi khẳng định một biến gây cải thiện.

### 23.1. Ghi chú cho mỗi run

~~~text
Experiment ID / git revision:
JDK vendor/version, GC, heap flags:
CPU, RAM, OS/container limits:
HTTP engine/connector/version:
HTTP protocol/TLS:
Network RTT/bandwidth/loss:
Payload schema and fixture ID:
Raw bytes, gzip bytes and compression ratio:
Record count and entropy profile:
Warmup and measured duration:
Concurrency and target RPS:
JMH us/op and B/op:
End-to-end p50/p95/p99:
CPU%, GC pauses, heap peak:
Retries/errors/timeouts/pool pending:
Conclusion, tradeoffs, uncertainty:
~~~

## 24. Hướng tối ưu theo bottleneck đã được đo

### 24.1. Serialization CPU cao

- Reuse ObjectMapper/ObjectReader/ObjectWriter.
- Tránh String trung gian nếu output cần UTF-8 bytes.
- Không serialize cùng DTO nhiều lần chỉ để log và gửi.
- Giảm payload fields theo API contract, không tự cắt dữ liệu nghiệp vụ.
- So sánh typed DTO với Map/JsonNode khi schema ổn định.
- Kiểm tra Jackson modules/cache.
- Đo cả nested/Unicode data thay vì chỉ primitive fields.

### 24.2. Deserialization CPU/alloc cao

- Decode trực tiếp từ byte[] hoặc InputStream nếu phù hợp.
- Tránh byte[] → String → JsonNode → DTO nếu không cần.
- Stream từng record vào bounded sink thay vì giant List.
- Có JSON depth/array/field size limits.
- Không parse response lặp lại ở nhiều tầng.
- Reuse ObjectReader.
- Kiểm tra schema compatibility/unknown fields.

### 24.3. Gzip làm CPU tăng quá mức

- Đo compression ratio theo dữ liệu thực.
- Đặt compression threshold cho body nhỏ khi contract hỗ trợ.
- So sánh low/default/high levels nếu thư viện cho phép.
- Không gzip lặp hoặc gunzip lặp.
- Tách cost phía server/client.
- Đánh giá WAN savings cùng CPU saturation.
- Giới hạn decoded size để tránh zip bomb.

### 24.4. Memory copy/GC cao

- Loại bỏ unnecessary intermediate Strings.
- Giảm `toByteArray()` trên full body khi stream được.
- Pre-size buffers hợp lý khi biết size.
- Dùng pool đúng ownership/release/cleanup.
- Tránh giữ cả compressed và decompressed buffers lâu.
- Dùng bounded concurrency/queue.
- Profile allocations và heap live set, không chỉ nhìn CPU.

### 24.5. Codec đã nhanh nhưng p99 vẫn cao

Đo thêm:

- Pool acquire queue/connection starvation.
- DNS/connect/TLS handshake.
- Proxy/tunnel costs.
- Upstream processing time.
- HTTP/2 stream limits.
- Network retransmissions.
- Retry-After/backoff.
- GC pauses và CPU contention.
- Downstream DB/sink processing.

Một lợi ích 10µs serialization có thể không hiện rõ nếu upstream response p99 mất 500ms. Ưu tiên theo **SLO và nguyên nhân gốc**.

## 25. Sizing memory theo số responses đồng thời

Một ước lượng upper bound để lập ngân sách:

\[
M_{\mathrm{inflight}}
\approx N_{\mathrm{responses}}
\times(B_{\mathrm{encoded}}+B_{\mathrm{decoded}}
+M_{\mathrm{DTO}}+M_{\mathrm{temporary}})
\]

Đây không phải công thức chính xác: một số buffers có thể không cùng tồn tại, pooling có thể reuse memory, object headers/alignments tùy JVM, HTTP/2 nhiều streams trên một connection.

### 25.1. Ví dụ minh họa

Giả sử mỗi response có:

- Gzip representation: 200 KiB.
- JSON sau giải nén: 1 MiB.
- DTO graph: 2 MiB.
- Temporary buffers/copies: 1 MiB.

Nếu 32 responses đồng thời ở peak:

~~~text
Per response ≈ 0.2 + 1 + 2 + 1 = 4.2 MiB
32 responses ≈ 134.4 MiB
~~~

Đây là phép tính sơ bộ, **không phải số đo đã chạy**. Chưa tính event loops, caches, TLS, pool state, heap headroom, GC workspaces và application objects. Cần load test và heap profile thực tế.

### 25.2. Decompression bomb protection

Áp dụng đồng thời:

- Max encoded bytes.
- Max decoded bytes.
- Max expansion ratio theo risk profile.
- Max records/field lengths/nesting depth.
- Read/response/deadline budgets.
- Bounded concurrency.
- Safe cancellation/response closure.

`Content-Length` có thể vắng mặt/sai hoặc chỉ đo representation đã encode. Không tin vào một header làm hard memory limit.

## 26. Các kiểu test khác nhau phục vụ các câu hỏi khác nhau

| Câu hỏi | Công cụ |
| --- | --- |
| Serializer/mapper tạo JSON đúng không? | JUnit + Jackson assertions |
| gzip round-trip đúng bytes không? | JUnit + GZIP streams |
| Gzip bomb bị giới hạn không? | JUnit + bounded decompression |
| Header/content encoding trên HTTP đúng không? | MockWebServer/WireMock |
| JSON CPU/alloc bao nhiêu? | JMH + GC profiler |
| gzip compress/decompress CPU/ratio bao nhiêu? | JMH + fixture byte counts |
| Có copy dư thừa ở đâu? | JMH, JFR, allocation profiler |
| p95/p99 dưới concurrency thật? | Controlled load test |
| TLS/proxy/network behavior đúng không? | Integration environment |
| Streaming có giảm peak heap không? | Load test + heap/JFR |
| Connection pool có nghẽn không? | Engine metrics + local stress |

`MockRestServiceServer` của Spring phù hợp test request/response contract với RestClient/RestTemplate nhưng **không chạy socket thật**, nên không đủ đo connection-pool/TLS/wire gzip. JDK HttpClient/WebClient cần loopback HTTP server hoặc hooks đúng loại connector.

## 27. Các lỗi đo hiệu năng thường gặp

**“Gzip 200KiB nghĩa heap chỉ tốn 200KiB.”** Sai. Decoded bytes và DTO graph thường lớn hơn.

**“String.length là network byte count.”** Sai. UTF-8 khác UTF-16 code units.

**“Gzip ratio tốt thì latency luôn tốt.”** Sai. CPU/allocations/saturation có thể ăn hết network savings.

**“JMH đo đầy đủ HTTP latency.”** Sai. Nó không có network/server/pool/retries.

**“System.nanoTime trong vòng for là đủ.”** Dễ sai do JIT, GC, missing forks/dead-code elimination.

**“B/op chính là live heap.”** Sai. Đó là allocation per operation.

**“ByteBuffer.wrap luôn zero-copy đến socket.”** Sai. Chỉ không copy tại bước wrap.

**“ByteArrayOutputStream.toByteArray trả internal array.”** Sai trong implementation chuẩn; nó tạo copy.

**“InputStream tự chống OOM.”** Sai. Jackson vẫn có thể tạo giant List hoặc objects.

**“bodyToFlux không bao giờ buffer.”** Sai. Codec/prefetch/downstream có thể giữ dữ liệu.

**“Content-Length luôn là wire bytes.”** Không tính framing/TLS và có thể vắng mặt.

**“Transfer-Encoding: chunked tức là gzip.”** Sai. Transfer framing khác content coding.

**“Có Accept-Encoding gzip chắc chắn nhận gzip.”** Sai. Server có thể chọn identity.

**“Mọi HTTP engine transparent decompress giống nhau.”** Sai. Kiểm tra version/config thực tế.

**“Test localhost đủ chọn compression cho WAN.”** Sai. Băng thông/RTT hoàn toàn khác.

**“Data lặp 100% là fixture representative.”** Có thể phóng đại compression savings.

**“Thay nhiều biến cùng lúc vẫn suy ra nguyên nhân.”** Không. Cần A/B control.

**“Log toàn request/response để đo bytes.”** Dễ lộ PII/secrets và logging tạo CPU/copies.

**“Tối ưu codec sửa được p99 do Retry-After.”** Không. Phải tách retry/upstream/transport latency.

## 28. Checklist production

- [ ] Có dataset fixtures theo size, entropy, schema và Unicode.
- [ ] Ghi chính xác raw/gzip/decoded bytes, compression ratio.
- [ ] Đo serialize, deserialize, compress, decompress, copy tách biệt.
- [ ] Dùng JMH warmup/forks/measurement đúng, tiêu thụ results.
- [ ] Ghi us/op, ops/s, B/op, GC và CPU với units rõ.
- [ ] Không nhầm B/op với retained heap.
- [ ] Có baseline identity không gzip.
- [ ] Thử data nhỏ/vừa/lớn và entropy khác nhau.
- [ ] Đo gzip CPU cả bên gửi và nhận nếu có thể.
- [ ] Xác minh connector gzip transparency qua loopback server.
- [ ] Không double-compress/double-decompress.
- [ ] Có encoded/decompressed byte limits và JSON structure limits.
- [ ] So sánh buffered với streaming trên cùng payload.
- [ ] Đo first-item latency và total completion cho streaming.
- [ ] Với WebClient có xử lý DataBuffer ownership/cancel.
- [ ] Reuse ObjectMapper và HTTP client đúng lifecycle.
- [ ] Tách cold-start khỏi steady-state.
- [ ] Đo p50/p95/p99 end-to-end dưới RPS/concurrency phù hợp.
- [ ] Tách pool acquire, connect, upstream response, retry và codec costs.
- [ ] Chú ý CPU saturation, GC, heap peak và pool pending.
- [ ] Kiểm soát JDK, JVM flags, CPU governor/container limits và network.
- [ ] Ghi version/commit/fixtures/environment cho mọi benchmark.
- [ ] Không log raw payload, tokens hoặc high-cardinality IDs.
- [ ] Mọi tối ưu được đánh giá theo SLO, không chỉ microbenchmark score.

## 29. Bài tập thực hành tổng hợp

Bạn có một Orders API trả response JSON từ 8KiB đến 5MiB. Một số records có repeated notes, một số có high-entropy text. Client có thể chạy 32 requests đồng thời; upstream tùy chọn gzip.

1. Vẽ pipeline DTO → JSON → gzip → HTTP → gunzip → DTO.
2. Tạo fixtures 8KiB, 128KiB, 2MiB; đo size byte[] thật.
3. Tạo low/high entropy fixtures với raw bytes gần nhau.
4. Dùng JMH đo serializeJson và deserializeJsonBytes.
5. So sánh Jackson từ byte[] với từ String.
6. Đo bytes → String → parse so với parse bytes trực tiếp.
7. Dùng JMH đo gzip/gunzip theo từng fixture.
8. Tính compression ratio và saved bytes.
9. Ước lượng saved wire time ở effective bandwidth 10MiB/s.
10. Đo ByteArrayOutputStream.toByteArray và Arrays.copyOf allocations.
11. So sánh ByteBuffer.wrap với actual copy, ghi rõ semantics.
12. Bật `-prof gc` và đọc `gc.alloc.rate.norm`.
13. Dùng JDK HttpClient đo serialization stage và full HTTP exchange.
14. Tạo MockWebServer gửi Content-Encoding gzip, verify body/headers.
15. Test JSON identity vs gzip response cùng payload.
16. So sánh `BodyHandlers.ofByteArray` và `ofInputStream`.
17. Dùng Jackson streaming parser xử lý 1M records mà không collectList.
18. Thêm gzip decoded body size limit, test bomb fixture.
19. Thêm JSON max depth/record count và response deadline.
20. Đo RestClient .retrieve body và exchange callback timing; nêu boundary.
21. Với WebClient, so sánh bodyToMono và bodyToFlux theo contract.
22. Thử consumer chậm, đo connection occupancy khi streaming.
23. Chạy controlled load concurrency 1/4/16/32, báo p50/p95/p99.
24. Đo CPU/GC/peak heap/pool pending/retry attempts để tìm bottleneck.
25. Viết decision record chọn gzip/streaming/buffering dựa trên kết quả.

### Câu hỏi tự kiểm tra

**1.** Vì sao JMH không đủ để đánh giá HTTP performance?  
**Đáp án:** JMH đo local CPU/allocations; không có network, pool, server processing và retry end-to-end.

**2.** String trung gian có thể gây gì?  
**Đáp án:** UTF-8 conversion và allocations/copy không cần nếu application chỉ cần JSON bytes.

**3.** gzip khi nào có lợi?  
**Đáp án:** Khi network savings đủ bù compression/decompression CPU và memory cost dưới workload mục tiêu.

**4.** Content-Encoding khác Transfer-Encoding thế nào?  
**Đáp án:** Content-Encoding là representation coding; Transfer-Encoding: chunked là HTTP/1.1 framing.

**5.** ByteBuffer.wrap có copy payload không?  
**Đáp án:** Không tại bước wrap, nhưng không đảm bảo end-to-end zero-copy.

**6.** toByteArray của ByteArrayOutputStream có copy không?  
**Đáp án:** Có, trả một byte array mới.

**7.** JMH gc.alloc.rate.norm biểu diễn gì?  
**Đáp án:** Approximate bytes allocated/operation, không phải live retained heap.

**8.** Gzip body nhỏ có chắc app ít memory không?  
**Đáp án:** Không. Decoded JSON, DTO graph và intermediate buffers có thể lớn.

**9.** Streaming tự bảo đảm bounded memory không?  
**Đáp án:** Không. Cần bounded consumption, limits, backpressure và không collect toàn bộ records.

**10.** Dùng Content-Length làm tuyệt đối wire bytes được không?  
**Đáp án:** Không; có thể vắng mặt, không tính HTTP/TLS framing.

**11.** Vì sao phải kiểm tra transparent decompression?  
**Đáp án:** Để tránh double-decompress và không nhầm decoded bytes với encoded representation.

**12.** Nếu p99 cao nhưng Jackson microbench nhanh, nên nhìn đâu?  
**Đáp án:** Pool pending, network/TLS, upstream latency, retries/backoff, CPU contention và GC.

> **Ghi nhớ:** Đo riêng **serialize, deserialize, gzip, gunzip và memory copy** bằng JMH, kết hợp JFR/GC profiler để hiểu CPU/allocations; dùng HTTP loopback để xác minh compression/streaming semantics và load test để đo **p95/p99 end-to-end**. Phân biệt **raw bytes, gzip bytes, decoded bytes và object graph**; đặt body size/JSON limits và chỉ tối ưu khi có bằng chứng giúp cải thiện **SLO và tổng chi phí tài nguyên**.
