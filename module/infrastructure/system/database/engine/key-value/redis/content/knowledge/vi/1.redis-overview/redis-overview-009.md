# Giới hạn sử dụng Redis và những trường hợp nên chọn công nghệ khác

Redis là hệ thống dữ liệu khóa–giá trị hoạt động chủ yếu trong bộ nhớ, nổi bật với độ trễ thấp và các cấu trúc String, Hash, Set, Sorted Set, List và Streams. Redis còn cung cấp TTL, giao dịch, cơ chế lưu bền, replication, clustering và các thư viện client cho Java cùng nhiều ngôn ngữ khác. Nhờ đó, Redis phù hợp với cache, session, bộ đếm, rate limiting, leaderboard và một số luồng xử lý sự kiện.

Tuy vậy, **tốc độ cao không đồng nghĩa với việc Redis phù hợp để giữ mọi loại dữ liệu**. Những yêu cầu như lưu trữ lâu dài với giá thấp, giao dịch nhiều bảng có ràng buộc phức tạp, truy vấn phân tích trên tập dữ liệu lớn, tìm kiếm toàn văn hoặc nhật ký sự kiện cần phát lại nhiều ngày thường dẫn đến lựa chọn công nghệ khác.

Bài này thuộc phần **Tổng quan Redis** của module `DATABASE_ENGINE_KEY_VALUE_REDIS`. Mục tiêu là nhận ra giới hạn thực tế của Redis, biết khi nào nên bổ sung công nghệ khác và biết cách sử dụng Redis **cùng** cơ sở dữ liệu hoặc hệ thống xử lý khác trong một kiến trúc.

## 1. Xác định Redis đang giữ vai trò gì

Trước khi chọn công nghệ, cần phân biệt ba vai trò:

| Vai trò của Redis | Dữ liệu có thể lấy lại từ đâu? | Điều cần ưu tiên |
| --- | --- | --- |
| **Cache** | Cơ sở dữ liệu gốc, dịch vụ khác hoặc phép tính có thể chạy lại | Độ trễ thấp, thời hạn sống, chính sách loại bỏ khóa, cache miss |
| **Trạng thái vận hành** | Có thể tái tạo một phần nhưng vẫn ảnh hưởng trải nghiệm, ví dụ session hoặc bộ đếm đang hoạt động | Tính sẵn sàng, TTL, mức mất dữ liệu chấp nhận được, hành vi khi restart |
| **Kho dữ liệu chính** (*system of record*) | Không có nguồn khác giữ bản chính đầy đủ | Tính đúng đắn, độ bền sau sự cố, backup, khôi phục, giới hạn giao dịch và nhất quán |

Redis **có thể** là nơi lưu dữ liệu chính trong một số sản phẩm có mô hình dữ liệu, mức nhất quán và rủi ro phù hợp. Không nên kết luận rằng mọi dữ liệu quan trọng đều bị cấm lưu trong Redis. Nhưng nếu dùng Redis làm nguồn dữ liệu duy nhất, cần chứng minh được rằng thiết kế đáp ứng yêu cầu phục hồi, tính đúng đắn và vận hành; không thể dựa vào tốc độ truy cập để thay cho đánh giá đó.

Ví dụ: số lượt thích đang hiển thị có thể được đếm trong Redis và đối soát định kỳ, trong khi **lịch sử thanh toán đã hoàn tất** thường cần ghi vào hệ thống có giao dịch và kiểm toán đáp ứng yêu cầu nghiệp vụ.

## 2. Giới hạn bộ nhớ, kích thước dữ liệu và chi phí

### 2.1. Bộ dữ liệu chủ yếu nằm trong RAM

Trong cách triển khai Redis thông thường, keyspace và các cấu trúc dữ liệu được giữ trong RAM để xử lý yêu cầu. Việc bật RDB hoặc AOF giúp **khôi phục** trạng thái, nhưng không biến Redis thành một hệ thống tự động chuyển toàn bộ dữ liệu ít dùng sang SSD rồi đọc từng phần khi cần.

Chi phí bộ nhớ không chỉ là tổng kích thước value:

- Tên khóa, kiểu dữ liệu, con trỏ và metadata TTL tiêu tốn thêm bộ nhớ.
- Các cấu trúc có số lượng phần tử lớn có overhead tùy cách mã hóa nội bộ.
- Bộ đệm kết nối client, replication và bộ cấp phát bộ nhớ dùng chung tài nguyên.
- Snapshot và AOF rewrite có thể làm tăng áp lực RAM, CPU và I/O; trên hệ thống dùng `fork`, thay đổi dữ liệu trong khi tác vụ nền chạy còn có chi phí *copy-on-write*.
- `used_memory` không phải lúc nào cũng bằng dung lượng RAM cư trú thực tế (`used_memory_rss`).

Ví dụ, nếu một hệ thống có hàng trăm triệu bản ghi và yêu cầu lưu lịch sử nhiều năm, tổng RAM và chi phí vận hành có thể trở thành rào cản dù từng truy vấn Redis rất nhanh. Một cơ sở dữ liệu lưu trên đĩa hoặc object storage thường phù hợp hơn để giữ lịch sử lớn, ít được truy cập.

### 2.2. `maxmemory` không giải quyết mọi vấn đề

Redis hỗ trợ giới hạn bộ nhớ và các chính sách:

| Chính sách minh họa | Hành vi khi đạt giới hạn | Điểm cần cân nhắc |
| --- | --- | --- |
| `noeviction` | Từ chối một số thao tác ghi cần thêm bộ nhớ | Phù hợp khi tự xóa dữ liệu là không chấp nhận được, nhưng ứng dụng phải xử lý lỗi |
| `allkeys-lru` / `allkeys-lfu` | Có thể loại bỏ khóa dựa trên ước lượng mức sử dụng gần đây hoặc tần suất truy cập | Thường hữu ích cho cache tái tạo được |
| `volatile-ttl` | Chỉ xét các khóa có TTL để loại bỏ, ưu tiên TTL gần hết | Có thể không giải phóng đủ bộ nhớ nếu ít khóa có thời hạn |

Eviction là hành vi xóa khóa khỏi bộ dữ liệu hiện tại, **không phải** chuyển khóa xuống đĩa để đọc lại sau này. Nếu dữ liệu bị eviction mà không có nguồn khác, ứng dụng có thể mất dữ liệu đó.

Clustering giúp phân phối dữ liệu trên nhiều node, nhưng phải xử lý thêm phân mảnh dữ liệu (*sharding*), mất cân bằng khóa lớn, khóa nóng, lỗi mạng và chi phí nhiều máy. Redis Cluster không làm cho từng key hoặc từng node có RAM vô hạn.

**Nên cân nhắc công nghệ khác khi:** dữ liệu rất lớn, tăng dài hạn, phần lớn truy cập hiếm, ưu tiên chi phí/GB hơn độ trễ cực thấp. Những lựa chọn thường gặp gồm PostgreSQL/MySQL, Cassandra/DynamoDB theo yêu cầu phân phối, RocksDB/LevelDB cho lưu trữ key–value nhúng cục bộ, hoặc object storage cho tệp và lịch sử dạng đối tượng.

## 3. Giới hạn lưu bền và tính nhất quán sau lỗi

Redis có hai cơ chế persistence chính:

- **RDB:** lưu snapshot theo mốc thời gian; cập nhật sau snapshot gần nhất có thể mất khi xảy ra sự cố.
- **AOF:** lưu thông tin các thay đổi và hỗ trợ đồng bộ xuống đĩa theo chính sách `appendfsync` như `everysec` hoặc `always`. Mức bảo vệ tăng khi đồng bộ thường xuyên hơn, đổi lại có chi phí I/O.

Điều quan trọng là phải phân biệt:

| Thuật ngữ | Câu hỏi |
| --- | --- |
| **Ghi thành công** (*acknowledgement*) | Client đã nhận phản hồi thành công từ Redis? |
| **Lưu bền** (*durability*) | Bản ghi còn có thể phục hồi sau khi mất nguồn hoặc lỗi tiến trình? |
| **Nhân bản** (*replication*) | Replica đã nhận được cập nhật từ node chính? |
| **Nhất quán** (*consistency*) | Các node/client quan sát trạng thái đúng theo mức bảo đảm ứng dụng cần? |

Replication Redis thông thường là **bất đồng bộ**. Khi primary gặp lỗi, replica được chọn tiếp quản có thể chưa nhận đủ các ghi vừa được xác nhận; việc failover vì vậy có thể làm mất một số thay đổi. Lệnh `WAIT` có thể đợi số replica báo đã nhận dữ liệu, nhưng **không tự biến Redis thành hệ thống đồng thuận giao dịch có cam kết không mất dữ liệu**. Độ bền trên thiết bị lưu trữ của replica cũng là câu chuyện riêng.

Ví dụ: một API trả “thanh toán thành công” sau khi chỉ ghi trạng thái vào Redis. Ngay sau đó primary mất điện hoặc failover đến replica chưa có ghi mới nhất. Nếu hệ thống không có nguồn dữ liệu bền vững độc lập và cơ chế đối soát, trạng thái thanh toán có thể không phản ánh giao dịch đã xảy ra.

Đối với dữ liệu tài chính, tồn kho phải tuyệt đối chính xác theo giao dịch, lịch sử kiểm toán hoặc thông tin pháp lý, cần đánh giá một cơ sở dữ liệu có giao dịch và chính sách lưu bền đáp ứng mức RPO/RTO. Redis có thể tăng tốc đọc hoặc hỗ trợ khóa/tạm giữ, nhưng phải định nghĩa rõ **ai là nguồn sự thật cuối cùng**.

## 4. Giới hạn truy vấn, quan hệ và ràng buộc dữ liệu

Redis core tổ chức dữ liệu chủ yếu theo key và cấu trúc mà ứng dụng tự thiết kế. Truy xuất tốt nhất là khi đã biết khóa hoặc biết cấu trúc nào cần thao tác. Nó không cung cấp cùng trải nghiệm với một RDBMS về:

- Truy vấn SQL linh hoạt với `JOIN` trên nhiều bảng quan hệ.
- Khóa ngoại, ràng buộc kiểm tra dữ liệu (*CHECK*), schema quan hệ và tính toàn vẹn được cưỡng chế tập trung.
- Giao dịch nhiều bảng, chỉ mục thứ cấp và tối ưu hóa truy vấn phức tạp theo nhu cầu nghiệp vụ.
- Báo cáo nhóm/lọc trên những thuộc tính phát sinh mà trước đó chưa được thiết kế thành key hoặc cấu trúc tra cứu.

Ví dụ, một ứng dụng cần truy vấn: “Tổng doanh thu từng tỉnh trong ba tháng, chỉ tính đơn hàng đã hoàn tiền một phần, nhóm theo loại sản phẩm và loại khách hàng.” Trong RDBMS có schema và chỉ mục phù hợp, bài toán có thể được diễn đạt bằng SQL; trong Redis core, thường phải chuẩn bị trước nhiều khóa hoặc tính toán riêng ở ứng dụng.

Redis cung cấp `MULTI`/`EXEC`, `WATCH`, Lua script và Redis Functions để thực hiện các thao tác có tính nguyên tử phù hợp. Nhưng giao dịch Redis **không tương đương đầy đủ** với transaction SQL: một lệnh thất bại trong lúc `EXEC` không làm Redis tự động rollback những lệnh đã thực thi thành công trước đó. Việc thao tác xuyên nhiều khóa trong Redis Cluster cũng chịu ràng buộc hash slot.

**Lưu ý về phần mở rộng:** những hệ sinh thái và module như Redis Query Engine/RediSearch hoặc RedisJSON có thể bổ sung tìm kiếm, chỉ mục và thao tác tài liệu JSON. Vì vậy nhận định “Redis không thể tìm kiếm văn bản” là quá tuyệt đối. Cần phân biệt **Redis core** với tính năng mở rộng, phiên bản, giấy phép, chi phí bộ nhớ và giới hạn triển khai thực tế. Nếu trọng tâm là truy vấn quan hệ đa dạng, một RDBMS vẫn thường là lựa chọn dễ quản lý hơn.

## 5. Giới hạn độ trễ khi lệnh lớn và dữ liệu mất cân bằng

Redis rất nhanh với nhiều thao tác nhỏ, nhưng không có nghĩa *mọi* lệnh đều luôn mất một khoảng thời gian hằng số. Các lệnh xử lý nhiều phần tử, key quá lớn hoặc script chạy lâu có thể gây nghẽn.

| Ví dụ | Rủi ro | Cách cân nhắc |
| --- | --- | --- |
| `KEYS *` trên dữ liệu lớn | Quét toàn bộ keyspace và có thể làm chậm Redis | Dùng `SCAN` theo lô khi cần duyệt; vẫn phải tính tổng chi phí quét |
| `HGETALL` trên Hash quá lớn | Trả nhiều dữ liệu, tăng mạng, CPU và độ trễ | Chỉ đọc trường cần dùng hoặc chia nhỏ dữ liệu |
| `SMEMBERS` trên Set khổng lồ | Lấy toàn bộ phần tử và tạo phản hồi lớn | Dùng `SSCAN` khi cần duyệt từng phần |
| `LRANGE` lấy cả List rất dài | Sao chép/truyền lượng lớn dữ liệu | Giới hạn phạm vi và phân trang phù hợp |
| Lua script / function xử lý quá lâu | Có thể chặn việc xử lý các yêu cầu khác | Giữ thao tác nguyên tử ngắn và có giới hạn |
| Một key “nóng” | Dù đã sharding, một node vẫn chịu phần lớn tải | Đánh giá phân tán tải, mô hình đếm/tổng hợp hoặc thiết kế khóa lại |

`SCAN` có tính chất duyệt tăng dần nhưng không tạo snapshot nhất quán trong lúc keyspace đang thay đổi; phần tử có thể xuất hiện lặp hoặc kết quả thay đổi, nên ứng dụng cần thiết kế xử lý tương ứng.

Khi yêu cầu báo cáo hoặc scan hàng tỷ bản ghi, nên dùng hệ thống được tối ưu cho quét và phân tích cột như ClickHouse, data warehouse hoặc cơ sở dữ liệu lưu trên đĩa, thay vì ép Redis phục vụ những phép quét lớn ngoài mục tiêu thiết kế.

## 6. Redis Streams, Pub/Sub và giới hạn của hệ thống thông điệp

Redis có hai cơ chế khác nhau:

**Pub/Sub** đẩy thông điệp tới subscriber đang kết nối. Khi subscriber mất kết nối, thông điệp đã phát thường không được lưu để subscriber quay lại đọc; không có cơ chế tự động phát lại lịch sử như một log bền vững.

**Streams** lưu bản ghi theo ID và hỗ trợ consumer group, pending entries cùng `XACK`. Điều này hữu ích cho các tác vụ bất đồng bộ, hàng đợi công việc và một số pipeline sự kiện. Tuy nhiên, việc xử lý một bản ghi rồi gọi `XACK` không tự bảo đảm *exactly once* cho tác động bên ngoài như ghi database hoặc gửi email. Worker có thể thực thi xong rồi lỗi trước khi ack, khiến công việc được giao lại; cần idempotency và cơ chế chống xử lý trùng.

| Nhu cầu | Redis có thể đáp ứng khi | Cân nhắc công nghệ khác khi |
| --- | --- | --- |
| Gửi tín hiệu realtime | Subscriber chỉ cần nhận sự kiện khi đang online | Thông điệp bắt buộc phải lưu, phát lại và kiểm toán |
| Hàng đợi tác vụ vừa và nhỏ | Khối lượng, thời gian giữ và mô hình retry đơn giản, có kiểm soát | Routing/ack/dead-letter/retry phức tạp là chức năng lõi của hệ thống |
| Event streaming | Stream và retention tương đối gọn, lượng dữ liệu phù hợp RAM | Cần log lớn, replay dài hạn, nhiều nhóm đọc độc lập và throughput phân vùng quy mô lớn |

Ví dụ lựa chọn:

- **RabbitMQ** thường được cân nhắc khi trọng tâm là message broker với routing, acknowledgment, retry và dead-letter theo mô hình hàng đợi.
- **Apache Kafka / Apache Pulsar** thường được cân nhắc khi trọng tâm là event log lưu bền, phân vùng, nhiều consumer group và khả năng phát lại sự kiện trong khoảng lưu giữ dài.
- **Redis Streams** vẫn rất hữu ích khi hệ thống đã dùng Redis, quy mô phù hợp và các yêu cầu giữ liệu, xử lý trùng cùng phục hồi đều đã được thiết kế.

Không có lựa chọn nào tự đảm bảo mọi hiệu ứng ngoại vi chỉ xảy ra đúng một lần. Với các workflow quan trọng, cần xác định rõ ranh giới transaction, idempotency key, retry và xử lý sự kiện lỗi.

## 7. Giới hạn của Redis Cluster và vận hành phân tán

Redis Cluster phân phối khóa theo **hash slot** giữa các node. Nó giải quyết một phần bài toán mở rộng dung lượng và tính sẵn sàng, nhưng giới thiệu thêm những ràng buộc:

1. **Lệnh nhiều khóa:** trong Cluster, nhiều thao tác nhiều key chỉ thực hiện được khi các khóa nằm cùng hash slot. Có thể dùng *hash tag* như `order:{501}:status` và `order:{501}:items` để cố ý đưa các khóa liên quan vào cùng slot, nhưng tập trung quá nhiều dữ liệu một slot sẽ tạo điểm nóng.
2. **Failover:** replica có thể trễ primary; khi mất kết nối hoặc chuyển vai, một phần ghi gần nhất có thể không được giữ.
3. **Resharding:** khi phân phối lại slot, client cần xử lý redirect (`MOVED`/`ASK`); kết nối và retry phải được client hỗ trợ đúng.
4. **Khóa và phần tử lớn:** một key không tự được chia nội dung ra nhiều node. Một tập hợp hoặc Stream quá lớn vẫn gây áp lực lên node sở hữu slot đó.
5. **Chi phí vận hành:** nhiều node làm tăng nhu cầu giám sát bộ nhớ, mạng, persistence, backup, cấu hình bảo mật và kiểm tra phục hồi.

Vì vậy câu “chỉ cần thêm node là Redis giải quyết mọi vấn đề quy mô” không đúng. Nếu bài toán đòi hỏi dữ liệu bền vững phân tán cực lớn, giao dịch đa thực thể hoặc truy vấn linh hoạt xuyên shard, cần so sánh kỹ với các hệ thống được thiết kế chuyên biệt cho những yêu cầu đó.

## 8. Cache nhanh nhưng vẫn có thể trả dữ liệu sai thời điểm

Khi Redis được dùng làm cache, những vấn đề chính không nằm ở tốc độ `GET` mà nằm ở **đồng bộ cache với nguồn dữ liệu gốc**:

- **Stale data:** dữ liệu nguồn đã thay đổi nhưng key cache còn giá trị cũ.
- **Cache stampede:** nhiều request cùng gặp cache miss và đồng thời gọi đến database.
- **Hot key:** một key được truy cập quá nhiều, gây quá tải một node.
- **Cache penetration:** yêu cầu liên tục đến các khóa không tồn tại, khiến database nhận nhiều truy vấn không hữu ích.
- **Eviction bất ngờ:** key mất trước TTL khi bộ nhớ đầy và chính sách cho phép loại bỏ.

Một mẫu phổ biến là **cache-aside**:

```mermaid
flowchart TD
    U["Client yêu cầu sản phẩm"] --> A["Ứng dụng"]
    A --> R{"GET cache:product:42"}
    R -->|Cache hit| OK["Trả dữ liệu đã cache"]
    R -->|Cache miss| DB[("Cơ sở dữ liệu nguồn")]
    DB --> A2["Ứng dụng đọc, chuyển đổi dữ liệu"]
    A2 --> C["SET cache:product:42 EX 60"]
    C --> OK
    W["Cập nhật sản phẩm"] --> Tx["Ghi vào DB và COMMIT"]
    Tx --> Del["Vô hiệu hóa cache sau commit"]
```

Ví dụ lệnh Redis ở bước lưu cache:

```redis
SET cache:product:42 '{"id":42,"name":"Bàn làm việc","price":850000}' EX 60
GET cache:product:42
TTL cache:product:42
```

TTL 60 giây chỉ giới hạn thời gian tồn tại; nó **không bảo đảm dữ liệu luôn mới** trong 60 giây đó. Khi thay đổi giá sản phẩm ở database, ứng dụng có thể xóa key cache sau khi transaction commit hoặc triển khai cơ chế invalidation đáng tin cậy hơn. Một lệnh xóa cache có thể thất bại; hệ thống cần chấp nhận cửa sổ dữ liệu cũ hoặc có cơ chế retry/outbox/versioning khi yêu cầu tính nhất quán cao.

Trong thực tế, nếu một kết quả sai cũ có thể làm sai quyết định thanh toán hoặc kiểm soát tồn kho, không nên tin vào cache làm nơi quyết định cuối cùng. Có thể dùng cache để **hiển thị** giá trị dự kiến, nhưng thao tác chốt giao dịch phải xác nhận lại ở nguồn dữ liệu có thẩm quyền.

## 9. Những trường hợp thường nên chọn công nghệ khác

| Bài toán ưu tiên | Lựa chọn nên đánh giá | Vì sao Redis không nên là mặc định duy nhất |
| --- | --- | --- |
| Đơn hàng, thanh toán, tồn kho có quan hệ và ràng buộc | **PostgreSQL, MySQL** hoặc RDBMS phù hợp | Cần transaction, ràng buộc dữ liệu, truy vấn SQL và cơ chế phục hồi nghiệp vụ |
| Tìm kiếm toàn văn với phân tích ngôn ngữ, xếp hạng kết quả, nhiều bộ lọc | **OpenSearch, Elasticsearch** hoặc công cụ search chuyên dụng | Cần pipeline đánh chỉ mục, tìm kiếm và ranking theo tài liệu; Redis core không tập trung vào việc này |
| Báo cáo phân tích lớn, quét lịch sử, tổng hợp nhiều chiều | **ClickHouse**, data warehouse, hệ thống OLAP | Bộ máy phân tích cột và lưu trữ đĩa phù hợp scan/aggregation hơn |
| Hàng đợi có routing/phân phối và vòng đời retry phức tạp | **RabbitMQ** hoặc message broker theo yêu cầu | Cần cơ chế chuyên dụng cho delivery, acknowledgment và xử lý thông điệp lỗi |
| Event log cần lưu nhiều ngày/tháng và replay nhiều lần | **Kafka, Pulsar** | Thiết kế xoay quanh log lưu bền, phân vùng và retention |
| Key–value khối lượng rất lớn, lưu bền theo API dịch vụ | **DynamoDB, Cassandra** hoặc hệ KV phân tán | Có mô hình lưu trữ/phân vùng khác với keyspace in-memory; phải đối chiếu consistency và chi phí |
| KV nhúng trong một tiến trình, dữ liệu ở SSD | **RocksDB, LevelDB** | Là storage engine nhúng dựa trên đĩa, có đánh đổi riêng về chia sẻ và vận hành |
| Tệp, ảnh, bản ghi lưu trữ lâu dài | **Object storage** như S3 hoặc hệ tương đương | Tối ưu cho đối tượng lớn, dung lượng và lưu giữ lâu dài |
| Cache thuần key–value đơn giản | **Redis hoặc Memcached** | Nếu chỉ cần cache không lưu bền và không dùng cấu trúc nâng cao, Memcached đáng để so sánh về độ đơn giản và mô hình phân phối |

Đây là **gợi ý theo đặc tính bài toán**, không phải bảng xếp hạng tốc độ hay khẳng định một sản phẩm luôn tốt hơn sản phẩm khác. Ví dụ Redis có thể hỗ trợ tìm kiếm với phần mở rộng; PostgreSQL cũng có full-text search; một hệ thống có thể đồng thời dùng PostgreSQL làm nguồn dữ liệu, Redis làm cache và OpenSearch làm chỉ mục tìm kiếm.

### Ví dụ A — Hệ thống thương mại điện tử

**Nhu cầu:** hiển thị sản phẩm nhanh, đặt hàng đúng tồn kho, tìm kiếm sản phẩm và theo dõi hành vi.

| Thành phần | Vai trò |
| --- | --- |
| PostgreSQL/MySQL | Lưu sản phẩm, đơn hàng, thanh toán và tồn kho có ràng buộc |
| Redis | Cache sản phẩm phổ biến, session, rate limit, thống kê tạm thời |
| Search engine (khi cần) | Tìm kiếm tên sản phẩm, từ khóa, bộ lọc và relevance |
| Kafka/RabbitMQ (khi cần) | Phân phối sự kiện đơn hàng, gửi email, cập nhật hệ thống ngoài |

Ví dụ thao tác giảm tồn kho nên được bảo vệ ở nguồn có transaction:

```sql
BEGIN;

UPDATE inventory
SET available = available - 1
WHERE sku = 'SKU-42' AND available >= 1;

-- Ứng dụng phải kiểm tra có đúng 1 hàng được cập nhật.
-- Nếu không, ROLLBACK và báo hết hàng.
-- Nếu có, ghi đơn hàng và các dữ liệu liên quan trong cùng transaction.

COMMIT;
```

Sau commit, ứng dụng có thể cập nhật hoặc vô hiệu hóa key cache về tồn kho. Lệnh Redis như `DECR stock:SKU-42` có thể hữu ích để làm bộ đếm hoặc kiểm soát tạm thời, nhưng nếu PostgreSQL là nguồn dữ liệu cuối cùng thì quyết định bán hàng phải tuân theo transaction của PostgreSQL.

### Ví dụ B — Bảng xếp hạng trò chơi

**Nhu cầu:** cập nhật điểm liên tục, đọc top 100 rất nhanh, chấp nhận tính lại bảng từ kết quả trận đấu đã lưu.

Redis với **Sorted Set** là lựa chọn hợp lý:

```redis
ZADD leaderboard:season:7 1520 player:10
ZADD leaderboard:season:7 1830 player:11
ZREVRANGE leaderboard:season:7 0 9 WITHSCORES
```

Nếu toàn bộ điểm chỉ nằm trong Redis mà không có nguồn khôi phục, phải đánh giá persistence/backup nghiêm túc. Nếu lịch sử trận đấu đã được lưu ở database, có thể dựng lại leaderboard khi Redis mất dữ liệu và chấp nhận thời gian phục hồi.

### Ví dụ C — Phân tích nhật ký truy cập hai năm

**Nhu cầu:** truy vấn hàng tỷ sự kiện theo thời gian, nhóm theo vùng, dịch vụ, loại lỗi và xuất báo cáo.

Việc giữ toàn bộ bản ghi trong Redis RAM thường tốn kém và không phù hợp với các phép quét lịch sử. Có thể dùng Redis để hiển thị bộ đếm lỗi theo phút gần nhất, nhưng lưu sự kiện dài hạn trong object storage/search/OLAP theo nhu cầu truy vấn và retention.

## 10. Ra quyết định bằng tiêu chí đo được

Trước khi chọn Redis hoặc một công nghệ thay thế, điền các tiêu chí sau cho **dữ liệu cụ thể**, thay vì đánh giá cả hệ thống bằng một nhãn “nhanh” hoặc “quan trọng”:

| Tiêu chí | Câu hỏi thực tế | Dấu hiệu cần thêm công nghệ khác |
| --- | --- | --- |
| **Nguồn dữ liệu** | Nếu mất Redis, có thể tái tạo toàn bộ giá trị không? | Không thể tái tạo và dữ liệu mang tính pháp lý/tài chính |
| **RPO** | Mất tối đa bao nhiêu giây/phút dữ liệu là chấp nhận được? | Không thể chấp nhận mất một cập nhật đã xác nhận |
| **RTO** | Sau crash cần phục vụ lại sau bao lâu? | Tập dữ liệu lớn khiến nạp RDB/AOF vào RAM quá lâu |
| **Dung lượng và tăng trưởng** | Tập dữ liệu sau 6–24 tháng tốn bao nhiêu RAM và overhead? | Tăng nhanh, phần lớn dữ liệu chỉ được đọc hiếm |
| **Độ trễ và throughput** | P95/P99 yêu cầu bao nhiêu? Có hot key, big key, thao tác O(N)? | Lệnh quét/biến đổi lớn chiếm tài nguyên đường phục vụ |
| **Kiểu truy vấn** | Chủ yếu biết khóa trước hay cần join/lọc/tổng hợp ad hoc? | Phụ thuộc truy vấn phức tạp và ràng buộc quan hệ |
| **Phân phối** | Cần thao tác nhiều key trên nhiều shard không? | Cần transaction phân tán hoặc truy vấn xuyên shard phức tạp |
| **Thông điệp** | Có cần replay nhiều ngày, routing và retry nhiều giai đoạn? | Sự kiện dài hạn hoặc workflow message broker phức tạp |
| **Chi phí vận hành** | Ai theo dõi RAM, persistence, failover, backup và kiểm thử restore? | Không có khả năng vận hành cấu hình phù hợp với rủi ro |

Các chỉ số nên kiểm tra trên Redis đang chạy:

```bash
# Dung lượng và mức tiêu thụ bộ nhớ
redis-cli INFO memory
redis-cli CONFIG GET maxmemory
redis-cli CONFIG GET maxmemory-policy

# Đánh giá tình trạng lưu bền và nhân bản
redis-cli INFO persistence
redis-cli INFO replication

# Theo dõi việc xử lý lệnh, độ trễ và hot key
redis-cli INFO commandstats
redis-cli SLOWLOG GET 10
```

Không nên chạy lệnh quét toàn bộ dữ liệu như `KEYS *` trên môi trường lớn chỉ để “đo thử”. Cần đánh giá theo tải, kích thước value, cấu trúc key và cách ứng dụng thật sự truy cập, không dựa vào một kết quả benchmark lệnh `PING` hay `GET` đơn lẻ.

### Một cây quyết định định hướng

```mermaid
flowchart TD
    Start["Bắt đầu với một nhóm dữ liệu / workload"] --> Q1{"Truy vấn chủ yếu theo key, cần truy cập rất nhanh?"}
    Q1 -->|Không| Alt["Xem RDBMS, Search, OLAP hoặc broker theo kiểu truy vấn"]
    Q1 -->|Có| Q2{"Tập dữ liệu và overhead có phù hợp ngân sách RAM?"}
    Q2 -->|Không| Disk["Đánh giá hệ lưu trữ trên đĩa hoặc kiến trúc phân tầng"]
    Q2 -->|Có| Q3{"Có thể tái tạo hoặc chấp nhận cửa sổ mất dữ liệu?"}
    Q3 -->|Có| Redis["Redis là ứng viên tốt: TTL, eviction, persistence tùy nhu cầu"]
    Q3 -->|Không| Need["Thiết kế nguồn dữ liệu bền vững và giao dịch trước"]
    Need --> Pair["Cân nhắc Redis làm lớp tăng tốc bên cạnh nguồn dữ liệu chính"]
```

Cây quyết định chỉ là công cụ gợi ý; bước cuối vẫn phải thử tải, diễn tập khôi phục và kiểm tra các điều kiện nghiệp vụ. Với những trường hợp cần vừa có Redis vừa có nguồn dữ liệu chính, cần quy định rõ luồng ghi, nguyên tắc invalidation và hành vi khi Redis không sẵn sàng.

## 11. Những ngộ nhận thường gặp

| Ngộ nhận | Cách hiểu chính xác hơn |
| --- | --- |
| “Redis chạy trong RAM nên không thể lưu bền.” | Redis có RDB/AOF và có thể khôi phục, nhưng độ bền phụ thuộc cấu hình và sự cố |
| “Bật AOF là mọi phản hồi `OK` đều được bảo đảm sống sót sau mọi lỗi.” | Chính sách `fsync`, lỗi hệ thống và quy trình khôi phục vẫn ảnh hưởng durability |
| “Có replica là không mất dữ liệu.” | Replication thường bất đồng bộ; failover có thể bỏ sót ghi mới |
| “Có Redis Cluster là mọi giao dịch nhiều key đều như trên một node.” | Multi-key trong Cluster có giới hạn hash slot; phân tán tạo thêm tình huống lỗi |
| “TTL giúp cache luôn đúng với database.” | TTL giới hạn tuổi dữ liệu, không tự xử lý tất cả thay đổi của nguồn |
| “Mọi lệnh Redis đều O(1).” | Độ phức tạp khác nhau theo lệnh, cấu trúc dữ liệu và số phần tử |
| “Redis Stream nghĩa là xử lý nghiệp vụ exactly once.” | Thường cần idempotency và quản lý ack/retry cho hiệu ứng ngoài Redis |
| “Redis không hỗ trợ bất kỳ tìm kiếm nào.” | Redis core tập trung key–value; extension và phiên bản có thể bổ sung tìm kiếm |
| “Redis phải thay thế database để làm hệ thống nhanh hơn.” | Redis thường có hiệu quả nhất khi bổ trợ database ở các điểm nghẽn đã xác định |

## 12. Bài tập vận dụng

**Bài tập 1 — Chọn công nghệ.** Một ứng dụng bán vé có các thành phần: danh sách sự kiện hay xem, vé đã bán, vị trí ghế, danh sách người dùng đang online và lịch sử truy cập một năm. Hãy chỉ ra nguồn dữ liệu chính, thành phần có thể cache bằng Redis, mức rủi ro nếu mất key và nơi cần transaction.

**Bài tập 2 — Đánh giá tình huống sự cố.** Một đội dùng Redis với `appendfsync everysec` và một replica. Ngay sau khi API trả kết quả thành công, node chính gặp sự cố. Trình bày vì sao không thể mặc định rằng một cập nhật cuối cùng đã bền vững, và nêu hai biện pháp giảm rủi ro phù hợp với yêu cầu nghiệp vụ.

**Bài tập 3 — Rà soát cache.** API sản phẩm đọc Redis trước, đọc PostgreSQL sau cache miss và lưu kết quả 10 phút. Khi sản phẩm đổi giá, điều gì có thể khiến khách hàng còn thấy giá cũ? Đề xuất chính sách vô hiệu hóa, TTL, retry và nơi kiểm tra giá cuối cùng trước khi thanh toán.

**Bài tập 4 — Tìm điểm nghẽn.** Redis có `used_memory` tăng đều, `SLOWLOG` ghi nhận các lệnh `HGETALL` trả về nhiều dữ liệu và một leaderboard được đọc rất nhiều. Phân tích cách xác định big key, hot key, ảnh hưởng của dữ liệu lớn và phương án thay đổi key hoặc giới hạn phần dữ liệu trả về.

Khi đưa ra giải pháp, hãy giải thích **dữ liệu nào phải đúng và bền vững**, **dữ liệu nào được phép tái tạo** và **điều gì xảy ra nếu Redis tạm thời không hoạt động**. Đây là ba câu hỏi giúp Redis được dùng đúng vai trò: làm tốt những tác vụ truy cập nhanh theo khóa, đồng thời nhường phần giao dịch, lưu trữ, tìm kiếm hoặc phân tích chuyên sâu cho hệ thống phù hợp.
