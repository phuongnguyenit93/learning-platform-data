# Slice, duplicate và quan hệ chia sẻ vùng nhớ gốc

Java NIO cho phép tạo nhiều view trên cùng một vùng dữ liệu. Một view có thể nhìn thấy một đoạn nhỏ bằng slice(), một view khác có thể đọc toàn bộ vùng bằng duplicate(), và một view read-only có thể chia sẻ dữ liệu nhưng chặn thao tác ghi qua chính view đó. Các view có position, limit và mark riêng, nhưng thay đổi byte trong vùng nhớ chung vẫn được nhìn thấy từ những view khác.

Đây là cách hiệu quả để parser, codec và pipeline streaming chia sẻ dữ liệu mà không phải copy mỗi trường hoặc mỗi frame. Tuy nhiên, view không phải bản sao độc lập. Giữ một slice nhỏ có thể giữ backing array hoặc direct allocation lớn còn sống; ghi qua một alias có thể làm thay đổi dữ liệu mà consumer khác đang đọc; và việc quản lý lifetime của view phải tuân theo owner của vùng nhớ.

Một khái niệm liên quan là reference counting trong thư viện như Netty. JDK ByteBuffer không có retain()/release() và không dùng reference count công khai. Netty ByteBuf có reference count rõ ràng; các view dẫn xuất thường chia sẻ counter với buffer gốc. Vì vậy, phải hiểu view nào chỉ chia sẻ reference count và view nào tăng counter để có thể chuyển ownership an toàn qua thread hoặc callback bất đồng bộ.

Trong phạm vi **RUNTIME_RESOURCE_MANAGEMENT**, bài học giúp người học hiểu quan hệ giữa view và vùng nhớ gốc, kiểm soát heap/direct memory, tránh copy không cần thiết, tránh use-after-release và xây dựng pipeline streaming có backpressure cùng cleanup rõ ràng.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích position, limit và capacity của Buffer.
- Phân biệt slice(), duplicate() và asReadOnlyBuffer().
- Xác định phần dữ liệu mà một view chia sẻ với buffer gốc.
- Phân biệt cursor state độc lập với nội dung byte dùng chung.
- Hiểu ảnh hưởng của flip(), clear(), compact() và absolute access.
- Xử lý byte order khi tạo view trên dữ liệu nhị phân.
- Nhận biết một slice nhỏ có thể giữ backing allocation lớn.
- Phân biệt lifecycle của JDK ByteBuffer với Netty ByteBuf.
- Dùng retain()/release() và retainedSlice()/retainedDuplicate() đúng ownership.
- Chuyển buffer qua thread, executor hoặc streaming pipeline an toàn.
- Thiết kế backpressure và giới hạn số byte đang được giữ.
- Theo dõi direct memory, pooled buffer, reference-count leak và use-after-release.

## 1. Buffer state: position, limit và capacity

Buffer có ba chỉ số điều khiển cách đọc/ghi:

- **capacity:** số phần tử tối đa của buffer, không thay đổi sau khi tạo.
- **limit:** ranh giới mà thao tác đọc/ghi không được vượt qua.
- **position:** vị trí hiện tại của lần đọc hoặc ghi tiếp theo.

Với ByteBuffer, các chỉ số tính theo byte. Luôn có quan hệ:

\[
0 \le position \le limit \le capacity
\]

Ví dụ position = 4, limit = 7 và capacity = 16:

~~~text
index:       0   1   2   3   4   5   6   7   8 ... 15
             ^               ^           ^           ^
             start           position    limit       capacity
                             |-----------|
                              remaining
~~~

Các thao tác tương đối như get(), put() và bulk read/write tiến position. Các thao tác absolute như get(index) và put(index, value) truy cập theo index mà không thay đổi position; với các overload truy cập một phần tử, index phải nằm trong vùng [0, limit).

### 1.1. Chuyển từ ghi sang đọc

Một buffer mới thường ở chế độ ghi với position = 0 và limit = capacity. Sau khi ghi N byte, position = N. Gọi flip() sẽ đặt limit = N và position = 0 để đọc phần vừa ghi.

~~~java
ByteBuffer buffer = ByteBuffer.allocate(16);
buffer.put((byte) 10);
buffer.put((byte) 20);
buffer.put((byte) 30);

buffer.flip();
while (buffer.hasRemaining()) {
    consume(buffer.get());
}
~~~

### 1.2. clear() không xóa dữ liệu

clear() chỉ đặt position = 0, limit = capacity và bỏ mark. Nó không ghi số 0 lên các byte cũ. Nếu buffer được tái sử dụng giữa tenant hoặc chứa secret, phải xóa nội dung theo policy trước khi đưa lại pool.

### 1.3. compact() giữ phần chưa đọc

compact() dịch các byte còn lại từ position tới limit về đầu buffer, đặt position ngay sau vùng vừa dịch và limit = capacity. Nó thay đổi nội dung vùng nhớ, vì vậy mọi view đang chia sẻ vùng đó có thể nhìn thấy kết quả compact.

~~~java
ByteBuffer buffer = ByteBuffer.allocate(8);
buffer.put(new byte[] {1, 2, 3, 4, 5});
buffer.flip();

buffer.get();
buffer.get();
buffer.compact();

// Hai byte chưa đọc đầu tiên đã bị bỏ qua.
// Các byte 3, 4, 5 được chuyển về đầu buffer.
~~~

Không gọi compact() trong khi một consumer khác đang đọc cùng vùng dữ liệu nếu không có đồng bộ/ownership phù hợp.

## 2. Slice: view trên một vùng con

slice() tạo buffer mới có nội dung bắt đầu tại position hiện tại của buffer gốc và kéo dài tới limit hiện tại. View mới có:

- position = 0.
- limit = số byte còn lại của buffer gốc.
- capacity = số byte còn lại của buffer gốc.
- vùng byte được chia sẻ với buffer gốc, không copy.

Ví dụ:

~~~java
ByteBuffer parent = ByteBuffer.allocate(16);
parent.position(4);
parent.limit(12);

ByteBuffer slice = parent.slice();

// slice: position=0, limit=8, capacity=8
slice.put(0, (byte) 99);

// Byte tại index 4 của parent cũng thay đổi.
byte value = parent.get(4);
~~~

Slice có index 0 riêng, nhưng index 0 của slice tương ứng với index 4 của parent trong ví dụ. Việc đổi position/limit của slice không đổi position/limit của parent; việc đổi byte trong vùng chung được nhìn thấy từ cả hai.

### 2.1. Slice có index và length

Từ Java 13, ByteBuffer cung cấp slice(index, length) để tạo view trên một vùng xác định theo index của buffer gốc. Method này không cần thay đổi position/limit của buffer gốc:

~~~java
ByteBuffer field = parent.slice(4, 8);
~~~

Index và length phải hợp lệ theo limit của buffer. View mới bắt đầu tại index 0, capacity và limit bằng length.

Nếu dùng JDK cũ hơn, có thể tạm thay đổi position/limit rồi gọi slice(), nhưng cần khôi phục state trong finally hoặc dùng duplicate() làm cursor tạm để không làm ảnh hưởng caller.

### 2.2. Slice hữu ích cho parsing

Giả sử một frame gồm header 4 byte và payload còn lại. Parser có thể tạo view payload:

~~~java
ByteBuffer frame = receiveBuffer.slice();
if (frameLength < 0 || frameLength > frame.remaining()) {
    throw new IllegalArgumentException("Invalid frame length");
}
frame.limit(frameLength);

ByteBuffer header = frame.slice(0, 4);
ByteBuffer payload = frame.slice(4, frameLength - 4);

parseHeader(header);
dispatchPayload(payload);
~~~

Các view không copy payload. Nhưng nếu dispatchPayload giữ view lâu dài, receiveBuffer backing vùng nhớ có thể không được tái sử dụng hoặc giải phóng theo kế hoạch ban đầu. Cần quyết định payload được xử lý đồng bộ, copy sang vùng sở hữu riêng hay giữ một lease/reference riêng.

## 3. Duplicate: cursor độc lập trên cùng vùng dữ liệu

duplicate() tạo một buffer mới có cùng nội dung, capacity, position và limit với buffer gốc tại thời điểm gọi. Hai buffer có cursor state riêng nhưng chia sẻ dữ liệu byte.

~~~java
ByteBuffer source = ByteBuffer.allocate(16);
source.put(new byte[] {10, 20, 30, 40});
source.flip();
source.position(1);

ByteBuffer reader = source.duplicate();

// Chỉ reader tiến position.
byte value = reader.get();

// source vẫn có position = 1.
int originalPosition = source.position();
~~~

Duplicate hữu ích khi hai consumer cần đọc cùng dữ liệu nhưng cần cursor riêng. Nó cũng hữu ích để một method không làm thay đổi position/limit của caller.

### 3.1. Duplicate không phải snapshot

Nếu một thread ghi byte qua source, reader có thể nhìn thấy byte mới. Duplicate không bảo đảm snapshot nhất quán và không tự tạo memory barrier cho dữ liệu được chia sẻ giữa thread.

Nếu hai thread truy cập cùng vùng dữ liệu, cần quy định ownership, synchronization hoặc handoff an toàn. Cursor độc lập không có nghĩa nội dung độc lập.

### 3.2. Dùng duplicate để đọc mà không đổi cursor caller

~~~java
static byte[] copyRemaining(ByteBuffer input) {
    ByteBuffer view = input.duplicate();
    byte[] result = new byte[view.remaining()];
    view.get(result);
    return result;
}
~~~

Method này không thay đổi position của input. Tuy nhiên, nó vẫn copy dữ liệu sang byte array mới; duplicate chỉ tránh thay đổi cursor, không loại bỏ chi phí copy trong bước tạo result.

## 4. Read-only view

asReadOnlyBuffer() tạo view không cho phép ghi qua chính view đó. Nội dung vẫn chia sẻ với buffer gốc:

~~~java
ByteBuffer writable = ByteBuffer.allocate(8);
writable.put(new byte[] {1, 2, 3, 4});
writable.flip();

ByteBuffer readOnly = writable.asReadOnlyBuffer();
byte first = readOnly.get();

// readOnly.put((byte) 9); // ném ReadOnlyBufferException
~~~

Nếu một alias writable khác sửa byte, readOnly view vẫn nhìn thấy thay đổi. Read-only chỉ ngăn ghi qua view đó; nó không làm dữ liệu bất biến toàn cục.

Dùng read-only view để truyền dữ liệu cho consumer chỉ đọc khi producer cam kết không sửa vùng nhớ trong thời gian consumer dùng. Nếu producer tiếp tục tái sử dụng buffer, read-only view vẫn có thể quan sát dữ liệu bị thay đổi.

## 5. So sánh slice, duplicate và read-only view

| Phương thức | Vùng dữ liệu | Cursor state | Có ghi qua view? | Có copy byte? |
|---|---|---|---|---|
| slice() | Phần còn lại từ position tới limit | Mới, position 0 | Có nếu nguồn writable | Không |
| slice(index, length) | Vùng được chỉ định | Mới, position 0 | Có nếu nguồn writable | Không |
| duplicate() | Toàn bộ vùng buffer | Sao chép position/limit hiện tại | Có nếu nguồn writable | Không |
| asReadOnlyBuffer() | Toàn bộ vùng buffer | Sao chép position/limit hiện tại | Không | Không |

Các view có mark riêng/không được kế thừa như một cursor state dùng chung. Gọi position(), limit(), mark() hoặc reset() trên view không điều khiển view khác.

### 5.1. Byte order của view

ByteBuffer có byte order để diễn giải primitive nhiều byte như short, int, long, float và double. Các method tạo view như slice(), duplicate() và asReadOnlyBuffer() khởi tạo byte order của buffer mới là BIG_ENDIAN theo contract của ByteBuffer. Nếu protocol dùng LITTLE_ENDIAN, đặt lại order trên từng view:

~~~java
ByteBuffer payload = parent.slice()
        .order(ByteOrder.LITTLE_ENDIAN);

int length = payload.getInt();
~~~

Đừng giả định view tự giữ byte order đã cấu hình trên buffer gốc. Hãy đặt order rõ ràng ở nơi parse field.

## 6. View không sở hữu một bản sao vùng nhớ

Điểm quan trọng nhất về resource là view chỉ là một object nhỏ mô tả cách truy cập vùng dữ liệu. Nó không tạo allocation độc lập.

### 6.1. Một slice nhỏ có thể giữ allocation lớn

Giả sử ứng dụng cấp phát direct buffer 64 MiB để nhận một batch, sau đó tạo slice 1 KiB cho một record và giữ record đó trong cache. View 1 KiB có thể giữ tham chiếu tới allocation 64 MiB còn sống. Nếu nhiều slice nhỏ được giữ từ nhiều batch, direct memory tăng dù mỗi view có capacity rất nhỏ.

Điều tương tự xảy ra với heap buffer: một slice nhỏ có thể giữ backing byte[] lớn còn reachable.

Khi cần giữ dữ liệu lâu hơn vùng gốc:

- Copy đúng đoạn nhỏ sang buffer/array có kích thước phù hợp.
- Hoặc giữ một owner/lease rõ ràng cho toàn allocation nếu muốn tránh copy.
- Không giữ view vô thời hạn trong cache hoặc object graph lớn mà không tính retained memory.

### 6.2. Direct ByteBuffer và native memory

ByteBuffer.allocateDirect() cấp vùng nhớ ngoài heap. Direct buffer có thể giảm một số lần copy trong I/O native, nhưng cấp phát/thu hồi thường đắt hơn heap buffer và tiêu thụ native memory.

JDK ByteBuffer không có close() hoặc release() portable. Vùng nhớ direct thường được thu hồi theo lifecycle GC/implementation; không dùng System.gc() hay internal cleaner như cơ chế quản lý bình thường.

Một view còn sống có thể giữ allocation gốc còn sống. Do đó, cần đo direct memory và kiểm tra các reference tới slice/duplicate khi điều tra native memory tăng.

### 6.3. Không nhầm capacity view với lượng memory được giữ

Capacity của slice chỉ mô tả vùng có thể truy cập qua view. Nó không cho biết kích thước allocation gốc mà view giữ. Metrics chỉ đếm tổng capacity của view có thể đánh giá thấp retained memory.

Nếu allocator/pool do ứng dụng quản lý, theo dõi cả:

- Số allocation gốc và tổng byte cấp phát.
- Tổng byte đang được lease.
- Tổng byte đang idle trong pool.
- Số view/lease còn sống nếu có thể đo.
- Thời gian giữ allocation và số lần copy.

## 7. Buffer sharing và concurrency

Nhiều view có cursor riêng nhưng nội dung dùng chung. Đây là nguồn race phổ biến khi một thread đọc trong khi thread khác tái sử dụng buffer.

### 7.1. Handoff an toàn

Một pattern đơn giản:

1. Producer hoàn tất ghi dữ liệu.
2. Producer không sửa vùng nhớ nữa.
3. Producer publish view qua concurrent queue hoặc cơ chế handoff có memory visibility.
4. Consumer đọc view.
5. Consumer báo hoàn tất.
6. Owner chỉ tái sử dụng/release vùng nhớ sau bước 5.

Concurrent queue hoặc executor submission tạo happens-before phù hợp cho publication của reference, nhưng không tự ngăn producer sửa nội dung sau khi publish. Ownership protocol vẫn phải bảo đảm vùng byte bất biến trong thời gian consumer đọc.

### 7.2. Không dùng một ByteBuffer mutable chung cho nhiều thread

ByteBuffer không phải cấu trúc thread-safe. Hai thread dùng cùng một object có thể tranh chấp position/limit. Duplicate tạo cursor riêng, nhưng nếu cùng ghi vào vùng byte chồng lấn thì vẫn có data race.

Nếu nhiều consumer chỉ đọc, publish dữ liệu sau khi hoàn tất ghi và giữ nội dung bất biến cho tới khi tất cả consumer hoàn tất. Nếu nhiều writer cần ghi, phân vùng không chồng lấn hoặc đồng bộ rõ ràng.

### 7.3. Buffer pool và ownership

Nếu buffer đến từ pool:

- Borrower nhận một lease.
- Tạo slice/duplicate không nhất thiết tạo lease mới.
- Không trả buffer gốc về pool khi view còn được consumer dùng.
- Khi consumer cuối cùng hoàn tất, owner trả buffer theo contract của pool.
- Không để một consumer release buffer mà consumer khác vẫn đang dùng.

Với pool tự viết, có thể dùng lease object đếm consumer hoặc ownership transfer một chiều. Đừng suy ra số consumer từ số ByteBuffer view đang tồn tại.

## 8. ByteBuffer của JDK không có reference counting

JDK ByteBuffer và Netty ByteBuf có API và lifecycle khác nhau.

| Đặc tính | JDK ByteBuffer | Netty ByteBuf |
|---|---|---|
| Slice/duplicate chia sẻ nội dung | Có | Có |
| Cursor state độc lập | Có | Có |
| Reference count public | Không | Có |
| retain()/release() | Không có | Có |
| Direct memory lifecycle | Chủ yếu theo GC/implementation | Có thể quản lý qua allocator và reference count |
| Dùng sau release | Không có khái niệm release công khai | Không hợp lệ khi refCnt về 0 |

Không gọi release() trên ByteBuffer và không dùng reference count của Netty để suy luận lifecycle của ByteBuffer thuần JDK.

### 8.1. JDK ByteBuffer view lifetime

Với heap buffer, view giữ backing storage có thể còn reachable. Với direct buffer, view có thể giữ attachment tới vùng nhớ gốc để vùng nhớ không bị thu hồi khi view còn sống. Ứng dụng vẫn không có API release portable để kết thúc lifetime sớm.

Biện pháp chính là giới hạn phạm vi reference, tránh giữ view trong cache lâu dài và copy đoạn nhỏ khi cần tách lifetime khỏi allocation lớn.

## 9. Netty ByteBuf và reference counting

Netty ByteBuf có reference count để quản lý buffer pooled/unpooled, đặc biệt khi dùng direct memory. Khi refCnt giảm về 0, buffer được giải phóng hoặc trả về allocator pool theo implementation.

Các thao tác:

- retain(): tăng reference count và trả về cùng buffer.
- release(): giảm reference count; trả true nếu reference count về 0.
- slice()/duplicate(): tạo derived view chia sẻ vùng nhớ và reference count, thông thường không tăng counter.
- retainedSlice()/retainedDuplicate(): tạo derived view và tăng reference count.

### 9.1. Derived view không tự có một reference mới

~~~java
ByteBuf root = allocator.buffer(1024);
ByteBuf view = root.slice(100, 200);

// view và root chia sẻ reference count.
// slice() không tự retain thêm một ownership reference.
~~~

Nếu root có refCnt = 1, view cũng nhìn thấy cùng counter = 1. Gọi root.release() có thể đưa counter về 0 và làm view không còn hợp lệ.

Không release cả root và view như thể mỗi object có một reference độc lập. Chỉ release đúng số reference mà code đã sở hữu/retain.

### 9.2. Retained view cho ownership mới

~~~java
ByteBuf root = allocator.buffer(1024);
ByteBuf child = root.retainedSlice(100, 200);

// refCnt tăng thêm một reference cho child.
root.release();

try {
    consume(child);
} finally {
    child.release();
}
~~~

Ở đây child có một reference được retain riêng. Releasing root không làm vùng nhớ biến mất khi child còn giữ reference. Khi consumer hoàn tất, release child để trả reference.

### 9.3. retainedDuplicate()

~~~java
ByteBuf independentCursor = source.retainedDuplicate();
try {
    parse(independentCursor);
} finally {
    independentCursor.release();
}
~~~

retainedDuplicate() tạo cursor state riêng và tăng reference count. Nội dung vẫn được chia sẻ; thay đổi byte qua một alias vẫn ảnh hưởng alias còn lại.

### 9.4. readSlice và readRetainedSlice

Các API đọc theo readerIndex cũng có cặp derived/retained:

- readSlice(length): view chia sẻ reference count hiện tại, không retain.
- readRetainedSlice(length): view giữ thêm reference.

Chọn theo ownership. Nếu consumer xử lý ngay trong cùng handler trước khi owner release buffer, derived slice có thể phù hợp. Nếu chuyển sang queue hoặc worker sống lâu hơn handler, thường cần retained slice hoặc một cơ chế handoff reference tương đương.

## 10. Chuyển ByteBuf sang worker bất đồng bộ

Một lỗi thường gặp trong Netty là giữ ByteBuf được framework tự release sau khi handler trả về rồi chuyển view sang executor. Worker chạy sau đó sẽ truy cập buffer đã release.

Ví dụ chuyển ownership an toàn:

~~~java
ByteBuf retained = incoming.retainedSlice();
try {
    worker.execute(() -> {
        try {
            process(retained);
        } finally {
            retained.release();
        }
    });
} catch (RejectedExecutionException rejected) {
    retained.release();
    throw rejected;
}
~~~

Trong ví dụ:

- retainedSlice() tăng reference count trước khi handoff.
- Worker sở hữu reference mới và phải release trong finally.
- Nếu executor reject task, caller vẫn sở hữu reference và phải release ngay.
- Reference gốc do inbound handler quản lý theo contract của framework.

Nếu dùng SimpleChannelInboundHandler với auto-release mặc định, message inbound có thể được release khi channelRead0() kết thúc. Retain trước khi đưa buffer sang worker. Nếu handler tự quản lý release, quy định rõ ai release reference gốc và không release hai lần.

### 10.1. Không nuốt lỗi release

Release trong finally cần được thực hiện trên mọi đường:

- Xử lý thành công.
- Parse ném exception.
- Task bị hủy.
- Executor từ chối.
- Pipeline đóng hoặc channel inactive.

Nếu task có thể bị hủy trước khi bắt đầu, task owner phải biết reference nào đang được giữ và giải phóng nó. Chỉ gọi Future.cancel() không tự động release ByteBuf capture trong Runnable chưa chạy.

### 10.2. Một reference, một nghĩa vụ release

Quy tắc dễ nhớ:

- Mỗi retain thành công tạo thêm một nghĩa vụ release.
- Một derived view không retain không tạo thêm nghĩa vụ release.
- Không release cùng một ownership reference hai lần.
- Không dùng buffer sau khi reference cuối cùng đã release.

## 11. Streaming, chunk và backpressure

Streaming giúp giới hạn lượng dữ liệu đang giữ trong heap/direct memory. Tuy nhiên, nếu producer tạo chunk nhanh hơn consumer xử lý, queue ByteBuffer/ByteBuf vẫn có thể tăng vô hạn.

### 11.1. Giới hạn theo byte, không chỉ theo số chunk

Chunk có kích thước khác nhau. Queue 100 chunk có thể giữ 100 KiB hoặc nhiều GiB tùy payload. Hãy theo dõi pending bytes và đặt giới hạn tổng.

Một pipeline nên có:

- Max chunk size.
- Max pending bytes theo connection/task.
- Max pending bytes toàn service.
- Bounded queue.
- Producer pause/resume hoặc demand-based flow control.
- Timeout cho consumer chậm.

### 11.2. Backpressure

Khi consumer không đủ capacity:

1. Ngừng request thêm chunk hoặc tạm dừng đọc upstream.
2. Giữ pending bytes dưới budget.
3. Resume khi consumer release buffer và queue giảm.
4. Reject/cancel task nếu vượt hard limit.

Không giữ buffer trong queue vô hạn chỉ để tránh mất dữ liệu. Nếu cần durable buffering, chuyển dữ liệu xuống disk hoặc message broker theo policy riêng.

### 11.3. Buffer reuse

Buffer có thể được tái sử dụng sau khi consumer cuối cùng hoàn tất. Với JDK ByteBuffer, ứng dụng cần lease/state để biết thời điểm không còn consumer. Với Netty ByteBuf, reference count giúp quản lý lifetime nhưng không thay thế backpressure và giới hạn byte.

## 12. Copy hay share?

Zero-copy không phải lúc nào cũng tiết kiệm tài nguyên tổng thể. Chia sẻ view tránh copy CPU và allocation mới, nhưng có thể giữ backing allocation lớn lâu hơn.

| Tình huống | Lựa chọn thường phù hợp | Lý do |
|---|---|---|
| Parse field đồng bộ trong một frame | slice | Tránh copy và lifetime ngắn |
| Nhiều parser cần cursor riêng, chỉ đọc | duplicate hoặc read-only view | Cursor độc lập, cùng dữ liệu |
| Lưu payload nhỏ lâu hơn batch lớn | copy payload nhỏ | Tách lifetime khỏi allocation lớn |
| Chuyển Netty buffer sang worker | retainedSlice/retainedDuplicate | Giữ reference qua handoff |
| Consumer xử lý ngay trước khi owner release | derived slice | Không cần thêm reference nếu ownership còn hợp lệ |
| Dữ liệu nhạy cảm cần xóa trước khi reuse | Copy hoặc zero vùng sở hữu riêng | Không xóa vùng chung khi alias khác còn đọc |

### 12.1. Tính retained memory

Nếu 100 view mỗi view capacity 1 KiB cùng giữ 100 allocation gốc 8 MiB, retained memory có thể xấp xỉ 800 MiB thay vì 100 KiB. Con số thực tế phụ thuộc view phân tán trên bao nhiêu allocation gốc, nhưng nguyên tắc là phải tính allocation được giữ, không chỉ capacity của view.

### 12.2. Chi phí copy

Copy tốn CPU và băng thông memory, đồng thời tạo allocation mới. Nhưng copy có thể giúp:

- Giải phóng allocation gốc lớn sớm hơn.
- Tách ownership giữa producer và consumer.
- Tạo dữ liệu bất biến cho cache.
- Tránh reference-count handoff phức tạp.
- Xóa vùng chứa secret độc lập mà không ảnh hưởng alias khác.

Đo cả retained memory, allocation rate, GC, direct memory và throughput trước khi quyết định.

## 13. Xử lý byte order và giới hạn vùng

Khi parser tạo view:

- Kiểm tra frame length trước khi slice.
- Không để length âm hoặc vượt remaining.
- Đặt byte order rõ ràng trên view.
- Không đọc field nếu remaining không đủ.
- Dùng absolute access khi cần không đổi cursor.
- Xác định view có thể ghi hay chỉ đọc.

Ví dụ:

~~~java
static ByteBuffer payloadView(
        ByteBuffer input,
        int headerLength,
        int payloadLength) {

    if (headerLength < 0 || payloadLength < 0) {
        throw new IllegalArgumentException("Negative length");
    }
    if (headerLength > input.remaining()
            || payloadLength > input.remaining() - headerLength) {
        throw new IllegalArgumentException("Frame exceeds available bytes");
    }

    ByteBuffer view = input.duplicate();
    view.position(input.position() + headerLength);
    view.limit(view.position() + payloadLength);
    return view.slice().order(input.order());
}
~~~

Hàm dùng duplicate để không thay đổi position/limit của input. Sau khi slice, nó đặt lại byte order từ input vì view mới mặc định BIG_ENDIAN. Caller cần bảo đảm vùng dữ liệu không bị producer tái sử dụng khi payloadView còn được dùng.

## 14. Direct buffer pooling và cleanup

Direct buffer có thể giảm một số copy khi làm việc với I/O native, nhưng pool direct buffer có thể giữ nhiều native memory lâu hơn heap object bình thường.

Theo dõi:

- Tổng direct memory được cấp phát và đang được sử dụng.
- Số allocation gốc.
- Tổng capacity của buffer idle và borrowed.
- Số buffer bị giữ quá lease deadline.
- Tỷ lệ reuse so với allocate mới.
- Allocation failure và container memory pressure.

Không giữ slice nhỏ trong cache nếu nó pin allocation lớn. Nếu pool có giới hạn bytes, reservation phải tính theo allocation gốc chứ không chỉ theo slice capacity.

### 14.1. Không tự giải phóng direct ByteBuffer bằng internal API

ByteBuffer thuần JDK không cung cấp public release(). Tránh reflection vào Cleaner hoặc gọi internal API không portable. Hãy để GC quản lý lifecycle theo JDK contract, giảm reference lifetime và cân nhắc allocator có API release rõ ràng khi cần quản lý native memory chặt chẽ.

### 14.2. Zeroing và dữ liệu nhạy cảm

Nếu buffer chứa credential, token hoặc dữ liệu tenant, không trả buffer về pool khi còn alias có thể đọc. Xóa byte trước khi reuse chỉ an toàn khi owner đã xác nhận không còn consumer.

Với slice, ghi zero vào view chỉ xóa vùng con; ghi zero vào parent có thể ảnh hưởng các view khác. Read-only view không thể tự zero, nhưng alias writable khác vẫn có thể sửa dữ liệu.

## 15. Netty leak detection

Netty cung cấp leak detector cho reference-counted object. Có thể tăng mức kiểm tra trong môi trường phát triển/test để tìm ByteBuf không được release. Leak detector có overhead và có thể dùng sampling, vì vậy không thay thế ownership discipline.

Khi điều tra:

- Tìm đường tạo buffer và mọi retain.
- Theo dõi mọi release tương ứng.
- Kiểm tra task bị reject/cancel trước khi chạy.
- Kiểm tra exception path và channel close.
- Kiểm tra handler auto-release.
- Kiểm tra derived view được chuyển sang queue/worker.

Leak detector có thể chỉ ra nơi object được cấp phát, nhưng người thiết kế vẫn phải xác định owner và nơi release đúng.

## 16. Các lỗi thường gặp

- **Coi slice là copy:** byte vẫn được chia sẻ với vùng gốc.
- **Coi duplicate là snapshot:** byte có thể đổi qua alias khác.
- **Coi cursor độc lập là thread-safe:** nội dung chung vẫn có thể race.
- **Giữ slice nhỏ từ direct buffer lớn:** allocation gốc bị pin lâu.
- **Dùng read-only view như immutable data:** alias writable khác vẫn sửa được byte.
- **Giả định byte order được giữ nguyên:** view ByteBuffer mới có order BIG_ENDIAN.
- **Gọi clear() để xóa secret:** clear chỉ reset cursor, không ghi zero.
- **compact() khi consumer khác đang đọc:** nội dung vùng chia sẻ bị dịch.
- **Release ByteBuf gốc khi derived view còn dùng:** reference count có thể về 0.
- **Gọi release() cho mọi view:** slice/duplicate không retain không tạo ownership reference mới.
- **Quên release retainedSlice():** native memory/pooled buffer bị giữ.
- **Không release khi executor reject:** reference đã retain bị leak.
- **Future cancel nhưng không giải phóng buffer capture:** task chưa chạy vẫn giữ reference.
- **Queue chunk không giới hạn:** backpressure không được thực thi, memory tăng.
- **Đếm slice capacity thay cho allocation gốc:** đánh giá thấp retained memory.
- **Dùng API Cleaner nội bộ cho ByteBuffer:** phụ thuộc implementation và không portable.

## 17. Quy trình thiết kế buffer view và ownership

**1. Xác định vùng gốc.** Biết buffer đến từ heap, direct allocation, mapped region hay allocator/pool.

**2. Chọn view.** Dùng slice cho vùng con, duplicate cho cursor riêng và read-only view cho consumer chỉ đọc.

**3. Kiểm tra bounds.** Xác thực header length, payload length và remaining trước khi tạo view.

**4. Đặt byte order.** Cấu hình rõ trên mỗi view nếu protocol dùng thứ tự byte khác BIG_ENDIAN.

**5. Xác định lifetime.** View chỉ được dùng trong thời gian owner giữ vùng gốc hợp lệ.

**6. Handoff thread.** Publish dữ liệu sau khi ghi xong và không tái sử dụng vùng byte khi consumer còn đọc.

**7. Quản lý reference count nếu dùng Netty.** retain/retainedSlice trước handoff; release đúng một lần trên mọi đường.

**8. Giới hạn streaming.** Dùng bounded queue, chunk limit và pending-byte budget.

**9. Quyết định copy hay share.** Cân nhắc retained memory và ownership complexity cùng chi phí copy.

**10. Quan sát.** Đo direct memory, allocation gốc, retained bytes, reference-count leak và thời gian giữ buffer.

## 18. Checklist vận hành

- [ ] Đã hiểu position, limit và capacity của buffer.
- [ ] Đã phân biệt slice, duplicate và read-only view.
- [ ] Không giả định view tạo bản sao dữ liệu.
- [ ] Cursor state độc lập nhưng nội dung shared được quản lý rõ.
- [ ] Bounds được kiểm tra trước khi slice frame/payload.
- [ ] Byte order được đặt rõ trên view mới.
- [ ] Không giữ view nhỏ làm pin allocation lớn ngoài ý muốn.
- [ ] Buffer được publish sau khi producer hoàn tất ghi.
- [ ] Producer không tái sử dụng vùng nhớ khi consumer còn đọc.
- [ ] Buffer pool có owner/lease và byte budget.
- [ ] Không dùng clear() như thao tác xóa dữ liệu.
- [ ] Không compact vùng nhớ khi alias khác đang đọc.
- [ ] Phân biệt JDK ByteBuffer với Netty ByteBuf.
- [ ] Mỗi retain có release tương ứng.
- [ ] Derived view không retained không bị release như reference riêng.
- [ ] Retained view được release trên success, error, reject và cancel.
- [ ] Task bất đồng bộ có ownership rõ cho buffer capture.
- [ ] Streaming queue có giới hạn theo byte và backpressure.
- [ ] Theo dõi direct memory, retained allocation, allocation rate và leak detector.

Slice và duplicate tạo cách nhìn độc lập trên cursor nhưng chia sẻ vùng byte gốc. Chúng tránh copy và hữu ích cho parsing/streaming, song không tạo lifetime độc lập cho allocation. Với JDK ByteBuffer, quản lý bằng reference scope và GC contract; với Netty ByteBuf, quản lý từng ownership reference bằng retain/release. Khi chuyển view qua thread hoặc giữ payload lâu hơn frame gốc, hãy chọn copy hay retained view có chủ đích, giới hạn pending bytes và chỉ tái sử dụng vùng nhớ sau khi consumer cuối cùng hoàn tất.
