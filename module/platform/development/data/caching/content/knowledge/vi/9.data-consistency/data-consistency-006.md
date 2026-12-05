# Cuộc đua giữa hai lần cập nhật cùng một khóa

## 1. Bối cảnh: hai thao tác cùng sửa một dữ liệu, cache nào sẽ thắng?

Trong chương **Nhất quán dữ liệu** của module **DATA_CACHING**, một tình huống khó là **hai thao tác cập nhật cùng một khóa dữ liệu xảy ra gần như đồng thời**. Mỗi thao tác có thể thành công ở một thời điểm khác nhau tại database, Redis và Caffeine. Kết quả cuối cùng mà người dùng thấy không nhất thiết trùng với trạng thái mới nhất của nguồn chân lý.

Ví dụ sản phẩm `P123` tại tenant `42` có giá ban đầu 100.000 VND. Hai người quản trị cùng gửi yêu cầu:

- **Writer A** muốn đổi giá thành **110.000 VND**.
- **Writer B** muốn đổi giá thành **120.000 VND**.

Nếu B hoàn tất ghi database sau A, giá cuối trong database có thể là 120.000 VND. Nhưng A bị chậm khi cập nhật Redis, rồi ghi giá 110.000 VND **sau** B. Cache khi ấy chứa bản cũ hơn database dù cả hai lệnh ghi cache đều trả thành công.

Trong DATA_CACHING, mục tiêu không chỉ là tăng hit ratio và giảm tải nguồn, mà còn phải kiểm soát **tính đúng đắn, độ mới và dung lượng**. Các vấn đề này liên quan đến cache key, TTL, eviction, invalidation, chống cache stampede, Caffeine, Redis và Spring Cache, nhưng không công cụ đơn lẻ nào tự loại bỏ mọi race condition.

Sau bài học, bạn có thể:

1. Phân biệt **lost update tại database**, **stale overwrite tại cache**, và **read–invalidate–put race**.
2. Định nghĩa thứ tự cập nhật bằng **revision/version** có nguồn gốc đáng tin cậy, thay vì dựa vào tốc độ request hoặc timestamp của client.
3. Thực hành **optimistic locking**, cập nhật cache có điều kiện, invalidation sau commit và xử lý event sai thứ tự.
4. Hiểu giới hạn của thao tác nguyên tử trong **một JVM**, một Redis instance hoặc một DB transaction so với tính nhất quán **xuyên hệ thống**.
5. Thiết kế kiểm thử đồng thời có thứ tự xác định và quan sát trường hợp giá trị cũ quay trở lại cache.
6. Chọn mức bảo đảm phù hợp với **giá hiển thị, giá chốt đơn, tồn kho và dữ liệu ít nhạy cảm**.

## 2. Bốn khái niệm phải tách bạch

Một cuộc đua cùng key có thể xuất hiện ở nhiều lớp. Gọi `K = product:tenant:42:P123` là logical cache key.

| Hiện tượng | Nơi xảy ra | Ví dụ | Biện pháp chính |
| --- | --- | --- | --- |
| **Lost update** | Database/nguồn chân lý | A và B cùng đọc version 10, lần ghi B vô tình đè kết quả A mà không nhận biết xung đột | Optimistic lock, compare-and-set, transaction hoặc serialize ghi theo khóa |
| **Stale cache overwrite** | Redis/Caffeine/cache value | DB đã ở version 12 nhưng phép điền cache version 11 tới muộn và đè version 12 | Conditional publish theo revision, fencing hoặc versioned key |
| **Read–invalidate–put** | Đường đọc và đường invalidation | Loader đọc version 11, writer commit 12 và evict, loader 11 điền lại entry sau evict | Revision watermark/epoch, conditional publish, versioned key hoặc giới hạn stale rõ ràng |
| **Out-of-order events** | Broker/consumer/cache update | Event version 12 được áp dụng trước event version 11 | Idempotency, kiểm tra version, key theo aggregate và xử lý thứ tự |

**Không đánh đồng sự kiện hoàn thành cuối với dữ liệu mới nhất.** Thời điểm một request trả HTTP 200, thời điểm DB commit, thời điểm event được publish và thời điểm Redis `SET` hoàn tất là bốn mốc khác nhau.

Một **cache hit** không bảo đảm data freshness; TTL chưa hết cũng không bảo đảm giá trị phù hợp với revision mới nhất. Ngược lại, cache miss/eviction có thể xảy ra dù database chẳng thay đổi.

### 2.1. Thế nào là “hai lần cập nhật”?

Trong hệ thực tế, hai writer có thể là:

- Hai HTTP request cùng sửa một sản phẩm hoặc cấu hình.
- Một API cập nhật giá và một job nhập giá theo lịch.
- Hai consumer xử lý các event của cùng entity nhưng chạy trên hai pod.
- Một request nạp cache từ database và một tác vụ refresh cache chạy song song.
- Một request sửa tồn kho và một worker retry thao tác cũ.

Cần chỉ rõ **đơn vị cạnh tranh**: cùng product ID, cùng tenant + product ID, cùng price segment, hay một kết quả search phụ thuộc nhiều sản phẩm? Logical key phải bao gồm các chiều làm thay đổi dữ liệu; nếu key sai, mọi biện pháp concurrency phía sau đều có thể giữ nhầm dữ liệu.

## 3. Timeline 1: database đúng, Redis sai do cập nhật cache tới muộn

Giả sử DB dùng transaction để xác định thứ tự commit. A commit version 11 trước, B commit version 12 sau. Cả hai writer đều chủ động cập nhật Redis bằng `SET` vô điều kiện.

~~~mermaid
sequenceDiagram
    participant A as Writer A
    participant B as Writer B
    participant D as Database
    participant R as Redis
    A->>D: COMMIT price=110000, version=11
    Note over A: Bị trì hoãn trước Redis SET
    B->>D: COMMIT price=120000, version=12
    B->>R: SET K = (v12, 120000)
    R-->>B: OK
    A->>R: SET K = (v11, 110000)
    R-->>A: OK
    Note over R: Cache là v11, database là v12
~~~

Hai lệnh `SET` ở Redis **đều có thể nguyên tử riêng lẻ**, nhưng thứ tự Redis nhận lệnh không phản ánh thứ tự commit của database. `SET` cuối cùng thắng về mặt lưu trữ; nó có thể là giá trị **cũ hơn về nghiệp vụ**.

Đây là ví dụ rất quan trọng: **atomic write không đồng nghĩa latest-value correctness**. Muốn giữ version mới nhất, phải cung cấp thông tin thứ tự hợp lệ và **kiểm tra điều kiện tại điểm ghi**, không chỉ hy vọng request mới hơn sẽ đến sau.

### 3.1. Vì sao timestamp client không giải quyết được?

Giả sử A gửi request lúc 09:00:00, B gửi lúc 09:00:01. Request A có thể commit trước hoặc sau B tùy lock, retry và thời gian xử lý. Đồng hồ các máy có thể lệch, timestamp có độ phân giải không đủ, và event cũ có thể được replay.

Do đó:

- **Thời gian request bắt đầu** không phải thứ tự commit.
- **Thời gian response trả về** không phải thứ tự commit.
- **Timestamp trong payload do client cung cấp** không phải revision đáng tin.
- Timestamp server có thể giúp đo latency, nhưng không nên được xem là trình tự cập nhật duy nhất nếu hệ thống chưa có bảo đảm thích hợp.

Một **revision tăng đơn điệu do nguồn chân lý quản lý** thường hữu ích hơn để nhận biết bản nào mới hơn cho **cùng aggregate**.

## 4. Timeline 2: lost update xảy ra ngay tại database

Trước khi bàn về cache, phải ngăn mất cập nhật ở nguồn.

Giả sử tồn kho có `available = 10`, version 7. Hai yêu cầu đồng thời bán hàng:

~~~text
Writer A đọc: available=10, version=7
Writer B đọc: available=10, version=7
A tính 10-2 = 8
B tính 10-3 = 7
A ghi available=8
B ghi available=7
Kết quả DB cuối = 7, nhưng đã có hai lần bán tổng cộng 5 đơn vị.
Kết quả đúng về số học phải là 5 nếu cả hai giao dịch hợp lệ.
~~~

Nếu hệ thống dùng mô hình “đọc–sửa trong ứng dụng–ghi đè” mà không phát hiện xung đột, kết quả một thao tác có thể mất. **Invalidation cache không thể sửa một database vốn đã chứa kết quả sai.**

### 4.1. So sánh và cập nhật theo version

Một mẫu SQL **optimistic compare-and-set**:

~~~sql
UPDATE inventory
SET available = :newAvailable,
    version = version + 1
WHERE tenant_id = :tenantId
  AND sku = :sku
  AND version = :expectedVersion;
~~~

Nếu A cập nhật hàng ở version 7 và thành công, database tăng thành version 8. B cũng dùng expectedVersion 7 nên lệnh update **không khớp hàng nào** (nếu A đã commit và không có cơ chế isolation khác khiến lệnh thất bại theo cách khác). Khi số hàng bị tác động khác 1, ứng dụng báo conflict hoặc đọc lại và tính toán lại theo nghiệp vụ.

**Không retry bằng cách ghi lại nguyên `newAvailable=7`** vừa tính từ phiên bản cũ, vì sẽ tái tạo lỗi. Với thao tác giảm tồn kho, có thể cần update nguyên tử ở database theo delta và điều kiện không âm:

~~~sql
UPDATE inventory
SET available = available - :quantity,
    version = version + 1
WHERE tenant_id = :tenantId
  AND sku = :sku
  AND available >= :quantity;
~~~

Khi chạy trong hệ RDBMS/transaction phù hợp, phép tính theo hàng được database kiểm soát đồng thời; ứng dụng phải kiểm tra số hàng cập nhật, định nghĩa xử lý khi hết hàng và idempotency cho retry đặt hàng. Không coi đoạn SQL này thay thế toàn bộ transaction liên quan thanh toán/đơn hàng.

### 4.2. Lock bi quan so với optimistic lock

| Phương án | Ý tưởng | Khi hợp lý | Điều phải chú ý |
| --- | --- | --- | --- |
| Optimistic version | Ghi nếu version vẫn đúng | Đọc nhiều, xung đột tương đối ít | Bắt conflict, retry có điều kiện, không ghi giá trị tính từ dữ liệu cũ |
| Row lock/`SELECT ... FOR UPDATE` | Serialize những writer tranh cùng hàng | Xung đột cao, thao tác ngắn | Lock wait, deadlock, timeout, transaction dài |
| Atomic SQL update | Dùng phép toán trực tiếp trên hàng có điều kiện | Counter, tồn kho, trạng thái đơn giản | Kiểm tra invariant và side effects khác |
| Queue/partition theo key | Gom writer của cùng entity về một luồng xử lý logic | Sự kiện có thể tuần tự hóa theo aggregate | Queue backlog, replay, consumer failover, đảm bảo DB vẫn đúng |

Các mức isolation của database cũng ảnh hưởng cách xuất hiện conflict. Không mặc định `@Transactional` với isolation mặc định sẽ chặn mọi lost update; phải hiểu truy vấn và phương thức cập nhật thực tế.

## 5. Định nghĩa bất biến trước khi chọn kỹ thuật

Khi có hai writer, hãy viết rõ điều hệ thống bắt buộc giữ:

1. **DB là nguồn chân lý.** Trạng thái cuối phải tuân theo transaction và invariant nghiệp vụ.
2. **Version có ý nghĩa theo aggregate.** Ví dụ version 12 của `P123` mới hơn version 11 của cùng `P123`; không tự so sánh version của hai sản phẩm khác nhau.
3. **Không công bố dữ liệu chưa commit** trong shared cache nếu nó có thể bị đọc như dữ liệu đã xác nhận.
4. **Không cho cache đi lùi một cách trái policy.** Nếu cache đã chứa version 12, update version 11 tới muộn không được thay thế version 12.
5. **Giải quyết trường hợp key trống.** Nếu key bị evict/expire hoặc vừa bị `DEL`, việc không thấy version hiện tại **không** chứng minh snapshot cũ được phép điền.
6. **Ngữ nghĩa retry rõ ràng.** Retry phải phân biệt một request bị gửi hai lần với hai thay đổi nghiệp vụ hợp lệ.
7. **Giới hạn stale đo được.** Với dữ liệu hiển thị được phép cũ, xác định budget; với giao dịch không chấp nhận stale, kiểm tra nguồn chân lý tại điểm quyết định.

Một invariant mong muốn cho **cache entry liên tục tồn tại** là: khi thấy version mới hơn, không cho thao tác update cũ làm entry lùi lại. Nhưng nếu entry biến mất giữa các lần so sánh, cần cơ chế bảo vệ **ngoài chính entry đó**. Vì thế không thể chứng minh đúng chỉ bằng việc “so sánh với giá trị cache đang có”.

## 6. Ghi nguồn trước, công bố cache sau commit

Một mẫu thiết kế an toàn hơn “ghi cache rồi ghi DB” là:

~~~text
1. Validate request và quyền ghi.
2. Mở transaction DB.
3. Kiểm tra version/xung đột; ghi dữ liệu nghiệp vụ.
4. Ghi bản ghi outbox trong cùng transaction nếu cần event đáng tin.
5. COMMIT thành công.
6. Sau commit: consumer invalidates hoặc publish value có kiểm tra revision.
7. Request kế tiếp nạp snapshot đã commit theo freshness policy.
~~~

Tuy vậy, **thứ tự code một mình chưa đủ**: writer A commit trước B nhưng consumer của A có thể xử lý event sau B, như timeline ban đầu. Vì vậy bước 6 phải chịu được **event trễ và đảo thứ tự**.

### 6.1. Vì sao ghi cache trước DB nguy hiểm?

Nếu ứng dụng đặt giá mới vào Redis trước khi transaction commit, người đọc khác có thể nhận giá **chưa được xác nhận**. Transaction DB có thể rollback, để lại cache chứa phiên bản chưa từng tồn tại ở nguồn chân lý.

### 6.2. Vì sao chỉ dùng callback after-commit vẫn có khoảng hở?

Với callback sau commit, DB có thể commit thành công nhưng process crash trước khi phát event. Hệ thống bỏ lỡ invalidation. **Transactional outbox** ghi update DB và ý định phát sự kiện trong cùng transaction; relay gửi về sau với retry. Outbox cải thiện độ bền delivery, **không tự tạo thứ tự áp dụng đúng ở tất cả cache**.

### 6.3. Transactional outbox cho cùng key

~~~mermaid
sequenceDiagram
    participant A as Writer A
    participant B as Writer B
    participant D as Database
    participant O as Outbox
    participant E as Broker/consumer
    participant C as Cache
    A->>D: Update P123 thành revision 11 trong transaction A
    A->>O: Ghi event v11 trong cùng transaction A
    A->>D: COMMIT transaction A
    B->>D: Update P123 thành revision 12 trong transaction B
    B->>O: Ghi event v12 trong cùng transaction B
    B->>D: COMMIT transaction B
    E->>C: Event v12 được xử lý trước
    E->>C: Event v11 đến muộn
    Note over C: Consumer phải không publish v11 đè v12
~~~

Outbox cần cung cấp `eventId`, `aggregateId`, `tenantId` và `aggregateRevision` có nguồn gốc tin cậy. Nếu yêu cầu ordering theo aggregate, routing/partition phải dùng đúng key; dù vậy retry và nhiều đường consumer vẫn cần kiểm tra version vì một số hệ có thể giao lại event hoặc thay đổi thứ tự sau lỗi.

## 7. Cache-aside: hai writer và hai kiểu race thường gặp

Trong cache-aside, đường đọc thường thực hiện `get cache → miss → load DB → put`, còn đường ghi thực hiện `update DB → evict cache`. Tưởng như xóa cache sau mỗi commit là đủ, nhưng không phải.

### 7.1. Hai writer cùng evict

Giả sử:

~~~text
A commit v11 -> DEL(K)
B commit v12 -> DEL(K)
Request sau hai DEL -> miss -> đọc v12 -> put(K,v12)
~~~

Nếu không có request load chen vào, cách này có thể hoạt động. `DEL` lặp cũng thường idempotent. Nhưng mọi request đang nạp trước đó vẫn có thể điền giá trị cũ vào cache **sau** lần xóa cuối.

### 7.2. Read–invalidate–put: một loader đã bắt đầu trước writer

~~~mermaid
sequenceDiagram
    participant R as Request đọc
    participant C as Cache
    participant D as Database
    participant W as Writer
    R->>C: GET(K) -> miss
    R->>D: SELECT P123
    D-->>R: snapshot v11
    W->>D: Commit v12
    W->>C: DEL(K)
    R->>C: PUT(K, snapshot v11)
    Note over C: Cache v11 tồn tại sau evict v12
~~~

**Evict “đúng lúc” không có nghĩa mọi loader đã ngừng hoạt động.** Đây cũng là lý do kỹ thuật “xóa hai lần cách nhau một khoảng cố định” (delayed double delete) chỉ là giải pháp giảm xác suất trong một số điều kiện, không phải chứng minh đúng khi loader chậm hơn dự kiến hoặc event tới trễ.

### 7.3. Không gộp hai vấn đề bằng một distributed lock tùy tiện

Một lock quanh `cache.get` và `cache.put` trong JVM A không bảo vệ writer trong JVM B. Một lock phân tán có thể điều phối cùng key nhưng phải có timeout, lease, xử lý chết process, và điều quan trọng hơn là **fencing** để writer cũ không ghi sau khi lease hết hạn.

Nếu xung đột có thể được giải quyết bằng revision/conditional publish, giải pháp thường dễ kiểm chứng hơn việc khóa toàn bộ đường đọc lâu dài.

## 8. Hai cách chủ đạo bảo vệ cache: invalidate hoặc update có điều kiện

| Cách | Logic | Ưu điểm | Rủi ro/giới hạn |
| --- | --- | --- | --- |
| **Evict sau commit** | Mỗi update xóa cache, request sau nạp lại | Đơn giản, không copy payload event | Loader cũ có thể put lại; miss đồng thời và invalidation trễ |
| **Publish value với version check** | Chỉ ghi snapshot nếu revision không thấp hơn quy tắc chấp nhận | Tránh event cũ đè entry mới; giảm cold miss | Entry đã expire/evict làm mất lịch sử version; version comparison cần atomic |
| **Versioned key** | Key có revision hoặc epoch, ví dụ `product:P123:v12` | Request biết v12 không tra bản v11 | Phải lấy revision hiện hành đáng tin; key cũ cần TTL/cleanup |
| **Watermark/fencing** | Giữ version tối thiểu có thể publish, không phụ thuộc value cache | Chặn loader đọc version cũ ngay cả sau evict | Bảo đảm lifecycle và atomicity của watermark, event có thể tới trễ |
| **Bypass cache tại điểm quyết định** | Đọc/kiểm tra trong transaction từ nguồn chân lý | Phù hợp yêu cầu chính xác cao | Đắt hơn, cần sizing nguồn và transaction đúng |

Các cách này không loại trừ nhau. Ví dụ mô tả sản phẩm dùng **evict + TTL**; một cache cập nhật theo event có thể dùng **revision check**; còn việc chốt giá đơn hàng vẫn đối chiếu DB transaction.

### 8.1. Đừng biến thứ tự ghi Redis thành thứ tự nghiệp vụ

Redis có thể thực hiện các lệnh riêng lẻ theo thứ tự nó nhận và xử lý. Nhưng nếu A, B khác máy, **thứ tự đến Redis không phải thứ tự commit DB**. Muốn biết v11 hay v12 mới hơn, phải gắn revision từ nguồn dữ liệu và thực thi quy tắc so sánh khi ghi.

### 8.2. Khi nào cần dùng versioned key?

Nếu một entity có revision 12, có thể tạo:

~~~text
metadata:tenant:42:P123 -> currentRevision=12
product:tenant:42:P123:revision:12 -> snapshot v12
~~~

Một request phải biết `currentRevision=12` trước khi tra key dữ liệu. Khi metadata được quản lý nhất quán theo policy, loader v11 chỉ có thể điền key `...revision:11`, không đè value ở key `...revision:12`. Nhưng nếu metadata revision cũng stale ở L1, request vẫn có thể dùng v11. **Versioned key chỉ dời điểm phải bảo đảm đúng sang việc xác định revision hiện hành.**

## 9. Redis: cập nhật có điều kiện phải nguyên tử ở nơi lưu

Đoạn giả định sau minh họa Redis hash chứa hai field:

~~~text
product:42:P123
  version: "12"
  payload: "{...snapshot version 12...}"
~~~

Nếu consumer thực hiện `HGET version` rồi, ở một round trip khác, mới `HSET payload`, writer khác có thể xen vào giữa và làm check mất ý nghĩa.

### 9.1. Minh họa Lua script cho compare-and-update một key

Redis hỗ trợ thực thi script server-side nguyên tử đối với các thao tác trên một Redis instance/slot phù hợp. Dưới đây là **ví dụ minh họa** cho version nguyên không âm đủ nhỏ để `tonumber` của Lua so sánh chính xác, và payload đã được xác thực ở ứng dụng:

~~~lua
-- KEYS[1] = cache hash key
-- ARGV[1] = incoming revision, non-negative integer < 2^53
-- ARGV[2] = serialized immutable snapshot
-- ARGV[3] = TTL in seconds, positive integer
local key = KEYS[1]
local incoming = tonumber(ARGV[1])
local ttl = tonumber(ARGV[3])
if incoming == nil or ttl == nil or ttl <= 0 then
  return redis.error_reply("invalid version or TTL")
end

local currentRaw = redis.call("HGET", key, "version")
if currentRaw then
  local current = tonumber(currentRaw)
  if current == nil then
    return redis.error_reply("corrupt cached version")
  end
  if incoming < current then
    return 0  -- reject older snapshot
  elseif incoming == current then
    return 2  -- already at same revision; do not reset TTL
  end
end

redis.call("HSET", key, "version", ARGV[1], "payload", ARGV[2])
redis.call("EXPIRE", key, ttl)
return 1  -- accepted newer snapshot
~~~

Kết quả:

- `0`: snapshot cũ hơn entry hiện có, **bị từ chối**.
- `1`: snapshot có revision lớn hơn hoặc chưa có entry, đã ghi payload + version với expiration.
- `2`: đã có cùng revision, bỏ qua và **không** gia hạn TTL; nếu payload cùng revision nhưng khác nhau phải điều tra lỗi upstream.

**Ràng buộc quan trọng:** script chỉ so sánh với **entry hiện đang tồn tại**. Nếu entry đã bị `DEL`, hết TTL hoặc bị eviction, version cũ có thể được nhận như “entry mới” vì `currentRaw` không tồn tại. Do đó script **chưa giải quyết hoàn toàn read–invalidate–put race**. Để bảo vệ khi cache entry trống, cần một watermark/epoch đáng tin cậy ngoài value và phối hợp nguyên tử với thao tác publish, hoặc dùng versioned key với nguồn currentRevision hợp lệ.

Ngoài ra:

- Với Redis Cluster, các key cùng tham gia một thao tác script phải được bố trí cùng hash slot khi quy tắc multi-key áp dụng. Ví dụ trên chỉ sửa một key.
- Redis Lua `tonumber` thường dựa trên số thực có độ chính xác hữu hạn. Với revision 64-bit lớn hơn miền nguyên biểu diễn chính xác, **không dùng so sánh số ở ví dụ này**; chọn cách mã hóa và so sánh nguyên phù hợp hoặc một cơ chế atomic khác đã kiểm chứng.
- Script phải được kiểm thử khi dữ liệu bị sai kiểu, key bị `DEL`, TTL hết, retry/trùng version, failover và Redis tạm thời không sẵn sàng.
- Một script atomic trong Redis **không** tạo transaction nguyên tử cùng với database.

### 9.2. Khi cần watermark tồn tại lâu hơn cache value

Ý tưởng:

~~~text
cache-value:tenant:42:P123       -> có TTL, có thể evict
minimum-revision:tenant:42:P123  -> watermark revision mới nhất đã biết
~~~

Sau khi DB commit v12, cơ chế đáng tin cập nhật watermark lên ít nhất 12. Trước khi put snapshot, ứng dụng thực hiện **kiểm tra watermark và publish trong một thao tác atomic phù hợp**: nếu snapshot version 11 nhỏ hơn watermark 12, từ chối.

Nhưng “watermark” chỉ bảo vệ được nếu:

1. Nó **không biến mất trước** lúc các loader cũ còn có thể ghi, hoặc có cách khôi phục revision nguồn khi watermark thiếu.
2. Watermark không bị một event cũ cập nhật lùi.
3. Check watermark và write value có atomicity đủ mạnh; tách thành hai network request vẫn có cửa sổ race.
4. Thời điểm event commit → cập nhật watermark có cửa sổ được chấp nhận hoặc được bảo vệ bằng cơ chế nguồn khác.
5. Nếu watermark và payload ở các store khác nhau, phải nêu rõ giới hạn đồng bộ/transaction.

Không nên gọi một Redis key có TTL ngắn là **fencing token bền vững** chỉ vì nó có số version. Lúc Redis bị restart/mất dữ liệu hoặc key eviction, khả năng chặn stale writer phải được đánh giá lại.

## 10. Caffeine: atomicity trong một JVM không phải nhất quán toàn cụm

Với Caffeine, có thể sử dụng `asMap().compute(...)` để thay value **theo key trong một instance** dựa trên version, thay vì lấy ra, so sánh, rồi put rời rạc.

~~~java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;

record ProductSnapshot(String id, long version, long priceMinor) {}

Cache<String, ProductSnapshot> cache = Caffeine.newBuilder()
    .maximumSize(10_000)
    .expireAfterWrite(Duration.ofSeconds(30))
    .build();

void applyIfNewer(String key, ProductSnapshot incoming) {
    cache.asMap().compute(key, (k, current) -> {
        if (current == null) return incoming;
        return incoming.version() > current.version()
            ? incoming
            : current;
    });
}
~~~

Đây là ví dụ cơ chế cập nhật trên map của cache; `record` chứa các giá trị bất biến. `compute` thực thi việc đọc/đổi entry theo key với tính nguyên tử của map, tránh race giữa `getIfPresent` và `put` **trong cùng Caffeine instance**.

**Giới hạn của đoạn code:**

- Nếu entry đã bị evict hoặc expire, `current == null` và một snapshot cũ có thể được đưa vào. Vẫn cần epoch/watermark hoặc kiểm tra nguồn nếu muốn chống stale sau khi entry trống.
- Một cache ở instance A không tự phối hợp với cache ở instance B. Hai JVM có thể giữ hai version khác nhau.
- Không gọi database, network hoặc tác vụ chậm/đệ quy liên quan cache bên trong `compute`; giữ hàm ngắn, không side effect khó lặp.
- `expireAfterWrite` giới hạn vòng đời entry theo provider; nó không đồng bộ với deadline dữ liệu nguồn nếu snapshot được nạp từ Redis đã cũ.

### 10.1. Nhiều tầng: một value đúng ở Redis vẫn có thể sai ở Caffeine

~~~text
DB v12
Redis L2 v12 (đã nhận update)
Caffeine instance A: v11 (chưa nhận invalidation)
Caffeine instance B: v12
~~~

Request qua instance A có thể hit L1 v11 và **không hề hỏi Redis**, dù Redis đã đúng. Muốn ngừng trả v11 cần:

- Fanout invalidation/update tới các instance Caffeine; hoặc
- Kiểm tra revision/epoch hiệu lực theo policy; hoặc
- TTL L1 ngắn đủ cho freshness budget **nếu nghiệp vụ chấp nhận**; hoặc
- Không dùng L1 cho đường quyết định yêu cầu nhất quán mạnh.

Nếu dùng một consumer group chia việc, một event có thể chỉ đến một trong các pod, **không phải broadcast tới mọi Caffeine L1**. Topology phân phối sự kiện cần được thiết kế phù hợp.

## 11. Spring Cache: annotation không bảo đảm thứ tự cập nhật

Trong Spring Boot, `@Cacheable` là abstraction cho lookup và `@CachePut` ghi kết quả vào cache khi method được thực thi qua proxy. Không annotation nào tự động hiểu “version 12 mới hơn version 11” khi hai lời gọi hoàn tất sai thứ tự.

### 11.1. Tình huống nguy hiểm với `@CachePut`

~~~java
@CachePut(
    cacheNames = "products",
    key = "'v3:tenant:' + #tenantId + ':product:' + #productId"
)
public ProductSnapshot updateAndReturn(
    String tenantId, String productId, PriceCommand command
) {
    // Body thực hiện update DB và trả snapshot.
    return performUpdateAndReadSnapshot(tenantId, productId, command);
}
~~~

Hai lời gọi cùng key có thể:

1. A update DB, nhận snapshot version 11, nhưng chưa tới lượt Spring ghi cache.
2. B update DB, nhận version 12 và Spring ghi version 12.
3. A hoàn tất đường interception muộn hơn và **ghi version 11 đè lên cache**.

Đây là mô hình race có thể gặp khi cache provider ghi vô điều kiện; thứ tự thực tế còn phụ thuộc cấu hình transaction interceptor và cách update method được gọi. **Thêm `@Transactional` cho body không làm các cache write ở các request tự tuần tự theo version.**

Một thiết kế dễ kiểm soát hơn:

- Method command **update DB theo optimistic/pessimistic concurrency**.
- Sau commit, phát event/outbox chứa revision đã commit.
- Consumer **evict** hoặc **publish có so sánh revision nguyên tử** vào cache.
- Method query dùng `@Cacheable` để nạp snapshot đã commit với key scope chuẩn.

Nếu chọn cách chỉ evict và lazy load lại, vẫn phải chấp nhận hoặc ngăn **read–invalidate–put race** theo ràng buộc độ mới.

### 11.2. Spring JPA optimistic version: ví dụ có scope

~~~java
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Version;
import java.math.BigDecimal;

@Entity
class ProductEntity {
    @Id
    private String id;

    @Version
    private long version;

    private BigDecimal price;

    // Constructor, getters, setters và invariant theo domain.
}
~~~

Một entity JPA có `@Version` giúp ORM phát hiện cập nhật xung đột lên cùng entity theo cơ chế optimistic locking khi ghi/flush/commit. Trong service:

~~~java
@Transactional
public void changePrice(String id, BigDecimal newPrice) {
    ProductEntity product = repository.findById(id).orElseThrow();
    product.setPrice(newPrice);
    // Dirty checking/flush/commit có thể phát hiện version conflict.
    // Event invalidation phải theo thay đổi được COMMIT, không phát sớm.
}
~~~

Đây là skeleton cho mô hình dữ liệu đơn giản, chưa có `tenantId`, authorization, repository, validation, outbox và quy tắc giá. Exception về conflict có thể được ném ở flush hoặc commit, không nên mặc nhiên coi method body chạy hết là giao dịch thành công. Giao dịch rollback phải loại bỏ cả thay đổi và bản ghi outbox thuộc transaction.

**Điều quan trọng:** JPA `@Version` bảo vệ **cập nhật entity DB**, không tự bảo vệ Redis hay Caffeine. Phải nối revision vào snapshot/cache event và áp dụng chính sách phù hợp tại tầng cache.

### 11.3. `@CacheEvict` và thời điểm commit

`@CacheEvict` có thể evict trước hoặc sau lời gọi method theo tùy chọn, nhưng **thời điểm eviction so với DB commit** còn phụ thuộc interceptor/transaction/cache manager thực tế. Nếu eviction xảy ra trước commit, một request miss có thể nạp bản chưa đổi từ DB rồi điền vào cache.

Với luồng cập nhật liên service quan trọng, **transactional outbox/CDC sau commit** thường dễ chứng minh ý định truyền sự kiện hơn việc chỉ trông cậy một annotation. Bản thân outbox không loại bỏ read–invalidate–put race, nên vẫn cần một chính sách stale/conditional publish.

## 12. Hai event cùng khóa: trùng, đảo thứ tự, retry và idempotency

Một hệ phân tán có thể giao event nhiều lần hoặc giao v12 trước v11:

~~~text
Event E11: ProductPriceChanged(P123, revision=11, price=110000)
Event E12: ProductPriceChanged(P123, revision=12, price=120000)

Thứ tự DB commit: E11 -> E12
Thứ tự consumer xử lý: E12 -> E11 -> E11 (retry trùng)
~~~

Nếu consumer cập nhật cache payload vô điều kiện, kết quả cuối là v11. Nếu chỉ evict, xóa nhiều lần có thể chấp nhận về nội dung nhưng tạo thêm miss, và loader cũ vẫn có thể điền lại. Cần lựa chọn:

1. Event mang **aggregate revision** của nguồn chân lý, không chỉ thời gian.
2. **Consumer idempotent**: event trùng không gây side effect sai hoặc gia hạn TTL vô hạn.
3. **Conditional update**: event cũ không được ghi version thấp hơn vào store.
4. **Partition routing theo aggregate** nếu muốn tăng cơ hội xử lý theo thứ tự, nhưng không coi thứ tự broker là bảo đảm xuyên database/cache.
5. **Outbox retry và DLQ** để không mất event âm thầm; sự kiện fail phải có cơ chế replay/reconciliation.
6. **Cơ chế bảo vệ khi entry trống**, nếu policy yêu cầu không cho stale event nạp lại sau eviction.

### 12.1. Phân biệt event ID với revision

- `eventId` xác định **một lần thay đổi** để trace/dedup.
- `aggregateRevision` xác định **thứ tự trạng thái** của một aggregate.
- `traceId` giúp nối log các service, không phải revision.
- `occurredAt` giúp đo thời gian, không thay thế so sánh revision trong môi trường nhiều đồng hồ.

Hai event khác ID nhưng có cùng revision và payload khác nhau có thể là lỗi contract hoặc cách mô hình aggregate chưa đủ rõ; không tự “last event wins” khi dữ liệu mâu thuẫn.

### 12.2. Retry lệnh ghi từ client

Nếu một request thanh toán đã được DB commit nhưng HTTP response bị mất, client có thể gửi lại. Nếu hệ thống coi retry là thao tác mới, `available` hoặc số dư có thể bị trừ hai lần dù cache có version đúng.

**Idempotency key của command** phải gắn với transaction nghiệp vụ và được lưu có độ bền thích hợp, khác với cơ chế dedup event. Cache không được dùng làm nguồn bền duy nhất để khẳng định “command đã xử lý” trong nghiệp vụ quan trọng.

## 13. Distributed lock, lease và fencing: lúc nào khóa vẫn chưa đủ?

Giả sử A lấy distributed lock cho `P123` với lease 5 giây, rồi bị pause 10 giây. Lease hết, B lấy lock mới, cập nhật DB và cache. A tỉnh lại, vẫn giữ kết quả cũ và gửi `SET`.

~~~mermaid
sequenceDiagram
    participant A as Writer A
    participant L as Lock service
    participant B as Writer B
    participant C as Cache
    A->>L: Acquire lease for K
    L-->>A: lease token=41
    Note over A: Pause lâu hơn lease
    B->>L: Acquire lease after expiration
    L-->>B: lease token=42
    B->>C: Write snapshot v12, token=42
    Note over B,C: Writer B hoàn tất
    A->>C: Write snapshot v11, token=41
    Note over C: Nếu không kiểm token, A đè dữ liệu mới
~~~

**Lock chỉ hữu ích khi các thành phần thực sự tuân thủ lock và trạng thái lease còn hợp lệ.** Một **fencing token tăng đơn điệu** có thể giúp tầng ghi từ chối writer dùng token cũ, nếu điểm ghi kiểm tra token theo nguyên tắc atomic. Token lease 41/42 không tự bảo vệ điều gì nếu Redis/database chấp nhận mọi request không kiểm điều kiện.

Đặc biệt:

- Local `synchronized`/`ReentrantLock` không bảo vệ những pod khác.
- `SET NX PX` tạo cơ chế chiếm lease ở Redis nhưng không tự loại stale writer đã vượt thời hạn.
- Giữ lock trong lúc I/O dài làm tăng latency và tạo nguy cơ deadlock/timeouts.
- Nên xét liệu **optimistic version ở DB và CAS theo revision ở cache** có đủ không trước khi thêm distributed lock phức tạp.

Với các thao tác tiền, tồn kho hoặc trạng thái giao dịch, nguồn chân lý cần kiểm soát concurrency độc lập với cache và lock cache.

## 14. TTL, invalidation và cache stampede trong cuộc đua cùng key

Một số người chọn TTL 1 giây để “không bao giờ sai lâu”. Nhưng TTL chỉ **giới hạn thời gian một bản cache được tái sử dụng theo chính sách**, không chặn ghi bản cũ sau commit, cũng không bảo đảm nhìn thấy phiên bản mới ngay lập tức.

### 14.1. TTL của hai tầng có thể kéo dài tuổi snapshot

~~~text
10:00:00 Redis L2 nạp snapshot v11, TTL 120s.
10:01:59 Caffeine L1 miss, nạp v11 từ Redis.
10:02:00 Redis L2 hết hạn.
10:02:14 Caffeine L1 mới hết TTL 15s.
~~~

Nếu L1 cấp TTL mới mà không xét `sourceReadAt`/`freshUntil`, snapshot có thể sống lâu hơn ngân sách độ mới tại nguồn. Một value mang **revision và deadline tuyệt đối** giúp tầng trên không vô tình gia hạn tuổi bản cũ:

~~~text
remaining = sourceFreshUntil - now
effectiveL1Ttl = min(configuredL1Ttl, remaining)
if remaining <= 0: do not cache or serve as fresh
~~~

Deadline cần tới từ metadata đáng tin, có kiểm soát clock skew; nếu quyết định bắt buộc mạnh hơn stale bound, vẫn phải đọc/kiểm tra nguồn chân lý.

### 14.2. Miss đồng thời sau evict: chống stampede không thay thế chống stale

Khi một hot key bị evict, 1.000 request có thể cùng miss và nạp DB. **Single-flight** hợp nhất load cho cùng key trong một JVM; Caffeine `Cache.get(key, mappingFunction)` có hỗ trợ phối hợp tính toán cho key tương ứng trong một instance. Nhưng single-flight **không tự đảm bảo** snapshot nạp có revision mới nhất sau một transaction; nó cũng không tự hợp nhất load ở toàn cụm.

Chiến lược phối hợp:

- Single-flight hoặc bounded loading theo key.
- Version validation trước khi publish khi yêu cầu freshness cao.
- Jitter để tránh nhiều key hết TTL đồng thời, nhưng **không cộng thêm** vượt freshness budget cứng.
- Retry/backoff/circuit breaker khi Redis hay DB quá tải.
- Evict hoặc refresh có kiểm soát sau commit, tránh xóa toàn bộ cache không cần thiết.
- Negative caching chỉ cho kết quả “không tồn tại” được xác nhận; lỗi timeout không phải `notFound`.

## 15. Kiểm thử có thứ tự xác định: tái hiện race thay vì hy vọng xảy ra

Các bài test chỉ gửi hai thread “cùng lúc” rồi sleep thường không phát hiện lỗi ổn định, vì scheduler ngẫu nhiên và timing phụ thuộc máy. Hãy dùng **latch/barrier** để ép thứ tự cụ thể.

### 15.1. Test stale overwrite giữa hai writer

~~~text
Precondition: DB và cache cùng version 10.
1. A commit version 11, chuẩn bị publish cache v11 nhưng dừng trước bước ghi.
2. B commit version 12, publish cache v12 xong.
3. Thả A để nó cố publish cache v11.
4. Assert: cache không kết thúc ở v11 nếu contract cấm regression.
5. Assert: DB vẫn v12, không có payload chưa commit.
~~~

Test này **sẽ thất bại** với `SET` vô điều kiện trong timeline đã nêu, nhưng **có thể đạt** với compare-and-update theo revision khi entry v12 vẫn tồn tại.

### 15.2. Test read–invalidate–put (bắt buộc riêng)

~~~text
Precondition: DB version 11, cache miss.
1. Reader R đọc snapshot v11 từ DB.
2. R bị giữ lại trước cache.put.
3. Writer W commit version 12, consumer evict K.
4. R tiếp tục và thử put v11.
5. Đọc K từ một request mới.
6. Assert: kết quả đáp ứng stale policy; nếu yêu cầu không regression,
   phải từ chối v11 bằng watermark/versioned key/source check.
~~~

**Điểm kiểm tra quan trọng:** nếu chỉ so sánh với `cache entry hiện có`, test này có thể thất bại vì sau evict không còn version để so sánh.

### 15.3. Test lost update ở database

~~~text
1. A và B cùng đọc available=10, version=7.
2. A định trừ 2, B định trừ 3.
3. Cho A commit trước.
4. Cho B cố ghi với expectedVersion=7.
5. Assert: B bị conflict hoặc retry đã đọc lại DB;
   không có chuyện B âm thầm ghi available=7 từ snapshot cũ.
6. Nếu retry hợp lệ, available cuối phải phản ánh cả hai đơn.
~~~

### 15.4. Test event, nhiều JVM và TTL

| Test | Cần xác minh |
| --- | --- |
| Event v12 đến trước v11 | Snapshot v11 không ghi đè v12 |
| Event v11 bị gửi hai lần | Idempotency; không refresh TTL vô hạn hoặc tạo side effect xấu |
| Caffeine trên hai pod khác nhau | Cả hai ngừng phục vụ v11 đúng freshness policy |
| Redis entry expire trước event v11 đến | Không vô tình nhận lại v11 khi v12 đã commit nếu contract cấm |
| Writer giữ lease hết hạn | Fencing/token/version tại điểm ghi chặn stale writer |
| DB rollback sau update attempt | Không công bố snapshot chưa commit |
| Outbox relay crash sau publish trước ack | Consumer xử lý duplicate an toàn |
| Redis/DB tạm thời lỗi | Fallback và retry không làm sập nguồn hoặc trả dữ liệu bị cấm |
| L1 nạp từ L2 cận TTL | Không vượt absolute freshness deadline nếu có quy định |
| Hai tenant cùng product ID | Key phân vùng đúng, không trả chéo dữ liệu |

Với các tình huống quan trọng, nên test tích hợp trên **provider thật**, không chỉ mock cache. Mock có thể bỏ qua timing của Redis, Spring proxy, event consumer, transaction commit hoặc eviction.

## 16. Quan sát, cảnh báo và lựa chọn theo mức rủi ro

### 16.1. Metrics cần thiết

| Metric | Cần trả lời |
| --- | --- |
| `db_update_conflict_total` | Có bao nhiêu optimistic conflict? Tăng do tranh chấp thật hay bug retry? |
| `cache_write_rejected_older_version_total` | Bao nhiêu stale write bị chặn ở Redis/Caffeine? |
| `cache_version_regression_total` | Có request nào thấy version giảm trái contract? |
| `event_out_of_order_total` | Consumer có nhận event sai thứ tự không, theo aggregate nào? |
| Outbox backlog/oldest age | Commit thành công nhưng event bị trễ bao lâu? |
| Commit → invalidation p95/p99 | Tất cả tầng liên quan ngừng phục vụ version cũ nhanh đến đâu? |
| Redis/Caffeine hit/miss, eviction, expiration | Race có gây xóa/ghi lại thừa và tăng miss không? |
| DB QPS, source load p95/p99 | Chống stale có làm tải nguồn tăng đột biến không? |
| Cache value revision vs source revision | Bản được phục vụ có sai phiên bản theo mẫu kiểm tra không? |
| Heap/Redis memory và value size | Metadata/versioned keys có tăng dung lượng không kiểm soát? |

Đo theo **cache name, event type, version schema, tenant tier, shard**, thay vì đưa product ID hay user ID vào mọi nhãn metrics. Với dữ liệu nhạy cảm, không ghi toàn bộ payload hoặc key chứa bí mật vào log.

### 16.2. SLO cần dựa trên người dùng, không chỉ log `SET OK`

Một SLO hiển thị ví dụ: “99,9% lượt đọc sản phẩm ngừng nhận revision cũ trong 15 giây sau commit”. Để đo cần xác định cách quan sát toàn bộ các tầng, độ lệch đồng hồ và phương pháp sampling; không suy ra từ việc consumer xử lý một message thành công.

Với tác vụ không chấp nhận đọc sai như **thu hồi quyền, chốt giá, xác nhận tồn kho, ghi nhận tiền**, SLO theo phần trăm có thể không đủ: thiết kế điểm quyết định với transaction/version/source check đúng mức nghiệp vụ.

### 16.3. Quy tắc chọn chiến lược

| Loại dữ liệu | Mức yêu cầu | Hướng thiết kế ưu tiên |
| --- | --- | --- |
| Mô tả sản phẩm hiển thị | Cho phép stale trong khoảng rõ | Cache-aside + invalidation sau commit + TTL dự phòng; thêm version khi cần |
| Giá hiển thị khuyến mãi | Cần cập nhật gần thời điểm hiệu lực | Version/validity window, event đáng tin, kiểm soát race, TTL ngắn phù hợp |
| Giá lúc chốt đơn | Phải theo luật giá/giao dịch đang hiệu lực | Xác nhận nguồn chân lý trong transaction, cache chỉ hỗ trợ hiển thị |
| Tồn kho cho phép đặt hàng | Không được over-sell theo invariant | Atomic DB update/locking/idempotency; cache không giữ quyền quyết định |
| Quyền truy cập bị thu hồi | Tùy hợp đồng, có thể không chấp nhận stale | Phân quyền ở điểm quyết định có bảo đảm; event cache chỉ hỗ trợ |
| Bảng mã ít thay đổi | Phần lớn đọc, ít ghi | Immutable snapshot, versioned key/invalidation, TTL dài làm dự phòng |

**Ưu tiên tổng thể:** trước hết giữ DB/nguồn chân lý đúng khi hai writer tranh chấp; sau đó bảo vệ việc công bố cache theo revision và phạm vi; cuối cùng mới tối ưu TTL, hit ratio, memory và latency.

## 17. Bài thực hành: hai người quản trị cùng đổi giá trong một cụm Spring Boot

Hệ thống giả định:

- PostgreSQL là nguồn chân lý, `products` có `tenant_id`, `product_id`, `price_minor`, `version`.
- Sáu pod Spring Boot dùng **Caffeine L1**; Redis là **L2** chia sẻ.
- API cập nhật giá có `expectedVersion` trong request, dùng optimistic locking.
- Sau commit, outbox phát `ProductPriceChanged` chứa `eventId`, `tenantId`, `productId`, `aggregateRevision`.
- Cache detail có TTL Redis 120 giây, Caffeine 15 giây; giá **hiển thị** được phép stale tối đa 20 giây, còn giá **chốt đơn** phải xác nhận tại nguồn.
- Hai writer A và B đều bắt đầu từ version 10; A muốn 110.000 VND, B muốn 120.000 VND.

### Nhiệm vụ 1: xác định kết quả hợp lệ ở database

Hãy lựa chọn chính sách:

1. **Optimistic conflict:** chỉ một lệnh dùng expectedVersion 10 thành công, lệnh còn lại nhận conflict và phải đọc lại version mới trước khi quyết định có đổi giá tiếp không.
2. **Serialize theo thứ tự nghiệp vụ:** nếu hai thay đổi đều cần áp dụng, định nghĩa thứ tự thực thi/ưu tiên, chuyển version lên 11 rồi 12 trong DB và lưu cả lịch sử thay đổi.

Không cho phép cả hai phép ghi “thành công” nhưng phiên bản cuối chỉ là một giá trị bị đè mà không có quy tắc xung đột rõ ràng.

### Nhiệm vụ 2: dựng sơ đồ race

Với phương án cả hai event v11 và v12 hợp lệ theo thứ tự DB, dựng timeline:

~~~text
DB commit A(v11) -> DB commit B(v12)
Consumer B nhận v12 -> Redis SET v12
Consumer A nhận v11 -> Redis SET v11 (đến muộn)
~~~

Hãy giải thích vì sao `SET` vô điều kiện sai; thêm revision compare nguyên tử và chỉ ra điểm yếu khi key đã bị eviction.

### Nhiệm vụ 3: xử lý key trống sau invalidation

Tạo thêm một reader R:

~~~text
R miss và đọc DB v11.
B commit DB v12, event evict Redis và mọi L1.
R hoàn tất muộn, định put v11 vào Redis.
~~~

Đề xuất một trong các giải pháp **watermark có bảo đảm vòng đời và atomicity**, **versioned key với nguồn currentRevision đáng tin**, hoặc **đọc lại nguồn trước publish khi policy yêu cầu**, rồi giải thích giới hạn của giải pháp khi event bị trễ.

### Nhiệm vụ 4: thử trên Caffeine và Redis

- Trong JVM, thử `cache.asMap().compute` chỉ nhận snapshot có revision cao hơn khi entry còn tồn tại.
- Trong Redis, thử script compare-and-update cho cùng key và kiểm tra kết quả nhận/reject.
- Chủ động `DEL` hoặc đợi TTL expire rồi replay event cũ để chứng minh chỉ compare với entry hiện tại **chưa đủ**.
- Mô phỏng event v12 đến trước v11, crash relay rồi gửi trùng, và một pod offline không nhận fanout.

### Nhiệm vụ 5: đo và kết luận

Thu thập số lượng optimistic conflict, stale publish bị từ chối, commit-to-invalidation lag, revision mismatch trên read, DB QPS, Redis/Caffeine hit/miss, p95/p99 và tải nguồn khi một hot key bị evict. Đề xuất SLO độ mới **phù hợp cho hiển thị**, đồng thời chỉ ra vì sao chốt đơn không thể chỉ dựa vào cache.

### Câu hỏi tự kiểm tra

1. Nếu Redis xử lý mỗi `SET` nguyên tử, tại sao version 11 vẫn có thể ghi đè version 12?
2. Vì sao `@Version` của JPA không tự ngăn một consumer cache event cũ ghi vào Redis?
3. Vì sao kiểm tra version hiện có trong Redis không bảo vệ hoàn toàn sau `DEL` hoặc eviction?
4. Khi nào nên dùng revision của DB thay vì timestamp client để xác định bản mới hơn?
5. Vì sao lock có lease đã hết hạn cần cơ chế fencing ở điểm ghi?
6. `@CachePut` và `@CacheEvict` có tự bảo đảm thứ tự với transaction commit và giữa sáu pod không?
7. Vì sao single-flight giảm stampede nhưng không chứng minh snapshot được nạp là version mới nhất?
8. Với tồn kho và giá chốt đơn, điều gì phải được kiểm tra tại nguồn chân lý bất kể cache hit?

**Tiêu chí hoàn thành:** bạn mô tả đúng **thứ tự commit tại nguồn**, nhận diện được các cửa sổ race khi hai thao tác cùng key xảy ra, áp dụng optimistic locking ở DB và conditional publish/version ở cache đúng phạm vi, thử được trường hợp key trống sau invalidation, rồi kiểm chứng bằng dữ liệu revision, độ trễ và tải nguồn. Đó là nền tảng để sử dụng **Caffeine, Redis và Spring Cache** trong **DATA_CACHING** mà không đổi tính đúng đắn lấy một cache hit nhanh.
