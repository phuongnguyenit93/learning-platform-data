# Giới hạn kích thước, số lượng tệp và tài nguyên giải mã

Một hệ thống lưu trữ bằng tệp có thể bị làm cạn tài nguyên ngay cả khi mọi đường dẫn đều nằm trong thư mục dữ liệu hợp lệ. Một file tải lên có thể lớn hơn dự kiến; một archive nhỏ có thể giải nén thành hàng trăm gigabyte; một thư mục có thể chứa hàng triệu file rỗng; metadata mã hóa có thể yêu cầu số vòng KDF cực lớn; nhiều yêu cầu giải mã đồng thời có thể chiếm hết CPU và bộ nhớ.

Vì vậy, kiểm soát bảo mật lưu trữ cần giới hạn **lượng dữ liệu thực tế được đọc/ghi, số đối tượng được tạo, độ sâu cấu trúc và chi phí xử lý**. Không chỉ kiểm tra kích thước khai báo trong header hoặc số liệu do client gửi. Hãy áp dụng giới hạn trong lúc stream dữ liệu, trước khi cấp phát tài nguyên và ở mọi bước import, giải nén, giải mã, restore.

Bài học trình bày cách thiết kế resource budget cho file store Java: giới hạn byte và file, kiểm soát thư mục và archive, đọc dữ liệu không tin cậy theo kiểu bounded streaming, xác thực tham số giải mã, giới hạn chi phí KDF và chỉ công bố plaintext sau khi xác thực mật mã thành công. Các ví dụ dùng Java 17 trở lên; API Foreign Function & Memory không cần thiết cho các cơ chế trong bài.

## 1. Mô hình đe dọa và phạm vi giới hạn

Đầu vào cần coi là không tin cậy bao gồm:

- File do người dùng tải lên hoặc import từ hệ thống khác.
- Archive ZIP và các định dạng nén.
- File mã hóa có header, KDF parameters, salt, nonce và ciphertext.
- Manifest, index, record length và metadata được đọc từ đĩa.
- Backup hoặc snapshot được phục hồi từ nguồn bên ngoài.
- Tên file, đường dẫn, tenant ID và thông tin dung lượng do caller cung cấp.

Kẻ tấn công có thể cố ý gửi một đầu vào khiến ứng dụng:

- Đọc hoặc ghi nhiều byte hơn quota.
- Tạo quá nhiều file nhỏ và thư mục sâu.
- Giải nén một lượng dữ liệu khổng lồ từ archive nhỏ.
- Cấp phát buffer dựa trên length giả mạo.
- Chạy KDF với tham số tốn CPU hoặc RAM.
- Mở quá nhiều file descriptor, mapping hoặc tác vụ song song.
- Để lại file tạm, plaintext chưa xác thực hoặc dữ liệu dở dang sau lỗi.
- Chiếm quota của tenant khác hoặc làm cạn dung lượng chung.

Mục tiêu của giới hạn tài nguyên là bảo đảm mỗi request có chi phí tối đa có thể dự đoán, tổng chi phí đồng thời nằm trong ngân sách của service, và lỗi vượt ngưỡng không làm store chuyển sang trạng thái nửa hoàn tất.

### Phân biệt ba lớp giới hạn

| Lớp | Ví dụ | Nơi thực thi |
|---|---|---|
| Giới hạn đầu vào | Kích thước upload, số entry archive, KDF iterations | Trước khi parse sâu hoặc cấp phát |
| Giới hạn trong lúc xử lý | Byte thực đọc, byte giải nén, plaintext thực tạo | Trong stream loop |
| Giới hạn toàn hệ thống | Tổng dung lượng, số file, số KDF đồng thời, số worker | Quota manager và scheduler |

Một lần kiểm tra đầu vào không thay thế giới hạn runtime. Content-Length, ZipEntry.getSize() hoặc trường ciphertextLength có thể thiếu, sai hoặc bị sửa. Ứng dụng phải đếm byte thực tế.

## 2. Xây dựng resource budget

Không nên rải các hằng số giới hạn ở nhiều lớp. Hãy định nghĩa một policy tập trung theo loại dữ liệu và tenant, sau đó truyền policy vào các thành phần import, archive, crypto và storage.

Ví dụ một budget có thể gồm:

| Tài nguyên | Giới hạn minh họa | Lý do |
|---|---:|---|
| Kích thước một file | 256 MiB | Ngăn file đơn lẻ chiếm toàn bộ quota |
| Tổng byte một import | 1 GiB | Giới hạn request |
| Số file trong một import | 10.000 | Ngăn inode/file-count exhaustion |
| Số directory được tạo | 2.000 | Giới hạn metadata và cây thư mục |
| Số entry archive | 10.000 | Giới hạn metadata và vòng lặp |
| Độ sâu thư mục | 32 | Ngăn cấu trúc lồng quá sâu |
| Kích thước encrypted envelope | 256 MiB | Giới hạn dữ liệu đầu vào trước giải mã |
| Kích thước archive nén | 256 MiB | Giới hạn upload trước giải nén |
| Kích thước giải nén một entry | 128 MiB | Giới hạn từng payload |
| Tổng byte giải nén | 1 GiB | Chống archive expansion |
| Kích thước plaintext sau giải mã | 256 MiB | Giới hạn dữ liệu đầu ra |
| Độ dài password | 1–1.024 ký tự | Giới hạn input và xử lý |
| PBKDF2 iterations | Theo policy được cấu hình | Tránh chi phí CPU tùy ý |
| KDF đồng thời | 2 tác vụ | Giới hạn CPU/RAM |
| Tác vụ import đồng thời | 8 tác vụ | Giới hạn tổng công việc đang chạy |
| Buffer stream | 8–64 KiB | Giới hạn bộ nhớ làm việc |

Các con số chỉ là ví dụ để minh họa cách đặt budget. Giá trị production cần dựa trên loại dữ liệu, dung lượng máy, SLA, số tenant và workload thực tế.

### Giới hạn theo nhiều chiều

Chỉ giới hạn tổng byte là chưa đủ. Một triệu file rỗng có thể làm cạn inode hoặc khiến việc liệt kê thư mục rất chậm dù tổng dung lượng gần bằng 0. Ngược lại, một file đơn lẻ có thể vượt ngưỡng latency hoặc chiếm hết vùng staging.

Mỗi operation nên có ít nhất:

- maxFileBytes: byte tối đa cho một file.
- maxTotalBytes: byte tối đa của một operation.
- maxFiles: số regular file được phép tạo; directory objects có giới hạn riêng.
- maxDepth: độ sâu cấu trúc.
- maxPlaintextBytes: đầu ra sau giải nén/giải mã.
- maxConcurrentJobs: số tác vụ đang chạy.
- deadline hoặc giới hạn thời gian xử lý.
- maxKdfMemory và maxKdfWork: chi phí của thuật toán dẫn xuất khóa.

Các budget có quan hệ với nhau. Ví dụ, 20 request cùng lúc, mỗi request được phép giải nén 1 GiB, có thể tạo nhu cầu staging lên tới 20 GiB. Cần có cả quota per-request, per-tenant và global.

Application quota nên đi cùng filesystem quota hoặc giới hạn dung lượng của volume/container như lớp phòng vệ cuối. Dành riêng dung lượng cho WAL, manifest, recovery và metadata; không cho upload hoặc backup sử dụng hết free space khiến service không thể commit dữ liệu hay khởi động lại. Đặt watermark cảnh báo và ngưỡng từ chối ghi mới trước khi volume cạn.

### Policy phải có version

Khi thay đổi giới hạn, lưu policy version hoặc áp dụng policy mới một cách nhất quán cho request đang chạy. Không để một nửa pipeline dùng maxPlaintextBytes cũ và nửa còn lại dùng giới hạn mới. Với dữ liệu cũ, có thể cần policy đọc riêng để tương thích, nhưng vẫn phải có hard ceiling bảo vệ tài nguyên.

## 3. Biểu diễn giới hạn an toàn trong Java

Dùng kiểu long cho byte count và kích thước file. Không dùng int cho tổng dung lượng vì phép cộng có thể overflow trước khi vượt quota.

Ví dụ policy bất biến:

~~~java
record StorageLimits(
    long maxFileBytes,
    long maxImportBytes,
    long maxEntryBytes,
    long maxExpandedBytes,
    long maxPlaintextBytes,
    long maxEncryptedBytes,
    long maxCompressedArchiveBytes,
    long maxKdfMemoryBytes,
    int maxFiles,
    int maxDirectories,
    int maxArchiveEntries,
    int maxDirectoryDepth,
    int maxPasswordChars,
    int minPbkdf2Iterations,
    int maxPbkdf2Iterations,
    int maxConcurrentKdf,
    int maxConcurrentJobs
) {
    StorageLimits {
        if (maxFileBytes <= 0
                || maxImportBytes <= 0
                || maxEntryBytes <= 0
                || maxExpandedBytes <= 0
                || maxPlaintextBytes <= 0
                || maxEncryptedBytes <= 0
                || maxCompressedArchiveBytes <= 0
                || maxKdfMemoryBytes <= 0
                || maxFiles <= 0
                || maxDirectories < 0
                || maxArchiveEntries <= 0
                || maxDirectoryDepth < 0
                || maxPasswordChars <= 0
                || minPbkdf2Iterations <= 0
                || maxPbkdf2Iterations < minPbkdf2Iterations
                || maxConcurrentKdf <= 0
                || maxConcurrentJobs <= 0) {
            throw new IllegalArgumentException("Storage limits không hợp lệ");
        }
    }
}
~~~

Không nhận nguyên object limits từ request hoặc file metadata. Policy phải đến từ cấu hình server đã được xác thực. Client có thể yêu cầu giới hạn thấp hơn, nhưng không được tự nâng giới hạn server.

### So sánh trước khi cộng

Tránh:

~~~java
if (currentBytes + incomingBytes > maxBytes) {
    throw new IOException("Quota exceeded");
}
~~~

Phép cộng có thể overflow. Thay bằng kiểm tra:

~~~java
static void requireWithinLimit(
        long current,
        long incoming,
        long maximum) throws IOException {

    if (current < 0 || incoming < 0 || maximum < 0
            || current > maximum
            || incoming > maximum - current) {
        throw new IOException("Vượt giới hạn tài nguyên");
    }
}
~~~

Điều kiện incoming > maximum - current tránh phép cộng overflow. Sau khi kiểm tra, mới cập nhật current += incoming.

## 4. Không tin kích thước khai báo: đếm byte thực tế

Files.size(path) hữu ích để từ chối sớm một file đã rõ là quá lớn. Nhưng nó không thay thế giới hạn trong lúc đọc: file có thể thay đổi sau lần kiểm tra, metadata có thể không phản ánh luồng đầu vào, và dữ liệu nén/giải mã có thể lớn hơn nhiều so với nguồn.

Với network upload hoặc stream, hãy đếm số byte thực đọc. Một bounded copy chỉ ghi tối đa maxBytes; nếu stream còn byte thứ maxBytes + 1, nó báo vượt ngưỡng.

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;

final class SizeLimitExceededException extends IOException {
    SizeLimitExceededException(String message) {
        super(message);
    }
}

static long copyBounded(
        InputStream input,
        OutputStream output,
        long maxBytes) throws IOException {

    if (maxBytes < 0) {
        throw new IllegalArgumentException("maxBytes âm");
    }

    byte[] buffer = new byte[16 * 1024];
    long total = 0;

    while (total < maxBytes) {
        int allowed = (int) Math.min(
            (long) buffer.length,
            maxBytes - total
        );

        int count = input.read(buffer, 0, allowed);

        if (count < 0) {
            return total;
        }

        if (count == 0) {
            int oneByte = input.read();
            if (oneByte < 0) {
                return total;
            }

            output.write(oneByte);
            total++;
            continue;
        }

        output.write(buffer, 0, count);
        total += count;
    }

    // Đã nhận đúng maxBytes; đọc thử một byte để phân biệt EOF với vượt ngưỡng.
    if (input.read() != -1) {
        throw new SizeLimitExceededException(
            "Dữ liệu vượt giới hạn cho phép"
        );
    }

    return total;
}
~~~

Khi maxBytes bằng 0, hàm không ghi byte nào và chỉ kiểm tra stream có dữ liệu hay không. Nếu vượt giới hạn, output có thể đã chứa phần đầu của dữ liệu; caller phải xóa staging file và không công bố nó.

Hàm thực hiện một lần đọc thêm để phân biệt stream đúng bằng giới hạn với stream còn dữ liệu. Với network input, caller phải dùng request framing rõ ràng, read timeout và deadline; không gọi bounded copy trên một stream vô hạn hoặc không có cơ chế kết thúc.

### Kiểm tra trước và trong lúc đọc

Với file local:

1. Đọc attributes bằng NOFOLLOW_LINKS và xác minh đó là regular file.
2. Nếu kích thước đã biết lớn hơn maxFileBytes, từ chối sớm.
3. Mở file theo policy không follow symbolic link nếu provider hỗ trợ.
4. Đọc qua bounded stream và đếm byte thực tế.
5. Kiểm tra checksum/format sau khi copy.
6. Chỉ publish file sau khi mọi bước validation thành công.

Nếu file có thể bị process khác thay đổi giữa bước attributes và bước open, đó là race condition. Dùng directory handle/SecureDirectoryStream khi provider hỗ trợ, quyền thư mục riêng và giao thức khóa để ngăn thay thế path trong lúc xử lý. Bounded stream vẫn cần thiết vì kích thước có thể thay đổi sau precheck.

### Không cấp phát mảng từ length không tin cậy

Không làm như sau:

~~~java
byte[] payload = new byte[header.readInt()];
~~~

Một length âm, rất lớn hoặc overflow có thể gây lỗi cấp phát hoặc DoS. Hãy kiểm tra length trong khoảng cho phép trước khi cấp phát. Với payload lớn, ưu tiên stream theo buffer cố định thay vì gom toàn bộ vào byte[] hoặc ByteArrayOutputStream.

## 5. Giới hạn số lượng file và độ sâu thư mục

Số lượng file là một tài nguyên độc lập với tổng byte. Một import có thể tạo hàng trăm nghìn file rỗng, khiến filesystem chậm hoặc hết inode dù tổng dung lượng rất nhỏ.

Cần giới hạn:

- Tổng số file và directory entry trong một import.
- Số file trong một tenant hoặc namespace.
- Số file trong một thư mục nếu muốn tránh directory quá lớn.
- Độ sâu tối đa của cây thư mục.
- Độ dài tên file và tổng độ dài đường dẫn theo policy của ứng dụng.
- Số thư mục tạm hoặc staging đang tồn tại.

### Duyệt thư mục có giới hạn

Không gom toàn bộ cây thư mục vào một List rồi mới kiểm tra số lượng. Hãy duyệt tăng dần, đếm entry ngay khi gặp và dừng khi vượt ngưỡng. Không follow symbolic link khi kiểm kê dữ liệu không tin cậy.

Ví dụ dùng DirectoryStream và stack để giới hạn số entry, depth:

~~~java
import java.io.IOException;
import java.nio.file.DirectoryStream;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.nio.file.attribute.BasicFileAttributes;
import java.util.ArrayDeque;
import java.util.Deque;

record PendingDirectory(Path path, int depth) {}

static long countEntriesBounded(
        Path root,
        long maxEntries,
        int maxDepth) throws IOException {

    if (maxEntries < 0 || maxDepth < 0) {
        throw new IllegalArgumentException("giới hạn không hợp lệ");
    }

    Deque<PendingDirectory> pending = new ArrayDeque<>();
    pending.push(new PendingDirectory(root, 0));

    long count = 0;

    while (!pending.isEmpty()) {
        PendingDirectory current = pending.pop();

        try (DirectoryStream<Path> children =
                Files.newDirectoryStream(current.path())) {

            for (Path child : children) {
                if (count == maxEntries) {
                    throw new SizeLimitExceededException(
                        "Vượt số lượng entry cho phép"
                    );
                }
                count++;

                BasicFileAttributes attrs = Files.readAttributes(
                    child,
                    BasicFileAttributes.class,
                    LinkOption.NOFOLLOW_LINKS
                );

                if (attrs.isSymbolicLink()) {
                    throw new IOException("Không chấp nhận symbolic link");
                }

                if (attrs.isDirectory()) {
                    if (current.depth() >= maxDepth) {
                        throw new SizeLimitExceededException(
                            "Vượt độ sâu thư mục cho phép"
                        );
                    }
                    pending.push(new PendingDirectory(
                        child,
                        current.depth() + 1
                    ));
                } else if (!attrs.isRegularFile()) {
                    throw new IOException("Loại file không được hỗ trợ");
                }
            }
        }
    }

    return count;
}
~~~

Hàm trên chỉ minh họa kiểm kê cây đã được staging và không có writer khác sửa đồng thời. Nếu cây có thể thay đổi trong lúc duyệt, kết quả không phải snapshot nhất quán; cần khóa hoặc dùng một staging directory riêng do process hiện tại kiểm soát. Với thư mục do attacker có thể sửa, cần bảo vệ cả bước mở child path khỏi race symlink; kiểm tra attributes rồi mở bằng path ở hai thao tác riêng không tạo thành một primitive nguyên tử.

### Không follow symbolic link khi tính quota

Nếu quota chỉ tính các file nằm trong store, một symbolic link có thể trỏ ra ngoài root. Duyệt theo link sẽ khiến ứng dụng đếm hoặc đọc dữ liệu ngoài phạm vi, thậm chí tạo vòng lặp. Hãy xác định policy rõ: từ chối symlink, hoặc lưu symlink như một loại object riêng nhưng không dereference nó trong import, scan hay backup.

Hard link cũng cần cân nhắc nếu người dùng khác có thể tạo link vào cùng inode. Tổng byte theo đường dẫn có thể đếm cùng dữ liệu nhiều lần hoặc không phản ánh dung lượng vật lý. Với store cần accounting chính xác, dùng object ID do ứng dụng quản lý và ledger dung lượng riêng; không suy quota chỉ từ tổng kích thước đường dẫn.

## 6. Quota theo tenant và đặt chỗ tài nguyên

Một kiểm tra kiểu “đọc quota hiện tại, sau đó ghi file” dễ bị race:

1. Writer A thấy còn 100 MiB.
2. Writer B cũng thấy còn 100 MiB.
3. Cả hai cùng ghi 80 MiB.
4. Tổng thực tế vượt quota 60 MiB.

Cần reserve tài nguyên trước khi ghi và commit số liệu thực tế sau khi hoàn tất. Với dữ liệu có kích thước chưa biết, reserve theo từng chunk trước khi ghi chunk đó.

### Reservation lifecycle

Một reservation có ba trạng thái:

- **Reserved:** dung lượng/file count đã được giữ chỗ để writer khác không dùng.
- **Committed:** dữ liệu đã được publish; chuyển số đã dùng từ reserved sang used.
- **Released:** thao tác thất bại; trả lại toàn bộ phần đã reserve.

Ví dụ state transition:

~~~text
reserve(bytes, files)
       |
       v
   RESERVED
    /    \
   /      \
publish   failure
  |          |
  v          v
COMMITTED  RELEASED
~~~

Một quota manager trong một JVM có thể dùng lock để cập nhật byte và file count cùng nhau:

~~~java
import java.io.IOException;
import java.util.concurrent.locks.ReentrantLock;

final class QuotaLedger {
    private final ReentrantLock lock = new ReentrantLock();

    private final long maxBytes;
    private final long maxFiles;

    private long usedBytes;
    private long reservedBytes;
    private long usedFiles;
    private long reservedFiles;

    QuotaLedger(long maxBytes, long maxFiles) {
        if (maxBytes < 0 || maxFiles < 0) {
            throw new IllegalArgumentException("quota âm");
        }
        this.maxBytes = maxBytes;
        this.maxFiles = maxFiles;
    }

    Reservation reserve(long bytes, long files) throws IOException {
        if (bytes < 0 || files < 0) {
            throw new IllegalArgumentException("reservation âm");
        }

        lock.lock();
        try {
            long committedAndReservedBytes =
                Math.addExact(usedBytes, reservedBytes);
            long committedAndReservedFiles =
                Math.addExact(usedFiles, reservedFiles);

            if (bytes > maxBytes - committedAndReservedBytes
                    || files > maxFiles - committedAndReservedFiles) {
                throw new IOException("Quota đã hết");
            }

            reservedBytes += bytes;
            reservedFiles += files;
            return new Reservation(this, bytes, files);
        } finally {
            lock.unlock();
        }
    }

    private void finish(
            long reservedByteCount,
            long reservedFileCount,
            long actualBytes,
            long actualFiles,
            boolean commit) {

        lock.lock();
        try {
            if (commit
                    && (actualBytes > maxBytes - usedBytes
                        || actualFiles > maxFiles - usedFiles)) {
                throw new IllegalStateException(
                    "Quota state thay đổi ngoài reservation"
                );
            }

            reservedBytes -= reservedByteCount;
            reservedFiles -= reservedFileCount;

            if (commit) {
                usedBytes += actualBytes;
                usedFiles += actualFiles;
            }
        } finally {
            lock.unlock();
        }
    }

    static final class Reservation implements AutoCloseable {
        private final QuotaLedger owner;
        private final long reservedBytes;
        private final long reservedFiles;
        private boolean completed;

        Reservation(
                QuotaLedger owner,
                long reservedBytes,
                long reservedFiles) {
            this.owner = owner;
            this.reservedBytes = reservedBytes;
            this.reservedFiles = reservedFiles;
        }

        synchronized void commit(long actualBytes, long actualFiles) {
            if (completed
                    || actualBytes < 0
                    || actualFiles < 0
                    || actualBytes > reservedBytes
                    || actualFiles > reservedFiles) {
                throw new IllegalStateException("Reservation không hợp lệ");
            }

            owner.finish(
                reservedBytes,
                reservedFiles,
                actualBytes,
                actualFiles,
                true
            );
            completed = true;
        }

        @Override
        public synchronized void close() {
            if (!completed) {
                owner.finish(
                    reservedBytes,
                    reservedFiles,
                    0,
                    0,
                    false
                );
                completed = true;
            }
        }
    }
}
~~~

Caller phải dùng try-with-resources cho reservation và chỉ gọi commit sau khi file được publish thành công. Nếu thao tác thất bại, close sẽ release chỗ đã giữ.

Đoạn code là ledger trong một JVM, không phải quota ledger bền vững cho nhiều process. Nếu nhiều process hoặc nhiều node cùng ghi, cần một writer service duy nhất, database/ledger có transaction, hoặc cơ chế khóa liên tiến trình kèm cập nhật ledger bền vững. Khi process crash, reservation còn treo phải được phục hồi bằng lease/expiry hoặc reconciliation từ staging và manifest.

Ví dụ ledger chỉ theo dõi byte và file count. Nếu quota tenant cũng giới hạn directory objects, thêm used/reserved directory count vào cùng reservation và cập nhật trong cùng critical section; không cập nhật directory quota bằng một bước độc lập sau khi publish.

### Không reserve chỉ theo metadata client

Nếu client nói file 10 MiB nhưng thực tế gửi 5 GiB, reservation 10 MiB không bảo vệ được quota. Với stream không biết size, reserve từng chunk trước khi ghi, hoặc reserve hard maximum của operation rồi settle về actual bytes khi hoàn tất. Luôn giữ hard limit trong bounded stream ngay cả khi quota manager đã reserve.

## 7. Giới hạn archive và chống decompression bomb

Archive có thể nén dữ liệu lặp rất tốt. Một file ZIP nhỏ có thể giải nén thành lượng dữ liệu khổng lồ. Ngoài tổng byte giải nén, số lượng entry và độ sâu đường dẫn cũng cần giới hạn.

Một archive policy nên có:

- Max compressed archive bytes.
- Max archive entries, bao gồm cả directory entries.
- Max regular files và max directory objects được tạo, kể cả thư mục ngầm tạo từ parent path.
- Max expanded bytes cho một entry.
- Max expanded bytes cho toàn archive.
- Max path depth và max name length.
- Max nested archive depth nếu cho phép archive lồng nhau.
- Chính sách từ chối duplicate path, symbolic link và entry type đặc biệt.
- Deadline hoặc budget CPU cho quá trình giải nén.

Không dựa riêng vào ZipEntry.getSize() hoặc getCompressedSize(). Các giá trị có thể là -1, không có sẵn trước khi đọc hoặc không đáng tin cậy. Đếm số byte do ZipInputStream thực sự trả về.

Giới hạn compressed archive bytes ở lớp ngoài trước khi tạo ZipInputStream, ví dụ copy archive vào staging bằng copyBounded với maxCompressedArchiveBytes rồi mới mở ZipInputStream. Giới hạn này kiểm soát dung lượng upload; maxExpandedBytes bên trong extractor kiểm soát dung lượng sau giải nén. Hai giới hạn không thay thế nhau.

### Ví dụ giải nén ZIP vào staging với giới hạn

Ví dụ sau chỉ tạo directory và regular file bên trong một staging root mới, riêng tư. Mỗi file được mở bằng CREATE_NEW để không ghi đè file đã có. Nếu bất kỳ giới hạn nào bị vượt, caller phải xóa toàn bộ staging tree và không publish nó.

~~~java
import java.io.IOException;
import java.io.OutputStream;
import java.nio.file.Files;
import java.nio.file.InvalidPathException;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Set;
import java.util.zip.ZipEntry;
import java.util.zip.ZipInputStream;

record ArchiveLimits(
    int maxEntries,
    int maxFiles,
    int maxDirectories,
    int maxDepth,
    int maxNameChars,
    long maxEntryBytes,
    long maxExpandedBytes
) {}

static Path resolveArchiveEntry(
        Path stagingRoot,
        String entryName,
        int maxDepth,
        int maxNameChars) throws IOException {

    if (entryName == null
            || entryName.isBlank()
            || entryName.length() > maxNameChars
            || entryName.indexOf('\\') >= 0
            || entryName.indexOf(':') >= 0
            || entryName.startsWith("/")) {
        throw new IOException("Tên archive entry không hợp lệ");
    }

    Path relative;
    try {
        relative = Path.of(entryName);
    } catch (InvalidPathException invalidPath) {
        throw new IOException("Archive path không hợp lệ", invalidPath);
    }

    if (relative.isAbsolute()) {
        throw new IOException("Không chấp nhận đường dẫn tuyệt đối");
    }

    int depth = relative.getNameCount();
    if (depth > maxDepth) {
        throw new SizeLimitExceededException("Archive path quá sâu");
    }

    for (Path part : relative) {
        String name = part.toString();
        if (name.equals("..") || name.equals(".")) {
            throw new IOException("Archive path traversal");
        }
    }

    Path root = stagingRoot.toAbsolutePath().normalize();
    Path target = root.resolve(relative).normalize();

    if (!target.startsWith(root) || target.equals(root)) {
        throw new IOException("Archive entry nằm ngoài staging root");
    }

    return target;
}

static void createDirectoriesBounded(
        Path root,
        Path targetDirectory,
        Set<Path> createdDirectories,
        int maxDirectories) throws IOException {

    List<Path> missing = new ArrayList<>();
    Path current = targetDirectory;

    while (current != null && !current.equals(root)) {
        if (Files.exists(current, LinkOption.NOFOLLOW_LINKS)) {
            var attrs = Files.readAttributes(
                current,
                java.nio.file.attribute.BasicFileAttributes.class,
                LinkOption.NOFOLLOW_LINKS
            );
            if (!attrs.isDirectory() || attrs.isSymbolicLink()) {
                throw new IOException("Archive parent không phải directory an toàn");
            }
            break;
        }

        missing.add(current);
        current = current.getParent();
    }

    if (current == null || !current.equals(root)) {
        throw new IOException("Archive directory nằm ngoài staging root");
    }

    if (missing.size() > maxDirectories - createdDirectories.size()) {
        throw new SizeLimitExceededException(
            "Vượt số lượng directory cho phép"
        );
    }

    for (int i = missing.size() - 1; i >= 0; i--) {
        Path directory = missing.get(i);
        Files.createDirectory(directory);
        createdDirectories.add(directory);
    }
}

static long extractZipBounded(
        ZipInputStream zip,
        Path stagingRoot,
        ArchiveLimits limits) throws IOException {

    Path root = stagingRoot.toAbsolutePath().normalize();
    var rootAttrs = Files.readAttributes(
        root,
        java.nio.file.attribute.BasicFileAttributes.class,
        LinkOption.NOFOLLOW_LINKS
    );
    if (!rootAttrs.isDirectory() || rootAttrs.isSymbolicLink()) {
        throw new IOException("Staging root không an toàn");
    }

    int entries = 0;
    int files = 0;
    long expandedTotal = 0;
    Set<Path> seenEntries = new HashSet<>();
    Set<Path> createdDirectories = new HashSet<>();

    ZipEntry entry;
    byte[] buffer = new byte[16 * 1024];

    while ((entry = zip.getNextEntry()) != null) {
        if (entries == limits.maxEntries()) {
            throw new SizeLimitExceededException(
                "Vượt số lượng archive entry"
            );
        }
        entries++;

        Path target = resolveArchiveEntry(
            stagingRoot,
            entry.getName(),
            limits.maxDepth(),
            limits.maxNameChars()
        );

        if (!seenEntries.add(target)) {
            throw new IOException("Archive chứa duplicate path");
        }

        if (entry.isDirectory()) {
            if (zip.read() != -1) {
                throw new IOException("Directory entry không được chứa payload");
            }
            createDirectoriesBounded(
                root,
                target,
                createdDirectories,
                limits.maxDirectories()
            );
            zip.closeEntry();
            continue;
        }

        if (files == limits.maxFiles()) {
            throw new SizeLimitExceededException(
                "Vượt số lượng file cho phép"
            );
        }
        files++;

        Path parent = target.getParent();
        if (parent == null) {
            throw new IOException("Archive entry thiếu parent");
        }
        createDirectoriesBounded(
            root,
            parent,
            createdDirectories,
            limits.maxDirectories()
        );

        long entryBytes = 0;

        try (OutputStream output = Files.newOutputStream(
                target,
                StandardOpenOption.CREATE_NEW,
                StandardOpenOption.WRITE)) {

            while (true) {
                int count = zip.read(buffer);
                if (count < 0) {
                    break;
                }
                if (count == 0) {
                    continue;
                }

                if (count > limits.maxEntryBytes() - entryBytes
                        || count > limits.maxExpandedBytes() - expandedTotal) {
                    throw new SizeLimitExceededException(
                        "Archive vượt giới hạn giải nén"
                    );
                }

                output.write(buffer, 0, count);
                entryBytes += count;
                expandedTotal += count;
            }
        }

        zip.closeEntry();
    }

    return expandedTotal;
}
~~~

Đây là ví dụ giới hạn byte và đường dẫn cơ bản. Trong production, staging root phải được tạo mới với quyền truy cập riêng và không cho người dùng khác ghi vào. Cần kiểm tra entry type theo định dạng ZIP mà ứng dụng hỗ trợ; ZIP có thể chứa Unix symlink hoặc metadata đặc biệt. Nếu parser không thể xác định loại entry một cách tin cậy, chỉ chấp nhận regular file và directory theo format đã allowlist, hoặc dùng thư viện có thể đọc external attributes để từ chối link.

### Compression ratio chỉ là tín hiệu phụ

Có thể từ chối archive có tỷ lệ nén bất thường nếu compressed size và expanded size được xác minh. Nhưng ratio không thay thế giới hạn tuyệt đối: archive có thể có ratio thấp nhưng tổng kích thước rất lớn; hoặc metadata size bị thiếu/sai. Giới hạn expanded bytes thực tế và entry count là bắt buộc.

Không tự động giải nén archive lồng nhau không giới hạn. Nếu nghiệp vụ cho phép, mỗi tầng phải giảm budget còn lại của operation; tổng byte và số entry phải tính xuyên suốt toàn bộ cây archive, không reset quota ở mỗi archive con.

## 8. Bảo vệ đường dẫn và thư mục staging

Giới hạn tài nguyên không có tác dụng nếu archive được phép ghi ra ngoài store hoặc ghi đè file đang tồn tại. Tên entry là dữ liệu không tin cậy; không ghép trực tiếp vào root bằng chuỗi.

Quy tắc cơ bản:

- Chỉ nhận relative path.
- Từ chối thành phần .., đường dẫn tuyệt đối, drive prefix và UNC path.
- Từ chối dấu phân cách không thuộc format đã định nghĩa; với ZIP, nên dùng dấu / trong entry name.
- Chuẩn hóa path rồi xác minh target vẫn nằm dưới staging root.
- Dùng staging root mới, riêng tư, không cho user khác tạo symlink hoặc thay file bên trong.
- Dùng CREATE_NEW để không ghi đè object đã có.
- Từ chối duplicate path và xung đột kiểu file/directory.
- Không tạo symlink hoặc hard link từ archive trừ khi format và use case có protocol riêng.

Kiểm tra normalize/startsWith ngăn path traversal dạng ../outside, nhưng không tự chống symlink race. Nếu staging root nằm trong thư mục mà attacker có quyền ghi, attacker có thể thay một parent directory bằng symlink sau bước kiểm tra. Vì vậy quyền filesystem và private staging directory là một phần của cơ chế bảo vệ.

### Staging rồi mới publish

Không giải nén hoặc giải mã thẳng vào thư mục live. Tạo staging directory bên trong cùng filesystem với destination, xử lý toàn bộ file ở đó, kiểm tra số lượng, tổng byte, checksum và cấu trúc, sau đó mới publish bằng một thao tác atomic phù hợp.

~~~text
incoming stream
      |
      v
private staging/
      |
      +--> bounded copy / bounded extraction
      |
      +--> validate paths, counts, sizes, checksums
      |
      v
verified staging generation
      |
      v
atomic publish / generation pointer
      |
      v
live store
~~~

Nếu một entry vượt quota hoặc có path không hợp lệ, xóa staging tree và giữ nguyên live store. Nếu publish atomic directory rename không được filesystem hỗ trợ hoặc directory đích đã tồn tại, dùng generation directory bất biến và cập nhật current pointer theo protocol đã thiết kế. Không giả định atomic move có cùng semantics trên mọi provider hoặc filesystem.

### Dọn staging an toàn

Staging file có thể còn lại sau crash. Đặt tên riêng, lưu operation ID và thời điểm tạo trong metadata, rồi chạy cleanup job có giới hạn. Cleanup chỉ xóa staging thuộc operation đã hết lease hoặc đã bị đánh dấu thất bại; không xóa file chỉ vì tên trông giống tạm thời.

Cleanup cũng phải có budget: giới hạn số entry xóa mỗi lượt, số byte và thời gian chạy. Không để một cleanup job duyệt vô hạn một cây thư mục đã bị làm phình.

## 9. Giới hạn tài nguyên giải mã

Một encrypted envelope thường chứa:

- Format version và algorithm identifier.
- KDF identifier và KDF parameters.
- Salt.
- Nonce hoặc IV.
- Ciphertext length.
- Ciphertext và authentication tag.

Tất cả metadata này có thể bị sửa nếu envelope đến từ nguồn không tin cậy. Không cấp phát hoặc chạy KDF chỉ vì header yêu cầu.

Trước khi dẫn xuất khóa:

1. Kiểm tra magic và version bằng parser có giới hạn header.
2. Allowlist thuật toán và KDF được hỗ trợ.
3. Kiểm tra độ dài salt, nonce, tag và ciphertext.
4. Kiểm tra iterations, memory cost, parallelism và key length trong khoảng policy.
5. Kiểm tra tổng chiều dài envelope không overflow và không vượt maxEncryptedBytes.
6. Giới hạn password length trước khi tạo PBEKeySpec.
7. Giới hạn số tác vụ KDF đang chạy.

Ví dụ policy cho AES-GCM có thể yêu cầu nonce 12 byte và tag 128 bit; salt cho PBKDF2 có thể tối thiểu 16 byte. Đây là quy tắc của format do ứng dụng định nghĩa, không phải tự suy ra từ độ dài bất kỳ trong file.

### Không để metadata chọn chi phí KDF tùy ý

Nếu header yêu cầu hàng tỷ PBKDF2 iterations, ứng dụng có thể bị chiếm CPU trước khi xác minh được authentication tag. Nếu dùng KDF có memory cost như Argon2id, một header có thể yêu cầu nhiều gigabyte RAM.

Vì vậy:

- Allowlist KDF và phiên bản.
- Đặt min/max iterations hoặc memory cost trên server.
- Giới hạn parallelism và tổng memory cost của các tác vụ đồng thời.
- Từ chối tham số vượt hard ceiling trước khi chạy KDF.
- Không tự động hạ cost xuống mức thấp hơn rồi tiếp tục giải mã; điều đó có thể thay đổi ý nghĩa bảo mật của envelope.
- Gắn policy/version vào format để nâng cấp có kiểm soát.

Khi cần tương thích dữ liệu cũ, dùng migration policy được phê duyệt và hard ceiling vẫn phải được giữ. Không để file tự quyết định tài nguyên tối đa mà process được phép tiêu thụ.

## 10. Dẫn xuất khóa có giới hạn và kiểm soát concurrency

PBKDF2 tiêu thụ CPU theo số vòng lặp. Argon2id tiêu thụ cả CPU và RAM theo memory cost, iteration count và parallelism. Dù KDF nào, nhiều request đồng thời cũng có thể làm cạn tài nguyên.

### Ví dụ giới hạn PBKDF2 iterations và số tác vụ đồng thời

~~~java
import java.security.GeneralSecurityException;
import java.util.Arrays;
import java.util.concurrent.Semaphore;
import javax.crypto.SecretKey;
import javax.crypto.SecretKeyFactory;
import javax.crypto.spec.PBEKeySpec;
import javax.crypto.spec.SecretKeySpec;

static SecretKey deriveAesKey(
        char[] password,
        byte[] salt,
        int iterations,
        int minIterations,
        int maxIterations,
        int maxPasswordChars,
        Semaphore kdfSlots) throws GeneralSecurityException {

    if (password == null
            || password.length == 0
            || password.length > maxPasswordChars) {
        throw new IllegalArgumentException("Password length không hợp lệ");
    }

    if (salt == null || salt.length < 16 || salt.length > 32) {
        throw new IllegalArgumentException("Salt length không hợp lệ");
    }

    if (iterations < minIterations || iterations > maxIterations) {
        throw new IllegalArgumentException("KDF cost ngoài policy");
    }

    if (!kdfSlots.tryAcquire()) {
        throw new IllegalStateException("KDF capacity đang bận");
    }

    PBEKeySpec spec = null;
    byte[] keyBytes = null;

    try {
        spec = new PBEKeySpec(password, salt, iterations, 256);

        SecretKeyFactory factory =
            SecretKeyFactory.getInstance("PBKDF2WithHmacSHA256");

        keyBytes = factory.generateSecret(spec).getEncoded();
        return new SecretKeySpec(keyBytes, "AES");
    } finally {
        if (spec != null) {
            spec.clearPassword();
        }
        if (keyBytes != null) {
            Arrays.fill(keyBytes, (byte) 0);
        }
        kdfSlots.release();
    }
}
~~~

Trong ví dụ, semaphore được cấu hình bằng số slot cố định và không có hàng đợi tác vụ vô hạn. Ứng dụng thực tế nên dùng bounded executor hoặc admission control trước khi đưa request vào hàng đợi. Nếu caller bị từ chối vì capacity bận, trả lỗi retryable phù hợp và không bắt đầu KDF.

Ví dụ dùng PBKDF2 với key length cố định 256 bit. Không nhận key length tùy ý từ file. Hàm trên giả định caller quản lý vòng đời password char array; nếu hàm sở hữu bản sao password, hãy xóa bản sao trong finally sau khi sử dụng. SecretKeySpec tạo bản sao key bytes, nhưng không thể bảo đảm mọi bản sao bí mật trong provider/JVM đều bị xóa ngay.

### Với Argon2id hoặc KDF có memory cost

Dùng thư viện mật mã được duy trì và đã được kiểm tra, không tự viết Argon2. Kiểm tra memory cost, iterations và parallelism trước khi gọi thư viện. Tính tổng bộ nhớ dự kiến:

\[
totalKdfMemory \leq maxConcurrentKdf \times memoryCostPerKdf
\]

Không cho phép mỗi request tự chọn memoryCostPerKdf mà không qua policy. Dùng semaphore hoặc resource scheduler có trọng số theo memory cost; một slot không đủ nếu mỗi tác vụ có mức tiêu thụ RAM khác nhau.

## 11. Giải mã theo stream và chỉ publish sau khi xác thực

Giới hạn plaintext phải được áp dụng lên byte đầu ra thực tế, không dựa vào kích thước ciphertext. Với dữ liệu nén hoặc mã hóa, kích thước đầu ra không nhất thiết bằng kích thước đầu vào.

Với AES-GCM, authentication tag chỉ được xác minh khi hoàn tất thao tác giải mã. Một số byte plaintext có thể được trả ra từ các lần gọi Cipher.update trước khi tag được kiểm tra. Vì vậy:

- Ghi plaintext tạm vào file staging riêng tư.
- Không cho reader hoặc người dùng khác truy cập file này.
- Giới hạn cả ciphertext bytes lẫn plaintext bytes.
- Gọi Cipher.doFinal để xác minh authentication tag.
- Chỉ sau khi doFinal thành công mới đóng file, kiểm tra nội dung và publish.
- Nếu tag sai hoặc vượt quota, xóa file staging.

### Ví dụ giải mã AES-GCM có giới hạn

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.security.GeneralSecurityException;
import javax.crypto.Cipher;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;

static long writePlaintextChunk(
        OutputStream output,
        byte[] plaintext,
        long currentBytes,
        long maxPlaintextBytes) throws IOException {

    if (plaintext == null || plaintext.length == 0) {
        return currentBytes;
    }

    if (currentBytes < 0
            || maxPlaintextBytes < 0
            || plaintext.length > maxPlaintextBytes - currentBytes) {
        throw new SizeLimitExceededException(
            "Plaintext vượt giới hạn"
        );
    }

    output.write(plaintext);
    return currentBytes + plaintext.length;
}

static long decryptGcmBounded(
        InputStream ciphertext,
        OutputStream stagingPlaintext,
        SecretKey key,
        byte[] nonce,
        byte[] authenticatedHeader,
        long maxCiphertextBytes,
        long maxPlaintextBytes)
        throws IOException, GeneralSecurityException {

    if (key == null
            || nonce == null
            || nonce.length != 12
            || authenticatedHeader == null
            || authenticatedHeader.length > 4096) {
        throw new IOException("Tham số AES-GCM không hợp lệ");
    }
    if (maxCiphertextBytes < 16 || maxPlaintextBytes < 0) {
        throw new IOException("Giới hạn giải mã không hợp lệ");
    }

    Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
    cipher.init(
        Cipher.DECRYPT_MODE,
        key,
        new GCMParameterSpec(128, nonce)
    );
    cipher.updateAAD(authenticatedHeader);

    byte[] inputBuffer = new byte[16 * 1024];
    long ciphertextBytes = 0;
    long plaintextBytes = 0;

    while (true) {
        int count = ciphertext.read(inputBuffer);

        if (count < 0) {
            break;
        }
        if (count == 0) {
            int oneByte = ciphertext.read();
            if (oneByte < 0) {
                break;
            }
            inputBuffer[0] = (byte) oneByte;
            count = 1;
        }

        if (count > maxCiphertextBytes - ciphertextBytes) {
            throw new SizeLimitExceededException(
                "Ciphertext vượt giới hạn"
            );
        }
        ciphertextBytes += count;

        byte[] plaintext = cipher.update(inputBuffer, 0, count);
        plaintextBytes = writePlaintextChunk(
            stagingPlaintext,
            plaintext,
            plaintextBytes,
            maxPlaintextBytes
        );
    }

    if (ciphertextBytes < 16) {
        throw new IOException("Ciphertext thiếu authentication tag");
    }

    // doFinal xác minh GCM tag. Chỉ sau khi thành công mới được publish staging.
    byte[] finalPlaintext = cipher.doFinal();
    plaintextBytes = writePlaintextChunk(
        stagingPlaintext,
        finalPlaintext,
        plaintextBytes,
        maxPlaintextBytes
    );

    return plaintextBytes;
}
~~~

Hàm nhận một stream chỉ chứa ciphertext và authentication tag; header đã được parse riêng. Caller cần giới hạn stream đúng chiều dài ciphertext được khai báo trong envelope, sau đó kiểm tra envelope không có trailing bytes ngoài format. Header raw đã được xác thực bằng AAD, nhờ vậy version, KDF parameters và nonce không thể bị sửa mà không làm tag thất bại.

Plaintext do Cipher.update tạo ra trước doFinal vẫn là dữ liệu chưa được xác thực. Nó chỉ được ghi vào staging riêng tư và phải bị xóa nếu doFinal ném AEADBadTagException hoặc bất kỳ lỗi nào khác. Không trả path staging cho caller và không mở file này qua API đọc thông thường.

### Publish file plaintext sau khi doFinal thành công

~~~java
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;
import java.security.GeneralSecurityException;
import javax.crypto.SecretKey;

static void decryptToPublishedFile(
        InputStream ciphertextPayload,
        Path privateStagingDirectory,
        Path destination,
        SecretKey key,
        byte[] nonce,
        byte[] header,
        long maxCiphertextBytes,
        long maxPlaintextBytes)
        throws IOException, GeneralSecurityException {

    Path staging = Files.createTempFile(
        privateStagingDirectory,
        ".decrypt-",
        ".part"
    );

    boolean published = false;

    try {
        try (InputStream input = ciphertextPayload;
             OutputStream output = Files.newOutputStream(
                 staging,
                 StandardOpenOption.WRITE,
                 StandardOpenOption.TRUNCATE_EXISTING)) {

            decryptGcmBounded(
                input,
                output,
                key,
                nonce,
                header,
                maxCiphertextBytes,
                maxPlaintextBytes
            );
        }

        // Xác thực tag đã thành công và output đã được đóng.
        validatePlaintextFile(staging);

        Files.move(
            staging,
            destination,
            StandardCopyOption.ATOMIC_MOVE
        );
        published = true;
    } finally {
        if (!published) {
            Files.deleteIfExists(staging);
        }
    }
}

static void validatePlaintextFile(Path path) throws IOException {
    // Kiểm tra format, checksum hoặc schema theo ứng dụng.
}
~~~

Ví dụ giả định destination là tên duy nhất do ứng dụng tạo và nằm trên cùng filesystem với staging. Nếu atomic move không được hỗ trợ, phải có publish protocol thay thế; không âm thầm copy vào live path rồi coi đó là atomic. Trong production, kiểm tra size cuối cùng và force dữ liệu/metadata theo durability protocol trước khi publish.

Tham số ciphertextPayload của ví dụ publish phải là stream chỉ chứa ciphertext và tag sau khi parser đã đọc/kiểm tra header. Không truyền toàn bộ envelope vào hàm này; parser phải xác minh declared ciphertext length nằm trong hard limit và không còn trailing bytes ngoài format.

### Không dùng CipherInputStream như ranh giới publish

CipherInputStream có thể phù hợp cho stream giải mã đơn giản, nhưng với AEAD cần hiểu rõ lỗi xác thực được báo khi đọc tới cuối hoặc khi đóng stream và cách lỗi được bọc trong IOException. Dù dùng API nào, tuyệt đối không công bố plaintext trước khi xác minh tag hoàn tất. Dùng Cipher.update/doFinal tường minh giúp đặt giới hạn byte và ranh giới xác thực dễ kiểm soát hơn.

## 12. Bảo vệ metadata mã hóa và chống downgrade

Header mã hóa là một phần của protocol, không phải nơi để client tự do chọn thuật toán hoặc resource cost.

Một envelope versioned nên có cấu trúc cố định hoặc có length prefix được kiểm tra:

~~~text
magic
formatVersion
cipherSuiteId
kdfId
kdfParameters
saltLength + salt
nonceLength + nonce
ciphertextLength
ciphertext + authenticationTag
~~~

Parser cần đọc header bằng buffer nhỏ có giới hạn. Với từng length:

1. Xác minh length không âm.
2. Xác minh length nằm trong min/max của format.
3. Xác minh phép cộng tổng chiều dài không overflow.
4. Xác minh tổng envelope không vượt maxEncryptedBytes.
5. Chỉ sau đó mới cấp phát buffer hoặc đọc payload.

Không chấp nhận algorithm identifier lạ rồi fallback sang cipher yếu hơn. Nếu version không được hỗ trợ, từ chối rõ ràng. Khi nâng cấp cipher hoặc KDF, dùng migration có chủ đích thay vì fallback tự động.

### Xác thực header bằng AAD

Với AEAD như AES-GCM, đưa raw header quan trọng vào Additional Authenticated Data trước khi xử lý ciphertext. Những trường nên được ràng buộc gồm:

- Format version và cipher suite.
- KDF identifier và KDF parameters.
- Salt và nonce.
- Object ID hoặc tenant ID nếu protocol cần ràng buộc dữ liệu vào danh tính object.

AAD không được mã hóa, nhưng tag bảo vệ tính toàn vẹn của nó. Vẫn phải kiểm tra giới hạn của header trước khi chạy KDF; AAD chỉ được xác minh sau khi đã dẫn xuất key và hoàn tất xác thực tag, nên không ngăn được chi phí KDF quá lớn nếu policy không chặn trước.

### Nonce và key scope

Với AES-GCM, nonce không được lặp lại dưới cùng một key. Ở phía tạo envelope, dùng nonce ngẫu nhiên đủ dài hoặc counter/generation protocol có bảo đảm uniqueness. Phía giải mã cần kiểm tra đúng độ dài nonce và không tự sửa nonce sai format. Quản lý key rotation và key version rõ ràng để dữ liệu cũ có thể được giải mã theo policy được phép.

## 13. Giới hạn concurrency, queue và thời gian xử lý

Một request riêng lẻ có thể nằm trong giới hạn nhưng nhiều request đồng thời vẫn làm cạn máy. Hãy giới hạn đồng thời theo loại công việc, vì đọc file, giải nén, KDF và ghi staging có profile tài nguyên khác nhau.

| Công việc | Tài nguyên chính | Cách giới hạn |
|---|---|---|
| Upload/copy | Network, disk bandwidth, staging bytes | Bounded stream, quota, concurrent upload cap |
| Archive extraction | CPU, disk, entry count | Expanded-byte budget, entry cap, bounded worker pool |
| PBKDF2 | CPU | Semaphore hoặc worker pool riêng |
| Argon2id | RAM và CPU | Weighted memory semaphore và concurrency cap |
| File scan | File descriptors, I/O, page cache | Giới hạn reader đồng thời và buffer |
| Cleanup | Metadata I/O, disk bandwidth | Batch size, deadline, low-priority queue |

Không dùng cached thread pool hoặc queue không giới hạn cho tác vụ giải nén/giải mã. Một lượng lớn request có thể tạo hàng nghìn thread hoặc hàng đợi object chờ chiếm RAM. Khi hết capacity, từ chối sớm hoặc trả trạng thái retryable; không nhận request rồi giữ tài nguyên vô hạn.

### Deadline và cancellation

Đặt deadline cho toàn operation, không chỉ cho bước đọc network. Kiểm tra cancellation giữa các chunk và trước khi bắt đầu bước tốn CPU tiếp theo. Với KDF đang chạy, interruption không phải lúc nào cũng dừng ngay phép tính của provider; semaphore vẫn phải được release trong finally và scheduler cần giới hạn số tác vụ thực sự đang chạy.

Không chỉ dựa vào timeout do client gửi. Server tự đặt deadline tối đa và giới hạn tổng CPU/disk work cho operation. Nếu thao tác không thể dừng an toàn giữa chừng, để nó hoàn tất vào staging rồi xóa staging khi deadline bị vượt; không publish kết quả trễ.

## 14. Giới hạn tài nguyên khi restore và backup

Backup thường được coi là dữ liệu đáng tin cậy, nhưng file có thể bị hỏng, bị thay đổi hoặc đến từ môi trường có policy khác. Restore cần áp dụng lại giới hạn như import.

Trước và trong restore:

- Xác minh manifest version, store ID và checksum.
- Giới hạn số file, số directory và tổng byte.
- Giới hạn kích thước từng file.
- Không follow symbolic link hoặc special file không được hỗ trợ.
- Xác minh path nằm trong restore staging root.
- Giới hạn archive expansion nếu backup được đóng gói.
- Giới hạn chi phí giải mã và plaintext.
- Kiểm tra schema, record length và index sau khi đọc.
- Chỉ publish generation sau khi toàn bộ restore validation thành công.

Không cho manifest khai báo số file hoặc dung lượng lớn rồi cấp phát danh sách/array tương ứng ngay lập tức. Đọc từng entry, xác minh count trước khi thêm, và dừng ở hard cap.

### Backup nhiều thế hệ

Giữ quota riêng cho backup và dữ liệu live. Một backup mới không được phép lấp đầy toàn bộ disk khiến ứng dụng không thể ghi transaction hoặc log. Có thể áp dụng retention theo số generation, tuổi dữ liệu và tổng byte, nhưng cleanup phải đảm bảo luôn giữ đủ recovery point theo policy.

Nếu backup được mã hóa, giới hạn KDF/giải mã theo cùng quy tắc như dữ liệu nhập từ người dùng. Không tăng giới hạn chỉ vì nguồn được gọi là backup.

## 15. Giám sát quota và phát hiện bất thường

Giới hạn chỉ hữu ích khi hệ thống quan sát được mức sử dụng thực tế. Theo dõi theo tenant, operation type và resource class; tránh chỉ ghi một con số tổng của toàn service.

Các metric hữu ích:

| Metric | Ý nghĩa |
|---|---|
| stored_bytes / stored_files | Dung lượng và số file đang được tính quota |
| reserved_bytes / reserved_files | Tài nguyên đang giữ chỗ cho operation chưa hoàn tất |
| staging_bytes / staging_files | Dữ liệu tạm chưa publish |
| upload_bytes_rejected | Số lần upload vượt maxFileBytes hoặc maxImportBytes |
| archive_entries_rejected | Archive vượt entry count hoặc depth |
| expanded_bytes | Tổng byte giải nén thực tế |
| plaintext_bytes | Tổng byte plaintext tạo ra |
| kdf_active / kdf_rejected | Số KDF đang chạy và số request bị admission control từ chối |
| kdf_duration | Thời gian dẫn xuất khóa |
| decrypt_auth_failures | Số lần xác thực tag thất bại |
| cleanup_backlog | Số staging object đang chờ dọn |

Đặt cảnh báo khi quota toàn hệ thống gần đầy, staging tăng bất thường, KDF queue liên tục bão hòa hoặc một tenant tạo số lượng file bất thường.

### Log có kiểm soát

Log operation ID, tenant ID nội bộ, resource budget, byte count, số entry và lý do từ chối. Không log password, key bytes, plaintext, ciphertext đầy đủ hoặc nội dung file. Tránh ghi tên file do user cung cấp trực tiếp nếu có thể chứa dữ liệu nhạy cảm hoặc ký tự điều khiển; dùng object ID và tên đã encode/escape.

Phân biệt lỗi quota, lỗi format, lỗi authentication và lỗi I/O trong log nội bộ. Với API bên ngoài, thông báo có thể được chuẩn hóa để không tiết lộ chi tiết giúp dò password hoặc xác định chính xác trạng thái của một object nhạy cảm.

## 16. Kiểm thử giới hạn và tình huống lạm dụng

Test phải bao phủ cả trường hợp ngay dưới, đúng bằng và vượt giới hạn. Một test chỉ kiểm tra file nhỏ hợp lệ không chứng minh bounded stream hoạt động.

### Ma trận kiểm thử

| Kịch bản | Kết quả mong đợi |
|---|---|
| Stream ngắn hơn maxBytes | Copy hoàn tất và trả đúng byte count |
| Stream đúng maxBytes | Copy hoàn tất sau khi xác minh EOF |
| Stream lớn hơn maxBytes một byte | Từ chối và caller xóa staging |
| maxBytes bằng 0, stream rỗng | Thành công với 0 byte |
| maxBytes bằng 0, stream có dữ liệu | Từ chối |
| Kích thước khai báo nhỏ nhưng stream dài | Bounded stream vẫn từ chối |
| Nhiều file rỗng vượt maxFiles | Dừng trước khi tạo file tiếp theo |
| Directory depth bằng maxDepth | Chấp nhận theo policy |
| Directory depth lớn hơn maxDepth | Từ chối |
| Archive có duplicate path | Từ chối, không ghi đè |
| Archive path traversal | Từ chối, không tạo file ngoài staging |
| Archive có entry rất lớn | Dừng khi byte thực vượt maxEntryBytes |
| Tổng expanded bytes vượt quota | Dừng và xóa staging |
| Archive có hàng nghìn entry rỗng | Dừng theo maxEntries |
| Header KDF có iterations vượt max | Từ chối trước khi chạy KDF |
| KDF slots đã đầy | Từ chối hoặc retry, không thêm queue vô hạn |
| Ciphertext thiếu GCM tag | Giải mã thất bại |
| GCM tag sai | Không publish plaintext |
| Plaintext vượt maxPlaintextBytes | Dừng, xóa staging |
| Crash giữa import | Live store không có object nửa hoàn tất; staging được reconcile |
| Restore backup vượt quota | Dừng trước khi publish generation |

### Test boundary cho bounded copy

Với maxBytes = 100:

- Stream 99 byte phải trả 99.
- Stream 100 byte phải trả 100.
- Stream 101 byte phải ném SizeLimitExceededException.
- Output trong trường hợp 101 byte có thể đã chứa 100 byte; test phải xác minh caller xóa staging.

Không chỉ assert exception. Hãy kiểm tra quota reservation được release, staging file bị xóa và live destination không thay đổi.

### Test concurrency và quota race

Chạy nhiều thread cùng reserve gần hết quota. Tổng committed + reserved không được vượt maxBytes hoặc maxFiles. Với nhiều process, test bằng process riêng để xác minh ledger/lock thực sự phối hợp giữa process; test nhiều thread trong một JVM không đủ.

### Test KDF và decrypt

Dùng fixture hợp lệ và fixture bị sửa ở từng trường:

- KDF identifier không được hỗ trợ.
- Iterations dưới min hoặc trên max.
- Salt/nonce length sai.
- Ciphertext length overflow hoặc vượt max.
- Authentication tag bị sửa.
- Header AAD bị sửa.
- Plaintext lớn hơn max.
- Nhiều yêu cầu cùng lúc vượt KDF concurrency.

Đo thời gian và mức tài nguyên ở ngưỡng max đã cấu hình để xác nhận policy không làm service mất khả năng phục vụ request bình thường.

## 17. Quy trình xử lý một import an toàn

Một import có thể kết hợp upload, archive, decrypt và lưu file. Hãy dùng một operation budget xuyên suốt pipeline, không reset giới hạn ở từng bước.

~~~mermaid
flowchart TD
    A["Nhận request và áp policy server"] --> B["Admission control và reserve quota"]
    B --> C["Bounded read ciphertext/archive"]
    C --> D["Validate envelope và archive header"]
    D --> E["Validate KDF cost và acquire KDF slot"]
    E --> F["Decrypt vào private staging"]
    F --> G["Verify authentication tag"]
    G --> H["Extract với file/entry/expanded-byte caps"]
    H --> I["Validate paths, counts, sizes, checksums"]
    I --> J{"Mọi giới hạn đều đạt?"}
    J -->|No| K["Xóa staging và release reservation"]
    J -->|Yes| L["Force và publish generation"]
    L --> M["Commit quota theo số liệu thực tế"]
    M --> N["Release worker và KDF slot"]
~~~

Thứ tự thực tế có thể khác tùy format. Ví dụ archive có thể được giải nén trước khi giải mã nếu format mã hóa từng entry riêng. Nhưng bất kể thứ tự nào, tất cả bước phải chia sẻ cùng operation budget: ciphertext, expanded bytes, plaintext, file count, temporary storage và thời gian.

Nếu decrypt thành công nhưng extraction thất bại, không để plaintext archive tồn tại ở vùng live. Nếu extraction thành công nhưng quota commit thất bại, rollback generation hoặc giữ staging để reconciliation; không publish dữ liệu mà ledger không thể ghi nhận.

### Commit quota cùng publish

Publish file và cập nhật quota ledger là hai thay đổi có liên quan. Nếu một thay đổi thành công còn thay đổi kia thất bại, trạng thái có thể lệch. Dùng một transaction manager, writer service hoặc manifest generation có thể phục hồi để liên kết chúng.

Một cách thiết kế là manifest generation ghi tổng bytes, file count và operation ID. Sau crash, reconciliation đọc manifest đã publish để cập nhật ledger, hoặc rollback generation chưa commit. Không chỉ tăng một counter trong RAM rồi giả định nó bền vững.

## 18. Những lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Tin Content-Length hoặc file metadata | Input thực tế có thể lớn hơn | Đếm byte trong stream |
| Chỉ giới hạn tổng byte | Quá nhiều file rỗng vẫn làm cạn inode | Giới hạn file count và directory depth |
| Cấp phát buffer từ length trong header | Memory exhaustion hoặc overflow | Validate length trước, stream theo chunk |
| Kiểm tra Files.size một lần rồi copy | TOCTOU hoặc file thay đổi | Bounded read và private staging |
| Dùng Files.walk rồi gom toàn bộ path | Bộ nhớ tăng theo số entry | DirectoryStream và dừng ngay khi vượt cap |
| Follow symlink khi scan quota | Đọc hoặc đếm ngoài root, vòng lặp | NOFOLLOW_LINKS và staging riêng |
| Check quota rồi mới ghi mà không reserve | Concurrent writers vượt quota | Reservation/transaction |
| Chỉ giới hạn compressed archive size | Decompression bomb | Giới hạn expanded bytes và entry count |
| Tin ZipEntry.getSize | Metadata có thể thiếu hoặc sai | Đếm byte giải nén thực tế |
| Không giới hạn archive path depth | Tạo cây thư mục quá sâu | Max depth và name length |
| Ghi archive thẳng vào live store | Lỗi giữa chừng để lại dữ liệu dở | Staging rồi validate/publish |
| Cho KDF parameters từ file tùy ý | CPU/RAM exhaustion | Allowlist và hard ceiling |
| Chạy KDF trên thread pool vô hạn | Queue/thread exhaustion | Admission control và bounded executor |
| Giải mã plaintext thẳng vào destination | Tag sai vẫn có thể để lại plaintext | Staging; publish sau doFinal |
| Xem force là transaction | Data và metadata có thể lệch | WAL/manifest và publish protocol |
| Chỉ giới hạn per-request | Nhiều request đồng thời vẫn cạn disk | Per-tenant và global budget |
| Bỏ qua staging sau crash | Disk dần đầy | Lease, reconciliation và bounded cleanup |
| Không áp dụng quota khi restore | Backup có thể làm đầy store | Áp cùng limits cho restore |

## 19. Nguyên tắc cần nhớ

- Mọi dữ liệu từ upload, archive, encrypted envelope, manifest và backup đều phải được kiểm tra như input không tin cậy.
- Đặt hard limit cho byte, file count, directory depth, entry count, plaintext và KDF cost.
- Dùng long cho byte count và so sánh trước khi cộng để tránh overflow.
- Kiểm tra kích thước khai báo để từ chối sớm, nhưng vẫn đếm byte thực tế trong stream.
- Không cấp phát mảng trực tiếp từ length trong file header.
- Giới hạn số file độc lập với tổng dung lượng.
- Không follow symbolic link khi duyệt dữ liệu không tin cậy.
- Dùng reservation để ngăn nhiều writer cùng vượt quota.
- Archive cần max entry, max file, max entry bytes, max expanded bytes và max depth.
- Compression ratio chỉ là tín hiệu phụ; expanded-byte cap là bắt buộc.
- Giải nén và giải mã vào private staging; chỉ publish sau khi validation thành công.
- Allowlist cipher/KDF và giới hạn iterations, memory cost, parallelism, key length.
- Giới hạn KDF concurrency và dùng bounded worker queue.
- Với AEAD, chỉ công bố plaintext sau khi doFinal xác minh tag.
- Áp dụng cùng resource policy cho import, restore và backup.
- Theo dõi used/reserved/staging bytes và số file theo tenant lẫn toàn hệ thống.
- Cleanup staging cũng phải có budget và khả năng phục hồi sau crash.
- Kiểm thử ngưỡng dưới, bằng, vượt, concurrency race, archive bomb và tag sai.

## Bài tập tự kiểm tra

1. Vì sao giới hạn tổng byte không ngăn được inode exhaustion?
2. Vì sao Content-Length và Files.size không đủ để bảo vệ một stream?
3. Làm thế nào để bounded copy phát hiện stream dài hơn maxBytes đúng một byte?
4. Vì sao phải kiểm tra overflow trước khi cộng byte count?
5. Reservation giải quyết race condition giữa hai writer như thế nào?
6. Vì sao quota per-request cần kết hợp quota per-tenant và global?
7. Những giới hạn nào cần áp dụng khi giải nén ZIP?
8. Vì sao ZipEntry.getSize không được dùng làm số liệu duy nhất?
9. Compression ratio có thể giúp phát hiện điều gì và không thể thay thế giới hạn nào?
10. Vì sao normalize/startsWith không tự chống symlink race?
11. Vì sao staging directory cần quyền truy cập riêng?
12. Vì sao KDF iterations và memory cost phải được giới hạn trước khi chạy?
13. Semaphore giúp giới hạn KDF concurrency ra sao?
14. Vì sao Cipher.update có thể tạo plaintext trước khi GCM tag được xác minh?
15. Khi nào được phép publish plaintext sau giải mã AEAD?
16. Vì sao restore backup phải chịu cùng quota như import?
17. Cần reconcile những trạng thái nào sau khi process crash giữa publish và quota commit?
18. Những metric nào giúp phát hiện một tenant đang làm cạn tài nguyên?

Một file store an toàn phải giới hạn được chi phí thực tế của mỗi thao tác và tổng chi phí của các thao tác đồng thời. Hãy đếm byte khi stream, đếm file khi tạo, kiểm tra KDF trước khi chạy, giữ dữ liệu chưa xác thực trong staging và chỉ publish khi toàn bộ operation đã vượt qua policy. Khi quota và trạng thái publish được liên kết bằng transaction hoặc reconciliation protocol, hệ thống có thể từ chối dữ liệu vượt ngưỡng mà vẫn giữ store nhất quán.
