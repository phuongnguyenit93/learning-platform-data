# Cache cục bộ, kết nối lại và nguy cơ dữ liệu cũ trong Redis

Trong một nền tảng học trực tuyến, ứng dụng Java liên tục đọc tên khóa học, danh sách bài học, cấu hình tính năng và trạng thái sử dụng. Redis giúp truy cập nhanh, nhưng nếu mỗi request vẫn phải gọi Redis qua mạng, chi phí round trip, kết nối và giải mã dữ liệu có thể đáng kể. **Client-side caching** cho phép giữ bản sao một số giá trị Redis ngay trong bộ nhớ ứng dụng, thường gọi là **cache L1**. Khi L1 có dữ liệu hợp lệ, Java không cần gửi lại `GET` cho Redis.

Vấn đề là **L1 không tự thay đổi khi Redis thay đổi**. Nếu một instance Java sửa key, Redis hết hạn key, hoặc kết nối bị ngắt đúng lúc có invalidation, instance khác có thể tiếp tục trả dữ liệu cũ. Đây là lỗi về **tính đúng đắn**, không chỉ là vấn đề hiệu năng.

Bài thuộc chương **Pipeline và cache máy khách** của mô-đun `DATABASE_ENGINE_KEY_VALUE_REDIS`. Mục tiêu là hiểu cơ chế `CLIENT TRACKING` và thông báo làm mất hiệu lực cache, phân biệt RESP3/RESP2, biết xử lý reconnect/failover, ngăn race giữa phản hồi đọc và invalidation, kết hợp TTL, bộ nhớ và Redis Cluster, đồng thời vận dụng vào Java và các bài lab tự kiểm chứng.

**Nguyên tắc chính:** Cache cục bộ là **bản sao có điều kiện**, không tự động là nguồn sự thật. Khi không thể xác nhận bản sao còn hợp lệ, ứng dụng phải bỏ qua hoặc vô hiệu hóa nó theo hợp đồng nhất quán đã chọn.

## 1. Cache L1, Redis L2 và nguồn dữ liệu có thẩm quyền

```text
                  HTTP request
                       |
                Java API instance A
                 ┌──────────────┐
                 │ L1 in-memory │  Caffeine / cache trong JVM
                 └──────┬───────┘
                        │ cache miss
                        ▼
                   Redis (L2)
                        │
            Cache-aside / cập nhật từ nguồn
                        ▼
               PostgreSQL / nguồn chính

Java API instance B có cache L1 riêng, dù truy cập cùng Redis.
```

| Lớp | Vai trò | Cách phát hiện thay đổi |
| --- | --- | --- |
| L1 tại JVM | Trả nhanh những key thường đọc, tránh network | TTL cục bộ, invalidation, version |
| Redis | Lưu key/value dùng chung giữa nhiều instance | Thực thi lệnh ghi, hết hạn, eviction |
| Database hoặc nguồn nghiệp vụ | Quản lý trạng thái có thẩm quyền nếu kiến trúc có | Transaction/commit, event hoặc CDC |

Trong một số hệ thống, Redis chính là kho dữ liệu chủ yếu. Tuy nhiên, việc Redis được dùng làm cache không cho phép kết luận L1 và Redis đã đồng bộ với database. Phải xác định rõ **nguồn nào quyết định đúng/sai** của một thao tác nghiệp vụ.

Từ vựng:

- **Cache hit:** Java trả giá trị từ L1, không truy cập Redis.
- **Cache miss:** cần đọc Redis hoặc nguồn khác.
- **Stale:** L1 chứa giá trị không còn phù hợp với trạng thái mới nhất mà nghiệp vụ đòi hỏi.
- **Invalidation:** xóa hoặc đánh dấu bản sao là không hợp lệ.
- **Refresh:** lấy lại dữ liệu từ Redis để nạp L1.
- **Generation/epoch:** phiên bản của một vòng đời kết nối/tracking; dùng để vô hiệu hóa những entry cũ.

## 2. Dữ liệu cũ xuất hiện như thế nào?

Ví dụ giá khóa học:

```text
T0: Redis course:42:price = "100"
T1: Java A GET -> "100", đưa vào L1
T2: Java B SET course:42:price "120"
T3: Java A trả L1 "100" dù Redis đã là "120"
```

```mermaid
sequenceDiagram
    participant A as Java A và L1
    participant R as Redis
    participant B as Java B
    A->>R: GET price
    R-->>A: "100"
    Note over A: L1 = "100"
    B->>R: SET price "120"
    R-->>B: OK
    Note over A: Không nhận hoặc bỏ qua invalidation
    A-->>A: Cache hit = "100" (stale)
```

Nếu chỉ dùng local TTL 5 phút, giá cũ có thể tồn tại gần 5 phút. Nguy cơ đặc biệt cao khi nhiều JVM ghi chung Redis, một key bị xóa/hết hạn, replica có replication lag hoặc client mất đường nhận thông báo invalidation.

**Không đồng nhất tỷ lệ cache hit cao với chất lượng cache.** Một L1 ngừng nhận invalidation có thể hit 99% nhưng trả sai dữ liệu trong gần như mọi request liên quan.

## 3. Redis server-assisted client-side caching

Redis hỗ trợ **server-assisted client-side caching** từ Redis 6. Khi client bật tracking, server có thể theo dõi các key được đọc và gửi **invalidation** nếu các key phù hợp bị thay đổi.

```mermaid
flowchart LR
    A["Java + L1"] -->|"CLIENT TRACKING ON"| R["Redis"]
    A -->|"GET course:42"| R
    R -->|"value, tracking metadata"| A
    B["Other writer"] -->|"SET / DEL / expire"| R
    R -->|"Invalidation: course:42"| A
    A --> C["Evict L1 key, đọc lại khi cần"]
```

Phân công trách nhiệm:

| Thành phần | Có làm gì? | Không tự làm gì? |
| --- | --- | --- |
| Redis server | Ghi nhận key cần tracking, phát thông báo key thay đổi | Không tự xóa object trong Java heap |
| Java Redis client | Nhận/phân loại push hoặc Pub/Sub notification | Không mặc nhiên biết nghiệp vụ có thể stale bao lâu |
| L1 cache | Lưu và xóa giá trị theo chính sách ứng dụng | Không tự đảm bảo luôn khớp Redis |

Tính năng này **khác keyspace notifications** dựa trên cấu hình `notify-keyspace-events`. Không cần biến mọi ứng dụng thành subscriber của mọi event Redis nếu mục tiêu chỉ là tracking những key đã được đọc.

### Điều kiện đúng trước khi cache

1. Server thực sự hỗ trợ `CLIENT TRACKING`.
2. Client có giao thức, listener và quyền cần thiết để nhận invalidation.
3. Tracking được bật **trước** khi đọc những key định đưa vào L1.
4. Connection chưa mất; cache đang ở trạng thái được tin cậy.
5. Có quy tắc xử lý key không tồn tại, TTL, reconnect và event đến trễ.

Chỉ gọi `CLIENT TRACKING ON` mà không triển khai L1, listener, thread safety và lifecycle **không hoàn thành một hệ thống client-side cache**.

## 4. RESP3: thông báo invalidation trên kết nối đọc

RESP3 hỗ trợ **push message**, nghĩa là Redis có thể gửi dữ liệu không gắn với một command/response bình thường. Trong Redis CLI:

```redis
HELLO 3
CLIENT TRACKING ON
CLIENT TRACKINGINFO
GET lab:cache:catalog:course:42
```

- `HELLO 3` chọn giao thức RESP3 cho connection đó.
- `CLIENT TRACKING ON` bật tracking mặc định.
- `CLIENT TRACKINGINFO` mô tả trạng thái tracking của **connection hiện tại**.
- `GET` đọc key và có thể đưa key đó vào tập được server theo dõi.

Nếu một connection khác gọi `SET` hoặc `DEL` key đã theo dõi, Redis gửi thông báo invalidation cho client. Thông báo chủ yếu cho biết **key nào không còn được tin**, không cung cấp tự động một DTO mới của khóa học.

### RESP3 push không phải reply của GET

Ví dụ trong lúc Java pipeline các lệnh:

```text
Command đang chờ: GET key1, GET key2
Frames có thể nhận:
    reply(GET key1)
    push(invalidation key3)
    reply(GET key2)
```

Một client đúng phải phân biệt **push frame** với phản hồi của hai command. Nếu tự viết parser gán mỗi frame nhận được cho command tiếp theo, phản hồi sẽ bị lệch và cache có thể sai. Dùng SDK đã được kiểm thử RESP3 và kiểm tra behavior về push, pipeline, reconnection thay vì tự suy rằng TCP data đến theo từng response độc lập.

## 5. RESP2: REDIRECT tới một listener riêng

RESP2 không hỗ trợ push trên request/response connection theo cùng mô hình RESP3. Redis hỗ trợ chuyển invalidation tới **một connection chuyên nhận thông báo** với `REDIRECT`.

Ba connection trong ví dụ:

| Connection | Vai trò |
| --- | --- |
| N | Nhận invalidation, subscribe channel của Redis tracking |
| A | Đọc dữ liệu và bật tracking redirect về N |
| B | Thay đổi key để kiểm chứng |

Trên connection **N**:

```redis
CLIENT ID
SUBSCRIBE __redis__:invalidate
```

Ghi lại **ID thật** trước khi `SUBSCRIBE`. Sau subscribe, connection N chuyên xử lý message. Trên connection **A**, thay placeholder thành ID nhận được:

```text
CLIENT TRACKING ON REDIRECT <id-cua-N>
GET lab:cache:catalog:course:42
```

Trên connection **B**:

```redis
SET lab:cache:catalog:course:42 "Redis nâng cao"
```

N sẽ nhận thông báo invalidation nếu các điều kiện tracking phù hợp. Listener bị đóng, ID không còn tồn tại hoặc redirect chưa đăng ký đúng đều khiến **đường invalidation không còn đáng tin**. Trong các trường hợp đó, phải đánh dấu cache L1 tương ứng là không hợp lệ; không chỉ reconnect A rồi giữ lại mọi giá trị cũ.

Channel `__redis__:invalidate` phục vụ cơ chế client tracking trong chế độ này, **không phải** bằng chứng đã bật keyspace notifications cho toàn Redis.

## 6. Các chế độ TRACKING: mặc định, BCAST, OPTIN, OPTOUT, NOLOOP

| Chế độ | Ý nghĩa | Đánh đổi |
| --- | --- | --- |
| `CLIENT TRACKING ON` | Theo dõi các key được đọc phù hợp trên connection | Redis quản lý thông tin tracking |
| `CLIENT TRACKING ON BCAST` | Phát invalidation theo mode broadcast | Có thể phát nhiều thông báo |
| `BCAST PREFIX prefix` | Giới hạn broadcast theo **tiền tố key** | Prefix rộng có thể gây tải và lộ key name |
| `CLIENT TRACKING ON OPTIN` | Chỉ tracking khi client chủ động đánh dấu đọc | Cần phối hợp `CLIENT CACHING YES` |
| `CLIENT TRACKING ON OPTOUT` | Mặc định tracking, có thể loại trừ một lệnh | Cần phối hợp `CLIENT CACHING NO` |
| `NOLOOP` | Không tự invalidation cho ghi từ chính connection đó | Write path phải cập nhật/xóa L1 |
| `CLIENT TRACKING OFF` | Ngừng tracking | Không tiếp tục tin các entry đã phụ thuộc tracking |

### 6.1. BCAST và PREFIX

```redis
CLIENT TRACKING ON BCAST PREFIX lab:cache:catalog:
```

Chế độ này thông báo về những key khớp prefix phù hợp, **không chỉ những key connection đã GET trước đó**. `PREFIX` khớp **tiền tố chuỗi**, không phải glob `*` hoặc biểu thức `SCAN MATCH`. Chọn namespace cụ thể, đặc biệt trong hệ thống nhiều tenant; `PREFIX lab:cache:` quá rộng có thể tạo nhiều thông báo không hữu ích.

### 6.2. OPTIN / OPTOUT

```redis
CLIENT TRACKING ON OPTIN
CLIENT CACHING YES
GET lab:cache:catalog:course:42
```

Ở `OPTIN`, `CLIENT CACHING YES` đánh dấu lệnh đọc thích hợp **tiếp theo** để được tracking; không có nghĩa mọi GET sau này sẽ được tracking vĩnh viễn. Ở `OPTOUT`, `CLIENT CACHING NO` dùng để loại trừ lệnh đọc tiếp theo. Trong Java, đặc biệt với pipeline, phải giữ đúng trình tự các lời gọi trên **cùng connection**.

### 6.3. NOLOOP dễ khiến client tự trả stale

Nếu A đọc `price = 100` vào L1, rồi **chính connection A** gọi `SET price 120` khi tracking có `NOLOOP`, Redis có thể **không gửi invalidation trở lại connection A**. Java phải tự:

- cập nhật L1 thành 120 sau khi ghi thành công **nếu đủ cơ sở**;
- hoặc xóa entry để lần sau đọc lại;
- nếu timeout khiến không rõ lệnh ghi đã chạy chưa, xóa entry thay vì giữ giá trị không xác nhận.

Không bật `NOLOOP` chỉ với suy nghĩ “giảm message” mà bỏ qua đường tự ghi của ứng dụng.

## 7. Mất kết nối: invalidation có thể bị bỏ lỡ

```text
T0: Client A tracking key, GET -> "v1", lưu L1
T1: Connection A disconnect
T2: Client B SET key "v2"
T3: Redis không thể gửi invalidation cho A đang offline
T4: A reconnect thành công
T5: A vẫn trả "v1" nếu chưa xóa L1 -> STALE
```

```mermaid
sequenceDiagram
    participant A as Java A với L1
    participant R as Redis
    participant B as Java B
    A->>R: GET key với tracking
    R-->>A: "v1"
    Note over A: L1 lưu "v1"
    Note over A,R: Mất kết nối
    B->>R: SET key "v2"
    R-->>B: OK
    Note over A: Không nhận invalidation lúc offline
    A->>R: Reconnect + TRACKING ON
    R-->>A: OK
    Note over A: L1 cũ vẫn sai nếu không invalidate
```

**Reconnect không đảm bảo phát lại toàn bộ invalidation đã mất.** Connection mới không biến một bản sao L1 cũ trở nên đúng. `PING = PONG` chỉ chứng minh đường mạng đã hoạt động, không chứng minh key không bị thay đổi trong khoảng gián đoạn.

### Quy trình khôi phục an toàn

1. Khi connection nhận invalidation bị mất, **đánh dấu L1 tương ứng không tin cậy**.
2. Tăng **generation** hoặc xóa toàn bộ entry cũ (invalidate all).
3. Tạo lại connection; nếu RESP2 thì tạo lại listener và xác lập `REDIRECT` với client ID mới.
4. Đăng ký `CLIENT TRACKING` và xác nhận đường nhận notification đã sẵn sàng.
5. Chỉ đưa client về trạng thái `READY` và cache những lần đọc mới sau bước 4.
6. Khi listener lại bị lỗi, lặp quy trình; không giữ cache cũ để “tận dụng hit rate”.

Với cache lớn, **generation/epoch** giúp vô hiệu hóa logic toàn bộ entry thế hệ cũ, tránh phụ thuộc vào việc xóa từng key trong một vòng lặp. Tuy nhiên phải kiểm soát memory để giá trị cũ cuối cùng vẫn được giải phóng.

## 8. Mô hình trạng thái kết nối và chính sách trả L1

```text
DISCONNECTED
    |
    v
TRACKING_SETUP (tạo listener/RESP3, bật tracking)
    |
    v
READY (được cache các lần đọc mới)
    |
    | network failure / listener error / failover
    v
DEGRADED (invalidate generation, không trả L1 cũ)
    |
    +----> DISCONNECTED / reconnect
```

| Trạng thái | Có được trả L1 cũ không? | Hành vi khuyến nghị |
| --- | --- | --- |
| READY | Có, nếu entry còn hợp lệ | Hit/miss theo TTL và invalidation |
| TRACKING_SETUP | **Không** | Chờ sẵn sàng hoặc đọc trực tiếp không cache |
| DEGRADED | **Không mặc định** | Bỏ L1 cũ; fallback theo hợp đồng nghiệp vụ |
| DISCONNECTED | **Không mặc định** | Trả lỗi, nguồn khác hoặc stale-if-error có giới hạn |

Một số dữ liệu **không nhạy cảm** như danh mục khóa học có thể cho phép *stale-if-error* trong tối đa 30 giây khi Redis gián đoạn. Nếu làm vậy phải định nghĩa rõ độ cũ tối đa, metric, thông tin trạng thái và thời điểm ngừng trả stale. **Không áp dụng mặc định** cho giá thanh toán, quyền truy cập, thu hồi token hay số dư.

## 9. Race: GET cũ hoàn tất sau invalidation

Một lỗi tinh vi có thể xảy ra dù connection không mất:

```text
T1: Java bắt đầu GET key, L1 miss
T2: Redis đã gửi reply "v1", Java callback còn chờ xử lý
T3: Client khác SET key "v2"
T4: Java xử lý invalidation, xóa key khỏi L1
T5: Callback GET cũ chạy, cache.put(key, "v1")
T6: L1 bị tái nạp dữ liệu cũ sau invalidation
```

**Chỉ gọi `cache.invalidate(key)` trong listener là chưa đủ** nếu request đọc đang thực thi vẫn có quyền `put` vô điều kiện.

### Generation và phiên bản invalidation của từng key

Trước khi gửi GET, ghi nhận:

- `generation` hiện tại của đường tracking;
- `keyVersion`: số tăng mỗi lần Java xử lý invalidation tương ứng.

Sau GET, chỉ cache kết quả nếu:

```text
state == READY
và generation == generation lúc gửi GET
và keyVersion == keyVersion lúc gửi GET
```

**Bước kiểm tra điều kiện và `cache.put` phải phối hợp nguyên tử** với callback invalidation, ví dụ qua lock/CAS phù hợp. Nếu kiểm tra version xong rồi callback khác xóa key trước khi `put`, lỗi race có thể lặp lại.

```mermaid
flowchart TD
    A["L1 miss"] --> B["Lưu generation + keyVersion"]
    B --> C["GET qua connection tracking"]
    C --> D{"Generation/keyVersion còn đúng?"}
    D -->|"Không"| E["Không cache reply; đọc lại nếu cần"]
    D -->|"Có"| F["Check + put cùng lock/CAS"]
    F --> G["Entry mới trong L1"]
    H["Push invalidation"] --> I["Tăng keyVersion, xóa L1"]
    I --> D
```

Đây là cách tránh **tái cache giá trị đã biết bị invalidated**, không phải bảo đảm đọc tuyến tính tuyệt đối. Giữa thời điểm server thay đổi key và lúc Java nhận notification vẫn tồn tại khoảng trễ. Với thao tác yêu cầu tính mới chặt chẽ, **không đưa quyết định nghiệp vụ dựa vào L1**.

## 10. TTL Redis, local TTL và negative caching

Redis có TTL ở cấp key, nhưng Java L1 có TTL riêng:

```redis
SET lab:cache:catalog:course:42 "Redis cơ bản" EX 60
TTL lab:cache:catalog:course:42
GET lab:cache:catalog:course:42
```

Nếu Redis key hết hạn sau 60 giây mà L1 còn giữ bản sao 5 phút, bản sao có thể trở nên stale nếu invalidation không tới/không được xử lý.

| Cơ chế | Bảo vệ gì? | Không bảo đảm |
| --- | --- | --- |
| `EXPIRE` / `SET EX` | Tuổi Redis key | Không đặt TTL cho Java Map |
| TTL cục bộ | Giới hạn tuổi L1 | Không biết ngay Redis bị sửa sớm |
| Tracking invalidation | Báo key thay đổi theo cấu hình | Không bảo đảm client luôn online |
| Maximum size | Giới hạn Java heap | Không làm dữ liệu mới hơn |
| Generation/keyVersion | Chặn giá trị cũ vượt qua reconnect/invalidation | Không tự xác thực nguồn nghiệp vụ |

**Phương án kết hợp:** dùng local TTL ngắn như tuyến phòng thủ bổ sung, tracking để xóa sớm khi có thay đổi, flush generation khi mất kết nối và chỉ nạp L1 khi tracking đang sẵn sàng.

### Negative cache: lưu cả kết quả nil

L1 có thể cache “key không tồn tại” để giảm số lần truy vấn một ID không hợp lệ:

```text
GET course:999 -> nil
L1 ghi "không tồn tại"
Client B tạo course:999
Nếu L1 vẫn giữ negative cache -> API báo thiếu sai
```

Hãy phân biệt **nil Redis**, **chuỗi rỗng** và **giá trị thực**. Kiểm thử trường hợp GET key vắng mặt rồi client khác tạo key, quan sát tracking/invalidation; nếu dùng negative cache, nên áp TTL ngắn và chính sách làm mất hiệu lực phù hợp.

## 11. Dữ liệu nào có thể cache cục bộ?

| Dữ liệu | L1 có phù hợp? | Điều kiện |
| --- | --- | --- |
| Tên, mô tả khóa học công khai | Thường có | Cho phép stale ngắn, có invalidation |
| Danh sách hình ảnh, metadata catalog | Thường có | Local TTL + max-size + kiểm thử reconnect |
| Feature flag ít nhạy cảm | Có thể | Định nghĩa thời gian lan truyền thay đổi |
| Trạng thái khóa tài khoản, quyền truy cập | Rất thận trọng | Có thể phải đọc nguồn có thẩm quyền |
| Giá thanh toán, tồn kho, số chỗ còn lại | **Không** dùng L1 làm căn cứ commit | Kiểm tra điều kiện khi ghi bằng cơ chế nguyên tử |
| Số dư và giao dịch tài chính | Không làm nguồn quyết định | Ledger/database giao dịch |
| Dashboard thống kê | Thường có | Có timestamp cập nhật, chấp nhận độ trễ |

Ví dụ UI có thể hiển thị “còn 1 chỗ” từ L1 nếu sản phẩm chấp nhận, nhưng thao tác đăng ký thành công phải dựa trên **kiểm tra và cập nhật có tính nguyên tử** tại nguồn phù hợp (lệnh Redis, Lua/Functions, transaction database), không phải một lần GET cũ của Java.

## 12. Java: kiến trúc cache có generation và listener

Jedis, Lettuce và Spring Data Redis có mức hỗ trợ RESP3, push handler, `CLIENT TRACKING` và Redis Cluster khác nhau theo phiên bản. Đoạn dưới là **pseudocode minh họa**, không phải mã Java biên dịch nguyên xi:

```java
class TrackedL1Cache {
    enum State { DISCONNECTED, TRACKING_SETUP, READY, DEGRADED }

    State state = State.DISCONNECTED;
    long generation = 0;
    Cache<Key, Entry> cache = boundedCacheWithTtl();
    Map<Key, Long> keyVersions = new HashMap<>();

    synchronized void onConnectionLost() {
        generation++;
        state = State.DEGRADED;
        cache.invalidateAll();
    }

    void onConnectionReady(RedisConnection connection) {
        synchronized (this) {
            generation++;
            state = State.TRACKING_SETUP;
            cache.invalidateAll();
        }
        connection.enableResp3PushHandlerAndTracking();
        synchronized (this) {
            state = State.READY; // chỉ sau khi tracking thực sự sẵn sàng
        }
    }

    synchronized void onInvalidation(Key key) {
        keyVersions.merge(key, 1L, Long::sum);
        cache.invalidate(key);
    }

    Value read(Key key) {
        long g, kv;
        synchronized (this) {
            if (state != State.READY) return fallbackWithoutL1OrFail(key);
            Entry hit = cache.getIfPresent(key);
            if (hit != null) return hit.value();
            g = generation;
            kv = keyVersions.getOrDefault(key, 0L);
        }

        Value value = redisGet(key); // gọi mạng ngoài lock
        synchronized (this) {
            if (state == State.READY && generation == g &&
                keyVersions.getOrDefault(key, 0L) == kv) {
                cache.put(key, new Entry(value));
            }
        }
        return value;
    }
}
```

**Các class/method trên chỉ là placeholder kiến trúc.** Code thực cần xử lý null/negative cache, cleanup keyVersions tránh tăng Map vô hạn, sự kiện out-of-order, listener không sẵn sàng, nhiều connection, timeout, retry và thread safety của SDK. Không giữ lock trong lúc chờ network.

**Hai ranh giới phải đồng bộ:** (1) invalidation với thao tác kiểm tra-version/put vào L1; (2) connection-loss với việc dùng L1 cũ. Nếu không, callback đọc chậm vẫn có thể tái đưa dữ liệu lỗi thời vào cache.

## 13. Bảo vệ bộ nhớ, cache stampede và tốc độ khôi phục

Khi reconnect và invalidate toàn bộ L1, hàng trăm request có thể đồng loạt đọc một key nóng:

```text
Reconnect -> invalidateAll
100 HTTP requests đồng thời GET course:42
Nếu không phối hợp -> 100 lần GET Redis
```

Các biện pháp phù hợp:

1. **Single-flight:** chỉ một request fetch một key, các request khác chờ chung future khi hợp đồng nghiệp vụ cho phép.
2. **Max-size/max-weight:** tránh JVM cache mọi key và mọi payload kích thước không giới hạn.
3. **Local TTL + jitter:** giảm nhiều entry hết hạn cùng lúc.
4. **Warm-up có giới hạn:** nạp những key thực sự nóng, tránh pipeline hàng triệu key sau reconnect.
5. **Backpressure/rate-limit:** giới hạn số request fetch đồng thời.
6. **Timeout và circuit breaker có hợp đồng rõ:** không dùng stale vô hạn chỉ để tăng availability.

| Rủi ro | Hệ quả | Cách phòng ngừa |
| --- | --- | --- |
| L1 quá lớn | OOM, GC dài | Bounded cache, weight |
| Listener chậm | Invalidation đến muộn, stale tăng | Queue bounds, metric lag, DEGRADED khi mất bảo đảm |
| Reconnect hàng loạt JVM | Redis bị dồn cache miss | Jitter, single-flight, warm-up |
| BCAST prefix rộng | Quá nhiều invalidation | Giảm phạm vi prefix |
| Value/DTO cực lớn | Nặng heap và deserialize | Giới hạn kích thước cache |
| Cache key thiếu tenant | Rò rỉ dữ liệu chéo tenant | Namespace và quyền truy cập |

## 14. Kết hợp pipelining với L1

**Pipelining** giảm số lần chờ mạng khi phải gửi nhiều lệnh Redis; **client-side caching** giảm **số lệnh cần gửi** khi cache hit.

Một request cần 50 khóa học:

1. Tra L1 theo tenant + course ID: 30 hit, 20 miss.
2. Pipeline 20 `GET` còn thiếu tới Redis.
3. Nhận reply của 20 GET đúng thứ tự command và phân biệt RESP3 push frame.
4. Chỉ đưa reply vào L1 khi generation và keyVersion chưa thay đổi.
5. Trả kết quả theo hợp đồng độ mới; không giả định toàn bộ 50 giá trị là **một snapshot transaction**.

| Kỹ thuật | Tối ưu chính | Không cung cấp |
| --- | --- | --- |
| Pipeline | Giảm RTT nhiều lệnh | Không tự tạo L1, không có atomicity đa lệnh |
| Local cache | Giảm Redis GET khi hit | Không tự xử lý invalidation |
| `CLIENT TRACKING` | Gửi tín hiệu dữ liệu đã thay đổi | Không tự xóa cache của Java |

**Lệnh/reply giữ thứ tự trên một connection**, nhưng push invalidation là message ngoài luồng request/response. Trong Redis Cluster với nhiều node, không có một thứ tự toàn cục tự nhiên giữa các connection. Pipeline không biến các GET thành một transaction ngăn writer khác chen giữa.

## 15. Redis Cluster, replica, failover và quyền truy cập

### Cluster và chuyển node

Redis Cluster phân tán các key theo hash slot. Client cluster-aware có thể mở **nhiều connection** tới những node khác nhau, nên việc tracking và reconnect phải được thiết kế theo **mỗi connection/nút có liên quan**, không chỉ một TCP socket toàn ứng dụng.

Khi failover, reshard hoặc `MOVED`/`ASK`:

- Connection tracking cũ có thể mất hiệu lực.
- Client phải đăng ký lại tracking trên các đường đọc mới.
- Những giá trị L1 được nạp theo generation cũ cần bị vô hiệu hóa nếu không còn đảm bảo invalidation.
- Các cơ chế tracking/notification đa node phải được kiểm chứng trên đúng bản Redis/client đang dùng.

Đừng suy rằng một cuộc thử trên Redis standalone chứng minh đầy đủ behavior trong Cluster.

### Replication lag

```text
Primary: price = 120
Replica: price = 100 (chưa replicate kịp)
Java L1 miss -> GET replica -> 100 -> cache vào L1
```

Ngay cả khi Java xử lý tracking tốt, **một lần đọc từ replica vẫn có thể cũ**. Nếu cần read-your-writes hoặc quyết định nghiệp vụ chính xác, dùng đường đọc/phiên bản phù hợp và xác định nguồn có thẩm quyền; tracking không thay thế mô hình consistency của replication.

### Bảo mật và namespace

```text
Không đủ: localCache["course:42"]
Tốt hơn:  localCache["tenant:acme:course:42:v1"]
```

Tách tenant trong namespace và nếu cần cả thông tin scope người dùng/role. `CLIENT TRACKING`/BCAST có thể tiết lộ **tên key** qua invalidation; không log tùy ý những tên nhạy cảm hoặc dùng tracking như cơ chế phân quyền.

## 16. Metric và chẩn đoán

Đừng chỉ đo tỷ lệ hit:

| Metric | Ý nghĩa |
| --- | --- |
| L1 hit/miss, size/weight | Hiệu quả và chi phí heap |
| Tracking ready/disconnected | Có đường nhận invalidation đáng tin không |
| Invalidation received/processed | Listener có xử lý liên tục không |
| Reconnect/failover count | Tần suất chuyển generation |
| Cache flush after reconnect | Có bỏ giá trị thế hệ cũ không |
| Dropped in-flight GET | Số reply bị loại vì invalidation/generation đổi |
| L1 entry age/freshness | Mức độ cũ của cache |
| Redis GET và API p95/p99 | Hiệu quả thật trên người dùng |
| Stale-read incidents | Chênh lệch với Redis/nguồn có thẩm quyền |
| Listener backlog, JVM GC, memory | Nguy cơ nhận invalidation quá chậm |

Một số lệnh Redis CLI:

```redis
INFO server
INFO clients
INFO stats
CLIENT TRACKINGINFO
CLIENT ID
TYPE lab:cache:catalog:course:42
TTL lab:cache:catalog:course:42
GET lab:cache:catalog:course:42
```

`CLIENT TRACKINGINFO` chỉ cho biết tracking của **connection đang gọi**, không phải kết nối Java khác. `CLIENT LIST` có thể giúp điều tra connection khi có quyền, nhưng chứa metadata mạng và cần sử dụng thận trọng. Server metric không tự chứng minh một invalidation đã được **Java xử lý**; cần metric ở listener.

## 17. Lab Redis CLI: nhận invalidation và mô phỏng reconnect

Chỉ chạy trên Redis **riêng cho thực hành**. CLI có thể hiển thị RESP3 push bất đồng bộ theo cách khác nhau tùy phiên bản; nếu không thấy ngay trên màn hình, kiểm tra CLI và cách xử lý socket, không kết luận Redis chắc chắn không phát invalidation.

### Bước A — Tạo Redis lab và hai connection

```bash
docker pull redis:7.4
docker run --name redis-client-cache-lab --rm -d redis:7.4
docker exec redis-client-cache-lab redis-cli PING
```

Container không publish Redis port ra host. Mở **hai terminal**, chạy ở mỗi terminal:

```bash
docker exec -it redis-client-cache-lab redis-cli -3
```

`-3` chọn RESP3 ở những phiên bản redis-cli hỗ trợ. Nếu CLI của bạn khác, xem `redis-cli --help` hoặc gửi `HELLO 3` trên connection phù hợp.

### Bước B — A theo dõi key, B sửa giá trị

**Terminal B**:

```redis
SET lab:cache:catalog:course:42 "v1"
```

**Terminal A**:

```redis
CLIENT TRACKING ON
CLIENT TRACKINGINFO
GET lab:cache:catalog:course:42
```

GET trả `"v1"`. Giả sử một JVM tương ứng đã lưu `v1` trong L1.

**Terminal B**:

```redis
SET lab:cache:catalog:course:42 "v2"
```

**Terminal A** quan sát invalidation nếu CLI hiển thị, rồi:

```redis
GET lab:cache:catalog:course:42
```

GET trực tiếp Redis trả `"v2"`. Redis CLI **không tự xây Java L1**; ứng dụng sẽ vẫn trả `v1` nếu listener không xóa bản sao.

### Bước C — Negative cache: key được tạo sau khi GET nil

**Terminal A**:

```redis
GET lab:cache:catalog:new-course
```

Kết quả nil. **Terminal B**:

```redis
SET lab:cache:catalog:new-course "new"
```

**Terminal A** kiểm tra notification và đọc lại:

```redis
GET lab:cache:catalog:new-course
```

Kết quả mới là `"new"`. Nếu L1 cache nil một cách vô hạn, API có thể báo thiếu khóa học dù Redis đã tạo xong.

### Bước D — BCAST với PREFIX

**Terminal A**:

```redis
CLIENT TRACKING OFF
CLIENT TRACKING ON BCAST PREFIX lab:cache:catalog:
CLIENT TRACKINGINFO
```

**Terminal B**:

```redis
SET lab:cache:catalog:course:99 "BCAST test"
SET lab:cache:private:secret "outside-prefix"
```

Thông báo BCAST của A chỉ liên quan prefix `lab:cache:catalog:`, không bao gồm `lab:cache:private:`. Không chọn prefix quá rộng trên Redis nhiều tenant.

### Bước E — NOLOOP: tự ghi nhưng không tự invalidation

**Terminal A**:

```redis
CLIENT TRACKING OFF
CLIENT TRACKING ON NOLOOP
GET lab:cache:catalog:course:42
SET lab:cache:catalog:course:42 "v3"
GET lab:cache:catalog:course:42
```

Lệnh GET trực tiếp vẫn trả `v3`, vì CLI luôn đọc Redis. Một cache L1 thực phải tự cập nhật/xóa key khi connection của nó ghi; không trông đợi `NOLOOP` gửi invalidation trở lại.

### Bước F — Mất kết nối, writer đổi dữ liệu, rồi kết nối lại

**Terminal A**:

```redis
QUIT
```

Khi A offline, **terminal B**:

```redis
SET lab:cache:catalog:course:42 "v4"
```

Mở lại terminal A bằng `redis-cli -3` mới rồi:

```redis
CLIENT TRACKING ON
GET lab:cache:catalog:course:42
```

Redis trả `v4`. Nếu đây là một JVM vẫn giữ L1 `v3` từ trước disconnect, **chỉ bật lại tracking chưa đủ**: phải invalidate generation trước khi phục vụ cache hit.

### Bước G — TTL và dọn chính xác key lab

**Terminal B**:

```redis
SET lab:cache:catalog:ttl "temporary" EX 5
TTL lab:cache:catalog:ttl
```

**Terminal A**:

```redis
GET lab:cache:catalog:ttl
```

Sau khi Redis key hết hạn, server không còn `temporary`; ứng dụng phải có chính sách tracking/local TTL tránh giữ dữ liệu cũ.

Dọn đúng key thử nghiệm:

```redis
UNLINK lab:cache:catalog:course:42 lab:cache:catalog:course:99 lab:cache:catalog:new-course lab:cache:catalog:ttl lab:cache:private:secret
```

Không dùng `FLUSHDB`/`FLUSHALL` trên Redis chia sẻ. Kết thúc CLI bằng `QUIT` và chỉ dừng container lab do bạn tạo bằng `docker stop redis-client-cache-lab` từ terminal host.

## 18. Sự cố thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân có thể | Cách khắc phục |
| --- | --- | --- |
| L1 trả v1 dù Redis đã v2 | Tracking chưa bật/không nhận push | Kiểm tra `CLIENT TRACKINGINFO` và listener |
| Reconnect xong nhưng cache stale | Giữ L1 của connection cũ | Invalidate generation cũ trước khi READY |
| Cache bị invalidated rồi lại có v1 | Callback GET cũ put sau invalidation | Version + check-and-put nguyên tử |
| Redis CLI không hiện invalidation | RESP2/CLI không xử lý push như mong đợi | RESP3, kiểm tra client, socket và listener |
| RESP2 listener không nhận notification | Sai REDIRECT ID hoặc channel subscribe | Xác minh listener và `__redis__:invalidate` |
| BCAST gây quá nhiều thông báo | PREFIX quá rộng | Thu hẹp namespace |
| OPTIN không tracking | Thiếu `CLIENT CACHING YES` ngay trước read | Kiểm tra trình tự command trên connection |
| NOLOOP và giá cũ ở chính client ghi | Write path không cập nhật L1 | Invalidate/update L1 sau ghi |
| Key hết TTL nhưng L1 vẫn trả giá trị | Local TTL dài hoặc mất notification | Local TTL hợp lý, invalidate khi reconnect |
| Negative cache báo không tồn tại mãi | Không xử lý key được tạo mới | Tracking + TTL ngắn cho nil |
| Cluster failover làm L1 không nhất quán | Node/connection tracking đã đổi | Re-register và invalidate generation |
| Đọc replica vẫn cũ dù L1 miss | Replication lag | Đọc nguồn đúng yêu cầu consistency |
| Sau flush L1 Redis tăng tải | Cache stampede | Single-flight, warm-up vừa đủ, backpressure |
| Rò dữ liệu tenant | Cache key thiếu tenant/scope | Phân vùng namespace, kiểm soát ACL |

### Checklist áp dụng vào Java

- Xác định nguồn sự thật và **mức stale được phép** cho từng loại dữ liệu.
- Bật tracking trên đúng connection **trước** lần đọc đưa vào L1.
- Dùng RESP3 push handler hoặc RESP2 listener + REDIRECT đúng cách.
- Xử lý invalidation cả khi key đang tồn tại lẫn negative cache.
- Khi listener lỗi, disconnect, reconnect hoặc failover: **vô hiệu hóa L1 thế hệ cũ**.
- Bảo vệ race giữa GET bất đồng bộ và invalidation bằng generation/version + put có đồng bộ.
- Nếu dùng NOLOOP, tự xử lý giá trị L1 sau những lệnh ghi của connection đó.
- Kết hợp TTL cục bộ, max-size, single-flight, giới hạn in-flight và metric freshness.
- Không dùng L1 làm căn cứ commit cho quyền truy cập, thanh toán và tồn kho.
- Thử trên đúng Redis Cluster/replica/phiên bản SDK trước khi triển khai.
- Với pipeline RESP3, phân loại **push** khác **command reply**.

## 19. Câu hỏi tự kiểm tra

1. Cache L1 trong JVM khác Redis key ở chỗ nào? Vì sao Redis `SET` không tự sửa Map của Java?
2. `CLIENT TRACKING ON` tự lưu object Java hay chỉ giúp client nhận thông báo cần invalidation?
3. Vì sao RESP3 push không được gán thành reply tiếp theo của pipeline `GET`?
4. Trong RESP2, `CLIENT ID`, `REDIRECT` và `SUBSCRIBE __redis__:invalidate` phối hợp thế nào?
5. `BCAST PREFIX` khác tracking mặc định ở phạm vi và chi phí như thế nào?
6. Với `OPTIN`, khi nào cần `CLIENT CACHING YES`?
7. Vì sao `NOLOOP` đòi hỏi write path tự sửa/xóa cache?
8. Connection mất 10 giây, reconnect xong, `PING` thành công: có được giữ L1 cũ không?
9. Điều gì xảy ra nếu GET v1 hoàn tất **sau** thông báo invalidation v2? Generation và keyVersion giúp gì?
10. TTL cục bộ 5 phút có bảo đảm không trả dữ liệu cũ khi Redis key thay đổi sau 10 giây không?
11. Vì sao cache kết quả nil cũng có thể stale khi key mới được tạo?
12. Khi Redis đang làm cache của database, sự nhất quán giữa L1 và Redis có tự chứng minh database đã đồng bộ chưa?
13. Vì sao replica lag vẫn gây dữ liệu cũ dù client đã có tracking?
14. Khi reconnect khiến 100 request cùng cache miss một key, bạn sẽ giảm tải bằng cách nào?
15. Cache hit rate 99% nhưng giá trị sai thường xuyên: cần đo thêm những chỉ số nào?
16. Pipeline và client-side caching có thể phối hợp thế nào mà không biến nhiều GET thành snapshot nguyên tử?

**Ghi nhớ:** Cache cục bộ giảm số lượt truy cập Redis nhưng có nguy cơ **stale**. `CLIENT TRACKING` gửi thông báo invalidation, còn **ứng dụng Java** phải xóa/đánh dấu L1 và quản lý listener. RESP3 dùng push, RESP2 có thể dùng `REDIRECT`; `BCAST`/`PREFIX`, `OPTIN`/`OPTOUT` và `NOLOOP` thay đổi phạm vi thông báo. **Mất kết nối có thể làm mất invalidation**, nên reconnect phải vô hiệu hóa cache của generation cũ và đăng ký tracking lại. Race giữa GET và invalidation cần version/check-and-put đồng bộ. TTL, memory bound và single-flight bổ trợ cho độ tin cậy nhưng không biến L1 thành nguồn sự thật hoặc một giao dịch.

### Tài liệu tham khảo chính thức

- [Redis client-side caching — tracking và invalidation](https://redis.io/docs/latest/develop/using-commands/client-side-caching/).
- [CLIENT TRACKING — BCAST, PREFIX, NOLOOP, REDIRECT](https://redis.io/docs/latest/commands/client-tracking/).
- [CLIENT CACHING — OPTIN và OPTOUT](https://redis.io/docs/latest/commands/client-caching/).
- [CLIENT TRACKINGINFO — trạng thái connection](https://redis.io/docs/latest/commands/client-trackinginfo/).
- [Redis pipelining — thứ tự phản hồi và gom lệnh](https://redis.io/docs/latest/develop/using-commands/pipelining/).
- [Redis Cluster specification — hash slot, failover](https://redis.io/docs/latest/operate/oss_and_stack/reference/cluster-spec/).
