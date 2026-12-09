# Kiểm tra cập nhật đồng thời không làm mất thay đổi đã ghi

Một ứng dụng có thể lưu dữ liệu đúng định dạng, ghi tệp tạm và thay thế tệp đích an toàn, nhưng vẫn làm mất cập nhật khi nhiều luồng cùng sửa một dữ liệu. Lỗi thường xuất hiện trong thao tác **đọc – sửa – ghi** (read-modify-write): hai luồng cùng đọc một phiên bản cũ, tính hai kết quả riêng rồi lần lượt ghi lại. Lần ghi sau có thể xóa mất thay đổi mà luồng trước vừa lưu.

Ví dụ, bộ đếm đang có giá trị 10. Luồng A đọc 10 và tính 11. Luồng B cũng đọc 10 và tính 11. A ghi 11, sau đó B ghi 11. Hai yêu cầu tăng đã chạy nhưng giá trị cuối chỉ là 11 thay vì 12. Cả hai lần ghi tệp có thể hoàn tất thành công; vấn đề nằm ở việc không phối hợp toàn bộ chuỗi đọc, sửa và ghi.

Trong module DATA_PERSISTENCE_FILE_PERSISTENCE, việc bảo vệ cập nhật cần kết hợp đồng bộ trong JVM, phạm vi khóa đúng với dữ liệu, phiên bản hoặc generation để phát hiện dữ liệu cũ, và giao thức ghi bền vững. Bài học này trình bày cách phát hiện lost update, cách dùng synchronized và ReentrantLock, cách cập nhật một snapshot mới dưới khóa, và cách kiểm thử để chứng minh các thay đổi đã được ghi không bị mất do cạnh tranh giữa các luồng.

## 1. Lost update xảy ra như thế nào?

Lost update xảy ra khi một thao tác ghi dựa trên trạng thái cũ ghi đè lên thay đổi mới hơn đã được lưu. Nó không nhất thiết tạo ra lỗi I/O; hệ thống có thể trả về thành công cho mọi writer nhưng dữ liệu nghiệp vụ vẫn sai.

~~~text
Giá trị ban đầu: 10

Luồng A                 Luồng B
-------                 -------
Đọc 10
                        Đọc 10
Tính 11
                        Tính 11
Ghi 11
                        Ghi 11

Giá trị cuối: 11
Kết quả mong đợi: 12
~~~

Một biến thể thường gặp là hai luồng đọc cùng một file JSON hoặc cấu hình, mỗi luồng sửa một trường khác nhau, rồi cả hai ghi toàn bộ file. Nếu A cập nhật địa chỉ và B cập nhật số điện thoại từ cùng snapshot cũ, lần ghi cuối có thể khôi phục trường của A về giá trị cũ.

Atomic rename không tự giải quyết lost update. Rename có thể làm cho mỗi phiên bản được công bố trọn vẹn, nhưng nếu hai writer đều xây dựng phiên bản mới từ cùng một phiên bản cũ thì phiên bản được công bố sau vẫn có thể bỏ mất thay đổi của writer trước.

## 2. Phân biệt tính toàn vẹn của một lần ghi và tính đúng của chuỗi cập nhật

Các cơ chế lưu trữ giải quyết những vấn đề khác nhau:

| Cơ chế | Bảo vệ điều gì? | Không tự giải quyết |
|---|---|---|
| Buffer và write loop | Ghi đủ byte theo yêu cầu | Hai writer sửa cùng trạng thái |
| Checksum | Phát hiện một số dạng hỏng byte | Lost update giữa các bản ghi hợp lệ |
| Atomic move | Công bố một phiên bản tệp theo thao tác nguyên tử nếu provider hỗ trợ | Xung đột do writer dựa trên snapshot cũ |
| FileChannel.force | Yêu cầu đồng bộ nội dung/metadata của tệp theo hợp đồng API | Thứ tự nghiệp vụ giữa các writer |
| synchronized/ReentrantLock | Tuần tự hóa vùng tới hạn trong cùng JVM | Writer ở JVM hoặc chương trình khác |
| FileLock | Phối hợp tiến trình tuân thủ cùng giao thức khóa | Writer bỏ qua khóa hoặc mọi khác biệt của filesystem |
| Version check | Phát hiện snapshot đã cũ | Tự động hợp nhất thay đổi |

Một cập nhật đúng cần giữ toàn bộ chuỗi đọc trạng thái hiện hành, kiểm tra điều kiện, tính trạng thái mới và công bố trạng thái mới trong cùng một giao thức đồng bộ.

## 3. Vì sao khóa phải bao phủ cả read-modify-write?

Khóa chỉ quanh thao tác ghi là quá muộn. Hai luồng vẫn có thể đọc cùng giá trị cũ trước khi một trong hai lấy khóa ghi:

~~~java
long current = readCounter(file);
long next = current + 1;

lock.lock();
try {
    writeCounter(file, next);
} finally {
    lock.unlock();
}
~~~

Đoạn mã trên vẫn có lost update vì phép đọc và phép tính nằm ngoài khóa. Phạm vi tới hạn phải bắt đầu trước khi đọc trạng thái:

~~~java
lock.lock();
try {
    long current = readCounter(file);
    long next = Math.addExact(current, 1);
    writeCounter(file, next);
} finally {
    lock.unlock();
}
~~~

Trong thời gian khóa được giữ, các luồng dùng cùng khóa phải chờ. Luồng tiếp theo chỉ đọc sau khi luồng trước hoàn tất cập nhật hoặc nhận lỗi. Nếu thao tác ghi thất bại, luồng tiếp theo phải đọc lại trạng thái thực tế, không dùng một bản sao trong bộ nhớ đã tính từ trước.

## 4. Dùng synchronized cho một tài nguyên trong JVM

Với một kho dữ liệu nhỏ, có thể dùng một monitor để tuần tự hóa mọi cập nhật:

~~~java
final class CounterStore {
    private final Path file;
    private final Object monitor = new Object();

    CounterStore(Path file) {
        this.file = file;
    }

    long increment() throws IOException {
        synchronized (monitor) {
            long current = readCounter(file);
            long next = Math.addExact(current, 1);
            writeCounterAtomically(file, next);
            return next;
        }
    }
}
~~~

Ưu điểm của synchronized là cú pháp ngắn và tự giải phóng monitor khi thoát khối, kể cả khi có exception. Khóa monitor gắn với một object; mọi luồng cập nhật cùng tài nguyên phải dùng đúng cùng object đó.

Việc thoát một synchronized block xảy ra trước lần vào synchronized block tiếp theo trên cùng monitor theo quan hệ happens-before của Java Memory Model. Vì vậy, thay đổi trạng thái trong bộ nhớ được công bố cho luồng lấy cùng khóa sau đó. Điều này không tự làm cho byte đã ghi xuống tệp bền vững; durability vẫn phụ thuộc giao thức I/O.

Nếu tạo nhiều instance CounterStore cho cùng một đường dẫn, mỗi instance có monitor riêng và không bảo vệ lẫn nhau. Cần chia sẻ một store instance, dùng registry khóa chung hoặc chọn một cơ chế khóa khác có cùng phạm vi.

Không dùng synchronized trên một String có thể bị intern, một Path mới tạo mỗi lần gọi hoặc một object tạm. Các object đó không đảm bảo là cùng monitor cho mọi caller.

## 5. Dùng ReentrantLock khi cần điều khiển rõ ràng

ReentrantLock hữu ích khi cần thử lấy khóa, chờ có timeout, hỗ trợ fairness hoặc phối hợp nhiều nhánh xử lý:

~~~java
import java.util.concurrent.locks.ReentrantLock;

final class LockedCounterStore {
    private final Path file;
    private final ReentrantLock lock = new ReentrantLock();

    LockedCounterStore(Path file) {
        this.file = file;
    }

    long increment() throws IOException {
        lock.lock();
        try {
            long current = readCounter(file);
            long next = Math.addExact(current, 1);
            writeCounterAtomically(file, next);
            return next;
        } finally {
            lock.unlock();
        }
    }
}
~~~

Phải gọi unlock trong finally. Nếu quên unlock khi có exception, các luồng khác có thể bị chặn vô thời hạn.

Nếu muốn không chờ vô hạn, có thể dùng tryLock hoặc tryLock với timeout:

~~~java
import java.util.concurrent.TimeUnit;

boolean acquired = false;
try {
    acquired = lock.tryLock(500, TimeUnit.MILLISECONDS);
    if (!acquired) {
        throw new IOException("Tài nguyên đang được cập nhật");
    }
    // Đọc, sửa và ghi trong cùng vùng tới hạn.
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();
    throw new IOException("Bị ngắt khi chờ khóa", e);
} finally {
    if (acquired) {
        lock.unlock();
    }
}
~~~

Timeout chỉ là chính sách chờ; nó không chứng minh writer khác đã hỏng hoặc dữ liệu không thay đổi.

## 6. Khóa theo tài nguyên thay vì khóa toàn bộ ứng dụng

Một khóa toàn cục rất dễ triển khai nhưng khiến cập nhật hai tệp độc lập phải chờ nhau. Có thể dùng một khóa cho mỗi tài nguyên logic:

~~~text
customer-1001  ---> lock A
customer-1002  ---> lock B
settings       ---> lock C

Hai cập nhật customer-1001 phải tuần tự.
customer-1001 và customer-1002 có thể chạy đồng thời.
~~~

Khóa theo khóa nghiệp vụ ổn định thường tốt hơn khóa theo object Path được tạo mới mỗi lần. Ví dụ, mọi thao tác trên bản ghi khách hàng dùng cùng customerId; mọi thao tác thay thế một snapshot dùng cùng storageKey.

Một cách đơn giản là dùng lock striping: một mảng hữu hạn các khóa, ánh xạ mỗi resource key vào một stripe:

~~~java
import java.util.Objects;
import java.util.concurrent.locks.ReentrantLock;

final class LockStripes {
    private final ReentrantLock[] stripes;

    LockStripes(int count) {
        if (count <= 0) {
            throw new IllegalArgumentException("Số stripe phải dương");
        }
        stripes = new ReentrantLock[count];
        for (int i = 0; i < count; i++) {
            stripes[i] = new ReentrantLock();
        }
    }

    ReentrantLock forKey(String resourceKey) {
        Objects.requireNonNull(resourceKey, "resourceKey");
        int index = Math.floorMod(resourceKey.hashCode(), stripes.length);
        return stripes[index];
    }
}
~~~

Hai key khác nhau có thể rơi vào cùng stripe và phải chờ nhau. Đây là false contention, không làm sai dữ liệu. Số stripe là quyết định hiệu năng, không phải yếu tố quyết định tính đúng đắn.

Nếu dùng ConcurrentHashMap để lưu một ReentrantLock cho từng key, cần có chính sách dọn registry. Map không giới hạn có thể tăng mãi theo số resource từng xuất hiện. Việc xóa lock khỏi map khi một luồng vừa nhả khóa cũng có thể tạo hai lock khác nhau cho cùng key nếu luồng khác đã lấy tham chiếu cũ. Lock striping tránh được vòng đời phức tạp này.

## 7. Xác định đúng khóa đại diện cho dữ liệu

Khóa chỉ có tác dụng khi mọi đường đi cập nhật cùng một dữ liệu đều ánh xạ tới cùng khóa. Trước khi chọn key, hãy xác định đơn vị nhất quán:

- Một tệp là một đơn vị cập nhật.
- Một bản ghi trong tệp là một đơn vị cập nhật.
- Một nhóm tệp phải thay đổi cùng nhau.
- Một manifest hoặc index điều khiển nhiều tệp dữ liệu.

Nếu một giao dịch sửa cả data file và index file, khóa theo riêng từng tệp có thể không đủ. Hai thao tác có thể xen kẽ và để lại index trỏ tới dữ liệu chưa được công bố. Khi đó cần một khóa cấp cao hơn bao phủ cả giao dịch, cùng journal hoặc giao thức commit có thể phục hồi.

Đường dẫn tuyệt đối đã normalize không nhất thiết hợp nhất symbolic link, hard link hoặc các alias của cùng đối tượng. Với kho dữ liệu do ứng dụng quản lý, nên dùng ID tài nguyên logic từ catalog và không cho caller tự chọn đường dẫn tùy ý.

## 8. Ghi snapshot mới dưới khóa

Một mẫu cập nhật tệp thường có các bước:

1. Lấy khóa cho resource.
2. Đọc phiên bản hiện hành từ đĩa.
3. Kiểm tra version và điều kiện nghiệp vụ.
4. Tạo snapshot mới trong bộ nhớ.
5. Ghi snapshot vào tệp tạm cùng thư mục.
6. Force tệp tạm theo chính sách.
7. Công bố tệp tạm bằng atomic move nếu provider hỗ trợ.
8. Chỉ trả thành công sau khi thao tác công bố hoàn tất theo giao thức.
9. Nhả khóa.

Sơ đồ:

~~~text
Thread A                    Shared file
--------                    -----------
Acquire lock
Read generation 12
Apply update
Write temp generation 13
Force temp
Atomic replace  ----------> generation 13
Release lock

Thread B waits
Acquire lock
Read generation 13
Apply update
Write temp generation 14
Force temp
Atomic replace  ----------> generation 14
Release lock
~~~

Luồng B đọc generation 13 sau khi A đã công bố. Thay đổi của A vì vậy được đưa vào đầu vào của phép tính tiếp theo.

Atomic move và force vẫn có các giới hạn về provider và durability. Khóa trong JVM giải quyết cạnh tranh giữa các luồng hợp tác trong cùng tiến trình; nó không thay thế kiểm chứng filesystem hoặc giao thức phối hợp giữa nhiều JVM.

## 9. Ví dụ ghi tệp tạm và công bố

Đoạn mã sau minh họa việc ghi toàn bộ byte vào tệp tạm trong cùng thư mục, force tệp, rồi yêu cầu atomic move:

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;

final class AtomicFileWriter {
    static void replaceAtomically(Path target, byte[] content)
        throws IOException {
        Path absolute = target.toAbsolutePath().normalize();
        Path parent = absolute.getParent();
        if (parent == null) {
            throw new IOException("Tệp đích không có thư mục cha");
        }
        Files.createDirectories(parent);

        Path temp = Files.createTempFile(
                parent, ".pending-", ".tmp");
        boolean moveAttempted = false;

        try {
            try (FileChannel channel = FileChannel.open(
                    temp,
                    StandardOpenOption.WRITE,
                    StandardOpenOption.TRUNCATE_EXISTING)) {
                ByteBuffer buffer = ByteBuffer.wrap(content);
                while (buffer.hasRemaining()) {
                    int written = channel.write(buffer);
                    if (written <= 0) {
                        throw new IOException("Ghi tệp tạm không tiến triển");
                    }
                }
                channel.force(true);
            }

            moveAttempted = true;
            Files.move(
                    temp,
                    absolute,
                    StandardCopyOption.ATOMIC_MOVE,
                    StandardCopyOption.REPLACE_EXISTING);
        } catch (IOException failure) {
            if (!moveAttempted) {
                try {
                    Files.deleteIfExists(temp);
                } catch (IOException cleanupFailure) {
                    failure.addSuppressed(cleanupFailure);
                }
            }
            throw failure;
        }
    }
}
~~~

Phương thức này phải được gọi bên trong vùng khóa read-modify-write. Nó minh họa cách ghi tệp tạm; hành vi thay thế target đã tồn tại với ATOMIC_MOVE phụ thuộc provider theo hợp đồng Java NIO, vì các tùy chọn khác có thể bị bỏ qua khi yêu cầu atomic move. Cần kiểm thử trên FileStore triển khai. Nếu move đã được thử và ném lỗi, helper giữ lại tệp tạm để recovery xử lý; không tự động copy/delete rồi tuyên bố nguyên tử.

Mẫu trên chỉ force nội dung và metadata của tệp tạm theo FileChannel. Java NIO không cung cấp một cách portable để force metadata thư mục sau rename trên mọi nền tảng. Nếu yêu cầu durability cao, phải kiểm chứng riêng hệ điều hành, filesystem, thiết bị và giao thức phục hồi.

## 10. Ví dụ bộ đếm cập nhật an toàn trong cùng JVM

Ví dụ sau dùng lock stripe để bảo vệ toàn bộ thao tác đọc, tăng và ghi:

~~~java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.NoSuchFileException;
import java.nio.file.Path;
import java.util.concurrent.locks.ReentrantLock;

final class FileCounter {
    private final Path file;
    private final String resourceKey;
    private final LockStripes locks;

    FileCounter(Path file, String resourceKey, LockStripes locks) {
        this.file = file.toAbsolutePath().normalize();
        this.resourceKey = resourceKey;
        this.locks = locks;
    }

    long increment() throws IOException {
        ReentrantLock lock = locks.forKey(resourceKey);
        lock.lock();
        try {
            long current;
            try {
                current = Long.parseLong(
                        Files.readString(file, StandardCharsets.UTF_8).trim());
            } catch (NoSuchFileException e) {
                current = 0L;
            }
            long next = Math.addExact(current, 1L);
            AtomicFileWriter.replaceAtomically(
                    file,
                    (Long.toString(next) + "\n")
                            .getBytes(StandardCharsets.UTF_8));
            return next;
        } finally {
            lock.unlock();
        }
    }
}
~~~

Đây là ví dụ cho một file counter và các luồng trong cùng JVM. Mọi instance truy cập cùng file phải dùng chung LockStripes và cùng resourceKey. Ví dụ dùng Files.readString nên yêu cầu Java 11 trở lên; NoSuchFileException chỉ được xem là bộ đếm chưa tạo, còn lỗi quyền hoặc I/O khác phải được truyền lên. Cần xác minh nội dung và xử lý kết quả move không rõ ràng theo giao thức phục hồi.

Nếu ứng dụng chạy nhiều JVM hoặc có chương trình khác ghi cùng tệp, lock stripe trong một JVM không đủ. Khi đó cần thêm giao thức liên tiến trình như FileLock trên lock file ổn định, hoặc chuyển tới storage engine hỗ trợ giao dịch.

## 11. Version check để từ chối cập nhật dựa trên snapshot cũ

Khóa tuần tự hóa các cập nhật trong một JVM. Version check bổ sung khả năng phát hiện caller đang gửi một thay đổi dựa trên dữ liệu cũ.

Ví dụ, client đọc generation 20 và mất vài giây để tính thay đổi. Trong thời gian đó, một thao tác khác đã công bố generation 21. Khi client gửi yêu cầu, store kiểm tra:

~~~text
Client gửi expectedGeneration = 20
Store hiện có generation = 21

20 != 21
=> Từ chối cập nhật cũ
=> Client đọc lại generation 21 và tính lại
~~~

Một giao diện cập nhật có thể nhận expectedVersion:

~~~java
static Snapshot update(
        String resourceKey,
        long expectedVersion,
        UnaryOperator<Snapshot> change) throws IOException {
    ReentrantLock lock = locks.forKey(resourceKey);
    lock.lock();
    try {
        Snapshot current = readSnapshot(resourceKey);
        if (current.version() != expectedVersion) {
            throw new StaleVersionException(
                    expectedVersion, current.version());
        }

        Snapshot changed = change.apply(current);
        Snapshot next = new Snapshot(
                Math.addExact(current.version(), 1),
                changed.payload());
        persistSnapshot(resourceKey, next);
        return next;
    } finally {
        lock.unlock();
    }
}
~~~

Trong ví dụ, Snapshot, locks, readSnapshot, persistSnapshot và StaleVersionException là các kiểu hoặc hàm của ứng dụng. Cần bảo đảm change chỉ tính trạng thái mới và không thực hiện side effect bên ngoài trước khi commit. Nếu có side effect như gửi email hoặc phát sự kiện, hãy dùng outbox/journal hoặc idempotency key để tránh lặp khi caller retry.

Version check phát hiện dữ liệu cũ nhưng không tự hợp nhất hai thay đổi. Nếu hai thay đổi có thể áp dụng độc lập, ứng dụng có thể đọc phiên bản mới rồi tính lại; nếu chúng xung đột nghiệp vụ, phải trả conflict cho caller giải quyết.

## 12. Tách đọc và ghi bằng ReadWriteLock

Khi có nhiều reader và ít writer, ReentrantReadWriteLock có thể cho phép nhiều luồng đọc đồng thời trong khi writer có quyền độc quyền:

~~~java
private final ReentrantReadWriteLock rwLock =
        new ReentrantReadWriteLock();

Snapshot read() throws IOException {
    rwLock.readLock().lock();
    try {
        return readSnapshotFromDisk();
    } finally {
        rwLock.readLock().unlock();
    }
}

void update(UnaryOperator<Snapshot> change) throws IOException {
    rwLock.writeLock().lock();
    try {
        Snapshot current = readSnapshotFromDisk();
        Snapshot next = change.apply(current);
        persistSnapshot(next);
    } finally {
        rwLock.writeLock().unlock();
    }
}
~~~

Read lock phải bao phủ việc đọc snapshot nếu reader cần tránh nhìn thấy một trạng thái do nhiều thao tác ghi riêng lẻ tạo ra. Với một file được thay thế nguyên tử, reader mở một channel hoặc stream và đọc một phiên bản đã mở thường có thể tiếp tục thấy phiên bản đó; lần mở sau có thể thấy phiên bản mới. Tuy nhiên, nếu reader đọc header, metadata và payload bằng nhiều lần mở riêng, cần khóa hoặc version check để bảo đảm các phần thuộc cùng generation.

Không tự động chọn ReadWriteLock chỉ vì số reader nhiều. Nó có chi phí quản lý và chính sách fairness có thể ảnh hưởng throughput. Đo tải thực tế và xác định rõ snapshot consistency cần thiết.

## 13. AtomicReference và AtomicLong không thay thế khóa ghi tệp

AtomicLong có thể tăng bộ đếm trong bộ nhớ một cách an toàn:

~~~java
long next = counter.incrementAndGet();
~~~

Nhưng nếu hai luồng cùng đọc file, tính trạng thái mới rồi ghi file, AtomicLong không tự bảo vệ read-modify-write của tệp. Tương tự, AtomicReference.compareAndSet chỉ điều phối một tham chiếu trong heap JVM. Nó không biến nhiều thao tác filesystem thành một giao dịch nguyên tử.

Có thể dùng atomic variable để quản lý sequence trong bộ nhớ, nhưng sequence đó phải được lưu bền vững và phục hồi đúng sau restart. Không cấp một version mới rồi trả thành công trước khi nội dung tương ứng được công bố theo giao thức lưu trữ.

## 14. Không giữ khóa trong khi làm việc không liên quan

Khóa nên bao phủ đúng vùng cần nhất quán, nhưng thời gian giữ khóa cũng cần ngắn và dự đoán được. Tránh:

- Gọi HTTP hoặc dịch vụ bên ngoài khi đang giữ khóa.
- Chờ người dùng nhập liệu trong vùng tới hạn.
- Tính toán tốn CPU không phụ thuộc snapshot sau khi đã lấy khóa.
- Chờ một thread khác cần chính khóa đó.
- Gọi callback tùy ý có thể tái nhập hoặc lấy thêm khóa theo thứ tự khác.

Một cách cải thiện là tính trước phần không phụ thuộc dữ liệu hiện tại, sau đó lấy khóa, đọc generation mới nhất, kiểm tra điều kiện, áp dụng thay đổi nhanh và ghi snapshot. Nếu phép tính phụ thuộc trạng thái hiện hành, phải tính lại bên trong khóa hoặc dùng version check để phát hiện snapshot đã cũ.

## 15. Tránh deadlock khi cập nhật nhiều tài nguyên

Nếu một thao tác cần khóa hai tài nguyên, các luồng phải lấy khóa theo cùng một thứ tự toàn cục. Nếu A lấy khóa X rồi chờ Y, trong khi B lấy Y rồi chờ X, cả hai có thể chờ nhau mãi.

~~~text
Thread A: lock X -----> chờ lock Y
Thread B: lock Y -----> chờ lock X
                    DEADLOCK
~~~

Quy tắc phổ biến là sắp xếp resource key theo thứ tự ổn định rồi lấy khóa theo thứ tự đó. Khi lỗi, nhả khóa theo thứ tự ngược lại bằng finally. Với lock striping, cần loại bỏ stripe trùng lặp trước khi lấy và sắp xếp theo chỉ số stripe.

Nếu cập nhật nhiều tệp phải commit như một đơn vị, khóa chỉ ngăn luồng trong JVM xen vào. Nó không tự cung cấp rollback sau crash. Cần journal, manifest generation hoặc giao thức giao dịch có thể phục hồi để xử lý trường hợp chỉ một phần các tệp đã được công bố.

## 16. Kiểm thử lost update bằng nhiều luồng

Một kiểm thử thực tế nên chạy nhiều luồng cùng tăng một bộ đếm và xác minh kết quả cuối bằng số thao tác thành công:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

int threadCount = 8;
int incrementsPerThread = 500;
ExecutorService pool = Executors.newFixedThreadPool(threadCount);
CountDownLatch ready = new CountDownLatch(threadCount);
CountDownLatch start = new CountDownLatch(1);
List<Future<?>> futures = new ArrayList<>();

for (int i = 0; i < threadCount; i++) {
    futures.add(pool.submit(() -> {
        ready.countDown();
        start.await();
        for (int n = 0; n < incrementsPerThread; n++) {
            store.increment();
        }
        return null;
    }));
}

ready.await();
start.countDown();
pool.shutdown();
try {
    for (Future<?> future : futures) {
        future.get(30, TimeUnit.SECONDS);
    }
} finally {
    pool.shutdownNow();
}

long expected = (long) threadCount * incrementsPerThread;
assertEquals(expected, readCounter(file));
~~~

Đây là phần thân kiểm thử minh họa, giả định store và file đã được khởi tạo, đồng thời assertEquals đến từ framework test. Future.get làm lỗi trong worker được truyền về test thread; nếu một tác vụ thất bại, test phải fail thay vì chỉ kiểm tra số cuối.

Nên chạy cùng bộ test với hai phiên bản:

- Phiên bản không có khóa để tái hiện lost update.
- Phiên bản có khóa bao phủ toàn bộ read-modify-write để xác minh số cuối bằng tổng thao tác thành công.

Không dựa vào việc test không tái hiện lỗi một lần để kết luận không có race condition. Dùng barrier/latch để tăng khả năng các luồng cùng đọc trạng thái trước khi ghi, lặp nhiều lần và kiểm tra invariants.

## 17. Kiểm thử version conflict và phục hồi lỗi

Ngoài bộ đếm, cần kiểm tra:

- Hai caller cùng expectedVersion: chỉ một caller được commit; caller còn lại nhận stale-version conflict.
- Writer bị IOException trước khi công bố: phiên bản cũ vẫn đọc được và caller không báo thành công.
- Move trả về lỗi hoặc trạng thái không rõ: lần tiếp theo probe target/temp và recovery trước khi retry.
- Reader chạy đồng thời: mỗi snapshot được giải mã trọn vẹn và checksum hợp lệ.
- Một luồng bị interrupt khi đang chờ khóa: tài nguyên không bị giữ vĩnh viễn.
- Hai resource key khác nhau: có thể chạy song song nếu không cùng stripe.
- Hai resource key trùng nhau: cập nhật được tuần tự hóa.
- Nhiều thao tác cùng sửa một nhóm file: journal/manifest không để lộ trạng thái nửa commit sau restart.

Đo cả throughput và thời gian chờ khóa. Nếu khóa quá rộng, tính đúng đắn có thể đạt nhưng độ đồng thời thấp. Hãy tối ưu phạm vi sau khi có test chứng minh không làm suy yếu invariants.

## 18. Ranh giới của khóa trong JVM

synchronized, ReentrantLock, ReadWriteLock và lock stripe chỉ phối hợp các luồng trong cùng JVM khi chúng dùng chung đúng đối tượng khóa. Một JVM khác có bản sao lock registry riêng và không nhìn thấy monitor hoặc ReentrantLock của tiến trình hiện tại.

Nếu nhiều tiến trình có thể cùng cập nhật:

- Dùng FileLock hoặc lock service chung với giao thức được tất cả writer tuân thủ.
- Dùng version/generation để phát hiện cập nhật cũ.
- Giữ operation journal và cơ chế recovery để xử lý crash.
- Cân nhắc một writer duy nhất cho mỗi kho dữ liệu.
- Nếu cần giao dịch nhiều bản ghi hoặc nhiều tệp phức tạp, cân nhắc storage engine có concurrency control và transaction log.

FileLock không tự biến thao tác read-modify-write thành giao dịch nếu chỉ khóa đoạn write. Khóa liên tiến trình cũng phải bao phủ toàn bộ chuỗi đọc, kiểm tra, tính và ghi.

## 19. Quy trình cập nhật an toàn đề xuất

Một thao tác cập nhật trong cùng JVM có thể theo trình tự:

1. Xác định resource key ổn định và lấy lock tương ứng.
2. Đọc snapshot hiện hành từ tệp, xác thực header/checksum và generation.
3. So sánh expectedVersion nếu caller gửi phiên bản đã đọc trước đó.
4. Tính trạng thái mới từ snapshot hiện hành; kiểm tra quy tắc nghiệp vụ.
5. Tăng generation bằng phép toán có kiểm tra tràn.
6. Serialize toàn bộ snapshot mới với version và checksum.
7. Ghi tệp tạm trong cùng thư mục, write đủ và force theo chính sách.
8. Công bố bằng atomic move đã được kiểm chứng trên provider.
9. Xác minh trạng thái commit khi cần; không trả thành công nếu kết quả chưa rõ.
10. Ghi nhận kết quả và nhả lock.

Đối với một thao tác chỉ sửa một trường, vẫn phải đọc phiên bản mới nhất bên trong khóa trước khi thay đổi. Không dùng object snapshot được giữ lâu trong cache làm nguồn ghi nếu chưa xác minh generation hiện hành.

## Kết luận

Để tránh mất cập nhật đã ghi, khóa phải bao phủ toàn bộ chuỗi đọc, sửa và ghi của cùng một tài nguyên. synchronized phù hợp với phạm vi đơn giản trong JVM; ReentrantLock và lock striping hỗ trợ điều khiển và mở rộng theo resource key. Version check giúp phát hiện caller dựa trên snapshot cũ, còn ghi tệp tạm, force và atomic replace bảo vệ quá trình công bố từng phiên bản. Những cơ chế này giải quyết các lớp vấn đề khác nhau: atomic rename không ngăn lost update, và khóa JVM không phối hợp nhiều tiến trình. Kiểm thử cạnh tranh, stale version, lỗi ghi và reader đồng thời là bằng chứng cần thiết để xác nhận các thay đổi không bị mất.
