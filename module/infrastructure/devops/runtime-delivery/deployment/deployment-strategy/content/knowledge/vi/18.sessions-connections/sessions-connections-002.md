# Đánh giá sticky session và khả năng chuyển phiên giữa các phiên bản

## 1. Vì sao sticky session quan trọng khi triển khai phiên bản mới?

Trong module **DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY**, người học so sánh Recreate, Rolling Update, Blue-Green và Canary theo downtime, tài nguyên và mức rủi ro. Khi các phiên bản cùng chạy trong giai đoạn chuyển tiếp, request của một người dùng có thể đi tới nhiều Pod hoặc nhiều cụm khác nhau. Nếu ứng dụng lưu trạng thái phiên trong bộ nhớ của từng instance, việc chuyển request có thể làm mất trạng thái hoặc tạo hành vi không nhất quán.

**Sticky session** (session affinity) là cơ chế cố gắng đưa các request tiếp theo của cùng một người dùng hoặc phiên tới cùng một backend trong một khoảng thời gian. Cơ chế này thường được dùng khi ứng dụng giữ state cục bộ, nhưng cũng có thể được dùng để giữ một nhóm người dùng ổn định trong một phiên bản khi chạy Canary hoặc Blue-Green.

Sticky session không phải là một giải pháp lưu trữ session. Nó chỉ giúp định tuyến request tới một nơi nhất định. Nếu Pod bị xóa, node hỏng hoặc backend không còn sẵn sàng, dữ liệu session nằm trong bộ nhớ của backend đó vẫn có thể mất. Ngược lại, một ứng dụng dùng session store dùng chung hoặc thiết kế stateless có thể chuyển request giữa các Pod mà không cần affinity.

Bài học này tập trung vào cách đánh giá sticky session và chuyển phiên giữa các phiên bản trong những tình huống:

- Rolling Update có Pod cũ và mới chạy đồng thời.
- Blue-Green chuyển traffic từ pool cũ sang pool mới.
- Canary chỉ một cohort người dùng được dùng candidate.
- Pod hoặc node cần drain, scale down hoặc thay thế.
- Session format, cookie, token hoặc dữ liệu trong Redis thay đổi.
- Người dùng giữ WebSocket hoặc kết nối dài trong lúc release.

Sau bài học, người học có thể:

1. Phân biệt session affinity với session state và connection stickiness.
2. So sánh affinity theo cookie, source IP, header, hash và kết nối.
3. Đánh giá lợi ích, giới hạn và rủi ro của sticky session.
4. Thiết kế session store dùng chung hoặc token stateless để hỗ trợ chuyển backend.
5. Xây dựng hợp đồng session tương thích giữa phiên bản cũ và mới.
6. Lập kế hoạch migrate session khi Rolling Update, Blue-Green hoặc Canary.
7. Drain kết nối, xử lý reconnect và bảo vệ session trong rollback.
8. Kiểm thử tính liên tục của phiên trên Kubernetes hoặc cloud.

## 2. Session là gì và state nằm ở đâu?

Session đại diện cho trạng thái tương tác của một người dùng hoặc một client trong một khoảng thời gian. Ví dụ:

- Người dùng đã đăng nhập và có principal/role.
- Giỏ hàng hoặc tiến trình checkout.
- Bộ lọc, tùy chọn giao diện hoặc wizard đang thực hiện.
- CSRF token hoặc nonce liên quan tới phiên.
- Trạng thái workflow nhiều bước.
- Subscription và cursor của một kết nối realtime.

Cần phân biệt ba thành phần:

- **Session identifier:** mã định danh mà client gửi trong cookie hoặc header để server tìm phiên.
- **Session state:** dữ liệu thực tế gắn với phiên.
- **Routing affinity:** quy tắc chọn backend cho request mang session identifier đó.

Một cookie có thể chứa session ID, nhưng không nhất thiết chứa toàn bộ session state. Cookie affinity của load balancer có thể ghi tên backend để định tuyến, trong khi ứng dụng vẫn lưu dữ liệu phiên ở Redis hoặc trong memory. Hai loại cookie này có mục đích khác nhau.

### 2.1. Ba mô hình lưu session phổ biến

| Mô hình | Nơi lưu trạng thái | Cách request tìm trạng thái | Khả năng chuyển backend |
|---|---|---|---|
| In-memory session | Bộ nhớ của Pod/instance | Affinity đưa request về đúng instance | Thấp; mất khi instance hỏng hoặc bị thay |
| Centralized session store | Redis, database hoặc store dùng chung | Mọi Pod tra cứu bằng session ID | Cao nếu các phiên bản hiểu cùng schema |
| Stateless token | Client giữ token đã ký/mã hóa | Mỗi Pod xác minh token độc lập | Cao nếu key và claims tương thích |

Mô hình hybrid cũng phổ biến: token mang danh tính và quyền cơ bản, còn state thay đổi thường xuyên được lưu trong Redis. Cách này giảm tải tra cứu nhưng vẫn cho phép thu hồi hoặc cập nhật state ở phía server.

### 2.2. Session lifecycle

Một session thường đi qua các trạng thái:

1. Tạo sau khi xác thực hoặc bắt đầu workflow.
2. Được gia hạn khi người dùng hoạt động.
3. Được đọc và cập nhật qua nhiều request.
4. Có thể được rotate sau login, thay đổi quyền hoặc sự kiện bảo mật.
5. Hết hạn theo idle timeout hoặc absolute lifetime.
6. Bị thu hồi khi logout, reset password hoặc phát hiện rủi ro.

Khi migrate phiên bản, phải giữ các quy tắc này nhất quán. Ví dụ, nếu phiên bản mới thay đổi cách tính idle timeout nhưng phiên bản cũ vẫn chạy, cùng một session có thể bị coi là hết hạn ở Pod này nhưng còn hiệu lực ở Pod khác.

## 3. Sticky session giải quyết vấn đề gì?

### 3.1. Giữ state cục bộ trên cùng instance

Nếu Pod A giữ session của user U trong memory, request kế tiếp của U cần được route về Pod A để tìm thấy state. Nếu request được gửi tới Pod B, Pod B không có session đó và có thể yêu cầu đăng nhập lại hoặc tạo state mới.

Sticky session giúp tránh tình huống này bằng cách gắn user/session với một backend.

### 3.2. Giữ cohort ổn định trong Canary

Sticky routing có thể giúp một user luôn dùng stable hoặc candidate trong thời gian thử nghiệm. Điều này hữu ích khi trải nghiệm nhiều bước cần nhất quán, chẳng hạn:

- User bắt đầu checkout ở candidate thì các bước tiếp theo cũng ở candidate.
- Một tenant đã được gán vào ring mới tiếp tục dùng cùng release.
- Feature flag được bật cho cohort trong toàn bộ phiên.

Tuy nhiên, để giữ cohort, nên dùng assignment ổn định theo user hoặc tenant và một routing policy đáng tin cậy. Cookie affinity chỉ tới Pod không nhất thiết bảo đảm user luôn ở cùng release khi Pod được thay hoặc khi pool thay đổi.

### 3.3. Giảm chi phí tra cứu state

Với một số ứng dụng cũ, state có thể được giữ trong memory hoặc cache cục bộ. Affinity giảm số lần phải chuyển state giữa instance. Đổi lại, ứng dụng phụ thuộc vào một backend cụ thể và khó scale hoặc failover hơn.

## 4. Các kiểu sticky session

### 4.1. Affinity bằng cookie của load balancer

Load balancer hoặc ingress cấp một cookie xác định backend. Request tiếp theo mang cookie này sẽ được đưa về backend đã chọn.

Ưu điểm:

- Không phụ thuộc source IP.
- Có thể phân phối user sau NAT tới nhiều backend.
- Dễ giữ một user trên cùng Pod trong một khoảng thời gian.
- Có thể hỗ trợ weighted backend hoặc target group tùy nền tảng.

Giới hạn:

- Cookie có thể hết hạn hoặc bị xóa.
- Client không hỗ trợ cookie có thể không giữ affinity.
- Pod bị xóa thì backend được chỉ định không còn tồn tại; load balancer phải có hành vi fallback.
- Cookie affinity không mang session state của ứng dụng.
- Cookie có thể pin user vào phiên bản cũ lâu hơn dự kiến.
- Cơ chế và hành vi khi target unhealthy phụ thuộc load balancer/controller.

Cần kiểm tra cookie do gateway cấp có được ký hoặc bảo vệ chống giả mạo không, thời gian sống là bao lâu, và điều gì xảy ra khi backend không còn healthy.

### 4.2. Affinity bằng source IP

Load balancer dùng IP nguồn để chọn backend. Request từ cùng một IP có xu hướng tới cùng Pod.

Ưu điểm:

- Không cần cookie.
- Có thể dùng ở Layer 4 hoặc Service.
- Hữu ích với client không duy trì cookie.

Giới hạn:

- Nhiều người dùng trong cùng NAT/proxy có thể bị dồn vào một Pod.
- Một người dùng đổi mạng hoặc IP có thể sang backend khác.
- IPv6 privacy address, mobile network và proxy có thể làm IP thay đổi.
- Không đại diện chính xác cho user hoặc session.
- Dễ gây mất cân bằng tải.

Source IP affinity phù hợp với một số môi trường mạng ổn định, nhưng không nên coi IP là danh tính người dùng hoặc cơ chế authorization.

### 4.3. Affinity bằng consistent hashing

Router băm một key như user ID, tenant ID hoặc session ID để chọn backend. Consistent hashing giúp giảm số lượng key phải remap khi số backend thay đổi so với modulo hashing đơn giản.

Ưu điểm:

- Không cần cookie backend riêng nếu key đã có trong request.
- Có thể giữ cohort hoặc tenant trên cùng shard/backend.
- Có thể giảm remapping khi thêm hoặc bỏ backend.
- Hữu ích cho cache locality và một số workload stateful.

Giới hạn:

- Key phải ổn định và đáng tin cậy.
- Backend thêm/bớt vẫn có thể làm một phần key chuyển nơi.
- Hash không bảo đảm backend còn state nếu Pod restart.
- Một tenant có tải lớn có thể gây hot shard.
- Nếu key do client tự gửi và không được xác thực, người dùng có thể cố tình điều khiển routing.

Với dữ liệu session quan trọng, consistent hashing nên đi cùng state store có khả năng phục hồi hoặc replication, không thay thế backup/replication.

### 4.4. Affinity bằng header hoặc token

Gateway có thể đọc user ID, tenant ID hoặc cohort claim đã xác thực trong token để chọn backend. Cách này hữu ích khi cần route theo tenant ring hoặc Canary cohort.

Chỉ dùng claim từ token đã xác minh hoặc context do gateway tạo. Không tin header như `X-User-ID`, `X-Tenant-ID` hoặc `X-Release-Track` do client gửi trực tiếp nếu chưa xác thực và ràng buộc với danh tính.

### 4.5. Connection stickiness

Một kết nối TCP hoặc HTTP/2 có thể được gắn với một upstream. Các request hoặc stream trên connection tiếp tục đi tới cùng backend.

Điều này khác cookie affinity:

- Cookie affinity có thể giữ một user ở backend qua nhiều kết nối.
- Connection stickiness giữ một connection ở backend, nhưng user có thể mở connection mới và được chọn backend khác.
- WebSocket thường gắn với backend từ handshake cho tới khi connection đóng.
- gRPC channel có thể giữ HTTP/2 connection lâu và gửi nhiều RPC trên connection đó.

Không được giả định connection stickiness tự giữ toàn bộ session của user trên cùng release nếu client mở nhiều connection hoặc gateway chọn backend khác nhau.

## 5. Sticky session và session store dùng chung

### 5.1. Khi nào nên bỏ phụ thuộc vào affinity?

Nếu mọi Pod có thể đọc/ghi cùng một session store, request có thể đi tới Pod khác mà vẫn tìm được state. Khi đó affinity không còn là yêu cầu để bảo toàn dữ liệu session, dù vẫn có thể dùng để giữ cohort hoặc locality.

Centralized session store thường phù hợp khi:

- Cần scale horizontal.
- Pod thường xuyên được thay thế.
- Dùng Rolling Update hoặc autoscaling.
- Muốn failover khi một instance hỏng.
- Nhiều service hoặc phiên bản cần đọc cùng session.
- Muốn triển khai Canary mà user có thể chuyển backend theo request.

### 5.2. Lựa chọn store

| Store | Ưu điểm | Điểm cần quản lý |
|---|---|---|
| Redis | Độ trễ thấp, TTL, atomic operation, phù hợp session thường xuyên thay đổi | Persistence, replication, eviction, failover, memory và network |
| Database | Durability và query linh hoạt | Tải đọc/ghi, lock, connection pool và cleanup session hết hạn |
| Distributed cache | Có thể chia sẻ state giữa nhiều node | Consistency, eviction và khả năng phục hồi tùy sản phẩm |
| Encrypted client token | Không cần lookup cho state nằm trong token | Revocation, key rotation, token size và dữ liệu stale |

Session store cần có chính sách TTL, giới hạn kích thước, mã hóa khi truyền/lưu theo yêu cầu, phân quyền truy cập và quy trình xóa session. Không nên lưu credential hoặc dữ liệu nhạy cảm không cần thiết.

### 5.3. Race condition khi nhiều Pod cập nhật cùng session

Khi request của cùng user đồng thời tới Pod A và Pod B, cả hai có thể đọc cùng phiên bản session rồi ghi đè lẫn nhau.

Ví dụ:

1. Pod A đọc cart version 4.
2. Pod B cũng đọc cart version 4.
3. Pod A thêm item X và ghi version 5.
4. Pod B thêm item Y dựa trên version 4 rồi ghi đè version 5.
5. Item X có thể bị mất.

Cách xử lý tùy nghiệp vụ:

- Dùng atomic operation hoặc transaction.
- Dùng optimistic locking với version number.
- Dùng compare-and-set.
- Serialize update theo session key.
- Tách state thành các thao tác idempotent thay vì ghi đè cả object.
- Xác định dữ liệu nào cần consistency mạnh và dữ liệu nào có thể eventual consistency.

Sticky session có thể giảm xác suất ghi đồng thời trên nhiều Pod, nhưng không giải quyết concurrency từ nhiều tab, thiết bị hoặc request song song.

## 6. Stateless session bằng token

### 6.1. Cách hoạt động

Trong mô hình stateless, server phát token có chữ ký hoặc cơ chế bảo vệ tính toàn vẹn. Client gửi token trong mỗi request. Mọi Pod có thể xác minh token bằng key chung hoặc public key mà không cần tra session state trong memory.

JWT là một định dạng phổ biến, nhưng không phải mọi token đều là JWT và JWT không tự động được mã hóa. Payload JWT dạng JWS thường chỉ được ký, không được giữ bí mật; không đưa dữ liệu nhạy cảm vào claim nếu token có thể được đọc bởi client.

### 6.2. Ưu điểm và giới hạn

Ưu điểm:

- Không cần sticky session để tìm state trong memory.
- Dễ scale nhiều Pod/region nếu key và clock được quản lý đúng.
- Giảm lookup session store.
- Có thể mang claims phục vụ authorization và routing.

Giới hạn:

- Thu hồi token trước hạn khó nếu không có denylist hoặc version check.
- Claims có thể stale khi role/quyền thay đổi.
- Token lớn làm tăng request header và có thể vượt giới hạn proxy.
- Key rotation cần giai đoạn hỗ trợ key cũ và mới.
- Clock skew có thể ảnh hưởng exp/nbf.
- Không phù hợp để chứa state thay đổi thường xuyên như cart hoặc workflow progress.
- Token bị đánh cắp có thể được sử dụng cho tới khi hết hạn hoặc bị thu hồi.

### 6.3. Kết hợp token và session store

Một thiết kế hybrid thường dùng:

- Token ngắn hạn mang subject, tenant, audience và thời hạn.
- Session store giữ trạng thái có thể thay đổi, revocation và refresh token family.
- Token có session/version ID để server kiểm tra khi cần.
- Quyền nhạy cảm được kiểm tra server-side theo policy hiện tại.

Cách này giảm phụ thuộc vào affinity nhưng vẫn giữ khả năng logout, revoke và cập nhật quyền.

## 7. Đánh giá sticky session trong các chiến lược triển khai

### 7.1. Rolling Update

Trong Rolling Update, Pod mới được tạo trong khi Pod cũ vẫn phục vụ. Nếu user bị pin vào Pod cũ:

- User có thể tiếp tục dùng phiên bản cũ cho tới khi Pod bị drain.
- Khi Pod bị xóa, cookie affinity có thể được remap sang Pod mới.
- Nếu state chỉ nằm trong memory, session có thể mất khi Pod cũ kết thúc.
- Nếu session store dùng chung, user có thể chuyển sang Pod mới mà không cần giữ affinity.
- Nếu session schema mới không tương thích, request có thể lỗi sau khi được remap.

Cần xác định thời điểm Pod được loại khỏi routing, thời gian drain, thời hạn cookie affinity và hành vi khi backend unhealthy.

### 7.2. Blue-Green

Blue-Green duy trì hai pool phiên bản và chuyển traffic từ pool cũ sang pool mới.

Sticky session có thể làm cutover không hoàn toàn tức thời:

- Cookie affinity có thể giữ user ở pool Blue sau khi router đổi weight sang Green.
- User có thể mở kết nối mới nhưng vẫn bị gateway pin vào target cũ.
- Session trong memory của Blue không có ở Green.
- WebSocket hoặc gRPC stream đang mở có thể tiếp tục tới Blue cho tới khi drain hoặc timeout.

Nếu cần cutover nhanh, phải có kế hoạch hết hạn/rotate affinity cookie, drain kết nối và chuyển state. Không nên xóa Blue ngay khi phần trăm traffic mới đạt 100% nếu vẫn còn session hoặc connection đang hoạt động.

### 7.3. Canary

Canary cần một nhóm user hoặc tenant ổn định để so sánh candidate với stable.

Có thể dùng:

- Feature flag assignment theo user/tenant.
- Signed cohort claim.
- Gateway route theo cookie cohort.
- Consistent hashing trên identity đã xác thực.

Cần giữ assignment ổn định trong cửa sổ thử nghiệm. Nếu cùng user lúc ở stable lúc ở canary, kết quả metric có thể bị nhiễm chéo và workflow nhiều bước có thể không nhất quán.

Sticky session theo Pod không đủ để giữ cohort nếu Pod bị thay thế. Nên tách cohort assignment khỏi backend affinity: user thuộc treatment, nhưng request có thể được xử lý bởi bất kỳ Pod candidate healthy nào.

### 7.4. Recreate

Recreate dừng phiên bản cũ trước khi khởi chạy phiên bản mới, có thể gây downtime. Sticky session không giúp giữ state nếu toàn bộ instance cũ bị dừng và session chỉ ở memory.

Trước khi Recreate, cần:

- Lưu session ra store dùng chung hoặc hỗ trợ reconnect.
- Cho user hoàn tất/đóng workflow.
- Thông báo downtime nếu cần.
- Xác minh phiên bản mới đọc được session hiện tại.
- Có phương án khôi phục session hoặc yêu cầu xác thực lại có kiểm soát.

## 8. Tương thích session giữa phiên bản cũ và mới

### 8.1. Session cũng là một data contract

Session có thể được serialize thành JSON, binary hoặc object trong cache. Khi phiên bản mới thay đổi cấu trúc, phiên bản cũ có thể không đọc được dữ liệu mới.

Ví dụ V1 lưu:

~~~json
{
  "userId": "u-100",
  "cartItems": ["p-1", "p-2"],
  "expiresAt": "2026-11-30T12:00:00Z"
}
~~~

V2 thay cartItems bằng cấu trúc có số lượng:

~~~json
{
  "userId": "u-100",
  "cart": [
    {"productId": "p-1", "quantity": 1},
    {"productId": "p-2", "quantity": 2}
  ],
  "expiresAt": "2026-11-30T12:00:00Z",
  "schemaVersion": 2
}
~~~

Nếu V2 ghi session V2 vào Redis, rồi rollback về V1, code V1 có thể không tìm thấy cartItems và làm mất giỏ hàng trong logic ứng dụng. Binary rollback không phục hồi session object đã bị ghi theo schema mới.

### 8.2. Version hóa session payload

Có thể thêm trường schemaVersion hoặc namespace key theo phiên bản:

~~~json
{
  "schemaVersion": 2,
  "subject": "u-100",
  "tenantId": "t-42",
  "issuedAt": "2026-11-30T10:00:00Z",
  "expiresAt": "2026-11-30T12:00:00Z",
  "state": {
    "cart": [
      {"productId": "p-1", "quantity": 1}
    ]
  }
}
~~~

Khi đọc session:

1. Xác định schemaVersion.
2. Kiểm tra version được hỗ trợ.
3. Deserialize theo schema tương ứng.
4. Upcast về model nội bộ hiện tại nếu có converter.
5. Kiểm tra dữ liệu và quyền.
6. Chỉ ghi lại theo schema mới sau khi chuyển đổi thành công.

Không được mặc định mọi session thiếu schemaVersion là version hiện tại. Có thể quy ước session cũ không có field là V1, nhưng phải ghi rõ và kiểm thử.

### 8.3. Expand–migrate–contract cho session

Một lộ trình an toàn:

1. **Expand:** V2 thêm reader hỗ trợ session V1 và V2; chưa ghi format mới.
2. **Bridge:** V2 có thể đọc V1, chuyển sang model nội bộ mới và ghi format tương thích.
3. **Migrate:** chuyển session đang hoạt động theo lazy migration khi user truy cập hoặc batch migration có kiểm soát.
4. **Observe:** đo số session còn ở V1, số conversion lỗi và số session không thể chuyển.
5. **Contract:** chỉ ngừng đọc V1 khi hết session lifetime tối đa và không còn consumer/instance V1.

Nếu cần rollback trong giai đoạn bridge, V2 nên giữ khả năng ghi format mà V1 đọc được hoặc phải có converter ngược đã được kiểm thử. Nếu không thể, hãy giữ V1 reader/writer path cho tới khi rollback window đóng.

### 8.4. Dual-read và dual-write

Dual-read có thể giúp code mới đọc cả format cũ và mới. Đây thường là cách ít rủi ro hơn dual-write.

Dual-write ghi cùng state vào hai format có thể tạo lệch nếu một lần ghi thành công và lần còn lại thất bại. Nếu phải dual-write:

- Dùng transaction hoặc cơ chế atomic phù hợp với store.
- Ghi version/sequence để phát hiện bản nào mới hơn.
- Có reconciliation để sửa lệch.
- Xác định nguồn sự thật duy nhất.
- Tránh để hai phiên bản ghi cùng session theo hai schema mà không có kiểm soát.

Một chiến lược thường dùng là single-write theo schema tương thích rộng, rồi chuyển read path; sau khi hết rollback window mới chuyển sang schema mới độc quyền.

## 9. Cookie, token và bảo mật session

Sticky session và session migration có thể ảnh hưởng trực tiếp tới bảo mật. Cần bảo vệ cả định danh phiên và quyết định routing.

### 9.1. Cookie ứng dụng

Với cookie chứa session ID, thường cần xem xét:

- `Secure`: chỉ gửi qua HTTPS.
- `HttpOnly`: JavaScript phía client không đọc được cookie.
- `SameSite`: giảm một số rủi ro gửi cookie cross-site; chọn Lax/Strict/None theo luồng xác thực.
- `Path` và `Domain`: giới hạn phạm vi gửi cookie.
- Thời hạn: phân biệt idle timeout với absolute lifetime.
- Rotation: đổi session ID sau login hoặc thay đổi quyền quan trọng.

Cookie session nên có entropy đủ cao, không chứa thông tin nhạy cảm trực tiếp và không được dùng làm bằng chứng authorization nếu server không xác minh session.

### 9.2. Session fixation và hijacking

Session fixation xảy ra khi kẻ tấn công khiến nạn nhân dùng một session ID mà kẻ tấn công đã biết. Cần rotate session ID sau authentication hoặc thay đổi đặc quyền.

Session hijacking xảy ra khi session token/cookie bị đánh cắp. Các biện pháp gồm HTTPS, Secure/HttpOnly/SameSite phù hợp, thời hạn hợp lý, phát hiện bất thường và revoke khi cần.

Không gắn quyền truy cập chỉ dựa trên affinity cookie của load balancer. Cookie định tuyến chỉ cho biết backend; nó không chứng minh user có quyền.

### 9.3. Token và key rotation

Nếu token được ký bằng key, phiên bản mới và cũ cần hỗ trợ overlap key trong giai đoạn chuyển đổi:

1. Phát token mới bằng key mới.
2. Các phiên bản xác minh chấp nhận key mới và key cũ trong thời gian overlap.
3. Theo dõi token còn dùng key cũ.
4. Chờ token cũ hết hạn hoặc revoke.
5. Loại key cũ khỏi verifier sau khi hết cửa sổ hỗ trợ.

Nếu rollback về binary chỉ biết key cũ trong khi token mới đã phát bằng key mới, user có thể bị đăng xuất hoặc không xác thực được. Cần kiểm tra key compatibility trước khi bật token mới.

### 9.4. Không đưa dữ liệu nhạy cảm vào routing key

Không dùng email, số điện thoại hoặc token thô làm routing key/metric label. Dùng identifier nội bộ hoặc giá trị đã giả danh phù hợp. Tránh log cookie, authorization header và session payload.

## 10. Session, feature flag và ring assignment

Session affinity thường bị dùng thay cho feature flag assignment. Hai chức năng này cần tách bạch:

- **Feature flag/cohort assignment:** quyết định user hoặc tenant được thấy tính năng/phiên bản nào.
- **Backend affinity:** quyết định request được xử lý bởi instance nào.
- **Session store:** lưu trạng thái tương tác.
- **Authorization:** quyết định user được phép làm gì.

Ví dụ, user U thuộc cohort Canary B. Mọi request của U cần nhận hành vi B, nhưng có thể được xử lý bởi bất kỳ Pod candidate healthy nào. Không cần pin U vào một Pod duy nhất nếu session được lưu dùng chung.

Ngược lại, nếu user thuộc cohort A, gateway phải bảo đảm request tới stable path hoặc feature flag A ngay cả khi Pod cũ được thay bằng Pod mới cùng track.

Một assignment ổn định có thể dùng hash của experiment ID và user ID, lưu trong hệ thống flag hoặc ký trong claim. Không dùng random mỗi request vì user có thể chuyển variant giữa các bước.

## 11. Kết nối dài, WebSocket và gRPC

Session affinity của HTTP request không tự chuyển được kết nối dài.

### 11.1. WebSocket

WebSocket thường được gắn với backend tại handshake. Khi route đổi từ stable sang candidate, connection đã mở vẫn nằm trên backend cũ cho tới khi đóng hoặc bị ngắt.

Để chuyển phiên bản:

- Gửi thông báo reconnect trước khi drain.
- Cho client lưu cursor hoặc sequence number để resume.
- Đóng WebSocket có kiểm soát bằng close frame phù hợp.
- Client reconnect với exponential backoff và jitter.
- Xác thực lại session/token khi reconnect.
- Khôi phục subscription và đồng bộ message bị bỏ lỡ.

Không nên cố chuyển một WebSocket đang mở sang Pod khác bằng cách đổi Service selector.

### 11.2. gRPC và HTTP/2

Một gRPC channel có thể giữ connection HTTP/2 lâu và phát nhiều RPC. Nếu connection được pin vào Pod cũ, các RPC mới trên connection đó có thể tiếp tục tới Pod cũ dù traffic weight đã đổi.

Cần dùng graceful shutdown/GOAWAY, deadline và retry policy phù hợp. Streaming RPC có thể không retry trong suốt sau khi đã trao đổi message; ứng dụng cần checkpoint/resume nếu nghiệp vụ yêu cầu.

### 11.3. Drain theo session

Trước khi dừng Pod:

1. Đánh dấu readiness false để ngừng nhận traffic mới.
2. Cho routing layer có thời gian hội tụ.
3. Ngừng tạo session hoặc state mới trên Pod sắp kết thúc.
4. Flush state cần lưu về session store.
5. Drain request và stream đang hoạt động.
6. Gửi reconnect signal cho WebSocket hoặc client realtime.
7. Thoát trước khi hết termination grace period.

Readiness không tự đóng kết nối hiện tại. Ứng dụng và proxy phải phối hợp drain.

## 12. Ví dụ Kubernetes và gateway

### 12.1. Kubernetes Service với ClientIP affinity

Kubernetes Service hỗ trợ `sessionAffinity: ClientIP` cho một số trường hợp định tuyến theo source IP:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: legacy-web
spec:
  type: ClusterIP
  sessionAffinity: ClientIP
  sessionAffinityConfig:
    clientIP:
      timeoutSeconds: 10800
  selector:
    app: legacy-web
  ports:
    - name: http
      port: 80
      targetPort: 8080
~~~

Ví dụ đặt timeout 10.800 giây (3 giờ). Đây là affinity theo IP nguồn ở tầng Service; nó không đọc cookie session, không hiểu user identity và không lưu state. Nhiều người dùng sau cùng NAT có thể bị pin vào cùng endpoint. Hành vi thực tế còn phụ thuộc data plane và cấu hình cluster.

### 12.2. Service không route theo session cookie

Kubernetes Service selector chọn Pod theo label. Nó không phân tích cookie, JWT claim hoặc tenant ID trong HTTP request. Muốn sticky theo cookie hoặc route theo cohort, cần ingress/gateway/service mesh có hỗ trợ hoặc logic ứng dụng.

Cấu hình cookie affinity thường phụ thuộc controller. Annotation của một ingress controller không thể dùng thay thế cho controller khác. Khi triển khai, cần xác minh:

- Tên cookie và domain/path.
- TTL hoặc expiration.
- Hành vi khi Pod unhealthy hoặc bị xóa.
- Hỗ trợ weighted backend.
- Hành vi khi đổi target pool Blue/Green.
- Hỗ trợ WebSocket/gRPC và connection drain.
- Cách log backend được chọn.

### 12.3. Tách Service stable và candidate

Có thể tạo Service riêng để router chọn backend theo cohort:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: web-stable
spec:
  selector:
    app: web
    track: stable
  ports:
    - name: http
      port: 80
      targetPort: 8080
---
apiVersion: v1
kind: Service
metadata:
  name: web-candidate
spec:
  selector:
    app: web
    track: candidate
  ports:
    - name: http
      port: 80
      targetPort: 8080
~~~

Gateway đọc assignment đã xác thực rồi chọn Service. Pod stable và candidate có thể cùng truy cập một session store tương thích. Nếu state nằm trong memory, việc chuyển cohort hoặc Pod có thể làm mất session; cần một kế hoạch migration riêng.

## 13. Ma trận quyết định: có nên bật sticky session?

| Điều kiện | Gợi ý |
|---|---|
| Session state chỉ nằm trong memory | Affinity có thể cần tạm thời; nên lập kế hoạch đưa state ra store dùng chung |
| Session store dùng chung và có concurrency control | Thường không cần affinity để bảo toàn session |
| Cần cohort ổn định cho A/B hoặc Canary | Dùng assignment ổn định theo user/tenant; không nhất thiết pin Pod |
| Client sau NAT rất nhiều | Tránh source IP affinity nếu gây hot backend |
| Backend thường xuyên scale/rollout | Ưu tiên session store dùng chung hoặc stateless |
| WebSocket/gRPC stream dài | Cần drain/reconnect; affinity chỉ giữ connection hiện tại |
| Có nhiều region và failover | Session store/token cần hỗ trợ cross-region hoặc có chiến lược locality rõ |
| Yêu cầu logout/revoke ngay | Token thuần stateless có thể chưa đủ; cần revocation/version check |
| Có session schema thay đổi | Dùng version hóa và reader tương thích trước khi chuyển writer |

Sticky session là một trade-off. Nó có thể giảm độ phức tạp trong ứng dụng cũ nhưng làm tăng phụ thuộc vào instance, giảm khả năng phân phối đều và làm phức tạp quá trình thay phiên bản.

## 14. Kế hoạch chuyển phiên giữa các phiên bản

Một kế hoạch migration session nên có các giai đoạn:

### Giai đoạn 1 — Inventory

- Liệt kê session cookie, token và nơi lưu state.
- Xác định schema/format và TTL.
- Liệt kê service, worker và phiên bản đang đọc/ghi session.
- Xác định session nào có thể chứa state quan trọng hoặc dữ liệu nhạy cảm.
- Đo số session active và tuổi session.
- Xác định sticky cookie hoặc source IP affinity đang được bật ở đâu.

### Giai đoạn 2 — Compatibility bridge

- Phiên bản mới đọc được session cũ.
- Giữ các field cũ hoặc cung cấp converter.
- Chỉ thêm field mới ở dạng optional.
- Giữ key/claim và cookie semantics tương thích.
- Chạy test đọc/ghi chéo giữa V1 và V2.
- Không phát session format mới trước khi mọi reader cần thiết hỗ trợ.

### Giai đoạn 3 — Rollout candidate

- Mở candidate cho cohort nhỏ.
- Giữ stable và candidate cùng truy cập session store tương thích.
- Theo dõi deserialize error, session miss, login redirect và session reset.
- Kiểm tra request của cùng user không đổi cohort ngoài ý muốn.
- Drain và reconnect kết nối dài khi cần.

### Giai đoạn 4 — Lazy migration hoặc batch migration

- Khi user truy cập, đọc format cũ rồi chuyển thành model mới.
- Ghi lại schemaVersion mới sau khi conversion thành công.
- Dùng compare-and-set để tránh ghi đè update đồng thời.
- Với batch migration, có checkpoint, throttle và khả năng resume.
- Theo dõi số session cũ còn tồn tại.

### Giai đoạn 5 — Contract và đóng cửa sổ rollback

- Chờ hết absolute session lifetime tối đa hoặc chuyển hết session còn active.
- Xác nhận không còn phiên bản cũ đọc format cũ.
- Kiểm tra rollback window đã đóng và có phương án khôi phục.
- Ngừng writer cũ.
- Xóa reader cũ và field cũ trong release riêng.
- Dọn affinity cookie hoặc policy không còn cần.

Không nên contract chỉ dựa trên thời gian kể từ deploy. Phải quan sát session còn tồn tại, consumer còn đọc và các kết nối còn mở.

## 15. Rollback khi session đã được ghi theo format mới

Rollback ứng dụng về V1 có thể thất bại nếu session store đã chứa payload V2 mà V1 không hiểu.

Trước khi rollback, cần trả lời:

- V1 có đọc được mọi session V2 đang active không?
- V2 có ghi đồng thời field cũ hoặc format bridge không?
- Có converter ngược đã được thử với dữ liệu thực tế không?
- Token mới có được ký bằng key mà V1 biết không?
- Feature flag/cohort assignment có được giữ ổn định khi đổi backend không?
- WebSocket/gRPC connection có cần drain/reconnect không?
- Có thể roll forward reader tương thích thay vì rollback về V1 không?

### 15.1. Các lựa chọn

**Rollback code, giữ session schema mới:** phù hợp nếu V1 đã được thiết kế để đọc schema mới hoặc session store vẫn giữ format tương thích.

**Converter ngược:** chỉ dùng khi có thể ánh xạ session V2 về V1 mà không mất thông tin quan trọng. Cần test round-trip và xác định field không thể biểu diễn.

**Roll forward:** triển khai một phiên bản sửa lỗi nhưng vẫn hiểu session V2. Đây thường là lựa chọn an toàn hơn nếu V2 đã ghi dữ liệu không thể chuyển ngược.

**Yêu cầu đăng nhập lại:** có thể chấp nhận với một số session không quan trọng, nhưng phải cân nhắc tác động tới người dùng, workflow chưa hoàn tất và chính sách bảo mật. Không dùng như cách che một migration state không được kiểm soát.

Không xóa Redis key hoặc flush toàn bộ session store để rollback. Hành động đó có thể đăng xuất hàng loạt và làm mất workflow đang diễn ra.

## 16. Quan sát và chẩn đoán

Cần theo dõi cả routing và tính liên tục của session:

| Nhóm | Metric/log | Dấu hiệu bất thường |
|---|---|---|
| Affinity | Backend chosen, affinity cookie hit/miss | Cookie pin vào Pod đã drain |
| Session | Session lookup miss, deserialize error, expired session | User bị đăng xuất hoặc mất state |
| Version | Request theo release, session schema version | V1 đọc payload V2 thất bại |
| User experience | Login redirect, checkout restart, abandoned flow | Session bị reset sau cutover |
| Store | Redis latency, eviction, memory, failover | Session miss tăng do eviction hoặc store lỗi |
| Concurrency | Conflict, CAS retry, version mismatch | Hai Pod ghi đè state |
| Security | Invalid signature, token expiry, session rotation | Key mismatch hoặc token bị giả mạo |
| Connection | Active WebSocket/gRPC, drain duration, reconnect | Connection dài bị reset khi rollout |

Metric cần phân đoạn theo release, session schema version, route và ring. Không ghi session ID hoặc token thô làm label; dùng identifier đã giả danh trong log có kiểm soát nếu cần điều tra.

### 16.1. Triệu chứng thường gặp

| Triệu chứng | Nguyên nhân có thể | Hướng điều tra |
|---|---|---|
| User bị đăng xuất sau rollout | Session chỉ nằm trong memory hoặc schema không tương thích | Kiểm tra store, version và deserialize log |
| User bị pin vào Pod cũ | Cookie affinity còn hạn hoặc connection pool cũ | Xem backend mapping và drain |
| Một Pod quá tải | Source IP affinity/NAT hoặc hot tenant | Phân tích request theo source/tenant và backend |
| Giỏ hàng mất item | Concurrent session writes hoặc dual-write lệch | Kiểm tra version, CAS và transaction |
| Canary cohort thay đổi giữa request | Assignment không ổn định hoặc dùng random per request | Kiểm tra flag key và routing policy |
| Token mới không xác minh được sau rollback | V1 không biết signing key hoặc claim mới | Kiểm tra key overlap và token version |
| WebSocket rớt khi cutover | Connection vẫn gắn backend cũ và bị đóng | Kiểm tra close reason, drain và resume |
| Session còn trong Redis nhưng app báo miss | Key prefix/serialization/namespace thay đổi | Kiểm tra key format và reader compatibility |

## 17. Bài thực hành: chuyển session từ V1 sang V2

### Mục tiêu

Dựng một ứng dụng web có session đăng nhập và giỏ hàng. V1 lưu session theo schema cũ; V2 thay đổi cấu trúc cart. Người học cần chạy stable/candidate đồng thời, đánh giá sticky session, migrate session và diễn tập rollback.

### Chuẩn bị

- Hai phiên bản ứng dụng V1 và V2 có release ID riêng.
- Một Redis hoặc session store dùng chung.
- Gateway có thể route stable/candidate và tùy chọn cookie affinity.
- Hai hoặc nhiều Pod cho mỗi phiên bản.
- Client test có cookie jar và script tạo request đồng thời.
- Dashboard/log ghi session schema version, backend, session miss và latency.
- Một WebSocket endpoint tùy chọn để thử drain/reconnect.

### Các bước

1. Deploy V1 với session state; tạo user đăng nhập và thêm hai sản phẩm vào cart.
2. Bật sticky session và gửi nhiều request; xác minh user được route tới backend ổn định.
3. Tắt một Pod V1 có kiểm soát; quan sát affinity remap và session còn tồn tại hay mất.
4. Chuyển session state sang Redis dùng chung; kiểm tra hai Pod V1 có thể đọc cùng session.
5. Deploy V2 có reader hỗ trợ schema V1 và V2, nhưng chưa ghi format mới.
6. Chạy request từ cùng cookie qua cả Pod V1 và V2; xác minh session state giống nhau.
7. Bật Canary cho một cohort user ổn định; xác nhận user không đổi variant giữa các request.
8. Cho V2 ghi schema V2 trong phạm vi cohort; theo dõi conversion và session miss.
9. Rollback route về V1 trong khi Redis còn session V2; quan sát kết quả.
10. Nếu V1 không đọc được V2, thử converter hoặc roll forward reader tương thích.
11. Mở một WebSocket và bắt đầu drain Pod; kiểm tra thông báo reconnect và khôi phục session.
12. Tổng hợp tỷ lệ session migration thành công, lỗi deserialize, thời gian drain và tác động người dùng.

### Bảng ghi kết quả

| Kịch bản | Affinity | Session store | Session version | Kết quả | Bằng chứng |
|---|---|---|---|---|---|
| V1 ổn định |  |  | V1 |  |  |
| Pod V1 bị drain |  |  | V1 |  |  |
| V1 và V2 cùng đọc |  |  | V1/V2 |  |  |
| Canary ghi session V2 |  |  | V2 |  |  |
| Route rollback về V1 |  |  | V2 |  |  |
| WebSocket reconnect |  |  | V1/V2 |  |  |

### Câu hỏi phân tích

- Sticky cookie và session cookie khác nhau ở mục đích nào?
- Vì sao ClientIP affinity có thể làm nhiều user bị dồn vào một Pod?
- Nếu Redis dùng chung, khi nào vẫn cần sticky session?
- V2 có thể ghi session V2 trước khi mọi Pod V1 được loại bỏ không?
- Khi hai Pod cập nhật cùng session, làm sao tránh lost update?
- Nếu token được ký bằng key mới, rollback V1 cần điều kiện gì?
- Vì sao WebSocket không thể tự chuyển backend khi routing policy thay đổi?
- Khi nào nên chọn roll forward thay vì rollback về phiên bản cũ?

### Tiêu chí hoàn thành

- Phân biệt được session ID, session state và routing affinity.
- So sánh được cookie, source IP, consistent hashing và connection stickiness.
- Chứng minh session hoạt động khi request đi qua nhiều Pod.
- Có kế hoạch tương thích session schema V1/V2.
- Có telemetry cho session miss, deserialize error và backend/version.
- Canary assignment ổn định theo user/tenant.
- Diễn tập rollback khi session mới còn tồn tại.
- Drain/reconnect kết nối dài mà không làm mất workflow quan trọng.

## 18. Checklist trước khi rollout

- [ ] Xác định nơi lưu session state và vòng đời của session.
- [ ] Phân biệt cookie ứng dụng với cookie affinity của load balancer.
- [ ] Biết affinity đang dựa trên cookie, source IP, hash hay connection.
- [ ] Đánh giá tải và nguy cơ hot backend do sticky routing.
- [ ] Tenant/user identity được xác thực trước khi dùng làm routing key.
- [ ] Session store có TTL, replication, access control và capacity phù hợp.
- [ ] Có concurrency control cho session được nhiều request cập nhật.
- [ ] Session payload có schemaVersion hoặc quy ước version rõ ràng.
- [ ] Phiên bản mới đọc được session cũ.
- [ ] Phiên bản cũ có thể đọc session mới trong rollback window hoặc có phương án roll forward.
- [ ] Key/token rotation có thời gian overlap phù hợp.
- [ ] Feature flag/cohort assignment ổn định độc lập với Pod affinity.
- [ ] Cookie có Secure, HttpOnly, SameSite và thời hạn phù hợp.
- [ ] Có metric session miss, deserialize error, login reset và backend version.
- [ ] Có kế hoạch drain, reconnect và resume cho WebSocket/gRPC.
- [ ] Đã kiểm thử rollback khi session mới còn trong store.
- [ ] Không flush session store để xử lý một lỗi release thông thường.
- [ ] Có tiêu chí kết thúc hỗ trợ schema session cũ.

## 19. Tự đánh giá

Người học hoàn thành bài khi có thể đánh giá sticky session theo đúng vấn đề nó giải quyết, chỉ ra chi phí vận hành và xác định khi nào nên chuyển sang shared session store hoặc stateless token. Người học phải giải thích được vì sao affinity không bảo đảm dữ liệu phiên tồn tại khi Pod hỏng, vì sao session schema cần tương thích giữa các phiên bản và vì sao rollback code có thể không đọc được session mới.

**Sai lầm cần tránh:** coi sticky session là session storage; dùng source IP làm danh tính user; bật affinity để che lỗi stateful design; thay đổi session format mà không hỗ trợ mixed-version; dùng dual-write không có consistency control; pin Canary vào Pod thay vì assignment ổn định theo user; và xóa backend cũ khi WebSocket/gRPC/session còn hoạt động.

Kết quả cuối cùng là một quyết định rõ ràng về việc có cần sticky session hay không, cơ chế affinity phù hợp, nơi lưu session state, hợp đồng schema giữa phiên bản, cách drain/reconnect và điều kiện rollback. Nhờ đó, người dùng có thể tiếp tục phiên làm việc khi hệ thống chuyển traffic giữa các phiên bản.

