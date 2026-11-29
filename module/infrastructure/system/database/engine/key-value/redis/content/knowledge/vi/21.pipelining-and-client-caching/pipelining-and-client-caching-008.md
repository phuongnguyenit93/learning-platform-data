# CLIENT TRACKING, thông báo đẩy và các chế độ theo dõi trong Redis

> **Chương:** Pipeline và cache máy khách  
> **Phạm vi:** Redis server-assisted client-side caching, `CLIENT TRACKING`, thông báo invalidation qua RESP3 push hoặc `REDIRECT`, các chế độ mặc định/`OPTIN`/`OPTOUT`/`BCAST`/`PREFIX`/`NOLOOP`; tương tác với pipeline, connection pool, Redis Cluster, Java Jedis và độ nhất quán dữ liệu.  
> **Bối cảnh:** Module `DATABASE_ENGINE_KEY_VALUE_REDIS` tìm hiểu Redis như hệ thống dữ liệu khóa–giá trị với String, Hash, Set, Sorted Set, Streams, TTL, persistence, replication, clustering và Java client. Bài này xem xét việc **giảm số lần gọi Redis bằng cache ngay trong tiến trình ứng dụng**, nhưng vẫn quản lý thay đổi từ các client khác.

Một API Java có thể gọi `GET product:101` hàng nghìn lần trong một phút. Dù Redis xử lý `GET` nhanh, mỗi lần gọi vẫn có chi phí network round-trip, pool, serialization và tải lên server. Ứng dụng có thể giữ bản sao `product:101` trong RAM của JVM để trả nhanh hơn. Vấn đề phát sinh khi service khác sửa `product:101`: làm sao JVM biết bản sao cũ đã hết hiệu lực?

Từ Redis Open Source 6, **client-side caching có sự hỗ trợ của server** dùng cơ chế *tracking* để thông báo cho những client có thể đang giữ dữ liệu cũ. Redis ghi nhận các key mà một kết nối đã đọc, rồi gửi **invalidation notification** khi key thay đổi; client nhận thông báo phải xóa mục tương ứng trong cache cục bộ. Lần đọc kế tiếp truy cập Redis để lấy bản mới.

```text
Java service A             Redis                     Java service B
--------------             -----                     --------------
GET product:101 ----------> Redis trả "book"
Lưu "book" ở local cache
GET product:101 -> trả từ RAM JVM
                                                        SET product:101 "ebook"
                              <-------------------------
Redis gửi invalidate --------> service A xóa local cache
GET product:101 ----------> Redis trả "ebook"
Lưu "ebook" ở local cache
```

**Phải phân biệt:** `CLIENT TRACKING` chỉ kích hoạt cơ chế theo dõi và gửi thông báo phía Redis. Để có *cache thật* ở JVM, ứng dụng hoặc thư viện Jedis phải **lưu kết quả đọc**, xử lý mọi invalidation, xóa khi mất kết nối và kiểm soát rủi ro race condition. Chạy `CLIENT TRACKING ON` trong `redis-cli` **không tự động khiến lần `GET` tiếp theo được trả từ cache máy khách**.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **Redis cache phía server**, **cache cục bộ trong ứng dụng** và cơ chế invalidation của `CLIENT TRACKING`.
2. Thiết lập và kiểm tra `CLIENT TRACKING ON/OFF` trên đúng connection.
3. Giải thích cơ chế invalidation theo key trong chế độ theo dõi thông thường.
4. Phân biệt RESP3 **push message** trên một connection với RESP2 **Pub/Sub qua REDIRECT** trên hai connection.
5. Dùng `CLIENT CACHING YES/NO` đúng cách trong `OPTIN`/`OPTOUT`.
6. Hiểu `BCAST`, `PREFIX` và `NOLOOP` cùng các trade-off CPU, RAM và lượng thông báo.
7. Xác định trường hợp miss, update, expire, eviction, disconnect, failover và flush cache.
8. Tránh race khi lệnh đọc và thông báo invalidation đến trên các kết nối khác nhau.
9. Hiểu sự khác biệt giữa **pipelining** và **client-side caching**.
10. Cấu hình Jedis có RESP3 và `CacheConfig`, kiểm chứng cache hit/invalidation.
11. Lập checklist production cho Redis Open Source, Redis Cloud/Software và Redis Cluster.
12. Đo cache hit rate, traffic, local memory, stale-read risk và chi phí vận hành.

## 2. Ba tầng truy cập dữ liệu thường bị nhầm lẫn

| Tầng | Vị trí dữ liệu | Ví dụ | Lợi ích và giới hạn |
| --- | --- | --- | --- |
| Source of truth | Database nghiệp vụ | PostgreSQL lưu giá/đơn hàng | Giao dịch, ràng buộc và audit |
| Redis server | Redis key-value in-memory | `GET product:101` | Đọc nhanh, nhưng vẫn cần network tới Redis |
| Client-side cache | Heap/cache trong JVM | `client.get("product:101")` trả local | Có thể không cần round-trip; cần invalidation và giới hạn RAM |

`CLIENT TRACKING` nằm ở **ranh giới Redis server ↔ cache JVM**. Nó không tự xác minh rằng dữ liệu Redis đồng bộ với PostgreSQL. Nếu database đã đổi giá nhưng sự kiện cập nhật Redis bị thất lạc, cả Redis và cache JVM đều có thể mang giá cũ.

Tương tự, Redis TTL và local cache TTL khác nhau:
- Redis key TTL quyết định thời điểm key server hết hạn.
- Local cache TTL là biện pháp an toàn ở client, không nhất thiết được Redis cấu hình thay.
- Server-assisted invalidation giảm độ trễ làm mới nhưng không cho phép bỏ mọi chính sách xử lý mất kết nối.

### 2.1. Khi nào client-side cache đáng dùng?

Thường có lợi khi:
- Cùng một key được đọc lặp lại rất nhiều lần trên cùng instance.
- Dữ liệu thay đổi tương đối ít.
- RTT/network hoặc QPS tới Redis là chi phí đáng kể.
- Giá trị đủ nhỏ để cache local trong ngân sách RAM.
- Ứng dụng chấp nhận mô hình invalidation bất đồng bộ, có chiến lược khi mất kết nối.

Không hấp dẫn bằng khi:
- Mọi lần đọc đều trúng key khác nhau, hit rate thấp.
- Key cập nhật liên tục như counter/live scoreboard, tạo nhiều invalidation.
- Client quá nhiều và bản sao local rất lớn.
- Yêu cầu nhất quán tuyệt đối ở từng thao tác nghiệp vụ.
- Đang truy vấn dữ liệu không cacheable bằng client cụ thể.

## 3. Điều kiện phiên bản, protocol và sản phẩm

`CLIENT TRACKING` có trong **Redis Open Source 6.0+**, nhưng khả năng **sử dụng đầy đủ** phụ thuộc sản phẩm, giao thức RESP, client library và cấu hình.

| Môi trường | Tracking server | Nhận thông báo trên cùng connection | REDIRECT/two connections |
| --- | --- | --- | --- |
| Redis Open Source 6.0+ | Có | RESP3 | RESP2 hoặc RESP3 với redirect phù hợp |
| Redis Cloud (database 7.4+) | Có theo khả năng sản phẩm | RESP3 | **Không hỗ trợ REDIRECT** theo tài liệu compatibility |
| Redis Software (database 7.4+) | Có theo khả năng sản phẩm | RESP3 | **Không hỗ trợ REDIRECT** theo tài liệu compatibility |
| Redis cũ hơn hoặc dịch vụ “Redis-compatible” | Chưa chắc | Phải kiểm tra | Phải kiểm tra |
| Jedis CSC tự động | Hỗ trợ từ Jedis 5.2+, tùy client API | Thường yêu cầu RESP3 | Không suy ra từ việc client có lệnh `CLIENT TRACKING` |

Điểm quan trọng từ tài liệu Redis hiện hành: **Jedis built-in client-side caching yêu cầu RESP3**, và để tương thích tốt với Redis Cloud/Software cần database Redis 7.4 trở lên. Server Redis 6 hỗ trợ giao thức tracking nhưng không có nghĩa một phiên bản/edition Jedis hoặc managed Redis bất kỳ sẽ hoạt động như nhau.

Kiểm tra trên đúng endpoint và đúng identity được phép:

```redis
PING
INFO server
COMMAND INFO CLIENT TRACKING
```

`COMMAND INFO` là lệnh Redis tổng quát; với compound command, cách hiển thị phụ thuộc phiên bản. Cách chắc chắn hơn là chạy `CLIENT TRACKING ON` với cấu hình thử trên connection test và xác minh `CLIENT TRACKINGINFO` nếu server 6.2+.

**Không cấp quyền admin rộng** chỉ để bật tracking. `CLIENT TRACKING` thuộc nhóm lệnh liên quan connection, nhưng ACL của service vẫn phải cho phép đúng những lệnh thực tế cần dùng.

## 4. CLIENT TRACKING: cú pháp và phạm vi connection

Cú pháp Redis:

```redis
CLIENT TRACKING ON|OFF [REDIRECT client-id] [PREFIX prefix [PREFIX prefix ...]] [BCAST] [OPTIN] [OPTOUT] [NOLOOP]
```

Ví dụ bật tracking thông thường:

```redis
CLIENT TRACKING ON
```

Bật thành công trả `OK`. Tracking áp dụng cho **connection gửi lệnh này**, tồn tại cho tới khi connection đóng hoặc nhận `CLIENT TRACKING OFF`. Một connection khác trong cùng process Java hoặc cùng pool không tự được bật tracking chỉ vì connection đầu đã bật.

```redis
CLIENT TRACKING OFF
```

Lệnh `OFF` dừng theo dõi; **nếu ứng dụng còn giữ local cache cũ, ứng dụng phải tự flush/disable cache** vì sẽ không nhận invalidation tiếp theo.

### 4.1. Ý nghĩa các option

| Option | Chức năng | Cạm bẫy |
| --- | --- | --- |
| `ON` | Bật tracking trên connection | Không tự tạo local cache |
| `OFF` | Tắt tracking | Cache local phải bị vô hiệu hóa |
| `REDIRECT id` | Chuyển thông báo tới connection có client ID đó | Dùng đúng node, listener sống; không hỗ trợ trong Redis Cloud/Software |
| `BCAST` | Thông báo cho key phù hợp dù connection chưa đọc | Có thể tạo nhiều thông báo không cần |
| `PREFIX prefix` | Giới hạn phạm vi BCAST theo tiền tố | Không phải glob; chỉ dùng với BCAST |
| `OPTIN` | Mặc định không track read; chọn từng lệnh | Cần `CLIENT CACHING YES` ngay trước lệnh đọc |
| `OPTOUT` | Mặc định track read; bỏ qua từng lệnh | Cần `CLIENT CACHING NO` ngay trước lệnh đọc |
| `NOLOOP` | Không gửi invalidation về connection tự sửa key | Cache local phải tự cập nhật/xóa đúng; key có thể bị untrack |

`OPTIN` và `OPTOUT` là hai chính sách loại trừ nhau. Không dùng `PREFIX` không có `BCAST`; không trộn tùy tiện `BCAST` với chế độ opt-in/out nếu server/client không hỗ trợ tổ hợp đó. Khi muốn chuyển chế độ `BCAST` hoặc đổi `OPTIN`/`OPTOUT`, thông thường cần `CLIENT TRACKING OFF` rồi bật lại với cấu hình mới. Hãy flush cache local khi chuyển.

## 5. Chế độ mặc định: Redis chỉ theo dõi key đã đọc

Khi chạy:

```redis
CLIENT TRACKING ON
GET lab:tracking:008:product:101
```

Redis nhớ rằng connection có thể đang cache `lab:tracking:008:product:101`. Khi một connection khác `SET`/`DEL`/cập nhật key ấy, Redis gửi invalidation cho connection đang theo dõi.

Cơ chế:

```mermaid
sequenceDiagram
    participant A as Client A có local cache
    participant R as Redis
    participant B as Client B
    A->>R: CLIENT TRACKING ON
    A->>R: GET lab:tracking:008:item
    R-->>A: v1
    Note over A: Lưu key->v1 trong cache JVM
    A->>A: GET item từ local RAM
    B->>R: SET lab:tracking:008:item v2
    R-->>B: OK
    R-->>A: PUSH invalidate item
    Note over A: Evict cache entry
    A->>R: GET lab:tracking:008:item
    R-->>A: v2
```

**Invalidation không chứa giá trị mới.** Client chỉ được biết dữ liệu đã cũ và phải loại bỏ hoặc đọc lại. Redis không tự “đẩy bản v2” vào local cache.

### 5.1. Redis thường ngừng theo dõi sau một invalidation

Trong chế độ mặc định, khi key bị thay đổi, Redis xóa thông tin tracking của key ấy trong bảng invalidation và thông báo cho các client liên quan. Sau khi client đọc lại key từ Redis, Redis mới ghi nhận lại key đó để gửi lần invalidation kế tiếp.

Điều này quan trọng nếu ứng dụng xóa cache local nhưng **không bao giờ đọc lại Redis** mà vẫn coi local value mới do chính nó tự tính là hợp lệ: server có thể không còn đăng ký client cho lần thay đổi tiếp theo.

### 5.2. Track theo key, không phải theo Java object

Giả sử JVM cache cả:

```text
GET user:42:name
HGET user:42:profile email
MGET product:101 product:102
```

Một thay đổi tới `user:42:profile` có thể yêu cầu invalidation những giá trị local liên quan tới **key Hash ấy**, không chỉ field `email`. Client library cần ánh xạ key Redis ↔ nhiều kết quả lệnh trong local cache, đặc biệt với `MGET` và multi-field responses.

Không diễn giải tracking là hệ thống subscription cho *mỗi field* hoặc một query `FT.SEARCH` phức tạp. Nó chủ yếu gắn với **key được truy cập**.

## 6. RESP3 push: thông báo bất đồng bộ trên cùng connection

**RESP3** bổ sung kiểu **push message** để Redis có thể gửi sự kiện không phải response trực tiếp của lệnh hiện tại. Với RESP3, kết nối đọc dữ liệu có thể nhận cả phản hồi lệnh và thông báo invalidation.

Ví dụ tương tác trên Redis test:

**Terminal A** mở redis-cli hỗ trợ RESP3:

```bash
redis-cli -3
```

Sau khi kết nối:

```redis
CLIENT TRACKING ON
GET lab:tracking:008:item
```

**Terminal B** ở kết nối khác:

```redis
SET lab:tracking:008:item new-value
```

Terminal A có thể in thông báo dạng push invalidation. Hình thức hiển thị chính xác tùy phiên bản `redis-cli`/RESP3; về mặt logic payload chỉ định một hay nhiều key cần loại khỏi cache.

### 6.1. RESP3 push không phải một response GET thứ hai

Hai loại message cần được phân biệt:

```text
GET item      → response dữ liệu từ lệnh GET.
invalidate    → push bất đồng bộ, không yêu cầu GET mới.
```

Một RESP3 client đúng cần **parser/dispatcher** xử lý các push message, không áp dụng mô hình “mỗi write vào socket sẽ nhận đúng một response kế tiếp và không bao giờ có message chen vào” một cách ngây thơ.

Nếu tự viết client RESP3 hoặc dùng thư viện không hỗ trợ push, có thể đọc nhầm frame và dẫn tới lỗi protocol. Ưu tiên client library đã hỗ trợ client-side caching chính thức thay vì tự xử lý RESP bytes trong service nghiệp vụ.

### 6.2. Thứ tự trong một connection

Với một RESP3 connection cho cả request và invalidation, Redis có thể duy trì trật tự có ý nghĩa giữa các message trên **cùng một luồng byte**. Điều này tránh một loại race giữa hai socket data/invalidation. Tuy nhiên ứng dụng đa thread vẫn cần đồng bộ xử lý callback/cache update, và mất kết nối/failover vẫn buộc flush local cache.

### 6.3. PUSH không phải Pub/Sub phổ thông

Thông báo invalidation của tracking gắn với connection và protocol. Nó **không giống** `PUBLISH channel payload` do ứng dụng phát công khai cho mọi subscriber thông thường. Redis có cơ chế tương thích RESP2 sử dụng kênh đặc biệt nhưng ngữ nghĩa routing vẫn do tracking quản lý.

## 7. RESP2 và REDIRECT: hai connection cho data và invalidation

Redis Open Source có chế độ hai kết nối để tương thích RESP2 hoặc khi muốn tách đường đọc dữ liệu khỏi đường nhận invalidation.

1. Connection **I** (invalidation listener) lấy ID bằng `CLIENT ID`.
2. Ở RESP2, I subscribe channel đặc biệt `__redis__:invalidate`.
3. Connection **D** (data) bật `CLIENT TRACKING ON REDIRECT <I-client-id>`.
4. D thực hiện các lệnh đọc.
5. Nếu key đọc được thay đổi, invalidation được gửi tới I.

### 7.1. Lệnh minh họa trên Redis Open Source standalone

**Terminal I**:

```redis
CLIENT ID
```

Giả sử kết quả là `42` (**chỉ là ví dụ**; lấy ID thực tế). Trên **cùng Terminal I**:

```redis
SUBSCRIBE __redis__:invalidate
```

**Terminal D**, với một connection khác:

```redis
CLIENT TRACKING ON REDIRECT 42
GET lab:tracking:008:item
```

**Terminal W**, connection ghi thứ ba:

```redis
SET lab:tracking:008:item changed
```

Terminal I nhận thông báo về key tương ứng. `CLIENT ID` là ID **theo kết nối**, không phải số lượng client, không phải một hằng số tồn tại sau reconnect. Không copy số 42 nếu Redis trả một ID khác.

### 7.2. Kênh đặc biệt không phải broadcast đến mọi subscriber

`__redis__:invalidate` trông như một channel Pub/Sub thông thường, nhưng trong cơ chế RESP2 REDIRECT, Redis chuyển thông báo đến **client ID đích** do connection data đăng ký. Không được suy ra mọi connection `SUBSCRIBE __redis__:invalidate` đều nhận invalidation của tất cả client khác.

Payload của một thông báo có thể chứa **mảng nhiều key**. Với các sự kiện flush toàn database, protocol có thể gửi thông báo đặc biệt dạng **null**, yêu cầu client xóa toàn bộ cache thuộc phạm vi liên quan.

### 7.3. Giới hạn sản phẩm phải ghi rõ

Tài liệu compatibility của Redis nêu **Redis Cloud/Redis Software không hỗ trợ mô hình hai kết nối/`REDIRECT`** cho client-side caching; các sản phẩm đó yêu cầu database 7.4+ và RESP3. Vì vậy, một bài lab `CLIENT TRACKING ON REDIRECT ...` chạy trên Redis Open Source **không đủ chứng minh** sẽ chạy trên managed Redis sản phẩm khác.

### 7.4. Nhiều data connections hướng tới một listener

Trên Redis Open Source, nhiều D connections có thể `REDIRECT` tới cùng một I connection. Đây là cách tiếp cận cho pooling, nhưng application phải quản lý tất cả:
- ID listener mới sau reconnect.
- Những D connections đã cấu hình REDIRECT.
- Callback đánh dấu entry cũ và xóa cache.
- Thời điểm listener chết và mọi cache local có thể stale.
- Re-register tracking sau khi connection đổi/node failover.

Nếu chưa có thư viện xử lý trọn vòng đời, tự triển khai cơ chế này có rủi ro race lớn hơn hiệu năng thu được.

## 8. OPTIN: chỉ theo dõi những lệnh đọc được chọn

`OPTIN` hữu ích khi ứng dụng có nhiều lệnh đọc nhưng chỉ **một phần nhỏ** phù hợp cache local. Mặc định Redis không track mọi key đọc qua connection này.

```redis
CLIENT TRACKING ON OPTIN
GET lab:tracking:008:hot
CLIENT CACHING YES
GET lab:tracking:008:hot
```

- Lệnh `GET` đầu tiên **không được track** do chưa opt-in.
- `CLIENT CACHING YES` đánh dấu **lệnh đọc kế tiếp trên cùng connection** có thể được track.
- `GET` kế tiếp được server ghi nhận cho invalidation tương lai.
- Những lệnh đọc sau đó trở lại policy mặc định `OPTIN` (không track) nếu không có `CLIENT CACHING YES` mới.

`CLIENT CACHING YES` **không bật tracking vĩnh viễn cho cả connection**. Nó chỉ điều khiển một lệnh theo đúng thứ tự protocol.

### 8.1. Lệnh phải đứng ngay trước

Sai:

```redis
CLIENT TRACKING ON OPTIN
CLIENT CACHING YES
PING
GET lab:tracking:008:hot
```

`CLIENT CACHING YES` dành cho **lệnh ngay sau nó**. Nếu có `PING`/lệnh khác chen giữa, `GET` sau đó không được opt-in như mong muốn.

Với connection pool và concurrent requests, không gửi `CLIENT CACHING YES` trên connection A rồi `GET` trên connection B. Một thư viện tự động cần bảo đảm tính liên tục của chuỗi lệnh ở **cùng physical connection**.

### 8.2. Khi OPTIN phù hợp

- Chỉ cache `GET` của catalog/config ít thay đổi.
- Không cache counter, session token nhạy cảm hay dữ liệu write-hot.
- Muốn giảm số lượng key server phải theo dõi.
- Có API explicit ở client cho phép chọn lệnh cache.

Không nên bật OPTIN rồi tưởng toàn bộ `GET` được cache. Ở các bản Jedis hiện hành, chế độ OPTIN do Redis server hỗ trợ nhưng **built-in Jedis CSC chưa triển khai option OPTIN/OPTOUT một cách tổng quát**; không ép API Jedis mặc định chạy khác mô tả thực tế.

## 9. OPTOUT: mặc định theo dõi, bỏ qua lệnh đặc biệt

`OPTOUT` là lựa chọn ngược: mặc định mọi lệnh đọc eligible được track; chỉ những lệnh được chỉ định bỏ qua.

```redis
CLIENT TRACKING ON OPTOUT
GET lab:tracking:008:config
CLIENT CACHING NO
GET lab:tracking:008:counter
```

- `GET config` được track.
- `CLIENT CACHING NO` khiến **lệnh đọc kế tiếp** `GET counter` không được track.
- Lệnh đọc tiếp nữa trở về hành vi track bình thường nếu không có `CLIENT CACHING NO` mới.

### 9.1. So sánh ngắn OPTIN và OPTOUT

| Đặc tính | `OPTIN` | `OPTOUT` |
| --- | --- | --- |
| Mặc định theo dõi đọc? | Không | Có |
| Lệnh chọn ngoại lệ | `CLIENT CACHING YES` | `CLIENT CACHING NO` |
| Khi dùng | Ít dữ liệu đáng cache | Hầu hết đọc đáng cache |
| Sai lầm thường gặp | Quên YES → không có invalidation | Quên NO → nhiều key không cần bị track |
| Tồn tại bao lâu? | Policy connection, YES áp lệnh tiếp theo | Policy connection, NO áp lệnh tiếp theo |

**Cả hai không thay thế local-cache decision.** Nếu Redis không track một lần đọc nhưng JVM vẫn tự giữ response đó lâu dài, JVM có thể không nhận invalidation tương ứng.

## 10. BCAST: quảng bá theo prefix, không cần key đã đọc

Trong chế độ mặc định, Redis chỉ thông báo những key mà một connection có thể đã đọc. **Broadcasting mode** thay thế logic đó bằng “hãy gửi thông báo khi bất kỳ key nào thuộc phạm vi prefix bị sửa”.

```redis
CLIENT TRACKING ON BCAST PREFIX lab:tracking:008:product:
```

Từ thời điểm bật:
- Redis không cần nhớ từng key `product` mà connection đã đọc để chọn invalidation.
- Mọi sửa đổi tới key bắt đầu bằng `lab:tracking:008:product:` có thể phát invalidation cho connection subscribed.
- Connection có thể nhận thông báo về những key **không hề nằm trong cache local**.
- Không gửi thông báo cho key ngoài prefix đã đăng ký.

### 10.1. BCAST khác theo dõi mặc định thế nào?

| Khía cạnh | Theo dõi mặc định | `BCAST PREFIX` |
| --- | --- | --- |
| Redis nhớ key cụ thể đã đọc? | Có, trong invalidation table | Không theo từng key đọc; dùng prefix subscriptions |
| Key không được client đọc nhưng bị sửa | Không cần thông báo | Có thể gửi nếu khớp prefix |
| Bộ nhớ tracking table | Phụ thuộc số key/connection | Không phụ thuộc read set; có bảng prefix |
| Lượng thông báo | Tập trung vào key từng đọc | Có thể tăng mạnh nếu prefix write-hot |
| Phù hợp | Cache local với tập key đa dạng đọc lặp | Phạm vi key rõ và số prefix ít |
| Sai lầm thường gặp | Bỏ lỡ invalidation khi client mất connection | Quá nhiều invalidation không có local copy |

### 10.2. BCAST không có PREFIX là một lựa chọn nguy hiểm

```redis
CLIENT TRACKING ON BCAST
```

Không có `PREFIX`, về mặt logic client nhận invalidation cho **mọi key bị sửa** trong phạm vi Redis liên quan. Trên instance đa tenant/write-heavy, việc này tạo lưu lượng thông báo và CPU lớn, không phù hợp như cấu hình mặc định.

### 10.3. PREFIX là tiền tố chuỗi, không phải pattern glob

`PREFIX product:` khớp `product:1` và `product:abc`. Nó **không** có nghĩa wildcard pattern `product:*` theo cú pháp `SCAN MATCH`. Tránh gắn dấu `*` vào prefix nếu bạn thực sự muốn match key bắt đầu bằng `product:`.

Có thể chỉ định nhiều prefix:

```redis
CLIENT TRACKING ON BCAST PREFIX lab:tracking:008:product: PREFIX lab:tracking:008:config:
```

Không đăng ký nhiều prefix **chồng lấn**, ví dụ `product:` và `product:vip:` trên cùng subscription, vì Redis có ràng buộc về prefix overlap. Chỉ một prefix rộng đã bao phủ sub-prefix nhưng có thể làm tăng invalidation; nên chọn namespace hợp lý.

### 10.4. Đổi prefix phải tắt và bật lại

Redis không cung cấp thao tác xóa riêng một prefix đã đăng ký một cách tùy ý. Khi đổi cấu hình:

```redis
CLIENT TRACKING OFF
CLIENT TRACKING ON BCAST PREFIX lab:tracking:008:config:
```

Ở client thật, phải **flush local cache tại thời điểm chuyển chế độ**, tránh giữ value thuộc các prefix cũ khi không còn nhận thông báo cho chúng.

## 11. NOLOOP: tránh tự nhận invalidation của chính mình

Bình thường, connection có tracking nếu tự sửa key đã track cũng có thể nhận invalidation để bỏ local copy. Với `NOLOOP`, Redis **không gửi invalidation về chính connection đã thực hiện lệnh ghi**:

```redis
CLIENT TRACKING ON NOLOOP
```

Phù hợp với client tự quản lý cache khi ghi: sau `SET key newValue`, client **đã biết** value mới và tự cập nhật hoặc xóa local cache, không muốn nhận thông báo invalidation do chính write đó.

**Nhưng:** `NOLOOP` không tự biến local cache thành write-through cache. Nếu JVM không update local cache sau khi ghi, nó có thể tiếp tục phục vụ value cũ.

### 11.1. Bẫy quan trọng của NOLOOP ở chế độ mặc định

Trong tracking mặc định, một lần sửa key khiến Redis **loại key đó khỏi invalidation table**, ngay cả khi `NOLOOP` làm Redis không gửi thông báo về connection đã ghi. Vì vậy, nếu ứng dụng cập nhật local cache và giữ nó, server có thể **không còn theo dõi key** để cảnh báo cho lần thay đổi từ client khác tiếp theo.

Quy trình an toàn hơn:
1. Sau ghi thành công, cập nhật hoặc loại local cache theo cơ chế phù hợp.
2. **Đọc lại key qua Redis** để đăng ký tracking mới trước khi tin cache cho các thay đổi tương lai.
3. Hoặc chọn BCAST phù hợp, kiểm chứng thư viện, nếu cần thông báo theo prefix không phụ thuộc read set.

### 11.2. Tại sao không cứ bật NOLOOP cho tất cả client?

Vì mặc định nhận invalidation do chính mình ghi là một lớp bảo vệ đơn giản. Nếu application không có write-through/invalidation logic chính xác, bật NOLOOP sẽ **tăng khả năng stale** thay vì tối ưu. Đặc biệt khi một Redis client được chia sẻ giữa nhiều tầng code, write path có thể không biết cache đang giữ những kết quả gì.

## 12. Invalidation do SET, DEL, TTL, eviction và flush

Redis phát thông báo invalidation khi một tracked key bị sửa hoặc biến mất, ví dụ:
- `SET` thay đổi String.
- `HSET` sửa Hash.
- `DEL`/`UNLINK` xóa key.
- Key hết hạn theo TTL và bị Redis loại khỏi keyspace.
- Key bị eviction theo `maxmemory`.
- Một thao tác flush database làm toàn bộ cache không còn hợp lệ.

### 12.1. Invalidation không chỉ đến từ writer khác

Client không nên giả định chỉ cần nghe invalidation từ `SET`. Nếu cache cục bộ giữ `session:42` nhưng Redis key hết hạn, tiếp tục trả value local mà không xử lý invalidation/TTL là lỗi nghiệp vụ.

Khi thực hiện `FLUSHDB` hoặc `FLUSHALL` (chỉ trong quản trị), server có thể gửi invalidation đặc biệt để yêu cầu **flush toàn bộ cache**, không chỉ một tên key. Trong RESP2 redirected mode, payload null có ý nghĩa cần clear local cache.

**Không chạy `FLUSHDB`/`FLUSHALL` trên môi trường dùng chung để thử notification.** Có thể kiểm tra `DEL` trên key demo và mô phỏng “clear all” ở unit test parser.

### 12.2. Không dùng tracking làm cơ chế kiểm toán mọi thay đổi

Invalidation là gợi ý **bỏ bản sao cũ**, không phải event stream bền vững. Nó không giữ lịch sử ai đổi key, giá trị cũ/mới, thời điểm commit nghiệp vụ hay consumer ACK. Nếu cần event audit/replay, dùng Redis Streams, outbox/database hoặc một log có durability phù hợp.

### 12.3. Không đồng nhất với keyspace notifications

Redis có tính năng keyspace notification khác, với kênh như `__keyevent@0__:expired` và cấu hình `notify-keyspace-events`. Cơ chế đó **khác** server-assisted client-side caching: tracking tự gửi invalidation dựa trên read set/prefix; không cần bật keyspace notifications mới hoạt động.

## 13. Invalidation table và giới hạn bộ nhớ Redis server

Trong chế độ theo dõi mặc định, Redis duy trì một **invalidation table** liên hệ những key đã đọc với các connection có thể cache chúng. Bảng này tiêu tốn RAM/CPU và có ngưỡng giới hạn.

Một cấu hình phổ biến:

```redis
CONFIG GET tracking-table-max-keys
```

Tài liệu Redis nêu mặc định khoảng **1.000.000 key** ở nhiều cấu hình; số cụ thể cần kiểm tra phiên bản và deployment. Nếu bảng cần giải phóng chỗ để theo dõi key mới, Redis có thể **chọn key cũ và phát invalidation sớm**, như thể key vừa thay đổi, rồi loại entry tracking của nó khỏi bảng.

Điều đó mang tính bảo vệ tính đúng: cache client phải bỏ local copy khi nhận invalidation, dù giá trị trên Redis **chưa hề thay đổi**.

### 13.1. Giới hạn table không phải giới hạn local cache

| Tài nguyên | Nơi dùng | Giới hạn từ đâu |
| --- | --- | --- |
| Tracking table | RAM Redis server | `tracking-table-max-keys` và cấu hình server |
| Prefix table (BCAST) | RAM Redis server | Số prefix/clients được đăng ký |
| Local cache | JVM heap | `CacheConfig`/policy và application |
| Network invalidation | Redis ↔ app | Write rate, fan-out, protocol |
| Bản sao Redis | Replica/AOF/RDB | Cấu hình persistence/replication |

Không tăng `tracking-table-max-keys` chỉ để giảm số invalidation mà chưa đo memory headroom, hit rate và độ lớn read set. Trên Redis Cloud/Software, cơ chế chỉnh cấu hình có thể qua control plane thay vì `CONFIG SET`.

### 13.2. Theo dõi mọi key có thể đắt

Nếu 10.000 kết nối đều cache hàng trăm nghìn key hiếm đọc lại, server có thể tốn nhiều bộ nhớ để giữ read sets. Giải pháp thường là giảm local cache size, chỉ cache hot keys, dùng OPTIN nếu ứng dụng client hỗ trợ, hoặc dùng BCAST PREFIX cho workload thích hợp. Không có cấu hình tối ưu chung.

## 14. Race condition khi dữ liệu và invalidation đi trên hai socket

Trong mô hình hai connection, một câu trả lời `GET` có thể đến **sau** một thông báo invalidation liên quan tới kết quả đó.

```text
Connection D (data)              Connection I (invalidation)
-------------------              ---------------------------
GET foo gửi lên Redis
                                 nhận invalidate foo
                                 xóa foo khỏi cache
GET foo trả value cũ
ứng dụng cất value cũ vào cache
→ cache stale dù đã xử lý invalidation!
```

### 14.1. Vì sao invalidate đến trước response?

Mạng, buffering và lịch đọc hai socket độc lập không bảo đảm thứ tự giao nhận giữa D và I tại application. Ngay cả khi Redis đã xử lý GET trước khi writer thay đổi key, data response có thể đến muộn hơn invalidation trên socket khác.

### 14.2. Placeholder/generation fence để ngăn cache stale

Một thuật toán minh họa:

```text
generation[key] = generation[key] or 0
g0 = generation[key]
mark(key, "loading", g0)
send GET key

on invalidate(key):
    generation[key] += 1
    remove local cache entry

on GET response(key, value, g0):
    if generation[key] == g0 and cache state is still loading(g0):
        cache[key] = value
    else:
        discard response for caching
        // Có thể trả về cho caller theo consistency policy,
        // nhưng không được cất response cũ vào shared cache.
```

Đây là pseudocode thiết kế client, không phải API Jedis chính thức. Trọng tâm là **không điền cache sau khi đã nhận invalidation xảy ra trong lúc đọc**.

Với một RESP3 connection, protocol giúp bảo toàn thứ tự trong cùng luồng, nhưng vẫn cần synchronization trong Java nếu callback invalidation và code điền cache hoạt động trên nhiều thread khác nhau.

### 14.3. Đồng bộ với local cache của MGET/HGET

Nếu `MGET` trả nhiều key, một invalidation của một key trong lúc load có thể cần hủy toàn bộ response được cache dưới một composite cache key, hoặc tách thành từng entry có generation độc lập. Với Hash, một `HSET` thay field khác vẫn có thể yêu cầu evict các kết quả `HGET` đã lưu cho cùng Redis key.

## 15. Mất kết nối, broken redirect và failover: phải flush local cache

Một notification bị mất là nguy cơ lớn hơn một cache miss bình thường. Nếu client mất connection tới Redis nhưng vẫn giữ cache local cũ và tiếp tục phục vụ vô hạn, các thay đổi phía server có thể không bao giờ được phản ánh.

**Nguyên tắc an toàn:** khi mất connection dữ liệu hoặc invalidation, khi Redis node/failover thay đổi hoặc khi tracking được bật lại, **xóa local cache bị ảnh hưởng** trước khi tiếp tục dùng cache.

### 15.1. Trường hợp REDIRECT đứt

Nếu listener I chết, Redis có thể gửi thông báo `tracking-redir-broken` trong RESP3 hoặc hiển thị flag `broken_redirect` qua `CLIENT TRACKINGINFO` ở các bản hỗ trợ. Không coi D connection vẫn trả `GET` là bằng chứng hệ thống cache còn đúng.

Recovery:
1. Đánh dấu cache local **không đáng tin cậy** và flush.
2. Tạo lại listener mới, lấy `CLIENT ID` mới.
3. Subscribe channel thích hợp (nếu RESP2 mode trên OSS).
4. Cấu hình lại `CLIENT TRACKING ON REDIRECT new-id` cho data connections.
5. Chỉ sau khi listener sẵn sàng và tracking hợp lệ mới cache dữ liệu mới.

### 15.2. Health check của notification channel

Một connection có thể chết nửa chừng (half-open), TCP chưa báo ngay. Client cần heartbeat/timeout logic và **giới hạn thời gian tối đa phục vụ local cache khi không xác nhận kênh invalidation còn sống**.

Tài liệu Redis khuyến nghị kiểm tra kênh/connection và **flush cache khi không thể tiếp tục tin rằng invalidation được nhận đầy đủ**. Không chỉ dựa vào TTL rất dài khi kênh đã chết.

### 15.3. Reconnect làm thay đổi tracking identity

Connection mới có client ID mới. Những key Redis đã nhớ cho connection cũ **không tự được kế thừa** sau reconnect. Đây là lý do thư viện client cần tái cấu hình tracking và thường flush cache khi có bất kỳ kết nối nào trong pool bị ngắt.

### 15.4. Replication/failover và staleness

Client-side cache không tạo một consistency protocol xuyên primary, replica và database nguồn. Nếu đọc replica có độ trễ, invalidation và giá trị đọc lại có thể phản ánh trạng thái khác mong đợi của primary. Với các quyết định cần đọc sau ghi mạnh, phải thiết kế routing/consistency ở tầng hệ thống chứ không phó mặc cho `CLIENT TRACKING`.

## 16. CLIENT TRACKINGINFO và chẩn đoán kết nối

Redis 6.2+ có:

```redis
CLIENT TRACKINGINFO
```

Lệnh trả thông tin **của connection gọi lệnh**, thường gồm:
- `flags`: `on`/`off`, `bcast`, `optin`, `optout`, `noloop`, `broken_redirect` và trạng thái `caching-yes`/`caching-no`.
- `redirect`: client ID đích hoặc giá trị đặc biệt.
- `prefixes`: các prefix đã đăng ký.

Đừng chạy từ terminal B rồi kỳ vọng nó mô tả tracking của terminal A; đó là **hai client connections khác nhau**.

Ví dụ:

```redis
CLIENT TRACKING ON BCAST PREFIX lab:tracking:008:product:
CLIENT TRACKINGINFO
CLIENT TRACKING OFF
CLIENT TRACKINGINFO
```

Lần cuối sẽ phản ánh tracking đã tắt (theo version/protocol). Cần tái xác minh nếu client pool tự quản lý tracking vì một lệnh thủ công `CLIENT TRACKING OFF` có thể phá hợp đồng của library.

### 16.1. CLIENT ID không phải cache entry ID

`CLIENT ID` chỉ là ID kết nối để sử dụng với `REDIRECT`/quản trị. Nó có thể đổi sau reconnect. ID này không phải Redis key ID, người dùng ID hay version dữ liệu.

## 17. Java Jedis: bật client-side caching bằng CacheConfig

Tài liệu Redis Jedis hiện hành khuyến nghị cấu hình **RESP3** và truyền `CacheConfig` khi tạo client. Jedis có hỗ trợ CSC từ 5.2.0; từ Jedis 7.2, `RedisClient` là API mới cho kết nối có pooling, thay thế hướng sử dụng các lớp cũ trong tài liệu mới.

Ví dụ cho Redis standalone **test**, dùng Java với Jedis có `RedisClient.builder` và `CacheConfig`:

```java
import redis.clients.jedis.CacheConfig;
import redis.clients.jedis.DefaultJedisClientConfig;
import redis.clients.jedis.HostAndPort;
import redis.clients.jedis.RedisClient;
import redis.clients.jedis.RedisProtocol;

public final class LocalCacheDemo {
    public static void main(String[] args) {
        // Môi trường test. Production lấy endpoint/TLS/credentials
        // từ cấu hình bảo mật, không hardcode password vào source.
        var redisConfig = DefaultJedisClientConfig.builder()
                .protocol(RedisProtocol.RESP3)
                .build();

        CacheConfig cacheConfig = CacheConfig.builder()
                .maxSize(1000)
                .build();

        try (RedisClient client = RedisClient.builder()
                .hostAndPort(new HostAndPort("127.0.0.1", 6379))
                .clientConfig(redisConfig)
                .cacheConfig(cacheConfig)
                .build()) {

            String key = "lab:tracking:008:jedis";
            client.set(key, "v1");

            String first = client.get(key);   // thường là cache miss
            String second = client.get(key);  // thường là cache hit

            System.out.println(first + " / " + second);

            // Thử từ một kết nối redis-cli KHÁC:
            // SET lab:tracking:008:jedis v2
            // Sau khi client xử lý push invalidation, lần get tiếp theo
            // sẽ lấy v2 từ Redis và lưu bản mới.
        }
    }
}
```

**Giới hạn của ví dụ:** cụ thể cho API Jedis mới và Redis local test, không phải mẫu production đầy đủ. Nếu dependency dùng Jedis phiên bản khác, kiểm tra tên lớp và builder ở version đang chạy. `CacheConfig.maxSize(1000)` là giới hạn số mục local theo chính sách của library, không thay đổi `tracking-table-max-keys` bên server.

### 17.1. Thử tự xóa local cache

Jedis hiện đại có cách lấy cache object qua `client.getCache()` để xóa một key Redis hoặc flush toàn bộ:

```java
client.getCache().deleteByRedisKey("lab:tracking:008:jedis");
client.getCache().flush();
```

Điều này **chỉ thao tác cache của JVM**, không phải `DEL` hay `FLUSHDB` trên Redis server. Đây là biện pháp hợp lý khi ứng dụng phát hiện local cache không còn đáng tin.

### 17.2. Built-in Jedis không đồng nghĩa mọi mode CLI

Theo hướng dẫn Redis Jedis hiện hành, **OPTIN/OPTOUT và BCAST của Redis server chưa được tích hợp như các mode tùy chỉnh trong built-in Jedis CSC**. Vì thế:
- Dùng `CacheConfig` cho cấu hình mà library hỗ trợ.
- Khi học `BCAST PREFIX` hoặc `OPTIN`, thí nghiệm bằng redis-cli/RESP3 hoặc một client tương thích.
- Không tự bật `CLIENT TRACKING ON BCAST` trên một pooled connection của Jedis đang được library quản lý và kỳ vọng cache nội bộ tiếp tục hoạt động bình thường; có thể phá cơ chế tracking được library thiết lập.

### 17.3. Pool và connection lifecycle

Một `RedisClient` có thể giữ nhiều connection vật lý. Theo dõi Redis hoạt động theo **từng connection**, còn local cache có thể là một thành phần dùng chung trong client. Thư viện phải quản lý việc bật tracking trên các connection cần thiết và invalidation đồng bộ. Theo tài liệu Jedis, nếu bất kỳ connection liên quan bị ngắt, library có thể **flush toàn bộ local cache** để tránh stale.

Không gọi `CLIENT TRACKING ON` một lần trên một `JedisPool` bất kỳ rồi nghĩ mọi connection mượn sau đều đã track key. Dùng API cache chính thức hoặc tự xây vòng đời connection rất cẩn thận.

## 18. Tương tác với pipelining: hai cách tối ưu khác nhau

**Pipelining** cho phép gửi nhiều lệnh qua network mà không phải đợi response riêng từng lệnh trước khi gửi lệnh kế tiếp. **Client-side caching** làm một số lần đọc **không cần gửi lệnh Redis nào** nhờ cache local.

| Đặc tính | Pipelining | Client-side caching |
| --- | --- | --- |
| Mục tiêu chính | Giảm RTT cho **batch** lệnh | Loại network round-trip cho **cache hit** |
| Dữ liệu nằm ở đâu? | Redis vẫn thực thi các lệnh | JVM có bản sao |
| Cần invalidation? | Không phải chức năng cốt lõi | **Có** |
| Cần nhiều lệnh độc lập? | Có thể có lợi | Không bắt buộc |
| Có làm batch nguyên tử không? | **Không** | **Không** |
| Thích hợp | Batch đọc/ghi, import, update | Hot keys đọc lặp và ít cập nhật |
| Rủi ro | Queue output/input, memory, long pipeline | Stale cache, push loss, local memory |

### 18.1. Pipelining không bảo đảm transaction

```text
Client A pipeline: GET k1, GET k2, GET k3
Client B: SET k2 ...
```

Redis có thể xử lý một số lệnh từ client B ở giữa những giai đoạn server nhận lệnh A, tùy mạng/event loop. Không coi pipeline là `MULTI/EXEC`, không giả định dữ liệu nhiều key là snapshot nguyên tử.

### 18.2. CLIENT CACHING trong pipeline cần đúng thứ tự

`CLIENT CACHING YES/NO` tác động lên **lệnh kế tiếp trên cùng connection**. Nếu thư viện pipeline gộp lệnh không đúng thứ tự, vô tình chèn command khác hoặc chia các command qua nhiều connection, tracking không có nghĩa như dự kiến.

Tương tự, một RESP3 pipeline có thể nhận push invalidation xen các reply theo protocol; client library phải parse đúng, không giả định chỉ có reply thuần theo danh sách commands.

### 18.3. Kết hợp có chủ đích

Một chiến lược:
- Đọc hot config bằng client-side caching.
- Dùng pipeline cho batch write đồng thời hoặc dữ liệu không phù hợp cache local.
- Dùng một connection/client không caching cho command biến động cao.
- Không tạo batch quá lớn làm server buffer replies, tăng memory và p99.

**Đo thực tế** giữa các phương án, không kết luận “pipeline + caching luôn nhanh nhất”.

## 19. Cái gì được cache và cái gì không?

Redis server tracking có thể ghi nhận nhiều lệnh đọc có truy cập key, kể cả khi lệnh xử lý dữ liệu như `STRLEN`. Nhưng **client library** có thể chỉ hỗ trợ cache kết quả một tập lệnh nhất định.

Theo hướng dẫn Redis về CSC:
- Nhiều lệnh đọc thuần có thể dùng local cache, như `GET`, `HGET` và các thao tác đọc deterministic khác do client hỗ trợ.
- Một số lệnh *non-deterministic* như `HRANDFIELD`, `HSCAN`, `ZRANDMEMBER` không nên được cache cùng cách.
- Các lệnh Redis Search `FT.*` như `FT.SEARCH` không nằm trong nhóm client-side caching phổ biến của các client chính thức.
- Một số kiểu probabilistic/time-series được cập nhật thường xuyên không được thư viện CSC tự động cache.
- Lệnh ghi như `SET`/`HSET` không phải thao tác đọc cache; thư viện phải xử lý write invalidation/consistency.

Không tự mặc định một lệnh được Redis ghi nhận “key đã đọc” thì **Jedis chắc chắn cache response** lệnh đó. Kiểm tra bảng lệnh/cacheability của đúng client/version.

### 19.1. Cached null/missing key cần quản lý

Nếu `GET` một key chưa tồn tại, ứng dụng có thể muốn negative cache để giảm load. Nhưng khi client khác tạo key đó, phải xử lý invalidation đúng. Phạm vi hỗ trợ cache giá trị null/missing phụ thuộc library; không viết riêng negative cache dài hạn nếu chưa có cơ chế cập nhật khi key được tạo.

### 19.2. Không cache kết quả cần freshness ngay

Dù `GET session:42` là lệnh đọc, có use case không được phục vụ stale token, quyền truy cập hoặc số dư. Quyết định “cacheable” dựa trên **semantics nghiệp vụ**, không chỉ kiểu command. Có thể đặt local max age ngắn hoặc không bật CSC trên đường đọc nhạy cảm.

## 20. Redis Cluster và tracking theo node

Trong Redis Cluster, key được phân cho các hash slot/node. Tracking của một connection gắn với Redis node đang phục vụ các command; ở mức protocol, invalidation được xử lý theo node/connection liên quan. Khi topology đổi do `MOVED`/`ASK`, reshard hoặc failover:
- Client có thể chuyển sang node mới hoặc mở connection mới.
- Server tracking state ở node/connection cũ không tự được chuyển như một snapshot toàn cluster.
- Cache local có thể phải flush và đăng ký lại theo node mới.
- Không suy ra từ việc “có một connection RESP3 đang sống” rằng mọi shard key đã được track đúng.

Với Jedis `RedisClusterClient` hiện đại có hỗ trợ CSC, ưu tiên API được library quản lý và xác minh hành vi khi slot migration/failover. Nếu tự xây tracking layer, cần key-to-node routing, subscription trên các node cần thiết, xử lý redirect và flush khi topology biến động.

### 20.1. Không cần đưa mọi key vào một hash tag chỉ để cache

`CLIENT TRACKING` không yêu cầu mọi key cache phải ở cùng hash slot. Đặt mọi key vào một tag như `{cache}` có thể tạo hot slot/hot node, làm giảm khả năng phân tán của Redis Cluster.

### 20.2. Multi-key read và shard boundaries

Các lệnh đa key như `MGET` chịu quy tắc slot tùy mode/client. Nếu client cluster-aware chia lệnh thành nhiều request, local cache phải invalidation theo **từng key gốc** và xử lý các trường hợp một shard thất bại. Không coi một response `MGET` có tính nhất quán nguyên tử giữa nhiều node nếu client tự chia request.

## 21. Bảo mật: key name, tenant và ACL

Thông báo invalidation chứa **tên key Redis**, nên bản thân namespace có thể tiết lộ thông tin. Không đặt email, số điện thoại, token bí mật hoặc tên tài liệu nhạy cảm trực tiếp vào key nếu listener/telemetry có thể thấy key names.

### 21.1. Namespace và quyền Redis

- Giới hạn ACL theo nhóm command và key pattern thật sự cần.
- Không cho end user gửi `CLIENT TRACKING` hoặc cấu hình `BCAST` tự do trên connection pooled của hệ thống.
- Dùng key prefix tenant/service có kiểm tra authorization ở ứng dụng.
- Với multi-tenant, không dùng `BCAST` không prefix trên instance chung.
- Redis TLS/ACL cần cấu hình theo production, không hardcode credentials trong source.
- Không log toàn bộ invalidation key list nếu chứa dữ liệu nhạy cảm.
- Redis tracking không biến read access thành authorization: ai đọc được key phụ thuộc Redis ACL/app, không phụ thuộc chế độ cache.

### 21.2. BCAST PREFIX không phải hàng rào bảo mật

`BCAST PREFIX tenant42:` chỉ chọn phạm vi thông báo, **không** tự giới hạn khả năng client gọi `GET tenant43:...` nếu ACL cho phép. Với user dữ liệu nhạy cảm, cần kiểm tra quyền ở đúng nơi và sử dụng cache key đầy đủ scope/role để không trộn kết quả.

## 22. Monitoring: đo hit rate, invalidation và stale-risk

Không tối ưu bằng cảm giác “cache chạy nên nhanh”. Cần đo trước và sau khi bật:

| Chỉ số | Đo tại | Ý nghĩa |
| --- | --- | --- |
| `client_cache_hit_rate` | Jedis/application metrics | Mức giảm network round-trip |
| `client_cache_misses` | Local cache | Lượng đọc vẫn đi Redis |
| `client_cache_size`/bytes | JVM | Chi phí heap/GC và OOM risk |
| `tracking_total_keys`/items/prefixes | `INFO` nếu phiên bản có | Overhead tracking server |
| `invalidation_messages_sec` | Client callback/transport | Fan-out và write churn |
| `invalidation_queue_lag_ms` | Client | Nguy cơ phục vụ stale do xử lý chậm |
| `cache_flushes_total` | Client | Reconnect/topology/health-trigger |
| `reconnects_total` | Client | Dấu hiệu tracking state thường xuyên bị reset |
| Redis `cmdstat_get`/QPS | Redis `INFO commandstats` | Giảm số GET thực tế tới server |
| Redis network in/out, CPU | Server exporter | Lợi ích và chi phí push |
| p50/p95/p99 API latency | Application tracing | Tối ưu có thực sự giúp user không |
| JVM GC pauses/heap | Java metrics | Tăng local cache có làm áp lực GC không |

`INFO` có thể có các field thống kê tracking, nhưng không hứa mọi phiên bản/managed service hiển thị cùng một tập. Các metric cache-specific phải đến từ client library hoặc instrumentation riêng.

### 22.1. Kiểm tra hiệu quả bằng MONITOR chỉ trên Redis test

Trên terminal giám sát môi trường test:

```redis
MONITOR
```

Chạy Java Jedis `get(key)` hai lần:
- Không bật local cache: Redis thấy hai `GET`.
- Bật CSC và entry vẫn hợp lệ: Redis thường thấy lần `GET` đầu; lần thứ hai được phục vụ local nên `MONITOR` không thấy GET thứ hai.

`MONITOR` có overhead cao và có thể phơi lộ payload/commands; **không chạy trên production Redis đông tải** chỉ để benchmark CSC. Dùng metrics, tracing hoặc workload kiểm thử thay thế.

### 22.2. Ước tính local memory

Giả sử giới hạn memory local 16 MiB, average một entry gồm key/value/overhead khoảng 1 KiB. Số entry trung bình có thể cỡ vài chục nghìn hoặc ít hơn do object overhead/cache metadata; phải đo bằng heap profiling thực tế, không lấy `MEMORY USAGE key` trên Redis làm kích thước đúng của Java object.

Khi cache hit thấp và eviction nhiều, tăng maxSize có thể gây GC pressure mà không cải thiện throughput.

## 23. Bài thực hành: kiểm tra chế độ mặc định, OPTIN, BCAST và NOLOOP

**Điều kiện:** Redis Open Source 6.2+ standalone test có hỗ trợ RESP3, cùng người học mở nhiều kết nối `redis-cli`. Chỉ ghi key `lab:tracking:008:...`. Với Redis Cloud/Software, bỏ bài `REDIRECT` và thử RESP3; không sửa ACL/server-wide CONFIG trên production.

### 23.1. Chuẩn bị dữ liệu

**Terminal W**:

```redis
SET lab:tracking:008:item v1
SET lab:tracking:008:hot h1
SET lab:tracking:008:counter 100
SET lab:tracking:008:product:101 book
SET lab:tracking:008:config:theme light
```

### 23.2. Mode mặc định qua RESP3

**Terminal A:** mở `redis-cli -3` rồi nhập:

```redis
CLIENT TRACKING ON
CLIENT TRACKINGINFO
GET lab:tracking:008:item
```

**Terminal W:**

```redis
SET lab:tracking:008:item v2
```

Quan sát Terminal A nhận invalidation dạng push nếu redis-cli/version hiển thị. Sau đó đọc lại:

```redis
GET lab:tracking:008:item
```

Kỳ vọng value mới `v2`. Lưu ý ví dụ là **server tracking**, `redis-cli` không giữ local result cache để tự trả `v2` mà không gửi `GET`.

### 23.3. OPTIN chỉ track một read

**Terminal A**, bắt đầu policy mới:

```redis
CLIENT TRACKING OFF
CLIENT TRACKING ON OPTIN
GET lab:tracking:008:hot
CLIENT CACHING YES
GET lab:tracking:008:hot
CLIENT TRACKINGINFO
```

**Terminal W:**

```redis
SET lab:tracking:008:hot h2
```

Vì có lần `GET hot` ngay sau `CLIENT CACHING YES`, A được đăng ký tracking cho key. Để kiểm tra một key **không opt-in**, dùng một key khác và **không** gọi `CLIENT CACHING YES` trước lần đọc; khi W sửa, A không cần nhận invalidation cho key ấy.

### 23.4. OPTOUT bỏ theo dõi một lần đọc

**Terminal A:**

```redis
CLIENT TRACKING OFF
CLIENT TRACKING ON OPTOUT
CLIENT CACHING NO
GET lab:tracking:008:counter
GET lab:tracking:008:item
```

`counter` không được track do `CLIENT CACHING NO`; `item` được track theo mặc định OPTOUT. Khi W sửa cả hai key, invalidation của `item` có thể xuất hiện, còn `counter` không có thông báo chỉ dựa vào lần GET đã opt-out.

### 23.5. BCAST theo prefix

**Terminal A:**

```redis
CLIENT TRACKING OFF
CLIENT TRACKING ON BCAST PREFIX lab:tracking:008:product:
CLIENT TRACKINGINFO
```

Không cần A đọc `product:101` trước. **Terminal W**:

```redis
SET lab:tracking:008:product:101 ebook
SET lab:tracking:008:config:theme dark
```

A có thể nhận invalidation cho `product:101` dù chưa đọc, nhưng không nhận cho `config:theme` vì ngoài prefix `product:`.

### 23.6. NOLOOP trên connection tự ghi

**Terminal A:**

```redis
CLIENT TRACKING OFF
CLIENT TRACKING ON NOLOOP
GET lab:tracking:008:item
SET lab:tracking:008:item v3
```

A **không** nhận invalidation cho write của chính A. Nhưng ở chế độ mặc định, lần ghi làm key không còn được tracking cho A. Để thấy invalidation do client W ở lần sau, A phải:

```redis
GET lab:tracking:008:item
```

Sau đó W chạy:

```redis
SET lab:tracking:008:item v4
```

A mới có cơ hội nhận invalidation vì đã đọc/track lại key. Nếu không đọc lại, đừng ngạc nhiên khi A không được thông báo cho lần W ghi tiếp theo.

### 23.7. Thử REDIRECT chỉ trên Redis Open Source

**Terminal I:** ở RESP2 lấy `CLIENT ID` (ví dụ 57), rồi `SUBSCRIBE __redis__:invalidate`.

**Terminal D:**

```text
CLIENT TRACKING ON REDIRECT <ID-cua-Terminal-I>
GET lab:tracking:008:item
```

**Terminal W:**

```redis
SET lab:tracking:008:item v5
```

Terminal I nhận invalidation tương ứng. `<ID-cua-Terminal-I>` phải được thay bằng ID thật, không copy placeholder vào redis-cli. Nếu môi trường là Redis Cloud/Software, **không** cố bật `REDIRECT` vì không được hỗ trợ theo tài liệu compatibility.

### 23.8. Dọn key và tắt tracking đúng connection

Trên **Terminal A/D** nơi đã bật tracking:

```redis
CLIENT TRACKING OFF
```

Trên Redis test, sau khi các terminal đã kết thúc:

```redis
UNLINK lab:tracking:008:item lab:tracking:008:hot lab:tracking:008:counter
UNLINK lab:tracking:008:product:101 lab:tracking:008:config:theme
UNLINK lab:tracking:008:jedis
```

Chỉ xóa key thuộc bài thực hành và đã xác minh quyền sở hữu. Không dùng `FLUSHALL`, `FLUSHDB` hoặc sửa cấu hình tracking-table toàn instance để tạo bài demo.

## 24. Lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra/sửa |
| --- | --- | --- |
| `CLIENT TRACKING` không nhận diện | Redis quá cũ/compatible server không hỗ trợ | `INFO server`, release/edition, smoke |
| `CLIENT TRACKING ON` trả OK nhưng Java vẫn gọi Redis mọi GET | Không có local cache hoặc library chưa bật `CacheConfig` | Cấu hình Jedis, monitor ở test |
| Không thấy push trong redis-cli | Đang dùng RESP2 mà không REDIRECT, chưa GET key, CLI hiển thị khác | `redis-cli -3`, `TRACKINGINFO` và test 2 connections |
| `REDIRECT` bị từ chối | Cloud/Software không hỗ trợ, client ID sai, listener chết | Compatibility, `CLIENT ID`, trạng thái listener |
| Không có invalidation sau `CLIENT CACHING YES` | Có lệnh khác chen giữa YES và GET | Cùng connection, đúng thứ tự |
| BCAST gây nhiều traffic | Prefix quá rộng hoặc không có PREFIX | Thu hẹp prefix và kiểm tra write rate |
| PREFIX không lọc đúng | Dùng wildcard `*` hoặc prefix chồng lấn | Dùng tiền tố chuỗi thật, OFF/ON lại |
| Sau NOLOOP, không nhận invalidation từ writer khác | Key đã bị untrack sau self-write | GET lại để re-register hoặc đổi mode |
| Cache trả dữ liệu cũ sau reconnect | Quên flush cache local/tái bật tracking | Flush-on-disconnect, reconnect lifecycle |
| Client nhận null invalidation | Flush toàn database hoặc sự kiện làm nhiều key không hợp lệ | Flush local cache theo protocol |
| Memory Redis tăng do tracking | Read set quá nhiều, giới hạn bảng lớn | `tracking-table-max-keys`, policy/cache size |
| JVM OOM/GC cao | Cache object/metadata quá nhiều | Local maxSize/memory, profiling |
| HIT thấp dù cache bật | Key ít đọc lặp, update nhiều, eviction nhiều | Workload profile; bỏ cache đường write-hot |
| Redis Cluster reshard làm cache stale | Connection/node routing thay đổi | Library cluster-aware, flush/re-register |
| Cache chứa dữ liệu tenant khác | Key prefix hoặc auth filter sai | Tenant isolation/ACL, không dùng cache key thiếu scope |
| `MONITOR` nặng trên prod | Dùng MONITOR để debug quá lâu | Dùng metrics/tracing, MONITOR ở test |
| Có invalidation nhưng vẫn stale | Race D/I hoặc callback chậm | Generation fence, callback serialization, flush khi mất tín hiệu |

## 25. Câu hỏi tình huống và tự kiểm tra

**Câu 1.** Vì sao `CLIENT TRACKING ON` không tự khiến mọi lần `GET` của `redis-cli` trả từ local cache?

**Câu 2.** Redis tracking ở chế độ mặc định nhớ những key nào, và khi nào cần đọc lại để tiếp tục nhận invalidation?

**Câu 3.** RESP3 push message khác reply của `GET` thế nào? Tại sao client parser phải phân biệt hai loại?

**Câu 4.** Trong Redis Open Source RESP2, `REDIRECT` cần những connection nào? Tại sao phải gọi `CLIENT ID`?

**Câu 5.** Redis Cloud/Software từ phiên bản nào hỗ trợ CSC theo tài liệu compatibility? Có hỗ trợ `REDIRECT` hay RESP2 không?

**Câu 6.** `CLIENT TRACKING ON OPTIN` + `GET foo`, nhưng không gọi `CLIENT CACHING YES`. `foo` có được track không?

**Câu 7.** `CLIENT CACHING YES` theo sau bởi `PING` rồi `GET foo` có track `foo` trong OPTIN không?

**Câu 8.** `OPTOUT` khác `OPTIN` thế nào? `CLIENT CACHING NO` có tác dụng mãi không?

**Câu 9.** `BCAST PREFIX user:` có yêu cầu client đã `GET user:123` không? Chi phí nào tăng?

**Câu 10.** Tại sao `BCAST` không có `PREFIX` nguy hiểm trên Redis chung cho nhiều service?

**Câu 11.** Trong `CLIENT TRACKING ON NOLOOP`, sau khi client tự `SET foo`, vì sao nó có thể cần `GET foo` lần nữa để nhận invalidation trong tương lai?

**Câu 12.** Một JVM có cache local nhưng invalidation connection chết. Có được tiếp tục phục vụ cache vô thời hạn không?

**Câu 13.** Vì sao race xuất hiện khi response `GET` và invalidation tới trên hai socket? Mô tả generation fence/placeholder.

**Câu 14.** `tracking-table-max-keys` kiểm soát bộ nhớ ở đâu? Có đồng nghĩa max entries trong Java Jedis không?

**Câu 15.** Redis có thể gửi invalidation dù giá trị key không đổi không? Vì sao khi tracking table cần chỗ?

**Câu 16.** `DEL`, key expiration và server eviction có thể đòi client làm gì với local cache?

**Câu 17.** `CLIENT TRACKINGINFO` mô tả mọi client Redis hay chỉ connection thực thi lệnh?

**Câu 18.** Pipelining và client-side caching giúp giảm RTT theo hai cách nào? Chúng có làm lệnh nhiều key nguyên tử không?

**Câu 19.** Jedis cần những cấu hình gì để bật CSC tự động? Vì sao không tự ý thay mode tracking trên pooled connection đã được Jedis quản lý?

**Câu 20.** Vì sao một Redis key có TTL 1 phút không có nghĩa một local cache luôn được an toàn để giữ chính xác 1 phút?

**Câu 21.** Một client cache có thể trả giá cũ sau khi PostgreSQL đã đổi nhưng Redis chưa cập nhật không? CLIENT TRACKING có giải quyết được không?

**Câu 22.** Một ứng dụng dùng cache key theo `userId` nhưng kết quả còn phụ thuộc role/tenant. Rủi ro là gì và xử lý thế nào?

### Gợi ý đáp án

1. Tracking là tín hiệu invalidate từ server; local cache phải do client library/application triển khai.
2. Những key được đọc qua connection (eligible reads); sau invalidation cần đọc lại để đăng ký tracking mới.
3. Push bất đồng bộ không phải reply lệnh hiện tại; parser phải định tuyến sự kiện tới cache handler.
4. Data connection D và invalidation listener I; cần ID thực của I cho `REDIRECT`.
5. Cloud/Software database Redis 7.4+ với RESP3, không có REDIRECT/two-connections.
6. Không.
7. Không; YES chỉ áp lệnh kế tiếp.
8. OPTIN mặc định không track, OPTOUT mặc định track; NO chỉ tác động một lệnh.
9. Không; nhận thông báo theo prefix dù chưa đọc, có thể tăng lượng invalidation.
10. Vì gửi thông báo mọi key bị sửa, tăng bandwidth/CPU và có thể lộ key names.
11. Own write xóa tracking entry; NOLOOP chỉ suppress thông báo, cần read lại.
12. Không; flush cache và re-establish tracking/connection health.
13. Invalidation có thể tới trước response GET cũ; generation fence cấm cache response nếu generation đã đổi.
14. Bảng tracking ở Redis server, khác limit local cache JVM.
15. Có; Redis có thể phát invalidation chủ động khi loại entry tracking để giải phóng RAM.
16. Evict cache entry và đọc lại nếu cần.
17. Chỉ connection gọi lệnh.
18. Pipeline gửi batch để bớt RTT; caching bỏ request trên cache hit; cả hai không tự transaction.
19. RESP3, `CacheConfig`, Jedis hỗ trợ; library cần tự quản lý connection state/push.
20. TTL ở Redis và thời điểm invalidation/heartbeat của local cache là hai vòng đời khác nhau.
21. Có; tracking chỉ phản ánh thay đổi tại Redis, không biết PostgreSQL đổi nếu Redis chưa cập nhật.
22. Nguy cơ rò rỉ/cross-tenant; cache key phải gắn scope và có authorization.

## 26. Checklist trước khi đưa vào production

| Hạng mục | Điều kiện cần thỏa | Bằng chứng |
| --- | --- | --- |
| Server capability | `CLIENT TRACKING` hỗ trợ trên endpoint thực | Smoke + server version/edition |
| Protocol | RESP3 push hoạt động với library thật | Integration test 2 clients |
| Product compatibility | Không dựa vào REDIRECT trên Cloud/Software | Compatibility matrix được xác minh |
| Client library | Jedis version/`CacheConfig`/cacheable commands | Dependency và test |
| Connection lifecycle | Flush khi mất listener/connection, re-register khi reconnect | Chaos/reconnect test |
| Race prevention | Không cache response cũ sau invalidation | Deterministic concurrency test |
| Mode selection | Default/OPTIN/OPTOUT/BCAST được chọn theo workload | Cache hit, invalidation QPS |
| NOLOOP | Có self-write consistency và re-track | Unit/integration test |
| Memory | Local heap và Redis tracking-table nằm trong ngân sách | Heap profile + INFO metrics |
| Cluster | Failover/reshard không trả cache stale lâu dài | Cluster test |
| Security | ACL, tenant isolation, key names, TLS | Review + penetration tests |
| Data lifecycle | TTL, delete, eviction, full cache flush | Expiration/invalidation tests |
| Performance | Hit rate, p95/p99, Redis GET QPS, invalidation overhead | Load test representative |
| Rollback | Tắt caching có thể trở về đọc Redis an toàn | Feature flag và playbook |
| Monitoring | Có cảnh báo disconnect, invalidation backlog, cache hit drop | Dashboard/alerts |

**Tiêu chí nghiệm thu quan trọng:** trong thử nghiệm hai client, một connection đọc/cached `v1`, connection khác ghi `v2`, client đầu phải nhận invalidation và đọc lại `v2`. Khi mất kết nối nhận invalidation, client **không được tiếp tục tin** local `v1` mãi. Bật CSC chỉ khi đã kiểm chứng cả trường hợp đúng và trường hợp lỗi.

## Tài liệu tham khảo

- [Redis CLIENT TRACKING — cú pháp ON/OFF, REDIRECT, BCAST, OPTIN/OPTOUT, PREFIX, NOLOOP](https://redis.io/docs/latest/commands/client-tracking/)
- [Redis CLIENT CACHING — chọn hoặc bỏ tracking cho lệnh kế tiếp](https://redis.io/docs/latest/commands/client-caching/)
- [Redis CLIENT TRACKINGINFO — flags, redirect, prefixes của connection](https://redis.io/docs/latest/commands/client-trackinginfo/)
- [Redis client-side caching — tài liệu kỹ thuật về tracking, redirect, race, disconnect](https://redis.io/docs/latest/develop/use/client-side-caching/)
- [Redis client-side caching introduction — cách hoạt động và cacheable commands](https://redis.io/docs/latest/develop/clients/client-side-caching/)
- [Redis Software/Cloud compatibility — RESP3 7.4+, không hỗ trợ REDIRECT](https://redis.io/docs/latest/operate/rs/references/compatibility/client-side-caching/)
- [Redis Jedis — tạo client với RESP3, CacheConfig và local cache](https://redis.io/docs/latest/develop/clients/jedis/connect/)
- [Redis RESP protocol specification — push messages](https://redis.io/docs/latest/develop/reference/protocol-spec/)
- [Redis CLIENT ID — ID của connection](https://redis.io/docs/latest/commands/client-id/)
- [Redis CONFIG GET — đọc cấu hình trong phạm vi quyền hạn](https://redis.io/docs/latest/commands/config-get/)
- [Redis INFO — server/client/memory/commandstats](https://redis.io/docs/latest/commands/info/)
- [Redis MONITOR — quan sát command, chỉ dùng lab có kiểm soát](https://redis.io/docs/latest/commands/monitor/)
- [Redis pipelines — gửi nhiều command mà không đợi từng reply](https://redis.io/docs/latest/develop/using-commands/pipelining/)
- [Redis Cluster specification — hash slots, routing và failover](https://redis.io/docs/latest/operate/oss_and_stack/reference/cluster-spec/)
- [Redis EXPIRE — TTL key và vòng đời dữ liệu](https://redis.io/docs/latest/commands/expire/)

**Ghi nhớ:** `CLIENT TRACKING` cho phép Redis hỗ trợ **invalidation của cache tại máy khách**, không phải tự tạo cache local. Chế độ mặc định track các key đã đọc; `OPTIN`/`OPTOUT` chọn lệnh đọc qua `CLIENT CACHING YES/NO`; `BCAST PREFIX` gửi thông báo theo namespace mà không cần đã đọc; `NOLOOP` bỏ thông báo từ chính writer nhưng có rủi ro **mất theo dõi sau ghi**. RESP3 push có thể đi cùng connection; RESP2 trên Redis Open Source cần mô hình `REDIRECT` khi dùng hai kết nối và phải xử lý race. Độ tin cậy của giải pháp phụ thuộc **cache library, connection lifecycle, flush-on-disconnect, giới hạn RAM, bảo mật và kiểm thử lỗi** chứ không chỉ một lệnh `CLIENT TRACKING ON`.
