# Sao chép dữ liệu bằng kênh và xử lý giới hạn mỗi lần truyền

## 1. Vì sao cần truyền dữ liệu qua channel?

Khi sao chép một tệp lớn, cách quen thuộc là mở InputStream và OutputStream rồi đọc một mảng byte, sau đó ghi mảng đó sang đích. Cách này dễ hiểu và có thể kiểm soát tốt bộ đệm, nhưng ứng dụng phải tự chuyển dữ liệu qua bộ nhớ người dùng.

Java NIO cung cấp FileChannel và các phương thức truyền dữ liệu trực tiếp giữa các channel:

- transferTo(position, count, target): truyền một vùng dữ liệu từ channel nguồn sang WritableByteChannel đích.
- transferFrom(source, position, count): nhận dữ liệu từ ReadableByteChannel nguồn và ghi vào channel đích tại vị trí xác định.

Các phương thức này có thể tận dụng cơ chế truyền dữ liệu hiệu quả của hệ điều hành, giảm số lần sao chép qua bộ nhớ người dùng. Tuy nhiên, chúng không cam kết mỗi lời gọi sẽ truyền hết số byte được yêu cầu. Một lần gọi có thể truyền ít hơn count, thậm chí trả về 0 trong một số điều kiện.

Với module lưu trữ dữ liệu bền vững bằng tệp, điều này đặc biệt quan trọng khi sao chép snapshot, backup, tệp log hoặc dữ liệu nhị phân lớn. Ứng dụng phải theo dõi vị trí đã truyền, phần còn lại, giới hạn mỗi lần gọi và trường hợp không có tiến triển để tránh mất dữ liệu hoặc lặp vô hạn.

## 2. FileChannel và vị trí đọc/ghi

FileChannel là một channel có thể đọc, ghi, truy cập theo vị trí và đồng bộ nội dung tệp. Khác với stream tuần tự, FileChannel hỗ trợ các thao tác tại một offset cụ thể.

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static int readAt(Path path, long position, ByteBuffer buffer)
        throws IOException {
    try (FileChannel channel = FileChannel.open(
            path, StandardOpenOption.READ)) {
        return channel.read(buffer, position);
    }
}
~~~

Lời gọi read(buffer, position) đọc tại vị trí được chỉ định mà không thay đổi vị trí hiện tại của channel. Tương tự, write(buffer, position) ghi tại vị trí chỉ định và không thay đổi vị trí hiện tại của channel.

Truy cập theo vị trí hữu ích khi cần:

- Sao chép một vùng con của tệp.
- Đọc header hoặc bản ghi tại offset đã biết.
- Ghi dữ liệu vào một vùng đã được cấp phát.
- Chạy nhiều thao tác trên các vùng khác nhau mà không phải liên tục seek vị trí dùng chung.

Vị trí tính bằng byte, bắt đầu từ 0. Trước khi dùng offset lấy từ dữ liệu bên ngoài, phải kiểm tra nó không âm và nằm trong giới hạn hợp lệ của tệp hoặc định dạng bản ghi.

## 3. transferTo: truyền dữ liệu từ channel nguồn

Cú pháp:

~~~java
long transferred = source.transferTo(position, count, target);
~~~

Trong đó:

- source là FileChannel chứa dữ liệu cần gửi.
- position là vị trí byte bắt đầu trong tệp nguồn.
- count là số byte tối đa muốn truyền trong lần gọi.
- target là WritableByteChannel nhận dữ liệu.
- Giá trị trả về là số byte thực tế đã truyền.

Ví dụ đơn giản:

~~~java
try (
        FileChannel source = FileChannel.open(sourcePath, StandardOpenOption.READ);
        FileChannel target = FileChannel.open(
                targetPath,
                StandardOpenOption.CREATE,
                StandardOpenOption.WRITE,
                StandardOpenOption.TRUNCATE_EXISTING)
) {
    long size = source.size();
    long transferred = source.transferTo(0, size, target);
}
~~~

Ví dụ này minh họa một lần gọi. Không nên dùng nó làm quy trình sao chép hoàn chỉnh cho tệp lớn vì transferTo có thể trả về ít byte hơn size. Nếu chỉ gọi một lần rồi kết thúc, phần chưa truyền sẽ bị thiếu.

### Vị trí của hai channel

transferTo đọc vùng dữ liệu bắt đầu tại position của channel nguồn. Vị trí hiện tại của source không bị thay đổi. Khi target là FileChannel, dữ liệu được ghi từ vị trí hiện tại của target và vị trí target tăng theo số byte thực tế đã ghi.

Vì vậy, khi viết vòng lặp, cần quản lý offset rõ ràng. Có thể đặt target.position(offset) trước mỗi lần transferTo để bảo đảm đích ghi đúng vùng tương ứng với nguồn.

## 4. transferFrom: nhận dữ liệu vào channel đích

Cú pháp:

~~~java
long transferred = target.transferFrom(source, position, count);
~~~

Trong đó:

- target là FileChannel đích.
- source là ReadableByteChannel cung cấp dữ liệu.
- position là vị trí bắt đầu ghi trong tệp đích.
- count là số byte tối đa muốn nhận.
- Giá trị trả về là số byte thực tế đã nhận.

Ví dụ:

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.nio.channels.Channels;
import java.nio.channels.ReadableByteChannel;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static long receive(Path targetPath, InputStream input, long expectedBytes)
        throws IOException {
    try (
            ReadableByteChannel source = Channels.newChannel(input);
            FileChannel target = FileChannel.open(
                    targetPath,
                    StandardOpenOption.CREATE,
                    StandardOpenOption.WRITE,
                    StandardOpenOption.TRUNCATE_EXISTING)
    ) {
        return target.transferFrom(source, 0, expectedBytes);
    }
}
~~~

transferFrom phù hợp khi ứng dụng có một nguồn ReadableByteChannel và muốn ghi dữ liệu vào FileChannel. Nó thường hữu ích khi nhận dữ liệu từ socket channel, channel khác hoặc adapter từ InputStream.

Trong ví dụ trên, channel được tạo bởi Channels.newChannel(input) được đóng khi thoát try-with-resources; thao tác đó cũng đóng InputStream bên dưới. Vì vậy, phương thức receive nhận quyền sở hữu input và kết thúc việc sử dụng nó. Nếu caller vẫn cần dùng input sau khi gọi, hãy thiết kế API theo hướng caller giữ quyền sở hữu và quản lý vòng đời stream ở bên ngoài.

Vị trí hiện tại của target không bị thay đổi bởi transferFrom vì offset ghi đã được truyền rõ qua tham số position. Với nguồn không phải FileChannel, việc đọc diễn ra từ vị trí hiện tại của source và vị trí nguồn tiến lên theo lượng dữ liệu đã đọc.

Giống transferTo, transferFrom không cam kết nhận đủ count trong một lần gọi. Cần kiểm tra giá trị trả về và tiếp tục từ offset kế tiếp.

## 5. Giới hạn mỗi lần truyền

Tham số count có kiểu long, nhưng điều đó không có nghĩa mọi provider hoặc hệ điều hành đều truyền được toàn bộ số byte đó trong một lời gọi. Một số triển khai dựa trên lời gọi hệ điều hành có giới hạn thực tế cho mỗi lần truyền; một số channel có thể trả về sớm vì trạng thái hiện tại của nguồn hoặc đích.

Vì vậy, nên chia dữ liệu thành các đoạn có kích thước vừa phải. Ví dụ, có thể bắt đầu với 8 MiB hoặc 16 MiB cho mỗi lần gọi, sau đó đo hiệu năng trên môi trường mục tiêu.

~~~java
private static final long MAX_TRANSFER_PER_CALL = 16L * 1024 * 1024;
~~~

Đây là giới hạn do ứng dụng lựa chọn, không phải hằng số bắt buộc của Java. Không nên coi 2 GiB là giới hạn API phổ quát hoặc giả định rằng một lần gọi với count lớn sẽ luôn truyền đủ dữ liệu.

Kích thước chunk ảnh hưởng đến:

- Số lần gọi transferTo/transferFrom.
- Bộ nhớ cần dùng nếu phải chuyển sang buffer.
- Khả năng phản hồi khi ứng dụng cần kiểm tra trạng thái hoặc hủy tác vụ.
- Hiệu năng trên hệ thống tệp, thiết bị và loại channel khác nhau.

Chunk quá nhỏ làm tăng số lần gọi. Chunk quá lớn không loại bỏ khả năng truyền thiếu và có thể làm ứng dụng khó kiểm soát tiến trình. Hãy chọn kích thước theo đo đạc thay vì giả định.

## 6. Vì sao phải xử lý truyền thiếu?

Giả sử cần sao chép 100 MiB. Một lần transferTo yêu cầu 100 MiB nhưng chỉ trả về 32 MiB. Nếu ứng dụng coi thao tác đã hoàn tất, 68 MiB còn lại không được ghi sang đích.

Giá trị trả về phải được dùng để cập nhật vị trí:

\[
nextPosition = currentPosition + transferred
\]

Số byte còn lại:

\[
remaining = totalSize - nextPosition
\]

Vòng lặp cần tiếp tục cho đến khi toàn bộ vùng dữ liệu được truyền hoặc phát hiện tình trạng không thể tiếp tục.

~~~java
long position = 0;
while (position < size) {
    long transferred = source.transferTo(
            position, size - position, target);

    if (transferred > 0) {
        position += transferred;
    }
}
~~~

Đoạn mã này chỉ minh họa cách cập nhật offset. Nó chưa an toàn vì nếu transferTo liên tục trả về 0, vòng lặp sẽ chạy mãi. Phần tiếp theo xử lý trường hợp đó.

## 7. Xử lý kết quả bằng 0 và tránh vòng lặp vô hạn

Một lần truyền trả về 0 không có nghĩa lúc nào cũng là lỗi. Tùy loại channel và trạng thái nguồn/đích:

- Nguồn đã đến cuối tệp nên không còn byte để truyền.
- Channel nguồn hoặc đích chưa sẵn sàng để truyền dữ liệu.
- Provider chưa thể tiến hành truyền trong lần gọi hiện tại.
- Tệp nguồn bị thay đổi trong lúc sao chép.

Với channel dạng non-blocking, trả về 0 có thể chỉ có nghĩa hiện tại chưa có dữ liệu hoặc đích chưa thể nhận thêm. Ứng dụng cần chờ readiness bằng Selector hoặc cơ chế điều phối phù hợp, không lặp nóng liên tục.

Với sao chép giữa hai FileChannel thông thường, nếu kích thước nguồn đã được ghi nhận và offset vẫn nằm trong vùng dữ liệu, kết quả 0 là tín hiệu cần xử lý. Có thể thử lại có giới hạn hoặc chuyển sang phương án ByteBuffer. Không nên bỏ qua 0 rồi tiếp tục tăng offset, vì như vậy sẽ làm mất một đoạn dữ liệu.

Quy tắc thực tế:

1. Nếu transferred lớn hơn 0, tăng offset đúng bằng số byte thực tế.
2. Nếu transferred bằng 0, không tăng offset.
3. Xác định nguồn đã hết dữ liệu hay channel chưa sẵn sàng.
4. Với file channel blocking, có thể chuyển sang đọc/ghi bằng ByteBuffer tại cùng offset.
5. Nếu vẫn không có tiến triển sau số lần thử hữu hạn, ném IOException để tránh treo vô hạn.

## 8. Sao chép tệp lớn bằng transferTo theo từng chunk

Ví dụ sau minh họa sao chép tệp bằng FileChannel.transferTo, chia mỗi lần gọi thành tối đa 16 MiB và có đường dự phòng bằng ByteBuffer khi transferTo không tiến triển.

Các hằng số và phương thức dưới đây được đặt trong cùng một lớp tiện ích:

~~~java
import java.io.EOFException;
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static final long MAX_TRANSFER_PER_CALL = 16L * 1024 * 1024;
static final int BUFFER_SIZE = 64 * 1024;
static final int MAX_ZERO_PROGRESS = 16;

static void copyFile(Path sourcePath, Path targetPath) throws IOException {
    Path sourceFile = sourcePath.toAbsolutePath().normalize();
    Path targetFile = targetPath.toAbsolutePath().normalize();

    if (sourceFile.equals(targetFile)
            || (Files.exists(targetFile)
                && Files.isSameFile(sourceFile, targetFile))) {
        throw new IOException("Nguồn và đích là cùng một tệp");
    }

    Path parent = targetFile.getParent();
    if (parent == null) {
        throw new IOException("Không xác định được thư mục đích");
    }
    Files.createDirectories(parent);

    try (
            FileChannel source = FileChannel.open(
                    sourceFile, StandardOpenOption.READ);
            FileChannel target = FileChannel.open(
                    targetFile,
                    StandardOpenOption.CREATE,
                    StandardOpenOption.WRITE,
                    StandardOpenOption.TRUNCATE_EXISTING)
    ) {
        long size = source.size();
        long position = 0;

        while (position < size) {
            long chunk = Math.min(size - position, MAX_TRANSFER_PER_CALL);

            // transferTo ghi từ vị trí hiện tại của target.
            target.position(position);
            long transferred = source.transferTo(position, chunk, target);

            if (transferred > 0) {
                position += transferred;
                continue;
            }

            // Không bỏ qua đoạn chưa truyền: chuyển sang I/O bằng buffer.
            copyChunkWithBuffer(source, target, position, chunk);
            position += chunk;
        }

        target.truncate(size);
        target.force(true);
    }
}

private static void copyChunkWithBuffer(
        FileChannel source,
        FileChannel target,
        long position,
        long length) throws IOException {

    ByteBuffer buffer = ByteBuffer.allocateDirect(BUFFER_SIZE);
    long copied = 0;
    int zeroReads = 0;

    while (copied < length) {
        buffer.clear();
        int requested = (int) Math.min(
                (long) buffer.capacity(), length - copied);
        buffer.limit(requested);

        int read = source.read(buffer, position + copied);
        if (read < 0) {
            throw new EOFException(
                    "Tệp nguồn kết thúc trước kích thước đã ghi nhận");
        }
        if (read == 0) {
            if (++zeroReads > MAX_ZERO_PROGRESS) {
                throw new IOException("Không có tiến triển khi đọc nguồn");
            }
            Thread.yield();
            continue;
        }
        zeroReads = 0;

        buffer.flip();
        long writePosition = position + copied;
        int zeroWrites = 0;

        while (buffer.hasRemaining()) {
            int written = target.write(buffer, writePosition);
            if (written == 0) {
                if (++zeroWrites > MAX_ZERO_PROGRESS) {
                    throw new IOException("Không có tiến triển khi ghi đích");
                }
                Thread.yield();
                continue;
            }

            zeroWrites = 0;
            writePosition += written;
        }

        copied += read;
    }
}
~~~

Trong ví dụ này, copyChunkWithBuffer dùng positional read/write nên không làm thay đổi vị trí hiện tại của hai channel. Mỗi lần đọc có thể lấy ít byte hơn buffer capacity; vòng lặp tiếp tục cho đến khi đủ chunk. Mỗi lần ghi cũng có thể ghi một phần, nên phải lặp đến khi buffer cạn.

### Các giới hạn của ví dụ

- Tệp nguồn được giả định không bị thay đổi trong lúc sao chép. Nếu tiến trình khác ghi hoặc truncate nguồn, bản sao có thể không nhất quán; cần khóa writer hoặc tạo snapshot bất biến.
- Tệp đích bị truncate ngay khi mở. Nếu quá trình copy thất bại, đích có thể chứa dữ liệu dở dang.
- force(true) yêu cầu đồng bộ nội dung và metadata của tệp đích theo khả năng nền tảng, nhưng không đồng bộ metadata thư mục sau một thao tác đổi tên.
- Nếu cần công bố nguyên tử, hãy ghi vào tệp tạm trong cùng thư mục, xác minh nội dung, rồi move bằng ATOMIC_MOVE đã được kiểm thử trên provider.
- Không nên sao chép tệp vào chính nó hoặc vào một hard link trỏ đến cùng đối tượng; ví dụ đã kiểm tra trường hợp đó trước khi mở đích để truncate.

## 9. Vòng lặp transferTo tổng quát

Khi không cần đường dự phòng ByteBuffer, có thể tách vòng lặp truyền thành một helper. Helper cần báo rõ số byte đã truyền và không được tự bỏ qua trường hợp trả về 0.

~~~java
static long transferInChunks(
        FileChannel source,
        FileChannel target,
        long sourcePosition,
        long totalBytes) throws IOException {

    long transferredTotal = 0;

    while (transferredTotal < totalBytes) {
        long remaining = totalBytes - transferredTotal;
        long chunk = Math.min(remaining, MAX_TRANSFER_PER_CALL);

        target.position(sourcePosition + transferredTotal);
        long transferred = source.transferTo(
                sourcePosition + transferredTotal,
                chunk,
                target);

        if (transferred == 0) {
            break; // Caller phải kiểm tra EOF, chờ hoặc dùng fallback.
        }

        transferredTotal += transferred;
    }

    return transferredTotal;
}
~~~

Caller phải so sánh giá trị trả về với totalBytes. Nếu chưa đủ, phải xác định nguyên nhân và tiếp tục hoặc báo lỗi. Không được coi một kết quả nhỏ hơn totalBytes là thành công.

## 10. Vòng lặp transferFrom tổng quát

transferFrom ghi dữ liệu vào FileChannel đích theo offset. Vòng lặp tương tự phải cập nhật offset theo số byte thực tế:

~~~java
static long receiveInChunks(
        FileChannel target,
        ReadableByteChannel source,
        long targetPosition,
        long expectedBytes) throws IOException {

    long receivedTotal = 0;

    while (receivedTotal < expectedBytes) {
        long remaining = expectedBytes - receivedTotal;
        long chunk = Math.min(remaining, MAX_TRANSFER_PER_CALL);

        long received = target.transferFrom(
                source,
                targetPosition + receivedTotal,
                chunk);

        if (received == 0) {
            break; // Caller xác định EOF hoặc chờ nguồn sẵn sàng.
        }

        receivedTotal += received;
    }

    return receivedTotal;
}
~~~

Với nguồn là channel non-blocking, 0 có thể chỉ ra rằng hiện chưa có dữ liệu; caller nên chờ sự kiện đọc được thay vì lặp nóng. Với nguồn file, 0 có thể cho biết đã hết dữ liệu tại thời điểm đọc. Nếu biết trước kích thước cần nhận, caller phải kiểm tra tổng byte đã nhận và báo lỗi nếu nguồn kết thúc sớm.

Không nên dùng vòng lặp vô hạn chỉ dựa trên điều kiện receivedTotal < expectedBytes mà không xử lý trạng thái 0. Điều đó có thể làm một luồng CPU chạy liên tục nhưng không truyền thêm dữ liệu.

## 11. Khi nào nên dùng transferTo/transferFrom và khi nào dùng ByteBuffer?

| Tình huống | Lựa chọn phù hợp |
| --- | --- |
| Sao chép vùng dữ liệu từ FileChannel sang FileChannel | Ưu tiên thử transferTo hoặc transferFrom, có vòng lặp và fallback |
| Truyền nội dung tệp ra SocketChannel | transferTo có thể tận dụng đường truyền hiệu quả của hệ điều hành |
| Nhận dữ liệu từ ReadableByteChannel vào tệp | transferFrom, xử lý kết quả truyền thiếu và trạng thái nguồn |
| Cần biến đổi từng byte hoặc giải mã nội dung | Đọc vào ByteBuffer để xử lý trước khi ghi |
| Cần kiểm tra checksum theo từng chunk | Dùng ByteBuffer hoặc luồng xử lý có thể cập nhật checksum |
| Cần định dạng lại record hoặc lọc dữ liệu | Dùng buffer và logic chuyển đổi |
| Channel không hỗ trợ truyền hiệu quả hoặc trả về 0 | Chuyển sang ByteBuffer hoặc chờ readiness theo loại channel |

transferTo/transferFrom phù hợp cho truyền dữ liệu không cần biến đổi. Nếu cần giải mã charset, kiểm tra cấu trúc record, nén, mã hóa hoặc lọc nội dung, ứng dụng cần đọc dữ liệu vào buffer để xử lý.

Không có cam kết rằng transferTo luôn nhanh hơn ByteBuffer. Hiệu năng phụ thuộc provider, hệ điều hành, loại channel, thiết bị, kích thước chunk và workload. Hãy benchmark bằng dữ liệu đại diện.

## 12. Theo dõi tiến độ và hủy tác vụ

Vì transferTo và transferFrom có thể truyền theo từng phần, ứng dụng có thể cập nhật tiến độ sau mỗi lần gọi:

\[
progress = \frac{transferredTotal}{totalBytes}
\]

Cần xử lý trường hợp totalBytes bằng 0 để tránh chia cho 0. Với tệp rỗng, thao tác sao chép hoàn tất ngay sau khi tạo tệp đích rỗng.

Khi chạy tác vụ nền, có thể kiểm tra cờ hủy giữa các chunk. Nếu bị hủy, ứng dụng cần xác định chính sách đối với tệp đích dở dang: xóa tệp tạm, giữ để tiếp tục sau hoặc đánh dấu trạng thái chưa commit. Không nên để một tệp đích dở dang bị hiểu nhầm là bản sao hoàn chỉnh.

Việc hủy giữa một lời gọi transfer đang chạy có thể không diễn ra ngay lập tức với mọi loại channel. Với channel có thể bị đóng để ngắt I/O, cần thiết kế rõ quyền sở hữu và cách đóng để không ảnh hưởng đến tác vụ khác.

## 13. Kiểm tra kết quả sau khi truyền

Sau khi truyền xong, cần xác minh dữ liệu theo mức bảo đảm mà ứng dụng yêu cầu:

- So sánh số byte đã truyền với kích thước dự kiến.
- Kiểm tra kích thước tệp đích.
- Tính và so sánh checksum nếu cần kiểm soát toàn vẹn.
- Đọc lại header, version và cấu trúc record.
- Gọi force(true) trước khi công bố nếu cần đồng bộ nội dung tệp.
- Nếu dùng tệp tạm, chỉ đổi tên/công bố sau khi xác minh thành công.

Kích thước bằng nhau không chứng minh nội dung giống nhau. Checksum giúp phát hiện thay đổi dữ liệu, nhưng không thay thế xác thực nguồn nếu cần chống giả mạo.

Nếu nguồn thay đổi trong lúc truyền, kích thước ban đầu và nội dung được đọc có thể không còn khớp. Muốn có snapshot nhất quán, hãy khóa tiến trình ghi, dùng bản snapshot bất biến hoặc cơ chế snapshot của hệ thống tệp.

## 14. Các lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Gọi transferTo một lần cho cả tệp | Chỉ một phần tệp được sao chép | Lặp đến khi đủ byte |
| Giả định count là số byte chắc chắn truyền | Mất phần dữ liệu chưa được provider truyền | Dùng giá trị trả về để cập nhật offset |
| Tăng offset khi kết quả bằng 0 | Bỏ qua một vùng dữ liệu | Chỉ tăng offset khi transferred > 0 |
| Lặp mãi khi kết quả bằng 0 | Vòng lặp vô hạn hoặc CPU bận | Xử lý EOF, readiness, fallback và giới hạn thử |
| Không giới hạn kích thước mỗi lần gọi | Khó kiểm soát hiệu năng và khác biệt provider | Chia chunk có kích thước phù hợp |
| Bỏ qua partial write của ByteBuffer | Tệp đích thiếu byte | Lặp đến khi buffer không còn dữ liệu |
| Dùng chung channel và thay đổi position không phối hợp | Các thao tác ghi có thể đè hoặc lệch vùng | Dùng positional I/O hoặc khóa phù hợp |
| Sao chép nguồn đang bị ghi | Snapshot có thể chứa dữ liệu không nhất quán | Khóa writer hoặc tạo snapshot bất biến |
| Ghi thẳng lên tệp đích đang được sử dụng | Người đọc có thể thấy tệp dở dang | Ghi tệp tạm rồi công bố nguyên tử |
| Không kiểm tra cùng tệp nguồn/đích | Mở đích có thể truncate luôn nguồn | So sánh đường dẫn và Files.isSameFile trước khi mở |

## 15. Kiểm thử truyền dữ liệu theo chunk

Một bài kiểm thử tốt cần bao phủ cả dữ liệu nhỏ, dữ liệu lớn và trường hợp provider truyền thiếu:

| Tình huống | Điều cần xác minh |
| --- | --- |
| Tệp rỗng | Tệp đích được tạo rỗng, không chia cho 0 |
| Tệp nhỏ hơn một chunk | Truyền đủ và nội dung đích khớp nguồn |
| Tệp đúng bằng một chunk | Offset và số byte hoàn tất chính xác |
| Tệp lớn hơn nhiều chunk | Vòng lặp tiếp tục đến cuối |
| transferTo trả về ít hơn count | Lần tiếp theo bắt đầu đúng offset |
| transferTo trả về 0 | Fallback hoặc xử lý EOF/readiness, không lặp vô hạn |
| ByteBuffer read/write partial | Mọi byte được ghi hết |
| Nguồn kết thúc sớm | Báo lỗi thay vì công bố bản sao thiếu |
| Nguồn thay đổi trong lúc copy | Cơ chế khóa/snapshot ngăn dữ liệu không nhất quán |
| Thiếu dung lượng hoặc mất quyền | Lỗi được truyền ra và tệp dở dang được xử lý |
| Đích đã tồn tại | Chính sách truncate/replace được áp dụng rõ |
| Hủy giữa chừng | Tệp chưa hoàn chỉnh không bị nhận là bản đã commit |

Nên kiểm thử trên nhiều kích thước chunk và trên hệ thống tệp mục tiêu. Một unit test có thể dùng channel giả để mô phỏng partial transfer hoặc trả về 0; bài kiểm thử tích hợp xác minh hành vi thực tế của FileChannel và thiết bị lưu trữ.

## 16. Quy trình sao chép dữ liệu bằng channel

Một quy trình tổng quát có thể triển khai như sau:

1. Xác định nguồn, đích và vùng dữ liệu được phép.
2. Kiểm tra nguồn/đích không trỏ đến cùng một tệp.
3. Lấy khóa hoặc tạo snapshot bất biến nếu nguồn có thể bị cập nhật.
4. Mở FileChannel nguồn và channel đích bằng try-with-resources.
5. Ghi nhận kích thước nguồn và chọn chunk size.
6. Gọi transferTo hoặc transferFrom theo từng chunk.
7. Cập nhật offset theo số byte thực tế.
8. Khi trả về 0, xác định EOF/readiness hoặc chuyển sang ByteBuffer fallback.
9. Kiểm tra tổng byte, kích thước và checksum.
10. Gọi force(true) nếu yêu cầu độ bền.
11. Nếu cần atomic publish, chuyển tệp tạm thành tệp đích bằng ATOMIC_MOVE đã kiểm thử.
12. Đóng channel, giải phóng khóa và ghi nhận kết quả.

Try-with-resources bảo đảm channel được đóng khi thoát khỏi phạm vi sử dụng, kể cả khi một chunk gặp lỗi. Nó không tự bảo đảm bản sao đầy đủ, nhất quán hoặc nguyên tử; các điều kiện đó đến từ vòng lặp truyền, cơ chế khóa, xác minh dữ liệu và giao thức công bố.

## 17. Checklist trước khi đưa vào ứng dụng

| Câu hỏi | Kết quả cần có |
| --- | --- |
| Đã chọn transferTo hay transferFrom đúng chiều chưa? | Nguồn/đích và channel type rõ ràng |
| Đã xác định offset bắt đầu chưa? | Vị trí byte hợp lệ và không âm |
| Đã giới hạn count mỗi lần gọi chưa? | Chunk size có thể cấu hình/đo kiểm |
| Có xử lý partial transfer không? | Offset tăng đúng số byte thực tế |
| Có xử lý kết quả 0 không? | Không tăng offset và không lặp vô hạn |
| Có fallback ByteBuffer không? | Có cho trường hợp file channel không tiến triển |
| Đã xử lý partial read/write chưa? | Lặp đến khi đủ byte |
| Nguồn có thể thay đổi không? | Có khóa hoặc snapshot nhất quán |
| Đích có thể là nguồn không? | Đã kiểm tra cùng tệp trước khi truncate |
| Có xác minh kết quả không? | Kích thước, checksum hoặc cấu trúc được kiểm tra |
| Có cần công bố nguyên tử không? | Dùng tệp tạm và atomic move phù hợp |
| Tài nguyên được giải phóng không? | Channel nằm trong try-with-resources |

Sao chép dữ liệu bằng channel giúp ứng dụng tận dụng các đường truyền I/O hiệu quả và hỗ trợ xử lý tệp lớn theo từng vùng. Khi luôn kiểm tra số byte thực tế, chia chunk hợp lý, xử lý kết quả 0, hỗ trợ partial read/write và xác minh bản sao trước khi công bố, ứng dụng Java có thể tránh bỏ sót dữ liệu và kiểm soát tốt hơn các giới hạn của từng provider.
