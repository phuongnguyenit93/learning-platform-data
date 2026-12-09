# Vai trò của tùy chọn SYNC và DSYNC khi mở tệp

Khi ứng dụng ghi dữ liệu vào tệp, một lần gọi `write()` trả về không nhất thiết có nghĩa dữ liệu đã được đồng bộ bền vững xuống thiết bị lưu trữ. Hệ điều hành và filesystem thường dùng cache để tăng hiệu năng. Java NIO.2 cung cấp hai tùy chọn mở tệp là `StandardOpenOption.SYNC` và `StandardOpenOption.DSYNC` để yêu cầu các cập nhật được ghi đồng bộ theo từng thao tác ghi.

`SYNC` yêu cầu đồng bộ cả nội dung tệp và metadata của tệp. `DSYNC` yêu cầu đồng bộ nội dung tệp; các metadata khác có thể được cập nhật theo cách ít nghiêm ngặt hơn. Hai tùy chọn này ảnh hưởng đến cách các lần ghi được hoàn tất trong suốt vòng đời channel. Chúng khác với `FileChannel.force(...)`, vốn cho phép ứng dụng chủ động yêu cầu đồng bộ tại một điểm cụ thể.

Bài học thuộc module `DATA_PERSISTENCE_FILE_PERSISTENCE`, tập trung vào lưu trữ bền vững bằng Java `Path`, `Files`, định dạng bản ghi, ghi nguyên tử, khóa liên tiến trình, kiểm soát toàn vẹn và phục hồi sự cố. Các ví dụ dùng Java 11 trở lên. Mức bảo đảm thực tế còn phụ thuộc filesystem provider, hệ điều hành, loại thiết bị và cách cache lưu trữ được cấu hình.

## Mục tiêu

Sau bài học, bạn có thể:

- Giải thích sự khác nhau giữa `SYNC` và `DSYNC`.
- Mở `FileChannel` với tùy chọn đồng bộ phù hợp.
- Phân biệt tùy chọn đồng bộ khi mở tệp với `flush()`, `close()` và `force()`.
- Chọn mức đồng bộ theo yêu cầu durability, chi phí I/O và kiểu cập nhật.
- Hiểu vì sao đồng bộ một tệp không tự bảo đảm entry thư mục sau khi tạo hoặc đổi tên.
- Kết hợp `SYNC`/`DSYNC` với record framing, checksum, khóa và phục hồi journal.
- Thiết kế benchmark và kiểm thử trên filesystem triển khai thực tế.

## 1. Vì sao cần đồng bộ dữ liệu?

Khi ứng dụng ghi byte, dữ liệu có thể đi qua nhiều lớp trước khi nằm ổn định trên phương tiện lưu trữ:

1. Buffer của ứng dụng, ví dụ `BufferedOutputStream` hoặc `BufferedWriter`.
2. API Java như `FileChannel` hoặc `OutputStream`.
3. Cache của hệ điều hành và filesystem.
4. Cache của bộ điều khiển hoặc thiết bị lưu trữ.
5. Phương tiện lưu trữ cuối cùng.

Việc một phương thức ghi trả về bình thường thường chỉ xác nhận dữ liệu đã được chấp nhận ở lớp I/O theo hợp đồng của API. Hệ điều hành có thể trì hoãn việc ghi xuống thiết bị để gom nhiều cập nhật thành một hoạt động hiệu quả hơn.

Nếu tiến trình bị dừng đột ngột, hệ điều hành vẫn có thể tiếp tục flush dữ liệu trong page cache. Nhưng nếu hệ điều hành crash hoặc mất điện, những byte chưa được đồng bộ có thể bị mất. Với dữ liệu quan trọng như journal, trạng thái giao dịch hoặc manifest, ứng dụng cần xác định rõ thời điểm nào được coi là commit và yêu cầu mức durability tương ứng.

`SYNC` và `DSYNC` cho phép yêu cầu chế độ ghi đồng bộ ngay từ lúc mở tệp. Thay vì chờ đến một checkpoint rồi gọi `force`, mỗi cập nhật ghi qua channel sẽ chịu ngữ nghĩa đồng bộ mà tùy chọn đó yêu cầu.

## 2. `SYNC`: đồng bộ nội dung và metadata

`StandardOpenOption.SYNC` yêu cầu mọi cập nhật đối với **nội dung hoặc metadata của tệp** được ghi đồng bộ xuống thiết bị lưu trữ theo hợp đồng của provider.

Metadata của tệp có thể bao gồm thông tin như kích thước, thời điểm sửa đổi và các thuộc tính filesystem liên quan. Khi ứng dụng ghi nối tiếp hoặc ghi mở rộng tệp, cả byte nội dung và metadata thuộc phạm vi yêu cầu đồng bộ đều cần được xử lý theo chế độ `SYNC`.

Ví dụ mở channel với `SYNC`:

```java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

void writeWithSync(Path path, byte[] content) throws IOException {
    try (FileChannel channel = FileChannel.open(
            path,
            StandardOpenOption.CREATE,
            StandardOpenOption.WRITE,
            StandardOpenOption.TRUNCATE_EXISTING,
            StandardOpenOption.SYNC)) {
        ByteBuffer buffer = ByteBuffer.wrap(content);
        while (buffer.hasRemaining()) {
            int written = channel.write(buffer);
            if (written == 0) {
                throw new IOException("Write made no progress");
            }
        }
    }
}
```

Trong ví dụ này, các lần ghi qua channel được thực hiện theo chế độ `SYNC`. `TRUNCATE_EXISTING` làm thay đổi nội dung/kích thước tệp ngay khi mở; nếu ứng dụng cần giữ bản cũ khi cập nhật thất bại, không nên dùng cách ghi trực tiếp này. Hãy ghi vào tệp tạm rồi công bố bằng quy trình thay thế an toàn.

### Khi nào cân nhắc SYNC?

`SYNC` phù hợp khi ứng dụng cần yêu cầu cả nội dung và metadata tệp được đồng bộ cho mỗi lần cập nhật, và chi phí I/O tăng thêm có thể chấp nhận được. Ví dụ, một số định dạng hoặc giao thức có thể phụ thuộc vào metadata tệp được cập nhật cùng nội dung. Tuy nhiên, nếu chỉ cần bảo vệ byte dữ liệu và không cần đồng bộ mọi metadata ở mỗi lần ghi, `DSYNC` có thể phù hợp hơn.

Không nên chọn `SYNC` chỉ vì tên của nó nghe có vẻ an toàn hơn. Hãy xác định metadata nào thực sự thuộc hợp đồng dữ liệu và đo chi phí trên filesystem mục tiêu.

## 3. `DSYNC`: đồng bộ nội dung tệp

`StandardOpenOption.DSYNC` yêu cầu mọi cập nhật đối với **nội dung tệp** được ghi đồng bộ xuống thiết bị lưu trữ. Những cập nhật metadata khác không nhất thiết phải được đồng bộ cùng mức nghiêm ngặt như `SYNC`.

Đây là lựa chọn thường phù hợp với journal hoặc log append-only khi điều quan trọng là byte của bản ghi đã ghi phải được đồng bộ, còn việc đồng bộ mọi metadata tệp sau từng lần ghi không phải yêu cầu riêng của ứng dụng.

Ví dụ:

```java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

void appendWithDsync(Path journal, byte[] record) throws IOException {
    try (FileChannel channel = FileChannel.open(
            journal,
            StandardOpenOption.CREATE,
            StandardOpenOption.WRITE,
            StandardOpenOption.APPEND,
            StandardOpenOption.DSYNC)) {
        ByteBuffer buffer = ByteBuffer.wrap(record);
        while (buffer.hasRemaining()) {
            int written = channel.write(buffer);
            if (written == 0) {
                throw new IOException("Write made no progress");
            }
        }
    }
}
```

Ví dụ minh họa một lần append. Trong ứng dụng có nhiều bản ghi, thường nên quản lý channel sống lâu thay vì mở/đóng cho từng bản ghi. `APPEND` định vị thao tác ghi ở cuối tệp theo provider; nó không phải khóa liên tiến trình và không bảo đảm một record gồm nhiều lần ghi sẽ không bị xen kẽ với writer khác.

### Metadata nào không được bảo đảm đồng bộ như SYNC?

Với `DSYNC`, ứng dụng yêu cầu đồng bộ nội dung tệp. Các metadata khác, chẳng hạn thời điểm truy cập hoặc một số thuộc tính quản trị, có thể được trì hoãn. Filesystem vẫn có thể đồng bộ metadata cần thiết để nội dung được định vị và đọc lại đúng, nhưng không nên suy ra rằng mọi metadata đã được cập nhật bền vững sau mỗi lần ghi.

## 4. So sánh SYNC và DSYNC

| Tiêu chí | `SYNC` | `DSYNC` |
|---|---|---|
| Nội dung tệp | Yêu cầu đồng bộ | Yêu cầu đồng bộ |
| Metadata tệp | Yêu cầu đồng bộ | Không yêu cầu đồng bộ mọi metadata; chỉ phần cần thiết theo provider/filesystem có thể được cập nhật |
| Mục tiêu | File integrity: nội dung và metadata | Data integrity: nội dung dữ liệu |
| Chi phí tiềm năng | Thường cao hơn do phạm vi metadata rộng hơn | Có thể thấp hơn nếu metadata không cần đồng bộ mỗi lần |
| Trường hợp cân nhắc | Khi metadata cập nhật cùng nội dung là một phần yêu cầu | Journal, log hoặc dữ liệu mà byte nội dung là trọng tâm |

Hai tùy chọn đều mạnh hơn ghi thông thường về yêu cầu đồng bộ, nhưng đều có thể làm giảm throughput và tăng latency. Kết quả phụ thuộc workload, filesystem, thiết bị và provider; không thể kết luận DSYNC luôn nhanh hơn SYNC trong mọi trường hợp.

Không cần kết hợp đồng thời `SYNC` và `DSYNC`. Chọn một chế độ theo hợp đồng cần thiết. `SYNC` đã bao gồm yêu cầu đồng bộ nội dung và metadata; nếu chỉ cần nội dung, chọn `DSYNC`.

## 5. Dùng SYNC/DSYNC với FileChannel

Hai tùy chọn là `OpenOption`, được truyền vào khi mở channel. Chúng không phải phương thức gọi sau khi ghi:

```java
FileChannel syncChannel = FileChannel.open(
        path, StandardOpenOption.CREATE,
        StandardOpenOption.WRITE,
        StandardOpenOption.SYNC);

FileChannel dsyncChannel = FileChannel.open(
        path, StandardOpenOption.CREATE,
        StandardOpenOption.WRITE,
        StandardOpenOption.DSYNC);
```

Hai channel trên chỉ minh họa cách mở; trong mã thực tế cần quản lý chúng bằng try-with-resources hoặc một đối tượng sở hữu vòng đời rõ ràng. Nếu provider không hỗ trợ một tùy chọn hoặc loại filesystem có hành vi đặc thù, thao tác mở/ghi có thể thất bại hoặc có ngữ nghĩa khác với kỳ vọng của ứng dụng. Hãy kiểm tra tài liệu provider và chạy kiểm thử trên môi trường triển khai.

`SYNC` và `DSYNC` có thể kết hợp với các tùy chọn như `CREATE`, `WRITE`, `APPEND` hoặc `TRUNCATE_EXISTING` khi tổ hợp đó được provider hỗ trợ. Cần tránh các tổ hợp mâu thuẫn như vừa `APPEND` vừa yêu cầu vị trí ghi tùy ý; với append, dùng `write(buffer)` và để provider chọn vị trí cuối tệp.

### Ghi nhiều bản ghi qua cùng channel

```java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

void appendJournal(Path path, Iterable<byte[]> records) throws IOException {
    try (FileChannel channel = FileChannel.open(
            path,
            StandardOpenOption.CREATE,
            StandardOpenOption.WRITE,
            StandardOpenOption.APPEND,
            StandardOpenOption.DSYNC)) {
        for (byte[] record : records) {
            ByteBuffer buffer = ByteBuffer.wrap(record);
            while (buffer.hasRemaining()) {
                int written = channel.write(buffer);
                if (written == 0) {
                    throw new IOException("Write made no progress");
                }
            }
        }
    }
}
```

Mỗi lần `write` qua channel chịu chế độ đồng bộ đã chọn. Nếu một record được ghi qua nhiều lần write do partial write, các phần đã ghi có thể đã được đồng bộ trước khi toàn record hoàn tất. Nếu tiến trình dừng giữa record, tệp vẫn có thể kết thúc bằng một record không hoàn chỉnh. SYNC/DSYNC không biến một chuỗi nhiều lần write thành giao dịch nguyên tử.

## 6. Phân biệt với flush, close và force

Các cơ chế dưới đây giải quyết những tầng khác nhau:

| Cơ chế | Thời điểm tác động | Phạm vi chính |
|---|---|---|
| `flush()` | Khi ứng dụng gọi trên stream/writer có buffer | Đẩy dữ liệu khỏi buffer Java xuống lớp bên dưới |
| `close()` | Khi tài nguyên được đóng | Hoàn tất/giải phóng tài nguyên; stream có buffer thường flush trước khi đóng |
| `FileChannel.force(false)` | Khi ứng dụng chủ động gọi | Yêu cầu đồng bộ nội dung tệp đã thay đổi |
| `FileChannel.force(true)` | Khi ứng dụng chủ động gọi | Yêu cầu đồng bộ nội dung và metadata tệp đã thay đổi |
| Mở với `DSYNC` | Trong suốt vòng đời channel | Yêu cầu đồng bộ nội dung ở mỗi lần cập nhật |
| Mở với `SYNC` | Trong suốt vòng đời channel | Yêu cầu đồng bộ nội dung và metadata ở mỗi lần cập nhật |

### `flush()` không phải đồng bộ thiết bị

Nếu dùng `BufferedOutputStream`, lời gọi `write()` có thể chỉ cập nhật buffer Java. `flush()` đẩy byte xuống stream bên dưới. Nếu stream bên dưới ghi qua channel mở với `DSYNC`, các lần ghi channel được thực hiện theo chế độ đồng bộ đó. Nếu stream bên dưới là channel thông thường, flush không tự thêm yêu cầu force.

### `close()` không thay thế force

Đóng tài nguyên giải phóng handle và thường flush buffer của lớp Java. Với channel mở bằng `SYNC` hoặc `DSYNC`, các cập nhật ghi qua channel chịu chế độ đồng bộ tương ứng. Với channel thông thường, chỉ gọi `close()` không tạo một bảo đảm phổ quát rằng dữ liệu đã bền vững qua mất điện.

### `force()` là checkpoint chủ động

`force(false)` và `force(true)` hữu ích khi ứng dụng muốn gom nhiều cập nhật rồi yêu cầu đồng bộ tại một điểm commit. `SYNC`/`DSYNC` áp dụng yêu cầu đồng bộ cho từng cập nhật ghi. Nếu channel đã mở với một trong hai tùy chọn này, gọi `force()` thêm có thể không cần thiết cho các cập nhật đã được đồng bộ theo chế độ đó, nhưng vẫn có thể được dùng như một điểm đồng bộ rõ ràng trong thiết kế. Cần đo và kiểm chứng hành vi trên provider cụ thể.

## 7. SYNC/DSYNC không tạo tính nguyên tử cho bản ghi

Đây là giới hạn quan trọng. Một lần ghi đồng bộ không đồng nghĩa một bản ghi logic được ghi nguyên tử. `FileChannel.write(ByteBuffer)` có thể ghi ít byte hơn buffer còn lại; ứng dụng có thể cần nhiều lần gọi `write`. Crash giữa các lần ghi vẫn có thể để lại phần đầu của record mà thiếu phần sau.

Ví dụ record có cấu trúc:

```text
length | sequence | payload | checksum
```

Khi khởi động, reader cần:

1. Đọc đủ header và kiểm tra length nằm trong giới hạn.
2. Đọc đủ payload và checksum.
3. Xác minh checksum và sequence number.
4. Chỉ chấp nhận record hoàn chỉnh theo quy tắc commit.
5. Dừng ở record cuối không hoàn chỉnh và xử lý phần đuôi theo chính sách.

`DSYNC` giúp các byte đã ghi được yêu cầu đồng bộ theo từng thao tác, nhưng không xác nhận record đã commit. Để bảo vệ ranh giới logic, cần framing, checksum, sequence/commit marker, journal recovery hoặc snapshot/generation.

Nếu một record được tạo từ nhiều trường, hãy encode toàn bộ record vào một buffer trước khi ghi để giảm số lần write. Điều này giảm cơ hội bị ngắt giữa các trường nhưng không đảm bảo một write duy nhất luôn ghi hết hoặc có tính nguyên tử. Vẫn phải xử lý partial write và record bị cắt.

## 8. SYNC/DSYNC không đồng bộ entry thư mục

Một tệp có hai lớp trạng thái cần phân biệt:

- Nội dung và metadata của chính tệp.
- Entry trong thư mục liên kết tên tệp với đối tượng tệp.

`SYNC` yêu cầu đồng bộ metadata của tệp; điều đó không đồng nghĩa entry thư mục đã được đồng bộ. Khi tạo tệp mới, đổi tên hoặc thay thế tệp, thay đổi namespace nằm ở thư mục cha. Java NIO.2 không cung cấp một API di động phổ quát để mở và force thư mục như cách một số hệ điều hành cho phép ở native API.

Vì vậy, ngay cả khi payload đã được ghi với `SYNC` hoặc `DSYNC`, ứng dụng vẫn cần thận trọng với crash/mất điện ngay sau khi tạo hoặc rename. Nếu yêu cầu durability bao gồm việc tên mới chắc chắn tồn tại sau khởi động lại, phải kiểm thử trên nền tảng mục tiêu, hiểu cơ chế đồng bộ thư mục của hệ điều hành và duy trì backup/khả năng phục hồi.

### Kết hợp với ghi thay thế an toàn

Một quy trình cập nhật tệp có thể gồm:

1. Tạo tệp tạm trong cùng filesystem với tệp đích.
2. Mở tệp tạm với `DSYNC` hoặc `SYNC` theo yêu cầu.
3. Ghi đủ nội dung, xử lý partial write và đóng channel.
4. Kiểm tra kích thước, version, checksum và cấu trúc.
5. Công bố bằng `Files.move(..., ATOMIC_MOVE)` nếu provider hỗ trợ.
6. Giữ bản cũ hoặc generation trước theo retention để phục hồi.

Đồng bộ nội dung tệp tạm và công bố tên tệp là hai bước riêng. Atomic move bảo vệ visibility/atomicity của namespace khi được hỗ trợ; SYNC/DSYNC yêu cầu đồng bộ cập nhật nội dung/metadata của tệp. Không cơ chế nào thay thế cơ chế kia.

## 9. Chọn SYNC hay DSYNC theo workload

| Workload | Lựa chọn khởi đầu | Lý do và lưu ý |
|---|---|---|
| Journal append-only, nội dung record là trọng tâm | `DSYNC` | Yêu cầu đồng bộ byte record; vẫn cần framing, checksum và xử lý tail bị cắt. |
| File update mà metadata tệp cũng cần đồng bộ mỗi lần | `SYNC` | Phạm vi đồng bộ rộng hơn; đo chi phí metadata. |
| Snapshot ghi một lần rồi công bố | Channel thường + `force(true)` trước move | Cho phép chọn điểm force rõ ràng; vẫn phải xử lý atomic publication và directory durability. |
| Cache có thể tái tạo | Ghi thông thường hoặc checkpoint theo lô | Tránh chi phí đồng bộ từng lần nếu mất cache không gây mất dữ liệu chuẩn. |
| Nhiều bản ghi có thể group commit | Channel thường + force theo batch, hoặc DSYNC theo từng record | Chọn theo cửa sổ mất dữ liệu tối đa và latency yêu cầu. |
| Tệp cần cập nhật ngẫu nhiên nhiều vùng | `DSYNC` hoặc `SYNC` sau khi benchmark | Xác định vùng commit; positional write không tạo transaction cho nhiều vùng. |

Đây là hướng lựa chọn ban đầu. Nếu ứng dụng cần xác nhận mỗi giao dịch đã bền vững trước khi trả thành công, chế độ đồng bộ từng cập nhật có thể phù hợp. Nếu có thể chấp nhận một cửa sổ mất dữ liệu nhỏ, group commit có thể tăng throughput nhưng phải công bố rõ thời điểm nào giao dịch được coi là committed.

### Chi phí hiệu năng

Ghi đồng bộ có thể làm mỗi lần ghi chờ thiết bị hoàn tất công việc đồng bộ. Latency của thiết bị và filesystem có thể lớn hơn nhiều so với thao tác ghi vào cache. Nếu ghi nhiều record nhỏ, số lần đồng bộ tăng có thể làm throughput giảm mạnh.

Các cách giảm chi phí mà vẫn giữ hợp đồng dữ liệu:

- Encode nhiều trường của một record vào một buffer trước khi ghi.
- Gom nhiều record thành batch nếu nghiệp vụ cho phép group commit.
- Dùng một writer duy nhất để tuần tự hóa cập nhật và giảm tranh chấp.
- Đo `DSYNC`, `SYNC` và force theo batch trên cùng dữ liệu.
- Không dùng synchronous I/O cho dữ liệu cache có thể tái tạo nếu không cần.
- Đặt giới hạn thời gian và backpressure để tránh hàng đợi ghi tăng không kiểm soát.

Không giảm mức đồng bộ chỉ để cải thiện benchmark nếu điều đó làm thay đổi cam kết mất dữ liệu của sản phẩm.

## 10. Nhiều writer, append và khóa liên tiến trình

`SYNC` và `DSYNC` không phải khóa. Hai tiến trình cùng mở một journal với `APPEND` và `DSYNC` vẫn cần giao thức phối hợp. Nếu một record gồm nhiều lần write, các phần ghi của hai writer có thể xen kẽ tùy provider và filesystem.

Một cách tổ chức là dùng một lock file ổn định:

1. Mọi writer mở cùng một lock file.
2. Lấy `FileLock` trước khi cấp sequence number hoặc append record.
3. Ghi record hoàn chỉnh theo format đã định.
4. Chờ thao tác ghi đồng bộ theo `DSYNC`/`SYNC` hoàn tất.
5. Cập nhật trạng thái commit cần thiết rồi nhả lock.

Tất cả tiến trình phải tuân thủ cùng giao thức. `FileLock` có thể mang tính advisory và hành vi trên filesystem mạng phụ thuộc provider. Không xóa rồi tạo lại lock file trong lúc tiến trình khác có thể đang giữ khóa. Khóa cũng không thay thế checksum hoặc recovery.

Với một tiến trình ghi duy nhất, có thể giữ channel mở lâu để tránh chi phí mở/đóng liên tục. Nếu nhiều thread trong cùng JVM cùng append, cần đồng bộ việc tạo record và ghi để bảo đảm thứ tự sequence và ranh giới record.

## 11. Hạn chế về provider, hệ điều hành và thiết bị

Java đưa ra các tùy chọn chuẩn, nhưng filesystem provider và hệ điều hành quyết định cách ánh xạ chúng xuống cơ chế I/O nền tảng. Cần lưu ý:

- Filesystem mạng có thể có cache, xác nhận ghi và ngữ nghĩa durability khác filesystem cục bộ.
- Provider tùy biến có thể không hỗ trợ đầy đủ mọi tùy chọn mở.
- Thiết bị có write cache hoặc bộ điều khiển có thể ảnh hưởng đến ý nghĩa thực tế của việc đồng bộ.
- Container volume có thể nằm trên filesystem của host hoặc một lớp storage khác.
- Lệnh ghi đồng bộ có thể làm tăng latency không đều, đặc biệt khi thiết bị đang tải cao.
- Việc đồng bộ nội dung tệp không tự bảo đảm directory entry sau create/rename.

Không suy ra rằng kết quả trên máy phát triển chứng minh độ bền vững trên production. Hãy ghi nhận Java runtime, OS, filesystem type, loại volume và thiết bị trong báo cáo kiểm thử.

## 12. Xử lý lỗi khi dùng SYNC/DSYNC

Ghi đồng bộ vẫn có thể thất bại. Các ngoại lệ có thể xuất hiện khi mở channel, ghi, force hoặc đóng:

- `AccessDeniedException`: thiếu quyền hoặc provider từ chối truy cập.
- `NoSuchFileException`: đường dẫn hoặc thành phần cần thiết không tồn tại.
- `FileSystemException`: lỗi filesystem cụ thể, ví dụ thiết bị hoặc trạng thái file.
- `IOException`: lỗi I/O tổng quát khi ghi/đồng bộ/đóng.
- `UnsupportedOperationException`: provider không hỗ trợ một thao tác hoặc tùy chọn trong ngữ cảnh đó.

Không bắt lỗi đồng bộ rồi tiếp tục báo giao dịch thành công. Nếu một lần ghi DSYNC/SYNC ném lỗi, ứng dụng không thể coi dữ liệu đã được commit theo yêu cầu. Cần giữ nguyên lỗi chính; nếu cleanup hoặc close cũng lỗi, thêm lỗi phụ vào suppressed list.

Ví dụ:

```java
try (FileChannel channel = FileChannel.open(
        path,
        StandardOpenOption.CREATE,
        StandardOpenOption.WRITE,
        StandardOpenOption.DSYNC)) {
    writeRecord(channel, encodedRecord);
} catch (IOException failure) {
    logger.error("Không thể ghi journal bền vững: {}", path, failure);
    throw failure;
}
```

`writeRecord` và `logger` do ứng dụng định nghĩa. Khi ghi log lỗi, không đưa nội dung nhạy cảm hoặc khóa vào message. Kiểm tra suppressed exceptions nếu close cũng thất bại.

## 13. Kiểm thử và benchmark

Một bài kiểm thử đúng cần xác minh cả hiệu năng lẫn khả năng phục hồi. Nên so sánh ít nhất ba chế độ: ghi thông thường, `DSYNC`, `SYNC`; đồng thời so sánh `force(false)`/`force(true)` theo batch nếu ứng dụng cân nhắc group commit.

### Các chỉ số nên đo

- Throughput: số record hoặc byte ghi mỗi giây.
- Latency: thời gian mỗi lần ghi và p95/p99 khi tải đồng thời.
- Số lần gọi write và số lần đồng bộ.
- CPU, heap, direct/native memory và mức tranh chấp thread.
- Thời gian startup recovery sau khi mô phỏng crash.
- Tỷ lệ record bị cắt hoặc checksum sai trong các thử nghiệm lỗi.

### Các ca kiểm thử

1. Mở channel với `DSYNC`, ghi record và xác minh reader đọc lại được nội dung sau khi channel đóng.
2. Mở channel với `SYNC`, cập nhật nội dung và metadata tệp; ghi nhận latency.
3. Ghi nhiều record nhỏ để so sánh chế độ đồng bộ từng lần với group commit.
4. Dừng tiến trình giữa lúc ghi một record nhiều phần; xác minh recovery không chấp nhận record dở dang.
5. Mô phỏng lỗi thiết bị hoặc filesystem nếu môi trường kiểm thử hỗ trợ; xác minh ứng dụng không báo commit thành công.
6. Tạo tệp mới và rename sau khi force; kiểm thử trạng thái namespace sau khởi động lại trên filesystem mục tiêu.
7. Hai writer cùng append; xác minh lock, sequence number và ranh giới record.
8. Chạy trên filesystem cục bộ và filesystem mạng/volume container nếu sản phẩm hỗ trợ.

Crash tiến trình không tương đương mất điện: hệ điều hành có thể vẫn tiếp tục flush page cache sau khi process chết. Để đánh giá durability khi mất điện, cần môi trường thử nghiệm phù hợp hoặc fault-injection ở tầng lưu trữ; không suy luận từ một lần kill process.

## 14. Những lỗi thường gặp

### Cho rằng DSYNC đồng bộ mọi metadata

DSYNC tập trung vào nội dung tệp. Nếu metadata tệp cũng cần đồng bộ theo từng cập nhật, cân nhắc SYNC.

### Cho rằng SYNC bảo đảm cả thư mục cha

SYNC áp dụng cho nội dung và metadata của tệp. Entry thư mục sau create/rename là một lớp khác và không có API force thư mục di động trong Java NIO.2.

### Coi SYNC/DSYNC là giao dịch nguyên tử

Một record có thể được ghi qua nhiều lần write. Crash giữa chừng vẫn có thể để lại record không đầy đủ. Cần framing, checksum và commit/recovery.

### Dùng synchronous I/O cho mọi tệp

Đồng bộ từng lần ghi có thể làm latency cao và giảm throughput. Chọn theo mức mất dữ liệu chấp nhận được, không áp dụng đồng loạt.

### Nhầm flush với force

Flush chỉ đẩy buffer Java xuống lớp bên dưới. Force yêu cầu đồng bộ tệp; SYNC/DSYNC đặt chế độ đồng bộ cho các lần cập nhật.

### Không kiểm thử filesystem thực tế

Provider, filesystem mạng, container volume và thiết bị có thể có ngữ nghĩa khác nhau. Kiểm thử đúng nền tảng triển khai.

## 15. Quy trình lựa chọn

1. Xác định dữ liệu nào không được mất sau khi ứng dụng báo thành công.
2. Xác định có cần đồng bộ metadata tệp sau từng lần ghi hay chỉ nội dung.
3. Nếu cần nội dung đồng bộ theo từng update, đánh giá `DSYNC`.
4. Nếu cần nội dung và metadata tệp đồng bộ theo từng update, đánh giá `SYNC`.
5. Nếu có thể gom nhiều cập nhật, đánh giá channel thường kết hợp `force` theo batch.
6. Thiết kế record boundary, checksum, sequence và recovery vì synchronous write không tạo transaction.
7. Thiết kế lock/giao thức writer riêng vì SYNC/DSYNC không ngăn writer cạnh tranh.
8. Kiểm tra publication của tên tệp riêng với durability của nội dung.
9. Benchmark và fault-injection trên filesystem mục tiêu trước khi chốt.

## Bài tập thực hành

Tạo một journal nhị phân có record gồm `length`, `sequenceNumber`, `payload` và `checksum`. Viết ba chế độ: channel ghi thông thường rồi `force(false)` sau mỗi batch; channel mở với `DSYNC`; channel mở với `SYNC`. Dùng cùng dữ liệu và đo throughput, latency p95/p99, số record mỗi giây và thời gian phục hồi.

Tiếp theo, cố ý dừng chương trình giữa lúc ghi một record. Khi khởi động lại, parser phải phân biệt EOF sạch ở ranh giới record với header/payload bị cắt, kiểm tra checksum và chỉ phát lại record hợp lệ. Bổ sung khóa liên tiến trình để hai writer không cấp trùng sequence hoặc ghi xen kẽ.

Cuối cùng, tạo một tệp snapshot tạm, force nội dung, validation rồi công bố bằng atomic move. Kiểm thử riêng tình huống tạo tệp, rename và crash ngay sau publication. Viết giải thích vì sao `SYNC`, `DSYNC`, `force(true)` và atomic move bảo vệ các khía cạnh khác nhau của dữ liệu.
