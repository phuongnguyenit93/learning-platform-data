# ChannelId, thuộc tính và trạng thái phiên kết nối

Trong module **`RUNTIME_NETWORK_ENGINE_NETTY`**, chúng ta xây dựng client/server mạng bất đồng bộ bằng Netty: tìm hiểu `EventLoop`, `Channel`, pipeline handler, codec và transport TCP/UDP; thực hành `ByteBuf`, reference counting, backpressure, TLS, `EmbeddedChannel` và cách tránh chặn event loop. Ở chương **Channel và vòng đời**, một câu hỏi cần trả lời khi hệ thống có hàng nghìn kết nối là: **làm sao nhận diện đúng Channel, giữ trạng thái riêng của từng kết nối và dọn trạng thái khi Channel đóng?**

Netty cung cấp `Channel.id()` để nhận diện đối tượng Channel và `Channel.attr(AttributeKey<T>)` để gắn metadata có kiểu vào Channel. Tuy nhiên, **ChannelId không phải danh tính người dùng, Attribute không phải phiên đăng nhập bền vững, và một TCP connection không tự đồng nghĩa với một session nghiệp vụ**. Bài này đặt ba khái niệm đúng vào vòng đời của chúng, tránh trộn state giữa client hoặc để dữ liệu cũ sống sót sau reconnect.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích `ChannelId` đại diện cho điều gì và phân biệt `asShortText()` với `asLongText()`.
2. Dùng `AttributeKey<T>` và `Attribute<T>` để đọc/ghi metadata riêng theo Channel.
3. Xác định phạm vi của trạng thái trên listening Channel, accepted TCP child Channel, TCP client Channel và UDP endpoint.
4. Thiết kế state machine của **kết nối** và của **phiên nghiệp vụ**, đặc biệt trước/sau xác thực.
5. Hiểu lý do chỉ một EventLoop sở hữu phần lớn mutable state của Channel và khi nào vẫn có race.
6. Dọn attribute, timer, queue, `ByteBuf` và registry khi `channelInactive`/`closeFuture` xảy ra.
7. Xây dựng ví dụ TCP client/server dùng `ChannelId`, attribute và đếm message riêng theo kết nối.
8. Kiểm thử trạng thái riêng theo Channel bằng `EmbeddedChannel`; phân biệt test trong bộ nhớ với TCP/TLS thật.

## 2. Ba khái niệm cần tách rời: Channel, kết nối, session

| Khái niệm | Câu hỏi nó trả lời | Vòng đời điển hình |
|---|---|---|
| **`Channel`** | Đầu mối I/O nào trong Netty đang được dùng? | Từ khởi tạo/registration cho tới đóng và không còn tham chiếu |
| **`ChannelId`** | Đây là đối tượng Channel nào để tương quan log và quản lý kết nối? | Gắn với một Channel, **không bền vững qua việc tạo Channel mới** |
| **Trạng thái kết nối** | Channel này đang ở pha nào, đã nhận bao nhiêu message, đang chờ gì? | Theo một Channel hoặc một lần kết nối |
| **Phiên nghiệp vụ (application session)** | Người dùng/thiết bị nào đã được xác thực, quyền gì, phiên còn hạn không? | Có thể bằng, ngắn hơn hoặc dài hơn một TCP connection tùy giao thức |
| **TCP connection** | Cặp endpoint nào đang trao đổi luồng byte có thứ tự? | Từ khi kết nối thành công cho đến khi ngừng/đóng theo ngữ nghĩa TCP |

Ví dụ ứng dụng chat:

- Một trình duyệt mở TCP/TLS connection A; Netty tạo `NioSocketChannel` và một `ChannelId`.
- Sau khi handshake TLS và bước **xác thực thật sự** thành công, ứng dụng gắn một `principal` cùng quyền truy cập đã xác minh vào context của kết nối A.
- Mạng bị ngắt, Channel A đóng. Trình duyệt reconnect bằng Channel B có `ChannelId` **khác**.
- Nếu hệ thống hỗ trợ khôi phục session, ứng dụng phải kiểm tra lại token/cookie/session ticket theo giao thức; không thể lấy `ChannelId` cũ làm bằng chứng đăng nhập.

**Quy tắc:** định danh kết nối dành cho quan sát/vòng đời; định danh phiên do **tầng ứng dụng và cơ chế xác thực** định nghĩa.

## 3. ChannelId là gì?

`io.netty.channel.ChannelId` là giao diện đại diện cho **mã nhận diện một Channel**. Trong các Channel thông dụng, `channel.id()` trả về một đối tượng có thể dùng để so sánh, tra cứu và ghi log. Các API thường gặp:

```java
Channel channel = ctx.channel();

ChannelId id = channel.id();
String shortId = id.asShortText();
String longId = id.asLongText();

System.out.println("channel.shortId=" + shortId);
System.out.println("channel.longId=" + longId);
System.out.println("channel.type=" +
    channel.getClass().getSimpleName());
```

Đoạn trên nằm trong một handler có `ChannelHandlerContext ctx`, cần import `io.netty.channel.Channel` và `io.netty.channel.ChannelId` nếu dùng ở class Java độc lập.

### `asShortText()` và `asLongText()`

| API | Mục đích | Giới hạn |
|---|---|---|
| `channel.id()` | Định danh của đối tượng Channel đang xét | Không phải user ID, không đại diện cho session logic sau reconnect |
| `id.asShortText()` | Chuỗi rút gọn tiện đọc trong log | Có thể không đủ độ phân biệt khi tổng hợp log quy mô lớn |
| `id.asLongText()` | Chuỗi đầy đủ do hiện thực ID cung cấp | Không nên xây parser lệ thuộc định dạng chuỗi |
| `id.equals(otherId)` | So sánh hai ID theo hợp đồng `ChannelId` | Không suy ra hai kết nối cùng user hoặc cùng nghiệp vụ |

`DefaultChannelId` của Netty thường tạo ID dựa trên nhiều thành phần liên quan môi trường/quá trình và giá trị phân biệt bổ sung. **Không dựa vào cấu trúc byte hay định dạng của nó như một hợp đồng ứng dụng**: implementation có thể thay đổi, các transport/channel đặc biệt có thể dùng cơ chế ID khác. Chuỗi rút gọn không phải bảo đảm duy nhất toàn hệ thống; ngay cả dạng đầy đủ cũng không phải định danh mật mã hoặc khóa phiên bền vững được ứng dụng cấp.

### Dùng ChannelId đúng cách

```text
[service=chat-gateway] [channel=12ab34cd] accepted connection
[service=chat-gateway] [channel=12ab34cd] authentication succeeded
[service=chat-gateway] [channel=12ab34cd] connection closed
```

Bạn có thể bổ sung `remoteAddress()`, loại Channel, trace ID, phase, số lần thử kết nối để phân tích. Khi gom log từ nhiều tiến trình/server, hãy kèm **instance/service identifier** và timestamp thay vì giả định chỉ một short ID là duy nhất.

**Không được:**

- Dùng `ChannelId` làm session cookie, bearer token, mật khẩu, API key, hoặc bằng chứng rằng client đã đăng nhập.
- Lưu mỗi `ChannelId` trong database rồi cố nối nó với user sau khi Channel đã đóng/reconnect.
- So sánh trực tiếp prefix của `asLongText()` để suy ra IP, process, tính an toàn hoặc độ ưu tiên kết nối.
- Suy rằng hai Channel có cùng `remoteAddress()` thì thuộc cùng người dùng; NAT/proxy và port tạm khiến điều đó không đáng tin.

## 4. Quan hệ ChannelId với Channel cha và địa chỉ

Với TCP server:

```mermaid
flowchart TB
    L["TCP listening Channel<br/>id=L<br/>local=127.0.0.1:8080<br/>parent=null"]
    A["Accepted Channel A<br/>id=A<br/>local=:8080, remote=clientA:port"]
    B["Accepted Channel B<br/>id=B<br/>local=:8080, remote=clientB:port"]
    L -. "accept" .-> A
    L -. "accept" .-> B
    A --> SA["Connection state A<br/>Attribute riêng"]
    B --> SB["Connection state B<br/>Attribute riêng"]
```

- `NioServerSocketChannel` **lắng nghe** có `ChannelId` và các attribute của **listener**. Nó thường có `parent() == null` và `remoteAddress() == null`.
- Mỗi `NioSocketChannel` đã accept có **ID, pipeline, attribute storage và state riêng**. `child.parent()` thường trỏ tới listener.
- Hai child có thể có cùng `localAddress()` của server nhưng khác `remoteAddress()`. Local IP–port chung **không làm chúng thành cùng Channel**.
- Với TCP client, `Bootstrap.connect(...)` tạo Channel mới cho mỗi lần kết nối; một lần reconnect tạo ID mới.
- Với `NioDatagramChannel` (UDP), một Channel bind local port có thể nhận gói từ **nhiều remote sender**. Attribute trên UDP Channel là **state của endpoint dùng chung**, không tự phân tách state theo từng peer.

Điểm UDP đặc biệt quan trọng: nếu ứng dụng lưu `currentUser` trong `udpChannel.attr(KEY)` rồi ghi đè khi từng gói tới, **mọi peer UDP sẽ dùng chung attribute đó**, dễ trộn thông tin. Muốn quản lý trạng thái riêng theo peer, dùng cơ chế định danh/session ở lớp giao thức ứng dụng và một registry có giới hạn, không mặc định “một UDP peer = một Netty Channel”.

## 5. AttributeKey, Attribute và vùng lưu trạng thái trên Channel

Netty cung cấp các API:

```java
import io.netty.util.Attribute;
import io.netty.util.AttributeKey;

static final AttributeKey<String> CLIENT_LABEL =
    AttributeKey.valueOf("demo.channel-lifecycle.client-label");

// Gắn với CHANNEL hiện tại.
channel.attr(CLIENT_LABEL).set("client-A");

// Lấy cùng giá trị từ một handler khác của cùng Channel.
String label = channel.attr(CLIENT_LABEL).get();
```

`AttributeKey<T>` là **khóa có kiểu** để truy cập một slot lưu giá trị trên Channel. `Attribute<T>` là đối tượng thao tác với slot đó. Điều đáng chú ý: **khóa được dùng chung; giá trị được lưu riêng cho từng Channel**.

Giả sử:

```text
static final AttributeKey<String> KEY = ...;

Channel A: A.attr(KEY).get() -> "alice"
Channel B: B.attr(KEY).get() -> "bob"
Channel C: C.attr(KEY).get() -> null
```

Không phải mỗi Channel cần tạo một `AttributeKey` mới; thông thường ứng dụng định nghĩa `static final AttributeKey<T>` và dùng lại nó trên mọi Channel cần cùng loại metadata.

### Những phương thức cơ bản

| Phương thức | Ý nghĩa |
|---|---|
| `channel.attr(KEY)` | Lấy đối tượng `Attribute<T>` cho key trên Channel đó |
| `attribute.get()` | Đọc giá trị hiện tại, có thể `null` |
| `attribute.set(value)` | Gán giá trị mới cho slot |
| `attribute.getAndSet(value)` | Lấy giá trị cũ rồi thay thế một cách nguyên tử trên slot |
| `attribute.setIfAbsent(value)` | Đặt giá trị nếu slot đang `null`; trả giá trị cũ nếu đã có, hoặc `null` khi đặt thành công |
| `attribute.compareAndSet(expect, update)` | Thay giá trị khi giá trị hiện tại khớp kỳ vọng |
| `channel.hasAttr(KEY)` | Kiểm tra channel có slot attribute cho key hay không, **không** phải xác thực phiên |

Với trạng thái phiên, thường nên dùng **một object gom state** thay vì hàng chục key rời rạc:

```java
final class ConnectionState {
    final long startedNanos = System.nanoTime();
    String label;    // Chỉ là tên hiển thị, chưa xác thực.
    long messages;
}

static final AttributeKey<ConnectionState> STATE_KEY =
    AttributeKey.valueOf("demo.channel-lifecycle.connection-state");
```

Cách này làm vòng đời rõ ràng: tạo state khi Channel active, truy cập ở handler, đánh dấu pha xác thực/đếm request, và dọn khi Channel đóng.

### Lưu ý về định danh khóa và type

`AttributeKey.valueOf(name)` sử dụng tên khóa trong cơ chế pool/registry của Netty. Đặt tên **có namespace riêng của ứng dụng** để hạn chế trùng nhau, ví dụ `"com.example.gateway.connection-context"`. Tránh dùng cùng tên nhưng lúc này khai báo `AttributeKey<String>`, lúc khác lại dùng `AttributeKey<UserSession>`: generics của Java không cung cấp xác thực runtime cho việc diễn giải dữ liệu nhầm kiểu.

Định nghĩa `static final` cho khóa dùng nhiều lần cũng giúp tránh việc rải tên string trong code. Không chọn tên key chứa thông tin bí mật; tên khóa không phải cơ chế bảo mật.

### Attribute không tự quản lý tài nguyên

`attribute.set(null)` hoặc `getAndSet(null)` bỏ tham chiếu của slot tới object, nhưng **không tự đóng database cursor, cancel timer, hay release `ByteBuf` mà object đó sở hữu**. Nếu state chứa tài nguyên bên ngoài, người viết ứng dụng phải dọn chúng đúng cách.

## 6. Attribute khác với state trong ChannelHandler thế nào?

Cả hai đều có thể biểu diễn **state theo kết nối**, nhưng có khác biệt về phạm vi truy cập.

| Đặt state tại | Phù hợp | Điểm cần tránh |
|---|---|---|
| Trường instance của handler **tạo riêng từng child** | Biến đếm, parser state, session logic chỉ handler đó dùng | Không chia sẻ một handler có mutable state cho nhiều Channel |
| `channel.attr(KEY)` | Metadata nhiều handler trong cùng pipeline hoặc manager cần đọc | Không dùng làm cache toàn hệ thống; vẫn phải cleanup |
| Registry bên ngoài keyed by session ID / principal | Quản lý phiên qua nhiều Channel/reconnect, tra cứu liên node | Cần TTL, đồng bộ, xác thực, cleanup và quota riêng |
| `ChannelGroup` | Theo dõi/tác động lên **tập các Channel đang mở** | Không phải session store và không tự chứng minh user identity |

Nếu chỉ một handler sử dụng bộ đếm `messages`, một trường trong handler instance có thể đơn giản nhất. Nếu `AuthHandler`, `BusinessHandler` và `LoggingHandler` cùng cần đọc context của Channel, attribute là phương tiện chia sẻ nội bộ hữu ích.

**Đừng nhầm “share attribute key” với “share attribute value”.** Khi nhiều Channel cùng dùng `STATE_KEY`, mỗi Channel vẫn sở hữu slot riêng. Ngược lại, nếu cố gắng gắn **chính cùng một object mutable** vào attr của hai Channel, dữ liệu sẽ lại được chia sẻ và cần thread-safety.

## 7. Channel active chưa phải user authenticated

Một lỗi thiết kế phổ biến là gắn `userId` ngay khi `channelActive` và mặc định nó đáng tin cậy.

Phân biệt các mốc:

```text
Channel created / registered
             |
             v
TCP channelActive (transport có thể gửi/nhận)
             |
             v
TLS handshake thành công (nếu có)
             |
             v
Giao thức xác thực ứng dụng (token/mTLS/session...) thành công
             |
             v
Ứng dụng cho phép hành động theo principal/permissions
             |
             v
Timeout, logout, reconnect hoặc close -> cleanup
```

`channelActive` nói về **trạng thái của transport**, không về quyền truy cập. Nếu có TLS, TCP active cũng **không đồng nghĩa** TLS handshake đã xác thực xong. Với `SslHandler`, theo dõi handshake future hoặc sự kiện thích hợp và xác minh chứng chỉ/hostname/trust theo vai trò client/server.

Một state machine ứng dụng có thể là:

```mermaid
stateDiagram-v2
    [*] --> CONNECTED
    CONNECTED --> AUTHENTICATING: bắt đầu xác thực
    AUTHENTICATING --> AUTHENTICATED: thông tin được xác minh
    AUTHENTICATING --> REJECTED: xác thực lỗi / hết hạn
    AUTHENTICATED --> CLOSING: logout / idle / lỗi mạng
    CONNECTED --> CLOSING: đóng trước khi đăng nhập
    REJECTED --> CLOSING: đóng Channel
    CLOSING --> CLOSED: cleanup hoàn tất
    CLOSED --> [*]
```

Nguyên tắc:

- Trước `AUTHENTICATED`, chỉ cho phép những thao tác mà giao thức **cho phép khi chưa đăng nhập**.
- `principalId`/role/permission trong context phải là kết quả của **quá trình xác thực và ủy quyền được tin cậy**; không lấy thẳng tên do client tự khai rồi coi là đã đăng nhập.
- Khi xác thực thất bại, có thể đóng Channel hoặc cho thử lại trong giới hạn rõ ràng, tránh brute-force và giữ state vô hạn.
- Session token, cookie hay refresh token cần chính sách hết hạn, thu hồi và chống phát lại độc lập với `ChannelId`.
- Session bền qua reconnect phải được phục hồi/kiểm tra lại theo cơ chế nghiệp vụ; không sao chép nguyên trạng `ConnectionState` của Channel đã đóng sang Channel mới.

## 8. Gắn state với đúng sự kiện vòng đời

### Vòng đời thường gặp của TCP accepted child

| Sự kiện/API | Mục đích phổ biến với state |
|---|---|
| `handlerAdded(ctx)` | Chuẩn bị tài nguyên local của handler; chưa thể suy Channel active |
| `channelRegistered(ctx)` | Biết Channel đã được gắn EventLoop |
| `channelActive(ctx)` | Khởi tạo state của kết nối, log ID/endpoint, bắt đầu idle/handshake theo thiết kế |
| `channelRead(ctx, msg)` | Đọc/cập nhật state, validate message, kiểm tra quyền và giới hạn |
| `channelWritabilityChanged(ctx)` | Pause/resume producer nếu outbound bị nghẽn |
| `userEventTriggered(ctx, event)` | Xử lý idle, TLS handshake hoặc sự kiện ứng dụng |
| `channelInactive(ctx)` | Hủy state theo connection, dừng timer, fail request còn chờ |
| `channelUnregistered(ctx)` | Theo dõi deregistration; không phải luôn tương đương logout |
| `channel.closeFuture()` | Theo dõi Channel đóng hoàn tất ở manager ngoài pipeline |

**Không cần chờ `channelUnregistered` mới giải phóng tài nguyên của một phiên đã ngừng hoạt động** nếu ứng dụng quy định cleanup ở `channelInactive`. Tuy nhiên, callback phải phù hợp với vòng đời cụ thể: Channel có thể chưa từng active nếu connect thất bại; lỗi startup phải được xử lý ở `ChannelFuture` tương ứng và vẫn phải cleanup.

### Đóng Channel và đóng session nghiệp vụ

`channel.close()` yêu cầu Netty đóng Channel bất đồng bộ, trả về `ChannelFuture`. `closeFuture()` có thể dùng để quan sát Channel đã đóng. Gọi `close` nhiều lần có thể là hành vi được Netty xử lý an toàn ở tầng Channel, nhưng **logic dọn state của ứng dụng phải tự idempotent**, vì có thể có timeout, lỗi write và callback close cùng yêu cầu cleanup.

Nếu ứng dụng có session tồn tại qua nhiều connection, `channelInactive` chỉ nên **gỡ liên kết connection ↔ session**; không mặc định thu hồi toàn bộ tài khoản hoặc xóa session bền vững trừ khi giao thức thực sự yêu cầu.

## 9. Một EventLoop, một chủ sở hữu mutable state

Trong Netty NIO thông thường, sau khi đăng ký, Channel được gắn với một `EventLoop`. Mỗi EventLoop có thể xử lý nhiều Channel, nhưng các callback trên EventLoop đó được thực thi tuần tự.

Điều này hỗ trợ kiểu code đơn giản:

```java
// Trong handler chỉ được gọi trên EventLoop/ctx executor đã chọn:
ConnectionState state = ctx.channel().attr(STATE_KEY).get();
if (state != null) {
    state.messages++; // Không cần synchronized nếu chỉ một executor sửa nó.
}
```

**Điều kiện then chốt:** không có thread khác đồng thời sửa `state.messages`. Một số API của `Attribute<T>` có thao tác nguyên tử **trên slot tham chiếu** (`getAndSet`, `compareAndSet`), nhưng chúng **không làm các field mutable của object bên trong tự trở thành thread-safe**.

Ví dụ sai khi dùng worker pool:

```java
// Pseudocode: một handler bên EventLoop và một thread khác cùng sửa.
state.messages++;                  // EventLoop
workerPool.submit(() -> state.messages++);  // Worker thread: data race
```

Cách dễ suy luận hơn là đưa kết quả về đúng executor sở hữu state:

```java
workerPool.submit(() -> {
    Result result = performBlockingWork(); // Offload khỏi EventLoop

    ctx.executor().execute(() -> {
        if (!ctx.channel().isActive()) {
            return; // Channel có thể đã đóng khi công việc kết thúc.
        }
        ConnectionState current =
            ctx.channel().attr(STATE_KEY).get();

        if (current == null) {
            return;
        }

        // Cập nhật state trên executor được quy ước làm owner.
        current.messages++;
        handleResult(ctx, result);
    });
});
```

`Result`, `performBlockingWork`, `workerPool` và `handleResult` là thành phần minh họa **do ứng dụng tự định nghĩa**. Trong hệ thống thực, còn cần giới hạn số task, queue, timeout, cancellation và xử lý lỗi khi submit.

Lưu ý `ctx.executor()` có thể **khác** `ctx.channel().eventLoop()` khi handler được gắn `EventExecutorGroup` riêng. Không phân tán cập nhật state cùng một object giữa nhiều executor; hãy chọn một owner rõ ràng và duy trì quy tắc nhất quán.

### Callback đến muộn sau reconnect

Giả sử connection A đóng, connection B được tạo cho cùng user/session; một tác vụ từ A hoàn tất trễ. Nếu nó dựa trên mỗi `userId` để ghi trả, có thể vô tình gửi kết quả A sang B.

Cần gắn **generation/connection instance ID** cho công việc đang chạy và kiểm tra còn thuộc Channel hiện hành:

```text
task = (sessionId, connectionGeneration, requestId, work)

onTaskCompleted(task):
    if session.currentGeneration != task.connectionGeneration:
        ignore or handle as stale
    else:
        deliver according to protocol and deadline
```

`ChannelId` giúp ghi log connection, nhưng bản thân nó không thay thế generation check, deadline và xử lý duplicate của tầng nghiệp vụ.

## 10. Ví dụ đầy đủ: lưu trạng thái riêng theo từng TCP child Channel

Chương trình sau dùng **Netty 4.1.x**. Nó mở một TCP server trên IPv4 loopback tại port do OS chọn (`0`), khởi tạo một TCP client ngay trong cùng tiến trình và minh họa:

1. Accepted child được cấp `ChannelId` và một `ConnectionState` qua `AttributeKey`.
2. Client gửi ba dòng: `NAME demo`, `PING` và `PING`.
3. Server lưu một **nhãn hiển thị** và tăng bộ đếm message riêng theo child, trả `NAME-OK` rồi hai `PONG`.
4. Khi đóng Channel, server lấy state bằng `getAndSet(null)` để cleanup và ghi thời lượng kết nối.
5. Log bao gồm `asShortText()`, `asLongText()` và địa chỉ; **NAME chỉ là nhãn, tuyệt đối không phải xác thực**.

Mã Java độc lập trong một dự án đã khai báo dependency Netty phù hợp. Đặt trong file `ChannelSessionStateDemo.java`:

```java
import io.netty.bootstrap.Bootstrap;
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.channel.socket.nio.NioSocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import io.netty.util.AttributeKey;
import io.netty.util.CharsetUtil;

import java.net.InetSocketAddress;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;

public final class ChannelSessionStateDemo {
    private static final AttributeKey<ConnectionState> STATE_KEY =
        AttributeKey.valueOf("lesson.netty.channel.session-state");

    private static final class ConnectionState {
        final long startedNanos = System.nanoTime();
        String label = "unset"; // Nhãn chưa được xác thực.
        long pingCount;
    }

    private static void addLinePipeline(SocketChannel channel,
                                        boolean server,
                                        CountDownLatch replies) {
        channel.pipeline()
            .addLast(new LineBasedFrameDecoder(256))
            .addLast(new StringDecoder(CharsetUtil.UTF_8))
            .addLast(new StringEncoder(CharsetUtil.UTF_8));

        if (server) {
            channel.pipeline().addLast(new ServerSessionHandler());
        } else {
            channel.pipeline().addLast(new ClientHandler(replies));
        }
    }

    public static void main(String[] args) throws Exception {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup(1);
        EventLoopGroup clients = new NioEventLoopGroup(1);
        CountDownLatch replies = new CountDownLatch(3);

        Channel listener = null;
        Channel client = null;

        try {
            ServerBootstrap server = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel channel) {
                        addLinePipeline(channel, true, replies);
                    }
                });

            listener = server.bind("127.0.0.1", 0)
                .sync() // Chỉ chờ trong main, KHÔNG trong handler.
                .channel();

            int port = ((InetSocketAddress)
                listener.localAddress()).getPort();
            System.out.println("Server listening on port " + port);

            Bootstrap bootstrap = new Bootstrap()
                .group(clients)
                .channel(NioSocketChannel.class)
                .handler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel channel) {
                        addLinePipeline(channel, false, replies);
                    }
                });

            client = bootstrap.connect("127.0.0.1", port)
                .sync()
                .channel();

            // Chờ ba phản hồi tại main; không chặn EventLoop.
            if (!replies.await(5, TimeUnit.SECONDS)) {
                throw new IllegalStateException(
                    "Did not receive all replies in time"
                );
            }
        } finally {
            if (client != null) {
                client.close().syncUninterruptibly();
            }
            if (listener != null) {
                listener.close().syncUninterruptibly();
            }
            clients.shutdownGracefully().syncUninterruptibly();
            workers.shutdownGracefully().syncUninterruptibly();
            boss.shutdownGracefully().syncUninterruptibly();
        }
    }

    private static final class ServerSessionHandler
            extends SimpleChannelInboundHandler<String> {

        @Override
        public void channelActive(ChannelHandlerContext ctx) {
            Channel channel = ctx.channel();
            channel.attr(STATE_KEY).set(new ConnectionState());

            System.out.println("Accepted channel.shortId=" +
                channel.id().asShortText());
            System.out.println("Accepted channel.longId=" +
                channel.id().asLongText());
            System.out.println("Client endpoint=" +
                channel.remoteAddress());
            System.out.println("Parent channel id=" +
                (channel.parent() == null ? "none" :
                    channel.parent().id().asShortText()));

            ctx.fireChannelActive();
        }

        @Override
        protected void channelRead0(ChannelHandlerContext ctx,
                                    String message) {
            ConnectionState state = ctx.channel()
                .attr(STATE_KEY).get();

            if (state == null) {
                ctx.close();
                return;
            }

            if (message.startsWith("NAME ")) {
                String newLabel = message.substring(5);

                if (!newLabel.matches("[A-Za-z0-9_-]{1,16}")) {
                    ctx.writeAndFlush("ERR invalid label\n");
                    return;
                }

                // Chỉ là metadata minh họa. Không coi đây là login.
                state.label = newLabel;
                ctx.writeAndFlush("NAME-OK " + newLabel + "\n")
                    .addListener(
                        ChannelFutureListener.FIRE_EXCEPTION_ON_FAILURE
                    );
            } else if ("PING".equals(message)) {
                state.pingCount++;
                ctx.writeAndFlush(
                    "PONG " + state.pingCount +
                    " label=" + state.label + "\n"
                ).addListener(
                    ChannelFutureListener.FIRE_EXCEPTION_ON_FAILURE
                );
            } else {
                ctx.writeAndFlush("ERR unknown command\n");
            }
        }

        @Override
        public void channelInactive(ChannelHandlerContext ctx) {
            ConnectionState oldState =
                ctx.channel().attr(STATE_KEY).getAndSet(null);

            if (oldState != null) {
                long durationMs = TimeUnit.NANOSECONDS.toMillis(
                    System.nanoTime() - oldState.startedNanos
                );
                System.out.printf(
                    "Closed channel=%s label=%s pings=%d ageMs=%d%n",
                    ctx.channel().id().asShortText(),
                    oldState.label, oldState.pingCount, durationMs
                );
            }
            ctx.fireChannelInactive();
        }

        @Override
        public void exceptionCaught(ChannelHandlerContext ctx,
                                    Throwable cause) {
            System.err.println("Server child error: " + cause);
            ctx.close();
        }
    }

    private static final class ClientHandler
            extends SimpleChannelInboundHandler<String> {
        private final CountDownLatch replies;

        ClientHandler(CountDownLatch replies) {
            this.replies = replies;
        }

        @Override
        public void channelActive(ChannelHandlerContext ctx) {
            // TCP giữ thứ tự byte; decoder tách đúng ba dòng.
            ctx.writeAndFlush("NAME demo\nPING\nPING\n")
                .addListener(
                    ChannelFutureListener.FIRE_EXCEPTION_ON_FAILURE
                );
            ctx.fireChannelActive();
        }

        @Override
        protected void channelRead0(ChannelHandlerContext ctx,
                                    String response) {
            System.out.println("Client received: " + response);
            replies.countDown();
        }

        @Override
        public void exceptionCaught(ChannelHandlerContext ctx,
                                    Throwable cause) {
            System.err.println("Client error: " + cause);
            ctx.close();
        }
    }
}
```

Kết quả **minh họa** (ChannelId, port và thứ tự log liên thread có thể khác):

```text
Server listening on port 45213
Accepted channel.shortId=8d71ab0c
Accepted channel.longId=...
Client endpoint=/127.0.0.1:53011
Parent channel id=6f19ccae
Client received: NAME-OK demo
Client received: PONG 1 label=demo
Client received: PONG 2 label=demo
Closed channel=8d71ab0c label=demo pings=2 ageMs=...
```

Điều cần kiểm chứng:

- `STATE_KEY` được khai báo **một lần**, nhưng `channel.attr(STATE_KEY)` đọc/ghi **trên chính child Channel đang nhận message**.
- `ServerSessionHandler` có instance riêng cho mỗi accepted child vì được tạo trong `ChannelInitializer`.
- `channelActive` khởi tạo state trước khi server xử lý các dòng đến; `channelInactive` gỡ state để không giữ dữ liệu riêng của kết nối đã đóng.
- `pingCount` tăng theo thứ tự frame inbound trên executor của handler. Nhãn `demo` do client gửi **không phải kết quả xác thực**.
- TCP không tự chia ba lần `read` tương ứng ba dòng; `LineBasedFrameDecoder` mới bảo toàn ranh giới logic cho handler.
- `StringEncoder` được đặt trước handler nghiệp vụ, nên `ctx.writeAndFlush(String)` đi ngược pipeline qua encoder.
- `.sync()` và `CountDownLatch.await(...)` chỉ nằm trong `main` của demo. Không đặt thao tác chờ blocking vào `channelRead0` hoặc callback event loop.

Nếu chạy đồng thời nhiều client, mỗi child sẽ có `ChannelId`, `ConnectionState`, `pingCount` và vòng đời riêng. Dùng cùng tên `demo` ở hai client vẫn **không chứng minh chúng là một tài khoản đăng nhập**.

## 11. Thiết kế session thật: cần xác thực và quota

Demo dùng `NAME` để quan sát attribute. Trong hệ thống sản phẩm, trạng thái đáng tin phải đến từ nguồn đã xác minh. Ví dụ mô hình:

```java
enum AuthPhase {
    CONNECTED,
    AUTHENTICATING,
    AUTHENTICATED,
    CLOSING
}

final class SecurityContext {
    AuthPhase phase = AuthPhase.CONNECTED;
    String authenticatedPrincipalId; // Chỉ gán sau xác thực THÀNH CÔNG.
    long authDeadlineNanos;
    long lastActivityNanos;
}
```

Không có API Netty nào tự xác thực tên người dùng chỉ vì bạn đã dùng `attr`. Thành phần `AuthHandler` cần xác nhận chứng chỉ/token/credentials theo giao thức, áp dụng rate limit, timeout và chỉ sau đó mới đặt `phase=AUTHENTICATED`, `authenticatedPrincipalId` và quyền truy cập.

Những quyết định cần thiết:

| Vấn đề | Chính sách cần định nghĩa |
|---|---|
| Một user có thể có nhiều connection? | Cho phép nhiều thiết bị/tab, hay giới hạn theo user/session |
| Đăng nhập trước khi mở Channel? | Không thể suy authenticated chỉ từ `channelActive` |
| Session có tồn tại qua reconnect? | Token, TTL, kiểm tra lại danh tính và generation mới |
| Logout có đóng mọi connection? | Theo user, session hoặc chỉ Channel hiện tại |
| Idle timeout là gì? | Thời gian không có hoạt động mạng hay không có request nghiệp vụ |
| Quyền thay đổi trong khi Channel đang mở? | Làm mới authorization/epoch hoặc buộc re-auth |
| Metadata chứa PII/secrets? | Tối thiểu hóa dữ liệu, không in token hoặc object state nhạy cảm vào log |

**Không lưu plaintext token hoặc mật khẩu trong `ChannelId`/log.** Nếu buộc giữ thông tin nhạy cảm trong state, giới hạn thời gian lưu, quyền truy cập và quy trình cleanup.

## 12. Kết nối lại và ánh xạ Channel ↔ session

Giả sử session nghiệp vụ `S` được liên kết với Channel A; sau một lần mất mạng, Channel B đến với token hợp lệ của cùng phiên `S`:

```text
Session S (application-level, đã xác thực)
      |
      +-- generation 12 -> Channel A, id=A (đã đóng)
      |
      +-- generation 13 -> Channel B, id=B (hiện hoạt động)
```

Ứng dụng có thể có registry dạng `sessionId -> currentConnection`, nhưng cần quy tắc:

1. **Chỉ đăng ký mapping sau xác thực**: không chấp nhận session ID do client tự khai nếu chưa kiểm tra quyền sử dụng.
2. **Thay generation có kiểm soát**: khi B thay A, callback close đến trễ từ A không được xóa mapping đang trỏ B. Có thể dùng compare-and-remove, epoch hoặc so đúng Channel/reference hiện tại.
3. **Giới hạn tài nguyên**: số kết nối trên principal/session, TTL và độ lớn queue/attribute.
4. **Xử lý message cũ**: request/timer từ Channel A hoàn tất muộn không tự động gửi vào Channel B; cần request ID, deadline và idempotency phù hợp.
5. **Dừng dịch vụ**: dọn mapping và Channel một cách idempotent khi close, shutdown, timeout hoặc revocation.

Một đoạn giả mã cleanup đúng ý tưởng:

```text
onAuthenticated(channel, session):
    generation = session.nextGeneration()
    registry.put(session.id, (generation, channel))

onChannelInactive(channel, generation):
    if registry.get(session.id) == (generation, channel):
        registry.remove(session.id, (generation, channel))
    cleanup connection-owned resources
```

Nếu hệ thống có nhiều node, registry tại một JVM không đủ để quyết định phiên toàn cụm. Bạn còn cần cơ chế lưu trữ/đồng bộ, routing và tính nhất quán theo yêu cầu thực tế.

## 13. Cleanup: xóa attribute chưa phải đã dọn xong

Một `ConnectionState` trong sản phẩm có thể giữ những thứ mà demo không có:

- `ScheduledFuture<?>` của heartbeat, idle timeout hoặc authentication deadline.
- Future/request tracker của các request chưa nhận response.
- Message queue chứa `ByteBuf` hoặc các object nặng.
- Subscription, listener, reservation, registry entry.
- Tham chiếu tới principal/session hoặc các context có thông tin nhạy cảm.

Nếu gắn chúng vào attribute, khi Channel đóng cần giải phóng từng loại **theo quyền sở hữu**:

```java
@Override
public void channelInactive(ChannelHandlerContext ctx) {
    ConnectionContext context =
        ctx.channel().attr(CONTEXT_KEY).getAndSet(null);

    if (context != null) {
        context.cancelTimers();
        context.failPendingRequests();
        context.releaseOwnedBuffers();
        context.unregisterIfCurrent(ctx.channel());
    }

    ctx.fireChannelInactive();
}
```

`ConnectionContext`, `CONTEXT_KEY` và các hàm cleanup là **pseudocode về API ứng dụng**, không phải lớp Netty đã có sẵn.

Cần xử lý **cả đường lỗi trước active**: connect future có thể thất bại mà `channelActive` chưa chạy, do đó state khởi tạo sớm trong `handlerAdded`/manager cũng phải được dọn nếu registration/connect không thành công. Với server, bind future thất bại cần xử lý ở tầng startup và không được công bố readiness.

### ByteBuf và reference counting

- Nếu một `ByteBuf` đã được chuyển quyền sở hữu vào outbound pipeline bằng `write`/`writeAndFlush`, không tự `release` lại đúng quyền sở hữu đó.
- Nếu `ConnectionContext` **tự giữ** `ByteBuf` chưa chuyển đi, nó phải release khi queue bị hủy/đóng. `set(null)` không tự release buffer.
- `SimpleChannelInboundHandler<ByteBuf>` mặc định tự release inbound message mà nó đã xử lý sau `channelRead0`. Muốn dùng message trong tác vụ async sau callback phải `retain()` hoặc copy trước và cân bằng `release()`.
- Một queue chứa `ByteBuf` dù reference count được quản lý đúng vẫn có thể chiếm bộ nhớ vô hạn nếu không đặt **giới hạn số item/byte và timeout**.

## 14. Backpressure và trạng thái theo Channel

Mỗi TCP child có tốc độ gửi/nhận riêng. Một client đọc chậm có thể khiến outbound pending data tăng; Netty cung cấp `channel.isWritable()` và `channelWritabilityChanged(...)`.

```java
@Override
public void channelWritabilityChanged(ChannelHandlerContext ctx) {
    ConnectionContext state = ctx.channel().attr(CONTEXT_KEY).get();

    if (state != null) {
        if (ctx.channel().isWritable()) {
            state.resumeProducer();
        } else {
            state.pauseProducer();
        }
    }
    ctx.fireChannelWritabilityChanged();
}
```

Đây là **ví dụ kiến trúc**; `ConnectionContext` và các phương thức `pauseProducer`/`resumeProducer` phải do ứng dụng hiện thực. Khi gắn handler offload, cập nhật state và signal producer phải được tuần tự hóa qua executor/ownership đã chọn.

Phân biệt:

- `isWritable() == false` **không tự từ chối mọi lần ghi mới**. Producer cần dừng/giảm tốc.
- `WRITE_BUFFER_WATER_MARK` là ngưỡng điều tiết pending outbound của Netty, không phải giới hạn bộ nhớ cứng cho toàn connection.
- Không dùng một cờ `paused` toàn server nếu chỉ một child bị chậm; cờ nên được giữ **theo Channel** hoặc theo nguồn dữ liệu cụ thể.
- TLS/codec, queue ứng dụng và kernel socket có bộ đệm khác nhau; không chỉ nhìn một chỉ số để đánh giá toàn bộ tài nguyên.
- `ChannelFuture` ghi thành công không chứng minh message đã được client xử lý. Nếu nghiệp vụ cần đảm bảo, phải có ACK ở tầng ứng dụng.

## 15. UDP không có “session theo Channel” cho từng peer

Với UDP, `NioDatagramChannel` bind một local endpoint và thường nhận datagram từ nhiều remote. Đọc `DatagramPacket.sender()` để biết sender của **gói hiện tại**, thay vì cố lấy một remote cố định từ `channel.remoteAddress()` nếu channel chưa UDP-connect.

Giả sử hai thiết bị cùng gửi datagram đến server UDP:

```text
UDP Channel U (local=0.0.0.0:9000)
    attr(CONNECTION_STATE) -> state của U, không phải riêng device A
    packet A.sender()      -> remote A
    packet B.sender()      -> remote B
```

Nếu cần trạng thái riêng cho từng device/peer, ứng dụng phải thiết kế **khóa session** và xác thực dữ liệu ở tầng ứng dụng. Chỉ dùng IP:port nguồn có thể sai khi NAT thay cổng hoặc nguồn bị giả mạo trong một số bối cảnh; UDP thuần không cung cấp TCP connection handshake hay xác thực peer.

Một registry keyed by peer/session cần TTL, quota, chính sách dọn khi không còn gói và phòng chống gửi datagram giả mạo. Việc gọi `udpChannel.attr(KEY)` không tạo state per-peer tự động.

## 16. Kiểm thử bằng EmbeddedChannel: trạng thái phải độc lập

`EmbeddedChannel` kiểm tra pipeline mà không mở TCP socket, thích hợp để xác nhận mỗi Channel có attribute riêng và state được dọn khi đóng.

Ví dụ Java sau:

```java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.util.AttributeKey;

public final class ChannelAttributeCheck {
    private static final AttributeKey<Integer> COUNT =
        AttributeKey.valueOf("lesson.netty.channel.attribute-count");

    private static final class CountHandler
            extends SimpleChannelInboundHandler<String> {

        @Override
        public void channelActive(ChannelHandlerContext ctx) {
            ctx.channel().attr(COUNT).set(0);
            ctx.fireChannelActive();
        }

        @Override
        protected void channelRead0(ChannelHandlerContext ctx,
                                    String msg) {
            Integer previous = ctx.channel().attr(COUNT).get();
            ctx.channel().attr(COUNT).set(previous + 1);
        }

        @Override
        public void channelInactive(ChannelHandlerContext ctx) {
            ctx.channel().attr(COUNT).getAndSet(null);
            ctx.fireChannelInactive();
        }
    }

    public static void main(String[] args) {
        EmbeddedChannel first = new EmbeddedChannel(new CountHandler());
        EmbeddedChannel second = new EmbeddedChannel(new CountHandler());

        try {
            first.writeInbound("a", "b");
            second.writeInbound("x");

            if (!Integer.valueOf(2).equals(first.attr(COUNT).get())
                    || !Integer.valueOf(1).equals(second.attr(COUNT).get())) {
                throw new AssertionError(
                    "Attribute state leaked across channels"
                );
            }

            first.close();
            first.runPendingTasks();

            if (first.attr(COUNT).get() != null) {
                throw new AssertionError("State not cleared on close");
            }

            if (!Integer.valueOf(1).equals(second.attr(COUNT).get())) {
                throw new AssertionError(
                    "Closing first affected second channel"
                );
            }
        } finally {
            first.finishAndReleaseAll();
            second.finishAndReleaseAll();
        }
    }
}
```

Đoạn test chứng minh **trong phiên chạy minh họa**, hai `EmbeddedChannel` có state riêng, cập nhật độc lập và khi đóng một Channel thì state của Channel kia không đổi.

Giới hạn quan trọng:

- `EmbeddedChannel` không tạo TCP connection thật; test này không chứng minh hoạt động `accept`, port, kernel socket, NAT, DNS hoặc TLS handshake. Các instance kiểm thử có thể dùng cách cấp `ChannelId` đặc thù (thậm chí cùng một `EmbeddedChannelId`); **không lấy sự khác nhau của ID làm assertion** cho test này.
- Test xác minh cơ chế callback/attribute trong pipeline; muốn xác nhận cleanup khi connect fail/bind fail thực tế phải có integration test với `Bootstrap`/`ServerBootstrap` và socket.
- Không viết test giả định `ChannelId.asShortText()` có format cụ thể hoặc sẽ tái sử dụng sau một số lần tạo Channel.

Nếu test có `ByteBuf`, phải xác định ownership và release mọi buffer còn nằm trong inbound/outbound queues; `finishAndReleaseAll()` giúp dọn các message còn tồn trong `EmbeddedChannel`.

## 17. Observability: log ID, state và phiên an toàn

Một bản ghi hữu ích về vòng đời kết nối:

```text
timestamp=... service=netty-gateway instance=gw-02
event=channel_active channelId=8d71ab0c transport=TCP
local=10.0.0.5:8080 remote=10.0.0.42:51121

timestamp=... service=netty-gateway instance=gw-02
event=session_authenticated channelId=8d71ab0c
principalRef=user-123 sessionRef=session-789

timestamp=... service=netty-gateway instance=gw-02
event=channel_inactive channelId=8d71ab0c
durationMs=42000 pendingRequests=0
```

Những ID, địa chỉ và thông số trong ví dụ là **giá trị minh họa**. Trong sản phẩm, hạn chế log PII, raw token hoặc dữ liệu nhạy cảm; `principalRef`/`sessionRef` nên là định danh nội bộ an toàn theo chính sách bảo vệ dữ liệu.

Các metric thường cần:

| Metric | Mục đích |
|---|---|
| Số Channel active / accepted theo listener | Đánh giá quy mô kết nối |
| Channel mở mới / đóng / lỗi theo thời gian | Phát hiện reconnect storm |
| Thời lượng kết nối | Phân tích kết nối chập chờn |
| Số Channel chưa xác thực / xác thực | Kiểm soát tài nguyên và tấn công làm đầy connection |
| Auth success/failure và timeout | Giám sát chính sách xác thực |
| In-flight request và bytes pending mỗi connection | Tìm client chậm và backpressure |
| Số timer/queue còn lại sau close | Tìm leak ứng dụng |
| Số stale completion bị loại sau reconnect | Kiểm tra xử lý generation/epoch |

**Không gán label metric động bằng `ChannelId` cho từng kết nối** trong hệ thống có lượng connection lớn: điều này tạo **high cardinality** và có thể làm nổ số chuỗi thời gian. Dùng ChannelId trong log/trace; metric nên gom theo service, instance, trạng thái và các nhóm hữu hạn.

## 18. Lỗi thường gặp và cách chẩn đoán

| Hiện tượng / cách làm sai | Vì sao không đúng | Cách tiếp cận |
|---|---|---|
| Dùng `ChannelId` làm access token | ID chỉ nhận diện Channel, không xác thực chủ thể | Dùng hệ thống auth/session token có kiểm tra chữ ký/expiry/quyền phù hợp |
| Dùng `asShortText()` làm khóa lưu session lâu dài | ID gắn Channel, chuỗi rút gọn không dành cho persistent identity | Dùng session ID nghiệp vụ có thiết kế và TTL |
| Một handler mutable được chia sẻ cho tất cả child | Có thể trộn state/race giữa connection | Tạo handler riêng từng child hoặc `@Sharable` an toàn |
| Dùng cùng một `AttributeKey` và tưởng state được chia sẻ toàn cục | Value nằm trên từng Channel | Sử dụng registry riêng nếu cần dữ liệu dùng chung |
| Gắn object state mutable chung lên attr nhiều Channel | Vẫn có race dù slot attr riêng | Tạo state riêng hoặc đồng bộ đúng |
| Coi `channelActive` là đã login | TCP active không chứng minh TLS/auth | Có state machine xác thực rõ ràng |
| Gắn user ID từ chuỗi do client gửi mà không kiểm tra | Dễ giả mạo danh tính | Chỉ đặt principal sau xác minh credentials/token |
| Không cleanup khi `channelInactive` | Timer, queue, registry, ByteBuf có thể giữ tài nguyên | Cleanup idempotent và xử lý cả đường connect fail |
| Attribute chứa `ByteBuf` rồi `set(null)` | Bỏ tham chiếu không đồng nghĩa release | Quản lý ref count theo ownership |
| Ghi state từ worker thread và EventLoop cùng lúc | Object mutable không tự thread-safe | Thống nhất executor sở hữu state |
| Reconnect rồi callback A xóa registry của B | Callback đến muộn không kiểm tra generation | Compare-and-remove/epoch |
| UDP gắn một user vào attr của endpoint chung | Nhiều peer cùng một UDP Channel | Dùng session per-peer ở giao thức ứng dụng |
| Dùng ChannelId làm metric label | Cardinality rất lớn | Dùng log/trace cho ID, aggregate metric |
| Đóng một Channel rồi shutdown EventLoopGroup dùng chung | Làm hỏng các kết nối khác | Group do owner quản lý và đóng khi toàn bộ component dừng |

## 19. Bài tập thực hành và câu hỏi nhanh

**Bài 1 — Quan sát ChannelId:** chạy `ChannelSessionStateDemo` hai lần. Ghi lại `asShortText()`, `asLongText()`, `localAddress()` và `remoteAddress()`. Chứng minh port client và ID là giá trị của Channel hiện tại, không phải user ID.

**Bài 2 — Hai kết nối độc lập:** tạo hai client dùng cùng label `demo`. Với mỗi child, gửi số `PING` khác nhau, rồi đóng một Channel. Xác minh `pingCount`, attribute và callback cleanup của kết nối còn lại không bị ảnh hưởng.

**Bài 3 — Mô phỏng xác thực:** xây `AuthPhase` với `CONNECTED`, `AUTHENTICATING`, `AUTHENTICATED`. Chỉ cho phép `BUSINESS_REQUEST` sau một bước kiểm tra token được mô phỏng bằng test double. Ghi rõ vì sao `NAME demo` không phải login hợp lệ.

**Bài 4 — Timer và cleanup:** thêm `ScheduledFuture` gửi heartbeat định kỳ theo Channel; khi `channelInactive`, cancel timer. Kiểm tra không còn task phát message sau close. Đừng dùng `Thread.sleep` trong EventLoop để chờ.

**Bài 5 — Reconnect race:** trong registry theo session, cho A đóng và B đăng ký generation mới trước khi callback cleanup A chạy. Viết phép remove có kiểm tra identity/generation, chứng minh A không xóa B.

**Bài 6 — Reference counting:** gắn một `ByteBuf` trong queue state để gửi sau. Đặt trần queue và implement cleanup cho cả nhánh gửi thành công, timeout, hủy và close. Dùng leak detector/test phù hợp nếu môi trường cho phép.

**Bài 7 — EmbeddedChannel:** chạy `ChannelAttributeCheck`, thay `CountHandler` bằng handler cố ý sử dụng một biến `static` chung. Quan sát vì sao giá trị có thể bị trộn giữa hai Channel, rồi sửa bằng field instance riêng hoặc `AttributeKey`.

**Câu hỏi nhanh:**

1. **`ChannelId` có dùng xác thực được không?** Không; nó chỉ nhận diện Channel theo hợp đồng của Netty.
2. **Một `AttributeKey` static có khiến mọi Channel dùng chung giá trị không?** Không; slot và value nằm theo Channel.
3. **`getAndSet(null)` có tự release `ByteBuf` trong state không?** Không; phải quản lý ownership và cleanup.
4. **Hai handler sửa cùng object trong attribute từ hai executor có tự an toàn không?** Không; nguyên tử ở slot không đồng nghĩa nguyên tử trên các field của object.
5. **Khi reconnect, Channel mới có giữ ID cũ không?** Không nên dựa vào điều đó; mỗi Channel mới có identity riêng.
6. **TCP active có nghĩa authenticated không?** Không; cần xác thực ứng dụng (và TLS handshake nếu được yêu cầu).
7. **Một UDP DatagramChannel có attr riêng cho từng sender không?** Không; attribute thuộc Channel, nhiều sender có thể dùng chung một endpoint.
8. **Vì sao không dùng ChannelId làm label trên mọi metric?** Vì cardinality quá cao khi số connection lớn.

## 20. Tổng kết

**`ChannelId` nhận diện một Channel; `AttributeKey<T>` truy cập metadata có kiểu thuộc về Channel; còn phiên nghiệp vụ được ứng dụng định nghĩa và xác thực.** Phân biệt đúng ba lớp này cho phép bạn log và điều tra lỗi kết nối, tổ chức state theo từng client, xử lý reconnect và thu hồi tài nguyên mà không làm rò thông tin hoặc trộn dữ liệu.

Trong Netty, hãy luôn xác định **ai sở hữu state, state được tạo ở sự kiện nào, executor nào được sửa nó, khi nào nó hết hiệu lực và ai chịu trách nhiệm cleanup**. Với TCP, mỗi accepted child có identity và state riêng; với UDP, endpoint có thể phục vụ nhiều peer. Kết hợp những nguyên tắc đó với codec, TLS, `ByteBuf`/reference counting, backpressure và kiểm thử `EmbeddedChannel` sẽ giúp xây dựng client/server bất đồng bộ vừa rõ vòng đời vừa kiểm soát được tính đúng và tài nguyên.
