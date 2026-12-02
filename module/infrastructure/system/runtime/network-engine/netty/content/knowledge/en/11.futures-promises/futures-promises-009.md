# Hủy Future và giới hạn đối với thao tác đã bắt đầu

Trong chương **Future và Promise** của mô-đun **RUNTIME_NETWORK_ENGINE_NETTY**, một vấn đề dễ gây hiểu lầm là: **gọi `cancel()` trên một Future không có nghĩa tác vụ vật lý chắc chắn đã dừng**. Khi viết client/server mạng bất đồng bộ với Netty, một `Future` có thể biểu thị kết quả của thao tác I/O, một `Promise` có thể do ứng dụng quản lý, hoặc một `ScheduledFuture` có thể đại diện cho tác vụ đang chờ hẹn giờ. Cả ba đều có khả năng liên quan đến hủy, nhưng **tác động thực tế và khả năng ngắt việc đã bắt đầu khác nhau**.

Ví dụ, người dùng hủy một yêu cầu ngay sau khi client đã gửi dữ liệu TCP. Ứng dụng có thể đánh dấu yêu cầu là hủy và bỏ qua kết quả trả về sau đó, nhưng **không thể chắc chắn thu hồi byte đã vào kernel, đã đi qua mạng hay đã được server xử lý**. Tương tự, hủy một Promise trong lúc một tác vụ database đang chạy **không tự làm transaction rollback**.

> **Nguyên tắc cốt lõi:** Hủy Future trước hết là **yêu cầu thay đổi trạng thái completion hoặc ngừng công việc còn có thể hủy**. Muốn thực sự ngừng tác vụ, thu hồi tài nguyên, không ghi phản hồi muộn và bảo đảm nhất quán nghiệp vụ, phải thiết kế **cancellation protocol** cho từng tầng.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt `io.netty.util.concurrent.Future`, `Promise`, `ChannelFuture`, `ChannelPromise` và `ScheduledFuture`.
2. Đọc đúng kết quả của `cancel(boolean)`, `isCancelled()`, `isDone()`, `isSuccess()` và `cause()`.
3. Giải thích vì sao `cancel()` trả `true` không phải bằng chứng tác vụ I/O đã được thu hồi hoặc công việc bên ngoài đã dừng.
4. Nêu ý nghĩa của trạng thái **uncancellable**, đặc biệt với những thao tác Channel đã bước vào giai đoạn không được phép hủy Promise.
5. Tổ chức hủy tác vụ hẹn giờ, request timeout, tác vụ trong executor và cleanup khi `channelInactive`.
6. Tránh race giữa **hoàn thành**, **hủy** và **timeout**, không gọi `sync()`/`await()` trên EventLoop.
7. Xây một server TCP minh họa `Promise.trySuccess(...)` so với `cancel(false)`, rồi kiểm thử bằng `EmbeddedChannel`.
8. Áp dụng nguyên tắc hủy an toàn cho `ByteBuf`, backpressure, TLS, request idempotency và các tác vụ có tác dụng phụ.

## 2. Bản đồ các loại Future trong Netty

Trong Netty 4.x, có nhiều khái niệm mang tên “Future” nhưng không thể dùng thay thế nhau một cách máy móc.

| Kiểu | Đối tượng/ý nghĩa | Ai thường hoàn thành? | Điều cần hiểu về hủy |
| --- | --- | --- | --- |
| `io.netty.util.concurrent.Future<V>` | Kết quả bất đồng bộ kiểu Netty, hỗ trợ listener và truy vấn trạng thái | Executor/framework hoặc người sở hữu Promise | `cancel(...)` chỉ tác động theo hợp đồng của implementation |
| `io.netty.util.concurrent.Promise<V>` | Future **có thể hoàn thành** qua `setSuccess/trySuccess/setFailure/tryFailure` | Thành phần tạo/quản lý Promise | Có thể bị cancel nếu trạng thái cho phép; sau đó không thể chuyển sang success |
| `ChannelFuture` | Future của thao tác I/O với Channel như bind/connect/write/close | Netty transport/pipeline | Khả năng hủy tùy thao tác và giai đoạn, không phải cam kết thu hồi I/O đã làm |
| `ChannelPromise` | Promise gắn với thao tác Channel | Netty hoặc handler outbound | Có thể được đánh dấu **uncancellable** khi thao tác I/O bắt đầu |
| `io.netty.util.concurrent.ScheduledFuture<V>` | Future của một task hẹn giờ qua Netty executor | EventExecutor khi đến hạn/chạy task | Hủy có ích khi task còn chờ, không có nghĩa undo tác dụng phụ đã xảy ra |
| `java.util.concurrent.Future<V>` | Giao diện Future của JDK | ExecutorService/task implementation | `cancel(true)` có thể thử interrupt worker, nhưng không bảo đảm tác vụ hợp tác dừng |
| `CompletableFuture<V>` | Completion stage của JDK | Caller hoặc completion của dependency | `cancel(true)` không phải cơ chế interrupt/abort tự động công việc gốc |

**Đặc biệt:** `Promise` không tương đương `FutureTask`. Promise là **đối tượng ghi nhận kết quả**, không tự đại diện cho một luồng chạy hay một computation có thể interrupt. Khi Promise bị cancel, task gốc chỉ dừng nếu ứng dụng **đã liên kết** việc hủy Promise với task đó.

### 2.1. Phân biệt completion với tác dụng phụ

```mermaid
flowchart TD
    USER["Client / caller muốn hủy"] --> P["Future / Promise"]
    P -->|"cancel thành công"| C["Completion state: CANCELLED"]
    P -->|"cancel không thành công"| X["Đã completed hoặc không cho hủy"]
    C --> TASK["Tác vụ thật: timer / DB / socket / remote service"]
    TASK -->|"Chỉ khi có cơ chế dừng riêng"| STOP["Ngừng phần việc còn có thể dừng"]
    TASK -->|"Đã gửi byte / ghi DB / thực thi một phần"| EFFECT["Tác dụng phụ có thể vẫn tồn tại"]
```

Mũi tên từ trạng thái `CANCELLED` tới “task thật” là một yêu cầu **do ứng dụng phải triển khai**, không phải khả năng tự động bảo đảm bởi mọi Future. Việc client không còn cần kết quả là một chuyện; việc server có dừng xử lý và rollback được hay không là chuyện khác.

## 3. `cancel(boolean)` thực sự báo gì?

Giao diện Future kiểu Netty kế thừa `cancel(boolean mayInterruptIfRunning)` từ `java.util.concurrent.Future`.

```java
boolean accepted = future.cancel(false);

boolean done = future.isDone();
boolean cancelled = future.isCancelled();
boolean success = future.isSuccess();
Throwable cause = future.cause();
```

Đây là đoạn minh họa, giả định `future` là một Netty `Future<?>` hợp lệ.

Trong những implementation Netty Promise thông dụng:

- `cancel(false)` trả **`true`** khi Future/Promise được chuyển thành trạng thái **cancelled** thành công.
- `cancel(...)` trả **`false`** nếu không thể hủy, ví dụ đã hoàn tất, đã bị hủy trước đó hoặc được đánh dấu **uncancellable**.
- `isDone()` là `true` khi Future đã ở trạng thái cuối, bao gồm cả success, failure và cancellation.
- `isCancelled()` phân biệt trường hợp hủy với failure thông thường.
- `isSuccess()` là `false` với cancelled Future.
- `cause()` của Netty Promise đã cancel thường là một `CancellationException`; khi một Future hoàn thành thành công thì `cause()` thường là `null`.

**Không sử dụng `isDone()` như từ đồng nghĩa với “thành công”.** Một Future `done` có thể là failed hoặc cancelled.

### 3.1. Ý nghĩa của tham số `mayInterruptIfRunning`

Tên tham số khiến người học dễ suy luận: truyền `true` sẽ “ngắt thread đang chạy”. Điều đó **không đúng với mọi loại Future**.

- Với `FutureTask` hoặc một số task của `ExecutorService`, `cancel(true)` có thể **yêu cầu interrupt** luồng thực thi nếu task đang chạy. Task phải hợp tác mới ngừng sớm; một lời gọi blocking không phản hồi interrupt vẫn có thể tiếp tục.
- Với **Netty DefaultPromise**, `cancel(boolean)` là thao tác chuyển trạng thái Promise; tham số interrupt **không biến Promise thành trình điều khiển một thread nghiệp vụ**.
- Với `ChannelFuture`, không được dùng `cancel(true)` để cố ngắt **EventLoop thread**: EventLoop có thể phục vụ nhiều Channel; ngắt một I/O thread cũng không giải quyết chính xác công việc đang chạy.
- Với `CompletableFuture`, tham số interrupt không có hiệu lực như người dùng thường kỳ vọng khi so với `FutureTask`.

Vì vậy, chọn `false` trong các ví dụ hủy Promise/Netty scheduling như một cách biểu đạt “không yêu cầu ngắt luồng”, **nhưng vẫn phải thiết kế cleanup và bỏ kết quả muộn**.

### 3.2. Ví dụ trạng thái Promise đơn giản

```java
import io.netty.util.concurrent.Promise;
import io.netty.channel.EventLoop;

EventLoop loop = channel.eventLoop();
Promise<String> promise = loop.newPromise();

boolean first = promise.cancel(false);
boolean second = promise.cancel(false);
boolean completed = promise.trySuccess("too late");

System.out.println(first);               // true
System.out.println(second);              // false
System.out.println(completed);           // false
System.out.println(promise.isDone());    // true
System.out.println(promise.isCancelled());// true
System.out.println(promise.isSuccess()); // false
```

Đoạn minh họa này giả định `channel` đã đăng ký vào EventLoop và Promise vừa tạo chưa ở trạng thái terminal/uncancellable. Chỉ **lần chuyển trạng thái terminal thành công đầu tiên** mới được chấp nhận. `trySuccess(...)` trả `false` thay vì ném ngoại lệ khi Promise đã bị hủy.

Nếu dùng `setSuccess(...)`/`setFailure(...)` sau cancellation, implementation Promise thường ném `IllegalStateException` vì cố hoàn thành lại một Future đã kết thúc. Trong code có race timeout/cancel/completion, ưu tiên `trySuccess(...)` hoặc `tryFailure(...)` và kiểm tra kết quả.

## 4. Trạng thái uncancellable: không phải Future nào cũng cho hủy

`Promise.setUncancellable()` cho phép chuyển Promise sang trạng thái **không được cancel** mà **chưa hoàn thành** success/failure. Điều này hữu ích khi một thao tác đã bắt đầu và framework cần bảo vệ bất biến tài nguyên.

```java
Promise<String> promise = eventLoop.newPromise();

boolean protectedState = promise.setUncancellable();
boolean cancelAccepted = promise.cancel(false);
boolean doneBeforeResult = promise.isDone();

promise.trySuccess("completed");
```

Với Promise mới tạo và chưa bị cancel:

| Quan sát | Kết quả mong đợi |
| --- | --- |
| `setUncancellable()` | `true` |
| `cancel(false)` sau đó | `false` |
| `isDone()` trước khi có result | `false` |
| `trySuccess(...)` hoặc `tryFailure(...)` | Vẫn có thể hoàn thành theo kết quả thực tế |

**Uncancellable không có nghĩa task đang chạy nhanh hay sẽ thành công.** Nó chỉ không cho phép chuyển sang cancellation; hoạt động vẫn có thể failed và hoàn tất với `cause()`.

### 4.1. Vì sao Netty có thể cần uncancellable với ChannelPromise?

Một số thao tác I/O có giai đoạn mà framework đã tiếp quản việc xử lý message/socket, thay đổi internal queue hoặc chuyển quyền sở hữu `ByteBuf`. Ở những giai đoạn đó, một Promise có thể được đánh dấu uncancellable để tránh caller hiểu sai rằng có thể “rút” thao tác khỏi pipeline mà không xử lý cleanup.

Ví dụ với outbound write, Netty có thể đã giữ buffer và đang cố gửi; việc đổi Promise thành cancelled theo ý caller có thể xung đột với trách nhiệm release buffer và báo kết quả thực. Do đó **đừng thiết kế API ứng dụng phụ thuộc vào `ChannelFuture.cancel(...)` chắc chắn trả true**.

Kết luận quan trọng: `cancel() == false` **không** chứng minh thao tác đã thành công. Nó có thể đang **chưa hoàn tất nhưng không còn cancellable**. Nếu cần giải phóng kết nối hoặc bỏ kết quả, tiếp tục quan sát Future qua listener và thực hiện cleanup theo loại thao tác.

## 5. Hai cuộc đua: completion và cancellation

Trong hệ thống bất đồng bộ, ít nhất ba sự kiện có thể tới gần nhau:

1. Công việc hoàn thành: `promise.trySuccess(result)` hoặc `tryFailure(cause)`.
2. Người dùng hủy: `promise.cancel(false)`.
3. Đồng hồ deadline hết hạn: timeout callback hủy request hoặc báo failure.

Nếu không có cơ chế phối hợp, bạn có thể gửi response hai lần, dùng một `ByteBuf` đã release hoặc áp dụng một kết quả nghiệp vụ dù request đã hết hạn.

```mermaid
sequenceDiagram
    participant IO as EventLoop / request
    participant JOB as Business task
    participant TIMER as Deadline timer
    participant P as Promise
    IO->>P: Tạo Promise
    JOB-->>P: trySuccess(result)
    TIMER-->>P: cancel(false)
    alt Success thắng cuộc đua
        P-->>IO: isSuccess() = true
        Note over IO: Timer cancel sau đó không đổi kết quả
    else Cancel thắng cuộc đua
        P-->>IO: isCancelled() = true
        Note over IO: trySuccess tới sau trả false
    end
```

**Một Promise chỉ có một trạng thái kết thúc.** Nhưng completion state không tự hoàn tác tác dụng phụ: nếu task đã gửi email hoặc commit DB trước khi `trySuccess()`, dù cancellation thắng cuộc đua hoàn thành Promise, tác dụng phụ đã có thể xảy ra.

### 5.1. Không viết code theo mẫu check-then-act không đồng bộ hóa

```java
// Không đủ để xử lý race giữa hai executor:
if (!promise.isDone()) {
    promise.setSuccess(value);
}
```

Giữa `isDone()` và `setSuccess()`, một thread khác có thể gọi `cancel()`. Nếu Promise đã kết thúc, `setSuccess()` có thể ném lỗi.

Sử dụng thao tác terminal **nguyên tử về mặt trạng thái Future**:

```java
if (!promise.trySuccess(value)) {
    // Request đã cancelled/failed/completed: kết quả đến muộn.
    // Dọn tài nguyên mà value đang sở hữu nếu cần.
}
```

Tương tự, với lỗi:

```java
if (!promise.tryFailure(error)) {
    // Promise đã kết thúc trước đó; không cố hoàn thành lần hai.
}
```

Điều này giải quyết cuộc đua **trạng thái Promise**, nhưng không tự xử lý race với state nghiệp vụ nằm bên ngoài Promise. Hãy chọn **một executor sở hữu state của Channel/request**, hoặc dùng đồng bộ hóa và quy tắc chuyển trạng thái rõ ràng.

### 5.2. Listener có thể chạy khi nào?

Với Netty Future, `addListener(...)` được thông báo khi Future hoàn thành; nếu Future đã hoàn thành trước lúc listener được gắn, listener vẫn được thông báo theo cơ chế executor của Netty.

**Không dựa vào giả định listener luôn chạy inline ngay trong `cancel()`, hoặc luôn chạy ở một thread cụ thể bất kể implementation.** Khi cần cập nhật session state thuộc EventLoop, sử dụng executor tương ứng và thiết kế idempotent cleanup. Không giữ lock dài trong listener và không gọi `sync()` để đợi chính executor đó.

## 6. Hủy ScheduledFuture: trước khi chạy và sau khi chạy

Tác vụ hẹn giờ là loại gần với trực giác “hủy là không chạy” nhất **khi nó còn chờ**.

```java
import java.util.concurrent.ScheduledFuture;
import java.util.concurrent.TimeUnit;

ScheduledFuture<?> reminder = ctx.executor().schedule(
    () -> System.out.println("Deadline reached"),
    10, TimeUnit.SECONDS);

// Khi request hoàn tất sớm:
boolean cancelled = reminder.cancel(false);
```

Nếu reminder còn đang chờ và hủy được, callback không cần chạy nữa. Nhưng nếu thời hạn vừa tới và task đã bắt đầu hoặc đã hoàn tất, `cancel()` không thể **quay ngược những dòng code đã chạy**. Ý nghĩa chính xác của kết quả cancel phụ thuộc implementation và thời điểm đua.

Đặc biệt, một scheduled task được đưa lên `EventLoop` **không được phép làm việc blocking kéo dài**. Nếu timer bắt đầu và gọi một hàm đợi socket hoặc DB đồng bộ, việc gọi `cancel(false)` từ nơi khác không biến hàm đó thành non-blocking.

### 6.1. Hủy Promise không tự hủy ScheduledFuture

Xét:

```java
Promise<String> request = ctx.executor().newPromise();

ScheduledFuture<?> job = ctx.executor().schedule(
    () -> request.trySuccess("done"),
    5, TimeUnit.SECONDS);

// Caller chỉ hủy Promise:
request.cancel(false);
```

Promise `request` có thể chuyển sang cancelled, nhưng `job` vẫn là **một task độc lập** được lập lịch. Sau năm giây, callback vẫn có thể được executor phục vụ rồi gọi `trySuccess`, nhận `false`. Nếu job giữ Channel/context, nó còn giữ reference không cần thiết trong khoảng chờ.

Vì vậy phải liên kết hủy ở cả hai cấp:

```java
if (request.cancel(false)) {
    job.cancel(false);
}
```

Khi kết quả tới trước, cũng nên hủy các timer không còn cần thiết; khi Channel đóng, dọn tất cả handles. Trong kiến trúc có nhiều lời gọi hủy từ các thread khác nhau, nên gom phần cleanup vào một listener/owner của request để tránh quên đường timeout, user cancel hoặc inactive.

### 6.2. Timer không phải deadline tuyệt đối chính xác

`schedule(task, 3, SECONDS)` hẹn callback được thực thi sau delay tương đối, nhưng **không bảo đảm đúng mili-giây** nếu EventLoop bận. Một task timeout đã tới hạn có thể chờ vì callback `channelRead` khác đang chạy lâu. Để giữ ngân sách thời gian nghiệp vụ, nên lưu **deadline dựa trên đồng hồ đơn điệu** và kiểm tra lại tại các điểm quan trọng khi xử lý completion.

Thời gian chờ I/O thật, thời gian xếp hàng và thời gian xử lý ở executor khác nhau; deadline tổng request cần bao trùm mọi pha. Dùng `IdleStateHandler` để biết đọc/ghi idle là hữu ích, nhưng **idle timeout khác với deadline request**, và `IdleStateEvent` tự nó không hủy công việc nghiệp vụ.

## 7. Hủy ChannelFuture: không coi connect/write/bind là tác vụ thuần Java

`ChannelFuture` đại diện kết quả của một thao tác trên Channel. Những thao tác khác nhau có tác động tài nguyên khác nhau:

| Thao tác | Future tiêu biểu | Tại sao hủy không đơn giản? |
| --- | --- | --- |
| `Bootstrap.connect(...)` | Connect `ChannelFuture` | Socket có thể đang đăng ký, đang connect hoặc đã kết nối; có thể cần đóng Channel |
| `ServerBootstrap.bind(...)` | Bind `ChannelFuture` | Server socket có thể đã bind/listen; ngừng server cần `close()` thực sự |
| `channel.writeAndFlush(msg)` | Write `ChannelFuture` | Message có thể đã vào outbound buffer, kernel hoặc đi qua mạng |
| `channel.close()` | Close `ChannelFuture` | Đóng là thao tác cleanup cần hoàn tất; không nên phụ thuộc vào hủy Future đóng |
| `SslHandler.handshakeFuture()` | Future bắt tay TLS | Hủy việc chờ handshake không tự chuyển TLS session sang trạng thái an toàn hay close socket |

Cần phân biệt:

- **Hủy sự quan tâm của caller:** caller không cần response nữa, bỏ qua callback đến muộn.
- **Hủy một tác vụ Netty còn chờ:** nếu Future/task cho phép, phần chưa bắt đầu có thể được ngăn chạy.
- **Dừng tài nguyên đang hoạt động:** đóng Channel, dừng producer, ngừng đọc/ghi hoặc điều phối shutdown theo protocol.
- **Hoàn tác tác dụng phụ từ xa:** thường **không thể thực hiện chỉ bằng cancel()**.

### 7.1. Không “thu hồi” một lần ghi TCP đã bắt đầu

Ví dụ:

```java
ChannelFuture write = channel.writeAndFlush(message);

// Không nên thiết kế logic nghiệp vụ phụ thuộc:
// boolean stoppedNetworkSend = write.cancel(false);
```

Lời gọi `writeAndFlush` đã chuyển quyền sở hữu của message cho pipeline theo hợp đồng Netty khi message được chấp nhận; không được tự `release()` buffer chỉ vì caller muốn hủy. Nếu `ChannelFuture` không cancellable, `cancel(false)` có thể trả false; kể cả khi trạng thái Future đổi sang cancelled, điều đó **không chứng minh kernel/peer chưa từng nhận byte**.

Với TCP stream, byte có thể đã được đóng khung, ghép với byte của lần ghi khác hoặc truyền đi một phần. Không có thao tác chung “rút lại chính xác request X” ở tầng TCP sau khi byte đã đi vào mạng. Muốn hủy request nghiệp vụ, protocol nên có **request ID + lệnh CANCEL**, hoặc server bỏ response khi biết request đã mất giá trị; nhưng cả lệnh CANCEL cũng có thể tới **sau** khi server đã hoàn tất.

### 7.2. Timeout kết nối cần đóng và bỏ qua kết quả đến muộn

Mẫu minh họa:

```java
import io.netty.channel.ChannelFuture;
import io.netty.channel.EventLoopGroup;
import java.util.concurrent.ScheduledFuture;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;

// Giả định bootstrap và group đã được cấu hình/khởi tạo.
AtomicBoolean timedOut = new AtomicBoolean();
ChannelFuture connectFuture = bootstrap.connect(host, port);

ScheduledFuture<?> watchdog = group.next().schedule(() -> {
    if (!connectFuture.isDone()) {
        timedOut.set(true);
        connectFuture.cancel(false);   // Best effort: có thể trả false.
        connectFuture.channel().close(); // Dừng sử dụng Channel này.
    }
}, 3, TimeUnit.SECONDS);

connectFuture.addListener(result -> {
    watchdog.cancel(false);

    if (timedOut.get()) {
        result.channel().close();       // Không dùng kết nối đến muộn.
        return;
    }

    if (!result.isSuccess()) {
        result.channel().close();
        // Báo lỗi connect theo contract của ứng dụng.
        return;
    }

    // Kết nối thành công, nhưng vẫn phải kiểm tra deadline nghiệp vụ
    // nếu yêu cầu giới hạn thời gian nghiêm ngặt.
    // startProtocol(result.channel());
});
```

Đây là **mẫu tập trung vào ý tưởng**, cần thêm chính sách đóng/timeout ở cấp ứng dụng, import cho `Bootstrap` và tránh dùng một `EventLoopGroup` đã shutdown. Callback timeout và completion có thể chạy trên hai EventLoop khác nhau, vì thế `AtomicBoolean` chỉ giải quyết một phần race về cờ. Nếu cần **quyết định deadline có thứ tự chặt chẽ**, đưa cả hai thao tác đổi state về **cùng một executor sở hữu request** và kiểm tra mốc thời gian đơn điệu ở listener.

Kể cả với cách trên, cần nhớ **khả năng cancel connect Future không được bảo đảm ở mọi giai đoạn**. Việc đóng Channel và không sử dụng connection đến muộn là chính sách cleanup rõ ràng hơn. Nếu Netty có `ChannelOption.CONNECT_TIMEOUT_MILLIS` phù hợp, cấu hình nó để giới hạn riêng giai đoạn connect; deadline tổng của ứng dụng vẫn phải được thiết kế độc lập.

## 8. Hủy việc trên executor nghiệp vụ: interrupt và cooperative cancellation

Không nên chạy JDBC blocking, tính toán CPU dài hoặc đợi `Future.get()` bên trong Netty EventLoop. Thường sẽ có **bounded business executor** xử lý phần nặng, rồi trả kết quả bất đồng bộ về Channel.

Khi người dùng hủy request, có thể gọi `java.util.concurrent.Future.cancel(true)` trên handle từ `ExecutorService.submit(...)`; nhưng:

- Nếu task **chưa chạy**, executor có thể ngăn task đó bắt đầu.
- Nếu task **đang chạy**, interrupt chỉ là **tín hiệu**. Code phải kiểm tra interrupted state hoặc lời gọi blocking phải hỗ trợ interrupt thì mới dừng sớm.
- Một lời gọi JDBC/HTTP/native library có thể không phản hồi interrupt đúng lúc hoặc vẫn commit tác dụng phụ.
- Future có thể báo cancelled trong khi một worker tiếp tục xử lý phần code đã bắt đầu.
- Nếu task là một cuộc gọi remote, **cần protocol hủy ở remote** hoặc chấp nhận kết quả đến muộn; interrupt local không phải remote rollback.

### 8.1. Ví dụ cooperative cancellation token

```java
import java.util.concurrent.Future;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.atomic.AtomicBoolean;

// Giả định businessPool là ExecutorService có giới hạn.
AtomicBoolean stopRequested = new AtomicBoolean(false);

Future<?> task = businessPool.submit(() -> {
    for (int i = 0; i < 1000; i++) {
        if (stopRequested.get()
                || Thread.currentThread().isInterrupted()) {
            return; // Hợp tác dừng ở điểm kiểm tra an toàn.
        }
        doOneSmallUnitOfWork(i);
    }
});

// Khi caller không còn cần kết quả:
stopRequested.set(true);
task.cancel(true); // Thử interrupt; không bảo đảm tác vụ đã dừng.
```

Đây là **mẫu khái niệm**, cần định nghĩa `doOneSmallUnitOfWork` và chính sách ngoại lệ/cleanup. Với giao dịch có tác dụng phụ, checkpoint hủy phải được đặt tại điểm mà dừng không vi phạm bất biến. Không đặt hủy giữa một transaction mà không có chiến lược rollback/commit hoặc compensation.

### 8.2. Đừng ngắt EventLoop để hủy một request

`EventLoop` có thể phục vụ hàng nghìn Channel. Một request bị hủy **không** được phép gián tiếp ngắt cả worker I/O thread chỉ để dừng việc xử lý của request đó. Hãy giữ callback EventLoop ngắn, đưa công việc blocking sang executor riêng và triển khai cancellation token/handle cụ thể.

Nếu callback `channelRead` đã chạy trên EventLoop, các callback khác trong cùng EventLoop chờ tới khi nó trả về. Không có `cancel(true)` nào có thể an toàn “giật ngược” một callback blocking của ứng dụng đang giữ I/O thread mà không ảnh hưởng Channel khác.

## 9. Ví dụ hoàn chỉnh: Promise, timeout và lệnh CANCEL trên TCP server

Ví dụ Netty 4.x sau minh họa **hủy một request logic**, không hủy TCP socket:

- Client gửi `FAST\n`, server trả `ACCEPTED FAST\n` và dự kiến tạo `RESULT FAST\n` sau 1 giây.
- Client gửi `SLOW\n`, server trả `ACCEPTED SLOW\n`, nhưng xử lý giả lập mất 6 giây; **deadline 3 giây** sẽ hủy request.
- Client gửi `CANCEL\n` khi có request còn chờ: server thử hủy Promise, hủy scheduled task và trả `CANCELLED\n`.
- Nếu công việc hoàn thành trước yêu cầu hủy: request đã terminal; cancellation không thu hồi kết quả đã có.
- Khi Channel đóng, server hủy các handles còn lại và không gửi response muộn.

Mỗi Channel chỉ có **một request đang chờ** trong demo để dễ thấy ownership. Ví dụ dùng `schedule` làm công việc giả lập, **không** chạy tác vụ blocking trong EventLoop. Trong hệ thống thật, công việc chậm có thể nằm ở bounded business pool; nguyên tắc hủy phải mở rộng sang task thực và tài nguyên downstream.

```mermaid
stateDiagram-v2
    [*] --> IDLE
    IDLE --> PENDING: FAST / SLOW
    PENDING --> DONE: trySuccess thắng
    PENDING --> CANCELLED: cancel(false) thắng
    PENDING --> CANCELLED: deadline đến hạn
    PENDING --> CLOSED: channelInactive
    DONE --> IDLE: callback dọn handles
    CANCELLED --> IDLE: callback dọn handles
    IDLE --> CLOSED: channelInactive
```

### 9.1. Mã Java Netty

```java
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
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import io.netty.util.concurrent.Promise;

import java.nio.charset.StandardCharsets;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.ScheduledFuture;
import java.util.concurrent.TimeUnit;

public final class RequestCancellationServer {
    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup(2);

        try {
            Channel server = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline()
                            .addLast("frame",
                                new LineBasedFrameDecoder(1024))
                            .addLast("decode",
                                new StringDecoder(StandardCharsets.UTF_8))
                            .addLast("encode",
                                new StringEncoder(StandardCharsets.UTF_8))
                            .addLast("request",
                                new RequestHandler());
                    }
                })
                .bind("127.0.0.1", 9097)
                .sync()   // Chỉ chờ ở main thread.
                .channel();

            System.out.println("Listening on 127.0.0.1:9097");
            server.closeFuture().sync();
        } finally {
            workers.shutdownGracefully().sync();
            boss.shutdownGracefully().sync();
        }
    }

    private static final class Job {
        final Promise<String> promise;
        ScheduledFuture<?> work;
        ScheduledFuture<?> timeout;
        String cancelReason = "CANCELLED";

        Job(Promise<String> promise) {
            this.promise = promise;
        }

        void cancelTimers() {
            if (work != null) {
                work.cancel(false);
            }
            if (timeout != null) {
                timeout.cancel(false);
            }
        }
    }

    private static final class RequestHandler
            extends SimpleChannelInboundHandler<String> {
        // State chỉ truy cập từ executor mặc định của child Channel.
        private Job current;

        @Override
        protected void channelRead0(
                ChannelHandlerContext ctx, String command) {
            if ("CANCEL".equals(command)) {
                cancelCurrent(ctx);
            } else if ("FAST".equals(command) || "SLOW".equals(command)) {
                beginRequest(ctx, command);
            } else {
                send(ctx, "ERR expected FAST, SLOW or CANCEL\n");
            }
        }

        private void beginRequest(
                ChannelHandlerContext ctx, String command) {
            if (current != null) {
                send(ctx, "BUSY one request at a time\n");
                return;
            }

            Job job = new Job(ctx.executor().newPromise());
            current = job;
            long workDelay = "SLOW".equals(command) ? 6 : 1;

            try {
                // Chỉ giả lập kết quả tới muộn; không block EventLoop.
                job.work = ctx.executor().schedule(
                    () -> job.promise.trySuccess(
                        "RESULT " + command),
                    workDelay, TimeUnit.SECONDS);

                job.timeout = ctx.executor().schedule(() -> {
                    job.cancelReason = "TIMEOUT";
                    job.promise.cancel(false);
                }, 3, TimeUnit.SECONDS);
            } catch (RejectedExecutionException rejected) {
                job.cancelTimers();
                current = null;
                job.promise.tryFailure(rejected);
                ctx.close();
                return;
            }

            job.promise.addListener(future -> {
                // Bất kể success/cancel/failure, dọn cả hai timers.
                job.cancelTimers();
                if (current == job) {
                    current = null;
                }
                if (!ctx.channel().isActive()) {
                    return; // Không gửi response muộn sau Channel close.
                }

                if (future.isSuccess()) {
                    send(ctx, job.promise.getNow() + "\n");
                } else if (future.isCancelled()) {
                    send(ctx, job.cancelReason + "\n");
                } else {
                    send(ctx, "ERR processing failed\n");
                }
            });

            send(ctx, "ACCEPTED " + command + "\n");
        }

        private void cancelCurrent(ChannelHandlerContext ctx) {
            Job job = current;
            if (job == null) {
                send(ctx, "NO_PENDING\n");
                return;
            }

            job.cancelReason = "CANCELLED";
            if (!job.promise.cancel(false)) {
                // Promise có thể vừa completed hoặc không cho cancel.
                send(ctx, "TOO_LATE\n");
            }
            // Listener dọn job.work và job.timeout khi cancel thắng.
        }

        @Override
        public void channelInactive(ChannelHandlerContext ctx) {
            Job job = current;
            current = null;
            if (job != null) {
                job.cancelReason = "CLOSED";
                job.promise.cancel(false);
                job.cancelTimers();
            }
            ctx.fireChannelInactive();
        }

        @Override
        public void exceptionCaught(
                ChannelHandlerContext ctx, Throwable cause) {
            System.err.println("Channel error: " + cause);
            ctx.close();
        }

        private static void send(
                ChannelHandlerContext ctx, String response) {
            ctx.writeAndFlush(response).addListener(
                ChannelFutureListener.FIRE_EXCEPTION_ON_FAILURE);
        }
    }
}
```

### 9.2. Diễn giải cơ chế hủy

- `Job.promise` là trạng thái completion của request logic. `Job.work` là handle của **task hẹn giờ tạo kết quả**. `Job.timeout` là handle của **task giám sát deadline**. Ba object này có liên hệ về nghiệp vụ nhưng không đồng nhất.
- `job.promise.cancel(false)` có thể thắng cuộc đua completion; listener xử lý trạng thái cancelled và gọi `cancelTimers()` để tránh job/timer còn chờ chạy thêm.
- Task work dùng `trySuccess`, không dùng `setSuccess`, nên nếu Promise đã cancelled thì completion tới sau không ném lỗi do cố hoàn thành hai lần.
- Nếu `FAST` hoàn thành sau 1 giây, listener hủy timer deadline 3 giây. Đối với `SLOW`, deadline 3 giây có thể thắng trước work ở 6 giây, làm response `TIMEOUT`.
- `channelInactive` xử lý cleanup không phụ thuộc client đã gửi `CANCEL` hay chưa. Listener có kiểm tra `isActive` để không phản hồi trên Channel đóng.
- Mọi thao tác với `current`, `Job` và các timer trong demo đều chạy trên **executor mặc định của handler**, thường là worker EventLoop của child Channel; do đó không cần `synchronized` cho state nội bộ này.
- Không gọi `sleep`, `sync` hoặc `await` trong handler. Các lệnh `writeAndFlush` có listener xử lý lỗi thay vì chặn I/O thread.

**Giới hạn của ví dụ:** Timer hoàn thành rất nhanh khi bắt đầu chạy, không minh họa một DB query đã chạy trong pool. Nếu công việc thật đã bắt đầu và có tác dụng phụ, `cancelTimers()` chỉ có thể bỏ phần còn chờ; phải áp dụng cancellation token, timeout ở downstream hoặc bỏ kết quả muộn. Demo chưa có TLS, xác thực, quota lỗi, backpressure theo client chậm hoặc request ID phục vụ nhiều request đồng thời.

### 9.3. Thử nghiệm bằng TCP text client

Chạy server với dependency Netty 4.x phù hợp. Nếu môi trường có `nc`:

```bash
nc 127.0.0.1 9097
FAST
```

Kết quả dự kiến:

```text
ACCEPTED FAST
RESULT FAST
```

Mở một kết nối khác, gửi `SLOW`:

```text
SLOW
ACCEPTED SLOW
TIMEOUT
```

Hoặc gửi `CANCEL` trước khi timer work hoàn thành:

```text
SLOW
CANCEL
ACCEPTED SLOW
CANCELLED
```

Đây là các chuỗi **minh họa** ở những thời điểm thích hợp. Dòng trả lời `ACCEPTED` thường được gửi ngay; kết quả khác phụ thuộc thời gian chạy EventLoop và thứ tự dữ liệu. Nếu lệnh `CANCEL` tới sau completion, server có thể gửi `RESULT` rồi `NO_PENDING`, hoặc trong race rất sát có thể trả `TOO_LATE`. **Không giả định hủy luôn thắng chỉ vì người dùng ấn nút trước khi nhìn thấy response.**

## 10. Cancellation và quyền sở hữu ByteBuf

Đây là một bẫy quan trọng với Netty: cancellation có thể xảy ra **sau khi inbound buffer đã được đọc** và **trước khi task ngoài EventLoop dùng buffer**, hoặc **trong lúc outbound buffer đang được ghi**.

### 10.1. Inbound ByteBuf bị auto-release

`SimpleChannelInboundHandler<ByteBuf>` theo cấu hình mặc định thường tự release reference inbound sau `channelRead0`. Code nguy hiểm:

```java
@Override
protected void channelRead0(
        ChannelHandlerContext ctx, ByteBuf input) {
    ctx.executor().schedule(
        () -> use(input), 1, TimeUnit.SECONDS);
}
```

Khi timer chạy, `input` có thể đã bị release. Việc giữ một `ScheduledFuture` và gọi cancel nếu cần **không sửa được ownership sai**: nếu task chạy sớm hơn hoặc bị cancel muộn, lỗi vẫn xảy ra.

### 10.2. Giữ tham chiếu có cleanup cả khi task không chạy

```java
// Đoạn code minh họa bên trong handler, giả định use(...) chỉ đọc.
// Với đường task bị từ chối, phải release ngay.
ByteBuf retained = input.retainedDuplicate();
try {
    ScheduledFuture<?> task = ctx.executor().schedule(() -> {
        try {
            use(retained);
        } finally {
            retained.release();
        }
    }, 1, TimeUnit.SECONDS);

    // Nếu hủy trước khi Runnable chạy, phần finally bên trong
    // Runnable KHÔNG chạy. Cần một owner/cleanup path riêng.
    // Không được chỉ gọi task.cancel(false) rồi quên retained.
} catch (RejectedExecutionException rejected) {
    retained.release();
    throw rejected;
}
```

**Đoạn trên cố ý nêu vấn đề, chưa phải giải pháp ownership hoàn chỉnh.** Nếu task bị cancel trước khi chạy, `finally` nằm trong Runnable sẽ không được thực thi; retaining buffer mà không giải phóng ở đường cancel gây leak.

Một giải pháp bền hơn là đóng gói state chuyển quyền một lần trong một object có cơ chế **release exactly once**, hoặc sao chép dữ liệu nhỏ/immutable rồi bỏ phụ thuộc vào `ByteBuf` trong tác vụ hẹn giờ.

### 10.3. Mẫu giải phóng đúng một lần ở điểm kết thúc

```java
// Mẫu dành cho buffer chưa được chuyển sang outbound pipeline.
// Tất cả thao tác state/release được tuần tự hóa trên cùng EventLoop.
final class PendingPayload {
    private ByteBuf buffer;

    PendingPayload(ByteBuf buffer) {
        this.buffer = buffer.retain();
    }

    void consume() {
        if (buffer == null) {
            return;
        }
        // Chỉ dùng buffer trong phạm vi hàm này.
        useBuffer(buffer);
        cleanup();
    }

    void cancel() {
        cleanup();
    }

    void cleanup() {
        if (buffer != null) {
            ByteBuf old = buffer;
            buffer = null;
            old.release();
        }
    }

    private void useBuffer(ByteBuf buf) {
        // Application-specific: chỉ đọc, không chuyển ownership.
        System.out.println(buf.readableBytes());
    }
}
```

Ví dụ này giả định các phương thức chạy tuần tự trên **cùng executor**, `useBuffer` không ném ngoại lệ hoặc caller dùng `try/finally` để gọi `cleanup()`. Nếu nhiều thread gọi `cancel()/consume()` đồng thời, mã mẫu **không thread-safe**; phải serialize qua EventLoop hoặc dùng một state machine nguyên tử có ownership rõ. Nếu buffer đã đưa vào outbound pipeline, **không tự release lại** reference mà Netty đang sở hữu.

Đối với message đơn giản, ưu tiên trích nội dung thành một object bất biến rồi đưa vào job. Việc đó giảm phức tạp ở cả đường cancel, timeout và Channel đóng.

## 11. Hủy Future không thay thế backpressure và bảo vệ tài nguyên

Một ứng dụng có hàng nghìn Channel và mỗi Channel tạo nhiều Future có thể tích lũy:

- Task chờ trong EventLoop queue hoặc business executor.
- ScheduledFuture đang chờ deadline.
- Closure giữ Channel, buffer, request context và các reference khác.
- Outbound write buffer nếu peer đọc chậm.
- Tác vụ downstream dù caller đã cancel.

Nếu cứ tạo task rồi “hủy khi quá tải”, tài nguyên có thể đã tăng lên trước khi cancellation diễn ra. Thiết kế đúng cần **kiểm soát số lượng việc từ đầu**.

| Nguồn tải | Dấu hiệu | Cơ chế cần có |
| --- | --- | --- |
| Quá nhiều request đang chạy | Inflight vượt giới hạn, latency tăng | Quota theo Channel/user, bounded queue, từ chối sớm |
| Timer không hủy | Số scheduled task và closure tăng | Giữ handles; hủy ở success/failure/cancel/close |
| Business pool quá tải | Reject, queue dài, deadline trễ | Bounded executor, circuit breaker, load shedding |
| Peer đọc chậm | `isWritable() == false`, write buffer tăng | Backpressure và `channelWritabilityChanged` |
| Request đã cancel nhưng vẫn ghi response | Kết quả đến muộn, duplicate message | State machine, kiểm tra terminal/request ID trước write |
| Tác vụ đã chạy vẫn giữ buffer | Direct memory tăng dù Future canceled | Cooperative cancellation, exactly-once cleanup |
| EventLoop bị chặn | Timeout và hủy bị xử lý trễ | Callback ngắn; offload công việc blocking |

**`isWritable()` là tín hiệu outbound, không phải phép đo số lượng Future có thể hủy.** Nếu đã có nhiều kết quả đang chờ ghi, cần kiểm soát cả write buffer và business queue. Tạm ngừng đọc bằng `setAutoRead(false)` có thể là một phần của flow control, nhưng phải có cơ chế bật lại và phối hợp với những handler khác.

## 12. Lập chính sách timeout, cancel và kết quả tới muộn

Hãy tách ba quyết định:

1. **Caller không còn quan tâm:** không tiếp tục chờ Future, có thể hủy state của request.
2. **Công việc có thể dừng:** hủy timer chưa chạy, báo cancellation token, hủy task executor, gửi cancel command qua giao thức nếu được hỗ trợ.
3. **Tác dụng phụ đã xảy ra:** quyết định giữ, bù trừ (*compensation*), xác nhận hay idempotent retry; không giả định cancel rollback được.

Ví dụ nghiệp vụ **thanh toán**: nếu Future timeout sau khi hệ thống gửi lệnh debit, hủy local Future không cho phép kết luận “chưa bị trừ tiền”. Cần **idempotency key**, trạng thái giao dịch ở phía xử lý và truy vấn/đối soát để xác định kết quả thật.

Ví dụ **ghi log/audit**: nếu client disconnect, một số công việc audit đã bắt đầu có thể phải hoàn thành độc lập với request để bảo đảm truy vết; cancellation chỉ nên ngừng việc không còn cần, không tự động xóa công việc bắt buộc.

Ví dụ **truy vấn read-only**: nếu client đã hủy, có thể bỏ kết quả, thử hủy truy vấn ở driver/database và giải phóng buffer; nhưng tác vụ remote có thể vẫn chạy đến khi timeout hoặc driver hỗ trợ abort.

### 12.1. Idempotency và request ID

Nếu giao thức TCP cho phép nhiều request trên một kết nối, hãy gắn **request ID** để xác định chính xác mục tiêu hủy:

```text
REQUEST 42 GET_REPORT
REQUEST 43 GET_REPORT
CANCEL 42
RESULT 43 ...
CANCEL_ACK 42 ...
```

Lệnh `CANCEL 42` chỉ có ý nghĩa khi server có bảng inflight theo request ID, quyền được phép hủy, policy cho kết quả đã hoàn tất và cơ chế chống xử lý trùng. TCP giữ thứ tự byte gửi từ một hướng, nhưng completion nghiệp vụ của nhiều request có thể **khác thứ tự bắt đầu**. Một kênh TCP bị đóng cũng không chứng minh mọi tác vụ downstream theo kênh đó đã dừng.

### 12.2. Đối xử với CancellationException

`CancellationException` là tình trạng terminal của Future. Không nên log nó như lỗi server bất thường cho mỗi request do người dùng chủ động hủy; hãy phân loại:

```java
promise.addListener(future -> {
    if (future.isCancelled()) {
        metricsCancellationRequested();
    } else if (future.isSuccess()) {
        metricsCompleted();
    } else {
        metricsFailed(future.cause());
    }
});
```

Đoạn trích giả định các hàm metrics do ứng dụng định nghĩa. Một lần cancel **không** chứng minh worker đã dừng, vì thế nên tách metric `requests_cancelled` với `workers_stopped_cooperatively` hoặc `late_results_dropped`. Giữ metric label có cardinality thấp; không dùng raw request ID/token làm label.

## 13. Kiểm thử cancellation bằng EmbeddedChannel

`EmbeddedChannel` cho phép kiểm thử handler, Future và pending tasks mà không cần socket thật. Với server demo, bạn có thể tách `RequestHandler` thành class package-private để unit test.

### 13.1. Test hủy trước khi task chạy

Tạo pipeline với `StringEncoder` và handler, gửi `"SLOW"` rồi `"CANCEL"` trong cùng `EmbeddedChannel`. Do `SLOW` chỉ lên lịch task sáu giây sau, cancel sẽ xử lý request trước khi scheduled work chạy.

Khung kiểm tra:

```java
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.string.StringEncoder;
import java.nio.charset.StandardCharsets;

// Trong cùng package/test có quyền truy cập RequestHandler.
EmbeddedChannel channel = new EmbeddedChannel(
    new StringEncoder(StandardCharsets.UTF_8),
    new RequestHandler()
);

try {
    channel.writeInbound("SLOW");
    channel.writeInbound("CANCEL");
    channel.runPendingTasks();

    // Đọc outbound ByteBuf và assert:
    // "ACCEPTED SLOW\n", rồi "CANCELLED\n".
    // Giải phóng mỗi ByteBuf trả về bởi readOutbound().
} finally {
    channel.finishAndReleaseAll();
}
```

**Đây là khung minh họa, không phải test độc lập có thể copy chạy** vì `RequestHandler` trong ví dụ server là private nested class, cần tách/đổi phạm vi truy cập và bổ sung assertion. Không dùng `Thread.sleep(6000)` trong unit test để “đợi” task đã bị hủy; thay vào đó kiểm tra scheduled/pending tasks theo API của EmbeddedChannel tương ứng phiên bản Netty.

### 13.2. Test trạng thái Promise

Ví dụ đơn giản không cần TCP:

```java
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.util.concurrent.Promise;

public final class PromiseCancellationTest {
    public static void main(String[] args) {
        EmbeddedChannel channel = new EmbeddedChannel();

        try {
            Promise<String> promise = channel.eventLoop().newPromise();

            if (!promise.cancel(false)) {
                throw new AssertionError("First cancel should succeed");
            }
            if (!promise.isDone() || !promise.isCancelled()) {
                throw new AssertionError("Not in cancelled state");
            }
            if (promise.trySuccess("late result")) {
                throw new AssertionError("Cancelled promise completed twice");
            }
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
```

Bài test này chỉ chứng minh **trạng thái Promise**, không chứng minh hủy một task đang chạy hay thu hồi một lần write TCP.

### 13.3. Test công việc đã bắt đầu

Với business executor riêng, tạo một task có checkpoint và đồng bộ hóa test bằng latch (không dùng busy loop) để biết chắc task đã bước vào một đoạn code. Sau khi task bắt đầu, gọi cancel và xác nhận:

- Future có thể chuyển sang cancelled theo implementation.
- Task có thể chưa dừng ngay hoặc thậm chí có thể đã tạo tác dụng phụ.
- Chỉ sau khi task hợp tác với cancellation token/interrupt hoặc callback hoàn tất mới có thể xác nhận nó thực sự dừng.
- Kết quả tới muộn không được viết lên Channel đã đóng/cancel.
- Buffer tạo bởi kết quả muộn vẫn được giải phóng.

Đây là **integration/concurrency test**, không nên coi kết quả của một `EmbeddedChannel` chạy trên một executor đơn luồng là bằng chứng cho mọi cuộc đua cross-thread.

## 14. Chẩn đoán và giám sát thực tế

| Triệu chứng | Nguyên nhân có thể | Bằng chứng nên thu thập |
| --- | --- | --- |
| `cancel(false)` trả false | Future đã terminal hoặc uncancellable | `isDone`, `isSuccess`, `isCancelled`, `cause` và state thao tác |
| Future cancelled nhưng DB vẫn xử lý | Promise chỉ ghi nhận cancellation, không truyền tín hiệu dừng | Driver cancel support, interrupt handling, query execution logs |
| Hết timeout nhưng vẫn thấy kết quả | Completion đã thắng hoặc callback timeout đến trễ | Deadline timestamp, thứ tự trySuccess/cancel, EventLoop lag |
| Channel đóng rồi vẫn còn task | Chưa hủy timer/queue hoặc business work không hợp tác | Pending tasks, executor queue, Channel lifecycle logs |
| Kết quả sau cancel vẫn được gửi | Completion callback không kiểm tra request terminal | Request ID/state machine, listener path |
| Direct memory tăng | Buffer retain nhưng không release trên cancel/reject | Resource leak detector, cancellation cleanup trace |
| CPU cao vì nhiều timer cancel | Tạo quá nhiều scheduled tasks, cleanup không đầy đủ | Số timer tạo/hủy, task queue size, scheduling latency |
| Write Future bị cancel nhưng peer vẫn nhận byte | I/O đã được enqueue/flush/truyền | Socket-level tracing, application ACK, response sequence |
| `cancel(true)` không dừng worker | Task không hỗ trợ interrupt hoặc Future implementation bỏ qua flag | Thread dump, stack trace, checkpoint logs |

Một số chỉ số hữu ích: tỉ lệ cancel requested/accepted, timeout count, số kết quả đến muộn bị bỏ, số worker còn chạy sau cancel, request completion latency, event-loop lag, pending tasks, retained buffer lifetime và outbound writability. Đừng dùng mỗi `isCancelled()` làm số đo “đã tiết kiệm được bao nhiêu CPU hoặc I/O”.

## 15. Những ngộ nhận cần tránh

| Ngộ nhận | Cách hiểu đúng |
| --- | --- |
| “`cancel(true)` luôn dừng tác vụ” | Interrupt là cơ chế phụ thuộc implementation và sự hợp tác của task |
| “Hủy Promise tương đương hủy công việc thật” | Promise quản lý trạng thái kết quả; task cần handle/cancellation riêng |
| “`cancel(false) == true` nghĩa là TCP chưa gửi byte” | Không thể suy ra trạng thái socket/kernel/peer từ trạng thái Future |
| “`cancel(false) == false` nghĩa là thao tác đã thành công” | Future có thể failed, done hoặc **uncancellable nhưng chưa hoàn thành** |
| “`isDone()` là thành công” | Done gồm success, failure và cancellation |
| “Sau cancel vẫn có thể `setSuccess()` để bù kết quả” | Promise đã terminal không thể hoàn thành lần hai |
| “Dùng `isDone` rồi `setSuccess` là không có race” | Check-then-act không nguyên tử giữa nhiều thread |
| “Hủy timer luôn ngăn callback đang chạy” | Hủy không hoàn tác code đã thực thi; tác vụ chạy dài cần chính sách riêng |
| “Hủy connect Future đủ để giải phóng socket” | Cần close/cleanup Channel theo vòng đời và xử lý kết quả tới muộn |
| “Hủy write Future sẽ rollback dữ liệu đã gửi” | Outbound byte có thể đã được Netty/kernel/peer xử lý |
| “`Channel.isWritable()` cho biết một request có thể cancel” | Writability là tín hiệu flow control outbound |
| “Client disconnect thì tất cả query DB tự dừng” | Tác vụ downstream cần cancellation/deadline riêng |
| “Channel đóng thì Netty release mọi buffer tôi đang giữ” | Application-owned `ByteBuf` cần release trên mọi nhánh |
| “Cứ dùng sleep chờ cancel hoàn tất trong EventLoop” | Chặn EventLoop làm chậm cả I/O, timeout và cleanup |

## 16. Bài tập thực hành

**Bài 1 — Promise terminal state.** Tạo `Promise<String>`, gọi `cancel(false)` trước `trySuccess`. Ghi lại `isDone`, `isCancelled`, `isSuccess` và kết quả `trySuccess`. Lặp lại khi `trySuccess` thắng trước.

**Bài 2 — Uncancellable.** Gọi `setUncancellable()` trước khi `cancel(false)`. Giải thích vì sao `cancel` thất bại dù `isDone() == false`. Sau đó hoàn thành Promise bằng `trySuccess` hoặc `tryFailure`.

**Bài 3 — Hủy timer.** Tạo `ScheduledFuture` delay 5 giây, hủy trước khi nó chạy và kiểm tra callback không được thực thi. So sánh với trường hợp callback đã chạy một phần; vì sao hủy không undo side effects?

**Bài 4 — Cancel request logic.** Chạy `RequestCancellationServer`, gửi `SLOW` rồi `CANCEL`. Xác nhận kết nối TCP vẫn active, phản hồi là `CANCELLED`, và có thể gửi `FAST` trên **cùng kết nối** sau đó.

**Bài 5 — Deadline.** Gửi `SLOW` nhưng không gửi `CANCEL`. Xác nhận server trả `TIMEOUT` mà không đợi đủ 6 giây. Giải thích vì sao timer đã hủy vẫn có thể cần cleanup resource nếu một worker thật đã bắt đầu.

**Bài 6 — Connect cancellation.** Viết client dùng `Bootstrap.connect` với timeout. Hãy thử gọi `connectFuture.cancel(false)` khi connect còn pending, log kết quả, bảo đảm mọi đường timeout/failure/late-success đóng Channel cần thiết. Không giả định cancellation luôn thành công.

**Bài 7 — Business executor.** Dùng bounded `ExecutorService` cho một tác vụ mô phỏng đọc dữ liệu blocking có khả năng kiểm tra interrupted flag. So sánh `task.cancel(false)`, `task.cancel(true)` và cancellation token, nêu trạng thái completion khác với việc worker thực sự dừng.

**Bài 8 — ByteBuf retention.** Thiết kế một scheduled task dùng `ByteBuf` được `retain()`. Kiểm thử ba đường: task chạy, task bị cancel trước khi chạy, executor từ chối task. Chứng minh mỗi đường release reference đúng một lần.

**Bài 9 — Kết quả tới muộn.** Cho business task hoàn thành **sau** khi Channel đóng. Kiểm tra không có `writeAndFlush` vào Channel cũ và kết quả/buffer đã được dọn. Tạo race có kiểm soát bằng latch, tránh phụ thuộc vào sleep.

**Bài 10 — Giao thức CANCEL.** Thiết kế protocol có request ID và command hủy. Phân biệt `CANCEL_ACK` nghĩa là server *đã nhận yêu cầu hủy* với `CANCELLED_FINAL` nghĩa là công việc thật đã dừng; nêu chính sách nếu kết quả đã commit trước khi cancel tới.

### Câu hỏi tự kiểm tra

1. `Promise.cancel(false)` tác động tới trạng thái gì?
2. `isDone()` có đồng nghĩa `isSuccess()` không?
3. Vì sao `cancel(false) == false` không chứng minh thao tác đã hoàn tất?
4. `setUncancellable()` khác `setSuccess()` như thế nào?
5. Vì sao cần `trySuccess(...)` khi completion cạnh tranh với cancellation?
6. Hủy một Netty Promise có tự động hủy `ScheduledFuture` đã được đặt lịch không?
7. `cancel(true)` có bảo đảm ngắt một callback đang chạy trên Netty EventLoop không?
8. Khi một lần `writeAndFlush` đã bắt đầu, có thể dùng cancel để “thu hồi” byte đã gửi không?
9. Vì sao nên đóng Channel sau timeout connect thay vì chỉ tin kết quả hủy Future?
10. Ai release một `ByteBuf` đã được `retain()` nếu task bị cancel trước khi chạy?
11. Nếu client đóng kết nối trong khi query DB đang chạy, cần những bước cleanup nào?
12. Một response tới sau deadline có còn được gửi không? Ai quyết định?
13. `IdleStateEvent`, deadline request và cancellation token khác nhau ở điểm nào?
14. Trong hệ thống thanh toán, tại sao cancel Future không chứng minh giao dịch đã rollback?

**Kết luận kỹ thuật:** `cancel()` giải quyết **trạng thái completion** và trong một số trường hợp có thể ngăn **công việc chưa bắt đầu**. Nhưng khi I/O, callback hoặc tác vụ nghiệp vụ đã chạy, hủy không có quyền năng chung để interrupt, thu hồi byte, undo tác dụng phụ hay release tài nguyên. Thiết kế Netty an toàn cần **Future/Promise terminal state + task handles/cancellation token + deadline + Channel lifecycle + ByteBuf ownership**, với những cuộc đua được xử lý bằng `trySuccess/tryFailure`, listener và một owner rõ ràng cho mỗi request.

## Tài liệu tham khảo

- [Netty 4.x — User Guide](https://netty.io/wiki/user-guide-for-4.x.html)
- [Netty 4.1 API — Future](https://netty.io/4.1/api/io/netty/util/concurrent/Future.html)
- [Netty 4.1 API — Promise](https://netty.io/4.1/api/io/netty/util/concurrent/Promise.html)
- [Netty 4.1 API — DefaultPromise](https://netty.io/4.1/api/io/netty/util/concurrent/DefaultPromise.html)
- [Netty 4.1 API — ChannelFuture](https://netty.io/4.1/api/io/netty/channel/ChannelFuture.html)
- [Netty 4.1 API — ChannelPromise](https://netty.io/4.1/api/io/netty/channel/ChannelPromise.html)
- [Netty 4.1 API — ScheduledFuture](https://netty.io/4.1/api/io/netty/util/concurrent/ScheduledFuture.html)
- [Netty 4.1 API — EmbeddedChannel](https://netty.io/4.1/api/io/netty/channel/embedded/EmbeddedChannel.html)
- [Java SE 21 — Future](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/Future.html)
- [Java SE 21 — CompletableFuture](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/CompletableFuture.html)
- [Netty — Reference Counted Objects](https://netty.io/wiki/reference-counted-objects.html)
