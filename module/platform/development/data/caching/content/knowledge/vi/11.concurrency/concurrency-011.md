# Vai trò của fencing token khi tài nguyên đích hỗ trợ

> **Chương:** Đồng thời  
> **Module:** `DATA_CACHING`

## 1. Vì sao có khóa phân tán vẫn có thể ghi sai dữ liệu?

Giả sử hệ thống có bốn instance Spring Boot dùng Redis làm cache chung. Khi `product:P42` bị cache miss, mỗi instance có thể thử giành **distributed lock** để tránh cùng lúc truy vấn database. Một instance được chọn làm **leader** nạp dữ liệu, các instance khác chờ.

Để tránh khóa bị giữ mãi khi leader chết, hệ thống đặt **lease** (thời hạn sở hữu khóa), ví dụ 5 giây. Nhưng một leader vẫn có thể tạm dừng do GC, lỗi mạng hoặc truy vấn nguồn chậm, rồi tiếp tục công việc **sau khi lease đã hết**. Nếu một leader mới đã được cấp khóa, hai leader có thể cùng cố ghi kết quả vào cache hoặc một tài nguyên khác.

```text
T0   A nhận quyền tải key P42 với lease 5 giây
T1   A bắt đầu đọc DB v7; thread bị pause
T5   Lease của A hết hạn
T6   B nhận quyền tải mới, đọc DB v8
T7   B ghi cache P42 = v8
T8   A tiếp tục, ghi cache P42 = v7  ← dữ liệu bị ghi lùi
```

Một khóa có TTL không tự bảo đảm rằng tác vụ cũ dừng ngay khi hết lease. **Fencing token** được dùng để giúp **tài nguyên đích** phát hiện và **từ chối thao tác đến muộn của người sở hữu cũ**.

Trong module **DATA_CACHING**, giảm độ trễ và tải nguồn phải đi cùng tính đúng đắn, độ mới và dung lượng. Chúng ta học cache key, TTL, eviction, invalidation, cache stampede, cache phân tán; áp dụng Caffeine, Redis và Spring Cache. Fencing token giải quyết một mảnh quan trọng của **concurrency correctness** khi điều phối nạp/ghi cache, nhưng không thay thế TTL, invalidation, versioning của nguồn, single-flight và đo vận hành.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích vì sao **lease hết hạn** có thể tạo stale worker dù distributed lock được cấp đúng.
2. Phân biệt token dùng để **mở khóa an toàn** với fencing token có **thứ tự tăng đơn điệu**.
3. Mô tả điều kiện cần để tài nguyên đích thực sự từ chối thao tác mang token cũ.
4. Thiết kế **atomic check-and-write** và lưu **highest accepted fence** tại đích.
5. Phân tích phạm vi bảo đảm và trường hợp fencing token **chưa đủ**, kể cả thao tác cũ đến trước thao tác mới.
6. Kết hợp fencing với Redis, Caffeine, Spring Cache, data version, invalidation và tombstone.
7. Kiểm thử lease expiry, pause, failover, event đảo thứ tự và tải cao bằng các chỉ số cụ thể.

## 2. Fencing token là gì?

**Fencing token** là một giá trị có thứ tự, thường là **số nguyên tăng đơn điệu**, được cấp cho mỗi lần quyền sở hữu tài nguyên được trao thành công. Một người sở hữu mới phải được cấp token **lớn hơn** token của những lần sở hữu trước trên cùng phạm vi tài nguyên.

Ví dụ cho khóa `load:product:P42`:

```text
A được grant trước:  fence = 101
B được grant sau:    fence = 102
C được grant sau nữa: fence = 103
```

Mọi tác vụ ghi lên **tài nguyên được bảo vệ** mang theo fencing token. Tại đích có biến/trạng thái `highestAcceptedFence`:

```text
if incomingFence < highestAcceptedFence:
    REJECT_STALE
else:
    kiểm tra điều kiện nghiệp vụ khác
    cập nhật highestAcceptedFence và side effect cùng một thao tác nguyên tử
```

Nếu đích đã chấp nhận thao tác mang token `102`, tác vụ cũ mang `101` sẽ bị từ chối khi cố ghi sau đó, ngay cả khi worker A vẫn đang chạy hoặc không biết lease của mình đã hết.

**Điểm cốt lõi:** token có hiệu lực vì **tài nguyên đích kiểm tra nó**, không phải vì worker tự tin rằng mình vẫn giữ khóa.

### 2.1. Sơ đồ tình huống stale leader

```mermaid
sequenceDiagram
    participant A as Worker A
    participant L as Lock coordinator
    participant B as Worker B
    participant D as Tài nguyên đích
    A->>L: Acquire P42
    L-->>A: fence=101, lease đến T5
    A->>A: Pause / GC / network chậm
    Note over L: Lease 101 hết hạn
    B->>L: Acquire P42
    L-->>B: fence=102
    B->>D: write(P42, v8, fence=102)
    D-->>B: Accept, highestFence=102
    A->>D: write(P42, v7, fence=101)
    D-->>A: Reject stale fence 101
    Note over D: v8 không bị ghi đè bởi v7
```

Điều kiện quan trọng trong sơ đồ: **B đã được đích chấp nhận token 102 trước khi A gửi thao tác muộn**. Nếu đích chưa biết token mới, tình huống cần phân tích kỹ hơn ở phần giới hạn.

## 3. Token mở khóa và fencing token là hai khái niệm khác nhau

Một implementation Redis lock phổ biến sử dụng:

```redis
SET lock:product:P42 "random-owner-token" NX PX 5000
```

`NX` chỉ nhận khóa nếu chưa có lock key; `PX 5000` cho khóa lease 5 giây. Chuỗi `random-owner-token` được dùng để **chứng minh quyền xóa lock của chính mình**:

```lua
if redis.call("GET", KEYS[1]) == ARGV[1] then
    return redis.call("DEL", KEYS[1])
end
return 0
```

Đoạn Lua giúp worker cũ không vô tình xóa khóa mới sau khi lease cũ hết. Nhưng chuỗi random **không có thứ tự**, nên tài nguyên đích không thể xác định token nào được cấp trước/sau chỉ bằng cách so nó.

| Thuộc tính | Owner/unlock token | Fencing token |
| --- | --- | --- |
| Mục tiêu chính | Chỉ chủ khóa hiện tại được thả khóa của mình | Đích từ chối writer thuộc thế hệ sở hữu cũ |
| Hình thức thường gặp | UUID hoặc chuỗi ngẫu nhiên đủ khó đoán | Số/generation tăng đơn điệu |
| Phép kiểm tra | So bằng nhau với token đang lưu ở lock key | So thứ tự với highest accepted fence |
| Có chặn stale writer ghi lên đích? | **Không**, chỉ bảo vệ thao tác unlock | Có, **nếu** đích thực thi atomic guard phù hợp |
| Có cần quản lý qua failover? | Có, để tránh xóa nhầm | Có, để tránh cấp lùi/trùng generation |

Một grant có thể chứa **cả hai**: `ownerToken` dùng để release và `fence` dùng để ghi dữ liệu. Không được gọi UUID ngẫu nhiên là fencing token chỉ vì nó được gửi kèm request.

## 4. Bốn điều kiện để fencing thực sự bảo vệ dữ liệu

### 4.1. Cấp token theo thứ tự tin cậy

Lock coordinator phải cấp token **lớn hơn mọi token đã cấp trước đó** cho cùng tài nguyên, ngay cả khi có nhiều node cấp khóa, retry, crash hoặc failover.

Một phép `INCR` Redis có tính nguyên tử trên instance xử lý lệnh, nhưng nếu hệ thống dùng replica bất đồng bộ và failover làm mất trạng thái counter mới nhất, token đã cấp trước đó có thể bị lặp hoặc **đi lùi**. Vì vậy không thể lấy “dùng Redis INCR” làm bằng chứng mặc định rằng thứ tự token được bảo đảm qua mọi lỗi.

Các hệ thống điều phối có trình tự/revision được quản lý nhất quán có thể hỗ trợ tạo token theo thứ tự, nhưng phải hiểu giao thức grant: **cấp token và xác nhận quyền sở hữu phải có quan hệ thứ tự đáng tin cậy**. Không được tạo token ở một bước tách rời mà cho phép holder cũ/tác vụ đến muộn mang số lớn hơn grant mới do race trong việc cấp quyền.

### 4.2. Mọi writer phải mang token

Nếu một service ghi cache bằng `SET` trực tiếp, bỏ qua guard; service khác dùng `conditionalPut(fence)`, một lối ghi không được bảo vệ vẫn có thể ghi đè dữ liệu.

**Quy tắc:** mọi code path có thể thay đổi cùng tài nguyên, gồm loader, refresh worker, event consumer, tác vụ batch, thao tác sửa lỗi và ghi từ công cụ vận hành, đều phải dùng cùng giao thức hoặc được giới hạn quyền truy cập để không bypass.

### 4.3. Tài nguyên đích thực thi check-and-write nguyên tử

Không thể thực hiện:

```text
storedFence = resource.readFence(id)
if incomingFence >= storedFence:
    resource.writeValue(id, value)     # Có race ở khoảng trống này
    resource.writeFence(id, incomingFence)
```

Hai writer có thể đọc cùng highest fence, rồi ghi chồng lên nhau sai thứ tự. Phép **so token, áp side effect và cập nhật highest fence** phải nằm trong một ranh giới nguyên tử/tuần tự hóa phù hợp tại tài nguyên đích.

Nếu thao tác nghiệp vụ ghi vào database nhưng fence chỉ nằm trong Redis, hai hệ thống không có transaction chung; kiểm tra fence Redis rồi ghi DB **không tự nguyên tử**. Để bảo vệ DB, fence phải được kiểm tra/ghi cùng transaction với dữ liệu DB hoặc qua API đích có hợp đồng tương đương.

### 4.4. Đích giữ highest fence đủ bền vững

Nếu đích đã chấp nhận `fence=102` nhưng khởi động lại làm mất `highestAcceptedFence`, tác vụ cũ `101` có thể lại được nhận như một writer “đầu tiên”. Vì vậy mức bền vững của fencing state phải **tương xứng mức bảo đảm dữ liệu**.

Đặc biệt:

- Nếu fence đặt trong một entry cache có TTL/eviction, hết TTL hoặc eviction làm mất hàng rào thứ tự.
- Nếu có nhiều shard/replica, phải xác định **một điểm kiểm tra có thẩm quyền** cho tài nguyên được ghi.
- Nếu metadata và payload nằm ở hai hệ thống không transaction chung, phải thiết kế lại để tránh mất atomicity.
- Fencing state chỉ bảo vệ đúng **phạm vi resource ID** mà nó áp dụng; phải nhất quán về namespace, tenant và định danh.

## 5. Bảo đảm nào được fencing cung cấp — và không cung cấp?

Giả sử mọi grant được đánh số tăng, và đích đã chấp nhận `102`:

```text
highestAcceptedFence = 102
write(fence=101) → REJECT
write(fence=102) → tùy quy tắc cùng owner/cùng operation
write(fence=103) → có thể ACCEPT, nếu hợp lệ và từ grant mới
```

**Bất biến chính:** một khi đích đã ghi nhận fence cao hơn, fence thấp hơn không được gây ra side effect mới trên tài nguyên đó.

### 5.1. Phân tích tình huống dễ bị bỏ sót

```text
T0  A được grant 101
T5  Lease A hết hạn
T6  B được grant 102 nhưng chưa gửi lệnh tới đích
T7  A gửi write(101) tới đích; highestAcceptedFence vẫn = 100
T8  Đích có thể chấp nhận write(101)
T9  B gửi write(102), đích chấp nhận
```

**Fencing dựa trên highest accepted token không tự ngăn A ghi ở T7**, vì đích chưa biết token 102. Nó bảo đảm rằng **sau khi 102 đã được đích chấp nhận**, 101 không thể ghi đè 102. Nếu nghiệp vụ đòi “từ giây lease hết hạn, A tuyệt đối không được ghi”, cần cơ chế mạnh hơn: ví dụ đích kiểm tra thế hệ lease hiện hành tại thời điểm ghi, hoặc đăng ký/thực thi một ranh giới chuyển quyền nguyên tử được thiết kế end-to-end.

Đây là khác biệt giữa:

- **Không bị writer cũ ghi lùi sau khi writer mới đã được chấp nhận**.
- **Không có bất kỳ thao tác nào từ holder hết lease sau thời điểm hết lease**.

Không được tuyên bố bảo đảm thứ hai chỉ vì hệ thống có fencing token.

### 5.2. Token bằng nhau không tự là idempotency

Một worker mang fence `102` có thể thực hiện nhiều thao tác liên tiếp. Nếu đích nhận `fence == highestAcceptedFence`, cần quy định:

- Cho phép **nhiều write hợp lệ của cùng owner** hay chỉ một write cho mỗi grant?
- Nếu một request bị retry, làm sao tránh side effect lặp (ví dụ trừ tồn kho hai lần)?
- Thứ tự giữa hai thao tác **cùng fence** được quyết định bằng gì?

Fencing sắp thứ tự **thế hệ sở hữu**, không tự sắp mọi thao tác trong cùng thế hệ. Có thể cần `operationId`, sequence của thao tác, idempotency key hoặc transaction nghiệp vụ. Với tác vụ ghi một snapshot sau mỗi grant, việc chỉ chấp nhận một kết quả `opId` duy nhất có thể đơn giản hơn.

### 5.3. Fencing không thay thế dữ liệu version của nguồn

`fence=102` nghĩa là grant mới hơn `101`, **không nhất thiết** nghĩa là dữ liệu nó tải từ nguồn có version mới hơn. Nếu B đọc từ replica trễ nhận `product v7` còn A vừa đọc primary nhận `v8`, fencing đơn thuần có thể cho phép B ghi v7 vì B có grant mới hơn.

Muốn ngăn ghi lùi giá trị nghiệp vụ, có thể cần kiểm tra **sourceVersion** độc lập:

```text
candidate = {
    fence: 102,        # thứ tự grant
    sourceVersion: 7,  # thứ tự thay đổi nguồn
    value: ...
}
```

Đích cần một hợp đồng kết hợp rõ ràng: fence để chặn worker sở hữu cũ, source version để chặn dữ liệu nguồn lùi phiên bản hoặc không đáp ứng freshness. Không so sánh một chiều rồi coi nó bảo vệ mọi trường hợp.

## 6. Thiết kế atomic fencing ở tài nguyên đích

### 6.1. Giao thức khái niệm

Giả sử API đích có thao tác `applyIfCurrentFence(resourceId, fence, operation)`:

```text
acquireLease(resourceId):
    grant = coordinator.acquire(resourceId)
    # grant chứa fence tăng đơn điệu và ownerToken

performOperation(grant):
    input = authoritativeSource.read(resourceId)
    outcome = destination.atomicApply(
        resourceId = resourceId,
        fence = grant.fence,
        operationId = uniqueOperationId,
        expectedSourceVersion = input.version,
        mutation = updateFrom(input)
    )

    if outcome == REJECT_STALE_FENCE:
        discardLoadedResult()
        return LOST_OWNERSHIP
    if outcome == REJECT_OLD_SOURCE_VERSION:
        return DATA_TOO_OLD
    return outcome
```

Đây là **pseudo-code về hợp đồng**, không phải API sẵn có trong Redis/Caffeine/Spring. Ý nghĩa các trạng thái từ chối phải được truyền về caller: nếu cache từ chối ghi `v7` mà service vẫn trả `v7`, tính đúng đắn của phản hồi có thể vẫn bị vi phạm.

### 6.2. Ví dụ guard cùng transaction database

Nếu **tài nguyên đích là database quan hệ** có thể kiểm tra fence cùng thay đổi nghiệp vụ, một thiết kế là giữ bảng `resource_fences(resource_id, highest_fence)`. Giả sử guard row đã tồn tại, SQL sau mô tả thứ tự logic:

```text
BEGIN TRANSACTION

SELECT highest_fence
FROM resource_fences
WHERE resource_id = :id
FOR UPDATE;

IF :incoming_fence < :highest_fence:
    ROLLBACK
    RETURN REJECT_STALE_FENCE

-- Kiểm tra version nguồn, idempotency/operation order nếu cần.
UPDATE resource_data SET ... WHERE resource_id = :id;
UPDATE resource_fences
SET highest_fence = :incoming_fence
WHERE resource_id = :id;

COMMIT
```

Đây là **giả mã giao dịch**, không phải một stored procedure hoàn chỉnh. `SELECT ... FOR UPDATE` khóa guard row và mọi writer phải truy cập **cùng row / cùng transaction domain**, để check, mutation và cập nhật fence tạo thành một đơn vị nguyên tử. Cần tạo guard row bằng cơ chế khởi tạo/UPSERT an toàn khi resource mới xuất hiện; nếu truy vấn không trả row thì không có gì để khóa. Ngoài ra, phải bảo vệ đường ghi trực tiếp không đi qua giao thức này.

Nếu nghiệp vụ cập nhật **nhiều resource**, một fence chỉ theo key `P42` không tự cho tính nguyên tử giữa các resource; transaction phải giữ bất biến tương ứng. Token không thay thế việc kiểm tra `available >= quantity` khi trừ tồn kho hoặc các điều kiện số dư.

### 6.3. Khi tài nguyên đích là Redis cache

Redis có thể kiểm tra fence và ghi payload trong **một Lua script**. Ví dụ giản lược dưới đây giả định cache Hash giữ `fence` và `payload` cùng key:

```lua
-- KEYS[1] = data key
-- ARGV[1] = fencing token đã chuẩn hóa
-- ARGV[2] = serialized payload
-- ARGV[3] = TTL dương tính bằng ms
--
-- Token là chuỗi số thập phân độ dài cố định,
-- đệm 0 bên trái, để so thứ tự từ điển.

local current = redis.call('HGET', KEYS[1], 'fence')
local incoming = ARGV[1]
local ttl = tonumber(ARGV[3])

if not string.match(incoming, '^%d%d%d%d%d%d%d%d%d%d%d%d%d%d%d%d%d%d%d%d$')
    or not ttl or ttl <= 0 then
    return redis.error_reply('invalid fence or ttl')
end

if current and incoming < current then
    return 'REJECT_STALE_FENCE'
end

redis.call('HSET', KEYS[1], 'fence', incoming, 'payload', ARGV[2])
redis.call('PEXPIRE', KEYS[1], ttl)
return 'APPLIED'
```

**Vì sao dùng chuỗi 20 chữ số?** Với các Lua runtime/Redis version thường gặp, số nguyên lớn chuyển thành `number` có nguy cơ mất chính xác. So sánh từ điển hai chuỗi chữ số cùng độ dài giữ đúng thứ tự cho số không âm trong giao thức này. Mọi writer phải dùng cùng quy tắc chuẩn hóa và phải kiểm tra đầu vào. Đoạn script chỉ minh họa guard cho **một key trong phạm vi thực thi nguyên tử của Redis**, chưa kiểm tra source version, op-id hoặc trạng thái tombstone.

**Giới hạn rất quan trọng:** nếu key Redis chứa `fence` bị **TTL expiration hoặc eviction**, highest fence cũng mất. Sau đó một request cũ có thể ghi lại như thể không có lịch sử. Redis script này phù hợp để giảm ghi lùi **khi metadata còn tồn tại**, **không phải bảo đảm bền vững tuyệt đối**. Muốn chống stale writer theo chuẩn chặt hơn, cần giữ fencing state trong đích bền vững/không dễ eviction hoặc kiểm tra lại với một nguồn thứ tự tin cậy.

Đừng khẳng định rằng một cache với `maxmemory` và `allkeys-lru` có thể giữ fencing watermark mãi. Cũng không thể giả định trạng thái qua failover còn nguyên nếu cấu hình replication/persistence không bảo đảm điều đó.

## 7. Khởi tạo fencing token thế nào cho đúng?

### 7.1. Coordinator phải bảo vệ thứ tự grant, không chỉ tăng counter

Một cách gọi API minh họa:

```text
grant = lockCoordinator.acquire(key, lease=5s)
grant = {
    ownerToken: "random-UUID-for-unlock",
    fencingToken: 102,
    expiresAt: ...
}
```

Đây là một **hợp đồng thiết kế**, không phải hàm có sẵn trong Redis. Coordinator phải chứng minh:

- Token 102 chỉ thuộc lần grant thứ hai, không thể có hai holder cùng một generation được xem là grant riêng.
- Sau khi đã cấp 102, restart/failover không cấp lại 101 hoặc 102 cho grant mới theo phạm vi yêu cầu.
- Mối quan hệ giữa xác nhận acquire, lease và cấp token được tuyến tính hóa/tuần tự hóa thích hợp.
- Khi khóa bị mất hoặc grant hết hạn, request cũ vẫn mang 101; không thể giả mạo generation mới.

Ví dụ một token cấp bằng revision/sequence từ một hệ thống đồng thuận có thể thuận tiện nếu revision phản ánh thứ tự grant mà resource được bảo vệ cần biết. Không dùng một timestamp từ đồng hồ máy làm token tăng đơn điệu trừ khi giao thức cung cấp bảo đảm đáng tin cậy (clock skew và restart làm thứ tự sai).

### 7.2. Cạm bẫy của `SET NX PX` cộng `INCR` tùy tiện

Đoạn code:

```text
if redis.SET(lockKey, ownerToken, NX, PX=5000):
    fence = redis.INCR(counterKey)
    return (ownerToken, fence)
```

không tự chứng minh tính đúng trong mọi lỗi. Lock và counter là các thao tác tách biệt; ứng dụng có thể crash giữa hai bước. Quan trọng hơn, nếu token `INCR` bị rollback khi failover/restore, thứ tự grant có thể không còn tăng trên toàn lịch sử. Nếu cấp token ở **thời điểm không phù hợp** so với grant, một holder mới cũng có thể nhận số không phản ánh đúng thứ tự sở hữu.

Nếu dùng Redis để điều phối tải **best-effort**, có thể chấp nhận một mức duplicate load và rely on source version guard. Nếu cần **hard safety** về việc tài nguyên đích không nhận stale writer, phải kiểm chứng đầy đủ coordinator, persistence, failover, token issue order và destination enforcement; trong một số hệ thống cần một coordinator có bảo đảm mạnh hơn.

## 8. Fencing trong thiết kế cache: phối hợp với single-flight và TTL

Fencing không làm các request cùng key tự gộp thành một loader; **nó quản lý quyền ghi của các thế hệ**. Single-flight và distributed lock chủ yếu giúp giảm **số lần load trùng**; destination fencing giúp từ chối **ghi muộn của holder cũ**.

| Cơ chế | Vấn đề giải quyết | Không tự giải quyết |
| --- | --- | --- |
| Caffeine `LoadingCache.get` | Gộp load cùng key **trong một JVM** | Miss cùng key ở nhiều JVM, nguồn đổi giữa load, ghi từ worker khác |
| Redis `SET NX PX` per-key lock | Giảm số leader đang nạp cùng key khi lease còn hiệu lực | Holder cũ tiếp tục khi lease hết; lock mất/failover |
| Random owner token + compare-and-delete | Tránh xóa lock của holder mới | Không cho destination biết holder nào mới hơn |
| Fencing token + atomic destination guard | Chặn token thấp sau khi đích đã ghi nhận token cao | Loader trùng do key khác, bản nguồn cũ với token cao, sai phạm vi |
| Source version / tombstone | Chặn cập nhật dữ liệu cũ hoặc bản đã bị xóa theo thứ tự nguồn | Không tự giảm duplicate load, nếu read path bỏ qua guard |
| TTL, eviction, invalidation | Kiểm soát tuổi và dung lượng bản cache | Không tự bảo đảm atomic ownership hay thứ tự writer |

### 8.1. Luồng đọc tối giản với điều phối và fencing

```text
readThrough(key):
    value = cache.get(key)
    if value is acceptable:
        return value

    grant = coordinator.tryAcquire(key)  # Có fencing token tăng đơn điệu
    if grant not acquired:
        return waitAndRecheckWithinDeadline(key)

    try:
        value = cache.get(key)            # Double-check sau khi có lock
        if value is acceptable:
            return value

        loaded = source.loadWithVersion(key)
        outcome = destination.conditionalPublish(
            key, grant.fence, loaded.version, loaded.value
        )
        if outcome was rejected:
            return readCurrentOrFailByContract(key)
        return loaded.value
    finally:
        coordinator.releaseIfOwner(key, grant.ownerToken)
```

Hàm trên là **giả mã**; `conditionalPublish` phải kiểm tra fence và version trong một ranh giới nguyên tử phù hợp. Nếu lock lease hết hạn và worker cũ tiếp tục, nó **không được tự trả bản tải cũ** sau khi bị đích từ chối ghi. Việc kiểm tra/đợi cũng phải có deadline, tránh follower spin vô hạn.

**Double-check** ngăn một follower vừa nhận lock lại load DB dù cache đã được leader trước điền. Nó khác fencing: double-check giảm tải không cần thiết, fencing bảo vệ thứ tự ghi.

### 8.2. Ví dụ tính toán tải

Giả sử `product:P42` nhận **800 RPS**, mỗi lần load nguồn mất **200 ms**. Nếu cache vừa hết hạn và mọi request trước khi có entry đều tự gọi nguồn:

```text
Số request trong khoảng chờ ≈ 800 req/s × 0,2 s = 160 request
```

Trong kịch bản đồng đều, có thể có nhiều load trùng trên một hot key. Single-flight/distributed coordination có thể giảm tải nguồn đáng kể. **Fencing không trực tiếp giảm 160 request xuống một**: nó có thể khiến 159 kết quả ghi cũ bị từ chối nhưng các truy vấn nguồn đã được thực hiện. Muốn bảo vệ nguồn, cần gộp miss, loader concurrency limit, timeout và retry có kiểm soát.

### 8.3. Key khác nhau vẫn có thể quá tải nguồn

Ngay cả khi có đúng một leader cho mỗi key, 10.000 key khác nhau cùng miss vẫn có thể tạo 10.000 lượt load nguồn. Cần **bulkhead/semaphore tổng**, giới hạn connection pool, queue có deadline, admission và có thể dùng negative caching có TTL nếu key thật sự không tồn tại.

Không cache lỗi timeout/5xx thành `NOT_FOUND`. Với dữ liệu đã xóa, tombstone có version khác negative cache thông thường vì mang ý nghĩa thứ tự xóa.

## 9. Caffeine, Redis và Spring Cache: fencing nằm ở đâu?

### 9.1. Caffeine trong JVM

Caffeine `LoadingCache` có thể gộp concurrent loads cho cùng key trong một cache instance:

```java
LoadingCache<String, ProductView> products = Caffeine.newBuilder()
    .maximumSize(10_000)
    .expireAfterWrite(Duration.ofSeconds(30))
    .recordStats()
    .build(id -> repository.loadView(id));

ProductView view = products.get("P42");
```

`ProductView` và `repository` là kiểu/biến do ứng dụng định nghĩa. Đây là read-through local, **không phải coordinator fencing phân tán**. Nếu có bốn JVM, mỗi JVM có thể nạp cùng key một lần.

Trong một JVM, `cache.asMap().compute(key, ...)` giúp cập nhật value có điều kiện atomically theo key trong cache instance. Tuy nhiên:

- Token/version phải được cấp ở nơi có thẩm quyền.
- Một JVM không thể giả định rằng mọi JVM khác đã thấy fence mới.
- Entry chứa high-water mark có thể bị eviction/expiration; không được coi đây là hàng rào bền vững khi yêu cầu mạnh.

### 9.2. Redis ở vai trò khóa và cache

Redis có thể hỗ trợ lock đơn giản và Lua script để kiểm tra/cập nhật atomically trong phạm vi một server/key, nhưng:

- `SET NX PX` + owner token chủ yếu xử lý lease và release.
- Muốn fencing phải có **token tăng đơn điệu** được cấp đúng thứ tự grant.
- Fencing state phải tồn tại và được mọi writer tuân thủ.
- Redis `maxmemory`, eviction, expiration, failover và replication ảnh hưởng tính bền vững của fence.
- Một cache Redis và một database khác không chia sẻ transaction mặc định.

Khi tài nguyên cần bảo vệ là **database hoặc object storage**, chỉ kiểm tra fence tại Redis **chưa đủ** nếu side effect được thực hiện ở đích khác mà không có atomic guard của chính đích đó.

### 9.3. Spring Cache

`@Cacheable(sync = true)` có thể yêu cầu provider đồng bộ tính giá trị cho cùng key, nhưng không định nghĩa fencing token và không tạo hard distributed lock:

```java
@Cacheable(cacheNames = "products", key = "#productId", sync = true)
public ProductView read(String productId) {
    return repository.loadView(productId);
}
```

Tác dụng thực tế phụ thuộc `CacheManager` và provider. `@CacheEvict` chỉ invalidation entry theo abstraction, không tạo một thế hệ ownership có số thứ tự hay bảo vệ việc loader cũ nạp lại sau delete.

Nếu cần fencing thực sự, nên đặt trong **adapter/service dùng API ghi có điều kiện của đích**, không phụ thuộc giả định annotation sẽ tự giải quyết tính nhất quán. Kiểm tra self-invocation trong Spring proxy và các đường ghi bypass.

## 10. Tình huống tài nguyên đích không hỗ trợ fencing

Chính cụm từ **“khi tài nguyên đích hỗ trợ”** là điều kiện quyết định. Một số đích cho phép update atomically theo version/fence; đích khác chỉ nhận lệnh ghi đơn giản mà không lưu/kiểm tra high-water mark.

Ví dụ một dịch vụ bên ngoài chỉ có API:

```text
POST /external-task
{ "resourceId": "P42", "value": "..." }
```

Nếu không có `expectedVersion`, `fence`, conditional write hoặc API idempotency đáng tin cậy, ứng dụng **không thể biến đích thành fencing-safe chỉ bằng cách kiểm tra token ở service trước khi gọi HTTP**: ngay sau khi kiểm tra, lease có thể hết, holder mới có thể bắt đầu, request cũ vẫn tới đích.

Các lựa chọn cần đánh giá:

- Đưa mutation qua một **single writer/serialized gateway** có kiểm soát thứ tự bền vững. Cần bảo đảm gateway là đường duy nhất được phép ghi và xử lý failover.
- Nếu có API compare-and-swap, version/ETag hoặc điều kiện cập nhật atomically của đích, dùng đúng hợp đồng đó.
- Dùng idempotency key để tránh side effect khi retry, nhưng nhớ **idempotency không tự so thứ tự holder cũ–mới**.
- Thay đổi workflow để có kết quả được kiểm tra lại hoặc reconciliation, hoặc chấp nhận consistency yếu hơn nếu nghiệp vụ cho phép.
- Với thao tác quan trọng nhưng đích không hỗ trợ bảo đảm cần thiết, không hứa rằng hệ thống đã “fencing-protected”.

**Một header `X-Fencing-Token: 102` được gửi đi nhưng đích bỏ qua header đó không có bất kỳ giá trị bảo vệ thứ tự nào.**

## 11. Giao thức đồng thời và lỗi cần xem xét

### 11.1. Leader chết sau khi nhận lock

Nếu A chết, lease hết hạn để B có thể nhận grant mới. B được cấp fence cao hơn, rồi ghi ở đích. Nếu A thực sự đã chết thì không có stale write; nếu A chỉ bị tạm dừng và tỉnh lại, destination guard phải từ chối A khi token thấp hơn highest accepted.

### 11.2. Leader viết một lần rồi retry sau khi mất response

A gửi write với fence `101`, đích đã xử lý nhưng phản hồi bị mất. A retry. Nếu chưa có token cao hơn, đích có thể nhìn thấy cùng fence và nhận lại. Muốn tránh side effect lặp, cần **idempotency key / operation ID**, không chỉ fence. Nếu B đã dùng `102`, retry của A phải bị từ chối.

### 11.3. Một holder đọc replica dữ liệu cũ

B có fence `102` nhưng đọc sản phẩm `v7` từ replica, trong khi primary đã commit `v8`. Destination fencing **không biết** sourceVersion đúng nếu chỉ kiểm tra token 102. Đường ghi cần version guard nguồn hoặc đọc từ nguồn đủ mới theo hợp đồng; nếu không, leader “mới” vẫn có thể xuất bản dữ liệu cũ.

### 11.4. Invalidation và tombstone

Khi cập nhật hoặc xóa đối tượng, một loader cũ có thể ghi kết quả sau `DEL`. **Tombstone có sourceVersion** có thể ngăn dữ liệu đã xóa xuất hiện lại; fencing token có thể chặn writer thuộc lease cũ. Hai khái niệm liên quan nhưng khác:

- Tombstone/version diễn đạt **thứ tự thay đổi đối tượng trong nguồn**.
- Fence diễn đạt **thứ tự grant quyền ghi lên tài nguyên đích**.

Muốn bảo đảm dữ liệu đã xóa không bị tái công bố, phải kiểm tra **cả đường trả response**, không chỉ kết quả `cache.put`. Nếu đích từ chối v7 nhưng loader vẫn trả v7 cho client, lỗi nghiệp vụ vẫn tồn tại.

### 11.5. Failover làm mất highest fence

Giả sử đích từng chấp nhận 102, rồi failover sang một replica chưa có metadata 102, chỉ thấy 100. A gửi write với 101 và có thể được chấp nhận sai. Giải pháp yêu cầu **durability/replication semantics** phù hợp với guarantee, không chỉ có một script so số.

### 11.6. Tài nguyên nhiều key hoặc nhiều dịch vụ

Nếu thao tác ghi cả `product:P42` và `price:P42`, token chỉ kiểm tra trong `product:P42` không bảo đảm trạng thái hai key đi cùng nhau. Cần transaction hoặc giao thức điều phối phù hợp cho bất biến nhiều tài nguyên. Thứ tự grant của key này không tự áp dụng cho key khác.

## 12. Đặt giới hạn về thời gian, tài nguyên và quan sát

Fencing giúp **an toàn hơn** khi tác vụ cũ tới muộn, nhưng không tự làm hệ thống **nhanh hơn**. Một số chi phí mới gồm:

- Một round trip xin quyền sở hữu và cấp fence.
- Lưu highest fence và kiểm tra atomically tại đích.
- Retry/follower wait khi tranh chấp.
- Độ trễ khi nguồn chậm, lock lease hết và xử lý ghi bị từ chối.

Do đó, cần đo song song **safety** và **performance**:

| Nhóm | Chỉ số | Mục đích |
| --- | --- | --- |
| Coordinator | Grant count, token monotonicity violations, acquire latency | Kiểm tra thứ tự token và chi phí lấy quyền |
| Lease | Expired while working, ownership loss, release token mismatch | Phát hiện worker chạy quá lease |
| Destination | `staleFenceRejected`, highest fence, atomic update failure | Xác nhận đích thật sự từ chối writer cũ |
| Loader | In-flight loads, single-flight waiters, load duration p95/p99 | Biết duplicate load và queue time |
| Nguồn | Origin QPS, timeout, DB connection utilization | Không để cache stampede quá tải nguồn |
| Nhất quán | `sourceVersion` vs `servedVersion`, stale write attempts | Chặn ghi lùi và phản hồi cũ |
| Cache | Hit/miss, eviction, expiration, Redis memory, JVM GC | Giữ dung lượng và hit rate theo ngân sách |

Không gắn mọi `resourceId` hay `ownerToken` làm Prometheus label: cardinality sẽ bùng nổ và có nguy cơ lộ dữ liệu. Có thể phân nhóm theo namespace, trạng thái, nguồn lỗi và sampling trace có kiểm soát.

### 12.1. Phân biệt load amplification với write rejection

Giả sử 100 request cùng miss; 100 loader đều đọc DB rồi 99 lần `conditionalPublish` bị fencing từ chối. Cache cuối cùng có thể đúng, nhưng **tải DB vẫn quá cao**. Hệ thống cần báo cả:

```text
source_load_started_total
source_load_success_total
coalesced_waiter_total
destination_stale_fence_rejected_total
origin_qps
```

Chỉ nhìn `stale_fence_rejected_total` cao mà coi đó là thành công là sai. Nếu số request nguồn/đợt miss vẫn rất cao, phải cải thiện single-flight và bulkhead.

## 13. Ma trận kiểm thử fencing

| Test | Điều kiện | Kết quả cần chứng minh |
| --- | --- | --- |
| Token tăng qua grant | A nhận 101, hết lease; B nhận 102 | Grant mới luôn có token lớn hơn trong phạm vi tài nguyên |
| GC pause / stale worker | A dừng; B ghi 102; A tỉnh ghi 101 | Đích từ chối A; dữ liệu B không bị ghi lùi |
| A ghi trước B đến đích | A hết lease nhưng write 101 đến trước write 102 | Ghi nhận **giới hạn** của highest-accepted fencing, không tuyên bố chặn tuyệt đối |
| Unlock nhầm | A hết lease, B có lock mới; A release | Owner token của A không xóa lock B |
| Hai writer race tại đích | A và B chạy đồng thời với token khác nhau | Check và mutation được serialize atomically |
| Retry cùng fence | A gửi request, response mất, retry | Không gây side effect lặp nếu hợp đồng yêu cầu idempotency |
| B đọc nguồn cũ | B có fence cao nhưng `sourceVersion` thấp | Chặn publish dữ liệu nguồn cũ nếu cần freshness |
| Redis cache eviction | Entry chứa highest fence bị eviction | Phát hiện giới hạn; có guard bền vững nếu cần hard safety |
| Coordinator failover | Token vừa cấp có thể chưa replicated | Không tái cấp token cũ; hoặc hệ thống chuyển sang failure theo hợp đồng |
| Destination failover | Replica đích không có highest fence mới nhất | Không chấp nhận stale token vì mất metadata |
| Writer bypass | Một code path dùng `SET` trực tiếp | Test phát hiện và chặn đường bỏ qua guard |
| Spring nhiều instance | 4 JVM cùng đọc key lạnh | `@Cacheable(sync=true)` không được coi là cluster fencing |
| Delete/loader race | DB delete v8 khi loader giữ v7 | Tombstone/source version chặn công bố bản đã xóa |
| Nhiều key miss | 10.000 key khác nhau cùng miss | Global loader limit và DB QPS nằm trong ngân sách |

### 13.1. Thực hành mô phỏng có kiểm soát

Chuẩn bị một test coordinator giả lập cấp số grant 101 và 102 theo thứ tự. Destination giả lập giữ `highestAcceptedFence` trong một bộ nhớ có **atomic operation** hoặc trong database test. Dùng `CountDownLatch` để tạo đúng thứ tự:

```text
1. A nhận fence=101, bắt đầu load; chặn trước lúc publish.
2. Giả lập lease 101 hết; B nhận fence=102.
3. B publish payload v8; destination.highestFence = 102.
4. Thả A publish payload v7 kèm fence=101.
5. Assert A nhận REJECT_STALE_FENCE.
6. Assert destination vẫn giữ payload v8.
7. Assert A không trả v7 cho client nếu hợp đồng cấm stale.
8. Lặp với đảo thứ tự A và B để thấy giới hạn T7 của phần 5.1.
```

Sau unit test, làm **integration test nhiều tiến trình** và fault injection Redis/DB/network thực tế. Hai thread trong một JVM không đủ để chứng minh fencing phân tán và failover semantics.

### 13.2. Test tính đơn điệu của coordinator

Lưu các token grant đã được ACK trong thử nghiệm failover/restart và kiểm tra:

```text
fence(grant n+1) > fence(grant n)
```

Phép kiểm tra phải xét cùng phạm vi resource và đúng thứ tự grant. Test trong điều kiện bình thường không đủ: đặc biệt phải mô phỏng crash ở khoảng **đã tăng counter nhưng chưa ack**, **đã ack nhưng trạng thái chưa replicated**, và **lock hết hạn trong lúc worker đang chạy**. Nếu không chứng minh được, không dùng lời hứa “never stale write” cho hệ thống đó.

## 14. Những sai lầm phổ biến

**Sai lầm 1: “Khóa Redis có TTL 5 giây thì A không thể ghi sau giây thứ 5.”** Worker bị pause có thể tiếp tục sau khi lease hết; cần destination enforcement hoặc cơ chế kiểm tra quyền hiện hành.

**Sai lầm 2: “UUID của khóa là fencing token.”** UUID dùng để kiểm tra quyền release; không thể dùng làm thứ tự grant nếu không có protocol sắp thứ tự.

**Sai lầm 3: “Worker tự kiểm tra mình có lock trước khi ghi là đủ.”** Giữa check và write, quyền sở hữu có thể đổi. Check phải được **enforce atomically** cùng side effect tại đích.

**Sai lầm 4: “Chỉ cần so version tại Redis trước khi UPDATE DB.”** Check Redis và ghi DB không là một transaction; nếu DB là đích, cần DB guard hoặc API đích tương đương.

**Sai lầm 5: “Fencing 102 luôn đồng nghĩa dữ liệu mới hơn fencing 101.”** Thứ tự grant khác thứ tự phiên bản dữ liệu; worker 102 vẫn có thể đọc replica cũ.

**Sai lầm 6: “Token thấp luôn bị chặn ngay khi lease hết.”** Highest-accepted fencing chặn token thấp **sau khi đích đã thấy token cao hơn**, không tự biết thời điểm lease được cấp mới.

**Sai lầm 7: “Token bằng nhau nghĩa là retry chắc chắn an toàn.”** Fencing không tự idempotent side effect; có thể cần operation ID và sequence.

**Sai lầm 8: “Redis key chứa highest fence có TTL nên vẫn an toàn tuyệt đối.”** TTL/eviction có thể xóa watermark và làm mất khả năng chặn token cũ.

**Sai lầm 9: “Có `@Cacheable(sync = true)` thì cả cụm được fencing.”** Spring Cache phụ thuộc provider; không tự cung cấp coordinator token tăng hay atomic guard ở tài nguyên đích.

**Sai lầm 10: “Dùng fencing thì hết cache stampede.”** Fencing có thể loại các **write cũ**, không tự gộp những **truy vấn nguồn đã được gửi đi**.

## 15. Câu hỏi tự kiểm tra

**Câu 1.** A có lease 5 giây và token 101; A bị GC pause 8 giây. B được grant token 102 và ghi đích. Điều kiện nào giúp đích từ chối A khi A tỉnh lại?

*Gợi ý:* Đích đã lưu highestAcceptedFence=102 và thực hiện so token–mutation atomically, nên incoming 101 bị từ chối.

**Câu 2.** Vì sao `SET lockKey randomUUID NX PX 5000` và Lua unlock theo UUID chưa phải giải pháp fencing?

*Gợi ý:* UUID chứng minh quyền xóa lock chứ không có thứ tự để tài nguyên đích xác định holder cũ/mới.

**Câu 3.** Đích vẫn giữ highestAcceptedFence=100. A với token 101 hết lease, B được grant 102 nhưng chưa ghi. Nếu A gửi write 101 trước B, fencing dựa trên watermark có chặn A không?

*Gợi ý:* Chưa chắc; A có thể được chấp nhận trước khi 102 được đích ghi nhận. Đây là giới hạn cần nêu rõ trong guarantee.

**Câu 4.** Hai thao tác ghi đều mang fence 102. Việc nhận cả hai có chắc đúng nghiệp vụ không?

*Gợi ý:* Không. Cần xác định số write mỗi grant, thứ tự operation, idempotency và invariant nghiệp vụ.

**Câu 5.** B có token 102 nhưng nạp sourceVersion 7 từ replica, trong khi database chính có v8. Fencing có bảo đảm giá trị B là bản mới nhất không?

*Gợi ý:* Không. Token sắp thứ tự grant, còn sourceVersion/freshness phải kiểm soát riêng.

**Câu 6.** Nếu Redis evict key lưu `highestAcceptedFence=102`, hậu quả gì có thể xảy ra?

*Gợi ý:* Đích mất hàng rào, có thể chấp nhận request cũ với 101 như mới; cần nơi lưu guard bền vững nếu hứa hard safety.

**Câu 7.** Có thể gắn header `fence=102` vào HTTP request tới một API không hỗ trợ so sánh token rồi coi đã an toàn không?

*Gợi ý:* Không. Đích phải thực thi protocol; header bị bỏ qua không ngăn stale write.

**Câu 8.** Trong hệ thống có 800 RPS vào một hot key, source load 200 ms, khoảng bao nhiêu request có thể đến khi chờ và fencing có tự gộp số lượt đọc DB này không?

*Gợi ý:* Xấp xỉ 160 request trong mô hình đồng đều. Fencing không gộp load; cần single-flight/bulkhead.

**Câu 9.** Một Redis primary cấp fence 102 bằng `INCR`, sau đó failover sang replica chưa ghi nhận counter. Vì sao có rủi ro?

*Gợi ý:* Counter có thể cấp lại 101/102 sau failover; guarantee monotonic phải được chứng minh ở coordinator.

**Câu 10.** Nếu cần bảo vệ một lần trừ tồn kho trong database, nên đặt kiểm tra fence ở Redis hay trong cùng transaction với việc cập nhật tồn kho?

*Gợi ý:* Trong cùng transactional domain của đích, đồng thời giữ điều kiện nghiệp vụ về tồn kho; Redis check riêng không nguyên tử với DB.

## Ghi nhớ

**Fencing token là dấu thứ tự của quyền sở hữu**, giúp một tài nguyên đích có khả năng **so sánh và ghi nguyên tử** từ chối tác vụ thuộc grant cũ sau khi đã ghi nhận grant mới hơn. Nó khác UUID mở khóa: UUID bảo vệ việc release, còn fencing token phải tăng đơn điệu và được **đích thực thi**. Muốn có guarantee đáng tin cậy, cả coordinator cấp token, mọi đường ghi và metadata highest fence của đích phải có thứ tự, atomicity, độ bền và phạm vi nhất quán.

Trong **DATA_CACHING**, fencing bổ sung cho single-flight, Redis lock, Caffeine `LoadingCache`, Spring Cache, TTL, eviction, invalidation, source version và tombstone. Nó **không** tự làm loader hết chạy khi lease hết, **không** chặn mọi thao tác cũ trước khi token mới đến đích, **không** bảo đảm nguồn đọc mới và **không** ngăn stampede do hàng loạt miss. Hãy ghi rõ phạm vi guarantee và đo cả **stale writes bị từ chối, origin QPS, load amplification, p95/p99, độ mới và bộ nhớ** để tăng tốc cache mà vẫn giữ tính đúng đắn nghiệp vụ.
