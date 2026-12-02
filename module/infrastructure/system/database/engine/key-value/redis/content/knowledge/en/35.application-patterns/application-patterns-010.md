# Lập lịch tác vụ, hàng đợi trì hoãn và giới hạn đúng giờ với Redis

## 1. Tình huống thực tế và mục tiêu bài học

Một ứng dụng thương mại điện tử sử dụng Redis cùng Java/Spring cần thực hiện những công việc không nên chạy ngay khi nhận yêu cầu:

- Sau khi tạo đơn chưa thanh toán, **15 phút sau** phải kiểm tra trạng thái và hủy giữ chỗ nếu vẫn chưa thanh toán.
- Khi gọi dịch vụ email thất bại, hệ thống cần **thử lại sau 30 giây, 2 phút, 10 phút**, thay vì retry liên tục.
- Mỗi sáng lúc **08:00 theo múi giờ nghiệp vụ**, ứng dụng tạo một đợt nhắc nhở.
- Yêu cầu gửi mã OTP có thời hạn **trước 10:05**; sau thời điểm đó, gửi mã chậm không còn ý nghĩa.
- Hệ thống muốn 99,9% tác vụ được bắt đầu **không muộn hơn 2 giây** sau mốc đã hẹn, đồng thời phải phát hiện các tác vụ không đạt yêu cầu.

Các trường hợp này có ba khái niệm khác nhau:

1. **Lập lịch (scheduling):** xác định công việc nào được phép khởi chạy và từ khi nào.
2. **Hàng đợi trì hoãn (delayed queue):** giữ công việc chờ tới mốc thời gian rồi chuyển vào luồng xử lý.
3. **Giới hạn đúng giờ (deadline và timeliness SLO):** định nghĩa muộn bao nhiêu thì coi là vi phạm, hoặc công việc phải bị từ chối/hủy sau thời hạn nào.

Redis phù hợp để xây dựng các mẫu này với **Sorted Set**, **Streams**, **Lua/Redis Functions**, String có TTL và các phép cập nhật nguyên tử. Tuy nhiên, **Redis không phải bộ định thời thời gian thực**: không có bảo đảm mọi lệnh được kích hoạt đúng từng mili giây khi máy chủ quá tải, mạng lỗi hoặc hệ thống failover. Muốn đảm bảo ý nghĩa nghiệp vụ, cần phân biệt thời điểm tới hạn, thời gian bắt đầu thực tế, giới hạn thực thi và cơ chế phục hồi.

Sau bài học, người học có thể:

- Biểu diễn lịch bằng Sorted Set với điểm số là Unix timestamp; không dùng TTL của key như một lịch tác vụ chính xác.
- Chuyển phần tử tới hạn vào Redis Stream một cách nguyên tử theo giới hạn của Redis, rồi cho consumer xử lý và xác nhận.
- Thiết kế retry, exponential backoff, dead-letter, chống xử lý lặp và thu hồi tác vụ.
- Phân tích cửa sổ lỗi giữa database, Redis, worker và dịch vụ bên ngoài.
- Xây dựng hệ thống đo **schedule lag**, deadline miss, pending entries, consumer lag và kiểm thử tải/failover.

Phạm vi thuộc module `DATABASE_ENGINE_KEY_VALUE_REDIS`, sử dụng các tính năng Redis liên quan đến Sorted Set, Stream, TTL, giao dịch, replication, clustering và Java client. Ví dụ chạy ở Redis thử nghiệm `127.0.0.1:6380`; đường dẫn, tên queue và thông số là minh họa, không phải cấu hình được đề xuất nguyên xi cho production.

## 2. Ngữ nghĩa thời gian cần thống nhất

Một tác vụ thường có các mốc sau:

| Tên | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| `createdAt` | Thời điểm tác vụ được tạo | Đơn hàng tạo lúc 10:00 |
| `dueAt` / `notBefore` | Mốc **sớm nhất** tác vụ được phép khởi chạy | Hủy giữ chỗ **từ** 10:15 |
| `startedAt` | Thời điểm worker thực sự bắt đầu xử lý | Worker nhận việc lúc 10:15:01.2 |
| `finishedAt` | Thời điểm có kết quả cuối cùng | Kiểm tra và cập nhật DB xong lúc 10:15:02.6 |
| `latestStartAt` | Hạn muộn nhất còn hữu ích để **bắt đầu** | Phải bắt đầu gửi OTP trước 10:05 |
| `latestFinishAt` | Hạn muộn nhất cần **hoàn thành** | Phải hoàn tất đối soát trước 11:00 |
| `attempt` | Số lần thử để thành công | Lần 2 sau timeout |
| `leaseUntil` | Thời hạn quyền xử lý hiện tại của worker | Worker mất kết nối quá lâu sẽ bị coi là hết lease |

Cần đo riêng:

\[
\begin{aligned}
\text{scheduleLagMs} &= \max(0,\;startedAtMs-dueAtMs),\\
\text{executionMs} &= finishedAtMs-startedAtMs,\\
\text{endToEndMs} &= finishedAtMs-createdAtMs.
\end{aligned}
\]

Một tác vụ bắt đầu trước `latestStartAt` vẫn có thể trễ `latestFinishAt`. Do đó, “thực hiện đúng giờ” không nên chỉ đo bằng số lần `ZPOPMIN` hoặc `XREADGROUP` trả kết quả. Ví dụ **SLO minh họa**: “Trong mọi cửa sổ 30 ngày, 99,9% job hợp lệ bắt đầu trong 2.000 ms kể từ `dueAt`; không gửi thông báo sau `latestStartAt`; mọi job vi phạm đều được ghi nhận và đối soát.” Cần định nghĩa rõ tập job áp dụng, thời gian quan sát, cách tính khi Redis/worker mất kết nối và chính sách loại trừ sự cố được phê duyệt.

### UTC, múi giờ nghiệp vụ và DST

Lưu **thời điểm thực thi một lần** dưới dạng Unix epoch milliseconds (UTC), ví dụ một số nguyên dùng làm score trong Sorted Set. Unix timestamp đo một **instant** nên tránh nhập nhằng múi giờ trong hàng đợi.

Lịch lặp “08:00 mỗi ngày tại `Asia/Ho_Chi_Minh`” phải được tính từ **ngày, giờ và múi giờ nghiệp vụ**, rồi chuyển từng lần chạy thành một instant UTC. Với các múi giờ có daylight saving time (DST), một giờ địa phương có thể bị bỏ qua hoặc lặp hai lần. Chính sách cho lịch bị trùng/mất giờ phải được quyết định ở tầng ứng dụng. Không giả định “chạy sau mỗi 24 giờ” luôn tương đương “08:00 mỗi ngày theo địa phương”.

`dueAt` không đồng nghĩa TTL: nếu phần tử nằm trong Sorted Set, nó chỉ tới hạn khi scheduler quan sát score và chuyển trạng thái. Bản thân Redis **không tự lấy phần tử khỏi Sorted Set đúng tại score đó**.

## 3. Chọn kiến trúc theo độ bền và mức chấp nhận trễ

| Cách làm | Phù hợp với | Giới hạn cần hiểu |
| --- | --- | --- |
| Job scheduler của ứng dụng + database | Lịch định kỳ quan trọng, yêu cầu bền vững và truy vết | Phải thiết kế đồng bộ giữa scheduler instance, locking và giao việc |
| Redis Sorted Set làm delayed queue | Nhiều job ngắn, cần truy xuất job tới hạn nhanh, độ trễ chấp nhận được | ZSET lưu thứ tự, **không** có ACK/pending/retry |
| Redis Stream + consumer group | Xử lý job đã sẵn sàng, phân tải worker, có pending và ACK | Stream không tự kích hoạt theo `dueAt` |
| **ZSET + Stream** | Cần trì hoãn trước khi giao tới worker có ACK | Phải di chuyển an toàn, chống trùng và đo backlog |
| Database job table + Redis ZSET/Stream | Tác vụ quan trọng, không được mất sau Redis restart/failover | Cần outbox/reconciliation và trạng thái trong DB |
| Nền tảng scheduler/queue chuyên dụng | Lịch phức tạp, SLA nghiêm, điều phối retry và observability sẵn có | Thêm hạ tầng, cần so sánh tính năng/cam kết theo triển khai |

Với tác vụ thanh toán, hoàn kho, gia hạn quyền hoặc sự kiện duy nhất **không được phép mất**, Redis có thể làm bộ tăng tốc lập lịch và giao việc, nhưng nên giữ **bản ghi job bền vững và trạng thái cuối** tại database hoặc nền tảng queue bảo đảm phù hợp.

Sơ đồ kiến trúc:

```mermaid
flowchart LR
    A[API hoặc event nghiệp vụ] --> B[DB transaction và job record]
    B --> C[Outbox publisher]
    C --> D[Redis ZSET: dueAt]
    D --> E[Scheduler poll + Lua]
    E --> F[Redis Stream: ready]
    F --> G[Consumer group: workers]
    G --> H[DB CAS, kiểm tra deadline và thực thi]
    H --> I[ACK / retry / DLQ]
    I --> B
    J[Metrics và reconciliation] --> B
    J --> D
    J --> F
```

Đối với demo thuần Redis có thể bỏ DB/outbox, nhưng khi đó job có thể mất theo các rủi ro persistence/failover của Redis; cần ghi rõ đây là **giới hạn kiến trúc**.

## 4. Mẫu Sorted Set: score là thời điểm được phép chạy

Sorted Set gồm **member duy nhất** và **score số thực**. Ta dùng:

```text
dq:{billing}:due    (Sorted Set)
  job-001  -> dueAtMs
  job-002  -> dueAtMs
  job-003  -> dueAtMs
```

Điểm số Unix milliseconds hiện nay nằm trong miền số nguyên được IEEE-754 double biểu diễn chính xác (nhỏ hơn `2^53`), phù hợp làm score. Member là **ID của một lần chạy cụ thể**, không nên chứa payload nhạy cảm. Metadata như `deadline`, phiên bản và trạng thái nên ở database/job store hoặc cấu trúc riêng có chính sách lưu bền rõ ràng.

### 4.1. Xếp lịch và đọc phần tử đến hạn

Lệnh dưới dùng mốc `1893456000000` (2030-01-01T00:00:00Z) để minh họa cú pháp:

```bash
# Redis riêng để thử nghiệm, không dùng queue production.
redis-cli -p 6380 ZADD 'dq:{billing}:due' NX 1893456000000 job-001
redis-cli -p 6380 ZSCORE 'dq:{billing}:due' job-001
redis-cli -p 6380 ZRANGE 'dq:{billing}:due' 0 -1 WITHSCORES

# Khi nowMs >= dueAtMs, query đến hạn theo score.
# Ví dụ số cố định chỉ để diễn giải, không thay cho đồng hồ runtime.
redis-cli -p 6380 ZRANGE 'dq:{billing}:due' '-inf' 1893456000000 \
  BYSCORE LIMIT 0 10
```

Các lệnh:

- `ZADD key NX score member`: chỉ tạo nếu member chưa tồn tại; thích hợp để tránh xếp cùng một `jobId` hai lần trong ZSET.
- `ZADD key XX score member`: chỉ cập nhật score của member đã tồn tại; có thể dùng cho reschedule nếu trạng thái ở nguồn cho phép.
- `ZSCORE`: xem mốc dự kiến của job.
- `ZRANGE key -inf nowMs BYSCORE LIMIT 0 N`: đọc tối đa N job tới hạn, theo score tăng dần (Redis 6.2+). Trên phiên bản cũ dùng cú pháp `ZRANGEBYSCORE` tương đương.
- `ZCARD`/`ZCOUNT`: số job chờ và số job đến hạn.

**Không sử dụng `ZPOPMIN` một mình để chạy job đến hạn.** Lệnh này lấy và xóa phần tử có score thấp nhất **ngay cả khi score còn ở tương lai**. Nếu pop xong mới kiểm tra `dueAt` và worker chết trước khi thêm lại, job bị mất. Cũng không dùng chuỗi rời `ZRANGE → ZREM → xử lý` khi nhiều scheduler có thể chạy đồng thời: nếu không có điều phối, cùng một job có thể được nhiều worker nhận hoặc bị mất sau khi xóa.

### 4.2. Thời điểm gửi việc phải dựa trên đồng hồ có kiểm soát

Nhiều ứng dụng chạy ở các host có thể chênh lệch đồng hồ. Khi poll ZSET, có thể lấy `TIME` từ Redis để dùng một mốc chung **trong phạm vi Redis node**. `TIME` trả Unix seconds và microseconds; phải chuyển sang milliseconds đúng cách:

```lua
local t = redis.call("TIME")
local nowMs = tonumber(t[1]) * 1000
            + math.floor(tonumber(t[2]) / 1000)
return nowMs
```

Redis TIME vẫn phụ thuộc đồng hồ hệ điều hành của node; failover sang node có clock khác có thể làm thay đổi thời điểm các job được coi là đến hạn. Đồng bộ NTP, giám sát clock offset và dùng ranh giới ở database khi cần thời hạn nghiệp vụ chính xác. Với quy trình đòi hỏi không chạy sớm, worker nên kiểm tra lại mốc `dueAt` theo **nguồn thời gian có thẩm quyền** trước tác dụng phụ.

## 5. Chuyển từ hàng đợi trì hoãn sang hàng đợi sẵn sàng

Mục tiêu là tách hai trách nhiệm:

- **ZSET** giữ ID và mốc tới hạn; một scheduler duyệt lô những job có `dueAt <= now`.
- **Stream** giữ các thông điệp đã sẵn sàng, giao qua consumer group, theo dõi pending và xác nhận hoàn tất.

Redis hỗ trợ Lua script thực thi không bị xen ngang bởi lệnh khác trên **cùng instance**. Các key script dùng trong Redis Cluster phải thuộc cùng hash slot. Ví dụ:

```text
dq:{billing}:due      # Redis Sorted Set
dq:{billing}:ready    # Redis Stream
```

### 5.1. Lua: chuyển một lô job đến hạn

```lua
-- KEYS[1] = dq:{billing}:due      (Sorted Set)
-- KEYS[2] = dq:{billing}:ready    (Stream)
-- ARGV[1] = số job tối đa mỗi lần chuyển, ví dụ 100
local batch = tonumber(ARGV[1])
if not batch or batch < 1 or batch > 1000 then
    return redis.error_reply("invalid batch")
end

local clock = redis.call("TIME")
local nowMs = tonumber(clock[1]) * 1000
            + math.floor(tonumber(clock[2]) / 1000)

local dueIds = redis.call(
    "ZRANGE", KEYS[1], "-inf", nowMs, "BYSCORE", "LIMIT", 0, batch
)
local moved = 0
for _, jobId in ipairs(dueIds) do
    local score = redis.call("ZSCORE", KEYS[1], jobId)
    if score then
        -- Ghi vào Stream TRƯỚC khi xóa khỏi ZSET.
        redis.call("XADD", KEYS[2], "*",
            "jobId", jobId, "dueAtMs", score)
        redis.call("ZREM", KEYS[1], jobId)
        moved = moved + 1
    end
end
return moved
```

Ở điều kiện hoạt động bình thường, một scheduler đang chạy script sẽ không bị scheduler khác xen ngang; job được đưa sang Stream rồi mới bị xóa khỏi Sorted Set. **Thứ tự `XADD → ZREM` được chọn có chủ đích**: nếu `XADD` thất bại do lỗi cấp phát bộ nhớ, job vẫn còn trong ZSET; nếu đã `XADD` nhưng `ZREM` không hoàn tất vì một lỗi runtime hiếm gặp, job có thể xuất hiện ở cả hai nơi và được giao trùng. Worker cần idempotency.

**Ranh giới của tính nguyên tử:** Lua chặn xen ngang giữa các lệnh Redis, nhưng **không cung cấp rollback tự động** khi script xảy ra lỗi sau một lệnh ghi thành công. Cũng không cung cấp giao dịch nguyên tử với database, SMTP, HTTP API hay broker ngoài Redis. Một quá trình Redis crash/failover có thể làm mất thay đổi chưa được ghi bền vững hoặc chưa đến replica. Vì vậy, script này giúp giảm race và ưu tiên tránh mất việc trong phạm vi Redis, **không thể tuyên bố exactly-once toàn hệ thống**.

Nếu job cần hủy/đổi lịch khi scheduler đang chuyển:

- Việc xóa/reschedule trên ZSET phải phối hợp với trạng thái/version trong job store.
- Sau khi đã đưa vào Stream, chỉ xóa ZSET không thể “thu hồi” message. Worker cần xác minh lại trạng thái `CANCELLED`, `scheduledVersion` và deadline từ nguồn trước khi thực thi.
- Không tái dùng một `jobId` cho nhiều lịch chạy khác nhau; tạo `executionId`/`generation` riêng để phân biệt lần thực thi.

### 5.2. Tại sao không dùng key expiry notification làm scheduler?

Một cách làm dễ bị hấp dẫn:

```text
SET scheduled:job-001 payload EX 900
SUBSCRIBE __keyevent@0__:expired
```

Nhưng sự kiện keyspace notifications sử dụng ngữ nghĩa Pub/Sub, không phải hàng đợi bền vững. Khi subscriber mất kết nối, sự kiện có thể bị mất; khi Redis restart, trạng thái có thể thay đổi; sự kiện hết hạn **không nhất thiết được phát đúng lúc đồng hồ tới hạn**, vì Redis xóa key khi quá trình expiration xử lý. Không dùng cách này làm nguồn kích hoạt duy nhất cho thanh toán, hoàn kho, hết hạn hợp đồng hoặc công việc có deadline nghiêm ngặt.

TTL nên dùng để **dọn metadata/idempotency sau thời gian giữ cần thiết**, còn due timestamp, ready queue và trạng thái job cần được quản lý riêng.

## 6. Stream và consumer group: giao việc, pending và ACK

Sau khi scheduler chuyển job vào Stream, tạo consumer group trước khi có message hoặc đặt cách đọc tồn đọng phù hợp:

```bash
# Ví dụ Redis thử nghiệm 6380; tạo group tại ID 0 để có thể đọc lịch sử.
redis-cli -p 6380 XGROUP CREATE 'dq:{billing}:ready' billing-workers 0 MKSTREAM

# Worker w1 đọc các message chưa giao cho consumer trong group.
redis-cli -p 6380 XREADGROUP GROUP billing-workers w1 \
  COUNT 10 BLOCK 2000 STREAMS 'dq:{billing}:ready' '>'
```

Nếu group đã tồn tại, `XGROUP CREATE` trả lỗi `BUSYGROUP`; handler triển khai nên coi đây là trường hợp đã khởi tạo, không tạo group liên tục. Đặt group tại `$` chỉ nhận những message được thêm **sau thời điểm tạo group**, vì thế có thể bỏ qua backlog đã có trước đó nếu dùng sai.

Luồng xử lý một message:

```mermaid
sequenceDiagram
    autonumber
    participant S as Scheduler
    participant R as Redis ZSET + Stream
    participant W as Worker
    participant D as Job DB
    S->>R: Lua chuyển due job sang Stream
    W->>R: XREADGROUP(... >)
    R-->>W: streamId, jobId, dueAtMs
    W->>D: Lấy job + kiểm tra version/deadline
    W->>D: Claim theo trạng thái/lease
    D-->>W: Được quyền xử lý / đã xong / đã hủy
    W->>W: Thực thi có idempotency
    W->>D: Ghi trạng thái kết quả
    W->>R: XACK streamId
```

Các trạng thái Streams cần phân biệt:

- Message **mới**: được nhận với `XREADGROUP ... STREAMS key >`.
- Message **pending**: đã được giao cho consumer trong group nhưng chưa `XACK`. Khi worker chết, message không biến mất ngay; nó nằm trong Pending Entries List (PEL) và cần cơ chế recovery.
- `XACK stream group id`: xác nhận đã xử lý thành công trong group, làm entry không còn pending; **không tự xóa entry khỏi Stream**.
- `XPENDING`: theo dõi lượng message pending, consumer và thời gian idle.
- `XAUTOCLAIM` (Redis 6.2+): chuyển quyền sở hữu các pending message đủ idle sang consumer khác để xử lý lại.

Ví dụ:

```bash
redis-cli -p 6380 XPENDING 'dq:{billing}:ready' billing-workers

# Trong lab, worker recovery-1 nhận lại các entry pending idle >= 60 giây.
redis-cli -p 6380 XAUTOCLAIM 'dq:{billing}:ready' \
  billing-workers recovery-1 60000 0-0 COUNT 10

# Chỉ ACK sau khi xác nhận công việc đã hoàn tất hoặc được bỏ qua hợp lệ.
# Thay 1890000000000-0 bằng stream ID thật từ kết quả XREADGROUP.
redis-cli -p 6380 XACK 'dq:{billing}:ready' billing-workers \
  1890000000000-0
```

`min-idle-time` phải lớn hơn thời gian xử lý bình thường hoặc dựa trên cơ chế heartbeat/lease. Nếu quá ngắn, worker B claim công việc trong lúc worker A còn đang thực thi, dẫn tới xử lý trùng. `XAUTOCLAIM` là cơ chế khôi phục **at-least-once**, không khóa độc quyền tác dụng phụ bên ngoài.

### 6.1. Không cắt Stream làm mất pending chưa xử lý

`XADD ... MAXLEN`, `XTRIM` hoặc chính sách retention có thể xóa entry khỏi Stream. Cần chọn retention lớn hơn mức backlog, thời gian sự cố, thời gian retry và nhu cầu kiểm toán; theo dõi PEL và khả năng reclaim. Xóa sớm một entry đang pending khiến khôi phục việc dựa vào payload của entry đó không còn khả dụng. Với business-critical job, job ID và payload cần nằm ở database/job store bền vững để có thể dựng lại và đối soát.

Nếu yêu cầu quy trình diễn ra giữa nhiều Redis node/Cluster slot, đảm bảo ZSET và Stream mà script truy cập nằm **cùng slot**. Một queue duy nhất có traffic lớn có thể thành hot slot; cân nhắc chia theo tenant/bucket/hash tag thành nhiều queue và nhiều scheduler worker, chấp nhận phải tổng hợp metrics qua các queue.

## 7. Thiết kế trạng thái tác vụ và nguồn sự thật

Một hàng trong database giúp giải quyết việc “job đã thật sự chạy chưa?” tốt hơn việc chỉ nhìn ZSET/Stream:

```sql
-- Ví dụ PostgreSQL, lược đồ minh họa để thảo luận.
CREATE TABLE scheduled_jobs (
    execution_id UUID PRIMARY KEY,
    job_type TEXT NOT NULL,
    payload JSONB NOT NULL,
    due_at TIMESTAMPTZ NOT NULL,
    latest_start_at TIMESTAMPTZ,
    latest_finish_at TIMESTAMPTZ,
    status TEXT NOT NULL CHECK (
      status IN (
        'SCHEDULED', 'RUNNING', 'SUCCEEDED',
        'RETRY_WAIT', 'CANCELLED', 'EXPIRED', 'FAILED'
      )
    ),
    attempt_count INTEGER NOT NULL DEFAULT 0,
    version BIGINT NOT NULL DEFAULT 0,
    lease_owner TEXT,
    lease_until TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX scheduled_jobs_due_idx
ON scheduled_jobs (due_at)
WHERE status IN ('SCHEDULED', 'RETRY_WAIT');
```

Mọi thao tác cập nhật trạng thái nên có điều kiện nhằm tránh mất cập nhật. Ví dụ bắt đầu chạy khi job đã tới hạn và chưa bị hủy:

```sql
-- Transaction SQL, kiểm tra lease và deadline tại database.
UPDATE scheduled_jobs
SET status = 'RUNNING',
    attempt_count = attempt_count + 1,
    version = version + 1,
    lease_owner = :worker_id,
    lease_until = now() + interval '60 seconds',
    updated_at = now()
WHERE execution_id = :execution_id
  AND status IN ('SCHEDULED', 'RETRY_WAIT')
  AND due_at <= now()
  AND (latest_start_at IS NULL OR latest_start_at >= now())
RETURNING execution_id, version, attempt_count;
```

Nếu không trả hàng nào, worker phải đọc trạng thái để xác định job đã hoàn thành, bị hủy, chưa tới hạn hay đã quá hạn. Không cứ thấy event trong Stream là thực thi tác dụng phụ.

**Lease SQL vẫn không tự ngăn worker A chạy sau khi lease hết hạn** nếu A bị tạm dừng lâu rồi tiếp tục. Worker B có thể nhận lease mới. Những thao tác ngoại vi cần idempotency key theo `execution_id`, hoặc fencing token/version được hệ thống đích kiểm tra. Khi hệ thống đích không hỗ trợ kiểm tra, phải thiết kế quy trình reconcile/compensation và chấp nhận rằng “exactly once” chưa được bảo đảm.

### 7.1. Ranh giới commit DB → Redis

Nếu API thực hiện:

```text
INSERT scheduled_jobs
COMMIT DB
ZADD Redis
```

Process có thể chết giữa `COMMIT` và `ZADD`, khiến job nằm trong DB nhưng không được xếp lịch. Đổi ngược thứ tự (`ZADD` trước commit) lại có thể khiến worker thấy job chưa tồn tại hoặc transaction SQL rollback.

Giải pháp cho job không được phép thất lạc:

1. Trong **một transaction DB**, ghi job và event vào **transactional outbox**.
2. Publisher đọc outbox đã commit và gọi `ZADD NX` cho đúng `executionId` vào ZSET. Gửi lặp phải an toàn; đánh dấu event đã publish theo quy trình chịu được crash.
3. Có một **reconciliation worker** quét job ở trạng thái `SCHEDULED`/`RETRY_WAIT` chưa được xử lý sau ngưỡng cho phép; nếu ZSET/Stream mất trạng thái, tái lập theo DB.
4. Worker chỉ thực hiện tác dụng phụ khi claim DB hợp lệ, kiểm tra deadline/idempotency, rồi cập nhật kết quả.

```mermaid
flowchart TD
    A[BEGIN DB transaction] --> B[INSERT job + outbox event]
    B --> C[COMMIT]
    C --> D[Publisher ZADD NX]
    D --> E[Scheduler chuyển tới Stream]
    E --> F[Worker claim DB]
    F --> G{Job hợp lệ và còn hạn?}
    G -->|Có| H[Thực thi idempotent]
    G -->|Không| I[Bỏ qua hoặc ghi EXPIRED/CANCELLED]
    H --> J[Ghi kết quả + ACK]
    I --> J
    K[Reconciliation] --> B
    K --> D
    K --> F
```

**Cảnh báo khi phục hồi:** nếu Stream đã chuyển job nhưng DB chưa cập nhật vì worker chưa chạy, reconciliation có thể nhìn job `SCHEDULED` và xếp lại vào ZSET, tạo thêm một bản giao việc. Giao thức phải chấp nhận **at-least-once**, kiểm soát version/claim idempotent; không dựa vào giả định một job chỉ xuất hiện ở một nơi tại mọi thời điểm.

## 8. Retry, backoff, dead-letter và giới hạn số lần thử

Không nên retry tất cả lỗi theo cùng một chính sách. Lỗi mạng tạm thời, timeout hoặc HTTP 503 có thể thử lại; dữ liệu đầu vào sai, quyền truy cập bị thu hồi hoặc quá deadline thường **không** nên retry.

Exponential backoff có giới hạn và jitter:

\[
\text{baseDelay}_n=\min(\text{maxDelay},\,\text{initialDelay}\times2^{n-1})
\]

Ví dụ `initialDelay = 30 giây`, `maxDelay = 10 phút`:

| Lần retry | Base delay | Khoảng thực tế nếu chọn full jitter 0–100% |
| --- | ---: | --- |
| 1 | 30 giây | 0–30 giây |
| 2 | 60 giây | 0–60 giây |
| 3 | 120 giây | 0–120 giây |
| 4 | 240 giây | 0–240 giây |
| 5 trở đi | tăng đến 600 giây rồi chặn | không vượt 600 giây |

Full jitter làm giảm nhiều worker retry đồng loạt. Nếu deadline là giới hạn cứng, phải kiểm tra `nextRetryAt <= latestStartAt` hoặc thời gian hoàn tất dự kiến còn nằm trong `latestFinishAt`; không xếp retry một công việc đã hết giá trị.

Trong Redis Stream, các cách retry phổ biến:

- **Để pending và reclaim:** worker chưa `XACK`, sau một khoảng idle được `XAUTOCLAIM`; dễ triển khai nhưng không tự tạo lịch backoff chính xác. Muốn backoff theo từng lần cần lưu `nextRetryAt` và consumer phải tôn trọng.
- **Đưa về delayed ZSET rồi ACK:** lưu trạng thái retry và `nextRetryAt` ở DB, xếp lịch lại vào ZSET, cuối cùng xác nhận message cũ. Trong phạm vi cùng Redis node, có thể dùng một Lua script thực hiện `ZADD` **trước** `XACK`. Nếu DB/Redis ngắt giữa các bước, job vẫn có thể được giao trùng; claim và idempotency tại nguồn xử lý giải quyết.
- **DLQ (dead-letter queue):** khi quá số lần thử hoặc gặp lỗi không thể phục hồi, lưu job/chi tiết lỗi ở nơi tra cứu được; xác định ai điều tra, khi nào replay và bảo vệ payload nhạy cảm.

Quy tắc quan trọng: **ACK sau khi đã có trạng thái cuối hoặc đã bàn giao retry bền vững**, không ACK ngay khi worker nhận message. Nếu ACK xong rồi mới xử lý và process chết, không còn pending entry để recovery.

## 9. Chống trùng và giới hạn của “exactly once”

Giả sử worker gọi API gửi email:

```text
1. Worker nhận stream message.
2. Provider nhận email và trả 202 Accepted.
3. Worker chết trước khi ghi SUCCEEDED và XACK.
4. Consumer khác reclaim rồi gọi gửi email lần nữa.
```

Redis không biết tác dụng phụ ở provider đã xảy ra. Ngay cả khi `XADD`/`ZREM` nguyên tử và job DB chỉ claim được một lần tại một thời điểm, hệ thống ngoài Redis vẫn có thể đã xử lý request trước khi client mất kết nối.

Đối với mọi tác vụ có tác dụng phụ, áp dụng:

- **Idempotency key ổn định:** ví dụ `executionId` gửi kèm tới payment/mail provider khi provider hỗ trợ. Đừng sinh key mới cho mỗi retry.
- **State transition có CAS/unique constraint:** bảng kết quả có khóa duy nhất theo job/business event, cập nhật phiên bản và kiểm tra trạng thái.
- **Không tái phát mù quáng:** nếu không biết kết quả lần trước, tra cứu trạng thái bên provider hoặc sổ cái nghiệp vụ trước khi thử lại.
- **Fencing cho lease:** các worker dùng version/ticket để dịch vụ lưu trữ đích từ chối worker đã hết quyền.
- **Không tuyên bố exactly once end-to-end** nếu hệ thống đích không hỗ trợ hoặc không có giao thức kiểm soát tác dụng phụ.

Mục tiêu thực tế phổ biến là **at-least-once delivery + idempotent processing**, có truy vết và cơ chế đối soát khi hiệu ứng ngoài hệ thống không rõ kết quả.

## 10. Hủy, đổi lịch và lịch định kỳ

### 10.1. Hủy tác vụ

API đánh dấu `CANCELLED` ở database bằng transaction, sau đó có thể `ZREM` job khỏi ZSET để giảm tải scheduler. Nếu job đã vào Stream, message vẫn có thể được giao; worker phải **kiểm tra trạng thái DB trước tác dụng phụ** và ACK công việc đã bị hủy.

**Race khó tránh:** worker đã claim/đã bắt đầu gọi provider trước khi yêu cầu hủy commit. Hủy không thể hoàn tác tự động mọi tác dụng phụ. Hệ thống phải định nghĩa thời điểm hủy còn hiệu lực và trạng thái `CANCELLATION_REQUESTED` nếu có quá trình chạy dài.

### 10.2. Reschedule

Không sửa trực tiếp score Redis như nguồn quyết định duy nhất. Cập nhật `dueAt` và `version` trong DB; outbox phát event xếp lại đúng generation. Nếu event cũ tới muộn, publisher/worker kiểm tra version để không ghi đè lịch mới.

Ví dụ job hẹn 10:00 được chuyển thành 10:30, nhưng một event lịch cũ đã có trong Stream: worker không thực hiện lúc 10:00, vì DB hiện có `dueAt=10:30` và version mới. Sau khi đến 10:30 mới claim được. Nếu cần xếp lịch lại trong Redis, dùng `ZADD XX`/`ZADD` phù hợp với trạng thái, đồng thời bảo đảm event cũ không thể “đưa ngược” score.

### 10.3. Lịch lặp và cron

Một lịch định kỳ thường gồm **định nghĩa lịch** (`scheduleId`, timezone, cron expression, policy miss) và nhiều **lần chạy** (`executionId`, `dueAt` cụ thể). Không sử dụng cùng một job ID cho tất cả lần chạy:

```text
scheduleId = daily-summary
timezone = Asia/Ho_Chi_Minh
cron = 0 8 * * *              # ví dụ cú pháp cron 5 trường
occurrence-2026-11-29-08-00 -> executionId=A, dueAt UTC cụ thể
occurrence-2026-11-30-08-00 -> executionId=B, dueAt UTC cụ thể
```

Giữa các thư viện cron, cú pháp có thể có 5, 6 hoặc 7 trường; cần đối chiếu parser thực tế (Spring thường có trường giây). Tính thời điểm chạy tiếp theo bằng thư viện thời gian phù hợp, rồi tạo một `executionId` mới với **unique key `(scheduleId, occurrenceInstant)`** trong DB để chống tạo trùng khi nhiều scheduler cùng khởi tạo.

Khi ứng dụng dừng 3 giờ, mỗi schedule phải có chính sách *misfire*:

| Chính sách | Cách hiểu | Phù hợp |
| --- | --- | --- |
| `SKIP` | Bỏ lượt đã lỡ, chỉ chạy từ lượt tiếp theo | Thông báo thời điểm cụ thể đã không còn ý nghĩa |
| `RUN_ONCE_NOW` | Gộp nhiều lượt lỡ thành một lượt gần nhất | Refresh tổng hợp, công việc không cần lặp đủ |
| `CATCH_UP_ALL` | Chạy lại mọi lượt lỡ | Hạch toán theo mốc, nhưng cần rate limit và idempotency |
| `FAIL_AND_ALERT` | Không chạy muộn; ghi vi phạm và yêu cầu can thiệp | Deadline nghiệp vụ nghiêm |

Không tự gọi một lượt đã “xử lý đúng giờ” chỉ vì hệ thống đã chạy bù sau nhiều giờ.

## 11. Deadline: lúc nào được chạy, lúc nào phải từ chối?

Hình dung job gửi OTP được tạo lúc 10:00, `dueAt=10:00:30` và `latestStartAt=10:05`. Nếu worker nhận lúc 10:06, **không gửi OTP** chỉ để làm sạch queue. Thao tác gửi đã quá hạn và có thể làm người dùng hiểu sai về hiệu lực của mã.

Một state machine đơn giản:

```mermaid
stateDiagram-v2
    [*] --> SCHEDULED
    SCHEDULED --> RUNNING: đến dueAt + claim hợp lệ
    SCHEDULED --> CANCELLED: yêu cầu hủy
    SCHEDULED --> EXPIRED: vượt latestStartAt
    RUNNING --> SUCCEEDED: hoàn tất
    RUNNING --> RETRY_WAIT: lỗi tạm thời + còn deadline
    RUNNING --> FAILED: lỗi không thể phục hồi / hết retry
    RUNNING --> EXPIRED: đã quá hạn theo chính sách
    RETRY_WAIT --> RUNNING: đến thời điểm retry + claim
    RETRY_WAIT --> EXPIRED: vượt deadline
    SUCCEEDED --> [*]
    CANCELLED --> [*]
    EXPIRED --> [*]
    FAILED --> [*]
```

Tách hai trường hợp:

- **Hạn bắt đầu (`latestStartAt`):** kiểm tra **trước** khi phát tác dụng phụ; job quá hạn nên chuyển `EXPIRED`/DLQ theo chính sách.
- **Hạn hoàn thành (`latestFinishAt`):** có thể cần timeout, hủy có hợp tác và compensation. Timeout Java/HTTP **không chắc chắn đã dừng tác vụ ở dịch vụ đích**; phải đối soát kết quả.

Một câu hỏi cần quyết định: khi đã bắt đầu đúng hạn nhưng hoàn thành trễ, ta tiếp tục, hủy hay đánh dấu vi phạm và bù trừ? Không có đáp án chung cho email, thanh toán, giải phóng chỗ đặt và báo cáo.

### 11.1. Có thể cam kết chạy chính xác đúng mốc không?

Không. Scheduler phải poll hoặc được đánh thức; Redis có thể bận, JVM có thể GC pause, OS có thể lên lịch muộn, mạng có RTT, process có thể crash. Độ trễ quan sát là tổ hợp:

\[
T_{\text{lag}}
\approx T_{\text{poll}}+
T_{\text{dispatch}}+
T_{\text{queue}}+
T_{\text{worker}}+
T_{\text{clockError}}.
\]

Đây là mô hình để phân tích, không phải công thức cộng tuyệt đối cho mọi đường thực thi. Chẳng hạn scheduler poll mỗi 500 ms cho độ trễ chờ poll trong điều kiện bình thường tối đa khoảng 500 ms nếu không có backlog; nhưng **không tạo một giới hạn cứng 500 ms** khi process bị dừng hoặc failover.

Nếu hệ thống yêu cầu deadline cứng, hãy định nghĩa phương án an toàn khi không thể thực thi đúng giờ: từ chối thao tác quá hạn, đối soát tại DB, cơ chế dự phòng độc lập và cảnh báo, thay vì cố coi `TTL` hoặc cron là lời hứa thời gian thực.

## 12. Java/Spring: triển khai lớp scheduler ở mức ứng dụng

Ví dụ mã sau cho thấy cách gọi Redis Lua script bằng Spring Data Redis; giả định các lớp dependency được inject và nội dung script nằm trong `RedisScript<Long> dispatchDueScript` được cấu hình qua resource Java. Đây là **ví dụ phần lõi**, không phải service production hoàn chỉnh.

```java
// Java 17+, Spring Data Redis; imports và cấu hình bean đã được lược bỏ.
@Service
class RedisDueJobDispatcher {
    private final StringRedisTemplate redis;
    private final RedisScript<Long> dispatchDueScript;

    RedisDueJobDispatcher(
            StringRedisTemplate redis,
            RedisScript<Long> dispatchDueScript) {
        this.redis = redis;
        this.dispatchDueScript = dispatchDueScript;
    }

    // Có thể có nhiều dispatcher: script chống xen ngang trên cùng slot.
    @Scheduled(fixedDelayString = "${jobs.scheduler.poll-ms:500}")
    public void dispatchReadyJobs() {
        Long count = redis.execute(
            dispatchDueScript,
            List.of("dq:{billing}:due", "dq:{billing}:ready"),
            "100"
        );
        if (count == null) {
            throw new IllegalStateException("Redis script did not return count");
        }
        // Metrics: count, latency, backlog và lỗi của scheduler.
    }
}
```

`@EnableScheduling` phải được bật trong cấu hình Spring. Nếu nhiều scheduler instance đều chạy một script, chúng sẽ tuần tự truy cập cùng một Redis node/slot, giảm việc chuyển cùng job trùng do polling; nhưng **không** giải quyết job trùng do Redis failover, retry, bug quản lý trạng thái và lỗi sau khi đã ghi một phần. Với queue rất lớn, đặt giới hạn batch và poll frequency có đo đạc; đừng chạy một script quá dài vì Lua có thể chặn các lệnh khác.

Worker xử lý Stream có thể sử dụng Spring Data Redis Stream listener container, Lettuce/Jedis hoặc vòng `XREADGROUP`. Pseudocode xử lý nên theo thứ tự:

```java
void handle(ReadyMessage message) {
    // Nguồn trạng thái có thẩm quyền: DB, không phải chỉ Stream payload.
    Job job = jobRepository.get(message.executionId());

    if (job.isTerminal() || job.isCancelled()) {
        stream.ack(message.streamId());  // Skip hợp lệ
        return;
    }

    if (job.isBeforeDueAt() || job.isPastLatestStart()) {
        // Trường hợp chưa tới hạn: bàn giao lại theo dueAt hiện tại;
        // trường hợp quá hạn: đánh dấu EXPIRED theo transaction DB.
        reconcileScheduleOrExpire(job);
        stream.ackAfterDurableHandoff(message.streamId());
        return;
    }

    Claim claim = jobRepository.claimIfEligible(message.executionId());
    if (!claim.granted()) {
        reconcileIfNeeded(job);
        stream.ackOnlyIfSafe(message.streamId());
        return;
    }

    // Provider hoặc DB đích phải hỗ trợ chống trùng khi có retry.
    ExternalResult result = executor.execute(
        claim.job(), claim.executionIdAsIdempotencyKey()
    );
    jobRepository.persistResultWithVersionCheck(claim, result);
    stream.ack(message.streamId());
}
```

Các method như `ackAfterDurableHandoff` là **mã giả thể hiện điều kiện nghiệp vụ**. Khi triển khai thật, phải quyết định giao thức update DB/Redis, trạng thái `RUNNING` bị treo và recovery. Không dùng việc `XACK` trả về thành công làm bằng chứng tác dụng phụ trong DB/provider đã hoàn tất.

### 12.1. Timeout và cancellation token

Ví dụ worker có deadline 10:05 nhưng HTTP client timeout lúc 10:04:59: timeout chỉ nói phía client **chưa nhận kết quả**, chưa chứng minh provider chưa thực hiện. Retry cần giữ cùng idempotency key hoặc tra cứu trạng thái trước. Với công việc dài, có thể dùng DB lease heartbeat và kiểm tra cancellation token giữa các bước; job hết lease cần được worker cũ dừng có hợp tác. Nếu tác vụ không hỗ trợ hủy, phải thiết kế bù trừ thay vì hứa “hủy tức thì”.

## 13. Redis Cluster, replication, persistence và những cửa sổ lỗi

### 13.1. Đặt key cùng slot và phân phối tải

Lua ở phần 5 dùng đồng thời ZSET và Stream nên hai key phải cùng hash tag:

```text
dq:{billing}:due
dq:{billing}:ready
```

Một slot có thể trở thành bottleneck nếu toàn bộ hàng triệu job đều đi qua một scheduler primary. Có thể chia thành các queue/nhóm:

```text
dq:{billing-00}:due / dq:{billing-00}:ready
dq:{billing-01}:due / dq:{billing-01}:ready
...
```

Chọn shard theo tenant hoặc hash của execution ID rồi đảm bảo mọi lần reschedule, cancel, retry đều route về shard đúng. Không giả định Sorted Set trên nhiều shard có một **thứ tự toàn cục**; nếu cần fairness, phải xây điều phối thêm. Việc thêm primary giúp phân tải khi các queue được phân tán, không làm một hot key duy nhất tự chạy song song.

### 13.2. Redis failover có thể mất thao tác mới nhất

Replication Redis thông thường là bất đồng bộ; một primary đã trả ACK cho `ZADD` hoặc `XADD` có thể chưa kịp gửi thay đổi cho replica được promote. Persistence RDB/AOF có các mức cam kết khác nhau; `appendfsync everysec` giảm mất dữ liệu trong nhiều tình huống nhưng không phải bảo đảm không mất lệnh sau mọi lỗi. `WAIT` giúp chờ một số replica nhận ghi nhưng không biến transaction DB + Redis thành một commit nguyên tử hay bảo đảm fsync.

Đối với job quan trọng:

1. Ghi job và event outbox tại nguồn bền vững trước.
2. Dùng Redis để tăng tốc xác định job tới hạn và giao việc.
3. Có **reconciliation** độc lập tìm job không có kết quả sau deadline, ngay cả khi Redis ZSET/Stream trống vì sự cố.
4. Đối soát effect bên ngoài theo `executionId` để biết có cần retry hay không.

### 13.3. Ma trận lỗi và hồi phục

| Điểm lỗi | Hậu quả có thể | Xử lý an toàn |
| --- | --- | --- |
| DB commit job, process chết trước `ZADD` | Redis thiếu lịch | Outbox/reconciliation xếp lại job |
| `ZADD` thành công, response timeout | Publisher không biết đã xếp | Retry với cùng job ID và version; không tạo execution mới |
| Scheduler lấy job, `XADD` lỗi | Job vẫn trong ZSET nếu script ghi Stream trước rồi xóa | Retry chuyển; cảnh báo Redis OOM/ACL |
| `XADD` thành công, lỗi trước `ZREM` | Có thể có job trong cả Stream và ZSET | Worker/idempotency xử lý trùng; reconciliation |
| Worker chết trước `XACK` | Message nằm pending | `XAUTOCLAIM` hoặc recovery, idempotent processing |
| Provider đã xử lý nhưng worker chưa ghi DB | Có nguy cơ tác dụng phụ lặp | Tra cứu provider hoặc retry với idempotency key |
| Worker xử lý lâu hơn lease | Hai worker có thể cùng nghĩ mình được phép | Fencing/version; kiểm tra quyền trước ghi tại nguồn đích |
| Failover mất `ZADD`/`XADD` gần nhất | Job chậm hoặc mất khỏi queue Redis | Dựng lại từ DB, đo deadline miss |
| Xóa/trim Stream quá sớm | Entry pending có thể không còn nội dung | Retention đủ dài; payload/job state bền vững |
| Redis đồng hồ lệch sau failover | Job được coi là đến hạn sớm/muộn | NTP, kiểm tra due/deadline tại nguồn có thẩm quyền |
| Job đã bị hủy nhưng Stream còn message | Worker vẫn thấy việc | Kiểm tra DB status/version trước side effect |

Độ tin cậy phải được kiểm tra trong điều kiện **tải nền thực**, bao gồm BGSAVE, AOF rewrite, replica full sync, failover và resharding. Benchmark chỉ lúc Redis rỗng và không persistence không đại diện production.

## 14. Kế hoạch capacity và khả năng xử lý đúng hạn

Giả sử cao điểm có `6.000` job/phút đến hạn, mỗi job cần trung bình 80 ms xử lý ở worker (thời gian bao gồm I/O tới provider), độ dài queue và số worker cần thiết không thể ước lượng chỉ từ Redis ops/s.

Theo Little's Law trong điều kiện ổn định:

\[
L=\lambda W.
\]

Tốc độ đến \(\lambda=6{,}000/60=100\) job/giây; với thời gian xử lý trung bình \(W=0.08\) giây, số job **đang xử lý đồng thời trung bình** khoảng `8`. Đó là giới hạn lý thuyết của workload trung bình, **không** có nghĩa tám worker là đủ cho p99, burst, retry và downtime.

Nếu muốn dự phòng khi có peak gấp ba lần (300 job/giây) và mục tiêu không vượt 60% công suất worker, mỗi worker thực thi một job tại một thời điểm, số worker ước lượng:

\[
N\ge \left\lceil\frac{300\times0.08}{0.60}\right\rceil=40.
\]

Đây chỉ là phép tính ban đầu dựa vào **thời gian xử lý trung bình và giả thiết độc lập**. Cần đo p95/p99, biến động provider, retry rate, bộ nhớ, connection pool, concurrency limit theo API và khả năng DB cập nhật trạng thái. Nếu provider chỉ cho 20 request đồng thời, tăng lên 40 worker không chắc giải quyết queue lag.

Các chỉ số quan trọng:

- **Scheduler backlog:** `ZCARD` của mỗi due queue.
- **Overdue backlog:** `ZCOUNT key -inf nowMs`, theo từng queue/tenant.
- **Schedule lag:** p50/p95/p99 từ `startedAt - dueAt`, tính bằng **thời gian bắt đầu thực tế của job** (không dùng thời điểm `XADD` thay thế).
- **Ready stream lag:** số message chưa xử lý theo group, PEL size, tuổi pending lớn nhất.
- **Retry/attempt:** tỷ lệ thất bại tạm thời, số attempt, `nextRetryAt`, DLQ, retry exhausted.
- **Deadline miss:** số/tỷ lệ job `latestStartAt`/`latestFinishAt` bị vượt; có khả năng phân nhóm theo job type và mức ưu tiên.
- **Độ bền:** outbox lag, reconciliation sửa thiếu lịch, failover, latency Redis, CPU, RSS, persistence và network.

Với deadline chặt, đo **phân vị độ trễ và số job quá hạn thực tế** quan trọng hơn QPS trung bình. Một nhóm job tới hạn cùng lúc có thể tạo burst mạnh dù tổng job/ngày không lớn.

### 14.1. Polling và batch

Nếu dùng poll 500 ms và batch 100, một vòng tốt có thể chuyển tối đa 100 job; với 6.000 job/phút (100 job/giây), throughput dispatch danh nghĩa cao hơn tải trung bình. Tuy nhiên, nếu nhiều nghìn job cùng tới hạn, một vòng batch sẽ để lại backlog; dispatcher có thể chạy thêm vòng ngắn khi chuyển đủ batch để giảm lag, kèm giới hạn CPU và script runtime.

Không đặt batch hàng chục nghìn trong một Lua script kéo dài vì Redis thực thi script không cho lệnh khác xen ngang. Thử các mức `batch=50, 100, 200` và poll interval khác nhau, đo Redis command latency lẫn số job bị trễ.

## 15. Kịch bản kiểm thử có kiểm soát

### 15.1. Test theo thời gian và tải

| Kịch bản | Cách tạo | Kết quả cần chứng minh |
| --- | --- | --- |
| Job chưa tới hạn | `dueAt=now+30s`, poll liên tục | Không chuyển vào ready trước due theo đồng hồ đã thống nhất |
| Job đến hạn | `dueAt<=now`, hai scheduler song song | Bình thường mỗi job được chuyển một lần; worker chấp nhận duplicate khi lỗi |
| Burst đồng thời | 10.000 job cùng `dueAt` | Lag p99, backlog và deadline miss dưới ngưỡng SLO |
| Worker crash trước ACK | Claim job, thực hiện tới checkpoint, kill worker | Job nằm pending và được reclaim, không gây effect trùng |
| Lỗi SMTP/API tạm thời | Trả 503/timeout có kiểm soát | Retry theo backoff+jitter, không chạy sau deadline |
| Job đã hết hạn | `latestStartAt < now` | Không gọi provider, ghi EXPIRED/violation |
| Cancel sau khi vào Stream | Cập nhật DB CANCELLED | Worker đọc event nhưng không thực thi effect |
| Reschedule gần due | Sửa `dueAt` + version khi scheduler đang poll | Không chạy lịch cũ; lịch mới chỉ chạy đúng generation |
| Redis failover | Đổi primary trong lab | Phát hiện thiếu job; reconciliation phục hồi từ DB |
| Clock skew | Cấu hình clock test giả lập/khác offset | Nguồn thời gian và kiểm tra lại deadline giữ hành vi theo hợp đồng |
| Stream trim quá nhỏ | Tạo pending rồi trim trong lab | Cảnh báo và phục hồi job từ DB |
| Cron qua DST | Timezone có chuyển DST, nhiều occurrence | Policy skip/duplicate được thực thi đúng |

Không dùng `FLUSHALL`, `DEBUG`, ngắt Redis production hay chạy load test phá dữ liệu trên hệ thống đang phục vụ khách hàng. Kịch bản failover, clock skew và lỗi persistence phải thực hiện trên môi trường riêng và có thể khôi phục.

### 15.2. Test concurrency bằng barrier

Khi có hai dispatcher và một job tới hạn, dùng test harness với `CountDownLatch` để đồng bộ cả hai gọi Lua script gần như đồng thời, rồi đọc Stream và ZSET. Đối với điều kiện bình thường, job phải rời ZSET và xuất hiện trong Stream một lần; test fault injection của trường hợp sau `XADD` trước `ZREM` phải chấp nhận duplicate và kiểm chứng idempotency ở worker.

Với worker, cố ý tạm dừng sau khi provider đã nhận kết quả nhưng trước khi ACK, sau đó dùng `XAUTOCLAIM` phục hồi. Assert không có hai order/payment record cho cùng `executionId`; chỉ kiểm tra số Stream message là không đủ.

### 15.3. Test deadline

Chọn SLO rõ ràng (ví dụ `99.9% lag <= 2s`) rồi kiểm thử đủ thời lượng với tải nền, burst, retries, periodic AOF rewrite và redis failover. Mỗi lần chạy ghi:

```yaml
test_id: delayed-queue-20261129-a
environment: staging
redis_version: "ghi-lai-INFO-server-thuc-te"
queue: "dq:{billing}:due"
worker_group: "billing-workers"
load:
  scheduled_jobs: 100000
  peak_due_jobs_per_second: 300
  dispatcher_poll_ms: 500
  max_batch: 100
  worker_concurrency: 40
slos:
  start_lag_p99_ms_max: 2000
  deadline_miss_rate_percent_max: 0.1
measurements:
  start_lag_p99_ms: null
  deadline_miss_rate_percent: null
  duplicate_delivery_total: null
  duplicate_business_effect_total: null
  max_pending_age_ms: null
  reconciled_jobs_total: null
  failover_test: "not-run"
decision: "pending"
```

Giá trị `null` có nghĩa **chưa đo**, không phải đã đạt. Nếu công cụ đo cho phép, lưu histogram và dòng thời gian theo UTC cho mỗi job type; báo cáo tỷ lệ chậm theo **thời gian job bắt đầu**, không chỉ thời gian publisher ghi Stream.

## 16. Vận hành, bảo mật và runbook sự cố

### 16.1. Quyền truy cập

- Dùng ACL giới hạn key prefix và lệnh cho API publisher, scheduler, worker và hệ quan sát theo đúng vai trò. Một consumer không cần quyền `FLUSHALL` hay `CONFIG SET`.
- Kết nối TLS khi cần, tránh Redis public Internet, giới hạn firewall và bảo vệ credential bằng secret manager.
- Member ZSET và nội dung Stream thường xuất hiện trong log/backup: dùng `executionId` khó đoán, đặt payload nhạy cảm ở kho phù hợp, không lưu token thanh toán/mật khẩu trong queue.
- Khi dùng Lua script, key được khai báo qua `KEYS`, không tự quét toàn keyspace hay tạo key ngoài phạm vi ACL một cách ngầm định.

### 16.2. Runbook khi backlog tăng

1. Xác định độ trễ thuộc giai đoạn nào: ZSET overdue, scheduler dispatch, Stream pending, worker throughput hay provider chậm.
2. Kiểm tra Redis CPU/memory/latency, `INFO persistence`, network, failover và các lệnh có thời gian thực thi cao.
3. Đọc `ZCARD`, `ZCOUNT` (tại mốc now thực tế), `XINFO GROUPS`, `XPENDING`, retry count, outbox lag và DB state theo cùng timestamp.
4. Nếu scheduler treo, khởi động lại với giới hạn batch và rate limit; nếu worker treo, reclaim pending khi lease timeout đủ lớn, tránh hai worker làm cùng effect.
5. Ưu tiên các job có `latestStartAt` gần hoặc đã hết hạn theo chính sách. **Không xả mù toàn bộ job quá hạn** vào provider để “hết backlog”.
6. Reconcile DB với queue; khôi phục job thiếu bằng execution ID giữ nguyên, đối soát với provider trước khi retry các thao tác không đảo ngược.
7. Ghi tỷ lệ deadline miss thực tế và nguyên nhân, cập nhật capacity/polling/retry sau khi sự cố được giải quyết.

Nếu quá thời hạn không thể chạy công việc có tác dụng phụ, ghi `EXPIRED` hoặc trạng thái cần can thiệp tại DB và phát cảnh báo. Đừng dùng `DEL` ZSET để “dọn” công việc chưa biết kết quả; nó có thể che mất bằng chứng quan trọng.

## 17. Checklist thiết kế trước khi triển khai

- [ ] Phân biệt `dueAt`, `latestStartAt`, `latestFinishAt`, TTL của metadata và định nghĩa độ trễ SLO.
- [ ] Lưu thời điểm thực thi dưới dạng instant UTC; lịch lặp giữ timezone và chính sách DST/misfire.
- [ ] Chọn Redis ZSET theo score `dueAtMs`; không dùng key expiration Pub/Sub như scheduler bền vững.
- [ ] Có cơ chế dispatch giới hạn batch và nguyên tử trong Redis; ghi vào Stream **trước** khi xóa ZSET, worker xử lý trùng.
- [ ] Stream có consumer group, `XACK`, `XPENDING`/`XAUTOCLAIM`, retention và recovery.
- [ ] Job quan trọng có DB/source of truth, outbox và reconciliation khi Redis/process crash.
- [ ] Worker kiểm tra status, due, version, deadline ở nguồn trước side effect; không dùng event Stream làm bằng chứng đủ.
- [ ] Retry có phân loại lỗi, backoff/jitter, giới hạn attempt, DLQ và đường xử lý vi phạm deadline.
- [ ] Có idempotency key/fencing hoặc cơ chế đối soát tác dụng phụ; không tuyên bố exactly once trên toàn hệ thống.
- [ ] Cancel/reschedule/cron occurrence có version và execution ID; event cũ không thể kích hoạt công việc đã hủy.
- [ ] Trong Cluster, các key Lua cùng slot; queue được phân tán và đo hot shard khi cần mở rộng.
- [ ] Giám sát schedule lag p95/p99, overdue backlog, stream pending, tuổi outbox, deadline miss, retry và failover.
- [ ] Đã chạy kiểm thử concurrent dispatch, worker crash, provider timeout, failover, time skew và backlog burst.

## 18. Bài tập vận dụng

**Bài 1 — Chọn cấu trúc:** Một job có `dueAt=10:15`, `latestStartAt=10:20`. Hãy mô tả key ZSET, score, Stream event và điều kiện worker phải kiểm tra. Giải thích vì sao TTL 15 phút của một key không đủ để tạo job đáng tin cậy.

**Bài 2 — Phân tích atomicity:** Viết timeline khi scheduler làm `ZREM` rồi `XADD` và Redis crash giữa hai bước. Sửa bằng Lua `XADD` rồi `ZREM`; trình bày vì sao vẫn cần idempotency khi lỗi runtime.

**Bài 3 — Retry:** Job gọi API SMS thất bại lần đầu lúc 10:00, retry 30 giây rồi 60 giây, `latestStartAt=10:01`. Lần retry nào còn được phép khởi chạy? Khi nhận timeout sau khi provider có thể đã xử lý, worker nên làm gì?

**Bài 4 — Consumer crash:** Worker A đã gọi payment provider thành công nhưng chết trước `XACK`; worker B dùng `XAUTOCLAIM` nhận lại. Nêu chính sách idempotency/cơ sở dữ liệu cần có để tránh thu tiền lần hai.

**Bài 5 — Lịch định kỳ:** Lập lịch nhắc nhở mỗi ngày lúc 08:00 tại `Asia/Ho_Chi_Minh`. Thiết kế `scheduleId`, `executionId`, unique constraint và chính sách misfire nếu hệ thống ngừng 3 ngày.

**Bài 6 — Capacity:** Tại giờ cao điểm có 300 job/giây; thời gian xử lý trung bình 80 ms, mỗi worker xử lý một job tại một thời điểm, target utilization 60%. Tính số worker lý thuyết ban đầu rồi nêu các yếu tố khiến p99/deadline miss vẫn có thể thất bại.

**Bài 7 — Đo SLA:** Một nhóm 10.000 job được xếp đúng `dueAt`, nhưng 1.000 job bắt đầu muộn quá 2 giây. Tính tỷ lệ deadline miss và so với SLO `99.9% start lag <=2s`; xác định bước hệ thống cần kiểm tra để khắc phục.

## Tài liệu tham khảo

- [Redis — Sorted Sets](https://redis.io/docs/latest/develop/data-types/sorted-sets/)
- [Redis — ZADD](https://redis.io/docs/latest/commands/zadd/)
- [Redis — ZRANGE và BYSCORE](https://redis.io/docs/latest/commands/zrange/)
- [Redis — Redis Streams](https://redis.io/docs/latest/develop/data-types/streams/)
- [Redis — XREADGROUP](https://redis.io/docs/latest/commands/xreadgroup/)
- [Redis — XACK](https://redis.io/docs/latest/commands/xack/)
- [Redis — XAUTOCLAIM](https://redis.io/docs/latest/commands/xautoclaim/)
- [Redis — XTRIM](https://redis.io/docs/latest/commands/xtrim/)
- [Redis — TIME](https://redis.io/docs/latest/commands/time/)
- [Redis — Scripting with Lua](https://redis.io/docs/latest/develop/programmability/eval-intro/)
- [Redis — Keyspace notifications](https://redis.io/docs/latest/develop/pubsub/keyspace-notifications/)
- [Redis — Persistence](https://redis.io/docs/latest/operate/oss_and_stack/management/persistence/)
- [Redis — Replication](https://redis.io/docs/latest/operate/oss_and_stack/management/replication/)
- [Spring Framework — Scheduling](https://docs.spring.io/spring-framework/reference/integration/scheduling.html)
