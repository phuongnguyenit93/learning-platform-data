# Lease, fencing token và giới hạn an toàn khi tiến trình bị treo

## Mục tiêu và bối cảnh

Trong chương **Mẫu ứng dụng** của module **DATABASE_ENGINE_KEY_VALUE_REDIS**, Redis có thể phối hợp công việc giữa nhiều tiến trình Java bằng những thao tác nguyên tử trên String và TTL. Ví dụ: chỉ một instance được chạy tác vụ tái tính bảng xếp hạng, tạo báo cáo hoặc xử lý một đối tượng tại một thời điểm. Một cách phổ biến là tạo **lease** trong Redis: quyền tạm thời được gắn với một key có thời hạn.

Tuy nhiên, có một rủi ro dễ bị đánh giá thấp: tiến trình đang giữ lease có thể **bị treo**, tạm ngừng vì stop-the-world GC, scheduler, mất kết nối hoặc máy ảo bị tạm dừng. Redis vẫn cho lease hết hạn và trao quyền cho tiến trình khác. Khi tiến trình cũ chạy tiếp, nó có thể thực hiện một thao tác ghi nguy hiểm dù **không còn quyền sở hữu**.

Bài này kết nối kiến thức Redis String, TTL, Lua scripting, replication, Redis Cluster và Java client với **fencing token**: một số thứ tự tăng dần mà **tài nguyên đích** dùng để chặn yêu cầu từ người giữ lease cũ.

Sau bài học, bạn có thể:

1. Phân biệt **mutex/lock**, **lease**, **owner token**, **fencing token** và **idempotency key**.
2. Cấp, gia hạn và giải phóng lease bằng Lua có kiểm tra quyền sở hữu.
3. Phân tích lỗi stale worker sau GC pause, timeout, network partition và failover.
4. Thiết kế một tài nguyên đích kiểm tra fencing token **nguyên tử cùng thao tác ghi**.
5. Nhận diện giới hạn của bộ đếm `INCR` trong Redis khi replication bất đồng bộ, restart hoặc eviction.
6. Dùng Java/Spring Data Redis, SQL guard, phép đo và thí nghiệm lỗi để lựa chọn cơ chế phù hợp mức độ quan trọng của nghiệp vụ.

> **Giả định:** Ví dụ tập trung vào Redis Open Source tự quản trị và một tác vụ chạy trên nhiều instance Java. SQL DB là nơi lưu kết quả nghiệp vụ. Redis lease chủ yếu giúp tránh làm trùng việc; mọi bảo đảm chống ghi cũ phải được xác minh tại tài nguyên đích. Nếu Redis trực tiếp là nguồn dữ liệu chính, hoặc tác vụ ghi sang một dịch vụ bên ngoài, cần thiết kế ranh giới bảo vệ tương ứng với chính tài nguyên đó.

## 1. Các khái niệm không được nhầm lẫn

| Khái niệm | Ví dụ | Giải quyết vấn đề gì? | Chưa giải quyết gì? |
| --- | --- | --- | --- |
| **Distributed lock** | Key Redis tồn tại khi một worker đang giữ quyền | Hạn chế nhiều worker cùng bắt đầu công việc | Worker cũ có thể tiếp tục sau khi lock đã mất |
| **Lease** | Quyền có TTL 30 giây | Tự giải phóng quyền khi holder chết hoặc mất kết nối | TTL không thể thu hồi CPU, thread hay request đã gửi đi |
| **Owner token** | UUID ngẫu nhiên `6f1e...` lưu ở value của lock | Chỉ holder đúng mới được gia hạn/xóa lock | UUID không có thứ tự: không biết holder nào mới hơn |
| **Fencing token** | 101, 102, 103, ... | Tài nguyên đích từ chối thao tác mang epoch cũ | Không có tác dụng nếu nơi nhận không kiểm tra |
| **Idempotency key** | `job-123:export:attempt-7` | Retry cùng tác dụng không gây lặp kết quả | Không thay thế quy tắc về holder nào được phép ghi |
| **Resource guard** | SQL `WHERE active_fence = :fence` | Biến fence thành điều kiện có hiệu lực tại nơi ghi | Không bảo vệ được API ngoài nếu API không hỗ trợ kiểm tra này |

**Owner token** và **fencing token** phục vụ hai mục đích khác nhau. Owner token là định danh ngẫu nhiên cho **một lần chiếm lease** để release/renew không làm hỏng quyền của người khác. Fencing token là một **thứ tự** để nơi nhận biết yêu cầu nào đã lỗi thời.

### 1.1. Lock có TTL không đồng nghĩa với độc quyền tuyệt đối

Giả sử Redis có key:

```text
jobs:{report-42}:lease = "worker-A/uuid-1"
TTL = 30000 ms
```

Trong lúc key tồn tại và các lệnh tới **cùng một Redis primary** được thực thi tuần tự, `SET ... NX PX` giúp một worker thắng cuộc tranh quyền. Nhưng TTL chỉ bảo đảm Redis có thể chấp nhận một holder khác **sau khi key hết hạn**. Nó **không ngăn holder cũ đang chạy tiếp**.

Không có Redis command nào tự động dừng một thread Java đã bị treo rồi tỉnh lại. Một HTTP request hoặc câu SQL mà thread cũ gửi đến nơi khác cũng không tự bị hủy chỉ vì Redis key đã hết TTL.

## 2. Tình huống nguy hiểm: worker cũ tỉnh lại

Giả sử W1 đang tạo báo cáo và lưu kết quả vào SQL; lease 30 giây.

```mermaid
sequenceDiagram
  participant W1 as Worker 1
  participant R as Redis
  participant W2 as Worker 2
  participant DB as SQL / tài nguyên đích
  W1->>R: SET lease owner-A NX PX 30000
  R-->>W1: OK
  Note over W1: W1 tải dữ liệu rồi bị GC pause 45 giây
  Note over R: Lease của W1 hết hạn
  W2->>R: SET lease owner-B NX PX 30000
  R-->>W2: OK
  W2->>DB: Ghi báo cáo mới
  DB-->>W2: Thành công
  Note over W1: W1 chạy tiếp sau GC
  W1->>DB: Ghi báo cáo cũ
  DB-->>W1: Thành công nếu không có guard
```

Khi không có fencing:

| Thời điểm | Redis lease | Worker đang làm | Hậu quả có thể xảy ra |
| --- | --- | --- | --- |
| T0 | owner-A | W1 bắt đầu xử lý dữ liệu phiên bản 7 | Bình thường |
| T1 | owner-A | W1 bị treo 45 giây | Không thể tự gia hạn khi bị treo |
| T2 | Hết hạn | W1 vẫn có dữ liệu cũ trong RAM | Redis không biết thread còn sống |
| T3 | owner-B | W2 nhận quyền và ghi phiên bản 8 | Dữ liệu mới được lưu |
| T4 | owner-B | W1 tỉnh lại và gửi bản v7 | Có thể ghi đè kết quả mới |
| T5 | owner-B | W1 thử xóa lease | Phải bị từ chối để không xóa lease của W2 |

Kiểm tra owner token khi **giải phóng lease** chặn lỗi ở T5 nhưng **không chặn thao tác ghi cũ ở T4**. Kiểm tra lease lại một lần trước khi ghi cũng chưa đủ: tiến trình có thể tạm dừng **ngay sau lần kiểm tra** và tỉnh lại khi lease đã hết hạn.

Do đó, một thiết kế an toàn phải phân biệt:

- **Phối hợp:** Redis lease giúp giảm khả năng có hai worker chủ động chạy cùng việc.
- **Chặn tác dụng cũ:** Tài nguyên nhận ghi kiểm tra fencing token trước khi áp dụng thay đổi.

## 3. Vòng đời lease: acquire → work → renew → release

```mermaid
flowchart TD
  A["Worker muốn làm việc"] --> B["Acquire Redis lease (NX + TTL)"]
  B --> C{"Được cấp?"}
  C -->|Không| D["Backoff có jitter / chờ lượt sau"]
  C -->|Có| E["Nhận owner token + fencing token"]
  E --> F["Đăng ký fence ở tài nguyên đích"]
  F --> G{"Fence được chấp nhận?"}
  G -->|Không| H["Dừng, không tạo tác dụng"]
  G -->|Có| I["Thực hiện từng bước có kiểm tra fence"]
  I --> J{"Còn việc?"}
  J -->|Có| K["Gia hạn lease nếu vẫn là owner"]
  K -->|Gia hạn được| I
  K -->|Mất lease hoặc không chắc chắn| H
  J -->|Không| L["Release nếu owner token khớp"]
```

Một vòng đời hợp lý có các điều kiện:

1. **Acquire:** một lệnh nguyên tử cấp quyền với TTL và owner token **khác nhau cho từng lần thử**.
2. **Fencing:** mỗi lượt cấp quyền có fencing token mới hơn; tài nguyên đích chấp nhận token hợp lệ theo trật tự.
3. **Work:** mọi thao tác ghi nhạy cảm đều đưa token đến nơi có cơ chế thực thi điều kiện.
4. **Renew:** chỉ gia hạn nếu value Redis vẫn khớp owner token; gia hạn thất bại phải dẫn tới **ngừng lập kế hoạch ghi tiếp**.
5. **Release:** chỉ xóa lease nếu đúng owner; không xóa lock của holder kế tiếp.
6. **Recovery:** nếu kết quả acquire/renew/release không chắc chắn do timeout, xử lý như trạng thái không chắc chắn; không giả định “request lỗi là Redis chưa làm”.

**Chọn TTL:** Ví dụ lease 30 giây, worker có thể kiểm tra/renew khoảng mỗi 10 giây. Đây là **tham số thử nghiệm**, cần tính p99 độ trễ Redis, CPU, GC pause, scheduling, connection timeout và thời gian làm mỗi bước. Không có TTL hữu hạn nào bảo đảm một tiến trình không thể bị treo lâu hơn TTL.

Renewal chạy trên thread riêng có thể vẫn tiếp tục khi business worker kẹt logic, nhưng việc “lease còn tồn tại” cũng không chứng minh tác vụ đang tiến triển đúng. Ngược lại, một stop-the-world GC pause có thể dừng cả heartbeat thread. **Heartbeat và cancellation là công cụ liveness/giảm lãng phí**, còn fencing ở nơi ghi mới là chốt bảo vệ dữ liệu.

## 4. Mẫu Redis cơ bản: owner token + lease

Nếu **chưa cần fencing**, mẫu tối thiểu dùng `SET key randomValue NX PX ttlMs`:

```bash
redis-cli SET 'jobs:{report-42}:lease' 'owner-A-uuid' NX PX 30000
redis-cli GET 'jobs:{report-42}:lease'
redis-cli PTTL 'jobs:{report-42}:lease'
```

`NX` nghĩa là chỉ tạo key khi chưa tồn tại. `PX 30000` gắn hạn 30 giây **cùng lệnh tạo**; nếu tách `SETNX` và `PEXPIRE`, process có thể chết ở giữa để lại key không hết hạn.

### 4.1. Không release bằng DEL vô điều kiện

Giả sử W1 có owner-A, nhưng key đã hết hạn và W2 tạo owner-B. Nếu W1 chạy `DEL lease`, nó **xóa quyền của W2**.

Phải dùng Lua so sánh value và delete **nguyên tử**:

```lua
-- KEYS[1]: lease key
-- ARGV[1]: owner token ngẫu nhiên của lần acquire
if redis.call('GET', KEYS[1]) == ARGV[1] then
    return redis.call('DEL', KEYS[1])
end
return 0
```

Một chuỗi `GET` rồi `DEL` trong hai request riêng vẫn có race: key có thể hết hạn và bị holder khác tạo lại giữa hai lệnh. Lua chặn lệnh Redis khác xen vào giữa việc so sánh và xóa trên cùng primary.

### 4.2. Gia hạn chỉ khi còn là owner

```lua
-- KEYS[1]: lease key
-- ARGV[1]: owner token
-- ARGV[2]: TTL mới tính bằng millisecond
local ttl = tonumber(ARGV[2])
if not ttl or ttl <= 0 then
    return redis.error_reply('invalid ttl')
end

if redis.call('GET', KEYS[1]) == ARGV[1] then
    return redis.call('PEXPIRE', KEYS[1], ttl)
end
return 0
```

Renew trả `1` khi thành công, `0` nếu lease không thuộc về holder hoặc không tồn tại. Khi Redis timeout, outcome có thể **không rõ**: server có thể đã gia hạn nhưng client không nhận được response. Với tác vụ nhạy cảm, worker nên dừng phát sinh ghi mới nếu không thể xác nhận điều kiện an toàn, đồng thời tài nguyên đích phải kiểm tra fence.

**Tránh các lỗi sau:** tái sử dụng owner UUID giữa các lần acquire độc lập; đặt TTL vô hạn; gia hạn không kiểm tra owner; đổi owner bằng một lệnh `SET` ghi đè; hoặc xóa toàn bộ lock key theo lịch khi không biết ai đang nắm quyền.

## 5. Cấp fencing token cùng lease bằng Lua

Fencing token là số thứ tự tăng dần mỗi lần một holder mới được cấp quyền:

```text
W1 acquire → fence=101
W1 hết lease
W2 acquire → fence=102
W1 tỉnh lại và gửi write(fence=101) → tài nguyên đích từ chối
W2 write(fence=102) → tài nguyên đích chấp nhận
```

Trong một Redis primary ổn định, có thể dùng **`INCR`** để sinh số thứ tự. Để tránh race giữa kiểm tra lock, tăng sequence và đặt TTL, gom vào cùng Lua script:

```lua
-- KEYS[1]: jobs:{report-42}:lease
-- KEYS[2]: jobs:{report-42}:fence-seq
-- ARGV[1]: owner UUID mới cho từng lần acquire
-- ARGV[2]: TTL lease tính bằng ms
local ttl = tonumber(ARGV[2])
if not ttl or ttl <= 0 or ttl % 1 ~= 0 or ARGV[1] == '' then
    return redis.error_reply('invalid lease arguments')
end

-- Script chạy nguyên tử đối với các lệnh khác trên cùng primary.
if redis.call('EXISTS', KEYS[1]) == 1 then
    return {0, 0, redis.call('PTTL', KEYS[1])}
end

local fence = redis.call('INCR', KEYS[2])
redis.call('SET', KEYS[1], ARGV[1], 'PX', ttl)
return {1, fence, ttl}
```

Kết quả `{acquired, fence, remainingTtlMs}` có ý nghĩa:

- `{1, 101, 30000}`: worker nhận quyền với owner UUID của nó và fence 101.
- `{0, 0, 17000}`: lease đang có holder khác; có thể chờ có giới hạn, jitter hoặc trả busy.
- Token `fence-seq` **không được đặt TTL** trong thiết kế này vì tái tạo từ 0 có thể cấp một số đã sử dụng trước đó. Không để eviction làm mất sequence.

Tên key `jobs:{report-42}:lease` và `jobs:{report-42}:fence-seq` dùng cùng hash tag `{report-42}`, nên Redis Cluster đặt chúng trên **cùng hash slot** và có thể chạy Lua script với hai key. Không dùng tag chung như `{all-jobs}` cho toàn hệ thống vì nó dồn tải về một shard.

Tại sao script kiểm tra `EXISTS` rồi mới `INCR`? Khi lease đã bị giữ, không cần tăng fence. Nếu script lỗi sau một lần cập nhật hoặc client timeout mà không nhận response, Redis **không cung cấp rollback transaction kiểu SQL cho tất cả side effect Lua**: phải xử lý outcome không chắc chắn. Chủ sở hữu và fencing token chỉ được xem là đã cấp khi client nhận kết quả hợp lệ, hoặc có một giao thức phục hồi rõ ràng. Với bản demo này, có thể chờ lease hết hạn khi không chắc chắn thay vì tự suy đoán và tiếp tục tác vụ.

### 5.1. Thử trên redis-cli

Lưu đoạn Lua trên vào file `acquire-lease.lua` tại môi trường thực hành rồi chạy:

```bash
redis-cli --eval acquire-lease.lua \
  'jobs:{report-42}:lease' 'jobs:{report-42}:fence-seq' \
  , 'owner-A-uuid' 30000

redis-cli GET 'jobs:{report-42}:lease'
redis-cli PTTL 'jobs:{report-42}:lease'
redis-cli GET 'jobs:{report-42}:fence-seq'
```

Dấu phẩy trong cú pháp `--eval` ngăn cách danh sách key với `ARGV`. Để thấy fence tăng, release bằng script an toàn ở mục 4 hoặc đợi TTL hết hạn, sau đó acquire với **UUID khác**. Không thử kiểu treo process hoặc xóa lock của dịch vụ production.

### 5.2. Giới hạn đặc biệt của Redis INCR khi failover

Một câu trả lời **không đầy đủ** thường là: “`INCR` tăng dần, nên fencing token luôn đơn điệu.” Điều này chỉ đúng trong phạm vi state nhất quán của Redis primary đang xử lý. Khi Redis dùng **replication bất đồng bộ**, có thể xảy ra:

```text
Primary P:  fence-seq = 100
W1 acquire → INCR trả 101, tác dụng đã ghi sang SQL
P mất kết nối trước khi replica R nhận được 101
R được promote nhưng fence-seq vẫn là 100
W2 acquire → INCR cũng trả 101
```

Khi đó, hai lần acquire khác nhau có thể mang **cùng fencing token**. Tình huống tương tự có thể xuất hiện khi restore snapshot cũ, dữ liệu sequence bị eviction hoặc reset, hay replication chưa bảo toàn phần ghi cuối.

`WAIT` có thể yêu cầu replica xác nhận đã nhận một số lệnh ghi, nhưng **không** tự biến Redis replication/failover thành linearizable consensus hoặc bảo đảm mọi ghi sống sót qua mọi sự cố. Cấu hình AOF/RDB ảnh hưởng khả năng khôi phục nhưng không tự giải quyết bài toán cấp token có thứ tự tuyệt đối qua failover.

Vì vậy, **Redis INCR + Lua là ví dụ phối hợp trong điều kiện Redis state không bị rollback**. Với dữ liệu quan trọng cần fence được công nhận nghiêm ngặt qua crash/failover, nên phát token từ nguồn **strongly consistent** như transaction SQL có khóa hàng/sequence phù hợp, hoặc hệ thống coordination có thứ tự revision và bảo đảm tương ứng; tài nguyên nhận ghi phải thực sự kiểm tra token đó.

## 6. Fencing chỉ an toàn khi tài nguyên đích chấp nhận và kiểm tra

Có lease và token là bước đầu. Điều kiện quan trọng nhất là **nơi thực hiện tác dụng** phải từ chối thao tác lỗi thời.

### 6.1. Hai cách nhìn đúng về guard

**Cách A — cập nhật có điều kiện theo token lớn nhất đã áp dụng:** tài nguyên lưu `highest_fence`, mỗi mutation chỉ được thực hiện nếu token đến **không nhỏ hơn** watermark thích hợp. Việc so sánh và tác dụng phải **nguyên tử**, ví dụ trong cùng SQL statement/transaction. Nếu một worker đã áp dụng fence 102, write mang 101 sẽ bị chặn.

**Cách B — đăng ký chủ sở hữu trước khi thực hiện công việc:** mỗi worker khi acquire phải **đăng ký token mới tại resource** và resource nâng `active_fence`. Sau đó, mọi mutation yêu cầu `active_fence = incomingFence`. Khi W2 đăng ký 102, W1 mang 101 bị chặn cho dù chưa có write kết quả nào từ W2. Cách B cho phép tạo một hàng rào rõ ràng **trước lúc W2 bắt đầu thao tác**.

Lưu ý thời điểm: nếu W2 **vừa được Redis cấp lease** nhưng chưa đăng ký fence lên resource, W1 có thể còn ghi trước khi resource biết epoch mới. Với mục tiêu an toàn nghiêm ngặt ngay từ lúc quyền đổi chủ, cần làm thao tác đăng ký fence trở thành một phần của **giao thức cấp quyền có authority chung** hoặc bảo đảm mọi tác dụng đi qua một điểm chấp thuận token nhất quán. Không được hứa rằng Redis lease và SQL fence luôn đổi cùng một thời điểm khi chúng là hai hệ thống riêng.

### 6.2. SQL guard theo cách B

Giả sử `report_jobs` lưu kết quả nghiệp vụ:

```sql
CREATE TABLE report_jobs (
    job_id TEXT PRIMARY KEY,
    active_fence BIGINT NOT NULL DEFAULT 0,
    report_json JSONB,
    updated_at TIMESTAMPTZ
);
```

Khi W2 có fence 102 và trước khi làm việc, đăng ký epoch ở SQL:

```sql
-- Chạy như một transaction SQL; tham số là giá trị thực tế.
UPDATE report_jobs
SET active_fence = :incoming_fence
WHERE job_id = :job_id
  AND active_fence < :incoming_fence;
```

Phải kiểm tra **số hàng được cập nhật**. Nếu bằng 0, incoming fence đã cũ, bằng hoặc nhỏ hơn guard, hoặc job không tồn tại; không được coi như đã đăng ký thành công. Một lần thử mới cần token mới; với chính sách retry idempotent token bằng nhau phải có cách nhận diện cùng holder an toàn, không đơn giản chấp nhận mọi token bằng nhau từ các holder khác.

Sau đó, mọi ghi kết quả dùng đúng fence đã đăng ký:

```sql
UPDATE report_jobs
SET report_json = CAST(:json AS jsonb),
    updated_at = now()
WHERE job_id = :job_id
  AND active_fence = :worker_fence;
```

Nếu W1 mang fence 101 trong khi `active_fence = 102`, câu `UPDATE` ảnh hưởng **0 hàng**; ứng dụng phải hiểu đó là **stale owner**, dừng công việc và không retry bằng cách bỏ điều kiện fence.

Nếu thao tác gồm nhiều câu SQL hoặc thay đổi nhiều bảng, việc kiểm tra fence và **toàn bộ tác dụng** phải nằm trong **cùng transaction**, có khóa/cách ly thích hợp để guard không thay đổi giữa lúc kiểm tra và commit. Chỉ `SELECT active_fence` trước rồi ghi ở một transaction khác vẫn là race kiểu check-then-act.

Có thể bổ sung `last_request_id` và uniqueness ở DB để ngăn một worker **cùng fence** apply một tác dụng hai lần; fencing không thay thế idempotency.

### 6.3. Phát token từ SQL nếu yêu cầu bảo đảm nghiêm ngặt

Một cách để tránh Redis sequence bị rollback là dùng chính SQL resource như **authority cho epoch**:

```sql
-- Khi một owner mới được chấp thuận, cấp epoch từ SQL.
UPDATE report_jobs
SET active_fence = active_fence + 1
WHERE job_id = :job_id
RETURNING active_fence;
```

Một transaction SQL tuần tự hóa update trên cùng hàng và tăng epoch có thứ tự theo authority này. Worker phải có Redis lease hoặc qua quy trình tranh quyền phù hợp **trước** khi xin epoch; sau khi có epoch, nó thực hiện mọi mutation bằng điều kiện `active_fence = :epoch`. Nếu worker không giữ được Redis lease nhưng vẫn có quyền xin epoch, có thể chặn worker hợp lệ khác gây gián đoạn; vì vậy cần kiểm soát luồng cấp quyền và **quyền gọi** SQL authority, không chỉ tạo sequence rồi xem như an toàn toàn hệ thống.

Với bài toán đòi hỏi bảo đảm mạnh ở cả việc cấp quyền và thứ tự ghi, thiết kế **lease/epoch cùng tại một hệ thống điều phối nhất quán** (SQL row transaction, etcd, ZooKeeper theo semantics được hỗ trợ) thường dễ lập luận hơn việc phối hợp hai nguồn trạng thái độc lập. Nếu SQL đã quyết định ai được ghi, Redis lease có thể chỉ đóng vai trò giảm công việc trùng, không được coi là nguồn an toàn cuối.

### 6.4. Bảo vệ được và không bảo vệ được những tác dụng nào?

| Tác dụng | Cách thực thi fencing | Khó khăn |
| --- | --- | --- |
| Cập nhật SQL record | `UPDATE ... WHERE active_fence = :fence` trong transaction | Kiểm tra row count và cạnh tranh cùng row |
| Cập nhật Redis String/Hash cùng slot | Lua so sánh watermark và mutation nguyên tử | Failover, eviction, token authority vẫn là rủi ro |
| Ghi object storage có version | Dịch vụ lưu trữ phải hỗ trợ điều kiện CAS/version hoặc manifest guard nhất quán | Một PUT không điều kiện có thể ghi đè kết quả mới |
| Gửi lệnh đến dịch vụ khác | Dịch vụ đích nhận, lưu và kiểm tra fencing token | Không thể bảo vệ nếu API đích không hỗ trợ |
| Gửi email hoặc tác động vật lý | Thường cần outbox, idempotency và protocol nghiệp vụ riêng | Không thể “thu hồi” tác dụng đã xảy ra |

Nếu resource không hỗ trợ từ chối thao tác lỗi thời, **chỉ thêm fencing token vào log hoặc payload không có tác dụng bảo vệ**. Với external API không kiểm soát được, cần xem xét idempotency key do bên nhận hỗ trợ, trạng thái giao dịch nghiệp vụ và quy trình bù trừ.

## 7. Java với Spring Data Redis: cấp và quản lý lease

Đoạn mã dưới đây dùng `StringRedisTemplate` và `DefaultRedisScript` để gọi các Lua script acquire/renew/release. Cấu hình Redis Cluster/Sentinel, TLS/ACL, timeout và Spring transaction manager tùy môi trường. Đây là ví dụ Java 17+ về **phối hợp**; nguồn fence Redis có giới hạn failover đã nêu ở mục 5.2.

### 7.1. Service lease tối giản

```java
import java.util.List;
import java.util.Objects;
import java.util.Optional;
import java.util.UUID;

import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.data.redis.core.script.DefaultRedisScript;
import org.springframework.stereotype.Service;

@Service
public class RedisLeaseService {

    private static final String ACQUIRE = """
        local ttl = tonumber(ARGV[2])
        if not ttl or ttl <= 0 or ttl % 1 ~= 0 or ARGV[1] == '' then
            return redis.error_reply('invalid lease arguments')
        end
        if redis.call('EXISTS', KEYS[1]) == 1 then
            return {0, 0, redis.call('PTTL', KEYS[1])}
        end
        local fence = redis.call('INCR', KEYS[2])
        redis.call('SET', KEYS[1], ARGV[1], 'PX', ttl)
        return {1, fence, ttl}
        """;

    private static final String RENEW = """
        local ttl = tonumber(ARGV[2])
        if not ttl or ttl <= 0 then
            return redis.error_reply('invalid ttl')
        end
        if redis.call('GET', KEYS[1]) == ARGV[1] then
            return redis.call('PEXPIRE', KEYS[1], ttl)
        end
        return 0
        """;

    private static final String RELEASE = """
        if redis.call('GET', KEYS[1]) == ARGV[1] then
            return redis.call('DEL', KEYS[1])
        end
        return 0
        """;

    private final StringRedisTemplate redis;
    private final DefaultRedisScript<List> acquireScript = listScript(ACQUIRE);
    private final DefaultRedisScript<Long> renewScript = longScript(RENEW);
    private final DefaultRedisScript<Long> releaseScript = longScript(RELEASE);

    public RedisLeaseService(StringRedisTemplate redis) {
        this.redis = redis;
    }

    private static DefaultRedisScript<List> listScript(String source) {
        DefaultRedisScript<List> script = new DefaultRedisScript<>();
        script.setScriptText(source);
        script.setResultType(List.class);
        return script;
    }

    private static DefaultRedisScript<Long> longScript(String source) {
        DefaultRedisScript<Long> script = new DefaultRedisScript<>();
        script.setScriptText(source);
        script.setResultType(Long.class);
        return script;
    }

    public record Lease(String resourceId, String owner, long fence) { }

    private static String holderKey(String resourceId) {
        // resourceId phải được xác thực/chuẩn hóa; hash tag dùng cho cùng resource.
        return "jobs:{" + resourceId + "}:lease";
    }

    private static String fenceKey(String resourceId) {
        return "jobs:{" + resourceId + "}:fence-seq";
    }

    public Optional<Lease> acquire(String resourceId) {
        Objects.requireNonNull(resourceId);
        String owner = UUID.randomUUID().toString();
        List<?> result = redis.execute(
            acquireScript,
            List.of(holderKey(resourceId), fenceKey(resourceId)),
            owner, "30000"
        );

        if (result == null || result.size() != 3) {
            throw new IllegalStateException("Unexpected lease reply");
        }
        if (((Number) result.get(0)).longValue() != 1L) {
            return Optional.empty();
        }
        long fence = ((Number) result.get(1)).longValue();
        return Optional.of(new Lease(resourceId, owner, fence));
    }

    public boolean renew(Lease lease) {
        Long result = redis.execute(
            renewScript,
            List.of(holderKey(lease.resourceId())),
            lease.owner(), "30000"
        );
        return Long.valueOf(1).equals(result);
    }

    public boolean release(Lease lease) {
        Long result = redis.execute(
            releaseScript,
            List.of(holderKey(lease.resourceId())),
            lease.owner()
        );
        return Long.valueOf(1).equals(result);
    }
}
```

Trong Spring Data Redis, `RedisScript` có thể sử dụng cơ chế cache script SHA/fallback của client phù hợp. Chạy qua Redis Cluster phải khai báo mọi key của script trong `KEYS` và đặt chúng cùng hash slot. Dữ liệu kết quả từ Lua được đọc dưới dạng Redis reply; cấu hình serializer/result type phải phù hợp dự án.

Mẫu không có scheduler heartbeat, retry policy, cảnh báo hoặc kiểm tra độ lớn fence. Một service production cần thêm những phần đó; **không** diễn giải mã mẫu thành một distributed lock cung cấp an toàn tuyệt đối khi Redis failover.

### 7.2. Điều phối công việc với resource guard

Ví dụ cấu trúc điều phối (pseudocode Java nhằm làm rõ trình tự; `reportRepository` phải thực thi guard trong SQL như mục 6):

```java
void runReport(String reportId) {
    var maybeLease = leaseService.acquire(reportId);
    if (maybeLease.isEmpty()) {
        return; // một worker khác đang làm; retry theo lịch riêng
    }

    var lease = maybeLease.get();
    try {
        boolean registered = reportRepository.registerFence(
            reportId, lease.fence()
        ); // UPDATE ... WHERE active_fence < incoming_fence

        if (!registered) {
            return; // không được phép ghi vì fence không còn hợp lệ
        }

        while (hasNextChunk(reportId)) {
            if (!leaseService.renew(lease)) {
                throw new LostLeaseException();
            }

            var chunk = computeNextChunk(reportId);
            boolean written = reportRepository.writeChunkIfFenceMatches(
                reportId, lease.fence(), chunk
            ); // SQL guard và write cùng transaction

            if (!written) {
                throw new StaleWorkerException();
            }
        }
    } finally {
        try {
            leaseService.release(lease);
        } catch (Exception e) {
            // Ghi metric/cảnh báo. TTL vẫn dọn lease nếu process không release được.
            log.warn("Lease release failed for {}", reportId, e);
        }
    }
}
```

**Điểm quan trọng trong review:** `computeNextChunk` có thể mất nhiều thời gian hoặc bị treo **sau khi renew**. Không thể dùng kiểm tra renew ngay trước compute để bảo đảm quyền vẫn còn lúc ghi; `writeChunkIfFenceMatches` phải kiểm tra fence **ở ngay tài nguyên SQL**. Nếu Redis timeout trong renew, xử lý lỗi thành nhánh dừng; không giữ làm việc trong trạng thái không biết còn lease hay không.

Khi resource dùng **SQL-generated fence** đáng tin hơn, thay `lease.fence()` ở trên bằng epoch đã được cấp và lưu trong SQL authority. Redis vẫn có thể điều phối ai được ưu tiên bắt đầu, trong khi SQL bảo đảm stale owner không ghi đè. Nếu nhiều worker viết các chunk song song với **cùng fence**, cũng cần idempotency và thứ tự chunk; fencing chỉ xác định epoch, không tự xác định thứ tự mọi thao tác bên trong epoch.

## 8. Những giới hạn an toàn không được che giấu

### 8.1. Redis lock chỉ bảo đảm trên trạng thái mà node hiện thấy

Một Redis primary đơn lẻ có thể xử lý `SET NX PX`/Lua nguyên tử. Nhưng failover có replication bất đồng bộ khiến lock của holder cũ chưa được sao chép sang replica. Replica thành primary có thể cấp lock khác dù W1 vẫn đang chạy. Vậy đã có thể có **hai worker tưởng mình giữ lease**.

Không thể suy ra “không bao giờ có hai holder” chỉ từ việc dùng Redis Cluster/Sentinel. Cũng không nên xem Redis persistence là giao thức consensus. Muốn giới hạn tác dụng sai, nguồn dữ liệu đích phải kiểm tra fence; muốn phát token không quay lui, cần authority đủ mạnh như đã bàn.

### 8.2. Clock, TTL và sự tạm dừng của tiến trình

- Redis tính hết hạn key trên đồng hồ máy chủ. Đồng bộ thời gian và thay đổi clock của hạ tầng có thể ảnh hưởng hành vi TTL.
- Một worker có thể bị GC pause, container freeze, debugger pause hoặc network partition lâu hơn TTL.
- `PTTL` trả thời gian còn lại **ở thời điểm Redis xử lý lệnh**, không phải cam kết thời gian tối thiểu cho mọi code Java chạy sau đó.
- Renew thành công không biến tất cả network request đang bay thành atomic, và không buộc resource ngoài Redis biết trạng thái lease.
- Một timer heartbeat có thể trễ hoặc không chạy khi CPU/GC bị chặn; không dùng tín hiệu “thread còn sống” thay cho fencing.

### 8.3. Điều kiện đủ để từ chối stale worker

Một cơ chế fencing hữu ích cần cùng lúc:

1. Token mới **lớn hơn** token cũ theo một authority không thể tự ý quay lui.
2. Mọi thao tác ghi quan trọng **mang token**.
3. Tài nguyên đích **lưu và kiểm tra token** với chính tác dụng ghi một cách nguyên tử.
4. Giá trị guard tại tài nguyên đích đủ bền vững, không tự reset/evict gây chấp nhận lại token cũ.
5. Luồng cấp quyền và đăng ký fence có thứ tự rõ, xác định chính xác lúc nào holder mới có quyền tạo tác dụng.
6. Nếu tác dụng có thể bị gửi lặp, có cơ chế **idempotency** tương ứng.

Thiếu một trong những điều kiện trên, hệ thống có thể có fencing “trên giấy” nhưng vẫn bị stale write.

### 8.4. Có nên dùng Redlock?

Redlock là một thiết kế tìm cách giành lock trên **nhiều Redis instance độc lập** theo quorum trong một khoảng thời gian. Nó khác với một key `SET NX PX` trên Redis primary có replica. Khi đánh giá Redlock cần nêu rõ giả định timing, clock, sự cố mạng, quorum và nguồn token. **Ngay cả khi cơ chế lease được cải thiện**, một tiến trình bị treo quá hạn rồi tỉnh lại vẫn có thể gửi tác dụng cũ. Do đó, không bỏ qua resource fencing/consistency contract chỉ vì sử dụng một thuật toán lock phức tạp hơn.

Với nhiệm vụ ít hậu quả như tránh chạy hai lần một báo cáo có thể tái tạo, Redis lease best-effort có thể phù hợp. Với thay đổi tài chính, inventory quan trọng hoặc thao tác không thể hoàn tác, ưu tiên authority nhất quán và giao dịch nghiệp vụ có kiểm tra điều kiện ở đích.

## 9. Ma trận sự cố cần diễn tập

| Tình huống | Cách dựng trong staging | Kết quả an toàn mong đợi |
| --- | --- | --- |
| Hai instance acquire đồng thời | 100 request cùng một resource | Trong primary ổn định, chỉ một acquire thành công ở một thời điểm |
| Lease holder chết | Kill worker, không release | Lease hết TTL; worker khác có thể acquire |
| GC pause lâu hơn TTL | Dừng W1 sau acquire, đợi W2 acquire/ghi rồi tiếp tục W1 | W1 bị resource guard từ chối; không ghi đè kết quả mới |
| W1 release muộn | W2 đã nhận lease mới | Script release W1 trả 0; lease W2 còn nguyên |
| W1 renew muộn | W2 đã nhận lease mới | Script renew W1 trả 0; không kéo dài lease W2 |
| Network timeout sau acquire | Cho Redis xử lý lệnh nhưng ngắt response | Client không tự cho rằng acquire thất bại hoặc thành công; có recovery policy |
| Timeout khi renew | Ngắt socket trong lúc heartbeat | Dừng ghi mới khi trạng thái không chắc chắn; guard vẫn bảo vệ |
| Worker sống nhưng xử lý rất chậm | CPU throttling/long computation | Renewal và progress được giám sát riêng; stale work vẫn bị fence |
| Failover replica chưa nhận lock | Dựng failover trong môi trường cho phép | Phát hiện có thể mất lock/fence; resource guard ngăn ghi cũ theo authority mạnh |
| Redis INCR bị rollback | Khôi phục snapshot sequence cũ trong lab | Không coi token Redis là thứ tự tuyệt đối; authority đích từ chối token lặp/cũ |
| Tài nguyên không kiểm tra fence | Bỏ `WHERE active_fence = ...` trong lab | Tái hiện được stale overwrite, chứng minh thiếu guard |
| SQL transaction kéo dài | W1 giữ transaction, W2 đăng ký fence | Guard/row lock tạo thứ tự xác định, không có check-then-act ngoài transaction |
| Duplicate request | Gửi lại cùng chunk/event | Fencing không đủ; cần request ID/unique constraint để tránh tác dụng trùng |
| Redis eviction sequence hoặc lease | Tạo áp lực bộ nhớ trong lab | Nhận diện mất tính đúng; không cấp token reset mà không được bảo vệ |
| External side effect | Mô phỏng gửi message/email/HTTP | Có idempotency hoặc cơ chế sink guard; không dựa vào TTL để thu hồi tác dụng |

### 9.1. Những metric cần quan sát

| Metric | Ý nghĩa |
| --- | --- |
| `lease_acquire_success_total` / `lease_acquire_busy_total` | Mức tranh chấp theo resource/policy |
| `lease_acquire_latency_seconds` | Độ trễ Redis trên đường cấp quyền |
| `lease_renew_failure_total` | Worker mất quyền hoặc Redis lỗi |
| `lease_expired_while_working_total` | Công việc vượt dự kiến hoặc heartbeat ngừng |
| `lease_release_mismatch_total` | Cố release nhưng owner token không còn khớp |
| `fence_register_rejected_total` | Token cũ/không hợp lệ bị DB guard từ chối |
| `fence_write_rejected_total` | Stale worker cố ghi; cảnh báo dữ liệu cần quan sát |
| `fence_duplicate_or_regressed_total` | Token nguồn có dấu hiệu rollback/trùng |
| `worker_progress_age_seconds` | Worker còn giữ lease nhưng công việc không tiến triển |
| `job_duplicate_effect_total` | Tác dụng bị áp dụng lặp; cần idempotency |
| Redis `INFO replication` / `INFO persistence` | Tình trạng replication, lưu bền và failover |
| JVM GC pause / thread scheduling delay | Nguyên nhân worker bỏ lỡ nhịp renew |

Giá trị p99 của GC pause, network latency và thời gian xử lý chunk phải được đo. Không dùng một quy tắc “TTL 30 giây là luôn an toàn” cho mọi workload. Nếu cần cảnh báo về việc còn nhiều holder tưởng mình có quyền, kết hợp Redis log với **row guard SQL** và trace ID.

## 10. Bài thực hành: hai worker tái tạo cùng một báo cáo

**Bối cảnh:** Hai instance Java W1/W2 cùng muốn tạo `report-42`. Redis cung cấp một lease 30 giây; SQL lưu `report_jobs(job_id, active_fence, report_json)`. Mỗi worker có owner UUID riêng. Bản demo đầu tiên dùng Redis `INCR` cho fence trong môi trường ổn định; sau đó đánh giá giới hạn qua failover và phương án chuyển token authority sang SQL.

### Phần A — Tái hiện lỗi stale worker

1. Viết hai worker tranh `SET lease NX PX` và cùng có khả năng tạo report JSON khác nhau.
2. Cho W1 acquire rồi **tạm dừng** trước lúc ghi SQL lâu hơn TTL.
3. Cho W2 acquire, tạo báo cáo mới và ghi SQL.
4. Cho W1 tỉnh lại và ghi không có guard. Quan sát W1 có thể ghi đè kết quả W2.
5. Giải thích tại sao `GET lease` trước khi ghi và `DEL` cuối cùng vẫn không loại bỏ race này.

### Phần B — Áp dụng fencing

6. Thay acquire bằng Lua ở mục 5 để cấp owner UUID và fence tăng. Tạo bảng SQL guard.
7. Đăng ký fence ở SQL trước khi worker bắt đầu tạo tác dụng; yêu cầu mọi write đi qua điều kiện `active_fence = :fence`.
8. Lặp lại lịch W1 treo → W2 acquire/đăng ký/ghi → W1 tỉnh. **W1 phải bị từ chối** và không thay đổi báo cáo mới.
9. Thử release và renew muộn từ W1; bảo đảm không xóa/gia hạn lease W2.
10. Gửi cùng request/chunk hai lần trong một epoch; xác định nơi cần idempotency thêm vì fencing chưa giải quyết ghi trùng.

### Phần C — Hỏng hóc và đánh giá giới hạn

11. Mô phỏng mất response acquire và renew; xây timeout, retry/backoff, cảnh báo và điều kiện dừng.
12. Diễn tập failover/restore với Redis sequence trong staging để thấy giả định cấp token đơn điệu không còn đúng.
13. Chuyển sang cấp epoch tại SQL (hoặc authority nhất quán phù hợp), thử lại W1/W2 và đo số lần guard từ chối.
14. Kiểm tra một tác dụng ngoài SQL (mock HTTP API) không hiểu fencing token; mô tả idempotency hoặc hợp đồng API đích phải bổ sung.
15. Ghi lại TTL, khoảng renew, GC pause, thời điểm key hết hạn, thứ tự fence và bản ghi SQL trước/sau.

**Tiêu chí đạt:** nắm rõ khác nhau giữa owner UUID và fencing token; release/renew kiểm tra owner nguyên tử; nhận diện được stale worker sau TTL; resource guard chặn ghi mang fence cũ; giải thích được tại sao Redis `INCR` có thể không giữ thứ tự qua failover; có kế hoạch cho timeout không chắc chắn, idempotency và tác dụng ngoài DB.

### Câu hỏi tự kiểm tra

1. Vì sao Redis có TTL không thể tự dừng một Java thread bị treo?
2. Owner UUID dùng để làm gì? Vì sao nó không thay thế fencing token?
3. Tại sao `GET` rồi `DEL` trong hai lệnh riêng có thể xóa lease của holder mới?
4. Nếu W1 kiểm tra lease hợp lệ ngay trước khi gửi SQL, có đủ an toàn không?
5. Fencing token mới có tác dụng khi nào và **ai** phải kiểm tra nó?
6. Nếu W2 vừa được Redis cấp token 102 nhưng chưa đăng ký lên SQL, W1 có thể còn làm gì?
7. Với `WHERE active_fence = :fence`, vì sao phải kiểm tra và ghi trong cùng transaction?
8. Làm sao Redis replica bị promote có thể cấp lại token đã từng được primary cũ cấp?
9. Nếu external API chỉ có `POST send-email` không hỗ trợ idempotency/fence, Redis lease có thể hứa “email chỉ được gửi một lần” không?
10. Lý do gì khiến `WAIT` và AOF không tự biến Redis thành hệ thống consensus?
11. Nếu renewal thành công nhưng worker không còn tiến triển, hệ thống cần metric gì?
12. Trường hợp nào Redis lease best-effort chấp nhận được, trường hợp nào cần authority mạnh hơn?

## Tài liệu tham khảo

- [Redis — Distributed locks with Redis](https://redis.io/docs/latest/develop/use/patterns/distributed-locks/): owner token, `SET NX PX`, release bằng Lua và mô hình Redlock.
- [Redis — SET](https://redis.io/docs/latest/commands/set/): tạo key với `NX` và `PX`.
- [Redis — EVAL](https://redis.io/docs/latest/commands/eval/): thực thi Lua script trên server, khai báo `KEYS`.
- [Redis — PEXPIRE](https://redis.io/docs/latest/commands/pexpire/) và [PTTL](https://redis.io/docs/latest/commands/pttl/): gia hạn và quan sát TTL.
- [Redis — INCR](https://redis.io/docs/latest/commands/incr/): tăng số nguyên trên key Redis.
- [Redis — Replication](https://redis.io/docs/latest/operate/oss_and_stack/management/replication/): sao chép bất đồng bộ, failover và giới hạn bảo đảm.
- [Redis — WAIT](https://redis.io/docs/latest/commands/wait/): chờ xác nhận replication mà không thay thế giao thức nhất quán mạnh.
- [Redis — Redis Cluster specification](https://redis.io/docs/latest/operate/oss_and_stack/reference/cluster-spec/): hash slot, hash tag và giới hạn multi-key.
- [Spring Data Redis — Scripting](https://docs.spring.io/spring-data/redis/reference/redis/scripting.html): `RedisScript` và thực thi Lua qua Java.
- [PostgreSQL — UPDATE](https://www.postgresql.org/docs/current/sql-update.html): cập nhật có điều kiện và row count để enforce fence.
