# Kết hợp vô hiệu hóa chủ động với TTL dự phòng

> **Học phần:** DATA_CACHING · **Chương:** Vô hiệu hóa

Một hệ thống cache thường có hai nhu cầu tưởng như mâu thuẫn: **trả kết quả nhanh** khi dữ liệu không đổi, nhưng **ngừng trả bản cũ sớm** khi nguồn vừa thay đổi. Nếu chỉ dựa vào TTL, bản sao có thể tiếp tục tồn tại nhiều phút sau lúc database commit. Nếu chỉ dựa vào sự kiện xóa cache, một thông điệp bị mất, consumer bị tắt hoặc một instance không nhận invalidation có thể giữ dữ liệu cũ rất lâu. Vì vậy, nhiều hệ thống dùng đồng thời **vô hiệu hóa chủ động** (*active/event-driven invalidation*) và **TTL dự phòng** (*time-to-live safety net*).

Ý tưởng chủ đạo:

> **Mutation đã commit → chủ động vô hiệu hóa các cache phụ thuộc. Nếu thông báo không đến hoặc đường xóa gặp sự cố, TTL cố định giúp entry cũ cuối cùng hết hạn; nhưng TTL không thay thế tính đúng đắn của nguồn, quyền truy cập hay cơ chế chống race.**

Bài học thuộc **DATA_CACHING**, module về thiết kế cache nhằm giảm độ trễ và tải nguồn mà vẫn kiểm soát tính đúng đắn, độ mới, dung lượng. Chúng ta sẽ thiết kế kết hợp này cho cache-aside, cache phân tán và cache nhiều tầng; liên hệ Caffeine, Redis, Spring Cache, tránh cache stampede khi entry hết hạn, rồi đo tác dụng bằng số liệu vận hành.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Nêu rõ vai trò khác nhau của **invalidation chủ động**, **TTL**, **eviction** và **kiểm tra version/generation**.
2. Vẽ dòng thời gian từ DB commit đến khi mọi lớp cache ngừng dùng bản cũ, bao gồm trường hợp thông báo thất lạc.
3. Chọn TTL dự phòng dựa trên ngân sách độ cũ, độ trễ invalidation, hit ratio, tải nguồn và bộ nhớ.
4. Thiết kế invalidation sau commit qua Spring event hoặc transactional outbox với các giới hạn đúng đắn.
5. Chỉ ra những race như **stale fill after delete** và **refresh cũ ghi đè bản mới**, cùng cơ chế giảm rủi ro.
6. Bảo vệ object, query, page, collection, negative cache và các tầng Caffeine/Redis khác nhau.
7. Đặt bài kiểm thử và metrics chứng minh hệ thống không chỉ nhanh mà còn tuân thủ yêu cầu freshness.

## 2. Vì sao cần kết hợp hai cơ chế?

Xét một entry:

~~~text
Key:    catalog:prod:product-public:v3:tenant=17:id=735
Value:  {id:735, name:"Bàn phím cơ", price:1200000}
TTL:    10 phút kể từ lần nạp
~~~

Lúc 09:00, entry được tạo từ nguồn có giá 1.200.000. Lúc 09:02, database commit giá 1.100.000. Có ba tình huống:

| Thiết kế | Điều có thể xảy ra | Hệ quả |
| --- | --- | --- |
| **Chỉ TTL** | Entry cũ vẫn được dùng đến khi hết hạn hoặc bị eviction | Có thể trả giá cũ gần 8 phút nữa |
| **Chỉ invalidation** | Sự kiện đến kịp thì xóa; nếu thông báo mất và không có expiry, key có thể sống vô hạn | Một lỗi phân phối có thể kéo dài stale không giới hạn |
| **Invalidation + TTL dự phòng** | Thường evict sớm ngay khi nhận mutation; nếu mất sự kiện, entry vẫn tự hết hạn | Giảm cửa sổ stale thông thường và tránh giữ bản sao vô thời hạn |

Ví dụ timeline:

~~~text
09:00                  09:02        09:02:00.120          09:10
  |----------------------|----------------|-------------------|
  Cache nạp A         DB commit B    Evict chủ động      TTL của A
                          |             |
                          |<-- 120ms -->|  tình huống thông báo đến bình thường
                          |
                          +----------------------------> nếu bỏ lỡ evict:
                                                         A chỉ hết hạn do TTL
~~~

Trong điều kiện bình thường, invalidation làm cửa sổ stale ngắn. TTL là **lưới an toàn cho việc bỏ sót invalidation**, không phải giấy phép trả dữ liệu sai trong suốt thời hạn đó.

### 2.1. Những giới hạn phải nói chính xác

- TTL `expire-after-write` giới hạn **tuổi entry tính từ lần nạp/ghi cache**, không tự bảo đảm tối đa bao nhiêu giây sau DB commit mọi request đều thấy giá mới.
- Khi key hết hạn, lần đọc nguồn tiếp theo phải **thực sự thấy dữ liệu đúng**. Nếu nguồn là replica lag hoặc logic load sai, có thể tái nạp bản cũ với TTL mới.
- Nếu một loader đã đọc snapshot cũ rồi SET sau invalidation, entry vừa ghi lại có TTL mới, dù giá trị đã lỗi thời. Khi ấy “TTL còn 10 phút” không thể dùng để chứng minh độ mới sau commit.
- Nếu dùng `expire-after-access`, truy cập liên tục có thể gia hạn tuổi sống; không dùng riêng cơ chế đó làm safety net cố định theo lần nạp.
- Eviction do thiếu bộ nhớ cũng làm cache miss, nhưng **không có thời điểm dự đoán được**, nên không phải cơ chế freshness có thể cam kết.
- Với serve-stale/SWR/SIE, thời gian **thực sự được trả stale** còn phụ thuộc deadline logic; không nên tự ý kéo dài sau hard cutoff.

## 3. Định nghĩa “hợp lệ” trước khi đặt TTL

Để biết cần invalidation khi nào, hãy mô tả hợp đồng của cache entry:

| Thuộc tính | Ví dụ | Câu hỏi |
| --- | --- | --- |
| Đơn vị cache | `ProductPublicView` theo ID | Cache object, query, page hay tập hợp? |
| Phạm vi | Tenant 17, locale vi | Người dùng nào được phép chia sẻ cùng value? |
| Schema | `product-public:v3` | Reader có hiểu value/serializer hiện hành không? |
| Nguồn chuẩn | PostgreSQL primary hoặc service có thẩm quyền | Ai quyết định giá trị mới nhất? |
| Phụ thuộc | Bảng product, promotion, config | Mutation nào làm DTO khác đi? |
| Độ mới | Có thể chậm 5 giây hay phải cập nhật ngay? | Mức stale nào nghiệp vụ cho phép? |
| TTL dự phòng | 2 phút, expire-after-write | Nếu event mất, bao lâu entry hiện tại tự bị loại? |
| Invalidation | Evict theo product ID sau commit | Còn query/page/count nào phụ thuộc không? |
| Chống race | Source version hoặc generation | Loader cũ ghi trễ có bị từ chối không? |

**Tính hợp lệ là theo request**, không chỉ theo sự tồn tại của key. Một cache có chứa dữ liệu tenant A không được trả cho tenant B; một entry đã bị thu hồi quyền không thể tiếp tục được dùng chỉ vì TTL còn dài. Với quyền truy cập hoặc giao dịch cần nhất quán mạnh, TTL + event bất đồng bộ có thể **không đủ**; phải dùng kiểm tra nguồn/phiên bản có bảo đảm phù hợp hoặc không cache đường quyết định đó.

### 3.1. Phân biệt bốn cơ chế

| Cơ chế | Tác nhân | Điều giải quyết | Không giải quyết |
| --- | --- | --- | --- |
| Invalidation chủ động | Mutation/event/command | Biết có thay đổi thì ngừng dùng bản cũ sớm | Có thể mất/trễ event; race loader |
| TTL / expiration | Thời gian theo chính sách | Entry cuối cùng hết hạn dù không có event | Không nhận biết thay đổi tức thì; không bảo đảm nguồn đọc mới |
| Eviction | Giới hạn cache memory | Giữ cache trong ngân sách dung lượng | Không thể dự đoán độ mới |
| Source version/generation | Phiên bản được cấp có thẩm quyền | Ngăn dùng thế hệ cũ/ghi lùi và hỗ trợ invalidation nhóm | Vẫn phải bảo đảm version được đọc/ghi đúng, đồng bộ giữa instance |

## 4. Luồng chuẩn: ghi nguồn, invalidation chủ động, TTL làm lưới an toàn

~~~mermaid
sequenceDiagram
    participant Client
    participant Command as Command service
    participant DB as Source DB
    participant Event as Outbox / broker
    participant Consumer as Invalidation consumer
    participant Cache as Redis/Caffeine
    Client->>Command: Cập nhật sản phẩm 735
    Command->>DB: Transaction cập nhật nguồn + ghi event intent
    DB-->>Command: Commit thành công
    Command-->>Client: ACK theo hợp đồng API
    Event-->>Consumer: ProductChanged(735, version=208)
    Consumer->>Cache: Evict key / bump generation
    Note over Cache: Entry còn sót vẫn có TTL dự phòng
    Consumer-->>Event: ACK sau xử lý theo cơ chế delivery
~~~

Sơ đồ biểu diễn **một thiết kế dùng outbox**: event được lưu bền vững cùng transaction nguồn, publisher đưa event ra broker sau commit; các mũi tên được rút gọn để tập trung vào invalidation. Không có giao dịch nguyên tử tự động giữa PostgreSQL và mọi Caffeine/Redis cache. Trong ứng dụng nhỏ có thể evict trực tiếp sau commit nhưng phải biết giới hạn mất sự kiện khi process chết.

### 4.1. Vì sao evict trước commit có thể sai?

~~~text
t0: Transaction đổi A -> B bắt đầu, chưa commit.
t1: Writer evict A khỏi cache.
t2: Reader cache miss, query DB vẫn thấy A.
t3: Reader ghi A trở lại cache với TTL mới.
t4: Writer commit B.
=> Cache có A sau khi nguồn đã commit B.
~~~

Với cache-aside dựa trên DB, invalidation thường nên gắn với **commit thành công**. Nếu transaction rollback, không được đối xử như thay đổi đã có hiệu lực. Tuy nhiên, invalidation sau commit **chưa loại bỏ mọi race**.

### 4.2. Evict sau commit vẫn có thể bị nạp lại bản cũ

~~~text
Reader R                           Writer W
---------------------------------- --------------------------------
GET cache: miss
Đọc A từ DB (snapshot cũ)
                                   Commit B
                                   DEL key
R tiếp tục và SET key = A (TTL 120s)
Request kế tiếp hit A
~~~

Đây là **stale fill after invalidation**. TTL 120 giây chỉ làm A cuối cùng hết hạn, nhưng request có thể thấy A rất lâu so với nhu cầu “đọc sau commit phải thấy B”.

Các hướng xử lý nếu freshness chặt:

1. **Key theo generation:** loader bắt đầu với `g=19`, writer nâng `g=20` sau commit; request mới chỉ đọc `g=20`. Loader cũ ghi `g=19` không thể đầu độc key mới nếu mọi reader dùng generation hiện hành.
2. **Source version + conditional put:** value gắn version nguồn; thao tác ghi cache so sánh version/generation nguyên tử và từ chối bản cũ ghi đè bản mới.
3. **Phối hợp loader và writer theo key:** đồng bộ hoặc khóa có fencing, timeout và failure policy; phải phân biệt lock trong một JVM với khóa xuyên instance.
4. **Đọc xác minh tại nguồn:** khi cần bảo đảm mạnh, cache hit phải được kiểm tra hoặc bỏ qua cache trong đường quan trọng.

Chỉ đặt `@CacheEvict` hoặc `DEL` vào đường ghi không tự chứng minh request sau commit luôn mới.

## 5. Chọn TTL dự phòng theo ngân sách độ cũ

TTL không nên chọn bằng cảm tính “ngắn thì đúng, dài thì nhanh”. Hãy bắt đầu từ **ngưỡng sai lệch nghiệp vụ** và đặc trưng workload:

| Dữ liệu | Thay đổi/độ nhạy | TTL dự phòng minh họa | Invalidation đề xuất |
| --- | --- | --- | --- |
| Danh mục công khai | Ít thay đổi, chấp nhận stale vừa phải | 5–15 phút | Event theo danh mục; TTL bảo vệ sự kiện thất lạc |
| Metadata sản phẩm | Cập nhật vừa, yêu cầu hiển thị khá mới | 1–5 phút | Evict object sau commit và nhóm phụ thuộc |
| Giá hiển thị theo chương trình | Thay đổi có giờ hiệu lực | Ngắn theo ngân sách, có thể không đủ | Invalidation đúng thời điểm + kiểm tra phiên bản/nguồn nếu cần |
| Kết quả tìm kiếm nhiều filter | Query đắt, nhiều key | 30–120 giây | TTL ngắn, group generation nếu khả thi |
| Negative cache ID không tồn tại | Có thể được tạo mới bất cứ lúc nào | Vài giây đến vài chục giây | Evict sentinel sau create/restore |
| Quyền truy cập, khóa tài khoản | Thu hồi cần hiệu lực nhanh | Không dùng TTL làm bảo đảm duy nhất | Kiểm tra quyền/nguồn có mức nhất quán phù hợp |
| Tồn kho khi xác nhận đơn | Đòi quyết định đúng lúc giao dịch | Thường không phù hợp làm nguồn quyết định | Transaction/kiểm tra nguồn chuẩn |

Các TTL trong bảng chỉ là **ví dụ thiết kế**, không phải mức chuẩn. Nếu sản phẩm cho phép sai lệch tối đa 15 giây sau commit nhưng hệ thống không kiểm soát được stale fill, replica lag và L1 propagation, **không thể tuyên bố** “đặt TTL 15s là đáp ứng SLO”.

### 5.1. Cách lập ngân sách freshness

Hãy phân tích các độ trễ:

~~~text
DB commit
   |-- outbox publisher lag
   |-- broker/consumer lag
   |-- Redis evict / generation bump
   |-- L1 invalidation propagation
   |-- request đã lấy value trước mutation
   |-- loader đọc snapshot cũ rồi ghi trễ
~~~

Nếu hệ thống **chỉ chấp nhận eventual consistency**, có thể đặt:

~~~text
Normal invalidation target:  < 1 giây (ví dụ)
TTL dự phòng (expire-after-write): 60 giây (ví dụ)
Maximum observed stale age: đo và cảnh báo, không suy ra chỉ từ TTL
~~~

TTL 60 giây giúp các entry bị bỏ sót sự kiện không tồn tại vô hạn theo **lần ghi cache hiện tại**. Nhưng giới hạn thực tế còn phụ thuộc cách load nguồn, việc gia hạn TTL, cách người đọc chọn L1/L2 và thời gian trả một request. Nếu cần hard guarantee, phải bổ sung version validation hoặc đường đọc nhất quán mạnh.

### 5.2. Đánh đổi hit ratio, memory và DB load

Giảm TTL thường tăng miss, truy vấn nguồn và lượng request cạnh tranh sau hết hạn. Tăng TTL thường giữ cache “ấm” lâu hơn, nhưng nếu notification mất, stale có thể tồn tại lâu hơn. Vì vậy nên:

- Đo hit/miss và DB QPS trước/sau theo **cùng phân bố key**.
- Xác định tỉ lệ entry bị eviction do memory so với expiration.
- Giữ timeout và giới hạn loader để DB không bị bão hòa khi nhiều key hết hạn.
- Xem TTL theo **đơn vị dữ liệu/cache name**, không nhất thiết một cấu hình cho mọi value.
- Với key biến thể theo tenant/locale/filter, tính thêm cardinality của các key để dự toán RAM.

### 5.3. TTL jitter không thay thế invalidation

Nếu hàng chục nghìn key được nạp cùng thời điểm và cùng TTL 60 giây, chúng có thể hết hạn đồng loạt. Có thể thêm **jitter có giới hạn** vào thời gian hết hạn để dàn trải load. Ví dụ chọn TTL thực tế trong một khoảng được nghiệp vụ chấp nhận. Jitter **không được vượt** hard freshness budget và không chữa được hàng trăm request cùng miss **một key nóng**. Với key nóng, cần phối hợp loader, single-flight, giới hạn đồng thời hoặc refresh có kiểm soát.

## 6. Invalidate đúng những gì đã thay đổi

Giả sử sản phẩm 735 chuyển từ danh mục 42 sang 43 và đổi giá. Nếu chỉ evict `product:735`, các kết quả khác có thể còn sai:

~~~text
ProductChanged(tenant=17, id=735,
               category: 42 -> 43,
               price: 1200000 -> 1100000)
    |
    +-- product-view:735
    +-- category-page:42:*   (xóa thành viên cũ)
    +-- category-page:43:*   (thêm thành viên mới)
    +-- category-counts:42 / :43
    +-- search price filters / sorts
    +-- featured/discount lists nếu phụ thuộc giá, danh mục
~~~

Một thay đổi tạo **thành viên mới** của một query làm kết quả cache đó sai ngay cả khi query trước đây **không chứa ID đó**. Vì thế không thể chỉ tìm các query cache “đang có sản phẩm 735” rồi xóa.

| Đơn vị cache | Mutation làm mất hiệu lực | Cơ chế thường chọn |
| --- | --- | --- |
| Object DTO theo ID | Đổi trường trong DTO, delete, đổi quyền | Evict một key hoặc cập nhật có version |
| Query result theo filter | Bản ghi bắt đầu/ngừng thỏa filter | Evict nhóm phụ thuộc / generation hoặc TTL ngắn |
| Page theo sort | Thêm/xóa/đổi sort key làm dịch trang | Generation theo danh mục/query, TTL dự phòng |
| Collection/top list | Membership và thứ hạng thay đổi | Invalidate tập hợp; rebuild có kiểm soát |
| Count/facet | Dữ liệu thêm/xóa/đổi nhóm | Invalidate count/facet liên quan |
| Negative sentinel | Tạo/phục hồi ID đã từng báo không tồn tại | Evict sentinel; TTL ngắn |

Để xác định cả **nhóm cũ và nhóm mới**, event mutation nên có metadata cần thiết như `oldCategoryId` và `newCategoryId`; chỉ có `newCategoryId` có thể khiến consumer bỏ sót nhóm cũ.

### 6.1. Giới hạn của invalidation quá rộng

Xóa mọi key của catalog khi một sản phẩm đổi mô tả gây nhiều cache miss và có thể làm DB quá tải. Cân bằng bằng cách tách projection và namespace, evict object cụ thể, bump generation nhóm phù hợp, đồng thời để TTL dự phòng cho những key khó liệt kê. Mục tiêu là **xóa đủ để đúng**, không xóa nhiều nhất có thể.

## 7. Generation và version bổ trợ invalidation + TTL

Một danh mục có hàng nghìn key trang với nhiều bộ lọc. Dọn tất cả key ngay khi membership đổi có thể tốn thời gian. Có thể dùng **generation**:

~~~text
category:g:t17:c42             -> 19
category-page:v3:t17:c42:g19:p0:s20
category-page:v3:t17:c42:g19:p1:s20
~~~

Sau khi database commit mutation liên quan category 42, cập nhật generation lên `20`. Reader mới chỉ tham chiếu key `...:g20:...`. Những key g19 tồn tại trong Redis tới TTL/eviction nhưng không còn được dùng nếu mọi đường đọc tuân thủ quy tắc generation.

~~~mermaid
sequenceDiagram
    participant W as Writer
    participant DB as Database
    participant G as Generation store
    participant R as Reader
    participant C as Cache
    W->>DB: Commit thay đổi danh mục
    W->>G: Bump category generation 19 -> 20
    R->>G: Đọc generation hiện tại
    G-->>R: g20
    R->>C: GET category-page:g20:p0
    C-->>R: Miss
    R->>DB: Load page g20
    R->>C: SET page g20 với TTL
~~~

### 7.1. Điều generation giải quyết và không giải quyết

**Giải quyết:** Request dùng generation mới không đọc các page g19; loader cũ ghi kết quả vào key g19 sẽ không đầu độc key g20.

**Không tự giải quyết:** Có độ trễ từ DB commit tới bump generation; reader đang giữ g19 trước mutation có thể vẫn trả g19. Nếu generation bị cache cục bộ quá lâu hoặc consumer bỏ lỡ sự kiện, reader có thể tiếp tục dùng g19. Để đáp ứng giới hạn freshness phải đo/kiểm soát độ trễ generation, cách đọc generation, phiên bản nguồn và đường đọc cần nhất quán.

### 7.2. Phân biệt ba loại “version”

| Version | Ý nghĩa | Khi tăng |
| --- | --- | --- |
| `product-public:v3` | Hợp đồng key/value/serializer | Khi code thay đổi không tương thích |
| `sourceVersion=208` | Trạng thái sản phẩm tại nguồn | Khi nguồn commit cập nhật |
| `categoryGeneration=20` | Thế hệ kết quả cache danh mục | Khi membership/sort/query phụ thuộc thay đổi |

Không tăng schema version mỗi khi sản phẩm đổi giá. Không coi generation làm phiên bản dữ liệu chính thức nếu nó chỉ là cơ chế invalidation của cache.

## 8. Sau commit, giao sự kiện, xử lý trùng và mất sự kiện

Một pipeline bền vững phải tính đến việc database và cache **không tham gia cùng một transaction**.

### 8.1. Spring: listener sau commit cho trường hợp đơn giản

Ví dụ Spring (các class/import và repository được giả định theo ứng dụng):

~~~java
public record ProductChanged(long tenantId, long productId) {}
~~~

~~~java
@Service
public class ProductCommandService {
    private final ProductRepository repository;
    private final ApplicationEventPublisher publisher;

    public ProductCommandService(
            ProductRepository repository,
            ApplicationEventPublisher publisher) {
        this.repository = repository;
        this.publisher = publisher;
    }

    @Transactional
    public void rename(long tenantId, long productId, String newName) {
        Product p = repository.findByTenantIdAndId(tenantId, productId)
                .orElseThrow();
        p.setName(newName);
        publisher.publishEvent(new ProductChanged(tenantId, productId));
    }
}
~~~

~~~java
@Component
public class ProductCacheInvalidator {
    private final CacheManager cacheManager;

    public ProductCacheInvalidator(CacheManager cacheManager) {
        this.cacheManager = cacheManager;
    }

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void afterCommit(ProductChanged event) {
        Cache cache = cacheManager.getCache("productPublicViewV3");
        if (cache != null) {
            cache.evict(event.tenantId() + ":" + event.productId());
        }
    }
}
~~~

Ý tưởng: transaction rollback thì event listener `AFTER_COMMIT` không thực hiện; commit thành công thì gọi evict key tương ứng. Tuy nhiên phải xác minh key của `@Cacheable` trùng đúng key của `evict`; nếu value phụ thuộc locale/nhóm quyền còn phải evict các biến thể liên quan. Đoạn ví dụ chỉ xử lý **object cache** và chưa gồm các cache query/page.

**Điểm giới hạn:** Spring in-process event không phải durable message. Process có thể chết **sau DB commit nhưng trước khi evict**, Redis có thể unavailable, và listener chỉ đụng được Caffeine local của instance đó. TTL dự phòng giúp entry cũ hết hạn về sau nhưng không đảm bảo xử lý chính xác ngay lập tức. Với các luồng cần tin cậy cao hơn, cân nhắc transactional outbox.

### 8.2. Transactional outbox và tiêu thụ idempotent

~~~text
BEGIN DB TRANSACTION
  UPDATE product ... WHERE tenant_id = 17 AND id = 735
  INSERT INTO outbox(eventId, aggregateId, version, payload)
COMMIT

Outbox publisher:
  đọc event đã commit -> publish tới broker -> retry nếu lỗi

Consumer:
  nhận ProductChanged(...) -> evict / bump generation
  ghi nhận xử lý hoặc so sourceVersion nếu cần
  ACK theo semantics broker
~~~

Ưu điểm: ý định phát sự kiện được commit cùng thay đổi nguồn, nên giảm nguy cơ mất event khi process restart. Nhưng:

- Event vẫn có thể đến trễ hoặc bị phát lại; consumer cần **idempotent**.
- Nếu dùng generation, **không đơn giản tăng 1 mỗi lần thấy cùng event** khi bị redelivery, nếu việc tăng hai lần không nằm trong hợp đồng. Dùng processed-event marker hoặc so version/cập nhật thế hệ theo cơ chế phù hợp.
- Outbox không làm transaction DB trở thành atomic với cache; phải có retry, cảnh báo và đường khôi phục.
- Sự kiện tới sau commit không bảo đảm mọi request sau commit đã thấy bản mới: vẫn có cửa sổ stale.

### 8.3. Khi consumer offline

Giả sử consumer invalidation ngừng hoạt động 3 phút, TTL của object là 60 giây. Một entry được nạp **trước** lỗi có thể tự hết hạn trong lúc sự kiện chưa đến. Đây là tác dụng của safety net. Nhưng nếu reader sau khi hết TTL nạp dữ liệu từ một read replica chậm hoặc một API downstream chưa đồng bộ, nó có thể tạo entry cũ với TTL mới. Vì vậy vẫn phải đo độ mới của **nguồn khi load** và độ trễ các cấp.

## 9. Kết hợp Spring Cache với TTL của provider

`@Cacheable` mô tả logic cache-aside ở tầng ứng dụng; TTL thực tế thường được cấu hình trong `CacheManager`.

### 9.1. Cấu hình Redis cache theo cache name

Ví dụ Spring Data Redis (minh họa, cần import và phiên bản thư viện tương ứng):

~~~java
@Bean
RedisCacheManagerBuilderCustomizer cacheTtls() {
    return builder -> builder.withCacheConfiguration(
        "productPublicViewV3",
        RedisCacheConfiguration.defaultCacheConfig()
            .entryTtl(Duration.ofMinutes(2))
            .disableCachingNullValues()
    );
}
~~~

Nếu method có `@Cacheable(cacheNames = "productPublicViewV3", ...)`, cache này có TTL 2 phút theo cấu hình áp dụng. **Cần kiểm tra** serializer, prefix tên cache, cấu hình thực tế và cách provider cài TTL; không giả định JSON DTO mới tự tương thích với cache schema cũ. Khi một update đến, có thể evict chủ động theo key; nếu lệnh evict không đến, key vẫn hết hạn theo TTL.

TTL ở đây là **dự phòng cho tuổi entry**, không thể bảo đảm dữ liệu luôn mới trong 2 phút sau mỗi mutation khi có race hoặc nguồn stale.

### 9.2. Caffeine local và expire-after-write

~~~java
Cache<String, ProductPublicView> cache = Caffeine.newBuilder()
    .expireAfterWrite(Duration.ofSeconds(30))
    .maximumSize(10_000)
    .build();
~~~

Với L1 local:

- `expireAfterWrite` giới hạn thời gian tính từ lần ghi vào cache; entry nóng không tự gia hạn chỉ vì có request `get`.
- `maximumSize` giới hạn memory; key có thể bị eviction trước TTL.
- Mỗi instance có cache riêng; evict trong API 1 không tự evict API 2.
- Nếu dùng TTL ở cả L1 và L2, nên định nghĩa chính sách age/expiry thống nhất; TTL ngắn hơn ở L1 có thể giảm cửa sổ local stale, nhưng vẫn phải giải quyết event/race và mọi yêu cầu bảo mật.

### 9.3. Ví dụ key đa tenant

~~~java
@Cacheable(
    cacheNames = "productPublicViewV3",
    key = "#tenantId + ':' + #productId",
    unless = "#result == null"
)
public ProductPublicView load(long tenantId, long productId) {
    return repository.findPublicView(tenantId, productId).orElse(null);
}
~~~

Ví dụ giả định value giống nhau cho mọi reader có quyền trong một tenant. Nếu DTO thay đổi theo locale, vùng giá hoặc nhóm quyền, key phải chứa các chiều đó hoặc cache phải chia representation. Việc tạo key đúng **không thay thế kiểm tra quyền** trên đường request. `unless = "#result == null"` khiến null không bị cache trong ví dụ; negative caching cần thiết kế riêng.

## 10. Redis shared cache và Caffeine L1: hai lớp cùng phải có safety net

~~~text
           +-- API 1 -> Caffeine L1 --+
Client ----+                         +--> Redis L2 --> DB
           +-- API 2 -> Caffeine L1 --+
~~~

Xem một timeline:

| Thời điểm | Redis L2 | Caffeine của API 1 | Caffeine của API 2 |
| --- | --- | --- | --- |
| Trước mutation | `v7` | `v7` | `v7` |
| DB commit `v8` | `v7` | `v7` | `v7` |
| Redis evict thành công | Miss | `v7` | `v7` |
| API 1 nhận event local | Miss | Miss | `v7` |
| API 2 offline, chưa nhận event | Miss | Miss | `v7` tới expiry nếu không đồng bộ lại |

Nếu L1 cache không có TTL hoặc chỉ dùng expire-after-access, API 2 có thể giữ `v7` rất lâu. Một thiết kế nhiều tầng nên xem xét:

1. **TTL L1 riêng**, thường ngắn hơn tuổi sống L2 theo ngân sách freshness; không coi đây là bảo đảm duy nhất.
2. **Broadcast invalidation** tới các instance, hoặc shared generation/sourceVersion check.
3. **Resync sau reconnect:** nếu event chỉ phát qua pub/sub không bền vững, instance offline không nhận lại được thông báo; cần reload/bump generation hoặc clear L1 phù hợp.
4. **Không phát tán cache stale** từ L2 vào L1 thành entry trông như vừa mới nạp nếu không có phiên bản/loadedAt nguồn.
5. **Giới hạn phục vụ stale:** nếu L1 có chính sách SWR/SIE, hard cutoff logic phải được giữ, không âm thầm reset TTL.

### 10.1. Redis outage và fallback

Khi Redis mất kết nối, có thể bypass sang DB hoặc dùng L1 còn hợp lệ theo chính sách. Nhưng nếu tất cả request đồng loạt đổ vào DB, nguồn có thể bị quá tải (*miss storm*). Cần timeout Redis, circuit breaker, bulkhead/concurrency limit và SLO cho fallback. **Không** biến lỗi Redis thành kết quả “not found”; cũng không mặc định trả stale cho đường quyền truy cập.

### 10.2. Tránh xóa hàng loạt key trong Redis

Không dùng `FLUSHALL`/`FLUSHDB` để xóa một nhóm cache trong môi trường dùng chung. `KEYS pattern` trên keyspace lớn có thể gây nghẽn; nếu cần cleanup, dùng quy trình có giới hạn (chẳng hạn `SCAN` + xóa theo batch) và lưu ý `SCAN` không phải snapshot, có thể trả lặp key. Với tập page/query có nhiều biến thể, generation thường là cách tránh quét toàn bộ khi invalidation.

## 11. Negative caching và dữ liệu vừa được tạo

Giả sử API `GET /products/9999` xác nhận ID chưa tồn tại và ghi sentinel:

~~~text
Key:     product-public:v3:t17:id9999
Value:   NOT_FOUND
TTL:     15 giây
~~~

Lúc 09:00:05, admin tạo sản phẩm 9999. Nếu không evict sentinel sau commit, request có thể tiếp tục trả 404 cho tới khi entry hết hạn. **TTL 15 giây giảm thời gian tồn tại của kết quả âm tính bị bỏ sót**, nhưng nếu yêu cầu create xong đọc thấy ngay thì vẫn không đủ.

Cần phân biệt:

- **Đã xác nhận không có bản ghi** từ nguồn đáng tin cậy → có thể negative-cache theo TTL riêng.
- **Timeout/lỗi nguồn** → không được ghi `NOT_FOUND`.
- **403 bị ẩn dưới 404** → không được chia sẻ như sentinel “không tồn tại” cho người có quyền.
- **Replica trễ sau create** → 0 dòng ở replica có thể chưa là cơ sở phù hợp để negative-cache.
- **Miss loader cũ** → có thể SET `NOT_FOUND` sau khi create commit/evict; cần version/generation hoặc chính sách không negative-cache đường yêu cầu read-after-write mạnh.

### 11.1. Không dùng TTL của negative cache như TTL positive

Độ cũ chấp nhận với sản phẩm đang tồn tại có thể khác hoàn toàn với “không tồn tại”. Một số provider cấu hình TTL theo cache name; nếu cần negative TTL riêng, dùng cache namespace riêng hoặc API provider có TTL từng entry. Thêm sentinel vào cùng cache positive mà không thể phân biệt null/miss có thể dẫn đến lỗi logic và quản trị TTL khó khăn.

## 12. Invalidation thất bại: hệ thống ứng xử thế nào?

Xem các trường hợp:

| Sự cố | Nếu có invalidation + TTL | Điều phải giám sát/xử lý |
| --- | --- | --- |
| Consumer tạm offline | Entry cũ có thể tự expire | Consumer lag, replay, resync L1 |
| Redis evict timeout | Key cũ có thể còn tới TTL | Retry evict có giới hạn, log lỗi, không nuốt sự cố |
| Publisher crash sau commit | Outbox giữ intent nếu được thiết kế đúng | Outbox backlog, publisher liveness |
| Event giao lại | Consumer idempotent không phá trạng thái | Processed marker/sourceVersion/generation |
| Event đến lệch thứ tự | Không ghi lùi cache/generation | Monotonic sourceVersion, fencing |
| L1 bỏ lỡ pub/sub | TTL local hoặc resync giới hạn thời gian | L1 age, reconnect, invalidation lag |
| Loader ghi giá trị cũ sau evict | TTL chỉ dọn sau một khoảng | Version check/generation để ngăn stale fill |
| Hết TTL đồng loạt | Nhiều key cold cùng lúc | Jitter, single-flight, backpressure |
| Source replica chậm | Có thể tái cache snapshot lỗi thời | Source version, lag, routing theo consistency |
| Cache bị eviction sớm | Miss và tăng tải nguồn | Memory/eviction, downstream load |

Khi hệ thống hứa một mức freshness cụ thể, cần chỉ rõ **mô hình lỗi được bao phủ**. TTL dự phòng không tạo đảm bảo mới ngay cho mọi request nếu database không sẵn, tất cả cache bị lỗi hoặc đường đọc có thể nạp dữ liệu sai.

### 12.1. Cơ chế phát hiện và tự sửa lệch

Ngoài event và TTL, có thể dùng:

- **Version sampling:** lấy mẫu một số cache hit và so sourceVersion với nguồn phù hợp, đo sai lệch.
- **Periodic reconciliation:** quét nhóm dữ liệu hoặc generation theo lịch để phát hiện missed event.
- **Replay outbox/queue:** tiêu thụ lại những event chưa ACK theo trình tự và idempotency.
- **Refresh có giới hạn:** làm ấm key nóng sau invalidation để hạn chế đỉnh miss.

Các cơ chế này có chi phí nguồn. Tỷ lệ lấy mẫu phải đủ hữu ích cho việc phát hiện nhưng không xóa sạch lợi ích của caching.

## 13. Tránh cache stampede sau invalidation hoặc TTL

Giả sử 1.000 request/giây cùng đọc một sản phẩm nóng. Khi writer evict key hoặc TTL đến hạn, các request tới trước khi lần nạp đầu hoàn thành đều có thể miss:

~~~text
1000 requests -> cache miss -> 1000 DB reads
                             (nếu không phối hợp loader)
~~~

Các biện pháp theo mức độ:

1. **Single-flight theo key trong một instance:** một request nạp, những request cùng key dùng kết quả.
2. **Coordination giữa instance khi thực sự cần:** lock/lease hoặc phương án khác có timeout và fencing; không khóa vô thời hạn.
3. **Prewarm sau mutation:** với key cực nóng, nạp sau commit một cách có kiểm soát, nhưng vẫn cần tránh writer cũ ghi lùi.
4. **TTL jitter có ràng buộc:** phân tán hết hạn của nhiều key, không vượt ngân sách độ cũ.
5. **Rate limit/bulkhead cho loader:** nếu cache outage, DB không nhận vô hạn request.
6. **Refresh-ahead/SWR với hợp đồng:** chỉ với dữ liệu cho phép stale và hard cutoff rõ; không áp dụng cho quyền/trạng thái nhạy cảm.

Phải đo DB reads, p95/p99 và tỉ lệ miss sau invalidation. Nếu evict quá rộng, có thể khiến cache giảm tải nguồn trong giờ bình thường nhưng gây nghẽn nghiêm trọng đúng lúc dữ liệu thay đổi.

## 14. Dashboard và các phép đo quan trọng

| Metric logic | Đo gì? | Câu hỏi cần trả lời |
| --- | --- | --- |
| `invalidation_events_total` | Event phát ra từ mutation | Có tương quan với số commit không? |
| `invalidation_processing_total` | Success, retry, duplicate, failed | Consumer có đang bỏ lỡ sự kiện? |
| `commit_to_invalidation_lag_seconds` | Khoảng từ commit tới evict/bump generation | Có vượt freshness target? |
| `l1_invalidation_lag_seconds` | Độ trễ fan-out đến instance | L1 có còn trả value cũ quá lâu? |
| `cache_expired_total` | Entry hết TTL | TTL dự phòng có hoạt động như dự kiến? |
| `cache_evicted_total` | Entry bị loại vì dung lượng | Working set có vượt RAM? |
| `cache_hit_total` / `cache_miss_total` | Hit/miss theo cache/version/tầng | TTL có quá ngắn gây tải nguồn? |
| `stale_response_age_seconds` | Tuổi dữ liệu đã trả khi nó không còn hiện hành | Có vượt độ cũ cam kết? |
| `source_version_mismatch_total` | Bản cache khác version nguồn trong đợt kiểm tra | Có stale fill hoặc lost event? |
| `outbox_pending_count` | Event chưa publish | Nguy cơ invalidation tới muộn? |
| `refresh_load_total` và latency | Số load do miss/refresh | Có stampede? |
| DB QPS, connection wait, p95/p99 | Tải và độ trễ nguồn/API | Cache có giảm tải khi có mutation không? |

Tên metric minh họa; áp dụng qua Micrometer, OpenTelemetry, Prometheus hay hệ quan sát đang dùng. Không dùng full cache key, user ID, token hoặc event ID làm metric label có cardinality rất cao. Chi tiết từng event nên được truy vết qua log/trace có quyền truy cập phù hợp.

### 14.1. SLO nên diễn đạt thế nào?

Ví dụ một cache metadata công khai có:

~~~text
Mục tiêu bình thường: 99% invalidation L2 xử lý dưới 1s sau commit
TTL dự phòng:        120s expire-after-write cho object
L1 TTL:              20s expire-after-write
Theo dõi:            không để stale age vượt ngưỡng nghiệp vụ
~~~

Đây là **các con số ví dụ** để đặt chính sách, không phải một bảo đảm rằng mọi request sau commit đều mới trong 120s. Nếu hệ thống muốn tuyên bố “mọi request bắt đầu sau commit 5 giây phải thấy bản mới”, cần chứng minh thêm cách xử lý stale fill, replica lag, generation và đường đọc L1/Redis. Thường phải định nghĩa event-time/commit-time và quan sát tuổi dữ liệu đã phục vụ, thay vì chỉ đếm sự kiện evict thành công.

## 15. Kiểm thử kỹ thuật và tình huống lỗi

| Ca kiểm thử | Chuẩn bị | Kết quả mong đợi |
| --- | --- | --- |
| Invalidation bình thường | Nạp A, commit B, event đến | Key liên quan bị loại sớm trước TTL |
| Event thất lạc | Chặn consumer, commit B | Entry A hết hạn theo TTL dự phòng, không sống vô hạn |
| DB rollback | Bắt đầu mutation rồi rollback | Không coi là một commit thành công để phát event |
| Reader nạp trước commit | Pause loader khi đã đọc A; commit B, evict, cho loader SET | Version/generation chặn stale fill hoặc độ cũ nằm trong hợp đồng |
| Event tới lặp | Phát lại cùng event | Không ghi lùi/không bump sai generation |
| Event đến ngược | Gửi v208 trước v207 | Không quay về v207 |
| Chuyển category | 42 → 43 | Object, page/count của cả hai danh mục được xử lý |
| Query mới nhận thành viên | ID bắt đầu thỏa filter | Query/page trước đó không chứa ID vẫn được làm mới |
| Negative cache trước create | Đã cache NOT_FOUND rồi tạo ID | Sentinel bị evict theo chính sách, không che ID mới quá SLO |
| Caffeine L1 bỏ lỡ sự kiện | API offline khi broadcast | L1 tự expire/resync, không giữ vô hạn |
| Redis outage khi evict | Giả lập timeout tại cache | Có retry/alert và đường đọc phản ánh chính sách |
| Replica lag | Loader đọc bản cũ từ replica sau commit | Không suy TTL đơn thuần đủ đảm bảo freshness |
| TTL đồng loạt | Hàng nghìn key expire một lúc | Backpressure/single-flight, DB không bị quá tải |
| Quyền bị thu hồi | Cache cũ vẫn còn | Không cho stale/TTL bypass authorization |
| Schema cache đổi | Reader v3 truy cập bytes v2 | Keyspace/hợp đồng tách đúng, không deserialize sai |
| Memory pressure | Cache bị eviction trước TTL | Request miss bình thường, nguồn được bảo vệ |

### 15.1. Bài kiểm thử race có kiểm soát

~~~text
T0: DB = A, cache MISS.
T1: Reader R đọc A từ nguồn; tạm dừng trước cache.put.
T2: Writer W commit B.
T3: Invalidation key đã được thực thi.
T4: Reader R tiếp tục, cố put A với TTL mới.
T5: Đọc qua API và xác minh:
    - Nếu yêu cầu mạnh: không được trả A.
    - Nếu chấp nhận eventual: độ cũ không vượt chính sách được công bố.
~~~

Không chỉ mock `cache.evict` rồi kết luận hệ thống đúng. Với Redis/Caffeine thật, nên kiểm thử tích hợp các thứ tự GET/SET/DEL, source version, TTL, nhiều instance và lỗi broker.

## 16. Bài tập tình huống

Một nền tảng học trực tuyến lưu ba nhóm cache:

- `course-public:v3:tenant:id:locale`: tên, mô tả, trạng thái xuất bản; TTL 10 phút.
- `category-page:v2:tenant:category:page:sort`: trang khóa học theo danh mục; TTL 2 phút.
- `my-courses:v2:tenant:user`: quyền truy cập khóa học của học viên; TTL 5 phút.

Hệ thống có 6 instance Spring Boot, Caffeine L1 và Redis L2. Khi quản trị viên đổi khóa học 735 từ danh mục 42 sang 43 và thu hồi quyền học viên 991, PostgreSQL commit thành công. Đường hiện tại chỉ evict một object key trong Redis. Đôi khi consumer invalidation chết giữa chừng, làm dữ liệu cũ vẫn xuất hiện trên một số instance.

**Yêu cầu thiết kế:**

1. Những cache nào chịu ảnh hưởng? Có trường hợp nào query trước đây không chứa ID 735 nhưng vẫn bị sai không?
2. TTL 2 phút/10 phút/5 phút hiện tại có đủ cho yêu cầu thu hồi quyền ngay sau commit không? Vì sao?
3. Đề xuất luồng mutation → commit → invalidation phù hợp; khi nào nên dùng transactional outbox?
4. Chọn TTL dự phòng và cơ chế invalidation cho object, page và quyền; nói rõ giới hạn của lựa chọn.
5. Đề xuất cách đồng bộ L1 khi một instance bị offline trong lúc nhận event.
6. Mô tả stale fill race và một kỹ thuật ngăn nó.
7. Chỉ ra tình huống TTL hết hạn nhưng DB vẫn bị đọc bản cũ.
8. Đề xuất ít nhất sáu metric/ca kiểm thử kiểm chứng cả hiệu năng và freshness.

### 16.1. Gợi ý lời giải

**1.** Object `course-public:735` có thể sai khi chứa category/trạng thái; page category 42 và 43 sai membership/thứ tự/count; các collection khác cũng cần xem xét. `my-courses` của học viên 991 chịu ảnh hưởng quyền. Query không chứa 735 trước mutation có thể sai khi sản phẩm **bắt đầu** thỏa filter.

**2.** Không. TTL 5 phút có thể cho phép dữ liệu quyền cũ tiếp tục được trả; kể cả event async tới sau, còn race và instance L1 bỏ lỡ. Quyền cần kiểm tra/giới hạn nhất quán phù hợp yêu cầu thu hồi, không chỉ TTL.

**3.** Ghi thay đổi và outbox intent trong cùng transaction khi cần tránh mất event sau crash; publisher phát lại, consumer idempotent evict/bump generation; theo dõi lag và retry. Nếu chỉ dùng `AFTER_COMMIT` in-process, phải chấp nhận rủi ro process chết giữa commit và evict.

**4.** Object có thể evict theo key sau commit + expire-after-write theo freshness budget; page dùng generation theo category cũ/mới + TTL để dọn keyspace cũ; quyền không dựa TTL/eventual để bảo đảm thu hồi ngay. Các số TTL phải được chọn từ SLO và thử tải, không lấy một “mốc chuẩn” tùy tiện.

**5.** Có thể broadcast invalidation kèm generation rồi **resync khi reconnect**, hoặc clear local cache/đọc generation từ nguồn có thẩm quyền; TTL local là lưới an toàn nhưng phải đo tuổi thật.

**6.** Reader đọc A trước commit, writer commit B rồi DEL, reader sau đó SET A. Dùng key generation hoặc conditional put với sourceVersion/fencing; nếu yêu cầu mạnh, kiểm tra nguồn theo version trước trả.

**7.** Redis expire key, nhưng loader đọc từ replica còn trễ, nhận A và ghi A với TTL mới. TTL không sửa lỗi độ mới của nguồn.

**8.** Đo commit→evict lag, L1 propagation lag, stale age/version mismatch, event processing success/failure/retry, TTL expiration, cache hit/miss, DB QPS, API p95/p99, cache memory/eviction và backlog outbox. Kiểm thử event mất/lặp/trễ, stale fill, create sau NOT_FOUND, quyền bị thu hồi và stampede.

## 17. Checklist trước khi triển khai

~~~text
Loại value (object/query/page/collection/negative) và phạm vi tenant/quyền?
Định nghĩa sự kiện nguồn nào làm value sai?
Nhóm key liên quan được xác định từ old/new fields đầy đủ?
Điểm commit nào được coi là thời điểm mutation có hiệu lực?
Đường evict xảy ra sau commit hay có outbox đáng tin cậy?
Event giao lặp/trễ/mất có được xử lý và cảnh báo?
TTL dự phòng là expire-after-write hay bị gia hạn theo truy cập?
L1 và L2 có TTL, invalidation và reconnect/resync riêng?
Có giới hạn tuổi của dữ liệu khi loader đọc replica chậm không?
Đã kiểm thử loader SET sau commit+evict?
Generation và sourceVersion có thẩm quyền và monotonic không?
Negative entry có TTL ngắn và evict sau create/restore không?
Quyền truy cập có được bảo vệ độc lập khỏi cache hit/stale không?
TTL có jitter hợp lý và không làm DB miss storm?
Đã dự toán RAM, entry count, tỷ lệ eviction và chi phí cold cache?
Metrics có đo commit-to-invalidation lag, stale age, event failure?
Đã thử Redis outage, consumer offline, rollback, replay và concurrency?
Ngưỡng SLO là eventual, read-your-writes hay strong consistency?
~~~

**Ghi nhớ:** **Invalidation chủ động** giúp cache phản ứng nhanh với thay đổi đã commit; **TTL dự phòng** giúp entry bị bỏ sót invalidation không tồn tại vô hạn theo chính sách tuổi lưu trữ. Hai cơ chế làm giảm rủi ro stale nhưng **không tự tạo tính nhất quán mạnh** khi nguồn đọc đã cũ, sự kiện phân tán có độ trễ, loader ghi sau evict hoặc quyền bị thu hồi. Thiết kế tốt phải xác định dependency, điểm commit, mức freshness, cách bảo vệ race và cách đo thực tế bằng Redis, Caffeine, Spring Cache và hệ thống nguồn.
