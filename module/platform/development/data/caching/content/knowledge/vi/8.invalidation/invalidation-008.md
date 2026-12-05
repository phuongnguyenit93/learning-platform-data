# Nhận thay đổi từ nguồn dữ liệu qua CDC

Một hệ thống cache có thể đặt TTL 5 phút cho thông tin sản phẩm, nhưng giá bán hoặc trạng thái sản phẩm có thể thay đổi ngay sau khi giá trị được nạp. Nếu chỉ đợi TTL hết, người dùng có thể tiếp tục thấy bản cũ. Một hướng xử lý là **chủ động vô hiệu hóa cache** khi nguồn dữ liệu thay đổi. Tuy nhiên, không phải mọi thay đổi đều đi qua đúng một service: dữ liệu có thể được sửa bởi tác vụ import, batch job, hệ thống quản trị hoặc một dịch vụ khác. Làm thế nào để các cache liên quan vẫn biết nguồn đã đổi?

**Change Data Capture (CDC)** là kỹ thuật thu nhận những thay đổi dữ liệu, thường từ **nhật ký giao dịch của cơ sở dữ liệu**, rồi phát chúng thành luồng sự kiện để thành phần khác xử lý. Trong bài này, CDC được dùng như **nguồn tín hiệu invalidation**: phát hiện thay đổi đã commit, xác định khóa cache bị ảnh hưởng và xóa hoặc làm mất hiệu lực chúng.

Bài thuộc chương **Vô hiệu hóa** của module **DATA_CACHING**. Mục tiêu là thiết kế cache nhằm giảm độ trễ và tải nguồn mà vẫn kiểm soát **tính đúng đắn, độ mới và dung lượng**. Ta sẽ đi từ cơ chế CDC, mapping sự kiện sang cache key, độ trễ và tính nhất quán, đến triển khai với **Redis, Caffeine, Spring Cache**, xử lý replay, chống cache stampede và quan sát vận hành.

## 1. CDC là gì và nó giải quyết điểm mù nào?

Giả sử dữ liệu sản phẩm nằm trong PostgreSQL, còn API dùng Redis để cache bản hiển thị:

```text
PostgreSQL:
  tenant-A / product-42 / price=250000

Redis:
  productView:v3:t:tenant-A:id:product-42 -> price=250000, TTL còn 240 giây
```

Một batch job đổi giá thành 240.000đ nhưng không đi qua method `updatePrice()` của ứng dụng. Nếu invalidation chỉ đặt trong method đó, cache không hề biết nguồn đã đổi.

CDC quan sát **thay đổi đã được ghi nhận vào nhật ký của nguồn** và chuyển thành một thông điệp:

```text
Product row changed:
  tenantId = tenant-A
  productId = product-42
  operation = UPDATE
  sourceRevision = 18
```

Consumer nhận thông điệp, suy ra cache key, xóa giá trị cũ để lần đọc tiếp theo nạp bản mới. Nhờ đó, dù thay đổi đến từ đường ghi nào, cache vẫn có cơ hội được vô hiệu hóa.

**Cần phân biệt:** CDC là cơ chế **phát hiện và truyền tải thay đổi**, không tự là cơ chế quản lý cache. Nó **không tự biết** bảng `products` có liên quan tới cache danh sách, trang tìm kiếm, giá theo tenant hay phân quyền. Việc biến thay đổi nguồn thành danh sách cache key phải do hệ thống thiết kế.

### Những điều CDC không tự bảo đảm

- **Không bảo đảm invalidation xảy ra ngay tại thời điểm commit.** Luôn có thể có độ trễ từ log tới connector, broker, consumer và cache.
- **Không tự tạo read-after-write consistency.** Một GET ngay sau PUT vẫn có thể gặp mục cũ nếu sự kiện chưa tới.
- **Không loại bỏ race** giữa reader đang nạp giá trị cũ và consumer vừa xóa key.
- **Không thay thế TTL hoặc chính sách lỗi.** Connector/broker/consumer có thể ngừng hoạt động.
- **Không bảo đảm sự kiện chỉ tới một lần.** Replay và giao lặp cần được chấp nhận an toàn.
- **Không thay thế kiểm tra quyền.** Key phải đúng tenant và reader vẫn phải được phân quyền.

## 2. CDC lấy thay đổi từ đâu?

Có nhiều cách quan sát thay đổi, nhưng với cơ sở dữ liệu quan hệ, **log-based CDC** thường có lợi thế vì đọc log thay đổi đã được cơ sở dữ liệu ghi nhận.

| Cách tiếp cận | Cơ chế | Ưu điểm | Giới hạn |
| --- | --- | --- | --- |
| **Log-based CDC** | Đọc WAL của PostgreSQL hoặc binary log của MySQL bằng connector | Có thể bao quát nhiều đường ghi vào DB, giảm nhu cầu sửa từng service | Cần cấu hình log/replication, quyền truy cập, giám sát lag và quản lý retention |
| **Polling theo `updated_at`** | Định kỳ truy vấn bảng tìm hàng vừa đổi | Dễ hiểu, ít phụ thuộc cơ chế log đặc thù | Có độ trễ theo chu kỳ; dễ bỏ sót DELETE, update timestamp sai hoặc thay đổi xảy ra giữa các lần quét |
| **Application events** | Service phát sự kiện sau khi ghi | Mang được ngữ nghĩa nghiệp vụ rõ ràng | Các writer khác có thể không phát event; có thể mất event khi tiến trình crash |
| **Transactional outbox** | Cùng transaction ghi dữ liệu và bản ghi sự kiện vào bảng outbox, sau đó phát đi | Gắn thay đổi nghiệp vụ và sự kiện trong cùng commit | Cần thiết kế outbox, relay và dọn bản ghi; không tự theo dõi mọi thay đổi DB ngoài ứng dụng |

Ví dụ triển khai phổ biến:

- **PostgreSQL:** thay đổi được ghi vào **Write-Ahead Log (WAL)**; connector sử dụng cơ chế logical decoding/replication theo khả năng và cấu hình nguồn.
- **MySQL:** connector đọc **binary log (binlog)** khi được cấu hình phù hợp.
- **Debezium:** hệ sinh thái connector thường được dùng để biến các thay đổi này thành sự kiện trên Kafka hoặc hạ tầng truyền sự kiện tương thích.

Tên connector, cách snapshot, định dạng message, quản lý offset và độ bao phủ DDL khác nhau theo **cơ sở dữ liệu, phiên bản và cấu hình**. Không được giả định mọi hệ thống CDC phát cùng định dạng hoặc cùng mức bảo đảm.

### Vì sao log-based CDC thường phù hợp với invalidation?

Một transaction cập nhật dữ liệu và được commit tại DB là một thay đổi **nguồn có thẩm quyền**. Connector theo dõi log có thể quan sát thay đổi đó kể cả khi writer là script quản trị hoặc batch job, miễn thao tác được nguồn ghi vào log theo cách connector hỗ trợ.

Nhưng CDC mới chỉ cho biết **có thay đổi**, không có nghĩa cache nên cập nhật giá trị ngay. Với cache-aside, **evict rồi đọc lại khi cần** thường đơn giản hơn gửi toàn bộ bản ghi qua bus và ép consumer cập nhật cache theo từng event.

## 3. Kiến trúc từ giao dịch nguồn đến cache invalidation

```mermaid
flowchart LR
    W[API / batch / admin job] --> DB[(PostgreSQL primary)]
    DB --> WAL[WAL / logical decoding]
    WAL --> CDC[CDC connector]
    CDC --> BUS[(Event broker)]
    BUS --> C[Invalidation consumer]
    C --> MAP[Mapping bảng và khóa]
    MAP --> REDIS[(Redis cache)]
    C --> FAN[Fan-out cho Caffeine L1]
    FAN --> L1[Caffeine trên từng instance]
    REQ[API GET] --> L1
    L1 --> REDIS
    REDIS --> DB
```

Đường thay đổi bao gồm:

1. **Writer ghi dữ liệu nguồn** và commit thành công.
2. **Cơ sở dữ liệu ghi log** phục vụ cơ chế CDC.
3. **Connector đọc log**, chuyển thành event; nếu cần có thể chuẩn hóa sang sự kiện nội bộ tối giản.
4. **Broker chuyển event** đến consumer; event có thể đến muộn hoặc được phát lại.
5. **Consumer xác định các cache key/vùng cache bị ảnh hưởng**, gọi invalidation hoặc cập nhật version/generation.
6. **Đường đọc cache-aside** gặp miss, truy vấn nguồn đủ mới, tái tạo giá trị và nạp cache với TTL.

**Thông điệp quan trọng:** luồng CDC thường diễn ra **bất đồng bộ sau commit**. Nói “thay đổi được lưu vào DB” và “mọi cache đã invalidated” là hai trạng thái khác nhau. Ứng dụng phải đặt hợp đồng về thời gian và hành vi trong khoảng giữa chúng.

## 4. Hiểu event CDC: CREATE, UPDATE, DELETE, snapshot

Một connector như Debezium thường cung cấp metadata về bảng nguồn, khóa chính, thao tác và giá trị **trước/sau** khi đổi. Ví dụ mô phỏng cấu trúc gần với envelope CDC; trường thực tế phụ thuộc connector và chế độ serialize:

```json
{
  "op": "u",
  "before": {
    "tenant_id": "tenant-A",
    "id": "product-42",
    "price_minor": 250000
  },
  "after": {
    "tenant_id": "tenant-A",
    "id": "product-42",
    "price_minor": 240000
  },
  "source": {
    "schema": "public",
    "table": "products"
  }
}
```

Các mã thao tác thường gặp trong envelope Debezium:

| `op` | Ý nghĩa | Invalidation thông thường |
| --- | --- | --- |
| `c` | INSERT/CREATE | Xóa dấu `NOT_FOUND` nếu đang negative-cache; làm mất hiệu lực danh sách/bộ đếm có thể thêm bản ghi |
| `u` | UPDATE | Xóa cache chi tiết và cache dẫn xuất phụ thuộc trường đã đổi |
| `d` | DELETE | Xóa cache dương theo ID và mọi kết quả tổng hợp/danh sách liên quan |
| `r` | READ từ snapshot | Bản ghi được quan sát trong đợt snapshot; **không tự mặc định là một cập nhật nghiệp vụ vừa xảy ra** |

Tùy connector còn có các dạng sự kiện khác như transaction metadata, heartbeat, tombstone hoặc truncate. **Đừng gửi mọi thông điệp trong topic trực tiếp vào hàm “xóa theo ID” mà không kiểm tra loại sự kiện.**

### Trường nào lấy khóa khi xóa?

Với DELETE, `after` thường là `null`; khóa chính cần lấy từ **record key** hoặc `before` theo cấu hình:

```json
{
  "op": "d",
  "before": {
    "tenant_id": "tenant-A",
    "id": "product-42"
  },
  "after": null
}
```

Nếu code chỉ đọc `after.id`, nó có thể lỗi hoặc bỏ qua xóa đúng lúc cần invalidation nhất. Record key có thể được lưu riêng với payload. Cần kiểm thử đúng dữ liệu phát sinh từ connector thực tế, không chỉ tạo fixture UPDATE.

### Khi khóa chính hoặc tenant thay đổi

Giả sử một bản ghi chuyển từ tenant A sang tenant B hoặc mã nhận diện thay đổi. Khi đó **cả key cũ và key mới** đều liên quan:

```text
oldKey = productView:v3:t:tenant-A:id:product-42
newKey = productView:v3:t:tenant-B:id:product-42
```

Cần làm mất hiệu lực cả hai và các vùng cache liên quan. Một số connector có thể biểu diễn cập nhật khóa chính thành chuỗi sự kiện tương đương DELETE/CREATE. Không giả định mọi UPDATE giữ nguyên record key. Việc chuyển tenant còn là thao tác nhạy cảm về phân quyền, cần cơ chế nghiệp vụ kiểm soát chặt.

## 5. Chuyển CDC row event thành tín hiệu invalidation đúng

Một **event vật lý** nói “hàng `products` đã thay đổi”; một **cache key logic** có thể chứa nhiều chiều:

```text
productById:v3:t:tenant-A:id:product-42
productCard:v2:t:tenant-A:id:product-42:lang:vi-VN
categoryPage:v4:t:tenant-A:category:bags:page:1
searchResult:v3:t:tenant-A:q:balo:sort:price:page:1
productCount:v1:t:tenant-A:category:bags
```

Các giá trị này **không phải một key**. Một lần UPDATE giá có thể ảnh hưởng card sản phẩm, trang danh sách sắp xếp theo giá và kết quả tìm kiếm, nhưng không nhất thiết ảnh hưởng mọi cache của tenant.

### Bản đồ phụ thuộc theo loại thay đổi

| CDC operation / trường đổi | Cache cần xem xét | Lưu ý |
| --- | --- | --- |
| INSERT sản phẩm | Negative cache theo ID, danh sách danh mục, tìm kiếm, bộ đếm | Một key chi tiết có thể chưa tồn tại, nhưng danh sách đang cache có thể sai |
| UPDATE tên/giá/trạng thái | Chi tiết, card, danh sách phụ thuộc, sắp xếp, search result | Phân tích **old/new category, giá, trạng thái** để biết nhóm nào bị ảnh hưởng |
| DELETE sản phẩm | Chi tiết, card, danh sách, tổng hợp; đôi khi negative metadata | DELETE phải lấy đúng ID từ record key/`before` |
| UPDATE tenant/ID | Key cũ **và** key mới, danh sách liên quan ở cả hai phạm vi | Không được làm lẫn dữ liệu giữa tenant |
| INSERT/DELETE quan hệ sản phẩm–danh mục | Các trang danh mục, bộ đếm và tìm kiếm liên quan | Không nhất thiết có thay đổi ở bảng `products` |
| UPDATE quyền/quan hệ thành viên | Cache membership hoặc phản hồi cá nhân hóa, tùy thiết kế | Không dùng cache như bằng chứng cấp quyền khi cần thu hồi tức thời |

**Cách tiếp cận thường tốt:** tạo một **lớp adapter** chuyển sự kiện CDC vật lý thành một sự kiện nội bộ có ý nghĩa, chẳng hạn:

```json
{
  "eventType": "ProductCacheInvalidationRequested",
  "tenantId": "tenant-A",
  "productId": "product-42",
  "oldCategoryId": "bags",
  "newCategoryId": "backpacks",
  "sourceRevision": 18,
  "sourceOperation": "UPDATE"
}
```

Đây là **hợp đồng do ứng dụng tự định nghĩa**, không phải payload Debezium mặc định. Adapter phải xác minh trường bắt buộc, phiên bản schema và loại sự kiện trước khi xuất bản. Nếu chỉ cần xóa cache, không nên đưa toàn bộ dữ liệu cá nhân hoặc payload business nhạy cảm vào event downstream.

### Không xóa toàn bộ cache khi chưa cần

Một giải pháp “mỗi UPDATE đều `clear()` toàn bộ cache” có thể đơn giản về code nhưng làm giảm hit rate, gây **cache stampede** và ảnh hưởng tenant không liên quan. Chọn một chiến lược theo mức độ phụ thuộc:

- **Evict theo key cụ thể** khi biết ID và variant.
- **Evict theo chỉ mục các key dẫn xuất** đã được theo dõi hoặc bằng các key thế hệ.
- **Tăng generation cho nhóm cache** nếu không thể liệt kê mọi query/filter phụ thuộc.
- **TTL ngắn làm fallback** khi quan hệ phụ thuộc không thể theo dõi chính xác với chi phí hợp lý.

Ví dụ danh sách tùy ý có hàng triệu tổ hợp filter không thể dễ dàng `SCAN` tất cả key khi giá đổi. Có thể dùng key gồm `catalogGeneration` do tenant hoặc nhóm dữ liệu quản lý, để lượt đọc sau chuyển sang namespace mới; cần kế hoạch dọn các key thuộc generation cũ bằng TTL.

## 6. Ví dụ đường đọc/consumer với Spring Cache và Redis

Giả sử `productByIdV3` là tên cache Spring Redis và khóa logic được tạo đồng nhất ở cả nhánh đọc và invalidation.

```java
package com.example.catalog.cache;

import java.util.UUID;

public final class ProductCacheKeys {
    private ProductCacheKeys() {}

    public static String byId(UUID tenantId, UUID productId) {
        if (tenantId == null || productId == null) {
            throw new IllegalArgumentException("Missing tenantId/productId");
        }
        return "t:" + tenantId + ":p:" + productId;
    }
}
```

Reader minh họa:

```java
@Service
public class CachedProductReader {
    private final ProductRepository repository;

    @Cacheable(
        cacheNames = "productByIdV3",
        key = "T(com.example.catalog.cache.ProductCacheKeys).byId(#p0, #p1)",
        unless = "#result == null"
    )
    public ProductView read(UUID tenantId, UUID productId) {
        return repository.findByTenantIdAndId(tenantId, productId)
            .map(ProductView::from)
            .orElse(null);
    }
}
```

**Quan trọng:** đây là **khung hướng dẫn**, chưa đủ import, constructor, DTO, repository và cấu hình để biên dịch độc lập. Cần **kiểm tra quyền của actor trước khi gọi** reader. `@Cacheable` có thể trả cache hit mà không chạy thân phương thức, nên đặt phân quyền **chỉ** trong thân reader là sai. Query nguồn cũng phải lọc tenant.

### Consumer xử lý sự kiện đã được chuẩn hóa

Để minh họa đơn giản, giả sử một adapter đã nhận sự kiện CDC thô, xác thực schema và phát ra `ProductChanged` với ID UUID:

```java
public record ProductChanged(UUID tenantId, UUID productId,
                             long sourceRevision) {}

@Component
public class ProductCacheInvalidationConsumer {
    private final CacheManager cacheManager;

    // Hình thức listener/ack thực tế phụ thuộc Spring Kafka config.
    @KafkaListener(
        topics = "cache.products.changed",
        groupId = "product-cache-redis-invalidator"
    )
    public void onMessage(ProductChanged event, Acknowledgment ack) {
        Cache cache = cacheManager.getCache("productByIdV3");
        if (cache == null) {
            throw new IllegalStateException("Cache region missing");
        }

        String key = ProductCacheKeys.byId(
            event.tenantId(), event.productId());

        cache.evict(key);  // không ghi đè cache bằng payload CDC
        // Invalidate cache danh sách/tổng hợp liên quan qua
        // dependency map hoặc generation/version.
        ack.acknowledge(); // chỉ xác nhận sau khi xử lý thành công
    }
}
```

Ví dụ chỉ minh họa **thứ tự xử lý**; cần cấu hình manual acknowledgment, retry/error handler, serializer, transaction boundary và định nghĩa sự kiện tương ứng. `ack.acknowledge()` không có ý nghĩa “đã xóa trên mọi node” nếu cache là Caffeine cục bộ. Một `Cache.evict()` cũng không thay thế bảo đảm giao event bền vững hoặc kiểm tra thời điểm cache thực sự phản ánh thay đổi.

**Cách dùng Redis với Spring Cache:** tên cache thường tham gia prefix key vật lý (ví dụ `productByIdV3::...`) theo cấu hình `RedisCacheManager`. Không tự xóa một key Redis đoán theo tên logic nếu prefix/serializer khác; dùng cùng `CacheManager` và cùng hàm tạo key trên mọi đường.

### Tại sao consumer thường evict thay vì ghi giá trị từ CDC?

CDC event có thể đến **sau nhiều sự kiện khác** hoặc chứa cấu trúc bảng không phù hợp DTO hiển thị. Nếu trực tiếp ghi payload CDC vào cache, consumer có thể:

- Ghi **phiên bản cũ** sau phiên bản mới.
- Ghi những trường chưa được chuẩn hóa hoặc chưa áp chính sách quyền/biểu diễn.
- Không bao gồm dữ liệu từ các bảng join cần để dựng DTO.
- Vô tình kéo dài TTL của một giá trị đã lỗi thời.

**Evict và để reader tái tạo từ nguồn đủ mới** thường đơn giản, dễ phục hồi hơn. Tuy vậy, evict vẫn có race và chi phí miss; với throughput cao, version guard hoặc cơ chế cập nhật có thứ tự có thể cần thiết.

## 7. Caffeine cục bộ: không nhầm consumer group với broadcast

Đây là một bẫy quan trọng khi cache phân tán.

Giả sử dịch vụ có **6 instance**, mỗi instance có một Caffeine L1. Nếu cả 6 instance tạo consumer Kafka trong **cùng một consumer group** cho topic invalidation, Kafka phân phối **mỗi record tới một consumer trong group** (trong điều kiện phân phối thông thường theo partition), **không gửi cùng record tới cả 6 instance**.

Kết quả: chỉ một instance xóa L1 của nó; 5 instance còn lại có thể giữ giá trị cũ.

```text
Kafka topic ProductChanged
       |
       +--> group = service-invalidator
                 |
                 +--> instance A nhận event, xóa L1 A
                 +--> instance B không nhận event, L1 B còn cũ
                 +--> instance C không nhận event, L1 C còn cũ
```

Các phương án phù hợp tùy hệ thống:

| Phương án | Ý tưởng | Điểm phải kiểm soát |
| --- | --- | --- |
| **Redis L2 dùng chung, L1 TTL ngắn** | CDC consumer group xóa Redis; L1 tự hết hạn theo hạn ngắn | Không có invalidation tức thì ở L1; tính tổng stale budget |
| **Fan-out tới mọi instance** | Consumer trung tâm phát thông báo qua pub/sub hoặc kênh broadcast | Pub/sub không bền vững có thể mất thông báo; phải có TTL/reconciliation |
| **Mỗi instance có subscription độc lập** | Từng node nhận event cho vùng L1 của mình | Quản lý nhóm/offset/chu kỳ sống và nhiều consumer theo instance khá phức tạp |
| **Version/generation check** | L1 chỉ được dùng nếu metadata còn trùng generation chung | Có thêm chi phí kiểm tra và xử lý sự cố nơi giữ generation |
| **Bỏ L1 với dữ liệu cần cập nhật nhanh** | Chỉ dùng Redis chia sẻ hoặc đọc nguồn có thẩm quyền | Tăng latency so với L1 nhưng đơn giản hóa nhất quán |

**Không thể khẳng định “CDC đã đến Redis” nghĩa là mọi Caffeine đã sạch.** Nếu dùng pub/sub để báo L1, phải thiết kế hành vi khi một node offline, reconnect hoặc bỏ sót thông báo. Một TTL/hard age phù hợp có thể là cơ chế giới hạn hậu quả; với quyết định nhạy cảm, nên dùng đường đọc nhất quán hơn.

## 8. Giao sự kiện ít nhất một lần, replay và tính idempotent

Một pipeline CDC có thể có nhiều điểm lưu offset: connector theo dõi vị trí log nguồn, broker lưu record, consumer group theo dõi vị trí xử lý. Khi crash hoặc rebalance, sự kiện có thể được **gửi lại**.

```text
Consumer nhận UPDATE product-42
  -> DEL Redis thành công
  -> crash trước khi commit offset
Consumer khởi động lại
  -> nhận lại UPDATE product-42
  -> DEL Redis lần thứ hai
```

Với invalidation kiểu **xóa key**, xử lý lặp thường là **idempotent về thao tác xóa**: xóa một key đã vắng mặt vẫn an toàn theo nghĩa không gây lỗi giá trị. Dù vậy, phát lại một event cũ có thể xóa một giá trị mới đang cache, dẫn đến miss không cần thiết. Nếu event volume lớn, việc xóa trùng nhiều có thể làm giảm hit rate mạnh.

Phân biệt:

- **At-least-once delivery:** event có thể lặp, nhưng hệ thống cố tránh mất event khi thành phần phục hồi đúng cấu hình.
- **At-most-once delivery:** có khả năng mất event nếu xác nhận trước khi thực hiện invalidation.
- **Exactly-once trong một số phạm vi broker/processing:** không tự tạo một giao dịch nguyên tử chung giữa PostgreSQL, Kafka và Redis/Caffeine; không nên dùng khẩu hiệu “exactly once” để bỏ qua thiết kế retry/idempotency.

### Quy tắc xác nhận xử lý

1. **Xác minh event** có schema, loại và khóa hợp lệ.
2. **Xác định mọi invalidation cần thực hiện.**
3. **Thực hiện invalidation có thể retry**, báo lỗi rõ nếu cache/bus không truy cập được.
4. **Chỉ commit offset/ack sau khi xử lý thành công** theo cơ chế consumer đã chọn.
5. Khi lỗi tạm thời, retry có backoff và giới hạn; khi lỗi dữ liệu vĩnh viễn, dùng **dead-letter/quarantine** và vận hành khôi phục, không âm thầm bỏ qua.
6. Khi một phần cache đã xóa nhưng phần khác chưa xóa, retry cần **chịu được thực hiện lặp**.

Nếu chọn bỏ qua lỗi Redis và vẫn ack, bạn đang chấp nhận mất invalidation; cần TTL và giới hạn stale tương ứng, cùng alert khi invalidation không thành công.

## 9. Thứ tự event và phiên bản dữ liệu

Các event có thể đến **không đồng thời** giữa nhiều bảng, nhiều partition hoặc nhiều consumer. Kafka giữ thứ tự **trong một partition**, không bảo đảm thứ tự toàn cục giữa các partition. Nếu muốn giữ thứ tự các thay đổi của **cùng đối tượng**, chọn partition key ổn định cho đối tượng đó (ví dụ `tenantId + productId`) ở đoạn pipeline do mình kiểm soát.

Một CDC raw stream từ nhiều bảng chưa chắc cung cấp toàn bộ thay đổi nghiệp vụ dưới một thứ tự đơn giản: thay đổi sản phẩm, danh mục và bảng quan hệ có thể ở các topic khác nhau.

### Xóa hay cập nhật: khác nhau về rủi ro thứ tự

```text
DB: v10 -> v11 -> v12
Event v11 đến sau event v12

Nếu consumer chỉ evict:
  v12: DEL key
  v11: DEL key tiếp
  => chủ yếu tạo thêm cache miss

Nếu consumer dùng payload để cache.put:
  v12: SET value v12
  v11: SET value v11
  => dữ liệu bị hạ về v11 (sai)
```

Nếu phải cập nhật trực tiếp cache bằng payload sự kiện, cần so phiên bản nguồn và thực hiện **compare-and-set/fencing nguyên tử** tương ứng. Một cặp `GET currentVersion` rồi `SET newValue` riêng lẻ có thể race giữa nhiều consumer. Với Redis có thể cân nhắc Lua script/transaction phù hợp; với Caffeine cần phối hợp trên từng instance.

**Không tự lấy thời gian event hoặc offset Kafka làm thứ tự bản ghi trên mọi partition.** Event timestamp có thể lệch đồng hồ, còn offset chỉ có nghĩa trong một partition. Ưu tiên **business revision** tăng đơn điệu của đối tượng hoặc position có ngữ nghĩa đã xác định trong nguồn; khi không có thứ tự tin cậy, evict và đọc lại từ nguồn thường an toàn hơn update trực tiếp.

## 10. Hai race quan trọng dù CDC đọc từ log đã commit

CDC nhìn thấy thay đổi sau commit, nhưng **xóa cache sau commit chưa đủ để chứng minh mọi lần đọc kế tiếp thấy giá trị mới**.

### Race A: reader cũ nạp lại sau lần xóa

```mermaid
sequenceDiagram
    participant R as Reader
    participant DB as Database
    participant W as Writer
    participant C as Cache
    participant CDC as CDC consumer
    R->>C: GET -> miss
    R->>DB: SELECT product-42
    DB-->>R: Phiên bản v10
    W->>DB: UPDATE v11 + COMMIT
    CDC->>C: DEL product-42
    R->>C: SET phiên bản v10
    Note over C: Giá trị cũ sống lại sau invalidation
```

Đây là **stale-fill race**. Cơ chế CDC vẫn hoạt động đúng nhưng một request đọc đã bắt đầu trước commit có thể ghi bản cũ sau khi consumer xóa cache.

Các mức ứng phó:

- TTL ngắn/hard deadline làm **giới hạn hậu quả**, nếu nghiệp vụ chấp nhận nhất quán cuối cùng.
- **Generation/version guard:** request chụp generation trước khi đọc nguồn; chỉ được fill nếu generation chưa đổi, bằng kiểm tra và ghi nguyên tử phù hợp.
- **Đọc có kiểm tra revision:** nếu sourceRevision thấp hơn mốc tối thiểu đã biết, không nạp hoặc không phục vụ nó.
- **Đường đọc có thẩm quyền với yêu cầu read-after-write:** bypass cache chưa xác minh hoặc đợi nguồn/replica đạt revision cần thiết.

Một thao tác `DEL` đơn lẻ trong Redis **không cung cấp** generation guard. Nếu chọn cơ chế fencing, phải thiết kế nơi lưu generation và tính nguyên tử thực sự.

### Race B: cache bị xóa nhưng reader nạp từ replica còn cũ

```text
T0  PostgreSQL primary commit v11
T1  CDC consumer DEL key
T2  Reader cache miss, đọc read replica còn ở v10
T3  Reader SET v10 với TTL mới
T4  Replica mới apply v11
```

Hệ quả: CDC đã phát hiện đúng thay đổi, nhưng việc nạp cache từ nguồn **chưa bắt kịp** vẫn đưa dữ liệu cũ trở lại.

Khi cần mức nhất quán cao, có thể đọc lại từ **primary**, chờ replica đạt vị trí replication cần thiết, hoặc kiểm tra revision tối thiểu trước khi cache. Nếu chỉ cần “thấy bản mới trong vài giây”, TTL và giới hạn replication lag có thể đủ, nhưng cần được đo.

## 11. Snapshot ban đầu, tái khởi động và mất log

Khi thiết lập CDC lần đầu, connector có thể cần **snapshot** các hàng hiện có rồi mới theo dõi thay đổi trong log. Điều này khác với sự kiện thay đổi nghiệp vụ vừa commit.

Ví dụ, một bảng 20 triệu hàng có thể tạo lượng lớn sự kiện đọc snapshot. Nếu consumer cứ nhận `op=r` rồi xóa tất cả các key tương ứng, cache có thể bị **làm lạnh hàng loạt**, khiến QPS nguồn tăng đột biến dù không có thay đổi nghiệp vụ mới.

Cần quyết định rõ:

- **Bootstrap lần đầu:** hệ thống đã có cache cũ hay sẽ dùng namespace mới? Có cần invalidation toàn vùng một lần có kế hoạch, thay vì 20 triệu lệnh xóa?
- **Snapshot `r`:** xem như trạng thái ban đầu hay tín hiệu làm mất hiệu lực? Không đối xử mù quáng như UPDATE thông thường.
- **Snapshot → stream continuity:** connector phải cấu hình đảm bảo không bỏ sót thay đổi xảy ra trong lúc snapshot theo cơ chế mà nó hỗ trợ.
- **Restart/resnapshot:** offset log nguồn và offset consumer đã giữ đúng chưa? Có thể replay bao nhiêu event?
- **Log retention:** nếu connector ngừng quá lâu và WAL/binlog cần thiết đã bị xóa, không thể giả định tiếp tục đọc từ vị trí cũ.

Nếu xuất hiện **khoảng trống sự kiện không thể khôi phục**, các cache liên quan có thể đã sai mà không ai biết. Một kế hoạch phục hồi có thể là:

1. Đưa consumer/connector về trạng thái an toàn và báo sự cố.
2. Xác định khoảng dữ liệu/thời gian bị mất.
3. **Invalidate theo namespace/generation** hoặc làm lạnh có kiểm soát các vùng không còn đáng tin.
4. Thực hiện snapshot/reconciliation theo cơ chế phù hợp.
5. Cho phép traffic bình thường khi đã khôi phục độ tin cậy hoặc áp chế độ suy giảm có kiểm soát.

Việc **giữ WAL/binlog** có chi phí và rủi ro đầy đĩa nếu connector bị kẹt. Giám sát replication slot, vị trí connector và tình trạng retention phải là một phần của vận hành CDC.

## 12. Tính độ trễ từ commit tới cache được vô hiệu hóa

Gọi:

- `t_commit`: thời điểm giao dịch nguồn commit.
- `t_captured`: thời điểm connector đã đọc và phát event.
- `t_published`: thời điểm event có thể được consumer nhận từ broker.
- `t_processed`: thời điểm consumer hoàn tất invalidation tại tầng cache mục tiêu.
- `t_visible`: thời điểm đường đọc thực tế bắt đầu phản ánh phiên bản mới.

Độ trễ invalidation:

\[
L_{\text{invalidate}}=t_{\text{processed}}-t_{\text{commit}}
\]

Độ trễ người dùng nhìn thấy giá trị mới:

\[
L_{\text{visible}}=t_{\text{visible}}-t_{\text{commit}}
\]

**Hai số này không nhất thiết bằng nhau.** Caffeine L1 có thể còn cũ, reader có thể nạp từ replica chưa đồng bộ, hoặc request đang xử lý từ trước có thể trả bản cũ sau khi consumer đã xóa Redis.

Một bảng ngân sách minh họa (giả định, không phải ngưỡng chuẩn):

| Chặng | Ngân sách thiết kế minh họa |
| --- | ---: |
| Commit → CDC connector nhận | 200 ms |
| Connector → broker / queue | 300 ms |
| Broker → consumer bắt đầu xử lý | 300 ms |
| Consumer → Redis invalidation | 100 ms |
| Lan truyền L1 và đường đọc lại nguồn | 600 ms |
| **Tổng mục tiêu danh nghĩa** | **1.500 ms** |

Đây là **phân bổ mục tiêu**, không phải bảo đảm: connector delay, consumer backlog, broker retry, GC pause hoặc DB replica lag có thể vượt ngân sách. Nếu nghiệp vụ đòi hỏi **giới hạn cứng**, chỉ dựa vào CDC bất đồng bộ là chưa đủ; đường đọc phải có cơ chế cưỡng chế không trả bản vượt giới hạn hoặc trả lỗi/degrade mode.

### TTL còn vai trò gì khi đã có CDC?

TTL là **lưới an toàn** khi event chậm hoặc mất. Ví dụ Redis TTL 60 giây có thể hạn chế thời gian giữ một key cũ **trong một cache đơn tầng nạp từ nguồn đủ mới**, nhưng không chứng minh toàn hệ thống phản ánh thay đổi trong đúng 60 giây khi có L1 nhiều tầng, replica lag, refresh sai hoặc stale-fill.

Hãy xác định **SLO** như “99,9% cập nhật catalog nhìn thấy trong 2 giây” và **fallback behavior** khi không đạt, thay vì tuyên bố CDC luôn cập nhật tức thời.

## 13. Cần quan sát những gì trong pipeline?

Chỉ số cần theo dõi ở **cả pipeline và cache**:

| Nhóm | Chỉ số / tín hiệu | Tại sao quan trọng |
| --- | --- | --- |
| **CDC connector** | Trạng thái running/failed, số event đọc, lỗi decode/serialize | Phát hiện connector ngừng đọc log |
| **Nguồn log** | WAL/binlog lag, replication slot lag, log retention/disk | Tránh mất sự kiện và đầy đĩa |
| **Broker** | Event publish rate, lỗi publish, queue size, retention | Phát hiện nghẽn kênh truyền |
| **Consumer** | Consumer lag, retry, DLQ/quarantine, lỗi ack | Phát hiện sự kiện chưa được invalidated |
| **Invalidation** | `invalidation_attempt_total`, `success_total`, `failure_total` theo cache region | Xác nhận xử lý xóa cache thực sự chạy |
| **Độ trễ** | Commit-to-invalidate p50/p95/p99; commit-to-visible | Phân biệt pipeline nhanh với dữ liệu thực sự mới |
| **Cache** | Hit/miss, TTL expiration, eviction, key cardinality, memory | Invalidation quá rộng có thể làm giảm hit rate |
| **Nguồn đọc** | QPS, p95/p99 latency, lỗi DB và stampede | Phát hiện nhiều request cùng nạp khi cache lạnh |
| **Độ đúng** | Stale-read sample, version mismatch, lỗi tenant scope | Phát hiện nguồn cũ được nạp lại |
| **Fan-out L1** | Số node đã nhận invalidation, reconnect/missed message | Redis sạch không đồng nghĩa các L1 đều sạch |

**Đừng dựa vào một metric “Kafka consumer lag = 0”.** Nó chỉ nói consumer theo kịp offset trong phạm vi đo, không đảm bảo đã xóa đúng mọi key, không có lỗi mapping, không bỏ sót tầng L1 và không có stale-fill.

Metrics nên gắn **cache name, event type, connector/topic, nhóm lỗi**; tránh gắn mọi `tenantId`, `productId` hoặc `userId` làm label có cardinality vô hạn. Với lỗi cụ thể, lưu structured log có giới hạn quyền, tránh ghi payload hoặc PII không cần thiết.

### Cảnh báo và runbook tối thiểu

- Connector/consumer dừng hoặc lag tăng vượt ngưỡng.
- Số event CDC giảm bất thường trong khi DB vẫn có ghi.
- Invalidation failures hoặc DLQ > 0 quá ngưỡng.
- WAL/binlog retention gần giới hạn.
- Event-to-visible vượt SLO.
- Hit rate rơi mạnh và DB QPS tăng sau snapshot/replay/deploy.
- L1 subscriber mất kết nối hoặc không nhận được heartbeat.

Runbook phải mô tả: kiểm tra nguồn → connector → broker → consumer → cache → đường đọc; khi nào retry, replay, tăng generation, dọn cache có kiểm soát hoặc chuyển sang đọc nguồn.

## 14. Bảo mật và giới hạn dữ liệu CDC

Log-based CDC có thể chứa **giá trị hàng trước và sau khi thay đổi**, bao gồm dữ liệu khách hàng, mã định danh hoặc trường nhạy cảm. Đừng xem CDC chỉ là một topic kỹ thuật vô hại.

Nguyên tắc:

1. **Cấp quyền tối thiểu** cho tài khoản CDC; hạn chế bảng, schema và trường được đọc khi khả thi.
2. **Giới hạn topic và consumer** được phép nhận sự kiện; dùng xác thực/mã hóa cho đường truyền và dữ liệu lưu trữ theo chính sách hệ thống.
3. **Giảm dữ liệu trước khi lan rộng:** với invalidation, thường chỉ cần event type, tenant ID, record ID, revision và metadata hạn chế.
4. **Không log nguyên payload CDC** vào hệ thống log phổ biến; kiểm soát retention và quyền truy cập.
5. **Kiểm tra tenant scope** khi tạo key invalidation; không dùng ID thiếu tenant cho cache multi-tenant.
6. **Phân quyền ở đường GET:** một event CDC hợp lệ **không cấp quyền** cho người gọi đọc giá trị cache.
7. **Cập nhật schema có kế hoạch:** thay đổi tên bảng/field hoặc định dạng event có thể khiến consumer silently bỏ sót invalidation nếu không kiểm chứng.

Nếu cache phụ thuộc thông tin phân quyền hoặc trạng thái thu hồi quyền, không thể mặc định “CDC sớm thôi” là đủ cho quyết định an toàn. Quyết định nhạy cảm có thể cần đọc trực tiếp nguồn chính hoặc cơ chế version kiểm tra ngay tại request.

## 15. Khi nào chọn CDC, outbox hoặc invalidation trực tiếp?

| Đặc điểm hệ thống | Hướng triển khai cần cân nhắc |
| --- | --- |
| Nhiều ứng dụng, batch job và công cụ quản trị ghi chung một DB | **CDC** có lợi để quan sát các thay đổi ở mức bảng |
| Một service sở hữu toàn bộ ghi và cần phản ánh nhanh tại điểm ghi | Invalidation sau commit có thể đơn giản hơn, kết hợp TTL fallback |
| Cần sự kiện **ngữ nghĩa nghiệp vụ** như `OrderPaid`, `CustomerMerged` | **Transactional outbox** thường rõ hơn row event, vì CDC bảng không luôn biểu thị một nghiệp vụ hoàn chỉnh |
| Muốn lấy cả thay đổi bảng do tác vụ không qua service thực hiện | CDC có thể bổ sung đường tín hiệu mà application event bỏ sót |
| Cache phụ thuộc nhiều bảng, filter động hoặc tổng hợp | Dùng adapter/dependency map và generation; không chỉ `DEL table:id` |
| Cần read-after-write ngay lập tức và không cho phép stale | Chỉ CDC bất đồng bộ **không đủ**; cần đường đọc có thẩm quyền hoặc version/fencing |
| Dữ liệu thay đổi ít, chấp nhận stale lâu và hệ thống đơn giản | TTL/invalidation tại service có thể đủ, không nhất thiết triển khai CDC phức tạp |

**CDC và outbox có thể kết hợp.** Một ứng dụng ghi bản ghi outbox trong cùng transaction với thay đổi nguồn, sau đó CDC connector phát các bản ghi outbox; consumer nhận event đã mang ý nghĩa nghiệp vụ. Cách này khác với việc đọc mọi cập nhật row từ bảng sản phẩm rồi suy luận ý nghĩa.

Trước khi chọn, phải tính chi phí hạ tầng, offset/replay, schema evolution, lag, độ mới, bảo mật, khối lượng sự kiện và khả năng vận hành khi connector gián đoạn.

## 16. Bài tập tình huống: catalog nhiều tenant có Redis và Caffeine

Một dịch vụ catalog có cấu trúc:

```text
PostgreSQL primary
  |-- Debezium CDC -> Kafka -> invalidation consumer
  |
  +-- Read replica (thỉnh thoảng chậm 4 giây)

API có 4 instance:
  Caffeine L1 tại mỗi instance, TTL 15 giây
  Redis L2 dùng chung, TTL 90 giây

Các cache:
  productById:v3:t:<tenantId>:id:<productId>
  categoryPage:v2:t:<tenantId>:category:<id>:page:<n>
  productCount:v1:t:<tenantId>:category:<id>
```

Một admin của tenant A chuyển `product-42` từ danh mục `bags` sang `backpacks`, đồng thời đổi giá từ 250.000đ thành 240.000đ. Transaction commit thành công. CDC event UPDATE đến Kafka sau 800 ms. Consumer group hiện có 4 consumer, mỗi API instance là một member; mỗi consumer chỉ xóa Caffeine cục bộ của mình.

**Hãy giải quyết các câu hỏi:**

1. Vì sao chỉ một instance nhận CDC event trong consumer group **không đủ** để làm sạch cả bốn Caffeine L1?
2. Những cache key nào phải xem xét invalidation khi thay đổi cả **oldCategory** và **newCategory**? Vì sao xóa một product key là chưa đủ?
3. Nếu Redis được xóa ở `T=800ms` nhưng lượt đọc ở `T=1s` tới replica đang trễ, điều gì có thể xảy ra?
4. Làm sao tránh một request bắt đầu trước commit ghi phiên bản cũ vào Redis sau invalidation?
5. Nếu consumer crash **sau khi xóa Redis nhưng trước ack**, khi event được replay phải bảo đảm điều gì?
6. Nếu connector offline trong 3 giờ và WAL cần thiết bị xóa trước khi khôi phục, cần xử lý độ tin cậy cache như thế nào?
7. Đặt SLO “99% cập nhật nhìn thấy trong 2 giây” có đủ để cho phép quyết định chốt giá dựa trên cache không?
8. Các metrics nào chứng minh pipeline nhận sự kiện, xóa đúng key và người dùng cuối thực sự thấy bản mới?

### Gợi ý hướng giải

- **Consumer group không broadcast.** Dùng một consumer group xử lý Redis chung, kèm fan-out/TTL hoặc generation bảo vệ tất cả L1, hoặc một thiết kế subscription khác có bảo đảm phù hợp.
- Cần invalidate product detail/card, **các trang category cũ và mới**, số lượng sản phẩm của hai danh mục và cache search/sort phụ thuộc nếu có. Thông tin `before` và `after` giúp xác định phạm vi.
- Khi replica trễ, **xóa cache chưa đủ**. Đọc primary, đợi replica đạt revision hoặc xác minh version trước khi fill nếu yêu cầu độ mới chặt.
- Để tránh **stale fill**, dùng generation/revision guard nguyên tử nếu cần bảo đảm mạnh; TTL ngắn chỉ giới hạn hậu quả.
- Replay một lệnh evict phải an toàn, idempotent; ack sau khi xử lý thành công, có retry/backoff và theo dõi lag.
- Nếu đã **mất khoảng log**, không được khẳng định cache còn đáng tin; phải có phương án namespace generation, làm lạnh có kiểm soát hoặc reconciliation.
- Cache phục vụ giá tham khảo có thể chấp nhận SLO 99%, nhưng **chốt giá** cần điều kiện nghiệp vụ có thẩm quyền.

### Checklist triển khai CDC cho invalidation

- [ ] Xác định đúng bảng nguồn, loại thay đổi và quan hệ với mọi cache key dẫn xuất.
- [ ] Kiểm tra event `CREATE / UPDATE / DELETE / snapshot`, record key, `before`/`after`, PK và tenant change.
- [ ] Có hợp đồng chuyển raw CDC event thành event invalidation nội bộ, version và schema validation.
- [ ] Consumer xử lý replay/lặp và ack **sau** khi invalidation thành công.
- [ ] Có retry, DLQ/quarantine, cảnh báo lag và runbook khi lỗi hoặc mất log.
- [ ] Phân biệt Redis dùng chung với Caffeine L1 ở mỗi instance; đã thiết kế fan-out hoặc TTL/generation phù hợp.
- [ ] Xử lý stale-fill race, replica lag và trường hợp invalidation đến muộn.
- [ ] Có TTL dự phòng, kế hoạch cold cache/stampede, và giới hạn độ mới đã được nghiệp vụ chấp nhận.
- [ ] Đo commit-to-invalidate **và** commit-to-visible, không chỉ Kafka consumer lag.
- [ ] Bảo mật dữ liệu CDC, hạn chế PII trong message/log và phân quyền trước cache hit.

## Kết luận

**CDC cho phép phát hiện thay đổi từ nguồn dữ liệu ngay cả khi chúng không đi qua phương thức ghi của ứng dụng**, từ đó phát tín hiệu làm mất hiệu lực cache chủ động thay vì chỉ chờ TTL. Tuy nhiên, CDC là một **pipeline bất đồng bộ**: sự kiện có thể trễ, phát lại, sai thứ tự hoặc bị mất khi hạ tầng gặp sự cố. Một hệ thống đúng cần ánh xạ sự kiện sang **đúng khóa và các dữ liệu dẫn xuất**, phân biệt Redis chung với Caffeine từng instance, kiểm soát replay, snapshot, replica lag và stale-fill race. Kết hợp CDC với **TTL dự phòng, version/generation khi cần, chống stampede và quan sát commit-to-visible** sẽ giúp cache vừa giảm độ trễ và tải nguồn, vừa giữ độ mới trong giới hạn mà nghiệp vụ thực sự cho phép.
