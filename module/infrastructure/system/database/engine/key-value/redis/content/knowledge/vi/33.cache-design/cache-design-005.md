# Vô hiệu hóa cache khi dữ liệu nguồn thay đổi

Trong thiết kế bộ nhớ đệm với Redis, **vô hiệu hóa cache (cache invalidation)** là thao tác làm cho bản sao trong cache không còn được sử dụng sau khi dữ liệu nguồn đã thay đổi. Đây là một phần của bài toán **tính nhất quán dữ liệu**: Redis trả lời nhanh, nhưng cơ sở dữ liệu hoặc dịch vụ nguồn mới là nơi quyết định giá trị nào đúng.

Bài học tập trung vào các ứng dụng sử dụng Redis làm cache cho dữ liệu nghiệp vụ (sản phẩm, hồ sơ, quyền truy cập, danh sách kết quả truy vấn), kết hợp với giao dịch cơ sở dữ liệu, Java và các sự kiện thay đổi dữ liệu. Mục tiêu là thiết kế được cơ chế xóa hoặc thay thế cache có thể giải thích rõ độ trễ, tình huống lỗi và giới hạn nhất quán.

## 1. Vì sao phải vô hiệu hóa cache?

Giả sử API đọc giá sản phẩm số 42 từ bảng `products` rồi lưu vào Redis với khóa `catalog:product:vn:42` trong năm phút. Khi nhân viên cập nhật giá trong cơ sở dữ liệu, bản ghi Redis vẫn giữ giá cũ cho đến khi bị xóa, thay thế hoặc hết TTL (time to live). Hệ thống có thể trả về thông tin đã lỗi thời dù giao dịch ghi dữ liệu nguồn thành công.

Thay đổi dữ liệu nguồn không chỉ là lệnh `UPDATE` trên một hàng. Cần xét ít nhất bốn dạng tác động:

- **Thay đổi trực tiếp:** cập nhật giá, tên, tồn kho, trạng thái đơn hàng; xóa khóa cache theo ID.
- **Thay đổi quan hệ:** đổi danh mục sản phẩm, gán lại vai trò người dùng; có thể ảnh hưởng cả trang danh sách cũ lẫn mới.
- **Thay đổi dữ liệu tổng hợp:** thêm một đơn hàng có thể làm sai cache doanh thu theo ngày, bảng xếp hạng và thống kê.
- **Thay đổi quyền hoặc chính sách:** thu hồi quyền truy cập, khóa tài khoản; việc chấp nhận một khoảng thời gian stale có thể gây hậu quả bảo mật.

Ba khái niệm cần phân biệt:

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| TTL / expiration | Redis tự coi khóa là hết hạn sau một thời gian | `SET ... EX 300` |
| Invalidation | Ứng dụng chủ động làm mất hiệu lực bản cache khi nguồn thay đổi | `DEL catalog:product:vn:42` |
| Eviction | Redis loại bỏ khóa theo chính sách bộ nhớ, thường do áp lực `maxmemory` | Khóa bị loại dù nguồn không thay đổi |

TTL là cơ chế dự phòng hữu ích, nhưng không thể thay thế việc xác định **sự kiện nào làm cache trở nên sai**. Ngược lại, một lệnh xóa cache đơn lẻ cũng không đủ để bảo đảm tính nhất quán tuyệt đối khi có nhiều yêu cầu chạy đồng thời.

## 2. Chọn yêu cầu nhất quán trước khi chọn kỹ thuật

Mỗi loại dữ liệu có mức chấp nhận stale khác nhau. Thiết kế cần nêu rõ: người dùng được phép nhìn thấy giá trị cũ trong bao lâu, trường hợp nào phải đọc từ nguồn, và phải làm gì khi sự kiện vô hiệu hóa thất bại.

| Dữ liệu | Mục tiêu thường gặp | Gợi ý thiết kế |
| --- | --- | --- |
| Mô tả sản phẩm, nội dung ít đổi | Có thể chấp nhận dữ liệu cũ trong thời gian ngắn | Cache-aside, xóa sau commit, TTL hữu hạn |
| Trang danh sách, bộ lọc, số liệu tổng hợp | Chấp nhận nhất quán sau một khoảng trễ có đo lường | Invalidation theo quan hệ phụ thuộc, sự kiện từ outbox, TTL |
| Giá tại thời điểm thanh toán, số dư dùng để quyết định giao dịch | Phải kiểm tra dữ liệu đúng tại bước quyết định | Đọc/kiểm tra tại nguồn có thẩm quyền trong giao dịch; Redis hỗ trợ tra cứu |
| Quyền truy cập bị thu hồi | Phụ thuộc yêu cầu bảo mật và thời gian thu hồi tối đa | Kiểm tra nguồn đáng tin cậy hoặc dùng phiên bản chính sách, thời hạn cache ngắn và cơ chế thu hồi |

**Nhất quán sau cùng (eventual consistency)** nghĩa là cache có thể tạm thời khác dữ liệu nguồn và sẽ hội tụ khi bản ghi bị vô hiệu hóa hoặc hết hạn. **Read-your-writes** nghĩa là một người vừa cập nhật dữ liệu phải đọc được giá trị mới ở các lần đọc tiếp theo; có thể thực hiện bằng cách bỏ qua cache cho phiên/luồng vừa ghi, hoặc kiểm tra phiên bản nguồn. **Nhất quán mạnh** cho mọi lần đọc đòi hỏi thiết kế phối hợp đồng bộ với nguồn có thẩm quyền; chỉ dùng `DEL` và TTL không đạt được thuộc tính này.

Ví dụ yêu cầu đo lường: “99% sự kiện cập nhật sản phẩm được áp dụng lên cache trong hai giây”. Đó là mục tiêu **độ trễ vô hiệu hóa**, chưa phải lời bảo đảm rằng tuyệt đối không có yêu cầu nào đọc lại giá cũ.

## 3. Quy trình cơ bản: cache-aside và xóa sau commit

**Cache-aside** đặt trách nhiệm nạp và xóa cache tại ứng dụng. Luồng đọc: lấy từ Redis; nếu miss thì đọc nguồn, nạp cache với TTL, sau đó trả kết quả. Luồng ghi: cập nhật nguồn bằng giao dịch; chỉ khi giao dịch **commit thành công** mới xóa khóa liên quan trong Redis.

~~~mermaid
sequenceDiagram
    participant U as Client
    participant API as API
    participant R as Redis
    participant DB as CSDL nguồn
    U->>API: GET /products/42
    API->>R: GET catalog:product:vn:42
    alt Cache hit
        R-->>API: ProductView
    else Cache miss
        R-->>API: nil
        API->>DB: SELECT sản phẩm 42
        DB-->>API: Bản hiện tại
        API->>R: SET key JSON EX 300
    end
    API-->>U: ProductView
    U->>API: PATCH /products/42
    API->>DB: BEGIN; UPDATE; COMMIT
    DB-->>API: Commit thành công
    API->>R: DEL catalog:product:vn:42
    API-->>U: Đã cập nhật
~~~

Lệnh Redis minh họa (giá trị JSON để dễ quan sát):

~~~redis
GET catalog:product:vn:42
SET catalog:product:vn:42 '{"id":42,"price":120000,"version":7}' EX 300
TTL catalog:product:vn:42
DEL catalog:product:vn:42
GET catalog:product:vn:42
~~~

Trong ví dụ, `EX 300` đặt thời hạn sống là 300 giây. `DEL` xóa khóa, trả về số khóa thực sự bị xóa; trả về 0 khi khóa không tồn tại vẫn là kết quả chấp nhận được đối với một yêu cầu vô hiệu hóa. `UNLINK` cũng loại khóa khỏi không gian khóa nhưng giải phóng bộ nhớ ở luồng nền, hữu ích đối với giá trị rất lớn.

**Vì sao xóa sau commit?** Nếu xóa cache **trước** commit, một yêu cầu khác có thể gặp cache miss, đọc giá trị cũ chưa được commit từ DB và nạp lại cache cũ. Nếu giao dịch ghi thất bại, xóa trước commit còn tạo ra cache miss không cần thiết. Xóa sau commit là thứ tự phù hợp cho trường hợp phổ biến, nhưng vẫn còn cửa sổ lỗi và race condition.

### Khi xóa Redis sau commit gặp lỗi

CSDL và Redis là hai hệ thống độc lập. Một giao dịch DB đã commit không thể tự “rollback” chỉ vì lệnh `DEL` tới Redis bị timeout. Nếu tiến trình chết giữa commit và `DEL`, bản cache cũ có thể tồn tại đến TTL. Vì vậy:

1. Đặt TTL hữu hạn cho các khóa có thể trở nên lỗi thời.
2. Đo và ghi nhận lỗi vô hiệu hóa, không che giấu việc `DEL` thất bại.
3. Nếu cần bảo đảm rằng thay đổi sẽ **được xử lý lại**, ghi sự kiện vào **transactional outbox** cùng giao dịch DB (phần 6).
4. Với luồng vừa ghi cần thấy dữ liệu mới ngay, đọc nguồn hoặc bỏ qua cache theo quy tắc của ứng dụng.

Không nên coi “DB commit + Redis DEL” là một giao dịch nguyên tử; `MULTI/EXEC` của Redis chỉ điều phối các lệnh trong Redis, không bao gồm commit của cơ sở dữ liệu ngoài Redis.

## 4. Race condition: xóa đúng thứ tự vẫn có thể trả dữ liệu cũ

Tình huống khó nhất xuất hiện khi một yêu cầu **đọc để nạp cache** chạy song song với yêu cầu cập nhật nguồn:

| Thời điểm | Reader A | Writer B | Tình trạng |
| --- | --- | --- | --- |
| t1 | `GET` Redis → miss | | Redis chưa có khóa |
| t2 | Đọc DB và nhận phiên bản 7 | | A đang giữ kết quả cũ |
| t3 | | Ghi phiên bản 8, commit thành công | DB đã là v8 |
| t4 | | `DEL` khóa Redis | Redis chưa có khóa |
| t5 | `SET` bản v7 vào Redis kèm TTL | | **Cache bị nạp lại bằng v7** |
| t6 | Yêu cầu tiếp theo đọc Redis → v7 | | Phát sinh stale read |

Vì A đọc DB trước khi B commit nhưng nạp Redis sau khi B đã xóa, việc “luôn xóa sau commit” **không loại bỏ** race này. Một biến thể khác là ứng dụng đọc từ replica DB đang chậm đồng bộ, rồi nạp cache bằng dữ liệu cũ ngay sau khi đã nhận sự kiện mới.

Các cách giảm hoặc kiểm soát rủi ro:

- **Yêu cầu không được stale:** đọc dữ liệu nguồn tại bước quyết định, hoặc xác minh `version`/revision hiện hành từ nguồn có thẩm quyền trước khi chấp nhận giá trị cache. Đọc phiên bản từ DB ở mọi lần truy cập làm giảm lợi ích cache; phải cân nhắc theo mức nhất quán.
- **Khóa có phiên bản:** dùng khóa như `catalog:product:vn:42:v8` khi bên đọc biết phiên bản hiện hành đáng tin cậy. Bản v7 có thể còn trong Redis nhưng không còn được truy cập; TTL dọn khóa cũ. Điểm khó là lấy và phát tán phiên bản mới đúng lúc, đặc biệt khi có nhiều tiến trình.
- **Điều phối fill và invalidate theo từng key:** có thể dùng cơ chế generation/fencing token hoặc kiểm tra version trước khi chấp nhận một lần fill. Phải thiết kế đồng bộ cả phía ghi lẫn đọc; một `SET NX` làm khóa đơn giản không tạo ra tính nhất quán xuyên DB và Redis.
- **Giới hạn thời gian stale:** TTL ngắn hơn, giám sát độ trễ outbox và có cơ chế làm mới. Đây là lựa chọn thực tế nếu nghiệp vụ cho phép stale ngắn.

Mẹo **double delete** (xóa sau ghi, chờ một khoảng rồi xóa lần nữa) có thể giảm xác suất cache cũ tồn tại do một reader đang chạy, nhưng thời gian chờ chỉ là giả định về độ trễ; nó không bảo đảm loại bỏ mọi lịch thực thi bất lợi. Không dùng mẹo này làm cơ chế nhất quán bắt buộc.

## 5. Tổ chức khóa để có thể vô hiệu hóa chính xác

Một biến động sản phẩm có thể ảnh hưởng nhiều khóa hơn cache theo ID:

~~~text
catalog:product:vn:42
catalog:category:vn:shoes:page:1:sort:newest
catalog:category:vn:discount:page:1:sort:newest
catalog:featured:vn:homepage
catalog:stats:vn:active-products
~~~

Nếu sản phẩm được chuyển từ danh mục `shoes` sang `discount`, cần vô hiệu hóa cache của **cả danh mục cũ và mới**; chỉ xóa `catalog:product:vn:42` vẫn để lại kết quả danh sách sai. Vì vậy, trước khi viết trình xử lý sự kiện, hãy tạo **bản đồ phụ thuộc giữa loại thay đổi và loại cache**:

| Sự kiện nguồn | Các nhóm cache có thể bị ảnh hưởng |
| --- | --- |
| ProductPriceChanged | Chi tiết sản phẩm, danh sách sắp xếp/lọc theo giá, khuyến mãi liên quan |
| ProductCategoryChanged | Chi tiết sản phẩm, danh sách ở danh mục cũ và mới, thống kê danh mục |
| ProductDeleted | Chi tiết, tìm kiếm/danh sách, bộ sưu tập, cache kết quả “có tồn tại” |
| UserRoleRevoked | Quyền hiệu lực của người dùng, các cache phân quyền hoặc phiên bị chi phối |

Có ba chiến lược quản lý phạm vi phổ biến:

1. **Xóa khóa xác định trước:** rẻ, đơn giản và dễ kiểm thử; ưu tiên khi biết chính xác ID hoặc trang bị ảnh hưởng.
2. **Gắn dependency index/cache tags:** khi ghi một kết quả tổng hợp, lưu danh sách khóa mà bản ghi nguồn phụ thuộc; lúc cập nhật có thể tìm các khóa bị ảnh hưởng. Chỉ số phụ thuộc cần được quản lý TTL, giới hạn kích thước, đồng bộ và dọn dẹp.
3. **Version/generation cho nhóm:** các khóa chứa thế hệ dữ liệu hoặc thuộc một namespace có phiên bản; sau thay đổi, các lượt đọc sử dụng thế hệ mới. Muốn chính xác cần một nguồn version đáng tin cậy và quy tắc chuyển thế hệ rõ ràng.

Tránh chạy `KEYS catalog:*` trên Redis production để xóa hàng loạt: lệnh này quét toàn bộ không gian khóa và có thể gây nghẽn. `SCAN` duyệt từng phần giúp giảm thời gian chặn cho mỗi lần gọi, nhưng không cung cấp ảnh chụp nhất quán của tập khóa khi có ghi đồng thời; cũng không thay thế việc thiết kế dependency rõ ràng.

Khi dùng Redis Cluster, khóa có thể nằm ở các hash slot khác nhau; lệnh đa khóa và Lua script chỉ thao tác được các khóa phù hợp quy tắc slot của cụm. Hash tag dạng `{tenantId}` chỉ nên dùng nếu thực sự cần gom khóa cùng slot, vì gom quá nhiều khóa một tenant vào một slot có thể gây lệch tải.

## 6. Từ xử lý trực tiếp đến Transactional Outbox

### 6.1. Mẫu đơn giản bằng Java và Spring

Đoạn mã sau minh họa **phối hợp thành phần**; `ProductRepository`, `CachePort` và `ProductView` là các kiểu miền do ứng dụng triển khai. CachePort có thể được hiện thực bằng Spring Data Redis và lệnh `GET`, `SET` có TTL, `DEL`.

~~~java
@Service
public class ProductQueryService {
    private final ProductRepository repository;
    private final CachePort cache;

    public ProductQueryService(ProductRepository repository, CachePort cache) {
        this.repository = repository;
        this.cache = cache;
    }

    public ProductView get(String tenantId, long productId) {
        String key = "catalog:product:" + tenantId + ":" + productId;
        ProductView cached = cache.get(key);
        if (cached != null) {
            return cached;
        }
        ProductView fresh = repository.load(tenantId, productId);
        cache.put(key, fresh, Duration.ofMinutes(5));
        return fresh;
    }
}

public record ProductChanged(String tenantId, long productId) {}

@Service
public class ProductCommandService {
    private final ProductRepository repository;
    private final ApplicationEventPublisher publisher;

    public ProductCommandService(ProductRepository repository,
                                 ApplicationEventPublisher publisher) {
        this.repository = repository;
        this.publisher = publisher;
    }

    @Transactional
    public void changePrice(String tenantId, long productId, BigDecimal newPrice) {
        repository.updatePrice(tenantId, productId, newPrice);
        publisher.publishEvent(new ProductChanged(tenantId, productId));
    }
}

@Component
public class ProductCacheInvalidator {
    private final CachePort cache;

    public ProductCacheInvalidator(CachePort cache) {
        this.cache = cache;
    }

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void invalidate(ProductChanged event) {
        String key = "catalog:product:" + event.tenantId()
                   + ":" + event.productId();
        cache.delete(key);
    }
}
~~~

`@TransactionalEventListener(AFTER_COMMIT)` giúp listener chỉ xử lý sự kiện khi giao dịch nguồn commit. Đây là lựa chọn hợp lý cho dự án nhỏ và cache không quá nhạy cảm. Tuy nhiên, event listener chạy trong tiến trình ứng dụng; nếu tiến trình chết hoặc Redis lỗi sau commit, **không có hàng đợi bền vững nào tự bảo đảm phát lại sự kiện**. Ngoài ra, mã trên mới xóa cache chi tiết; các cache danh sách phải được xử lý theo bản đồ phụ thuộc ở phần 5.

### 6.2. Outbox: đảm bảo có thông tin để xử lý lại

Với hệ thống có nhiều instance hoặc không thể bỏ sót sự kiện, hãy ghi **bản thay đổi nguồn và sự kiện outbox vào cùng giao dịch DB**.

~~~sql
BEGIN;

UPDATE products
SET price = :new_price, version = version + 1
WHERE tenant_id = :tenant_id AND id = :product_id;

INSERT INTO outbox_events (
    event_id, event_type, tenant_id, aggregate_id, payload, created_at
) VALUES (
    :event_id, 'ProductPriceChanged', :tenant_id, :product_id,
    :payload_json, CURRENT_TIMESTAMP
);

COMMIT;
~~~

Sự kiện mẫu:

~~~json
{
  "eventId": "e4c1a8d0-1f2a-4ed0-9e8f-bd21a6f3c4e5",
  "type": "ProductPriceChanged",
  "tenantId": "vn",
  "productId": 42,
  "version": 8,
  "oldCategoryId": "shoes",
  "newCategoryId": "shoes"
}
~~~

Trong thực tế phải kiểm tra `UPDATE` ảnh hưởng đúng bản ghi, áp dụng quyền/tenant và lấy `version` mới thật từ DB trước khi ghi payload. Nếu không có bản ghi bị cập nhật, không phát sự kiện cập nhật thành công.

Một worker (hoặc CDC + broker) đọc outbox và thực hiện các bước:

~~~text
1. Nhận ProductPriceChanged(eventId, productId, version, ...).
2. Xác định chính xác các khóa và nhóm cache bị ảnh hưởng.
3. DEL / UNLINK những khóa đó; nếu Redis lỗi thì ghi lỗi và retry.
4. Chỉ xác nhận đã xử lý sau khi việc vô hiệu hóa thành công.
5. Thu dọn các hàng outbox đã xử lý theo chính sách lưu giữ.
~~~

Outbox giải quyết **khoảng trống mất sự kiện giữa DB commit và thao tác gửi sự kiện**. Nó không làm hai thao tác DB và Redis trở thành nguyên tử và không triệt tiêu độ trễ truyền sự kiện. Worker nên xử lý theo cơ chế **at least once**: event có thể đến trùng nên thao tác xóa phải idempotent. Việc `DEL` một khóa đã mất vẫn an toàn. Nếu worker **ghi đè giá trị cache** theo payload sự kiện thay vì chỉ xóa, cần kiểm soát thứ tự bằng `version`, vì sự kiện cũ đến sau không được phép thay thế dữ liệu mới.

Một hệ thống có thể kết hợp **xóa đồng bộ sau commit** để giảm độ trễ trong trường hợp bình thường với **outbox retry** để xử lý mất kết nối. Khi read-your-writes là yêu cầu bắt buộc, vẫn phải có cơ chế đọc từ nguồn hoặc kiểm tra version cho chính luồng vừa ghi.

### 6.3. Các phương án khác dùng ở đâu?

| Phương án | Hành vi | Điều kiện áp dụng |
| --- | --- | --- |
| Cache-aside + delete | Ứng dụng xóa cache khi ghi DB; lần đọc sau nạp lại | Dễ quản lý các khóa theo ID |
| Write-through | Mọi thay đổi đi qua một lớp ghi luôn cập nhật DB và cache | Cần kiểm soát được tất cả đường ghi; vẫn phải xử lý lỗi giữa hai hệ |
| Event-driven invalidation | Sự kiện cập nhật gây ra thao tác xóa qua worker | Nhiều dịch vụ cùng tiêu thụ hoặc cần theo dõi độ trễ |
| Transactional outbox + consumer | Ghi sự kiện cùng giao dịch nguồn, consumer xử lý lại được | Yêu cầu không bỏ sót thay đổi sau commit |
| TTL-only | Chỉ đợi cache tự hết hạn | Dữ liệu ít đổi, cho phép stale tương ứng TTL; thường vẫn có invalidation chủ động |

Không nên dựa vào Redis **keyspace notifications** làm nguồn sự thật về thay đổi dữ liệu trong DB: chúng phát thông báo về các thao tác trên **khóa Redis**, sử dụng Pub/Sub kiểu fire-and-forget và có thể mất thông báo khi subscriber ngắt kết nối. Redis Pub/Sub thuần cũng không thay thế outbox/broker bền vững khi cần retry sau sự cố.

## 7. TTL, cache miss và các lớp cache ảnh hưởng thế nào?

**TTL phải luôn gắn với hợp đồng dữ liệu.** Ví dụ một khóa cache được ghi lúc 10:00 với `EX 300`, nếu không bị xóa thì có thể được dùng đến khoảng 10:05. Nhưng TTL năm phút **không bảo đảm tối đa năm phút kể từ khi DB commit** trong mọi điều kiện: reader có thể nạp lại bản cũ sau lần xóa, hoặc một replica DB chậm có thể trả bản cũ để nạp cache mới. Cần đánh giá toàn bộ chuỗi đọc, ghi và đồng bộ nguồn.

Một số quy tắc triển khai:

- **Đặt TTL khi ghi giá trị:** `SET key value EX seconds`; `SET key value` không kèm tùy chọn thời hạn sẽ loại TTL cũ của khóa, trừ khi dùng lựa chọn giữ TTL có chủ đích.
- **TTL jitter:** phân tán thời điểm hết hạn của nhiều khóa, ví dụ 270–330 giây cho loại cache có cơ sở chấp nhận khoảng này, tránh hàng nghìn cache miss đồng thời.
- **Chống cache stampede:** cho các lượt đọc miss cùng khóa tái sử dụng một lần nạp (singleflight) hoặc có khóa nạp với timeout và cơ chế giải phóng đúng; cần xử lý lock hết hạn và kết quả đến muộn. Cơ chế này giảm tải nguồn, không tự sửa vấn đề stale.
- **Negative caching:** chỉ lưu kết quả “không tồn tại” khi nghiệp vụ cho phép; TTL thường nên ngắn, và thao tác tạo mới phải vô hiệu hóa kết quả âm. Phân biệt “không tìm thấy” với “DB đang lỗi”.
- **Nhiều tầng cache:** nếu có cache trong tiến trình JVM (L1), Redis (L2), CDN hoặc cache gateway, phải cập nhật/xóa cả tầng liên quan. Xóa Redis không xóa bản sao đang sống trong JVM khác.
- **Replica lag:** nếu đọc lại dữ liệu từ DB replica ngay sau một sự kiện cập nhật, có thể nạp bản cũ. Với dữ liệu yêu cầu tươi, đọc primary hoặc áp dụng cơ chế bảo đảm phiên bản/độ mới tương thích với DB.

Khi sử dụng cache có TTL được kéo dài trên mỗi lượt đọc (sliding TTL), việc đọc liên tục có thể kéo dài thời gian một bản cũ được giữ lại; tránh cấu hình này cho dữ liệu cần giới hạn tuổi bản sao rõ ràng.

## 8. Quan sát và kiểm thử tính đúng đắn

Một thiết kế cache hiệu quả cần đo **tính đúng đắn và độ tươi**, không chỉ cache hit rate. Các tín hiệu hữu ích gồm:

| Chỉ số / log | Câu hỏi cần trả lời |
| --- | --- |
| Độ trễ từ DB commit đến khi xóa khóa thành công | Cache mất bao lâu mới nhận thay đổi? |
| Tuổi sự kiện outbox lâu nhất, số lần retry, backlog | Có sự kiện nào đang bị kẹt không? |
| Lỗi `DEL`/`UNLINK`, timeout Redis, lỗi handler | Có lần vô hiệu hóa nào chưa hoàn tất? |
| `cache_hit`, `cache_miss`, thời gian nạp nguồn | Cache có đem lại lợi ích và gây áp lực DB không? |
| Version/updatedAt của dữ liệu trả về so với nguồn (kiểm tra mẫu) | Cache có trả lại dữ liệu cũ bất thường không? |

Với mỗi sự kiện thay đổi, log tối thiểu `eventId`, loại sự kiện, `tenantId`, ID dữ liệu, version nguồn, nhóm khóa bị ảnh hưởng, thời điểm commit, thời điểm xóa thành công và số lần retry. Không ghi giá trị nhạy cảm hoặc toàn bộ dữ liệu cá nhân vào log.

Bộ kiểm thử tích hợp nên có các tình huống sau:

| Kịch bản | Kết quả mong muốn |
| --- | --- |
| Đọc hai lần, không có cập nhật | Lần đầu miss và nạp DB; lần sau hit Redis |
| Update commit thành công, Redis hoạt động | Khóa liên quan bị xóa; lần đọc kế tiếp lấy giá trị mới |
| Transaction rollback | Không phát sự kiện sau commit; cache vẫn phù hợp với dữ liệu nguồn |
| DB commit thành công, Redis mất kết nối | Có sự kiện outbox chưa xử lý để retry; không làm như thể đã xóa thành công |
| Event trùng hoặc đến khác thứ tự | Lệnh xóa idempotent; nếu ghi lại cache thì không ghi đè version mới bằng version cũ |
| Đọc miss trùng lúc cập nhật | Thử lịch t1–t6 ở phần 4 và xác nhận mức nhất quán đã cam kết |
| Đổi danh mục sản phẩm | Cache chi tiết, danh mục cũ, danh mục mới và kết quả tổng hợp liên quan đều được xử lý |
| Nhiều instance với L1 cache | Mọi instance chịu ảnh hưởng đều nhận invalidation hoặc hết TTL theo chính sách |
| Bản ghi bị xóa / tạo mới sau negative cache | Không trả “không tồn tại” mãi do cache âm |
| Consumer dừng lâu rồi hoạt động lại | Xử lý backlog, có cảnh báo khi độ trễ vượt SLO |

Để bắt race condition một cách có chủ đích, đặt barrier trong bài kiểm thử: Reader A đã đọc DB v7 nhưng chưa ghi Redis; cho Writer B commit v8 và xóa cache; sau đó mới cho A ghi cache v7. Kiểm thử này giúp phát hiện sai lầm mà các bài kiểm thử tuần tự thường bỏ sót.

## 9. Tình huống thiết kế: cập nhật giá sản phẩm

Giả sử dịch vụ catalog có Redis cache chi tiết sản phẩm và danh sách tìm kiếm. API cập nhật giá được gọi 100 lần/giây; hai instance ứng dụng cùng đọc DB. Yêu cầu: trang chi tiết có thể stale ngắn, nhưng **giá dùng để chốt thanh toán phải chính xác tại thời điểm tạo giao dịch**.

Thiết kế phù hợp:

1. Trang catalog dùng cache-aside, TTL hữu hạn và khóa có `tenantId` để không dùng nhầm cache giữa tenant.
2. Khi cập nhật giá, giao dịch DB cập nhật `price` và `version`, đồng thời ghi `ProductPriceChanged` vào outbox. Worker xóa cache chi tiết và các kết quả lọc/sắp xếp giá bị ảnh hưởng.
3. Nếu muốn giảm trễ, dịch vụ ghi cũng thử xóa cache sau commit; outbox vẫn giữ trách nhiệm retry. Không được báo “đã xóa Redis” nếu lệnh Redis thất bại.
4. Luồng thanh toán đọc hoặc xác minh giá có thẩm quyền trong giao dịch tạo đơn hàng và cố định giá đã chấp nhận vào dòng đơn hàng; không tin giá hiện trong Redis hoặc giá do client gửi lên.
5. Theo dõi p95/p99 độ trễ invalidation, độ tuổi outbox, số lần xóa lỗi và tỉ lệ đọc dữ liệu có phiên bản cũ qua kiểm tra mẫu.

Bài tập mở rộng: thêm sự kiện `ProductCategoryChanged` có `oldCategoryId` và `newCategoryId`; lập danh sách khóa cần xóa, sau đó mô phỏng consumer nhận hai sự kiện đổi danh mục theo thứ tự ngược. Giải thích vì sao chỉ xóa khóa có thể tạo ra cache miss thừa nhưng ít nguy hiểm hơn việc ghi đè bằng payload cũ.

## 10. Checklist trước khi đưa vào vận hành

- Đã xác định **nguồn có thẩm quyền**, mức stale chấp nhận được và những bước bắt buộc dùng dữ liệu mới.
- Đã lập bảng **loại thay đổi → tập khóa/nhóm cache** ảnh hưởng, kể cả dữ liệu tổng hợp, xóa bản ghi và thay đổi quan hệ.
- Đã chọn thứ tự **commit nguồn → invalidation** và thiết kế retry khi Redis hoặc tiến trình ứng dụng thất bại.
- Với yêu cầu không bỏ sót event, đã có **outbox/CDC/broker bền vững** cùng cơ chế xử lý trùng, retry và giám sát backlog.
- Đã đặt TTL phù hợp, cân nhắc race nạp cache, replica lag, negative cache, L1 cache và cache stampede.
- Đã kiểm thử luồng đồng thời, rollback, timeout, sự kiện trùng/đảo thứ tự và trường hợp nhiều instance.

### Tài liệu tham khảo

- Redis, [SET command](https://redis.io/docs/latest/commands/set/) — cách `EX` và `KEEPTTL` ảnh hưởng thời hạn khóa.
- Redis, [DEL command](https://redis.io/docs/latest/commands/del/) và [UNLINK command](https://redis.io/docs/latest/commands/unlink/) — cơ chế loại khóa.
- Redis, [Keyspace notifications](https://redis.io/docs/latest/develop/pubsub/keyspace-notifications/) — giới hạn phát sự kiện dựa trên Pub/Sub.
