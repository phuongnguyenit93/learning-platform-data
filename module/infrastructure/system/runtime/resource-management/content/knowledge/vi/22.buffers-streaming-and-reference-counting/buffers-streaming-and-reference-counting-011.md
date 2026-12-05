# Giới hạn dữ liệu sau giải nén và sau giải mã

Trong module **RUNTIME_RESOURCE_MANAGEMENT – Quản lý tài nguyên runtime**, người học quản lý CPU, heap và off-heap, thread, file, socket, connection pool và bộ đệm; kiểm soát vòng đời cấp phát, thu hồi, timeout và giới hạn tải; đồng thời theo dõi chỉ số JVM/container để xử lý nghẽn hoặc rò rỉ. Dữ liệu nhận từ mạng hoặc file có thể được nén, mã hóa, đóng gói hoặc tuần tự hóa. Kích thước byte trước xử lý không phản ánh lượng bộ nhớ và CPU cần sau khi giải nén, giải mã hoặc parse.

Một payload nén 2 MiB có thể mở rộng thành hàng trăm MiB; một chuỗi JSON nhỏ có thể tạo hàng triệu object; một ảnh có file size nhỏ có thể khai báo raster với hàng trăm triệu pixel. Nếu chỉ giới hạn kích thước đầu vào, ứng dụng vẫn có thể gặp decompression bomb, memory exhaustion, CPU exhaustion hoặc queue backlog. Cần đặt budget riêng cho từng giai đoạn: raw bytes, expanded bytes, decoded bytes, cấu trúc đã parse, số phần tử/object, CPU/time, concurrency và tổng bộ nhớ đang được giữ.

## 1. Kích thước đầu vào và kích thước sau xử lý

Một pipeline xử lý payload thường có dạng:

```text
Network / file
    |
    v
Raw bytes (compressed / encoded)
    |
    v
Decompression (gzip, zip, zstd, ...)
    |
    v
Expanded bytes
    |
    v
Decoding (Base64, charset, image codec, ...)
    |
    v
Decoded bytes / characters
    |
    v
Parsing / deserialization
    |
    v
Objects, collections, frames, pixels
    |
    v
Application processing
```

Mỗi bước có thể tăng kích thước hoặc số lượng đối tượng. Ví dụ:

- Gzip/ZIP giải nén byte stream thành dữ liệu lớn hơn nhiều.
- Base64 biến văn bản thành byte nhị phân; chuỗi đã giải mã có thể được materialize thành `byte[]`.
- UTF-8 bytes thành `String`/character data và parser token.
- JSON/XML/Protocol Buffers thành object graph, list, map, string và nested object.
- JPEG/PNG thành pixel raster; một ảnh nén nhỏ có thể cần hàng trăm MiB khi decode.
- Archive có thể chứa archive lồng nhau, làm chi phí nhân lên theo độ sâu.

Không có một `maxRequestBytes` duy nhất bảo vệ tất cả các giai đoạn. Cần giới hạn ở đúng điểm dữ liệu đã mở rộng hoặc đã decode.

## 2. Vì sao chỉ giới hạn compressed bytes là chưa đủ?

Giả sử server nhận một file gzip 1 MiB. Nếu tỷ lệ mở rộng là 300:1, dữ liệu sau giải nén xấp xỉ 300 MiB. Nếu ứng dụng tiếp tục parse thành object graph với overhead trung bình 2–5 lần byte payload, memory peak có thể vượt 600 MiB đến hơn 1 GiB tùy cấu trúc.

Các yếu tố làm tăng chi phí:

- Compression ratio cao.
- Dữ liệu lặp hoặc rất dễ nén.
- Parser tạo nhiều object nhỏ có object header/reference overhead.
- String, map/list và boxed primitive tốn bộ nhớ ngoài payload byte.
- Buffer copy giữa network, decompressor, decoder và parser.
- Nhiều request cùng xử lý song song.
- Queue giữ payload đã decode chờ downstream.

Do đó, giới hạn compressed bytes chỉ kiểm soát ingress. Nó không kiểm soát expanded bytes, decoded bytes hoặc object count.

## 3. Các budget cần có

Một request có thể cần nhiều giới hạn độc lập:

| Budget | Đo lường | Ví dụ kiểm soát |
|---|---|---|
| Raw input bytes | Byte nhận từ network/file | HTTP body limit, upload limit |
| Compressed bytes | Byte của representation nén | Giới hạn file/archive input |
| Expanded bytes | Byte sau decompression | Counting stream sau decompressor |
| Decoded bytes | Byte sau Base64 hoặc binary codec transform | Counting stream sau decoder |
| Character count | Số ký tự/code point sau charset decode theo contract | Giới hạn text field/document |
| Parser depth | Độ sâu nesting | JSON/XML parser constraints |
| Element/object count | Số node, entry, token hoặc item | Max array length, map entries, archive entries |
| Image dimensions | Pixel, frame, layer | Max width/height/pixels/frames |
| CPU/time | Thời gian xử lý và deadline | Timeout, worker isolation, cancellation |
| Concurrency | Số operation đang decode/decompress | Semaphore/bulkhead |
| Aggregate in-flight bytes | Tổng byte đang giữ trên toàn service | Byte-weighted admission control |

Các con số phải được chọn theo nghiệp vụ, heap/container limit và concurrency thực tế. Một giới hạn per-request hợp lý vẫn có thể làm hệ thống cạn bộ nhớ nếu hàng trăm request chạy cùng lúc.

## 4. Absolute limit và compression-ratio limit

Nên kết hợp hai loại giới hạn:

- **Absolute expanded limit:** tổng số byte sau giải nén không được vượt một giá trị cố định.
- **Expansion ratio limit:** tỷ lệ expanded bytes / compressed bytes không vượt ngưỡng cho phép.

Tỷ lệ có thể tính gần đúng:

\[
ratio = \frac{expandedBytes}{compressedBytes}
\]

Ví dụ compressed 1 MiB và expanded 100 MiB có ratio 100:1. Nhưng ratio thấp không có nghĩa payload an toàn: một file 500 MiB nén thành 400 MiB chỉ có ratio 1,25:1 nhưng vẫn có thể vượt memory/disk budget.

### Vì sao cần cả hai?

- Ratio limit chặn payload có mức mở rộng bất thường.
- Absolute limit chặn payload lớn dù ratio thấp.
- Per-entry limit chặn một entry đơn lẻ chiếm toàn bộ budget.
- Aggregate limit chặn nhiều entry/request cùng tiêu thụ budget.

Không chỉ dựa vào `ZipEntry.getSize()` hoặc `getCompressedSize()`: metadata có thể không biết trước (`-1`), thiếu, sai hoặc do input không tin cậy khai báo. Hãy đếm byte thực tế khi stream được đọc.

## 5. Đặt giới hạn tại đúng vị trí pipeline

Vị trí của byte counter quyết định dữ liệu nào đang được đo:

```text
raw source
  -> raw-byte counter
  -> decompressor
  -> expanded-byte counter
  -> decoder
  -> decoded-byte counter
  -> parser constraints
  -> object/element budget
```

Nếu đặt counter trước decompressor, nó chỉ đo compressed input. Nếu đặt sau decompressor, nó đo expanded output. Nếu có thêm Base64 hoặc image decoder, cần counter riêng sau bước đó. Đặt một counter ở cuối không giúp ngăn decompressor đã materialize một buffer khổng lồ ở bước trước.

### Kiểm tra trước khi cấp phát

Khi format có length prefix, khai báo kích thước hoặc dimension, kiểm tra giá trị trước khi cấp phát array/buffer. Ví dụ, kiểm tra `width * height` bằng phép nhân an toàn để tránh integer overflow. Sau đó vẫn đếm byte/pixel thực tế khi đọc vì metadata không phải nguồn tin cậy.

## 6. Streaming thay vì materialize toàn bộ

Không đọc payload không tin cậy vào một mảng lớn nếu có thể xử lý theo chunk. Streaming giúp giữ memory peak gần với kích thước buffer và state parser thay vì tổng kích thước payload.

```java
try (InputStream input = requestBody;
     OutputStream output = boundedTemporarySink()) {
    byte[] buffer = new byte[16 * 1024];
    int read;
    while ((read = input.read(buffer)) != -1) {
        output.write(buffer, 0, read);
    }
}
```

Ví dụ trên chỉ minh họa vòng lặp streaming; `boundedTemporarySink()` phải tự đếm byte, giới hạn disk usage và dọn file tạm khi lỗi/cancel. Buffer 16 KiB là giới hạn bộ nhớ cho mỗi lần copy, không phải giới hạn tổng payload.

### Streaming không tự động có nghĩa bounded

Một stream có thể vẫn tạo memory growth nếu:

- Consumer gom mọi chunk vào `ByteArrayOutputStream`.
- Producer submit từng chunk vào unbounded queue.
- Parser giữ toàn bộ object graph.
- Decompressor hoặc image decoder materialize toàn bộ output.
- Downstream chậm hơn upstream và không có backpressure.

Kiểm soát cả buffer, queue, parser và consumer. Với queue chứa payload có kích thước biến thiên, giới hạn theo tổng byte đang giữ thay vì chỉ giới hạn số message.

## 7. BoundedInputStream để đếm byte thực tế

Có thể bọc stream sau decompressor/decoder bằng một stream đếm byte và từ chối khi vượt budget:

```java
import java.io.FilterInputStream;
import java.io.IOException;
import java.io.InputStream;

final class BoundedInputStream extends FilterInputStream {
    private final long maxBytes;
    private long count;

    BoundedInputStream(InputStream input, long maxBytes) {
        super(input);
        if (maxBytes < 0) {
            throw new IllegalArgumentException("maxBytes must be non-negative");
        }
        this.maxBytes = maxBytes;
    }

    private void account(long bytes) throws IOException {
        if (bytes > maxBytes - count) {
            throw new IOException("Expanded data limit exceeded");
        }
        count += bytes;
    }

    @Override
    public int read() throws IOException {
        int value = in.read();
        if (value != -1) account(1);
        return value;
    }

    @Override
    public int read(byte[] buffer, int offset, int length) throws IOException {
        int read = in.read(buffer, offset, length);
        if (read > 0) account(read);
        return read;
    }

    @Override
    public long skip(long amount) throws IOException {
        if (amount <= 0) return 0;
        byte[] discard = new byte[(int) Math.min(8192, amount)];
        long skipped = 0;
        while (skipped < amount) {
            int read = read(discard, 0,
                (int) Math.min(discard.length, amount - skipped));
            if (read == -1) break;
            skipped += read;
        }
        return skipped;
    }

    @Override
    public boolean markSupported() {
        return false;
    }

    @Override
    public synchronized void reset() throws IOException {
        throw new IOException("mark/reset not supported");
    }

    long bytesRead() {
        return count;
    }
}
```

Đặt `BoundedInputStream` **sau** decompressor để đo expanded bytes:

```java
try (InputStream expanded = new BoundedInputStream(
        new GZIPInputStream(openUpload()), 64L * 1024 * 1024)) {
    parseStreaming(expanded);
}
```

Ví dụ giới hạn 64 MiB output; wrapper sở hữu toàn bộ stream chain và đóng `GZIPInputStream` cùng source khi kết thúc. Wrapper này đếm byte mà consumer đọc; decompressor có thể đã giải nén trước một chunk nội bộ nhỏ rồi mới trả cho wrapper. Vì vậy, chunk/buffer của decoder cũng cần được giới hạn và không được dùng API materialize toàn bộ. Nếu parser gọi `skip()`, override ở trên vẫn tính các byte bị bỏ qua. Parser cần đọc đến EOF hoặc kiểm tra không còn dữ liệu trailing; nếu dừng sau một object đầu tiên, phần còn lại chưa được đếm/kiểm tra.

## 8. Đo compressed bytes và expansion ratio

Để tính ratio, đặt một counter ở nguồn nén và một counter sau decompressor:

```text
source -> compressed counter -> GZIPInputStream
                              -> expanded counter -> parser
```

Tại thời điểm kiểm tra:

\[
ratio_{observed} = \frac{expandedBytesRead}{compressedBytesConsumed}
\]

Compressed counter cần đo byte thực sự được đọc từ source, không dùng `Content-Length` làm mẫu số duy nhất. Với buffering, source có thể đã đọc trước một phần dữ liệu chưa được decompressor tiêu thụ; ratio tức thời có thể dao động. Chỉ tính ratio khi `compressedBytesConsumed > 0`; có thể áp ratio sau khi đã có một lượng compressed bytes tối thiểu, đồng thời absolute expanded limit luôn có hiệu lực từ byte đầu tiên.

Khi stream kết thúc, kiểm tra tổng ratio cuối cùng nếu policy yêu cầu. Không đợi tới cuối mới áp absolute limit; lúc đó ứng dụng có thể đã tiêu thụ quá nhiều memory/CPU.

## 9. Gzip và HTTP Content-Encoding

HTTP response/request có thể dùng `Content-Encoding: gzip`, `br`, `zstd` hoặc encoding khác tùy client/server. `Content-Length` thường mô tả kích thước representation truyền đi theo message semantics; nếu middleware/client tự giải nén, số byte application đọc có thể lớn hơn nhiều.

Điểm cần xác minh:

- Thành phần nào thực hiện decompression: proxy, HTTP client, framework middleware hay code ứng dụng?
- Body handler nhận compressed bytes hay expanded bytes?
- Giới hạn body được áp trước hay sau decompression?
- Có thể tắt automatic decompression hoặc đặt decompressed-body limit không?
- Có giới hạn số content-encoding layer và thứ tự decode không?

Không giả định một HTTP client luôn tự giải nén. Hành vi phụ thuộc client/framework và cấu hình `Accept-Encoding`. Nếu thư viện tự động giải nén, phải tìm điểm đặt limit trên body sau decode hoặc dùng custom body subscriber/streaming handler.

### Không tin Content-Length

Body có thể dùng chunked transfer, HTTP/2 framing, thiếu Content-Length hoặc có header không đáng tin. Dù Content-Length có tồn tại, nó không phải expanded size. Đếm byte khi đọc là hàng rào thực tế.

## 10. ZIP archive: giới hạn từng entry và tổng archive

ZIP có thể chứa nhiều entry, directory và archive lồng nhau. Một file ZIP nhỏ có thể khai báo hoặc thực tế mở rộng thành dữ liệu rất lớn. Không chỉ kiểm tra tổng file ZIP; cần giới hạn:

- Compressed archive bytes.
- Tổng expanded bytes của tất cả entry.
- Expanded bytes cho mỗi entry.
- Số entry.
- Độ sâu archive lồng nhau.
- Đường dẫn/tên entry và tổng chiều dài path.
- Thời gian giải nén và CPU.
- Số file được tạo và tổng disk usage.

### Không dựa vào metadata entry

`ZipEntry.getSize()` và `getCompressedSize()` có thể là `-1` hoặc metadata không đáng tin. Đếm số byte thực tế trong khi đọc từng entry. Một entry rỗng hoặc metadata nhỏ không chứng minh output sẽ nhỏ.

### Ví dụ đếm bytes theo entry

```java
long totalExpanded = 0;
int entries = 0;
ZipEntry entry;
byte[] buffer = new byte[16 * 1024];

while ((entry = zipInput.getNextEntry()) != null) {
    if (++entries > MAX_ENTRIES) {
        throw new IOException("Too many archive entries");
    }

    long entryExpanded = 0;
    int read;
    while ((read = zipInput.read(buffer)) != -1) {
        if (read > MAX_ENTRY_BYTES - entryExpanded
                || read > MAX_ARCHIVE_EXPANDED_BYTES - totalExpanded) {
            throw new IOException("Archive expanded size limit exceeded");
        }
        entryExpanded += read;
        totalExpanded += read;
        writeEntryChunk(entry, buffer, read);
    }
    zipInput.closeEntry();
}
```

Đây là logic minh họa; `MAX_ENTRY_BYTES`, `MAX_ARCHIVE_EXPANDED_BYTES` và `MAX_ENTRIES` phải là giới hạn không âm được cấu hình theo workload. Các phép so sánh trước phép cộng giúp tránh overflow của counter `long`. Trong code thật, cần xử lý partial write, path traversal, symlink policy, duplicate entry, CRC/format errors và cleanup file đã tạo khi archive thất bại.

## 11. Archive lồng nhau và giới hạn độ sâu

Một entry bên trong ZIP có thể lại là ZIP, gzip hoặc archive format khác. Nếu xử lý đệ quy không giới hạn, tổng expansion có thể nhân qua từng tầng.

Đặt:

- `maxArchiveDepth`: độ sâu lồng nhau tối đa.
- `maxEntriesTotal`: tổng số entry trên toàn cây archive.
- `maxExpandedBytesTotal`: tổng byte sau mọi tầng giải nén.
- `maxExpandedBytesPerEntry`: giới hạn mỗi entry.
- `maxNestingCpuTime`: ngân sách thời gian xử lý archive.

Phải chia sẻ **cùng một aggregate budget** xuyên suốt đệ quy; nếu mỗi tầng tạo budget mới, archive lồng nhau có thể vượt giới hạn tổng. Với budget chống expansion work, có thể cộng output của từng tầng giải nén (kể cả bytes của archive con được tạo ra ở tầng ngoài và nội dung sau khi mở archive con); đây là cách tính bảo thủ vì cùng một nội dung trung gian có thể được tính ở nhiều stage. Đồng thời giữ per-stage/per-entry limit để biết stage nào vượt ngưỡng. Ví dụ depth 3 với mỗi tầng được phép 100 MiB không có nghĩa toàn pipeline chỉ dùng 100 MiB.

## 12. Base64 và các bước decode văn bản

Base64 biểu diễn dữ liệu nhị phân dưới dạng ký tự. Dữ liệu binary sau decode thường nhỏ hơn text Base64 khoảng 3/4, nhưng nếu ứng dụng materialize cả chuỗi input lẫn byte array output thì cả hai cùng tồn tại trong heap.

Ước lượng kích thước decoded từ Base64 hợp lệ:

\[
decodedBytes \approx 3 \times \frac{encodedChars}{4} - padding
\]

Đây chỉ là công thức ước lượng cho input Base64 hợp lệ; vẫn cần decoder kiểm tra cú pháp và đếm byte thực tế.

Java hỗ trợ streaming decoder:

```java
import java.io.InputStream;
import java.util.Base64;

try (InputStream bounded = new BoundedInputStream(
        Base64.getDecoder().wrap(encodedInput), MAX_DECODED_BYTES)) {
    parseBinaryPayload(bounded);
}
```

Đặt giới hạn sau Base64 decoder để đo byte nhị phân thực tế. Giới hạn encoded input trước đó vẫn cần thiết để tránh chuỗi Base64 khổng lồ. Nếu dùng `Base64.getDecoder().decode(String)`, API trả toàn bộ `byte[]`; hãy kiểm tra encoded length và ước lượng output trước khi gọi, rồi vẫn xác minh output length.

### Charset decoding

UTF-8 bytes chuyển thành character data; số byte và số ký tự không bằng nhau. Một Unicode code point có thể chiếm nhiều byte UTF-8 và Java `String.length()` đếm UTF-16 code unit, không phải số code point hay grapheme cluster. Nếu giới hạn theo ký tự hiển thị, cần định nghĩa rõ đơn vị. Giới hạn byte trước decode và giới hạn character/code point sau decode.

## 13. JSON/XML và giới hạn parser

Một JSON document có thể nhỏ nhưng tạo nhiều object do hàng triệu phần tử nhỏ, key lặp hoặc nested arrays/maps. Đặt các giới hạn:

- Tổng input bytes sau decompression.
- Max nesting depth.
- Max string length và number length.
- Max object properties và array elements.
- Max token count hoặc total nodes.
- Max parse duration/CPU và concurrency.

Ưu tiên streaming parser nếu không cần toàn bộ object graph. Ví dụ Jackson có các `StreamReadConstraints` trong các phiên bản hiện đại để giới hạn nesting depth, string length và number length; API cụ thể tùy version. Cần kiểm tra phiên bản thư viện đang dùng và cấu hình parser trước khi parse.

### XML entity expansion

XML parser có thể mở rộng entity hoặc tải external entity nếu cấu hình không an toàn. Tắt DTD/external entity khi use case không cần; giới hạn entity expansion, depth, element count và text length. Dùng parser secure processing và cấu hình theo tài liệu JAXP/provider. Chỉ giới hạn file bytes là chưa đủ để chống entity expansion hoặc external resource fetch.

Không bật external DTD/schema resolution cho input không tin cậy nếu không có allowlist/catalog và giới hạn network rõ ràng.

## 14. Image decoding và pixel budget

Kích thước file ảnh không cho biết memory raster. Một ảnh RGBA 10.000 × 10.000 pixel cần khoảng:

\[
10{,}000 \times 10{,}000 \times 4 \approx 400\ MB
\]

Đây là phần pixel data thô, chưa tính object/row overhead, color model, temporary buffer, mipmap hoặc nhiều frame. Một ảnh nén vài MiB vẫn có thể mở rộng thành raster hàng trăm MiB.

Giới hạn:

- Max width và max height.
- Max total pixels (`width × height`) bằng phép nhân an toàn.
- Max frame count cho GIF/APNG/animated formats.
- Max layers/pages nếu format hỗ trợ.
- Max decoded bytes và processing time.
- Max concurrent image decoders.

Kiểm tra tổng pixel bằng phép chia để tránh overflow:

```java
if (width <= 0 || height <= 0 || width > MAX_PIXELS / height) {
    throw new IOException("Image pixel budget exceeded");
}
```

Chỉ thực hiện phép chia sau khi xác nhận `height > 0`; kiểm tra width/height riêng trước khi dùng dimension để tính buffer.

Nếu dùng `ImageIO.read()` trực tiếp, API có thể materialize toàn bộ image. Với input không tin cậy, đọc metadata/dimensions qua `ImageReader` trước khi decode raster, kiểm tra budget, rồi mới đọc image. Metadata cũng cần được parse an toàn và decoder/provider cần được cập nhật. `MAX_PIXELS` trong ví dụ nên là `long` để phép chia được thực hiện theo miền `long`.

## 15. Serialization và object graph expansion

Một payload nhỏ có thể tạo object graph lớn do reference lặp, collection capacity, nested structure hoặc format có object references. Khi deserialize dữ liệu không tin cậy, giới hạn:

- Số object/reference.
- Độ sâu graph.
- Array length và collection size.
- Class/type allowlist.
- Tổng byte và CPU/time.

Tránh Java native serialization cho input không tin cậy nếu có lựa chọn format an toàn hơn. Nếu bắt buộc dùng, cấu hình `ObjectInputFilter` để giới hạn class, depth, references, array length và stream bytes theo policy. Kiểm tra filter có thực sự được gắn vào đúng `ObjectInputStream`.

Protobuf/Avro/CBOR và các format khác cũng cần giới hạn message bytes, nested depth, repeated field count và decoded string/bytes length. Một parser không tạo object vô hạn vẫn có thể tiêu thụ CPU lớn nếu xử lý cấu trúc pathological.

## 16. CPU budget và thời gian xử lý

Expanded bytes giới hạn memory nhưng không đảm bảo CPU bounded. Một payload có thể cần nhiều CPU cho decompression, regex, parsing, image transform hoặc validation dù output nhỏ.

Biện pháp:

- Deadline tổng cho toàn pipeline.
- Giới hạn CPU-intensive task concurrency.
- Tách decompression/parse khỏi event loop và request I/O thread.
- Dùng bounded executor queue và admission control.
- Cancel khi client disconnect hoặc deadline hết; xác minh decoder thực sự dừng.
- Có circuit breaker/rate limit theo tenant hoặc source.
- Giới hạn nesting/complexity để ngăn input pathological.

Timeout của caller không nhất thiết dừng native decompressor hoặc decoder đang chạy. Nếu thư viện không hỗ trợ interrupt, cần chạy trong worker isolation, giới hạn concurrency và chỉ release buffer/resource khi operation thực sự hoàn tất.

## 17. Tổng memory budget khi nhiều request chạy đồng thời

Một request có thể dùng memory ở nhiều stage:

\[
M_{request} \approx M_{raw} + M_{expanded} + M_{decoded} + M_{objects} + M_{queues}
\]

Với `C` request đồng thời:

\[
M_{inflight} \approx C \times M_{request}
\]

Đây là mô hình gần đúng. Một pipeline streaming có thể không giữ tất cả stage cùng lúc; pipeline có copy hoặc queue có thể giữ nhiều representation đồng thời. Hãy đo peak retained/allocated bytes trên workload thật.

### Giới hạn theo byte, không chỉ theo request count

Một semaphore cho phép 20 request decode đồng thời không bảo đảm an toàn nếu mỗi request có thể dùng 500 MiB. Dùng byte-weighted budget: request nhỏ tiêu thụ ít permit/byte quota, request lớn tiêu thụ nhiều; tổng in-flight expanded/decoded budget không vượt ngưỡng service.

Kết hợp per-request cap, per-tenant cap, global in-flight byte cap và concurrency cap. Tránh để một tenant gửi nhiều payload sát max limit chiếm hết memory của service.

## 18. Bounded queue và backpressure giữa các stage

Pipeline thường có producer network, decompressor, parser và consumer nghiệp vụ. Nếu producer nhanh hơn consumer, queue tích lũy buffer đã expanded/decoded.

Thiết kế:

- Bounded queue theo tổng bytes và số item.
- Pause upstream read khi queue gần đầy.
- Chỉ cấp buffer mới khi downstream có capacity.
- Trả buffer về pool/release sau khi consumer hoàn tất.
- Drop hoặc reject payload mới nếu budget đã hết.
- Đặt deadline cho queue wait; không giữ payload vô hạn.

Reactive Streams backpressure giúp downstream yêu cầu số phần tử có thể xử lý, nhưng một phần tử có thể rất lớn. Cần kết hợp demand count với max bytes per element và aggregate byte budget.

## 19. Buffer pooling và direct memory

Buffer pool giảm allocation churn nhưng có thể giữ memory đã cấp phát sau khi request kết thúc. Direct buffer và Netty pooled allocator có thể giữ arena/chunk để tái sử dụng; RSS có thể không giảm ngay khi buffer được release về pool.

Phân biệt:

- **Buffer logical ownership:** ai đang được phép đọc/ghi buffer?
- **Reference count:** còn bao nhiêu owner giữ buffer?
- **Capacity:** lượng memory backing đã cấp phát.
- **Pool retention:** memory được giữ để tái sử dụng sau khi logical buffer được release.
- **In-flight bytes:** payload đang được request/queue giữ thực sự.

`clear()` thường chỉ reset position/limit, không giải phóng backing memory. `ByteBuffer` direct không có API `close()` portable để release ngay; tránh phụ thuộc vào GC/cleaner cho lifecycle quan trọng. Dùng pool/allocator có contract rõ và theo dõi direct/native memory.

## 20. Netty ByteBuf reference counting

Netty `ByteBuf` dùng reference counting để quản lý buffer, đặc biệt pooled/direct buffer. Khi reference count về 0, buffer được release về allocator/pool hoặc giải phóng theo implementation.

Các thao tác quan trọng:

- `refCnt()`: xem reference count hiện tại.
- `retain()`: tăng reference count khi có thêm owner.
- `release()`: giảm reference count; mỗi ownership phải được release đúng một lần.
- `retainedSlice()`/`retainedDuplicate()`: tạo view có giữ thêm reference.
- `slice()`/`duplicate()`: tạo view chia sẻ memory nhưng không nhất thiết tăng reference count.
- `touch(hint)`: hỗ trợ leak tracking bằng cách ghi dấu nơi buffer được sử dụng.

Không giữ một `ByteBuf` sau khi owner hiện tại đã release. Không gọi `release()` nhiều hơn số reference đã retain/được cấp cho ownership của mình. Double release có thể gây `IllegalReferenceCountException` hoặc lỗi khó dự đoán; quên release gây direct memory leak.

### Ownership khi chuyển sang async task

Nếu handler nhận buffer và framework sẽ tự release sau callback, nhưng ứng dụng muốn dùng buffer trong task bất đồng bộ sau callback, cần retain trước khi chuyển ownership. Task mới phải release trong `finally` sau khi xử lý xong, kể cả khi exception/cancel.

```java
ByteBuf retained = message.retain();
try {
    executor.execute(() -> {
        try {
            process(retained);
        } finally {
            retained.release();
        }
    });
} catch (RejectedExecutionException rejected) {
    retained.release();
    throw rejected;
}
```

Ví dụ giả định caller hiện tại vẫn sở hữu reference gốc; `retain()` tạo thêm một reference cho task. Nếu executor từ chối, task chưa nhận ownership nên caller release reference vừa retain. Khi submit thành công, task release đúng một lần. Cần xử lý cả trường hợp task bị hủy trước khi chạy; executor/queue cancellation phải có cơ chế trả lại buffer cho owner hoặc task wrapper cleanup.

## 21. Auto-release handler và Netty pipeline

`SimpleChannelInboundHandler` mặc định thường tự release message sau khi `channelRead0()` hoàn tất (trừ khi cấu hình `autoRelease` khác). Nếu buffer cần tồn tại ngoài callback, phải `retain()` trước khi lưu/chuyển đi. Với `ChannelInboundHandlerAdapter`, ownership/release thường do handler tự quản lý theo contract.

Không áp dụng cùng một quy tắc cho mọi handler. Xác định rõ:

- Framework có auto-release message không?
- Handler nào nhận ownership?
- Buffer có được chuyển tiếp bằng `fireChannelRead()` không?
- Có retain khi fan-out sang nhiều consumer không?
- Consumer nào chịu trách nhiệm release cuối cùng?

Khi fan-out một buffer cho `N` consumer độc lập, mỗi consumer cần reference/ownership hợp lệ và phải release khi xong. Không chia sẻ cùng buffer mutable giữa các consumer nếu không có synchronization/immutability contract.

## 22. Reference counting không thay thế byte budget

Một buffer có reference count đúng vẫn có thể giữ 500 MiB quá lâu. Reference counting trả lời “khi nào có thể release”, không trả lời “payload có được phép lớn đến vậy không”. Cần kết hợp:

- Max buffer capacity và max message bytes.
- Expanded/decoded byte limits.
- Max retained buffers và aggregate in-flight bytes.
- Queue byte budget.
- Retain duration/operation deadline.
- Leak detection và ownership audit.

Ngược lại, byte limit không ngăn memory leak nếu buffer dưới giới hạn được retain mãi. Hai cơ chế giải quyết hai vấn đề khác nhau.

## 23. Cleanup khi parse lỗi, timeout hoặc cancel

Mọi đường thoát cần cleanup:

- Đóng input/output stream và decompressor/decoder.
- Đóng archive entry và file handle.
- Xóa file tạm nếu operation không commit.
- Release `ByteBuf` theo ownership.
- Cancel task và không enqueue buffer sau khi deadline hết.
- Dọn parser state và temporary object reference.
- Trả semaphore/byte quota đúng một lần.
- Đóng/evict network resource nếu protocol state không còn an toàn để reuse.

Không release buffer chỉ vì caller timeout nếu worker vẫn đang đọc buffer. Owner thực tế chỉ release khi chắc chắn không còn consumer nào sử dụng. Với asynchronous cancellation, cần phân biệt cancel requested và task terminated.

## 24. Observability và leak detection

Theo dõi theo payload class, tenant tier và pipeline stage:

| Metric | Ý nghĩa |
|---|---|
| Raw bytes received | Kích thước ingress thực tế |
| Compressed bytes consumed | Byte nén đã đọc |
| Expanded bytes produced | Byte sau decompression |
| Decoded bytes/characters | Byte/ký tự sau decode |
| Expansion ratio | Tỷ lệ expanded/compressed |
| Parser tokens/depth/elements | Độ phức tạp cấu trúc |
| Image pixels/frames | Kích thước raster sau decode |
| Decompression/parse duration | CPU và elapsed time |
| In-flight decode count/bytes | Tải đang xử lý |
| Queue bytes and wait | Backpressure và backlog |
| Buffer allocation/retained bytes | Memory được cấp và giữ |
| ByteBuf refCnt/leak reports | Ownership/lifecycle bất thường |
| Direct/native memory and RSS | Memory ngoài heap |
| Limit rejection count/reason | Payload bị từ chối theo budget nào |

Không gắn metric label bằng filename, raw URL, user ID hoặc payload content tùy ý; cardinality và privacy có thể trở thành vấn đề. Ghi reason đã chuẩn hóa như `expanded_limit`, `ratio_limit`, `max_depth`, `pixel_limit`, `queue_bytes`.

### Netty leak detection

Netty có leak detector với các mức cấu hình khác nhau, chẳng hạn `SIMPLE`, `ADVANCED` và `PARANOID`. Mức chi tiết cao có overhead; thường dùng mức phù hợp ở production và bật chi tiết hơn trong staging/test hoặc khi điều tra. Leak detector là công cụ chẩn đoán, không thay thế ownership discipline và không bảo đảm bắt mọi lỗi trong mọi lần chạy.

## 25. Kiểm thử payload bất thường

Test nên bao gồm:

1. Payload nén hợp lệ ngay dưới và ngay trên expanded-byte limit.
2. Compression ratio cực cao nhưng compressed input nhỏ.
3. Payload lớn nhưng ratio thấp để xác minh absolute limit.
4. Gzip/ZIP bị truncate, CRC sai hoặc header hỏng.
5. ZIP nhiều entry, entry rất lớn và archive lồng nhau vượt depth.
6. ZIP metadata thiếu/sai so với byte thực tế.
7. Base64 sai padding, ký tự không hợp lệ và decoded output vượt limit.
8. UTF-8/UTF-16 input dài với nhiều code point và surrogate.
9. JSON array rất lớn, nested depth cao, string/number quá dài.
10. XML entity expansion/DTD/external entity bị chặn.
11. Ảnh dimensions/pixel/frame vượt budget dù file nhỏ.
12. Object graph nhiều reference/array và deserialization filter.
13. Consumer chậm làm queue byte budget đầy.
14. Cancel giữa decompression/parse và xác minh stream/temp file/buffer được cleanup.
15. Netty async handoff, executor rejection, exception và double release/leak scenarios.
16. Nhiều payload sát max limit chạy đồng thời để kiểm tra aggregate memory cap.

Test giới hạn cần xác minh byte count thực tế, peak heap/RSS, CPU, queue depth, ref count và số file/FD còn lại sau khi operation kết thúc.

## 26. Quy trình điều tra memory spike sau upload hoặc decode

1. Xác định raw input size, content type, content encoding và nguồn gửi.
2. Đo compressed bytes, expanded bytes và decoded bytes riêng.
3. Tính expansion ratio nhưng vẫn kiểm tra absolute limits.
4. Kiểm tra parser depth, element count, object count hoặc image pixel count.
5. Xem heap histogram/heap dump để tìm `byte[]`, `char[]`, `String`, collection và DTO tăng bất thường.
6. Kiểm tra direct/native memory, Netty allocator metrics và RSS.
7. Xem queue byte count và số request decode đồng thời.
8. Kiểm tra buffer copies, `ByteArrayOutputStream`, `readAllBytes()` và materializing API.
9. Kiểm tra `ByteBuf` retain/release, auto-release handler và leak detector report.
10. Kiểm tra timeout/cancel có dừng worker và cleanup thực sự không.
11. Áp per-request, per-tenant và global byte/concurrency caps; load test lại.

Không tăng `-Xmx` để che một payload expansion không giới hạn. Tăng heap chỉ thay đổi thời điểm lỗi; nếu ingress, concurrency hoặc object graph vẫn không bounded, hệ thống vẫn có thể cạn tài nguyên.

## 27. Những điểm cần ghi nhớ

- Raw/compressed bytes không đại diện cho kích thước sau giải nén, giải mã hoặc parse.
- Cần absolute expanded/decoded byte limit và expansion-ratio limit; ratio thấp vẫn có thể là payload quá lớn.
- Đặt counter sau từng transform để đo đúng representation; đếm byte thực tế khi stream đọc.
- Không tin Content-Length, archive metadata, declared dimensions hoặc length prefix từ input không tin cậy.
- Giới hạn ZIP theo entry, tổng bytes, entry count, nesting depth, path và disk usage.
- Base64, charset, JSON/XML, image và object deserialization cần giới hạn riêng theo bytes, characters, depth, elements, pixels hoặc references.
- Streaming giảm materialization nhưng vẫn cần bounded buffer, bounded queue và backpressure.
- CPU/time, concurrency và aggregate in-flight bytes cũng là budget; byte cap đơn lẻ chưa đủ.
- Reference counting quản lý thời điểm release; nó không thay thế payload-size limit.
- Với Netty, retain khi chuyển ownership qua async boundary và release đúng một lần ở mọi đường success/error/cancel/rejection.
- Close stream, decompressor, temp file và release buffer khi lỗi hoặc cancel; chỉ release khi không còn consumer.
- Theo dõi expanded bytes, decoded bytes, ratio, parser complexity, queue bytes, heap/RSS, direct memory và buffer leak.

Giới hạn dữ liệu sau giải nén và sau giải mã là một phần của quản lý tài nguyên runtime. Khi đặt budget ở từng stage, xử lý streaming có backpressure, giới hạn CPU/concurrency và quản lý ownership/reference count rõ ràng, ứng dụng có thể từ chối payload nguy hiểm trước khi chúng chiếm hết heap, direct memory, FD hoặc capacity xử lý.
