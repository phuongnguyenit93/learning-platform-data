# So sánh thứ tự ghi nguồn và ghi cache

## 1. Vì sao thứ tự ghi quyết định tính đúng đắn?

Trong chương **Chiến lược ghi** của module **DATA_CACHING**, câu hỏi quan trọng không chỉ là *đọc cache trước hay đọc database trước*, mà còn là: **khi dữ liệu thay đổi, hệ thống cập nhật nguồn chân lý và cache theo thứ tự nào, và điều gì xảy ra nếu một bước thất bại?**

Giả sử giá sản phẩm `P123` đang là **100.000 VND** trong database và Redis. Người quản trị sửa thành **120.000 VND**. Có hai hướng trực giác:

1. **Ghi database trước:** xác nhận giá mới trong nguồn chân lý, rồi xóa hoặc thay entry cache.
2. **Ghi cache trước:** đưa giá mới vào cache, rồi mới cập nhật database.

Nếu không có một giao dịch nguyên tử bao trùm cả hai hệ thống, hai thao tác không thể được coi là “cùng thành công hoặc cùng thất bại” chỉ vì chúng nằm trong cùng một method Java. Mỗi thứ tự sẽ có một **cửa sổ sai lệch** khác nhau.

Mục tiêu của bài:

- Phân biệt **ghi nguồn trước**, **ghi cache trước**, **cache-aside invalidation**, **write-through**, **write-around** và **write-behind**.
- Dựng timeline thể hiện rõ **commit**, thời điểm cache hiển thị dữ liệu, lỗi giữa các bước và race giữa reader/writer.
- Chọn **evict** hay **put/update** sau khi nguồn thay đổi, đồng thời hiểu giới hạn của TTL, version và event.
- Áp dụng vào **Caffeine**, **Redis**, **Spring Cache** trong hệ thống một hoặc nhiều instance.
- Đề xuất kiểm thử lỗi, số liệu **latency, QPS nguồn, stale read, retry, backlog và dung lượng** để xác thực chiến lược.

Mục tiêu xuyên suốt của DATA_CACHING là giảm độ trễ và tải nguồn dữ liệu nhưng vẫn kiểm soát **tính đúng đắn, độ mới và dung lượng**. Một chiến lược ghi tốt phải nói được **thời điểm nào dữ liệu được xem là đã lưu thành công**, chứ không chỉ nói “cache sẽ đồng bộ sau”.

## 2. Thống nhất thuật ngữ và hợp đồng ghi

### 2.1. Nguồn chân lý, cache và kết quả trả cho người gọi

Trong các ví dụ chính của bài:

- **Database** là *nguồn chân lý* (*source of truth*): giao dịch đã commit ở database là dữ liệu có hiệu lực.
- **Cache** là bản sao có thể bị xóa, hết hạn hoặc nạp lại từ nguồn; có thể là Caffeine local hoặc Redis dùng chung.
- **Writer** nhận lệnh cập nhật; **reader** phục vụ các lần đọc, thường thử cache trước.
- **ACK/thành công** là lúc API thông báo thao tác đã hoàn tất. Phải xác định ACK nói về **DB commit**, **cache đã được cập nhật** hay chỉ **ghi đã được nhận vào hàng đợi**.
- **Stale read** là lần đọc trả một snapshot cũ hơn phiên bản cần thấy theo hợp đồng nghiệp vụ.
- **Evict/invalidate** là xóa hoặc làm mất hiệu lực bản sao; **put/update** là ghi một giá trị mới vào cache.

Không mặc định mọi ứng dụng đều dùng database làm nguồn chân lý. Trong kiến trúc write-behind, một log/hàng đợi có tính bền vững có thể là điểm chấp nhận ghi, còn database là một materialized view được cập nhật sau. Khi đó phải **định nghĩa lại hợp đồng và khả năng khôi phục**; các kết luận về “DB commit là thành công” sẽ không còn áp dụng nguyên xi.

### 2.2. Những tính chất thường bị gộp nhầm

| Tính chất | Câu hỏi cần trả lời | Điều nó không tự bảo đảm |
| --- | --- | --- |
| **Durability** | Sau khi ACK, dữ liệu có sống sót qua crash không? | Không tự bảo đảm cache đang mới |
| **Atomicity** | Những thao tác nào commit hoặc rollback cùng nhau? | Transaction DB không tự bao gồm Redis/Caffeine |
| **Consistency/freshness** | Reader sau update được phép thấy phiên bản nào? | TTL ngắn không tạo strong consistency |
| **Ordering** | Hai writer cập nhật cùng key có thể ghi đè ngược phiên bản không? | Network hoàn thành theo thứ tự không cố định |
| **Availability** | Cache/DB lỗi có thể tiếp tục phục vụ không? | Fallback có thể tăng tải nguồn hoặc trả stale |
| **Performance** | Write latency, read latency, DB QPS cải thiện thế nào? | Hit ratio cao không chứng minh tính đúng |

Một hệ thống có thể **write durable vào DB** nhưng cache tạm thời stale; hoặc cache trả giá mới trước khi DB commit rồi buộc phải rollback. Do đó phải xác định **mức nhất quán tối thiểu** của từng nghiệp vụ trước khi chọn thứ tự.

## 3. Bản đồ các chiến lược ghi

~~~mermaid
flowchart TD
    W["Yêu cầu cập nhật"] --> C{"Nơi nào được xác nhận<br/>là điểm lưu bền vững?"}
    C -->|"Database là nguồn chân lý"| D{"Cập nhật cache<br/>theo cách nào?"}
    D -->|"Xóa entry"| A["DB commit → cache evict<br/>Cache-aside / write-around"]
    D -->|"Thay snapshot"| B["DB commit → cache put<br/>Write-through-like update"]
    C -->|"Cache/log bền vững nhận ghi"| E["Nhận ghi → flush DB bất đồng bộ<br/>Write-behind"]
    C -->|"Muốn cache trước DB"| F["Cache put → DB commit<br/>Có rủi ro lộ dữ liệu chưa commit"]
~~~

**Lưu ý về tên gọi:** *write-through* thường được định nghĩa là ghi **thông qua lớp cache** và đồng bộ cập nhật backing store trước khi báo thành công. Thứ tự thao tác nội bộ có thể do provider quyết định; không nên suy ra rằng bất kỳ đoạn code nào “DB rồi cache” đều tự động là write-through. *Write-around* ghi vào nguồn và không đưa giá trị mới vào cache ngay, thường kết hợp evict entry cũ. *Write-behind/write-back* trì hoãn cập nhật nguồn để tối ưu đường ghi, chỉ an toàn theo hợp đồng durability được thiết kế riêng.

| Chiến lược | Đường ghi điển hình | ACK dự kiến | Ưu điểm | Rủi ro chính |
| --- | --- | --- | --- | --- |
| **DB-first + evict** | DB commit → cache invalidate | Sau commit; tùy hợp đồng có chờ evict không | Đơn giản, không cần dựng snapshot mới ngay; dễ lazy load | Cache stale trước evict; miss cũ có thể tái điền sau evict; evict thất bại |
| **DB-first + put** | DB commit → tạo snapshot mới → cache put | Sau commit; có thể chờ put | Giảm miss sau update, phù hợp dữ liệu nóng | Cache put có thể thất bại hoặc ghi lùi phiên bản |
| **Cache-first + DB** | Cache put → DB commit | Nếu ACK sau DB commit vẫn có cửa sổ cache bẩn trước commit | Reader có thể thấy giá mới sớm | DB rollback khiến cache chứa giá chưa được chấp nhận |
| **Write-through** | Lời gọi ghi qua cache/store adapter, cập nhật backing store đồng bộ | Sau khi hợp đồng ghi đồng bộ thành công | Tập trung logic đọc/ghi, có thể tối ưu cache hit | Partial failure và giới hạn giao dịch liên hệ thống vẫn tồn tại |
| **Write-around** | DB commit → invalidate/bỏ qua cache | Theo DB commit và yêu cầu invalidate | Tránh cache dữ liệu ít khi đọc sau ghi | Read đầu sau ghi bị miss; invalidation cần đúng |
| **Write-behind** | Cache/hàng đợi nhận ghi → flush nguồn sau | Có thể ACK trước DB commit | Write latency thấp, gộp/batch write | Mất ghi nếu buffer không bền; sai thứ tự, backlog, crash và replay |

## 4. Ghi nguồn trước, xóa cache sau: lựa chọn phổ biến cho cache-aside

### 4.1. Trình tự cơ bản

~~~mermaid
sequenceDiagram
    participant W as Write API
    participant D as Database
    participant C as Cache
    participant R as Reader
    W->>D: UPDATE product price
    D-->>W: COMMIT thành công
    Note over D,C: Có cửa sổ cache vẫn giữ giá cũ
    R->>C: GET product
    C-->>R: Giá cũ nếu chưa evict
    W->>C: EVICT product key
    C-->>W: Xác nhận evict
    R->>C: GET product
    C-->>R: Miss
    R->>D: Load snapshot đã commit
    D-->>R: Giá mới
    R->>C: Put snapshot mới
~~~

DB commit là điểm quan trọng: **chỉ sau khi commit thành công** mới được coi cập nhật nghiệp vụ là đã lưu. Cache evict thông báo rằng bản sao cũ không còn đáng tin. Request đến giữa commit và evict vẫn có thể đọc giá cũ; khoảng này phụ thuộc tốc độ invalidation và chính sách đọc.

### 4.2. Các thời điểm lỗi

| Điểm lỗi | Trạng thái DB | Trạng thái cache | Cách xử lý |
| --- | --- | --- | --- |
| DB không commit | Giá cũ | Thường giá cũ | Không evict do *cập nhật thành công*; trả lỗi, retry transaction theo nghiệp vụ |
| DB commit, tiến trình crash trước evict | Giá mới | Có thể vẫn giá cũ | Event/outbox bền vững hoặc TTL giới hạn stale; cần nhận diện gap |
| DB commit, lệnh evict timeout | Giá mới | Không biết key đã xóa hay chưa | Evict idempotent, retry có giới hạn, quan sát lỗi; đừng giả định timeout = không thực thi |
| DB commit, evict thành công | Giá mới | Miss cho đến lần nạp tiếp | Reader sẽ load mới nếu không bị race khác |
| Evict xong, nhiều reader miss cùng lúc | Giá mới | Nhiều loader đồng thời | Single-flight, giới hạn concurrency, stampede protection |

Nếu API trả HTTP 200 ngay sau DB commit, cache có thể stale trong một khoảng. Nếu API chờ xác nhận evict rồi mới trả, thời gian ghi tăng và vẫn **không loại hết race** do reader miss đã bắt đầu trước khi commit. Không quảng bá “read-after-write nhất quán tuyệt đối” chỉ vì đặt evict trước khi ACK.

### 4.3. Vì sao evict thường dễ kiểm soát hơn cập nhật value?

Khi một row được sửa, các cache khác nhau có thể lưu:

- Bản chi tiết sản phẩm.
- Danh sách sản phẩm theo nhiều bộ lọc.
- Giá khuyến mãi theo tenant, phân hạng người mua và locale.
- Thống kê tổng hợp, kết quả tìm kiếm hoặc thông tin nhóm.

Để **put/update mọi cache**, phải tính lại mọi dạng snapshot, có thể rất tốn kém và khó biết đủ các key bị ảnh hưởng. Evict đúng tập key, sau đó lazy load khi có request, thường dễ hơn. Tuy nhiên, nếu key dạng danh sách/tổng hợp không được invalidation, chỉ evict chi tiết sản phẩm vẫn để lại dữ liệu stale ở nơi khác.

## 5. Ghi nguồn trước, put cache sau: lợi ích và rủi ro ghi lùi phiên bản

Trình tự:

~~~text
1. Validate và ghi database trong transaction.
2. Chờ DB commit thành công.
3. Tạo snapshot đã commit.
4. PUT/SET cache theo key chuẩn với TTL.
5. Trả kết quả theo hợp đồng API.
~~~

Ưu điểm: các request đọc sau khi put thành công có thể hit ngay, giảm lượt đọc lại DB. Phù hợp với **một số key nóng có kết quả rõ ràng**, ví dụ dữ liệu cấu hình nhỏ hoặc product snapshot mà writer đã có đủ dữ liệu mới.

Rủi ro lớn là **hai writer hoàn thành cache put khác thứ tự commit**:

~~~mermaid
sequenceDiagram
    participant A as Writer A
    participant B as Writer B
    participant D as Database
    participant C as Cache
    A->>D: Commit revision 11
    B->>D: Commit revision 12
    B->>C: SET value(rev=12)
    C-->>B: OK
    A->>C: SET value(rev=11) đến muộn
    C-->>A: OK
    Note over C: Cache bị lùi về rev=11
~~~

DB đang ở revision 12 nhưng cache trở lại revision 11. **Ghi database trước không tự bảo đảm cache put được áp dụng theo thứ tự commit.**

Cách giảm rủi ro:

1. **Mang revision/version từ nguồn chân lý** trong snapshot.
2. Khi ghi cache, chỉ thay nếu incoming revision mới hơn (hoặc bằng theo hợp đồng) bằng **thao tác so sánh nguyên tử tại tầng cache**, hoặc dùng cache key có phiên bản và con trỏ phiên bản được quản lý an toàn.
3. Nếu không thể bảo đảm thứ tự, cân nhắc **evict** thay cho put khi ghi và nạp lại theo yêu cầu.
4. Hạn chế cache put từ DTO mới được sửa nhưng **chưa được DB xác nhận**; DB có thể tự sinh giá trị, trigger, revision hoặc quy tắc làm tròn khiến DTO khác trạng thái đã commit.

Trong Redis, việc chạy `GET` rồi `SET` riêng rẽ để kiểm tra revision **không nguyên tử** khi có nhiều writer; cần cơ chế như script có điều kiện trên Redis hoặc transaction optimistic phù hợp. Không suy ra một Lua script chạy nguyên tử trên Redis sẽ đồng thời commit cùng database.

## 6. Ghi cache trước, nguồn sau: cửa sổ dữ liệu chưa commit

Trình tự đơn giản:

~~~mermaid
sequenceDiagram
    participant W as Writer
    participant C as Cache
    participant R as Reader
    participant D as Database
    W->>C: SET price=120000
    C-->>W: OK
    R->>C: GET price
    C-->>R: 120000 (chưa commit)
    W->>D: UPDATE price=120000
    D-->>W: ROLLBACK / lỗi
    Note over C,D: DB vẫn 100000; cache đã lộ 120000
~~~

Nguy cơ:

- Reader quan sát giá **chưa được giao dịch xác nhận**.
- Ghi DB thất bại nhưng cache đã đổi, khiến kết quả khác nguồn chân lý.
- “Xóa cache để rollback” sau khi DB lỗi không thể thu hồi giá đã trả cho các reader trước đó.
- Nếu request khác đọc DB giá cũ rồi put lại cache trong lúc writer chưa commit, hai giá trị có thể thay phiên xuất hiện.
- Cache outage trước ghi có thể khiến một thao tác DB vốn có thể hoàn tất bị từ chối nếu không có fallback rõ ràng.

**Với dữ liệu phải dựa vào DB đã commit**, không chọn cache-first trực tiếp chỉ để giảm write latency. Một số kiến trúc chấp nhận write-behind, nhưng cần một **hệ thống nhận ghi bền vững, xử lý replay và thứ tự**; đó là hợp đồng khác, không tương đương một lệnh Redis SET rồi hy vọng DB update sẽ thành công.

### Khi nào “cache trước” có thể được xem xét?

Trong hệ thống thu thập event, telemetry hoặc clickstream, dữ liệu có thể được nhận vào một **durable append-only log/queue**, trả ACK khi log xác nhận và ghi sang storage phục vụ phân tích bất đồng bộ. Khi đó nguồn đáng tin để khôi phục là log, không phải một cache có thể evict. Phải có:

- Durability và chính sách replica/ack phù hợp.
- Idempotency khi retry và replay; định nghĩa thứ tự theo entity/key.
- Giới hạn backlog, dead-letter/recovery, giám sát lag.
- Quản lý trường hợp reader cần thấy dữ liệu ngay hay chấp nhận eventual consistency.
- Quy trình phục hồi khi consumer/DB lỗi dài ngày.

Không nhầm cấu hình `SET EX 120` trên Redis cache bình thường với một durable write log có bảo đảm không mất dữ liệu.

## 7. Đặt write-through, write-around và write-behind vào đúng ngữ cảnh

### 7.1. Write-through

Write-through là mô hình mà ứng dụng ghi **qua một thành phần cache/adapter**, và adapter đồng bộ ghi backing store theo hợp đồng trước khi hoàn tất request. Mục tiêu là gom quy tắc lưu vào một nơi, ví dụ loader/writer hoặc persistence adapter.

~~~text
Application --> Write-through adapter --> Backing store
                    |
                    +---- Cache update/invalidate theo chính sách
~~~

Điều phải xác minh từ **implementation cụ thể**:

1. Adapter ghi database trước hay cache trước?
2. ACK được trả ở thời điểm nào?
3. Nếu ghi được một nơi, lỗi ở nơi kia thì retry/rollback thế nào?
4. Có hỗ trợ giao dịch nguyên tử đa tài nguyên không, hay chỉ là chuỗi thao tác?
5. Có giải quyết được reader-writer race và version ordering không?

Write-through giúp đóng gói logic nhưng **không tự tạo atomic transaction xuyên qua database và Redis**. Ví dụ Spring Cache `@CachePut` chỉ bảo đảm framework yêu cầu cập nhật cache dựa trên kết quả method, không tự cung cấp một write-through store với durability và atomicity toàn cục.

### 7.2. Write-around

Write-around đi qua backing store và **không cache ngay giá trị vừa ghi**. Nếu entry cũ đã có, cần invalidation theo hợp đồng. Khi request tiếp theo cần đọc, cache miss sẽ nạp.

Hợp lý với dữ liệu **ghi nhiều nhưng đọc lại ít**, tránh lấp cache bằng key chưa chắc được dùng. Rủi ro là read đầu tiên sau update chịu miss, và invalidation không đầy đủ khiến stale.

### 7.3. Write-behind / write-back

Write-behind ghi vào buffer/cache hoặc log trước, rồi flush xuống nguồn sau, có thể batch/gộp nhiều lần cập nhật. Ưu điểm là giảm write latency và giảm số lượt ghi nguồn. Đổi lại, hệ thống phải quản lý:

- **Durable queue/log** trước ACK, nếu yêu cầu không mất dữ liệu.
- **Mức trễ flush** và giới hạn backlog theo SLO.
- **Order per key**, chống update cũ ghi sau update mới.
- **Idempotency** để retry không nhân đôi giao dịch.
- **Backpressure** khi nguồn chậm; không để bộ nhớ queue vô hạn.
- **Crash recovery** và theo dõi chênh lệch giữa buffer và nguồn.

Các cập nhật nghiệp vụ có tính bất biến chặt như chuyển tiền, trừ tồn kho hoặc cấp quyền không nên chuyển thành write-behind chỉ vì muốn giảm latency; phải chứng minh được tính đúng đắn của kiến trúc dữ liệu.

## 8. Bốn race quan trọng giữa reader và writer

### 8.1. Race A: evict xong, một reader cũ điền lại cache

Đây là bẫy của mô hình “DB commit rồi evict” khi reader dùng cache-aside:

~~~mermaid
sequenceDiagram
    participant R as Reader
    participant C as Cache
    participant D as Database
    participant W as Writer
    R->>C: GET key, miss
    R->>D: SELECT trước commit → rev 10
    W->>D: UPDATE + commit rev 11
    W->>C: DEL key
    C-->>W: OK
    D-->>R: Snapshot rev 10
    R->>C: SET key=rev10 (đến sau DEL)
    Note over C: Bản cũ quay lại cache
~~~

Điều này có thể xảy ra **dù đã evict sau commit**. Giải pháp tùy mức nhất quán:

- Dùng revision/version trong cache value và **kiểm tra nguyên tử** khi publish để bản cũ không thay bản mới; nếu key bị xóa hoàn toàn, chỉ so version với một entry không tồn tại vẫn **chưa đủ** để biết revision DB mới, cần epoch/token/điều kiện bổ sung.
- Dùng key chứa version nguồn mà reader lấy từ một con trỏ phiên bản đáng tin; đảm bảo không truy cập lại namespace cũ ngoài phạm vi cho phép.
- Lưu generation/invalidation token độc lập để loader xác minh trước/sau khi đọc và trước khi put, với cơ chế phát hiện thay đổi phù hợp.
- Khi đòi **read-after-write mạnh**, có thể cần đọc nguồn chân lý tại điểm quan trọng hoặc dùng cơ chế transaction/coordination chặt hơn cache-aside.
- Dùng TTL ngắn để **giới hạn** thời gian stale nếu nghiệp vụ cho phép; TTL không loại trừ race.

### 8.2. Race B: writer cũ put sau writer mới

Writer A commit revision 11 rồi bị chậm trước cache put; B commit revision 12 và put xong; A hoàn tất put 11 sau. Đây là **ghi lùi phiên bản**; dùng conditional write hoặc evict có kiểm soát. `SET` thông thường không quan tâm số revision; lệnh đến sau thắng, bất kể transaction DB đến trước.

### 8.3. Race C: evict nhầm dữ liệu của transaction chưa commit

Giả sử method ứng dụng gọi `@CacheEvict` trước khi transaction commit. Một reader miss và nạp giá cũ trong lúc DB chưa commit, rồi writer commit xong nhưng không có lần evict khác. Cache giữ giá cũ cho tới TTL.

Điểm mấu chốt là **không xóa quá sớm mà tưởng như đã xóa sau commit**. Cần kiểm tra transaction boundary thật, thứ tự advisor/proxy, và sự kiện sau commit thay vì chỉ nhìn thứ tự các dòng trong method.

### 8.4. Race D: invalidation không đến tất cả các tầng

Hệ thống có:

~~~text
L1: Caffeine tại mỗi API instance
L2: Redis dùng chung
DB: nguồn chân lý
~~~

Writer evict Redis, nhưng một instance Caffeine vẫn giữ bản cũ. Request vào instance đó **hit L1 và không hỏi Redis**. Redis `DEL` không tự gửi tín hiệu đồng bộ tới mọi JVM. Nếu cần phản ánh cập nhật nhanh trên nhiều node, phải thiết kế invalidation cho cả các L1 (event, versioned key, TTL ngắn hoặc cơ chế khác), và xét đến event trễ/mất.

## 9. Spring Boot: đặt invalidation sau commit

Ví dụ dưới đây minh họa cách tránh evict một entry **trước khi DB commit**. Các type repository/entity và hàm tạo key được giả định là đã có trong ứng dụng.

~~~java
record ProductChanged(String tenantId, String productId) {}

@Service
class ProductWriteService {
    private final ProductRepository repository;
    private final ApplicationEventPublisher publisher;

    ProductWriteService(
        ProductRepository repository,
        ApplicationEventPublisher publisher
    ) {
        this.repository = repository;
        this.publisher = publisher;
    }

    @Transactional
    public void changePrice(
        String tenantId, String productId, BigDecimal newPrice
    ) {
        ProductEntity p = repository
            .findByTenantAndId(tenantId, productId)
            .orElseThrow();
        p.changePrice(newPrice);

        // Tạo sự kiện trong transaction;
        // listener bên dưới chỉ xử lý nếu transaction commit.
        publisher.publishEvent(new ProductChanged(tenantId, productId));
    }
}

@Component
class ProductCacheInvalidator {
    private final CacheManager cacheManager;

    ProductCacheInvalidator(CacheManager cacheManager) {
        this.cacheManager = cacheManager;
    }

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void invalidate(ProductChanged change) {
        Cache cache = cacheManager.getCache("productSnapshots");
        if (cache != null) {
            cache.evict(
                "v3:tenant:" + change.tenantId()
                + ":product:" + change.productId()
            );
        }
    }
}
~~~

Đây là đoạn code minh họa cho Spring Framework với transaction management, caching và JPA/repository đã cấu hình; các import được lược bỏ. Nó giả định việc ghi entity được transaction quản lý và commit ở ranh giới `@Transactional` thông qua Spring proxy. Phải đảm bảo cùng quy tắc tạo key được dùng ở `@Cacheable` và invalidator, và key đã chuẩn hóa đầy đủ.

**Ý nghĩa chính xác:**

- `@TransactionalEventListener(AFTER_COMMIT)` chỉ xử lý trong transaction đã commit (với cấu hình mặc định, nếu không có transaction thì listener không tự chạy).
- Lệnh `evict` xảy ra **sau DB commit** trong đường xử lý sự kiện bình thường.
- Nếu JVM crash sau commit trước evict, hoặc listener lỗi, lần invalidation có thể **mất**. Event trong tiến trình **không phải durable queue**.
- Listener này chỉ evict cache nhìn thấy qua `CacheManager` của **instance hiện tại**. Nếu provider là Caffeine local, nó không xóa cache của instance khác; nếu Redis, nó xóa entry Redis theo key tương ứng nhưng không xóa các L1 Caffeine còn lại.
- Đường đọc song song vẫn có thể gây **stale refill** như đã nêu. Mẫu này cải thiện thứ tự nhưng không biến hệ thành strongly consistent.

### Tại sao phải thận trọng với `@CacheEvict` và `@Transactional` trên cùng method?

~~~java
@Transactional
@CacheEvict(cacheNames = "productSnapshots", key = "#productId")
public void changePrice(String productId, BigDecimal price) {
    repository.updatePrice(productId, price);
}
~~~

Đoạn code trông như “ghi DB rồi xóa cache”, nhưng thứ tự interceptor transaction/cache và thời điểm commit thực sự có thể không giống thứ tự dòng code. Đừng giả định annotation đặt trên method tự động bảo đảm evict sau commit. Cần **xác minh thứ tự advisor trong ứng dụng thực tế**, hoặc dùng một cơ chế after-commit rõ ràng. Ngoài ra, key ví dụ chỉ có `productId` có thể sai nếu dữ liệu phân biệt tenant/locale.

### Khi cần bảo đảm invalidation không bị mất

Một phương án phổ biến là **transactional outbox**:

1. Trong **cùng DB transaction**, cập nhật product và insert event outbox có event ID, entity ID, revision, loại thay đổi.
2. Sau commit, worker hoặc CDC đọc outbox và gửi sự kiện invalidation ra hệ thống phân phối.
3. Consumer xử lý idempotent, có retry/backoff và theo dõi dead-letter/backlog; mỗi consumer evict các tầng cache mà nó quản lý.
4. Đánh dấu/purge outbox sau khi đã xử lý theo chính sách delivery, tránh mất sự kiện khi crash.

Outbox giúp giải quyết **khoảng mất sự kiện giữa DB commit và publish**, nhưng sự kiện thường có thể lặp hoặc đến trễ; phải xử lý idempotency và ordering. Nó vẫn không tự chứng minh khả năng đọc nhất quán tuyệt đối ngay sau commit, nhất là khi mạng phân tán và cache L1 còn stale.

## 10. So sánh Caffeine, Redis và Spring Cache trên đường ghi

| Chủ đề | Caffeine (local JVM) | Redis (shared/network) | Spring Cache |
| --- | --- | --- | --- |
| Phạm vi cập nhật | Chỉ cache instance hiện tại | Nhiều app truy cập cùng deployment/key | Provider quyết định phạm vi |
| `put` | Thay reference/value trong JVM; rất nhanh | Ghi bytes/value qua network; serialization cần định nghĩa | `Cache.put` ủy quyền cho provider |
| `evict` | Xóa entry local | `DEL`/cơ chế xóa entry Redis | `@CacheEvict`/`Cache.evict` ủy quyền cho provider |
| Atomicity | Thao tác entry tùy API có bảo đảm trong một JVM | Lệnh đơn có tính nguyên tử trên Redis; script có thể phối hợp nhiều key trên cùng phạm vi Redis hỗ trợ | Không thêm DB transaction đa tài nguyên |
| Failure | Crash JVM mất bản local | Timeout, network partition, failover, partial visibility | Phụ thuộc provider và error handler |
| Đồng bộ đa node | Không tự có | Shared state nhưng client L1 vẫn riêng | Không tự tạo cơ chế fanout L1 |
| Giữ dữ liệu cũ | TTL/eviction riêng từng instance | TTL và maxmemory eviction của Redis | Phải cấu hình đúng cache/TTL |
| Đo lường | Hit/miss/eviction per instance | Redis metrics, mạng, memory/eviction | Instrument phương thức và provider |

### Một cache hai tầng cần hai luồng riêng

**Đường đọc:** `Caffeine L1 → Redis L2 → Database` khi miss, điền ngược lại theo chính sách TTL.

**Đường ghi:** `DB commit → invalidation Redis và các Caffeine L1 liên quan` (hoặc publish version mới). Xóa Redis mà không xử lý L1 có thể để request tiếp tục đọc stale từ L1.

Ngoài ra, nếu L1 TTL 15 giây và L2 TTL 120 giây, việc L1 nạp giá trị Redis gần lúc L2 hết hạn có thể kéo dài thời gian phục vụ một snapshot đã cũ. Muốn giới hạn độ mới tuyệt đối, cân nhắc absolute expiration/revision được mang qua các tầng, thay vì cấp lại TTL đầy đủ một cách máy móc.

### Đừng coi transaction trong Redis là transaction với DB

`MULTI/EXEC`, Lua script hoặc các API optimistic transaction của Redis có thể hữu ích để cập nhật **trạng thái nằm trong Redis** theo một quy tắc nhất định. Chúng không tự gắn vào commit của PostgreSQL/MySQL. Một transaction DB rollback không tự rollback `SET` đã thành công trong Redis. Để cập nhật hai nơi có mức nhất quán cao, cần kiến trúc phối hợp rõ ràng hoặc tránh phụ thuộc vào việc hai bản sao cùng commit.

## 11. Chọn chiến lược theo loại dữ liệu và mức nhất quán

| Nhóm dữ liệu | Chiến lược gợi ý | Điều bắt buộc kiểm soát |
| --- | --- | --- |
| Catalog sản phẩm, danh mục đọc nhiều | DB-first + evict; key nóng có thể refresh/put sau commit | Cache key theo tenant/locale, stale refill, event tới các L1 |
| Cấu hình ứng dụng có revision | DB/store-first + publish snapshot version mới | Thứ tự version, rollout đa node, fallback nếu nhận event chậm |
| Giá bán cá nhân hóa | DB-first + invalidate các biến thể, hoặc đọc nguồn ở điểm quyết định | Phân quyền, giá theo khách hàng, không lộ shared cache |
| Giỏ hàng không phải nguồn giao dịch cuối cùng | Có thể cache với độ mới cho phép, cơ chế write-through phù hợp | Session, durability và mất dữ liệu khi cache lỗi |
| Clickstream, telemetry | Durable log + asynchronous persistence có kiểm soát | ACK semantics, backlog, replay, idempotency |
| Tồn kho thực tế, số dư, chuyển tiền | Transaction nguồn chân lý; cache chỉ hiển thị nếu được phép | Không quyết định trừ tồn hoặc chuyển tiền bằng snapshot stale |
| Kết quả thống kê tốn chi phí | DB/event-first rồi evict/refresh theo revision | Cache nhiều key phụ thuộc, độ trễ tính lại, stale budget |

**Điểm quyết định:** nghiệp vụ cho phép reader thấy dữ liệu cũ trong bao lâu? Nếu **không được phép** tại điểm thực hiện giao dịch, cache-aside bất đồng bộ có thể không phù hợp. Có thể vẫn dùng cache cho màn hình hiển thị, nhưng validation ở điểm commit phải dựa trên cơ chế giao dịch của nguồn chân lý.

## 12. Bảng thất bại: cùng key, hai thứ tự ghi

Giả sử trạng thái ban đầu DB = 10, cache = 10. Writer muốn cập nhật thành 11.

| Sự kiện | DB-first → evict | Cache-first → DB |
| --- | --- | --- |
| Ghi bước đầu thành công | DB = 11; cache có thể = 10 | Cache = 11; DB = 10 |
| Reader tới giữa hai bước | Có thể nhận **10** (stale) | Có thể nhận **11 chưa commit** |
| Bước sau thất bại | DB = 11; cache stale cho tới khôi phục/TTL | Cache = 11 nhưng DB = 10, cần bù trừ và vẫn đã lộ dữ liệu |
| Crash sau bước đầu | Mất invalidation nếu không có event bền vững | Cache có thể chứa ghi chưa được lưu bền; khả năng phục hồi tùy kiến trúc |
| Writer khác ghi cùng key | Rủi ro stale refill, event đảo thứ tự | Rủi ro dirty write, lost update và ghi đảo thứ tự |
| Đường khôi phục | Retry evict; event/outbox; version; TTL giới hạn | Rollback/compensation không thu hồi dữ liệu đã đọc; cần durable write protocol nếu hợp lệ |

Bảng này không thể thay thế yêu cầu transaction của nghiệp vụ. Nó minh họa rằng hai thứ tự có **hai kiểu sai lệch rất khác nhau**. Nếu DB là nguồn chân lý, để người dùng tạm đọc giá cũ trong stale budget thường dễ kiểm soát hơn để cache công bố một giá mới chưa được DB commit; nhưng ngay cả DB-first vẫn cần xử lý race và failure.

## 13. Thiết kế dữ liệu, key, TTL, eviction và stampede liên quan thế nào?

### 13.1. Cache key phải mang đúng phạm vi

Ví dụ:

~~~text
product-snapshot:v3:tenant:42:locale:vi-VN:id:P123
~~~

Nếu giá phụ thuộc thêm currency, phân hạng khách hàng hoặc vai trò, key phải bao gồm yếu tố hiệu lực đó hoặc phải có cơ chế phân vùng/invalidation tương đương. Writer phải biết **những key nào** bị ảnh hưởng bởi thay đổi để evict đúng; việc evict `product:P123` là vô ích nếu đường đọc dùng tên key khác.

Trong Spring Cache, `@Cacheable` và `@CacheEvict` phải dùng **cùng quy tắc key**. Xây một `KeyGenerator` dùng chung hoặc một hàm chuẩn hóa key để tránh lệch do thứ tự tham số, kiểu dữ liệu và giá trị mặc định.

### 13.2. Snapshot bất biến giảm lỗi trên đường ghi

Caffeine thường giữ reference tới object Java. Nếu writer thay đổi trực tiếp DTO mutable đã lưu trong L1, reader có thể nhìn thấy trạng thái sửa dở, kể cả khi không có `put`. Nên:

- Cache **immutable snapshot**; xây bản mới từ dữ liệu đã commit.
- Thay thế nguyên snapshot hoặc evict entry, không sửa tại chỗ nhiều trường.
- Không cache trực tiếp entity JPA đang được quản lý hoặc object có list/map mutable được chia sẻ.
- Với Redis, serialization thường tách object heap khỏi bytes đã lưu, nhưng không thay thế hợp đồng schema, TTL hay invalidation.

### 13.3. TTL là giới hạn cuối cùng, không phải quy trình cập nhật

Sau DB commit mà invalidation bị mất, TTL có thể khiến entry hết hạn về sau. Tuy nhiên **không có bảo đảm giá trị hết hạn chính xác** khi có nhiều tầng và re-populate, trừ khi đã định nghĩa thời điểm hết hạn tuyệt đối và kiểm soát đường nạp. TTL quá ngắn làm tăng miss và QPS nguồn; TTL quá dài làm kéo dài stale.

**Eviction** do dung lượng khác với **expiration** theo TTL; key nóng vẫn có thể bị evict trước hạn. Khi nhiều key bị invalidation cùng lúc, cần chuẩn bị cho **cache stampede**: hợp nhất miss cùng key, bounded concurrency, TTL jitter theo khả năng chấp nhận stale, timeout và backpressure.

### 13.4. Idempotency cho retry

Nếu lệnh evict timeout, có thể retry `DEL` cùng key vì xóa nhiều lần thường không làm sai trạng thái cuối của một entry. Nhưng nếu trong lúc retry có **bản mới** được nạp, lệnh evict muộn có thể xóa cả bản mới, làm tăng miss; điều này không làm DB sai nhưng gây tải nguồn. Nếu thao tác là **put**, retry một snapshot revision cũ có thể ghi đè revision mới; cần version checking hoặc ràng buộc ordering.

Đối với lệnh ghi DB, retry cũng phải theo ngữ nghĩa nghiệp vụ: `setPrice(120000)` khác với `incrementBalance(20000)`; phép cộng lặp có thể nhân đôi tác dụng nếu thiếu idempotency key và transaction constraint.

## 14. Thiết kế kiểm thử fault injection và kiểm chứng thứ tự

Không chỉ unit test rằng lệnh `cache.evict` đã được gọi. Phải kiểm tra **những gì reader thực sự thấy** khi network delay, transaction rollback và nhiều writer chạy đồng thời.

### 14.1. Các bài kiểm tra tối thiểu

| Test | Bố trí | Kỳ vọng cần xác minh |
| --- | --- | --- |
| DB rollback | Ép transaction lỗi sau khi sửa entity | Cache không được công bố giá chưa commit; không có ACK thành công |
| Crash sau commit | Commit xong nhưng không thực thi evict | Outbox/retry hoặc giới hạn stale theo hợp đồng |
| Evict timeout | Cắt kết nối Redis sau DB commit | Trạng thái ACK rõ ràng; không im lặng coi cache luôn mới |
| Stale refill | Reader load rev10 trước commit, put sau evict rev11 | Phát hiện rev10 quay lại; áp dụng phiên bản/điều kiện phù hợp |
| Hai writer ngược thứ tự | Commit A rev11, B rev12, trì hoãn cache put A | Cache không được tụt về rev11 nếu hợp đồng yêu cầu monotonic version |
| Caffeine nhiều node | Evict Redis và một L1, giữ L1 node còn lại | Nhận diện stale L1; cơ chế fanout hoặc TTL đạt yêu cầu |
| Redis down | GET/SET/DEL timeout | Fallback/timeout không gây DB overload; write path phù hợp |
| Mass invalidation | Evict nhiều key nóng cùng lúc | Single-flight, QPS budget, p99 và stampede kiểm soát được |
| Rolling deployment | Hai phiên bản key/value schema cùng phục vụ | Không dùng nhầm value cũ; có chiến lược version/cleanup |
| Write-behind backlog | Giả lập consumer dừng và replay | Không mất ghi đã ACK, không nhân đôi, thứ tự per-key đúng |

### 14.2. Pseudocode kiểm thử race stale refill

~~~java
// Đây là phác thảo orchestration bằng latch/fake dependencies.
// Không phải mã JUnit hoàn chỉnh có thể chạy độc lập.
CountDownLatch readerLoadedOld = new CountDownLatch(1);
CountDownLatch allowReaderPut = new CountDownLatch(1);

// Reader: cache miss, đọc snapshot rev 10.
ProductSnapshot old = db.readBeforeCommit();
readerLoadedOld.countDown();
allowReaderPut.await();
cache.put(key, old);

// Test thread khác: đợi reader đã đọc giá cũ.
readerLoadedOld.await();
db.commitRevision11();
cache.evict(key);
allowReaderPut.countDown(); // Cho reader ghi rev 10 sau evict.

// Assert theo hợp đồng: rev 10 không còn được phục vụ
// nếu nghiệp vụ đòi monotonic/read-after-write.
~~~

Nếu dùng cache-aside thuần túy, test cuối **có thể thất bại**, và đó là kết quả quan trọng: nó cho thấy cơ chế hiện tại không bảo đảm hợp đồng nhất quán mạnh. Đừng “sửa test” bằng cách thêm sleep ngẫu nhiên; hãy thêm revision/token hoặc thay đổi hợp đồng đọc.

### 14.3. Metrics bắt buộc theo dõi

| Metric | Giúp trả lời câu hỏi |
| --- | --- |
| Write latency p50/p95/p99, chia DB commit và cache step | Thứ tự ghi nào làm chậm API? |
| Cache invalidation success/failure/lag | Bao lâu sau commit bản sao cũ bị vô hiệu? |
| Stale read rate và age/revision lag | Reader đang thấy bản cũ ở tỷ lệ/mức trễ nào? |
| Cache hit/miss theo L1/L2 | Thay đổi đường ghi có tạo cache miss/tải Redis mới? |
| Database QPS, CPU, lock wait, error rate | Mass evict hoặc fallback gây dồn tải nguồn không? |
| Cache write error, timeout, retry, out-of-order/version reject | Có lệnh cập nhật cache muộn/không thành công? |
| Outbox backlog, retry count, event age, dead-letter | Invalidation có thể bị trì hoãn hay mất không? |
| Caffeine heap/GC, Redis memory/eviction, key count | Thao tác ghi có khiến cache bị lấp hoặc eviction liên tục? |
| Write-behind flush lag, duplicate/replay, durability alert | Ghi được ACK có thật sự bền vững và theo thứ tự? |

Nếu một chiến lược DB-first + evict tăng DB QPS từ 2.000 lên 8.000 sau đợt update hàng loạt, dù correctness tốt hơn, hệ vẫn có thể quá tải. Cần xem thêm batch invalidation, giới hạn nạp lại, prewarm có kiểm soát và tối ưu cách nhóm key phụ thuộc, đồng thời giữ đúng độ mới nghiệp vụ.

## 15. Ba tình huống chọn chiến lược

### Tình huống A: sản phẩm cập nhật giá không thường xuyên, đọc liên tục

**Bối cảnh:** giá sản phẩm ở database là nguồn chân lý, API đọc rất nhiều qua Redis và Caffeine; chấp nhận độ trễ hiển thị ngắn nhưng đơn đặt hàng phải kiểm tra giá hiệu lực.

**Phương án khởi đầu:** DB commit → ghi outbox invalidation → consumer evict Redis/L1 liên quan; các reader lazy load snapshot bất biến. Với một số key cực nóng, có thể chủ động refresh sau commit nhưng phải dùng revision để tránh put ngược thứ tự.

**Kiểm chứng:** thời gian stale p95, invalidation lag, Redis/Caffeine hit, DB QPS khi nhiều giá đổi và tính đúng đắn tại bước chốt đơn.

### Tình huống B: bảng cấu hình thay đổi một lần mỗi ngày

**Bối cảnh:** tập khóa nhỏ, tất cả instance cần phiên bản cấu hình giống nhau để xử lý yêu cầu. Việc đưa từng field mutable vào cache local dễ dẫn đến trạng thái nửa cũ nửa mới.

**Phương án:** lưu cấu hình phiên bản mới ở nguồn, validate đầy đủ, rồi publish **immutable snapshot** có revision. Mỗi instance thay snapshot theo version tăng dần; nếu không nhận được revision mới, dùng cơ chế kiểm tra/health phù hợp. Với điểm yêu cầu nhất quán mạnh, xem xét readiness gate hoặc đọc nguồn phiên bản đúng.

**Kiểm chứng:** tỷ lệ instance đã nạp revision mới, độ trễ rollout, lỗi event, việc đảo thứ tự revision và thời gian xử lý request.

### Tình huống C: ghi sự kiện với lưu lượng rất cao

**Bối cảnh:** hàng trăm nghìn click/event trong mỗi phút; có thể trì hoãn vài giây việc xuất dữ liệu sang analytic database, nhưng không được mất event đã ACK.

**Phương án:** nhận event qua durable log có phân vùng theo key, ACK sau khi log đáp ứng durability policy, consumer ghi batch về nguồn phân tích bằng thao tác idempotent. Cache chỉ phục vụ bảng tổng hợp đọc, invalidation/refresh theo phiên bản dữ liệu tổng hợp.

**Kiểm chứng:** log append latency, backlog/consumer lag, số event duplicate/replay, thời gian flush, dữ liệu mất sau crash và latency truy vấn tổng hợp. Đây là kiến trúc có pipeline ghi bền vững; đừng thay thế nó bằng một cache volatile không kiểm soát.

## 16. Bài thực hành: tự chọn thứ tự ghi cho dịch vụ sản phẩm

Một hệ thống Spring Boot có 8 API instance, mỗi instance dùng Caffeine L1 TTL 20 giây; các instance cùng dùng Redis L2 TTL 180 giây. Database PostgreSQL là nguồn chân lý. Endpoint:

~~~http
GET /products/{id}
PATCH /products/{id}/price
POST /orders
~~~

Giả sử người quản trị cập nhật giá sản phẩm `P123` từ 100.000 lên 120.000, lượng đọc 5.000 RPS cho nhóm sản phẩm nóng, và hai người quản trị có thể đồng thời sửa giá.

### Yêu cầu

1. **Vẽ ba sequence diagram:** DB → evict; DB → put; cache → DB. Đánh dấu thời điểm DB commit, ACK, reader có thể thấy giá cũ/mới và cửa sổ lỗi.
2. **Chọn chiến lược** cho endpoint đổi giá. Giải thích tại sao lựa chọn đó đáp ứng mức stale cho phép; ghi rõ khi nào gọi invalidation và các cache key nào phụ thuộc giá.
3. **Thiết kế invalidation nhiều tầng:** Redis và Caffeine của 8 instance, cách nhận event, retry, xử lý event trễ/mất và TTL fallback.
4. **Xử lý race:** reader đọc rev10 trước commit rồi put sau evict rev11; writer A put rev11 đến sau writer B put rev12.
5. **Phân biệt hiển thị và giao dịch:** trang chi tiết có thể thấy giá chậm theo hợp đồng; `POST /orders` cần kiểm tra giá, tồn kho và điều kiện thanh toán với nguồn chân lý theo quy tắc giao dịch.
6. **Thiết kế kiểm thử lỗi:** tắt Redis, rollback DB, crash sau commit, đảo thứ tự event và load 100 request đồng thời sau mass invalidation.
7. **Định nghĩa tiêu chí vận hành:** write p95, stale-read budget, invalidation lag, hit ratio L1/L2, QPS DB, version mismatch, Redis eviction và memory.

### Gợi ý giải pháp

Nếu ưu tiên tính đúng của database, lựa chọn xuất phát hợp lý là **commit DB trước, invalidation sau commit**. Với nhiều instance, cần sự kiện đáng tin cậy và xử lý local cache; với dữ liệu quan trọng hơn, bổ sung cơ chế kiểm tra revision hoặc đọc trực tiếp nguồn tại điểm giao dịch. Dùng `@TransactionalEventListener` có thể cải thiện thứ tự trong một instance, còn **outbox** cần thiết khi không thể chấp nhận mất invalidation do crash sau commit. Không nên trả giá mới từ cache trước khi DB công nhận nó.

### Câu hỏi tự kiểm tra

1. Ghi DB trước và evict sau có bảo đảm không reader nào còn nhìn thấy giá cũ sau commit không? Tại sao?
2. Ghi Redis trước DB khiến người dùng thấy dữ liệu nào nếu DB rollback?
3. Vì sao hai lệnh `SET` cùng key từ hai writer có thể khiến cache lùi revision, dù cả hai đã commit DB thành công?
4. `@CachePut` của Spring Cache có đồng nghĩa write-through nguyên tử giữa PostgreSQL và Redis không?
5. Khi Redis đã được xóa nhưng một Caffeine L1 vẫn hit, reader có kiểm tra DB không?
6. Vì sao một transaction outbox giảm nguy cơ mất sự kiện nhưng vẫn phải xử lý event lặp, trễ và đảo thứ tự?
7. Nếu business cho phép stale trong 30 giây, cần đo những chỉ số nào để biết chính sách TTL/invalidation thực tế có đáp ứng?

**Tiêu chí hoàn thành:** bạn có thể chỉ ra **đúng điểm commit và điểm công bố cache** trên từng timeline, dự đoán trạng thái nếu lỗi giữa hai bước, nhận diện reader-writer race, thiết kế invalidation/version theo mức nhất quán mong muốn và chứng minh hiệu quả bằng latency, tải nguồn và tỷ lệ stale. Đó là nền tảng để xây dựng chiến lược ghi đáng tin cậy với **Caffeine, Redis và Spring Cache** trong module **DATA_CACHING**.
