# Vì sao khóa hết hạn không tự ngăn một bên ghi đã lỗi thời

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích vì sao **khóa có thời hạn (lease)** giúp tránh giữ khóa vô hạn nhưng không tự dừng worker đang chạy khi khóa đã hết hạn.
- Dựng được lịch thực thi khiến worker A giữ khóa cũ vẫn ghi đè kết quả mới của worker B, dù mỗi lần cấp khóa đều đúng quy tắc.
- Phân biệt **quyền sở hữu khóa**, **mã nhận diện lần cấp khóa**, **fencing token**, **phiên bản dữ liệu nguồn** và **idempotency key**.
- Áp dụng nguyên tắc **kiểm tra tại nơi có tác dụng phụ** bằng optimistic concurrency control, version/CAS hoặc fencing token được nguồn có thẩm quyền thực thi.
- Biết cách dùng Redis `SET NX PX` và mở khóa có điều kiện, đồng thời hiểu giới hạn của gia hạn lease, watchdog, khóa Redis và cache nhiều instance.
- Phân tích tình huống cache stampede, stale refill, update/invalidation sau commit, failover, retry và theo dõi metric để đánh giá hiệu quả lẫn tính đúng đắn.

## 1. Tình huống: hai worker đều có thể ghi dù chỉ một khóa còn hiệu lực

Trong module **DATA_CACHING**, cache được dùng để giảm độ trễ và tải nguồn, nhưng dữ liệu còn phải **đúng, đủ mới và nằm trong ngân sách dung lượng**. Khi nhiều request cùng cache miss, một cách phổ biến để hạn chế cache stampede là yêu cầu worker giành **khóa theo cache key** trước khi tải lại dữ liệu.

Giả sử nguồn chuẩn lưu giá sản phẩm 42, hiện là **100.000đ**, `version=7`. Hai worker A và B muốn làm mới một projection dựa trên giá ấy:

| Thời điểm | Worker A | Worker B | Trạng thái |
| --- | --- | --- | --- |
| T0 | Lấy khóa `price:42` với TTL 4 giây | — | A được quyền làm việc trong khoảng lease còn hợp lệ |
| T1 | Đọc nguồn được giá 100.000đ, v7 | — | A chuẩn bị tính toán |
| T2 | Bị pause 7 giây do GC, scheduler hoặc network | — | A **không chạy**, không thể tự gia hạn |
| T4 | — | — | Khóa A **hết TTL** và biến mất khỏi lock store |
| T5 | — | Lấy khóa mới cho `price:42` | B là holder mới |
| T6 | — | Đọc dữ liệu mới, ghi kết quả v8 và commit | Nguồn hoặc projection đã có trạng thái mới |
| T9 | **Tiếp tục sau pause và ghi dựa trên v7** | — | Nếu nơi nhận ghi không kiểm tra, A có thể ghi đè kết quả của B |

```mermaid
sequenceDiagram
    participant A as Worker A
    participant L as Lock store
    participant B as Worker B
    participant D as Data resource
    A->>L: Acquire lease A (TTL 4s)
    L-->>A: Thành công
    A->>D: Read v7
    Note over A: Pause 7 giây
    Note over L: Lease A hết hạn
    B->>L: Acquire lease B
    L-->>B: Thành công
    B->>D: Write v8
    D-->>B: Commit thành công
    Note over A: A tiếp tục
    A->>D: Write dựa trên v7
    Note over D: Không kiểm tra version? Có thể ghi lùi!
```

Đây là lỗi **stale writer**: một tác nhân từng được phép làm việc nhưng **không còn là chủ sở hữu hợp lệ** vẫn tiếp tục phát sinh tác dụng phụ sau một khoảng trì hoãn.

Điểm quan trọng: **không cần Redis cấp trùng khóa trong cùng một thời điểm** để lỗi xảy ra. A được cấp khóa ở T0, B được cấp sau khi khóa A hết hạn ở T4. Cấp khóa có thể hoàn toàn đúng; lỗi nằm ở chỗ **nơi nhận ghi vẫn chấp nhận A sau đó**.

## 2. Lease không phải cơ chế hủy công việc

Một khóa thuê thường cung cấp:

1. **Quyền giành khóa:** trong lock store, không có holder mới khi khóa còn tồn tại và giao thức hoạt động đúng.
2. **Giới hạn thời gian:** khóa được giải phóng tự động nếu holder chết hoặc không gia hạn, giảm nguy cơ deadlock vì holder biến mất.
3. **Thông tin ownership:** một token ngẫu nhiên có thể giúp xác định holder được phép nhả đúng khóa của mình.

Nó **không** tự cung cấp:

- Cơ chế dừng một thread Java đang pause rồi chạy lại.
- Cơ chế thu hồi truy vấn SQL hoặc HTTP request đã được gửi trước khi lease hết.
- Quyền bắt database từ chối một lệnh ghi chỉ vì Redis đã hết hạn khóa.
- Bảo đảm các message đang ở hàng đợi hoặc trên mạng sẽ không đến sau khi worker mất lease.
- Transaction nguyên tử giữa lock store và database/cache/đối tác bên ngoài.

### So sánh với ổ khóa vật lý

Lease giống một giấy phép làm việc có hạn. Việc giấy phép hết hạn có thể cho phép cấp giấy phép mới cho B, nhưng không tự ngăn A gửi tài liệu cũ tới nơi xử lý. **Bên xử lý phải kiểm tra quyền hoặc phiên bản ngay tại thời điểm chấp nhận tác dụng phụ**.

Trong thực tế, bên xử lý có thể là database cập nhật tồn kho, Redis nhận `SET`, object store nhận upload, một service ghi file hoặc hệ thống gửi thông báo. Không có một khóa riêng biệt nào mặc nhiên khiến tất cả bên nhận hiểu rằng A đã lỗi thời.

## 3. Vì sao pause và độ trễ không thể suy ra trước?

Nhiều người chọn TTL khóa bằng cách đo “tác vụ thường chỉ chạy 500 ms” rồi đặt TTL 3 giây. Thực tế tác vụ có thể kéo dài bất thường do:

- JVM **stop-the-world garbage collection** hoặc quá tải CPU.
- Scheduler đình chỉ process/container, máy ảo bị tạm dừng.
- Network partition: worker không tới được lock store để gia hạn, nhưng vẫn tới được database.
- Database, API nguồn, DNS, disk I/O hoặc object storage phản hồi chậm.
- Worker đã gửi lệnh ghi, nhưng request nằm trong queue hoặc mạng rồi mới đến tài nguyên.
- Failover khiến lock service mất kết nối, đổi leader hoặc chậm phản hồi.
- Retry của client/worker thực hiện lại tác vụ sau timeout với thông tin đã cũ.

Trong hệ thống phân tán, không có bảo đảm tổng quát rằng một tác vụ sẽ hoàn thành trước một TTL hữu hạn nếu môi trường có thể pause hoặc chậm tùy ý. TTL dài giúp **giảm xác suất** hết hạn khi tác vụ còn chạy nhưng khiến việc khôi phục khóa khi worker chết chậm hơn. TTL ngắn giúp nhanh cấp lại khóa nhưng làm tăng nguy cơ holder cũ chưa xong.

Đây là đánh đổi về **availability và recovery**, không phải bằng chứng đúng đắn của ghi dữ liệu.

## 4. Redis `SET NX PX` giải quyết được việc gì?

Một mẫu khóa phổ biến trên Redis là:

```redis
SET lock:product:42 "owner-A-random-id" NX PX 4000
```

Trong đó:

- `NX`: chỉ đặt key nếu key chưa tồn tại.
- `PX 4000`: khóa có thời hạn sống 4.000 mili giây.
- Value ngẫu nhiên duy nhất của từng lần cấp khóa: nhận diện **holder** để nhả khóa an toàn.

Nếu trả thành công, worker có thể bắt đầu làm việc theo lease 4 giây. Nếu key đã tồn tại, worker khác không được tự ghi đè bằng một lệnh `SET` thông thường.

### Mở khóa an toàn: so value trước khi xóa

Không được dùng `DEL lock:product:42` vô điều kiện khi A kết thúc. Giả sử lease A đã hết, B vừa giành khóa mới; A gọi `DEL` sẽ **xóa nhầm khóa B**, có thể mở đường cho C nhận khóa. Cần thao tác so owner token và xóa **nguyên tử** tại Redis:

```lua
-- KEYS[1] = lock key
-- ARGV[1] = owner token của lần acquire hiện tại
if redis.call("GET", KEYS[1]) == ARGV[1] then
    return redis.call("DEL", KEYS[1])
end
return 0
```

Ví dụ này bảo vệ việc **release không xóa khóa của holder khác**. Nó **không hề khiến database từ chối câu UPDATE của A** nếu A đã mất lease và tiếp tục ghi.

### Hai token không giống nhau

| Token | Mục đích | Đủ để ngăn stale writer? |
| --- | --- | --- |
| **Owner token ngẫu nhiên** | Biết ai được release/gia hạn khóa hiện tại | **Không**; thường không có thứ tự lớn–bé |
| **Fencing token tăng đơn điệu** | Tài nguyên đích nhận biết tác vụ cũ hơn và từ chối tác dụng phụ | Có thể ngăn tác dụng phụ cũ theo thứ tự đã được thực thi, nếu **nơi nhận ghi thực sự kiểm tra** |

Đừng lấy UUID hoặc chuỗi `owner-A-random-id` so lớn–nhỏ rồi coi là fencing token. Nó chỉ chứng minh danh tính holder trong lock store.

## 5. Những “cách vá” chỉ giảm xác suất, không bảo đảm đúng

### 5.1. Kiểm tra khóa còn tồn tại ngay trước khi ghi

```text
if redis.GET(lockKey) == myOwnerToken:
    database.UPDATE(...)
```

Đây là **TOCTOU race** (*time of check to time of use*):

1. A kiểm tra lúc khóa còn hiệu lực.
2. A bị pause ngay sau lệnh GET.
3. Lease hết hạn, B giành khóa và ghi trạng thái mới.
4. A tiếp tục, gửi UPDATE vào database.

Khoảng giữa **check** và **use** không nguyên tử với database. Kiểm tra sát trước ghi chỉ làm cửa sổ nhỏ hơn, **không loại bỏ** nó.

### 5.2. Gia hạn lease bằng watchdog

Worker có thể định kỳ gia hạn TTL nếu owner token vẫn khớp. Cần gia hạn **nguyên tử và có điều kiện** để không kéo dài khóa của holder mới:

```lua
-- KEYS[1] = lock key
-- ARGV[1] = owner token
-- ARGV[2] = TTL mới, đơn vị ms
if redis.call("GET", KEYS[1]) == ARGV[1] then
    return redis.call("PEXPIRE", KEYS[1], ARGV[2])
end
return 0
```

Watchdog giúp **giảm xác suất hết hạn** với tác vụ dài bình thường. Nhưng nếu chính watchdog bị pause, mạng lỗi hoặc process bị tắt trong thời gian vượt TTL, khóa vẫn hết hạn. Worker cũ có thể tiếp tục sau đó.

### 5.3. Đặt TTL rất dài hoặc không dùng expiration

TTL dài không loại trừ pause bất thường, đồng thời khiến hệ thống khó phục hồi khi worker chết. Khóa không có expiry có nguy cơ giữ mãi nếu tiến trình mất kết nối. Cả hai không thay thế kiểm soát tại nơi nhận ghi.

### 5.4. “Mỗi worker đều dùng mutex Java”

`synchronized`, `ReentrantLock` hoặc single-flight trong một JVM có thể điều phối thread **trong process đó**. Khi có nhiều instance, mutex local ở A không biết mutex local ở B. Redis lock giúp phối hợp rộng hơn nhưng vẫn không chặn writer đã hết lease.

## 6. Fencing token: cho nơi nhận ghi biết thứ tự holder

**Fencing token** là một số thứ tự tăng đơn điệu mỗi lần có quyền làm việc mới trong phạm vi một tài nguyên. Giả sử:

```text
A acquire lease -> fence = 101
A bị pause, lease hết hạn
B acquire lease -> fence = 102
B ghi có fence=102
A hồi phục, gửi ghi có fence=101
```

Tài nguyên được bảo vệ lưu `lastAcceptedFence` và **chỉ chấp nhận token lớn hơn mốc đã chấp nhận**:

```text
acceptWrite(incomingFence, payload):
    atomically:
        if incomingFence <= lastAcceptedFence:
            REJECT_STALE
        else:
            persist(payload, lastAcceptedFence = incomingFence)
```

```mermaid
sequenceDiagram
    participant A as A, fence 101
    participant L as Lease coordinator
    participant B as B, fence 102
    participant DB as Database có fence guard
    A->>L: Acquire 101
    L-->>A: OK
    Note over A: Pause quá TTL
    B->>L: Acquire 102
    L-->>B: OK
    B->>DB: Write(value mới, fence=102)
    DB-->>B: Accept, lastFence=102
    A->>DB: Write(value cũ, fence=101)
    DB-->>A: Reject, 101 <= 102
```

**Điểm quyết định:** nguồn đích, chứ không phải lock store, phải kiểm tra token **trong cùng thao tác nguyên tử với việc thay đổi dữ liệu**. Nếu chỉ lưu `lastAcceptedFence` ở Redis nhưng ghi vào database bằng câu SQL độc lập, giữa check và UPDATE vẫn có race.

### Ví dụ SQL với fence guard

Giả sử `job_result` có khóa chính `job_id` và cột `last_fence` được duy trì bền trong cùng row:

```sql
UPDATE job_result
SET payload = :newPayload,
    last_fence = :fence
WHERE job_id = :jobId
  AND last_fence < :fence;
```

Khi database thực hiện UPDATE trên row theo semantics transaction/locking phù hợp, phép kiểm tra và ghi xảy ra như một **quyết định có điều kiện tại nguồn**. Với lịch B chấp nhận 102 trước, A ghi 101 sau sẽ ảnh hưởng **0 dòng**; worker phải coi đây là **stale/rejected**, không được retry lệnh cũ cho tới khi thành công.

**Lưu ý triển khai:**

- Phải định nghĩa giá trị ban đầu của `last_fence`, quản lý row chưa tồn tại và chống lỗi khi xoá–tạo lại.
- Nếu hiệu ứng ghi gồm **nhiều bảng hoặc nhiều dịch vụ**, một guard trên một row chưa bao phủ tất cả; cần transaction/thiết kế giao thức cho toàn bộ tác dụng phụ.
- Không được để `last_fence` bị mất/reset khi restore, và không cấp lại token thấp hơn mốc tài nguyên từng chấp nhận.
- Cần kiểm tra số dòng UPDATE. `0 rows` có thể do stale fence hoặc bản ghi không tồn tại; quy tắc phản hồi phải phân biệt được tình huống nghiệp vụ.

### Fencing token cũng có giới hạn

Fencing theo `lastAcceptedFence` bảo đảm **sau khi tài nguyên chấp nhận fence 102 thì ghi từ fence 101 sẽ bị từ chối**. Nó **không tự bảo đảm A không được ghi trong khoảng B đã được cấp fence 102 nhưng B chưa ghi gì**: tài nguyên vẫn có thể thấy `lastAcceptedFence=100` và nhận A với 101 trước B. Nếu hợp đồng yêu cầu *ngay thời điểm cấp lease mới, mọi side effect của lease cũ phải bị cấm*, cần cơ chế tích hợp **trạng thái holder/token hiện hành** vào cùng ranh giới nguyên tử với thao tác nguồn, hoặc một dạng điều phối mạnh hơn.

Vì vậy fencing bảo vệ **thứ tự tác dụng phụ tại tài nguyên** theo token, không phải chiếc công tắc tự dừng mọi tác vụ cũ trên toàn hệ thống.

## 7. Cấp fencing token phải có thứ tự thật và có độ bền phù hợp

Không chỉ cần token có giá trị 101, 102; hệ thống phải bảo đảm **thứ tự token tương ứng với thứ tự cấp quyền**, và nguồn không nhận lại token cũ sau sự cố.

### Lỗi khi cấp token bằng hai lệnh rời

Một thiết kế nguy hiểm:

```text
1. SET lockKey owner NX PX 4000
2. INCR fenceCounter
```

Nếu A thực hiện lệnh 1 rồi bị pause **trước lệnh 2**, lease A có thể hết; B sau đó acquire và `INCR` lấy 101. A hồi phục rồi `INCR` lấy 102. Khi đó **holder cũ A nhận token lớn hơn B**, phá ý nghĩa thứ tự fencing.

Nếu dùng Redis làm coordinator, cần một **thao tác cấp lease và token nguyên tử theo cùng một thứ tự**, chẳng hạn script phù hợp chạy phía Redis hoặc giải pháp coordinator có API cấp token rõ ràng. Không chỉ thêm `INCR` sau `SET NX PX` rồi mặc định đã đúng.

### Mẫu Lua minh họa cho một Redis coordinator

```lua
-- KEYS[1] = lock:{job42}:lease
-- KEYS[2] = lock:{job42}:fence
-- ARGV[1] = TTL ms
-- ARGV[2] = owner ID ngẫu nhiên
-- Hai key cùng hash slot nếu sử dụng Redis Cluster.
if redis.call("EXISTS", KEYS[1]) ~= 0 then
    return {0, 0}
end
local fence = redis.call("INCR", KEYS[2])
redis.call("PSETEX", KEYS[1], ARGV[1],
           ARGV[2] .. ":" .. tostring(fence))
return {1, fence}
```

Ở đây script giúp **thứ tự cấp token và tạo lease nguyên tử trong Redis**. Trong production còn cần:

- Kiểm tra kiểu dữ liệu, giá trị TTL hợp lệ, kích thước token, lỗi command và tên key.
- Quy ước **owner token khi release/renew** là chính value `ownerId:fence` đã ghi vào key.
- Đặt chính sách persistence/replication/failover của bộ đếm fencing. Redis mất counter hoặc failover tới trạng thái cũ có thể **cấp lại token**, phá tính tăng đơn điệu.
- Không cho khóa/bộ đếm cần bảo đảm an toàn bị eviction vô tình theo chính sách `maxmemory`; cân nhắc lưu metadata coordinator ở kho có độ bền thích hợp.
- Redis Cluster yêu cầu hai key được truy cập trong cùng script **cùng hash slot**; cần phân tán resource hợp lý để tránh hotspot.

Nếu không thể chứng minh token tăng liên tục qua failover và khôi phục, hãy dùng **nguồn cấp số có thẩm quyền và bền** như database sequence/giao thức transaction được thiết kế cho mục tiêu đó, hoặc hệ thống coordinator đáp ứng yêu cầu. Lựa chọn đúng phụ thuộc failure model, không thể khẳng định một lệnh Redis duy nhất giải quyết mọi sự cố phân tán.

## 8. Optimistic concurrency control: kiểm tra version nguồn thay vì tin vào lease

Nếu mục tiêu là ngăn **cập nhật dựa trên dữ liệu cũ**, optimistic locking tại database thường trực tiếp và dễ kiểm chứng hơn việc dựa vào TTL khóa.

Giả sử A đọc `version=7` để tính giá mới, B cập nhật trước thành `version=8`. A chỉ được phép ghi nếu nguồn vẫn là v7:

```sql
UPDATE product_price
SET price = :newPrice,
    version = version + 1
WHERE tenant_id = :tenantId
  AND product_id = :productId
  AND version = :expectedVersion;
```

Trong ví dụ:

1. A đọc v7, lưu `expectedVersion=7`.
2. B commit v8.
3. A tiếp tục và chạy UPDATE với điều kiện `version=7`.
4. Database trả **0 rows**; A biết tính toán đang dựa trên snapshot cũ.
5. Nếu cần retry, A phải **đọc lại v8 và tính lại** (hoặc xử lý conflict theo nghiệp vụ), không lặp vô hạn kết quả đã tính từ v7.

**Version/CAS** giải quyết vấn đề “tôi có đang ghi dựa trên trạng thái nguồn còn hợp lệ không?”. **Fencing** giải quyết vấn đề “tác nhân có token cũ có được ghi sau token mới đã được chấp nhận không?”. Hai cơ chế có liên hệ nhưng **không đồng nhất**:

| Cơ chế | Kiểm tra điều gì | Phù hợp khi |
| --- | --- | --- |
| Source version + CAS | Snapshot đã đọc có còn là version hiện tại? | Cập nhật record dựa trên giá trị cũ; tránh lost update |
| Fencing token | Tác dụng phụ có đến từ holder cũ hơn mốc đã chấp nhận? | Worker/lease có thể pause, tài nguyên đích cần bảo vệ thứ tự |
| Serializable transaction / row lock | Điều phối xung đột theo ranh giới transaction database | Tác vụ và dữ liệu ở cùng database, cần bảo đảm giao dịch phù hợp |
| Idempotency key | Lệnh đã được áp dụng trước đó chưa? | Client/worker có thể retry sau timeout và gây tác dụng phụ lặp |

Nếu một thao tác xử lý toàn bộ trong database và có thể dùng transaction/constraint/CAS trực tiếp, thường nên bắt đầu bằng **cơ chế tại nguồn chuẩn** trước khi thêm distributed lock và gánh chi phí phối hợp.

## 9. Kết hợp lease với CAS trong Spring/Java

Đoạn Java dưới mô tả một workflow tính toán dựa trên bản ghi nguồn, trong đó Redis lease chỉ giúp **giảm cạnh tranh và số lần làm việc trùng**. Database version mới là nơi quyết định commit thành công.

```java
public record PriceSnapshot(
    String tenantId,
    long productId,
    BigDecimal price,
    long version
) {}

public interface PriceRepository {
    PriceSnapshot read(String tenantId, long productId);
    int updateIfVersion(
        String tenantId,
        long productId,
        long expectedVersion,
        BigDecimal nextPrice
    );
}

@Service
public class PriceUpdateService {
    private final PriceRepository repository;

    public PriceUpdateService(PriceRepository repository) {
        this.repository = repository;
    }

    @Transactional
    public void updateBasedOnSnapshot(
            PriceSnapshot snapshot,
            BigDecimal nextPrice) {
        int changed = repository.updateIfVersion(
            snapshot.tenantId(),
            snapshot.productId(),
            snapshot.version(),
            nextPrice
        );
        if (changed != 1) {
            throw new OptimisticLockingFailureException(
                "Price changed; discard stale computation"
            );
        }
        // Nếu cần, ghi outbox vào cùng DB transaction.
        // Cache invalidation diễn ra sau commit theo hợp đồng.
    }
}
```

Một orchestrator có thể lấy lease để tránh nhiều worker tính cùng lúc, sau đó đọc snapshot, tính toán và gọi method transaction:

```text
withRedisLease(productId):
    snapshot = source.read(productId)
    computed = calculate(snapshot)
    transactionService.updateBasedOnSnapshot(snapshot, computed)
    # Nếu CAS thất bại: bỏ computed cũ, đọc lại nguồn.
finally:
    releaseLeaseOnlyIfStillOwner()
```

**Cần hiểu đúng giới hạn của ví dụ:**

- Các class repository, phương thức `calculate`, cách acquire/renew/release Redis lock và phân quyền là giả định của ứng dụng. Java minh họa **một phần logic**; không phải một ứng dụng tự chạy độc lập.
- `@Transactional` phải đi qua Spring proxy; transaction manager chỉ bao phủ nguồn tham gia transaction, **không bao phủ Redis lease**.
- `updateIfVersion` phải thực thi phép UPDATE có điều kiện **tại database**, không đọc version trong Java rồi gọi UPDATE vô điều kiện.
- Nếu có **nhiều lần UPDATE** hoặc tác dụng phụ khác trong cùng workflow, cần transaction và cơ chế xử lý conflict bao phủ toàn bộ công việc.
- Sau commit, cache phải được **invalidate hoặc cập nhật có kiểm soát**. Một lỗi cache không làm database quay về version cũ.

## 10. Stale writer trong cache: xóa key xong vẫn có thể bị ghi lại

Khóa hết hạn không chỉ gây hại cho câu UPDATE dữ liệu nguồn. Cache-aside cũng có một race nổi bật:

```mermaid
sequenceDiagram
    participant A as Reader A
    participant L as Lock lease
    participant B as Writer B
    participant D as Database
    participant C as Redis cache
    A->>L: Lease để refill key 42
    A->>D: SELECT product 42
    D-->>A: version=7
    Note over A: Pause, lease hết hạn
    B->>D: UPDATE + COMMIT version=8
    B->>C: DEL cache key
    Note over C: Key đã bị xóa
    A->>C: SET key = version 7
    Note over C: Stale value được nạp lại
```

Ở đây:

- B đã commit dữ liệu mới và evict đúng thứ tự.
- A vẫn còn bản dữ liệu cũ trong bộ nhớ do đọc trước commit.
- Dù A **đã mất lock**, lệnh Redis `SET` không tự biết điều đó và vẫn nhận bản v7.

Một khóa refill với TTL, kể cả single-flight, **chỉ giảm số lượt tải trùng**, không bảo đảm cache luôn chứa bản đã commit mới nhất. Đây là lý do cần phân biệt **chống cache stampede** với **nhất quán dữ liệu cache–source**.

### Các biện pháp cho đường refill

1. **Gắn `sourceVersion` vào cache value** và dùng thao tác ghi có điều kiện để từ chối phiên bản thấp hơn mốc đáng tin cậy.
2. **Giữ marker phiên bản tối thiểu / tombstone** khi invalidation xảy ra; chỉ so với value hiện có là chưa đủ vì key có thể đang trống.
3. **Namespace generation**: reader dùng key chứa thế hệ đang hoạt động; worker nạp trong g41 không được ghi vào key g42 mới.
4. **Đọc nguồn đủ mới** theo requirement; một read replica bị trễ có thể nạp v7 vào key mới dù không có worker pause.
5. **TTL hợp lý và giới hạn tải refill**: giảm hậu quả nếu một entry stale lọt vào, nhưng không chứng minh nhất quán tức thời.

Ví dụ một script Redis chỉ nhận payload có `incomingVersion >= cachedVersion` vẫn **chưa đủ** nếu key đã bị evict và không có cachedVersion để so. Khi cache trống, cần mốc version bền/đáng tin cậy khác hoặc giao thức generation phù hợp.

## 11. Version của nguồn và fencing token không được tùy tiện dùng thay nhau

Một điều dễ sai là lấy `fence=102` của worker B rồi dùng làm `product.version=102`, trong khi database đang dùng version 7, 8, 9 theo số lần commit. Hai con số thuộc **hai miền thứ tự khác nhau**:

- **Source version:** diễn tả lần thay đổi đã commit của aggregate ở nguồn có thẩm quyền.
- **Fencing token:** diễn tả thứ tự cấp quyền làm việc (hoặc một thứ tự holder được định nghĩa rõ).
- **Event ID:** nhận diện sự kiện khi publish/retry; thường không có ý nghĩa so thứ tự.
- **Namespace generation:** đánh dấu thế hệ cache được reader phép chọn, không nhất thiết là version của một bản ghi.

Một worker có thể giành lease nhưng **không ghi** nên token fence vẫn tăng trong khi sourceVersion không đổi. Hoặc một transaction có nhiều thay đổi mà không cần lease. Nên giữ cả hai khi chúng phục vụ mục đích khác nhau.

### Cách dùng chung một cách thận trọng

Nếu nguồn DB nhận lệnh với `expectedSourceVersion` và `fence`, có thể yêu cầu:

```text
Accept only if:
    row.version == expectedSourceVersion
    AND fence > row.lastAcceptedFence
And then atomically:
    update data
    increase row.version
    set row.lastAcceptedFence = fence
```

Yêu cầu này bảo vệ cả **tính hợp lệ của snapshot** và **thứ tự quyền ghi được chấp nhận** trong phạm vi row. Nhưng với nhiều tài nguyên hoặc tác dụng phụ bên ngoài DB, cần thiết kế tương tự ở từng nơi; không thể lấy một phép so trong Redis rồi mặc định mọi nơi đều tuân theo.

## 12. Redis failover, đồng hồ và network partition

Khóa thuê trên Redis chỉ có thể được đánh giá trong **một failure model cụ thể**. Một số điều cần thử:

### 12.1. Lock store failover

Nếu primary Redis xác nhận lock A nhưng bản sao chưa nhận trạng thái đó trước khi failover, leader mới có thể không thấy lock A và cấp khóa cho B. Đây là một đường tạo **hai worker cùng tin rằng mình có quyền**, ngoài tình huống hết hạn bình thường. Replication và persistence giúp giảm rủi ro nhưng không được tự diễn giải thành bảo đảm tuyến tính hoặc giao dịch xuyên các hệ thống.

Khi tính đúng đắn bắt buộc, nên chọn coordination mechanism có guarantee tương ứng và **đặt kiểm soát ghi tại tài nguyên**. Ngay cả một coordinator nhất quán cũng không thể tự hủy worker A đã gửi tác dụng phụ từ trước khi mất lease.

### 12.2. Clock skew và expiration

Redis server quản lý expiration theo cơ chế thời gian của Redis. Worker không nên quyết định “tôi chắc còn lease” chỉ bằng đồng hồ local và thời điểm bắt đầu, đặc biệt nếu có drift, pause, network delay. Nếu cần deadline nghiệp vụ tuyệt đối, phải định nghĩa nguồn thời gian có thẩm quyền và kiểm tra ngay tại điểm tác dụng phụ.

### 12.3. Network partition bất đối xứng

A có thể **không kết nối được Redis** để renew, nhưng vẫn kết nối được database. Lease hết hạn ở lock store, B giành lock. A lại tiếp tục ghi DB vì DB vẫn truy cập được. Đây là ví dụ rõ ràng rằng **mất kết nối tới coordinator không đồng nghĩa mất khả năng tạo tác dụng phụ**.

Một thiết kế an toàn cần định nghĩa phản ứng khi renew thất bại: dừng nhận công việc mới, best-effort cancel, release có điều kiện nếu còn owner, và **nguồn vẫn phải từ chối stale write**.

## 13. Có nên phát lệnh hủy tác vụ khi mất lease?

**Có, nhưng phải hiểu giới hạn.**

Khi thấy lease mất hoặc renew thất bại, worker nên:

1. Đánh dấu `leaseLost` và **ngừng khởi tạo tác dụng phụ mới**.
2. Hủy công việc có thể hủy: future, thread cooperative cancellation, HTTP request, batch loader.
3. Không tự retry kết quả đã tính theo snapshot cũ; khi cần thử lại phải giành quyền mới và đọc lại nguồn.
4. Không release vô điều kiện; chỉ giải phóng khóa nếu owner token vẫn khớp.
5. Ghi metric và trace nguyên nhân mất lease.

Tuy nhiên **cancellation là cooperative**: thread có thể đang pause, network call đã rời process hoặc bên ngoài không hỗ trợ hủy. Một lệnh cancel cũng có thể đến chậm hơn lệnh ghi cũ. Vì vậy cancellation nên dùng để giảm lãng phí và giảm xác suất lỗi, **không thay thế CAS/fencing ở nơi nhận ghi**.

## 14. Nghiệp vụ nào cần mức bảo vệ mạnh hơn cache lock?

| Workload | Mục tiêu | Thiết kế gợi ý |
| --- | --- | --- |
| Cache miss nạp product summary | Giảm N request cùng tải nguồn | Caffeine single-flight/cache loader, Redis lease nếu cần, TTL; bảo vệ sourceVersion/generation nếu cần độ mới |
| Tính lại gợi ý theo batch | Tránh làm cùng job và giữ kết quả không bị ghi lùi | Lease giảm trùng, output sink kiểm tra fence/version, job run ID |
| Cập nhật giá từ nguồn | Không ghi đè thay đổi đã commit | Database transaction + optimistic version/CAS; cache invalidation hậu commit |
| Giữ chỗ tồn kho | Không oversell khi cạnh tranh | Database conditional update/transaction có thẩm quyền; cache chỉ phục vụ đọc tham khảo |
| Gửi email/thông báo | Tránh gửi trùng, hạn chế side effect của worker cũ | Durable job idempotency, state machine/outbox, dedup tại sink nếu hỗ trợ |
| Thanh toán/chuyển tiền | Không chấp nhận stale hoặc xử lý trùng | Ledger/transaction/idempotency tại nguồn tài chính; không dựa vào Redis lease như chứng cứ duy nhất |
| Thu hồi quyền truy cập | Không cho cache cũ quyết định quyền | Kiểm tra quyền tại nơi có bảo đảm phù hợp, event/invalidation với giới hạn trễ |

Nếu một sink bên ngoài **không hỗ trợ** version/CAS/fencing (ví dụ API gửi email đã nhận request), cần chuyển việc bảo vệ sang một **trạng thái nghiệp vụ có thẩm quyền** hoặc cơ chế idempotency của sink. Không được tuyên bố “exactly once” chỉ vì một worker đã lấy distributed lock.

## 15. Retry sau timeout: phân biệt làm lại công việc với áp dụng lại tác dụng phụ

Một tác vụ có thể timeout tại điểm đã gửi UPDATE:

```text
Worker A gửi UPDATE có sourceVersion=7
Database có thể đã commit v8
Network làm mất phản hồi
A thấy timeout
```

Nếu A gửi lại **cùng lệnh không idempotent** hoặc tính toán lại trên snapshot cũ mà không biết lần trước đã commit chưa, có nguy cơ nhân đôi tác dụng phụ. Cần:

- **Idempotency key** ở tầng command khi retry có thể tạo hành động nghiệp vụ mới.
- **Version/CAS hoặc fencing** tại sink để xử lý tác vụ đã lỗi thời.
- **Tra cứu kết quả ghi** theo operation ID/version nếu chưa rõ lần trước đã commit.
- **Backoff và retry budget** để tránh dồn tải khi lock store, Redis hoặc database đang lỗi.
- **Không dùng retry để vượt qua conflict**: nếu CAS trả 0 rows do version đổi, phải đọc lại và quyết định nghiệp vụ, không xóa điều kiện `WHERE version = ...`.

Retry của **invalidation cache** sau commit là vấn đề riêng: lặp `DEL` thường đưa key về trạng thái không tồn tại, nhưng một lệnh DEL cũ đến sau lúc key mới được nạp có thể làm tăng miss không cần thiết. Khi refresh bằng value, kiểm tra version càng quan trọng.

## 16. Tác động tới hiệu năng: lock, chờ và cache stampede

Khóa không miễn phí. Khi một key có 2.000 request cùng miss:

- Nếu tất cả cùng đọc nguồn, database có thể nhận 2.000 truy vấn và quá tải.
- Nếu một worker giữ lease và 1.999 request **chờ có giới hạn**, tải nguồn có thể giảm mạnh.
- Nếu lease hết hạn trong lúc loader vẫn chạy, worker thứ hai có thể nhận lock; có lúc **hai loader cùng chạy**, đặc biệt khi A pause lâu.
- Nếu mọi request bận chờ khóa bằng vòng `GET/SET` liên tục, Redis cũng có thể thành bottleneck.

Giải pháp phối hợp:

| Cơ chế | Giúp gì | Không tự giúp gì |
| --- | --- | --- |
| **Single-flight local** | Nhiều thread trong JVM chia sẻ một lượt tải | Không phối hợp nhiều instance |
| **Redis lease theo key** | Giảm trùng giữa các instance | Không chặn stale writer sau TTL |
| **Fencing/CAS tại nguồn** | Từ chối tác dụng phụ lỗi thời | Không giảm số lần tải nếu nhiều worker vẫn tính toán |
| **Backoff + jitter** | Giảm tranh chấp và retry storm | Không tạo thứ tự version tại nguồn |
| **TTL + admission/eviction** | Kiểm soát vòng đời entry và dung lượng | Không thay thế invalidation/source correctness |
| **Giới hạn load concurrency** | Giữ nguồn không bị bão miss | Có thể làm request chậm hoặc timeout |

Hãy đo **cache hit ratio**, **source QPS**, **p95/p99 latency**, **lock contention**, **wait time** và **stale write rejected** cùng nhau. Một thiết kế đạt hit ratio cao nhưng cho giá cũ ghi đè sau lease expiry là không đạt.

## 17. Các metric giúp phát hiện stale writer

| Metric | Câu hỏi cần trả lời |
| --- | --- |
| `lease_acquired_total` / `lease_contended_total` | Có quá nhiều worker tranh một key không? |
| `lease_expired_while_working_total` | Bao nhiêu tác vụ chạy quá TTL hoặc mất lease giữa chừng? |
| `lease_renew_success/failure_total` | Watchdog có hoạt động ổn không? |
| `work_duration_p95/p99`, `lease_ttl_ms` | TTL có quá gần tail latency thực tế? |
| `stale_fence_rejections_total` | Sink có phát hiện ghi từ token cũ không? |
| `optimistic_lock_conflicts_total` | Có bao nhiêu cập nhật dựa trên sourceVersion đã cũ? |
| `cache_refill_version_regression_total` | Reader có thử nạp value thấp hơn version hợp lệ không? |
| `lock_release_mismatch_total` | Worker có thử release khi đã mất quyền sở hữu không? |
| `lock_store_failover_total`, `token_regression_alarm` | Coordinator có nguy cơ mất thứ tự cấp token? |
| `source_load_inflight` / `source_qps` | Lock có giảm tải nguồn thực sự không? |
| `cache_hit_ratio` / `miss_ratio` / `eviction_rate` | Churn và dung lượng sau contention ra sao? |
| `api_latency_p95/p99` / `retry_queue_age` | Chờ lease và retry tăng độ trễ tới mức nào? |
| `source_cache_version_mismatch_rate` | Có dữ liệu cache cũ so với nguồn khi đối soát mẫu không? |

**Đo “rejected” khác với “violation”:** nếu sink từ chối fence 101 sau khi đã chấp nhận 102, đó là **hệ thống bảo vệ thành công**, không phải dữ liệu đã bị ghi lùi. Nên tách chỉ số *attempted stale write* và *stale write actually committed* (được xác định qua audit/đối soát).

Tránh thêm từng productId, lock key hoặc requestId đầy đủ vào label metric vì cardinality có thể tăng không kiểm soát. Để điều tra một key cụ thể, dùng trace/log lấy mẫu và hạn chế dữ liệu nhạy cảm.

## 18. Kiểm thử lỗi có điều khiển thời gian

Các test sau nên dùng **latch/fake clock/fault injection** hoặc môi trường có thể pause worker đúng thời điểm. Không chỉ chạy test tuần tự khi mọi thứ phản hồi nhanh.

| Test | Cách dựng | Điều cần chứng minh |
| --- | --- | --- |
| **Lease expires mid-work** | A acquire, đọc v7, pause vượt TTL; B acquire/commit v8; A tiếp tục | A không ghi đè v8 khi sink có CAS/fence |
| **Release nhầm holder** | A hết lease, B acquire, A gọi release | Lua compare-and-delete không xóa khóa B |
| **Renew nhầm holder** | A hết lease, B acquire, A gia hạn | Lua compare-and-PEXPIRE từ chối A |
| **Check-then-write race** | A GET thấy lease hợp lệ, pause, B acquire/commit, A UPDATE | Kiểm tra lease ở Java không thay thế source CAS |
| **Hai lệnh cấp fence rời nhau** | A acquire rồi pause trước INCR, B acquire+INCR, A INCR | Chứng minh token có thể đảo thứ tự nếu issuance không nguyên tử |
| **Failover lock store** | Đổi Redis primary khi lock/counter mới chưa replicated bền | Phát hiện/kiểm soát mất ownership hoặc token reuse theo failure model |
| **Cache stale refill** | A cache miss, load v7, pause; B commit v8+evict; A put v7 | Version/generation guard ngăn nạp bản cũ hoặc phát hiện hạn stale |
| **Read replica lag** | Cache miss sau commit v8 nhưng replica còn v7 | Loader không coi v7 là mới nếu hợp đồng yêu cầu v8 |
| **Source CAS conflict** | Hai worker đọc v7, B commit v8 trước | A update v7 trả 0 rows, không retry dữ liệu v7 |
| **Fencing 102 rồi 101** | B ghi 102 trước, A gửi 101 sau | Sink từ chối 101, không giảm lastFence |
| **Fencing trước khi 102 commit** | B nhận 102 nhưng chưa ghi, A ghi 101 | Hiểu đúng giới hạn: guard lastAcceptedFence đơn thuần có thể vẫn nhận 101 |
| **Retry không rõ kết quả** | DB commit nhưng ACK mất | Operation ID/version ngăn tác dụng phụ lặp |
| **Nhiều instance** | A/B/C dùng Redis lease, Caffeine local | Lock ownership và cache visibility không bị nhầm |
| **Stampede** | 1.000 request hit một key vừa hết TTL | Source QPS và contention nằm trong ngân sách |
| **Lock store unavailable** | Redis mất kết nối, DB vẫn hoạt động | Không thực hiện ghi không được kiểm soát khi lease mất |

### Test timeline tối thiểu

```text
Given:
  product42 = {price: 100000, version: 7}
  A obtains lock/lease, reads version 7
When:
  freeze A beyond lease TTL
  B obtains new lease, writes version 8, commits
  resume A and let A try to write based on version 7
Then:
  A's source UPDATE with expectedVersion=7 changes 0 rows
  final product version >= 8 and B's committed value is not overwritten
  no stale cache value is served contrary to freshness contract
  source QPS/retries remain within limits
```

Để chứng minh fencing, cần thử cả **A=101 sau B=102**, và kiểm tra chính xác rằng resource từ chối token cũ **bằng phép so nguyên tử ở nơi ghi**, không phải bằng một log “A không còn lock” từ Redis.

## 19. Bài tập thực hành

Một hệ thống giá chạy 4 instance Java, Caffeine L1 trên từng instance, Redis L2 với TTL 5 phút và PostgreSQL nguồn chuẩn. Một worker tính lại giá hiển thị sau khi nhận sự kiện. Redis lease theo `productId` có TTL 3 giây, source row mang `version`. Job p99 thường là 1 giây nhưng thỉnh thoảng bị pause 10 giây do hạ tầng.

**Tình huống:**

1. A giành lease với owner token ngẫu nhiên và đọc giá `version=20`.
2. A bị pause 10 giây.
3. Khóa hết hạn; B giành lease mới, đọc nguồn và commit `version=21`.
4. B evict Redis và phát thông báo tới các instance Caffeine.
5. A hồi phục, cố cập nhật giá từ snapshot v20, rồi cố put bản v20 vào Redis.

**Yêu cầu:**

1. Giải thích vì sao Redis **không nhất thiết bị lỗi** dù A và B cùng có khả năng ghi vào nguồn sau mốc T3.
2. Viết Lua pseudocode release an toàn bằng so owner token; chứng minh tại sao nó không chặn câu SQL cũ.
3. Sửa câu UPDATE của A bằng `WHERE version = :expectedVersion` và mô tả cách xử lý `0 rows`.
4. Nếu thêm fencing, mô tả token 501/502 được cấp theo thứ tự và nơi nào phải giữ `lastAcceptedFence`. Điều gì xảy ra khi B=502 đã ghi mà A=501 tới sau?
5. Chỉ ra rủi ro nếu dùng `SET NX PX` rồi `INCR` **hai lệnh rời** để lấy fencing token.
6. Với Redis cache trống sau invalidation, vì sao chỉ so `incomingVersion` với value hiện có chưa đủ để ngăn A put v20?
7. Đề xuất version floor/generation hoặc phương án khác để không chấp nhận stale refill trái hợp đồng.
8. Nếu Redis failover làm mất bộ đếm fencing, thiết kế sẽ có rủi ro gì? Cần nguồn cấp token có bảo đảm gì?
9. Nêu năm test fault injection và sáu metric để đánh giá độ đúng lẫn hiệu năng.
10. Nếu thao tác ghi là **gửi email** thay vì UPDATE có CAS, cần bổ sung giải pháp nào để không gửi lặp khi A hồi phục?

**Gợi ý:** Redis lease giảm chồng lấn thông thường, nhưng không gửi tín hiệu thu hồi tác dụng phụ tới PostgreSQL. `WHERE version = 20` phải thất bại sau khi B commit version 21. Với fencing, sink từ chối 501 khi đã chấp nhận 502; với cache, cần kiểm soát nguồn phiên bản hoặc generation ngay cả khi key vừa bị xóa. Email/API bên ngoài không hỗ trợ fencing thường cần state machine và idempotency tại nơi chịu trách nhiệm side effect.

## 20. Checklist trước khi đưa vào production

- [ ] Đã xác định chính xác tài nguyên cần bảo vệ: **database row, cache key, object storage hay API side effect**.
- [ ] Không nhầm TTL/lease với cơ chế thu hồi quyền ghi ngay lập tức của worker cũ.
- [ ] Nếu dùng Redis `SET NX PX`, mỗi lần acquire có owner token độc nhất; release và renew so owner **nguyên tử**.
- [ ] Đã kiểm tra pause, network partition và failover theo failure model thực tế.
- [ ] Không dùng `GET lock` trước `UPDATE` như bằng chứng transaction an toàn.
- [ ] Nơi nhận ghi có kiểm tra **source version/CAS** hoặc fencing theo ngữ nghĩa nghiệp vụ cần bảo vệ.
- [ ] Fencing token được cấp theo thứ tự hợp lệ **nguyên tử** và không bị cấp lại/lùi sau crash, failover hoặc restore.
- [ ] Nơi nhận ghi lưu và kiểm tra `lastAcceptedFence` trong cùng thao tác nguyên tử với dữ liệu cần bảo vệ.
- [ ] Đã hiểu giới hạn của fencing trước khi token mới được sink chấp nhận và giới hạn với side effect ngoài hệ thống.
- [ ] CAS conflict dẫn đến đọc lại/tính lại theo nghiệp vụ, không retry mù một snapshot cũ.
- [ ] Cache refill sau invalidation có version/generation guard hoặc cửa sổ stale đã được chấp nhận.
- [ ] Caffeine, Redis, Spring Cache và nguồn DB có ranh giới và trách nhiệm riêng; DB transaction không tự bao phủ lease.
- [ ] Có single-flight, backoff, timeout, giới hạn concurrency để chống cache stampede.
- [ ] Có operation idempotency khi một ghi hoặc side effect có thể bị retry sau timeout.
- [ ] Đo được lease expiry trong lúc làm việc, fence rejection, CAS conflict, source QPS, stale cache, p95/p99 và dung lượng.
- [ ] Đã thử release nhầm holder, pause quá TTL, failover, token reuse, read-fill race và multi-instance.

## Kết luận

**Khóa hết hạn giúp hệ thống phục hồi quyền làm việc, nhưng không tự vô hiệu hóa một worker cũ.** Worker có thể bị pause quá TTL, mất lease, rồi tiếp tục gửi ghi vào database hoặc Redis. Mở khóa theo owner token và gia hạn watchdog giúp quản lý lease đúng hơn nhưng không giải quyết hoàn toàn stale writer. Để bảo vệ tính đúng, **nơi nhận ghi phải kiểm soát tác dụng phụ** bằng source version/CAS, fencing token tăng đơn điệu có độ bền phù hợp hoặc transaction/constraint của nguồn có thẩm quyền. Kết hợp điều đó với invalidation, kiểm soát stale refill, giới hạn cache stampede và metric độ mới/độ trễ mới giúp cache giảm tải mà không cho công việc đã lỗi thời ghi đè trạng thái hợp lệ.
