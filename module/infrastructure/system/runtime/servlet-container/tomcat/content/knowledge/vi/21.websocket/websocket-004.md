# Gửi nhận thông điệp đồng bộ và bất đồng bộ

Apache Tomcat không chỉ xử lý HTTP request/response theo mô hình Servlet, mà còn cung cấp WebSocket để client và server duy trì một kết nối hai chiều. Sau khi WebSocket handshake thành công, server có thể chủ động gửi thông báo cho browser, ứng dụng Java khác hoặc thiết bị kết nối mà không chờ một HTTP request mới.

Khi lập trình WebSocket trên Tomcat, có hai cách **gửi** quan trọng: `RemoteEndpoint.Basic` đồng bộ và `RemoteEndpoint.Async` bất đồng bộ. Trong khi đó, việc **nhận** dữ liệu thường diễn ra theo sự kiện, thông qua `@OnMessage` hoặc `MessageHandler`. Hiểu sai điểm hoàn tất của một lần gửi, thứ tự thông điệp hay trách nhiệm quản lý hàng đợi có thể dẫn tới treo thread, thất thoát event, `IllegalStateException` và tăng heap khi gặp client chậm.

Bài này giải thích WebSocket message, thread/callback model, hai API gửi, nhận text/binary, fragmentation, Future/SendHandler, thứ tự và concurrency, backpressure, timeout, lifecycle, JavaScript client và các tình huống production. Ví dụ sử dụng namespace `jakarta.websocket.*` của Tomcat 11; cần đối chiếu WebSocket API/JDK tương ứng với runtime thực tế.

## 1. WebSocket trong Apache Tomcat

### 1.1. Kết nối WebSocket bắt đầu bằng handshake

Với HTTP/1.1, một client có thể gửi request nâng cấp giao thức:

~~~http
GET /shop/ws/echo HTTP/1.1
Host: example.com
Connection: Upgrade
Upgrade: websocket
Sec-WebSocket-Version: 13
Sec-WebSocket-Key: <client-generated-key>
~~~

Nếu Tomcat chấp nhận, phản hồi minh họa:

~~~http
HTTP/1.1 101 Switching Protocols
Connection: Upgrade
Upgrade: websocket
Sec-WebSocket-Accept: <derived-value>
~~~

Từ thời điểm đó, dữ liệu được chuyển qua WebSocket frames và messages chứ không phải từng cặp HTTP request/response độc lập trên cùng kết nối.

Đây là ví dụ cho HTTP/1.1. WebSocket qua HTTP/2 có cơ chế thiết lập khác khi hạ tầng hỗ trợ, vì vậy không nên mặc định mọi WebSocket handshake đều có status 101.

### 1.2. URL WebSocket và context path

Endpoint trong một WAR có thể khai báo:

~~~java
@ServerEndpoint("/ws/echo")
public class EchoEndpoint {
    // WebSocket lifecycle methods.
}
~~~

Nếu WAR triển khai ở context path `/shop`, client có thể dùng:

~~~text
ws://localhost:8080/shop/ws/echo
wss://example.com/shop/ws/echo
~~~

`ws://` không cung cấp TLS, còn `wss://` vận chuyển qua TLS. Trong production xử lý người dùng thật, nên dùng `wss://` và xác minh authentication, Origin và quyền gọi API.

### 1.3. Session, frame và message khác nhau

| Khái niệm | Ý nghĩa |
|---|---|
| WebSocket Session | Cuộc hội thoại hai chiều, biểu diễn qua `jakarta.websocket.Session` |
| RemoteEndpoint | Đối tượng đại diện cho phía bên kia của kết nối để gửi dữ liệu |
| Frame | Đơn vị đóng khung của WebSocket protocol |
| Message | Một đơn vị logic text/binary, có thể gồm nhiều frame |
| Control frame | Ping, Pong và Close theo quy tắc riêng |
| MessageHandler | Callback ứng dụng được gọi khi dữ liệu đến |
| Endpoint instance | Đối tượng xử lý kết nối của ứng dụng |

TCP/TLS kết nối có thứ tự byte, nhưng **thứ tự mà nhiều tác vụ nghiệp vụ cùng sản xuất event** không tự biến thành thứ tự commit database hoặc timestamp. Ứng dụng phải tự xác định và duy trì business ordering khi cần.

### 1.4. Tomcat cung cấp runtime; ứng dụng chịu trách nhiệm protocol nghiệp vụ

Tomcat đảm nhiệm WebSocket transport, lifecycle, đọc/ghi frame, gọi callback và quản lý tài nguyên kết nối. Tomcat không tự hiểu các trường `orderId`, `tenantId`, `messageId` của một message JSON và cũng không tự quyết định event nào cần lưu để replay sau reconnect.

Một hệ thống chat, dashboard hoặc notification cần xác định riêng: schema, authentication, authorization, ACK, retry, quota và observability.

## 2. Khác biệt đồng bộ và bất đồng bộ khi gửi

### 2.1. RemoteEndpoint.Basic: đồng bộ

~~~java
session.getBasicRemote().sendText("hello");
~~~

`BasicRemote.sendText(String)` đợi đến khi dữ liệu được ghi vào **underlying connection** hoặc có lỗi. Thread gọi có thể bị chặn bởi client chậm, network congestion hoặc hệ thống buffering.

**Đã ghi xong không đồng nghĩa client đã xử lý nội dung.** Một ứng dụng phía nhận có thể chưa parse được JSON, chưa lưu database hoặc chưa gửi business acknowledgment.

### 2.2. RemoteEndpoint.Async: bất đồng bộ

~~~java
Future<Void> pending = session.getAsyncRemote()
        .sendText("hello");
~~~

hoặc:

~~~java
session.getAsyncRemote().sendText("hello", result -> {
    if (result.isOK()) {
        // Gửi đã hoàn tất theo WebSocket API.
    } else {
        Throwable failure = result.getException();
        // Ghi metric và xử lý lỗi.
    }
});
~~~

Async bắt đầu gửi rồi **trả quyền điều khiển về trước khi truyền hoàn tất**. Kết quả được theo dõi qua `Future` hoặc `SendHandler`/`SendResult`. Callback có thể chạy ở thread khác so với thread đã gọi send.

### 2.3. Bảng so sánh

| Câu hỏi | Basic | Async |
|---|---|---|
| Lấy qua Session | `getBasicRemote()` | `getAsyncRemote()` |
| Phương thức gửi text | `sendText(String)` | `sendText(String)` hoặc callback overload |
| Thread gọi bị giữ đến khi gửi xong? | Có đối với send whole message thông thường | Không |
| Theo dõi lỗi | `IOException`, runtime exceptions | `Future`/`SendResult` và một số lỗi ngay lúc gọi |
| Hỗ trợ gửi nhiều phần | `sendText(part, isLast)`, stream/writer | API chuẩn tập trung gửi whole message |
| Phù hợp | Echo/đoạn xử lý đơn giản, có timeout | Fan-out, push notification, slow consumers |
| Bảo đảm client đã xử lý? | Không | Không |
| Tự xử lý queue/backpressure? | Không | Không |

Bất đồng bộ không tự động nhanh hơn về băng thông. Nó chủ yếu giúp **không giữ thread gọi trong lúc đợi network write**. Nếu producer nhanh hơn client, queue vẫn có thể phình.

### 2.4. Gửi và nhận bất đồng bộ là hai khái niệm

WebSocket server nhận dữ liệu qua callback `@OnMessage` theo sự kiện. Callback này có thể thực hiện code đồng bộ, làm công việc nặng hoặc chuyển dữ liệu sang executor khác.

Không có phương thức chuẩn `session.receiveText()` tương ứng với `sendText()` trong Jakarta WebSocket API. Nếu muốn consumer khác nhận message, ứng dụng tự thiết kế bounded queue hoặc reactive pipeline.

## 3. Vòng đời WebSocket endpoint

### 3.1. Các annotation

| Annotation | Khi nào container gọi? |
|---|---|
| `@OnOpen` | Kết nối WebSocket được chấp nhận và Session được tạo |
| `@OnMessage` | Một text/binary/Pong message hoặc một phần message đến |
| `@OnError` | Có lỗi được container báo cho endpoint |
| `@OnClose` | WebSocket Session đóng |

Ví dụ skeleton:

~~~java
package com.example.websocket;

import jakarta.websocket.OnClose;
import jakarta.websocket.OnError;
import jakarta.websocket.OnMessage;
import jakarta.websocket.OnOpen;
import jakarta.websocket.Session;
import jakarta.websocket.server.ServerEndpoint;

@ServerEndpoint("/ws/events")
public class EventsEndpoint {

    @OnOpen
    public void onOpen(Session session) {
        // Khởi tạo state theo kết nối.
    }

    @OnMessage
    public void onText(String text, Session session) {
        // Một message từ peer đã đến.
    }

    @OnError
    public void onError(Session session, Throwable cause) {
        // Ghi lỗi theo policy và dọn state phù hợp.
    }

    @OnClose
    public void onClose(Session session) {
        // Loại Session khỏi registry, dọn subscriptions.
    }
}
~~~

Tomcat thường tạo endpoint instance riêng theo WebSocket connection. Điều này **không làm static fields, singleton service hoặc shared queue trở nên thread-safe**. Không giữ Session trong một static map mà quên xóa khi đóng.

### 3.2. WebSocket Session không phải HttpSession

`jakarta.websocket.Session` là cuộc hội thoại WebSocket đang mở, khác với `jakarta.servlet.http.HttpSession` dùng cho HTTP session/cookie `JSESSIONID`. Đóng WebSocket không nhất thiết invalidate HttpSession, và logout cần được phản ánh vào authorization của WebSocket đang mở theo chính sách của ứng dụng.

### 3.3. Sử dụng RemoteEndpoint

~~~java
RemoteEndpoint.Basic basic = session.getBasicRemote();
RemoteEndpoint.Async async = session.getAsyncRemote();
~~~

Cả hai cùng gửi tới **một peer trên cùng WebSocket Session**. Không phải hai connection độc lập. Việc kiểm tra `session.isOpen()` không loại bỏ race condition: kết nối có thể đóng ngay sau kiểm tra, vì vậy vẫn phải xử lý lỗi gửi.

## 4. Nhận text, binary và Pong

### 4.1. Nhận text nguyên thông điệp

~~~java
@OnMessage
public void onText(String text, Session session) {
    // Kiểm tra schema/quyền theo ứng dụng.
    int chars = text.length();
}
~~~

Tomcat gọi phương thức khi whole text message đã sẵn sàng. Nếu handler thực hiện database query lâu hoặc chờ HTTP service khác, container callback thread có thể bị chiếm giữ và làm giảm throughput.

Không log raw `text` nếu nó có thể chứa token/PII. Thay vào đó, log message type, length, correlation ID đã được kiểm tra.

### 4.2. Nhận binary qua ByteBuffer

~~~java
@OnMessage
public void onBinary(ByteBuffer bytes, Session session) {
    int size = bytes.remaining();
    // Validate size, nội dung và authorization trước khi xử lý.
}
~~~

`remaining()` phản ánh byte còn lại từ position đến limit; `capacity()` không phải kích thước payload. Nếu chuyển sang worker để xử lý sau, cần nắm ownership/lifecycle của buffer; lựa chọn an toàn thường là copy bytes có giới hạn và quản lý bộ nhớ rõ ràng.

### 4.3. Nhận Pong

~~~java
@OnMessage
public void onPong(PongMessage pong) {
    ByteBuffer data = pong.getApplicationData();
    // Cập nhật heartbeat metrics nếu cần.
}
~~~

`PongMessage` là protocol control message, không phải ACK cho business event. Browser WebSocket API không có public `sendPing` để JavaScript tự tạo protocol Ping; browser stack xử lý Ping/Pong ở tầng giao thức.

### 4.4. @OnMessage có thể trả reply tường minh hoặc ngầm

Một handler có thể trả `String` để container gửi response:

~~~java
@OnMessage
public String echo(String text) {
    return "echo: " + text;
}
~~~

Cách này gọn cho demo. Nếu cần kiểm soát completion/error, concurrency, timeout hoặc outbound queue, nên gửi tường minh qua Basic/Async.

## 5. Ví dụ đồng bộ: Basic echo endpoint

~~~java
package com.example.websocket;

import jakarta.websocket.OnClose;
import jakarta.websocket.OnError;
import jakarta.websocket.OnMessage;
import jakarta.websocket.OnOpen;
import jakarta.websocket.Session;
import jakarta.websocket.server.ServerEndpoint;

import java.io.IOException;
import java.util.logging.Level;
import java.util.logging.Logger;

@ServerEndpoint("/ws/basic-echo")
public class BasicEchoEndpoint {

    private static final Logger LOG =
            Logger.getLogger(BasicEchoEndpoint.class.getName());

    @OnOpen
    public void open(Session session) {
        LOG.info("opened session " + session.getId());
    }

    @OnMessage
    public void onText(String message, Session session)
            throws IOException {

        if (message.length() > 4096) {
            session.close();
            return;
        }

        session.getBasicRemote().sendText("echo: " + message);
    }

    @OnError
    public void error(Session session, Throwable cause) {
        LOG.log(Level.WARNING, "websocket error", cause);
    }

    @OnClose
    public void close(Session session) {
        LOG.info("closed session " + session.getId());
    }
}
~~~

### 5.1. Timeline của BasicRemote

~~~text
Tomcat nhận text message
       |
       v
gọi BasicEchoEndpoint.onText()
       |
       v
getBasicRemote().sendText("echo: ...")
       |
       |  thread chờ kết thúc thao tác ghi
       v
sendText trả về hoặc ném lỗi
       |
       v
@OnMessage kết thúc
~~~

Nếu client đọc chậm hoặc network nghẽn, thread có thể bị giữ lâu. Không broadcast hàng nghìn messages đến nhiều slow clients bằng vòng lặp Basic trên callback thread.

### 5.2. Giới hạn ví dụ

Hạn mức `message.length()` là số ký tự Java, không phải giới hạn byte frame của container hay quota toàn ứng dụng. Ví dụ chưa có authentication, authorization hoặc validation schema. Production phải bổ sung những lớp này và kiểm soát memory/connection count.

### 5.3. Xử lý lỗi

`sendText` có thể ném `IOException` khi lỗi ghi. Khi hai thao tác gửi chồng lên nhau, API có thể phát sinh `IllegalStateException`. `@OnError` giúp nhận một số lỗi do container báo, nhưng ứng dụng vẫn phải quản lý cleanup, error metrics và lifecycle.

## 6. Ví dụ bất đồng bộ: Async echo endpoint

~~~java
package com.example.websocket;

import jakarta.websocket.OnClose;
import jakarta.websocket.OnError;
import jakarta.websocket.OnMessage;
import jakarta.websocket.OnOpen;
import jakarta.websocket.Session;
import jakarta.websocket.server.ServerEndpoint;

import java.util.logging.Level;
import java.util.logging.Logger;

@ServerEndpoint("/ws/async-echo")
public class AsyncEchoEndpoint {

    private static final Logger LOG =
            Logger.getLogger(AsyncEchoEndpoint.class.getName());

    @OnOpen
    public void open(Session session) {
        session.getAsyncRemote().setSendTimeout(5000);
    }

    @OnMessage
    public void onText(String message, Session session) {
        session.getAsyncRemote().sendText(
                "echo: " + message,
                result -> {
                    if (result.isOK()) {
                        LOG.fine("send completed");
                    } else {
                        LOG.log(Level.WARNING,
                                "async send failed",
                                result.getException());
                    }
                });
    }

    @OnError
    public void error(Session session, Throwable cause) {
        LOG.log(Level.WARNING, "websocket error", cause);
    }

    @OnClose
    public void close(Session session) {
        LOG.info("closed " + session.getId());
    }
}
~~~

### 6.1. SendHandler có thể chạy trên thread khác

~~~mermaid
sequenceDiagram
    participant C as Client
    participant T as Tomcat callback
    participant W as WebSocket sender
    T->>W: sendText(text, SendHandler)
    W-->>T: return immediately
    T-->>T: @OnMessage can finish
    W->>C: write WebSocket message
    W-->>T: SendHandler(SendResult)
~~~

Callback `SendHandler` không có bảo đảm chạy trên thread đã gọi gửi. Đừng truy cập `HashMap`, request-scoped context hoặc MDC thread-local mà không xử lý thread-safety và context propagation.

### 6.2. SendResult không phải business ACK

`result.isOK()` nói thao tác gửi hoàn tất theo WebSocket API. Nó **không** chứng minh peer đã parse/lưu message. Để biết client đã xử lý, cần message ACK ở tầng ứng dụng với correlation ID.

### 6.3. Ví dụ chưa giải quyết concurrent sends

Nếu nhiều `@OnMessage` hoặc background jobs cùng gửi qua một `Session`, các lời gọi async có thể chồng khi message trước chưa hoàn tất. Code echo ở trên dùng để học API; production cần cơ chế quản lý **một outbound sender theo session**, hàng đợi có giới hạn và xử lý overflow.

## 7. Future<Void> và SendHandler

### 7.1. Future trả về từ AsyncRemote

~~~java
Future<Void> pending =
        session.getAsyncRemote().sendText("status-updated");
~~~

Thread được phép chờ có thể kiểm tra kết quả:

~~~java
try {
    pending.get(3, TimeUnit.SECONDS);
} catch (TimeoutException e) {
    // Chỉ biết thread đã chờ quá hạn.
} catch (ExecutionException e) {
    // Lỗi gửi nằm ở e.getCause().
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();
}
~~~

Các import gồm `java.util.concurrent.Future`, `TimeUnit`, `TimeoutException`, `ExecutionException` và `InterruptedException`.

**Không gọi `Future.get()` ngay trong `@OnMessage` chỉ để đợi gửi xong** nếu mục tiêu là không block callback thread.

### 7.2. Future.get timeout khác send timeout

- `future.get(3, SECONDS)` chỉ giới hạn thời gian **thread hiện tại chờ Future**.
- `session.getAsyncRemote().setSendTimeout(5000)` giới hạn thời gian implementation cố gửi message.

Hết thời gian chờ `get` không chứng minh message đã thất bại hoặc chưa tới peer. Không retry vô điều kiện khi business message có thể đã được client xử lý.

### 7.3. Khi nào dùng callback?

Callback hợp với pipeline nhiều sự kiện: sau khi gửi xong, cập nhật metric, dọn resource hoặc lên lịch message kế tiếp. Keep callback ngắn, không chạy network call lâu hay query blocking.

### 7.4. Khi nào dùng Future?

Future phù hợp khi một worker chuyên dụng cần biết kết quả trong thời hạn xác định. Không tạo Future rồi bỏ qua vĩnh viễn khi hệ thống bắt buộc phải giám sát lỗi gửi.

## 8. Text, binary và đối tượng tùy chỉnh

### 8.1. Gửi text

~~~java
session.getBasicRemote().sendText("hello");

session.getAsyncRemote().sendText("hello", result -> {
    if (!result.isOK()) {
        // Log/error handling.
    }
});
~~~

WebSocket text dùng UTF-8 ở tầng protocol. Nếu payload là JSON, phải validate schema, size, loại action và quyền truy cập; text hợp lệ không có nghĩa hành động được cho phép.

### 8.2. Gửi binary

~~~java
byte[] bytes = new byte[] {1, 2, 3, 4};

session.getBasicRemote()
       .sendBinary(ByteBuffer.wrap(bytes));

byte[] snapshot = bytes.clone();
ByteBuffer buffer = ByteBuffer.wrap(snapshot);

session.getAsyncRemote().sendBinary(buffer, result -> {
    if (!result.isOK()) {
        // Cleanup/error metrics.
    }
});
~~~

Khi gửi binary bất đồng bộ, **không sửa hoặc tái sử dụng ByteBuffer cho tác vụ khác trước khi send hoàn tất**. Jakarta WebSocket API cảnh báo position/limit và trạng thái buffer khi gửi lỗi; với dữ liệu mutable, nên tạo snapshot hoặc quản lý buffer ownership rõ ràng.

### 8.3. Gửi object qua Encoder

Jakarta WebSocket hỗ trợ `sendObject` nếu có encoder phù hợp. Ví dụ chỉ encode một số nguyên:

~~~java
package com.example.websocket;

public record CounterEvent(int value) {}
~~~

~~~java
package com.example.websocket;

import jakarta.websocket.EncodeException;
import jakarta.websocket.Encoder;
import jakarta.websocket.EndpointConfig;

public class CounterEncoder
        implements Encoder.Text<CounterEvent> {

    @Override
    public String encode(CounterEvent event)
            throws EncodeException {
        return "{\"counter\":" + event.value() + "}";
    }

    @Override
    public void init(EndpointConfig config) {}

    @Override
    public void destroy() {}
}
~~~

~~~java
@ServerEndpoint(
    value = "/ws/counter",
    encoders = {CounterEncoder.class}
)
public class CounterEndpoint {

    @OnOpen
    public void onOpen(Session session) {
        session.getAsyncRemote().sendObject(
                new CounterEvent(7),
                result -> {
                    if (!result.isOK()) {
                        // Error handling.
                    }
                });
    }
}
~~~

Ví dụ đơn giản an toàn vì dữ liệu encode là số nguyên. Khi tạo JSON từ text tùy ý, phải dùng serializer có escaping đúng, không ghép chuỗi không kiểm soát.

### 8.4. Decoder ở chiều nhận

Có thể dùng `Decoder.Text<T>` hoặc `Decoder.Binary<T>` để ánh xạ message thành object, hoặc parse JSON trong `@OnMessage(String)`. Decoder không tự thực hiện authorization. Payload hợp lệ có thể yêu cầu thao tác nguy hiểm mà client không có quyền.

## 9. Gửi và nhận từng phần

### 9.1. Gửi fragmented text message

~~~java
RemoteEndpoint.Basic basic = session.getBasicRemote();

basic.sendText("part-1", false);
basic.sendText("part-2", false);
basic.sendText("part-3", true);
~~~

Ba lời gọi trên gửi các phần của **một logical text message**, không phải ba message độc lập. `isLast=true` đánh dấu phần cuối.

### 9.2. Không interleave message khác khi chưa xong

Sau khi gửi fragment đầu với `isLast=false`, không được bắt đầu text/binary message khác trên cùng session trước khi hoàn tất message đang dở. Jakarta WebSocket API ghi rõ ràng buộc này.

### 9.3. Nhận partial message

~~~java
@ServerEndpoint("/ws/partial")
public class PartialTextEndpoint {

    @OnMessage
    public void onPart(String part,
                       boolean last,
                       Session session) {
        // Xử lý từng phần theo giới hạn ứng dụng.
        // last=true nghĩa là phần cuối của logical message.
    }
}
~~~

Một handler có tham số boolean có thể nhận partial messages. Không đăng ký whole-handler và partial-handler cạnh tranh cho cùng một loại message trên cùng endpoint.

### 9.4. Writer và OutputStream

`RemoteEndpoint.Basic` còn cung cấp:

- `getSendWriter()` cho một text message dạng stream.
- `getSendStream()` cho một binary message dạng stream.

Đóng writer/stream đúng cách để kết thúc message. Không để các worker khác bắt đầu message mới khi writer/stream còn đang ghi dở.

### 9.5. Fragmentation không phải giải pháp miễn phí

Fragmentation cho phép xử lý theo phần, nhưng cần giới hạn tổng bytes, thời gian, số fragments và buffer. Slow consumer hoặc một peer gửi mãi không kết thúc message vẫn có thể tạo áp lực tài nguyên.
## 10. Whole message, receive buffer và giới hạn kích thước

### 10.1. Whole-handler cần tích lũy message

Khi endpoint sử dụng `@OnMessage(String)` hoặc `MessageHandler.Whole<String>`, implementation phải có khả năng tích lũy một message hoàn chỉnh trước khi gọi application handler.

Tomcat 11 WebSocket How-To cho biết mức buffer mặc định **8192 byte** cho text và binary messages cần được giao dưới dạng whole message (khi ứng dụng không định nghĩa partial handler tương ứng). Không nên mặc định một WebSocket message được phép lớn vô hạn.

### 10.2. Cấu hình theo WebSocket Session

~~~java
@OnOpen
public void open(Session session) {
    session.setMaxTextMessageBufferSize(64 * 1024);
    session.setMaxBinaryMessageBufferSize(128 * 1024);
}
~~~

Các giá trị giới hạn **receive message buffer**, không phải outgoing queue. Nếu không thể chứa message nhận theo policy, container có thể đóng kết nối bằng close code `TOO_BIG` (1009).

### 10.3. Tomcat-specific configuration theo webapp

Ví dụ trong `WEB-INF/web.xml`:

~~~xml
<context-param>
    <param-name>org.apache.tomcat.websocket.textBufferSize</param-name>
    <param-value>65536</param-value>
</context-param>

<context-param>
    <param-name>org.apache.tomcat.websocket.binaryBufferSize</param-name>
    <param-value>131072</param-value>
</context-param>
~~~

Đây là các tham số cấu hình servlet context, không phải thuộc tính của Connector. Chỉ thêm vào đúng cấu trúc `web.xml` hiện có và kiểm tra với đúng Tomcat version.

### 10.4. Vì sao không nên tăng buffer không giới hạn?

Giả sử 10.000 kết nối mỗi kết nối có thể cần buffer hàng trăm KiB: tổng áp lực heap có thể rất lớn, chưa tính WebSocket session state, outbound queues và ứng dụng.

Khi message bị đóng vì quá lớn, hãy xác định:

1. Payload thực sự cần bao nhiêu byte?
2. Có thể chia thành các business records nhỏ hơn không?
3. Partial handler có phù hợp không?
4. Có giới hạn tổng byte, số phần và thời gian không?
5. Số lượng kết nối đồng thời là bao nhiêu?
6. Client có cần file upload qua HTTP thay vì WebSocket không?

Không dùng WebSocket làm nơi nhận file không giới hạn chỉ vì nó là kết nối dài.

## 11. Concurrent sends và thứ tự message

### 11.1. Một Session chỉ có một kết nối gửi

Giả sử hai workers cùng gọi:

~~~text
Worker A: basic.sendText("event-101")
Worker B: basic.sendText("event-102")
~~~

Nếu hai lần gửi chồng lên nhau, `RemoteEndpoint.Basic` có thể ném `IllegalStateException` vì connection đang bận gửi. Khi dùng Async, vẫn phải cẩn thận với nhiều send operations in-flight và thứ tự event.

**Basic và Async cùng dùng một kết nối**, không phải hai đường ghi độc lập. Không nên để một thread dùng Basic và thread khác dùng Async trên cùng Session mà thiếu một bộ điều phối duy nhất.

### 11.2. Thứ tự trên wire không đồng nghĩa thứ tự nghiệp vụ

WebSocket bảo toàn thứ tự frames/messages của một kết nối đã được gửi đúng protocol. Nhưng nếu events được tạo từ nhiều producers khác nhau, ứng dụng có thể đưa event được commit sau vào sender trước event được commit trước.

~~~text
DB commit event 101 ---> worker A bận xử lý
DB commit event 102 ---> worker B đưa vào queue trước
                           |
                           v
Client nhận 102 rồi 101
~~~

Đây là lỗi **business event ordering**, không phải TCP tự đảo thứ tự byte. Cần sequence number, single ordered producer hoặc per-session queue dựa trên thứ tự đã được xác nhận.

### 11.3. Quy tắc một outbound owner cho mỗi Session

Mô hình dễ kiểm soát:

- Mỗi WebSocket Session có một thành phần quản lý gửi.
- Các producer chỉ đưa event đã kiểm tra vào thành phần đó.
- Chỉ có **một send in-flight** tại một thời điểm nếu cần thứ tự rõ ràng.
- Gửi message tiếp theo sau khi nhận completion của message hiện tại.
- Khi fail/timeout/close, áp dụng một error/cleanup policy.
- Không cho queue tăng không giới hạn.

### 11.4. Sơ đồ per-session queue

~~~mermaid
flowchart LR
    P1[Business worker 1] --> Q[Bounded outbound queue]
    P2[Business worker 2] --> Q
    P3[Business worker 3] --> Q
    Q --> S[One async send in-flight]
    S --> H[SendHandler completion]
    H -->|OK| Q
    H -->|Failed| E[Mark failed and cleanup]
~~~

**AsyncRemote không tự bảo đảm một queue của ứng dụng có giới hạn**; sender phải có thiết kế backpressure riêng.

### 11.5. Pseudocode cho serial sender

~~~text
offer(message):
    if connection closed:
        reject
    if queuedCount >= maxMessages OR queuedBytes >= maxBytes:
        applyOverflowPolicy
    otherwise:
        put message into queue
        if no send is in-flight:
            scheduleNext()

scheduleNext():
    if connection closed:
        clear queue and stop
    if queue empty:
        mark idle and stop
    take next message and mark in-flight
    asyncRemote.sendText(next, result ->:
        if failure:
            mark failed, cleanup, report metrics
        otherwise:
            mark previous complete
            scheduleNext()
    )
~~~

Đây là **pseudocode**, không phải code chạy nguyên bản. Khi cài đặt Java thật, cần khóa hoặc primitive thread-safe bảo vệ state, xử lý callback có thể đến từ thread khác, tránh callback recursion không giới hạn, có bounded executor và xử lý cả trường hợp lời gọi `sendText` ném exception **ngay trước khi đăng ký callback**.

### 11.6. Khi queue đầy thì làm gì?

| Chính sách | Phù hợp |
|---|---|
| Drop các sample cũ | Telemetry không yêu cầu tất cả điểm |
| Coalesce trạng thái mới nhất | Live dashboard, presence state |
| Reject producer sớm | Backpressure API nghiệp vụ |
| Close slow consumer | Feed realtime có SLA rõ |
| Ghi sang durable broker | Business events bắt buộc không mất |
| Giảm tần suất cập nhật | Tương tác UI hoặc event stream có thể sampling |

Không để mỗi kết nối tạo một unbounded queue; hàng nghìn client chậm có thể làm JVM cạn heap.

## 12. Timeout của Basic, Async, idle và proxy

### 12.1. Tomcat blocking send timeout

Tomcat 11 WebSocket How-To mô tả thời gian chờ gửi đồng bộ mặc định là **20.000 ms**, tức 20 giây. Có thể chỉnh trên WebSocket Session:

~~~java
session.getUserProperties().put(
    "org.apache.tomcat.websocket.BLOCKING_SEND_TIMEOUT",
    Long.valueOf(5000));
~~~

Giá trị phải là `Long` và đơn vị milliseconds. `-1` là giá trị timeout vô hạn cho property riêng này của Tomcat.

Không dùng infinite timeout trên một luồng phục vụ quan trọng mà chưa có giám sát/kiểm soát; client chậm có thể khiến thread bị giữ lâu.

### 12.2. Async send timeout

~~~java
session.getAsyncRemote().setSendTimeout(5000);
~~~

`RemoteEndpoint.Async.setSendTimeout(long)` nhận milliseconds. Theo API, giá trị không dương có nghĩa không giới hạn; timeout mặc định phụ thuộc `WebSocketContainer.getDefaultAsyncSendTimeout()`, **không nên tự suy bằng blocking timeout 20 giây**.

### 12.3. Future.get timeout

~~~java
future.get(3, TimeUnit.SECONDS);
~~~

Lệnh này chỉ giới hạn thời gian **thread gọi chờ Future**. Nó không thiết lập timeout của WebSocket sender và không chứng minh message chưa tới client nếu xuất hiện `TimeoutException`.

Không retry nghiệp vụ không giới hạn dựa riêng vào timeout chờ kết quả. Dùng idempotency/ACK theo message ID khi cần.

### 12.4. Idle timeout

~~~java
session.setMaxIdleTimeout(60_000);
~~~

WebSocket session idle timeout khác thời gian gửi một message. Tomcat còn có user properties riêng:

~~~text
org.apache.tomcat.websocket.READ_IDLE_TIMEOUT_MS
org.apache.tomcat.websocket.WRITE_IDLE_TIMEOUT_MS
~~~

Chúng cho phép timeout dựa trên hoạt động nhận/gửi. Cần phối hợp với `Session.setMaxIdleTimeout`, WebSocket ping/pong và idle timeout của reverse proxy/load balancer.

### 12.5. Lỗi timeout vẫn cần cleanup

Khi timeout hoặc send failure:

1. Ghi metric và một error category vừa đủ.
2. Đánh dấu session không còn khỏe nếu policy yêu cầu.
3. Ngừng lấy thêm messages vào sender.
4. Dọn hàng đợi và subscription.
5. Đóng session nếu chưa đóng.
6. Để client reconnect theo backoff và authentication mới.
7. Với event quan trọng, xử lý retry qua durable store có idempotency.

Không để `Future`, `SendHandler` hoặc event queue giữ reference tới Session đã đóng vô thời hạn.

## 13. Backpressure ở chiều nhận và chiều gửi

### 13.1. Outbound: server nhanh, client chậm

~~~text
Business events -> AsyncRemote -> Slow client
                         |
                         v
                  Pending data tăng
~~~

Async giúp thread gọi không chờ I/O, nhưng không khiến mạng nhanh hơn. Nếu tiếp tục enqueue 100 messages/giây cho client chỉ xử lý 10 messages/giây, backlog có thể tăng liên tục.

Giới hạn cả **số message** và **tổng byte** đang chờ. Khi vượt ngưỡng, coalesce/drop/reject/close theo chính sách.

### 13.2. Inbound: client nhanh, worker chậm

~~~text
Client spam -> Tomcat @OnMessage -> Unbounded executor queue
                                          |
                                          v
                                       Heap tăng
~~~

Không đưa mọi message vào một unbounded work queue. Cần:

- Giới hạn incoming message bytes.
- Giới hạn message rate theo identity/IP.
- Bounded worker queue hoặc credit-based flow control.
- Timeout xử lý downstream.
- Bảo vệ database/service phụ thuộc.
- Từ chối hoặc đóng kết nối vi phạm chính sách.

### 13.3. Không chờ trong @OnMessage vô hạn

Ví dụ không nên làm:

~~~java
@OnMessage
public void onText(String text) throws InterruptedException {
    while (!downstreamReady()) {
        Thread.sleep(1000);
    }
}
~~~

Vòng lặp giữ callback thread và khiến hệ thống không thể mở rộng. Tốt hơn: handoff vào executor đã giới hạn, có trạng thái overload và làm rõ điều kiện reject.

### 13.4. Browser bufferedAmount

~~~javascript
if (socket.readyState === WebSocket.OPEN &&
    socket.bufferedAmount < 65536) {
  socket.send(JSON.stringify({type: "client-status", seq: 42}));
}
~~~

`bufferedAmount` là số byte đang được queue cho việc gửi của WebSocket phía browser, **không phải số byte đã được peer nhận**. Nếu giá trị tăng lâu, giảm tốc, coalesce hoặc đóng theo policy.

### 13.5. Application-level flow control

Ứng dụng có thể quy định một cửa sổ N events chưa được ACK:

~~~text
Server gửi event 1..N
Client xử lý và ACK
Server nhận ACK, cấp thêm credit
Server gửi tiếp
~~~

Đây là logic nghiệp vụ ứng dụng, không tự có bởi `getAsyncRemote()`. ACK phải gắn với authenticated identity và message ID hợp lệ.

## 14. Send completion khác business acknowledgement

### 14.1. Ba cấp hoàn tất

| Cấp | Điều đã xảy ra | Cách quan sát |
|---|---|---|
| Accepted | Event đã vào queue của ứng dụng | Queue metric |
| Sent | Gửi hoàn tất theo WebSocket remote endpoint | Basic return, Async Future/SendHandler |
| Processed | Peer đã áp dụng nghiệp vụ | ACK riêng của peer, business state |

Một `SendHandler` thành công **không có nghĩa client đã lưu message vào database**. Nếu cần mức 3, hãy thiết kế ACK và có storage bền vững.

### 14.2. Message ID và ACK

Ví dụ event:

~~~json
{
  "type": "order-status",
  "messageId": "evt-101",
  "orderId": "order-42",
  "status": "SHIPPED"
}
~~~

Peer xử lý xong có thể gửi:

~~~json
{
  "type": "ack",
  "messageId": "evt-101"
}
~~~

Server phải xác minh client nào được quyền ACK message, ngăn ACK giả hoặc ACK lặp gây sai state.

### 14.3. Reconnect không tự replay

Khi WebSocket connection đóng rồi client nối lại, giao thức không tự replay business messages đã gửi trước đó. Với hệ thống quan trọng:

- Message có sequence hoặc offset.
- Client giữ last acknowledged ID.
- Server dùng durable store/broker.
- Client reconnect kèm resume cursor đã xác thực.
- Message processing idempotent.

Một static map chứa `Session` trong JVM không thay thế storage bền vững khi Tomcat restart.

### 14.4. Ordering và deduplication

Nếu message 101 được gửi, server timeout trước khi nhận ACK, gửi lại có thể khiến client thấy hai bản. Client hoặc server phải deduplicate theo message ID; nếu nhiều producers, event sequencing cần được định nghĩa rõ.

## 15. Ping/Pong, Close và lifecycle

### 15.1. Ping/Pong protocol

~~~java
session.getBasicRemote().sendPing(
        ByteBuffer.wrap(new byte[] {1, 2, 3}));
~~~

WebSocket control frames Ping/Pong giới hạn payload **125 byte** theo RFC 6455. Không dùng protocol Ping để chở JSON business event lớn.

Pong ở tầng protocol không chứng minh business handler của client đang hoạt động; nó chủ yếu cho biết WebSocket stack vẫn phản hồi trong điều kiện thích hợp.

### 15.2. Đóng WebSocket Session

~~~java
session.close(new CloseReason(
        CloseReason.CloseCodes.NORMAL_CLOSURE,
        "Normal shutdown"));
~~~

Close code thường gặp:

| Code | Ý nghĩa |
|---|---|
| 1000 | Normal closure |
| 1001 | Going away |
| 1002 | Protocol error |
| 1003 | Unsupported data |
| 1009 | Message too big |
| 1011 | Server unexpected condition |

Không gửi stack trace hoặc dữ liệu nhạy cảm trong close reason. Close reason có giới hạn độ dài khi mã hóa UTF-8.

### 15.3. Cleanup sau close

Khi `@OnClose` xảy ra:

- Loại Session khỏi registry.
- Dọn subscriptions và timers.
- Loại pending messages khỏi outbound queue.
- Hủy/cập nhật state của callback/future liên quan.
- Giải phóng per-session buffers.
- Ghi close reason category và metrics cần thiết.

`session.isOpen()` có thể trả false sau khi close; lời gọi send vẫn có thể thất bại ngay cả khi trước đó `isOpen()` là true vì race. Hãy xử lý failure thay vì chỉ kiểm tra boolean.

### 15.4. Tomcat close timeouts

Tomcat 11 cung cấp các session user properties:

~~~text
org.apache.tomcat.websocket.SESSION_CLOSE_TIMEOUT
org.apache.tomcat.websocket.ABNORMAL_SESSION_CLOSE_SEND_TIMEOUT
~~~

Theo WebSocket How-To, chúng có defaults tương ứng **30.000 ms** khi đợi peer close và **50 ms** cho thao tác ghi abnormal-close message. Chúng **không** phải idle timeout hoặc `AsyncRemote` send timeout.

## 16. Security và authentication cho WebSocket messages

### 16.1. Dùng wss và kiểm tra Origin

Trong production, sử dụng `wss://` để bảo vệ dữ liệu trên đường truyền. Browser có thể gửi `Origin` trong handshake; cần origin allowlist/policy phù hợp và authentication hợp lệ.

CORS của HTTP `fetch` không tự trở thành một policy ngăn mọi WebSocket connection. Đặc biệt với cookie-based session, phải xem xét **Cross-Site WebSocket Hijacking** nếu website lạ mở socket bằng cookie browser tự gửi.

### 16.2. Authentication tại handshake, authorization ở mỗi message

Dù connection đã được chấp nhận, mọi message nghiệp vụ vẫn cần kiểm tra người dùng/service được phép làm action nào trên resource nào. Không dựa vào dữ liệu `userId` do client tự gửi trong JSON để cấp quyền.

Nếu user logout, role bị thu hồi hoặc session hết hạn, ứng dụng cần đóng WebSocket hoặc ngừng chấp nhận các message không còn quyền, tùy threat model.

### 16.3. Không để untrusted input điều khiển queue vô hạn

Kiểm soát:

- Maximum text/binary message bytes.
- Rate limit theo user/tenant/IP.
- Tần suất tạo subscriptions.
- Work queue và outbound queue limits.
- Schema validation và quota.
- Slow consumer policy.
- Audit event types và rejected actions.

### 16.4. Không log raw payload hoặc token

Không đưa bearer token vào URL query string WebSocket; nó có thể xuất hiện trong access logs và monitoring. Không log toàn bộ message body có PII, session secret hoặc financial data. Ưu tiên log message type, ID, authenticated principal và length phù hợp với policy.
## 17. WebSocket client trong trình duyệt

### 17.1. Gửi và nhận bằng JavaScript

Ví dụ HTML độc lập để kiểm tra endpoint đã deploy tại `/shop/ws/async-echo` trên localhost:

~~~html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="UTF-8">
  <title>WebSocket echo test</title>
</head>
<body>
  <button id="send">Gửi</button>
  <pre id="events"></pre>

  <script>
    const output = document.querySelector("#events");
    const log = (text) => {
      output.textContent += text + "\n";
    };

    const ws = new WebSocket(
      "ws://localhost:8080/shop/ws/async-echo"
    );

    ws.onopen = () => {
      log("connected");
    };

    ws.onmessage = (event) => {
      log("received: " + event.data);
    };

    ws.onerror = () => {
      log("transport error");
    };

    ws.onclose = (event) => {
      log("closed: " + event.code);
    };

    document.querySelector("#send").onclick = () => {
      if (ws.readyState !== WebSocket.OPEN) {
        log("connection is not open");
        return;
      }

      ws.send("hello from browser");
      log("message queued");
    };
  </script>
</body>
</html>
~~~

Trong ví dụ, `ws.send(...)` **không đợi Tomcat đã nhận hoặc xử lý**. Browser thường chỉ đưa message vào outgoing buffer. Muốn xác nhận nghiệp vụ, client phải nhận reply/ACK có correlation ID.

Dùng `textContent` thay `innerHTML` khi hiển thị dữ liệu do peer gửi để tránh diễn giải text không tin cậy như HTML. `ws://` chỉ phù hợp cho localhost/lab; môi trường công khai nên dùng `wss://`.

### 17.2. Trạng thái kết nối

JavaScript WebSocket có:

| Giá trị | Ý nghĩa |
|---|---|
| `WebSocket.CONNECTING` | Đang thiết lập kết nối |
| `WebSocket.OPEN` | Đã mở; có thể gửi |
| `WebSocket.CLOSING` | Đang close handshake |
| `WebSocket.CLOSED` | Đã đóng hoặc kết nối thất bại |

Chỉ gọi `send` khi `readyState === WebSocket.OPEN`, nhưng trạng thái vẫn có thể thay đổi ngay sau đó. Trong code production cần catch failure và quản lý retry/reconnect.

### 17.3. Nhận binary phía browser

~~~javascript
ws.binaryType = "arraybuffer";

ws.onmessage = (event) => {
  if (typeof event.data === "string") {
    // Text message.
    return;
  }

  if (event.data instanceof ArrayBuffer) {
    const bytes = new Uint8Array(event.data);
    // Kiểm tra kích thước và format trước khi parse.
  }
};
~~~

Không dùng binary payload như lệnh thao tác file hoặc code chỉ vì dữ liệu tới từ WebSocket đã kết nối. Vẫn phải validate format và quyền sử dụng.

### 17.4. bufferedAmount và slow consumer phía browser

~~~javascript
if (ws.readyState === WebSocket.OPEN &&
    ws.bufferedAmount < 128 * 1024) {
  ws.send(JSON.stringify({
    type: "telemetry",
    sequence: 42
  }));
} else {
  // Drop, coalesce hoặc retry theo application policy.
}
~~~

`bufferedAmount` chỉ là số byte browser đã xếp hàng để gửi mà chưa được truyền xong theo WebSocket API, không phải phép đo chính xác client/server đã xử lý nghiệp vụ.

## 18. Java WebSocket client dùng Jakarta API

### 18.1. ClientEndpoint

Một Java program có thể dùng `WebSocketContainer` của một Jakarta WebSocket client implementation:

~~~java
package com.example.websocket;

import jakarta.websocket.ClientEndpoint;
import jakarta.websocket.OnMessage;
import jakarta.websocket.Session;

import java.util.concurrent.CountDownLatch;

@ClientEndpoint
public class EchoClient {

    final CountDownLatch received = new CountDownLatch(1);

    @OnMessage
    public void onText(String text) {
        System.out.println("client received: " + text);
        received.countDown();
    }
}
~~~

### 18.2. Mở, gửi và chờ phản hồi có hạn

~~~java
package com.example.websocket;

import jakarta.websocket.ContainerProvider;
import jakarta.websocket.Session;
import jakarta.websocket.WebSocketContainer;

import java.net.URI;
import java.util.concurrent.TimeUnit;

public final class EchoClientMain {

    public static void main(String[] args) throws Exception {
        EchoClient endpoint = new EchoClient();

        WebSocketContainer container =
                ContainerProvider.getWebSocketContainer();

        try (Session session = container.connectToServer(
                endpoint,
                URI.create(
                    "ws://localhost:8080/shop/ws/basic-echo"))) {

            session.getBasicRemote().sendText("hello");

            boolean gotReply =
                    endpoint.received.await(3, TimeUnit.SECONDS);

            if (!gotReply) {
                throw new IllegalStateException(
                        "No application reply before timeout");
            }
        }
    }
}
~~~

Đoạn code tách hai vấn đề: BasicRemote gửi đồng bộ và `CountDownLatch` đợi **reply ứng dụng**. Đây là hai điểm hoàn tất khác nhau. Một ứng dụng thật cần correlation ID vì các reply có thể đến theo thứ tự khác kỳ vọng.

`ContainerProvider.getWebSocketContainer()` cần WebSocket client implementation có mặt trên classpath, không chỉ API compile dependency. Với client kết nối `wss://`, phải xác minh TLS certificate và hostname.

### 18.3. Client connection timeout khác send timeout

Tomcat WebSocket client có các property trong `ClientEndpointConfig.userProperties` cho timeout lúc thiết lập kết nối, ví dụ `org.apache.tomcat.websocket.IO_TIMEOUT_MS`. Đây không phải thời gian gửi một message sau khi WebSocket đã mở.

Không gom connect timeout, async-send timeout, idle timeout và application ACK timeout thành một cấu hình duy nhất.

## 19. Chọn Basic hay Async theo workload

### 19.1. Echo và request/reply đơn giản

Với ít kết nối, message nhỏ và logic đơn giản, `BasicRemote` dễ đọc. Vẫn cần blocking send timeout và xử lý `IOException`, đặc biệt khi peer đóng.

### 19.2. Broadcast hàng nghìn client

Không nên dùng một container callback thread rồi duyệt danh sách clients, gọi `BasicRemote.sendText` cho từng người: client chậm có thể giữ thread và làm các client khác chờ.

Async với per-session serial sender và bounded queue thường phù hợp hơn. Tuy nhiên, một broadcast 10 KiB tới 10.000 kết nối vẫn có chi phí network/buffer lớn; cần đo CPU, heap và egress.

### 19.3. Live dashboard hoặc telemetry

Nếu chỉ cần trạng thái mới nhất, có thể **coalesce** hoặc drop những cập nhật quá cũ khi queue đầy. Gửi tất cả sample với độ ưu tiên ngang nhau không nhất thiết đem lại trải nghiệm tốt hơn.

### 19.4. Chat, đơn hàng và sự kiện quan trọng

Các trường hợp này có thể cần:

- Message ID/sequence.
- Authorization theo người nhận.
- Durable broker hoặc database.
- Business acknowledgment.
- Idempotent handling.
- Replay/resume sau reconnect.

Basic/Async chỉ quyết định cách vận chuyển byte; không tự cung cấp exactly-once processing hoặc khôi phục sau restart.

### 19.5. Bảng lựa chọn

| Tình huống | Cách tiếp cận |
|---|---|
| Demo echo, message ngắn | Basic |
| Fan-out nhiều client có tốc độ khác nhau | Async + bounded per-session queue |
| Message rất lớn | Partial/streaming có quota |
| Client gửi quá nhanh | Rate limits + bounded workers |
| Notification quan trọng | Async + durable event store/ACK |
| Dashboard ưu tiên dữ liệu mới nhất | Coalesce updates |
| Yêu cầu thứ tự nghiệp vụ | Sequence IDs + ordered producer/queue |

## 20. Quan sát hiệu năng và lỗi

### 20.1. Metric cần có

| Metric | Câu hỏi |
|---|---|
| Active WebSocket connections | Có bao nhiêu kết nối đang sống? |
| Accepted/rejected handshakes | Có lỗi auth, Origin hoặc routing không? |
| Messages received/sent | Tốc độ message là bao nhiêu? |
| Bytes received/sent | Băng thông và payload có vượt dự kiến không? |
| Send completion latency | Peer có đang nhận chậm không? |
| Async send failures/timeouts | Có bao nhiêu lỗi ghi? |
| Outbound queue depth/bytes | Backpressure có xảy ra không? |
| Dropped/coalesced events | Policy overload tác động bao nhiêu dữ liệu? |
| Receive TOO_BIG violations | Client có gửi payload vượt giới hạn không? |
| Close code distribution | Kết nối đóng do bình thường, protocol hay server failure? |
| Reconnect attempts | Proxy, network hoặc server có bất ổn không? |
| Application ACK latency | Peer thực sự xử lý nghiệp vụ mất bao lâu? |
| Heap/GC/thread pool utilization | Tài nguyên Tomcat còn an toàn không? |

Không log nguyên text/binary payload để có metric. Log session/client ID được pseudonymize phù hợp, message ID và type đã được kiểm tra, length, duration và error category.

### 20.2. Đừng dùng HTTP access log để giải thích mọi lỗi

Nếu opening handshake thất bại, có thể thấy HTTP 401, 403, 400, 404 hoặc lỗi proxy. Sau khi handshake thành công, mỗi WebSocket message không tạo một HTTP access log entry như HTTP request mới.

Phải kết hợp log handshake, close code, WebSocket send callback errors, endpoint logs và application ACK metrics.

### 20.3. Những lỗi thường gặp

| Triệu chứng | Nguyên nhân khả dĩ | Hướng xử lý |
|---|---|---|
| `IllegalStateException` khi send | Nhiều send operations chồng trên cùng Session | One outbound owner/per-session serial queue |
| Basic send bị kẹt | Slow consumer hoặc network nghẽn | Blocking timeout, không gửi trên critical thread |
| Async callback thất bại | Connection đóng, timeout hoặc network lỗi | Kiểm tra `SendResult.getException()`, cleanup |
| `Future.get` timeout nhưng peer vẫn có event | Chỉ hết thời gian thread chờ | Phân biệt get timeout và send timeout |
| `@OnMessage` không được gọi | Endpoint/URL sai, handshake fail, handler signature | Kiểm tra context path, handshake và deployment |
| Text lớn bị close 1009 | Receive buffer không đủ | Giới hạn payload, partial handler hoặc buffer phù hợp |
| Event sai thứ tự nghiệp vụ | Producers/queues không bảo toàn commit order | Sequence IDs, ordered producer |
| Memory tăng khi client chậm | Outbound queues không giới hạn | Bounded queue, overflow policy |
| Thread tăng khi broadcast | Basic send tuần tự/blocking | Async + bounded executor |
| Binary bị sai dữ liệu | Tái sử dụng ByteBuffer trước completion | Snapshot/ownership |
| Client reconnect mất message | WebSocket không replay | Durable event store, ACK và resume cursor |
| Idle connection bị cắt | Proxy/LB hoặc Tomcat idle timeout | Heartbeat, read/write idle settings |
| Socket còn trong singleton sau close | Thiếu cleanup | `@OnClose` loại registry/timers |
| Send success nhưng client chưa xử lý | Không có business ACK | Application ACK và idempotency |
| Browser kết nối bị từ chối | Origin/auth/TLS/WSS config | Kiểm tra handshake và security policy |
| Proxy trả 502 | Upstream không hỗ trợ/không route WebSocket | Kiểm tra proxy timeout và WebSocket config |

### 20.4. Kiểm tra handshake trước khi debug message

Với HTTP/1.1, status `101` cho biết Upgrade thành công, nhưng chưa chứng minh endpoint có thể gửi/nhận mọi message. `404` thường liên quan URL/context, `401/403` liên quan auth/policy, `400` có thể do handshake không hợp lệ, `502/504` có thể từ reverse proxy.

Sau handshake, dựa vào close code, send errors, queue metrics và application logs, không chỉ HTTP status.

## 21. Bài thực hành

### 21.1. Bài 1: Basic và Async echo

1. Deploy WAR với `BasicEchoEndpoint` và `AsyncEchoEndpoint`.
2. Mở URL đúng context path từ browser test.
3. Gửi message ngắn, nhận echo, đo send completion.
4. Quan sát Basic chờ hoàn tất ghi còn Async callback báo sau.
5. Thử gửi nhiều messages liên tiếp và xem khi có lỗi.
6. Không kết luận callback OK nghĩa là browser đã xử lý.

### 21.2. Bài 2: Binary và fragmented messages

1. Thêm endpoint nhận `ByteBuffer` và kiểm tra `remaining()`.
2. Gửi binary có kích thước nhỏ, so sánh bytes.
3. Tạo message lớn hơn default receive buffer của Tomcat.
4. Quan sát close code hoặc error.
5. Chuyển sang partial handler hoặc chỉnh buffer có giới hạn.
6. Dùng `BasicRemote.sendText(part, isLast)` gửi một message theo ba phần và xác minh chỉ có **một logical message**.

### 21.3. Bài 3: Concurrent sends

1. Tạo hai workers cùng gửi đến một Session.
2. Ghi lại lỗi/race/thứ tự thực tế, không giả định send song song an toàn.
3. Chuyển sang one outbound owner/per-session queue.
4. Đặt giới hạn queue bằng cả số event và bytes.
5. Thử overflow và ghi nhận chính sách xử lý.
6. Đóng connection khi còn pending sends rồi xác minh cleanup.

### 21.4. Bài 4: Slow client và timeout

1. Giảm tốc kết nối trong môi trường staging/lab.
2. Đo Basic send latency và số threads bị chờ.
3. Đặt `BLOCKING_SEND_TIMEOUT` trong Session.
4. Đặt `AsyncRemote.setSendTimeout` riêng.
5. So sánh với `Future.get(timeout)`, chứng minh chúng không giống nhau.
6. Giám sát queue depth và xử lý slow consumer.
7. Test idle timeout của Tomcat lẫn proxy/LB.

### 21.5. Bài 5: Business acknowledgment

1. Tạo event có message ID.
2. Client gửi ACK sau khi xử lý hoàn tất.
3. Server kiểm tra ACK thuộc authenticated client.
4. Mô phỏng mất kết nối trước và sau ACK.
5. Thiết kế replay từ durable store.
6. Gửi lại cùng ID và chứng minh xử lý idempotent.

### 21.6. Tiêu chí hoàn thành bài thực hành

Người học phải phân biệt được **send completion, receive callback và business ACK**, giải thích nguyên nhân concurrent-send lỗi, chứng minh receive buffer và queue có giới hạn, đọc được timeout/close code, và xử lý reconnect mà không nhân đôi sự kiện quan trọng.

## 22. Checklist production

Trước khi đưa WebSocket vào vận hành:

1. Đúng WebSocket API và Tomcat runtime; tránh đóng gói API xung đột vào WAR.
2. URL `ws/wss`, context path và proxy hỗ trợ WebSocket chính xác.
3. Dùng TLS/hostname validation, Origin policy và authentication phù hợp.
4. Authorization từng message/action/resource, không chỉ lúc handshake.
5. Có schema validation và giới hạn text/binary size.
6. Bảo vệ `@OnMessage` khỏi blocking work và flood.
7. Có rate limit theo user/tenant/client và quota connection.
8. Chọn Basic/Async theo đặc điểm tải thực tế.
9. Basic có timeout rõ ràng và không dùng trong vòng broadcast chặn lâu.
10. Async có callback/Future được giám sát khi cần.
11. Không gọi `Future.get` ngay trong callback để giả bất đồng bộ.
12. Phân biệt send timeout, Future wait timeout, idle timeout và proxy timeout.
13. Có một outbound sender/queue theo Session khi nhiều producer cùng gửi.
14. Queue bị giới hạn số message và bytes; có overflow policy.
15. Không chỉnh `ByteBuffer` trước khi async send hoàn tất.
16. Không interleave message khi dùng fragmented sends.
17. Có heartbeat/cleanup cho connection chết hoặc hết hạn.
18. Dọn Session registry, timers, subscriptions và pending work tại close.
19. Business event quan trọng có ID, ACK, retry/replay và idempotency.
20. Có metric connections, send latency, failures, queue depth và close codes.
21. Thử tải với slow consumers, concurrent sends, reconnect và server restart.
22. Đã đo heap, threads, GC, network egress và proxy connection limits.
23. Không log raw sensitive payload, tokens, cookie hoặc credential.
24. Có runbook rollback khi message protocol hoặc deployment thay đổi.

## 23. Tổng kết

**Đồng bộ** qua `RemoteEndpoint.Basic` nghĩa là lời gọi gửi chờ đến khi thao tác ghi vào kết nối hoàn tất theo WebSocket API. **Bất đồng bộ** qua `RemoteEndpoint.Async` trả về sớm và báo kết quả qua `Future` hoặc `SendHandler`; callback có thể chạy trên thread khác. Cả hai đều **không tự bảo đảm peer đã xử lý nội dung**, vì vậy hệ thống quan trọng cần ACK nghiệp vụ, message ID, durable replay và idempotency.

**Nhận WebSocket** trên Tomcat diễn ra theo callback `@OnMessage` hoặc `MessageHandler.Whole/Partial`. Whole-handler có thể cần buffer cả message, trong khi partial/streaming cho phép xử lý từng phần theo giới hạn đã thiết kế. Fragmented send tạo các phần của **một message**, không phải nhiều messages riêng.

Để vận hành ở quy mô lớn, việc chọn API chỉ là một bước. Các yếu tố quyết định tính ổn định gồm **concurrent-send coordination, per-session bounded queues, backpressure, timeout, lifecycle cleanup, authentication/authorization và observability**. Thiết kế rõ ràng các điều kiện này trước khi mở rộng WebSocket cho hàng nghìn kết nối.

## Tài liệu tham khảo

- [Apache Tomcat 11.0.29 – WebSocket How-To](https://tomcat.apache.org/tomcat-11.0-doc/web-socket-howto.html): triển khai WebSocket, blocking send timeout, read/write idle, close timeout và buffer defaults.
- [Apache Tomcat 11 – RemoteEndpoint.Basic Javadoc](https://tomcat.apache.org/tomcat-11.0-doc/websocketapi/jakarta/websocket/RemoteEndpoint.Basic.html): synchronous sends, partial sends và writer/stream.
- [Apache Tomcat 11 – RemoteEndpoint.Async Javadoc](https://tomcat.apache.org/tomcat-11.0-doc/websocketapi/jakarta/websocket/RemoteEndpoint.Async.html): Future, SendHandler, send timeout và async sends.
- [Apache Tomcat 11 – Session Javadoc](https://tomcat.apache.org/tomcat-11.0-doc/websocketapi/jakarta/websocket/Session.html): remote endpoints, receive buffer và Session lifecycle.
- [Jakarta WebSocket Specification](https://jakarta.ee/specifications/websocket/): chuẩn Jakarta WebSocket, endpoints, message handlers, encoders/decoders.
- [RFC 6455 – The WebSocket Protocol](https://www.rfc-editor.org/rfc/rfc6455): frames, messages, fragmentation, Ping/Pong và Close.
- [MDN – WebSocket Web API](https://developer.mozilla.org/en-US/docs/Web/API/WebSocket): WebSocket JavaScript, readyState, bufferedAmount, onmessage và send.




