# Làm mất hiệu lực bộ nhớ đệm khi dữ liệu thay đổi

Trong **dataflow programming**, một giá trị thường được tính từ một hoặc nhiều đầu vào rồi chuyển tiếp đến các bước tiếp theo. Để tránh tính lại cùng một kết quả, hệ thống có thể lưu kết quả trung gian trong **cache**. Nhưng khi dữ liệu nguồn thay đổi, kết quả đã lưu có thể không còn đúng. Nếu pipeline tiếp tục sử dụng giá trị cũ, các bước phía sau sẽ tính toán trên dữ liệu lỗi thời và có thể phát ra kết quả sai.

**Cache invalidation** là quá trình đánh dấu hoặc loại bỏ các giá trị cache không còn hợp lệ khi dữ liệu phụ thuộc thay đổi. Trong tính toán gia tăng, invalidation cần đi theo quan hệ phụ thuộc: khi một đầu vào đổi, những kết quả dẫn xuất từ đầu vào đó phải được xác định, vô hiệu hóa và tính lại khi cần.

Bài này giải thích cách mô hình hóa phụ thuộc của cache, so sánh TTL với invalidation theo sự kiện, phân biệt cache-aside/write-through/write-behind, xử lý race condition, versioning, cache phân tán và cách tránh làm mất lợi ích của tính toán gia tăng khi dữ liệu thay đổi.

## 1. Vì sao cache cần được vô hiệu hóa?

Giả sử một hệ thống tính hồ sơ khách hàng từ dữ liệu tài khoản và lịch sử giao dịch:

```mermaid
flowchart TD
    A["Account data"] --> P["Customer profile"]
    T["Transactions"] --> S["Spending summary"]
    P --> R["Risk score"]
    S --> R
    S --> D["Dashboard"]
    R --> D
```

Nếu tài khoản thay đổi địa chỉ, cache của hồ sơ khách hàng và dashboard có thể trở nên lỗi thời. Nếu giao dịch mới được ghi nhận, spending summary và risk score có thể cần tính lại. Xóa cache không liên quan là lãng phí; giữ cache phụ thuộc vào dữ liệu cũ lại gây sai kết quả.

Cache invalidation phải trả lời ba câu hỏi:

1. **Giá trị nào bị ảnh hưởng?** Xác định cache key hoặc tập kết quả phụ thuộc vào dữ liệu vừa đổi.
2. **Khi nào giá trị không còn hợp lệ?** Ngay sau commit, sau khi nhận event, khi version thay đổi hay khi TTL hết hạn?
3. **Sau invalidation thì làm gì?** Xóa và tính lại khi có yêu cầu (lazy), tính lại ngay (eager), cập nhật bằng delta hoặc phục vụ giá trị cũ trong một khoảng được cho phép.

Cache không phải nguồn dữ liệu có thẩm quyền. Với cache-aside phổ biến, database hoặc hệ thống nguồn vẫn là nơi lưu dữ liệu chính; cache chỉ giữ bản sao hoặc kết quả dẫn xuất để đọc nhanh hơn.

## 2. Cache key và quan hệ phụ thuộc

Một cache entry thường có dạng:

\[
\text{CacheEntry}=(\text{key},\text{value},\text{metadata})
\]

Metadata có thể chứa version, thời điểm tạo, TTL, tag, dependency list hoặc thông tin schema.

Ví dụ:

| Cache key | Giá trị | Phụ thuộc |
| --- | --- | --- |
| `account:42` | Thông tin tài khoản | Bản ghi account 42 |
| `profile:42` | Hồ sơ khách hàng | Account 42, preferences 42 |
| `spending:42:2026-12` | Tổng chi tháng | Giao dịch của account 42 trong tháng |
| `risk:42` | Điểm rủi ro | Profile 42, spending summary |
| `dashboard:42` | Dữ liệu dashboard | Profile 42, spending 42, risk 42 |

Khi `account:42` thay đổi, cache `profile:42` và các kết quả dẫn xuất phía sau có thể bị ảnh hưởng. Nhưng `spending:42:2026-12` chỉ cần invalidation nếu thay đổi liên quan đến dữ liệu mà phép tính spending sử dụng.

### 2.1. Dependency graph

Quan hệ phụ thuộc có thể được biểu diễn thành đồ thị có hướng:

```mermaid
flowchart TD
    A["account:42"] --> P["profile:42"]
    F["preferences:42"] --> P
    T["transactions:42"] --> S["spending:42"]
    P --> R["risk:42"]
    S --> R
    P --> D["dashboard:42"]
    R --> D
    S --> D
```

Khi một node nguồn thay đổi, hệ thống đi theo các cạnh từ node đó đến các node dẫn xuất để tìm tập cache cần invalidation. Đây là **dependency-based invalidation**.

### 2.2. Invalidation theo key, tag và dependency

| Chiến lược | Cách hoạt động | Phù hợp khi |
| --- | --- | --- |
| Exact-key invalidation | Xóa một cache key cụ thể | Quan hệ phụ thuộc đơn giản, biết chính xác key |
| Tag/group invalidation | Xóa mọi entry gắn với tag | Một bản ghi ảnh hưởng nhiều biến thể cache |
| Dependency graph | Duyệt các kết quả dẫn xuất từ nguồn đổi | Pipeline có nhiều tầng tính toán |
| Version/generation | Đổi version để key cũ không còn được đọc | Muốn tránh xóa đồng bộ hàng loạt |
| TTL expiration | Entry tự hết hạn sau một khoảng | Chấp nhận stale trong giới hạn thời gian |

Các chiến lược có thể kết hợp. Ví dụ dependency graph xác định nhóm bị ảnh hưởng, versioning bảo đảm reader không dùng entry cũ, còn TTL là lớp bảo vệ khi event invalidation bị thất lạc.

## 3. Invalidation và recomputation là hai bước khác nhau

Khi dữ liệu thay đổi, kết quả dẫn xuất có thể được xử lý theo nhiều cách:

- **Invalidate:** đánh dấu entry không còn dùng được hoặc xóa nó.
- **Recompute:** tính lại từ dữ liệu hiện tại.
- **Incremental update:** cập nhật kết quả cũ bằng phần thay đổi (delta) nếu phép tính hỗ trợ.
- **Refresh:** tính lại trước khi có request tiếp theo để tránh cache miss ở đường đọc.

Ví dụ, tổng chi tiêu tháng được lưu trong cache. Một giao dịch mới 200.000 đồng được thêm vào:

\[
\text{newTotal}=\text{oldTotal}+200.000
\]

Nếu giao dịch mới chỉ làm tăng tổng và không có quy tắc khác, có thể cập nhật delta thay vì xóa và quét lại toàn bộ giao dịch. Nhưng nếu giao dịch cũ bị sửa, hủy hoặc đổi tháng, cần biết giá trị cũ và mới để tính delta chính xác:

\[
\Delta=\text{newAmount}-\text{oldAmount}
\]

Nếu không có đủ thông tin hoặc phép tính không thể cập nhật an toàn, invalidation rồi recompute thường đơn giản và đúng hơn.

### Lazy và eager recomputation

| Cách | Hành vi | Ưu điểm | Đánh đổi |
| --- | --- | --- | --- |
| Lazy | Xóa/đánh dấu stale; tính lại khi có reader | Không tính lại dữ liệu ít được truy cập | Request đầu sau invalidation có thể chậm |
| Eager | Tính lại ngay khi nguồn thay đổi | Reader sau đó có thể nhận giá trị mới sớm | Tốn tài nguyên dù không có reader |
| Refresh-ahead | Làm mới trước khi TTL hết hoặc trước dự đoán truy cập | Giảm cache miss | Có thể tính lại không cần thiết |
| Incremental update | Áp dụng delta vào state/cache hiện tại | Tránh tính lại toàn bộ | Cần phép cập nhật đúng và xử lý event trùng/thứ tự |

## 4. TTL không thay thế hoàn toàn invalidation theo dữ liệu

**TTL (time-to-live)** giới hạn thời gian một entry được xem là còn hiệu lực kể từ khi tạo hoặc làm mới. Ví dụ cache profile có TTL 5 phút; sau 5 phút, entry bị xem là hết hạn.

TTL hữu ích khi:

- Dữ liệu thay đổi ít và stale trong một khoảng ngắn có thể chấp nhận.
- Không có event đáng tin cậy để thông báo thay đổi.
- Muốn giới hạn vòng đời entry bị bỏ quên.
- Cần lớp bảo vệ khi invalidation event bị thất lạc.

Nhưng TTL không bảo đảm entry luôn mới. Nếu dữ liệu đổi ngay sau khi cache được tạo và TTL là 5 phút, reader vẫn có thể nhận giá trị cũ trong gần 5 phút.

### So sánh TTL và event-driven invalidation

| Tiêu chí | TTL | Invalidation theo sự kiện |
| --- | --- | --- |
| Thời điểm loại entry | Khi hết hạn | Khi nhận thông báo dữ liệu đổi |
| Độ mới | Có giới hạn stale theo TTL, nếu clock/refresh đúng | Có thể nhanh hơn nhưng phụ thuộc delivery |
| Độ phức tạp | Thấp | Cần phát, truyền và xử lý invalidation event |
| Event bị mất | Không liên quan đến TTL; entry vẫn hết hạn | Cache có thể giữ stale đến lần sửa hoặc TTL tiếp theo |
| Tải recompute | Có thể nhiều entry hết hạn cùng lúc | Có thể dồn sau một thay đổi lớn |
| Phù hợp | Dữ liệu chấp nhận stale có giới hạn | Dữ liệu cần phản ánh thay đổi nhanh |

### Kết hợp hai cơ chế

Một thiết kế thực tế thường dùng invalidation theo sự kiện để phản ứng nhanh và TTL làm giới hạn tối đa cho vòng đời entry. TTL nên được xem là lớp bảo vệ, không phải lý do để bỏ qua dependency tracking khi dữ liệu cần cập nhật nhanh.

## 5. Các chiến lược ghi và ảnh hưởng đến cache

Chiến lược ghi quyết định lúc nào cache và nguồn dữ liệu chính được cập nhật.

### 5.1. Cache-aside (lazy loading)

Luồng đọc:

1. Kiểm tra cache.
2. Nếu có entry hợp lệ, trả về.
3. Nếu cache miss, đọc nguồn dữ liệu.
4. Ghi kết quả vào cache rồi trả về.

Luồng ghi thường:

1. Ghi database thành công.
2. Invalidate cache key liên quan.
3. Reader tiếp theo đọc database và nạp giá trị mới vào cache.

```mermaid
sequenceDiagram
    participant App
    participant DB
    participant Cache
    App->>Cache: GET key
    Cache-->>App: MISS
    App->>DB: SELECT current value
    DB-->>App: value
    App->>Cache: SET key = value
    App-->>App: Return value
    Note over App,DB: Khi ghi dữ liệu
    App->>DB: UPDATE and COMMIT
    App->>Cache: DELETE key
```

Cache-aside dễ triển khai và chỉ nạp dữ liệu được truy cập. Tuy nhiên, có race condition nếu một read cũ đang chạy đồng thời với write và invalidation; cần xem mục 9.

### 5.2. Write-through

Ứng dụng ghi qua cache layer; cache layer cập nhật nguồn dữ liệu chính và cache theo một giao thức:

```text
Application -> Cache layer -> Database
                    |
                    +-> update cached value
```

Write-through giúp cache được cập nhật cùng luồng ghi, giảm khoảng trống giữa database và cache nếu implementation phối hợp đúng. Nhưng database và cache thường không nằm trong cùng transaction ACID; lỗi giữa hai bước vẫn có thể tạo trạng thái lệch. Cần xác định thứ tự ghi, retry và cách sửa khi một bước thất bại.

### 5.3. Write-behind (write-back)

Ứng dụng cập nhật cache trước, rồi ghi database bất đồng bộ sau:

```text
Application -> Cache
                 |
                 +-> asynchronous write queue -> Database
```

Write-behind có thể tăng tốc đường ghi và gom nhiều cập nhật, nhưng rủi ro cao hơn:

- Cache có thể chứa dữ liệu chưa được commit vào database.
- Process crash có thể làm mất write queue nếu queue không bền vững.
- Reader khác có thể thấy giá trị mới trước khi nguồn dữ liệu chính cập nhật.
- Thứ tự ghi và retry có thể tạo ghi đè cũ lên mới nếu không có version.

Chỉ dùng khi chấp nhận consistency model đó và có cơ chế durable queue, retry, idempotency, ordering và recovery rõ ràng.

### 5.4. So sánh

| Chiến lược | Đường ghi | Ưu điểm | Rủi ro chính |
| --- | --- | --- | --- |
| Cache-aside | DB trước, invalidate cache | Đơn giản, nạp theo nhu cầu | Read/write race và cache miss |
| Write-through | Cache layer phối hợp ghi DB và cache | Cache được cập nhật trong luồng ghi | Hai hệ thống không tự có transaction chung |
| Write-behind | Cache trước, DB sau bất đồng bộ | Đường ghi nhanh, có thể batch | Mất dữ liệu/chậm đồng bộ nếu queue không bền vững |

Tên gọi và thứ tự chính xác có thể khác giữa thư viện/framework. Điều cần xác định là nguồn nào có thẩm quyền, thời điểm commit, thời điểm cache được cập nhật và hành vi khi một bước thất bại.

## 6. Invalidation lan truyền qua đồ thị tính toán

Trong tính toán gia tăng, một kết quả có thể phụ thuộc gián tiếp vào nhiều đầu vào. Nếu node nguồn thay đổi, mọi node dẫn xuất có thể cần invalidation theo thứ tự phụ thuộc.

Ví dụ:

```mermaid
flowchart TD
    A["Raw sales"] --> B["Daily totals"]
    B --> C["Monthly totals"]
    C --> D["Sales dashboard"]
    A --> E["Product ranking"]
    E --> D
    F["Product catalog"] --> E
```

Nếu một bản ghi doanh thu đổi:

- `Daily totals` của ngày liên quan bị ảnh hưởng.
- `Monthly totals` chứa ngày đó có thể bị ảnh hưởng.
- `Sales dashboard` cần cập nhật.
- `Product ranking` chỉ bị ảnh hưởng nếu thay đổi doanh thu tham gia phép tính ranking.

Nếu catalog đổi tên sản phẩm nhưng không đổi số liệu bán, ranking có thể vẫn đúng về thứ tự nhưng phần hiển thị tên cần refresh. Dependency graph nên phản ánh **đầu vào thực sự được sử dụng**, tránh invalidation quá rộng.

### 6.1. Invalidate theo chiều downstream

Với cạnh \(A\rightarrow B\) nghĩa là B phụ thuộc A. Khi A thay đổi, ta duyệt các cạnh theo chiều đi ra để tìm mọi node dẫn xuất:

\[
\text{Affected}(A)=\{A\}\cup\text{Descendants}(A)
\]

Các node bị ảnh hưởng có thể được xóa cache hoặc đánh dấu dirty. Khi recompute, scheduler chỉ cần tính lại những node cần thiết theo dependency graph.

### 6.2. Thứ tự recompute

Nếu recompute eager, cần tôn trọng thứ tự topological: tính các node đầu vào trước rồi mới tính node dẫn xuất. Nếu một node có nhiều dependency, chỉ nên recompute khi đã có phiên bản hợp lệ của tất cả dependency cần thiết.

Với lazy recomputation, node được đánh dấu dirty; khi reader yêu cầu, runtime tính lại theo thứ tự phụ thuộc. Có thể memoize từng node để nhiều reader cùng dùng một kết quả mới.

### 6.3. Chu trình phụ thuộc

Dependency graph của các giá trị dẫn xuất nên là DAG hoặc phải có semantics xử lý chu trình riêng. Nếu có chu trình A phụ thuộc B và B phụ thuộc A, việc invalidation có thể dùng visited set để tránh lặp vô hạn, nhưng recomputation không thể đơn giản topological sort. Cần mô hình fixed point, iteration hoặc thiết kế lại dependency.

## 7. Tag invalidation và versioned cache key

### 7.1. Tag/group invalidation

Một cache entry có thể gắn nhiều tag:

```text
cache:product:42:summary
  tags = [product:42, category:books, tenant:7]
```

Khi product 42 thay đổi, hệ thống invalidate tag `product:42` và xóa các entry có tag đó. Khi danh mục books đổi, có thể invalidate mọi entry mang tag `category:books`.

Tag invalidation hữu ích khi một bản ghi ảnh hưởng nhiều query/filter/sort variants mà không dễ liệt kê toàn bộ cache key. Đổi lại, cần quản lý reverse index từ tag đến entry; index này cũng phải được cập nhật và phục hồi nhất quán.

### 7.2. Version/generation key

Thay vì xóa mọi entry, có thể đưa version vào cache key:

```text
profile:42:v17
profile:42:v18
```

Khi dữ liệu đổi, tăng generation từ 17 lên 18. Reader chỉ tra key có version hiện tại; entry version 17 tự trở thành unreachable và được dọn sau bởi TTL/eviction.

Ưu điểm:

- Tránh xóa hàng loạt nhiều key liên quan trong một thời điểm.
- Reader có thể phát hiện entry cũ bằng version.
- Giảm nguy cơ một read cũ ghi đè giá trị mới nếu thao tác publish chỉ chấp nhận version hiện hành.

Đánh đổi:

- Cần nơi lưu version có thẩm quyền.
- Entry cũ vẫn chiếm bộ nhớ cho đến khi eviction/TTL.
- Cần phối hợp version giữa các instance và các dependency.

### 7.3. Dependency version vector

Một kết quả phụ thuộc nhiều nguồn có thể ghi lại version của từng nguồn:

\[
V_{\text{result}}=(v_A,v_B,v_C)
\]

Khi đọc, so sánh version hiện tại của dependency với version lúc tính kết quả. Nếu một thành phần khác nhau, kết quả stale. Cách này hữu ích khi một kết quả phụ thuộc nhiều nguồn thay đổi độc lập, nhưng việc kiểm tra version có thể tốn nhiều lần đọc hoặc cần một snapshot nhất quán.

## 8. Distributed cache và invalidation event

Trong hệ thống nhiều instance, mỗi process có thể có local cache riêng hoặc cùng dùng một distributed cache. Khi dữ liệu thay đổi ở instance A, instance B và C cũng cần biết entry nào không còn hợp lệ.

```mermaid
flowchart TD
    W["Writer / Service A"] --> DB["Primary database"]
    DB --> O["Outbox / change event"]
    O --> B["Event broker"]
    B --> A["Instance A cache"]
    B --> C["Instance B cache"]
    B --> D["Instance C cache"]
```

Một invalidation event có thể chứa:

```json
{
  "eventId": "evt-901",
  "entityType": "account",
  "entityId": "42",
  "version": 18,
  "changedFields": ["address"],
  "occurredAt": "2026-12-06T10:00:00Z"
}
```

Consumer dùng entity ID hoặc tag để tìm cache liên quan, sau đó xóa entry hoặc cập nhật generation.

### 8.1. Vì sao phát event sau commit?

Nếu phát invalidation event trước khi database commit, consumer có thể xóa cache rồi reader nạp lại dữ liệu cũ từ database trước khi transaction commit. Sau đó database đổi nhưng không còn event thứ hai; cache mới nạp có thể stale.

Một thứ tự an toàn hơn là:

1. Ghi dữ liệu và commit transaction.
2. Phát invalidation event tương ứng với phiên bản đã commit.
3. Consumer áp dụng invalidation/version update.

Tuy nhiên, nếu process crash sau commit nhưng trước khi publish event, event có thể bị mất. **Transactional outbox** giải quyết khoảng trống này bằng cách ghi business update và outbox record trong cùng transaction; publisher riêng đọc outbox rồi gửi event.

### 8.2. Event delivery có thể lặp hoặc sai thứ tự

Broker có thể phát lại message, consumer có thể nhận event trùng hoặc event cũ đến sau event mới. Vì vậy consumer nên:

- Xử lý idempotent: invalidate cùng key nhiều lần vẫn an toàn.
- So sánh version: không hạ generation từ 18 về 17.
- Ghi nhận event ID hoặc version đã áp dụng nếu cần deduplication.
- Không giả định event arrival order luôn là commit order.

### 8.3. Mất invalidation event

Nếu event bị mất, cache có thể giữ stale value cho đến TTL hoặc lần invalidation tiếp theo. Các biện pháp giảm rủi ro:

- Durable broker và retry consumer.
- Transactional outbox hoặc CDC.
- TTL làm giới hạn stale tối đa.
- Đối soát định kỳ giữa cache generation và source version.
- Read-through version check cho dữ liệu quan trọng.

TTL chỉ tạo được giới hạn stale hữu ích nếu lần nạp lại đọc từ nguồn đủ mới và không liên tục refresh cùng một giá trị stale từ replica bị trễ. Với cache được nạp từ read replica, cần xét replication lag hoặc kiểm tra version có thẩm quyền; nếu không, entry hết hạn có thể được nạp lại bằng dữ liệu cũ rồi tiếp tục sống thêm một TTL.

Với dữ liệu cần consistency mạnh, không nên chỉ dựa vào best-effort pub/sub.

## 9. Race condition: read cũ ghi cache sau invalidation

Một lỗi phổ biến trong cache-aside:

1. Reader A kiểm tra cache và miss.
2. Reader A đọc database version 10 nhưng chưa ghi cache.
3. Writer B cập nhật database lên version 11 và xóa cache.
4. Reader A hoàn tất và ghi giá trị version 10 vào cache.
5. Reader tiếp theo đọc lại giá trị version 10 dù database đã ở version 11.

```mermaid
sequenceDiagram
    participant R as Reader
    participant DB as Database
    participant C as Cache
    participant W as Writer
    R->>C: GET key
    C-->>R: MISS
    R->>DB: Read version 10
    W->>DB: Commit version 11
    W->>C: Invalidate key
    DB-->>R: Return version 10
    R->>C: SET stale version 10
```

Đây là **stale repopulation race**. Chỉ xóa cache sau write vẫn chưa đủ nếu một read cũ đang in-flight.

### Cách giảm race

1. **Version check:** chỉ publish cache entry nếu version lúc load vẫn là version hiện tại.
2. **Generation key:** reader ghi vào key mang generation đã đọc; sau invalidation, reader mới tra generation mới.
3. **Per-key synchronization:** đồng bộ load và invalidation theo key; đơn giản nhưng có thể làm writer chờ I/O.
4. **Fencing token:** cấp token tăng dần và chỉ chấp nhận kết quả ghi cache có token mới nhất.
5. **Short TTL + retry:** giảm thời gian stale, nhưng không tự loại bỏ race.

Một read đã bắt đầu trước khi write commit có thể vẫn trả dữ liệu cũ cho chính request đó. Nếu hợp đồng yêu cầu read-your-writes hoặc linearizable read, cần phối hợp transaction/version hoặc đồng bộ mạnh hơn; invalidation bất đồng bộ đơn thuần chỉ thường cung cấp eventual consistency.

## 10. Cache stampede sau invalidation

Khi một cache key phổ biến bị invalidate, nhiều request có thể cùng miss và cùng đọc database/tính lại một giá trị đắt tiền. Hiện tượng này gọi là **cache stampede** hoặc thundering herd.

Ví dụ một dashboard được 5.000 client đọc cùng lúc. Khi entry hết hạn, cả 5.000 request có thể cùng chạy truy vấn tổng hợp.

Các cách giảm:

- **Single-flight/request coalescing:** chỉ một loader tính giá trị cho mỗi key; request khác chờ cùng future.
- **Refresh-ahead:** làm mới trước khi hết hạn.
- **Jittered TTL:** thêm độ lệch ngẫu nhiên để nhiều key không hết hạn cùng lúc.
- **Stale-while-revalidate:** trong giới hạn cho phép, trả giá trị stale trong lúc một worker làm mới.
- **Rate limit/concurrency limit:** giới hạn số lần recompute đồng thời.
- **Precompute:** tính lại nhóm dữ liệu quan trọng trước khi có đợt truy cập.

Stale-while-revalidate không phù hợp với mọi dữ liệu. Giá trị tài khoản, quyền truy cập hoặc trạng thái thanh toán có thể không được phép phục vụ stale; dashboard thống kê có thể chấp nhận stale vài giây.

## 11. Cache negative result và tombstone

Cache không chỉ lưu kết quả có dữ liệu. Hệ thống có thể cache cả kết quả "không tìm thấy" (negative caching), ví dụ `user:42 = NOT_FOUND`.

Nếu user 42 được tạo sau đó mà negative cache không bị invalidation, reader tiếp tục thấy NOT_FOUND cho đến khi TTL hết. Vì vậy, thao tác tạo mới cũng phải phát invalidation cho key trước đây có thể được cache dưới dạng âm.

**Tombstone** là dấu hiệu cho biết một entity đã bị xóa. Tombstone giúp phân biệt "chưa biết" với "đã xóa", đặc biệt trong hệ phân tán hoặc khi có event cũ đến muộn. Nếu chỉ xóa cache entry, một event update cũ có thể vô tình nạp lại entity đã bị xóa. Version hoặc deletion marker giúp ngăn resurrection.

## 12. Ví dụ Java: dependency-based invalidation

Ví dụ Java 17 dưới đây giữ cache value và đồ thị cạnh `source -> dependent`. Khi một nguồn thay đổi, hàm `invalidateFrom` duyệt tất cả node dẫn xuất, xóa các cache entry bị ảnh hưởng và trả về tập key đã invalidated.

```java
import java.util.ArrayDeque;
import java.util.LinkedHashSet;
import java.util.Map;
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;

public class DependencyCacheDemo {
    static final class DependencyCache {
        private final Map<String, Object> values =
                new ConcurrentHashMap<>();
        private final Map<String, Set<String>> dependents =
                new ConcurrentHashMap<>();

        void dependsOn(String source, String derived) {
            dependents.computeIfAbsent(
                    source, ignored -> ConcurrentHashMap.newKeySet())
                    .add(derived);
        }

        void put(String key, Object value) {
            values.put(key, value);
        }

        Object get(String key) {
            return values.get(key);
        }

        Set<String> invalidateFrom(String changedKey) {
            Set<String> invalidated = new LinkedHashSet<>();
            ArrayDeque<String> pending = new ArrayDeque<>();
            pending.add(changedKey);

            while (!pending.isEmpty()) {
                String current = pending.removeFirst();
                if (!invalidated.add(current)) {
                    continue; // Chống lặp khi graph có cạnh hội tụ/chu trình.
                }

                values.remove(current);
                for (String dependent :
                        dependents.getOrDefault(current, Set.of())) {
                    pending.addLast(dependent);
                }
            }
            return invalidated;
        }
    }

    public static void main(String[] args) {
        DependencyCache cache = new DependencyCache();

        // account -> profile -> dashboard
        // transactions -> spending -> dashboard
        cache.dependsOn("account:42", "profile:42");
        cache.dependsOn("profile:42", "dashboard:42");
        cache.dependsOn("transactions:42", "spending:42");
        cache.dependsOn("spending:42", "dashboard:42");

        cache.put("account:42", "account-v1");
        cache.put("profile:42", "profile-v1");
        cache.put("transactions:42", "transactions-v1");
        cache.put("spending:42", "spending-v1");
        cache.put("dashboard:42", "dashboard-v1");

        System.out.println("before=" + cache.get("dashboard:42"));

        Set<String> invalidated =
                cache.invalidateFrom("account:42");
        System.out.println("invalidated=" + invalidated);
        System.out.println("after="
                + cache.get("dashboard:42"));
        System.out.println("spending="
                + cache.get("spending:42"));
    }
}
```

Lưu thành `DependencyCacheDemo.java`, biên dịch và chạy trên JDK 17+:

```text
javac DependencyCacheDemo.java
java DependencyCacheDemo
```

Kết quả:

```text
before=dashboard-v1
invalidated=[account:42, profile:42, dashboard:42]
after=null
spending=spending-v1
```

### Phân tích ví dụ

- Cạnh `source -> derived` thể hiện derived value phụ thuộc source.
- Khi `account:42` đổi, traversal xóa `account:42`, `profile:42` và `dashboard:42`.
- `spending:42` không phụ thuộc account trong graph mẫu nên vẫn còn cache.
- `LinkedHashSet` vừa tránh xử lý một node nhiều lần vừa giữ thứ tự duyệt để kết quả dễ quan sát.
- `ConcurrentHashMap` và concurrent set bảo vệ thao tác đơn lẻ; chúng **không làm toàn bộ traversal thành một transaction nguyên tử**.

Ví dụ minh họa dependency invalidation trong một JVM. Hệ thống thực tế cần phối hợp cập nhật graph và cache với versioning/locking hoặc cơ chế snapshot nhất quán để tránh một writer khác nạp lại stale value trong lúc traversal đang chạy. Dependency edge cũng phải được đăng ký đúng khi tạo derived value và được quản lý khi schema hoặc logic tính toán đổi.

## 13. Ví dụ version check để tránh stale repopulation

Một nguyên tắc an toàn là gắn version vào cache entry. Reader ghi kết quả chỉ khi version của nguồn chưa đổi trong lúc load:

```text
load:
  observedVersion = source.currentVersion(key)
  value = source.read(key)
  latestVersion = source.currentVersion(key)

  if latestVersion == observedVersion:
      cache.put(key + ":" + observedVersion, value)
  else:
      discard loaded value and retry

invalidate/update:
  commit source data
  advance source version
```

Nếu nguồn thay đổi từ version 10 lên 11 trong lúc reader đang tải version 10, reader không được publish version 10 dưới generation 11. Nếu dùng versioned key, reader mới chỉ tra `key:11`; entry `key:10` không còn được chọn.

Version check cần bảo đảm version đọc được gắn với snapshot dữ liệu tương ứng. Nếu đọc value và version từ hai snapshot không nhất quán, reader vẫn có thể gắn nhãn version mới cho value cũ. Có thể dùng transaction/snapshot của database hoặc trả version cùng row trong một lần đọc.

## 14. Invalidation và tính nhất quán

Không có một mức consistency phù hợp cho mọi cache. Hợp đồng cần nêu rõ reader có thể thấy dữ liệu cũ trong bao lâu và sau sự kiện nào thì phải thấy dữ liệu mới.

| Mức/đặc tính | Hành vi |
| --- | --- |
| Eventual consistency | Các instance cuối cùng hội tụ sau khi invalidation/update được truyền đi |
| Bounded staleness | Cho phép dữ liệu cũ trong một giới hạn thời gian/version |
| Read-your-writes | Writer đọc lại thấy thay đổi của chính mình |
| Strong/linearizable behavior | Read được sắp thứ tự nhất quán với write theo hợp đồng |

Cache invalidation qua pub/sub thường hướng đến eventual consistency. Nếu yêu cầu read-your-writes, có thể trả trực tiếp giá trị đã commit cho writer, gắn version tối thiểu vào session hoặc bỏ qua cache cho lần đọc ngay sau ghi. Nếu cần consistency mạnh trên nhiều instance, phải dùng nguồn version/transaction có thẩm quyền; xóa local cache không đủ.

### Invalidation event nên mang version

Giả sử consumer nhận event:

```text
account:42 version=18
account:42 version=17
```

Nếu event version 17 đến muộn sau version 18, consumer không được hạ generation về 17. Quy tắc cơ bản:

\[
\text{newGeneration}=\max(\text{currentGeneration},\text{eventVersion})
\]

Với nhiều dependency, version của từng nguồn có thể được giữ trong metadata của derived result. Khi recompute, runtime kiểm tra mọi dependency vẫn ở đúng version đã đọc.

## 15. Bảo vệ invalidation khi ghi dữ liệu

Một luồng ghi an toàn thường gồm:

1. Xác thực yêu cầu và xác định các dependency bị ảnh hưởng.
2. Ghi thay đổi vào nguồn dữ liệu chính trong transaction.
3. Ghi invalidation/outbox record cùng transaction nếu cần bảo đảm phát event.
4. Commit transaction.
5. Publisher phát event từ outbox/broker.
6. Consumer invalidate cache hoặc tăng generation một cách idempotent.
7. Reader tiếp theo nạp hoặc tính lại giá trị theo version mới.

### Vì sao không nên invalidate trước commit?

Nếu cache bị xóa trước nhưng transaction database rollback, cache miss sẽ đọc lại dữ liệu cũ và nạp lại; việc đó có thể đúng nhưng gây tải không cần thiết. Trường hợp nguy hiểm hơn là invalidation được gửi trước, reader nạp dữ liệu cũ khi transaction chưa commit, sau đó write commit mà không có event tiếp theo.

### Transactional outbox

Outbox lưu event trong cùng database transaction với business change. Publisher có thể gửi lặp; consumer cần idempotent. Cách này không tự bảo đảm exactly-once delivery, nhưng giúp tránh mất thông báo do crash giữa commit và publish.

### CDC

Change Data Capture đọc thay đổi đã commit từ transaction log hoặc cơ chế tương đương rồi phát thành event. CDC hữu ích khi nhiều service cần phản ứng với thay đổi mà không muốn mỗi đường ghi tự publish riêng. Consumer vẫn cần xử lý duplicate, ordering, schema evolution và replay.

## 16. Vận hành cache invalidation

Các metric hữu ích:

| Metric | Ý nghĩa |
| --- | --- |
| `cache_hit_total` / `cache_miss_total` | Tỷ lệ cache hit/miss |
| `cache_invalidation_total` | Số entry/tag bị invalidation |
| `invalidation_lag` | Độ trễ từ commit đến khi cache consumer áp dụng event |
| `stale_read_total` | Số lần phát hiện reader dùng version cũ |
| `recompute_total` | Số lần tính lại derived value |
| `recompute_duration` | Chi phí tính lại |
| `dependency_fanout` | Số node bị ảnh hưởng từ một thay đổi |
| `cache_entry_age` | Tuổi entry khi được đọc |
| `outbox_backlog` | Số invalidation event đang chờ publish |
| `consumer_lag` | Độ trễ xử lý event của cache consumer |
| `stampede_waiters` | Số reader đang chờ cùng một lần load |

Không nên dùng cache key hoặc user ID làm label metric có cardinality cao. Dùng log/trace để tra cứu key cụ thể; metric nên nhóm theo cache namespace, loại entity hoặc operator.

### Cảnh báo nên có

- Outbox backlog tăng liên tục.
- Invalidation lag vượt consistency budget.
- Cache hit cao nhưng stale-read hoặc version mismatch cũng tăng.
- Một thay đổi làm invalidation fan-out bất thường.
- Recompute đồng thời tăng mạnh sau deploy hoặc TTL expiration.
- Cache memory tăng dù số key nghiệp vụ không đổi, gợi ý entry cũ không được eviction.

## 17. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Chỉ dùng TTL cho dữ liệu cần cập nhật ngay | Reader tiếp tục nhận stale data đến khi hết hạn | Event-driven invalidation hoặc version check |
| Invalidate chỉ cache gốc | Derived cache vẫn phụ thuộc dữ liệu cũ | Duyệt dependency graph/tag |
| Invalidate trước commit | Reader có thể nạp lại dữ liệu cũ | Commit rồi phát event, dùng outbox |
| Read cũ ghi cache sau invalidation | Stale repopulation race | Version/generation, fencing hoặc per-key coordination |
| Pub/sub không durable | Instance có thể bỏ lỡ invalidation | Durable event, outbox/CDC và reconciliation |
| Event cũ ghi đè version mới | Cache generation lùi | Monotonic version và idempotent consumer |
| Xóa quá rộng | Cache hit giảm, recompute tăng | Theo dõi dependency chính xác và tag |
| Không xử lý negative cache | Entity mới tạo vẫn bị báo NOT_FOUND | Invalidate cả negative entry |
| Không chống cache stampede | Nhiều request cùng recompute | Single-flight, refresh-ahead, jittered TTL |
| Write-behind không bền vững | Crash làm mất cập nhật chưa flush | Durable queue, retry và recovery |
| Không cleanup dependency metadata | Reverse index tăng không giới hạn | Quản lý lifecycle của graph edge và entry |

## 18. Bài tập áp dụng

### Bài 1 — Xác định tập cache bị ảnh hưởng

Một dashboard phụ thuộc vào profile và spending summary. Profile phụ thuộc account; spending summary phụ thuộc transactions. Khi account đổi địa chỉ, những cache nào cần invalidation?

**Gợi ý:** Account và profile chắc chắn bị ảnh hưởng; dashboard có thể bị ảnh hưởng nếu nó hiển thị profile. Spending summary không phụ thuộc account trong graph đã nêu nên không cần xóa.

### Bài 2 — TTL hay event invalidation?

Cache quyền truy cập của người dùng có TTL 30 phút. Khi quản trị viên thu hồi quyền, có thể chờ TTL hết không?

**Gợi ý:** Thường không nếu quyền phải có hiệu lực ngay. Cần invalidation theo event/version và có thể bỏ qua cache hoặc kiểm tra version có thẩm quyền cho thao tác nhạy cảm.

### Bài 3 — Stale repopulation

Reader tải version 5. Writer commit version 6 và xóa cache. Sau đó reader ghi version 5 vào cache. Cơ chế nào ngăn entry cũ được chọn?

**Gợi ý:** Versioned key/generation hoặc compare-and-set/fencing token; chỉ publish nếu version nguồn vẫn bằng version đã đọc.

### Bài 4 — Invalidation event bị mất

Database commit thành công nhưng process crash trước khi publish invalidation. Cần bổ sung gì?

**Gợi ý:** Transactional outbox hoặc CDC, durable delivery, consumer retry và TTL/reconciliation làm lớp bảo vệ.

### Bài 5 — Derived value cập nhật bằng delta

Tổng chi tiêu đang là 1.000.000 đồng. Một giao dịch 100.000 đồng bị sửa thành 70.000 đồng. Delta cần áp dụng là bao nhiêu?

**Gợi ý:** \(\Delta=70.000-100.000=-30.000\). Tổng mới là 970.000 đồng, nếu giao dịch này là đầu vào duy nhất bị thay đổi và không có quy tắc khác.

### Bài 6 — Cache stampede

Một key phổ biến bị invalidate và 2.000 request đồng thời cache miss. Cần giải pháp gì?

**Gợi ý:** Single-flight/request coalescing để chỉ một loader đọc nguồn; kết hợp concurrency limit và stale-while-revalidate nếu dữ liệu cho phép stale.

## 19. Checklist thiết kế cache invalidation

Trước khi triển khai, hãy xác định:

1. Nguồn dữ liệu có thẩm quyền là hệ thống nào?
2. Cache key đại diện cho entity, query hay derived computation?
3. Derived value phụ thuộc trực tiếp và gián tiếp vào những node nào?
4. Thay đổi nào làm entry stale; có thể cập nhật bằng delta không?
5. Dùng exact-key, tag, dependency graph hay version/generation?
6. TTL tối đa và stale budget của nghiệp vụ là bao nhiêu?
7. Ghi dữ liệu và phát invalidation event được phối hợp ra sao?
8. Có outbox/CDC hoặc durable delivery để tránh mất event không?
9. Event duplicate/sai thứ tự được xử lý bằng version thế nào?
10. Read đang in-flight có thể ghi stale value sau invalidation không?
11. Có cần read-your-writes hoặc consistency mạnh không?
12. Cache stampede, negative cache và tombstone được xử lý thế nào?
13. State/dependency metadata được cleanup và phục hồi ra sao?
14. Metric nào đo invalidation lag, stale read, fan-out và recompute?

## 20. Tổng kết

**Cache invalidation** giữ cho các giá trị được lưu không tiếp tục được sử dụng sau khi dữ liệu phụ thuộc thay đổi. Trong tính toán gia tăng, cần lần theo dependency graph để xác định chính xác những kết quả dẫn xuất bị ảnh hưởng; sau đó xóa, đánh dấu dirty, cập nhật bằng delta hoặc recompute theo nhu cầu.

TTL giới hạn vòng đời entry nhưng không phản ứng ngay với thay đổi. Event-driven invalidation nhanh hơn nhưng cần delivery bền vững, xử lý duplicate/thứ tự và version. Cache-aside, write-through và write-behind có các điểm đồng bộ khác nhau; mọi chiến lược đều cần xử lý race condition giữa read, write và invalidation.

Một thiết kế đáng tin cậy phải xác định rõ nguồn dữ liệu có thẩm quyền, dependency, consistency budget, version, cancellation/recompute và cách phục hồi khi event bị mất. Khi các quy tắc đó được định nghĩa, cache có thể tăng tốc pipeline mà vẫn giữ các kết quả gia tăng đúng với dữ liệu hiện tại.
