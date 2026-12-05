# Streaming, chunking và tránh gom toàn bộ dữ liệu vào bộ nhớ

## Vì sao streaming quan trọng với tài nguyên runtime?

Một file 2 GiB không nhất thiết cần 2 GiB heap để sao chép, upload hoặc xử lý. Nếu ứng dụng đọc toàn bộ file vào `byte[]`, tạo thêm bản sao để parse rồi lại tạo buffer output, một request có thể giữ nhiều lần kích thước dữ liệu gốc. Khi nhiều request chạy đồng thời, heap tăng theo tổng kích thước payload và có thể gây GC pressure hoặc `OutOfMemoryError`.

Streaming xử lý dữ liệu theo từng phần nhỏ. Ứng dụng đọc một chunk, xử lý hoặc chuyển tiếp chunk đó, rồi tái sử dụng buffer cho phần tiếp theo. Bộ nhớ cần thiết phụ thuộc chủ yếu vào chunk size, số buffer đang giữ và concurrency, thay vì tổng kích thước file.

**Chunking** chia luồng thành các đơn vị hữu hạn; **streaming** giữ pipeline hoạt động mà không cần giữ toàn bộ nội dung; **backpressure** làm chậm hoặc dừng producer khi consumer chưa xử lý kịp. Ba cơ chế này phối hợp để giới hạn bộ nhớ và tải.

## 1. So sánh buffering toàn bộ và streaming

### 1.1. Gom toàn bộ dữ liệu

Ví dụ cách làm dễ gây áp lực bộ nhớ:

```java
byte[] content = inputStream.readAllBytes();
process(content);
```

`readAllBytes()` tạo một mảng có kích thước theo toàn bộ input. Nếu `process()` tạo bản sao, giải nén hoặc deserialize thành object graph, mức tiêu thụ heap còn lớn hơn. Một payload lớn cũng có thể vượt giới hạn mảng hoặc heap trước khi xử lý bắt đầu.

### 1.2. Streaming theo chunk

```java
byte[] buffer = new byte[64 * 1024];
int count;
while ((count = inputStream.read(buffer)) != -1) {
    process(buffer, 0, count);
}
```

Ứng dụng chỉ giữ một buffer 64 KiB cho vòng lặp này. `process()` phải hoàn tất việc sử dụng vùng `buffer[0..count)` trước lần đọc tiếp theo, vì lần đọc tiếp có thể ghi đè nội dung cũ.

Nếu cần chuyển chunk sang task bất đồng bộ, không thể đưa cùng một buffer mutable vào queue rồi lập tức đọc chunk mới vào đó. Hãy chuyển ownership của buffer, copy đúng số byte cần giữ hoặc dùng buffer pool/reference counting với quy tắc retain/release rõ ràng.

### 1.3. Hình dung pipeline

```mermaid
flowchart LR
    A[Input source] --> B[Bounded read buffer]
    B --> C[Transform / validate]
    C --> D[Bounded output buffer]
    D --> E[Destination]
    E -. consumer chậm .-> F[Backpressure]
    F -. giảm tốc độ đọc .-> B
```

Khi destination chậm, pipeline cần dừng đọc input hoặc giữ số chunk đang chờ trong một queue hữu hạn. Nếu queue không giới hạn, streaming ở từng bước vẫn có thể tích tụ toàn bộ dữ liệu trong queue và cuối cùng tiêu thụ bộ nhớ như cách gom toàn bộ.

## 2. Ước lượng memory budget theo chunk và concurrency

### 2.1. Công thức cơ bản

Giả sử mỗi operation dùng `k` buffer, mỗi buffer có capacity `B` byte và có `N` operation đồng thời:

\[
M_{buffers}=N\times k\times B
\]

Đây là phần memory dành cho buffer payload. Tổng memory thực tế còn gồm object/header, queue node, metadata, parser state, TLS/network buffer, bản sao transform, direct/native memory và dữ liệu do downstream giữ.

Ví dụ: 80 request đồng thời, mỗi request giữ 2 buffer 64 KiB:

\[
80\times 2\times 64\ KiB=10\ MiB
\]

Nếu tăng chunk lên 1 MiB với cùng concurrency và số buffer, phần payload buffer tăng lên 160 MiB. Vì vậy chunk size và concurrency phải được thiết kế cùng nhau.

### 2.2. Queue cũng là một phần của memory budget

Nếu producer và consumer tách qua queue có `Q` slot, mỗi slot giữ một chunk `B` byte:

\[
M_{queue}\approx Q\times B
\]

Tổng gần đúng:

\[
M_{stream}\approx N\times(k\times B+Q\times B)+M_{overhead}
\]

Nếu mỗi request có queue riêng, nhân queue budget với concurrency. Nếu nhiều request dùng chung queue, cần tính capacity chung và công bằng giữa producer.

### 2.3. Dành headroom

Không đặt buffer budget bằng toàn bộ heap hoặc container memory. Chừa headroom cho allocation khác, GC, request metadata, cache, thread stack, direct buffer, native memory và biến động tải. Đo cả heap và process/container RSS; direct buffer không được phản ánh đầy đủ trong heap usage.

## 3. Chọn chunk size

Chunk size quá nhỏ làm tăng số lần gọi read/write, callback, syscall hoặc scheduling. Chunk size quá lớn làm tăng memory giữ đồng thời, latency trước khi xử lý và lượng dữ liệu phải bỏ đi khi cancel.

| Chunk size | Ưu điểm | Trade-off |
|---|---|---|
| 4–8 KiB | Memory thấp, phù hợp một số I/O nhỏ | Nhiều lần gọi hơn với payload lớn |
| 16–64 KiB | Điểm bắt đầu thực tế cho nhiều stream | Cần benchmark theo workload |
| 128–256 KiB | Có thể giảm số vòng lặp/callback | Tăng memory mỗi operation |
| 1 MiB trở lên | Có thể hợp với bulk transfer đặc thù | Dễ nhân memory lớn theo concurrency |

Các khoảng trên chỉ là điểm bắt đầu, không phải chuẩn tối ưu. Filesystem, network stack, TLS, driver, storage và framework có thể có buffer riêng. Hãy đo throughput, p95/p99 latency, allocation rate, GC, RSS và số operation đồng thời.

### 3.1. Đừng nhầm chunk size với max payload

Chunk 64 KiB chỉ giới hạn lượng dữ liệu mỗi lần đọc. Nó không giới hạn tổng file. Nếu endpoint chỉ chấp nhận tối đa 100 MiB, ứng dụng vẫn phải đếm tổng byte và dừng khi vượt giới hạn.

Giới hạn nên có ở nhiều lớp:

- Max bytes cho một request/file.
- Max bytes cho từng record/part/frame.
- Max tổng bytes sau giải nén hoặc transform.
- Max số chunk/record nếu protocol cho phép số lượng vô hạn.
- Max thời gian và concurrency của stream.

## 4. Đọc InputStream theo chunk có giới hạn

### 4.1. Vòng lặp copy cơ bản

```java
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;

static long copyBounded(
        InputStream input,
        OutputStream output,
        long maxBytes) throws IOException {

    if (maxBytes < 0) {
        throw new IllegalArgumentException("maxBytes must be non-negative");
    }

    byte[] buffer = new byte[64 * 1024];
    long total = 0;
    int count;

    while ((count = input.read(buffer)) != -1) {
        if (count > maxBytes - total) {
            throw new IOException("Stream exceeds configured byte limit");
        }

        output.write(buffer, 0, count);
        total += count;
    }

    return total;
}
```

`InputStream.read(byte[])` trả số byte thực tế đọc được, không bảo đảm lấp đầy buffer. Phải dùng `count`, không dùng toàn bộ `buffer.length` nếu chunk cuối chỉ chứa một phần dữ liệu.

Phép kiểm tra `count > maxBytes - total` tránh cộng trước rồi mới so sánh, giảm nguy cơ overflow khi tính tổng. Nếu vượt limit, dừng đọc và để owner đóng stream, xóa output partial hoặc rollback theo chính sách của operation.

### 4.2. Ai đóng stream?

Ví dụ `copyBounded()` mượn `InputStream` và `OutputStream`; caller sở hữu và phải đóng chúng. Nếu method tự tạo stream, method phải đóng resource mà nó tạo. Ghi rõ ownership trong API để tránh cả caller lẫn callee cùng nghĩ bên kia sẽ close.

```java
try (InputStream input = Files.newInputStream(source);
     OutputStream output = Files.newOutputStream(destination)) {
    copyBounded(input, output, 100L * 1024 * 1024);
}
```

Khi exception xảy ra, try-with-resources vẫn đóng cả hai stream. Nếu destination là file tạm, caller còn phải xóa file partial khi operation thất bại.

### 4.3. Không tích lũy chunk vào collection không giới hạn

Đoạn code dưới đây vẫn gom toàn bộ dữ liệu dù đọc theo chunk:

```java
List<byte[]> chunks = new ArrayList<>();
while ((count = input.read(buffer)) != -1) {
    chunks.add(Arrays.copyOf(buffer, count));
}
```

Mỗi chunk được copy và giữ lại đến cuối stream. Tổng memory vẫn tăng theo payload. Nếu cần lưu toàn bộ để xử lý ngược, ghi ra file/object storage có quota hoặc dùng cấu trúc bounded/spill-to-disk thay vì giữ mọi chunk trên heap.

## 5. ByteBuffer: flip, compact và partial I/O

### 5.1. Chu trình write-then-read

`ByteBuffer` có `position`, `limit` và `capacity`. Khi producer ghi byte vào buffer, `position` tăng. Trước khi consumer đọc, gọi `flip()` để đặt `limit` bằng vị trí đã ghi và `position` về 0.

```java
import java.nio.ByteBuffer;

ByteBuffer buffer = ByteBuffer.allocateDirect(64 * 1024);

if (payload.length > buffer.remaining()) {
    throw new IllegalArgumentException("Payload exceeds this chunk capacity");
}
buffer.put(payload);
buffer.flip();

while (buffer.hasRemaining()) {
    destination.write(buffer);
}

buffer.clear();
```

`clear()` chỉ chuẩn bị buffer cho lần ghi mới; nó không zero byte cũ. Nếu nội dung nhạy cảm, zero hóa theo policy trước khi tái sử dụng và chỉ sau khi consumer đã dừng truy cập.

### 5.2. Channel write có thể ghi một phần

Khác với `OutputStream.write(byte[], off, len)`, một lần `WritableByteChannel.write(buffer)` có thể ghi ít byte hơn số byte còn lại. Với blocking channel, lặp đến khi buffer hết:

```java
while (buffer.hasRemaining()) {
    destination.write(buffer);
}
```

Với non-blocking channel, `write()` có thể trả `0`. Không busy-loop liên tục; đăng ký `OP_WRITE` với `Selector`, chờ channel sẵn sàng rồi tiếp tục từ `buffer.position()` hiện tại.

### 5.3. `compact()` khi còn byte chưa xử lý

Nếu parser xử lý một phần buffer và cần giữ lại byte cuối để ghép với chunk kế tiếp, `compact()` di chuyển byte còn lại về đầu buffer và đặt position ngay sau chúng để ghi thêm:

```java
buffer.flip();
parseCompleteFrames(buffer);
buffer.compact(); // Giữ phần byte chưa tạo thành frame hoàn chỉnh.
```

Không gọi `clear()` trong trường hợp cần giữ phần dư; `clear()` sẽ làm mất metadata về vùng byte chưa xử lý và lần đọc mới có thể ghi đè chúng.

### 5.4. EOF và partial read

`ReadableByteChannel.read(buffer)` có thể đọc ít hơn số byte yêu cầu. Với blocking channel, trả `-1` báo EOF; trả `0` có thể xảy ra trong một số trường hợp/API, đặc biệt với non-blocking channel. Với non-blocking, dùng selector thay vì lặp nóng khi không có dữ liệu.

Nếu protocol cần đúng `length` byte, phải lặp cho đến khi đủ, EOF hoặc deadline hết. Không giả định một lần read trả đủ một message/frame.

## 6. Backpressure: không đọc nhanh hơn khả năng xử lý

### 6.1. Backpressure là gì?

Backpressure là cơ chế điều chỉnh tốc độ producer theo khả năng tiêu thụ của consumer. Nếu network source gửi 100 MiB/s nhưng disk chỉ ghi 20 MiB/s, hệ thống cần giảm tốc độ đọc hoặc giữ một lượng dữ liệu chờ hữu hạn.

Không có backpressure, queue tăng liên tục:

\[
Q_{next}=Q_{current}+Produced-Consumed
\]

Khi tốc độ produced lớn hơn consumed trong thời gian dài, queue không có giới hạn sẽ tăng tới khi hết heap/off-heap hoặc gây latency lớn.

### 6.2. Queue hữu hạn

Ví dụ queue có 8 chunk, mỗi chunk tối đa 64 KiB. Producer sẽ block ở `put()` khi queue đầy; consumer lấy chunk và giải phóng slot. Bộ nhớ payload queue bị giới hạn xấp xỉ 512 KiB, cộng overhead và buffer producer/consumer.

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.BlockingQueue;
import java.util.Arrays;

BlockingQueue<byte[]> chunks = new ArrayBlockingQueue<>(8);
byte[] readBuffer = new byte[64 * 1024];

// Producer: copy đúng số byte đã đọc; put chờ khi queue đầy.
int count = input.read(readBuffer);
if (count > 0) {
    byte[] chunk = Arrays.copyOf(readBuffer, count);
    chunks.put(chunk);
}

// Consumer: take lấy chunk; xử lý xong mới cho phép slot được dùng lại.
byte[] next = chunks.take();
process(next);
```

Đây là phần lõi minh họa bounded handoff; production cần bổ sung tín hiệu EOF, error propagation, cancellation và ownership của từng byte array. Không dùng chung một mutable array rồi ghi đè khi consumer chưa xong.

### 6.3. Backpressure tự nhiên trong synchronous pipeline

Trong vòng lặp đọc → xử lý → ghi đồng bộ, producer chỉ đọc chunk tiếp theo sau khi chunk hiện tại được ghi xong. Tốc độ đọc vì vậy tự bị giới hạn bởi tốc độ downstream. Đây thường là cách đơn giản nhất khi không cần tách stage sang thread khác.

Nếu cần pipeline song song, dùng queue hữu hạn, semaphore hoặc demand protocol. Mỗi stage phải có capacity rõ ràng và phải dừng nhận thêm việc khi downstream đầy.

### 6.4. Reactive Streams

Reactive Streams dùng demand: subscriber yêu cầu số item thông qua `request(n)`. Publisher chỉ phát tối đa lượng item đã được demand cho phép theo contract. Trong Reactor/RxJava hoặc framework tương tự, cần chú ý operator có thể tạo prefetch queue; `publishOn`, `flatMap` và buffering có thể giữ nhiều item hơn nhìn thấy ở một callback.

Đặt concurrency và prefetch hữu hạn, hiểu queue nội bộ của operator và không dùng `collectList()`/`toList()` với stream lớn nếu mục tiêu là giữ memory bounded.

## 7. Giới hạn đồng thời và tổng memory

Chunk nhỏ không tự bảo đảm memory thấp nếu số operation đồng thời không giới hạn. Ví dụ mỗi stream chỉ dùng 64 KiB nhưng 20.000 stream cùng mở có thể giữ nhiều buffer, socket và context.

### 7.1. Admission control

Trước khi bắt đầu stream, kiểm tra capacity:

- Max active stream toàn service.
- Max stream theo tenant/user.
- Max concurrent upload/download theo downstream.
- Max buffer budget hoặc semaphore theo bytes.
- Max pending request và acquire timeout.

Khi hết capacity, từ chối sớm bằng lỗi overload/retry-after phù hợp hoặc đưa vào queue bounded. Không tạo thread/queue/buffer mới vô hạn để chờ capacity.

### 7.2. Weighted byte budget

Nếu stream có chunk size khác nhau, semaphore theo số stream có thể không phản ánh memory. Có thể quản lý byte permits: stream xin reservation theo số byte buffer/queue sẽ giữ và trả lại khi buffer được giải phóng.

Ví dụ một service có budget 64 MiB cho streaming buffers. Một stream 1 MiB phải xin nhiều permit hơn stream 64 KiB. Reservation phải được cấp atomically, có timeout và release trong mọi đường success/error/cancel.

### 7.3. Tính cả bản sao và transform

Một pipeline có thể đồng thời giữ input buffer, decoded buffer, output buffer và queue chunk. Nếu transform tạo object graph hoặc bản sao, nhân thêm hệ số thực tế đo được. Đừng chỉ tính một chunk source rồi quên các buffer ở TLS, HTTP client, compression, parser và filesystem.

## 8. Streaming HTTP upload và download

### 8.1. Download bằng InputStream body handler

Với JDK `HttpClient`, `BodyHandlers.ofInputStream()` cho phép xử lý response body qua stream thay vì gom thành `byte[]`:

```java
import java.io.InputStream;
import java.io.OutputStream;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.file.Files;
import java.nio.file.Path;

HttpClient client = HttpClient.newHttpClient();
HttpRequest request = HttpRequest.newBuilder(URI.create(url)).GET().build();

HttpResponse<InputStream> response = client.send(
        request, HttpResponse.BodyHandlers.ofInputStream());

try (InputStream body = response.body();
     OutputStream file = Files.newOutputStream(destination)) {
    copyBounded(body, file, maxDownloadBytes);
}
```

Response body stream phải được tiêu thụ hoặc đóng để giải phóng tài nguyên và cho phép client tái sử dụng connection theo contract. Trong production, kiểm tra status code và header trước khi ghi file; ghi vào file tạm rồi publish sau khi download hoàn tất; xóa file partial nếu có lỗi.

### 8.2. Upload bằng BodyPublisher

JDK `HttpRequest.BodyPublishers.ofFile(path)` có thể publish nội dung file mà không cần ứng dụng tự đọc toàn bộ file vào heap. Nếu tạo publisher từ `InputStream`, `BodyPublishers.ofInputStream(Supplier<InputStream>)` yêu cầu supplier có thể cung cấp stream mới khi publisher được subscribe lại; không trả cùng một stream đã cạn hoặc đã đóng.

Đặt timeout/deadline, giới hạn bytes và xử lý cancellation. Không xóa file nguồn trước khi publisher xác nhận request body không còn cần đọc file.

### 8.3. Response status và body error

Nếu server trả lỗi, body vẫn có thể chứa payload lớn. Không tự động đọc toàn bộ error body vào String để log. Giới hạn số byte đọc, truncate nội dung log và đóng body stream. Không log token, credential hoặc dữ liệu nhạy cảm.

## 9. Streaming JDBC và file I/O

### 9.1. JDBC ResultSet

Đối với query lớn, đọc `ResultSet` theo từng row/batch thay vì map tất cả thành `List`. `Statement.setFetchSize()` là hint cho driver; cách stream thực tế phụ thuộc database, driver và transaction/autocommit configuration.

Streaming ResultSet giữ connection, statement và cursor trong suốt quá trình tiêu thụ. Nếu consumer xử lý chậm, connection pool slot cũng bị giữ lâu. Có thể đọc một batch nhỏ thành DTO, đóng cursor/trả connection rồi xử lý batch ngoài transaction nếu semantics cho phép.

### 9.2. File I/O

Dùng `InputStream`/`OutputStream` hoặc `FileChannel` theo chunk. Với file output, nên ghi staging file, kiểm tra checksum/size rồi atomic move nếu filesystem hỗ trợ. Giới hạn tổng bytes và cleanup partial file khi cancellation hoặc lỗi.

### 9.3. Không để queue che giấu việc giữ connection

Nếu producer đọc `ResultSet` rồi put DTO vào queue, queue cần bounded. Khi queue đầy, producer sẽ dừng đọc nhưng vẫn giữ JDBC connection/cursor. Điều này có thể chấp nhận nếu batch ngắn và queue nhỏ; nếu consumer có thể chậm lâu, nên chia batch hoặc thiết kế checkpoint để trả connection sớm.

## 10. Chunking cho protocol và record lớn

Chunk boundary không nhất thiết trùng message boundary. Một TCP read có thể trả nửa frame, một frame hoặc nhiều frame. Parser phải tích lũy phần chưa đủ trong buffer bounded và chỉ emit frame hoàn chỉnh.

Đặt giới hạn:

- Max frame/record length trước khi cấp buffer theo length khai báo.
- Max tổng buffered bytes cho parser.
- Max số frame chờ consumer.
- Max nesting/decompression expansion nếu payload nén.
- Deadline chờ frame hoàn chỉnh.
- Hành vi khi EOF giữa frame: báo truncated input và hủy message.

Không cấp phát mảng theo length do peer gửi mà chưa kiểm tra. Một length rất lớn có thể gây allocation spike hoặc `OutOfMemoryError` ngay cả khi stream được đọc từng phần.

### 10.1. Ví dụ kiểm tra frame length

```java
static byte[] allocateFrame(int declaredLength, int maxFrameBytes)
        throws IOException {
    if (declaredLength < 0 || declaredLength > maxFrameBytes) {
        throw new IOException("Invalid frame length");
    }
    return new byte[declaredLength];
}
```

Trong protocol thực tế, có thể tránh cấp mảng toàn frame bằng cách stream payload theo chunk tới consumer. Nếu cần buffer toàn frame để xác minh checksum hoặc parse random access, giới hạn frame size và số frame đồng thời.

## 11. Cancellation, timeout và cleanup

Streaming có thể chạy lâu; request client disconnect hoặc deadline hết phải dừng pipeline. Cancellation nên lan từ downstream về upstream:

1. Đánh dấu operation canceled và ngừng nhận chunk mới.
2. Cancel task/future hoặc subscription theo API.
3. Đóng response/input stream và channel thuộc operation.
4. Dừng transform/compression khi có thể.
5. Đóng output, xóa file partial hoặc rollback destination.
6. Trả buffer/permit sau khi không còn consumer nào truy cập.
7. Ghi metric bytes đã xử lý và lý do dừng.

Không release buffer hoặc reference-counted object ngay khi caller gọi cancel nếu I/O/native callback vẫn có thể truy cập vùng nhớ. Chờ completion/cancel confirmation theo contract của API.

Timeout per-read không giới hạn tổng thời gian stream. Dùng deadline tổng và idle-progress timeout riêng; một peer gửi một byte định kỳ có thể giữ stream lâu dù mỗi lần read đều không timeout.

## 12. Reference counting và ownership của chunk

Một số framework networking dùng buffer reference-counted, ví dụ Netty `ByteBuf`. Khi ref count về 0, buffer có thể được trả về allocator/pool để tái sử dụng. Điều này giảm allocation nhưng yêu cầu ownership chính xác.

Quy tắc cơ bản:

- Component nhận buffer phải biết nó đang borrow một reference hay sở hữu reference.
- Component chịu trách nhiệm release reference đúng một lần sau khi dùng xong.
- Khi chuyển buffer sang callback/task bất đồng bộ mà lifecycle của callback vượt khỏi scope hiện tại, phải retain theo contract rồi release trong callback.
- Không truy cập buffer sau khi đã release reference cuối.
- Không release nhiều lần hoặc retain mà không release; cả hai đều gây lỗi hoặc leak.
- Không giữ buffer trong queue vô hạn; reference count có thể ngăn allocator tái sử dụng memory và làm off-heap tăng.

Ví dụ Netty mang tính minh họa ownership:

```java
// Handler nhận một ByteBuf và chỉ dùng đồng bộ trong scope này.
void handle(ByteBuf message) {
    try {
        process(message);
    } finally {
        message.release();
    }
}
```

Nếu framework quy định handler không sở hữu reference hoặc tự động release sau callback, ví dụ trên không áp dụng nguyên xi. Phải theo đúng ownership contract của pipeline/framework; không release một reference do component khác sở hữu.

### 12.1. Chuyển ownership sang task bất đồng bộ

Nếu callback chạy sau khi handler hiện tại kết thúc, cần retain trước khi chuyển giao và release trong callback khi hoàn tất:

```java
ByteBuf retained = message.retain();
try {
    executor.execute(() -> {
        try {
            processAsync(retained);
        } finally {
            retained.release();
        }
    });
} catch (RuntimeException submissionFailure) {
    // Task chưa nhận ownership nên caller phải release reference vừa retain.
    retained.release();
    throw submissionFailure;
}
```

Ví dụ giả định handler hiện tại vẫn chịu trách nhiệm release reference ban đầu theo framework contract. `retain()` tạo thêm một reference cho task; task release đúng reference của mình. Nếu submit task thất bại trước khi callback nhận ownership, phải release reference đã retain trong nhánh lỗi.

## 13. Retry và resume theo chunk

Retry toàn bộ stream từ đầu có thể lãng phí network, CPU và storage. Với file lớn, protocol hỗ trợ range/chunk upload có thể cho phép resume từ offset đã xác nhận.

Một thiết kế resume cần:

- Chunk index hoặc byte offset ổn định.
- Checksum từng chunk hoặc checksum tổng.
- Idempotency key/session ID cho upload.
- Server chỉ xác nhận chunk sau khi dữ liệu đã được lưu bền vững theo contract.
- Giới hạn số chunk pending và số retry.
- Expiry/cleanup cho session upload bỏ dở.
- Xử lý chunk trùng lặp và chunk đến sai thứ tự.

Không retry chunk chỉ dựa trên việc client không nhận được response; server có thể đã ghi chunk. Dùng chunk ID/idempotency và query trạng thái để xác định kết quả trước khi gửi lại.

## 14. Observability cho streaming

Theo dõi theo operation type và downstream, không gắn label bằng URL hoặc user ID tùy ý:

| Metric | Mục đích |
|---|---|
| Active streams | Số stream đang chạy |
| Bytes read/written | Lưu lượng thực tế |
| Chunk size distribution | Chunk có đúng cấu hình và workload không |
| Buffer bytes in-use | Bộ nhớ buffer đang được giữ |
| Queue depth/capacity | Backpressure và backlog |
| Producer blocked time | Producer bị chặn vì consumer chậm |
| Consumer processing latency | Stage nào xử lý chậm |
| Stream duration | Phát hiện stream giữ resource quá lâu |
| Cancel/timeout/error count | Đường kết thúc và lỗi |
| Partial file cleanup failure | File tạm còn sót sau lỗi |
| Ref count/leak diagnostics | Buffer reference bị giữ quá lâu nếu framework hỗ trợ |

Kết hợp heap allocation rate, GC pause, direct buffer pool usage, RSS/container memory, FD count và network/disk throughput. Nếu heap ổn nhưng RSS tăng, kiểm tra direct/native buffers, socket buffers và queue giữ payload.

## 15. Kiểm thử bounded streaming

Các bài kiểm thử cần bao gồm:

1. Payload nhỏ hơn, đúng bằng và lớn hơn max bytes.
2. Payload lớn hơn heap budget giả định nhưng stream vẫn chạy với buffer bounded.
3. Chunk cuối ngắn hơn buffer capacity.
4. Channel partial read/write và non-blocking write trả 0.
5. Consumer chậm hơn producer; queue không vượt capacity.
6. Nhiều stream đồng thời; tổng buffer bytes không vượt budget.
7. EOF giữa frame và length khai báo vượt max frame.
8. Client disconnect, timeout và cancellation giữa chunk.
9. Destination hết disk hoặc network write thất bại.
10. Async task chưa xong nhưng caller cố return/release buffer.
11. Reference count retain/release ở success, exception và submit failure.
12. Retry/resume chunk trùng lặp hoặc response ACK bị mất.
13. Stream transform/giải nén tạo output lớn hơn input.
14. Load test đo throughput, p95/p99 latency, allocation, GC, RSS và queue depth.

Sau test, xác nhận không còn buffer lease/reference bị giữ, queue được drain/cancel, stream và file handle được đóng, file partial được cleanup và memory trở về baseline sau khi tải kết thúc.

## 16. Những lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| `readAllBytes()` với payload lớn | Heap tăng theo toàn bộ payload | Stream theo chunk |
| Đọc chunk nhưng giữ tất cả trong `List<byte[]>` | Tổng memory vẫn tăng theo input | Consumer ngay hoặc spill-to-disk có quota |
| Dùng `buffer.length` thay vì số byte thực đọc | Ghi byte rác ở chunk cuối | Dùng `count` trả về từ read |
| Một lần channel write rồi bỏ buffer | Mất phần byte chưa ghi | Lặp `hasRemaining()` hoặc selector |
| Gọi `clear()` khi còn byte parser chưa xử lý | Mất dữ liệu dở dang | Dùng `compact()` |
| Queue không giới hạn | Backlog tăng tới OOM | Queue bounded và backpressure |
| Chunk lớn và concurrency cao | Nhân memory theo số stream | Tính byte budget và admission control |
| Return buffer khi async I/O chưa xong | Data race và dữ liệu bị ghi đè | Giữ lease đến completion |
| Cấp buffer theo length từ peer chưa kiểm tra | Allocation spike/OOM | Max frame/record trước khi allocate |
| Không đóng response body | Connection và stream bị giữ | Consume/close body đúng owner |
| Timeout chỉ theo từng read | Stream nhỏ giọt giữ resource vô hạn | Deadline tổng và idle-progress timeout |
| Release reference-counted buffer sai | Use-after-release hoặc memory leak | Ownership retain/release rõ ràng |

## 17. Checklist thiết kế streaming và chunking

Trước khi đưa pipeline vào production, hãy xác nhận:

1. Có xử lý dữ liệu theo chunk mà không tích lũy toàn bộ payload không?
2. Chunk size có được chọn theo benchmark và concurrency không?
3. Tổng buffer/queue memory có công thức budget rõ ràng không?
4. Có max bytes cho request, record, frame và output sau transform không?
5. Có giới hạn active streams, pending requests và tenant concurrency không?
6. Queue có bounded và producer có backpressure không?
7. Partial read/write, EOF và chunk cuối đã được xử lý đúng chưa?
8. Buffer ownership có rõ khi chuyển sang task/callback bất đồng bộ không?
9. Cancellation có dừng upstream/downstream và cleanup đúng lúc không?
10. Response body, file stream, channel và ResultSet có owner đóng rõ không?
11. Direct/ref-counted buffer có lifecycle và release contract đúng không?
12. Retry/resume có chunk ID, checksum, idempotency và expiry không?
13. Metric có active stream, bytes, chunk size, buffer bytes, queue depth và cancel không?
14. Đã test slow consumer, overload, disk full, disconnect, partial I/O và concurrent streams chưa?

## Kết luận

Streaming giúp memory phụ thuộc vào chunk size và số buffer đang giữ thay vì toàn bộ payload, nhưng chỉ hiệu quả khi pipeline bounded. Chọn chunk size theo benchmark, tính cả buffer và queue theo concurrency, giới hạn tổng bytes/record/frame, dùng queue hữu hạn và backpressure để producer không vượt khả năng consumer.

Xử lý partial read/write đúng contract, giữ phần byte chưa parse bằng `compact()`, đóng stream và channel theo ownership, truyền cancellation qua pipeline và chỉ trả buffer khi mọi consumer đã dừng truy cập. Với buffer reference-counted, retain/release đúng một lần theo ownership. Kết hợp memory budget, admission control và metrics để stream lớn vẫn vận hành ổn định mà không gom toàn bộ dữ liệu vào heap hoặc off-heap.
