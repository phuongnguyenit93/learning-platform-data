# Đóng client, connection pool, file và buffer theo ownership

Đóng resource đúng lúc là một phần của thiết kế ownership, không phải thao tác dọn dẹp thêm vào cuối chương trình. Nếu request tự đóng một HTTP client dùng chung, các request khác có thể thất bại. Nếu code đóng connection vật lý thay vì trả lease về pool, pool sẽ mất capacity. Nếu caller giải phóng buffer trong khi async consumer vẫn đang đọc, ứng dụng có thể gặp lỗi use-after-release. Ngược lại, nếu không có owner rõ ràng, file descriptor, socket, direct memory và connection có thể tồn tại lâu hơn vòng đời cần thiết.

Nguyên tắc cốt lõi: **resource có owner xác định; owner chịu trách nhiệm kết thúc lifetime và giải phóng resource đúng một lần theo contract.** Code chỉ mượn resource phải trả lease hoặc quyền sử dụng mà nó nhận. Khi ownership được chuyển giao, bên nhận tiếp quản trách nhiệm cleanup. Khi shutdown, phải dừng producer và consumer trước khi đóng resource chúng đang sử dụng.

Bài học thuộc module **RUNTIME_RESOURCE_MANAGEMENT**: học quản lý tài nguyên runtime của ứng dụng gồm CPU, heap và off-heap, thread, file, socket, connection pool và bộ đệm. Người học kiểm soát vòng đời cấp phát và thu hồi, đặt timeout, giới hạn tải, theo dõi chỉ số JVM/container và xử lý hiện tượng nghẽn hoặc rò rỉ. Trọng tâm là thiết kế ownership rõ ràng cho client, pool, file và buffer, đồng thời đóng chúng theo đúng thứ tự trong request lifecycle và graceful shutdown.

## 1. Ownership contract là gì?

Ownership contract trả lời bốn câu hỏi cho mỗi resource:

1. Ai tạo hoặc nhận resource từ factory?
2. Ai có quyền sử dụng và trong phạm vi thời gian nào?
3. Ai được phép đóng, release hoặc trả resource?
4. Khi ownership được chuyển giao, bên nào chịu trách nhiệm sau thời điểm chuyển giao?

Một reference tới resource không đồng nghĩa với quyền sở hữu resource. Nhiều component có thể cùng giữ reference tới một HTTP client hoặc pool, nhưng chỉ một component chịu trách nhiệm đóng resource dùng chung đó.

### 1.1. Owner, borrower và shared owner

| Vai trò | Trách nhiệm | Ví dụ |
|---|---|---|
| Owner | Tạo/nhận ownership, quản lý lifetime, đóng khi hết scope | Application runtime tạo HTTP client |
| Borrower | Dùng tạm, không đóng resource gốc; trả lease đúng contract | Request mượn JDBC connection |
| Shared user | Dùng resource có owner ở scope lớn hơn | Nhiều service dùng chung client |
| New owner | Nhận ownership qua transfer rõ ràng | Factory tạo stream rồi chuyển cho caller |
| Coordinator | Điều phối shutdown và chờ các owner con kết thúc | Application lifecycle manager |

Một borrower có thể sở hữu một lease dù không sở hữu resource vật lý phía dưới. Ví dụ Connection trả về từ pool đại diện cho một lần mượn connection; borrower phải gọi close để trả lease, nhưng pool vẫn giữ và tái sử dụng physical connection.

Trong ứng dụng dùng dependency injection, container có thể là owner của singleton client hoặc pool nếu nó tạo resource và có destroy lifecycle. Các service nhận object qua injection chỉ là borrower; không tự gọi close trên bean dùng chung. Nếu resource được tạo bên ngoài container, phải quy định rõ component nào nhận ownership và đăng ký cleanup ở đúng lifecycle.

### 1.2. Reference không tự động chuyển ownership

Truyền một object vào constructor không luôn có nghĩa constructor nhận ownership. API phải quy định rõ:

- create...() thường trả resource mới và chuyển quyền sở hữu cho caller.
- borrow...() trả lease hoặc view tạm thời; caller phải trả theo contract.
- use...() chỉ mượn resource trong callback và không giữ reference ra ngoài.
- set...() cần nói rõ object được copy, mượn hay nhận ownership.
- close() phải được gọi bởi owner hoặc bên được ủy quyền rõ ràng.

Tên method không thay thế tài liệu contract. Khi API không nói rõ ownership, hãy kiểm tra tài liệu của thư viện hoặc wrapper đang dùng trước khi quyết định ai đóng.

## 2. Lifetime và scope của resource

Resource thường sống ở một trong các scope:

| Scope | Resource thường gặp | Thời điểm kết thúc |
|---|---|---|
| Request | File stream, JDBC lease, response buffer | Request complete/cancel |
| Task | Temporary buffer, input stream, lock/permit | Task complete/abort |
| Component | File watcher, consumer, worker | Component stop |
| Application | HTTP client, connection pool, shared cache | Graceful shutdown |
| Process/OS | Native mapping, file descriptor, socket | Explicit release hoặc process exit |

Không đặt resource có lifetime dài hơn vào scope ngắn hơn nếu chi phí tạo/đóng lớn và nó được thiết kế để dùng chung. Cũng không giữ resource scope request trong singleton hoặc static field vì request kết thúc không còn đường cleanup tự nhiên.

### 2.1. Lifetime phải bao trùm mọi lần sử dụng

Một resource chỉ được đóng khi không còn operation hợp lệ sử dụng nó. Với async work, method caller trả về không đồng nghĩa operation đã kết thúc. Owner cần gắn cleanup với completion thật của operation, không chỉ với thời điểm tạo future hoặc gửi cancellation.

~~~text
Application owns HTTP client and pool
       |
       +-- Request A borrows client
       |       +-- Operation A uses socket
       |
       +-- Request B borrows client
               +-- Operation B uses socket

Shutdown:
  stop new requests
  wait/cancel active operations
  close client
  close separately-owned pool (if any)
~~~

Đóng client/pool khi Request A kết thúc sẽ ảnh hưởng Request B. Chỉ đóng resource app-scoped khi application owner đã dừng admission và đã xử lý các borrower đang hoạt động.

## 3. Quy tắc đóng và các API Java

### 3.1. AutoCloseable và try-with-resources

AutoCloseable cho phép resource được đóng tự động khi thoát khỏi try:

~~~java
try (InputStream input = Files.newInputStream(path);
     OutputStream output = Files.newOutputStream(target)) {
    input.transferTo(output);
}
~~~

Resource được khai báo sau sẽ được đóng trước. Trong ví dụ, output đóng trước rồi tới input. Nếu thân try ném exception và close() cũng ném exception, exception từ thân try là primary exception; lỗi đóng được lưu dưới dạng suppressed exception.

Try-with-resources phù hợp với resource có lifetime lexical và ownership nằm trong block. Không dùng nó cho client hoặc pool app-scoped nếu block chỉ là một request.

### 3.2. Closeable và AutoCloseable

- Closeable là abstraction thường dùng cho I/O; close() khai báo IOException và contract của interface mô tả hành vi đóng lặp lại không làm thêm việc.
- AutoCloseable rộng hơn, có thể ném exception khác và không tự đảm bảo mọi implementation đều idempotent.
- Với class tự viết, nên thiết kế close() an toàn khi được gọi lặp nếu điều đó phù hợp, nhưng vẫn giữ một owner để tránh double-close và race.

Không giả định mọi object có method close() đều có cùng semantics. Một số method close() trả lease về pool, một số đóng physical resource, một số chỉ ngừng nhận công việc.

### 3.3. Đóng theo thứ tự ngược dependency

Nếu A cần B để hoạt động, B phải còn sống trong khi A đang dừng. Vì vậy shutdown thường đi theo thứ tự ngược với khởi tạo:

~~~text
Create:
  file/pool/client
       |
       v
  repository/service
       |
       v
  request handlers / consumers

Close:
  stop admission
       |
       v
  stop handlers / consumers
       |
       v
  drain or cancel operations
       |
       v
  close repositories/services
       |
       v
  close client/pool/file owners
~~~

Thứ tự chính xác phụ thuộc dependency graph. Ví dụ service có thể cần client để flush telemetry trong lúc dừng; khi đó telemetry exporter phải dừng và flush trước khi client transport bị đóng.

## 4. HTTP client và connection pool

HTTP client thường được tái sử dụng giữa nhiều request để dùng chung connection pool, TLS/session state, cache và executor theo khả năng của implementation. Tạo client mới cho từng request làm tăng handshake, socket churn, ephemeral port usage, CPU và memory.

### 4.1. Client app-scoped

Nếu application tạo một client và inject vào nhiều service:

- Application lifecycle là owner.
- Service và request handler chỉ mượn client.
- Request kết thúc không được đóng client dùng chung.
- Shutdown dừng admission, chờ/cancel operation, rồi application owner đóng client.

Wrapper ở ví dụ dưới nhận ownership của client. Chỉ truyền vào client do wrapper/application owner tạo hoặc chuyển giao rõ ràng; nếu client chỉ được mượn từ một container/owner khác, wrapper không được đóng nó. Cờ closed giúp chặn truy cập sau shutdown nhưng không thay thế bước stop admission và drain borrower, vì check và close có thể race nếu vẫn còn thread sử dụng client.

Một ví dụ wrapper:

~~~java
final class ApplicationHttpResources implements AutoCloseable {
    private final HttpClient client;
    private final AtomicBoolean closed = new AtomicBoolean();

    ApplicationHttpResources(HttpClient client) {
        this.client = Objects.requireNonNull(client);
    }

    HttpClient client() {
        if (closed.get()) {
            throw new IllegalStateException("HTTP resources are closed");
        }
        return client;
    }

    @Override
    public void close() {
        if (!closed.compareAndSet(false, true)) {
            return;
        }
        // Gọi lifecycle API phù hợp với JDK/client implementation.
        client.close();
    }
}
~~~

Ví dụ này giả định JDK/client đang dùng cung cấp HttpClient.close() (API lifecycle của java.net.http.HttpClient có từ JDK 21). Với JDK cũ hơn hoặc client library khác, dùng cơ chế shutdown/close mà phiên bản đó hỗ trợ; không copy method này mà không kiểm tra version.

### 4.2. Client sở hữu pool và client dùng pool được inject

Có hai mô hình khác nhau:

**Client sở hữu pool nội bộ**

- Tạo client thường tạo hoặc quản lý pool bên trong.
- Application chỉ đóng client theo API của implementation.
- Không tìm cách đóng pool nội bộ qua reflection hoặc internal API.

**Application sở hữu pool và inject vào client**

- Application lifecycle manager sở hữu pool.
- Client là borrower của pool hoặc một dependent resource.
- Shutdown client trước để ngừng dispatch và giải phóng lease; sau đó đóng pool.
- Không để client còn hoạt động sau khi pool đã đóng.

Tài liệu cấu hình phải nói rõ pool được tạo ở đâu, ai đóng và client có tự đóng pool khi close hay không. Tránh hai owner cùng đóng một pool hoặc không owner nào đóng.

### 4.3. Connection pool: close lease, không close pool

Với JDBC:

~~~java
try (Connection connection = dataSource.getConnection();
     PreparedStatement statement =
             connection.prepareStatement("select id, name from item");
     ResultSet resultSet = statement.executeQuery()) {
    while (resultSet.next()) {
        consume(resultSet.getLong("id"), resultSet.getString("name"));
    }
}
~~~

Nếu dataSource là pool, gọi connection.close() trả connection lease về pool. Nó thường không đóng physical database socket ngay. Pool vẫn là app-scoped resource và chỉ được owner đóng trong application shutdown.

Với direct JDBC connection không qua pool, close() thường đóng connection vật lý. Cùng một method có thể mang semantics khác nhau tùy implementation; borrower chỉ nên tuân theo contract của DataSource/pool.

### 4.4. Pool phải sống lâu hơn mọi lease

Trình tự shutdown JDBC pool:

1. Ngừng nhận request mới và job mới sử dụng database.
2. Dừng consumer/worker tạo query mới.
3. Chờ transaction và query đang chạy trong grace period.
4. Hủy operation còn lại theo policy; xác nhận driver/database phản hồi cancellation.
5. Đợi connection lease được trả về hoặc hết thời gian drain.
6. Owner đóng pool.

Đóng pool khi borrower còn giữ connection có thể khiến query thất bại hoặc cleanup không hoàn tất. Nếu pool close timeout, ghi nhận số active/pending lease còn lại và owner của chúng.

### 4.5. Timeout, cancellation và lease cleanup

Một request timeout không tự trả JDBC lease nếu query vẫn chạy. Cần:

- Query/statement timeout được cấu hình ở driver/database layer.
- Cancellation được gửi qua API hỗ trợ và theo dõi tới khi query kết thúc.
- Connection chỉ trả về pool sau khi operation không còn sử dụng nó.
- Transaction được commit/rollback theo semantics; không trả connection với transaction state không xác định.

Không gọi connection.close() từ thread khác chỉ để làm pool metric giảm nếu query owner chưa dừng và driver không bảo đảm thao tác đó an toàn.

## 5. File, stream, channel và file lock

File descriptor là OS resource. Stream/channel thường sở hữu descriptor hoặc wrapper của nó; đóng wrapper có thể đóng resource underlying.

### 5.1. Ownership của stream wrapper

~~~java
try (BufferedInputStream buffered =
             new BufferedInputStream(Files.newInputStream(path))) {
    process(buffered);
}
~~~

Khi wrapper được thiết kế để đóng underlying stream, đóng buffered sẽ đóng raw. Vì wrapper đang nhận ownership, chỉ cần quản lý wrapper ở scope này. Nếu wrapper không sở hữu underlying resource theo API contract, owner phải giữ và đóng cả hai theo thứ tự đúng.

### 5.2. FileChannel và lock

FileChannel là resource cần đóng. FileLock cũng cần được release; khi channel đóng, lock gắn với channel thường được release theo contract của API, nhưng code vẫn nên thể hiện ownership rõ:

~~~java
try (FileChannel channel = FileChannel.open(
        path, StandardOpenOption.READ, StandardOpenOption.WRITE);
     FileLock lock = channel.lock()) {
    updateFile(channel);
}
~~~

Đảm bảo lock được release trước khi channel đóng. Nếu channel/lock được chia sẻ giữa nhiều operation, owner của component phải điều phối để không đóng channel khi operation còn dùng.

### 5.3. Chuyển ownership của stream

Một factory có thể mở stream rồi chuyển ownership cho caller:

~~~java
InputStream openOwnedStream(Path path) throws IOException {
    return Files.newInputStream(path);
}

try (InputStream input = openOwnedStream(path)) {
    process(input);
}
~~~

Contract của openOwnedStream nói caller nhận ownership và phải đóng. Một API khác có thể chỉ cho phép dùng trong callback để ngăn caller giữ resource quá scope:

~~~java
void withInput(Path path, IOConsumer<InputStream> action)
        throws IOException {
    try (InputStream input = Files.newInputStream(path)) {
        action.accept(input);
    }
}
~~~

Callback không được lưu stream để dùng sau khi method trả về. Nếu cần async processing, phải chuyển ownership sang một task scope riêng và chỉ đóng sau completion.

### 5.4. Mapped file có lifetime riêng

FileChannel.map() tạo MappedByteBuffer; đóng FileChannel không đảm bảo mapping được unmap ngay. Với API truyền thống, mapping có thể tồn tại cho tới khi buffer không còn reachable và JVM cleanup. Vì thế:

- Không coi channel close là bằng chứng mapping đã được giải phóng.
- Tránh giữ mapped buffer trong static cache vô hạn.
- Giới hạn số mapping và vùng mapping đang hoạt động.
- Không dùng reflection vào internal cleaner như cleanup contract mặc định.
- Nếu cần lifetime deterministic, dùng API/JDK có scoped mapping/unmapping được hỗ trợ công khai và kiểm tra đúng phiên bản.

Với JDK 22 trở lên, Foreign Function & Memory API cung cấp Arena/MemorySegment để quản lý lifetime native memory có scope rõ ràng; mapped segment có thể gắn với arena và được giải phóng khi arena đóng theo API contract. Đây là lựa chọn khác với MappedByteBuffer truyền thống, không nên trộn semantics của hai API.

Ví dụ scoped mapping trên JDK 22 trở lên:

~~~java
try (FileChannel channel = FileChannel.open(path, StandardOpenOption.READ);
     Arena arena = Arena.ofConfined()) {
    MemorySegment mapped = channel.map(
            FileChannel.MapMode.READ_ONLY, 0, channel.size(), arena);
    consume(mapped);
}
~~~

Arena được khai báo sau channel nên đóng trước; mapping kết thúc trước khi channel đóng. Segment không được giữ hoặc dùng sau khi block kết thúc.

## 6. Buffer trên heap, direct buffer và buffer có reference count

Từ “buffer” có thể chỉ các resource với lifecycle khác nhau:

| Loại | Memory/lifetime | Cleanup |
|---|---|---|
| byte[] / heap buffer | Java heap | Bỏ reference; GC thu hồi khi không còn reachable |
| ByteBuffer.allocateDirect() | Native/off-heap memory | Cleanup phụ thuộc JVM/GC; không có close contract phổ quát |
| FFM MemorySegment | Native memory trong Arena scope | Đóng Arena theo owner |
| Ref-counted buffer (ví dụ Netty ByteBuf) | Heap hoặc direct, có reference count | release() đúng số ownership reference |
| Pooled buffer lease | Buffer do pool quản lý | Return/release lease theo pool contract |

Không áp dụng cùng một cleanup method cho mọi loại buffer. clear() của ByteBuffer chỉ đổi position/limit; nó không xóa nội dung và không giải phóng direct memory. Bỏ reference tới direct buffer cũng không đảm bảo native memory được thu hồi ngay.

### 6.1. Heap buffer

Với byte[] hoặc heap ByteBuffer, ownership thường là ownership của object reference:

- Component giữ reference thì object còn reachable.
- Khi xử lý xong, bỏ reference khỏi queue/cache/field để GC có thể thu hồi.
- Không giữ payload lớn trong callback hoặc ThreadLocal sau request.
- Không cần gọi close() cho byte[] hay ByteBuffer heap.

Nếu object nằm trong cache, queue hoặc collection dùng chung, owner của collection phải có eviction/clear policy. Caller chỉ bỏ reference cục bộ không giúp thu hồi khi cache vẫn giữ reference.

### 6.2. Direct ByteBuffer

ByteBuffer.allocateDirect() cấp phát memory ngoài heap để hỗ trợ I/O. API ByteBuffer không cung cấp close()/release() phổ quát. Việc cleanup của direct buffer phụ thuộc JVM và garbage collection implementation.

Thực hành:

- Giới hạn số buffer và tổng capacity được giữ.
- Tái sử dụng buffer theo pool có bounded capacity và owner rõ.
- Không giữ direct buffer trong static map vô hạn.
- Không dựa vào System.gc() để giải phóng đúng thời điểm.
- Theo dõi direct buffer pool và container memory.

Nếu cần native memory lifetime xác định, cân nhắc FFM Arena/MemorySegment trên JDK hỗ trợ thay vì tự gọi internal cleaner.

### 6.3. Arena và MemorySegment

Ví dụ dùng arena làm owner cho native allocation:

~~~java
try (Arena arena = Arena.ofConfined()) {
    MemorySegment segment = arena.allocate(1024);
    segment.set(ValueLayout.JAVA_BYTE, 0, (byte) 42);
    consume(segment);
}
~~~

Khi scope đóng, arena giải phóng các segment thuộc arena theo contract. MemorySegment không được dùng sau khi arena đóng. Với Arena.ofConfined(), truy cập bị giới hạn theo thread owner; nếu cần chia sẻ giữa thread, chọn shared arena phù hợp và vẫn kiểm soát concurrency/lifetime.

Không trả segment ra ngoài scope rồi đóng arena ngay. Nếu ownership được chuyển sang async task, arena phải sống tới khi task hoàn tất hoặc task nhận một scope khác.

### 6.4. Reference-counted buffer

Một số thư viện networking, đặc biệt Netty, dùng reference counting để xác định thời điểm buffer có thể được tái sử dụng/giải phóng. Mỗi ownership reference phải được release đúng một lần.

Quy tắc:

- Khi component tạo buffer và giữ ownership ban đầu, component đó chịu trách nhiệm release.
- Khi transfer ownership sang consumer, producer không release nữa sau khi transfer thành công.
- Khi nhiều component cùng cần giữ buffer, dùng retain theo contract để tạo reference ownership bổ sung.
- Mỗi reference đã retain phải có một release tương ứng.
- Slice/duplicate có thể chia sẻ storage/reference count; không mặc định view mới tạo thêm ownership reference.
- Nếu submit async task, ownership phải đi theo task và release khi task hoàn tất hoặc bị loại khỏi queue.

Ví dụ khái niệm:

~~~java
ByteBuf buffer = allocator.buffer();
boolean transferred = false;
try {
    encode(buffer);
    submitToConsumer(buffer);
    transferred = true; // Consumer nhận ownership theo contract.
} finally {
    if (!transferred) {
        buffer.release();
    }
}
~~~

Ví dụ chỉ đúng khi submitToConsumer có contract transfer ownership nếu submit thành công và không giữ buffer nếu submit thất bại. Nếu API chỉ mượn buffer, producer phải giữ ownership và chỉ release sau completion callback. Viết rõ contract của queue/consumer thay vì dựa vào giả định.

### 6.5. Buffer bị reject hoặc cancel trước khi chạy

Nếu task giữ buffer được submit vào bounded queue nhưng bị reject, owner hiện tại vẫn phải release. Nếu task đã vào queue rồi bị cancel trước khi bắt đầu, queue/task coordinator phải cleanup payload. Nếu task đang chạy, consumer chỉ release sau khi không còn truy cập buffer.

Mỗi đường đi cần xác định:

- Submit thành công và consumer hoàn tất.
- Submit thất bại/rejected.
- Task bị remove khỏi queue.
- Cancel trước khi bắt đầu.
- Cancel khi đang chạy.
- Shutdown drain queue.
- Consumer ném exception.

Leak thường xuất hiện ở nhánh ít được test như rejection, timeout hoặc shutdown, chứ không phải happy path.

## 7. Chuyển ownership an toàn qua async boundary

Async boundary làm ownership khó nhìn thấy vì method trả về trước khi resource được dùng xong. Có ba pattern thường gặp:

### 7.1. Borrow trong callback đồng bộ

Caller giữ resource mở trong suốt callback; callback không được lưu reference ra ngoài:

~~~java
withConnection(connection -> {
    executeQuery(connection);
});
~~~

Owner của withConnection acquire và trả lease sau khi callback kết thúc.

### 7.2. Transfer cho task

~~~java
OwnedBuffer owned = createOwnedBuffer();
try {
    executor.execute(() -> {
        try (owned) {
            consume(owned.buffer());
        }
    });
    // Ownership đã chuyển cho task nếu execute thành công.
} catch (RejectedExecutionException rejected) {
    owned.close();
    throw rejected;
}
~~~

Đoạn minh họa giả định OwnedBuffer là wrapper do ứng dụng định nghĩa và chỉ được close một lần; lambda giữ ownership sau khi submit thành công. Trong implementation thực, phải xử lý cả shutdown race, task bị remove khỏi queue và cancellation-before-start. Nếu executor có policy chạy task ở caller hoặc discard task, ownership contract phải phản ánh policy đó.

OwnedBuffer phải implement AutoCloseable. Không dùng rejection/discard policy âm thầm cho task đang giữ resource nếu policy không có hook cleanup cho task bị bỏ. Một số executor policy có thể trả về mà không chạy task, ví dụ CallerRunsPolicy khi executor đã shutdown; khi đó cờ transferred sẽ đúng nhưng consumer không bao giờ release buffer. Dùng policy reject rõ ràng hoặc wrapper điều phối cleanup cho mọi task bị drop. Nếu shutdownNow trả về các task chưa chạy, coordinator phải release resource mà những task đó sở hữu.

### 7.3. Completion callback giữ resource tới khi operation kết thúc

~~~java
OwnedBuffer owned = createOwnedBuffer();
CompletionStage<Result> stage;
try {
    stage = client.sendAsync(owned.buffer());
} catch (Throwable failure) {
    owned.close();
    throw failure;
}

stage.whenComplete((result, failure) -> owned.close());
~~~

Ví dụ chỉ đúng nếu completion stage báo operation không còn truy cập buffer. Một số client có thể copy payload trước khi return; số khác có thể dùng buffer tới khi network write hoàn tất. Phải kiểm tra contract của client. Nếu cancellation làm future complete trước khi I/O thực sự dừng, cleanup phải gắn với termination callback thực tế.

### 7.4. Không release khi caller chỉ ngừng chờ

Caller timeout hoặc Future.cancel(true) không luôn chứng minh operation đã dừng. Nếu resource được release ngay lúc caller ngừng chờ, operation còn chạy có thể truy cập buffer đã release hoặc connection đã trả pool. Owner phải theo dõi actual completion/abort và chỉ release sau đó.

## 8. Đóng an toàn khi khởi tạo thất bại một phần

Khởi tạo nhiều resource có thể thất bại giữa chừng. Những resource đã tạo thành công vẫn cần được đóng:

~~~java
RuntimeResources initialize() throws Exception {
    HttpClient client = createClient();
    ConnectionPool pool = null;
    FileChannel channel = null;

    try {
        pool = createPool();
        channel = FileChannel.open(path, StandardOpenOption.READ);
        // Constructor nhận ownership khi khởi tạo thành công.
        return new RuntimeResources(client, pool, channel);
    } catch (Exception | Error failure) {
        closeAndSuppress(failure, channel, pool, client);
        throw failure;
    }
}
~~~

Đây là pseudocode: ConnectionPool và RuntimeResources là abstraction của ứng dụng. Helper closeAndSuppress đóng theo thứ tự nhận vào, bỏ qua resource null, gắn lỗi close vào primary exception bằng addSuppressed và khôi phục interrupt flag sau khi đã thử đóng tất cả resource:

~~~java
static void closeAndSuppress(
        Throwable primary, AutoCloseable... resources) {
    boolean interrupted = false;
    for (AutoCloseable resource : resources) {
        if (resource == null) {
            continue;
        }
        try {
            resource.close();
        } catch (InterruptedException failure) {
            interrupted = true;
            if (failure != primary) {
                primary.addSuppressed(failure);
            }
        } catch (Exception failure) {
            if (failure != primary) {
                primary.addSuppressed(failure);
            }
        }
    }
    if (interrupted) {
        Thread.currentThread().interrupt();
    }
}
~~~

Trong code production, dùng helper có kiểu phù hợp để:

- Đóng theo thứ tự ngược khởi tạo.
- Không bỏ qua cleanup resource đã tạo.
- Giữ exception khởi tạo làm primary exception.
- Thêm lỗi close dưới dạng suppressed exception.
- Không đóng resource mà factory chưa chuyển ownership cho caller.

Với nhiều resource lexical, try-with-resources thường đơn giản và an toàn hơn tự viết cleanup. Với object graph dài sống, một lifecycle owner có thể giữ danh sách resource đã acquire và đóng theo thứ tự dependency.

## 9. Graceful shutdown theo ownership

Shutdown là một quá trình phối hợp, không phải gọi close() đồng loạt trên mọi field.

### 9.1. Các phase

1. **Stop admission:** ngừng nhận request/job mới và chuyển readiness sang trạng thái không nhận traffic.
2. **Stop producers:** dừng scheduler, message poller, file watcher và background producer.
3. **Drain consumers:** cho request/task đang chạy hoàn tất trong grace period.
4. **Cancel remaining work:** gửi cancellation cho operation vượt deadline hoặc shutdown budget.
5. **Wait for termination:** chờ worker/I/O thực sự dừng hoặc hết giới hạn chờ.
6. **Close component resources:** đóng stream, channel, lease, buffer thuộc component.
7. **Close shared clients/pools:** application owner đóng client/pool sau khi borrower đã dừng.
8. **Flush observability:** flush logs/traces/metrics nếu transport còn sống.
9. **Finish:** xác nhận resource đã đóng và process có thể kết thúc.

Thứ tự giữa các bước có thể khác theo dependency graph. Ví dụ telemetry exporter có thể cần HTTP client để flush; vì vậy dừng exporter/flush trước khi đóng transport client.

### 9.2. Grace period và shutdown deadline

Đặt một shutdown deadline tổng. Mỗi phase nhận phần thời gian còn lại, không tự chờ vô hạn:

\[
T_{shutdown}=T_{stop}+T_{drain}+T_{cancel}+T_{close}+T_{flush}
\]

Nếu hết grace period:

- Dừng chờ các task không còn khả năng hoàn tất trong budget.
- Gửi cancellation theo contract.
- Ghi nhận operation/resource còn sống.
- Đóng resource có thể đóng an toàn.
- Để supervisor/process manager áp dụng hard termination sau deadline cuối cùng.

Không giữ process mãi chỉ vì một borrower không trả lease. Nhưng cũng không giả vờ resource đã release khi operation vẫn đang dùng; ghi rõ phần cleanup chưa hoàn tất.

### 9.3. Ví dụ lifecycle owner

~~~java
final class ApplicationRuntime implements AutoCloseable {
    private final HttpServer server;
    private final ExecutorService workers;
    private final Repository repository;
    private final ConnectionPool pool;
    private final AtomicBoolean closed = new AtomicBoolean();

    ApplicationRuntime(
            HttpServer server,
            ExecutorService workers,
            Repository repository,
            ConnectionPool pool) {
        this.server = server;
        this.workers = workers;
        this.repository = repository;
        this.pool = pool;
    }

    @Override
    public void close() throws Exception {
        if (!closed.compareAndSet(false, true)) {
            return;
        }

        server.stop(1); // Ngừng nhận request; grace semantics tùy server.
        workers.shutdown();
        try {
            if (!workers.awaitTermination(10, TimeUnit.SECONDS)) {
                List<Runnable> neverStarted = workers.shutdownNow();
                cleanupAbandonedTasks(neverStarted);
                if (!workers.awaitTermination(2, TimeUnit.SECONDS)) {
                    throw new TimeoutException(
                            "Workers still use shared dependencies");
                }
            }
        } catch (InterruptedException interrupted) {
            List<Runnable> neverStarted = workers.shutdownNow();
            cleanupAbandonedTasks(neverStarted);
            Thread.currentThread().interrupt();
            throw interrupted;
        }

        // closeAll đóng ngược danh sách: repository trước, pool sau.
        closeAll(List.of(pool, repository));
    }
}
~~~

Đây là skeleton minh họa; server, repository và pool phải triển khai contract lifecycle tương ứng. cleanupAbandonedTasks phải release resource của task chưa chạy. Nếu worker vẫn chưa terminate sau grace period, hoặc shutdown bị interrupt, ví dụ không đóng dependency mà worker còn có thể sử dụng; nó báo lỗi để process manager kết thúc process theo hard deadline. closeAll tiếp tục đóng pool nếu repository.close() lỗi. Nếu Repository sở hữu pool, chỉ đưa repository vào closeAll và không đóng pool lần nữa ở ApplicationRuntime.

## 10. Xử lý exception khi close

Cleanup failure không được che mất lỗi chính hoặc làm các resource phía sau không được đóng.

### 10.1. Try-with-resources và suppressed exception

~~~java
try (ResourceA a = openA();
     ResourceB b = openB()) {
    use(a, b);
}
~~~

Nếu use() ném exception và b.close()/a.close() cũng lỗi, Java giữ exception từ thân block làm primary và gắn close errors vào getSuppressed(). Nếu chỉ có lỗi close, lỗi đầu tiên được ném và các lỗi close tiếp theo có thể là suppressed.

Log cả primary và suppressed exceptions. Chỉ log getMessage() có thể làm mất thông tin cleanup failure.

### 10.2. Đóng nhiều resource trong lifecycle owner

Với danh sách resource dài sống, cần tiếp tục đóng các resource khác ngay cả khi một close() lỗi:

~~~java
static void closeAll(List<? extends AutoCloseable> resources)
        throws Exception {
    Exception first = null;
    boolean interrupted = false;
    for (int i = resources.size() - 1; i >= 0; i--) {
        try {
            resources.get(i).close();
        } catch (InterruptedException failure) {
            interrupted = true;
            if (first == null) {
                first = failure;
            } else if (first != failure) {
                first.addSuppressed(failure);
            }
        } catch (Exception failure) {
            if (first == null) {
                first = failure;
            } else if (first != failure) {
                first.addSuppressed(failure);
            }
        }
    }
    if (interrupted) {
        Thread.currentThread().interrupt();
    }
    if (first != null) {
        throw first;
    }
}
~~~

Danh sách phải được sắp theo thứ tự acquire để vòng lặp đóng ngược dependency. Trong production, xác định cách xử lý Error, interruption và resource có close timeout riêng; ví dụ trên tập trung vào checked/runtime Exception.

### 10.3. Không nuốt lỗi close một cách im lặng

Một số cleanup có thể best-effort, nhưng phải có chính sách:

- Ghi log có resource name, owner và lifecycle phase.
- Tăng metric cleanup failure.
- Giữ suppressed exception.
- Không log secret hoặc dữ liệu nhạy cảm.
- Phân biệt lỗi đóng có thể retry với lỗi không thể phục hồi.

Đừng catch rồi bỏ qua mọi exception để shutdown luôn báo thành công. Nếu file flush hoặc transaction rollback thất bại, trạng thái dữ liệu có thể chưa an toàn.

## 11. Những lỗi ownership thường gặp

| Lỗi | Hậu quả | Cách sửa |
|---|---|---|
| Mỗi request tạo và đóng shared client | Socket/TLS churn, latency cao | Dùng client app-scoped |
| Request đóng pool được inject | Request khác mất connection | Borrower không đóng owner resource |
| Không đóng JDBC lease | Pool exhaustion | try-with-resources quanh từng lease |
| Hai component cùng nghĩ mình là owner | Double-close/race | Chỉ định một lifecycle owner |
| Không component nào nhận ownership | File/FD/native leak | Contract transfer rõ |
| Đóng pool trước khi worker dừng | Query/operation bị ngắt ngoài ý muốn | Stop/drain worker trước |
| Đóng channel khi async write còn chạy | I/O failure hoặc dữ liệu thiếu | Gắn lifetime channel với operation |
| Release direct/ref-counted buffer quá sớm | Use-after-release/corruption | Transfer/retain đúng contract |
| Quên release buffer khi queue reject | Native memory leak | Cleanup nhánh rejection |
| Release hai lần cùng reference | Double-release exception/corruption | Atomic ownership state và một owner |
| Chỉ cleanup happy path | Leak khi timeout/cancel/shutdown | Test mọi terminal path |
| Dựa vào GC để đóng file/socket/pool | Resource release không xác định | Explicit close ở owner |

## 12. Quan sát ownership và phát hiện leak

Để biết resource có được đóng đúng, theo dõi:

- Số client/pool đang mở và thời gian sống.
- Connection active/idle/pending và lease age.
- File descriptor count theo process và loại.
- Open channel/stream/lock do component sở hữu.
- Direct buffer count/capacity/used.
- Ref-count leak detector của thư viện nếu có.
- Số task còn giữ resource sau timeout.
- Close attempts, close successes và cleanup failures.
- Shutdown duration và số resource còn active sau grace period.

### 12.1. Cân bằng acquire và release

Với resource có acquire/release rõ:

\[
\text{outstanding}=\text{acquired}-\text{released}
\]

Trong đó released chỉ tăng khi release thực sự thành công theo contract. Nếu acquire tăng nhưng outstanding không trở về baseline sau khi workload dừng, cần tìm owner chưa release hoặc operation chưa terminate.

Không dùng resource ID làm metric label vì cardinality có thể không giới hạn. Dùng loại resource, pool, component và outcome có tập giá trị hữu hạn; chi tiết từng instance để trong sampled logs/traces.

### 12.2. Leak detection trong test

Test nên xác minh:

- Resource được đóng khi block thành công.
- Resource vẫn được đóng khi body ném exception.
- Partial initialization đóng các resource đã tạo.
- Borrower close lease nhưng pool vẫn sống.
- Owner close pool sau khi borrower kết thúc.
- Rejection/cancellation-before-start release payload.
- Async completion release đúng thời điểm.
- Close failure không ngăn resource khác được đóng.
- Gọi application shutdown hai lần không làm double-close nguy hiểm.

Với direct/native memory, kiểm tra xu hướng usage sau nhiều chu kỳ workload; không chỉ assert heap usage. Với file/socket, so sánh FD/socket count trước và sau test, có allowance cho runtime/system descriptors.

## 13. Checklist thiết kế ownership

Trước khi tạo resource:

- Xác định owner và scope lifetime.
- Xác định resource được share hay exclusive.
- Ghi rõ API trả owned resource, borrowed view hay lease.
- Xác định ai đóng underlying resource và ai chỉ trả lease.
- Xác định behavior khi khởi tạo thất bại một phần.

Trong lúc sử dụng:

- Resource chỉ được dùng trong lifetime hợp lệ.
- Borrower không đóng shared owner resource.
- Ownership transfer chỉ xảy ra tại boundary rõ ràng.
- Async task giữ resource tới actual completion/abort.
- Mọi nhánh success/error/reject/cancel đều có cleanup.
- Buffer reference count được cân bằng theo từng ownership reference.

Khi shutdown:

- Stop admission và producer trước.
- Drain/cancel operation trong deadline hữu hạn.
- Chờ consumer dừng trước khi đóng dependency.
- Đóng theo thứ tự ngược dependency graph.
- Đóng client trước pool nếu client phụ thuộc pool được inject.
- Đóng pool sau khi lease được trả hoặc grace period hết.
- Release file lock/channel/stream và buffer theo owner.
- Flush telemetry trước khi đóng transport cần cho exporter.
- Ghi nhận cleanup failure và resource còn tồn tại.

Ownership rõ ràng giúp xác định ai được dùng, ai phải đóng và thời điểm resource hết lifetime. Khi client/pool app-scoped, file/channel theo task scope và buffer theo ownership reference được quản lý đúng, ứng dụng tránh double-close, use-after-release và resource leak; graceful shutdown cũng có thể dừng producer, drain consumer rồi giải phóng tài nguyên theo đúng dependency order.
