# Quản lý kết nối đăng ký, mất kết nối và đăng ký lại trong Redis Pub/Sub

## 1. Bài toán: subscriber không thể luôn trực tuyến

Trong một nền tảng học trực tuyến sử dụng Redis, dịch vụ khóa học có thể phát thông báo **“đã có bài học mới”** để các dịch vụ WebSocket, API gateway hoặc cache invalidation nhận và cập nhật giao diện. Redis **Pub/Sub** là một cơ chế đơn giản để truyền thông điệp tới các kết nối **đang đăng ký** một channel.

Tuy nhiên, trong production, subscriber có thể:

- Mất kết nối do mạng, proxy, firewall, idle timeout hoặc server restart.
- Không còn kết nối sau Redis primary failover hoặc thay đổi topology Cluster.
- Bị Redis ngắt vì consumer chậm, output buffer tăng hoặc server chịu tải.
- Bị pod/container dừng, GC pause, CPU starvation hoặc deploy phiên bản mới.
- Kết nối lại thành công nhưng **quên đăng ký lại** các channel.
- Đăng ký lại được nhưng đã bỏ lỡ thông báo phát trong khoảng offline.

Nếu chỉ viết một lần `SUBSCRIBE updates` lúc khởi động rồi coi là hoàn tất, ứng dụng có thể **âm thầm ngừng nhận sự kiện** sau khi kết nối mất và tái lập. Bài này giải thích cách thiết kế vòng đời subscriber, nhận diện ngắt kết nối, reconnect, resubscribe, đo tình trạng sức khỏe và lựa chọn cơ chế phục hồi khi thông điệp quan trọng.

Bài thuộc chương **Pub/Sub và thông báo** của mô-đun Redis `DATABASE_ENGINE_KEY_VALUE_REDIS`, liên kết với connection management, Redis Cluster, Java client, persistence, Streams, TTL và chẩn đoán vận hành.

**Sau bài này, bạn có thể:**

1. Giải thích semantics của `PUBLISH`, `SUBSCRIBE`, `PSUBSCRIBE`, `UNSUBSCRIBE` và trạng thái subscription trên **kết nối**.
2. Phân biệt kết nối đang sống, đăng ký đã được xác nhận và ứng dụng đang xử lý callback bình thường.
3. Hiểu Redis Pub/Sub là cơ chế **at-most-once ở mức phân phối Pub/Sub**, không lưu lịch sử và không replay khi client offline.
4. Thiết kế vòng đời `CONNECT → SUBSCRIBE → ACTIVE → DISCONNECTED → RECONNECT → RESUBSCRIBE`.
5. Dùng reconnect có exponential backoff, jitter, giới hạn tải và shutdown sạch.
6. Viết Java/Jedis subscriber với connection chuyên dụng, xử lý lỗi, đăng ký lại và health check.
7. Xử lý event gap bằng **reconciliation/snapshot/version** hoặc thay Pub/Sub bằng Redis Streams khi cần durability.
8. Theo dõi trạng thái Redis Cluster, sharded Pub/Sub, số kết nối, backlog/output buffer và các lỗi thường gặp.

## 2. Pub/Sub hoạt động như thế nào?

Redis Pub/Sub gồm ba vai trò:

- **Publisher:** gửi một message tới tên channel bằng `PUBLISH channel message`.
- **Channel:** tên logic để phân phối thông điệp; **không phải Redis key dữ liệu**.
- **Subscriber:** một Redis client đã thực hiện `SUBSCRIBE` hoặc `PSUBSCRIBE` trên kết nối còn hoạt động.

~~~mermaid
flowchart LR
    P["Publisher: PUBLISH lessons:updates"] --> R[("Redis Pub/Sub broker")]
    R --> S1["Subscriber A: WebSocket gateway"]
    R --> S2["Subscriber B: Cache invalidation"]
    R --> S3["Subscriber C: Metrics UI"]
    D["Subscriber D: đang offline"] -. "Không nhận lại thông điệp cũ" .-> R
~~~

Khi `PUBLISH` được thực thi, Redis gửi message tới những subscription phù hợp **đang tồn tại tại thời điểm đó**. Nó **không cất message vào một hàng đợi chờ người đăng ký về sau**.

### 2.1. Thí nghiệm với hai redis-cli

**Terminal A – subscriber:**

~~~redis
SUBSCRIBE app:lab:lessons:updates
~~~

`SUBSCRIBE` đưa kết nối vào trạng thái nhận message và trả phản hồi đăng ký. Terminal sẽ tiếp tục chờ dữ liệu; đó là trạng thái dự kiến, **không phải lệnh bị treo**.

**Terminal B – publisher:**

~~~redis
PUBLISH app:lab:lessons:updates "lesson-101:published"
PUBLISH app:lab:lessons:updates "lesson-102:published"
~~~

Terminal A có thể thấy hai thông điệp. Nếu Terminal A đóng kết nối **trước** khi Terminal B phát message, rồi A mở kết nối và subscribe lại, message đã phát **không tự được gửi lại**.

### 2.2. PUBLISH trả số gì?

`PUBLISH` thường trả **số subscriber client mà message được chuyển tới theo phạm vi lệnh và topology**, không phải:

- Số consumer đã xử lý nghiệp vụ xong.
- Bằng chứng callback đã chạy thành công.
- Một acknowledgement từ ứng dụng.
- Số message được lưu bền.
- Số request được retry an toàn.

Số trả về của `PUBLISH` cần được diễn giải theo biến thể Pub/Sub và môi trường, nhất là Redis Cluster. Kể cả khi kết quả là số dương, publisher **không biết chắc** subscriber đã parse, xử lý hoặc ghi thành công vào hệ thống khác.

## 3. Mô hình phân phối: at-most-once và không có replay

Redis Pub/Sub cổ điển cung cấp cơ chế **at-most-once delivery** ở mức giao thức: thông điệp được phân phối cho subscriber đang có subscription, nhưng không có cơ chế ghi bền, xác nhận xử lý, pending entries hay phát lại khi kết nối bị mất.

Điều đó dẫn đến các tình huống:

| Tình huống | Kết quả có thể xảy ra |
|---|---|
| Publisher phát trước khi subscriber gửi `SUBSCRIBE` | Subscriber **không nhận** message cũ |
| Subscriber đã gửi SUBSCRIBE nhưng kết nối mất trước khi nhận xác nhận | Không biết chắc subscription đã được thiết lập đến đâu |
| Subscriber đang active rồi mạng bị đứt | Message phát trong khoảng offline có thể **mất vĩnh viễn** đối với subscriber đó |
| Subscriber kết nối lại và SUBSCRIBE thành công | Chỉ tiếp tục nhận những message phù hợp **sau khi đăng ký** |
| Callback nhận message rồi crash trước khi xử lý nghiệp vụ | Pub/Sub không tự retry event |
| Publisher timeout sau `PUBLISH` | Publisher có thể không biết Redis đã phân phối chưa |
| Subscriber cần xử lý lại sau nhiều ngày | Pub/Sub **không có lịch sử để đọc lại** |
| Một service có 5 replica cùng SUBSCRIBE cùng channel | Mỗi replica đang subscribe đều có thể nhận bản sao; **không** phải work queue chia đều |

**At-most-once của Pub/Sub không có nghĩa là ứng dụng sẽ không bao giờ quan sát sự kiện trùng lặp.** Ví dụ một client đồng thời subscribe cùng channel qua `SUBSCRIBE` và một pattern `PSUBSCRIBE` khớp channel có thể nhận hai thông báo theo hai subscription. Ngoài ra publisher có thể gửi trùng do retry hoặc nhiều nguồn phát. Nếu xử lý lặp gây hậu quả, ứng dụng vẫn cần event ID và idempotency phù hợp.

### 3.1. Khác biệt với Redis Streams

| Yêu cầu | Redis Pub/Sub | Redis Streams |
|---|---|---|
| Chuyển message tức thời tới client đang online | Phù hợp | Có thể dùng |
| Lưu lịch sử message để đọc lại | **Không** | Có (trong retention của Stream) |
| Consumer offline rồi đọc từ vị trí cũ | Không | Có thể dùng ID/cursor |
| Consumer group chia việc giữa nhiều worker | Không | Có qua `XREADGROUP` |
| Ack xử lý message | Không | Có `XACK` trong consumer group |
| Theo dõi pending/reclaim | Không | Có cơ chế pending/claim |
| Broadcast tới mỗi subscriber active | Có | Cần thiết kế consumer group/cursor phù hợp cho fan-out |
| Phù hợp với cập nhật UI có thể tái dựng | Thường có | Có thể quá phức tạp |
| Phù hợp với workflow không được bỏ sót | Không dùng Pub/Sub đơn thuần | Streams hoặc broker/DB có durability phù hợp |

Redis Streams cũng **không tự bảo đảm exactly-once end-to-end**: khi consumer crash, retry có thể xử lý lại; cần idempotency, retention và cấu hình persistence. Nhưng Streams cung cấp cơ chế đọc lại và acknowledgement mà Pub/Sub không có.

**Nguyên tắc:** nếu mất một notification là chấp nhận được vì trạng thái có thể được lấy lại từ nguồn dữ liệu, Pub/Sub có thể hợp lý. Nếu mỗi event là công việc phải được xử lý, như thanh toán hoặc phát chứng chỉ, ưu tiên một message store/broker có replay và acknowledgement.

## 4. Subscription là trạng thái của một kết nối

### 4.1. Điều gì được lưu ở đâu?

Subscription trong Redis Pub/Sub gắn với **client connection/session**. Không có Redis key đại diện cho “subscription của worker-1” để phục hồi sau reconnect.

Ví dụ:

~~~text
Connection A:
  SUBSCRIBE lessons:updates users:presence

Connection B:
  Không SUBSCRIBE gì

Khi connection A mất:
  A không còn subscription trên Redis
  B không tự thừa hưởng subscriptions của A
~~~

Vì vậy một socket mới không “tiếp tục” subscription cũ. Sau reconnect cần **gửi lại danh sách channel/pattern đang muốn theo dõi** và chờ các xác nhận đăng ký thích hợp.

### 4.2. Những thứ phải lưu ở ứng dụng

Ứng dụng nên quản lý riêng:

- **Desired subscriptions:** tập channel, pattern hoặc shard channel mà service *muốn* đăng ký, từ cấu hình hoặc state business.
- **Active connection:** socket/client hiện đang subscribe.
- **Acknowledged subscriptions:** các channel đã nhận confirmation từ Redis trên connection hiện tại.
- **Generation/epoch:** lần kết nối thứ mấy, để bỏ callback/mã trạng thái đến từ kết nối cũ.
- **Last message time:** thời điểm callback cuối, chỉ phục vụ metric; một channel ít traffic có thể im lặng hợp lệ.
- **Last successful heartbeat:** chứng cứ riêng về đường kết nối nếu sử dụng PING/health protocol phù hợp.
- **Reconciliation state:** snapshot version hoặc cursor ở nguồn dữ liệu có thẩm quyền nếu cần phát hiện khoảng mất message.

Nếu thay đổi danh sách desired subscriptions khi runtime đang reconnect, bộ quản lý phải lấy snapshot danh sách mới sau khi kết nối được tái lập, tránh đăng ký lại một danh sách đã lỗi thời.

### 4.3. Một connection subscribe có nên dùng để gọi GET/SET không?

Trong Redis Pub/Sub truyền thống, `SUBSCRIBE` đưa connection vào chế độ nhận luồng message liên tục. Với RESP2, các lệnh được phép khi client ở subscribed state bị hạn chế; RESP3 có thể cho phép gửi các lệnh khác trong subscribed state, nhưng điều đó **không có nghĩa nên dùng một connection cho mọi nghiệp vụ**.

Thiết kế Java thường nên dành:

- Một **connection chuyên dụng** cho subscription và callback.
- Một connection/connection pool riêng cho các lệnh `GET`, `SET`, `PUBLISH` và truy vấn nghiệp vụ.
- Một luồng xử lý message hoặc queue nội bộ có giới hạn để không chặn network reader.
- Một thành phần quản lý reconnect và readiness tách khỏi producer.

Không mượn connection subscription từ pool rồi trả về pool khi nó vẫn đang subscribed. Không gọi `GET` nặng hoặc thao tác blocking trong callback trên cùng connection nếu thư viện không hỗ trợ an toàn.

## 5. Vòng đời kết nối subscriber

### 5.1. State machine cơ bản

~~~mermaid
stateDiagram-v2
    [*] --> DISCONNECTED
    DISCONNECTED --> CONNECTING: Start / retry timer
    CONNECTING --> SUBSCRIBING: TCP/TLS/Auth OK
    CONNECTING --> BACKOFF: Failure
    SUBSCRIBING --> ACTIVE: All required subscribe ACKs
    SUBSCRIBING --> BACKOFF: Timeout / connection lost
    ACTIVE --> BACKOFF: EOF / IO error / disconnect
    BACKOFF --> CONNECTING: Delay + jitter
    ACTIVE --> STOPPING: Graceful shutdown
    BACKOFF --> STOPPING: Shutdown
    CONNECTING --> STOPPING: Shutdown
    SUBSCRIBING --> STOPPING: Shutdown
    STOPPING --> [*]
~~~

Một subscriber thực tế có thể theo dõi thêm trạng thái `DEGRADED` nếu chỉ một phần subscriptions được ACK hoặc message handler bị quá tải.

| Trạng thái | Điều kiện và hành động cần có |
|---|---|
| `DISCONNECTED` | Không có connection đang hoạt động |
| `CONNECTING` | Mở socket, TLS, authentication, connect timeout |
| `SUBSCRIBING` | Gửi SUBSCRIBE/PSUBSCRIBE/SSUBSCRIBE theo cấu hình |
| `ACTIVE` | Đã nhận ACK cho toàn bộ subscription bắt buộc |
| `BACKOFF` | Đóng connection hỏng, chờ trước retry |
| `DEGRADED` (nếu dùng) | Connection còn nhưng thiếu subscription/handler không theo kịp |
| `STOPPING` | Không tạo reconnect mới, giải phóng connection/worker |

Trạng thái **ACTIVE** nên dựa trên **ACK của Redis cho subscription cần thiết**, không chỉ sự kiện TCP connected. Một kết nối đã mở nhưng chưa hoàn thành `SUBSCRIBE` không chứng minh thông báo hiện tại sẽ đến.

### 5.2. CONNECTING không chỉ là mở TCP

Đối với Redis được bảo vệ bằng TLS/ACL, cần hoàn tất:

1. DNS/endpoint resolution.
2. TCP connect trong timeout.
3. TLS handshake và xác minh certificate/hostname theo chính sách.
4. Xác thực Redis `AUTH` hoặc ACL credentials.
5. Thiết lập client metadata nếu cần và được phép.
6. Gửi subscription commands, nhận ACK.

Kết nối TCP thành công nhưng xác thực thất bại hoặc thiếu quyền channel không phải subscriber healthy. Ngược lại, một chứng chỉ sai không nên được “chữa” bằng cách tắt xác minh TLS.

### 5.3. SUBSCRIBING phải chờ ACK

Redis gửi phản hồi theo loại `subscribe`/`psubscribe`/`ssubscribe` để báo việc đăng ký và số subscription trên connection (hình thức phản hồi phụ thuộc RESP/client). Nhiều thư viện Java chuyển chúng thành callback như `onSubscribe`.

Nếu service yêu cầu ba channel, state manager cần xác nhận cả ba đã được ACK trước khi báo **fully ready**. Nếu thêm channel động, cập nhật desired set và chờ ACK riêng cho channel mới.

Khi mạng đứt ngay trong SUBSCRIBING, không tự tin rằng subscription đã được tạo. Đóng connection cũ, mở connection mới và **gửi lại toàn bộ desired subscriptions**.

### 5.4. ACTIVE không chứng minh không có message bị mất

Khi connection ACTIVE, nó sẵn sàng nhận các message tương ứng; nhưng:

- Callback có thể bị backlog và xử lý rất chậm.
- Redis có thể đã cắt connection do output buffer.
- Lỗi mạng có thể chưa được OS/client phát hiện ngay.
- Một khoảng offline ngắn trong lần failover vừa qua vẫn có thể đã làm mất message.

Vì vậy trạng thái health cần kết hợp **kết nối + subscription ACK + heartbeat/giám sát + handler throughput**. Quan trọng hơn: cần cơ chế tự phục hồi state sau gián đoạn đối với use case có yêu cầu consistency.

## 6. Mất kết nối xảy ra lúc nào và phát hiện ra sao?

### 6.1. Các nguyên nhân thường gặp

| Nguyên nhân | Dấu hiệu có thể thấy | Điều cần làm |
|---|---|---|
| Redis restart | EOF, connection reset, reconnect fail tạm thời | Tạo kết nối mới và resubscribe |
| Primary failover | Mất socket, redirect/topology đổi | Redis client thích hợp, discover node mới, resubscribe |
| NAT/LB idle timeout | Kết nối im lặng lâu, sau đó timeout hoặc reset | Keepalive/heartbeat và idle timeout phù hợp |
| Network partition | Không đọc được dữ liệu, socket treo trước khi timeout | Read/heartbeat timeout, retry có giới hạn |
| Server output buffer đầy | Subscriber chậm, Redis chủ động đóng kết nối | Giảm tải callback, giới hạn queue, giám sát output buffers |
| Pod shutdown/deploy | Subscriber thread bị dừng | Graceful shutdown; không kỳ vọng message trong thời gian offline |
| ACL thay đổi | Lệnh subscribe bị từ chối | Sửa quyền channel theo nguyên tắc tối thiểu |
| Quá nhiều connection/retry | Connection failures hoặc quá tải | Backoff, jitter, pool/connection budget |
| Redis Cluster resharding | Shard channel đổi nơi phục vụ | Refresh topology, subscribe lại theo client hỗ trợ |
| Message handler exception | Callback chết hoặc ngừng drain | Bao lỗi callback, metric, restart handler nếu cần |

### 6.2. “Không nhận message 5 phút” chưa chắc là mất kết nối

Một channel chỉ phát thông báo khi khóa học có bài mới có thể không có traffic hàng giờ. **Im lặng không phải lỗi kết nối**.

Để phát hiện half-open connection, có thể dùng cơ chế được client Redis hỗ trợ:

- TCP keepalive với cấu hình phù hợp.
- Heartbeat `PING` trên subscribed connection theo semantics RESP/client đang dùng.
- Theo dõi kết quả/callback heartbeat trong timeout riêng.
- Kết hợp failure của socket read, write, TLS và các lỗi protocol.
- Chủ động kiểm tra readiness theo trạng thái state machine, không theo số message đã thấy.

`PING` có những hành vi phản hồi khác nhau trong Pub/Sub subscribed mode so với normal Redis command; hãy để client library điều phối nếu thư viện hỗ trợ, không viết chung một reader RESP2/RESP3 bằng cách giả định mọi reply đều có cùng shape.

Không bật heartbeat quá thường xuyên đến mức mỗi service instance gửi hàng nghìn lệnh/giây. Xác định timeout lớn hơn dao động bình thường của mạng và tình trạng Redis.

### 6.3. Giới hạn output buffer của Pub/Sub

Một subscriber xử lý quá chậm vẫn có thể làm Redis gửi message nhanh hơn client đọc. Redis giữ dữ liệu đang chờ gửi ở **client output buffer**. Nếu vượt hard/soft limit cho Pub/Sub clients, Redis có thể ngắt kết nối để bảo vệ bộ nhớ server.

Đây là trường hợp nguy hiểm vì code có thể tự reconnect liên tục nhưng **mỗi lần lại bị cắt**, mất nhiều message hơn.

Các giải pháp:

1. Callback chỉ parse/validate tối thiểu, chuyển sang một queue/worker có **giới hạn**.
2. Không chạy HTTP, SQL query chậm hoặc long-running task ngay trên callback network reader.
3. Đo callback latency, queue length, số message bị từ chối do overflow.
4. Scale downstream hoặc chọn Stream/queue nếu cần xử lý mọi event.
5. Không đơn giản tăng output buffer limit vô hạn để che giấu thiết kế consumer chậm.

Thông số quản trị `client-output-buffer-limit pubsub` cần quyền quản trị và có thể khác theo phiên bản/bản phân phối. Không tự thay cấu hình production khi chưa đo và phê duyệt.

## 7. SUBSCRIBE, PSUBSCRIBE và đăng ký chồng nhau

### 7.1. Channel cụ thể

~~~redis
SUBSCRIBE app:lab:lessons:updates app:lab:users:presence
~~~

Connection đó đăng ký hai channel. Có thể dùng `UNSUBSCRIBE channel` để bỏ một channel, hoặc `UNSUBSCRIBE` không argument để bỏ các đăng ký channel loại này theo semantics lệnh.

### 7.2. Pattern subscription

~~~redis
PSUBSCRIBE app:lab:lessons:*
~~~

`PSUBSCRIBE` dùng glob-style pattern để nhận các channel khớp, chẳng hạn `app:lab:lessons:updates` và `app:lab:lessons:comments`.

`PUNSUBSCRIBE` bỏ pattern subscription. Đối với service có hàng nghìn channel tenant-specific, pattern có thể đơn giản hóa việc đăng ký, nhưng phạm vi nhận message cũng rộng hơn. Cần quản lý ACL, parse đúng channel gốc và tránh subscribe tất cả tenant khi service chỉ được phép xử lý một tenant.

### 7.3. Một thông điệp có thể đến nhiều lần do subscription chồng nhau

Ví dụ một client có:

~~~redis
SUBSCRIBE app:lab:lessons:updates
PSUBSCRIBE app:lab:lessons:*
~~~

Khi publisher gửi lên `app:lab:lessons:updates`, client có thể nhận cả một thông báo theo `message` và một thông báo theo `pmessage`. Đó không phải Redis đã lưu/replay cùng message, mà do **hai subscription khác nhau cùng match**.

Nếu ứng dụng yêu cầu mỗi event xử lý tối đa một lần, tránh overlapping subscriptions hoặc dùng event ID để deduplicate ở tầng handler.

### 7.4. Channel không phải Redis key

Tên channel như `app:lab:lessons:updates` không hiện ra như một key vì `PUBLISH` hoặc `SUBSCRIBE` không tạo Redis key dữ liệu. `TTL channel` hoặc `GET channel` không cho biết thời gian giữ Pub/Sub message. Không thể cài TTL cho chính subscription để tự replay hay xem danh sách message đã qua.

Redis Pub/Sub thông thường cũng không bị tách riêng theo **database index** như key `SELECT 0` và `SELECT 1`. Không dùng database index làm ranh giới tenant của channel; dùng tên channel, ACL và authorization riêng.


## 8. Thiết kế reconnect và resubscribe an toàn

### 8.1. Reconnect không phải chỉ gọi SUBSCRIBE lần nữa

Khi connection đã hỏng, gọi `SUBSCRIBE` trên object connection cũ có thể chỉ tạo ra lỗi lặp lại. Vòng phục hồi nên:

1. Đánh dấu **connection generation hiện tại không còn active**.
2. Dừng xử lý những callback/ACK đến từ generation cũ nếu client có cơ chế phân biệt.
3. Đóng hoặc loại bỏ connection cũ một cách an toàn.
4. Chờ **backoff có jitter**, tránh mọi instance reconnect cùng lúc.
5. Tạo **connection hoàn toàn mới**, xác thực và thiết lập TLS nếu cần.
6. Lấy snapshot **desired subscriptions** đang có hiệu lực.
7. Gửi `SUBSCRIBE`/`PSUBSCRIBE`/`SSUBSCRIBE` thích hợp.
8. Đợi ACK cho danh sách cần thiết rồi mới đánh dấu `ACTIVE`.
9. Khởi động hoặc hoàn thành **resync nghiệp vụ** nếu state có thể đã thay đổi trong lúc offline.
10. Tiếp tục theo dõi heartbeat, callback và trạng thái mạng.

Việc gửi lại `SUBSCRIBE` sau reconnect không khôi phục message cũ. Resubscribe chỉ phục hồi **đường nhận message tương lai**.

### 8.2. Vì sao cần exponential backoff + jitter?

Giả sử Redis primary restart. Nếu 2.000 pod lập tức retry mỗi 10 ms, Redis mới khởi động phải xử lý một **retry storm**: hàng trăm nghìn lần kết nối/xác thực/subscribe trong thời gian ngắn. Nó có thể kéo dài sự cố.

Một công thức backoff điển hình:

\[
D_{\mathrm{cap}}(n)=\min(D_{\max}, D_0\times 2^n)
\]

Chọn full jitter:

\[
D_{\mathrm{retry}} \sim \mathrm{Uniform}(0,D_{\mathrm{cap}}(n)).
\]

Ví dụ giả định `D0=250 ms`, `Dmax=30 s`:

| Lần thất bại n | Trần thời gian trước jitter | Khoảng jitter |
|---:|---:|---:|
| 0 | 250 ms | 0–250 ms |
| 1 | 500 ms | 0–500 ms |
| 2 | 1.000 ms | 0–1.000 ms |
| 3 | 2.000 ms | 0–2.000 ms |
| 4 | 4.000 ms | 0–4.000 ms |
| 7 | 30.000 ms (capped) | 0–30.000 ms |

Đây là **tham số tham khảo**, không phải cấu hình bắt buộc. Nên kiểm tra timeout thực tế, load balancer, số replica ứng dụng, Kubernetes liveness/readiness và mức tải Redis.

Chú ý:

- Đặt trần backoff để có cơ hội phục hồi khi hệ thống ổn định.
- **Reset counter** sau một giai đoạn kết nối khỏe mạnh đủ dài, không chỉ sau vài mili giây connected.
- Hạn chế logging stack trace trùng lặp ở mọi lần retry; có metric và log theo nhịp.
- Phân biệt lỗi **có thể phục hồi** (network, failover) với lỗi **cấu hình** (sai password, TLS certificate, channel ACL). Lỗi cấu hình cần alert và xử lý, không chỉ spin retry.
- Khi ứng dụng chuẩn bị shutdown, hủy lịch reconnect, không tạo connection mới.

### 8.3. Ranh giới retry trong một ứng dụng nhiều worker

Nếu nhiều thread phát hiện socket lỗi cùng lúc, không nên mỗi thread tự mở một subscriber connection mới. Chỉ nên có **một state machine/owner** quản lý một subscription group trên mỗi instance, hoặc cơ chế điều phối rõ ràng giữa các kết nối.

Có thể đặt một cờ trạng thái `reconnecting` hoặc một single-thread executor phụ trách. Những thread còn lại ghi nhận trạng thái degraded, không tự đăng ký lại cùng group mà không có kế hoạch.

### 8.4. Dynamic subscriptions

Một WebSocket gateway có thể thay đổi danh sách channel theo các lớp mà người học tham gia:

~~~text
Desired at 10:00:
  app:tenant:t42:class:redis101
  app:tenant:t42:class:java202

Desired at 10:05:
  app:tenant:t42:class:redis101
  app:tenant:t42:class:redis301
~~~

Nếu disconnect lúc 10:03, rồi reconnect lúc 10:06, nó phải đăng ký theo **desired state lúc 10:06**, không lấy danh sách cũ từ lần subscribe đầu.

Để tránh race:

- Duy trì desired subscriptions trong cấu trúc được bảo vệ đồng thời.
- Khi reconnect, đọc snapshot cấu hình và xác định version của desired set.
- Chờ ACK, kiểm tra liệu desired set đã đổi trong quá trình đó chưa.
- Áp dụng delta `SUBSCRIBE`/`UNSUBSCRIBE` còn thiếu sau khi kết nối mới ACTIVE.
- Nếu subscription không còn quyền, gỡ subscription và ngừng đưa message ra người dùng dù callback cũ chưa hết.

### 8.5. Tránh vòng lặp subscribe duplicate

`SUBSCRIBE` lặp lại cùng channel trên **cùng một connection** không tạo thêm nhiều subscription độc lập cho chính channel đó theo cách người dùng có thể tưởng. Nhưng ứng dụng có thể mở **nhiều connection** và subscribe cùng channel, dẫn đến mỗi connection đều nhận bản sao message.

Nếu hệ thống dùng một instance với nhiều worker threads, cần quyết định **một connection nhận rồi fan-out nội bộ** hay **mỗi worker subscribe riêng**. Cả hai có thể hợp lý nhưng có semantics và chi phí khác nhau.

## 9. Java/Jedis: subscriber chặn luồng và connection chuyên dụng

### 9.1. Vì sao subscribe thường là blocking call?

Ở Jedis, `jedis.subscribe(listener, channel)` thường **chặn luồng gọi** để đọc message và gọi callback đến khi unsubscribe hoặc connection bị đóng. Không gọi trực tiếp trong main thread của API server nếu cần khởi động và phục vụ request khác.

Mẫu kiến trúc:

~~~mermaid
flowchart LR
    A["Redis Pub/Sub connection"] --> B["Subscriber thread: read + callback nhanh"]
    B --> C["Bounded in-process queue"]
    C --> D["Application worker"]
    D --> E["Cập nhật UI/cache"]
    X["Redis command pool"] --> F["GET/SET/PUBLISH nghiệp vụ"]
~~~

Một callback chậm có thể cản trở việc đọc message mới, làm output buffer Redis tăng. Vì vậy handler trên network reader nên **ngắn và không blocking**; ví dụ chỉ parse metadata cần thiết rồi đẩy tới một queue có giới hạn.

### 9.2. Ví dụ Jedis nhận message và ACK subscription

Ví dụ giả định Redis lab chạy trên `127.0.0.1:6379`, Jedis version có API `JedisPubSub`:

~~~java
import redis.clients.jedis.Jedis;
import redis.clients.jedis.JedisPubSub;

public class SubscribeOnceDemo {
    private static final String CHANNEL = "app:lab:lessons:updates";

    public static void main(String[] args) {
        try (Jedis subscriber = new Jedis("127.0.0.1", 6379)) {
            JedisPubSub listener = new JedisPubSub() {
                @Override
                public void onSubscribe(String channel, int subscribedCount) {
                    System.out.println("SUBSCRIBED " + channel);
                }

                @Override
                public void onMessage(String channel, String message) {
                    System.out.println("EVENT " + channel + " " + message);
                }
            };

            subscriber.subscribe(listener, CHANNEL); // blocking
        }
    }
}
~~~

Trong một terminal khác, phát:

~~~redis
PUBLISH app:lab:lessons:updates "lesson-101:published"
~~~

Ví dụ này chứng minh luồng callback nhưng **chưa phải production subscriber**, vì nó không có reconnect/backoff, không có bounded queue, không quản lý readiness hoặc shutdown.

### 9.3. Ví dụ vòng reconnect có giới hạn

Đây là một ví dụ **minh họa phần cốt lõi** của Jedis reconnect loop trên một subscriber thread. Các version Jedis khác nhau có thể đổi exception type, callback và overload, vì vậy cần kiểm tra API phiên bản dự án khi triển khai.

~~~java
import java.util.concurrent.ThreadLocalRandom;
import redis.clients.jedis.Jedis;
import redis.clients.jedis.JedisPubSub;
import redis.clients.jedis.exceptions.JedisException;

public final class ReconnectingSubscriber implements Runnable {
    private static final String CHANNEL = "app:lab:lessons:updates";
    private static final long BASE_MS = 250;
    private static final long MAX_MS = 30_000;

    private volatile boolean running = true;
    private volatile boolean subscribed = false;

    @Override
    public void run() {
        int failures = 0;

        while (running && !Thread.currentThread().isInterrupted()) {
            subscribed = false;

            try (Jedis jedis = new Jedis("127.0.0.1", 6379)) {
                JedisPubSub listener = new JedisPubSub() {
                    @Override
                    public void onSubscribe(String channel, int count) {
                        if (CHANNEL.equals(channel)) {
                            subscribed = true; // ACK cho generation này
                        }
                    }

                    @Override
                    public void onMessage(String channel, String message) {
                        try {
                            handleFast(channel, message);
                        } catch (RuntimeException ex) {
                            // Ghi metric/log theo chính sách, đừng làm chết reader.
                            System.err.println("Handler error: "
                                + ex.getClass().getSimpleName());
                        }
                    }
                };

                jedis.subscribe(listener, CHANNEL); // chặn tới khi kết thúc
                failures = 0;
            } catch (JedisException ex) {
                // Mất kết nối/Redis error; phân loại lại nếu là ACL/config.
                System.err.println("Subscriber failure: "
                    + ex.getClass().getSimpleName());
                failures = Math.min(failures + 1, 16);
            } finally {
                subscribed = false;
            }

            if (!running) {
                break;
            }

            long cap = Math.min(MAX_MS, BASE_MS
                * (1L << Math.min(failures, 7)));
            long delay = ThreadLocalRandom.current().nextLong(cap + 1);

            try {
                Thread.sleep(delay);
            } catch (InterruptedException ex) {
                Thread.currentThread().interrupt();
                break;
            }
        }
    }

    private void handleFast(String channel, String message) {
        // Production: validate, offer vào bounded queue; không gọi API chậm.
        System.out.println(channel + ": " + message);
    }

    public boolean isSubscribed() {
        return subscribed;
    }

    public void requestStop() {
        running = false;
        // Cần đóng/unsubscribe active connection theo API Jedis sử dụng.
    }
}
~~~

**Giới hạn ví dụ**:

1. `requestStop()` mới đổi flag; **nó chưa đủ đánh thức một luồng đang blocking trong `subscribe()`**. Production cần giữ reference listener/connection, gọi cơ chế `unsubscribe` hoặc đóng connection theo API Jedis version, join thread có timeout và shutdown sạch.
2. Mẫu chỉ đăng ký **một channel tĩnh**. Với nhiều channel/pattern, cần ACK set, desired-state version và cập nhật động.
3. Đoạn này chỉ xử lý runtime exception từ callback và Jedis; những lỗi bất thường khác cần policy riêng.
4. Mẫu không có heartbeat/half-open detection, readiness timeout, bounded queue hoặc state resync.
5. `failures=0` sau subscribe trả về **không chứng minh connection đã ổn định dài hạn**. Production nên reset backoff sau một khoảng ACTIVE khỏe mạnh hoặc số heartbeat thành công.
6. In message ra stdout mỗi lần có thể gây quá tải. Thay bằng telemetry phù hợp và handler không chặn.
7. Không dùng chung một `Jedis` instance đồng thời từ nhiều thread; dành connection subscribe riêng.

Trong một service thật, nên bọc logic thành **SubscriptionManager** có trạng thái, lifecycle start/stop, metrics, desired set, reconnect policy và callback delivery contract. Tách đơn giản ví dụ giúp thấy rõ các bước, nhưng không phải triển khai production hoàn chỉnh.

### 9.4. Ngắt kết nối sạch trong Java

Khi service nhận tín hiệu shutdown:

1. Chuyển `running=false` và đánh dấu readiness false.
2. Ngừng nhận request mới cần subscriber state hoặc route sang instance còn healthy.
3. Gọi `UNSUBSCRIBE`/`PUNSUBSCRIBE` phù hợp, hoặc đóng connection dùng cho subscription theo API client.
4. Chờ subscriber thread thoát có timeout; không giữ shutdown vô hạn.
5. Xử lý phần việc đã nhận trong queue hoặc checkpoint theo chiến lược; Pub/Sub không hỗ trợ ACK.
6. Đóng worker executor, metrics và tài nguyên liên quan.
7. Không tự reconnect khi shutdown đang diễn ra.

Nếu yêu cầu “không bỏ sót task khi pod chết”, graceful shutdown Pub/Sub **không đủ**. Cần cơ chế durable queue/Stream.

### 9.5. Publisher cần connection khác

Trong Java/Jedis, một producer dùng `jedis.publish(channel, message)` trên connection bình thường, tách khỏi connection đang chạy `subscribe`:

~~~java
import redis.clients.jedis.Jedis;

public class PublishDemo {
    public static void main(String[] args) {
        try (Jedis jedis = new Jedis("127.0.0.1", 6379)) {
            long recipients = jedis.publish(
                "app:lab:lessons:updates",
                "lesson-101:published"
            );
            System.out.println("Subscribers targeted: " + recipients);
        }
    }
}
~~~

Số `recipients` không phải số consumer đã xử lý thành công. Nếu không có subscriber tại thời điểm phát, Pub/Sub không đệm message chờ người đến sau.

## 10. Reconnect thành công vẫn cần phục hồi trạng thái nghiệp vụ

### 10.1. Trạng thái hiện tại và event khác nhau

Giả sử WebSocket gateway cache `course:redis101:published=false`. Trong lúc gateway offline, dịch vụ xuất bản bài mới, cập nhật database rồi `PUBLISH` thông báo.

Khi gateway reconnect và subscribe lại, **notification đó không được replay**, nên cache vẫn có thể giữ `published=false` vô hạn dù đường kết nối hiện đã khỏe mạnh.

Do vậy mỗi use case cần trả lời: **điều gì phải đúng sau khi mất message?**

- Nếu notification chỉ nhắc người dùng “có bài học mới” và người dùng sẽ tải danh sách từ API khi mở trang, mất message có thể chấp nhận được.
- Nếu notification dùng để invalidate cache và stale data không được phép tồn tại lâu, cần TTL hợp lý và cơ chế resync sau disconnect.
- Nếu event kích hoạt một công việc bắt buộc (cấp chứng chỉ/thanh toán), không nên chỉ dựa vào Pub/Sub.

### 10.2. Snapshot + revision để reconcile

Một mô hình dễ kiểm soát:

~~~text
Nguồn sự thật (database/Redis state):
  course:redis101:revision = 42
  course:redis101:published = true

Pub/Sub notification:
  {"eventId":"e-1042","courseId":"redis101","revision":42}
~~~

Thông báo chỉ là **tín hiệu thay đổi**; ứng dụng dùng revision để xác minh dữ liệu và tải lại state khi cần.

Ví dụ gateway đang giữ revision 40. Nó nhận event revision 42 mà chưa thấy 41:

- Có thể đã bỏ lỡ event 41 trong lúc mất kết nối.
- Không được suy đoán state bằng cách cộng một delta không biết nguồn.
- Nên **refresh state từ nguồn có thẩm quyền**, cập nhật lên revision mới nhất.
- Có thể theo dõi gap count và đánh dấu việc resync.

Trường revision phải được cập nhật theo cơ chế nguyên tử/transaction phù hợp với nguồn state, chứ không chỉ tăng số phía producer rồi hy vọng mọi event tới subscriber đúng thứ tự.

### 10.3. Quy trình subscribe rồi snapshot

Một chiến lược khi khôi phục subscriber:

1. Kết nối Redis và **SUBSCRIBE**, đợi ACK.
2. Bắt đầu **đệm sự kiện mới** trong queue ngắn có giới hạn.
3. Đọc **snapshot + revision** từ nguồn sự thật.
4. Áp dụng những notification có revision **lớn hơn snapshot revision**; nếu phát hiện gap hoặc queue overflow thì đọc snapshot lại.
5. Đưa subscriber vào chế độ LIVE sau khi state đã được reconcile.
6. Tiếp tục đối chiếu định kỳ phòng trường hợp mất thông báo mà không có event sau đó.

Tại sao không chỉ “snapshot rồi subscribe”? Vì có một **cửa sổ race**: thay đổi có thể xảy ra giữa lúc snapshot được đọc và lúc SUBSCRIBE có hiệu lực; subscriber có thể không thấy event đó.

Cách “subscribe trước rồi snapshot” cùng đệm sự kiện giúp thu hẹp cửa sổ này, nhưng **không biến Pub/Sub thành broker durable**. Nếu connection lại mất ngay trong giai đoạn đệm hoặc nguồn snapshot không bảo đảm revision nhất quán, vẫn phải resync và có SLA stale state.

### 10.4. Không cần mọi event nếu chỉ cần state cuối cùng

Với cache invalidation hoặc giao diện “số người đang online”, có thể không cần lưu từng event nếu có thể đọc lại trạng thái chính xác. Một message chỉ báo:

~~~json
{
  "type": "COURSE_UPDATED",
  "courseId": "redis101",
  "revision": 42
}
~~~

Subscriber dùng ID/revision để tải state hiện tại; nhiều event gộp lại thành một refresh cũng có thể đủ. Khi hệ thống phát hàng nghìn update/giây, coalescing theo key giúp giảm tải. Nhưng không áp dụng cách này cho workflow mà **mỗi event phải được xử lý**.

## 11. Thứ tự sự kiện và xử lý trùng lặp

### 11.1. Không mặc định thứ tự toàn cục

Trong một kết nối còn sống, message thường đến theo thứ tự Redis phân phối chúng trong dòng giao thức. Nhưng **không nên coi đó là một total order bền vững qua nhiều channel, nhiều publisher, reconnect hoặc failover**.

Để xử lý state, nên có:

- `aggregateId`: ID đối tượng nguồn, ví dụ courseId.
- `revision`: số phiên bản tăng đơn điệu **theo đối tượng**.
- `eventId`: định danh sự kiện cho dedupe khi producer có thể phát lại.
- `occurredAt`: metadata phục vụ hiển thị/quan sát; không dùng thay revision để xác định thứ tự nhân quả.
- `schemaVersion`: giúp client phân biệt hợp đồng dữ liệu v1/v2.

### 11.2. Callback xử lý lỗi

Nếu callback nhận message nhưng JSON payload hỏng hoặc handler ném exception, Pub/Sub **không có hàng đợi retry**. Thiết kế nên:

1. Parse/validate payload dưới try/catch.
2. Phân loại lỗi: malformed, unknown schema, unauthorized channel, downstream failure.
3. Ghi metric và log không rò rỉ PII.
4. Nếu cần, đánh dấu aggregate cần resync.
5. Không làm chết subscriber reader chỉ vì một message xấu.
6. Với công việc cần retry bền vững, đưa công việc vào Stream/queue trước khi ACK ở hệ thống durable tương ứng.

### 11.3. Bounded queue và backpressure

Chuyển message từ callback sang worker qua bounded queue có hai lợi ích: callback nhanh, và hệ thống quan sát được khi backlog tăng.

Nhưng khi queue đầy, `offer()` có thể thất bại. Khi đó:

- Nếu notification chỉ invalidation state, có thể coalesce theo aggregate hoặc đánh dấu cần full resync.
- Nếu event là công việc bắt buộc, **không nên coi việc bỏ event là phương án hợp lệ**; cần thay sang cơ chế durable.
- Không tạo unbounded queue vô hạn khiến OutOfMemory trong Java và làm chậm toàn hệ thống.
- Theo dõi queue utilization và dropped/coalesced count.

**Không dùng queue bộ nhớ trong Java để tuyên bố đảm bảo delivery.** Nếu JVM crash, queue đó cũng mất.

## 12. Redis Cluster và sharded Pub/Sub

### 12.1. Global Pub/Sub trong Redis Cluster

Redis Cluster hỗ trợ Pub/Sub thông thường, nhưng cách các node truyền message và phạm vi trả về thống kê có thể khác môi trường standalone. Một application client không nên dựa vào việc đã subscribe ở node A để suy rằng topology/failover sẽ tự động giữ mọi subscription khi node A mất.

Cần:

- Dùng Redis client library có hỗ trợ topology Redis Cluster khi cần.
- Theo dõi connection đang đăng ký và node/endpoint tương ứng.
- Sau reconnect/failover, xác minh các subscription ACK lại.
- Thử trường hợp publisher ở node khác với subscriber.
- Không coi một thống kê `PUBSUB NUMSUB` trên một node là số subscriber chắc chắn trên toàn cluster.

### 12.2. Sharded Pub/Sub (Redis 7+ khi được hỗ trợ)

Sharded Pub/Sub có các lệnh chuyên biệt:

~~~redis
SSUBSCRIBE app:lab:shard:events
SPUBLISH app:lab:shard:events "lesson-updated"
SUNSUBSCRIBE app:lab:shard:events
~~~

Tại Redis Cluster hỗ trợ sharded Pub/Sub, **shard channel** gắn với hash slot và trao đổi message giới hạn trong shard liên quan, thay vì phát tán Pub/Sub toàn cluster như mô hình thông thường.

Khác biệt:

| Thuộc tính | Pub/Sub thông thường | Sharded Pub/Sub |
|---|---|---|
| Đăng ký | `SUBSCRIBE` | `SSUBSCRIBE` |
| Phát | `PUBLISH` | `SPUBLISH` |
| Bỏ đăng ký | `UNSUBSCRIBE` | `SUNSUBSCRIBE` |
| Phạm vi trong Cluster | Cơ chế Pub/Sub thông thường của cluster | Giới hạn theo shard/slot |
| Phục hồi khi disconnect | Phải resubscribe | **Cũng phải resubscribe** |
| Replay khi offline | Không | Không |
| Durability/ACK nghiệp vụ | Không | Không |
| Yêu cầu client | Hỗ trợ global Pub/Sub | Hỗ trợ định tuyến shard channel theo topology |

Sharded Pub/Sub có thể giảm traffic truyền Pub/Sub giữa các node trong Cluster cho workload phù hợp. Nhưng **không làm message trở nên durable**, không có consumer group và không khôi phục subscription tự động về mặt protocol.

### 12.3. Hash tag và slot của shard channel

Một cách đặt tên sharded channel:

~~~text
app:tenant:{t42}:notifications
app:tenant:{t42}:presence
app:tenant:{t77}:notifications
~~~

Với hash tag `{t42}`, các channel liên quan tenant t42 có cùng hash slot. Điều này có thể hữu ích để định tuyến shard channel, nhưng **đừng dồn mọi tenant vào một hash tag** nếu làm hotspot.

Khi resharding/failover, client hỗ trợ sharded Pub/Sub cần cập nhật topology và đăng ký ở node/shard phù hợp. Thử nghiệm phải bao gồm `SSUBSCRIBE`, `SPUBLISH`, đổi topology và xác minh ACK sau reconnect.

### 12.4. Không trộn hai kiểu subscription vì tên channel giống nhau

`SUBSCRIBE`/`PUBLISH` và `SSUBSCRIBE`/`SPUBLISH` là **hai cơ chế riêng**. Không giả định publisher dùng `PUBLISH` sẽ được subscriber đăng ký bằng `SSUBSCRIBE` trên cùng tên channel nhận được, hay ngược lại.

Trong thư viện Java, cần chọn API phù hợp và kiểm thử version Redis/Jedis; không tự chuyển từ global sang sharded Pub/Sub chỉ bằng thay một chuỗi tên channel.


## 13. Giám sát subscription và khả năng phục hồi

### 13.1. Không chỉ xem PING

Một Redis `PING` thành công trên **connection thường** chỉ chứng minh endpoint có thể phản hồi kết nối đó; không chứng minh connection dành cho `SUBSCRIBE` đang còn sống hoặc đã đăng ký đủ channel.

Cần ba lớp quan sát:

| Lớp | Câu hỏi | Chỉ số/cách xác minh |
|---|---|---|
| Kết nối | Subscriber TCP/TLS/auth còn hoạt động? | Connection state, số reconnect, last heartbeat |
| Subscription | Danh sách channel cần thiết đã ACK đủ? | Desired count, acknowledged count, generation |
| Xử lý nghiệp vụ | Event đã đến handler và state còn đúng? | Handler errors, queue depth, reconcile status, revision lag |

**Không nên xác định readiness chỉ bằng thời gian nhận message gần nhất** vì channel có thể im lặng bình thường.

### 13.2. Các lệnh chẩn đoán Redis

Với quyền ACL cho phép:

~~~redis
PUBSUB CHANNELS app:lab:*
PUBSUB NUMSUB app:lab:lessons:updates
PUBSUB NUMPAT
INFO clients
INFO stats
INFO commandstats
CLIENT LIST
~~~

Ý nghĩa và giới hạn:

- `PUBSUB CHANNELS pattern` liệt kê channel đang có subscriber trực tiếp theo phạm vi của Redis/server. Nó **không nhất thiết cho thấy pattern-only subscriptions**.
- `PUBSUB NUMSUB channel` cho số đăng ký trực tiếp theo channel; không phải ACK xử lý nghiệp vụ và **không tính pattern subscriptions như một cách cộng đơn giản**.
- `PUBSUB NUMPAT` cho số pattern subscriptions tương ứng theo phạm vi server, **không phải số message đã được xử lý**.
- `INFO clients` hỗ trợ quan sát số kết nối và một số thống kê Pub/Sub; trường cụ thể phụ thuộc Redis version.
- `CLIENT LIST` có thể hiển thị client ở subscribed mode và thông tin buffer, tùy version.
- Trên Redis Cluster, thống kê của một node/đường kết nối có thể **không đại diện toàn hệ thống**.
- Với sharded Pub/Sub, kiểm tra các lệnh chuyên biệt như `PUBSUB SHARDCHANNELS` và `PUBSUB SHARDNUMSUB` nếu phiên bản hỗ trợ.

Để nhận dạng connection trong lab, có thể đặt tên client **trước** khi bắt đầu subscribe bằng `CLIENT SETNAME lab-subscriber-1` nếu ACL cho phép. Không dùng tên chứa password, email hoặc thông tin nhạy cảm.

### 13.3. Chỉ số nên thu ở Java

| Metric gợi ý | Ý nghĩa | Cảnh báo ví dụ |
|---|---|---|
| `subscriber_connected` | Kết nối sống của instance | Mất kết nối quá thời gian cho phép |
| `subscriber_subscription_ready` | ACK đủ desired subscriptions | Không ready sau reconnect |
| `subscriber_reconnect_total` | Số lần reconnect | Tăng đột biến |
| `subscriber_backoff_seconds` | Thời gian chờ retry | Liên tục sát trần |
| `subscriber_disconnect_duration` | Tổng thời gian offline | Vượt stale-state SLA |
| `subscriber_last_heartbeat_age` | Thời gian từ heartbeat thành công | Vượt timeout phù hợp |
| `subscriber_message_received_total` | Message đã tới callback | Đo traffic, không phải delivery guarantee |
| `subscriber_handler_error_total` | Parse/handler lỗi | Tăng bất thường |
| `subscriber_queue_depth` | Backlog nội bộ | Sát capacity |
| `subscriber_queue_overflow_total` | Message không được đưa vào worker queue | Giá trị dương nếu không có chính sách phục hồi |
| `subscriber_reconcile_total` | Số lần resync state | Tăng sau disconnect |
| `subscriber_revision_gap_total` | Sự kiện có revision nhảy khoảng | Tín hiệu mất cập nhật hoặc reorder |
| `subscriber_unknown_schema_total` | Payload không tương thích | Lỗi rollout publisher/subscriber |

Chỉ số từ Java không thay thế Redis metrics. Một handler có thể nhận callback rất nhanh nhưng downstream bị kẹt. Hãy đo p95/p99 của **callback enqueue**, **message processing** và **resync**, phân biệt chúng với Redis server latency.

### 13.4. Readiness và liveness ở Kubernetes

- **Liveness:** process/event loop còn có thể hoạt động không? Không nên restart liên tục pod chỉ vì Redis đang failover tạm thời.
- **Readiness:** service có đủ subscriptions và state để phục vụ chức năng phụ thuộc Pub/Sub không? Nếu chưa resync, có thể báo not ready hoặc degraded.
- **Startup:** cho thời gian khởi động, DNS/TLS/auth và subscribe ACK hợp lý, tránh liveness giết pod trước khi connect lần đầu.
- **Shutdown:** ngừng reconnect, unsubscribe/close và drain worker theo deadline.

Nếu toàn bộ hệ thống Redis gặp sự cố, việc tất cả subscriber pod cùng báo not ready có thể ảnh hưởng các chức năng khác không phụ thuộc Pub/Sub. Thiết kế **dependency-specific readiness** và fallback theo yêu cầu sản phẩm, không áp một quy tắc cứng cho mọi ứng dụng.

### 13.5. Alert không chỉ dựa trên lượng message

Một channel gần như không có traffic không thể đặt alert “không có message trong 1 phút”. Nên alert khi:

- Nhiều lần reconnect bất thường hoặc không có ACK trong timeout.
- Heartbeat thất bại dù expected traffic thấp.
- Queue overflow/handler errors tăng.
- Revision từ nguồn sự thật tiến lên nhưng snapshot local bị stale quá SLA.
- Redis báo output buffer hoặc số connection bất thường.
- Sau failover có subset pod không thể resubscribe.

Cần phân biệt **đường truyền sống** với **trạng thái nghiệp vụ đã bắt kịp**.

## 14. Định dạng event, bảo mật và quản lý channel

### 14.1. Event envelope tối thiểu

Một mẫu thông báo thay đổi trạng thái:

~~~json
{
  "eventId": "e-1042",
  "schemaVersion": 1,
  "type": "COURSE_UPDATED",
  "tenantId": "t42",
  "aggregateId": "redis101",
  "revision": 42,
  "occurredAt": "2026-11-29T08:00:00Z"
}
~~~

Đây là **payload minh họa**, không phải thông điệp được gửi từ hệ thống thực.

Các trường `eventId` và `revision` giúp phát hiện/giảm ảnh hưởng của duplicate và gap, nhưng **không làm Pub/Sub thành durable broker**. Timestamp giúp log/observability; không thay revision tăng đơn điệu trong việc khẳng định state mới hơn.

Nếu payload chứa user data, token hoặc PII, các service cùng channel có thể nhìn thấy. Nên truyền **ID và metadata tối thiểu**, sau đó service có quyền riêng mới truy vấn dữ liệu chi tiết qua nguồn được ủy quyền.

### 14.2. Channel naming convention

Ví dụ:

~~~text
app:<env>:<tenant>:<domain>:<event-family>

app:prod:t42:lessons:updates
app:prod:t42:users:presence
app:staging:t42:lessons:updates
~~~

Cần thống nhất:

- Environment/tenant để tránh phát lẫn production và staging.
- Domain và loại sự kiện, ví dụ `lessons:updates`.
- Version khi thay semantics lớn, nếu cần.
- Quy tắc payload schema và consumer compatibility.
- Quyền pattern subscription: một `PSUBSCRIBE app:prod:*` quá rộng có thể nhận dữ liệu ngoài phạm vi service.

Tên channel **không phải một ranh giới an toàn tự đủ**. Phải quản lý Redis ACL (bao gồm quyền truy cập channel khi bản phân phối hỗ trợ), network segmentation và authorization khi người dùng cuối yêu cầu dữ liệu. Không để API public nhận trực tiếp tên channel do người dùng nhập rồi subscribe tùy ý.

### 14.3. ACL và kênh được phép

Redis có cơ chế ACL cho command và, ở các phiên bản hỗ trợ, giới hạn channel pattern cho Pub/Sub. Các chỉ thị như `&pattern` có thể liên quan đến quyền channel trong cú pháp ACL.

Thay vì cấp quyền subscribe `*` cho toàn bộ service, nên cấp quyền tới những namespace cần thiết. Tuy nhiên, cách biểu diễn và hành vi ACL khác nhau theo Redis version, nên **kiểm thử thực tế** với đúng user, lệnh `SUBSCRIBE`/`PSUBSCRIBE`/`PUBLISH`/`SSUBSCRIBE` và tập channel.

Lỗi `NOPERM` khi subscribe thường cần xử lý cấu hình quyền; **retry mỗi 100 ms** không thể tự sửa credential hoặc ACL.

### 14.4. Bảo mật khi reconnect

Không ghi password, Redis URL chứa credential hoặc raw message nhạy cảm vào log reconnect. TLS certificate/hostname phải được xác minh; khi chứng chỉ hết hạn, cần alert cấu hình và sửa chứng chỉ, không tắt TLS để reconnect nhanh.

Không dùng Redis Pub/Sub làm đường truyền dữ liệu nhạy cảm tới mọi subscriber; đặc tính fan-out có thể tạo rủi ro lộ dữ liệu nếu subscription/ACL không được quản trị.

## 15. Khi nào phải chuyển sang Streams hoặc broker bền vững?

### 15.1. Checklist lựa chọn

| Use case | Pub/Sub có đủ? | Vì sao |
|---|---|---|
| Hiển thị “đang online” có heartbeat/TTL tái dựng | Thường đủ | State có thể refresh |
| Live UI notification không bắt buộc | Thường đủ | Mất một sự kiện có thể chấp nhận |
| Báo cache invalidation với TTL và periodic reconciliation | Có thể đủ | Stale state được giới hạn bằng TTL/resync |
| Cập nhật trạng thái bắt buộc từng bước | Thường **không** | Offline làm mất event |
| Cấp chứng chỉ đúng một lần cho mỗi hoàn thành | **Không** | Cần durable work queue/idempotency |
| Gửi email phải retry nếu worker crash | **Không** | Không có ACK/pending |
| Payment, audit trail hoặc ledger | **Không** | Cần nguồn dữ liệu và transaction có thẩm quyền |
| Nhiều worker cần chia nhau xử lý mỗi task | **Không** | Pub/Sub broadcast cho các subscriber, không cân bằng công việc |
| Nhiều consumer muốn tự replay lịch sử | **Không** | Không giữ message history |

### 15.2. Sử dụng Redis Streams có consumer group

Ở một pipeline cần xử lý có thể khôi phục:

~~~text
Producer:
  XADD app:events:lessons * type COURSE_COMPLETED lessonId redis101 userId u42

Workers:
  XREADGROUP GROUP lesson-workers worker-1 COUNT 10 BLOCK 5000
    STREAMS app:events:lessons >

Sau xử lý nghiệp vụ thành công:
  XACK app:events:lessons lesson-workers <entry-id>
~~~

Các dòng trên là **mẫu quy trình**, không phải câu lệnh có thể copy-paste nguyên văn đầy đủ. Consumer group cần được tạo bằng `XGROUP CREATE` (nếu chưa có), và `XREADGROUP` phải dùng ID/cursor phù hợp. Pending entries, retry/reclaim (ví dụ `XAUTOCLAIM`), stream trimming và retention cần thiết kế riêng.

Streams cung cấp history trong phạm vi được giữ lại, nhưng **không đảm bảo tự động exactly-once với database/email**. Cần quản lý idempotency, acknowledgements và nguồn giao dịch.

### 15.3. Kết hợp durable log và Pub/Sub cho thông báo nhanh

Một mô hình phù hợp với nhiều hệ thống:

~~~mermaid
flowchart LR
    P["Producer"] --> D[("Durable store / Redis Stream")]
    D --> C["Consumer worker có retry + checkpoint"]
    P --> R[("Redis Pub/Sub: tín hiệu nhanh")]
    R --> U["UI/WebSocket subscribers"]
    U -->|"Reconnect: refresh snapshot"| D
~~~

Ở đây Pub/Sub chỉ dùng để **đánh thức/đẩy nhanh cập nhật**, còn nguồn dữ liệu/stream lưu sự kiện hoặc state mà client có thể đọc lại. Cần thiết kế việc ghi dữ liệu và phát thông báo sao cho ứng dụng không nhầm “đã PUBLISH” với “đã commit transaction”.

Một biến thể là chỉ phát một thông điệp `resourceId,revision` sau khi database transaction hoàn tất; subscriber luôn đọc state từ database. Nếu việc phát thông báo có thể mất và cần chắc chắn phát, cân nhắc transactional outbox hoặc một cơ chế đồng bộ durable.

## 16. Kịch bản kiểm thử lỗi theo vòng đời kết nối

Không chủ động ngắt Redis production. Mỗi tình huống dưới đây nên thực hiện trong **lab/staging riêng** với metric rõ ràng.

### 16.1. Subscriber online bình thường

1. Mở Terminal A, chạy `SUBSCRIBE app:lab:lessons:updates`.
2. Xác minh ACK.
3. Mở Terminal B, chạy `PUBLISH` hai lần.
4. Xác nhận A nhận hai message.
5. Kiểm tra `PUBSUB NUMSUB` trên server phù hợp.

**PASS:** connection healthy và subscription ACK được quan sát; không suy ra business handler đã xử lý từ `PUBLISH` recipient count.

### 16.2. Subscriber offline lúc publish

1. Đóng Terminal A hoặc unsubscribe.
2. Terminal B phát message `offline-event`.
3. Mở lại Terminal A và subscribe.
4. B phát `online-event`.

**Kỳ vọng:** A **không thấy lại** `offline-event` tự động; A có thể thấy `online-event`. Đây là semantics Pub/Sub, không phải lỗi Redis.

### 16.3. Redis restart hoặc failover ở lab

1. Chạy một subscriber Java với vòng reconnect và metrics.
2. Xác nhận trạng thái ACTIVE và ACK.
3. Restart Redis lab hoặc failover topology lab theo quy trình.
4. Quan sát DISCONNECTED/BACKOFF/CONNECTING/SUBSCRIBING.
5. Đợi ACK sau khi server trở lại.
6. So sánh state với nguồn dữ liệu và chạy reconcile.
7. Kiểm tra số lần retry, jitter, latency phục hồi và message bị mất.

**PASS:** service tự tái đăng ký và state cuối phù hợp với chính sách sau resync. Không đặt tiêu chí PASS là “mọi notification trong lúc mất kết nối đã được replay” vì Pub/Sub không thể đáp ứng.

### 16.4. Publisher nhanh hơn consumer

1. Chỉ ở lab, tạo producer phát message theo burst có giới hạn.
2. Cho subscriber xử lý callback chậm có chủ đích.
3. Quan sát Java queue depth, Redis output buffer và thời gian callback.
4. Kiểm tra server có disconnect slow subscriber hay không theo cấu hình.
5. Thay bằng bounded queue và kiểm tra chính sách overflow/resync.

**PASS:** không gây hết RAM; hệ thống ghi nhận degradation và có cơ chế phục hồi. Với event phải xử lý đủ, phải đổi sang durable queue/Stream.

### 16.5. Dynamic subscriptions và cleanup

1. Đăng ký channel A/B, nhận ACK.
2. Thay desired subscriptions thành A/C.
3. Bỏ B, đăng ký C và xác nhận ACK.
4. Mô phỏng reconnect; kiểm tra chỉ A/C được đăng ký lại.
5. Dừng service, hủy retry và đóng connection sạch.

**PASS:** desired state và acknowledged state khớp; không để lại kết nối/worker chạy sau shutdown.

### 16.6. Cluster và sharded Pub/Sub

1. Dựng Redis Cluster lab có hỗ trợ `SSUBSCRIBE`/`SPUBLISH`.
2. Chọn shard channel có hash tag rõ ràng.
3. Subscribe và publish qua client hiểu topology.
4. Thử failover/resharding theo quy trình lab.
5. Quan sát việc client refresh slot routing và ACK lại.
6. Đối chiếu việc không tự replay message phát trong lúc mất connection.

**PASS:** client phục hồi subscription trên shard hợp lệ, không nhầm global và sharded Pub/Sub.

## 17. Triệu chứng thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra/khắc phục |
|---|---|---|
| Subscriber không nhận gì dù Redis PING OK | Chưa SUBSCRIBE, ACK thiếu, sai channel, ACL | Kiểm tra subscription ACK/desired set và channel name |
| Subscriber nhận được lúc start nhưng ngừng sau deploy | Connection cũ mất, không có reconnect loop | Quản lý state và resubscribe sau khi tạo connection mới |
| Reconnect liên tục sau mỗi vài giây | Idle timeout, network, output buffer hoặc lỗi ACL | Xem lỗi kết nối, buffer, TLS, retry metrics |
| Message phát trong downtime không đến | Pub/Sub không replay | Reconcile snapshot hoặc dùng Streams |
| PUBLISH trả 1 nhưng UI không đổi | Có recipient, không có xử lý được xác nhận | Check callback, queue, handler error, state |
| Nhận một message hai lần | Channel và pattern overlap, nhiều connection, producer retry | Xem subscriptions và event ID/dedupe |
| Callback exception làm subscriber chết | Không bao lỗi handler | Try/catch, metrics, resync, restart connection |
| Queue ngày càng tăng | Worker chậm hơn message rate | Bounded queue, scale, coalesce hoặc durable queue |
| Pod restart storm sau Redis failover | Không có exponential backoff/jitter | Thêm retry policy và startup/readiness thích hợp |
| Không subscribe được sau ACL change | `NOPERM` do quyền channel | Cập nhật policy, không tăng retry rate |
| Subscriber im lặng nhưng không có lỗi socket | Half-open connection / channel ít traffic | Heartbeat, phân biệt idle hợp lệ với network failure |
| Redis memory tăng mạnh khi Pub/Sub burst | Output buffer tích tụ vì subscriber chậm | Client metrics, giới hạn buffer, xử lý nhanh |
| Cache stale sau reconnect | Đã bỏ lỡ invalidation event | Snapshot/revision + periodic resync |
| Redis Cluster đổi node, một số channel không nhận | Topology/slot route cũ | Redis Cluster-aware client, đăng ký lại |
| SPUBLISH không tới SUBSCRIBE | Trộn global và shard Pub/Sub | Dùng cặp `SPUBLISH/SSUBSCRIBE` hoặc `PUBLISH/SUBSCRIBE` |
| PUBSUB NUMSUB báo 0 dù có PSUBSCRIBE | NUMSUB không đếm pattern như direct subscriber | Kiểm tra pattern subscriptions |
| Hai service dùng SELECT DB khác nhau vẫn nhận cùng channel | Channel không phân tách theo logical Redis DB | Namespace channel + ACL/tenant |
| Shutdown treo ở subscribe() | Blocking call chưa được unsubscribe/close | Chủ động đóng connection, join thread có timeout |

## 18. Bài thực hành

**Môi trường:** Redis local/staging, các channel `app:lab:...`. Dùng hai terminal cho publisher/subscriber; không ngắt Redis production hoặc thay cấu hình ACL/server chung.

### Bài 1 — Subscription ACK và message đến sau đăng ký

~~~redis
SUBSCRIBE app:lab:lessons:updates
~~~

Trong terminal khác:

~~~redis
PUBLISH app:lab:lessons:updates "lesson-101:published"
~~~

**Yêu cầu:** mô tả phản hồi subscribe và message, giải thích vì sao Terminal A phải duy trì kết nối để tiếp tục nhận.

### Bài 2 — Message thất lạc trong lúc offline

Đóng Terminal A, phát `offline-event`, sau đó subscribe lại và phát `online-event`.

**Yêu cầu:** xác định message nào được nhận, vì sao không có replay và giải pháp thay thế nếu offline-event không được phép mất.

### Bài 3 — Subscribe chồng với pattern

~~~redis
SUBSCRIBE app:lab:lessons:updates
PSUBSCRIBE app:lab:lessons:*
~~~

Phát một message tới channel updates.

**Yêu cầu:** lý giải tại sao nhận message theo hai loại subscription có thể tạo callback trùng; đề xuất cách tránh overlapping hoặc dedupe bằng event ID.

### Bài 4 — Reconnect với backoff

Dùng Jedis subscriber demo, bổ sung supervisor để chạy trong một dedicated thread và quản lý thời gian retry. Mô phỏng Redis lab tạm dừng/ngắt kết nối.

**Yêu cầu:** ghi timeline `DISCONNECTED→CONNECTING→SUBSCRIBING→ACTIVE`, số retry, tổng thời gian offline và cách tránh retry storm.

### Bài 5 — Half-open và idle channel

Tạo một channel có rất ít sự kiện. Sau 10 phút không có message, xem connection có thực sự bị lỗi hay không.

**Yêu cầu:** phân biệt dấu hiệu idle hợp lệ với mất kết nối; đề xuất heartbeat và timeout phù hợp client/version.

### Bài 6 — Bounded queue và callback exception

Cho callback parse một message lỗi định dạng và nhận burst nhiều message. Đo queue capacity, handler error count và callback latency.

**Yêu cầu:** lý giải vì sao không nên chạy việc blocking trong Redis subscriber callback; nêu overflow strategy và các trường hợp phải chuyển sang Streams.

### Bài 7 — Snapshot/revision sau reconnect

Subscriber đang giữ revision 40. Khi offline, state tăng lên revision 42; Pub/Sub chỉ có event trong khoảng đó và không replay sau reconnect.

**Yêu cầu:** thiết kế quy trình subscribe/ACK → buffer → snapshot v42 → bỏ hoặc áp dụng event theo revision; giải thích vì sao còn cần periodic reconciliation.

### Bài 8 — Redis Cluster và sharded Pub/Sub

Khi có Redis Cluster lab hỗ trợ, dùng `SSUBSCRIBE`/`SPUBLISH` trên shard channel, thử thay đổi node.

**Yêu cầu:** giải thích định tuyến theo hash slot, sự khác nhau giữa global/sharded Pub/Sub và vì sao sharded mode vẫn không có ACK/replay.

### Bài 9 — Chọn kiến trúc

Phân loại ba loại event: “user online”, “cache invalidated”, “send certificate exactly once”.

**Yêu cầu:** chọn Pub/Sub, Pub/Sub + state reconciliation, hoặc Stream/broker durable; nêu rõ điều kiện mất message, idempotency và nguồn dữ liệu có thẩm quyền.

### Bài 10 — Checklist triển khai Java

Thiết kế `SubscriptionManager` với cấu hình channel, generation, desired/ACK set, retry policy, bounded queue, metrics, shutdown và readiness.

**Yêu cầu:** giải thích connection nào dùng để subscribe, connection nào dùng cho command thường, cách ngừng blocking subscribe khi shutdown và cách kiểm thử failover.

## 19. Câu hỏi tự kiểm tra

1. Subscription Redis Pub/Sub gắn với một Redis key hay một connection?
2. Subscriber kết nối lại có tự nhận message phát lúc offline không?
3. Tại sao `PUBLISH` trả số dương không chứng minh handler hoàn tất?
4. Vì sao Pub/Sub không thay thế một durable work queue khi cần ACK?
5. Tại sao kết nối TCP thành công chưa đủ để báo subscription ready?
6. `onSubscribe`/subscribe ACK có tác dụng gì trong state machine?
7. Khi Redis failover, tại sao subscriber phải đăng ký lại trên connection mới?
8. Exponential backoff + jitter giảm retry storm ra sao?
9. Tại sao không nên reset retry counter ngay sau một kết nối sống vài mili giây?
10. Desired subscriptions khác acknowledged subscriptions như thế nào?
11. Tại sao dynamic subscriptions cần version hoặc reconcile desired set?
12. Một callback chậm có thể khiến Redis cắt connection bằng cơ chế gì?
13. Tại sao callback nên tránh thao tác HTTP/database blocking?
14. Redis Pub/Sub at-most-once có loại trừ mọi duplicate ở ứng dụng không?
15. `SUBSCRIBE` và `PSUBSCRIBE` đồng thời có thể gây tác động gì?
16. Channel có TTL hoặc tách theo `SELECT` logical Redis database không?
17. Vì sao không có message trong 5 phút chưa phải dấu hiệu connection lỗi?
18. Sự khác nhau giữa liveness và readiness khi Redis đang failover?
19. Vì sao `PUBSUB NUMSUB` không phải số message đã được xử lý?
20. `SSUBSCRIBE`/`SPUBLISH` khác gì với Pub/Sub thông thường trong Cluster?
21. Sharded Pub/Sub có giúp replay message khi subscriber offline không?
22. Tại sao phải dùng cùng model/nguồn state có revision khi reconciliation?
23. Vì sao đọc snapshot trước rồi mới subscribe có thể tạo race?
24. Khi một event bị miss và không có event sau đó, làm thế nào phát hiện stale state?
25. Use case nào phù hợp hơn với Redis Streams và consumer group?
26. Vì sao consumer group có ACK vẫn cần idempotency ở nghiệp vụ?
27. Lỗi `NOPERM` khi subscribe có nên được retry liên tục không?
28. Thao tác shutdown nào cần làm để luồng Jedis subscribe() không treo?
29. Redis Cluster topology đổi ảnh hưởng gì tới sharded channel subscription?
30. Khi nào nên coalesce thông báo, khi nào không được bỏ một event nào?

## 20. Tóm tắt và checklist ứng dụng production

| Điều cần bảo đảm | Cách thực hiện |
|---|---|
| Chỉ một chủ sở hữu connection subscription | Dedicated subscriber manager/thread |
| Kết nối hỏng không làm service im lặng mãi | Detect EOF/exception/heartbeat và reconnect |
| Không tạo retry storm | Exponential backoff + jitter + giới hạn và reset hợp lý |
| Không “connected” khi chưa đăng ký đủ | Chờ subscribe ACK của desired channels |
| Đăng ký lại sau reconnect | Reapply toàn bộ desired channel/pattern/shard channel |
| Không lẫn connection subscriber với command pool | Dedicated connection và pool riêng |
| Callback xử lý nhanh | Validate, enqueue bounded, worker riêng |
| Không mất state vì bỏ lỡ notification | Snapshot + revision + periodic reconciliation |
| Không hứa replay/ACK không tồn tại | Dùng Streams/broker durable nếu từng event quan trọng |
| Chống duplicate ở tầng nghiệp vụ | Event ID, idempotency, tránh overlapping subscriptions |
| Cluster/failover hoạt động | Client đúng topology, resubscribe và smoke test |
| Bảo mật tenant/channel | ACL channel, namespace, authorization, TLS |
| Vận hành có số đo | Reconnect count, ACK readiness, queue overflow, revision lag |
| Shutdown sạch | Ngừng retry, unsubscribe/close, join thread có timeout |

**Ghi nhớ:** Redis Pub/Sub hoạt động theo **subscription của một kết nối đang sống**; khi connection mất, đăng ký cũng mất và thông điệp phát trong thời gian offline **không được replay**. Reconnect phải tạo connection hợp lệ, resubscribe và chờ ACK, với backoff/jitter để tránh quá tải. Đối với state có thể tái dựng, dùng snapshot/revision và reconciliation để sửa khoảng trống; đối với công việc không được bỏ sót, dùng Redis Streams hoặc durable broker phù hợp. Không nhầm một subscriber ACTIVE với dữ liệu đã đồng bộ, hay một `PUBLISH` thành công với xác nhận xử lý nghiệp vụ.
