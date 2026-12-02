# Đóng kết nối khi triển khai lại hoặc dừng instance

## 1. Vấn đề: WebSocket không kết thúc sau một request

Trong Apache Tomcat, ứng dụng Java web có thể sử dụng WebSocket để truyền thông tin hai chiều theo thời gian thực: chat, dashboard, thông báo, bảng điều khiển thiết bị hoặc tiến trình xử lý dài. Khác một request HTTP thông thường, kết nối WebSocket sau khi được thiết lập có thể tồn tại **nhiều phút hoặc nhiều giờ**.

Điều này tạo ra câu hỏi vận hành: khi một WAR được triển khai lại, Context bị reload, một Tomcat instance cần restart hoặc một Pod bị thay thế, chuyện gì xảy ra với các kết nối còn mở?

~~~text
Browser A ---- WebSocket lâu dài ----> Tomcat node A
Browser B ---- WebSocket lâu dài ----> Tomcat node A
Browser C ---- WebSocket lâu dài ----> Tomcat node B

                          Rolling deployment:
                          Node A cần ngừng phục vụ
                          nhưng A vẫn có client đang kết nối.
~~~

Nếu dừng node ngay, socket có thể bị cắt đột ngột. Client sẽ nhận sự kiện lỗi hoặc đóng bất thường, mất các bản tin đang truyền. Nếu giữ node mãi để chờ mọi WebSocket tự ngắt, quá trình triển khai có thể kéo dài vô hạn.

Vì vậy, phải thiết kế một **quy trình đóng kết nối có kiểm soát**: ngừng nhận kết nối mới, thông báo client khi có thể, thực hiện WebSocket close handshake, chờ trong một khoảng hữu hạn, rồi mới ngừng Context hoặc JVM. Client phải biết kết nối lại và đồng bộ trạng thái sau sự cố.

Bài học thuộc chương **WebSocket** của module Apache Tomcat, tập trung vào tương tác giữa vòng đời Servlet container, ứng dụng, reverse proxy/load balancer và client trong môi trường production.

## 2. WebSocket khác HTTP request thông thường như thế nào?

Một kết nối WebSocket phổ biến bắt đầu từ HTTP/1.1 Upgrade:

~~~http
GET /shop/ws/updates HTTP/1.1
Host: shop.example.com
Upgrade: websocket
Connection: Upgrade
Sec-WebSocket-Version: 13
Sec-WebSocket-Key: example-only-key
~~~

Nếu bắt tay hợp lệ, server có thể phản hồi:

~~~http
HTTP/1.1 101 Switching Protocols
Upgrade: websocket
Connection: Upgrade
Sec-WebSocket-Accept: example-only-value
~~~

Đây là **mẫu minh họa cấu trúc header**, không phải một cặp `Sec-WebSocket-Key`/`Sec-WebSocket-Accept` hợp lệ về giá trị để dùng thử thực tế.

Sau khi nâng cấp, HTTP connection trở thành luồng truyền các **WebSocket frame**. Một Servlet Filter hoặc HTTP readiness check chỉ chạy ở các HTTP request sẽ không tự động quản lý toàn bộ vòng đời các frame của kết nối đã nâng cấp.

| Tiêu chí | HTTP request/response | WebSocket |
|---|---|---|
| Vòng đời | Thường có một cặp request–response | Kết nối hai chiều sống lâu |
| Routing | Proxy có thể chọn backend theo từng request | Kết nối đã nâng cấp thường gắn vào backend đã chọn |
| Khi node ngừng | Request đang chạy cần drain | Phải đóng kết nối, ứng dụng client cần reconnect |
| Trạng thái | Có thể dựa vào HttpSession/database | Có thể có WebSocket Session và state theo connection |
| Health check | GET một endpoint ngắn | Phải kết hợp HTTP readiness với trạng thái WebSocket |

Lưu ý: WebSocket cũng có thể được thiết lập qua các cơ chế khác tùy HTTP version và proxy, ví dụ hỗ trợ extended CONNECT của HTTP/2. Không giả định mọi gateway và mọi phiên bản Tomcat đều có hành vi giống hệt HTTP/1.1 Upgrade; kiểm tra stack thực tế.

## 3. Các tình huống khiến kết nối phải đóng

| Tình huống | Điều thường xảy ra | Có thể đóng sạch không? |
|---|---|---|
| Người dùng đóng tab hoặc gọi `WebSocket.close()` | Client bắt đầu thủ tục đóng | Thường có cơ hội trao đổi close frame |
| Server chủ động đóng một session | Server gửi WebSocket close frame | Có cơ hội nếu mạng và socket còn hoạt động |
| Context bị reload hoặc WAR được redeploy | Vòng đời endpoint/classloader kết thúc | Phụ thuộc thời điểm và cách Tomcat dừng Context |
| Tomcat shutdown bình thường | Container dừng Connector/Context | Có thể chuẩn bị drain trước, nhưng không bảo đảm mọi frame đến được client |
| Process bị `kill -9`, JVM crash/OOM kill | Tiến trình không còn chạy | Không thể trông chờ callback hoặc close frame |
| Pod/container bị thay thế | Kubelet/runtime gửi tín hiệu rồi có thể kill cưỡng bức | Phụ thuộc preStop/grace period, proxy và logic app |
| Proxy idle timeout hoặc mạng đứt | Kết nối bị cắt bởi trung gian | Có thể không có close handshake đầy đủ |
| Load balancer đánh dấu node unhealthy | Ngừng cấp traffic mới theo policy | Kết nối đang mở có thể vẫn tồn tại hoặc bị cắt tùy sản phẩm |

**Không nên mặc định Tomcat sẽ gửi close code theo ý ứng dụng khi redeploy.** Nếu muốn client biết lý do “node bảo trì”, ứng dụng cần chủ động drain **trước** khi classloader, endpoint và Connector bị dừng. Các trường hợp chết đột ngột phải được xử lý bởi cơ chế reconnect và khôi phục trạng thái ở client.

## 4. WebSocket close handshake

Theo giao thức WebSocket, một phía có thể gửi **Close control frame**. Frame có thể chứa status code và reason ngắn. Bên còn lại thường phản hồi close frame nếu chưa gửi, rồi kết nối TCP được đóng theo quy tắc triển khai.

~~~text
Client                                      Tomcat
  |                                           |
  |<----- Close(code=1001, "Restart") --------|
  |                                           |
  |------ Close(code=1001) ------------------>|
  |                                           |
  |---------- TCP connection closes ---------|
  |                                           |
  v                                           v
Client onclose / application cleanup       @OnClose (nếu được gọi)
~~~

Đóng sạch giúp hai phía biết kết nối kết thúc có chủ đích, nhưng **lệnh gọi close ở phía server không cam kết client đã nhận được frame**. Socket có thể bị cắt giữa chừng, proxy có thể áp timeout, hoặc process bị kill trước khi frame được gửi hết.

WebSocket close frame là control frame có kích thước payload tối đa 125 byte; nếu chứa status code hai byte, chuỗi reason chỉ có tối đa **123 byte UTF-8**. Dùng lý do ngắn, không chứa stack trace, credential, thông tin cá nhân hay nội dung nhạy cảm.

Không sử dụng close frame như kênh bảo đảm gửi thông điệp nghiệp vụ cuối cùng. Những thông tin phải được nhận chắc chắn cần có acknowledgment, transaction hoặc cơ chế replay ở tầng ứng dụng.

## 5. Chọn close code đúng mục đích

| Mã | Tên/ý nghĩa | Khi nào cân nhắc |
|---|---|---|
| `1000` | Normal Closure | Kết thúc theo yêu cầu/luồng bình thường |
| `1001` | Going Away | Server dừng, node rời dịch vụ hoặc client rời trang |
| `1002` | Protocol Error | Lỗi giao thức WebSocket |
| `1003` | Unsupported Data | Không chấp nhận loại dữ liệu được gửi |
| `1008` | Policy Violation | Vi phạm chính sách ở tầng ứng dụng |
| `1009` | Message Too Big | Message lớn hơn giới hạn |
| `1011` | Internal Error | Server không thể tiếp tục do lỗi ngoài ý muốn |
| `1012` | Service Restart | Có đăng ký mã service restart; cần kiểm tra thư viện/client hỗ trợ |
| `1013` | Try Again Later | Server tạm thời không thể phục vụ; cần kiểm tra thư viện/client |
| `1006` | Abnormal Closure | Mã quan sát ở phía nhận khi mất kết nối bất thường; **không được gửi trên wire** |
| `1005`, `1015` | Giá trị dành riêng cho trạng thái không có code / lỗi TLS | **Không được gửi trong Close frame** |

Với thủ tục shutdown và redeploy, `1001 Going Away` là lựa chọn dễ hiểu và có khả năng tương thích tốt. Một hệ thống cũng có thể dùng `1012 Service Restart` nếu đã kiểm tra chính sách và client thực tế; đừng cho rằng mọi client sẽ tự động reconnect chỉ vì thấy 1012.

Các mã đóng không tạo cơ chế retry tự động tại browser. Ứng dụng client phải triển khai xử lý sự kiện `close` và quyết định thời điểm kết nối lại. Không dùng `1006` với `Session.close()`: đây là mã **dành riêng để mô tả đóng bất thường**, không phải code hợp lệ để truyền.

## 6. Vòng đời WebSocket API trên Tomcat

Khi triển khai endpoint bằng Jakarta WebSocket API:

~~~java
import jakarta.websocket.OnClose;
import jakarta.websocket.OnError;
import jakarta.websocket.OnMessage;
import jakarta.websocket.OnOpen;
import jakarta.websocket.Session;
import jakarta.websocket.server.ServerEndpoint;

@ServerEndpoint("/ws/updates")
public class UpdatesEndpoint {

    @OnOpen
    public void onOpen(Session session) {
        // Một WebSocket connection được thiết lập.
    }

    @OnMessage
    public void onMessage(String message, Session session) {
        // Xử lý message theo hợp đồng ứng dụng.
    }

    @OnClose
    public void onClose(Session session, jakarta.websocket.CloseReason reason) {
        // Dọn dẹp trạng thái connection.
    }

    @OnError
    public void onError(Session session, Throwable error) {
        // Ghi nhận lỗi theo chính sách, không lộ dữ liệu nhạy cảm.
    }
}
~~~

Các callback có ý nghĩa khác nhau:

- `@OnOpen`: khi kết nối được mở, có thể đăng ký connection với bộ theo dõi của ứng dụng.
- `@OnMessage`: khi nhận message; phải kiểm tra authorization và chính sách chấp nhận traffic.
- `@OnClose`: khi container báo kết nối đã đóng, dọn dẹp tài nguyên.
- `@OnError`: xử lý lỗi; **không mặc định mọi lỗi đều đồng nghĩa session đã đóng**.

WebSocket `Session` là đối tượng đại diện một kết nối WebSocket; **không phải** cùng đối tượng với `HttpSession` của Servlet. Không nên lưu toàn bộ live socket trong HttpSession rồi mong Tomcat serialize và khôi phục nó sau restart.

Các ví dụ `jakarta.websocket.*` phù hợp với nhánh Tomcat Jakarta (Tomcat 10+); nếu đang dùng Tomcat 9 và WebSocket API thế hệ Java EE, package tương ứng là `javax.websocket.*`. Phải chọn API đúng nhánh và không đóng gói implementation WebSocket xung đột với container.

## 7. @OnClose có luôn chạy khi redeploy không?

Không có một cam kết đáng tin cậy cho **mọi dạng kết thúc tiến trình**.

Trong một lần đóng bình thường, container có thể phát sinh callback `@OnClose` để ứng dụng dọn dẹp. Nhưng khi process bị kill cưỡng bức, crash hoặc mạng đứt bất thường, phía còn sống có thể chỉ phát hiện bằng timeout hoặc IO error. Không thể chạy một callback Java trong JVM đã ngừng hoạt động.

Ngay cả trong shutdown bình thường:

1. Framework/Context có thể bắt đầu stop trước khi mã nghiệp vụ nhận thông báo drain.
2. Một số kết nối có thể đang xử lý callback hoặc đang gửi message.
3. Reverse proxy có thể ngắt kết nối do timeout hoặc lỗi mạng.
4. Thời gian shutdown của service manager có thể hết trước khi tất cả connection đóng sạch.
5. Thứ tự lifecycle giữa WebSocket container, listener và các tài nguyên ứng dụng có thể ảnh hưởng khả năng gửi close frame.

Vì vậy, `@OnClose` nên được xem như **điểm dọn dẹp best-effort**, không phải hook có thể thay thế xử lý durable state. Với nghiệp vụ quan trọng, ghi thay đổi vào kho bền vững trước khi coi message đã xử lý xong, không chờ đến `@OnClose` để “commit” tất cả dữ liệu.

## 8. Trình tự shutdown có kiểm soát

Quy trình lý tưởng khi muốn ngừng một node đang phục vụ WebSocket:

~~~text
RUNNING
   |
   | 1. Bắt đầu drain có chủ đích
   v
DRAINING
   | 2. Readiness = NOT_READY
   | 3. Ngừng cấp kết nối mới từ proxy/load balancer
   | 4. Từ chối hoặc đóng ngay upgrade còn lọt vào
   | 5. Gửi Close(1001, "Server maintenance") đến connection đang mở
   |
   | 6. Chờ một khoảng hữu hạn cho close handshake / in-flight work
   v
STOPPING
   | 7. Tomcat dừng Context / Connector / JVM
   v
STOPPED
~~~

**Thứ tự quan trọng:** Nếu đợi đến lúc Container đã gỡ endpoint rồi mới gửi Close frame, ứng dụng có thể không còn cơ hội đóng chủ động. Nên có tín hiệu drain sớm hơn lệnh shutdown thực sự.

“Đợi tất cả WebSocket kết thúc tự nhiên” thường không khả thi; một kết nối có thể hoạt động nhiều giờ. Luôn đặt **grace period hữu hạn** và định nghĩa rõ sau thời hạn đó sẽ đóng cưỡng bức còn sót, đồng thời client phải xử lý sự cố.

Trong hệ thống có nhiều node, cập nhật từng node và xác minh những node còn lại có đủ năng lực nhận client reconnect. Đưa toàn bộ cluster về NOT_READY cùng lúc có thể tạo outage hoàn toàn.

## 9. Không nhận kết nối mới khi đang drain

Readiness ở trạng thái false giúp load balancer ngừng gửi request mới, nhưng việc thay đổi này **không có hiệu lực tức thì** trên mọi proxy. Có thể vẫn có request WebSocket Upgrade đến node đang drain vì:

- Health check chạy theo chu kỳ và có ngưỡng fail liên tiếp.
- Proxy/service discovery chưa cập nhật backend pool.
- Một client đang kết nối trực tiếp qua IP node.
- Một request đã vào TCP accept queue trước khi bắt đầu drain.

Do đó, ứng dụng cần một cơ chế **admission gate** cho WebSocket mới. Trước khi upgrade, một HTTP gateway hoặc lớp lọc phù hợp có thể trả `503 Service Unavailable` (nếu stack và thứ tự xử lý cho phép). Sau khi WebSocket handshake đã hoàn tất, callback `@OnOpen` có thể thấy trạng thái draining và chủ động gửi close frame.

Đừng khẳng định `@OnOpen` có thể đổi response đã được upgrade thành HTTP 503: khi callback được gọi, giao thức đã chuyển sang WebSocket. Trong trường hợp này, gửi close code phù hợp là giải pháp ở tầng WebSocket.

Hãy kiểm thử riêng hai kịch bản: upgrade **trước** thời điểm drain và upgrade đến **sau** khi drain bắt đầu.

## 10. Theo dõi các connection đang mở theo cách thread-safe

Muốn đóng chủ động mọi connection, ứng dụng cần biết những `jakarta.websocket.Session` nào còn đang hoạt động. Một registry scoped theo web application có thể dùng `ConcurrentHashMap.newKeySet()` và flag atomic.

Ví dụ lớp `WebSocketConnections` trong `WEB-INF/classes`:

~~~java
package com.example.ws;

import jakarta.websocket.CloseReason;
import jakarta.websocket.Session;
import java.io.IOException;
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.AtomicBoolean;

public final class WebSocketConnections {
    private static final Set<Session> ACTIVE = ConcurrentHashMap.newKeySet();
    private static final AtomicBoolean ACCEPTING = new AtomicBoolean(false);

    private WebSocketConnections() {}

    public static void start() {
        ACCEPTING.set(true);
    }

    public static boolean isAccepting() {
        return ACCEPTING.get();
    }

    public static boolean register(Session session) {
        if (!ACCEPTING.get()) {
            return false;
        }

        ACTIVE.add(session);

        // Kiểm tra lần hai để tránh race giữa register và beginDrain.
        if (!ACCEPTING.get()) {
            ACTIVE.remove(session);
            return false;
        }
        return true;
    }

    public static void unregister(Session session) {
        ACTIVE.remove(session);
    }

    public static int activeCount() {
        return ACTIVE.size();
    }

    public static void beginDrain() {
        ACCEPTING.set(false);

        CloseReason reason = new CloseReason(
            CloseReason.CloseCodes.GOING_AWAY, "Server maintenance");

        for (Session session : ACTIVE) {
            if (!session.isOpen()) {
                continue;
            }
            try {
                session.close(reason);
            } catch (IOException ignored) {
                // Trong hệ thống thật: ghi metric/log lỗi đã kiểm soát.
                // Không in session ID hoặc dữ liệu nhạy cảm.
            }
        }
    }

    public static void closeGoingAway(Session session) {
        if (!session.isOpen()) {
            return;
        }
        try {
            session.close(new CloseReason(
                CloseReason.CloseCodes.GOING_AWAY, "Server maintenance"));
        } catch (IOException ignored) {
            // Đường đóng best-effort.
        }
    }
}
~~~

Những lưu ý:

- `ConcurrentHashMap.newKeySet()` phù hợp để thêm/xóa session từ nhiều callback đồng thời.
- `ACCEPTING` là quyết định cho phép kết nối mới; **không tự chứng minh dependency ứng dụng đã sẵn sàng**.
- Kiểm tra lại cờ sau khi thêm vào registry để xử lý một race thông dụng.
- `Session.close()` có thể thất bại; thao tác này không cam kết peer đã nhận close frame.
- Registry ở đây sống trong **classloader của web application**, không chia sẻ giữa các Tomcat node và không bền qua restart.
- Trong production, nên có log/metric về close failure, thời gian drain, số kết nối còn lại, đồng thời tránh giữ tham chiếu socket trong static class của Tomcat common library.

Đây là mẫu minh họa cơ chế drain cho bài học. Một triển khai quy mô lớn còn cần ngân sách thời gian, cách xử lý callback đang chạy và kiểm soát số thao tác close đồng thời để tránh ngưng trệ.

## 11. Đăng ký và gỡ connection trong @ServerEndpoint

Endpoint có thể phối hợp với registry như sau:

~~~java
package com.example.ws;

import jakarta.websocket.CloseReason;
import jakarta.websocket.OnClose;
import jakarta.websocket.OnError;
import jakarta.websocket.OnMessage;
import jakarta.websocket.OnOpen;
import jakarta.websocket.Session;
import jakarta.websocket.server.ServerEndpoint;

@ServerEndpoint("/ws/updates")
public class UpdatesEndpoint {

    @OnOpen
    public void onOpen(Session session) {
        if (!WebSocketConnections.register(session)) {
            WebSocketConnections.closeGoingAway(session);
        }
    }

    @OnMessage
    public void onMessage(String payload, Session session) {
        if (!WebSocketConnections.isAccepting()) {
            WebSocketConnections.closeGoingAway(session);
            return;
        }

        // Xử lý message theo hợp đồng nghiệp vụ.
        // Dữ liệu cần durable phải được ghi và ACK riêng.
    }

    @OnClose
    public void onClose(Session session, CloseReason reason) {
        WebSocketConnections.unregister(session);
    }

    @OnError
    public void onError(Session session, Throwable cause) {
        // Không chắc @OnError đồng nghĩa @OnClose.
        // Theo dõi lỗi; cleanup khi connection thực sự đóng.
        if (session != null && !session.isOpen()) {
            WebSocketConnections.unregister(session);
        }
    }
}
~~~

Khi drain bắt đầu, `@OnMessage` không nhận thêm công việc nghiệp vụ mới. Nhưng các request/callback **đã bắt đầu trước đó** vẫn có thể đang chạy. Chúng cần cơ chế hoàn tất hoặc hủy theo ngân sách thời gian, không chỉ đọc một `AtomicBoolean`.

Ví dụ cũng chưa có authentication/authorization, validation payload, giới hạn message size hoặc logic subscription: đó là các lớp phải bổ sung trước khi dùng cho hệ thống thật. Đừng echo, broadcast hoặc ghi dữ liệu không tin cậy mà không kiểm tra quyền truy cập.

## 12. Kết hợp với ServletContextListener

Một `ServletContextListener` có thể khởi tạo flag và thực hiện dọn dẹp best-effort khi Context dừng:

~~~java
package com.example.ws;

import jakarta.servlet.ServletContextEvent;
import jakarta.servlet.ServletContextListener;
import jakarta.servlet.annotation.WebListener;

@WebListener
public class WebSocketLifecycle implements ServletContextListener {

    @Override
    public void contextInitialized(ServletContextEvent event) {
        WebSocketConnections.start();
    }

    @Override
    public void contextDestroyed(ServletContextEvent event) {
        WebSocketConnections.beginDrain();
    }
}
~~~

Ưu điểm là registry gắn với vòng đời ứng dụng và có một phương án dọn dẹp khi Context stop. Nhưng **chỉ dùng `contextDestroyed()` là chưa đủ cho graceful drain**: lúc callback chạy, container có thể đã tiến hành đóng một số WebSocket connection, proxy có thể đã cắt kết nối, và không còn ngân sách thời gian để chờ close handshake.

Với deployment có kiểm soát, nên có một tín hiệu trước shutdown gọi `beginDrain()` **sớm hơn** thông qua cơ chế nội bộ được bảo vệ (orchestrator, lifecycle controller hoặc admin API hạn chế nghiêm ngặt). Listener chỉ là lớp dự phòng.

Nếu tạo một API kiểu `POST /internal/drain`, phải giới hạn bằng mạng nội bộ, authentication/authorization phù hợp, CSRF policy theo mô hình gọi và audit. Không để client Internet có thể kích hoạt drain toàn bộ node.

## 13. Race condition: drain và mở connection cùng lúc

Xem hai luồng:

~~~text
Thread A: @OnOpen                     Thread B: beginDrain()
  kiểm tra ACCEPTING == true            |
  |                                     |
  |                                     ACCEPTING = false
  ACTIVE.add(session)                   |
  kiểm tra ACCEPTING lần hai            |
  -> false, reject & close              duyệt ACTIVE và đóng
~~~

Nếu chỉ kiểm tra flag **một lần trước khi add**, có thể có session được thêm sau khi thread drain đã duyệt xong, rồi còn mở khi toàn bộ Context chuẩn bị dừng. Kiểm tra sau khi add giúp giảm race phổ biến đó.

Tuy nhiên, bài toán kết thúc hoàn toàn còn gồm:

- Các callback `@OnMessage` đang chạy.
- Các phép gửi bất đồng bộ vẫn nằm trong queue.
- Những session đã nhận close nhưng chưa hoàn tất handshake.
- Tài nguyên theo user/channel đang được dọn dẹp.
- Tín hiệu dừng có thể bị gọi nhiều lần từ orchestrator và Context listener.

`beginDrain()` nên **idempotent**: gọi hai lần không tạo tác dụng nguy hiểm. Cờ ACCEPTING=false và việc close lặp lại với kiểm tra isOpen là nền tảng, nhưng một hệ thống có tải lớn vẫn cần logic phù hợp cho các thao tác gửi, queue và resource cleanup.

Không nên chờ vô hạn bằng một vòng lặp `while(activeCount() != 0)` trong callback lifecycle. Hãy đặt deadline và để service manager có thể hoàn thành quá trình dừng.

## 14. Readiness và drain phải đồng bộ

Một health endpoint có thể phản ánh admission state, ví dụ:

~~~java
package com.example.ws;

import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;

@WebServlet("/internal/health/ready")
public class ReadinessServlet extends HttpServlet {

    @Override
    protected void doGet(HttpServletRequest request,
                         HttpServletResponse response) throws IOException {

        response.setHeader("Cache-Control", "no-store");
        response.setContentType("text/plain; charset=UTF-8");

        boolean ready = WebSocketConnections.isAccepting();
        response.setStatus(ready
            ? HttpServletResponse.SC_OK
            : HttpServletResponse.SC_SERVICE_UNAVAILABLE);
        response.getWriter().write(ready ? "READY" : "NOT_READY");
    }
}
~~~

Ở ví dụ này, READY chỉ phản ánh **ứng dụng cho phép tiếp nhận WebSocket mới**. Trong production, cần kết hợp với trạng thái bootstrap và dependency thiết yếu. Không để listener đánh dấu ACCEPTING=true quá sớm rồi trả READY khi database hoặc message broker cần thiết chưa khởi tạo.

Một trình tự deployment phù hợp:

1. Node mới startup, readiness ban đầu NOT_READY.
2. Khởi tạo ứng dụng hoàn tất, bật tiếp nhận và readiness READY.
3. Node cũ bắt đầu drain, readiness chuyển NOT_READY **trước** stop.
4. Proxy ngừng chuyển kết nối mới tới node cũ sau thời gian propagation.
5. Node cũ chủ động close WebSocket, chờ hữu hạn, rồi stop.

Đừng nhầm liveness với readiness. Khi node đang drain, JVM vẫn khỏe và liveness nên có thể thành công; không nên làm orchestrator restart node chỉ vì readiness chuyển false theo chủ đích.

## 15. WebSocket close frame có phải thông báo “server sẽ quay lại” không?

Một close code `1001` hoặc `1012` cho client biết kết nối kết thúc, nhưng không cam kết:

- Khi nào instance hoặc cluster sẽ phục vụ lại.
- Client reconnect đến đúng node cũ.
- Session server-side hoặc subscription state còn tồn tại.
- Message đang gửi được xử lý thành công.
- Client tự động dùng exponential backoff.

Nếu muốn hỗ trợ trải nghiệm tốt hơn, ứng dụng có thể gửi **một message ở tầng nghiệp vụ** như `{"type":"server_draining"}` trước khi close. Nhưng message đó cũng không được bảo đảm đến client nếu không có acknowledgment, và có nguy cơ bị trễ sau queue.

Đối với dữ liệu cần độ tin cậy, hãy dùng protocol ứng dụng có message ID, sequence và ACK; message báo drain chỉ là tín hiệu giúp client quyết định reconnect sớm, không thay thế lưu trạng thái bền vững.

Không đưa server IP nội bộ, node secret, access token hoặc chi tiết triển khai vào close reason. Dữ liệu gửi cho browser phải được coi là có thể quan sát công khai bởi người dùng.

## 16. Gửi message và backpressure trong lúc shutdown

Một WebSocket server có thể vẫn đang phát stream dữ liệu khi nhận tín hiệu drain:

~~~text
Producer -> outbound queue -> WebSocket Session -> Proxy -> Client
                       ^
                       |
                beginDrain()
~~~

Nếu chỉ gọi `Session.close()` mà không xử lý queue, một số message có thể bị mất, bị gửi sau khi close bắt đầu hoặc gây exception. Chính sách phù hợp tùy ý nghĩa dữ liệu:

- **Notification không quan trọng:** có thể drop khi drain, client tải snapshot mới sau reconnect.
- **Event cần xử lý ít nhất một lần:** ghi vào durable queue/log trước, có ID/ACK và replay.
- **Lệnh giao dịch:** cần transaction/idempotency; không lấy WebSocket send-complete làm bằng chứng nghiệp vụ đã commit.
- **Stream tốc độ cao:** dừng producer, giới hạn queue, đóng stream trong deadline và đo số message bị drop.

WebSocket BasicRemote/AsyncRemote có mô hình gửi khác nhau; send bất đồng bộ có callback/timeout riêng. Đừng giả định việc enqueue send đã nghĩa là peer nhận message. Việc đóng connection đồng thời với gửi cũng cần serialization/concurrency theo API đang dùng.

Khi hệ thống bị overload, không đợi queue vô hạn hoặc nhân số thread gửi đóng hàng chục nghìn socket mà không có giới hạn. Có thể đóng theo batch và đo thời gian nếu cần, nhưng deadline shutdown phải rõ ràng.

## 17. Timeout, ping/pong và kết nối “mồ côi”

Mạng có thể đứt mà một đầu chưa biết; đặc biệt qua NAT, firewall hoặc proxy. Nếu không có cơ chế phát hiện, registry có thể giữ connection được cho là mở quá lâu.

Các lớp timeout liên quan:

| Cơ chế | Mục đích | Lưu ý |
|---|---|---|
| WebSocket idle timeout | Đóng connection không có hoạt động theo policy container | Cần kiểm tra semantics và giá trị cấu hình |
| WebSocket Ping/Pong | Phát hiện peer còn phản hồi và giữ connection qua proxy phù hợp | Có timeout/heartbeat ở tầng ứng dụng |
| Proxy read/idle timeout | Giới hạn thời gian không có dữ liệu giữa proxy và backend | Có thể đóng WebSocket trước server |
| TCP keepalive | Kiểm tra sức khỏe kết nối TCP ở cấp hệ điều hành | Thường không đủ nhanh/chi tiết cho SLO ứng dụng |
| Application heartbeat | Ghi nhận client/subscription còn có ý nghĩa | Không được triển khai bằng truy vấn nặng |

Jakarta WebSocket API có `Session.setMaxIdleTimeout(long)` với đơn vị mili giây:

~~~java
@OnOpen
public void onOpen(Session session) {
    session.setMaxIdleTimeout(15 * 60 * 1000L);
}
~~~

Đoạn riêng lẻ này chỉ minh họa API; trong endpoint thực phải **kết hợp** với đăng ký registry và kiểm tra drain đã trình bày ở trên, không thay thế callback `@OnOpen` nguyên mẫu bằng một callback thứ hai.

Timeout 15 phút là giá trị minh họa. Nếu ứng dụng có khoảng im lặng dài theo thiết kế, điều chỉnh chính sách heartbeat và timeout. Không tắt timeout vô hạn chỉ để giấu việc client không được reconnect đúng cách.

Khi shutdown, không trông chờ đợi idle timeout kết thúc mọi connection; hãy chủ động đóng theo deadline.

## 18. Client phải tự reconnect có kiểm soát

Browser WebSocket API phát sự kiện `close`, nhưng **không tự động reconnect**. Ứng dụng frontend cần xây dựng trạng thái kết nối:

~~~text
DISCONNECTED
      |
      | connect
      v
CONNECTING --success--> CONNECTED
      |                       |
      | timeout/error         | close / network error
      v                       v
WAIT_BACKOFF <----------- DISCONNECTED
      |
      | retry with backoff + jitter
      v
CONNECTING
~~~

Yêu cầu:

1. Có timeout/điều kiện cho mỗi lần connect, không loop liên tục.
2. Dùng exponential backoff với jitter để hàng nghìn client không reconnect cùng lúc.
3. Giới hạn backoff tối đa; có thể đặt giới hạn số lần thử tùy ứng dụng.
4. Dừng reconnect khi user logout, chuyển trang hoặc ứng dụng không còn cần connection.
5. Làm mới token/cookie xác thực theo policy, không dùng lại token hết hạn vô hạn.
6. Sau reconnect, tái đăng ký subscription và đồng bộ trạng thái cần thiết.
7. Nếu client có nhiều tab, cân nhắc số WebSocket connection trên mỗi user.

Trong production có hàng chục nghìn client, một lần restart node có thể khiến nhiều kết nối đồng thời bị đóng. Nếu tất cả client reconnect ngay lập tức, **reconnect storm** có thể làm node mới quá tải dù CPU đang nhàn trước đó.

## 19. Ví dụ JavaScript reconnect với backoff và jitter

Mẫu đơn giản cho frontend; để dễ hiểu, ví dụ chưa bao gồm token refresh, subscription hoặc thông báo UI:

~~~javascript
const url = "wss://shop.example.com/shop/ws/updates";
let socket = null;
let stopped = false;
let retry = 0;
let retryTimer = null;

function connect() {
    if (stopped) return;

    socket = new WebSocket(url);

    socket.onopen = () => {
        retry = 0;
        console.info("WebSocket connected");
        // Gửi yêu cầu subscribe/khôi phục cursor nếu cần.
    };

    socket.onmessage = (event) => {
        // Kiểm tra schema, sequence và phân loại message.
        console.info("WebSocket event received");
    };

    socket.onclose = (event) => {
        if (stopped) return;

        // Không tự động retry mọi trường hợp vi phạm chính sách.
        if (event.code === 1008) {
            console.warn("Policy violation; user action required");
            return;
        }

        const base = Math.min(30000, 1000 * (2 ** Math.min(retry++, 5)));
        const delay = Math.floor(Math.random() * base);
        retryTimer = setTimeout(connect, delay);
    };

    socket.onerror = () => {
        // Browser thường không cung cấp chi tiết mạng đầy đủ.
        // onclose sẽ điều phối retry để tránh lập lịch hai lần.
    };
}

function stop() {
    stopped = true;
    clearTimeout(retryTimer);

    if (socket &&
        (socket.readyState === WebSocket.OPEN ||
         socket.readyState === WebSocket.CONNECTING)) {
        // close() trong CONNECTING có thể có hành vi riêng theo browser.
        socket.close(1000, "Client leaving");
    }
}

connect();
~~~

Trong một frontend thật:

- Không in `event.data` hoặc cookie/token nhạy cảm vào log.
- Đảm bảo chỉ có một reconnect timer; tránh tạo hai WebSocket khi event đua nhau.
- Có trạng thái UI offline/reconnecting và cơ chế hủy khi component bị unmount.
- Với close `1001` hoặc `1012` có thể reconnect theo policy, nhưng không retry vô hạn khi nhận lỗi authentication/authorization.
- Nếu tab bị ẩn hoặc thiết bị offline, có thể tạm trì hoãn retries.
- Kiểm tra khả năng gửi message trước khi gọi `socket.send()`, không giả định readyState luôn OPEN.

Ví dụ có backoff ngẫu nhiên đơn giản để giảm đồng bộ. Với hệ thống có nhiều client, có thể cần thêm giới hạn tổng thời gian retry, jitter loại khác, thông tin backoff từ server và cơ chế circuit breaker.

## 20. Kết nối lại không đồng nghĩa khôi phục message

WebSocket transport không tự lưu lại những message đã bị mất lúc socket ngắt. Nếu server gửi event `#104` trong lúc client rớt mạng và client chỉ nhận đến `#103`, việc reconnect thành công **không làm event #104 tự xuất hiện trở lại**.

Một protocol nghiệp vụ nên có thể hỗ trợ:

~~~json
{
  "type": "event",
  "stream": "orders",
  "sequence": 104,
  "eventId": "evt-104",
  "payload": {
    "orderId": "order-42",
    "status": "READY"
  }
}
~~~

Client ghi nhận sequence/event ID đã xử lý và gửi yêu cầu resume:

~~~json
{
  "type": "subscribe",
  "stream": "orders",
  "afterSequence": 103
}
~~~

Server đọc durable event log hoặc snapshot từ nguồn có thẩm quyền rồi gửi lại các event còn thiếu. Nếu retention đã hết, server có thể yêu cầu client tải snapshot mới và tiếp tục từ cursor mới.

Một số nguyên tắc:

- Sequence phải có phạm vi xác định (theo stream, partition, user hay aggregate).
- Dedupe các event được gửi lại để tránh xử lý trùng.
- Chỉ trả dữ liệu sau khi xác thực/kiểm tra quyền subscription.
- Dùng idempotency cho thao tác có side effect.
- Không coi số message được `sendText` là số message đã được client xử lý.

Đặc biệt, gửi close frame 1001 không bảo đảm các message outbound ngay trước đó đã được client nhận. Độ bền phải nằm ở giao thức ứng dụng/kho dữ liệu, không nằm ở thủ tục đóng transport.

## 21. HttpSession và WebSocket Session sau redeploy

Hai trạng thái cần phân biệt:

| Loại trạng thái | Thuộc thành phần nào | Qua redeploy/restart |
|---|---|---|
| `jakarta.websocket.Session` | Kết nối WebSocket đang mở | Kết nối không thể “chuyển” nguyên trạng sang JVM khác |
| `jakarta.servlet.http.HttpSession` | Session quản lý bởi Servlet container | Có thể được lưu/khôi phục trong điều kiện Manager hỗ trợ |
| Subscription list trong heap | Application/endpoint/service | Mất khi classloader/process bị gỡ nếu không có store |
| Cursor/sequence trong durable store | Database/message broker/event store | Có thể đọc lại sau restart nếu store còn và schema tương thích |
| Cookie `JSESSIONID` | Client | Có thể vẫn tồn tại, nhưng không tạo lại WebSocket cũ |

Với WebSocket, browser phải **thiết lập một kết nối mới** sau restart. Ngay cả khi HttpSession được Tomcat phục hồi, socket cũ không thể tiếp tục từ TCP sequence trước đó.

Nếu cần duy trì danh sách room hoặc subscription, client phải subscribe lại hoặc server tải quyền/subscription từ store sau handshake mới. Kiểm tra authorization lại; không coi route/cookie cũ là bằng chứng vô điều kiện cho mọi subscription.

Trong Tomcat 9 dùng API `javax.websocket`/`javax.servlet`, còn Tomcat Jakarta dùng namespace `jakarta.*`. Tương thích class/serialization khi nâng WAR cũng là vấn đề khác với reconnect.

## 22. Load balancer và kết nối đã nâng cấp

Sau WebSocket handshake, một kết nối thường được proxy giữ tới **một backend** đến khi đóng. Không thể chuyển một WebSocket connection đang mở sang một backend khác chỉ bằng thay đổi thuật toán load balancing.

~~~text
Browser ---- WebSocket #1 ----> Proxy ----> Tomcat A
                                      |
             Node A removed from pool |
                                      v
                        Existing socket may remain,
                        or proxy may disconnect it,
                        depending on infrastructure.
~~~

Health check có thể ngừng cấp kết nối mới cho A, nhưng **không nhất thiết** cắt ngay các WebSocket connection cũ. Một số load balancer có thời gian connection draining/termination timeout; một số proxy có cách xử lý riêng khi upstream bị stop.

Vì vậy cần hai phần:

1. **Routing drain:** ngừng cấp kết nối mới.
2. **Connection drain:** ứng dụng hoặc proxy chủ động kết thúc kết nối đã nâng cấp trong ngân sách hữu hạn.

Nếu chỉ làm bước 1, rolling deployment có thể chờ mãi các connection cũ. Nếu chỉ làm bước 2, client reconnect có thể bị gửi lại đúng node đang dừng. Hai bước phải phối hợp.

## 23. Sticky session không chuyển được WebSocket đang mở

`jvmRoute` và sticky session giúp định tuyến các HTTP/WebSocket **handshake mới** hoặc request sau đó đến backend mong muốn. Chúng không “di chuyển” một TCP connection đã nâng cấp.

Ví dụ:

- Kết nối `WS#1` đang mở trên Tomcat A.
- Tomcat A bắt đầu drain và gửi close 1001.
- Browser reconnect tạo `WS#2`.
- Proxy quyết định backend mới (có thể B); nếu cookie/route vẫn trỏ A, cần failover policy.
- Tomcat B cần khôi phục identity, subscription và event cursor từ nguồn phù hợp.

Nếu state chỉ nằm trong heap A, B không thể biết đầy đủ các subscription cũ. Một hệ thống muốn reconnect không mất thông tin cần thiết kế state sharing hoặc yêu cầu client gửi lại subscription/sequence.

Trong autoscaling, route ID không nên phụ thuộc duy nhất vào một Pod đã biến mất. Không để retry của client bị khóa cứng vào node không còn READY vì cookie affinity cũ.

## 24. Tomcat WAR redeploy và classloader

Khi một WAR được redeploy, Tomcat dừng Context cũ và tạo vòng đời cho phiên bản mới. Những endpoint WebSocket, listener và static registry thuộc classloader ứng dụng cũ sẽ không còn là nền tảng để tiếp tục kết nối.

Điều cần lưu ý:

- Không mong WebSocket connection sống qua lần thay classloader của Context.
- Không giữ tham chiếu `jakarta.websocket.Session` trong singleton/JAR đặt tại `$CATALINA_BASE/lib` tồn tại lâu hơn webapp; có thể gây **classloader leak**.
- Không để custom thread, scheduled executor hoặc timer của ứng dụng tiếp tục chạy khi Context đã stop.
- Đóng publisher/subscriber, listener với message broker và các tài nguyên liên quan khi drain.
- Kiểm tra Tomcat logs về thread leak, classloader retention, endpoint close errors và các worker chưa dừng.

Cấu hình `autoDeploy=true` có thể khiến thay WAR trên đĩa kích hoạt redeploy khi Tomcat đang chạy. Nếu chưa drain WebSocket trước đó, kết nối có thể bị cắt bất ngờ. Đối với ứng dụng có nhiều connection dài hạn, nên dùng quy trình rollout có kiểm soát thay vì copy WAR trực tiếp vào appBase trong lúc đang phục vụ.

Nếu chỉ sửa một JSP hoặc resource rồi làm reload Context, cần xem đây cũng là một sự kiện có thể ảnh hưởng WebSocket; không giả định reload sẽ giữ được các kết nối WebSocket cũ.

## 25. Đóng kết nối trong Kubernetes

Với Tomcat chạy trong Pod, dừng thường liên quan đến endpoint removal, `preStop`, SIGTERM và `terminationGracePeriodSeconds`. Các sự kiện không bảo đảm mọi hệ thống edge/load balancer cùng cập nhật ngay lập tức.

Một trình tự mong muốn:

~~~text
Deployment controller requests Pod termination
              |
              v
Pod no longer eligible for new routing
              |
              v
preStop / application drain signal
              |
              +-- readiness NOT_READY
              +-- stop new WebSocket admissions
              +-- Close(1001) existing connections
              +-- short bounded drain wait
              |
              v
SIGTERM and Tomcat graceful stop
              |
              v
Grace period expires -> forced termination if not finished
~~~

Kubernetes có quy tắc cụ thể về thứ tự/timing của lifecycle hook và tín hiệu TERM: ngân sách grace bắt đầu liên quan đến lúc Pod bắt đầu termination, **bao gồm cả thời gian chạy preStop**. Vì vậy, không cộng thời gian preStop và grace period như hai ngân sách độc lập.

Ví dụ fragment cấu hình (script được giả định do dự án cung cấp và bảo vệ):

~~~yaml
spec:
  terminationGracePeriodSeconds: 45
  containers:
    - name: tomcat
      image: registry.example.com/shop-tomcat:approved-version
      lifecycle:
        preStop:
          exec:
            command:
              - /bin/sh
              - -c
              - /opt/app/bin/start-drain-and-wait.sh
~~~

Script `start-drain-and-wait.sh` là **placeholder**, chưa được cung cấp trong bài; để chạy thật, nó phải tồn tại trong image, có quyền thực thi và gọi cơ chế drain nội bộ được xác thực, sau đó chờ theo deadline. Không tự tạo một HTTP endpoint drain public để script có thể gọi dễ dàng.

Thời gian 45 giây là ví dụ; cần đo thực tế proxy propagation, số connection, chi phí close và thời gian JVM stop để chọn ngân sách. WebSocket kéo dài hàng giờ không thể được giữ nguyên chỉ bằng tăng terminationGracePeriodSeconds lên rất lớn.

## 26. Docker, systemd và service manager

Trên VM/service manager, một đợt bảo trì có thể dùng quy trình:

1. Đặt node thành DRAINING qua orchestrator hoặc kênh vận hành nội bộ được bảo vệ.
2. Chờ proxy/LB không cấp kết nối mới.
3. Chủ động close WebSocket trong thời gian hữu hạn.
4. Gửi lệnh stop bình thường tới Tomcat.
5. Chờ log xác nhận Context và process ngừng.
6. Nếu quá deadline, service manager có thể kill cưỡng bức theo policy.

Với systemd, `TimeoutStopSec` có thể ảnh hưởng thời gian service có để dừng. Với Docker, `docker stop` hoặc runtime tương ứng có timeout riêng trước khi gửi SIGKILL. Những tham số này phải được xem cùng thời gian drain; **tăng timeout của service manager không tự bổ sung logic close WebSocket**.

Trong Windows service, container runtime hoặc cloud orchestrator, tên tín hiệu/đường quản lý stop có thể khác; nguyên tắc vẫn là **drain trước, dừng tiến trình sau**.

Nếu quy trình rollout không thể gửi thông điệp drain trước shutdown, client reconnect an toàn là yêu cầu bắt buộc vì kết nối có thể kết thúc bất thường.

## 27. Reverse proxy cần cấu hình hỗ trợ WebSocket

Một reverse proxy HTTP/1.1 cần chuyển tiếp đúng các header Upgrade/Connection và giữ upstream connection đủ lâu. Ví dụ Nginx **minh họa cấu trúc**:

~~~nginx
# Đặt trong http context.
map $http_upgrade $connection_upgrade {
    default upgrade;
    ''      close;
}

upstream tomcat_ws {
    server 10.20.10.11:8080;
    server 10.20.10.12:8080;
}

server {
    listen 443 ssl;
    server_name shop.example.com;

    # Cấu hình certificate và policy TLS được quản lý riêng.

    location /shop/ws/ {
        proxy_pass http://tomcat_ws;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection $connection_upgrade;
        proxy_set_header Host $host;
        proxy_read_timeout 3600s;
    }
}
~~~

Đây chưa phải cấu hình production đầy đủ. Cần bổ sung TLS, mạng backend, forwarded headers tin cậy, authentication, limits, timeout, logging và chiến lược draining. Giá trị `proxy_read_timeout 3600s` chỉ minh họa; phải phù hợp heartbeat và yêu cầu ứng dụng.

Nếu reverse proxy có idle timeout ngắn hơn khoảng im lặng của WebSocket, kết nối có thể bị cắt như lỗi ngẫu nhiên. Khi đó, xem xét ping/pong hoặc application heartbeat với giới hạn hợp lý thay vì tăng timeout vô hạn.

Khi áp dụng rolling restart của proxy, cũng phải xem xét **client–proxy connection**. Tomcat có thể đang chạy khỏe nhưng WebSocket vẫn đứt nếu proxy được nâng cấp, instance load balancer thay đổi hoặc TLS connection bị ngắt.

## 28. Quy trình rollout nhiều node

Ví dụ cluster có ba node Tomcat A/B/C:

~~~text
START:   A READY, B READY, C READY

Drain A:
         A NOT_READY, B READY, C READY
         Close existing WebSockets on A
         Clients reconnect to B/C
         Deploy new WAR on A

Verify A:
         A READY with new version
         Confirm handshake, subscription and event replay

Continue:
         Drain B -> deploy B -> verify
         Drain C -> deploy C -> verify
~~~

Trước khi rollout:

- Đảm bảo node còn lại đủ sức chịu **reconnect burst**.
- Kiểm tra client mới và cũ tương thích với message schema và authentication.
- Nếu bản cũ và mới chạy song song, không thay đổi protocol format đột ngột.
- Thử canary bằng một nhóm connection nhỏ trước.
- Đặt timeout/threshold để tránh đánh dấu tất cả node NOT_READY cùng lúc.
- Có phương án rollback artifact và tương thích event schema khi cần.

Khi blue/green deployment, không chỉ chuyển HTTP request routing; hãy định nghĩa cách kết nối WebSocket đang mở ở môi trường cũ được drain, cách client chuyển sang môi trường mới và cách đồng bộ event cursor.

Với một số ứng dụng không thể chịu dù chỉ vài giây reconnect, WebSocket trực tiếp trên từng app node có thể không phải mô hình phù hợp; xem xét một lớp real-time gateway/streaming service có vòng đời riêng và state được chia sẻ.

## 29. Quan sát đóng kết nối: metric và log

Các chỉ số hữu ích:

| Tín hiệu | Câu hỏi vận hành |
|---|---|
| Active WebSocket connections theo node | Node còn bao nhiêu kết nối khi bắt đầu stop? |
| WebSocket opens/closes theo thời gian | Có burst disconnect/reconnect sau deploy? |
| Close codes quan sát được | Bao nhiêu lần 1000/1001/1011/1006? |
| Clean close vs abnormal close | Client có nhận handshake đóng hợp lệ? |
| New upgrade attempts during drain | LB/proxy còn chuyển connection vào node cũ? |
| Drain duration và remaining sessions | Deadline có đủ không, connection nào còn kẹt? |
| Outbound queue depth, send timeout | Backpressure có làm shutdown chậm? |
| Reconnect attempts và latency | Client có tạo reconnect storm? |
| Replay gap/missed event count | Trạng thái sau reconnect có đồng bộ được không? |
| Proxy 502/503, upstream resets | Lỗi xảy ra ở proxy hay Tomcat? |

Mã `1006` nếu được client báo thường thể hiện đóng bất thường; nó không phải close frame do Tomcat gửi. Vì vậy, metric “server sent 1006” là dấu hiệu đo lường sai.

Log nên có timestamp, node ID, deployment version, connection correlation ID độc lập và loại close, **không cần raw JSESSIONID hay token**. Giới hạn cardinality của metric label; không dùng per-user/per-socket ID làm label Prometheus.

Ngoài ứng dụng, xem cả proxy logs, Catalina logs, JVM/GC, CPU và sự kiện từ orchestrator. Nếu client rớt kết nối vì load balancer idle timeout, chỉ đọc Tomcat endpoint log có thể không đủ để phát hiện nguyên nhân.

## 30. Bài thực hành: kiểm thử drain WebSocket

**Mục tiêu:** xác nhận một Tomcat node ngừng nhận kết nối mới và đóng các connection hiện hữu bằng close code phù hợp trước khi redeploy, trong một môi trường staging thuộc quyền quản trị.

### Chuẩn bị

1. Tạo một WAR với `@ServerEndpoint("/ws/updates")`, registry và listener ở các ví dụ trên.
2. Có cơ chế **chủ động** gọi `WebSocketConnections.beginDrain()` từ orchestrator nội bộ, không công khai Internet.
3. Có readiness endpoint trả 503 khi đang drain.
4. Triển khai cùng một WAR trên ít nhất hai Tomcat node phía sau proxy, nếu muốn thử failover.
5. Chuẩn bị một client WebSocket có thể hiển thị close code, `wasClean` và thời gian reconnect.
6. Nếu thử session, chỉ dùng tài khoản và dữ liệu giả.

### Kiểm tra bình thường

- Kết nối WebSocket, xác nhận `@OnOpen` tăng active count.
- Gửi một message hợp lệ, xác nhận phía server xử lý theo contract.
- Client chủ động close 1000; kiểm tra `@OnClose`, active count trở về mức ban đầu.
- Kiểm tra readiness trả 200 khi ứng dụng đã bootstrap và nhận connection mới.

### Kiểm tra drain

1. Mở vài WebSocket connection và giữ chúng hoạt động.
2. Gọi tín hiệu beginDrain nội bộ.
3. Xác nhận readiness chuyển 503, không còn tiếp nhận connection mới có ý nghĩa.
4. Kiểm tra close code phía client; kỳ vọng 1001 nếu close frame thực sự tới client.
5. Theo dõi active count giảm; nếu có connection lỗi mạng có thể quan sát 1006 phía client.
6. Cho client reconnect tới node khác, xác nhận auth/subscription/cursor được thiết lập lại.
7. Sau grace period, dừng/redeploy Context và xác nhận không có thread/classloader leak.
8. Khởi động phiên bản mới, bật readiness READY rồi kiểm tra WebSocket handshake.
9. Thử lại khi proxy ngắt sớm để xem đường xử lý abnormal close.

### Kiểm tra trường hợp bất thường

- Cưỡng bức kill một node trong lab: client phải tự phát hiện mất kết nối và retry; **không kỳ vọng @OnClose hay close 1001 được gửi**.
- Tắt proxy đang giữ upgraded connection: xác nhận client reconnect theo backoff.
- Để một client nhận message rất chậm: kiểm tra outbound buffer và timeout shutdown.
- Mở connection đúng thời điểm chuyển ACCEPTING=true sang false: kiểm tra race.
- Cho hai node cùng drain để thấy nguy cơ hết backend và reconnect storm.
- Thay phiên bản WAR có message schema khác: kiểm tra migration/compatibility.

Không dùng production user hoặc traffic thật để gây node failure. Các phép thử kill/crash phải chỉ thực hiện trên staging có kiểm soát.

## 31. Bảng xử lý sự cố

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| Client thấy close 1006 sau deploy | Process bị kill, proxy reset, network đứt, không kịp close handshake | Kiểm tra thời điểm stop, grace period, proxy logs |
| `@OnClose` không chạy khi JVM crash | Callback không có cơ hội thực thi | Không phụ thuộc callback để giữ dữ liệu durable |
| WebSocket vẫn nối vào node DRAINING | Readiness propagation chậm hoặc client bypass proxy | Kiểm tra LB health, routing, admission gate |
| Client reconnect về node vừa dừng | Sticky route/cookie vẫn trỏ node cũ | Kiểm tra affinity failover policy |
| Session HTTP còn nhưng WebSocket mất | Hai loại session khác nhau; TCP connection cũ không thể hồi sinh | Kết nối mới và khôi phục subscription |
| Sau reconnect mất message | Không có cursor/replay hoặc event chưa được lưu bền | Thiết kế ACK, sequence và durable log |
| Sau restart client kết nối ồ ạt làm CPU tăng | Retry không backoff hoặc không có jitter | Bổ sung backoff, capacity và giới hạn retry |
| Pod bị kill trước khi đóng kết nối | preStop/grace deadline không đủ hoặc hook không chạy như dự kiến | Quan sát lifecycle event và thời gian drain |
| Nginx trả 502/504 hoặc WebSocket tự đứt | Upstream timeout, proxy config lỗi hoặc backend stop | Kiểm tra Upgrade headers, idle/read timeout, proxy errors |
| Close() báo IOException | Connection đã hỏng, race hoặc peer mất | Log lỗi có kiểm soát, cleanup, không chờ vô hạn |
| Active registry không về 0 | Không unregister, callback kẹt, session chưa đóng | Theo dõi @OnClose, timeout, memory retention |
| Thread leak sau WAR redeploy | Scheduler/producer còn giữ endpoint/classloader cũ | Hủy executor, subscription, static refs và xem Catalina warnings |
| Readiness 200 nhưng upgrade bị close ngay | Bootstrap/dependency chưa đồng bộ với gate | Kiểm tra state machine và race giữa probe/endpoint |
| WebSocket 101 thành công rồi lập tức đóng | @OnOpen từ chối do DRAINING, auth hoặc policy | Kiểm tra application close code và reason |
| Một số client cũ không reconnect | Chưa có logic retry hoặc token/session hết hạn | Kiểm thử đúng phiên bản client và refresh credentials |
| Metrics ghi “server sent 1006” | Hiểu sai reserved close code | Sửa cách phân biệt sent code và observed abnormal close |

**Trình tự điều tra:** deployment timeline → Pod/service stop → proxy/upstream connection → HTTP upgrade → Tomcat endpoint → registry/drain flag → close reason → client reconnect → event replay. Không quy mọi lỗi 1006 cho Tomcat; nó là triệu chứng mất kết nối mà thiếu close handshake hợp lệ.

## 32. Chính sách bảo mật trong lúc reconnect và shutdown

WebSocket connection mang danh tính và quyền truy cập theo cơ chế authentication của hệ thống. Sau một lần đóng/reconnect, không được bỏ qua bước kiểm tra danh tính chỉ vì client vừa kết nối trước khi deploy.

Các yêu cầu:

- Bắt tay mới phải xác thực request theo policy và kiểm tra quyền mở kênh.
- Re-subscribe phải kiểm tra quyền trên channel/room cụ thể.
- Không log URL có token nhạy cảm hoặc cookie `JSESSIONID`.
- Dùng `wss://` cho kết nối qua Internet, cấu hình TLS và kiểm tra certificate tại client.
- Kiểm soát `Origin` với browser WebSocket và chính sách CORS tương ứng ở HTTP endpoint; **CORS HTTP không tự bảo vệ WebSocket handshake**.
- Giới hạn kích thước message, tốc độ gửi, số connection/user và tài nguyên bộ nhớ.
- Không mở công khai endpoint bắt đầu drain/restart, ngay cả khi chỉ cần GET để kích hoạt.
- Với credential bị thu hồi, phải ngắt session liên quan theo chính sách IAM, không giữ kết nối cũ vô thời hạn.

Nếu kết nối mất khi deploy, client không nên retry vô hạn với token đã expired và spam auth backend. Cần đưa người dùng về luồng login/token refresh được phép khi gặp lỗi authentication.

Cần phân biệt đóng vì bảo trì với đóng vì vi phạm policy; không tự động reconnect vào một endpoint đã từ chối cố ý vì authorization.

## 33. Checklist trước, trong và sau rollout

**Trước rollout**

- Kiểm kê số WebSocket connection theo node và thời gian sống phổ biến.
- Xác định Session Manager, subscription state và nơi dữ liệu cần replay được lưu.
- Thiết kế close code và hành vi reconnect của client.
- Kiểm tra proxy Upgrade config, idle timeout, sticky routing, health và drain semantics.
- Có endpoint readiness phản ánh khả năng nhận kết nối mới.
- Có tín hiệu beginDrain nội bộ được xác thực, không public.
- Chọn grace period dựa trên đo đạc và có rollback/capacity dự phòng.

**Khi drain và deploy**

- Chuyển node thành NOT_READY trước khi bắt đầu stop.
- Ngừng nhận kết nối mới cả tại proxy và admission gate ứng dụng.
- Gửi close 1001 cho WebSocket hiện hữu khi mạng còn hoạt động.
- Chờ hữu hạn các kết nối đang đóng và công việc trong flight.
- Dừng producer/subscription/scheduler, không để classloader leak.
- Dừng/redeploy Tomcat Context theo quy trình, không chỉ copy WAR khi chưa có drain.
- Chuyển clients reconnect qua node READY còn lại theo backoff/jitter.

**Sau rollout**

- Kiểm tra node mới READY và WebSocket handshake thành công.
- Xác nhận client tái subscribe và đồng bộ event cursor.
- Theo dõi abnormal close, reconnect rate, proxy errors và missed events.
- Kiểm tra active session count, thread/memory leak và tài nguyên còn tồn.
- Đối chiếu deployment version, node ID và close metrics.
- Đánh giá lại timeout/grace period nếu nhiều client rớt bất thường.
- Tài liệu hóa trường hợp không thể bảo đảm close sạch và cách phục hồi.

## 34. Kết luận

Một WebSocket connection đang mở **không thể tồn tại nguyên trạng qua việc gỡ Context, redeploy WAR hoặc dừng JVM Tomcat**. Đóng sạch là mục tiêu có điều kiện: server cần gửi close frame trước khi endpoint bị dỡ, proxy cần ngừng cấp kết nối mới, và client cần phản hồi trong ngân sách thời gian. Sự cố mạng, crash hoặc kill cưỡng bức có thể làm thủ tục đóng không hoàn tất.

Giải pháp production là một cơ chế phối hợp **readiness → admission drain → close 1001 → chờ hữu hạn → stop/redeploy**, kết hợp client reconnect có exponential backoff/jitter và cơ chế replay/khôi phục trạng thái ở tầng nghiệp vụ. `@OnClose`, Tomcat Manager hay chỉ tăng shutdown timeout đều không thay thế được kiến trúc này. Vận hành tốt có nghĩa là **biết node đang giữ bao nhiêu kết nối, đóng chúng an toàn trong giới hạn thực tế, và giữ trải nghiệm/dữ liệu đúng khi client buộc phải thiết lập kết nối mới**.
