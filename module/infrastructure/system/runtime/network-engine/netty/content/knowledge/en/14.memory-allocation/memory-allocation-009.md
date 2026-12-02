# Truyền tệp bằng FileRegion và điều kiện áp dụng

Trong module **`RUNTIME_NETWORK_ENGINE_NETTY`**, chúng ta xây dựng client/server mạng bất đồng bộ bằng Netty, hiểu `EventLoop`, `Channel`, pipeline handler, codec, TCP/UDP; đồng thời thực hành quản lý `ByteBuf`, reference counting, backpressure, TLS, kiểm thử `EmbeddedChannel` và tránh chặn event loop. Ở chương **Cấp phát bộ nhớ**, một bài toán hiệu năng quan trọng là **gửi tệp lớn mà không giữ toàn bộ nội dung tệp trong bộ nhớ ứng dụng**.

`FileRegion` của Netty mô tả **một vùng byte của tệp** để transport truyền ra Channel. `DefaultFileRegion` cho phép Netty khai thác cơ chế truyền ít sao chép, chẳng hạn `FileChannel.transferTo(...)` hoặc cơ chế `sendfile` trên một số nền tảng. Nhưng **FileRegion không mặc nhiên đồng nghĩa zero-copy**, đặc biệt khi có TLS, nén, biến đổi nội dung, pipeline không hỗ trợ hoặc transport không có khả năng tương ứng.

Bài này giải thích chính xác `position`, `count`, `transferred`, điều kiện sử dụng, quản lý reference count và vòng đời tệp; minh họa cả TCP server/client, phương án `ChunkedWriteHandler`, kiểm thử `EmbeddedChannel` và cách quan sát backpressure.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt `FileRegion`/`DefaultFileRegion` với `ByteBuf` và `ChunkedInput`.
2. Hiểu đường truyền *zero-copy/reduced-copy* và các điều kiện thực tế phụ thuộc OS, transport, pipeline và TLS.
3. Sử dụng `position()`, `count()` và `transferred()` để mô tả vùng tệp, tránh nhầm offset với length.
4. Gửi dữ liệu tệp nhị phân bằng Netty TCP NIO mà không đọc nguyên tệp vào một `byte[]` tại server.
5. Xử lý `ChannelFuture` khi transfer thành công/thất bại và không đánh đồng kết quả ghi với ACK nghiệp vụ.
6. Bảo đảm ownership của `DefaultFileRegion`, `FileChannel` và những buffer phát sinh trong pipeline.
7. Chọn streaming `ByteBuf` với `ChunkedWriteHandler`/`ChunkedNioFile` khi phải đi qua TLS hoặc biến đổi nội dung.
8. Kiểm soát concurrent downloads, pending writes, file descriptors, timeout và client chậm.
9. Bảo vệ file path/range, phân biệt kiểm thử logic bằng `EmbeddedChannel` và kiểm thử transport thực tế.
10. Đo lợi ích qua throughput, CPU, memory, latency và tài nguyên, không kết luận chỉ từ tên API.

## 2. FileRegion là gì?

`io.netty.channel.FileRegion` là interface biểu diễn **vùng dữ liệu từ một tệp** có thể được truyền qua Channel thích hợp. Nó thực hiện `ReferenceCounted`; caller có trách nhiệm xác định quyền sở hữu trong suốt quá trình tạo, ghi và dọn tài nguyên.

Một implementation thông dụng là `io.netty.channel.DefaultFileRegion`:

```java
import io.netty.channel.DefaultFileRegion;
import io.netty.channel.FileRegion;

FileRegion region = new DefaultFileRegion(
    file, 0L, file.length()
);

channel.writeAndFlush(region);
```

Trong ví dụ, `file` là `java.io.File` được kiểm tra và cho phép truy cập, còn `channel` là TCP Channel đã kết nối. Đoạn trích mới minh họa đường thành công; ứng dụng thực cần kiểm tra file size, quyền truy cập, kết quả write future và cleanup nếu **chưa bàn giao** region.

`FileRegion` **không phải `ByteBuf`**. Nó không có `readableBytes()` để đọc toàn bộ nội dung file trong handler. Nó giữ thông tin về **dải tệp cần gửi và trạng thái transfer**, để transport tự quyết định cách chuyển bytes thích hợp.

### Vì sao không đọc nguyên tệp vào ByteBuf?

```text
Cách nạp toàn bộ:
file -> Files.readAllBytes -> byte[] -> ByteBuf -> TCP socket
                  |
                  +-- có thể giữ tệp và nhiều bản sao trong RAM

Cách mô tả vùng tệp:
file / range -> DefaultFileRegion -> Netty transport -> TCP socket
                                             |
                                             +-- nếu đủ điều kiện,
                                                 ít copy qua user space
```

Một file 2 GiB không nên bắt ứng dụng tạo mảng 2 GiB cho mỗi client. `FileRegion` cho phép biểu diễn đoạn dữ liệu lớn mà **không phải materialize toàn bộ payload trong bộ nhớ user-space của server**. Tuy vậy, OS page cache, socket send buffer, descriptor và metadata của các lượt truyền vẫn tiêu tốn tài nguyên.

## 3. API và ngữ nghĩa của một FileRegion

| API | Ý nghĩa | Tránh hiểu nhầm |
|---|---|---|
| `position()` | Offset bắt đầu tính từ byte 0 của tệp | Không phải số byte đã gửi |
| `count()` | **Độ dài** của dải tệp cần truyền | Không phải end offset |
| `transferred()` | Số byte đã chuyển theo hợp đồng FileRegion | Không phải xác nhận client đã lưu file |
| `transferTo(target, position)` | Chuyển một phần dải tệp sang `WritableByteChannel`; tham số position là offset **tương đối trong region** | Không phải API để handler tự gọi khi Netty đã quản lý write |
| `refCnt()` | Số tham chiếu của region theo hợp đồng `ReferenceCounted` | Không phải progress |
| `retain()/release()` | Thêm/trả quyền sở hữu đối tượng | Không phải tăng throughput |
| `touch(hint)` | Gợi ý chẩn đoán lifetime khi được hỗ trợ | Không thêm reference |

Ví dụ:

```text
File size:               1000 bytes
Region position:         200
Region count:            300
Phạm vi truyền:          [200, 500)
Byte đầu tiên của range:  file offset 200
Byte cuối của range:     file offset 499

Khi đã transfer 128 bytes:
Byte tiếp theo ở file offset 200 + 128 = 328
```

`position` và `count` không phải cặp `start/end`. Nếu client yêu cầu từ byte 200 với length 300 thì `count=300`, **không phải 500**.

### Validate range mà không gây overflow

```java
import java.nio.file.Files;
import java.nio.file.Path;

static void validateRange(Path path, long start, long length)
        throws java.io.IOException {
    if (!Files.isRegularFile(path) ||
            !Files.isReadable(path)) {
        throw new java.io.IOException(
            "File is not readable or not regular"
        );
    }

    long size = Files.size(path);
    if (start < 0 || length < 0 ||
            start > size || length > size - start) {
        throw new IllegalArgumentException("Invalid range");
    }
}
```

Kiểm tra `length > size - start` sau khi đã kiểm tra `start <= size` tránh cộng `start + length` trước khi biết có vượt giới hạn `long` hay không.

**Lưu ý về race:** tệp vẫn có thể bị sửa, rút ngắn, xóa hoặc đổi inode sau khi kiểm tra. Nếu cần nội dung nhất quán, dùng snapshot/versioned immutable file, mở descriptor phù hợp và quy tắc đồng bộ dữ liệu. Chỉ kiểm tra `Files.size` không tạo một snapshot tự động.

## 4. Zero-copy: khả năng tối ưu chứ không phải lời hứa

Trong ngữ cảnh truyền file, *zero-copy* thường ám chỉ đường truyền cho phép OS đưa bytes từ file/page cache sang socket **mà không cần ứng dụng liên tục sao chép dữ liệu vào buffer user-space**.

```mermaid
flowchart TB
    F["File / kernel page cache"]
    U["User-space byte[] / ByteBuf"]
    S["Kernel socket / network"]
    R["Remote TCP client"]
    F -->|"read/copy"| U
    U -->|"write/copy"| S
    S --> R
    F -. "FileRegion + transport phù hợp<br/>có thể truyền ít sao chép" .-> S
```

Điều đó **không có nghĩa** CPU không làm gì, disk không có I/O, OS không dùng page cache hoặc không có DMA/kernel bookkeeping. Cũng không có nghĩa mọi lần gọi `writeAndFlush(FileRegion)` đều kích hoạt cùng một system call trên mọi OS.

Các yếu tố quyết định:

- **Transport:** Netty NIO và các transport native có cách hỗ trợ khác nhau, phụ thuộc JVM/OS.
- **File source:** nguồn phải là dữ liệu tệp có thể chuyển từ file descriptor/`FileChannel` phù hợp.
- **Pipeline:** outbound handlers phải hiểu loại message `FileRegion` và không yêu cầu materialize bytes thành `ByteBuf`.
- **TLS:** `SslHandler` thông thường cần plaintext chunks để mã hóa trước khi gửi, không nên bypass đường mã hóa.
- **Biến đổi dữ liệu:** gzip, watermark, transcoding, mã hóa tùy biến hoặc sửa nội dung từng byte làm mất tính chất gửi nguyên trạng.
- **Kích thước & tải:** file nhỏ có thể không hưởng lợi đủ bù overhead quản lý.
- **Môi trường:** container, filesystem, file cache, native transport, Netty/JDK version ảnh hưởng kết quả.

**Không kết luận zero-copy từ việc gửi file nhanh.** Muốn xác minh, đo/profiling đường vận chuyển thực tế cùng phiên bản Netty, OS và cấu hình pipeline.

## 5. Điều kiện áp dụng: bảng quyết định

| Bối cảnh | FileRegion phù hợp? | Lý do / điều kiện |
|---|---|---|
| Plain TCP, truyền file nguyên trạng | **Thường phù hợp** | Transport có thể gửi trực tiếp vùng file |
| File local đọc được, offset/count hợp lệ | **Bắt buộc** | Không thể gửi đúng khi metadata sai |
| Transport và outbound pipeline hỗ trợ FileRegion | **Bắt buộc** | Không phải handler nào cũng chấp nhận loại message này |
| Có `SslHandler` phải mã hóa payload | **Thường chọn chunked ByteBuf** | Đảm bảo dữ liệu đi qua TLS |
| Compression hoặc transform từng bytes | **Không lý tưởng** | Cần streaming qua codec |
| Gửi một phần tệp/range | **Có** | `position/count` biểu diễn chính xác dải bytes |
| HTTP download không TLS | **Có thể** | Còn phải xử lý headers, status, length, keep-alive |
| HTTPS download | **Cân nhắc chunked streaming** | Không tùy tiện bypass TLS |
| UDP datagrams | **Không trực tiếp tương đương** | Datagram boundaries và MTU riêng |
| Tệp nhỏ chỉ gửi thỉnh thoảng | **Tùy benchmark** | ByteBuf đơn giản có thể đủ |
| Tệp đang được viết/sửa liên tục | **Cần snapshot/version** | Tránh gửi dữ liệu không nhất quán |
| Nhiều client tải tệp lớn | **Có thể hữu ích** | Vẫn cần quota, fd/timeouts, fairness |

Điểm quan trọng: **phải kiểm tra cả đường outbound, không chỉ việc tệp tồn tại**. Chọn FileRegion cho pipeline có handler chỉ chấp nhận `ByteBuf` có thể gây lỗi unsupported message.

## 6. So sánh FileRegion, ByteBuf và ChunkedInput

| Tiêu chí | `FileRegion` | `ByteBuf` | `ChunkedInput<ByteBuf>` |
|---|---|---|---|
| Đại diện | Dải byte trong file | Bytes trong buffer | Nguồn cung cấp nhiều chunks |
| Bắt ứng dụng nạp hết file? | Không | Có thể nếu thiết kế như vậy | Không |
| Phù hợp đường file-to-socket reduced-copy | Có khả năng | Không mặc định | Thường đọc từng chunk vào buffer |
| Qua TLS/codec biến đổi payload | Thường không thích hợp cho raw sendfile | Có | Có |
| Hỗ trợ range | `position/count` | Tự đọc range phù hợp | Tùy ChunkedInput |
| Ownership | `ReferenceCounted` | `ReferenceCounted` | Lifecycle của `ChunkedInput` và các ByteBuf chunks |
| Độ phức tạp | Thấp nếu plain TCP | Thấp cho dữ liệu nhỏ | Cần `ChunkedWriteHandler` và streaming policy |
| Khả năng kiểm thử | Metadata/ownership + TCP integration | EmbeddedChannel/codec | EmbeddedChannel/TLS integration |

`FileRegion` gửi file bytes **không tự tạo protocol framing**. TCP là byte stream; client cần biết trước độ dài hoặc nhận một header/giao thức xác định kết thúc. `ChunkedWriteHandler` cũng **không tự đồng nghĩa HTTP chunked transfer encoding**; HTTP cần codec và metadata hợp lệ.

## 7. Vòng đời của một lần gửi FileRegion

```mermaid
sequenceDiagram
    participant A as Application
    participant FS as File system
    participant N as Netty outbound
    participant T as TCP transport
    participant C as Client
    A->>FS: validate path/range/authorization
    FS-->>A: file metadata
    A->>N: writeAndFlush(DefaultFileRegion)
    Note over A,N: transfer ownership
    N->>T: transfer file region
    T-->>N: progress, partial write hoặc lỗi
    N-->>A: ChannelFuture completion
    T->>C: TCP byte stream
    C-->>A: ACK/checksum ở tầng protocol (nếu có)
```

Cần phân biệt:

1. `writeAndFlush(...)` **trả Future**: Netty đã nhận yêu cầu, thao tác vẫn có thể pending.
2. `future.isSuccess()`: write hoàn tất theo hợp đồng transport.
3. **Client nhận đúng số byte và checksum/ACK hợp lệ**: phải có logic giao thức để xác minh độc lập.

`ChannelFuture.isSuccess()` **không chứng minh** client đã lưu file xuống đĩa hoặc xử lý nội dung. Với file lớn, kết nối có thể đứt sau khi một phần bytes đã được OS chấp nhận. Nếu hỗ trợ resume, cần range, checksum và version/ETag theo giao thức.

## 8. Partial writes, writability và EventLoop

`transferTo(...)` hoặc đường truyền bên dưới có thể transfer ít hơn `count` tại một lần gọi, hoặc tạm thời trả 0 khi socket không thể tiếp nhận thêm bytes.

```text
FileRegion position = 0, count = 1_000_000

Transfer attempt 1: +64_000 bytes
Transfer attempt 2: +0 bytes (socket không ready)
Transfer attempt 3: +128_000 bytes
...
Write future hoàn tất khi transport xử lý toàn bộ region
hoặc hoàn tất với failure/cancellation theo hợp đồng.
```

Không tự viết một busy loop trên EventLoop:

```java
// SAI trong handler của Netty:
while (region.transferred() < region.count()) {
    region.transferTo(target, region.transferred());
}
```

Nếu `transferTo` trả 0, vòng lặp có thể đốt CPU, chặn các Channel khác và tranh quyền điều phối của Netty. Với `channel.writeAndFlush(region)`, **để Netty/transport quản lý partial writes**.

Cách xử lý bất đồng bộ:

```java
ChannelFuture send = channel.writeAndFlush(region);
send.addListener((ChannelFutureListener) done -> {
    if (done.isSuccess()) {
        System.out.println("Transport write completed");
    } else {
        System.err.println("File write failed: " + done.cause());
        done.channel().close();
    }
});
```

`channel` và `region` được tạo ở phần trước; `ChannelFutureListener` là `io.netty.channel.ChannelFutureListener`. Callback không gọi `sync()`/`await()` để chờ write khác cùng EventLoop.

## 9. FileRegion là ReferenceCounted: ai release?

`FileRegion` thực hiện `ReferenceCounted`; một `DefaultFileRegion` tạo mới thông thường có quyền sở hữu ban đầu thuộc caller. Sau khi chuyển qua outbound pipeline, caller **không tự release thêm** reference đã bàn giao.

| Tình huống | Chủ sở hữu và cleanup |
|---|---|
| Tạo region nhưng chưa write | Caller release nếu hủy hoặc thất bại trước handoff |
| `channel.writeAndFlush(region)` đã tiếp nhận | Pipeline/transport chịu trách nhiệm release ownership được giao |
| Một component khác cần giữ riêng region | Cần hợp đồng retain/reference, không tùy tiện chia sẻ progress |
| Region được gửi thành công | Netty xử lý lifetime của region mà nó đã nhận |
| Channel đóng trong lúc còn pending | Netty xử lý outbound pending; app dọn những vùng chưa transfer |
| Region tạo từ `FileChannel` | Thiết kế ownership của file descriptor; release cuối của `DefaultFileRegion` đóng file channel theo implementation |
| Nhiều client cùng tải file | Nên có region/lifecycle riêng cho từng lượt truyền |

Sai:

```java
DefaultFileRegion region = new DefaultFileRegion(file, 0, size);

ctx.writeAndFlush(region);
region.release(); // SAI: double release khi đã bàn giao cho outbound.
```

Cũng không nên gọi `while(region.refCnt()>0) region.release()` để “chắc chắn giải phóng” vì có thể phá ownership của thành phần khác.

### Khởi tạo từ File hay FileChannel

```java
// File được Netty mở theo đường quản lý của DefaultFileRegion:
FileRegion byFile = new DefaultFileRegion(file, 0L, file.length());

// FileChannel đã mở bên ngoài:
FileRegion byChannel = new DefaultFileRegion(
    fileChannel, 128L, 512L
);
```

`file` là `java.io.File`, `fileChannel` là một `java.nio.channels.FileChannel` đã mở để đọc. Khi bàn giao region, **không đóng sớm fileChannel** đang được region sử dụng. Với `DefaultFileRegion` xây từ FileChannel, release cuối quản lý đóng channel liên quan. Đừng chia sẻ cùng FileChannel cho nhiều region độc lập nếu từng region có thể đóng nó bất ngờ.

Nếu cần nhiều lượt truyền đồng thời, tạo region và handle riêng hoặc thiết kế shared-resource owner với lifetime chính xác.

## 10. Gửi full file và một phần file

Gửi toàn bộ:

```java
long size = Files.size(path);
FileRegion full = new DefaultFileRegion(
    path.toFile(), 0L, size
);
channel.writeAndFlush(full);
```

Gửi range:

```java
long offset = 4096L;
long count = 8192L;

// Đã validate rằng count <= Files.size(path) - offset.
FileRegion portion = new DefaultFileRegion(
    path.toFile(), offset, count
);
channel.writeAndFlush(portion);
```

Ở đây `count=8192`, không phải `offset+count=12288`.

Đối với HTTP Range, ứng dụng còn phải xử lý `206 Partial Content`, `Content-Range`, `Content-Length`, `416 Range Not Satisfiable` và điều kiện cache/ETag đúng. `DefaultFileRegion` **không tự phát sinh HTTP status hay header**.

### Tệp rỗng

Với tệp 0 byte, giao thức cần trả metadata rằng body length = 0 rồi kết thúc response một cách hợp lệ. Không giả định mọi API/transport cần gọi sendfile cho vùng `count=0`; xử lý rõ ở tầng protocol để tránh chờ vô hạn một write “không có bytes”.

## 11. Không biến FileRegion thành một lời gọi chặn

```java
// Không đưa đoạn này vào channelRead/channelActive của EventLoop:
ctx.writeAndFlush(region).sync();
```

Dù FileRegion tối ưu memory, `sync()` trong handler có thể **chặn EventLoop**, tạo starvation hoặc deadlock. Netty EventLoop phục vụ nhiều Channel; một client đọc chậm có thể làm ảnh hưởng những client khác.

Nên dùng listener:

```java
ctx.writeAndFlush(region)
    .addListener((ChannelFutureListener) future -> {
        if (!future.isSuccess()) {
            logTransferFailure(future.cause());
        }
        future.channel().close();
    });
```

`logTransferFailure` do ứng dụng tự định nghĩa. Quyết định đóng Channel sau transfer tùy protocol; server HTTP keep-alive có thể cần giữ Channel sau khi gửi xong và chuẩn bị cho request tiếp theo.

## 12. Trước khi gửi phải kiểm tra cả đường outbound

Không phải pipeline nào cũng có thể chuyển một `FileRegion` đến socket.

```text
Ứng dụng
   |
   +-- Plain TCP, không transform:
   |      FileRegion -> transport hỗ trợ -> socket
   |
   +-- TLS/Compression/Transform:
          file -> ByteBuf chunks -> handler biến đổi
                              -> SslHandler -> socket
```

Các câu hỏi kiểm tra trước khi chọn:

1. Tệp có cần mã hóa TLS không?
2. Có outbound handler nào chỉ chấp nhận `ByteBuf`/`ByteBufHolder`?
3. Có cần gzip/transcode/chỉnh sửa byte trước khi đưa ra mạng không?
4. Transport Netty hiện tại có hỗ trợ `FileRegion` cho kết nối đó không?
5. Tệp có trên filesystem mà Netty/JDK có thể mở thành `FileChannel` không?
6. Có yêu cầu kiểm soát tốc độ/chia chunk/transform trên đường gửi không?
7. Có cần framing, content-length và ACK ở giao thức không?

Nếu không trả lời rõ, **streaming ByteBuf có giới hạn** thường dễ kết hợp pipeline hơn; không nên bypass handler mã hóa chỉ để cố dùng zero-copy.

## 13. TLS và giới hạn của đường truyền FileRegion

`SslHandler` phải mã hóa **plaintext bytes** thành TLS records trước khi gửi. Một đường sendfile nguyên trạng chuyển bytes từ file đến socket mà bỏ qua `SslHandler` sẽ **không đáp ứng yêu cầu mã hóa**, và có thể làm hỏng protocol/bảo mật.

- **Không dùng raw sendfile bypass TLS** chỉ để tăng throughput.
- **Không giả định `SslHandler` hỗ trợ trực tiếp mọi `FileRegion`** như ByteBuf. Khả năng của handler/transport cần xác minh theo Netty version.
- Với TLS thông thường, dùng **`ChunkedWriteHandler` + `ChunkedNioFile`** hoặc streaming ByteBuf đi qua `SslHandler`.
- Native/kernel TLS offload là chủ đề tối ưu riêng; chỉ áp dụng sau khi xác minh stack triển khai thật hỗ trợ và kiểm thử bảo mật.
- Chọn phương án đúng TLS quan trọng hơn lợi ích giảm copy.

```mermaid
flowchart LR
    F["File source"] --> Z["FileRegion"]
    Z --> P["Plain TCP"]
    F --> C["ChunkedInput / ByteBuf"]
    C --> T["SslHandler"]
    T --> E["Encrypted TCP"]
```

### HTTP download không có nghĩa có thể bỏ TLS

Nếu website yêu cầu HTTPS, hãy giữ HTTPS và chọn streaming phù hợp. Không đổi sang HTTP/plain TCP chỉ để đạt sendfile. Bảo vệ certificate, hostname, user authorization, tính toàn vẹn và quyền truy cập phải giữ nguyên.

## 14. Bảo mật file path, range và nội dung

Một file server không nên nhận path client cung cấp rồi mở trực tiếp:

```java
// NGUY HIỂM nếu filename đến từ request không tin cậy:
Path requested = root.resolve(userProvidedFilename);
```

Cần giải quyết:

- **Authorization:** client có quyền tải resource/tenant này hay không?
- **Path traversal:** chặn `../`, absolute path và escape khỏi thư mục được phép.
- **Symlink/TOCTOU:** chỉ normalize+startsWith có thể chưa chống được symlink, rename race; cân nhắc file descriptor/sandbox/snapshot.
- **Regular file:** không vô tình gửi device/socket/pipe nếu policy chỉ cho tệp thông thường.
- **Immutable version:** file thay đổi trong lúc gửi có thể làm range/checksum không nhất quán.
- **Quota:** số file đang mở, số lượt tải, kích thước file và tổng bandwidth.
- **Sensitive data:** không log secret file path hoặc payload; bảo vệ bằng TLS khi giao thức yêu cầu.

**Không coi việc truyền byte được tối ưu là lý do bỏ qua xác thực và kiểm soát quyền truy cập.**
## 15. Ví dụ hoàn chỉnh: gửi file nhị phân qua TCP bằng DefaultFileRegion

Ví dụ sau dùng **Netty 4.1.x**, Java NIO, chạy TCP server và client trên loopback trong cùng JVM. Nó tạo một tệp tạm trên đĩa, cho server gửi file bằng `DefaultFileRegion` và cho client tính SHA-256 từ các chunk `ByteBuf` nhận được.

**Giao thức demo cố tình đơn giản:** client biết trước **độ dài và checksum** của file từ `main`. Server chỉ gửi bytes của file, không có header. Trong hệ thống thật, server phải gửi metadata độ dài/range, xác thực yêu cầu và định nghĩa cơ chế kết thúc/ACK ở giao thức. Không dùng demo này nguyên trạng để tải file từ đường dẫn không tin cậy.

Tạo file `FileRegionTcpDemo.java` trong dự án có dependency Netty 4.1.x:

```java
import io.netty.bootstrap.Bootstrap;
import io.netty.bootstrap.ServerBootstrap;
import io.netty.buffer.ByteBuf;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.DefaultFileRegion;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.channel.socket.nio.NioSocketChannel;

import java.io.EOFException;
import java.io.IOException;
import java.net.InetSocketAddress;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.Arrays;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicReference;

public final class FileRegionTcpDemo {
    private FileRegionTcpDemo() {}

    public static void main(String[] args) throws Exception {
        // Chỉ để kiểm thử: tạo nội dung nhị phân xác định.
        byte[] content = new byte[256 * 1024 + 17];
        for (int i = 0; i < content.length; i++) {
            content[i] = (byte) (i & 0xff);
        }

        Path file = Files.createTempFile("netty-region-", ".bin");
        Files.write(file, content);

        final long size = content.length;
        final byte[] expectedSha256 =
            MessageDigest.getInstance("SHA-256").digest(content);

        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup serverWorkers = new NioEventLoopGroup(1);
        EventLoopGroup clients = new NioEventLoopGroup(1);

        CountDownLatch verified = new CountDownLatch(1);
        AtomicReference<Throwable> clientError = new AtomicReference<>();

        Channel listener = null;
        Channel client = null;

        try {
            ServerBootstrap server = new ServerBootstrap()
                .group(boss, serverWorkers)
                .channel(NioServerSocketChannel.class)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline().addLast(new FileSender(file, size));
                    }
                });

            // Chỉ main được chờ đồng bộ.
            listener = server.bind("127.0.0.1", 0)
                .sync().channel();

            int port = ((InetSocketAddress)
                listener.localAddress()).getPort();

            Bootstrap bootstrap = new Bootstrap()
                .group(clients)
                .channel(NioSocketChannel.class)
                .handler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch)
                            throws Exception {
                        ch.pipeline().addLast(
                            new FileCollector(size, expectedSha256,
                                verified, clientError)
                        );
                    }
                });

            client = bootstrap.connect("127.0.0.1", port)
                .sync().channel();

            if (!verified.await(10, TimeUnit.SECONDS)) {
                throw new IllegalStateException(
                    "File verification timed out"
                );
            }
            if (clientError.get() != null) {
                throw new IllegalStateException(
                    "File verification failed", clientError.get()
                );
            }

            System.out.println("Verified file bytes=" + size);
        } finally {
            if (client != null) {
                client.close().syncUninterruptibly();
            }
            if (listener != null) {
                listener.close().syncUninterruptibly();
            }

            clients.shutdownGracefully().syncUninterruptibly();
            serverWorkers.shutdownGracefully().syncUninterruptibly();
            boss.shutdownGracefully().syncUninterruptibly();

            // Chỉ xóa sau khi các Channel/loops đã dừng.
            Files.deleteIfExists(file);
        }
    }

    private static final class FileSender
            extends ChannelInboundHandlerAdapter {
        private final Path file;
        private final long expectedSize;

        FileSender(Path file, long expectedSize) {
            this.file = file;
            this.expectedSize = expectedSize;
        }

        @Override
        public void channelActive(ChannelHandlerContext ctx)
                throws Exception {
            long actualSize = Files.size(file);
            if (actualSize != expectedSize) {
                throw new IOException(
                    "File changed before transfer"
                );
            }

            // Server không đọc file vào ByteBuf.
            DefaultFileRegion region = new DefaultFileRegion(
                file.toFile(), 0L, expectedSize
            );

            ctx.writeAndFlush(region)
                .addListener((ChannelFutureListener) result -> {
                    if (result.isSuccess()) {
                        System.out.println(
                            "Server file write completed"
                        );
                    } else {
                        System.err.println(
                            "Server file write failed: " +
                            result.cause()
                        );
                    }

                    // Region đã được transfer ownership cho pipeline;
                    // KHÔNG release tại listener.
                    result.channel().close();
                });

            ctx.fireChannelActive();
        }

        @Override
        public void exceptionCaught(ChannelHandlerContext ctx,
                                    Throwable error) {
            System.err.println("FileSender error: " + error);
            ctx.close();
        }
    }

    private static final class FileCollector
            extends SimpleChannelInboundHandler<ByteBuf> {
        private final long expectedSize;
        private final byte[] expectedSha256;
        private final CountDownLatch done;
        private final AtomicReference<Throwable> error;
        private final MessageDigest digest;

        private long receivedBytes;
        private boolean complete;

        FileCollector(long expectedSize, byte[] expectedSha256,
                      CountDownLatch done,
                      AtomicReference<Throwable> error)
                throws NoSuchAlgorithmException {
            this.expectedSize = expectedSize;
            this.expectedSha256 = expectedSha256;
            this.done = done;
            this.error = error;
            this.digest = MessageDigest.getInstance("SHA-256");
        }

        @Override
        protected void channelRead0(ChannelHandlerContext ctx,
                                    ByteBuf msg) {
            // TCP không giữ ranh giới message/file.
            while (msg.isReadable()) {
                int n = Math.min(msg.readableBytes(), 4096);

                if (receivedBytes > expectedSize - n) {
                    fail(ctx, new IOException(
                        "Received extra file data"
                    ));
                    return;
                }

                byte[] block = new byte[n];
                msg.readBytes(block);
                digest.update(block);
                receivedBytes += n;
            }

            if (!complete && receivedBytes == expectedSize) {
                if (!Arrays.equals(
                        digest.digest(), expectedSha256)) {
                    fail(ctx, new IOException("SHA-256 mismatch"));
                    return;
                }

                complete = true;
                done.countDown();
                ctx.close();
            }

            // SimpleChannelInboundHandler auto-release msg.
        }

        @Override
        public void channelInactive(ChannelHandlerContext ctx) {
            if (!complete && error.get() == null) {
                fail(ctx, new EOFException(
                    "Closed after " + receivedBytes +
                    "/" + expectedSize + " bytes"
                ));
            }
            ctx.fireChannelInactive();
        }

        @Override
        public void exceptionCaught(ChannelHandlerContext ctx,
                                    Throwable cause) {
            fail(ctx, cause);
        }

        private void fail(ChannelHandlerContext ctx, Throwable cause) {
            error.compareAndSet(null, cause);
            done.countDown();
            ctx.close();
        }
    }
}
```

Kết quả minh họa:

```text
Server file write completed
Verified file bytes=262161
```

Thứ tự hai dòng log có thể khác do client/server ở hai EventLoop. Số byte **262161** là `256*1024+17`.

### Bài học từ demo

1. Server tạo `DefaultFileRegion` cho toàn file, không gọi `Files.readAllBytes` để chuẩn bị payload trên đường I/O.
2. Server gọi `writeAndFlush` một lần và dùng listener; **không chặn EventLoop** trong khi socket truyền bytes.
3. Netty xử lý tiến độ truyền và release ownership của `FileRegion` đã được bàn giao.
4. Client nhận nhiều `ByteBuf` có kích thước tùy OS/transport, không giả định một lần `channelRead` là toàn file.
5. Client đọc `readableBytes()`, tính digest tăng dần và xác minh cả **length + SHA-256**.
6. Client handler auto-release các `ByteBuf` inbound; ứng dụng không giữ chúng sau callback.
7. `CountDownLatch.await`, `.sync()` và `shutdownGracefully().syncUninterruptibly()` chỉ được gọi trong thread `main`, không đặt trong handler.
8. Khi kết thúc, chương trình đóng client, listener và các EventLoopGroup trước khi xóa file.
9. **Bản demo cố ý không TLS/encoder biến đổi**, phù hợp để nghiên cứu đường FileRegion nhưng không tự chứng minh native sendfile đã được dùng.
10. Trong sản phẩm cần thêm metadata protocol, authorization, file versioning, concurrent download budget và xử lý race giữa close/timeout/late completion.

### Giới hạn cần công bố

Việc tạo mảng ở `main` chỉ phục vụ bài test tạo fixture và checksum, **không phải mô hình server tải file thực**. Ở hệ thống thật, checksum có thể được lưu kèm version metadata hoặc tính theo một pipeline kiểm soát phù hợp, không cần đọc toàn file trên EventLoop.

`FileSender` minh họa đường write thông thường; hệ thống sản xuất nên có manager quản lý rõ **mọi trường hợp ném exception trước handoff, Channel đóng trước active, nhiều lượt truyền cùng lúc, bảo toàn snapshot và shutdown có kiểm soát**.

## 16. Không dùng FileRegion để bỏ qua framing giao thức

Một TCP connection là **luồng byte không có dấu phân cách file**. Client demo ở mục trước biết file size từ một biến bên ngoài. Trong protocol thật, cần có metadata:

```text
Server -> client:

Header: version=1, fileId=abc, length=262161, sha256=...
Body:   exactly 262161 bytes

Client:
  parse và validate header
  receive exactly length bytes
  verify checksum
  send ACK hoặc trả outcome cho application
```

Nếu dùng HTTP/1.1:

- Full file thường cần đúng `Content-Length` và `Content-Type`.
- Partial range hợp lệ có thể dùng `206 Partial Content` và `Content-Range`.
- Range không hợp lệ cần response theo protocol, ví dụ `416 Range Not Satisfiable` khi thích hợp.
- Cần xác định `Connection: close` hay keep-alive, thứ tự nhiều response và điều kiện streaming.
- Khi đã gửi một phần body rồi mới gặp I/O error, không phải lúc nào cũng có thể gửi một HTTP status mới để sửa response.
- HTTP/2 và HTTP/3 có framing/flow control riêng; không áp dụng nguyên dạng raw FileRegion write của HTTP/1.1 lên mọi protocol.

Với plain HTTP/1.1 pipeline phù hợp, Netty có thể xử lý header và body file qua các outbound messages theo thứ tự; tuy nhiên phải **kiểm tra encoder/handler có nhận FileRegion hay không**. Đừng viết header đúng nhưng chèn một handler nén hoặc TLS không hỗ trợ FileRegion rồi kỳ vọng nó được biến đổi tự động.

## 17. ChunkedWriteHandler và ChunkedNioFile khi có TLS

Với TLS, dữ liệu cần đi qua `SslHandler` để mã hóa. Một hướng phổ biến là dùng `ChunkedWriteHandler` và `ChunkedNioFile` để đọc file theo các khối `ByteBuf` có giới hạn.

Sơ đồ pipeline:

```mermaid
flowchart LR
    FH["File request handler"] --> CW["ChunkedWriteHandler"]
    CW --> SSL["SslHandler"]
    SSL --> TCP["TCP socket"]
    SRC["FileChannel"] --> CH["ChunkedNioFile"]
    CH --> CW
```

Pipeline xây từ phía inbound/transport:

```java
ch.pipeline()
    .addLast("ssl", sslContext.newHandler(ch.alloc()))
    .addLast("chunked", new ChunkedWriteHandler())
    .addLast("fileHandler", new FileRequestHandler());
```

`sslContext` và `FileRequestHandler` phải do ứng dụng định nghĩa. Khi `fileHandler` gọi `ctx.writeAndFlush(...)`, outbound đi ngược pipeline: qua `ChunkedWriteHandler` rồi `SslHandler`, cuối cùng đến transport.

### Truyền file theo chunk

```java
FileChannel fc = FileChannel.open(
    path, StandardOpenOption.READ
);

try {
    ChunkedNioFile input = new ChunkedNioFile(fc, 8192);

    ctx.writeAndFlush(input)
        .addListener((ChannelFutureListener) finished -> {
            if (!finished.isSuccess()) {
                System.err.println(
                    "Chunked file failed: " + finished.cause()
                );
                finished.channel().close();
            }
        });

    // Đã bàn giao: không đóng FileChannel ở caller.
    fc = null;
} finally {
    if (fc != null) {
        fc.close();
    }
}
```

Cần import `FileChannel`, `StandardOpenOption`, `ChunkedNioFile`, `ChunkedWriteHandler` và `ChannelFutureListener`. Đoạn code giả định `ctx` nằm sau ChunkedWriteHandler và `path` đã được validate. Cần thiết kế chính xác ranh giới bàn giao: nếu exception xảy ra trước khi ChunkedWriteHandler nhận ownership, caller phải đóng input/file handle; sau khi đã nhận, handler chịu trách nhiệm hoàn tất/đóng `ChunkedInput` theo hợp đồng.

**Không dùng `ChunkedWriteHandler` với hy vọng nó tự thực hiện HTTP Transfer-Encoding: chunked.** ChunkedWriteHandler chia nguồn thành ByteBuf chunks ở tầng Netty. HTTP/1.1 có format chunked framing riêng; cần `HttpChunkedInput`/codec và headers tương ứng nếu protocol yêu cầu.

### Khi nào chọn ChunkedFile thay ChunkedNioFile?

`ChunkedFile` sử dụng nguồn file dạng `RandomAccessFile`, trong khi `ChunkedNioFile` dùng `FileChannel`. Cả hai có thể phù hợp cho streaming theo chunk với pipeline cần ByteBuf. Chọn dựa trên resource API, offset/length support, phiên bản Netty và khả năng cleanup. Không mở nhiều file handles không cần thiết cho mỗi request.

### Chunk size bao nhiêu là hợp lý?

Một chunk cỡ 8 KiB là ví dụ, không phải giá trị tối ưu tuyệt đối. Chunk quá nhỏ tạo thêm overhead allocator/callback/TLS record; chunk quá lớn làm tăng memory per in-flight transfer và giảm khả năng điều tiết mịn. Hãy đo p95/p99 latency, throughput và peak memory ở kích thước file và concurrency thực.

## 18. FileRegion và ChunkedInput khác nhau về ownership

| Đối tượng | Ai sở hữu khi mới tạo? | Handoff và cleanup |
|---|---|---|
| `DefaultFileRegion` | Caller | Sau `writeAndFlush(region)`, pipeline giữ ownership của region |
| `FileChannel` dùng bởi FileRegion | Owner được xác định khi tạo region | Không đóng sớm, tránh share vô điều kiện; release cuối quản lý handle theo implementation |
| `ChunkedNioFile`/`ChunkedFile` | Caller trước khi write | `ChunkedWriteHandler` quản lý input sau khi nhận, gồm đóng khi hoàn tất/failure theo contract |
| `ByteBuf` từ từng chunk | Thành phần tạo/chuyển tiếp chunk | Handler/transport tiêu thụ theo ownership |
| `ByteBuf` còn trong application queue | Chính ứng dụng | Release nếu cancel/timeout trước transfer |
| `EmbeddedChannel.readOutbound()` trả object | Test/caller sau khi lấy | Phải release/close theo loại object, không trông chờ finish dọn vật đã lấy ra |

Với `DefaultFileRegion` tạo từ một `FileChannel` đã mở ngoài, phải đảm bảo những nơi khác không còn dùng channel sau lúc region release đóng nó. **Không chia sẻ cùng một FileRegion instance cho nhiều connection chỉ vì file path giống nhau**: progress và lifetime của region không phải state “read-only metadata” có thể tự do dùng lại.

## 19. Backpressure trong truyền tệp

Client đọc chậm khiến outbound bytes chưa gửi tích tụ. FileRegion có thể giảm việc tạo ByteBuf user-space nhưng vẫn có thể giữ file descriptors và pending operations rất lâu nếu client nghẽn.

```text
File / page cache
        |
        v
FileRegion hoặc ChunkedInput
        |
        v
Netty pending outbound -> OS send buffer -> mạng -> client
        ^
        |
Quota / isWritable / timeout / max concurrent transfers
```

Những giới hạn quan trọng:

1. **Concurrent transfer budget** theo server, tenant/user, connection và endpoint.
2. **Pending work limit:** số FileRegion/chunked inputs và write futures chờ.
3. **File descriptor budget:** tránh giữ hàng nghìn file handles lâu hơn cần thiết.
4. **Bandwidth/rate budget** nếu phải bảo vệ hệ thống khỏi một client chiếm tài nguyên.
5. **Deadline và idle timeout:** client quá chậm có thể bị hủy theo policy.
6. **`channel.isWritable()` và `channelWritabilityChanged(...)`:** tín hiệu điều tiết outbound của Netty.
7. **`WRITE_BUFFER_WATER_MARK`:** ngưỡng low/high của pending outbound, **không phải hard cap tổng memory**.
8. **Fairness:** một tệp dài không nên làm các Channel khác mất khả năng xử lý.

### Hai API isWritable có nghĩa khác nhau

`ByteBuf.isWritable()` phản ánh còn chỗ trong buffer từ `writerIndex` đến `capacity`. `Channel.isWritable()` phản ánh trạng thái outbound pending do Netty quản lý. Một buffer còn trống **không chứng minh socket gửi được nhanh**.

**Không chặn EventLoop bằng `Thread.sleep` hoặc `writeFuture.sync()`** khi client chậm. Producer cần phản ứng bất đồng bộ; với nguồn chunked, cần giới hạn số request đang phát và không nạp trước toàn bộ chunk vào một queue riêng.

## 20. Tính nhất quán của file trong khi truyền

Kiểm tra `Files.size(path)` rồi tạo `DefaultFileRegion(file,offset,count)` không làm file bất biến.

Các sự cố có thể xảy ra:

- File bị **truncate** sau khi lấy size, khiến transfer không hoàn thành như dự kiến.
- File bị **overwrite** trong lúc gửi, làm client nhận bytes đến từ nhiều phiên bản.
- File bị **rename/remove** trong môi trường dùng lazy file open, ảnh hưởng khả năng mở đúng file.
- File path được thay bằng symlink khác sau bước authorization; kết quả có thể vượt quyền truy cập.
- File nằm trên network filesystem có semantics đọc/thay đổi khác local filesystem.

Một số cách thiết kế:

1. **Immutable file versions:** ghi file mới vào location riêng, sau khi hoàn tất mới publish version; transfer chỉ đọc version đó.
2. **Snapshot:** sử dụng filesystem/object-store snapshot nếu có yêu cầu nhất quán.
3. **Metadata version/ETag/checksum:** client xác minh version và length, có thể resume có kiểm tra.
4. **File descriptor ownership:** mở file phù hợp trước khi sử dụng để giảm race với pathname, nhưng vẫn không tự chống nội dung bị sửa.
5. **Chính sách failure:** khi file changed hoặc transfer không đủ, đóng/cancel đúng cách và báo kết quả phù hợp.

Với tải file nhạy cảm, **authorization phải áp dụng cho resource thực**, không chỉ cho chuỗi path đầu vào.

## 21. UDP và những transport không phù hợp với FileRegion

`FileRegion` phục vụ kiểu truyền vùng tệp trên các Channel có hỗ trợ, thường là TCP stream. UDP truyền các `DatagramPacket` có ranh giới; một tệp lớn phải chia thành datagram nhỏ hơn giới hạn thực tế, với logic reliability/fragmentation và protocol riêng.

Không suy rằng:

```text
new DefaultFileRegion(file, 0, 1_GiB)
-> NioDatagramChannel.writeAndFlush(region)
-> remote tự nhận được toàn bộ file
```

Cách đó không có semantics TCP stream. Nếu ứng dụng cần chuyển file qua UDP, hãy định nghĩa chunk IDs, checksum, reassembly, retransmission/ordering và cơ chế xác thực/anti-abuse. Những vấn đề đó **không được giải quyết bằng FileRegion**.

Tương tự, nếu nguồn là object storage HTTP stream, dữ liệu tạo động hay blob trong database, nguồn không có `FileChannel` địa phương để gửi file-to-socket theo cách thông thường; chunked/streaming ByteBuf có thể phù hợp hơn.

## 22. Kiểm thử FileRegion bằng EmbeddedChannel

`EmbeddedChannel` thực thi pipeline trong bộ nhớ. Ta có thể kiểm tra handler tạo outbound `FileRegion` có `position/count` đúng và cleanup reference mà **không mở socket**. Nhưng nó **không chứng minh kernel sendfile thực sự chạy**, không đo throughput mạng và không kiểm tra số byte đã đến client.

Tạo `FileRegionEmbeddedCheck.java`:

```java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.channel.DefaultFileRegion;
import io.netty.channel.FileRegion;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.util.ReferenceCountUtil;

import java.nio.file.Files;
import java.nio.file.Path;

public final class FileRegionEmbeddedCheck {
    private FileRegionEmbeddedCheck() {}

    public static void main(String[] args) throws Exception {
        Path path = Files.createTempFile("region-check-", ".bin");
        Files.write(path, new byte[] {10, 20, 30, 40, 50});

        EmbeddedChannel ch = new EmbeddedChannel(
            new ChannelInboundHandlerAdapter() {
                @Override
                public void channelRead(ChannelHandlerContext ctx,
                                        Object message) {
                    ReferenceCountUtil.release(message);

                    FileRegion region = new DefaultFileRegion(
                        path.toFile(), 1L, 3L
                    );
                    ctx.writeAndFlush(region);
                }
            }
        );

        try {
            ch.writeInbound("SEND");

            FileRegion outbound = ch.readOutbound();

            if (outbound == null) {
                throw new AssertionError(
                    "Expected FileRegion outbound"
                );
            }

            try {
                if (outbound.position() != 1L ||
                        outbound.count() != 3L) {
                    throw new AssertionError(
                        "Wrong file range metadata"
                    );
                }

                // Không có socket trong EmbeddedChannel.
                // Không giả định transferred() bằng count().
            } finally {
                // readOutbound chuyển ownership cho test.
                outbound.release();
            }
        } finally {
            ch.finishAndReleaseAll();
            Files.deleteIfExists(path);
        }
    }
}
```

**Giải thích:**

- Input string `"SEND"` không thực hiện `ReferenceCounted`; `ReferenceCountUtil.release(message)` là no-op với nó.
- Handler tạo region mô tả bytes offset 1,2,3 của file fixture.
- `readOutbound()` trả về message mà test phải tự release.
- `finishAndReleaseAll()` dọn message vẫn **còn** trong queue của EmbeddedChannel; không tự dọn message mà test đã lấy ra.
- `DefaultFileRegion` có thể mở file lazy khi transfer thực sự xảy ra, nên test metadata thành công **chưa chứng minh** tệp có thể chuyển vào OS socket.
- Integration test TCP với data verification mới xác nhận đường gửi hoạt động từ đầu tới cuối.

### Các ca kiểm thử bổ sung

| Case | Mục tiêu |
|---|---|
| Full-file trên loopback | Client nhận đúng số byte và checksum |
| Range giữa tệp | Client chỉ nhận đúng `[position,position+count)` |
| Header length không phù hợp count | Protocol phải reject hoặc báo lỗi xác minh |
| Invalid range | Fail trước khi tạo FileRegion |
| Client đóng giữa chừng | Write future/close path dọn region và file handle |
| File bị truncate/replace | Chính sách snapshot/failure có kiểm soát |
| Client đọc chậm | Backpressure, timeout và fd budget |
| Hàng trăm client cùng tải | Không chia sẻ progress state hoặc giữ vô hạn |
| TLS enabled | Chunked input hoạt động qua SslHandler |
| Unsupported outbound message | Bắt failure rõ thay vì im lặng |
| Shutdown khi còn transfer | Không để worker/timer/file handle treo |

## 23. Benchmark zero-copy đúng cách

Một benchmark tốt so sánh **đường transfer end-to-end**, không chỉ đo thời gian gọi constructor `DefaultFileRegion`.

| Thước đo | Tại sao cần |
|---|---|
| Throughput theo file size | Lợi ích có thể đổi theo kích thước |
| p50/p95/p99 download latency | Tránh chỉ tối ưu throughput nhưng tail latency xấu |
| CPU user/system | Reduced-copy có thể thay đổi tỷ lệ CPU user/kernel |
| Heap allocation/GC | So tác động so với ByteBuf streaming |
| Direct/native memory và RSS | Đo footprint ngoài heap và container |
| File descriptors mở và thời gian giữ | Phát hiện leak/transfer chậm |
| Pending outbound / Channel writability | Phát hiện client chậm, queue tăng |
| Page-cache warm/cold | Phân biệt đọc từ cache và từ disk |
| TLS bật/tắt | TLS thay đổi đường dữ liệu |
| Netty/JDK/OS/transport | Khả năng sendfile phụ thuộc stack |
| Nội dung/chunk size/concurrency | Bảo đảm phép so sánh tương đương |

Ma trận thử nghiệm gợi ý:

```text
File sizes:        4 KiB, 1 MiB, 256 MiB
Concurrency:      1, 16, 128 clients
Transport:        NIO; native nếu runtime có hỗ trợ
Transfer method:  FileRegion, ChunkedNioFile, ByteBuf streaming
Security:         plain TCP và TLS
Cache state:      warm page cache / cold file cache nếu kiểm soát được
```

Các con số là **đề xuất bài thử**, không phải ngưỡng tối ưu. Ghi đầy đủ cấu hình và so sánh trên workload đại diện. **Không kết luận OS dùng zero-copy chỉ vì FileRegion chạy nhanh**; để chứng minh đường kernel thực sự, cần tracing/profiling hoặc kiểm tra implementation/capability của transport.

## 24. Giám sát trong môi trường vận hành

Một lượt tải nên có log/metric đủ trả lời *file nào, range nào, connection nào, giai đoạn nào lỗi* mà không lộ dữ liệu nhạy cảm.

| Trường | Ý nghĩa |
|---|---|
| `transferId` và `requestId` | Tương quan một request với write future và ACK |
| `channel.id()` | Xác định connection ở log/trace |
| `resourceVersion`/opaque file key | Phân biệt phiên bản file không log raw secret path |
| `position`, `count` | Dải bytes yêu cầu |
| `phase` | authorize, validate, open, write, verify, close |
| `elapsedMs` | Tính deadline/throughput |
| `writtenBytes` vs `verifiedBytes` | Phân biệt tiến độ transport và ACK client |
| `tlsEnabled`/transferStrategy | Xác nhận chọn FileRegion hay chunked |
| `transport` và Netty/JDK version | Chẩn đoán khác biệt runtime |
| `cause`/exception type | Phân loại permission, EOF, socket close, unsupported |
| `activeTransfers`/queue bytes/fd count | Bảo vệ hệ thống khỏi overload |

Không đưa `ChannelId` riêng mỗi connection làm label metric trên hệ thống lớn, vì cardinality rất cao; dùng nó cho log/trace. Không log token, password, payload file, hoặc đường dẫn nội bộ nhạy cảm.

### Phân loại các lỗi thường thấy

| Hiện tượng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Không mở được file | Không tồn tại, quyền từ chối, path sai | Trả lỗi giao thức thích hợp, không retry mù |
| Range vượt EOF | Metadata sai hoặc file đã thay đổi | Validate/version trước gửi |
| Unsupported FileRegion message | Transport/pipeline không hỗ trợ | Chọn streaming ByteBuf path |
| Write future thất bại | Socket lỗi, peer close, file read/transport lỗi | Cleanup, báo outcome, resume nếu protocol hỗ trợ |
| Transfer rất chậm | Client chậm, mạng, disk, throttling | Deadline, fairness, quota |
| Fd count tăng lâu dài | Leak hoặc pending transfers kéo dài | Truy lifecycle của region/file handle |
| Client checksum sai | File thay đổi, protocol length sai hoặc dữ liệu lỗi | Versioned snapshot, checksum, điều tra |
| TLS output lỗi | FileRegion đi sai pipeline hoặc TLS config | Chunked qua SslHandler, TLS verification |
| CPU vẫn cao dù dùng FileRegion | TLS/codec/IO/syscalls, cache miss | Profiling toàn đường |

## 25. Những sai lầm phổ biến

| Sai lầm | Hậu quả | Cách sửa |
|---|---|---|
| `Files.readAllBytes` file lớn trên EventLoop | Blocking, áp lực heap/GC | FileRegion hoặc streaming ngoài EventLoop |
| Coi FileRegion chắc chắn zero-copy | Kết luận sai về runtime | Xác minh transport/OS/pipeline |
| Gửi raw FileRegion qua pipeline TLS không tương thích | Lỗi message hoặc phá đường mã hóa | Chunked ByteBuf qua SslHandler |
| Coi FileRegion là ByteBuf | Sai API và ownership | Sử dụng position/count/transfer semantics |
| Dùng count là end offset | Sai phạm vi, có thể gửi quá dài | Count là **length** |
| Không validate negative/overflow/range | Out-of-bounds và lỗi bảo mật | Validate trước tạo region |
| Dùng `transferred()` như ACK client | Báo hoàn tất sai | Checksum/protocol ACK ở client |
| Không kiểm tra write future | Nuốt lỗi I/O | Listener success/failure/timeout |
| Chờ `writeAndFlush(...).sync()` trong handler | Chặn EventLoop/deadlock | Listener và deadline |
| Release region ngay sau write | Double release/use-after-release | Bàn giao ownership cho pipeline |
| Không release region chưa transfer mà bị hủy | Leak reference/handle | Cleanup trước handoff |
| Chia sẻ FileChannel vô điều kiện giữa nhiều region | Region này đóng handle region kia dùng | File handle/lifecycle riêng |
| Thay đổi file giữa khi gửi | Dữ liệu không nhất quán | Versioned immutable file/snapshot |
| Không có metadata length/framing | Client không biết file kết thúc ở đâu | Header và protocol validation |
| Xếp vô hạn FileRegion vào một Channel | Pending descriptors/operations tăng | Quota và backpressure |
| Bỏ qua slow receiver | Giữ fd lâu, tăng latency | Deadline/rate control |
| Nghĩ ChunkedWriteHandler tự sinh HTTP chunked framing | HTTP response sai | HTTP codec/HttpChunkedInput phù hợp |
| Coi EmbeddedChannel test là bằng chứng sendfile native | Không có socket/OS transfer | Integration test và profiling |
| Bỏ qua authorization khi đọc file | Path traversal/tenant data leak | AuthN/AuthZ, sandbox, snapshot |
| Tắt TLS để tối ưu file download | Mất bảo mật | Streaming file qua TLS |
| Dùng chung một FileRegion instance cho nhiều client | Sai progress/lifetime | Region riêng từng lượt truyền |

## 26. Bài tập thực hành

### Bài A — Tính FileRegion range

Tệp dài 1.024 byte, client yêu cầu từ offset 100 và length 200. Xác định `position`, `count`, end-exclusive và số bytes client phải nhận. Thử offset 1000, length 100; nêu điều kiện reject.

**Đáp án:** `position=100`, `count=200`, vùng `[100,300)`, nhận 200 byte. `1000+100>1024` nên range thứ hai không hợp lệ.

### Bài B — TCP file transfer và checksum

Chạy `FileRegionTcpDemo`, đổi tệp thành 1 MiB rồi 16 MiB. Đếm số callback `channelRead0`, so SHA-256 và đo elapsed time. Giải thích vì sao số callback không cố định theo số write ở server.

### Bài C — Ranged file transfer

Thêm request có `offset`/`length`; trước khi tạo region gọi `validateRange`, gửi metadata length và checksum vùng tương ứng. Kiểm tra start=0, range giữa tệp, request không hợp lệ và close trước khi gửi đủ.

### Bài D — So sánh với TLS

Bật `SslHandler` trong pipeline và dùng `ChunkedWriteHandler` + `ChunkedNioFile` cho file. Kiểm tra client nhận bytes qua TLS và checksum trùng. Không bypass chứng chỉ/hostname verification khi mô phỏng production.

### Bài E — Client đọc chậm

Tạo các client nhận dữ liệu chậm theo kịch bản test, đặt trần transfer đồng thời, timeout và fd budget. Theo dõi `channel.isWritable()`, queue depth, open file count và transfer latency. Không sleep trong EventLoop.

### Bài F — Client đóng giữa chừng

Cho client đóng khi nhận 20% tệp. Kiểm tra write future của server, dọn FileRegion/file handle và tránh retry mù. Thảo luận sự khác nhau giữa bytes Netty chấp nhận gửi và bytes client đã xác nhận.

### Bài G — EmbeddedChannel và ownership

Chạy `FileRegionEmbeddedCheck`, kiểm tra `position/count`. Giải thích tại sao test phải release region lấy từ `readOutbound()` và vì sao `finishAndReleaseAll()` không dọn object đã rời queue.

### Bài H — File thay đổi giữa transfer

Trong một test cô lập, thay thế hoặc truncate file khi một lượt tải đang chạy. Ghi lại failure/checksum và thiết kế snapshot/versioning sao cho cùng transfer luôn là một phiên bản nội dung ổn định.

### Bài I — HTTP Range

Thiết kế HTTP response cho full file, `206 Partial Content` và `416 Range Not Satisfiable`; đặt `Content-Length` và `Content-Range` đúng. Phân biệt metadata HTTP và `FileRegion.position/count`.

### Câu hỏi nhanh và đáp án

1. **FileRegion đại diện cho gì?** Một vùng bytes trong tệp để gửi qua Channel hỗ trợ.
2. **`position` tính từ đâu?** Từ đầu file, offset tuyệt đối.
3. **`count` là end offset?** Không, là độ dài.
4. **`transferred()` cho biết client đã lưu thành công?** Không.
5. **FileRegion chắc chắn dùng kernel sendfile?** Không, tùy runtime.
6. **FileRegion là ByteBuf?** Không.
7. **Có cần load toàn bộ file vào RAM?** Không.
8. **Có nên raw-send FileRegion qua mọi SslHandler?** Không; thường dùng chunked ByteBuf.
9. **`writeAndFlush` trả về nghĩa là file đã gửi xong?** Không, Future có thể pending.
10. **Ai release region sau khi transfer ownership?** Pipeline/transport theo hợp đồng.
11. **Region bị hủy trước write ai release?** Caller đang sở hữu.
12. **Một FileChannel có thể dùng chung vô điều kiện cho nhiều region?** Không.
13. **ChunkedWriteHandler tự tạo HTTP Transfer-Encoding: chunked?** Không.
14. **TCP có ranh giới file/message?** Không, cần length/framing.
15. **FileRegion tự giải quyết slow receiver?** Không, cần quota/backpressure.
16. **EmbeddedChannel chứng minh OS gửi file?** Không.
17. **ByteBuf.isWritable và Channel.isWritable giống nhau?** Không.
18. **Có nên tắt TLS để đạt zero-copy?** Không.
19. **Resume transfer cần gì?** Range, version, checksum và protocol.
20. **FileRegion luôn nhanh hơn cho file 1 KiB?** Không, phải đo.

## 27. Checklist triển khai FileRegion trong Netty

- [ ] Xác định rõ transport, có TLS/transform/codec outbound nào không.
- [ ] Đã xác minh pipeline và transport hỗ trợ FileRegion cho tình huống thực.
- [ ] File path/authorization/sandbox đã được kiểm tra đúng yêu cầu bảo mật.
- [ ] File là regular file phù hợp, size/offset/count hợp lệ và không overflow.
- [ ] Có snapshot/version nếu tệp có thể bị thay đổi trong lúc gửi.
- [ ] Có protocol length, checksum hoặc ACK theo yêu cầu, không coi write Future là xác nhận nghiệp vụ.
- [ ] Region và FileChannel có ownership/lifecycle rõ ràng.
- [ ] Region đã bàn giao không bị release lần nữa ở caller.
- [ ] Region chưa bàn giao mà bị lỗi/hủy có cleanup đúng.
- [ ] Write future có listener success/failure, timeout/cancellation policy rõ.
- [ ] Không `sync()/await()/Thread.sleep()` trong callback EventLoop.
- [ ] Giới hạn concurrent transfers, fd count, pending writes và transfer duration.
- [ ] Có backpressure/rate limit phù hợp cho client đọc chậm.
- [ ] Với TLS/compression, lựa chọn chunked ByteBuf path và pipeline đúng thứ tự.
- [ ] Không dựa vào `EmbeddedChannel` để kết luận performance của native transport.
- [ ] Test đủ full file, range, invalid range, file changed, client disconnect, slow receiver và shutdown.
- [ ] Có metrics về latency, CPU, heap/direct memory, RSS, file handles và bytes pending.
- [ ] Không log nội dung hoặc đường dẫn chứa secret và không gán ChannelId vào metric label cardinality cao.

## 28. Tổng kết

**`FileRegion` mô tả một vùng tệp để Netty truyền qua outbound Channel; `DefaultFileRegion` là implementation thông dụng, có thể tận dụng đường file-to-socket ít sao chép trên transport và nền tảng phù hợp.** Trường hợp thuận lợi là **plain TCP**, file và range hợp lệ, nội dung gửi nguyên trạng, pipeline hỗ trợ FileRegion và không bắt buộc TLS/transform.

Khi có TLS, compression, transcoding hoặc nguồn dữ liệu không phù hợp với file-to-socket, chọn **streaming theo chunk** qua `ChunkedWriteHandler`, `ChunkedNioFile` hoặc `ByteBuf` với giới hạn bộ nhớ. Dù chọn cách nào, phải quản lý ownership/reference counting, file handle, write future, deadline và backpressure; đồng thời xác minh checksum/ACK ở tầng ứng dụng khi cần. Kết hợp `EventLoop` bất đồng bộ, pipeline đúng thứ tự và kiểm thử `EmbeddedChannel` lẫn TCP thật sẽ giúp truyền tệp nhanh hơn khi thích hợp, nhưng vẫn đúng giao thức, an toàn và không rò tài nguyên.
