# Sử dụng khóa đọc ghi theo phạm vi dữ liệu

Trong một ứng dụng Java lưu dữ liệu bằng tệp, nhiều luồng có thể cùng đọc một bản ghi hoặc cùng cập nhật bản ghi đó. Nếu mọi thao tác chạy mà không có quy tắc phối hợp, một reader có thể đọc đúng lúc writer đang thay thế tệp, hoặc hai writer có thể cùng đọc một phiên bản cũ rồi ghi đè thay đổi của nhau.

Khóa đọc ghi cho phép nhiều reader truy cập cùng một phạm vi dữ liệu đồng thời, trong khi writer cần quyền độc quyền. Khi chọn phạm vi khóa phù hợp, ứng dụng có thể giữ tính nhất quán của từng bản ghi mà vẫn cho phép các bản ghi độc lập được xử lý song song.

Bài học thuộc phạm vi **DATA_PERSISTENCE_FILE_PERSISTENCE**: thiết kế lưu trữ dữ liệu bền vững bằng tệp trong Java qua **Path**, **Files**, định dạng bản ghi và tổ chức thư mục. Khóa đọc ghi là cơ chế đồng bộ trong một tiến trình JVM; nó giúp phối hợp các thread cùng truy cập dữ liệu, nhưng không tự thay thế khóa liên tiến trình, ghi nguyên tử, kiểm soát toàn vẹn hay đồng bộ dữ liệu xuống thiết bị.

Các ví dụ dùng một số API có từ Java 11 trở lên, chẳng hạn **Files.readString** và **Files.writeString**.

## 1. Vấn đề khi nhiều luồng cùng truy cập tệp

Giả sử tệp account-1001.dat chứa số dư và revision của một tài khoản. Hai luồng cùng muốn cập nhật:

~~~text
Luồng A                         Luồng B
-------                         -------
Đọc số dư = 100
                                Đọc số dư = 100
Cộng 20
                                Trừ 10
Ghi số dư = 120
                                Ghi số dư = 90
~~~

Kết quả cuối là 90 hoặc 120 tùy thứ tự ghi. Giá trị đúng theo cả hai yêu cầu phải là 110. Đây là **lost update**: một cập nhật bị mất vì hai writer cùng dựa trên một trạng thái cũ.

Một tình huống khác xảy ra khi reader mở tệp trong lúc writer ghi trực tiếp:

~~~text
Writer                          Reader
------                          ------
Mở tệp với TRUNCATE_EXISTING
                                Đọc tệp rỗng
Ghi header mới
                                Đọc header nhưng payload chưa đủ
Ghi payload
Đóng tệp
~~~

Reader có thể nhìn thấy trạng thái trung gian hoặc nhận lỗi parse. Dùng tệp tạm và thay thế nguyên tử giúp giảm cửa sổ này; khóa đọc ghi giúp các thread trong cùng tiến trình tuân thủ một giao thức truy cập nhất quán.

Các thao tác như Files.readString, Files.writeString hay FileChannel.write không tự phối hợp với các lời gọi khác. Nếu nhiều thread cùng gọi chúng, ứng dụng phải thiết kế cơ chế đồng bộ ở tầng repository hoặc storage service.

## 2. ReadWriteLock là gì?

Java cung cấp interface **ReadWriteLock** trong java.util.concurrent.locks. Nó quản lý hai loại khóa:

- **Read lock:** cho phép nhiều thread cùng giữ khóa đọc tại một thời điểm, miễn là không có writer đang giữ khóa ghi.
- **Write lock:** chỉ một thread được giữ khóa ghi; trong lúc writer giữ khóa, các reader và writer khác phải chờ.

Lớp thường dùng là **ReentrantReadWriteLock**.

~~~java
import java.util.concurrent.locks.Lock;
import java.util.concurrent.locks.ReadWriteLock;
import java.util.concurrent.locks.ReentrantReadWriteLock;

ReadWriteLock lock = new ReentrantReadWriteLock();

Lock readLock = lock.readLock();
Lock writeLock = lock.writeLock();
~~~

Quy tắc phối hợp cơ bản:

| Trạng thái khóa | Reader mới | Writer mới |
|---|---|---|
| Không có ai giữ khóa | Có thể vào | Có thể vào |
| Một hoặc nhiều reader giữ read lock | Có thể vào cùng các reader khác | Phải chờ |
| Một writer giữ write lock | Phải chờ | Phải chờ |
| Writer đang chờ | Phụ thuộc chính sách fairness và trạng thái hiện tại | Phải chờ writer đang giữ khóa |

Read lock cho phép nhiều thread cùng đọc vì chúng không thay đổi dữ liệu được bảo vệ. Write lock độc quyền để một chuỗi cập nhật không bị xen kẽ với reader hoặc writer khác trong cùng phạm vi.

Khóa chỉ có tác dụng với các đoạn mã cùng sử dụng **chính instance khóa đó**. Nếu mỗi request tự tạo một ReentrantReadWriteLock mới, các request không phối hợp với nhau dù cùng truy cập một tệp.

## 3. Chọn phạm vi khóa theo dữ liệu

Phạm vi khóa xác định những thao tác nào phải chờ nhau. Với lưu trữ tệp, có thể chọn:

- **Một khóa toàn kho:** mọi thao tác đọc/ghi đều dùng chung một khóa. Dễ hiểu, nhưng một writer cập nhật một bản ghi có thể chặn reader của tất cả bản ghi khác.
- **Một khóa cho mỗi tệp hoặc bản ghi:** các thao tác trên cùng bản ghi phối hợp với nhau; bản ghi khác có thể chạy song song.
- **Một khóa cho mỗi nhóm hoặc shard:** các bản ghi cùng nhóm chia sẻ khóa. Số khóa ít hơn nhưng có thể phát sinh tranh chấp giữa các bản ghi độc lập.
- **Khóa theo dải byte:** hữu ích với định dạng tệp truy cập theo vị trí, nhưng việc xác định vùng chồng lấn và thứ tự lấy khóa phức tạp hơn.

Ví dụ, nếu mỗi tài khoản là một tệp riêng, khóa theo account ID thường là phạm vi hợp lý:

~~~text
Store
 |
 +-- account-1001.dat  <--> Lock 1001
 |
 +-- account-1002.dat  <--> Lock 1002
 |
 +-- account-1003.dat  <--> Lock 1003
~~~

Khi đó, hai reader của account-1001.dat có thể chạy đồng thời. Writer của account-1001.dat phải chờ các reader đang hoạt động và ngăn reader mới vào cho tới khi cập nhật xong. Reader của account-1002.dat vẫn có thể chạy nếu dùng một khóa khác.

Phạm vi khóa phải khớp với **đơn vị nhất quán nghiệp vụ**. Nếu một giao dịch cập nhật đồng thời hai bản ghi, chỉ khóa từng bản ghi riêng lẻ trong các khoảng thời gian rời rạc có thể không đủ. Khi đó cần khóa cả hai bản ghi theo một thứ tự ổn định hoặc dùng một khóa giao dịch bao trùm cả thao tác.

## 4. Read lock cho thao tác đọc

Một thao tác đọc nên giữ read lock trong toàn bộ khoảng thời gian nó cần quan sát dữ liệu nhất quán:

~~~java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.NoSuchFileException;
import java.nio.file.Path;
import java.util.Optional;
import java.util.concurrent.locks.Lock;
import java.util.concurrent.locks.ReadWriteLock;

final class RecordReader {
    private final ReadWriteLock lock;
    private final Path file;

    RecordReader(ReadWriteLock lock, Path file) {
        this.lock = lock;
        this.file = file;
    }

    Optional<String> read() throws IOException {
        Lock read = lock.readLock();
        read.lock();
        try {
            try {
                return Optional.of(
                    Files.readString(file, StandardCharsets.UTF_8)
                );
            } catch (NoSuchFileException ex) {
                return Optional.empty();
            }
        } finally {
            read.unlock();
        }
    }
}
~~~

finally là bắt buộc để đảm bảo khóa được nhả khi thao tác đọc thành công hoặc phát sinh ngoại lệ. Không gọi unlock ở ngoài finally, vì một nhánh lỗi có thể khiến khóa bị giữ mãi và làm các thread khác chờ vô hạn.

Ví dụ xem việc thiếu tệp là bản ghi chưa tồn tại. Trong ứng dụng thật, thư mục gốc của kho phải được tạo và kiểm soát riêng; nếu cả thư mục lưu trữ biến mất, đó có thể là lỗi cấu trúc kho chứ không phải một bản ghi vắng mặt bình thường.

Nếu đọc và parse dữ liệu trong cùng thao tác, giữ read lock cho tới khi đã tạo được snapshot nhất quán. Không nên nhả khóa ngay sau khi mở tệp nếu phần đọc còn tiếp tục ở ngoài khóa và writer có thể công bố phiên bản mới.

### 4.1. Trả về snapshot thay vì trạng thái có thể bị sửa

Nếu phương thức đọc trả về một object mutable, việc nhả read lock không ngăn caller sửa object đó. Khóa bảo vệ vùng dữ liệu được chia sẻ trong kho, không tự bảo vệ object đã trả ra ngoài.

Nên ưu tiên:

- Trả về kiểu immutable như String, record bất biến hoặc DTO chỉ đọc.
- Tạo bản sao sâu nếu object có collection hoặc object con mutable.
- Không trả trực tiếp mảng byte hoặc collection nội bộ đang được chia sẻ.
- Nếu trả byte array, tạo bản sao trước khi nhả khóa hoặc trước khi trả cho caller.

Ví dụ với mảng byte:

~~~java
byte[] snapshot;

Lock read = lock.readLock();
read.lock();
try {
    snapshot = Files.readAllBytes(file);
} finally {
    read.unlock();
}

return snapshot;
~~~

Mảng được tạo mới bởi readAllBytes, nên caller có thể sửa bản sao mà không thay đổi dữ liệu nội bộ của repository. Nếu repository đang giữ một mảng cache dùng chung, cần gọi clone trước khi trả ra.

## 5. Write lock cho thao tác cập nhật

Writer cần write lock trong toàn bộ chuỗi đọc-sửa-ghi nếu kết quả mới phụ thuộc vào dữ liệu hiện tại.

~~~java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.concurrent.locks.Lock;
import java.util.concurrent.locks.ReadWriteLock;

final class RecordWriter {
    private final ReadWriteLock lock;
    private final Path file;

    RecordWriter(ReadWriteLock lock, Path file) {
        this.lock = lock;
        this.file = file;
    }

    void replace(String content) throws IOException {
        Lock write = lock.writeLock();
        write.lock();
        try {
            Files.writeString(file, content, StandardCharsets.UTF_8);
        } finally {
            write.unlock();
        }
    }
}
~~~

Ví dụ này thể hiện phạm vi khóa, nhưng Files.writeString mặc định có thể cắt tệp cũ trước khi ghi nội dung mới. Với bản ghi quan trọng, hãy thay phần ghi trực tiếp bằng quy trình ghi tệp tạm, xác minh và công bố an toàn.

Điều quan trọng là write lock phải bao trọn các bước cần nhất quán. Nếu chỉ khóa lời gọi Files.writeString mà đọc dữ liệu trước đó nằm ngoài khóa, hai writer vẫn có thể cùng đọc revision cũ rồi lần lượt ghi kết quả dựa trên revision đó.

## 6. Khóa phải bao trọn chuỗi read-modify-write

Một cập nhật kiểu cộng số dư cần giữ write lock từ lúc đọc giá trị hiện tại cho tới khi công bố giá trị mới:

~~~java
Lock write = lock.writeLock();
write.lock();
try {
    Account current = readAccount(file);
    Account updated = current.deposit(amount);
    validate(updated);
    writeAtomically(file, updated);
} finally {
    write.unlock();
}
~~~

Trong khoảng này:

1. Writer lấy quyền độc quyền.
2. Đọc phiên bản hiện tại.
3. Tính trạng thái mới từ phiên bản vừa đọc.
4. Kiểm tra bất biến và quy tắc nghiệp vụ.
5. Ghi tệp tạm và xác minh.
6. Công bố phiên bản mới.
7. Nhả write lock.

Một reader tuân thủ cùng khóa chỉ có thể đọc trước khi writer bắt đầu hoặc sau khi writer hoàn tất. Nó không đọc xen vào giữa chuỗi cập nhật.

Không nên nhả write lock sau bước đọc rồi mới tính toán và ghi, nếu kết quả phụ thuộc trạng thái vừa đọc. Nếu muốn giảm thời gian giữ khóa, có thể dùng optimistic concurrency: đọc generation, tính toán bên ngoài khóa, lấy write lock, đọc lại generation và chỉ commit nếu generation vẫn như cũ. Nếu generation thay đổi, tính lại hoặc báo xung đột.

## 7. Ví dụ repository dùng khóa theo stripe

Một lựa chọn thực tế là dùng một mảng khóa có số lượng cố định, gọi là **lock striping**. Mỗi record ID được ánh xạ tới một stripe dựa trên hash. Cách này tránh tạo một đối tượng khóa không giới hạn cho mọi ID.

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.charset.StandardCharsets;
import java.nio.file.AtomicMoveNotSupportedException;
import java.nio.file.Files;
import java.nio.file.NoSuchFileException;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;
import java.util.Objects;
import java.util.Optional;
import java.util.concurrent.locks.Lock;
import java.util.concurrent.locks.ReentrantReadWriteLock;
import java.util.function.UnaryOperator;

public final class FileRecordStore {
    private final Path root;
    private final ReentrantReadWriteLock[] stripes;

    public FileRecordStore(Path root, int stripeCount) throws IOException {
        if (stripeCount <= 0) {
            throw new IllegalArgumentException("stripeCount phải lớn hơn 0");
        }

        this.root = root.toAbsolutePath().normalize();
        Files.createDirectories(this.root);

        this.stripes = new ReentrantReadWriteLock[stripeCount];
        for (int i = 0; i < stripeCount; i++) {
            stripes[i] = new ReentrantReadWriteLock();
        }
    }

    private static void validateId(String id) {
        if (id == null || !id.matches("[A-Za-z0-9_-]{1,64}")) {
            throw new IllegalArgumentException("Mã bản ghi không hợp lệ");
        }
    }

    private ReentrantReadWriteLock lockFor(String id) {
        validateId(id);
        int index = Math.floorMod(id.hashCode(), stripes.length);
        return stripes[index];
    }

    private Path fileFor(String id) {
        validateId(id);
        return root.resolve("record-" + id + ".dat");
    }

    public Optional<String> read(String id) throws IOException {
        Lock read = lockFor(id).readLock();
        read.lock();
        try {
            try {
                return Optional.of(
                    Files.readString(fileFor(id), StandardCharsets.UTF_8)
                );
            } catch (NoSuchFileException ex) {
                return Optional.empty();
            }
        } finally {
            read.unlock();
        }
    }

    public void update(
            String id,
            UnaryOperator<Optional<String>> change) throws IOException {
        Objects.requireNonNull(change, "change");

        Lock write = lockFor(id).writeLock();
        write.lock();
        try {
            Path target = fileFor(id);
            Optional<String> current;

            try {
                current = Optional.of(
                    Files.readString(target, StandardCharsets.UTF_8)
                );
            } catch (NoSuchFileException ex) {
                current = Optional.empty();
            }

            Optional<String> next =
                Objects.requireNonNull(change.apply(current), "next");

            if (next.isPresent()) {
                publish(target, next.get());
            } else {
                Files.deleteIfExists(target);
            }
        } finally {
            write.unlock();
        }
    }

    private void publish(Path target, String content) throws IOException {
        Path temp = Files.createTempFile(root, ".record-", ".tmp");
        byte[] bytes = content.getBytes(StandardCharsets.UTF_8);

        try {
            try (FileChannel channel = FileChannel.open(
                    temp,
                    StandardOpenOption.WRITE,
                    StandardOpenOption.TRUNCATE_EXISTING)) {
                ByteBuffer buffer = ByteBuffer.wrap(bytes);
                while (buffer.hasRemaining()) {
                    channel.write(buffer);
                }
                channel.force(true);
            }

            try {
                Files.move(
                    temp,
                    target,
                    StandardCopyOption.ATOMIC_MOVE,
                    StandardCopyOption.REPLACE_EXISTING
                );
            } catch (AtomicMoveNotSupportedException ex) {
                throw new IOException(
                    "Filesystem không hỗ trợ move nguyên tử", ex
                );
            }
        } catch (IOException | RuntimeException ex) {
            try {
                Files.deleteIfExists(temp);
            } catch (IOException cleanupFailure) {
                ex.addSuppressed(cleanupFailure);
            }
            throw ex;
        }
    }
}
~~~

Ví dụ minh họa một repository cho các bản ghi văn bản:

- read dùng read lock của stripe tương ứng.
- update dùng write lock cho toàn bộ chuỗi đọc, biến đổi và công bố.
- publish ghi tệp tạm trong cùng thư mục, gọi force(true) rồi yêu cầu move nguyên tử.
- Mã bản ghi được giới hạn ký tự để không thể chèn thành phần đường dẫn tùy ý.

Mọi thread thao tác cùng kho phải dùng chung một instance FileRecordStore hoặc cùng một lock registry được chia sẻ. Nếu tạo hai instance repository với hai mảng stripe riêng cho cùng thư mục, các khóa của chúng không phối hợp với nhau.

Nếu hai ID khác nhau ánh xạ tới cùng stripe, chúng vẫn dùng chung khóa và có thể chờ nhau dù dữ liệu độc lập. Đây là **false contention**, ảnh hưởng hiệu năng nhưng không làm sai tính đúng đắn. Tăng số stripe có thể giảm tranh chấp, đổi lại tăng số đối tượng khóa.

Đoạn mã không phải một cam kết crash durability di động hoàn chỉnh. Hành vi thay thế tệp đích đã tồn tại khi dùng ATOMIC_MOVE phụ thuộc provider; REPLACE_EXISTING không bảo đảm cùng ngữ nghĩa trên mọi filesystem. Cần kiểm thử đúng provider triển khai. force(true) trên tệp cũng không tự đồng bộ metadata thư mục sau rename trên mọi nền tảng.

## 8. Chọn số lượng stripe và khóa theo từng khóa dữ liệu

Lock striping phù hợp khi số lượng bản ghi lớn hoặc không biết trước. Số stripe là tham số cấu hình:

- Quá ít stripe: nhiều bản ghi độc lập dùng chung khóa, giảm song song.
- Quá nhiều stripe: tốn thêm bộ nhớ và chi phí quản lý, trong khi lợi ích có thể không tăng.
- Số stripe cần được chọn dựa trên số thread đồng thời, số bản ghi nóng và đặc tính workload.

Nếu số khóa dữ liệu nhỏ, hữu hạn và được quản lý, có thể dùng map khóa theo ID:

~~~java
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.locks.ReentrantReadWriteLock;

private final ConcurrentHashMap<String, ReentrantReadWriteLock> locks =
    new ConcurrentHashMap<>();

private ReentrantReadWriteLock lockFor(String id) {
    return locks.computeIfAbsent(
        id,
        ignored -> new ReentrantReadWriteLock()
    );
}
~~~

computeIfAbsent giúp tạo và công bố khóa theo key một cách an toàn khi nhiều thread yêu cầu cùng lúc. Tuy nhiên, map có thể tăng không giới hạn khi hệ thống xử lý nhiều ID khác nhau.

Hàm change trong ví dụ repository được gọi khi write lock đang được giữ. Vì vậy, hàm này nên là phép biến đổi nhanh, xác định và không gọi mạng hoặc chờ một dịch vụ bên ngoài. Nếu callback giữ khóa quá lâu, mọi reader và writer của cùng stripe đều phải chờ.

Không xóa khóa khỏi map một cách tùy tiện. Một thread có thể đang giữ tham chiếu tới khóa cũ trong khi thread khác tạo khóa mới cho cùng ID; khi đó hai thread tưởng rằng chúng đã khóa cùng bản ghi nhưng thực tế dùng hai instance khác nhau. Nếu cần thu hồi khóa theo ID, phải có cơ chế đếm tham chiếu và quản lý vòng đời khóa an toàn. Với nhiều hệ thống, stripe cố định đơn giản và ít rủi ro hơn.

## 9. Chuẩn hóa khóa theo đúng định danh dữ liệu

Mọi đường đi tới cùng một bản ghi phải chọn cùng một khóa. Nếu một nơi dùng ID User-01, nơi khác dùng user-01, hoặc một nơi dùng đường dẫn tương đối còn nơi khác dùng đường dẫn tuyệt đối, chúng có thể tạo ra hai khóa khác nhau cho cùng dữ liệu logic.

Cần thống nhất:

- Quy tắc chuẩn hóa ID theo nghiệp vụ.
- Quy tắc phân biệt hoa/thường.
- Cách ánh xạ ID thành tên tệp.
- Cách xử lý alias hoặc đường dẫn tương đương.
- Quy tắc mã hóa tên nếu ID có ký tự Unicode hoặc ký tự đặc biệt.

Không nên tự động chuyển ID sang chữ thường nếu nghiệp vụ xem hoa/thường là khác nhau. Cũng không nên dùng trực tiếp chuỗi Path chưa chuẩn hóa làm key nếu cùng một tệp có thể được tham chiếu bằng nhiều cách.

Trong ví dụ trên, ID chỉ cho phép A-Z, a-z, chữ số, dấu gạch dưới và gạch nối; cùng chuỗi đó được dùng để chọn stripe lẫn tạo tên tệp. Nếu ứng dụng có quy tắc định danh khác, hãy viết một hàm canonicalize duy nhất và dùng kết quả của nó ở cả hai nơi.

## 10. Fairness và nguy cơ writer phải chờ lâu

ReentrantReadWriteLock mặc định dùng chính sách không công bằng (non-fair). Khi nhiều reader liên tục đến, writer có thể phải chờ lâu tùy lịch thực thi và trạng thái khóa.

Có thể tạo khóa fair:

~~~java
ReadWriteLock fairLock = new ReentrantReadWriteLock(true);
~~~

Chế độ fair ưu tiên thread chờ lâu theo quy tắc hàng đợi của khóa, giúp giảm nguy cơ một loại thao tác bị trì hoãn kéo dài. Đổi lại, throughput có thể thấp hơn vì ít cơ hội cho các reader mới cùng vào.

Fairness không phải cam kết thời gian hoàn tất tuyệt đối. Scheduler của hệ điều hành, thời gian I/O, callback và các khóa khác vẫn có thể làm thread chờ lâu. Ngoài ra, các lời gọi tryLock không tham số có thể lấy khóa ngay nếu đang khả dụng mà không tuân theo chính sách fairness; đừng dùng chúng nếu cần dựa vào thứ tự chờ công bằng.

Chọn fair khi độ trễ chờ của writer hoặc reader quan trọng hơn throughput tối đa. Chọn non-fair khi tải đọc cao và benchmark cho thấy throughput là ưu tiên, đồng thời vẫn theo dõi thời gian chờ khóa.

## 11. Reentrant và quy tắc nâng cấp khóa

ReentrantReadWriteLock là khóa tái nhập (reentrant): thread đang giữ write lock có thể lấy lại write lock; thread đang giữ read lock có thể lấy thêm read lock. Write owner cũng có thể lấy read lock.

Nhưng **không thể nâng cấp an toàn từ read lock lên write lock** bằng cách giữ read lock rồi chờ write lock. Nếu hai thread cùng giữ read lock và cả hai cùng chờ write lock, chúng sẽ chờ nhau vô hạn vì mỗi thread vẫn giữ read lock ngăn writer vào.

Không viết:

~~~java
Lock read = lock.readLock();
Lock write = lock.writeLock();

read.lock();
try {
    if (needsUpdate()) {
        write.lock(); // Có thể deadlock khi nâng cấp từ read sang write.
        try {
            update();
        } finally {
            write.unlock();
        }
    }
} finally {
    read.unlock();
}
~~~

Cách đơn giản là nhả read lock, lấy write lock rồi kiểm tra lại điều kiện vì dữ liệu có thể đã thay đổi trong khoảng giữa hai lần khóa:

~~~java
Lock read = lock.readLock();
Lock write = lock.writeLock();

boolean updateNeeded;
read.lock();
try {
    updateNeeded = needsUpdate();
} finally {
    read.unlock();
}

if (updateNeeded) {
    write.lock();
    try {
        if (needsUpdate()) {
            update();
        }
    } finally {
        write.unlock();
    }
}
~~~

Lần kiểm tra thứ hai phải chạy bên trong write lock. Nếu không, một thread khác có thể đã cập nhật dữ liệu sau lần kiểm tra đầu tiên.

### 11.1. Hạ cấp từ write lock xuống read lock

Chiều ngược lại có thể thực hiện: writer lấy read lock trong khi vẫn giữ write lock, sau đó nhả write lock. Read lock còn lại bảo vệ snapshot cho tới khi thread đọc xong.

~~~java
Lock read = lock.readLock();
Lock write = lock.writeLock();

write.lock();
try {
    updateData();

    read.lock(); // Lấy read lock khi vẫn đang giữ write lock.
} finally {
    write.unlock();
}

try {
    inspectUpdatedSnapshot();
} finally {
    read.unlock();
}
~~~

Kỹ thuật này gọi là **lock downgrading**. Nó hữu ích khi thread vừa cập nhật xong và cần tiếp tục đọc trạng thái mới mà không muốn một writer khác chen vào ngay giữa hai giai đoạn. Không phải ứng dụng nào cũng cần kỹ thuật này; nếu chỉ cần trả snapshot bất biến, có thể tạo snapshot dưới write lock rồi nhả khóa.

## 12. Không giữ khóa trong lúc chờ dịch vụ bên ngoài

Một khóa nên bảo vệ phần dữ liệu được chia sẻ, không nên trở thành khóa cho toàn bộ workflow dài. Nếu giữ write lock trong lúc gọi HTTP, chờ queue hoặc thực hiện tính toán CPU lâu, reader và writer khác trên cùng phạm vi sẽ bị chặn.

Nên:

- Thực hiện I/O cần thiết trong phạm vi khóa nếu nó là một phần của thao tác nhất quán.
- Tránh gọi dịch vụ mạng hoặc callback không kiểm soát trong lúc giữ khóa.
- Chuẩn bị dữ liệu độc lập trước khi lấy khóa.
- Nếu tính toán dựa trên trạng thái đã đọc, dùng version/generation và kiểm tra lại dưới write lock trước khi commit.
- Không gọi code tùy biến có thể lấy thêm khóa khác nếu chưa xác định thứ tự khóa.

Với thao tác cập nhật tệp, thời gian ghi và force có thể dài. Nếu tính nhất quán yêu cầu reader không được quan sát bản ghi đang thay thế, giữ write lock qua bước công bố là hợp lý. Nếu dữ liệu được lưu theo generation bất biến và reader đọc snapshot đã commit, có thể thiết kế để thời gian khóa ngắn hơn.

## 13. Khóa nhiều bản ghi và thứ tự lấy khóa

Một nghiệp vụ chuyển tiền có thể cập nhật hai tài khoản. Nếu thread A khóa tài khoản 1001 rồi chờ 1002, trong khi thread B khóa 1002 rồi chờ 1001, hai thread tạo deadlock.

~~~text
Thread A                         Thread B
--------                         --------
Giữ khóa 1001                    Giữ khóa 1002
Chờ khóa 1002                    Chờ khóa 1001
        \                        /
         \------ DEADLOCK -------/
~~~

Giải pháp phổ biến là lấy khóa theo một thứ tự toàn cục, ví dụ sắp xếp ID đã chuẩn hóa trước khi khóa:

1. Chuẩn hóa tất cả ID.
2. Loại bỏ ID trùng.
3. Sắp xếp theo thứ tự xác định.
4. Lấy từng khóa theo thứ tự đó.
5. Thực hiện giao dịch.
6. Nhả khóa theo thứ tự ngược lại trong finally.

Nếu dùng lock striping, cần sắp xếp theo **chỉ số stripe duy nhất** rồi loại bỏ stripe trùng trước khi lấy khóa. Nếu hai ID ánh xạ cùng stripe mà thread cố lấy cùng một khóa nhiều lần, khóa tái nhập có thể hoạt động nhưng phải cân bằng đúng số lần unlock. Loại bỏ stripe trùng giúp quy trình rõ ràng hơn.

Thứ tự khóa phải được mọi đường đi trong ứng dụng tuân thủ. Nếu một module lấy khóa theo thứ tự ID còn module khác lấy theo thứ tự ngược, deadlock vẫn có thể xảy ra.

## 14. Dùng lockInterruptibly và timeout khi cần dừng có kiểm soát

lock chờ cho tới khi lấy được khóa và không phản ứng với interrupt theo cách ném InterruptedException. Trong dịch vụ cần dừng thread có kiểm soát, có thể dùng:

~~~java
import java.util.concurrent.locks.Lock;

static void updateInterruptibly(Lock write) throws InterruptedException {
    write.lockInterruptibly();
    try {
        updateRecord();
    } finally {
        write.unlock();
    }
}
~~~

Phương thức lockInterruptibly có thể ném InterruptedException trước hoặc trong lúc chờ khóa. Nếu tầng gọi không thể truyền ngoại lệ lên, hãy khôi phục cờ interrupt:

~~~java
try {
    write.lockInterruptibly();
} catch (InterruptedException ex) {
    Thread.currentThread().interrupt();
    return;
}
~~~

Có thể dùng tryLock(timeout, unit) để giới hạn thời gian chờ:

~~~java
import java.io.IOException;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.locks.Lock;

static void updateWithTimeout(Lock write)
        throws IOException, InterruptedException {
    if (!write.tryLock(500, TimeUnit.MILLISECONDS)) {
        throw new IOException("Bản ghi đang được cập nhật bởi thao tác khác");
    }
    try {
        updateRecord();
    } finally {
        write.unlock();
    }
}
~~~

Nếu tryLock trả về false, thread chưa sở hữu khóa nên không được gọi unlock. Nếu đã lấy khóa thành công, luôn nhả trong finally.

Timeout là quyết định nghiệp vụ: ứng dụng có thể trả lỗi tạm thời, thử lại với backoff hoặc đưa yêu cầu vào hàng đợi. Không nên retry liên tục ngay lập tức vì có thể làm tăng tranh chấp và kéo dài thời gian chờ của mọi thread.

## 15. Khóa đọc ghi không thay thế FileLock

ReentrantReadWriteLock chỉ phối hợp các thread sử dụng cùng instance khóa trong một JVM. Nếu hai tiến trình Java độc lập cùng mở thư mục dữ liệu, mỗi tiến trình có thể có một ReentrantReadWriteLock riêng và không nhìn thấy khóa của tiến trình kia.

| Cơ chế | Phạm vi chính | Mục đích |
|---|---|---|
| ReentrantReadWriteLock | Các thread trong cùng JVM và cùng instance | Phối hợp đọc/ghi trong tiến trình |
| synchronized | Các thread khóa cùng monitor trong JVM | Đồng bộ vùng mã hoặc trạng thái |
| FileLock | Khóa vùng tệp theo hỗ trợ của hệ điều hành/provider | Phối hợp giữa các tiến trình tuân thủ giao thức |
| Khóa phân tán | Nhiều máy hoặc nhiều node | Phối hợp qua dịch vụ hoặc hệ thống lưu trữ chung |

Nếu cần cả thread safety lẫn phối hợp giữa các JVM, ứng dụng có thể dùng khóa trong tiến trình kết hợp FileLock. Phải xác định thứ tự lấy khóa thống nhất và giữ FileLock trong toàn bộ thao tác cần phối hợp.

FileLock thường mang tính hợp tác; một tiến trình không lấy khóa vẫn có thể ghi nếu hệ thống cho phép. Hành vi khóa trên filesystem mạng còn phụ thuộc giao thức và cấu hình. Ngoài ra, các vùng khóa chồng lấn trong cùng JVM có thể dẫn tới OverlappingFileLockException; FileLock không phải thay thế trực tiếp cho read/write lock giữa các thread.

Không được dùng một khóa đọc ghi trong JVM để tuyên bố rằng dữ liệu đã an toàn trước writer từ tiến trình khác.

## 16. Visibility và tính nhất quán bộ nhớ

Khóa không chỉ điều phối quyền truy cập mà còn tạo quan hệ đồng bộ bộ nhớ. Theo hợp đồng của Lock, thao tác unlock trên một khóa có hiệu ứng đồng bộ với lần lock thành công tiếp theo trên cùng khóa.

Điều này giúp thread đọc nhìn thấy các thay đổi bộ nhớ được writer thực hiện trước khi nhả khóa, miễn là cả hai cùng tuân thủ đúng instance khóa.

Tuy nhiên, khóa không tự bảo vệ:

- Trạng thái được truy cập qua một đường mã không lấy khóa.
- Một object mutable đã được trả ra ngoài và bị sửa sau khi nhả khóa.
- Tệp bị tiến trình khác thay đổi.
- Dữ liệu đã ghi trong page cache nhưng chưa được đồng bộ xuống thiết bị.
- Một giao dịch nhiều tệp chưa có giao thức commit.

Đồng bộ bộ nhớ trong JVM và độ bền dữ liệu trên thiết bị là hai lớp khác nhau. Sau khi write lock được nhả, thread khác có thể nhìn thấy trạng thái mới trong bộ nhớ hoặc qua filesystem, nhưng điều đó không chứng minh dữ liệu đã bền vững sau mất điện.

## 17. Fairness, starvation và hiệu năng

Khóa đọc ghi có thể tăng throughput khi tải đọc lớn và reader không cần chặn lẫn nhau. Nhưng nó cũng có chi phí:

- Theo dõi số lượng reader và writer.
- Điều phối thread chờ.
- Chuyển trạng thái giữa đọc và ghi.
- Chờ writer khi có nhiều reader.
- Tranh chấp khi nhiều dữ liệu ánh xạ vào cùng stripe.

Nếu thao tác đọc rất ngắn hoặc số thread ít, synchronized hoặc một ReentrantLock đơn giản có thể dễ hiểu và nhanh tương đương hoặc tốt hơn. ReadWriteLock có lợi khi đọc đủ nhiều, đọc đủ lâu và có nhiều reader có thể chạy song song.

Nên benchmark với workload đại diện:

- Tỷ lệ read/write.
- Số bản ghi nóng.
- Số thread đồng thời.
- Kích thước bản ghi.
- Thời gian I/O và force.
- Số stripe hoặc số khóa.
- Fair và non-fair mode.
- Độ trễ p95/p99 và throughput.

Đừng dùng getReadLockCount, hasQueuedThreads hoặc số thread đang chờ để quyết định tính đúng đắn của giao dịch. Những giá trị quan sát này có thể thay đổi ngay sau khi đọc và chỉ phù hợp cho giám sát hoặc chẩn đoán.

## 18. Những lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Tạo khóa mới cho mỗi request | Các request không phối hợp | Dùng registry hoặc stripe dùng chung |
| Khóa toàn bộ kho cho mọi thao tác | Giảm song song không cần thiết | Chọn phạm vi theo bản ghi hoặc shard |
| Khóa chỉ lúc ghi nhưng đọc-sửa nằm ngoài khóa | Lost update | Giữ write lock qua toàn bộ read-modify-write |
| Dùng read lock rồi chờ write lock | Deadlock hoặc chờ vô hạn | Nhả read, lấy write rồi kiểm tra lại |
| Nhả khóa trước khi đọc xong | Reader có thể quan sát trạng thái thay đổi | Tạo snapshot trong phạm vi khóa |
| Trả object mutable dùng chung | Caller sửa dữ liệu ngoài vùng khóa | Trả bản sao hoặc object immutable |
| Xóa khóa khỏi map tùy tiện | Hai instance khóa cùng bảo vệ một ID | Dùng stripe hoặc quản lý reference count an toàn |
| Giữ khóa khi gọi mạng | Reader/writer khác bị chặn lâu | Tách phần chuẩn bị và xác minh version |
| Lấy nhiều khóa không theo thứ tự | Deadlock | Sắp xếp khóa theo thứ tự toàn cục |
| Dùng khóa JVM cho nhiều process | Không ngăn writer bên ngoài | Bổ sung FileLock hoặc cơ chế liên tiến trình |
| Nghĩ unlock đồng nghĩa dữ liệu bền vững | Có thể mất dữ liệu khi crash | Dùng force/sync và giao thức commit riêng |

## 19. Kiểm thử khóa đọc ghi

Kiểm thử cần xác nhận cả tính đúng đắn lẫn khả năng song song. Không chỉ kiểm tra rằng phương thức trả về giá trị mong đợi trong một thread.

| Tình huống | Cách kiểm thử | Kết quả cần xác nhận |
|---|---|---|
| Nhiều reader cùng bản ghi | Dùng CountDownLatch để cho nhiều thread đọc đồng thời | Các reader có thể cùng vào read section |
| Writer chờ reader | Giữ read lock rồi yêu cầu write lock từ thread khác | Writer chỉ vào sau khi reader nhả khóa |
| Reader chờ writer | Giữ write lock rồi yêu cầu read lock | Reader chỉ vào sau khi writer nhả khóa |
| Hai writer cùng ID | Chạy cập nhật đồng thời nhiều lần | Không mất cập nhật; revision cuối đúng |
| Hai ID khác nhau | Cập nhật hai bản ghi ở hai stripe khác nhau | Hai thao tác có thể tiến triển song song |
| Hash collision | Chọn ID ánh xạ cùng stripe | Chỉ tăng tranh chấp, không làm sai dữ liệu |
| Exception trong I/O | Buộc read/write ném IOException | Khóa luôn được nhả trong finally |
| Interrupt khi chờ | Dùng lockInterruptibly rồi ngắt thread | Thread dừng theo chính sách và không giữ khóa |
| Nâng cấp khóa | Kiểm thử đường đi read-to-write | Không giữ read lock trong lúc chờ write lock |
| Nhiều khóa | Cho thread cập nhật nhiều ID | Thứ tự khóa thống nhất, không deadlock |
| Truy cập ngoài repository | Một đường mã bỏ qua lock | Test phát hiện giao thức bị phá vỡ |
| Nhiều JVM | Chạy hai tiến trình cùng truy cập | Xác nhận read/write lock không phối hợp xuyên process |
| Crash khi publish | Dừng tiến trình quanh bước move | Reader phục hồi bản commit hợp lệ |

Dùng CountDownLatch, CyclicBarrier hoặc Phaser để điều phối thứ tự trong test thay vì dựa vào Thread.sleep. Sleep chỉ tạo xác suất xảy ra tranh chấp, không bảo đảm thread đã vào đúng vùng cần kiểm tra.

Đối với test lost update, khởi tạo một giá trị và cho nhiều writer cùng tăng theo số lần xác định. Sau khi tất cả hoàn tất, kiểm tra giá trị và revision cuối bằng kết quả mong đợi. Test cần chạy nhiều lần với các mức thread khác nhau để phát hiện lỗi đồng bộ.

## 20. Quy trình chọn phạm vi và dùng khóa

Trước khi triển khai, hãy trả lời:

1. Đơn vị dữ liệu nào cần được đọc như một snapshot nhất quán?
2. Hai bản ghi có thể được cập nhật độc lập không?
3. Một nghiệp vụ có cập nhật nhiều bản ghi cùng lúc không?
4. Tất cả thread có đi qua cùng repository hoặc lock registry không?
5. Có tiến trình JVM khác hoặc công cụ bên ngoài cùng sửa thư mục không?
6. Reader có nhận object mutable hoặc buffer dùng chung không?
7. Thời gian giữ khóa có bao gồm I/O chậm hoặc gọi mạng không?
8. Cần fairness hoặc timeout chờ khóa ở mức nào?
9. Có cần generation/version để phát hiện cập nhật cạnh tranh không?
10. Quy trình ghi tệp tạm, force, move và phục hồi được phối hợp ra sao?

Một thiết kế thường dùng cho kho tệp trong một JVM là:

- Dùng lock striping theo ID bản ghi để giới hạn số khóa.
- Dùng read lock cho thao tác tạo snapshot.
- Dùng write lock cho toàn bộ read-modify-write và commit.
- Trả object immutable hoặc bản sao.
- Dùng tệp tạm và xác minh trước khi công bố.
- Theo dõi version để phát hiện cập nhật cũ hoặc xung đột.
- Bổ sung FileLock nếu nhiều JVM phải phối hợp trên cùng filesystem.
- Dùng force/sync và backup theo yêu cầu độ bền riêng.

## 21. Những nguyên tắc cần giữ trong mã nguồn

- Chọn phạm vi khóa theo đơn vị nhất quán của dữ liệu.
- Dùng cùng một instance khóa cho mọi thread thao tác trên cùng phạm vi.
- Cho phép nhiều reader cùng đọc bằng read lock.
- Dùng write lock độc quyền cho cập nhật.
- Giữ write lock xuyên suốt chuỗi read-modify-write nếu kết quả phụ thuộc trạng thái hiện tại.
- Dùng finally để nhả mọi khóa đã lấy.
- Không nâng cấp trực tiếp từ read lock lên write lock.
- Chuẩn hóa ID trước khi ánh xạ sang khóa và tên tệp.
- Dùng stripe cố định hoặc quản lý vòng đời khóa theo ID an toàn.
- Trả snapshot immutable hoặc bản sao để caller không sửa dữ liệu ngoài khóa.
- Lấy nhiều khóa theo thứ tự toàn cục để tránh deadlock.
- Giữ thời gian khóa ngắn nhưng không phá vỡ tính nhất quán của giao dịch.
- Không nhầm khóa trong JVM với FileLock hoặc khóa phân tán.
- Không nhầm unlock với flush, force hoặc commit bền vững.
- Kiểm thử tranh chấp bằng cơ chế đồng bộ xác định và workload nhiều thread.

Khóa đọc ghi giúp ứng dụng cho phép nhiều luồng đọc cùng một phạm vi dữ liệu trong khi bảo vệ các lần cập nhật độc quyền. Giá trị của nó phụ thuộc vào việc chọn đúng phạm vi, dùng chung đúng instance khóa và bao trọn chuỗi thao tác cần nhất quán. Khi kết hợp với ghi tệp an toàn, version, khóa liên tiến trình và quy trình phục hồi, nó trở thành một phần của thiết kế lưu trữ đáng tin cậy trong Java.

