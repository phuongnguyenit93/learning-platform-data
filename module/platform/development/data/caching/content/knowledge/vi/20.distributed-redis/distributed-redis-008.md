# Client-side caching và theo dõi vô hiệu hóa khóa

## 1. Bài toán: Redis nhanh, nhưng mỗi L1 miss vẫn là một chuyến đi mạng

Trong chương **Redis phân tán** của module **DATA_CACHING**, giả sử hệ thống có 12 pod Spring Boot cùng dùng Redis để cache dữ liệu catalog. Mỗi API request cần tra một vài key. Redis phản hồi nhanh, nhưng khi request rate cao, chi phí round trip, network, parse/deserialize và số lần Redis xử lý `GET` vẫn đáng kể.

Một giải pháp là **client-side caching**: giữ bản sao của kết quả Redis trong bộ nhớ JVM, chẳng hạn **Caffeine L1**, để request sau của cùng pod không phải gửi `GET`. Vấn đề mới: nếu một writer sửa hoặc xóa Redis key, **làm thế nào những pod đang giữ bản sao biết key ấy đã thay đổi?**

Redis có cơ chế **server-assisted client-side caching** dùng lệnh `CLIENT TRACKING`: Redis có thể nhớ những key mà một client đã đọc hoặc phát thông báo theo tiền tố và gửi **invalidation messages** khi key có thay đổi liên quan. Client nhận tín hiệu rồi **xóa/đánh dấu không hợp lệ bản sao local**. Cách này giảm Redis reads lặp lại mà không phải tự gửi một domain event riêng cho từng thay đổi *được Redis quan sát*.

Tuy vậy, tracking không biến Redis cache thành một database có nhất quán mạnh, không thay thế nguồn chân lý và **không bảo đảm pod offline nhận lại những invalidation đã mất**. Bài học tập trung vào việc chọn và vận hành cơ chế này một cách có trách nhiệm.

### 1.1. Hai mục tiêu cần giữ cùng lúc

1. **Hiệu năng:** tăng tỷ lệ L1 hit, giảm `GET` tới Redis, giảm network bytes và CPU ở Redis.
2. **Tính đúng đắn:** sau khi Redis key thay đổi, client không giữ bản cũ quá mức được phép; khi mất kết nối hoặc bỏ lỡ event phải có cơ chế phục hồi.

Mục tiêu DATA_CACHING rộng hơn còn bao gồm TTL, eviction, stampede, cache key, invalidation, consistency, Spring Cache, Caffeine, Redis và đo lường. Ở bài này, câu hỏi trọng tâm là **Redis thông báo cho local cache biết một key đã thay đổi bằng cách nào, và khách hàng cần làm gì để không dùng thông báo sai phạm vi?**

### 1.2. Bạn sẽ làm được gì sau bài học?

- Phân biệt **Redis client-side tracking**, Redis Pub/Sub do ứng dụng tự phát và **keyspace notifications**.
- Giải thích chế độ tracking mặc định theo key đã đọc, `BCAST/PREFIX`, `OPTIN/OPTOUT`, `NOLOOP` và `REDIRECT`.
- Phân biệt **RESP3 push invalidation** với cách chuyển invalidation tới connection riêng khi client dùng RESP2.
- Tạo thử nghiệm hai client Redis: đọc, cập nhật và quan sát tín hiệu invalidation.
- Thiết kế adapter **Caffeine L1 + Redis L2** với canonical key, TTL/freshness, state của connection, epoch chống stale-fill và clear khi không thể tin các event.
- Phân tích giới hạn của tracking với **nhiều pod, pooling, reconnect, eviction, Redis Cluster, failover**.
- Đo được lợi ích và chi phí bằng hit rate, notification lag, invalidation rate, tracking state, DB QPS và p95/p99.

## 2. Phạm vi: ai biết bản sao nằm ở đâu?

~~~mermaid
flowchart TD
    U["Người dùng / load balancer"] --> A["Pod A: Caffeine L1"]
    U --> B["Pod B: Caffeine L1"]
    U --> C["Pod C: Caffeine L1"]
    A --> R["Redis L2 / primary"]
    B --> R
    C --> R
    W["Writer hoặc consumer"] --> R
    W --> D["Database: source of truth"]
    R -.->|invalidation: key K| A
    R -.->|invalidation: key K| B
    R -.->|invalidation: key K| C
~~~

Sơ đồ là **mô hình khái niệm**; trong **tracking theo key** Redis chỉ gửi thông báo đến những client/connection đủ điều kiện, không nhất thiết mọi pod. Với **broadcast** phạm vi gửi có thể là các kết nối đăng ký tiền tố, không phụ thuộc pod có vừa đọc key hay chưa. Redis trong cluster còn có nhiều nodes/shards, không phải một máy duy nhất.

### 2.1. Caffeine L1 không phải Redis

Nếu pod A đã cache `product:P123` ở heap, request sau tới pod A có thể trả ngay mà không gọi Redis. Pod B giữ một Caffeine object khác. Redis server **không nhìn thấy** L1 hit vì không có `GET` qua network, trừ khi chính client có cơ chế xác nhận/synchronization khác.

Khi pod A **đọc Redis** qua connection có tracking, server có thể ghi nhớ dependency của key đối với client/connection đó. Khi key được viết lại hoặc vô hiệu hóa, Redis phát invalidation cho dependency đủ điều kiện. **Client phải thực sự consume tín hiệu và invalidate Caffeine**; bật tracking trên Redis không tự xóa object Java.

### 2.2. Cái Redis biết và cái Redis không biết

| Redis có thể biết thông qua tracking | Redis không thể tự suy ra |
| --- | --- |
| Một connection có tracking đã đọc key được giám sát | Một request đang giữ reference đến snapshot Java từ trước |
| Một Redis key đã thay đổi trong Redis | PostgreSQL vừa commit nhưng Redis chưa được invalidate |
| Một prefix được đăng ký với `BCAST PREFIX` | Business revision/freshUntil của payload là bao nhiêu |
| Connection nào cần nhận thông báo theo chế độ tracking | Một JVM khác có cache cùng entity với key được canonicalize khác |
| Một kết nối bị ngắt và tracking state tương ứng thay đổi | Pod đã xử lý xong tất cả push hay chưa khi mạng có sự cố |

**Nguyên tắc:** server-assisted tracking giữ L1 phù hợp hơn với *trạng thái Redis*, không bảo đảm L1/Redis luôn phù hợp với **database**. DB commit, outbox, event invalidation và revision/freshness guard vẫn là thiết kế độc lập.

## 3. Cách Redis server-assisted client-side caching hoạt động

Vòng đời thông thường:

1. Client thiết lập Redis connection tương thích và bật tracking.
2. Client đọc key `K` từ Redis. Tùy mode, Redis ghi lại key đã được đọc hoặc áp dụng broadcast prefix.
3. Ứng dụng lưu value vào local cache có giới hạn dung lượng và TTL.
4. Một client khác `SET`, `DEL` hoặc có thao tác làm thay đổi key `K`.
5. Redis tạo **invalidation notification** cho các client có quyền nhận theo tracking mode.
6. Client nhận thông báo, chuẩn hóa key và xóa/đánh dấu invalid local entry.
7. Request kế tiếp miss L1, đọc lại Redis (hoặc source nếu Redis miss).

~~~mermaid
sequenceDiagram
    participant A as Pod A Caffeine + tracked connection
    participant R as Redis
    participant W as Writer
    A->>R: CLIENT TRACKING ON
    A->>R: GET catalog:v4:t:42:p:P123
    R-->>A: Snapshot revision 20
    Note over A: Lưu bản sao vào Caffeine
    W->>R: SET catalog:v4:t:42:p:P123 revision 21
    R-->>W: OK
    R-->>A: PUSH invalidate key P123
    Note over A: Xóa local entry hoặc đánh dấu không hợp lệ
    A->>R: GET key ở lượt đọc kế tiếp
    R-->>A: Snapshot revision 21
~~~

### 3.1. Invalidate thay vì gửi value mới

Thông điệp tracking **không phải bản cập nhật product snapshot đầy đủ**: ý nghĩa chính là “không tiếp tục tin bản local của Redis key này”. Thay vì nhận value mới vào JVM ngay lập tức, application thường `cache.invalidate(K)` để lần đọc sau nạp lại.

Đây là thiết kế **invalidation-based coherence**: nó tiết kiệm chi phí broadcast payload nhưng gây cache miss sau invalidation. Với hot key có nhiều pod, cùng lúc miss có thể gây **refresh burst**; hãy dùng Caffeine single-flight, giới hạn nguồn và Redis L2.

### 3.2. Đừng gọi tracking là cache coherence tuyệt đối

Một signal có thể bị chậm trong mạng, connection bị đóng hoặc event loop client chưa áp dụng invalidation. Redis không tạo transaction nguyên tử bao trùm **Redis write + Java heap của 12 pod + database commit**.

Vì thế mọi thiết kế cần hợp đồng rõ: **được phép stale bao lâu? Khi nào phải kiểm source? Khi push stream đáng ngờ thì làm gì?** Nếu yêu cầu “sau DB commit mọi request phải thấy version mới nhất”, chỉ bật client tracking và hy vọng notification nhanh là chưa đủ.

## 4. Chế độ mặc định: theo dõi các key client thực sự đọc

Redis cung cấp lệnh:

~~~redis
CLIENT TRACKING ON
CLIENT TRACKINGINFO
~~~

Trong chế độ theo dõi thông thường không `BCAST`, Redis duy trì metadata liên quan tới những key client đã đọc trên connection có tracking. Khi một key liên quan thay đổi, client có thể được thông báo để invalidating local copy.

~~~text
Pod A GET product:P123  -> tracked product:P123
Pod A GET product:P124  -> tracked product:P124
Pod B GET product:P125  -> tracked product:P125

Writer SET product:P123
→ Pod A đủ điều kiện nhận invalidation product:P123.
→ Pod B không nhất thiết được gửi signal, vì chưa đọc P123.
~~~

### 4.1. Vì sao chế độ theo key hữu ích?

- Thông báo đến client có khả năng đang giữ bản copy của key đó, thay vì gửi mọi lần thay đổi tới mọi pod.
- Tốt khi working set đọc của mỗi client **nhỏ hơn rất nhiều** toàn namespace.
- Không cần application tự gửi `PUBLISH` trên mọi write để Redis biết đã có thay đổi **trên chính Redis key**.

### 4.2. Đổi lại: metadata và giới hạn tracking table

Redis phải quản lý trạng thái quan hệ key–client/connection; khi số client lớn và tập keys đọc lớn, chi phí **server-side tracking metadata** tăng. Server có thể giới hạn state/tracking table theo cấu hình và sinh invalidation cần thiết khi không tiếp tục theo dõi một key; ứng dụng không được giả định tracking table vô hạn.

Đo số connections có tracking, key cardinality, server memory, invalidation rate và Redis CPU. Nếu mỗi pod đọc gần như mọi key trong namespace cực lớn, cần cân nhắc `BCAST PREFIX` và cơ chế local cache invalidation theo prefix, nhưng broadcast có chi phí fanout riêng.

### 4.3. L1 hit không làm Redis tự thấy một lần truy cập mới

~~~text
Pod A vừa GET Redis K và nạp L1.
100.000 lượt đọc tiếp theo hit Caffeine L1.
Redis không nhận 100.000 GET này.
~~~

Tracking được thiết kế để các Redis reads ban đầu giúp server biết dependency. **Đừng đo số key được tracking rồi suy ra Caffeine hit rate**; chúng là hai loại metadata khác nhau. Nếu local cache evict K, Redis có thể vẫn có tracking state tùy thời điểm; nếu Redis loại dependency, lần đọc mới qua tracked connection có thể thiết lập lại.

## 5. RESP3 push và RESP2 redirect: chọn đúng connection model

Redis hỗ trợ **RESP3** để gửi những thông báo server-initiated dưới dạng **push** trên connection của client. Với server-assisted caching, điều đó cho phép một client đọc Redis và tiếp nhận invalidation khi connection hoạt động và driver hỗ trợ.

### 5.1. RESP3: push invalidation trên tracked connection

Một luồng khái niệm:

~~~text
CLIENT (RESP3 connection A): CLIENT TRACKING ON
CLIENT (RESP3 connection A): GET K
REDIS -> A: value for K

WRITER (connection B): SET K updated
REDIS -> A: invalidate, [K] (push)
APPLICATION: local.invalidate(K)
~~~

Push frames không phải các kết quả GET thông thường; driver phải **phân luồng push notification và response** đúng. Không viết ứng dụng tự coi bất kỳ frame Redis nào là response cho lệnh trước đó.

### 5.2. RESP2: gửi thông báo đến connection nhận riêng

Khi client dùng RESP2 hoặc một setup đòi listener riêng, Redis hỗ trợ **redirect invalidations** qua tùy chọn `REDIRECT`. Luồng khái niệm:

~~~text
Connection L: kết nối nhận invalidations / Pub/Sub listener.
Connection L: CLIENT ID -> listenerClientId

Connection R: thực hiện Redis reads.
Connection R: CLIENT TRACKING ON REDIRECT listenerClientId
Connection R: GET K -> tracking dependency cho K

Writer: SET K updated
Redis -> Connection L: invalidate K
App listener: evict K khỏi Caffeine local.
~~~

Với RESP2, client phải tuân thủ protocol nhận message và cơ chế channel/connection được Redis hỗ trợ. Một **connection dùng làm listener** không thể đồng thời được xử lý như connection command bình thường nếu đang ở trạng thái subscription tương ứng.

### 5.3. Các lưu ý khi thiết kế reader/listener

- Listener phải được **duy trì sống**, tự reconnect và được health check; `REDIRECT` dùng ID của connection thực tế, ID cũ không còn hợp lệ sau reconnect.
- Nếu reader dùng **connection pool**, mỗi connection dùng để đọc có thể cần tracking/configuration riêng. Đừng bật tracking trên một connection rồi giả định mọi connection trong pool đã được tracking.
- Nếu connection được recreate sau failover, **phải re-enable tracking, re-establish redirect/subscription và xử lý L1 không còn đáng tin**, không chỉ reconnect TCP.
- Việc `CLIENT TRACKING ON` được Redis chấp nhận không chứng minh Java listener đang lắng nghe và áp dụng events.
- Thư viện Redis client có thể cung cấp abstraction đã xử lý các chi tiết này; kiểm chính xác version Redis, RESP mode, driver API và deployment trước khi tự viết adapter.

## 6. Thực hành với redis-cli: thấy invalidation khi một key đổi

Trong **Redis local/test**, mở hai terminal. Với client hỗ trợ RESP3, ví dụ dùng `redis-cli -3` (kiểm tra option ở bản redis-cli đang chạy).

**Terminal A — tracked reader:**

~~~text
redis-cli -3
127.0.0.1:6379> CLIENT TRACKING ON
OK
127.0.0.1:6379> GET lab:tracking:v1:P123
(nil)
~~~

**Terminal B — writer:**

~~~text
redis-cli
127.0.0.1:6379> SET lab:tracking:v1:P123 "revision-21" EX 60
OK
~~~

Quan sát trên terminal A: Redis client/terminal hỗ trợ RESP3 push có thể hiển thị thông báo **invalidate** cho `lab:tracking:v1:P123` theo chế độ tracking và trạng thái connection. Cần lưu ý lần `GET` trả nil cũng có thể tạo dependency theo semantics tracking, và một client CLI không tự tạo object Caffeine để xóa.

Làm tiếp:

~~~redis
GET lab:tracking:v1:P123
CLIENT TRACKINGINFO
CLIENT TRACKING OFF
~~~

Thử viết lại/xóa key từ terminal B và so sánh. **Chỉ dùng namespace thử nghiệm**, không chạy `FLUSHDB` hoặc `KEYS *` trên hệ có dữ liệu thật. Lệnh thực hành nhằm hiểu giao thức, **không phải mã Java production**.

### 6.1. Những điều phải ghi lại khi thử nghiệm

1. A đã bật tracking trên **đúng connection thực hiện GET** chưa?
2. B có thực sự thay key không? Key có đúng cùng bytes/namespace không?
3. A đang dùng RESP3 push hay RESP2 redirect? Có listener không?
4. Nếu A bị disconnect 5 giây, sau reconnect có nhận lại event trong 5 giây ấy không?
5. Nếu A không đọc key dưới tracking, mặc định Redis có gửi invalidation cho key đó không?
6. Nếu bật `NOLOOP`, thay đổi do chính connection A ghi có còn tạo self-invalidation không?

Đây là các câu hỏi kiểm thử giao thức quan trọng hơn việc chỉ thấy Redis trả `OK` cho `CLIENT TRACKING ON`.

## 7. BCAST và PREFIX: Redis không cần nhớ từng key đã đọc

`BCAST` (*broadcast*) là một chế độ khác: Redis có thể gửi invalidation cho các keys thuộc phạm vi mà client đăng ký, **không cần server lưu dependency của từng GET cụ thể cho client ấy**. `PREFIX` giúp thu hẹp phạm vi theo tiền tố.

~~~redis
CLIENT TRACKING ON BCAST PREFIX catalog:v4:
CLIENT TRACKINGINFO
~~~

Khi writer sửa `catalog:v4:tenant:42:product:P123`, client BCAST có prefix phù hợp có thể được thông báo **ngay cả khi nó chưa từng GET P123**. Nếu writer sửa `session:v2:user:U77`, client theo prefix `catalog:v4:` không nên xem đó là key thuộc cache region của mình.

### 7.1. Tracking theo key so với broadcast

| Tiêu chí | Tracking mặc định theo key | `BCAST PREFIX` |
| --- | --- | --- |
| Redis cần nhớ những key đã đọc? | Có metadata dependency | Không phải duy trì cùng kiểu metadata key–client cho từng GET |
| Client nhận thông báo cho key chưa từng đọc? | Thông thường không | Có thể, nếu key trùng prefix |
| Fanout khi namespace có rất nhiều writes | Chủ yếu tới clients đã đọc key | Có thể gửi nhiều event không liên quan tới local cache |
| Phù hợp | Mỗi client đọc tập keys tương đối hẹp | Prefix rõ, tập key được đọc rất lớn hoặc muốn giảm tracking-table overhead |
| Nguy cơ | Server tracking state lớn và phải quản lý | Network/event-loop/CPU fanout, nhiều invalidation không cần thiết |
| Ứng dụng xử lý | Evict local entry theo key | Evict nếu local có key; không cần tạo entry khi nhận event |

### 7.2. PREFIX là prefix của **Redis key bytes**, không phải biểu thức wildcard

Ví dụ:

~~~redis
CLIENT TRACKING ON BCAST PREFIX catalog:v4:tenant:42:
~~~

Tiền tố này không mang ý nghĩa SQL `LIKE`, regex hay toàn bộ glob pattern. Không suy `catalog:v4:tenant:42:*` là glob chỉ vì có dấu `*`; nếu thêm literal `*` vào prefix, ý nghĩa có thể không giống dự định. Cần tạo key naming conventions để prefix là **đoạn đầu ổn định** của namespace.

### 7.3. Đăng ký prefix nào?

Ứng dụng catalog có thể có:

~~~text
catalog:v4:tenant:42:product:...
catalog:v4:tenant:42:category:...
catalog:v4:tenant:99:product:...
auth:v2:tenant:42:...
~~~

Nếu pod chỉ phục vụ catalog tenant 42, prefix `catalog:v4:tenant:42:` có thể giảm traffic so với `catalog:`. Nhưng nếu một pod phục vụ nhiều tenant linh động, số prefix/connection subscriptions có thể tăng; cần tính vận hành và giới hạn cụ thể của Redis/client thay vì tự thêm một prefix cho từng request.

**Cảnh báo tính đúng đắn:** BCAST chỉ thông báo thay đổi được Redis thấy **trong namespace phù hợp**. Nếu writer đổi schema sang `catalog:v5:...`, clients giữ cache v4 không tự hiểu v5 đã thay v4; cần chiến lược versioned keys và release/migration.

### 7.4. Khi nào prefix quá rộng gây tác dụng ngược?

Giả sử mỗi pod giữ 10.000 hot keys nhưng cả namespace có 20 triệu keys thay đổi thường xuyên. BCAST prefix quá rộng có thể tạo hàng trăm nghìn events mỗi giây tới tất cả pods, trong khi chỉ một phần rất nhỏ trùng local entries. Khi đó:

- Redis tốn băng thông/CPU cho fanout.
- Driver event loop phải parse nhiều push frames.
- Local invalidation thread tốn CPU dù `cache.invalidate` thường không thấy key.
- Buffer bị ùn; disconnect tạo mất độ tin cậy.
- L1 hit ratio có thể suy giảm nếu một số keys thật sự bị sửa quá thường xuyên.

Hãy đo **event rate theo prefix, tỷ lệ invalidation có local entry, queue lag và network bytes**. “Giảm server tracking table” không đồng nghĩa tổng chi phí nhỏ hơn.

## 8. OPTIN và OPTOUT: không phải mọi Redis GET đều đáng track

Một Java service có thể đọc nhiều loại Redis key trên cùng một connection: catalog snapshot (muốn giữ L1) và key phiên làm việc/temporary coordination (không giữ L1). Theo dõi mọi GET có thể lãng phí server metadata và tạo invalidation không cần thiết.

Redis cung cấp các tùy chọn:

~~~redis
CLIENT TRACKING ON OPTIN
CLIENT TRACKINGINFO
~~~

hoặc:

~~~redis
CLIENT TRACKING ON OPTOUT
CLIENT TRACKINGINFO
~~~

Với `OPTIN`, tracking chỉ áp dụng cho các read được **chủ động đánh dấu cho phép** theo protocol. Với `OPTOUT`, tracking thông thường được bật, nhưng có thể **chủ động bỏ qua** những read nhất định. Để đổi behavior cho command tiếp theo theo chế độ tương ứng, Redis có lệnh `CLIENT CACHING YES|NO`.

### 8.1. OPTIN — chỉ track những GET muốn giữ local

~~~redis
CLIENT TRACKING ON OPTIN
CLIENT CACHING YES
GET catalog:v4:tenant:42:product:P123
~~~

`CLIENT CACHING YES` đặt trên **cùng connection** với tracked read; với chế độ này nó điều khiển việc tracking của lệnh đọc tiếp theo theo semantics Redis. Các read khác không được opt-in không tự trở thành dependency theo cùng mặc định đó.

Điều này đặc biệt hữu ích nếu Redis connection được dùng cho một số đường đọc **không lưu bản copy trong heap**. Nhưng một thư viện client có pool/pipelining phải bảo đảm marker nằm đúng cạnh read trên **đúng connection và không bị request khác chen vào**. Nếu không kiểm soát được mức đó, nên dùng connection/layer chuyên dụng hoặc abstraction chính thức của driver.

### 8.2. OPTOUT — track bình thường, trừ những reads được loại trừ

~~~redis
CLIENT TRACKING ON OPTOUT
CLIENT CACHING NO
GET transient:health:check
~~~

Với `OPTOUT`, marker `NO` loại trừ read theo giao thức. Nếu dùng sai connection, quên marker hoặc marker rơi vào lệnh khác, application có thể track nhầm dữ liệu không lưu local hoặc **bỏ sót invalidation của một entry đang lưu local**.

### 8.3. Không trộn mode mà không kiểm compatibility

`BCAST`, `PREFIX`, `OPTIN`, `OPTOUT` và `NOLOOP` có ràng buộc cú pháp/behavior theo Redis version. Đừng ghép các flags tùy tiện từ ví dụ riêng rồi mặc định server chấp nhận. Dùng `CLIENT TRACKINGINFO` và test protocol thực tế để xác nhận mode, prefix và redirect đang có hiệu lực.

### 8.4. Chọn mode theo ownership

| Tình huống | Hướng lựa chọn |
| --- | --- |
| Service chỉ dùng Redis cho một cache region rõ | Tracking mặc định hoặc BCAST prefix sau benchmark |
| Nhiều reads nhưng chỉ một phần tạo L1 entries | `OPTIN` hoặc connection riêng cho tracked reads |
| Phần lớn reads đều cacheable, chỉ vài lookup không giữ local | `OPTOUT` nếu client quản lý marker an toàn |
| Một pod đọc gần như mọi key, bảng tracking quá lớn | Benchmark `BCAST PREFIX` với event fanout thực tế |
| Driver có API hỗ trợ client-side cache | Ưu tiên API có semantics/lifecycle rõ, không lắp thủ công qua commands rời |

Nếu mục tiêu chỉ là một vài nghìn hot keys với Caffeine TTL ngắn, **có thể không cần server-assisted tracking**: domain event invalidation và TTL đã đủ so với chi phí phức tạp. Chọn vì có đo lường và freshness needs, không vì một flag có vẻ tối ưu.

## 9. NOLOOP: không nhận invalidation từ write của chính connection

Tùy chọn `NOLOOP` cho phép bỏ qua một số self-invalidation khi chính tracked client/connection thay đổi key.

~~~redis
CLIENT TRACKING ON NOLOOP
GET catalog:v4:tenant:42:product:P123
SET catalog:v4:tenant:42:product:P123 "revision-21" EX 90
~~~

Theo hành vi có `NOLOOP`, client không nên kỳ vọng Redis gửi invalidation cho bản thân chỉ vì **write do chính connection đang tracking thực hiện**. Có thể giảm events trùng khi ứng dụng vừa cập nhật local cache một cách chính xác, nhưng cũng có thể tạo **stale local entry** nếu write Redis và Caffeine không được phối hợp.

### 9.1. Cạm bẫy: nhận OK từ SET nhưng quên cập nhật L1

~~~text
Client A (tracked) có local K = revision 20.
Client A bật NOLOOP.
Client A SET Redis K = revision 21, nhận OK.
Client A KHÔNG gọi local.invalidate(K) / update(K).
Request tiếp tới A vẫn hit Caffeine revision 20.
~~~

**NOLOOP không đồng nghĩa “lúc nào cũng đúng vì client tự biết mình đã ghi”.** Kiến trúc chỉ có thể dùng nó an toàn nếu **mọi đường write của connection** còn có bước quản lý L1 đúng, hoặc nếu local cache không giữ các keys ghi đó.

### 9.2. Nhiều connections trong một JVM vẫn cần phân tích

Một pool có writer connection và reader connection riêng. `NOLOOP` là behavior **gắn với tracking connection và server-side detection**, không phải flag “toàn bộ JVM của Pod A sẽ không nhận bất kỳ sự kiện nào do pod này ghi”. Đừng tự suy effect across connections. Có thể còn listener redirect, key read tracked ở nhiều connections và race giữa local update với incoming invalidation.

### 9.3. Khi nào nên giữ self-invalidation?

Với cache-aside đọc nhiều, ghi ít, **nhận self-invalidation** thường đơn giản, dễ reasoning hơn tối ưu bỏ đi. Nếu viết Redis xong và tự update Caffeine, bạn phải bảo đảm value thật sự cùng revision/TTL và không đảo ngược với invalidation đã tới. Chi phí một event thừa đôi khi nhỏ hơn chi phí một sai sót consistency.

## 10. Tracking không phải Pub/Sub domain events, cũng không phải keyspace notifications

Ba cơ chế đều có thể dẫn đến việc xóa local cache, nhưng **ai phát, sự kiện đại diện điều gì và đảm bảo delivery ra sao** khác nhau.

| Khía cạnh | Redis client-side tracking | Redis Pub/Sub do app phát | Redis keyspace notifications |
| --- | --- | --- | --- |
| Nguồn tín hiệu | Redis theo dõi key reads/prefix và key changes | Ứng dụng chủ động `PUBLISH` domain message | Redis thông báo một số sự kiện về commands/keys khi cấu hình |
| Ý nghĩa | “Redis key này không còn nên tin bản copy cũ” | “ProductChanged revision 21” hoặc event đã được app định nghĩa | “Một Redis key đã set/del/expire...” tùy config |
| Biết business revision? | **Không tự biết** | Có thể mang revision/domain metadata | Không tự biết |
| Phải sửa writer để gửi event? | Không đối với Redis key changes được tracking quan sát | Có; tốt hơn dùng nguồn phát bền khi cần | Thường không cho commands đã hỗ trợ |
| Subscriber offline có tự replay? | Không giả định có | Pub/Sub thường không | Không |
| Scope | Key read dependency hoặc prefix | Channel/topic do app đặt | Keyspace/keyevent patterns theo config |
| Phù hợp | Client L1 bám tương đối sát Redis L2 | Invalidation theo **thay đổi nghiệp vụ** và nhiều tầng | Quan sát/automation có điều kiện, không thay domain event |

### 10.1. Ví dụ hai bản chất thay đổi

**Thay đổi A:** một maintenance job `DEL catalog:v4:tenant:42:product:P123` để giải phóng cache. Tracking có thể báo client bỏ bản copy vì Redis key thay đổi, dù **DB không đổi**.

**Thay đổi B:** PostgreSQL commit product revision 21, nhưng vì relay outage, Redis L2 vẫn giữ revision 20 và **không có Redis write/DEL nào**. Tracking không thể tự biết DB commit, nên không tự gửi “P123 đã đổi”.

Do đó, nếu yêu cầu L1 invalidation khi **DB source** đổi, vẫn cần transaction/outbox/CDC/domain event hoặc xác minh source. Client tracking là một **tầng bổ sung** cho coherence giữa L1 với Redis.

### 10.2. Tại sao không lấy expiration event làm domain update?

Key hết TTL có thể do aging bình thường, memory eviction có thể do capacity. Chúng không có nghĩa `ProductPriceChanged` hoặc `AccessRevoked` đã xảy ra. Nếu dùng keyspace notification làm nguồn cập nhật nghiệp vụ, bạn dễ làm mất events khi pod disconnected và nhầm expiration với thay đổi source.

### 10.3. Streams không tự broadcast cho mọi L1

Redis Streams có retention/consumer groups, có thể dùng cho **durable-ish event replay theo thiết kế cụ thể**, nhưng **một consumer group chung chia việc giữa consumers**. Nếu mỗi Caffeine JVM cần nhận **mọi** invalidation, đừng gắn cả 12 pods vào một group rồi nghĩ mọi pod đều xử lý mỗi message. Phải có fanout, consumer state per pod, reconciliation hoặc revision validation đúng cách.

## 11. Connection bị mất: invalidate toàn L1 trước khi tin vào tracking mới

Redis tracking state gắn với **connection/protocol/session** cụ thể. Một pod vẫn giữ Caffeine entries ngay cả khi Redis connection bị đóng và server đã thôi nhớ các dependencies của connection đó. Nếu trong khoảng mất kết nối key `K` bị sửa, pod có thể **không nhận** invalidate cho `K`.

~~~mermaid
sequenceDiagram
    participant A as Pod A: local Caffeine
    participant R as Redis
    participant W as Writer
    A->>R: GET K với tracking ON
    R-->>A: revision 20
    Note over A: Caffeine giữ revision 20
    A-xR: Mạng đứt / tracked connection mất
    W->>R: SET K = revision 21
    R-->>W: OK
    Note over A: Pod không nhận invalidate của K
    A->>R: Reconnect, enable tracking again
    Note over A: Phải clear/revalidate local state đã mất coherence
    A->>R: GET K
    R-->>A: revision 21
~~~

### 11.1. Tại sao reconnect không tự phục hồi những sự kiện đã mất?

Tracking không phải durable queue. Bật lại `CLIENT TRACKING ON` sau reconnect **không replay một lịch sử invalidation** trong lúc connection offline. Để lấy lại tính đúng đắn tương đối với Redis, client phải không còn tin các entries đã phụ thuộc vào phiên tracking cũ.

### 11.2. Trạng thái nên có trong client adapter

~~~text
DISCONNECTED:
    tracked connection/listener đã mất;
    mark local cache UNTRUSTED.

CONNECTING:
    tạo connection mới, xác nhận auth/RESP mode/topology.

TRACKING_READY:
    CLIENT TRACKING ON đã được cài đúng connection;
    listener nhận push đúng, redirect nếu cần đã được xác nhận.

SERVING:
    L1 chỉ được dùng nếu cache generation còn được tin
    và snapshot đáp ứng TTL/revision/freshUntil.
~~~

Trong một adapter đơn giản, khi vào `DISCONNECTED` hoặc trạng thái **không chắc có bỏ lỡ notification**, hãy **invalidateAll Caffeine** và tăng một generation token. Sau khi tracking được thiết lập lại và các reads mới đi qua tracked connections, mới cho nạp lại L1.

Nếu muốn chỉ xóa các keys liên quan connection bị mất, phải có **mapping từ local entry tới tracking session/connection** đáng tin và xử lý đồng thời. Giải pháp này phức tạp hơn nhiều; không tự tối ưu partial clear mà thiếu proof.

### 11.3. Xử lý những tình huống ngoài socket close

- **Redis failover:** địa chỉ primary/role có thể đổi, client phải refresh topology, reconnect và tracking lại.
- **Listener event loop quá tải:** sự kiện có thể bị chậm; nếu buffer overflow hoặc mất chính xác thứ tự, chuyển L1 sang untrusted.
- **Redirect listener chết trước reader:** reader có thể hoạt động nhưng invalidations không còn tới Java; health checks phải bao gồm listener, không chỉ `PING` Redis.
- **Node restart:** server-side tracking table có thể không còn; không coi local cache từ session cũ được tự động công nhận.
- **Network partition:** request có thể tiếp tục hit L1 nhưng không biết Redis/DB vừa đổi; chỉ được phép phục vụ nếu stale contract cho phép.
- **Client process pause/GC:** push backlog được áp dụng muộn, nên phải giám sát delay và freshness thay vì chỉ connection up.

### 11.4. Clear toàn L1 có thể tạo stampede

Nếu 12 pods cùng reconnect sau failover rồi mỗi pod `invalidateAll()`, hot set của toàn cụm đồng loạt mất. Cần:

- Bảo vệ đường Redis L2 read và source fallback bằng deadline/bulkhead.
- Dùng per-key local single-flight Caffeine cho cold miss.
- Không tự retry DB vô hạn nếu Redis tạm unavailable.
- Prewarm hot keys với concurrency budget và jitter nếu thật sự cần.
- Cân nhắc **TTL stale grace** cho dữ liệu nghiệp vụ được phép cũ trong thời gian ngắn, không dùng cho quyền truy cập hoặc giao dịch đòi kiểm tra nguồn.

**Tính đúng đắn trước, availability có giới hạn:** nếu L1 không còn được coi là đáng tin và Redis/source không truy cập được, lựa chọn có thể phải là trả lỗi phù hợp thay vì trả dữ liệu sai mà không biết.

## 12. Race giữa GET, invalidation và việc điền Caffeine

Nhận invalidation không có nghĩa code sẽ không bao giờ put lại bản cũ: loader có thể đang chạy khi notification được xử lý.

### 12.1. Read–invalidate–put tại L1

~~~mermaid
sequenceDiagram
    participant A as Request A
    participant R as Redis
    participant W as Writer B
    participant N as Tracking listener
    participant L as Caffeine L1
    A->>R: GET K
    R-->>A: Snapshot v20
    Note over A: Pause trước local.put
    W->>R: SET K v21
    R-->>W: OK
    R-->>N: invalidate K
    N->>L: invalidate K
    A->>L: put K v20
    Note over L: L1 có thể quay lại v20
~~~

`Caffeine.invalidate(K)` và `Caffeine.put(K,v20)` là hai thao tác hợp lệ. Nếu không có phối hợp, **thứ tự hoàn tất** có thể đảo ngược mục đích invalidation.

### 12.2. Epoch/generation guard

Một cách giải quyết **trong một JVM** là gắn **epoch** cho trạng thái local:

~~~text
Before Redis GET(K):
    observedEpoch = epoch[K]

On invalidation(K):
    atomically relative to local publish(K):
        epoch[K]++
        local.invalidate(K)

After Redis GET(K) returns value V:
    atomically relative to invalidation(K):
        if epoch[K] != observedEpoch:
            reject V; bounded reload
        else if V is stale by freshUntil/revision:
            reject V
        else:
            local.put(K, V)
~~~

**Điều kiện then chốt:** kiểm epoch và `local.put` phải được đồng bộ nguyên tử **tương đối với handler của invalidation**. Nếu check xong rồi put ở đoạn code khác không cùng gate, event vẫn chen vào được.

Tuy nhiên guard này chỉ đối phó được invalidation **đã đến và được xử lý** trong JVM. Nó **không** sửa được sự kiện bị mất do disconnect, Redis rollback sau failover, hoặc DB source thay đổi mà Redis chưa đổi.

### 12.3. Epoch per-key và vòng đời metadata

Một `ConcurrentHashMap<Key, Long>` chứa epoch của mọi key từng đọc có thể gây memory leak nếu không bao giờ cleanup. Khi xóa epoch lúc còn một loader đang bay, loader giữ epoch cũ có thể gặp vấn đề **ABA** (state bị tạo lại với cùng số).

Cần quản lý per-key state bằng entry có generation/identity ổn định khi có in-flight operations, bounded retention, reference counting hoặc một **global generation** đơn giản hơn khi volume chưa lớn. Global generation buộc các loads của **mọi key** kiểm lại sau bất kỳ invalidation, có thể lãng phí và gây contention; nó chỉ là một trade-off dễ reasoning hơn, không phải tối ưu bắt buộc.

### 12.4. Ranh giới “sau khi event được xử lý” khác “sau DB commit”

Thậm chí khi bạn đồng bộ per-key guard hoàn hảo:

~~~text
DB commit v21       -> 12:00:00.000
Redis SET v21       -> 12:00:00.015
Push tới pod A      -> 12:00:00.020
Handler invalidate  -> 12:00:00.025
~~~

Trong khoảng trước `12:00:00.025`, pod A có thể hit Caffeine v20. Nếu freshness contract chấp nhận stale 30 ms thì có thể ổn; nếu yêu cầu strict read-after-write cho cùng user hoặc ngay sau commit, phải có cơ chế source revision/session token/bypass ở điểm quyết định. Redis tracking không mang commit barrier toàn cục.

## 13. Key identity: nhận invalidation đúng key mà Caffeine đang dùng

Redis tracking thông báo theo **physical Redis key** (bytes/chuỗi được client gửi). Trong khi đó Caffeine có thể dùng `ProductKey(tenant,locale,productId)` dưới dạng object Java.

Ví dụ:

~~~text
Redis key:
  catalog:v4:tenant:42:locale:vi:product:P123

Caffeine key:
  ProductKey(tenantId="42",locale="vi",productId="P123")

Tracking invalidate payload:
  "catalog:v4:tenant:42:locale:vi:product:P123"
~~~

Ứng dụng phải ánh xạ **một-một** hoặc **một-nhiều có kiểm soát** từ physical key sang local key. Nếu parsing prefix sai, local sẽ không xóa entry dù nhận thông báo đúng.

### 13.1. Cách đơn giản: dùng chung canonical Redis key string

~~~java
record ProductKey(String tenantId, String locale, String productId) {}

String redisKey(ProductKey key) {
    return "catalog:v4:tenant:" + encode(key.tenantId())
        + ":locale:" + encode(key.locale())
        + ":product:" + encode(key.productId());
}
~~~

`encode` phải được định nghĩa sao cho mỗi tuple hợp lệ có một representation duy nhất, không gây collision dù ID chứa delimiter. Một lựa chọn là **kiểm soát domain alphabet**, percent/base64url encoding có quy tắc, hoặc length-prefix, miễn mọi producer/consumer nhất quán. Không có implementation của `encode` trong skeleton này vì mỗi hệ thống có chuẩn domain keys khác nhau.

Nếu Caffeine cũng dùng **chính Redis key string** thay vì object, việc nhận key invalidation có thể thực hiện `local.invalidate(redisKey)` trực tiếp. Điều này giảm parsing nhưng phải chắc serializer/namespace/version ở tất cả đường ghi/đọc là đồng nhất.

### 13.2. Một Redis key có thể cấp dữ liệu cho nhiều local views

Giả sử Redis String snapshot `P123` được parse thành:

~~~text
L1 ProductDetails(P123)
L1 ProductPrice(P123,VND)
L1 ProductSearchSummary(P123,vi)
~~~

Một invalidation của physical Redis key phải làm mất hiệu lực **mọi derived L1 entries** liên quan. Nếu adapter chỉ xóa `ProductDetails`, giá hoặc summary vẫn stale. Có thể:

- Tránh nhiều cache vùng chồng chéo, dùng một snapshot immutable và derive trên request.
- Duy trì dependency index `redisKey → set of local keys`, quản lý memory và concurrency.
- Phát domain event giàu thông tin hơn để invalidating các derived caches không ánh xạ trực tiếp.

### 13.3. Không tin client tracking để chống lộ dữ liệu liên tenant

Cache key phải có tenant/locale/authorization scope phù hợp. Redis tracking chỉ phát signal khi physical key thay đổi, **không kiểm soát ứng dụng chọn đúng key**. Nếu hai tenants bị gộp thành cùng key, mọi invalidation logic vẫn có thể chạy “đúng” nhưng value đang được chia sẻ **sai người**.

### 13.4. Xử lý invalidation toàn cục và key không nhận diện được

Trong một số trường hợp, client có thể nhận một signal mang ý nghĩa **mọi key bị ảnh hưởng** (ví dụ trạng thái server/client cần flush local) hoặc key không thuộc schema đã nhận diện. Adapter phải xử lý theo protocol/driver, không giả định mọi push luôn có đúng một string key.

Nếu **không thể biết phạm vi invalidation một cách đáng tin**, chiến lược an toàn là đánh dấu L1 untrusted rồi clear vùng cache liên quan. Không cố parse payload lạ thành `P123` và bỏ qua lỗi trong im lặng.

## 14. Ví dụ Java: một adapter Caffeine L1 có generation guard

Để không giả định một phiên bản Lettuce/Spring Data Redis nhất định có API tracking cụ thể, ta tách **phần protocol** ra interface. Phần dưới là **skeleton có thể triển khai bằng Java**, minh họa luật quản lý cache và concurrency; muốn chạy thật, ứng dụng phải hiện thực interface bằng Redis client/driver có hỗ trợ tracking và notification đúng version.

### 14.1. Hợp đồng adapter nhận invalidation

~~~java
interface TrackedRedisReader {
    // Chỉ thực hiện GET qua connection đã bật tracking.
    // Trả null khi Redis thật sự MISS; timeout/network lỗi phải ném exception.
    String get(String redisKey);

    // Được gọi chỉ sau khi tracked read connection + notification
    // listener/redirect đã sẵn sàng thực sự.
    void onTrackingReady(Runnable callback);

    // Được gọi khi không chắc đã nhận đủ notifications:
    // disconnect, reconnect, failover, dropped push/redirect.
    void onTrackingUntrusted(Runnable callback);

    // Callback cho invalidation key cụ thể.
    void onInvalidate(java.util.function.Consumer<String> callback);
}
~~~

Interface không phải một API có sẵn của Spring Data Redis; tên và callbacks thuộc **thiết kế ví dụ**, nhằm buộc implementation phải nói rõ khi nào connection được theo dõi và khi nào tracking đã mất độ tin cậy.

### 14.2. Value có revision và hard deadline

~~~java
import java.time.Instant;

record VersionedProductSnapshot(
    String productId,
    long sourceRevision,
    Instant freshUntil,
    long displayPriceMinor
) {
    boolean isFresh(Instant now) {
        return now.isBefore(freshUntil);
    }
}
~~~

Value nên immutable, các field ảnh hưởng cache key đã được xác định rõ. `freshUntil` mang tuổi hợp lệ của bản sao từ nguồn, **không reset khi Redis trả cùng snapshot cho một pod mới**.

### 14.3. Client-side cache có global generation (đơn giản, thiên an toàn)

~~~java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Clock;
import java.time.Duration;
import java.util.Objects;

final class TrackingAwareProductCache {
    private final Object gate = new Object();
    private final Cache<String, VersionedProductSnapshot> local =
        Caffeine.newBuilder()
            .maximumSize(10_000)
            .expireAfterWrite(Duration.ofSeconds(10))
            .recordStats()
            .build();

    private final TrackedRedisReader redis;
    private final ProductSnapshotCodec codec;
    private final Clock clock;

    // Được bảo vệ bằng gate, không cần volatile khi chỉ truy cập dưới gate.
    private long generation = 0;
    private boolean trusted = false;

    TrackingAwareProductCache(
        TrackedRedisReader redis,
        ProductSnapshotCodec codec,
        Clock clock
    ) {
        this.redis = Objects.requireNonNull(redis);
        this.codec = Objects.requireNonNull(codec);
        this.clock = Objects.requireNonNull(clock);

        redis.onTrackingReady(this::trackingReady);
        redis.onTrackingUntrusted(this::trackingLost);
        redis.onInvalidate(this::invalidationReceived);
    }

    void trackingReady() {
        synchronized (gate) {
            generation++;
            local.invalidateAll();   // Mọi entry từ session cũ hết tin.
            trusted = true;
        }
    }

    void trackingLost() {
        synchronized (gate) {
            trusted = false;
            generation++;
            local.invalidateAll();
        }
    }

    void invalidationReceived(String redisKey) {
        synchronized (gate) {
            generation++;
            local.invalidate(redisKey);
        }
    }

    VersionedProductSnapshot get(String redisKey) {
        long startedAtGeneration;
        synchronized (gate) {
            if (!trusted) {
                throw new TrackingUnavailableException();
            }

            VersionedProductSnapshot existing =
                local.getIfPresent(redisKey);
            if (existing != null &&
                    existing.isFresh(clock.instant())) {
                return existing;
            }
            startedAtGeneration = generation;
        }

        // Phải dùng đúng tracked connection; không chặn event handler
        // trong lúc chờ Redis I/O.
        String raw = redis.get(redisKey);
        if (raw == null) return null; // MISS, không phải Redis outage.

        VersionedProductSnapshot loaded = codec.decode(raw);
        synchronized (gate) {
            if (!trusted || generation != startedAtGeneration) {
                // Event/reconnect xen giữa GET và local.put.
                // Caller retry có giới hạn hoặc trả lỗi theo policy.
                throw new TrackingStateChangedException();
            }
            if (!loaded.isFresh(clock.instant())) {
                throw new ExpiredSourceSnapshotException();
            }
            local.put(redisKey, loaded);
            return loaded;
        }
    }
}
~~~

`ProductSnapshotCodec` và ba exception là các **domain types/adapter contracts** do ứng dụng định nghĩa; `TrackedRedisReader` phải hiện thực đúng Redis connection lifecycle. Ví dụ cố tình dùng **một global generation và một gate** để dễ nhìn thấy điểm nguyên tử; nó không phải thiết kế tối ưu throughput cho mọi workload.

### 14.4. Tại sao không giữ gate trong Redis I/O?

Nếu `synchronized (gate)` bao quanh lời gọi `redis.get` có thể timeout 2 giây, notification handler sẽ bị chặn trong 2 giây và không thể invalidate nhanh các keys khác. Ví dụ **thả gate trước I/O**, giữ generation quan sát, rồi kiểm lại dưới gate khi publish.

Nhưng global generation tăng mỗi khi **bất kỳ key** bị invalidated: load `P123` đang bay có thể bị từ chối vì event của `P999`. Với invalidation rate cao, đây là **false rejection**, làm tăng retries. Một implementation hiệu năng cao có thể dùng per-key state với lifecycle/ABA guard hoặc một state machine khác; **đổi độ đơn giản lấy hiệu năng phải đo**.

### 14.5. Những giới hạn của skeleton phải ghi rõ

1. **Không đầy đủ ở cấp giao thức:** không có Redis network implementation, reconnect loops, RESP3 push decoder, redirect setup, metrics hoặc ACL.
2. **Không có source fallback:** `null` nghĩa Redis MISS; database loader vẫn phải có single-flight và bulkhead. Trường hợp Redis timeout phải ném lỗi riêng, không biến thành MISS.
3. **Không kiểm source revision mới nhất:** nếu Redis đã stale so với DB, decoder và local expiry không tự phát hiện.
4. **Không có per-key in-flight coalescing:** các request cùng miss L1 có thể cùng gọi Redis. Có thể dùng Caffeine `Cache.get(key, loader)` hoặc một adapter single-flight có phối hợp **với event handler**; đừng chỉ thay API rồi quên stale-fill race.
5. **Không bảo đảm strict linearizability:** push có thể đến trễ sau một local hit. Method trả snapshot đã có trước invalidation cũng không thể thu hồi reference từ request đã nhận.
6. **Không giải quyết `NOLOOP`:** nếu writer dùng connection đó và self-invalidation bị tắt, adapter phải chủ động invalidate/update local.
7. **Không tự xử lý “flush toàn bộ cache” signal:** driver adapter cần map signal ấy tới `trackingLost()` hoặc một callback invalidate-all đáng tin.
8. **Không tự hạn chế retry:** exception `TrackingStateChangedException` cần một chính sách bounded reload; không vòng lặp vô hạn nếu namespace nhiều writes.

### 14.6. Phiên bản per-key guard cho high throughput

Một cách tinh chỉnh là gom state mỗi key:

~~~text
state[K] = {epoch, cacheValue, activeLoads, lifecycleToken}

On loading K:
    capture (epoch, lifecycleToken)
    perform Redis GET outside critical section
    acquire per-key gate
    only publish if state epoch/token unchanged

On invalidate K:
    acquire SAME per-key gate
    increment epoch
    invalidate local K
~~~

Khi dọn state của key, không được xóa nó trong lúc loader còn giữ token rồi tạo lại state mới có cùng epoch. Có thể dùng reference-counted state, monotonic generation ở lớp cao hơn hoặc giữ tombstone có thời hạn. Nếu không quản lý tốt, metadata tracking phía **Java** lại trở thành một cache không bounded.

## 15. Spring Cache, Lettuce và trách nhiệm của Redis client

Trong Java/Spring, có nhiều tầng khác nhau:

~~~text
@Cacheable / Spring Cache abstraction
        |
        v
CaffeineCacheManager hoặc RedisCacheManager
        |
        v
Redis client library (ví dụ Lettuce)
        |
        v
Redis protocol: RESP3 tracking / RESP2 redirect
~~~

**Bật Spring Cache không đồng nghĩa bật Redis client-side tracking**. `RedisCacheManager` thường đại diện **cache entries được lưu trên Redis**, còn `CaffeineCacheManager` quản lý local caches trong JVM; một @Cacheable method dùng một cache manager được chọn, không tự tổ chức L1 + L2 và tracking fanout.

### 15.1. Một bean Caffeine có giới hạn TTL và dung lượng

~~~java
import com.github.benmanes.caffeine.cache.Caffeine;
import com.github.benmanes.caffeine.cache.Cache;
import java.time.Duration;
import org.springframework.context.annotation.Bean;

@Bean
Cache<String, VersionedProductSnapshot> productL1() {
    return Caffeine.newBuilder()
        .maximumSize(10_000)
        .expireAfterWrite(Duration.ofSeconds(10))
        .recordStats()
        .build();
}
~~~

Local cache chỉ là nơi lưu dữ liệu; cần một listener nhận tracking invalidations để `invalidate(redisKey)` đúng lúc, và source freshness checks để chặn snapshot hết hạn. Nếu triển khai hai caches trực tiếp và qua Spring Cache, tránh **double caching** vô tình với hai TTL/invalidation policies khác nhau.

### 15.2. RedisTemplate và connection pooling

`StringRedisTemplate`/`RedisTemplate` cung cấp các phương thức đọc/ghi Redis theo Spring Data Redis, **không phải bảo đảm rằng connection đằng sau mọi lần gọi** là một tracked connection đã được cấu hình đúng, nhất là khi pooling/multiplexing. Nếu cần OPTIN marker hoặc RESP3 push, phải hiểu:

- Connection nào thực hiện `CLIENT TRACKING ON`?
- Connection nào thực hiện `GET` thực sự?
- Ai sở hữu notification subscription và listener callback?
- Khi connection mất, Java component nào được thông báo để clear Caffeine?
- Nếu `CLIENT CACHING YES` phải gắn với lệnh tiếp theo, wrapper có giữ **cùng connection và command ordering** không?
- Thư viện/phiên bản đang dùng có API chính thức cho tracking và reconnect không?

Một lời gọi `redisTemplate.execute(conn -> conn.serverCommands()...)` minh họa không tự giải quyết phần push/listener; tránh mã giả khiến người học tưởng Spring Cache bật tracking bằng một flag annotation.

### 15.3. Lettuce: chú ý API và version

Lettuce là một Redis client phổ biến trong hệ sinh thái Spring. Các phiên bản có thể khác nhau về RESP3, tracking events, push listener, connection state, topology refresh và hỗ trợ cache frontend. **Không dùng tên method được phỏng đoán như một API ổn định cho mọi release**.

Một adapter triển khai đúng cần:

1. Kiểm **Redis server version**, RESP mode và các tracking options.
2. Xác nhận **Lettuce/Spring Data Redis versions** và event listener API được hỗ trợ trong deployment.
3. Test push/redirect listener với Redis thật; xác nhận GET/read đi trên tracked connection.
4. Gắn callback **connection lost/reconnect** để chuyển local cache sang untrusted.
5. Test throughput, memory, queue backpressure và driver event-loop latency.
6. Test failover/resharding, không chỉ kết nối tới một Redis standalone local.

### 15.4. Spring `@Cacheable(sync=true)` không phải giải pháp fanout

~~~java
@Cacheable(
    cacheNames = "productSnapshots",
    key = "'v4:t:' + #p0 + ':p:' + #p1",
    sync = true
)
public ProductSnapshot find(String tenantId, String productId) {
    return repository.loadSnapshot(tenantId, productId);
}
~~~

`sync=true` có thể giúp hợp nhất loader theo key nếu provider hỗ trợ, nhưng **không tạo Redis tracking, không nhận invalidation push cho các pod khác, không phát outbox event và không tạo distributed lock**. Trong Spring proxy mode, self-invocation còn có thể bỏ qua interceptor.

### 15.5. Khi nào không cần tracking trong Spring?

Nếu một service có Caffeine TTL ngắn (ví dụ 5 giây), write rate thấp và đã nhận domain events đủ tốt, chi phí tích hợp/troubleshoot tracking có thể vượt lợi ích. Nếu hàng trăm nghìn Redis GET/giây chỉ để lấy lại cùng keys của 12 pods và stale window quan trọng, tracking là một ứng viên đáng benchmark. **Chọn cấu hình bằng dữ liệu traffic và freshness contract**, không phải mặc định bật cho mọi cache.

## 16. Redis Cluster, Sentinel và failover: tracking theo topology thực tế

Một Redis standalone với hai terminals là môi trường học tốt, nhưng hệ thống **Redis phân tán** có thể dùng Sentinel (primary–replica với failover) hoặc Cluster (sharding theo hash slots và replica cho mỗi primary).

### 16.1. Redis Sentinel: primary có thể được thay

Trong một nhóm primary–replica với Sentinel, reader có thể nối vào primary được discovery hiện tại. Khi primary lỗi, topology thay đổi:

~~~text
T0  Pod A tracked GET K ở primary cũ.
T1  Mạng/primary lỗi; connection A mất độ tin cậy.
T2  Sentinel chọn/promote replica theo giao thức.
T3  Lettuce/Spring client discovery tới primary mới.
T4  Connection mới cần bật CLIENT TRACKING và listener lại.
T5  Chỉ cho L1 dùng trạng thái mới sau khi invalidate/revalidate phù hợp.
~~~

Redis replication thông thường **bất đồng bộ**; một `SET` đã được primary cũ ACK có thể chưa replicate trước failover. Primary mới có thể thiếu key hoặc còn revision cũ. Tracking từ **primary cũ** không chứng minh bản trên **primary mới** là bản cuối cùng từ database.

**Hệ quả:** nếu tracking connection mất, clear/revalidate L1 là cần, nhưng vẫn chưa đủ để biết Redis source revision mới nhất. Hãy giữ `sourceRevision`/`freshUntil` hoặc xác minh database/metadata tin cậy ở điểm quyết định.

### 16.2. Redis Cluster: nhiều shard, nhiều nơi phát invalidation

Redis Cluster phân phối keys tới **16.384 hash slots** giữa các primaries. Mỗi connection tới một node chỉ có phạm vi server-side state/notifications liên quan node và cách driver theo dõi routing đó; không được bật tracking trên một shard rồi suy ra mọi keys ở shards khác đều đã được giám sát.

~~~mermaid
flowchart LR
    P["Spring Boot Pod / Caffeine L1"] --> C["Cluster-aware Redis client"]
    C --> A["Primary shard A"]
    C --> B["Primary shard B"]
    C --> D["Primary shard C"]
    A -.->|invalidate keys owned by A| C
    B -.->|invalidate keys owned by B| C
    D -.->|invalidate keys owned by C| C
    C -.->|fan-in invalidations| P
~~~

Sơ đồ mô tả **đòi hỏi kiến trúc**, không khẳng định mọi Redis client tự động fan-in tracking events từ mọi node. Phải xác minh driver có triển khai tracking/notification đúng topology, và các node/shard được subscribe/redirect khi cần.

### 16.3. Resharding và redirect

Trong Redis Cluster, client có thể nhận `MOVED`/`ASK` để cập nhật nơi gửi lệnh. Việc một key đổi shard hoặc connection bị recreate buộc ứng dụng nghĩ tới:

- Dependency tracking đã được gắn trên node nào?
- Nếu tracked GET được điều hướng sang node mới, connection tới node đó có tracking ON chưa?
- Notification từ connection cũ đang bay có thể đến sau khi key đã được cache lại không?
- Client có phân biệt `MOVED`/`ASK` và Redis MISS, hay gộp mọi exception thành “không có key”?
- Khi topology uncertain, có chuyển L1 sang untrusted và bounded refill không?

Không tự đồng nhất Redis Cluster redirect với cơ chế thông báo invalidation của client tracking: **redirect routing command** và **invalidation local cache** là hai luồng khác nhau.

### 16.4. Hash tags không giải quyết fanout

Redis Cluster hỗ trợ hash tags như `catalog:{tenant:42}:product:P123` nhằm đặt các keys liên quan vào cùng hash slot khi cần multi-key operations/script. Điều đó có thể hỗ trợ transaction/script cùng slot, **không tự thiết lập tracking trên mọi node**, và không nên gom toàn bộ hot keys của tenant lớn vào một slot chỉ để tiện command nhiều key.

### 16.5. Replica reads và stale cache

Một cluster-aware client có thể được cấu hình đọc từ replica. Replica có thể **lag** so với primary. Nếu một pod nạp snapshot v20 từ replica, Redis primary đã có v21, local tracking không được xem là bằng chứng rằng v20 đã được xác thực mới nhất. Tùy Redis version/client/connection role, notification và dependency tracking semantics có thể khác; cần thử thực tế và chọn read policy dựa trên consistency contract.

Đặc biệt với quyết định giá chốt đơn, tồn kho hoặc revoke quyền, **không chỉ dựa vào replica read + tracking** để khẳng định dữ liệu cập nhật ngay.

## 17. Chi phí tracking: giảm GET nhưng tăng notification và metadata

Không phải workload nào bật tracking cũng có lợi. Việc giữ L1 tăng hit rate nhưng cũng tăng invalidation traffic, CPU callback và trách nhiệm xử lý disconnect.

### 17.1. Ước lượng đơn giản

Giả sử:

- `R = 20.000 requests/s` trên 12 pods.
- Mỗi request có trung bình 2 lookup logical keys.
- `H_L1 = 90%` với Caffeine và tracking.
- Một `GET` đến Redis gửi/nhận trung bình 0,8 KiB payload+protocol theo phép đo giả định.

Không có L1: khoảng `20.000 × 2 = 40.000` Redis lookups/giây.

Có L1 90% hit: khoảng `40.000 × (1 - 0,90) = 4.000` Redis lookups/giây, nếu các điều kiện khác ngang nhau.

\[
\text{GET reduction} \approx 40.000 - 4.000 = 36.000\ \text{requests/giây}
\]

Lượng dữ liệu giảm ước tính tại tầng Redis có thể đáng kể, **nhưng chưa trừ**:

- Invalidation pushes (có thể nhiều nếu BCAST prefix rộng).
- Client event processing/queue/buffer memory.
- Chi phí tracking table phía Redis (theo chế độ tracking).
- L1 memory/GC và CPU serialize/decode ở mỗi JVM.
- L1 cold misses tăng sau disconnect/failover/namespace invalidation.
- Database attempts nếu Redis L2 miss đồng thời.

Mô hình là xấp xỉ capacity planning, **không phải benchmark**. Chạy đúng workload để xác định tổng hiệu quả.

### 17.2. Số writes quyết định chi phí fanout

Giả sử một namespace có 8.000 writes/s:

~~~text
Tracking per-key:
  Writer sửa K -> thông báo những clients đã đọc K,
  tùy dependency state và connection health.

BCAST PREFIX:
  Writer sửa K -> có thể thông báo mọi subscribers
  có prefix phù hợp, dù một số pod không giữ K.
~~~

Nếu có 12 pods BCAST, số deliveries tiềm năng có thể gần `8.000 × 12 = 96.000` events/giây **trước khi tính batching/khả năng một client nhận các notification khác nhau theo protocol**. Đây là phép nhân giả định để nghĩ về fanout, không phải số lượng gói mạng Redis bắt buộc tạo.

Một BCAST prefix dùng chung cho cache write-heavy có thể khiến callback CPU lấn át lợi ích GET reduction. Đo **invalidation matches với local entries** thay vì chỉ số message nhận.

### 17.3. Không track mọi key vì một cache region nhỏ

Nếu JVM lưu 1.000 keys ở Caffeine nhưng một connection Redis còn chạy hàng triệu `GET` cho các mục **không lưu L1**, bật tracking mặc định trên connection đó có thể tạo dependency dư thừa. Dùng `OPTIN`, separate connections hoặc một driver frontend có selective tracking để giảm state.

### 17.4. Caffeine giới hạn memory khác Redis tracking table

~~~text
Caffeine.maximumSize(10_000)
≠ giới hạn số distinct Redis keys mà connection từng đọc.

Redis maxmemory + eviction policy
≠ giới hạn heap Caffeine của JVM.
~~~

Caffeine local có eviction riêng. Redis tracking metadata cần cấu hình/quan sát riêng trên server, và BCAST traffic cần quota/monitoring riêng. **Một cache đa tầng có ít nhất hai ngân sách memory khác nhau**: Redis-side và JVM-side; server-assisted tracking tạo thêm chi phí metadata/network.

## 18. Metrics và alert: đo lợi ích lẫn stale window

### 18.1. Bảng tín hiệu cần theo dõi

| Nhóm | Metric/tín hiệu | Câu hỏi |
| --- | --- | --- |
| Caffeine L1 | Hit/miss, eviction, estimated size, GC, heap | Tracking có thật giảm Redis GET mà không vượt heap? |
| Redis reads | Command count, `GET` QPS, bandwidth, p95/p99 | Có giảm vòng mạng Redis không? |
| Tracking | Tracked connections, mode/prefix, tracking table pressure | Mỗi connection đang tracking đúng và server có đủ resource? |
| Invalidation | Events received, keys processed, local matches/misses | Bao nhiêu thông báo thật sự làm mất L1 entry? |
| Event lag | Thời gian từ Redis write/event tới handler (khi đo được) | Cửa sổ stale observed lớn nhất/percentiles là bao nhiêu? |
| Connection | Disconnect/reconnect, redirect failures, topology refresh | Có bao nhiêu khoảng tracking không đáng tin? |
| Coherence | L1 clear-on-loss, epoch-rejected stale load, missed signal detection | Client có từ chối stale-fill và khôi phục sau lỗi? |
| Source correctness | Served revision, source revision mismatch, `freshUntil` violations | Caffeine/Redis có trả snapshot sai revision/tuổi? |
| Resilience | DB load concurrency, retries, breaker, fallbacks | Cache reset có tạo stampede vào DB không? |
| User impact | API p50/p95/p99, error rate | Việc giảm Redis traffic có thực sự cải thiện SLO không? |

### 18.2. Redis commands và phạm vi quan sát

~~~redis
CLIENT TRACKINGINFO
CLIENT LIST
INFO clients
INFO stats
INFO memory
INFO replication
~~~

`CLIENT TRACKINGINFO` có nghĩa trên **connection hiện tại**; nếu CLI kiểm tra một connection không dùng tracking, kết quả đó không mô tả reader connection trong JVM. `CLIENT LIST` có thể hỗ trợ điều tra clients nhưng output chứa metadata nhạy cảm và có chi phí ở cụm nhiều connections; dùng có kiểm soát, theo policy vận hành. Một số metrics về tracking thay đổi theo phiên bản Redis/managed service, nên **không hard-code tên INFO field chưa kiểm chứng**.

### 18.3. Tính event lag thế nào?

Tracking invalidate payload thường chỉ chứa **key**, không có timestamp commit DB. Để đo độ trễ **từ Redis write đến xử lý notification**, bạn có thể instrument writer/reader trong môi trường thử với correlation/test IDs hoặc tracing spans được kiểm soát. Đừng nói “Redis tracking gửi event có sourceRevision và timestamp” khi protocol không cung cấp.

Trong production có thể đo:

- Handler queue delay khi một push được nhận tới khi Caffeine invalidate.
- Số lần tracking chuyển UNTRUSTED và thời gian reconnection.
- Mẫu so sánh `sourceRevision`/age của response với nguồn ở tỷ lệ được cho phép.
- Metrics outbox/domain event lag riêng, không gộp nó với Redis tracking push lag.

### 18.4. SLO nên viết theo kết quả người dùng

Một mục tiêu chỉ ghi “client tracking hoạt động 99,99%” không đủ. Nên đánh giá:

~~~text
L1 lookup hit rate: đo theo cache region
Redis GET reduction: % so với baseline cùng workload
Stale response age: <= business budget cho endpoint tương ứng
Cache-related API p99: <= latency SLO
Tracking-untrusted window: <= mục tiêu phục hồi
DB QPS during forced L1 clear: <= source budget
~~~

Với quyền truy cập bị thu hồi, tồn kho và giao dịch tài chính, stale budget có thể không cho phép dùng local cache làm nguồn quyết định. Phải phân tách endpoint theo **mức độ rủi ro**; đừng áp một TTL/chính sách fallback chung cho mọi dữ liệu.

### 18.5. Tránh metric cardinality nổ

Không đưa raw Redis key, product ID, user ID hoặc tenant ID không giới hạn vào label cho mỗi event. Dùng cache region, node/shard, mode, connection state, event reason, failure category và deployment version. Với key cụ thể, dùng sampled traces/log có giới hạn truy cập.

## 19. Kiểm thử các race và sự cố thay vì chỉ xem Redis trả OK

### 19.1. Test A — tracked read nhận invalidation cho key đã đọc

~~~text
Given:
  Client A có RESP3 connection, CLIENT TRACKING ON.
  Client B là writer độc lập.
When:
  A GET lab:tracking:K -> v20.
  A giữ v20 trong local cache.
  B SET lab:tracking:K v21 EX 30.
Then:
  A nhận invalidation cho K theo semantics tracking.
  Handler làm local K miss.
  Lượt đọc sau A GET K -> v21.
  Không nhầm payload invalidate với snapshot mới.
~~~

Test nên kiểm **tên key chính xác theo bytes/serializer**, connection đang tracking và loại push/redirect thật. Trường hợp A đọc một key khác `J` mà B sửa `K`, chế độ mặc định không cần phát event cho client A nếu chưa đăng ký dependency `K`.

### 19.2. Test B — OPTIN và OPTOUT

~~~text
OPTIN:
  A: CLIENT TRACKING ON OPTIN
  A: GET K1 (không opt-in)
  A: CLIENT CACHING YES
  A: GET K2
  B: SET K1 ...; SET K2 ...
  Verify: Chỉ K2 thuộc các reads được opt-in của A.

OPTOUT:
  A: CLIENT TRACKING ON OPTOUT
  A: CLIENT CACHING NO
  A: GET K3
  A: GET K4
  B: SET K3 ...; SET K4 ...
  Verify: K3 không được track qua read đã loại trừ;
          K4 được track theo mode còn lại.
~~~

Đặt marker và tracked read trên **cùng connection**, thực hiện lệnh tuần tự, không để pool trộn request. Với những setup có behavior khác theo version/connection state, inspect `CLIENT TRACKINGINFO` và điều chỉnh expectation theo contract đã kiểm.

### 19.3. Test C — BCAST PREFIX chỉ nhận namespace phù hợp

~~~text
A: CLIENT TRACKING ON BCAST PREFIX catalog:v4:
B: SET catalog:v4:tenant:42:product:P123 value
B: SET session:v2:user:U77 value

Assert:
  A có thể nhận invalidation cho catalog key
  dù chưa từng GET P123.
  Không coi session key là thuộc registered prefix.
~~~

Đo số notifications khi namespace có nhiều writes, so với chế độ per-key. Không dựa vào `BCAST` để tự đo cache hit rate vì event cho key chưa có local entry có thể vẫn đến.

### 19.4. Test D — NOLOOP và self-write

~~~text
1. Bật CLIENT TRACKING ON NOLOOP trên connection A.
2. A GET K qua tracked connection -> giữ local snapshot v20.
3. A SET K v21 bằng chính connection đó.
4. Kiểm tra không dựa vào self-invalidation để xóa v20.
5. Application tự invalidate/update local K trước khi phục vụ.
6. Request sau không được nhận v20 nếu policy yêu cầu v21.
~~~

Thử thêm trường hợp writer dùng connection khác trong cùng JVM; đừng suy NOLOOP có phạm vi “pod” nếu Redis chỉ nhận biết client/connection theo giao thức.

### 19.5. Test E — read–invalidate–put

~~~text
1. GET K trả revision 20; loader A dừng trước local put.
2. Writer SET K revision 21.
3. Tracking listener nhận invalidate K và tăng epoch.
4. Cho A tiếp tục.
5. Assert:
   A không được put v20 vào L1 sau invalidation đã xử lý.
   Nếu retry: max attempts/deadline phải được giới hạn.
~~~

Dùng latch/barrier hoặc fake tracked reader để ép timeline, không dùng sleep ngẫu nhiên. Test đo **value trả cho request**, không chỉ check `cache.getIfPresent(K) == null` ngay sau event.

### 19.6. Test F — disconnect giữa hai lần write

~~~text
1. Pod A tracked GET K, nạp L1 v20.
2. Cắt kết nối reader/listener tới Redis.
3. Writer B SET Redis K v21.
4. Pod A reconnect, re-enable tracking/redirect.
5. Assert:
   Local v20 bị clear/không còn được coi là trusted.
   Client KHÔNG chờ event v21 được replay từ tracking.
   GET qua tracked connection mới nạp lại snapshot.
~~~

Nếu Redis unavailable trong 10 giây, phải ghi rõ policy đối với local stale entries. Không cho phép vô hạn request fallback xuống DB chỉ vì L1 đã clear.

### 19.7. Test G — Redis failover và revision rollback

~~~text
1. DB source đã commit revision 21.
2. Redis primary cũ SET v21, ACK nhưng chưa replicate.
3. Primary lỗi; replica v20 được promote.
4. Pod mất tracking connection, clear local.
5. GET Redis mới có thể trả v20.
6. Assert:
   Nếu correctness contract yêu cầu >= v21,
   reader dùng reliable revision floor/source check,
   không chỉ tin "GET từ primary mới".
~~~

Kiểm thử failover thật có thể không tái tạo chính xác race mỗi lượt; dùng fault adapter để deterministic version regression, rồi bổ sung integration test Redis topology/reconnect.

### 19.8. Test H — tracking listener chậm hoặc queue overflow

~~~text
1. BCAST prefix có write rate rất cao.
2. Làm chậm consumer callback hoặc giới hạn test queue.
3. Giám sát push backlog/handler lag.
4. Inject overflow/drop hoặc listener disconnect.
5. Assert: Adapter đánh dấu L1 UNTRUSTED.
6. L1 được clear/revalidate, không silently keep old entries.
~~~

Không chặn Redis driver event loop bằng việc tải DB hoặc serialize object lớn trong listener. Handler nên làm công việc nhẹ, có backpressure và cơ chế fail-safe.

### 19.9. Test I — metadata/connection pooling

~~~text
1. Pool có connection R1 (tracking ON) và R2 (tracking OFF).
2. Một request GET K qua R2, sau đó put K vào local.
3. Writer SET K v21.
4. Assert: Không được giả định K có tracking dependency.
5. Sửa adapter để mọi eligible read đi qua tracked connection
   hoặc dùng API client-managed tracking đã được test.
~~~

Nếu `OPTIN` dùng `CLIENT CACHING YES`, kiểm marker không được áp dụng nhầm vào lệnh của request khác. Đây là lỗi khó thấy nếu chỉ load test với một thread.

### 19.10. Test J — derived caches và invalidation toàn cục

~~~text
1. Redis key K được dùng để tạo ProductDetails và ProductPrice L1.
2. Writer đổi K; listener nhận invalidate K.
3. Assert: Cả hai derived local entries đều không còn hợp lệ.
4. Inject event có nghĩa invalidate-all / protocol ambiguity.
5. Assert: không chỉ xóa một key bất kỳ rồi bỏ qua signal khác.
~~~

Nếu không thể chứng minh dependency mapping, nên cache một snapshot root immutable rồi derive trên request, hoặc dùng domain event riêng cho derived indexes.

### 19.11. Test K — memory/fanout và tính hiệu quả

Cho 12 pods, mỗi pod đọc 1.000 hot keys, trong khi namespace có 1 triệu keys. So sánh ba setup:

1. Caffeine TTL-only, không server tracking.
2. Caffeine + Redis per-key tracking.
3. Caffeine + Redis BCAST prefix.

Giữ cùng workload, cùng database, cùng key distribution và write rate. Đo L1 hit ratio, Redis reads/s, invalidation matches/s, client event-loop CPU, Redis memory/CPU, DB QPS và p99. Kết quả nào đáng chọn phụ thuộc số liệu và freshness budget; **không mặc định BCAST luôn nhanh hơn** chỉ vì Redis giảm tracking metadata.

## 20. Bài thực hành tích hợp: catalog với Caffeine và Redis tracking

### 20.1. Bối cảnh và hợp đồng

Hệ DATA_CACHING có:

- 12 Spring Boot pods, mỗi pod có Caffeine L1.
- Redis L2 dùng shared keys `catalog:v4:tenant:{id}:product:{id}`.
- PostgreSQL là source of truth, có `product.revision`.
- 2.000 hot products chiếm 80% lưu lượng đọc; nhiều long-tail products.
- Product details dùng trên trang hiển thị có freshness budget **tối đa 30 giây** tính từ `sourceReadAt`.
- Giá chốt đơn và kiểm tra quyền phải xác minh nguồn nghiệp vụ, không chỉ local cache.
- Redis có thể chạy standalone khi dev và Sentinel/Cluster ở môi trường vận hành; client phải tuân thủ topology thực tế.

**Yêu cầu:** giảm số `GET` tới Redis bằng L1 mà không dùng stale snapshot vượt business contract, kể cả khi writer cập nhật key hoặc pod reconnect.

### 20.2. Nhiệm vụ A — chọn tracking mode

So sánh:

| Workload | Tracking per-key | `BCAST PREFIX` | Lựa chọn cần giải thích |
| --- | --- | --- | --- |
| Mỗi pod chỉ đọc 1.000/1.000.000 keys | Fanout chọn lọc | Nhiều events không liên quan | Đo trade-off metadata vs event rate |
| Mỗi pod đọc hầu hết keys trong một region | Tracking metadata có thể lớn | BCAST có thể giảm metadata | Kiểm số writes/s và event loop |
| Connection dùng cho nhiều Redis data types nhưng chỉ cache catalog | Có thể track dư | Prefix có thể giới hạn | Thử `OPTIN`/separate tracked connection |
| Client library thiếu hỗ trợ tracking ổn định | Khó tích hợp an toàn | Cũng khó tích hợp | TTL + domain event có thể đơn giản hơn |

Hãy viết **một** phương án chính, một phương án dự phòng, cùng tiêu chí chuyển đổi dựa trên metrics. Nếu chọn BCAST, định nghĩa prefix chính xác và đo invalidation không trúng local entry.

### 20.3. Nhiệm vụ B — chạy protocol lab

Trong Redis test namespace:

~~~text
Terminal A (RESP3):
    CLIENT TRACKING ON
    GET lab:tracking:v1:P123

Terminal B:
    SET lab:tracking:v1:P123 v21 EX 30

Terminal A:
    quan sát invalidation push, GET lại key,
    CLIENT TRACKINGINFO.
~~~

Lặp với `BCAST PREFIX lab:tracking:` rồi `OPTIN` và `NOLOOP`. Ghi lại **connection dùng làm tracked reader**, số notifications thực tế và khi nào local cache phải invalidate. Không chạy các lệnh thử trên Redis production.

### 20.4. Nhiệm vụ C — thiết kế Java adapter

Đề xuất các thành phần:

~~~text
RedisTrackingConnectionManager
    - configure tracking on each eligible connection
    - subscribe to push/redirect
    - report READY / UNTRUSTED

RedisKeyCanonicalizer
    - encode/decode key namespace đúng schema
    - map physical Redis key -> Caffeine key(s)

LocalCacheCoordinator
    - bounded Caffeine L1
    - handle invalidate(key), invalidate-all
    - race guard for GET -> event -> put

SourceLoader
    - distinguish Redis MISS from UNAVAILABLE
    - enforce timeout, single-flight/bulkhead/retry budget
    - validate sourceRevision/freshUntil

Metrics
    - L1 hit/miss, Redis reads, event lag,
      source QPS, stale rejections, reconnects
~~~

Giải thích rõ **trách nhiệm của từng interface** và điều kiện “READY” là đủ mạnh để cho phép nạp L1. Đừng dùng connection `PING` thành công làm bằng chứng invalidation listener đang hoạt động.

### 20.5. Nhiệm vụ D — kích hoạt race có chủ đích

Chạy ba timeline:

1. **GET–invalidate–put**: reader đã nhận v20, writer ghi v21, listener invalidate rồi reader put muộn. Kiểm epoch guard.
2. **Connection loss**: pod A giữ v20, disconnect khi writer ghi v21, reconnect rồi clear local. Không chờ replay event đã mất.
3. **Failover**: Redis primary được thay; một tracked connection reconnect nhưng đọc v20 từ replica mới dù DB đã v21. Kiểm sourceRevision/freshUntil và source-of-truth guard.

Mỗi case phải kiểm **response snapshot revision**, invalidation handler state, retry budget và DB attempts, không chỉ status code.

### 20.6. Nhiệm vụ E — kết luận bằng một dashboard

Đo tại cùng 1.000, 5.000 và 20.000 API requests/s (tùy khả năng lab; giá trị chỉ minh họa):

~~~text
baseline Redis GET/s
with-tracking Redis GET/s
Caffeine hit/miss ratio
tracking invalidation count + local hit match ratio
tracking untrusted/reconnect count
per-key stale-fill rejection count
DB queries/s, active connections, timeouts
Redis network bytes and CPU
API p50/p95/p99, error rate
served snapshot age vs freshness budget
~~~

Vẽ đường trước/trong/sau failover hoặc forced listener disconnect. Nếu Redis GET giảm 90% nhưng có response vượt hard freshness budget, thiết kế vẫn **không đạt**. Nếu độ mới đúng nhưng mỗi disconnect clear L1 làm DB quá tải, cần cải thiện source protection và recovery.

## 21. Checklist vận hành, sai lầm phổ biến và câu hỏi tự kiểm tra

### 21.1. Checklist trước khi bật tracking ở môi trường thật

| Hạng mục | Kiểm tra bắt buộc |
| --- | --- |
| Phạm vi cache | Logical item nào giữ ở L1, source of truth ở đâu? |
| Redis key | Canonical key/serializer/prefix có giống ở reader, writer, listener? |
| Local cache | Caffeine có `maximumSize`/`maximumWeight`, TTL và immutable values? |
| Protocol | Driver dùng RESP3 push hay RESP2 redirect? Có hỗ trợ thật trên version chạy? |
| Tracking mode | Per-key/BCAST/OPTIN/OPTOUT/NOLOOP chọn theo workload? |
| Connection ownership | `CLIENT TRACKING ON` đặt đúng tracked read connections? |
| Selective tracking | `CLIENT CACHING YES/NO` có gắn đúng next read trên cùng connection? |
| Listener | Ai xử lý invalidation? Có queue, lỗi parsing, event loop health? |
| Key mapping | Một Redis key xóa đúng tất cả local derived entries? |
| Invalidation tất cả | Có xử lý signal toàn cục hoặc message không rõ scope theo fail-safe? |
| Stale-fill race | Check epoch/generation và put có atomicity tương ứng với handler? |
| Connection loss | L1 có chuyển untrusted, clear/revalidate khi không thể chắc đã nhận đủ signals? |
| Reconnect | Tracking mode, prefix, listener redirect và topology được thiết lập lại? |
| Redis Cluster | Mỗi routed node/shard cần tracking có được xử lý đúng? |
| Redis failover | Có kiểm DB revision khi cache rollback/replica stale không? |
| NOLOOP | Self-writes có được local invalidation/update rõ ràng? |
| Domain updates | Sau DB commit có outbox/event hoặc source validation, không chỉ tracking Redis? |
| Source protection | Cold miss hàng loạt có single-flight, bulkhead, deadline và retry budget? |
| Monitoring | L1/Redis QPS, push rate, event lag, stale age, p99 và reconnect có dashboard? |
| Security | Redis ACL/auth/TLS và data isolation/tenant scope đúng? Không lộ raw key trong metrics? |

### 21.2. Những giả định sai thường thấy

1. **“Bật tracking là mọi pod tự xóa Caffeine.”** Không; ứng dụng cần listener và mapping Redis key sang local entry.
2. **“Tracking biết khi PostgreSQL commit.”** Không; nó biết trạng thái Redis key, không tự đọc transaction database.
3. **“CLIENT TRACKING ON trên một connection làm cả pool được track.”** Không được suy; phải kiểm từng connection/driver.
4. **“BCAST gửi cho pod giữ key thôi.”** Không; BCAST theo prefix có thể gửi cho clients chưa đọc key.
5. **“PREFIX là glob hoặc regex.”** Không; đó là prefix theo quy tắc Redis.
6. **“OPTIN marker có thể đặt ở connection nào cũng được.”** Không; marker phải áp dụng đúng tracked read theo connection/protocol.
7. **“NOLOOP làm dữ liệu mới tự vào Caffeine.”** Không; NOLOOP có thể khiến self-write không gửi self-invalidation.
8. **“Sau reconnect Redis replay toàn bộ invalidate bị mất.”** Không; tracking không phải log bền.
9. **“GET đã xong rồi thì invalidate luôn thắng put.”** Không; loader có thể điền snapshot cũ sau invalidation.
10. **“Epoch local đủ để chứng minh dữ liệu sau DB commit là mới nhất.”** Không; pod có thể chưa nhận event hoặc Redis đã lùi sau failover.
11. **“Redis Cluster chỉ có một tracking stream toàn cụm.”** Không tự giả định; dependency/notification liên quan node, connection và driver.
12. **“Redis key bị evict tương đương thay đổi nghiệp vụ.”** Không; eviction chỉ là chính sách quản lý cache memory.
13. **“Hit rate 99% nghĩa là cache đúng.”** Không; phải đo revision/freshness và request latency.
14. **“Clear L1 khi reconnect không có chi phí.”** Sai; có thể tạo cold miss/DB spike khi nhiều pod reconnect đồng thời.
15. **“@Cacheable(sync=true) là Redis client tracking.”** Không; đây là abstraction đồng bộ cache load của Spring/provider.

### 21.3. Câu hỏi tự kiểm tra

1. Redis server-assisted client-side caching giải quyết vấn đề nào khi Caffeine L1 đã có TTL?
2. Redis tracking theo key biết client cần invalidation sau hoạt động nào?
3. Khác biệt cơ bản giữa default tracking và `BCAST PREFIX` là gì?
4. Lợi ích và chi phí của BCAST khi namespace có rất nhiều writes?
5. `CLIENT CACHING YES` dùng trong mode nào và tại sao connection affinity quan trọng?
6. `OPTOUT` giúp giảm tracking metadata trong tình huống nào?
7. `NOLOOP` có thể khiến một bản local bị stale do self-write như thế nào?
8. RESP3 push khác RESP2 `REDIRECT` ở cách client nhận notifications ra sao?
9. Vì sao Redis `PING` thành công chưa chứng minh listener tracking đang hoạt động?
10. Sau Redis connection lost, vì sao phải clear/revalidate L1 thay vì chỉ reconnect?
11. Một request có thể put v20 vào local sau khi listener đã nhận invalidate v20 không? Cách dùng epoch guard?
12. Tại sao global generation guard có thể gây false rejection nhiều hơn per-key guard?
13. Per-key epoch metadata cần quản lý lifecycle để tránh ABA/memory leak ra sao?
14. Khi Redis key K cấp dữ liệu cho nhiều derived cache entries, invalidation K phải xóa những gì?
15. Vì sao một DB commit không có Redis write có thể khiến client tracking không phát tín hiệu?
16. Một consumer group Redis Streams có tự broadcast mọi invalidation tới 12 pods không?
17. Nếu Redis failover sang replica lùi revision, tracking có tự khôi phục version mới nhất từ DB không?
18. Redis Cluster resharding làm phức tạp tracked connections và notifications ở điểm nào?
19. Vì sao `refreshAfterWrite` hoặc TTL ngắn trong Caffeine không phải bảo đảm strict consistency?
20. Những metric nào cho thấy giảm Redis traffic mà không làm tăng stale responses, p99 hoặc DB QPS?

### 21.4. Kết luận và nguyên tắc áp dụng

**Client-side caching** cho phép Caffeine L1 tránh những round trips Redis lặp lại; **Redis `CLIENT TRACKING`** giúp server phát thông báo **vô hiệu hóa theo key hoặc prefix** để JVM biết khi nào không nên tiếp tục tin bản local. Để dùng đúng, bạn phải phân biệt RESP3 push/RESP2 redirect, các lựa chọn per-key/BCAST/OPTIN/OPTOUT/NOLOOP, đảm bảo listener chạy trên đúng connection/topology, và xử lý connection loss bằng cách **không tin cache từ session đã bỏ lỡ invalidations**.

Không một tùy chọn tracking nào tự giải quyết DB transaction, stale source revision, read–invalidate–put, Redis failover hoặc cache stampede sau L1 clear. Hãy kết hợp **canonical keys, immutable snapshots, `freshUntil`/revision, atomic local publication guard, source load budget, domain events/outbox khi cần**, rồi xác minh bằng metrics và fault injection. Khi đó giải pháp **DATA_CACHING** mới thực sự giảm độ trễ, giảm tải Redis/source mà vẫn kiểm soát tính đúng đắn, độ mới và dung lượng.
