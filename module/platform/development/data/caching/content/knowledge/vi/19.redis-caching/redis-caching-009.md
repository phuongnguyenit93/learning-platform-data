# Thao tác có điều kiện, giao dịch Redis và Lua script

## 1. Vì sao nhiều lệnh Redis đúng riêng lẻ vẫn có thể tạo kết quả sai?

Redis rất nhanh và hỗ trợ nhiều thao tác **nguyên tử ở cấp một lệnh**. Tuy nhiên, trong ứng dụng cache phân tán, một nghiệp vụ thường gồm nhiều bước: kiểm tra khóa còn tồn tại không, đọc phiên bản cũ, ghi giá trị mới, đặt TTL, hoặc xóa khóa chỉ khi request vẫn giữ quyền sở hữu. Khi những bước đó chạy thành **nhiều lệnh tách biệt**, request từ các JVM khác có thể chen vào giữa.

Ví dụ một ứng dụng lưu cấu hình sản phẩm trong Redis:

```text
App A: GET product:SKU-42      -> trả revision 41
App B: SET product:SKU-42 V42  -> ghi revision 42
App A: SET product:SKU-42 V41  -> vô tình ghi lùi revision 41
```

Không có lệnh Redis nào tự thân bị lỗi. Lỗi xảy ra vì thao tác **“kiểm tra trạng thái rồi mới ghi”** bị cạnh tranh (*race condition*). Tương tự, nếu một instance đã hết thời hạn giữ distributed lock nhưng vẫn gửi `DEL`, nó có thể xóa khóa mà instance khác vừa chiếm.

Để giải quyết, Redis có một số công cụ:

- **Lệnh có điều kiện** như `SET ... NX/XX`, `SET ... EX/PX`, `GETDEL` hoặc `GETEX`, giúp giảm số bước ở các trường hợp đơn giản.
- **`MULTI/EXEC`** để thực hiện một nhóm lệnh được xếp hàng mà không bị lệnh client khác chen vào trong lúc Redis thực thi nhóm đó.
- **`WATCH`** phối hợp với `MULTI/EXEC` để thực hiện kiểm tra thay đổi và thử ghi theo kiểu **optimistic concurrency control**.
- **Lua script** chạy bằng `EVAL`/`EVALSHA` để đưa **điều kiện và thao tác cập nhật** vào một lần thực thi nguyên tử trên Redis.

Bài thuộc chương **Redis cho cache** của module **DATA_CACHING**. Trong module này, cache được thiết kế để giảm độ trễ và tải nguồn dữ liệu nhưng vẫn kiểm soát tính đúng đắn, độ mới và dung lượng. Vì thế, mục tiêu không phải dùng nhiều lệnh Redis hơn, mà là **chọn đúng ranh giới nguyên tử cho từng invariant**, kết hợp TTL, invalidation, chống cache stampede và giới hạn tải.

Sau bài học, bạn cần:

1. Phân biệt nguyên tử **một lệnh**, **một transaction Redis**, **một Lua script** và **transaction của database nghiệp vụ**.
2. Biết lúc nào nên dùng `SET NX/XX` thay vì tự `GET` rồi `SET`.
3. Dùng `WATCH/MULTI/EXEC` để bảo vệ kiểm tra-ghi theo phiên bản, xử lý transaction abort và retry có giới hạn.
4. Viết Lua script ngắn, khai báo đúng `KEYS/ARGV`, kiểm soát kiểu dữ liệu và TTL.
5. Hiểu giới hạn Redis Cluster, replication/failover, lỗi mạng và chi phí script chặn máy chủ.
6. Áp dụng với Java/Spring Data Redis, kiểm thử race và quan sát tác động đến hit rate, p95/p99 và QPS nguồn.

## 2. Các khái niệm cần phân biệt trước khi triển khai

| Khái niệm | Đơn vị bảo đảm | Không tự đảm bảo |
| --- | --- | --- |
| **Atomic single command** | Một lệnh Redis xử lý như một thao tác không bị client khác chen giữa | Nhiều lệnh ở hai round trip có cùng tính nguyên tử |
| **Conditional command** | Chỉ thực hiện nếu điều kiện do chính lệnh hỗ trợ được thỏa | Điều kiện nghiệp vụ phức tạp trên nhiều khóa |
| **`MULTI/EXEC`** | Chuỗi lệnh queue được thực thi liên tục, không bị lệnh client khác xen vào trong `EXEC` | Rollback khi một lệnh bên trong phát sinh lỗi chạy |
| **`WATCH` + transaction** | Phát hiện thay đổi trên khóa được theo dõi trước `EXEC`, giúp thử lại khi có tranh chấp | Chặn client khác viết khóa; thay cho transaction DB |
| **Lua script** | Các lệnh Redis trong một script hợp lệ chạy nguyên tử so với hoạt động của client khác | Rollback mọi thay đổi nếu script đã ghi rồi phát sinh lỗi |
| **Redis Cluster** | Nguyên tử trong phạm vi shard/slot được hỗ trợ | Giao dịch/script nguyên tử qua nhiều shard độc lập |
| **Database transaction** | Ranh giới commit/rollback tại database theo isolation level tương ứng | Tự làm Redis L1/L2 nhất quán với database |

**Nguyên tử không đồng nghĩa nhất quán nghiệp vụ.** Một `SET` nguyên tử hoàn toàn có thể lưu giá sai. Một Lua script nguyên tử hoàn toàn có thể ghi bản cũ nếu nó không nhận được thông tin version đúng. Phải định nghĩa trước **điều kiện nào không được vi phạm**: “chỉ owner được giải phóng lock”, “không ghi lùi data revision”, “giữ TTL khi cập nhật”, hay “chỉ nhận một lần đặt chỗ”.

### 2.1. Ví dụ ba yêu cầu có invariant khác nhau

```text
A. Tạo session nếu chưa tồn tại:
   Chỉ 1 client tạo session ban đầu thành công.

B. Cập nhật cache product:
   dataRevision mới không được nhỏ hơn revision đã biết.

C. Giải phóng distributed lock:
   Chỉ client giữ đúng token hiện thời được xóa lock.
```

Yêu cầu A có thể giải quyết bằng một lệnh `SET NX EX`. Yêu cầu B cần so sánh version, có thể dùng `WATCH/MULTI/EXEC` hoặc Lua. Yêu cầu C cần **so sánh token rồi xóa trong cùng thao tác**, thường dùng Lua; `DEL` trực tiếp không đủ.

## 3. Lệnh `SET` có điều kiện: bắt đầu từ giải pháp đơn giản nhất

Redis hỗ trợ các tùy chọn quan trọng của `SET`:

| Tùy chọn | Ý nghĩa | Tình huống thường gặp |
| --- | --- | --- |
| `NX` | Chỉ ghi nếu khóa **chưa tồn tại** | Khởi tạo duy nhất, khóa lease tạm |
| `XX` | Chỉ ghi nếu khóa **đã tồn tại** | Cập nhật một entry có mặt |
| `EX seconds` | Gắn expiration tính bằng giây | Cache có TTL theo giây |
| `PX milliseconds` | Gắn expiration tính bằng mili giây | Lease hoặc TTL độ phân giải nhỏ |
| `KEEPTTL` | Giữ thời hạn hết hạn hiện có khi ghi | Sửa value mà không reset TTL |
| `GET` | Trả giá trị cũ theo hợp đồng của `SET` có tùy chọn `GET` | Thao tác thay value có nhu cầu biết giá trị trước đó |

**`NX` và `XX` là các điều kiện loại trừ nhau**; cũng không ghép tùy tiện các tùy chọn expiration tương khắc trong một lệnh. Hãy dùng đúng cú pháp Redis của phiên bản triển khai và xác minh kết quả trả về, thay vì cho rằng lệnh luôn ghi thành công.

### 3.1. Khởi tạo khóa một lần, có TTL ngay trong lệnh

```redis
SET product:SKU-42 "{\"revision\":41,\"priceVnd\":1590000}" NX EX 300
```

Nếu khóa chưa tồn tại, Redis đặt giá trị và TTL 300 giây trong **cùng một lệnh**; nếu đã có, lệnh không ghi đè. Điều này tốt hơn:

```redis
EXISTS product:SKU-42
SET product:SKU-42 ...
EXPIRE product:SKU-42 300
```

vì giữa `EXISTS` và `SET`, client khác có thể ghi một giá trị mới; giữa `SET` và `EXPIRE`, tiến trình có thể ngắt khiến khóa không có TTL như dự tính.

**Lưu ý quan trọng:** `NX` chỉ xác định khóa có tồn tại **tại thời điểm lệnh Redis chạy**, không xác định giá trị của khóa là phiên bản mới nhất trong database. Nếu một loader cũ chạy sau invalidation đã xóa khóa, `SET NX` vẫn có thể đưa dữ liệu cũ trở lại. Khi cần chống *stale fill*, phải bổ sung version/generation fence.

### 3.2. Chỉ cập nhật nếu khóa hiện có

```redis
SET product:SKU-42 "{\"revision\":42,\"priceVnd\":1690000}" XX EX 300
```

`XX` không tạo khóa mới nếu khóa không tồn tại. Nó không có nghĩa “chỉ ghi nếu data revision lớn hơn”. Redis chỉ biết **tồn tại hay không**, còn ý nghĩa revision phải được ứng dụng hoặc script kiểm tra.

### 3.3. Đặt TTL có chủ đích

Một lệnh `SET key value` bình thường có thể **xóa thời hạn TTL cũ** của key. Nếu muốn giữ TTL còn lại, dùng `KEEPTTL` khi phù hợp; nếu muốn gia hạn TTL từ thời điểm ghi mới, dùng `EX`/`PX`.

```redis
SET catalog:home "v1" EX 120
TTL catalog:home

# Giữ TTL còn lại, không reset thời hạn.
SET catalog:home "v2" KEEPTTL
TTL catalog:home

# Đặt một TTL mới 180 giây.
SET catalog:home "v3" EX 180
TTL catalog:home
```

**Không dùng `KEEPTTL` vô điều kiện để duy trì một “TTL vĩnh viễn” không mong muốn**: nếu khóa đã không có expiration, giữ TTL nghĩa là nó vẫn không có expiration. Cần định nghĩa chính sách cho từng vùng cache và xem kết quả lệnh.

### 3.4. Những thao tác một lệnh khác đáng biết

```redis
# Lấy và xóa một string key trong cùng lệnh (Redis >= 6.2).
GETDEL one-time:token:abc

# Lấy value đồng thời cập nhật expiration (Redis >= 6.2).
GETEX session:abc EX 600

# Tăng counter nguyên tử một đơn vị.
INCR api:request-count
```

`GETDEL` chỉ giải quyết **lấy và xóa giá trị ở Redis**, không tự thay thế xác minh nghiệp vụ (ví dụ token có đúng người dùng/tenant không). `GETEX` phù hợp với một số sliding TTL nhưng không nên để mỗi lần đọc tự gia hạn vô hạn thời hạn của dữ liệu cần giới hạn stale cứng.

## 4. Nhận diện race condition của `GET` rồi `SET`

Một thiết kế sai thường xuất hiện khi cần “chỉ tăng version”:

```text
Client A:
  GET version(K) -> 41

Client B:
  SET version(K) 43

Client A:
  nếu 42 > 41 thì SET version(K) 42

Kết quả cuối: version 42 (đã lùi từ 43).
```

`GET` và `SET` đều nguyên tử **riêng lẻ**, nhưng **quyết định của A dựa trên ảnh chụp đã lỗi thời**. Hai cách phổ biến để đảm bảo kiểm tra và ghi không bị xen vào là:

1. `WATCH` rồi `MULTI/EXEC`: optimistic retry nếu khóa thay đổi.
2. Lua: đọc version, so sánh và ghi bên trong cùng script.

Nếu bài toán đơn giản hơn, hãy ưu tiên một lệnh có sẵn như `SET NX` hoặc `HSETNX` thay vì viết script chỉ để tái tạo lệnh Redis đã cung cấp.

## 5. `MULTI/EXEC`: nhóm lệnh được thực hiện liên tục

Một transaction Redis có dạng:

```text
MULTI
  <lệnh ghi/đọc được xếp hàng>
  <lệnh tiếp theo>
EXEC
```

Sau `MULTI`, các lệnh thường được trả `QUEUED`; Redis thực thi các lệnh được queue khi nhận `EXEC`. **Trong lúc thực thi `EXEC`, lệnh từ client khác không xen vào giữa các lệnh trong transaction đó trên cùng Redis server.**

Ví dụ muốn cập nhật hash cùng với TTL:

```redis
MULTI
HSET product:SKU-42 revision 42 priceVnd 1690000
EXPIRE product:SKU-42 300
EXEC
```

**Phải dùng cùng một kết nối Redis để gửi trọn chuỗi `MULTI … EXEC`.** Nếu mở từng `redis-cli` mới cho mỗi dòng, chúng không thuộc một transaction chung. Các lệnh trong code block là trình tự lệnh của **một phiên Redis tương tác**, không phải nhiều lời gọi terminal độc lập.

### 5.1. `MULTI` không cho phép quyết định tùy ý từ kết quả vừa `GET`

Không thể làm:

```text
MULTI
GET product:SKU-42:revision   # kết quả ở đây là QUEUED
if GET result < 42:            # client không có kết quả để nhánh theo
    SET product:SKU-42...
EXEC
```

Client không nhận giá trị của `GET` giữa transaction để chạy `if` rồi thêm lệnh mới theo kết quả đó. Nếu cần rẽ nhánh theo trạng thái đang lưu, hãy dùng **`WATCH` trước transaction** hoặc **Lua script**.

### 5.2. Redis transaction không rollback toàn bộ như SQL

Một điểm rất dễ hiểu sai: **`MULTI/EXEC` không có rollback theo kiểu transaction database** khi một lệnh đã thực thi trong `EXEC` rồi gặp lỗi runtime ở lệnh tiếp theo.

Ví dụ:

```text
MULTI
SET cache:a "new"
HSET cache:b field value   # cache:b có thể là STRING -> WRONGTYPE
EXEC

Lệnh SET cache:a có thể đã chạy thành công dù HSET lỗi runtime.
```

Phân biệt:

- Lỗi **được phát hiện khi queue lệnh** (ví dụ cú pháp không hợp lệ) có thể làm transaction không được thực thi.
- Lỗi **khi thực thi trong `EXEC`** (ví dụ `WRONGTYPE`) không tự đảo ngược các lệnh trước đó đã thành công.
- `DISCARD` hủy một transaction **chưa `EXEC`**, không phải công cụ rollback những lệnh đã chạy.

Muốn dùng transaction an toàn, cần **validate key type, input và điều kiện tiên quyết**; thiết kế idempotency/repair cho tình huống lỗi từng phần có thể xảy ra. Cùng một hạn chế không-rollback này cũng cần nhớ khi viết Lua script.

## 6. `WATCH`: optimistic locking theo thay đổi của khóa

`WATCH` cho phép theo dõi một hoặc nhiều key trước khi `EXEC`. Nếu một key đã xem bị thay đổi trong khoảng theo dõi, `EXEC` sẽ **không chạy transaction như dự kiến** và trả kết quả báo abort theo hợp đồng client.

Luồng logic:

```mermaid
flowchart TD
    A["WATCH K trên cùng connection"] --> B["GET revision(K)"]
    B --> C{"incomingRevision > current?"}
    C -->|Không| D["UNWATCH và bỏ cập nhật"]
    C -->|Có| E["MULTI; queue các lệnh ghi và TTL"]
    E --> F["EXEC"]
    F --> G{"Có client thay K trước EXEC?"}
    G -->|Không| H["Commit nhóm lệnh trên Redis"]
    G -->|Có| I["Transaction abort, không ghi"]
    I --> J["Retry có giới hạn, jitter/deadline"]
    J --> A
```

### 6.1. Một ví dụ tối thiểu với counter

Trong **cùng một Redis connection**:

```text
WATCH stock:SKU-42
GET stock:SKU-42
  -> "7"

# Ứng dụng kiểm tra giá trị trong code:
# nếu quantity >= 1 thì gửi:
MULTI
DECR stock:SKU-42
EXEC

# Nếu stock bị client khác sửa từ lúc WATCH:
# EXEC abort, client phải đọc lại/ra quyết định lại.
```

Ví dụ **chỉ minh họa optimistic concurrency**, không phải quy trình đặt hàng thực: tồn kho nghiệp vụ, giữ chỗ, thanh toán, transaction database và idempotency cần hợp đồng riêng. Việc giữ số tồn trong Redis cache đơn thuần không tự làm nó thành nguồn sự thật.

**Điểm cốt lõi:** đọc trạng thái **sau khi đặt WATCH** bằng đúng connection theo dõi. Không đặt `WATCH` trên connection A, `GET` trên B rồi `EXEC` trên C. Các thư viện pool/transaction cần pin một connection cho toàn bộ tương tác.

### 6.2. Một client tranh chấp có thể khiến `EXEC` abort

```text
Client A                   Client B
--------                   --------
WATCH counter
GET counter -> 10
                           INCR counter -> 11
MULTI
SET counter 11
EXEC -> ABORT
```

Kết quả là A **không được ghi** dựa trên giá trị 10 đã cũ. A có thể thử lại bằng cách đọc giá trị 11, tính mục tiêu mới và bắt đầu một transaction khác. Không nên retry vô hạn khi một hot key bị nhiều writer cạnh tranh; cần deadline, backoff/jitter và/hoặc xem xét một lệnh nguyên tử như `INCR` thay thế.

### 6.3. Những điều cần biết về WATCH

- Theo dõi từ thời điểm `WATCH` đến `EXEC` (hoặc khi bị hủy); `UNWATCH` hủy theo dõi nếu quyết định không ghi.
- `EXEC`/`DISCARD` kết thúc trạng thái transaction/watching tương ứng trên connection.
- Expiration hoặc eviction của một watched key cũng có thể làm transaction abort theo hành vi Redis hiện đại; không xem trạng thái TTL/eviction như “ngoài mọi thay đổi”.
- `WATCH` **không khóa key**, vì thế các client khác vẫn có thể đọc/ghi bình thường; nó chỉ giúp phát hiện tranh chấp ở lúc commit.
- Một transaction abort phải được phân biệt với lỗi Redis network: **không nhận được phản hồi `EXEC` không chứng minh transaction chưa chạy**.
- Nếu một lần đọc có `revision 42` nhưng sau đó nguồn DB commit 43 mà chưa cập nhật Redis, `WATCH` vẫn có thể thành công với bản 42. Nó chỉ nhìn thấy **thay đổi trên Redis**, không nhìn thay đổi chưa được đồng bộ từ database.

## 7. `WATCH/MULTI/EXEC` hay Lua: chọn theo loại điều kiện

| Yêu cầu | `WATCH/MULTI/EXEC` | Lua |
| --- | --- | --- |
| Kiểm tra-ghi một khóa theo version | Có; client đọc, so sánh, queue, `EXEC` | Có; kiểm tra và ghi ngay trong script |
| Tranh chấp cao cùng hot key | Có thể nhiều abort/retry | Thường tránh retry do interleaving bên trong script |
| Nhiều round trip | Nhiều lượt giữa client và Redis | Một lượt gọi script sau khi đã có SHA/text |
| Quy tắc rẽ nhánh phức tạp | Ứng dụng quyết định bên ngoài transaction | Lua quyết định tại máy chủ từ trạng thái hiện thời |
| Thao tác dài/tốn CPU | Có thể tính ngoài Redis, nhưng tăng cửa sổ tranh chấp | **Không nên**: script dài chặn server xử lý client khác |
| Redis Cluster | Giới hạn theo node/slot hỗ trợ | Các key script phải thuộc phạm vi slot hợp lệ |
| Rollback khi runtime error | Không | Không |
| Thử lại khi response mất | Cần idempotency và kiểm tra trạng thái | Vẫn cần idempotency và kiểm tra trạng thái |

**Không dùng Lua chỉ vì nghĩ “Lua nhanh hơn mọi thứ”.** Một lệnh `SET NX PX` vừa đơn giản vừa có ranh giới nguyên tử rõ; script lặp qua 100.000 key có thể tệ hơn nhiều command đã được chunk/pipeline có kiểm soát.

## 8. Lua script: đọc trạng thái và cập nhật trong một bước

Redis hỗ trợ chạy Lua bằng `EVAL`/`EVALSHA`. Trong quá trình script thực thi bình thường, Redis xử lý các lệnh của script như một thao tác nguyên tử so với lệnh từ client khác **trong phạm vi Redis server đang chạy script**.

Khung cơ bản:

```lua
-- KEYS: danh sách khóa Redis script truy cập
-- ARGV: các tham số đầu vào không phải tên khóa
local key = KEYS[1]
local incoming = ARGV[1]

local current = redis.call("GET", key)
if current == incoming then
    return 0
end

redis.call("SET", key, incoming)
return 1
```

Script này chỉ minh họa cách dùng `KEYS`, `ARGV`, `redis.call` và giá trị trả về; nó **không** kiểm soát data revision hay TTL. Không dùng script ví dụ này để bảo vệ dữ liệu cần monotonic version.

### 8.1. `KEYS` và `ARGV` có vai trò gì?

Lệnh gọi minh họa:

```redis
EVAL "return redis.call('SET', KEYS[1], ARGV[1], 'NX', 'EX', 60)" 1 cache:demo "hello"
```

Trong đó:

- `1` là **số lượng key được khai báo** sau script.
- `cache:demo` trở thành `KEYS[1]`.
- `hello` là `ARGV[1]`.

**Tên key script truy cập phải được khai báo tường minh là key**, không ẩn trong `ARGV` hoặc tự tạo tên key từ dữ liệu theo cách bỏ qua hợp đồng key declaration. Điều này đặc biệt quan trọng với Redis Cluster để định tuyến script và ràng buộc hash slot.

### 8.2. `redis.call` và `redis.pcall`

- `redis.call(...)` trả kết quả hoặc phát lỗi Lua/Redis khi command thất bại.
- `redis.pcall(...)` cho phép script nhận đối tượng lỗi để tự kiểm tra và xử lý.

Không nên bắt mọi lỗi rồi cứ tiếp tục ghi như thể không có gì xảy ra. Nếu script đã cập nhật key A rồi command key B gặp `WRONGTYPE`, **những ghi đã thực thi ở A không tự rollback**. Hãy validate input/key types **trước thao tác ghi đầu tiên** khi có thể, giảm số nhánh bất thường và giữ script ngắn.

## 9. Lua ví dụ 1: chỉ owner hiện tại được giải phóng distributed lock

Vấn đề:

```text
t0: Client A SET lock:K token-A NX PX 3000 -> thành công
t3: Lease của A hết hạn do A bị pause
t4: Client B SET lock:K token-B NX PX 3000 -> thành công
t5: Client A thức dậy và DEL lock:K
    -> xóa nhầm lock đang thuộc B!
```

Không giải phóng lock bằng `DEL` trần nếu lock có thể bị thay thế sau TTL. Dùng token duy nhất cho từng lần acquire và so sánh-xóa **nguyên tử**:

```lua
-- KEYS[1]: lock key
-- ARGV[1]: token duy nhất của owner muốn unlock
if redis.call("GET", KEYS[1]) == ARGV[1] then
    return redis.call("DEL", KEYS[1])
end
return 0
```

Ví dụ acquire:

```redis
SET lock:product:SKU-42 "random-token-A" NX PX 3000
```

**Giải thích kết quả:** script trả `1` nếu token trùng và đã xóa, `0` nếu không còn lock hoặc lock thuộc owner khác. Lệnh `SET NX PX` có thể không lấy được lock khi key đã tồn tại; đừng coi phản hồi không thành công như đã giữ lease.

### 9.1. Vẫn còn một race lớn ngay cả khi unlock an toàn

So sánh token khi unlock **không ngăn owner cũ thực hiện side effect sau khi lease hết hạn**. Client A có thể tiếp tục ghi dữ liệu cũ vào database/cache sau khi B nhận lock mới. Khi yêu cầu không được ghi lùi hoặc đè kết quả, cần thêm:

1. **Version/fencing token** được tài nguyên đích kiểm tra.
2. Hoặc **data revision** nguồn được dùng ở điểm publish với phép so sánh nguyên tử.
3. Deadline, kiểm soát kết quả muộn, và quy trình retry/idempotency phù hợp.

**Token ngẫu nhiên dùng cho unlock không phải fencing token tăng đơn điệu.** Lock chỉ giảm cơ hội nhiều loader đồng thời, không tự bảo đảm nhất quán dữ liệu khi mạng bị phân vùng hoặc owner bị treo.

## 10. Lua ví dụ 2: tăng bộ đếm và gắn TTL trong một thao tác

Một pattern phổ biến:

```redis
INCR api:limiter:user-42
EXPIRE api:limiter:user-42 60
```

Nếu ứng dụng định dùng `EXPIRE` **chỉ khi key vừa được tạo**, việc gọi `INCR` rồi không kịp gọi `EXPIRE` (process crash/network error) có thể để lại key không có TTL. Nếu luôn gọi `EXPIRE` ở mọi lần request, đó lại là **cơ chế gia hạn TTL theo mỗi hit**, khác với một **fixed window**.

Script minh họa bộ đếm fixed-window TTL tính từ lần đầu:

```lua
-- KEYS[1]: counter key đã được phân vùng theo window/identity
-- ARGV[1]: thời hạn cửa sổ (giây), số nguyên dương
local ttl = tonumber(ARGV[1])
if not ttl or ttl <= 0 then
    return redis.error_reply("TTL must be positive")
end

local n = redis.call("INCR", KEYS[1])
if n == 1 then
    redis.call("EXPIRE", KEYS[1], ttl)
end
return n
```

**Đây là bộ đếm có TTL, không tự tạo đầy đủ một chính sách rate limit.** Để từ chối request khi vượt ngưỡng, cần kiểm tra `n` với limit và xử lý đường vượt limit. Nếu nhiều window/key cùng cần cập nhật trong Redis Cluster, phải xét hash slot. Nếu một key được tạo từ trước mà thiếu TTL, nhánh `n == 1` sẽ không chữa được trường hợp đó; cần quy tắc phát hiện/repair nếu hệ thống cho phép dữ liệu bất thường.

### 10.1. Fixed window có tác động biên cửa sổ

Một limit 100 request/60 giây theo fixed window có thể cho phép gần 200 request trong khoảng sát hai biên cửa sổ. Khi cần giới hạn tốc độ mượt hơn, cân nhắc sliding window hoặc token bucket; triển khai phải xét chi phí bộ nhớ, số lệnh Redis và độ chính xác yêu cầu.

**Không sử dụng counter cache này như bộ tính tiền, tồn kho hoặc nguồn sự thật tài chính** nếu chưa có bảo đảm durability/transaction nghiệp vụ tương ứng.

## 11. Lua ví dụ 3: chống ghi lùi revision của cache

Một bài toán của **cache-aside**: database đã commit revision 43 và công bố invalidation, nhưng loader cũ vẫn đang giữ revision 42. Nếu cache chỉ có:

```redis
DEL product:SKU-42
SET product:SKU-42 "{\"revision\":42}"
```

thì loader cũ có thể **ghi trở lại V42 sau `DEL`**, bắt đầu TTL mới và phá cam kết độ mới. Dùng `SET NX` cũng chưa giải quyết vì key vừa bị xóa.

Một giải pháp mạnh hơn là lưu **mốc version tối thiểu** (*floor revision*) tách khỏi entry và kiểm tra tại lúc ghi:

```text
product:{SKU-42}:entry = HASH { revision, payload }
product:{SKU-42}:floor = STRING minAllowedRevision

Loader chỉ được publish khi:
  incomingRevision >= floorRevision
  và incomingRevision >= revision của entry đang có
```

Các key dùng cùng phần hash tag `{SKU-42}` để thuộc **cùng hash slot Redis Cluster** nếu chạy trong Cluster.

### 11.1. Lua compare-and-publish

```lua
-- KEYS[1] = product:{SKU-42}:entry  (Redis hash)
-- KEYS[2] = product:{SKU-42}:floor  (Redis string)
-- ARGV[1] = incomingRevision       (số nguyên dương)
-- ARGV[2] = serializedPayload      (string)
-- ARGV[3] = ttlMs                  (số nguyên dương)

local incoming = tonumber(ARGV[1])
local ttl = tonumber(ARGV[3])
if not incoming or incoming < 1 or not ttl or ttl < 1 then
    return redis.error_reply("invalid revision or TTL")
end

-- Điều kiện mẫu: namespace đúng kiểu dữ liệu.
local entryType = redis.call("TYPE", KEYS[1]).ok
local floorType = redis.call("TYPE", KEYS[2]).ok
if (entryType ~= "none" and entryType ~= "hash")
   or (floorType ~= "none" and floorType ~= "string") then
    return redis.error_reply("unexpected Redis key type")
end

local floor = tonumber(redis.call("GET", KEYS[2]) or "0")
local current = tonumber(redis.call("HGET", KEYS[1], "revision") or "0")
if not floor or not current then
    return redis.error_reply("corrupt stored revision")
end

if incoming < floor or incoming < current then
    return 0  -- Từ chối kết quả stale/ghi lùi.
end

redis.call("HSET", KEYS[1],
    "revision", ARGV[1], "payload", ARGV[2])
redis.call("PEXPIRE", KEYS[1], ttl)
return 1
```

Script trả `1` khi ghi được và `0` khi phiên bản đến muộn không đáp ứng điều kiện. Việc ghi hash và TTL là một phần của cùng thao tác script so với lệnh client khác.

**Những giới hạn phải được thiết kế riêng:**

- `floor` không tự tăng: writer phải nâng nó khi một revision mới đã được commit và cần invalidation; tăng theo quy tắc **không bao giờ giảm**.
- Nếu `floor` mất do TTL, eviction hoặc failover, loader cũ có thể lại được chấp nhận. Không tự đặt TTL ngắn cho fence khi công việc cũ còn có thể hoàn tất.
- Có **khoảng hở sau DB commit, trước khi Redis nhận floor mới**; script không tự nhìn thấy dữ liệu mới ở database. Muốn bảo đảm mạnh hơn, cần giao thức read/write khác hoặc xử lý outage theo hợp đồng.
- `tonumber` trong Lua có giới hạn độ chính xác của số lớn; nếu revision vượt giới hạn nguyên có thể biểu diễn chính xác, cần cách so sánh/version encoding phù hợp.
- Script giả định kiểu dữ liệu entry là hash và floor là string, không dùng chung namespace với kiểu khác.
- Hai key phải thuộc cùng hash slot khi dùng Redis Cluster; dùng hash tag theo đúng thiết kế tránh dồn cả cluster vào một slot nóng.
- Kiểm tra version trong Redis vẫn **không tạo transaction nguyên tử giữa Redis và database**.

### 11.2. Nâng watermark và invalidate entry cũ

Một script riêng có thể thực hiện:

```lua
-- KEYS[1] = entry hash; KEYS[2] = floor string
-- ARGV[1] = newlyCommittedRevision
local nextRev = tonumber(ARGV[1])
if not nextRev or nextRev < 1 then
    return redis.error_reply("invalid revision")
end

local t1 = redis.call("TYPE", KEYS[1]).ok
local t2 = redis.call("TYPE", KEYS[2]).ok
if (t1 ~= "none" and t1 ~= "hash")
   or (t2 ~= "none" and t2 ~= "string") then
    return redis.error_reply("wrong key types")
end

local previous = tonumber(redis.call("GET", KEYS[2]) or "0")
local cached = tonumber(redis.call("HGET", KEYS[1], "revision") or "0")
if not previous or not cached then
    return redis.error_reply("corrupt revision metadata")
end

if nextRev > previous then
    redis.call("SET", KEYS[2], ARGV[1])
end
if cached > 0 and cached < nextRev then
    redis.call("DEL", KEYS[1])
end
return math.max(previous, nextRev)
```

Thao tác cập nhật floor và xóa entry thấp version được thực hiện **không bị client khác chen vào trong cùng Redis server**. Tuy nhiên, nếu DB vừa commit và event nâng floor chưa đến, reader vẫn có thể thấy entry cũ. Nếu nghiệp vụ cần **read-your-writes**, request có thể mang `minRequiredRevision` để chủ động từ chối bản cache thấp hơn ngay cả khi invalidation chưa lan truyền.

Với tải lớn, **cả hai script phải được xem là ví dụ giáo dục cần kiểm thử**, đặc biệt cho schema dữ liệu, overflow/version, key eviction, topology Redis, failover và luồng phối hợp writer. Không nên đưa chúng trực tiếp vào luồng thanh toán khi chưa chứng minh đầy đủ hợp đồng nhất quán.

## 12. Chọn đúng điểm đặt hàng rào nhất quán

```mermaid
sequenceDiagram
    participant L as Loader cũ
    participant DB as Database
    participant W as Writer
    participant R as Redis
    L->>DB: SELECT K (nhận revision 42)
    Note over L: Tạm dừng trước lúc publish
    W->>DB: UPDATE K -> revision 43, COMMIT
    W->>R: Nâng floor K = 43 và invalidate entry cũ
    L->>R: Lua publish revision 42
    R-->>L: 0 (bị fence từ chối)
    Note over R: Không đưa V42 trở lại cache sau khi floor 43 đã được áp dụng
```

Trong mô hình trên, Redis có thể ngăn ghi lùi **sau khi đã quan sát floor 43**. Nhưng cần hiểu ba thời điểm khác nhau:

1. **DB COMMIT:** nguồn có thẩm quyền đã có revision 43.
2. **Redis cập nhật floor/invalidation:** Redis bắt đầu biết revision 43.
3. **Các L1 Caffeine/reader khác cập nhật:** các JVM khác bắt đầu từ chối revision cũ.

Không có thao tác Lua nào ở Redis tự làm ba thời điểm này **đồng thời**. Nếu yêu cầu mạnh, cần xác định cửa sổ chênh lệch được phép, transactional outbox/event replay, session watermark hoặc tuyến đọc nguồn phù hợp. **Không bán “Lua atomic” như “toàn hệ thống linearizable”**.

## 13. Script nguyên tử nhưng không được rollback khi chạy lỗi

Đây là một nhầm lẫn đặc biệt nguy hiểm. Lua script không cho lệnh từ client khác chen giữa, nhưng Redis **không cung cấp rollback toàn bộ side effect của một script đã thực thi một phần** khi sau đó phát sinh lỗi runtime.

Ví dụ sai:

```lua
-- KEYS[1] là counter hợp lệ.
-- KEYS[2] có thể đang là string, không phải hash.
redis.call("INCR", KEYS[1])
redis.call("HSET", KEYS[2], "lastSeen", "yes") -- có thể WRONGTYPE
return 1
```

Nếu `INCR` đã tăng counter rồi `HSET` lỗi `WRONGTYPE`, không nên kỳ vọng Redis tự **giảm counter trở lại**. Client có thể nhận một lỗi script nhưng dữ liệu đã thay đổi.

**Cách giảm rủi ro:**

1. Kiểm tra **đủ key types**, tham số, giới hạn số lượng, điều kiện version **trước lệnh ghi đầu tiên**, trong phạm vi hợp lý.
2. Tránh nhiều thao tác ghi không liên quan trong một script; giữ invariant nhỏ và rõ.
3. Định nghĩa **idempotency** khi client có thể retry sau timeout hoặc không nhận phản hồi.
4. Dùng metric để nhận diện script error và quy trình repair cho kết quả từng phần có thể tồn tại.
5. Nếu cần transaction thực sự cho hai hệ thống (Redis + database), script không thể thay thế một giao thức đồng bộ/commit phù hợp.

Một phiên bản kiểm tra trước kiểu dữ liệu:

```lua
local counterType = redis.call("TYPE", KEYS[1]).ok
local hashType = redis.call("TYPE", KEYS[2]).ok

if (counterType ~= "none" and counterType ~= "string")
   or (hashType ~= "none" and hashType ~= "hash") then
    return redis.error_reply("unexpected key types")
end

-- Sau khi validate, vẫn phải chuẩn hóa số và dữ liệu phù hợp.
local previous = redis.call("GET", KEYS[1])
if previous and not tonumber(previous) then
    return redis.error_reply("invalid counter")
end

local nextValue = redis.call("INCR", KEYS[1])
redis.call("HSET", KEYS[2], "lastSeen", tostring(nextValue))
return nextValue
```

Ví dụ trên chỉ ngăn một số lỗi định dạng dễ biết; không chứng minh mọi lỗi tài nguyên/giới hạn/quota không thể xảy ra sau ghi. Khi yêu cầu tính đúng đắn cao, **đừng dựa vào rollback tự động không tồn tại**.

## 14. Script phải ngắn: nguyên tử có giá của nó

Lua script chạy trên Redis và làm các lệnh bên trong **không bị lệnh client khác chen vào**. Đổi lại, script quá dài có thể giữ máy chủ bận, khiến các request đọc/ghi của khách hàng khác phải đợi và đẩy p95/p99 lên cao.

### 14.1. Không đưa công việc nặng vào script

Tránh:

- Duyệt hàng triệu key hoặc các collection rất lớn trong một lần gọi.
- Xử lý JSON lớn hoặc tính toán đắt bằng Lua thay vì chuẩn bị dữ liệu ở ứng dụng.
- Viết vòng lặp không có giới hạn theo input do client quyết định.
- Gọi một script cho **mỗi phần tử trong một batch khổng lồ** mà không xem xét chi phí network/CPU.
- Cài quá nhiều logic nghiệp vụ khó kiểm thử vào một script Redis đơn lẻ.

Chọn các script nhỏ như **compare-and-delete**, **compare-and-put**, **counter + TTL**, **kiểm tra token/fence**, với số key và độ phức tạp được giới hạn.

### 14.2. Nếu script chạy quá lâu?

Redis có cơ chế phát hiện script lâu/chậm và các công cụ chẩn đoán phù hợp với phiên bản đang chạy. Khi script đã thực hiện ghi dữ liệu, **không nên giả định có thể hủy nó một cách an toàn bằng một lệnh kill rồi hoàn tác toàn bộ thay đổi**. Giới hạn công việc ngay từ thiết kế đáng tin hơn việc dựa vào “kill script” lúc xảy ra sự cố.

Nếu Redis bị bão hòa CPU bởi script, cache vốn dùng để **giảm độ trễ** lại thành nguyên nhân làm toàn bộ service chậm. Theo dõi `SLOWLOG`, độ trễ Redis, CPU và tỷ lệ timeout script, bên cạnh thời gian xử lý business.

## 15. `EVAL`, `EVALSHA` và Redis Functions

Có ba cách thường gặp để thực thi logic phía Redis:

| Cách | Cơ chế | Sử dụng khi |
| --- | --- | --- |
| `EVAL script numkeys keys args` | Gửi mã script trực tiếp cùng lời gọi | Minh họa, script ngắn hoặc thư viện quản lý mã |
| `EVALSHA sha numkeys keys args` | Gọi mã script đã được server nhận diện qua SHA | Ứng dụng gọi script nhiều lần, giảm gửi lại source |
| Redis Functions / `FCALL` | Đăng ký thư viện function do Redis quản lý theo cơ chế hỗ trợ | Cần quản lý logic phía máy chủ như một thư viện, có quy trình triển khai/version |

### 15.1. Script cache không phải bộ nhớ bền vững cho ứng dụng

`EVALSHA` có thể gặp `NOSCRIPT` nếu Redis server đang xử lý không có SHA tương ứng, chẳng hạn sau restart/failover hoặc cache script bị dọn theo chính sách/version. Client cần có cách **đăng ký lại/gọi `EVAL`** theo hợp đồng thư viện, không trả HTTP 500 vô hạn chỉ vì server chưa có mã.

`SCRIPT LOAD` tải script vào server script cache và trả SHA; nó **không chạy script**, nên việc “load thành công” không kiểm chứng kết quả nghiệp vụ.

### 15.2. Version và triển khai script

Nếu thay đổi cấu trúc hash hoặc thêm floor key:

1. Version hóa nội dung Lua **cùng mã ứng dụng** dùng nó.
2. Giữ tương thích khi pod cũ và pod mới cùng chạy trong rolling deploy, hoặc tách namespace.
3. Kiểm thử script với dữ liệu cũ, key thiếu, type sai và TTL bất thường.
4. Thêm metric theo **script name/version** có cardinality nhỏ.
5. Chuẩn bị xử lý `NOSCRIPT` và retry có kiểm soát; không sinh tên script/key từ input người dùng không xác thực.

**Không ghép chuỗi user input trực tiếp vào mã Lua** mỗi request; truyền dữ liệu qua `ARGV` và tên key được xác nhận qua `KEYS`. Cách này giảm lỗi escape/injection và giúp nội dung script ổn định để cache theo SHA.

### 15.3. Redis Functions không tự giải quyết giao dịch xuyên nguồn

Đưa Lua vào Redis Functions thay vì `EVAL` giúp quản lý vòng đời logic trong Redis theo một cách khác; **không** biến cập nhật Redis thành transaction nguyên tử với PostgreSQL/MySQL hoặc giữ mọi replica đồng thời cập nhật khi mạng chia cắt.

## 16. Redis Cluster: mọi key liên quan phải nằm trong ranh giới được hỗ trợ

Redis Cluster phân bố key theo **hash slot**. Một script cần chạm hai key không nên giả định có thể đọc key trên một shard rồi ghi key trên shard khác như một transaction Redis duy nhất.

Ví dụ key chưa đảm bảo cùng slot:

```text
product:SKU-42:entry
product:SKU-42:floor
```

Hai key có thể vào các slot khác nhau. Nếu cần thao tác nhiều-key nguyên tử trên Redis Cluster, thiết kế hash tag nhất quán:

```text
product:{tenant-A:SKU-42}:entry
product:{tenant-A:SKU-42}:floor
product:{tenant-A:SKU-42}:lock
```

Phần bên trong `{...}` được dùng để xác định slot theo cơ chế hash tag Redis Cluster. Các key cùng tag sẽ có cùng slot và có thể tham gia những thao tác nhiều-key được cluster hỗ trợ.

### 16.1. Không dùng hash tag chung cho toàn bộ hệ thống

Không nên đặt tất cả khóa dưới `{products}` chỉ để mọi script có thể thao tác nhiều khóa: điều đó có thể dồn toàn bộ tải và bộ nhớ của mọi sản phẩm vào **một slot**, gây hot shard và làm mất lợi ích phân tán.

Chọn tag theo **đơn vị phải cập nhật nguyên tử**: ví dụ tenant + product ID khi entry/floor/lock của một sản phẩm là nhóm cần tương tác. Nếu nghiệp vụ muốn transaction qua nhiều sản phẩm ở các slot khác nhau, phải **thiết kế lại ranh giới dữ liệu hoặc dùng nguồn điều phối khác**; Redis không cung cấp một transaction nguyên tử toàn cluster cho các shard độc lập bằng một `EVAL` thông thường.

### 16.2. `WATCH/MULTI/EXEC` cũng có giới hạn cluster

Không chỉ Lua, transaction Redis nhiều khóa cũng cần nằm trong phạm vi được cluster/node hỗ trợ. **Không dùng một Redis connection tới node A để WATCH key nằm ở node B rồi cho rằng được bảo vệ đồng thời.** Client cluster-aware cần định tuyến đúng slot và xử lý redirect/failover.

### 16.3. Redis hash slot không phải khóa bảo mật

Đặt `tenant-A` vào key/tag chỉ giúp phân bố hoặc định danh. Nó **không tự xác thực** tenant, không ngăn application dùng key của tenant khác và không thay ACL. Kiểm tra quyền truy cập và chuẩn hóa key vẫn phải thực hiện ở service/adapter trước khi gọi script.

## 17. Java/Spring Data Redis: gọi script theo một contract rõ ràng

Trong Spring Data Redis, có thể thực thi Lua qua `StringRedisTemplate`/`RedisTemplate` và `RedisScript`. Ví dụ một **service wrapper** dùng script compare-and-delete:

```java
import java.util.List;
import java.util.Objects;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.data.redis.core.script.DefaultRedisScript;
import org.springframework.stereotype.Service;

@Service
public class RedisLeaseService {
    private static final String UNLOCK_LUA = """
        if redis.call('GET', KEYS[1]) == ARGV[1] then
            return redis.call('DEL', KEYS[1])
        end
        return 0
        """;

    private final StringRedisTemplate redis;
    private final DefaultRedisScript<Long> unlockScript;

    public RedisLeaseService(StringRedisTemplate redis) {
        this.redis = redis;
        this.unlockScript = new DefaultRedisScript<>();
        this.unlockScript.setScriptText(UNLOCK_LUA);
        this.unlockScript.setResultType(Long.class);
    }

    public boolean releaseIfOwned(String lockKey, String ownerToken) {
        Objects.requireNonNull(lockKey);
        Objects.requireNonNull(ownerToken);

        Long deleted = redis.execute(
            unlockScript,
            List.of(lockKey),
            ownerToken
        );
        return Long.valueOf(1L).equals(deleted);
    }
}
```

Mã ví dụ dùng Java hỗ trợ text block và đã cấu hình Spring Data Redis, serializer string. Script chỉ giải phóng lock khi token trùng; **không** cấp lock và **không** tạo fencing cho thao tác ghi tới database. Khóa/token phải được tạo và validate từ service đáng tin, không để client tùy ý xóa lock của người khác.

### 17.1. Vì sao nên tạo script object một lần?

Không cần tạo `DefaultRedisScript` mới mỗi request. Giữ script được quản lý như một thành phần có phiên bản, test riêng, và dùng client/framework hỗ trợ `EVALSHA` cùng fallback khi cần. Gọi `execute` có thể trả `null` trong một số chế độ/đường thực thi; service cần xác định rõ hợp đồng xử lý kết quả.

### 17.2. Khi dùng RedisTemplate và dữ liệu không phải string

`RedisTemplate<K,V>` có serializer cho key, value và hash field/value. Nếu Lua mong `ARGV[1]` là **chuỗi revision**, nhưng template serialize bằng JDK serialization hoặc định dạng JSON khác, script có thể nhận bytes không phải số/nguyên dạng. **Phải nhất quán serializer với contract Lua**, nhất là khi dùng `StringRedisTemplate` cho string metadata và Lua hash fields.

Một wrapper phù hợp có thể:

1. Validate `tenantId`, `sku`, revision và TTL;
2. Tạo entry/floor key cùng hash tag;
3. Serialize payload bằng format/schema đã version;
4. Gọi Redis script;
5. Phân biệt `1=published`, `0=stale rejection` và exception;
6. Ghi metric riêng mà không log payload nhạy cảm;
7. Chỉ trả dữ liệu theo **freshness contract** của request.

### 17.3. `@Cacheable` không thay thế compare-and-set

`@Cacheable`, `@CachePut` và `@CacheEvict` cung cấp abstraction caching, nhưng **không tự kiểm tra revision của payload**, không tự dùng transaction Redis nhiều-key và không làm việc với database như một atomic transaction xuyên hai hệ thống.

Khi ứng dụng cần **CAS theo revision** ở Redis, nên tạo một adapter/service chuyên trách với Lua hoặc `WATCH`, rồi tích hợp vào đường cache theo cách có thể kiểm thử. Đặc biệt, `@Cacheable(sync = true)` không phải distributed lock với fencing giữa mọi replica.

## 18. Redis transaction so với transaction Spring/database

Giả sử nghiệp vụ cập nhật database rồi invalidates Redis:

```text
T1: SQL UPDATE product SET revision=43
T2: SQL COMMIT
T3: Redis Lua nâng floor=43, invalidate bản cache cũ
```

Nếu Redis không truy cập được ở T3, **SQL COMMIT ở T2 đã xảy ra**. Không thể gọi `DISCARD` hay một Lua script để rollback SQL đã commit.

Tương tự, nếu chạy Redis `MULTI/EXEC` trước rồi database transaction rollback, trạng thái Redis có thể đã thay đổi trong khi nguồn chưa commit. Vì vậy cần **thiết kế thứ tự và khả năng phục hồi**:

- **Invalidate sau commit** đối với cache-aside, tránh loader đọc bản DB cũ giữa lần xóa trước commit.
- **Transactional outbox** khi cần không đánh mất ý định invalidation nếu process chết sau DB commit.
- **Version/generation fence** khi loader cũ có thể ghi lại bản cache.
- **Idempotent event handler** để event được gửi lại hoặc đến sai thứ tự không hạ revision.
- **Read-your-writes/minRevision** tại request khi nghiệp vụ không chấp nhận đọc lùi trong lúc event chưa đến.

### 18.1. `@Transactional` không tạo tính nguyên tử xuyên Redis và SQL

Một method Spring gắn `@Transactional` không mặc nhiên tạo một transaction hai pha bảo đảm commit cả SQL database và Redis. Spring Cache có thể có các cơ chế trì hoãn thao tác cache đến mốc transaction trong một số cấu hình, nhưng điều đó **không tương đương** với distributed transaction có rollback nguyên tử. Cần kiểm tra cache manager, transaction synchronization và chiến lược xử lý lỗi cụ thể.

## 19. Lỗi mạng: không nhận phản hồi không chắc là lệnh chưa chạy

Khi client gửi `EVAL`, `EXEC` hoặc `SET NX` rồi timeout, có ít nhất hai khả năng:

1. Lệnh **chưa chạy** vì kết nối lỗi trước khi tới Redis.
2. Lệnh **đã chạy** và đã thay đổi dữ liệu, nhưng phản hồi bị mất/đến quá deadline.

Trong trường hợp đó, **retry mù quáng** có thể lặp lại side effect. Ví dụ: script `INCR` chạy thành công nhưng client không nhận `1`; retry khiến counter tăng **hai lần**.

### 19.1. Thiết kế retry theo tính idempotent

| Thao tác | Retry cùng dữ liệu có an toàn không? | Ghi chú |
| --- | --- | --- |
| `SET K V` | Thường idempotent về **giá trị cuối**, không nhất thiết về TTL | Nếu `EX/PX` được đặt lại, thời điểm hết hạn có thể đổi |
| `DEL K` | Thường idempotent về trạng thái cuối trên một key độc lập | Nhưng nếu key bị xóa rồi owner mới tạo lại, DEL retry có thể xóa nhầm |
| `SET NX lock token PX` | Retry phải kiểm tra cùng token và trạng thái lease | Không suy từ timeout là chắc chắn không giữ lock |
| `INCR` | **Không** | Retry có thể cộng hai lần |
| Lua compare-and-put theo revision | Có thể idempotent về value nếu kiểm soát revision và payload | Gia hạn TTL hoặc side effect khác vẫn có thể không idempotent |
| Lua compare-and-delete theo token | Thường an toàn hơn DEL trần trong tranh chấp owner | Token chưa đủ cho fencing dữ liệu bên ngoài |
| `WATCH/MULTI/EXEC` | Tùy chuỗi lệnh và trạng thái sau timeout | Không được coi response timeout là abort được xác minh |

Khi yêu cầu **exactly-once theo request nghiệp vụ**, có thể dùng idempotency key và một bảng/record kết quả được bảo vệ **ngay tại nguồn có thẩm quyền**. Không tự khẳng định “dùng Lua nên mọi retry đúng một lần” nếu script không theo dõi request ID.

### 19.2. Connection pool và `WATCH`

Với transaction `WATCH`:

- Pin cùng connection từ WATCH đến EXEC/DISCARD;
- Không dùng lẫn connection đang ở trạng thái transaction cho request không liên quan;
- Khi exception, dọn transaction/watch trên connection nếu có thể hoặc bỏ connection không an toàn về pool;
- Không retry khi còn trạng thái phiên làm việc không rõ;
- Với cluster, định tuyến đúng node/slot và xử lý topology thay đổi.

Các thư viện Java có cách quản lý connection khác nhau; phải dùng API transaction phù hợp, không giả định gọi `multi()` rồi để framework đổi connection tùy ý.

## 20. Hiệu năng và chi phí: Lua giảm round trip, nhưng tăng công việc Redis

Hai loại chi phí thường đối nghịch:

**Client-side transaction optimistic**:

```text
WATCH -> GET -> (client so sánh) -> MULTI -> queue SET/EXPIRE -> EXEC
=> Nhiều lượt tương tác, có thể abort/retry nếu cạnh tranh.
```

**Lua**:

```text
EVALSHA script 2 keys, 3 args
=> Một lệnh gọi ở phía client; nhánh so sánh và ghi chạy trong Redis.
```

Lua có thể giảm round trip và tránh race check-then-set; nhưng script tốn CPU server và chặn xử lý các client khác trong thời gian chạy. Chọn giải pháp nên dựa vào:

- Số key/command mỗi thao tác và độ phức tạp của điều kiện;
- Tần suất tranh chấp trên cùng khóa hot;
- Network RTT giữa app và Redis;
- Redis server CPU, memory và độ trễ p95/p99;
- Chi phí retry của `WATCH` so với script execution;
- Khả năng quản lý/version script và kiểm soát lỗi;
- Có Redis Cluster nhiều shard không.

### 20.1. Pipelining khác transaction

Redis **pipelining** giúp gửi nhiều command mà không đợi phản hồi sau từng lệnh, giảm round trip. Nhưng **pipeline thông thường không tự đảm bảo nguyên tử** cho toàn bộ chuỗi: lệnh client khác có thể xen vào tùy cách Redis xử lý và thời điểm nhận lệnh.

| Công cụ | Giảm round trip? | Nhóm lệnh nguyên tử? | Điều kiện nghiệp vụ theo trạng thái hiện thời? |
| --- | --- | --- | --- |
| Lệnh `SET NX EX` | Có, một lệnh | Có | Chỉ điều kiện hỗ trợ sẵn |
| Pipeline nhiều lệnh | Có | **Không tự có** | Không theo trạng thái giữa lệnh |
| `MULTI/EXEC` | Có thể giảm số round trip nếu client hỗ trợ phù hợp | Có, trong phạm vi Redis server | Không rẽ nhánh theo kết quả được queue |
| `WATCH/MULTI/EXEC` | Thường nhiều round trip | Có tại `EXEC` nếu không abort | Client quyết định trước `MULTI` |
| Lua `EVAL/EVALSHA` | Có, một lệnh gọi | Có, trong phạm vi hỗ trợ | Có thể kiểm tra và quyết định trong Redis |

**Không vì muốn giảm latency mà biến mọi thao tác cache thành một script lớn.** Nếu chỉ cần khởi tạo key có TTL, `SET NX EX` thường là lựa chọn tốt hơn.

## 21. Quan sát vận hành Redis và script

Những chỉ số nên đo:

| Metric / nguồn | Ý nghĩa |
| --- | --- |
| `redis_command_duration` theo command family | p95/p99 của `SET`, `EVALSHA`, `EXEC` và GET |
| `redis_script_error_total` | Số lỗi Lua, sai kiểu dữ liệu, NOSCRIPT, lỗi quota |
| `redis_script_rejected_stale_total` | Số kết quả revision cũ bị Lua từ chối |
| `redis_watch_exec_aborted_total` | Tỷ lệ tranh chấp khiến transaction abort |
| `redis_script_calls_total` theo script version | Tần suất gọi các script trong mỗi vùng |
| `redis_slowlog_entries` | Script/command chậm cần phân tích |
| `redis_cpu_usage` / `command_latency_p99` | CPU bão hòa hoặc script kéo dài |
| `redis_cluster_crossslot_error_total` | Lỗi thiết kế key hash slot |
| `redis_connection_errors_total` | Timeout/network/failover, tránh nhầm lỗi với cache miss |
| `cache_hit_rate`, `db_origin_qps` | Script/caching có thực giảm tải nguồn không |
| `cache_stale_fill_blocked_total` | Bao nhiêu loader cũ bị fence ngăn |
| `cache_revision_mismatch_total` | Có trả bản cache không đáp ứng revision không |

Tên metric chỉ là **gợi ý**, không phải Redis/Spring mặc định xuất tất cả. Redis `INFO stats` có các counter như `keyspace_hits` và `keyspace_misses` của hoạt động Redis, nhưng **không nên coi đó là hit rate riêng của một cache region hoặc của Caffeine L1**.

### 21.1. Cảnh báo theo triệu chứng, không chỉ một tỷ lệ

Ví dụ:

```text
Nếu:
  EVALSHA p99 tăng mạnh
  và Redis CPU cao
  và số timeout tăng
=> Kiểm tra script mới triển khai, vòng lặp, key hot, SLOWLOG.

Nếu:
  WATCH abort tăng
  nhưng Redis CPU bình thường
=> Có thể tranh chấp trên cùng key, nên xét Lua hoặc đổi key design.

Nếu:
  Lua stale rejection tăng sau invalidation
  nhưng source QPS và response lỗi ổn định
=> Fencing có thể đang ngăn loader cũ một cách đúng đắn.
```

Không biến mọi stale rejection thành incident: đó có thể là **điều kiện bình thường và mong muốn** khi có nhiều loader. Kết hợp với độ trễ, lỗi request, database version và số retry.

## 22. Kiểm thử cạnh tranh và lỗi có thể tái tạo

Ưu tiên dùng **barrier/latch** để tạo thứ tự rõ ràng giữa các client; đừng chỉ chạy một vòng `sleep` ngẫu nhiên rồi kết luận thuật toán an toàn.

### 22.1. `SET NX` chỉ một client thắng

```text
Tạo 100 client đồng thời:
  SET test:owner token-i NX PX 3000

Assert:
  Chính xác một client nhận kết quả thành công
  khi chưa có expiration trong cửa sổ test.
  Các client còn lại không được coi như đã giữ lock.
```

Lưu ý: nếu test kéo dài quá TTL, có thể có client khác chiếm lock sau khi owner đầu hết hạn; test phải **khống chế thời gian và thời điểm phát lệnh** nếu muốn assert đúng một người thắng.

### 22.2. Race giữa `GET` và `SET`

```text
Client A đọc revision 41 rồi bị giữ.
Client B cập nhật revision 43.
Cho A tiếp tục cố publish revision 42.

Test baseline GET+SET:
  Có thể thấy cache bị ghi lùi 43 -> 42.

Test với Lua CAS/floor:
  Không cho phép revision 42 ghi đè 43.
```

### 22.3. Transaction `WATCH` bị tranh chấp

```text
A WATCH counter
A GET counter = 10
B INCR counter -> 11
A MULTI, queue SET counter=11, EXEC

Assert:
  EXEC của A abort/không áp dụng SET dựa trên snapshot cũ.
  A chỉ retry sau khi đọc lại.
```

### 22.4. Lua unlock không xóa lock owner mới

```text
A lấy lock K với token-A, lease ngắn.
Giả lập lease A hết hạn.
B lấy lock K với token-B.
A gọi script release(token-A).

Assert:
  script trả 0
  lock K vẫn mang token-B
  B có thể giải phóng với token-B.
```

### 22.5. Script lỗi sau thao tác ghi

```text
Chạy script test:
  INCR counter:test
  HSET key đang là STRING -> WRONGTYPE

Assert:
  client nhìn thấy lỗi runtime
  counter có thể đã tăng
  test ghi nhận rằng không có automatic rollback.
```

Chỉ chạy kịch bản phá lỗi trên **namespace/môi trường cô lập**; không đưa script cố tình lỗi vào Redis production.

### 22.6. Bảo vệ dữ liệu sau invalidation

```text
F1 đọc DB revision 42, dừng trước PUT.
Writer COMMIT revision 43 và tăng floor ở Redis.
F2 nạp revision 43.
F1 tiếp tục gọi Lua compare-and-publish.

Assert:
  F1 nhận trạng thái rejected
  cache không lùi từ 43 về 42
  không có future/lock cũ xóa nhầm trạng thái mới.
```

### 22.7. Test Redis Cluster hash slot

```text
Case đúng:
  product:{tenant-A:SKU-42}:entry
  product:{tenant-A:SKU-42}:floor
  -> cùng hash slot, script nhiều key hợp lệ.

Case sai:
  product:tenant-A:SKU-42:entry
  product:tenant-A:SKU-42:floor
  -> không được giả định luôn cùng slot.
```

Kiểm thử `CROSSSLOT` và chuyển hướng topology trên cluster **được cấp cho test**. Không dùng `FLUSHALL` hoặc phá cluster production chỉ để chứng minh kịch bản.

### 22.8. Test response bị mất sau commit

```text
Redis đã thực thi script INCR hoặc EXEC.
Network layer làm client không nhận phản hồi.
Client gửi retry theo policy.

Assert:
  Với thao tác non-idempotent, không được ngầm nhân đôi hiệu ứng.
  Có request ID/dedup hoặc query trạng thái đủ tin cậy để hòa giải.
```

### 22.9. Test multi-instance và mất Redis

- Nhiều pod cùng nạp một cache key: xác minh distributed lock/single-flight có giới hạn và fencing nếu cần.
- Redis mất kết nối lúc invalidation: DB đã commit thì không giả định Redis cũng commit; có outbox/catch-up khi yêu cầu.
- Redis failover: nếu primary đã ACK nhưng replica chưa đồng bộ, không hứa mạnh hơn bảo đảm của topology.
- Có Caffeine L1 + Redis L2: thao tác Lua trên L2 không tự xóa mọi L1 của JVM khác.

## 23. Sai lầm thường gặp và cách sửa

| Sai lầm | Rủi ro | Cách làm phù hợp |
| --- | --- | --- |
| `GET` rồi `SET` để “ghi nếu chưa tồn tại” | Client khác chen vào | Dùng `SET NX` |
| `SET` value rồi `EXPIRE` trong hai lệnh không có bảo vệ | Key có thể tồn tại không TTL nếu client chết | `SET EX/PX` hoặc transaction/script phù hợp |
| Cho rằng `SET XX` kiểm tra data revision | Ghi lùi version | `WATCH`/Lua với revision/floor |
| Dùng `MULTI` mà cần nhánh theo `GET` được queue | Không có kết quả để quyết định | WATCH trước MULTI hoặc Lua |
| Cho rằng `EXEC` rollback khi một lệnh `WRONGTYPE` | Dữ liệu sửa một phần | Validate và có quy trình repair |
| Retry `INCR` sau timeout không có idempotency | Đếm trùng | Dedup/request ID, reconciliation |
| Dùng `DEL` để unlock lease có TTL | Owner cũ xóa lock mới | Compare-token-and-delete bằng Lua |
| Xem token ngẫu nhiên là fencing token | Owner cũ vẫn ghi stale | Fencing/version ở điểm ghi |
| Lua dài hoặc duyệt khổng lồ | Chặn Redis, p99 xấu | Script nhỏ, bounded, đo SLOWLOG |
| Giấu tên Redis key trong `ARGV` | Vi phạm contract/key routing | Khai báo key qua `KEYS` |
| Script chạm key nhiều slot khác nhau trong Cluster | `CROSSSLOT`/không nguyên tử | Hash tag theo nhóm thao tác cần atomic |
| Gắn một hash tag chung cho mọi cache entry | Hot shard, thiếu phân tán | Tag theo tenant+object/group nhỏ |
| Không xử lý `NOSCRIPT` | Fail sau restart/failover | Client load/eval script khi cần |
| Dùng Lua để mong transaction DB+Redis | Sai về ranh giới commit | Outbox, invalidation sau commit, version guards |
| Floor revision có TTL quá ngắn | Loader cũ được ghi lại sau fence mất | Giữ/khôi phục watermark theo lifecycle đúng |
| Coi Redis command error là cache miss | Đẩy quá tải xuống DB | Phân loại network/timeout, backpressure |
| Chỉ xem Redis `keyspace_hits` | Không thấy L1, dữ liệu stale hoặc script error | Quan sát từng tầng, source và correctness |

## 24. Tự kiểm tra và bài tập

**Câu 1.** Vì sao `EXISTS K` rồi `SET K V` trong hai round trip không tương đương `SET K V NX`?

**Câu 2.** Khi dùng `SET K V`, TTL đang có có luôn được giữ nguyên không? Muốn giữ TTL cần chọn tùy chọn nào?

**Câu 3.** `MULTI/EXEC` đảm bảo điều gì? Một lệnh trong `EXEC` lỗi `WRONGTYPE` có rollback các lệnh đã thành công trước đó không?

**Câu 4.** Một client đã gửi `WATCH K`, đọc revision 41, client khác cập nhật K thành revision 43. Client đầu `EXEC` transaction ghi 42 sẽ như thế nào?

**Câu 5.** Tại sao không thể dùng kết quả `GET` được queue **bên trong `MULTI`** để viết `if` trong chương trình rồi thêm lệnh theo nhánh?

**Câu 6.** Vì sao Lua script có thể làm compare-and-put nguyên tử nhưng không tự tạo giao dịch nhất quán với database nguồn?

**Câu 7.** Owner A giữ lock có TTL, lease hết hạn, B giữ lock mới. Điều gì sai nếu A gửi `DEL lock`? Script cần điều kiện gì?

**Câu 8.** Có đủ an toàn không nếu lock được mở bằng compare-token-delete nhưng A tiếp tục ghi dữ liệu cũ sau khi lease hết hạn? Cần biện pháp gì thêm?

**Câu 9.** Lua `INCR` xong rồi `HSET` gặp `WRONGTYPE`. Counter đã tăng có tự trở lại giá trị cũ không?

**Câu 10.** Trong Redis Cluster, vì sao `product:{SKU-42}:entry` và `product:{SKU-42}:floor` là nhóm key phù hợp hơn cho script nhiều key so với key không dùng hash tag?

**Câu 11.** Nếu `EVALSHA` trả `NOSCRIPT` sau failover, ứng dụng nên làm gì? Có nên coi toàn bộ Redis đã mất dữ liệu cache không?

**Câu 12.** `SET NX` có chặn loader cũ ghi revision 42 sau khi writer commit 43 và xóa cache không?

**Câu 13.** Client timeout sau `EXEC`. Có thể chắc transaction chưa chạy không? Nếu thao tác không idempotent, cần gì?

**Câu 14.** Tại sao một script lặp qua 500.000 key có thể làm hệ thống chậm hơn dù chỉ một round trip?

**Câu 15.** `@Transactional` và một `EVAL` Redis được gọi trong cùng method Spring có bảo đảm rollback nguyên tử cả SQL và Redis không?

### Đáp án gợi ý

1. Client khác có thể tạo hoặc thay khóa giữa hai lệnh; `SET NX` kiểm tra và ghi trong cùng lệnh.
2. **Không.** `SET` thông thường có thể xóa TTL cũ; dùng `KEEPTTL` khi hợp đồng yêu cầu giữ.
3. Nhóm lệnh được thực thi liên tục trong Redis tại `EXEC`, không xen lệnh client khác; **không** tự rollback lệnh đã chạy thành công khi lệnh sau lỗi runtime.
4. `EXEC` **abort**, không được ghi revision 42 dựa trên snapshot đã bị thay; phải đọc lại và xử lý tranh chấp.
5. Các lệnh trong MULTI trả `QUEUED`; client không biết kết quả GET đến khi EXEC.
6. Lua chỉ có ranh giới nguyên tử trên Redis server/slot hỗ trợ, không có quyền điều phối transaction DB bên ngoài.
7. A có thể xóa lock của B; script phải so sánh token đang lưu với token A và chỉ DEL khi khớp.
8. **Chưa đủ.** Cần fencing token hoặc data revision/version guard tại nơi ghi để chặn owner cũ.
9. **Không.** Redis Lua không tự rollback side effect đã xảy ra trước lỗi.
10. Cùng hash tag tạo cùng hash slot, cho phép thao tác nhiều-key trong phạm vi được cluster hỗ trợ.
11. Tải lại script hoặc dùng cơ chế fallback EVAL có kiểm soát; `NOSCRIPT` chỉ báo server chưa có mã script đã cache, không tự chứng minh keyspace đã mất.
12. **Không.** Sau khi key bị xóa, loader cũ có thể thắng NX. Cần floor/version fence.
13. **Không.** Lệnh có thể đã thực thi nhưng phản hồi bị mất. Cần idempotency hoặc reconciliation có thẩm quyền trước retry.
14. Script nguyên tử chạy trong Redis và chiếm thời gian xử lý, khiến các command khác chờ dù client chỉ gửi một lệnh.
15. **Không.** Đây là hai hệ thống commit riêng; cần thiết kế outbox/invalidation và nhất quán phù hợp.

## 25. Checklist trước production

- [ ] Xác định **invariant** cần giữ cho mỗi vùng cache: tồn tại, revision, ownership, TTL hay snapshot.
- [ ] Ưu tiên lệnh Redis có điều kiện sẵn (`SET NX/XX EX/PX`, `GETDEL`) trước khi tự viết script.
- [ ] Không dùng chuỗi `GET`-rồi-`SET` cho điều kiện cần nguyên tử nếu có concurrent writer.
- [ ] Với `WATCH/MULTI/EXEC`, giữ **cùng connection**, xử lý abort/retry có giới hạn và lỗi response mơ hồ.
- [ ] Không giả định `EXEC` hoặc Lua tự rollback khi lỗi runtime sau khi đã ghi.
- [ ] Mọi Lua script có contract `KEYS/ARGV`, validate input/key type và version.
- [ ] Không chạm nhiều slot Redis Cluster trong một script/transaction đòi nguyên tử.
- [ ] Hash tag phân vùng theo nhóm object cần atomic, không gom mọi key vào một hot slot.
- [ ] Script được version hóa, test, theo dõi `NOSCRIPT` và quản lý deployment.
- [ ] Không làm network/CPU workload dài, vòng lặp không giới hạn trong Lua.
- [ ] Lua lock release kiểm tra token; tài nguyên ghi có fencing/version guard nếu cần.
- [ ] Có TTL thích hợp cho cache entry và vòng đời fence/lease không bị mất bất ngờ.
- [ ] Cache write sau DB commit có invalidation/outbox/replay khi yêu cầu consistency.
- [ ] Retry có idempotency, deadline, backoff/jitter và giới hạn tải nguồn.
- [ ] Test tranh chấp đồng thời, WRONGTYPE, response lost, Redis failover và cluster hash slot.
- [ ] Dashboard có latency Redis, script error, transaction abort, cache stale rejection và DB/source QPS.
- [ ] Có đường fail-safe khi Redis lỗi; không biến mọi lỗi cache thành DB stampede.

**Kết luận:** Với **DATA_CACHING**, Redis cung cấp nhiều mức bảo vệ tính đúng đắn: **lệnh điều kiện** cho trường hợp đơn giản, **`WATCH/MULTI/EXEC`** cho optimistic concurrency, và **Lua script** cho điều kiện phức tạp cần kiểm tra/ghi ở phía server trong một thao tác nguyên tử. Chúng giúp tránh race khi ghi cache, giữ TTL, mở khóa đúng chủ sở hữu và ngăn nạp dữ liệu cũ sau invalidation. Nhưng mọi bảo đảm đều có **phạm vi**: Redis script không rollback tự động, không tự tạo giao dịch xuyên database, không loại bỏ vấn đề failover/mạng và có thể gây nghẽn nếu chạy quá lâu. Chọn cơ chế nhỏ nhất giữ được invariant, kiểm thử race thực, thiết kế version/fencing và đo cả hiệu năng lẫn độ mới của dữ liệu là cách dùng Redis an toàn cho cache phân tán.
