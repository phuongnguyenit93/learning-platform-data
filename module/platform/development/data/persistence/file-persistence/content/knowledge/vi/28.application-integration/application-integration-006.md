# Quản lý một bộ ghi dùng chung và vòng đời tài nguyên

## 1. Vì sao ứng dụng cần một bộ ghi dùng chung?

Trong một ứng dụng sử dụng file store, nhiều thành phần có thể cùng cần ghi dữ liệu: service nghiệp vụ, consumer, scheduler, background worker và luồng audit. Nếu mỗi thành phần tự mở FileChannel và tự quản lý flush/close, ứng dụng sẽ có nhiều writer cạnh tranh trên cùng data root.

Cách làm đó tạo ra nhiều vấn đề:

- Thứ tự record khó dự đoán.
- Nhiều buffer có thể flush theo thời điểm khác nhau.
- Các component có thể đóng channel khi component khác vẫn đang ghi.
- Mỗi writer có thể áp dụng durability policy khác nhau.
- Số file descriptor tăng theo số component.
- Shutdown phải điều phối nhiều resource độc lập.
- Một lỗi ghi có thể khiến các writer khác tiếp tục ghi vào store đang ở trạng thái không an toàn.

Một bộ ghi dùng chung tạo ra một điểm quản lý thống nhất cho việc append, flush, đồng bộ thread, theo dõi lỗi và đóng tài nguyên. Các component nghiệp vụ gọi cùng một interface; writer chịu trách nhiệm sở hữu FileChannel và thực hiện protocol ghi.

## 2. “Dùng chung” có phạm vi nào?

Cần phân biệt ba phạm vi:

| Phạm vi | Cách chia sẻ | Cơ chế cần có |
| --- | --- | --- |
| Nhiều component trong một application context | Cùng nhận một instance qua dependency injection | Singleton scope và thread-safe API |
| Nhiều thread trong một JVM | Cùng gọi một instance | Lock, single-writer executor hoặc queue |
| Nhiều process/JVM cùng data root | Mỗi process có thể tạo instance riêng | Process lock hoặc một writer service độc quyền |

Một singleton trong Spring chỉ là singleton trong application context đó. Nó không tự ngăn một JVM khác hoặc một tiến trình quản trị mở cùng file.

Nếu kiến trúc yêu cầu chỉ một writer cho mỗi data root, phải thực thi quy tắc đó ở cấp process hoặc service. Không nhầm singleton scope với distributed singleton.

## 3. Xác định rõ ownership của tài nguyên

Một component phải sở hữu FileChannel và chịu trách nhiệm đóng nó. Các component khác chỉ được dùng interface ghi.

Mô hình ownership:

~~~text
Application lifecycle
       |
       v
SharedFileWriter (một instance)
       |
       +-- FileChannel dữ liệu
       |
       +-- FileChannel lock
       |
       +-- FileLock process ownership
       |
       +-- Buffer / writer executor (nếu dùng)
       |
       +-- Metrics và trạng thái lỗi
       |
       v
Data root
~~~

Không để mỗi service tự gọi FileChannel.open() trên cùng file. Không trả FileChannel nội bộ ra ngoài cho caller, vì caller có thể đổi position, đóng channel hoặc ghi byte không theo framing.

API công khai nên diễn tả thao tác nghiệp vụ như append, appendDurably, flush và close.

## 4. Thiết kế state machine cho writer

Writer cần có trạng thái rõ ràng:

| Trạng thái | Ý nghĩa | Hành động được phép |
| --- | --- | --- |
| NEW | Chưa mở tài nguyên | Chỉ được open |
| OPEN | Đã lấy ownership và sẵn sàng ghi | Append, flush |
| CLOSING | Đang ngừng nhận ghi và giải phóng tài nguyên | Chờ thao tác hiện hành kết thúc |
| CLOSED | Đã đóng bình thường | Không nhận ghi |
| FAILED | Có lỗi I/O khiến trạng thái dữ liệu không chắc chắn | Không nhận ghi mới; cần recovery |

Chuyển trạng thái thông thường:

~~~text
NEW -> OPEN -> CLOSING -> CLOSED
          |
          +------ lỗi I/O ------> FAILED -> CLOSING -> FAILED
~~~

Không cho phép một lời gọi append tự mở lại writer đã FAILED. Trước khi mở instance mới, phải chạy recovery protocol để kiểm tra record tail, checksum, manifest và trạng thái commit.

## 5. Mở writer trong giai đoạn startup

Startup nên thực hiện theo thứ tự:

1. Đọc và xác thực cấu hình data root.
2. Tạo thư mục cha cần thiết.
3. Xác minh filesystem và quyền truy cập.
4. Lấy process lock nếu chỉ cho phép một writer.
5. Chạy recovery/checkpoint cần thiết trước khi append.
6. Mở data file và đặt vị trí append an toàn.
7. Khởi tạo metrics và worker thread nếu có.
8. Đưa writer vào trạng thái OPEN.
9. Chỉ sau đó mới đánh dấu ứng dụng readiness.

Nếu writer chưa mở được, ứng dụng không nên nhận request cần ghi dữ liệu. Liveness và readiness là hai khái niệm khác nhau: process có thể còn sống nhưng chưa sẵn sàng phục vụ write.

## 6. Chia sẻ instance qua dependency injection

Trong ứng dụng Java, nên tạo writer ở composition root và inject vào component cần ghi.

Ví dụ với Spring:

~~~java
@Configuration
class StorageConfiguration {
    @Bean(destroyMethod = "close")
    SharedFileWriter sharedFileWriter(StorageProperties properties)
            throws IOException {
        return SharedFileWriter.open(
                properties.dataFile(),
                properties.writerLockFile());
    }
}

@Service
final class OrderEventStore {
    private final SharedFileWriter writer;

    OrderEventStore(SharedFileWriter writer) {
        this.writer = writer;
    }

    void append(byte[] encodedEvent) throws IOException {
        writer.appendDurably(encodedEvent);
    }
}
~~~

Spring quản lý một bean instance trong application context và gọi destroy method khi context đóng. Với framework khác, dùng lifecycle callback tương ứng.

Không tạo writer mới trong mỗi request, không dùng static field toàn cục để né dependency injection và không để service tự đóng writer mà nó chỉ mượn.

## 7. Không dùng static singleton để quản lý vòng đời

Static singleton thường gây khó khăn:

- Không biết ai tạo và ai phải đóng resource.
- Unit test khó thay data root hoặc dùng temporary directory.
- Nhiều application context có thể vô tình dùng chung trạng thái.
- Hot reload hoặc classloader mới có thể để lại resource cũ.
- Startup/shutdown không gắn với lifecycle của framework.
- Lỗi khởi tạo một lần có thể bị giữ lại trong suốt đời process.

Một instance được quản lý bởi application context giúp dependency, cấu hình, startup và shutdown có chủ sở hữu rõ ràng.

Nếu cần một registry, registry cũng phải có lifecycle và giới hạn rõ theo data root; không dùng map static không có cơ chế đóng.

## 8. Tuần tự hóa ghi từ nhiều thread

Một FileChannel có thể được dùng bởi nhiều thread, nhưng các thao tác dựa trên vị trí hiện tại của channel vẫn cần protocol đồng bộ. Hai thread cùng append bằng cách đọc size rồi đặt position có thể ghi chồng hoặc đảo thứ tự.

Các lựa chọn:

- Dùng một lock quanh toàn bộ thao tác append.
- Dùng một writer thread sở hữu channel.
- Dùng queue tuần tự hóa record trước khi ghi.
- Dùng batch writer có một commit boundary rõ.

Không chỉ khóa lệnh write riêng lẻ nếu việc encode header, payload, checksum và cập nhật sequence cũng cần cùng thứ tự.

Thứ tự được bảo đảm nên là thứ tự mà writer nhận command hoặc thứ tự sequence do storage engine cấp phát.

## 9. Mô hình single-writer thread

Một writer thread là lựa chọn dễ suy luận khi nhiều component ghi đồng thời:

~~~text
Service A ----\
Service B -----+--> bounded queue --> writer thread --> FileChannel
Scheduler -----/                         |
                                         v
                                  force / commit batch
                                         |
                                         v
                                  complete acknowledgements
~~~

Writer thread là chủ sở hữu duy nhất của FileChannel. Các producer chỉ gửi command bất biến vào queue.

Ưu điểm:

- Thứ tự append rõ ràng.
- Không có nhiều thread tranh chấp channel position.
- Có thể gom nhiều record thành một batch.
- Có thể áp dụng backpressure.
- Shutdown có thể ngừng nhận command rồi drain queue.

Queue phải có giới hạn. Queue vô hạn biến sự cố target chậm thành tăng heap không kiểm soát.

## 10. Backpressure khi writer chậm

Nếu producer nhanh hơn writer, backlog tăng. API cần có chính sách khi queue đầy:

- Block trong một thời hạn có giới hạn.
- Trả lỗi overload để caller retry theo policy.
- Giảm tốc consumer hoặc tạm dừng nhận request.
- Từ chối sớm các workload không quan trọng.
- Dùng quota riêng cho các nhóm ưu tiên nếu cần.

Không âm thầm bỏ record đã được caller coi là accepted. Cần phân biệt:

- REJECTED: writer chưa nhận nghĩa vụ ghi.
- ACCEPTED: command đã vào queue, nhưng chưa chắc đã durable.
- WRITTEN: byte đã được ghi qua FileChannel.
- DURABLE: force theo durability contract đã hoàn tất.

Tên trạng thái và API response phải làm rõ mức bảo đảm.

## 11. Phân biệt append và durable acknowledgement

Một lời gọi channel.write() thành công không đồng nghĩa dữ liệu đã bền vững sau mất điện.

Có thể cung cấp hai mức API:

~~~java
writer.append(frame);        // Đã chuyển byte tới FileChannel
writer.appendDurably(frame); // Ghi và force theo durability contract
~~~

Nếu ứng dụng xác nhận thành công cho người dùng sau append thường, nó có thể trả lời trước khi dữ liệu được force. Điều đó chỉ hợp lệ nếu nghiệp vụ chấp nhận durability window này.

Với dữ liệu quan trọng, chỉ trả durable acknowledgement sau khi force thành công. Nếu dùng group commit, nhiều record có thể cùng được xác nhận sau một lần force.

## 12. Group commit và flush policy

Force sau từng record đơn giản nhưng có thể giảm throughput. Group commit gom nhiều record:

1. Writer nhận một batch.
2. Ghi toàn bộ frame theo thứ tự.
3. Gọi force(true) theo policy.
4. Sau khi force thành công, hoàn tất acknowledgement cho mọi record trong batch.
5. Nếu force thất bại, không báo các record trong batch là durable.

Policy có thể là:

- Force từng record.
- Force theo batch size.
- Force theo khoảng thời gian tối đa.
- Force khi có record yêu cầu durability mạnh.
- Force trước khi publish manifest hoặc checkpoint.

Cần giới hạn thời gian chờ batch để không làm tăng latency vô hạn. Force semantics vẫn phụ thuộc filesystem, provider, thiết bị và cấu hình lưu trữ.

## 13. Record framing giúp recovery sau partial write

Nếu process dừng giữa một record, file có thể kết thúc bằng một tail chưa hoàn chỉnh. Record nên có framing, ví dụ:

~~~text
[length][sequence][payload][checksum]
~~~

Khi recovery:

- Đọc length và kiểm tra giới hạn trước khi cấp phát.
- Xác minh record có đủ payload và checksum.
- Chỉ chấp nhận frame hoàn chỉnh.
- Xác định tail cuối bị cắt theo format protocol.
- Truncate tail không hoàn chỉnh chỉ khi recovery policy cho phép.
- Force metadata sau truncate theo durability contract.
- Không tự bỏ qua lỗi ở giữa file như thể đó là tail bình thường.

Writer không tự quyết định record nào đã commit chỉ vì byte đã xuất hiện trong file. Commit marker, sequence và manifest cần xác định ranh giới hợp lệ.

## 14. Ngăn nhiều process cùng ghi data root

Một instance singleton trong JVM không bảo vệ file khỏi process khác.

Nếu kiến trúc yêu cầu một process writer, có thể dùng lock file ổn định:

- Mở lock file.
- Gọi FileChannel.tryLock().
- Nếu lock không lấy được, startup thất bại hoặc chuyển sang read-only theo policy.
- Giữ FileLock trong toàn bộ thời gian writer hoạt động.
- Chỉ release sau khi flush/close data channel.

Không xóa lock file khi process dừng. Các process cần khóa cùng một file identity ổn định; xóa rồi tạo lại lock file có thể khiến hai process khóa hai inode/file object khác nhau.

FileLock thường là advisory. Tất cả process phải tuân thủ protocol và cần kiểm tra semantics của filesystem, đặc biệt trên network filesystem.

## 15. Ví dụ Java 17 cho SharedFileWriter

Ví dụ sau minh họa một writer đồng bộ, có process lock, thread lock và trạng thái lỗi. frame đầu vào phải là một record đã được encode đầy đủ với length/checksum theo format của ứng dụng.

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.channels.OverlappingFileLockException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.Objects;
import java.util.concurrent.locks.ReentrantLock;

final class SharedFileWriter implements AutoCloseable {
    enum State {
        OPEN, CLOSING, CLOSED, FAILED
    }

    private final FileChannel dataChannel;
    private final FileChannel lockChannel;
    private final FileLock processLock;
    private final ReentrantLock gate = new ReentrantLock();

    private State state = State.OPEN;
    private IOException writeFailure;
    private IOException closeFailure;
    private boolean resourcesReleased;

    private SharedFileWriter(
            FileChannel dataChannel,
            FileChannel lockChannel,
            FileLock processLock) {
        this.dataChannel = dataChannel;
        this.lockChannel = lockChannel;
        this.processLock = processLock;
    }

    static SharedFileWriter open(Path dataFile, Path lockFile)
            throws IOException {

        Path data = Objects.requireNonNull(dataFile)
                .toAbsolutePath().normalize();
        Path lock = Objects.requireNonNull(lockFile)
                .toAbsolutePath().normalize();

        if (data.equals(lock) || data.getParent() == null
                || lock.getParent() == null) {
            throw new IOException("Data path và lock path không hợp lệ");
        }

        Files.createDirectories(data.getParent());
        Files.createDirectories(lock.getParent());

        FileChannel lockChannel = FileChannel.open(
                lock, StandardOpenOption.CREATE, StandardOpenOption.WRITE);
        FileLock processLock = null;
        FileChannel dataChannel = null;

        try {
            try {
                processLock = lockChannel.tryLock();
            } catch (OverlappingFileLockException alreadyLockedInJvm) {
                throw new IOException(
                        "Writer đã được mở trong JVM này",
                        alreadyLockedInJvm);
            }

            if (processLock == null) {
                throw new IOException("Data root đang có process writer khác");
            }

            dataChannel = FileChannel.open(
                    data, StandardOpenOption.CREATE, StandardOpenOption.WRITE);
            dataChannel.position(dataChannel.size());

            return new SharedFileWriter(
                    dataChannel, lockChannel, processLock);

        } catch (IOException | RuntimeException failure) {
            closeOnFailure(dataChannel, failure);
            closeOnFailure(processLock, failure);
            closeOnFailure(lockChannel, failure);
            throw failure;
        }
    }

    public void append(byte[] encodedFrame) throws IOException {
        appendInternal(encodedFrame, false);
    }

    public void appendDurably(byte[] encodedFrame) throws IOException {
        appendInternal(encodedFrame, true);
    }

    private void appendInternal(byte[] encodedFrame, boolean force)
            throws IOException {

        byte[] stableFrame = Objects.requireNonNull(encodedFrame).clone();
        if (stableFrame.length == 0) {
            throw new IllegalArgumentException("Record frame rỗng");
        }

        gate.lock();
        try {
            ensureOpen();

            try {
                writeFully(dataChannel, ByteBuffer.wrap(stableFrame));
                if (force) {
                    dataChannel.force(true);
                }
            } catch (IOException failure) {
                state = State.FAILED;
                writeFailure = failure;
                throw failure;
            }
        } finally {
            gate.unlock();
        }
    }

    public void flushDurably() throws IOException {
        gate.lock();
        try {
            ensureOpen();
            try {
                dataChannel.force(true);
            } catch (IOException failure) {
                state = State.FAILED;
                writeFailure = failure;
                throw failure;
            }
        } finally {
            gate.unlock();
        }
    }

    private void ensureOpen() throws IOException {
        if (state != State.OPEN) {
            throw new IOException(
                    "Writer không ở trạng thái OPEN: " + state,
                    writeFailure);
        }
    }

    private static void writeFully(
            FileChannel channel,
            ByteBuffer buffer) throws IOException {

        int zeroWrites = 0;
        while (buffer.hasRemaining()) {
            int count = channel.write(buffer);
            if (count < 0) {
                throw new IOException("Không thể hoàn tất record frame");
            }
            if (count == 0) {
                if (++zeroWrites > 16) {
                    throw new IOException("FileChannel write không tiến triển");
                }
                Thread.onSpinWait();
            } else {
                zeroWrites = 0;
            }
        }
    }

    @Override
    public void close() throws IOException {
        gate.lock();
        try {
            if (resourcesReleased) {
                if (closeFailure != null) {
                    throw closeFailure;
                }
                return;
            }

            State previous = state;
            state = State.CLOSING;
            IOException problem = null;

            // Chỉ force khi writer chưa rơi vào trạng thái lỗi.
            if (previous == State.OPEN) {
                try {
                    dataChannel.force(true);
                } catch (IOException failure) {
                    problem = failure;
                }
            }

            try {
                dataChannel.close();
            } catch (IOException failure) {
                problem = combine(problem, failure);
            }

            try {
                processLock.release();
            } catch (IOException failure) {
                problem = combine(problem, failure);
            }

            try {
                lockChannel.close();
            } catch (IOException failure) {
                problem = combine(problem, failure);
            }

            resourcesReleased = true;
            closeFailure = problem;
            state = (previous == State.FAILED || problem != null)
                    ? State.FAILED : State.CLOSED;

            if (problem != null) {
                throw problem;
            }
        } finally {
            gate.unlock();
        }
    }

    private static IOException combine(
            IOException first,
            IOException next) {
        if (first == null) {
            return next;
        }
        first.addSuppressed(next);
        return first;
    }

    private static void closeOnFailure(
            AutoCloseable resource,
            Throwable primary) {
        if (resource == null) {
            return;
        }
        try {
            resource.close();
        } catch (Exception closeError) {
            primary.addSuppressed(closeError);
        }
    }
}
~~~

Đây là mẫu minh họa đồng bộ, không phải một storage engine hoàn chỉnh. Production cần thêm recovery trước khi mở append, giới hạn kích thước frame, sequence allocation, checksum, manifest/commit protocol, metrics và test trên filesystem triển khai.

## 16. Hiểu giới hạn khi write thất bại giữa chừng

Một lần write có thể ghi được một phần frame rồi gặp IOException. Caller không thể suy ra rằng không có byte nào được ghi.

Khi xảy ra lỗi:

- Đánh dấu writer FAILED.
- Từ chối append mới.
- Không retry mù cùng record trên channel cũ.
- Ghi nhận operation ID và sequence để recovery đối chiếu.
- Khi restart, scan frame tail và commit metadata.
- Chỉ truncate phần tail theo recovery protocol đã được kiểm chứng.

Nếu caller retry bằng một record ID mới, có thể tạo duplicate. Dùng idempotency key hoặc transaction ID ổn định để reconciliation nhận diện lần ghi trước.

## 17. Close phải idempotent và đợi thao tác đang chạy

Close cần đồng bộ với append. Nếu append đang giữ lifecycle lock, close phải chờ thao tác đó kết thúc. Sau khi close chuyển state sang CLOSING, mọi append mới phải bị từ chối.

Các đặc tính cần có:

- Gọi close nhiều lần không giải phóng resource hai lần.
- Close không chạy song song với write.
- Force được thực hiện trước khi đóng nếu writer vẫn ở trạng thái khỏe.
- Mọi resource được giải phóng kể cả khi một bước close lỗi.
- Lỗi close được trả về hoặc ghi nhận, không bị nuốt.
- FAILED không được chuyển ngược thành OPEN.

Không giữ lifecycle lock trong lúc chờ một tác vụ bên ngoài không có timeout. Nếu dùng queue, bước drain phải có deadline và cancellation policy.

## 18. Graceful shutdown theo thứ tự

Một shutdown an toàn có thể thực hiện:

1. Đánh dấu ứng dụng unready để không nhận write request mới.
2. Ngừng scheduler và consumer tạo thêm record.
3. Ngừng nhận command mới vào writer queue.
4. Chờ request đang chạy hoàn tất trong thời hạn cấu hình.
5. Drain các command đã được accept.
6. Force batch cuối theo durability policy.
7. Ghi checkpoint/commit marker nếu protocol yêu cầu.
8. Đóng data channel.
9. Release process lock.
10. Đóng lock channel và các resource phụ trợ.
11. Đánh dấu ứng dụng terminated.

Không release process lock trước khi data channel đã được xử lý và đóng. Nếu process khác lấy lock rồi append trong khi writer cũ vẫn flush, hai writer có thể gây hỏng thứ tự hoặc metadata.

## 19. Shutdown timeout và thao tác chưa hoàn tất

Ứng dụng thường có shutdown deadline. Nếu drain queue không hoàn tất trong thời gian đó, cần một policy rõ:

- Tiếp tục chờ nếu dữ liệu quan trọng và orchestrator cho phép.
- Báo shutdown failure và giữ trạng thái chưa sạch.
- Hủy command chưa được writer nhận nếu contract cho phép.
- Không báo durable cho command chưa force.
- Giữ journal để recovery có thể tìm lại nghĩa vụ chưa hoàn tất.

Không đánh dấu queue là drained chỉ vì đã gọi shutdown. Phải kiểm tra số command accepted, completed và failed.

Với orchestrator, thời gian graceful termination phải lớn hơn thời gian drain/force dự kiến ở tải cao điểm và có khoảng dự phòng.

## 20. Shutdown hook không thay thế lifecycle manager

Java shutdown hook hữu ích như lớp bảo vệ cuối, nhưng không đảm bảo chạy trong mọi tình huống:

- Process bị kill cưỡng bức.
- Máy mất điện.
- Kernel crash.
- Runtime bị terminate ngay.
- Hook bị treo hoặc tranh chấp với thread khác.

Hãy dùng lifecycle callback của framework hoặc service manager làm đường shutdown chính. Shutdown hook chỉ là best effort và không được thay thế WAL, recovery hay atomic commit protocol.

## 21. Tích hợp với lifecycle của Spring

Với Spring, bean có thể khai báo destroy method để context gọi close:

~~~java
@Bean(destroyMethod = "close")
SharedFileWriter sharedFileWriter(StorageProperties properties)
        throws IOException {
    return SharedFileWriter.open(
            properties.dataFile(),
            properties.writerLockFile());
}
~~~

Các service nhận writer qua constructor injection. Không để từng service gọi close khi nó dừng; writer chỉ đóng khi application context kết thúc.

Nếu cần dừng consumer trước writer, khai báo lifecycle ordering hoặc một coordinator để dừng producer, drain queue rồi mới đóng writer. Không dựa vào thứ tự ngẫu nhiên của bean destruction.

## 22. Resource ownership khi có nhiều component

Một component dùng writer chỉ sở hữu lời gọi API, không sở hữu resource nội bộ.

Quy ước:

| Component | Trách nhiệm |
| --- | --- |
| Application lifecycle coordinator | Startup/shutdown và readiness |
| SharedFileWriter | FileChannel, lock, force và trạng thái |
| Business service | Tạo record và xử lý kết quả |
| Queue/producer | Backpressure và command lifecycle |
| Recovery manager | Kiểm tra dữ liệu trước khi mở writer |
| Metrics collector | Đọc trạng thái và số liệu, không đóng writer |

Không expose phương thức getFileChannel() cho service bên ngoài. Nếu cần đọc dữ liệu, dùng reader riêng có lifecycle riêng.

## 23. Tách writer và reader

Reader thường có lifetime khác writer. Một reader có thể giữ snapshot hoặc channel mở trong khi writer tiếp tục append.

Nên có:

- Shared writer quản lý append.
- Reader factory mở channel read-only theo snapshot.
- Snapshot/manifest xác định generation và sequence mà reader được phép thấy.
- Reader lease hoặc pin để cleanup không xóa file còn được dùng.
- Reader close độc lập với writer close.

Không để một component đọc trực tiếp bằng channel writer vì có thể làm thay đổi position hoặc vi phạm synchronization.

Nếu writer shutdown, reader đang mở có thể tiếp tục đọc generation bất biến theo policy; behavior cần được định nghĩa rõ.

## 24. Rotation và thay đổi cấu hình writer

Nếu data file cần rotate hoặc chuyển generation, không thay channel đang mở bằng một biến mới rồi bỏ quên channel cũ.

Một rotation an toàn thường gồm:

1. Ngừng nhận write vào generation hiện tại.
2. Drain queue.
3. Force và seal segment.
4. Ghi manifest/checkpoint.
5. Publish generation/segment mới.
6. Mở channel mới.
7. Chuyển writer state sang generation mới.
8. Chỉ cleanup segment cũ sau khi không còn reader/backup dependency.

Nếu đổi data root hoặc lock path, thường nên tạo một writer lifecycle mới sau khi instance cũ đóng sạch. Không thay cấu hình giữa lúc có write đang chạy.

## 25. Thứ tự khóa và tránh deadlock

Nếu writer dùng nhiều lock, cần quy định thứ tự lấy lock. Ví dụ:

~~~text
Application lifecycle lock
          |
          v
Writer queue admission
          |
          v
Writer state lock
          |
          v
FileChannel operation
~~~

Không có callback từ writer gọi ngược vào component đang giữ application lifecycle lock nếu callback đó lại chờ writer. Tránh giữ lock trong lúc gọi network, KMS hoặc service ngoài.

Không lấy lock file trong lúc đã mở data file rồi lại lấy một lock khác theo thứ tự ngược ở code path khác. Viết rõ lock ordering và kiểm thử shutdown đồng thời với append.

## 26. Metrics theo dõi vòng đời writer

Một số metric hữu ích:

| Metric | Loại | Ý nghĩa |
| --- | --- | --- |
| file_writer_state | Gauge/enum | NEW, OPEN, CLOSING, CLOSED, FAILED |
| file_writer_open_total | Counter | Số lần writer được mở |
| file_writer_close_total | Counter | Số lần writer đóng |
| file_writer_active | Gauge | Writer đang hoạt động |
| file_writer_append_total | Counter | Số record append |
| file_writer_append_failures_total | Counter | Số lần append lỗi |
| file_writer_force_total | Counter | Số lần force |
| file_writer_force_duration_seconds | Histogram | Thời gian force |
| file_writer_queue_depth | Gauge | Số command đang chờ |
| file_writer_queue_rejected_total | Counter | Số command bị từ chối |
| file_writer_in_flight | Gauge | Số command đang xử lý |
| file_writer_shutdown_drain_seconds | Histogram | Thời gian drain khi shutdown |
| file_writer_lock_acquire_failures_total | Counter | Số lần không lấy được process lock |

Không dùng data path hoặc record ID làm metric label. Chi tiết cụ thể nên nằm trong structured log với quyền truy cập phù hợp.

## 27. Kiểm thử lifecycle và concurrency

Một test matrix tối thiểu:

| Tình huống | Kết quả cần xác minh |
| --- | --- |
| Hai service inject cùng bean | Cùng dùng một writer instance |
| Nhiều thread append | Frame không bị interleave |
| Append đồng thời close | Close đợi write hiện hành; write mới bị từ chối |
| Gọi close hai lần | Không double-close hoặc lỗi ngoài dự kiến |
| Writer lock đã bị process khác giữ | Startup thất bại hoặc read-only theo policy |
| Lỗi write giữa frame | Writer FAILED; recovery nhận diện tail |
| Force thất bại | Không trả durable acknowledgement |
| Queue đầy | Backpressure/reject đúng contract |
| Shutdown có command đang chờ | Drain hoặc báo timeout chính xác |
| Crash trước force | Record không được coi là durable |
| Crash sau force trước response | Retry không tạo duplicate |
| Lock release thất bại | Báo lỗi và không tuyên bố shutdown sạch |

Dùng temporary directory cho unit/integration test và chạy thêm trên filesystem/provider gần production. Test FileLock trên network filesystem riêng nếu deployment dùng loại filesystem đó.

## 28. Tích hợp với deployment nhiều instance

Nếu ứng dụng chạy nhiều replica, mỗi replica có thể tạo application context và một SharedFileWriter riêng.

Các lựa chọn kiến trúc:

- Một replica được chỉ định làm writer owner.
- Một writer service độc lập nhận command từ các application replica.
- Mỗi process ghi log riêng rồi merge theo protocol.
- Một shared filesystem với FileLock nếu semantics đã được xác minh và mọi process tuân thủ.

Không mount cùng data root cho nhiều pod rồi giả định singleton bean bảo vệ dữ liệu. Khi writer owner đổi, cần protocol fencing/lease hoặc lock để tránh hai owner cùng hoạt động trong khoảng chuyển giao.

Readiness của instance không sở hữu writer phải phản ánh đúng vai trò: nó có thể sẵn sàng xử lý request đọc hoặc gửi command tới writer service.

## 29. Runbook khi writer không đóng hoặc không mở được

Khi startup không lấy được lock:

1. Xác định process owner và data root.
2. Kiểm tra lock file identity và filesystem.
3. Xác minh process cũ còn hoạt động hay đang shutdown.
4. Không xóa lock file để ép startup.
5. Nếu owner đã chết, xác minh OS đã release lock.
6. Chạy recovery trước khi mở writer mới.

Khi shutdown bị treo:

1. Kiểm tra queue depth và in-flight command.
2. Kiểm tra thread dump và I/O đang chờ.
3. Xác định force hoặc close có bị filesystem chậm không.
4. Kiểm tra process lock vẫn được giữ.
5. Thu thập lỗi và trạng thái recovery.
6. Chỉ terminate cưỡng bức theo incident procedure; sau đó chạy recovery.

Không coi việc process biến mất là bằng chứng dữ liệu đã được flush. Recovery phải xác định commit point từ log/manifest.

## 30. Checklist trước khi đưa shared writer vào production

| Câu hỏi | Bằng chứng cần có |
| --- | --- |
| Có đúng một owner cho mỗi data root không? | DI scope và process lock |
| FileChannel có bị expose ra ngoài không? | API ownership rõ |
| Thread ghi có được tuần tự hóa không? | Lock hoặc single-writer executor |
| Queue có giới hạn không? | Backpressure policy |
| Append và durable ACK có phân biệt không? | API contract |
| Record có framing và checksum không? | Recovery protocol |
| Write/force failure có chuyển FAILED không? | State machine |
| Close có đợi in-flight write không? | Concurrency test |
| Close có idempotent không? | Lifecycle test |
| Startup có recovery trước append không? | Startup sequence |
| Process lock có được giữ tới khi đóng data channel không? | Lock lifecycle |
| Shutdown có drain và force không? | Graceful shutdown test |
| Shutdown timeout có policy không? | Deployment configuration |
| Multi-process/multi-instance đã được xử lý chưa? | Integration test |
| Có metrics queue, force, failure và drain không? | Dashboard/alert |
| Đã thử crash và restart trên filesystem đích chưa? | Recovery evidence |

Quản lý một bộ ghi dùng chung là bài toán ownership và lifecycle xuyên suốt ứng dụng. Khi một instance được tạo ở startup, chia sẻ qua dependency injection, tuần tự hóa ghi, phân biệt append với durable acknowledgement, giữ process lock và đóng sau khi drain, các component có thể ghi vào file store theo một hợp đồng nhất quán. Nếu lỗi I/O làm trạng thái không chắc chắn, writer phải dừng nhận ghi và để recovery xác định commit point trước khi mở lại; điều này giúp ứng dụng tránh ghi tiếp trên một file có tail chưa được xác minh.
