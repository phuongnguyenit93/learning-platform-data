# Dùng khóa phân tán như bảo đảm tuyệt đối cho tính đúng đắn

## 1. Khóa phân tán giải quyết điều gì, và không giải quyết điều gì?

Trong **DATA_CACHING**, cache giúp giảm độ trễ và tải nguồn dữ liệu nhưng vẫn phải kiểm soát **tính đúng đắn, độ mới và dung lượng**. Khi nhiều JVM cùng xử lý một tài nguyên, một khóa phân tán (*distributed lock*) thường được dùng để chỉ cho một worker thực hiện một công việc tại một thời điểm: nạp cache hot key, refresh snapshot, rebuild index, hoặc chạy job định kỳ.

Lỗi thiết kế xuất hiện khi coi việc “đã lấy được lock” là bằng chứng tuyệt đối rằng **không có worker nào khác đang chạy** và mọi ghi dữ liệu của worker đó đều an toàn. Trong môi trường phân tán, một lock thường là **lease có thời hạn**. Chủ sở hữu có thể bị pause bởi GC, scheduler, container freeze, network partition hoặc process suspension; lease hết hạn trong lúc nó vẫn nghĩ mình đang sở hữu khóa. Một worker mới có thể lấy lease và bắt đầu chạy, rồi worker cũ tỉnh lại và tiếp tục ghi.

~~~text
Worker A lấy lock, lease 5 giây.
Worker A bị pause 8 giây.
Lease của A hết hạn.
Worker B lấy lock mới và ghi dữ liệu phiên bản 12.
Worker A tỉnh lại, vẫn nghĩ mình là owner và ghi phiên bản 11.
~~~

**Kết quả:** hai worker đã cùng thực thi vùng critical section theo thời gian thực; dữ liệu mới có thể bị ghi đè bởi worker cũ. Redis `SET key token NX PX ttl` giúp tạo lease nguyên tử tại Redis primary đang xử lý lệnh, nhưng **không tự bảo vệ tài nguyên cuối cùng khỏi stale owner** sau khi lease hết hạn.

Bài này giải thích cách dùng lock đúng giới hạn, phân biệt tối ưu hiệu năng với bảo đảm nghiệp vụ, và bảo vệ ghi dữ liệu bằng **fencing token, optimistic concurrency, unique constraints, idempotency và transaction tại nguồn có thẩm quyền**.

## 2. “Mutual exclusion” phải được định nghĩa theo thời gian và failure model

Trong một process đơn, mutex thường được hiểu là tại một thời điểm chỉ một thread giữ lock. Với distributed lease, cần nói rõ:

- **Safety:** không có hai thao tác được chấp nhận cùng vi phạm invariant của tài nguyên.
- **Liveness:** một worker có thể tiếp tục sau khi worker trước chết hoặc mất kết nối.
- **Lease validity:** khoảng thời gian coordinator cho rằng owner hiện tại có quyền.
- **Resource enforcement:** database/storage/service cuối cùng có từ chối thao tác từ owner cũ hay không.
- **Failure model:** hệ có thể gặp pause dài, mất packet, clock drift, failover, replication lag, duplicate request hay process crash nào?

Một lease có TTL chủ yếu hỗ trợ **liveness**: nếu owner chết, khóa có thể tự hết hạn để worker khác tiếp tục. Nhưng việc tự hết hạn cũng có nghĩa coordinator có thể cấp khóa mới trong khi owner cũ **chưa biết lease đã mất**.

Vì vậy, câu “chỉ một owner có lock” cần diễn đạt chính xác hơn: **coordinator đã cấp một lease cho một owner theo trạng thái mà nó quan sát tại thời điểm đó**. Muốn bảo vệ tài nguyên trước các owner cũ, tài nguyên phải tự xác thực quyền ghi bằng version/fencing hoặc một cơ chế đồng bộ mạnh khác.

## 3. Lease không phải quyền sở hữu vĩnh viễn

Ví dụ lock Redis:

~~~redis
SET lock:catalog:product:P42 <random-owner-token> NX PX 5000
~~~

- `NX`: chỉ đặt key khi chưa tồn tại tại node xử lý lệnh.
- `PX 5000`: key có TTL 5.000 ms; đây là lease window.
- `random-owner-token`: token ngẫu nhiên đủ khó đoán để phân biệt lần acquire.
- Kết quả thành công cho biết command được chấp nhận; timeout phía client có thể khiến **kết quả acquire chưa rõ**.

TTL phải lớn hơn thời gian thực thi thường gặp và đủ chỗ cho network/processing margin, nhưng không có TTL hữu hạn nào bảo đảm process không bị pause lâu hơn nó. Chọn 30 giây thay 5 giây chỉ **giảm xác suất** lease hết giữa lúc chạy; không loại bỏ tình huống đó.

Không dùng thời gian local `System.currentTimeMillis()` của một JVM để tự kết luận lease còn hiệu lực ở Redis. Clock wall-time có thể bị điều chỉnh; thời gian chờ trong process nên dựa trên monotonic clock, còn quyền lease do coordinator/resource protocol quyết định.

## 4. Timeline lỗi: stale owner tiếp tục sau khi lease hết hạn

~~~mermaid
sequenceDiagram
    participant A as Worker A
    participant R as Redis lock
    participant B as Worker B
    participant D as Database
    A->>R: SET lock token-A NX PX 5000
    R-->>A: OK
    A->>D: Read state version 11
    Note over A: Process pause / long GC
    Note over R: Lease A expires
    B->>R: SET lock token-B NX PX 5000
    R-->>B: OK
    B->>D: Commit version 12
    D-->>B: Success
    A->>D: Write old result version 11
    Note over D: Nếu DB không enforce version/fence, state có thể regress
~~~

Điểm quan trọng: Redis có thể đã làm đúng theo semantics của lease. B lấy khóa sau khi A hết hạn. Lỗi xảy ra vì **database nhận ghi từ A mà không biết A đã mất quyền**.

Một test chỉ assert “Redis không cấp lock thứ hai khi key đang tồn tại” sẽ PASS nhưng vẫn bỏ sót stale-owner race. Cần kiểm thử cả hành vi **resource rejects old owner**.

## 5. Acquire lock: kiểm tra kết quả và xử lý unknown outcome

Một client có thể acquire bằng:

~~~redis
SET lock:catalog:product:P42 2e1f8a... NX PX 5000
~~~

Kết quả:
- `OK`: Redis primary đã chấp nhận SET tại thời điểm xử lý.
- `nil`/không set: key đang tồn tại hoặc lệnh không acquire được theo semantics client.
- Timeout/connection reset: **không biết chắc** command đã chạy hay chưa; đừng tự coi timeout là lock free.

Nếu acquire timeout, worker không được mặc định “mình chưa giữ lock” rồi chạy critical work không kiểm tra. Nó cần một **protocol xử lý unknown outcome**: không thực thi nếu không xác nhận được ownership; retry có giới hạn hoặc dùng owner token để kiểm tra trạng thái theo cách an toàn. Nếu client retry cùng lệnh với token mới, request trước có thể đã thành công và để lại lease không được worker nhận diện; điều này có thể gây lock leak đến TTL, nhưng vẫn an toàn hơn chạy không có quyền.

Một thiết kế thực tế:
1. Sinh owner token ngẫu nhiên **mới cho mỗi lần acquire attempt**.
2. Gửi `SET NX PX` với deadline ngắn.
3. Chỉ bước vào critical path khi nhận xác nhận thành công rõ ràng.
4. Nếu outcome unknown, không chạy; chờ lease hết hạn hoặc reconciliation theo protocol.
5. Ghi metrics cho `acquired`, `contended`, `timeout/unknown`, `released` và thời gian chờ.

Không dùng boolean `locked=true` local để thay thế xác nhận từ coordinator.

## 6. Release lock: không DEL mù theo tên khóa

Một lỗi nghiêm trọng:

~~~redis
DEL lock:catalog:product:P42
~~~

Giả sử A có lease, lease hết hạn, B đã acquire cùng key. A tỉnh lại và chạy `DEL`; nó có thể xóa **lock của B**. Cả hai worker sau đó có thể cùng tin mình được phép làm việc.

Dùng owner token và compare-and-delete nguyên tử:

~~~lua
-- Chỉ owner có đúng token hiện tại mới được xóa lock.
if redis.call("GET", KEYS[1]) == ARGV[1] then
    return redis.call("DEL", KEYS[1])
end
return 0
~~~

Gọi script với:
- `KEYS[1]`: lock key.
- `ARGV[1]`: token owner của lần acquire hiện tại.

So sánh và DEL nằm trong cùng một Lua script, nên một command khác không chen vào giữa hai bước tại Redis node xử lý script. Kết quả `0` có nghĩa token không còn là owner hiện tại; **không phải lỗi cần xóa tiếp bằng DEL mù**.

Compare-and-delete bảo vệ việc release nhầm lock của owner mới. Nó **không ngăn A ghi DB sau khi lease hết hạn**. Release safety và resource-write safety là hai vấn đề riêng.

## 7. Gia hạn lease: chỉ gia hạn nếu vẫn là owner

Nếu công việc có thời gian dài, client có thể cần renew trước khi TTL hết. Không được gọi `PEXPIRE lock-key ttl` mù: A có thể đã mất lease, B đã acquire, và A vô tình gia hạn lease của B.

Một Lua script gia hạn có kiểm tra token:

~~~lua
if redis.call("GET", KEYS[1]) == ARGV[1] then
    return redis.call("PEXPIRE", KEYS[1], ARGV[2])
end
return 0
~~~

- `ARGV[1]`: owner token.
- `ARGV[2]`: TTL mới tính bằng milliseconds.
- Chỉ renew khi key vẫn chứa token của caller.
- Nếu trả `0`, owner phải coi lease **đã mất**, dừng công việc có thể dừng được và không publish kết quả như owner hợp lệ.

Tuy nhiên, renew có giới hạn:
- Process có thể pause lâu hơn TTL và không kịp gửi heartbeat.
- Network có thể mất response sau khi renew đã chạy.
- Một watchdog trong cùng JVM không chạy khi process/container bị freeze.
- Renew quá sát expiry khiến một jitter nhỏ làm lease mất.
- Renew vô hạn có thể khiến worker lỗi nhưng vẫn giữ lock, làm giảm liveness.

Đặt **renew interval, operation deadline và maximum lease duration** rõ. Nếu công việc không thể dừng an toàn sau khi mất lease, resource-side fencing vẫn cần thiết.

## 8. Owner token khác fencing token

Hai token thường bị nhầm:

| Token | Mục đích | Có tính thứ tự không? | Bảo vệ điều gì? |
| --- | --- | --- | --- |
| **Owner token** ngẫu nhiên | Xác định ai được phép release/renew lease hiện tại | Không | Không xóa/renew lock của owner khác |
| **Fencing token** đơn điệu | Xác định thế hệ/quyền ghi mới hơn | Có, tăng dần | Resource từ chối thao tác của owner cũ |

Ví dụ:
- A lấy lease với owner token `random-A`, fencing token 41.
- A pause và lease hết.
- B lấy lease với owner token `random-B`, fencing token 42.
- B ghi resource với fence 42.
- A tỉnh lại và gửi fence 41.
- Resource từ chối 41 vì đã chấp nhận 42.

**Owner token không thay fencing token:** một chuỗi UUID không cho database biết token nào mới hơn. So sánh lexicographic UUID hoặc timestamp local không tạo được một thứ tự đáng tin cậy qua process/clock/failover.

## 9. Fencing token phải đơn điệu từ một authority phù hợp

Fencing token phải được cấp bởi một nguồn có thể tạo thứ tự tăng dần đáng tin cậy cho **tài nguyên hoặc phạm vi cần bảo vệ**. Các lựa chọn tùy kiến trúc:

- Sequence/counter trong database có transaction và semantics đã xác minh.
- Một coordinator/consensus system cung cấp linearizable monotonic revision.
- Một service quản lý lease và fencing với bảo đảm durability/failover rõ ràng.

**Không mặc định Redis `INCR` là fencing token bền vững qua mọi failover.** Redis replication thường bất đồng bộ; một counter increment được ACK trên primary nhưng chưa replicate có thể mất khi failover, khiến token mới thấp hơn hoặc trùng token cũ. Nếu dùng Redis làm token authority, cần chứng minh persistence/replication/failover assumptions và resource-side validation; không suy tính đơn điệu chỉ từ lệnh `INCR` nguyên tử trên một primary.

Token nên được cấp trong cùng authority scope mà resource có thể kiểm tra. Nếu mỗi product cần thứ tự riêng, có thể dùng counter theo product hoặc một sequence toàn hệ; tradeoff là contention/cardinality. Dùng sequence toàn cục thường dễ so sánh nhưng có thể thành điểm nóng; partition counter cần bảo đảm resource không so các token từ hai domain khác nhau.

## 10. Resource phải từ chối fencing token cũ

Fencing chỉ có tác dụng nếu **tài nguyên nhận ghi kiểm tra token**. Nếu worker lấy fencing token rồi gọi một API downstream không hiểu token, downstream vẫn có thể nhận ghi từ owner cũ.

Một bảng lưu token cuối cùng đã chấp nhận:

~~~sql
CREATE TABLE protected_resource (
    resource_id       VARCHAR(100) PRIMARY KEY,
    value             TEXT NOT NULL,
    last_fencing_token BIGINT NOT NULL
);
~~~

Một transaction có thể cập nhật theo nguyên tắc:

~~~sql
UPDATE protected_resource
SET value = :new_value,
    last_fencing_token = :fencing_token
WHERE resource_id = :resource_id
  AND last_fencing_token < :fencing_token;
~~~

- Nếu update count là 1, token mới hơn đã được chấp nhận.
- Nếu update count là 0, token không còn mới hơn hoặc resource không tồn tại; caller phải phân biệt bằng read/logic phù hợp.
- Compare và update diễn ra trong cùng statement/transaction để tránh race giữa kiểm tra và ghi.

Ví dụ này giả định **mỗi critical write nhận fencing token tăng nghiêm ngặt** và một token chỉ được dùng cho một lần publish được bảo vệ. Nếu một owner cần nhiều writes trong cùng lease, thiết kế thêm operation sequence/idempotency hoặc policy cho phép cùng fence nhưng serialize theo owner; không tự đổi `<` thành `<=` mà chưa phân tích replay/concurrent requests.

Fencing token bảo vệ thứ tự ghi; nó **không tự thay các business constraints** như không cho số dư âm, không oversell tồn kho hoặc không tạo đơn trùng.

## 11. Database constraint và optimistic concurrency thường là hàng rào correctness mạnh hơn

Với dữ liệu nghiệp vụ, database thường là nơi phù hợp để cưỡng chế invariant:

~~~sql
UPDATE inventory
SET available = available - :quantity,
    version = version + 1
WHERE sku = :sku
  AND available >= :quantity
  AND version = :expected_version;
~~~

Nếu update count bằng 1, transaction đã giữ hàng theo điều kiện. Nếu bằng 0, tồn kho không đủ hoặc version đã thay đổi; ứng dụng đọc lại/phân loại xung đột. Cần thêm transaction/constraints thích hợp cho các thao tác nhiều rows.

Các hàng rào khác:
- `UNIQUE(order_id, request_id)` chống tạo đơn trùng khi retry.
- Foreign key/check constraints bảo vệ quan hệ và giá trị hợp lệ.
- Optimistic version `WHERE version=:expected` ngăn lost update.
- Atomic `UPDATE ... WHERE available >= quantity` ngăn oversell ở nguồn.
- Transaction isolation/locking của DB bảo vệ invariant nhiều bản ghi theo schema phù hợp.
- Idempotency key gắn với command giúp retry cùng nghiệp vụ không tạo side effect lần hai.

Distributed lock có thể giảm cạnh tranh hoặc tuần tự hóa job, nhưng **database constraints/transaction vẫn phải giữ invariant nếu lock bị mất, duplicate worker chạy hoặc request được replay**.

## 12. Lock để chống cache stampede khác lock bảo vệ nghiệp vụ

| Mục tiêu | Ví dụ | Mức correctness cần có |
| --- | --- | --- |
| **Giảm duplicate work** | 100 requests cùng MISS một product detail | Có thể chấp nhận nhiều loader trong tình huống lease lỗi, miễn source chịu tải và stale write được chặn |
| **Bảo vệ refresh** | Một worker refresh hot snapshot | Version/freshness guard và conditional publish |
| **Tuần tự hóa job** | Rebuild report theo partition | Idempotent output, checkpoint và fencing nếu có side effects |
| **Bảo vệ inventory/payment** | Giữ hàng, trừ tiền, cấp quyền | DB/source invariant, transaction, idempotency; lock chỉ là hỗ trợ |
| **Leader election** | Một worker chạy scheduler | Fencing và resource validation; không dựa vào local boolean |

Nếu dùng lock chỉ để **single-flight cache load**, việc đôi khi hai workers cùng nạp có thể chỉ tốn thêm DB reads. Nhưng nếu hai loader trả hai source versions khác nhau và worker cũ ghi sau, correctness vẫn bị ảnh hưởng. Hãy bảo vệ cache fill bằng source version/generation hoặc compare-and-set.

Đừng áp distributed lock cho mọi GET; lock per request có thể tạo bottleneck và queueing. Với Caffeine, dùng loader/coalescing trong một JVM nếu đủ; distributed coordination chỉ thêm khi số liệu chứng minh cần thiết.

## 13. Cache stampede lock: mô hình thực thi có giới hạn

Một pseudo flow:

~~~text
read cache key
  HIT -> return value
  MISS:
    try acquire short lease for this key
      acquired:
        re-read cache (another worker may have filled it)
        if HIT -> release and return
        load source with deadline
        publish only if source version/generation is still valid
        release using compare-and-delete token
      not acquired:
        wait briefly with jitter and re-read cache
        if deadline reached:
          use eligible bounded-stale value or fail fast
~~~

**Bắt buộc re-read cache sau khi acquire lock.** Trong lúc worker chờ, worker khác có thể đã load và fill. Nếu không re-read, owner mới vẫn gọi DB thừa.

Các giới hạn:
- Lock wait có deadline; không chờ vô hạn.
- Loader có timeout và source bulkhead.
- Nếu lock timeout/unknown, không mặc định được phép chạy critical section.
- Owner release phải compare token.
- Lease hết trong lúc load thì worker có thể mất ownership; cache publish phải có version/fence.
- Waiters dùng jitter để tránh đồng loạt polling Redis.
- Có giới hạn số waiters hoặc load fallback; không tạo hàng nghìn threads đang chờ cùng key.

Đối với dữ liệu public có policy stale, có thể **serve stale while one worker refreshes**; phải phân biệt soft expiry và hard expiry, và không áp cho permission/checkout/số dư.

## 14. Lock scope và key design

Lock key phải đại diện **đúng tài nguyên cần tuần tự hóa**:

~~~text
lock:cache-fill:productDetailV3:<tenantScope>:<productId>
lock:refresh:catalogSearchPageV5:<queryFingerprint>
lock:inventory-reservation:<sku>
~~~

Không dùng một lock global cho toàn service nếu chỉ một product hot; điều đó tạo contention không cần thiết. Ngược lại, nếu invariant là **tổng số lượng tồn kho của một warehouse**, lock theo từng SKU có thể không bảo vệ cập nhật tổng warehouse capacity; scope phải phản ánh invariant thật.

- Canonicalize key giống source identity; normalize case/encoding/locale có chủ đích.
- Bao gồm tenant/scope nếu resource phân biệt tenant.
- Không dùng raw email/token/PII trong Redis lock key.
- HMAC/opaque digest giúp giảm lộ dữ liệu nhưng không thay authorization.
- Nếu dùng Redis Cluster và Lua/transaction trên nhiều keys, hiểu **hash slot**; các keys liên quan có thể cần hash tag có kiểm soát.
- Đặt TTL, lock namespace và owner theo catalog để vận hành dễ quan sát.
- Không để request tự chọn lock name/tenant scope chưa được xác thực.

## 15. Redis failover: lock key và counter có thể mất trạng thái đã ACK

Redis replication thường bất đồng bộ. Một primary có thể ACK `SET lock ... NX PX` hoặc `INCR fence`, nhưng write chưa tới replica được promote. Sau failover, lock key/counter đã ACK có thể không còn trong state mới.

~~~text
Primary P:
  A SET lock=token-A NX PX 5000 -> ACK
  (replication chưa chuyển tới replica R)

P lỗi.
R được promote nhưng không có lock token-A.
B SET lock=token-B NX PX 5000 -> ACK

A vẫn nghĩ lease của mình còn.
B cũng nghĩ đã acquire.
~~~

**Một lệnh Redis atomic trên primary không đồng nghĩa một grant durable trên mọi failover.** Cần xem:
- Topology standalone, Sentinel hay Cluster.
- Replication lag và failover behavior.
- Persistence (AOF/RDB) và durability objective.
- Driver retry/unknown outcomes.
- Lock key và fencing counter có cùng durability/authority không.
- Resource có từ chối stale owner không.

Nếu dùng Redis lock cho **cache stampede**, duplicate loaders có thể là tradeoff hiệu năng chấp nhận được khi cache fill được version-guard và nguồn chịu tải. Nếu dùng lock để bảo vệ **tiền, tồn kho, quyền hoặc side effects không lặp**, Redis lease đơn lẻ không nên là hàng rào correctness duy nhất.

## 16. Redlock và các coordinator khác: hiểu đúng giả định

**Redlock** là thuật toán acquire lease qua nhiều Redis masters độc lập và cần quorum. Nó cố giảm phụ thuộc vào một primary duy nhất, nhưng tính an toàn vẫn phụ thuộc vào assumptions về độc lập các masters, thời gian acquire, clock drift, network delay, lease validity và cách client dừng khi mất thời gian hợp lệ.

Không kết luận:
- “Dùng Redlock là tuyệt đối an toàn trước mọi pause/network partition.”
- “Có quorum nghĩa stale process không thể tỉnh lại và ghi.”
- “Lock TTL chưa hết theo đồng hồ local nghĩa resource chắc chắn còn lease.”
- “Redlock thay database transaction/constraint.”

Các coordinator dựa trên consensus/linearizability (ví dụ etcd/ZooKeeper theo semantics của từng primitive) có thể cung cấp **thứ tự grant/revision và lease/session mạnh hơn** so với một Redis primary. Nhưng process vẫn có thể bị pause sau khi lease hết, rồi tiếp tục chạy code. Resource cuối cùng vẫn cần **fencing/revision validation** nếu stale operation có thể làm hỏng dữ liệu.

Chọn coordinator dựa trên failure model và vận hành thực tế: availability khi quorum mất, lease/session semantics, fencing token, durability, topology, client support và khả năng phục hồi. **Không dùng tên sản phẩm làm bằng chứng correctness**; đọc guarantee cụ thể và test failure modes.

## 17. Cấp fencing token cùng lần grant, không cấp muộn tùy tiện

Một lỗi tinh vi: worker lấy lease Redis, pause, lease hết hạn; sau khi tỉnh lại nó mới xin một số sequence lớn hơn worker mới. Khi đó worker cũ có thể cầm **token số lớn hơn** dù lease đã hết.

Fencing token phải được tạo **gắn với grant có thứ tự** từ coordinator phù hợp. Worker chỉ được coi mình có quyền sau khi nhận cả grant và token hợp lệ theo protocol. Nếu coordinator và resource không chia sẻ một cơ chế atomic/linearizable phù hợp, phải nêu rõ khoảng race còn lại.

Một mô hình khái niệm:

~~~text
coordinator.grant(resource):
  atomically:
    if no valid lease:
      generation = next_monotonic_generation(resource)
      owner = new_owner
      lease = bounded_expiry
      return {owner, generation, lease_deadline}
    else:
      return CONTENDED
~~~

Đây là **mô hình contract**, không phải Redis command chạy trực tiếp. Nếu hiện thực bằng Redis Lua `INCR + SET NX PX`, hai keys phải ở cùng Redis Cluster hash slot và script phải atomic tại primary; vẫn phải đánh giá **failover có thể làm mất counter/lease đã ACK**. Một Redis counter không tự trở thành monotonic durable authority.

Không xin fencing token ở một bước độc lập **sau khi** worker đã bắt đầu critical section. Không tự tăng token local bằng timestamp, process ID hoặc random UUID.

## 18. Fencing bảo vệ trong phạm vi nào — và cửa sổ còn lại

Một resource lưu `last_fencing_token` có thể từ chối token thấp hơn token đã chấp nhận. Ví dụ:

~~~text
A được cấp generation 41.
A pause, lease hết.
B được cấp generation 42.
B đăng ký/ghi generation 42 tại resource.
A tỉnh lại và gửi generation 41.
Resource từ chối 41 vì 41 < 42.
~~~

Điểm mấu chốt: **resource phải biết generation 42 trước khi cho B bắt đầu side effects được bảo vệ**, và việc đăng ký generation phải nằm trong protocol đủ mạnh so với lock grant.

Nếu B chỉ vừa lấy lease 42 nhưng chưa đăng ký token ở resource, A có thể gửi một write 41 đến resource trước khi resource biết 42. Fencing thuần kiểu “so với token cuối cùng đã thấy” chỉ đảm bảo từ chối owner cũ **sau khi token mới hơn đã được ghi nhận tại resource**. Không được quảng bá nó như thu hồi tức thì trong mọi interleavings.

Nếu cần correctness nghiêm ngặt:
- Để **resource có thẩm quyền tự cấp/đăng ký generation** trong cùng transaction với quyền điều phối.
- Hoặc resource kiểm tra một **linearizable current epoch/lease** tại mỗi thao tác được bảo vệ.
- Hoặc dùng transaction/row lock/constraint của chính database cho critical mutation.
- Chỉ dùng Redis lease như optimization/serialization hỗ trợ, không thay nguồn quyết định.

Đây là lý do fencing tốt hơn owner UUID nhưng vẫn **không phải phép màu** nếu token authority, resource registration và business write không được phối hợp đúng.

## 19. Ví dụ bảo vệ bằng transaction tại database

Nếu cả lock state và business data nằm trong cùng database, một transaction có thể dùng row/record làm điểm tuần tự hóa. Ví dụ inventory:

~~~sql
BEGIN;

UPDATE inventory
SET available = available - :quantity,
    version = version + 1
WHERE sku = :sku
  AND available >= :quantity
  AND version = :expected_version;

-- Ứng dụng kiểm tra affected rows = 1.
-- Nếu bằng 0: ROLLBACK và trả conflict/insufficient stock.

INSERT INTO reservation(order_id, sku, quantity, request_id)
VALUES (:order_id, :sku, :quantity, :idempotency_key);

COMMIT;
~~~

Ví dụ minh họa này cần unique constraint `UNIQUE(request_id)` hoặc `UNIQUE(order_id, sku, request_id)` phù hợp business key, và transaction error handling. Không insert reservation nếu update không thành công. Có thể dùng `SELECT ... FOR UPDATE` khi cần đọc rồi kiểm tra nhiều trường, nhưng giữ transaction ngắn và hiểu isolation/deadlock.

Ở đây **database là nơi enforce** available không âm và version không lost update. Một Redis lock có thể giảm contention giữa workers, nhưng nếu lock hết hạn và hai workers chạy, database vẫn bảo vệ invariant.

Nếu cần phối hợp side effects ngoài DB (gửi email, gọi payment gateway), dùng **outbox/inbox, idempotency key và state machine**; transaction DB không thể rollback một HTTP call đã hoàn tất ở hệ khác.

## 20. Optimistic concurrency: nhiều trường hợp không cần distributed lock

Ví dụ entity có `version`:

~~~sql
UPDATE product
SET price_minor = :new_price,
    version = version + 1
WHERE tenant_id = :tenant_id
  AND product_id = :product_id
  AND version = :expected_version;
~~~

- A và B cùng đọc version 7.
- A update với expected 7 thành version 8.
- B update với expected 7 có affected rows = 0; B phải reload và xử lý conflict.
- Không có stale write v7 ghi đè v8.

Optimistic locking phù hợp khi contention không quá cao và thao tác có thể retry/recompute. Nếu update nhiều rows, phải đảm bảo tất cả invariant được kiểm tra trong transaction; một version duy nhất của entity không bảo vệ tổng hợp nhiều entities nếu invariant vượt phạm vi đó.

**Distributed lock không tự giải quyết conflict semantics:** khi B chờ lock rồi chạy với dữ liệu đọc từ trước khi chờ, nó có thể dùng stale input. Re-read/revalidate sau acquire hoặc dùng expected version trong DB.

## 21. Idempotency: lock không biến retry thành exactly-once

Giả sử worker giữ lock, gọi payment provider, provider đã charge thành công nhưng response bị mất. Worker timeout, lease hết, worker khác lấy lock và retry. Nếu không có idempotency key, người dùng có thể bị charge hai lần dù lock từng hoạt động đúng.

Một thiết kế:
- Mỗi **business command** có idempotency key ổn định từ caller/request scope.
- Lưu command status/result với unique constraint tại source of truth.
- Downstream API nhận cùng idempotency key nếu hỗ trợ.
- Retry cùng command trả lại kết quả đã lưu, không thực hiện side effect lần hai.
- Ghi outbox/state transition trong transaction, consumer xử lý at-least-once có deduplication.

~~~sql
CREATE TABLE processed_command (
    idempotency_key VARCHAR(160) PRIMARY KEY,
    status          VARCHAR(30) NOT NULL,
    result_payload  TEXT
);
~~~

Đây là schema tối giản minh họa; cần thiết kế trạng thái `IN_PROGRESS`, `SUCCEEDED`, retry/recovery và retention. **Lock có thể giảm hai workers cùng bắt đầu**, nhưng unique/idempotency state mới giúp chống duplicate command khi lease/retry/failover xảy ra.

## 22. Lock renewal thất bại: worker phải dừng thế nào?

Nếu renew trả `0`, timeout hoặc không xác nhận được owner token:
1. Dừng khởi động side effects mới.
2. Nếu có thể hủy operation đang chạy, cancel; nhưng không giả định hủy HTTP future sẽ undo remote side effect.
3. Không publish kết quả cache mới nếu chưa kiểm tra version/fence.
4. Ghi `lease_lost` hoặc `renew_unknown` metrics riêng.
5. Thực hiện cleanup chỉ khi idempotent và không tác động tài nguyên của owner mới.
6. Chuyển kết quả về reconciliation/retry có idempotency nếu side effect đã xảy ra nhưng ACK mất.

**Không** tiếp tục chạy chỉ vì local timer nghĩ TTL còn. Nếu renewal network timeout, coordinator có thể đã gia hạn nhưng response mất; worker vẫn phải hành xử bảo thủ vì không thể chứng minh lease còn.

## 23. Deadlock, lock convoy và starvation

Distributed lock tạo thêm failure modes về liveness:

- **Deadlock:** hai locks lấy sai thứ tự (A→B và B→A), hoặc owner chết nhưng lease không expire do TTL không được thiết kế đúng.
- **Lock convoy:** nhiều waiters xếp hàng, sau khi owner release tất cả cùng thức dậy tranh lock.
- **Starvation:** một worker liên tục thua retry/jitter hoặc hot key luôn có caller ưu tiên hơn.
- **Priority inversion:** một job dài/ít ưu tiên giữ lock trong lúc request quan trọng chờ.
- **Global contention:** một lock key quá rộng khiến các tài nguyên độc lập bị tuần tự hóa.

Biện pháp:
- Tránh giữ nhiều distributed locks cùng lúc; nếu bắt buộc, định nghĩa thứ tự lock toàn hệ.
- Có bounded wait/deadline, randomized exponential backoff và max attempts.
- Dùng queue/partitioned worker nếu cần thứ tự công bằng thay vì lock polling.
- Lock scope theo tài nguyên thực, tránh một lock global.
- Đặt lease phù hợp và renew có giới hạn; theo dõi lock hold/wait duration.
- Tách critical section ngắn khỏi network calls dài khi có thể.
- Không ngủ/block threads vô hạn trong servlet/request executor.

**Lock TTL hết hạn không phải bằng chứng worker đã cleanup xong**. Nếu worker thực hiện side effect ngoài DB, cần operation state/reconciliation.

## 24. Khóa theo nhiều tài nguyên và Redis Cluster hash slots

Một nghiệp vụ có thể cần khóa hai tài nguyên (ví dụ hai tài khoản khi chuyển tiền). Nếu acquire theo thứ tự khác nhau, deadlock có thể xảy ra. Định nghĩa thứ tự canonical (ví dụ account ID tăng dần) để mọi worker acquire cùng thứ tự, hoặc dùng một transaction/primitive của nguồn có thẩm quyền.

Trong Redis Cluster, Lua script/MULTI liên quan nhiều keys cần tuân theo hash slot constraints. Ví dụ:

~~~text
lock:{account-42}:owner
fence:{account-42}:counter
~~~

Hash tag `{account-42}` giúp hai keys vào cùng slot trong Redis Cluster. Nhưng **không gom mọi accounts vào cùng một hash tag** chỉ để script dễ viết; điều đó tạo hot slot và giảm phân tán.

Với transfer giữa account-42 và account-99, hai locks có thể ở hai slots. Không có transaction atomic xuyên slot theo cách đơn giản; cân nhắc **database transaction** hoặc một coordinator hỗ trợ primitive phù hợp, không ghép hai Redis locks rồi tuyên bố transfer atomic.

## 25. Cache refresh: lock không đảm bảo value được publish đúng version

Một worker có thể lấy refresh lock cho product P42, load v8, nhưng trong lúc load:
- Writer commit v9.
- Invalidation/generation chuyển sang v9.
- Worker refresh v8 hoàn tất và PUT vào key hiện hành.

Dù lock chưa hết hạn, snapshot v8 có thể đã cũ trước khi publish. **Không phải mọi stale write đều do lock expiry**; source thay đổi trong critical section cũng có thể tạo race.

Một refresh protocol an toàn hơn:
1. Capture source/index generation trước khi load.
2. Load snapshot có version rõ.
3. Trước publish, xác nhận generation vẫn tương thích.
4. Cache fill bằng versioned key hoặc conditional publish/fence.
5. Nếu generation đã đổi, bỏ kết quả cũ và enqueue/retry refresh mới trong budget.
6. Invalidate và publish event theo version monotonic/idempotent.

~~~text
Capture generation g8.
Load snapshot v8.
Source commit v9; active generation becomes g9.
Loader v8 tries publish.
Guard sees g9 != g8 -> reject stale fill.
Next loader captures g9 and publishes v9.
~~~

Lock giúp giảm nhiều refresh cùng lúc; **generation/version check bảo vệ freshness**. Hai cơ chế có mục tiêu khác nhau và cần được test độc lập.

## 26. Cache lock outage: chọn stale, fallback hay fail fast theo data class

Nếu Redis lock coordinator down, một cache loader có thể:
- **Skip lock** và nạp nguồn (chỉ khi source budget cho phép và duplicate loads an toàn).
- **Wait/retry** trong deadline ngắn.
- **Serve stale** nếu dữ liệu public và nằm trong hard stale budget.
- **Fail fast** khi không thể chứng minh kết quả đúng hoặc nguồn quá tải.

Không dùng một policy cho mọi region:

| Data class | Lock coordinator lỗi | Hướng xử lý |
| --- | --- | --- |
| Public product description | Có thể cho duplicate read/load có giới hạn | Source bulkhead, stale policy |
| Search result | Có thể chấp nhận index lag đã công bố | Generation guard, bounded fallback |
| Feature flag khẩn cấp | Phụ thuộc khả năng rollback | Authoritative config/version |
| Permission/entitlement | Không chấp nhận stale sau revoke | Authoritative authorization/fail closed |
| Checkout inventory | Không dùng lock cache làm quyết định | DB reservation/atomic invariant |
| Balance/payment | Không dùng stale/cache lock để commit | Authoritative ledger/idempotency |

**Nếu bỏ lock trong outage**, cần chống source stampede bằng concurrency limit/rate limit. Không mặc định 100% callers đều có thể bỏ lock cùng lúc.

## 27. Ví dụ Spring Data Redis: acquire và release đúng owner token

Một adapter tối giản có thể dùng Spring Data Redis `RedisTemplate`:

~~~java
public final class RedisLeaseLock {
    enum LockAttempt { ACQUIRED, CONTENDED, UNKNOWN }

    private static final DefaultRedisScript<Long> RELEASE_SCRIPT =
            new DefaultRedisScript<>("""
                if redis.call("GET", KEYS[1]) == ARGV[1] then
                    return redis.call("DEL", KEYS[1])
                end
                return 0
                """, Long.class);

    private final StringRedisTemplate redis;

    public RedisLeaseLock(StringRedisTemplate redis) {
        this.redis = redis;
    }

    public LockAttempt tryAcquire(
            String key, String ownerToken, Duration lease) {
        Boolean acquired = redis.opsForValue()
                .setIfAbsent(key, ownerToken, lease);
        if (acquired == null) {
            return LockAttempt.UNKNOWN;
        }
        return acquired ? LockAttempt.ACQUIRED : LockAttempt.CONTENDED;
    }

    public boolean release(String key, String ownerToken) {
        Long deleted = redis.execute(
                RELEASE_SCRIPT, List.of(key), ownerToken);
        return Long.valueOf(1).equals(deleted);
    }
}
~~~

Đây là **mã minh họa**, cần imports, cấu hình serializer của `StringRedisTemplate`, Spring Data Redis version có overload `setIfAbsent(key,value,Duration)`, script resource và exception policy phù hợp. Không copy nguyên vào production mà chưa kiểm tra API/driver/cluster setup.

Các điểm cần hiểu:
- `ACQUIRED`: Redis xác nhận lệnh SET NX đã thành công.
- `CONTENDED`: lệnh trả về không acquire được vì key đang tồn tại.
- `UNKNOWN`: adapter nhận kết quả không xác định (ví dụ response rỗng trong execution mode đặc biệt); không được coi là `CONTENDED`.
- Exception/timeout: **unknown outcome**; caller không được vào critical path. Production API phải phân biệt `CONTENDED`, `ACQUIRED`, `UNKNOWN` thay vì gộp mọi trường hợp false.
- Release script chỉ xóa đúng token; `false` khi release có thể là lease đã hết/owner đã mất.
- Code này **không cấp fencing token**, không kiểm tra business version và không chống stale writes vào database.

Một wrapper production cần thêm deadline, metrics, error taxonomy, cancellation/lease-lost handling, bounded retry, owner token generator an toàn, và protocol resource-side. Đừng đặt `tryAcquire` quanh business method rồi tuyên bố invariant đã được bảo vệ.

## 28. Mẫu gọi lock: re-read, deadline, release và resource guard

Pseudo Java:

~~~java
String token = secureRandomOwnerToken();
LockResult result = lockClient.acquire(lockKey, token, lease, deadline);

if (result != LockResult.ACQUIRED) {
    return handleContendedOrUnknown(result, deadline);
}

try {
    // Bắt buộc đọc lại vì một worker trước có thể đã fill cache.
    ProductSnapshot cached = cache.getIfPresent(cacheKey);
    if (cached != null && isUsable(cached)) {
        return cached;
    }

    SourceSnapshot source = repository.loadWithVersion(productId);

    // Guard phải được thực thi tại nơi publish/resource có thẩm quyền.
    return cachePublisher.publishIfCurrent(
            cacheKey, source, capturedGeneration);
} finally {
    lockClient.releaseIfStillOwner(lockKey, token);
}
~~~

`LockResult`, `SourceSnapshot`, `capturedGeneration` và `publishIfCurrent` là abstractions minh họa, không phải API sẵn có. Nếu `acquire` unknown, caller không được vào `try`. Nếu process pause khiến lease hết sau acquire, `finally` có thể không chạy đúng lúc; **resource guard mới bảo vệ stale owner**.

Một pattern dễ mắc lỗi là giữ lock trong lúc gọi nhiều dịch vụ mạng dài. Điều này làm lease dễ hết, tăng contention và khó hủy side effects. Hãy tách:
- Tính toán/read-only work ngoài critical section nếu có thể.
- Phần kiểm tra invariant và commit trong transaction ngắn tại source.
- Cache publish sau commit theo version/generation.
- Cleanup/release idempotent.

## 29. Vì sao Redisson watchdog không phải bảo đảm tuyệt đối?

Một số client/library như Redisson cung cấp cơ chế tự gia hạn lease/watchdog trong khi client còn hoạt động. Nó giúp tránh TTL hết trong tác vụ dài **khi watchdog có thể tiếp tục chạy và kết nối tới coordinator**.

Nhưng vẫn có các failure modes:
- JVM stop-the-world GC dài hơn lease.
- Container/VM bị suspend hoặc CPU starvation.
- Network partition làm renew không đến coordinator.
- Redis failover làm thay đổi lock state.
- Client process bị kill hoặc watchdog executor không chạy.
- Worker tỉnh lại và tiếp tục side effect sau khi lease đã hết.

Watchdog có thể giảm một số rủi ro vận hành và tăng liveness, nhưng **không chứng minh stale owner không thể ghi**. Nếu dùng thư viện lock, vẫn cần đọc semantics cụ thể của version, lease/watchdog, fair lock, reentrancy, interruption, fencing support và failover; không suy guarantee từ tên API.

## 30. Chọn primitive theo invariant, không theo thói quen

| Nhu cầu | Primitive thường phù hợp | Vì sao |
| --- | --- | --- |
| Gom nhiều cache MISS cùng JVM | Caffeine loader/compute/single-flight | Không cần network coordination |
| Giảm duplicate cache fill giữa replicas | Redis lease + versioned/conditional cache publish | Có thể chấp nhận duplicate khi lock failure nếu nguồn chịu tải |
| Cập nhật một row có version | Optimistic locking/conditional UPDATE | DB enforce ngay nơi lưu |
| Trừ tồn kho/giữ chỗ | DB transaction + check/unique constraint | Invariant được cưỡng chế tại source |
| Nhiều rows cùng invariant | Transaction/DB locking/isolation phù hợp | Một lock Redis không tạo DB transaction |
| Scheduler leader | Lease + fencing/checkpoint/idempotent job | Worker cũ có thể tỉnh lại |
| Phối hợp nhiều service | Consensus coordinator/revision + resource fencing | Có thứ tự grant rõ hơn |
| Payment/side effect ngoài DB | Idempotency + outbox/inbox/state machine | Lock không tạo exactly-once |

**Không phải mọi critical section đều cần distributed lock.** Nếu một atomic SQL statement hoặc unique constraint bảo vệ invariant, thêm Redis lock có thể tạo thêm một dependency, timeout, deadlock và failure mode mà không tăng correctness.

Ngược lại, một lock có thể hữu ích để **giảm cạnh tranh**, gom công việc đắt hoặc giới hạn một job trong một partition; hãy mô tả nó là optimization/coordination và để resource bảo vệ tính đúng đắn.

## 31. Failure matrix: điều gì xảy ra khi lock bị lỗi?

| Failure | Coordinator có thể thấy | Worker có thể thấy | Rủi ro | Cách xử lý |
| --- | --- | --- | --- | --- |
| Owner process crash | Lease còn tới TTL rồi hết | Process biến mất | Liveness delay | TTL hợp lý, retry bounded |
| Long GC/pause | Lease hết và cấp owner mới | A tỉnh lại nghĩ còn quyền | Stale owner | Fencing/resource guard |
| Acquire ACK mất | SET có thể đã thành công | Timeout/unknown | Worker chạy không khóa hoặc lock leak | Không vào critical path khi unknown |
| Release ACK mất | DEL có thể đã chạy | Timeout | Lock có thể đã free | Compare-token, không DEL mù |
| Renew timeout | Renew có thể thành công hoặc không | Không xác nhận lease | Tiếp tục quá quyền | Hành xử bảo thủ, stop side effects |
| Redis primary failover | Lock/counter có thể mất replication | Hai workers tưởng có lock | Dual owners | Resource-side invariant/fencing |
| Clock drift | Lease timing assumptions sai | Local clock cho kết luận sai | Lease window bị tính sai | Không dùng wall clock local làm authority |
| Network partition | Client không liên lạc coordinator | Client timeout, process vẫn chạy | Stale side effects | Deadline, fencing, source guard |
| Duplicate request | Lock có thể serialize một phần | Retry sau response loss | Side effect lặp | Idempotency/unique key |
| Old event/replay | Cache update đến sai thứ tự | Consumer ghi version cũ | Cache regression | Monotonic version/generation |
| Source slow | Lock giữ lâu hoặc hết lease | Waiters tăng | Convoy/stampede | Source bulkhead, deadline, stale policy |
| Cache outage | Không acquire được lock | Nhiều callers fallback | DB overload | Bounded fallback/rate limit |

**Một failure matrix phải mô tả cả coordinator và worker view.** Hai phía có thể có nhận thức khác nhau về lease; chính khoảng bất đồng đó tạo ra stale-owner race.

## 32. Observability: đo lease và tài nguyên được bảo vệ

Một dashboard lock nên có:

| Nhóm | Metric | Ý nghĩa |
| --- | --- | --- |
| Acquisition | acquired/contended/error/unknown rate | Lock có cấp được và client có biết kết quả? |
| Wait | wait duration p50/p95/p99 | Contention/convoy |
| Hold | lease hold duration, work duration | Công việc có gần TTL hoặc vượt lease? |
| Renewal | success/failure/unknown, renewal margin | Nguy cơ mất lease |
| Ownership | lease-lost events, stale token rejected | Worker tiếp tục sau khi mất quyền? |
| Resource | optimistic conflict, fence rejection, constraint violation | Hàng rào correctness có hoạt động? |
| Cache | fill duplicate, source QPS, stale publish rejected | Lock có giảm stampede? |
| Reliability | Redis reconnect/failover, pool wait, command timeout | Coordinator có ổn? |
| Liveness | waiter count, max wait, job progress/checkpoint | Worker có bị starvation? |

Tên metric logical:

~~~text
app.lock.acquire.duration{lock_family,outcome}
app.lock.hold.duration{lock_family}
app.lock.renew.total{lock_family,outcome}
app.lock.lease_lost.total{lock_family}
app.lock.stale_owner_rejected.total{resource_family}
app.lock.waiters{lock_family}
app.cache.fill_duplicate.total{cache}
app.cache.stale_publish_rejected.total{cache}
app.source.load.duration{source,outcome}
~~~

Labels phải bounded: `lock_family`, `resource_family`, `outcome`, backend, region. **Không dùng raw resource ID, tenant ID, user ID hay lock key** làm metric labels; không ghi owner token vào log.

Không chỉ đo acquisition success. Một lock service có thể báo 100% acquire success vì lease liên tục hết và cấp lại, trong khi **stale owner writes** vẫn xảy ra. Đo cả resource rejections, duplicate work, freshness và business invariants.

## 33. Cảnh báo và ngưỡng cần gắn với contract

Các tín hiệu cần cảnh báo:
- Lease hold p99 tiến sát TTL hoặc vượt TTL.
- Renew failure/unknown tăng.
- Lock acquire timeout/unknown tăng cùng request p99.
- Waiters tăng, wait duration vượt caller deadline.
- Stale fencing rejection tăng bất thường (có thể chỉ ra pause/lease contention).
- Optimistic conflict hoặc unique constraint violations tăng.
- Cache duplicate fills/source QPS tăng sau lock outage.
- Source version mismatch/stale publish tăng.
- Redis failover/reconnect lặp lại.

Không đặt một ngưỡng chung cho mọi lock family. Cache fill lock có thể có wait budget 50 ms; batch job lock có thể giữ lâu hơn nhưng cần heartbeat/checkpoint. **SLO của caller, TTL, operation duration và recovery objective** phải được thiết kế cùng nhau.

Một cảnh báo stale owner bị từ chối có thể là **tín hiệu hàng rào đang hoạt động**, không phải lỗi cần tắt fencing. Điều tra vì sao worker chạy lâu hoặc lease bị mất; không bỏ kiểm tra token để metric đẹp hơn.

## 34. Kiểm thử deterministic: chứng minh lock hết hạn không bảo vệ write

Một test cốt lõi cần tái hiện đúng thứ tự:

~~~text
1. Worker A acquire lease token-A, fencing generation 41.
2. A đọc source v7, rồi bị latch chặn trước protected write.
3. Advance fake coordinator clock / chờ lease hết theo test harness.
4. Worker B acquire generation 42.
5. B đăng ký fence 42 và commit source/resource v8.
6. Release latch cho A tiếp tục với generation 41.
7. Resource từ chối write của A.
8. Independent read xác nhận state vẫn v8.
~~~

Không dùng sleep ngẫu nhiên. Có thể dùng:
- Fake clock/ticker trong lock adapter test double.
- Redis Testcontainers cho `SET NX PX`/Lua release behavior.
- `CountDownLatch`/barrier để pause worker chính xác giữa acquire, source read và publish.
- DB transaction độc lập để kiểm tra resource fencing/optimistic version.
- Executor có timeout và cleanup trong `finally`.

**Lưu ý:** nếu chỉ fake clock của application nhưng Redis TTL dùng clock thật, test không thực sự advance lease Redis. Test cần phân biệt unit simulation với integration test trên backend thật.

## 35. Ma trận test phải bao gồm các interleavings

| Test | Sắp xếp | Kỳ vọng |
| --- | --- | --- |
| Same key contention | A giữ lease, B acquire | B contended trong lease |
| Owner token release | A lease hết, B acquire, A release | A không xóa lock B |
| Owner token renewal | A lease hết, B acquire, A renew | A không gia hạn lock B |
| Lease expires mid-work | A pause, B lấy lease | Resource reject stale A sau khi fence mới đăng ký |
| Acquire ACK loss | Redis xử lý SET, client timeout | A không chạy khi unknown |
| Release ACK loss | Redis xử lý DEL, ACK mất | Retry không xóa lock owner mới |
| Renew ACK loss | Renew chạy nhưng response mất | Worker không giả định lease còn |
| Redis failover | Lock/counter write chưa replicate | Resource invariant vẫn được giữ |
| Fencing monotonicity | B token lớn hơn A | Resource từ chối A sau khi nhận B fence |
| Counter rollback | Simulate authority restore stale counter | Không chấp nhận token trùng/lùi; incident path |
| Duplicate command | Same request retries | Idempotency result không tạo side effect lần hai |
| Old refresh publish | Load v8, source chuyển v9 | Cache không publish v8 vào active generation g9 |
| Cache stampede | N replicas MISS cùng hot key | Source load bounded; duplicate work đo được |
| Coordinator unavailable | Lock service down | Fallback/serve-stale/fail-fast theo data class |
| Multi-resource lock | A→B và B→A attempts | Canonical ordering hoặc deadlock prevention |

Một test **“lock acquire chỉ có một winner”** không đủ. Phải test stale owner sau pause, failover, mất ACK và protected resource.

## 36. Test Redis release script và Spring adapter

Integration tests với Redis test instance nên xác minh:

1. A `SET NX PX` thành công; B cùng key nhận contended.
2. A release bằng đúng token → key được xóa.
3. A release bằng token cũ sau khi B đã acquire → key của B vẫn tồn tại.
4. A renew bằng token cũ sau khi B acquire → TTL của B không bị thay đổi.
5. A lease expire; B acquire; A tỉnh lại và không được ghi resource nếu fence stale.
6. Redis command timeout được ghi là `unknown`, không biến thành `contended` hay `acquired`.
7. Lua scripts chạy được trên Redis Cluster theo hash slot design.
8. Driver reconnect/failover không khiến client tin ownership đã được xác nhận khi outcome thực chưa rõ.

Ví dụ kiểm tra release:

~~~text
SET lock:k token-A NX PX 1000 -> OK
Advance/test wait until A expires.
SET lock:k token-B NX PX 5000 -> OK
EVAL compare-delete token-A -> 0
GET lock:k -> token-B
~~~

Dùng test container hoặc Redis instance cô lập; không chạy TTL test/flush trên shared production. Nếu test expiry bằng thời gian thật, dùng timeout đủ rộng và polling; không assert đúng tại millisecond boundary.

## 37. Kiểm thử business invariant không phụ thuộc lock

Đối với inventory, chạy song song nhiều commands có cùng expected state:

~~~text
Initial inventory = 1.
Launch 20 distinct reservation requests concurrently.
Every request attempts atomic DB update:
  available >= 1 AND version = expected
Expected:
  exactly one reservation succeeds;
  available never becomes negative;
  each requestId is unique/idempotent.
~~~

Bài test này cần DB engine/transaction isolation phù hợp với production. Nó chứng minh **source invariant**, không chứng minh Redis lock đã loại hết duplicate workers. Có thể chạy thêm hai biến thể:
- Không có lock.
- Có lock nhưng inject lease expiry giữa critical section.

Cả hai phải giữ invariant. Nếu test chỉ PASS khi Redis lock không hết hạn, thiết kế đang đặt correctness vào một lease không đủ mạnh.

Với payment, test provider response bị mất sau side effect và retry cùng idempotency key. Với job, test worker cũ chạy lại sau lease expiry nhưng checkpoint/unique operation ID ngăn xử lý trùng.

## 38. Runbook khi lock coordinator có vấn đề

Khi Redis/coordinator không ổn:
1. Xác định lock family nào bị ảnh hưởng, critical path nào dùng lock và data class tương ứng.
2. Phân biệt acquire `CONTENDED` với `ERROR/UNKNOWN`; không retry vô hạn.
3. Nếu lock chỉ giảm duplicate cache load, dùng bounded source concurrency hoặc stale public value theo policy.
4. Nếu lock bảo vệ business mutation, **không bypass lock rồi tiếp tục ghi** trừ khi database/source invariant tự bảo vệ đầy đủ.
5. Kiểm tra lease hold, renew failures, Redis failover, replication lag và worker pause/GC.
6. Kiểm tra resource-side fence/optimistic conflict/unique constraints; không chỉ Redis key.
7. Nếu có nghi ngờ stale side effects, dừng worker mới theo quy trình, kiểm tra source state và reconcile idempotently.
8. Khi coordinator phục hồi, không cho mọi waiter cùng retry; ramp-up và backoff.
9. Xác minh business invariants, source QPS, duplicate operations và stale cache publish trước khi đóng incident.

**Không xóa toàn bộ lock keys để chữa contention** khi workers vẫn đang chạy; có thể cấp lease mới trong lúc owner cũ tiếp tục làm. Dùng shutdown/drain protocol, stop new work, chờ/cancel workers có kiểm soát và để lease/reconciliation theo thiết kế.

## 39. Case study: job đồng bộ giá ghi đè snapshot mới

Một job đồng bộ giá chạy trên hai replicas, dùng Redis lease TTL 10 giây. Worker A đọc bảng giá v15 rồi bị pause do GC. Lease hết, worker B acquire và publish v16. A tỉnh lại và ghi v15 vào bảng cache snapshot.

~~~text
T0 A acquire lease.
T1 A read source v15.
T2 A pauses 15 seconds.
T3 lease expires.
T4 B acquire, read v16, publish v16.
T5 A resumes, publish v15.
T6 API reads stale v15 although source is v16.
~~~

### Vì sao lock không đủ?

- Redis đã cấp lease mới hợp lệ cho B sau khi A hết TTL.
- Owner token chỉ giúp A không xóa lock của B; nó không chặn A gửi DB/Redis SET.
- Renew watchdog không chạy trong pause dài.
- `DEL` sau khi A xong không sửa được snapshot đã bị ghi lùi.
- TTL cache có thể khiến v15 tồn tại thêm nhiều phút.

### Cách sửa

1. Source snapshot có `priceVersion` tăng dần.
2. Refresh worker capture source generation/version.
3. Cache publish chỉ chấp nhận version không thấp hơn active version; compare+publish nguyên tử.
4. Nếu side effect nằm trong DB, dùng optimistic version/fencing tại DB.
5. Event/outbox invalidation idempotent, event cũ không làm generation lùi.
6. Có metrics `stale_publish_rejected`, `lease_lost`, source version mismatch.
7. Test lại interleaving A pause/B publish/A resume bằng latch.

**Kết quả cần chứng minh:** A có thể tiếp tục chạy sau khi tỉnh lại, nhưng mọi write của A với generation cũ bị resource từ chối. Hệ thống không phụ thuộc giả định process sẽ tự dừng đúng lúc TTL hết.

## 40. Những anti-pattern thường gặp

| Anti-pattern | Hậu quả | Thay bằng |
| --- | --- | --- |
| Coi `SET NX PX` là mutex tuyệt đối | Stale owner sau lease expiry | Resource fencing/DB invariant |
| TTL dài để “đảm bảo” không overlap | Liveness kém nhưng vẫn không loại pause dài | Deadline + fencing |
| Release bằng `DEL key` | Owner cũ xóa lock mới | Compare-and-delete token |
| Renew bằng `PEXPIRE` mù | Gia hạn lease của owner khác | Compare-token renew script |
| UUID owner token được gọi là fencing token | Không có thứ tự mới/cũ | Monotonic grant generation |
| Cấp fence sau khi work bắt đầu | Stale owner có thể lấy token mới hơn | Token gắn atomically với grant |
| Redis `INCR` được coi durable qua failover | Counter có thể lùi/mất | Authority có durability/linearizability |
| Fencing chỉ ở app, resource không kiểm tra | Downstream vẫn nhận stale writes | Enforce tại resource |
| Fencing chỉ so last-seen nhưng không hiểu cửa sổ | Overclaim revoke ngay khi grant | Register new epoch trong protocol |
| Dùng lock thay DB constraints | Oversell/lost update khi lease lỗi | Atomic transaction/constraints |
| Lock thay idempotency | Duplicate payment/job khi retry | Idempotency key/unique state |
| Không re-read cache sau acquire | Load source thừa | Double-check after lock |
| Lock wait vô hạn | Request thread exhaustion | Deadline, bounded wait/backoff |
| Một lock global cho mọi key | Contention và convoy | Resource-scoped lock |
| Bỏ lock trong outage không giới hạn | Source stampede | Bulkhead/rate limit/stale policy |
| Dùng watchdog như chứng minh an toàn | Pause/network có thể vượt renew | Fencing/resource guard |
| Redlock được xem là chống mọi failure | Giả định clock/network bị bỏ qua | Đọc model, fencing và test |
| Lock hai resources không thứ tự | Deadlock | Canonical acquisition order/DB transaction |
| Event cũ overwrite cache mới | Version regression | Generation guard/idempotent consumer |
| Chỉ test một lock winner | Bỏ sót stale-owner race | Pause/expiry/failover/ACK-loss tests |

## 41. Checklist thiết kế và vận hành

~~~yaml
# Checklist kiến trúc minh họa; không phải cấu hình chạy trực tiếp.
service: DATA_CACHING
chapter: Lỗi thiết kế
topic: Dùng khóa phân tán như bảo đảm tuyệt đối cho tính đúng đắn
lock:
  purpose: explicitly-performance-or-correctness-coordination
  scope: matches-protected-resource-invariant
  ownerToken: random-per-acquire
  lease: bounded-with-deadline
  acquireUnknown: never-enter-critical-path
  release: atomic-compare-and-delete
  renew: compare-owner-token
  maxHold: defined
  wait: bounded-with-jitter
fencing:
  requiredForStaleOwnerSensitiveWrites: yes
  token: monotonic-and-issued-with-grant
  authority: durable-linearizable-or-resource-native
  resourceChecksToken: atomic
  newEpochRegisteredBeforeProtectedWork: yes
  oldOwnerRejected: tested
businessCorrectness:
  sourceOfTruth: authoritative
  optimisticVersionOrConstraint: enforced
  idempotency: stable-command-key
  sideEffects: outbox-inbox-or-state-machine
cache:
  stampedeLock: optimization-only
  fill: source-version-or-generation-guard
  stalePolicy: per-data-class
  fallback: bounded
failureModes:
  - process-pause-and-long-gc
  - network-partition
  - acquire-release-renew-ack-loss
  - redis-failover-and-replication-lag
  - lease-expiry-mid-work
  - duplicate-request-and-replay
observability:
  - acquire-contended-error-unknown
  - wait-and-hold-duration
  - renew-and-lease-lost
  - fencing-rejections
  - optimistic-conflicts
  - duplicate-cache-fills
  - source-qps-and-stale-publish
tests:
  - compare-and-delete-owner-token
  - compare-and-renew-owner-token
  - stale-owner-after-expiry
  - fencing-and-resource-atomicity
  - redis-failover-unknown-outcome
  - duplicate-side-effect-idempotency
  - cache-refresh-version-guard
  - source-invariant-with-and-without-lock
~~~

Trước khi đưa một distributed lock vào production, trả lời:

1. Lock chỉ giảm duplicate work hay là một phần của business correctness?
2. Tài nguyên nào phải được bảo vệ, và invariant chính xác là gì?
3. Nếu owner pause lâu hơn TTL, worker cũ có thể tiếp tục ghi ở đâu?
4. Owner token có chỉ dùng release/renew hay bị nhầm là fencing token?
5. Fencing token được cấp từ authority nào và có đơn điệu qua failover không?
6. Resource cuối cùng có atomically reject stale token không?
7. Generation mới được đăng ký trước hay sau khi worker bắt đầu side effect?
8. Nếu acquire/renew/release timeout và outcome unknown, worker sẽ làm gì?
9. Lock có bị release mù bằng `DEL` hoặc renew mù bằng `PEXPIRE` không?
10. Critical section có giữ lease quá lâu do DB/network calls không?
11. Database constraint/optimistic version/idempotency có bảo vệ invariant độc lập không?
12. Khi Redis down, source fallback có bounded QPS/concurrency không?
13. Cache fill có re-read sau acquire và version guard trước publish không?
14. Test đã pause owner, expire lease, grant owner mới và resume owner cũ chưa?
15. Test có inject failover, lost ACK, duplicate request và out-of-order event không?
16. Có metric stale-owner rejection và resource conflict để biết fencing hoạt động?
17. Nếu cần khóa nhiều resources, acquisition order và transaction semantics có rõ?
18. Có runbook khi coordinator mất quorum/Redis failover mà không xóa lock keys diện rộng?

## 42. Câu hỏi tự kiểm tra

1. Vì sao distributed lock với TTL là lease thay vì quyền sở hữu vĩnh viễn?
2. Phân biệt safety và liveness trong lock protocol.
3. Worker A pause lâu hơn TTL có thể gây race nào khi B đã acquire?
4. `SET key token NX PX ttl` bảo đảm điều gì tại Redis primary?
5. Timeout khi acquire có nghĩa chắc chắn lock không được tạo không?
6. Tại sao không thể release bằng `DEL lock-key`?
7. Compare-and-delete Lua bảo vệ điều gì và không bảo vệ điều gì?
8. Renew bằng `PEXPIRE` mù có thể làm gì với lock của worker mới?
9. Owner token khác fencing token ra sao?
10. Tại sao UUID hoặc timestamp local không phải fencing token đáng tin?
11. Redis `INCR` có thể gặp vấn đề gì khi primary failover?
12. Resource phải thực thi fencing token ở đâu?
13. Fencing theo last-seen token có cửa sổ nào trước khi token mới được resource ghi nhận?
14. Vì sao token phải gắn với grant thay vì xin sau khi worker đã bắt đầu?
15. Database constraint/optimistic locking bảo vệ invariant như thế nào nếu lock hết hạn?
16. Vì sao lock không thay idempotency khi payment provider đã thực hiện nhưng ACK bị mất?
17. Khi nào Caffeine single-flight đủ và không cần distributed lock?
18. Vì sao phải re-read cache sau khi acquire lock?
19. Phân biệt cache stampede lock với inventory correctness lock.
20. Redlock dựa vào những assumptions nào và tại sao không phải bảo đảm tuyệt đối?
21. Consensus coordinator có giải quyết được stale process sau khi lease hết không?
22. Redisson watchdog giúp gì và không thể bảo đảm gì?
23. Lock scope quá rộng gây contention/convoy ra sao?
24. Deadlock có thể xuất hiện khi hai workers acquire nhiều locks theo thứ tự khác nhau thế nào?
25. Nếu worker renew timeout, tại sao nên hành xử như lease có thể đã mất?
26. Một stale cache refresh có thể publish v8 sau khi source đã commit v9 dù lease còn hạn không?
27. Generation/version guard bảo vệ freshness khác lock ở điểm nào?
28. Khi Redis lock coordinator outage, public description và payment state có thể dùng cùng fallback policy không?
29. Những metric nào cho biết lock đang contention, hết lease hoặc stale owner bị từ chối?
30. Thiết kế test dùng latch để tái hiện A pause, B commit rồi A resume.
31. Làm sao test rằng A release token cũ không xóa lock của B?
32. Làm sao test Redis ACK loss mà không khẳng định sai kết quả command?
33. Vì sao test “chỉ có một winner khi acquire” chưa đủ?
34. Nêu một ví dụ invariant được DB bảo vệ tốt hơn bằng atomic UPDATE.
35. Nếu job có side effect ngoài DB, cần outbox/inbox/state machine và idempotency ra sao?
36. Hãy phân tích một sự cố stale owner và đề xuất hàng rào resource-side phù hợp.

## 43. Kết luận: lock hỗ trợ phối hợp, resource mới bảo vệ tính đúng đắn

**Dùng khóa phân tán như bảo đảm tuyệt đối cho tính đúng đắn** là một lỗi thiết kế nguy hiểm vì lock có TTL là **lease**. Process có thể pause lâu hơn lease, mất network, bỏ lỡ renew hoặc tỉnh lại sau failover; một worker mới có thể nhận lease trong khi worker cũ vẫn chạy. Owner token giúp release/renew đúng người, nhưng không tự chặn stale writes. Redis `SET NX PX`, Redlock hoặc watchdog đều phải được hiểu theo failure model và assumptions của chúng.

Với **DATA_CACHING**, lock thường hữu ích để giảm duplicate cache fills, refresh jobs hoặc rebuild work. Tuy vậy, cache publish phải được bảo vệ bằng source version/generation/conditional write; stale loader không được ghi đè snapshot mới. Nếu lock liên quan inventory, payment, quyền hoặc side effects, **database constraints, transaction, optimistic concurrency, fencing được resource kiểm tra, idempotency và outbox/inbox** mới là các hàng rào giữ invariant.

Hãy thiết kế lease có deadline, owner token ngẫu nhiên, compare-and-delete/renew nguyên tử, wait bounded, retry có giới hạn và observability rõ. Khi cần fencing, token phải có thứ tự đáng tin gắn với grant, resource phải đăng ký/kiểm tra token theo protocol đủ mạnh; hiểu rõ cửa sổ trước khi resource biết generation mới. Test phải pause worker, để lease hết, cấp owner mới, inject failover/ACK loss và xác nhận source state không regress.

**Một distributed lock tốt giúp công việc phối hợp có trật tự hơn; một hệ thống đúng đắn là hệ thống vẫn bảo vệ dữ liệu khi lock hết hạn, coordinator lỗi và worker cũ bất ngờ chạy tiếp.**

