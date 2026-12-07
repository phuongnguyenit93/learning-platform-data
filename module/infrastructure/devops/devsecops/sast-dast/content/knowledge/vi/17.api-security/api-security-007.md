# Lập kế hoạch kiểm thử WebSocket theo handshake, thông điệp và phiên

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích điểm khác nhau giữa một HTTP request thông thường và kết nối **WebSocket hai chiều, tồn tại lâu**, đặc biệt ở bước handshake, frame/message và vòng đời phiên.
- Lập **kế hoạch kiểm thử ba lớp**: chấp nhận kết nối (handshake), xác thực/phân quyền và kiểm tra dữ liệu của từng thông điệp, quản lý phiên khi kết nối đang mở hoặc tái kết nối.
- Xây dựng ma trận kiểm thử theo **origin, người dùng, vai trò, tenant, kênh/topic, loại message, đối tượng và trạng thái phiên**.
- Nhận diện rủi ro **Cross-Site WebSocket Hijacking (CSWSH)** trong mô hình dùng cookie, thiếu kiểm tra Origin, xác thực chỉ lúc đầu, và thiếu kiểm tra quyền khi subscribe hay publish.
- Thiết kế các ca test có kiểm soát với **OWASP ZAP**, WebSocket client, fixture và nhật ký; biết những điều công cụ không tự chứng minh.
- Kết hợp **Semgrep/CodeQL (SAST)** với kiểm thử ứng dụng đang chạy (DAST), triage false positive/inconclusive và đưa bài kiểm thử WebSocket vào CI/CD.

## 1. Vì sao WebSocket cần kế hoạch kiểm thử riêng?

Trong module **DEVSECOPS_SAST_DAST**, SAST giúp tìm cấu trúc, lệnh xử lý và đường dữ liệu đáng quan tâm trong mã nguồn; DAST quan sát cách ứng dụng đang chạy tiếp nhận và xử lý yêu cầu. Với **WebSocket**, một lượt HTTP scan đơn thuần rất dễ bỏ qua các hành vi sau khi kết nối đã được thiết lập.

Ứng dụng HTTP phổ biến có nhiều request/response độc lập. WebSocket thường bắt đầu bằng **handshake**, sau đó chuyển sang kết nối hai chiều lâu dài; client và server có thể gửi message nhiều lần trên cùng kết nối. Những điểm cần kiểm thử vì thế không dừng ở status HTTP.

~~~mermaid
sequenceDiagram
    participant C as Client kiểm thử
    participant G as Gateway / ứng dụng
    participant S as Service / policy
    C->>G: HTTP handshake /ws
    G->>S: Xác thực và kiểm tra kết nối
    S-->>G: Cho phép hoặc từ chối
    G-->>C: 101 Switching Protocols (nếu chấp nhận theo HTTP/1.1)
    C->>G: Message subscribe kênh báo cáo
    G->>S: Kiểm tra quyền với kênh và tài nguyên
    S-->>G: Cho phép hoặc từ chối
    G-->>C: Message kết quả / sự kiện
    C->>G: Message hành động khác
    G->>S: Kiểm tra quyền cho hành động đó
    G-->>C: Message trả lời hoặc close
~~~

**Ba câu hỏi bảo mật khác nhau:**

1. **Handshake:** Ai được mở kết nối và từ origin nào? Có dùng TLS và đúng endpoint không?
2. **Message:** Ai được gửi loại thông điệp gì, subscribe kênh nào, và tác động tới tài nguyên nào?
3. **Session:** Khi quyền/token thay đổi, hết hạn hoặc người dùng logout, những kết nối đã mở còn quyền gì? Reconnect được kiểm tra ra sao?

Chỉ thấy **101 Switching Protocols** không chứng minh người dùng được phép subscribe vào một kênh riêng tư hay được phép thực thi một action. Ngược lại, một endpoint công khai chấp nhận kết nối anonymous có thể hoàn toàn đúng chính sách nếu các chức năng nhạy cảm chỉ mở sau khi xác thực.

### 1.1. Các hình thức giao tiếp cần phân biệt

| Hình thức | Khái niệm | Ý nghĩa với kiểm thử |
|---|---|---|
| HTTP REST | Request–response riêng lẻ | Kiểm tra trên từng method/path và token đi kèm |
| WebSocket thuần | Kết nối lâu dài và message tự định nghĩa | Cần biết schema, action, kênh, trạng thái |
| STOMP qua WebSocket | Protocol messaging chạy trên WebSocket | Cần kiểm tra CONNECT, SUBSCRIBE, SEND và destination |
| Socket.IO | Protocol/library ở tầng ứng dụng, có thể dùng WebSocket hoặc transport khác | Không đồng nhất sự kiện Socket.IO với frame WebSocket thuần |
| Server-Sent Events (SSE) | Stream một chiều từ server đến client qua HTTP | Không phải WebSocket; kiểm thử handshake/action khác |
| gRPC streaming | RPC streaming theo HTTP/2 trong nhiều triển khai | Không mặc định kiểm thử như WebSocket |

**Đừng suy protocol chỉ từ tiền tố /ws.** Phải xác nhận WebSocket thuần, STOMP, Socket.IO hay giao thức nội bộ đang dùng, vì định dạng message, auth và khả năng của công cụ có thể rất khác nhau.

## 2. Xác định phạm vi và dữ liệu đầu vào của kế hoạch

Trước khi gửi request, ghi rõ:

| Trường | Ví dụ dùng trong bài | Cần xác minh |
|---|---|---|
| Origin được phép | wss://app-staging.example.test/ws | Host, port, scheme, path chính xác |
| Môi trường | staging riêng, bản deploy theo commit | Không quét production chỉ vì URL tương tự |
| Protocol | WebSocket thuần với JSON message | Hoặc STOMP/Socket.IO đã được xác nhận |
| Đăng nhập | Cookie phiên hoặc access token của test user | Cách cấp và kiểm tra credential |
| Principal thử | ANON, MEMBER_A, MEMBER_B, ADMIN_T1 | Role/tenant và session tách biệt |
| Tài nguyên thử | ROOM-A, ROOM-B, REPORT-A | Dữ liệu giả và quyền sở hữu rõ ràng |
| Kênh/destination | report/T1/ROOM-A | Kiểm tra quyền subscribe/publish |
| Message types | ping, subscribe, publish, update | Schema, tác động, điều kiện workflow |
| Giới hạn | 1–2 kết nối/account; tốc độ thấp | Không kiểm thử tải ngầm |
| Cấm/loại trừ | Đối tác bên thứ ba, giao dịch thật, admin destructive | Được owner phê duyệt |
| Bằng chứng | Handshake, frame, event ID, kết quả fixture | Che token, cookie, PII |

**Ví dụ xuyên suốt:** Một nền tảng báo cáo dùng WebSocket thông báo khi tài liệu hoàn thành. MEMBER_A thuộc tenant T1 và sở hữu ROOM-A; MEMBER_B cũng thuộc T1 nhưng không có quyền trên ROOM-A; MEMBER_T2 thuộc tenant T2; ADMIN_T1 có quyền quản trị trong T1 theo policy. Không có quyền mặc định “admin toàn hệ thống” nếu hợp đồng chỉ cấp quyền tenant.

Kế hoạch phải ghi cả **ca dương** (quyền hợp lệ) và **ca âm** (thiếu quyền), không chỉ kiểm tra kết nối thành công. Những action làm thay đổi dữ liệu phải dùng fixture và luồng integration test cô lập, không thử trên dữ liệu thực.

## 3. Lớp 1 — Handshake: nâng cấp kết nối có hợp lệ không?

### 3.1. HTTP/1.1 Upgrade

Với WebSocket truyền thống qua HTTP/1.1, client gửi HTTP request tương tự:

~~~http
GET /ws HTTP/1.1
Host: app-staging.example.test
Upgrade: websocket
Connection: Upgrade
Sec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==
Sec-WebSocket-Version: 13
Origin: https://app-staging.example.test
Cookie: session=<REDACTED_TEST_COOKIE>
~~~

Nếu server đồng ý, phản hồi ví dụ:

~~~http
HTTP/1.1 101 Switching Protocols
Upgrade: websocket
Connection: Upgrade
Sec-WebSocket-Accept: s3pPLMBiTxaQ9kYGzzhZRbK+xOo=
~~~

Header **Sec-WebSocket-Key/Sec-WebSocket-Accept** phục vụ chứng thực **bước handshake ở mức giao thức**, giúp hai bên xác nhận phản hồi Upgrade phù hợp; chúng **không phải xác thực danh tính người dùng** hoặc chữ ký cấp quyền. Kết nối 101 có thể dành cho khách ANON hoặc người dùng đã đăng nhập, tùy policy.

Các triển khai WebSocket trên HTTP/2 có thể dùng **extended CONNECT** theo cơ chế khác, không cần cùng cú pháp HTTP/1.1 Upgrade/101. Khi kiểm thử phải xác nhận phiên bản transport thực tế; không xem “không thấy 101” là lỗi nếu giao thức triển khai dùng cơ chế hợp lệ khác.

### 3.2. Các phép kiểm tra handshake

| Ca | Điều kiện | Kỳ vọng theo chính sách | Điều cần lưu |
|---|---|---|---|
| H1 | User hợp lệ, WSS, origin được phép | Chấp nhận nếu route cho user đó | URL, protocol, identity, status/transport |
| H2 | Không cookie/token | Từ chối hoặc cho kênh public theo policy | Không suy một hành vi đúng cho mọi route |
| H3 | Token không hợp lệ/hết hạn | Từ chối phiên hoặc yêu cầu reauth | Response trước upgrade hoặc close sau upgrade |
| H4 | Origin không được phép | Từ chối theo origin policy của browser clients | Không coi Origin là cơ chế auth |
| H5 | WS plaintext thay vì WSS | Không được phép trên biên public khi policy yêu cầu TLS | Chú ý reverse proxy TLS termination |
| H6 | Subprotocol không hỗ trợ | Từ chối hoặc không chọn subprotocol theo contract | Sec-WebSocket-Protocol |
| H7 | Path/host khác scope | **Không gửi request** | Ghi OUT_OF_SCOPE |
| H8 | Thiếu/malformed handshake headers trong lab riêng | Từ chối an toàn, không lộ nội bộ | Không fuzzing hạ tầng dùng chung |

Không phải ứng dụng nào cũng trả đúng **401 hoặc 403** trước upgrade. Có triển khai cho phép handshake rồi gửi message lỗi/close khi authentication không đạt. Khi triage cần xem **policy tại cả hai giai đoạn**; điều quan trọng là client không thực hiện được hành động private trái quyền.

### 3.3. Origin và nguy cơ Cross-Site WebSocket Hijacking

Browser thường tự gửi header **Origin** khi tạo WebSocket. Khi ứng dụng dựa vào **cookie được trình duyệt tự gửi** để xác thực, một trang khác có thể cố mở kết nối tới WebSocket endpoint của ứng dụng. Nếu cookie đi kèm trong bối cảnh đó và server không kiểm tra Origin/policy phù hợp, trang ngoài có thể đọc message hoặc gửi action bằng session của người dùng. Đây là mô hình rủi ro **Cross-Site WebSocket Hijacking (CSWSH)**.

**Điểm cần nhớ:**

- **Origin check** nên so sánh origin từ browser với allowlist tin cậy khi thiết kế dựa vào browser/cookie; không chỉ kiểm tra tên host theo chuỗi con.
- Origin là tín hiệu về nguồn browser, **không phải chứng thực danh tính**. Client không phải browser có thể tự đặt Origin; backend vẫn cần auth và authz thật.
- Cookie **SameSite, Secure, HttpOnly**, chính sách cross-site, SSO và browser behavior ảnh hưởng liệu cookie có được gửi hay không. Không khẳng định CSWSH chỉ từ thiếu Origin check nếu điều kiện gửi cookie/cấp quyền không tồn tại.
- Cookie được gửi trong handshake có thể khiến server liên kết kết nối với session, nhưng **chỉ có cookie** cũng chưa chứng minh server kiểm tra đúng action/channel.
- Với site công khai nhiều origin, allowlist nên được quản trị rõ và xét origin theo đầy đủ scheme/host/port, không dùng wildcard thiếu kiểm soát.

**Test an toàn:** dùng origin giả và session **test** trong lab; quan sát server chấp nhận/từ chối handshake và có cho đọc kênh giả không. Không dùng website thực của bên thứ ba, cookie thật hay tài liệu thật để thử.

### 3.4. Cookie, Bearer và giới hạn browser WebSocket API

Browser WebSocket API thông thường không cho JavaScript tự đặt các HTTP header tùy ý như **Authorization** cho handshake. Một số hệ thống do đó sử dụng cookie phiên, ticket ngắn hạn hoặc bước xác thực ứng dụng bằng message. Các HTTP client không phải browser có thể hỗ trợ header khác nhau.

**Không mặc định chuyển access token vào query string** vì URL có thể bị ghi trong access log, proxy log, history hoặc telemetry. Nếu một hợp đồng bắt buộc dùng ticket qua URL, ticket nên giới hạn scope, sống ngắn, có biện pháp chống sử dụng lại và phải được che trong log.

Không dùng giá trị token bí mật như một subprotocol name chỉ để “lách” giới hạn header, trừ khi giao thức đã được thiết kế và thẩm định để xử lý rủi ro lưu log/độ dài/rò rỉ. Sec-WebSocket-Protocol dùng để thương lượng **tên protocol**, không mặc định là nơi chứa credential.

### 3.5. WSS, proxy và Upgrade

**wss://** bảo vệ tính bí mật/toàn vẹn trên đường mạng tương ứng với TLS; **ws://** không có lớp TLS. Khi TLS được kết thúc tại reverse proxy, phải biết đường proxy→backend được bảo vệ ra sao, chính sách header nào được tin cậy và backend có thể bị gọi trực tiếp không.

Handshake có thể bị chặn ở CDN, WAF, ingress hoặc load balancer. Nếu HTTP 403/404 xuất hiện, cần xác định **tầng nào** phát response trước khi khẳng định kiểm soát ứng dụng đã hoạt động. Một 101 ở gateway cũng chưa chứng minh message đi tới handler được phân quyền.

## 4. Lớp 2 — Thông điệp: payload, hành động và quyền

### 4.1. Frame khác message

WebSocket có frame dữ liệu text/binary và frame điều khiển như **ping, pong, close**; một logical message có thể trải trên nhiều frame nếu được phân mảnh. Application thường xử lý logical **message** chứ không phải từng frame tùy ý, tùy framework.

| Nội dung | Cần kiểm tra |
|---|---|
| Text message JSON | Schema, trường bắt buộc, kiểu, độ dài, allowlist action |
| Binary message | Định dạng, kích thước, version, parser và quota |
| Ping/Pong control | Timeout và heartbeat; không nhầm với quyền nghiệp vụ |
| Close | Mã đóng, reason, cleanup và khả năng reconnect |
| Fragmentation | Limit kích thước tổng message; không chỉ limit từng frame |
| Compression | Giới hạn dữ liệu giải nén và tài nguyên; cân nhắc rò rỉ qua nén trong thiết kế có secret |
| Thông điệp không hợp lệ | Từ chối an toàn; không crash hay tiết lộ stack trace |

Kiểm thử hợp lệ tập trung vào schema và policy; **fuzzing parser ở cường độ lớn** hoặc gửi frame khổng lồ có thể gây mất tài nguyên, cần chương trình kiểm thử chịu lỗi riêng được phê duyệt, không nằm trong bài test chức năng mặc định.

### 4.2. Giao thức JSON ví dụ

Giả sử service định nghĩa message:

~~~json
{
  "type": "subscribe",
  "requestId": "REQ-1001",
  "roomId": "ROOM-A"
}
~~~

Message gửi sự kiện:

~~~json
{
  "type": "event",
  "requestId": "REQ-1001",
  "roomId": "ROOM-A",
  "event": "report-ready",
  "reportId": "RPT-A"
}
~~~

Thông điệp từ client yêu cầu thao tác khác:

~~~json
{
  "type": "approve",
  "requestId": "REQ-1002",
  "reportId": "RPT-A",
  "decision": "APPROVE"
}
~~~

Đây chỉ là **giao thức minh họa**, không phải cấu trúc mặc định của WebSocket hay ZAP. Với STOMP, thông điệp có thêm command và destination; Socket.IO có định dạng event/packet khác. Bắt buộc đọc hợp đồng API đang chạy để biết message/action thực tế.

### 4.3. Xác minh quyền cho từng message và kênh

Một kết nối mở bằng MEMBER_A không đồng nghĩa A có quyền với mọi roomId. Khi nhận message subscribe ROOM-A, server phải xác minh ROOM-A thuộc A hoặc A được chia sẻ quyền. Khi nhận message approve, server phải kiểm tra **action**, role và trạng thái report.

**Ma trận minh họa:**

| Ca | Principal | Message | Tài nguyên | Kỳ vọng |
|---|---|---|---|---|
| M1 | MEMBER_A | subscribe | ROOM-A của A | Cho phép |
| M2 | MEMBER_B | subscribe | ROOM-A của A | Từ chối nếu không được chia sẻ |
| M3 | MEMBER_T2 | subscribe | ROOM-A thuộc T1 | Từ chối theo tenant |
| M4 | ANON | subscribe | ROOM-A private | Từ chối |
| M5 | MEMBER_A | ping ứng dụng | Kênh public theo contract | Phản hồi theo schema, không cấp thêm quyền |
| M6 | MEMBER_A | approve | RPT-A cần MANAGER | Từ chối |
| M7 | MANAGER_T1 | approve | RPT-A đúng nhóm, SUBMITTED | Cho phép nếu fixture test cho phép |
| M8 | MANAGER_T1 | approve | RPT-C thuộc T2 | Từ chối |
| M9 | MEMBER_A | subscribe | room không tồn tại | Từ chối phù hợp, không tiết lộ chi tiết nhạy cảm |

M6–M8 là **thiết kế integration test cô lập**, không nên gửi message làm thay đổi dữ liệu vào môi trường dùng chung khi chưa có quyền và rollback.

### 4.4. Không tin subject/tenant/role do client gửi

Một message có thể chứa:

~~~json
{
  "type": "subscribe",
  "roomId": "ROOM-A",
  "tenantId": "T1",
  "role": "ADMIN"
}
~~~

Các trường tenantId/role **không có giá trị chứng thực** chỉ vì client gửi. Backend cần liên kết request với principal đã xác minh từ session/credential hợp lệ rồi kiểm tra quyền với roomId và tenant thực tế. Không dùng trường role trong JSON để quyết định một hành động chỉ dành cho ADMIN.

### 4.5. Phân biệt từ chối với thực sự không thực thi

Với một message đọc/subscribe, một response lỗi có thể cho biết từ chối nhưng cần xác minh server **không gửi sự kiện private** sau đó. Với một message gây tác động, response kiểu accepted không bảo đảm worker chưa thực hiện hành động. Test phù hợp phải đối chiếu **event, trạng thái đối tượng và log fixture**, không chỉ một message acknowledgment.

## 5. Kiểm thử schema, giới hạn dữ liệu và xử lý lỗi

### 5.1. Chuẩn hóa hợp đồng thông điệp

Với mỗi message type, lập bảng:

| Type | Trường vào | Điều kiện hợp lệ | Kết quả kỳ vọng |
|---|---|---|---|
| subscribe | requestId, roomId | String có giới hạn, roomId tồn tại và principal có quyền | Đăng ký event của đúng room |
| unsubscribe | requestId, roomId | Đúng subscription do kết nối này nắm giữ | Hủy đúng kênh, không ảnh hưởng user khác |
| ping ứng dụng | requestId | Theo schema nếu app có định nghĩa | Pong/ack ở tầng ứng dụng |
| approve | requestId, reportId, decision | Role, tenant, team, trạng thái, enum decision | Chỉ thực thi nếu đúng workflow |
| getStatus | requestId, reportId | Quyền đọc báo cáo | Trả status đúng đối tượng |

**Đừng nhầm ping ứng dụng với ping/pong control frame** của WebSocket. Hai loại có thể cùng tồn tại nhưng một cái thuộc hợp đồng ứng dụng, một cái thuộc giao thức truyền tải.

### 5.2. Những giá trị nên kiểm tra bằng dữ liệu vô hại

- Field bắt buộc thiếu hoặc null, ví dụ roomId không có.
- Đúng tên field nhưng sai kiểu, ví dụ roomId là array thay vì string.
- Trường không được nhận trong schema hoặc action không tồn tại.
- Chuỗi Unicode hợp lệ, khoảng trắng, chữ hoa/chữ thường theo hợp đồng.
- ID của fixture không tồn tại hoặc thuộc user/tenant khác.
- Trường requestId trùng nếu ứng dụng có idempotency/đối chiếu hồi đáp.
- Payload lớn hơn **giới hạn đã công bố** ở mức nhỏ có kiểm soát trong lab.
- Binary message khi protocol chỉ cho phép text (hoặc ngược lại).

Khi thử các trường hợp này, mục tiêu là thấy **lỗi xác định, không rò dữ liệu, không thay đổi trạng thái và không làm hỏng các kết nối khác**. Không dùng dữ liệu khai thác XSS, deserialization phức tạp, nén cực lớn hoặc lỗi parser gây quá tải để “chứng minh” ứng dụng có vấn đề trong bài lab cơ bản.

### 5.3. Giới hạn kích thước và backpressure

WebSocket có thể gửi nhiều thông điệp liên tục mà không có chu kỳ request/response như HTTP REST. Phải xem cả:

- **Kích thước message sau khi ghép các frame**, không chỉ kích thước frame đơn.
- Số lượng message/giây hoặc quota theo **connection, user và tenant**.
- Số subscription trên một connection và tổng subscription/user.
- Số message đang chờ xử lý, hàng đợi outbound, khả năng server/client chậm.
- Giới hạn nén/giải nén, bộ nhớ và CPU; rủi ro message bị nén nhỏ nhưng mở rộng lớn.
- Idle timeout, heartbeat và giải phóng tài nguyên khi close.

Khi server nhận dữ liệu nhanh hơn khả năng xử lý hoặc client đọc event chậm, cần **backpressure, queue limit và policy ngắt kết nối** theo thiết kế. Không tăng hàng nghìn kết nối hoặc gửi message liên tục trên staging dùng chung; hiệu năng/stress test cần kế hoạch và phê duyệt riêng.

### 5.4. Error message không được tiết lộ dữ liệu nội bộ

Ví dụ thông điệp lỗi hợp lý:

~~~json
{
  "type": "error",
  "requestId": "REQ-1004",
  "code": "ACCESS_DENIED",
  "message": "Action is not permitted"
}
~~~

Không nên gửi stack trace, đường dẫn filesystem, connection string hoặc secret vào error frame. Cũng cần chú ý lỗi “room không tồn tại” so với “không có quyền” có thể tiết lộ sự tồn tại của tài nguyên; cách phản hồi phụ thuộc policy, không phải lúc nào cũng cần cùng mã lỗi.

## 6. Lớp 3 — Phiên: quyền có thay đổi khi socket đang mở?

### 6.1. Khác biệt quan trọng với REST

Trong REST, một resource server thường nhìn thấy token/cookie trên **mỗi request**. Với WebSocket, sau handshake kết nối vẫn có thể mở **hàng chục phút hoặc nhiều giờ**. Nếu server chỉ xác thực lúc đầu rồi giữ một principal cố định, các sự kiện sau đó có thể được gửi ngay cả khi:

- Access token dùng để mở socket đã hết hạn.
- Người dùng đã logout ở một tab khác.
- Admin thu hồi quyền truy cập room hoặc đổi role.
- Membership ở tenant bị vô hiệu hóa.
- Session server bị thu hồi hoặc tài khoản bị khóa.
- Người dùng mất quyền xem tài nguyên sau khi kết nối được thiết lập.

**Không mặc định rằng token hết hạn sẽ tự động đóng WebSocket.** HTTP Authorization thường không được gửi lại cho từng WebSocket message; ứng dụng phải có chính sách riêng cho phiên lâu dài, revalidation, logout/revocation và các message yêu cầu quyền.

### 6.2. Cần xác định chính sách phiên của hệ thống

Trước khi test, hỏi chủ dịch vụ:

1. Xác thực xảy ra ở handshake, một message AUTH sau khi kết nối hay cả hai?
2. Principal được gắn vào connection như thế nào? Có tách tenant và quyền từng kênh?
3. Access token hết hạn thì đóng socket, yêu cầu reauthenticate hay tiếp tục tới một giới hạn connection lifetime?
4. Khi user logout hoặc session bị revoke, hệ thống có đóng socket hoặc hủy subscription không?
5. Khi quyền với ROOM-A bị thu hồi, server có ngừng gửi event private ngay theo policy không?
6. Nếu client reconnect bằng cookie/token cũ, kết nối có bị từ chối?
7. Có idle timeout, heartbeat, max connection lifetime, cơ chế cleanup và message queue nào?
8. Nếu nhiều tab của cùng user mở socket, thay đổi quyền có được áp cho tất cả connection không?

Không có một quy tắc duy nhất “mọi token hết hạn phải close chính xác lúc exp” cho tất cả giao thức. **Điều quan trọng là chính sách rõ ràng, độ trễ thu hồi quyền chấp nhận được và không có truy cập trái quyền ngoài chính sách**.

### 6.3. Máy trạng thái phiên đề xuất

~~~mermaid
stateDiagram-v2
    [*] --> DISCONNECTED
    DISCONNECTED --> CONNECTING: Bắt đầu handshake
    CONNECTING --> UNAUTHENTICATED: Kết nối công khai
    CONNECTING --> AUTHENTICATED: Auth hợp lệ và được xác minh
    CONNECTING --> DENIED: Handshake bị từ chối
    UNAUTHENTICATED --> AUTHENTICATED: AUTH hợp lệ nếu protocol hỗ trợ
    UNAUTHENTICATED --> DENIED: Gọi action private
    AUTHENTICATED --> REVALIDATING: Hết hạn / đổi quyền / checkpoint
    REVALIDATING --> AUTHENTICATED: Xác minh lại thành công
    REVALIDATING --> REVOKED: Không còn quyền
    AUTHENTICATED --> REVOKED: Logout / revoke
    REVOKED --> DISCONNECTED: Close và cleanup
    AUTHENTICATED --> DISCONNECTED: Close / network drop
    DENIED --> DISCONNECTED: Close hoặc không upgrade
~~~

Sơ đồ thể hiện **mô hình kiểm thử**, không phải định nghĩa trạng thái chuẩn của RFC. Một ứng dụng có thể chỉ hỗ trợ kết nối khi auth sẵn, không có trạng thái UNAUTHENTICATED sau upgrade.

### 6.4. Ma trận thời gian và thay đổi quyền

| Ca | Trước khi kết nối | Trong lúc kết nối | Kỳ vọng cần xác minh |
|---|---|---|---|
| S1 | MEMBER_A có quyền ROOM-A | Giữ quyền | Tiếp tục nhận event hợp lệ |
| S2 | MEMBER_A có quyền ROOM-A | Logout/thu hồi phiên | Không còn nhận dữ liệu private sau ngưỡng policy |
| S3 | Token gần hết hạn | Token hết hạn | Có revalidate/close theo policy, không mặc định tiếp tục mãi |
| S4 | MEMBER_A subscribe ROOM-A | Mất quyền xem ROOM-A | Subscription/event tuân theo quyền mới |
| S5 | MEMBER_A thuộc T1 | Membership T1 bị thu hồi | Không nhận event riêng T1 ngoài ngưỡng đã duyệt |
| S6 | Session bị revoke | Reconnect bằng credential cũ | Từ chối nếu credential không còn hợp lệ |
| S7 | Kết nối bị ngắt mạng | Client tự reconnect | Xác thực lại; không tin role từ client cũ |
| S8 | Hai tab cùng user | Logout ở tab thứ nhất | Tab còn lại cũng phải tuân theo chính sách revoke |

Các ca S2–S5 cần có **cơ chế đổi quyền giả trong test harness**; không thu hồi quyền của user thật hoặc ngắt kết nối production để thử. Nếu không có quyền thay đổi membership, giữ trạng thái BLOCKED_SCOPE.

### 6.5. Tài khoản test và token rotation

Với access token ngắn hạn, việc refresh có thể xảy ra tại client/app trước khi reconnect hoặc qua cơ chế ứng dụng thiết kế riêng. Không tự cho rằng một socket đã mở sẽ cập nhật Authorization header sau refresh; thông thường nó **không thực hiện lại handshake** cho mỗi message.

Nếu hệ thống thiết kế message REAUTH, test phải xác minh:

- Message đó có ràng buộc với đúng connection và principal không?
- Token mới được xác minh issuer/audience/signature/expiry và role/tenant như thế nào?
- Subscription từ principal cũ có bị rà soát hoặc hủy khi identity/role thay đổi không?
- Khi reauth thất bại, các message private tiếp theo có bị chặn không?
- Không ghi token trong WebSocket History, stdout, HAR hoặc artifact CI.

Nếu tổ chức dùng **refresh token rotation**, không chia sẻ refresh token giữa các socket/worker rồi refresh đồng thời bằng token cũ: có thể kích hoạt reuse detection và vô hiệu phiên. Cần một bộ điều phối refresh theo danh tính; scanner chỉ sử dụng credential được cấp và che secret.

### 6.6. Reconnect là một lần xác thực mới

Client có thể tự reconnect sau mạng chập chờn. Một số thư viện tự gửi lại subscription hoặc các message còn chờ. Khi kiểm thử:

1. Ghi session ID/logical connection ID đã làm sạch và thời điểm disconnect.
2. Xác minh credential được dùng trong handshake mới là hợp lệ.
3. Kiểm tra server không tự phục hồi quyền đã thu hồi chỉ vì client nhớ roomId cũ.
4. Không gửi lại message có tác dụng phụ nếu trạng thái xử lý trước mất mạng chưa rõ.
5. Xác minh cơ chế resume/replay dữ liệu chỉ gửi những event client còn quyền xem.

Một kết nối bị ngắt sau khi gửi approve không chứng minh approve chưa được xử lý; thao tác có thể đã được worker nhận. Cần kiểm tra transaction/event fixture trước khi retry, và chỉ retry có kiểm soát khi contract hỗ trợ idempotency.

## 7. Lập test case theo ba lớp và theo bằng chứng

### 7.1. Template một ca kiểm thử

~~~yaml
test_id: WS-AUTHZ-SUBSCRIBE-001
environment: staging
revision: "<COMMIT_SHA>"
transport: "wss"
endpoint: "wss://app-staging.example.test/ws"
protocol: "json-messages-v1"
phase: "message"
principal: "MEMBER_B"
tenant: "T1"
precondition:
  - "MEMBER_B authenticated and session verified"
  - "ROOM-A belongs to MEMBER_A and is not shared with B"
message:
  type: "subscribe"
  requestId: "REQ-TEST-0001"
  roomId: "ROOM-A"
expected:
  authorized: false
  data_leak: false
  effect: "No subscription created"
limits:
  max_connections: 1
  max_messages: 5
  no_parallel_scan: true
classification: "NOT_RUN"
~~~

Đây là **hồ sơ kiểm thử minh họa**, không phải YAML có thể đưa trực tiếp cho ZAP. Trường authorized/response có thể cần định nghĩa riêng trong test runner; một số ứng dụng từ chối bằng error message, một số đóng kết nối hoặc không phát sự kiện.

### 7.2. Bằng chứng cần lưu

| Lớp | Bằng chứng | Những kết luận **không** được suy tự động |
|---|---|---|
| Handshake | URL, Origin, auth context, request/response và transport đã dùng | 101 không chứng minh quyền subscribe/action |
| Message | Type, requestId, principal, room/object, ack/error, server event | Error message không chứng minh không có tác dụng phụ |
| Session | Thời điểm auth/revoke/expiry, close/reconnect, event sau thay đổi | Không có event không chứng minh đã revoke nếu không có event test |
| Hệ thống | Fixture state, audit log, owner/tenant, release revision | Log thiếu chưa chắc hành động không xảy ra |
| Công cụ | ZAP version/add-on, client version, scan scope | Tool kết thúc không chứng minh mọi message được kiểm thử |

Tất cả bằng chứng phải dùng **dữ liệu giả**, được giảm thiểu thông tin và che Cookie/Authorization/token/ticket. Tránh đưa body chứa PII hoặc nội dung phòng riêng thật vào log.

### 7.3. Đối chứng dương và âm

Một test âm tốt cần **ca dương liên quan**. Nếu MEMBER_B không nhận được event ROOM-A, có thể do authz đúng, nhưng cũng có thể do server không phát event, subscription sai định dạng hoặc kết nối bị lỗi.

Quy trình đối chứng:

1. MEMBER_A subscribe ROOM-A thành công.
2. Test harness phát một **event giả có requestId riêng** trong ROOM-A.
3. A nhận event đúng schema.
4. MEMBER_B thử subscribe ROOM-A trong session riêng.
5. Harness phát một event giả thứ hai, phân biệt được với event trước.
6. Kiểm tra B không nhận event riêng và server không tạo subscription trái quyền.

Nếu không có event từ harness hoặc thiếu log subscription, kết quả nên là **INCONCLUSIVE**, không mặc định PASS.

## 8. Dùng OWASP ZAP kiểm thử WebSocket có kiểm soát

### 8.1. Vai trò và giới hạn thực tế của ZAP

ZAP có thể quan sát lưu lượng HTTP handshake và, với thành phần WebSocket thích hợp trong phiên bản đang dùng, quan sát các WebSocket message qua proxy. Hãy kiểm tra phiên bản ZAP, add-on, kiểu protocol và cấu hình proxy của browser/client.

**Không giả định rằng**:

- Traditional spider tự khám phá tất cả message action hoặc destination.
- API import OpenAPI mô tả đầy đủ WebSocket message.
- Passive scan HTTP bao phủ toàn bộ WebSocket frame/payload.
- Active scan tự hiểu role, owner, tenant, subscription và trạng thái của mỗi connection.
- Một cuộc quét HTTP trả 0 alert chứng minh WebSocket an toàn.

Một số workflow WebSocket cần **test client và integration harness riêng** để tạo đúng message, sự kiện, trạng thái và account; ZAP phục vụ quan sát và hỗ trợ phân tích chứ không thay thế assertions nghiệp vụ.

### 8.2. Quy trình quan sát qua proxy

1. Khởi tạo **origin staging và context** đã được phê duyệt; tách khỏi IdP hoặc host bên thứ ba.
2. Dùng browser/test client cấu hình WebSocket qua proxy khi công cụ/protocol cho phép.
3. Đăng nhập bằng tài khoản test; xác minh identity/tenant qua HTTP endpoint read-only thích hợp.
4. Mở một kết nối WSS trong phạm vi, ghi trạng thái handshake và subprotocol.
5. Gửi một message **read-only/subscribe** có dữ liệu giả đã được định nghĩa trước.
6. Quan sát message client→server và server→client, requestId, roomId, ack/error.
7. Thực hiện ca âm dưới account khác, **không tái sử dụng session/cookie của ca dương**.
8. Kiểm tra close/reconnect theo policy rồi đối chiếu với event, fixture và log backend đã được phép đọc.
9. Lưu trace đã che secret, ghi ca PASS/FAIL/BLOCKED/INCONCLUSIVE.

Không tự phát lại message approve/publish có tác dụng phụ chỉ vì thấy nó trong History. Chức năng có tác dụng phụ cần integration test và cơ chế cleanup riêng.

### 8.3. Giữ phân biệt các mức quan sát

**Handshake accepted:** Kết nối được nâng cấp hoặc thiết lập theo transport hợp lệ. Chưa chứng minh principal có quyền.

**Message accepted:** Server nhận hoặc xác nhận message theo protocol. Chưa chắc subscription tạo thành công hoặc action đã thực thi.

**Authorized effect:** Server đã thực hiện đúng hành động hoặc phát dữ liệu với principal/tài nguyên đúng policy; đây là điều phải so với mục tiêu kiểm thử.

**Negative authorization:** Khi principal không có quyền, phải chứng minh **không có dữ liệu/tác động trái quyền** trong điều kiện thử. Chỉ không có ack ở client chưa đủ nếu server vẫn làm việc ngầm.

### 8.4. Kiểm soát tốc độ, timeout và số kết nối

Kết nối WebSocket mở lâu có thể tiêu tốn socket, bộ nhớ, buffer và subscription slots. Cần đặt:

- Giới hạn connection đồng thời theo account và toàn bài test.
- Tốc độ message thấp với ngân sách tổng; mọi retry cũng tính quota.
- Timeout hợp lý cho chờ ack/event, heartbeat và tổng ca test.
- Thời gian giữ connection tối đa theo lab để tránh sót connection.
- Stop criteria khi 429/5xx, close bất thường, nhiều lỗi server, queue tăng hoặc owner yêu cầu.

**Không cố tình tạo hàng nghìn socket hoặc gửi message vô hạn** để tìm dấu hiệu chịu tải nếu chưa có bài stress/load test riêng được phê duyệt. WebSocket DAST an toàn không phải thử khả năng DoS ngoài kế hoạch.

## 9. Đọc và rà soát mã Java/Spring WebSocket

### 9.1. Handshake auth và message auth là hai trách nhiệm

Trong Spring, ứng dụng có thể sử dụng WebSocket handler thuần hoặc **STOMP over WebSocket** với @MessageMapping, broker destinations và interceptors. Cơ chế principal có thể được kế thừa từ HTTP handshake hoặc được thiết lập trong quá trình CONNECT/khung authentication của protocol tùy thiết kế.

Ví dụ một endpoint đăng ký WebSocket theo cấu hình minh họa:

~~~java
@Configuration
@EnableWebSocket
class WebSocketConfig implements WebSocketConfigurer {
    private final WebSocketHandler reportHandler;
    private final HandshakeInterceptor authenticationInterceptor;

    @Override
    public void registerWebSocketHandlers(WebSocketHandlerRegistry registry) {
        registry.addHandler(reportHandler, "/ws/reports")
                .addInterceptors(authenticationInterceptor)
                .setAllowedOrigins("https://app-staging.example.test");
    }
}
~~~

Ví dụ này thể hiện **vị trí cấu hình**, không phải implementation đầy đủ. Phải kiểm tra interceptor có thực sự xác minh credential, từ chối handshake trái policy và gắn đúng principal với connection hay không. AllowedOrigins chỉ là một phần của chính sách browser Origin; nó không thay cho authentication. Nếu hệ thống sử dụng Spring Security filters, gateway hoặc STOMP broker, cần xem cấu hình liên quan.

### 9.2. Một handler dễ có nguy cơ BOLA

~~~java
// Pseudocode Java/Spring: KHÔNG AN TOÀN nếu quyền không được kiểm tra.
void onMessage(WebSocketSession session, SubscribeRequest request) {
    String roomId = request.roomId();
    roomSubscriptions.subscribe(session.getId(), roomId);
}
~~~

Nếu roomId do client gửi và hệ thống chỉ dựa vào connection đã login mà không so principal với quyền đọc roomId, một MEMBER có thể đăng ký nhận event của phòng không thuộc quyền. **Subscribe** cũng là một hành động cần authorization, dù nó chưa làm thay đổi database.

Một thiết kế minh họa:

~~~java
void onMessage(WebSocketSession session, SubscribeRequest request) {
    Principal principal = session.getPrincipal();
    if (principal == null) {
        rejectMessage(session, request.requestId(), "AUTH_REQUIRED");
        return;
    }

    Room room = rooms.findById(request.roomId()).orElse(null);
    if (room == null || !accessPolicy.canRead(principal, room)) {
        rejectMessage(session, request.requestId(), "ACCESS_DENIED");
        return;
    }

    roomSubscriptions.subscribe(session.getId(), room.id());
}
~~~

Đoạn code là **logic tham khảo**, với classes/methods giả định và chưa xử lý toàn bộ concurrency, lỗi, close/revoke, quota hoặc các điều kiện bất đồng bộ. Trong sản phẩm:

- accessPolicy phải dùng **principal và membership đã được server xác minh**, không lấy role từ message.
- Permission cần áp dụng khi subscribe và khi phát event nếu policy yêu cầu cập nhật tức thời/thu hồi.
- Không giữ subscription cũ vô hạn nếu tài khoản logout hoặc quyền thay đổi.
- Kiểm tra tenant, chủ sở hữu, quyền chia sẻ, trạng thái và điều kiện nghiệp vụ.
- Hạn chế số subscription, độ dài roomId và thao tác trên kênh.

### 9.3. STOMP: CONNECT/SUBSCRIBE/SEND và broker

Với STOMP over WebSocket, **HTTP handshake** và **STOMP CONNECT** là các bước khác nhau. Ứng dụng có thể nhận người dùng từ phiên HTTP hoặc cấu hình xử lý credential ở inbound channel. Không tự kết luận header STOMP login/passcode được xác thực nếu code không sử dụng chúng.

Các ranh giới cần kiểm tra:

| Khung STOMP / đường xử lý | Câu hỏi bảo mật |
|---|---|
| CONNECT | Từ đâu có principal? Credential được xác minh khi nào? |
| SUBSCRIBE tới /topic/... | User có quyền **nhận** dữ liệu của destination không? |
| SEND tới /app/... | User có quyền **gửi hành động** này không? |
| SEND tới /topic/... | Client có được gửi trực tiếp vào destination broadcast không? |
| Message từ @MessageMapping | Service kiểm tra action/object/tenant như thế nào? |
| Broker relay / user destination | Routing, session cleanup và quyền nhận có nhất quán không? |
| DISCONNECT | Hủy subscription, dọn tài nguyên, audit ra sao? |

**Chỉ bảo vệ @MessageMapping không tự ngăn mọi dữ liệu private bị subscribe** nếu broker/destination policy cho phép subscribe trái quyền. Phải kiểm tra cả inbound subscribe/send và cách server phát message ra các kênh, nhất là khi có simple broker hoặc broker relay.

Một ví dụ annotation:

~~~java
@Controller
class ReportMessageController {
    private final ReportService reports;

    @MessageMapping("/reports.status")
    void getStatus(StatusRequest request, Principal principal) {
        if (principal == null) {
            throw new AccessDeniedException("Authentication required");
        }
        Report report = reports.findById(request.reportId()).orElseThrow();
        if (!reports.canRead(principal, report)) {
            throw new AccessDeniedException("Not permitted");
        }
        // Gửi status cho principal/connection đã được kiểm tra.
    }
}
~~~

Đây không phải chương trình chạy hoàn chỉnh. Cần kiểm tra phương thức phân phối response, quyền trên topic/subscription, serialization, principal được thiết lập từ đâu và cơ chế xử lý exception của STOMP.

### 9.4. Authorization khi phát sự kiện

Tình huống:

~~~text
09:00 MEMBER_A subscribe ROOM-A hợp lệ.
09:05 Quyền MEMBER_A trên ROOM-A bị thu hồi.
09:06 Worker phát event report-ready vào ROOM-A.
~~~

Nếu server chỉ kiểm tra lúc subscribe, A có thể vẫn nhận event lúc 09:06. Tùy policy, hệ thống cần hủy subscription khi quyền đổi, kiểm tra quyền trước khi dispatch, giới hạn lifetime hoặc áp một cơ chế nhất quán khác. Kế hoạch kiểm thử phải ghi **thời gian chấp nhận được để quyền mới có hiệu lực** thay vì chỉ hỏi “socket có còn mở không”.

Một kết nối có thể vẫn mở cho kênh public trong khi không được nhận event private. Không phải mọi revoke đều bắt buộc close toàn bộ kết nối, miễn là policy trên dữ liệu và action vẫn được thực thi.

## 10. Kết hợp Semgrep và CodeQL vào kế hoạch

### 10.1. Dùng SAST để tạo inventory, không suy kết luận lỗ hổng

Semgrep có thể gợi ý vị trí khai báo route/handler và nơi user input được chuyển vào thao tác subscribe/publish. Ví dụ rule cú pháp nhỏ để rà soát nơi đăng ký endpoint WebSocket trong Spring:

~~~yaml
rules:
  - id: spring-websocket-handler-registration-review
    languages: [java]
    severity: INFO
    message: >-
      Rà soát WebSocket handler: handshake auth, Origin,
      session, subscription và message authorization.
    pattern: $REGISTRY.addHandler($HANDLER, ...)
~~~

**Giới hạn:** Rule chỉ tìm một dạng gọi addHandler; có thể bỏ sót STOMP endpoint, cấu hình tạo qua bean, wrapper, framework khác và cũng không biết handler có an toàn hay không. Một handler hợp lệ vẫn khớp rule. Cần thử rule bằng fixture theo phiên bản Semgrep/Java thật, không coi snippet là bộ rule hoàn chỉnh.

Với STOMP, có thể xây rule khác rà soát @MessageMapping hoặc ChannelInterceptor để biết các điểm chính sách cần xem. Tránh rule “thiếu annotation => lỗ hổng” vì auth có thể nằm ở HTTP filter, channel interceptor hoặc service.

### 10.2. CodeQL và source-to-sink cho thông điệp

Trong mô hình data flow, những điểm đáng quan tâm:

| Thành phần | Ví dụ | Cần xác minh |
|---|---|---|
| Source | roomId, reportId, action, tenantId từ JSON/STOMP message | Dữ liệu có do client kiểm soát không? |
| Propagation | Handler → service → repository hoặc broker | Dữ liệu được biến đổi/truyền qua những lớp nào? |
| Sink | Truy vấn bản ghi, gửi event, cập nhật trạng thái, subscription | Có quyết định quyền ngay trước action không? |
| Identity | WebSocketSession.getPrincipal(), SecurityContext | Có được xác minh và còn hợp lệ theo policy không? |
| Guard | accessPolicy.canRead/canApprove và query scoping | Có gắn với đúng principal và resource không? |
| Runtime | Endpoint/protocol/profile triển khai | Code có được gọi trong môi trường thực không? |

CodeQL có thể hỗ trợ truy vấn AST, lời gọi, data flow/taint theo ngôn ngữ/framework và thư viện truy vấn được dùng. **Không khẳng định** CodeQL hoặc Semgrep hiểu mọi quyền nghiệp vụ của STOMP, Socket.IO, WebSocket thuần, broker và các service được gọi qua message queue.

### 10.3. Ví dụ triage finding tĩnh

SAST phát hiện handler nhận roomId và gọi subscribe(sessionId, roomId) mà không thấy guard tại handler. Có ít nhất ba khả năng:

1. **Thiếu authorization thật:** không tầng nào kiểm tra quyền với roomId.
2. **Guard nằm ở service/interceptor:** SAST chưa mô hình hóa hoặc chưa theo được.
3. **Route không triển khai hoặc không nhận dữ liệu từ user:** cần xác minh runtime/source.

Để kết luận, xem quyền ở handler, interceptor, policy service, subscription manager, broker route, bản deploy và kiểm thử bằng hai account trên ROOM-A giả. Một lần thử không thấy event **không đủ đóng false positive** khi chưa có event đối chứng.

## 11. Quy trình kiểm thử tích hợp và phân loại kết quả

### 11.1. Sáu bước vận hành

1. **Chốt hợp đồng:** host WSS, protocol, origin, auth, message schema, role, tenant, room/fixture, giới hạn và tác động.
2. **Inventory:** đọc cấu hình endpoint, OpenAPI/tài liệu giao thức, controller/handler, broker destinations và những sự kiện được client sử dụng.
3. **Handshake:** thử hợp lệ và trái policy bằng session test; ghi TLS, HTTP status/transport, Origin, subprotocol, bước auth.
4. **Message:** thử ca dương/âm cho subscribe/publish/approve, schema, object ID và tenant, có event fixture đối chứng.
5. **Session:** test token expiry, logout, revoke, reconnect và cleanup theo cơ chế test an toàn được phê duyệt.
6. **Triage & hồi quy:** đối chiếu response/message/effect với policy, viết test và lưu bằng chứng theo revision.

Không gộp mọi bước thành một lượt fuzzing. Những ca có tác dụng phụ nên có integration harness riêng với cleanup và khả năng quan sát trạng thái cuối.

### 11.2. Nhãn kết quả

| Nhãn | Dùng khi |
|---|---|
| PASS | Đường kiểm thử có bằng chứng hành vi đúng policy |
| FAIL | Hành vi trái policy được xác minh bằng account/fixture hợp lệ |
| BLOCKED_AUTH | Không chứng minh được principal/session trong ca test |
| BLOCKED_SCOPE | Chưa có quyền thử endpoint, message hoặc tác động cần thiết |
| BLOCKED_ENV | Endpoint, broker, fixture hoặc observability chưa sẵn sàng |
| BLOCKED_THROTTLED | Bị quota/rate limit theo policy, không thể tiếp tục |
| INCONCLUSIVE | Đã gửi/nhận message nhưng chưa xác minh được tác động hoặc nguồn dữ liệu |
| NOT_RUN | Chưa thực hiện |

**Ca âm không nhận event** có thể bị INCONCLUSIVE nếu event không được phát hoặc room test không tồn tại. **Ca dương không có ack** có thể là lỗi mạng/session chứ không phải permission denied. Quy tắc báo cáo phải mô tả rõ **dấu hiệu nào đủ để đánh giá**.

### 11.3. Các trường hợp dễ gây false positive/false negative

| Quan sát | Nhầm lẫn thường gặp | Điều tra thêm |
|---|---|---|
| HTTP 101 | “Đã vượt qua mọi auth” | Kiểm tra quyền message và subscription |
| Origin bị từ chối | “Không có CSWSH ở mọi hoàn cảnh” | Xem allowlist, cookie, client không phải browser |
| 200 của /login | “Kết nối đã được xác thực” | Đọc redirect và trạng thái WS thực |
| Không có event cho MEMBER_B | “Bị chặn đúng quyền” | Có event test được phát và A nhận không? |
| MEMBER_B nhận event ROOM-A | “Chắc chắn BOLA” | Có quyền chia sẻ hợp lệ không, session B thật không? |
| Token hết hạn nhưng socket vẫn mở | “Luôn là lỗ hổng” | Policy có giới hạn quyền và thời điểm revalidation không? |
| Socket close sau revoke | “Mọi subscription đã hủy” | Kiểm tra queue/event sau close và các connection khác |
| Error message thành công | “Action thực thi thành công” | Xác minh database/worker fixture |
| 429/timeout trong test | “Không có lỗ hổng” | Giảm tốc, đánh dấu blocked và bổ sung quan sát |

### 11.4. Kết luận tác động bảo mật

Một **message private từ ROOM-A được gửi cho MEMBER_B dù không có quyền**, trên một kết nối đã xác minh B và với fixture không được chia sẻ, là bằng chứng đáng kể về lỗi phân quyền. Cần xem lớp gây lỗi là handler, broker, routing hay cache, nhưng **tác động rò rỉ** vẫn quan trọng.

Một kết nối được nâng cấp thành công với ANON có thể là hợp lệ nếu chỉ phục vụ kênh public; không nên đánh mức severity cao chỉ từ 101. Một lần thiếu Origin check cũng là ứng viên cần xem cookie cross-site và policy, không tự khẳng định đã khai thác CSWSH.

## 12. Tích hợp WebSocket security vào CI/CD

### 12.1. Những tầng kiểm thử phù hợp

~~~mermaid
flowchart TD
    A[PR thay đổi WebSocket handler/protocol] --> B[SAST Semgrep/CodeQL và review policy]
    B --> C[Unit test validator + authorization policy]
    C --> D[Integration test broker, fixture và session]
    D --> E[Deploy staging theo revision]
    E --> F[WebSocket client + ZAP quan sát có giới hạn]
    F --> G[Handshake / message / session evidence]
    G --> H[Triage PASS/FAIL/BLOCKED]
    H --> I[CI gate và báo cáo coverage]
~~~

**Unit tests** tập trung schema, validation và quyền với principal/room/report giả. **Integration tests** cần broker/session store, event emission và trạng thái resource. **DAST** trên staging xác minh TLS/proxy, auth, Origin, reconnect và luồng message thật. Không thay thế test policy chuyên biệt chỉ bằng việc ZAP báo 0 alert.

### 12.2. Manifest kiểm thử minh họa

~~~yaml
service: reports-websocket
environment: staging
deployment_revision: "<COMMIT_SHA>"
endpoint: "wss://app-staging.example.test/ws"
protocol: "json-messages-v1"
allowed_origins:
  - "https://app-staging.example.test"
test_identities: [ANON, MEMBER_A, MEMBER_B, MEMBER_T2, ADMIN_T1]
phases:
  handshake: [valid_session, anonymous, invalid_token, origin_policy]
  message: [subscribe_owner, subscribe_other, subscribe_other_tenant]
  session: [expiry, logout, permission_revoke, reconnect]
effects:
  read_only_messages: [subscribe, getStatus]
  state_changing_messages: "isolated-integration-test-only"
limits:
  connections_per_account: 1
  messages_per_case: 5
  global_deadline_minutes: 20
report:
  capture_handshake: true
  capture_message_outcomes: true
  capture_identity_at_test: true
  redact_credentials: true
~~~

Đây là **manifest chính sách minh họa**, không phải YAML có thể chạy trực tiếp bằng ZAP Automation Framework. Cần triển khai bằng test client, integration runner và thành phần ZAP thực sự hỗ trợ protocol/phiên bản đang dùng.

### 12.3. Đo coverage riêng cho từng lớp

~~~text
Handshake coverage =
  số ca handshake thuộc scope được đánh giá hợp lệ
  / số ca handshake được phê duyệt

Message authorization coverage =
  số ca principal + message type + destination + object + state
  được thực hiện với bằng chứng hợp lệ
  / số ca message authorization được phê duyệt

Session lifecycle coverage =
  số ca expiry + logout + revoke + reconnect có bằng chứng
  / số ca session lifecycle được phê duyệt
~~~

Không gộp các mẫu số thành một số “WebSocket coverage” thiếu định nghĩa. Một kết nối hợp lệ và một subscribe thành công của owner không bao phủ subscribe của account khác tenant hay permission revoke khi socket đang mở.

Ví dụ **24 ca message** gồm 13 PASS, 3 FAIL, 5 BLOCKED và 3 NOT_RUN. Số ca có đủ bằng chứng đánh giá là **(13 + 3) / 24 = 66,7%** (làm tròn). Tám ca còn lại không phải PASS, ba FAIL cần điều tra. Một job hoàn tất không đồng nghĩa mọi message đã được kiểm thử.

### 12.4. Release gate và giới hạn tác động

- Chặn release theo policy khi có **rò dữ liệu private hoặc thực hiện action trái quyền đã xác nhận**.
- Với ca BLOCKED/INCONCLUSIVE, lưu owner, nguyên nhân và việc cần làm; không âm thầm gộp PASS.
- Khi thay đổi auth, broker routing hoặc role/tenant policy, chạy lại ca âm cùng role khác object và khác tenant.
- Khi có thay đổi timeout, token TTL, reconnect hoặc logout, chạy lại ca session lifecycle.
- Không lưu token/cookie/ticket hoặc payload chứa dữ liệu riêng trong artifacts của CI.
- Không chạy load test hay chủ động làm ngập kết nối trên staging dùng chung; test tài nguyên cần phê duyệt riêng.

## 13. Bài thực hành: kế hoạch kiểm thử kênh thông báo báo cáo

**Bối cảnh:** Một ứng dụng báo cáo staging cung cấp WebSocket tại wss://app-staging.example.test/ws. Frontend dùng cookie phiên, trình duyệt gửi Origin; backend nhận JSON message. Có ba tài khoản giả: MEMBER_A thuộc T1 và sở hữu ROOM-A, MEMBER_B thuộc T1 nhưng không có quyền vào ROOM-A, MEMBER_T2 thuộc T2. Một tài khoản MANAGER_T1 được phép duyệt báo cáo thuộc nhóm được giao. ROOM-A có sự kiện giả REPORT-READY-01. Hệ thống hỗ trợ logout và thu hồi quyền trong một test harness cô lập.

**Quyền kiểm thử:** Chỉ một kết nối trên mỗi tài khoản cùng lúc; số message thấp; chỉ chạy subscribe, getStatus và các thao tác quản trị phiên đã chuẩn bị. Message approve làm thay đổi dữ liệu chỉ chạy trong integration test riêng với rollback. Không gửi tới production hay IdP ngoài phạm vi.

### Dữ liệu ban đầu

**Handshake được ghi nhận với MEMBER_A:**

~~~http
GET /ws HTTP/1.1
Host: app-staging.example.test
Upgrade: websocket
Connection: Upgrade
Sec-WebSocket-Version: 13
Sec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==
Origin: https://app-staging.example.test
Cookie: session=<REDACTED_MEMBER_A_TEST_COOKIE>
~~~

~~~http
HTTP/1.1 101 Switching Protocols
Upgrade: websocket
Connection: Upgrade
Sec-WebSocket-Accept: s3pPLMBiTxaQ9kYGzzhZRbK+xOo=
~~~

**Message client gửi:**

~~~json
{"type":"subscribe","requestId":"REQ-A1","roomId":"ROOM-A"}
~~~

**Server gửi lại sau event fixture:**

~~~json
{"type":"event","requestId":"REQ-A1","roomId":"ROOM-A","event":"report-ready","reportId":"RPT-A"}
~~~

### Nhiệm vụ A — Phân tích handshake

Trả lời:

1. HTTP 101 chứng minh điều gì và **chưa chứng minh điều gì** về quyền đọc ROOM-A?
2. Sec-WebSocket-Key có phải là chứng thực người dùng không?
3. Nêu ba điều kiện cần kiểm tra để đánh giá CSWSH khi ứng dụng dùng cookie.
4. Nếu ANON cũng nhận 101 nhưng chỉ được đọc kênh public, có chắc là lỗ hổng không?

### Nhiệm vụ B — Ma trận quyền subscribe

Tạo ít nhất sáu ca từ các principal ANON, MEMBER_A, MEMBER_B và MEMBER_T2 cho subscribe ROOM-A, ROOM-B, room không tồn tại và một kênh public. Ghi:

- Danh tính và tenant thực tế, được kiểm chứng trước request.
- Room ID, quyền sở hữu và khả năng chia sẻ.
- Message gửi cùng requestId riêng.
- Dự kiến ack/error và **sự kiện được/không được nhận**.
- Bằng chứng dương để xác nhận event fixture thực sự được phát.

**Câu hỏi phụ:** Vì sao chỉ thấy MEMBER_B không nhận event trong năm giây chưa đủ khẳng định backend từ chối đúng quyền?

### Nhiệm vụ C — Kiểm tra quyền khi phiên thay đổi

Từ lúc MEMBER_A đã subscribe ROOM-A:

1. Test harness thu hồi quyền của A trên ROOM-A.
2. Phát event fixture thứ hai vào ROOM-A.
3. Kiểm tra A có nhận event private sau khoảng thời gian áp quyền được chính sách cho phép không.
4. Thử reconnect bằng credential đã bị thu hồi hoặc hết hạn.
5. Kiểm tra connection/subscription được dọn theo policy.

Phân biệt lỗi **socket vẫn mở nhưng không còn nhận dữ liệu private** với **socket vẫn nhận event private**. Không tự kết luận mọi socket phải close ngay nếu policy chỉ yêu cầu hủy subscription.

### Nhiệm vụ D — Đọc kết quả bất thường

| Quan sát | Bạn có thể kết luận gì? |
|---|---|
| MEMBER_A handshake 101 | ? |
| MEMBER_B handshake 101, subscribe ROOM-A trả ACCESS_DENIED | ? |
| MEMBER_B không nhận event, nhưng A cũng không nhận | ? |
| Origin giả bị server từ chối | ? |
| Token A hết hạn nhưng A vẫn nhận message private | ? |
| Sau revoke, A vẫn mở socket nhưng không nhận event private | ? |
| Message approve của MEMBER trả accepted, job chưa có log | ? |

### Nhiệm vụ E — Tìm điểm cần review trong Spring

Giả sử handler có logic:

~~~java
void handleSubscribe(WebSocketSession session, SubscribeRequest req) {
    subscriptions.add(session.getId(), req.roomId());
}
~~~

Hãy chỉ ra những check còn thiếu có thể có: authentication, nguồn principal, quyền trên room, tenant, giới hạn subscription, cleanup, kiểm tra sau revoke. Nêu những cấu hình khác phải đọc trước khi khẳng định handler đang có lỗ hổng runtime.

### Nhiệm vụ F — Tính độ bao phủ

Nhóm thiết kế ba tập:

| Tập | Tổng số ca | Có kết quả hợp lệ | Blocked/Not run |
|---|---:|---:|---:|
| Handshake | 8 | 7 | 1 |
| Message authorization | 24 | 16 | 8 |
| Session lifecycle | 10 | 4 | 6 |

Tính tỷ lệ coverage từng lớp. Vì sao không nên gộp thành một số duy nhất rồi tuyên bố “WebSocket đã kiểm thử đầy đủ”?

### Gợi ý đáp án

1. **A:** HTTP 101 theo HTTP/1.1 chứng minh kết nối được nâng cấp theo giao thức; không chứng minh role/room permission. Sec-WebSocket-Key không phải user token. Với CSWSH cần xét cookie có được gửi cross-site không, Origin validation và quyền trên message; anonymous 101 có thể đúng với kênh public.
2. **B:** Cần ca dương MEMBER_A nhận event ROOM-A, ca âm MEMBER_B và MEMBER_T2 không nhận event ROOM-A khi không có quyền, cùng ca public/ANON theo contract. Nếu A cũng không nhận event, có thể fixture không phát hoặc kết nối lỗi; ca âm chưa đủ bằng chứng nên INCONCLUSIVE.
3. **C:** Sau thu hồi quyền, server phải áp chính sách quyền mới theo thời hạn đã công bố; có thể đóng socket, hủy subscription hoặc kiểm tra quyền ở dispatch. Reconnect với credential không hợp lệ phải từ chối/chỉ giới hạn public theo policy.
4. **D:** 101 không chứng minh phân quyền; ACCESS_DENIED là bằng chứng từ chối trong context đã test nhưng cần bảo đảm B không nhận event private. Origin bị từ chối chỉ chứng minh trường hợp thử. Token hết hạn mà còn nhận dữ liệu cần so với policy revalidation. Socket mở nhưng không nhận private event có thể đúng. Accepted chưa chứng minh action hoàn tất.
5. **E:** Chưa thấy guard trong snippet, nhưng có thể guard ở handshake/filter/interceptor/service hoặc subscription manager. Cần đối chiếu code theo bản deploy và kiểm thử principal/room fixture để kết luận.
6. **F:** Handshake = **7/8 = 87,5%**; message = **16/24 ≈ 66,7%**; session = **4/10 = 40%**. Mỗi lớp có mẫu số, hành vi và mức rủi ro khác nhau; còn nhiều ca chưa được xác minh.

### Tiêu chí hoàn thành

- Kế hoạch có ít nhất một ca **handshake hợp lệ** và một ca **handshake bị từ chối** theo chính sách.
- Có ca dương/âm quyền **subscribe/publish hoặc action** trên room/object test.
- Có mô tả cách nhận biết chính xác principal và trạng thái token/session.
- Có ca **logout/revoke/reconnect** và tiêu chí đánh giá không nhận dữ liệu private trái quyền.
- Có giới hạn connection/message, scope, timeout, stop criteria, chủ sở hữu và dữ liệu giả.
- Báo riêng coverage và tình trạng PASS/FAIL/BLOCKED/INCONCLUSIVE từng lớp.

## 14. Checklist trước khi xác nhận an toàn WebSocket

### Handshake

- [ ] Host, scheme wss, path, protocol và môi trường đúng phạm vi.
- [ ] Đã xác nhận WebSocket thuần, STOMP hay Socket.IO và transport thực tế.
- [ ] Không suy authentication chỉ từ 101 hoặc Sec-WebSocket-Key.
- [ ] Kiểm tra token/cookie hợp lệ, không hợp lệ, hết hạn và anonymous theo policy.
- [ ] Đánh giá Origin/cookie/SameSite trong mô hình browser, không coi Origin là user auth.
- [ ] Kiểm tra allowed origins/subprotocol, gateway/TLS termination và lỗi trước upgrade.
- [ ] Không active scan hệ thống IdP hoặc host ngoài scope.

### Message và subscription

- [ ] Có danh sách message types, schema, destination, action và mức tác động.
- [ ] Kiểm tra role, owner, tenant, nhóm và trạng thái trên từng message nhạy cảm.
- [ ] Không tin role/tenant/ownerId do client tự khai khi chưa xác minh.
- [ ] Kiểm tra quyền subscribe **và** quyền nhận event private.
- [ ] Có event fixture/ack/error để phân biệt từ chối với thiếu sự kiện.
- [ ] Có giới hạn payload sau fragmentation, compression, queue, rate và subscription.
- [ ] Xử lý JSON/binary sai kiểu, message thiếu field và action lạ an toàn.
- [ ] Không chỉ nhìn response accepted mà bỏ qua hiệu ứng của worker.

### Phiên và vòng đời

- [ ] Ghi policy khi access token hết hạn, logout, revoke, đổi role/tenant.
- [ ] Kiểm tra reconnect thực hiện xác thực mới, không tự phục hồi quyền cũ trái policy.
- [ ] Kiểm tra hủy subscription và chặn event khi quyền thay đổi.
- [ ] Tách session giữa các account; che token/cookie trong log và artifacts.
- [ ] Có heartbeat/idle timeout, close cleanup và ngân sách kết nối.
- [ ] Không retry message có tác dụng phụ khi kết quả trước chưa rõ.

### SAST/DAST và CI/CD

- [ ] SAST tìm handler, policy, luồng message và broker theo đúng framework.
- [ ] DAST/ZAP có bằng chứng handshake, message và session trong bản deploy được kiểm thử.
- [ ] Có account, fixture, requestId và event ID riêng cho ca dương/âm.
- [ ] Không nhầm code review, 0 alert hoặc socket 101 với coverage toàn diện.
- [ ] Phân loại PASS/FAIL/BLOCKED/INCONCLUSIVE/NOT_RUN đúng bằng chứng.
- [ ] Lưu revision, protocol/tool version, policy, owner, stop criteria và coverage theo lớp.
- [ ] Không tạo tải, phá hoại dữ liệu hoặc truy cập ngoài phạm vi được phê duyệt.

## Tổng kết

Kiểm thử WebSocket cần **ba lớp bằng chứng khác nhau**: **handshake** chứng minh cách thiết lập kết nối và xác thực ban đầu; **message** chứng minh schema, quyền action, subscription và dữ liệu thực; **session** chứng minh chính sách vẫn được thực thi khi token hết hạn, quyền bị thu hồi hoặc client reconnect. Một HTTP 101 không chứng minh quyền đọc room, một event không nhận được không chứng minh đã bị từ chối, và một kết nối còn mở sau logout không tự là lỗ hổng nếu quyền private đã bị vô hiệu đúng chính sách.

Trong **DEVSECOPS_SAST_DAST**, Semgrep và CodeQL giúp tìm các điểm cần rà soát ở controller, handler, interceptor, service và broker; OWASP ZAP cùng WebSocket test client giúp quan sát ứng dụng chạy; integration test với dữ liệu giả giúp xác minh tác dụng phụ và các thay đổi trạng thái phiên. Kế hoạch có giá trị khi ghi rõ **origin, danh tính, tenant, kênh, message type, trạng thái, giới hạn tác động và bằng chứng**, đồng thời theo dõi độ bao phủ handshake/message/session trong CI/CD thay vì chỉ dựa vào số kết nối hoặc thông báo “0 alert”.
