# Redis trong kiến trúc ứng dụng và hệ thống dữ liệu

Trong một ứng dụng có nhiều người dùng, không phải dữ liệu nào cũng cần đi qua cùng một hệ thống lưu trữ. Đơn hàng và thanh toán cần giao dịch, ràng buộc dữ liệu và khả năng phục hồi chặt chẽ; thông tin sản phẩm được đọc hàng nghìn lần có thể hưởng lợi từ cache; còn bộ đếm, bảng xếp hạng hoặc trạng thái phiên cần được nhiều instance ứng dụng cùng truy cập nhanh. **Redis** là một thành phần quan trọng để xử lý những nhu cầu này.

Redis thuộc nhóm hệ thống dữ liệu **khóa–giá trị (key–value)**, chủ yếu giữ dữ liệu làm việc trong RAM. Bên cạnh String, Redis có Hash, List, Set, Sorted Set, Streams, TTL, các lệnh nguyên tử và những lựa chọn lưu bền RDB/AOF. Vì vậy, Redis có thể là **cache**, **kho trạng thái dùng chung**, **nơi thực hiện các phép toán dữ liệu theo khóa** hoặc **hệ thống phân phối sự kiện** trong một số bài toán. Vai trò cụ thể phải được xác định ngay từ lúc thiết kế kiến trúc.

Bài học trong chương **Tổng quan Redis** của mô-đun `DATABASE_ENGINE_KEY_VALUE_REDIS` giải thích cách đặt Redis trong hệ thống ứng dụng, phân chia trách nhiệm với database và các dịch vụ khác, xử lý nhất quán dữ liệu, đồng thời chuẩn bị nền tảng cho các phần sau về thiết kế khóa, giao dịch, replication, Redis Cluster, Java client và chẩn đoán hiệu năng.

## 1. Redis nằm ở lớp nào trong kiến trúc?

Trong một kiến trúc dịch vụ điển hình, ứng dụng xử lý nghiệp vụ, database quan hệ quản lý các bản ghi cần nhất quán, còn Redis phục vụ những luồng truy cập theo khóa đòi hỏi độ trễ thấp.

```mermaid
flowchart LR
    U[Web / Mobile] --> API[API Gateway / Load Balancer]
    API --> APP[Java Service Instances]
    APP -->|Cache, session, counter| REDIS[(Redis)]
    APP -->|Giao dịch nghiệp vụ / SQL| DB[(PostgreSQL / MySQL)]
    APP -->|Sự kiện nếu có| MQ[Message Broker / Event Platform]
    DB -.->|Nguồn dữ liệu khi cache miss| APP
```

Sơ đồ này là **một phương án phổ biến**, không phải cấu trúc bắt buộc. Dịch vụ có thể dùng Redis mà không có database quan hệ, hoặc dùng Redis Streams thay cho một phần hàng đợi sự kiện. Điều quan trọng là ghi rõ **hệ thống nào sở hữu dữ liệu**, **hệ thống nào giữ bản sao** và **cách hệ thống phản ứng khi Redis lỗi**.

| Vai trò | Dữ liệu ví dụ | Trách nhiệm của Redis | Câu hỏi thiết kế chính |
| --- | --- | --- | --- |
| Cache đọc | Bản JSON sản phẩm, cấu hình đã tổng hợp | Giữ bản sao để giảm độ trễ và tải database | Dữ liệu cũ được chấp nhận bao lâu? Khi nào xóa cache? |
| Trạng thái tạm thời dùng chung | Session, OTP, token chống gửi trùng | Đọc/ghi theo khóa và tự hết hạn bằng TTL | Điều gì xảy ra nếu khóa mất sớm hoặc Redis mất kết nối? |
| Bộ đếm và giới hạn tần suất | Lượt xem, số request theo người dùng | Tăng/giảm nguyên tử và kết hợp thời hạn | Độ chính xác và cửa sổ thời gian cần tới mức nào? |
| Tập hợp và xếp hạng | Người tham gia, top điểm học viên | Thao tác Set, Sorted Set trực tiếp trên server | Có cần đồng bộ kết quả về database chính không? |
| Phân phối thông điệp | Sự kiện cập nhật, công việc nền | Pub/Sub hoặc Streams theo nhu cầu | Có cần phát lại, xác nhận, retry và lưu giữ dài hạn không? |
| Kho dữ liệu chính cho nghiệp vụ phù hợp | Trạng thái ngắn hạn hoặc dữ liệu theo khóa | Ghi và phục hồi dữ liệu theo cấu hình | Mức mất dữ liệu, backup, failover và truy vấn có đáp ứng yêu cầu không? |

Redis không có mô hình bảng, khóa ngoại và phép JOIN SQL tổng quát như PostgreSQL/MySQL. Ngược lại, RDBMS không mặc định tối ưu cho mọi mẫu truy cập theo khóa hoặc cấu trúc xếp hạng thay đổi liên tục. Hai hệ thống thường bổ trợ nhau.

## 2. Phân biệt nguồn dữ liệu chính với bản sao tăng tốc

Khi một khóa Redis biến mất, kiến trúc có thể chịu hai hậu quả rất khác nhau:

1. **Redis là cache:** dữ liệu nguồn còn ở database hoặc dịch vụ khác. Ứng dụng có thể nạp lại, dù request đó chậm hơn và làm tăng tải cho nguồn.
2. **Redis đang giữ trạng thái độc lập:** chẳng hạn bộ đếm chưa đồng bộ, trạng thái xử lý tác vụ hoặc một dữ liệu nghiệp vụ chỉ tồn tại ở Redis. Mất khóa có thể là mất thông tin thật, đòi hỏi cơ chế persistence, replication, backup và quy trình khôi phục phù hợp.

Ví dụ, một hệ thống thương mại điện tử không nên quyết định số lượng tồn kho chính thức chỉ dựa vào khóa cache `inventory:sku:42` nếu số lượng phải được bảo đảm qua giao dịch đặt hàng. Có thể cache giá trị tồn kho để hiển thị, nhưng việc trừ tồn và tạo đơn cần thực hiện tại hệ thống lưu trữ có cơ chế ràng buộc thích hợp.

**Câu hỏi phải trả lời cho mỗi nhóm khóa:** nếu toàn bộ dữ liệu Redis của nhóm này mất ngay bây giờ, có thể tính lại từ đâu? Nếu không thể, hãy xác định yêu cầu khôi phục dữ liệu trước khi đưa hệ thống vào vận hành.

## 3. Redis làm cache bên cạnh database

### 3.1. Đường đi của một request theo mẫu cache-aside

**Cache-aside** cho phép ứng dụng quyết định khi nào đọc cache, khi nào truy vấn database và khi nào cập nhật/xóa cache. Đây là mẫu đơn giản, phù hợp với dữ liệu đọc nhiều và được cập nhật ít hơn.

```mermaid
sequenceDiagram
    participant C as Client
    participant A as Java API
    participant R as Redis
    participant D as Database
    C->>A: GET /products/42
    A->>R: GET cache:product:42
    alt Cache hit
        R-->>A: Giá trị đã lưu
        A-->>C: Trả sản phẩm
    else Cache miss
        R-->>A: nil
        A->>D: SELECT sản phẩm 42
        D-->>A: Bản ghi nguồn
        A->>R: SET cache:product:42 ... EX 300
        A-->>C: Trả sản phẩm
    end
```

Mã giả của dịch vụ Java:

```text
getProduct(id):
    key = "cache:product:" + id
    value = redis.GET(key)
    if value exists:
        return deserialize(value)

    product = database.findProduct(id)
    if product exists:
        redis.SET(key, serialize(product), EX=300)
    return product

updateProduct(id, changes):
    database.updateProduct(id, changes)       # Ghi vào nguồn dữ liệu chính
    redis.DEL("cache:product:" + id)          # Vô hiệu hóa bản cache cũ
```

Trong ví dụ, `EX=300` nghĩa là khóa có **TTL 300 giây**. TTL là một phương tiện giới hạn thời gian dữ liệu có thể tồn tại trong cache; nó không thể tự bảo đảm mọi lần đọc đều có dữ liệu mới nhất. Nếu dữ liệu được chỉnh sửa ngay sau lúc cache được tạo, cache có thể vẫn cũ cho đến khi bị xóa, cập nhật hoặc hết hạn.

### 3.2. Vì sao nhất quán cache khó hơn sơ đồ đơn giản?

Xét hai request đồng thời:

1. Request A đọc cache nhưng không tìm thấy dữ liệu; A đọc sản phẩm phiên bản cũ từ database.
2. Request B cập nhật sản phẩm trong database và xóa cache.
3. Request A, lúc này mới tiếp tục, ghi **phiên bản cũ** vào cache.

Kết quả: cache lại chứa dữ liệu cũ sau khi B đã xóa. Đặt TTL ngắn chỉ giảm thời gian tác động, không loại bỏ race condition. Tùy mức nhất quán cần thiết, có thể cân nhắc phiên bản dữ liệu (versioning), kiểm soát thời điểm ghi cache, vô hiệu hóa theo sự kiện hoặc chiến lược đọc lại nguồn. Khi nghiệp vụ không chấp nhận dữ liệu cũ, đường đi quyết định quan trọng nên đọc hệ thống có thẩm quyền thay vì phụ thuộc cache.

Các kiểu cache khác cũng có đánh đổi:

| Mẫu | Luồng ghi/đọc | Lợi thế | Đánh đổi |
| --- | --- | --- | --- |
| Cache-aside | Ứng dụng đọc cache; cache miss thì đọc database và điền cache | Chỉ cache dữ liệu thực sự được đọc | Miss chậm, phải xử lý stale data và stampede |
| Write-through (ứng dụng điều phối) | Sau khi ghi nguồn, ứng dụng ghi hoặc làm mới cache đồng bộ | Cache có thể được cập nhật sớm | Hai hệ thống không tự có giao dịch chung; lỗi từng bước tạo sai lệch |
| Write-behind / write-back | Ghi vào lớp đệm trước; dữ liệu nguồn được cập nhật sau | Giảm tải ghi trên đường request | Nguy cơ mất ghi khi đệm lỗi; retry, thứ tự và phục hồi phức tạp |

**Cache stampede** xảy ra khi một khóa phổ biến vừa hết hạn và nhiều request cùng truy vấn database để nạp lại. Các biện pháp có thể dùng là TTL có độ lệch ngẫu nhiên, chỉ cho một request làm nhiệm vụ nạp lại theo khóa, làm mới sớm hoặc giới hạn số truy vấn đồng thời. Cũng cần quyết định cách cache kết quả “không tồn tại” trong thời gian ngắn để hạn chế lặp lại các truy vấn không có kết quả.

## 4. Redis làm kho trạng thái chung của nhiều Java instance

Một service chạy trên nhiều instance không thể dựa vào biến trong RAM của từng tiến trình để lưu trạng thái mà tất cả instance đều phải thấy. Redis cung cấp điểm truy cập theo khóa qua mạng:

```mermaid
flowchart TB
    LB[Load Balancer]
    LB --> J1[Java API instance 1]
    LB --> J2[Java API instance 2]
    LB --> J3[Java API instance 3]
    J1 --> R[(Redis: shared state)]
    J2 --> R
    J3 --> R
```

Ví dụ:

- **Session:** `session:<id>` chứa trạng thái đăng nhập tối thiểu và TTL. Các instance truy cập cùng khóa; khi xóa hoặc hết hạn, phiên không còn hợp lệ theo quy tắc ứng dụng.
- **Chống xử lý trùng:** `SET request:<id> marker NX EX 60` chỉ tạo khóa nếu chưa tồn tại, hữu ích cho một số yêu cầu loại trùng tạm thời. Khóa kiểu này không thay thế cơ chế idempotency bền vững của thao tác tài chính; nếu xử lý lỗi hoặc tác vụ kéo dài hơn TTL, cần thiết kế bổ sung.
- **Bộ đếm:** `INCR page:42:views` giúp nhiều instance tăng cùng một số mà không phải đồng bộ biến trong từng JVM.

**TTL không đồng nghĩa session an toàn.** Session phải có chính sách xác thực và thu hồi phù hợp; đường truyền tới Redis cần được bảo vệ, quyền truy cập phải được giới hạn và dữ liệu nhạy cảm nên được tối thiểu hóa. Đừng để Redis mở trực tiếp ra mạng công cộng.

### Ví dụ giới hạn yêu cầu trong một cửa sổ đơn giản

Giả sử muốn đếm số yêu cầu của một người dùng kể từ yêu cầu đầu tiên trong 60 giây. Gọi `INCR` rồi `EXPIRE` bằng hai request độc lập có một khoảng trống: ứng dụng có thể lỗi sau khi tăng nhưng trước khi gắn TTL. Một script Redis giúp gộp logic thành một thao tác nguyên tử ở phía server:

```lua
-- KEYS[1]: ví dụ rate:user:7
-- ARGV[1]: TTL tính bằng mili giây, ví dụ 60000
local count = redis.call('INCR', KEYS[1])
if count == 1 then
    redis.call('PEXPIRE', KEYS[1], ARGV[1])
end
return count
```

Giá trị trả về là số yêu cầu trong cửa sổ theo kiểu **fixed window tính từ lần tạo khóa**; ứng dụng tự so sánh với giới hạn. Đây là ví dụ nhập môn, chưa xử lý mọi yêu cầu của một hệ thống rate limiting phân tán (như clock, nhiều vùng triển khai, tải đột biến quanh ranh giới cửa sổ, chính sách fail-open/fail-closed). Không dùng `KEYS` được dựng trực tiếp từ dữ liệu không kiểm soát nếu chưa có chính sách đặt tên khóa.

## 5. Chọn cấu trúc dữ liệu theo luồng truy cập

Redis không chỉ là nơi đặt một chuỗi JSON. Một thiết kế hiệu quả chọn kiểu dữ liệu theo các thao tác cần thực hiện:

| Nhu cầu của hệ thống học tập | Cấu trúc | Ví dụ khóa | Lệnh thường dùng |
| --- | --- | --- | --- |
| Cache thông tin một khóa học | String chứa JSON | `cache:course:42` | `SET ... EX`, `GET` |
| Lưu vài thuộc tính phiên | Hash | `session:token123` | `HSET`, `HGET`, `EXPIRE` |
| Đếm lượt xem bài học | String dạng số nguyên | `lesson:42:views` | `INCR`, `GET` |
| Kiểm tra học viên thuộc khóa học | Set | `course:42:students` | `SADD`, `SISMEMBER` |
| Xếp hạng học viên theo điểm | Sorted Set | `course:42:leaderboard` | `ZADD`, `ZREVRANGE` |
| Ghi sự kiện học tập cần đọc lại | Stream | `events:learning` | `XADD`, `XREADGROUP`, `XACK` |

Một số lệnh Redis CLI minh họa cách dữ liệu được dùng:

```redis
SET cache:course:42 '{"id":42,"title":"Redis"}' EX 300
GET cache:course:42
TTL cache:course:42

INCR lesson:42:views

SADD course:42:students student:7 student:8
SISMEMBER course:42:students student:7

ZADD course:42:leaderboard 90 student:7 78 student:8
ZREVRANGE course:42:leaderboard 0 1 WITHSCORES

XADD events:learning * type lesson_completed studentId 7 lessonId 42
XRANGE events:learning - + COUNT 5
```

Các khóa này chỉ là **quy ước đặt tên**. Dấu hai chấm `:` không tạo quan hệ khóa ngoại hay cây thư mục. Nếu ứng dụng cần truy vấn “tất cả học viên có nhiều điều kiện trên nhiều bảng”, database quan hệ thường thích hợp hơn; nếu truy cập theo khóa hoặc cần thao tác trên Set/Sorted Set thì Redis có lợi thế rõ ràng.

Không nên nhầm Redis Stream với một message broker chuyên dụng về khả năng lưu giữ lâu dài và khối lượng tải: cần kiểm chứng yêu cầu throughput, retention, xử lý lại và tính sẵn sàng trước khi lựa chọn. Các kiểu dữ liệu khác nhau còn có chi phí bộ nhớ và độ phức tạp lệnh khác nhau.

## 6. Redis và kiến trúc hướng sự kiện

Có hai cơ chế thường gặp, với ý nghĩa khác nhau:

- **Pub/Sub:** publisher phát thông báo đến subscriber đang kết nối và đang đăng ký kênh. Cơ chế này phù hợp với tín hiệu tức thời không cần đọc lại; thông báo thường không được lưu cho subscriber vắng mặt.
- **Streams:** Redis lưu bản ghi có ID; consumer group cho phép phân phối công việc giữa nhiều consumer, theo dõi bản ghi đang chờ xác nhận và `XACK` sau khi xử lý. Consumer có thể nhận lại bản ghi chưa xác nhận, nên cần xử lý **idempotent**.

Ví dụ hệ thống đặt hàng muốn phát sự kiện `OrderCreated` để dịch vụ gửi email và dịch vụ thống kê cùng xử lý. Nếu ghi database thành công nhưng gửi sự kiện sang Redis thất bại, sẽ có đơn hàng không có sự kiện. Nếu gửi sự kiện trước rồi giao dịch database rollback, sẽ có sự kiện cho đơn hàng không tồn tại. Hai hệ thống không tự chia sẻ một giao dịch nguyên tử.

Một cách giảm rủi ro mất sự kiện là **transactional outbox**:

```mermaid
flowchart LR
    APP[Order Service] -->|Một giao dịch SQL| DB[(Orders + Outbox)]
    DB -->|Relay đọc outbox| RELAY[Outbox Relay]
    RELAY -->|XADD| STREAM[(Redis Stream)]
    STREAM -->|XREADGROUP| WORKER[Consumer]
    WORKER -->|XACK sau xử lý| STREAM
```

Đơn hàng và bản ghi outbox được ghi trong **cùng một giao dịch của database**. Relay đọc outbox, phát sang Stream rồi đánh dấu/ghi nhận đã phát. Nếu relay dừng sau khi phát nhưng trước khi ghi nhận hoàn tất, nó có thể phát trùng khi chạy lại. Vì vậy, cả relay và consumer cần chiến lược retry và deduplication/idempotency. Outbox giúp tránh khoảng trống giữa ghi nghiệp vụ và ghi nhận ý định phát sự kiện, nhưng không tự đem lại thực thi đúng một lần trong toàn hệ thống.

## 7. Tính sẵn sàng, lưu bền và giới hạn nhất quán

Khi Redis là một thành phần chung của nhiều service, nó có thể trở thành điểm nghẽn hoặc điểm lỗi tập trung nếu triển khai thiếu kế hoạch. Cần phân biệt ba nhóm cơ chế:

| Cơ chế | Giải quyết chủ yếu | Không tự bảo đảm |
| --- | --- | --- |
| **RDB snapshot** | Khôi phục từ ảnh chụp dữ liệu đã được ghi xuống đĩa | Giữ mọi ghi kể từ snapshot gần nhất |
| **AOF** | Phát lại log các thao tác thay đổi dữ liệu khi phục hồi | Không mất một ghi nào trong mọi sự cố; còn phụ thuộc `appendfsync` và nền tảng lưu trữ |
| **Replication** | Có bản sao trên replica, phục vụ một số nhu cầu đọc và failover | Nhất quán đồng bộ tuyệt đối; Redis replication thông thường là bất đồng bộ |
| **Sentinel** | Giám sát và tự động failover cho kiến trúc primary–replica | Chia dữ liệu thành nhiều shard |
| **Redis Cluster** | Phân phối các hash slot trên nhiều primary và hỗ trợ failover | Giao dịch nhiều khóa tùy ý qua các slot; không mất dữ liệu khi primary lỗi |

Trong mô hình replication thông thường, primary có thể xác nhận một lệnh ghi trước khi replica nhận được nó. Nếu failover xảy ra đúng lúc, một phần ghi gần nhất có thể mất. Những cơ chế xác nhận replica như `WAIT` có thể giúp giảm rủi ro trong một số tình huống, nhưng bản thân chúng không biến Redis thành kho lưu trữ có cam kết nhất quán mạnh trong mọi sự cố.

Redis Cluster phân phối khóa vào các **hash slot**; một số lệnh hoặc giao dịch nhiều khóa chỉ hoạt động khi những khóa liên quan cùng slot. **Hash tag** như `order:{42}:items` và `order:{42}:status` có thể giúp hai khóa đi vào cùng slot. Tuy nhiên, dồn quá nhiều khóa nóng vào cùng một slot có thể gây mất cân bằng tải; cần thiết kế theo mẫu truy cập và kiểm tra phân bố thực tế.

### Bộ nhớ là một phần của kiến trúc dữ liệu

Redis chủ yếu làm việc với RAM, nên thiết kế phải tính cả phần dữ liệu và overhead của khóa/cấu trúc. Cấu hình `maxmemory` và `maxmemory-policy` quyết định hành vi khi đạt giới hạn:

- Với chính sách eviction phù hợp cho cache, Redis có thể loại bỏ khóa theo thuật toán/chính sách đã chọn.
- Với `noeviction`, một số lệnh ghi cần thêm bộ nhớ có thể trả lỗi thay vì tự loại bỏ dữ liệu.
- TTL và eviction khác nhau: khóa chưa hết hạn vẫn có thể bị eviction, còn khóa hết hạn có thể bị loại bỏ dù chưa chạm giới hạn RAM.

Với dữ liệu quan trọng, cần lựa chọn eviction policy và tách workload phù hợp: một cache được phép loại bỏ khóa liên tục có thể không nên dùng chung cấu hình với kho trạng thái cần giữ bền. Đồng thời phải có backup, kiểm tra khôi phục và giám sát dung lượng tăng dần.

## 8. Tích hợp Redis với Java mà không làm nghiệp vụ phụ thuộc mù quáng

Các thư viện phổ biến gồm **Lettuce**, **Jedis** và **Spring Data Redis**. Java service phải quyết định thời gian chờ kết nối, số kết nối, cách serialize, TTL, retry và hành vi khi Redis không sẵn sàng.

Ví dụ **mã giả** cho đường đọc dữ liệu sản phẩm khi Redis chỉ là cache:

```java
Product getProduct(long id) {
    String key = "cache:product:" + id;
    try {
        String cached = redis.get(key); // Mã minh họa; API phụ thuộc client
        if (cached != null) {
            return deserializeProduct(cached);
        }
    } catch (CacheException ex) {
        log.warn("Redis cache unavailable", ex);
    }

    Product product = productRepository.findById(id);
    if (product != null) {
        try {
            redis.setWithTtl(key, serialize(product), 300);
        } catch (CacheException ex) {
            log.warn("Cannot update product cache", ex);
        }
    }
    return product;
}
```

Đây là đoạn mô tả trách nhiệm của service, **không phải mã biên dịch trực tiếp**; `CacheException`, `setWithTtl` và hàm deserialize phải được ánh xạ sang API client thực tế. Ở đây database là nguồn dữ liệu chính và Redis là lớp tối ưu. Vì vậy, lỗi cache có thể được ghi log và request vẫn phục vụ từ database theo chính sách của hệ thống. Nhưng nếu Redis giữ session hoặc trạng thái bắt buộc để cấp quyền, hành vi fallback phải nghiêm ngặt hơn; không thể tự động coi lỗi Redis là bằng chứng người dùng đã được xác thực.

Tránh retry mọi lệnh không giới hạn. Retry có thể làm tăng tải khi Redis đang quá tải; với thao tác có tác dụng phụ, phải xác định retry có thể gây lặp hay không. Cần cấu hình giới hạn timeout, số kết nối, circuit breaker khi phù hợp và giám sát các tình huống cache miss hàng loạt.

## 9. Quan sát kiến trúc khi chạy thật

Độ trễ thấp khi thử một lệnh Redis không chứng minh toàn hệ thống hoạt động tốt. Cần quan sát Redis **cùng với** Java API và database phía sau.

| Tín hiệu | Ý nghĩa | Cách kiểm tra sơ bộ |
| --- | --- | --- |
| Cache hit/miss | Có thực sự giảm truy cập database hay không | Metric ứng dụng; `INFO stats` chỉ cho số liệu cấp Redis, cần diễn giải theo workload |
| Latency p95/p99 | Request chậm ở đuôi phân phối | Đo ở Java client và end-to-end API |
| Memory và eviction | Khóa có bị loại bỏ do thiếu RAM không | `INFO memory`, `INFO stats` |
| Lệnh chậm, tác vụ lớn | Lệnh nào tạo ra điểm nghẽn | `SLOWLOG GET 10`, `LATENCY LATEST` nếu latency monitor được bật |
| Kết nối và lỗi timeout | Client/pool đang quá tải hay không | `INFO clients` và metric JVM |
| Replication lag, failover | Bản sao có theo kịp primary không | `INFO replication`, log sự kiện failover |
| Tải database khi Redis gặp lỗi | Hệ thống có khả năng chịu cache miss đồng loạt không | Metric SQL, pool và tỷ lệ lỗi ứng dụng |

Không sử dụng `KEYS *` để quét toàn bộ khóa trong hệ thống lớn vì nó có thể chặn xử lý lâu; nếu cần duyệt từng nhóm khóa, dùng `SCAN` theo con trỏ. Tránh các tập giá trị rất lớn, khóa nóng và những lệnh có độ phức tạp tuyến tính trên dữ liệu lớn ở đường request nhạy độ trễ. Đừng chỉ đọc `SLOWLOG` để kết luận về toàn bộ thời gian request vì nó không đo thời gian mạng đi và về giữa ứng dụng và Redis.

## 10. Thiết kế mẫu: Redis cho nền tảng học trực tuyến

Giả sử hệ thống học trực tuyến có Java API và PostgreSQL/MySQL làm nơi lưu học viên, đăng ký khóa học, kết quả kiểm tra chính thức. Ta có thể phân công:

| Yêu cầu | Nơi dữ liệu chính | Redis hỗ trợ | Quy tắc vận hành |
| --- | --- | --- | --- |
| Thông tin học viên và đăng ký học | RDBMS | Cache thông tin công khai được đọc thường xuyên | Có TTL và vô hiệu hóa khi dữ liệu nguồn thay đổi |
| Session đăng nhập | Tùy kiến trúc định danh và chính sách phiên | Hash/String theo khóa phiên, TTL | Thu hồi phiên, ACL/TLS và hành vi rõ ràng khi Redis lỗi |
| Đếm lượt mở bài học | Redis hoặc hệ thống dữ liệu bền tùy yêu cầu chính xác | `INCR` theo khóa bài | Nếu cần báo cáo chính thức, thiết kế đồng bộ vào nguồn bền |
| Kiểm tra học viên tham gia một lớp | RDBMS | Set dùng cho tra cứu nhanh | Không để tập cache thay thế quan hệ đăng ký có ràng buộc |
| Top điểm theo khóa học | RDBMS giữ kết quả chính thức | Sorted Set cho bảng xếp hạng | Xác định cách làm mới khi cập nhật điểm |
| Sự kiện hoàn thành bài | RDBMS/outbox nếu cần độ bền nghiệp vụ | Streams cho consumer nội bộ | Retry, idempotency, giám sát pending và retention |

Khi thực hiện thiết kế, hãy trả lời tuần tự: **đường đọc nào cần nhanh; dữ liệu nào được phép cũ; dữ liệu nào không được phép mất; khóa nào phải hết hạn; dữ liệu sẽ được khôi phục từ đâu; và nếu Redis lỗi thì luồng nghiệp vụ có tiếp tục không?**

Một hệ thống có thể tách Redis cache ra khỏi Redis giữ trạng thái/sự kiện nếu yêu cầu memory policy, persistence, bảo mật hoặc mức sẵn sàng khác nhau. Quyết định gom hay tách phải dựa trên tính chất workload, chi phí vận hành và bằng chứng đo thực tế, không chỉ số lượng service.

### Bài tập vận dụng

Hãy vẽ kiến trúc cho một Java API quản lý khóa học với bốn use case: xem mô tả khóa học, cập nhật thông tin khóa học, tăng lượt xem và đăng ký học viên. Với từng use case, nêu:

1. Nguồn dữ liệu có thẩm quyền là Redis hay RDBMS? Vì sao?
2. Redis dùng kiểu dữ liệu gì, tên khóa ra sao, có TTL không?
3. Điều gì xảy ra khi cache miss, khi hai request ghi đồng thời và khi Redis tạm thời mất kết nối?
4. Nếu một primary Redis hỏng trước khi replica nhận đủ ghi, nhóm dữ liệu nào có thể được tạo lại, nhóm nào cần cơ chế bảo vệ bổ sung?
5. Cần theo dõi metric nào để biết Redis đang giúp giảm tải thay vì trở thành điểm nghẽn?

**Điểm cần nhớ:** Redis là một thành phần của **kiến trúc dữ liệu và luồng xử lý**, không chỉ là một server để chạy `GET`/`SET`. Giá trị của Redis đến từ việc đặt đúng trách nhiệm: tăng tốc dữ liệu có thể tái tạo, chia sẻ trạng thái theo khóa, thực hiện phép toán tập hợp/bộ đếm/xếp hạng và hỗ trợ một số luồng sự kiện. Tính đúng đắn của hệ thống phụ thuộc vào ranh giới dữ liệu, chiến lược nhất quán, lưu bền, dự phòng, cách client Java xử lý lỗi và khả năng quan sát khi vận hành.
