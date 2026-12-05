# Đọc ghi theo khối và giới hạn kích thước bộ đệm

## Vì sao không nên đọc toàn bộ tệp vào bộ nhớ?

Một tệp có thể lớn hơn nhiều lần heap còn trống của ứng dụng. Nếu dùng `Files.readAllBytes()`, `InputStream.readAllBytes()` hoặc deserialize toàn bộ nội dung vào một collection, ứng dụng phải giữ gần như toàn bộ dữ liệu cùng lúc. Khi nhiều request xử lý tệp đồng thời, lượng heap tăng theo kích thước tệp nhân với số tác vụ đang chạy. Việc tạo thêm bản sao để decode, transform hoặc serialize có thể làm peak memory tăng nhiều lần nữa.

Đọc ghi theo khối (chunked I/O) chia dữ liệu thành các phần có kích thước giới hạn. Mỗi lần đọc lấp đầy một buffer; ứng dụng xử lý hoặc ghi phần dữ liệu đó rồi tái sử dụng buffer cho phần tiếp theo. Bộ nhớ cần cho luồng xử lý vì vậy phụ thuộc chủ yếu vào kích thước buffer và số buffer mỗi tác vụ, thay vì tổng kích thước tệp.

Trong quản lý tài nguyên runtime, cần thiết kế đồng thời ba giới hạn: **kích thước tối đa của dữ liệu được chấp nhận, kích thước buffer cho mỗi luồng I/O và số luồng I/O có thể chạy đồng thời**. Buffer nhỏ quá làm tăng số lần gọi I/O; buffer quá lớn làm tăng memory footprint và có thể làm cạn heap/off-heap khi concurrency cao.

## 1. Đọc theo khối hoạt động như thế nào?

Một luồng xử lý tuần tự thường gồm các bước:

1. Mở file hoặc stream và nhận ownership của handle tương ứng.
2. Cấp phát một buffer có kích thước cố định.
3. Đọc tối đa số byte mà buffer còn chứa được.
4. Xử lý đúng số byte vừa đọc.
5. Ghi kết quả hoặc chuyển phần dữ liệu đó sang bước tiếp theo.
6. Tái sử dụng buffer cho lần đọc kế tiếp.
7. Đóng stream/channel trong mọi đường kết thúc.

```mermaid
flowchart TD
    A[Mở input và output] --> B[Cấp phát buffer giới hạn]
    B --> C[Đọc tối đa buffer capacity]
    C --> D{Có byte được đọc?}
    D -->|EOF| H[Đóng resource]
    D -->|Có| E[Validate và xử lý đúng số byte]
    E --> F[Ghi output hoặc chuyển chunk]
    F --> G[Reset/tái sử dụng buffer]
    G --> C
    H --> I[Hoàn tất]
```

Buffer là vùng nhớ tạm, không phải nơi lưu toàn bộ tệp. Nếu một bước downstream giữ lại chunk để xử lý bất đồng bộ, ownership của chunk phải được chuyển rõ ràng hoặc dữ liệu phải được copy vào buffer riêng; không tái sử dụng buffer khi consumer vẫn đang đọc nó.

### 1.1. Kích thước buffer độc lập với kích thước tệp

Một tệp 5 GiB có thể được xử lý bằng buffer 64 KiB nếu thuật toán làm việc tuần tự. Tăng buffer lên 1 MiB không làm tệp nhỏ đi hay thay đổi giới hạn dữ liệu được chấp nhận; nó chỉ thay đổi lượng dữ liệu xử lý mỗi lần gọi và memory footprint của từng tác vụ.

Kích thước buffer phải được chọn theo workload, filesystem, thiết bị, API, chi phí syscall, số tác vụ đồng thời và yêu cầu latency. Không có một giá trị tối ưu cho mọi ứng dụng.

## 2. Đọc InputStream bằng buffer có giới hạn

`InputStream.read(byte[])` có thể trả về ít byte hơn kích thước buffer. Giá trị trả về là số byte thực sự đọc được; `-1` biểu thị EOF. Không được giả định một lần `read()` sẽ lấp đầy buffer.

Ví dụ copy tệp bằng buffer 64 KiB:

```java
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.file.Files;
import java.nio.file.Path;

void copyFile(Path source, Path target) throws IOException {
    byte[] buffer = new byte[64 * 1024];

    try (InputStream input = Files.newInputStream(source);
         OutputStream output = Files.newOutputStream(target)) {
        int bytesRead;
        while ((bytesRead = input.read(buffer)) != -1) {
            output.write(buffer, 0, bytesRead);
        }
    }
}
```

Mỗi vòng lặp chỉ ghi đúng `bytesRead` byte. Phần còn lại trong buffer có thể chứa dữ liệu cũ từ lần trước và không được ghi ra output. `try-with-resources` bảo đảm cả input và output được đóng nếu đọc/ghi thành công hoặc phát sinh exception.

### 2.1. Không dùng số byte yêu cầu thay cho số byte thực đọc

Đoạn code sau là sai:

```java
int n = input.read(buffer);
output.write(buffer, 0, buffer.length); // Sai nếu n < buffer.length.
```

Nó có thể ghi phần đuôi còn sót từ lần đọc trước hoặc byte chưa được khởi tạo theo logic mong muốn. Phải dùng `output.write(buffer, 0, n)`.

### 2.2. BufferedInputStream và BufferedOutputStream

`BufferedInputStream` và `BufferedOutputStream` gom các thao tác nhỏ vào buffer nội bộ, giảm số lần gọi xuống lớp I/O bên dưới. Có thể đặt kích thước buffer khi khởi tạo:

```java
int bufferSize = 64 * 1024;

try (InputStream input = new BufferedInputStream(
             Files.newInputStream(source), bufferSize);
     OutputStream output = new BufferedOutputStream(
             Files.newOutputStream(target), bufferSize)) {
    input.transferTo(output);
}
```

`transferTo()` đọc đến EOF và ghi toàn bộ nội dung. Ví dụ này phù hợp khi kích thước tệp đã được giới hạn ở tầng khác hoặc nguồn tin cậy. Nếu cần enforce max bytes trong lúc đọc, dùng vòng lặp có đếm byte như mục 5.

Không xếp nhiều lớp buffering lên nhau theo thói quen. Ví dụ `BufferedInputStream` đã có buffer nội bộ; nếu code còn tạo một mảng lớn để đọc từng chunk, tổng bộ nhớ mỗi tác vụ gồm cả hai vùng. Chỉ thêm buffer khi có lý do đo đạc rõ ràng.

### 2.3. Khi nào cần flush?

`BufferedOutputStream` giữ dữ liệu trong bộ đệm cho đến khi buffer đầy, gọi `flush()` hoặc đóng stream. Không cần `flush()` sau từng chunk thông thường vì sẽ làm mất lợi ích buffering và tăng số lần ghi xuống lớp dưới.

Gọi `flush()` khi cần đẩy dữ liệu buffered tới stream bên dưới trước khi tiếp tục một bước phụ thuộc vào dữ liệu đó. `flush()` không đồng nghĩa dữ liệu đã bền vững trên thiết bị lưu trữ; nếu yêu cầu durability, cần xem thêm API như `FileChannel.force()` và semantics của filesystem.

## 3. Giới hạn kích thước dữ liệu khi đọc

Buffer cố định giới hạn bộ nhớ tạm, nhưng không tự giới hạn tổng dung lượng được đọc. Một file rất lớn vẫn có thể khiến task chạy rất lâu, tiêu thụ I/O, CPU và storage. Cần đặt `maxBytes` hoặc giới hạn nghiệp vụ cho tổng dữ liệu.

Ví dụ copy có giới hạn tổng số byte:

```java
static long copyBounded(
        InputStream input,
        OutputStream output,
        long maxBytes) throws IOException {

    if (maxBytes < 0) {
        throw new IllegalArgumentException("maxBytes must be non-negative");
    }

    byte[] buffer = new byte[64 * 1024];
    long total = 0;
    int n;

    while ((n = input.read(buffer)) != -1) {
        if (n > maxBytes - total) {
            throw new IOException("Input exceeds configured size limit");
        }

        output.write(buffer, 0, n);
        total += n;
    }

    return total;
}
```

Phép kiểm tra `n > maxBytes - total` tránh cộng `total + n` trước khi kiểm tra giới hạn, nhờ đó không dựa vào phép cộng có thể overflow. Khi vượt giới hạn, ví dụ ném exception; caller cần xóa file tạm hoặc rollback output chưa hoàn chỉnh theo chính sách của ứng dụng.

### 3.1. Kiểm tra Files.size() chưa đủ

Có thể kiểm tra kích thước file trước khi đọc:

```java
long size = Files.size(path);
if (size > maxBytes) {
    throw new IOException("File is too large");
}
```

Đây là bước từ chối sớm hữu ích, nhưng không thay thế giới hạn trong lúc đọc. File có thể thay đổi sau khi kiểm tra; một stream có thể không cung cấp kích thước; dữ liệu có thể đến từ pipe, socket hoặc nguồn ảo. Vì vậy, với dữ liệu không hoàn toàn tin cậy, vẫn phải đếm byte thực tế.

### 3.2. Giới hạn số record và kích thước từng record

Nếu file chứa record có độ dài biến đổi, chỉ giới hạn tổng file là chưa đủ. Một record đơn lẻ quá lớn có thể buộc parser cấp phát một mảng lớn. Cần có:

- Max bytes cho toàn bộ file/stream.
- Max bytes cho một record hoặc frame.
- Max số record.
- Max độ sâu hoặc kích thước cấu trúc parse nếu định dạng có object graph lồng nhau.
- Timeout/deadline cho toàn bộ thao tác.

Khi đọc length-prefix, validate độ dài trước khi cấp phát:

```java
int length = readRecordLength(input);
if (length < 0 || length > MAX_RECORD_BYTES) {
    throw new IOException("Invalid record length");
}

byte[] record = new byte[length];
readFully(input, record);
```

`readFully` cần lặp cho đến khi đủ byte hoặc EOF; một lần `read()` không bảo đảm lấp đầy `record`.

## 4. Chọn kích thước buffer

### 4.1. Đánh đổi giữa số lần I/O và memory footprint

Buffer nhỏ:

- Giảm bộ nhớ tạm trên mỗi tác vụ.
- Có thể tăng số lần gọi `read`/`write` và overhead vòng lặp.
- Có thể phù hợp với nhiều tác vụ đồng thời hoặc thiết bị có đặc tính riêng.

Buffer lớn:

- Có thể giảm số lần gọi và cải thiện throughput trong một số workload.
- Tăng memory mỗi tác vụ.
- Có thể làm cache locality kém hoặc lãng phí bộ nhớ khi chỉ xử lý một phần.
- Tăng tổng memory nếu số tác vụ đồng thời lớn.

Các kích thước như 8 KiB, 16 KiB, 64 KiB hoặc 128 KiB thường được dùng làm điểm bắt đầu benchmark, không phải chuẩn bắt buộc. Cần đo trên filesystem, storage, OS, JDK và workload thực tế.

### 4.2. Tính memory theo concurrency

Nếu mỗi tác vụ giữ `k` buffer, mỗi buffer có kích thước `B`, và có `N` tác vụ đồng thời, bộ nhớ buffer gần đúng là:

\[
M_{buffers}=N\times k\times B
\]

Ví dụ có 80 tác vụ cùng chạy, mỗi tác vụ giữ một buffer đọc 64 KiB và một buffer ghi 64 KiB:

\[
M_{buffers}=80\times2\times64\ KiB=10\ MiB
\]

Con số này chỉ tính hai mảng buffer. Chưa tính buffer nội bộ của stream, object task, request context, page cache, direct buffer, metadata, output staging và dữ liệu được parser giữ lại.

Nếu mỗi task vô tình giữ thêm toàn bộ input 8 MiB, 80 task có thể giữ 640 MiB payload, lớn hơn rất nhiều so với 10 MiB buffer. Chunked I/O chỉ có tác dụng khi pipeline không tích lũy lại toàn bộ dữ liệu ở bước sau.

### 4.3. Buffer heap hay direct?

`byte[]` và `ByteBuffer.allocate()` dùng heap. `ByteBuffer.allocateDirect()` cấp vùng dữ liệu ngoài heap theo cơ chế JVM. Direct buffer có thể hữu ích với một số đường I/O, nhưng allocation/cleanup có chi phí và memory đó vẫn tiêu thụ ngân sách process/container.

Không chuyển mọi buffer sang direct chỉ vì muốn giảm heap. Hãy benchmark cả throughput, CPU, GC, direct memory, RSS và cleanup. Nếu dùng direct buffer pool, đặt capacity tối đa và quản lý lease; không trả buffer khi I/O bất đồng bộ còn truy cập vùng nhớ.

## 5. Đọc ghi với FileChannel và ByteBuffer

`FileChannel` hỗ trợ đọc/ghi dữ liệu qua `ByteBuffer`. `ByteBuffer` có các thuộc tính position, limit và capacity; cần dùng `flip()`, `clear()` hoặc `compact()` đúng theo trạng thái buffer.

Ví dụ copy file theo khối với buffer heap:

```java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

void copyWithChannel(Path source, Path target) throws IOException {
    ByteBuffer buffer = ByteBuffer.allocate(64 * 1024);

    try (FileChannel input = FileChannel.open(
                 source, StandardOpenOption.READ);
         FileChannel output = FileChannel.open(
                 target,
                 StandardOpenOption.CREATE,
                 StandardOpenOption.TRUNCATE_EXISTING,
                 StandardOpenOption.WRITE)) {

        while (true) {
            buffer.clear();
            int bytesRead = input.read(buffer);
            if (bytesRead == -1) {
                break;
            }

            buffer.flip();
            while (buffer.hasRemaining()) {
                output.write(buffer); // write có thể ghi ít hơn số byte còn lại.
            }
        }
    }
}
```

Sau `read()`, buffer ở chế độ ghi với `position` nằm sau byte vừa nhận. `flip()` đặt limit tại vị trí đó và position về zero để output đọc đúng phần dữ liệu. `FileChannel.write()` có thể ghi ít hơn số byte còn lại, nên phải lặp khi `buffer.hasRemaining()`.

### 5.1. Không bỏ qua partial write

Một lần `WritableByteChannel.write(buffer)` không đảm bảo ghi hết buffer. Nếu bỏ qua vòng lặp, phần byte chưa ghi có thể bị mất khi buffer được `clear()` cho chunk tiếp theo.

Với non-blocking channel, write có thể trả về zero khi chưa thể ghi thêm; không nên busy-spin. Dùng `Selector` hoặc cơ chế readiness thích hợp để chờ channel có thể ghi rồi tiếp tục. Ví dụ FileChannel ở trên là luồng file blocking.

### 5.2. `transferTo()` và `transferFrom()`

`FileChannel.transferTo()`/`transferFrom()` có thể chuyển dữ liệu hiệu quả hơn trong một số trường hợp, nhưng một lần gọi không nhất thiết chuyển hết số byte yêu cầu. Caller cần lặp cho đến khi hoàn tất hoặc không còn tiến triển theo contract của channel.

Ví dụ:

```java
long position = 0;
long size = input.size();

while (position < size) {
    long transferred = input.transferTo(position, size - position, output);
    if (transferred == 0) {
        // Cần xử lý theo loại channel; không lặp vô hạn không có tiến triển.
        break;
    }
    position += transferred;
}
```

Đoạn code minh họa cập nhật offset theo số byte thực chuyển. Nếu dừng vì `transferred == 0`, caller cần chọn fallback copy bằng buffer hoặc chờ readiness tùy loại channel; không được coi file đã copy hoàn chỉnh nếu `position < size`.

## 6. Buffering, flush và durability

Buffering gom nhiều thao tác nhỏ thành các lần đọc/ghi lớn hơn. Nó có thể tồn tại ở nhiều lớp:

- Buffer trong code ứng dụng (`byte[]` hoặc `ByteBuffer`).
- `BufferedInputStream`/`BufferedOutputStream`.
- Buffer trong thư viện codec hoặc serialization.
- Page cache của hệ điều hành.
- Cache của thiết bị lưu trữ.

Các lớp này có mục tiêu khác nhau. Tạo thêm buffer ở mọi lớp có thể làm tăng memory và copy mà không cải thiện throughput. Hãy đo số byte mỗi lần I/O, syscall rate, CPU, allocation và latency để quyết định.

`flush()` đẩy dữ liệu khỏi buffer của stream xuống lớp dưới, nhưng không bảo đảm dữ liệu đã được ghi bền vững trên thiết bị. Với yêu cầu durability, `FileChannel.force(true)` có thể yêu cầu cập nhật nội dung và metadata tới storage theo contract; hành vi cuối cùng vẫn phụ thuộc filesystem, OS và thiết bị.

## 7. Giới hạn buffer trong hệ thống nhiều tác vụ

Một buffer 1 MiB có thể không đáng kể trong một tác vụ đơn lẻ, nhưng 500 tác vụ cùng giữ hai buffer như vậy cần khoảng 1 GiB chỉ cho các mảng đó. Do đó, buffer size phải gắn với concurrency budget.

### 7.1. Ngân sách buffer toàn hệ thống

Có thể lập ngân sách theo công thức:

\[
B_{total}=N_{active}\times B_{perTask}+B_{shared}+B_{queue}
\]

Trong đó:

- `N_active`: số tác vụ I/O đang giữ buffer.
- `B_perTask`: tổng buffer riêng cho một tác vụ.
- `B_shared`: buffer/pool dùng chung và vùng staging.
- `B_queue`: dữ liệu hoặc buffer mà queue giữ cho task chưa chạy.

Nếu queue giữ toàn bộ payload thay vì chỉ metadata/ID, `B_queue` có thể lớn hơn phần buffer của worker. Bounded worker count mà queue unbounded vẫn có thể làm heap tăng không giới hạn.

### 7.2. Chọn buffer theo memory budget

Giả sử ngân sách heap dành cho I/O buffer là 96 MiB, mỗi tác vụ giữ một buffer đọc và một buffer ghi, concurrency tối đa 192. Khi đó buffer size tối đa theo phép tính sơ bộ là:

\[
B\le\frac{96\ MiB}{192\times2}=256\ KiB
\]

Đây là trần toán học cho phần buffer được tính, không phải cấu hình khuyến nghị ngay. Cần dành chỗ cho object graph, queue, stream wrapper và các thành phần khác; thực tế có thể chọn buffer nhỏ hơn và kiểm thử throughput.

### 7.3. Giới hạn số buffer đang mượn

Nếu dùng pool, hãy giới hạn tổng capacity chứ không chỉ giới hạn số lần cấp phát. Ví dụ pool có 100 buffer nhưng mỗi buffer có thể được resize lên hàng chục MiB thì tổng memory vẫn không kiểm soát được.

Một lease nên có contract:

- Chỉ borrower hiện tại được sử dụng buffer.
- Lease được trả đúng một lần.
- Không trả buffer khi asynchronous I/O còn truy cập.
- Buffer có kích thước tối đa và pool có tổng capacity tối đa.
- Nếu pool cạn, caller chờ trong thời hạn hoặc nhận lỗi overload.

## 8. Quản lý File Descriptor và vòng đời file I/O

Mở file/socket thường tiêu thụ file descriptor ở cấp process. Mỗi stream/channel/socket cần được đóng đúng lúc để tránh descriptor leak.

### 8.1. try-with-resources

```java
try (InputStream input = Files.newInputStream(path)) {
    processInChunks(input);
}
```

`InputStream`, `OutputStream`, `FileChannel` và nhiều resource I/O triển khai `AutoCloseable`/`Closeable`, nên có thể dùng try-with-resources. Khi mở nhiều resource, khai báo trong cùng khối để tất cả được đóng theo thứ tự ngược khi thoát.

Không chỉ đóng ở happy path. Exception trong lúc parse, ghi output, timeout hoặc cancellation cũng phải đi qua cleanup. Với resource do caller truyền vào, cần xác định API có nhận ownership hay chỉ mượn; không tự đóng resource mà contract không trao quyền sở hữu.

### 8.2. Các nguyên nhân FD leak

- Mở stream/channel nhưng quên đóng trong nhánh exception.
- Duyệt `Files.list()`/`Files.walk()` mà không đóng stream trả về.
- Mỗi request mở file/socket mới nhưng giữ reference trong cache/registry.
- Không đóng response body stream hoặc archive entry.
- Task bị cancel nhưng I/O resource không được đóng theo API.
- Retry mở resource mới trước khi đóng resource của lần trước.

### 8.3. Theo dõi giới hạn descriptor

Trên Linux, có thể xem số descriptor mở bằng:

```bash
ls /proc/<pid>/fd | wc -l
```

Giới hạn process thường liên quan `RLIMIT_NOFILE`; xem bằng `ulimit -n` trong shell của process hoặc công cụ vận hành phù hợp. Khi số FD tiến gần giới hạn, ứng dụng có thể gặp lỗi mở file/socket như `Too many open files`.

Không tăng giới hạn FD để che leak. Trước hết, xác định loại descriptor tăng, owner và đường cleanup. Nếu workload hợp lệ cần nhiều file/socket đồng thời, mới điều chỉnh limit cùng với memory, kernel và container budget.

## 9. I/O đồng thời và backpressure

Chunked I/O giới hạn buffer của mỗi task nhưng không tự giới hạn số task. Cần kết hợp:

- Bounded executor hoặc giới hạn in-flight I/O.
- Queue capacity hữu hạn.
- Max bytes cho mỗi file/stream.
- Max bytes tổng theo tenant hoặc request window.
- Acquisition timeout cho file/connection/buffer pool.
- Backpressure/rejection khi vượt capacity.
- Deadline tổng để task không giữ descriptor và buffer vô hạn.

Nếu producer đọc file nhanh hơn consumer xử lý, queue chunk có thể tích lũy và làm mất lợi ích streaming. Một pipeline nên giới hạn số chunk đang in-flight và chỉ đọc chunk tiếp theo khi downstream có capacity.

### 9.1. Producer-consumer với queue bounded

Với pipeline nhiều stage, có thể dùng queue bounded để giới hạn số chunk chờ. Khi queue đầy, producer phải chờ trong thời hạn hoặc dừng đọc; không tiếp tục materialize chunk mới rồi xếp vào một danh sách khác không giới hạn.

Nếu mỗi chunk có kích thước `B` và queue có capacity `Q`, bộ nhớ payload tối đa trong queue gần đúng `Q × B`, chưa tính object wrapper. Với nhiều producer/consumer, cần tính tổng buffer đang được producer tạo, queue giữ và consumer xử lý.

### 9.2. Không giữ descriptor trong lúc chờ không cần thiết

Nếu một task đọc xong dữ liệu cần thiết rồi mới chờ một dependency chậm, hãy đóng file/channel trước khi chờ nếu dữ liệu đã được copy sang vùng sở hữu an toàn. Với file lớn, không copy toàn bộ lên heap chỉ để đóng file; có thể xử lý theo chunk và trả resource theo từng giai đoạn.

## 10. Đọc dữ liệu dạng text và charset

Chunked byte I/O và xử lý text cần chú ý ranh giới ký tự. Một ký tự UTF-8 có thể chiếm nhiều byte; ranh giới giữa hai chunk có thể cắt giữa một sequence nhiều byte.

Không decode từng chunk độc lập bằng `new String(bytes, UTF_8)` nếu chunk có thể kết thúc giữa một ký tự. Cách đó có thể thay thế byte lỗi hoặc làm hỏng dữ liệu. Dùng `InputStreamReader` với `CharsetDecoder` để decoder giữ lại byte chưa đủ cho ký tự tiếp theo, hoặc dùng `CharsetDecoder` trực tiếp và xử lý trạng thái giữa các lần decode.

Ví dụ đọc text theo ký tự với reader có buffer:

```java
try (BufferedReader reader = Files.newBufferedReader(
        path, StandardCharsets.UTF_8)) {
    char[] chars = new char[16 * 1024];
    int count;
    while ((count = reader.read(chars)) != -1) {
        processText(chars, count);
    }
}
```

Ở đây buffer là `char[]`, không phải byte array; số ký tự và số byte không giống nhau. Nếu cần giới hạn kích thước đầu vào theo byte, phải đếm byte ở tầng stream trước hoặc trong lúc decode.

## 11. Đo lường và tinh chỉnh

Không chọn buffer chỉ dựa trên cảm giác. Benchmark cần đo:

| Chỉ số | Câu hỏi cần trả lời |
|---|---|
| Throughput | Bao nhiêu MiB/s ở mỗi buffer size? |
| Latency | p95/p99 của một file/request thay đổi thế nào? |
| CPU | Số lần gọi, copy và xử lý buffer tiêu thụ bao nhiêu CPU? |
| Heap allocation | Có tạo mảng mới mỗi chunk hay tái sử dụng buffer? |
| GC | Allocation rate và GC pause thay đổi ra sao? |
| Direct memory | Buffer pool capacity/used có tăng theo concurrency không? |
| FD count | Số descriptor có quay về baseline sau khi task kết thúc không? |
| Queue | Chunk/task backlog và oldest age có ổn định không? |
| Error/timeout | Có lỗi vượt max bytes, disk full hoặc I/O timeout không? |

### 11.1. Benchmark có kiểm soát

1. Dùng cùng file, filesystem, storage và cache condition khi so sánh.
2. Thử nhiều buffer size, ví dụ 8, 16, 64 và 128 KiB.
3. Đo cả một tác vụ và nhiều tác vụ đồng thời.
4. Dùng payload nhỏ, trung bình và lớn.
5. Đo warm cache và cold cache nếu cả hai trạng thái có ý nghĩa.
6. Ghi throughput, p95/p99, CPU, allocation, GC, RSS và FD count.
7. Kiểm tra output đúng byte bằng checksum hoặc so sánh nội dung.
8. Chạy đủ lâu để phát hiện descriptor/buffer không được trả.

Không kết luận từ một lần chạy duy nhất. Kết quả chịu ảnh hưởng của page cache, thiết bị, background I/O, JIT và trạng thái filesystem.

## 12. Các lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Dùng `readAllBytes()` cho file lớn | Heap tăng theo kích thước file | Đọc theo chunk với buffer cố định |
| Giả định `read()` lấp đầy buffer | Dữ liệu bị thiếu hoặc xử lý byte cũ | Dùng số byte trả về và xử lý EOF |
| Ghi toàn bộ buffer sau một lần read | Ghi thêm byte cũ/không hợp lệ | Ghi đúng `bytesRead` |
| Không lặp khi FileChannel write partial | Mất phần dữ liệu chưa ghi | Lặp khi `buffer.hasRemaining()` |
| Dùng buffer quá lớn cho mọi task | Concurrency cao làm cạn heap | Tính `N × buffers/task × size` |
| Chỉ giới hạn buffer, không giới hạn file | Task có thể chạy vô hạn hoặc tiêu thụ I/O quá lâu | Đặt max bytes và deadline |
| Tin hoàn toàn vào `Files.size()` | File/stream có thể thay đổi hoặc không có size | Đếm byte thực tế trong lúc đọc |
| Layer nhiều buffer không đo đạc | Tăng memory và copy | Chọn một lớp buffering phù hợp |
| Flush sau mỗi chunk | Giảm hiệu quả buffering | Flush theo ranh giới cần thiết |
| Decode UTF-8 từng chunk độc lập | Hỏng ký tự bị chia qua ranh giới | Dùng Reader/CharsetDecoder có state |
| Queue chunk không giới hạn | Streaming biến thành backlog giữ heap | Bounded queue và backpressure |
| Quên đóng stream/channel | FD leak, cạn giới hạn process | try-with-resources và ownership rõ |
| Trả direct buffer khi I/O còn chạy | Data race/use-after-reuse | Giữ lease đến completion |

## 13. Checklist thiết kế block I/O

Trước khi triển khai, hãy xác nhận:

1. Tổng kích thước file/stream tối đa được phép là bao nhiêu?
2. Có giới hạn kích thước từng record/frame không?
3. Buffer size có được benchmark theo workload không?
4. Mỗi task giữ bao nhiêu buffer và tổng memory ở concurrency tối đa là bao nhiêu?
5. Có buffer nội bộ nào khác trong stream, parser hoặc codec không?
6. Code có xử lý partial read, EOF và partial write đúng không?
7. Pipeline có queue bounded và backpressure không?
8. Output có được flush/force theo durability requirement không?
9. Text decoder có xử lý ký tự bị chia qua ranh giới chunk không?
10. Mọi stream/channel/file descriptor có owner và cleanup path không?
11. Timeout/deadline có giới hạn thao tác chờ và toàn bộ task không?
12. Đã đo throughput, p95/p99, CPU, GC, memory, FD count và queue depth chưa?
13. Đã kiểm tra file lớn, file rỗng, EOF giữa record, lỗi ghi và cancellation chưa?

## Kết luận

Đọc ghi theo khối giúp xử lý tệp lớn với bộ nhớ tạm có giới hạn. Buffer size quyết định lượng dữ liệu xử lý mỗi lần; max bytes giới hạn tổng dữ liệu được chấp nhận; concurrency quyết định có bao nhiêu buffer và descriptor được giữ đồng thời. Cả ba phải được thiết kế cùng nhau.

Hãy dùng vòng lặp đọc/ghi đúng số byte thực tế, xử lý partial write, giới hạn tổng byte và kích thước record, tránh buffer layering không cần thiết, đóng stream/channel theo ownership và dùng queue bounded để tạo backpressure. Đo throughput, latency, allocation, GC, direct memory và file descriptor ở nhiều mức concurrency trước khi chốt buffer size. Như vậy, ứng dụng có thể xử lý file lớn mà không để bộ nhớ tạm, queue hoặc descriptor tăng vượt ngân sách runtime.
