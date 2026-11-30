# Tác động của TLS tới truyền tệp, bộ đệm và hiệu năng

> **Chương:** TLS và bảo mật đường truyền  
> **Module:** `RUNTIME_NETWORK_ENGINE_NETTY` — xây dựng client/server mạng bất đồng bộ với Netty, nắm `EventLoop`, `Channel`, pipeline handler, codec, transport TCP/UDP, `ByteBuf`, reference counting, backpressure, TLS và kiểm thử `EmbeddedChannel`.  
> **Mục tiêu:** Hiểu TLS thay đổi đường đi dữ liệu, zero-copy, bộ đệm và CPU ra sao; triển khai Netty file streaming qua `SslHandler` đúng cách, giới hạn tài nguyên, đo hiệu năng và kiểm thử.  
> **Phạm vi:** TLS trên TCP, Java 11+, Netty 4.1.x. Kích thước chunk và bộ đệm được nêu là ví dụ thử nghiệm, không phải ngưỡng tối ưu cho mọi môi trường.

## 1. Bài toán: gửi tệp lớn qua TLS

Giả sử server cần trả một file 1 GiB. Trong TCP plaintext, hệ điều hành có thể hỗ trợ đường `sendfile` hoặc `FileChannel.transferTo` để giảm việc sao chép từ kernel sang user space. Nhưng khi bật TLS theo đường triển khai phổ biến, dữ liệu phải được **mã hóa thành TLS records trước khi ghi vào socket**.

~~~text
TCP plaintext (khi transport hỗ trợ):
  File / page cache → OS sendfile → TCP socket → network

TLS với SslHandler thông thường:
  File / page cache
       ↓
  File reader → bounded ByteBuf plaintext
       ↓
  SslHandler / SSLEngine encrypt thành TLS records
       ↓
  Encrypted buffers → TCP socket → network

Phía nhận:
  TCP encrypted bytes → SslHandler decrypt
       ↓
  Plaintext ByteBuf → application decoder → file sink
~~~

Điểm phải quan tâm không chỉ là “thêm mã hóa” mà gồm cả:

- File được đọc từng **khối bao nhiêu byte**?
- Buffers nào nằm trong ứng dụng, `ChunkedWriteHandler`, TLS engine, Netty transport, kernel?
- Zero-copy `FileRegion` còn phù hợp khi có `SslHandler` hay không?
- Client đọc chậm thì file reader có tiếp tục sinh chunks không?
- Write Future hoàn thành có đồng nghĩa client đã lưu file không?
- Handshake, encrypt/decrypt, copies và memory allocation thay đổi throughput/latency ra sao?
- Khi cancel hoặc timeout, ai giải phóng `FileChannel` và `ByteBuf`?

**TLS bảo vệ dữ liệu đang truyền**, không mặc định tăng tốc file I/O, không đảm bảo persistence ở recipient và không thay application-level framing.

### 1.1. TCP active khác TLS ready

~~~text
TCP connect → channelActive
       ↓
TLS handshake và xác minh certificate
       ↓
SslHandshakeCompletionEvent.SUCCESS
       ↓
Application có thể trao đổi plaintext qua SslHandler
       ↓
close_notify và đóng transport theo lifecycle
~~~

`channelActive` chưa chứng minh certificate đã được xác thực. Nếu ứng dụng cần gửi một file sau TLS authentication, chỉ bắt đầu sau khi handshake thành công, hoặc phải có cơ chế chờ TLS readiness đáng tin cậy.

### 1.2. TLS không làm thay đổi ý nghĩa application file size

Ví dụ file 1,048,576 bytes: HTTP `Content-Length` vẫn là `1048576` **plaintext body bytes**. TLS records mang thêm overhead trên wire nên tổng bytes TCP có thể lớn hơn. Không dùng số ciphertext bytes làm `Content-Length` hay file checksum.

## 2. Ba ranh giới khác nhau: file chunk, TLS record và TCP segment

| Đơn vị | Thành phần tạo | Ý nghĩa |
|---|---|---|
| File chunk | File reader/application | Một phần file được đọc trong một lượt |
| TLS record | `SslHandler` + `SSLEngine`/provider | Đóng gói, encrypt/authenticate dữ liệu |
| TCP segment/read chunk | TCP/kernel/NIC/transport | Vận chuyển byte stream, không giữ application message boundary |
| HTTP content | HTTP encoder/streaming API nếu dùng HTTP | Theo HTTP body framing |
| Toàn bộ file | Business protocol và file sink | Đối tượng cần nhận/kiểm tra hoàn chỉnh |

~~~text
Application reads:   [16 KiB A][16 KiB B]
TLS encrypts:        [record 1][record 2][record 3] ...
TCP socket reads:    [chunk X][chunk Y][chunk Z] ...
Receiver application reconstructs exactly one file by protocol.
~~~

Không cam kết một file chunk tương ứng một TLS record hay một socket `channelRead`. TLS giải mã ra **plaintext byte stream** chứ không phát “mỗi tệp một message”.

### 2.1. Kích thước record và overhead

TLS 1.2/1.3 có giới hạn cơ bản liên quan tới **16,384 bytes (2^14)** đối với plaintext record fragment, nhưng điều đó **không bắt buộc** ứng dụng phải đọc file từng 16 KiB. TLS provider có thể chia một application write lớn thành nhiều records.

Một TLS record ngoài header còn có overhead theo version/cipher: authentication tag, nonce/IV representation, inner content type và padding. Không lấy công thức cứng “payload + 5 bytes” để dự báo mọi cipher suite.

Một write 64 KiB có thể thành nhiều TLS records; một file chunk 4 KiB không bảo đảm tạo đúng một record ở mọi provider/flush policy. Phải benchmark qua implementation thật.

### 2.2. HTTP framing nằm bên trong TLS

~~~text
HTTP/1.1 response headers + body plaintext
       ↓
TLS encrypt
       ↓
TCP ciphertext
       ↓
TLS decrypt
       ↓
HTTP client phân tích Content-Length / chunked / response semantics
~~~

TLS không sửa lỗi `Content-Length` sai hoặc application framing chưa đầy đủ. Nếu file size thay đổi trong lúc đang truyền nhưng server đã gửi `Content-Length` cố định, body có thể bị ngắn/dài không hợp lệ. Với file có thể thay đổi, cần snapshot/versioning hoặc open file ổn định và kiểm soát thay đổi.

## 3. Zero-copy sendfile, DefaultFileRegion và đường TLS

### 3.1. Không TLS: FileRegion có thể hữu ích

Netty `DefaultFileRegion` biểu diễn một vùng của `FileChannel`. Trong TCP **plaintext**, khi kernel/transport hỗ trợ, đường gửi có thể tận dụng `sendfile`/`transferTo` và giảm sao chép.

~~~java
// Minh họa raw TCP plaintext, KHÔNG đặt qua SslHandler.
FileChannel file = FileChannel.open(path, StandardOpenOption.READ);
long bytes = file.size();

ctx.writeAndFlush(new DefaultFileRegion(file, 0, bytes));
// Cần đóng FileChannel theo completion/error/cancel;
// application protocol phải định nghĩa cách receiver biết file kết thúc.
~~~

“Zero-copy” không có nghĩa không có CPU, không có I/O hoặc không có copy ở bất cứ tầng nào. Độ lợi phụ thuộc OS, filesystem, kernel page cache, NIC và loại transport.

### 3.2. Khi bật TLS: không giả định FileRegion được encrypt tự động

`DefaultFileRegion` không phải một `ByteBuf` chứa plaintext sẵn để `SSLEngine` mã hóa. Với pipeline `SslHandler` thông thường, không nên ghi `FileRegion` như cách truyền file TLS mặc định; handler có thể không hỗ trợ outbound type này hoặc không tạo đường đi mong muốn.

~~~text
SAI khi giả định TLS tự dùng sendfile:
  DefaultFileRegion → SslHandler → socket

ĐÚNG cho Netty TLS phổ biến:
  ChunkedNioFile / ChunkedFile → ByteBuf/HttpContent chunks
       → SslHandler mã hóa → TCP socket
~~~

Các ngoại lệ như **kernel TLS (kTLS)**, hardware offload hay native provider chuyên biệt chỉ đáng dùng sau khi xác minh chính xác khả năng của OS, TLS stack, Netty transport và API. Không suy ra “OpenSSL được cài” tức mọi `DefaultFileRegion` sẽ có zero-copy TLS.

### 3.3. Bảng chọn hướng truyền tệp

| Điều kiện | Hướng chọn | Kiểm tra bắt buộc |
|---|---|---|
| TCP plaintext, file lớn | `DefaultFileRegion` nếu được transport hỗ trợ | Completion, đóng file, framing |
| TLS thông thường | `ChunkedNioFile` hoặc `ChunkedFile` + `ChunkedWriteHandler` | Chunk size, CPU, buffers, backpressure |
| File nhỏ, dữ liệu sẵn trong memory | `ByteBuf` có giới hạn | Không cấp phát vô hạn theo input |
| File lớn, nhiều slow clients | Streaming bounded chunks | Max connections, concurrent downloads, timeout |
| kTLS/native advanced | Chỉ với supported stack được xác minh | Provider/OS/transport version |
| Tệp nằm remote storage | Async/bounded reader kết hợp backpressure | Network-to-network buffering |

### 3.4. FileRegion không tự định nghĩa HTTP framing

Dù có zero-copy, raw TCP vẫn là byte stream. `FileRegion` không tự phát HTTP headers, `Content-Length` hay application checksum. Việc bảo toàn semantics phải do HTTP/application protocol đảm nhận.

## 4. Bộ đệm plaintext, ciphertext, direct memory và reference counting

Sơ đồ logic:

~~~mermaid
flowchart TD
    A["File channel / file cache"] --> B["Plaintext ByteBuf chunk"]
    B --> C["Application / ChunkedWriteHandler / pending writes"]
    C --> D["SslHandler + TLS provider"]
    D --> E["Encrypted ByteBuf / transport output"]
    E --> F["Kernel socket buffers và TCP"]
    F --> G["Peer SslHandler decrypt"]
    G --> H["HTTP codec / file sink"]
~~~

Mỗi tầng có thể allocate/copy/retain theo provider/phiên bản Netty khác nhau. Sơ đồ là mô hình phân tích, không phải bản đồ private buffer chính xác của mọi TLS engine.

### 4.1. Heap và direct buffers

- **Heap ByteBuf:** bytes ở Java heap, thuận tiện cho một số ứng dụng nhưng có thể cần copy khi native I/O hoặc crypto;
- **Direct ByteBuf:** off-heap, có thể hữu ích cho network/TLS provider nhưng chiếm direct/native memory;
- **Pooled ByteBufAllocator:** giảm allocations/GC bằng tái sử dụng vùng nhớ, đổi lại phải theo dõi pool và ownership;
- **TLS provider buffers:** handshake, encrypt/decrypt và record staging có thể tạo thêm overhead ngoài application ByteBuf.

Không có quy tắc phổ quát “direct luôn nhanh hơn heap” hoặc “mọi TLS ciphertext đều zero-copy”. So sánh bằng workload thật.

### 4.2. Tổng RSS có thể cao dù heap thấp

TLS server có thể chịu chi phí từ direct buffers, native TLS state, kernel socket buffers, page cache, file handles và application queues. Kiểm tra chỉ `Runtime.freeMemory()` không phản ánh đủ.

Theo dõi:

- JVM heap và non-heap, GC pauses;
- Netty pooled/direct allocator usage;
- Container RSS, native memory và `MaxDirectMemorySize` khi phù hợp;
- Outbound pending bytes trên Channels;
- Số TLS connections/handshakes;
- Open file descriptors và file I/O latency;
- OS socket buffer pressure và TCP retransmits.

### 4.3. Ownership rõ trên cả plaintext và ciphertext

Nếu `ChunkedInput` tạo một `ByteBuf` rồi bàn giao qua `ChunkedWriteHandler` và `SslHandler`, không được tùy tiện `release()` lại sau `write`. Outbound pipeline và chunked writer quản lý message ownership theo contract; custom producer vẫn phải cleanup khi chưa handoff hoặc task bị reject.

~~~java
ByteBuf plain = ctx.alloc().buffer(4096);
try {
    fillBoundedChunk(plain);
    ctx.writeAndFlush(plain);
    plain = null; // Ownership đã chuyển.
} finally {
    if (plain != null) {
        plain.release(); // Chỉ khi chưa bàn giao.
    }
}
~~~

Đây là minh họa, `fillBoundedChunk` phải là hàm ứng dụng được định nghĩa. Không dùng cùng một `ByteBuf` cho nhiều writes nếu không hiểu `retain()/duplicate()`, và không giữ content sau handler auto-release nếu chưa copy/retain.

### 4.4. ByteBuf leak khi cancel download

Download có thể bị hủy vì client đóng socket, write timeout hoặc quota. Những buffers đang chờ trong custom queue và leases chưa bàn giao **phải được release**. Nếu có `ChunkedInput`, bảo đảm close/cleanup khi hoàn tất hoặc khi writer/cancellation path dừng.

Không chỉ test đường download thành công; OOM thường xảy ra ở đường lỗi/reconnect chứ không phải happy path.

## 5. Kích thước chunk và chiến lược flush

Ví dụ một file **64 MiB** cần truyền:

| Chunk size | Số chunks ước tính | Đánh đổi |
|---|---:|---|
| 1 KiB | 65.536 | Rất nhiều lượt xử lý, headers/metadata và flush nếu ghi vụn |
| 4 KiB | 16.384 | Memory footprint một chunk nhỏ nhưng nhiều operations |
| 16 KiB | 4.096 | Điểm benchmark hợp lý thường thử với TLS |
| 32 KiB | 2.048 | Ít lượt đọc hơn, có thể thành nhiều TLS records |
| 64 KiB | 1.024 | Giảm per-chunk overhead, tăng peak memory một chunk |
| 1 MiB | 64 | Có thể gây burst memory, latency, pending-write pressure |

Bảng **không** nói số TLS records hoặc TCP segments. Kích thước chunk của application và kích thước TLS record là hai biến khác nhau.

### 5.1. Vì sao quá nhỏ thường tốn CPU?

~~~java
// Ví dụ cố tình SAI: flush theo từng byte.
for (byte b : payload) {
    ctx.writeAndFlush(
        Unpooled.wrappedBuffer(new byte[] {b}));
}
~~~

Mỗi operation có chi phí callback, queue, scheduling và có thể ảnh hưởng TLS wrapping, flush/syscall behavior. TLS implementation có thể coalesce một số dữ liệu, nhưng không nên dựa vào giả định đó để thiết kế tệp lớn.

### 5.2. Vì sao quá lớn cũng gây vấn đề?

Một `ByteBuf` 8 MiB có thể tạo pressure khi nhiều Channels cùng chờ encrypt/write; nếu có vài bản sao plaintext/ciphertext hoặc custom queue, memory tăng nhanh. Một handler đọc tệp đồng bộ 8 MiB trên EventLoop cũng giữ thread quá lâu, tăng tail latency cho các kết nối khác.

### 5.3. Chunk size 16 KiB không phải quy định

TLS record có giới hạn plaintext fragment riêng; không phải cứ ghi 16 KiB thì đúng một record và hiệu năng tốt nhất. Hãy benchmark 4, 16, 32, 64 KiB với kích thước file, disk, NIC, cipher, TLS provider và số connections thực tế.

### 5.4. Flush bao nhiêu lần?

Gom nhiều `write(...)` rồi `flush()` ở mốc hợp lý có thể giảm overhead, nhưng giữ quá nhiều unflushed data sẽ tăng latency và memory. Khi dùng `ChunkedWriteHandler`, nên để nó điều phối các chunks theo pipeline; không thêm vòng lặp ghi hết file và `writeAndFlush` liên tục trong business handler.

Một mục tiêu hợp lý là **bounded pending bytes**, không phải giảm flush bằng mọi giá.

## 6. Backpressure khi client đọc chậm

Một server có thể đọc file 500 MiB/s từ page cache trong khi client chỉ nhận 100 KiB/s. Nếu application tiếp tục cấp phát và enqueue `ByteBuf`, TLS encryption không tự dừng producer bên trên.

~~~text
File reader: 500 MiB/s
        ↓
Unbounded queue: memory tăng
        ↓
TLS encoder + outbound buffers
        ↓
Network/client: 100 KiB/s

Đúng hơn:
  bounded producer → ChunkedWriteHandler / writability
  → tạm dừng đọc file hoặc giới hạn in-flight khi slow consumer
~~~

### 6.1. Netty writability có nghĩa gì?

`Channel.isWritable()` thường phản ánh outbound pending bytes và watermarks. Nó là **tín hiệu áp lực bộ đệm local**, không phải guarantee client đã nhận hoặc lưu file. Ngưỡng `WriteBufferWaterMark` không tự từ chối mọi write tiếp theo; nếu producer không lắng nghe, queue vẫn có thể phình to.

~~~java
bootstrap.childOption(
    ChannelOption.WRITE_BUFFER_WATER_MARK,
    new WriteBufferWaterMark(32 * 1024, 64 * 1024));
~~~

Trong production, ngoài watermark cần giới hạn requests tải file, tổng memory per-connection/global, concurrency, deadlines, queue và chính sách drop/close khi overload.

### 6.2. ChunkedWriteHandler giúp ích nhưng không phải admission control

`ChunkedWriteHandler` nhận `ChunkedInput` và phát chunks theo khả năng xử lý của pipeline, tránh việc business handler tự đọc hết tệp trước rồi enqueue. Nó giúp hỗ trợ backpressure ở đường truyền chunked.

Nó **không tự giới hạn** số tệp đang mở, số Channels, RAM của ứng dụng hoặc total bytes ở những queue ngoài Netty. Một download đang chờ có thể giữ `FileChannel` khá lâu; deadline và cancel cleanup vẫn cần.

### 6.3. Không đợi isWritable bằng Thread.sleep

~~~java
// SAI trong callback EventLoop:
while (!ctx.channel().isWritable()) {
    Thread.sleep(10);
}
~~~

Đây là blocking loop làm mọi Channels dùng cùng EventLoop chậm đi. Thay bằng publisher/producer tạm dừng, sự kiện `channelWritabilityChanged`, chunked writer hoặc asynchronous coordination; không spin hoặc block I/O thread.

### 6.4. Chỉ cấp phát sau khi kiểm tra quota

Một download cần ít nhất:

- Max active connections;
- Max concurrent file downloads;
- Per-request max file size;
- Per-Channel pending response bytes;
- Per-user/tenant/global bandwidth quotas khi cần;
- Disk I/O concurrency;
- Maximum request header/body size;
- Deadline tải xuống và idle/write timeout;
- Cancellation dẫn tới đóng file và dọn state.

**Không nhầm `Content-Length` với reservation memory.** Server có thể gửi file 1 GiB bằng nhiều chunks 16 KiB mà không bao giờ giữ 1 GiB trong heap.

## 7. File I/O có thể block: offload khỏi EventLoop

Tên `ChunkedNioFile` không có nghĩa mọi lần đọc `FileChannel` đều non-blocking. FileChannel đọc trên file system địa phương hoặc network-mounted disk có thể chặn thread gọi; cùng lúc TLS encrypt/SSLEngine cũng tiêu tốn CPU.

### 7.1. Bốn lựa chọn

| Cách triển khai | Thuận lợi | Rủi ro/cần lưu ý |
|---|---|---|
| Đọc file bằng `Files.readAllBytes` | Code ngắn | Cấp phát gần toàn file, không hợp file lớn |
| `ChunkedNioFile` + `ChunkedWriteHandler` trên EventLoop | Code đơn giản | Disk reads có thể block EventLoop |
| Đăng ký file reader/chunked handler với `DefaultEventExecutorGroup` | Offload file operations khỏi socket EventLoop | Queue/pool phải bounded, cross-executor callbacks |
| `AsynchronousFileChannel` và explicit backpressure | Kiểm soát async đọc | Phức tạp về ordering, lifecycle và cancellation |

### 7.2. Gắn executor group cho handler có thể block

~~~java
EventExecutorGroup fileWorkers =
    new DefaultEventExecutorGroup(4);

// Trong mỗi ChannelInitializer:
pipeline.addLast(fileWorkers, "chunked",
    new ChunkedWriteHandler());
pipeline.addLast(fileWorkers, "download",
    new TlsFileDownloadHandler(file));
~~~

Vì outbound đi từ `download` về phía transport, đặt `ChunkedWriteHandler` **trước** handler business trong pipeline cho phép nó nhận `HttpChunkedInput` trước khi HTTP encoder và `SslHandler` mã hóa body.

Lưu ý: `DefaultEventExecutorGroup` có số worker threads hữu hạn nhưng điều đó **không** chứng minh task queue hay memory tự có giới hạn. Cần admission control ở bên ngoài/đầu handler. Nếu implementation/file IO vẫn block quá lâu, benchmark độ công bằng scheduling của file workers.

### 7.3. Pipeline TLS + HTTP file streaming

~~~text
NioSocketChannel
   │
   ├─ SslHandler                       (I/O event loop)
   ├─ HttpServerCodec                  (I/O event loop)
   ├─ HttpObjectAggregator             (I/O event loop)
   ├─ ChunkedWriteHandler              (file executor group)
   └─ TlsFileDownloadHandler           (file executor group)

Inbound:
  TLS decrypt → HTTP request decoder → FullHttpRequest → handler

Outbound:
  handler writes HttpResponse then HttpChunkedInput
  → ChunkedWriteHandler reads file in bounded chunks
  → HttpServerCodec serializes HTTP contents
  → SslHandler encrypts bytes
  → TCP
~~~

Trong ví dụ, tệp được cấu hình cố định; URI user không được biến thành đường dẫn file tùy ý. File access authorization, path normalization và symlink handling vẫn cần nếu xây production file server nhiều tài nguyên.

## 8. Phân biệt chunked producer và HTTP chunked encoding

`HttpChunkedInput` bọc một `ChunkedInput<ByteBuf>`, chẳng hạn `ChunkedNioFile`, để tạo các HTTP content objects. **Chunked producer trong Netty không đồng nghĩa HTTP `Transfer-Encoding: chunked`**.

Nếu file size đã biết và không thay đổi, có thể gửi:

~~~http
HTTP/1.1 200 OK
Content-Type: application/octet-stream
Content-Length: 1048576
Content-Disposition: attachment; filename="sample.bin"

[1048576 bytes HTTP body]
~~~

Dữ liệu HTTP body được phát thành nhiều chunks trong code nhưng client dựa trên `Content-Length` để biết độ dài. Với HTTP/1.1 transfer encoding kiểu `chunked`, wire format có extra chunk size markers và terminator, không nên tự bật đồng thời body `Content-Length` và `Transfer-Encoding: chunked` theo cấu hình mâu thuẫn.

### 8.1. Gửi file có Range là bài toán khác

HTTP Range/`206 Partial Content` cần `Content-Range`, offset chính xác, conditional headers, authorization và size/version consistency. Demo dưới đây chỉ trả file đầy đủ bằng `200 OK`. Request `Range` có thể được bỏ qua và trả full representation (với HTTP semantics phù hợp); không được tuyên bố hỗ trợ resume.

### 8.2. Content-Length không chứa TLS overhead

`Content-Length` là số HTTP representation bytes **trước TLS**. Đừng cộng TLS authentication tags, record headers hoặc padding vào length.

### 8.3. File consistency quan trọng khi tải lâu

Nếu file bị sửa/truncate trong quá trình đọc, số bytes gửi có thể khác header đã khai báo. Muốn tính chính xác, hãy dùng immutable published artifacts/snapshot, ngăn thay đổi sau publish hoặc có cơ chế versioning phù hợp. Cần kiểm tra bytes thực tế đã gửi so với expected size khi xác minh completion.

### 8.4. TLS integrity và checksum toàn file khác nhau

TLS record authentication giúp phát hiện sửa đổi ciphertext khi vận chuyển, nhưng không chứng minh file ở đích đúng phiên bản publish hoặc đã được ghi bền vững. Khi yêu cầu end-to-end file integrity, thêm checksum/SHA-256 hoặc signed manifest, đồng thời xét ứng dụng và storage lifecycle.

## 9. Một số nhầm lẫn dễ gây lỗi bảo mật hoặc hiệu năng

| Nhầm lẫn | Thực tế | Cách làm đúng |
|---|---|---|
| Bật TLS rồi vẫn zero-copy `DefaultFileRegion` mặc định | TLS engine thường cần plaintext chunks để encrypt | Chunked streaming, chỉ dùng kTLS chuyên biệt khi xác minh |
| Tất cả ByteBuf đều ở JVM heap | Netty/TLS có direct/native memory | Theo dõi pooled allocator, RSS và direct limits |
| Một file chunk = một TLS record | TLS provider có thể chia/gộp khác | Đừng dựa vào ranh giới record |
| TLS record = một HTTP content | TLS là bytes/framing bảo mật | Dùng HTTP codec và content framing riêng |
| `writeAndFlush` thành công = client đã lưu file | Future phản ánh local pipeline/I/O semantics | Client xác minh length/checksum/commit |
| `Channel.isWritable()` = client đọc nhanh | Chỉ là tín hiệu local buffered writes | Bounded producer/queue và timeout |
| `ChunkedNioFile` chắc chắn không block | FileChannel.read có thể block | Offload file I/O hoặc dùng async file reader |
| HTTP Content-Length phải tính theo ciphertext | Nó đo HTTP body bytes | Tính từ file representation size |
| ChunkedWriteHandler giới hạn mọi thứ | Chỉ trợ giúp chunked outbound handling | Admission/quota/global budgets |
| Tăng chunk lên 1 MiB luôn nhanh hơn | Có thể tăng latency/memory bursts | Benchmark đa cỡ |
| Tắt verify cert giúp đo TLS công bằng | Làm thay đổi security behavior và handshake trust | Dùng CA hợp lệ và hostname verification |
| Tắt TLS để cải thiện CPU ở production | Mất confidentiality/authentication | Đo, chọn cipher/provider/hardware rồi tối ưu |

## 10. Ví dụ: HTTPS file server với ChunkedNioFile

Ví dụ Java 11+, Netty 4.1.x. Server chỉ phục vụ **một file cấu hình sẵn**, tại `GET /download`, trả HTTP/1.1 `200 OK` và `Content-Length`; không lấy URI của user để dựng đường dẫn. Một connection phục vụ một download rồi đóng, nhằm dễ minh họa lifecycle. Đường file read được offload khỏi EventLoop.

~~~text
GET /download over TLS
  SslHandler decrypt → HttpServerCodec → HttpObjectAggregator
       → TlsFileDownloadHandler (open fixed file, validate size)
       → HttpResponse(Content-Length: file size)
       → HttpChunkedInput(ChunkedNioFile)
       → ChunkedWriteHandler → HttpServerCodec
       → SslHandler encrypt → TCP socket
~~~

### 10.1. Business handler có giới hạn và cleanup

~~~java
// TlsFileDownloadHandler.java
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.handler.codec.http.DefaultFullHttpResponse;
import io.netty.handler.codec.http.DefaultHttpResponse;
import io.netty.handler.codec.http.FullHttpRequest;
import io.netty.handler.codec.http.FullHttpResponse;
import io.netty.handler.codec.http.HttpChunkedInput;
import io.netty.handler.codec.http.HttpHeaderNames;
import io.netty.handler.codec.http.HttpHeaderValues;
import io.netty.handler.codec.http.HttpMethod;
import io.netty.handler.codec.http.HttpResponse;
import io.netty.handler.codec.http.HttpResponseStatus;
import io.netty.handler.codec.http.HttpUtil;
import io.netty.handler.codec.http.HttpVersion;
import io.netty.handler.stream.ChunkedNioFile;

import java.nio.channels.FileChannel;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

public final class TlsFileDownloadHandler
        extends SimpleChannelInboundHandler<FullHttpRequest> {

    private static final int CHUNK_BYTES = 16 * 1024;
    private static final long MAX_FILE_BYTES = 512L * 1024 * 1024;

    private final Path publishedFile;
    private boolean started;

    public TlsFileDownloadHandler(Path publishedFile) {
        this.publishedFile = publishedFile;
    }

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, FullHttpRequest req) {

        // Không interleave nhiều file responses trên cùng HTTP/1.1
        // connection; demo luôn trả Connection: close.
        if (started) {
            return;
        }
        started = true;

        if (!req.decoderResult().isSuccess()) {
            reject(ctx, HttpResponseStatus.BAD_REQUEST);
            return;
        }
        if (req.method() != HttpMethod.GET) {
            reject(ctx, HttpResponseStatus.METHOD_NOT_ALLOWED);
            return;
        }
        if (!"/download".equals(req.uri())) {
            reject(ctx, HttpResponseStatus.NOT_FOUND);
            return;
        }
        if (!Files.isRegularFile(publishedFile)) {
            reject(ctx, HttpResponseStatus.NOT_FOUND);
            return;
        }

        FileChannel file = null;
        HttpChunkedInput chunks = null;

        try {
            // File metadata/open/read có thể BLOCK: đăng ký handler
            // và ChunkedWriteHandler trên file executor group.
            file = FileChannel.open(
                publishedFile, StandardOpenOption.READ);
            long length = file.size();

            if (length < 0 || length > MAX_FILE_BYTES) {
                file.close();
                file = null;
                reject(ctx, HttpResponseStatus.REQUEST_ENTITY_TOO_LARGE);
                return;
            }

            // Chuẩn bị input trước khi gửi 200 response headers.
            chunks = new HttpChunkedInput(
                new ChunkedNioFile(file, 0, length, CHUNK_BYTES));

            HttpResponse response = new DefaultHttpResponse(
                HttpVersion.HTTP_1_1, HttpResponseStatus.OK);
            response.headers().set(
                HttpHeaderNames.CONTENT_TYPE,
                "application/octet-stream");
            response.headers().set(
                HttpHeaderNames.CONTENT_DISPOSITION,
                "attachment; filename=\"sample.bin\"");
            HttpUtil.setContentLength(response, length);
            HttpUtil.setKeepAlive(response, false);

            ctx.write(response)
                .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);

            // ChunkedWriteHandler nhận quyền sở hữu ChunkedInput.
            ChannelFuture transfer = ctx.writeAndFlush(chunks);
            chunks = null;
            file = null;

            transfer.addListener(future -> {
                if (!future.isSuccess()) {
                    // Production: metric/log có giới hạn, tránh lộ path.
                    System.err.println(
                        "File transfer error: " + future.cause());
                }
                // Future = local Netty transfer, KHÔNG phải remote
                // durable storage acknowledgment.
                ctx.close();
            });
        } catch (Exception failure) {
            try {
                if (chunks != null) {
                    chunks.close();
                } else if (file != null) {
                    file.close();
                }
            } catch (Exception cleanupError) {
                failure.addSuppressed(cleanupError);
            }

            // Nếu response headers đã queue, không được gửi
            // thêm HTTP 500 vào giữa body: đóng connection.
            ctx.close();
        }
    }

    private static void reject(
            ChannelHandlerContext ctx, HttpResponseStatus status) {
        FullHttpResponse res = new DefaultFullHttpResponse(
            HttpVersion.HTTP_1_1, status);
        HttpUtil.setContentLength(res, 0);
        res.headers().set(
            HttpHeaderNames.CONNECTION, HttpHeaderValues.CLOSE);
        ctx.writeAndFlush(res)
           .addListener(ChannelFutureListener.CLOSE);
    }

    @Override
    public void exceptionCaught(
            ChannelHandlerContext ctx, Throwable cause) {
        ctx.close();
    }
}
~~~

### 10.2. Vì sao không tạo response 500 khi file đọc lỗi giữa chừng?

Nếu client đã nhận HTTP `200 OK` và header `Content-Length: 1000000`, nhưng file lỗi ở byte 300000, server không thể nhét một HTTP `500` mới giữa body cũ. Điều đó phá framing. Phải fail/close transport để client phát hiện response chưa hoàn chỉnh, log/metric nguyên nhân và retry theo application policy nếu phù hợp.

### 10.3. Vì sao không dùng Files.readAllBytes?

`Files.readAllBytes` cấp phát gần kích thước toàn file và có thể block disk I/O; với file 512 MiB và 100 clients cùng tải, memory có thể vượt xa budget. `ChunkedNioFile` phát các chunks có giới hạn; chunked writer chỉ đọc tiếp theo khả năng outbound.

### 10.4. Ownership của input và FileChannel

Trước `writeAndFlush`, caller chịu trách nhiệm đóng `FileChannel`/`HttpChunkedInput` nếu chuẩn bị thất bại. Sau khi bàn giao, `ChunkedWriteHandler` quản lý chunks và cleanup input khi kết thúc/aborted theo contract. Không gọi `chunks.close()` ngay sau handoff và không `release()` lại buffers đã gửi.

Nếu dùng custom chunked producer, phải xử lý tất cả đường close, canceled future, timeout, handler removed và EventLoop shutdown. Test đặc biệt các đường lỗi thay vì chỉ happy path.

### 10.5. File có thể thay đổi trong lúc tải

Kích thước từ `file.size()` không tạo snapshot bất biến. Nếu file bị truncate hoặc sửa lúc đang stream, response `Content-Length` có thể sai hoặc nội dung không còn đúng revision. Production nên publish immutable files, versioned snapshots hoặc quản lý thay đổi/ETag theo contract.

## 11. ServerBootstrap: TLS mã hóa sau HTTP và chunked writer

~~~java
// TlsFileServerMain.java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.WriteBufferWaterMark;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.http.HttpObjectAggregator;
import io.netty.handler.codec.http.HttpServerCodec;
import io.netty.handler.ssl.SslContext;
import io.netty.handler.ssl.SslContextBuilder;
import io.netty.handler.ssl.SslHandler;
import io.netty.handler.ssl.SslProvider;
import io.netty.handler.stream.ChunkedWriteHandler;
import io.netty.util.concurrent.DefaultEventExecutorGroup;
import io.netty.util.concurrent.EventExecutorGroup;
import java.io.File;
import java.nio.file.Path;

public final class TlsFileServerMain {
    public static void main(String[] args) throws Exception {
        if (args.length != 3) {
            System.err.println("Usage: TlsFileServerMain "
                + "<server-cert.pem> <server-key.pem> <file>");
            return;
        }

        final Path fixedFile = Path.of(args[2]);
        final SslContext sslContext = SslContextBuilder
            .forServer(new File(args[0]), new File(args[1]))
            .sslProvider(SslProvider.JDK)
            .protocols("TLSv1.3", "TLSv1.2")
            .build();

        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup();
        EventExecutorGroup fileWorkers =
            new DefaultEventExecutorGroup(4);
        Channel listener = null;

        try {
            ServerBootstrap b = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .option(ChannelOption.SO_BACKLOG, 128)
                .childOption(ChannelOption.TCP_NODELAY, true)
                .childOption(ChannelOption.WRITE_BUFFER_WATER_MARK,
                    new WriteBufferWaterMark(32 * 1024, 64 * 1024))
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        // Một SslHandler mới cho mỗi TCP Channel.
                        SslHandler ssl =
                            sslContext.newHandler(ch.alloc());
                        ssl.setHandshakeTimeoutMillis(10_000);

                        ch.pipeline()
                            .addLast("tls", ssl)
                            .addLast("http",
                                new HttpServerCodec(4096, 8192, 8192))
                            .addLast("aggregate",
                                new HttpObjectAggregator(8192))
                            // Offload file metadata/read; không
                            // tạo một I/O thread riêng cho client.
                            .addLast(fileWorkers, "chunked",
                                new ChunkedWriteHandler())
                            .addLast(fileWorkers, "download",
                                new TlsFileDownloadHandler(fixedFile));
                    }
                });

            listener = b.bind("127.0.0.1", 9443)
                .sync().channel();
            System.out.println("GET https://localhost:9443/download");
            listener.closeFuture().sync();
        } finally {
            if (listener != null) {
                listener.close().syncUninterruptibly();
            }
            boss.shutdownGracefully().syncUninterruptibly();
            workers.shutdownGracefully().syncUninterruptibly();
            fileWorkers.shutdownGracefully().syncUninterruptibly();
        }
    }
}
~~~

### 11.1. Thứ tự outbound thực tế

~~~text
TlsFileDownloadHandler (file worker)
  → HttpChunkedInput / ChunkedWriteHandler (file worker)
  → HttpServerCodec (EventLoop) → HTTP bytes
  → SslHandler (EventLoop) → TLS ciphertext
  → NioSocketChannel / TCP
~~~

`ChunkedWriteHandler` phải nằm **trước** handler viết `HttpChunkedInput` trên outbound path (trong ví dụ, nó được add vào pipeline trước business handler), và `SslHandler` phải nằm ở đầu pipeline cho TLS connection.

### 11.2. Offload không tạo phép màu

`DefaultEventExecutorGroup` chỉ giúp tránh cho file read/handler block socket EventLoop, nhưng không tự biến `FileChannel.read` thành asynchronous storage I/O. Cần bounded admission, monitoring queue length và giới hạn open file handles; TLS encrypt vẫn tiêu tốn CPU trên đường I/O/TLS.

### 11.3. Security limits bổ sung cho production

Demo chỉ bind loopback và file path cố định. Server thật còn cần auth/authorization, path traversal/symlink protection khi user chọn file, request deadlines, per-user quotas, max concurrent downloads, immutable file snapshots, TLS configuration cập nhật và safe shutdown.

### 11.4. Timeout mỗi giai đoạn

`SslHandler.setHandshakeTimeoutMillis` chỉ giới hạn TLS handshake, không giới hạn thời gian truyền file. Cần thêm total download deadline, timeout không có tiến triển trong outbound, idle policy và cleanup khi người dùng hủy hoặc socket đóng.

## 12. TLS client nhận file theo HTTP contents, không gom toàn bộ vào RAM

Client tải từ `https://localhost:9443/download`, xác thực certificate bằng CA lab, so khớp `DNS:localhost`, và chỉ gửi GET **sau TLS handshake success**. Response được đọc từng `HttpContent`, ghi vào một `FileChannel` được mở trước; client kiểm tra tổng bytes chính xác bằng `Content-Length`.

**Không dùng `HttpObjectAggregator` trên client tải file lớn**, vì nó có thể gom toàn bộ body thành `FullHttpResponse` trước khi application nhận được nội dung.

### 12.1. TlsFileSinkHandler.java

~~~java
// TlsFileSinkHandler.java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.handler.codec.http.DefaultFullHttpRequest;
import io.netty.handler.codec.http.FullHttpRequest;
import io.netty.handler.codec.http.HttpContent;
import io.netty.handler.codec.http.HttpHeaderNames;
import io.netty.handler.codec.http.HttpHeaderValues;
import io.netty.handler.codec.http.HttpMethod;
import io.netty.handler.codec.http.HttpObject;
import io.netty.handler.codec.http.HttpResponse;
import io.netty.handler.codec.http.HttpResponseStatus;
import io.netty.handler.codec.http.HttpUtil;
import io.netty.handler.codec.http.HttpVersion;
import io.netty.handler.codec.http.LastHttpContent;
import io.netty.handler.ssl.SslHandshakeCompletionEvent;

import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.ClosedChannelException;
import java.nio.channels.FileChannel;
import java.util.concurrent.CompletableFuture;

public final class TlsFileSinkHandler
        extends SimpleChannelInboundHandler<HttpObject> {

    private static final long MAX_FILE_BYTES =
        512L * 1024 * 1024;

    private final FileChannel destination;
    private final CompletableFuture<Long> completed;

    private boolean headersSeen;
    private long expectedBytes = -1;
    private long receivedBytes;

    public TlsFileSinkHandler(
            FileChannel destination,
            CompletableFuture<Long> completed) {
        this.destination = destination;
        this.completed = completed;
    }

    @Override
    public void userEventTriggered(
            ChannelHandlerContext ctx, Object event)
            throws Exception {

        if (event instanceof SslHandshakeCompletionEvent) {
            SslHandshakeCompletionEvent handshake =
                (SslHandshakeCompletionEvent) event;

            if (!handshake.isSuccess()) {
                fail(ctx, handshake.cause());
                return;
            }

            // Chỉ gửi HTTP request sau khi server certificate
            // và hostname đã được xác minh bởi SSLEngine.
            FullHttpRequest get = new DefaultFullHttpRequest(
                HttpVersion.HTTP_1_1,
                HttpMethod.GET,
                "/download");

            get.headers().set(
                HttpHeaderNames.HOST, "localhost");
            get.headers().set(
                HttpHeaderNames.CONNECTION,
                HttpHeaderValues.CLOSE);

            ctx.writeAndFlush(get)
               .addListener((ChannelFutureListener) write -> {
                   if (!write.isSuccess()) {
                       fail(ctx, write.cause());
                   }
               });
        }

        super.userEventTriggered(ctx, event);
    }

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, HttpObject message) {

        try {
            // Một FullHttpResponse cũng triển khai HttpResponse
            // và LastHttpContent: xử lý cả hai nhánh khi cần.
            if (message instanceof HttpResponse) {
                HttpResponse response = (HttpResponse) message;

                if (headersSeen
                        || !response.decoderResult().isSuccess()
                        || response.status() != HttpResponseStatus.OK) {
                    fail(ctx, new IOException(
                        "Unexpected HTTP response"));
                    return;
                }

                long n = HttpUtil.getContentLength(response, -1);
                if (n < 0 || n > MAX_FILE_BYTES) {
                    fail(ctx, new IOException(
                        "Invalid/missing Content-Length"));
                    return;
                }

                headersSeen = true;
                expectedBytes = n;
            }

            if (message instanceof HttpContent) {
                if (!headersSeen || completed.isDone()) {
                    fail(ctx, new IOException(
                        "Content without valid headers"));
                    return;
                }

                ByteBuf content =
                    ((HttpContent) message).content();

                int bytes = content.readableBytes();
                if (bytes > expectedBytes - receivedBytes) {
                    fail(ctx, new IOException(
                        "Received more bytes than declared"));
                    return;
                }

                // Chỉ copy một content chunk, không giữ
                // toàn bộ file hoặc ByteBuf sau callback.
                ByteBuffer[] views = content.nioBuffers(
                    content.readerIndex(), bytes);

                for (ByteBuffer view : views) {
                    while (view.hasRemaining()) {
                        int written = destination.write(view);
                        if (written <= 0) {
                            throw new IOException(
                                "File sink made no progress");
                        }
                    }
                }
                receivedBytes += bytes;

                if (message instanceof LastHttpContent) {
                    if (receivedBytes != expectedBytes) {
                        fail(ctx, new IOException(
                            "Body shorter than Content-Length"));
                        return;
                    }

                    // Có thể tốn thời gian: handler này được
                    // đặt trên file worker executor, không EventLoop.
                    destination.force(true);
                    completed.complete(receivedBytes);
                    ctx.close();
                }
            }
        } catch (Exception failure) {
            fail(ctx, failure);
        }
    }

    private void fail(
            ChannelHandlerContext ctx, Throwable failure) {
        if (failure == null) {
            failure = new IOException("Unknown TLS/IO failure");
        }
        completed.completeExceptionally(failure);
        ctx.close();
    }

    @Override
    public void channelInactive(
            ChannelHandlerContext ctx) throws Exception {
        if (!completed.isDone()) {
            completed.completeExceptionally(
                new ClosedChannelException());
        }
        super.channelInactive(ctx);
    }

    @Override
    public void exceptionCaught(
            ChannelHandlerContext ctx, Throwable cause) {
        fail(ctx, cause);
    }
}
~~~

### 12.2. Vì sao dùng ByteBuf.nioBuffers?

`ByteBuf` có thể gồm nhiều vùng memory (composite ByteBuf), vì vậy `nioBuffers(readerIndex,length)` tạo các `ByteBuffer` views cần ghi; `FileChannel.write` có thể chỉ ghi một phần, nên lặp đến khi `view.hasRemaining()==false`.

Đây là **view**, không phải nguồn dữ liệu được giữ vĩnh viễn. Input `HttpContent` sẽ bị `SimpleChannelInboundHandler` auto-release sau callback; không được lưu các views hay ByteBuf vào worker queue bên ngoài mà không có ownership phù hợp.

### 12.3. Client có thể bị chặn nếu disk rất chậm

Handler được offload sang file executor group để `FileChannel.write`/`force` không block I/O EventLoop. Tuy nhiên demo **chưa có cơ chế demand-driven inbound reads hoàn chỉnh**: nếu network nhanh hơn disk, tasks/decoded chunks đang chờ executor có thể tăng.

Trong production cần giới hạn tổng bytes queued, điều khiển `AUTO_READ` hoặc consumer demand, dùng `channelReadComplete`/write completion để resume, và xử lý timeout/cancellation. Chỉ offload sang worker pool **không** tự đảm bảo bounded memory.

### 12.4. Vì sao không đánh dấu hoàn thành ở channelInactive?

Nếu socket đóng khi chỉ nhận 90% `Content-Length`, đó là download lỗi, không phải file hoàn chỉnh. Handler chỉ hoàn tất Future thành công khi thấy `LastHttpContent` **và** số bytes nhận đúng expected length. Nếu channelInactive tới trước, Future bị fail.

### 12.5. Content-Length không thay checksum toàn file

Một file đúng kích thước vẫn có thể sai phiên bản (ví dụ nội dung đã đổi). Nếu integrity của artifact quan trọng, client phải so sánh hash/signature với nguồn đáng tin hoặc dùng protocol có identity/revision verification.

## 13. Client Bootstrap: tin CA lab và kiểm tra hostname

~~~java
// TlsFileClientMain.java
import io.netty.bootstrap.Bootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioSocketChannel;
import io.netty.handler.codec.http.HttpClientCodec;
import io.netty.handler.ssl.SslContext;
import io.netty.handler.ssl.SslContextBuilder;
import io.netty.handler.ssl.SslHandler;
import io.netty.handler.ssl.SslProvider;
import io.netty.util.concurrent.DefaultEventExecutorGroup;
import io.netty.util.concurrent.EventExecutorGroup;

import javax.net.ssl.SSLParameters;
import java.io.File;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.TimeUnit;

public final class TlsFileClientMain {
    public static void main(String[] args) throws Exception {
        if (args.length != 2) {
            System.err.println("Usage: TlsFileClientMain "
                + "<trusted-ca.pem> <downloaded-file>");
            return;
        }

        // Trust CA được chỉ định, KHÔNG accept-all trust manager.
        final SslContext sslContext = SslContextBuilder
            .forClient()
            .sslProvider(SslProvider.JDK)
            .trustManager(new File(args[0]))
            .protocols("TLSv1.3", "TLSv1.2")
            .build();

        EventLoopGroup group = new NioEventLoopGroup(1);
        EventExecutorGroup fileWorkers =
            new DefaultEventExecutorGroup(2);
        CompletableFuture<Long> completed =
            new CompletableFuture<>();
        Channel channel = null;

        FileChannel destination = FileChannel.open(
            Path.of(args[1]),
            StandardOpenOption.CREATE,
            StandardOpenOption.TRUNCATE_EXISTING,
            StandardOpenOption.WRITE);

        try {
            Bootstrap b = new Bootstrap()
                .group(group)
                .channel(NioSocketChannel.class)
                .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 5000)
                .handler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        // TCP đi đến 127.0.0.1, danh tính TLS
                        // cần xác minh là SAN DNS:localhost.
                        SslHandler ssl = sslContext.newHandler(
                            ch.alloc(), "localhost", 9443);

                        SSLParameters params =
                            ssl.engine().getSSLParameters();
                        params.setEndpointIdentificationAlgorithm(
                            "HTTPS");
                        ssl.engine().setSSLParameters(params);

                        ssl.setHandshakeTimeoutMillis(10_000);

                        ch.pipeline()
                            .addLast("tls", ssl)
                            .addLast("http", new HttpClientCodec())
                            // Không HttpObjectAggregator cho file lớn.
                            .addLast(fileWorkers, "sink",
                                new TlsFileSinkHandler(
                                    destination, completed));
                    }
                });

            channel = b.connect("127.0.0.1", 9443)
                .sync().channel();

            // Main được chờ, EventLoop callback không sync/get.
            long bytes = completed.get(45, TimeUnit.SECONDS);
            System.out.println("Downloaded bytes: " + bytes);
        } finally {
            if (channel != null) {
                channel.close().syncUninterruptibly();
            }
            group.shutdownGracefully().syncUninterruptibly();
            fileWorkers.shutdownGracefully().syncUninterruptibly();
            destination.close();
        }
    }
}
~~~

### 13.1. Vì sao phải dùng DNS SAN localhost?

Server certificate lab cần được cấp cho `DNS:localhost` nếu client xác minh host `localhost`. TCP có thể kết nối loopback IP `127.0.0.1` nhưng identity kỳ vọng vẫn là tên `localhost`. Với production, xác minh hostname **thật của dịch vụ**, không thay `localhost` hoặc disable verification khi gặp lỗi cert.

### 13.2. Vì sao SSLParameters endpoint identification được bật?

`SslContextBuilder.forClient()` thiết lập trust validation theo cấu hình, nhưng không nên giả định mọi đường tạo `SSLEngine` tự bật đầy đủ hostname verification. Với JDK provider trong ví dụ, đặt `HTTPS` endpoint identification algorithm để so khớp danh tính peer certificate.

`SNI` và hostname verification là hai việc khác nhau: gửi SNI để server chọn certificate không có nghĩa client đã xác minh certificate đúng hostname.

### 13.3. Không dùng InsecureTrustManagerFactory cho benchmark

Nếu tắt certificate verification, benchmark không còn phản ánh chính sách bảo mật production. Dùng CA lab và SAN hợp lệ; kiểm tra TLS version, cipher suite và provider ở cả hai endpoints.

### 13.4. Timeouts trong demo

- 5 giây: TCP connect deadline;
- 10 giây: TLS handshake deadline;
- 45 giây: tổng thời gian demo chờ download response;
- Chưa có chính sách write-progress timeout, inbound disk-demand budget, retry và global quota production.

Đừng hiểu `CompletableFuture.get` của main như application-level deadline đầy đủ. Khi hết hạn cần đóng Channel, dọn FileChannel/queue và xử lý partial file (xóa/đổi tên atomically sau checksum nếu có).

## 14. Kiểm thử handler bằng EmbeddedChannel

`EmbeddedChannel` giúp test HTTP framing và file streaming logic mà không cần mở socket thật. Nhưng **không chứng minh** certificate/hostname verification, TLS record encryption, cipher negotiation hoặc network bandwidth. Vì vậy test được chia thành:

- Pipeline business HTTP file server **không chứa SslHandler** để kiểm tra chunked output và ownership;
- Client file sink nhận `HttpObject` trực tiếp để kiểm tra byte accounting;
- User event giả lập `SslHandshakeCompletionEvent` chỉ kiểm tra readiness logic;
- Integration test riêng với **TLS engine thật, CA thật và socket thật**.

### 14.1. Test HTTP file server trả đủ body

~~~java
// TlsFileDownloadHandlerTest.java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.http.HttpObjectAggregator;
import io.netty.handler.codec.http.HttpServerCodec;
import io.netty.handler.stream.ChunkedWriteHandler;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

import static org.junit.jupiter.api.Assertions.*;

final class TlsFileDownloadHandlerTest {
    private static String readHttpResponseBytes(
            EmbeddedChannel server) {
        ByteBuf all = Unpooled.buffer();
        try {
            Object next;
            while ((next = server.readOutbound()) != null) {
                assertTrue(next instanceof ByteBuf,
                    "Expected serialized HTTP ByteBuf");
                ByteBuf chunk = (ByteBuf) next;
                try {
                    all.writeBytes(
                        chunk, chunk.readerIndex(),
                        chunk.readableBytes());
                } finally {
                    chunk.release();
                }
            }
            return all.toString(StandardCharsets.ISO_8859_1);
        } finally {
            all.release();
        }
    }

    private static void sendGet(
            EmbeddedChannel server, String path) {
        String request = "GET " + path + " HTTP/1.1\r\n"
            + "Host: localhost\r\n"
            + "\r\n";

        server.writeInbound(Unpooled.copiedBuffer(
            request, StandardCharsets.US_ASCII));
        server.runPendingTasks();
    }

    @Test
    void sendsFileInHttpResponseWithExactLength()
            throws Exception {
        Path file = Files.createTempFile("netty-tls-file", ".bin");
        Files.write(file,
            "ABCDEF".getBytes(StandardCharsets.US_ASCII));

        EmbeddedChannel server = new EmbeddedChannel(
            new HttpServerCodec(),
            new HttpObjectAggregator(8192),
            new ChunkedWriteHandler(),
            new TlsFileDownloadHandler(file));

        try {
            sendGet(server, "/download");

            String response = readHttpResponseBytes(server);
            assertTrue(response.startsWith("HTTP/1.1 200 OK\r\n"));
            assertTrue(response.toLowerCase()
                .contains("content-length: 6"));
            assertTrue(response.endsWith("\r\n\r\nABCDEF"));
        } finally {
            server.finishAndReleaseAll();
            Files.deleteIfExists(file);
        }
    }

    @Test
    void unknownPathReturns404BeforeStreaming()
            throws Exception {
        Path file = Files.createTempFile("netty-tls-file", ".bin");
        EmbeddedChannel server = new EmbeddedChannel(
            new HttpServerCodec(),
            new HttpObjectAggregator(8192),
            new ChunkedWriteHandler(),
            new TlsFileDownloadHandler(file));

        try {
            sendGet(server, "/does-not-exist");
            String response = readHttpResponseBytes(server);
            assertTrue(response.startsWith(
                "HTTP/1.1 404 Not Found\r\n"));
            assertTrue(response.toLowerCase()
                .contains("content-length: 0"));
        } finally {
            server.finishAndReleaseAll();
            Files.deleteIfExists(file);
        }
    }

    @Test
    void emptyFileCanProduceZeroLengthBody()
            throws Exception {
        Path file = Files.createTempFile("netty-tls-file", ".bin");
        EmbeddedChannel server = new EmbeddedChannel(
            new HttpServerCodec(),
            new HttpObjectAggregator(8192),
            new ChunkedWriteHandler(),
            new TlsFileDownloadHandler(file));

        try {
            sendGet(server, "/download");
            String response = readHttpResponseBytes(server);
            assertTrue(response.startsWith("HTTP/1.1 200 OK\r\n"));
            assertTrue(response.toLowerCase()
                .contains("content-length: 0"));
            assertTrue(response.endsWith("\r\n\r\n"));
        } finally {
            server.finishAndReleaseAll();
            Files.deleteIfExists(file);
        }
    }
}
~~~

### 14.2. Vì sao không có SslHandler trong unit test trên?

Đây là test **phần application producer**: HTTP headers và body bytes trước encrypt. Nếu thêm `SslHandler` với `SSLEngine` thật vào `EmbeddedChannel`, phải điều phối cả TLS handshake, certificate/trust, crypto wrap/unwrap và encrypted bytes giữa hai endpoints. Một test chỉ tạo `SslHandshakeCompletionEvent.SUCCESS` giả sẽ **không** cho bytes được mã hóa thật.

### 14.3. Test FileSink theo HTTP contents

~~~java
// TlsFileSinkHandlerTest.java
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.http.DefaultFullHttpRequest;
import io.netty.handler.codec.http.DefaultHttpContent;
import io.netty.handler.codec.http.DefaultHttpResponse;
import io.netty.handler.codec.http.DefaultLastHttpContent;
import io.netty.handler.codec.http.HttpResponse;
import io.netty.handler.codec.http.HttpResponseStatus;
import io.netty.handler.codec.http.HttpUtil;
import io.netty.handler.codec.http.HttpVersion;
import io.netty.handler.ssl.SslHandshakeCompletionEvent;
import org.junit.jupiter.api.Test;

import java.nio.channels.FileChannel;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;

import static org.junit.jupiter.api.Assertions.*;

final class TlsFileSinkHandlerTest {
    private static void fakeSuccessfulHandshake(
            EmbeddedChannel channel) {
        // CHỈ test readiness logic, không phải TLS engine thật.
        channel.pipeline().fireUserEventTriggered(
            SslHandshakeCompletionEvent.SUCCESS);

        DefaultFullHttpRequest get = channel.readOutbound();
        assertNotNull(get);
        try {
            assertEquals("/download", get.uri());
        } finally {
            get.release();
        }
    }

    @Test
    void clientWritesTwoContentsAndVerifiesLength()
            throws Exception {
        Path path = Files.createTempFile("netty-received", ".bin");
        CompletableFuture<Long> result = new CompletableFuture<>();

        try (FileChannel sink = FileChannel.open(
                path, StandardOpenOption.WRITE,
                StandardOpenOption.TRUNCATE_EXISTING)) {

            EmbeddedChannel channel = new EmbeddedChannel(
                new TlsFileSinkHandler(sink, result));
            try {
                assertNull(channel.readOutbound());
                fakeSuccessfulHandshake(channel);

                HttpResponse headers = new DefaultHttpResponse(
                    HttpVersion.HTTP_1_1, HttpResponseStatus.OK);
                HttpUtil.setContentLength(headers, 6);

                channel.writeInbound(headers);
                channel.writeInbound(new DefaultHttpContent(
                    Unpooled.copiedBuffer(
                        "ABC", StandardCharsets.UTF_8)));

                assertFalse(result.isDone());

                channel.writeInbound(new DefaultLastHttpContent(
                    Unpooled.copiedBuffer(
                        "DEF", StandardCharsets.UTF_8)));

                assertEquals(6L, result.join());
            } finally {
                channel.finishAndReleaseAll();
            }
        }

        try {
            assertArrayEquals(
                "ABCDEF".getBytes(StandardCharsets.UTF_8),
                Files.readAllBytes(path));
        } finally {
            Files.deleteIfExists(path);
        }
    }

    @Test
    void truncatedBodyFailsInsteadOfReportingSuccess()
            throws Exception {
        Path path = Files.createTempFile("netty-received", ".bin");
        CompletableFuture<Long> result = new CompletableFuture<>();

        try (FileChannel sink = FileChannel.open(
                path, StandardOpenOption.WRITE,
                StandardOpenOption.TRUNCATE_EXISTING)) {

            EmbeddedChannel channel = new EmbeddedChannel(
                new TlsFileSinkHandler(sink, result));
            try {
                fakeSuccessfulHandshake(channel);

                HttpResponse headers = new DefaultHttpResponse(
                    HttpVersion.HTTP_1_1, HttpResponseStatus.OK);
                HttpUtil.setContentLength(headers, 7);

                channel.writeInbound(headers);
                channel.writeInbound(new DefaultLastHttpContent(
                    Unpooled.copiedBuffer(
                        "ABCDEF", StandardCharsets.UTF_8)));

                assertTrue(result.isCompletedExceptionally());
                assertThrows(CompletionException.class,
                    result::join);
            } finally {
                channel.finishAndReleaseAll();
            }
        } finally {
            Files.deleteIfExists(path);
        }
    }

    @Test
    void hugeContentLengthIsRejectedBeforeDownload()
            throws Exception {
        Path path = Files.createTempFile("netty-received", ".bin");
        CompletableFuture<Long> result = new CompletableFuture<>();

        try (FileChannel sink = FileChannel.open(
                path, StandardOpenOption.WRITE,
                StandardOpenOption.TRUNCATE_EXISTING)) {

            EmbeddedChannel channel = new EmbeddedChannel(
                new TlsFileSinkHandler(sink, result));
            try {
                fakeSuccessfulHandshake(channel);

                HttpResponse headers = new DefaultHttpResponse(
                    HttpVersion.HTTP_1_1, HttpResponseStatus.OK);
                HttpUtil.setContentLength(headers,
                    512L * 1024 * 1024 + 1);

                channel.writeInbound(headers);
                assertTrue(result.isCompletedExceptionally());
            } finally {
                channel.finishAndReleaseAll();
            }
        } finally {
            Files.deleteIfExists(path);
        }
    }
}
~~~

Các test này chứng minh việc client kiểm tra `Content-Length` và không complete khi body thiếu bytes. Test **không mô phỏng socket TLS thật**, không đo network backpressure, không chứng minh file trên đích đã được fsync thành công trong mọi OS/filesystem.

### 14.4. Thử handshake failure có chủ đích

Một test bổ sung có thể phát:

~~~java
channel.pipeline().fireUserEventTriggered(
    new SslHandshakeCompletionEvent(
        new javax.net.ssl.SSLHandshakeException(
            "untrusted certificate")));
~~~

Sau đó assert Future thất bại và **không có HTTP GET outbound**. Test này xác minh business readiness gate; certificate chain/SAN verification thực phải được kiểm thử bằng TLS engine và cert thật.

### 14.5. Quan sát ByteBuf ownership ở tests

Mỗi inbound `DefaultHttpContent` được test bàn giao cho handler và bị auto-release. Mỗi outbound `ByteBuf` đọc từ `EmbeddedChannel.readOutbound()` thuộc test và phải release. Gọi `finishAndReleaseAll()` để dọn các messages còn lại; bật Netty leak detector trong môi trường dev/CI để phát hiện đường lỗi.

## 15. TLS ảnh hưởng hiệu năng theo nhiều hướng

TLS tạo thêm công việc so với TCP plaintext:

1. Handshake: key exchange, certificate verification và cryptographic processing;
2. Data path: encrypt/decrypt, authentication tags, record assembly;
3. Buffering: plaintext/ciphertext buffers, queueing và memory copies;
4. Scheduling: thêm callbacks và xử lý trong `SslHandler`;
5. Connection lifecycle: TLS shutdown, alerts và timeout paths;
6. Kết nối đồng thời: nhiều TLS engines cùng tiêu thụ CPU/native memory.

Nhưng **không được khẳng định TLS luôn chậm X%**. Overhead phụ thuộc kích thước message/file, TLS 1.2/1.3, cipher suite, provider, CPU instructions, NIC/network bandwidth, OS, file cache, concurrency và khả năng connection reuse.

### 15.1. File nhỏ: handshake có thể chi phối latency

Nếu request chỉ tải vài trăm bytes và tạo một TCP/TLS connection mới cho mỗi request, handshake RTT và certificate processing có thể chiếm tỷ lệ lớn của end-to-end latency.

Đối với workload nhiều request nhỏ, việc tái sử dụng TLS connection (HTTP/1.1 keep-alive, HTTP/2 multiplexing nếu protocol phù hợp) và session resumption có thể quan trọng hơn thay chunk 4 KiB thành 16 KiB.

Server demo cố ý đóng sau mỗi download để minh họa lifecycle, **không phải** chính sách hiệu năng khuyến nghị cho nhiều tệp nhỏ.

### 15.2. File lớn: CPU mã hóa, I/O và mạng có thể chi phối

Với file lớn, overhead handshake được chia đều qua nhiều bytes; throughput có thể bị giới hạn bởi:

- Disk/page cache read bandwidth;
- TLS encrypt CPU/crypto acceleration;
- Network link, RTT, congestion, packet loss;
- Client decrypt CPU;
- Client disk write bandwidth;
- Application backpressure và số chunks đang xử lý.

Nếu network chỉ 100 Mbps nhưng CPU có thể mã hóa vài Gbps, chuyển TLS provider có thể không tạo cải thiện throughput thấy rõ. Ngược lại, trên NIC 10/25/100 Gbps, cipher và CPU affinity có thể thành bottleneck.

### 15.3. TLS 1.2 vs TLS 1.3

TLS 1.3 thay đổi handshake/key schedule, cipher suites và record layout so với TLS 1.2. Tuy nhiên tốc độ thực tế còn phụ thuộc certificate chain, resumption, provider và hardware.

Đừng hạ phiên bản TLS hoặc bật cipher yếu để “tối ưu throughput”. Chỉ dùng phiên bản/cipher suites còn được security policy cho phép và tương thích hai endpoints; đo trên cấu hình đó.

### 15.4. AES-GCM, ChaCha20-Poly1305 và phần cứng

AES-GCM có thể hưởng lợi từ AES-NI hoặc phần cứng tương ứng; ChaCha20-Poly1305 có thể có đặc điểm khác trên CPU thiếu acceleration. Không có cipher nhanh nhất cho mọi thiết bị.

Ưu tiên security defaults tốt, sau đó đo CPU cycles/byte và throughput trên máy thực. Thay đổi cipher list phải tính compatibility, TLS version và security review.

### 15.5. JDK SSLEngine và native/OpenSSL provider

Netty có các TLS provider như JDK và các native provider tùy dependency/runtime. Từng provider có profile về handshake, memory allocation và cipher acceleration khác nhau.

Muốn so sánh công bằng:

- Cùng TLS version/cipher/certificate và trust policy;
- Cùng file, chunk size, concurrency và byte count;
- Cùng process warm-up, GC settings và file cache condition;
- Không tắt hostname verification ở một bên để tăng tốc;
- Xác minh native provider thực sự khả dụng, không chỉ có dependency;
- Quan sát CPU, native memory, handshake error và thread scheduling.

**Không tự khẳng định native provider chắc chắn nhanh hơn JDK.**

## 16. Thiết kế benchmark đúng để đo ảnh hưởng của TLS

Một benchmark đáng tin phải tách biến và có baseline:

| Thử nghiệm | Mục đích |
|---|---|
| A. TCP plaintext + file streaming | Baseline không mã hóa, không nhất thiết zero-copy |
| B. TCP plaintext + `FileRegion` nếu hỗ trợ | Ước lượng lợi ích sendfile/zero-copy |
| C. TLS/JDK + `ChunkedNioFile` | Đường mã hóa phổ biến của bài |
| D. TLS provider được hỗ trợ khác | So sánh TLS implementation |
| E. TLS + keep-alive nhiều downloads | Tách chi phí handshake/connection churn |
| F. TLS + nhiều clients/slow consumers | Kiểm tra peak memory, fairness và backpressure |

**So sánh C với B thôi là không công bằng để quy tất cả chênh lệch cho crypto**, vì B đồng thời thay đổi zero-copy/data path. So sánh A↔C để thấy tác động của TLS trên streaming path tương đương, B↔A để thấy lợi ích `FileRegion` khi không TLS.

### 16.1. Ma trận workload gợi ý

| Trục | Các mức thử |
|---|---|
| File size | 4 KiB, 64 KiB, 1 MiB, 64 MiB, 512 MiB |
| Chunk size | 4 KiB, 16 KiB, 32 KiB, 64 KiB |
| Concurrency | 1, 10, 100, 500 (nếu tài nguyên đủ) |
| Network | Loopback, LAN, WAN mô phỏng RTT/loss |
| Storage | Hot page cache, cold reads, remote storage |
| TLS | TLS 1.2, TLS 1.3; allowed cipher suites |
| Client behavior | Fast reader, rate-limited reader, abrupt disconnect |
| Connection reuse | Một file/connection, nhiều files/connection |
| Executor configuration | Số file workers và queue/admission budgets |

Không cần chạy mọi phép kết hợp nếu không có hạ tầng đo; chọn ma trận tối thiểu cho bottleneck nghi ngờ, giữ các biến khác ổn định.

### 16.2. Những metric nên ghi

- **Throughput goodput:** số HTTP **body bytes hoàn tất**/giây, không chỉ encrypted TCP bytes;
- **p50/p95/p99 latency:** download completion time và handshake latency riêng;
- **CPU:** server/client %, user/system, TLS thread utilization;
- **Allocations/GC:** bytes allocated/operation, GC pauses, heap;
- **Direct/native memory:** Netty allocator, RSS, native TLS buffers;
- **File I/O:** read latency, page cache hit, disk throughput;
- **Network:** retransmits, RTT, congestion, socket send buffer;
- **Backpressure:** `isWritable()==false` duration, pending bytes, executor queue length;
- **Failures:** TLS handshake failure, timeout, reset, incomplete body, leak warnings;
- **Resource lifetime:** file descriptors/ChunkedInput still open after disconnect.

Một con số throughput trung bình không đủ nếu p99 latency và direct memory tăng vô hạn.

### 16.3. Công thức đơn giản để đọc số liệu

~~~text
HTTP goodput (MiB/s)
  = total completed HTTP body bytes
    / elapsed seconds
    / (1024 * 1024)

Mean completed download time
  = sum end-to-end completed durations / completed downloads

Handshake failure ratio
  = failed TLS handshakes / attempted handshakes

Approximate application buffer budget
  >= concurrent downloads × max outstanding plaintext bytes
     + pending ciphertext/TLS/HTTP/queue overhead
~~~

Lưu ý concurrent downloads có thể tạo nhiều buffers hơn `CHUNK_BYTES` vì queue/writes, SSL internals hoặc read-ahead. Không dùng công thức đó làm quota chính xác; phải đo memory thực tế.

### 16.4. Những sai lệch benchmark thường gặp

- Test bằng loopback rồi kết luận cho WAN;
- File ở page cache nhưng gọi kết quả là disk throughput;
- Chỉ đo server-side `writeAndFlush` future, không đợi client nhận body;
- Không kiểm tra file có đúng byte count/hash;
- Không warm-up JVM/JIT hoặc TLS provider;
- So sánh certificate/trust/cipher không giống nhau;
- Không tính thời gian handshake hoặc ngược lại chỉ đo handshake;
- Gộp lỗi/timeout vào mẫu thành công;
- Tăng throughput bằng queue vô hạn làm OOM sau thời gian ngắn;
- Chạy benchmark cùng process khác đang tiêu tốn CPU/disk;
- Dùng file nén hoặc dữ liệu cache quá dễ dàng mà kết luận cho mọi workload.

### 16.5. Trình tự tối ưu đáng tin

1. Xác minh **đúng và an toàn**: cert, hostname, byte length, hash, no leak;
2. Đo baseline và xác định bottleneck CPU/disk/network/queue;
3. Kiểm tra file streaming thay vì `readAllBytes`;
4. Chọn chunk size qua benchmark có kiểm soát;
5. Giảm flush vụn và giới hạn outstanding writes;
6. Offload disk I/O khi nó block EventLoop;
7. Dùng pooling và quotas hợp lý;
8. Chỉ sau đó cân nhắc provider/cipher/hardware tuning có kiểm soát;
9. Đo lại dưới concurrency, slow consumers và failure injection;
10. Lưu kết quả theo version Netty/JDK/OS và cấu hình để không so sánh nhầm.

## 17. Kiểm thử HTTPS thật trên loopback

Các ví dụ test ở mục 14 **không kiểm chứng TLS handshake**. Để kiểm chứng encryption/identity, chạy server và client Java thật với cặp certificate/key và CA lab đúng SAN. Không cần tắt TLS certificate verification.

### 17.1. Tạo CA và server certificate cho lab

Ví dụ lệnh OpenSSL dưới đây chỉ dùng trên **máy phát triển**, tạo test credentials ngắn hạn. Không commit private keys vào repository hoặc dùng những file này trên production.

~~~bash
# CA riêng của lab, dùng chỉ cho test.
openssl req -x509 -newkey rsa:2048 -sha256 -days 2 -nodes \
  -keyout lab-ca-key.pem -out lab-ca.pem \
  -subj "/CN=Netty File Lab CA" \
  -addext "basicConstraints=critical,CA:TRUE" \
  -addext "keyUsage=critical,keyCertSign,cRLSign"

# Server key + CSR.
openssl req -new -newkey rsa:2048 -nodes \
  -keyout server-key.pem -out server.csr \
  -subj "/CN=localhost"

# Extensions của server leaf certificate.
printf '%s\n' \
  'basicConstraints=CA:FALSE' \
  'subjectAltName=DNS:localhost' \
  'extendedKeyUsage=serverAuth' \
  'keyUsage=digitalSignature,keyEncipherment' \
  > server.ext

openssl x509 -req -in server.csr \
  -CA lab-ca.pem -CAkey lab-ca-key.pem -CAcreateserial \
  -out server-cert.pem -days 2 -sha256 -extfile server.ext
~~~

Chứng chỉ có `DNS:localhost`, client phải verify `localhost`. `server-key.pem` là secret, chỉ có server đọc; `lab-ca-key.pem` là CA private key và cần bảo vệ nghiêm ngặt. Nếu dùng container/OS khác, thích nghi đường dẫn, permissions và tool version.

### 17.2. Chạy server và client

Sau khi biên dịch các lớp Java của ví dụ với Netty/JUnit dependencies phù hợp:

~~~text
Server main arguments:
  server-cert.pem server-key.pem /path/to/sample.bin

Client main arguments:
  lab-ca.pem /path/to/downloaded.bin
~~~

Server bind `127.0.0.1:9443`. Client connect cùng địa chỉ IP nhưng xác minh tên `localhost` qua SAN và trust `lab-ca.pem`.

### 17.3. Curl kiểm tra certificate và file body

~~~bash
curl --fail --show-error --verbose \
  --cacert lab-ca.pem \
  --resolve localhost:9443:127.0.0.1 \
  -o downloaded.bin \
  https://localhost:9443/download
~~~

`--resolve` giúp TCP connect tới đúng IPv4 loopback nhưng URL/hostname verification vẫn là `localhost`. Không thêm `--insecure` để che lỗi certificate. Trong HTTPS thật phải trust chain và hostname đúng.

### 17.4. Kiểm tra hash và byte count

~~~bash
sha256sum sample.bin downloaded.bin
wc -c sample.bin downloaded.bin
~~~

Trên Windows PowerShell có thể dùng `Get-FileHash` và `Get-Item.Length` tương đương. So sánh length là cần nhưng chưa đủ; hash giúp kiểm tra nội dung file giống nhau cho lab.

### 17.5. Negative test hostname mismatch

Nếu certificate **chỉ** có SAN `DNS:localhost`, yêu cầu URL `https://127.0.0.1:9443/download` với verify IP đúng phải thất bại vì không có SAN `IP:127.0.0.1` (trừ khi chứng chỉ được tạo khác). Đây là một kiểm thử bảo mật có giá trị, không phải lỗi cần sửa bằng accept-all trust.

### 17.6. Fault-injection

Dùng kết nối test (không phải production) để:

- Ngắt client giữa download;
- Rate-limit client, ví dụ vài chục KiB/s;
- Thử file 0 bytes, tệp nhiều MiB và file thiếu permission;
- Thử CA không được tin, certificate hết hạn, sai hostname;
- Thử handshake timeout và client kết nối nhưng không hoàn tất TLS;
- Thử nhiều connections đồng thời để đo open files/direct memory;
- Thử file bị thay đổi trong lúc gửi để xác nhận application policy;
- Xác nhận active download/file handles được dọn khi connection đóng.

Không có một test nào đơn lẻ chứng minh TLS security hoặc backpressure đủ tốt; kết hợp unit, integration, load test và vận hành metrics.

## 18. Lifecycle: hoàn tất, thất bại, cancel và TLS shutdown

Truyền file có **ba khái niệm completion** cần tách:

| Completion | Sự kiện | Có thể kết luận gì? |
|---|---|---|
| Producer đã đọc hết input | `ChunkedInput.isEndOfInput`/producer state | Không còn data chunk từ nguồn |
| Netty outbound Future thành công | `ChannelFuture` hoàn tất thành công | Tác vụ ghi qua pipeline/transport local thành công theo contract |
| Client nhận, kiểm tra và ghi bền vững | Client `LastHttpContent` + length/hash/fsync/application ACK | File đến đích theo các điều kiện mà ứng dụng xác nhận |

Chỉ dựa trên outbound write Future không cho phép server khẳng định client đã kiểm tra hash hoặc lưu bền vững.

### 18.1. Một sơ đồ lifecycle

~~~mermaid
stateDiagram-v2
    [*] --> CONNECTING
    CONNECTING --> TLS_HANDSHAKE: TCP active
    TLS_HANDSHAKE --> REQUEST: TLS verified
    TLS_HANDSHAKE --> FAILED: timeout, bad cert, alert
    REQUEST --> PREPARING: authenticated GET
    PREPARING --> STREAMING: file open, size checked
    PREPARING --> FAILED: file missing or error
    STREAMING --> COMPLETE: last chunk write completed
    STREAMING --> FAILED: disconnect / timeout / IO error
    COMPLETE --> CLOSING: response complete
    FAILED --> CLOSING: cancel and cleanup
    CLOSING --> CLOSED: TLS/transport close
    CLOSED --> [*]
~~~

### 18.2. Khi client đóng kết nối giữa file

- Netty có thể báo write failure và `channelInactive`;
- `ChunkedWriteHandler` cần dọn `ChunkedInput` còn giữ;
- Custom reader/task phải dừng và đóng file ngay khi biết cancellation;
- Pending ByteBuf references phải release đúng ownership;
- Metrics ghi reason và số bytes đã xử lý;
- Không retry vô hạn trên server chỉ vì client disconnect.

### 18.3. close_notify và thứ tự đóng

TLS có thông điệp shutdown `close_notify` và provider/lifecycle riêng; không nhầm HTTP `Connection: close` với TLS close notification. Netty `SslHandler` phối hợp TLS shutdown khi đóng Channel theo contract và cấu hình close timeout, nhưng ứng dụng vẫn phải bảo đảm outbound data đã được flush trước khi kích hoạt close bình thường.

Nếu gặp protocol failure, attack, reset hoặc deadline bắt buộc, kết nối có thể bị abort và không hoàn tất close handshake. Không coi mọi EOF không có close_notify là bằng chứng bị tấn công; phân loại lỗi theo policy và quan sát thực tế.

### 18.4. Đóng một download không được tắt server

`ctx.close()` trong file handler đóng **child TCP/TLS Channel**, không đóng listening Channel. Không gọi `boss.shutdownGracefully()` từ handler vì một client không tiếp tục tải file.

Khi shutdown toàn server, ngừng accept, drain active downloads có deadline, rồi close remaining children và shutdown EventLoopGroups, file executors, TLS contexts theo lifetime đúng.

## 19. Bảo mật và kiểm soát tài nguyên ngoài TLS

TLS mã hóa đường truyền nhưng không cho phép application phục vụ tùy ý nội dung file cho bất cứ client nào.

### 19.1. Xác thực và phân quyền file

Nếu endpoint nhận một đường dẫn/tên file từ request:

- Normalize/canonicalize đường dẫn và giới hạn trong root đã cho phép;
- Chống `../` path traversal, symlink escapes và time-of-check/time-of-use races;
- Kiểm tra quyền user/tenant đối với **file cụ thể**;
- Kiểm tra file type/size/ownership và content disposition;
- Không reveal internal filesystem paths trong HTTP error response;
- Có audit với data minimization.

Ví dụ bài sử dụng **fixed published file** nhằm tránh biến một bài về TLS thành một public arbitrary-file server.

### 19.2. TLS trust/identity không được tắt để đo nhanh

Không dùng accept-all certificate validator hoặc `InsecureTrustManagerFactory` để sửa lỗi CA/SAN. Bảo vệ private keys, hạn chế quyền file, rotate chứng chỉ đúng hạn và kiểm soát certificate chain.

TLS handshake thành công chứng minh transport endpoint identity theo chính sách, không tự tạo business permissions. Nếu có API authorization, phải kiểm tra sau TLS.

### 19.3. Rate limit và tải file song song

Mỗi download giữ file handle, TLS state, outbound buffers, worker tasks và network bandwidth. Một server có thể bị quá tải dù mỗi file nhỏ hơn 512 MiB.

Quota hữu ích:

- Per-principal/concurrent downloads;
- Per-IP connection/handshake rate (cẩn thận NAT dùng chung);
- Global file handles/worker tasks;
- Maximum bytes-per-second theo user/tenant khi cần;
- Maximum total outstanding plaintext/ciphertext bytes;
- Request, response, handshake và idle deadlines;
- Maximum input request size và file size.

### 19.4. Compression và dữ liệu nhạy cảm

Không áp thêm compression một cách mù quáng nếu payload đã nén, và tránh thiết kế phản chiếu secrets cùng attacker-controlled plaintext trong các context compression có thể lộ thông tin qua kích thước ciphertext. Đối với file tải công khai có khả năng nén, đo trade-off CPU/network với security policy.

TLS encryption không đồng nghĩa nén file; các file JPEG/ZIP/MP4 có thể không được lợi từ gzip thêm lần nữa.

## 20. Bảng chẩn đoán lỗi thường gặp

| Triệu chứng | Khả năng nguyên nhân | Hướng kiểm tra |
|---|---|---|
| `DefaultFileRegion` gửi tốt plaintext nhưng TLS fail | Outbound type không phù hợp SslHandler | Đổi qua ChunkedInput/ByteBuf chunks |
| CPU tăng sau khi bật TLS | Handshake/crypto/record overhead | Profiling TLS provider/cipher, reuse, record/chunk sizing |
| Throughput chậm dù CPU thấp | Disk/network/flow control/backpressure | Disk wait, TCP retransmits, queue/writability |
| Direct memory tăng sau tải bị cancel | Chunks/ByteBuf chưa release | RefCnt, ChunkedInput cleanup, leak detector |
| File descriptors tăng mãi | FileChannel chưa đóng trên failure | Audit close path, canceled transfers |
| EventLoop bị giật khi tải file | Sync FileChannel read trên EventLoop | Offload reader/ChunkedWriteHandler |
| 16 KiB chunk vẫn nhiều TLS records | Record packing/provider/flush behavior | Profile records, tránh 1 chunk = 1 record assumption |
| Client lưu file sai kích thước | HTTP Content-Length hoặc premature close | So sánh decoded bytes/length, reject incomplete |
| SSL handshake thành công nhưng tải file thất bại | App framing/disk/quota/cancellation | Tách TLS vs HTTP/file errors |
| Client gặp certificate hostname mismatch | SAN không khớp expected host | Sửa certificate/hostname, không tắt verification |
| Transfer Future success nhưng hash sai | File version thay đổi hoặc source content khác | Immutable snapshots/hash checks |
| `isWritable()==false` rất lâu | Slow consumer hoặc outbound queue đầy | Bounded writes, progress timeout |
| Download nhiều clients làm RAM tăng | Too many active chunks/sessions | Global/per-Channel admission, memory budgets |
| HTTP response đầu trả 200 rồi thêm 500 ở giữa | Error handling sai sau partial body | Close/fail transfer, không gửi response chồng |
| Ứng dụng mất connection ngay sau file | Server demo `Connection: close` | Tách khỏi TLS; keep-alive có thể triển khai sau |
| Client không nhận được HTTP GET | Gửi trước TLS ready hoặc handshake fail | Quan sát SslHandshakeCompletionEvent |
| Native provider đổi số liệu thất thường | Cipher/JDK/native/CPU/GC khác | Chuẩn hóa benchmark matrix |

### 20.1. Chẩn đoán theo thứ tự

1. **Xác minh đúng file:** URI cố định, size và SHA-256 trước/sau.
2. **TLS:** certificate chain, hostname, negotiated version/cipher, handshake time.
3. **HTTP:** status 200, Content-Length bytes, full response end.
4. **Netty pipeline:** `ChunkedWriteHandler` được đặt đúng, không gửi `FileRegion` qua `SslHandler`.
5. **Threading:** file reads có block EventLoop không?
6. **Memory:** buffers plaintext/ciphertext, pending outbound, direct/native memory.
7. **Backpressure:** writability, queues, slow consumers và timeout.
8. **System:** disk I/O, page cache, NIC utilization, RTT/loss/retransmits.
9. **Lifecycle:** FileChannel/ChunkedInput/ByteBuf đóng/release sau success/cancel/error?
10. **Benchmark:** điều kiện so sánh đã giữ đồng nhất, số liệu có phản ánh client completed file không?

## 21. Bài tập thực hành

### Bài tập 1 — Vẽ đường truyền dữ liệu

So sánh đường đi `DefaultFileRegion` trên TCP plaintext với `ChunkedNioFile` → `SslHandler` → TCP. Vì sao encrypt bằng TLS có thể làm mất lợi thế zero-copy thông thường?

### Bài tập 2 — Ranh giới ứng dụng và TLS

Một file reader ghi 32 KiB mỗi lần. TLS provider có thể phát nhiều records và TCP có thể chia bytes tùy ý. Client phải dùng gì để biết đã nhận đủ file? Vì sao không dùng số `channelRead`?

### Bài tập 3 — Chunk size

Tính số chunks cho file 64 MiB khi chunk 4 KiB, 16 KiB và 64 KiB. Dự đoán tác động memory/CPU/latency và đề xuất benchmark để kiểm tra giả thuyết thay vì kết luận trước.

### Bài tập 4 — Backpressure

Server đọc file 500 MiB/s, client chỉ nhận 100 KiB/s. Vẽ state machine producer ACTIVE/PAUSED/CANCELED, dùng `isWritable`, bounded buffers và deadline. Tại sao watermarks không chặn writes tự động?

### Bài tập 5 — File I/O trên EventLoop

Thử đọc file từ network-mounted filesystem bằng `ChunkedNioFile`. So sánh latency EventLoop khi chunked handler chạy trên EventLoop và khi chạy trên bounded file executor. Vì sao offload không tạo bất đồng bộ cho mọi file APIs?

### Bài tập 6 — HTTP body và TLS overhead

Tệp dài 10.000 bytes, TLS records chứa overhead. HTTP response nên có `Content-Length` bao nhiêu? Nếu ghi sai length theo ciphertext, client sẽ xử lý kết thúc body thế nào?

### Bài tập 7 — RefCnt/cleanup

Tạo một custom `ChunkedInput` và mô phỏng client ngắt kết nối trước khi gửi hết file. Viết test xác minh `close()` được gọi, FileChannel đóng và ByteBuf được release chính xác một lần.

### Bài tập 8 — Download client streaming

Viết `TlsFileSinkHandler` không dùng `HttpObjectAggregator`, ghi các `HttpContent` vào `FileChannel`. Kiểm tra `LastHttpContent` và số bytes bằng `Content-Length` trước khi hoàn tất Future.

### Bài tập 9 — TLS hostname verification

Tạo certificate có SAN `DNS:localhost`, client connect tới IP `127.0.0.1` nhưng verify `localhost`. Thử đổi expected host thành tên không có trong SAN và chứng minh handshake thất bại.

### Bài tập 10 — Benchmark công bằng

Thiết kế A/B: plaintext ChunkedNioFile, plaintext FileRegion, TLS ChunkedNioFile với cùng file/máy/concurrency. Phân tích vì sao so sánh riêng FileRegion plaintext và TLS chunked không đo được chính xác toàn bộ chi phí crypto.

### Bài tập 11 — Client slow consumer

Dùng công cụ giới hạn tốc độ tải, gửi đồng thời nhiều requests. Ghi pending outbound bytes, direct memory, file handles và EventLoop latency. Đặt pass criteria để tài nguyên ổn định sau khi các clients disconnect.

### Bài tập 12 — Partial file

Giả lập server ngắt khi mới gửi 60% body; client phải fail Future dù phần file trên disk có kích thước dương. Đề xuất ghi file vào temporary path, kiểm tra hash/length và atomic move sang tên chính thức khi hoàn tất.

### Bài tập 13 — TLS sessions và file nhỏ

So sánh tải 100 file 4 KiB bằng 100 TLS connections mới với tải trên một connection persistent theo application protocol phù hợp. Phân tách handshake overhead, throughput và server memory footprint.

### Bài tập 14 — Production design review

Thiết kế TLS file service có authentication, path sandbox, immutable file versions, max connections/downloads, range requests, slow-client timeout, CA/SAN verification và observability. Chỉ ra các phần demo **chưa** cung cấp.

## 22. Checklist trước khi triển khai

- [ ] Phân biệt file chunks, TLS records, TCP read chunks và HTTP body framing.
- [ ] Không giả định mỗi application write tương ứng một TLS record.
- [ ] Không dùng `DefaultFileRegion` qua `SslHandler` như zero-copy TLS mặc định.
- [ ] Chỉ dùng kTLS/native offload khi đã xác minh stack/feature thực sự hỗ trợ.
- [ ] Dùng `ChunkedNioFile`/`ChunkedFile` với `ChunkedWriteHandler` và chunk size có đo đạc.
- [ ] Không đọc toàn file lớn vào một `byte[]` hoặc `FullHttpResponse`.
- [ ] `SslHandler` đứng trước plaintext HTTP/application codecs trong pipeline.
- [ ] Chỉ coi TLS identity verified sau handshake và hostname check đúng.
- [ ] Client dùng CA/trust policy đúng, không disable certificate validation.
- [ ] `Content-Length` bằng plaintext HTTP file bytes, không cộng TLS overhead.
- [ ] Không gộp HTTP Content-Length và Transfer-Encoding mâu thuẫn.
- [ ] Kiểm tra file size/quota trước streaming; bảo vệ file path/authorization.
- [ ] File publish là immutable hoặc có version/snapshot consistency.
- [ ] Offload blocking file reads/writes khỏi network EventLoop.
- [ ] Có inbound và outbound backpressure thực sự, không chỉ một executor group.
- [ ] Giới hạn per-Channel pending bytes, max downloads và global memory/FD.
- [ ] Khi Channel non-writable, producer không enqueue dữ liệu vô hạn.
- [ ] Có TLS handshake deadline, total download deadline, slow-client timeout.
- [ ] Khi transfer fail giữa body, không gửi HTTP 500 chồng vào response 200.
- [ ] `ByteBuf` ownership, `ChunkedInput.close()` và `FileChannel.close()` rõ ở mọi đường lỗi.
- [ ] Không coi local write Future success là ACK remote đã persist file.
- [ ] Client verify đủ Content-Length, LastHttpContent và checksum/signature nếu cần.
- [ ] Không coi channelInactive là bằng chứng file đã hoàn tất.
- [ ] Benchmark cùng cipher/TLS provider/trust policy, không bỏ xác thực để tăng tốc.
- [ ] Đo goodput, handshake time, p95/p99, CPU, direct memory, GC, disk, network, queues.
- [ ] So sánh plaintext streaming, plaintext FileRegion và TLS streaming để tách biến.
- [ ] Có test empty, missing, oversized, truncated, canceled và partial-download paths.
- [ ] Có real TLS socket integration với SAN/CA, không chỉ EmbeddedChannel event giả.
- [ ] Test tải đồng thời và slow consumers, xác nhận tài nguyên được dọn sau disconnect.
- [ ] Bảo vệ private keys và logs, không đưa payload/credentials vào metrics labels.

**Kết luận:** TLS làm thay đổi việc truyền tệp trong Netty: ciphertext phải được tạo bởi `SslHandler`, nên đường `DefaultFileRegion`/sendfile zero-copy cho TCP plaintext **không phải đường mặc định của TLS**. Truyền file qua TLS thường cần đọc theo chunks có giới hạn, đi qua `ChunkedWriteHandler` và mã hóa thành TLS records; điều này làm phát sinh CPU, allocations, direct/native buffers và yêu cầu backpressure nghiêm ngặt. Một hệ thống tốt không chỉ gửi đủ file, mà còn xác minh certificate/hostname, giữ đúng HTTP Content-Length, dọn `ByteBuf`/`FileChannel` trên mọi đường lỗi, không block EventLoop và đo goodput, tail latency, CPU, memory dưới tải thực tế trước khi tối ưu.

