# Phối hợp ghi thay thế với người đọc đang mở tệp

Trong ứng dụng lưu trữ bằng tệp, một tiến trình có thể cần thay nội dung của một tệp trong khi tiến trình khác đang đọc nó. Ví dụ, ứng dụng cập nhật tệp cấu hình, thay snapshot dữ liệu, làm mới chỉ mục hoặc công bố một bản ghi trạng thái mới. Nếu writer ghi đè trực tiếp lên tệp đang được reader sử dụng, reader có thể thấy dữ liệu chỉ mới được ghi một phần. Trên một số hệ điều hành, thao tác thay thế còn có thể thất bại vì reader đang giữ handle mở.

Muốn thay thế an toàn, cần hiểu mối quan hệ giữa tên đường dẫn, handle đang mở và đối tượng tệp thực tế. Sau đó chọn một giao thức phối hợp phù hợp: reader và writer cùng dùng khóa, writer thay thế nguyên tử bằng tệp tạm, hoặc dữ liệu được lưu thành các phiên bản bất biến rồi công bố qua một con trỏ nhỏ.

## 1. Tên đường dẫn và handle đang mở là hai thứ khác nhau

Một đường dẫn như **data/current.bin** là tên để filesystem tìm một đối tượng. Khi ứng dụng mở tệp, hệ điều hành trả về một handle hoặc file descriptor gắn với đối tượng đã mở. Handle đó là tài nguyên mà stream hoặc FileChannel sử dụng để đọc và ghi.

Tên đường dẫn có thể được thay đổi để trỏ đến một đối tượng khác trong khi một reader vẫn đang giữ handle cũ. Hành vi cụ thể phụ thuộc hệ điều hành và filesystem:

- Trên nhiều filesystem kiểu POSIX, nếu một tệp đang mở bị đổi tên hoặc bị thay thế bằng rename, handle đã mở thường tiếp tục tham chiếu nội dung cũ. Reader đã mở có thể đọc tiếp đối tượng cũ; một lần mở mới qua đường dẫn sẽ nhận đối tượng mới.
- Trên Windows, việc đổi tên hoặc thay thế một tệp đang mở phụ thuộc vào chế độ chia sẻ mà handle được mở cùng provider filesystem sử dụng. Thao tác có thể thành công, hoặc thất bại vì handle đang mở không cho phép xóa/đổi tên đối tượng.
- Java NIO không cung cấp một cam kết thống nhất rằng mọi provider đều thay thế được tệp đích đang mở. Cần kiểm thử trên hệ điều hành, filesystem và JDK triển khai thực tế.

Ví dụ một reader giữ handle mở:

~~~java
import java.io.BufferedReader;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

Path file = Path.of("data", "settings.txt");

try (BufferedReader reader =
         Files.newBufferedReader(file, StandardCharsets.UTF_8)) {
    String firstLine = reader.readLine();

    // Trong lúc reader còn mở, một tiến trình khác muốn thay file.
    // Hành vi rename/replace phụ thuộc hệ điều hành và provider.

    String secondLine = reader.readLine();
}
~~~

Reader đọc thông qua handle đã mở. Nếu đường dẫn được thay thế trong lúc đó, không nên giả định reader sẽ tự chuyển sang nội dung mới. Reader cần một snapshot nhất quán: đọc hết phiên bản mà nó đã mở, rồi lần đọc tiếp theo mới mở phiên bản mới.

### Tránh ghi đè trực tiếp lên tệp đang được đọc

Cách sau có thể làm reader quan sát nội dung đang thay đổi:

~~~java
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

Path file = Path.of("data", "settings.txt");
String newContent = "theme=dark";

Files.writeString(
    file,
    newContent,
    StandardCharsets.UTF_8,
    StandardOpenOption.TRUNCATE_EXISTING,
    StandardOpenOption.WRITE
);
~~~

**TRUNCATE_EXISTING** cắt nội dung cũ trước khi ghi nội dung mới. Nếu reader đang đọc cùng đối tượng tệp, nó có thể gặp EOF sớm, thấy nội dung mới chỉ một phần hoặc đọc một tổ hợp byte không tương ứng với phiên bản hoàn chỉnh nào.

Thay thế an toàn cần tạo nội dung mới ở một đối tượng riêng, hoàn tất và xác thực nó, rồi mới công bố tên hoặc con trỏ trỏ đến đối tượng đó.

## 2. Ba bảo đảm cần phân biệt

Một giao thức thay thế thường cần ba loại bảo đảm khác nhau:

| Bảo đảm | Câu hỏi cần trả lời | Cơ chế thường dùng |
|---|---|---|
| Tính nguyên tử (atomic visibility) | Reader thấy toàn bộ phiên bản cũ hay toàn bộ phiên bản mới? | Tệp tạm và atomic move; con trỏ phiên bản |
| Phối hợp (coordination) | Writer có thay thế trong lúc reader đang dùng tệp không? | Khóa dùng chung, lease hoặc quy tắc handle |
| Độ bền (durability) | Sau khi báo thành công, dữ liệu có còn sau crash hoặc mất điện không? | Flush, FileChannel.force, đồng bộ directory entry theo nền tảng |

Ba bảo đảm này không thay thế cho nhau. Atomic move có thể giúp tên đường dẫn chuyển từ phiên bản cũ sang phiên bản mới tại một thời điểm, nhưng không nhất thiết chờ reader cũ đóng handle. FileLock có thể phối hợp các tiến trình tuân thủ giao thức, nhưng không tự làm dữ liệu được đồng bộ xuống thiết bị. force có thể yêu cầu đồng bộ nội dung tệp, nhưng không ngăn reader nhìn thấy tệp bị ghi đè tại chỗ.

Vì vậy, hãy mô tả chính xác yêu cầu của ứng dụng trước khi chọn API.

## 3. Chiến lược A: tệp tạm cùng thư mục rồi atomic move

Một mẫu phổ biến là:

1. Tạo tệp tạm duy nhất trong cùng thư mục với tệp đích.
2. Ghi toàn bộ nội dung mới vào tệp tạm.
3. Flush stream và gọi force nếu yêu cầu độ bền cần thiết.
4. Đóng tệp tạm để giải phóng handle writer.
5. Xác thực nội dung vừa ghi.
6. Thay thế đường dẫn đích bằng tệp tạm qua atomic move nếu provider hỗ trợ.
7. Giữ lại hoặc dọn phiên bản cũ theo chính sách reader.

Tệp tạm nên nằm cùng thư mục với đích vì điều đó thường giúp source và target ở cùng filesystem. Một thao tác rename trong cùng filesystem có nhiều khả năng được hỗ trợ nguyên tử hơn thao tác di chuyển qua volume khác.

~~~mermaid
flowchart TD
    A["Tạo tệp tạm cạnh tệp đích"] --> B["Ghi toàn bộ nội dung"]
    B --> C["Flush và force theo yêu cầu"]
    C --> D["Đóng handle writer"]
    D --> E["Xác thực tệp tạm"]
    E --> F["Atomic move thay đường dẫn đích"]
    F --> G["Reader mới mở phiên bản mới"]
    F --> H["Reader cũ tiếp tục theo handle cũ nếu OS cho phép"]
~~~

Ví dụ ghi tệp tạm và yêu cầu đồng bộ nội dung:

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.UUID;

static Path writeTemporaryFile(Path target, String content)
        throws IOException {

    Path parent = target.toAbsolutePath().normalize().getParent();
    if (parent == null || target.getFileName() == null) {
        throw new IOException("Không xác định được thư mục đích");
    }

    Files.createDirectories(parent);

    Path temporary = parent.resolve(
        target.getFileName() + "." + UUID.randomUUID() + ".tmp"
    );

    byte[] bytes = content.getBytes(StandardCharsets.UTF_8);

    try (FileChannel channel = FileChannel.open(
            temporary,
            StandardOpenOption.CREATE_NEW,
            StandardOpenOption.WRITE)) {

        ByteBuffer buffer = ByteBuffer.wrap(bytes);
        while (buffer.hasRemaining()) {
            channel.write(buffer);
        }

        channel.force(true);
    } catch (IOException e) {
        try {
            Files.deleteIfExists(temporary);
        } catch (IOException cleanupError) {
            e.addSuppressed(cleanupError);
        }
        throw e;
    }

    return temporary;
}
~~~

Hàm trả về tệp tạm đã được ghi và đóng. Caller cần xác thực nội dung rồi mới công bố. Nếu xác thực hoặc publish thất bại, tệp tạm cần được giữ để retry có kiểm soát hoặc xóa sau khi chắc chắn không còn được sử dụng.

### Thay thế bằng ATOMIC_MOVE

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;

static void replaceAtomically(Path temporary, Path target)
        throws IOException {

    Files.move(
        temporary,
        target,
        StandardCopyOption.ATOMIC_MOVE,
        StandardCopyOption.REPLACE_EXISTING
    );
}
~~~

**ATOMIC_MOVE** yêu cầu provider thực hiện move như một thao tác nguyên tử. Nếu không hỗ trợ, có thể phát sinh **AtomicMoveNotSupportedException**. Không được âm thầm chuyển sang copy rồi delete mà vẫn xem đó là thay thế nguyên tử.

Có một điểm cần kiểm tra riêng: khi dùng ATOMIC_MOVE và target đã tồn tại, việc provider thay thế target hay từ chối thao tác có thể phụ thuộc implementation. REPLACE_EXISTING không làm cho mọi filesystem có cùng hành vi khi kết hợp với ATOMIC_MOVE. Hãy kiểm thử trường hợp target đã tồn tại trên môi trường triển khai.

Nếu atomic replacement thất bại vì target đang mở hoặc provider không cho phép thay thế, giữ nguyên tệp đích cũ. Không xóa target trước rồi mới move tệp tạm, vì giữa hai thao tác reader có thể thấy đường dẫn không tồn tại. Cũng không ghi đè trực tiếp vào target như một fallback.

## 4. Reader đang mở tệp sẽ thấy phiên bản nào?

Câu trả lời phụ thuộc thời điểm reader mở tệp và cách filesystem xử lý rename:

| Thời điểm | Điều reader có thể thấy |
|---|---|
| Reader mở tệp trước khi writer tạo tệp tạm | Reader đang giữ handle của phiên bản cũ |
| Writer ghi tệp tạm | Reader cũ tiếp tục đọc tệp cũ; reader mới qua đường dẫn đích cũng vẫn mở phiên bản cũ |
| Writer thay thế đường dẫn thành công | Lần mở mới qua đường dẫn đích sẽ chọn phiên bản mới |
| Reader cũ tiếp tục đọc sau khi thay thế | Trên POSIX thường tiếp tục đọc đối tượng cũ; trên nền tảng khác phụ thuộc semantics và share mode |
| Reader mở sau khi commit | Reader nhận phiên bản mới nếu commit đã hoàn tất |

Điều quan trọng là reader không nên mở lại đường dẫn giữa chừng để đọc các phần khác nhau của cùng một snapshot. Ví dụ, đọc header từ phiên bản cũ rồi mở lại đường dẫn để đọc payload có thể ghép hai phiên bản không tương thích.

Hãy mở tệp một lần, đọc toàn bộ snapshot qua cùng stream/channel rồi đóng:

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static byte[] readSnapshot(Path file) throws IOException {
    try (FileChannel channel = FileChannel.open(
            file,
            StandardOpenOption.READ)) {

        long size = channel.size();
        if (size > Integer.MAX_VALUE) {
            throw new IOException("Tệp quá lớn cho mảng byte");
        }

        ByteBuffer buffer = ByteBuffer.allocate((int) size);
        long totalRead = 0;
        while (buffer.hasRemaining()) {
            int count = channel.read(buffer);
            if (count == -1) {
                break;
            }
            if (count == 0) {
                continue;
            }
            totalRead += count;
        }

        if (totalRead != size) {
            throw new IOException("Tệp đã thay đổi hoặc bị cắt cụt trong lúc đọc");
        }

        buffer.flip();
        byte[] result = new byte[buffer.remaining()];
        buffer.get(result);
        return result;
    }
}
~~~

Ví dụ này phù hợp với tệp có kích thước vừa phải và giả định nội dung không bị sửa tại chỗ trong lúc đọc. Với tệp lớn, đọc theo khối hoặc stream trực tiếp; vẫn giữ cùng một handle đến khi hoàn tất. Nếu cần kiểm tra kích thước chính xác, xác minh số byte thực đọc và checksum thay vì chỉ dựa vào size trước khi đọc.

Đóng reader sớm sau khi hoàn tất giúp giảm thời gian giữ handle, đặc biệt trên Windows và các provider có hạn chế xóa/đổi tên tệp đang mở. Luôn dùng **try-with-resources** để đóng stream hoặc channel kể cả khi phát sinh exception.

## 5. Chiến lược B: reader và writer cùng tuân thủ một lock

Nếu nghiệp vụ yêu cầu writer chỉ thay thế sau khi mọi reader hiện tại đã đóng tệp, cần một giao thức phối hợp. Cách dễ hiểu nhất là dùng một lock độc quyền chung:

- Reader lấy lock trước khi mở tệp.
- Reader đọc và đóng tệp trong khi vẫn giữ lock.
- Writer tạo và xác thực tệp tạm bên ngoài lock.
- Writer lấy cùng lock, thay thế tệp đích, rồi nhả lock.
- Mọi tiến trình tham gia đều phải dùng đúng lock file và cùng quy tắc.

Với giao thức này, writer không thể thay thế trong lúc reader hợp tác đang đọc. Nhược điểm là reader và writer bị tuần tự hóa; các reader cũng không thể đọc đồng thời nếu tất cả đều lấy khóa độc quyền.

### Dùng một lock file ổn định

Không khóa trực tiếp tệp dữ liệu sẽ bị thay thế. Hãy dùng một lock file riêng, ví dụ **locks/store.lock**. Lock file cần giữ nguyên danh tính filesystem trong suốt vòng đời ứng dụng:

- Không xóa lock file sau mỗi lần dùng.
- Không thay thế hoặc đổi tên lock file.
- Mọi tiến trình dùng cùng một đường dẫn lock file.
- Chỉ thay thế tệp dữ liệu sau khi đã lấy lock.

Nếu thay chính lock file trong lúc một tiến trình đang giữ khóa, tiến trình khác có thể mở một đối tượng tệp khác cùng tên và khóa đối tượng khác. Khi đó các tiến trình tưởng đang phối hợp nhưng thực tế không dùng chung một khóa.

### Ví dụ khóa độc quyền trong một JVM và giữa các tiến trình

FileLock phối hợp giữa các tiến trình khi provider và filesystem hỗ trợ. Trong cùng JVM, các khóa chồng lấn trên cùng vùng có thể ném **OverlappingFileLockException** thay vì chờ. Một khóa Java cục bộ giúp tuần tự hóa các thread trước khi yêu cầu FileLock:

~~~java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.concurrent.locks.ReentrantLock;

@FunctionalInterface
interface IOAction {
    void run() throws IOException;
}

final class StoreLock {
    private static final ReentrantLock JVM_LOCK = new ReentrantLock();

    static void withExclusiveLock(Path lockPath, IOAction action)
            throws IOException {

        JVM_LOCK.lock();
        try {
            Path parent = lockPath.toAbsolutePath().normalize().getParent();
            if (parent != null) {
                Files.createDirectories(parent);
            }

            try (FileChannel channel = FileChannel.open(
                    lockPath,
                    StandardOpenOption.CREATE,
                    StandardOpenOption.WRITE);
                 FileLock lock = channel.lock()) {

                if (!lock.isValid()) {
                    throw new IOException("Lock không còn hợp lệ");
                }

                action.run();
            }
        } finally {
            JVM_LOCK.unlock();
        }
    }
}
~~~

Ví dụ trên dùng một khóa JVM cho một kho dữ liệu đơn giản nên mọi thao tác được tuần tự hóa trong tiến trình đó. Với nhiều kho độc lập, nên quản lý một khóa cục bộ riêng cho mỗi lock path đã chuẩn hóa. Mọi reader và writer trong cùng ứng dụng phải đi qua cùng cơ chế.

Reader giữ lock trong suốt thời gian mở và đọc tệp:

~~~java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

static String readUnderLock(Path lockFile, Path dataFile)
        throws IOException {

    final String[] content = new String[1];

    StoreLock.withExclusiveLock(lockFile, () -> {
        content[0] = Files.readString(dataFile, StandardCharsets.UTF_8);
    });

    return content[0];
}
~~~

Writer chuẩn bị tệp tạm trước, rồi chỉ giữ lock trong bước thay thế:

~~~java
import java.io.IOException;
import java.nio.file.Path;

static void publishUnderLock(
        Path lockFile,
        Path temporary,
        Path target) throws IOException {

    StoreLock.withExclusiveLock(lockFile, () -> {
        replaceAtomically(temporary, target);
    });
}
~~~

Reader đã lấy lock trước sẽ hoàn tất việc đọc và đóng tệp trước khi writer có thể lấy lock. Nếu writer lấy lock trước, reader sẽ chờ cho đến khi thay thế hoàn tất rồi mới mở tệp. Điều này chỉ đúng khi mọi tiến trình truy cập đều tuân thủ giao thức.

### Giới hạn của FileLock

FileLock không phải cơ chế cưỡng chế mọi chương trình trên máy phải đóng tệp:

- Khóa thường có tính advisory; một tiến trình không tham gia giao thức vẫn có thể đọc hoặc ghi.
- Hỗ trợ khóa và hành vi trên filesystem mạng phụ thuộc provider, hệ điều hành và máy chủ.
- Khóa shared có thể không được hỗ trợ hoặc có thể được chuyển thành khóa độc quyền.
- Trong cùng JVM, các vùng khóa chồng lấn có thể gây OverlappingFileLockException.
- Khóa trên một tệp dữ liệu rồi thay thế chính tệp đó là thiết kế dễ sai; hãy khóa một lock file ổn định riêng.

Ví dụ trên chủ động dùng khóa độc quyền cho cả reader và writer để dễ kiểm chứng. Nếu cần nhiều reader đồng thời, có thể xây dựng giao thức read/write lock ở cấp ứng dụng và dùng shared FileLock liên tiến trình khi provider hỗ trợ. Phải xử lý riêng việc chia sẻ khóa trong cùng JVM; không đơn giản để mỗi reader tự gọi lock trên cùng vùng rồi kỳ vọng mọi lần gọi đều chờ nhau.

## 6. Xử lý reader giữ handle trên Windows

Trên Windows, một thao tác thay thế có thể bị từ chối nếu tệp đang mở bằng handle không cho phép xóa hoặc đổi tên. Java NIO không cung cấp tùy chọn share mode độc lập, portable cho mọi provider, vì vậy ứng dụng cần thiết kế để handle được đóng sớm và có cách xử lý lỗi thay thế.

Các nguyên tắc thực tế:

- Dùng try-with-resources và không giữ reader lâu hơn thời gian cần thiết.
- Không mở tệp chỉ để kiểm tra metadata rồi giữ handle trong cache.
- Không giữ stream hoặc channel trong field toàn cục nếu nội dung có thể được thay thế.
- Tránh memory mapping cho tệp thường xuyên được thay thế nếu không quản lý được vòng đời mapping.
- Dùng lock file nếu reader và writer có thể cùng tuân thủ giao thức.
- Nếu provider báo lỗi tạm thời do sharing violation, có thể retry có giới hạn sau khi reader đóng handle.
- Phân biệt lỗi chia sẻ tạm thời với lỗi quyền truy cập thật sự; không retry vô hạn mọi **AccessDeniedException**.

### Memory-mapped file cần chú ý riêng

**FileChannel.map()** tạo vùng nhớ ánh xạ với tệp. Vòng đời mapping không giống vòng đời một stream thông thường; Java không có API portable để chủ động unmap ngay lập tức một MappedByteBuffer. Trên một số môi trường, mapping còn tồn tại có thể khiến thao tác thay thế hoặc xóa tệp bị trì hoãn hoặc thất bại.

Nếu tệp được thay thế thường xuyên:

- Ưu tiên stream hoặc FileChannel đọc thông thường.
- Hoặc ghi mỗi phiên bản thành một tệp bất biến riêng, để mapping cũ không cần bị thay thế tại chỗ.
- Chỉ xóa phiên bản cũ khi chắc chắn không còn mapping hoặc reader sử dụng nó.
- Không dựa vào garbage collection như một thời điểm unmap có thể dự đoán.

### Retry có giới hạn

Nếu lỗi được xác định là xung đột chia sẻ tạm thời trên nền tảng triển khai, ứng dụng có thể chờ ngắn rồi thử lại một số lần. Retry phải có giới hạn và có log:

~~~java
import java.io.IOException;
import java.nio.file.AccessDeniedException;
import java.nio.file.Path;
import java.util.concurrent.TimeUnit;

static void replaceWithBoundedRetry(
        Path temporary,
        Path target,
        int maxAttempts) throws IOException {

    if (maxAttempts < 1) {
        throw new IllegalArgumentException("maxAttempts phải lớn hơn 0");
    }

    for (int attempt = 1; attempt <= maxAttempts; attempt++) {
        try {
            replaceAtomically(temporary, target);
            return;
        } catch (AccessDeniedException e) {
            if (attempt == maxAttempts) {
                throw e;
            }

            try {
                TimeUnit.MILLISECONDS.sleep(50L * attempt);
            } catch (InterruptedException interrupted) {
                Thread.currentThread().interrupt();
                throw new IOException(
                    "Bị ngắt trong lúc chờ thử thay thế lại", interrupted);
            }
        }
    }
}
~~~

Đoạn mã minh họa chính sách retry ngắn; **AccessDeniedException** cũng có thể biểu thị thiếu quyền hoặc chính sách bảo mật, không chỉ sharing violation. Trong sản phẩm, chỉ retry khi đã phân loại được nguyên nhân là tạm thời theo provider hoặc nền tảng. Không xóa tệp đích, không ghi đè tại chỗ và không lặp vô hạn để che giấu lỗi cấu hình.

## 7. Chiến lược C: phiên bản bất biến và con trỏ current

Khi reader có thể giữ tệp mở lâu, hoặc khi hệ thống phải chạy trên nhiều hệ điều hành, cách dễ mở rộng hơn là không thay thế tệp dữ liệu đang được đọc. Mỗi lần cập nhật tạo một tệp phiên bản mới với tên duy nhất; một tệp con trỏ nhỏ cho biết phiên bản nào đang hoạt động.

Cấu trúc ví dụ:

~~~text
store/
├── versions/
│   ├── config-6f20.json
│   └── config-8a31.json
├── control/
│   └── current.txt
└── locks/
    └── publish.lock
~~~

Reader mở tệp phiên bản bất biến. Writer tạo phiên bản mới và chỉ thay tệp current. Tệp dữ liệu mà reader đang giữ không bị ghi đè hoặc đổi tên, nên việc reader tiếp tục đọc không phụ thuộc vào khả năng thay thế một target đang mở.

### Quy trình của writer

1. Tạo tên phiên bản mới duy nhất.
2. Ghi toàn bộ nội dung vào tệp phiên bản bằng CREATE_NEW.
3. Gọi force theo yêu cầu durability rồi đóng channel.
4. Xác thực nội dung và checksum.
5. Lấy publish lock ổn định.
6. Ghi con trỏ mới vào tệp tạm trong thư mục control, force và đóng.
7. Atomic move tệp tạm để thay current.
8. Nhả lock; giữ phiên bản cũ theo retention.

Tệp phiên bản mới không cần đổi tên sau khi tạo. Nếu bước cập nhật con trỏ thất bại, phiên bản mới chỉ là một tệp chưa được công bố; current vẫn trỏ phiên bản cũ. Có thể retry hoặc dọn phiên bản mồ côi sau khi xác minh.

### Quy trình của reader

1. Lấy lock ngắn trong lúc đọc current và xác thực version ID.
2. Mở handle đến tệp version tương ứng trước khi nhả lock.
3. Nhả lock.
4. Đọc toàn bộ dữ liệu qua handle đã mở.
5. Đóng handle khi hoàn tất.

Việc mở handle trong lúc đang giữ lock tránh race giữa bước đọc con trỏ và bước mở tệp phiên bản. Sau khi handle đã mở, writer có thể công bố phiên bản mới mà reader hiện tại vẫn đọc snapshot cũ.

Nếu reader không giữ lock khi mở version, cleanup có thể xóa phiên bản cũ sau khi reader đọc pointer nhưng trước khi nó mở tệp. Khi đó reader đã chọn đúng version nhưng không còn tệp để mở.

### Ví dụ ghi một phiên bản bất biến

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.UUID;

static Path writeVersion(Path versionsDirectory, String content)
        throws IOException {

    Files.createDirectories(versionsDirectory);

    Path version = versionsDirectory.resolve(
        "config-" + UUID.randomUUID() + ".json"
    );

    byte[] bytes = content.getBytes(StandardCharsets.UTF_8);

    try (FileChannel channel = FileChannel.open(
            version,
            StandardOpenOption.CREATE_NEW,
            StandardOpenOption.WRITE)) {

        ByteBuffer buffer = ByteBuffer.wrap(bytes);
        while (buffer.hasRemaining()) {
            channel.write(buffer);
        }

        channel.force(true);
    }

    return version;
}
~~~

Tên phiên bản duy nhất giúp writer không phải mở tệp dữ liệu active bằng chế độ truncate. Sau khi hàm trả về, channel đã đóng và phiên bản sẵn sàng để xác thực hoặc công bố.

### Ví dụ đọc con trỏ và mở version

~~~java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.regex.Pattern;

static FileChannel openVersionFromPointer(
        Path controlDirectory,
        Path versionsDirectory) throws IOException {

    Path pointer = controlDirectory.resolve("current.txt");
    String versionName = Files.readString(
        pointer,
        StandardCharsets.UTF_8
    ).trim();

    if (!Pattern.matches("config-[A-Za-z0-9-]+[.]json", versionName)) {
        throw new IOException("Con trỏ version không hợp lệ");
    }

    Path normalizedRoot = versionsDirectory.toAbsolutePath().normalize();
    Path version = normalizedRoot.resolve(versionName).normalize();

    if (!version.startsWith(normalizedRoot)) {
        throw new IOException("Version nằm ngoài thư mục cho phép");
    }

    Path realRoot = normalizedRoot.toRealPath();
    Path realVersion = version.toRealPath();
    if (!realVersion.startsWith(realRoot)) {
        throw new IOException("Version thực nằm ngoài thư mục cho phép");
    }

    // Caller phải gọi hàm này trong vùng phối hợp với publisher/cleanup.
    // Handle được mở trước khi nhả lock; caller sở hữu và phải đóng channel.
    return FileChannel.open(realVersion, StandardOpenOption.READ);
}
~~~

Ví dụ tập trung vào việc mở handle sau khi đã xác thực tên version. Trong ứng dụng thực tế, đọc pointer và mở channel cần nằm trong cùng vùng khóa như mô tả ở trên. Nếu manifest chứa đường dẫn phức tạp, phải kiểm tra real path và symbolic link tương tự mọi đường dẫn đến từ metadata.

Caller có thể giữ lock trong lúc đọc pointer và mở version bằng cách lưu handle vừa mở rồi trả về sau khi lock được nhả:

~~~java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.file.Path;

static FileChannel openCurrentVersion(
        Path lockFile,
        Path controlDirectory,
        Path versionsDirectory) throws IOException {

    final FileChannel[] opened = new FileChannel[1];

    StoreLock.withExclusiveLock(lockFile, () -> {
        opened[0] = openVersionFromPointer(
            controlDirectory,
            versionsDirectory
        );
    });

    return opened[0];
}
~~~

Caller chịu trách nhiệm đóng FileChannel được trả về. Reader có thể đọc channel sau khi lock đã nhả vì handle đã gắn với version cụ thể; cleanup phải tuân thủ retention hoặc lease trước khi xóa version cũ.

### Cập nhật con trỏ

Con trỏ chỉ chứa một tên phiên bản ngắn. Writer ghi tệp tạm rồi thay current bằng atomic move:

~~~java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;
import java.util.UUID;
import java.util.regex.Pattern;

static void updatePointer(Path controlDirectory, String versionName)
        throws IOException {

    if (!Pattern.matches("config-[A-Za-z0-9-]+[.]json", versionName)) {
        throw new IllegalArgumentException("Tên version không hợp lệ");
    }

    Files.createDirectories(controlDirectory);

    Path pointer = controlDirectory.resolve("current.txt");
    Path temporary = controlDirectory.resolve(
        "current-" + UUID.randomUUID() + ".tmp"
    );

    try {
        Files.writeString(
            temporary,
            versionName,
            StandardCharsets.UTF_8,
            StandardOpenOption.CREATE_NEW,
            StandardOpenOption.WRITE
        );

        try (FileChannel channel = FileChannel.open(
                temporary,
                StandardOpenOption.WRITE)) {
            channel.force(true);
        }

        Files.move(
            temporary,
            pointer,
            StandardCopyOption.ATOMIC_MOVE,
            StandardCopyOption.REPLACE_EXISTING
        );
    } catch (IOException e) {
        try {
            Files.deleteIfExists(temporary);
        } catch (IOException cleanupError) {
            e.addSuppressed(cleanupError);
        }
        throw e;
    }
}
~~~

Gọi hàm này khi đang giữ publish lock. Trên Windows, reader có thể giữ current pointer mở trong thời gian rất ngắn; việc thay thế pointer vẫn có thể cần lock phối hợp hoặc retry có giới hạn theo lỗi sharing đã phân loại. Tệp dữ liệu phiên bản không bị thay thế, nên reader giữ handle đến version không cản trở publisher công bố version mới.

## 8. Giữ phiên bản cũ cho reader và cleanup

Không xóa version cũ ngay sau khi current đổi. Reader có thể đã đọc pointer cũ và đang sử dụng tệp version đó. Có hai cách quản lý vòng đời:

### Retention theo thời gian

Giữ các phiên bản cũ lâu hơn thời gian đọc tối đa được hệ thống cho phép. Cách này đơn giản khi reader có thời hạn xử lý rõ ràng.

- Giữ một số phiên bản gần nhất.
- Giữ version cũ ít nhất lâu hơn thời gian tối đa một reader có thể chạy.
- Cleanup chỉ xóa version không còn current và đã vượt thời hạn retention.
- Nếu tệp đang mở khiến delete thất bại trên Windows, ghi nhận và thử lại sau; không xem lỗi delete là lý do xóa cưỡng bức.

### Lease hoặc khóa theo version

Nếu reader có thể chạy không giới hạn, dùng lease hoặc lock riêng cho từng version. Reader giữ lease trong suốt thời gian sử dụng; cleanup chỉ xóa version khi không còn lease hợp lệ.

Lease cần có cơ chế hết hạn và gia hạn để xử lý reader chết đột ngột. Nếu chỉ dùng file lock, cleanup có thể thử lấy khóa độc quyền trên tệp lease trước khi xóa. Cần tuân thủ giới hạn của FileLock trong cùng JVM và filesystem mạng.

Không suy luận rằng version không còn được current trỏ tới thì chắc chắn không có reader sử dụng. Current chỉ cho biết version mới được chọn cho reader mới; nó không mô tả những reader đã mở version cũ.

## 9. Chọn giao thức phù hợp

| Tình huống | Giao thức phù hợp | Lý do |
|---|---|---|
| Tệp nhỏ, reader đọc nhanh và mọi tiến trình hợp tác | Lock chung quanh thao tác đọc/thay thế | Đơn giản, writer chờ reader đóng |
| Reader giữ handle lâu, cần nhiều reader đồng thời | Version bất biến và current pointer | Không thay thế tệp dữ liệu reader đang mở |
| Một tệp đích cần thay thế nguyên tử và provider hỗ trợ | Temp sibling + atomic move | Reader mới thấy phiên bản cũ hoặc mới |
| Windows có thể giữ target mở | Lock giao thức hoặc version bất biến; retry lỗi chia sẻ tạm thời | Tránh phụ thuộc vào thay thế target đang mở |
| Tệp được memory-map | Version bất biến và retention/lease | Mapping có vòng đời khó đóng chủ động |
| Filesystem mạng hoặc nhiều máy cùng ghi | Cơ chế phối hợp đã kiểm thử trên môi trường đó | FileLock và atomic move có thể khác nhau giữa provider |

Có thể kết hợp các chiến lược. Ví dụ, dùng generation bất biến cho dữ liệu lớn, atomic move cho con trỏ nhỏ và FileLock cho bước cập nhật con trỏ. Reader chỉ giữ lock trong thời gian đọc pointer và mở version; sau đó đọc version ngoài lock.

## 10. Phục hồi khi thay thế bị gián đoạn

Writer có thể dừng ở bất kỳ bước nào. Giao thức cần bảo đảm tệp đích cũ vẫn hợp lệ cho đến khi điểm commit hoàn tất.

| Điểm xảy ra lỗi | Trạng thái có thể còn lại | Cách xử lý |
|---|---|---|
| Trước khi tạo tệp tạm | Tệp đích cũ còn nguyên | Có thể bắt đầu lại |
| Trong lúc ghi tệp tạm | Tệp tạm thiếu hoặc chưa hoàn chỉnh | Không công bố; xóa hoặc cách ly sau khi xác minh |
| Sau force, trước validation | Tệp tạm đã ghi nhưng chưa được xác nhận | Chạy validation lại |
| Sau validation, trước move | Tệp tạm hợp lệ; đích vẫn là bản cũ | Có thể retry commit |
| Atomic move thất bại | Đích cũ cần tiếp tục được dùng; tệp tạm có thể còn | Phân loại lỗi, retry hoặc báo lỗi |
| Sau move thành công | Đường dẫn đích trỏ bản mới | Xác minh phiên bản mới và tiếp tục phục vụ |
| Sau commit nhưng trước đồng bộ thư mục | Tên mới có thể chưa bền vững qua mất điện trên một số filesystem | Phục hồi theo bảo đảm durability của nền tảng |

Không dùng sự tồn tại của tệp tạm làm bằng chứng nó đã sẵn sàng. Khi khởi động lại, chỉ công bố tệp tạm nếu có metadata xác thực giao dịch, checksum đúng và chính sách recovery cho phép. Nếu không xác định được trạng thái, cách ly để điều tra.

### Tệp tạm cần được dọn có kiểm soát

Tệp tạm có thể còn lại sau crash. Một tác vụ cleanup nên:

- Chỉ quét mẫu tên tệp tạm do ứng dụng tạo.
- Bỏ qua tệp còn mới hoặc đang được giao dịch sở hữu.
- Dùng lock hoặc lease để tránh xóa tệp mà writer đang tạo.
- Xác minh tệp không phải current target hay version đang được reader sử dụng.
- Ghi log transaction ID, tuổi tệp và lý do xóa.
- Có ngưỡng tuổi và giới hạn dung lượng để pending không tăng vô hạn.

Không dọn mọi tệp có hậu tố **.tmp** một cách mù quáng nếu thư mục có thể chứa tệp tạm của thành phần khác.

## 11. Atomic visibility không đồng nghĩa durability

Một atomic move giúp các reader mở đường dẫn ở những thời điểm khác nhau chọn một phiên bản hoàn chỉnh theo semantics của provider. Điều đó không tự bảo đảm phiên bản mới đã bền vững sau khi mất điện.

Để tăng durability:

1. Ghi toàn bộ tệp tạm.
2. Gọi **FileChannel.force(true)** nếu cần yêu cầu đồng bộ nội dung và metadata tệp.
3. Đóng tệp tạm.
4. Thực hiện atomic move.
5. Nếu cần bảo đảm directory entry sau rename bền vững, phải dùng cơ chế đồng bộ thư mục được hỗ trợ trên nền tảng cụ thể.

Java NIO không cung cấp một API portable thống nhất để force thư mục trên mọi filesystem. Một số provider cho phép mở thư mục bằng FileChannel, một số provider không hỗ trợ hoặc có semantics khác. Vì vậy, không tuyên bố bảo đảm chống mất điện chỉ dựa vào force trên tệp tạm.

Cũng cần phân biệt **flush()** với **force()**:

- **flush()** đẩy dữ liệu khỏi bộ đệm của lớp Java xuống luồng bên dưới.
- **force(true)** yêu cầu đồng bộ cập nhật nội dung và metadata của tệp theo provider.
- Cả hai không thay thế thiết kế transaction, atomic commit, backup và kiểm thử phục hồi.

Nếu yêu cầu durability cao, hãy xác định rõ filesystem, thiết bị, hệ điều hành, mount options và quy trình recovery. Thử nghiệm với việc dừng tiến trình hoặc mô phỏng lỗi nguồn điện trong môi trường có thể kiểm soát.

## 12. Kiểm thử reader và writer phối hợp

Kiểm thử cần xác minh cả hai phía: reader đã mở trước commit vẫn đọc được snapshot của nó, còn reader mở sau commit nhận phiên bản mới. Đồng thời cần kiểm tra writer không làm lộ nội dung tệp tạm hoặc tệp đang ghi dở.

Các trường hợp nên có:

| Kịch bản | Kết quả mong đợi |
|---|---|
| Reader mở trước khi tạo temp | Reader đọc phiên bản cũ |
| Temp đang được ghi | Reader mới vẫn đọc target cũ |
| Validation thất bại | Target cũ không đổi |
| Atomic move thành công | Reader mới mở target nhận phiên bản mới |
| Reader giữ target mở trên Windows | Replace có thể thất bại theo share mode; target cũ vẫn nguyên |
| Reader và writer dùng chung lock | Writer chờ reader nhả lock |
| Writer không lấy được lock | Không thay target |
| Retry hết số lần | Báo lỗi và giữ target cũ |
| Version pointer đổi | Reader mới chọn version mới; reader cũ tiếp tục dùng version đã mở |
| Cleanup chạy khi reader đang dùng version cũ | Version cũ chưa bị xóa |
| Crash trước commit | Phiên bản cũ vẫn được chọn |
| Crash sau commit | Recovery xác minh con trỏ và phiên bản mới |

### JUnit: reader cũ và reader mới dùng hai generation

Ví dụ dưới đây kiểm tra chiến lược version bất biến. Reader mở version cũ trước khi pointer đổi; sau commit, reader đó vẫn đọc nội dung cũ, còn reader mới đọc version mới:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assumptions.assumeTrue;

import java.io.IOException;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

class VersionedReadTest {
    @TempDir
    Path temporaryDirectory;

    @Test
    void existingReaderKeepsOldVersionAfterPointerChanges() throws IOException {
        Path versions = Files.createDirectory(
            temporaryDirectory.resolve("versions")
        );
        Path control = Files.createDirectory(
            temporaryDirectory.resolve("control")
        );

        Path oldVersion = versions.resolve("config-old.json");
        Path newVersion = versions.resolve("config-new.json");
        Files.writeString(oldVersion, "old", StandardCharsets.UTF_8);

        Path pointer = control.resolve("current.txt");
        Files.writeString(pointer, oldVersion.getFileName().toString());

        try (InputStream oldReader = Files.newInputStream(oldVersion)) {
            Files.writeString(newVersion, "new", StandardCharsets.UTF_8);

            Path temporaryPointer = control.resolve("current.tmp");
            Files.writeString(
                temporaryPointer,
                newVersion.getFileName().toString(),
                StandardCharsets.UTF_8
            );

            try {
                Files.move(
                    temporaryPointer,
                    pointer,
                    java.nio.file.StandardCopyOption.ATOMIC_MOVE,
                    java.nio.file.StandardCopyOption.REPLACE_EXISTING
                );
            } catch (java.nio.file.AtomicMoveNotSupportedException
                     | java.nio.file.FileAlreadyExistsException e) {
                assumeTrue(false,
                    "Provider không hỗ trợ atomic replacement của pointer");
            }

            String oldContent = new String(
                oldReader.readAllBytes(),
                StandardCharsets.UTF_8
            );
            String newName = Files.readString(
                pointer,
                StandardCharsets.UTF_8
            );
            String newContent = Files.readString(
                versions.resolve(newName),
                StandardCharsets.UTF_8
            );

            assertEquals("old", oldContent);
            assertEquals("config-new.json", newName);
            assertEquals("new", newContent);
        }
    }
}
~~~

Bài test dùng hai tệp version khác nhau nên không phụ thuộc việc filesystem có cho thay thế một tệp đang mở hay không. Nó chứng minh snapshot cũ và mới được tách biệt; nó chưa kiểm tra lock liên tiến trình hoặc durability khi mất điện.

### Kiểm thử thay thế cùng một đường dẫn trên từng hệ điều hành

Với chiến lược temp sibling + atomic move, cần thêm integration test chạy trên filesystem đích:

- Mở target bằng InputStream hoặc FileChannel và giữ handle.
- Tạo temp sibling, ghi và force đầy đủ.
- Thử atomic move thay target khi handle reader còn mở.
- Ghi nhận move thành công hay thất bại theo provider.
- Nếu move thất bại, xác minh target vẫn chứa toàn bộ nội dung cũ và temp vẫn có thể được xử lý.
- Nếu move thành công, xác minh reader cũ và lần mở mới có semantics đúng theo hệ điều hành.
- Đóng reader rồi thử lại nếu lỗi được phân loại là sharing violation tạm thời.

Không viết một test portable giả định mọi hệ điều hành phải cho phép hoặc phải từ chối replace khi reader mở. Hành vi này là một phần của hợp đồng triển khai cần được xác minh trên môi trường thực tế.

## 13. Quy trình tích hợp cho một tệp cấu hình

Ví dụ sau ghép các bước chính: tạo tệp tạm, xác thực nội dung, lấy lock ổn định và thay thế đường dẫn đích. Hàm kiểm tra nội dung là phần nghiệp vụ của ứng dụng:

~~~java
import java.io.IOException;
import java.nio.file.Path;

@FunctionalInterface
interface ContentValidator {
    void validate(Path file) throws IOException;
}

static void safelyReplace(
        Path lockFile,
        Path target,
        String newContent,
        ContentValidator validator) throws IOException {

    Path temporary = writeTemporaryFile(target, newContent);
    boolean published = false;

    try {
        validator.validate(temporary);

        StoreLock.withExclusiveLock(lockFile, () -> {
            replaceAtomically(temporary, target);
        });

        published = true;
    } finally {
        if (!published) {
            // Giữ target cũ; chỉ dọn tệp tạm của giao dịch này.
            java.nio.file.Files.deleteIfExists(temporary);
        }
    }
}
~~~

Trong triển khai thực tế, cần quyết định có giữ tệp tạm khi lỗi để retry hay xóa ngay. Nếu giữ để retry, hãy ghi metadata giao dịch và áp dụng retention. Nếu xóa, chỉ xóa đúng tệp tạm do lần gọi này tạo.

Đoạn mã minh họa phối hợp trong một kho dữ liệu đơn giản. Nó giả định reader cũng lấy cùng lock file trong suốt thời gian đọc và provider hỗ trợ atomic replacement cho target hiện tại. Nếu target đang được mở bởi một reader không tuân thủ lock hoặc provider không cho thay thế, thao tác có thể thất bại; target cũ vẫn phải được giữ nguyên.

## 14. Những lỗi thường gặp

| Cách làm sai | Rủi ro | Cách xử lý |
|---|---|---|
| Ghi trực tiếp với TRUNCATE_EXISTING | Reader có thể thấy tệp rỗng hoặc nội dung đang ghi dở | Ghi tệp tạm riêng rồi commit |
| Xóa target trước khi move temp | Có khoảng thời gian đường dẫn không tồn tại | Dùng atomic replacement hoặc version pointer |
| Cho rằng ATOMIC_MOVE luôn thay target đang tồn tại | Hành vi phụ thuộc provider | Kiểm thử và xử lý lỗi rõ ràng |
| Copy rồi delete nhưng gọi là atomic | Reader có thể thấy bản sao chưa hoàn chỉnh | Chỉ dùng fallback nếu có giao thức công bố riêng |
| Khóa trực tiếp tệp dữ liệu rồi thay chính tệp đó | Handle khóa có thể gắn với đối tượng cũ | Dùng lock file ổn định riêng |
| Xóa lock file sau mỗi lần mở | Các tiến trình có thể khóa hai đối tượng khác nhau | Giữ lock file ổn định |
| Chỉ writer dùng lock | Reader không được phối hợp với writer | Mọi reader và writer phải tuân thủ cùng giao thức |
| Dùng FileLock như khóa bắt buộc cho mọi chương trình | Tiến trình không hợp tác vẫn có thể truy cập | Kiểm soát quyền filesystem và quy ước ứng dụng |
| Retry vô hạn AccessDeniedException | Che giấu lỗi quyền hoặc cấu hình | Phân loại lỗi, retry có giới hạn |
| Xóa version cũ ngay sau commit | Reader cũ có thể chưa đọc xong | Dùng retention hoặc lease |
| Giữ MappedByteBuffer lâu trên tệp thay thế thường xuyên | Mapping có thể cản trở xóa/thay thế | Dùng version bất biến và quản lý vòng đời mapping |
| Gọi force nhưng bỏ qua directory entry | Có thể chưa bảo đảm tên mới bền vững sau mất điện | Định nghĩa durability theo nền tảng |

Một số lỗi xuất phát từ việc nhầm lẫn ba khái niệm:

- **Handle đang mở** đại diện cho đối tượng reader đã mở.
- **Path** là tên được phân giải tại thời điểm mở.
- **Lock** là giao thức phối hợp giữa các tiến trình tuân thủ.

Đổi path không tự đóng handle cũ; mở handle không tự lấy lock; lấy lock không tự làm thao tác ghi trở nên nguyên tử.

## 15. Chọn chính sách cho ứng dụng

Trước khi triển khai, hãy trả lời các câu hỏi sau:

1. Reader có thể giữ tệp mở trong bao lâu?
2. Reader có bắt buộc thấy phiên bản mới ngay ở lần đọc tiếp theo không?
3. Reader và writer có cùng quyền kiểm soát mã để tuân thủ lock không?
4. Ứng dụng chạy trên Windows, Linux, macOS hay filesystem mạng?
5. Có dùng memory mapping hoặc cache giữ stream/channel lâu không?
6. Nếu atomic move không hỗ trợ hoặc target đang mở, ứng dụng phải chờ, retry, từ chối cập nhật hay chuyển sang version pointer?
7. Cần giữ phiên bản cũ bao lâu để reader hoàn tất và để rollback?
8. Mức durability cần đạt là gì: chống lỗi tiến trình, lỗi hệ điều hành hay mất điện?
9. Có cần kiểm tra checksum hoặc chữ ký trước khi công bố?
10. Ai chịu trách nhiệm dọn tệp tạm và version cũ?

Một cấu hình đơn giản với một reader có thời gian đọc ngắn có thể dùng lock độc quyền. Một hệ thống có nhiều reader dài hạn thường phù hợp hơn với version bất biến. Nếu cần thay thế cùng một path, hãy coi hành vi open-handle là thuộc tính của môi trường triển khai và kiểm thử nó.

## 16. Nguyên tắc cần nhớ

- Không ghi đè trực tiếp lên tệp đang được reader sử dụng.
- Tách tên path khỏi handle đang mở; reader đã mở thường tiếp tục dùng đối tượng mà nó mở.
- Ghi tệp tạm cùng thư mục, hoàn tất, force theo yêu cầu, đóng và xác thực trước khi publish.
- Dùng ATOMIC_MOVE khi provider hỗ trợ; kiểm tra hành vi khi target đã tồn tại.
- Không xóa target trước khi move và không fallback copy-delete mà vẫn gọi là atomic.
- Dùng lock file ổn định riêng nếu reader và writer cần phối hợp; tất cả tiến trình phải tuân thủ.
- Trên Windows, đóng handle sớm và xử lý lỗi sharing có giới hạn.
- Tránh memory mapping lâu dài cho tệp cần thay thế thường xuyên.
- Dùng version bất biến và current pointer khi reader giữ snapshot lâu.
- Giữ version cũ theo retention hoặc lease; current đổi không có nghĩa reader cũ đã kết thúc.
- Phân biệt atomic visibility, coordination và durability.
- Kiểm thử hành vi thực tế trên mọi hệ điều hành và filesystem được hỗ trợ.

## Bài tập tự kiểm tra

1. Vì sao một reader đã mở tệp có thể tiếp tục đọc phiên bản cũ sau khi writer thay đường dẫn?
2. Trên POSIX và Windows, việc rename một tệp đang mở có thể khác nhau ở điểm nào?
3. Vì sao không nên dùng TRUNCATE_EXISTING để cập nhật tệp mà reader đang sử dụng?
4. Tệp tạm nên nằm ở đâu để tăng khả năng atomic move?
5. ATOMIC_MOVE có bảo đảm target hiện hữu luôn được thay thế trên mọi provider không?
6. Vì sao reader và writer cần dùng một lock file ổn định thay vì khóa chính tệp dữ liệu?
7. FileLock có ngăn một chương trình không tham gia giao thức mở hoặc ghi tệp không?
8. Vì sao retry mọi AccessDeniedException vô hạn là nguy hiểm?
9. Version bất biến và current pointer giải quyết vấn đề reader đang mở tệp như thế nào?
10. Vì sao cleanup không được xóa version cũ ngay khi current pointer đổi?
11. force(true) và atomic move bảo đảm những điều gì khác nhau?
12. Cần kiểm thử những tình huống nào trên Windows và Linux trước khi phát hành?

Khi writer và reader cùng dùng một giao thức rõ ràng, ứng dụng có thể công bố phiên bản mới mà không làm hỏng snapshot đang được sử dụng. Hãy chọn giữa lock, atomic replacement và version bất biến theo thời gian giữ handle, khả năng phối hợp của consumer và bảo đảm filesystem thực tế.
