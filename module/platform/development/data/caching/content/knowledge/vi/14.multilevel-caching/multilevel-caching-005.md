# Lan truyền vô hiệu hóa từ tầng dùng chung tới L1

## 1. Vấn đề: Redis đã xóa key nhưng ứng dụng vẫn trả dữ liệu cũ

Trong chương **Cache nhiều tầng** của module **DATA_CACHING**, một cấu trúc quen thuộc là **L1 nằm trong bộ nhớ của từng instance** và **L2 được chia sẻ bởi toàn cụm**:

~~~text
                 +--> API pod A --> Caffeine L1 A --+
                 |                                  |
Client / LB -----+--> API pod B --> Caffeine L1 B --+--> Redis L2 --> Database
                 |                                  |
                 +--> API pod C --> Caffeine L1 C --+
~~~

L1 dùng Caffeine cho phép trả những key nóng mà không cần round trip tới Redis. L2 dùng Redis chia sẻ những bản sao đã nạp, giảm truy vấn xuống database khi một pod miss L1. Nhưng điều đó tạo một vấn đề nhất quán:

> **Xóa hoặc cập nhật key trong Redis L2 không tự động làm mất hiệu lực cùng dữ liệu ở Caffeine L1 của các JVM khác.**

Giả sử giá sản phẩm `P123` là 500.000 VND tại database, Redis và cả ba L1. Lúc 09:00, người vận hành đổi giá thành 450.000 VND, transaction database commit và writer xóa key Redis. Pod A vẫn có bản 500.000 VND trong Caffeine. Request đi qua pod A **hit ngay L1** và không chạm Redis; người dùng nhận giá cũ dù lệnh xóa Redis đã trả thành công.

Mục tiêu bài học là thiết kế đường **lan truyền vô hiệu hóa từ tầng dùng chung tới mọi L1 liên quan** sao cho:

1. Xác định đúng cache key và tập instance phải nhận thông báo.
2. Hiểu giới hạn của Redis Pub/Sub, keyspace notifications, durable stream và consumer group.
3. Không mất an toàn khi pod offline, event đến chậm, gửi lặp hoặc sai thứ tự.
4. Ngăn việc **loader đang chạy điền lại bản cũ** sau khi L1 đã invalidation.
5. Kiểm soát TTL và tuổi dữ liệu **xuyên tầng**, thay vì vô tình gia hạn một snapshot đã cũ.
6. Đo được thời gian từ commit đến lúc L1 ngừng phục vụ bản cũ, cùng tác động lên DB QPS và p99.

DATA_CACHING hướng tới **giảm độ trễ và tải nguồn dữ liệu mà vẫn kiểm soát tính đúng đắn, độ mới và dung lượng**. Vì vậy, giải pháp invalidation phải giữ cả độ mới lẫn tính sẵn sàng và khả năng vận hành, không chỉ phát một message rồi coi công việc hoàn tất.

## 2. Bốn khái niệm cần phân biệt

| Thuật ngữ | Bản chất | Điểm dễ nhầm |
| --- | --- | --- |
| **L1 local cache** | Cache trong JVM/process, ví dụ Caffeine; mỗi pod giữ bộ key riêng | Không nhận thay đổi của Redis hoặc pod khác một cách tự động |
| **L2 shared cache** | Redis/cache qua mạng, nhiều pod cùng tra cứu | Một lệnh `DEL` chỉ xóa dữ liệu tại L2, không chạm object L1 |
| **Invalidation signal** | Thông báo bản sao không còn được tin cậy; có thể mang key, revision, epoch | Phát thành công không có nghĩa mọi instance đã áp dụng |
| **Freshness budget** | Tuổi dữ liệu được phép dùng so với nguồn theo hợp đồng | TTL L1 và TTL L2 riêng lẻ không tự bảo đảm giới hạn chung |

**Inclusion không phải quan hệ tự động:** dù L1 có chứa tập con key của L2 trong ý tưởng, khi L2 evict một key vì `maxmemory`, không có quy tắc phổ quát nào khiến L1 cũng phải evict. Một bản L1 có thể tiếp tục hợp lệ theo TTL/freshness của chính nó. Với **invalidation nghiệp vụ**, ta thường muốn chủ động thông báo L1; với **eviction do thiếu chỗ ở L2**, không nhất thiết phải purge mọi L1 nếu snapshot vẫn đạt hợp đồng độ mới.

### 2.1. Phân biệt nguồn của thay đổi

- **Business change:** database commit giá/tên/quyền mới. Các bản sao liên quan cần chuyển revision hoặc invalidation theo hợp đồng.
- **Explicit L2 invalidation:** một service yêu cầu xóa key/region Redis sau thay đổi đã commit. Cần phối hợp tới L1 nếu L1 chứa cùng dữ liệu.
- **L2 TTL expiration:** Redis key tự hết hạn vì thời gian. Không đồng nghĩa database vừa thay đổi; L1 có thể còn cache, nhưng không được vượt hard freshness deadline.
- **L2 capacity eviction:** Redis loại key vì memory pressure. Không mặc định cần gửi “dữ liệu đã sai” tới L1.
- **L2 cache refresh:** thay snapshot mới; nếu L1 không được thông báo, nó vẫn có thể giữ bản cũ.

Điều quan trọng là **định nghĩa tín hiệu có ý nghĩa nghiệp vụ**, thay vì cứ Redis mất key là phát event xóa L1 theo kiểu không phân biệt.

## 3. Dòng thời gian lỗi khi chỉ xóa L2

~~~mermaid
sequenceDiagram
    participant W as Writer
    participant D as Database
    participant R as Redis L2
    participant A as Caffeine L1 pod A
    participant B as Caffeine L1 pod B
    participant U as User
    Note over A,B: Cả hai giữ price v10 = 500.000
    W->>D: COMMIT price v11 = 450.000
    W->>R: DEL product-price:P123
    R-->>W: Xóa thành công
    U->>A: GET price P123
    A-->>U: HIT v10 = 500.000 (stale)
    U->>B: GET price P123
    B-->>U: HIT v10 = 500.000 (stale)
    Note over A,B: Không pod nào tự biết Redis đã xóa
~~~

Lệnh `DEL` đúng key và trả kết quả thành công chỉ chứng minh thao tác ở Redis đã hoàn tất theo semantics của Redis. Nó **không** chứng minh:

- Mọi pod nhận thông báo.
- Mọi pod đã xóa entry local.
- Các request đang chạy không giữ snapshot cũ.
- Một loader chưa hoàn tất sẽ không put bản cũ vào L1.
- CDN/browser không còn cache response.

Do đó hợp đồng cần phân biệt **L2 applied**, **L1 notified**, **L1 applied** và **observed freshness**.

## 4. Luồng mong muốn: commit, vô hiệu hóa L2, phát tín hiệu, xử lý tại L1

Một kiến trúc cho dữ liệu được phép cập nhật theo sự kiện:

~~~mermaid
flowchart TD
    W["Writer commit dữ liệu mới"] --> E["Domain event có revision"]
    E --> I["Shared invalidator"]
    I --> R["Evict/update Redis L2"]
    I --> F["Publish invalidation tới L1"]
    F --> A["Pod A: invalidate Caffeine"]
    F --> B["Pod B: invalidate Caffeine"]
    F --> C["Pod C: invalidate Caffeine"]
    R --> D["Request sau miss L2 đọc nguồn hợp lệ"]
    A --> M["Request sau miss L1 tra L2"]
    B --> M
    C --> M
    M --> R
~~~

Sơ đồ này biểu diễn **hành động mong muốn**, không phải một transaction nguyên tử giữa database, Redis và toàn bộ L1. Nếu dùng message bất đồng bộ, sẽ có khoảng thời gian một số pod chưa invalidation.

### 4.1. Bốn mốc cần đo

~~~text
t0  Database commit revision mới
t1  Redis L2 đã evict/update key liên quan
t2  Tín hiệu invalidation được publish tới cơ chế fanout
t3  Mỗi pod liên quan đã xử lý tín hiệu hoặc tự phát hiện version mới
t4  Request quan sát không còn bản cũ theo hợp đồng đo
~~~

Với cùng một event, `t3` khác nhau giữa các pod; thậm chí một pod offline không có `t3` cho tới khi hồi phục. Không được lấy `t1` hoặc `t2` làm bằng chứng rằng **mọi L1 đã sạch**.

### 4.2. Tính đúng đắn của thứ tự

Một workflow thường cố gắng **evict L2 trước rồi broadcast L1**, vì nếu xóa L1 trước trong khi Redis vẫn cũ, một request miss L1 có thể lấy ngay bản cũ từ L2 và điền lại. Nhưng chọn thứ tự này vẫn có các race:

1. Pod A đang đọc bản v10 từ L2.
2. Invalidation evict L2 rồi tới pod A.
3. Pod A xóa local L1.
4. Request đọc trước đó hoàn tất muộn và **put v10 lại vào L1**.

Không có thứ tự tuần tự đơn giản nào loại bỏ hoàn toàn các in-flight loaders khi không có **version/epoch/fencing** hoặc một cơ chế phối hợp tương ứng.

## 5. Khóa định danh: cùng một logical key ở hai tầng

Một invalidation event sẽ vô ích nếu consumer không tái tạo đúng cache key. Ví dụ sản phẩm phụ thuộc tenant, locale và currency:

~~~text
L1 logical key:
  v4:tenant:42:locale:vi:currency:VND:product:P123

Spring Cache name:
  productDetails

Redis physical key (ví dụ có prefix Spring):
  productDetails::v4:tenant:42:locale:vi:currency:VND:product:P123
~~~

Không phải mọi cấu hình Redis CacheManager đều dùng cùng prefix/serializer. Hãy định nghĩa **một hàm tạo logical key thống nhất**, còn provider adapter chịu trách nhiệm ánh xạ sang physical key. Đừng lấy chuỗi thấy trong method `@Cacheable` rồi chạy `DEL` một physical key đoán mò.

### 5.1. Event contract tối thiểu

~~~json
{
  "eventId": "b97b3f3c-9bb2-4817-ae53-6ed3a57931c5",
  "type": "ProductChanged",
  "schemaVersion": 1,
  "tenantId": "42",
  "productId": "P123",
  "aggregateRevision": 47,
  "affectedLocales": ["vi", "en"],
  "affectedCurrencies": ["VND"],
  "committedAt": "2026-12-05T02:00:00Z"
}
~~~

Đây là payload minh họa. Một event có thể mang **các dimension ảnh hưởng** thay vì toàn bộ giá trị nhạy cảm. Consumer cần:

1. Xác minh schema và phạm vi tenant/entity.
2. Xác định cache names và logical keys thực sự bị ảnh hưởng.
3. Xử lý revision/event ID theo hợp đồng idempotency.
4. Evict hoặc cập nhật local cache theo cơ chế phiên bản đã chọn.
5. Ghi metric/tracing để biết đã áp dụng hay thất bại.

### 5.2. Không tự suy ra mọi query cache từ product ID

Một thay đổi giá có thể ảnh hưởng:

- `productDetails:{tenant}:{product}`;
- `categoryProducts:{tenant}:{category}:{page}`;
- `search:{tenant}:{query}:{sort}:{filters}`;
- `productRecommendations:{segment}:{region}`.

Không có cách phổ quát biến `productId` thành tất cả query key liên quan. Có thể dùng **dependency index**, **cache region/epoch**, TTL ngắn cho query động, hoặc chủ động không cache một số tổ hợp có cardinality quá cao. Một sự kiện thay đổi danh mục còn có thể cần cả **oldCategoryId** và **newCategoryId**.

Việc purge toàn bộ cache để tránh phân tích phụ thuộc có thể làm **stampede** và phá hit ratio. Ngược lại, evict quá hẹp làm người dùng nhìn thấy dữ liệu cũ. Cần ghi rõ phạm vi và hệ quả theo từng cache type.

## 6. Phát event ở đâu? L2 không tự biết lúc database đổi

Mô hình thông báo từ tầng dùng chung tới L1 có ít nhất hai bước logic: **nguồn nào phát sự kiện thay đổi** và **kênh nào phân phối event cho các pod**.

### 6.1. Producer từ nghiệp vụ sau commit

Một đường khả dụng:

~~~text
DB transaction COMMIT
    -> event ProductChanged đã commit
    -> shared invalidator xóa Redis L2
    -> broadcast key/revision tới các L1
~~~

Không phát sự kiện “đã đổi” trước commit, vì consumer có thể evict rồi đọc giá cũ từ database trong khi transaction chưa thành công. Tuy nhiên, gọi broker ở callback sau commit của process **có thể mất event** nếu process crash sau commit trước publish.

Với yêu cầu delivery đáng tin cậy, dùng **transactional outbox** (thay đổi DB và record outbox trong cùng transaction) và relay/CDC sau commit. Nó giảm khoảng hở mất ý định phát event; vẫn cần consumer idempotent, xử lý chậm/trùng và kiểm soát phiên bản.

### 6.2. Producer từ Redis khi key thay đổi

Redis **không mặc định phát một domain event có revision tới mọi Caffeine** khi bạn gọi `DEL`. Có thể chủ động `PUBLISH` khi invalidator sửa L2; hoặc cấu hình Redis **keyspace notifications** để nhận tín hiệu lệnh/hết hạn.

Keyspace notifications không thay thế business event: thông báo có thể không chứa tenant/revision/quan hệ phụ thuộc; subscriber offline không replay được; cấu hình có thể chưa bật; và một `expired` notification không chứng minh database đã đổi. Dùng chúng cho tác vụ hỗ trợ/best-effort và giám sát khi phù hợp, không coi là một nguồn sự kiện bền, đầy đủ cho yêu cầu nhất quán.

### 6.3. Ai quyết định L2 và L1 đã được invalidation?

Có thể đặt một **shared invalidation service** chịu trách nhiệm thực thi L2 + publish, hoặc mỗi consumer độc lập nhận domain event rồi xóa các tầng mà nó quản lý. Với phương án nào cũng cần định nghĩa:

- Điều gì xảy ra khi L2 xóa thành công nhưng fanout thất bại?
- Điều gì xảy ra khi event fanout tới L1 trước khi L2 xóa xong?
- Ai retry, event ID có giữ nguyên không?
- Khi một pod mới được tạo, làm sao nó tránh nhận snapshot không còn hợp lệ?
- Làm sao quan sát nếu chỉ một phần trong cụm đã áp dụng?

**Không coi một lệnh từ writer tới Redis là một “giao dịch phân tán” trên mọi cache.**

## 7. Redis Pub/Sub: nhanh nhưng không có replay cho pod offline

Redis Pub/Sub có thể chuyển message tới những subscriber đang kết nối và đã subscribe channel. Với mỗi pod mở subscription riêng, một message invalidation có thể tới tất cả pod đang online.

~~~mermaid
sequenceDiagram
    participant I as Shared invalidator
    participant R as Redis Pub/Sub
    participant A as Pod A subscriber
    participant B as Pod B subscriber
    participant C as Pod C offline
    I->>R: PUBLISH invalidations Product P123 v47
    R-->>A: Message
    R-->>B: Message
    Note over C: Không kết nối nên không nhận
    A->>A: Evict Caffeine L1
    B->>B: Evict Caffeine L1
    Note over C: Không có message cũ để tự replay
~~~

**Đặc điểm phải nhớ:**

- Redis Pub/Sub có ngữ nghĩa **at-most-once theo cơ chế truyền**: message không được Redis lưu để subscriber bị ngắt kết nối đọc lại.
- Một pod đang subscribe nhận tín hiệu nhanh; pod khởi động sau hoặc mất mạng đúng lúc publish có thể không biết sự kiện.
- Số subscriber mà `PUBLISH` báo cáo là tín hiệu về **subscription tại thời điểm publish**, **không phải acknowledgment rằng mỗi pod đã evict cache**.
- Nếu ứng dụng có 20 pod, mỗi pod cần một subscription/topology fanout tương ứng; một listener nằm trong một pod không thể tự xóa Caffeine của 19 pod còn lại.
- Khi kết nối Redis khôi phục, app cần xác nhận trạng thái subscription và **xử lý khoảng offline** bằng TTL/revision/reconciliation hoặc một kênh durable.

### 7.1. Pub/Sub có thể đủ khi nào?

Với **mô tả sản phẩm** cho phép stale không quá một khoảng đã xác định, và L1 TTL ngắn độc lập, Pub/Sub có thể là tuyến thông báo nhanh còn TTL là **đường giới hạn dự phòng**. Nếu event mất, entry hết hạn khi tới TTL; tuy nhiên phải tính tuổi dữ liệu qua các tầng và khả năng loader điền lại.

Với **quyền truy cập bị thu hồi ngay** hoặc **giá giao dịch bắt buộc đúng sau commit**, một kênh không bền và không có read validation mạnh là không đủ để chứng minh tính đúng đắn.

### 7.2. Keyspace notification không có gì “miễn phí”

Redis có thể phát sự kiện như expired/evicted khi cấu hình notification tương ứng, nhưng nó không phải luồng sự kiện nghiệp vụ:

~~~text
Redis hết hạn key K
  ≠ Database vừa thay đổi K
  ≠ Mọi L1 đã nhận tín hiệu
  ≠ Key K có revision mới
~~~

Đừng bật notifications với giả định chúng tự giải bài toán L2 → L1 cho mọi nghiệp vụ; phải đánh giá payload, chi phí vận hành và failure semantics.

## 8. Redis Streams hoặc broker bền: replay có ích nhưng fanout phức tạp hơn

Một durable event log như **Redis Streams** hoặc message broker phù hợp có thể cho consumer offline đọc lại những event nằm trong retention sau khi khôi phục. Tuy nhiên, topology delivery rất quan trọng.

### 8.1. Consumer group không phải broadcast tới mọi pod

Giả sử cả ba API pod cùng là member của **một consumer group** đọc Redis Stream:

~~~text
Stream: cache-invalidation
Group: api-l1-invalidator
Members: pod-A, pod-B, pod-C

Event E47 -> được giao cho một member của group
~~~

Consumer group kiểu chia việc giúp **mỗi event có một consumer phụ trách trong group**, không có nghĩa mỗi member đều nhận event. Nếu chỉ pod A xử lý E47, Caffeine của B và C **không tự bị evict**.

Muốn dùng một durable log để broadcast tới mọi L1, có thể cần **subscription/cursor riêng cho mỗi node** (chẳng hạn consumer group riêng theo pod/instance), hoặc một tầng fanout khác; sau đó phải quản lý:

- Pod autoscaling và tên identity không ổn định;
- Retention, offset/cursor, replay và backlog;
- Cleanup nhóm/subscriber của pod đã bị xóa;
- Sự kiện đến lặp, lỗi schema, thiếu ACK;
- Chi phí lưu trữ/traffic tăng theo số L1 subscribers.

Không tự coi “đã dùng Redis Streams/Kafka” là đã giải quyết fanout. Phải chứng minh một event được **mọi L1 cần thiết** biết, hoặc đường đọc tự kiểm tra revision hiệu lực.

### 8.2. Phương án thực dụng: durable event + broadcast nhanh + TTL/revision

Một kiến trúc thường dễ vận hành hơn việc mỗi pod quản lý một cursor bền:

1. **Domain event bền** từ transactional outbox hoặc CDC.
2. Một consumer đáng tin cậy cập nhật/invalidate **Redis L2** và một **revision/epoch metadata** dùng chung nếu cần.
3. Shared invalidator broadcast **tín hiệu nhanh** tới các L1 đang online.
4. Mỗi L1 có **TTL hữu hạn**, cơ chế kiểm tra epoch hoặc reconciliation sau reconnect nếu yêu cầu freshness chặt hơn.

Khi dùng phương án này, luồng event bền bảo vệ việc cập nhật shared state; broadcast L1 vẫn best-effort. Nếu nghiệp vụ cấm bất kỳ cửa sổ stale nào, cần source/revision validation ở điểm đọc quyết định; đừng “nâng cấp” Pub/Sub thành bảo đảm mạnh bằng cách đặt thêm một broker phía trước mà không thay đổi cách L1 đọc.

## 9. Chọn mức bảo đảm cho lan truyền từ L2 tới L1

| Mức bảo đảm mong muốn | Cách thực hiện có thể phù hợp | Giới hạn phải chấp nhận |
| --- | --- | --- |
| **Best effort, nhanh** | Redis Pub/Sub; mỗi pod xóa L1 theo key | Có thể mất event khi disconnect |
| **Event có thể phát lại** | Durable stream/broker, consumer replay, event ID | Phải tổ chức broadcast hoặc revision validation; event vẫn có độ trễ |
| **Giới hạn tuổi dữ liệu** | TTL L1 ngắn + absolute deadline của snapshot | Đảm bảo phụ thuộc cách tính tuổi nguồn, lớp khác và replica lag |
| **Không dùng bản thấp hơn revision đã biết** | Local watermark/epoch + atomic publish rule | Nếu event chưa tới, pod chưa biết revision mới |
| **Đọc luôn kiểm revision hiệu lực** | So version ở nguồn metadata nhất quán khi cần | Thêm network round trip/chi phí; metadata cũng cần consistency |
| **Quyết định giao dịch nhất quán mạnh** | DB transaction/version/source check tại điểm quyết định | Không thể chỉ dựa L1 hit + event bất đồng bộ |

Chọn policy theo **mức độ hậu quả**. Có thể cache giá để hiển thị với vài giây stale được phép, nhưng phải xác nhận giá khi chốt đơn ở nguồn chân lý. Một chiến lược “L1 chỉ được giữ 5 giây” không tương đương “thu hồi quyền trong 0 giây”.

### 9.1. Hai dạng thước đo freshness

- **Propagation lag:** từ thời điểm DB commit đến lúc các instance đã áp dụng invalidation/revision.
- **Served stale age:** một response thực sự trả snapshot đã cũ so với thời điểm/revision nguồn bao lâu.

Một consumer ACK event không chứng minh mọi response đã chuyển phiên bản: request có thể đã đọc dữ liệu cũ trước event rồi trả sau đó; hoặc một loader in-flight có thể điền lại bản cũ.

## 10. Hai race thường làm invalidation L1 sai

### 10.1. Race A: xóa L1 trước khi L2 hết bản cũ

~~~mermaid
sequenceDiagram
    participant E as Event handler
    participant L as Caffeine L1
    participant R as Redis L2
    participant U as Reader
    E->>L: Evict P123 (v10)
    U->>L: GET P123 -> miss
    U->>R: GET P123
    R-->>U: v10 (L2 chưa được evict)
    U->>L: Put v10
    E->>R: DEL P123
    Note over L: v10 vẫn ở L1 sau L2 DEL
~~~

**Hệ quả:** dù L2 cuối cùng đã được sửa đúng, L1 vẫn có thể vừa được nạp lại bằng bản cũ. Vì vậy khi thiết kế luồng chủ động, thường muốn **L2 đã chuyển trạng thái** trước khi pod nhận tin xóa L1. Nhưng điều này vẫn không loại race B.

### 10.2. Race B: loader đã đọc bản cũ trước event

~~~mermaid
sequenceDiagram
    participant U as Reader
    participant L as Caffeine L1
    participant R as Redis L2
    participant E as Invalidation event
    U->>L: Miss P123
    U->>R: GET P123
    R-->>U: v10 (trước thay đổi)
    Note over U: Request bị pause trước khi put
    E->>R: DEL P123 sau DB commit v11
    E->>L: Invalidate P123
    U->>L: Put v10 sau invalidation
    Note over L: Bản cũ lại xuất hiện trong L1
~~~

Đây là **read–invalidate–put race**. Việc tất cả event đến đúng pod, đúng thứ tự **vẫn chưa đủ** nếu loader không được bảo vệ khi publish value vào local cache.

### 10.3. Sai lầm khác: chỉ compare version với entry đang tồn tại

Nếu L1 v11 bị xóa rồi loader v10 trở lại, local entry không còn version để so sánh. Một quy tắc `if cached == null then put(anySnapshot)` có thể nhận v10. Muốn chống regression ngay cả sau invalidation, cần **watermark/epoch tồn tại riêng với cached value** trong phạm vi còn loader cũ, hoặc versioned key với current revision đáng tin.

**Không dùng TTL ngắn như lời chứng minh race đã biến mất.** TTL chỉ giúp giới hạn cửa sổ dùng bản cũ theo policy trong một số điều kiện; nếu loader liên tục điền lại, thời hạn tính từ thời điểm put có thể được gia hạn.

## 11. Bảo vệ L1 bằng revision, epoch và điều kiện publish

Một invalidation message hữu ích thường mang:

~~~text
entity = tenant:42:product:P123
minimumRevision = 47
eventId = E47
~~~

Mỗi instance có thể giữ một **watermark của revision tối thiểu đã biết** hoặc một **local invalidation epoch** cho key. Khi event đến, instance ghi nhận epoch/revision mới và invalidates value. Một loader bắt đầu từ trước event phải được từ chối put bản snapshot cũ.

### 11.1. Giao thức ở mức ý tưởng

~~~text
On L1 miss:
    oldEpoch = localEpoch[K]
    snapshot = loadFromL2OrSource(K)
    atomically with respect to invalidation(K):
        if localEpoch[K] != oldEpoch:
            reject snapshot / retry bounded
        else if snapshot.revision < minimumRevision[K]:
            reject snapshot / fetch newer from consistent source
        else:
            put snapshot in L1, honoring absolute freshness deadline

On event Invalidated(K, newRevision):
    atomically with respect to L1 publish(K):
        localEpoch[K]++
        minimumRevision[K] = max(minimumRevision[K], newRevision)
        invalidate L1[K]
~~~

**Từ khóa là “atomically with respect to invalidation”**: nếu loader chỉ check epoch rồi, ở một thao tác khác, put cache, event có thể chen giữa check và put. Cần serialize thao tác **check + put** với **increment epoch + evict** theo cùng logical key trong JVM, hoặc có một primitive tương đương.

### 11.2. Không xóa watermark quá sớm

Watermark/epoch thường cần sống lâu hơn bản value và những loader cũ còn đang chạy. Nếu toàn bộ trạng thái per-key bị xóa đúng lúc L1 evict, một loader chậm có thể nhận cache trống và điền bản cũ. Khi thiết kế bộ nhớ:

- Không giữ map watermark tăng vô hạn theo mọi key hiếm.
- Có lifecycle/ref-count hoặc cơ chế phiên bản vùng (*region epoch*) rõ ràng.
- Đảm bảo trạng thái của key không bị dọn khi còn loader tham chiếu.
- Có fallback đọc revision từ shared metadata khi không thể chứng minh local state còn hợp lệ.

Đây là trade-off quan trọng giữa **chống stale fill** và **dung lượng**. L1 vốn có giới hạn `maximumSize`, nhưng một map fencing phụ trợ không giới hạn có thể trở thành memory leak.

### 11.3. Watermark nhận từ event cũng có độ trễ

Nếu pod A chưa nhận event revision 47, nó vẫn nghĩ revision tối thiểu là 46. Local epoch không thể đoán một thay đổi chưa biết. Với yêu cầu freshness cứng, cần kiểm tra revision ở nguồn metadata đủ nhất quán, hoặc bypass L1 tại điểm quyết định. **Local fencing ngăn race đối với event đã quan sát, không thay thế delivery guarantee.**

## 12. Spring Boot + Caffeine: consumer nhận tín hiệu từ Redis Pub/Sub

Một ví dụ tối thiểu dùng Spring Data Redis để fanout từ L2 tới một **Caffeine L1 local**. Ví dụ này minh họa **xóa đúng key và xác định phạm vi JVM**, chưa bao gồm durable replay, revision fencing hay toàn bộ production hardening.

### 12.1. Local cache và invalidator

~~~java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;
import java.util.concurrent.ConcurrentHashMap;
import org.springframework.stereotype.Component;

record ProductSnapshot(String productId, long revision, String description) {}
record ProductInvalidated(String tenantId, String productId, long revision) {}

@Component
final class ProductL1Cache {
    private final Cache<String, ProductSnapshot> local = Caffeine.newBuilder()
        .maximumSize(20_000)
        .expireAfterWrite(Duration.ofSeconds(15))
        .recordStats()
        .build();

    // Dùng cho ví dụ monotonic watermark; production cần giới hạn vòng đời
    // và đồng bộ check/put với invalidation như giải thích ở mục 11.
    private final ConcurrentHashMap<String, Long> minRevision =
        new ConcurrentHashMap<>();

    String key(String tenantId, String productId) {
        return "v4:tenant:" + tenantId + ":product:" + productId;
    }

    void invalidate(ProductInvalidated event) {
        String key = key(event.tenantId(), event.productId());
        minRevision.merge(key, event.revision(), Math::max);
        local.invalidate(key);
    }

    ProductSnapshot getIfPresent(String key) {
        ProductSnapshot value = local.getIfPresent(key);
        long min = minRevision.getOrDefault(key, 0L);
        return value != null && value.revision() >= min ? value : null;
    }
}
~~~

**Quan trọng:** đây là **adapter đọc và xóa L1 để giảng giải fanout**, **không** phải protocol publish hoàn chỉnh. `minRevision.merge(...)` và `local.invalidate(...)` là hai thao tác tách rời; một loader có thể chen giữa chúng. Method `getIfPresent` cũng không làm version check với database. Để chống read–invalidate–put, phải thực hiện đúng giao thức atomically theo mục 11, hoặc chọn một giải pháp versioned key có metadata đáng tin. Map watermark ở ví dụ không được giữ vô hạn trong hệ sản xuất.

### 12.2. Mỗi pod tự mở subscription Pub/Sub

~~~java
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.redis.connection.MessageListener;
import org.springframework.data.redis.connection.RedisConnectionFactory;
import org.springframework.data.redis.listener.ChannelTopic;
import org.springframework.data.redis.listener.RedisMessageListenerContainer;

@Configuration
class LocalInvalidationSubscription {
    @Bean
    RedisMessageListenerContainer l1InvalidationContainer(
        RedisConnectionFactory factory,
        ProductL1Cache l1,
        ObjectMapper objectMapper
    ) {
        RedisMessageListenerContainer container =
            new RedisMessageListenerContainer();
        container.setConnectionFactory(factory);

        MessageListener listener = (message, pattern) -> {
            try {
                ProductInvalidated event = objectMapper.readValue(
                    message.getBody(), ProductInvalidated.class
                );
                l1.invalidate(event);
            } catch (Exception e) {
                // Production: structured error metric / alert / recovery.
                // Không ACK giả hoặc âm thầm coi message đã xử lý thành công.
                reportInvalidationFailure(e);
            }
        };
        container.addMessageListener(
            listener, new ChannelTopic("cache:invalidation:v1")
        );
        return container;
    }
}
~~~

`reportInvalidationFailure` là hàm giám sát do ứng dụng định nghĩa. Ví dụ cần các import/domain code thích hợp; tên channel và serializer phải **giống producer**. `ObjectMapper` cần hỗ trợ format của `record` trong phiên bản Jackson đang dùng. Cần test việc subscribe khi startup/reconnect, lỗi parse event và trình tự hoạt động nhiều instance.

**Tính chất của ví dụ:** khi triển khai ở 10 pod, **mỗi pod có container/subscription riêng** và sẽ tự xóa **Caffeine của JVM đó** nếu nhận được event. Đó là fanout tới các pod đang subscribe, **không có replay** nếu một pod offline.

### 12.3. Producer xóa L2 và publish

Một adapter khái niệm qua Spring Cache:

~~~java
import org.springframework.cache.Cache;
import org.springframework.cache.CacheManager;
import org.springframework.data.redis.core.StringRedisTemplate;

final class SharedCacheInvalidator {
    private final CacheManager redisCacheManager;
    private final StringRedisTemplate redis;
    private final ObjectMapper mapper;

    void invalidate(ProductInvalidated event) throws Exception {
        String key = "v4:tenant:" + event.tenantId()
            + ":product:" + event.productId();

        Cache l2 = redisCacheManager.getCache("productDetails");
        if (l2 == null) throw new IllegalStateException("Missing L2 cache");

        l2.evict(key); // L2 first, using exact logical key/prefix.
        redis.convertAndSend(
            "cache:invalidation:v1",
            mapper.writeValueAsString(event)
        );
    }
}
~~~

Đây là skeleton, không phải class hoàn chỉnh với constructor/DI/imports. `redisCacheManager` phải thực sự trỏ tới Redis; Spring có thể có nhiều CacheManager. Phải dùng cùng cache name, key generation và serializer với đường `@Cacheable`.

**Khoảng hở chưa được giải quyết:**

1. Redis `evict` thành công nhưng process crash trước `convertAndSend`: L1 không có thông báo.
2. Pod offline không nhận Pub/Sub.
3. Một loader in-flight có thể put bản cũ sau invalidation.
4. Domain event có thể được gửi trước DB commit nếu producer gọi sai thời điểm.

Nếu cần giảm khoảng hở **trong Redis** của cặp `DEL + PUBLISH` cho một physical key, một Lua script có thể thực hiện hai lệnh atomically trên một Redis primary:

~~~lua
-- KEYS[1] = PHYSICAL Redis data key đã xác minh
-- ARGV[1] = invalidation channel
-- ARGV[2] = serialized event
redis.call("DEL", KEYS[1])
return redis.call("PUBLISH", ARGV[1], ARGV[2])
~~~

**Không diễn giải quá mức:** atomic tại Redis không làm DB transaction nguyên tử với publish, không giữ message cho pod offline, không bảo đảm mọi subscriber evict xong, cũng không chặn loader cũ. Nếu dùng Redis Cluster, phải tuân thủ các quy tắc key/slot và khả năng script của deployment; đối với Spring Redis Cache phải biết chính xác physical key, không tự đoán prefix.

## 13. Chống stale-fill ở JVM: minh họa điều phối local epoch

Để hiện thực ý tưởng mục 11 mà không dùng một check rồi put rời rạc, có thể tạo một **gate per key** để phối hợp local invalidation với local publish. Dưới đây là pseudo-Java minh họa thứ tự nguyên tử, không phải thư viện cache hoàn chỉnh:

~~~java
final class Gate {
    long epoch = 0;
    long minimumRevision = 0;
}

// Registry phải trả cùng Gate object cho mọi thao tác cùng logical key
// và không được xóa Gate trong khi còn loader đang sử dụng.

ProductSnapshot loadAndMaybePut(String key) {
    Gate gate = gates.getOrCreateStableGate(key);
    long observedEpoch;
    synchronized (gate) {
        observedEpoch = gate.epoch;
        ProductSnapshot existing = l1.getIfPresent(key);
        if (isAcceptable(existing, gate.minimumRevision)) return existing;
    }

    ProductSnapshot loaded = loadFromL2OrSource(key); // I/O ngoài lock

    synchronized (gate) {
        if (gate.epoch != observedEpoch
                || loaded.revision() < gate.minimumRevision) {
            return retryOrFailWithinDeadline(key); // không put bản cũ
        }
        l1.put(key, loaded); // cùng critical section với invalidation
        return loaded;
    }
}

void onInvalidation(String key, long newRevision) {
    Gate gate = gates.getOrCreateStableGate(key);
    synchronized (gate) {
        gate.epoch++;
        gate.minimumRevision = Math.max(gate.minimumRevision, newRevision);
        l1.invalidate(key);
    }
}
~~~

**Giải thích race:** nếu event xử lý trước khi loader vào critical section cuối, `epoch` đã tăng nên loader bỏ bản cũ. Nếu loader put trước, event sẽ vào sau và xóa entry. Vì check/put và increment/evict cùng đồng bộ trên **cùng Gate**, không có khoảng trống cho thao tác event chen vào giữa check và put trong JVM.

Tuy nhiên:

- Một request đọc được v10 **trước khi event tới** vẫn có thể trả v10; đây không phải cơ chế consistency mạnh xuyên mạng.
- Một request đã nhận pointer tới value trước khi event đến vẫn có thể hoàn tất response sau event; muốn hard guarantee cần thêm điểm kiểm tra.
- `retryOrFailWithinDeadline` là pseudo-call; trong code thật tránh retry đệ quy vô hạn **bên trong lock**. Trả trạng thái “retry” ra ngoài rồi thực hiện vòng bounded.
- `Gate` lifecycle, memory budget và mọi đường gọi local cache phải được kiểm soát. Nếu code ở nơi khác gọi `l1.put` trực tiếp mà không qua gate, giao thức bị phá.
- Nếu snapshot không có revision hoặc L2 đọc replica chưa bắt kịp commit, phải có freshness policy riêng; local epoch chỉ xử lý sự kiện đã quan sát.

Với bộ key rất lớn, có thể thay per-key gate bằng **striped locks** có số lượng cố định (đổi lại collision/serialization), hoặc thiết kế cache entry chứa epoch/revision với atomic CAS phù hợp. Cần test eviction, loader chậm, key lifecycle và contention thay vì sao chép pseudo-Java vào production nguyên dạng.

## 14. TTL xuyên tầng: L1 có thể kéo dài tuổi của bản L2

Giả sử Redis L2 nạp snapshot v10 lúc 10:00:00 với TTL 120 giây. Caffeine L1 miss lúc 10:01:59, lấy snapshot từ Redis **chỉ còn một giây hạn**, rồi tự đặt TTL 15 giây:

~~~text
10:00:00 Redis nạp v10, TTL = 120s.
10:01:59 Caffeine nạp v10 từ Redis, TTL = 15s mới.
10:02:00 Redis v10 hết hạn.
10:02:14 Caffeine v10 hết hạn.
~~~

Độ tuổi snapshot ở L1 lúc cuối khoảng **134 giây**, dù Redis TTL 120 giây và Caffeine TTL 15 giây khi xét riêng. Nếu nghiệp vụ quy định bản sao cũ tối đa 120 giây từ lúc nguồn được đọc, L1 không được tự cấp thêm 15 giây đầy đủ.

### 14.1. Mang deadline tuyệt đối

Value có thể mang:

~~~json
{
  "sourceRevision": 47,
  "sourceReadAt": "2026-12-05T02:00:00Z",
  "freshUntil": "2026-12-05T02:02:00Z",
  "payload": {
    "productId": "P123",
    "description": "Ổ SSD"
  }
}
~~~

Khi L1 nạp từ L2:

~~~text
remainingTtl = freshUntil - trustedNow
effectiveL1Ttl = min(configuredL1Ttl, remainingTtl)
if remainingTtl <= 0:
    treat snapshot as stale; revalidate or fail per policy
~~~

Để dùng policy này, `sourceReadAt` và `freshUntil` phải từ metadata đáng tin, được truyền xuyên các tầng không bị reset khi nạp lại. Tính đến replication lag, clock skew, CDN/HTTP cache và cửa sổ stale-while-revalidate nếu có.

### 14.2. TTL không thay thế fanout, fanout không thay thế TTL

- **Fanout:** giảm thời gian stale khi biết có thay đổi; nhanh nhưng có thể trễ/mất.
- **TTL/hard deadline:** giới hạn thời gian sử dụng bản sao trong trường hợp không có event, theo giả định về loader và các tầng.
- **Version/epoch:** ngăn một số kiểu regression do event hoặc loader sai thứ tự.
- **Kiểm tra nguồn tại điểm quyết định:** cần khi nghiệp vụ không cho phép stale dù trong vài giây.

Đừng cố chọn một TTL “thần kỳ” để không cần thiết kế event và race, hoặc cho rằng mọi lỗi event đều vô hại vì “dù sao cache cũng có TTL”.

## 15. Pod offline, restart, rolling deploy và khởi động lạnh

Trong Kubernetes/auto-scaling, tập pod thay đổi thường xuyên. Một sự kiện invalidate tại 09:00 có thể được publish khi pod C đang offline, đang restart hoặc chưa subscribe channel.

### 15.1. Pod mới khởi động với L1 rỗng

Pod mới với Caffeine rỗng sẽ không có bản cũ cần xóa, nhưng **vẫn có thể nạp bản cũ từ L2** nếu shared cache hoặc replica đang stale. Vì vậy startup cần:

- Xác minh kết nối và readiness của L2/revision metadata theo yêu cầu.
- Không nạp key không hợp lệ dựa trên event đã mất.
- Xác định chiến lược warmup có giới hạn để không tạo bão miss khi deploy.
- Đảm bảo loader dùng cùng key schema/version với các pod khác.

### 15.2. Pod cũ tạm ngắt rồi reconnect

Pod giữ L1 v10, mất subscription, event v11 phát trong lúc offline. Khi reconnect, Pub/Sub **không replay v11**. Các lựa chọn:

1. **Invalidate toàn bộ L1 khi nhận ra subscription bị đứt hoặc reconnect**, chấp nhận cold misses có kiểm soát.
2. Reconcile theo **revision/epoch metadata** từ một nguồn đáng tin trước khi phục vụ các key ảnh hưởng.
3. Dùng một log bền/cursor để replay các event bị bỏ lỡ nếu topology cho phép.
4. TTL L1 ngắn làm tuyến dự phòng khi hợp đồng cho phép stale trong khoảng đó.

Nếu quyết định clear toàn bộ L1 sau reconnect, phải tránh hàng trăm pod cùng cold miss gây **cache stampede**. Dùng bounded loaders, Caffeine single-flight, Redis L2 và warmup chọn lọc.

### 15.3. Rolling deploy có nhiều phiên bản schema/key

Một event `ProductChanged v1` có thể được phát khi một số pod còn chạy code cũ. Cần:

- Phiên bản event schema và consumer backward compatibility.
- Prefix/version cho cache key/value serialization.
- Cách chuyển giữa các namespace cache khi deploy/rollback.
- Không tự làm mất các khóa mới bằng một consumer dùng pattern purge quá rộng.

Một **domain event có revision 47** khác với **schemaVersion 2**. SchemaVersion mô tả cấu trúc message; aggregate revision mô tả thứ tự trạng thái của sản phẩm.

## 16. Giảm stampede sau invalidation diện rộng

Giả sử một update vùng dữ liệu khiến 40.000 key Redis bị xóa, cùng lúc các L1 nhận event và xóa entry. Một invalidation “đúng” có thể làm toàn cụm dồn xuống database.

### 16.1. Các biện pháp bảo vệ

| Rủi ro | Biện pháp | Giới hạn |
| --- | --- | --- |
| 1.000 request cùng miss một hot key | Single-flight Caffeine theo JVM, điều phối loader ở L2 miss nếu cần | Không tự bảo đảm snapshot mới khi event đến giữa load |
| Nhiều key hết TTL/invalidated cùng lúc | Jitter trong freshness budget, chunk/batch invalidation có kiểm soát | Không trì hoãn vượt yêu cầu nghiệp vụ |
| Nhiều pod cùng nạp Redis miss | Lease theo key, bounded wait/recheck, concurrency limit | Redis lease không phải transaction source |
| DB quá tải khi cold start | Bulkhead, circuit breaker, timeout, retry budget, prewarm chọn lọc | Trả lỗi/fallback nếu hết capacity, không retry vô hạn |
| Query cache không thể evict chọn lọc | Region version, TTL/epoch hoặc không cache long-tail queries | Version namespace có thể tăng memory/key count |
| Event gửi lặp | Idempotent invalidation, dedup khi cần | Evict lặp có thể gây miss thừa |

### 16.2. Không dùng lock như bằng chứng bản cache luôn đúng

Redis distributed lock giúp giảm duplicate loaders; nó không chặn writer database commit thay đổi trong khi loader giữ khóa. Nếu loader đã đọc v10 rồi sự kiện v11 đến, nó vẫn có thể put v10 sau khi lease được release. Cần version/freshness checks riêng.

### 16.3. Eviction của Redis L2 không nhất thiết buộc purge L1

Nếu Redis loại một key vì memory pressure nhưng L1 vẫn còn bản hợp lệ và chưa vượt deadline nghiệp vụ, giữ L1 thường có lợi: request sẽ hit local thay vì miss. Đừng fanout “Redis đã evict do dung lượng” như thể đó là event thay đổi dữ liệu. Cần phân biệt **invalidation vì correctness** với **eviction vì capacity** trong metrics và policy.

## 17. Đo hiệu quả lan truyền bằng dữ liệu quan sát được

| Metric | Mục tiêu theo dõi |
| --- | --- |
| `invalidation_events_published_total` | Có bao nhiêu sự kiện được phát theo loại dữ liệu? |
| `invalidation_events_received_total` theo pod/zone | Pod nào nhận event, có khoảng offline không? |
| `l1_invalidation_applied_total` / errors | Caffeine từng instance đã xử lý được bao nhiêu event? |
| `l2_eviction_applied_total` / errors | Redis đã thực hiện thao tác shared invalidation chưa? |
| Commit → L2 evict p95/p99 | Độ trễ tới trạng thái shared cache |
| Commit → L1 applied/observed p95/p99 | Có khoảng stale dài ở pod nào? |
| L1/L2 hit ratio và source QPS | Fanout có làm tăng miss và tải DB bất thường? |
| Cache value revision vs source revision | Có còn phục vụ snapshot cũ sau commit không? |
| L1 stale-fill prevented/rejected | Có loader cũ bị local epoch/version từ chối? |
| Pub/Sub reconnects, subscriber lag, replay backlog | Pod nào có nguy cơ bỏ lỡ invalidation? |
| Redis memory/eviction, Caffeine heap/GC | Chi phí metadata/revision và cache size có được kiểm soát? |
| Loader concurrency, p95/p99 API latency | Có stampede sau invalidation diện rộng không? |

**Tín hiệu “đã gửi” khác “đã áp dụng”.** Redis `PUBLISH` trả số subscriber không phải delivery ACK. Một metrics `l1_invalidation_applied_total` cũng chưa trực tiếp chứng minh tất cả response đang chạy không còn trả bản cũ; cần lấy mẫu/so revision quan sát.

### 17.1. Tránh cardinality và dữ liệu nhạy cảm

Không gắn toàn bộ `productId`, `userId`, cache key, event ID vào nhãn Prometheus ở mọi operation. Dùng cache name, event type, shard, zone, provider, deployment version. Với trace/log theo entity phục vụ điều tra, lấy mẫu, hạn chế truy cập và không log payload bí mật.

### 17.2. SLO minh họa và điều kiện đo

Ví dụ cho mô tả sản phẩm:

> Sau DB commit, 99,9% invalidation được áp dụng tại Redis trong 2 giây; ít nhất 99% request hiển thị sau 15 giây không nhận revision thấp hơn revision đã commit, theo cách đo xác định.

Các con số **chỉ là minh họa**, phải dựa vào hợp đồng nghiệp vụ. Nếu yêu cầu “không request nào được dùng quyền đã thu hồi sau commit”, SLO theo percentile không đủ; sử dụng cơ chế đọc/đối chiếu nguồn phù hợp ở điểm cấp quyền.

## 18. Kiểm thử định hướng lỗi: không chỉ test một pod

### Test A — cập nhật bình thường trên ba pod

~~~text
Given:
  Database, Redis L2, Caffeine L1 A/B/C đều có product P123 revision 10.
When:
  Writer commit revision 11.
  Shared invalidator evict Redis và publish event 11.
Then:
  Mỗi L1 nhận event hoặc phát hiện revision 11 theo protocol.
  Request sau khi từng pod đã áp dụng không bị L1 trả v10
  trong phạm vi guarantee đã định.
~~~

Nếu chỉ test Redis key đã mất, bài test chưa kiểm tra yêu cầu chính **L2 → L1**.

### Test B — một pod không subscribe lúc có event

~~~text
1. Warm L1 A/B/C ở v10.
2. Ngắt subscription của pod C.
3. Commit v11, evict Redis, broadcast.
4. Xác nhận A/B áp dụng; C không có message để replay qua Pub/Sub.
5. Reconnect C; kiểm tra recovery theo TTL, clear-on-reconnect,
   durable replay hoặc epoch validation.
6. Đo thời gian C có thể trả v10, không che giấu khoảng trễ.
~~~

### Test C — read–invalidate–put race

~~~text
1. Reader A miss L1 và lấy v10 từ L2.
2. Dừng reader A trước khi put vào Caffeine bằng latch.
3. Writer commit v11; Redis evict; pod A nhận invalidation v11.
4. Thả reader A.
5. Assert: loader v10 bị local epoch/revision guard từ chối
   nếu contract không cho phép stale fill.
~~~

Test phải kiểm tra **entry cuối và response quan sát**, không chỉ đếm `invalidate()`. Sleep ngẫu nhiên không kiểm soát được thứ tự race; dùng latch/barrier hoặc fault injection.

### Test D — fanout dùng sai consumer group

~~~text
1. Ba pod đọc cùng stream bằng một consumer group.
2. Gửi event E11.
3. Quan sát chỉ một member xử lý E11 theo work-sharing semantics.
4. Thử truy cập L1 của hai pod còn lại.
5. Sửa topology broadcast hoặc dùng revision validation,
   rồi lặp lại phép thử.
~~~

### Test E — L1 nạp snapshot L2 gần hết TTL

~~~text
1. Redis nạp v10 với hard deadline 120s từ sourceReadAt.
2. Gần 120s, Caffeine L1 miss và nhận snapshot v10.
3. Xác minh L1 không cấp lại 15s vượt freshUntil.
4. Kiểm tra behavior khi remainingTtl <= 0.
~~~

### Test F — invalidation diện rộng và hot key

~~~text
1. 10 pod giữ cùng tập key nóng.
2. Evict 10.000 key theo sự kiện nghiệp vụ giả định.
3. Bắn 1.000 request đồng thời tới một key.
4. Đo single-flight, Redis miss, source loaders, DB QPS và p99.
5. Bật bounded loading/backoff/jitter nếu có bão nguồn.
~~~

## 19. Bài thực hành: hoàn thiện L2 → L1 invalidation trong Spring Boot

Hệ thống giả định:

- **8 pod Spring Boot**, mỗi pod dùng Caffeine L1 cho catalog.
- **Redis L2** dùng chung, PostgreSQL là nguồn chân lý.
- L1 TTL mặc định 15 giây; Redis L2 TTL 120 giây.
- Cache key gồm tenant, product, locale, currency và schema version tùy value.
- Mỗi giây có nhiều request đọc một số hot key; thay giá theo chiến dịch lúc 09:00.
- Giá **hiển thị** cho phép một khoảng trễ nhỏ, giá **chốt đơn** phải xác minh tại điểm giao dịch.

### Nhiệm vụ 1 — vẽ chính xác luồng dữ liệu

Vẽ hai luồng:

1. **Read path:** request → Caffeine L1 → Redis L2 → DB, có nhánh L1 hit, L2 hit và cả hai miss.
2. **Update path:** DB transaction commit → outbox/event → invalidator L2 → broadcast/revision → tất cả L1.

Đánh dấu nơi có thể xảy ra stale read trước khi event tới, nơi request nạp L2 cũ sau L1 evict và nơi loader cũ put sau event.

### Nhiệm vụ 2 — chọn topology fanout

Lập bảng so sánh:

| Phương án | Pod offline có replay? | Mọi L1 có chắc nhận? | Chi phí/bảo đảm cần bổ sung |
| --- | --- | --- | --- |
| Redis Pub/Sub per pod | Không | Chỉ những pod đang subscribe và truyền thành công | TTL/reconnect invalidation/version |
| Redis Streams một group chung | Có thể replay trong group | **Không**, các member chia việc | Topology broadcast hoặc revision validation |
| Durable stream per-node cursor/group | Theo retention và config | Có thể khi quản lý đúng subscription từng node | Lifecycle pod, backlog, dedup, cleanup |
| Domain event bền + L2 revision + Pub/Sub L1 | Phần domain event bền | Pub/Sub L1 vẫn có thể mất | Revision check/reconcile + TTL |
| Không L1 cho đường nhạy cảm | Không cần fanout L1 | Không có bản sao local cần xóa | Tăng round trip/tải nguồn |

### Nhiệm vụ 3 — xử lý key và revision

1. Định nghĩa hàm logical key chung cho reader và invalidator.
2. Xác nhận physical key/prefix tại Redis CacheManager thay vì tự đoán.
3. Event chứa `eventId`, `tenantId`, `productId`, `aggregateRevision` và các dimensions ảnh hưởng.
4. Định nghĩa cơ chế **atomically** check epoch + local put so với epoch++ + invalidate.
5. Xử lý event sai thứ tự/trùng; không đưa bản revision thấp hơn vào cache.
6. Thiết kế watermark/epoch cleanup có memory budget mà không làm mất trạng thái khi loader còn in-flight.

### Nhiệm vụ 4 — chứng minh tính đúng đắn bằng lỗi thật

Thử sáu tình huống:

- L2 đã `DEL` nhưng pod C chưa nhận Pub/Sub.
- L1 evict trước khi L2 thay bản cũ.
- Loader lấy v10 từ L2, event v11 tới, loader put v10 muộn.
- Redis key tự hết TTL mà không có business update event.
- Rolling deploy có pod dùng key schema mới và pod cũ.
- Clear mọi L1 cùng lúc khiến nhiều pod cold miss vào DB.

Đo commit-to-L1 apply, served revision, L1/L2 hit ratio, Redis memory, JVM heap, DB QPS, loader concurrency và p95/p99.

### Câu hỏi tự kiểm tra

1. Tại sao xóa Redis L2 thành công không thể suy ra mọi Caffeine L1 đã bị xóa?
2. Sự khác nhau giữa Redis key expired do TTL và một `ProductPriceChanged` sau DB commit là gì?
3. Vì sao `PUBLISH` trả số subscriber không phải xác nhận mọi pod đã evict?
4. Vì sao một consumer group Redis Streams thường chỉ giao event cho một member thay vì mọi L1?
5. Nếu pod offline khi Pub/Sub gửi event, cơ chế nào giúp nó ngừng trả L1 cũ sau reconnect?
6. Vì sao “evict L2 trước, rồi evict L1” vẫn không loại read–invalidate–put race?
7. Tại sao so sánh với value đang có trong L1 chưa đủ nếu entry đã bị invalidate?
8. Local epoch/watermark ngăn được race nào, và **không** ngăn được trường hợp event chưa đến?
9. L1 và L2 lần lượt có TTL 15s/120s có bảo đảm tuổi snapshot tối đa 120s không?
10. Vì sao một event thay đổi product không dễ suy ra mọi key tìm kiếm liên quan?
11. Vì sao xóa toàn bộ L1 sau reconnect có thể gây stampede, và cần giới hạn gì?
12. Với giá chốt đơn hoặc thu hồi quyền, vì sao event bất đồng bộ và TTL không tự đạt bảo đảm strong consistency?

**Tiêu chí hoàn thành:** bạn thiết kế được **đường truyền invalidation từ shared Redis L2 đến mọi Caffeine L1 cần thiết**, biết rõ channel/topology có broadcast hay chỉ chia việc, xử lý pod offline và event chậm, chống loader điền bản cũ sau invalidation, bảo toàn deadline độ mới xuyên tầng và đo kết quả bằng revision, propagation lag, p99, Redis/DB QPS. Đó là nền tảng vận hành cache nhiều tầng trong **DATA_CACHING** nhanh, đúng, mới và kiểm soát được dung lượng.
