# Đo chi phí tuần tự hóa, nén và truyền dữ liệu

> **Học phần:** DATA_CACHING · **Chương:** Hiệu năng và chi phí

Cache giúp giảm lượt truy vấn database, nhưng một cache hit **không miễn phí**. Nếu dữ liệu nằm trong Redis, ứng dụng vẫn phải biến object thành bytes khi ghi, truyền bytes qua mạng và tái tạo object khi đọc. Với payload lớn, nhóm phát triển có thể thêm nén để tiết kiệm RAM và băng thông, đổi lại phải tốn CPU, allocation và thời gian giải nén. Một serializer tiết kiệm bytes hơn chưa chắc cho latency thấp hơn; một cấu hình nén cho tỉ lệ 5:1 cũng chưa chắc hợp lý với value chỉ vài trăm byte.

Bài học thuộc module **DATA_CACHING**: học cách giảm độ trễ và tải nguồn nhưng vẫn kiểm soát **tính đúng đắn, độ mới và dung lượng** bằng cache key, TTL, eviction, invalidation, chống cache stampede, cache phân tán, Caffeine, Redis và Spring Cache. Mục tiêu ở đây không phải chọn “serializer nhanh nhất” trên giấy, mà là **đo đủ ba phần chi phí — tuần tự hóa, nén và truyền dữ liệu — để đưa ra quyết định có thể kiểm chứng trong workload thực**.

## 1. Kết quả học tập

Sau bài này, bạn có thể:

1. Mô tả đường dữ liệu từ Java object tới byte array, từ ứng dụng tới Redis, rồi ngược lại.
2. Tách thời gian **serialize, compress, transfer, decompress, deserialize** khỏi RTT, queueing và thời gian xử lý của Redis.
3. Chọn dữ liệu benchmark đại diện: kích thước, cấu trúc, entropy, mức lặp, version, số key và tỉ lệ cache hit.
4. Đo bytes trước/sau nén, **compression ratio**, bytes tiết kiệm, CPU time, allocation, throughput và p95/p99.
5. Dùng JMH đo phần xử lý trong JVM; dùng kiểm thử end-to-end để đo đường Redis thật và chi phí mạng.
6. So sánh JSON, định dạng nhị phân có schema và các thuật toán nén mà không suy kết quả từ tên công nghệ.
7. Đặt ngưỡng nén, TTL, memory budget và chính sách lỗi phù hợp với Caffeine, Redis, Spring Cache.
8. Tránh các bẫy như benchmark sai phân bố, reset tuổi dữ liệu khi chuyển tầng, giải nén không giới hạn và chỉ tối ưu hit ratio.

## 2. Đường đi thực tế của một cache value

Giả sử API trả một DTO:

~~~json
{
  "courseId": 735,
  "title": "Thiết kế cache",
  "category": "backend",
  "lessons": 42,
  "tags": ["java", "redis", "performance"],
  "sourceVersion": 18
}
~~~

Khi dùng Redis làm cache-aside, đường ghi và đường đọc có thể là:

~~~mermaid
flowchart LR
    Obj["Java DTO"] --> S["Serialize"]
    S --> Raw["Bytes thô"]
    Raw --> C["Compress nếu có lợi"]
    C --> Wire["Client encode / mạng"]
    Wire --> Redis["Redis value + TTL"]
    Redis --> Receive["GET / nhận bytes"]
    Receive --> D["Decompress"]
    D --> DS["Deserialize"]
    DS --> Result["DTO cho request"]
~~~

Trong nhiều thư viện, phần serialize/deserialize do **cache serializer hoặc Redis codec** thực hiện bên trong client. Nén thường cần bước cấu hình hay codec bổ sung ở ứng dụng; không mặc định Redis tự hiểu một payload đã bị ứng dụng nén.

### 2.1. Phân biệt hai đường chi phí

**Đường ghi cache (SET):**

~~~text
T_write_cache ≈
    T_prepare_value
  + T_serialize
  + T_compress
  + T_client_encode
  + T_send_network
  + T_redis_set
  + T_wait_response
~~~

**Đường đọc cache (GET):**

~~~text
T_read_cache ≈
    T_key_creation
  + T_request_network
  + T_redis_get
  + T_response_network
  + T_decompress
  + T_deserialize
  + T_copy_or_map
~~~

Hai công thức là **mô hình phân rã**, không phải khẳng định các bước luôn chạy tuần tự hoặc độ trễ của mọi bước có thể cộng chính xác. Driver có thể pipeline, bất đồng bộ, offload decode hoặc chồng lấp truyền/CPU. Đặc biệt **không cộng các p99 thành p99 của tổng request**: phân phối latency và tương quan giữa các bước cần đo từ request thực.

### 2.2. Caffeine L1 khác Redis L2

| Tầng | Thường lưu gì? | Chi phí quan trọng |
| --- | --- | --- |
| **Caffeine L1** trong JVM | Object Java hoặc bytes, tùy code | Hash lookup, allocation/GC, heap, chi phí nếu decode bytes |
| **Redis L2** qua mạng | Key/value bytes | Serialize/deserialize, codec, network RTT, bandwidth, Redis memory |
| **Nguồn dữ liệu** | DB/service có thẩm quyền | Query, connection pool, CPU/I/O, dữ liệu từ replica có thể cũ |

Nếu Caffeine trực tiếp giữ DTO Java, một L1 hit **không phải serialize/deserialize** mỗi lần đọc. Nhưng khi L1 giữ `byte[]` để giảm object footprint hoặc chia sẻ codec, nó có thể phải giải mã. Đừng áp số đo Redis cho cache trong JVM mà không kiểm tra representation thật.

## 3. Ba kích thước phải đo khác nhau

Một DTO có thể có:

1. **Logical size:** số trường, phần tử, ký tự nghiệp vụ, dung lượng object trên heap.
2. **Serialized size:** số byte do JSON/Protobuf/CBOR/MessagePack hoặc codec khác tạo ra.
3. **Stored/wire size:** số byte sau nén, cộng overhead lưu key, metadata, protocol và có thể TLS/network framing.

Ví dụ minh họa:

| Đại lượng | Số đo giả định |
| --- | ---: |
| Chuỗi JSON UTF-8 | 8.192 bytes |
| Payload sau nén | 2.048 bytes |
| Redis value payload | 2.048 bytes, chưa kể key/metadata/allocator |
| Bytes thật trên mạng | Có thể lớn hơn 2.048 vì protocol và framing |
| Object Java sau deserialize | Không suy trực tiếp từ 8.192 bytes JSON |

Không dùng `String.length()` làm số byte JSON: ký tự Unicode có thể chiếm nhiều byte trong UTF-8. Dùng `byte[].length` ở đúng bước đo.

### 3.1. Công thức nén không được nhầm lẫn

~~~text
compressionRatio = rawBytes / compressedBytes
sizeReduction    = (rawBytes - compressedBytes) / rawBytes
~~~

Với 8.192 → 2.048 bytes:

~~~text
compressionRatio = 8192 / 2048 = 4.0 (4:1)
sizeReduction    = (8192 - 2048) / 8192 = 75%
~~~

Nếu 200 bytes nén thành 235 bytes, `compressionRatio ≈ 0,85` và `sizeReduction = -17,5%`: nén làm payload **lớn lên**. Mỗi thuật toán còn có header, block/framing và chi phí quản lý khác nhau; dữ liệu nhỏ hoặc đã nén sẵn thường có ít lợi ích.

### 3.2. Không đồng nhất network bytes và Redis memory

Redis dùng RAM cho key, value, cấu trúc dữ liệu, allocator, TTL metadata, fragmentation và các overhead khác. Việc giảm value từ 8 KiB xuống 2 KiB **không đồng nghĩa RSS của Redis giảm đúng 75%**. Cần so `MEMORY USAGE key` trên mẫu đại diện và số liệu toàn node, không chỉ so payload bytes.

Tương tự, bytes đo tại ứng dụng không bao gồm toàn bộ overhead TCP/TLS. Nếu mạng có TLS, retransmission hoặc connection churn, bytes trên NIC và latency còn khác mức đo `byte[].length`.

## 4. Các định dạng tuần tự hóa cần so sánh

| Định dạng | Ưu điểm có thể có | Chi phí và rủi ro cần kiểm tra |
| --- | --- | --- |
| **JSON UTF-8** (Jackson) | Dễ kiểm tra, đa ngôn ngữ, schema linh hoạt | Tên field lặp, parse/allocate, number/string handling |
| **CBOR / MessagePack** | Binary, thường bớt overhead text cho một số payload | Phụ thuộc cấu trúc dữ liệu, thư viện/codec; không tự là nhỏ nhất |
| **Protocol Buffers / Avro** | Schema rõ, có thể giảm bytes và CPU theo trường hợp | Schema evolution, mã sinh, tương thích writer/reader |
| **Java native serialization** | Có thể tích hợp với object Java tương thích | Cross-language kém, version/security/size/performance concerns |
| **Custom binary codec** | Tối ưu cho một contract cụ thể | Công sức bảo trì, versioning, lỗi decode, compatibility |

Không có một bảng xếp hạng hiệu năng bất biến giữa các định dạng. Dữ liệu nhiều string lặp lại khác với vector số, field tùy chọn, nested object hay payload đã có base64/image. Hãy đo đúng DTO và các version đang triển khai.

### 4.1. Không so mỗi kích thước file

Một format tạo bytes nhỏ hơn có thể tốn CPU encode hoặc decode nhiều hơn. Với cache mà GET/s cao gấp hàng trăm lần SET/s, **decode throughput và allocation trên đường đọc** có thể quan trọng hơn encode. Ngược lại, workload write-heavy có thể bị giới hạn bởi encode/compress trên đường ghi.

### 4.2. Schema evolution là một phần của chi phí

Giả sử ứng dụng mới đọc bytes cache do release cũ ghi. Đổi tên field, thay kiểu dữ liệu hoặc đổi Protobuf schema có thể làm decode fail hay trả nhầm giá trị. Chi phí vận hành không chỉ là CPU: cần contract version trong key hoặc envelope, chiến lược tương thích, kiểm thử rolling deployment và cách invalidation namespace cũ.

Không nên tùy tiện bật polymorphic deserialization không giới hạn từ payload không đáng tin. Dữ liệu lấy từ Redis được chia sẻ giữa các dịch vụ/phiên bản phải qua codec có danh sách kiểu/schema được kiểm soát.

## 5. Nén: giảm bytes nhưng trả giá CPU

Một số thuật toán cần benchmark:

- **LZ4 / Snappy:** thường được cân nhắc khi ưu tiên tốc độ nén/giải nén và CPU thấp, tùy cách sử dụng.
- **Zstandard (Zstd):** nhiều mức nén, có thể chọn điểm cân bằng ratio và tốc độ theo workload.
- **Gzip / Deflate:** phổ biến và dễ tích hợp nhưng các mức nén có thể tốn CPU hơn những codec ưu tiên tốc độ.

Không khẳng định “Zstd luôn nhanh hơn Gzip” hoặc “LZ4 luôn có ratio tốt nhất”. Kết quả phụ thuộc level, kích thước khối, dữ liệu đầu vào, bản build, CPU, dictionary và cách benchmark.

### 5.1. Dữ liệu nào có thể nén tốt?

| Loại value | Đặc điểm | Kỳ vọng thận trọng |
| --- | --- | --- |
| JSON lớn nhiều tên field và chuỗi lặp | Nhiều mẫu trùng | Có thể tiết kiệm đáng kể |
| Danh sách ID và DTO gần giống nhau | Cấu trúc lặp | Có thể có lợi, đo CPU encode/decode |
| Vài trăm byte | Header và CPU có tỷ trọng lớn | Nén có thể lỗ |
| JPEG/PNG/PDF đã nén | Ít redundancy thêm cho codec chung | Thường ít lợi ích, có thể phình |
| Bytes được mã hóa/ngẫu nhiên | Entropy cao | Hầu như không nén thêm được |
| Dữ liệu có nhiều trường số | Tùy binary representation | Có thể chọn serialization tối ưu trước khi nén |

Đừng chọn ngưỡng nén theo **số field** hay `String.length()`. Dùng kích thước thực của bytes đã serialize và thống kê độ nén của tập dữ liệu đại diện.

### 5.2. Ngưỡng nén

Một policy dễ hiểu:

~~~text
if rawBytes.length < compressionThreshold:
    store RAW
else:
    compressed = compress(rawBytes)
    if compressed.length + envelopeOverhead < rawBytes.length * minRatio:
        store COMPRESSED
    else:
        store RAW
~~~

`minRatio` ở đây là **ngưỡng tỉ lệ đầu ra so với đầu vào**, ví dụ `0,85` có nghĩa chỉ nhận nén nếu payload kết quả nhỏ hơn 85% raw, sau khi tính overhead. Đoạn mã giả không tránh được CPU đã tốn để **thử nén** rồi mới quyết định. Với workload lớn, có thể dùng policy dự đoán theo loại value/kích thước, hoặc nén thử có lấy mẫu, nhưng phải benchmark lại hiệu quả.

## 6. Khi nào nén cải thiện latency?

Giả sử một response từ Redis có payload thô 64 KiB và sau nén còn 16 KiB. Nếu đường truyền hiệu dụng chỉ cho phép **10 MiB/s**, thời gian truyền phần payload được ước tính:

~~~text
T_raw_payload  = 64 KiB / (10 MiB/s) = 6,25 ms
T_zip_payload  = 16 KiB / (10 MiB/s) = 1,5625 ms
T_saved_wire   ≈ 4,6875 ms
~~~

Nếu giải nén mất 0,6 ms và overhead codec khác tăng 0,3 ms trên GET, phần cải thiện lý tưởng từ **response payload** có thể khoảng `4,6875 - 0,6 - 0,3 = 3,7875 ms` trước các yếu tố khác. Đây là mô hình minh họa, **không phải số đo Redis thật**.

Khi request có RTT 0,5 ms và payload chỉ 100 bytes, tiết kiệm 40 bytes gần như không làm giảm RTT nhưng vẫn thêm bước decompress/allocate. Lúc đó nén có thể khiến latency **tăng**.

### 6.1. Phải tính đúng số lần trả chi phí

Một key cache-aside có thể được ghi một lần rồi đọc 100.000 lần:

~~~text
Write:  serialize + compress + Redis SET       (một lần nạp)
Read:   Redis GET + decompress + deserialize   (mỗi hit L2)
~~~

**Không cộng T_compress vào mọi Redis GET** nếu bytes đã được nén trước khi SET. Nhưng **T_decompress và T_deserialize** có thể xảy ra trên mỗi GET L2; nếu có Caffeine L1 giữ object, chỉ các lần L1 miss mới đi qua đường này.

### 6.2. Tính CPU cores theo QPS

Ví dụ giả định:

~~~text
Redis L2 GET rate:              10.000 hit/s
CPU time giải nén mỗi hit:      0,15 ms
CPU seconds cần mỗi giây:       10.000 * 0,00015 = 1,5 CPU-s/s
=> xấp xỉ 1,5 core ở mức bận 100% chỉ để giải nén
~~~

Đây là **nhu cầu CPU tính theo thời gian thực thi**, không phải cam kết số core thực tế: song song, contention, GC và giới hạn tốc độ CPU có thể làm yêu cầu tài nguyên khác. Nếu deserialize tốn thêm 0,12 ms mỗi hit, 10.000 hit/s còn tiêu thụ thêm `1,2 CPU-s/s` theo cùng giả định.

### 6.3. Read-heavy và write-heavy có điểm tối ưu khác nhau

Một value được ghi 200 lần/s nhưng đọc 10.000 lần/s:

- Encode/compress tính theo **200 writes/s**.
- GET/decompress/decode tính theo **10.000 hits/s**.
- Value được nén nhỏ hơn có thể giảm Redis RAM, egress và network.
- Nhưng nếu CPU tại app là tài nguyên khan hiếm, 10.000 lần giải nén/s có thể chi phí đáng kể.

Vì vậy benchmark **hai chiều** và sử dụng tỷ trọng read/write thực, không đo một lần nén đơn lẻ rồi chọn thuật toán.

## 7. Kết hợp serialization và compression có thể không cộng tuyến tính

Hai thao tác tương tác nhau:

~~~text
Java DTO
  ├── JSON UTF-8 -> gzip
  ├── JSON UTF-8 -> LZ4
  ├── Protobuf   -> gzip
  └── Protobuf   -> Zstd
~~~

Một binary format có thể nhỏ hơn JSON khi chưa nén, nhưng JSON chứa nhiều tên field lặp nên sau nén **khoảng cách kích thước có thể thu hẹp**. Ngược lại, format nhị phân đã loại nhiều dư thừa có thể ít tiết kiệm thêm khi nén. CPU cũng khác vì binary codec/JSON parser và các thuật toán nén có chi phí riêng.

### 7.1. Ma trận thí nghiệm tối thiểu

| Variant | Serialize | Compress | Đo riêng |
| --- | --- | --- | --- |
| A — baseline | JSON UTF-8 | Không | Encode/decode, size, Redis GET/SET |
| B | JSON UTF-8 | Gzip | Ratio, compress/decompress CPU, end-to-end |
| C | JSON UTF-8 | LZ4 hoặc Snappy | Size, CPU, p99 |
| D | JSON UTF-8 | Zstd mức cố định | Ratio/level, CPU, memory |
| E | Binary schema | Không | Size, encode/decode, compatibility |
| F | Binary schema | Thuật toán nén được chọn | Lợi ích gia tăng còn lại |

Không phải mọi hệ cần chạy đủ sáu phương án trong production. Có thể sàng lọc bằng benchmark offline rồi đem **hai hoặc ba phương án hợp lý** vào thử nghiệm end-to-end có giới hạn.

### 7.2. So sánh ở cùng điều kiện

Giữ cố định hardware, JVM flags, serializer config, connection pool, Redis topology, payload corpus, key distribution, TTL, tỉ lệ hit, mức concurrent requests và warm-up. Nếu chạy A trên JVM lạnh còn B trên JVM đã JIT tối ưu, kết quả không công bằng. Nên lặp lại nhiều đợt và báo độ phân tán, không chỉ một con số tốt nhất.

## 8. Đo bằng JMH: tách chi phí trong JVM

JMH thích hợp đo mã **serialize/deserialize và compress/decompress trong JVM** với warm-up, fork và phương pháp tránh nhiều lỗi benchmark phổ biến. Nó không thay thế thí nghiệm Redis qua mạng.

### 8.1. Chuẩn bị corpus trước phép đo

Chọn nhiều loại DTO:

~~~text
S1: 200–500 B, object nhỏ, tên/ID ngắn
S2: 2–8 KiB, JSON nested mức vừa
S3: 32–128 KiB, collection/list nhiều phần tử
S4: 256 KiB–1 MiB, payload lớn hiếm gặp
S5: bytes đã nén hoặc entropy cao
~~~

Đây là **những bucket để bắt đầu khảo sát**, không phải phân bố chuẩn của mọi ứng dụng. Tỉ lệ xuất hiện và key popularity phải lấy từ workload thực hoặc dữ liệu ẩn danh tương đương. Để benchmark có ích, giữ một tập payload cố định **ngoài vùng đo**, không tự tạo object đầu vào trong mỗi iteration nếu đang muốn đo serializer.

### 8.2. Ví dụ JMH tối giản

Giả sử `CourseProjection` là DTO của ứng dụng và `fixtures.course()` trả object cố định. Ví dụ mang tính cấu trúc, cần dependency JMH/Jackson và import thực tế:

~~~java
@State(Scope.Thread)
@BenchmarkMode(Mode.AverageTime)
@OutputTimeUnit(TimeUnit.MICROSECONDS)
@Warmup(iterations = 5)
@Measurement(iterations = 5)
@Fork(2)
public class CourseCodecBenchmark {
    ObjectMapper mapper;
    CourseProjection course;
    byte[] preSerializedJson;

    @Setup(Level.Trial)
    public void setup() throws Exception {
        mapper = new ObjectMapper();
        course = CourseFixtures.mediumCourse();
        preSerializedJson = mapper.writeValueAsBytes(course);
    }

    @Benchmark
    public byte[] encodeJson() throws Exception {
        return mapper.writeValueAsBytes(course);
    }

    @Benchmark
    public CourseProjection decodeJson() throws Exception {
        return mapper.readValue(
            preSerializedJson, CourseProjection.class);
    }
}
~~~

**Không lấy các thông số warm-up/fork làm mặc định bất biến**; hiệu chỉnh thời lượng và xem độ ổn định kết quả. Với phần decompress, chuẩn bị sẵn bytes đã nén ở `@Setup`; với compress, chuẩn bị bytes thô. Không đưa `Redis GET` hoặc network call vào JMH này rồi coi phép đo là end-to-end throughput/p99 ở production.

### 8.3. Tránh benchmark bị trình biên dịch tối ưu bỏ

Nếu giá trị kết quả không được sử dụng, JIT có thể loại bỏ phép tính hoặc thay đổi đường thực thi. JMH có hỗ trợ `Blackhole` hoặc return value để chống một số loại dead-code elimination. Tuy nhiên, chỉ “return value” không đảm bảo test mô phỏng đúng toàn bộ thực tế — hãy chú ý data setup, object reuse, cache warm-up và allocation.

### 8.4. Kết quả JMH nên ghi gì?

| Phép đo | Đơn vị | Tại sao |
| --- | --- | --- |
| Encode time | µs/op | Chi phí ghi cache |
| Decode time | µs/op | Chi phí đọc Redis hit |
| Compress/decompress time | µs/op | Chi phí nén theo từng chiều |
| Allocation | bytes/op | Áp lực heap/GC |
| Ops/s | operations/second | Capacity CPU |
| Raw/compressed bytes | bytes/value | Memory/network savings |

Số đo `µs/op` của JMH không phải latency p99 của API, vì API còn gồm network, Redis, thread pool, source fallback và sự tranh chấp tài nguyên.

## 9. Đo nén trực tiếp trên byte[] và bảo toàn dữ liệu

Đầu vào của compressor là **bytes đã serialize**, không phải object Java. Một benchmark có thể chuẩn bị:

~~~java
byte[] json = objectMapper.writeValueAsBytes(course);

byte[] gzip(byte[] raw) throws IOException {
    ByteArrayOutputStream buffer = new ByteArrayOutputStream();
    try (GZIPOutputStream stream = new GZIPOutputStream(buffer)) {
        stream.write(raw);
    }
    return buffer.toByteArray();
}
~~~

Với phương pháp đo công bằng:

1. Tính kích thước raw sau serialize.
2. Nén bằng codec/level đã chọn, tính kích thước output thực.
3. Giải nén lại, xác nhận bytes khớp input.
4. Deserialize bytes sau giải nén, so object theo contract.
5. Đo mỗi bước encode/compress/decompress/decode **riêng**.
6. Đo đường kết hợp vì allocation và memory copies có thể làm tổng khác cộng đơn giản.

Đừng chỉ test “nén rồi giải nén không báo lỗi”: hai codec có thể xử lý khác nhau với Unicode, null, schema version, buffer trống và payload corrupt. Để đo correctness, nên so trường có ý nghĩa nghiệp vụ và kiểm tra đầu vào biên.

### 9.1. Dùng định dạng envelope rõ ràng

Nếu một Redis namespace chứa cả value nén và không nén, reader phải biết **bytes được mã hóa theo cách nào**:

~~~text
Envelope (minh họa):
  magic / formatVersion
  serializerId
  compressionId (NONE / GZIP / LZ4 / ZSTD ...)
  sourceVersion
  logicalFreshnessDeadline
  payloadLength
  payloadBytes
~~~

Có thể serialize metadata ở header nhị phân hoặc cấu trúc hợp đồng khác. Đừng cố nhận biết Gzip bằng cách “thử decode rồi fallback” cho mọi request; vừa tốn CPU vừa khiến corruption bị hiểu sai. Reader phải từ chối version/codec không hỗ trợ theo chính sách, không mặc định diễn giải bytes lạ thành NOT_FOUND.

## 10. Đo chi phí truyền dữ liệu qua Redis

Một benchmark end-to-end cần chạy **Redis thật trong topology đại diện** (cùng host, cùng AZ, khác AZ hoặc qua TLS tùy triển khai). Đo từ ứng dụng bao trùm driver, connection pool, network và Redis.

### 10.1. Các mốc timing cần có

~~~mermaid
sequenceDiagram
    participant API as API / cache client
    participant Codec as Serializer / compressor
    participant Redis
    API->>Codec: Serialize + compress (SET)
    Codec-->>API: bytes + sizes
    API->>Redis: SET bytes + TTL
    Redis-->>API: OK
    API->>Redis: GET key
    Redis-->>API: bytes
    API->>Codec: Decompress + deserialize
    Codec-->>API: DTO
~~~

Đo riêng:

- `serialize_duration` và `compress_duration` trước SET.
- `redis_set_roundtrip_duration`, từ bắt đầu gửi lệnh tới nhận phản hồi.
- `redis_get_roundtrip_duration`, từ bắt đầu GET tới khi client nhận xong payload theo định nghĩa instrument.
- `decompress_duration` và `deserialize_duration` sau GET.
- `cache_read_total_duration` từ lúc ứng dụng vào cache layer tới lúc có DTO dùng được.

**Cẩn trọng double-count:** nếu Redis client đã giải mã value ngay trong `get()`, thời gian trả về của `get()` **đã gồm decode**, không được lại cộng lần đo decode như bước độc lập. Nên tạo boundary rõ ở byte API/codec hoặc instrument phù hợp.

### 10.2. RTT và throughput không cùng đại lượng

Một mô hình gần đúng:

~~~text
Network transfer time ≈ payloadBytes / effectiveBandwidth
Redis request time    ≈ RTT + transfer time + server/client overhead
~~~

Với payload nhỏ, RTT và queueing có thể chiếm phần lớn; với payload lớn và đường truyền hạn chế, transfer time có ý nghĩa hơn. Thêm **pipelining** hoặc multiplexing có thể giảm một số chi phí round trip per operation ở workload phù hợp, nhưng không xóa hoàn toàn chi phí bytes, CPU hay thứ tự/semantics của ứng dụng.

### 10.3. Cùng node Redis, khác vị trí triển khai

| Bối cảnh | Điều thường tác động |
| --- | --- |
| Redis cùng host | Loopback, CPU và IPC/network stack; RTT nhỏ |
| Redis cùng khu vực/AZ | Mạng nội bộ, NIC, congestion và RTT |
| Redis khác AZ | RTT/băng thông/egress tùy môi trường |
| Redis qua TLS | CPU encryption, handshake/connection reuse và framing |
| Redis cluster sharded | Routing, per-shard QPS, MOVED/ASK khi reshard |

Không suy p99 của kết nối cùng host sẽ đại diện cho production khác AZ. Nếu môi trường production có TLS thì benchmark cũng phải dùng TLS và reuse connection theo cách ứng dụng thật.

### 10.4. Kích thước key cũng tạo overhead

Key `course-public:v3:tenant=17:locale=vi:id=735` dài hơn `c:735`, nhưng key ngắn quá có thể thiếu namespace/tenant và gây sai dữ liệu. Đo overhead của key trong Redis và protocol, nhưng **không đánh đổi tính đúng đắn** để tiết kiệm vài byte. Có thể tối ưu naming/encoding nếu working set hàng chục triệu key và đã đo thấy nó đáng kể.

## 11. Spring Cache và Redis serializer

Spring Cache cho phép ứng dụng đọc/ghi theo tên cache qua `@Cacheable`, nhưng serializer của Redis phụ thuộc **RedisCacheConfiguration/CacheManager thật**. Không nên giả định mọi phiên bản Spring Boot tự dùng JSON theo ý mình.

### 11.1. Cấu hình serializer tường minh

Ví dụ minh họa Spring Data Redis:

~~~java
@Bean
RedisCacheConfiguration courseCacheConfiguration() {
    RedisSerializer<Object> valueSerializer =
        new GenericJackson2JsonRedisSerializer();

    return RedisCacheConfiguration.defaultCacheConfig()
        .serializeValuesWith(
            RedisSerializationContext.SerializationPair
                .fromSerializer(valueSerializer))
        .entryTtl(Duration.ofMinutes(2))
        .disableCachingNullValues();
}
~~~

Để config thực sự được dùng, ứng dụng phải **gắn nó vào RedisCacheManager** cho đúng cache name. Đoạn code không tự cấu hình toàn bộ manager. `GenericJackson2JsonRedisSerializer` là ví dụ dễ minh họa JSON nhưng dùng dynamic type metadata có thể có overhead và cần xem lại security/compatibility theo bản triển khai. Với contract ổn định, một serializer typed/schema-defined có thể phù hợp hơn.

### 11.2. Codec có nén tại ứng dụng

Một mô hình codec có thể làm:

~~~text
write(value):
    bytes = serialize(value)
    if shouldCompress(bytes):
        bytes = compress(bytes)
        format = COMPRESSED
    else:
        format = RAW
    return envelope(format, schemaVersion, sourceVersion, bytes)

read(envelopeBytes):
    envelope = parseHeaderWithSizeLimits(envelopeBytes)
    bytes = envelope.payload
    if envelope.format == COMPRESSED:
        bytes = decompressWithOutputLimit(bytes)
    return deserialize(bytes, envelope.schemaVersion)
~~~

Reader phải biết codec trước khi giải mã; không nén hai lần không chủ đích (ví dụ một lớp serializer nén, một gateway lại nén). Một số thư viện/provider có hook riêng để cấu hình `RedisSerializer`, `RedisCodec` hoặc decorator; phải kiểm tra đường dữ liệu thật để instrument đúng.

### 11.3. Caffeine L1 thay đổi bài toán

Nếu API có L1 Caffeine chứa DTO, mỗi request L1 hit bỏ qua Redis GET và quá trình decompress/deserialize. Khi đó lợi ích nén Redis chỉ xuất hiện trên **L1 misses, L2 hits** và đường ghi:

~~~text
R = 20.000 GET/s
L1 hit = 80%                 -> 16.000 local hits/s
L1 miss = 20%                -> 4.000 Redis GET candidates/s
L2 conditional hit = 75%     -> 3.000 Redis L2 hits/s
Source load ≈                -> 1.000 misses/s
~~~

Đừng nhân chi phí giải nén Redis với cả 20.000 GET/s nếu L1 đang phục vụ 80%. Với L1 giữ compressed bytes và giải nén mỗi hit, giả định lại khác: phải đo representation thật.

## 12. Cache hit rate, latency và tỷ lệ read/write

Xét hệ nhiều tầng:

- `h1`: xác suất L1 hit trên tất cả request.
- `h2`: xác suất L2 hit **có điều kiện sau L1 miss**.
- `R`: tổng số request GET/s.

~~~text
L2 GET/s          ≈ R * (1 - h1)
L2 successful hit ≈ R * (1 - h1) * h2
Source read/s     ≈ R * (1 - h1) * (1 - h2)
~~~

Các công thức áp dụng cho luồng đọc tuần tự đơn giản, chưa tính refresh nền, retries, negative cache, prewarm, failures, coalescing và ghi cache bổ sung.

### 12.1. Chi phí codec trên request thực

Nếu `D` là CPU giải nén+decode trung bình cho một Redis hit L2 và Caffeine L1 đang giữ DTO:

~~~text
CPU spent on Redis-hit decoding / second
  ≈ R * (1-h1) * h2 * D
~~~

Ví dụ `R=20.000`, `h1=0,80`, `h2=0,75`, `D=0,25 ms`:

~~~text
20.000 * 0,20 * 0,75 * 0,00025 = 0,75 CPU-s/s
~~~

Tức nhu cầu tương đương khoảng **0,75 core bận hoàn toàn** chỉ cho bước được tính, chưa gồm phần serializer/CPU khác và các yếu tố hiệu năng của JVM.

### 12.2. Nếu chỉ tối ưu bytes mà p99 vẫn tăng?

Khả năng gồm:

- Giải nén/deserialize tạo allocation làm GC hoặc CPU contention tăng.
- Payload thực tế nhỏ; RTT là chi phí chính.
- Compression level quá cao cho đường hot.
- Một số payload không nén tốt nhưng vẫn chịu CPU compress.
- Connection pool/Redis server đã nghẽn ở QPS hoặc lệnh, không phải bandwidth.
- Benchmark đo trung bình nhưng vài value lớn làm p99 xấu.

Do đó cần xem **p50/p95/p99 theo payload bucket** và theo đường L1/L2/source, không chỉ kết quả trung bình toàn endpoint.

## 13. Bài toán chi phí: CPU, RAM, mạng và tải nguồn

Một cấu hình cache tốt có thể khiến chi phí **chuyển từ Redis/mạng sang CPU ứng dụng**. Đánh giá:

| Khoản chi phí | Metric cần đo | Cách nén ảnh hưởng |
| --- | --- | --- |
| Redis memory | Used bytes, fragmentation, evictions | Payload nhỏ hơn, nhưng overhead không co tuyến tính |
| Network egress/ingress | Bytes/s theo đường Redis↔app | Giảm bytes payload khi nén hiệu quả |
| CPU ứng dụng | CPU-s/op, cores, utilization | Compress và decompress tăng CPU |
| Heap/GC | Allocated bytes/op, pause time | Codec có thể tạo buffer/copy mới |
| Redis QPS/latency | Commands/s, p95/p99 RTT | Ít bytes chưa chắc bớt số lệnh; network cải thiện tùy bottleneck |
| Database QPS | Source reads/s, pool wait | Cache miss/eviction nhiều có thể tăng tải |
| Dung lượng warm-up | Preload bytes/QPS, eviction | Value nhỏ hơn có thể chứa được nhiều key hữu ích |
| Độ mới dữ liệu | Stale age, sourceVersion lag | Codec không tự sửa stale/invalidation |

### 13.1. Ví dụ tính băng thông

Giả sử Redis trả 10.000 value/s, raw size mỗi value là 10 KiB:

~~~text
Raw traffic payload   = 10.000 * 10 KiB/s
                      = 100.000 KiB/s
                      ≈ 97,7 MiB/s

Nén còn 2 KiB/value:
Compressed payload    = 10.000 * 2 KiB/s
                      = 20.000 KiB/s
                      ≈ 19,5 MiB/s

Tiết kiệm lý tưởng    ≈ 78,1 MiB/s payload
~~~

Chưa tính protocol, TLS, traffic SET, replication và overhead retransmit. Nếu toàn cụm có nhiều shard/instance, cần đo network ở đúng chiều, tránh đếm nhầm cùng bytes tại NIC nguồn và đích thành chi phí độc lập.

### 13.2. Mô hình quyết định có ích hơn so một con số

~~~text
Net value of compression =
    savings in Redis memory / network capacity
    + possible reduction in wire latency
    - extra app CPU / GC / complexity
    - potential p95/p99 regressions
    - risks in codec/version migration
~~~

Các thành phần không cùng đơn vị tiền tệ; đây là khung quyết định. Nếu cần quy đổi thành chi phí vận hành, dùng giá/capacity của chính hạ tầng đang chạy, không lấy các mức phí chung để thay quyết định kỹ thuật.

## 14. Thiết kế benchmark end-to-end có kiểm soát

Một kế hoạch hữu ích gồm hai vòng:

**Vòng A — microbenchmark:** so thời gian encode/decode/compress/decompress và kích thước bytes trên tập DTO chuẩn.

**Vòng B — end-to-end:** load test API/Redis thật với traffic, concurrent users và topology đại diện để thấy p95/p99, throughput, Redis/DB QPS và CPU.

### 14.1. Phạm vi dữ liệu

Chọn tập value gồm:

~~~text
Tập A: metadata nhỏ (<1 KiB)              55% requests
Tập B: DTO vừa (1–16 KiB)                  30% requests
Tập C: list lớn (16–128 KiB)               14% requests
Tập D: payload >128 KiB                     1% requests
~~~

Đây là **phân bố giả định để minh họa**, không phải đề xuất sử dụng số liệu này cho mọi module. Hãy thay bằng thống kê đo được. Với các bucket, đo cả payload nhiều chuỗi lặp, nhiều số, nhiều null, chuỗi Unicode, dữ liệu có độ nén thấp và một số outlier cực lớn.

### 14.2. Kịch bản chạy phải cùng điều kiện

1. **Warm cache** với tập key cố định; đo Redis L2 hit thuần để so codec.
2. **Cold cache** với tỉ lệ miss cố định; quan sát source tải tăng, tránh stampede.
3. **Mixed hit/miss** gần production; có TTL và invalidation thực.
4. **Read-heavy / write-heavy** với tỷ lệ GET/SET giống workload mục tiêu.
5. **Small/medium/large** phân tầng để tránh trung bình che outlier.
6. **Concurrency sweep** từ tải thấp tới gần ngưỡng saturation, xác định “knee” của p99.
7. **Failure injection**: Redis timeout, replica lag, codec decode failure, value corrupt.
8. **Rolling deployment** hai phiên bản schema/codec cùng truy cập cache để thử compatibility.

Trong các vòng so sánh, reset keyspace hoặc dùng namespace benchmark riêng để tránh kết quả một variant bị ảnh hưởng bởi entry từ variant trước.

### 14.3. Báo cáo kết quả đủ dùng

| Cột báo cáo | Ý nghĩa |
| --- | --- |
| Scenario/variant | Codec, compression level, payload bucket |
| Raw bytes / stored bytes | Kích thước trước/sau nén |
| Reduction % | Giá trị tiết kiệm về bytes |
| Encode/decode µs/op | CPU path |
| Compress/decompress µs/op | CPU thêm do nén |
| Allocation bytes/op | Áp lực GC |
| L2 GET p50/p95/p99 | Latency mạng/Redis/driver theo định nghĩa |
| End-to-end API p50/p95/p99 | Trải nghiệm người dùng |
| Redis memory/evictions | Chi phí lưu trữ |
| Network MiB/s | Bytes thực đo tại đường kết nối |
| App CPU/GC | Chi phí bổ sung |
| Source QPS | Hiệu quả cache |
| Correctness/freshness failures | Sai version, schema, deadline, quyền |

Không công bố “variant B nhanh hơn 30%” chỉ từ một sample chạy một lần. Cần ghi thời lượng, warm-up, số lần lặp, khoảng biến thiên, môi trường và tải đồng thời.

## 15. Bẫy benchmark thường gặp

### 15.1. Không tách thời gian source read

Nếu so API lần đầu sau khi cache cold, biến động từ DB/replica có thể lớn hơn chênh lệch giữa serializer A và B. Tách hai thí nghiệm: **cache hits đã warm** để so codec, rồi **end-to-end mixed workload** để hiểu tác động thật.

### 15.2. Dùng dữ liệu quá dễ nén

Một JSON 100 KiB lặp đi lặp lại cùng một chuỗi có thể cho ratio vượt xa dữ liệu production. Chỉ benchmark payload `"aaaa..."` sẽ đánh lừa kết quả compression. Dùng corpus đại diện và báo **median cùng phân phối** raw/compressed sizes.

### 15.3. Đo cold JVM và JIT

JVM mới cần warm-up; class loading, JIT và GC có thể làm lần chạy đầu chậm. Nếu variant A chạy trước luôn, variant B có thể hưởng lợi từ môi trường đã ấm. Sử dụng fork, warm-up, thứ tự thử nghiệm hợp lý, chạy lặp và quan sát histogram.

### 15.4. Dùng cùng buffer khiến test khác production

Benchmark serialize cùng một object cố định có thể làm CPU caches hoạt động khác với thực tế; benchmark deserialize một byte array duy nhất có thể ít allocation khác do setup. Dùng **tập fixtures** có kích thước và biến thể đại diện, nhưng không trộn chi phí tạo fixture vào benchmark khi muốn đo codec.

### 15.5. Đo p99 không đúng

Microbenchmark JMH `AverageTime` cho thời gian trung bình một operation. Latency p99 end-to-end cần histogram/trace trên request thật ở mức concurrency và arrival pattern đã biết. Cần nói rõ `p99` đo **API**, **Redis RTT**, hay **decode**.

### 15.6. Không có giới hạn tuổi dữ liệu khi sao qua tầng

L2 nạp value 100 giây trước, L1 vừa lấy về và cấp TTL 60 giây mới: data có thể tồn tại 160 giây tại L1 nếu không có deadline logic. Điều này là **lỗi freshness policy**, không thể phát hiện chỉ từ benchmark throughput.

## 16. Tối ưu codec không được làm hỏng tính đúng đắn

Với cùng một cache key, tất cả reader phải hiểu:

- **Value format/serializer version:** JSON, binary, schema version.
- **Compression ID và level/mode tương ứng**, nếu cần.
- **TTL/hard freshness deadline**, không reset khi migrate bytes.
- **Source version/generation:** để chặn loader cũ ghi đè value mới sau invalidation.
- **Tenant/permission scope:** tránh chia sẻ dữ liệu sai phạm vi.

Một value compressed có thể nằm trong Redis nhiều phút qua rolling deployment; release mới phải đọc được value cũ hoặc dùng namespace mới, không “đoán codec” và trả kết quả sai.

### 16.1. Bảo vệ bộ giải nén

Giải nén bytes có thể tạo output rất lớn so với compressed input. Một payload corrupt hoặc không đáng tin có thể gây **memory exhaustion**. Đặt:

1. Giới hạn kích thước raw/result cho mỗi cache name.
2. Giới hạn output bytes khi decompress; không tin payloadLength khai báo một cách mù quáng.
3. Kiểm tra schema, serializerId, compressionId và checksum/integrity khi thiết kế yêu cầu.
4. Timeout và error handling: decode error là **cache corruption/error**, không phải object NOT_FOUND.
5. Invalidate entry lỗi theo chính sách rồi reload từ nguồn có thẩm quyền nếu an toàn, có giới hạn retry.

### 16.2. Nén và thông tin nhạy cảm

Khi nén dữ liệu có thể quan sát được độ dài và chứa chung thông tin bí mật với input do người gọi điều khiển, **kích thước sau nén có thể tạo kênh rò rỉ thông tin** trong một số mô hình tấn công. Không dùng compression một cách vô điều kiện cho các payload trộn secret với dữ liệu không tin cậy. Ngoài ra, mã hóa TLS bảo vệ dữ liệu trên đường truyền nhưng không thay kiểm soát quyền đọc Redis và không sửa lỗi cache key sai tenant.

### 16.3. Tính mới quan trọng hơn ratio

Nếu primary đã commit v43 nhưng một loader từ replica chậm ghi v42, dù value v42 được nén 90% vẫn là **cache sai**. Serializer/compression chỉ biến đổi biểu diễn; chúng không tạo consistency. Luồng cache cần kết hợp after-commit invalidation, sourceVersion/commit watermark, CAS/generation và deadline theo mức bảo đảm nghiệp vụ.

## 17. Vận hành với Redis Cluster và cache nhiều tầng

Nếu Redis Cluster chia key qua các hash slot, payload sau nén ảnh hưởng tới **bytes và memory per shard**, nhưng không tự thay đổi slot của key. Phân phối slot thường dựa trên **key**, không dựa trên compressed value.

Một shard có thể chứa ít key nhưng value lớn, chiếm RAM/network nhiều hơn các shard khác. Nén có thể giảm sự chênh lệch bytes nhưng **không chia hot key** thành nhiều node. Theo dõi per-shard:

~~~text
redis_memory_bytes
redis_used_memory_rss / fragmentation
cache_stored_bytes_by_bucket
redis_commands_per_second
redis_network_bytes_in/out
redis_rtt_p95/p99
redis_evictions / expired_keys
source_reads_on_redis_miss
~~~

Trong nhiều JVM, Caffeine L1 giữ DTO có thể loại bỏ rất nhiều Redis GET/decode. Do đó hiệu quả nén Redis phải được đánh giá **sau khi đo tỉ lệ L1 hit** và cùng với heap/GC cost của L1. Một hệ không nhất thiết cần cả L1 lẫn compression mạnh nếu latency và capacity đã đạt.

### 17.1. Nén có thể tác động cache admission và eviction

Value nhỏ hơn có thể giúp L2 chứa nhiều key hơn trước khi eviction, tăng hit ratio và giảm DB QPS. Nhưng chi phí decode tăng; nếu nén quá mạnh còn khiến CPU app thành bottleneck. Ngược lại, payload không nén ở L1 có thể tốn heap nhưng tránh decode mỗi local hit. Đây là đánh đổi **xuyên nhiều tầng**, không chỉ một bước codec.

## 18. Metrics tối thiểu cho dashboard

| Metric logic | Thẻ phân loại nên có | Mục đích |
| --- | --- | --- |
| `cache_codec_serialize_duration_seconds` | format, payload bucket, outcome | Đo encode |
| `cache_codec_deserialize_duration_seconds` | format, bucket, outcome | Đo decode |
| `cache_compress_duration_seconds` | algorithm, level, bucket | Đo CPU nén |
| `cache_decompress_duration_seconds` | algorithm, bucket, outcome | Đo CPU giải nén |
| `cache_payload_bytes` | raw/compressed, type, bucket | Đo size distribution |
| `cache_compression_reduction_ratio` | codec/payload type | Tối ưu threshold |
| `cache_codec_error_total` | format, reason | Phát hiện lỗi schema/corruption |
| `redis_cache_operation_duration_seconds` | GET/SET, hit/miss, shard | Đo Redis RTT/path |
| `redis_network_bytes` | direction, shard | Băng thông thực |
| `cache_hit_total` / `cache_miss_total` | L1/L2, cache name | Phân bổ request theo tầng |
| `cache_source_read_total` | source type, outcome | Lượt đọc DB |
| `cache_eviction_total` | L1/L2, reason | Áp lực memory |
| `cache_stale_response_total` | endpoint/policy | Đo giới hạn freshness |
| `api_request_duration_seconds` | endpoint, outcome | p95/p99 người dùng |

Đây là tên metric **minh họa**, có thể triển khai bằng Micrometer, OpenTelemetry hoặc công cụ giám sát hiện có. Không đưa `courseId`, userId, full cache key, token hay trace ID vào **metric label** vì cardinality cao. Với key nóng/outlier, dùng trace/log lấy mẫu và masking theo quyền.

### 18.1. Đồng hồ đo và ý nghĩa một span

Phải định nghĩa rõ:

~~~text
cache.read.total           = từ trước lookup đến khi có DTO dùng được
redis.get.network_and_io   = thời gian client gọi Redis theo API đã instrument
codec.deserialize          = chỉ vùng decode (không gồm Redis RTT)
codec.decompress           = chỉ vùng giải nén (không gồm decode)
~~~

Nếu Redis client gộp decode vào `get`, **span riêng có thể chồng nhau**, nên không cộng thẳng. Trên dashboard nên có đường waterfall/tracing hoặc metric riêng để xác định bottleneck.

## 19. Ma trận kiểm thử và tiêu chí quyết định

| Ca | Dàn dựng | Kết quả kỳ vọng |
| --- | --- | --- |
| JSON nhỏ | 200–500 B, dữ liệu không lặp nhiều | Không giả định nén có lợi; đo bytes/CPU/p99 |
| JSON lớn | 64–128 KiB, nhiều field lặp | Đo ratio và wire-latency benefit |
| Binary schema | Cùng DTO ở Protobuf/CBOR phù hợp | Đo encode/decode và bytes, kiểm tra schema |
| High entropy | Bytes nén sẵn hoặc gần ngẫu nhiên | Compression có thể làm lớn thêm, policy bỏ qua |
| Unicode | Nội dung tiếng Việt đa dạng | Bytes UTF-8, round-trip đúng ký tự |
| Null/optional fields | Có/không có nhiều field | Schema evolution không làm mất dữ liệu |
| Backward/forward version | Writer v2, reader v3 | Decode đúng hoặc fail rõ, không trả dữ liệu sai |
| Corrupt compressed bytes | Sửa/truncate payload Redis | Lỗi codec được phát hiện và xử lý có giới hạn |
| Decompression size limit | Payload có expansion quá mức | Không chiếm RAM vô hạn |
| Redis same-AZ vs cross-AZ | Topology thực tương đương production | Đo RTT, bandwidth, p99 |
| TLS on/off theo môi trường | Cùng workload/connection reuse | Ghi nhận overhead thực, không suy đoán |
| L1 hit | DTO còn trong Caffeine | Không phát sinh Redis roundtrip/deserialize |
| L2 hit | L1 miss, Redis có compressed value | Đo decompression/decode và fill L1 |
| Both tiers miss | Redis miss, nguồn phải load | Đo source QPS, serialize/compress và SET |
| Hot key TTL expiry | 100 request đồng thời miss | Loader được gộp, DB không stampede |
| Invalidation giữa encode và put | Writer commit v43, loader còn v42 | Conditional put/generation từ chối stale fill |
| Replica lag | Primary v43, replica v42 | Không publish v42 cho yêu cầu minVersion v43 |
| Negative cache | Source trả 0 dòng/timeout | Không cache timeout thành NOT_FOUND |
| Redis memory pressure | Nhiều key/payload lớn | Theo dõi eviction, hit rate, DB QPS |
| Compression CPU saturated | Concurrency tăng | p95/p99 và CPU core budget không vượt ngưỡng |

### 19.1. Tiêu chí chọn variant

Chọn một codec/nén khi nó chứng minh đồng thời:

1. **Correctness:** round-trip đúng, schema/version tương thích, không có stale hay sai quyền do cách lưu.
2. **Latency:** p95/p99 API không vượt SLO ở tải mục tiêu; có cải thiện khi mạng/RAM là bottleneck.
3. **Capacity:** tổng CPU, heap/GC, Redis memory và bandwidth trong ngân sách.
4. **Resilience:** codec errors, cache outages và oversized payload được xử lý an toàn.
5. **Operations:** cấu hình, quan sát, migration và rollback có thể thực hiện được.

Chênh lệch vài micro giây ở JMH không đủ để biện minh một thay đổi phức tạp nếu end-to-end không cải thiện hoặc rủi ro compatibility lớn.

## 20. Bài tập tình huống: tối ưu Redis cho nền tảng học trực tuyến

Một nền tảng học có 8 JVM Spring Boot, mỗi JVM dùng Caffeine L1 và dùng chung Redis L2. Khi request cần metadata khóa học:

- Tổng traffic: **20.000 GET/s**.
- L1 hit ratio: **80%** trên tổng request.
- L2 conditional hit ratio: **75%** trên các request L1 miss.
- Value JSON trung bình tại L2: **10 KiB**.
- Dùng codec nén thử nghiệm, JSON còn **2 KiB**.
- Giải nén mỗi L2 hit cần **0,15 ms CPU**; deserialize thêm **0,12 ms CPU** theo benchmark giả định.
- Redis SET sau khi load thành công chạy khoảng **200 lần/s** trong một phần workload benchmark; giả sử mỗi lần compress tốn **0,6 ms CPU**.
- Đường truyền được coi là bottleneck đáng kể; chưa có số đo p99 production.

**Câu hỏi:**

1. Tính Redis GET/s, L2 hit/s và source miss/s theo mô hình hai tầng.
2. Tính băng thông payload lý tưởng cho các L2 hit nếu JSON không nén và khi nén, bỏ qua overhead protocol/SET.
3. Tính nhu cầu CPU/s cho **giải nén + deserialize** 3.000 L2 hits/s và cho **compress** 200 SET/s.
4. Vì sao không nên nhân thời gian giải nén với cả 20.000 GET/s?
5. Nếu JSON nhỏ dưới 300 bytes có ratio 0,9 hoặc lớn hơn sau nén, nên đo và thay đổi policy ra sao?
6. Nêu ít nhất ba lý do p99 API có thể không cải thiện dù compressed bytes nhỏ hơn 80%.
7. Thiết kế benchmark JMH và end-to-end để quyết định có bật nén hay không.
8. Khi rollout schema/codec mới, phải bảo vệ cache key/version, data integrity và rollback thế nào?
9. Khi một loader đọc bản nguồn cũ và ghi lại value đã nén với TTL mới sau invalidation, cần bảo vệ điều gì?

### 20.1. Gợi ý lời giải

**1.** L1 hits = `20.000 × 0,80 = 16.000/s`. Redis GET/s ≈ `20.000 × 0,20 = 4.000/s`. Redis L2 hits ≈ `4.000 × 0,75 = 3.000/s`. Source misses ≈ `4.000 × 0,25 = 1.000/s`. Giả định không xét refresh/retry.

**2.** Chỉ tính L2 hit payload: raw `3.000 × 10 KiB = 30.000 KiB/s ≈ 29,3 MiB/s`; compressed `3.000 × 2 KiB = 6.000 KiB/s ≈ 5,86 MiB/s`. Tiết kiệm khoảng `23,4 MiB/s` payload đọc L2, chưa gồm source misses/SET/headers.

**3.** GET decode cost mỗi hit = `(0,15 + 0,12) ms = 0,27 ms`. Tại 3.000 L2 hits/s, tương đương `3.000 × 0,00027 = 0,81 CPU-s/s`. Compress 200 SET/s × 0,0006s = `0,12 CPU-s/s`. Cộng hai phần theo giả định là `0,93 CPU-s/s`, chưa tính encode, Redis, GC và source reads.

**4.** Caffeine L1 trả 16.000/s ở local và không đọc bytes Redis theo giả định lưu DTO; chỉ request tới L2 mới chạy decode Redis.

**5.** Tách payload bucket và đo raw/compressed size, encode/compress CPU, network và end-to-end p99; dùng threshold/skip nếu tiết kiệm bytes không bù overhead.

**6.** RTT/queueing chi phối, decompression/GC tăng, Redis driver bị giới hạn commands/s, payload thực nhỏ, vài outlier lớn, TLS overhead, source misses hoặc CPU saturated.

**7.** JMH đo serialize/decode/compress/decompress/alloc trên cùng corpus có warm-up, end-to-end đo p95/p99, Redis GET/SET, network bytes, CPU, DB QPS ở cùng hit ratio và concurrency. Giữ baseline, chạy lặp, báo độ biến thiên.

**8.** Dùng contract version/envelope định danh codec, rollout tương thích hoặc namespace mới, giới hạn decompress/corruption, test rolling deployment và có rollback strategy.

**9.** Cần sourceVersion/minVersion, generation và conditional put nguyên tử; nén không tự chặn stale fill. Giá trị sai nhưng nhỏ hơn vẫn là sai.

## 21. Checklist triển khai phép đo

~~~text
Value có bao nhiêu bytes UTF-8/binary trước và sau nén?
Payload corpus có đại diện nhỏ/vừa/lớn, entropy và Unicode không?
Đo separate encode, decode, compress, decompress và tổng đường đọc?
Codec/level có được ghi rõ trong báo cáo và cache envelope không?
Có kiểm tra round-trip, schema compatibility và checksum/limits?
Compression ratio và size reduction có được phân biệt không?
Những value nhỏ hoặc đã nén có được skip có chủ đích không?
Thời gian CPU/op và allocations/op có đo trên workload thật không?
JMH có warm-up/fork, fixtures, kết quả và sai số đủ rõ không?
Benchmark network có Redis thật, đúng topology, RTT, TLS và pool không?
Redis client có decode trong get() khiến span bị double-count không?
L1 Caffeine giữ object hay bytes, có phát sinh decode trên local hit không?
Tỉ lệ L1 hit/L2 conditional hit có được dùng đúng trong phép tính không?
Hit ratio và key distribution có giữ cố định khi so variant không?
Đã đo Redis memory thực, fragmentation và eviction thay vì raw size?
Đã đo bytes/s trên NIC/connection và chi phí Redis egress chưa?
Đã đo p50/p95/p99 API thay vì suy từ JMH AverageTime chưa?
Đã chạy concurrency sweep, hot key và cache outage chưa?
TTL/invalidation/cas/sourceVersion có được giữ đúng khi đổi codec không?
Value chuyển L2→L1 có giữ tuổi nguồn và hard cutoff không?
Giải nén có output-size limit, không biến codec error thành NOT_FOUND?
Schema version, compressionId và rolling deploy có tương thích không?
Metrics có cardinality hợp lý, tránh full key/userId làm label không?
Kết quả chọn variant có chứng minh cả latency, capacity, correctness?
Kế hoạch rollout/rollback có nêu namespace và cách xử lý bytes cũ không?
~~~

**Ghi nhớ:** **Serialization** biến object thành bytes, **compression** giảm bytes bằng cách dùng thêm CPU, còn **transfer** chịu RTT, băng thông và chi phí Redis/network. Ba phần chi phí thay đổi theo kích thước, entropy, tỉ lệ GET/SET, cấu hình Caffeine L1/Redis L2 và mức concurrency. Đừng chọn codec chỉ vì nén nhiều hoặc benchmark micro nhanh: hãy đo **bytes, CPU, allocation, p95/p99, Redis memory, network và tải nguồn** trên cùng workload; đồng thời giữ nguyên cache key, version, TTL, invalidation và tính đúng đắn của dữ liệu.
