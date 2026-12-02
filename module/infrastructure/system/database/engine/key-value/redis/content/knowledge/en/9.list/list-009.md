# Mất kết nối, khôi phục tác vụ và giới hạn hàng đợi dựa trên Redis List

## 1. Bài toán: một hàng đợi hoạt động đúng cả khi mọi thứ không thuận lợi

Redis List là một danh sách có thứ tự, có thể thêm và lấy phần tử ở hai đầu. Nhờ các lệnh như `LPUSH`, `RPOP`, `BLPOP`, `BRPOP` và `BLMOVE`, List thường được dùng để xây hàng đợi đơn giản giữa producer và worker.

Ví dụ, dịch vụ Java nhận yêu cầu gửi email xác nhận đơn hàng: HTTP API ghi một tác vụ vào Redis; một hoặc nhiều worker lấy tác vụ và gọi dịch vụ email. Khi mọi thành phần đều hoạt động, mô hình này dễ triển khai. Tuy nhiên, câu hỏi khó xuất hiện khi:

- Worker lấy tác vụ xong rồi **mất kết nối hoặc sập tiến trình**.
- Tác vụ đã hoàn tất nhưng **phản hồi ACK hoặc phản hồi Redis bị mất**.
- Một worker chạy quá lâu, bị coi là chết và tác vụ được giao lại.
- Producer tạo tác vụ nhanh hơn khả năng tiêu thụ khiến List **tăng không giới hạn**.
- Redis primary xảy ra failover, AOF/RDB chưa kịp lưu hoặc replica chưa nhận write.
- Tác vụ lỗi liên tục, cần retry có giới hạn và chuyển sang hàng đợi lỗi.

Đây là nội dung của chương **List** trong module `DATABASE_ENGINE_KEY_VALUE_REDIS`, liên kết với các chủ đề thiết kế key, TTL, lưu bền, replication, clustering, Java client và chẩn đoán hiệu năng. Mục tiêu không chỉ biết lệnh mà còn hiểu **bảo đảm thực tế** của hàng đợi trước lỗi.

### Kết quả học tập

Sau bài này, bạn có thể:

1. Phân tích độ tin cậy của queue `LPUSH` + `BRPOP` khi worker/mạng gặp sự cố.
2. Dùng `BLMOVE` đưa job từ List chờ sang List đang xử lý, ACK bằng `LREM` và tổ chức recovery.
3. Phân biệt **at-most-once**, **at-least-once** và yêu cầu xử lý đúng một lần (*effectively-once* qua idempotency).
4. Thiết kế lease/timeout, retry, dead-letter queue (DLQ) và cơ chế giám sát.
5. Đặt giới hạn độ dài queue bằng một thao tác nguyên tử, thực hiện backpressure và tính đến memory limit.
6. Nhận diện giới hạn List khi triển khai trên Redis Cluster, Redis persistence/replication và Java.

## 2. Nền tảng: List làm queue FIFO như thế nào?

Một cách phổ biến để triển khai FIFO là **producer thêm bên trái**, worker **lấy bên phải**:

```text
Producer:
  LPUSH queue:mail:ready job-A      # [A]
  LPUSH queue:mail:ready job-B      # [B, A]
  LPUSH queue:mail:ready job-C      # [C, B, A]

Worker:
  BRPOP queue:mail:ready 0         # lấy A trước
  BRPOP queue:mail:ready 0         # lấy B tiếp

List còn lại: [C]
                 LEFT             RIGHT
```

Mẫu này FIFO đối với thứ tự các lệnh `LPUSH` được Redis thực thi; khi nhiều producer gửi đồng thời, thứ tự xử lý tại Redis có thể khác thứ tự sự kiện diễn ra bên ngoài. Khi có nhiều worker, thứ tự **bắt đầu xử lý** có thể theo lúc pop, nhưng thứ tự **hoàn thành** không được bảo đảm.

| Lệnh | Vai trò | Chú ý |
|---|---|---|
| `LPUSH key value` | Đưa item vào đầu trái | Trả độ dài List mới |
| `RPOP key` | Lấy và **xóa** item ở đầu phải | Trả null nếu key không có/không còn item |
| `BRPOP key timeout` | Chờ lấy từ đầu phải khi List rỗng | Khi có item, nó bị xóa ngay khi trả về |
| `LLEN key` | Đếm item trong List | Trả `0` nếu List không có |
| `LRANGE key start stop` | Xem một phạm vi item | Không xóa; không dùng đọc toàn bộ List khổng lồ |
| `LREM key count element` | Xóa item khớp giá trị | Cần bảo đảm ID tác vụ duy nhất khi dùng để ACK |

`BRPOP` là **blocking command**: Redis có thể giữ request chờ mà không bắt CPU bận theo kiểu vòng lặp `RPOP` liên tục. Tham số timeout dùng đơn vị **giây**; `0` nghĩa là chờ vô hạn, còn timeout dương giới hạn thời gian chờ. Tùy phiên bản/client, blocking timeout có thể nhận số thực; hãy kiểm tra khả năng tương thích.

### 2.1. Chạy thử queue đơn giản

Trong terminal producer:

```bash
redis-cli DEL lab:mail:ready
redis-cli LPUSH lab:mail:ready job-A
redis-cli LPUSH lab:mail:ready job-B
redis-cli LLEN lab:mail:ready
```

Trong terminal worker:

```bash
redis-cli BRPOP lab:mail:ready 5
redis-cli BRPOP lab:mail:ready 5
redis-cli BRPOP lab:mail:ready 5
```

Hai lần đầu nhận `job-A` rồi `job-B`. Lần thứ ba chờ tối đa khoảng năm giây, sau đó trả **null reply** nếu không có job. Null do timeout không phải bằng chứng Redis đã mất dữ liệu trong quá khứ, mà là “không có item được lấy trước hạn”.

Redis không duy trì key List rỗng theo thao tác thông thường: khi item cuối bị pop, key có thể biến mất; `LLEN` trên key đó vẫn trả `0`. Tương tự, timeout của một lệnh blocking không có nghĩa List đã bị xóa; nó chỉ phản ánh kết quả chờ.

## 3. Vì sao LPUSH + BRPOP có thể làm mất tác vụ?

Vấn đề nằm ở **thời điểm xóa job**: `BRPOP` xóa job khỏi List **trước khi** ứng dụng hoàn tất xử lý bên ngoài Redis.

```mermaid
sequenceDiagram
    participant P as Producer
    participant R as Redis List ready
    participant W as Worker
    participant E as Hệ thống ngoài
    P->>R: LPUSH job-A
    W->>R: BRPOP ready
    R-->>W: job-A (đã xóa khỏi ready)
    Note over W: Worker bị crash
    Note over R,W: Không còn bản ghi job trong ready
    Note over E: Side effect chưa diễn ra
```

**Nhận xét:** Redis đã xử lý `BRPOP` đúng theo hợp đồng lệnh. Chính **giao thức ứng dụng** không có xác nhận hoàn tất (*acknowledgement*) và không lưu trạng thái *đang xử lý*, nên không thể tự khôi phục job sau crash.

### 3.1. Bảng thời điểm lỗi

| Thời điểm lỗi | Trạng thái ở queue đơn giản | Hệ quả |
|---|---|---|
| Producer chưa gửi `LPUSH` | Job chưa có trong Redis | Producer cần quyết định gửi lại/ghi vào nguồn bền vững |
| Redis đã thực thi `LPUSH` nhưng phản hồi về producer mất | Job **có thể** đã có trong ready | Retry mù có thể tạo **job trùng** |
| Worker chờ `BRPOP` rồi ngắt kết nối trước khi Redis thực thi pop | Job còn trong ready nếu chưa bị worker khác lấy | Kết nối lại và tiếp tục chờ |
| Redis đã pop nhưng phản hồi về worker mất | Job đã bị xóa khỏi ready nhưng worker có thể chưa thấy | Job có thể bị **mất đối với ứng dụng** |
| Worker nhận job rồi chết trước khi xử lý | Job không còn trong ready | Không có recovery tự động |
| Worker xử lý xong rồi chết | Side effect có thể đã xảy ra | Không còn trạng thái ACK để suy luận |

Một lệnh Redis nguyên tử **không đồng nghĩa** thao tác nghiệp vụ liên quan (gửi email, gọi HTTP, commit database) cũng nằm trong cùng transaction. Redis và hệ thống ngoài không tự có giao dịch phân tán.

## 4. Reliable List queue: ready → processing → ACK

Để không xóa hẳn job ngay khi worker nhận, dùng hai List:

```text
queue:{mail}:ready                  # job chờ
queue:{mail}:processing             # job đã giao nhưng chưa ACK

  Producer                Worker nhận             Worker hoàn thành
  LPUSH ready jobId  ---> BLMOVE ready processing  ---> LREM processing 1 jobId
                            RIGHT LEFT                (ACK)
```

Ý tưởng:

1. Producer tạo một **job ID duy nhất** và đẩy vào `ready`.
2. Worker lấy job từ `ready` đồng thời đưa nó vào `processing` trong **một lệnh Redis nguyên tử**.
3. Worker thực thi tác vụ và ghi nhận kết quả ở nơi đích.
4. **Chỉ khi xử lý thành công**, worker ACK bằng cách xóa đúng job khỏi `processing`.
5. Một tiến trình recovery theo dõi các job ở `processing` quá hạn và đưa lại về `ready` hoặc sang DLQ.

Mẫu này giúp tránh khoảng trống “pop khỏi ready rồi chưa kịp đưa vào processing”. Tuy nhiên, **List không tự cung cấp** pending-entry list, lease, ACK, retry count hay auto-claim. Ứng dụng vẫn phải hiện thực và giám sát các phần đó.

### 4.1. BLMOVE và LMOVE

Từ Redis 6.2, lệnh chuyển phần tử giữa hai List là:

```text
LMOVE source destination LEFT|RIGHT LEFT|RIGHT
BLMOVE source destination LEFT|RIGHT LEFT|RIGHT timeout
```

Với queue FIFO dùng `LPUSH`, lựa chọn `RIGHT LEFT` nghĩa là lấy job cũ nhất bên phải của `ready` và đưa nó sang bên trái `processing`:

```bash
redis-cli DEL 'queue:{mail}:ready' 'queue:{mail}:processing'
redis-cli LPUSH 'queue:{mail}:ready' job-A
redis-cli LPUSH 'queue:{mail}:ready' job-B
redis-cli BLMOVE 'queue:{mail}:ready' 'queue:{mail}:processing' RIGHT LEFT 5
redis-cli LRANGE 'queue:{mail}:ready' 0 -1
redis-cli LRANGE 'queue:{mail}:processing' 0 -1
```

Kết quả `BLMOVE` là `job-A`; `processing` chứa `job-A`, còn `ready` chứa `job-B`. Lệnh `BLMOVE` có thể chờ nếu source rỗng; `LMOVE` là biến thể **không blocking**, trả null ngay nếu source không có item.

`BRPOPLPUSH source destination timeout` là cách diễn đạt cũ của việc lấy bên phải và đẩy sang bên trái; từ Redis 6.2 lệnh này đã được **đánh dấu deprecated**, nên ưu tiên `BLMOVE ... RIGHT LEFT timeout` khi server/client hỗ trợ. Với phiên bản cũ hơn, phải xác nhận lệnh và đường nâng cấp trước khi dùng.

**Lưu ý Redis Cluster:** hai key tham gia một lệnh `LMOVE`/`BLMOVE` phải thỏa điều kiện cùng hash slot. Hash tag `{mail}` trong ví dụ giữ `ready` và `processing` cùng slot. Không gắn **cùng một hash tag toàn cục** cho mọi queue nếu muốn các queue độc lập phân bố lên nhiều primary.

### 4.2. ACK bằng LREM

Sau khi thực hiện side effect thành công:

```bash
redis-cli LREM 'queue:{mail}:processing' 1 job-A
redis-cli LRANGE 'queue:{mail}:processing' 0 -1
```

`LREM key 1 value` xóa **một lần xuất hiện đầu tiên** của value từ trái sang phải. Phản hồi `1` nghĩa là đã xóa được một item; `0` nghĩa là không tìm thấy. Với các queue dùng payload trùng nhau (ví dụ hai email đều có nội dung `"hello"`), `LREM 1 "hello"` có thể xóa sai phần tử. Vì thế nên đặt **job ID duy nhất trong List**, còn payload lưu tại một key/hash riêng, hoặc dùng envelope có ID không trùng nhau.

ACK chỉ có nghĩa job đã được xóa khỏi List `processing` **tại Redis**. Nó không chứng minh giao dịch database đã commit nếu worker ACK quá sớm. Quy tắc cơ bản là: **xác nhận side effect bền vững trước, ACK sau**. Khoảng giữa hai bước vẫn có thể gây xử lý trùng khi ACK thất bại; xem mục 5.

## 5. At-most-once, at-least-once và “exactly once” có gì khác?

| Mức bảo đảm mong muốn | Mô hình thường thấy | Điểm phải đánh đổi |
|---|---|---|
| **At-most-once** | `BRPOP` rồi xử lý, không giao lại | Có thể **mất job** khi worker ngắt sau pop |
| **At-least-once** | Chuyển sang `processing`, ACK sau xử lý, retry quá hạn | Có thể **xử lý trùng** khi phản hồi/ACK mất hoặc lease hết hạn |
| **Effectively-once** ở tác động nghiệp vụ | At-least-once **kết hợp idempotency/deduplication ở nơi ghi kết quả** | Cần trạng thái bền vững và thiết kế giao dịch tại hệ thống đích |
| **Exactly-once end-to-end** | Không có sẵn chỉ nhờ Redis List | Đòi hỏi đặc tả ranh giới giao dịch và phương thức phối hợp nhiều thành phần |

Các thuật ngữ trên chỉ có ý nghĩa khi nói rõ **giới hạn lỗi được giả định**. Redis List không tự bảo đảm không mất dữ liệu sau failover nếu primary hoặc snapshot/AOF chưa lưu kịp. At-least-once ở tầng worker cần cả thiết kế recovery, dữ liệu tác vụ tồn tại bền vững theo yêu cầu và các lần xử lý lại được quản lý.

### 5.1. Khi worker sập trước khi side effect hoàn tất

```text
BLMOVE job-A: ready -> processing (Redis hoàn tất)
Worker bắt đầu gửi email
Worker sập trước khi dịch vụ email xác nhận
Reaper thấy job-A quá hạn và đưa lại ready
Worker mới xử lý job-A
```

Recovery giúp **không bỏ quên job**, nhưng dịch vụ email có thể đã nhận request trước khi worker chết. Khi gửi lại, có nguy cơ gửi hai email. Không thể biết kết quả chắc chắn chỉ từ trạng thái Redis nếu hệ thống ngoài không có cơ chế truy vấn/khử trùng.

### 5.2. Khi side effect đã hoàn tất nhưng ACK mất

```text
Worker BLMOVE job-A
Worker commit giao dịch database thành công
Worker gửi LREM processing 1 job-A
Mạng đứt, worker không nhận được phản hồi LREM
```

Hai khả năng đều tồn tại: Redis **đã xóa** job khỏi processing, hoặc lệnh chưa thực thi. Worker không thể đơn giản gửi lại toàn bộ side effect chỉ vì ACK bị timeout. Nếu job vẫn nằm ở processing và sau đó recovery chạy, xử lý lại phải **idempotent**.

### 5.3. Mẫu idempotency với database quan hệ

Mỗi job mang một `jobId` bất biến. Ví dụ đối với `order-created`, worker xử lý trong một transaction của database:

```sql
-- Ví dụ khái niệm; cú pháp upsert/lock tùy hệ quản trị CSDL.
BEGIN;
INSERT INTO processed_jobs(job_id) VALUES ('job-A');
-- Nếu vi phạm UNIQUE(job_id), xem đây là yêu cầu đã xử lý.
-- Nếu insert thành công, ghi thay đổi nghiệp vụ cần thiết.
UPDATE orders SET notification_state = 'READY'
WHERE order_id = 42;
COMMIT;
```

Yêu cầu chính: thao tác ghi dấu `processed_jobs(job_id)` và cập nhật nghiệp vụ nằm **trong cùng transaction database**. Nếu transaction bị rollback thì cả hai cùng rollback; nếu commit thành công, retry sau đó phát hiện ID đã xử lý và không lặp side effect.

Với dịch vụ ngoài như email/payment API, ưu tiên dùng **idempotency key** được nhà cung cấp hỗ trợ hoặc lưu trạng thái outbound request và đối soát kết quả. Unique ID trong Redis một mình không thể buộc hệ thống ngoài xử lý đúng một lần.

## 6. Kết nối worker bị đứt: cần làm gì?

### 6.1. Timeout blocking không có nghĩa là job bị mất

Lệnh `BLMOVE ... 5` hoặc `BRPOP ... 5` có thể trả null do hết thời gian chờ. Đây là tình huống **bình thường**: lúc đó không có job được lấy. Worker có thể quay lại chờ, đồng thời kiểm tra tín hiệu dừng ứng dụng, shutdown và health.

Ngược lại, **connection timeout hoặc socket exception** là lỗi truyền thông, không phải phản hồi null của Redis. Sau lỗi, không được giả định lệnh chắc chắn chưa thực thi. Redis có thể đã chuyển job sang `processing` nhưng kết quả chưa tới client.

### 6.2. Một lượt mất kết nối có thể có ba kết cục

| Trạng thái thực thi khi mạng đứt | Điều worker quan sát | Kết quả cần xử lý |
|---|---|---|
| Lệnh `BLMOVE` chưa tới Redis | Socket error | Job vẫn ở ready (trừ khi worker khác lấy) |
| Redis đã chuyển job, phản hồi mất | Socket error | Job ở processing, cần cơ chế khám phá/recovery |
| Worker đã nhận ID rồi mất kết nối trong lúc xử lý | Redis command sau đó có thể lỗi | Worker có thể tiếp tục side effect, nhưng ACK có thể chưa thực hiện được |

**Không tự động coi tất cả socket error là “không có job”**. Một số Java client có chính sách reconnect và replay command; phải kiểm tra hợp đồng của phiên bản Lettuce/Jedis đang dùng. Việc gửi lại một thao tác không idempotent có thể chuyển/xóa thêm job khác hoặc ghi trùng.

### 6.3. Quy trình ứng dụng khi reconnect

1. Ghi log có cấu trúc gồm `workerId`, `jobId` (nếu biết), thời điểm, command và correlation ID; tránh log payload chứa dữ liệu nhạy cảm.
2. Đánh dấu trạng thái kết nối, **không báo ACK** cho job chưa được xác nhận.
3. Tạo lại kết nối theo backoff có jitter; tránh mọi worker reconnect cùng lúc với tốc độ quá cao.
4. Nếu worker có job đang xử lý, áp dụng chính sách rõ ràng: có tiếp tục khi lease còn hạn hay cần chờ recovery? Không chạy cùng job ở hai luồng mà không có cơ chế fencing/idempotency.
5. Kích hoạt luồng kiểm kê `processing` để reaper tìm job có kết quả không chắc chắn, thay vì tự ý xóa toàn bộ processing khi service khởi động.
6. Sau khi kết nối hồi phục, theo dõi độ dài queue, tuổi job, retry và số tác vụ quá hạn.

Một **blocking connection** có thể bị dành riêng cho lệnh đang chờ, tùy client/cách pooling. Trong Java, không dùng cùng một connection có lệnh chặn dài cho mọi lệnh điều khiển và giám sát nếu API/client không đảm bảo multiplexing phù hợp; có thể dùng kết nối riêng cho worker blocking và kết nối khác cho ACK/metrics.

## 7. Khôi phục job mắc kẹt trong processing

Với List, Redis không gắn **thời điểm claim** hoặc **thời hạn visibility** vào từng phần tử. `processing` chỉ là một List bình thường; phải bổ sung metadata nếu muốn biết job nào đã quá hạn.

### 7.1. Tối thiểu cần những trường nào?

Một thiết kế thường có:

```text
queue:{mail}:ready           List   [jobId, ...]
queue:{mail}:processing      List   [jobId, ...]
queue:{mail}:leaseTokens     Hash   jobId -> token của lần claim
queue:{mail}:deadlines       ZSet   jobId -> thời điểm lease hết hạn (ms)
queue:{mail}:attempts        Hash   jobId -> số lần thử
queue:{mail}:dlq             List   [jobId, ...]
job:{mail}:job-A             String/Hash chứa payload và schema
```

Các key `queue:{mail}:...` có cùng hash tag, cho phép script nguyên tử thao tác metadata và List trên một Redis Cluster slot. Nếu payload cũng cần được chỉnh trong cùng script, key chứa payload phải đáp ứng quy tắc cùng slot. Không cần nhất thiết lưu payload trong List: lưu **job ID duy nhất** giúp ACK và dedup rõ ràng hơn.

**Lease** là quyền xử lý có giới hạn thời gian. Nếu worker không hoàn thành trước deadline, reaper có thể giao lại job. Worker còn sống nhưng chạy chậm vẫn có thể tiếp tục xử lý sau deadline: vì thế lease một mình **không ngăn side effect trùng**.

### 7.2. Hạn chế của BLMOVE + ghi lease sau đó

Ví dụ tưởng chừng đủ:

```text
BLMOVE ready processing RIGHT LEFT 0
HSET leaseTokens job-A worker-token-123
ZADD deadlines 1730000000000 job-A
```

`BLMOVE` chỉ bảo đảm thao tác **chuyển giữa hai List** là nguyên tử. Nếu worker sập sau `BLMOVE` nhưng trước `HSET`/`ZADD`, job ở `processing` **không có metadata lease**. Reaper chỉ quét `deadlines` sẽ **không tìm thấy** job ấy.

Có hai hướng:

1. **Chấp nhận BLMOVE blocking**, nhưng reaper phải kiểm kê **toàn bộ processing** theo batch và gắn thời điểm phát hiện cho job không có lease; sau thời gian ân hạn mới xử lý recovery. Cần tính tới worker còn sống, concurrency và tính nhất quán.
2. **Gom claim + tạo lease vào một Lua script/Redis Function nguyên tử**, thường dùng `LMOVE` không blocking trong script rồi thêm metadata. Worker poll có backoff/jitter khi không có job. Hướng này loại bỏ khoảng trống giữa việc chuyển job và ghi metadata, nhưng đánh đổi thao tác blocking lấy polling có điều tiết.

Không thể gọi `BLMOVE` theo cách blocking trong Lua script để vừa chờ vừa tạo lease: blocking command không được sử dụng với ngữ nghĩa chờ bên trong script. Mỗi giải pháp phải chấp nhận phạm vi tính năng của Redis và chi phí vận hành phù hợp.

### 7.3. Claim + lease nguyên tử trong một script

Ví dụ dưới đây dùng **Redis 6.2+**, đưa job cũ nhất từ `ready` sang `processing` bằng `LMOVE`, ghi token claim và deadline trong cùng script. Worker tạo token ngẫu nhiên duy nhất cho **mỗi lần claim**, truyền `leaseMs` là số nguyên dương:

```lua
-- KEYS[1] = ready List
-- KEYS[2] = processing List
-- KEYS[3] = leaseTokens Hash
-- KEYS[4] = deadlines ZSet
-- ARGV[1] = claim token (duy nhất cho mỗi lần claim)
-- ARGV[2] = thời gian lease tính theo mili-giây

local token = ARGV[1]
local leaseMs = tonumber(ARGV[2])
if not token or token == '' or not leaseMs
   or leaseMs < 1 or leaseMs % 1 ~= 0 then
    return redis.error_reply('invalid claim arguments')
end

local jobId = redis.call('LMOVE', KEYS[1], KEYS[2], 'RIGHT', 'LEFT')
if not jobId then
    return false
end

local t = redis.call('TIME')
local nowMs = tonumber(t[1]) * 1000 + math.floor(tonumber(t[2]) / 1000)

redis.call('HSET', KEYS[3], jobId, token)
redis.call('ZADD', KEYS[4], nowMs + leaseMs, jobId)
return jobId
```

Đây là **mẫu kiến trúc**, cần thử trên phiên bản Redis/triển khai thực tế và hoàn thiện kiểm soát lỗi trước production. Toàn bộ key trong `KEYS` phải cùng slot nếu chạy Cluster; các tham số số phải được ràng buộc để tránh thời hạn vô lý. Vì script dùng `LMOVE` không blocking, khi trả null worker nên ngủ một khoảng có backoff/jitter, không chạy vòng `EVAL` liên tục chiếm CPU.

**Ưu điểm:** khi script trả thành công, trạng thái List và metadata lease được tạo trong một lần xử lý Redis. Nếu mất phản hồi, job vẫn nằm trong processing với metadata để recovery tìm ra. **Giới hạn:** nếu Redis mất dữ liệu sau failover, script không bảo đảm persistence tuyệt đối; script cũng không làm side effect ngoài Redis trở nên nguyên tử.

### 7.4. ACK có kiểm tra claim token

Nếu worker cũ xử lý chậm, trong lúc đó lease hết hạn và reaper giao job cho worker mới, ACK muộn của worker cũ **không được xóa** bản ghi processing thuộc về lần claim mới.

Script ACK sau kiểm tra token:

```lua
-- KEYS[1] = processing
-- KEYS[2] = leaseTokens
-- KEYS[3] = deadlines
-- ARGV[1] = jobId
-- ARGV[2] = token của lần claim hiện tại

if redis.call('HGET', KEYS[2], ARGV[1]) ~= ARGV[2] then
    return 0  -- token đã đổi / job không còn thuộc claim này
end

if redis.call('LREM', KEYS[1], 1, ARGV[1]) ~= 1 then
    return 0
end

redis.call('HDEL', KEYS[2], ARGV[1])
redis.call('ZREM', KEYS[3], ARGV[1])
return 1
```

Ở đây mã `1` nghĩa là đã ACK một job của claim khớp token, `0` nghĩa là không thể ACK theo điều kiện hiện có. Job ID phải **duy nhất trong queue** để `LREM 1 jobId` không loại nhầm phần tử. Nếu có ghi nhận số lần thử, xóa payload hoặc sự kiện audit, phải xác định thời điểm và trách nhiệm dọn metadata tương ứng; không xóa payload sớm nếu còn cần điều tra/retry.

Lua chạy nguyên tử theo thứ tự lệnh Redis nhưng **không tự rollback** mọi write nếu phát sinh lỗi runtime giữa chừng. Mẫu cần được kiểm thử, kiểm tra kiểu key và input phù hợp. Các thao tác ở đây gọn, không duyệt List lớn trong script.

### 7.5. Reaper kiểm tra deadline và giao lại

Reaper định kỳ tìm job hết hạn:

```text
ZRANGEBYSCORE deadlines -inf nowMillis LIMIT 0 100
```

Với mỗi job ứng viên, reaper chạy **một script có kiểm tra điều kiện**: lấy token hiện tại, xác nhận deadline vẫn hết hạn; xóa đúng job khỏi processing; thêm lại ready; xóa lease metadata. Các bước này phải trong **một thao tác nguyên tử** để tránh race với worker ACK/renew lease.

Ví dụ về logic script khôi phục (token kỳ vọng được lấy từ metadata của ứng viên):

```lua
-- KEYS[1] = ready
-- KEYS[2] = processing
-- KEYS[3] = leaseTokens
-- KEYS[4] = deadlines
-- ARGV[1] = jobId
-- ARGV[2] = expectedToken
-- ARGV[3] = nowMillis (nên dùng một nguồn đồng hồ thống nhất)

local currentToken = redis.call('HGET', KEYS[3], ARGV[1])
local deadline = redis.call('ZSCORE', KEYS[4], ARGV[1])

if currentToken ~= ARGV[2] or not deadline
   or tonumber(deadline) > tonumber(ARGV[3]) then
    return 0
end

if redis.call('LREM', KEYS[2], 1, ARGV[1]) ~= 1 then
    return 0
end

redis.call('LPUSH', KEYS[1], ARGV[1])
redis.call('HDEL', KEYS[3], ARGV[1])
redis.call('ZREM', KEYS[4], ARGV[1])
return 1
```

**Tại sao kiểm tra token và deadline lần nữa?** Vì thời gian giữa lần reaper liệt kê ứng viên và lúc chạy script, worker có thể đã gia hạn lease hoặc ACK. Nếu thông tin không còn khớp, script trả `0` và không đụng job.

Với job có TTL/lease kéo dài, hãy bổ sung heartbeat/renew lease bằng thao tác nguyên tử có kiểm tra token. Với tác vụ rất dài, timeout cần dựa trên worst-case hợp lý; đừng để reaper luôn lấy lại job trong khi worker còn làm tốt.

**Cần xử lý thêm trong production:**

- Một job được xử lý lại nhiều lần nên có **attempt count**, giới hạn retry và DLQ.
- Requeue vào đầu trái `ready` đặt job ở vị trí mới nhất với FIFO `LPUSH`/`RPOP`; chính sách thứ tự và công bằng sau retry phải được chấp nhận rõ.
- Trạng thái `processing` bị thiếu lease do dữ liệu cũ, migration hoặc lỗi ngoài script cần cơ chế reconciliation riêng; chỉ quét ZSet sẽ không thấy nó.
- Reaper có thể crash giữa các lần lấy ứng viên; thao tác phục hồi nguyên tử cho phép **thử lại**, nhưng không thay thế giám sát.
- Nếu worker cũ vẫn thực hiện side effect sau lease expiry, idempotency/fencing ở hệ thống đích vẫn cần thiết.

## 8. Retry, backoff, DLQ và poisoned jobs

Không phải job nào cũng thất bại vì mất kết nối Redis. Một tác vụ có thể có dữ liệu sai, vi phạm schema, không đủ quyền, gọi dịch vụ ngoài bị rate limit hoặc gặp timeout tạm thời.

| Loại lỗi | Ví dụ | Cách phản ứng |
|---|---|---|
| Lỗi tạm thời | HTTP 503, mất kết nối DB ngắn | Retry có **backoff + jitter**, giới hạn số lần |
| Lỗi không thể khôi phục theo cách hiện tại | Email không hợp lệ, schema thiếu field bắt buộc | Chuyển DLQ, ghi lý do, tránh retry vô hạn |
| Lỗi kết quả không rõ | Payment API timeout sau request | Tra cứu trạng thái/idempotency key trước khi retry side effect |
| Worker crash giữa chừng | Job còn trong processing | Reaper giao lại khi lease hết hạn |
| Redis unavailable | Không thể claim/ACK/requeue | Phụ thuộc durability, giám sát và xử lý reconnect; không tự xem là job fail |

**Retry ngay lập tức trong một vòng lặp** có thể tạo “poisoned message loop”, làm worker xử lý cùng job lỗi liên tục và cản trở những job tốt. Với retry không cần xảy ra ngay, có thể dùng một **Sorted Set hẹn giờ** với score là thời điểm sớm nhất được retry, và scheduler đưa job đủ hạn về List `ready`.

List không tự có chức năng delayed delivery hay phân loại lỗi. Nếu số trạng thái ngày càng nhiều (ready, processing, delayed, retry, DLQ, pending), chi phí tự hiện thực kiểm soát race và giám sát tăng nhanh. Khi đó Redis Streams với consumer groups, `XACK`, pending entries và `XAUTOCLAIM` thường phù hợp hơn.

### 8.1. Dead-letter queue không phải nơi bỏ mặc dữ liệu

`queue:{mail}:dlq` có thể chứa ID của job đã vượt giới hạn thử hoặc có lỗi không phục hồi. Cần lưu:

- Job ID, lỗi cuối cùng và nguyên nhân chuyển DLQ.
- Số lần thử, thời điểm tạo, thời điểm thất bại, worker và correlation ID.
- Payload hoặc tham chiếu payload còn truy cập được.
- Chính sách giữ dữ liệu, quyền xem, cách replay có kiểm soát và chống gửi trùng.

Chuyển từ processing sang DLQ và dọn metadata cần thao tác nguyên tử hoặc logic reconciliation thích hợp. Không xóa job khỏi processing **trước khi** bảo đảm bản ghi DLQ còn tồn tại; và không tự replay một tác vụ đã tạo side effect không đảo ngược nếu chưa đối soát.

## 9. Vì sao hàng đợi phải có giới hạn?

Nếu producer tạo 5.000 job/giây còn worker hoàn thành 3.000 job/giây, lượng job tồn đọng tăng:

\[
\Delta Q \approx (\lambda - \mu)\times t
\]

Trong đó `\lambda` là tốc độ nhận job, `\mu` là tốc độ xử lý, `t` là thời gian chênh lệch được duy trì. Với ví dụ trên, **sau 10 phút** hàng đợi có thể tăng thêm khoảng **1.200.000 job** (nếu không có loại bỏ/giới hạn).

List tăng dài khiến Redis dùng thêm RAM, làm persistence/replication nặng hơn, tăng độ trễ chờ xử lý và có thể gây eviction hoặc `OOM command not allowed` tùy cấu hình `maxmemory-policy`. Chỉ dựa vào việc `LPUSH` vốn nhanh để cho phép queue vô hạn là không an toàn.

### 9.1. Giới hạn số phần tử chờ khác giới hạn tổng số job đang hoạt động

Hai List có vai trò khác nhau:

- `ready`: job chưa được worker nhận.
- `processing`: job được claim nhưng chưa ACK, vẫn tiêu tốn tài nguyên và có thể retry.

Nếu yêu cầu là “tối đa 1.000 job được nhận nhưng chưa hoàn tất”, chỉ kiểm tra `LLEN ready` là **không đủ**: còn phải tính processing và có thể cả retry/delayed/DLQ tùy định nghĩa capacity. Một bài toán capacity đầy đủ cần làm rõ **mốc tăng/giảm số slot**: khi producer được nhận, khi job ACK, khi job vào DLQ, khi job bị hủy hoặc khi job quá hạn.

Ví dụ, cho phép tối đa 1.000 job ở `ready + processing` chỉ bảo đảm giới hạn với **hai List này** nếu tất cả thao tác liên quan tuân theo cùng giao thức. Nếu đưa job sang delayed ZSet mà không tính nó, tổng số job còn cần xử lý có thể vượt 1.000.

## 10. Những cách giới hạn queue: chọn đúng loại bảo đảm

### 10.1. Cách dễ sai: LLEN rồi LPUSH tách rời

```text
Producer A: LLEN ready -> 999
Producer B: LLEN ready -> 999
Producer A: LPUSH ready job-A -> 1000
Producer B: LPUSH ready job-B -> 1001
```

Nếu hai lệnh độc lập, check rồi ghi không nguyên tử. Dùng thêm `MULTI/EXEC` không tự có điều kiện để chặn thao tác thứ hai dựa trên `LLEN` đã đọc bên ngoài transaction; có thể dùng `WATCH` hoặc Lua script kiểm tra và ghi cùng một lần thực thi.

### 10.2. Admission control nguyên tử bằng Lua

Ví dụ **chính sách từ chối khi đầy** cho queue đơn giản có hai List `ready` và `processing`:

```lua
-- KEYS[1] = ready
-- KEYS[2] = processing
-- ARGV[1] = jobId duy nhất
-- ARGV[2] = capacity tối đa của ready + processing

local capacity = tonumber(ARGV[2])
if not capacity or capacity < 1 or capacity % 1 ~= 0 then
    return redis.error_reply('invalid capacity')
end

local occupied = redis.call('LLEN', KEYS[1])
               + redis.call('LLEN', KEYS[2])
if occupied >= capacity then
    return 0   -- từ chối, không đẩy job mới
end

redis.call('LPUSH', KEYS[1], ARGV[1])
return 1       -- đã nhận job
```

Trong một Redis primary, kiểm tra độ dài và push nằm trong cùng một script nên hai producer không thể chen vào giữa và làm vượt capacity **nếu tất cả producer đều dùng giao thức này**. Redis Cluster yêu cầu `ready` và `processing` cùng slot, như các key có hash tag `{mail}`.

**Hạn chế quan trọng của mẫu tối giản:** job được đưa sang delayed retry, DLQ hay một trạng thái khác có thể không còn thuộc hai List. Nếu cần giới hạn **toàn bộ job đã nhận nhưng chưa kết thúc**, phải duy trì reservation/capacity accounting cho tất cả trạng thái bằng một giao thức nguyên tử thống nhất; chỉ cộng hai `LLEN` không đáp ứng yêu cầu rộng hơn.

Với các job có kích thước payload khác nhau, giới hạn theo **số phần tử** cũng không tương đương giới hạn theo **dung lượng byte/RAM**. Cần thêm quota payload, memory headroom và chính sách theo tenant.

### 10.3. Không dùng LPUSH + LTRIM để giữ job quan trọng

Một mẫu cache lịch sử thường thấy:

```redis
LPUSH recent:events event-new
LTRIM recent:events 0 999
```

Mẫu này chỉ giữ **1.000 phần tử mới nhất** ở đầu trái, phù hợp với dữ liệu dạng *recent activity* có thể mất lịch sử cũ. Nhưng với queue chứa job cần xử lý, `LTRIM` sẽ **xóa những job chưa được worker tiêu thụ** khi queue dài hơn giới hạn.

Vì thế:

| Nhu cầu | Chiến lược phù hợp |
|---|---|
| Cache 1.000 bản ghi gần đây, được phép bỏ bản cũ | `LPUSH` + `LTRIM`, tốt nhất gộp nguyên tử nếu cần |
| Job quan trọng không được âm thầm mất | **Reject / backpressure** khi đầy; không trim |
| Tải tăng ngắn hạn | Queue có capacity, tăng worker có kiểm soát, phát tín hiệu `429`/`503` hoặc retry-after |
| Producer có thể đợi | Hàng đợi ở tầng producer hoặc cơ chế chờ với deadline, nhưng không tạo vòng thăm dò bận |
| Tốc độ sản xuất lâu dài vượt năng lực | Giảm admission rate, tối ưu worker hoặc chuyển kiến trúc; tăng RAM chỉ trì hoãn lỗi |

### 10.4. TTL không thay thế giới hạn queue

Redis TTL cấp List key thường áp dụng **cho toàn bộ List**, không tự cho mỗi phần tử thời hạn riêng. Đặt `EXPIRE queue:ready 3600` có thể làm **tất cả job còn chờ** biến mất khi key hết hạn; đó không phải cách định hạn từng job an toàn.

Nếu cần job expiry, lưu deadline trong payload/metadata và kiểm tra trước khi thực hiện, có scheduler/reaper xử lý job quá hạn. Không nhầm thời gian tồn tại của queue key với thời hạn chấp nhận của từng công việc.

## 11. Backpressure: hệ thống phản hồi ra sao khi đầy?

Khi script admission trả `0`, producer cần quyết định theo loại công việc:

1. **Trả lỗi có thể retry:** ví dụ HTTP `429 Too Many Requests` hoặc `503 Service Unavailable` tùy ngữ nghĩa API, kèm hướng dẫn thời gian chờ lại khi có thể.
2. **Giới hạn tốc độ producer:** token bucket, semaphore, rate limit per-tenant; không cho vài tenant lớn chiếm hết capacity chung.
3. **Lưu vào nơi bền vững khác:** với sự kiện không thể mất, ghi trước vào database/outbox có transaction, sau đó dispatcher chuyển sang Redis khi có capacity.
4. **Không block request vô thời hạn:** đặt deadline; nếu client bỏ cuộc hoặc bị timeout, phải biết job đã được nhận hay chưa.
5. **Tăng công suất worker có điều kiện:** xem tài nguyên downstream, giới hạn kết nối, idempotency và chi phí thực hiện. Tăng số worker khi database đã bão hòa có thể làm sự cố nặng thêm.

**Trả thành công cho producer chỉ khi biết chắc đã nhận job theo hợp đồng.** Nếu ghi Redis thành công nhưng phản hồi về producer mất, producer có thể retry: cần nhận diện ID duy nhất/idempotency ở bước enqueue để tránh hai bản sao. Script capacity ở mục 10.2 **không tự khử trùng** nếu producer gửi cùng `jobId` hai lần. Muốn chống enqueue trùng, phải bổ sung một registry/dedup key và thời hạn rõ ràng, kiểm tra/thay đổi nguyên tử với admission.

## 12. Bền vững dữ liệu và failover: List không phải message broker bền vững mặc định

Phải tách **tính nguyên tử khi Redis đang chạy** khỏi **khả năng giữ lại dữ liệu qua sự cố**.

| Cơ chế | Hữu ích cho | Không bảo đảm một mình |
|---|---|---|
| `LMOVE`/`BLMOVE` | Chuyển một item giữa hai List không có khoảng trống pop-push | Không ACK và không tự khôi phục worker chết |
| Lua script/Redis Function | Gộp kiểm tra + update nhiều key cùng slot thành một đoạn nguyên tử | Không giao dịch với database/email; không tự rollback runtime error |
| AOF | Tăng khả năng phục hồi dữ liệu sau restart theo chính sách fsync | Không phải mọi cấu hình đều ghi từng lệnh xuống đĩa trước phản hồi |
| RDB | Snapshot để backup/khởi động lại | Có thể mất write sau snapshot gần nhất |
| Replica | Tăng khả năng phục hồi/failover, hỗ trợ đọc khi thích hợp | Replication thường bất đồng bộ, replica có thể trễ |
| Sentinel/Cluster failover | Tự động chọn primary thay thế theo cấu hình | Không mặc nhiên bảo đảm không mất write đã được client thấy thành công |
| `WAIT` (khi phù hợp) | Có thể chờ một số replica xác nhận đã nhận write | Không biến Redis thành hệ thống đồng thuận hoặc bảo đảm write được lưu bền tuyệt đối |

Nếu hàng đợi chứa tác vụ không thể mất (thanh toán, tạo đơn, thao tác pháp lý...), thường cần **transactional outbox** hoặc nguồn dữ liệu bền vững làm system of record. Redis List có thể là tầng phân phối/giảm độ trễ, trong khi database giữ bản ghi sự kiện và trạng thái xử lý để tái dựng queue sau sự cố.

### 12.1. Outbox để tránh khoảng trống database + enqueue

Ví dụ ứng dụng nhận đơn hàng: nếu commit đơn vào database rồi mới `LPUSH`, tiến trình có thể chết giữa hai bước và không có job gửi email; nếu `LPUSH` trước rồi transaction database thất bại, job trỏ tới đơn không tồn tại.

Mẫu outbox:

```text
HTTP -> DB transaction:
    INSERT orders(...)
    INSERT outbox_events(event_id, type, payload, status='NEW')
    COMMIT

Dispatcher:
    đọc outbox NEW
    enqueue jobId vào Redis theo giới hạn
    đánh dấu đã gửi / có thể thử lại theo chính sách

Worker:
    nhận job
    thực hiện side effect theo eventId + idempotency
    ACK sau thành công
```

Dispatcher cũng có thể lỗi sau khi enqueue nhưng trước lúc cập nhật outbox, nên **enqueue vẫn có thể trùng**. Outbox cần event ID duy nhất và cơ chế dedup phía queue/worker. Giá trị lớn nhất của outbox là giữ được **sự kiện đã commit** ngay cả khi Redis tạm thời không tiếp nhận.

## 13. Redis Cluster và cách đặt tên key

Trong Redis Cluster, các key thuộc **16.384 hash slot**; thao tác đa key ở cùng một script hoặc `LMOVE` phải thỏa ràng buộc cùng slot. Đối với một queue nghiệp vụ:

```text
queue:{mail}:ready
queue:{mail}:processing
queue:{mail}:leaseTokens
queue:{mail}:deadlines
queue:{mail}:attempts
queue:{mail}:dlq
```

Tất cả dùng hash tag `{mail}` để script/LMOVE thao tác đúng slot. Nhưng điều này cũng khiến **toàn bộ tải queue mail** tập trung trên **một primary**. Nếu throughput vượt công suất, cân nhắc tách queue theo partition:

```text
queue:{mail-00}:ready, queue:{mail-00}:processing, ...
queue:{mail-01}:ready, queue:{mail-01}:processing, ...
...
```

Phân job bằng một hàm hash ổn định theo tenant/entity/job ID, rồi routing worker theo partition. Mỗi partition có state và DLQ riêng, cần giám sát capacity và latency riêng.

Đánh đổi: một queue FIFO toàn cục sẽ trở thành **nhiều FIFO cục bộ**, không có thứ tự tuyệt đối xuyên partition. Các job cần tuần tự theo cùng một entity phải được đặt cùng partition và worker phải giữ đúng trình tự nghiệp vụ; nhiều worker trên một List có thể xử lý đồng thời và hoàn thành không theo thứ tự lấy.

## 14. Java: cấu trúc producer và worker an toàn hơn

Ví dụ dưới đây dùng Lettuce cho producer và ACK; API Redis cụ thể của `BLMOVE`/script có thể khác giữa các phiên bản client, vì vậy phần vòng lặp worker mô tả **logic adapter** cần triển khai theo dependency đang dùng.

### 14.1. Producer tạo ID bất biến và giới hạn capacity

```java
import io.lettuce.core.ScriptOutputType;
import io.lettuce.core.api.sync.RedisCommands;
import java.util.UUID;

class QueuePublisher {
    static final String READY = "queue:{mail}:ready";
    static final String PROCESSING = "queue:{mail}:processing";

    // LUA_ADMIT = script ở mục 10.2, lưu như resource trong ứng dụng.
    static boolean tryEnqueue(
            RedisCommands<String, String> redis,
            String luaAdmit,
            String jobId,
            int maxInflight) {
        Long result = redis.eval(
            luaAdmit,
            ScriptOutputType.INTEGER,
            new String[]{READY, PROCESSING},
            jobId,
            Integer.toString(maxInflight)
        );
        return result != null && result == 1L;
    }

    static String newJobId() {
        return UUID.randomUUID().toString();
    }
}
```

**Không dùng `UUID.randomUUID()` mỗi lần retry của cùng một job**. ID phải được tạo một lần ở ranh giới nhận yêu cầu và giữ ổn định qua retry, nếu không cơ chế dedup theo ID sẽ không hoạt động. Đối với hệ thống có nguồn sự kiện bền vững, có thể dùng event ID từ outbox làm job ID.

Ví dụ trên chỉ minh họa **admission theo số item trong hai List**. Nếu payload lưu ngoài queue, producer phải xử lý thêm thao tác ghi payload cho ID một cách không để lại tham chiếu tới payload thiếu; cân nhắc ghi payload bền vững trước khi enqueue, hoặc một script cùng slot kết hợp lưu và enqueue sau khi kiểm tra dữ liệu.

### 14.2. Vòng lặp worker và ACK (pseudocode có chủ ý)

```java
// PSEUDOCODE: QueueAdapter phải được hiện thực bằng
// BLMOVE hoặc EVAL claim+lease phù hợp với bản Lettuce/Jedis sử dụng.
while (running) {
    try {
        Claim claim = queueAdapter.claimWithLease();
        if (claim == null) {
            continue; // Không có job trong lượt chờ / poll
        }

        // Thực hiện idempotency dựa trên claim.jobId().
        // Nếu xử lý rất lâu, gia hạn lease theo claim.token().
        handler.processIdempotently(claim.jobId());

        boolean acked = queueAdapter.ackIfTokenMatches(
            claim.jobId(), claim.token());
        if (!acked) {
            log.warn("ACK không thành công hoặc lease đã đổi", claim.jobId());
            // Không tự lặp side effect: cần đối chiếu trạng thái job.
        }
    } catch (RedisConnectionException ex) {
        reconnectWithBackoff();
        // Reaper xử lý claim không rõ kết quả, không xóa processing.
    } catch (BusinessException ex) {
        recordAttemptAndScheduleRetryOrDlq(ex);
    }
}
```

Đây là **pseudocode kiến trúc**, không phải lớp Java compile trực tiếp: `Claim`, `QueueAdapter`, `RedisConnectionException`, `BusinessException`, `handler` và `reconnectWithBackoff` là các thành phần ứng dụng phải định nghĩa. Mẫu nhấn mạnh thứ tự thao tác: claim → xử lý idempotent → ACK có kiểm tra token. **Không** bắt mọi lỗi thành kết quả “không có job”.

### 14.3. Vì sao không chỉ dùng redis.brpop trong mọi trường hợp?

Redis client có thể hỗ trợ blocking list pop thuận tiện. Nếu nghiệp vụ chấp nhận at-most-once và mất một số tác vụ thì `BRPOP` có thể đủ. Với tác vụ quan trọng, vấn đề không nằm ở cách gọi API Java mà nằm ở việc **pop đã xóa item trước khi xử lý**. Muốn phục hồi, phải có processing/ACK/recovery hoặc chuyển sang công cụ phù hợp hơn.

## 15. Giám sát và vận hành queue

### 15.1. Các chỉ số nên thu thập

| Metric | Ý nghĩa | Tín hiệu cần cảnh báo |
|---|---|---|
| `LLEN ready` | Số job đang đợi | Tăng liên tục, tiệm cận admission capacity |
| `LLEN processing` | Số job đã claim chưa ACK | Tăng mà không giảm, worker crash hoặc side effect chậm |
| **Tuổi job cũ nhất** | Thời gian chờ thực tế | Vượt SLO dù LLEN thấp |
| **Job throughput** | Job nhận/ACK mỗi giây | Producer nhanh hơn consumer dài hạn |
| **Retry và DLQ count** | Mức độ lỗi xử lý | Retry loop, poison message, phụ thuộc ngoài lỗi |
| **Lease expired / reclaim rate** | Tần suất giao lại | Worker chết, timeout quá ngắn, downstream chậm |
| **ACK mismatch/token mismatch** | ACK tới muộn hoặc sai claim | Tăng cho thấy lease/reaper/race có vấn đề |
| **Redis latency/memory/replication** | Khả năng đáp ứng của hạ tầng | Spike latency, OOM, eviction, replica lag, AOF issues |
| **Rejected by capacity** | Mức backpressure | API quá tải, cần điều chỉnh admission/worker |

Không dùng `LLEN` làm thước đo duy nhất: queue có thể gần rỗng nhưng từng job mất nhiều phút, hoặc processing bị kẹt khi ready = 0.

### 15.2. Lệnh kiểm tra trong lab

```bash
redis-cli LLEN 'queue:{mail}:ready'
redis-cli LLEN 'queue:{mail}:processing'
redis-cli LRANGE 'queue:{mail}:ready' -10 -1
redis-cli LRANGE 'queue:{mail}:processing' 0 9
redis-cli INFO memory
redis-cli INFO stats
redis-cli INFO persistence
redis-cli INFO replication
redis-cli INFO clients
redis-cli SLOWLOG GET 10
```

`LRANGE` nên có **giới hạn nhỏ**, tránh dump một List khổng lồ hay lộ payload nhạy cảm. `INFO clients` và các metrics client giúp xem tình trạng blocking/connection tùy phiên bản; `SLOWLOG` chỉ đo thời gian thực thi server của lệnh, không bao gồm toàn bộ thời gian chờ trong blocking command hoặc network latency.

Nếu Redis là Cluster, phải kiểm tra các primary thực sự giữ từng partition queue. Một lần `INFO` trên một node không đại diện toàn bộ cluster.

### 15.3. Kiểm kê và đối soát định kỳ

Reaper và job metadata có thể trở nên không nhất quán do bug, migration hoặc lỗi giữa các phiên bản. Cần công việc reconciliation có kiểm soát:

- Job ở processing nhưng không có lease/deadline.
- Deadline đã hết nhưng job không còn ở processing.
- Job ID xuất hiện nhiều lần trong ready/processing.
- Job được đánh dấu done ở database nhưng vẫn nằm ở queue.
- Payload không tồn tại trong khi job ID vẫn nằm ở List.
- DLQ không có đủ thông tin replay.

Không sử dụng `LRANGE processing 0 -1` trên một List lớn trong giờ cao điểm; duyệt theo phạm vi có giới hạn, hoặc thay đổi thiết kế metadata để kiểm kê hiệu quả. Nếu phải sửa trạng thái, thao tác requeue/ACK phải có điều kiện và nguyên tử để không xóa nhầm job đang được xử lý.

## 16. Khi nào nên chuyển từ List sang Redis Streams?

Redis Streams phù hợp hơn nếu cần:

- Consumer group và trạng thái **pending** được Redis quản lý.
- Xác nhận tiêu thụ bằng `XACK` và giao lại pending bằng `XAUTOCLAIM` hoặc `XCLAIM`.
- Nhiều nhóm consumer độc lập đọc cùng một stream.
- Cơ chế truy vết thông điệp theo ID, đọc lại và quản lý retention.

| Tiêu chí | Redis List | Redis Streams |
|---|---|---|
| FIFO cơ bản, producer–worker đơn giản | Rất phù hợp | Có thể dùng, nhiều cơ chế hơn |
| Blocking receive | `BRPOP`/`BLMOVE` | `XREAD`/`XREADGROUP BLOCK` |
| ACK của consumer | Phải tự thiết kế, ví dụ `LREM` | `XACK` |
| Pending/claim timeout | Phải tự thiết kế metadata/reaper | Consumer group + pending entries/claim primitives |
| Retry, DLQ, delayed job | Phải tự thiết kế | Vẫn cần chính sách nghiệp vụ; pending/claim hỗ trợ một phần |
| Nhiều nhóm tiêu thụ độc lập | Tự nhân bản hoặc thiết kế fan-out | Consumer groups hỗ trợ |
| Retention và kích thước | `LTRIM` có thể xóa job chưa xử lý | `XTRIM`/MAXLEN cũng cần quản lý retention và pending cẩn thận |
| Idempotent side effect bên ngoài Redis | Phải tự thiết kế | **Vẫn phải tự thiết kế** |

Streams **không tự cung cấp exactly-once end-to-end**, không thay thế transaction của database và cũng không làm replication/failover của Redis trở thành mất dữ liệu bằng 0. Nhưng nếu bài toán bắt đầu đòi hỏi pending/ACK/claim có kiểm soát, việc dùng Streams thường giảm nhiều mã tự xây so với List.

## 17. Tình huống áp dụng: dịch vụ gửi email trong Java

Giả sử một ứng dụng thương mại có producer tạo email xác nhận khi đơn hàng được commit.

**Yêu cầu:** không mất sự kiện đơn hàng đã commit; giảm thiểu gửi email trùng; tối đa 10.000 job chưa hoàn tất; xử lý 100 email/giây; lỗi dịch vụ email tạm thời được retry tối đa 5 lần.

**Thiết kế tham khảo:**

1. Giao dịch tạo đơn hàng đồng thời tạo bản ghi outbox có `eventId` duy nhất trong database.
2. Dispatcher lấy các event chưa được chuyển, ghi payload tham chiếu theo ID và gọi Lua admission giới hạn số job đang hoạt động.
3. Khi queue đầy, dispatcher không mất event: giữ outbox để thử lại với backoff.
4. Worker claim theo cơ chế chuyển ready → processing có lease; với nhu cầu đơn giản có thể dùng BLMOVE + reconciliation, hoặc claim+lease nguyên tử bằng script.
5. Worker gửi email với idempotency key nếu nhà cung cấp hỗ trợ; ghi lại trạng thái ở database, rồi ACK.
6. Nếu worker chết, reaper reclaim job khi lease hết; nếu một job lỗi quá 5 lần, chuyển DLQ và phát cảnh báo.
7. Theo dõi LLEN, tuổi job, tỷ lệ hoàn thành, retry, DLQ, reconnect và replica lag; chạy diễn tập lỗi có kiểm soát.

**Điểm phải làm rõ khi triển khai:** điều kiện “tối đa 10.000 job chưa hoàn tất” phải tính cả các trạng thái retry/delayed, không chỉ ready+processing nếu job còn được giữ ở nơi khác. Chỉ số throughput 100 email/giây cũng là giả định capacity planning, cần kiểm thử theo giới hạn dịch vụ email thực tế.

## 18. Bài tập thực hành

### Bài 1 — Tái hiện mất job với BRPOP

Trên Redis lab:

```bash
redis-cli DEL lab:list:ready
redis-cli LPUSH lab:list:ready job-001
redis-cli BRPOP lab:list:ready 1
redis-cli LLEN lab:list:ready
```

Giả sử worker crash ngay sau `BRPOP`, trước khi thực hiện công việc. Hãy giải thích vì sao không thể lấy lại job từ ready. Nếu producer đã nhận thông báo “ghi thành công”, điều đó có đảm bảo worker hoàn tất không?

**Đáp án định hướng:** List đã bị pop, không có processing hoặc ACK; producer thành công chỉ xác nhận bước enqueue theo độ tin cậy cấu hình Redis.

### Bài 2 — Chuyển job vào processing

```bash
redis-cli DEL 'lab:{queue1}:ready' 'lab:{queue1}:processing'
redis-cli LPUSH 'lab:{queue1}:ready' job-001
redis-cli LPUSH 'lab:{queue1}:ready' job-002
redis-cli BLMOVE 'lab:{queue1}:ready' 'lab:{queue1}:processing' RIGHT LEFT 1
redis-cli LLEN 'lab:{queue1}:ready'
redis-cli LLEN 'lab:{queue1}:processing'
redis-cli LREM 'lab:{queue1}:processing' 1 job-001
```

**Đáp án định hướng:** sau `BLMOVE`, ready còn một job và processing có một job. `LREM` ACK job-001, processing trở về rỗng; thứ tự thao tác nhận/ACK không ngụ ý side effect đã thành công nếu ứng dụng không tuân thủ quy tắc xử lý trước, ACK sau.

### Bài 3 — Phân tích mất kết nối

Worker gọi `BLMOVE`, Redis đã chuyển job vào processing nhưng phản hồi TCP bị mất. Worker reconnect và gọi `BLMOVE` một lần nữa.

Hãy trả lời: job đầu tiên đang ở đâu? Lệnh thứ hai có thể lấy job nào? Vì sao giải pháp đúng không phải là “khi reconnect, `DEL processing` để làm sạch”? Cần thành phần nào để tìm và giao lại job đầu tiên?

**Đáp án định hướng:** job đầu tiên ở processing theo giả định; lệnh mới có thể nhận job khác. Reaper/reconciliation phải xử lý job đã bị bỏ lại. Xóa processing có thể làm mất toàn bộ job chưa ACK.

### Bài 4 — Tự xây giới hạn 3 job

Hãy hiện thực Lua admission theo mục 10.2 với `capacity=3`. Chạy nhiều producer đồng thời, kiểm tra tổng `LLEN ready + LLEN processing` không vượt 3 **khi không có luồng nào bypass script**. Giải thích tại sao `LLEN` riêng rồi `LPUSH` riêng có thể vượt giới hạn.

Sau đó thêm trạng thái `delayed` và đề xuất cách thay đổi accounting để giới hạn 3 job **chưa hoàn thành** thực sự. Nêu rõ lúc nào một job chiếm slot và lúc nào slot được trả về.

### Bài 5 — Retry, dedup và lease hết hạn

Một job `charge-42` được worker A nhận. A gọi payment API thành công, nhưng mất kết nối trước ACK. Lease hết hạn, reaper giao job cho worker B.

Thiết kế cách:

- Worker B phát hiện đã thu tiền thành công bằng idempotency key/trạng thái giao dịch.
- Worker A không ACK nhầm lần claim mới của B.
- Job được ACK sau khi trạng thái nghiệp vụ đã rõ.
- Retry có giới hạn và DLQ không dẫn tới thu tiền thêm lần nữa.

**Đáp án định hướng:** dùng job ID + token claim riêng, ACK có điều kiện và idempotency ở payment provider/database; lease đơn thuần không đủ bảo vệ side effect.

### Bài 6 — So sánh List và Streams

Với 10 worker, 3 nhóm xử lý độc lập, retry có timeout và yêu cầu quan sát pending per-consumer, chọn List hay Streams? Nêu chi phí code tự xây nếu dùng List, cơ chế sẵn có của Streams và các giới hạn vẫn phải giải quyết ở tầng nghiệp vụ.

## 19. Câu hỏi tự kiểm tra

1. Với producer `LPUSH` và worker `BRPOP`, thứ tự FIFO hình thành ở hai đầu nào?
2. Điều gì xảy ra nếu worker crash ngay sau `BRPOP` nhưng trước khi gửi email?
3. Vì sao `BLMOVE ready processing RIGHT LEFT` an toàn hơn việc gọi `RPOP ready` rồi `LPUSH processing`?
4. `BLMOVE` có tự tạo lease hoặc ACK không?
5. `LREM processing 1 jobId` mang ý nghĩa gì? Tại sao jobId phải duy nhất?
6. Khi phản hồi của `BLMOVE` bị mất, worker có chắc lệnh chưa thực thi không?
7. Điểm yếu của quy trình `BLMOVE` rồi `HSET lease` bằng hai lệnh riêng là gì?
8. Vì sao một script claim dùng `LMOVE` và thêm lease nguyên tử phải polling thay vì blocking bên trong script?
9. Tại sao token claim phải được kiểm tra khi ACK hoặc reclaim?
10. Tại sao lease expiry và retry vẫn có thể dẫn tới email/payment bị thực hiện hai lần?
11. `LLEN` rồi `LPUSH` riêng lẻ có giữ được giới hạn queue trong môi trường nhiều producer không?
12. Vì sao `LPUSH` + `LTRIM` không phù hợp với job không được mất?
13. Giới hạn ready + processing có đủ khi delayed retry chứa nhiều job không?
14. TTL của List key có phải TTL từng job không?
15. Vì sao một write Redis được ACK chưa chắc còn sau primary failover?
16. Outbox giải quyết khoảng trống nào giữa database transaction và enqueue?
17. Redis Cluster cần hash tag như thế nào cho `LMOVE` và script nhiều key?
18. Khi nào Redis Streams có lợi thế so với tự xây recovery bằng List?

## 20. Tổng kết và checklist trước khi đưa vào production

| Câu hỏi bắt buộc | Điều phải có |
|---|---|
| **Nhận job có làm mất job ngay không?** | Biết `BRPOP` là destructive; nếu cần recovery thì ready → processing |
| **Worker chết thì ai giao lại?** | Lease/timeout, reaper, reconciliation và giám sát job mắc kẹt |
| **Khi nào ACK?** | Sau khi side effect đã được xác nhận, ACK theo job ID và claim token khi có lease |
| **Xử lý trùng có gây hại không?** | Idempotency/deduplication tại hệ thống đích, không chỉ tại Redis |
| **Queue đầy thì sao?** | Atomic admission, backpressure, chính sách từ chối hoặc outbox bền vững |
| **Retry vô hạn được không?** | Backoff, giới hạn attempt, DLQ, alert và replay có kiểm soát |
| **Redis mất dữ liệu thì sao?** | AOF/RDB, replication/failover, RPO/RTO và nguồn dữ liệu bền vững khi cần |
| **Có chạy Cluster không?** | Các key của atomic move/script phải cùng slot; partition queue theo throughput |
| **Có quan sát đủ không?** | Ready, processing, oldest age, claim/ACK, timeout, retry, DLQ, CPU/memory và rejected jobs |
| **Có cần Streams thay List không?** | Cân nhắc khi pending/ACK/claim/multi-consumer trở thành yêu cầu trọng tâm |

**Thông điệp quan trọng nhất:** Redis List là primitive hàng đợi đơn giản và hiệu quả, **không phải hệ thống đảm bảo hoàn tất tác vụ chỉ bằng một lệnh blocking pop**. Để chống mất việc, cần lưu trạng thái processing; để khôi phục, cần lease/reaper; để tránh tác động trùng, cần idempotency; để chống quá tải, cần admission/backpressure nguyên tử. Những thành phần đó phải được xem xét cùng persistence, replication, Cluster và giới hạn của ứng dụng Java.

### Tài liệu Redis chính thức

- [LPUSH](https://redis.io/docs/latest/commands/lpush/), [RPOP](https://redis.io/docs/latest/commands/rpop/) và [BRPOP](https://redis.io/docs/latest/commands/brpop/) — nền tảng List queue.
- [LMOVE](https://redis.io/docs/latest/commands/lmove/) và [BLMOVE](https://redis.io/docs/latest/commands/blmove/) — chuyển item nguyên tử, blocking move.
- [BRPOPLPUSH](https://redis.io/docs/latest/commands/brpoplpush/) — lệnh cũ và hướng thay thế.
- [LREM](https://redis.io/docs/latest/commands/lrem/), [LLEN](https://redis.io/docs/latest/commands/llen/) và [LTRIM](https://redis.io/docs/latest/commands/ltrim/) — ACK tự xây, quan sát và giới hạn.
- [Redis Lists](https://redis.io/docs/latest/develop/data-types/lists/) — đặc điểm dữ liệu và cách dùng List.
- [Redis transactions](https://redis.io/docs/latest/develop/using-commands/transactions/) và [Redis programmability](https://redis.io/docs/latest/develop/programmability/) — tính nguyên tử và script.
- [Redis Streams](https://redis.io/docs/latest/develop/data-types/streams/), [XACK](https://redis.io/docs/latest/commands/xack/) và [XAUTOCLAIM](https://redis.io/docs/latest/commands/xautoclaim/) — cân nhắc thay thế khi cần pending/ACK/claim.
