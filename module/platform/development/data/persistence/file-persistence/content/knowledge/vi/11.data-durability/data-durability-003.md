# Vai trò của `FileChannel.force` và `FileDescriptor.sync`

Một lời gọi ghi thành công trong Java chưa chắc có nghĩa dữ liệu đã nằm bền vững trên thiết bị lưu trữ. Byte có thể vẫn ở bộ đệm của ứng dụng, page cache của hệ điều hành hoặc cache ghi của thiết bị. Nếu tiến trình dừng, hệ điều hành khởi động lại hoặc mất điện trước khi các tầng này được đồng bộ, dữ liệu vừa ghi có thể bị mất.

Java cung cấp hai API thường dùng để yêu cầu đồng bộ dữ liệu tệp: `FileChannel.force(boolean metaData)` và `FileDescriptor.sync()`. Cả hai đều hướng đến việc đẩy các thay đổi đã ghi xuống thiết bị lưu trữ theo hợp đồng của nền tảng. Chúng có cách sử dụng và mức điều khiển khác nhau: `FileChannel.force` cho phép chọn có yêu cầu đồng bộ metadata hay không; `FileDescriptor.sync` đồng bộ dữ liệu và thuộc tính đã thay đổi gắn với file descriptor.

Để dùng đúng hai API này, cần phân biệt chúng với `flush()` của stream và `close()` của tài nguyên. `flush()` chủ yếu đẩy dữ liệu khỏi bộ đệm ứng dụng; `close()` hoàn tất và giải phóng tài nguyên; `force()` hoặc `sync()` yêu cầu hệ thống đồng bộ dữ liệu ở tầng lưu trữ. Các thao tác này không thay thế cho nhau và cũng không tự tạo ra giao dịch nguyên tử giữa nhiều tệp.

## 1. Vì sao cần đồng bộ dữ liệu?

Đường đi của một lần ghi thường có nhiều tầng:

```text
Ứng dụng Java
  |  BufferedOutputStream / BufferedWriter / ByteBuffer
  v
Hệ điều hành
  |  page cache, dirty pages, writeback
  v
Controller / thiết bị lưu trữ
  |  write cache, flush command
  v
Môi trường lưu trữ
```

Khi ứng dụng gọi `write()`, dữ liệu có thể mới được sao chép vào buffer trong JVM. Khi buffer được flush, dữ liệu được chuyển xuống luồng hoặc kênh bên dưới, thường là hệ điều hành. Kernel có thể giữ byte trong page cache rồi ghi xuống thiết bị sau đó. Thiết bị cũng có thể tiếp nhận byte vào cache riêng trước khi ghi vào môi trường lưu trữ không mất điện.

Vì vậy, có nhiều mốc khác nhau:

1. Byte đã được tạo trong bộ nhớ ứng dụng.
2. Byte đã rời bộ đệm ứng dụng và được chuyển cho lớp I/O bên dưới.
3. Hệ điều hành đã tiếp nhận thay đổi vào cache của mình.
4. Yêu cầu đồng bộ đã được gửi và hoàn tất theo hợp đồng API.
5. Thiết bị lưu trữ đã thực hiện đúng cam kết ghi bền vững.

Ứng dụng thường không thể quan sát trực tiếp từng tầng phần cứng. Nó có thể yêu cầu đồng bộ bằng `force` hoặc `sync`, rồi dựa vào hợp đồng của hệ điều hành, filesystem và thiết bị. Đây là cơ sở để xác định khi nào có thể báo cho caller rằng một giao dịch đã được lưu bền vững theo mức cam kết của ứng dụng.

## 2. Phân biệt `flush`, `close`, `force` và `sync`

| Thao tác | Tầng tác động chính | Ý nghĩa |
|---|---|---|
| `flush()` | Bộ đệm ứng dụng | Đẩy byte/ký tự đang giữ trong buffer xuống stream bên dưới |
| `close()` | Tài nguyên Java và lớp I/O | Hoàn tất luồng, thường flush buffer, rồi giải phóng tài nguyên |
| `FileChannel.force(false)` | File channel và hệ thống lưu trữ | Yêu cầu đồng bộ nội dung tệp; metadata không cần cho việc đọc lại có thể không được đồng bộ |
| `FileChannel.force(true)` | File channel và hệ thống lưu trữ | Yêu cầu đồng bộ nội dung cùng metadata của tệp |
| `FileDescriptor.sync()` | File descriptor và hệ thống lưu trữ | Yêu cầu đồng bộ các thay đổi dữ liệu và thuộc tính gắn với descriptor |

Ví dụ, `BufferedOutputStream.flush()` không đồng nghĩa với `FileDescriptor.sync()`. Flush có thể chỉ chuyển byte từ buffer Java sang `FileOutputStream`; dữ liệu vẫn có thể nằm trong page cache. Nếu ứng dụng cần yêu cầu đồng bộ, phải gọi `sync()` sau khi flush.

Tương tự, đóng `FileOutputStream` hoặc `FileChannel` không phải cam kết rằng mọi thay đổi đã được ghi bền vững xuống thiết bị. Đóng tài nguyên là việc cần làm để giải phóng handle và hoàn tất các lớp I/O, nhưng khi nghiệp vụ yêu cầu độ bền tại một thời điểm cụ thể, hãy gọi API đồng bộ rõ ràng trước khi xác nhận thành công.

## 3. `FileChannel.force(boolean metaData)` làm gì?

`FileChannel.force(boolean metaData)` yêu cầu ghi các thay đổi của tệp gắn với channel xuống thiết bị lưu trữ. Tham số `metaData` điều khiển việc đồng bộ metadata:

- `force(false)`: yêu cầu đồng bộ nội dung tệp. Metadata không cần thiết để đọc lại nội dung có thể không được đồng bộ.
- `force(true)`: yêu cầu đồng bộ cả nội dung và metadata của tệp.

Metadata có thể gồm kích thước tệp, thời gian sửa đổi và các thuộc tính tệp khác. Khi tạo tệp mới hoặc mở rộng tệp, metadata như kích thước có thể quan trọng để đọc lại nội dung. Nếu muốn yêu cầu đồng bộ cả nội dung lẫn metadata của chính tệp, dùng `force(true)`.

Theo hợp đồng Java, với tệp nằm trên thiết bị lưu trữ cục bộ, khi `force` trả về thì các thay đổi của tệp được thực hiện qua channel kể từ khi channel được tạo hoặc từ lần gọi `force` gần nhất đã được ghi xuống thiết bị. Với tệp không nằm trên thiết bị lưu trữ cục bộ, Java không đưa ra cùng mức bảo đảm. Hành vi cụ thể còn phụ thuộc provider và nền tảng.

Phạm vi cần được hiểu đúng: `force` được gọi trên channel gắn với tệp đó; không nên dùng một channel để suy ra rằng mọi thay đổi đồng thời từ writer khác hoặc mọi vùng nhớ ánh xạ đều đã được đồng bộ. Nếu sửa dữ liệu thông qua `MappedByteBuffer`, API dành cho vùng ánh xạ là `MappedByteBuffer.force()`. Khi nhiều đối tượng cùng truy cập tệp, ứng dụng vẫn cần quy tắc đồng bộ và một ranh giới commit rõ ràng.

### Ví dụ ghi và force bằng `FileChannel`

```java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static void writeAndForce(Path path, byte[] bytes) throws IOException {
    try (FileChannel channel = FileChannel.open(
            path,
            StandardOpenOption.CREATE,
            StandardOpenOption.WRITE,
            StandardOpenOption.TRUNCATE_EXISTING)) {
        ByteBuffer buffer = ByteBuffer.wrap(bytes);
        while (buffer.hasRemaining()) {
            int written = channel.write(buffer);
            if (written == 0) {
                throw new IOException("Write made no progress");
            }
        }

        channel.force(true);
    }
}
```

Vòng lặp bảo đảm toàn bộ byte trong buffer được ghi vì một lần `write` có thể tiêu thụ ít byte hơn số byte còn lại. `force(true)` được gọi sau khi ghi xong và trước khi channel đóng. Nếu ghi hoặc force ném `IOException`, phương thức không được báo thành công cho caller.

Ví dụ dùng `TRUNCATE_EXISTING`, vì vậy nó thay nội dung cũ ngay khi mở. Với tệp quan trọng cần giữ bản cũ khi thao tác thất bại, hãy ghi vào tệp tạm, force tệp tạm, kiểm tra rồi công bố theo quy trình thay thế an toàn.

## 4. Khi nào chọn `force(false)` và `force(true)`?

Chọn tham số theo cam kết về metadata:

| Tình huống | Lựa chọn thường cân nhắc | Giải thích |
|---|---|---|
| Ghi thêm nội dung vào tệp đã có và metadata không cần được đồng bộ ở mỗi commit | `force(false)` | Tập trung vào nội dung; metadata không cần thiết có thể được ghi sau |
| Tạo tệp mới hoặc thay đổi kích thước tệp | `force(true)` | Yêu cầu đồng bộ cả nội dung và metadata của tệp |
| Ghi snapshot hoàn chỉnh trước khi công bố | `force(true)` | Muốn nội dung và metadata của snapshot được đồng bộ trước bước move |
| Ghi nhật ký theo batch | `force(false)` hoặc `force(true)` tùy định dạng và cam kết | Xác định metadata nào cần bền vững để đọc lại đúng |
| Không rõ metadata nào quan trọng | `force(true)` là lựa chọn thận trọng hơn | Có thể tốn chi phí I/O cao hơn |

`force(false)` không có nghĩa metadata chắc chắn không được ghi; nó chỉ không yêu cầu đồng bộ những metadata không cần thiết để đọc lại nội dung. Provider vẫn có thể ghi metadata nhiều hơn mức tối thiểu.

Nếu ứng dụng dựa vào kích thước tệp, tên tệp hoặc metadata khác để phục hồi, phải xác định riêng chúng cần được đồng bộ ở bước nào. `force(true)` đồng bộ metadata của tệp, nhưng không tự đồng bộ mục thư mục cha sau thao tác tạo, đổi tên hoặc xóa.

## 5. `FileDescriptor.sync()` làm gì?

`FileDescriptor` đại diện cho descriptor nền tảng của một tệp đang mở. `FileOutputStream.getFD()` trả về descriptor của stream. Gọi `sync()` yêu cầu đồng bộ các buffer hệ thống để dữ liệu đã sửa và các thuộc tính liên quan của tệp được ghi xuống thiết bị lưu trữ.

Phương thức không nhận tham số boolean. Khác với `FileChannel.force`, caller không chọn riêng nội dung hay metadata bằng đối số. `sync()` có thể ném `SyncFailedException`, là một loại `IOException`, nếu hệ thống không thể đồng bộ.

### Ví dụ với `FileOutputStream`

```java
import java.io.FileOutputStream;
import java.io.IOException;
import java.nio.file.Path;

static void writeAndSync(Path path, byte[] bytes) throws IOException {
    try (FileOutputStream out = new FileOutputStream(path.toFile())) {
        out.write(bytes);
        out.getFD().sync();
    }
}
```

`FileOutputStream` không thêm buffer byte cấp ứng dụng như `BufferedOutputStream`, nên sau `write` có thể gọi `sync` trực tiếp. Dữ liệu vẫn có thể được kernel hoặc thiết bị cache, và `sync` yêu cầu các tầng hệ thống thực hiện đồng bộ theo hợp đồng của nền tảng.

### Dùng cùng `BufferedOutputStream`

Nếu có lớp buffer ở trên `FileOutputStream`, phải flush trước khi sync:

```java
import java.io.BufferedOutputStream;
import java.io.FileOutputStream;
import java.io.IOException;
import java.nio.file.Path;

static void bufferedWriteAndSync(Path path, byte[] bytes)
        throws IOException {
    try (FileOutputStream file = new FileOutputStream(path.toFile());
         BufferedOutputStream out = new BufferedOutputStream(file)) {
        out.write(bytes);
        out.flush();
        file.getFD().sync();
    }
}
```

Hai tài nguyên được khai báo theo thứ tự `file` rồi `out`, nên try-with-resources đóng `out` trước, sau đó đóng `file`. Lời gọi `flush()` chuyển byte khỏi buffer của `BufferedOutputStream` trước khi `sync()` yêu cầu đồng bộ descriptor. Không ghi thêm byte sau `sync()` nếu caller định xác nhận batch vừa rồi đã bền vững; mọi byte ghi sau đó cần một lần đồng bộ mới theo cam kết tương ứng.

## 6. So sánh `FileChannel.force` và `FileDescriptor.sync`

| Tiêu chí | `FileChannel.force(boolean)` | `FileDescriptor.sync()` |
|---|---|---|
| Đối tượng gọi | `FileChannel` | `FileDescriptor` |
| Tham số | `true` hoặc `false` | Không có |
| Điều khiển metadata | Có thể chọn yêu cầu metadata | Đồng bộ dữ liệu và thuộc tính đã thay đổi gắn với descriptor |
| Cách thường lấy | `FileChannel.open(...)` | `FileOutputStream.getFD()` hoặc `RandomAccessFile.getFD()` |
| Trường hợp phù hợp | NIO, `ByteBuffer`, positional I/O, channel | Luồng dựa trên `FileOutputStream` hoặc `RandomAccessFile` |
| Lỗi | `IOException` | `SyncFailedException`/`IOException` |

Hai API phục vụ mục tiêu tương tự nhưng không nên gọi cả hai một cách máy móc sau mỗi lần ghi. Chọn API gắn với abstraction mà ứng dụng đang sử dụng. Nếu đã ghi qua `FileChannel`, gọi `force`; nếu ghi qua `FileOutputStream` và cần truy cập descriptor, gọi `getFD().sync()` sau khi flush mọi buffer bọc bên ngoài.

`FileOutputStream.getChannel()` trả về channel gắn với cùng file descriptor. Hai đối tượng này chia sẻ tài nguyên nền tảng; không nên quản lý vị trí hoặc vòng đời của chúng như hai tệp độc lập. Hãy chọn một đường ghi chính và đồng bộ qua abstraction đó.

## 7. `RandomAccessFile` cũng có thể đồng bộ

`RandomAccessFile` cung cấp `getFD()` nên có thể gọi `sync()` sau khi ghi:

```java
import java.io.IOException;
import java.io.RandomAccessFile;
import java.nio.file.Path;

static void updateAndSync(Path path, long offset, long value)
        throws IOException {
    try (RandomAccessFile file = new RandomAccessFile(path.toFile(), "rw")) {
        file.seek(offset);
        file.writeLong(value);
        file.getFD().sync();
    }
}
```

Ví dụ minh họa thứ tự `seek`, ghi và sync. Nó chưa giải quyết việc ghi một bản ghi nhiều trường có thể bị dở nếu tiến trình dừng giữa chừng; `sync()` không biến nhiều lần ghi thành một giao dịch nguyên tử. Nếu nhiều luồng hoặc tiến trình cập nhật cùng vùng, cần khóa hoặc giao thức revision/transaction.

## 8. Buffer ứng dụng phải được đẩy trước khi đồng bộ

Một lỗi phổ biến là gọi `force` hoặc `sync` trong khi dữ liệu vẫn nằm trong buffer của ứng dụng. Ví dụ:

```java
BufferedOutputStream out = new BufferedOutputStream(fileOutputStream);
out.write(payload);
fileOutputStream.getFD().sync(); // Sai thứ tự nếu payload còn trong out buffer.
```

Trong trường hợp này, `sync()` chỉ có thể đồng bộ dữ liệu đã đến file descriptor. Các byte chưa rời `BufferedOutputStream` chưa được chuyển đến descriptor. Thứ tự đúng là:

```java
out.write(payload);
out.flush();
fileOutputStream.getFD().sync();
```

Với `BufferedWriter`, cần flush writer để đẩy ký tự qua encoder xuống byte stream, rồi flush các buffer byte nếu có, sau đó mới gọi `sync`. Với `FileChannel` ghi trực tiếp từ `ByteBuffer`, không có `BufferedOutputStream` bao ngoài thì chỉ cần ghi hết buffer vào channel rồi gọi `force`.

Nếu codec streaming tự tạo buffer nội bộ, codec phải hoàn tất hoặc flush buffer của chính nó trước khi trả về; lớp storage chịu trách nhiệm force/sync ở ranh giới commit. Hợp đồng giữa các lớp cần nêu rõ ai flush buffer nào.

## 9. Đồng bộ theo batch và ranh giới commit

Gọi `force` hoặc `sync` sau mỗi byte hay mỗi bản ghi nhỏ có thể làm giảm thông lượng đáng kể. Một nhật ký có thể gom nhiều bản ghi thành batch, ghi dấu commit, rồi đồng bộ một lần:

```java
writeRecord(channel, firstRecord);
writeRecord(channel, secondRecord);
writeCommitMarker(channel, transactionId);
channel.force(true);
acknowledgeTransaction(transactionId);
```

Đây là thứ tự khái niệm: ghi đủ nội dung giao dịch, ghi marker xác nhận, đồng bộ rồi mới trả kết quả thành công. Định dạng thật cần sequence, length, checksum và cách liên kết marker với đúng transaction. Khi khởi động, ứng dụng chỉ áp dụng giao dịch có đủ bản ghi và commit marker hợp lệ.

Nếu batch chứa nhiều giao dịch, cần xác định chính xác giao dịch nào đã được xác nhận sau lần force. Nếu force thất bại, không nên trả thành công cho bất kỳ giao dịch nào phụ thuộc vào batch đó cho đến khi có quy trình phục hồi xác định trạng thái. Caller có thể thử lại, vì vậy các thao tác nghiệp vụ cần idempotent hoặc có transaction ID để tránh áp dụng hai lần.

Hai chỉ số thường dùng để diễn đạt yêu cầu:

- **RPO (Recovery Point Objective):** lượng dữ liệu tối đa có thể chấp nhận mất khi sự cố xảy ra.
- **RTO (Recovery Time Objective):** thời gian mục tiêu để phục hồi dịch vụ.

RPO càng thấp thường cần đồng bộ thường xuyên hơn, đổi lại chi phí I/O cao hơn. RTO thấp có thể cần snapshot định kỳ và nhật ký có giới hạn để không phải replay quá nhiều dữ liệu.

## 10. `SYNC` và `DSYNC` khi mở tệp

Ngoài việc gọi đồng bộ theo thời điểm, Java có `StandardOpenOption.SYNC` và `StandardOpenOption.DSYNC`:

- `SYNC` yêu cầu cập nhật nội dung và metadata của tệp được ghi đồng bộ.
- `DSYNC` yêu cầu đồng bộ nội dung và metadata cần thiết để đọc lại dữ liệu.

Ví dụ:

```java
try (FileChannel channel = FileChannel.open(
        path,
        StandardOpenOption.CREATE,
        StandardOpenOption.WRITE,
        StandardOpenOption.DSYNC)) {
    writeRecord(channel, recordBytes);
}
```

Các tùy chọn này áp dụng chính sách đồng bộ cho các cập nhật qua channel, có thể làm tăng chi phí từng lần ghi. Chúng hữu ích khi ứng dụng muốn chế độ đồng bộ ngay từ lúc mở. Nếu cần gom nhiều bản ghi rồi đồng bộ một lần, mở channel bình thường và gọi `force` tại ranh giới commit thường dễ kiểm soát hơn.

`SYNC`/`DSYNC` không thay thế buffer flush. Nếu một lớp `BufferedOutputStream` nằm phía trên channel, vẫn phải flush lớp đó để byte đến channel trước khi có thể được đồng bộ. Hỗ trợ và chi phí còn phụ thuộc provider và hệ thống tệp.

## 11. Đồng bộ tệp không đồng nghĩa với thay thế nguyên tử

Một quy trình ghi snapshot thường cần cả đồng bộ và công bố:

1. Tạo tệp tạm cùng thư mục với tệp đích.
2. Ghi hết byte mới vào tệp tạm.
3. Flush buffer ứng dụng.
4. Gọi `force(true)` hoặc `sync()` trên tệp tạm.
5. Kiểm tra schema, version và checksum.
6. Di chuyển tệp tạm sang tên đích bằng `ATOMIC_MOVE` nếu provider hỗ trợ.
7. Đồng bộ metadata thư mục nếu nền tảng và yêu cầu durability đòi hỏi.

`force` hoặc `sync` xử lý độ bền của dữ liệu tệp. `ATOMIC_MOVE` xử lý tính nguyên tử của thao tác công bố theo provider. Gọi force không làm rename nguyên tử; gọi atomic move cũng không chứng minh metadata thư mục đã bền vững sau mất điện.

Khi dùng `Files.move` với `ATOMIC_MOVE`, Java quy định các tùy chọn khác bị bỏ qua; nếu đích tồn tại, hành vi thay thế phụ thuộc provider. Cần kiểm thử trên filesystem mục tiêu và không âm thầm hạ cấp sang copy/delete nếu atomicity là yêu cầu bắt buộc.

## 12. Metadata thư mục là một vấn đề riêng

`FileChannel.force(true)` yêu cầu đồng bộ nội dung và metadata của chính tệp. Nó không tự đồng bộ mục thư mục chứa tên tệp. Các thao tác tạo tệp, đổi tên hoặc xóa tệp làm thay đổi metadata thư mục.

Nếu ứng dụng cần bảo đảm tên tệp mới vẫn tồn tại sau mất điện, một số hệ điều hành/filesystem yêu cầu đồng bộ thư mục cha sau thao tác rename. Java NIO không có API di động và đồng nhất để `fsync` thư mục trên mọi nền tảng. Có thể cần cơ chế riêng theo hệ điều hành hoặc một giao thức generation/manifest phù hợp với nền tảng triển khai.

Vì vậy, hãy diễn đạt mức bảo đảm một cách chính xác: dữ liệu tệp đã được yêu cầu đồng bộ; thao tác đổi tên đã được provider thực hiện nguyên tử; metadata thư mục có được đồng bộ hay không phụ thuộc cơ chế nền tảng đã triển khai. Không nên tuyên bố durability tuyệt đối chỉ từ một lần gọi `force(true)`.

## 13. Cache của thiết bị và giới hạn phần cứng

Sau khi hệ điều hành gửi lệnh ghi, controller hoặc thiết bị có thể giữ dữ liệu trong cache riêng. Nếu cache này là volatile, mất điện có thể làm mất dữ liệu dù ứng dụng đã nhận kết quả ghi ở tầng thấp hơn.

Hệ điều hành và driver có thể gửi lệnh flush hoặc cơ chế tương đương để yêu cầu thiết bị hoàn tất ghi. Một số thiết bị và controller có power-loss protection bằng tụ điện hoặc nguồn dự phòng. Mức bảo đảm cuối cùng phụ thuộc firmware và việc thiết bị thực hiện đúng giao thức.

Không phải mọi thiết bị đều có cùng chính sách cache. Với dữ liệu quan trọng, cần xác minh loại SSD/HDD, controller, RAID cache, cấu hình write cache và cơ chế bảo vệ mất điện của môi trường triển khai. Java chỉ có thể yêu cầu đồng bộ theo API; nó không thể sửa firmware báo hoàn tất sai hoặc bảo vệ một thiết bị hỏng vật lý.

## 14. Đồng bộ trên hệ thống tệp mạng

Hợp đồng `FileChannel.force` và `FileDescriptor.sync` không tạo ra cùng mức bảo đảm cho mọi loại lưu trữ. Java nêu rõ không có bảo đảm tương tự cho tệp không nằm trên thiết bị lưu trữ cục bộ. Với NFS, SMB hoặc storage gateway, kết quả còn phụ thuộc protocol, server, mount option, cache client và cách server xác nhận ghi.

Nếu ứng dụng triển khai trên hệ thống tệp mạng, cần kiểm tra:

- Server xác nhận ghi khi byte đã ở RAM hay đã bền vững trên thiết bị?
- Lệnh đồng bộ từ client được chuyển tiếp và thực thi ra sao?
- Cache client có thể trả dữ liệu cũ sau khi writer khác cập nhật không?
- Rename có nguyên tử trong cùng export/share không?
- File lock có được hỗ trợ và phối hợp giữa các client không?

Không dựa vào kết quả trên ổ đĩa cục bộ để suy ra mức durability trên network filesystem. Hãy thử nghiệm và đọc tài liệu của đúng hệ thống lưu trữ.

## 15. Xử lý lỗi đồng bộ

`FileChannel.force` có thể ném `IOException`. `FileDescriptor.sync` có thể ném `SyncFailedException`. Các lỗi này phải được xem là thất bại của bước đồng bộ; ứng dụng không nên xác nhận dữ liệu đã bền vững.

Ví dụ xử lý ở tầng repository:

```java
try {
    writeBatch(channel, batch);
    channel.force(true);
    markCommitted(batch.id());
} catch (IOException error) {
    markCommitUncertain(batch.id());
    throw error;
}
```

`markCommitUncertain` đại diện cho việc ghi nhận trạng thái chưa thể kết luận; nó không nên ghi đè hoặc tự giả định giao dịch đã thất bại hoàn toàn. Nếu lỗi xảy ra trong lúc force, một phần hoặc toàn bộ dữ liệu có thể đã được ghi xuống thiết bị nhưng caller không nhận được xác nhận. Khi khởi động, cần đọc journal, kiểm tra commit marker và checksum để xác định trạng thái thực tế.

Không nên bắt `IOException` rồi bỏ qua để tiếp tục như thể giao dịch đã hoàn tất. Cũng không nên retry mù một thao tác không idempotent; hãy dùng transaction ID, sequence hoặc kiểm tra trạng thái trước khi phát lại.

## 16. Kiểm thử độ bền và các điểm dừng

Kiểm thử cần phân biệt lỗi tiến trình với lỗi hệ điều hành hoặc mất điện. Giết tiến trình không làm kernel dừng; page cache vẫn có thể được writeback sau đó. Do đó, kiểm thử process crash không chứng minh khả năng chịu power loss.

Các điểm cần kiểm thử:

| Điểm dừng/lỗi | Điều cần xác minh |
|---|---|
| Trước khi flush buffer ứng dụng | Dữ liệu chưa được xác nhận; lần khởi động sau không áp dụng phần ghi dở |
| Sau flush nhưng trước force/sync | Không coi dữ liệu là bền vững chỉ vì stream đã flush |
| Trong lúc ghi | Parser nhận diện bản ghi/tệp thiếu và dừng theo chính sách |
| Force/sync ném lỗi | Caller không nhận xác nhận thành công; trạng thái được kiểm tra khi phục hồi |
| Sau force nhưng trước atomic move | Tệp tạm có thể hợp lệ nhưng chưa được công bố |
| Sau move nhưng trước đồng bộ thư mục (nếu cần) | Kiểm tra hành vi phục hồi tên tệp trên filesystem mục tiêu |
| Hai writer cùng cập nhật | Khóa hoặc revision ngăn mất cập nhật |
| Thiết bị/network storage trả lỗi | Lỗi được truyền lên và không bị che giấu |

Nên dùng thư mục tạm cho kiểm thử I/O thông thường, tiêm lỗi tại từng bước và khởi động lại tiến trình để xác minh giao thức. Kiểm thử mất điện thực sự cần môi trường phần cứng có kiểm soát hoặc bằng chứng từ nhà cung cấp thiết bị và filesystem; không mô phỏng được đầy đủ chỉ bằng cách ném exception trong JVM.

## 17. Chọn API theo cách ứng dụng ghi dữ liệu

| Cách ghi | API đồng bộ thường dùng | Thứ tự |
|---|---|---|
| `FileChannel` + `ByteBuffer` | `channel.force(true/false)` | Ghi hết buffer → force → xác nhận |
| `FileOutputStream` | `out.getFD().sync()` | Ghi byte → sync → xác nhận |
| `BufferedOutputStream` bọc `FileOutputStream` | `file.getFD().sync()` | Ghi → flush buffer → sync descriptor → xác nhận |
| `BufferedWriter` bọc `OutputStreamWriter`/`FileOutputStream` | `file.getFD().sync()` | Ghi ký tự → flush writer/encoder → sync descriptor → xác nhận |
| `RandomAccessFile` | `file.getFD().sync()` | Seek/ghi → sync descriptor → xác nhận |
| `FileChannel` mở với `SYNC`/`DSYNC` | Đồng bộ theo từng cập nhật qua channel | Mở với option phù hợp → ghi → xử lý lỗi từng lần ghi |

Chọn một cơ chế phù hợp với abstraction đang dùng. Tránh gọi đồng thời nhiều API đồng bộ cho cùng một batch nếu không có lý do và hiểu rõ chi phí. Điều quan trọng là byte đã rời mọi buffer ứng dụng, thao tác đồng bộ hoàn tất và caller chỉ nhận thành công sau ranh giới commit đã định.

## 18. Checklist thiết kế

Trước khi xác nhận một lần ghi là bền vững, hãy trả lời:

- Có lớp buffer nào nằm giữa ứng dụng và channel/descriptor không?
- Mọi buffer ứng dụng đã được flush chưa?
- Ghi đã tiêu thụ hết `ByteBuffer` hoặc payload chưa?
- Cần đồng bộ nội dung hay cả metadata của tệp?
- Đang dùng `FileChannel.force` hay `FileDescriptor.sync` và vì sao?
- Lỗi `IOException`/`SyncFailedException` được truyền lên thế nào?
- Tệp có được tạo hoặc đổi tên không; metadata thư mục có cần đồng bộ riêng không?
- Có nhiều writer hoặc reader đồng thời không?
- Thiết bị là local hay network filesystem; mức bảo đảm thực tế là gì?
- Giao dịch có sequence/commit marker để phục hồi sau lỗi không?
- Đã kiểm thử process crash và đánh giá riêng power-loss behavior chưa?

`FileChannel.force` phù hợp khi làm việc trực tiếp với NIO channel và cần chọn mức đồng bộ metadata. `FileDescriptor.sync` phù hợp với các luồng dựa trên file descriptor như `FileOutputStream` hoặc `RandomAccessFile`. Cả hai đều có vai trò yêu cầu hệ thống đồng bộ dữ liệu đã ghi, nhưng phải đặt sau khi buffer ứng dụng được flush và trước khi xác nhận commit. Để bảo vệ dữ liệu qua sự cố, hãy kết hợp đúng API với framing, commit protocol, ghi tệp tạm, atomic move, xử lý metadata thư mục và kiểm thử trên đúng nền tảng lưu trữ.
