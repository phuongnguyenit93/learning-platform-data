# Phân biệt trạng thái trong tiến trình với trạng thái lưu ở dịch vụ bên ngoài

> **Chương: Phiên và kết nối.** Trong module `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY`, người học so sánh Recreate, Rolling Update, Blue-Green và Canary theo yêu cầu downtime, tài nguyên và mức rủi ro; thực hành chuyển lưu lượng, kiểm tra sức khỏe, quan sát bản phát hành, bảo đảm tương thích dữ liệu và rollback trên Kubernetes hoặc cloud. Bài này giải thích sự khác nhau giữa **trạng thái chỉ tồn tại trong bộ nhớ của một tiến trình** và **trạng thái được lưu tại một dịch vụ bên ngoài**, đồng thời chỉ ra ảnh hưởng của lựa chọn đó tới session, connection, mở rộng nhiều replica và triển khai không gián đoạn.

## 1. Trạng thái ứng dụng nằm ở đâu?

Một ứng dụng thường cần nhớ thông tin giữa nhiều thao tác: người dùng đã đăng nhập chưa, giỏ hàng có gì, request đang xử lý tới bước nào, worker đã xử lý message nào, hoặc một kết nối đang theo dõi dữ liệu nào. Những thông tin đó là **state (trạng thái)**.

Vị trí lưu state ảnh hưởng trực tiếp tới cách ứng dụng hoạt động khi process restart, Pod bị thay thế, traffic chuyển sang replica khác hoặc phiên bản cũ và mới cùng chạy.

Hai nhóm chính:

- **In-process state (trạng thái trong tiến trình):** dữ liệu nằm trong RAM hoặc tài nguyên cục bộ của một process, chẳng hạn biến global, object trong heap, local cache, session map hoặc bộ đếm trong bộ nhớ.
- **Externalized state (trạng thái lưu bên ngoài):** dữ liệu được ghi vào một hệ thống nằm ngoài process, chẳng hạn database, Redis, session store, object storage, message broker hoặc dịch vụ coordination.

Ví dụ:

```text
In-process state
  Client -> Pod A -> RAM của process A
                       |
                       +-- session, cache, counter
                       |
                       +-- mất khi process A dừng

Externalized state
  Client -> Pod A ----+
                      +----> Session Store / Database
  Client -> Pod B ----+              |
                                     +-- Pod A và Pod B cùng đọc/ghi
```

Trạng thái trong RAM thường nhanh và đơn giản, nhưng gắn với vòng đời của process. Trạng thái lưu bên ngoài có thể được nhiều replica dùng chung và tồn tại lâu hơn process, nhưng thêm network hop, dependency, chính sách nhất quán, bảo mật và chi phí vận hành.

Không có quy tắc rằng mọi state phải đưa ra ngoài. Điều quan trọng là phân loại state nào là nguồn dữ liệu chuẩn, state nào chỉ là cache/tạm thời, và điều gì phải xảy ra khi process hoặc kết nối biến mất.

## 2. Trạng thái trong tiến trình (in-process state)

In-process state là dữ liệu mà một instance giữ trong bộ nhớ riêng của nó. Ví dụ:

```typescript
const sessions = new Map();

function addToCart(sessionId, itemId) {
  const session = sessions.get(sessionId);
  if (!session) throw new Error("Session not found");
  session.cartItems.push(itemId);
}
```

Đoạn code minh họa một session map trong RAM. Nó hoạt động khi mọi request của session luôn tới cùng process và process chưa bị restart. Nhưng nếu load balancer gửi request tiếp theo tới Pod khác, Pod đó không có map này. Nếu Pod A bị thay thế, session trong RAM mất.

### 2.1. Đặc điểm

- Truy cập trực tiếp trong process, thường có latency thấp.
- Không cần network round-trip tới state store.
- Có thể dùng cho dữ liệu tạm, cache, memoization và trạng thái của một request.
- Không tự chia sẻ giữa các process hoặc Pod.
- Thường mất khi process restart, container bị thay thế hoặc node gặp sự cố.
- Có thể tăng memory pressure, garbage collection và nguy cơ OOM.
- Cần xử lý race condition nếu nhiều thread/coroutine cùng truy cập.

### 2.2. Khi nào in-process state phù hợp?

- Dữ liệu chỉ cần trong vòng đời một request.
- Cache có thể tái tạo và mất cache không làm sai nghiệp vụ.
- Kết quả tính toán trung gian không cần chia sẻ.
- Bộ đếm/metric cục bộ được tổng hợp sau đó.
- Connection object hoặc buffer chỉ có ý nghĩa trong process đang sở hữu socket.
- Worker đang xử lý một message và cần giữ biến tạm cho lần xử lý đó.

Không nên dùng RAM của một Pod làm nguồn duy nhất cho dữ liệu nghiệp vụ quan trọng nếu hệ thống cần chịu restart, scale ngang hoặc rollout.

### 2.3. Rủi ro trong môi trường nhiều replica

Giả sử có ba Pod:

```text
                 Load Balancer
                /      |      \
              Pod A   Pod B   Pod C
              RAM A   RAM B   RAM C
              S1      (none)  (none)
```

Session S1 được tạo trên Pod A. Request tiếp theo tới Pod B sẽ không tìm thấy S1. Một số biểu hiện thường gặp:

- Người dùng bị đăng xuất ngẫu nhiên.
- Giỏ hàng hoặc wizard bị mất giữa các bước.
- Bộ đếm giới hạn request khác nhau trên từng Pod.
- Một request thấy trạng thái “đã xử lý”, request khác lại thấy “chưa xử lý”.
- Canary/Blue-Green không giữ được trạng thái nếu traffic chuyển sang pool khác.

Đây là lỗi thiết kế state ownership, không phải lỗi ngẫu nhiên của load balancer.

## 3. Trạng thái lưu ở dịch vụ bên ngoài (externalized state)

Externalized state được lưu trong hệ thống có vòng đời và địa chỉ truy cập độc lập với process ứng dụng. Các replica có thể đọc/ghi cùng một state theo quyền và hợp đồng đã định nghĩa.

Ví dụ dùng Redis làm session store:

```typescript
async function addToCart(sessionId, itemId) {
  const key = "session:" + sessionId + ":cart";
  await redis.rPush(key, itemId);
  await redis.expire(key, 1800);
}

async function getCart(sessionId) {
  const key = "session:" + sessionId + ":cart";
  return redis.lRange(key, 0, -1);
}
```

Ví dụ này minh họa việc nhiều Pod có thể truy cập cùng một session store. Trong ứng dụng thật, cần thiết kế key, TTL, atomic operation, kiểm soát quyền, xử lý lỗi và cách gia hạn TTL nhất quán.

### 3.1. Các loại dịch vụ thường dùng

| Nơi lưu | State phù hợp | Đặc điểm cần đánh giá |
| --- | --- | --- |
| Relational database | Đơn hàng, hồ sơ, trạng thái nghiệp vụ cần transaction | Durability, transaction, lock, schema migration, connection pool |
| Redis/key-value store | Session, cache, rate limit, ephemeral coordination | TTL, eviction, persistence, replication, failover, memory limit |
| Distributed cache | Cache chia sẻ giữa nhiều replica | Consistency, invalidation, stale data, cache stampede |
| Object storage | File, artifact, payload lớn, snapshot | Durability, access control, versioning, lifecycle, latency |
| Message broker | Công việc chờ xử lý, event, retry state | Ack/offset, retention, ordering, redelivery, DLQ |
| Coordination service | Lease, leader election, distributed lock | Lease expiry, fencing, quorum, consistency |

Không phải mọi external store đều có cùng độ bền. Redis có thể được cấu hình chỉ giữ dữ liệu trong RAM và không bật persistence; cache có thể bị eviction. Một message broker có thể giữ message theo retention thay vì lưu vô hạn. Phải chọn durability/consistency theo mục đích state.

### 3.2. Lợi ích

- Nhiều replica có thể chia sẻ state.
- Restart/replace Pod không nhất thiết làm mất session hoặc dữ liệu.
- Scale ngang dễ hơn vì request có thể tới bất kỳ instance nào.
- Có thể backup, replicate, audit và quản lý vòng đời độc lập với application.
- Blue-Green/Canary có thể cùng đọc state chung nếu schema tương thích.

### 3.3. Chi phí và rủi ro

- Thêm network latency và dependency bên ngoài.
- State store có thể trở thành bottleneck hoặc single point of failure nếu thiết kế kém.
- Phải xử lý timeout, retry, connection pool và circuit breaker.
- Nhiều replica cùng ghi tạo concurrency/race condition.
- Cache có thể stale; replication có thể trễ.
- Cần quản lý credential, encryption, access policy và dữ liệu nhạy cảm.
- Migration schema/store có thể ảnh hưởng nhiều phiên bản cùng lúc.

Externalizing state chuyển trách nhiệm từ bộ nhớ process sang một hệ thống phân tán; nó không tự động giải quyết concurrency, consistency hoặc durability.

## 4. Phân loại state trước khi quyết định nơi lưu

Trước khi chọn giải pháp, hãy phân loại theo giá trị và vòng đời:

| Loại state | Ví dụ | Nơi lưu phù hợp thường gặp | Có thể mất khi restart? |
| --- | --- | --- | --- |
| Request-local | Biến trung gian, kết quả parse | RAM của request/process | Có |
| Cache tái tạo được | Product lookup cache | Local cache hoặc shared cache | Thường có thể |
| User session | Login state, cart draft, wizard progress | Session store hoặc token theo thiết kế | Không nên mất bất ngờ nếu UX yêu cầu giữ |
| Business state | Order, payment, invoice | Database/transactional store | Không |
| Connection state | TCP socket, WebSocket, gRPC stream | Socket thuộc process; state phục hồi có thể lưu ngoài | Kết nối thường mất; state resume có thể giữ |
| Work coordination | Lease, leader, lock, job ownership | Coordination store/broker có semantics phù hợp | Phải có cơ chế hết hạn và khôi phục |
| Job progress | Checkpoint, offset, retry count | Broker, database hoặc checkpoint store | Tùy semantics; không được mất âm thầm |

Một số dữ liệu có thể có nhiều bản sao. Ví dụ, database là source of truth, Redis là cache; nếu Redis mất, ứng dụng có thể dựng lại từ database. Khi đó cần nói rõ bản nào là nguồn chuẩn và cách invalidation.

## 5. Session là gì và nên lưu ở đâu?

Session là trạng thái liên quan tới một chuỗi tương tác của user hoặc client. Ví dụ:

- User đã xác thực và session còn hiệu lực.
- Giỏ hàng chưa checkout.
- Bước hiện tại của quy trình nhiều bước.
- Ngôn ngữ hoặc preference tạm thời.
- CSRF state hoặc metadata của phiên.

Có hai mô hình phổ biến:

### 5.1. Server-side session

Client giữ một session identifier (thường trong cookie được bảo vệ). Server dùng ID để tra session data trong store.

```text
Browser
  |
  | Cookie: session_id (opaque identifier)
  v
Load Balancer
  |
  +----> Pod A ----+
  |                |
  +----> Pod B ----+----> Shared Session Store
  |                |
  +----> Pod C ----+
```

Ưu điểm:

- Thu hồi session tập trung bằng cách xóa/đánh dấu session.
- Có thể lưu state lớn hơn cookie.
- Các replica dùng chung session.
- Không phải gửi toàn bộ state qua mỗi request.

Hạn chế:

- Mỗi request cần truy cập session store hoặc cache.
- Store lỗi có thể ảnh hưởng đăng nhập và workflow.
- Cần TTL, cleanup, rotation ID và chống session fixation.
- Phải kiểm soát race condition khi nhiều request đồng thời cập nhật cùng session.

### 5.2. Client-side token

Một số hệ thống dùng token có chữ ký, chẳng hạn JWT, chứa claim cần thiết để server xác thực mà không phải tra session store cho mỗi request.

Ưu điểm:

- Có thể xác minh cục bộ bằng key.
- Giảm phụ thuộc đọc session store trên mỗi request.
- Dễ phục vụ qua nhiều replica nếu key và policy đồng bộ.

Hạn chế:

- Khó thu hồi ngay trước khi token hết hạn nếu không có denylist/introspection.
- Token có thể bị đánh cắp; cần bảo vệ storage, transport, expiry và rotation.
- Claim có thể cũ sau khi role/permission thay đổi.
- Token lớn làm tăng header/request size.
- Không nên đưa dữ liệu nhạy cảm vào payload chỉ vì token được ký; chữ ký bảo vệ tính toàn vẹn, không tự mã hóa nội dung.

### 5.3. Chọn mô hình session

| Nhu cầu | Hướng cân nhắc |
| --- | --- |
| Cần logout/revoke ngay | Server-side session hoặc token kết hợp revocation/introspection |
| Cần nhiều replica chia sẻ login state | Shared session store hoặc token được thiết kế phù hợp |
| Cần cập nhật quyền gần thời gian thực | Store/policy lookup có cache TTL ngắn và invalidation |
| Session chứa workflow state lớn | Server-side store; chỉ để ID ở client |
| Dịch vụ stateless, claim ít thay đổi | Signed short-lived token có rotation và policy rõ |

Không có một lựa chọn đúng cho mọi ứng dụng. Hãy cân nhắc threat model, yêu cầu thu hồi, latency, khả năng chịu lỗi và trải nghiệm người dùng.

## 6. Session store phải có semantics rõ ràng

Chỉ đưa session ra Redis/database là chưa đủ. Cần định nghĩa:

- **Session ID:** đủ ngẫu nhiên, không chứa PII, không đoán được.
- **TTL/idle timeout:** hết hạn sau thời gian không hoạt động.
- **Absolute lifetime:** giới hạn tổng thời gian session tồn tại dù vẫn được gia hạn.
- **Renewal:** gia hạn khi user hoạt động, nhưng không vô hạn.
- **Rotation:** thay session ID sau login, nâng quyền hoặc sự kiện nhạy cảm.
- **Revocation:** logout, thu hồi token/session, disable user.
- **Concurrency:** hai request cùng sửa session phải tránh ghi đè mất dữ liệu.
- **Serialization:** schema session có version để nhiều phiên bản app đọc được.
- **Failure policy:** store timeout thì cho phép, từ chối hay dùng cache còn hiệu lực?

### 6.1. Race condition khi cập nhật session

Giả sử hai request cùng đọc giỏ hàng có 1 item:

```text
Request A đọc cart = [item-1]
Request B đọc cart = [item-1]
Request A thêm item-2 -> ghi [item-1, item-2]
Request B thêm item-3 -> ghi [item-1, item-3]
```

Kết quả cuối cùng mất item-2. Có thể dùng atomic operation, transaction, optimistic locking/version, compare-and-set hoặc cấu trúc dữ liệu phù hợp để tránh lost update.

Không nên serialize toàn bộ session rồi ghi đè mỗi request nếu nhiều request đồng thời có thể cập nhật cùng session.

### 6.2. TTL và gia hạn

Idle timeout và absolute timeout giải quyết hai mục tiêu khác nhau:

- Idle timeout kết thúc session không còn hoạt động.
- Absolute timeout giới hạn tổng thời gian session tồn tại, kể cả khi được gia hạn liên tục.

Gia hạn TTL phải tránh race condition và không được kéo dài session đã bị revoke. Khi session hết hạn, client cần luồng đăng nhập lại hoặc khôi phục thao tác an toàn.

## 7. Connection state khác session state

Session và connection thường bị nhầm là một:

- **Session state** mô tả trạng thái logic của người dùng/phiên làm việc, có thể lưu ở database hoặc session store.
- **Connection state** mô tả một kết nối mạng đang tồn tại, như TCP socket, TLS state, HTTP/2 stream, WebSocket hoặc gRPC stream.

Một TCP socket đang mở thuộc process và node đang sở hữu connection đó. Không thể chuyển nguyên socket từ Pod A sang Pod B chỉ bằng cách ghi một record vào Redis.

Khi Pod bị thay thế:

- Connection hiện tại có thể bị đóng.
- Client cần reconnect.
- Ứng dụng có thể khôi phục session logic từ external store.
- Với stream, ứng dụng có thể cần cursor/sequence number để tiếp tục từ vị trí an toàn.

Ví dụ: người dùng đang xem dữ liệu realtime qua WebSocket. Khi Pod A restart, WebSocket mất. Pod B có thể xác thực lại session và tiếp tục từ event sequence đã lưu, nhưng không thể tiếp quản socket cũ.

### 7.1. Phân loại theo giao thức

| Giao thức | Trạng thái gắn với connection | Cách xử lý khi rollout |
| --- | --- | --- |
| HTTP/1.1 keep-alive | TCP/TLS connection và request đang chạy | Drain, đóng keep-alive, client reconnect |
| HTTP/2 | Connection và nhiều stream | Gửi GOAWAY, hoàn tất stream trong deadline |
| gRPC streaming | HTTP/2 stream, state ứng dụng | Graceful stop, client reconnect/resume theo protocol |
| WebSocket | Socket hai chiều và subscription | Gửi close frame, client reconnect và subscribe lại |
| TCP custom protocol | Socket và protocol state | Thiết kế handshake/reconnect/resume rõ ràng |

### 7.2. Resume thay vì cố giữ socket

Nếu ứng dụng cần tiếp tục công việc sau reconnect, hãy lưu state có thể phục hồi:

- User/session identity.
- Subscription/topic.
- Last acknowledged event sequence hoặc cursor.
- Checkpoint của workflow.
- Idempotency key cho thao tác gửi lại.
- Version của protocol/state.

Khi client reconnect, server xác thực lại, kiểm tra quyền và tiếp tục từ checkpoint hợp lệ. Không tin cursor do client gửi nếu chưa xác minh nó thuộc user/session và không vượt quá dữ liệu được phép đọc.

## 8. Sticky session không thay thế externalized state

Sticky session (session affinity) cố gắng gửi request từ một client tới cùng backend trong một khoảng thời gian. Nó có thể giảm lỗi khi ứng dụng còn giữ state trong RAM, nhưng không giải quyết đầy đủ vấn đề:

- Pod có thể restart, reschedule hoặc bị scale down.
- Node có thể mất kết nối.
- Client IP thay đổi hoặc nhiều user dùng chung NAT.
- Canary/Blue-Green có thể định tuyến sang pool khác.
- Traffic có thể được route qua region khác khi failover.
- Một Pod có thể quá tải vì giữ quá nhiều session.

Sticky session là tối ưu routing/compatibility tạm thời, không phải nơi lưu state bền vững.

Kubernetes Service hỗ trợ `sessionAffinity: ClientIP` trong một số trường hợp, nhưng affinity dựa trên client IP, không phải user identity và không bảo đảm session tồn tại khi endpoint mất.

Ví dụ:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: legacy-web
  namespace: production
spec:
  sessionAffinity: ClientIP
  selector:
    app: legacy-web
  ports:
    - name: http
      port: 80
      targetPort: 8080
```

Manifest này chỉ minh họa affinity theo IP. Khi Pod bị thay thế, client có thể được gửi tới Pod khác và state RAM cũ không còn. Không dựa vào cấu hình này để bảo đảm login/session không mất.

## 9. Tác động tới Recreate, Rolling Update, Blue-Green và Canary

Vị trí lưu state quyết định một deployment strategy có thể chuyển request giữa các instance dễ tới đâu.

| Chiến lược | Nếu session/state chỉ ở RAM | Nếu session/state lưu ngoài |
| --- | --- | --- |
| Recreate | Dừng instance có thể làm mất session và connection; user phải đăng nhập/làm lại | Session/business state có thể tồn tại qua restart; connection vẫn cần reconnect |
| Rolling Update | Request chuyển sang Pod mới có thể không thấy session cũ; nhiều phiên bản có state riêng | Các Pod cùng đọc state store; cần tương thích schema giữa phiên bản |
| Blue-Green | User chuyển Blue sang Green có thể mất state hoặc tạo hai bản state lệch nhau | Cả hai pool có thể dùng chung state nếu contract tương thích |
| Canary | Một user có thể vào Pod Canary không có state đã tạo ở Stable | Cohort có thể chuyển giữa replica/version nếu state store tương thích |

### 9.1. Recreate

Nếu state quan trọng chỉ nằm trong RAM, Recreate thường gây mất state khi process dừng. Với externalized state, ứng dụng mới có thể đọc lại session hoặc dữ liệu nghiệp vụ, nhưng phải xử lý connection đang mở và compatibility của dữ liệu.

### 9.2. Rolling Update

Trong thời gian rollout, Pod cũ và mới cùng chạy. Nếu mỗi Pod giữ session map riêng, cùng một user có thể gặp hành vi khác nhau theo Pod. External session store giúp chia sẻ state, nhưng schema session phải tương thích cả hai phiên bản.

### 9.3. Blue-Green

Blue và Green có thể cùng truy cập một session store. Điều này giúp chuyển traffic không mất session, nhưng cũng tạo giai đoạn hai phiên bản đọc/ghi cùng dữ liệu. Nếu Green đổi format hoặc semantics, Blue có thể không đọc được state Green ghi sau khi rollback.

### 9.4. Canary

Nếu Canary dùng cùng external store, cần kiểm tra cả hai phiên bản có thể đọc/ghi cùng session schema. Nếu dùng store riêng, user chuyển cohort có thể không thấy session đã tạo trước đó. Chỉ dùng store riêng khi có cơ chế migration/copy và quy tắc rõ về source of truth.

## 10. Thiết kế schema state tương thích nhiều phiên bản

Khi nhiều phiên bản cùng chạy, externalized state trở thành hợp đồng chung. Cần quản lý schema như API:

- Thêm field optional trước khi bắt buộc sử dụng.
- Giữ parser cũ trong compatibility window.
- Không đổi semantics âm thầm.
- Version hóa payload khi cần.
- Dùng expand-migrate-contract.
- Chỉ xóa field cũ sau khi mọi consumer/instance đã chuyển.

Ví dụ session schema:

```json
{
  "schema_version": 2,
  "user_id": "user-1001",
  "created_at": "2026-11-30T08:00:00Z",
  "expires_at": "2026-11-30T09:00:00Z",
  "cart": {
    "items": ["item-1", "item-2"]
  },
  "preferences": {
    "locale": "vi-VN"
  }
}
```

Trong giai đoạn chuyển đổi, phiên bản mới có thể đọc schema v1 và v2; nếu ghi v2, phiên bản cũ vẫn phải hiểu được dữ liệu cần thiết trong rollback window. Nếu không thể giữ tương thích, phải có adapter, dual-read có kiểm soát hoặc quyết định không cho phép rollback binary cũ sau thời điểm chuyển dữ liệu.

### 10.1. Expand-migrate-contract cho session

1. **Expand:** thêm field mới optional, giữ field cũ.
2. **Deploy compatible code:** phiên bản cũ không bị ảnh hưởng; phiên bản mới đọc cả hai.
3. **Migrate:** cập nhật session dần khi user hoạt động hoặc chạy batch có kiểm soát.
4. **Observe:** đo session còn dùng schema cũ và lỗi deserialize.
5. **Contract:** chỉ bỏ field/parser cũ sau khi hết compatibility và rollback window.

Session thường có TTL, vì vậy có thể chờ session cũ tự hết hạn thay vì migrate toàn bộ. Nhưng phải kiểm tra session dài hạn, user ít hoạt động và absolute lifetime.

## 11. External state và consistency

Nhiều Pod cùng đọc/ghi một store tạo ra vấn đề phân tán:

- Hai request cập nhật đồng thời.
- Cache của các Pod không đồng bộ.
- Replica database có replication lag.
- Một Pod ghi xong nhưng Pod khác chưa nhìn thấy dữ liệu.
- Retry sau timeout có thể thực hiện cùng thao tác hai lần.

Chọn consistency theo nghiệp vụ:

| Yêu cầu | Hướng thiết kế |
| --- | --- |
| Đơn hàng/thanh toán không được mất cập nhật | Transaction, constraint, optimistic/pessimistic locking |
| Session preference có thể chấp nhận stale rất ngắn | Cache TTL và invalidation |
| Rate limit toàn hệ thống | Atomic counter/script hoặc dedicated rate-limit service |
| Job ownership | Lease/lock có expiry và fencing token |
| Event progress | Broker offset/ack và idempotent processing |
| Cache dữ liệu tái tạo được | Eventual consistency có giới hạn stale rõ |

Không dùng distributed lock đơn giản mà thiếu fencing token cho công việc dài. Một worker có thể nghĩ lease vẫn thuộc về mình sau khi lease hết hạn và worker khác đã nhận quyền. Fencing token tăng dần giúp hệ thống đích từ chối thao tác từ owner cũ.

## 12. Cache local và cache chia sẻ

Cache có thể ở trong RAM từng Pod hoặc ở một dịch vụ dùng chung:

| Loại | Ưu điểm | Rủi ro |
| --- | --- | --- |
| Local in-process cache | Nhanh, không cần network | Mỗi Pod có bản riêng; stale khác nhau; mất khi restart |
| Shared cache | Nhiều Pod dùng chung; dễ phối hợp invalidation | Thêm latency/dependency; có thể thành bottleneck |
| L1 + L2 | L1 nhanh, L2 chia sẻ | Cần TTL/invalidation; có thể stale trong thời gian ngắn |

Nếu cache là bản sao của database, mất cache phải không làm mất dữ liệu chuẩn. Nếu cache đang giữ dữ liệu duy nhất, nó thực chất là state store và cần durability/backup/consistency phù hợp, không nên gọi đơn giản là cache.

### 12.1. Cache stampede khi rollout

Khi rollout hoặc restart đồng loạt, local cache có thể rỗng trên nhiều Pod. Tất cả Pod cùng truy vấn database để dựng lại cache, tạo cache stampede và gây quá tải.

Biện pháp:

- Jitter TTL để key không hết hạn cùng lúc.
- Request coalescing/singleflight trong process.
- Giới hạn concurrency khi warm cache.
- Stale-while-revalidate nếu nghiệp vụ cho phép.
- Pre-warm cache theo wave.
- Giới hạn rollout surge để không tạo quá nhiều cold Pod cùng lúc.

## 13. Bảo mật state và session

Externalized state thường chứa dữ liệu nhạy cảm hoặc token. Cần:

- Chỉ lưu dữ liệu cần thiết, không lưu password dạng rõ hoặc secret không cần thiết.
- Mã hóa khi truyền và khi lưu theo yêu cầu.
- Dùng access policy/credential riêng cho từng service.
- Không để session ID xuất hiện trong URL, log hoặc metric label.
- Cookie cần cấu hình Secure, HttpOnly, SameSite và domain/path phù hợp.
- Rotate session ID sau login và nâng quyền để giảm session fixation.
- Có CSRF protection khi dùng cookie tự động gửi kèm request.
- Đặt TTL, revocation và audit phù hợp.
- Không tin session/context do client tự sửa; xác thực và authorization phía server.

Nếu session store bị lộ, attacker có thể chiếm phiên đăng nhập. Vì vậy session ID phải đủ ngẫu nhiên, khó đoán, được bảo vệ như credential và có khả năng thu hồi.

## 14. Graceful shutdown và connection draining trên Kubernetes

Kubernetes có thể gửi SIGTERM khi Pod bị xóa hoặc rollout. Ứng dụng cần phối hợp:

1. Chuyển readiness sang false để ngừng nhận công việc mới.
2. Đợi routing/EndpointSlice/load balancer cập nhật.
3. Ngừng accept request hoặc connection mới.
4. Hoàn tất request/stream đang chạy trong deadline.
5. Đóng connection pool và tài nguyên.
6. Thoát trước khi `terminationGracePeriodSeconds` hết; nếu quá hạn, process có thể bị SIGKILL.

Ví dụ manifest cho HTTP service:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: account-api
  namespace: production
spec:
  replicas: 3
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: account-api
  template:
    metadata:
      labels:
        app: account-api
    spec:
      terminationGracePeriodSeconds: 60
      containers:
        - name: api
          image: registry.example.com/team/account-api:4.1.0
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
          livenessProbe:
            httpGet:
              path: /healthz
              port: http
          lifecycle:
            preStop:
              httpGet:
                path: /internal/drain
                port: http
```

`/internal/drain` là endpoint do ứng dụng triển khai, không phải endpoint Kubernetes có sẵn. Nó cần chuyển trạng thái nội bộ sang DRAINING, readiness false và ngừng nhận request mới. Hook preStop tiêu thụ một phần của grace period, không phải thời gian cộng thêm. Cần căn chỉnh với thời gian propagation và timeout của load balancer.

Với WebSocket/gRPC stream, thời gian drain có thể dài hơn request HTTP thông thường. Cần giới hạn tuổi stream hoặc có cơ chế reconnect/resume để không giữ Pod vô thời hạn.

## 15. Chuyển trạng thái giữa hai phiên bản

Trong Rolling Update/Blue-Green, có thể có hai phiên bản cùng đọc/ghi external store. Một quy trình an toàn:

1. Xác định schema state và các version còn hoạt động.
2. Kiểm thử phiên bản mới đọc state cũ.
3. Kiểm thử phiên bản cũ đọc state mới nếu cần rollback.
4. Thêm field theo hướng additive.
5. Deploy code tương thích tới các instance.
6. Chuyển traffic theo chiến lược.
7. Theo dõi lỗi deserialize, conflict, stale read và business invariant.
8. Chờ rollback window kết thúc.
9. Chạy contract migration trong release riêng.

Nếu phiên bản mới ghi state mà phiên bản cũ không thể đọc, phải coi đó là một điểm không thể rollback binary cũ nếu không có transform. Kế hoạch cần ghi rõ thời điểm chuyển qua ranh giới này và phương án forward-fix/data recovery.

## 16. Các lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Lưu session quan trọng trong RAM | Mất session khi Pod restart hoặc request sang Pod khác | Shared session store hoặc token model phù hợp |
| Coi sticky session là persistence | Mất state khi backend bị thay thế | Lưu state chuẩn bên ngoài; affinity chỉ là tối ưu |
| Đưa mọi thứ vào Redis nhưng không bật durability | Mất state khi failover/restart theo cấu hình | Chọn persistence/replication/backup theo yêu cầu |
| Dùng external store mà không có timeout | Request treo khi dependency lỗi | Deadline, timeout, circuit breaker và fallback |
| Ghi đè toàn bộ session mỗi request | Lost update khi request đồng thời | Atomic operation, transaction hoặc version check |
| Hai phiên bản ghi schema khác nhau | Rollback không đọc được session/data | Expand-contract và compatibility test |
| Nghĩ external session giữ WebSocket | Connection vẫn bị ngắt khi Pod dừng | Drain, reconnect và resume protocol |
| Không rotate session ID sau login | Session fixation | Regenerate ID và revoke session cũ |
| Cache local được xem là source of truth | Dữ liệu khác nhau giữa Pod | Xác định source of truth và invalidation |
| Không có idempotency khi retry | Side effect bị thực hiện nhiều lần | Idempotency key và deduplication |

## 17. Bài thực hành: chuyển ứng dụng từ session RAM sang shared store

### Bối cảnh

Một ứng dụng web có 4 replicas trên Kubernetes. Session đăng nhập và giỏ hàng được lưu trong một biến `Map` trong RAM của từng Pod. Service dùng load balancing thông thường, không có session affinity.

Khi triển khai phiên bản mới bằng Rolling Update:

- Một số user bị yêu cầu đăng nhập lại.
- Giỏ hàng biến mất khi request sang Pod khác.
- Pod mới và Pod cũ giữ các bản session riêng.
- Team muốn chuyển session sang Redis nhưng vẫn cần rollback phiên bản cũ trong 7 ngày.

### Nhiệm vụ

1. Giải thích nguyên nhân session mất và không nhất quán.
2. Phân loại login state, cart state, cache và connection state.
3. Thiết kế schema session externalized và TTL.
4. Xác định cách để phiên bản cũ và mới cùng đọc/ghi schema trong 7 ngày.
5. Chọn cách xử lý WebSocket đang mở khi Pod bị thay thế.
6. Xác định Redis failure policy và dữ liệu nào phải lưu ở database.
7. Đặt metric để xác nhận rollout không làm mất session.

### Gợi ý lời giải

Session map nằm riêng trong RAM từng Pod, nên request tới Pod khác không thấy state và restart làm mất dữ liệu. Login state có thể được lưu trong shared session store hoặc token có thời hạn/revocation phù hợp; giỏ hàng chưa checkout nên được lưu ở store có TTL nhưng đơn hàng sau khi tạo phải lưu trong database làm nguồn chuẩn. Cache có thể tái tạo; connection WebSocket không thể chuyển Pod, cần close/reconnect và resume từ cursor.

Trong rollback window, schema session cần có version và giữ field cũ. Phiên bản mới đọc v1/v2; nếu ghi v2 thì phiên bản cũ vẫn phải hiểu được state cần thiết, hoặc chưa bật write path mới cho đến khi mọi instance cũ đã được loại bỏ. Redis cần timeout, failover và persistence theo yêu cầu; khi store không truy cập được, không nên âm thầm tạo session RAM riêng vì sẽ tái tạo lỗi phân mảnh. Có thể từ chối thao tác cần session, dùng cache còn hiệu lực trong giới hạn rõ hoặc hiển thị lỗi thử lại.

Theo dõi session lookup failure, login redirect, cart restore success, Redis latency/error, deserialize failure theo schema version và WebSocket reconnect/resume success.

## 18. Checklist trước khi triển khai

### Phân loại state

- [ ] Đã phân biệt request-local, cache, session, business state, connection state và coordination state.
- [ ] Đã xác định source of truth cho từng loại.
- [ ] State quan trọng không chỉ nằm trong RAM của một Pod.
- [ ] Cache mất có thể tái tạo mà không làm sai dữ liệu nghiệp vụ.

### Session và connection

- [ ] Session ID ngẫu nhiên, được bảo vệ và có TTL/absolute lifetime.
- [ ] Có rotation, revocation và concurrency policy.
- [ ] Cookie/token được cấu hình và lưu trữ an toàn.
- [ ] Connection có graceful drain và reconnect/resume plan.
- [ ] Sticky session không được xem là cơ chế persistence.

### External store

- [ ] Durability, replication, failover và eviction phù hợp loại state.
- [ ] Timeout, retry, circuit breaker và fallback được định nghĩa.
- [ ] Access policy, encryption và audit đã thiết lập.
- [ ] Schema có version và tương thích với phiên bản cũ/mới.
- [ ] Có xử lý race condition, idempotency và consistency.

### Deployment

- [ ] Rolling/Blue-Green/Canary đã kiểm thử khi hai version cùng truy cập state.
- [ ] Readiness, SIGTERM, preStop và grace period được căn chỉnh.
- [ ] Request/stream đang mở được drain hoặc resume.
- [ ] Rollback window có compatibility test.
- [ ] Có metric theo Pod/version và session store.

## Ghi nhớ

In-process state nhanh và đơn giản nhưng gắn với vòng đời một process, không tự chia sẻ giữa replica và có thể mất khi Pod restart. Externalized state cho phép nhiều instance dùng chung dữ liệu và giữ state qua deployment, nhưng cần thiết kế durability, consistency, concurrency, timeout, bảo mật và schema compatibility.

Session logic có thể lưu bên ngoài; socket TCP/WebSocket/gRPC đang mở thì không thể chuyển nguyên vẹn sang Pod khác. Khi rollout, hãy drain connection và thiết kế reconnect/resume. Sticky session chỉ giúp giữ routing trong một khoảng thời gian, không thay thế persistence. Phân loại state, xác định source of truth và kiểm thử hai phiên bản cùng truy cập state là nền tảng để triển khai an toàn.
