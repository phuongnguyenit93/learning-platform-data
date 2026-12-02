# WebSocket endpoint

WebSocket endpoint là điểm cuối cho phép client và server duy trì một kết nối hai chiều để trao đổi message trong cùng một phiên kết nối. Khác với mô hình HTTP request/response thông thường, WebSocket có thể giữ kết nối mở và gửi dữ liệu theo cả hai hướng mà không cần client tạo một HTTP request mới cho từng message. Cơ chế này phù hợp với chat, thông báo trực tiếp, bảng điều khiển cập nhật liên tục, cộng tác thời gian thực và dữ liệu trạng thái.

Trong quản lý web attack surface, WebSocket endpoint cần được kiểm kê như một giao diện ứng dụng có xác thực, phân quyền, dữ liệu và vòng đời riêng. Một endpoint như `/ws` có thể phục vụ nhiều chức năng hoặc channel khác nhau; chỉ ghi hostname và port sẽ không cho biết ai có thể kết nối, message nào được chấp nhận, người dùng có thể tham gia room nào hoặc dữ liệu nào được phát ra.

Kết nối WebSocket thường bắt đầu bằng một HTTP handshake, sau đó được nâng cấp thành kết nối WebSocket. Các kiểm soát ở thời điểm handshake chỉ là một phần của bảo mật. Ứng dụng còn phải xác minh từng message, giới hạn tài nguyên, quản lý session kéo dài và thu hồi quyền khi danh tính hoặc trạng thái nghiệp vụ thay đổi.

## 1. WebSocket endpoint là gì?

WebSocket là giao thức hai chiều được định nghĩa trong RFC 6455. Client thường bắt đầu kết nối bằng URI có scheme `ws://` hoặc `wss://`. Trong trường hợp HTTP/1.1 truyền thống, client gửi request handshake với header yêu cầu nâng cấp giao thức; server chấp nhận bằng phản hồi `101 Switching Protocols` nếu quá trình thương lượng hợp lệ. Sau đó hai bên trao đổi frame WebSocket trên kết nối đã thiết lập.

`wss://` sử dụng TLS để bảo vệ dữ liệu trên đường truyền, tương tự vai trò của HTTPS đối với HTTP. Trong môi trường thực tế, kết nối có thể đi qua CDN, reverse proxy, load balancer hoặc API gateway trước khi đến ứng dụng. Các thành phần trung gian phải hỗ trợ và cấu hình đúng việc chuyển tiếp WebSocket, timeout và header cần thiết.

Một WebSocket endpoint thường được xác định bởi các thuộc tính:

- **Host/domain:** virtual host hoặc tên miền tiếp nhận kết nối.
- **Path:** đường dẫn như `/ws`, `/realtime` hoặc `/socket`.
- **Scheme và transport:** `ws` hoặc `wss`, thường đi qua TCP và TLS khi dùng `wss`.
- **Subprotocol:** giao thức ứng dụng được thương lượng qua `Sec-WebSocket-Protocol`, nếu có.
- **Handshake policy:** Origin được chấp nhận, xác thực ban đầu và giới hạn kết nối.
- **Message contract:** loại message, schema, kích thước, hành động và phản hồi.
- **Channel hoặc room:** phạm vi dữ liệu mà kết nối được phép tham gia.
- **Identity và authorization:** người dùng hoặc workload nào kết nối được và được phép làm gì.
- **Lifecycle:** thời hạn, heartbeat, re-authentication, close code và cơ chế thu hồi.

Ví dụ, `wss://realtime.example.test/ws` có thể cho phép người dùng đã đăng nhập nhận thông báo đơn hàng. Một kết nối khác đến cùng path có thể đăng ký channel hỗ trợ khách hàng hoặc cập nhật bảng điều khiển. Dù URL giống nhau, các hành động và quyền cần kiểm soát có thể khác nhau theo loại message và channel.

## 2. WebSocket khác HTTP polling và Server-Sent Events

Các công nghệ thời gian thực có mô hình kết nối và bề mặt bảo mật khác nhau.

| Cơ chế | Hướng dữ liệu | Đặc điểm | Điểm cần xem xét |
|---|---|---|---|
| HTTP polling | Client hỏi, server trả lời | Mỗi lần cập nhật thường tạo request mới | Rate limit, xác thực mỗi request, cache và tải request |
| Long polling | Client gửi request và server giữ request đến khi có dữ liệu hoặc timeout | Request HTTP tồn tại lâu rồi được tạo lại | Timeout proxy, số request đồng thời và session |
| Server-Sent Events (SSE) | Server gửi đến client | Một luồng HTTP một chiều, client thường dùng request riêng để gửi dữ liệu | Auth, stream lifetime, reconnect và quyền dữ liệu |
| WebSocket | Hai chiều | Kết nối lâu dài, message có thể được gửi từ cả hai phía | Handshake, Origin, auth, quyền từng message, backpressure và connection lifecycle |

Không nên chọn WebSocket chỉ vì cần cập nhật nhanh. Nếu ứng dụng chỉ cần server gửi sự kiện một chiều, SSE có thể đơn giản hơn. Nếu cần giao tiếp hai chiều liên tục và độ trễ thấp, WebSocket có thể phù hợp nhưng đòi hỏi quản lý trạng thái kết nối, tài nguyên và quyền lâu dài.

## 3. Đường đi của một kết nối WebSocket

Một kết nối có thể đi qua nhiều lớp trước khi được nâng cấp và chuyển tiếp đến ứng dụng.

```mermaid
flowchart LR
    C[Browser / Client] --> D[DNS]
    D --> T[TLS termination]
    T --> E[CDN / WAF / Load Balancer]
    E --> P[Reverse Proxy / Gateway]
    P --> H[WebSocket handshake handler]
    H --> A[Authentication]
    A --> Z[Connection authorization]
    Z --> M[Message dispatcher]
    M --> R[Room / Channel service]
    R --> S[Application services]
    S --> DB[(Database / Event store)]
```

Ở mỗi lớp, cần hiểu thành phần nào chịu trách nhiệm và dữ liệu nào được chuyển tiếp:

- DNS đưa hostname đến địa chỉ dịch vụ hoặc lớp edge.
- TLS bảo vệ kết nối đến điểm kết thúc TLS; nếu TLS được kết thúc tại proxy, cần bảo vệ hop từ proxy đến backend theo kiến trúc.
- CDN, WAF và load balancer phải hỗ trợ nâng cấp WebSocket, giữ kết nối theo timeout phù hợp và chuyển tiếp đúng header.
- Reverse proxy định tuyến path và có thể thêm hoặc thay đổi header. Backend chỉ nên tin header proxy từ nguồn proxy đã xác minh.
- Handshake handler xác minh protocol, Origin và điều kiện kết nối.
- Authentication xác định caller; authorization quyết định caller được kết nối hoặc tham gia phạm vi nào.
- Message dispatcher kiểm tra loại message, schema, quyền và giới hạn trước khi gọi service.
- Channel service phân phối dữ liệu đến đúng người nhận hoặc room.

Không mặc định rằng WAF hoặc gateway đã bảo vệ mọi message sau handshake. Một số lớp edge chỉ đánh giá request ban đầu; dữ liệu WebSocket sau khi nâng cấp có thể không đi qua cùng bộ quy tắc HTTP như trước. Cần xác minh khả năng kiểm tra message của từng sản phẩm và đặt kiểm soát cần thiết trong ứng dụng.

## 4. Handshake và thương lượng kết nối

Handshake là giai đoạn client yêu cầu nâng cấp từ HTTP sang WebSocket. Với HTTP/1.1, request thường chứa `Upgrade: websocket`, `Connection: Upgrade`, `Sec-WebSocket-Key` và `Sec-WebSocket-Version`. Server trả về mã `101` khi chấp nhận nâng cấp. Các giao thức HTTP mới hơn có thể sử dụng cơ chế extended CONNECT theo hỗ trợ của client và hạ tầng; không nên giả định mọi đường đi đều dùng cùng một kiểu handshake.

Trong inventory, cần ghi nhận:

- URL và path được dùng cho handshake.
- HTTP version và cơ chế nâng cấp được hỗ trợ.
- Header hoặc thông tin cần thiết cho định tuyến.
- Origin policy và subprotocol được chấp nhận.
- Cơ chế xác thực trước hoặc trong handshake.
- Điều kiện từ chối và mã lỗi khi handshake không hợp lệ.
- Timeout, giới hạn kích thước header và giới hạn số kết nối.

Subprotocol giúp client và server thống nhất giao thức ứng dụng, ví dụ một định dạng message hoặc API realtime cụ thể. Server nên chỉ chấp nhận subprotocol đã định nghĩa và client cần xác minh server chọn đúng giá trị mong đợi. Không dùng subprotocol như một bí mật hoặc thay thế xác thực.

Handshake thành công chỉ chứng minh kết nối đã được thiết lập. Nó không có nghĩa client được phép đọc mọi dữ liệu hoặc gửi mọi loại message. Những quyền đó phải được kiểm tra ở các bước tiếp theo.

## 5. Phân loại các nhóm WebSocket endpoint

Một ứng dụng có thể dùng WebSocket cho nhiều mục đích. Nên phân loại theo chức năng và loại caller thay vì gộp tất cả vào một bản ghi chung.

| Nhóm | Ví dụ | Rủi ro cần xem xét |
|---|---|---|
| Chat và messaging | Chat cá nhân, nhóm hỗ trợ, tin nhắn nội bộ | Rò rỉ giữa room, giả mạo người gửi, spam và lưu trữ nội dung |
| Notification | Trạng thái đơn hàng, cảnh báo, thông báo tài khoản | Phát nhầm dữ liệu cho user hoặc tenant khác |
| Dashboard realtime | Metrics, trạng thái giao dịch, vận hành | Lộ thông tin nội bộ và quyền truy cập dữ liệu quản trị |
| Collaboration | Chỉnh sửa tài liệu, con trỏ, presence | Truy cập tài liệu sai quyền, xung đột cập nhật và lạm dụng message |
| Trading hoặc giao dịch | Giá, trạng thái lệnh, sự kiện tài chính | Toàn vẹn dữ liệu, thứ tự sự kiện và quyền thực hiện hành động |
| Device/IoT gateway | Telemetry, lệnh điều khiển thiết bị | Danh tính thiết bị, phân quyền command và an toàn vận hành |
| Admin/operations | Điều khiển tác vụ, log stream, console | Quyền đặc quyền, audit, session lifetime và kiểm soát truy cập |
| Service-to-service | Event stream nội bộ giữa workload | Danh tính workload, mTLS, quyền channel và phân đoạn mạng |

Các endpoint điều khiển thiết bị hoặc tác vụ đặc quyền cần được đánh giá theo hậu quả của message. Một kết nối chỉ dùng để nhận thông báo có thể có yêu cầu khác với kết nối cho phép gửi lệnh thay đổi trạng thái.

## 6. Thiết kế WebSocket inventory

Mỗi bản ghi nên mô tả endpoint, handshake, caller, message contract và phạm vi dữ liệu. Nếu một URL phục vụ nhiều subprotocol hoặc chức năng, cần liên kết các operation và policy riêng để không che khuất khác biệt về quyền.

| Nhóm trường | Trường gợi ý | Mục đích |
|---|---|---|
| Định danh | Endpoint ID, application ID, service ID | Liên kết với inventory ứng dụng |
| Địa chỉ | Host, path, scheme, port, environment | Xác định điểm kết nối |
| Protocol | WebSocket version, HTTP handshake mode, subprotocol | Xác định cơ chế thương lượng |
| Exposure | Internet, partner, internal, admin-only | Xác định nguồn có thể tiếp cận |
| Origin | Allowed origins, validation policy | Xác định trang web nào được phép khởi tạo kết nối theo policy |
| Authentication | Cookie session, bearer token, mTLS, workload identity | Xác định caller được nhận diện thế nào |
| Authorization | Role, tenant, room/channel, message action | Xác định quyền ở từng phạm vi |
| Message contract | Message type, schema/version, size limit | Xác định dữ liệu được chấp nhận |
| Lifecycle | Idle timeout, max duration, heartbeat, re-auth | Quản lý kết nối kéo dài |
| Resource limits | Connections/user/IP, rate, queue, payload size | Giảm lạm dụng tài nguyên |
| Controls | TLS, validation, audit, origin check, backpressure | Ghi nhận kiểm soát |
| Dependencies | Gateway, broker, pub/sub, database, downstream service | Hiểu luồng dữ liệu và tác động |
| Ownership | Business owner, technical owner, operations | Giao rà soát và xử lý |
| Evidence | Source, observed_at, review date, change reference | Truy vết và đánh giá độ mới |

Ví dụ bản ghi:

```yaml
endpoint_id: customer-notification-ws-prod
application: commerce-web
service: realtime-notification
endpoint:
  scheme: wss
  host: realtime.example.test
  path: /ws/notifications
  port: 443
subprotocols:
  - notification.v1
exposure: internet
origin_policy:
  mode: exact_allowlist
  allowed_origins:
    - https://shop.example.test
authentication:
  method: session_cookie
  revalidation: on_sensitive_action
authorization:
  scope: user_and_tenant
  channels: user_notifications
message_contract:
  schema_version: 1
  max_message_bytes: 16384
  allowed_types: [subscribe, unsubscribe, acknowledge]
lifecycle:
  idle_timeout_seconds: 300
  heartbeat_seconds: 30
  max_connection_seconds: 3600
controls:
  tls: required
  per_message_authorization: true
  audit_events: enabled
owner: commerce-platform
lifecycle_status: active
```

Các giá trị chỉ minh họa. Schema thực tế cần dùng enum và đơn vị thống nhất. Không lưu session cookie, bearer token, private key hoặc secret trong inventory; chỉ lưu loại cơ chế và tham chiếu đến hệ thống quản lý credential khi cần.

## 7. Xác thực kết nối

WebSocket thường dùng một HTTP handshake ban đầu, vì vậy ứng dụng có thể tận dụng cơ chế xác thực hiện có nhưng cần chú ý cách browser và client gửi thông tin xác thực.

Các cách thường gặp:

- **Session cookie:** trình duyệt có thể tự gửi cookie phù hợp với domain/path trong handshake. Cách này thuận tiện nhưng cần xem xét CSWSH, cookie flags và Origin validation.
- **Bearer token:** client gửi token nếu thư viện hỗ trợ custom header. Browser WebSocket API chuẩn không cho phép tùy ý thiết lập mọi request header, nên kiến trúc browser thường cần cơ chế khác.
- **Token trong message đầu tiên:** client gửi một message xác thực sau khi kết nối. Server phải giữ kết nối ở trạng thái chưa xác thực, không phát dữ liệu hoặc cho tham gia channel trước khi xác minh thành công.
- **Ticket ngắn hạn:** client lấy ticket dùng một lần hoặc có thời hạn rất ngắn qua một HTTP endpoint đã xác thực rồi dùng trong handshake. Ticket cần được ràng buộc với mục đích, audience và thời hạn.
- **Mutual TLS hoặc workload identity:** phù hợp với một số kết nối máy-máy; cần xác minh danh tính certificate hoặc workload và ánh xạ sang quyền ứng dụng.

Tránh đưa bearer token dài hạn vào query string nếu có lựa chọn khác. URL có thể xuất hiện trong access log, proxy log, telemetry hoặc hệ thống giám sát. Nếu kiến trúc buộc phải dùng ticket trong URL, ticket cần thời hạn ngắn, chỉ dùng một lần, scope hẹp và không được ghi nguyên vẹn vào log.

### Xác thực sau handshake

Nếu xác thực được thực hiện bằng message đầu tiên, server nên áp dụng trạng thái kết nối rõ ràng:

1. Kết nối mới ở trạng thái `unauthenticated`.
2. Chỉ chấp nhận message xác thực có schema và kích thước giới hạn.
3. Xác minh ticket/token, audience, expiry, issuer và trạng thái thu hồi.
4. Gắn principal, tenant và thời hạn credential vào connection context.
5. Chỉ sau khi xác minh thành công mới cho phép subscribe hoặc thực hiện message nghiệp vụ.
6. Đóng kết nối nếu không xác thực trong thời gian quy định hoặc có lỗi xác thực lặp lại.

Không để một kết nối chưa xác thực đăng ký channel, nhận broadcast hoặc gọi service nghiệp vụ. Việc xác thực một lần cũng không có nghĩa quyền sẽ luôn hợp lệ trong toàn bộ thời gian kết nối.

## 8. Origin validation và Cross-Site WebSocket Hijacking

Browser thường gửi header `Origin` khi khởi tạo WebSocket từ một trang web. Nếu server dựa vào cookie session tự động được trình duyệt gửi mà không kiểm tra Origin phù hợp, một trang web độc hại có thể khiến browser của người dùng đã đăng nhập mở kết nối đến ứng dụng. Tình huống này được gọi là Cross-Site WebSocket Hijacking (CSWSH): kết nối có thể sử dụng session của nạn nhân trong khi trang khởi tạo không thuộc origin đáng tin cậy.

Các biện pháp cần xem xét:

- Dùng allowlist origin chính xác theo scheme, host và port khi ứng dụng dựa vào browser cookie.
- So sánh origin theo parser chuẩn; tránh kiểm tra chuỗi con hoặc wildcard quá rộng.
- Từ chối Origin không hợp lệ hoặc thiếu Origin trong luồng browser nếu policy yêu cầu Origin.
- Không coi Origin là danh tính người dùng; client không phải browser có thể tự tạo header này.
- Kết hợp xác thực thực sự và authorization cho mọi hành động.
- Dùng cookie `Secure`, `HttpOnly`, `SameSite` phù hợp; lưu ý hành vi cross-site và yêu cầu của kiến trúc.
- Kiểm tra lại Origin policy ở mọi hostname và đường đi qua proxy.

Origin validation là kiểm soát bổ sung cho mô hình browser. Nó không thay thế xác thực token, mTLS hoặc quyền truy cập. Với client không phải browser, cần dựa vào cơ chế xác thực phù hợp thay vì tin header Origin.

## 9. Phân quyền ở cấp connection, channel và message

Một lỗi thiết kế thường gặp là xác thực người dùng lúc mở kết nối rồi cho phép mọi message hoặc channel. WebSocket có thể sống lâu, trong khi quyền, vai trò hoặc quan hệ với tenant thay đổi. Vì vậy, authorization cần được thực hiện ở nhiều cấp.

**Connection-level authorization** quyết định caller có được mở kết nối đến endpoint hay không. Ví dụ, chỉ người dùng đã đăng nhập hoặc workload có certificate hợp lệ mới được kết nối.

**Channel/room authorization** quyết định caller có được tham gia một phạm vi dữ liệu hay không. Ví dụ, người dùng chỉ được subscribe room của cuộc hội thoại mà họ là thành viên; nhân viên hỗ trợ chỉ được xem ticket thuộc phạm vi được giao.

**Message/action authorization** quyết định caller có được thực hiện hành động cụ thể không. Ví dụ, người dùng có thể nhận thông báo nhưng không được gửi lệnh thay đổi trạng thái đơn hàng; một thành viên có thể đọc room nhưng không có quyền thêm người dùng khác.

Các nguyên tắc cần áp dụng:

- Lấy user ID, tenant ID và role từ identity context đã xác minh, không tin các giá trị do client tự gửi trong message.
- Kiểm tra quyền với đối tượng và hành động ở phía server trước khi đọc hoặc thay đổi dữ liệu.
- Khi subscribe room, xác minh quan hệ thành viên hiện tại trước khi thêm connection vào room.
- Không dùng tên room khó đoán như một biện pháp bảo mật.
- Kiểm tra quyền lại khi nhận message nhạy cảm và khi quyền có thể thay đổi trong phiên.
- Thu hồi hoặc cập nhật membership khi user bị khóa, rời tenant, bị gỡ khỏi room hoặc session bị revoke.
- Không phát broadcast dữ liệu nhạy cảm đến toàn bộ connection chỉ vì chúng cùng kết nối một endpoint.

## 10. Message schema và xử lý dữ liệu

Sau handshake, ứng dụng nhận các message có thể chứa JSON, binary hoặc định dạng tùy chỉnh. Mỗi loại message nên có schema, version, giới hạn và quy tắc nghiệp vụ rõ ràng.

Ví dụ một message subscribe hợp lệ:

```json
{
  "type": "subscribe",
  "version": 1,
  "channel": "order-status",
  "resourceId": "order-123"
}
```

`resourceId` trong ví dụ là dữ liệu do client gửi, không phải bằng chứng rằng client có quyền truy cập đơn hàng đó. Server phải lấy principal từ connection context và kiểm tra quyền đối với resource trước khi đăng ký channel.

Các kiểm soát message nên gồm:

- Allowlist message type và schema version được hỗ trợ.
- Kiểm tra kiểu, trường bắt buộc, độ dài chuỗi, range số và cấu trúc lồng nhau.
- Giới hạn kích thước frame/message và số phần tử trong collection.
- Từ chối trường không được hỗ trợ khi có nguy cơ gây hiểu nhầm hoặc bypass logic.
- Chuẩn hóa encoding và xử lý dữ liệu theo context; escape output khi đưa vào HTML.
- Kiểm tra quyền và quy tắc nghiệp vụ trước khi gọi downstream service.
- Giới hạn số message, tốc độ, độ sâu xử lý và số tác vụ đồng thời trên mỗi connection.
- Dùng idempotency hoặc sequence/version phù hợp cho hành động có thể bị gửi lại.
- Xử lý lỗi an toàn, không trả stack trace, query hoặc dữ liệu nội bộ.

Không tin `userId`, `tenantId`, `role`, `isAdmin` hoặc `channel` do client gửi để quyết định quyền. Những trường này chỉ là dữ liệu yêu cầu; server cần xác minh và ánh xạ chúng với danh tính cùng quyền hiện tại.

## 11. Quản lý channel, room và phát dữ liệu

Channel hoặc room thường được dùng để phân phối message đến một nhóm connection. Đây là ranh giới dữ liệu quan trọng, đặc biệt với ứng dụng nhiều tenant.

Một thiết kế an toàn nên:

- Xác định ai được tạo, tham gia, rời và quản lý channel.
- Ánh xạ channel với resource hoặc tenant ở server-side.
- Kiểm tra membership và quyền trước khi subscribe.
- Tách channel public, tenant-specific, user-specific và administrative.
- Không dùng tên channel do client tự chọn làm tiêu chí duy nhất để phân phối dữ liệu.
- Kiểm tra quyền trước khi broadcast event và xác định danh sách recipient ở server.
- Xử lý việc user rời tenant, bị khóa hoặc mất quyền trong khi kết nối còn mở.
- Có quy trình dọn membership khi connection đóng bất thường hoặc node bị restart.

Đối với broadcast, cần biết message có chứa dữ liệu riêng tư hay không. Một event có thể chỉ thông báo “đơn hàng đã thay đổi” nhưng payload kèm địa chỉ giao hàng hoặc giá trị thanh toán sẽ có mức nhạy cảm cao hơn. Chỉ gửi các trường cần thiết cho từng recipient.

## 12. Quản lý vòng đời kết nối và session dài hạn

WebSocket connection có thể tồn tại lâu hơn một HTTP request. Session có thể hết hạn, người dùng bị đăng xuất, token bị thu hồi hoặc quyền thay đổi trong khi kết nối vẫn mở.

Các thuộc tính cần thiết kế:

- **Idle timeout:** đóng kết nối không có hoạt động trong khoảng thời gian được xác định.
- **Maximum connection age:** giới hạn tuổi tối đa để buộc làm mới xác thực khi phù hợp.
- **Heartbeat/ping-pong:** phát hiện kết nối chết và giải phóng tài nguyên không còn sử dụng.
- **Re-authentication:** yêu cầu xác minh lại khi credential hết hạn hoặc trước hành động nhạy cảm.
- **Revocation:** đóng kết nối khi session, user, device hoặc workload identity bị thu hồi.
- **Membership refresh:** cập nhật channel và quyền khi user đổi tenant hoặc bị gỡ khỏi room.
- **Graceful close:** dùng close code và reason phù hợp, không để lộ thông tin nhạy cảm.
- **Reconnect policy:** giới hạn retry và dùng exponential backoff để tránh tạo bão kết nối.

Không dựa hoàn toàn vào việc client tự gửi logout để thu hồi session. Server cần có cách liên kết connection với session/principal và đóng các connection tương ứng khi nhận sự kiện revoke hoặc khi xác minh quyền thất bại.

## 13. Giới hạn tài nguyên và chống lạm dụng

WebSocket giữ tài nguyên trong suốt thời gian kết nối. Một client có thể tạo nhiều connection, gửi message liên tục, gửi payload lớn hoặc không đọc dữ liệu server gửi. Vì vậy, rate limit theo HTTP request ở handshake là chưa đủ.

Các giới hạn cần xem xét:

| Giới hạn | Mục tiêu |
|---|---|
| Connections per user/device/IP | Hạn chế tạo quá nhiều connection |
| Handshake rate | Giảm connection churn và lạm dụng handshake |
| Message rate | Hạn chế spam và xử lý quá tải |
| Message/frame size | Ngăn payload quá lớn và tiêu thụ bộ nhớ |
| Concurrent operations | Giới hạn tác vụ đang xử lý trên một connection |
| Queue/buffer size | Ngăn message tồn đọng khi client chậm |
| Idle/max connection duration | Giải phóng connection không cần thiết |
| Reconnect backoff | Tránh bão kết nối khi dịch vụ gián đoạn |
| Per-channel subscription count | Hạn chế một client tham gia quá nhiều room |

Áp dụng backpressure khi client không đọc dữ liệu đủ nhanh. Có thể giảm tần suất, gộp sự kiện, bỏ các cập nhật không quan trọng hoặc đóng connection khi vượt ngưỡng đã định nghĩa. Với message quan trọng, cần xác định cơ chế retry hoặc lưu sự kiện để không làm mất dữ liệu nghiệp vụ.

Compression có thể giảm băng thông nhưng cũng làm tăng chi phí CPU và rủi ro liên quan đến dữ liệu bí mật trong một số mô hình nén chung. Chỉ bật khi có nhu cầu, đánh giá cấu hình và tránh trộn dữ liệu bí mật với dữ liệu do attacker kiểm soát trong cùng ngữ cảnh nén nếu điều đó tạo rủi ro suy luận.

## 14. TLS, proxy và cấu hình hạ tầng

Với endpoint được sử dụng qua mạng không tin cậy, ưu tiên `wss://` để mã hóa dữ liệu trên đường truyền và xác minh chứng thư. Nếu TLS kết thúc tại CDN hoặc load balancer, cần bảo vệ và xác thực kết nối từ lớp đó đến backend theo kiến trúc mạng.

Rà soát các thành phần:

- CDN/WAF có hỗ trợ WebSocket và áp dụng policy phù hợp không?
- Load balancer có timeout idle và maximum connection phù hợp không?
- Reverse proxy có chuyển tiếp đúng `Upgrade`/`Connection` header hoặc cơ chế tương ứng không?
- Backend có thể bị truy cập trực tiếp để bỏ qua edge policy không?
- TLS certificate, SNI, hostname và protocol version có đúng không?
- Health check có kiểm tra trạng thái dịch vụ mà không lộ thông tin nội bộ không?
- Autoscaling và deployment có xử lý drain connection trước khi dừng node không?
- Log và tracing có giữ correlation ID mà không ghi token hoặc message nhạy cảm không?

Một proxy có thể đóng connection theo timeout mặc định ngắn hơn ứng dụng. Nếu không đồng bộ timeout, client sẽ thường xuyên bị ngắt và reconnect. Ngược lại, timeout quá dài có thể giữ connection không cần thiết và tiêu thụ tài nguyên. Cần xác định timeout từ đầu đến cuối và kiểm thử trong điều kiện vận hành thực tế.

## 15. Logging, audit và giám sát

Log WebSocket cần đủ thông tin để điều tra nhưng không nên lưu toàn bộ message theo mặc định. Payload có thể chứa nội dung chat, dữ liệu cá nhân, token hoặc thông tin giao dịch.

Nên ghi nhận các sự kiện:

- Handshake thành công/thất bại và lý do tổng quát.
- Endpoint, subprotocol, Origin đã được chuẩn hóa và kết quả policy.
- Principal hoặc service identity đã xác minh, tenant và connection ID nội bộ.
- Subscribe/unsubscribe channel và kết quả authorization.
- Message type, kết quả xử lý, thời gian và mã lỗi; ưu tiên metadata thay vì payload.
- Rate limit, message size violation, queue overflow và connection close.
- Re-authentication, token/session revoke và thay đổi membership.
- Sự kiện quản trị hoặc hành động nghiệp vụ quan trọng.

Không ghi session cookie, bearer token, ticket xác thực, private key hoặc payload nhạy cảm nguyên vẹn. Dùng correlation ID và connection ID không chứa bí mật để nối sự kiện giữa gateway, ứng dụng và downstream service. Giới hạn quyền truy cập log, thời gian lưu giữ và bảo vệ log khỏi sửa đổi trái phép.

Các chỉ số vận hành nên gồm số connection đang mở, handshake rate, tỷ lệ handshake thất bại, số message/giây, message size, queue depth, send latency, reconnect rate, close code, CPU và memory. Theo dõi theo endpoint, tenant hoặc phiên bản để tìm bất thường mà không thu thập nội dung người dùng không cần thiết.

## 16. Các rủi ro WebSocket thường gặp

| Rủi ro | Nguyên nhân | Hướng kiểm soát |
|---|---|---|
| Cross-Site WebSocket Hijacking | Cookie session được gửi tự động nhưng Origin không được xác minh phù hợp | Origin allowlist chính xác, xác thực và cookie policy phù hợp |
| Broken authorization | Chỉ xác thực handshake, không kiểm tra quyền theo message/resource | Authorization ở connection, channel và message/action |
| Cross-tenant data leakage | Client tự chọn room hoặc server broadcast sai phạm vi | Ánh xạ tenant/channel server-side và kiểm tra membership |
| Token leakage | Token dài hạn nằm trong query string hoặc log | Ticket ngắn hạn, redaction và secret-safe telemetry |
| Denial of service | Quá nhiều connection, message lớn hoặc queue không giới hạn | Rate limit, size/concurrency cap, backpressure và timeout |
| Session remains active | Token hết hạn hoặc user bị revoke nhưng socket vẫn mở | Re-auth, revoke event và đóng connection liên quan |
| Message injection/invalid state | Schema yếu hoặc message không được kiểm tra | Schema validation, state machine và business rule |
| Backend bypass | Origin server truy cập trực tiếp ngoài gateway | Network segmentation và chỉ tin proxy đã xác minh |
| Information disclosure | Error hoặc broadcast chứa dữ liệu nội bộ | Error handling an toàn, payload tối thiểu và recipient validation |
| Unsafe compression/configuration | Nén hoặc timeout được bật mà chưa đánh giá tác động | Cấu hình theo threat model và kiểm thử tải phù hợp |

Một handshake thành công không phải bằng chứng rằng endpoint an toàn. Rủi ro thường nằm ở cách ứng dụng xác thực, phân phối message và duy trì quyền trong suốt phiên.

## 17. Xác minh WebSocket endpoint có phạm vi

Kiểm thử cần có quyền rõ ràng, endpoint cụ thể, tài khoản thử nghiệm và giới hạn kết nối/message. Mục tiêu là xác minh cấu hình và kiểm soát trong điều kiện an toàn.

Kế hoạch nên ghi:

- Host, path, environment, subprotocol và owner.
- Vị trí client/scanner và network zone.
- Tài khoản thử nghiệm, tenant và role được phép.
- Origin hợp lệ và Origin bị từ chối dùng trong môi trường thử nghiệm.
- Các message type và channel được phép xác minh.
- Giới hạn connection, message rate, payload size và thời gian.
- Hành động bị loại trừ như gửi lệnh thật, thay đổi dữ liệu production hoặc tạo tải lớn.
- Điều kiện dừng, đầu mối liên hệ và cách bảo vệ bằng chứng.

Các bước kiểm tra có thể gồm:

1. Đối chiếu endpoint với service catalog, router, gateway và cấu hình triển khai.
2. Xác minh TLS, certificate, handshake và subprotocol.
3. Kiểm tra Origin policy bằng client thử nghiệm trong môi trường được duyệt.
4. Xác minh kết nối chưa xác thực không thể subscribe hoặc nhận dữ liệu.
5. Dùng tài khoản và tenant thử nghiệm để kiểm tra quyền tham gia channel.
6. Xác minh từng message type được kiểm tra schema, quyền và giới hạn.
7. Kiểm tra timeout, heartbeat, reconnect, revoke và đóng kết nối.
8. Đối chiếu log/audit để bảo đảm sự kiện được ghi nhận mà không lộ secret.
9. Sau khắc phục, lặp lại đúng phép thử và cập nhật inventory.

Không thử trên room hoặc dữ liệu của người dùng thật ngoài phạm vi. Không gửi message điều khiển thiết bị hoặc hành động giao dịch thật để chứng minh quyền. Nếu phát hiện truy cập vượt quyền, dừng ở mức bằng chứng tối thiểu cần thiết và chuyển cho owner theo quy trình bảo mật.

## 18. Quản lý vòng đời và thay đổi endpoint

WebSocket endpoint thay đổi khi ứng dụng thêm message type, subprotocol, room, gateway route hoặc nhà cung cấp realtime. Một endpoint cũ có thể vẫn được hỗ trợ sau khi frontend đã chuyển sang phiên bản mới; một message type có thể bị bỏ khỏi tài liệu nhưng vẫn được backend chấp nhận.

Những thay đổi cần theo dõi:

- Thêm/xóa host, path, subprotocol hoặc handshake mode.
- Thay đổi Origin allowlist, auth mechanism, cookie policy hoặc token lifetime.
- Thêm message type, channel, room, schema version hoặc quyền mới.
- Thay đổi rate limit, payload size, timeout, heartbeat hoặc compression.
- Thay đổi CDN, WAF, load balancer, reverse proxy và backend mapping.
- Thêm broker, pub/sub, queue hoặc third-party realtime provider.
- Thay đổi session revocation, membership refresh hoặc tenant mapping.
- Endpoint deprecated, client version cũ và ngoại lệ sắp hết hạn.

Với endpoint được quản lý bằng code, đưa thay đổi schema, route và policy vào pull request; cập nhật service catalog và tài liệu client cùng lúc. Với cấu hình gateway hoặc provider, lưu change record và owner. Khi ngừng endpoint hoặc subprotocol, xác minh client còn sử dụng, đóng luồng chuyển đổi, thu hồi credential liên quan và giữ lịch sử theo chính sách.

## 19. Chỉ số quản lý WebSocket endpoint

Các chỉ số nên đo độ bao phủ inventory, chất lượng kiểm soát và tình trạng vận hành.

| Chỉ số | Ý nghĩa |
|---|---|
| Tỷ lệ WebSocket endpoint có owner | Đo trách nhiệm quản lý |
| Tỷ lệ endpoint có Origin policy được ghi nhận | Đo mức độ rõ ràng của browser-origin control |
| Tỷ lệ endpoint có xác thực và authorization được rà soát | Đo mức độ kiểm soát caller và message |
| Số channel chưa có owner hoặc policy | Phát hiện phạm vi dữ liệu chưa rõ |
| Số message type chưa có schema hoặc giới hạn | Phát hiện giao diện xử lý chưa được quản lý |
| Số endpoint không dùng WSS khi cần bảo vệ đường truyền | Theo dõi cấu hình transport |
| Số connection bất thường hoặc vượt giới hạn | Theo dõi lạm dụng tài nguyên |
| Tỷ lệ session revoke đóng connection đúng hạn | Đo hiệu quả thu hồi quyền |
| Tỷ lệ endpoint có kiểm thử lifecycle gần nhất | Đo mức độ xác minh timeout/reconnect/re-auth |
| Thời gian khắc phục phát hiện nghiêm trọng | Đo hiệu quả xử lý rủi ro |

Mỗi chỉ số cần định nghĩa phạm vi, mẫu số, nguồn và chu kỳ đo. Không nên tối ưu bằng cách giảm số connection hợp lệ; mục tiêu là duy trì dịch vụ cần thiết với giới hạn và quyền phù hợp.

## 20. Ví dụ thực hành: rà soát WebSocket thông báo đơn hàng

Một ứng dụng thương mại dùng `wss://realtime.example.test/ws/notifications` để gửi cập nhật đơn hàng đến browser. Service catalog ghi endpoint là public và xác thực bằng session cookie. Khi rà soát, nhóm phát hiện server kiểm tra session trong handshake nhưng cho phép client gửi message `subscribe` với `tenantId` và `orderId` do client tự cung cấp. Server chưa xác minh người dùng có quyền xem đơn hàng đó.

Nhóm mô tả đường đi và các kiểm soát:

| Quan sát | Rủi ro | Hành động |
|---|---|---|
| Cookie được gửi tự động trong handshake | Có nguy cơ CSWSH nếu Origin không được kiểm tra | Áp dụng Origin allowlist chính xác và xác thực session |
| `tenantId` do client cung cấp | Có thể chọn phạm vi tenant khác | Lấy tenant từ identity context đã xác minh |
| `orderId` được dùng để subscribe trực tiếp | Có nguy cơ truy cập dữ liệu đơn hàng ngoài quyền | Kiểm tra quyền đối với từng order trước khi join channel |
| Connection sống lâu sau khi session revoke | Người dùng có thể giữ quyền cũ | Phát sự kiện revoke và đóng connection liên quan |
| Message rate không giới hạn | Có thể tạo tải hoặc spam | Áp dụng rate limit, payload cap và backpressure |

Nhóm tạo hai tài khoản thử nghiệm thuộc hai tenant khác nhau, dùng dữ liệu đơn hàng giả lập và xác minh server chỉ cho phép subscribe vào đơn hàng thuộc tenant tương ứng. Sau khi sửa, nhóm kiểm tra lại Origin, quyền channel, revoke session và log audit. Inventory được cập nhật với message type, channel policy, owner và ngày rà soát.

Ví dụ cho thấy việc xác thực kết nối một lần không thay thế kiểm tra quyền theo từng message và tài nguyên. Một WebSocket endpoint cần được quản lý như một giao diện ứng dụng sống lâu với trạng thái và quan hệ dữ liệu riêng.

## 21. Sai lầm thường gặp

- **Chỉ kiểm kê URL `/ws`:** bỏ qua subprotocol, message type, channel và quyền thực tế.
- **Coi handshake thành công là đã xác thực mọi hành động:** bỏ sót authorization theo message và resource.
- **Không kiểm tra Origin khi dùng cookie session:** tạo nguy cơ CSWSH.
- **Coi Origin là authentication:** client không phải browser có thể tự tạo header này.
- **Tin user/tenant/channel do client gửi:** có thể dẫn đến truy cập chéo tenant hoặc room.
- **Không quản lý session kéo dài:** quyền bị thu hồi nhưng kết nối vẫn hoạt động.
- **Chỉ rate limit handshake:** bỏ qua message flood và queue/buffer growth.
- **Không giới hạn kích thước message:** tăng nguy cơ tiêu thụ bộ nhớ và CPU.
- **Ghi toàn bộ payload vào log:** có thể làm lộ token, dữ liệu cá nhân hoặc nội dung riêng tư.
- **Không kiểm tra đường proxy:** endpoint backend có thể bỏ qua kiểm soát ở edge.
- **Không quản lý reconnect và close:** tạo bão kết nối hoặc giữ tài nguyên mồ côi.
- **Không kiểm tra quyền trước khi broadcast:** phát dữ liệu đến sai người nhận hoặc tenant.

## 22. Checklist quản lý WebSocket endpoint

- [ ] Đã ghi host, path, scheme, port, environment và owner.
- [ ] Đã ghi handshake mode, subprotocol và đường đi qua CDN/proxy/gateway.
- [ ] Đã xác định nguồn caller và exposure: Internet, partner, internal hoặc admin.
- [ ] Đã ghi cơ chế authentication và cách bảo vệ credential.
- [ ] Origin policy được xác định rõ và kiểm tra chính xác khi phù hợp.
- [ ] Connection chưa xác thực không thể nhận dữ liệu hoặc thực hiện hành động nghiệp vụ.
- [ ] Authorization được kiểm tra ở connection, channel/room và từng message/action.
- [ ] User, tenant và resource identity được lấy từ context đã xác minh.
- [ ] Message type có schema, version, giới hạn kích thước và quy tắc nghiệp vụ.
- [ ] Channel/room có owner, membership policy và quy tắc broadcast.
- [ ] Session expiry, re-authentication, revoke và membership refresh được xử lý.
- [ ] Có giới hạn connection, message rate, payload, queue và reconnect.
- [ ] TLS/WSS, proxy timeout, heartbeat và graceful close được cấu hình phù hợp.
- [ ] Log/audit có metadata cần thiết nhưng không lưu secret hoặc payload nhạy cảm.
- [ ] Kiểm thử có phạm vi, tài khoản, tenant, message và điều kiện dừng rõ ràng.
- [ ] Thay đổi endpoint, subprotocol, message schema và channel policy được theo dõi.

WebSocket endpoint là một điểm vào có trạng thái kéo dài và trao đổi dữ liệu hai chiều. Quản lý hiệu quả đòi hỏi kiểm kê handshake, Origin, danh tính, channel, message, quyền, tài nguyên và phụ thuộc trong cùng một mô hình. Khi từng kết nối và message được kiểm soát theo caller cùng ngữ cảnh, tổ chức có thể giảm nguy cơ truy cập chéo dữ liệu, lạm dụng tài nguyên và duy trì attack surface realtime phù hợp với nhu cầu ứng dụng.
