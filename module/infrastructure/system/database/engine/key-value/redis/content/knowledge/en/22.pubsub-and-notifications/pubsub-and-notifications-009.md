# Thiết kế thông báo làm mới dữ liệu và đồng bộ máy khách bằng Redis

Trong hệ thống nhiều ứng dụng hoặc nhiều instance Java, dữ liệu có thể được lưu tại database, Redis và cache cục bộ của từng tiến trình. Khi người dùng đổi hồ sơ, cập nhật tồn kho hoặc thay cấu hình, những tiến trình khác cần biết **dữ liệu nào đã thay đổi** để tránh phục vụ giá trị cũ. Một lựa chọn quen thuộc là **Redis Pub/Sub**: bên ghi phát một thông báo, các bên đang theo dõi channel nhận thông báo và làm mới hoặc vô hiệu hóa cache của mình.

Tuy nhiên, **Pub/Sub không phải hệ thống giao hàng bảo đảm**. Redis không giữ lịch sử message để subscriber nhận lại sau khi mất kết nối, không có cơ chế ACK riêng cho mỗi subscriber và không tự phát lại bản tin bị bỏ lỡ. Vì vậy, kiến trúc đúng không thể chỉ là “ghi xong thì `PUBLISH`, mọi client chắc chắn sẽ đồng bộ”. Cần chọn hợp đồng thông báo, cách kiểm tra version, chiến lược làm mới, xử lý race condition, cơ chế tái đồng bộ và giải pháp thay thế khi việc bỏ sót là không chấp nhận được.

Bài học thuộc chương **Pub/Sub và thông báo** của mô-đun Redis, liên hệ với String, Hash, Set, Sorted Set, Streams, TTL, cache, replication, clustering, Java client và giám sát vận hành. Trọng tâm là **thiết kế thông báo làm mới dữ liệu và đồng bộ máy khách**, từ một ví dụ thực hành đơn giản đến các quyết định production.

> **Phạm vi:** Ví dụ dùng Redis dành riêng cho thực hành và các key/channel bắt đầu bằng `demo:notify:` hoặc `app:cache:`. Không bật keyspace notifications hoặc thay cấu hình Redis dùng chung nếu chưa đánh giá tác động và quyền quản trị. Những ví dụ Java minh họa nguyên tắc; ứng dụng production cần bổ sung bảo mật, giám sát, đóng kết nối và kiểm thử với phiên bản client thật.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Mô tả luồng **ghi dữ liệu → phát invalidation → subscriber cập nhật cache → người đọc nhận phiên bản mới**.
2. Dùng `SUBSCRIBE`, `PSUBSCRIBE` và `PUBLISH` để phát thông báo, hiểu kết quả `PUBLISH` **không phải xác nhận xử lý nghiệp vụ**.
3. Phân biệt **cache invalidation**, **refresh notification**, **push toàn bộ dữ liệu** và **tín hiệu thay đổi có version**.
4. Giải thích ngữ nghĩa **at-most-once** của Redis Pub/Sub, các tình huống mất message và giới hạn khi subscriber disconnect.
5. Thiết kế payload nhỏ có `entity`, `id`, `version`, `action` và thông tin an toàn cần thiết, không gửi dữ liệu nhạy cảm không cần thiết.
6. Xử lý thông báo đến trễ, đảo thứ tự, fetch cũ đang chạy dở và ghi đè cache mới bằng dữ liệu cũ.
7. Định nghĩa cơ chế **reconnect + resync + TTL fallback + reconciliation**, ngay cả khi Pub/Sub có vẻ hoạt động tốt.
8. Phân biệt Pub/Sub ứng dụng với **keyspace notifications** và **server-assisted client-side caching (`CLIENT TRACKING`)**.
9. Lựa chọn khi nào nên dùng **Redis Streams/consumer group hoặc transactional outbox** thay vì Pub/Sub.
10. Viết một ví dụ Java Lettuce có subscriber connection riêng, xử lý callback nhanh và cơ chế phát hiện quá tải.
11. Hiểu thiết kế global Pub/Sub và sharded Pub/Sub trong Redis Cluster, cũng như chi phí fan-out.
12. Kiểm thử race condition, mất kết nối và các chỉ số vận hành của cơ chế đồng bộ dữ liệu.

## 2. Bài toán đồng bộ dữ liệu trong hệ thống nhiều máy khách

Giả sử một ứng dụng quản lý tài khoản có:

- **Database** là nguồn chính của tên hiển thị, trạng thái và quyền người dùng.
- **Redis** chứa hồ sơ đã cache theo key `user:42:profile`.
- **Java API A, B, C** có cache RAM cục bộ để giảm số lượt gọi Redis.
- **Browser** kết nối tới backend qua HTTP, WebSocket hoặc Server-Sent Events (SSE).

Khi người dùng 42 đổi tên từ `Linh` thành `Linh Nguyễn`, những nơi còn giữ tên cũ cần được cập nhật hoặc loại bỏ.

```mermaid
flowchart LR
    Writer["API A: cập nhật hồ sơ"] --> DB["Nguồn dữ liệu chính"]
    DB --> Cache["Redis key user:42:profile"]
    Writer -->|"PUBLISH invalidate user:42, v18"| Pub["Redis Pub/Sub"]
    Pub --> B["API B: local cache"]
    Pub --> C["API C: local cache"]
    B -->|"cache miss / refetch"| Cache
    C -->|"cache miss / refetch"| Cache
    B --> Browser["WebSocket/SSE/HTTP tới browser"]
```

Luồng trên chỉ là **mô hình thông thường**, không phải một giao dịch phân tán. Nếu database đã commit nhưng tiến trình writer crash trước khi `PUBLISH`, các API còn lại có thể không được báo ngay. Nếu một subscriber đang mất kết nối, nó sẽ không nhận được Pub/Sub message đã phát trong thời gian đó.

**Nguyên tắc nền tảng:** thông báo giúp tăng **tốc độ hội tụ về trạng thái mới**, nhưng nguồn dữ liệu và cơ chế tái đồng bộ mới quyết định hệ thống có thể phục hồi chính xác sau sự cố hay không.

### 2.1. Phân biệt các lớp cache

| Lớp | Ví dụ | Cách làm mới phù hợp |
| --- | --- | --- |
| Database nguồn | PostgreSQL/MySQL hoặc nguồn nghiệp vụ | Transaction và version của bản ghi |
| Redis data cache | `user:42:profile` | Ghi lại/invalidate theo quy tắc cache |
| JVM local cache | Caffeine/ConcurrentHashMap | Xóa key hoặc làm mới khi nhận tín hiệu |
| Browser state | Dữ liệu màn hình hồ sơ | SSE/WebSocket hoặc refetch HTTP |
| CDN/proxy cache | HTTP response công khai | TTL, purge/invalidation riêng theo nền tảng |

Một lệnh `PUBLISH` tới Redis **không trực tiếp làm browser nhận message**. Browser thường cần một gateway/service được phép subscribe Redis và chuyển thông báo qua WebSocket/SSE, hoặc đơn giản nhận biết dữ liệu cũ rồi gọi HTTP để lấy lại.

## 3. Redis Pub/Sub vận hành thế nào?

Các lệnh cơ bản:

| Lệnh | Chức năng | Đặc tính |
| --- | --- | --- |
| `SUBSCRIBE channel [channel ...]` | Theo dõi các channel cụ thể | Giữ kết nối cho việc nhận message |
| `PSUBSCRIBE pattern [pattern ...]` | Theo dõi channel bằng glob pattern | Ví dụ `app:cache:*` |
| `PUBLISH channel message` | Phát message | Không ghi message vào lịch sử |
| `UNSUBSCRIBE [channel ...]` | Bỏ subscribe theo channel | Dùng trên connection subscriber |
| `PUNSUBSCRIBE [pattern ...]` | Bỏ pattern subscription | Chỉ áp dụng pattern |
| `PUBSUB CHANNELS [pattern]` | Xem channel đang có subscriber theo phạm vi lệnh | Không phải danh sách message |
| `PUBSUB NUMSUB [channel ...]` | Xem số subscriber theo channel được hỏi | Không chứng minh ai đã xử lý thành công |

### 3.1. Hai terminal tối thiểu

**Terminal A:** mở một subscriber và giữ nguyên tiến trình:

```bash
redis-cli SUBSCRIBE app:cache:invalidate
```

**Terminal B:** gửi một message:

```bash
redis-cli PUBLISH app:cache:invalidate '{"entity":"user","id":"42","version":18,"action":"invalidate"}'
```

Terminal A sẽ thấy channel và nội dung JSON text dưới dạng sự kiện `message`. Redis không phân tích JSON này để quyết định key nào cần xóa; **subscriber tự giải mã và thực thi logic ứng dụng**.

Phản hồi `PUBLISH` thường là số client đã nhận phát tin theo ngữ nghĩa publish/subscription của Redis tại thời điểm đó. Nếu trả `1`, **không** có nghĩa subscriber đã xóa cache thành công, đã đọc từ database mới hay browser đã hiển thị dữ liệu mới.

### 3.2. Thử trường hợp không có subscriber

Đóng Terminal A rồi chạy lại Terminal B:

```bash
redis-cli PUBLISH app:cache:invalidate '{"entity":"user","id":"42","version":19,"action":"invalidate"}'
```

Nếu không có subscriber phù hợp, phản hồi có thể bằng `0`. Message **không được giữ lại** để khi Terminal A đăng ký lại thì nhận bản tin cũ.

Đây là hành vi thiết kế của Pub/Sub, không phải sự cố mà Redis cần phục hồi bằng replay. Nếu nghiệp vụ bắt buộc lưu và xử lý mọi sự kiện, cần một mô hình khác.

### 3.3. Pattern subscription

```bash
redis-cli PSUBSCRIBE 'app:cache:*'
```

Một subscriber theo pattern có thể nhận thông báo trên `app:cache:invalidate`, `app:cache:refresh`... Kết quả thường là loại `pmessage` với thông tin pattern, channel thật và payload.

**Không mở pattern quá rộng** như `*` trên Redis đang chạy nhiều dịch vụ: nó có thể nhận lượng message khổng lồ và tạo rủi ro lộ metadata giữa ứng dụng. Dùng namespace channel cùng ACL phù hợp.

## 4. Ngữ nghĩa giao nhận: tại sao phải thiết kế cho việc bỏ sót?

Redis Pub/Sub có ngữ nghĩa **at-most-once** đối với message được phát tới subscriber: thông báo không được tự động phát lại khi client đã bỏ lỡ. Kênh Pub/Sub không có backlog theo từng subscriber, không có delivery count, pending list hay `XACK`.

Những tình huống bỏ sót:

- Subscriber khởi động **sau** khi message đã được publish.
- Subscriber tạm mất mạng hoặc reconnect đúng lúc writer phát thông báo.
- Subscriber xử lý chậm, mất khả năng theo kịp hoặc bị ngắt kết nối vì giới hạn buffer/chính sách hệ thống.
- API instance restart, deploy hoặc bị kill.
- Redis failover/reconfiguration làm connection bị gián đoạn.
- Phần mềm subscriber nhận được message nhưng crash trước khi thực hiện invalidate.
- Thread callback không block nhưng hàng đợi xử lý cục bộ bị đầy và ứng dụng chủ động bỏ message.

```mermaid
sequenceDiagram
    participant W as Writer
    participant R as Redis Pub/Sub
    participant B as API B
    W->>R: PUBLISH invalidate user:42 v18
    R-->>B: message v18
    B->>B: invalidate cache
    B-xR: disconnect
    W->>R: PUBLISH invalidate user:42 v19
    Note over R,B: B bỏ lỡ v19; Redis không giữ backlog
    B->>R: reconnect + SUBSCRIBE
    Note over B: Phải resync/TTL fallback, không chỉ đợi message mới
```

### 4.1. Mức độ bảo đảm cần đặt đúng tên

- **Pub/Sub nhận ngay khi đang subscribe:** hữu ích cho thông báo realtime tương đối nhanh.
- **Không có ACK của nghiệp vụ:** sender không biết subscriber đã invalidate thành công.
- **Không có replay:** subscriber reconnect sẽ không tự lấy message cũ.
- **Không có exactly-once:** nếu ứng dụng tự phát lại, có thể xử lý một thông báo nhiều lần.
- **Thứ tự tương đối:** các message qua cùng luồng publish/server có thể được quan sát theo thứ tự phục vụ tương ứng, nhưng không nên suy ra một **thứ tự toàn cục xuyên nhiều channel, nhiều writer, shard và lần reconnect**.

Với cache invalidation, việc **xử lý cùng một thông báo hai lần** thường chấp nhận được nếu thao tác idempotent. Nhưng việc **bỏ sót thông báo** vẫn có thể khiến dữ liệu cũ lưu lâu; đó là lý do cần TTL, version và resync.

## 5. Chọn mô hình thông báo: invalidate, refresh hay gửi dữ liệu đầy đủ?

Ba kiểu payload hay gặp:

### 5.1. Invalidation: thông báo rằng cache không còn đáng tin

```json
{
  "type": "user.changed",
  "action": "invalidate",
  "entity": "user",
  "id": "42",
  "version": 18
}
```

Khi nhận, subscriber **xóa hoặc đánh dấu stale** mục `user:42:profile` trong cache cục bộ. Lần đọc tiếp theo lấy bản mới từ nguồn.

Ưu điểm:

- Payload nhỏ, không phải phát toàn bộ hồ sơ.
- Không đưa thông tin người dùng nhạy cảm lên channel.
- Thao tác `invalidate(key)` thường dễ làm idempotent.
- Subscriber có quyền quyết định lúc nào fetch; tránh refetch khi không có ai đọc.

Nhược điểm: request sau đó có thể chịu cache miss hoặc nhiều instance cùng fetch tạo thác tải lên nguồn. Cần single-flight/coalescing, giới hạn concurrency và TTL phù hợp.

### 5.2. Refresh hint: chủ động lấy lại dữ liệu

```json
{
  "type": "config.changed",
  "action": "refresh",
  "entity": "feature-config",
  "id": "checkout",
  "version": 31
}
```

Subscriber nhận message và đặt công việc **lấy lại bản mới** vào queue xử lý riêng. Phù hợp nếu muốn cache nóng luôn sẵn sàng hoặc dữ liệu cần được đồng bộ sớm.

Nhược điểm: nếu 1.000 instance cùng refetch một key lớn, thông báo một lần có thể gây **refresh storm**. Cần debounce, random jitter, giới hạn số fetch đồng thời hoặc phân tầng cache.

### 5.3. Push toàn bộ dữ liệu

```json
{
  "type": "config.changed",
  "action": "replace",
  "entity": "feature-config",
  "id": "checkout",
  "version": 31,
  "value": { "enabled": true, "rolloutPercent": 25 }
}
```

Có thể giảm một lần read-back nếu payload nhỏ, công khai với đúng subscriber và không cần soát nguồn lại. Nhưng rủi ro:

- Message lớn nhân với số subscriber gây nhiều network traffic.
- Đến chậm có thể ghi đè phiên bản mới.
- Dữ liệu nhạy cảm lan tới nhiều connection.
- Mỗi client phải tương thích với schema/phiên bản payload.
- Nếu bỏ sót, client vẫn cần đường resync.

**Khuyến nghị cho nhiều cache ứng dụng:** bắt đầu từ **invalidation kèm entity ID và version**, chỉ push dữ liệu khi có lý do hiệu năng/chất lượng rõ và quyền truy cập phù hợp.

## 6. Thiết kế channel, payload và version

### 6.1. Quy ước channel

Một quy ước có thể là:

```text
app:cache:invalidate
app:cache:refresh
app:config:changed
app:inventory:changed
```

**Channel không nhất thiết là key Redis**. `PUBLISH app:cache:invalidate ...` không tạo String/Hash key `app:cache:invalidate` và `DEL app:cache:invalidate` không xóa lịch sử Pub/Sub vì không có lịch sử đó.

Có thể chia theo domain để giới hạn fan-out. Không tạo channel theo thông tin bí mật hay theo từng kết nối browser nếu không có nhu cầu và cơ chế phân quyền rõ ràng.

### 6.2. Envelope có version

Ví dụ chuẩn hóa:

```json
{
  "schemaVersion": 1,
  "eventId": "profile-42-v18",
  "type": "user.changed",
  "entity": "user",
  "id": "42",
  "version": 18,
  "action": "invalidate",
  "publishedAt": "2026-11-29T01:30:00Z"
}
```

Các field phục vụ mục tiêu khác nhau:

| Field | Ý nghĩa | Lưu ý |
| --- | --- | --- |
| `schemaVersion` | Phiên bản định dạng event | Không đồng nghĩa phiên bản dữ liệu |
| `eventId` | ID của thông báo | Giúp log/deduplicate, không tạo replay trong Pub/Sub |
| `type` | Loại thay đổi nghiệp vụ | Không nhét toàn bộ thông tin nhạy cảm vào type |
| `entity` / `id` | Bản ghi cần invalidate | Cần validate để không xóa nhầm namespace |
| `version` | Thứ tự cập nhật **của thực thể** | Phải tăng/được gán đúng tại nguồn, không tự lấy từ đồng hồ |
| `action` | Invalidate, refresh hoặc replace | Subscriber phải định nghĩa hành vi từng action |
| `publishedAt` | Thời điểm phát, hữu ích cho metric | Đồng hồ không đủ để quyết định dữ liệu nào mới hơn |

Một **version tăng đơn điệu theo từng entity** hoặc một sequence được nguồn quản lý giúp subscriber không ghi đè bản mới bởi event cũ. `publishedAt` có thể giúp quan sát độ trễ nhưng **không phải** khóa phiên bản chắc chắn: đồng hồ giữa máy có thể lệch và thời gian publish không phản ánh thứ tự commit.

### 6.3. Không dùng message làm nguồn dữ liệu chính

Một event `invalidate` phải gắn với một **nguồn dữ liệu có thể đọc lại**: database, Redis key hoặc API có version. Nếu subscriber chỉ biết “dữ liệu đã đổi” nhưng không thể tải trạng thái cuối cùng, Pub/Sub không tự cung cấp dữ liệu đó.

Đặt câu hỏi trước triển khai: “Một subscriber mất mạng trong 30 phút rồi quay lại sẽ lấy đúng trạng thái ở đâu?” Nếu không trả lời được, thiết kế vẫn thiếu đường phục hồi.

## 7. Luồng cập nhật và thứ tự write → publish

Một phương án đơn giản khi **Redis cũng là nơi giữ dữ liệu mới nhất**:

```text
1. Ghi dữ liệu user:42:profile version=18 vào Redis.
2. PUBLISH app:cache:invalidate (user,42,18).
3. Subscriber xóa cache JVM và tải lại khi cần.
```

**Không nên phát “đã cập nhật” trước khi dữ liệu mới thật sự có thể được đọc.** Nếu publish trước write, subscriber có thể refetch đúng lúc nguồn còn phiên bản cũ.

### 7.1. Hai lệnh riêng không phải giao dịch

Ví dụ hai lệnh độc lập:

```bash
redis-cli HSET demo:notify:user:42 name 'Linh Nguyen' version 18
redis-cli PUBLISH app:cache:invalidate '{"entity":"user","id":"42","version":18,"action":"invalidate"}'
```

Có một khoảng trống giữa `HSET` và `PUBLISH`; tiến trình có thể chết sau khi ghi nhưng trước khi publish. Khi đó cache của subscriber khác chỉ trở nên đúng qua TTL/resync hoặc các cơ chế bổ sung.

### 7.2. Nếu dữ liệu và publish cùng ở Redis, có thể gom bằng MULTI/EXEC

Trong **cùng một phiên `redis-cli` tương tác**:

```redis
MULTI
HSET demo:notify:user:42 name "Linh Nguyen" version 19
PUBLISH app:cache:invalidate {"entity":"user","id":"42","version":19,"action":"invalidate"}
EXEC
```

Redis queue hai lệnh, rồi thực thi chúng theo thứ tự khi `EXEC` chạy, không để client khác chen command vào giữa. Vì lệnh `PUBLISH` đứng sau `HSET`, subscriber xử lý message sẽ có cơ sở đọc lại dữ liệu đã cập nhật trên primary phù hợp.

Nhưng:

- `MULTI/EXEC` **không rollback những thay đổi đã thực thi** khi một lệnh phát sinh lỗi runtime.
- Nếu client mất phản hồi `EXEC`, không thể tự biết transaction đã chạy hay chưa.
- Redis Pub/Sub vẫn **không phát lại** message khi subscriber vắng mặt.
- Giá trị `version 19` trong lab được gán thủ công; trong hệ thống nhiều writer phải có cơ chế tăng phiên bản/compare-and-set đúng.
- Nếu subscriber đọc **replica**, replication bất đồng bộ có thể khiến nó đọc phiên bản cũ dù primary đã cập nhật.

**Transaction giúp tổ chức hai thao tác cùng Redis**, không biến Redis Pub/Sub thành hàng đợi bền vững.

### 7.3. Nếu nguồn chính là database ngoài Redis

Ví dụ PostgreSQL commit thay đổi rồi Java gọi `PUBLISH` Redis. Không có transaction Redis nào có thể tự gộp nguyên tử **PostgreSQL COMMIT + Redis PUBLISH**.

Với thông báo chỉ để giảm độ trễ cache, có thể chấp nhận bỏ sót và dựa vào TTL/resync. Nếu yêu cầu **phải phát thông báo cho mọi thay đổi đã commit**, nên cân nhắc **transactional outbox**:

```text
Database transaction:
  UPDATE user version=18
  INSERT outbox(eventId, entityId, version, type)
COMMIT

Outbox relay (retry được):
  đọc outbox -> ghi sự kiện vào stream/broker bền vững
  đánh dấu đã chuyển thành công (idempotent)

Consumers:
  đọc stream/broker -> áp dụng idempotent -> ACK
  có thể PUBLISH thêm invalidate như nhánh nhanh
```

Outbox giúp tránh khoảng trống “DB commit nhưng sự kiện chưa được ghi nhận”. Tuy nhiên, bản thân relay có thể phát lại event nên consumer vẫn cần idempotency. **Chỉ PUBLISH từ outbox** mà không có kênh bền vững đến consumer vẫn không bảo đảm mọi subscriber nhận được.

## 8. Cache invalidation đúng: nhận event không được ghi đè bản mới

Một quy tắc tối thiểu khi cache lưu cả giá trị và version:

```text
Cache local hiện có user:42, version=18.

Nhận invalidate version=19:
  nếu cached.version < 19:
      xóa/đánh dấu stale user:42
  ngược lại:
      bỏ qua vì cache đã không cũ hơn event
```

Ví dụ giả mã:

```text
onInvalidation(event):
    validate(event.schemaVersion, event.entity, event.id)
    key = localKeyFor(event.entity, event.id)
    latestNotifiedVersion[key] =
        max(latestNotifiedVersion[key], event.version)

    cached = localCache.get(key)
    if cached != null && cached.version < event.version:
        localCache.invalidate(key)
```

Không nên lấy payload event từ client không tin cậy rồi dùng trực tiếp làm key tùy ý hoặc thực hiện hành động quyền cao. Mọi event cần được parse, giới hạn kích thước và validate schema.

### 8.1. Thông báo cũ đến sau thông báo mới

Giả sử một cache đã có version 21, nhưng message version 20 đến trễ:

- Với **invalidation**, xóa cache v21 là thao tác thừa; hệ thống vẫn đúng nhưng giảm hiệu năng.
- Với **push replacement**, ghi dữ liệu v20 đè v21 là **sai**.

Vì thế khi push dữ liệu, phải làm update có điều kiện:

```text
if event.version > cached.version:
    replace(event.value, event.version)
else:
    ignore
```

Điều kiện này bảo vệ khỏi thông báo cũ. Nó không tự phát hiện tất cả thông báo bị mất; cần resync và nguồn version đáng tin cậy.

### 8.2. Version phải gắn với dữ liệu chứ không chỉ message

Nếu writer A và B cùng cập nhật entity, một bộ đếm event ngoài nguồn có thể tăng không trùng nhưng vẫn không phản ánh đúng thứ tự commit của dữ liệu. Version phải được cấp/kiểm soát trong đường ghi có tính nhất quán, chẳng hạn optimistic locking ở DB hoặc lệnh update có điều kiện ở Redis.

Không chỉ lấy timestamp trên máy phát và xem giá trị lớn nhất luôn là dữ liệu mới nhất.

## 9. Race condition: invalidate trong lúc một request đang tải dữ liệu

Đây là một lỗi rất dễ lọt qua kiểm thử đơn giản:

```mermaid
sequenceDiagram
    participant Q as Request
    participant C as Local Cache
    participant D as Nguồn dữ liệu
    participant S as Subscriber
    Q->>C: cache miss, bắt đầu load user:42
    Q->>D: GET profile (đọc v17)
    Note over Q,D: Load v17 đang chậm
    S->>C: invalidate user:42 v18
    C->>C: xóa entry (nếu có)
    D-->>Q: trả v17
    Q->>C: put v17 sau invalidate
    Note over C: Cache trở lại dữ liệu stale nếu không có guard
```

Subscriber đã invalidate đúng nhưng request cũ **điền lại phiên bản cũ** vào cache sau đó. Chỉ gọi `cache.invalidate(key)` trong callback **không đủ**.

### 9.1. Bảo vệ bằng generation/epoch

Một cách thiết kế:

1. Mỗi key local có `generation` hoặc `invalidationEpoch`.
2. Trước khi bắt đầu load từ nguồn, request ghi nhớ generation hiện tại.
3. Khi nhận invalidate, tăng generation và đánh dấu version tối thiểu cần có.
4. Khi load trả về, chỉ cache kết quả nếu **generation chưa thay đổi** và version của dữ liệu đáp ứng điều kiện tối thiểu.
5. Nếu generation đổi, bỏ kết quả cũ hoặc đọc lại theo chính sách.

```text
load(key):
    capturedGeneration = generation[key]
    data = source.read(key)

    if generation[key] != capturedGeneration:
        discard cache fill
        return retryOrReadLatest()

    if data.version < minAcceptableVersion[key]:
        discard cache fill
        return retryOrReadLatest()

    localCache.put(key, data)
    return data
```

Đây là **pseudocode**, không phải atomic operation thật của ConcurrentHashMap. Các bước kiểm tra và ghi cache phải được phối hợp phù hợp để subscriber không thể invalidate **giữa check và put** mà vẫn cho phép put stale. Có thể dùng per-key lock, thao tác cập nhật có điều kiện hoặc metadata version bất biến trong cấu trúc cache.

### 9.2. Tránh refresh storm

Nếu 500 instance cùng nhận event v18 rồi lập tức tải hồ sơ, nguồn có thể bị đột biến tải. Những lựa chọn:

- Invalidate **lazy** rồi load khi có request thật.
- Single-flight: nhiều request cùng key chia sẻ một lượt load.
- Debounce các event liên tiếp theo entity trong khoảng ngắn.
- Jitter nhỏ trên refresh chủ động.
- Giới hạn số fetch đang chạy và backpressure.
- Nếu phù hợp, đọc từ Redis data cache trung gian thay vì đổ toàn bộ xuống DB.

Không áp dụng jitter bằng cách giữ dữ liệu đã biết sai thêm nhiều phút cho những thao tác cần tính đúng ngay (ví dụ phân quyền). Với dữ liệu bảo mật/quan trọng, thiết kế nguồn kiểm tra có tính nhất quán cao hơn.

## 10. Reconnect, resubscribe và resynchronization

**Quy tắc then chốt:** reconnect chỉ phục hồi **kênh nhận message từ thời điểm mới**, không bù các message đã phát trong khi subscriber offline.

Một state machine tối thiểu:

```mermaid
stateDiagram-v2
    [*] --> Connecting
    Connecting --> Subscribed: Kết nối + subscribe thành công
    Subscribed --> Suspect: Disconnect, lỗi callback hoặc queue overflow
    Suspect --> Reconnecting: Backoff
    Reconnecting --> Resyncing: Subscribe lại
    Resyncing --> Subscribed: Kiểm chứng/tải lại dữ liệu
    Reconnecting --> Reconnecting: Retry có giới hạn và jitter
```

### 10.1. Cần làm gì sau reconnect?

Có ít nhất ba chiến lược:

**A. Xóa toàn bộ local cache rồi nạp lại khi cần**

- Đơn giản, bảo đảm không tiếp tục tin những entry tồn tại từ trước thời gian bị mất thông báo.
- Có thể gây cache miss bùng nổ sau reconnect, nên dùng lazy reload/single-flight.

**B. So sánh version và tải phần đã đổi**

- Nguồn có thể cung cấp danh sách entity có version cao hơn mốc đồng bộ đã biết.
- Cần API/query đáng tin cậy; Pub/Sub không tự cho danh sách thay đổi trong khoảng offline.

**C. Replay từ một log bền vững**

- Dùng Redis Streams, database change log, outbox/broker có offset.
- Khôi phục các thay đổi bỏ sót rồi tiếp tục nhận thông báo realtime.

Chọn theo quy mô cache và mức độ nghiêm trọng của stale data. Nếu cache chỉ giữ vài nghìn key, **clear-on-reconnect** thường là phương án đơn giản. Nếu cache hàng triệu key, cần cơ chế version/reconciliation hoặc thiết kế cache theo tầng.

### 10.2. Thứ tự resubscribe và full resync

Một trình tự thiết kế hợp lý:

1. Đặt cache vào trạng thái **suspect/stale** ngay khi mất kết nối hoặc phát hiện queue overflow.
2. Thiết lập lại kết nối Pub/Sub và **xác nhận subscribe thành công**.
3. Thực hiện full resync hoặc invalidation local; mọi message đến trong quá trình này phải được giữ/áp dụng đúng version.
4. Chỉ đánh dấu `HEALTHY` khi có thể bảo đảm kết quả đọc không dùng các entry cũ chưa được kiểm chứng.
5. Tiếp tục theo dõi disconnect/queue đầy và lặp quy trình khi cần.

Tránh “resync xong mới subscribe” mà không có bước đối soát, vì update có thể xảy ra trong khoảng giữa và lại bị bỏ lỡ. Cũng không nên clear cache một lần rồi **không theo dõi message tới giữa quá trình fetch**; version/generation vẫn cần được duy trì.

### 10.3. TTL fallback và periodic reconciliation

Nếu bỏ sót một invalidation, local cache với TTL hữu hạn sẽ tự hết hạn sau một thời gian; đây là **giới hạn trên xấp xỉ của thời gian stale trong điều kiện cache được refresh đúng**, không phải SLA tức thì do Pub/Sub bảo đảm.

Có thể kết hợp:

- TTL local cache hữu hạn.
- Jitter trên TTL để tránh nhiều key hết hạn cùng lúc.
- Periodic refresh/check version cho các key quan trọng.
- Cảnh báo khi subscriber disconnect hoặc cache chưa resync xong.
- Read-through từ nguồn khi phiên bản cache không đủ tin cậy.

**Không dùng local cache TTL dài vô hạn** cho dữ liệu quyền truy cập, số dư hoặc trạng thái có yêu cầu chặt chẽ nếu đường duy nhất để làm mới là Pub/Sub best effort.

## 11. Phân biệt application Pub/Sub và keyspace notifications

Redis có hai khái niệm dễ bị nhầm:

- **Application Pub/Sub:** ứng dụng tự `PUBLISH` payload theo hợp đồng do mình định nghĩa.
- **Keyspace notifications:** Redis phát thông báo về **sự kiện trên key**, ví dụ key hết hạn hoặc bị xóa, khi cấu hình tương ứng được bật.

Keyspace notifications cũng sử dụng cơ chế Pub/Sub, nên **không có bảo đảm replay hay giao hàng bền vững**.

### 11.1. Bật nhận thông báo key hết hạn trên Redis lab

Chỉ thực hiện khi có quyền quản trị môi trường lab riêng:

```bash
redis-cli CONFIG GET notify-keyspace-events
redis-cli CONFIG SET notify-keyspace-events Ex
```

Trong giá trị `Ex`:

- `E`: bật **keyevent channel**, ví dụ `__keyevent@0__:expired`.
- `x`: chọn nhóm sự kiện **expired**.

Mở Terminal A:

```bash
redis-cli SUBSCRIBE '__keyevent@0__:expired'
```

Ở Terminal B:

```bash
redis-cli SET demo:notify:expire-example value EX 3
```

Khi key được Redis xử lý là hết hạn, subscriber có thể nhận payload chứa tên key `demo:notify:expire-example`. Thời điểm nhận **không nhất thiết trùng chính xác mốc TTL vừa về 0**, vì cơ chế expiration của Redis không phải scheduler phát sự kiện đúng từng mili giây.

### 11.2. Các lưu ý rất quan trọng

- Cấu hình `notify-keyspace-events` có chi phí, **không bật mọi loại event** nếu không cần.
- Keyevent/keyspace notifications là **best effort**. Client tắt hoặc offline có thể bỏ lỡ.
- Sự kiện `expired` không có nội dung value của key đã hết hạn.
- Sự kiện `DEL` không giống `expired`; muốn nhận cả delete cần đúng nhóm sự kiện tương ứng.
- Database number trong channel (ví dụ `@0`) phải đúng database được dùng; Redis Cluster có giới hạn database phù hợp với cách vận hành Cluster.
- Không dựa keyspace notifications làm hệ thống **job scheduling bảo đảm thực thi đúng giờ** hoặc audit log đầy đủ.
- `CONFIG SET` có thể bị hạn chế bởi managed Redis/ACL; ứng dụng không nên tự đổi config production khi startup.

Khi mục tiêu chỉ là invalidate một loại cache ở đúng thời điểm ứng dụng đã commit, **application event có version** thường biểu đạt ý nghĩa nghiệp vụ rõ hơn event keyspace thô.

## 12. CLIENT TRACKING: server-assisted client-side caching

Redis hỗ trợ **server-assisted client-side caching** từ Redis 6.0 thông qua `CLIENT TRACKING`. Cơ chế này giải quyết bài toán gần giống invalidation cache, nhưng khác với application Pub/Sub:

- Redis theo dõi hoặc suy ra những key client có thể đang cache.
- Khi key thay đổi, Redis có thể gửi **invalidation message** theo cấu hình tracking.
- Ứng dụng/driver quản lý local cache và xử lý invalidation.
- Không cần service nghiệp vụ `PUBLISH` một message thủ công mỗi lần ghi **nếu cơ chế tracking phù hợp**.
- Nó **không** thay thế hoàn toàn yêu cầu consistency ứng dụng, reconnect, TTL hoặc invalidation của nguồn dữ liệu ngoài Redis.

### 12.1. Tracking theo key đã đọc

Dùng một **String key riêng** để ví dụ `GET` và `SET` có kiểu dữ liệu thống nhất. Chuẩn bị ở Terminal C:

```bash
redis-cli SET demo:notify:tracking:profile:42 '{"name":"Old"}'
```

Mở **Terminal A** bằng một client RESP3 có hỗ trợ xử lý invalidation push, rồi bật tracking và đọc key:

```redis
CLIENT TRACKING ON
GET demo:notify:tracking:profile:42
```

**Terminal B** thay đổi cùng String key:

```bash
redis-cli SET demo:notify:tracking:profile:42 '{"name":"New"}'
```

Connection A có thể nhận invalidation cho key đã đọc theo cách client/RESP hỗ trợ. Để quan sát đúng luồng, phải **thiết lập tracking trước GET và chỉ SET sau khi GET hoàn tất**. Trên `redis-cli` cần chọn RESP3, ví dụ kết nối bằng `redis-cli -3` nếu phiên bản hỗ trợ, và driver phải xử lý push message thay vì đọc response theo giả định mỗi request chỉ có một reply.

### 12.2. Các chế độ có ý nghĩa vận hành

| Tùy chọn | Mục tiêu | Đánh đổi |
| --- | --- | --- |
| `CLIENT TRACKING ON` | Theo dõi key phù hợp với truy cập client | Server phải quản lý metadata tracking theo chế độ |
| `BCAST` | Phát invalidation theo broadcast/prefix thay vì bảng key đọc cụ thể | Nhiều invalidation hơn, giảm nhu cầu theo dõi từng key |
| `PREFIX` | Giới hạn namespace trong chế độ phù hợp | Phải thiết kế prefix tránh chồng lấn ngoài ý muốn |
| `OPTIN` | Chỉ track những command được client chủ động đánh dấu | Cần API client phối hợp `CLIENT CACHING YES` |
| `OPTOUT` | Track theo mặc định trừ những command được loại trừ | Có thể track quá rộng nếu không kiểm soát |
| `NOLOOP` | Giảm invalidation do chính client thực hiện | Client phải tự cập nhật/xóa local cache sau write của mình |
| `REDIRECT` | Điều hướng invalidation sang một connection thích hợp, hữu ích với RESP2 | Quản lý receiver và reconnect phức tạp hơn |

**Phân biệt:** `CLIENT TRACKING` là cơ chế invalidation do Redis hỗ trợ, **không phải** “subscriber của `app:cache:invalidate` tự nhiên nhận mọi thay đổi Hash/String”.

### 12.3. Khi nào dùng tracking thay application Pub/Sub?

Ưu tiên đánh giá tracking khi:

- Nguồn cache là Redis key thật, ứng dụng chỉ cần biết key nào đã thay đổi.
- Driver hỗ trợ RESP/Push hoặc cách nhận invalidation tương thích.
- Số lượng key cache cục bộ và pattern truy cập phù hợp với mode tracking.
- Không cần payload nghiệp vụ như `order.status.changed` hoặc `entityVersion` từ database ngoài Redis.

Ưu tiên application Pub/Sub khi:

- Sự kiện cần mang ý nghĩa domain (cập nhật quyền, đổi cấu hình).
- Một thay đổi ở DB dẫn tới invalidate nhiều cache key theo quy tắc nghiệp vụ.
- Subscriber không chỉ là cache client, mà còn là service cần làm hành động nhẹ có khả năng bỏ sót chấp nhận được.

Nếu **không được phép bỏ sót**, cả tracking lẫn Pub/Sub best effort đều cần cơ chế phục hồi bổ sung hoặc được thay thế bằng một log bền vững.

## 13. Redis Streams và outbox: khi bỏ sót thông báo là không thể chấp nhận

Một thông báo “cấu hình thay đổi, hãy đọc lại khi nào tiện” có thể chấp nhận Pub/Sub + TTL. Nhưng “mỗi thanh toán phải được đối soát”, “mỗi đơn hàng phải được gửi tới kho”, hoặc “mọi thay đổi phải được audit” không thể dựa riêng Pub/Sub.

### 13.1. Pub/Sub khác Streams

| Thuộc tính | Redis Pub/Sub | Redis Streams |
| --- | --- | --- |
| Lưu message để đọc lại | Không | Có, theo retention và vòng đời Stream |
| Consumer offline nhận sự kiện cũ | Không tự nhận | Có thể đọc theo ID/offset nếu dữ liệu còn |
| ACK xử lý qua consumer group | Không | Có `XACK` |
| Pending Entries List | Không | Có với consumer group |
| Broadcast một message tới mọi subscriber hiện có | Phù hợp | Nhiều consumer group/reader có thể đọc độc lập |
| Tổ chức worker chia việc | Không phải hàng đợi công việc bền vững | Consumer group giúp phân chia việc |
| At-most-once theo Pub/Sub | Có | Ứng dụng có thể thiết kế at-least-once, không tự exactly-once |
| Phục hồi sau crash | Chỉ bằng cơ chế ngoài Pub/Sub | Offset/PEL/retry, nếu retention đủ |
| Phù hợp | Invalidation nhanh, tín hiệu nhẹ | Công việc cần replay/ACK/durability tốt hơn |

Redis Streams vẫn cần cấu hình persistence, retention, idempotency và theo dõi consumer group. Một Stream bị trim quá sớm cũng có thể mất payload trước khi worker xử lý.

### 13.2. Kiến trúc kết hợp: log bền vững + Pub/Sub realtime

```mermaid
flowchart LR
    DB["Database + outbox"] --> Relay["Outbox relay"]
    Relay --> Stream["Redis Stream / durable broker"]
    Relay --> Pub["Redis Pub/Sub: hint"]
    Pub --> Cache["API local cache<br/>invalidate nhanh"]
    Stream --> Worker["Consumer có ACK + replay"]
    Worker --> DB
    Cache -->|"Miss / resync"| DB
```

- Pub/Sub là **đường nhanh** để những client đang online xóa cache.
- Stream/broker là **đường có thể phục hồi** cho những tác vụ phải được xử lý.
- Outbox giữ liên kết giữa database commit và sự kiện cần chuyển đi.
- Consumer phải có idempotency vì replay/đổi owner có thể gây xử lý trùng.
- Không nên phát từ một luồng mà không có nguồn kiểm tra version nếu tính chính xác dữ liệu quan trọng.

### 13.3. Ví dụ tạo thông báo bền vững trong Stream

```bash
redis-cli XADD demo:notify:changes '*' \
  entity user id 42 version 20 action invalidate
redis-cli XRANGE demo:notify:changes - +
```

Stream entry có ID và tồn tại để đọc lại cho tới khi bị xóa/trim. Nhưng **`XADD` không tự đưa message vào channel Pub/Sub**; muốn đường nhanh, ứng dụng hoặc một relay phải publish thêm, và cần quản lý lỗi giữa hai thao tác.

## 14. Redis Cluster: global và sharded Pub/Sub

Redis Cluster có hai kiểu phân phối liên quan:

### 14.1. Global Pub/Sub với `PUBLISH`/`SUBSCRIBE`

Global Pub/Sub cho phép channel được publish và các subscriber phù hợp nhận message qua cơ chế phân phối của Cluster. Tùy topology và số node, việc phát rộng có thể tạo thêm traffic trong Cluster.

Không mặc định chi phí bằng một lần gửi cho mọi hệ thống, đặc biệt khi lượng channel/message lớn và nhiều subscriber.

### 14.2. Sharded Pub/Sub từ Redis 7.0

Redis 7.0 bổ sung **sharded Pub/Sub** với:

- `SSUBSCRIBE shard-channel [shard-channel ...]`
- `SPUBLISH shard-channel message`
- `SUNSUBSCRIBE` và các lệnh kiểm kê shard subscription liên quan.

Channel shard có hash slot, giúp hạn chế phạm vi phát tin tới shard sở hữu slot (và node liên quan), thay vì broadcast rộng toàn Cluster. Ví dụ ý tưởng trên Redis Cluster lab:

**Terminal A (cluster-aware):**

```bash
redis-cli -c -p 7000 SSUBSCRIBE 'notify:{tenant42}:invalidate'
```

**Terminal B:**

```bash
redis-cli -c -p 7000 SPUBLISH 'notify:{tenant42}:invalidate' '{"id":"user:42","version":21}'
```

Lưu ý khi thực hành:

- `7000` là cổng **minh họa**; node và slot thật phụ thuộc Cluster.
- Client/library phải hỗ trợ các lệnh shard Pub/Sub, đúng định tuyến slot và reconnect.
- `SPUBLISH` không phải alias thay thế tự động cho `PUBLISH`; subscriber `SUBSCRIBE` thường không tương đương subscriber `SSUBSCRIBE`.
- Sharded Pub/Sub giúp giới hạn fan-out, **không biến thông báo thành bền vững hay có replay**.
- Hash tag ảnh hưởng slot và nơi phân phối; không gom toàn bộ tenant vào một tag `{global}` vì dễ tạo hot shard.

### 14.3. Version, ordering và reconnect trong Cluster

Ở nhiều shard/connection, không có một thứ tự tất cả message thuộc mọi entity được đảm bảo chỉ vì có Pub/Sub. Thiết kế **version theo entity** và khôi phục từ nguồn quan trọng hơn việc dựa vào thứ tự nhận qua các connection.

Nếu sử dụng sharded Pub/Sub cho hệ thống đa tenant, cần theo dõi việc cân bằng shard, hot channel, topology change và khả năng client subscribe lại sau failover.

## 15. Java Lettuce: subscriber riêng và xử lý callback nhẹ

Ví dụ này dùng **Lettuce** trên Redis standalone, Java 17. Một connection Pub/Sub dành cho subscription; connection thường dùng để publish hoặc đọc/ghi dữ liệu. Trong callback, ta chỉ đưa message vào một queue hữu hạn, tránh gọi database hoặc Redis blocking ngay trên thread xử lý event của client.

```java
import io.lettuce.core.RedisClient;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.pubsub.RedisPubSubAdapter;
import io.lettuce.core.pubsub.StatefulRedisPubSubConnection;

import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.BlockingQueue;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;

public final class RedisInvalidationDemo {
    private static final String CHANNEL = "app:cache:invalidate";

    public static void main(String[] args) throws Exception {
        RedisClient client = RedisClient.create("redis://127.0.0.1:6379");

        try (StatefulRedisPubSubConnection<String, String> subscriber =
                     client.connectPubSub();
             StatefulRedisConnection<String, String> writer =
                     client.connect()) {

            BlockingQueue<String> inbox = new ArrayBlockingQueue<>(128);
            AtomicBoolean resyncRequired = new AtomicBoolean(false);

            subscriber.addListener(new RedisPubSubAdapter<String, String>() {
                @Override
                public void message(String channel, String message) {
                    if (CHANNEL.equals(channel) && !inbox.offer(message)) {
                        // Không drop im lặng khi queue local đã đầy.
                        resyncRequired.set(true);
                    }
                }
            });

            // Đăng ký trước khi publish thử.
            subscriber.sync().subscribe(CHANNEL);

            writer.sync().hset("demo:notify:user:42", "name", "Linh");
            writer.sync().publish(
                    CHANNEL,
                    "{\"entity\":\"user\",\"id\":\"42\","
                    + "\"version\":1,\"action\":\"invalidate\"}"
            );

            String event = inbox.poll(3, TimeUnit.SECONDS);

            if (resyncRequired.get()) {
                System.out.println("Local queue overflow; resync required");
            } else if (event == null) {
                System.out.println("No event observed; check connection");
            } else {
                // Demo chỉ in. Production phải parse JSON/validate version
                // rồi invalidate hoặc lịch trình refresh cache.
                System.out.println("Invalidation event: " + event);
            }

            subscriber.sync().unsubscribe(CHANNEL);
        } finally {
            client.shutdown();
        }
    }
}
```

**Giới hạn cố ý của ví dụ:**

- `hset` và `publish` là **hai lệnh riêng**, vì vậy không nguyên tử theo nghiệp vụ. Nếu dữ liệu gốc cũng nằm trong Redis và cần ranh giới update + publish, dùng `MULTI/EXEC` hoặc script/Function phù hợp sau khi validate.
- `inbox.offer` không block callback, nhưng nếu queue đầy ta đánh dấu `resyncRequired`. Ứng dụng thật cần metric và worker tiêu thụ queue liên tục.
- Code chỉ nhận một message; **không phải daemon subscription production**, chưa có reconnect/resubscribe và cache version/generation.
- `poll` hết timeout không chứng minh Redis mất message; cần xem subscriber readiness, channel, ACL và tình trạng kết nối.
- Tạo nhiều subscriber connection có chi phí tài nguyên; cần quản lý vòng đời và kênh theo service, không mở một connection mới cho mỗi HTTP request.
- Java driver có thể dispatch callback trên thread xử lý I/O/event, nên **không block callback** với HTTP, database hoặc sleep.
- Sử dụng Redis Cluster cần `RedisClusterClient`/API subscription tương thích, không tự cho một RedisClient standalone đủ mọi shard.

### 15.1. Xử lý ở tầng service thay vì in log

Pseudocode:

```text
subscriptionCallback(message):
    if queue.offer(message) == false:
        markCacheSuspect()
        incrementMetric("invalidation_dropped")
        requestResync()

workerLoop():
    while running:
        message = queue.take()
        event = parseAndValidate(message)

        if !authorizedNamespace(event):
            rejectEvent()
            continue

        if event.action == "invalidate":
            updateMinimumVersion(event.entity, event.id, event.version)
            invalidateIfOlder(event.entity, event.id, event.version)

        if event.action == "refresh":
            enqueueBoundedRefresh(event.entity, event.id, event.version)

onReconnect():
    markCacheSuspect()
    resubscribeAndConfirm()
    fullOrIncrementalResync()
    markCacheHealthy()
```

Nên quản lý cache, receiver và resync trong một component duy nhất thay vì rải logic subscribe ở nhiều controller Java.

## 16. Từ backend tới browser: WebSocket, SSE và cache HTTP

Không cấp thông tin Redis connection hay ACL credentials cho browser để browser subscribe trực tiếp. Backend có thể nhận Pub/Sub rồi quyết định có thông báo tới browser nào được phép xem entity đó.

### 16.1. Luồng gợi ý

```text
Java backend subscribe Redis
    -> validate type/id/version
    -> kiểm tra quyền/tenant
    -> gửi WebSocket/SSE event nhỏ tới phiên browser liên quan
    -> browser đánh dấu dữ liệu stale
    -> browser gọi HTTP GET có authorization để lấy bản mới
```

Chỉ gửi event:

```json
{
  "type": "profile.updated",
  "id": "42",
  "version": 18
}
```

Tránh gửi thẳng toàn bộ hồ sơ nhạy cảm qua broadcast chung. Một browser có thể bị ngắt kết nối trong lúc offline nên WebSocket/SSE **cũng cần cơ chế tải lại** khi reconnect, mở tab hoặc focus ứng dụng.

### 16.2. Cache HTTP và client state

Ngay cả khi browser nhận sự kiện và gọi GET, CDN hoặc browser HTTP cache có thể trả bản cũ nếu TTL, ETag hoặc cache key không đúng. Nên sử dụng:

- ETag hoặc version được kiểm soát ở HTTP API.
- Quy tắc `Cache-Control` phù hợp với mức độ nhạy cảm.
- Conditional request/validation nếu dùng HTTP caching.
- UI không ghi đè response mới bằng request cũ hoàn thành sau.
- Refetch sau reconnect/visibility change khi trạng thái yêu cầu.

Pub/Sub là tín hiệu trong kiến trúc; **không tự xóa mọi cache HTTP, CDN hay React/Vue query cache**.

## 17. Phân quyền, tenant isolation và bảo mật thông báo

Pub/Sub có thể mang metadata đủ để suy ra hành vi người dùng. Trong một ứng dụng đa tenant, không nên cho một subscriber không liên quan nhận thông báo của toàn bộ tenant.

Biện pháp thiết kế:

1. Chia channel theo domain hoặc tenant khi cần và giới hạn người subscribe.
2. Dùng Redis ACL với quyền command và **channel patterns** phù hợp bản Redis.
3. Không đưa access token, cookie, dữ liệu thẻ, thông tin cá nhân đầy đủ vào message.
4. Validate `schemaVersion`, `entity`, `id`, `version` và giới hạn bytes payload.
5. Không dùng tên key/channel lấy trực tiếp từ user input mà không kiểm tra namespace.
6. Backend gửi tới browser phải kiểm tra authorization tại **thời điểm phát** và khi HTTP refetch.
7. Log event ID/type/version thay vì lưu payload nhạy cảm nguyên văn.
8. Nếu có yêu cầu audit, ghi vào hệ thống log bền vững; Pub/Sub không thay audit trail.

Ví dụ kênh `app:tenant42:invalidate` làm giảm phạm vi gửi, nhưng **tên channel không tự thực thi authorization**. ACL và tầng ứng dụng vẫn phải kiểm soát ai có thể phát hoặc nhận.

## 18. Hiệu năng: fan-out, payload và tắc nghẽn subscriber

Nếu một publisher phát 100 message/s, mỗi message 2 KB và có 500 subscriber cần nhận:

\[
100 \times 2{,}000 \times 500
= 100{,}000{,}000\ \text{byte/s}
\]

Đây là khoảng **100 MB/s payload chuyển tới subscriber** theo mô hình đơn giản, chưa tính overhead giao thức, định tuyến qua Cluster, TLS và phân phối theo node. Một message nhỏ có thể biến thành chi phí mạng đáng kể khi fan-out cao.

### 18.1. Nguồn tải thường gặp

| Nguồn | Tác động | Giải pháp |
| --- | --- | --- |
| Payload chứa toàn bộ document lớn | Network/buffer tăng theo subscriber | Publish ID + version hoặc projection nhỏ |
| Mỗi update phát nhiều channel trùng | Nhiều lần invalidation | Coalesce theo entity/version |
| Wildcard subscription rất rộng | Subscriber nhận nhiều event không dùng | Namespace/ACL/pattern cụ thể |
| Subscriber xử lý DB trong callback | Tắc I/O thread và nhận message chậm | Hàng đợi hữu hạn + worker async |
| Queue local không giới hạn | Java heap tăng, OOM | Giới hạn capacity và backpressure/resync |
| 1.000 client cùng refresh một key | Thác tải lên Redis/DB | Lazy invalidate, single-flight, jitter |
| Hot channel trên Cluster | Network/CPU tập trung | Sharded Pub/Sub khi phù hợp |
| Client reconnect đồng loạt | Burst subscribe + full reload | Backoff jitter và chia lượt resync |
| Local cache TTL rất dài | Bỏ sót message làm stale kéo dài | TTL + reconcile/strong-read paths |

Không nên thay một lỗi stale data bằng một hệ thống refresh quá hung hãn khiến Redis hoặc database quá tải.

### 18.2. Chọn invalidation trước refresh nóng

Nếu entity được đọc rất ít, **invalidate và lazy reload** thường tiết kiệm hơn. Nếu cấu hình được mọi request đọc và cực nhỏ, **refresh có giới hạn** có thể giữ latency ổn định. Quyết định dựa trên:

- Tần suất ghi so với đọc.
- Kích thước object.
- Số subscriber.
- Ngân sách stale tối đa.
- Sức chịu tải của nguồn dữ liệu.
- Tỷ lệ miss sau invalidation.

## 19. Giám sát và chẩn đoán thông báo

Một hệ thống chỉ đo số lần `PUBLISH` là chưa đủ.

### 19.1. Lệnh kiểm tra trên Redis lab

```bash
redis-cli PUBSUB CHANNELS 'app:cache:*'
redis-cli PUBSUB NUMSUB app:cache:invalidate
redis-cli INFO clients
redis-cli INFO stats
redis-cli INFO commandstats
redis-cli INFO memory
redis-cli SLOWLOG GET 10
```

Ý nghĩa:

- `PUBSUB CHANNELS` liệt kê channel theo phạm vi đang có subscription, **không liệt kê message cũ**.
- `PUBSUB NUMSUB` cho biết số subscriber trên channel trong phạm vi server/lệnh; với Cluster cần hiểu cách đếm và node đang hỏi, không suy ra số người dùng cuối.
- `INFO clients` giúp quan sát client/connection, không chứng minh subscriber đã làm mới cache.
- `INFO commandstats` và `INFO stats` cung cấp thống kê hoạt động lệnh/message theo trường có sẵn trong phiên bản Redis.
- `SLOWLOG` hữu ích cho command nặng nhưng không thể hiện toàn bộ thời gian callback Java hay tải browser.

### 19.2. Metric ở Java và nghiệp vụ

| Metric | Tại sao cần |
| --- | --- |
| Subscriber connected/subscribed | Biết instance nào có thể nhận message |
| Reconnect count/duration | Phát hiện khoảng gián đoạn |
| Message received by type/channel | Ước lượng lưu lượng vào |
| Callback queue depth và dropped events | Phát hiện quá tải local |
| Invalidation applied/ignored by version | Phân biệt thay đổi hữu ích và message cũ |
| Cache hit/miss rate | Đo hiệu quả cache |
| Refresh success/error/timeout | Phát hiện nguồn không lấy được bản mới |
| Resync duration và cache suspect time | Đánh giá thời gian hệ thống có thể stale |
| Version lag/stale-read sampling | Kiểm tra chất lượng hội tụ thực tế |
| p95/p99 request latency | Đo tác động lên người dùng |
| Fan-out và payload size | Đánh giá CPU/network |
| Browser reconnect/refetch | Phát hiện lớp UI không hội tụ |

**Không có ACK per-subscriber trong Redis Pub/Sub.** Nếu muốn đo “tất cả 50 API đã nhận và áp dụng v18”, ứng dụng phải xây giao thức acknowledgement riêng hoặc dùng hệ thống bền vững. Một số `PUBLISH` return count cao không thay thế metric này.

### 19.3. Checklist chẩn đoán khi cache vẫn cũ

1. Xác minh nguồn dữ liệu đã được commit và có version mới.
2. Kiểm tra writer publish **sau** khi data mới có thể đọc.
3. Kiểm tra channel và namespace trên cả publisher/subscriber.
4. Xác minh subscriber đang online tại thời điểm phát, hoặc đã resync sau reconnect.
5. Kiểm tra ACL cho publish/subscribe và định tuyến Cluster/sharded Pub/Sub.
6. Kiểm tra lỗi parse JSON, version và xử lý callback queue.
7. Xác minh cache entry cũ đã bị invalidate và không bị request fetch cũ điền lại.
8. Kiểm tra browser/WebSocket/SSE hoặc HTTP/CDN cache nếu dữ liệu cũ xuất hiện ở UI.
9. Đánh giá các metric dropped event, overflow, reconnect và resync.
10. Nếu không thể bỏ sót, chuyển luồng sang Stream/outbox/consumer có ACK.

## 20. Lab tổng hợp: hai subscriber và một nguồn dữ liệu

### Bước 1. Mở hai subscriber ở terminal riêng

**Terminal A:**

```bash
redis-cli SUBSCRIBE app:cache:invalidate
```

**Terminal B:**

```bash
redis-cli SUBSCRIBE app:cache:invalidate
```

### Bước 2. Ghi dữ liệu và phát thông báo

**Terminal C:**

```bash
redis-cli HSET demo:notify:user:42 name 'Linh' version 1
redis-cli PUBLISH app:cache:invalidate '{"entity":"user","id":"42","version":1,"action":"invalidate"}'
```

Nếu A và B đều đang subscribe, cả hai có thể nhận message. Lệnh `PUBLISH` có thể trả `2` khi đúng hai subscriber phù hợp đang nhận, nhưng điều đó **không phải ACK** rằng cả hai đã cập nhật cache.

### Bước 3. Tạo phiên bản mới

```bash
redis-cli HSET demo:notify:user:42 name 'Linh Nguyen' version 2
redis-cli PUBLISH app:cache:invalidate '{"entity":"user","id":"42","version":2,"action":"invalidate"}'
redis-cli HGETALL demo:notify:user:42
```

Kỳ vọng logic xử lý ở subscriber:

```text
Receive user:42 version=2
  cache chứa version=1 -> invalidate
  cache chứa version=2 -> bỏ qua
  cache chứa version=3 -> bỏ qua event cũ
Next read -> load version mới từ nguồn
```

### Bước 4. Mô phỏng mất kết nối

1. Đóng Terminal B.
2. Ở C, ghi version 3 và publish.
3. Mở lại B với `SUBSCRIBE`.
4. Quan sát B **không tự nhận lại** thông báo version 3 đã mất.
5. Theo chính sách ứng dụng, thực hiện **clear-on-reconnect hoặc version resync**.

```bash
redis-cli HSET demo:notify:user:42 name 'Linh v3' version 3
redis-cli PUBLISH app:cache:invalidate '{"entity":"user","id":"42","version":3,"action":"invalidate"}'
```

### Bước 5. Kiểm tra trạng thái cuối

```bash
redis-cli HGETALL demo:notify:user:42
redis-cli PUBSUB NUMSUB app:cache:invalidate
```

Có thể dùng thêm một request API tự triển khai để chứng minh local cache trả version 3 sau resync. **Chỉ nhìn output của Redis CLI không đủ chứng minh cache JVM/browser đã đúng**.

### Bước 6. Dọn dữ liệu lab

```bash
redis-cli UNLINK demo:notify:user:42
```

Đóng các subscriber trong terminal tương ứng. `UNLINK` chỉ xóa **key lab**, không có “xóa channel Pub/Sub” vì channel không lưu message như key. Không dùng `FLUSHDB` hoặc `FLUSHALL` trên Redis chia sẻ.

## 21. Bài tập và đáp án

**Câu 1.** API A đã gọi `PUBLISH` và Redis trả `3`. Có thể kết luận ba API subscriber đã làm mới cache thành công không?

**Đáp án:** Không. Kết quả publish không phải ACK nghiệp vụ. Subscriber có thể đang nhận nhưng chưa xử lý, gặp lỗi callback hoặc crash sau khi nhận.

**Câu 2.** API B mất kết nối 20 giây rồi subscribe lại. Nó có nhận các Pub/Sub message từ khoảng offline không?

**Đáp án:** Không tự động. Redis Pub/Sub không có backlog/replay. Cần resync, TTL fallback hoặc một log bền vững.

**Câu 3.** Khi chỉ muốn báo rằng hồ sơ user 42 đã thay đổi, nên phát toàn bộ hồ sơ chứa email, ngày sinh, địa chỉ không?

**Đáp án:** Thường không. Payload `entity/id/version/action=invalidate` nhỏ hơn, giảm rủi ro lộ dữ liệu và cho subscriber refetch qua nguồn có phân quyền.

**Câu 4.** Redis Cluster có nhiều node. `SPUBLISH` và `PUBLISH` giống nhau hoàn toàn không?

**Đáp án:** Không. `SPUBLISH/SSUBSCRIBE` thuộc sharded Pub/Sub (Redis 7+) và dùng hash slot/channel shard để giới hạn phạm vi; global Pub/Sub dùng `PUBLISH/SUBSCRIBE`. Cả hai vẫn không tự replay.

**Câu 5.** Subscriber vừa nhận invalidate v18 trong lúc một request đang fetch v17. Vì sao xóa cache ngay vẫn chưa đủ?

**Đáp án:** Request có thể hoàn tất sau và ghi lại v17. Cần generation/fencing và so sánh version trước khi cache fill.

**Câu 6.** Vì sao không nên dùng thời điểm `publishedAt` làm version dữ liệu chính?

**Đáp án:** Đồng hồ các máy có thể lệch, thứ tự publish có thể khác thứ tự commit và replay có thể phát muộn. Version nên gắn với commit của entity ở nguồn.

**Câu 7.** Sự kiện `__keyevent@0__:expired` có bảo đảm phát đúng giây TTL bằng 0 và đến mọi subscriber không?

**Đáp án:** Không. Redis phát event khi expiration được xử lý, và keyspace notification vẫn là Pub/Sub best effort. Không dùng làm scheduler/audit bảo đảm.

**Câu 8.** `CLIENT TRACKING` có thể thay toàn bộ application Pub/Sub không?

**Đáp án:** Không trong mọi trường hợp. Tracking phù hợp invalidation theo key Redis mà client cache; application Pub/Sub có thể chứa sự kiện domain và thay đổi từ DB ngoài. Cả hai cần thiết kế reconnect/resync khi correctness quan trọng.

**Câu 9.** Sau database commit, process chết trước `PUBLISH`. Dùng `MULTI/EXEC` trên Redis có bảo đảm event đến mọi client không?

**Đáp án:** Không. Transaction Redis không bao phủ commit ở DB khác và Pub/Sub không lưu event để replay. Khi cần không mất sự kiện, dùng outbox + log/broker bền vững.

**Câu 10.** Nếu subscriber cache local có version 23 và nhận thông báo invalidate v22, phải ghi lại bản v22 không?

**Đáp án:** Không. Cache hiện tại đã mới hơn event; bỏ qua hoặc giữ nguyên. Với push replacement, bắt buộc không ghi đè phiên bản mới bằng bản cũ.

**Câu 11.** Một channel gửi 100 message/s, payload 2 KB, 500 subscriber. Tại sao không nên publish toàn bộ document?

**Đáp án:** Fan-out có thể tương đương khoảng 100 MB/s payload theo phép tính minh họa, chưa tính overhead; subscriber và network phải gánh bản dữ liệu lớn. Invalidation nhỏ thường hiệu quả hơn.

**Câu 12.** Yêu cầu “mọi giao dịch thanh toán đều phải có consumer xử lý và ACK” nên dùng Pub/Sub thuần không?

**Đáp án:** Không. Redis Streams với consumer groups và retention thích hợp, hoặc broker bền vững cùng outbox/idempotency, phù hợp hơn Pub/Sub at-most-once.

## 22. Checklist thiết kế production

Trước khi đưa cơ chế đồng bộ khách hàng vào production, hãy xác nhận:

1. **Nguồn chính:** dữ liệu thật nằm ở đâu và subscriber refetch từ đâu sau khi bỏ sót?
2. **Ngữ nghĩa:** sự kiện chỉ là invalidate hint hay công việc bắt buộc xử lý?
3. **Payload:** có `entity`, `id`, `version`, `action`, `schemaVersion` và kích thước giới hạn?
4. **Bảo mật:** channel/ACL/tenant đúng, không phát dữ liệu nhạy cảm cho subscriber không liên quan?
5. **Thứ tự:** version gắn với commit và được so sánh khi event đến muộn?
6. **Đồng thời:** request fetch cũ không thể cache fill sau invalidate mà không qua kiểm tra generation?
7. **Write/publish:** đã xác định khoảng trống giữa DB commit và PUBLISH? Cần outbox không?
8. **Kết nối:** subscriber dùng connection riêng, xử lý reconnect/resubscribe có xác nhận?
9. **Resync:** sau offline/queue overflow có clear cache, check version hoặc replay log không?
10. **TTL:** local cache có expiry hữu hạn và jitter hoặc read-through phù hợp?
11. **Thác tải:** đã có single-flight, debounce, bounded refresh và rate limit?
12. **Keyspace events:** nếu bật, đã cấu hình đúng sự kiện, DB và hiểu không bảo đảm delivery?
13. **CLIENT TRACKING:** nếu dùng, driver có nhận invalidation RESP2/RESP3 và xử lý NOLOOP không?
14. **Cluster:** global/sharded Pub/Sub được chọn đúng topology; Redis 7+ nếu dùng sharded?
15. **Java:** callback nhanh, queue hữu hạn, có xử lý overflow và không block I/O thread?
16. **Browser:** HTTP/WebSocket/SSE có phân quyền và tự refetch sau reconnect/visibility change?
17. **Observability:** có metric reconnect, queue drop, resync duration, stale reads và cache version lag?
18. **Test:** đã mô phỏng disconnect, publish 0 subscriber, duplicate/out-of-order và fetch-in-flight?
19. **Durability:** nếu phải nhận mọi event, đã dùng Streams/outbox/broker bền vững và ACK/idempotency?
20. **Vận hành:** có kế hoạch rollback khi phiên bản schema event hoặc driver Redis thay đổi?

## 23. Ghi nhớ

- **Redis Pub/Sub là cơ chế phát tín hiệu nhanh, không phải lịch sử sự kiện bền vững.** Subscriber offline bỏ lỡ message và reconnect không tự replay.
- **`PUBLISH` return count không phải ACK xử lý nghiệp vụ**. Subscriber nhận được message vẫn có thể lỗi trước khi áp dụng.
- **Thông báo invalidation thường nên mang ID + version thay vì toàn bộ document**, giảm băng thông, rủi ro dữ liệu nhạy cảm và lỗi merge.
- **Version phải gắn với commit dữ liệu** và được so sánh khi message đến muộn; timestamp không thay thế version đáng tin cậy.
- **Race giữa fetch cũ và invalidation mới** cần generation/epoch hoặc kiểm tra có điều kiện trước khi cache fill.
- **Reconnect phải có resync**, TTL fallback, full clear hoặc replay từ log; không chỉ subscribe lại rồi tiếp tục tin cache cũ.
- **Keyspace notifications cũng best effort**; sự kiện `expired` không phải bộ hẹn giờ có giao nhận chắc chắn.
- **`CLIENT TRACKING`** là invalidation do Redis hỗ trợ theo key, khác thông báo domain do ứng dụng phát qua Pub/Sub.
- **Redis Streams/consumer group/outbox** phù hợp hơn nếu không được bỏ sót công việc hoặc cần ACK/replay.
- **Sharded Pub/Sub trong Redis 7+** giới hạn phạm vi phát theo slot, nhưng không nâng ngữ nghĩa giao nhận thành durable.
- **Java subscriber phải có connection và lifecycle riêng**, callback không block, queue hữu hạn và cơ chế xử lý overflow.
- **Một thông báo là tín hiệu để kiểm tra/đồng bộ**, không phải bằng chứng mọi client đã có dữ liệu mới.

Thiết kế tốt dùng Pub/Sub để tăng tốc hội tụ dữ liệu giữa các máy khách, nhưng **tính đúng đắn lâu dài phải dựa vào nguồn dữ liệu có version, đường tái đồng bộ, bảo vệ race condition và cơ chế giao nhận bền vững khi nghiệp vụ yêu cầu**.

### Tài liệu Redis tham khảo

- [Redis Pub/Sub](https://redis.io/docs/latest/develop/pubsub/)
- [Redis keyspace notifications](https://redis.io/docs/latest/develop/pubsub/keyspace-notifications/)
- [Redis client-side caching](https://redis.io/docs/latest/develop/reference/client-side-caching/)
- [Redis Streams](https://redis.io/docs/latest/develop/data-types/streams/)
- [Redis Cluster specification](https://redis.io/docs/latest/operate/oss_and_stack/reference/cluster-spec/)

