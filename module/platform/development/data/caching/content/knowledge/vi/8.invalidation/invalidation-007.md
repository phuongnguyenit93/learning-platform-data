# Vô hiệu hóa theo sự kiện thay đổi nghiệp vụ

## 1. Vì sao phải vô hiệu hóa cache khi nghiệp vụ thay đổi?

Trong chương **Vô hiệu hóa** của module **DATA_CACHING**, ta giải quyết một câu hỏi cốt lõi: **khi nguồn dữ liệu đã thay đổi, hệ thống làm thế nào để ngừng phục vụ các bản sao cache không còn hợp lệ?**

Giả sử sản phẩm `P123` có giá 500.000 VND, được lưu trong Redis với TTL 10 phút và trong Caffeine của tám instance ứng dụng với TTL 30 giây. Lúc 09:00, người quản trị công bố giá mới 450.000 VND. Nếu chỉ chờ TTL, một số người dùng vẫn có thể nhìn thấy giá cũ. Nếu xóa đúng key ở Redis nhưng các bản Caffeine chưa được xóa, một số instance vẫn trả giá cũ. Nếu phát sự kiện trước khi giao dịch database commit, consumer có thể đọc lại chính giá cũ và đưa vào cache.

**Event-driven invalidation** là cách dùng một tín hiệu thay đổi nghiệp vụ đã được xác nhận để **xóa, làm mất hiệu lực hoặc thay thế** những bản sao liên quan. Nó bổ sung cho TTL, eviction, cache key và chiến lược nạp; không tự biến cache thành một hệ thống nhất quán mạnh.

Bài học này giúp bạn:

1. Xác định **sự kiện nghiệp vụ nào** làm mất hiệu lực **những cache key nào**.
2. Phân biệt **evict, update/refresh, versioned key** và các trường hợp cần đọc trực tiếp nguồn chân lý.
3. Chọn thời điểm phát sự kiện phù hợp với **transaction commit**, hiểu giới hạn của callback sau commit và áp dụng **transactional outbox** khi cần giao sự kiện đáng tin cậy.
4. Lan truyền invalidation đến **Caffeine L1, Redis L2 và các lớp HTTP/CDN** nếu có.
5. Nhận diện race giữa đọc–điền cache và cập nhật nguồn, event đến trễ/đến lặp hoặc bị mất.
6. Triển khai ví dụ Java/Spring Cache, đo độ trễ lan truyền và kiểm thử các tình huống lỗi.

Mục tiêu chung của DATA_CACHING là **giảm độ trễ và tải nguồn dữ liệu mà vẫn kiểm soát tính đúng đắn, độ mới và dung lượng**. Event-driven invalidation giúp rút ngắn khoảng dữ liệu cũ được sử dụng, nhưng cần hợp đồng rõ ràng về điều hệ thống thực sự bảo đảm.

## 2. Phân biệt invalidation theo sự kiện với TTL và eviction

| Cơ chế | Điều gì kích hoạt? | Mục tiêu | Điều không được suy ra |
| --- | --- | --- | --- |
| **TTL/expiration** | Đã quá khoảng hợp lệ cấu hình | Không tiếp tục dùng bản sao vượt thời hạn | Nguồn chưa thay đổi trong thời gian TTL |
| **Eviction do dung lượng** | Cache đầy, policy chọn mục để loại | Giới hạn bộ nhớ/working set | Mục bị loại là dữ liệu sai hoặc đã cũ |
| **Explicit invalidation** | Có tín hiệu hoặc hành động làm mất hiệu lực | Ngừng dùng bản sao có thể không còn đúng | Mọi tầng đã nhận lệnh ngay tức thì |
| **Event-driven invalidation** | Sự kiện thay đổi nghiệp vụ sau commit | Phát tán nhu cầu invalidation đến các thành phần liên quan | Consumer luôn nhận, xử lý đúng thứ tự, hoặc không có race |
| **Refresh/update cache** | Chủ động nạp hoặc ghi phiên bản mới | Rút ngắn miss và thời gian dùng bản cũ | Nạp mới tự động được bảo vệ khỏi việc bị bản cũ ghi đè |
| **Versioned key** | Key mang version/revision của dữ liệu hoặc logic | Không dùng lại bản sao thuộc version khác | Bên đọc tự biết version mới nếu chưa có kênh tin cậy cung cấp |

**TTL là cơ chế giới hạn dự phòng**, không phải tín hiệu nghiệp vụ. **Event là tín hiệu thay đổi**, không phải hạn sử dụng. Với dữ liệu được đọc nhiều nhưng cập nhật hiếm, một TTL tương đối dài kết hợp invalidation đúng lúc có thể giảm tải database tốt hơn TTL cực ngắn; sự lựa chọn vẫn phụ thuộc mức stale được phép và độ tin cậy của event.

### Ví dụ thời gian

~~~text
08:55  Cache lưu product:P123, revision 10, TTL 10 phút.
09:00  Transaction DB cập nhật giá và commit revision 11.
09:00  ProductPriceChanged(tenant=42, product=P123, revision=11).
09:00  Consumer xóa key product:P123 ở các cache liên quan.
09:00  Request tiếp theo miss và nạp revision 11.
09:05  Thời điểm bản revision 10 vốn sẽ tự hết TTL nếu không có invalidation.
~~~

Đường đi lý tưởng được mô tả ở trên **chưa xử lý** consumer chậm, lỗi mạng, Caffeine ở nhiều JVM, request đã đọc revision 10 trước commit, hoặc đọc từ replica chưa bắt kịp. Những trường hợp này là phần trọng tâm của thiết kế.

## 3. Từ sự kiện nghiệp vụ đến tập key bị ảnh hưởng

Không phải sự kiện nào cũng yêu cầu xóa mọi cache. Cách đúng là mô hình hóa quan hệ phụ thuộc giữa **nguồn chân lý, thay đổi, cache value và key**.

### 3.1. Ví dụ miền catalog

| Sự kiện đã commit | Dữ liệu thực sự đổi | Cache có thể phải invalidation | Điều kiện phạm vi |
| --- | --- | --- | --- |
| `ProductDescriptionChanged` | Tên, mô tả sản phẩm | Chi tiết sản phẩm, kết quả tìm kiếm hiển thị tên, cache trang danh mục | Tenant, locale, sản phẩm, query liên quan |
| `ProductPriceChanged` | Giá hiện hành hoặc lịch giá | Giá hiển thị, giá theo phân hạng, danh sách xếp theo giá | Tenant, currency, price segment, hiệu lực thời gian |
| `ProductCategoryChanged` | Quan hệ phân loại | Chi tiết, danh sách theo danh mục, bộ đếm sản phẩm | Danh mục cũ **và** mới, tenant |
| `ProductUnpublished` | Trạng thái hiển thị | Chi tiết công khai, danh sách, kết quả search, CDN response công khai | Các kênh/locale từng chứa sản phẩm |
| `InventoryAdjusted` | Số lượng khả dụng | Thẻ hiển thị tồn kho nếu được phép cache | SKU, kho, vùng giao hàng |
| `UserPermissionRevoked` | Quyền truy cập | Những cache quyết định quyền hoặc nội dung phụ thuộc quyền | User, role, tenant và thời điểm hiệu lực; có thể phải đối chiếu nguồn ngay |

**Không xóa nhiều hơn mức cần thiết mà không có lý do**, vì purge toàn cache khiến hit ratio giảm và có thể tạo cache stampede. Nhưng cũng không xóa thiếu: một thay đổi giá có thể ảnh hưởng trang chi tiết lẫn danh sách đã sắp theo giá, không chỉ key `product:{id}`.

### 3.2. Ánh xạ phụ thuộc

~~~mermaid
flowchart LR
    D["Product P123 ở database"] --> E["ProductPriceChanged"]
    E --> P["product-price:tenant:42:P123"]
    E --> S["search:tenant:42:price-sort:*"]
    E --> C["category:tenant:42:*"]
    E --> H["HTTP/CDN response có giá"]
    P --> L["Caffeine L1 + Redis L2"]
    S --> L
    C --> L
~~~

Sơ đồ là mô hình ảnh hưởng, **không phải lệnh dùng wildcard xóa Redis trong production**. Tên key ở đây để minh họa sự phụ thuộc; key thực tế còn chứa phiên bản schema, locale, currency và phân vùng truy cập theo hợp đồng.

### 3.3. Nhiều cache key không suy ra trực tiếp từ một entity

Chi tiết sản phẩm thường có key xác định từ `productId`. Ngược lại, một sản phẩm có thể xuất hiện trong hàng nghìn **query-result cache** khác nhau:

~~~text
search:q=ssd:sort=priceAsc:page=0:locale=vi
search:q=ssd:sort=ratingDesc:page=2:locale=vi
category:storage:page=0:sort=popular
...
~~~

Một `ProductPriceChanged` không nhất thiết biết tất cả query mà sản phẩm đang tham gia. Có các chiến lược:

1. **Thu hẹp phạm vi cache:** chỉ cache truy vấn phổ biến, TTL ngắn hơn cho query động; tránh cố invalidation từng tổ hợp vô hạn.
2. **Dependency index/reverse index:** ghi nhận query key phụ thuộc entity, rồi evict key liên quan. Chi phí thêm là lưu/chăm sóc index, cập nhật khi key expire/evict và tránh index rác.
3. **Version/epoch theo miền:** cache key của các query chứa revision của catalog, category hoặc nhóm dữ liệu. Thay đổi revision tạo namespace mới; query cũ hết TTL và được dọn sau.
4. **Invalidation theo cache region:** xóa một nhóm cache nếu sự kiện hiếm, chi phí miss chấp nhận được và cách phân vùng rõ ràng.
5. **Chấp nhận stale có giới hạn:** TTL là đường dự phòng nếu không thể duy trì dependency hoàn chỉnh; phù hợp với dữ liệu hiển thị cho phép trễ.

**Trade-off:** key phiên bản theo toàn catalog rất dễ quản lý nhưng một thay đổi nhỏ có thể làm miss hàng loạt. Dependency index chính xác tiết kiệm miss hơn nhưng khó vận hành. Chọn dựa trên quy mô và mức đúng đắn yêu cầu.

## 4. Sự kiện phải bám vào thay đổi đã được commit

### 4.1. Sai lầm: phát trước khi transaction thành công

~~~mermaid
sequenceDiagram
    participant W as Write service
    participant D as Database
    participant B as Event consumer
    participant C as Cache
    W->>D: UPDATE product (chưa commit)
    W->>B: ProductPriceChanged (phát sớm)
    B->>C: Evict key
    B->>D: Đọc lại product
    D-->>B: Giá cũ đã commit
    B->>C: Put lại giá cũ
    W->>D: COMMIT giá mới
    Note over C: Cache có thể chứa giá cũ
~~~

Nếu giao dịch rollback, một event phát sớm còn mô tả thay đổi **không hề trở thành sự thật**. Vì vậy sự kiện dùng cho cache invalidation nên đại diện cho **thay đổi nghiệp vụ đã commit**.

Tuy nhiên, chỉ dời lệnh publish xuống sau commit trong code vẫn có một khoảng hở: database commit thành công rồi tiến trình crash **trước khi gửi event**, khiến sự kiện không được phát.

### 4.2. Ba cách phát sự kiện và độ tin cậy

| Cách | Điểm mạnh | Khoảng hở/rủi ro |
| --- | --- | --- |
| Gọi broker trực tiếp bên trong DB transaction | Code đơn giản, gửi sớm | Event có thể được nhận trước commit; DB rollback nhưng event vẫn tồn tại |
| Callback `AFTER_COMMIT`, ví dụ `@TransactionalEventListener` | Event chỉ được xử lý sau commit trong trường hợp thông thường | Process crash sau commit hoặc callback thất bại có thể mất event; không tạo độ bền cross-system |
| **Transactional outbox** | Ghi thay đổi nghiệp vụ và bản ghi outbox trong **cùng DB transaction**, sau đó relay | Cần worker/CDC, retry, idempotency và giám sát; vẫn có thể gửi trùng hoặc trễ |
| CDC từ transaction log | Có thể lấy thông tin commit theo luồng thay đổi bền | Cần vận hành CDC, ánh xạ thay đổi hàng thành sự kiện nghiệp vụ; thứ tự/phạm vi transaction cần hiểu rõ |

`@TransactionalEventListener(phase = AFTER_COMMIT)` hữu ích cho các phản ứng nội bộ có thể chịu mất sự kiện hoặc có cơ chế sửa sai. Nếu **không được bỏ lỡ** thông báo thay đổi quan trọng, một outbox hoặc cơ chế CDC có độ bền là lựa chọn đáng cân nhắc.

### 4.3. Transactional outbox ở mức khái niệm

~~~mermaid
sequenceDiagram
    participant W as Write service
    participant D as Database
    participant O as Outbox table
    participant R as Outbox relay
    participant B as Broker
    participant C as Cache consumer
    W->>D: Begin transaction
    W->>D: Update product, revision 11
    W->>O: Insert ProductPriceChanged revision 11
    W->>D: Commit cả thay đổi và outbox
    R->>O: Đọc event chưa phát
    R->>B: Publish event
    B->>C: Deliver
    C->>C: Invalidate các key liên quan
    C-->>B: Acknowledge theo cơ chế broker
    R->>O: Ghi nhận đã publish theo cơ chế relay
~~~

Hai lần ghi **sản phẩm + outbox** nằm trong **cùng transaction database**, nên không có trạng thái “DB đã commit nhưng không có bản ghi outbox” nếu transaction và các ràng buộc được triển khai đúng. Relay có thể crash sau khi gửi event nhưng trước khi ghi nhận đã gửi, làm event được gửi **lặp lại**; consumer phải idempotent.

Outbox không cam kết sự kiện đến tức thì: khi relay/broker/consumer bị nghẽn, dữ liệu cũ có thể tiếp tục được dùng trong thời gian trễ. Cần timeout, retry/backoff, dead-letter handling, cảnh báo backlog và có TTL làm giới hạn dự phòng khi nghiệp vụ cho phép.

## 5. Thiết kế event contract đủ dữ liệu để vô hiệu hóa đúng chỗ

Một sự kiện tối thiểu có thể là:

~~~json
{
  "eventId": "a96d2acb-2fb3-41bd-98b1-5b970fb3e2f4",
  "eventType": "ProductPriceChanged",
  "schemaVersion": 2,
  "aggregateType": "Product",
  "aggregateId": "P123",
  "tenantId": "42",
  "aggregateRevision": 11,
  "occurredAt": "2026-12-05T02:00:00Z",
  "affectedPriceSegments": ["retail", "vip"],
  "affectedCurrencies": ["VND"],
  "traceId": "tr-42-123"
}
~~~

Ví dụ là sự kiện minh họa, không phải một schema cố định cho mọi nghiệp vụ. Chọn field dựa trên nơi consumer cần tìm key, quyền truy cập và định dạng phiên bản.

| Field | Mục đích | Lưu ý |
| --- | --- | --- |
| `eventId` | Deduplication và truy vết delivery | Cần ID ổn định giữa các lần retry |
| `eventType` | Chọn rule invalidation phù hợp | Phân biệt sửa mô tả, giá, trạng thái publish, quyền |
| `schemaVersion` | Thay đổi event contract qua nhiều bản deploy | Consumer phải có cách tương thích/rollback |
| `aggregateId`, `tenantId` | Xác định entity và phạm vi key | Không tin tenant do client tùy ý gửi |
| `aggregateRevision` | Nhận biết thứ tự thay đổi của cùng entity | Cần revision tăng đơn điệu từ nguồn đáng tin |
| `occurredAt` | Quan sát độ trễ, đối chiếu thời gian | Thời gian máy phát có thể lệch; không dùng thay thế revision |
| `affected...` | Thu hẹp tập key cần xóa | Chỉ đưa dữ liệu thật sự cần; giới hạn PII và cardinality |
| `traceId` | Kết nối log/metrics qua producer và consumer | Không dùng như cache key hoặc ID duy nhất của thay đổi |

**Nên truyền mục tiêu invalidation thay vì toàn bộ dữ liệu nhạy cảm** nếu consumer chỉ cần xóa key. Event chứa giá trị mới phù hợp với chiến lược **update cache**, nhưng lúc đó phải thiết kế version ordering, validation và bảo vệ dữ liệu riêng nghiêm ngặt hơn.

### Thay đổi quan hệ cần old + new

Nếu sản phẩm chuyển từ danh mục **A** sang **B**, consumer có thể phải xóa cả:

~~~text
category:A:page:...
category:B:page:...
product:P123
search:... (những truy vấn bị ảnh hưởng)
~~~

Chỉ truyền danh mục mới B có thể bỏ sót cache danh sách A. Có thể đưa `oldCategoryId` và `newCategoryId` vào sự kiện từ transaction, hoặc dùng version theo region phù hợp. Event contract phải phản ánh **các phụ thuộc bị thay đổi**, không chỉ trạng thái sau cùng.

## 6. Chọn hành động khi nhận sự kiện

Có ba cách chính, với hậu quả khác nhau:

| Hành động | Luồng xử lý | Điểm mạnh | Giới hạn |
| --- | --- | --- | --- |
| **Evict/delete** | Xóa key; request sau sẽ miss và nạp | Đơn giản, không phải copy cả payload trong event | Có cold miss, stampede và race điền lại bản cũ |
| **Refresh/update** | Nạp lại hoặc ghi snapshot mới | Giảm miss sau update; dữ liệu mới sẵn sàng | Phải chống ghi đè ngược phiên bản, bảo đảm nguồn đã commit |
| **Versioned key/epoch** | Thay revision trong key hoặc namespace | Tránh request mới dùng bản sao version cũ | Cần xác định revision mới từ nguồn/kênh đáng tin; key cũ vẫn tốn chỗ đến lúc expire/cleanup |

Không phải event nào cũng phải cập nhật mọi bản sao. Nếu không thể xác định an toàn value mới từ event, **evict trước, nạp khi cần** thường đơn giản hơn. Nếu key rất nóng, có thể evict rồi prewarm phiên bản mới có kiểm soát, hoặc dùng cơ chế publish snapshot có revision.

### 6.1. Evict theo đúng cache key

Giả sử Spring Cache dùng:

~~~java
@Cacheable(
    cacheNames = "productDetails",
    key = "'v4:tenant:' + #tenantId + ':product:' + #productId"
)
public ProductSnapshot findProduct(String tenantId, String productId) {
    return repository.loadSnapshot(tenantId, productId);
}
~~~

Logical key tương ứng là:

~~~text
v4:tenant:42:product:P123
~~~

Consumer phải tính **đúng cùng logical key**. Với Spring Data Redis, tên cache có thể được dùng làm prefix cho physical Redis key; lệnh raw `DEL v4:tenant:42:product:P123` **không chắc xóa** entry thực tế `productDetails::v4:tenant:42:product:P123`. Cách an toàn là xóa qua **cùng CacheManager/Cache API** được cấu hình với key generator và prefix tương ứng, hoặc có một adapter thống nhất rõ physical key.

Không dùng pattern xóa rộng trên Redis sản xuất chỉ vì chưa biết key thực tế; phân biệt prefix, namespace version và tenant.

## 7. Invalidation nhiều tầng: Redis đã xóa chưa phải tất cả instance đã xóa

Luồng đọc phổ biến:

~~~text
Client / CDN
    |
    v
API instance #1 → Caffeine L1 #1
API instance #2 → Caffeine L1 #2
API instance #3 → Caffeine L1 #3
                    |
                    v
                Redis L2
                    |
                    v
              Database (source)
~~~

Redis là cache dùng chung; Caffeine nằm **trong heap từng JVM**. Xóa entry Redis không tự xóa những object cùng nghĩa đang nằm trong nhiều Caffeine. Những instance không nhận event sẽ chỉ bỏ bản cũ khi TTL/eviction tới hạn hoặc khi có cơ chế kiểm tra revision khác.

### 7.1. Hai phương án truyền invalidation

**Phương án A — fanout đến mọi instance cần xóa L1:**

1. Broker chuyển sự kiện đến bộ xử lý invalidation chung để xóa Redis L2.
2. Mỗi instance đang có L1 cần nhận một bản sao tín hiệu phù hợp và xóa local key.
3. Đo số instance đã áp dụng, xử lý instance offline và dùng TTL L1 ngắn làm dự phòng.

Một **consumer group chia việc** cho các instance chỉ khiến **một** instance trong group nhận mỗi event; không đủ để xóa L1 của **mọi** instance. Muốn broadcast phải dùng topology phân phối phù hợp (pub/sub, subscription độc lập, group riêng cho node hoặc một cơ chế version polling), đồng thời hiểu giới hạn khi node mất kết nối.

**Phương án B — dùng version/revision để xác minh bản local:**

1. Value L1 mang revision, trong khi một nguồn metadata tin cậy giữ revision hiệu lực.
2. Khi đọc, xác minh bản local còn hợp lệ theo policy; chỉ dùng khi revision không cũ hơn yêu cầu.
3. Event cập nhật watermark/revision; TTL ngắn giúp hạn chế stale khi tín hiệu chưa tới.

Phương án B có chi phí kiểm tra revision hoặc cần một nguồn revision đã được cập nhật đúng; nếu metadata nằm ở L1 và cũng stale, nó **không giải quyết** sự kiện bị mất.

### 7.2. CDN và browser cũng có thể giữ bản cũ

Một response HTTP được cache tại CDN có thể tồn tại ngoài Redis và Caffeine. Event xóa Redis không thay đổi TTL HTTP đã cấp trước đó. Nếu thay đổi trạng thái publish hoặc thông tin nhạy cảm, cần xem xét:

- URL phiên bản/content hash cho asset bất biến.
- CDN purge/tag invalidation theo khả năng của nhà cung cấp.
- HTTP `Cache-Control`, `Vary` và revalidation đúng scope.
- Không chia sẻ HTTP cache cho response cá nhân hóa hoặc chứa dữ liệu nhạy cảm nếu không có chính sách an toàn.

**Luôn vẽ đủ các tầng đang phục vụ request.** Nếu quên một tầng, “invalidation thành công” trong log backend vẫn có thể song song với việc người dùng nhận dữ liệu cũ.

## 8. Race khó nhất: loader đưa bản cũ trở lại sau khi cache bị xóa

Đặt tên race **read–invalidate–put**:

~~~mermaid
sequenceDiagram
    participant A as Request A
    participant D as Database
    participant W as Writer B
    participant C as Redis/Caffeine
    A->>C: GET P123 -> miss
    A->>D: Read P123
    D-->>A: revision 10 (đã đọc trước commit)
    W->>D: Commit revision 11
    W->>C: DEL P123
    Note over C: Key đã được xóa đúng lúc
    A->>C: PUT revision 10 với TTL mới
    Note over C: Bản cũ xuất hiện lại
~~~

Lệnh `DEL` **không** ngăn request A ghi bản revision 10 sau đó. Ngay cả khi tất cả consumer nhận event đúng một lần, race này vẫn xảy ra. Với Redis TTL 300 giây, việc điền lại có thể kéo dài một khoảng phục vụ stale ngoài dự kiến.

### 8.1. Các cách giảm hoặc ngăn race

1. **Giới hạn thời gian:** TTL ngắn làm giảm cửa sổ stale dự phòng nhưng không chứng minh đúng ngay sau commit.
2. **Versioned key:** request phải biết revision hiện hành (ví dụ `product:P123:rev:11`) trước khi tạo key; loader của revision 10 không thể ghi vào key revision 11. **Điều kiện:** nơi cung cấp revision không được stale trong phạm vi yêu cầu.
3. **Revision watermark/fencing:** sau commit, giữ **revision tối thiểu chấp nhận được** cho entity. Khi loader muốn publish, một thao tác nguyên tử ở điểm lưu phải từ chối snapshot có revision thấp hơn watermark và bảo đảm không có thao tác ghi cũ chen giữa bước kiểm tra và bước lưu.
4. **So sánh version ở tầng lưu:** không cho revision cũ ghi đè revision mới đã có trong cache. Nếu key đang trống sau `DEL`, riêng việc “so sánh với value hiện tại” chưa đủ; cần thêm watermark hoặc thiết kế namespace/revision.
5. **Serialization/invalidation theo entity:** điều phối thao tác nạp và update theo cùng khóa trong phạm vi cần thiết. Local lock chỉ bảo vệ một JVM; distributed lock còn phải xử lý hết hạn lease và stale writer.
6. **Đọc lại nguồn tại điểm quyết định:** với giá chốt đơn, số dư, quyền bị thu hồi hoặc tồn kho, không dựa vào invalidation bất đồng bộ để chứng minh bất biến giao dịch.

**Bài học cốt lõi:** xóa key và kiểm soát **ai được ghi lại key** là hai vấn đề khác nhau.

### 8.2. Phác thảo watermark có kiểm tra nguyên tử

~~~text
Writer sau commit:
    publish/record minimumRevision[P123] = 11
    invalidate cached P123

Loader đã đọc snapshot revision = 10:
    attempt publish P123 with revision 10
    atomic check: 10 < minimumRevision[P123] => reject
    reload from an adequately consistent source

Loader đã đọc snapshot revision = 11:
    atomic check: 11 >= minimumRevision[P123] => may publish
    atomic compare with any newer value before replacing
~~~

Đây là **một giao thức thiết kế**, không phải pseudo-transaction dùng trực tiếp trong Redis. Watermark update, invalidation và conditional write phải có thứ tự/atomicity được chứng minh theo hệ thống thực tế; event đến muộn vẫn tạo một cửa sổ trước khi watermark tới nơi. Nếu đọc từ replica đang lag, loader cần retry/đọc primary hoặc có cơ chế version check để không publish bản cũ.

## 9. Sự kiện có thể trễ, lặp, mất hoặc đảo thứ tự

Các hệ thống truyền sự kiện có nhiều ngữ nghĩa; không được coi mọi broker đều “exactly once đến mọi node”.

| Tình huống | Ví dụ | Cách thiết kế |
| --- | --- | --- |
| **Duplicate** | Relay gửi event, crash trước khi ghi nhận, rồi gửi lại | Consumer idempotent; dedup theo event ID hoặc xử lý lặp an toàn |
| **Out-of-order** | Revision 12 tới trước revision 11 | So sánh revision; không cập nhật value/watermark lùi |
| **Delay** | Broker backlog 20 giây | Đo commit → apply, TTL/freshness budget hoặc source check |
| **Lost signal** | Subscriber offline khi dùng pub/sub không bền | Durable subscription/replay, periodic reconciliation, TTL dự phòng |
| **Poison event** | Payload sai schema làm consumer lỗi liên tục | Validate, DLQ/quarantine, alert; không ack bỏ qua âm thầm |
| **Partial fanout** | Redis đã evict nhưng ba trong tám pod chưa nhận | Tách tracking L1/L2, retry/broadcast, version hoặc TTL local |
| **Old writer publishes late** | Loader revision 10 hoàn tất sau event 11 | Fence/conditional publish hoặc versioned key |

### 9.1. Idempotency đúng nghĩa

Với event chỉ yêu cầu **evict một key**, gọi evict hai lần thường an toàn về nội dung (nhưng tạo thêm miss). Với event chứa bản value mới, hai sự kiện đến sai thứ tự có thể làm cache lùi từ revision 12 về 11.

~~~text
on ProductChanged(event):
    validate schema, tenant and aggregate scope
    if update-cache mode:
        publish only when incoming revision is acceptable
    else if eviction mode:
        evict all affected logical keys
    record outcome for retry/observability
~~~

Không nên chỉ bỏ event vì `eventId` đã thấy rồi nếu lần xử lý trước **chưa áp dụng thành công** tới tất cả tầng. Deduplication phải gắn với trạng thái hoàn tất được định nghĩa rõ, hoặc dùng các thao tác idempotent có thể lặp an toàn.

### 9.2. Redis Pub/Sub, Streams và broker thông điệp

- **Redis Pub/Sub** phù hợp tín hiệu nhanh tới subscriber đang kết nối, nhưng không lưu bền để consumer offline tự replay; dùng làm kênh invalidation L1 phải có cơ chế bù khi mất kết nối.
- **Redis Streams** có log và cơ chế tiêu thụ/ack tùy cấu hình, có thể hỗ trợ replay và xử lý lại; retention, consumer groups, pending messages và thứ tự cần được vận hành rõ.
- **Kafka/RabbitMQ hoặc broker khác** có mô hình durable delivery/ack riêng; vẫn phải thiết kế retry, idempotency, partition ordering và cách truyền đến mọi L1 cần thông báo.

**Không nhầm consumer group với broadcast:** trong một nhóm các consumer chia sẻ xử lý, một event thường được giao cho **một** thành viên chịu trách nhiệm, không phải mọi API instance. Nếu mục tiêu là xóa Caffeine của mọi instance, topology truyền phải phản ánh mục tiêu đó.

## 10. Ví dụ Java/Spring: ghi nghiệp vụ và outbox cùng transaction

Ví dụ giả định một Spring Boot service dùng JPA, repository và outbox table đã được ứng dụng định nghĩa. Các loại như `ProductEntity` và `OutboxEvent` là domain types minh họa.

~~~java
import java.time.Instant;
import java.util.UUID;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class ProductCommandService {
    private final ProductRepository products;
    private final OutboxRepository outbox;

    ProductCommandService(ProductRepository products, OutboxRepository outbox) {
        this.products = products;
        this.outbox = outbox;
    }

    @Transactional
    public void changePrice(
        String tenantId, String productId, Money newPrice
    ) {
        ProductEntity product =
            products.findForUpdate(tenantId, productId).orElseThrow();

        product.changePrice(newPrice);
        products.flush(); // Revision/version mới phải được xác định tin cậy.

        outbox.save(new OutboxEvent(
            UUID.randomUUID().toString(),
            "ProductPriceChanged",
            tenantId,
            productId,
            product.getRevision(),
            Instant.now()
        ));
        // Transaction commit cả product update và outbox event.
    }
}
~~~

**Ràng buộc ví dụ:** `findForUpdate` phải cung cấp đúng cơ chế đồng thời theo model của ứng dụng; `flush` chỉ gửi SQL vào transaction, **không phải commit**. Nếu dùng JPA `@Version`, cần đảm bảo revision đã tăng và được quan sát đúng theo phiên bản provider. Trong thực tế event phải có schema payload/serialization ổn định và ràng buộc outbox, không chỉ một Java object tự động được gửi qua broker.

Outbox relay chạy riêng, đọc các bản ghi chưa phát và gửi message tới broker **sau khi transaction commit**, có retry/bảo vệ duplicate. Relay không nên đánh dấu hoàn tất trước khi đã xác nhận publish theo contract của broker. Nếu crash ở giữa, gửi lặp có thể xảy ra và consumer phải chịu được.

### 10.1. Ví dụ bảng outbox tối giản

~~~sql
CREATE TABLE outbox_events (
    event_id          VARCHAR(64) PRIMARY KEY,
    aggregate_type    VARCHAR(100) NOT NULL,
    aggregate_id      VARCHAR(128) NOT NULL,
    tenant_id         VARCHAR(128) NOT NULL,
    aggregate_revision BIGINT NOT NULL,
    event_type        VARCHAR(128) NOT NULL,
    payload_json      TEXT NOT NULL,
    created_at        TIMESTAMP NOT NULL,
    published_at      TIMESTAMP NULL
);
~~~

DDL mang tính minh họa, chưa có index, cơ chế claim batch, trạng thái retry, phân vùng dữ liệu, bảo mật hoặc retention. Một triển khai production cần quản lý việc nhiều relay cùng xử lý event, retry/backoff, outbox backlog và dọn event đã publish theo chính sách.

### 10.2. Khi nào callback sau commit là đủ?

Với cập nhật cache nhỏ nằm trong **cùng process** mà việc bỏ lỡ vẫn được bù bằng TTL ngắn, một listener như:

~~~java
@TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
public void on(ProductPriceChanged event) {
    localInvalidator.evict(event);
}
~~~

có thể hữu ích. Nhưng callback `AFTER_COMMIT` **không phải** bảo đảm thông điệp đến broker bền vững: process có thể crash sau DB commit trước callback, hoặc trong khi callback chạy. Cũng không nên tự giả định mọi transaction resource còn ở trạng thái cho phép ghi dữ liệu bền sau commit; nếu cần thao tác DB mới, phải xác định transaction mới phù hợp.

Đối với luồng cần đáng tin cậy giữa nhiều service, outbox/CDC thường giúp loại bỏ khoảng hở “commit DB nhưng không ghi nhận ý định phát event”.

## 11. Consumer Spring Cache: xóa đúng cache namespace ở L1/L2

Giả sử ứng dụng dùng hai `CacheManager` được cấu hình riêng: `localCacheManager` quản lý Caffeine và `sharedCacheManager` quản lý Redis. Một consumer có thể dùng chính API cache để evict logical key:

~~~java
import org.springframework.cache.Cache;
import org.springframework.cache.CacheManager;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Component;

@Component
class ProductInvalidationHandler {
    private final CacheManager local;
    private final CacheManager shared;

    ProductInvalidationHandler(
        @Qualifier("localCacheManager") CacheManager local,
        @Qualifier("sharedCacheManager") CacheManager shared
    ) {
        this.local = local;
        this.shared = shared;
    }

    void onProductChanged(ProductChanged event) {
        String key = "v4:tenant:" + event.tenantId()
            + ":product:" + event.productId();

        evict(local, "productDetails", key);
        evict(shared, "productDetails", key);
    }

    private static void evict(CacheManager manager, String cacheName, String key) {
        Cache cache = manager.getCache(cacheName);
        if (cache != null) {
            cache.evict(key);
        } else {
            throw new IllegalStateException("Missing cache: " + cacheName);
        }
    }
}
~~~

Đây là **ví dụ về adapter invalidation**, chưa bao gồm subscription, retry, idempotency, version fencing và transactional outbox relay. `ProductChanged` phải là event class do ứng dụng định nghĩa; cấu hình Spring phải thực sự có hai CacheManager đúng qualifier, đúng key generation và serialization.

**Hai giới hạn không được bỏ qua:**

1. Lời gọi `evict(local, ...)` chỉ xóa Caffeine **của JVM đang chạy consumer**. Phải phân phối sự kiện cho mọi JVM cần xóa local, hoặc dùng cơ chế kiểm tra version.
2. `evict(shared, ...)` xóa entry Redis được quản lý bởi **Redis CacheManager đó**; tên cache/prefix/logical key phải khớp code `@Cacheable` thực tế. Đừng tự suy physical Redis key từ tên method.

### Không nhầm `@CacheEvict` với “đã xử lý xong giao dịch”

~~~java
@CacheEvict(cacheNames = "productDetails", key = "...")
public void updateProduct(...) { ... }
~~~

Annotation này có thể yêu cầu evict sau khi method trả về thành công theo cơ chế proxy. Nếu method chạy trong transaction, **“method trả về” và “DB commit thành công” không nhất thiết trùng nhau** trong mọi cấu hình thứ tự interceptor/transaction. Cần thử nghiệm rõ thời điểm commit, rollback và tương tác giữa các proxy; đối với phân phối liên service đáng tin, dùng sự kiện từ transaction/outbox.

## 12. Khi invalidation thất bại: cơ chế phục hồi và giới hạn độ cũ

Một hệ thống chỉ dựa vào event sẽ có rủi ro nếu kênh truyền ngừng hoạt động. Hợp đồng cần quy định **trường hợp nào được tiếp tục dùng bản cũ và trong bao lâu**.

### 12.1. Defense in depth

| Lớp bảo vệ | Cách giúp hệ thống | Điều cần kiểm tra |
| --- | --- | --- |
| **TTL hữu hạn** | Giới hạn thời gian entry được sử dụng theo policy khi event mất | Tính **độ tuổi nguồn** qua nhiều tầng; đừng gia hạn TTL từ bản cũ |
| **Event retry / DLQ** | Khôi phục lỗi xử lý tạm thời, không âm thầm bỏ sự kiện | Poison event và backlog không tăng vô hạn |
| **Durable event log / outbox** | Phát lại khi consumer offline | Cursor, offset, retention, idempotency |
| **Reconciliation định kỳ** | So revision cache với nguồn, phát hiện sự kiện bị bỏ sót | Có budget tải và phạm vi quét thực tế |
| **Version watermark / conditional write** | Chặn loader cũ điền lại cache sau invalidation | Atomicity, event ordering và nguồn revision đáng tin |
| **Fallback đến nguồn** | Lấy phiên bản mới khi không tin cache | Source QPS, timeout, circuit breaker, khả năng chịu tải |
| **Hard consistency check** | Xác nhận giao dịch ở nguồn chân lý khi bắt buộc | Không được bypass kiểm tra vì cache hit |

Trong cache nhiều tầng, **TTL của từng tầng không tự cộng thành một bảo đảm đơn giản**. Nếu Redis còn 1 giây trước khi hết hạn mà Caffeine nạp bản đó rồi đặt TTL mới 30 giây, dữ liệu có thể được phục vụ lâu hơn deadline nguồn. Với freshness budget nghiêm ngặt, giữ `sourceReadAt`/`freshUntil` hoặc revision và tính thời gian còn lại khi chuyển tầng.

### 12.2. Đừng biến lỗi hệ thống thành “không có dữ liệu”

Nếu consumer không thể đọc DB lúc refresh, không tự điền `notFound` vào cache trừ khi có một câu trả lời **không tồn tại** được xác minh và chính sách negative caching phù hợp. Timeout, 5xx và mất kết nối không đồng nghĩa entity đã bị xóa. Cũng không trả bản cũ trong đường quyết định bảo mật/giao dịch khi nghiệp vụ cấm stale.

### 12.3. Phục hồi từ missed event

Một quy trình vận hành:

1. Phát hiện consumer chậm hoặc bị ngắt qua **event lag**, backlog, retry và DLQ.
2. Khôi phục subscription/cursor và replay trong giới hạn retention.
3. Áp dụng event bằng thao tác idempotent; bảo vệ revision để event cũ không làm dữ liệu mới bị ghi lùi.
4. Nếu khoảng mất vượt retention, chạy **reconciliation** theo miền dữ liệu hoặc chuyển namespace version có kiểm soát.
5. Quan sát data age và kết quả đối chiếu với nguồn trước khi coi quá trình phục hồi là hoàn tất.

Nếu không có durable log, chỉ dựa vào Redis Pub/Sub khi pod offline sẽ không thể replay thông báo đã mất. Khi đó TTL/reconciliation/version là tuyến phục hồi thực tế.

## 13. Đo độ trễ lan truyền invalidation và độ mới của dữ liệu

**Evict thành công** là một thao tác kỹ thuật; **người dùng ngừng nhìn thấy bản cũ** mới là kết quả nghiệp vụ. Để đánh giá, cần quan sát cả hai.

### 13.1. Các mốc thời gian nên ghi nhận

~~~text
t0: DB transaction commit revision mới
t1: outbox event được relay publish
t2: broker chuyển cho consumer
t3: Redis L2 evict / cập nhật revision
t4: mọi L1 đã áp dụng hoặc hết hạn theo policy
t5: lần kiểm tra request cho thấy không còn bản cũ được phục vụ
~~~

Các độ trễ cần xem:

- **Publish lag:** `t1 - t0` — đo khoảng commit tới event ra broker.
- **Consume lag:** `t2 - t1` — đo backlog/broker và consumer.
- **Apply lag:** `t3 - t2` — đo xử lý invalidation tại Redis.
- **Propagation lag:** khoảng thời gian đến khi **mọi tầng liên quan** không dùng bản cũ.
- **Observed stale window:** từ lúc commit đến lần cuối thấy bản cũ theo mẫu đo, hoặc độ tuổi bản sao khi trả.

Mốc `t4` và `t5` khó xác định chính xác nếu hệ thống không có ACK/epoch/revision và không thể quan sát mọi client. Cần nêu rõ phương pháp đo, cỡ mẫu, vùng và tính bất định. Khi đồng hồ giữa máy có thể lệch, ưu tiên timestamp cùng hệ quy chiếu, đo monotonic duration tại chặng có thể hoặc hiệu chỉnh skew.

### 13.2. Metrics và dashboard tối thiểu

| Metric | Cách phân tích |
| --- | --- |
| Outbox backlog, oldest pending age | Có event commit lâu mà chưa publish không? |
| Publish success/retry/failure | Relay có gửi lặp, thất bại hoặc ngừng tiến triển? |
| Broker lag và consumer processing latency (p50/p95/p99) | Event đến muộn ở đâu? |
| Invalidation success/error theo cache/tầng | Redis và L1 có xử lý thành công không? |
| Event duplicate/out-of-order/rejected version | Consumer có đúng idempotency và version policy không? |
| Count key invalidated/event | Có sự kiện làm purge quá rộng, gây stampede không? |
| Cache hit/miss, reload QPS, load latency | Invalidation có tăng tải DB hoặc làm p99 xấu đi không? |
| Revision mismatch / stale serve age | Cache có phục vụ dữ liệu cũ vượt budget không? |
| Redis memory/eviction, Caffeine heap/GC | Quá trình refresh/prewarm có tăng footprint và GC không? |
| DLQ size, replay attempts, reconciliation drift | Có bị mất tín hiệu hoặc không thể hồi phục không? |

**Không gắn `productId`, email, user ID hoặc mọi key vào label metrics có cardinality vô hạn.** Có thể dùng nhóm cache, event type, tenant tier, shard, khu vực và trace sampling để vẫn truy tìm được vấn đề.

### 13.3. Một SLO mẫu

Đối với mô tả sản phẩm cho phép trễ, một SLO **minh họa** có thể là:

> Sau commit, 99% sự kiện `ProductDescriptionChanged` được áp dụng tại Redis trong 5 giây; các API instance ngừng phục vụ revision cũ trong 30 giây, đo theo phương pháp kiểm thử đã định.

SLO này phải được xác nhận từ nhu cầu nghiệp vụ và cách đo. Nếu yêu cầu **không request nào** được đọc quyền đã thu hồi sau commit, SLO theo phân vị 99% là không đủ; điểm quyết định quyền phải dùng cơ chế kiểm tra nhất quán hơn cache invalidation bất đồng bộ.

## 14. Kiểm thử các tình huống dễ làm mất tính đúng đắn

Không chỉ test “có gọi `evict` hay không”. Phải kiểm tra **nội dung quan sát được** và các đường không thành công.

| Kịch bản | Cách thử | Kỳ vọng |
| --- | --- | --- |
| Update thành công | Commit revision 11 rồi phát event | Những cache phụ thuộc được evict hoặc chuyển revision theo hợp đồng |
| DB rollback | Gây lỗi sau khi sửa entity nhưng trước commit | Không phát event “đã commit”, không coi dữ liệu chưa commit là nguồn mới |
| Crash sau commit trước publish | Tắt write service ngay sau commit | Outbox còn event và relay khác phát được sau khôi phục |
| Consumer nhận lặp | Gửi cùng `eventId` hai hoặc nhiều lần | Không làm cache lùi revision hoặc tạo side effect hỏng |
| Out-of-order | Gửi revision 12 rồi 11 | Không ghi snapshot revision 11 đè bản 12 |
| Đọc–evict–put race | Cho loader giữ revision 10, commit 11, evict, sau đó loader 10 put | Không còn bản cũ vượt policy; fencing/version hoặc một kế hoạch stale rõ |
| Consumer mất mạng | Ngắt một pod L1 trong lúc phát event | TTL/version/reconciliation xử lý sự kiện bị bỏ lỡ theo hợp đồng |
| Redis outage | Ngắt cache L2 khi invalidation tới | Retry/backpressure, fallback có giới hạn, không báo “đã hoàn tất” sai |
| Thay category A → B | Commit chuyển sản phẩm từ A sang B | Key của cả danh sách A và B được cập nhật/evict |
| Update giá theo tenant | Gửi event tenant 42, product P123 | Không evict nhầm hoặc trả nhầm dữ liệu của tenant khác |
| Purge query cache diện rộng | Thay đổi một sản phẩm được index trong nhiều truy vấn | Kiểm tra QPS và p99, không gây thundering herd |
| Đọc qua HTTP/CDN | Thay đổi dữ liệu đã cache ở edge | Backend evict chưa đủ; policy CDN cũng phản ánh dữ liệu mới |

### 14.1. Test tích hợp race với latch

Một mẫu test tư duy:

~~~text
1. Database đang ở product revision 10.
2. Request A miss cache và bắt đầu load revision 10.
3. Test dùng latch để tạm dừng A trước khi put.
4. Writer B commit revision 11; event invalidates key.
5. Mở latch để A cố put revision 10.
6. Request C đọc cùng key.
7. Kiểm tra C không nhìn thấy revision 10 nếu hợp đồng cấm stale.
~~~

Nếu triển khai chỉ dùng `cache.evict` mà không có version/fence, bài test này **có thể thất bại** và đó là phát hiện đúng. Đừng sửa test bằng sleep ngẫu nhiên; dùng latch/đồng bộ rõ thời điểm race.

### 14.2. Event fanout test

Với ba API instances và Redis shared:

1. Warm cùng key ở Caffeine của cả ba instance và Redis.
2. Commit revision mới rồi phát sự kiện.
3. Xác minh mỗi instance đã evict hoặc từ chối revision cũ trong giới hạn đã cam kết.
4. Ngắt instance thứ ba khi phát event, sau đó kết nối lại.
5. Kiểm tra đường replay/version/TTL tránh trả dữ liệu cũ quá thời hạn cho phép.

Đừng lấy kết quả kiểm tra trên một JVM rồi suy ra hệ thống phân tán cũng đúng.

## 15. Chọn chiến lược theo mức rủi ro của nghiệp vụ

### Tình huống A: tên sản phẩm sửa vài lần mỗi tuần

**Hướng thiết kế:** cache chi tiết sản phẩm theo tenant/locale, TTL có giới hạn; `ProductDescriptionChanged` sau commit evict Redis và phát fanout tới Caffeine; query cache có TTL/region invalidation phù hợp. Khi event lỗi, TTL giúp hạn chế thời gian stale trong phạm vi được phép.

**Vì sao:** dữ liệu đọc nhiều, thay đổi ít và cho phép một khoảng trễ hiển thị. Invalidation giúp giảm stale nhưng không cần bảo đảm giao dịch ở mọi request.

### Tình huống B: giá ưu đãi áp dụng đúng 09:00

**Hướng thiết kế:** publish lịch giá và version/hiệu lực rõ ràng; đảm bảo cache không dùng giá vượt qua thời điểm chuyển đổi; xử lý event và race giữa loader với writer; khi tạo đơn, xác nhận giá hợp lệ ở nguồn/transaction.

**Vì sao:** event có thể đến trễ; không được lấy sự kiện bất đồng bộ làm bằng chứng giá chốt đơn luôn chính xác.

### Tình huống C: thu hồi quyền truy cập ngay lập tức

**Hướng thiết kế:** điểm quyết định quyền sử dụng nguồn nhất quán hoặc token/revision/deny-list có bảo đảm phù hợp, cùng cơ chế vô hiệu hóa phiên và chính sách token. Event-driven invalidation có thể hỗ trợ giảm thời gian đồng bộ ở các cache, nhưng nếu yêu cầu không chấp nhận cửa sổ stale, **không chỉ dựa vào event và TTL**.

**Vì sao:** tác động của lỗi nghiêm trọng hơn tối ưu latency. Một consumer offline hoặc event trễ không được khiến người đã mất quyền tiếp tục truy cập dữ liệu.

### Tình huống D: dashboard tổng hợp nhiều bảng

**Hướng thiết kế:** dùng event để đánh dấu nhóm dashboard “dirty” rồi làm mới tập trung/precompute, kết hợp TTL và revision. Tránh mỗi update làm purge hàng triệu query key, gây bão truy vấn DB.

**Vì sao:** dependency fanout lớn; gom/coalesce sự kiện theo region và refresh theo batch có thể kiểm soát tải tốt hơn evict từng key tùy ý.

## 16. Bài thực hành: thiết kế event-driven invalidation cho catalog phân tán

Hệ thống giả định:

- **Caffeine L1** trên sáu instance Spring Boot; TTL 20 giây.
- **Redis L2** dùng chung; TTL 180 giây.
- **PostgreSQL** lưu catalog và lịch giá, là nguồn chân lý.
- Trang chi tiết và tìm kiếm được cache theo tenant, locale, currency và nhóm giá.
- Người vận hành thay giá sản phẩm `P123` lúc 09:00; sản phẩm cũng có thể chuyển danh mục A → B.
- Nghiệp vụ cho phép giá **hiển thị** cũ tối đa 30 giây, nhưng giá **chốt đơn** phải được xác nhận tại điểm giao dịch.

### Nhiệm vụ 1: lập bảng ảnh hưởng

Hãy ghi lại với mỗi sự kiện `ProductPriceChanged`, `ProductCategoryChanged`, `ProductUnpublished`:

| Cột cần điền | Câu hỏi phải trả lời |
| --- | --- |
| Source transaction | Giao dịch nào và khi nào được xem là commit? |
| Event contract | Event ID, revision, tenant, old/new metadata và schema nào cần truyền? |
| Affected cache | Cache chi tiết, query, danh mục, Caffeine, Redis, CDN nào cần vô hiệu hóa? |
| Logical key | Key có đủ tenant/locale/currency/segment và version không? |
| Delivery | Consumer nào xóa Redis và làm sao mọi instance L1 nhận tín hiệu? |
| Race handling | Loader cũ có thể điền lại sau evict không, chặn bằng cơ chế gì? |
| Failure fallback | Event trễ/mất, consumer offline và DB outage được xử lý thế nào? |
| Observable outcome | Khi nào và bằng số liệu nào biết người dùng ngừng thấy bản cũ? |

### Nhiệm vụ 2: dựng outbox + consumer

1. Trong một DB transaction, thay đổi giá và insert outbox record chứa revision mới.
2. Dùng relay publish sau commit với retry/backoff và đánh dấu event đã gửi theo cơ chế an toàn.
3. Consumer evict cache L2 Redis theo **đúng logical key**; L1 Caffeine cần fanout hoặc revision validation.
4. Thêm xử lý duplicate/out-of-order, sự kiện poison, DLQ và replay.
5. Nếu cần cập nhật snapshot thay vì evict, thêm kiểm tra revision có atomicity phù hợp để bản cũ không ghi đè bản mới.

### Nhiệm vụ 3: mô phỏng sự cố

- Cho loader revision 10 dừng trước put, sau đó writer commit revision 11 và consumer evict; khôi phục loader, kiểm tra cache không quay về revision 10 ngoài chính sách cho phép.
- Cho một trong sáu API instance offline trong lúc sự kiện được phát; kiểm tra cách nó bỏ L1 cũ khi trở lại.
- Cho relay crash giữa publish và ack; bảo đảm consumer chịu được event được gửi lặp.
- Cho event sửa danh mục chỉ chứa `newCategoryId`; xác định key nào của danh mục cũ có thể bị bỏ sót.
- Cho 1.000 request cùng miss sau khi xóa hot key, đo số lần nạp nguồn và p99 để thiết kế single-flight/bounded loading.

### Nhiệm vụ 4: đo hiệu quả

So sánh hai cấu hình:

- **Chỉ TTL:** L1 20 giây, L2 180 giây.
- **TTL + event:** giữ TTL dự phòng, dùng outbox/consumer invalidation, version chống stale write.

Đo **commit → invalidation lag (p95/p99)**, stale read/revision mismatch, hit ratio L1/L2, DB QPS, latency API, outbox backlog, consumer errors, Redis memory và eviction. Kết quả tốt phải đồng thời giảm dữ liệu cũ **mà không gây tải nguồn hoặc độ trễ không kiểm soát**.

### Câu hỏi tự kiểm tra

1. Vì sao xóa Redis L2 không đủ để bảo đảm mọi instance Caffeine L1 đã ngừng trả dữ liệu cũ?
2. Vì sao `@TransactionalEventListener(AFTER_COMMIT)` vẫn có thể mất event khi service crash, và outbox giải quyết khoảng hở nào?
3. Nếu revision 12 được nhận trước revision 11, consumer nào cần kiểm tra revision và ở thời điểm nào?
4. Vì sao `DEL key` có thể thành công nhưng một loader vẫn đưa bản cũ vào lại ngay sau đó?
5. Khi một sản phẩm chuyển danh mục A → B, chỉ invalidation danh mục B gây lỗi gì?
6. Tại sao một consumer group chia message cho sáu pod không mặc định tạo broadcast invalidation cho cả sáu cache local?
7. Trong nghiệp vụ thu hồi quyền truy cập không cho phép stale, vì sao event + TTL chưa đủ?

**Tiêu chí hoàn thành:** bạn mô tả được **một thay đổi đã commit dẫn tới các thao tác vô hiệu hóa đúng key ở đúng tầng**, biết rõ độ tin cậy truyền sự kiện, cách xử lý race và ngữ nghĩa nhất quán; chứng minh kết quả qua revision, data age, propagation lag và tải nguồn. Đó là cách kết hợp event-driven invalidation với TTL, cache key, Caffeine, Redis và Spring Cache để hệ thống **DATA_CACHING** nhanh mà vẫn đúng, mới và vận hành được.
