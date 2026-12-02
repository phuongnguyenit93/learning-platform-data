# Phân biệt retry kết nối với retry yêu cầu nghiệp vụ

Trong mô-đun **RUNTIME_NETWORK_ENGINE_NETTY**, client/server dùng Netty để truyền dữ liệu bất đồng bộ qua `Channel`, `EventLoop` và pipeline handler. Khi mạng chập chờn, có hai việc dễ bị gọi chung là “retry”: **kết nối lại để khôi phục đường truyền** và **gửi lại yêu cầu để đạt kết quả nghiệp vụ**. Chúng tác động lên hai loại trạng thái khác nhau, có điều kiện an toàn khác nhau và cần được thiết kế thành hai chính sách độc lập.

Ví dụ, một client gửi yêu cầu **tạo đơn hàng** qua TCP. Sau khi `writeAndFlush()` báo thành công, kết nối bị đóng trước khi client nhận phản hồi. Kết nối lại giúp client có `Channel` mới; thao tác đó **không chứng minh** đơn hàng trước đã được tạo hay chưa. Gửi lại yêu cầu có thể tạo hai đơn hàng nếu server không có cơ chế chống trùng.

## 1. Kết quả cần đạt

Sau bài học, bạn có thể:

- Phân biệt trạng thái kết nối (transport) và trạng thái thực thi thao tác (business operation).
- Quyết định khi nào chỉ reconnect, khi nào retry yêu cầu và khi nào phải truy vấn trạng thái hoặc chuyển sang xử lý thủ công.
- Thiết kế reconnect bất đồng bộ bằng `EventLoop.schedule(...)`, giới hạn backoff và jitter; tránh tạo đồng thời nhiều lần connect.
- Áp dụng `requestId`, idempotency key, deadline và cơ chế lưu kết quả chống trùng để retry nghiệp vụ an toàn.
- Kiểm tra các tình huống mất kết nối, timeout, phản hồi chậm, backpressure và shutdown trong hệ thống Netty.

## 2. Hai tầng có trách nhiệm khác nhau

| Khía cạnh | Retry kết nối (reconnect) | Retry yêu cầu nghiệp vụ (request retry) |
| --- | --- | --- |
| Mục tiêu | Có lại kênh truyền có thể sử dụng | Nhận được kết quả cho một thao tác logic |
| Đối tượng | `Bootstrap.connect(...)`, `Channel`, TLS/khởi tạo phiên | Lệnh nghiệp vụ và mã định danh yêu cầu |
| Tín hiệu kích hoạt | Connect thất bại, `closeFuture` hoàn tất, channel mất kết nối | Timeout phản hồi, lỗi tạm thời, mã lỗi cho phép thử lại |
| Điều kiện thành công | Channel đã kết nối **và** hoàn tất các bước sẵn sàng cần thiết | Có phản hồi/biên nhận xác nhận kết quả nghiệp vụ |
| Trạng thái cần giữ | Địa chỉ đích, lần connect thất bại, kênh hiện tại, timer | `requestId`, payload, deadline, số lần gửi, trạng thái trả lời |
| Rủi ro chính | Vòng kết nối liên tục, bão kết nối, tiêu thụ tài nguyên | Thực hiện trùng, tính tiền hai lần, ghi dữ liệu hai lần |
| Cơ chế bảo vệ | Single-flight connect, exponential backoff + jitter, giới hạn tài nguyên | Idempotency/deduplication, phân loại lỗi, retry budget, deadline |
| Ý nghĩa khi thành công | Có thể trao đổi thông điệp mới | Thao tác logic đã đạt kết quả được xác nhận |

**Quy tắc cốt lõi:** thành công của `ChannelFuture` khi `connect` nghĩa là kết nối transport đã được thiết lập. Thành công của `ChannelFuture` từ `writeAndFlush` chỉ cho biết thao tác ghi outbound được Netty hoàn tất theo ngữ nghĩa của pipeline/transport; nó **không đồng nghĩa** server đã xử lý và commit lệnh nghiệp vụ.

Nếu giao thức yêu cầu TLS, xác thực, thương lượng phiên hoặc đăng ký subscription, cần phân biệt:

1. **TCP_CONNECTED:** connect thành công nhưng còn khởi tạo giao thức.
2. **APP_READY:** TLS handshake, xác thực và các bước bắt buộc đã xong; mới cho phép gửi nghiệp vụ.
3. **BUSINESS_CONFIRMED:** đã nhận phản hồi/ACK nghiệp vụ tương ứng với `requestId`, hoặc tra cứu trạng thái và xác minh kết quả.

Có thể có `APP_READY` mà chưa có bất kỳ `BUSINESS_CONFIRMED` nào. Mất `APP_READY` không tự động làm thay đổi kết quả nghiệp vụ đã commit ở phía server.

## 3. Vì sao mất kết nối không cho biết lệnh đã chạy hay chưa?

Xem chuỗi sự kiện dưới đây. Cùng một biểu hiện “timeout” ở client có thể tương ứng với hai lịch sử khác nhau: server chưa nhận lệnh, hoặc server đã commit nhưng phản hồi bị thất lạc.

~~~mermaid
sequenceDiagram
    participant C as Netty client
    participant N as Mạng / Channel
    participant S as Server nghiệp vụ
    C->>N: Request(id=R42, tạo đơn)
    N->>S: Chuyển request R42
    S->>S: Kiểm tra idempotency, commit đơn
    S-->>N: Response(R42, đã tạo)
    Note over N,C: Mạng đứt trước khi response đến client
    N--xC: Channel đóng / request timeout
    C->>N: Reconnect (Channel mới)
    Note over C: Kết quả R42 vẫn CHƯA BIẾT
    C->>S: Retry R42 nếu có bảo đảm an toàn
    S-->>C: Trả lại kết quả đã lưu của R42
~~~

Phân biệt ba khái niệm thường bị lẫn:

- **Ghi thành công:** Netty đã hoàn thành `ChannelPromise` của outbound write. Điều đó không xác nhận việc xử lý ứng dụng ở peer.
- **Đã gửi nhưng không có ACK:** lệnh đang ở trạng thái **không chắc chắn** (ambiguous outcome). Không được suy ra “chưa chạy”.
- **ACK nghiệp vụ:** server xác nhận lệnh theo giao thức và hợp đồng cụ thể. ACK “đã nhận vào hàng đợi” vẫn khác ACK “đã commit”; phải biết chính xác cấp độ xác nhận.

Với các nghiệp vụ có tác dụng phụ, trạng thái “không chắc chắn” thường cần **tra cứu kết quả theo mã yêu cầu** hoặc **retry với idempotency key đã được server bảo vệ**. Nếu server không hỗ trợ một trong hai, không thể tự khẳng định việc gửi lại là an toàn.

## 4. Chính sách reconnect ở tầng Netty

Một client có thể quản lý các trạng thái: `DISCONNECTED → CONNECTING → INITIALIZING → READY → DISCONNECTED`; có thêm `STOPPED` khi ứng dụng chủ động dừng. Backoff là một khoảng chờ khi chuyển từ thất bại hoặc kết nối bị đóng sang lần `CONNECTING` tiếp theo.

### 4.1. Quy tắc vận hành

1. Tại một thời điểm, mỗi đích logic chỉ có **một** lần connect hoặc lịch reconnect đang chờ (single-flight). Sự kiện `channelInactive`, `closeFuture` và lỗi connect có thể cùng biểu hiện một sự cố; chọn một nơi điều phối để không lên lịch trùng.
2. Dùng **exponential backoff có jitter**. Ví dụ ngưỡng chờ tối đa 30 giây, mức cơ sở 1 giây: `cap = min(30s, 1s × 2^(n-1))` và chọn ngẫu nhiên `delay ∈ [0, cap]`. Khi đạt `READY` ổn định mới đặt lại bộ đếm thất bại.
3. Dùng `EventLoop.schedule(...)` hoặc scheduler phi chặn; **không** gọi `Thread.sleep()`, `Future.sync()` hay thực hiện I/O chặn bên trong EventLoop.
4. Cấu hình `ChannelOption.CONNECT_TIMEOUT_MILLIS` để tránh một lần connect treo quá lâu; timeout của connect **khác** timeout chờ phản hồi nghiệp vụ.
5. Kênh mới cần pipeline handler, codec, TLS, xác thực và khởi tạo phiên theo hợp đồng ứng dụng. Chỉ sau khi hoàn tất mới báo `READY`.
6. Khi dừng chủ động, hủy timer, ngăn connect tiếp theo, đóng channel và giải phóng `EventLoopGroup` theo vòng đời của ứng dụng. Tránh retry vô hạn khi service đang shutdown.
7. Giới hạn kết nối, bộ đệm và số thông điệp chờ. Việc mạng mất lâu không được làm hàng đợi tăng không giới hạn.

### 4.2. Mẫu điều phối reconnect bất đồng bộ

Ví dụ Java/Netty sau tập trung vào **tầng kết nối**. `Bootstrap` phải được cấu hình sẵn với `group(...)`, `channel(...)`, `handler(...)` và connect timeout. Toàn bộ trạng thái mutable nằm trên một `controlLoop`. Ở ví dụ này, `markReady(...)` được gọi từ handler khi TLS/xác thực/khởi tạo phiên đã hoàn tất; TCP connect thành công chưa được coi là ứng dụng sẵn sàng.

~~~java
import io.netty.bootstrap.Bootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFuture;
import io.netty.channel.EventLoop;
import java.net.SocketAddress;
import java.util.concurrent.ScheduledFuture;
import java.util.concurrent.ThreadLocalRandom;
import java.util.concurrent.TimeUnit;

public final class ReconnectingTransport {
    private final Bootstrap bootstrap;    // Đã cấu hình group/channel/handler
    private final EventLoop controlLoop;   // Cùng nhóm event loop với Bootstrap
    private final SocketAddress remote;
    private ScheduledFuture<?> timer;
    private Channel current;
    private boolean connecting;
    private boolean stopped;
    private int failures;

    public ReconnectingTransport(
            Bootstrap bootstrap, EventLoop controlLoop, SocketAddress remote) {
        this.bootstrap = bootstrap;
        this.controlLoop = controlLoop;
        this.remote = remote;
    }

    public void start() {
        controlLoop.execute(() -> scheduleConnect(0));
    }

    private void scheduleConnect(long delayMs) {
        // Các biến bên dưới chỉ được đọc/ghi trên controlLoop.
        if (stopped || connecting || current != null || timer != null) return;
        timer = controlLoop.schedule(() -> {
            timer = null;
            if (stopped || connecting || current != null) return;
            connecting = true;

            bootstrap.connect(remote).addListener((ChannelFuture f) ->
                controlLoop.execute(() -> {
                    connecting = false;
                    if (stopped) {
                        if (f.isSuccess()) f.channel().close();
                        return;
                    }
                    if (!f.isSuccess()) {
                        failures++;
                        scheduleConnect(backoffMillis(failures));
                        return;
                    }

                    current = f.channel(); // TCP connected; CHƯA chắc APP_READY
                    Channel opened = current;
                    opened.closeFuture().addListener(ignored ->
                        controlLoop.execute(() -> {
                            if (current != opened) return;
                            current = null;
                            failures++;
                            scheduleConnect(backoffMillis(failures));
                        }));
                }));
        }, delayMs, TimeUnit.MILLISECONDS);
    }

    // Handler gọi khi TLS, auth và khởi tạo phiên đã thành công.
    public void markReady(Channel readyChannel) {
        controlLoop.execute(() -> {
            if (!stopped && current == readyChannel && readyChannel.isActive()) {
                failures = 0;
                // Phát tín hiệu APP_READY cho tầng quản lý request tại đây.
            }
        });
    }

    private static long backoffMillis(int failures) {
        int exponent = Math.min(Math.max(failures - 1, 0), 5);
        long capMs = Math.min(30_000L, 1_000L << exponent);
        return ThreadLocalRandom.current().nextLong(capMs + 1);
    }

    public void stop() {
        controlLoop.execute(() -> {
            stopped = true;
            if (timer != null) {
                timer.cancel(false);
                timer = null;
            }
            if (current != null) current.close();
        });
    }
}
~~~

Đoạn mã minh họa cách **serialize** thao tác điều phối và lập lịch một lần duy nhất; ứng dụng thực tế cần chính sách thêm cho lỗi TLS/xác thực vĩnh viễn, giới hạn thời gian khởi tạo phiên, quản lý lifecycle của `EventLoopGroup` và thông báo trạng thái `APP_READY` tới bộ quản lý request. Nếu handshake hoặc auth thất bại, handler phải xử lý và đóng kênh, hoặc báo một lỗi không nên retry (chẳng hạn chứng chỉ không hợp lệ). Đừng coi mọi lỗi TLS hoặc sai credential là lỗi mạng tạm thời.

**Không dùng reconnect để replay hàng đợi lệnh.** Có thể giữ một hàng đợi outbound chờ kết nối sẵn sàng, nhưng phải có giới hạn số phần tử, tổng byte và deadline. Với yêu cầu đã gửi qua kênh cũ, việc quyết định gửi lại thuộc về chính sách nghiệp vụ bên dưới.

## 5. Chính sách retry yêu cầu nghiệp vụ

Đơn vị retry là **một thao tác logic**, có định danh ổn định qua các lần gửi: `requestId = R42`, cùng ý định nghiệp vụ và payload tương ứng. Mỗi lần gửi trên mạng có thể có `attempt = 1, 2, 3` nhưng vẫn phải liên kết với cùng `requestId`.

### 5.1. Phân loại lỗi trước khi retry

| Tình huống | Nên làm gì? | Lý do |
| --- | --- | --- |
| Chưa kết nối được TCP | Reconnect theo chính sách; request mới chờ có giới hạn hoặc fail fast | Chưa có đường truyền, chưa tự suy ra yêu cầu nào được xử lý |
| Channel mất sau khi gửi, chưa có ACK nghiệp vụ | Đánh dấu kết quả **unknown**; tra cứu trạng thái hoặc retry an toàn bằng idempotency key | Server có thể đã commit |
| Server báo quá tải/tạm thời không sẵn sàng (ví dụ 429, 503 theo giao thức HTTP) | Retry có backoff, deadline; tôn trọng `Retry-After` nếu có | Có thể hồi phục sau một khoảng chờ |
| Lỗi validation, payload sai, điều kiện nghiệp vụ không thỏa | Trả lỗi cho caller, sửa dữ liệu trước khi thử lại | Gửi lại cùng dữ liệu thường vẫn thất bại |
| Lỗi credential/certificate/authorization cố định | Xử lý cấu hình hoặc luồng làm mới credential hợp lệ | Reconnect liên tục không sửa lỗi gốc |
| Mã lỗi xung đột nghiệp vụ (ví dụ 409) | Áp dụng hợp đồng API: đọc trạng thái, hòa giải hoặc từ chối | Không thể mặc định mọi xung đột là tạm thời |
| Caller đã hủy hoặc quá deadline | Dừng lịch thử lại, giải phóng state và pending promise | Kết quả đến muộn có thể không còn hữu ích |

Các mã HTTP chỉ là **ví dụ phân loại**. Nếu ứng dụng dùng giao thức nhị phân tùy chỉnh trên TCP/UDP, cần định nghĩa mã lỗi tương đương, ACK và hợp đồng retry ngay trong protocol.

### 5.2. Phân biệt ba loại an toàn của thao tác

- **Đọc không gây tác dụng phụ:** thường có thể retry, miễn là hợp đồng cho phép và caller chấp nhận tính nhất quán của dữ liệu.
- **Thao tác idempotent:** gọi lại nhiều lần với cùng ý định cho cùng hiệu ứng mong muốn, ví dụ đặt giá trị cấu hình thành `enabled=true`. Cần kiểm tra tiền điều kiện và phiên bản khi có cập nhật đồng thời.
- **Thao tác không idempotent:** ví dụ “cộng thêm 100”, “tạo đơn mới” hoặc “trừ tiền”. Chỉ retry tự động nếu server hỗ trợ **idempotency key/deduplication** đáng tin cậy, hoặc có cơ chế kiểm tra trạng thái đủ mạnh.

Đối với một thao tác không idempotent, **cùng `requestId`** chỉ giúp an toàn khi **server thực sự ràng buộc `requestId` với việc thực thi một lần**. Client tự gắn ID nhưng server bỏ qua ID không tạo ra bảo đảm chống trùng.

### 5.3. Thiết kế bộ retry nghiệp vụ

Một bộ retry nghiệp vụ tối thiểu nên lưu:

- `requestId`, loại thao tác, payload/hàm băm payload và chính sách replay.
- `deadline` tổng cho thao tác, không chỉ timeout từng attempt; `maxAttempts` hữu hạn.
- Mã lỗi cuối cùng, số lần thử, backoff/jitter và trạng thái `PENDING / SUCCEEDED / FAILED / UNKNOWN / CANCELLED`.
- `requestId → promise/callback` để ghép phản hồi inbound theo ID; phản hồi trễ phải được nhận diện thay vì hoàn thành nhầm request khác.
- Chính sách khi `APP_READY` chưa có: fail fast hoặc đợi trong hàng đợi có dung lượng và deadline giới hạn.

Ví dụ dưới là **pseudocode cho tầng nghiệp vụ**; `sendOnce` là hàm bất đồng bộ phải đưa request lên một channel đã `APP_READY`. `isRetrySafe` phụ thuộc hợp đồng API/server, không được suy ra chỉ từ việc có kết nối mới.

~~~text
execute(command):
    requestId = command.requestId      # Giữ nguyên qua mọi attempt
    deadline  = now + overallTimeout
    attempt   = 1

    sendAttempt():
        if cancelled or now >= deadline:
            finishWithTimeoutOrUnknown()
            return
        if not appReady:
            waitBoundedUntilReadyOrFail() # không chờ vô hạn
            return

        sendOnce(command, requestId).whenComplete(reply, error):
            if reply xác nhận đã commit:
                completeSuccess(reply)
                return
            if lỗi không thể retry:
                completeFailure(error/reply)
                return
            if not isRetrySafe(command, serverContract):
                finishAsUnknownIfOutcomeAmbiguous()
                return
            if attempt >= maxAttempts:
                finishWithLastResultOrUnknown()
                return

            attempt = attempt + 1
            delay = backoffWithJitter(attempt, reply.retryAfter)
            if now + delay >= deadline:
                finishWithTimeoutOrUnknown()
            else:
                eventLoop.schedule(sendAttempt, delay)

    sendAttempt()
~~~

Lưu ý: `whenComplete` có thể chạy trên thread hoàn tất future. Khi nó cập nhật bộ đếm, map request hoặc timer do EventLoop sở hữu, phải chuyển tiếp công việc bằng `eventLoop.execute(...)` để duy trì đúng tính tuần tự. Phần đợi channel sẵn sàng cũng phải là non-blocking; tuyệt đối tránh `sync()`, `await()` hoặc `sleep()` trong handler.

**Giới hạn retry theo tổng ngân sách.** Ví dụ deadline 5 giây, tối đa 3 lần gửi, mỗi attempt có timeout riêng tối đa bằng thời gian còn lại. Sau deadline, request có thể ở trạng thái `UNKNOWN` nếu outcome ambiguous; không báo “chưa thực hiện” chỉ vì client đã timeout. Retry storm từ nhiều client có thể làm server quá tải nặng hơn, vì thế cần jitter, circuit breaker hoặc giới hạn concurrency ở cấp dịch vụ nếu cần.

## 6. Làm cho retry nghiệp vụ an toàn: idempotency và tra cứu trạng thái

Với thao tác “thanh toán đơn”, một giao thức có thể yêu cầu:

~~~text
Request:
  requestId: "pay-order-9384-v1"
  operation: "capture-payment"
  orderId: "9384"
  amount: 125000
  currency: "VND"

Response:
  requestId: "pay-order-9384-v1"
  result: "COMMITTED"
  transactionId: "txn-20481"
~~~

Client giữ nguyên `requestId` và nội dung logic khi retry. Server xử lý atomically theo một khóa chống trùng trong phạm vi đúng tenant/khách hàng/loại thao tác:

1. Tìm record `(tenant, requestId)` trong kho có ràng buộc unique.
2. Nếu đã hoàn tất và payload tương ứng khớp, trả **kết quả đã lưu** mà không lặp lại tác dụng phụ.
3. Nếu cùng key nhưng payload khác, trả lỗi xung đột; không tái sử dụng một key cho nghiệp vụ khác.
4. Nếu lần đầu, chiếm quyền xử lý một cách atomic, thực thi thao tác và lưu trạng thái/kết quả theo một cơ chế nhất quán.
5. Nếu còn `IN_PROGRESS`, định nghĩa rõ chờ, báo “đang xử lý”, hoặc tra cứu lại sau; không thực hiện song song lần thứ hai.

**Ranh giới transaction rất quan trọng.** Nếu thao tác nghiệp vụ và record dedup ở cùng database, có thể dùng transaction và unique constraint để ràng buộc chúng. Nếu tác dụng phụ nằm tại một hệ thống bên ngoài (ví dụ cổng thanh toán), cần truyền idempotency key xuống chính hệ thống đó hoặc dùng mô hình outbox/inbox và reconciliation phù hợp; chỉ lưu key trong bộ nhớ hoặc Redis mà không phối hợp với side effect có thể vẫn bị nhân đôi sau crash.

Cần có chính sách **thời gian lưu key đủ dài** so với thời gian retry và khả năng phản hồi muộn, giới hạn dung lượng storage, kiểm soát phạm vi key theo tenant và quyền truy cập. Hết TTL quá sớm cho phép một retry cũ trở thành thao tác mới.

Các thuật ngữ delivery hay gặp:

| Khái niệm | Ý nghĩa thực tế |
| --- | --- |
| **At-most-once** | Không chủ động phát lại khi kết quả mơ hồ; có thể mất thao tác hoặc không biết outcome |
| **At-least-once** | Phát lại đến khi xác nhận hoặc hết budget; thao tác có thể được nhận nhiều lần |
| **Effectively-once** | Cho phép giao hàng lặp nhưng server chống trùng để tác dụng phụ quan sát được chỉ xảy ra một lần trong phạm vi cam kết |
| **Exactly-once end-to-end** | Yêu cầu các bảo đảm giao dịch/phối hợp rất mạnh; không tự xuất hiện nhờ TCP, Netty, reconnect hoặc một requestId |

Trong nhiều hệ thống thực tế, **at-least-once delivery + idempotent processing** là tổ hợp phù hợp, nhưng phạm vi và thời hạn chống trùng phải được ghi rõ trong hợp đồng API.

## 7. Kết nối lại và retry nghiệp vụ phối hợp như thế nào?

Hai tầng giao tiếp qua một tín hiệu trạng thái sẵn sàng, không chia sẻ quyền quyết định gửi lại request:

~~~mermaid
flowchart TD
    A[Channel đóng / Connect thất bại] --> B[Transport: lập lịch reconnect]
    B --> C{TCP, TLS, auth đã sẵn sàng?}
    C -->|Chưa| B
    C -->|Rồi| D[Phát APP_READY]
    D --> E[Request manager xem xét pending]
    E --> F{Kết quả yêu cầu cũ đã rõ?}
    F -->|Đã xác nhận thành công| G[Hoàn tất, không gửi lại]
    F -->|Lỗi không retry| H[Trả lỗi]
    F -->|Chưa rõ| I{Có bảo đảm replay an toàn?}
    I -->|Không| J[Tra cứu trạng thái / xử lý UNKNOWN]
    I -->|Có| K{Còn deadline và retry budget?}
    K -->|Không| J
    K -->|Có| L[Gửi lại cùng requestId]
    L --> M[Đối chiếu ACK theo requestId]
~~~

Một mẫu phân quyền rõ ràng:

- **Transport manager:** tạo/đóng channel, reconnect, TLS, auth, tín hiệu `APP_READY`, trạng thái `STOPPED`. Không tự replay payload nghiệp vụ.
- **Request manager:** cấp và theo dõi `requestId`, timeout, correlation, số lần gửi, hủy và quyết định `retry/UNKNOWN`. Chỉ gửi qua channel đã sẵn sàng.
- **Server business handler:** xác thực yêu cầu, kiểm soát idempotency, lưu kết quả/biên nhận, trả ACK có ý nghĩa rõ.
- **Observability:** ghi log và metric của hai tầng với tên riêng để biết vấn đề là kết nối hay xử lý nghiệp vụ.

Nếu có queue chờ khi mất kết nối, cần phân biệt **request chưa từng gửi** với **request đã write nhưng chưa được xác nhận**. Trường hợp đầu có thể gửi khi `APP_READY`, còn trường hợp sau phải đi qua chính sách outcome ambiguous; không thể đơn giản “đổ lại tất cả pending” khi channel mới xuất hiện.

## 8. Các bẫy Netty thường gặp

**1. Retry trong `channelInactive()` cho mọi request đang pending.** Sự kiện này chỉ báo transport đóng; request có thể đã commit phía server. Cách đúng: phát tín hiệu mất kết nối, để request manager đánh giá replay safety và trạng thái từng request.

**2. Dùng `writeAndFlush().addListener(...)` làm ACK nghiệp vụ.** Listener chỉ theo dõi write future. Với giao thức request–response, cần một handler inbound giải mã `requestId` và kết quả để hoàn tất promise logic. Một request timeout không chứng minh thao tác đã thất bại phía server.

**3. Gọi `Bootstrap.connect(...)` từ nhiều callback mất kết nối.** Connect lỗi, `channelInactive` và `closeFuture` có thể cùng kích hoạt. Điều phối qua một state machine single-flight, ưu tiên một nguồn lifecycle đáng tin cậy và chặn timer trùng.

**4. `Thread.sleep` hoặc retry vòng `while` trong EventLoop.** Điều này chặn xử lý các channel khác trong cùng event loop, kéo dài latency, gây timeout dây chuyền. Dùng `schedule(...)` và callback bất đồng bộ.

**5. Buffer lệnh không giới hạn trong thời gian offline.** Mất mạng lâu sẽ làm tăng heap/direct memory; với `ByteBuf` phải tuân thủ reference counting và release đúng owner. Chỉ giữ payload khi có lý do, có giới hạn byte/số request/deadline; nếu cần giữ payload lâu, hãy lưu dạng dữ liệu sở hữu rõ ràng thay vì giữ `ByteBuf` chưa giải phóng.

**6. Gửi tiếp dù channel không writable.** Khi `Channel.isWritable()` báo false, áp dụng backpressure (giới hạn producer, queue hoặc fail fast tùy hợp đồng); reconnect không giải quyết được mọi tình huống quá tải outbound. Quan sát `channelWritabilityChanged` và watermarks thích hợp.

**7. Kết nối TCP xong là gửi ngay nghiệp vụ.** `SslHandler.handshakeFuture()` và các bước xác thực/khởi tạo phiên phải thành công trước khi đánh dấu `APP_READY`. Nếu server giữ trạng thái phiên trong bộ nhớ, cần biết phiên mới có tiếp tục được các subscription hoặc request cũ hay không.

**8. Không hủy retry sau khi caller hủy hoặc request đã hoàn thành.** Phản hồi muộn có thể đến sau timeout, hoặc nhiều attempt cùng trả lời. Dùng trạng thái hoàn tất một lần, correlation theo ID, hủy timer còn thừa và tránh hoàn thành hai lần.

## 9. Kịch bản kiểm tra và tiêu chí quan sát

Có thể dùng `EmbeddedChannel` để kiểm tra handler/correlation/giải phóng `ByteBuf`, kết hợp scheduler hoặc fake transport để kiểm tra state machine và chính sách retry. Những hành vi thật của TCP/TLS, connect timeout và lỗi mạng cần integration test với server giả lập hoặc proxy điều khiển lỗi.

| Kịch bản kiểm thử | Kỳ vọng |
| --- | --- |
| Connect thất bại liên tục | Chỉ một connect đang chạy, số lần thử tăng, delay có giới hạn và jitter, không chặn EventLoop |
| TCP connect thành công nhưng TLS/auth lỗi | Không phát `APP_READY`; phân loại lỗi để ngừng hoặc retry đúng chính sách |
| Channel đóng khi không có request | Reconnect theo backoff; không tạo request nghiệp vụ mới |
| Server commit lệnh rồi mất ACK | Client đánh dấu `UNKNOWN`; nếu retry với cùng idempotency key, server trả kết quả cũ và không commit lần hai |
| Server trả lỗi validation | Không retry; chuyển lỗi cho caller |
| Phản hồi đến sau timeout | Không hoàn thành nhầm một request mới; quyết định ghi nhận kết quả trễ theo hợp đồng |
| Channel chưa ready và queue chạm ngưỡng | Fail fast hoặc backpressure có kiểm soát; không tăng bộ nhớ vô hạn |
| Shutdown trong lúc timer đang chờ | Timer bị hủy; không tạo connect mới |

Nên tách metric như `connect_attempt_total`, `reconnect_delay_ms`, `channel_ready`, `request_attempt_total{operation}`, `request_timeout_total`, `request_unknown_total`, `idempotency_dedup_hit_total`. Log có thể liên kết `channelId`, `requestId`, `attempt` và trace ID, nhưng không ghi credential, token hoặc payload nhạy cảm. Quan sát tỷ lệ request phải retry giúp phát hiện lỗi mạng; tỷ lệ dedup hit giúp phát hiện ACK thất lạc hoặc client retry quá mức.

## 10. Tình huống thực hành: tạo đơn hàng khi mạng gián đoạn

Giả sử mobile gateway dùng Netty gửi lệnh `CreateOrder(id=O-317, requestId=R-317)` đến Order Service. API đã cam kết idempotency theo `(tenantId, requestId)` trong 24 giờ. Client đặt deadline 8 giây, tối đa 3 lần gửi và timeout phản hồi riêng cho từng attempt.

1. `APP_READY` trên channel A. Client gửi lệnh R-317, attempt 1.
2. `writeAndFlush` thành công, server commit đơn; channel A đóng trước khi ACK đến client. Request manager đánh dấu kết quả chưa rõ.
3. Transport manager lên lịch reconnect với jitter, tạo channel B và chờ TLS + xác thực xong mới phát `APP_READY`.
4. Request manager kiểm tra deadline, budget và hợp đồng idempotency. Nếu vẫn hợp lệ, gửi **cùng R-317 và cùng payload** trên B ở attempt 2. Nếu đã hết deadline, kết thúc ở trạng thái `UNKNOWN` và cung cấp cách tra cứu.
5. Server nhìn thấy R-317 đã commit, trả lại `orderId` đã lưu; không tạo đơn mới. Client hoàn tất promise một lần và hủy timer còn thừa.

Đổi duy nhất một giả thiết: **server không chống trùng và không hỗ trợ tra cứu**. Khi đó bước 4 không thể tự động gửi lại an toàn, dù reconnect đã thành công. Hệ thống phải trả outcome không chắc chắn và chuyển sang cơ chế hòa giải nghiệp vụ; việc “thử lại cho đến khi có phản hồi” có thể sinh đơn trùng.

**Tự kiểm tra:** nếu `ChannelFuture` của write hoàn tất thành công nhưng ACK nghiệp vụ timeout, bạn biết chắc điều gì? Bạn biết thao tác ghi outbound đã hoàn thành theo tầng Netty; bạn **chưa** biết lệnh đã được thực thi/commit hay chưa. Hành động tiếp theo phụ thuộc hợp đồng idempotency, khả năng truy vấn trạng thái và deadline của thao tác, không phụ thuộc riêng việc reconnect có thành công hay không.
