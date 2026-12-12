# WebSocket handshake, phiên kết nối và trao đổi thông điệp

## 1. WebSocket không phải “HTTP request kéo dài”

Một ứng dụng đặt hàng có thể dùng HTTP `POST /api/orders` để tạo đơn, nhưng dùng WebSocket để gửi thông báo `OrderCreated` và cập nhật trạng thái đến trình duyệt. Cùng một địa chỉ server, hai loại kết nối có những quy tắc hoàn toàn khác nhau:

- HTTP thông thường thực hiện một request rồi nhận một response.
- WebSocket bắt đầu bằng **handshake** để thiết lập một kênh hai chiều; sau khi nâng cấp, hai phía có thể gửi các **message** trong cùng phiên cho đến khi đóng kết nối.
- Nếu ứng dụng chạy **STOMP qua WebSocket**, còn có bước thương lượng STOMP `CONNECT`/`CONNECTED` và subscription **sau khi** handshake WebSocket thành công. HTTP 101 không bảo đảm client đã subscribe hoặc nhận được business event.
- HTTP request tạo đơn có thể commit PostgreSQL, relay/outbox phát Kafka, rồi WebSocket gateway mới gửi event tới đúng session. Một test chỉ thấy `101 Switching Protocols` chưa chứng minh toàn bộ chuỗi đó.

Trong chương **Giao thức dịch vụ**, thuộc module `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`, bài học này hướng tới thiết kế integration test xác minh tương tác thật giữa **API, service, database, messaging và dependency bên ngoài**. Chúng ta dùng **JUnit 5, Spring TestContext, Spring WebSocket, Testcontainers, fixture, transaction, cô lập phiên và bộ xác minh CI** để kiểm tra các ranh giới thực chứ không chỉ mock method của handler.

**Nguyên tắc:** một bài test WebSocket tin cậy phải tách ít nhất ba sự kiện: **handshake thành công**, **phiên hoạt động đúng**, **thông điệp nghiệp vụ được xử lý/định tuyến đúng**. Nếu có persistence hoặc broker, cần xác minh thêm outcome ở đó.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Diễn giải WebSocket HTTP/1.1 Upgrade, response 101, `Sec-WebSocket-Key`/`Accept`, subprotocol và Origin.
2. Phân biệt WebSocket protocol, STOMP, SockJS, application JSON message, control Ping/Pong và heartbeat.
3. Xây test mở kết nối thật tới Spring Boot `RANDOM_PORT` bằng `StandardWebSocketClient`.
4. Kiểm tra vòng đời `WebSocketSession`: establish, send/receive, close, transport error và cleanup.
5. Kiểm tra authentication/authorization, Origin policy, message schema, session isolation, ordering, timeout và backpressure.
6. Thiết kế JUnit test theo dấu mốc readiness, tránh race giữa subscribe và publish.
7. Kết hợp PostgreSQL Testcontainers, outbox/Kafka và WebSocket notifications mà không nhầm database commit với message delivery.
8. Chẩn đoán lỗi từ handshake, STOMP negotiation, routing, persistence, client lifecycle và CI environment.

## 2. Giao thức có nhiều lớp: phân biệt đúng bằng chứng

Một endpoint `ws://localhost:randomPort/ws/events` có thể gồm các tầng sau:

```mermaid
flowchart TD
    C["WebSocket client"] --> H["HTTP/1.1 Upgrade handshake"]
    H -->|"101 Switching Protocols"| W["WebSocket connection"]
    W --> P{"Subprotocol?"}
    P -->|"Raw WebSocket"| J["JSON/Text/Binary application messages"]
    P -->|"STOMP"| S["CONNECT → CONNECTED"]
    S --> U["SUBSCRIBE / SEND / MESSAGE / RECEIPT"]
    J --> B["Business handler/service"]
    U --> B
    B --> D[("PostgreSQL / Transaction")]
    B --> M[("Kafka / Broker")]
```

Đây là hai mức giao thức khác nhau:

| Lớp | Giao ước | Mục tiêu kiểm thử |
|---|---|---|
| HTTP handshake | Upgrade/Origin/auth/subprotocol | Có được phép thiết lập kết nối không, đúng endpoint không? |
| WebSocket connection | Text/binary/control frames, close | Kênh hai chiều hoạt động, frame và lifecycle được xử lý không? |
| STOMP (nếu có) | `CONNECT`, `SUBSCRIBE`, `SEND`, `MESSAGE`, `ACK` | Subscription, destination, header, heartbeat, quyền gửi/nhận đúng không? |
| Application schema | JSON/Avro/Protobuf hoặc message format khác | `type`, `version`, `eventId`, `requestId`, payload, validation đúng không? |
| Business state | SQL/Kafka/HTTP dependency | Transaction, message production/consumption và final state đúng không? |

**Không nên lấy `HTTP 101` làm assertion thay cho STOMP `CONNECTED` hoặc business `ack`; cũng không nên nhận được một JSON message rồi kết luận PostgreSQL đã commit nếu chưa đọc database thực.**

### Các kiểu kiểm thử khác nhau

- **Handler unit test:** mock `WebSocketSession`, gọi `handleTextMessage` trực tiếp; kiểm tra một nhánh logic, không mở socket.
- **Socket integration test:** dùng WebSocket client thật đến server trên port động; kiểm tra handshake, message và lifecycle.
- **API → DB/broker → WebSocket integration:** mở socket thật, seed/act qua HTTP/service, assert DB/outbox/Kafka và event đến client.
- **System test qua ingress production-like:** đi qua reverse proxy/TLS/load balancer và topology nhiều node; nằm ngoài bằng chứng mặc định của `@SpringBootTest(RANDOM_PORT)`.

## 3. Handshake WebSocket qua HTTP/1.1

### 3.1. Request nâng cấp

Với giao thức WebSocket trên HTTP/1.1 theo RFC 6455, client gửi HTTP request có các header quan trọng:

```http
GET /ws/events HTTP/1.1
Host: localhost:49152
Upgrade: websocket
Connection: Upgrade
Sec-WebSocket-Version: 13
Sec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==
Origin: http://localhost:3000
Sec-WebSocket-Protocol: v12.stomp
Cookie: SESSION=<redacted>
```

Đây là ví dụ **dạng văn bản minh họa**, không phải request cần tự tạo bằng tay trong JUnit. WebSocket client phù hợp sẽ tạo handshake hợp lệ, nonce ngẫu nhiên và key, đồng thời kiểm soát headers theo API client. Header `Sec-WebSocket-Protocol` chỉ gửi khi hai phía dùng subprotocol, ví dụ STOMP.

- `Upgrade: websocket` và `Connection: Upgrade` yêu cầu chuyển giao thức trên kết nối HTTP/1.1.
- `Sec-WebSocket-Version: 13` chọn WebSocket version.
- `Sec-WebSocket-Key` là nonce ngẫu nhiên do client cấp cho handshake; **không phải credential/auth key**.
- `Origin` thể hiện nguồn khởi tạo từ trình duyệt; server nên dùng chính sách Origin phù hợp để hạn chế cross-site WebSocket hijacking.
- Cookie/session/token được kiểm tra theo mô hình xác thực của ứng dụng.
- `Sec-WebSocket-Protocol` cho phép thương lượng subprotocol, không phải tên một channel nghiệp vụ.

### 3.2. Response thành công

```http
HTTP/1.1 101 Switching Protocols
Upgrade: websocket
Connection: Upgrade
Sec-WebSocket-Accept: s3pPLMBiTxaQ9kYGzzhZRbK+xOo=
Sec-WebSocket-Protocol: v12.stomp
```

`Sec-WebSocket-Accept` được tính từ `Sec-WebSocket-Key` và GUID theo chuẩn WebSocket để chứng minh server hoàn thành handshake; nó **không xác thực người dùng**. Client library kiểm tra handshake và chỉ trả một WebSocket session khi kết nối được chấp nhận.

**Phạm vi kỹ thuật:** ví dụ trên mô tả **HTTP/1.1 Upgrade**, thường gặp ở Spring/Tomcat. WebSocket qua HTTP/2 extended CONNECT (RFC 8441) có cách thiết lập khác; không khẳng định mọi kết nối WebSocket đều trả 101 khi dùng giao thức HTTP khác.

### 3.3. Khi handshake thất bại

| Tình huống | Dấu hiệu thường gặp | Cách phân tích |
|---|---|---|
| Sai path | HTTP 404 hoặc upgrade thất bại | Kiểm tra mapping `/ws/events`, context path |
| Thiếu quyền/credential | 401, 403 hoặc exception handshake | Xác thực trước khi mở kết nối; phân biệt authn/authz |
| Origin không được phép | 403 hoặc handshake rejection | Kiểm tra allowlist của WebSocket endpoint |
| Sai/missing Upgrade headers | HTTP 400/426 hoặc phản hồi không nâng cấp | Kiểm tra client và proxy |
| Không khớp subprotocol | Handshake không chấp nhận hoặc kết nối không chọn protocol | Kiểm tra `Sec-WebSocket-Protocol` và server config |
| TLS/hostname không hợp lệ | Kết nối `wss://` thất bại trước handshake | Trust store, certificate, SNI, proxy |
| Server không lắng nghe port | Connection refused/timeout | Server startup và mapped/random port |

Mã HTTP cụ thể có thể khác nhau theo Spring/container/security config; test nên dựa vào **hợp đồng status hoặc loại rejection thực của ứng dụng**, không suy đoán rằng tất cả server đều trả cùng một mã.

### 3.4. Sau HTTP 101 không còn HTTP response per message

Khi kênh đã nâng cấp, dữ liệu application đi qua WebSocket frames. Không dùng `201`/`409` để đại diện cho mỗi thông điệp như REST; nên thiết kế message schema:

```json
{
  "type": "order.create.v1",
  "requestId": "it-req-42",
  "payload": {"sku": "SKU-42", "quantity": 2}
}
```

Response ứng dụng có thể là:

```json
{
  "type": "order.accepted.v1",
  "requestId": "it-req-42",
  "eventId": "evt-42",
  "payload": {"orderId": "ord-42"}
}
```

Và lỗi nghiệp vụ có thể là `type=error.v1` kèm `code`, `requestId`, không phải HTTP 4xx thứ hai.

## 4. Authentication, Origin và subprotocol trong handshake

### 4.1. Xác thực trước hoặc trong handshake

WebSocket endpoint có thể xác thực bằng session cookie do HTTP login thiết lập, token/certificate hoặc cơ chế khác. Với Spring Security, thông tin principal có thể được đưa từ HTTP handshake sang `WebSocketSession.getPrincipal()` theo cấu hình.

Các yêu cầu kiểm thử:

- Không có credential → handshake bị từ chối hoặc kết nối không được cấp quyền theo contract.
- Credential hợp lệ → mở kết nối và nhận session thuộc đúng principal.
- Credential user A → không được đọc thông điệp riêng user B.
- Token hết hạn/quyền bị thu hồi → hành vi reconnect hoặc close theo chính sách rõ.
- Không tin một trường `userId` do client tự gửi để định danh chủ thể nhận sự kiện.

**Đặc thù trình duyệt:** API `new WebSocket(url, protocols)` của browser thường không hỗ trợ tùy ý đặt custom `Authorization` header như một HTTP client server-side. Nhiều ứng dụng dùng cookie bảo mật hoặc chiến lược token khác có kiểm soát. Không chuyển token vào query string nếu chưa đánh giá log, history và rủi ro lộ secret.

### 4.2. Origin không phải authentication

Header `Origin` có thể giúp server chặn trang web không được phép sử dụng cookie của người dùng để mở WebSocket. Tuy nhiên non-browser client có thể tự tạo Origin giả. Vì vậy:

- Xác minh danh tính/quyền ở application/security boundary.
- Dùng allowlist Origin như một lớp phòng vệ cho browser.
- Không coi `Origin: https://trusted.example` là chứng chỉ người dùng đã đăng nhập.
- Nếu cho phép credentials qua cookies, xem xét SameSite, CSRF/cross-site WebSocket hijacking theo mô hình bảo mật.

### 4.3. Subprotocol negotiation

Một client có thể yêu cầu `Sec-WebSocket-Protocol: v12.stomp`, server chọn giao thức nó hỗ trợ. Nếu app chỉ trao đổi raw JSON, không cần STOMP. Nếu app dùng Spring STOMP messaging thì test phải xác minh subprotocol và các frames sau đó.

Trong JUnit cần tách:

1. WebSocket handshake accepted.
2. Subprotocol đã chọn đúng (nếu được dùng).
3. STOMP `CONNECT` nhận `CONNECTED`, hoặc raw handler đã sẵn sàng.
4. Subscription/authorization hoàn tất (nếu cần).
5. Message nghiệp vụ có `eventId`/`requestId` đúng.

## 5. Vòng đời `WebSocketSession` từ mở đến đóng

Một kết nối thường trải qua:

```mermaid
stateDiagram-v2
    [*] --> Connecting
    Connecting --> Open: HTTP upgrade thành công
    Connecting --> Rejected: auth/origin/path/protocol fail
    Open --> Open: Text/Binary/Ping/Pong
    Open --> Closing: client/server gửi Close
    Closing --> Closed: close handshake/transport cleanup
    Open --> Abnormal: network error/peer mất
    Rejected --> [*]
    Closed --> [*]
    Abnormal --> [*]
```

Với Spring servlet WebSocket handler có những callback chính:

| Callback / API | Ý nghĩa | Nên kiểm tra |
|---|---|---|
| `afterConnectionEstablished(session)` | WebSocket session đã sẵn sàng | Handler không coi CONNECTING là OPEN; tài nguyên session được đăng ký |
| `handleTextMessage(session, message)` | Nhận text message từ một session | Parse, validate, route, trả ack/error đúng |
| `handleBinaryMessage` | Xử lý binary message (nếu hỗ trợ) | Không nhầm text/binary, kiểm tra format/size |
| `handleTransportError(session, error)` | Phát hiện transport error | Cleanup, logging, không để session leak |
| `afterConnectionClosed(session, closeStatus)` | Kết nối đóng | Xóa session khỏi registry, không giữ resource |
| `session.sendMessage(...)` | Gửi message tới client | Không gửi trên closed session, đồng bộ writes đúng |
| `session.close(CloseStatus.NORMAL)` | Đóng có chủ đích | Quan sát close và giải phóng tài nguyên |

### 5.1. Đừng dùng session ID làm business identity

`session.getId()` định danh kết nối cụ thể. User có thể mở nhiều tab, reconnect hoặc dùng nhiều thiết bị, mỗi phiên có ID mới. Business user ID, tenant ID và authorized channels phải được gắn với principal/authorization, không suy ra từ ID session.

### 5.2. Session state và lifecycle test

Nếu server lưu `Map<sessionId, WebSocketSession>`, cần dọn khi đóng hoặc transport error. Một test session lifecycle tốt:

1. Mở kết nối A → số active sessions tăng.
2. Mở kết nối B → có hai session khác nhau.
3. Gửi message từ A → ack chỉ đến A theo contract.
4. Đóng A → registry bỏ A; B vẫn hoạt động.
5. Đóng B → không còn session fixture.

Không assert toàn bộ registry kích thước bằng 0 nếu test khác đang chạy chung server; dùng namespace/user/test-specific probe hoặc class/container độc lập.

## 6. WebSocket frames, messages và Ping/Pong

WebSocket truyền **frames**, nhưng application thường xử lý **messages** (text/binary), có thể bao gồm nhiều frames khi bị fragmentation. Thư viện/server container có thể làm reassembly trước khi đưa cho `TextWebSocketHandler`.

| Thành phần | Vai trò | Sai lầm thường gặp |
|---|---|---|
| Text message | UTF-8 text, thường JSON | Chỉ kiểm tra chuỗi chứa từ khóa, bỏ qua schema/type |
| Binary message | Bytes/protocol tự định nghĩa | Cố parse text khi contract yêu cầu binary |
| Ping frame | Control frame kiểm tra độ sống | Tưởng là JSON `{"type":"ping"}` |
| Pong frame | Phản hồi Ping hoặc gửi không được yêu cầu | Tưởng Pong luôn đi qua business handler |
| Close frame | Đóng có code/reason hợp lệ | Nhầm close với lỗi HTTP 500 |
| Continuation frame | Fragment của một message lớn | Tưởng mỗi fragment luôn là một business message |

**Quan trọng:** JSON `{"type":"ping"}` do ứng dụng tự định nghĩa **không phải** WebSocket Ping control frame. STOMP `heart-beat` cũng là một cơ chế khác, thường thể hiện bằng các byte newline theo thỏa thuận STOMP, không phải toàn bộ Ping/Pong tầng WebSocket.

### Close codes cần biết

| Mã | Ý nghĩa điển hình | Ghi chú |
|---|---|---|
| `1000` | Normal closure | Kết thúc có chủ đích |
| `1001` | Going away | Endpoint rời đi/restart |
| `1002` | Protocol error | Vi phạm WebSocket protocol |
| `1003` | Unsupported data | Không hỗ trợ loại data |
| `1007` | Invalid payload data | Payload không hợp lệ, ví dụ text encoding |
| `1008` | Policy violation | Vi phạm chính sách/security |
| `1009` | Message too big | Message vượt giới hạn |
| `1011` | Server internal error | Lỗi không thể hoàn thành yêu cầu |
| `1006` | Abnormal closure | **Mã trạng thái được báo nội bộ**, không được gửi trong Close frame |

Đừng assert mọi lỗi business đều làm đóng connection. Một protocol thiết kế tốt có thể trả message `error.v1` rồi giữ kết nối, hoặc đóng với 1008 khi abuse/security violation. Contract phải chỉ rõ loại nào được giữ và loại nào đóng.

## 7. Raw WebSocket và STOMP: không nhầm hai luồng

### 7.1. Raw WebSocket: application tự định nghĩa JSON

```json
{
  "type": "ping",
  "requestId": "it-123",
  "payload": "hello"
}
```

Handler trả:

```json
{
  "type": "ack",
  "requestId": "it-123",
  "connectionId": "websocket-session-id"
}
```

Hợp đồng do ứng dụng định nghĩa. Không tự có destination `/topic/orders`, subscription semantics, receipts, ACK/NACK hay message broker routing.

### 7.2. STOMP qua WebSocket

Sau HTTP 101, STOMP client có thể gửi:

```text
CONNECT
accept-version:1.2
host:localhost
heart-beat:10000,10000

^@
```

Phần `^@` minh họa byte NUL kết thúc frame, không phải ký tự cần paste vào WebSocket TextMessage theo dạng text thông thường. Server chấp nhận và gửi:

```text
CONNECTED
version:1.2
heart-beat:10000,10000

^@
```

Client sau đó gửi `SUBSCRIBE` tới `/topic/orders` hoặc `/user/queue/notifications`, rồi nhận các frame `MESSAGE`. Nếu dùng `@MessageMapping("/place")` và application destination prefix `/app`, client có thể `SEND` tới `/app/place`.

**Phân biệt:**

- **HTTP handshake 101**: WebSocket đã mở.
- **STOMP CONNECTED**: STOMP session đã được thiết lập ở tầng ứng dụng/broker.
- **SUBSCRIBE active**: client đã đăng ký destination; có thể cần cơ chế xác nhận/đồng bộ trước khi publish.
- **MESSAGE received**: event đã được giao tới một client đang subscribe.
- **Business ack/durable processing**: tùy cấu hình/broker và application, không tự suy ra từ MESSAGE received.

### 7.3. Simple broker và broker relay

Spring có thể dùng simple in-memory STOMP broker cho ứng dụng nhỏ hoặc dùng broker relay tới một message broker ngoài. Với simple broker, một integration test trên một application instance **không chứng minh** multi-node fan-out, durability hay replay. Với broker relay, cần kiểm tra connection/readiness của broker và route subscription thật.

SockJS là một thư viện/cơ chế fallback có thể chọn HTTP transports khi WebSocket không khả dụng; test WebSocket thuần `ws://...` không tự kiểm tra các transports SockJS fallback.

## 8. Thiết kế message contract đủ để kiểm thử

Một mẫu ứng dụng có thể thêm envelope:

```json
{
  "type": "order.status.v1",
  "eventId": "evt-c0c2",
  "requestId": "req-42",
  "occurredAt": "2026-12-12T02:30:00Z",
  "tenantId": "tenant-7",
  "payload": {
    "orderId": "ord-42",
    "status": "accepted"
  }
}
```

### Các trường có ý nghĩa

| Trường | Mục đích | Test cần xem |
|---|---|---|
| `type`/`version` | Phân biệt loại/version schema | Không đổi kiểu wire vì refactor Java enum |
| `eventId` | Dedupe, correlation/diagnostic | Có format/uniqueness theo contract |
| `requestId` | Ghép hành động và phản hồi | Ack không bị gán nhầm request |
| `occurredAt` | Thời điểm nghiệp vụ | ISO/UTC/offset rõ, không dùng default timezone |
| `tenantId` | Ranh giới dữ liệu | Không được tin field client tự gửi khi định tuyến |
| `payload` | Dữ liệu nghiệp vụ | Field bắt buộc, enum, số decimal, size/type hợp lệ |

### Validation ở hai phía

- Client message không có `type` → trả `error.v1` hoặc close theo contract.
- JSON malformed → không để exception làm sập toàn bộ server; xác định error handling.
- Payload quá lớn → giới hạn size/memory, có thể close 1009 theo thiết kế.
- `requestId` trùng → có chính sách idempotency hoặc error; không mặc nhiên xử lý hai lần.
- Unknown version/type → từ chối có mã lỗi rõ, không âm thầm coi như loại khác.
- Khác tenant/không đủ quyền → không gửi vào channel của người khác.

### Nhận message không có nghĩa message được lưu

Nếu business message dẫn đến SQL write hoặc Kafka publish, test cần đọc database/broker sau khi transaction hoàn tất. Nếu server gửi `ack` trước commit, ack có thể là “accepted for processing” chứ không phải “durably committed”. Contract phải phân biệt `accepted`, `committed`, `delivered` hoặc `processed` khi có yêu cầu.

## 9. Spring WebSocket raw handler: ví dụ server tự chứa

Ví dụ này dùng Spring Boot chạy servlet WebSocket với `spring-boot-starter-websocket` trên embedded server tương thích. Chúng ta tạo endpoint `/ws/echo` để hiểu handshake và trao đổi message, trước khi mở rộng sang order notifications.

### 9.1. Handler trả ack đúng phiên

```java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.node.ObjectNode;

import org.springframework.stereotype.Component;
import org.springframework.web.socket.CloseStatus;
import org.springframework.web.socket.TextMessage;
import org.springframework.web.socket.WebSocketSession;
import org.springframework.web.socket.handler.TextWebSocketHandler;

@Component
public class JsonEchoWebSocketHandler extends TextWebSocketHandler {

    private final ObjectMapper json;

    public JsonEchoWebSocketHandler(ObjectMapper json) {
        this.json = json;
    }

    @Override
    protected void handleTextMessage(
            WebSocketSession session, TextMessage message)
            throws Exception {

        JsonNode input = json.readTree(message.getPayload());

        // Contract ví dụ: chỉ nhận JSON object ping + requestId text.
        if (!input.isObject()
            || !"ping".equals(input.path("type").asText())
            || !input.path("requestId").isTextual()
            || input.path("requestId").asText().isBlank()) {
            session.close(CloseStatus.BAD_DATA);
            return;
        }

        ObjectNode reply = json.createObjectNode();
        reply.put("type", "ack");
        reply.put(
            "requestId", input.path("requestId").asText()
        );
        reply.put("connectionId", session.getId());

        session.sendMessage(
            new TextMessage(json.writeValueAsString(reply))
        );
    }
}
```

**Lưu ý phạm vi:** handler minh họa chỉ trả ack và đóng session khi input vi phạm contract. Nó chưa có authentication, authorization, persistence, message broker hay chính sách xử lý một client gửi quá nhanh. Với JSON sai cú pháp, `json.readTree(...)` có thể ném lỗi và đi qua error handling của framework; một production handler nên map các parse errors theo close/error policy rõ, thay vì để hành vi phụ thuộc mặc định.

### 9.2. Đăng ký endpoint và Origin policy

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.web.socket.config.annotation.EnableWebSocket;
import org.springframework.web.socket.config.annotation.WebSocketConfigurer;
import org.springframework.web.socket.config.annotation.WebSocketHandlerRegistry;

@Configuration(proxyBeanMethods = false)
@EnableWebSocket
public class RawWebSocketConfiguration implements WebSocketConfigurer {

    private final JsonEchoWebSocketHandler echoHandler;

    public RawWebSocketConfiguration(
            JsonEchoWebSocketHandler echoHandler) {
        this.echoHandler = echoHandler;
    }

    @Override
    public void registerWebSocketHandlers(
            WebSocketHandlerRegistry registry) {

        registry.addHandler(echoHandler, "/ws/echo")
            .setAllowedOrigins("http://localhost:3000");
    }
}
```

Ở đây cho phép Origin `http://localhost:3000` **chỉ để test local**. Trong production dùng allowlist các web origins thực được cho phép; không dùng wildcard `*` một cách tiện tay khi có browser credentials.

### 9.3. Handler thật khác mock server

Trong integration test tiếp theo, Spring Boot sẽ khởi động embedded server và **chính handler này** xử lý message thật qua socket. Không dùng `@MockitoBean JsonEchoWebSocketHandler`, vì khi đó đường code cần kiểm tra đã bị thay bằng mock. Nếu mục tiêu chỉ là unit test một nhánh JSON, có thể mock session, nhưng không được tuyên bố đã test handshake/WebSocket transport.

## 10. JUnit integration test mở WebSocket socket thật

Đoạn test sử dụng **Spring Boot 3.2+/Spring Framework 6.1+** và JUnit Jupiter. `StandardWebSocketClient` trong cấu hình servlet WebSocket có thể dùng Jakarta WebSocket client implementation từ test runtime. Cần starter/dependencies phù hợp, không chỉ `spring-websocket` API mà thiếu underlying client container.

### 10.1. Test request/ack và graceful close

```java
import java.net.URI;
import java.time.Duration;
import java.util.UUID;
import java.util.concurrent.BlockingQueue;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.LinkedBlockingQueue;
import java.util.concurrent.TimeUnit;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;
import org.springframework.web.socket.CloseStatus;
import org.springframework.web.socket.TextMessage;
import org.springframework.web.socket.WebSocketHttpHeaders;
import org.springframework.web.socket.WebSocketSession;
import org.springframework.web.socket.client.standard.StandardWebSocketClient;
import org.springframework.web.socket.handler.TextWebSocketHandler;

import static org.assertj.core.api.Assertions.assertThat;

@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class RawWebSocketLiveIT {

    @LocalServerPort int port;
    @Autowired ObjectMapper json;

    @Test
    void successfulHandshake_receivesAck_onSameLiveSession()
            throws Exception {

        StandardWebSocketClient client =
            new StandardWebSocketClient();

        CapturingClientHandler receiver =
            new CapturingClientHandler();

        WebSocketHttpHeaders headers = new WebSocketHttpHeaders();
        headers.setOrigin("http://localhost:3000");

        URI endpoint = URI.create(
            "ws://localhost:" + port + "/ws/echo"
        );

        // Kết nối TCP + HTTP Upgrade handshake.
        WebSocketSession session = client.execute(
                receiver, headers, endpoint)
            .get(5, TimeUnit.SECONDS);

        try {
            assertThat(session.isOpen()).isTrue();

            String requestId = "it-" + UUID.randomUUID();

            session.sendMessage(new TextMessage("""
                {"type":"ping","requestId":"%s"}
                """.formatted(requestId)));

            // Chờ event theo tín hiệu, không dùng Thread.sleep.
            String incoming =
                receiver.messages.poll(5, TimeUnit.SECONDS);

            assertThat(incoming).isNotNull();

            JsonNode ack = json.readTree(incoming);
            assertThat(ack.path("type").asText())
                .isEqualTo("ack");
            assertThat(ack.path("requestId").asText())
                .isEqualTo(requestId);
            assertThat(ack.path("connectionId").asText())
                .isNotBlank();

        } finally {
            if (session.isOpen()) {
                session.close(CloseStatus.NORMAL);
            }
        }

        assertThat(
            receiver.closed.await(5, TimeUnit.SECONDS)
        ).isTrue();
    }

    private static final class CapturingClientHandler
            extends TextWebSocketHandler {

        final BlockingQueue<String> messages =
            new LinkedBlockingQueue<>();

        final CountDownLatch closed =
            new CountDownLatch(1);

        @Override
        protected void handleTextMessage(
                WebSocketSession session, TextMessage message) {

            messages.offer(message.getPayload());
        }

        @Override
        public void afterConnectionClosed(
                WebSocketSession session, CloseStatus status) {

            closed.countDown();
        }
    }
}
```

### 10.2. Vì sao test này thực sự kiểm tra giao thức?

- `@SpringBootTest(RANDOM_PORT)` chạy embedded HTTP/WebSocket server thật.
- `StandardWebSocketClient.execute(...)` mở TCP connection tới cổng thật, thực hiện HTTP Upgrade và trả session khi handshake thành công.
- Origin đúng allowlist được gửi trong handshake.
- `session.sendMessage(...)` truyền WebSocket text message từ client sang server.
- `JsonEchoWebSocketHandler` parse JSON và gửi một ack trở lại **chính phiên** đã nhận.
- `BlockingQueue.poll(timeout)` chờ message mà không đặt sleep cố định; assertions kiểm tra nội dung ứng dụng.
- `session.close(...)` và latch `closed` kiểm tra client nhận callback kết thúc; cleanup chạy trong `finally` ngay cả khi assert fail.

Không suy ra server đã gửi Close frame 1000 mà client nhất thiết quan sát được code 1000 chỉ vì test gọi `close(NORMAL)`. Muốn chứng minh mã đóng cụ thể, ghi lại `CloseStatus` từ client callback, kiểm tra trạng thái theo contract và phân biệt mất mạng với graceful close.

### 10.3. Những gì bài test này chưa chứng minh

- Security production dùng JWT/OAuth/session cookie.
- RDBMS transaction, Kafka/outbox hoặc message replay.
- STOMP `CONNECTED`, `SUBSCRIBE`, `MESSAGE` (test đang dùng raw JSON).
- Giới hạn binary frames hoặc WebSocket compression/fragmentation.
- Ingress proxy, WebSocket `wss://` TLS termination, load balancer hoặc multi-node routing.

Đừng đặt tên bài như `completeEndToEndOrderMessagingIT` nếu chỉ có endpoint ping/ack.

## 11. Negative handshake tests: Origin và quyền truy cập

### 11.1. Origin không được phép

Với config ở mục 9 chỉ cho `http://localhost:3000`:

```java
@Test
void unapprovedOrigin_cannotOpenSocket() {
    StandardWebSocketClient client =
        new StandardWebSocketClient();

    WebSocketHttpHeaders headers = new WebSocketHttpHeaders();
    headers.setOrigin("https://untrusted.example");

    URI uri = URI.create(
        "ws://localhost:" + port + "/ws/echo"
    );

    assertThatThrownBy(() ->
        client.execute(
            new TextWebSocketHandler() {}, headers, uri
        ).get(5, TimeUnit.SECONDS)
    ).isInstanceOf(java.util.concurrent.ExecutionException.class);
}
```

Đây là **snippet đặt trong cùng test class** ở mục 10, cần static import `assertThatThrownBy`. Với server/container/library cụ thể, wrapper exception có thể thay đổi; mục tiêu chính là **không nhận `WebSocketSession` thành công**, và nếu cần kiểm tra HTTP 403 chính xác thì dùng một client/handshake probe ghi được status thay vì hard-code một implementation-specific exception chain.

### 11.2. Authentication/authorization khác Origin

Trong một test production endpoint có Spring Security, cần một fixture principal hợp lệ và cả case bị từ chối:

| Case | Dự kiến | Bằng chứng |
|---|---|---|
| Thiếu credential | Reject handshake hoặc hạn chế phiên theo contract | Không có session authorized |
| Token sai/hết hạn | Reject hoặc close theo policy | No business message; error phù hợp |
| User A subscribe channel A | Cho phép | Event A đến A |
| User A cố truy cập channel B | Từ chối | Không có B event; authorization evidence |
| Origin không hợp lệ với browser credentials | Reject | Handshake không thành công |
| Token bị thu hồi sau khi đã connect | Revalidation/close theo policy | Session bị đóng hoặc từ chối message |

Đừng chỉ test rằng một custom `userId` trong JSON được copy vào session attributes: đó là dữ liệu **client tự khai**, không phải bằng chứng danh tính.

### 11.3. HTTP 401/403 chỉ có trước upgrade

Khi một WebSocket connection đã được nâng cấp, ứng dụng không thể trả một HTTP 403 cho mỗi JSON message như REST. Authorization failure sau handshake nên được biểu diễn bằng STOMP `ERROR`/application error message hoặc Close frame tùy hợp đồng và security requirements.

## 12. Kiểm thử session isolation và thứ tự thông điệp

Hai browser tabs của một user thường tạo hai sessions khác nhau; hai users khác nhau càng phải được cô lập.

### Case A: hai sessions, hai requestIds

```text
Given:
  Session A open, client correlation=A
  Session B open, client correlation=B

When:
  A sends {"type":"ping","requestId":"req-A"}
  B sends {"type":"ping","requestId":"req-B"}

Then:
  A receives ack(req-A), not ack(req-B)
  B receives ack(req-B), not ack(req-A)
  A.connectionId != B.connectionId
```

### Case B: một session đóng, session khác vẫn hoạt động

```text
Given A/B connected
When A sends close(1000)
Then server removes A from active session registry
And B can still send ping and receive ack
And A must not receive future business events
```

### Case C: message ordering

WebSocket over TCP giữ thứ tự bytes/frames trên **một kết nối**. Nhưng ứng dụng có thể xử lý messages bất đồng bộ hoặc fan-out giữa sessions nên **không tự có thứ tự tổng thể toàn hệ thống**. Khi business cần ordering:

- Thêm `eventSequence` hoặc version trên aggregate.
- Assert sequence monotonic theo **key/orderId**, không assert ngẫu nhiên theo clock.
- Xác định xử lý duplicate/out-of-order từ Kafka, retries hoặc multi-node push.
- Nếu chỉ cần eventual consistency, chờ trạng thái cuối bằng deadline hữu hạn thay vì đòi mọi message đến đúng thứ tự toàn cục.

### Cảnh báo concurrent send

Ở một số Spring `WebSocketSession` implementations, nhiều threads đồng thời gọi `sendMessage` trên cùng session cần serialization/buffer policy phù hợp. Spring cung cấp `ConcurrentWebSocketSessionDecorator` để hỗ trợ hạn chế send time/buffer size. Integration test nên có case slow client nếu ứng dụng broadcast nhiều dữ liệu, thay vì giả định mọi send từ nhiều worker threads đều an toàn không giới hạn.

## 13. Đóng kết nối và phục hồi: graceful, abnormal và reconnect

### 13.1. Ba nhóm kết thúc phiên

| Loại | Nguồn | Test phù hợp |
|---|---|---|
| Graceful close | Client/server gửi Close frame | Assert close code, cleanup session registry |
| Policy close | Payload sai, size quá lớn, user bị revoke | Assert code/message/error theo contract |
| Abnormal disconnect | Mất mạng, process chết, proxy timeout | Assert cleanup eventually, reconnect/replay policy |

Nếu client tự disconnect, server có thể không nhận ngay callback trong mọi loại lỗi mạng; ứng dụng phải có heartbeat/idle timeout và cleanup có giới hạn. Test không nên đợi vô hạn callback khi mô phỏng network drop.

### 13.2. Reconnect không bằng replay

WebSocket tự thân **không bảo đảm** những message phát trong lúc client mất kết nối sẽ được lưu và gửi lại. Nếu business cần khôi phục lịch sử, cần protocol do ứng dụng định nghĩa:

```json
{
  "type": "resume.v1",
  "lastSeenEventId": "evt-120",
  "requestId": "resume-req-1"
}
```

Sau reconnect, server có thể đọc outbox/event store và gửi các events chưa được nhận theo cursor. Test phải xác minh:

1. Client nhận event 120 rồi mất kết nối.
2. DB/outbox commit event 121 và 122 khi client offline.
3. Client reconnect bằng principal hợp lệ và cursor 120.
4. Nhận 121/122 theo policy, không bỏ sót; nếu duplicate có thể xảy ra thì client dedupe theo eventId.
5. Không lấy event của tenant/user khác.

**Không tuyên bố “WebSocket exactly-once” chỉ vì một test nhận được một message đúng một lần.** Exactly-once end-to-end liên quan storage, deduplication, consumer acknowledgment, replay và idempotency ngoài giao thức WebSocket.

### 13.3. Backoff khi reconnect

Client production cần retry/reconnect với backoff và jitter, giới hạn attempts/elapsed time và refresh auth token khi cần. Một test không nên tạo vòng lặp connect vô hạn khi server không sẵn sàng. Dùng deadline rõ, ghi attempt count và kiểm tra không mở nhiều phiên rò rỉ do retry.

## 14. Heartbeat, Ping/Pong và idle timeout: ba vấn đề khác nhau

- **WebSocket Ping/Pong:** control frames cấp giao thức; có thể được client/container xử lý tự động.
- **STOMP heartbeat:** thương lượng tần suất gửi byte/tín hiệu giữa STOMP peers sau `CONNECT`/`CONNECTED`.
- **Application heartbeat:** một business message như `{"type":"ping"}` dùng để xác minh logic application; nó không thay Ping/Pong thực hoặc STOMP heartbeat theo protocol.

### Test về idle lifecycle

```text
Given: authenticated session open
And: server idle timeout = configured T
When: client sends no heartbeat/activity beyond T
Then: server closes or marks session stale per contract
And: active session state is cleaned
And: reconnect can establish a new session
```

Không dùng `Thread.sleep(T + hugeMargin)` cho mọi test suite nếu có thể cấu hình timeout test ngắn và quan sát với deadline hữu hạn. Với virtual time, nhớ rằng Reactor virtual schedulers không tự làm đồng hồ của TCP, Tomcat, Jetty hoặc hệ điều hành chạy nhanh.

### Lưu ý từ STOMP

STOMP heartbeat negotiation có thể gây flaky test nếu client/server scheduler không ổn định trên CI hoặc client library chưa bật task scheduler. Cần cấu hình rõ `TaskScheduler` cho `WebSocketStompClient` nếu muốn kiểm tra heartbeat, không giả định đã kích hoạt chỉ từ việc yêu cầu `heart-beat` trong headers.

## 15. STOMP integration test: CONNECT, SUBSCRIBE, SEND, MESSAGE

Ứng dụng Spring STOMP có thể đăng ký:

```java
@Configuration
@EnableWebSocketMessageBroker
class StompWebSocketConfiguration
        implements WebSocketMessageBrokerConfigurer {

    @Override
    public void registerStompEndpoints(
            StompEndpointRegistry registry) {
        registry.addEndpoint("/ws-stomp")
            .setAllowedOrigins("http://localhost:3000");
    }

    @Override
    public void configureMessageBroker(
            MessageBrokerRegistry registry) {
        registry.setApplicationDestinationPrefixes("/app");
        registry.enableSimpleBroker("/topic", "/queue");
        registry.setUserDestinationPrefix("/user");
    }
}
```

Với `@MessageMapping("/ping")`, client gửi `SEND destination:/app/ping`; controller có thể dùng `@SendTo("/topic/pong")`. **Đây là cấu hình minh họa**; không tự nhận nó kiểm tra broker relay, persistence hoặc user authorization.

### Test bằng `WebSocketStompClient`

Một test STOMP nên sử dụng client hiểu STOMP frames thay vì raw `TextWebSocketHandler` parse thủ công. Ví dụ khung:

```java
StandardWebSocketClient transport =
    new StandardWebSocketClient();

WebSocketStompClient stomp =
    new WebSocketStompClient(transport);

stomp.setMessageConverter(
    new MappingJackson2MessageConverter()
);

BlockingQueue<PongMessage> replies =
    new LinkedBlockingQueue<>();

StompSessionHandler handler = new StompSessionHandlerAdapter() {};
StompHeaders connectHeaders = new StompHeaders();
connectHeaders.add("accept-version", "1.2");

StompSession session = stomp.connectAsync(
        "ws://localhost:" + port + "/ws-stomp",
        new WebSocketHttpHeaders(),
        connectHeaders,
        handler
    ).get(5, TimeUnit.SECONDS);

try {
    session.subscribe("/topic/pong", new StompFrameHandler() {
        @Override
        public Type getPayloadType(StompHeaders headers) {
            return PongMessage.class;
        }

        @Override
        public void handleFrame(
                StompHeaders headers, Object payload) {
            replies.offer((PongMessage) payload);
        }
    });

    // Cần synchronization để chắc subscription active
    // trước khi SEND event (receipt/ack theo contract).
    session.send("/app/ping", new PingMessage("it-1"));

    PongMessage actual =
        replies.poll(5, TimeUnit.SECONDS);

    assertThat(actual).isNotNull();
    assertThat(actual.requestId()).isEqualTo("it-1");
} finally {
    session.disconnect();
    stomp.stop();
}
```

Mã trên là **khung hướng dẫn** dùng API Spring 6.1+/STOMP client; cần imports, DTO `PingMessage`/`PongMessage`, controller/route, Origin và auth fixture tương ứng. Một số thư viện/phiên bản có API `connect`/`connectAsync` khác; chọn đúng version dự án. `connectHeaders` có thể được ứng dụng tạo theo yêu cầu broker; không được tin một header client-provided `userId` để xác thực.

**Race quan trọng:** lệnh `session.subscribe(...)` trả về client subscription handle không đồng nghĩa server đã xử lý đăng ký ngay thời điểm lời gọi trở về. Nếu gửi sự kiện quá nhanh, client có thể bỏ lỡ event. Thiết kế cách chờ subscription readiness (STOMP `receipt` được broker hỗ trợ hoặc application-level ready/ack) trước khi Act; đừng chữa bằng `Thread.sleep(500)`.

### STOMP acknowledgment không phải business commit

`ACK`/`NACK` của STOMP có semantics phụ thuộc broker và subscription mode (auto/client/client-individual). Nó không tự chứng minh PostgreSQL business transaction đã commit hoặc message đã được client xử lý và hiển thị. Khi cần xác nhận end-to-end, thêm business receipt/ack và outbox/DB assertions.

## 16. Kết nối WebSocket với API, PostgreSQL và Kafka trong integration test

Một hệ thống thực thường phát notification sau khi order được commit, không gửi một message ngay trong handler echo. Luồng ví dụ:

```mermaid
sequenceDiagram
    participant C as WebSocket client
    participant W as Spring WebSocket gateway
    participant A as HTTP Order API
    participant D as PostgreSQL
    participant O as Outbox relay
    participant K as Kafka
    participant L as Event listener
    C->>W: HTTP Upgrade / Connect
    W-->>C: Session established
    C->>W: Subscribe order notifications
    W-->>C: Ready/receipt theo contract
    C->>A: POST /api/orders requestId=R
    A->>D: INSERT order + outbox transaction
    D-->>A: COMMIT
    A-->>C: HTTP 201 orderId
    O->>D: Read committed outbox event
    O->>K: Publish OrderCreated eventId=E
    K->>L: Consume event E
    L->>W: Push to authorized session(s)
    W-->>C: order.status.v1 (E, R)
    C->>C: Assert eventId/requestId/status
```

Đây là một thiết kế **asynchronous**; thứ tự HTTP response và WebSocket notification không phải lúc nào cũng cố định nếu code phát song song. Test phải đưa ra contract cụ thể: API trả 201 sau commit, notification eventual đến trong deadline; hoặc API trả 202 khi đang xử lý.

### 16.1. Ba loại bằng chứng cần tách

| Ranh giới | Assertion | Chưa chứng minh |
|---|---|---|
| WebSocket handshake | Session đã mở, principal đúng | Subscription/notification có hoạt động |
| HTTP → PostgreSQL | Row order/outbox đã commit đúng `requestId` | Kafka relay gửi event |
| Kafka → listener → socket | Client nhận event có `eventId`/`orderId`, đúng user | Các client offline nhận replay |
| Reconnect/replay | Cursor, dedup, missing events | Exactly-once của toàn hệ thống nếu chưa chứng minh |
| Security | User B không nhận event của A | Không rò qua mọi destination khác nếu chưa kiểm tra |

### 16.2. Testcontainers PostgreSQL và Kafka

Có thể dùng một test class với:

```java
@Testcontainers
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class OrderWebSocketMessagingIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    // Tùy thư viện Testcontainers/version:
    // static KafkaContainer kafka = ...;

    @DynamicPropertySource
    static void dependencies(DynamicPropertyRegistry registry) {
        registry.add(
            "spring.datasource.url", postgres::getJdbcUrl
        );
        registry.add(
            "spring.datasource.username", postgres::getUsername
        );
        registry.add(
            "spring.datasource.password", postgres::getPassword
        );

        // Khi thực sự dùng KafkaContainer:
        // registry.add("spring.kafka.bootstrap-servers",
        //              kafka::getBootstrapServers);
    }

    // WebSocket client thật + HTTP client thật.
    // 1) seed DB fixture đã commit;
    // 2) connect + chờ subscription-ready;
    // 3) HTTP POST /api/orders;
    // 4) JDBC assert order/outbox commit;
    // 5) chờ message trong BlockingQueue/Awaitility;
    // 6) assert eventId/requestId và tenant ownership;
    // 7) disconnect/cleanup.
}
```

Đây là **khung cấu trúc**, không phải class có thể biên dịch độc lập: cần thêm lifecycle của Kafka container, fixture, security client, STOMP/raw WebSocket implementation, broker readiness và assertions sản phẩm. Không được tuyên bố Kafka là thật nếu Kafka container/comment code chưa được bật. Chọn module Testcontainers Kafka tương thích với version và image thực tế.

### 16.3. Fixture, transaction và Kafka async

- PostgreSQL container mới không đồng nghĩa migration đã chạy; xác minh Flyway/Liquibase version và schema.
- Fixture phải **commit** trước khi HTTP server/thread hoặc Kafka listener đọc được.
- `@Transactional` trên JUnit không rollback transaction HTTP server hoặc consumer thread.
- DB rollback không thu hồi Kafka message đã phát.
- Relay/outbox có thể gửi lại message khi retry; `eventId` và consumer idempotency cần được test nếu business yêu cầu.
- Có thể dùng một DB/schema/topic/group riêng theo test class để giảm cross-test contamination.
- Đừng xóa row/projection khi consumer còn đang xử lý event từ scenario trước.
- Khi kết quả cuối eventually consistent, dùng deadline hữu hạn + query theo ID, không đòi mọi step xảy ra ngay theo số milliseconds cố định.

## 17. Tránh race: kết nối và subscribe phải sẵn sàng trước khi phát

Một test có thể thỉnh thoảng fail dù sản phẩm đúng:

```text
JUnit: connectAsync completes
JUnit: SUBSCRIBE /topic/orders
JUnit: immediately POST /api/orders
Server: publishes OrderCreated
Broker: subscription processed later
Client: no MESSAGE received
```

Lỗi ở đây có thể do **timing của fixture/test**, không phải business event bị mất trong trường hợp sử dụng đúng theo contract.

### Cách tạo barrier đáng tin

1. **Application-ready acknowledgment:** client gửi `subscribe.v1`, server trả `subscription.ready.v1` sau khi đăng ký thực sự.
2. **STOMP receipt:** nếu broker/STOMP config hỗ trợ receipt cho subscribe, chờ `RECEIPT` trước Act.
3. **Replay/cursor:** thiết kế event stream có replay nên client có thể khôi phục event đến trước subscription active.
4. **Client-side ready state:** chỉ được xem là đủ nếu implementation chứng minh broker/handler đã sẵn sàng; chỉ nhận callback local không luôn tương đương ready ở server.

**Không sử dụng `Thread.sleep(1000)` như đồng bộ chính**. Nó vừa tốn thời gian vừa không có guarantee dưới tải CI.

### Awaitility hoặc BlockingQueue

Với WebSocket callback của Java client trên thread khác JUnit, `BlockingQueue.poll(5, SECONDS)` là một cơ chế chờ event hợp lý. Nếu cần assert database projection, có thể dùng Awaitility:

```java
await().atMost(Duration.ofSeconds(10))
    .untilAsserted(() -> {
        Long count = jdbc.queryForObject(
            """
            SELECT COUNT(*) FROM order_projection
            WHERE event_id = ?
            """,
            Long.class, eventId
        );
        assertThat(count).isEqualTo(1L);
    });
```

Chỉ dùng polling khi có eventual consistency thật; với synchronous API commit, query trực tiếp sau response thường rõ hơn. Timeout phải đủ để phân biệt app trễ thực với harness chờ sai.

## 18. Backpressure, kích thước message và client chậm

WebSocket giữ kết nối lâu dài, nên một client chậm có thể gây buffer accumulation hoặc làm ảnh hưởng throughput.

### Case cần thiết cho hệ thống push nhiều event

| Case | Mục tiêu | Quan sát |
|---|---|---|
| Text message vượt size limit | Bảo vệ memory/CPU | Close 1009 hoặc error policy; server ổn định |
| Binary frame vào text-only handler | Không parse sai format | Unsupported data hoặc close theo contract |
| Burst 100 messages | Kiểm tra route và bounded queues | Không mất event ngoài delivery policy |
| Client đọc rất chậm | Buffer/send timeout | Connection bị giới hạn/dropped đúng, không OOM |
| Two sessions cùng user | Fan-out tới tất cả hoặc một theo contract | Không lẫn giữa tenant/users |
| Ping/Pong timeout | Liveness/cleanup | Session stale được giải phóng |
| Client cancel/close khi server chuẩn bị send | Race safe cleanup | Không giữ dead session, không spam retries |

**Không giả định mọi `sendMessage` trả thành công tức là client đã xử lý message.** Nó có thể chỉ phản ánh dữ liệu được đưa vào layer gửi/buffer. Nếu business yêu cầu end-user application acknowledgment, cần thông điệp ack rõ.

### Giới hạn app khác giới hạn container

Spring handler/session decorator, servlet container, reverse proxy và broker có thể có **giới hạn buffer/time khác nhau**. Integration test embedded server phát hiện một số lỗi local; topology production có proxy/ingress có thể đặt idle timeout khác. Kiểm tra cấu hình triển khai ở nhóm system tests phù hợp.

## 19. Tracing và chẩn đoán lỗi từ handshake tới event

Khi test fail, việc chỉ có “WebSocket timeout after 5 seconds” không đủ. Thu thập một gói thông tin tối thiểu (đã làm sạch dữ liệu nhạy cảm):

| Giai đoạn | Dữ liệu cần giữ | Lỗi tiêu biểu |
|---|---|---|
| Handshake | Endpoint path, scheme, Origin, subprotocol, HTTP result | 403, wrong path, TLS handshake |
| Session | Connection ID/test ID, principal/tenant, open/close timestamps, close code | Session leak, reset race |
| Subscription | Destination, subscription ID, receipt/ready state | Missed event vì subscribe chưa active |
| Send/receive | `type`, `eventId`, `requestId`, sequence, direction | Wrong user, duplicate, malformed payload |
| Persistence | DB image/schema version, row/outbox state | Event chưa commit, rollback |
| Messaging | Topic, group, key, offset, consumer readiness | Consumer lag, missed partition assignment |
| Timing | Timeouts, deadlines, retry/reconnect attempts | Heartbeat/idle, CI load |
| Security | Authorized principal/roles không kèm token | Cross-tenant data leak |

Không lưu bearer token, cookie giá trị thật, raw PII hay toàn bộ nội dung message nhạy cảm vào CI artifacts. Có thể log correlation ID, message type và sanitized field values để đủ tái hiện.

### Phân biệt bốn lớp failure

1. **Provisioning:** Docker/DB/Kafka/WebSocket server không sẵn sàng.
2. **Handshake/auth:** request bị từ chối trước khi WebSocket session mở.
3. **Session/protocol:** connect được nhưng STOMP CONNECT/SUBSCRIBE hoặc frame handling fail.
4. **Business integration:** event/DB outcome sai sau khi các preconditions đã hợp lệ.

Sửa tầng nào phải dựa trên bằng chứng tầng đó; đừng tăng tất cả timeouts nếu lỗi thực là Origin policy hoặc thiếu subscription receipt.

## 20. Ma trận test nên có trong suite

| Test case | Loại test | Điều phải assert |
|---|---|---|
| Origin hợp lệ, handshake thành công | Live WebSocket | Có session open, endpoint đúng |
| Origin bị chặn | Live WebSocket | Handshake fail, không có authorized session |
| Thiếu/xấu credential | Live WebSocket + security | Reject hoặc error theo policy |
| Raw JSON `ping` → `ack` | Live WebSocket | Type/requestId/correlation chính xác |
| JSON malformed/unknown version | Live WebSocket | Error/close policy, server không leak session |
| Hai sessions độc lập | Live WebSocket | Ack không lẫn, đóng A không hỏng B |
| Normal close 1000 | Live WebSocket | Cleanup client/server theo lifecycle |
| Idle/heartbeat | Timed integration | Close/reconnect phù hợp, deadline hữu hạn |
| STOMP CONNECT/SUBSCRIBE | STOMP client | CONNECTED/receipt/route đúng |
| SEND/MESSAGE | STOMP client | Destination, payload, headers, subscription đúng |
| HTTP create order → WebSocket notification | Full integration | HTTP/DB commit, eventId/requestId nhận đúng |
| Kafka duplicate/replay | Broker integration | Idempotency/ordering theo key, không tạo side effect trùng |
| User A/B isolation | Security integration | Không có message cross-user/tenant |
| Reconnect/replay | State/recovery integration | Cursor, missing events và dedupe theo contract |
| Burst/slow client | Load/robustness integration | Bounded queue/memory, close/error policy |
| Multi-node routing/proxy WSS | System integration | TLS, sticky sessions hoặc shared broker routing |

**Không phải bài nào cũng cần chạy trong mọi pull request.** Có thể giữ socket/contract integration nhỏ chạy thường xuyên, còn load/reconnect/multi-node scenarios chạy trong pipeline riêng. Nhưng đừng gộp mọi thứ vào unit tests rồi tuyên bố giao thức đã được kiểm chứng.

## 21. Sai lầm thường gặp và cách sửa

### Sai lầm 1 — “Đã nhận HTTP 101 nên hệ thống gửi thông báo tốt”

Handshake chỉ xác minh kết nối được nâng cấp. **Sửa:** tiếp tục kiểm tra session, subscription và message có correlation đúng.

### Sai lầm 2 — Dùng mock `WebSocketSession` để chứng minh TCP/WebSocket thật

Mock không thực hiện HTTP Upgrade, Origin/TLS hoặc network framing. **Sửa:** dùng `StandardWebSocketClient` hoặc client tương đương tới `RANDOM_PORT`.

### Sai lầm 3 — Gọi JSON `{"type":"ping"}` là WebSocket Ping

Đó là application message; Ping/Pong control frames có semantics khác. **Sửa:** phân biệt protocol-level liveness và app-level health.

### Sai lầm 4 — Gửi event ngay sau `subscribe()` rồi thỉnh thoảng timeout

Subscription chưa chắc đã active ở server/broker. **Sửa:** chờ receipt/application-ready/cursor replay.

### Sai lầm 5 — Tin `Origin` là cơ chế xác thực user

Origin có thể bị non-browser client giả mạo. **Sửa:** authentication/authorization riêng, kiểm tra tenant và principal trên server.

### Sai lầm 6 — Tin client `userId` để route thông điệp riêng tư

Client tự sửa được JSON field. **Sửa:** định danh user từ principal được xác thực và kiểm soát destination authorization.

### Sai lầm 7 — Mọi lỗi nghiệp vụ đều đóng connection 1006

1006 là mã biểu thị abnormal closure, **không được gửi** như Close frame. **Sửa:** chọn app error message hoặc close code hợp lệ theo policy.

### Sai lầm 8 — Không cleanup session/consumer khi test fail

Socket cũ có thể nhận event từ test sau, làm suite flaky. **Sửa:** `try/finally`, close sessions, wait lifecycle và dispose test resources.

### Sai lầm 9 — Dùng `Thread.sleep` để chờ Kafka event

Sleep không chứng minh listener/topic/subscription ready. **Sửa:** readiness barrier và eventual assertion có deadline.

### Sai lầm 10 — Cho rằng thứ tự message toàn hệ thống luôn là thứ tự gửi

Một kết nối giữ thứ tự transport nhưng fan-out, concurrent producers và Kafka partitions có ordering riêng. **Sửa:** event sequence/aggregate key và test đúng ordering scope.

### Sai lầm 11 — Gửi ack trước DB commit rồi gọi “đã lưu thành công”

Ack có thể chỉ nghĩa accepted. **Sửa:** chuẩn hóa message types `accepted`/`committed` hoặc kiểm tra database đã commit.

### Sai lầm 12 — Chỉ chạy với simple broker rồi kết luận cluster ready

Một instance không chứng minh nhiều node, proxy hoặc broker relay. **Sửa:** system test trên topology phù hợp.

## 22. Bài thực hành: từ handshake tới OrderCreated notification

**Bối cảnh:** ứng dụng Spring Boot cung cấp:

- Raw endpoint `/ws/echo` để kiểm tra transport và session.
- STOMP endpoint `/ws-stomp` (nếu hệ thống dùng STOMP) cho notifications.
- HTTP `POST /api/orders`, PostgreSQL `purchase_order` và `outbox_event`.
- Kafka event `OrderCreated`, listener đẩy `order.status.v1` tới WebSocket users được phép.

### Nhiệm vụ A — Handshake và raw message

**Given:** origin `http://localhost:3000` được phép.

**When:** client `StandardWebSocketClient` kết nối `ws://localhost:<port>/ws/echo` và gửi `{"type":"ping","requestId":"R"}`.

**Then:** kết nối thành công, nhận `ack` có đúng `R` và một `connectionId` không rỗng. Đóng session 1000 và assert callback/cleanup. Với Origin sai, kết nối phải bị từ chối.

### Nhiệm vụ B — Hai sessions, không lẫn tin

**Given:** sessions A và B đang mở.

**When:** A gửi `requestId=A`, B gửi `requestId=B`.

**Then:** mỗi session chỉ nhận ack của chính mình. Đóng A, gửi tiếp từ B và xác minh B còn hoạt động. Không rely vào session ID làm user identity.

### Nhiệm vụ C — STOMP readiness

**Given:** authenticated client kết nối STOMP và subscribe `/user/queue/orders`.

**When:** broker/app xác nhận subscription active, sau đó HTTP POST tạo order.

**Then:** client nhận một message `order.status.v1` đúng `requestId`/`eventId`/user, không nhận event của user khác. Chờ readiness trước POST thay vì sleep.

### Nhiệm vụ D — HTTP/DB/Kafka/WebSocket

**Given:** PostgreSQL Testcontainers đã migrate và fixture đã commit; Kafka broker/listener ready; WebSocket client đang subscribe.

**When:** tạo order với `requestId=R` qua HTTP.

**Then:** DB có một row order và outbox theo hợp đồng; event Kafka được tiêu thụ; WebSocket client nhận notification mang `R` và cùng `eventId`; không phát thông báo “committed” nếu DB rollback.

### Nhiệm vụ E — Reconnect và replay

**Given:** client nhận đến event 120, sau đó mất kết nối; trong lúc offline hệ thống commit events 121, 122.

**When:** client reconnect và gửi cursor 120.

**Then:** theo contract replay, client nhận 121/122, dedupe duplicate nếu có, không nhận event thuộc tenant khác. Nếu hệ thống **không hỗ trợ replay**, ghi rõ hành vi được cam kết thay vì tạo test bất khả thi.

### Phiếu bằng chứng

| Boundary | Expected | Bằng chứng |
|---|---|---|
| HTTP handshake | Nâng cấp/chặn đúng | Live client connect result/status |
| Session lifecycle | Open → send/receive → close | Handler callbacks, queue/latch |
| STOMP session | CONNECTED, SUBSCRIBE ready | Receipt/ready signal, subscription ID |
| Business payload | type, eventId, requestId, tenant | JSON/STOMP headers và body assertions |
| PostgreSQL | Order/outbox committed hoặc rolled back | JDBC readback theo requestId |
| Kafka | Publish/consume đúng eventId | Topic/group/consumer evidence |
| Security | User A không nhận B | Auth fixture + negative routing |
| CI | Test thực sự chạy và cleanup | JUnit XML, resource lifecycle, sanitized logs |

**Tiêu chí đạt:** ít nhất một test phải kết nối WebSocket bằng **socket thật**, gửi và nhận application message rồi đóng kết nối; với nhóm full integration, phải có readback DB/broker rõ ràng và phân biệt ranh giới đã mock.

## 23. Checklist review trước khi merge

- [ ] Tên test nêu rõ kiểm tra handshake, session, STOMP, message hay full workflow?
- [ ] Client thực sự kết nối `ws://`/`wss://` tới server, không chỉ mock session?
- [ ] Nếu HTTP/1.1 Upgrade, đã hiểu 101 khác với STOMP CONNECTED?
- [ ] Có xác minh Origin/auth/subprotocol khi chúng thuộc contract?
- [ ] Không dùng Origin hay client userId làm authentication thay principal thực?
- [ ] Test phân biệt raw JSON message, WebSocket Ping/Pong và STOMP heartbeats?
- [ ] Message schema có type/version/eventId/requestId, validation và error policy?
- [ ] Test request/ack có correlation chính xác, không lẫn hai sessions?
- [ ] Có đóng socket và cleanup resources trong `finally` ngay cả khi assertion fail?
- [ ] Close code, timeout và abnormal disconnect được hiểu theo đúng protocol?
- [ ] Với STOMP, subscription đã ready **trước khi** publish?
- [ ] Không dựa vào `Thread.sleep` như barrier cho async event?
- [ ] Có timeout hữu hạn cho connect, message poll, heartbeat và eventual state?
- [ ] Multi-client/user/tenant isolation có test negative case?
- [ ] Không khẳng định exactly-once/replay nếu chưa có persistence + dedupe policy?
- [ ] Nếu có PostgreSQL, migrations và fixture đã commit; query state sau use case?
- [ ] Nếu có Kafka/outbox, phân biệt producer, listener, socket send và client business ack?
- [ ] Concurrency/send buffer/backpressure được giới hạn khi app push nhiều?
- [ ] Test chạy ổn định khi chạy riêng, theo suite và trên CI với random port?
- [ ] Spring TestContext cache và container/socket lifecycle không giữ endpoint đã dừng?
- [ ] Auth token/cookie, PII và payload nhạy cảm không lọt vào artifacts?
- [ ] JUnit/Gradle/Maven discovery chạy test thật, không bị skip vì Docker/network?

## 24. Câu hỏi tự kiểm tra

**1. WebSocket handshake qua HTTP/1.1 trả mã gì khi nâng cấp thành công?** `101 Switching Protocols`. Nhưng WebSocket qua các cơ chế HTTP khác có thể dùng handshake khác.

**2. `Sec-WebSocket-Key` có phải credential không?** Không. Nó là nonce của protocol handshake để tính `Sec-WebSocket-Accept`.

**3. Nhận được 101 có chứng minh STOMP đã CONNECTED không?** Không. STOMP CONNECT/CONNECTED diễn ra sau khi transport WebSocket mở.

**4. STOMP `SUBSCRIBE` gọi xong đã chắc server xử lý subscription chưa?** Không mặc định. Cần receipt/application-ready hoặc cơ chế đồng bộ theo contract.

**5. JSON `{"type":"ping"}` có giống WebSocket Ping frame không?** Không. Một bên là application text message; bên kia là control frame của WebSocket.

**6. `session.getId()` có phải userId không?** Không. Session ID chỉ một kết nối, user có thể có nhiều sessions và reconnect tạo ID khác.

**7. Origin header có thay thế authentication không?** Không. Non-browser client có thể giả Origin; cần xác thực và kiểm tra quyền riêng.

**8. Sau HTTP 101, server có thể trả HTTP 403 cho mỗi business message không?** Không theo cơ chế HTTP thông thường trên upgraded connection; phải dùng application error/STOMP ERROR/close policy.

**9. Close code 1006 có được gửi trong Close frame không?** Không. Nó biểu thị abnormal closure ở phía nhận.

**10. Một `sendMessage` thành công chứng minh client đã hiển thị notification chưa?** Chưa. Nó không tự là application acknowledgment hay durable delivery.

**11. Vì sao WebSocket test có thể timeout dù event đã được publish?** Subscription chưa active, route sai, user/tenant không khớp, broker/consumer chưa sẵn sàng hoặc event đến lúc client offline.

**12. Thứ tự message giữa hai sessions có luôn giống thứ tự trên một TCP connection không?** Không. Ordering cần xác định theo session, producer, partition hoặc aggregate key, tùy kiến trúc.

**13. Nếu client offline khi Kafka phát event, WebSocket tự replay không?** Không. Cần ứng dụng thiết kế event store/cursor/replay/deduplication.

**14. `@Transactional` của JUnit có rollback DB row do HTTP server commit không?** Không trong mô hình server xử lý transaction riêng; cần cleanup và assertion sau commit.

**15. Vì sao full WebSocket integration test cần cả PostgreSQL/Kafka assertions?** Vì nhận được frame không chứng minh dữ liệu/transaction/message broker hoạt động đúng; phải quan sát outcome ở boundary cần bảo vệ.

**16. Khi nào dùng Spring `StandardWebSocketClient`?** Khi muốn test WebSocket socket thực với raw handler; với STOMP messaging cần STOMP-aware client như `WebSocketStompClient`.

**17. `@SpringBootTest(RANDOM_PORT)` có kiểm tra ingress/TLS production không?** Không mặc định. Nó kiểm tra embedded server tại cổng test; proxy/ingress/WSS/multi-node topology cần nhóm system tests riêng.

**18. Điều quan trọng nhất khi kiểm thử WebSocket là gì?** Phân biệt handshake, session, subscription, business message và persistence/delivery; assert đúng mỗi ranh giới thay vì suy luận từ một tín hiệu duy nhất.

**Kết luận:** WebSocket bắt đầu bằng **handshake HTTP/1.1 Upgrade**, sau đó duy trì **phiên kết nối hai chiều** để trao đổi text/binary/control frames và có thể chạy STOMP ở tầng ứng dụng. Một integration test đáng tin không dừng ở kết nối thành công: phải mở socket thật, kiểm tra session lifecycle, message schema/correlation, security và subscription readiness, xử lý close/reconnect, đồng thời quan sát PostgreSQL/Kafka khi notification phụ thuộc vào transaction hoặc broker. Với Spring TestContext, JUnit, Testcontainers và fixture cô lập, bộ test sẽ có bằng chứng đúng ở từng ranh giới và chạy lặp lại ổn định trên CI.
