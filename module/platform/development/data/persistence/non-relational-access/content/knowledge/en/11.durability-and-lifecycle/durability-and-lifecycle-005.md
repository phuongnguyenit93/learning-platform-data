# Phân biệt hết hạn, xóa chủ động và loại bỏ do áp lực bộ nhớ

## 1. Vì sao ba kiểu “dữ liệu biến mất” không giống nhau?

Trong ứng dụng Java truy cập NoSQL, đôi khi một khóa Redis, tài liệu MongoDB, hàng Cassandra hoặc node Neo4j không còn xuất hiện khi đọc. Ta dễ kết luận chung rằng “dữ liệu đã bị xóa”, nhưng thực tế có ít nhất ba cơ chế rất khác nhau:

1. **Hết hạn (expiration):** dữ liệu có thời hạn tồn tại/hiệu lực; khi hết hạn, hệ thống hoặc ứng dụng không còn xem dữ liệu đó là hợp lệ. Việc dọn vật lý có thể diễn ra sau.
2. **Xóa chủ động (explicit deletion):** ứng dụng, người dùng, quản trị viên hay một tác vụ chủ đích ra lệnh xóa/vô hiệu hóa một đối tượng.
3. **Loại bỏ do áp lực bộ nhớ (eviction):** hệ thống tự chọn phần dữ liệu để giải phóng tài nguyên khi đạt ngưỡng hoặc chính sách quản lý bộ nhớ. Đối tượng bị loại bỏ **không nhất thiết đã hết thời hạn** và cũng không nhất thiết có yêu cầu xóa từ nghiệp vụ.

Ví dụ: cache Redis có khóa `product:P-101` được tạo với TTL 15 phút. Nó có thể mất khỏi Redis sau đúng logic hết hạn; nhưng cũng có thể bị eviction chỉ sau 20 giây khi server thiếu bộ nhớ. Ngược lại, người quản trị có thể sửa sản phẩm ở MongoDB và chủ động gọi `DEL` để vô hiệu hóa cache ngay lập tức, dù TTL vẫn còn 14 phút.

Bài thuộc chương **Độ bền và vòng đời** của module `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS`, sử dụng Java cùng MongoDB (document), Redis (key–value), Cassandra (wide-column) và Neo4j (graph). Trọng tâm là **ngữ nghĩa vòng đời dữ liệu**, không chỉ cú pháp lệnh xóa.

Sau bài, bạn có thể:

- Phân biệt trigger, mức bảo đảm và mục đích của expiration, explicit deletion và eviction.
- Hiểu TTL của Redis, TTL index của MongoDB, TTL/tombstone trong Cassandra và cách tổ chức vòng đời node/relationship trong Neo4j.
- Thiết kế thời điểm hết hiệu lực, dọn dữ liệu vật lý, cache invalidation và retention mà không đánh đồng chúng.
- Xử lý cache miss, timeout, dữ liệu cũ, lỗi đồng bộ nhiều kho và các yêu cầu xóa có thể đối soát.
- Cấu hình, quan sát và kiểm thử đúng cho từng cơ chế trên ứng dụng Java.

## 2. Bảng phân biệt nhanh ba cơ chế

| Cơ chế | Ai/điều gì kích hoạt? | Vì sao xảy ra? | Bảo đảm đối với lần đọc | Có phải xóa vật lý ngay? |
| --- | --- | --- | --- | --- |
| **Expiration** | Deadline/TTL đã hết | Dữ liệu không còn hợp lệ theo thời gian | Tùy hệ, lookup có thể coi bản ghi đã hết hạn là không tồn tại | **Không nhất thiết**; có thể dọn nền |
| **Explicit deletion** | Lệnh `DEL`, `DELETE`, xóa node hoặc workflow nghiệp vụ | Chủ động thu hồi/loại bỏ đối tượng | Sau khi thao tác hoàn tất theo ngữ nghĩa kho, đường đọc phù hợp không còn thấy đối tượng | **Không nhất thiết** xóa byte khỏi disk, replica, backup ngay |
| **Eviction** | Chính sách quản lý bộ nhớ/cache khi đạt ngưỡng | Giải phóng không gian để tiếp tục hoạt động | Lookup trả cache miss dù TTL chưa hết | Thường loại bỏ key khỏi tập dữ liệu phục vụ; cơ chế thu hồi bộ nhớ có thể bất đồng bộ |

**Điểm quan trọng:** “Không đọc thấy” là một **hiện tượng quan sát**, không phải bằng chứng phân biệt nguyên nhân. Một cache miss có thể do chưa từng ghi, đã hết hạn, bị chủ động xóa, bị eviction, hệ thống failover sang dữ liệu khác hoặc key namespace sai.

### 2.1. Minh họa trên trục thời gian

```mermaid
flowchart TB
    Create["T0: ghi cache với TTL 15 phút"] --> Branch{"Điều gì đến trước?"}
    Branch -->|T1: người dùng sửa nguồn| Del["Explicit DEL: vô hiệu hóa cache"]
    Branch -->|T2: Redis vượt maxmemory| Evict["Eviction: chọn key theo policy"]
    Branch -->|T15: hết TTL| Expire["Expiration: key hết hiệu lực"]
    Del --> Miss["Lần đọc tiếp theo: cache miss"]
    Evict --> Miss
    Expire --> Miss
    Miss --> Origin["Đọc nguồn có thẩm quyền nếu cần"]
```

Ba nhánh đều có thể dẫn đến cache miss, nhưng chúng khác về **chủ ý**, **khả năng dự báo**, **cách cấu hình**, **cách khắc phục** và **điều cần giám sát**.

## 3. Tách “hết hiệu lực” khỏi “dọn vật lý”

Một giá trị có thể đi qua nhiều trạng thái:

```text
CREATED -> VALID -> EXPIRED_LOGICALLY -> PURGED_PHYSICALLY
              \-> REVOKED/DELETED_LOGICALLY -> PURGED_PHYSICALLY
              \-> EVICTED_FROM_CACHE
```

Không phải mọi kho có trạng thái nội bộ trùng sơ đồ trên. Đây là **mô hình nghiệp vụ/quan sát** hữu ích để thiết kế ứng dụng.

- **Hết hiệu lực logic:** tại thời điểm hiện tại, ứng dụng không được sử dụng giá trị. Nó có thể vẫn nằm trong bộ nhớ hoặc tệp lưu trữ trước khi hệ thống dọn.
- **Xóa logic (soft delete):** đặt `deletedAt`/`status=DELETED`, đường đọc chủ động ẩn dữ liệu nhưng bản ghi còn tồn tại để audit/khôi phục tùy chính sách.
- **Xóa khỏi tập dữ liệu trực tuyến:** lệnh xóa thành công theo cam kết của kho; không đồng nghĩa mọi bản backup và bản sao đã được xóa vật lý.
- **Thu hồi không gian:** allocator/compaction/garbage collector tái sử dụng vùng nhớ/đĩa sau khi dữ liệu đã hết hiệu lực hoặc bị xóa.

Vì vậy **TTL không phải cơ chế chứng minh xóa dữ liệu cá nhân đúng hạn** nếu yêu cầu bao gồm bản sao, backup, projection và tệp lưu lâu dài. Một quy trình compliance cần định nghĩa đầy đủ phạm vi và có bằng chứng thực thi.

### 3.1. Thời điểm hết hạn và thời điểm xử lý

Giả sử hợp đồng yêu cầu phiên đăng nhập không được chấp nhận sau 12:00:00 UTC. Có hai việc riêng:

1. **Kiểm tra hiệu lực tại mỗi lần sử dụng:** không chấp nhận phiên nếu `now >= expiresAt`.
2. **Dọn dữ liệu cũ:** xóa session record khỏi kho khi phù hợp.

Nếu chỉ dựa vào job dọn chạy mỗi 5 phút, một phiên đã hết hiệu lực lúc 12:00 vẫn có thể bị dùng đến 12:05 nếu code kiểm tra bằng sự tồn tại của bản ghi mà không xét `expiresAt`.

Với Redis `GET` trên key có TTL, Redis có cơ chế hết hạn khi truy cập; nhưng nếu session được biểu diễn bằng nhiều nguồn, token tự chứa hoặc projection riêng, **mọi điểm kiểm tra quyền** vẫn phải tuân thủ hợp đồng hiệu lực.

## 4. TTL có hai cách biểu diễn chính

### 4.1. TTL tương đối

`TTL = 300 giây` nghĩa là giá trị hết hạn sau khoảng thời gian 300 giây tính từ một mốc xác định, thường là khi lệnh ghi hoặc đặt TTL được server thực hiện.

```text
set at server time T
TTL = 300 seconds
expiration deadline = T + 300 seconds
```

Nếu client đọc lại sau 100 giây và vô tình `SET` một giá trị mới với TTL 300 giây, hạn cuối có thể bị dời thêm 300 giây. Đây là **refresh TTL**, dù nghiệp vụ có thể chỉ muốn cập nhật payload.

### 4.2. Thời điểm hết hạn tuyệt đối

Ví dụ lưu `expiresAt = 2026-12-01T00:00:00Z`. Ưu điểm là mọi consumer cùng biết mốc thời gian mong muốn, thuận lợi với hợp đồng session, retention hoặc sự kiện.

Tuy nhiên, phải thống nhất:

- `Instant`/UTC ở Java, không dùng chuỗi ngày giờ địa phương thiếu múi giờ.
- Thời điểm nào làm nguồn thời gian: server kho hay clock ứng dụng?
- Độ lệch đồng hồ và precision (giây, mili-giây).
- Giá trị deadline có thể thay đổi hay bất biến?
- Khi nhận event đến muộn, có được khởi tạo lại TTL đầy đủ hay phải giữ **deadline gốc**?

Ví dụ `Instant expiresAt` dùng được khi Java cần kiểm tra logic:

```java
public record ExpiringValue<T>(
    T value,
    Instant expiresAt
) {
    public boolean isExpired(Clock clock) {
        return !Instant.now(clock).isBefore(expiresAt);
    }
}
```

`Clock` có thể được inject để kiểm thử không phụ thuộc `Thread.sleep`. Biểu thức **`now >= expiresAt`** được coi là hết hiệu lực. Nếu deadline có ý nghĩa bảo mật, phải tính đến độ tin cậy của nguồn thời gian giữa các hệ thống.

## 5. Redis: expiration của một key

Redis hỗ trợ expiry cho key thông qua TTL hoặc thời điểm tuyệt đối. Với Lettuce Sync API, ví dụ:

```java
RedisCommands<String, String> redis =
    redisConnection.sync();

// Ghi cache trong 5 phút:
redis.setex("product:P-101", 300, productJson);

// TTL còn lại, đơn vị giây:
Long seconds = redis.ttl("product:P-101");

// Đổi TTL cho khóa còn tồn tại:
Boolean changed = redis.expire("product:P-101", 120);

// Xóa chủ động:
Long removed = redis.del("product:P-101");
```

Đoạn mã giả định `redisConnection` được cấu hình, chia sẻ và quản lý vòng đời ở infrastructure; `productJson` là JSON đã được serialize theo contract của ứng dụng.

### 5.1. Diễn giải kết quả `TTL`

Với lệnh Redis `TTL key`:

| Kết quả | Ý nghĩa |
| ---: | --- |
| Số nguyên không âm | TTL còn lại tính theo giây, tùy độ phân giải |
| `-1` | Khóa tồn tại nhưng **không có thời gian hết hạn** |
| `-2` | Khóa không tồn tại ở thời điểm lệnh xử lý |

`-2` không nói được *vì sao* key mất. Nó có thể chưa từng tồn tại, vừa hết hạn, đã bị `DEL` hoặc bị eviction. Không dựng logic “`TTL == -2` nghĩa là bị eviction” hoặc “`TTL == -2` nghĩa là đã thực hiện yêu cầu xóa dữ liệu cá nhân”.

Khi cần mili-giây, Redis có `PTTL`; không dựa vào việc TTL tính bằng giây để bảo đảm timeout chính xác tới từng mili-giây cho toàn workflow.

### 5.2. Redis hết hạn theo hai hướng

Redis xử lý key hết hạn nhờ cơ chế kết hợp:

- **Lazy/passive expiration:** khi truy cập key đã quá deadline, server có thể nhận biết và coi/xử lý key hết hạn.
- **Active expiration:** server định kỳ tìm và dọn một phần key hết hạn để thu hồi bộ nhớ ngay cả khi không ai đọc.

Hệ quả: một key đã hết hạn **có thể chưa được thu hồi vật lý ngay tại mốc TTL**. Không đo lượng bộ nhớ còn chiếm chỉ bằng số key hợp lệ nghiệp vụ. Cơ chế dọn nền và tải hệ thống có thể ảnh hưởng thời điểm thu hồi thực tế.

### 5.3. Lệnh `SET` có thể thay đổi TTL

Một lỗi hay gặp:

```java
redis.setex("session:S-7", 600, sessionJson); // TTL 600 s
redis.set("session:S-7", updatedJson);        // SET thông thường
```

`SET` ghi đè giá trị thường **xóa TTL hiện có**, trừ khi dùng biến thể giữ TTL theo hỗ trợ của Redis/client (như `KEEPTTL`). Khi đó phiên đăng nhập dự định tồn tại 10 phút có thể trở thành key **không hết hạn**.

Ngược lại, dùng `SETEX` trong mỗi lần đọc/ghi lại có thể **gia hạn phiên** dù policy muốn hạn tuyệt đối cố định. Với session:

- **Absolute expiration:** thời điểm hết hạn không đổi dù có thao tác.
- **Idle expiration/sliding TTL:** mỗi lần hoạt động hợp lệ có thể gia hạn thời gian không hoạt động.
- **Kết hợp hai hạn:** idle TTL không được vượt hạn tuyệt đối; cần kiểm tra cả hai.

Đặt TTL là một phần hợp đồng lưu trữ, không phó mặc cho thói quen gọi `SET` của từng adapter.

### 5.4. `EXPIRE` và `PEXPIREAT`

Redis cho phép đặt hoặc cập nhật hạn key theo thời gian tương đối/tuyệt đối. Các tùy chọn có điều kiện của `EXPIRE` trong phiên bản Redis hỗ trợ có thể giúp chỉ đặt TTL nếu chưa có hoặc điều chỉnh theo hướng tăng/giảm; cần kiểm tra đúng API/version Lettuce đang dùng.

Nếu deadline nghiệp vụ đã được lưu ở dạng `expiresAt`, một lựa chọn là dùng lệnh đặt expiry tuyệt đối để tránh reset TTL khi message đến muộn. Nhưng hệ thống vẫn cần xử lý lệch đồng hồ, failover và ràng buộc theo key/slot.

## 6. Redis: xóa chủ động bằng `DEL` và `UNLINK`

`DEL` xóa key theo yêu cầu. `UNLINK` loại key khỏi keyspace rồi thực hiện công việc thu hồi bộ nhớ ở nền theo khả năng Redis hỗ trợ, hữu ích với value lớn.

```java
// Vô hiệu hóa cache sau khi sản phẩm được sửa:
long deletedCount = redis.del("product:P-101");

// Gỡ key lớn khỏi keyspace; thu hồi bộ nhớ có thể bất đồng bộ:
long unlinkedCount = redis.unlink("report:large:P-101");
```

Các số đếm biểu diễn số key được xóa/gỡ theo lệnh tại thời điểm thực thi; không phải chứng nhận data đã biến mất khỏi mọi bản sao/backup. Khi `DEL` trả 0, key có thể đã bị xóa trước đó, tự hết hạn, chưa từng có hoặc tên key bị sai.

### 6.1. Invalidation khác eviction

- **Cache invalidation:** ứng dụng biết một giá trị cache không còn đúng và chủ động xóa/cập nhật.
- **Eviction:** Redis tự loại key để đáp ứng chính sách bộ nhớ, **không cần biết dữ liệu nguồn có đổi hay không**.

Ví dụ ứng dụng sửa giá sản phẩm trong MongoDB:

```java
productRepository.updatePriceIfVersionMatches(...);
// Sau khi nguồn commit, cần invalidate cache qua cơ chế thích hợp.
redis.del("product:P-101");
```

Đây là **hai thao tác trên hai hệ**, không tạo transaction nguyên tử chung. Nếu MongoDB commit nhưng Redis `DEL` thất bại, cache có thể cũ. Với yêu cầu đáng tin cậy, dùng outbox/event để xử lý invalidate, có retry và đối soát; với dữ liệu quan trọng cần đọc nguồn xác nhận cuối cùng.

### 6.2. Invalidate key không đảm bảo ngăn mọi race

```text
T0: Reader R bắt đầu đọc sản phẩm phiên bản 7 từ MongoDB
T1: Writer W commit phiên bản 8
T2: W gọi DEL Redis thành công
T3: R hoàn tất đọc cũ và SET Redis phiên bản 7
```

Cache vừa được xóa nhưng lại chứa bản cũ. TTL giúp hạn chế thời gian tồn tại; muốn mạnh hơn có thể dùng version check, lệnh CAS có điều kiện trong Redis, lựa chọn thứ tự invalidation phù hợp hoặc chỉ sử dụng nguồn cho quyết định quan trọng.

Không đồng nhất “đã gọi DEL” với “mọi lần đọc sau đều thấy phiên bản mới”, đặc biệt khi có nhiều luồng và nhiều replica.

## 7. Redis: eviction do áp lực bộ nhớ

Redis có cơ chế `maxmemory` và chính sách `maxmemory-policy` (tùy cấu hình/phiên bản). Khi bộ nhớ dữ liệu đạt ngưỡng và một lệnh cần thêm không gian, Redis có thể **evict một hoặc nhiều key** theo chính sách để có thể tiếp tục hoạt động.

Điều này khác expiration ở chỗ key bị eviction **có thể còn TTL rất dài hoặc không có TTL**.

### 7.1. Các nhóm chính sách thường gặp

| Nhóm policy | Tập key có thể bị chọn | Lựa chọn gần đúng/ý nghĩa |
| --- | --- | --- |
| `noeviction` | Không chủ động evict key để nhận ghi mới | Các lệnh cần thêm bộ nhớ có thể bị từ chối khi vượt giới hạn |
| `allkeys-lru` | Mọi key | Ưu tiên key ít được dùng gần đây theo ước lượng LRU |
| `allkeys-lfu` | Mọi key | Ưu tiên key ít được dùng thường xuyên theo ước lượng LFU |
| `allkeys-random` | Mọi key | Chọn ngẫu nhiên |
| `volatile-lru`, `volatile-lfu` | Key **có đặt expiry** | Chọn theo ước lượng LRU/LFU trong tập eligible |
| `volatile-ttl` | Key **có đặt expiry** | Ưu tiên TTL còn lại ngắn |
| `volatile-random` | Key **có đặt expiry** | Chọn ngẫu nhiên trong tập eligible |

Danh sách là các policy phổ biến của Redis; cần xác minh tên/tập lựa chọn theo phiên bản triển khai. Các thuật toán LRU/LFU của Redis sử dụng cơ chế xấp xỉ/thống kê, **không phải cam kết chọn chính xác key ít truy cập nhất trong mọi tình huống**.

### 7.2. Hệ quả quan trọng của `volatile-*`

Nếu policy thuộc nhóm `volatile-*`, chỉ các key có expiry mới là ứng viên. Nếu không còn key đủ điều kiện mà bộ nhớ vẫn vượt ngưỡng, các lệnh cần thêm bộ nhớ **vẫn có thể bị lỗi**, dù trong Redis còn nhiều key không TTL.

Do đó không được hiểu `volatile-lru` là “Redis sẽ luôn tự dọn được cho đến khi có đủ chỗ”.

### 7.3. `noeviction` không có nghĩa dữ liệu không thể hết hạn

Ngay khi dùng `noeviction`, key đã đặt TTL **vẫn có thể hết hạn và bị xóa theo cơ chế expiration**. `noeviction` chỉ liên quan đến quyết định tự loại key **để giải phóng bộ nhớ**.

Trường hợp `SET` lỗi do áp lực bộ nhớ cần được phân loại như lỗi hạ tầng/capacity, không coi như cache miss hoặc như một lần xóa tự nguyện.

### 7.4. Mọi key có được phép bị eviction?

Câu hỏi này ảnh hưởng trực tiếp đến kiến trúc:

- Redis chỉ dùng cho **cache sản phẩm**: eviction thường chấp nhận được nếu có thể đọc lại MongoDB.
- Redis chứa **session đăng nhập**: eviction sớm làm người dùng bị đăng xuất bất ngờ; cần đánh giá SLA/session storage và chính sách phù hợp.
- Redis chứa **trạng thái duy nhất của giao dịch chưa được lưu bền ở đâu khác**: eviction có thể gây mất dữ liệu nghiệp vụ; thường không nên đối xử như cache.
- Redis chứa **rate-limit counter**: eviction sớm có thể reset bộ đếm, ảnh hưởng chính sách giới hạn tốc độ; cần xác định mức bảo đảm chống lạm dụng mong muốn.

Không nên chọn `allkeys-lru` cho mọi Redis instance nếu trong cùng instance có các loại dữ liệu có yêu cầu mất mát khác nhau. Có thể tách workload/instance hoặc thiết kế keyspace và persistence phù hợp.

### 7.5. Eviction ở Redis Cluster

Trong Redis Cluster, bộ nhớ và tập key chịu ảnh hưởng phân bố hash slot/node. Không nên lấy tổng RAM cụm rồi giả định mọi key có thể tự do dùng chung một pool memory. Một shard nóng có thể chịu áp lực eviction trước shard khác.

Hãy đo theo node: memory, fragmentation, tốc độ eviction, hit rate, keyspace và write errors. Tăng `maxmemory` cần xét cả RAM thực của host/container, bộ nhớ nền, replication buffer và các đỉnh tải, không chỉ kích thước payload của key.

## 8. Expiration, eviction và durability là ba trục riêng

Khái niệm **độ bền (durability)** hỏi dữ liệu có còn sau một loại lỗi và phục hồi hay không. Nó khác “bao lâu dữ liệu được phép sống” và “khi thiếu RAM có được loại bỏ sớm không”.

| Thuộc tính | Câu hỏi | Ví dụ |
| --- | --- | --- |
| TTL / expiration | Dữ liệu có còn hợp lệ sau mốc thời gian không? | Cache 5 phút |
| Eviction policy | Khi thiếu memory, có được loại dữ liệu chưa hết TTL không? | `allkeys-lfu` |
| Persistence | Dữ liệu có được ghi ra cơ chế lưu bền không? | Redis AOF/RDB, cơ chế đĩa của các DB |
| Replication | Có bản sao nào nhận thay đổi không? | Replica cập nhật sau primary |
| Backup/restore | Có thể khôi phục dữ liệu ở thời điểm được bảo vệ không? | Restore từ snapshot |
| Retention policy | Phải giữ thông tin tối thiểu/tối đa bao lâu? | Log giao dịch theo nghĩa vụ lưu giữ |

Ví dụ một cache Redis có thể được cấu hình lưu AOF hoặc RDB, nhưng vẫn bị eviction khi maxmemory bị vượt. Ngược lại, dữ liệu Redis không có TTL và không bị eviction chưa chắc tồn tại sau sự cố nếu durability/persistence cấu hình không đáp ứng.

**TTL không làm dữ liệu tự bền hơn; persistence không tự ngăn eviction; replication không thay cho chính sách lưu giữ.**

## 9. MongoDB: TTL index không phải bộ chọn cache eviction

MongoDB có **TTL index** cho phép hệ thống tự xóa tài liệu theo trường ngày tháng hoặc thời điểm hết hạn, ví dụ session tạm hoặc dữ liệu quan sát có vòng đời ngắn.

### 9.1. Lưu deadline và tạo TTL index

Document minh họa:

```json
{
  "_id": "session-S7",
  "userId": "U-15",
  "createdAt": {"$date":"2026-11-29T08:00:00Z"},
  "expiresAt": {"$date":"2026-11-29T09:00:00Z"}
}
```

Tạo TTL index hết hạn ở thời điểm trong `expiresAt`:

```javascript
db.sessions.createIndex(
  { expiresAt: 1 },
  { expireAfterSeconds: 0 }
)
```

`expiresAt` phải được ghi bằng kiểu **BSON Date** phù hợp, không chỉ là một chuỗi ISO tự do. Nếu thiếu trường hoặc lưu sai kiểu, tài liệu có thể không được TTL monitor chọn đúng như mong muốn.

Tại đây, `expireAfterSeconds: 0` nghĩa là thời điểm ghi ở trường được dùng làm deadline. Nếu dùng `createdAt` và `expireAfterSeconds: 3600`, mọi bản ghi theo trường đó hết hạn sau khoảng 1 giờ từ giá trị date được index.

### 9.2. Java MongoDB Sync Driver

```java
MongoCollection<Document> sessions = mongoClient
    .getDatabase("shop")
    .getCollection("sessions");

sessions.createIndex(
    Indexes.ascending("expiresAt"),
    new IndexOptions().expireAfter(0L, TimeUnit.SECONDS)
);

Instant expiresAt = Instant.now().plus(Duration.ofHours(1));

sessions.insertOne(
    new Document("_id", "session-S7")
        .append("userId", "U-15")
        .append("expiresAt", Date.from(expiresAt))
);
```

Trong thực tế index là cấu hình/schema được quản lý trong migration/deployment, **không phải tạo lặp lại với mỗi request**. Bài dùng tên tài liệu đơn giản để tập trung vào ngữ nghĩa TTL.

### 9.3. TTL monitor không xóa đúng tức khắc tại deadline

MongoDB thực hiện dọn TTL bằng một tiến trình nền. Tài liệu **có thể còn tồn tại trong collection một thời gian sau khi đến deadline**, đặc biệt khi có nhiều tài liệu hết hạn hoặc database đang tải cao.

Vì vậy, khi expiration là điều kiện **bảo mật hoặc nghiệp vụ**, đường đọc phải tự kiểm tra thời điểm:

```java
Instant now = clock.instant();

Document usable = sessions.find(
    Filters.and(
        Filters.eq("_id", "session-S7"),
        Filters.gt("expiresAt", Date.from(now))
    )
).first();
```

Điều kiện này tránh trả session có `expiresAt <= now` ngay cả khi TTL monitor chưa dọn bản ghi. Trong hệ đa node, cần nhất quán về nguồn clock và precision; truy vấn là một kiểm tra tại thời điểm đọc, không tự bảo đảm session vẫn hợp lệ **mãi sau** khi response được trả.

### 9.4. Xóa chủ động MongoDB

```java
DeleteResult result = sessions.deleteOne(
    Filters.eq("_id", "session-S7")
);

long deleted = result.getDeletedCount();
```

`deleted == 0` không phân biệt “đã TTL xóa”, “bị xóa chủ động trước đó” hay “chưa tồn tại”. Với xóa nghiệp vụ quan trọng, cần một operation record hoặc nhật ký bảo đảm được thiết kế rõ ràng; đừng dựa vào `deletedCount` để chứng nhận nguyên nhân.

### 9.5. TTL index khác eviction

TTL index của MongoDB xóa tài liệu vì **điều kiện thời gian**; không tự chọn document “ít sử dụng nhất” khi RAM đầy như cache Redis. MongoDB có cơ chế bộ nhớ, cache và lưu trữ đĩa của database, nhưng không nên hiểu TTL index là `maxmemory-policy` cho tài liệu.

TTL index MongoDB cũng không phải giải pháp đảm bảo xóa đúng hạn giây trong yêu cầu pháp lý; cần xem xét dọn bất đồng bộ, replica, backup và kiểm chứng.

## 10. Cassandra: TTL làm giá trị hết hiệu lực và tạo tombstone

Cassandra là kho wide-column phân tán. TTL có thể được gắn vào dữ liệu khi ghi, thường cho các cell/cột theo ngữ nghĩa CQL. Khi TTL qua, dữ liệu không còn được coi là giá trị còn sống theo quy tắc đọc, nhưng quá trình thu hồi dung lượng không đồng nghĩa xóa byte ngay tại mốc đó.

### 10.1. Ví dụ CQL và Java

```sql
CREATE TABLE temporary_tokens_by_id (
    token_id text PRIMARY KEY,
    payload text
);
```

Ghi với TTL 3.600 giây:

```sql
INSERT INTO temporary_tokens_by_id (token_id, payload)
VALUES ('T-701', '...') USING TTL 3600;
```

Dùng Cassandra Java Driver 4.x:

```java
PreparedStatement insert = cqlSession.prepare(
    "INSERT INTO temporary_tokens_by_id " +
    "(token_id, payload) VALUES (?, ?) USING TTL ?"
);

BoundStatement statement = insert.bind(
    tokenId,
    payload,
    3600
);

cqlSession.execute(statement);
```

`CqlSession` được khởi tạo và tái sử dụng lâu dài. TTL tính theo giây; không giả định Cassandra hỗ trợ mọi đơn vị hoặc độ phân giải như Redis `PEXPIRE`.

### 10.2. TTL trong Cassandra không đơn giản là xóa hàng vật lý

Khi TTL hết hạn, dữ liệu hết hiệu lực và được quản lý thông qua cơ chế **tombstone**. Các bản ghi/giá trị hết hạn còn có thể được phản ánh trong cấu trúc lưu trữ tới khi compaction và điều kiện thu gom tombstone cho phép giải phóng.

Điểm cần biết:

- TTL có thể áp dụng theo **cell/column**, không nên suy ra toàn bộ hàng luôn biến mất cùng lúc nếu các field được ghi ở thời điểm khác nhau hoặc với TTL khác nhau.
- Cập nhật một field có thể thay đổi thời hạn tồn tại của field đó, ảnh hưởng khả năng đọc đồng nhất giữa các cột.
- TTL nhiều dữ liệu ở cùng mốc có thể tạo **nhiều tombstone**, làm truy vấn/compaction nặng.
- Phải xét `gc_grace_seconds`, repair, trạng thái replica và chính sách xóa/tombstone để tránh những rủi ro như dữ liệu đã xóa xuất hiện trở lại trong một số cấu hình sự cố.
- Dọn tombstone và thu hồi disk là **quá trình vận hành** phụ thuộc SSTable/compaction và trạng thái cluster, không phải hành động xóa byte tức thời.

### 10.3. Xóa chủ động Cassandra

```sql
DELETE FROM temporary_tokens_by_id
WHERE token_id = 'T-701';
```

`DELETE` tạo trạng thái xóa được truyền theo cơ chế của Cassandra, thường liên quan tombstone và eventual cleanup. Nó **không phải** phép xóa vật lý ngay trên mọi replica.

Với dữ liệu bắt buộc được xóa chính xác về mặt compliance, cần một workflow có kiểm chứng theo phạm vi replica, repair, backup và retention; không chỉ gọi CQL `DELETE` rồi tuyên bố toàn bộ byte đã biến mất.

### 10.4. Cassandra không có khái niệm eviction cache thay cho retention

Cassandra có cache/memory management nội bộ nhưng không có mô hình “dữ liệu chính trong bảng có thể bị evict khi RAM đầy rồi mất khỏi database” theo `allkeys-lru` của Redis. Các giá trị được lưu theo cơ chế lưu trữ bền của Cassandra; áp lực bộ nhớ dẫn đến tuning, backpressure hoặc lỗi tài nguyên, **không phải tự ý xóa hàng còn hợp lệ để nhường chỗ như cache**.

Do đó, đừng nhầm “data không còn trong cache nội bộ” với “Cassandra đã xóa record”.

## 11. Neo4j: thời hạn là hợp đồng ứng dụng và quy trình dọn

Neo4j lưu node, relationship và properties. Không nên mặc định Neo4j có một hành vi TTL key giống Redis hoặc TTL index xóa node tự động giống MongoDB cho mọi cấu hình.

Một phương án phổ biến: lưu trường deadline và thực hiện **kiểm tra khi đọc + tác vụ dọn có lịch**.

### 11.1. Lưu thời điểm hết hạn

```cypher
MERGE (s:TemporarySession {id: $id})
SET s.userId = $userId,
    s.expiresAtEpochMs = $expiresAtEpochMs
```

Ứng dụng Java truyền `expiresAtEpochMs` dạng số nguyên mili-giây UTC từ `Instant`; tên trường có đơn vị rõ để không nhầm giây và mili-giây.

Khi đọc:

```cypher
MATCH (s:TemporarySession {id: $id})
WHERE s.expiresAtEpochMs > $nowEpochMs
RETURN s.id AS id, s.userId AS userId
```

Lệnh đọc kiểm tra hiệu lực ngay tại thời điểm truy vấn. Nếu task dọn chưa chạy, node hết hạn vẫn không được coi là session hợp lệ.

### 11.2. Xóa theo job

```cypher
MATCH (s:TemporarySession)
WHERE s.expiresAtEpochMs <= $nowEpochMs
WITH s LIMIT $batchSize
DETACH DELETE s
```

Ví dụ dùng `DETACH DELETE` để xóa cả node và các relationship liên quan. **Đó là lựa chọn mạnh**: nếu relationship còn ý nghĩa nghiệp vụ hoặc phải giữ theo audit, cần thiết kế khác. Với số lượng lớn, chạy từng batch và đo thời gian transaction, lock, số quan hệ, database load; không xóa hàng triệu node trong một transaction chỉ vì deadline đã qua.

Một index phù hợp cho `expiresAtEpochMs` có thể giúp công việc tìm node hết hạn; hãy kiểm tra execution plan trên phiên bản Neo4j đang chạy. Tác vụ dọn có thể do scheduler ứng dụng, nền tảng job hoặc cơ chế mở rộng phù hợp điều phối; không coi việc tồn tại property `expiresAtEpochMs` là đủ để node tự biến mất.

### 11.3. Ví dụ chạy cleanup trong Java

```java
long nowEpochMs = clock.instant().toEpochMilli();

try (Session session = driver.session()) {
    int removed = session.executeWrite(tx -> {
        Result result = tx.run(
            """
            MATCH (s:TemporarySession)
            WHERE s.expiresAtEpochMs <= $now
            WITH s LIMIT $limit
            DETACH DELETE s
            RETURN count(*) AS deleted
            """,
            Map.of("now", nowEpochMs, "limit", 100)
        );
        return result.single().get("deleted").asInt();
    });
    // Ghi nhận removed; nếu đạt 100, job có thể lặp batch tiếp.
}
```

Đây là **mẫu minh họa**, cần kiểm tra khả năng thực thi/truy vấn theo phiên bản Neo4j và bảo đảm biến `count(*)` phản ánh đúng những hàng đã xóa. Nếu không cần relationship, có thể dùng `DELETE`; nếu còn relationship, `DETACH DELETE` phải được cân nhắc về tác động và chi phí.

Một job dọn tự viết phải an toàn khi chạy lại, không tạo vấn đề khi nhiều instance scheduler cùng khởi động và phải có cơ chế giới hạn số batch/độ dài chạy để không làm nghẽn workload nghiệp vụ.

## 12. So sánh MongoDB, Redis, Cassandra và Neo4j

| Cơ chế | Redis | MongoDB | Cassandra | Neo4j |
| --- | --- | --- | --- | --- |
| **Expiration tự động** | TTL/expiry tại key, lazy + active | TTL index, monitor nền xóa document | TTL khi ghi làm cell hết hiệu lực; tombstone | Thường cần kiểm tra deadline ở ứng dụng và cleanup job, hoặc giải pháp tương thích đã kiểm chứng |
| **Xóa chủ động** | `DEL`/`UNLINK` | `deleteOne`/`deleteMany` | CQL `DELETE`, tombstone | Cypher `DELETE`/`DETACH DELETE` |
| **Eviction do RAM** | Có chính sách `maxmemory-policy` cho key | Không có key eviction nghiệp vụ tương đương | Không xóa hàng bền chỉ vì cache RAM thiếu | Không mặc định evict node khỏi dataset vì RAM thiếu |
| **Xóa vật lý trễ** | Expiry active/lazy; `UNLINK` thu hồi nền | TTL monitor; lưu trữ/backup theo hệ | Compaction, tombstone, repair | Job chạy sau deadline; database/backup riêng |
| **Đơn vị/mốc thời gian** | TTL giây/mili-giây, expiry tuyệt đối tùy lệnh | BSON Date và `expireAfterSeconds` | TTL theo giây khi ghi | Kiểu property và clock do thiết kế quy định |
| **Rủi ro chính** | Cache miss bất ngờ, OOM, reset TTL, failover | Dọn không kịp, dữ liệu hết hạn vẫn hiện nếu chỉ kiểm tra sự tồn tại | Tombstone nhiều, repair/compaction, cell TTL khác nhau | Job không chạy, xóa nhầm relationship, query dọn quá lớn |

**Không áp dụng chính sách của một kho cho kho khác chỉ vì cả bốn đều lưu dữ liệu NoSQL.** Ví dụ không nên tìm `volatile-lru` trong MongoDB; không nên thiết kế TTL Cassandra bằng cách tưởng rằng expired row được thu hồi ngay; không nên để session Neo4j chỉ phụ thuộc vào cleanup job.

## 13. Thiết kế port Java theo ý nghĩa vòng đời

Một abstraction `delete(key)` quá chung không nói được **ý định** xóa. Có thể phân biệt port và hành vi trong ứng dụng:

```java
public interface ExpiringCache {
    Optional<String> get(String key);

    void put(
        String key,
        String payload,
        Duration ttl
    );

    void invalidate(String key);
}

public interface OwnedRecordStore {
    Optional<OwnedRecord> findActive(String id, Instant now);

    void markDeleted(
        String id,
        String operationId,
        Instant deletedAt
    );
}

public record OwnedRecord(
    String id,
    String payload,
    Instant expiresAt
) {}
```

- `ExpiringCache` có thể do Redis adapter hiện thực. `invalidate` là **yêu cầu chủ động**, không phải eviction.
- `OwnedRecordStore` quản lý dữ liệu có thẩm quyền, biết về trạng thái xóa và audit nghiệp vụ.
- `findActive` phải bảo đảm chỉ trả bản ghi được coi là hợp lệ theo hợp đồng, dù chưa cleanup vật lý.

### 13.1. Đừng cố truy nguyên nguyên nhân từ cache miss

```java
Optional<String> cached = cache.get(key);
if (cached.isEmpty()) {
    // KHÔNG thể biết đó là:
    // TTL expired, explicit invalidation,
    // eviction, chưa cache lần nào hay key sai.
    return source.findById(id);
}
```

Nếu nghiệp vụ thực sự cần **lý do xóa**, hãy ghi lý do từ **nơi ra quyết định** hoặc qua event/audit:

```java
public enum DeletionReason {
    USER_REQUEST,
    BUSINESS_REVOKE,
    RETENTION_EXPIRED
}
```

Không cố dùng một giá trị `null` từ Redis để tái dựng đầy đủ lịch sử nguyên nhân. Trạng thái eviction thường được quan sát bằng metric/policy, không phải một transaction nghiệp vụ có request ID.

### 13.2. Khi nào cần tombstone ở tầng ứng dụng?

Một **application tombstone** có thể là record `deleted=true` hoặc `deletedAt` dùng để báo rằng một đối tượng từng tồn tại nhưng hiện bị xóa. Nó giúp consumer không tạo lại bản ghi đã xóa khi nhận sự kiện cũ, và phục vụ đối soát.

Tombstone ứng dụng **khác** tombstone nội bộ của Cassandra. Một cái là **hợp đồng dữ liệu nghiệp vụ**, cái còn lại là **cơ chế lưu trữ và replication**.

Ví dụ:

```json
{
  "id": "P-101",
  "version": 15,
  "deleted": true,
  "deletedAt": "2026-11-29T09:00:00Z"
}
```

Nếu consumer nhận sự kiện cập nhật version 14 sau sự kiện xóa version 15, nó không được tái tạo sản phẩm chỉ vì thấy update đến muộn.

## 14. Dữ liệu gốc, cache và projection: nơi nào có quyền quyết định xóa?

Ví dụ kiến trúc Java:

- **MongoDB:** dữ liệu sản phẩm và tài khoản có thẩm quyền.
- **Redis:** cache sản phẩm và một số session.
- **Cassandra:** nhật ký hoạt động phục vụ truy vấn theo thời gian.
- **Neo4j:** graph projection quan hệ sản phẩm/người dùng.

Khi người dùng yêu cầu xóa tài khoản, xóa key Redis **không đủ**. Cần định nghĩa ai sở hữu trạng thái chính, dữ liệu liên quan nằm ở đâu và các bản sao phải được xóa hoặc ẩn theo hợp đồng nào.

```mermaid
sequenceDiagram
    participant API as Account API
    participant DB as MongoDB source
    participant OUT as Outbox / broker
    participant R as Redis consumer
    participant C as Cassandra consumer
    participant G as Neo4j consumer

    API->>DB: Mark deleted + version 21 + outbox
    DB-->>API: Source committed
    DB->>OUT: Publish AccountDeleted(eventId, version=21)
    OUT-->>R: Invalidate cache/session
    OUT-->>C: Apply retention/delete workflow
    OUT-->>G: Remove/anonymize graph projection
    R-->>OUT: Ack with idempotency
    C-->>OUT: Ack with idempotency
    G-->>OUT: Ack with idempotency
```

Trong sơ đồ, “source committed” **chưa đồng nghĩa mọi kho đã xóa xong**. API phải công bố rõ khi nào yêu cầu được tiếp nhận, khi nào xử lý hoàn tất và khi nào có bằng chứng xóa theo phạm vi đã hứa.

### 14.1. Xóa trong hệ phân tán là một workflow

Một workflow tin cậy cần:

1. **ID yêu cầu xóa** bền vững để retry không tạo yêu cầu khác.
2. **Version/tombstone** tại nguồn để chống sự kiện cũ tạo lại dữ liệu.
3. **Outbox hoặc hàng đợi bền vững** để không mất ý định xóa nếu tiến trình chết giữa chừng.
4. **Consumer idempotent** cho từng kho; xóa một key đã không còn nên là trạng thái chấp nhận được khi phù hợp.
5. **Theo dõi trạng thái theo đích** để biết Redis/MongoDB/Cassandra/Neo4j đã xử lý hay chưa.
6. **Đối soát và replay** khi consumer lỗi, thay đổi schema hoặc có sự kiện đến sai thứ tự.
7. **Xử lý backup và retention** theo chính sách pháp lý/nghiệp vụ, không tuyên bố xóa hoàn toàn chỉ dựa trên online stores.

Nếu sự kiện xóa bị mất mà TTL tự hết hạn ở một cache, các projection còn lại vẫn có thể giữ dữ liệu. Vì vậy expiration và explicit deletion là cơ chế bổ sung, không thay thế nhau.

## 15. Dữ liệu hết hạn có thể xuất hiện lại nếu thiết kế sai

Một số nguyên nhân phổ biến:

### 15.1. Rebuild cache từ nguồn chưa kiểm tra deadline

```text
T0: cache session hết hạn
T1: request đọc cache -> miss
T2: service đọc bản session cũ vẫn còn trong MongoDB
T3: service SET lại Redis với TTL 10 phút
```

Nếu MongoDB TTL monitor chưa dọn và service chỉ kiểm tra `findById`, session đã hết hiệu lực được **hồi sinh**.

Cách đúng: nguồn/ứng dụng kiểm tra `expiresAt > now` trước khi rebuild; nếu đã hết hạn, không cấp quyền và có thể chủ động dọn theo chính sách.

### 15.2. Sự kiện đến muộn reset TTL

```text
Session S có absolute expiry 12:00
11:59: consumer bị tạm ngắt
12:03: consumer nhận event cũ
12:03: consumer SETEX S 600 -> session sống đến 12:13
```

Nếu event mang deadline tuyệt đối, consumer phải tính thời gian còn lại và **không tạo key** khi đã quá hạn. Không lấy TTL toàn phần của thời điểm tạo gốc rồi reset khi message đến muộn.

### 15.3. Đọc đồng thời ghi lại cache cũ

Một request đọc bản v7 chậm hơn request sửa nguồn thành v8 rồi invalidate cache. Sau invalidate, request cũ SET Redis v7. Cần version-aware cache write, thứ tự invalidation phù hợp hoặc không dùng cache cho quyết định yêu cầu đọc mới nhất.

### 15.4. Restore backup cũ

Khi phục hồi backup, các bản ghi từng bị xóa có thể xuất hiện lại nếu không áp dụng lại tombstone/event hoặc có quy tắc retention/reconciliation sau restore. Đây là lý do lưu **tombstone nghiệp vụ hoặc sổ yêu cầu xóa** đủ lâu quan trọng hơn việc chỉ trông chờ TTL trong kho đang chạy.

## 16. Quan hệ với độ bền, retention và quyền riêng tư

Một chính sách “giữ log 30 ngày” không tự tương đương “TTL 30 ngày ở tất cả hệ”. Cần xác định:

- **Thời điểm bắt đầu:** thời điểm phát sinh sự kiện, thời điểm ingestion hay thời điểm ghi vào từng kho?
- **Đối tượng phải xóa:** dữ liệu gốc, bản sao, index, cache, graph, event, log ứng dụng, backup.
- **Điều kiện giữ lâu hơn:** yêu cầu pháp lý, điều tra, audit hoặc hold hợp lệ.
- **Bằng chứng hoàn thành:** record có request ID, đối soát từng đích, thời điểm xử lý, cảnh báo khi quá hạn.
- **Cách phục hồi:** backup có thể chứa dữ liệu đã xóa; sau restore cần tái áp dụng yêu cầu xóa hoặc bảo đảm xử lý theo chính sách.
- **Độ trễ dọn:** TTL monitor, compaction, job và replication có thể trễ; không nên hứa deadline xóa vật lý mà hệ không thực hiện được.

### 16.1. Không dùng TTL như cơ chế ủy quyền duy nhất

Với token hoặc session bảo mật, ngoài TTL cần xét:

- Xóa/revoke chủ động khi người dùng đăng xuất, đổi mật khẩu hoặc tài khoản bị khóa.
- Kiểm tra trạng thái quyền mới nhất nếu nghiệp vụ yêu cầu.
- Token tự chứa có expiry riêng; xóa bản session Redis không mặc nhiên vô hiệu hóa mọi token đã phát nếu hệ xác minh token mà không tra nguồn.
- Eviction sớm và Redis failover cần được coi như đường lỗi, không tự tin rằng “còn key thì có quyền, mất key thì đã revoke thành công”.

Bảo vệ dữ liệu và bảo đảm quyền truy cập là chính sách nhiều tầng, không chỉ một cài đặt TTL.

## 17. Xử lý lỗi và retry của lệnh xóa

Giống lệnh ghi, một lệnh xóa có thể **được áp dụng rồi response bị mất**:

```text
Client gửi DEL key
Redis thực hiện DEL
Mạng mất ACK
Client timeout
```

Client không biết lệnh đã áp dụng hay chưa, nhưng thao tác `DEL` theo key thường **có thể retry an toàn về mặt trạng thái đích**: nếu key đã mất, xóa lại vẫn đạt trạng thái không còn key. Tuy nhiên:

- Không được coi **deletedCount=0** ở lần retry là bằng chứng “lần trước chưa xóa” hoặc “không có tác dụng phụ”.
- Nếu key có thể được tạo lại giữa hai lần xóa, retry `DEL` mù có thể xóa **một giá trị mới hợp lệ**. Cần version/generation hoặc điều kiện nếu có race.
- Nếu hành động xóa cần phát event, thu phí, ghi audit, hãy bảo đảm các tác dụng phụ đó **idempotent theo operation ID**.
- Với Cassandra/Neo4j, việc xóa có thể làm thay đổi tombstone/relationship và chi phí khác với Redis; không suy ra mọi lần retry đều không có tác dụng phụ hạ tầng.

### 17.1. Bảng phân biệt lỗi

| Tình huống | Cách diễn giải | Không nên làm |
| --- | --- | --- |
| Cache GET trả nil | Cache miss, nguyên nhân chưa biết | Gán chắc là eviction |
| Redis `TTL=-1` | Key tồn tại không có expiry | Nghĩ rằng key đã hết hạn |
| Redis `maxmemory` làm SET lỗi | Áp lực tài nguyên/chính sách | Ghi nhận như một `NOT_FOUND` |
| MongoDB record hết hạn nhưng còn vật lý | TTL monitor chưa dọn hoặc dữ liệu không khớp index | Cấp quyền chỉ vì document còn |
| Cassandra TTL làm dữ liệu mất hiệu lực | Hết hạn logic, tombstone/compaction riêng | Khẳng định disk được giải phóng ngay |
| Neo4j cleanup job lỗi | Node quá hạn có thể còn tồn tại | Coi job lỗi là dữ liệu vẫn hợp lệ |
| Lệnh delete timeout | Kết quả chưa xác định cho client | Kết luận chắc chắn chưa delete |
| Event xóa trùng | Cùng một ý định xử lý lại | Tạo audit/tác dụng phụ nhân đôi |

## 18. Giám sát: biết vì sao dữ liệu mất và khi nào cần hành động

### 18.1. Redis

Các tín hiệu hữu ích:

- `expired_keys`: số key bị hết hạn đã xử lý bởi Redis.
- `evicted_keys`: số key bị loại theo chính sách bộ nhớ.
- `keyspace_hits` và `keyspace_misses`: xu hướng hit/miss, **không phân loại nguyên nhân từng miss**.
- `used_memory`, `maxmemory`, fragmentation/RSS, write errors, replication lag.
- Số key có TTL và không TTL theo namespace nếu quan sát được bằng phương án sampling/kiểm kê chi phí hợp lý.

Nếu `evicted_keys` tăng nhanh đồng thời cache miss rate và tải MongoDB tăng, có thể cache đang thiếu capacity hoặc policy không phù hợp. Nếu `expired_keys` tăng theo đúng cửa sổ TTL và hit rate vẫn ổn, đó có thể là hành vi dự kiến.

**Lưu ý:** keyspace notifications của Redis có thể hỗ trợ quan sát sự kiện expired/evicted/delete theo cấu hình, nhưng **không nên coi Pub/Sub notifications là audit log bền vững hoặc cơ chế thực hiện side effect đúng một lần**. Khi subscriber ngắt, thông báo có thể bị bỏ lỡ.

### 18.2. MongoDB, Cassandra, Neo4j

| Hệ | Tín hiệu cần đo | Cảnh báo tiêu biểu |
| --- | --- | --- |
| MongoDB | TTL monitor progress, số document quá hạn chưa xóa, delete throughput, query latency | Backlog tài liệu đã hết hạn tăng, query không lọc deadline |
| Cassandra | Tombstone/read warnings, SSTable/compaction backlog, disk usage, repair status, read latency | TTL gây tombstone nhiều, read timeout, repair không kịp |
| Neo4j | Tuổi node quá hạn chưa dọn, số batch xóa, lock/transaction time, graph query load | Job dọn bị ngắt hoặc xóa quá nhiều quan hệ |
| Liên hệ đa kho | Event/deletion backlog, projection lag, tỷ lệ đích đã xử lý xóa, replay errors | Một đích không hoàn tất xóa dù nguồn đã xác nhận |

Metric/tên field có thể khác giữa phiên bản driver/server; không hard-code chỉ số vận hành mà chưa xác minh sản phẩm/phiên bản triển khai.

### 18.3. Capacity model minh họa

Giả sử một dịch vụ cache thêm trung bình **5.000 key/giây**, các key có TTL 300 giây, không có ghi đè key, không eviction sớm và đạt trạng thái ổn định. Số key còn sống xấp xỉ:

\[
N \approx 5000 \times 300 = 1\,500\,000\ \text{key}
\]

Nếu **mỗi giá trị** trung bình 1 KiB thì chỉ riêng payload đã xấp xỉ 1,43 GiB. **Tổng RAM thực tế lớn hơn** vì key, metadata, allocator overhead, hash table, fragmentation, connection buffer và nhiều yếu tố khác.

Số này **không dự báo chính xác RAM**; nó giúp nhận ra TTL dài và tốc độ tạo key ảnh hưởng trực tiếp footprint. Nếu có eviction, cập nhật key lặp hoặc key sống dài không TTL, giả định phải đổi.

## 19. Chiến lược kiểm thử vòng đời dữ liệu

### 19.1. Kiểm tra TTL và invalidation

| Test | Kỳ vọng |
| --- | --- |
| Redis key với TTL 2 giây, đọc ngay | Có dữ liệu trước thời điểm hết hạn nếu chưa bị xóa/evict |
| Redis key đã hết hạn, đọc sau deadline | Không trả giá trị cũ trong ngữ nghĩa lookup |
| `SET` ghi đè key có TTL | Kiểm tra TTL theo option thực tế; không vô tình kéo dài vô hạn |
| `DEL` một key không tồn tại | Không coi là sự cố nếu contract delete idempotent |
| `maxmemory` theo `noeviction` | Ghi có thể lỗi khi cần thêm bộ nhớ; key có TTL vẫn có thể hết hạn |
| `allkeys-*` dưới memory pressure | Có thể mất key trước TTL; ứng dụng fallback nguồn |
| Mongo TTL index có document quá hạn | Dữ liệu có thể còn vật lý đến khi monitor dọn |
| Mongo query lọc `expiresAt > now` | Không trả session quá hạn dù tài liệu chưa bị dọn |
| Cassandra TTL hết hạn | Giá trị không còn hợp lệ; kiểm tra tombstone/compaction riêng |
| Neo4j job dọn bị tắt | Query nghiệp vụ vẫn lọc deadline |
| Event xóa phát hai lần | Consumer không nhân đôi tác dụng phụ nghiệp vụ |
| Event cũ đến sau event delete mới | Không tái tạo dữ liệu đã xóa |
| Restore từ snapshot cũ | Tái áp dụng sổ xóa/tombstone theo chính sách |

### 19.2. Tránh kiểm thử thời gian quá mong manh

Một test ngủ chính xác `Thread.sleep(2000)` rồi khẳng định document MongoDB đã bị TTL monitor xóa là sai về hợp đồng: background cleanup không hứa xong đúng giây thứ hai.

Phân loại test:

- **Unit test logic deadline:** inject `Clock.fixed`, kiểm tra biên `now == expiresAt` là hết hạn.
- **Integration test Redis:** dùng TTL ngắn, polling trong một deadline rộng hợp lý và xác minh semantics, không dựa vào scheduling tuyệt đối.
- **Integration test MongoDB:** kiểm tra query không trả dữ liệu hết hạn ngay cả khi TTL monitor chưa kịp xóa; test cleanup riêng với khoảng chờ thích hợp.
- **Integration test Cassandra:** xác minh read semantics sau TTL; metric compaction và tombstone là bài test vận hành riêng.
- **Integration test Neo4j:** tách test filter deadline và test scheduler/delete job.

### 19.3. Java unit test dùng clock giả

```java
@Test
void expiresExactlyAtDeadline() {
    Instant deadline = Instant.parse("2026-12-01T00:00:00Z");
    ExpiringValue<String> token =
        new ExpiringValue<>("token", deadline);

    Clock before = Clock.fixed(
        deadline.minusMillis(1), ZoneOffset.UTC
    );
    Clock at = Clock.fixed(
        deadline, ZoneOffset.UTC
    );

    assertFalse(token.isExpired(before));
    assertTrue(token.isExpired(at));
}
```

Test này chứng minh **quy tắc ứng dụng**, không chứng minh Redis/MongoDB/Cassandra đã thu hồi byte ở đúng deadline.

## 20. Bài tập vận dụng

### Bài tập A: TTL chưa hết nhưng cache mất

Redis có key `product:P-77` với TTL 900 giây. Sau 20 giây, Java `GET` trả nil. Người dùng hỏi “có phải TTL cấu hình sai?”.

**Yêu cầu:** nêu ít nhất bốn nguyên nhân có thể và metric cần xem.

**Gợi ý:** key đã bị xóa do invalidation, bị eviction dưới `maxmemory`, chưa ghi thành công, bị failover/đọc từ môi trường khác, hoặc logic key namespace sai. `TTL=-2` chỉ chứng minh key vắng mặt tại thời điểm truy vấn. Kiểm tra `evicted_keys`, `expired_keys`, hit/miss, OOM, log invalidation, routing/cluster và trạng thái write ACK.

### Bài tập B: session MongoDB đã quá hạn nhưng còn trong collection

Một document `expiresAt=12:00:00Z` vẫn tồn tại lúc 12:00:30Z. Hệ thống cấp quyền vì `findById` vẫn thấy document.

**Câu hỏi:** lỗi nằm ở MongoDB hay ở hợp đồng đọc session? Sửa thế nào?

**Gợi ý:** TTL monitor không đảm bảo xóa vật lý ngay. Dịch vụ phải lọc `expiresAt > now` hoặc kiểm tra deadline ở nguồn đáng tin, đồng thời chạy TTL index/job dọn và giám sát backlog. Việc document còn tồn tại không được đồng nghĩa còn hiệu lực.

### Bài tập C: chọn eviction policy cho hai loại dữ liệu

Redis instance chứa:

- Cache sản phẩm có thể tái tạo từ MongoDB.
- Rate-limit counter có tác động chống lạm dụng.

**Yêu cầu:** giải thích rủi ro khi dùng `allkeys-lru`, đề xuất cách cô lập workload hoặc mô hình lưu trữ phù hợp.

**Gợi ý:** eviction counter làm reset giới hạn sớm. Có thể tách instance/cluster hoặc thiết kế rate limiting có semantics phù hợp, giới hạn bộ nhớ và lựa chọn policy theo khả năng chịu mất của từng loại dữ liệu. Không chọn policy chỉ vì hit rate cache.

### Bài tập D: TTL Cassandra gây tombstone nhiều

Một bảng lưu sự kiện có TTL ngắn, ghi hàng chục nghìn bản ghi mỗi giây. Sau vài ngày, truy vấn chậm và có cảnh báo tombstone.

**Yêu cầu:** nêu mối quan hệ giữa TTL, tombstone, compaction, partition size và repair; đề xuất các chỉ số cần quan sát.

**Gợi ý:** TTL tạo dữ liệu hết hiệu lực và tombstone cần xử lý. Xem lại partition model/time bucket, TTL phân bố, compaction strategy, repair schedule, `gc_grace_seconds` và read pattern. Không “chữa” bằng giảm bừa `gc_grace_seconds` khi chưa hiểu nguy cơ dữ liệu xóa xuất hiện lại.

### Bài tập E: xóa tài khoản xuyên nhiều kho

MongoDB đã ghi `AccountDeleted(version=21)`. Redis xóa cache thành công, Neo4j consumer ngắt trong 2 giờ, Cassandra còn lịch sử sự kiện theo chính sách riêng.

**Yêu cầu:** xác định khi nào được báo “đã tiếp nhận”, khi nào được báo “đã hoàn tất”, và cách chứng minh xóa đúng phạm vi.

**Gợi ý:** báo “đã tiếp nhận/xác nhận tại nguồn” ngay khi transaction nguồn và outbox commit theo contract; chỉ báo “hoàn tất” khi các mục tiêu được yêu cầu đã xử lý và đối soát. Ghi trạng thái theo đích, retry với cùng event ID, chống resurrection khi replay, quản lý backup và exception retention theo chính sách. Không đồng nhất xóa Redis với xóa toàn hệ.

## 21. Checklist thiết kế vòng đời dữ liệu trong Java/NoSQL

Trước khi triển khai, hãy tự trả lời:

1. **Ai là nguồn sự thật?** Dữ liệu có được phép mất trước TTL vì eviction không?
2. **Cái gì kích hoạt xóa?** Deadline, yêu cầu người dùng, sự kiện nghiệp vụ hay memory pressure?
3. **Mốc thời gian do ai quản lý?** TTL tương đối hay `expiresAt` tuyệt đối, UTC/clock, precision?
4. **Hết hiệu lực có được kiểm tra khi đọc?** Nếu job dọn trễ thì có lộ dữ liệu không hợp lệ?
5. **Cập nhật có reset TTL không?** Redis `SET` hay consumer event đến muộn có kéo dài hạn sai không?
6. **Dọn vật lý chạy lúc nào?** Redis active expiration, Mongo TTL monitor, Cassandra compaction, Neo4j scheduler?
7. **Eviction policy ra sao?** `maxmemory`, phạm vi key đủ điều kiện, write failure, áp lực theo shard?
8. **Xóa chủ động có idempotent không?** Timeout, retry, key được tạo lại, operation ID?
9. **Có bản sao nào giữ dữ liệu?** Cache, projection, event, search index, replica, backup?
10. **Sự kiện sai thứ tự có hồi sinh dữ liệu không?** Version, tombstone và ordering policy có rõ?
11. **Bằng chứng xóa là gì?** Xác nhận nguồn, trạng thái consumer, đối soát, retention/backup?
12. **Giám sát những gì?** Expired/evicted, OOM, backlog, tombstone, compaction, cleanup lag?
13. **Test được ranh giới thời gian không?** Clock giả, integration test, failover và timeout?
14. **Có đúng chính sách bảo mật và tuân thủ không?** Không dùng TTL làm bằng chứng duy nhất cho revocation/xóa hoàn toàn.

## 22. Ghi nhớ

- **Expiration** là hết hiệu lực theo thời gian; **explicit deletion** là yêu cầu xóa có chủ đích; **eviction** là tự loại dữ liệu do áp lực tài nguyên. Ba cơ chế không đồng nghĩa.
- **Một cache miss không cho biết nguyên nhân.** Redis `TTL=-2` chỉ cho biết key không tồn tại ở thời điểm kiểm tra, không phân biệt expired, deleted hay evicted.
- **Redis TTL và eviction độc lập.** `noeviction` không chặn TTL; `allkeys-*` có thể loại key chưa hết hạn; `volatile-*` chỉ xét key có expiry theo policy.
- **MongoDB TTL index dọn bất đồng bộ.** Nếu deadline là điều kiện truy cập, cần lọc `expiresAt` khi đọc thay vì chờ monitor.
- **Cassandra TTL liên quan tombstone và compaction.** Hết hạn không có nghĩa disk/replica đã được dọn vật lý; kiểm soát repair, partition và thời gian lưu.
- **Neo4j thường cần quy trình deadline và cleanup riêng.** Dùng filter lúc đọc, job dọn theo batch và cân nhắc tác động của xóa relationship.
- **Độ bền khác vòng đời.** Persistence, replication, backup, retention, expiration và eviction đều cần thiết kế riêng.
- **Xóa đa kho là một workflow có thể đối soát.** Xác định nguồn dữ liệu, operation ID, version/tombstone, outbox, consumer idempotent, replay và chính sách backup.
- **Bảo đảm phải viết ở cấp use case:** dữ liệu hết hạn không được dùng; dữ liệu xóa chủ động không được tái sinh từ sự kiện cũ; dữ liệu có thẩm quyền không được mất chỉ vì cache thiếu RAM.
