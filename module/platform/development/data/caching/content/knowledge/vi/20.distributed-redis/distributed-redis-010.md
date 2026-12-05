# Thiết kế khóa phân tán trên Redis và giới hạn bảo đảm

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt **khóa cục bộ trong JVM**, **distributed lock**, **lease có thời hạn**, **fencing token** và **transaction**; chỉ rõ loại bảo đảm từng cơ chế cung cấp.
- Sử dụng `SET key value NX PX ttl` để thử giành quyền sở hữu một Redis lock với token riêng; giải phóng và gia hạn lock bằng Lua **so sánh token rồi mới thao tác**.
- Phân tích các lỗi nguy hiểm khi worker bị GC pause, request tới nguồn chậm, mạng phân vùng, client timeout, lease hết hạn và Redis primary failover.
- Giải thích tại sao **khóa có TTL không tự ngăn stale writer**, và vì sao kiểm tra lại lock ngay trước khi ghi vẫn chưa phải bảo đảm cuối cùng.
- Thiết kế **fencing/version guard tại nơi tiếp nhận tác dụng phụ** khi cần ngăn ghi cũ đè ghi mới.
- Chọn giữa single-flight, Redis lease, Redlock, hàng đợi công việc, optimistic locking và transaction ở nguồn có thẩm quyền theo mức độ quan trọng.
- Tích hợp Redis lock vào một luồng refresh cache có giới hạn retry/concurrency, quản lý timeout và quan sát sự cố bằng metric, timeline test.

## 1. Đặt đúng vấn đề: khóa để làm gì?

Trong module **DATA_CACHING**, cache được dùng để giảm độ trễ và tải nguồn trong khi kiểm soát tính đúng đắn, độ mới và dung lượng. Khi một key rất nóng hết hạn, nhiều instance Spring Boot có thể đồng thời đọc database và cập nhật Redis. Một **distributed lock** có thể giảm các lượt tải trùng. Tuy nhiên, cách thiết kế phụ thuộc mạnh vào mục đích:

| Mục đích | Một lần chạy trùng gây ra điều gì? | Cách tiếp cận ban đầu |
| --- | --- | --- |
| **Tối ưu hiệu năng**: refresh product description | Tăng QPS nguồn, tốn CPU/network, có thể chậm API | Single-flight + giới hạn tải; Redis lease nếu thật sự cần giảm trùng giữa instance |
| **Điều phối công việc idempotent**: rebuild cache | Có thể làm lặp một công việc tốn kém | Lease/claim + operation ID + retry và đối soát |
| **Bảo vệ tính đúng**: trừ tồn kho hoặc ghi sổ | Có thể gây oversell, mất tiền hoặc ghi sai thứ tự | Transaction/CAS ở nguồn có thẩm quyền; fencing nếu tác vụ phân tán có thể ghi sau khi mất quyền |
| **Đảm bảo thực thi đúng một lần** | Client timeout khiến không biết tác vụ đã hoàn thành hay chưa | Idempotency/dedup tại nơi ghi, không chỉ lock |

**Nguyên tắc:** khóa Redis là một cơ chế phối hợp có giới hạn, không phải bằng chứng toàn hệ thống có transaction nguyên tử, durability, exactly-once hoặc linearizability.

Ví dụ API đọc `product:42` nhận 5.000 request/giây. Khi cache miss, nếu mọi request cùng gọi database, một nguồn mất 300 ms/truy vấn có thể phải gánh lượng công việc đồng thời rất lớn. Redis lease có thể giúp chọn một worker load, trong khi request khác đợi có giới hạn hoặc nhận **stale hợp lệ**. Nhưng nếu worker được chọn chết, phải có đường phục hồi, và nếu worker cũ tỉnh lại sau khi lease hết hạn, nó vẫn có thể cố ghi.

## 2. Bốn khái niệm không được đánh đồng

| Khái niệm | Bản chất | Không tự bảo đảm |
| --- | --- | --- |
| **Mutex local** | Chặn các thread trong một process/JVM cùng vào critical section | Không chặn process khác, không chặn instance Spring khác |
| **Redis lock/lease** | Một key biểu thị quyền sở hữu **có thời hạn** trên Redis đang được liên hệ | Worker cũ tự dừng đúng khi TTL hết; quyền được giữ chắc qua mọi failover |
| **Fencing token** | Số thứ tự tăng theo lần cấp quyền, được nơi nhận ghi kiểm tra | Token tự có tính bền/đơn điệu nếu nguồn cấp token không đáng tin |
| **Transaction/CAS nguồn** | Kiểm tra điều kiện rồi commit thay đổi tại nơi sở hữu dữ liệu | Tự cập nhật mọi Redis cache/Caffeine JVM cùng thời điểm |

### Safety, liveness và hiệu năng

Nên mô tả mục tiêu bằng các tính chất rõ ràng:

1. **Safety mong muốn:** trong phạm vi thiết kế và failure model, không có hai chủ thể cùng được quyền tạo **tác dụng phụ xung đột**; hoặc nếu có hai worker cùng chạy thì sink vẫn từ chối kết quả cũ.
2. **Liveness mong muốn:** khi chủ sở hữu chết, hệ thống có thể cấp quyền cho worker mới sau một thời gian hữu hạn.
3. **Hiệu năng mong muốn:** giảm refresh trùng, tránh dồn tải nguồn, giảm độ trễ và chi phí phối hợp.

Một Redis key với TTL hỗ trợ **khôi phục liveness khi owner không release**, nhưng để đạt safety end-to-end cần xem cả Redis failover, pause client, mạng, nơi ghi và semantics nghiệp vụ. Chữ “lock” không tự quyết định failure model.

## 3. Thiết kế lease tối thiểu với Redis

Để thử giành khóa cho một resource:

```redis
SET lock:catalog:{tenant9:product42} "4e5f7c0d-unique-owner-token" NX PX 5000
```

Ý nghĩa:

- `lock:catalog:{tenant9:product42}` là key đại diện cho một resource xác định. Dùng schema và tenant nhất quán.
- `value` là **owner token ngẫu nhiên, đủ khó trùng**, được tạo **mới cho mỗi lần cố gắng có thể giành khóa**.
- `NX`: chỉ tạo nếu key **chưa tồn tại**.
- `PX 5000`: thời hạn của key theo mili giây, ở đây 5.000 ms.
- Redis trả phản hồi thành công khi đặt được khóa, hoặc không đặt khi khóa đã tồn tại.

**Phải dùng một command kết hợp NX và TTL.** Kiểu hai bước:

```redis
SETNX lock:catalog:42 owner-1
PEXPIRE lock:catalog:42 5000
```

có khoảng hở: nếu process chết sau `SETNX` nhưng trước `PEXPIRE`, key có thể bị giữ mãi mà không có TTL. Không dùng kiểu này làm thiết kế cơ bản.

### Luồng refresh cache có lease

```mermaid
sequenceDiagram
    participant A as API instance A
    participant B as API instance B
    participant R as Redis lock/cache
    participant D as Catalog source
    A->>R: GET cache:product42
    R-->>A: MISS
    B->>R: GET cache:product42
    R-->>B: MISS
    A->>R: SET lock NX PX 5000, token A
    R-->>A: OK
    B->>R: SET lock NX PX 5000, token B
    R-->>B: Không giành được
    A->>D: Load product42
    D-->>A: Product v18
    A->>R: Ghi cache khi version/generation hợp lệ
    A->>R: Chỉ release nếu token còn là A
    B->>R: Retry đọc cache sau backoff
    R-->>B: Product v18
```

Sơ đồ trên là **đường thành công trong điều kiện Redis hoạt động bình thường**. Nó không chứng minh Redis luôn giữ độc quyền khi replica failover hoặc ngăn worker A tiếp tục sau lease hết hạn.

## 4. Vì sao token chủ sở hữu phải khác nhau?

Nếu tất cả worker dùng giá trị `"locked"` hoặc cùng một token cố định, một worker cũ không thể phân biệt khóa nó từng sở hữu với khóa mới do worker khác tạo.

Timeline:

1. A giành khóa token `A-123`, TTL 5 giây.
2. A bị pause quá 5 giây; Redis xóa khóa khi hết hạn.
3. B giành cùng key với token `B-456`.
4. A tiếp tục chạy `DEL lock` vô điều kiện.
5. A đã xóa **khóa đang thuộc B**.

Vì vậy token phải là một mã riêng từng lần giành khóa và **release phải kiểm tra token trong cùng thao tác nguyên tử**.

Có thể dùng UUID ngẫu nhiên từ nguồn randomness phù hợp, hoặc 128 bit ngẫu nhiên an toàn và mã hóa thành chuỗi. **Owner token ngẫu nhiên không phải fencing token:** nó chứng minh/so sánh *danh tính lease* nhưng không nói lease nào mới hơn.

Không cần để token owner trong log đầy đủ. Nên log fingerprint rút gọn nếu phải điều tra, vì token có thể cho phép release/renew khóa nếu bị lộ.

## 5. Mở khóa bằng compare-and-delete, không dùng DEL trực tiếp

Sai:

```redis
DEL lock:catalog:{tenant9:product42}
```

Lệnh này không biết ai đang sở hữu khóa. Mẫu đúng là một Redis Lua script thực hiện kiểm tra token và xóa trong **một lần thực thi trên server**:

```lua
-- KEYS[1] = lock key
-- ARGV[1] = owner token của lần giành khóa hiện tại
if redis.call("GET", KEYS[1]) == ARGV[1] then
    return redis.call("DEL", KEYS[1])
end
return 0
```

Gọi ví dụ:

```redis
EVAL "if redis.call('GET', KEYS[1]) == ARGV[1] then return redis.call('DEL', KEYS[1]) else return 0 end" 1 lock:catalog:{tenant9:product42} "A-123"
```

Nếu key đã hết hạn hoặc đổi chủ, script trả `0` và **không xóa khóa mới**. Trong Redis 8.4 và các môi trường/client hỗ trợ lệnh so sánh giá trị khi xóa, có thể dùng lệnh tương ứng thay script; việc lựa chọn phải dựa trên phiên bản và client thực tế.

**Chỉ kiểm tra token ở client không đủ:**

```text
GET lock  -> A-123
            (lease hết hạn, B nhận token B-456)
DEL lock  -> xóa khóa của B
```

`GET` và `DEL` ở hai lần gọi có race. Kiểm tra–xóa cần nguyên tử **trên Redis node sở hữu key**.

## 6. Gia hạn TTL phải so token và vẫn không phải lời hứa độc quyền

Nếu công việc có thể lâu hơn TTL, một số hệ thống gia hạn lease bằng heartbeat. Không được gọi `PEXPIRE` vô điều kiện:

```lua
-- KEYS[1] = lock key
-- ARGV[1] = owner token
-- ARGV[2] = TTL mới, mili giây
local ttl = tonumber(ARGV[2])
if not ttl or ttl <= 0 then
    return redis.error_reply("INVALID_TTL")
end
if redis.call("GET", KEYS[1]) == ARGV[1] then
    return redis.call("PEXPIRE", KEYS[1], ttl)
end
return 0
```

Khi nhận `0`, worker phải coi lease đã mất và **không bắt đầu thêm tác dụng phụ đòi hỏi quyền khóa**. Đối với tác vụ nền đang chạy:

- Dùng deadline và cancellation/interrupt nếu thư viện nguồn hỗ trợ.
- Theo dõi heartbeats; ngừng dispatch side effect mới khi gia hạn thất bại.
- **Không giả định** một HTTP/JDBC request đã được gửi sẽ biến mất chỉ vì Java future bị cancel.
- Nơi nhận ghi phải có **version/fencing guard** khi kết quả cũ có thể gây hại.

### Tại sao heartbeat không xóa mọi rủi ro?

Giả sử A bị GC stop-the-world 15 giây; heartbeat cũng bị pause. Lease 5 giây của A hết hạn; B được cấp khóa. Khi A hồi phục, một request đã gửi từ trước có thể vẫn đến nơi ghi. A thậm chí có thể bị mất kết nối tới Redis trong khi vẫn liên hệ được database. Heartbeat là biện pháp giảm xác suất hết lease, **không phải cơ chế kiểm soát kết quả sau khi mất quyền**.

## 7. Timeline điển hình: TTL hết hạn nhưng worker cũ vẫn ghi

```text
T=0s    A: SET lock NX PX 5000 thành công; load source v17
T=1s    A: GC pause/network stall trước khi ghi cache
T=5s    Lock A hết hạn trong Redis
T=6s    B: SET lock NX PX 5000 thành công; load source v18
T=7s    B: ghi cache v18; release bằng token B
T=9s    A: chạy lại, ghi cache v17 vô điều kiện
T=10s   Reader nhận v17 thay vì v18
```

```mermaid
sequenceDiagram
    participant A as Worker A
    participant R as Redis
    participant B as Worker B
    participant C as Cache value
    A->>R: SET lock NX PX 5000 (token A)
    R-->>A: OK
    A->>A: Pause > TTL
    Note over R: Lease A hết hạn
    B->>R: SET lock NX PX 5000 (token B)
    R-->>B: OK
    B->>C: PUT value v18
    B->>R: Release lock B
    A->>C: PUT value v17 (nguy hiểm)
    Note over C: V17 ghi lùi nếu thiếu version guard
```

Đây là lý do **lease không đủ để bảo vệ tính đúng đắn**. Không thể coi “A đã từng nhận OK từ Redis” là quyền vĩnh viễn, và **không thể đảm bảo** A sẽ dừng tại đúng thời điểm Redis xóa khóa.

Ngay cả kiểm tra `GET lock == tokenA` ngay trước `SET cache` cũng không giải quyết race: lease có thể mất **giữa hai thao tác**. Nếu muốn kiểm tra token và ghi **cùng trên Redis** và cùng slot, có thể dùng một Lua script phù hợp; nhưng thao tác ghi ở **database, object storage hoặc shard khác** vẫn không nằm trong cùng atomic section ấy.

## 8. Phải tách khóa khỏi bảo vệ nơi ghi

Một thiết kế mạnh hơn phân biệt:

- **Coordinator/lease store:** hạn chế số worker cùng thực hiện công việc.
- **Protected resource/sink:** nơi thay đổi dữ liệu có tác dụng cuối cùng.
- **Guard:** quy tắc tại sink để từ chối tác dụng phụ đến muộn hoặc có version thấp.

Ví dụ cache chỉ là bản sao của Catalog:

```text
Worker A ---\
             \--> Redis lease: chọn worker ưu tiên refresh
Worker B ---/
                     |
                     v
              Đọc Catalog source
                     |
                     v
             Candidate(value, sourceVersion)
                     |
                     v
      Kiểm tra phiên bản/generation tại cache sink
                     |
                  Accept / Reject
```

Khi mục tiêu chỉ là chống cache stampede, có thể chấp nhận **một vài worker refresh trùng**, miễn là:

1. Source QPS bị giới hạn.
2. Kết quả cùng key được coalesce khi có thể.
3. Stale value chỉ được phục vụ trong chính sách TTL/độ mới.
4. Một kết quả cũ không ghi lùi cache sau khi dữ liệu mới đã được chấp nhận.

Với thao tác nghiệp vụ như trừ kho, **guard phải đặt tại Inventory database/service**, không đặt duy nhất tại Redis cache.

## 9. Fencing token: thứ tự để chặn stale worker

**Fencing token** là một số thứ tự tăng mỗi lần quyền bảo vệ resource được cấp. Nơi ghi phải kiểm tra token **nguyên tử khi áp dụng tác dụng phụ**.

Ví dụ:

```text
Lease A được cấp fence=101
Lease B được cấp fence=102

B ghi vào resource -> lastFence = 102
A đến muộn với fence=101 -> sink từ chối
```

```mermaid
sequenceDiagram
    participant A as Worker A, fence=101
    participant B as Worker B, fence=102
    participant D as Resource sink
    A->>A: Pause
    B->>D: WRITE(value v18, fence=102)
    D-->>B: ACCEPT; lastFence=102
    A->>D: WRITE(value v17, fence=101)
    D-->>A: REJECT: 101 <= lastFence
```

Một số yêu cầu để fencing có ý nghĩa:

- Token **được cấp với thứ tự đáng tin cậy**, không lặp/lùi qua failover theo failure model được chọn.
- Token được gắn với **đúng resource và quyền được bảo vệ**; không ghép nhầm token giữa tenant hoặc aggregate.
- Sink **lưu mốc token đã nhận** và kiểm tra–ghi **nguyên tử**, không tách thành client-side `GET lastFence` rồi `UPDATE`.
- Nếu sink mất/rollback mốc token, nó phải khôi phục hoặc từ chối các thao tác chưa được chứng minh hợp lệ.
- Token có thể là toàn cục hoặc theo resource, nhưng thứ tự so sánh phải nhất quán với phạm vi ấy.

### Ví dụ CAS tại database

Một bảng nguồn có cột `last_fence` và payload; mỗi lần ghi:

```sql
UPDATE protected_resource
SET payload = :newPayload,
    last_fence = :fence
WHERE id = :resourceId
  AND last_fence < :fence;
```

Khi update ảnh hưởng 0 dòng, client phải phân biệt resource không tồn tại, fence quá cũ và các điều kiện nghiệp vụ khác. Logic insert lần đầu, transaction isolation, schema và idempotency phải được thiết kế riêng.

**Không dùng fencing thay cho nguồn version khi ý nghĩa khác nhau.** Fencing bảo vệ thứ tự quyền thực thi; `sourceVersion` bảo vệ thứ tự phiên bản dữ liệu đã commit. Với cache refresh, sourceVersion có thể đủ để chặn kết quả đọc lùi nếu được lưu/so sánh đáng tin cậy. Với một job ghi tài nguyên dùng chung, fencing được sink kiểm tra có thể cần thiết hơn.

### Lấy số fence từ đâu?

**Không mặc định `INCR lock:fence` trên Redis single-primary/Cluster là một sequencer bền và tuyến tính qua mọi failover.** Redis replication bất đồng bộ có thể mất write vừa ACK, khiến counter ở primary mới thấp hơn. Nếu tính đúng phụ thuộc thứ tự fencing không được lùi, hãy dùng một nguồn cấp token có semantics phù hợp và được xác minh (ví dụ transaction/sequence của database có thẩm quyền hoặc một dịch vụ coordination có cơ chế consensus), rồi cho sink kiểm tra token trong transaction của nó.

Nếu Redis chỉ dùng để giảm tải và sink dựa trên sourceVersion đúng, không cần dựng một sequencer mạnh hơn mức nghiệp vụ đòi hỏi.

## 10. Redis replication và failover có thể tạo hai chủ thể

Redis primary–replica thông thường dùng replication bất đồng bộ. Kịch bản:

1. Client A đặt lock `L` lên primary P, nhận `OK`.
2. P chết **trước khi** lock `L` được replica R nhận.
3. R được promote thành primary mới; trên R key `L` chưa tồn tại.
4. Client B giành `L` trên R và nhận `OK`.
5. A vẫn có thể đang chạy dựa trên lần nhận `OK` trước đó.

Khi đó có **hai worker cùng nghĩ mình được cấp quyền**. Một command `SET NX PX` là nguyên tử trên primary P lúc thực thi, nhưng **không tự bảo đảm mutual exclusion xuyên failover**.

### WAIT có biến Redis thành strongly consistent lock service?

`WAIT` có thể chờ một số replica xác nhận đã nhận write theo semantics Redis, nhưng **không biến Redis replication thành consensus hay transaction tuyến tính/bền tuyệt đối**; còn phải xét persistence, bầu primary, ACK, mạng và lỗi client. Không thể lấy một cấu hình `WAIT` bất kỳ rồi tuyên bố lock không bao giờ mất trong failover.

### Hãy nói đúng failure model

| Điều kiện | Kết quả có thể kỳ vọng | Điều không được hứa |
| --- | --- | --- |
| Một Redis primary ổn định, không failover | `SET NX PX` chọn tối đa một owner của key tại một thời điểm theo trạng thái Redis đang có | Worker cũ không chạy sau TTL |
| Client bị pause hoặc mạng phân vùng | TTL giúp key tự hết hạn, worker mới có thể được cấp khóa | Worker cũ bị dừng tức thì hoặc side effect cũ không đến sink |
| Primary crash, replica chưa có lock | Worker mới có thể giành khóa trên replica được promote | Không có hai holder trong toàn bộ quá trình |
| Client timeout khi giành khóa | Không biết chắc SET đã thành công nếu response mất | Retry với token mới và giả lần trước chắc chắn thất bại |
| Redis Cluster reshard/failover | Client có thể cần redirect/retry, trạng thái khóa phụ thuộc slot và replication | Transaction nguyên tử với mọi shard |

Nếu ứng dụng cần **mutual exclusion rất chặt để bảo vệ tài sản**, Redis lease đơn lẻ thường không phải cơ chế đủ mạnh. Hãy để tài nguyên cuối cùng bảo vệ bất biến hoặc chọn coordination service có guarantee phù hợp.

## 11. Redlock: hiểu cả thuật toán lẫn giới hạn

**Redlock** là một thuật toán sử dụng nhiều Redis instance độc lập để cố gắng đạt lock thông qua quorum, thay vì chỉ dựa trên một primary với replication bất đồng bộ.

Ý tưởng chung trong một cấu hình điển hình:

1. Có **N Redis primary độc lập**, không dùng chúng như các replica của một primary duy nhất.
2. Client tạo token ngẫu nhiên rồi lần lượt/thích hợp cố `SET NX PX` cùng resource trên các instance, với timeout ngắn mỗi lần.
3. Chỉ coi là giành khóa khi lấy được **đa số** (quorum) và **thời gian đã tiêu tốn** vẫn nhỏ hơn TTL trừ phần dự phòng phù hợp.
4. Thời gian lease hiệu lực bị rút ngắn bởi thời gian acquisition và các giả định về clock drift.
5. Nếu thất bại, client cố release các lock đã giành được để tránh giữ chúng đến TTL.

Ví dụ N=5, yêu cầu 3/5 phản hồi thành công và điều kiện thời gian. **Đây là mô tả thuật toán, không phải bảo đảm thực tế vô điều kiện.**

### Những giới hạn phải nêu rõ

- Thuật toán dựa trên các giả định về đồng hồ và thời gian; network delay, GC pause, process scheduling có thể phá giả định thời gian hữu ích.
- Một worker có thể tiếp tục chạy **sau khi lease hợp lệ đã hết**.
- Redlock **không tự cấp fencing token được sink kiểm tra**.
- Có nhiều Redis độc lập làm tăng chi phí, RTT và khả năng xử lý tình huống bất thường; không thay thế thiết kế idempotency.
- Safety của Redlock dưới các failure model khắc nghiệt là chủ đề có tranh luận kỹ thuật; không nên quảng bá như một giao dịch phân tán tuyến tính bảo đảm tuyệt đối.

**Quy tắc lựa chọn:** với cache refresh chỉ nhằm giảm QPS, một lock best-effort cộng single-flight/backoff có thể đủ. Với thao tác cần correctness mạnh, dùng nguồn có thẩm quyền và fencing/CAS hoặc hệ coordination phù hợp; **không coi Redlock là giải pháp mặc định “an toàn tuyệt đối”**.

## 12. Redis Cluster, hash slot và phạm vi nguyên tử

Redis Cluster phân key vào **16.384 hash slot**. Mỗi lock key thuộc một slot nhất định; primary của slot thực thi command đơn trên key ấy.

```text
lock:catalog:{tenant9:product42}
cache:catalog:{tenant9:product42}
guard:catalog:{tenant9:product42}
```

Ba key có cùng hash tag `tenant9:product42` và vì vậy cùng hash slot. Điều này hữu ích nếu thực sự cần một Lua script **vừa so token lock vừa kiểm tra generation/ghi cache** trong cùng slot.

```redis
CLUSTER KEYSLOT lock:catalog:{tenant9:product42}
CLUSTER KEYSLOT cache:catalog:{tenant9:product42}
```

**Cần phân biệt:**

- Cùng prefix không bảo đảm cùng slot; **hash tag** là cơ chế chủ động co-location.
- Hai slot có thể cùng nằm trên một node ở thời điểm hiện tại, nhưng các multi-key operation của Redis Cluster thường yêu cầu **cùng slot**, không chỉ cùng IP.
- Lua script trên một slot **không cập nhật nguyên tử** key ở slot khác, database hoặc Caffeine cache trong JVM.
- Không gom tất cả key của một tenant lớn vào tag `{tenant9}` nếu làm vậy khiến một slot quá nóng và không thể scale-out.
- Một client cluster-aware cần xử lý MOVED/ASK và retry theo semantics của command; timeout có thể làm kết quả không rõ.

Một distributed lock cho `product42` không tự bảo vệ `product43` hoặc một transaction nghiệp vụ liên quan cả hai. Nếu cần nhiều aggregate đồng thời, hãy xét lại ranh giới bất biến và nguồn chuẩn thay vì nhồi toàn bộ dữ liệu vào một hash tag.

## 13. Code Spring Data Redis: acquire và release tối thiểu

Ví dụ Java/Spring dưới đây dùng **`StringRedisTemplate`**, token mới cho mỗi lần giành khóa và Lua compare-and-delete. Nó nhằm minh họa đúng **lifecycle Redis lease**; không tự cung cấp fencing hay transaction với nguồn dữ liệu.

```java
import java.time.Duration;
import java.util.List;
import java.util.UUID;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.data.redis.core.script.DefaultRedisScript;

public final class RedisLeaseClient {
    private final StringRedisTemplate redis;
    private final DefaultRedisScript<Long> releaseScript;

    public record Lease(String key, String ownerToken) {}

    public RedisLeaseClient(StringRedisTemplate redis) {
        this.redis = redis;
        this.releaseScript = new DefaultRedisScript<>();
        releaseScript.setResultType(Long.class);
        releaseScript.setScriptText("""
            if redis.call('GET', KEYS[1]) == ARGV[1] then
                return redis.call('DEL', KEYS[1])
            end
            return 0
            """);
    }

    // Empty: khóa đã được giữ bởi owner khác.
    // Timeout/Redis unavailable: throw, KHÔNG coi là không ai giữ khóa.
    public java.util.Optional<Lease> tryAcquire(
            String key, Duration ttl) {
        if (ttl.isZero() || ttl.isNegative()) {
            throw new IllegalArgumentException("Invalid lock TTL");
        }
        String token = UUID.randomUUID().toString();
        Boolean won = redis.opsForValue().setIfAbsent(key, token, ttl);
        if (won == null) {
            // Không suy diễn trạng thái khóa khi client không có kết quả.
            throw new IllegalStateException("Unknown lock acquisition result");
        }
        return won
            ? java.util.Optional.of(new Lease(key, token))
            : java.util.Optional.empty();
    }

    // false nếu token không còn khớp, khóa đã hết hạn hoặc đổi owner.
    public boolean release(Lease lease) {
        Long removed = redis.execute(
            releaseScript,
            List.of(lease.key()),
            lease.ownerToken());
        return Long.valueOf(1L).equals(removed);
    }
}
```

Phần sử dụng trong một refresh service:

```java
public void refreshProduct(ProductKey productKey) {
    String lockKey = lockKeyFor(productKey);
    var lease = leaseClient.tryAcquire(lockKey, Duration.ofSeconds(5));
    if (lease.isEmpty()) {
        metrics.refreshContended();
        return; // caller xử lý stale/wait/retry theo policy riêng
    }

    try {
        ProductSnapshot candidate = catalogSource.load(productKey);
        // KHÔNG ghi vô điều kiện chỉ vì đã giành lease.
        versionedCacheWriter.putIfCurrentGeneration(
            productKey, candidate);
    } finally {
        try {
            leaseClient.release(lease.get());
        } catch (RuntimeException redisFailure) {
            metrics.lockReleaseFailed();
            // Không xóa key bằng DEL dự phòng: TTL sẽ giúp lease tự hết hạn.
        }
    }
}
```

Ở đây `ProductKey`, `ProductSnapshot`, `catalogSource`, `versionedCacheWriter` và `metrics` là abstraction của ứng dụng. `lockKeyFor` phải tạo key từ tenant/resource đã canonicalize. Ví dụ chỉ minh họa **đường thành công, tranh chấp và release**, không phải một hệ thống sản xuất hoàn chỉnh.

### Những điều còn thiếu cần thiết khi triển khai

- Timeout **kết nối/đọc Redis** và **I/O nguồn**; khi Redis không trả response, không suy diễn chắc chắn acquire đã thất bại.
- Deadline của operation, retry budget, jitter, cancellation và queue/concurrency hữu hạn.
- Không bắt tất cả request đợi lock vô hạn; phải có **fallback được nghiệp vụ duyệt**.
- Không dùng token ngẫu nhiên như fencing token; nếu consistency đòi hỏi, sink phải kiểm tra sourceVersion/fencing có thứ tự.
- Kiểm tra version/generation phải **nguyên tử tại sink** hoặc bằng một cơ chế đủ mạnh; hai lần gọi client `GET` và `SET` không đủ.
- Chu kỳ sống của cache entry, negative cache và business invalidation không tự sinh ra từ TTL của lock.
- Thử failover và worker bị pause dài hơn TTL, vì đó là các kịch bản phân biệt tính đúng.

## 14. TTL nên chọn thế nào?

TTL của lock không phải TTL của value cache:

| TTL | Đối tượng | Ý nghĩa |
| --- | --- | --- |
| **Lock TTL/lease** | Key điều phối giữa worker | Sau thời hạn, Redis có thể cấp khóa cho worker khác |
| **Cache soft TTL** | Dữ liệu cache | Khi nào nên bắt đầu refresh |
| **Cache hard TTL** | Dữ liệu cache | Khi nào không còn được phục vụ bản cũ |
| **Business deadline** | Quy tắc nghiệp vụ | Khi nào value hết hiệu lực dù cache TTL chưa hết |

Giả sử thời gian tải nguồn p99 là 600 ms, nhưng có thể gặp timeout 3 giây và GC pause. Chọn lock TTL 500 ms sẽ khiến lease thường hết trước khi tải hoàn tất; chọn TTL 60 phút khiến owner chết làm các worker khác đợi quá lâu nếu không có đường bypass.

Một cách ra quyết định:

1. Đo phân bố **thời gian sở hữu thực** từ trước lúc acquire đến lúc kết thúc side effect/release.
2. Xác định **thời gian chấp nhận đợi** khi owner chết hoặc mất kết nối.
3. Đặt TTL và heartbeat (nếu có) theo performance và failure model, với biên dự phòng hợp lý.
4. Nếu công việc không có giới hạn thời gian đáng tin, **không dựa vào TTL như safety mechanism**; cần sink guard.
5. Đặt acquisition deadline nhỏ hơn ngân sách request hoặc chuyển refresh thành công việc nền.
6. Tránh dùng TTL rất dài cho một key có cardinality cao và không bao giờ được cleanup.

### Đo thời gian lease từ phía client

Redis đo TTL của key theo cơ chế thời gian ở server; client không thể giả rằng nó sở hữu toàn bộ 5 giây **từ lúc nhận response**. Lệnh có thể tốn thời gian trên mạng và queue. Khi cần dự đoán thời gian sử dụng còn lại, ghi nhận thời gian acquire theo đồng hồ đo thời lượng như `System.nanoTime()`, trừ thời gian chờ và lấy phần dự phòng. Nhưng ngay cả ước lượng bảo thủ cũng không ngăn stop-the-world pause hoặc side effect đã gửi ra ngoài.

## 15. Xử lý không rõ kết quả: timeout lúc acquire/release

### Timeout khi acquire

Client gửi `SET NX PX` rồi mất kết nối trước khi nhận response. Có hai khả năng:

- Redis chưa thực hiện lệnh.
- Redis đã tạo lock nhưng response `OK` bị mất.

Không thể dựa trên timeout để kết luận chắc chắn “không ai giữ khóa”. Các hướng xử lý tùy mức yêu cầu:

1. Không thực hiện tác dụng phụ đòi hỏi quyền sở hữu khi kết quả acquire **không xác định**.
2. Nếu có đường truy vấn trạng thái Redis, chỉ quan sát nó như **best-effort** vì sau đó key có thể expire/đổi chủ.
3. Để lock tự hết hạn nếu không thể xác minh an toàn; tránh lệnh release không có token.
4. Retry có deadline, jitter và budget, không tạo hàng nghìn lần acquire cho một hot key.
5. Bảo vệ sink bằng idempotency/version/fencing nếu có thể có tác dụng phụ đã gửi.

### Timeout khi release

Release có thể đã xóa khóa nhưng ACK bị mất. Retry **cùng compare-and-delete với cùng token** tương đối an toàn tại Redis đang giữ key: nếu khóa mới thuộc token khác, script sẽ trả 0 và không xóa nhầm. Không dùng `DEL` vô điều kiện làm phương án “chữa timeout”.

## 16. Chống cache stampede mà không khóa mọi lần đọc

Trong hệ cache, distributed lock **không nên đặt lên mọi cache hit**. Một đường đọc hợp lý:

```mermaid
flowchart TD
    A[GET key] --> B{Cache hợp lệ và fresh?}
    B -->|Có| C[Trả ngay, không acquire lock]
    B -->|Không| D{Có stale còn được phép?}
    D -->|Có| E[Trả stale, thử schedule refresh]
    D -->|Không| F[Cold miss / hard expired]
    E --> G[Local single-flight theo key]
    F --> G
    G --> H{Có cần lock toàn cụm?}
    H -->|Không| I[Load với source bulkhead]
    H -->|Có| J[Thử Redis lease có giới hạn]
    J -->|Giành được| I
    J -->|Không| K[Chờ ngắn/jitter rồi đọc lại cache hoặc fallback]
    I --> L[Đọc nguồn; kiểm tra version/generation khi put]
    L --> M[Hoàn tất/release nếu đang sở hữu]
```

### Chiến lược từng tầng

1. **Caffeine L1** giúp tránh Redis RTT cho entry nóng.
2. **Local single-flight** gộp request cùng key trong một JVM.
3. **Redis L2** làm bản sao dùng chung; có thể giữ stale hợp lệ trong cửa sổ soft–hard TTL.
4. **Distributed lease tùy chọn** giảm số instance cùng tải một key khi miss/refresh.
5. **Bounded executor và source semaphore** hạn chế tổng I/O nguồn dù lock gặp lỗi.
6. **Version/generation guard** chặn kết quả loader cũ nạp lại sau invalidation.

Một lỗi phổ biến là tất cả request thua lock đều ngủ **cùng 50 ms** rồi thử lại; điều này chỉ dời cơn bão sang mốc thời gian khác. Dùng jitter, deadline và polling có giới hạn. Sau khi lock holder thành công, các request nên đọc lại cache trước khi cân nhắc tự load.

## 17. Tránh stale refill sau invalidation

Tình huống:

```text
R: acquire lock và đọc Catalog version 17
W: cập nhật Catalog, COMMIT version 18
W: phát event invalidation; Redis cache key bị xóa
R: hoàn tất load trễ và SET cache version 17
```

Một lock trên key refresh không tự biết commit nguồn đã xảy ra. Kể cả R vẫn còn lock, việc **ghi lại v17 sau invalidation** có thể sai.

Các cách giảm rủi ro:

| Cơ chế | Tác dụng | Giới hạn |
| --- | --- | --- |
| **SourceVersion trong value** | So sánh candidate v17 và v18 | Nếu key bị xóa, cache không còn version mới để so |
| **Version floor / tombstone** | Lưu mốc tối thiểu cần đạt sau invalidation | Marker cần độ bền và vòng đời đủ dài, không được lùi sau failover |
| **Namespace generation** | Loader thế hệ cũ không put vào key thế hệ mới | Reader phải dùng con trỏ generation đáng tin |
| **CAS tại cache** | Check-and-write cùng một thao tác nguyên tử | Với Redis Cluster, những key tham gia phải cùng hash slot |
| **Đọc nguồn chuẩn đủ mới** | Tránh replica trả phiên bản lùi | Có thể tăng latency và tải nguồn |
| **Bypass cache** ở quyết định quan trọng | Không chốt nghiệp vụ trên stale value | Mất lợi ích cache ở đúng đường đó |

**Không coi `GET cache == null` là bằng chứng candidate cũ được phép put.** Sau `DEL` do invalidation, key cũng trống. Cần biết *vì sao key trống* hoặc có watermark/generation độc lập.

## 18. Khi một Redis lock là không đủ: ví dụ tồn kho

Giả sử hai Checkout instance dùng Redis lock `lock:inventory:sku42` trước khi cập nhật Inventory database. Nếu Redis lease hết hạn giữa transaction, instance B có thể giành khóa trong khi A vẫn đang ghi. Tệ hơn, một lần failover Redis có thể làm B được cấp khóa dù A vẫn tin mình là owner.

**Cách bảo vệ bất biến không âm kho** có thể nằm ngay tại nguồn:

```sql
UPDATE inventory
SET available = available - :qty,
    version = version + 1
WHERE tenant_id = :tenantId
  AND sku_id = :skuId
  AND available >= :qty;
```

Ứng dụng kiểm tra số dòng cập nhật và xử lý transaction/idempotency phù hợp. Nếu cần bảo vệ thứ tự một workflow dài có worker trễ, nguồn có thể kiểm tra thêm fencing/version trong cùng transaction.

**Lock Redis là tối ưu/điều phối bổ sung**, không thay thế điều kiện update tại nguồn. Cũng không thể gộp SQL commit và Redis `DEL cache` vào một transaction tự động chỉ bằng `@Transactional`.

Đối với invalidation, dùng commit nguồn trước rồi phát event; outbox/CDC giúp giảm rủi ro mất thông báo khi process chết, nhưng vẫn có cửa sổ trễ và cần consumer idempotent/phiên bản.

## 19. Chọn công cụ theo yêu cầu

| Bài toán | Ưu tiên cân nhắc | Vì sao |
| --- | --- | --- |
| Một JVM, nhiều thread đọc một key | Caffeine loader/single-flight local | Ít RTT, không cần distributed coordination |
| Nhiều instance cùng refresh key nóng, trùng lặp chỉ gây tốn chi phí | Redis lease best-effort + backoff, single-flight và giới hạn tải | Giảm QPS nguồn; một ít trùng vẫn có thể chấp nhận |
| Cache-aside đọc stale được trong soft–hard TTL | SWR + refresh coordinator | Người đọc không phải chờ hết refresh |
| Một tác vụ dài cần retry qua restart | Durable queue/claim + idempotency + lease | Có trạng thái phục hồi và theo dõi backlog |
| Bất biến transaction trong một database | Transaction/conditional update/optimistic locking nguồn | Bảo vệ tại nơi dữ liệu đã commit |
| Worker cũ không được ghi sau worker mới | Fencing token đáng tin + guard nguyên tử tại sink | TTL không hủy worker cũ |
| Phối hợp cần semantics consensus | Coordination service có guarantee phù hợp | Redis replication bất đồng bộ không tự cung cấp consensus |
| Nhiều resource thuộc các shard/nguồn khác nhau | Aggregate transaction, reservation hoặc saga có đối soát | Một Redis script/lock không tạo cross-shard transaction |

Vì mỗi cơ chế có chi phí xây dựng và vận hành, hãy **bắt đầu từ safety requirement thật**. Đừng dựng Redlock hoặc một bộ cấp token phức tạp chỉ để refresh một mô tả sản phẩm mà nguồn chịu được vài lượt truy vấn trùng.

## 20. Kiểm thử lỗi và cạnh tranh trước production

Một test chỉ chạy hai thread trong một JVM, không có pause và không có failover, **không đủ** để chứng minh distributed lock. Cần fault injection có timeline rõ:

| Kịch bản | Cách tạo lỗi | Điều cần xác nhận |
| --- | --- | --- |
| **Acquire cạnh tranh** | 100 client thử cùng key | Trong điều kiện primary ổn định chỉ một token nhận OK khi lease còn tồn tại |
| **TTL được gắn nguyên tử** | Process chết ngay sau acquire | Key tự hết hạn; không bị giữ vĩnh viễn vì quên PEXPIRE |
| **Release muộn** | A quá TTL, B nhận lock, A release | Script của A **không** xóa lock B |
| **Renew muộn** | A quá TTL, B nhận lock, A gia hạn | Script của A trả 0; không gia hạn lease B |
| **GC pause dài hơn TTL** | Pause A sau khi đọc nguồn | A không thể ghi lùi resource nhờ sink guard |
| **Partition** | A mất Redis nhưng còn kết nối DB | A không được ghi sai chỉ vì không biết mình đã mất lease |
| **Redis primary failover** | A giành lock chưa replicate, promote replica | Không coi lock là bảo đảm mutual exclusion tuyệt đối; sink vẫn an toàn |
| **Timeout acquire** | Redis có thể đã thực thi nhưng ACK mất | Không thực hiện side effect khi ownership không rõ |
| **Timeout release** | Script đã xóa khóa nhưng ACK mất | Retry theo token không xóa lock người khác |
| **Stale refill** | R load v17; writer commit v18 + evict; R put v17 | Version floor/generation chặn |
| **Redis Cluster CROSSSLOT** | Script dùng lock key và cache key khác tag | Test phát hiện lỗi, không tự chia script thành lệnh rời |
| **Resharding / MOVED / ASK** | Chuyển slot khi đang acquire | Client handle redirect/retry, không retry mù side effect |
| **Queue đầy** | Hàng nghìn key đồng thời refresh | Executor bounded, request không chờ vô hạn |
| **Cold miss khi holder chết** | A giữ lock rồi chết, không ghi cache | Sau TTL request khác có thể load có giới hạn |
| **Cache hard expiry** | Stale đã qua hard, nguồn lỗi | Không trả value quá hạn trái hợp đồng |
| **Revoke quyền/đổi tenant** | Key chứa dữ liệu sai scope | Lock/cache key không làm rò dữ liệu giữa tenant |
| **Counter fence rollback** | Replica chưa có lần tăng mới nhất rồi failover | Không tin sequencer Redis bị lùi; sink phục hồi/fail closed |

### Timeline test fencing

```text
Given:
  A được cấp fence=101
  B sau đó được cấp fence=102
  sink.lastFence=100
When:
  B thực hiện write trước, sink nhận 102 và cập nhật lastFence=102
  A sau GC pause tiếp tục write với 101
Then:
  sink từ chối A vì 101 không lớn hơn 102
  payload mới của B không bị ghi đè
  lock TTL/ownership không được dùng thay điều kiện tại sink
```

Với cache sourceVersion, hãy viết thêm test candidate v17 bị pause rồi v18 commit và invalidation đến trước khi v17 put. Đừng chỉ kiểm tra giữ khóa/release đúng: **mục tiêu cuối là giá trị tại nơi nhận ghi đúng theo hợp đồng**.

## 21. Metric và cảnh báo

| Metric | Ý nghĩa |
| --- | --- |
| `lock_acquire_attempt_total` | Lượng request thực sự cần lock; có đang khóa quá nhiều đường đọc? |
| `lock_acquire_success_total` / `contention_total` | Mức cạnh tranh giữa worker/instance |
| `lock_acquire_latency_p95/p99` | Thời gian chọn owner, bao gồm retry/backoff |
| `lock_lease_age_at_release_ms` | Owner thường giữ lease bao lâu, có gần TTL không? |
| `lock_release_mismatch_total` | Số lần release token không còn khớp |
| `lock_renew_success/failure_total` | Heartbeat có thường mất quyền hoặc Redis lỗi không? |
| `lock_redis_timeout_total` | Lần acquire/renew/release có kết quả không rõ |
| `refresh_inflight` / `refresh_queue_depth` | Lượng công việc đang chạy/chờ |
| `refresh_coalesced_requests` | Single-flight giúp giảm bao nhiêu lượt tải trùng |
| `source_qps` / `source_latency_p99` | Lock có thật sự bảo vệ nguồn hay chỉ chuyển tải sang retry? |
| `stale_write_rejected_total` | Guard tại sink chặn worker trễ bao nhiêu lần |
| `version_floor_missing_total` | Cache mất marker cần thiết cho consistency |
| `cache_age_at_serve_ms` / `version_mismatch_rate` | Có trả entry quá tuổi hoặc không đạt version? |
| `redis_failover_total` / `redis_replication_lag` | Rủi ro state lock/fencing khi topology đổi |
| `cache_eviction_total` / `memory_by_shard` | TTL và pressure bộ nhớ làm mất cache/marker ra sao |
| `api_latency_p95/p99` / `error_rate` | Chi phí phối hợp có làm API chậm và dễ lỗi? |

**Không gắn nguyên văn cache key, owner token, userId hoặc productId không giới hạn vào metric label**; chọn resource class, cache name, instance, reason, outcome và shard có cardinality hữu hạn. Một token bị lộ trong log có thể cho phép kẻ có quyền truy cập Redis release lease ngoài ý muốn.

### Cảnh báo có giá trị

- Tỷ lệ lock timeout hoặc lease-expired trước completion tăng mạnh.
- Một key có nhiều lượt refresh trùng trong thời gian ngắn.
- Nhiều owner báo đang chạy cùng resource do failover.
- Rejected stale write tăng cùng replica lag/invalidation delay.
- Redis failover hoặc network partition trùng với spike nguồn QPS.
- Mất version floor khiến nhiều refresh bị từ chối.
- Lock TTL quá dài làm kéo dài thời gian khôi phục khi holder chết.

## 22. Bài tập thực hành: khóa refresh trên Redis Cluster

Một Product API chạy **6 instance Spring**. Mỗi instance có Caffeine L1, Redis Cluster L2, Catalog PostgreSQL là nguồn chuẩn. Một product hot có 4.000 request/giây; khi cả hai tầng miss, tải Catalog mất p95 khoảng 400 ms. Soft TTL 60 giây, hard TTL 300 giây. Đội ngũ muốn dùng Redis lock TTL 5 giây để hạn chế số instance cùng refresh.

**Timeline giả định:**

1. 10:00:00, A acquire `lock:catalog:{t9:42}` với token `owner-A`; đọc source version 17.
2. 10:00:01, A bị pause 8 giây.
3. 10:00:05, lease A hết hạn.
4. 10:00:06, B acquire cùng key với token `owner-B`; load và put v18.
5. 10:00:09, A tỉnh lại, cố release và put v17.
6. Trong một lần chạy khác, Redis primary P được promote sang replica R chưa replicate lock A.

**Yêu cầu:**

1. Giải thích tại sao cache hit không nên acquire Redis lock; trong trường hợp nào cần thử khóa?
2. Viết lệnh `SET ... NX PX` tạo lease 5 giây cho key có tenant/product đúng.
3. Nếu A gọi `DEL lock` sau khi B đã acquire, chuyện gì xảy ra? Viết script compare-and-delete an toàn.
4. Vì sao token ngẫu nhiên `owner-A` không phải fencing token? Nêu cách dùng fence 101/102 ở sink.
5. Khi A bị pause 8 giây, B đã put v18, điều gì phải ngăn A put v17?
6. Đưa ra ví dụ optimistic update SQL hoặc CAS kiểm tra sourceVersion/generation; vì sao `GET` rồi `SET` ở Java chưa đủ?
7. Với Redis Cluster, đề xuất hash tag để lock key và cache guard key cùng slot nếu script cần xử lý cả hai.
8. Tại sao lock thành công trên primary P rồi failover sang R chưa replicate có thể tạo hai owner? `WAIT` có giải quyết tuyệt đối không?
9. So sánh local single-flight, Redis lease, Redlock và nguồn cấp fence có consensus theo chi phí/vấn đề giải quyết.
10. Nếu A gửi `SET NX PX` nhưng client timeout, có được coi chắc chắn A không có khóa và chạy tác vụ hay không?
11. Lập kế hoạch load test 4.000 request/giây, bao gồm cache lạnh, Redis failover, holder chết, GC pause, hard TTL và stale refill.
12. Đề xuất ít nhất 8 metric và một phương án rollback khi distributed lock làm tăng p99 hoặc tạo retry storm.

**Gợi ý:** Redis lease có thể giảm số refresh trùng trong trạng thái bình thường, nhưng không ngăn A thực thi sau TTL và không bảo đảm lock không mất trong failover. Với cache chỉ cần hiệu năng, single-flight + bounded load có thể đủ. Với correctness, sink phải kiểm tra sourceVersion/fence hoặc transaction nguồn theo hợp đồng.

## 23. Checklist trước khi triển khai

- [ ] Đã xác định lock dùng **tối ưu hiệu năng** hay bảo vệ **bất biến nghiệp vụ**.
- [ ] Có hợp đồng safety/liveness rõ ràng và failure model cho Redis/client/nguồn.
- [ ] Acquire dùng một command `SET NX PX` với TTL và owner token mới, không tách `SETNX` và `PEXPIRE`.
- [ ] Owner token đủ khó trùng; không nhầm token ngẫu nhiên với fencing token có thứ tự.
- [ ] Release dùng compare-and-delete nguyên tử, không `DEL` vô điều kiện.
- [ ] Gia hạn lease (nếu có) kiểm tra owner token, giới hạn retry và xử lý mất quyền.
- [ ] Worker bị pause quá TTL vẫn bị chặn ghi sai bằng version/fencing ở sink.
- [ ] Nếu dùng fencing, token không lùi/không lặp theo failure model và sink kiểm tra nguyên tử.
- [ ] Redis replication/failover được mô hình hóa; không coi `WAIT` là consensus/durability tuyệt đối.
- [ ] Redlock (nếu chọn) có tài liệu về giả định thời gian, quorum, failure mode và giới hạn; không tuyên bố safety vô điều kiện.
- [ ] Redis Cluster key dùng hash tag đúng khi thao tác Lua multi-key cần cùng slot, không gom cả tenant lớn vào một slot.
- [ ] Timeout acquire/release có chính sách kết quả không rõ, không retry mù lệnh không idempotent.
- [ ] Lock không nằm trên mọi cache hit; local single-flight xử lý tải trùng trong JVM trước.
- [ ] Có bounded executor/queue, source semaphore, acquisition deadline, jitter và retry budget.
- [ ] Cache soft/hard TTL, business deadline và quyền truy cập không bị lease override.
- [ ] Invalidation sau commit có version/generation guard; stale refill được test.
- [ ] Tác vụ nghiệp vụ nhạy cảm dùng nguồn có thẩm quyền và transaction/conditional update.
- [ ] Có test GC pause, lease expiry, Redis failover, replica lag, cross-slot, holder crash, stale write và cold miss.
- [ ] Có metric contention, release mismatch, renew failure, source QPS, version rejection, p99, memory và failover.
- [ ] Có kế hoạch tắt distributed lock/chuyển sang fallback có giới hạn khi cache coordinator lỗi.

## Kết luận

**Khóa phân tán trên Redis là một lease hữu hạn giúp phối hợp worker, không phải một lời hứa rằng worker cũ sẽ dừng hoặc không bao giờ có hai holder sau sự cố.** Dùng `SET NX PX` với token ngẫu nhiên, compare-and-delete và gia hạn có kiểm tra token để tránh các lỗi quản lý khóa cơ bản. Nhưng GC pause, network partition, failover bất đồng bộ và kết quả timeout không rõ vẫn có thể khiến một holder cũ tiếp tục chạy. Khi cần bảo vệ dữ liệu, hãy để **nguồn hoặc sink có thẩm quyền** thực hiện kiểm tra version/fencing/CAS nguyên tử; với cache refresh chỉ nhằm giảm tải, kết hợp single-flight, backpressure, TTL/invalidation và giới hạn retry thường thực dụng hơn việc đòi hỏi một distributed lock tuyệt đối. Chỉ kết luận thiết kế đạt yêu cầu sau khi kiểm thử failure mode và đo độ trễ, tải nguồn, độ mới cùng tính đúng của kết quả.
