# Selector, SelectionKey và thu hồi channel trong NIO

Java NIO cho phép một thread theo dõi nhiều channel non-blocking thông qua Selector. Thay vì dành một platform thread cho mỗi socket đang chờ dữ liệu, event loop gọi select() để nhận biết channel nào có thể accept, connect, read hoặc write. Mô hình này giảm số thread cần dùng cho nhiều kết nối đồng thời, nhưng mỗi channel vẫn giữ tài nguyên hệ điều hành như socket và file descriptor; selector cũng có resource và state riêng cần được quản lý.

Vòng đời NIO có ba đối tượng cần phân biệt:

- **SelectableChannel** đại diện cho endpoint I/O như SocketChannel, ServerSocketChannel hoặc DatagramChannel.
- **Selector** theo dõi readiness của các channel đã đăng ký.
- **SelectionKey** là registration giữa một channel và một selector, chứa interest operations, ready operations và attachment.

Lỗi thường gặp là coi hủy SelectionKey như đóng socket. cancel() chỉ đánh dấu registration cần bị loại bỏ; channel vẫn mở cho tới khi owner đóng nó. Ngược lại, đóng selector giải phóng tài nguyên của selector và làm key mất hiệu lực, nhưng không tự đóng tất cả channel đã đăng ký. Phải thiết kế ownership và cleanup cho cả ba lớp.

Trong phạm vi **RUNTIME_RESOURCE_MANAGEMENT**, bài học giúp người học quản lý vòng đời selector, key và channel; giải phóng file descriptor đúng lúc; dọn attachment/buffer; xử lý cancellation và shutdown; đồng thời theo dõi số kết nối và tải event loop.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích vai trò của Selector, SelectionKey và SelectableChannel.
- Đăng ký channel non-blocking với interest operations phù hợp.
- Phân biệt interestOps và readyOps.
- Xử lý selected-key set đúng cách để không lặp xử lý key cũ.
- Phân biệt cancel key, close channel và close selector.
- Hiểu thời điểm cancellation được deregister khỏi selector.
- Quản lý attachment, buffer và state gắn với từng connection.
- Xử lý partial read/write, accept và non-blocking connect.
- Phối hợp event loop với thread khác bằng task queue và wakeup().
- Đóng connection, selector và listener theo thứ tự shutdown rõ ràng.
- Theo dõi file descriptor, active key, pending bytes và lỗi quá giới hạn tài nguyên.

## 1. Ba đối tượng và mối quan hệ

### 1.1. SelectableChannel

SelectableChannel là channel có thể đăng ký với Selector. Các loại thường gặp trong server mạng:

- ServerSocketChannel: lắng nghe và accept kết nối TCP.
- SocketChannel: đọc/ghi một kết nối TCP.
- DatagramChannel: gửi/nhận datagram UDP.

Channel phải ở chế độ non-blocking trước khi đăng ký với selector. Gọi configureBlocking(false) trước register(); nếu channel còn blocking, đăng ký có thể ném IllegalBlockingModeException.

FileChannel không phải SelectableChannel và không thể đăng ký trực tiếp với Selector theo cách này. AsynchronousSocketChannel sử dụng mô hình asynchronous channel group riêng, không phải registration của Selector.

### 1.2. Selector

Selector là đối tượng multiplexing. Một event loop có thể dùng một selector để theo dõi nhiều channel. Khi channel sẵn sàng cho một thao tác, selector đưa SelectionKey tương ứng vào selected-key set.

Selector cũng là resource cần đóng. Provider có thể dùng các cấu trúc hệ điều hành như poller, epoll, kqueue hoặc cơ chế tương đương; selector có thể giữ native descriptor, pipe/event handle và bộ nhớ nội bộ.

### 1.3. SelectionKey

SelectionKey đại diện cho registration giữa một channel và một selector. Một channel có thể đăng ký với nhiều selector; mỗi cặp channel-selector có key tương ứng. Nếu cùng channel đăng ký lại với cùng selector khi key còn hợp lệ, register() trả key hiện có và cập nhật interest operations/attachment theo API.

Key chứa:

- channel(): channel được đăng ký.
- selector(): selector quản lý registration.
- interestOps(): các thao tác ứng dụng muốn theo dõi.
- readyOps(): các thao tác hiện được báo là sẵn sàng.
- attachment(): object state do ứng dụng gắn vào key.
- isValid(): registration còn hợp lệ hay không.

Key không sở hữu socket thay cho ứng dụng. Nó là handle cho registration và readiness.

Sơ đồ quan hệ:

~~~mermaid
flowchart TD
    A["Event loop"] --> B["Selector"]
    B --> C["SelectionKey A"]
    B --> D["SelectionKey B"]
    C --> E["SocketChannel A"]
    D --> F["SocketChannel B"]
    C --> G["Attachment / connection state"]
    D --> H["Attachment / connection state"]
    E --> I["Socket và file descriptor"]
    F --> J["Socket và file descriptor"]
~~~

Selector quản lý key; key tham chiếu channel và attachment. Owner của connection vẫn phải đóng channel và giải phóng state do ứng dụng tạo.

## 2. Đăng ký channel và chọn interest operations

### 2.1. Mở selector và server channel

~~~java
try (Selector selector = Selector.open();
     ServerSocketChannel server = ServerSocketChannel.open()) {

    server.configureBlocking(false);
    server.bind(new InetSocketAddress("0.0.0.0", 8080));
    server.register(selector, SelectionKey.OP_ACCEPT);

    runEventLoop(selector);
}
~~~

Selector và ServerSocketChannel đều là resource có thể đóng bằng try-with-resources. Khi thoát scope, server channel và selector được đóng theo thứ tự ngược với thứ tự khai báo. Các client SocketChannel được accept trong event loop là resource riêng và vẫn phải được đóng rõ ràng.

### 2.2. Interest operations

| Operation | Ý nghĩa | Channel thường dùng |
|---|---|---|
| OP_ACCEPT | Có kết nối mới có thể accept | ServerSocketChannel |
| OP_CONNECT | Kết nối non-blocking có thể hoàn tất | SocketChannel |
| OP_READ | Có thể đọc mà không block | SocketChannel, DatagramChannel |
| OP_WRITE | Có thể ghi mà không block | SocketChannel, DatagramChannel |

Chỉ đăng ký operation hợp lệ với loại channel. Gọi register() với operation không được hỗ trợ có thể ném IllegalArgumentException.

### 2.3. Interest operations khác ready operations

interestOps là mong muốn theo dõi của ứng dụng. readyOps là readiness được selector quan sát ở lần chọn gần nhất.

Ví dụ, một SocketChannel có thể quan tâm OP_READ và OP_WRITE, nhưng readyOps ở một thời điểm chỉ báo OP_READ. Readiness không bảo đảm một lần read() sẽ trả đủ dữ liệu; read() vẫn có thể trả 0 trong non-blocking mode.

Kiểm tra bằng các phương thức key.isReadable(), key.isWritable(), key.isAcceptable() hoặc key.isConnectable(). Có thể dùng readyOps() với bitmask khi cần xử lý tổng hợp.

### 2.4. Không bật OP_WRITE thường trực

Socket thường sẵn sàng ghi trong phần lớn thời gian. Nếu luôn đăng ký OP_WRITE, selector có thể liên tục đánh thức event loop dù không có dữ liệu cần gửi, gây busy loop và tiêu thụ CPU.

Chỉ bật OP_WRITE khi output queue còn dữ liệu chưa ghi hết. Khi buffer đã được ghi hết, bỏ OP_WRITE khỏi interestOps và chỉ giữ các operation thực sự cần theo dõi, thường là OP_READ.

Ví dụ:

~~~java
key.interestOps(key.interestOps() | SelectionKey.OP_WRITE);
~~~

Khi không còn dữ liệu chờ:

~~~java
key.interestOps(key.interestOps() & ~SelectionKey.OP_WRITE);
~~~

Trước khi sửa interestOps, kiểm tra key còn valid. Nếu channel đã đóng hoặc key đã cancel, thao tác có thể ném CancelledKeyException.

## 3. Vòng lặp select và selected-key set

### 3.1. Quy trình cơ bản

Một event loop thường thực hiện:

1. Gọi selector.select() hoặc select(timeout).
2. Lấy selectedKeys().
3. Duyệt từng key đã sẵn sàng.
4. Xóa key khỏi selected-key set bằng iterator.remove().
5. Kiểm tra key còn valid và xử lý operation tương ứng.
6. Đóng hoặc deregister connection nếu có lỗi/EOF.

Ví dụ:

~~~java
while (running) {
    selector.select();

    Iterator<SelectionKey> iterator =
            selector.selectedKeys().iterator();

    while (iterator.hasNext()) {
        SelectionKey key = iterator.next();
        iterator.remove();

        if (!key.isValid()) {
            continue;
        }

        if (key.isAcceptable()) {
            acceptConnections(key);
        } else if (key.isConnectable()) {
            finishConnection(key);
        } else {
            if (key.isReadable()) {
                readFromChannel(key);
            }
            if (key.isValid() && key.isWritable()) {
                writeToChannel(key);
            }
        }
    }
}
~~~

selected-key set giữ các key đã được chọn cho tới khi ứng dụng xóa chúng. Nếu quên iterator.remove(), key cũ có thể tiếp tục xuất hiện ở các vòng lặp sau và bị xử lý lặp. Chỉ gọi clear() sau khi đã xử lý toàn bộ cũng có thể dùng được, nhưng iterator.remove() làm rõ key nào đã được tiêu thụ.

### 3.2. Ready không có nghĩa thao tác chắc chắn tạo tiến triển

Readiness là tín hiệu tại thời điểm selector kiểm tra. Trạng thái có thể thay đổi trước khi ứng dụng gọi read/write:

- read() trả -1 khi peer đã đóng output hoặc stream đã tới EOF.
- read() trả 0 khi hiện chưa có byte để đọc.
- write() có thể ghi một phần buffer hoặc trả 0.
- accept() ở non-blocking mode có thể trả null nếu không còn kết nối chờ.

Code phải xử lý các kết quả này thay vì giả định mỗi readiness tương ứng một message hoàn chỉnh.

### 3.3. CancelledKeyException

Một key có thể bị cancel hoặc channel bị đóng trong lúc event loop đang xử lý. Các thao tác đọc interestOps/readyOps hoặc gọi phương thức kiểm tra readiness trên key không còn valid có thể ném CancelledKeyException.

Giữ cleanup theo từng connection và bắt lỗi tại ranh giới xử lý key. Không để một key lỗi làm event loop dừng toàn bộ các connection khác.

## 4. cancel(), channel.close() và selector.close()

Đây là ba thao tác có semantics khác nhau.

| Thao tác | Tác động lên key | Tác động lên channel/socket | Khi phù hợp |
|---|---|---|---|
| key.cancel() | Đánh dấu key invalid và yêu cầu deregister | Không tự đóng channel | Ngừng theo dõi channel bằng selector đó |
| channel.close() | Hủy mọi key liên quan tới channel | Đóng channel và giải phóng resource của nó | Kết thúc vòng đời connection/channel |
| selector.close() | Làm các key của selector mất hiệu lực, giải phóng selector | Không tự đóng registered channels | Kết thúc event loop/selector |

### 4.1. key.cancel() không đóng socket

cancel() đưa key vào cancelled-key set của selector. Việc loại key khỏi selector và deregister channel được xử lý trong selection operation tiếp theo. Trong khoảng chờ đó, key đã invalid nhưng có thể vẫn còn trong tập key nội bộ.

Channel vẫn mở. File descriptor của socket vẫn được giữ cho tới khi channel được đóng hoặc resource được giải phóng theo lifecycle khác. Vì vậy, nếu mục tiêu là kết thúc connection, chỉ gọi key.cancel() là chưa đủ.

### 4.2. channel.close() hủy registration liên quan

Đóng SelectableChannel làm channel không còn sử dụng được và các key gắn với channel bị cancel. Channel có thể được đăng ký với nhiều selector; việc đóng channel ảnh hưởng tới tất cả registration của nó.

Đây thường là hành động owner cần thực hiện khi connection kết thúc, peer đóng hoặc protocol error.

### 4.3. selector.close() không đóng registered channels

Đóng selector làm key thuộc selector mất hiệu lực và giải phóng resource nội bộ của selector. Các channel đã đăng ký vẫn là resource riêng; phải đóng chúng nếu ứng dụng không còn cần.

Nếu chỉ đóng selector nhưng quên đóng client SocketChannel, socket/file descriptor có thể tiếp tục mở dù event loop không còn theo dõi chúng.

### 4.4. Dọn cancellation bằng selection operation

Sau key.cancel(), selector xử lý cancelled-key set trong selection operation tiếp theo. Nếu event loop cần buộc xử lý cancellation trước khi tiếp tục một bước quản lý khác, có thể gọi selectNow() từ thread sở hữu selector. Không dùng nó như cách đóng channel; channel vẫn cần close riêng.

Nếu selector đang block trong select(), thread khác có thể gọi wakeup() để đánh thức event loop. Nên gửi yêu cầu cleanup vào task queue rồi wakeup, để event loop thực hiện cancel/close theo một luồng điều phối thống nhất.

## 5. Attachment và vòng đời state của connection

Attachment cho phép gắn state ứng dụng vào SelectionKey. Thường attachment chứa:

- ByteBuffer đọc và ghi.
- Output queue hoặc danh sách message đang chờ.
- Protocol decoder/encoder state.
- Authentication/session context.
- Timeout, metrics hoặc request correlation metadata.

### 5.1. Attachment có thể giữ heap lâu dài

Một key có thể giữ attachment; attachment lại giữ buffer lớn, session, callback hoặc object graph. Nếu key bị cancel nhưng code vẫn giữ reference tới key, attachment có thể tiếp tục được giữ trong heap.

Khi kết thúc connection:

1. Hủy key.
2. Gỡ attachment bằng attach(null).
3. Trả direct buffer về pool nếu ứng dụng dùng pool.
4. Xóa connection khỏi registry/map của service.
5. Đóng channel.
6. Ghi nhận lỗi close nếu có.

Thứ tự cụ thể có thể thay đổi theo abstraction, nhưng phải bảo đảm không trả buffer về pool trong khi worker khác còn dùng nó.

### 5.2. Ví dụ cleanup một connection

~~~java
static void closeClient(
        SelectionKey key,
        Set<SocketChannel> activeClients) {

    key.cancel();

    Object attachment = key.attach(null);
    SocketChannel channel = (SocketChannel) key.channel();
    activeClients.remove(channel);

    try {
        channel.close();
    } catch (IOException closeFailure) {
        logCloseFailure(channel, closeFailure);
    } finally {
        if (attachment instanceof ConnectionState) {
            ((ConnectionState) attachment).releaseBuffers();
        }
    }
}
~~~

ConnectionState.releaseBuffers() phải idempotent hoặc được bảo vệ để chỉ trả buffer một lần. Nếu buffer là heap buffer chỉ được GC quản lý, gỡ attachment giúp object có thể được thu hồi khi không còn reference. Nếu là direct buffer hoặc pooled buffer, cần tuân theo API/pool owner để release đúng cách.

### 5.3. Tránh attachment giữ reference tới service lớn

Không gắn toàn bộ application context hoặc object graph lớn vào mỗi key nếu chỉ cần một connection state nhỏ. Dùng attachment gọn, chứa reference tới dependency cần thiết và giải phóng nó khi connection đóng.

## 6. Accept và quản lý SocketChannel

ServerSocketChannel ở non-blocking mode trả về null khi chưa có connection chờ. Khi có readiness OP_ACCEPT, event loop thường accept liên tiếp cho tới khi không còn connection pending.

~~~java
static void acceptConnections(
        SelectionKey serverKey,
        Selector selector,
        Set<SocketChannel> activeClients) throws IOException {

    ServerSocketChannel server =
            (ServerSocketChannel) serverKey.channel();

    SocketChannel client;
    while ((client = server.accept()) != null) {
        boolean registered = false;
        try {
            client.configureBlocking(false);
            ConnectionState state = new ConnectionState();
            client.register(selector, SelectionKey.OP_READ, state);
            activeClients.add(client);
            registered = true;
        } finally {
            if (!registered) {
                client.close();
            }
        }
    }
}
~~~

Nếu configureBlocking() hoặc register() thất bại, channel vừa accept phải được đóng. Nếu không, connection có thể không nằm trong registry của ứng dụng nhưng socket/file descriptor vẫn mở.

### 6.1. Giới hạn connection

Selector giảm nhu cầu tạo một thread cho mỗi connection, nhưng không làm số socket vô hạn. Mỗi connection vẫn có thể tiêu thụ:

- File descriptor và kernel socket buffer.
- SelectionKey và attachment trên heap.
- Direct buffer hoặc application buffer.
- Session/protocol state.
- Output queue và pending bytes.

Đặt max active connections, giới hạn tổng pending output bytes và từ chối/đóng connection mới khi vượt budget. Theo dõi cả process FD limit và giới hạn connection ở tầng load balancer.

## 7. Đọc dữ liệu và xử lý EOF

SocketChannel.read(ByteBuffer) đọc dữ liệu vào buffer và trả số byte đã đọc:

- Số dương: có dữ liệu.
- 0: hiện chưa có byte hoặc buffer không còn vùng ghi.
- -1: peer đã đóng chiều gửi hoặc stream đã tới EOF.

Ví dụ:

~~~java
static void readFromChannel(
        SelectionKey key,
        Set<SocketChannel> activeClients) throws IOException {
    SocketChannel channel = (SocketChannel) key.channel();
    ConnectionState state = (ConnectionState) key.attachment();

    int bytesRead = channel.read(state.readBuffer);
    if (bytesRead == -1) {
        closeClient(key, activeClients);
        return;
    }
    if (bytesRead == 0) {
        return;
    }

    state.readBuffer.flip();
    state.decodeAvailableBytes();
    state.readBuffer.compact();
}
~~~

Ví dụ minh họa quy trình flip/decode/compact. ConnectionState cần xử lý buffer đầy, message chưa hoàn chỉnh và giới hạn kích thước frame. Không giả định một lần read tương ứng một message; TCP là byte stream và có thể chia hoặc gộp dữ liệu tùy ý.

Nếu peer gửi EOF nhưng ứng dụng vẫn cần gửi response cuối, có thể cần half-close semantics và state machine riêng. Khi protocol kết thúc hoàn toàn, đóng channel và dọn key/attachment.

## 8. Ghi dữ liệu và partial write

SocketChannel.write(ByteBuffer) có thể ghi ít byte hơn số byte còn lại trong buffer. Phần chưa ghi phải được giữ lại cho lần OP_WRITE tiếp theo.

~~~java
static void writeToChannel(SelectionKey key) throws IOException {
    SocketChannel channel = (SocketChannel) key.channel();
    ConnectionState state = (ConnectionState) key.attachment();

    while (!state.pendingWrites().isEmpty()) {
        ByteBuffer buffer = state.pendingWrites().peek();
        channel.write(buffer);

        if (buffer.hasRemaining()) {
            break;
        }
        state.pendingWrites().remove();
    }

    if (state.pendingWrites().isEmpty()) {
        key.interestOps(key.interestOps() & ~SelectionKey.OP_WRITE);
    }
}
~~~

Khi producer thêm output vào queue, bật OP_WRITE và đánh thức selector nếu producer không phải event-loop thread. Nếu queue rỗng, tắt OP_WRITE để tránh selector liên tục báo writable.

### 8.1. Giới hạn output queue

Một peer đọc chậm có thể khiến pending output tăng liên tục. Nếu không giới hạn:

- Heap hoặc direct memory giữ các ByteBuffer tăng.
- Connection giữ nhiều message chưa gửi.
- GC và memory pressure tăng.
- Một client chậm có thể chiếm budget của các client khác.

Đặt max pending bytes theo connection và global. Khi vượt ngưỡng, áp dụng backpressure, từ chối message mới hoặc đóng connection theo policy.

## 9. Non-blocking connect

SocketChannel.connect() trong non-blocking mode có thể hoàn tất ngay hoặc trả false trong khi kết nối đang tiến hành. Khi đó đăng ký OP_CONNECT và xử lý khi selector báo connectable:

~~~java
SocketChannel channel = SocketChannel.open();
channel.configureBlocking(false);

boolean connected = channel.connect(remoteAddress);
int ops = connected
        ? SelectionKey.OP_READ
        : SelectionKey.OP_CONNECT;

SelectionKey key = channel.register(selector, ops, connectionState);

if (connected) {
    onConnected(key);
}
~~~

Khi OP_CONNECT sẵn sàng, gọi finishConnect() để xác nhận:

~~~java
if (key.isConnectable()) {
    SocketChannel channel = (SocketChannel) key.channel();
    if (channel.finishConnect()) {
        key.interestOps(SelectionKey.OP_READ);
        onConnected(key);
    }
}
~~~

Nếu connect thất bại, cleanup key, attachment và channel. Không để channel đang connect bị bỏ quên khi timeout hoặc request bị cancel.

## 10. Điều phối thread khác với selector.wakeup()

Selector thường được sở hữu bởi một event-loop thread. Các thread khác có thể cần:

- Yêu cầu đóng connection.
- Thêm output vào connection.
- Thay đổi interestOps.
- Đăng ký channel mới.
- Yêu cầu shutdown.

Không nên để nhiều thread tùy tiện sửa state của connection và selected-key set. Một pattern dễ kiểm soát là đưa lệnh vào concurrent task queue rồi gọi selector.wakeup().

~~~java
private final Queue<Runnable> pendingTasks =
        new ConcurrentLinkedQueue<>();

void executeOnEventLoop(Runnable task) {
    pendingTasks.add(task);
    selector.wakeup();
}

void drainPendingTasks() {
    Runnable task;
    while ((task = pendingTasks.poll()) != null) {
        task.run();
    }
}
~~~

Event loop gọi drainPendingTasks() sau khi select() trả về và trước/sau khi xử lý selected keys theo thiết kế. wakeup() làm select đang block trở về; nhiều lần wakeup có thể được gộp thành một lần đánh thức.

Nếu một thread khác cập nhật interestOps trực tiếp, cần đồng bộ state và xử lý CancelledKeyException. Task queue giúp gom thay đổi về một thread owner và làm thứ tự cleanup rõ hơn.

## 11. Hủy key và deregister đúng thời điểm

### 11.1. Cancellation là yêu cầu deregister

Gọi key.cancel():

- Làm key invalid ngay theo semantics của API.
- Đưa key vào cancelled-key set của selector.
- Registration được loại khỏi selector trong selection operation tiếp theo.
- Không tự đóng channel.

Vì việc deregister được xử lý trong selection operation, key có thể vẫn còn trong key set nội bộ cho tới lần select tiếp theo. Không giữ reference lâu hơn cần thiết tới key và attachment.

### 11.2. selectNow() và cancellation cleanup

Nếu event loop cần xử lý cancelled-key set mà không chờ I/O mới, selectNow() thực hiện một selection operation không chờ. Nó có thể giúp selector xử lý các key đã cancel. Nó không thay thế channel.close() và không phải lệnh xóa socket.

### 11.3. Không sửa selected-key set từ thread khác

selectedKeys() trả về tập có thể sửa đổi nhưng ứng dụng nên chỉ duyệt và xóa phần tử trên event-loop thread. Nếu thread khác muốn hủy connection, gửi command vào task queue và wakeup selector. Điều này tránh race giữa iterator và cleanup.

## 12. Shutdown event loop và đóng resource

Shutdown cần kết thúc nhận kết nối mới, xử lý hoặc hủy công việc còn lại, đóng client channels và cuối cùng đóng selector.

Một trình tự thường dùng:

1. Đánh dấu service không nhận kết nối mới.
2. Đánh thức selector để event loop biết cần shutdown.
3. Đóng ServerSocketChannel để ngừng accept.
4. Theo policy, flush output còn lại trong deadline hoặc đóng client ngay.
5. Cancel key và đóng từng SocketChannel.
6. Gỡ attachment, trả buffer và xóa connection registry.
7. Đóng selector.
8. Chờ event-loop thread kết thúc trong timeout.

### 12.1. Selector phải có owner đóng

Trong graceful shutdown, event-loop thread thường là owner gọi selector.close() sau khi cleanup channel. Nếu một thread khác đóng selector đột ngột, select đang block sẽ được đánh thức và các key mất hiệu lực, nhưng channel vẫn phải được đóng riêng.

### 12.2. Ví dụ đóng tất cả client

~~~java
static void closeAllClients(
        Set<SocketChannel> clients,
        Selector selector) {

    for (SocketChannel client : clients) {
        SelectionKey key = client.keyFor(selector);
        ConnectionState state = null;
        if (key != null) {
            key.cancel();
            Object attachment = key.attach(null);
            if (attachment instanceof ConnectionState) {
                state = (ConnectionState) attachment;
            }
        }

        try {
            client.close();
        } catch (IOException closeFailure) {
            logCloseFailure(client, closeFailure);
        } finally {
            if (state != null) {
                state.releaseBuffers();
            }
        }
    }
    clients.clear();
}
~~~

Nếu channel được đăng ký với nhiều selector, keyFor(selector) chỉ lấy key của selector được truyền vào. Đóng channel sẽ hủy registration ở mọi selector. Mỗi selector khác vẫn cần được event loop tương ứng quản lý lifecycle của nó.

### 12.3. Shutdown có deadline

Không chờ vô hạn cho client chậm hoặc output queue không bao giờ rỗng. Đặt thời gian drain tối đa; sau deadline, đóng channel còn lại và release buffer. Nếu có task xử lý ngoài event loop, chờ chúng kết thúc theo timeout và không trả pooled buffer khi worker còn sử dụng.

## 13. File descriptor và giới hạn kết nối

NIO multiplexing giảm số thread nhưng không loại bỏ file descriptor của từng socket. Ngoài socket, process còn mở file, log, pipe, selector backend và các resource khác.

### 13.1. Dấu hiệu gần chạm giới hạn

- Mở connection mới thất bại với lỗi hệ điều hành như Too many open files.
- Số active channels tăng nhưng số connection hoàn tất/đóng không cân bằng.
- Key cancelled tích lũy hoặc cleanup bị trì hoãn.
- Selector event loop chậm xử lý selected keys.
- Attachment và pending output bytes tăng theo thời gian.
- Số close failure hoặc orphan connection tăng.

### 13.2. Metric nên theo dõi

| Metric | Ý nghĩa |
|---|---|
| Active channels | Số channel đang mở |
| Registered keys | Số registration còn được selector quản lý |
| Cancelled keys pending cleanup | Số key đã cancel nhưng chưa được xử lý |
| Open file descriptors | Mức sử dụng FD của process |
| Accept/connect failures | Lỗi tạo connection |
| Read/write bytes | Lưu lượng dữ liệu |
| Pending outbound bytes | Dữ liệu đang chờ ghi |
| OP_WRITE enabled duration | Thời gian connection cần chờ ghi |
| Event-loop lag | Độ trễ xử lý event/task |
| Selector wakeup count | Số lần đánh thức event loop |
| Close/cleanup failures | Lỗi giải phóng resource |

Trên Linux, có thể quan sát file descriptor qua /proc/PID/fd hoặc công cụ như lsof. Các đường dẫn và công cụ này phụ thuộc hệ điều hành; dùng nguồn metric tương ứng với môi trường triển khai.

Sau khi SocketChannel đóng, file descriptor của process được giải phóng, nhưng TCP state ở kernel như TIME_WAIT có thể còn tồn tại một thời gian. Đừng nhầm các socket ở trạng thái TCP này với channel/file descriptor vẫn đang mở trong JVM; cần đối chiếu process FD và socket state ở hệ điều hành.

### 13.3. Không chỉ đếm SelectionKey

Key count không nhất thiết bằng active connection count:

- Một channel có thể có key với nhiều selector.
- Key đã cancel có thể chưa được deregister cho tới selection operation tiếp theo.
- Một selector có thể theo dõi server channel, datagram channel và socket channel.
- Attachment và buffer có lifecycle riêng.

Đối chiếu registered keys, active channels, OS file descriptors và connection registry để tìm sai lệch.

## 14. Backpressure và bảo vệ event loop

Event loop cần xử lý nhanh, tránh thực hiện công việc blocking hoặc CPU-heavy ngay trong handler. Nếu một key xử lý một request trong vài giây, các connection khác cùng selector phải chờ.

Các nguyên tắc:

- Chỉ làm decode/dispatch ngắn trong event loop.
- Chuyển CPU-heavy hoặc blocking work sang executor có giới hạn.
- Giới hạn task queue giữa event loop và worker.
- Giới hạn pending bytes cho mỗi connection và toàn service.
- Không submit vô hạn task khi worker pool bão hòa.
- Khi worker hoàn tất, gửi response về event loop qua task queue và wakeup.
- Hủy hoặc đóng connection nếu peer không đọc/không gửi trong deadline.

Khi chuyển work sang executor, attachment và buffer có thể được dùng đồng thời bởi event loop và worker. Xác định ownership/hand-off rõ: không compact hoặc tái sử dụng buffer trong lúc worker vẫn đọc nó.

## 15. Các lỗi thường gặp

- **Chỉ gọi key.cancel() rồi nghĩ socket đã đóng:** channel/file descriptor vẫn có thể mở.
- **Chỉ gọi selector.close():** registered channels vẫn cần đóng riêng.
- **Đóng channel nhưng giữ attachment:** buffer/session state vẫn có thể bị giữ qua key reference khác.
- **Quên iterator.remove():** selected key bị xử lý lặp.
- **Luôn bật OP_WRITE:** event loop có thể busy loop.
- **Giả định một read là một message:** TCP không bảo toàn ranh giới message.
- **Giả định write ghi hết buffer:** partial write cần giữ phần còn lại.
- **Không đóng accepted channel khi register thất bại:** rò rỉ socket/FD.
- **Để một exception thoát khỏi handler:** có thể làm dừng event loop.
- **Sửa selected-key set từ thread khác:** race với iterator của event loop.
- **Cancel key nhưng không wakeup selector:** cleanup có thể chờ tới selection operation tiếp theo.
- **Dùng một selector cho mọi thứ không giới hạn:** key/attachment và event loop có thể thành bottleneck.
- **Cho worker giữ buffer nhưng event loop tái sử dụng:** dữ liệu bị race hoặc hỏng.
- **Không giới hạn output queue:** peer chậm làm heap/direct memory tăng.
- **Đóng selector trước khi dọn channel:** mất khả năng dispatch event nhưng socket có thể còn mở.

## 16. Quy trình xử lý connection lifecycle

**1. Mở resource.** Tạo Selector và channel; xác định owner cho selector, listener và từng client channel.

**2. Chuyển non-blocking.** Gọi configureBlocking(false) trước register().

**3. Đăng ký đúng operation.** Dùng OP_ACCEPT cho listener, OP_CONNECT khi connect đang tiến hành, OP_READ cho dữ liệu vào và OP_WRITE chỉ khi có output chờ.

**4. Gắn state tối thiểu.** Attachment chứa buffer/protocol state cần thiết và có phương thức cleanup rõ.

**5. Xử lý selected keys.** Xóa key khỏi selected-key set bằng iterator.remove(), kiểm tra validity và xử lý partial I/O.

**6. Xử lý lỗi/EOF.** Gửi yêu cầu cleanup về event loop; cancel key, gỡ attachment, trả buffer, xóa registry và đóng channel.

**7. Xử lý cancellation.** Nhớ rằng cancel chỉ yêu cầu deregister; selection operation tiếp theo xử lý cancelled-key set.

**8. Điều phối thread.** Dùng task queue và selector.wakeup() để thay đổi state từ thread khác.

**9. Shutdown.** Ngừng accept, drain hoặc hủy connection theo deadline, đóng tất cả channel rồi đóng selector.

**10. Đối chiếu metrics.** So sánh active channel, registered key, OS FD, attachment và pending bytes để phát hiện leak.

## 17. Checklist vận hành

- [ ] Selector được mở và đóng bởi owner rõ ràng.
- [ ] Mọi SelectableChannel được configure non-blocking trước khi register.
- [ ] Interest operations phù hợp với loại channel.
- [ ] OP_WRITE chỉ bật khi có dữ liệu chờ.
- [ ] selected-key set được duyệt và iterator.remove() cho từng key.
- [ ] Handler kiểm tra EOF, zero-byte read và partial write.
- [ ] Accepted/connect channel được đóng nếu registration thất bại.
- [ ] key.cancel() không bị nhầm với channel.close().
- [ ] selector.close() không bị nhầm với đóng registered channels.
- [ ] Attachment và pooled/direct buffer được release khi connection kết thúc.
- [ ] Thay đổi từ thread khác đi qua task queue/wakeup hoặc cơ chế đồng bộ rõ ràng.
- [ ] Connection, pending output và worker queue đều có giới hạn.
- [ ] Shutdown có deadline và đóng mọi channel còn lại.
- [ ] Theo dõi active channels, registered keys, OS FD và cleanup failures.
- [ ] Đã kiểm thử peer disconnect, timeout, cancellation, partial write và shutdown.

Selector quản lý readiness, SelectionKey quản lý registration, còn channel giữ tài nguyên I/O thực tế. cancel() chỉ hủy registration; channel.close() giải phóng socket/file descriptor; selector.close() giải phóng tài nguyên multiplexing nhưng không đóng các channel đã đăng ký. Quản lý owner riêng cho từng resource, dọn attachment/buffer và kiểm tra shutdown theo deadline giúp tránh FD leak, heap retention và event-loop starvation.
