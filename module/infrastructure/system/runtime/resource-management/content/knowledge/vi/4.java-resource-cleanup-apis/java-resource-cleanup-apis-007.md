# Thiết kế lớp quản lý tài nguyên có trạng thái vòng đời rõ ràng

Một lớp quản lý tài nguyên trong Java cần thể hiện rõ tài nguyên đang ở trạng thái nào, thao tác nào được phép tại thời điểm đó và ai chịu trách nhiệm kết thúc vòng đời. Nếu trạng thái chỉ được ngầm hiểu qua một biến null hoặc qua việc gọi close ở nhiều nơi, ứng dụng rất dễ gặp lỗi dùng tài nguyên sau khi đóng, giải phóng hai lần, rò rỉ khi khởi tạo dở dang hoặc shutdown trong lúc tác vụ khác vẫn đang sử dụng.

Quản lý vòng đời là một phần quan trọng của quản lý tài nguyên runtime. Phạm vi có thể là một FileChannel, socket, connection pool, thread pool, direct buffer, bộ đệm hoặc một component tổng hợp nhiều tài nguyên. Một thiết kế rõ ràng giúp ứng dụng cấp phát và thu hồi đúng thời điểm, đặt timeout, giới hạn tải, theo dõi chỉ số JVM/container và xử lý nghẽn hoặc rò rỉ.

Bài học tập trung vào cách thiết kế lớp quản lý tài nguyên có trạng thái tường minh: mô hình trạng thái, hợp đồng API, khởi tạo an toàn, close có kiểm soát, xử lý đồng thời, cleanup nhiều tài nguyên và quan sát lỗi trong vận hành.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Xác định các trạng thái trong vòng đời của một resource manager và các chuyển trạng thái hợp lệ.
- Thiết kế factory hoặc phương thức start để không công khai đối tượng chưa khởi tạo hoàn chỉnh.
- Kiểm tra trạng thái trước khi thực hiện thao tác và xác định hành vi khi gọi API sai thời điểm.
- Cài đặt close an toàn, có tính lặp lại theo hợp đồng và có xử lý lỗi cleanup.
- Bảo vệ tài nguyên khi nhiều thread cùng sử dụng hoặc khi shutdown diễn ra đồng thời.
- Thu hồi nhiều tài nguyên theo thứ tự ngược với thứ tự cấp phát và bảo toàn các exception.
- Kiểm thử vòng đời ở các đường thành công, thất bại, timeout, cancellation và shutdown.

## 1. Vì sao lớp quản lý tài nguyên cần trạng thái rõ ràng?

Một resource manager thường làm nhiều việc hơn việc giữ một tham chiếu đến đối tượng Java. Nó có thể:

- Mở file hoặc socket và giữ handle trong suốt thời gian hoạt động.
- Tạo connection pool, thread pool hoặc buffer pool.
- Cấp phát direct memory hoặc native resource.
- Điều phối nhiều tác vụ cùng sử dụng một tài nguyên.
- Từ chối thao tác mới khi đang shutdown.
- Đóng các tài nguyên con theo thứ tự phù hợp.
- Ghi nhận lỗi khởi tạo, lỗi hoạt động và lỗi giải phóng.

Ví dụ, một lớp quản lý socket có thể nhận lệnh gửi dữ liệu trước khi socket được kết nối, hoặc một thread khác có thể gọi close trong lúc một thao tác ghi vẫn đang chạy. Nếu lớp không xác định trạng thái và quy tắc chuyển trạng thái, kết quả phụ thuộc vào thứ tự thread chạy và thường khó tái hiện.

Một lớp tốt cần trả lời được bốn câu hỏi:

1. Tài nguyên đã sẵn sàng để sử dụng chưa?
2. Có được phép nhận thêm thao tác mới không?
3. Có thao tác nào đang sử dụng tài nguyên khi close được gọi không?
4. Nếu khởi tạo hoặc giải phóng thất bại, đối tượng còn có thể được sử dụng hay phải chuyển sang trạng thái lỗi?

Trạng thái là một phần của hợp đồng API. Nó không chỉ dùng để ghi log. Mỗi trạng thái phải gắn với những thao tác được phép, những thao tác bị từ chối và trách nhiệm cleanup cụ thể.

## 2. Mô hình trạng thái vòng đời

Một mô hình phổ biến cho resource manager gồm các trạng thái:

| Trạng thái | Ý nghĩa | Thao tác được phép |
|---|---|---|
| NEW | Đối tượng đã được tạo nhưng tài nguyên chưa được mở | Gọi start/open hoặc close nếu thiết kế cho phép đóng trước khi mở |
| OPENING | Đang cấp phát và cấu hình tài nguyên | Chỉ luồng khởi tạo thực hiện công việc nội bộ |
| OPEN | Tài nguyên đã sẵn sàng | Thực hiện các thao tác được lớp hỗ trợ |
| CLOSING | Đang ngừng nhận việc và thu hồi tài nguyên | Từ chối thao tác mới; chỉ cleanup tiếp tục |
| CLOSED | Đã đóng thành công | Chỉ cho phép truy vấn trạng thái hoặc thao tác hậu đóng được tài liệu quy định |
| FAILED | Khởi tạo hoặc cleanup thất bại, trạng thái sử dụng không còn đáng tin cậy | Từ chối sử dụng; cần chính sách xử lý lỗi rõ ràng |

Không phải mọi lớp đều cần đủ sáu trạng thái. Một wrapper được tạo từ một FileChannel đã mở có thể chỉ cần OPEN, CLOSING, CLOSED và FAILED. Một service có phương thức start riêng có thể cần NEW và OPENING. Chỉ thêm trạng thái khi nó biểu diễn một giai đoạn có hành vi khác biệt.

Một sơ đồ chuyển trạng thái tham khảo:

~~~mermaid
stateDiagram-v2
    [*] --> NEW
    NEW --> OPENING: start
    OPENING --> OPEN: cấp phát thành công
    OPENING --> FAILED: cấp phát thất bại
    NEW --> CLOSED: close trước start
    OPEN --> CLOSING: close
    CLOSING --> CLOSED: cleanup thành công
    CLOSING --> FAILED: cleanup thất bại
    OPEN --> FAILED: lỗi nghiêm trọng theo hợp đồng
    CLOSED --> [*]
    FAILED --> [*]
~~~

Các chuyển trạng thái cần được định nghĩa trước khi viết code:

- NEW chỉ chuyển sang OPENING một lần nếu lớp không hỗ trợ restart.
- OPENING chỉ chuyển sang OPEN sau khi mọi tài nguyên bắt buộc đã được tạo và cấu hình thành công.
- OPEN chuyển sang CLOSING khi bắt đầu shutdown.
- CLOSING chuyển sang CLOSED khi cleanup hoàn tất.
- Nếu khởi tạo hoặc cleanup thất bại, chuyển sang FAILED và giữ thông tin lỗi để chẩn đoán.
- CLOSED là trạng thái kết thúc. Muốn mở lại tài nguyên, thông thường tạo một instance mới.

Cần phân biệt lỗi của một thao tác với lỗi vòng đời. Một truy vấn thất bại do dữ liệu không hợp lệ không nhất thiết làm resource manager chuyển sang FAILED. Chỉ chuyển trạng thái khi lỗi khiến tài nguyên không còn sử dụng an toàn hoặc lớp không thể tiếp tục bảo đảm hợp đồng. Nếu lỗi chỉ ảnh hưởng một request, ghi nhận lỗi ở request đó và giữ trạng thái OPEN nếu tài nguyên vẫn hợp lệ.

### Trạng thái và bất biến

Mỗi trạng thái nên có các bất biến (invariant) rõ ràng:

- OPEN: tất cả tài nguyên bắt buộc đã được cấp phát; các cấu hình cần thiết đã hoàn tất; lớp có thể nhận thao tác.
- CLOSING: không nhận thao tác mới; những thao tác đã được chấp nhận đang hoàn tất hoặc bị hủy theo chính sách.
- CLOSED: tài nguyên đã được giải phóng hoặc trả về owner tương ứng; không còn quyền sử dụng hợp lệ.
- FAILED: lớp không nhận thao tác nghiệp vụ; lỗi gốc và lỗi cleanup được lưu để quan sát.
- NEW: chưa công khai handle có thể sử dụng và chưa có tài nguyên con nào bị bỏ lại ngoài kiểm soát.

Bất biến giúp review code dễ hơn. Khi một phương thức thay đổi trạng thái, cần kiểm tra nó có giữ được tất cả bất biến hay không, kể cả khi có exception.

## 3. Xác định hợp đồng của lớp trước khi triển khai

Trước khi viết resource manager, hãy xác định:

**Ownership:** lớp tự tạo và sở hữu tài nguyên, hay nhận một tài nguyên mượn từ caller? Nếu lớp nhận ownership, close của lớp phải kết thúc vòng đời tài nguyên. Nếu chỉ mượn, close của lớp không được đóng tài nguyên do caller sở hữu.

**Thời điểm sẵn sàng:** constructor trả về một đối tượng đã OPEN, hay caller phải gọi start? Với tài nguyên cần nhiều bước khởi tạo, factory method thường dễ bảo đảm đối tượng chỉ được trả ra sau khi khởi tạo thành công.

**Khả năng restart:** đối tượng có thể start lại sau close không? Nếu không, ghi rõ vòng đời một lần. Không nên âm thầm tái sử dụng một instance đã CLOSED.

**Hành vi close lặp lại:** close lần thứ hai là no-op, trả lỗi hay báo trạng thái? Với phần lớn lớp triển khai AutoCloseable, close idempotent thường dễ dùng hơn, nhưng phải xác định rõ cách xử lý nếu lần close đầu tiên thất bại.

**Đồng thời:** nhiều thread được gọi đồng thời không? close có chờ thao tác đang chạy không? Thao tác đang chờ I/O có thể bị hủy không? Một tài nguyên thread-safe không có nghĩa toàn bộ wrapper tự động thread-safe.

**Lỗi cleanup:** nếu đóng một tài nguyên con thất bại, lớp có tiếp tục đóng các tài nguyên còn lại không? Lỗi đầu tiên và các lỗi tiếp theo được báo cáo như thế nào?

**Shutdown:** lớp dừng nhận việc mới ngay khi nào, chờ tối đa bao lâu và xử lý task còn tồn tại ra sao?

Những quyết định này phải nhất quán giữa code, tài liệu API và cách component khác sử dụng lớp.

## 4. Khởi tạo an toàn và tránh công khai đối tượng dở dang

Một constructor có thể cấp phát nhiều tài nguyên. Nếu bước thứ ba thất bại sau khi hai tài nguyên đầu đã được mở, hai tài nguyên đầu phải được giải phóng. Nếu đối tượng đã được đưa vào registry hoặc chia sẻ cho thread khác trước khi khởi tạo xong, consumer có thể nhìn thấy trạng thái không hoàn chỉnh.

Có hai cách tổ chức thường gặp:

- Dùng factory method để cấp phát toàn bộ tài nguyên trong biến cục bộ, chỉ tạo và trả về manager sau khi mọi bước bắt buộc thành công.
- Dùng NEW/OPENING/OPEN nếu component cần vòng đời start riêng; không cho consumer gọi thao tác nghiệp vụ trước trạng thái OPEN.

Ví dụ factory mở hai file và chỉ tạo manager sau khi cả hai đã sẵn sàng:

~~~java
public final class FilePair implements AutoCloseable {
    private final FileChannel data;
    private final FileChannel index;
    private enum State { OPEN, CLOSING, CLOSED, FAILED }
    private State state = State.OPEN;
    private IOException closeFailure;

    private FilePair(FileChannel data, FileChannel index) {
        this.data = data;
        this.index = index;
    }

    public static FilePair open(Path dataPath, Path indexPath)
            throws IOException {
        FileChannel data = FileChannel.open(
            dataPath, StandardOpenOption.READ);

        FileChannel index = null;
        try {
            index = FileChannel.open(indexPath, StandardOpenOption.READ);
            return new FilePair(data, index);
        } catch (IOException | RuntimeException failure) {
            if (index != null) {
                try {
                    index.close();
                } catch (IOException cleanupFailure) {
                    failure.addSuppressed(cleanupFailure);
                }
            }
            try {
                data.close();
            } catch (IOException cleanupFailure) {
                failure.addSuppressed(cleanupFailure);
            }
            throw failure;
        }
    }

    @Override
    public synchronized void close() throws IOException {
        if (state == State.CLOSED) {
            return;
        }
        if (state == State.FAILED) {
            throw new IOException("Previous cleanup failed", closeFailure);
        }
        state = State.CLOSING;

        IOException failure = null;
        try {
            index.close();
        } catch (IOException exception) {
            failure = exception;
        }

        try {
            data.close();
        } catch (IOException exception) {
            if (failure == null) {
                failure = exception;
            } else {
                failure.addSuppressed(exception);
            }
        }

        if (failure != null) {
            closeFailure = failure;
            state = State.FAILED;
            throw failure;
        }
        state = State.CLOSED;
    }
}
~~~

Ví dụ minh họa ba nguyên tắc. Thứ nhất, manager chỉ được tạo sau khi cả hai channel mở thành công. Thứ hai, nếu mở index thất bại, channel data đã mở trước đó vẫn được đóng và lỗi cleanup được gắn vào lỗi khởi tạo bằng addSuppressed. Thứ ba, close chuyển trạng thái sang CLOSING trước khi dọn dẹp, chỉ sang CLOSED khi cả hai channel đã đóng thành công và sang FAILED nếu có lỗi.

Trong code sản phẩm, cần xem xét cả lỗi nghiêm trọng như Error và chính sách cleanup tương ứng. Không nên bắt mọi Throwable rồi tiếp tục chạy ứng dụng như bình thường. Nếu khởi tạo thất bại, caller phải nhận được lỗi gốc; các lỗi dọn dẹp cần được giữ lại để điều tra.

Nếu tài nguyên được mở trong constructor, hãy bảo đảm constructor không để lại tài nguyên đã cấp phát khi ném exception. Factory method thường giúp việc rollback rõ ràng hơn vì mỗi bước acquire có một điểm cleanup tương ứng.

## 5. Kiểm tra trạng thái trước khi thao tác

Một phương thức nghiệp vụ chỉ nên chạy khi manager đang ở trạng thái cho phép. Việc kiểm tra cần diễn ra đồng bộ với thao tác để tránh tình huống thread A kiểm tra OPEN, thread B đóng tài nguyên, rồi thread A tiếp tục sử dụng handle đã đóng.

Ví dụ wrapper đơn giản cho FileChannel:

~~~java
public final class ManagedFile implements AutoCloseable {
    public enum State {
        OPEN, CLOSING, CLOSED, FAILED
    }

    private final FileChannel channel;
    private State state = State.OPEN;
    private IOException closeFailure;

    private ManagedFile(FileChannel channel) {
        this.channel = channel;
    }

    public static ManagedFile open(Path path) throws IOException {
        FileChannel channel = FileChannel.open(
            path, StandardOpenOption.READ);
        return new ManagedFile(channel);
    }

    public synchronized int read(ByteBuffer destination)
            throws IOException {
        ensureOpen();
        return channel.read(destination);
    }

    private void ensureOpen() throws ClosedChannelException {
        if (state != State.OPEN) {
            throw new ClosedChannelException();
        }
    }

    public synchronized State state() {
        return state;
    }

    @Override
    public synchronized void close() throws IOException {
        if (state == State.CLOSED) {
            return;
        }
        if (state == State.FAILED) {
            throw new IOException(
                "Resource cleanup previously failed", closeFailure);
        }

        state = State.CLOSING;
        try {
            channel.close();
            state = State.CLOSED;
        } catch (IOException exception) {
            closeFailure = exception;
            state = State.FAILED;
            throw exception;
        }
    }
}
~~~

Trong ví dụ, read và close cùng dùng synchronized trên một instance. Vì vậy close đợi thao tác read đang giữ monitor kết thúc; sau khi close chuyển trạng thái, thao tác read mới sẽ thấy trạng thái khác OPEN và bị từ chối. Gọi close lần nữa sau khi đóng thành công là no-op.

Đây là thiết kế đơn giản, phù hợp khi thao tác ngắn hoặc cần tuần tự hóa. Vì read giữ monitor trong suốt I/O, nhiều thread đọc cùng lúc cũng bị tuần tự hóa. Nếu I/O có thể kéo dài hoặc cần xử lý song song, hãy dùng cơ chế điều phối đồng thời phù hợp thay vì mở rộng synchronized một cách tùy tiện.

Trong ví dụ, nếu close ném IOException, state chuyển sang FAILED. Lần close sau báo lại rằng lần cleanup trước đã thất bại; lớp không tự giả định có thể thử close lần nữa. Một số API có close idempotent và cho phép retry, nhưng quyết định đó phải dựa trên hợp đồng của resource cụ thể.

## 6. Idempotent close và ý nghĩa của trạng thái CLOSED

Idempotent nghĩa là gọi một thao tác nhiều lần có cùng hiệu quả cuối như gọi một lần. Với AutoCloseable, close idempotent thường giúp caller viết cleanup an toàn ở nhiều đường thoát:

~~~java
try (ManagedFile file = ManagedFile.open(path)) {
    process(file);
}
~~~

Nếu code có một đường cleanup khác cũng gọi close, close idempotent tránh giải phóng lặp lại khi lần đầu đã thành công. Tuy vậy, cần phân biệt:

- Close lần đầu thành công: trạng thái chuyển CLOSED.
- Close lần đầu thất bại: trạng thái phải thể hiện cleanup không hoàn tất hoặc kết quả không chắc chắn.
- Close được gọi khi đang CLOSING: thread gọi phải chờ, trả về theo hợp đồng hoặc nhận trạng thái đang đóng.
- Close được gọi sau CLOSED: thường là no-op.
- Close được gọi sau FAILED: chỉ retry nếu resource API cho phép và lớp đã thiết kế rõ cơ chế retry.

Không nên đặt state = CLOSED trước khi cleanup thực sự hoàn tất nếu CLOSED được định nghĩa là tài nguyên đã được giải phóng thành công. Nếu cần ngăn thao tác mới ngay lập tức, dùng CLOSING trước, sau đó chỉ chuyển CLOSED khi cleanup xong.

Idempotence của wrapper cũng không tự làm mọi thao tác cleanup an toàn. Ví dụ, hai lần trả cùng một buffer về pool có thể khiến pool cấp cùng buffer cho hai borrower. Wrapper phải kiểm soát trạng thái lease để release chỉ xảy ra đúng một lần.

## 7. Quản lý đồng thời giữa thao tác và close

Đây là phần quan trọng nhất khi resource manager được dùng từ nhiều thread. Có ba câu hỏi cần giải quyết:

1. close có được phép bắt đầu khi một thao tác đang chạy không?
2. thao tác mới có được bắt đầu sau khi close đã được yêu cầu không?
3. close có chờ thao tác hiện tại kết thúc hay chủ động hủy chúng?

Với tài nguyên có thao tác ngắn, synchronized có thể đủ. Với nhiều thao tác đọc song song và một thao tác close độc quyền, có thể dùng ReentrantReadWriteLock:

- Mỗi thao tác sử dụng tài nguyên lấy read lock, kiểm tra trạng thái OPEN và thực hiện thao tác.
- close lấy write lock; write lock chỉ được cấp sau khi các reader đang chạy nhả lock.
- Khi write lock đã được cấp, close chuyển trạng thái CLOSING, đóng resource rồi chuyển CLOSED hoặc FAILED.
- Dùng lock công bằng có thể giảm tình trạng reader mới liên tục chen trước writer đang chờ.

Ví dụ khung điều phối:

~~~java
private final ReentrantReadWriteLock lifecycleLock =
    new ReentrantReadWriteLock(true);

private volatile State state = State.OPEN;

public <T> T use(ResourceOperation<T> operation) throws IOException {
    Lock readLock = lifecycleLock.readLock();
    readLock.lock();
    try {
        if (state != State.OPEN) {
            throw new ClosedChannelException();
        }
        return operation.run(channel);
    } finally {
        readLock.unlock();
    }
}

@Override
public void close() throws IOException {
    Lock writeLock = lifecycleLock.writeLock();
    writeLock.lock();
    try {
        if (state == State.CLOSED) {
            return;
        }
        if (state == State.FAILED) {
            throw new IOException("Previous cleanup failed", closeFailure);
        }

        state = State.CLOSING;
        try {
            channel.close();
            state = State.CLOSED;
        } catch (IOException exception) {
            closeFailure = exception;
            state = State.FAILED;
            throw exception;
        }
    } finally {
        writeLock.unlock();
    }
}
~~~

ResourceOperation là functional interface do lớp định nghĩa, nhận channel và có thể ném IOException. Đây là khung minh họa; code hoàn chỉnh cần định nghĩa kiểu interface, trường channel và quy tắc xử lý lỗi phù hợp.

Fair lock giúp writer đang chờ không bị reader mới liên tục vượt lên trong cách sử dụng thông thường. close vẫn phải chờ các thao tác đang giữ read lock kết thúc. Nếu một thao tác bị kẹt vô thời hạn, close cũng có thể chờ vô thời hạn; do đó I/O cần timeout, cancellation hoặc một cơ chế đóng socket để đánh thức thao tác đang chờ.

Callback được truyền vào use không được giữ channel để sử dụng sau khi callback kết thúc, không được tự đóng channel và không nên gọi close trên cùng manager khi đang giữ read lock. Gọi close trong callback có thể gây deadlock do cố nâng cấp read lock thành write lock. Nếu cần hủy thao tác hiện tại, hãy thiết kế API cancellation riêng thay vì nâng cấp lock.

## 8. Dừng nhận việc mới và shutdown có kiểm soát

Một resource manager dùng chung thường cần nhiều hơn một lệnh close. Trình tự shutdown nên được thiết kế như một giao thức:

1. Chuyển trạng thái sang CLOSING để từ chối yêu cầu mới.
2. Ngừng nhận hoặc đăng ký task mới.
3. Chờ các thao tác đã được chấp nhận hoàn tất trong một khoảng thời gian xác định.
4. Yêu cầu hủy các task còn lại nếu deadline đã hết.
5. Đóng tài nguyên phụ thuộc theo thứ tự ngược với thứ tự khởi tạo.
6. Ghi nhận lỗi cleanup và chuyển sang CLOSED hoặc FAILED.

Ví dụ, một service sở hữu executor và connection pool. Khi shutdown, service nên ngừng submit task, drain worker, rồi mới đóng pool nếu task có thể còn cần database. Nếu đóng pool trước khi worker kết thúc, các task đang chạy có thể lỗi vì connection không còn khả dụng.

Không nên giữ một lock chung trong lúc chờ vô hạn. Cần có timeout cho drain và quy tắc khi timeout hết hạn. Thread đang thực hiện I/O cần phản ứng với interrupt hoặc cancellation token. Với socket, close có thể được dùng để đánh thức thao tác I/O đang chờ nếu hợp đồng API quy định như vậy.

Shutdown hook của JVM không thay thế lifecycle manager. Hook chỉ là điểm dự phòng khi tiến trình bắt đầu kết thúc; ứng dụng vẫn nên có một trình tự shutdown tường minh do framework hoặc component điều phối.

## 9. Quản lý nhiều tài nguyên con trong một lớp

Một resource manager có thể sở hữu nhiều tài nguyên: channel, buffer pool, executor, timer hoặc client kết nối đến dịch vụ khác. Nó cần một quy tắc thứ tự cleanup nhất quán.

Nếu tài nguyên B phụ thuộc vào A, thường phải đóng B trước A. Ví dụ worker cần connection pool để hoàn tất công việc, do đó executor cần được drain/shutdown trước khi pool bị đóng. Nếu một wrapper mở nhiều resource theo thứ tự A rồi B, cleanup thường theo thứ tự B rồi A.

Try-with-resources đóng các resource theo thứ tự ngược với thứ tự khai báo:

~~~java
try (FileChannel data = FileChannel.open(dataPath);
     FileChannel index = FileChannel.open(indexPath)) {
    rebuildIndex(data, index);
}
~~~

index được đóng trước data. Nếu việc đóng một resource phát sinh exception, Java vẫn tiếp tục đóng các resource còn lại và giữ các lỗi đóng bổ sung dưới dạng suppressed exception.

Khi tự triển khai close cho nhiều tài nguyên, cần giữ cùng đặc tính: cố gắng đóng mọi tài nguyên, giữ lỗi đầu tiên làm lỗi chính và gắn lỗi tiếp theo bằng addSuppressed.

~~~java
@Override
public void close() throws IOException {
    IOException failure = null;

    try {
        index.close();
    } catch (IOException exception) {
        failure = exception;
    }

    try {
        data.close();
    } catch (IOException exception) {
        if (failure == null) {
            failure = exception;
        } else {
            failure.addSuppressed(exception);
        }
    }

    if (failure != null) {
        throw failure;
    }
}
~~~

Đoạn code giả định manager sở hữu cả index và data, và close của từng resource có thể được gọi theo thứ tự này. Trong code thật, cần thêm trạng thái và đồng bộ để bảo đảm close chỉ được thực hiện một lần theo hợp đồng. Không bỏ qua lỗi cleanup chỉ vì một resource khác đã đóng thất bại.

## 10. Resource scope và registry cleanup

Khi một component phải quản lý số lượng resource con thay đổi trong runtime, có thể dùng một scope hoặc registry. Scope nhận ownership của từng resource đã đăng ký và đóng chúng khi scope kết thúc.

Hợp đồng cần nói rõ:

- add thành công là thời điểm scope nhận ownership.
- Nếu scope đã đóng, add bị từ chối và caller vẫn giữ ownership resource vừa truyền vào.
- close chỉ chạy một lần.
- Resource được đóng theo thứ tự ngược với thứ tự đăng ký.
- Một lỗi close không ngăn các resource còn lại được cleanup.
- Lỗi đầu tiên được ném ra; các lỗi tiếp theo được đính kèm dưới dạng suppressed exception.

Ví dụ triển khai đơn giản:

~~~java
public final class ResourceScope implements AutoCloseable {
    private final List<AutoCloseable> resources = new ArrayList<>();
    private boolean closed;

    public synchronized <T extends AutoCloseable> T add(T resource) {
        if (closed) {
            throw new IllegalStateException("Scope is closed");
        }
        resources.add(resource);
        return resource;
    }

    @Override
    public void close() throws Exception {
        List<AutoCloseable> toClose;

        synchronized (this) {
            if (closed) {
                return;
            }
            closed = true;
            toClose = new ArrayList<>(resources);
            resources.clear();
        }

        Exception failure = null;
        for (int i = toClose.size() - 1; i >= 0; i--) {
            try {
                toClose.get(i).close();
            } catch (Exception exception) {
                if (failure == null) {
                    failure = exception;
                } else {
                    failure.addSuppressed(exception);
                }
            }
        }

        if (failure != null) {
            throw failure;
        }
    }
}
~~~

Việc lấy snapshot dưới synchronized rồi đóng bên ngoài monitor giúp tránh gọi code cleanup tùy ý trong lúc giữ monitor của scope. Khi close đã đánh dấu closed, add mới bị từ chối. Caller phải tự đóng resource nếu add thất bại vì ownership chưa được chuyển.

Đây là ví dụ giáo dục; nếu scope được dùng rộng rãi trong hệ thống, cần xác định rõ chính sách đối với Error, việc đóng đồng thời, resource tự đăng ký resource khác khi cleanup và khả năng hủy theo deadline. Không nên coi một registry đơn giản là thay thế cho lifecycle manager của toàn ứng dụng.

## 11. Timeout, cancellation và lỗi khi cleanup

Timeout và cancellation phải phối hợp với trạng thái vòng đời. Khi manager chuyển CLOSING, nó cần ngừng nhận thao tác mới. Những thao tác đã được chấp nhận có thể:

- Hoàn tất bình thường trong thời gian drain.
- Bị hủy bởi deadline.
- Bị gián đoạn bởi interrupt.
- Bị đánh thức bởi việc đóng socket hoặc channel.
- Thất bại do dependency đã shutdown.

Không phải mọi API đều hỗ trợ hủy tức thời. Future.cancel(true) chỉ yêu cầu interrupt; code đang chạy phải kiểm tra interrupt hoặc gọi API I/O có khả năng phản ứng. Đóng một resource trong khi thread khác dùng nó có thể là cách hủy hợp lệ với một số API, nhưng cần dựa trên hợp đồng và xử lý exception phát sinh ở consumer.

Một số nguyên tắc:

- Đặt deadline tổng cho request hoặc task, sau đó phân bổ timeout cho từng thao tác con.
- Không trả connection hoặc buffer về pool cho đến khi thao tác sử dụng thực sự kết thúc.
- Không đánh dấu CLOSED khi còn consumer được phép truy cập.
- Khi cleanup thất bại, lưu exception gốc, resource liên quan và trạng thái cuối.
- Không retry close một cách mù quáng; kiểm tra API có bảo đảm close idempotent hay không.
- Tách lỗi nghiệp vụ khỏi lỗi vòng đời để không đóng manager vì một lỗi request có thể phục hồi.

Nếu khởi tạo thất bại giữa chừng, cleanup các tài nguyên đã tạo theo thứ tự ngược. Nếu cleanup cũng lỗi, lỗi khởi tạo vẫn là lỗi chính và lỗi cleanup được đính kèm. Cách này giúp người vận hành nhìn thấy cả nguyên nhân ban đầu lẫn việc rollback không hoàn chỉnh.

## 12. Áp dụng cho từng nhóm tài nguyên runtime

| Nhóm tài nguyên | Trạng thái/vòng đời cần quản lý | Trách nhiệm của lớp quản lý |
|---|---|---|
| CPU và task | Accepting, saturated, draining, stopped | Giới hạn concurrency, từ chối hoặc backpressure, quản lý deadline task |
| Heap object | Created, reachable, evicted/unreferenced | Giới hạn cache, tháo listener, tránh giữ reference ngoài ý muốn |
| Off-heap buffer | Available, leased, in-use, returned, destroyed | Cấp lease, kiểm soát release đúng một lần, không dùng sau return |
| Thread pool | Running, shutting down, terminated | Ngừng nhận task, drain, cancel có deadline và chờ worker |
| File | Open, closing, closed, failed | Đóng handle trong mọi đường thoát, ngăn read/write sau close |
| Socket | Bound/connected, active, closing, closed | Quản lý accept/read/write, timeout và shutdown |
| Connection pool | Starting, ready, draining, closed, failed | Quản lý connection vật lý, lease, acquisition timeout và pending request |
| Buffer pool | Initializing, ready, draining, closed | Theo dõi số buffer rảnh/đang mượn và xử lý lease bị bỏ quên |

CPU không phải một object để gọi close; lớp quản lý CPU thường là executor hoặc admission controller. Heap object cũng không nhất thiết cần close, nhưng component quản lý cache hoặc listener vẫn cần trạng thái và quy tắc gỡ tham chiếu. Một mô hình lifecycle chung cần điều chỉnh theo đặc tính từng loại tài nguyên.

## 13. Metrics và log cho trạng thái vòng đời

Trạng thái nội bộ chỉ hữu ích khi người vận hành có thể quan sát. Nên cung cấp metrics hoặc log phù hợp:

- Trạng thái hiện tại của manager: OPEN, CLOSING, CLOSED hoặc FAILED.
- Thời điểm start, thời điểm bắt đầu shutdown và thời gian cleanup.
- Số thao tác đang chạy và số thao tác bị từ chối khi CLOSING.
- Số tài nguyên con đã mở, đang dùng, đang chờ và đã đóng.
- Số lần close, số lần cleanup thất bại và loại exception.
- Queue depth, rejected task, pool active/idle/pending và thời gian acquire.
- Heap, direct memory, native memory, process RSS và container memory.
- Thời gian drain và số task còn lại khi hết deadline.

Không nên tạo metric label có giá trị duy nhất cho mỗi resource ID vì cardinality có thể tăng không giới hạn. Dùng loại tài nguyên, component, trạng thái và kết quả làm nhãn; chi tiết định danh có thể nằm trong log có sampling.

Khi một manager bị FAILED, log nên bao gồm component, loại resource, transition trước đó, transition thất bại và exception gốc. Tránh ghi credential, nội dung file, token hoặc dữ liệu nhạy cảm trong log cleanup.

## 14. Kiểm thử lớp quản lý vòng đời

Kiểm thử cần xác nhận hành vi theo trạng thái và thứ tự chuyển trạng thái, không chỉ xác nhận một lần gọi close thành công.

| Tình huống | Kết quả mong đợi |
|---|---|
| Khởi tạo thành công | State chuyển OPEN và thao tác hợp lệ hoạt động |
| Khởi tạo bước giữa thất bại | Các resource đã acquire được cleanup; manager không được công khai như OPEN |
| Gọi thao tác trước khi OPEN | Bị từ chối bằng exception hoặc kết quả theo hợp đồng |
| Gọi close một lần | Resource được cleanup và state thành CLOSED |
| Gọi close nhiều lần sau thành công | Không giải phóng lại; kết quả theo hợp đồng idempotent |
| Thao tác và close đồng thời | Không có thao tác mới sau khi đóng; thao tác đã nhận được xử lý đúng chính sách |
| Một resource con close lỗi | Các resource còn lại vẫn được cleanup; lỗi phụ được giữ lại |
| Timeout khi drain | Task còn lại bị hủy hoặc báo cáo theo chính sách; manager không báo CLOSED sai |
| Task bị từ chối khi submit | Ownership tài nguyên vẫn thuộc caller hoặc được cleanup theo hợp đồng |
| Shutdown lặp lại | Không làm hỏng trạng thái đã đóng |

Nên dùng fake resource hoặc mock có thể ghi lại số lần open/close và cho phép cố ý ném exception. Với kiểm thử đồng thời, dùng latch/barrier để kiểm soát thứ tự: một thao tác giữ resource, thread khác gọi close, rồi xác nhận close chỉ hoàn tất sau khi thao tác được phép kết thúc. Tránh kiểm thử dựa trên sleep vì thời gian thread chạy không ổn định.

Một số assertion quan trọng:

- close chỉ gọi đúng số lần theo hợp đồng.
- Trạng thái không nhảy qua một chuyển trạng thái không hợp lệ.
- Không có thao tác nghiệp vụ sau CLOSED hoặc FAILED.
- Lỗi khởi tạo vẫn được giữ làm lỗi chính khi cleanup phát sinh lỗi phụ.
- Không bỏ sót resource con nếu một lần close thất bại.
- Sau shutdown, số task, connection và buffer đang mượn trở về mức mong đợi.

## 15. Checklist thiết kế

- [ ] Lớp xác định rõ resource nó sở hữu và resource nó chỉ mượn.
- [ ] Các trạng thái được định nghĩa bằng enum hoặc mô hình tương đương.
- [ ] Mỗi chuyển trạng thái có điều kiện và hành vi cụ thể.
- [ ] OPEN chỉ được công bố sau khi toàn bộ tài nguyên bắt buộc sẵn sàng.
- [ ] Khởi tạo thất bại có rollback cho các tài nguyên đã cấp phát.
- [ ] API từ chối thao tác ở trạng thái không phù hợp.
- [ ] close có hợp đồng rõ ràng về gọi lặp, lỗi và retry.
- [ ] Đồng bộ bảo vệ thao tác sử dụng và close khỏi race condition.
- [ ] Shutdown ngừng nhận việc mới, drain/cancel và đóng theo thứ tự phụ thuộc.
- [ ] Cleanup nhiều resource giữ lỗi chính và suppressed exception.
- [ ] Metrics cho biết trạng thái, số thao tác đang chạy và thời gian cleanup.
- [ ] Có kiểm thử cho thành công, lỗi, timeout, cancellation và gọi đồng thời.

## Kết luận

Một lớp quản lý tài nguyên tốt biểu diễn vòng đời bằng trạng thái rõ ràng, giữ các bất biến ở từng trạng thái và kiểm soát mọi điểm acquire, use, transfer, release. Factory method hoặc start có kiểm soát giúp tránh công khai đối tượng chưa sẵn sàng. close cần ngăn thao tác mới, xử lý thao tác đang chạy, thu hồi mọi resource con và báo cáo đầy đủ lỗi cleanup.

Khi lớp được dùng đồng thời, trạng thái phải được đồng bộ với thao tác thực tế; khi shutdown, cần dừng nhận việc, drain hoặc cancel theo deadline rồi mới đóng tài nguyên phụ thuộc. Kết hợp hợp đồng API, trạng thái tường minh, cleanup an toàn, metrics và kiểm thử theo chuyển trạng thái giúp vòng đời tài nguyên có thể dự đoán và vận hành ổn định.

