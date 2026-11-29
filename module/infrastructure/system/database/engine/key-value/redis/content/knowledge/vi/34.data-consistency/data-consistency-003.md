# Thứ tự cập nhật cơ sở dữ liệu và vô hiệu hóa cache trong Redis

## 1. Vì sao thứ tự thao tác quyết định tính nhất quán?

Giả sử ứng dụng thương mại điện tử lưu giá sản phẩm trong PostgreSQL và dùng Redis để tăng tốc đọc. Bản ghi `products.id = 42` có giá `100_000` đồng, còn Redis chứa:

```text
Database: products(id=42, price_cents=100000, version=7)
Redis:    product:42 -> {"price_cents":100000,"version":7}
```

Nhân viên sửa giá thành `120_000` đồng. Nếu database đã ghi giá mới nhưng Redis vẫn phục vụ giá cũ, người dùng có thể nhìn thấy hai kết quả khác nhau. Ngược lại, nếu Redis đã cập nhật giá mới mà transaction SQL thất bại, người dùng có thể nhìn thấy giá chưa từng được lưu thành công. Khi nhiều request đọc và ghi đồng thời, lỗi còn xuất hiện ngay cả khi từng thao tác `UPDATE`, `SET` hoặc `DEL` đều thành công.

Trong module `DATABASE_ENGINE_KEY_VALUE_REDIS`, Redis có thể lưu String, Hash, Set, Sorted Set hoặc Stream, nhưng **Redis cache và cơ sở dữ liệu nguồn là hai hệ thống có thời điểm cập nhật khác nhau**. Bài này tập trung vào mô hình **cache-aside**: ứng dụng đọc Redis trước, khi cache miss thì đọc database rồi đưa kết quả vào Redis; khi dữ liệu nguồn thay đổi, ứng dụng phải vô hiệu hóa key liên quan.

Sau khi học, bạn có thể:

1. Phân biệt **xóa cache trước khi ghi DB**, **ghi DB rồi xóa cache**, **ghi đè cache khi ghi DB** và rủi ro của từng thứ tự.
2. Phân tích interleaving giữa luồng đọc, transaction SQL, cache fill, TTL và các request ghi đồng thời.
3. Chọn điểm phát hành invalidation **sau commit** và thiết kế xử lý lỗi khi thao tác Redis thất bại.
4. Đánh giá các cơ chế tăng độ tin cậy: TTL, retry, delayed double delete, event-driven invalidation, transactional outbox, CDC và kiểm soát version.
5. Viết và kiểm thử quy trình cập nhật bằng Java/Spring, nêu rõ mức nhất quán mà giải pháp thực sự bảo đảm.

**Giả định xuyên suốt:** database là *source of truth*. Redis chỉ chứa bản sao phục vụ đọc có thể tái tạo. Nếu Redis là nơi ghi dữ liệu nghiệp vụ duy nhất, lựa chọn transaction và durability phải được thiết kế khác; các quy trình cache-aside dưới đây không áp dụng nguyên xi.

## 2. Xác định hợp đồng nhất quán trước khi chọn thuật toán

Từ “nhất quán” thường được dùng cho nhiều cam kết khác nhau:

| Mức kỳ vọng | Ý nghĩa đối với bản ghi sản phẩm | Một cách đáp ứng |
| --- | --- | --- |
| **Đúng ở nguồn** | Sau commit, database lưu đúng phiên bản mới và các ràng buộc SQL vẫn hợp lệ | Transaction DB, constraint, optimistic locking |
| **Eventual consistency có giới hạn** | Redis có thể cũ trong một khoảng được chấp nhận rồi được xóa/làm mới | Invalidate sau commit, TTL và cơ chế phục hồi lỗi |
| **Read-your-writes** | Người vừa đổi giá phải đọc được chính giá mới của mình | Trả bản ghi đã commit, truy vấn DB trực tiếp hoặc yêu cầu version tối thiểu |
| **Monotonic reads** | Trong một phiên, người dùng đã thấy version 9 không được thấy lại version 8 | Session token / version check; tránh đọc replica/cache cũ |
| **Đọc tuyến tính hóa (linearizable)** | Mọi lượt đọc bắt đầu sau khi ghi đã hoàn tất phải thấy kết quả mới nhất theo thứ tự toàn cục | Điều phối đọc/ghi qua cùng nguồn có cơ chế phù hợp; cache-aside cơ bản không tự đạt |

Tài liệu này dùng quy ước **giá trị trong Redis có thể tạm cũ, nhưng không được coi là bản ghi đã commit trong DB**. Phần đọc dữ liệu nhạy cảm như số dư, giới hạn tín dụng, trạng thái chốt thanh toán thường cần đọc nguồn có tính nhất quán mạnh hơn hoặc dùng giao thức version rõ ràng. Không lấy cache làm bằng chứng một giao dịch đã hoàn tất.

Cần phân biệt hai phạm vi độc lập:

- Transaction SQL có thể atomically commit nhiều thay đổi **trong một database transaction**.
- Lệnh Redis như `DEL` là nguyên tử trên một key của Redis; `MULTI`/`EXEC` chỉ nhóm thao tác Redis. **Không có atomic commit ngầm giữa PostgreSQL và Redis**, kể cả hai thao tác được gọi trong cùng một hàm Java có `@Transactional`.

Vì vậy, câu hỏi thiết kế thực chất là: **Khi DB commit thành công nhưng invalidation chưa kịp hoàn tất, hoặc một lượt đọc cũ ghi cache muộn, hệ thống xử lý thế nào?**

## 3. Cache-aside: đường đọc và đường ghi chuẩn

### Đường đọc: cache hit hoặc fill sau cache miss

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant S as Service
    participant R as Redis
    participant D as Database
    C->>S: GET /products/42
    S->>R: GET product:42
    alt Cache hit
        R-->>S: value + version
    else Cache miss
        R-->>S: nil
        S->>D: SELECT ... WHERE id=42
        D-->>S: product version 7
        S->>R: SET product:42 value EX 120
    end
    S-->>C: product
```

Mã giả:

```text
function findProduct(id):
    key = "product:" + id
    cached = redis.GET(key)
    if cached exists:
        return decode(cached)

    product = database.SELECT_BY_ID(id)
    if product exists:
        redis.SET(key, encode(product), EX = 120 seconds)
    return product
```

Trong triển khai thực tế phải có quy tắc cho cache miss khi Redis lỗi, thời hạn TTL, null/negative caching, phiên bản dữ liệu, trạng thái “đang nạp” và giới hạn số lần truy vấn DB đồng thời. Đoạn trên mô tả **mô hình tối giản**, chưa giải quyết cạnh tranh giữa đọc và ghi.

### Đường ghi khuyến nghị ở mức cơ bản: commit database rồi xóa cache

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant S as Service
    participant D as Database
    participant R as Redis
    C->>S: PATCH /products/42
    S->>D: BEGIN; UPDATE products
    D-->>S: Update thành công
    S->>D: COMMIT
    D-->>S: Commit thành công
    S->>R: DEL product:42
    R-->>S: 0 hoặc 1 key bị xóa
    S-->>C: Kết quả cập nhật
```

Tại đây:

- **DB commit trước:** tránh ghi cache từ thay đổi chưa được database chấp nhận.
- **Vô hiệu hóa thay vì ghi đè giá trị:** lượt đọc tiếp theo lấy bản ghi từ nguồn, tránh việc hai writer ghi đè Redis theo thứ tự khác với commit SQL.
- **Sau commit:** không xóa do một transaction sau đó rollback.
- `DEL` trả `0` nếu key không tồn tại; đây vẫn là kết quả xóa hợp lệ, không phải lỗi vận hành.

Đây là **mặc định hữu ích cho cache-aside**, nhưng chưa phải giao thức bảo đảm nhất quán tuyệt đối. Cần phân tích các tình huống còn sót.

## 4. Thứ tự sai: xóa cache rồi mới ghi database

Ban đầu DB và Redis đều có version 7. Giả sử request A cập nhật giá, request B đọc cùng sản phẩm:

| Mốc | Request A: cập nhật | Request B: đọc | Kết quả |
| --- | --- | --- | --- |
| T1 | `DEL product:42` | | Redis trở thành cache miss |
| T2 | DB transaction chưa commit, DB vẫn version 7 | `GET product:42` → miss | B phải đọc DB |
| T3 | | `SELECT` → version 7; `SET product:42 = v7 EX 120` | Redis lại chứa v7 |
| T4 | `COMMIT` DB thành version 8 | | DB = v8 nhưng Redis = v7 |
| T5 | | Request mới `GET` → v7 | Dữ liệu cũ có thể tồn tại tới TTL hoặc lần invalidate khác |

```mermaid
sequenceDiagram
    autonumber
    participant W as Writer A
    participant R as Redis
    participant D as DB
    participant Q as Reader B
    W->>R: DEL product:42
    Q->>R: GET product:42
    R-->>Q: nil
    Q->>D: SELECT product
    D-->>Q: version 7
    Q->>R: SET version 7 EX 120
    W->>D: COMMIT version 8
    Note over R,D: Cache version 7 còn tồn tại sau commit
```

Ngay cả nếu thao tác `DEL` thành công, **thời điểm xóa quá sớm** tạo cơ hội cho dữ liệu cũ được nạp lại. Nếu update DB thất bại thì việc xóa sớm chỉ tạo cache miss không cần thiết; nhưng vấn đề nguy hiểm hơn là transaction **thành công** mà cache bị kẹt ở dữ liệu cũ.

Một biến thể khác là **ghi Redis trước rồi mới ghi DB**. Nếu Redis chứa v8 nhưng DB rollback và giữ v7, các client khác nhìn thấy “dữ liệu ảo” không được commit. Không dùng kiểu ghi này như thay thế transaction SQL.

## 5. Ghi database rồi xóa cache vẫn có race condition

Thứ tự sau commit giảm đáng kể cửa sổ sai lệch phổ biến, nhưng có một tình huống đặc biệt: **reader đã đọc DB cũ từ trước commit, rồi set cache sau lần xóa của writer**.

| Mốc | Reader A | Writer B | Trạng thái |
| --- | --- | --- | --- |
| T1 | `GET product:42` → miss | | Redis trống, DB = v7 |
| T2 | `SELECT` DB → v7 (chưa `SET`) | | A giữ v7 trong bộ nhớ ứng dụng |
| T3 | | `UPDATE`, `COMMIT` DB = v8 | DB = v8 |
| T4 | | `DEL product:42` thành công | Redis vẫn trống |
| T5 | `SET product:42 = v7 EX 120` | | Redis chứa v7 **sau** khi B đã invalidate |
| T6 | Request C đọc cache → v7 | | Dữ liệu cũ còn tới khi hết hạn/xóa lại |

```mermaid
sequenceDiagram
    autonumber
    participant A as Reader A
    participant D as Database
    participant B as Writer B
    participant R as Redis
    A->>R: GET product:42
    R-->>A: nil
    A->>D: SELECT
    D-->>A: version 7
    Note over A: A giữ v7, chưa SET
    B->>D: UPDATE + COMMIT version 8
    B->>R: DEL product:42
    R-->>B: 0
    A->>R: SET product:42 = v7 EX 120
    Note over A,R: Dữ liệu cũ bị tái nạp sau invalidation
```

Hàm ý quan trọng:

1. **`DEL` sau commit là lựa chọn mặc định hợp lý**, không phải bằng chứng hệ thống đã đạt linearizability.
2. TTL giới hạn thời gian tồn tại của **mỗi lần ghi cache** nếu được cấu hình đúng, nhưng không tự ngăn một request cũ nạp lại dữ liệu sau commit.
3. Luồng đọc từ **database replica bị lag** có thể lặp lại tình huống này ngay cả khi được bắt đầu sau commit trên primary.
4. Nếu yêu cầu không cho phép đọc version cũ, cần cơ chế ràng buộc phiên bản hoặc bỏ qua cache cho nhóm thao tác liên quan.

Đây là lý do các hệ thống ghi thường xuyên, đọc cùng một key có độ nóng cao hoặc có nhiều tầng cache phải chọn hợp đồng nhất quán rõ ràng ngay từ đầu.

## 6. Vì sao không nên cập nhật trực tiếp cache sau mỗi lần ghi DB?

Ví dụ hai request đồng thời sửa cùng một bản ghi. DB tuần tự commit version 8 rồi version 9; nhưng phản hồi `SET` sang Redis có thể đến theo thứ tự ngược lại:

```text
Writer A: DB commit v8 ----- chờ mạng ---------- Redis SET v8
Writer B:           DB commit v9 -- Redis SET v9

Kết thúc: DB = v9; Redis = v8
```

`SET` vào cùng một key là nguyên tử nhưng Redis không biết version 8 đã lạc hậu so với version 9 ở DB. Nếu cập nhật trực tiếp, phải có quy tắc **chỉ ghi khi version mới không thấp hơn version đang lưu**, và phải giải quyết trạng thái khi key bị mất/đã expire. Một giá trị Redis trống không chứng minh DB đang ở version 0.

| Chiến lược | Ưu điểm | Điểm yếu |
| --- | --- | --- |
| DB commit → `DEL` cache | Đơn giản; cache được nạp lại từ nguồn | Có cửa sổ dữ liệu cũ trước khi xóa và race nạp lại |
| DB commit → `SET` giá trị mới | Lượt đọc kế tiếp có thể hit nếu cập nhật đúng | Hai writer có thể `SET` đảo thứ tự; không xử lý xóa/đổi nhiều key đơn giản |
| `DEL` cache → DB commit | Dễ viết nhưng tạo miss trong lúc DB chưa đổi | Reader có thể tái nạp dữ liệu cũ trước commit |
| Cache write → DB commit | Có vẻ giảm latency đọc | Có thể thấy dữ liệu chưa commit; rollback làm cache sai |
| Write-through/write-behind | Hữu ích khi **có một tầng điều phối ghi** với semantics phù hợp | Tăng độ phức tạp durability, ordering và xử lý lỗi; không tự là transaction DB + Redis |

Chỉ chọn cập nhật cache trực tiếp khi dữ liệu và mức nhất quán yêu cầu cho phép, hoặc đã có cơ chế version/CAS đủ chặt. Với cache của bản ghi SQL thông thường, **invalidate sau commit** thường dễ kiểm soát hơn.

## 7. Điểm quan trọng nhất: invalidation phải gắn với commit

Trong code Java, annotation `@Transactional` không biến thao tác Redis thành một phần của transaction SQL. Nếu gọi Redis khi SQL transaction chưa commit, ứng dụng khác có thể đọc DB phiên bản cũ và nạp lại cache.

Ví dụ **không nên dùng**:

```java
@Transactional
public void changePrice(long id, long newPriceCents) {
    productRepository.updatePrice(id, newPriceCents);
    redisTemplate.delete("product:" + id); // Transaction SQL có thể CHƯA COMMIT
} // COMMIT chỉ xảy ra khi lời gọi transactional hoàn tất thành công
```

Tùy phương thức gọi qua Spring proxy, transaction interceptor thực hiện commit **sau khi thân method hoàn tất**. Vì vậy `delete()` bên trong method được gọi trước commit. Lỗi commit hoặc một transaction bị rollback cũng có thể tạo cache miss ngoài ý muốn.

### 7.1. Ví dụ Spring phát sự kiện sau commit

Đây là ví dụ cơ bản cho hệ thống **chấp nhận eventual consistency và TTL fallback**:

```java
// Java minh họa (bỏ qua import, constructor và phần repository).
record ProductChanged(long productId) {}

@Service
class ProductService {
    private final ProductRepository repository;
    private final ApplicationEventPublisher publisher;

    @Transactional
    public void changePrice(long id, long newPriceCents) {
        repository.updatePrice(id, newPriceCents);
        publisher.publishEvent(new ProductChanged(id));
    }
}

@Component
class ProductCacheInvalidator {
    private final StringRedisTemplate redis;

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void onProductChanged(ProductChanged event) {
        redis.delete("product:" + event.productId());
    }
}
```

`@TransactionalEventListener(AFTER_COMMIT)` chỉ kích hoạt khi transaction tương ứng commit thành công; nếu không có transaction, listener mặc định không chạy trừ khi được cấu hình `fallbackExecution`. Hành vi cần được kiểm chứng với cách ứng dụng cấu hình Spring proxy, event publisher và listener thực tế.

**Giới hạn rất quan trọng:** event ở đây chỉ sống trong bộ nhớ process. Nếu process chết ngay sau DB commit hoặc Redis không truy cập được, lần xóa có thể **mất vĩnh viễn**. Việc catch exception và ghi log không làm lần xóa được bảo đảm sẽ chạy lại. Nếu yêu cầu có thể phục hồi lỗi, dùng **transactional outbox hoặc CDC**, được trình bày ở phần sau.

### 7.2. Khi API cần read-your-writes

Sau khi cập nhật, API có thể trả về chính phiên bản/vị trí đã commit từ database. Các request đọc kế tiếp của cùng người dùng có thể:

- Đọc trực tiếp database primary một khoảng ngắn hoặc đến khi thấy version tối thiểu.
- Gửi `minVersion` (ví dụ `8`) cùng yêu cầu đọc; chỉ trả cache nếu `cached.version >= minVersion`, nếu không thì đọc nguồn.
- Tránh đọc từ database replica đang lag khi cần read-after-write.

Tuy nhiên một client đơn lẻ đạt read-your-writes không đồng nghĩa mọi client khác luôn nhận giá trị mới, và nếu yêu cầu đọc mạnh thì cache miss từ replica cũ vẫn không đủ.

## 8. Bảng phân tích lỗi: thao tác nào đã hoàn tất?

| Tình huống | Database | Redis | Hệ quả | Xử lý |
| --- | --- | --- | --- | --- |
| SQL rollback | Giữ v7 | Chưa xóa nếu dùng AFTER_COMMIT | Dữ liệu nguồn vẫn đúng | Không phát invalidation cho giao dịch thất bại |
| Commit v8, `DEL` thành công | v8 | Key bị xóa | Lần đọc miss tiếp theo có thể lấy v8 | Vẫn chú ý read-fill cũ và replica lag |
| Commit v8, Redis timeout trước khi xóa | v8 | Có thể còn v7 | Stale đến TTL hoặc xử lý lại | Outbox/retry bền vững, ghi metric cảnh báo |
| Redis trả timeout **sau khi** đã xóa | v8 | Key có thể đã xóa | Kết quả `DEL` không chắc chắn với client | Retry `DEL` an toàn theo key, vì thao tác idempotent |
| Process chết sau commit, trước khi gửi `DEL` | v8 | Có thể còn v7 | Không còn worker trong request để sửa | Ghi event vào outbox trong cùng transaction |
| Client retry request ghi sau timeout | Có thể v8 đã commit | Tùy mốc invalidation | Có nguy cơ áp dụng cập nhật nghiệp vụ lặp | Idempotency key, optimistic lock, thiết kế retry theo kết quả |
| Redis failover sau xóa | v8 | Xóa có thể chưa đến replica do replication bất đồng bộ | Key cũ có thể xuất hiện lại | TTL, replay sự kiện, version fence; không coi `DEL` ACK là durable tuyệt đối |
| DB replica lag khi refill | Primary v8, replica v7 | Cache có thể được set v7 | Kéo dài stale dù xóa đúng thứ tự | Refill từ nguồn đọc đủ mới hoặc kiểm tra version/LSN |

**Phân biệt kết quả nghiệp vụ và kết quả cache:** DB commit đã thành công nhưng Redis lỗi là một **cập nhật DB thành công với trạng thái invalidation chưa hoàn tất**. Không tự tuyên bố “giao dịch thất bại” rồi retry nguyên lệnh ghi DB nếu có nguy cơ tăng số dư/counter hoặc tạo đơn hàng lần thứ hai.

Nếu dữ liệu cache nhạy cảm đến mức không được đọc cũ trong trường hợp Redis bất ổn, cần đường **bypass cache** hoặc tạm từ chối các thao tác đọc có yêu cầu mới nhất, thay vì im lặng phục vụ cache cũ.

## 9. Các biện pháp giảm stale window và giới hạn thực sự của chúng

### 9.1. TTL bắt buộc và thời gian tồn tại hợp lý

Tại thời điểm fill:

```bash
# Chỉ minh họa trên Redis kiểm thử; production phải dùng dữ liệu đã được xác nhận.
redis-cli -p 6380 SET 'product:42' \
  '{"price_cents":100000,"version":7}' EX 120
redis-cli -p 6380 TTL 'product:42'
redis-cli -p 6380 DEL 'product:42'
redis-cli -p 6380 GET 'product:42'
```

Luôn gắn TTL khi cache fill, ví dụ `SET key value EX seconds` hoặc `PX milliseconds`. Lệnh `SET` thường thay thế TTL cũ nếu không chỉ định hạn mới, nên một lần refresh thiếu `EX` có thể vô tình tạo key sống vô hạn.

TTL là **lưới an toàn khi invalidation thất bại** và giới hạn vòng đời của một giá trị cache được ghi. TTL **không** bảo đảm dữ liệu không cũ quá một ngưỡng tính từ commit trong mọi chuỗi cạnh tranh: các request còn giữ snapshot cũ hoặc đọc replica lag vẫn có thể set lại các bản cũ sau khi TTL trước hết hạn. Nếu cần giới hạn nghiêm ngặt, phải đo/kiểm soát độ trễ dữ liệu nguồn và ngăn stale fill bằng version.

TTL quá ngắn tăng cache miss và tải lên DB; TTL quá dài mở rộng cửa sổ dữ liệu cũ khi hệ thống invalidation ngừng hoạt động. Dữ liệu được cập nhật liên tục thường cần cơ chế event + TTL, không chọn TTL như biện pháp duy nhất.

### 9.2. Delayed double delete: giảm xác suất nhưng không bảo đảm

Mẫu này thường được mô tả là:

```text
DEL cache
UPDATE database + COMMIT
wait một khoảng nhỏ theo workload
DEL cache lần nữa
```

Lần xóa thứ hai nhắm đến key cũ có thể được reader nạp lại trong khoảng transaction đang cập nhật. Tuy nhiên:

- Không có một khoảng `sleep` cố định đúng cho mọi transaction, GC pause, network delay và DB replica lag.
- Một reader bị tạm dừng lâu có thể `SET` bản cũ **sau** lần xóa thứ hai.
- Nếu lần xóa thứ hai do timer trong process thực hiện, crash có thể khiến nó không chạy.
- Tăng số xóa, số cache miss và khó quan sát lỗi; nếu không đo được ràng buộc, không thể gọi đây là bảo đảm nhất quán.

Nên ưu tiên **commit DB → invalidate có retry bền vững**, kết hợp TTL và version khi cần, thay vì dùng delay như giải pháp chính.

### 9.3. Lock theo key hoặc single-flight khi cache miss

Single-flight giúp nhiều request miss cùng một key chỉ gây một lần đọc DB. Redis lock có thể giúp một nhóm ứng dụng điều phối việc refill; nhưng lock phía cache **không tự khóa transaction ghi ở DB**. Nếu luồng writer không tham gia cùng giao thức và giữ lock đến đúng ranh giới, reader vẫn có thể nạp phiên bản cũ.

Khi dùng Redis lock, phải có thời hạn lease, token sở hữu và unlock có kiểm tra token (tránh xóa khóa của chủ mới). Với yêu cầu cứng về ghi vào database, cần **fencing token/kiểm soát version ở nguồn**, không dựa đơn thuần vào thời hạn lock Redis.

### 9.4. Tách dữ liệu luôn phải mới khỏi cache

Giá hiển thị có thể chấp nhận eventual consistency vài giây tùy nghiệp vụ. Nhưng **giá dùng để tính tiền trên đơn hàng, số dư khi trừ tiền, hạn mức hoặc trạng thái chốt giao dịch** cần được xác thực lại từ nguồn chính và có cơ chế giao dịch phù hợp. Không truyền trạng thái cache vào bước ghi tiền như thể đó là dữ liệu đã được khóa trong DB.

## 10. Transactional outbox: không làm mất yêu cầu vô hiệu hóa

Giải pháp phổ biến khi DB commit và gửi lệnh Redis nằm ở hai hệ thống khác nhau:

1. Trong **cùng SQL transaction**, cập nhật bảng nghiệp vụ và ghi một hàng sự kiện vào bảng **outbox**.
2. Sau commit, một publisher/CDC connector đọc outbox và gửi sự kiện `ProductChanged` tới kênh xử lý bền vững.
3. Consumer nhận sự kiện, xóa key Redis tương ứng hoặc xử lý theo version, rồi mới xác nhận đã xử lý.
4. Nếu consumer chết, hệ thống phát lại; vì vậy handler phải idempotent và chịu được sự kiện trùng/lệch thứ tự.

```mermaid
sequenceDiagram
    autonumber
    participant W as Update API
    participant D as SQL Database
    participant O as Outbox publisher
    participant Q as Durable queue / CDC
    participant I as Invalidation worker
    participant R as Redis
    W->>D: BEGIN
    W->>D: UPDATE products v8
    W->>D: INSERT outbox(ProductChanged, v8)
    W->>D: COMMIT
    D-->>W: Thành công
    O->>D: Đọc thay đổi outbox đã commit
    O->>Q: Gửi ProductChanged(id=42, v8)
    Q->>I: Giao sự kiện
    I->>R: DEL product:42
    R-->>I: OK
    I->>Q: ACK sự kiện
```

Sự kiện outbox gắn với transaction DB loại bỏ trường hợp **DB commit nhưng process chết trước khi tạo bất kỳ bằng chứng nào về việc cần invalidate**. Tuy nhiên, outbox chỉ cho biết **cần thực hiện** invalidation; nó không làm DB + Redis trở thành một transaction nguyên tử. Trong thời gian publisher/consumer chậm, Redis vẫn có thể phục vụ dữ liệu cũ.

### 10.1. Ví dụ SQL trong PostgreSQL

```sql
-- Schema minh họa, lựa chọn kiểu dữ liệu theo dự án thực tế.
CREATE TABLE products (
    id BIGINT PRIMARY KEY,
    price_cents BIGINT NOT NULL CHECK (price_cents >= 0),
    version BIGINT NOT NULL DEFAULT 0
);

CREATE TABLE cache_outbox (
    event_id UUID PRIMARY KEY,
    aggregate_type TEXT NOT NULL,
    aggregate_id BIGINT NOT NULL,
    aggregate_version BIGINT NOT NULL,
    event_type TEXT NOT NULL,
    occurred_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    published_at TIMESTAMPTZ
);

BEGIN;

-- Ví dụ request chỉ chấp nhận cập nhật khi version hiện tại là 7.
UPDATE products
SET price_cents = 120000, version = version + 1
WHERE id = 42 AND version = 7
RETURNING version;

-- CHỈ tiếp tục khi UPDATE trả đúng một hàng, version mới = 8.
INSERT INTO cache_outbox (
    event_id, aggregate_type, aggregate_id, aggregate_version, event_type
) VALUES (
    '80ae6ec6-0b45-4ce2-a7cc-5a90b1037251',
    'product', 42, 8, 'ProductChanged'
);

COMMIT;
```

Nếu `UPDATE` trả **0 hàng**, application phải rollback và trả conflict (hoặc quyết định retry trên phiên bản mới theo quy tắc nghiệp vụ). `version = version + 1` cùng điều kiện `WHERE version = ?` giúp ngăn **lost update ở database** giữa hai writer. Đây là một lớp bảo đảm khác với invalidation Redis.

`published_at` chỉ là ví dụ cho outbox poller. Nếu dùng Debezium đọc commit log, cơ chế đánh dấu đã publish và retention phải phù hợp pipeline; tránh sửa/xóa bản ghi theo cách làm mất khả năng replay/offset recovery.

### 10.2. Mã Java mô tả transaction + outbox

```java
// Pseudo-Java gần cú pháp Spring: repository và exception do dự án định nghĩa.
@Transactional
public Product changePrice(long id, long expectedVersion, long newPriceCents) {
    int count = productRepository.updatePriceIfVersionMatches(
        id, expectedVersion, newPriceCents
    );
    if (count != 1) {
        throw new OptimisticLockConflictException(id);
    }

    outboxRepository.insert(new CacheInvalidationEvent(
        UUID.randomUUID(),
        "product",
        id,
        expectedVersion + 1,
        "ProductChanged"
    ));

    return productRepository.findById(id);
}
```

**Điều kiện bắt buộc:** `productRepository` và `outboxRepository` phải ghi vào **cùng nguồn transaction** được Spring quản lý. Nếu mỗi repository sử dụng một database/connection manager độc lập, annotation `@Transactional` này **không đủ** để bảo đảm hai hàng được commit cùng nhau.

### 10.3. Chuyển sự kiện bằng polling hoặc CDC

Hai lựa chọn phổ biến:

- **Polling outbox:** lấy lô event chưa xử lý theo thời gian/ID, dùng cơ chế lease hoặc `FOR UPDATE SKIP LOCKED` phù hợp để tránh nhiều worker giẫm lên nhau; phát tới hàng đợi rồi đánh dấu kết quả. Cần phân tích khoảng lỗi giữa “đã gửi” và “đã đánh dấu”: event có thể gửi **lặp**, nên consumer idempotent.
- **CDC từ transaction log:** Debezium hoặc hệ thống tương tự đọc thay đổi đã commit; có thể dùng **Outbox Event Router** để biến hàng outbox thành event. Cần cấu hình retention, offset, backfill, schema và routing partition key.

Khi gửi qua Kafka hoặc queue có partition, dùng `aggregate_id` làm key nếu cần duy trì thứ tự trong phạm vi một entity. Nhưng thứ tự **giao nhận** và thứ tự **xử lý xong** có thể khác nhau khi worker retry/parallelism; một giải pháp chắc chắn hơn là gắn **version đơn điệu** trong event.

### 10.4. Consumer phải xử lý ít nhất một lần

```text
onEvent(ProductChanged event):
    try:
        redis.DEL("product:" + event.productId)   // lặp lại vẫn an toàn
        ack(event)
    catch transientError:
        retryWithBackoff(event)
        // Chưa ACK, sự kiện vẫn còn để phát lại.
```

Nếu consumer thực thi `DEL` thành công nhưng mất kết nối trước khi ACK, event có thể chạy lại và `DEL` trả `0`: vẫn thành công. Event chạy muộn cũng có thể xóa cache mới rồi gây thêm miss; điều này thường chấp nhận được với cache-aside, nhưng **không xử lý hết race reader ghi v7 sau delete**. Một consumer nhận nhiều event theo phiên bản cần ghi nhận độ trễ/tồn đọng và ngăn một bản cache cũ được nạp lại.

Đối với dead-letter queue (DLQ), không coi “đã vào DLQ” là đã invalidate. Phải có runbook replay DLQ, giám sát outbox lag và quyền vận hành sửa lỗi.

## 11. Kiểm soát version để chặn cache fill cũ

Nếu muốn giảm mạnh tình huống A đọc v7 rồi ghi lại Redis sau khi B đã phát hiện DB v8, có thể dùng **version fence** trong Redis. Ý tưởng:

1. Mỗi bản ghi DB có `version` tăng đơn điệu mỗi lần thay đổi.
2. Sự kiện invalidation kèm version đã commit, ví dụ `ProductChanged(id=42, version=8)`.
3. Redis lưu `fence` là **phiên bản tối thiểu đã biết là hợp lệ** cho entity đó.
4. Khi nạp cache, một thao tác Redis **nguyên tử** so sánh version đọc từ DB với fence và version dữ liệu đã cache; chỉ ghi nếu không làm tụt version.

Lưu ý: version phải được cấp **từ nguồn dữ liệu** khi commit, không sử dụng timestamp đồng hồ application để suy đoán thứ tự.

### 11.1. Hai key trong cùng slot

```text
product:{42}:data   -> Hash(version, payload), TTL 120 giây
product:{42}:fence  -> String(version), TTL quản lý riêng
```

Hash tag `{42}` khiến hai key thuộc **cùng hash slot** trong Redis Cluster, điều kiện cần nếu Lua script truy cập cả hai key. Fence không phải dữ liệu nghiệp vụ; nó là metadata chặn các luồng cache fill đã cũ.

### 11.2. Script khi sự kiện version mới được giao tới Redis

```lua
-- KEYS[1] = product:{42}:data
-- KEYS[2] = product:{42}:fence
-- ARGV[1] = phiên bản mới đã COMMIT ở DB
-- ARGV[2] = TTL của fence tính bằng mili giây
local eventVersion = tonumber(ARGV[1])
local fenceVersion = tonumber(redis.call("GET", KEYS[2]) or "-1")

if eventVersion > fenceVersion then
    redis.call("SET", KEYS[2], ARGV[1], "PX", ARGV[2])
end

local cachedVersion = tonumber(
    redis.call("HGET", KEYS[1], "version") or "-1"
)
if cachedVersion < eventVersion then
    redis.call("DEL", KEYS[1])
end
return 1
```

Nếu event v9 đến trước event v8, fence v9 sẽ không bị giảm về v8. Script chỉ xóa cache nếu cached version **thấp hơn** version của event; một event cũ đến muộn không xóa dữ liệu mới hơn.

### 11.3. Script khi reader muốn fill dữ liệu

Reader phải đọc bản ghi DB **kèm version** rồi mới gọi script:

```lua
-- KEYS[1] = product:{42}:data
-- KEYS[2] = product:{42}:fence
-- ARGV[1] = version lấy từ DB
-- ARGV[2] = payload tuần tự hóa
-- ARGV[3] = TTL cache, mili giây
local loadedVersion = tonumber(ARGV[1])
local fenceVersion = tonumber(redis.call("GET", KEYS[2]) or "-1")
local cachedVersion = tonumber(
    redis.call("HGET", KEYS[1], "version") or "-1"
)

if loadedVersion < fenceVersion or loadedVersion < cachedVersion then
    return 0 -- Bỏ cache fill đã cũ.
end

redis.call(
    "HSET", KEYS[1],
    "version", ARGV[1],
    "payload", ARGV[2]
)
redis.call("PEXPIRE", KEYS[1], ARGV[3])
return 1
```

Giả sử event v8 đã được xử lý, reader cũ từ trước giữ v7 sẽ bị từ chối: `7 < fence(8)`. Nếu reader C đã nạp v9, reader B đến sau với v8 cũng không thể ghi đè v9 vì `8 < cachedVersion(9)`.

**Giới hạn phải nêu rõ khi dùng kỹ thuật này:**

- Nó chỉ ngăn stale fill **sau khi Redis đã nhận fence tương ứng**; khoảng giữa DB commit và delivery event vẫn có thể phục vụ dữ liệu cũ.
- Fence hết TTL quá sớm, Redis bị flush/mất dữ liệu hoặc failover mất lần tăng fence sẽ giảm bảo đảm. TTL fence phải dài hơn mọi in-flight reader hợp lệ và độ trễ xử lý/replay dự kiến; nếu không thể đặt ngưỡng hữu hạn, cần **fence bền vững hơn hoặc kiểm tra version ở DB trước khi phục vụ**.
- Lua script nguyên tử trong phạm vi Redis node/slot, **không** đồng bộ transaction DB. Dữ liệu nguồn đọc từ replica bị lag vẫn cần chính sách read consistency.
- Không tự suy ra hệ thống đã đạt linearizability vì có version fence; yêu cầu đó cần protocol mạnh hơn, thường là đọc trực tiếp nguồn hoặc khóa/serialization chung cho cả đọc và ghi.
- Script phải được kiểm thử với overflow/kiểu version, TTL, số lượng key và quyền ACL; không dùng `EVAL` dài hoặc tác vụ truy cập nhiều key cross-slot.

Độ phức tạp tăng đáng kể, nên chỉ triển khai khi lỗi stale fill có tác động thực sự và các cách đơn giản đã không đáp ứng SLO.

## 12. Những điểm mở rộng thường làm invalidation thiếu

### 12.1. Một thay đổi DB ảnh hưởng nhiều cache key

Đổi giá của `product:42` có thể ảnh hưởng:

```text
product:42
category:7:products
search:keyword:phone:page:1
promotion:summer:product:42
homepage:featured
```

`DEL product:42` không tự làm mới trang danh mục hoặc kết quả tìm kiếm đã được cache. Cần thiết kế **bản đồ phụ thuộc**: mutation nào làm đổi những thực thể tổng hợp nào; nếu số key biến thể rất lớn hoặc khó liệt kê, cân nhắc cache kết quả theo version/generation, TTL ngắn, tránh cache tổng hợp, hoặc phát event để từng nơi tự invalidate.

Không dùng `KEYS *pattern*` trên production để xóa hàng loạt: câu lệnh quét đồng bộ toàn keyspace có thể chặn Redis. Nếu cần rà soát, dùng `SCAN` theo lô và giới hạn tác động; nhưng **`SCAN` cũng không cung cấp snapshot nguyên tử**, nên không đủ cho một giao thức invalidation có bảo đảm cứng. Thiết kế key/version ngay từ đầu tốt hơn “xóa bằng wildcard” vào lúc ghi.

### 12.2. Multi-layer cache

Ứng dụng Java có thể dùng Caffeine/L1 cache, Redis/L2, CDN và browser cache. Xóa Redis **không tự xóa** bản sao trong Caffeine hoặc CDN. Sự kiện `ProductChanged(version=8)` có thể phải đi tới mọi tầng; mỗi tầng có TTL/khả năng retry riêng. Nếu một tầng chỉ dùng Pub/Sub dễ mất event, cần kiểm chứng lại kế hoạch phục hồi cache khi listener mất kết nối.

### 12.3. Negative caching, INSERT và DELETE

Đôi khi Redis lưu “không tìm thấy” để giảm truy vấn DB. Sau khi `INSERT product:42` thành công, phải invalidate **negative cache** tương ứng, nếu không request vẫn trả 404 đến hết TTL. Sau khi `DELETE` bản ghi DB, một bản cache dương còn tồn tại sẽ tạo “bản ghi ma”.

Không dùng cùng một giá trị `null` để biểu diễn cả “cache miss” và “DB không có bản ghi” mà không phân biệt trạng thái; nếu dùng sentinel cho negative cache, đặt TTL ngắn và xử lý invalidation khi bản ghi được tạo.

### 12.4. Replication và Redis Cluster

Redis replica thường đồng bộ bất đồng bộ; nếu ứng dụng đọc từ replica của Redis hoặc failover xảy ra đúng lúc invalidate, có thể quan sát key cũ. `WAIT` giúp giảm khả năng replica chưa nhận thay đổi nhưng **không** biến Redis thành hệ thống nhất quán mạnh, càng không biến DB và Redis thành một transaction.

Với Redis Cluster, đảm bảo các key được Lua so sánh trong cùng hash slot. Nếu dùng Stream để chuyển invalidation, cần thiết kế độ bền/retention/ACK phù hợp: Redis Stream có thể cung cấp hàng đợi có lưu giữ, nhưng **không tự gắn transaction** với commit SQL khi writer chỉ `XADD` sau commit.

## 13. Quan sát, SLA và runbook khi invalidation thất bại

Để biết cơ chế có thực sự hoạt động, nên đo:

| Chỉ số | Ý nghĩa | Mẫu cảnh báo/điều tra |
| --- | --- | --- |
| `db_commit_to_invalidate_ms` p50/p95/p99 | Độ trễ từ mốc DB commit đến khi Redis xóa/đặt fence | Lag tăng bất thường so với mục tiêu stale window |
| Số invalidation thất bại | Lỗi mạng, Redis timeout, ACL, failover, worker chết | Có commit nhưng không có retry hoặc thiếu event |
| Outbox backlog và tuổi event già nhất | Tình trạng pipeline chưa xử lý xong | Worker dừng, CDC lag, message poison |
| Số lần drop cache fill do version thấp | Phát hiện read-fill race | Tăng mạnh khi có traffic ghi cao/DB replica lag |
| Cache hit/miss, DB QPS, p95/p99 API | Đánh đổi hiệu năng của invalidation | Stampede hoặc DB bị quá tải khi xóa nhiều key |
| Mẫu đối soát `cached.version` với `db.version` | Phát hiện stale thực tế | Sai lệch theo key/hot key, thời gian tồn tại |
| TTL sai/không có và key count | Phát hiện entry không tự hết hạn | Đường ghi cache thiếu `EX` |

Mục tiêu ví dụ: *“95% invalidation hoàn tất trong 500 ms sau commit, 99,9% trong 5 giây; mọi sự kiện còn tồn đọng phải được phát lại; cache có TTL tối đa 120 giây”*. Đây là **mục tiêu thiết kế cần đo**, không phải bảo đảm suy ra từ Redis hay outbox. Nếu yêu cầu “không bao giờ có đọc cũ sau commit” thì phải thay kiến trúc đọc; một SLO eventual consistency không đáp ứng yêu cầu này.

### Quy trình xử lý sự cố

1. Xác định nguồn đang lưu version nào, cache đang chứa version nào, và timestamp commit mới nhất. Ưu tiên tính đúng của DB.
2. Kiểm tra lỗi xóa cache, log listener, outbox backlog, CDC offset, TTL và mạng Redis. Tách lỗi cache hit cũ với việc DB replica bản thân cũng đang trễ.
3. Nếu bộ xử lý invalidation ngừng, cho worker retry/replay theo event ID và version; giảm nguồn đọc cache cho tuyến nghiệp vụ cần dữ liệu mới.
4. Không thực hiện `FLUSHALL` để sửa một key stale trên production. Invalidate có phạm vi hoặc nâng generation của namespace bị ảnh hưởng theo runbook.
5. Sau khôi phục, đo thời gian sai lệch thật và thêm kịch bản kiểm thử tái hiện race/lỗi cụ thể.

## 14. Thực hành tái hiện race condition trong môi trường thử

Bạn có thể dựng hai luồng đọc/ghi bằng test harness Java hoặc integration test. Sử dụng database và Redis riêng cho kiểm thử để kiểm soát được thứ tự. Không cần dựa vào `Thread.sleep()` để **bảo đảm** thứ tự: dùng `CountDownLatch` hoặc barrier trong test.

### Kịch bản A — `DEL` trước commit làm cache cũ

Khởi tạo `products(42, price=100000, version=7)`; Redis chứa `product:42=v7`.

1. Writer A thực thi `DEL product:42` rồi **tạm dừng** trước commit.
2. Reader B gặp cache miss, đọc DB v7 rồi `SET product:42=v7 EX 120`.
3. Cho writer A commit DB v8.
4. Reader C đọc Redis, quan sát v7. Test phải fail nếu implementation tuyên bố luôn trả dữ liệu mới sau commit.

### Kịch bản B — DB commit rồi `DEL` nhưng reader fill muộn

1. Redis trống, Reader A gọi DB và nhận v7 nhưng được barrier chặn **trước** khi `SET`.
2. Writer B commit v8 rồi `DEL product:42`.
3. Thả barrier cho Reader A `SET v7`.
4. Reader C quan sát Redis. Với mô hình cache-aside cơ bản, kết quả v7 chứng minh **race vẫn tồn tại**.
5. Bật cơ chế **version fence**, lặp lại: cho event v8 được xử lý trước khi thả barrier; cache fill v7 phải bị từ chối.

### Kịch bản C — SQL commit thành công, Redis lỗi

1. Writer B commit DB v8 và ghi event outbox cùng transaction.
2. Tạm ngắt mạng Redis; consumer không xóa được, **không ACK**.
3. Khôi phục kết nối; consumer retry và Redis xóa key hoặc đặt fence v8.
4. Đối chiếu outbox/event ID, version cuối và số lần retry. Nếu producer dùng event trong bộ nhớ không có outbox, tái hiện crash process ngay sau commit để thấy khả năng mất event.

### Kịch bản D — Event đến sai thứ tự

1. DB có v9; Redis đã nhận invalidation v9.
2. Phát lại event v8 sau v9.
3. Xác nhận fence không tụt về v8 và cache v9 không bị ghi đè bởi v8.
4. Cố ý cho reader v7 đến muộn; xác nhận cơ chế compare-version từ chối ghi.

### Kịch bản E — Cập nhật từ DB replica trễ

1. Primary commit v8, Redis đã xóa v7.
2. Cấu hình đường refill đọc replica SQL vẫn trả v7.
3. Kiểm tra nguy cơ nạp lại v7; nếu đường đọc cần version ít nhất v8, phải chuyển sang primary/chờ replica bắt kịp hoặc từ chối cache fill.

Một bài test đạt yêu cầu phải ghi **thứ tự sự kiện**, version DB, version cache, kết quả `DEL`/Lua, thời gian TTL, số lần retry và kết quả reader cuối. Khi kiểm thử tải cao, không chỉ dựa vào số lượng request thành công: stale read có thể vẫn trả HTTP 200.

## 15. Bảng quyết định cho từng nhóm dữ liệu

| Dữ liệu | Chiến lược đề xuất | Vì sao |
| --- | --- | --- |
| Trang sản phẩm, profile ít thay đổi | DB commit → invalidate, TTL vừa phải, đo lag | Đơn giản, eventual consistency có thể chấp nhận nếu chính sách rõ |
| Cache giá hiển thị có traffic cao | Invalidate sau commit + outbox/CDC + TTL; cân nhắc version fence cho hot key | Giảm mất event và stale fill trong đợt ghi đồng thời |
| Giá xác nhận tại thanh toán | Đọc/khóa hoặc kiểm tra version từ DB theo transaction thanh toán | Không lấy cache như nguồn quyết định số tiền phải trả |
| Số dư và hạn mức giao dịch | Thao tác nguyên tử/transaction ở system of record, kiểm tra DB | Yêu cầu mạnh hơn eventual consistency của cache-aside |
| Kết quả tìm kiếm/tổng hợp nhiều entity | Invalidate theo dependency hoặc namespace generation, TTL có đo đạc | Một mutation có thể làm thay đổi hàng loạt kết quả |
| Session/permission dùng để kiểm soát truy cập | Chính sách revocation riêng, TTL, version hoặc đọc nguồn khi cần | Stale permission có thể tạo rủi ro truy cập |
| Negative cache cho ID không tồn tại | TTL ngắn, invalidate sau INSERT | Tránh 404 giả sau khi bản ghi được tạo |

Hãy trả lời ba câu trước khi triển khai: **Ai là nguồn sự thật? Độ cũ tối đa chấp nhận được là bao nhiêu? Nếu Redis hoặc event pipeline ngừng đúng lúc commit, hệ thống cần phản ứng thế nào?** Những câu này quyết định có đủ dùng TTL và `DEL` hay phải bổ sung outbox/version/bypass.

## 16. Checklist triển khai

- [ ] Database là nguồn sự thật; có mô tả mức nhất quán yêu cầu cho từng API.
- [ ] Tất cả write path đều xác định key/cache dependency bị ảnh hưởng, kể cả INSERT, UPDATE, DELETE và negative cache.
- [ ] Không phát invalidation trước commit; không dùng `@Transactional` như thể nó bao trùm Redis.
- [ ] Đã thiết kế xử lý DB commit thành công nhưng Redis không khả dụng; phân biệt commit result với cache result.
- [ ] Các cache fill đều có TTL; nếu yêu cầu chặn stale fill, đã có version, fence hoặc cơ chế đọc nguồn mạnh hơn.
- [ ] Sự kiện outbox (nếu có) ghi trong **cùng SQL transaction**; consumer retry và idempotent, có DLQ/replay.
- [ ] Có cách xử lý event trùng, đảo thứ tự; không giả định network/queue bảo đảm “exactly once” cho mọi hiệu ứng cuối.
- [ ] Trong Redis Cluster, các key dùng chung Lua cùng hash slot và đã thử với client Cluster-aware.
- [ ] Đã kiểm thử race read-fill, SQL rollback, Redis timeout sau commit, crash producer/consumer, failover và DB replica lag.
- [ ] Đã có metric `commit → invalidate`, tuổi outbox, lỗi Redis, stale version sampling và cách bypass cache khi khẩn cấp.

## 17. Câu hỏi tự kiểm tra

1. Một service gọi `DEL` trước khi `UPDATE` SQL. Hãy viết một thứ tự xen kẽ khiến Redis chứa dữ liệu cũ **sau** khi SQL đã commit thành công.
2. Vì sao DB commit rồi `DEL` là mặc định hợp lý hơn, và reader nào vẫn có thể tái nạp dữ liệu cũ?
3. `@TransactionalEventListener(AFTER_COMMIT)` giải quyết vấn đề gì? Vì sao vẫn có thể mất invalidation khi process chết?
4. Tại sao gửi lệnh `XADD` vào Redis Stream bên trong một transaction SQL không biến hai hệ thống thành một commit nguyên tử?
5. Với outbox, lỗi xảy ra **sau khi** consumer `DEL` nhưng **trước khi** ACK thì có thể xuất hiện điều gì? Vì sao `DEL` có thể retry?
6. Hai writer lần lượt commit version 8 rồi version 9, nhưng `SET` Redis tới theo thứ tự v9 rồi v8. Dùng version nào để không cho cache bị lùi?
7. Vì sao delayed double delete không đủ để chứng minh cache không bao giờ cũ?
8. Nếu API thanh toán cần giá mới nhất, có nên lấy `price_cents` từ một cache sản phẩm có TTL 120 giây không? Thiết kế cách xác minh tại nguồn.

## Tài liệu tham khảo

- [Redis — Cache-aside pattern](https://redis.io/docs/latest/develop/use-cases/cache-aside/)
- [Redis — SET, tùy chọn EX/PX và TTL](https://redis.io/docs/latest/commands/set/)
- [Redis — DEL và ngữ nghĩa xóa key](https://redis.io/docs/latest/commands/del/)
- [Redis — Transactions, MULTI/EXEC và giới hạn rollback](https://redis.io/docs/latest/develop/using-commands/transactions/)
- [Redis — Replication, WAIT và tính bất đồng bộ](https://redis.io/docs/latest/operate/oss_and_stack/management/replication/)
- [Redis — Keyspace notifications và giới hạn Pub/Sub](https://redis.io/docs/latest/develop/pubsub/keyspace-notifications/)
- [Spring Framework — Transaction-bound events, AFTER_COMMIT](https://docs.spring.io/spring-framework/reference/7.0/data-access/transaction/event.html)
- [Debezium — Transactional outbox và Outbox Event Router](https://debezium.io/documentation/reference/stable/transformations/outbox-event-router.html)
