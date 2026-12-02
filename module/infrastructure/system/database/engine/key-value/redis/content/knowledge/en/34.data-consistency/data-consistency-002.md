# Tranh chấp đọc–ghi trong cache-aside

## 1. Bài toán cần giải quyết

**Cache-aside** là mẫu tích hợp trong đó ứng dụng tự quyết định khi nào đọc Redis, khi nào đọc cơ sở dữ liệu chính (database, viết tắt là DB), khi nào đưa dữ liệu vào cache và khi nào vô hiệu hóa cache. Cách này phổ biến vì đơn giản, tận dụng được Redis với các cấu trúc String, Hash, TTL, và giảm số lần truy vấn DB. Tuy nhiên, khi nhiều request chạy đồng thời, kết quả đọc và ghi có thể bị **đảo thứ tự**: một request đọc dữ liệu cũ từ DB nhưng chỉ ghi nó vào Redis **sau khi** request khác đã cập nhật DB và xóa cache.

Bài học thuộc chương **Nhất quán dữ liệu** của module `DATABASE_ENGINE_KEY_VALUE_REDIS`. Kiến thức liên hệ trực tiếp đến thiết kế khóa, TTL, cache, Redis command và transaction, replication/Cluster, Java client và chẩn đoán hiệu năng. Phạm vi chính là tương tác giữa **DB nguồn dữ liệu** và **Redis cache** trong môi trường có nhiều request hoặc nhiều instance Java.

Sau bài học, người học có thể:

1. Mô tả chính xác thứ tự thao tác khiến cache chứa giá trị cũ sau khi DB đã commit giá trị mới.
2. Phân tích các biến thể tranh chấp: read–write, write–write, invalidation đến chậm, đọc DB replica và cache stampede.
3. Xác định loại nhất quán ứng dụng thật sự cần, thay vì giả định Redis và DB tham gia chung một giao dịch nguyên tử.
4. Triển khai nền tảng cache-aside có TTL, cập nhật DB rồi xóa cache **sau commit**, kèm retry và quan sát lỗi.
5. Giải thích điều kiện áp dụng, giới hạn và chi phí của delayed double delete, khóa theo key, version check và transactional outbox.
6. Xây dựng bài kiểm thử đồng thời có thể tái hiện lỗi bằng rào chắn (barrier), điều khiển lịch thực thi và đo stale window.
7. Đưa ra quyết định kỹ thuật cho dữ liệu cache có thể tái tạo, dữ liệu nhạy về độ mới và dữ liệu không cho phép đọc cũ.

## 2. Cache-aside hoạt động thế nào khi không có tranh chấp?

Giả sử nguồn sự thật là bảng SQL `products`, Redis chứa bản sao sản phẩm:

| Thành phần | Giá trị minh họa |
|---|---|
| DB | `products(id=42, price=100, version=1)` |
| Redis key | `product:42` |
| Redis value | JSON `{"price":100,"version":1}` |
| TTL | 5 phút |
| Yêu cầu | Giá sản phẩm phải được cập nhật lại trong cache sau khi DB thay đổi |

Luồng đọc thông thường:

```text
GET /products/42
      |
      v
Redis GET product:42
      |
      +-- HIT ---> trả bản cache (tuân theo chính sách độ mới)
      |
      +-- MISS --> SELECT từ DB
                       |
                       v
                   SET Redis với TTL
                       |
                       v
                    trả dữ liệu
```

Luồng ghi thường dùng:

```text
PUT /products/42
      |
      v
UPDATE DB trong transaction
      |
      v
COMMIT thành công
      |
      v
DEL product:42 trong Redis
      |
      v
Các lần đọc tiếp theo gặp MISS và nạp lại từ DB
```

Pseudocode nền tảng:

```java
ProductDto getProduct(long id) {
    String key = "product:" + id;
    ProductDto cached = cache.get(key);
    if (cached != null) {
        return cached;
    }

    ProductDto loaded = productRepository.getById(id);
    cache.set(key, loaded, Duration.ofMinutes(5));
    return loaded;
}

// Cấu trúc logic; thao tác xóa phải diễn ra sau COMMIT DB.
void updateProduct(long id, UpdateCommand command) {
    databaseTransaction(() -> productRepository.update(id, command));
    cache.delete("product:" + id);
}
```

Đây là cách giới thiệu cache-aside, **chưa phải lời giải hoàn chỉnh cho đồng thời**. Hai luồng riêng biệt có thể xen kẽ tại bất kỳ bước I/O nào. Hơn nữa, Redis và DB thường là hai hệ thống có transaction độc lập; thao tác `COMMIT SQL` và `DEL Redis` không phải một hành động nguyên tử xuyên hệ thống.

### 2.1. Các tên gọi cần phân biệt

- **Cache hit**: Redis có dữ liệu để trả.
- **Cache miss**: Redis không có key, ứng dụng cần đọc DB và nạp lại.
- **Invalidate**: đánh dấu dữ liệu không còn hợp lệ, phổ biến nhất là `DEL` key cache.
- **Populate/repopulate**: ghi giá trị vừa đọc từ DB vào Redis sau miss.
- **Stale read**: trả dữ liệu cũ hơn trạng thái DB mà nghiệp vụ mong đợi.
- **Stale overwrite**: một request nạp lại dữ liệu cũ làm cache chứa bản cũ, thậm chí sau khi cache đã được vô hiệu hóa.

Sự khác biệt quan trọng: **TTL chỉ giới hạn tuổi tồn tại của một key sau khi được ghi**. TTL không bảo đảm key luôn phản ánh DB mới nhất, và không ngăn request ghi dữ liệu cũ vào cache sau khi người khác xóa key.

## 3. Race quan trọng nhất: đọc cũ rồi nạp cache sau khi ghi mới

Xét hai request chạy song song:

- **R (reader):** lấy sản phẩm 42.
- **W (writer):** thay giá từ 100 thành 120.

Ban đầu Redis không có `product:42`; DB chứa `price=100, version=1`.

| Thời điểm | Reader R | Writer W | Redis | DB |
|---|---|---|---|---|
| T1 | `GET product:42` → MISS | | Trống | v1 / 100 |
| T2 | `SELECT` DB → nhận v1 / 100 | | Trống | v1 / 100 |
| T3 | Đang xử lý/chậm mạng, chưa SET | `UPDATE` → COMMIT v2 / 120 | Trống | v2 / 120 |
| T4 | | `DEL product:42` | Trống | v2 / 120 |
| T5 | `SET product:42 = v1 / 100 EX 300` | | **v1 / 100 (sai)** | v2 / 120 |
| T6 | Request mới `GET` → HIT v1 / 100 | | **v1 / 100** | v2 / 120 |

Mặc dù writer đã dùng **“ghi DB trước, xóa cache sau”** đúng thứ tự thông thường, reader vẫn có thể đặt bản cũ vào Redis sau khi thao tác xóa kết thúc.

```mermaid
sequenceDiagram
    participant R as Reader R
    participant C as Redis
    participant D as Database
    participant W as Writer W
    R->>C: GET product:42
    C-->>R: MISS
    R->>D: SELECT product 42
    D-->>R: price=100, version=1
    Note over R: Tạm dừng trước khi nạp cache
    W->>D: UPDATE price=120, COMMIT version=2
    D-->>W: Commit thành công
    W->>C: DEL product:42
    C-->>W: Đã xóa (hoặc key chưa tồn tại)
    R->>C: SET product:42 = version 1, TTL=300s
    Note over C: Giá trị cũ xuất hiện trở lại
```

**Điểm cốt lõi:** `DEL` và `SET` là hai lệnh Redis riêng biệt, thực hiện bởi hai request khác nhau. Tính nguyên tử của từng lệnh Redis không tạo ra thứ tự toàn cục giữa `SELECT DB`, `COMMIT DB` và `SET Redis`.

### 3.1. Vì sao dữ liệu cũ có thể tồn tại lâu?

Nếu bản cũ được `SET EX 300` ở T5, nó có thể phục vụ các lần đọc tiếp theo gần 5 phút, trừ khi lại có lần cập nhật/invalidating khác. Cửa sổ sai lệch có thể dài hơn **thời gian từ commit đến invalidation**, vì bản nạp lỗi đã đi vào cache sau invalidation.

TTL ngắn làm giảm thời gian sai lệch trong nhiều trường hợp, nhưng tăng cache miss, tải DB và chi phí refill. TTL dài giảm tải DB nhưng kéo dài hậu quả của stale overwrite. Không có một TTL cố định giải quyết triệt để thứ tự đọc–ghi.

### 3.2. Điều gì nếu reader đã trả kết quả v1 trước khi writer commit?

Một hệ thống cache-aside eventual consistency thường chấp nhận reader đọc v1 **trước** khi writer commit v2. Lỗi đáng chú ý ở đây là **sau khi commit và invalidation hoàn tất**, request mới vẫn có thể gặp v1 vì reader cũ nạp lại Redis muộn.

Để đánh giá chính xác phải định nghĩa thời điểm so sánh: bắt đầu request, thời điểm DB commit, lúc invalidation thành công và lúc response trả cho client. Không thể coi mọi read v1 trong lúc writer đang chạy đều là lỗi nghiệp vụ.

## 4. Những kiểu tranh chấp và sai lệch khác

### 4.1. Xóa cache trước khi DB commit

Một phương án dễ viết nhưng rủi ro:

```text
W: DEL cache
R: GET cache -> MISS
R: SELECT DB -> giá trị cũ
R: SET cache -> giá trị cũ
W: UPDATE DB -> COMMIT giá trị mới
```

Sau khi W commit, cache vẫn giữ giá trị cũ. Vì vậy, quy tắc nền tảng là **commit DB trước rồi mới invalidate cache**. Quy tắc này giảm một nhóm lỗi nhưng vẫn chưa ngăn được race trong mục 3.

Nếu UPDATE DB nằm trong transaction nhưng code xóa cache **trước khi transaction thực sự commit**, vẫn có cùng rủi ro. Ví dụ, gọi `cache.delete()` ở cuối method có `@Transactional` thường diễn ra **trước khi Spring transaction interceptor commit**; chỉ nhìn thứ tự hai dòng code rất dễ nhầm.

### 4.2. Hai writer ghi cùng một hàng DB

Giả sử W1 ghi giá 120, W2 ghi giá 130. Hai giao dịch cạnh tranh, DB quyết định thứ tự commit. Nếu logic ứng dụng đọc rồi sửa một entity thiếu optimistic lock, có thể xuất hiện **lost update** tại chính DB.

```text
W1: SELECT price=100
W2: SELECT price=100
W1: UPDATE price=120, COMMIT
W2: UPDATE price=130, COMMIT
```

Cache-aside không thể sửa dữ liệu DB đã bị ghi đè ngoài ý muốn. Cần xử lý tranh chấp DB bằng transaction isolation, optimistic locking (trường `version`), pessimistic locking hoặc quy tắc nghiệp vụ phù hợp.

Bên cạnh đó, sự kiện invalidation từ W1 có thể đến Redis **sau** sự kiện W2. Nếu cache đang chứa v3 mà một event cũ xóa key, kết quả thường là miss không cần thiết; nếu hệ thống **ghi giá trị payload** theo event mà không kiểm version, có thể đưa v2 cũ đè v3 mới. Khi dùng event/CDC, phải phân biệt **invalidate** với **update cache từ event**, và kiểm tra tính thứ tự/phiên bản.

### 4.3. DB commit thành công nhưng xóa Redis thất bại

```text
UPDATE DB -> COMMIT v2 thành công
DEL Redis -> timeout / Redis unavailable / network partition
```

Nếu cache cũ còn sống, reader có thể tiếp tục thấy v1 đến khi TTL hết hoặc hệ thống retry invalidation thành công. Vì SQL và Redis không có transaction nguyên tử chung theo cách triển khai cache-aside thông thường, đây là một **failure window không thể bỏ qua**.

Gọi lại `DEL` là idempotent về tác dụng xóa key nên tương đối thuận tiện cho retry. Tuy nhiên, nếu chương trình chỉ gọi một lần rồi bỏ qua lỗi, yêu cầu cập nhật không được bảo đảm. Cần giám sát, retry có giới hạn, hàng đợi công việc bền vững hoặc transactional outbox tùy SLO.

### 4.4. Đọc từ DB replica chưa bắt kịp primary

DB có thể có mô hình primary/replica bất đồng bộ. Writer commit v2 trên primary, xóa cache, nhưng reader miss và đọc từ replica còn ở v1:

```text
W: COMMIT v2 trên DB primary
W: DEL Redis
R: Redis MISS
R: SELECT DB read-replica (lag) -> v1
R: SET Redis v1
```

Đây là một nguồn stale overwrite **ngay cả khi không có reader bắt đầu trước writer**. Với đường đọc cần độ mới cao, cần chính sách route về DB primary, session consistency/read-your-writes hoặc cơ chế version/fence để tránh nạp version thấp hơn đã biết.

### 4.5. Negative caching, xóa bản ghi và tái tạo bản ghi

Ứng dụng thường cache “không tồn tại” bằng marker `NOT_FOUND` trong thời gian ngắn để tránh truy vấn DB liên tục. Khi một sản phẩm vừa được tạo, marker âm cũ có thể che khuất bản ghi mới nếu không invalidate đúng.

Tình huống nguy hiểm hơn: reader thấy hàng chưa tồn tại, writer tạo hàng, xóa marker, reader sau đó nạp marker `NOT_FOUND` cũ. Đây là cùng một mẫu race. Khi thiết kế version fencing, phải cân nhắc version cho **trạng thái không tồn tại** và **xóa** (tombstone). Nếu xóa rồi tạo lại cùng ID, version reset về 1 có thể gây lỗi kiểu ABA; version cần tăng đơn điệu trong phạm vi ID hoặc có generation mới.

### 4.6. Cache stampede / thundering herd

Một key hết TTL trong lúc lưu lượng lớn:

```text
100 request cùng GET -> MISS
100 request cùng SELECT -> tải DB tăng mạnh
nhiều request cùng SET -> bản hoàn thành sau cùng chiếm cache
```

Ngay cả khi không có writer, stampede gây tải và tăng độ trễ. Nếu có writer xen vào, những lần `SET` muộn còn dễ tạo stale overwrite. Singleflight, lock per key hoặc stale-while-revalidate có thể giảm stampede nhưng phải được kết hợp với quy tắc độ mới; chúng không tự sửa được tranh chấp DB/Redis.

## 5. Phân loại yêu cầu nhất quán trước khi chọn giải pháp

Không phải tất cả ứng dụng cần cùng một mức độ nhất quán. Đặt mục tiêu rõ ràng:

| Loại dữ liệu | Độ mới mong đợi | Phương án thường xem xét |
|---|---|---|
| Danh mục mô tả, hình ảnh, gợi ý | Chấp nhận dữ liệu cũ trong thời gian giới hạn | Cache-aside + invalidate sau commit + TTL + metric |
| Giá hiển thị | Có thể chấp nhận độ trễ nhỏ, nhưng giá thanh toán cần đúng | Cache giá hiển thị; xác nhận giá tại DB trong giao dịch đặt hàng |
| Giỏ hàng/số lượng tồn | Tùy nghiệp vụ, cần phát hiện update đồng thời | DB transaction/optimistic lock; cache chỉ là bản sao |
| Session hoặc quyền truy cập | Có thể yêu cầu thu hồi hiệu lực nhanh | Cơ chế revoke/fence, TTL phù hợp; kiểm quyền ở nguồn có thẩm quyền |
| Số dư, chuyển tiền, thanh toán | Không được quyết định dựa vào bản cache cũ | DB/ledger có giao dịch và kiểm soát đồng thời; Redis phục vụ dữ liệu phụ trợ |
| Bảng xếp hạng, thông kê | Có thể chấp nhận eventual consistency | TTL, batch refresh hoặc stream processing có version |

Các khái niệm cần ghi trong thiết kế:

- **Staleness budget:** chấp nhận dữ liệu cũ trong bao lâu, theo thời điểm commit hay thời điểm event hoàn thành?
- **Read-your-writes:** client vừa ghi xong có phải đọc lại được giá trị của chính mình ngay lập tức không?
- **Monotonic reads:** một client đã thấy v2 có được phép thấy lại v1 trong request sau không?
- **Consistency boundary:** kiểm tra tại Redis, DB primary, API response hay toàn bộ quy trình nghiệp vụ?
- **Failure policy:** khi không xác minh được độ mới, trả lỗi, đọc DB trực tiếp hay trả bản cũ có cảnh báo?

**Không tuyên bố cache-aside là linearizable** chỉ nhờ đặt `DEL` sau `COMMIT`. Redis có tính nguyên tử cho lệnh trên server, nhưng không cung cấp giao dịch nguyên tử xuyên DB và Redis theo mặc định.

## 6. Biện pháp nền tảng: cập nhật DB, commit, rồi invalidate

Một cách triển khai tối thiểu nhưng có kỷ luật:

1. Mỗi lần ghi, DB là nguồn sự thật và chịu trách nhiệm kiểm soát lost update.
2. Chỉ sau khi commit DB **thành công** mới phát lệnh invalidation.
3. Key Redis phải có TTL hợp lý để giới hạn tổn thất nếu một invalidation bị bỏ lỡ.
4. Lỗi invalidation phải được phát hiện, ghi metric và được xử lý/retry theo mức quan trọng của dữ liệu.
5. Đường đọc phải được thiết kế theo phiên bản hoặc dùng thêm kỹ thuật giảm race nếu yêu cầu độ mới cao.
6. Dùng cùng một quy tắc key cho read/write/invalidate, kể cả trong môi trường nhiều Java instance và Redis Cluster.

### 6.1. Tại sao sau commit mới xóa?

Giả sử cập nhật SQL rollback: nếu cache đã bị xóa trước đó, các reader bị ép đọc lại DB và có thể trả dữ liệu cũ hợp lệ; đây không nhất thiết sai về mặt giá trị nhưng gây tải không cần thiết. Nguy hiểm hơn, reader có thể nạp lại dữ liệu cũ trong lúc transaction ghi đang chạy, sau đó commit mới thành công mà không còn lần xóa nào phía sau.

Với điều kiện bình thường, invalidate sau commit giúp tránh thứ tự lỗi này. Song race ở mục 3 vẫn tồn tại, cần phân biệt **best effort cache-aside** với **cơ chế chống nạp giá trị cũ**.

### 6.2. Đặt callback sau commit trong Java/Spring

Đoạn code sau minh họa vị trí đặt invalidation; có chủ ý bỏ qua chi tiết repository, transaction manager và event publishing:

```java
@Service
class ProductService {
    private final ProductRepository repository;
    private final RedisCacheGateway cache;
    private final InvalidationFailureHandler failureHandler;

    @Transactional
    public void changePrice(long productId, long expectedVersion, BigDecimal newPrice) {
        int updated = repository.updatePriceIfVersionMatches(
            productId, expectedVersion, newPrice
        );
        if (updated != 1) {
            throw new ConcurrentModificationException("Product was updated");
        }

        String key = "product:" + productId;

        TransactionSynchronizationManager.registerSynchronization(
            new TransactionSynchronization() {
                @Override
                public void afterCommit() {
                    try {
                        cache.evict(key);
                    } catch (RuntimeException exception) {
                        // Ghi metric/alert; handler cần có retry bền vững nếu yêu cầu.
                        failureHandler.report(productId, exception);
                    }
                }
            }
        );
    }
}
```

Mô tả interface:

- `updatePriceIfVersionMatches` thực hiện optimistic locking tại DB, ví dụ `UPDATE products SET price=?, version=version+1 WHERE id=? AND version=?`. Nếu số hàng cập nhật bằng 0, transaction thất bại theo quy tắc nghiệp vụ.
- `afterCommit` chạy khi DB transaction đã commit, nên không xóa cache cho một update bị rollback.
- `failureHandler.report` phải là cơ chế thực tế có quan sát và xử lý lỗi; **ghi log rồi bỏ qua** không đủ nếu yêu cầu độ mới cao. Cần xem xét callback lỗi và kết quả response: commit DB thành công rồi báo 500 có thể khiến client retry một lệnh ghi gây tác dụng kép.
- Đây là cấu trúc minh họa, không tự động tạo reliable delivery. Nếu process chết sau commit nhưng trước callback hoặc handler thất bại, invalidation vẫn có thể bị mất.

**Lưu ý với Spring:** thứ tự thực tế của callback, nested transaction, `@TransactionalEventListener(phase = AFTER_COMMIT)` và `@Async` phụ thuộc cách triển khai. Cần integration test có database thật và transaction manager đúng; không suy ra transaction đã commit chỉ vì đã đi tới dòng cuối của method có `@Transactional`.

## 7. Những biện pháp giảm rủi ro và giới hạn của chúng

### 7.1. TTL và TTL jitter

**TTL:** giới hạn thời gian giữ cache, phù hợp dữ liệu cho phép stale giới hạn; nếu race tạo key cũ sau invalidation, TTL vẫn chỉ làm nó hết hạn sau một khoảng.

**TTL jitter:** thêm một lượng ngẫu nhiên nhỏ vào TTL của từng key nhằm tránh nhiều key hết hạn đồng thời và gây stampede. Ví dụ TTL mục tiêu 300 giây cộng ngẫu nhiên 0–30 giây tùy chính sách. Jitter **không** bảo đảm dữ liệu mới hơn và có thể tăng staleness tối đa nếu tăng TTL; đặt giới hạn theo SLO.

Không gắn TTL vô hạn lên key nhạy về độ mới nếu không có cơ chế invalidate/kiểm chứng đáng tin cậy.

### 7.2. Delayed double delete

Mẫu thường được nhắc tới:

```text
W: COMMIT UPDATE DB
W: DEL key
W: chờ một khoảng
W: DEL key lần hai
```

Lần xóa thứ hai có thể loại bỏ giá trị cũ do reader nạp vào Redis sau lần xóa đầu. Tuy nhiên:

- Không có một thời gian chờ cố định bảo đảm mọi reader hoàn thành: DB query, network và GC pause có thể dài bất thường.
- Nếu reader còn chậm hơn lần xóa thứ hai, nó vẫn nạp bản cũ sau đó.
- Một khoảng chờ dài làm gia tăng cache miss và chi phí điều phối; không nên block request HTTP chỉ để ngủ chờ.
- Hai lệnh `DEL` vẫn có thể thất bại; phải có retry hoặc nguồn sự kiện bền vững nếu yêu cầu.
- Hai writer và sự kiện trễ có thể gây thêm lần xóa không cần thiết.

Vì vậy delayed double delete là **biện pháp giảm xác suất** phù hợp một số workload, không phải chứng minh loại trừ hoàn toàn tranh chấp đọc–ghi.

### 7.3. Singleflight hoặc lock khi nạp cache

Một process Java có thể dùng singleflight để chỉ một thread tải DB cho cùng key khi cache miss. Với nhiều instance Java, lock cục bộ không điều phối được toàn bộ hệ thống; có thể cần Redis-based lease hoặc coordinator khác.

Những điểm phải xử lý:

- Lock chỉ quanh **reader populate** không tự ngăn writer cập nhật DB và invalidate ở giữa.
- Nếu muốn cả read và write đi qua cùng lock, phải giữ protocol nhất quán ở tất cả writer/reader; suy xét deadlock, timeout, lease hết hạn, crash và độ trễ.
- Khi lease hết hạn, holder cũ có thể vẫn đang làm việc; **fencing token** ở nơi ghi dữ liệu mới thực sự ngăn holder cũ ghi sau holder mới.
- Lock phân tán không biến SQL commit và Redis write thành một giao dịch nguyên tử.
- Lock hot key có thể gây hàng đợi, ảnh hưởng p99; dùng với mục tiêu và thời gian giới hạn rõ ràng.

Một số ứng dụng kết hợp **singleflight để giảm tải DB** với **version check để giữ tính đúng đắn**, thay vì kỳ vọng lock đơn độc giải quyết mọi vấn đề.

### 7.4. Stale-while-revalidate

Ứng dụng có thể tạm trả cache cũ rồi làm mới bất đồng bộ nhằm giảm p99 và bảo vệ DB khi cache miss nhiều. Mô hình này chủ động cho phép stale read nên phải gắn với staleness budget, dấu thời gian/phiên bản và khả năng hiển thị nguồn dữ liệu cũ. Không áp dụng trực tiếp cho các quyết định nghiệp vụ yêu cầu giá trị hiện hành.

## 8. Chống ghi cache ngược bằng version và “fence”

Khi nghiệp vụ yêu cầu ngăn dữ liệu DB phiên bản thấp hơn xuất hiện lại trong Redis sau khi writer đã phát tín hiệu cập nhật, có thể dùng **version fencing**.

Ý tưởng:

1. Mỗi hàng DB có một số `version` tăng đơn điệu, được tăng **trong giao dịch DB** khi update thành công.
2. Reader luôn đọc cả giá trị và version từ DB.
3. Sau commit, writer công bố version mới nhất đã biết cho Redis ở một **fence key**; đồng thời invalidate cache value trong một lệnh Lua nguyên tử.
4. Reader chỉ được nạp cache nếu version đọc từ DB **không nhỏ hơn fence**, và không nhỏ hơn version đã có trong cache.
5. Nếu nạp cache bị từ chối, reader không được tiếp tục coi payload cũ là dữ liệu mới; phải đọc lại nguồn được phép hoặc trả kết quả theo chính sách stale/failure rõ ràng.

Đặt hai key cùng hash tag để tương thích Redis Cluster:

| Khóa | Nội dung |
|---|---|
| `product:{42}:data` | Hash gồm `version` và `payload`; có TTL |
| `product:{42}:fence` | Version tối thiểu đã công bố, tăng đơn điệu |

Hai key cùng phần `{42}` nên có cùng Redis Cluster hash slot, cho phép Lua script truy cập đồng thời theo yêu cầu Redis Cluster.

### 8.1. Writer: commit DB và publish fence/invalidation

Sau khi DB commit `version=2`, writer thực hiện script (được ứng dụng nạp và chạy bằng `EVALSHA` hoặc `EVAL` theo chính sách):

```lua
-- KEYS[1] = product:{42}:data
-- KEYS[2] = product:{42}:fence
-- ARGV[1] = newCommittedVersion, ví dụ "2"
local newVersion = tonumber(ARGV[1])
local fence = tonumber(redis.call('GET', KEYS[2]) or '-1')

if newVersion > fence then
    redis.call('SET', KEYS[2], ARGV[1])
end

local cachedVersion = redis.call('HGET', KEYS[1], 'version')
if (not cachedVersion) or (tonumber(cachedVersion) <= newVersion) then
    redis.call('DEL', KEYS[1])
end

return 1
```

Ý nghĩa:

- Fence chỉ tăng, không giảm khi một thông báo invalidation cũ đến trễ.
- Chỉ xóa bản cache nếu nó không mới hơn version của event. Một event v2 đến trễ sẽ không xóa cache v3 đã được nạp.
- Hai thao tác trên Redis nằm trong **cùng một Lua script**, nên một loader không thể xen vào giữa việc tăng fence và xóa cache trên server.
- Script **không** khiến DB commit và cập nhật Redis thành một transaction nguyên tử; vẫn có khoảng thời gian từ DB commit cho tới lúc fence được công bố.

**Giả định về version:** ví dụ dùng số nguyên đủ nhỏ để biểu diễn chính xác bằng số Lua và version luôn tăng theo một khóa thực thể. Hệ thống thực tế cần xét giới hạn biểu diễn số nguyên, vòng đời của ID, version reset và cách so sánh version nếu dùng chuỗi/số lớn.

### 8.2. Reader: chỉ nạp phiên bản đã vượt qua fence

Reader miss, đọc DB (ưu tiên primary nếu cần độ mới), rồi nạp cache qua script:

```lua
-- KEYS[1] = product:{42}:data
-- KEYS[2] = product:{42}:fence
-- ARGV[1] = loadedDbVersion
-- ARGV[2] = serializedPayload
-- ARGV[3] = ttlMilliseconds
local loadedVersion = tonumber(ARGV[1])
local fence = tonumber(redis.call('GET', KEYS[2]) or '-1')

if loadedVersion < fence then
    return 0  -- Bản DB đọc được đã cũ hơn version được công bố.
end

local current = redis.call('HGET', KEYS[1], 'version')
if current and loadedVersion < tonumber(current) then
    return 0  -- Không đè phiên bản cache mới hơn.
end

redis.call('HSET', KEYS[1],
    'version', ARGV[1],
    'payload', ARGV[2])
redis.call('PEXPIRE', KEYS[1], tonumber(ARGV[3]))
return 1
```

Ứng dụng phải kiểm tra kết quả `0`, sau đó làm mới phiên DB hoặc xử lý theo chính sách lỗi; không trả bản v1 như thể đã xác minh là phiên mới.

**Giải lại race ở mục 3:**

| Bước | Tác nhân | Hệ quả |
|---|---|---|
| T1 | R đọc DB v1, chưa nạp Redis | Redis chưa có data |
| T2 | W commit DB v2 | DB là v2 |
| T3 | W chạy script publish fence v2 + DEL data | Redis biết không chấp nhận version dưới 2 |
| T4 | R gọi script nạp v1 | `1 < fence=2` nên bị từ chối |
| T5 | R đọc DB v2 và nạp qua script | Cache chứa v2 |

### 8.3. Điều version fencing **không bảo đảm**

Đây là điểm quyết định để không triển khai sai:

- Nếu DB đã commit v2 nhưng **event/invalidation v2 chưa tới Redis**, fence vẫn là 1. Reader đọc DB replica cũ có thể nạp v1 trong khoảng này. Có thể thu hẹp bằng outbox latency thấp, route DB primary và xác minh version; không thể suy ra **strong consistency** xuyên DB/Redis.
- Nếu writer chết sau commit trước khi phát fence, cần cơ chế **durable delivery** (ví dụ transactional outbox/CDC), nếu không stale cache có thể kéo dài đến hết TTL.
- Nếu fence key bị xóa hoặc hết TTL quá sớm, reader chậm có thể nạp dữ liệu cũ sau đó. Trong ví dụ, fence **không đặt TTL**. Điều này tiêu thụ bộ nhớ theo số thực thể và phải có chiến lược thu gom/generation có chứng minh an toàn theo vòng đời dữ liệu.
- Nếu Redis failover mất một phần write chưa replicate, fence có thể lùi; Redis replication thông thường bất đồng bộ. Cần tính Redis RPO, rehydrate từ DB/outbox và kiểm thử failover.
- Nếu ID bị xóa rồi tái sử dụng với version reset, fence cũ có thể ngăn nạp dữ liệu hợp lệ. Cần version monotonic qua vòng đời hoặc dùng generation/tombstone mới.
- Đoạn Lua chỉ là **mẫu nguyên lý**, phải review ACL, timeout, serialization, Lua numeric limit, Cluster key tags và khả năng retry trước production.

### 8.4. Khi nào version-check đơn giản là đủ?

Một số hệ thống chỉ lưu `version` cùng value, và khi `SET` dùng Lua so sánh version mới với bản hiện có. Điều đó ngăn **v1 đè v2 khi v2 đang tồn tại**. Nhưng nếu writer vừa `DEL` toàn bộ cache, Redis không còn bản v2 để so sánh; reader chậm vẫn có thể nạp v1. Vì vậy, **version nằm trong cache value thôi chưa giải quyết được race xóa-đến-trước, nạp-đến-sau**. Cần fence/tombstone độc lập hoặc một giao thức đồng bộ khác.

## 9. Transactional outbox và CDC: tránh mất invalidation sau DB commit

Nếu độ mới quan trọng hoặc ứng dụng có nhiều instance, một event invalidation bền vững thường đáng tin cậy hơn callback chỉ tồn tại trong RAM.

### 9.1. Transactional outbox

Trong **cùng một DB transaction**:

```sql
BEGIN;

UPDATE products
SET price = 120, version = version + 1
WHERE id = 42 AND version = 1;

-- Chỉ khi UPDATE thành công mới tạo event mang version mới.
INSERT INTO outbox_events (
    aggregate_type, aggregate_id, aggregate_version, event_type, payload
) VALUES (
    'product', '42', 2, 'ProductChanged', '{}'
);

COMMIT;
```

Ví dụ chỉ minh họa ý tưởng; production cần bảo đảm event version lấy từ kết quả update thật (không hardcode), tính đúng đắn của optimistic lock, uniqueness của event ID và rollback cả transaction nếu insert outbox thất bại.

Sau commit:

```text
DB transaction:
    UPDATE product + INSERT outbox event --> COMMIT
                                              |
                                              v
                            Outbox poller / CDC connector
                                              |
                                              v
                                    Durable message stream
                                              |
                                              v
                              Cache invalidation consumer
                              (idempotent, version-aware)
                                              |
                                              v
                                      Redis fence + DEL
```

Ưu điểm:

- Không mất vĩnh viễn sự kiện chỉ vì process API chết giữa DB commit và gọi Redis.
- Có thể retry khi Redis tạm unavailable, phát hiện backlog và đưa event lỗi vào cơ chế xử lý có giám sát.
- Event có `aggregate_id` và `aggregate_version` để chống ghi ngược khi message đến khác thứ tự.
- Có dấu vết tương đối rõ về thời điểm commit, phát sự kiện và thực thi invalidation.

Giới hạn:

- **Eventual consistency vẫn tồn tại** trong khoảng từ DB commit đến consumer xử lý.
- Delivery thường được thiết kế theo at-least-once, vì vậy consumer phải idempotent; không giả định exactly-once xuyên DB, queue và Redis.
- Cần theo dõi **outbox lag**, oldest pending event, retry age, DLQ và điều kiện “poison message”.
- Khi event đến sai thứ tự, dùng version fencing và tránh cập nhật payload bằng event cũ.
- Nếu DB replication/CDC có độ trễ, cache cũng chịu trễ tương ứng; phải đo và cảnh báo.

### 9.2. CDC thay cho outbox có được không?

Change Data Capture (CDC) đọc log thay đổi DB đã commit và phát event. Với cấu hình đúng, CDC có thể giảm yêu cầu code ứng dụng tự phát event, nhưng cần xử lý schema, snapshot ban đầu, replay, xóa/tạo lại bản ghi, offset và thứ tự sự kiện. Cần đánh giá mức bảo đảm của connector, cách tái xử lý khi consumer crash và giám sát lag tương tự outbox.

Nếu ứng dụng cần “ngay khi API cập nhật thành công, mọi read trên mọi instance nhất thiết thấy bản mới”, outbox/CDC bất đồng bộ không tự đáp ứng. Phải thay đổi luồng đọc để xác minh tại DB hoặc dùng cơ chế đồng bộ phù hợp với contract đó.

## 10. Viết đồng thời: xác lập version tại DB trước

Cache là bản sao, không nên quyết định thứ tự update của dữ liệu nghiệp vụ. Cách phổ biến cho optimistic concurrency:

```sql
UPDATE products
SET price = :new_price,
    version = version + 1
WHERE id = :id
  AND version = :expected_version;
```

Nếu 1 hàng được cập nhật, request thành công với version mới. Nếu 0 hàng, dữ liệu đã bị đổi hoặc không tồn tại; ứng dụng cần đọc lại/trả conflict tùy nghiệp vụ. Không được giả sử `version = expected + 1` nếu có trigger hoặc cơ chế khác thay đổi version, trừ khi schema và DB transaction bảo đảm.

Một API có thể yêu cầu header `If-Match`/ETag tương ứng version để tránh lost update. Tuy vậy, ETag được kiểm ở tầng HTTP chỉ hữu ích khi kết nối tới cùng quy tắc kiểm tra version ở DB.

Với ghi Redis cho cache, tránh “last SET wins” không kiểm soát: nếu hai reader đọc v2 và v3 nhưng reader v2 hoàn thành muộn, bản cũ không được đè v3. Lua CAS/version check trong Redis hữu ích, nhưng phải xét trường hợp invalidate xóa hết state như mục 8.

## 11. Redis transaction, Lua, WATCH, khóa phân tán giải quyết phần nào?

| Công cụ | Có thể làm | Không tự làm được |
|---|---|---|
| Redis `SET`/`DEL` | Mỗi command nguyên tử trên Redis server | Tạo thứ tự nguyên tử với transaction SQL |
| `MULTI/EXEC` | Thực thi nhóm lệnh Redis tuần tự như transaction trên Redis | Rollback transaction DB hoặc đồng bộ với SQL commit |
| `WATCH` | Optimistic CAS đối với key trong Redis trước `EXEC` | Biết chính xác DB đã commit version nào |
| Lua script | Kiểm tra version/fence và mutate nhiều Redis key nguyên tử trên một server/slot | Bảo đảm event từ DB đã được publish sau commit |
| Per-key lock | Giảm đồng thời và cache stampede nếu mọi bên tuân thủ | Ngăn stale writer sau khi lease hết hạn nếu không có fencing |
| `WAIT` | Chờ số replica Redis xác nhận đã nhận các write trước đó theo giới hạn/timeout | Biến Redis thành commit bền vững đồng bộ hay đồng bộ với SQL |
| TTL | Giới hạn tuổi key sau khi nạp | Cấm reader nạp bản cũ sau invalidation |
| Transactional outbox | Ghi intent/event cùng transaction DB để có đường retry bền vững | Loại bỏ hoàn toàn thời gian trễ giữa commit và consumer |

Trong Redis Cluster, Lua chỉ được thao tác các key phù hợp quy tắc hash slot. Khi thiết kế `data` và `fence`, dùng cùng hash tag là điều kiện cần; không dựa vào lệnh Lua nhiều key trên nhiều shard.

## 12. Đọc DB primary, replication và Redis Cluster

### 12.1. Nguồn dữ liệu đọc quyết định độ mới

Khi cache miss:

- Đọc DB primary có thể quan sát bản commit mới hơn read replica, nhưng vẫn chịu transaction isolation và thời điểm snapshot.
- Đọc DB replica có độ trễ có thể nạp lại phiên bản cũ dù cache vừa bị xóa.
- Nếu client vừa ghi rồi cần đọc giá trị của chính nó, có thể tạm bypass Redis và DB replica, đọc DB primary hoặc giữ version yêu cầu trong request/session.

Đừng xây logic rằng “GET Redis miss nghĩa là SELECT từ bất kỳ DB replica nào cũng đủ mới”.

### 12.2. Redis replication/failover có thể làm mất invalidation

Trong Redis Sentinel/Cluster, một lệnh `DEL` hoặc cập nhật fence vừa được primary xác nhận có thể chưa đến replica khi xảy ra failover. Sau chuyển vai trò, cache có thể tái xuất hiện bản cũ hoặc fence bị lùi. Hệ thống nhạy độ mới cần xem xét:

- Redis RPO và khả năng mất ghi trong failover.
- Cơ chế replay invalidation từ outbox/CDC, hoặc flush có chọn lọc theo generation sau sự cố.
- Kiểm thử client Java cập nhật primary/slot map và re-evaluate dữ liệu đã nạp.
- TTL và observability để phát hiện dữ liệu cũ kéo dài.

Chỉ “thêm replica” vào Redis không chứng minh invalidation đã bền vững. Khi có thêm cache cục bộ (như Caffeine) ở từng Java instance, invalidate Redis **chưa chắc** invalidate lớp cache trong JVM; phải liệt kê tất cả cache tier trong mô hình nhất quán.

## 13. Thiết kế key, TTL và null marker để có thể invalidate đúng

Một giao thức đúng vẫn thất bại nếu reader và writer dùng key khác nhau. Ví dụ:

```text
Reader key: product:42:en-US
Writer deletes: product:42
=> Cache product:42:en-US không bị vô hiệu hóa.
```

Kiểm tra:

1. Namespace có bao gồm tenant, locale, currency, schema version, filter hoặc quyền truy cập không?
2. Một entity thay đổi sẽ ảnh hưởng bao nhiêu key: detail, list, search, aggregate, ranking?
3. Thao tác ghi có biết được tập key phụ thuộc không, hay cần generation cho cả namespace?
4. TTL nào áp dụng với positive cache, negative cache và fence metadata?
5. Có key nào chứa dữ liệu người dùng bí mật không; Redis key name/log có bị lộ thông tin không?
6. Với Redis Cluster, các key cần script chung có hash tag để ở cùng slot không?

Nếu cập nhật giá sản phẩm, chỉ xóa `product:42` mà không vô hiệu hóa danh sách `category:8:top-products` có thể vẫn để giá cũ xuất hiện ở API listing. Đó là vấn đề **cache dependency graph**, không riêng race read–write.

## 14. Quan sát được race: đo phiên bản và stale window

Để điều tra, log có cấu trúc nên chứa:

- `traceId` / `requestId`, `entityId` hoặc giá trị đã được bảo vệ/ẩn danh.
- Thao tác `CACHE_GET` / `DB_READ` / `DB_COMMIT` / `INVALIDATE` / `CACHE_POPULATE`.
- Version DB đã đọc, version mới commit, version cache đã set hoặc bị từ chối.
- Timestamp theo clock hệ thống và duration; dùng monotonic timer cho thời lượng trong cùng process.
- Redis node/shard, cache hit/miss, timeout, retry, failover event.
- Outbox event ID/version, thời điểm commit/publish/consume, backlog age.

Không lưu toàn bộ payload, token, credential hay dữ liệu nhạy cảm trong log chỉ để debug race.

Metric tham khảo:

| Metric | Ý nghĩa |
|---|---|
| `cache_hit_ratio` | Tỷ lệ hit; giảm đột ngột có thể do TTL quá ngắn hoặc invalidation storm |
| `cache_fill_rejected_total` | Số loader bị từ chối vì version nhỏ hơn fence/cache |
| `cache_invalidation_failed_total` | Số lệnh invalidate lỗi, có thể tạo stale kéo dài |
| `cache_invalidation_lag_ms` | Độ trễ từ DB commit đến áp dụng invalidation |
| `outbox_oldest_pending_age_seconds` | Độ trễ event chưa xử lý lâu nhất |
| `cache_stale_read_total` | Số lần xác minh thấy cache version thấp hơn DB version |
| `db_read_qps_on_cache_miss` | Tải DB do miss và stampede |
| `redis_failover_recovery_seconds` | Thời gian khôi phục cache/invalidation sau failover |

Các metric là **tên gợi ý do ứng dụng tự instrument**, không phải các field mặc định của lệnh Redis `INFO`. Để đo stale read, cần mẫu đối chiếu với DB có kiểm soát; không thể biết chắc phiên bản cache cũ chỉ dựa trên tỷ lệ cache hit.

## 15. Kiểm thử đồng thời có thể lặp lại

Bài test ngẫu nhiên có thể chạy 100.000 lần mà không tái hiện race vì phụ thuộc lịch thread và mạng. Nên tạo **deterministic interleaving** bằng barrier/latch và fake cache/DB gateway trong integration test, sau đó có một vòng kiểm thử với Redis/DB thật.

### 15.1. Kịch bản tái hiện stale overwrite

Trình tự kiểm thử:

1. Set DB `product 42 = v1`, xóa Redis key.
2. Reader R chạy `GET Redis` → miss rồi `SELECT DB` → v1.
3. Tạm chặn R ngay **trước khi ghi Redis**.
4. Writer W update DB → commit v2, chạy invalidate Redis thành công.
5. Cho R tiếp tục nạp v1 vào Redis.
6. Một reader mới GET Redis; nếu logic cache-aside thuần túy, nhận v1 → test chứng minh race.
7. Chuyển sang loader có version fence và chạy lại. Lúc này R nạp v1 phải bị từ chối, sau đó đọc lại v2.

Ví dụ pseudocode dùng barrier:

```java
CountDownLatch dbReadDone = new CountDownLatch(1);
CountDownLatch continueCacheFill = new CountDownLatch(1);

// Reader R:
ProductDto old = repository.readFromPrimary(42L); // v1
dbReadDone.countDown();
continueCacheFill.await();
cache.populate("product:42", old); // Bản naive gây lỗi

// Coordinator:
dbReadDone.await();
writer.updateAndInvalidate(42L, price120); // COMMIT v2 + DEL
continueCacheFill.countDown();
```

Trong test thật, cần đưa barrier vào đúng nhánh **sau cache miss, sau DB read**, bảo đảm writer chờ commit và invalidation hoàn tất trước khi nhả reader. Đừng kiểm thử chỉ bằng `Thread.sleep()` vì lịch CPU có thể thay đổi.

### 15.2. Ma trận kiểm thử quan trọng

| ID | Điều kiện | Kỳ vọng với bản giải pháp được chọn |
|---|---|---|
| R1 | Reader miss, writer commit + invalidate, reader cũ nạp muộn | Bản cache cũ bị từ chối hoặc stale được giới hạn theo contract |
| R2 | Hai reader nạp v1/v2 ngược thứ tự | V1 không đè v2 nếu dùng version check |
| R3 | DB commit nhưng Redis unavailable | Có retry/outbox hoặc TTL giới hạn lỗi, metric/alert |
| R4 | Hai writer commit liên tiếp; event v2 đến sau v3 | Fence không giảm; event cũ không đưa payload cũ vào cache |
| R5 | DB read replica lag sau invalidate | Theo dõi stale/version và chiến lược read primary khi cần |
| R6 | Key expire đồng thời hàng trăm request | DB không bị stampede vượt capacity |
| R7 | Xóa entity, reader nạp negative cache, rồi entity được tạo lại | Marker không che bản mới ngoài ngân sách stale |
| R8 | Redis failover ngay sau `DEL`/fence | Có xử lý mất invalidation/fence, phù hợp RPO |
| R9 | Java instance A cache local, instance B update | Mọi cache tier được invalidate hoặc có TTL/quy tắc độ mới |
| R10 | Callback invalidation báo lỗi sau DB commit | API không gây retry update nguy hiểm; event vẫn được xử lý |

### 15.3. Đo stale window

Chọn một version hoặc sequence được ghi vào DB và được ứng dụng xác nhận. Với phép thử, ghi:

- `t_commit`: thời điểm DB xác nhận commit.
- `t_invalidate`: thời điểm Redis áp dụng invalidate/fence thành công.
- `t_last_stale_response`: thời điểm cuối cùng có response được xác minh mang version cũ (nếu có).

Một chỉ số minh họa là `max(0, t_last_stale_response - t_commit)`, nhưng cần định nghĩa rõ clock, điểm đo và cách đối chiếu. Trong hệ thống phân tán, đồng hồ giữa máy có thể lệch; dùng event trace có correlation và đo duration trong cùng process khi có thể. **Không đo RPO từ staleness budget**: đó là hai đại lượng khác nhau.

## 16. Quy trình quyết định giải pháp trong thực tế

| Câu hỏi | Nếu câu trả lời là… | Gợi ý hành động |
|---|---|---|
| Dữ liệu có thể tái tạo và stale vài phút? | Có | Cache-aside đơn giản, invalidate sau commit, TTL, metric |
| Mất invalidate gây ảnh hưởng lớn? | Có | Outbox/CDC, retry, lag alert và kiểm chứng xử lý bền vững |
| Reader cũ nạp lại sau invalidate là vấn đề? | Có | Version/fence, test deterministic interleaving |
| Mọi read sau write phải luôn mới? | Có | Bypass cache/DB replica cho đường đọc nhạy, kiểm tại DB hoặc thiết kế consistency mạnh hơn |
| Có nhiều Java instance hoặc local cache? | Có | Đồng bộ giao thức invalidation cho tất cả tầng, không dựa vào lock trong một JVM |
| Redis Cluster và nhiều key phụ thuộc? | Có | Kiểm tra hash slot, generation, fan-out invalidation và key naming |
| Nhiều writer tranh chấp cùng entity? | Có | Optimistic locking/DB transaction, version phát từ DB |
| Cần bảo vệ DB trước stampede? | Có | Singleflight/lock ngắn hạn, TTL jitter, backpressure và load test |

Một chiến lược triển khai theo mức độ:

1. **Định nghĩa yêu cầu:** dữ liệu nào là nguồn sự thật, staleness tối đa, read-your-writes, mức tổn hại khi stale.
2. **Chuẩn hóa thao tác:** update DB transaction, invalidate **sau commit**, TTL, metric, retry.
3. **Viết bài test interleaving:** tái hiện rõ race reader v1 / writer v2 / reader SET v1.
4. **Nâng mức bảo đảm khi cần:** version/fence hoặc đọc DB chính; dùng outbox/CDC cho invalidation bền vững.
5. **Diễn tập failure:** DB replica lag, Redis timeout/failover, outbox backlog, nhiều instance, hot key.
6. **Đo và quyết định GO/NO-GO:** bản triển khai đáp ứng đúng SLO/consistency contract, không chỉ “test chức năng pass”.

## 17. Ví dụ xuyên suốt: catalog-api với Redis và SQL

Giả sử `catalog-api` trên ba instance Java dùng PostgreSQL làm nguồn dữ liệu, Redis Cluster làm cache. Mỗi sản phẩm có `price`, `version`, TTL 5 phút và key:

```text
DB: products(id=42, price=100, version=1)
Redis value: product:{42}:data (hash version=1, payload=...)
Redis fence: product:{42}:fence (integer max committed version announced)
```

**Giai đoạn đầu:** nhóm chỉ dùng `GET → SELECT → SET EX` và `COMMIT → DEL`. Bài test 15.1 cho thấy race có thể đặt giá 100 vào Redis sau khi DB đã lưu 120.

**Bổ sung giao thức:** DB update với optimistic locking, transaction ghi outbox event `ProductChanged(id=42, version=2)`. Consumer chạy Lua publish fence và xóa bản cache có version ≤2. Reader nạp cache phải kèm DB version và kiểm tra với fence.

**Khi consumer chạy đúng hạn:** reader v1 hoàn thành muộn bị Lua từ chối, không nạp dữ liệu cũ vào Redis. Reader tiếp theo đọc DB primary và có thể nạp v2.

**Khi consumer tắc:** sau commit v2 nhưng fence vẫn ở v1, cache có thể trả giá 100. API đặt hàng vì vậy vẫn phải đọc DB trong transaction thanh toán để xác thực giá thật. Dashboard cảnh báo `outbox_oldest_pending_age_seconds` vượt ngưỡng; đội vận hành khôi phục consumer và kiểm tra backlog.

**Khi Redis Cluster failover:** một fence chưa được replicate có thể mất. Consumer có thể replay event từ outbox nếu quy trình được thiết kế, nhưng cần diễn tập; kết quả không tự cho phép tuyên bố strict consistency cho mọi request.

Trong hệ thống này, cache phục vụ **tốc độ hiển thị**, DB là nơi bảo vệ **quyết định giá và giao dịch**. Hai đường đi có hợp đồng nhất quán khác nhau dù cùng dùng một entity.

## 18. Lỗi thiết kế hay gặp

| Nhận định sai | Vì sao sai | Cách sửa |
|---|---|---|
| “DB update xong xóa cache là không còn race” | Reader có thể nạp bản cũ sau khi xóa | Test interleaving, version/fence nếu cần |
| “Xóa cache trước update nhanh hơn” | Reader miss có thể nạp bản cũ trước commit | Invalidate sau DB commit |
| “TTL 5 phút đảm bảo mọi read đều mới trong 5 phút” | TTL chỉ giới hạn thời gian key tồn tại sau SET | Định nghĩa stale budget và theo dõi |
| “Double delete luôn chắc chắn đúng” | Reader có thể chậm hơn cả lần DEL thứ hai | Chỉ xem là giảm xác suất, không bảo đảm tuyệt đối |
| “Lock Redis đảm bảo không bao giờ có dữ liệu cũ” | Lease hết hạn, client crash, bên không dùng lock | Fencing, timeout và contract rõ |
| “Cache value có version nên không cần fence” | Invalidate xóa mất version để so sánh | Dùng fence/tombstone hoặc giao thức khác |
| “Outbox loại bỏ mọi stale window” | Consumer xử lý bất đồng bộ sau commit | Giám sát lag, đọc DB cho đường quyết định nhạy |
| “Redis replica bảo đảm DEL không bao giờ mất” | Replication có thể bất đồng bộ | Đánh giá failover/RPO, replay/reconcile |
| “Cứ báo lỗi HTTP 500 là DB chưa commit” | Có thể commit rồi lỗi invalidate | Thiết kế idempotency và response phù hợp |
| “Đọc DB replica sau miss luôn đúng” | Replica lag có thể nạp version cũ | Route primary hoặc xác minh version |

## 19. Bài thực hành

### Bài A — Tái hiện race

Tạo một bảng product có `price` và `version`. Viết hai luồng dùng `CountDownLatch` để bảo đảm thứ tự: reader miss → DB read v1 → writer commit v2 → writer DEL → reader SET v1. Chụp kết quả Redis và DB, giải thích vì sao một `DEL` thành công vẫn chưa đủ.

### Bài B — Thêm optimistic version

Thay update SQL bằng điều kiện `WHERE version = expected`. Tạo hai writer cùng đọc version 1; chứng minh chỉ một update được chấp nhận trong protocol đã chọn. Sau đó kiểm tra rằng cơ chế này **không tự ngăn** reader v1 nạp Redis sau invalidation.

### Bài C — Lua version fence

Tạo `product:{42}:data` và `product:{42}:fence`. Chạy script writer với version 2, tiếp đó cố nạp bản DB version 1. Chứng minh script reader trả `0` và không có cache v1. Chạy lại với version 2 và kiểm tra TTL, Hash fields, cùng hash slot nếu dùng Cluster.

### Bài D — Mất invalidation

Giả lập Redis unavailable sau DB commit. So sánh ba thiết kế: callback chỉ log lỗi, retry trong RAM, và transactional outbox. Giải thích trường hợp nào có thể mất thông báo khi process chết và cách phát hiện một event bị kẹt.

### Bài E — Đặt consistency SLO

Với trang sản phẩm và quy trình thanh toán, xác định mức stale được chấp nhận, cách lấy giá chính xác khi checkout, metric cảnh báo invalidation lag và tiêu chí GO/NO-GO cho mỗi đường API.

**Câu hỏi tự đánh giá:**

1. Trong race reader miss → DB read v1 → writer commit v2 → DEL → reader SET v1, lệnh nào thực sự gây stale overwrite?
2. Vì sao `DEL` sau commit là quy tắc tốt nhưng chưa chứng minh dữ liệu trong cache luôn mới?
3. Tại sao callback Spring ở cuối method có `@Transactional` có thể chạy trước commit nếu đặt sai vị trí?
4. Khi nào version nằm ngay trong cache value đủ để chống ghi đè, và khi nào cần fence độc lập?
5. Outbox giải quyết lỗi nào, và tại sao outbox không xóa được mọi khoảng trễ sau commit?
6. Một Redis failover có thể tác động tới version fence như thế nào?
7. Những phép thử gì chứng minh cơ chế vẫn đúng khi DB replica lag và khi có nhiều Java instance?
8. Vì sao quyết định giá thanh toán cần kiểm tra DB dù giá hiển thị đã qua cache?

## 20. Tài liệu tham khảo để kiểm chứng khi triển khai

Đối chiếu theo phiên bản Redis, database và Java framework đang sử dụng:

- [Redis Caching](https://redis.io/docs/latest/develop/use-cases/caching/) — các mô hình sử dụng Redis như cache và những đánh đổi vận hành.
- [Redis Transactions](https://redis.io/docs/latest/develop/using-commands/transactions/) — `MULTI/EXEC`, `WATCH` và ranh giới nguyên tử trong Redis.
- [Redis Lua Scripting](https://redis.io/docs/latest/develop/programmability/eval-intro/) — thực thi script, tính nguyên tử và các điều kiện cần lưu ý.
- [Redis Key Expiration](https://redis.io/docs/latest/commands/expire/) — TTL và semantics hết hạn key.
- [Redis Replication](https://redis.io/docs/latest/operate/oss_and_stack/management/replication/) — replication bất đồng bộ và tác động tới dữ liệu khi failover.
- [Redis Cluster Specification](https://redis.io/docs/latest/operate/oss_and_stack/reference/cluster-spec/) — hash slot, hash tag và tính chất Cluster.
- [Spring Framework TransactionSynchronization](https://docs.spring.io/spring-framework/reference/data-access/transaction/event.html) — callback theo phase commit của transaction.

**Đầu ra mong đợi của bài học:** người học chứng minh được bằng một lịch xen kẽ cụ thể rằng cache-aside có thể nạp lại dữ liệu cũ; chỉ ra thời điểm DB commit, xóa cache, nạp Redis; chọn cơ chế phù hợp với ngân sách stale; viết test tái hiện và quan sát lỗi; và hiểu rõ rằng mọi kỹ thuật giảm race đều phải được đánh giá ở ranh giới DB–Redis–ứng dụng.

