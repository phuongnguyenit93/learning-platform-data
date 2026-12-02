# Nhóm dữ liệu nên lưu trong một khóa hoặc tách thành nhiều khóa

## 1. Vấn đề thiết kế: một đối tượng Java không nhất thiết tương ứng một khóa Redis

Trong module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**, ứng dụng Java làm việc với document store (MongoDB), key-value store (Redis), wide-column store (Cassandra) và graph store (Neo4j). Bài này thuộc chương **Redis lưu trữ**: chọn cách bố trí dữ liệu giữa **một key chứa nhiều trường/phần tử** và **nhiều key độc lập** sao cho đáp ứng truy cập, cập nhật, TTL, hiệu năng và khả năng mở rộng.

Giả sử hệ thống có hồ sơ người dùng:

```json
{
  "userId": "u-42",
  "displayName": "An",
  "email": "an@example.test",
  "locale": "vi-VN",
  "avatarUrl": "/avatars/u-42.png",
  "lastSeenAt": "2026-11-29T10:00:00Z"
}
```

Có ít nhất ba cách lưu:

**Cách A — Một String key chứa JSON:**

```text
SET user:u-42 '{"displayName":"An","email":"an@example.test",...}'
```

**Cách B — Một Hash key chứa nhiều field:**

```text
HSET user:u-42 displayName "An" email "an@example.test" locale "vi-VN"
HSET user:u-42 avatarUrl "/avatars/u-42.png" lastSeenAt "2026-11-29T10:00:00Z"
```

**Cách C — Nhiều key, mỗi thuộc tính hoặc nhóm thuộc tính một key:**

```text
SET user:u-42:displayName "An"
SET user:u-42:email "an@example.test"
SET user:u-42:lastSeenAt "2026-11-29T10:00:00Z"
```

Cả ba cách đều có thể đọc được dữ liệu, nhưng **ngữ nghĩa hoàn toàn khác**: số lần gọi Redis, TTL, thao tác nguyên tử, phân bố key trong Redis Cluster, chi phí bộ nhớ, khả năng cập nhật từng field và rủi ro đọc thấy trạng thái không đồng bộ.

### 1.1. Mục tiêu bài học

Sau bài này, người học có thể:

1. Xác định đơn vị dữ liệu nên gom thành một key bằng **access pattern** và bất biến nghiệp vụ.
2. So sánh Redis String, Hash, Set, List, Sorted Set và JSON module theo cách tổ chức nhóm dữ liệu.
3. Quyết định cách phân chia key theo **TTL, vòng đời, cập nhật đồng thời, bộ nhớ và cardinality**.
4. Hiểu rằng **cùng key**, **cùng Redis hash slot** và **cùng transaction** là ba khái niệm khác nhau.
5. Thiết kế key naming, secondary index, cache invalidation và cơ chế chống mất đồng bộ.
6. Hiện thực với Redis CLI, Spring Data Redis trong Java, kiểm thử và tối ưu hóa.

## 2. Đơn vị thiết kế thực sự của Redis

Redis lưu các **key** và một giá trị có kiểu dữ liệu Redis tương ứng. Giá trị có thể là String, Hash, List, Set, Sorted Set, Stream hoặc kiểu dữ liệu bổ sung do module hỗ trợ. Một Hash key có nhiều field; một Sorted Set key có nhiều member. Điều này khác với việc có nhiều key độc lập.

| Khái niệm | Ví dụ | Phạm vi |
|---|---|---|
| **Key Redis** | `user:u-42` | Tên để xác định một giá trị Redis |
| **Field trong Hash** | `displayName` | Thành phần bên trong **một Hash key** |
| **Member trong Set/ZSET** | `product:p-7` | Phần tử bên trong một Set/ZSET key |
| **Nhiều key theo prefix** | `user:u-42:*` | Nhiều giá trị Redis độc lập; prefix không tạo transaction |
| **Hash slot Redis Cluster** | Các key có cùng hash tag như `{u-42}` | Vị trí phân vùng logic của **nhiều key** trên cluster |
| **Document trong MongoDB** | `{_id, name, ...}` | Đơn vị document của mô hình khác; không tự tương đương một Redis key |

Ví dụ `user:u-42` là Hash chứa 5 field nhưng ở cấp Redis nó vẫn là **một key**. `user:u-42:email` và `user:u-42:locale` là **hai key**, mỗi key có TTL, metadata key, việc tạo/xóa và slot routing riêng.

**Một key không đồng nghĩa một field**; “gom vào một key” không nhất thiết nghĩa là serialize toàn bộ object thành một String JSON. Redis Hash hoặc các cấu trúc collection có thể cho phép thao tác trên một phần nội dung mà vẫn giữ một key.

## 3. Năm câu hỏi quyết định gom hay tách

Trước khi viết `RedisTemplate` hoặc `StringRedisTemplate`, vẽ các thao tác thực tế:

1. **Đọc cùng nhau?** API lấy toàn bộ hồ sơ hay hầu hết request chỉ cần `displayName`?
2. **Ghi cùng nhau?** Các field cần thay đổi nguyên tử theo một quyết định, hay `lastSeenAt` được ghi hàng trăm lần mỗi phút còn email hiếm khi đổi?
3. **Hết hạn cùng nhau?** Session và OTP có TTL rất khác nhau không? Có cần key còn tồn tại khi một field hết hạn?
4. **Quy mô và cạnh tranh?** Key có vài field cố định hay hàng triệu thành viên, trở thành điểm nóng khi nhiều client ghi?
5. **Phân phối và truy vấn?** Redis chạy standalone hay Cluster? Có cần atomic multi-key operation, hoặc truy vấn theo email/score/quan hệ?

| Dấu hiệu | Nghiêng về **một key** | Nghiêng về **nhiều key** |
|---|---|---|
| Đọc cùng nhau | Phần lớn request cần nhiều field đồng thời | Mỗi request chỉ cần một nhóm riêng biệt |
| Vòng đời | Cùng TTL và cùng đối tượng bị xóa | TTL, quyền truy cập hoặc thời điểm xóa khác nhau |
| Cập nhật | Muốn thao tác gộp/điều kiện nguyên tử trên một Hash hoặc giá trị | Các nhóm cập nhật độc lập, không nhất thiết cùng transaction |
| Cardinality | Số field/member có giới hạn hợp lý | Dữ liệu tăng không giới hạn, cần bucket/partitioning |
| Cluster | Muốn thao tác một key dễ thực thi trên một slot | Muốn phân bố tải giữa nhiều slot/node |
| Bảo mật | Mọi field có cùng phạm vi truy cập | Dữ liệu nhạy cảm cần tách quyền và TTL |
| Chi phí | Có thể tận dụng representation gọn và bớt metadata key | Có thể tránh đọc/ghi payload rất lớn không cần thiết |

Không biến bảng này thành luật cứng: Redis Hash một key có thể hỗ trợ đọc từng field bằng `HGET`, nên **nhu cầu đọc một trường không nhất thiết đòi hỏi mỗi trường một key**. Ngược lại, nhiều key trong cùng slot vẫn có thể được thao tác nguyên tử bằng script phù hợp, không nhất thiết phải nhét mọi thứ vào một Hash.

## 4. Một key dạng String JSON, Hash hay các collection?

### 4.1. String JSON: thích hợp với cache snapshot nhỏ và tương đối bất biến

```text
SET product:p-42:summary '{"id":"p-42","name":"Tai nghe","price":125000}'
GET product:p-42:summary
EXPIRE product:p-42:summary 600
```

Ưu điểm:

- Một `GET` trả toàn bộ snapshot, thuận tiện khi API luôn cần cả object.
- Có thể tái tạo payload từ hệ có thẩm quyền như MongoDB, giảm logic đồng bộ từng field.
- Một lệnh `SET key value EX seconds` vừa đặt giá trị vừa quy định TTL của key.

Đánh đổi:

- Redis String không tự hỗ trợ cập nhật một field JSON bằng `HSET`; ứng dụng thường phải đọc–parse–sửa–serialize–ghi lại toàn giá trị, có rủi ro **lost update** nếu nhiều writer cùng thao tác.
- Nếu JSON rất lớn mà chỉ cần một thuộc tính, mỗi lần `GET` vẫn chuyển toàn payload qua network.
- Query theo một trường bên trong JSON String không tự có secondary index.

RedisJSON/Redis Stack (nếu được cài đặt và hỗ trợ) cung cấp những lệnh thao tác theo path như `JSON.GET`/`JSON.SET`, nhưng **đó không phải tính năng tương đương trong mọi Redis deployment vanilla**. Không thiết kế dựa trên module chưa có.

### 4.2. Hash: một key, nhiều field cập nhật được

```text
HSET user:u-42 displayName "An" locale "vi-VN" avatarUrl "/avatars/u-42.png"
HGET user:u-42 displayName
HMGET user:u-42 displayName locale
HGETALL user:u-42
HDEL user:u-42 avatarUrl
EXPIRE user:u-42 3600
```

Ưu điểm:

- Lấy một hay vài trường bằng `HGET`/`HMGET`, tránh gửi cả Hash khi không cần.
- Một lệnh `HSET` có thể cập nhật nhiều field của cùng key mà không để lộ trạng thái nửa chừng giữa các lệnh khác.
- Thích hợp cho aggregate có số field tương đối ổn định và cùng vòng đời.
- Một Hash nhỏ có thể có biểu diễn bộ nhớ tối ưu tùy phiên bản và cấu hình Redis.

Giới hạn:

- `HGETALL` trả **toàn bộ field**; với Hash lớn nó tạo payload/CPU/network lớn, không nên gọi mặc định cho key không giới hạn cardinality.
- TTL ở **cấp key** áp dụng cho toàn Hash. Các phiên bản Redis mới có khả năng expiration theo field Hash, nhưng **khả năng, command và semantics phụ thuộc phiên bản**; không suy rằng `EXPIRE hashKey` có thể hết hạn riêng một field. Nếu cần tương thích Redis không hỗ trợ field TTL, dùng cấu trúc key khác hoặc dọn field theo quy trình riêng.
- Hash field không tự có secondary index, uniqueness hoặc schema validation; ứng dụng phải kiểm tra định dạng và quản lý chỉ mục phụ.

### 4.3. Set, Sorted Set và List: gom phần tử theo truy cập

Ví dụ một key Set cho tập vai trò được cấp cho người dùng:

```text
SADD user:u-42:roles "READER" "EDITOR"
SISMEMBER user:u-42:roles "EDITOR"
SMEMBERS user:u-42:roles
```

Sorted Set cho leaderboard theo score:

```text
ZADD leaderboard:season-2026 1200 "u-42" 980 "u-51"
ZREVRANGE leaderboard:season-2026 0 9 WITHSCORES
ZSCORE leaderboard:season-2026 "u-42"
```

List cho một chuỗi phần tử trong mô hình phù hợp:

```text
LPUSH user:u-42:recent-products "p-7" "p-9"
LRANGE user:u-42:recent-products 0 19
LTRIM user:u-42:recent-products 0 99
```

**Gom theo operation**: danh sách 100 sản phẩm gần đây phù hợp một List/ZSET có giới hạn, hơn là 100 key chỉ lưu từng vị trí. Nhưng một ZSET chứa **toàn bộ hoạt động của hàng triệu người** có thể tạo key nóng và độ trễ thao tác không ổn định. Phải xét mức tăng trưởng.

### 4.4. Chọn cấu trúc theo tính chất dữ liệu

| Yêu cầu | Cấu trúc thường cân nhắc |
|---|---|
| Cache cả object nhỏ, invalidate toàn bộ | String chứa JSON hoặc biểu diễn nhị phân được chuẩn hóa |
| Đọc/sửa field của một entity | Hash |
| Kiểm tra thuộc tính thành viên, không cần thứ tự | Set |
| Xếp hạng theo score hoặc thời gian | Sorted Set |
| Danh sách có thứ tự push/pop và kích thước được quản lý | List |
| Stream sự kiện có consumer group | Redis Stream, kèm chính sách retention và xử lý delivery |
| Nhiều object cần truy vấn điều kiện phức tạp | Cân nhắc read model riêng hoặc MongoDB/Elasticsearch/... tùy bài toán |

Redis không tự đóng vai trò document query engine khi dữ liệu nằm trong một String hoặc Hash thông thường. Đừng thêm hàng chục key/index phụ chỉ để tái tạo MongoDB query nếu hệ thống thực ra cần document store.

## 5. Một Hash cho hồ sơ, tách key cho dữ liệu sống khác nhau

Một mô hình Redis thường hợp lý:

```text
user:{u-42}:profile       -> Hash(displayName, locale, avatarUrl)
user:{u-42}:presence      -> String(online / lastSeen), TTL ngắn
user:{u-42}:roles         -> Set(READER, EDITOR), TTL theo cache
user:{u-42}:session:s-1   -> String(session state), TTL phiên
user:{u-42}:session:s-2   -> String(session state), TTL phiên
```

Tại sao?

- `profile` ít thay đổi và thường được đọc một nhóm trường.
- `presence` được cập nhật thường xuyên, có thể hết hạn sau vài chục giây.
- `roles` có chính sách cache/invalidation riêng; quyền thực tế phải được kiểm tra theo nguồn thẩm quyền và thiết kế bảo mật.
- Mỗi `session` có **thời hạn và thao tác thu hồi riêng**; gom mọi session vào một key với TTL chung dễ làm một session giữ sống những session khác.

Hash tag `{u-42}` khiến các key cùng user nằm trên **cùng Redis Cluster hash slot**. Đây là một lựa chọn có chủ đích nếu cần script multi-key trong phạm vi user, **không phải quy tắc phải áp dụng cho mọi hệ thống**. Nếu user cực nóng, gom tất cả key của user vào cùng slot có thể làm tải tập trung tại một shard.

### 5.1. “Một người dùng” không đồng nghĩa “một TTL”

Nếu profile cache cần sống 12 giờ nhưng presence chỉ nên sống 30 giây, lưu cả hai trong một Hash và đặt `EXPIRE profile 30` sẽ xóa luôn profile. Đặt 12 giờ thì presence có thể bị coi là online quá lâu nếu code chỉ nhìn field còn tồn tại.

Các lựa chọn:

1. **Tách thành hai key** với TTL độc lập — đơn giản, rõ ràng và dễ quan sát.
2. **Lưu timestamp và kiểm tra hết hạn logic** cho field trong cùng Hash — cần dọn field/giải quyết dữ liệu cũ, key TTL không tự xóa field.
3. **Dùng hash-field expiration** khi deployment Redis hỗ trợ — xác minh command, phiên bản, hành vi khi backup/replication, và serializer/client Java tương thích.

Nếu yêu cầu là “presence mất thì profile vẫn có”, tách key thường dễ giải thích và vận hành hơn.

## 6. Ví dụ giỏ hàng: một Hash hay nhiều key cho từng mặt hàng?

Giả sử một giỏ hàng chứa `cartId = c-77`, mỗi sản phẩm có số lượng. Cần các thao tác: xem tổng giỏ, thêm/bớt số lượng của một SKU, xóa một SKU và tự hết hạn toàn bộ giỏ sau 30 phút không hoạt động.

### 6.1. Phương án A: một Hash key cho số lượng các sản phẩm

```text
HSET cart:c-77:items p-101 2 p-102 1
HGET cart:c-77:items p-101
HINCRBY cart:c-77:items p-101 1
HDEL cart:c-77:items p-102
HGETALL cart:c-77:items
EXPIRE cart:c-77:items 1800
```

Phù hợp vì:

- Giỏ là một **đơn vị vòng đời**: có thể hết hạn cùng lúc.
- Thao tác trên số lượng của một SKU có thể dùng `HINCRBY`, không cần ghi đè JSON toàn giỏ.
- Đọc cả giỏ bằng một `HGETALL` thuận tiện khi số SKU **được giới hạn** (ví dụ không quá 100 loại sản phẩm).
- Xóa giỏ chỉ cần `DEL cart:c-77:items`, không cần dò/xóa hàng trăm key.

Nhưng `HINCRBY` **không tự từ chối số lượng âm hoặc vượt hạn mức mua**. Nếu cần giữ bất biến, phải dùng script/transaction phù hợp hoặc chuyển kiểm tra tồn kho đến nguồn có thẩm quyền. Hơn nữa, một giỏ bị chia sẻ cho hàng nghìn client ghi đồng thời có thể gây tranh chấp ở cùng một key.

### 6.2. Phương án B: một key cho mỗi SKU

```text
SET cart:c-77:item:p-101 2 EX 1800
SET cart:c-77:item:p-102 1 EX 1800
INCR cart:c-77:item:p-101
```

Ưu điểm: số lượng mỗi sản phẩm là một key độc lập, có thể TTL khác nhau và phân tán theo slot trong Redis Cluster. Nhưng các vấn đề phát sinh:

- Không có cách mặc định để “lấy cả giỏ” chỉ bằng `GET cart:c-77`. Phải **có danh sách SKU** từ nguồn khác hoặc thiết kế một index.
- TTL từng item có thể lệch; giỏ còn một số item dù người dùng không còn hoạt động.
- Xóa toàn giỏ cần biết danh sách key hoặc scan theo prefix; dùng `KEYS cart:c-77:*` trên production có thể gây blocking và khó hoạt động đúng trên Cluster.
- Nếu có thêm một Set index `cart:c-77:sku-index`, mọi thêm/xóa SKU sẽ phải **đồng bộ cả index và key item**, phát sinh cửa sổ inconsistency nếu ghi tách rời.
- Metadata của nhiều key thường tốn thêm bộ nhớ so với một Hash nhỏ, dù kết quả phụ thuộc phiên bản/config.

**Kết luận cho ví dụ:** nếu giỏ nhỏ, cùng TTL và thường đọc cả giỏ, **một Hash** là điểm khởi đầu tốt. Nếu từng item là một entity có vòng đời độc lập, payload lớn hoặc phân vùng ghi cần chủ động, tách key có thể phù hợp — nhưng phải thiết kế truy vấn lại toàn giỏ.

### 6.3. Metadata của giỏ có nên ở cùng key?

Bạn có thể lưu `updatedAt` cùng các field SKU trong một Hash:

```text
HSET cart:c-77:items p-101 2 _updatedAt 1764410400
```

Điều này làm parser phải phân biệt “field SKU” và “field metadata”. Giải pháp rõ hơn:

```text
cart:{c-77}:items    -> Hash(p-101=2, p-102=1)
cart:{c-77}:meta     -> Hash(ownerId=u-42, updatedAt=...)
```

Nếu tất cả dữ liệu luôn được thay đổi nguyên tử và có cùng TTL, gom chúng vào một Hash với schema rõ cũng hợp lý. Nếu metadata có lifecycle/quyền truy cập khác với item, **hai key** cho phép điều khiển độc lập. Tên key nên mô tả cấu trúc và ngữ nghĩa, không chỉ phản ánh tên class Java.

## 7. Atomicity: một key không tự bảo vệ mọi bất biến

Redis thực thi các command theo thứ tự trên server và một command thao tác trên một Hash có ngữ nghĩa nguyên tử của command đó. Nhưng một chuỗi **nhiều lệnh Redis** do ứng dụng Java gửi không mặc nhiên là transaction.

Ví dụ:

```text
HGET cart:c-77:items p-101  -> 2
Java tính quantity = 3
HSET cart:c-77:items p-101 3
```

Hai client cùng đọc 2 rồi cùng ghi 3 có thể gây **lost update**. Vì vậy, nếu chỉ tăng số lượng, dùng:

```text
HINCRBY cart:c-77:items p-101 1
```

Lệnh này là nguyên tử cho việc tăng một Hash field trên key, nhưng không phải phép kiểm tra nghiệp vụ “không vượt 5” hay “chỉ tăng nếu stock còn”.

### 7.1. Kiểm tra rồi cập nhật bằng Lua script

Ví dụ giỏ hàng chỉ cho phép mỗi SKU có tối đa 5 đơn vị. Một script chạy trên **một Hash key**:

```lua
-- KEYS[1] = cart:{c-77}:items
-- ARGV[1] = SKU, ARGV[2] = số lượng muốn thêm
-- ARGV[3] = giới hạn theo SKU, đã được validate
local raw = redis.call('HGET', KEYS[1], ARGV[1])
local current = tonumber(raw) or 0
local delta = tonumber(ARGV[2])
local maximum = tonumber(ARGV[3])

if not delta or delta <= 0 or delta % 1 ~= 0 then
  return {err = 'INVALID_DELTA'}
end
if not maximum or maximum < 1 or maximum % 1 ~= 0 then
  return {err = 'INVALID_LIMIT'}
end
if current < 0 or current + delta > maximum then
  return {err = 'LIMIT_EXCEEDED'}
end
return redis.call('HINCRBY', KEYS[1], ARGV[1], delta)
```

Script này minh họa thao tác **check-and-update** không bị lệnh client khác xen vào giữa. Để dùng production, cần validate kiểu field đã lưu, giới hạn giá trị số nguyên, độ chính xác số trong Lua, key type và lỗi runtime. Redis Lua script có tính nguyên tử khi thực thi trên server nhưng **không tự rollback mọi thay đổi trước một runtime error** như transaction SQL. Cần kiểm tra trước khi ghi và tránh script quá lâu.

### 7.2. Nhiều key không có atomicity mặc định

Giả sử thao tác đặt hàng cần:

```text
DECR stock:p-42
SADD reservations:u-42 order-100
```

Nếu lệnh đầu thành công còn lệnh sau thất bại, trạng thái không đồng bộ. Có thể dùng script hoặc transaction Redis trong những điều kiện hỗ trợ, nhưng **Redis Cluster yêu cầu các key liên quan nằm trên cùng hash slot** đối với nhiều multi-key operation và script.

Nếu kho có thẩm quyền về tồn kho thực sự là MongoDB, script Redis **không thể tạo transaction xuyên MongoDB và Redis**. Lúc đó nên cập nhật có điều kiện trong MongoDB rồi phát outbox event để cập nhật cache Redis; cache có thể trễ nhưng không được quyết định rằng đơn hàng hợp lệ chỉ dựa trên số cache.

### 7.3. WATCH/MULTI/EXEC khác một Hash update

Redis cho phép `WATCH` theo dõi key rồi `MULTI/EXEC` để thực hiện optimistic transaction. Nếu key bị thay đổi trước `EXEC`, transaction có thể bị hủy. Điều này hữu ích khi script không phù hợp hoặc thao tác cần xử lý trước ở client, nhưng:

- `WATCH` gắn với **cùng connection**, cần chú ý connection pool trong Java.
- Phải kiểm tra kết quả `EXEC` và xử lý retry/backoff có giới hạn.
- Không có rollback theo kiểu SQL khi một lệnh bên trong transaction Redis gặp lỗi runtime sau khi các lệnh khác đã thực hiện.
- Gộp vào cùng một Hash có thể đơn giản hóa một số thao tác nhưng không thay quyền sở hữu bất biến nghiệp vụ.

## 8. TTL: ranh giới vòng đời quan trọng hơn ranh giới class

Redis có TTL theo key; việc chọn nhóm dữ liệu quyết định **đơn vị có thể hết hạn**.

| Dữ liệu | TTL minh họa | Nên cân nhắc |
|---|---:|---|
| Profile cache | 12 giờ | Hash/String một key theo user |
| Presence heartbeat | 30 giây | Key riêng, gia hạn bởi heartbeat |
| OTP | 5 phút | Key riêng cho từng mục đích/thử thách, không chung với profile |
| Session | 30 phút không hoạt động | Key theo session ID, có cơ chế revoke |
| Giỏ hàng | 30 phút không hoạt động | Hash theo cart, refresh TTL theo chính sách |
| Catalog price cache | 5 phút | Key theo sản phẩm/bản xem được |
| Idempotency receipt | Theo cửa sổ retry nghiệp vụ | Key/ledger riêng, không gộp TTL với cache |

Đây là các TTL **minh họa**, không phải giá trị mặc định của Redis hay khuyến nghị cố định. Những giá trị liên quan tới bảo mật (OTP, session, quyền) phải được chọn theo threat model, yêu cầu pháp lý và source of truth.

### 8.1. Các lệnh TTL cơ bản

```text
SET user:u-42:presence online EX 30
TTL user:u-42:presence
EXPIRE cart:c-77:items 1800
PTTL cart:c-77:items
PERSIST cart:c-77:items
```

`TTL` trả thời gian hết hạn còn lại tính theo giây (hoặc giá trị đặc biệt khi key không tồn tại/không có TTL). `PTTL` tính bằng mili giây. `PERSIST` **xóa TTL**, khiến key không tự hết hạn; nên rất cẩn thận với dữ liệu nhạy cảm như session/OTP.

Một chi tiết dễ gây lỗi: với String key, lệnh `SET` thông thường sẽ **ghi đè giá trị và bỏ TTL cũ**, trừ khi sử dụng tùy chọn TTL/`KEEPTTL` phù hợp. Trong khi đó, cập nhật field bằng `HSET` trên Hash đang có TTL thường **không tự gia hạn TTL** của key. Vì vậy:

```text
SET presence:u-42 online EX 30
SET presence:u-42 online      # Không giữ nguyên TTL trước đó.

HSET cart:c-77:items p-101 2
EXPIRE cart:c-77:items 1800
HINCRBY cart:c-77:items p-101 1 # Không tự làm TTL = 1800 lại.
```

Muốn **sliding expiration** của giỏ hàng, phải có logic gia hạn TTL khi có hoạt động hợp lệ. Nếu yêu cầu “cập nhật giỏ và gia hạn TTL” là một quyết định nguyên tử, có thể gộp vào Lua/transaction trên cùng key theo chính sách đã định.

### 8.2. Không dùng chung TTL khi một trường được gia hạn liên tục

Ví dụ `lastSeenAt` thay đổi mỗi 10 giây trong khi cache profile lẽ ra hết hạn sau 1 giờ. Nếu mọi update presence đều gọi `EXPIRE user:profile 3600`, một hồ sơ sẽ bị giữ sống mãi chỉ vì user online. Điều này có thể cản trở **invalidation** khi dữ liệu nguồn đã thay đổi.

Tách key cho presence tránh ghép nhầm **độ mới** của trường volatile và **thời hạn cache** của dữ liệu tương đối ổn định.

### 8.3. Field TTL trong Hash có thể giúp nhưng không thay thiết kế vòng đời

Một số phiên bản Redis hiện đại hỗ trợ hết hạn theo từng field Hash với command chuyên biệt. Trước khi dùng, cần kiểm tra:

- Version Redis của toàn bộ cluster và môi trường managed service.
- Driver/Lettuce/Jedis và Spring Data Redis đã hỗ trợ command đó chưa.
- Các thao tác đọc, scan, persistence/replication và thay đổi field được xử lý thế nào.
- Khi hết hạn field cuối, key có còn tồn tại hay không theo semantics thực tế.

Nếu ứng dụng phải chạy trên nhiều Redis phiên bản, **tách key TTL độc lập vẫn là giải pháp tương thích đơn giản**. Field TTL không tạo được cross-key transaction hoặc giải quyết vấn đề key quá nóng.

## 9. Redis Cluster: cùng slot không đồng nghĩa một key

Redis Cluster phân bố key vào **hash slot**. Những key khác nhau có thể nằm trên các slot khác nhau, nên một số multi-key command, Lua script hoặc transaction có thể bị từ chối với lỗi `CROSSSLOT` nếu key không nằm cùng slot.

Ví dụ tên key:

```text
user:u-42:profile
user:u-42:roles
user:u-42:presence
```

Chúng có cùng prefix nhưng **không có bảo đảm cùng slot**. Muốn cố ý đưa vào cùng slot, dùng **hash tag**:

```text
user:{u-42}:profile
user:{u-42}:roles
user:{u-42}:presence
```

Redis Cluster tính slot dựa trên phần trong cặp ngoặc nhọn hợp lệ (ở đây `u-42`), nên các key trên cùng slot. Tuy nhiên:

1. Chúng vẫn là **ba key**; TTL/memory/key metadata độc lập.
2. Cùng slot không biến ba lệnh riêng thành transaction; vẫn cần script/`MULTI` khi tính nguyên tử cần thiết.
3. Tất cả key của một user nóng có thể dồn tải vào một shard, gây **hot slot/hot key**.
4. Dùng hash tag chung cho **toàn tenant** như `{tenant-7}` sẽ dồn tất cả key của tenant vào một slot, có thể phá mục tiêu phân tán tải.

### 9.1. Chọn hash tag theo ranh giới thao tác

Thường nên chọn hash tag theo **aggregate nhỏ nhất cần multi-key atomicity**, chẳng hạn `{cart-77}` thay vì `{tenant-7}`, nếu mỗi giỏ được thao tác độc lập. Với các key chẳng bao giờ cần thao tác chung, không nhất thiết phải đặt cùng slot chỉ vì cùng owner.

Khi gặp lỗi `CROSSSLOT`, đừng sửa bừa bằng cách chuyển toàn bộ hệ thống sang một hash tag cố định; đó là cách đổi một lỗi correctness thành một lỗi scalability. Hãy phân tích có thực sự cần multi-key atomicity không và chọn lại ranh giới dữ liệu.

### 9.2. Một key lớn không thể “tự chia” thành nhiều shard

Một Hash/ZSET/Stream rất lớn vẫn là **một key** thuộc một hash slot. Redis Cluster không tự chia các field/member của một key thành nhiều node. Nếu cần phân bố tải, có thể phải chủ động **bucket**:

```text
feed:tenant-7:2026-11-29:bucket-0
feed:tenant-7:2026-11-29:bucket-1
feed:tenant-7:2026-11-29:bucket-2
```

Bucket theo ngày, user, hash của entity hoặc phân khúc nghiệp vụ cần được chọn dựa trên pattern truy vấn và độ đồng đều tải. Sau khi tách, query “lấy top 20 toàn tenant” có thể phải **merge dữ liệu từ nhiều bucket** và quản lý pagination cursor; tính phức tạp không biến mất mà chuyển sang tầng đọc.

## 10. Memory và network: số key và kích thước value đều quan trọng

Hai phương án lưu 10.000 trường:

```text
Phương án A:
  1 Hash key, 10.000 field nhỏ

Phương án B:
  10.000 String key, mỗi key chứa một value nhỏ
```

Phương án B thường phát sinh nhiều **key metadata, tên key và TTL metadata** hơn. Phương án A có thể tận dụng encoding tối ưu cho Hash nhỏ, nhưng khi số field tăng quá ngưỡng, representation/chi phí nội bộ thay đổi; thao tác lấy toàn bộ Hash trở nên đắt. **Không có một công thức “1 Hash luôn ít RAM hơn 10.000 key đúng X%”** áp dụng mọi phiên bản/value distribution.

### 10.1. Thao tác có chi phí không giống nhau

| Lệnh | Ý nghĩa | Lưu ý hiệu năng |
|---|---|---|
| `GET key` | Đọc cả String value | Chi phí network theo kích thước payload |
| `HGET key field` | Lấy một Hash field | Không phải gửi cả Hash |
| `HMGET key f1 f2 ...` | Lấy một số field | Chi phí tăng theo số field được yêu cầu |
| `HGETALL key` | Lấy mọi field/value | Chi phí theo kích thước Hash, tránh ở key unbounded |
| `HSCAN key cursor ...` | Duyệt Hash theo cursor | Không phải snapshot; có thể lặp/thiếu theo thay đổi |
| `SMEMBERS key` | Lấy mọi Set member | Không nên cho Set cực lớn trong request không giới hạn |
| `SSCAN`/`ZSCAN` | Duyệt Set/ZSET dần | Phù hợp duyệt incremental, không tạo snapshot |
| `ZREVRANGE key 0 19` | Lấy top theo rank | Cần đo khi ZSET nóng/lớn và thành viên cập nhật |
| `DEL key` | Xóa key | Xóa value lớn có thể gây chi phí giải phóng bộ nhớ |
| `UNLINK key` | Yêu cầu giải phóng bộ nhớ bất đồng bộ khi phù hợp | Có thể giảm blocking do giải phóng value lớn |

Lựa chọn lệnh phải dựa trên **trung bình và tail latency**, kích thước key, số trường trả về, network RTT và tải đồng thời. Một Hash nhỏ với `HMGET` thường tiện hơn một loạt `GET`, nhưng nếu cần dữ liệu phân tán qua nhiều node, tách key có thể giúp mở rộng hơn.

### 10.2. Pipelining: giảm RTT nhưng không tạo transaction

Với nhiều key:

```text
GET product:p-1
GET product:p-2
GET product:p-3
```

Java client có thể pipeline các lệnh hoặc dùng `MGET` khi key cùng phạm vi hỗ trợ. Điều này giảm số lượt đi-về mạng, **không tự tạo một snapshot nhất quán** của nhiều key trong một hệ thống có cập nhật đồng thời. Trong Redis Cluster, multi-key command còn chịu ràng buộc slot/routing, và library có thể tự tách các lệnh độc lập nhưng semantics cần được kiểm tra.

**Gom dữ liệu vào một key** có thể giảm RTT và key overhead; **tách thành nhiều key** có thể tăng khả năng phân bố tải, quản lý TTL và cập nhật độc lập. Phải đo cả CPU server, bytes transferred, memory, RTT và p95/p99.

## 11. Key naming và ranh giới aggregate trong ứng dụng Java

Redis key không chỉ là chi tiết đặt tên: cấu trúc key ảnh hưởng operation, TTL, phân vùng Cluster, khả năng scan/cleanup và quan sát. Nên đặt quy ước có phiên bản:

```text
<system>:<environment>:<domain>:<entity-id>:<purpose>:<schema-version>
```

Ví dụ:

```text
shop:prod:user:u-42:profile:v2
shop:prod:user:u-42:presence:v1
shop:prod:cart:{c-77}:items:v1
shop:prod:cart:{c-77}:meta:v1
shop:prod:product:p-42:summary:v2
```

**Chú ý:** một chuỗi tên key có dấu hai chấm không tự phân cấp, áp quota theo folder hay tạo namespace riêng trong Redis. Nó chỉ là chuỗi bytes mà client và server hiểu theo hợp đồng. Dấu ngoặc nhọn trong key Redis Cluster có **ý nghĩa hash tag**, nên phải chủ động sử dụng, không dùng ngẫu nhiên từ dữ liệu người dùng.

### 11.1. Key naming tốt giúp tránh các loại xung đột

| Quy tắc | Lợi ích |
|---|---|
| Prefix theo hệ thống và môi trường | Tránh nhầm key giữa local, staging và production khi dùng chung hạ tầng |
| Có domain và ID được chuẩn hóa | Dễ xác định chủ sở hữu và phạm vi dữ liệu |
| Có `purpose` rõ | `profile`, `presence`, `roles` có lifecycle khác nhau |
| Có schema version khi cần | Hỗ trợ migration/rollout có kiểm soát |
| Không chứa email, token hoặc mật khẩu | Giảm lộ thông tin nhạy cảm qua key listing/log/metrics |
| Dùng hash tag có chủ đích | Hỗ trợ co-location multi-key operation hoặc tránh hotspot |
| Key không dài vô hạn | Hạn chế memory overhead và dữ liệu đầu vào lạm dụng |

Nếu key được xây từ ID do client cung cấp, phải validate/encode để ngăn va chạm. Ví dụ ghép `tenant:resourceId` mà ID có thể chứa dấu `:` dễ tạo cặp input khác nhau cùng tên key nếu không encode ranh giới. Có thể dùng một formatter tập trung, ID đã được chuẩn hóa hoặc hash ổn định của tuple có cấu trúc.

### 11.2. Không dùng key Redis làm nguồn authorization

Sự tồn tại của `user:u-42:profile` không chứng minh request hiện tại có quyền đọc hồ sơ u-42. Redis không tự kiểm tra quyền nghiệp vụ theo tenant/trường của dữ liệu trong Hash. Application service phải áp authorization trước khi chọn key, có ACL/network policy cho Redis và không để client HTTP gửi trực tiếp raw key tùy ý.

Với dữ liệu như session/OTP, cân nhắc tránh chứa các bí mật ở dạng plaintext trong Redis hoặc log. Nếu cache quyền truy cập trong cùng Hash với profile, TTL và invalidation quyền có thể bị lệch với profile; tách mục đích có thể an toàn hơn.

## 12. Spring Data Redis: mô hình một Hash + các key có TTL riêng

Ứng dụng Spring Boot/Java có thể dùng `StringRedisTemplate` để minh họa rõ kiểu String và Hash. Các ví dụ bên dưới giả định kết nối Redis đã cấu hình và dùng **cùng một quy tắc serialization** cho tất cả thao tác trên những key đó.

### 12.1. Cách ghi/đọc profile Hash

```java
import java.util.List;
import java.util.Map;
import org.springframework.data.redis.core.StringRedisTemplate;

final class UserProfileCache {
    private final StringRedisTemplate redis;

    UserProfileCache(StringRedisTemplate redis) {
        this.redis = redis;
    }

    void putProfile(String userId, String displayName,
                    String locale, String avatarUrl) {
        String key = "user:" + userId + ":profile";
        redis.opsForHash().putAll(key, Map.of(
            "displayName", displayName,
            "locale", locale,
            "avatarUrl", avatarUrl));
    }

    String readDisplayName(String userId) {
        String key = "user:" + userId + ":profile";
        Object value = redis.opsForHash().get(key, "displayName");
        return value == null ? null : value.toString();
    }

    List<Object> readNameAndLocale(String userId) {
        String key = "user:" + userId + ":profile";
        return redis.opsForHash().multiGet(
            key, List.of("displayName", "locale"));
    }
}
```

Ví dụ:

- `putAll` tương ứng một thao tác `HSET` nhiều field của **một key**.
- `readDisplayName` tương ứng `HGET`; không cần tải avatar/email.
- `multiGet` tương ứng `HMGET`, có thể trả `null` cho field không tồn tại.
- Dùng `StringRedisTemplate` nghĩa là key và hash field/value ở dạng string theo serializer tương ứng; không được bất ngờ lưu binary Java serialization vào cùng key rồi mong đọc ra chuỗi.
- Code minh họa **chưa validate userId/authorization** và không quyết định TTL. Trong production cần dịch vụ tạo tên key bảo đảm không chứa input gây va chạm.

Đừng tự đặt một Hash profile cạnh những key chỉ khác nhau bởi serializer của một repository khác. Khi Java app có nhiều `RedisTemplate`, phải biết serializer cho key, hash key, hash value và value; đọc sai serializer có thể trông như dữ liệu bị mất dù key vẫn tồn tại.

### 12.2. Tách key có TTL khác nhau

```java
import java.time.Duration;
import org.springframework.data.redis.core.StringRedisTemplate;

final class UserPresenceCache {
    private final StringRedisTemplate redis;

    UserPresenceCache(StringRedisTemplate redis) {
        this.redis = redis;
    }

    void heartbeat(String userId) {
        String key = "user:" + userId + ":presence";
        redis.opsForValue().set(
            key, "online", Duration.ofSeconds(30));
    }

    boolean isOnline(String userId) {
        String key = "user:" + userId + ":presence";
        return "online".equals(redis.opsForValue().get(key));
    }
}
```

Đây là **presence cache tạm thời**, không phải cơ chế xác thực danh tính. Trường hợp Redis lỗi/network partition có thể khiến key không đọc được; API nên phân biệt trạng thái **unknown** với offline khi nghiệp vụ cần chính xác, thay vì mọi exception đều coi người dùng offline.

Nếu heartbeat định kỳ làm key sống mãi khi user hoạt động, đó là hành vi TTL có chủ đích riêng, không kéo dài TTL profile.

### 12.3. Giỏ hàng với Hash và TTL

```java
import java.time.Duration;
import java.util.Map;
import org.springframework.data.redis.core.StringRedisTemplate;

final class CartCache {
    private final StringRedisTemplate redis;

    CartCache(StringRedisTemplate redis) {
        this.redis = redis;
    }

    void initialize(String cartId, String sku, int quantity) {
        if (quantity < 1 || quantity > 100) {
            throw new IllegalArgumentException("Invalid quantity");
        }
        String key = "cart:" + cartId + ":items";
        redis.opsForHash().put(key, sku, Integer.toString(quantity));
        redis.expire(key, Duration.ofMinutes(30));
    }

    Map<Object, Object> readItems(String cartId) {
        return redis.opsForHash().entries(
            "cart:" + cartId + ":items");
    }
}
```

Hai lệnh `HSET` và `EXPIRE` trong `initialize` là **hai lệnh độc lập**. Nếu process crash giữa chúng, key có thể được tạo nhưng chưa có TTL. Với dữ liệu phải có TTL **ngay khi tạo**, nên dùng script/transaction phù hợp hoặc loại dữ liệu/command hỗ trợ thiết lập TTL trong cùng thao tác.

Ngoài ra, `entries` đọc toàn Hash, chỉ nên dùng khi giới hạn số SKU. Nếu client cần update số lượng đồng thời, ưu tiên `HINCRBY` hoặc script có guard thay cho read–modify–write.

### 12.4. Lua script từ Spring Data Redis

Ví dụ gọi script ở mục 7 theo cùng một Hash key:

```java
import java.util.List;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.data.redis.core.script.DefaultRedisScript;

final class CartQuantityWriter {
    private final StringRedisTemplate redis;
    private final DefaultRedisScript<Long> incrementScript;

    CartQuantityWriter(StringRedisTemplate redis) {
        this.redis = redis;
        String lua = """
            local raw = redis.call('HGET', KEYS[1], ARGV[1])
            local current = tonumber(raw) or 0
            local delta = tonumber(ARGV[2])
            local maximum = tonumber(ARGV[3])
            if not delta or delta <= 0 or delta % 1 ~= 0 then
              return -1
            end
            if not maximum or maximum < 1
                or current < 0 or current + delta > maximum then
              return -2
            end
            return redis.call('HINCRBY', KEYS[1], ARGV[1], delta)
            """;
        this.incrementScript = new DefaultRedisScript<>(lua, Long.class);
    }

    long add(String cartId, String sku, int delta, int maximum) {
        if (delta <= 0 || maximum <= 0 || delta > maximum) {
            throw new IllegalArgumentException("Invalid quantity");
        }
        String key = "cart:{" + cartId + "}:items";
        Long result = redis.execute(incrementScript,
            List.of(key), sku, Integer.toString(delta),
            Integer.toString(maximum));
        if (result == null) {
            throw new IllegalStateException("No Redis result");
        }
        if (result < 0) {
            throw new IllegalStateException("Cart quantity rejected");
        }
        return result;
    }
}
```

Đây là mẫu **minh họa** với mã lỗi nguyên `-1/-2`; production nên map chúng thành lỗi domain riêng. Phải kiểm tra raw field thực sự là số nguyên hợp lệ, chặn value quá lớn so với phạm vi Redis, kiểm soát userId/cartId, và **không retry mù nếu kết quả script không rõ**. Nếu request bị timeout sau khi tăng số lượng thành công, gọi lại script có thể tăng thêm lần nữa. Khi một thao tác bắt buộc idempotent, cần operation ID và cơ chế chống trùng trong cùng phạm vi atomic có thể kiểm chứng.

Ngoài ra, tạo Hash key bằng cách đặt `HSET` trong script **không tự đặt TTL**; lựa chọn sliding TTL phải được bổ sung vào chính script nếu yêu cầu và kiểm thử.

## 13. Secondary index: tách key thường làm tăng vấn đề đồng bộ

Redis key-value không tự hỗ trợ tìm mọi người dùng theo email như query có index của MongoDB. Nếu hồ sơ lưu:

```text
user:u-42:profile -> Hash(email=an@example.test, ...)
```

nhưng API cần “tìm user theo email”, ứng dụng có thể xây index phụ:

```text
SET lookup:email:an@example.test u-42
HGET user:u-42:profile email
```

Đây là **hai key**. Nếu đổi email, phải cập nhật cả profile và lookup, đồng thời xóa index của email cũ. Các lỗi có thể xảy ra:

- Profile ghi email mới nhưng lookup cũ vẫn trỏ đến user.
- Lookup mới được tạo nhưng profile update thất bại.
- Hai user đồng thời muốn dùng một email, `SET` thông thường ghi đè nhau.
- Key lookup hết TTL trước profile; API tìm theo email bỏ sót user.
- Dữ liệu nhạy cảm email bị lộ trong **tên key** hoặc logs/metrics.

Nếu uniqueness của email là **bất biến quan trọng**, nên cân nhắc để datastore có uniqueness constraint phù hợp (ví dụ MongoDB unique index) làm **nguồn có thẩm quyền**, còn Redis lookup là cache/read model được tái tạo hoặc invalidated theo event.

### 13.1. Tách index không có nghĩa transaction nhiều key tự xuất hiện

Nếu Redis chính là nguồn có thẩm quyền, có thể xem xét `SET ... NX` cho một lookup, `WATCH`/Lua script và key cùng hash slot để kiểm tra và update nhiều key có điều kiện. Nhưng một index toàn tenant dùng email làm khóa có thể không cùng slot với key profile theo user, trong khi buộc tất cả index cùng một slot tạo **hotspot và bottleneck**.

Đây là dấu hiệu mô hình **unique index/query phức tạp có thể hợp với MongoDB hoặc một hệ lưu trữ khác** hơn là cố duy trì nhiều Redis key cạnh tranh. Không tối ưu bằng cách bỏ kiểm tra uniqueness.

### 13.2. Index list và index lookup có thể có TTL khác nhau

Một Set như `tenant:t-7:active-users` có thể lưu danh sách user ID. Nếu profile của từng user có TTL ngắn nhưng Set giữ vô hạn, nó có thể chứa ID **trỏ đến key đã hết hạn**. Query phải xử lý cache miss, đồng thời có cleanup hoặc rebuild Set.

Một cách khác là dùng Sorted Set có score là thời điểm hoạt động và dọn member cũ theo một điều kiện, nhưng Score/time và TTL của key không phải hai thứ giống nhau. Redis không tự xóa một Sorted Set member chỉ vì score “đã cũ”.

## 14. Snapshot, độ mới và cache invalidation khi tách dữ liệu

Giả sử MongoDB là nguồn dữ liệu chuẩn:

```text
MongoDB Product p-42:
  name=Tai nghe, price=125000, revision=7

Redis:
  product:p-42:name     -> "Tai nghe"
  product:p-42:price    -> 120000
  product:p-42:revision -> 7
```

Các key có thể ở **những phiên bản khác nhau**, dù một key ghi `revision=7`. Nếu request đọc tuần tự name, price, revision, nhiều worker có thể sửa chúng giữa các lệnh; một response chứa trường giá cũ và phiên bản mới.

### 14.1. Một snapshot String có thể dễ giữ nhất quán hơn

Nếu API thường trả cả tên, giá và đơn vị tiền, có thể dùng một String JSON:

```json
{
  "productId": "p-42",
  "name": "Tai nghe",
  "priceMinorUnits": 125000,
  "currency": "VND",
  "revision": 7
}
```

Ghi snapshot đầy đủ bằng **một `SET`** khiến các reader của key này quan sát một value hoàn chỉnh cũ hoặc mới, không phải một tập ba key được update lần lượt. Nếu nhiều writer tạo snapshot từ những revision khác nhau, một writer cũ vẫn có thể ghi đè revision mới; cần CAS/version gate hoặc cơ chế cập nhật tại nguồn có thẩm quyền.

### 14.2. Một Hash cũng có thể cập nhật nhiều field nguyên tử

Với Hash, cập nhật nhiều field bằng một lệnh:

```text
HSET product:p-42:summary name "Tai nghe" price 125000 currency VND revision 7
```

Lệnh `HSET` trên một key không bị command Redis khác xen vào giữa những field được cập nhật trong cùng lệnh. Nhưng nếu writer đọc `HGETALL`, sửa giá rồi gửi lại một lệnh với version cũ, vẫn có khả năng **ghi đè phiên bản mới**. Một script kiểm tra `revision` trước khi cập nhật toàn nhóm là lựa chọn khi Redis phải kiểm soát version.

### 14.3. Invalidation đơn giản thường đáng giá

Khi Redis chỉ là cache:

1. MongoDB commit giá mới và tăng revision của Product.
2. Outbox/event hoặc cache invalidation xóa `product:p-42:summary`.
3. Request tiếp theo cache miss sẽ đọc nguồn chuẩn và dựng snapshot mới.

So với cập nhật 10 key con cho một Product, **xóa một key summary** có thể đơn giản hơn và giảm nguy cơ dữ liệu lệch nhau. Tuy nhiên, nếu cache refill và invalidation cạnh tranh, có thể xảy ra:

```text
T1  Reader A cache miss, đọc giá cũ từ nguồn.
T2  Writer commit giá mới, invalidate cache.
T3  Reader A ghi giá cũ vào cache sau invalidation.
```

Do đó, TTL, version-aware refill, CAS hoặc chiến lược read-through có bảo vệ có thể cần thiết khi độ mới của giá quan trọng. Đừng tuyên bố rằng “xóa cache sau ghi” đã loại mọi race trong hệ thống phân tán.

### 14.4. Không nhầm atomicity của Redis với độ bền

Một lệnh `HSET`, Lua script hoặc `MULTI/EXEC` có thể nguyên tử đối với các lệnh xen kẽ trên một Redis server, nhưng **không tự đảm bảo** dữ liệu sống sót sau mọi crash/failover. Độ bền phụ thuộc RDB/AOF, chính sách fsync, replication, cluster topology và fault model. Nếu Redis làm cache, có thể chấp nhận mất dữ liệu và dựng lại. Nếu Redis giữ quota hoặc idempotency receipt có giá trị nghiệp vụ, cần thiết kế persistence/backup và recovery tương xứng.

## 15. Khi một key quá lớn hoặc quá nóng, nên chia dữ liệu ra sao?

**Big key** là key có value lớn hoặc số lượng field/member rất cao. **Hot key** là key có số lượng request/throughput lớn, kể cả khi value nhỏ. Hai vấn đề liên quan nhưng không giống nhau.

Ví dụ:

- Một String lưu JSON 30 MB là một big key dù ít người đọc.
- Một Set chứa hàng triệu member là big key; `SMEMBERS` trong một request có thể rất tốn kém.
- Một String chứa bộ đếm toàn cầu 8 byte nhưng nhận hàng trăm nghìn `INCR` mỗi giây có thể là hot key.
- Một Sorted Set có hàng trăm nghìn member và liên tục cập nhật score/top-N có thể vừa lớn vừa nóng.

### 15.1. Các phương án phân mảnh có chủ đích

| Bài toán | Thiết kế ban đầu | Phương án tách cần cân nhắc |
|---|---|---|
| Bộ đếm lượt xem cực nóng | `views:global` | Nhiều counter shard `views:global:0..N` rồi tổng hợp |
| Lịch sử hoạt động không giới hạn | Một List/Stream duy nhất | Bucket theo thời gian, retention, archive về nguồn khác |
| ZSET top người dùng toàn hệ | Một leaderboard global | Bucket theo nhóm/season rồi merge, nếu chấp nhận chi phí query |
| Một Hash có hàng triệu field | `tenant:t-7:all-users` | Một Hash per user hoặc per bounded bucket |
| Một JSON snapshot rất lớn | `tenant:t-7:dashboard` | Chia theo widget/cấu phần có vòng đời và access pattern riêng |
| Từng thuộc tính người dùng một key | 50 key/user | Gom các thuộc tính cùng vòng đời vào một Hash |

Không tách chỉ để “đạt con số số key nhỏ/lớn”. Phân mảnh counter tạo độ phức tạp **đọc tổng**, khó cập nhật chính xác theo điều kiện và có thể cho kết quả trễ/không đồng thời. Với dữ liệu tài chính hoặc quota không cho vượt hạn mức, counter sharding không tự là lời giải đúng.

### 15.2. Một ví dụ counter sharding

Giả sử có 16 counter shard:

```text
INCR views:article:42:shard:0
INCR views:article:42:shard:1
...
INCR views:article:42:shard:15
```

Mỗi lần ghi chọn một shard phù hợp theo phân bố tải. Khi đọc cần lấy 16 giá trị rồi cộng. Các giá trị có thể được đọc tại các thời điểm khác nhau, do đó **không tự tạo một snapshot tổng tức thời**. Nếu một thao tác ghi bị retry, bộ đếm có thể tăng hai lần trừ khi có dedup theo event ID.

Với Redis Cluster, các shard key không nên bị buộc vào **cùng hash tag** nếu mục tiêu là phân bố tải trên nhiều node. Nếu cố gắn mọi key vào `{article-42}`, chúng vẫn ở cùng slot và lợi ích phân tán theo cluster bị hạn chế.

### 15.3. Theo dõi chi phí thay vì đoán

Những công cụ/quan sát nên dùng trong môi trường được cấp quyền:

```text
TYPE cart:c-77:items
HLEN cart:c-77:items
MEMORY USAGE cart:c-77:items
TTL cart:c-77:items
SCARD user:u-42:roles
ZCARD leaderboard:season-2026
INFO memory
INFO stats
SLOWLOG GET 20
```

Không chạy tùy tiện command chẩn đoán tốn kém trên production. Sử dụng metrics, sampling và tài liệu version phù hợp; `SLOWLOG` không đo mọi thành phần latency từ client/network. Khi chạy Redis Cluster, cần tổng hợp dữ liệu từ các node liên quan, không đọc một node rồi coi là toàn cluster.

Một benchmark có ích đo: **bytes gửi/nhận**, memory per logical entity, throughput, p50/p95/p99, timeout/error rate, eviction, round trips, hot key distribution và chi phí tái dựng cache sau failover. Nên thử cả key nhỏ, key lớn và dữ liệu lệch (một tenant cực nóng).

## 16. Đổi mô hình lưu trữ an toàn: từ một Hash sang nhiều key hoặc ngược lại

Khi triển khai phiên bản đầu, có thể chọn một Hash profile. Sau một thời gian, nhận thấy `lastSeenAt` cần TTL 30 giây và ghi rất thường xuyên. Cần chuyển field này thành key riêng.

**Không nên chỉ deploy code mới rồi xóa field cũ ngay** khi còn các phiên bản Java cũ đọc cấu trúc cũ, hoặc khi dữ liệu được cập nhật đồng thời trong migration.

### 16.1. Kế hoạch migration minh họa

Giả sử:

```text
V1:
  user:u-42:profile -> Hash(displayName, locale, lastSeenAt)

V2:
  user:u-42:profile:v2 -> Hash(displayName, locale)
  user:u-42:presence:v1 -> String(lastSeenAt), TTL ngắn
```

Một chuỗi rollout:

1. **Inventory:** đo số key v1, HLEN, TTL và mọi đường đọc/ghi `lastSeenAt`.
2. **Read compatibility:** phiên bản mới ưu tiên v2, khi chưa có thì đọc fallback v1 và kiểm tra chính sách độ mới.
3. **Write transition:** chuyển writer sang v2; nếu còn reader v1, cân nhắc dual write có giới hạn thời gian và quy tắc giải quyết thứ tự ghi.
4. **Backfill:** migrate các key v1 với checkpoint, rate limit và kiểm tra TTL/lastUpdatedAt; không ghi dữ liệu cũ đè lên dữ liệu mới.
5. **Validation:** so sánh mẫu kết quả API, số key/TTL và tỷ lệ cache miss.
6. **Cutover:** khi không còn reader v1, ngừng ghi v1.
7. **Cleanup:** dùng quy trình scan/xóa an toàn có giới hạn, không dùng `KEYS *`/xóa hàng loạt không kiểm soát.

Với **cache có thể tái tạo**, có thể tránh migration phức tạp bằng cách đổi prefix/version, chấp nhận cache miss rồi để key cũ tự hết hạn. Nhưng nếu dữ liệu Redis là nguồn có thẩm quyền hoặc TTL cũ không được đặt, cần kế hoạch di chuyển/cleanup cẩn thận.

### 16.2. Rủi ro dual write

Ví dụ hai writer:

```text
Writer mới ghi presence:v1 = 10:01.
Writer cũ ghi profile.lastSeenAt = 10:00.
Backfill đến muộn thấy field cũ 10:00 và ghi đè presence:v1.
```

Hệ thống bị **ghi ngược dữ liệu cũ**. Cần version/timestamp có semantics rõ ràng và thao tác có điều kiện ở nơi đích khi backfill. Với Redis, có thể dùng script/CAS phù hợp để chỉ nhận bản mới hơn, nhưng cần xác định độ chính xác timestamp và xử lý clock skew. Nếu dữ liệu được sinh từ MongoDB, dùng **revision nguồn** có thể đáng tin cậy hơn wall-clock do nhiều Java instance tự tạo.

### 16.3. Chuyển một Hash thành nhiều key trong Cluster

Nếu v1 và v2 có cùng hash tag, có thể co-location và dùng script/transaction cho một số bước migration. Nhưng sau khi quyết định tách để phân bố tải giữa shard, các key v2 có thể nằm trên **slot khác nhau**, khiến một script cross-slot không còn hợp lệ. Phải quyết định ranh giới atomicity ngay trong kế hoạch migration, không chỉ thay tên key.

Hơn nữa, Redis không có tính năng “move một phần Hash field sang node khác” tự động. Để phân phối field/member, ứng dụng phải tạo **những key mới** và triển khai đường đọc/ghi tương ứng.

### 16.4. Không scan như một truy vấn trực tuyến

`SCAN` giúp duyệt key từng phần nhưng:

- Một lần duyệt không cung cấp snapshot nhất quán nếu tập key thay đổi.
- Có thể gặp phần tử lặp, nên job phải idempotent.
- `COUNT` là gợi ý cho Redis, không đảm bảo chính xác số phần tử mỗi lượt.
- Trong Redis Cluster, một client có thể cần scan trên từng node/primary phù hợp để tìm toàn bộ không gian key.
- Dùng pattern prefix không thay thế một secondary index khi API cần tra cứu thời gian thực.

Nếu người dùng yêu cầu “xem tất cả giỏ hàng hiện tại”, việc quét `cart:*` theo request HTTP thường là dấu hiệu thiếu read model/index phù hợp.

## 17. Ma trận kiểm thử tính đúng và hiệu năng

### 17.1. Kiểm thử chức năng

| Tình huống | Kỳ vọng |
|---|---|
| Profile Hash có đủ field | `HMGET` trả đúng thứ tự/giá trị cần lấy |
| Profile thiếu field | Service phân biệt missing và chuỗi rỗng, không tự gán giá trị nguy hiểm |
| Presence hết TTL nhưng profile còn | Profile không bị xóa theo presence |
| Hai request tăng SKU cùng lúc | `HINCRBY`/script không mất một lần tăng |
| Một request tăng vượt hạn mức SKU | Script từ chối và số lượng không vượt giới hạn |
| Process crash giữa `HSET` và `EXPIRE` | Test phát hiện key không có TTL; thiết kế xử lý được |
| Update nhiều String key tách rời | Test cho thấy có thể đọc giá/trạng thái thuộc phiên bản khác nhau |
| Một lệnh `HSET` nhiều field cùng key | Người đọc không thấy trạng thái nửa lệnh đó |
| Redis Cluster với các key khác slot | Multi-key operation không được coi là tự chạy atomic; phân loại `CROSSSLOT` |
| Key có hash tag như `{c-77}` | Các key được route cùng slot theo quy tắc hash tag |
| Key quá lớn | Không dùng `HGETALL` không giới hạn trên request; đo latency |
| Redis failover/restart | TTL, receipt và cache có hành vi theo durability policy đã công bố |
| Schema v1/v2 cùng tồn tại | Reader fallback và backfill không ghi ngược dữ liệu mới |
| Outbox event duplicate | Redis projection không áp dụng delta hai lần khi hợp đồng yêu cầu idempotency |

### 17.2. Test hiệu năng hai phương án

Cho hai thiết kế lưu 100.000 user, mỗi user có 6 thuộc tính nhỏ:

```text
Thiết kế A:
  100.000 Hash key, mỗi Hash 6 field

Thiết kế B:
  600.000 String key, mỗi thuộc tính một key
```

Thực hiện cùng bộ tác vụ:

1. 80% request chỉ đọc `displayName` và `locale`.
2. 10% request đọc đủ 6 field.
3. 10% request cập nhật `lastSeenAt`.
4. Một phần key có TTL ngắn, phần còn lại TTL dài.
5. Lặp lại test trên standalone và trên Redis Cluster với phân phối user lệch (có hot users).

Đo:

- **Latency** theo p50/p95/p99 cho từng loại request và request có lỗi.
- **Ops/s** ở cùng mức concurrency và client pool size.
- **Memory** chứa dữ liệu và overhead key/serializer.
- **Bytes transmitted** và số round-trip Redis.
- **CPU, evictions, expired keys, hot slot** và cache miss.
- **Tính đúng** khi concurrent update/failover/TTL chạm ranh giới.

Không kết luận chỉ từ một phép đo local với 10 key. Thiết kế B có thể phân tán tải tốt hơn trong Cluster, nhưng sẽ tốn key metadata và có thể làm tăng số lệnh. Thiết kế A có thể hiệu quả cho đọc nhóm field nhưng không có TTL độc lập nếu dùng mô hình tương thích key-level expiration.

### 17.3. Quan sát trên production

Metrics hữu ích gồm: số key theo domain/prefix ở mức sampling, memory per logical entity, keyspace hit/miss, expired/evicted keys, latency command, network bytes, các key có HLEN/ZCARD bất thường, error rate của `WRONGTYPE`/`CROSSSLOT` và quá trình script execution. Cần theo dõi cả **độ lệch revision giữa nguồn dữ liệu với cache** khi Redis là read model.

Không dùng raw key chứa thông tin người dùng làm label metric vì dễ lộ dữ liệu và tạo cardinality vô hạn. Tránh bật debug logging in Redis payload chứa session/OTP/token.

## 18. Sai lầm thường gặp và hướng sửa

| Sai lầm | Hậu quả | Hướng sửa |
|---|---|---|
| Mỗi Java field thành một Redis key mà không xét access pattern | Nhiều round trip, tăng metadata và cleanup phức tạp | Gom các field cùng vòng đời vào Hash/JSON snapshot |
| Tất cả dữ liệu tenant thành một Hash/ZSET key | Big/hot key, một slot không mở rộng trên nhiều node | Chia theo aggregate/bucket có giới hạn |
| Chỉ dùng một String JSON nhưng cập nhật field thường xuyên | Phải ghi lại toàn giá trị, có nguy cơ lost update | Dùng Hash/JSON module hợp lệ hoặc CAS/version gate |
| Cho rằng key prefix giống nhau nghĩa là cùng Cluster slot | Multi-key command có thể gặp `CROSSSLOT` | Hash tag có chủ đích hoặc thiết kế lại thao tác |
| Gom mọi key tenant vào `{tenantId}` | Tập trung tải một slot/shard | Co-location theo aggregate nhỏ nhất thực sự cần |
| Dùng `HGETALL` cho Hash unbounded | Tốn CPU/network/memory, tăng p99 | `HMGET`, scan với giới hạn hoặc thiết kế bucket |
| Đặt TTL của OTP/session chung profile | Xóa nhầm profile hoặc giữ sống secret quá lâu | Tách key theo vòng đời/TTL |
| Cho rằng `HSET` tự gia hạn TTL | Key giỏ hết hạn dù vừa có hoạt động | Quy định sliding TTL và dùng command/script phù hợp |
| `SET` cập nhật String mà không để ý TTL | TTL cũ bị mất; key sống quá lâu | Gắn TTL trong SET hoặc dùng chính sách `KEEPTTL` có kiểm soát |
| Script Redis chạy nguyên tử nên “không cần idempotency” | Timeout/retry có thể tăng/trừ hai lần | Operation ID và dedup theo phạm vi atomic có thể bảo vệ |
| Redis secondary index cập nhật độc lập với profile | Key lookup mồ côi/ghi ngược | Nguồn thẩm quyền, version, outbox/reconciliation |
| Quét `KEYS pattern` trên request production | Có thể gây blocking và không mở rộng tốt | Index/read model hoặc SCAN theo job có giới hạn |
| Dùng Redis cache làm nguồn kiểm tra tồn kho thực | Stale cache dẫn đến xác nhận đặt hàng sai | Bất biến tại datastore có thẩm quyền |
| Bỏ qua serialization giữa các RedisTemplate | `WRONGTYPE` hoặc đọc sai/không thấy dữ liệu | Quy chuẩn serializer theo từng key schema |
| Chỉ đo memory mà không đo p99 và TTL | Phương án “gọn” có thể gây tail latency lớn | Benchmark đầy đủ chức năng, concurrency, failure |

## 19. Bài tập thực hành

### Bài tập 1 — Thiết kế profile và session

Một người dùng có `displayName`, `locale`, `avatarUrl`, `lastSeenAt`, nhiều `sessionId` và danh sách `roles`. Các yêu cầu:

- API profile đọc tên/locale/avatar cùng nhau.
- Presence hết hạn sau 30 giây nếu không có heartbeat.
- Mỗi session có TTL/revoke riêng.
- Roles có thể bị thu hồi sớm hơn profile.

Hãy đề xuất các key, kiểu Redis, TTL, tên key và cách invalidation. Giải thích vì sao không nên gộp tất cả vào một String JSON hoặc một Hash duy nhất chỉ vì cùng user.

### Bài tập 2 — Giỏ hàng và race condition

Giỏ `c-77` có 2 đơn vị SKU `p-101`, tối đa 5 đơn vị mỗi SKU.

1. Viết `HSET`/`HGET`/`HINCRBY` để thao tác.
2. Chứng minh read–modify–write bằng `HGET` và `HSET` có thể lost update khi hai client cùng tăng.
3. Đề xuất Lua script kiểm tra và cập nhật nguyên tử, trả lỗi khi vượt 5.
4. Thiết kế gia hạn TTL 30 phút cùng thao tác thêm hàng.
5. Giả sử client timeout sau script thành công. Cần gì để retry không cộng hai lần?

### Bài tập 3 — Redis Cluster và hot key

Một service dùng:

```text
cart:cart-77:items
cart:cart-77:meta
cart:cart-77:coupons
```

1. Vì sao cùng prefix chưa chắc cùng slot?
2. Đề xuất hash tag để script thao tác nhiều key trong một cart.
3. Nếu có một merchant có hàng triệu cart, tại sao dùng hash tag `{merchant-42}` cho **mọi cart** dễ tạo hotspot?
4. Nếu leaderboard toàn cầu đang là hot key, nêu một chiến lược bucket và chi phí merge top-N.
5. Phân biệt big key với hot key bằng ví dụ.

### Bài tập 4 — Cache Product và nguồn MongoDB

MongoDB là nguồn Product; Redis cache `name`, `price`, `currency` và `revision`. Hãy thiết kế:

1. Một key JSON snapshot và một Hash alternative.
2. Cách cập nhật/invalidate sau MongoDB commit.
3. Một cuộc đua giữa cache refill cũ và invalidation mới; đề xuất version gate.
4. Cách dùng outbox để consumer Redis có thể xử lý event trùng/sai thứ tự.
5. Kiểm thử dữ liệu cache có đúng phiên bản nguồn sau failover và rebuild hay không.

### Bài tập 5 — Benchmark một key so với nhiều key

Với 100.000 user và 6 field/user, tạo hai bố cục Hash per user và String per field. Dựng workload 80% đọc 2 field, 10% đọc đủ và 10% update một field. So sánh memory usage, ops/s, RTT, p99, rate lỗi và hiệu ứng TTL. Giải thích vì sao số key ít nhất **không nhất thiết** là lựa chọn tốt nhất khi workload thay đổi.

### Câu hỏi tự kiểm tra

1. Redis Hash 10 field được tính là một key hay mười key?
2. Vì sao cùng prefix không tự tạo một ranh giới transaction?
3. Nếu chỉ cần hai field của Hash, lệnh nào phù hợp hơn `HGETALL`?
4. Sự khác nhau giữa String JSON và Hash khi cập nhật một field là gì?
5. Nếu profile TTL 12 giờ nhưng presence TTL 30 giây, nên nhóm ra sao?
6. `HSET` có tự làm mới TTL của Hash key không?
7. Vì sao một lệnh `HINCRBY` nguyên tử vẫn có thể tạo hiệu ứng lặp khi retry?
8. Redis Cluster hash tag giúp được gì và không tự đảm bảo điều gì?
9. Vì sao một key lớn không tự được chia field/member qua nhiều shard?
10. Tại sao một Redis lookup index theo email cần reconciliation/unique authority?
11. Pipelining giảm round trip nhưng có cung cấp snapshot nhất quán không?
12. Tại sao cache có thể giữ một snapshot cũ dù writer vừa invalidate?
13. Khi nào bucket theo thời gian hoặc hash hợp lý hơn một ZSET/List duy nhất?
14. Trong migration key v1 → v2, tại sao backfill cần tránh ghi ngược dữ liệu mới?
15. Nếu Redis chỉ là cache, có cần cố di chuyển toàn bộ key cũ không?
16. Vì sao MongoDB, Cassandra, Neo4j có thể là lựa chọn hợp lý hơn Redis cho một số query hoặc bất biến xuyên nhiều entity?

**Ghi nhớ:** Thiết kế Redis theo **đơn vị đọc/ghi, TTL, tính nguyên tử và phân phối tải**, không theo số field của Java class. **Một Hash key** cho phép lưu nhiều field và đọc/cập nhật từng phần; **nhiều key** cho phép quản lý TTL và phân tán tải độc lập nhưng làm tăng metadata, round trip và bài toán nhất quán. Redis Cluster chỉ phân phối **theo key/slot**, không chia một key quá lớn sang nhiều shard. Với Java/Spring Data Redis, hãy thống nhất serializer, đặt key naming rõ ràng, bảo vệ các phép cập nhật quan trọng bằng command/script/transaction phù hợp và có idempotency cho retry. Nếu Redis là cache của MongoDB hoặc một kho khác, ưu tiên nguồn có thẩm quyền, version-aware invalidation và khả năng tái dựng thay vì để nhiều key cache tự trở thành hệ thống quyết định nghiệp vụ.
