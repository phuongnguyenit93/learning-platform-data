# Read-through, write-through và write-behind với Redis

## 1. Vấn đề thiết kế: đọc và ghi qua cache bằng cách nào?

Trong hệ thống dùng Redis, câu hỏi không chỉ là **có nên đặt dữ liệu trong cache hay không**. Điều cần quyết định là **ai nạp dữ liệu khi cache miss, ai ghi vào cơ sở dữ liệu gốc, khi nào một lệnh ghi được xem là thành công và sai lệch tạm thời giữa cache với nguồn dữ liệu được xử lý ra sao**.

Ba mô hình thường gặp là:

- **Read-through:** ứng dụng đọc qua một lớp cache; khi miss, chính lớp đó nạp dữ liệu từ nguồn gốc, trả kết quả và lưu vào cache.
- **Write-through:** thao tác ghi đi qua lớp cache/điều phối ghi, chỉ được xác nhận hoàn tất theo chính sách đã định khi dữ liệu được ghi tới kho lưu trữ gốc và trạng thái cache liên quan được cập nhật hoặc vô hiệu hóa.
- **Write-behind (write-back):** thao tác ghi được tiếp nhận và phản ánh ngay ở cache hoặc bộ đệm ghi; việc ghi xuống kho lưu trữ gốc được thực hiện bất đồng bộ sau đó.

Redis hỗ trợ lưu dữ liệu nhanh bằng String, Hash, Set, Sorted Set và Streams, cùng TTL, giao dịch và lưu bền RDB/AOF. Tuy nhiên, **Redis thông thường không tự biết cách truy vấn hoặc cập nhật một cơ sở dữ liệu nghiệp vụ bên ngoài** khi có cache miss hay cache write. Để có read-through, write-through hoặc write-behind, cần một lớp ứng dụng, thư viện, dịch vụ cache hoặc worker thực hiện giao thức đó.

Trong bài này, giả sử có ứng dụng Java bán hàng, Redis là lớp truy cập nhanh, còn cơ sở dữ liệu quan hệ (gọi chung là **DB gốc**) lưu các bản ghi sản phẩm và đơn hàng. Nếu chọn Redis làm nguồn dữ liệu chính, các yêu cầu bảo toàn và luồng ghi sẽ khác; cần làm rõ vai trò trước khi triển khai.

### Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt read-through với cache-aside, write-through với ghi trực tiếp vào DB, và write-behind với hàng đợi ghi.
2. Thiết kế luồng đọc/ghi, TTL, cách đặt key và chiến lược nhất quán cho từng mô hình.
3. Nhận diện các cửa sổ lỗi: cập nhật DB thành công nhưng cache thất bại, ghi bị đảo thứ tự, mất hàng đợi trước khi flush, cache bị eviction.
4. Áp dụng Redis Strings/Hashes/Streams, Java client, replication và persistence đúng vai trò.
5. Đặt tiêu chí chọn mô hình, quan sát vận hành và kiểm thử lỗi có thể tái hiện.

## 2. Nền tảng: nguồn chân lý và các trạng thái cache

Giả sử DB có bản ghi sản phẩm:

| Trường | Giá trị ví dụ |
|---|---|
| product_id | 42 |
| price | 120000 |
| available | true |
| version | 17 |

Ứng dụng có thể lưu snapshot này trong Redis ở dạng String chứa JSON hoặc Hash chứa các field. Key ví dụ: **catalog:product:42:v1**. Phiên bản **v1** trong tên key là phiên bản *schema cache*, còn field **version=17** là phiên bản *dữ liệu nghiệp vụ*. Hai khái niệm không nên trộn lẫn.

Các khái niệm cơ bản:

| Thuật ngữ | Ý nghĩa |
|---|---|
| **Cache hit** | Key hợp lệ hiện diện trong Redis, ứng dụng đọc mà không phải truy vấn DB gốc |
| **Cache miss** | Key vắng mặt, hết TTL hoặc bị coi là không hợp lệ; cần lấy dữ liệu từ nguồn |
| **TTL** | Thời gian một entry được phép tồn tại trong cache; hết TTL thường dẫn đến miss |
| **Invalidation** | Xóa hoặc đánh dấu entry cũ để lần đọc sau tải lại |
| **Dirty entry** | Dữ liệu đã được chấp nhận trong cache nhưng chưa ghi thành công tới DB gốc, thường có ở write-behind |
| **Staleness** | Cache trả giá trị cũ hơn trạng thái đã được chấp nhận ở nguồn được coi là có thẩm quyền |
| **Write acknowledgement** | Thời điểm hệ thống báo cho client rằng một thao tác ghi thành công |
| **RPO** | Mức mất dữ liệu tối đa có thể chấp nhận khi sự cố xảy ra |
| **Read-after-write** | Sau khi ghi thành công, client đọc lại thấy cập nhật vừa thực hiện theo phạm vi cam kết |

Những từ này quyết định hợp đồng đúng/sai của hệ thống. Không thể đánh giá một thiết kế chỉ bằng cache hit rate hay độ trễ trung bình nếu chưa xác định **khi nào dữ liệu được xem là đã lưu thành công**.

## 3. Bảng so sánh ba mô hình

| Tiêu chí | Read-through | Write-through | Write-behind |
|---|---|---|---|
| Luồng chính | Đọc; miss thì truy vấn DB và điền cache | Ghi đồng bộ tới DB gốc rồi cập nhật hoặc vô hiệu hóa cache | Chấp nhận ghi nhanh, ghi DB gốc bất đồng bộ |
| Thời gian trả kết quả đọc | Hit nhanh; miss cần trả chi phí truy vấn DB | Phụ thuộc chiến lược đọc đi kèm | Có thể rất nhanh khi đọc trạng thái mới trong cache |
| Thời gian trả kết quả ghi | Không quy định trực tiếp | Thường bao gồm thời gian DB và xử lý cache | Có thể thấp hơn độ trễ ghi DB |
| Tình trạng DB khi báo ghi thành công | Do đường ghi khác quyết định | Theo hợp đồng, DB đã commit; thao tác cache cũng được xử lý theo chính sách | DB có thể chưa nhận hoặc chưa commit bản ghi |
| Rủi ro chủ yếu | Stampede, nạp dữ liệu cũ trong race, TTL không phù hợp | Partial failure giữa DB và Redis, ghi cache sai thứ tự | Mất ghi chưa flush, backlog, replay trùng, đảo thứ tự |
| Phù hợp | Dữ liệu đọc nhiều, có DB gốc và có thể tải lại | Dữ liệu cần DB gốc cập nhật trước khi xác nhận | Ghi lớn, có thể trì hoãn đồng bộ DB và chấp nhận độ phức tạp |
| Đòi hỏi cơ chế bổ sung | Loader, single-flight, negative caching | Idempotency, phiên bản, retry/repair và invalidation | Hàng đợi bền vững, idempotent consumer, backpressure, theo dõi lag |

**Read-through chủ yếu mô tả đường đọc; write-through và write-behind mô tả đường ghi.** Một hệ thống có thể kết hợp read-through với write-through, hoặc read-through với write-behind nếu xử lý đúng trạng thái dirty.

Đừng nhầm **write-around** với các mô hình trên: write-around ghi DB mà bỏ qua cache, sau đó cache chỉ được điền khi có lượt đọc; đây là lựa chọn bổ sung hữu ích khi nhiều dữ liệu chỉ được ghi một lần và ít đọc lại.

## 4. Read-through: lớp cache tự xử lý cache miss

### 4.1. Luồng hoạt động

~~~mermaid
sequenceDiagram
    participant A as Ứng dụng Java
    participant C as Lớp cache/loader
    participant R as Redis
    participant D as DB gốc
    A->>C: getProduct(42)
    C->>R: GET catalog:product:42:v1
    alt Cache hit
        R-->>C: Dữ liệu hợp lệ
        C-->>A: Product
    else Cache miss
        R-->>C: nil
        C->>D: SELECT product WHERE id = 42
        D-->>C: Product version 17
        C->>R: SET key value EX ttl
        C-->>A: Product
    end
~~~

Ứng dụng gọi một API đọc thống nhất. Lớp cache loader quản lý cả việc kiểm tra Redis và nạp DB khi miss. Trong mô hình **cache-aside**, chính mã nghiệp vụ hoặc service quyết định GET, truy vấn DB và SET. Hai thiết kế có thể thực thi các lệnh Redis tương tự nhưng khác nhau ở **vị trí sở hữu logic miss và tính minh bạch của API**.

Ví dụ dùng Java giả mã:

~~~java
// Pseudocode: cacheStore và productRepository là các adapter do ứng dụng cài đặt.
Product readThrough(long productId) {
    String key = "catalog:product:" + productId + ":v1";

    CacheEntry cached = cacheStore.get(key);
    if (cached.isValue()) {
        return cached.product();
    }
    if (cached.isNotFoundMarker()) {
        return null;
    }

    // Nên có single-flight/giới hạn đồng thời nếu key hot.
    Product fromDb = productRepository.findById(productId);
    if (fromDb == null) {
        cacheStore.putNotFound(key, Duration.ofSeconds(15));
        return null;
    }

    Duration ttl = chooseTtlWithJitter(Duration.ofMinutes(5));
    cacheStore.putProduct(key, fromDb, ttl);
    return fromDb;
}
~~~

Đây là **sơ đồ cài đặt**, không phải mã bảo đảm mạnh về nhất quán: giữa truy vấn DB và lệnh SET có thể xảy ra cập nhật dữ liệu đồng thời. Cần bổ sung quy tắc xử lý race theo yêu cầu của từng ứng dụng.

### 4.2. Ưu điểm và chi phí

Ưu điểm:

- Dữ liệu chỉ được cache khi có nhu cầu đọc; key ít dùng không bắt buộc được nạp sẵn.
- Bên gọi có một hợp đồng đọc thống nhất, giảm việc mỗi service tự cài GET/miss/SET.
- Với key hot, hit rate tăng và tải đọc DB giảm sau giai đoạn làm ấm cache.
- Có thể triển khai một chính sách TTL, negative caching và quan sát chung.

Chi phí:

- Cache miss vẫn chịu độ trễ truy vấn DB cộng với xử lý điền cache.
- Redis chậm hoặc lỗi có thể khiến đường đọc chậm hơn nếu code không có timeout và fallback.
- Entry hết hạn hàng loạt có thể gây **cache stampede**, nhiều request cùng truy vấn DB cho một key.
- TTL càng dài càng tiết kiệm DB nhưng nguy cơ trả dữ liệu cũ càng cao nếu không có invalidation chủ động.

### 4.3. Phòng tránh stampede và cache penetration

Giả sử 10.000 request cùng truy cập sản phẩm 42 ngay khi TTL hết. Nếu mỗi request đều gọi DB, cache không còn bảo vệ được nguồn gốc.

Các biện pháp:

1. **Single-flight:** gom các yêu cầu đồng thời cho cùng một key trong cùng tiến trình Java. Chỉ một request tải DB, các request khác đợi kết quả của nó.
2. **Khóa tải phân tán:** dùng một lock có TTL và kiểm soát quyền sở hữu để nhiều instance không đồng thời tải key nóng. Cần timeout, đường fallback và cơ chế tránh ghi kết quả cũ khi khóa đã hết hạn; không giả định một lệnh SET NX PX tự tạo an toàn tuyệt đối cho mọi race.
3. **TTL jitter:** cộng một khoảng ngẫu nhiên có giới hạn vào TTL để nhiều key không hết hạn cùng lúc.
4. **Stale-while-revalidate:** trả dữ liệu hơi cũ trong một khoảng được phép rồi làm mới bất đồng bộ; chỉ dùng khi nghiệp vụ chấp nhận độ cũ.
5. **Negative caching:** cache ngắn hạn kết quả “không tồn tại” để tránh truy vấn liên tục các ID không hợp lệ. Marker phải phân biệt rõ với một giá trị null hợp lệ, và TTL cần ngắn nếu bản ghi mới có thể xuất hiện.

Ví dụ chính sách: entry sản phẩm có TTL ngẫu nhiên quanh 5 phút; marker “không tìm thấy” có TTL 10–30 giây; giá hoặc tồn kho nhạy cảm nên có invalidation khi cập nhật, không chỉ trông chờ TTL. Đây là giá trị minh họa, phải điều chỉnh theo mức độ thay đổi và thời gian stale được chấp nhận.

### 4.4. Race tạo dữ liệu cũ dù đã invalidation

Xét thứ tự:

1. Request A bị cache miss và đọc DB được **version 17**.
2. Request B cập nhật DB lên **version 18** rồi xóa key Redis.
3. Request A thực hiện SET cache với **version 17** sau bước xóa.
4. Cache lại chứa phiên bản 17 cho tới lần cập nhật hoặc hết TTL.

Do đó, “mỗi lần ghi đều DEL cache” **không tự động ngăn mọi race**. Tùy mức bảo đảm, có thể:

- Chấp nhận cửa sổ stale có giới hạn và TTL ngắn cho dữ liệu ít nhạy cảm.
- Kèm version trong entry và ngăn thao tác nạp từ DB cũ ghi đè một phiên bản mới hơn bằng cơ chế compare-and-set nguyên tử phía Redis.
- Tổ chức đồng bộ theo khóa hoặc version có thứ tự; lưu ý khóa có TTL hết hạn cũng cần fencing nếu muốn chống writer cũ.
- Định nghĩa chiến lược invalidation/versioning nhất quán cho tất cả writer, kể cả công cụ vận hành, batch job và hệ thống khác.

### 4.5. Redis command và kiểu dữ liệu

Dùng String để chứa JSON/MessagePack hay bytes giúp đọc toàn bộ entry đơn giản:

~~~redis
GET catalog:product:42:v1
SET catalog:product:42:v1 "{\"id\":42,\"price\":120000,\"version\":17}" EX 300
PTTL catalog:product:42:v1
~~~

Đây là ví dụ lệnh logic theo giao thức Redis; khi chạy tương tác với redis-cli cần trích dẫn chuỗi đúng cú pháp shell/CLI. Nếu dùng Hash, có thể lưu từng field bằng HSET và đặt EXPIRE cho cả key, không phải TTL riêng trên từng field ở các phiên bản Redis truyền thống. Các tính năng TTL theo field, nếu được sử dụng, phải kiểm tra khả năng hỗ trợ trên phiên bản đích và Java client.

Ví dụ Hash:

~~~redis
HSET catalog:product:42:v1 price 120000 available 1 version 17
EXPIRE catalog:product:42:v1 300
HGETALL catalog:product:42:v1
~~~

Hai lệnh HSET và EXPIRE riêng biệt tạo một khoảng mà key vừa ghi chưa có TTL nếu tiến trình lỗi giữa chừng. Khi cần bảo đảm hai thao tác cùng thực thi, có thể dùng MULTI/EXEC hoặc Lua/Redis Functions tại cùng shard; đồng thời phải xử lý kết quả không chắc chắn khi client timeout.

## 5. Write-through: xác nhận ghi gắn với DB gốc

### 5.1. Luồng cơ bản

~~~mermaid
sequenceDiagram
    participant A as Ứng dụng Java
    participant W as Write coordinator
    participant D as DB gốc
    participant R as Redis
    A->>W: updateProduct(42, price=125000)
    W->>D: BEGIN; UPDATE; COMMIT
    D-->>W: Thành công, version 18
    W->>R: DEL hoặc SET cache với version 18
    R-->>W: Kết quả cập nhật cache
    W-->>A: Kết quả theo chính sách nhất quán
~~~

Về mặt ý tưởng, write-through giúp DB gốc luôn được cập nhật trong luồng thao tác ghi và giảm nhu cầu chờ một job nền như write-behind. Nếu DB commit thành công và cache được cập nhật chính xác, người đọc có thể thấy dữ liệu mới ngay khi sử dụng cache.

Tuy nhiên, **Redis và DB gốc không nằm trong cùng một transaction mặc định**. Không có bảo đảm nguyên tử chỉ vì Java gọi hai hệ thống theo thứ tự. Cần viết rõ chính sách khi một phần thành công và phần kia thất bại.

### 5.2. Cập nhật cache hay xóa cache?

Có hai cách phổ biến sau khi DB commit:

**A. Update cache (ghi giá trị mới).**

- Thích hợp khi ứng dụng biết đầy đủ giá trị cache sau khi DB cập nhật.
- Có thể giữ hit rate, giảm một lượt truy vấn lại DB.
- Cần chống ghi đè sai thứ tự nếu nhiều request ghi cùng key.
- Phải xét cache chứa dữ liệu tổng hợp: cập nhật một sản phẩm có thể ảnh hưởng danh sách, bảng xếp hạng hay tập hợp khác.

**B. Invalidate cache (xóa hoặc đánh dấu hết hiệu lực).**

- Dễ đúng hơn nếu cache là projection phức tạp hoặc không thể dựng giá trị mới chính xác.
- Request đọc kế tiếp phải miss rồi tải DB, gây thêm một lượt đọc.
- Vẫn có race “đọc cũ rồi điền lại” như phần read-through nếu thiếu version/fencing.

Nếu chỉ thực hiện **DB commit rồi DEL cache**, nhiều tài liệu xem đây là chiến lược **cache-aside với invalidation trên ghi**, thay vì write-through đúng nghĩa cập nhật cache. Trong thực tế, cách phân loại khác nhau theo thư viện, nên hãy mô tả **hợp đồng thực thi** bằng trình tự thao tác và xử lý lỗi, thay vì dựa vào tên pattern.

### 5.3. Partial failure: DB đã ghi nhưng Redis lỗi

Giả sử lệnh UPDATE DB thành công, nhưng Redis timeout:

| Cách phản ứng | Hệ quả | Điều kiện cần |
|---|---|---|
| Trả lỗi cho client | Client có thể thử lại một thao tác thực tế đã commit; dễ ghi trùng | Idempotency key hoặc xử lý truy vấn kết quả ghi trước khi retry |
| Trả thành công và ghi nhận cache cần sửa | Đúng với sự thật DB đã commit, nhưng cache có thể stale | TTL hữu hạn, retry invalidation, cảnh báo và đường khôi phục |
| Đưa sự kiện invalidation vào transactional outbox cùng transaction DB | Có thể phát lại sự kiện nếu Redis đang lỗi | Chấp nhận tính nhất quán cuối cùng; worker, idempotency và theo dõi outbox lag |

**Transactional outbox** gồm một bản ghi thay đổi được lưu trong *cùng transaction DB* với dữ liệu nghiệp vụ. Worker đọc outbox rồi cập nhật/xóa cache, có thể retry an toàn. Cách này giải quyết vấn đề mất tín hiệu cập nhật sau khi DB commit nhưng làm cho cập nhật Redis thành **bất đồng bộ**; không nên hứa hẹn cache cập nhật tức thì sau response.

Trong mọi lựa chọn, ứng dụng cần quyết định rõ **DB commit là điểm thành công nghiệp vụ hay cả DB và cache phải đáp ứng**. Nếu lựa chọn sau, hệ thống vẫn phải xử lý trường hợp DB đã commit nhưng client được báo lỗi. Không thể đạt atomicity xuyên DB và Redis bằng một lời gọi Java thông thường.

### 5.4. Ghi sai thứ tự dưới tải đồng thời

Hai yêu cầu A và B cập nhật cùng sản phẩm:

1. A commit DB **version 18**.
2. B commit DB **version 19**.
3. B SET cache version 19.
4. A SET cache version 18.

Cache trở về giá trị cũ dù cả hai request đều hoàn tất. Đây là lý do cần **versioning hoặc serialization theo key**. Ví dụ logic của lệnh ghi cache có điều kiện:

~~~text
putIfNewer(key, incoming):
    current = Redis.GET(key)
    if current không tồn tại hoặc incoming.version >= current.version:
        Redis.SET(key, incoming)
    else:
        bỏ qua vì đã có phiên bản mới hơn
~~~

Đoạn trên chỉ mô tả mục đích; **GET rồi SET bằng hai lệnh độc lập vẫn có race**. Quy tắc compare-and-set cần thực thi nguyên tử phía Redis, chẳng hạn bằng Lua/Redis Functions hoặc transaction WATCH với xử lý retry. Với Redis Cluster, những key liên quan trong một transaction/script phải thuộc cùng hash slot.

Version nghiệp vụ nên sinh tại nguồn có thẩm quyền, ví dụ DB tăng version trong một transaction hoặc dùng optimistic locking:

~~~sql
UPDATE products
SET price = :new_price, version = version + 1
WHERE id = :id AND version = :expected_version;
~~~

Cần kiểm tra số dòng được cập nhật. Nếu bằng 0, request có thể đã xung đột với cập nhật khác; không được đẩy giá trị cũ vào cache.

### 5.5. Java pseudocode với DB là nguồn chân lý

~~~java
// Giả mã: repo.saveAndReturnCommittedVersion thực hiện DB transaction.
// cache.invalidateOrUpdateWithVersion phải có cơ chế xử lý race và timeout.
Product writeThrough(UpdateProduct command) {
    Product committed = repo.saveAndReturnCommittedVersion(command);

    try {
        cache.invalidateOrUpdateWithVersion(committed);
    } catch (CacheUnavailableException error) {
        repairQueue.recordInvalidation(committed.id(), committed.version());
        metrics.increment("cache_invalidation_pending");
        // Chính sách ở ví dụ này: DB commit là kết quả nghiệp vụ thành công.
        // Cache được sửa lại bất đồng bộ; không hứa read-after-write mạnh.
    }

    return committed;
}
~~~

Nếu dùng cơ chế ghi sự kiện phục hồi, thao tác **recordInvalidation** cũng có thể lỗi hoặc không bền; muốn bảo đảm không mất tín hiệu phải lưu nó trong outbox cùng DB transaction, thay vì chỉ ghi một hàng đợi sau khi DB đã commit. Giả mã minh họa đường đi cần bổ sung cụ thể trong triển khai.

### 5.6. Khi nào nên ưu tiên write-through?

Thường thích hợp khi:

- DB gốc phải nhận ghi trong request trước khi thông báo thành công.
- Số lần ghi không quá cao so với khả năng DB và người dùng chấp nhận độ trễ ghi của DB.
- Hệ thống cần đơn giản hóa rủi ro mất ghi so với write-behind.
- Đường đọc và ghi được kiểm soát tập trung, có quy tắc version, invalidation và fallback nhất quán.

Không nên kỳ vọng write-through tự động mang lại **strong consistency tuyệt đối** khi có nhiều service, nhiều writer hoặc cache dựa trên dữ liệu tổng hợp. Mức bảo đảm thực tế đến từ giao thức cập nhật và chính sách ứng dụng.

## 6. Write-behind: ghi nhanh, flush DB bất đồng bộ

### 6.1. Luồng tổng quát

~~~mermaid
sequenceDiagram
    participant A as Ứng dụng Java
    participant C as Cache và write buffer
    participant Q as Durable log/queue
    participant W as Flush worker
    participant D as DB gốc
    A->>C: updateProduct(42, price=125000)
    C->>Q: Ghi sự kiện có id và version
    Q-->>C: Đã tiếp nhận theo durability policy
    C->>C: Cập nhật giá trị cache hiển thị
    C-->>A: ACK khi điều kiện tiếp nhận đã đạt
    W->>Q: Lấy sự kiện cần flush
    W->>D: Ghi DB idempotent
    D-->>W: COMMIT
    W->>Q: ACK đã flush
~~~

Write-behind làm giảm độ trễ ghi nhận ở phía ứng dụng vì không buộc request chờ DB gốc commit. Nhiều cập nhật có thể được gộp thành batch hoặc ghi tuần tự xuống DB để tăng throughput.

Đổi lại, tại thời điểm ứng dụng trả ACK, DB gốc có thể còn giá trị cũ. Trong khoảng đó, hệ thống phải biết dữ liệu nào là **dirty**, dữ liệu mới nằm ở đâu và làm sao phục hồi khi Redis, worker hoặc network lỗi.

Điều kiện quan trọng nhất: **ACK chỉ đáng tin khi dữ liệu đã được tiếp nhận ở một nơi có mức bền vững phù hợp với RPO đã cam kết**. Một HSET vào Redis trong RAM không tự biến thành cam kết dữ liệu sẽ không mất.

### 6.2. Redis cache và hàng đợi phải cùng một điểm ghi nhận

Một cách dùng Redis là lưu trạng thái mới ở Hash và ghi sự kiện vào Redis Stream để worker xử lý. Chỉ viết:

~~~text
HSET product:42 price 125000
XADD product:changes * productId 42 price 125000
~~~

là chưa đủ: nếu ứng dụng chết giữa hai lệnh, cache có giá mới nhưng Stream không có nhiệm vụ ghi DB. Để xử lý tính nguyên tử của hai cập nhật trong Redis, có thể dùng MULTI/EXEC hoặc một script khi cả hai key cùng shard.

Ví dụ minh họa cho **một phân vùng ghi p03** trong Redis Cluster:

~~~redis
MULTI
HSET product:{p03}:42 price 125000 version 18 dirty 1
XADD product:{p03}:changes * eventId evt-9001 productId 42 version 18 price 125000
EXEC
~~~

Hai key cùng hash tag **{p03}**, vì vậy thuộc cùng hash slot; Redis thực thi các lệnh của MULTI/EXEC liên tiếp, không xen lệnh từ client khác vào giữa. Tuy nhiên, **Redis không tự rollback lệnh đã thành công nếu một lệnh bên trong EXEC mắc lỗi lúc chạy** (chẳng hạn key có kiểu không phù hợp): phải kiểm tra kiểu dữ liệu/tiền điều kiện và từng kết quả của EXEC. Nếu không dùng Redis Cluster, vẫn nên dùng quy tắc phân vùng thống nhất để dễ mở rộng. Không đồng nhất tên key này với sơ đồ key production bắt buộc; cần thiết kế số phân vùng và worker phù hợp tải thực.

**Giới hạn của giao dịch Redis:** MULTI/EXEC bảo đảm tính nguyên tử khi thực thi nhóm lệnh Redis trên server, nhưng không biến một giao dịch Redis thành transaction chung với DB. Nó cũng không tự bảo đảm sự kiện đã được fsync ra ổ đĩa hoặc an toàn trước mọi tình huống failover. Phải xét cấu hình AOF/RDB, replication, định mức RPO và chính sách acknowledgement.

### 6.3. Redis Streams làm write queue

Có thể tạo consumer group (chỉ cần làm khi chưa tồn tại) và để nhiều worker chia việc:

~~~redis
XGROUP CREATE product:{p03}:changes persist-workers 0 MKSTREAM
XREADGROUP GROUP persist-workers worker-1 COUNT 100 BLOCK 5000 STREAMS product:{p03}:changes >
~~~

Quy trình worker chuẩn:

1. Nhận entry từ Stream, đọc **eventId, aggregateId, version, payload**.
2. Kiểm tra định dạng, phiên bản schema và khả năng xử lý lặp.
3. Thực thi transaction DB: ghi dữ liệu nghiệp vụ và ghi dấu **eventId** đã xử lý; commit.
4. **Chỉ sau DB commit** mới gọi XACK cho entry.
5. Nếu worker chết trước XACK, entry vẫn pending; worker khác có thể kiểm tra và claim lại, ví dụ bằng XAUTOCLAIM, rồi xử lý an toàn theo quy tắc idempotent.

Ví dụ ACK sau commit:

~~~redis
XACK product:{p03}:changes persist-workers 1730000000000-0
~~~

ID trong ví dụ chỉ minh họa; phải dùng đúng entry ID trả về từ XREADGROUP. Trong thực tế nên xử lý retry có backoff, phân loại lỗi tạm thời/lỗi vĩnh viễn, và có dead-letter hoặc khu vực cách ly khi payload không thể xử lý. Đừng lặp vô hạn một sự kiện hỏng làm chặn cả phân vùng.

**At-least-once** là giả định thực tế khi worker có thể nhận lại sự kiện chưa XACK. Vì thế, cần ghi DB theo cách an toàn khi lặp; không được hứa hẹn exactly-once end-to-end chỉ vì Redis Streams có consumer group.

### 6.4. Idempotency, version và thứ tự

Giả sử user cập nhật giá sản phẩm liên tiếp:

- Event E1: product 42, version 18, price 125000.
- Event E2: product 42, version 19, price 130000.

Nếu worker xử lý E2 trước E1 rồi thực hiện UPDATE vô điều kiện, DB cuối cùng sẽ là version 18, sai so với bản mới nhất. Hệ thống cần một trong các cơ chế:

- Giữ thứ tự xử lý theo aggregate key (product 42).
- Hoặc dùng **ghi theo version có điều kiện**: chỉ áp dụng bản cập nhật nếu version mới cao hơn phiên bản đang lưu.
- Hoặc ghi đầy đủ event log và áp dụng theo trình tự xác định, nếu mỗi event là phép biến đổi phụ thuộc trạng thái trước (ví dụ tăng số dư, tăng bộ đếm).

Ví dụ ý tưởng SQL cho sự kiện chứa **ảnh chụp trạng thái đầy đủ** trên DB hỗ trợ upsert có điều kiện:

~~~sql
INSERT INTO products (id, price, version)
VALUES (:id, :price, :version)
ON CONFLICT (id) DO UPDATE
SET price = EXCLUDED.price, version = EXCLUDED.version
WHERE products.version < EXCLUDED.version;
~~~

Đây là cú pháp minh họa cho PostgreSQL; DB khác cần cách viết tương ứng. Khi event là **delta** như tăng tồn kho +1, không thể đơn giản bỏ qua phiên bản cũ và chỉ giữ trạng thái cuối nếu thứ tự ảnh hưởng nghiệp vụ; cần idempotency và giao thức đồng bộ phù hợp.

Chặn áp dụng event trùng bằng **eventId** ở DB trong cùng transaction là cách thường dùng. Nếu side effect còn gọi một dịch vụ bên ngoài, DB idempotency chưa đủ; cần idempotency key được bên nhận hỗ trợ hoặc cơ chế xử lý bất định khi timeout.

### 6.5. Durability thực tế của Redis không phải bảo đảm tuyệt đối

Khi dùng Streams làm hàng đợi ghi bền vững:

- Nếu chỉ có RDB snapshot định kỳ, các sự kiện sau snapshot có thể mất khi instance sự cố trước snapshot tiếp theo.
- Với AOF, cửa sổ mất dữ liệu phụ thuộc chính sách fsync; chế độ fsync mỗi giây có thể mất những thao tác mới nhất khi sự cố.
- Với replication bất đồng bộ, primary có thể báo thành công trước khi replica nhận hoặc lưu bền sự kiện; failover có thể bỏ mất ghi vừa ACK.
- WAIT có thể tăng xác suất replica đã nhận ghi; **WAIT không đồng nghĩa replica đã fsync hay toàn cụm đạt strong consistency**. Những cơ chế xác nhận durability khác, nếu có ở phiên bản Redis triển khai, phải kiểm tra chính xác giới hạn và phạm vi hỗ trợ.
- Redis Cluster đặt các shard vào các fault domain; việc duy trì consumer group, vị trí key, slot và vận hành failover phải được kiểm thử.

Với dữ liệu tài chính, đơn hàng hay tác vụ không thể tái tạo, **không nên dựa riêng vào RAM cache và cơ chế sao lưu định kỳ để cam kết RPO = 0**. Có thể cần log bền vững chuyên dụng, DB transaction, transactional outbox hoặc kiến trúc khác có tiêu chí durability được chứng minh. Streams phù hợp một số nhu cầu write-behind, nhưng phải có giới hạn mất dữ liệu được chấp thuận và diễn tập phục hồi.

### 6.6. Eviction và TTL với dữ liệu chưa flush

Nếu key dirty bị hết TTL hoặc bị eviction trước khi worker ghi DB, ứng dụng có thể không còn nhìn thấy giá trị mới, ngay cả khi event còn trong Stream. Nếu event cũng không đầy đủ hoặc đã bị trim, dữ liệu có thể không phục hồi được.

Quy tắc thiết kế:

1. **Hàng đợi phải chứa đủ payload hoặc tham chiếu bền vững** để tái dựng ghi DB, không chỉ chứa key Redis có thể bị xóa.
2. Không cho phép xóa payload chưa flush chỉ vì TTL của cache đã hết.
3. Đặt maxmemory/eviction policy có chủ đích; tách queue cần giữ bền khỏi cache có thể eviction nếu yêu cầu độ tin cậy khác nhau.
4. Chỉ trim Stream entry sau khi chắc chắn mọi consumer có trách nhiệm đã xử lý và chính sách retention cho phép. **XACK không tự động xóa entry trong Stream**.
5. Khi cache miss trong lúc DB còn cũ, đường đọc phải biết có ghi pending hay không; nếu đọc lại DB cũ và đè lên cache mới sẽ phá read-after-write.

Đặt dirty marker riêng chỉ có ích khi trạng thái đó cũng đáng tin và có cách phục hồi sau sự cố. Không xem một flag **dirty=1** trong cùng RAM dễ mất là bản thay thế cho log bền vững.

### 6.7. Backpressure: tốc độ ghi vào lớn hơn tốc độ flush

Gọi:

- **λ**: số cập nhật mới mỗi giây.
- **μ**: số cập nhật worker ghi thành công xuống DB mỗi giây.
- **B**: số cập nhật còn tồn chờ ghi DB.

Nếu λ liên tục lớn hơn μ, backlog sẽ tăng. Ví dụ λ = 3.000 sự kiện/giây và μ = 2.000 sự kiện/giây thì sau 10 phút, backlog tăng khoảng 600.000 sự kiện, chưa kể retry. Đây là ví dụ trong điều kiện tốc độ ổn định, không có gộp batch và không có sự kiện bị loại hợp lệ.

Các cơ chế kiểm soát:

- Đặt ngưỡng backlog, pending và tuổi của sự kiện cũ nhất.
- Giới hạn tốc độ nhận ghi hoặc trả lỗi có kiểm soát khi không thể giữ RPO đã cam kết.
- Tăng số worker hoặc số partition chỉ khi DB còn khả năng nhận ghi và giữ được thứ tự theo key.
- Gộp cập nhật nếu ngữ nghĩa cho phép, ví dụ giữ trạng thái cuối của một thống kê tạm; không tự gộp các event thanh toán hay thay đổi tồn kho có side effect.
- Báo động trước khi queue đầy hoặc áp lực bộ nhớ buộc eviction.

**Mất khả năng flush mà vẫn tiếp tục ACK vô hạn** là một chế độ lỗi nghiêm trọng của write-behind.

## 7. Ví dụ kết hợp với dữ liệu Redis cụ thể

| Dữ liệu | Cách lưu Redis | Phương án thường phù hợp | Lưu ý |
|---|---|---|---|
| Trang chi tiết sản phẩm | String JSON hoặc Hash có TTL | Read-through + invalidate khi thay đổi | Kiểm version và stampede tại sản phẩm hot |
| Giỏ hàng có DB gốc | Hash theo user | Write-through nếu cần commit trước ACK; read-through cho lần mở lại | Tránh ghi hai phiên bản giỏ trùng và sai TTL |
| Danh mục gắn thẻ sản phẩm | Set | Read-through, viết lại/invalidate theo sự kiện thay đổi danh mục | Một thay đổi có thể ảnh hưởng nhiều tập khóa |
| Bảng xếp hạng ít quan trọng | Sorted Set | Có thể write-behind nếu mất dữ liệu trong giới hạn chấp nhận | Điểm số cập nhật liên tiếp cần quyết định cộng delta hay snapshot |
| Bộ đếm sự kiện có thể tổng hợp lại | String INCR hoặc Hash counter | Write-behind với log đủ bền nếu cần DB tổng hợp | Retry INCR dễ đếm đôi nếu thiếu eventId |
| Sự kiện nghiệp vụ có hậu quả tài chính | Stream hoặc durable event log | Chọn cơ chế durable write theo yêu cầu RPO; cân nhắc ghi DB trực tiếp + outbox | Không ACK dựa vào cache volatile |
| Session hoặc token có TTL | String có hạn | Thường dùng Redis làm kho session trực tiếp; mô hình cache cần phân tích riêng | Không bất cẩn gia hạn TTL hay làm lộ session |

Ba pattern này không quyết định mọi lựa chọn về kiểu Redis. Kiểu dữ liệu được chọn theo phép toán: String cho blob/counter, Hash cho field, Set cho membership, Sorted Set cho thứ tự theo score, Streams cho chuỗi sự kiện có consumer. Pattern quyết định **luồng dữ liệu giữa cache, ứng dụng và DB gốc**.

## 8. Tính nhất quán: không thể bỏ qua các cửa sổ thời gian

### 8.1. Các cam kết nên được viết bằng ngôn ngữ kiểm thử được

Thay vì tuyên bố chung “cache đồng bộ với database”, hãy viết những điều có thể thử:

- **Read-through, TTL 300 giây:** khi không có invalidation, hệ thống chấp nhận dữ liệu cũ tối đa theo chính sách TTL và các điều kiện tải lại; một cập nhật DB trực tiếp có thể không được thấy ngay.
- **Write-through, DB gốc là nguồn chân lý:** response thành công nghĩa là DB đã commit; cache có thể tạm cũ nếu nhánh xử lý cache thất bại và hệ thống đã công bố chính sách này.
- **Write-behind, ACK sau log durable:** response thành công nghĩa là sự kiện đã được nhận vào log với mức durability xác định; DB có thể cập nhật sau đó trong SLA flush.
- **Read-after-write:** nếu yêu cầu đọc ngay phải thấy ghi mới, hãy chỉ rõ đường đọc sử dụng cache dirty hay truy vấn DB, và cách ngăn dữ liệu DB cũ ghi đè cache.

Mức nhất quán mạnh chỉ có ý nghĩa trong phạm vi nêu rõ: một key hay nhiều key, một client hay nhiều client, một region hay nhiều region, trước hay sau failover.

### 8.2. Hệ thống có nhiều writer

Một số service ghi DB trực tiếp, một số khác dùng write-through và một số dùng write-behind sẽ phá vỡ giả định “mọi thay đổi đều đi qua cache coordinator”.

Cần chọn:

- Một đường ghi có thẩm quyền, thống nhất trên toàn hệ thống; hoặc
- CDC/outbox để mọi thay đổi DB đều phát tín hiệu invalidation; hoặc
- Key chứa version và hợp đồng cache có thể bị stale trong cửa sổ định nghĩa.

Nếu chọn CDC/outbox, sự kiện có thể đến muộn hoặc đến lại. Update cache theo version hoặc invalidation idempotent vẫn cần thiết. Các cache tổng hợp từ nhiều bảng thường phải invalidation theo tập phụ thuộc, không đơn giản xóa một key của bản ghi được update.

### 8.3. Khi Redis lỗi, ứng dụng còn phục vụ được không?

Tùy vai trò Redis:

| Trường hợp | Lựa chọn khả thi | Cái giá phải trả |
|---|---|---|
| Read-through cache lỗi | Bypass Redis và đọc DB có giới hạn | Tăng tải nguồn; phải có circuit breaker và load shedding |
| Write-through cập nhật cache lỗi, DB đã commit | Giữ kết quả DB, đưa yêu cầu sửa cache vào cơ chế bền vững | Cache có thể stale tới khi sửa |
| Write-behind queue lỗi trước khi xác nhận | Từ chối ghi, hoặc chuyển sang đường ghi DB trực tiếp nếu giao thức hỗ trợ | Độ trễ tăng, cần chống ghi trùng khi thử lại |
| Worker write-behind lỗi sau DB commit nhưng trước XACK | Nhận lại và xử lý idempotent | Có công việc lặp nhưng trạng thái DB cuối phải đúng |
| Redis primary failover khi chưa có bản sao bền vững | Có thể mất event đã ACK tùy cấu hình | Phải tính vào RPO thực tế và thực hiện phục hồi/đối soát |

Với write-behind, “fallback đọc DB” đôi khi **trả giá trị cũ** vì DB chưa được flush. Do đó không thể áp dụng cùng một chiến lược fallback read-through đơn giản cho mọi key dirty.

## 9. Thiết kế key, TTL và routing cho Java client

### 9.1. Key và schema

Mẫu đặt key:

~~~text
catalog:product:42:v1       -> String hoặc Hash cache của sản phẩm 42
catalog:not-found:999:v1    -> marker ngắn hạn cho truy vấn không tìm thấy
cart:account:123:v2         -> Hash giỏ hàng theo account
ranking:daily:2026-11-29    -> Sorted Set
product:{p03}:42            -> trạng thái theo phân vùng write-behind
product:{p03}:changes       -> Stream sự kiện cùng phân vùng
~~~

Với Redis Cluster, hash tag chỉ thực sự cần khi các thao tác đa key phải thực thi trên cùng slot. Không gom mọi key của toàn dịch vụ vào một tag, vì chúng sẽ dồn tải về một slot và một primary.

Cần ghi rõ metadata trong value/field: **schemaVersion, dataVersion, generatedAt** khi chúng có ích cho so sánh. Không dựa hoàn toàn vào thời gian hệ thống nếu cần phát hiện thứ tự cập nhật; version tăng theo DB transaction hoặc thứ tự per aggregate thường đáng tin hơn các timestamp không đồng bộ.

### 9.2. TTL đúng ngữ nghĩa

- TTL của cache sản phẩm dựa trên mức độ thay đổi và nhu cầu stale; nên có jitter.
- TTL của negative cache thường ngắn để bản ghi mới sớm xuất hiện.
- TTL của dữ liệu session cần tuân theo chính sách bảo mật, không tự refresh mỗi lần ghi nhầm.
- Event write-behind chưa flush phải được bảo vệ khỏi eviction/expiration làm mất khả năng phục hồi.
- Redis EXPIRE áp dụng cho key, và nhiều lệnh cập nhật giá trị có thể giữ hoặc xóa TTL theo ngữ nghĩa từng lệnh; cần kiểm thử khi chuyển từ Hash sang String hay dùng SET.

Ví dụ thực thi ghi String có TTL:

~~~redis
SET catalog:product:42:v1 "{\"id\":42,\"version\":18,\"price\":125000}" EX 300
~~~

Nếu muốn giữ nguyên hạn tồn tại của key đang có khi cập nhật String, Redis có tùy chọn **KEEPTTL** cho SET trên các phiên bản hỗ trợ; lựa chọn này khác hoàn toàn so với khởi tạo TTL mới. Hãy chọn theo nghiệp vụ, tránh cập nhật mỗi lần đọc làm TTL được gia hạn vô hạn ngoài ý muốn.

### 9.3. Lưu ý Java clients

Với Lettuce, Jedis hoặc Spring Data Redis, cần kiểm tra:

- Connection pooling hoặc shared connection model, timeout cho lệnh và kết nối.
- Retry của lệnh có side effect (INCR, LPUSH, XADD, ghi DB) có thể chạy lại khi client mất phản hồi dù server đã xử lý.
- Mã hóa/giải mã dữ liệu: thay đổi JSON schema có thể làm cache hit nhưng parse fail; nên có cơ chế invalidation hoặc schema version.
- Cluster topology refresh, xử lý MOVED/ASK khi resharding và Sentinel failover nếu dùng mô hình tương ứng.
- Giới hạn tải đồng thời khi Redis lỗi, không tạo hàng nghìn request fallback vào DB trong cùng thời điểm.
- Khả năng nhận telemetry theo đường hit, miss, DB load, cache update và queue flush thay vì chỉ đo tổng latency của endpoint.

**Không coi retry ở tầng thư viện là thay thế cho idempotency.** Đặc biệt write-behind phải liên kết mỗi thao tác nghiệp vụ với một eventId có thể truy vết.

## 10. Vận hành và đo lường

### 10.1. Chỉ số cho từng đường

| Nhóm | Chỉ số | Cách diễn giải |
|---|---|---|
| Read-through | Hit/miss rate theo prefix, p95/p99 hit và miss | Miss lớn có thể do TTL, key design hoặc thay đổi tập truy vấn |
| Read-through | Số truy vấn DB phát sinh do miss, request đồng thời trên một key | Đánh giá stampede và tác động lên DB |
| Write-through | Thời gian DB commit, số lần cache invalidation/update lỗi | Nơi phát sinh độ trễ và cửa sổ stale |
| Write-through | Số mục repair/outbox chưa xử lý, tuổi mục cũ nhất | Cập nhật cache đang trễ đến mức nào |
| Write-behind | Accepted rate, flush rate, queue depth, tuổi event chưa flush | Phát hiện backlog tăng và nguy cơ vi phạm SLA |
| Write-behind | Pending entries, retry, dead-letter, commit latency, số event trùng | Sức khỏe consumer và khả năng đạt tính đúng đắn |
| Redis | used_memory, evicted_keys, expired_keys, latency, CPU, blocked_clients | Cảnh báo quá tải, TTL và eviction |
| Độ bền | RDB/AOF status, replication link và lag, failover events | Xem mức dữ liệu có thể mất khi sự cố |
| Nghiệp vụ | Tỷ lệ giá sai, số đơn lệch, số trường hợp read-after-write không đạt | Chứng minh mục tiêu cuối cùng của cache |

**Hit rate cao không chứng minh hệ thống đúng.** Một cache có giá sản phẩm lỗi nhưng luôn hit vẫn mang lại trải nghiệm sai. Hệ thống phải vừa đo tốc độ, vừa có kiểm tra nhất quán phù hợp với dữ liệu quan trọng.

### 10.2. Ngưỡng điều hành minh họa

Các giá trị sau chỉ để tập thiết kế cảnh báo, không phải khuyến nghị phổ quát:

- Read-through: cảnh báo nếu một key nóng tạo hơn 100 truy vấn DB/giây do miss liên tiếp.
- Write-through: cảnh báo khi còn invalidation chưa xử lý quá 60 giây trên key quan trọng.
- Write-behind: dừng ACK hoặc giảm tải nếu tuổi event chưa flush vượt SLA 30 giây, hoặc backlog tăng liên tục trong 5 phút.
- Redis: cảnh báo khi evicted_keys tăng ở vùng chứa dữ liệu dirty hoặc queue quan trọng.

Ngưỡng phải được hiệu chỉnh từ SLO, lưu lượng đo thực tế và phương án giảm tải. Nếu queue tăng, tăng worker không phải giải pháp duy nhất: DB cũng có thể đã đầy connection hoặc lock contention, khi đó cần hạn chế đầu vào.

## 11. Kiểm thử đúng đắn bằng fault injection

Để chọn pattern, cần diễn tập các tình huống lỗi cụ thể:

| Kịch bản | Read-through | Write-through | Write-behind |
|---|---|---|---|
| Redis trống hoặc vừa restart | Nạp lại từ DB, quan sát miss storm | DB vẫn là nguồn trạng thái; cache làm ấm lại | Có nguy cơ mất state chưa flush nếu log không đủ bền |
| DB đọc chậm | Miss tăng latency; single-flight giúp giảm tải | Request ghi phụ thuộc DB | Flush backlog tăng, cache có thể vẫn nhận ghi tới ngưỡng |
| Redis timeout sau SET/HSET | Có thể cache đã được ghi dù client không nhận ACK | Có thể không biết cache đã cập nhật hay chưa | Có thể cả event và state đã commit trong Redis; cần eventId để retry |
| DB commit xong rồi Redis lỗi | Đường đọc sau đó có thể thấy stale theo TTL | Cần retry/invalidation/outbox | Không phải cùng trình tự trong luồng cơ bản |
| Worker chết sau DB commit, trước XACK | Không áp dụng | Có thể gặp ở worker sửa cache | Event phải được xử lý lại mà không ghi trùng |
| Hai writer cập nhật cùng key | Có race điền bản cũ sau invalidation | SET cache có thể đảo thứ tự | Worker có thể áp dụng event sai thứ tự |
| Redis failover | Cache có thể mất, nạp lại từ DB | Cần cập nhật topology, sửa cache nếu lệch | Kiểm chứng mất/nhận lại event theo RPO và cơ chế durability |

Một phép thử write-behind quan trọng: ghi 1.000 sự kiện có ID riêng, buộc dừng worker giữa quá trình persist, khởi động lại rồi đối soát DB theo eventId. Kết quả cần phân biệt **đã nhận nhưng chưa flush, đã commit và ACK, đã commit nhưng chưa ACK**, thay vì chỉ kiểm số lượng phần tử còn lại trong Stream.

## 12. Kịch bản lựa chọn cho dịch vụ bán hàng

Giả sử hệ thống có ba nhóm workload:

**Nhóm A — Catalogue sản phẩm.** Có 30.000 lượt đọc/giây, 50 cập nhật/giây, DB gốc cho phép chậm nhìn thấy cập nhật trong khoảng ngắn. Chọn read-through với TTL, jitter, negative cache và invalidation khi sửa sản phẩm. Dữ liệu miss có thể phục hồi hoàn toàn từ DB. Nếu giá khuyến mãi phải luôn chính xác ở thời điểm thanh toán, bước xác nhận giá/đơn hàng phải kiểm với nguồn giao dịch có thẩm quyền.

**Nhóm B — Giỏ hàng.** Có nhiều lần sửa giỏ và yêu cầu giữ trạng thái qua lần đăng nhập. Chọn write-through để DB gốc commit trước khi báo cập nhật thành công, kết hợp đọc qua cache. Nếu cache lỗi sau DB commit, dùng invalidation/outbox và xử lý race theo version. Nếu nghiệp vụ quyết định Redis mới là kho giỏ hàng chính, phải thiết kế durability và backup trực tiếp cho Redis, thay vì giả vờ đó chỉ là cache.

**Nhóm C — Thống kê lượt xem.** Có lượng ghi lớn, mất một số đếm nhỏ trong sự cố đã được chấp nhận hoặc có thể tái dựng từ log chính. Có thể dùng write-behind để gom batch. Redis nhận thay đổi, Stream/worker ghi xuống bảng thống kê. Phải đặt giới hạn backlog, chống ghi trùng khi worker retry và công khai RPO thực tế. Nếu thống kê liên quan tới tiền quảng cáo và tuyệt đối không được mất sự kiện đã xác nhận, cần log bền vững có bảo đảm phù hợp trước khi ACK.

Một ví dụ lựa chọn:

| Nhu cầu | Đề xuất | Lý do |
|---|---|---|
| Truy vấn sản phẩm rất nhiều, ghi rất ít | Read-through | Đơn giản hóa đường đọc, giảm truy vấn DB |
| Cập nhật giỏ phải được DB lưu trước ACK | Write-through với version/invalidation | Mốc thành công nghiệp vụ rõ |
| Bộ đếm tương tác lưu trữ theo batch, chấp nhận delay | Write-behind có queue và backpressure | Giảm overhead ghi DB |
| Số dư ví, tồn kho dùng quyết toán, không chấp nhận mất ghi | Ghi giao dịch vào DB gốc có bảo đảm rồi cache/invalidate | Không phù hợp ACK sớm chỉ dựa trên cache |

## 13. Những hiểu lầm thường gặp

1. **“Redis có sẵn read-through cho database của tôi.”** Redis không biết truy vấn bảng SQL hay API nghiệp vụ nếu bạn chưa tạo cache loader/service.
2. **“Read-through và cache-aside giống hệt nhau.”** Hai cơ chế có thể dùng cùng lệnh GET/SET, nhưng chủ thể quản lý miss và hợp đồng API khác nhau.
3. **“Write-through nghĩa là ghi DB và Redis luôn nguyên tử.”** Hai hệ thống không có transaction chung chỉ vì thực thi tuần tự; phải xử lý partial failure.
4. **“Xóa cache sau DB commit sẽ ngăn mọi stale read.”** Request miss bắt đầu trước cập nhật có thể điền lại bản cũ sau invalidation.
5. **“Write-behind sẽ không mất dữ liệu vì Redis có RDB/AOF.”** Mức bền phụ thuộc chính sách persistence, replication và failover; queue có thể mất các ACK gần nhất.
6. **“XACK bảo đảm một event chỉ chạy đúng một lần.”** Worker có thể commit DB rồi chết trước XACK; phải dùng idempotency.
7. **“Thêm TTL cho mọi key làm hệ thống an toàn hơn.”** TTL/eviction có thể làm mất dirty state trước khi DB được flush.
8. **“Tăng consumer luôn giải quyết backlog.”** DB có thể là nút thắt và xử lý song song có thể phá thứ tự per key.
9. **“Retry lệnh ghi sau timeout là vô hại.”** Server có thể đã thực hiện lệnh; cần idempotency hoặc kiểm tra trạng thái.
10. **“Cache hit rate cao nghĩa là thiết kế đúng.”** Cần thêm chỉ số sai lệch dữ liệu, version, trạng thái queue và mục tiêu nghiệp vụ.

## 14. Bài tập thực hành

### Bài 1 — Phân tích read-through

Thiết kế API Java để đọc sản phẩm bằng Redis và DB gốc. Mô tả cách xử lý cache hit, miss, negative cache, TTL jitter và stampede. Giả lập tình huống request A đọc DB version 8 trước khi request B commit version 9 và invalidation. Đề xuất biện pháp để A không ghi đè version 9 hoặc chứng minh khoảng stale được chấp nhận.

### Bài 2 — Write-through lỗi một phần

Thiết kế trình tự cập nhật giá sản phẩm:

1. DB commit thành công ở version 27.
2. Redis SET timeout, không biết lệnh có chạy hay chưa.
3. Client retry request cập nhật lần hai.

Hãy xác định mốc thành công nghiệp vụ, cách gắn idempotency key, quy tắc so version và đường repair khi cache lỗi lâu. Nêu rõ vì sao không thể chỉ trả HTTP 500 rồi thử lại thao tác không idempotent.

### Bài 3 — Write-behind với Streams

Cho một Stream phục vụ 4 worker, tốc độ nhận 2.000 sự kiện/giây. DB chỉ xử lý 1.500 sự kiện/giây trong 20 phút. Hãy tính backlog tăng trong giả định tốc độ không đổi và không batch; đề xuất giới hạn chấp nhận ghi khi backlog tăng. Sau đó mô tả cách phục hồi khi worker đã commit event E42 vào DB nhưng chết trước XACK. Xác định eventId, quy tắc idempotency, version và nơi lưu bằng chứng hoàn tất.

### Bài 4 — Chọn kiến trúc

Với cache sản phẩm, giỏ hàng và số dư ví, vẽ ba luồng dữ liệu. Chỉ rõ nguồn chân lý, thời điểm ACK, mức stale chấp nhận, RPO và hành vi khi Redis/DB lỗi. Nếu viết thiết kế cho production, hãy ghi cả các ngưỡng quan sát và điều kiện dừng.

## 15. Checklist trước khi áp dụng

- [ ] Vai trò Redis là cache hay nguồn dữ liệu chính đã được xác định cho từng nhóm key.
- [ ] Đường đọc và ghi đi qua những thành phần nào đã được vẽ rõ.
- [ ] Thời điểm ACK và yêu cầu RPO/read-after-write đã được mô tả và kiểm thử.
- [ ] Cache miss, negative caching, stampede, TTL và invalidation có chính sách thống nhất.
- [ ] Write-through có phương án cho DB commit thành công nhưng cache cập nhật thất bại.
- [ ] Các bản cập nhật đồng thời có version/idempotency và chống ghi sai thứ tự.
- [ ] Nếu dùng write-behind, log ghi đủ bền theo RPO; queue và cache state không thể bị mất một cách không kiểm soát.
- [ ] Worker ghi DB idempotent, ACK sau commit và có đường xử lý pending/retry.
- [ ] Backpressure, eviction, TTL, replication/failover và Java client timeout đã được diễn tập.
- [ ] Có dashboard đo hiệu năng cùng các kiểm tra dữ liệu đúng, và đủ thông tin để điều tra sự cố.

**Kết luận học thuật:** Read-through giúp tập trung logic cache miss; write-through đặt DB commit vào luồng ghi đồng bộ; write-behind đổi độ trễ ghi thấp lấy trách nhiệm quản lý log, replay và nhất quán cuối cùng. Chọn mô hình dựa trên **nguồn chân lý, mốc xác nhận, mức mất dữ liệu chấp nhận và hành vi khi thất bại**, rồi mới tối ưu hit rate, số lệnh Redis và throughput.
