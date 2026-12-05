# Gộp lệnh bằng pipelining và nhận diện giới hạn nguyên tử

> **Chương:** Redis cho cache  
> **Module:** `DATA_CACHING`

## 1. Vì sao gộp lệnh giúp nhanh hơn nhưng không làm nhiều lệnh thành một thao tác?

Một service cần làm nóng 2.000 bản ghi sản phẩm vào Redis trước chiến dịch bán hàng. Cách ngây thơ là tuần tự thực hiện:

```text
SET cache:product:P1 ... EX 120 → chờ phản hồi OK
SET cache:product:P2 ... EX 120 → chờ phản hồi OK
...
SET cache:product:P2000 ... EX 120 → chờ phản hồi OK
```

Nếu mỗi lượt gửi–nhận qua mạng mất khoảng 1 ms, chỉ riêng việc **chờ từng lượt round trip** có thể tạo khoảng 2.000 ms cho 2.000 thao tác, chưa tính thời gian Redis thực thi, serialization, truyền payload và queueing. Khi dùng **Redis pipelining**, client gửi nhiều lệnh liên tiếp mà **không chờ phản hồi của từng lệnh trước khi gửi lệnh kế tiếp**, sau đó nhận đủ các kết quả. Vì vậy có thể tiết kiệm phần lớn thời gian chờ network RTT của chuỗi lệnh.

Nhưng một đồng nghiệp đề xuất:

```redis
GET cache:stock:P42
SET cache:stock:P42 9
```

và nói: “Cho hai lệnh này vào pipeline thì không thread nào có thể xen vào giữa”. **Đây là kết luận sai.** Pipeline chỉ là cách **gửi/nhận lệnh hiệu quả**, không tự tạo tính nguyên tử cho nhiều lệnh. Redis có thể xử lý thao tác của client khác xen giữa các lệnh trong pipeline; ngoài ra lỗi một lệnh, đứt kết nối hoặc failover có thể tạo **kết quả thực hiện một phần**.

Bài học này phân biệt ba mục tiêu rất khác nhau:

1. **Giảm chi phí round trip:** dùng pipelining.
2. **Bảo đảm một thay đổi được áp dụng nguyên tử:** ưu tiên một lệnh Redis có semantics phù hợp, hoặc dùng transaction/script khi cần.
3. **Bảo đảm dữ liệu nghiệp vụ đúng qua DB–Redis–nhiều JVM:** cần giao thức consistency, version, invalidation và fallback của ứng dụng; pipelining **không giải quyết**.

Trong module **DATA_CACHING**, mục tiêu là giảm độ trễ và tải nguồn mà vẫn kiểm soát tính đúng đắn, độ mới và dung lượng. Các kỹ thuật cache key, TTL, eviction, invalidation, chống cache stampede, cache phân tán và tích hợp **Caffeine, Redis, Spring Cache** phải được thiết kế cùng những giới hạn đó.

### Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích Redis pipeline ở mức request, response và round trip.
- Ước lượng lợi ích của batch size nhưng nhận biết độ trễ, memory và backpressure.
- Phân biệt **pipelining**, **lệnh đơn nguyên tử**, **`MULTI/EXEC`**, **`WATCH`**, **Lua script**, và bulk commands như `MGET`/`MSET`.
- Nhận diện race của chuỗi `GET → SET`, `SET → EXPIRE`, và lệnh xóa lock.
- Triển khai pipelining bằng Spring Data Redis hoặc client async theo API thực tế.
- Phân tích Redis Cluster, hash slots, cross-slot và thứ tự khi chia pipeline qua nhiều node.
- Xử lý các kết quả một phần, timeout không chắc đã thực thi, retry và idempotency.
- Đo p95/p99, origin QPS, memory, Redis CPU/network và tính đúng đắn khi tối ưu cache.

## 2. Pipelining thực sự là gì?

Redis dùng giao thức request–response. Trong cách gọi đồng bộ tuần tự, client thường:

```text
Client                         Redis
  | -- SET A ... -------------> |
  | <------------------ OK ---- |
  | -- SET B ... -------------> |
  | <------------------ OK ---- |
  | -- GET C -----------------> |
  | <---------------- value --- |
```

Với pipeline:

```text
Client                         Redis
  | -- SET A ... -------------> |
  | -- SET B ... -------------> |
  | -- GET C -----------------> |
  | <------------------ OK ---- |
  | <------------------ OK ---- |
  | <---------------- value --- |
```

Client có thể gửi nhiều lệnh khi chưa nhận xong phản hồi trước đó; Redis thực thi và trả **mỗi lệnh một kết quả** theo thứ tự tương ứng trên cùng connection. Không phải ba lệnh trở thành một lệnh Redis duy nhất.

### 2.1. Điều pipeline **có** và **không có**

| Thuộc tính | Khi pipelining |
| --- | --- |
| Giảm lượt phải chờ network RTT trên client | **Có**, khi nhiều lệnh được gửi mà không chờ từng kết quả |
| Vẫn phải thực thi từng lệnh Redis | **Có** |
| Vẫn có kết quả / lỗi cho từng lệnh | **Có**, client phải kiểm tra |
| Duy trì thứ tự gửi/nhận trên **một connection** | Có, theo ngữ nghĩa giao thức; không suy ra thứ tự toàn cụm |
| Gộp tất cả lệnh thành một thao tác nguyên tử | **Không** |
| Ngăn thao tác của client khác xen giữa các lệnh | **Không được bảo đảm** |
| Tự rollback cả batch khi một lệnh lỗi | **Không** |
| Tự bảo đảm mọi lệnh thành công khi connection timeout | **Không** |
| Tự san tải các lệnh cross-slot ở Redis Cluster | Tùy **cluster-aware client** và topology |
| Tự giảm chi phí CPU mỗi lệnh xuống 0 | **Không** |

Đặc biệt, câu nói “Redis xử lý các lệnh theo thứ tự trên một connection” **không đồng nghĩa** “các lệnh của connection đó không thể bị lệnh từ connection khác xen vào”. Thứ tự cục bộ không tạo ra một vùng cô lập giao dịch.

### 2.2. Pipelining khác chạy đồng thời nhiều connection

Một pipeline có thể vận hành trên **một connection** và giảm khoảng chờ giữa các command. Bắn 1.000 request đồng thời qua 1.000 connection là mô hình khác, có thể gây:

- Tăng chi phí tạo socket, TLS handshake, file descriptors.
- Tăng memory cho input/output buffers và áp lực connection pool.
- Tăng contention ở client lẫn Redis.
- Làm Redis đạt giới hạn CPU, bandwidth hoặc network queue.

**Không đánh đồng “số lệnh in-flight cao” với “pipeline tối ưu”.** Cần khống chế số kết quả đang chờ, số connection và batch size.

## 3. Tính lợi ích RTT bằng một mô hình đơn giản

Gọi:

- `N`: tổng số Redis commands cần thực hiện.
- `R`: round-trip time trung bình đến Redis.
- `c`: chi phí xử lý trung bình của một command tại server, gồm phần encode/transfer liên quan trong mô hình đơn giản.
- `B`: số command trong mỗi batch pipeline.

Với **gọi đồng bộ tuần tự**:

```text
T_sequential ≈ N × R + N × c
```

Với **pipelining theo batch**, nếu giả định truyền đủ nhanh, request/response không bị nghẽn và mỗi batch phải đợi phản hồi trước khi gửi batch kế tiếp:

```text
T_pipeline ≈ ceil(N / B) × R + N × c + overhead_batch
```

Đây chỉ là **mô hình lý tưởng hóa**, không phải độ trễ Redis được bảo đảm. Phụ thuộc payload, TCP buffers, TLS, CPU, cluster routing, deserialization, slow commands, event loop và server load, phần chi phí không nhất thiết cộng tuyến tính đúng như công thức.

### 3.1. Ví dụ 2.000 lệnh và RTT 1 ms

Giả sử `N=2.000`, `R=1 ms`, server command time đã được tạm bỏ qua để **chỉ so chi phí RTT**:

| Batch size `B` | Số batch | Chờ RTT xấp xỉ | Nhận xét |
| --- | ---: | ---: | --- |
| 1 | 2.000 | 2.000 ms | Chờ phản hồi mỗi command |
| 10 | 200 | 200 ms | Cải thiện lớn, batch nhỏ |
| 50 | 40 | 40 ms | Thường đủ để giảm nhiều RTT |
| 200 | 10 | 10 ms | Ít batch hơn; nhiều reply in-flight hơn |
| 2.000 | 1 | 1 ms | Không đồng nghĩa batch luôn nhanh nhất ngoài đời |

Không kết luận “2.000 command chạy hết trong 1 ms”: Redis vẫn phải **thực thi 2.000 lệnh**, chuyển dữ liệu, tạo phản hồi và có thể bị giới hạn bởi network/server CPU. Khi `B` lớn, phần RTT không còn chi phối; chi phí bộ nhớ, queueing và serialization có thể tăng.

### 3.2. Vì sao một pipeline quá lớn có thể chậm hơn?

- Client giữ nhiều câu lệnh và response objects trong RAM.
- Redis cần giữ **output buffer** cho các phản hồi chưa được client đọc; client đọc chậm có thể gây áp lực bộ nhớ.
- Một batch hàng chục MB có thể chiếm đường truyền, làm tăng p99 cho các request khác.
- Server phải xử lý lệnh dù client không thể nhận kết quả đủ nhanh.
- Khi timeout giữa batch, việc xác định command nào đã chạy khó hơn.
- Redis Cluster có thể chia batch cho nhiều node, làm vấn đề ordering và kết quả phức tạp hơn.

Do đó nên đo theo **số lệnh và tổng bytes per batch**, không có một batch size “chuẩn 1.000” cho mọi workload.

## 4. Pipeline không nguyên tử: ví dụ đếm tồn kho sai

Giả sử `cache:stock:P42 = 10` và hai request muốn trừ mỗi request một đơn vị. Mỗi request thực hiện hai lệnh:

```redis
GET cache:stock:P42
SET cache:stock:P42 9
```

Giả sử client A và B đều đọc giá trị 10 trước khi cập nhật:

```mermaid
sequenceDiagram
    participant A as Client A
    participant R as Redis
    participant B as Client B
    A->>R: GET stock → 10
    B->>R: GET stock → 10
    A->>R: SET stock 9
    B->>R: SET stock 9
    Note over R: Kết quả 9 thay vì 8
```

Đưa `GET` và `SET` vào pipeline **không sửa được race**; hơn nữa client thường chỉ biết kết quả `GET` sau khi nhận reply, nên giá trị ghi dựa vào kết quả GET còn đòi một pha giao tiếp khác.

**Nếu thao tác chỉ là tăng/giảm bộ đếm không kèm điều kiện nghiệp vụ**, Redis có lệnh đơn:

```redis
DECR cache:stock:P42
INCR cache:views:P42
INCRBY cache:views:P42 10
```

Mỗi `DECR`/`INCR`/`INCRBY` được áp dụng **nguyên tử ở cấp một lệnh Redis trên node sở hữu key**, tránh lost update do tự `GET → SET`.

**Cảnh báo nghiệp vụ:** đếm tồn kho đơn giản ở Redis không tự bảo đảm tính đúng đắn của đặt hàng trong database, không ngăn giá trị âm và không bảo đảm durability sau failover. Đừng dùng chỉ vì `DECR` nguyên tử để thay transaction nguồn khi cần xác nhận thanh toán/tồn kho.

### 4.1. Một ví dụ khác: xóa rồi ghi

```redis
DEL cache:product:P42
SET cache:product:P42 "{\"version\":8}"
```

Trong pipeline, lệnh `DEL` và `SET` **không tạo một cập nhật không thể bị quan sát giữa chừng**; client khác có thể đọc được trạng thái key thiếu giữa hai lệnh. Nếu muốn thay value, thường chỉ cần một `SET` phù hợp với TTL/version policy. Nếu cần kiểm tra version và thay đổi có điều kiện, dùng script/transaction có kiểm tra.

**Nguyên tắc:** khi phát hiện một batch có yêu cầu “không client nào thấy trạng thái trung gian”, đó là **bài toán atomicity**, không còn chỉ là latency optimization.

## 5. Một lệnh đơn thường an toàn hơn hai lệnh pipeline

### 5.1. Đặt value và TTL: tránh `SET` rồi `EXPIRE`

Cách dễ tạo key không TTL:

```redis
SET cache:product:P42 "v8"
EXPIRE cache:product:P42 120
```

Nếu connection lỗi hoặc client crash **sau SET nhưng trước EXPIRE**, key có thể tồn tại **không có hạn hết hạn**, chiếm bộ nhớ và tiếp tục trả dữ liệu cũ quá lâu. Pipelining **không** bảo đảm cả hai lệnh cùng chạy.

Nếu muốn ghi một value với TTL trong cùng thao tác:

```redis
SET cache:product:P42 "v8" EX 120
```

Đây là **một lệnh Redis**: thao tác đặt value và expiration được thực hiện nguyên tử trong phạm vi lệnh. Với API hỗ trợ, có thể dùng `SETEX` để đặt value với TTL, nhưng `SET ... EX` giúp thể hiện rõ các option liên quan.

**Lưu ý:** một `SET` không đi kèm expiry thông thường có thể loại bỏ TTL trước đó; khi muốn bảo toàn TTL cần policy và option thích hợp như `KEEPTTL`. Không mặc định ghi đè giữ nguyên TTL.

### 5.2. Khóa có lease: không dùng `SETNX` rồi `EXPIRE`

Cách rủi ro:

```redis
SETNX lock:product:P42 "owner-A"
EXPIRE lock:product:P42 10
```

Client có thể crash sau `SETNX` và trước `EXPIRE`, để lại lock không có TTL. Cũng không nên gọi `EXPIRE` nếu `SETNX` không giành được lock vì có thể kéo dài lock của người khác.

Một lệnh đúng hơn cho **bước giành lock**:

```redis
SET lock:product:P42 "owner-A-unique-token" NX PX 10000
```

`NX` chỉ cho phép đặt khi key chưa tồn tại; `PX` đặt thời hạn tính bằng millisecond. Giữ **token khác nhau cho mỗi lần giành quyền**, không chỉ tên service.

Nhưng **SET NX PX không tạo “distributed lock an toàn trong mọi tình huống”**. Lease có thể hết khi worker cũ còn chạy; worker cũ có thể ghi muộn vào DB/cache. Nếu tài nguyên đích cần chặn ghi muộn, cần version/fencing hoặc điều kiện kiểm tra nguyên tử phù hợp.

### 5.3. Giải phóng lock: tránh `GET` rồi `DEL`

```text
Client A GET lock → nhận owner-A
Lease hết, client B giành lock owner-B
Client A DEL lock → xóa nhầm lock B
```

Chuyển `GET + DEL` thành pipeline không chữa race. Dùng kiểm tra token và xóa **trong cùng thao tác nguyên tử** (ví dụ Lua script/Redis Functions hoặc lệnh tương đương được môi trường hỗ trợ), với caveat rằng release atomic **không giải quyết ghi muộn sau lease**.

## 6. Phân biệt pipeline, bulk command, transaction và Lua

| Kỹ thuật | Mục đích chính | Atomic đối với nhiều bước? | Ví dụ |
| --- | --- | --- | --- |
| **Pipelining** | Giảm RTT khi có nhiều command | **Không** | Gửi 100 `SET EX` liên tiếp |
| **Một lệnh đơn** | Một thao tác Redis, thực thi nguyên tử tại node | **Có trong phạm vi semantics lệnh** | `INCR`, `SET ... NX EX`, `MSET` |
| **`MGET`/`MSET`** | Xử lý nhiều key bằng **một command** | Tính nguyên tử cấp lệnh trên một node/slot phù hợp | `MGET k1 k2` |
| **`MULTI/EXEC`** | Nhóm lệnh chạy liên tục không bị lệnh client khác xen vào trong lúc EXEC | **Có về isolation lúc thực thi**, **không có rollback kiểu SQL** | `MULTI; SET a 1; INCR b; EXEC` |
| **`WATCH` + `MULTI/EXEC`** | Optimistic concurrency control trên key quan sát | Kiểm tra thay đổi để từ chối transaction có xung đột | Watch version rồi cập nhật |
| **Lua `EVAL` / Redis Functions** | Logic đọc–kiểm tra–ghi trên server trong một lần thực thi | **Nguyên tử về quan sát** trong phạm vi Redis server; lỗi script không mặc định rollback write đã chạy | Compare-and-set theo version |
| **DB transaction** | Tính nhất quán nghiệp vụ trong DB | Theo bảo đảm của DB, không tự bao gồm Redis | Commit đơn hàng + outbox |

**Chữ “atomic” không có cùng phạm vi ở mọi lớp.** Redis script có thể đảm bảo nhiều bước không bị lệnh Redis khác xen vào trên server, nhưng không tự bảo đảm **transaction chung với PostgreSQL**, không biến replica bất đồng bộ thành đồng bộ, và không làm mọi thao tác nhiều shard thành một giao dịch xuyên cụm.

### 6.1. `MGET` có thay mọi pipeline `GET` được không?

Trên một Redis server, `MGET k1 k2 k3` đọc nhiều key trong **một lệnh**:

```redis
MGET cache:product:P42 cache:product:P43 cache:product:P44
```

Nó có thể tiết kiệm overhead so với nhiều `GET` pipelined, và được thực thi như một command trên server. Tuy nhiên:

- Không cùng key type/schema ⇒ phải giải mã/kiểm tra riêng từng item.
- Với **Redis Cluster**, nhiều key khác hash slot có thể bị `CROSSSLOT` nếu thực hiện trực tiếp lệnh multi-key. Một số thư viện hỗ trợ tách theo node/slot ở cấp client; **không mặc định một `MGET` bất kỳ có thể chạy xuyên slot như một lệnh nguyên tử**.
- Một `MGET` Redis không chứng minh các key cùng thuộc một snapshot giao dịch ở DB.
- Dữ liệu lớn tạo phản hồi lớn; cần tính bytes và memory thay vì chỉ đếm số lệnh.

Với Redis Cluster, cân nhắc grouping theo slot, thiết kế hash tags nếu thực sự cần multi-key cùng slot và đánh đổi nguy cơ tạo hot slot.

## 7. `MULTI/EXEC`: gom các lệnh để thực thi liên tục, không phải rollback DB

Khi cần một nhóm lệnh Redis được thực thi **không bị command từ connection khác xen vào giữa nhóm trong lúc EXEC**, dùng transaction Redis. Ví dụ dưới đây giả định **một Redis server độc lập**; nếu dùng Redis Cluster, các key cùng transaction phải thuộc **cùng hash slot**:

```redis
MULTI
SET cache:product:P42 "v8" EX 120
INCR metrics:product-updates
EXEC
```

Redis queue các lệnh giữa `MULTI` và `EXEC`, rồi thực thi nhóm khi gặp `EXEC`. Một client khác không thấy từng lệnh xen vào **giữa quá trình thực thi nhóm trong EXEC** trên cùng Redis server.

Nhưng cần phân biệt:

- Redis transaction **không giống SQL transaction với rollback tổng quát**. Một số lỗi cú pháp/queueing có thể khiến transaction bị hủy trước EXEC; **lỗi khi thực thi** của một command không tự rollback các command khác đã thực thi.
- Result của `EXEC` là các reply theo từng lệnh; **phải kiểm tra lỗi bên trong**, không chỉ nhìn connection không timeout.
- `MULTI/EXEC` không tự có `SELECT ... FOR UPDATE`, không tự quản consistency với database nghiệp vụ.
- `MULTI/EXEC` không làm transaction cross-slot hoạt động trên Redis Cluster; các key phải thỏa yêu cầu cùng slot hoặc giới hạn client/provider.
- Nếu client mất kết nối trước khi biết kết quả EXEC, có thể **không biết transaction đã được server thực hiện hay chưa**; retry cần idempotency.

### 7.1. So sánh trực quan với pipeline

```mermaid
sequenceDiagram
    participant A as Client A
    participant R as Redis
    participant B as Client B
    Note over A,R: Pipeline bình thường không có vùng atomic chung
    A->>R: SET k1 v1
    B->>R: GET k2
    A->>R: SET k2 v2
    Note over R: Client B có thể thấy trạng thái trung gian
```

```mermaid
sequenceDiagram
    participant A as Client A
    participant R as Redis
    participant B as Client B
    A->>R: MULTI
    A->>R: SET k1 v1 (queued)
    A->>R: SET k2 v2 (queued)
    A->>R: EXEC
    Note over R: Hai lệnh của A chạy liên tục khi EXEC
    B->>R: GET k2 (chỉ chạy trước hoặc sau nhóm EXEC)
```

**Pipelining và transaction có thể cùng được dùng**: client có thể pipeline các lệnh điều khiển/queue trong một transaction để giảm RTT, nhưng chính `MULTI/EXEC` mới tạo semantics transaction, không phải cách gửi chúng.

### 7.2. Vì sao vẫn ưu tiên một lệnh nếu đủ?

Nếu chỉ muốn ghi value với TTL, `SET k v EX 120` ngắn gọn và có semantics chính xác hơn `MULTI; SET k v; EXPIRE k 120; EXEC`. Mỗi cơ chế thêm vào làm tăng độ phức tạp về lỗi, reply và cluster routing.

## 8. `WATCH`: đọc rồi cập nhật có điều kiện khi dữ liệu chưa đổi

Trường hợp **read–modify–write** phụ thuộc giá trị cũ nhưng không có lệnh đơn phù hợp, Redis hỗ trợ optimistic concurrency với `WATCH`.

Ví dụ một counter điều kiện **không được vượt 100** trên một Redis server:

```text
WATCH counter
old = GET counter
if old < 100:
    MULTI
    SET counter (old + 1)
    EXEC
else:
    UNWATCH
```

Đây là **giả mã client flow**, không phải script đầy đủ để dán nguyên văn vào Redis CLI (vì `old + 1` được tính tại client).

Nếu key `counter` bị thay đổi giữa `WATCH` và `EXEC`, `EXEC` có thể trả kết quả cho biết transaction **bị hủy do xung đột**; client phải xử lý/retry với số lần giới hạn.

### 8.1. Các lưu ý quan trọng

- `WATCH` gắn với **connection**; đừng dùng connection pool rồi chuyển bước `WATCH` và `EXEC` sang hai connection khác nhau.
- Không giữ một connection đang watch trong khi chờ thao tác mạng chậm hoặc business workflow kéo dài.
- Không retry vô hạn dưới contention cao; có deadline/backoff phù hợp.
- Trên Redis Cluster, key trong transaction phải thỏa quy tắc cùng slot; không giả định WATCH xuyên cluster phân tán.
- Một transaction Redis thành công không đảm bảo bản cache có **sourceVersion mới nhất** nếu nguồn là DB khác đang thay đổi đồng thời.

**Pipelining của `WATCH + GET` không tự giải quyết** logic cần dùng giá trị GET trước khi tính lệnh ghi. Cần phân pha đúng: gửi watch/read, nhận kết quả, rồi gửi transaction hoặc đặt logic lên server.

## 9. Lua `EVAL`: check-and-set nguyên tử trong một script

Khi các lệnh Redis cần **đọc–kiểm tra–ghi** dưới một điều kiện, Lua script có thể thực hiện trong một lần gọi server. Ví dụ cache value lưu dưới dạng hash, cần từ chối bản có version cũ:

```lua
-- KEYS[1] = cache key (một Redis Hash)
-- ARGV[1] = incoming version (số nguyên tăng đơn điệu)
-- ARGV[2] = serialized payload
-- ARGV[3] = TTL seconds (số nguyên dương)

local existing = redis.call('HGET', KEYS[1], 'version')
local incoming = tonumber(ARGV[1])
local ttl = tonumber(ARGV[3])

if not incoming or not ttl or ttl <= 0 then
    return redis.error_reply('invalid version/ttl')
end
if existing and tonumber(existing) >= incoming then
    return 0 -- ghi cũ hoặc lặp version bị từ chối
end

redis.call('HSET', KEYS[1],
    'version', ARGV[1],
    'payload', ARGV[2])
redis.call('EXPIRE', KEYS[1], ttl)
return 1
```

Gọi (chỉ minh họa, có thể dùng `EVALSHA`/Redis Functions khi triển khai):

```text
EVAL <script-text> 1 cache:{tenantA:P42}:record 8 <payload> 120
```

Ở đây script sử dụng **một key** nên không có rủi ro cross-slot nhiều key trong ví dụ. Hành vi check version, `HSET`, `EXPIRE` được thực thi liên tục trong cùng script, không bị Redis command khác xen vào giữa.

**Các điều kiện cần đọc kỹ:**

- Phải bảo đảm incoming version **thật sự đơn điệu và so sánh được** (không tái sử dụng sau delete/recreate). Nếu key hết TTL và mất high-water version, bản cũ có thể được chấp nhận trở lại.
- Nếu cần chống resurrect sau DELETE, phải có tombstone/high-water mark được duy trì đúng tuổi hoặc kiểm tra nguồn; **script trên một key không tự giải quyết**.
- Script đang giả định Redis key có kiểu Hash. Nếu key hiện là String và `HGET` báo `WRONGTYPE`, script thất bại. Cần chuẩn hóa schema/migration.
- Redis script chặn các command khác trên server trong thời gian chạy; script dài/blocking có thể làm p99 toàn node xấu. Tránh loop lớn, network call hoặc tính toán nặng trong Lua.
- Redis script **không cung cấp rollback toàn bộ khi script đã ghi rồi gặp lỗi runtime ở bước sau**. Kiểm tra type/argument trước khi ghi và thiết kế khả năng khôi phục.
- Nguyên tử chỉ trong Redis server/shard; không phải DB transaction đa hệ thống.

### 9.1. Pipelining nhiều script có tạo giao dịch lớn không?

Không. Nếu client pipeline 100 lệnh `EVAL`, **mỗi script có tính nguyên tử riêng**, nhưng **cả nhóm 100 script không phải một transaction**. Một client khác có thể quan sát trạng thái giữa hai script.

Khi cần nguyên tử qua nhiều key, thiết kế tập key cùng slot và cân nhắc script/transaction **nhỏ**. Nếu key thuộc nhiều shards, cần xem lại ranh giới dữ liệu hoặc dùng giao thức cấp ứng dụng; không thể biến một pipeline cross-shard thành atomic bằng cách “bọc Lua” mà không thay đổi thiết kế.

## 10. Spring Data Redis: dùng `executePipelined` đúng cách

Spring Data Redis hỗ trợ pipeline qua `RedisTemplate`/`StringRedisTemplate`. Với dữ liệu chuỗi, một ví dụ Java tối giản:

```java
import java.nio.charset.StandardCharsets;
import java.util.List;
import java.util.Map;
import org.springframework.data.redis.core.RedisCallback;
import org.springframework.data.redis.core.StringRedisTemplate;

public final class ProductCacheWarmer {
    private final StringRedisTemplate redis;

    public ProductCacheWarmer(StringRedisTemplate redis) {
        this.redis = redis;
    }

    public List<Object> warmBatch(Map<String, String> values) {
        return redis.executePipelined((RedisCallback<Object>) connection -> {
            for (var entry : values.entrySet()) {
                byte[] key = ("cache:product:" + entry.getKey())
                    .getBytes(StandardCharsets.UTF_8);
                byte[] value = entry.getValue()
                    .getBytes(StandardCharsets.UTF_8);

                // Một command đặt cả value + TTL.
                connection.stringCommands().setEx(key, 120L, value);
            }
            return null; // Callback pipeline phải trả null.
        });
    }
}
```

Trong ví dụ, `values` là snapshot đã qua chuẩn hóa/serialization; mọi value đã có scope tenant/version phù hợp trước khi gọi. `120L` là TTL minh họa. Từng `setEx` là **một lệnh có TTL nguyên tử**, nhưng các lần `setEx` **không nguyên tử với nhau**.

### 10.1. Ba điểm cần kiểm tra khi dùng Spring Data Redis

1. **Callback:** `executePipelined` thu thập replies sau khi callback hoàn tất; code trong callback không được dựa vào kết quả đã trả ngay của từng Redis command. Callback cần trả `null` theo hợp đồng API.
2. **Kết quả:** phương thức trả `List<Object>` các replies đã được chuyển đổi theo serialization/result handling của template/provider. Thường có thể tương ứng với từng command, nhưng phải xử lý lỗi và xác minh trong integration test, không suy “không throw = mọi item được ghi đúng” nếu gặp retry/timeout.
3. **Serialization:** ví dụ dùng `StringRedisTemplate` nên mã hóa UTF-8 cho key/value. Nếu dùng `RedisTemplate<K,V>` với JSON/JDK serializer khác, phải dùng serializer phù hợp cho cả ghi và đọc; không trộn bytes khiến `@Cacheable` hoặc service khác giải mã sai.

Với `Map` không có iteration order đảm bảo, thứ tự command gửi phản ánh thứ tự duyệt entry của map ở thời điểm gọi. Nếu cần đối chiếu reply với từng item, hãy chuyển input thành **danh sách có thứ tự xác định** hoặc cấu trúc mapping và giữ index tương ứng; đừng gán reply thứ 3 cho một ID ngẫu nhiên.

### 10.2. Vì sao không gọi Redis qua `@Cacheable` rồi mong tự pipeline?

`@Cacheable` của Spring Cache mô tả cách lấy/lưu một kết quả phương thức theo `CacheManager`, **không tự biến các lần gọi method độc lập thành một pipeline Redis**. Nếu ứng dụng gọi:

```java
for (String id : ids) {
    productService.getProduct(id); // @Cacheable
}
```

thì mỗi call có thể tạo cache lookup riêng theo proxy/provider. Muốn giảm RTT cho **một tác vụ bulk đã biết danh sách key**, hãy thiết kế API bulk tại adapter, dùng `MGET`/pipelining phù hợp; nhớ rằng semantics của bulk lookup, negative caching và partial failure cần được kiểm thử riêng.

### 10.3. `SessionCallback`, transaction và pipeline là hai khái niệm

Spring Data Redis có API `SessionCallback` giúp nhiều thao tác dùng một session/connection theo ngữ cảnh. Nhưng **chỉ dùng SessionCallback không làm các command trở thành transaction**, và **chỉ dùng executePipelined không làm atomic group**. Nếu cần `MULTI/EXEC`/`WATCH`, hãy sử dụng transaction/optimistic-locking API đúng provider và kiểm tra trên Redis Cluster cùng slot, thay vì tự đoán semantics từ kiểu callback.

## 11. Client async/Lettuce: pipelining và giới hạn của auto-flush

Trong Java, Lettuce hỗ trợ API bất đồng bộ để phát nhiều lệnh và xử lý futures. Pipelining có thể sử dụng việc gửi lệnh async liên tiếp; một số trường hợp có thể tối ưu flush theo batch:

```java
import io.lettuce.core.RedisClient;
import io.lettuce.core.RedisFuture;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.async.RedisAsyncCommands;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.TimeUnit;

try (StatefulRedisConnection<String, String> connection =
         redisClient.connect()) {
    RedisAsyncCommands<String, String> async = connection.async();
    List<RedisFuture<String>> futures = new ArrayList<>();

    connection.setAutoFlushCommands(false);
    try {
        for (int i = 0; i < 50; i++) {
            futures.add(async.setex("cache:product:P" + i, 120,
                                    "payload-" + i));
        }
        connection.flushCommands();
        for (RedisFuture<String> future : futures) {
            String result = future.get(2, TimeUnit.SECONDS);
            if (!"OK".equals(result)) {
                throw new IllegalStateException("Unexpected Redis reply");
            }
        }
    } finally {
        connection.setAutoFlushCommands(true);
    }
}
```

Đây là ví dụ **riêng cho một connection do batch sở hữu**, không phải gợi ý tắt auto-flush trên connection dùng chung với các request song song.

### 11.1. Các cạm bẫy của việc tắt auto-flush

- `setAutoFlushCommands(false)` làm những command trên connection **được giữ lại** đến khi flush; nếu connection dùng chung, request khác có thể bị treo chờ.
- **Không chờ future trước `flushCommands()`**: chính code có thể tự tạo deadlock/timeout vì command chưa được gửi.
- Luôn bật lại auto-flush trong `finally` trên connection còn hợp lệ; nếu lệnh timeout, phải xử lý future và trạng thái connection.
- Giới hạn số command/buffered bytes và tổng thời gian một batch.
- Khi có timeout, future không cho biết chắc command đã được Redis áp dụng hay chưa. Retry phải xét tính idempotent.
- Trong Redis Cluster, cần cluster-aware client/connection và kiểm tra hỗ trợ auto-flush/batching theo version; ví dụ trên là **kết nối một Redis server**.

Trong nhiều ứng dụng, API async với auto-flush mặc định đã đem lại phần lớn lợi ích pipelining. **Không nên tắt auto-flush chỉ vì benchmark lý thuyết**; cần đo lợi ích trên đúng client/connection pool đang triển khai.

## 12. Redis Cluster: không có một thứ tự toàn cục cho mọi shard

Redis Cluster chia key theo **16.384 hash slots**. Một cluster-aware client có thể gửi lệnh tới primary sở hữu từng slot. Điều này có nghĩa một danh sách 100 `SET` có thể được **tách thành nhiều pipeline nhỏ** đi tới nhiều node.

```mermaid
flowchart TD
    A[Batch 100 cache commands] --> B[Cluster-aware router]
    B --> C[Primary A: slots nhóm A]
    B --> D[Primary B: slots nhóm B]
    B --> E[Primary C: slots nhóm C]
    C --> F[Replies A]
    D --> G[Replies B]
    E --> H[Replies C]
    F --> I[Client tổng hợp kết quả theo request]
    G --> I
    H --> I
```

**Cần phân biệt:**

- Trên **một connection**, reply tương ứng thứ tự command được gửi theo giao thức.
- Trên **nhiều shard**, không có một “thứ tự toàn cụm” chỉ vì client có một danh sách đầu vào; mỗi node thực thi riêng.
- Một multi-key command/transaction/script có thể yêu cầu các key **cùng hash slot**; nếu không, Redis có thể trả `CROSSSLOT`.
- Khi topology đổi, client có thể nhận `MOVED`/`ASK`, phải redirect/retry theo contract.
- Một số client/library cung cấp pipeline/bulk có routing tự động; **không mặc định mọi phiên bản hoặc provider đều xử lý cross-slot giống nhau**.

### 12.1. Hash tags dùng đúng chỗ

Các key có cùng hash tag hợp lệ trong `{...}` được ánh xạ cùng slot:

```redis
CLUSTER KEYSLOT cart:{tenantA:cart42}:items
CLUSTER KEYSLOT cart:{tenantA:cart42}:total
```

Nếu thật sự cần cập nhật nhiều key của cùng giỏ hàng trong một script/transaction, co-location có thể hữu ích. Nhưng **không dùng một hash tag duy nhất cho mọi key** (ví dụ `{all-products}`), vì sẽ dồn cả workload vào một slot, tạo hot shard và phá mục tiêu sharding.

### 12.2. Migrate slot và xử lý kết quả trong pipeline

Trong quá trình reshard, một số lệnh của batch có thể chạy ở owner cũ, một số bị redirect, một số đã thành công ở owner mới. Không coi một timeout duy nhất là “cả batch chắc chắn chưa chạy”.

Ứng dụng cần ghi nhận:

- Từng key / command nào đã nhận reply xác định.
- Lệnh nào bị lỗi `MOVED`, `ASK`, `CROSSSLOT` hoặc lỗi connection.
- Lệnh nào có kết quả **UNKNOWN** vì timeout/mất phản hồi.
- Những thao tác nào có thể retry an toàn.

Nếu đang làm cache warm-up, việc một số key chưa được nạp có thể được phục hồi bằng retry idempotent. Nếu đang cập nhật counter hoặc quyết định tồn kho, retry không kiểm soát có thể tạo sai dữ liệu.

### 12.3. Replication và consistency

Redis replication thông thường bất đồng bộ; ACK ghi từ primary không mặc nhiên bảo đảm replica đã nhận value khi failover xảy ra. Pipelining không thay đổi điều này. Nếu client đọc từ replica đang lag, nhiều key có thể có sourceVersion khác nhau.

Với dữ liệu yêu cầu mạnh về độ mới, cần đặt điểm đọc nguồn có thẩm quyền, version check và chính sách fail-open/fail-closed phù hợp. **Pipeline thành công không đồng nghĩa “đọc nhất quán với database mới nhất”.**

## 13. Timeout trong pipeline: vấn đề “không biết đã chạy hay chưa”

Giả sử client gửi:

```redis
SET cache:product:P1 "v8" EX 120
INCR metrics:cache-loads
SET cache:product:P2 "v8" EX 120
```

Connection mất sau khi Redis đã thực hiện hai lệnh đầu nhưng trước khi client nhận đủ replies:

```text
Lệnh 1: SET P1    → có thể đã chạy
Lệnh 2: INCR      → có thể đã chạy
Lệnh 3: SET P2    → chưa biết đã chạy hay chưa
Client: không có đủ phản hồi để phân biệt chắc chắn
```

**Retry cả batch** có thể:

- Ghi lại `P1` — thường chấp nhận được nếu value/version không thay đổi và TTL reset phù hợp.
- **INCR metrics lần nữa** — đếm trùng vì không idempotent.
- Ghi lại `P2` — có thể cần thiết hoặc không.

### 13.1. Phân biệt idempotent và non-idempotent

| Thao tác | Retry có an toàn không? | Điều kiện |
| --- | --- | --- |
| `SET key sameValue EX ttl` | Thường an toàn về nội dung nếu cùng phiên bản | TTL reset có thể đổi semantics freshness; cần xác minh |
| `DEL key` | Lặp lệnh thường không làm key “xóa thêm” | Concurrent writer có thể tạo key mới giữa hai lần DEL; phải xét version |
| `INCR counter` | **Không idempotent** | Retry có thể tăng hai lần |
| `LPUSH event` | Thường **không idempotent** | Retry có thể tạo duplicate |
| Script compare-version | Có thể idempotent theo version | Phải thực sự từ chối duplicate và version cũ |
| `SET NX PX lock` | Cần xét ownership/lease | Retry có thể nhận kết quả khác vì key đã tồn tại |

Để xử lý bất định:

1. Gắn **operation ID** duy nhất cho một nghiệp vụ nếu thao tác cần exactly-once-like effect.
2. Thực hiện **kiểm tra duplicate + mutation nguyên tử trên cùng Redis shard** bằng script/transaction phù hợp khi cần.
3. Xác định retention của dấu vết đã xử lý và hành vi sau failover.
4. Chỉ retry khi biết operation có thể lặp an toàn hoặc có thể **reconcile** với nguồn.
5. Giữ metric `unknown_outcome`, `retry_count`, `duplicate_detected` thay vì gán mọi timeout là “chưa thực hiện”.

**Một operation ID tự nó không tạo exactly-once.** Phải có nơi lưu trạng thái xử lý và đồng bộ nguyên tử với mutation, cùng kế hoạch xử lý TTL/khôi phục.

## 14. Kích thước batch, backpressure và memory

Pipelining giảm chờ RTT, nhưng số lệnh và kết quả đang chờ vẫn chiếm tài nguyên.

### 14.1. Chọn `B` theo workload, không theo “con số đẹp”

Giả sử warm-up 100.000 sản phẩm:

- Một value trung bình 2 KiB, key/command overhead và reply chưa tính.
- Batch 100 key mang payload khoảng 200 KiB.
- Batch 5.000 key mang payload khoảng 10 MiB.

Batch lớn có thể ảnh hưởng:

- **Client heap:** giữ input values, encoded buffers, futures và replies.
- **Redis:** parse/execute workload, output buffers cho client đọc chậm.
- **Network:** burst I/O, TLS CPU, packetization.
- **Fairness:** request tương tác của người dùng có thể phải chờ tài nguyên.
- **Khả năng khôi phục:** batch lớn khó xác định key nào chưa thành công khi lỗi.

Không suy từ payload 10 MiB rằng chỉ tiêu tốn đúng 10 MiB RAM; còn object metadata, serializer, networking, key và replies.

### 14.2. Cơ chế giới hạn thực tế

```text
Producer (warm-up / bulk job)
     ↓ bounded queue
Batch builder (giới hạn cả command count và encoded bytes)
     ↓
Connection(s) có kiểm soát, đúng shard
     ↓
Gửi pipeline → thu đủ replies / classify partial errors
     ↓
Retry idempotent hoặc reconcile theo budget
```

Các thông số cần cấu hình theo thực đo:

- `maxCommandsPerBatch`.
- `maxBytesPerBatch`.
- `maxInFlightBatches`, `maxPendingFutures`.
- Timeout tổng và per-command khi client/provider hỗ trợ.
- Pool connections và tốc độ warm-up, không tranh nguồn với user requests.
- Giới hạn retry/backoff và shutdown cancellation.

### 14.3. Khi nào dừng tăng batch size?

Tăng `B` từng bước, đo:

1. Throughput commands/s hoặc keys/s.
2. End-to-end elapsed time của batch.
3. Redis p95/p99 latency và API p99 của request bình thường.
4. Redis CPU, bandwidth, input/output buffer và memory.
5. Client GC, pending futures, queue wait và timeout.
6. Source QPS nếu pipeline đi kèm load/refresh.

Nếu throughput hầu như không tăng nhưng p99, memory hoặc timeout tăng, **đã vượt vùng batch có lợi**. Mục tiêu không phải batch lớn nhất mà là **throughput trong ngân sách SLO**.

## 15. Cache-aside và preload: hai kiểu dùng pipeline rất khác nhau

### 15.1. Warm-up nhiều key độc lập

Worker đọc một tập sản phẩm đã xác minh version từ DB, rồi pipeline nhiều `SET ... EX` độc lập. Nếu lỗi giữa chừng, có thể retry từng key **với idempotency/version guard**, chấp nhận một số entry chưa warm trong khi dịch vụ vẫn có đường miss đọc nguồn.

Đây là use case thích hợp:

- Các command độc lập, không yêu cầu all-or-nothing trên toàn batch.
- Value/TTL có thể ghi bằng **một command nguyên tử trên từng key**.
- Có manifest/cohort để biết key nào được nạp thành công và cái nào thất bại.
- Warm-up có rate limit để không làm tăng database/Redis p99.

### 15.2. Invalidation nhiều key sau một DB commit

Giả sử cập nhật sản phẩm làm thay đổi các key:

```text
cache:product:P42
cache:price:P42
cache:recommendation:tenantA:P42
```

Pipeline ba lệnh `DEL` giúp giảm RTT, nhưng **không bảo đảm cả ba cùng bị xóa nguyên tử**. Giữa các lệnh, user có thể thấy một số cache mới và một số cache cũ; client timeout có thể bỏ sót một key.

Tùy hợp đồng:

- Nếu eventual consistency có thể chấp nhận, dùng pipeline **kèm retry có kiểm soát, idempotent handling và TTL fallback**.
- Nếu cần một snapshot nhất quán cho một aggregate, cân nhắc **thiết kế một cache key chứa aggregate** hoặc versioned keys/pointer có commit atomics trên cùng shard.
- Nếu cần update nhiều key cùng slot, dùng `MULTI/EXEC`/Lua phù hợp.
- Nếu key ở nhiều Redis shards và DB là nguồn có thẩm quyền, dùng **giao thức ứng dụng**: outbox, version, nguồn kiểm chứng, không hứa atomicity cross-shard.

**Không dùng pipeline như một “transaction phân tán” trá hình.**

## 16. Caffeine L1, Redis L2 và Spring Cache có tự hưởng lợi pipeline không?

### 16.1. Caffeine là local cache

Caffeine `Cache.get` hoặc `LoadingCache.get` hoạt động trong JVM, **không gửi Redis commands**. Nếu request hit Caffeine L1, pipeline Redis không có tác dụng trực tiếp lên đường đó.

Trong mô hình L1 → L2:

```mermaid
flowchart TD
    A[Request] --> B{Caffeine L1 hit?}
    B -- Có --> C[Trả kết quả]
    B -- Không --> D{Redis L2 hit?}
    D -- Có --> E[Điền L1 nếu hợp lệ]
    D -- Không --> F[DB load với single-flight/bulkhead]
    F --> G[Điền Redis, L1 theo version/TTL]
    E --> C
    G --> C
```

Pipelining có ích khi **đã biết nhiều Redis operations có thể gửi cùng lúc**, ví dụ bulk preload hoặc một tập distinct keys cần đọc. Nếu chỉ một request đọc một key, pipeline không tạo thêm công việc để gộp.

### 16.2. Pipelining không tự làm L1 invalidation

Nếu DB commit v8, Redis L2 đã được pipeline `DEL`, JVM B vẫn có thể giữ v7 trong Caffeine L1. Không có cơ chế nào trong pipelining tự phát broadcast tới tất cả JVM.

Cần:

- TTL/freshness limit của L1.
- Invalidation event/durable outbox nếu yêu cầu.
- SourceVersion/generation để chặn loader cũ công bố bản stale.
- Bypass hoặc đọc nguồn có thẩm quyền cho quyết định mạnh về consistency.

### 16.3. Spring Cache là abstraction

`@Cacheable` giúp gọi/ghi cache theo CacheManager, không tự thay pipeline/bulk operation. Khi cần tối ưu nhiều key trong cùng một nghiệp vụ, một **cache adapter** dùng Spring Data Redis `executePipelined`/bulk API là lựa chọn tường minh.

Một lưu ý khác: Spring Cache theo proxy có thể bỏ qua interception khi self-invocation. Đừng nhầm việc repository bị gọi nhiều lần với Redis pipeline thất bại nếu thực tế `@Cacheable` không áp dụng.

## 17. Đo lường hiệu năng và tính đúng đắn

### 17.1. Dashboard không chỉ có Redis ops/s

| Nhóm | Chỉ số | Dùng để |
| --- | --- | --- |
| Pipeline | Batch count, commands/batch, bytes/batch, queue wait | Biết mức độ batching |
| Pipeline | Batch duration p50/p95/p99 | Đo độ trễ end-to-end của batch |
| Pipeline | Pending replies/futures, in-flight batches | Phát hiện backlog và memory pressure |
| Redis | Commands/s, CPU, network, memory/output buffers | Xác định nút thắt server |
| Redis Cluster | MOVED/ASK/CROSSSLOT, slot changes | Phát hiện topology/route vấn đề |
| Cache | L1/L2 hit/miss, TTL expiry, eviction | Kiểm tra working set và độ mới |
| Loader | Source calls, retry count, duplicate loads | Cache có giảm tải nguồn thực? |
| Correctness | Partial batch failures, unknown outcomes, stale version rejects | Không bỏ qua lỗi ghi và phiên bản |
| API | p95/p99 latency, error rate | Pipeline có làm request người dùng chậm đi? |
| Memory | Client heap/GC, Redis used_memory/RSS, buffers | Đo chi phí ẩn của batch lớn |

### 17.2. Đừng nhầm benchmark pipeline với hiệu quả cache

Một pipeline 10.000 `SET` có thể đạt throughput cao nhưng:

- Những key đó không ai đọc, làm lãng phí bộ nhớ.
- TTL quá ngắn khiến entry hết trước khi traffic tới.
- Giá trị stale hoặc key thiếu tenant khiến cache trả sai.
- Pipeline chiếm Redis CPU khiến user request p99 tăng.
- L2 được nạp nhưng các JVM L1 vẫn lạnh hoặc cũ.

Nên đo thêm **warm-up utilization**, origin QPS tránh được, valid hit rate, stale response rate và **p99 end-to-end**, không chỉ commands/s.

### 17.3. Lấy số liệu theo cửa sổ

Nếu Redis `INFO stats` cung cấp các bộ đếm tích lũy `keyspace_hits`/`keyspace_misses`, phải lấy **chênh lệch trong một cửa sổ** và phân biệt role/shard. Redis server counters không tự chỉ ra command nào đến từ pipeline hoặc key namespace nào thuộc riêng một API.

Trong ứng dụng, instrument thêm `pipeline_commands_total{result}`, `pipeline_batches_total`, `pipeline_unknown_outcomes_total` cùng tag có cardinality giới hạn. Không gắn raw cache key, user ID hoặc mọi operation ID làm Prometheus labels.

## 18. Thực hành: benchmark có đối chứng và kiểm tra atomicity

### 18.1. Môi trường an toàn

Dùng Redis test/dev có thể reset key theo **namespace riêng**, không dùng dữ liệu thật:

```text
cache:lesson:pipeline:P01
cache:lesson:pipeline:P02
cache:lesson:pipeline:P03
...
```

Chuẩn bị ứng dụng Java/Spring Data Redis hoặc một Redis client hỗ trợ pipeline; dùng payload 1 KiB và 8 KiB để thấy ảnh hưởng bytes. Đảm bảo database test hoặc fake source có thể ghi nhận origin calls, và có canary traffic đo p99 khi batch đang chạy.

### 18.2. Bốn nhóm thực nghiệm

| Nhóm | Cách chạy | Điều phải quan sát |
| --- | --- | --- |
| A — Sequential | 1.000 `SET EX`, chờ từng reply | Tổng elapsed, RTT, CPU |
| B — Pipeline 20 | Chia 50 batch × 20 lệnh | Throughput và pending replies |
| C — Pipeline 100 | 10 batch × 100 lệnh | Throughput và p99 request cạnh tranh |
| D — Pipeline 500 | 2 batch × 500 lệnh | Có còn lợi ích hay tăng memory/timeout? |

Chạy lặp lại trong các điều kiện network/cpu tương đương; warm-up client/JIT nếu benchmark Java. Đừng chọn batch size chỉ từ một lượt chạy may mắn hoặc trộn kết quả ở network RTT khác nhau.

### 18.3. Thử nghiệm phát hiện atomicity sai

**Test 1 — `SET` rồi `EXPIRE` không nguyên tử:**

1. Gửi `SET key value` bằng pipeline/client.
2. Dừng/kết nối lỗi có kiểm soát **trước khi gửi `EXPIRE`**.
3. Kiểm tra `TTL key` trong Redis test: key có thể tồn tại với `TTL=-1` nếu không có expiry.
4. Thay bằng `SET key value EX 120`; xác minh thao tác ghi value+TTL là một command.

**Test 2 — Race của `GET + SET`:**

1. Hai client cùng đọc `stock=10`.
2. Điều khiển concurrency bằng latches/barriers để cả hai nhận 10 trước khi SET.
3. Cả hai SET 9; kết quả cuối có thể là 9 thay vì 8.
4. Dùng `DECR` cho bài toán đếm đơn giản hoặc script/transaction phù hợp nếu có điều kiện kiểm tra.

**Test 3 — Transaction không rollback lỗi runtime:**

1. Chuẩn bị `cache:lesson:pipeline:wrongtype` là String.
2. Chạy `MULTI`; queue một lệnh `HSET` trên key đó và một lệnh `SET other v1`; `EXEC`.
3. Quan sát `HSET` lỗi `WRONGTYPE` nhưng lệnh `SET` khác vẫn có thể được thực thi.
4. Kiểm tra **từng reply** của `EXEC`; không suy kết quả từ việc transaction đã được gửi.

**Test 4 — Timeout/partial results:**

1. Chạy pipeline trong môi trường test rồi chặn/mất connection có kiểm soát.
2. Đo các reply xác định, lỗi và những command không rõ trạng thái.
3. Retry một command idempotent; kiểm tra `INCR` có thể double-count nếu retry không có dedup.
4. Không báo cả batch thất bại hay thành công tuyệt đối khi kết quả không xác định.

**Test 5 — Cluster cross-slot:**

1. Tạo hai key thuộc hai slots khác nhau trên Redis Cluster test.
2. Thử lệnh multi-key cần cùng slot, ghi nhận lỗi hoặc hành vi client.
3. Thử pipeline các `SET EX` độc lập qua cluster-aware client.
4. Quan sát `MOVED/ASK` khi thay đổi topology test; xác minh retry/idempotency.

### 18.4. Tiêu chí nghiệm thu

- Pipelining có lợi ích đo được về **lượt chờ RTT/throughput** trên workload đã chọn.
- Không đánh đổi throughput bằng p99 API, memory hoặc timeout vượt ngưỡng.
- Batch có giới hạn command count, bytes và số in-flight.
- Mọi reply/command lỗi được phân loại, không “nuốt” lỗi của một item.
- Retry có idempotency hoặc cơ chế reconcile.
- Không nhầm pipeline với `MULTI/EXEC` hay Lua về tính nguyên tử.
- TTL khi tạo/refresh cache được áp trong một lệnh nếu yêu cầu, không tạo key không hết hạn do lỗi giữa `SET` và `EXPIRE`.
- Redis Cluster routing và cross-slot được kiểm tra với client thực tế.
- Cache key, version, invalidation và quyền dữ liệu vẫn đúng hợp đồng.
- Nguồn dữ liệu không bị stampede khi warm-up/failover đồng thời.

## 19. Sai lầm thường gặp

**Sai lầm 1: “Pipelining 100 lệnh nghĩa server nhận một lệnh lớn.”** Redis vẫn thực thi từng command và trả kết quả tương ứng.

**Sai lầm 2: “Thứ tự lệnh trên connection nghĩa không ai xen vào.”** Pipeline không tạo isolation cho nhiều command; client khác có thể quan sát trạng thái trung gian.

**Sai lầm 3: “Đưa `GET + SET` vào pipeline sẽ tránh lost update.”** Cần lệnh atomic như `INCR/DECR` hoặc check-and-write trong transaction/script phù hợp.

**Sai lầm 4: “`SET` và `EXPIRE` trong một pipeline không thể tách nhau.”** Lỗi giữa hai lệnh có thể để lại key không TTL; dùng `SET ... EX`.

**Sai lầm 5: “`MULTI/EXEC` rollback mọi lệnh khi một command lỗi.”** Redis transaction không có rollback kiểu SQL cho lỗi runtime; đọc replies từng lệnh.

**Sai lầm 6: “Pipeline nhanh nhất khi chứa toàn bộ một triệu key.”** Memory, bytes, output buffers, CPU, p99 và khả năng xử lý partial failure giới hạn batch size.

**Sai lầm 7: “Một timeout nghĩa lệnh chưa chạy.”** Command có thể đã chạy nhưng reply bị mất; retry cần idempotency.

**Sai lầm 8: “`INCR` có thể retry thoải mái vì nguyên tử.”** Nguyên tử không đồng nghĩa idempotent; retry có thể tăng đôi.

**Sai lầm 9: “Redis Cluster có pipeline nên mọi multi-key command chạy xuyên slot.”** Transaction/script/multi-key commands có hạn chế cùng slot; cần cluster-aware client.

**Sai lầm 10: “Lua script atomically rollback toàn bộ khi runtime error.”** Redis không cung cấp SQL rollback cho mọi script write đã thực hiện.

**Sai lầm 11: “Một Redis `SET NX PX` tự bảo vệ chống stale worker vĩnh viễn.”** Lease hết thì worker cũ có thể ghi muộn; cần version/fencing tại tài nguyên đích khi phù hợp.

**Sai lầm 12: “Spring `@Cacheable` tự gom mọi method call thành pipeline.”** Annotation không tự biến các request độc lập thành bulk Redis operations.

**Sai lầm 13: “Caffeine L1 hit thì Redis pipeline giúp request đó nhanh hơn.”** L1 hit không tới Redis.

**Sai lầm 14: “Nạp cache bằng pipeline thành công nghĩa dữ liệu mới nhất.”** Redis vẫn cần sourceVersion, invalidation/TTL, consistency và quyền dữ liệu.

**Sai lầm 15: “Chỉ cần kiểm tra batch không throw.”** Cần kiểm tra reply per command, lỗi runtime, unknown outcome, Redis Cluster redirection.

## 20. Câu hỏi tự kiểm tra

**Câu 1.** Pipelining giảm chi phí nào chủ yếu? Có làm hai lệnh `SET` trở thành một transaction không?

*Gợi ý:* Giảm thời gian chờ từng network RTT; không biến nhóm lệnh thành atomic transaction.

**Câu 2.** Với 2.000 command, RTT 1 ms, batch 50, phần chờ RTT lý tưởng xấp xỉ bao nhiêu?

*Gợi ý:* `ceil(2.000/50) × 1 ms = 40 ms`; chưa tính server/network serialization.

**Câu 3.** Vì sao `GET stock` rồi `SET stock` không an toàn khi hai client cùng cập nhật?

*Gợi ý:* Cả hai có thể cùng đọc giá trị cũ rồi ghi kết quả tính từ giá trị cũ, gây lost update.

**Câu 4.** Làm sao đặt value và TTL trong một thao tác nguyên tử?

*Gợi ý:* `SET key value EX seconds` hoặc lệnh atomic TTL phù hợp.

**Câu 5.** Nếu `SETNX lock` thành công nhưng client chết trước `EXPIRE`, điều gì có thể xảy ra?

*Gợi ý:* Lock không TTL; dùng `SET lock token NX PX ttl` một lệnh.

**Câu 6.** Redis `MULTI/EXEC` khác pipeline ở điểm nào? Có rollback khi `WRONGTYPE` runtime không?

*Gợi ý:* Nhóm EXEC được thực thi liên tục trên node; không rollback tất cả write khi lệnh runtime lỗi.

**Câu 7.** Trong một script Lua, vì sao cần validation trước các lệnh ghi?

*Gợi ý:* Script chạy atomically về isolation nhưng không rollback write đã thực hiện nếu sau đó gặp lỗi.

**Câu 8.** Redis Cluster pipeline có bảo đảm thứ tự toàn cục giữa primary A và B không?

*Gợi ý:* Không; mỗi shard thực thi riêng, client phải tổng hợp kết quả và xử lý redirect.

**Câu 9.** Một pipeline gồm `SET EX`, `INCR` bị timeout; có nên retry tất cả vô điều kiện không?

*Gợi ý:* Không; SET có thể idempotent theo version/policy, INCR có thể bị thực hiện hai lần.

**Câu 10.** Pipelining quá nhiều `GET` khiến p99 user tăng dù throughput batch cao. Bạn sẽ đo những gì?

*Gợi ý:* Batch bytes/count, Redis output buffers/network/CPU, client pending futures/GC và API p99.

**Câu 11.** Một số cache keys bị `DEL` sau DB commit qua pipeline, nhưng một JVM vẫn trả value cũ. Vì sao?

*Gợi ý:* Caffeine L1 là cache local độc lập; cần invalidation/version/TTL riêng.

**Câu 12.** Trong Spring Data Redis `executePipelined`, callback trả gì? Có thể dùng return của từng `setEx` trong callback để quyết định lệnh kế tiếp không?

*Gợi ý:* Callback thường phải trả `null`; replies được nhận sau pipeline, không lập tức có giá trị cho logic phụ thuộc.

**Câu 13.** Khi nào `MGET` tốt hơn nhiều `GET` pipelined, và giới hạn ở Redis Cluster là gì?

*Gợi ý:* Một lệnh đọc nhiều key cùng node/slot có thể giảm overhead; multi-key cross-slot bị hạn chế.

**Câu 14.** Pipelining nhiều Lua scripts có khiến toàn bộ scripts thành atomic batch không?

*Gợi ý:* Không. Mỗi script là một execution riêng; các scripts trong pipeline vẫn không tạo một transaction lớn.

## Ghi nhớ

**Redis pipelining tăng throughput bằng cách gửi nhiều command trước khi chờ phản hồi từng command**, giúp giảm ảnh hưởng của network RTT. Nó **không** biến các command thành một thao tác nguyên tử, không ngăn client khác xen giữa các command, không rollback toàn batch và không bảo đảm mọi command đã/chưa chạy khi connection mất.

Trong **DATA_CACHING**, hãy chọn công cụ theo semantics: **một lệnh** như `SET ... EX` hoặc `INCR` cho thao tác đơn giản; `MULTI/EXEC`/`WATCH` khi cần transaction/optimistic concurrency trong phạm vi phù hợp; **Lua/Redis Functions** cho check-and-write nguyên tử trên server; **pipeline** cho nhiều thao tác độc lập có thể xử lý partial success. Với Redis Cluster, cần xét hash slot, routing, `MOVED/ASK` và tính idempotent của retry. Đo batch size, bytes, p95/p99, Redis memory, origin QPS, cache hit/miss và consistency; đừng đổi **tính đúng đắn, độ mới và khả dụng** lấy một biểu đồ commands/s đẹp.
