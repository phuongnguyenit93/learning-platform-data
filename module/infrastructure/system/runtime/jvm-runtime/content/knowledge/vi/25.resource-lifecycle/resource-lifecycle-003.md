# Quyền sở hữu tài nguyên trong chuỗi gọi và khi chuyển giữa các luồng

Một tài nguyên như file handle, socket, database connection, lock, direct buffer, native allocation hoặc memory segment thường có vòng đời dài hơn một câu lệnh Java. Nếu không xác định rõ ai chịu trách nhiệm đóng tài nguyên, ứng dụng có thể rò file descriptor, giữ connection quá lâu, giải phóng bộ nhớ khi vẫn còn người dùng hoặc đóng tài nguyên trong lúc một thread khác đang thao tác.

**Quyền sở hữu tài nguyên** là hợp đồng xác định component nào có trách nhiệm quản lý toàn bộ vòng đời của tài nguyên: tạo hoặc nhận quyền sở hữu, quyết định khi nào ngừng sử dụng, phối hợp người dùng khác, và đóng/giải phóng đúng một lần. Component khác có thể chỉ mượn quyền sử dụng mà không có quyền đóng tài nguyên.

Hợp đồng này cần rõ ở cả hai dạng:

- **Chuỗi gọi đồng bộ:** method nhận tài nguyên, sử dụng trong phạm vi lời gọi rồi trả kết quả.
- **Chuyển giao bất đồng bộ:** method gửi tài nguyên sang executor, callback, queue hoặc thread khác và method ban đầu có thể kết thúc trước khi việc sử dụng hoàn tất.

Bài học thuộc chương **Vòng đời tài nguyên** của module RUNTIME_JVM_RUNTIME. Nội dung tập trung vào cách xác định owner, phân biệt owner với borrower, chuyển giao an toàn giữa các component/thread và xử lý race giữa sử dụng, cancellation và close.

## 1. Tài nguyên và vòng đời khác object Java thông thường

### 1.1 Tài nguyên có thể giữ thứ mà GC không tự quản lý đầy đủ

Một object Java có thể là wrapper cho tài nguyên bên ngoài heap hoặc tài nguyên do hệ điều hành quản lý:

- FileInputStream giữ file descriptor hoặc handle.
- Socket giữ endpoint và trạng thái kết nối.
- JDBC Connection giữ session tới database.
- DirectByteBuffer giữ vùng nhớ native.
- MemorySegment có thể đại diện vùng native memory hoặc file mapping.
- JNI wrapper giữ con trỏ tới cấu trúc do native library cấp phát.
- Executor giữ thread và queue.
- Lock/Condition giữ trạng thái đồng bộ và có thể chặn tiến trình.

Garbage collector theo dõi reachability của object Java. Nó không thể tự suy ra thời điểm nghiệp vụ phù hợp để đóng một socket, trả connection về pool hoặc flush dữ liệu file. Một wrapper không còn reachable có thể đủ điều kiện cleanup, nhưng thời điểm cleanup không được bảo đảm tức thì và không thay thế protocol đóng tài nguyên.

### 1.2 Ba vòng đời cần phân biệt

| Vòng đời | Câu hỏi |
|---|---|
| Object lifetime | Object Java còn reachable trong heap bao lâu? |
| Resource lifetime | File/socket/native memory/connection còn được giữ bao lâu? |
| Operation lifetime | Công việc nào đang sử dụng tài nguyên và khi nào công việc thực sự kết thúc? |

Ba vòng đời này có liên hệ nhưng không đồng nhất. Ví dụ một method tạo buffer rồi submit asynchronous write. Method kết thúc và local variable biến mất, nhưng native I/O vẫn có thể đang đọc backing memory. Nếu tài nguyên bị đóng hoặc trả về pool quá sớm, operation đang chạy sẽ truy cập vùng nhớ không còn hợp lệ.

### 1.3 Ownership là hợp đồng, không phải chỉ là reference

Có reference tới object không đồng nghĩa có quyền sở hữu tài nguyên. Một component có thể giữ reference chỉ để đọc dữ liệu, trong khi component khác chịu trách nhiệm đóng.

Một hợp đồng ownership tốt trả lời được:

1. Ai tạo hoặc nhận quyền sở hữu ban đầu?
2. Component nào được phép đóng?
3. Component nào chỉ được mượn?
4. Việc mượn có thời hạn đến khi nào?
5. Nếu chuyển sang thread khác, khi nào quyền sử dụng bắt đầu và kết thúc?
6. Ai phối hợp cancellation, timeout và shutdown?
7. Close có idempotent không, và xử lý lỗi close ra sao?

## 2. Owner, borrower và shared ownership

### 2.1 Owner duy nhất

Mô hình dễ kiểm soát nhất là một owner chịu trách nhiệm đóng tài nguyên. Owner có thể cho borrower sử dụng trong một phạm vi đã xác định, nhưng borrower không tự ý đóng tài nguyên.

~~~text
Service
  |
  +-- owns --> FileChannel
                 |
                 +-- borrowed by --> Parser
                 |
                 +-- borrowed by --> Decoder
  |
  +-- closes FileChannel after both uses complete
~~~

Ví dụ:

~~~java
final class ReportReader {
    Report read(Path path) throws IOException {
        try (FileChannel channel = FileChannel.open(path, StandardOpenOption.READ)) {
            return parse(channel);
        }
    }

    private Report parse(FileChannel channel) throws IOException {
        // parse chỉ mượn channel; không đóng channel.
        // Owner là method read().
        return decode(channel);
    }

    private Report decode(FileChannel channel) throws IOException {
        // Đọc dữ liệu và trả kết quả.
        return new Report();
    }
}
~~~

Method read mở và đóng channel. Các method parse/decode chỉ mượn quyền sử dụng trong thời gian được gọi. Việc đặt trách nhiệm close ở một nơi làm rõ thứ tự và tránh double-close ngoài ý muốn.

### 2.2 Borrower không được giữ tài nguyên vượt quá phạm vi mượn

Nếu parse lưu channel vào field hoặc submit channel cho một executor rồi trả về, lifetime của tài nguyên đã vượt ra ngoài method read. Khi đó owner đóng channel lúc kết thúc method sẽ đóng quá sớm.

Borrower cần tuân thủ các điều kiện:

- Không đóng tài nguyên do owner quản lý.
- Không giữ reference sau khi phạm vi mượn kết thúc.
- Không chuyển reference cho thread khác nếu hợp đồng không cho phép.
- Không trả dữ liệu view có thể truy cập backing memory đã bị đóng.
- Không giả định tài nguyên vẫn mở sau khi callback/method trả về.

Nếu cần dùng lâu hơn, phải có một thao tác chuyển giao ownership hoặc tạo một lease/reference có thời hạn mới.

### 2.3 Shared ownership

Có tình huống nhiều component cùng cần dùng tài nguyên trong thời gian độc lập. Ví dụ một connection pool, shared memory segment hoặc channel được dùng bởi nhiều worker. Khi đó có thể dùng:

- Một owner cấp cao giữ tài nguyên tới khi mọi consumer hoàn tất.
- Reference counting hoặc lease counting.
- Pool quản lý lifetime và cấp lease cho borrower.
- Một service trung gian tuần tự hóa truy cập và chịu trách nhiệm đóng.

Shared ownership phức tạp hơn owner duy nhất vì cần biết chính xác khi nào consumer cuối cùng ngừng sử dụng. Nếu một borrower quên release, tài nguyên bị giữ mãi. Nếu release quá sớm, consumer khác có thể gặp use-after-close.

### 2.4 Không nhầm reference counting với số Java reference

Số biến Java đang tham chiếu object không phải reference count nghiệp vụ. JVM không cung cấp số lượng reference chính xác để ứng dụng quyết định đóng tài nguyên.

Reference counting trong ownership protocol là số lease/consumer đã đăng ký và chưa hoàn tất. Ứng dụng phải tăng/giảm count theo quy tắc rõ ràng, kể cả khi exception, timeout hoặc cancellation xảy ra.

## 3. AutoCloseable và try-with-resources

### 3.1 AutoCloseable biểu diễn tài nguyên có thao tác close

Java cung cấp AutoCloseable để một object có thể được đóng bằng method close(). Closeable là interface con dùng cho một số loại I/O và có close khai báo IOException.

Ví dụ:

~~~java
try (InputStream input = Files.newInputStream(path)) {
    return input.readAllBytes();
}
~~~

Khi rời khỏi block, Java tự gọi close() kể cả khi body ném exception hoặc return sớm.

### 3.2 try-with-resources làm rõ ownership scope

~~~java
try (Connection connection = dataSource.getConnection();
     PreparedStatement statement = connection.prepareStatement(SQL);
     ResultSet resultSet = statement.executeQuery()) {

    return mapRows(resultSet);
}
~~~

Các resource trong try-with-resources được đóng theo thứ tự ngược với thứ tự khai báo. Trong ví dụ, ResultSet đóng trước, sau đó PreparedStatement, cuối cùng Connection. Cần phân biệt connection được cấp trực tiếp hay là proxy/pool handle: close() của pooled connection thường trả logical connection về pool, không nhất thiết đóng physical database socket.

### 3.3 Exception khi close

Nếu body ném exception rồi close() cũng ném exception, exception từ body là primary exception và lỗi close được ghi dưới dạng suppressed exception.

~~~java
try (Resource resource = open()) {
    use(resource); // ném IOException
} // close() cũng có thể ném IOException
~~~

Khi điều tra, kiểm tra cả getSuppressed() để không bỏ qua lỗi cleanup.

~~~java
try {
    perform();
} catch (Exception error) {
    for (Throwable suppressed : error.getSuppressed()) {
        logger.warn("Cleanup failed", suppressed);
    }
    throw error;
}
~~~

Ví dụ trên minh họa cách quan sát suppressed exceptions; trong code thực tế cần giữ nguyên kiểu exception và chính sách log phù hợp.

### 3.4 Resource do caller sở hữu và resource do callee tạo

API nên nói rõ method có đóng tài nguyên đầu vào hay không.

API borrower:

~~~java
void decode(InputStream input) throws IOException {
    // Không đóng input; caller vẫn là owner.
}
~~~

API nhận ownership:

~~~java
void importAndClose(InputStream ownedInput) throws IOException {
    try (InputStream input = ownedInput) {
        // Method nhận ownership và chịu trách nhiệm đóng.
    }
}
~~~

Tên method hoặc tài liệu API cần làm rõ semantics. Nếu một method âm thầm đóng stream mà caller tưởng vẫn sở hữu, lỗi có thể xuất hiện ở lần đọc sau và rất khó truy nguyên.

## 4. Quyền sở hữu trong chuỗi gọi method

### 4.1 Owner nên nằm ở ranh giới tạo tài nguyên

Một nguyên tắc thực dụng: component mở tài nguyên thường là owner và chịu trách nhiệm đóng, trừ khi API ghi rõ ownership được chuyển cho component khác.

~~~text
Controller
   |
   v
Service.openResource()  <-- tạo và sở hữu
   |
   v
Parser.parse(resource)  <-- mượn
   |
   v
Validator.check(resource) <-- mượn
   |
   v
Service closes resource
~~~

Nếu nhiều tầng cần dùng tài nguyên, hãy truyền reference qua tham số và ghi rõ borrower contract. Tránh lưu tài nguyên vào static field hoặc singleton chỉ để giảm số lần truyền tham số.

### 4.2 Trả resource từ method

Nếu method tạo tài nguyên và trả nó cho caller, quyền sở hữu thường chuyển sang caller:

~~~java
FileChannel openForRead(Path path) throws IOException {
    return FileChannel.open(path, StandardOpenOption.READ);
}

try (FileChannel channel = openForRead(path)) {
    consume(channel);
}
~~~

Method openForRead không đóng channel trước khi return. Caller nhận quyền sở hữu và phải đóng.

API nên mô tả:

- Ai đóng resource?
- Caller có thể chuyển resource cho component khác không?
- Có giới hạn thread nào được sử dụng không?
- Resource có thể được dùng sau khi method trả về không?
- Close có thể ném exception nào?

### 4.3 Không trả view khi owner đóng backing resource

Một method có thể trả ByteBuffer slice hoặc stream view của một file mapping. Nếu owner đóng Arena hoặc mapping trước khi caller dùng view, caller nhận object Java vẫn tồn tại nhưng backing memory không còn hợp lệ.

Ví dụ về lỗi lifetime:

~~~java
MemorySegment loadHeader(Path path) throws IOException {
    try (Arena arena = Arena.ofConfined();
         FileChannel channel = FileChannel.open(path, StandardOpenOption.READ)) {
        return channel.map(FileChannel.MapMode.READ_ONLY,
                0, 64, arena);
    }
}
~~~

Method trả MemorySegment sau khi arena đã đóng. Segment không còn hợp lệ; việc caller giữ reference không kéo dài lifetime của arena.

Một thiết kế đúng là để caller sở hữu Arena hoặc trả một object owner bao bọc cả Arena và segment:

~~~java
final class MappedHeader implements AutoCloseable {
    private final Arena arena;
    private final MemorySegment segment;

    MappedHeader(Path path) throws IOException {
        this.arena = Arena.ofShared();
        try (FileChannel channel = FileChannel.open(path, StandardOpenOption.READ)) {
            this.segment = channel.map(
                    FileChannel.MapMode.READ_ONLY, 0, 64, arena);
        } catch (Throwable error) {
            arena.close();
            throw error;
        }
    }

    MemorySegment segment() {
        return segment;
    }

    @Override
    public void close() {
        arena.close();
    }
}
~~~

Caller dùng wrapper trong try-with-resources. Đây là phác thảo; constructor production cần xử lý exception theo chữ ký cụ thể và đảm bảo không công bố object trước khi khởi tạo hoàn tất.

## 5. Chuyển ownership giữa component

### 5.1 Transfer khác với borrow

**Borrow:** component nhận quyền sử dụng trong phạm vi đã xác định; owner ban đầu vẫn chịu trách nhiệm đóng.

**Transfer:** owner ban đầu bàn giao trách nhiệm quản lý và đóng cho component nhận. Sau khi transfer thành công, owner cũ không được tiếp tục sử dụng hoặc đóng tài nguyên trừ khi hợp đồng quy định quyền dùng chung.

~~~text
Before transfer:
Producer owns resource
Consumer borrows? No — not yet.

After transfer:
Producer --transfer--> Consumer
Producer: no longer use/close
Consumer: now owns and must close
~~~

Java không có kiểu move semantics tổng quát như một số ngôn ngữ. Transfer thường được biểu diễn bằng API, trạng thái object, wrapper hoặc quy ước. Vì reference có thể được copy, cần thiết kế để ngăn owner cũ tiếp tục truy cập sau transfer.

### 5.2 Chuyển ownership qua constructor

~~~java
final class OwnedInput implements AutoCloseable {
    private final InputStream input;

    OwnedInput(InputStream input) {
        this.input = Objects.requireNonNull(input);
    }

    InputStream input() {
        return input;
    }

    @Override
    public void close() throws IOException {
        input.close();
    }
}
~~~

Nếu constructor được định nghĩa là nhận ownership, caller không được tiếp tục đóng hoặc sử dụng stream sau khi tạo OwnedInput. API nên ghi rõ quy tắc đó.

### 5.3 Transfer cần có điểm commit

Nếu transfer thất bại giữa chừng, phải xác định ai còn owner. Ví dụ submit task có thể bị RejectedExecutionException. Nếu code đã đánh dấu resource transferred trước khi executor nhận task, resource có thể bị leak. Nếu caller đóng resource ngay khi submit nhưng task đã được nhận, task có thể dùng resource đã đóng.

Một quy trình an toàn:

1. Caller giữ ownership khi chuẩn bị task.
2. Gửi task cho executor.
3. Chỉ sau khi executor xác nhận nhận task, hợp đồng mới coi ownership đã chuyển.
4. Nếu submit bị từ chối, caller vẫn sở hữu và phải đóng hoặc thử lại.
5. Task nhận ownership phải đóng trong finally/try-with-resources.

Không phải API executor nào cũng tự quản lý resource trong task bị hủy trước khi chạy. Cần có protocol xử lý task bị reject, cancel hoặc bị loại khỏi queue.

## 6. Chuyển tài nguyên giữa các thread

### 6.1 Thread handoff cần xác định thời điểm bắt đầu sử dụng

Một reference có thể được truyền qua BlockingQueue hoặc executor, nhưng điều đó không tự động giải quyết ownership. Phải xác định:

- Producer có được dùng tiếp sau khi enqueue không?
- Consumer có được đóng resource không?
- Queue giữ resource nếu consumer chưa nhận?
- Nếu enqueue thất bại thì ai đóng?
- Nếu consumer bị shutdown trước khi xử lý thì ai dọn?
- Nếu task bị cancel khi đang chạy thì ai chờ operation kết thúc?

Một mẫu transfer đơn giản:

~~~java
void submitOwned(InputStream input, ExecutorService executor) {
    try {
        executor.submit(() -> {
            try (InputStream owned = input) {
                process(owned);
            } catch (IOException error) {
                report(error);
            }
        });
        // Theo hợp đồng của hàm này, ownership chuyển cho task
        // khi submit thành công.
    } catch (RejectedExecutionException rejected) {
        closeQuietly(input); // Caller vẫn còn ownership.
        throw rejected;
    }
}
~~~

Ví dụ này cần lưu ý rằng Future có thể bị cancel trước khi task bắt đầu chạy. Nếu task không chạy, khối try-with-resources bên trong không được thực thi và resource có thể không được đóng. Production code cần gắn cleanup với trạng thái task/queue và xử lý trường hợp task bị hủy trước khi bắt đầu.

### 6.2 Handoff qua BlockingQueue

~~~java
BlockingQueue<OwnedMessage> queue = new ArrayBlockingQueue<>(100);

void publish(OwnedMessage message) throws InterruptedException {
    queue.put(message); // Hợp đồng: ownership chuyển khi put thành công.
}

void consume() throws InterruptedException {
    OwnedMessage message = queue.take();
    try (message) {
        handle(message);
    }
}
~~~

Nếu queue bị drain khi shutdown, mỗi message chưa được consumer nhận vẫn cần được đóng. Nếu offer() trả false, producer còn ownership. Nếu put() bị interrupt trước khi enqueue thành công, producer cũng còn ownership.

### 6.3 Executor queue và task chưa chạy

Một task có thể bị:

- Reject ngay lúc submit.
- Nằm trong queue nhưng executor shutdown.
- Bị remove khỏi queue.
- Bị cancel trước khi bắt đầu.
- Bị cancel trong khi đang chạy.

Nếu task sở hữu tài nguyên, cần định nghĩa cleanup cho từng trường hợp. Một cách thiết kế là tạo một wrapper task có trạng thái ownership và một cleanup method idempotent được gọi khi task không chạy hoặc khi task hoàn tất. Tránh dựa vào finally bên trong run() để dọn tài nguyên của task chưa bao giờ chạy.

## 7. Asynchronous operation và lifetime của buffer

### 7.1 Method trả về không có nghĩa operation đã hoàn tất

Với asynchronous I/O hoặc native API, submit có thể trả về ngay trong khi kernel/native library vẫn sử dụng buffer. Resource phải sống tới khi completion được xác nhận.

~~~text
Thread A:
  allocate buffer
  submit async write
  method returns

Native I/O:
  continues reading buffer
  completion event arrives

Only after completion:
  buffer may be reused or closed
~~~

Nếu buffer được trả về pool ngay sau submit, request khác có thể ghi đè dữ liệu trong khi operation cũ vẫn đọc. Đây là lỗi ownership/lifetime dù không có data race trong code Java nhìn thấy.

### 7.2 CompletionStage

~~~java
ByteBuffer buffer = acquireBuffer();
CompletionStage<Void> write = submitWriteAsync(buffer);

write.whenComplete((ignored, error) -> {
    releaseBuffer(buffer);
});
~~~

Đây là ý tưởng minh họa với một wrapper ứng dụng có tên submitWriteAsync; nó chỉ hoàn tất stage khi thao tác ghi thực sự đã tiêu thụ xong buffer. API NIO bất đồng bộ tiêu chuẩn có thể trả Future hoặc dùng CompletionHandler thay vì CompletionStage. Chỉ release sau khi completion callback xác nhận operation không còn dùng buffer. Nếu callback có thể chạy trên thread bất kỳ, pool phải hỗ trợ thread đó hoặc chuyển release về executor quản lý.

### 7.3 Callback cần có ownership contract

Một API nhận callback phải nói rõ:

- Callback có được gọi đồng bộ trong submit hay luôn bất đồng bộ?
- Callback có thể được gọi nhiều lần không?
- Callback có thể chạy trên thread nào?
- Callback có quyền giữ buffer sau khi return không?
- Ai đóng tài nguyên nếu callback ném exception?
- Ai xử lý callback không bao giờ được gọi do cancellation?

Nếu callback chỉ mượn buffer trong lúc callback chạy, nó không được lưu buffer để dùng sau return. Nếu cần giữ lâu hơn, callback phải nhận transfer/lease riêng.

## 8. Cancellation, timeout và close race

### 8.1 Cancel không nhất thiết dừng operation ngay

Future.cancel(true) có thể yêu cầu interrupt thread đang chạy, nhưng không bảo đảm mọi I/O hoặc native operation dừng tức thì. Với một số API, cancellation chỉ thay đổi trạng thái Future; operation underlying vẫn có thể hoàn tất sau đó.

Vì vậy, không nên đóng buffer/native memory ngay khi cancel được gọi nếu operation vẫn có thể truy cập vùng nhớ.

### 8.2 Trạng thái lifecycle

~~~text
CREATED
   |
   v
SUBMITTED
   |
   +---- rejected/cancelled-before-start ---> CLOSED
   |
   v
RUNNING
   |
   +---- cancellation requested
   |             |
   |             v
   |        STOPPING
   |             |
   v             v
COMPLETED -----> CLOSED
~~~

Cancellation requested là yêu cầu dừng, không nhất thiết là trạng thái operation đã dừng. Chỉ chuyển sang CLOSED khi không còn actor nào có thể truy cập resource.

### 8.3 Close race

Một thread có thể gọi close() trong lúc thread khác đang đọc/ghi. Kết quả phụ thuộc API:

- Một số stream/channel làm thao tác đang block kết thúc bằng exception.
- Một số native API yêu cầu không free handle cho tới khi operation hoàn tất.
- MemorySegment có scope/lifetime checks; truy cập sau close có thể ném IllegalStateException.
- DirectByteBuffer truyền thống không có close công khai; cleanup phụ thuộc runtime.

Không áp dụng một quy tắc close chung cho mọi resource. Đọc hợp đồng API và đồng bộ việc close với operation đang chạy.

### 8.4 Idempotent close

Một close method idempotent có thể được gọi nhiều lần mà không giải phóng hai lần hoặc làm hỏng trạng thái. Tuy nhiên, không phải mọi API đều bảo đảm semantics giống nhau.

Wrapper do ứng dụng viết có thể dùng AtomicBoolean:

~~~java
final class NativeHandle implements AutoCloseable {
    private final AtomicBoolean closed = new AtomicBoolean();
    private long address;

    @Override
    public void close() {
        if (closed.compareAndSet(false, true)) {
            long value = address;
            address = 0;
            freeNative(value);
        }
    }
}
~~~

Ví dụ này chỉ minh họa chặn double-close trong một wrapper đơn giản. Nếu native operation có thể đang dùng address trên thread khác, AtomicBoolean chưa đủ: phải phối hợp in-flight operation, lock hoặc reference count trước khi freeNative.

## 9. Reference counting và lease

### 9.1 Khi nào cần reference count?

Reference counting hữu ích khi nhiều operation độc lập cùng mượn một resource và owner chỉ được đóng sau khi operation cuối cùng hoàn tất.

Một mô hình:

- Owner tạo resource với count ban đầu 1.
- Mỗi lease mới tăng count.
- Mỗi lease hoàn tất thì release một lần.
- Owner đóng resource khi không còn lease và không nhận lease mới.

### 9.2 Race giữa acquire và close

Chỉ dùng AtomicInteger không tự giải quyết mọi race. Nếu owner kiểm tra count bằng 0 và bắt đầu close cùng lúc thread khác tăng count, thread mới có thể nhận lease tới resource đã đóng.

Cần một trạng thái đóng được đồng bộ với thao tác acquire. Có thể dùng lock hoặc atomic state kết hợp bit đóng và count trong một biến. Điều quan trọng là acquire và transition sang closing phải có một điểm tuyến tính hóa.

### 9.3 Ví dụ lease manager đơn giản

~~~java
final class SharedResource implements AutoCloseable {
    private final Object lock = new Object();
    private final AutoCloseable delegate;
    private int leases;
    private boolean closing;
    private boolean closed;

    SharedResource(AutoCloseable delegate) {
        this.delegate = delegate;
    }

    Lease acquire() {
        synchronized (lock) {
            if (closing || closed) {
                throw new IllegalStateException("Resource is closing");
            }
            leases++;
            return new Lease(this);
        }
    }

    private void release() throws Exception {
        boolean closeNow = false;
        synchronized (lock) {
            if (leases <= 0) {
                throw new IllegalStateException("Unbalanced release");
            }
            leases--;
            if (closing && leases == 0 && !closed) {
                closed = true;
                closeNow = true;
            }
        }
        if (closeNow) {
            delegate.close();
        }
    }

    @Override
    public void close() throws Exception {
        boolean closeNow = false;
        synchronized (lock) {
            if (closing || closed) {
                return;
            }
            closing = true;
            if (leases == 0) {
                closed = true;
                closeNow = true;
            }
        }
        if (closeNow) {
            delegate.close();
        }
    }

    static final class Lease implements AutoCloseable {
        private final SharedResource owner;
        private final AtomicBoolean released = new AtomicBoolean();

        private Lease(SharedResource owner) {
            this.owner = owner;
        }

        @Override
        public void close() throws Exception {
            if (released.compareAndSet(false, true)) {
                owner.release();
            }
        }
    }
}
~~~

Đây là ví dụ giảng dạy về acquire/close coordination, không phải implementation production hoàn chỉnh. Production cần định nghĩa cách chờ close hoàn tất, xử lý exception từ delegate.close(), shutdown timeout, thread interruption và liệu close có blocking hay không. Nếu cần nhiều người chờ trạng thái đóng, có thể bổ sung Condition/CompletableFuture.

### 9.4 Lease phải được release trong mọi đường đi

~~~java
try (SharedResource.Lease lease = shared.acquire()) {
    performOperation();
}
~~~

Nếu task bị cancel trước khi bắt đầu, lease đã được acquire lúc submit cần được release bởi đường cleanup dành cho task chưa chạy. Đặt release chỉ trong thân task là chưa đủ.

## 10. Tài nguyên qua CompletableFuture và pipeline

### 10.1 Chọn nơi sở hữu tài nguyên

Một pipeline có nhiều stage:

~~~text
read -> decode -> transform -> write
~~~

Có thể chọn một trong hai mô hình:

**Một owner bao trùm pipeline:** resource được mở trước stage đầu, truyền qua các stage dưới dạng borrow và chỉ đóng khi pipeline hoàn tất hoặc thất bại.

**Transfer giữa các stage:** mỗi stage nhận ownership từ stage trước và chịu trách nhiệm đóng hoặc transfer tiếp. Mô hình này có thể giảm phạm vi giữ resource nhưng đòi hỏi cleanup rõ khi stage bị reject/cancel.

Không để nhiều stage cùng tưởng mình là owner.

### 10.2 CompletionStage có thể thay đổi thread thực thi

~~~java
CompletableFuture.supplyAsync(this::openResource, ioExecutor)
    .thenApplyAsync(this::decode, cpuExecutor)
    .thenAcceptAsync(this::persist, ioExecutor);
~~~

Các continuation async có thể chạy trên thread khác. Nếu một resource được truyền giữa stage, phải bảo đảm:

- Operation trước đã hoàn tất việc sử dụng trước khi stage sau bắt đầu.
- Không có stage khác dùng đồng thời nếu resource không thread-safe.
- Exception trong bất kỳ stage nào vẫn kích hoạt cleanup.
- Cancellation không bỏ qua cleanup.
- Executor shutdown không làm mất task đang giữ resource.

### 10.3 Dùng whenComplete để cleanup

~~~java
Resource resource = open();
CompletableFuture<Result> work = startAsync(resource);

return work.whenComplete((result, error) -> closeQuietly(resource));
~~~

Mẫu này chỉ an toàn nếu whenComplete được gắn ngay sau khi operation được tạo và mọi đường hoàn tất/cancel đều kích hoạt callback theo hợp đồng CompletableFuture. Nếu startAsync ném exception đồng bộ trước khi trả future, resource cần được đóng trong catch/finally. Nếu operation underlying tiếp tục chạy sau cancellation, callback có thể chạy trước khi native operation thực sự ngừng; khi đó cần completion signal từ API underlying.

Một pattern tổng quát hơn:

~~~java
Resource resource = open();
try {
    CompletableFuture<Result> work = startAsync(resource);
    return work.whenComplete((result, error) -> closeQuietly(resource));
} catch (Throwable error) {
    closeQuietly(resource);
    throw error;
}
~~~

Vẫn phải xác minh cancellation semantics của startAsync. Cleanup callback chỉ đúng khi nó thực sự là điểm mà operation không còn sử dụng resource.

## 11. Thread safety không đồng nghĩa ownership safety

Một resource có thể thread-safe nhưng vẫn bị đóng quá sớm. Ngược lại, resource có owner rõ ràng nhưng nhiều borrower truy cập đồng thời không an toàn.

| Khía cạnh | Câu hỏi |
|---|---|
| Thread safety | Nhiều thread truy cập cùng lúc có làm hỏng trạng thái không? |
| Ownership safety | Ai có quyền đóng/giải phóng và khi nào? |
| Lifetime safety | Resource còn hợp lệ trong toàn bộ operation không? |
| Visibility/order | Thread nhận handoff có nhìn thấy dữ liệu đã ghi trước đó không? |

BlockingQueue, ExecutorService và CompletableFuture thường cung cấp memory consistency guarantees cho việc publish dữ liệu theo API của chúng. Nhưng memory visibility không tự chuyển ownership hoặc bảo đảm resource chưa bị close.

Ví dụ: đưa ByteBuffer vào BlockingQueue giúp consumer nhìn thấy trạng thái đã publish theo memory consistency contract, nhưng producer vẫn phải ngừng sửa buffer nếu ownership đã chuyển.

## 12. Ownership với các loại tài nguyên phổ biến

### 12.1 File và stream

- Component mở stream thường là owner.
- Method parse nhận stream thường là borrower.
- Caller đóng stream sau khi parse hoàn tất.
- Nếu stream được transfer cho background task, task nhận ownership và đóng sau completion.
- Nếu stream bị wrap trong BufferedInputStream, cần hiểu close của wrapper thường đóng underlying stream.

### 12.2 Database connection

- DataSource/pool thường sở hữu physical connection.
- Caller nhận logical connection handle và phải close handle.
- Close trả connection về pool theo semantics của pool.
- Không giữ connection trong async task sau khi transaction/scope đã kết thúc.
- Không dùng chung một JDBC Connection đồng thời giữa nhiều thread trừ khi driver/API và ứng dụng có hợp đồng rõ ràng; thông thường nên cấp connection theo task/transaction.

### 12.3 Socket và channel

- Owner mở socket/channel và đóng sau khi mọi operation hoàn tất.
- Borrower có thể đọc/ghi trong lease.
- Close có thể làm operation đang block kết thúc; phải hiểu API cụ thể.
- Async I/O cần giữ buffer tới completion.
- Shutdown cần dừng nhận việc mới, chờ hoặc hủy operation, rồi đóng channel.

### 12.4 Direct buffer và native memory

- Owner quản lý buffer hoặc pool.
- Borrower chỉ sử dụng trong lease.
- Không trả buffer về pool khi native/I/O operation còn dùng.
- DirectByteBuffer cleanup phụ thuộc runtime; không có close công khai.
- Native allocation cần wrapper AutoCloseable hoặc FFM Arena với lifetime xác định.

### 12.5 MemorySegment và Arena

Với FFM API, Arena là owner của các MemorySegment được cấp phát trong scope. Đóng Arena làm segment hết hiệu lực. Nếu segment được chia sẻ giữa nhiều thread, phải chọn Arena phù hợp và phối hợp không đóng khi còn operation đang dùng.

~~~java
try (Arena arena = Arena.ofShared()) {
    MemorySegment segment = arena.allocate(4096);
    submitAsync(segment);
    // Không đóng arena trước khi async operation hoàn tất.
}
~~~

Ví dụ trên chỉ minh họa một lỗi phổ biến: nếu submitAsync bất đồng bộ rồi block kết thúc ngay, arena đóng quá sớm. Cần nối lifetime của arena với completion stage hoặc một owner bao trùm operation.

## 13. Cleaner và finalization không thay thế ownership

### 13.1 Cleaner là fallback

Cleaner có thể đăng ký cleanup action khi object không còn reachable và được xử lý bởi cleaner mechanism. Đây là fallback hữu ích cho tài nguyên native, nhưng không cho thời điểm giải phóng xác định.

Cleanup action không nên giữ strong reference ngược tới object cần được thu hồi, nếu không object có thể không bao giờ trở nên phantom reachable. Action nên chỉ giữ native handle/state tối thiểu cần giải phóng.

### 13.2 Finalization không phải chiến lược quản lý tài nguyên

Finalization có timing không xác định, có thể làm chậm thu hồi object và đã bị deprecated for removal trong Java. Không dựa vào finalize() để đóng socket, file hoặc native memory.

### 13.3 Chủ động close trước, fallback sau

Một wrapper native resource có thể:

- Triển khai AutoCloseable.
- Đóng tường minh trong try-with-resources.
- Dùng Cleaner như safety net nếu caller quên close.
- Bảo đảm close idempotent.
- Không cho operation mới bắt đầu sau khi chuyển sang closing.
- Chờ in-flight operations trước khi free native handle.

Cleaner không thể sửa một ownership protocol sai; nó chỉ giảm hậu quả của một số đường quên cleanup.

## 14. Shutdown và quản lý tài nguyên đang hoạt động

Shutdown thường là lúc ownership lỗi bộc lộ:

- Executor dừng nhận task mới.
- Queue còn task chưa chạy.
- Task đang chạy giữ file/socket/buffer.
- Callback có thể chưa hoàn tất.
- Connection pool bắt đầu đóng.
- Native resource cần được giải phóng sau khi consumer cuối cùng kết thúc.

Một trình tự shutdown có thể là:

1. Ngừng nhận request/task mới.
2. Đánh dấu service chuyển sang trạng thái closing.
3. Ngừng phát hành lease mới.
4. Chờ operation đang chạy trong timeout đã định.
5. Hủy operation còn lại theo API hỗ trợ.
6. Dọn resource của task bị reject/cancel trước khi chạy.
7. Chờ xác nhận các native/asynchronous operation thực sự ngừng sử dụng buffer.
8. Đóng pool, channel, executor và owner resource theo dependency order.
9. Ghi nhận resource còn sống hoặc close failure.

Đóng owner trước khi borrower hoàn tất sẽ gây lỗi use-after-close. Chờ vô hạn borrower có thể làm shutdown treo. Cần deadline, cancellation policy và cách báo lỗi rõ ràng.

## 15. Chẩn đoán resource leak và use-after-close

### 15.1 Dấu hiệu leak

- File descriptor hoặc socket count tăng theo thời gian.
- Database pool hết connection dù request rate không tăng.
- Direct/mapped memory tăng và không giảm sau peak.
- Thread count hoặc executor queue tăng.
- Nhiều file handle còn mở sau khi job kết thúc.
- Heap dump cho thấy wrapper/resource object bị giữ bởi cache, queue hoặc ThreadLocal.
- Native memory/RSS tăng trong khi heap ổn định.

### 15.2 Dấu hiệu close quá sớm

- IOException báo stream/channel đã đóng.
- IllegalStateException khi truy cập MemorySegment đã hết scope.
- Native crash hoặc access violation do pointer đã free.
- Async write gửi dữ liệu sai vì buffer được tái sử dụng trước completion.
- Task trên executor nhận resource nhưng producer đã đóng ngay sau submit.

### 15.3 Công cụ điều tra

- JFR để xem I/O, socket, file, thread park, allocation và event liên quan runtime theo phiên bản.
- Thread dump để tìm task bị block, worker không hoàn tất hoặc executor starvation.
- Heap dump để tìm object graph giữ wrapper/reference.
- BufferPoolMXBean để theo dõi direct/mapped buffer pool.
- Native Memory Tracking để xem một số nhóm native memory do HotSpot quản lý.
- OS tools như lsof, /proc, handle tools hoặc process explorer để kiểm tra handle tùy nền tảng.
- Metrics ứng dụng cho active leases, pool checkout duration, in-flight operations, queue depth và close failures.

### 15.4 Metrics ownership hữu ích

Một resource pool hoặc wrapper có thể ghi:

| Metric | Mục đích |
|---|---|
| active resources | Số resource đang được mở/giữ. |
| active leases | Số borrower đang sử dụng. |
| lease duration | Phát hiện borrower giữ tài nguyên quá lâu. |
| close count/failure | Kiểm tra cleanup có diễn ra và có lỗi không. |
| in-flight operations | Không đóng resource khi operation còn chạy. |
| rejected/cancelled tasks | Phát hiện đường cleanup cho task chưa chạy. |
| pool idle bytes/count | Phát hiện pool giữ quá nhiều tài nguyên sau peak. |

Không ghi log nội dung nhạy cảm hoặc handle có thể bị khai thác. Dùng identifier nội bộ an toàn để nối lifecycle events.

## 16. Quy trình thiết kế ownership

Khi thêm một resource vào code:

1. **Xác định resource thực:** file descriptor, connection, native allocation, buffer, mapping, thread hay executor.
2. **Chọn owner:** một component cụ thể chịu trách nhiệm close/free.
3. **Định nghĩa borrower contract:** phạm vi, quyền truy cập, thread safety và quyền giữ reference.
4. **Chọn transfer point:** nếu ownership chuyển, xác định chính xác thao tác nào commit việc chuyển.
5. **Định nghĩa failure path:** reject, exception, timeout, cancel-before-start, cancel-while-running và shutdown.
6. **Đảm bảo cleanup đúng một lần:** close idempotent hoặc release-once token.
7. **Phối hợp in-flight operations:** không free resource cho tới khi mọi consumer đã ngừng truy cập.
8. **Xác định memory visibility:** publish dữ liệu qua executor/queue/future theo memory consistency contract.
9. **Đặt timeout và metrics:** theo dõi lease duration, queue, active operation và close failures.
10. **Test lifecycle:** success, failure, interruption, cancellation, concurrent close và shutdown.

### 16.1 Bảng ownership cho một pipeline

| Thành phần | Quyền | Trách nhiệm |
|---|---|---|
| Request handler | Tạo/nhận owner | Mở resource hoặc nhận ownership từ caller. |
| Parser | Borrower | Sử dụng trong call; không đóng. |
| Async writer | Owner sau transfer hoặc borrower có lease | Giữ buffer tới completion; release đúng lúc. |
| Queue | Giữ item đang chờ | Cleanup item nếu shutdown/drain theo contract. |
| Resource pool | Owner của pooled backing resource | Cấp/revoke lease, giới hạn capacity, đóng khi shutdown. |
| Service shutdown | Điều phối owner | Ngừng cấp lease, chờ operation, đóng resource theo thứ tự. |

## 17. Ví dụ tổng hợp: chuyển file handle sang worker

Giả sử service nhận file upload và muốn xử lý trên worker thread. Một thiết kế rõ ownership:

~~~java
final class UploadTask implements Runnable {
    private final InputStream ownedInput;

    UploadTask(InputStream ownedInput) {
        this.ownedInput = Objects.requireNonNull(ownedInput);
    }

    @Override
    public void run() {
        try (InputStream input = ownedInput) {
            processUpload(input);
        } catch (IOException error) {
            reportFailure(error);
        }
    }
}

void acceptUpload(InputStream input, ExecutorService executor) {
    UploadTask task = new UploadTask(input);
    try {
        executor.execute(task);
        // Ownership chuyển cho task sau khi execute nhận task.
    } catch (RejectedExecutionException rejected) {
        closeQuietly(input); // Transfer chưa xảy ra.
        throw rejected;
    }
}
~~~

Mẫu này xử lý submit rejection nhưng vẫn cần chính sách cho task đã được nhận rồi bị hủy khỏi queue trước khi run. Executor thông thường không tự gọi close trên resource nằm trong task. Có thể dùng task wrapper có cancel-before-run cleanup, hoặc một queue/dispatcher có lifecycle ownership riêng.

Nếu task đang chạy, cancellation cần yêu cầu dừng xử lý và đợi nó thoát khỏi vùng sử dụng trước khi đóng input. Đóng stream có thể là cơ chế interrupt I/O theo API cụ thể, nhưng không nên giả định mọi InputStream/native source đều phản hồi giống nhau.

## 18. Những hiểu lầm thường gặp

| Hiểu lầm | Cách hiểu đúng |
|---|---|
| Có reference tới resource nghĩa là sở hữu nó. | Reference chỉ cho phép truy cập; ownership là trách nhiệm close/free theo hợp đồng. |
| Method kết thúc thì tài nguyên nó truyền đi không còn được dùng. | Async task/callback/native operation có thể tiếp tục sau khi method trả về. |
| try-with-resources đóng mọi resource được dùng bên trong. | Chỉ resource được khai báo trong header mới tự động được đóng; borrower không nên tự đóng tài nguyên của caller. |
| Cancel Future nghĩa là operation đã dừng. | Cancellation có thể chỉ là request; phải xác nhận underlying operation không còn dùng resource. |
| Executor nhận task thì sẽ tự cleanup resource nếu task không chạy. | Executor không biết ownership của resource trong task; cần cleanup cho reject/cancel-before-start/shutdown. |
| AtomicBoolean close là đủ để an toàn với native pointer. | Nó ngăn double-close nhưng không bảo vệ in-flight native operations. |
| Thread-safe resource không cần ownership protocol. | Thread safety không quyết định ai đóng hoặc lifetime kéo dài tới đâu. |
| GC sẽ đóng socket/file đúng lúc. | GC timing không xác định và không thay thế close tường minh. |
| Cleaner là cách chính để quản lý native memory. | Cleaner là fallback; owner nên close chủ động và phối hợp operation đang chạy. |
| Đưa buffer vào BlockingQueue tự chuyển quyền sở hữu. | Queue chỉ chuyển reference và memory visibility; transfer là hợp đồng ứng dụng. |
| Đóng FileChannel luôn kết thúc mọi mapping/view liên quan. | Mapping có lifetime riêng; cần hiểu API và owner của mapping. |
| Reference counting chỉ cần AtomicInteger. | Acquire/close cần một điểm đồng bộ để tránh lease mới sau khi close bắt đầu. |

## 19. Checklist trước khi phát hành

- Mỗi tài nguyên có owner được xác định bằng code hoặc API contract.
- Method borrower không đóng hoặc giữ tài nguyên vượt quá phạm vi mượn.
- API trả resource nói rõ caller nhận ownership.
- Transfer có điểm commit và xử lý rejection.
- Task chưa chạy, task đang chạy và task bị cancel đều có cleanup path.
- Async operation giữ buffer/native memory tới completion thực sự.
- Callback contract mô tả thread, số lần gọi và lifetime của tham số.
- Shared resource có lease/reference-count protocol cân bằng.
- Acquire và close được đồng bộ để không phát hành lease sau khi closing.
- Close/free không xảy ra khi còn in-flight operation.
- try-with-resources được dùng ở owner scope; suppressed exceptions được quan sát khi cần.
- Shutdown ngừng cấp lease mới, xử lý queue/task và đóng theo dependency order.
- Cleaner/finalization không được dùng thay cho close chủ động.
- Metrics theo dõi active resource, lease duration, in-flight operation và close failures.
- Test success, exception, rejection, cancellation, concurrent close và shutdown.

## 20. Những điểm cần ghi nhớ

- Ownership xác định ai chịu trách nhiệm đóng/giải phóng tài nguyên; giữ một Java reference không tự tạo quyền sở hữu.
- Mô hình owner duy nhất với borrower có phạm vi rõ thường dễ kiểm soát nhất.
- try-with-resources phù hợp với owner scope; resource được mở trong method và không transfer thì nên đóng tại đó.
- API trả resource thường chuyển ownership cho caller; API nhận resource cần nói rõ là borrow hay nhận ownership.
- Transfer giữa thread chỉ hoàn tất khi có điểm commit rõ; submit thất bại hoặc task chưa chạy vẫn cần cleanup.
- Method trả về không có nghĩa asynchronous/native operation đã ngừng sử dụng buffer hoặc handle.
- Cancellation là yêu cầu dừng; chỉ close/free sau khi xác nhận không còn consumer truy cập.
- Reference counting cần cân bằng acquire/release và đồng bộ với transition sang closing.
- Thread safety, memory visibility và ownership safety là các vấn đề khác nhau; cần giải quyết cả ba.
- Direct buffer, mapping, MemorySegment/Arena, JNI handle và connection pool có semantics lifetime riêng.
- Cleaner là safety net, không thay thế close tường minh.
- Thiết kế ownership tốt phải bao gồm cả success, exception, rejection, timeout, cancellation và shutdown.
