# Phân biệt cơ sở dữ liệu, bộ nhớ đệm và môi giới thông điệp

## 1. Một Redis, ba vai trò rất khác nhau

Redis là hệ thống dữ liệu khóa–giá trị có thể lưu và xử lý các kiểu dữ liệu như **String, Hash, Set, Sorted Set, List và Streams**. Nhờ thao tác nhanh, có TTL, cơ chế lưu bền, replication và các lệnh phục vụ truyền thông điệp, Redis thường xuất hiện trong kiến trúc dưới ba vai trò:

1. **Cơ sở dữ liệu (database):** nơi hệ thống lưu và truy vấn trạng thái mà ứng dụng cần sử dụng lâu dài hoặc trong một khoảng thời gian xác định.
2. **Bộ nhớ đệm (cache):** nơi giữ bản sao của dữ liệu có nguồn gốc ở nơi khác để giảm độ trễ và tải đọc.
3. **Môi giới thông điệp (message broker):** nơi producer gửi thông điệp để một hay nhiều consumer nhận và xử lý, giúp các thành phần trao đổi bất đồng bộ.

Điểm mấu chốt: **tên sản phẩm không quyết định vai trò; cách ứng dụng sử dụng dữ liệu và các bảo đảm mà nghiệp vụ yêu cầu mới quyết định vai trò**. Một Redis instance có thể phục vụ cả ba mục đích, nhưng mỗi mục đích cần thiết kế, cấu hình và cách xử lý lỗi riêng.

Ví dụ trong ứng dụng thương mại điện tử:

- Thông tin đơn hàng được lưu trong PostgreSQL như dữ liệu có thẩm quyền (*source of truth*).
- Mô tả sản phẩm thường được đọc từ Redis cache để giảm truy vấn PostgreSQL.
- Redis Streams chuyển sự kiện `OrderCreated` từ dịch vụ đơn hàng sang dịch vụ gửi thông báo.
- Nếu Redis là nơi duy nhất lưu trạng thái phiên đăng nhập có TTL, đối với trạng thái phiên đó Redis đang đóng vai trò kho dữ liệu chính.

Bài học này tập trung vào **phân biệt ba vai trò**, nhận diện các ranh giới dữ liệu và chọn đúng cơ chế Redis. Các chủ đề chuyên sâu như mô hình khóa, bảo mật, giao dịch, clustering, persistence, Java client và tối ưu hiệu năng sẽ liên hệ ở mức cần thiết để giải thích quyết định kiến trúc.

## 2. Vai trò thứ nhất: cơ sở dữ liệu

**Cơ sở dữ liệu** là hệ thống lưu trữ và truy xuất trạng thái ứng dụng. Ứng dụng tạo, đọc, cập nhật và xóa dữ liệu thông qua API hoặc truy vấn. Khi dữ liệu có vai trò lâu dài, hệ thống còn phải quan tâm đến khả năng khôi phục sau lỗi và bảo đảm nhất quán giữa các thay đổi.

Điểm phân biệt quan trọng là **quyền sở hữu dữ liệu**:

- Dữ liệu nào là bản gốc được các nghiệp vụ tin cậy?
- Nếu hệ thống lưu trữ gặp sự cố, dữ liệu đó có được phục hồi đầy đủ hay tạo lại từ nguồn khác?
- Khi hai thành phần báo những giá trị khác nhau, hệ thống nào có quyền quyết định giá trị đúng?

Một hệ quản trị quan hệ như PostgreSQL thường được chọn cho đơn hàng, thanh toán hoặc sổ cái khi cần quan hệ, ràng buộc, giao dịch đa bảng và truy vấn phức tạp. Redis cũng **có thể** làm cơ sở dữ liệu chính cho những trạng thái phù hợp với mô hình khóa–giá trị và yêu cầu khôi phục chấp nhận được, chẳng hạn trạng thái phiên, bộ đếm, bảng xếp hạng, trạng thái tính năng thời gian thực hoặc dữ liệu Hash/Sorted Set được ứng dụng sở hữu trực tiếp.

### Redis lưu dữ liệu như cơ sở dữ liệu ra sao?

Redis giữ tập dữ liệu làm việc chủ yếu trong RAM, hỗ trợ các lệnh thao tác theo kiểu:

~~~redis
HSET profile:user:42 name "An" language "vi"
HGETALL profile:user:42

ZADD ranking:weekly 125 user:42
ZINCRBY ranking:weekly 5 user:42
ZREVRANGE ranking:weekly 0 9 WITHSCORES
~~~

Ví dụ trên xem Redis là nơi ứng dụng truy vấn và cập nhật hồ sơ hoặc thứ hạng. Nếu không có nguồn dữ liệu khác để tái tạo hồ sơ, Redis đang giữ **dữ liệu có thẩm quyền** đối với phần đó.

Redis có cơ chế lưu bền như **RDB snapshots** và **AOF (Append Only File)**, cùng replication, Sentinel hoặc Cluster tùy mô hình triển khai. Tuy nhiên:

- Có bật persistence không, ghi xuống đĩa với tần suất nào và xử lý phục hồi thế nào là **lựa chọn cấu hình**, không tự động được bảo đảm chỉ vì dùng Redis.
- Sao chép tới replica thường mang tính **bất đồng bộ**. Mất primary hoặc failover có thể dẫn tới mất một phần ghi mới dù lệnh từng được xác nhận.
- Redis không tự cung cấp mọi ràng buộc quan hệ, truy vấn SQL và giao dịch phân tán mà ứng dụng nghiệp vụ có thể cần.
- Redis thao tác nhiều khóa cần quan tâm atomicity, `MULTI/EXEC`, Lua và giới hạn của Redis Cluster; một chuỗi lệnh từ client không mặc nhiên là giao dịch.

Vì vậy, câu hỏi “Redis có phải database không?” có đáp án **có, Redis là một hệ thống dữ liệu và có thể được dùng như database**. Câu hỏi hữu ích hơn là: “Dữ liệu này có thích hợp để Redis là nguồn dữ liệu chính, với giới hạn nhất quán và độ bền của cấu hình hiện tại không?”

## 3. Vai trò thứ hai: bộ nhớ đệm

**Bộ nhớ đệm** lưu bản sao của dữ liệu hoặc kết quả tính toán mà có thể lấy lại/tính lại từ nguồn có thẩm quyền. Mục tiêu chính là:

- Giảm thời gian trả lời cho các yêu cầu đọc lặp lại.
- Giảm tải cơ sở dữ liệu, dịch vụ bên ngoài hoặc các phép tính đắt đỏ.
- Bảo vệ hệ thống gốc trước lưu lượng đọc tăng cao, khi thiết kế cache phù hợp.

Ví dụ, thông tin sản phẩm gốc nằm trong PostgreSQL; Redis chỉ giữ bản JSON đã tải gần đây:

~~~redis
SET cache:product:42 "{\"name\":\"Bút bi\",\"price\":15000}" EX 300
GET cache:product:42
TTL cache:product:42
~~~

`EX 300` đặt thời gian sống (TTL) 300 giây cùng thao tác ghi. Hết TTL, giá trị cache không còn được xem là khả dụng; một yêu cầu sau đó sẽ cần tải từ nguồn gốc hoặc áp dụng chính sách dự phòng. Redis có thể xóa khóa đã hết hạn theo cơ chế thụ động hoặc chủ động; không nên hiểu TTL là lời hứa rằng sự kiện xóa xảy ra chính xác tại từng mili giây.

### Cache hit và cache miss

~~~text
Client -> Application -> Redis cache
                            |
                    +-------+-------+
                    |               |
                  Có dữ liệu      Không có dữ liệu
                    |               |
                  Trả về        Đọc database gốc
                                    |
                             Ghi lại cache + TTL
                                    |
                                  Trả về
~~~

**Cache hit**: Redis trả được bản sao còn hợp lệ. **Cache miss**: Redis không có dữ liệu; ứng dụng cần lấy từ nơi khác. Redis cache có thể bị restart, eviction do áp lực bộ nhớ hoặc chủ động xóa toàn bộ mà ứng dụng vẫn phải có cách truy cập nguồn gốc để tiếp tục phục vụ nghiệp vụ thiết yếu.

Không nên đánh đồng “có TTL” với “là cache”. Một bản ghi phiên tồn tại 30 phút và không được lưu ở nơi nào khác vẫn có thể là **dữ liệu chính**, dù nó tự hết hạn. Ngược lại, một khóa cache không có TTL vẫn là cache nếu dữ liệu đó là bản sao tái tạo được, dù thiết kế như vậy cần cơ chế làm mới/xóa rõ ràng.

## 4. Vai trò thứ ba: môi giới thông điệp

**Môi giới thông điệp** là thành phần trung gian tiếp nhận và phân phối thông điệp giữa các bên. Producer không nhất thiết phải gọi trực tiếp consumer và chờ consumer hoàn tất công việc.

~~~text
Producer --publish--> Message broker --deliver--> Consumer
                                             \
                                              --> Consumer khác (tùy mô hình)
~~~

Ví dụ: sau khi tạo đơn hàng, dịch vụ đơn hàng phát sự kiện `OrderCreated`. Dịch vụ email, thống kê và kho hàng có thể xử lý sự kiện theo cách phù hợp mà không cần chạy tất cả công việc trong HTTP request ban đầu.

Đối với message broker, các câu hỏi quan trọng khác hẳn cache:

- Consumer **đang offline** có nhận được thông điệp sau khi quay lại không?
- Thông điệp được gửi tới **tất cả subscriber** hay phân chia cho các worker cùng nhóm?
- Khi consumer xử lý xong nhưng chết trước khi xác nhận, hệ thống có **giao lại** không?
- Nếu một thông điệp được xử lý hai lần, nghiệp vụ có chịu được không?
- Thông điệp được giữ bao lâu, khi nào bị trim/xóa và điều gì xảy ra nếu vượt quá dung lượng?

Redis cung cấp nhiều cơ chế có ngữ nghĩa khác nhau:

| Cơ chế | Cách nhận | Khi consumer offline | Xác nhận xử lý / khôi phục |
|---|---|---|---|
| **Pub/Sub** | Đăng ký channel, nhận thông điệp đang được phát | Thông điệp phát lúc offline bị bỏ lỡ | Không có ack hay replay tích hợp |
| **Streams** | Đọc entry theo ID; consumer group phân công entry cho consumer trong nhóm | Entry có thể còn trong stream nếu chưa bị xóa/trim và dữ liệu còn được giữ | Có pending list, `XACK` và cơ chế nhận lại pending |
| **Lists** | Thêm bằng `LPUSH`/`RPUSH`, lấy bằng các lệnh phù hợp | Phần tử còn nếu chưa bị lấy/xóa và dữ liệu còn được giữ | Tùy giao thức tự xây; lấy và xóa ngay có rủi ro mất việc khi worker crash |

Như vậy, nói “Redis hỗ trợ message broker” là đúng về khả năng sử dụng; nhưng **Pub/Sub, Streams và Lists không có cùng bảo đảm giao nhận**.

## 5. Bảng phân biệt nhanh

| Góc nhìn | Database | Cache | Message broker |
|---|---|---|---|
| **Mục tiêu chính** | Giữ và truy vấn trạng thái nghiệp vụ | Tăng tốc truy xuất dữ liệu hoặc kết quả tính toán | Truyền công việc/sự kiện giữa các thành phần |
| **Dữ liệu lưu** | Bản ghi hoặc trạng thái ứng dụng | Bản sao/giá trị tái tạo được | Thông điệp hoặc chuỗi sự kiện |
| **Nguồn có thẩm quyền** | Thường là chính kho dữ liệu ấy đối với dữ liệu nó sở hữu | Thường nằm ở database/dịch vụ khác | Producer sở hữu sự kiện; broker giữ thông điệp để phân phối |
| **Mất dữ liệu** | Có thể làm mất trạng thái nghiệp vụ | Thường chấp nhận được nếu tải/tính lại được | Có thể khiến tác vụ bị bỏ qua, tùy hợp đồng giao nhận |
| **Vòng đời** | Theo vòng đời của bản ghi và chính sách lưu trữ | Theo TTL, invalidation, eviction, chính sách refresh | Theo thời điểm publish, ack, retention/trim và consumer |
| **Đường truy cập** | Đọc/ghi/truy vấn khóa hoặc dữ liệu | Tra khóa trước, miss thì fallback | Publish rồi subscribe/read/ack |
| **Độ đúng cần chú ý** | Nhất quán, ràng buộc, khôi phục | Tính mới, đồng bộ với nguồn gốc | Delivery, retry, ordering, idempotency |
| **Chỉ số hữu ích** | Latency, lỗi ghi, dung lượng, khôi phục | Hit ratio, miss rate, evictions, độ mới dữ liệu | Backlog, pending, trễ xử lý, retry, lỗi consumer |
| **Redis thường dùng** | String, Hash, Set, Sorted Set, Streams; RDB/AOF | `GET`/`SET`, TTL, eviction, cấu trúc dữ liệu phù hợp | `PUBLISH`/`SUBSCRIBE`, `XADD`/`XREADGROUP`, Lists |

Một giá trị trong Redis **không tự cho biết vai trò của nó**. Muốn phân loại, hãy xem trách nhiệm của hệ thống khi giá trị biến mất, lỗi thời hoặc chưa được consumer xử lý.

## 6. Cùng một dữ liệu nghiệp vụ trong ba đường đi

Giả sử hệ thống bán hàng có dữ liệu sản phẩm và đơn hàng.

~~~mermaid
flowchart LR
    U[Người dùng] --> API[Ứng dụng bán hàng]
    API -->|1. Đọc thông tin sản phẩm| C[(Redis cache)]
    C -->|Cache miss| DB[(Database gốc)]
    DB -->|Bản ghi sản phẩm| API
    API -->|2. Tạo đơn hàng| DB
    DB -->|3. Ghi đã commit| RELAY[Outbox / Publisher]
    RELAY -->|4. Publish OrderCreated| S[(Redis Streams)]
    S -->|5. Consume / Ack| W[Worker gửi thông báo]
~~~

Trong sơ đồ này:

1. **Database** quyết định thông tin sản phẩm, tồn kho và trạng thái đơn hàng có thẩm quyền.
2. **Redis cache** giữ bản sao thông tin sản phẩm để đường đọc nhanh hơn.
3. **Redis Streams** chuyển thông điệp giữa publisher và worker. Stream có thể lưu một bản sự kiện, nhưng điều đó không biến stream thành nguồn dữ liệu có thẩm quyền của toàn bộ đơn hàng.

Ba vai trò có thể chạy trên một Redis deployment hoặc tách thành các deployment để cách ly bộ nhớ, chính sách persistence và nguy cơ lỗi. Việc dùng chung là quyết định vận hành; **ranh giới dữ liệu vẫn phải được giữ rõ trong thiết kế ứng dụng**.

## 7. Thiết kế Redis cache: Cache-aside

Một chiến lược phổ biến là **cache-aside**: ứng dụng tự kiểm tra cache trước, tự tải nguồn gốc khi miss và tự cập nhật/invalidate cache sau khi ghi.

### Luồng đọc

~~~text
getProduct(productId):
    key = "cache:product:" + productId
    cached = redis.GET(key)
    if cached exists:
        return deserialize(cached)

    product = database.findProduct(productId)
    if product exists:
        redis.SET(key, serialize(product), EX=300)
    return product
~~~

Đây là **pseudocode**, không phải API Java/Redis CLI hoàn chỉnh. Nếu sản phẩm không tồn tại, có thể dùng cơ chế negative caching với TTL rất ngắn và giá trị phân biệt, nhưng cần tránh nhầm “không có sản phẩm” với lỗi tải dữ liệu.

### Luồng ghi

~~~text
updateProduct(product):
    database.updateProduct(product)  # commit dữ liệu gốc thành công
    redis.DEL("cache:product:" + product.id)
~~~

Thông thường, cập nhật database rồi **xóa bản cache cũ** để lần đọc sau lấy dữ liệu mới. Tuy nhiên, cache-aside không tự cho tính nhất quán mạnh:

- Một request có thể đọc cache cũ ngay trước khi bị xóa.
- Có race: request A miss rồi đọc bản cũ từ database; request B cập nhật database và xóa cache; sau đó A lại ghi bản cũ vào cache. Khi ấy cache vẫn lỗi thời đến lúc TTL hết hoặc có invalidation mới.
- Nếu thao tác `DEL` thất bại sau khi database commit, cache cũ có thể tiếp tục tồn tại.

Những hệ thống yêu cầu độ mới chặt chẽ có thể dùng version dữ liệu, event invalidation, khóa phối hợp có kiểm soát, thời gian TTL ngắn hoặc bỏ qua cache trên một số đường đọc quan trọng. Cần xác định **mức độ lỗi thời chấp nhận được** trước khi chọn.

### Các vấn đề vận hành điển hình

- **Cache stampede:** nhiều request đồng thời miss một khóa nóng rồi cùng truy vấn database; có thể dùng request coalescing, mutex/lease có timeout, chủ động làm mới hoặc TTL phân tán.
- **Hot key:** một khóa được truy cập quá nhiều, gây nghẽn trên một shard; cần đánh giá phân phối tải hoặc cache nhiều tầng.
- **Eviction:** Redis cache có thể loại bỏ khóa do chính sách `maxmemory-policy`; ứng dụng phải có fallback và không dựa vào việc khóa “chắc chắn còn”.
- **Serialization:** cấu trúc JSON/schema đổi phiên bản có thể làm ứng dụng đọc sai; nên có quy ước phiên bản và xử lý lỗi deserialize.
- **Cache failure:** nếu Redis tạm thời không khả dụng, quyết định có fallback thẳng database, giới hạn lưu lượng hay trả lỗi phải dựa trên khả năng chịu tải của nguồn gốc.

Từ góc nhìn kiến trúc, cache tốt nhất khi **mất dữ liệu cache chỉ khiến hệ thống chậm hơn trong giới hạn có kiểm soát**, thay vì làm mất vĩnh viễn thông tin nghiệp vụ.

## 8. Redis làm database: chọn đúng trạng thái để sở hữu

Redis có thể là nơi giữ dữ liệu chính khi mô hình truy cập và yêu cầu độ bền phù hợp. Ví dụ ứng dụng muốn lưu **phiên đăng nhập** với thời gian hết hạn:

~~~redis
HSET session:token-abc userId "42" device "mobile" createdAt "2026-11-29T01:00:00Z"
EXPIRE session:token-abc 1800
HGETALL session:token-abc
TTL session:token-abc
~~~

Ở đây, nếu không có nơi nào khác lưu dữ liệu phiên, Redis đang là **database cho trạng thái phiên**, dù dữ liệu chỉ tồn tại 30 phút. Nếu Redis mất phiên, người dùng có thể phải đăng nhập lại; đó là **hậu quả nghiệp vụ** cần được chấp nhận rõ ràng.

Lưu ý: ví dụ dùng hai lệnh `HSET` và `EXPIRE` để dễ quan sát. Trong hệ thống có yêu cầu “khóa mới luôn phải có TTL”, cần thiết kế để đặt giá trị và TTL như một đơn vị nguyên tử (chẳng hạn một lệnh `SET ... EX` cho giá trị serialized, hoặc transaction/script thích hợp), tránh rủi ro dừng giữa hai lệnh.

Một ví dụ khác là bảng xếp hạng thời gian thực:

~~~redis
ZINCRBY leaderboard:game:season-1 10 player:42
ZREVRANGE leaderboard:game:season-1 0 9 WITHSCORES
~~~

Nếu Redis là nơi duy nhất ghi nhận điểm, phải xác định cách khôi phục dữ liệu khi restart/crash và mức mất dữ liệu chấp nhận được khi failover. Nếu điểm gốc được giữ trong database khác và Redis chỉ lưu ranking tính lại được, chính tập Sorted Set này lại đang đóng vai trò **cache hoặc materialized view**.

### Những câu hỏi phải trả lời khi chọn Redis làm dữ liệu chính

1. **Khôi phục:** cấu hình RDB/AOF ra sao, đã thử restore chưa, chấp nhận mất bao nhiêu ghi gần nhất?
2. **Consistency:** thao tác nghiệp vụ có cần ràng buộc trên nhiều khóa, nhiều hệ thống hoặc nhiều shard không?
3. **Dung lượng:** dữ liệu và overhead phù hợp ngân sách RAM chưa; chính sách eviction có khả năng xóa dữ liệu chính không?
4. **Truy vấn:** chỉ cần lookup theo khóa, thao tác cấu trúc dữ liệu, hay cần join/filter/aggregate phức tạp?
5. **Vòng đời:** dữ liệu có hết hạn hợp lệ theo nghiệp vụ không, hay phải giữ để audit?
6. **Failover:** độ trễ và khả năng mất ghi đã được ứng dụng xử lý thế nào?

Đừng tự suy rằng RDB/AOF làm Redis “an toàn tương đương” mọi database khác. Phải đánh giá và thử nghiệm chính những bảo đảm mà nghiệp vụ cần.

## 9. Redis Pub/Sub: sự kiện thời gian thực cho người đang lắng nghe

Pub/Sub thích hợp để **phát thông báo trực tiếp** tới các subscriber đang kết nối: cập nhật trạng thái trên dashboard, điều khiển refresh, tín hiệu thay đổi cấu hình hoặc sự kiện chỉ mang tính gợi ý.

Mở terminal A:

~~~redis
SUBSCRIBE notifications:online
~~~

Mở terminal B:

~~~redis
PUBLISH notifications:online "{\"event\":\"presence-changed\",\"userId\":42}"
~~~

Mỗi subscriber đang theo dõi channel có thể nhận thông điệp. Nhưng nếu terminal A chưa subscribe hoặc kết nối bị ngắt khi publish, **Pub/Sub không tự giữ lại tin để giao sau**. Redis Pub/Sub có ngữ nghĩa giao nhận **at-most-once** ở mức cơ chế: thông điệp đã phát mà subscriber không nhận được sẽ không được replay qua Pub/Sub.

Vì vậy Pub/Sub **không thích hợp làm đường truyền duy nhất** cho những sự kiện không được phép bỏ lỡ, như yêu cầu ghi nhận thanh toán hoặc yêu cầu giao hàng. Nếu cần lưu tin và biết consumer nào đã xử lý, hãy xem Redis Streams hoặc hệ thống broker chuyên dụng phù hợp.

## 10. Redis Streams: thông điệp có ID, lưu giữ và consumer group

Redis Streams là cấu trúc dữ liệu dạng chuỗi entry, mỗi entry có ID và danh sách field/value. Producer thêm một event:

~~~redis
XADD events:orders * eventType "OrderCreated" orderId "1001" userId "42"
~~~

Ký hiệu `*` để Redis tự tạo ID cho entry. Một consumer có thể đọc stream theo ID:

~~~redis
XRANGE events:orders - +
~~~

Không giống Pub/Sub, entry trong stream **được giữ lại** cho đến khi bị xóa/trim hoặc dữ liệu lưu trữ mất theo sự cố/chính sách hệ thống. Nhưng “giữ lại” không có nghĩa vô hạn và không thay thế kế hoạch persistence/backup.

### Consumer group phân chia việc xử lý

Giả sử dịch vụ email có hai worker cùng thuộc nhóm `email-workers`:

~~~redis
XGROUP CREATE events:orders email-workers 0 MKSTREAM
~~~

Chỉ chạy lệnh tạo group **một lần**; nếu group đã tồn tại sẽ có lỗi `BUSYGROUP` và ứng dụng có thể xử lý như trường hợp đã khởi tạo. ID `0` cho phép nhóm đọc lại các entry hiện có từ đầu. Nếu dùng `$`, nhóm bắt đầu ở cuối stream và chỉ nhận entry thêm sau khi group được tạo.

Worker A hoặc B gọi:

~~~redis
XREADGROUP GROUP email-workers worker-a COUNT 10 BLOCK 2000 STREAMS events:orders >
~~~

Lệnh lấy các entry mới chưa được giao cho consumer trong group. Khi một worker hoàn thành công việc:

~~~redis
XACK events:orders email-workers 1760000000000-0
~~~

ID trong ví dụ `XACK` chỉ là minh họa: **phải thay bằng ID thực mà `XREADGROUP` trả về**. `XACK` xác nhận đã xử lý với consumer group; theo cách dùng cơ bản, nó **không tự xóa entry khỏi stream**. Việc giữ/xóa entry thuộc chiến lược retention/trim.

Nếu worker nhận event rồi crash trước `XACK`, event có thể nằm trong **Pending Entries List (PEL)**. Cần theo dõi `XPENDING` và xây dựng quy trình nhận lại công việc đã bị treo, ví dụ với `XAUTOCLAIM`. Gọi `XREADGROUP ... >` liên tục chỉ lấy entry mới, không tự xử lý hết entry đang pending của worker bị chết.

### Đừng đồng nhất lưu giữ thông điệp với xử lý đúng một lần

Với Streams, thiết kế consumer group và cơ chế retry phù hợp thường hướng đến **at-least-once processing**: cùng một event có thể đến worker nhiều lần, nhất là khi worker hoàn thành tác vụ rồi chết trước `XACK`.

Ví dụ consumer gửi email rồi crash trước ack: nếu event được giao lại, email có thể bị gửi thêm một lần. Cần:

- Thiết kế xử lý **idempotent**, ví dụ ghi dấu `eventId` đã xử lý vào kho có thẩm quyền hoặc dùng idempotency key khi gọi API.
- Chỉ ack sau khi điều kiện nghiệp vụ mà ứng dụng coi là “hoàn thành” đã được bảo đảm.
- Giới hạn retry, phân loại lỗi không thể phục hồi và có đường xử lý thông điệp lỗi thay vì retry mãi.
- Quy định retention, dung lượng stream và xử lý khi entry bị trim trước lúc consumer hoàn tất.

Ngoài ra, thứ tự ID trong một stream không tự bảo đảm thứ tự **hoàn thành xử lý** khi nhiều worker chạy song song; nhiều stream/shard cũng không tạo một thứ tự toàn cục.

## 11. Redis Lists: hàng đợi đơn giản và cái bẫy mất việc

Lists có thể xây dựng work queue đơn giản:

~~~redis
LPUSH queue:email "send:order-1001"
BRPOP queue:email 5
~~~

`BRPOP` chờ tối đa 5 giây nếu List trống; khi có phần tử, lệnh lấy và **loại bỏ phần tử khỏi List**. Nếu worker nhận được rồi crash trước khi gửi email, công việc đã bị lấy ra và có thể bị mất ở cấp ứng dụng.

Muốn bảo đảm tốt hơn, cần một giao thức nhận việc có trạng thái “đang xử lý”, ack và phục hồi, hoặc sử dụng Redis Streams consumer group. Redis có các lệnh như `BLMOVE`/`LMOVE` hỗ trợ di chuyển phần tử giữa hai List để xây dựng mẫu hàng đợi an toàn hơn, nhưng **logic retry/ack vẫn do ứng dụng triển khai**.

Đừng chọn Redis Lists làm broker chỉ vì lệnh ngắn: cần hiểu rõ điều gì xảy ra khi worker gặp lỗi giữa lúc lấy tin và hoàn thành công việc.

## 12. Redis có thể đồng thời là cache và broker không?

Có, nhưng chia sẻ Redis có thể tạo **cạnh tranh tài nguyên** và **khác biệt cấu hình**:

- Cache thường cho phép TTL ngắn và eviction để nhường bộ nhớ.
- Stream giữ các thông điệp chưa xử lý cần retention phù hợp; nếu bị xóa/evict ngoài ý muốn, consumer có thể bỏ lỡ công việc.
- Database chính có thể cần persistence, backup, giới hạn ghi và quy trình khôi phục nghiêm ngặt hơn.
- Khi một shard quá nóng hoặc script chạy lâu, độ trễ tăng cho mọi vai trò cùng dùng shard đó.
- Một sự cố instance chung có thể đồng thời gây cache miss, mất trạng thái phiên và gián đoạn xử lý thông điệp.

Một cách tổ chức ở mức khóa là dùng prefix:

~~~text
cache:product:42
session:token-abc
leaderboard:game:season-1
events:orders
queue:email
~~~

Prefix giúp quan sát, quản lý và tránh nhầm lẫn, nhưng **không tạo cách ly RAM, CPU, persistence hay quyền truy cập**. Khi yêu cầu độ tin cậy khác nhau, nên cân nhắc deployment/cluster riêng cho cache và trạng thái quan trọng hoặc dòng sự kiện; cần đánh giá chi phí vận hành và đặc tính tải thực tế.

Trong Redis Cluster, các khóa phân bố theo hash slot; nhiều lệnh thao tác đa khóa có yêu cầu cùng slot. Không nên xây dựng giao dịch nguyên tử trải trên nhiều shard chỉ dựa vào việc các khóa đều thuộc cùng “Redis Cluster”.

## 13. Cẩn trọng khi nối database với broker: vấn đề dual-write

Một lỗi kiến trúc phổ biến là cập nhật database rồi publish sự kiện trong hai lời gọi độc lập:

~~~text
1. database.INSERT(order) -> COMMIT thành công
2. redis.XADD(events:orders, OrderCreated)
~~~

Nếu ứng dụng crash **sau bước 1 và trước bước 2**, đơn hàng đã được lưu nhưng consumer không bao giờ thấy sự kiện. Đổi thứ tự cũng không sửa triệt để: nếu publish thành công rồi transaction database rollback, consumer có thể xử lý một đơn hàng không tồn tại.

Một cách phổ biến để giảm khoảng trống này là **transactional outbox**:

~~~text
Trong một transaction của database:
    INSERT order
    INSERT outbox_event(eventId, OrderCreated, payload)
    COMMIT

Outbox publisher:
    đọc các outbox_event chưa phát
    XADD events:orders ...
    đánh dấu đã phát trong database

Consumer:
    XREADGROUP ...
    xử lý với eventId/idempotency
    XACK ...
~~~

Outbox giúp bản ghi nghiệp vụ và ý định phát sự kiện **được commit cùng nhau trong database**. Publisher có thể thử lại nếu tạm thời không kết nối Redis. Tuy vậy, vẫn có tình huống `XADD` thành công nhưng publisher crash trước khi đánh dấu đã phát, khiến sự kiện được phát lại. Do đó event ID và **idempotency phía consumer** vẫn quan trọng.

Outbox không biến Redis Streams và database thành một transaction phân tán; nó là thiết kế nhất quán giữa hai hệ thống thông qua trạng thái lưu bền và retry.

## 14. Khi nào chọn Redis, khi nào chọn công cụ khác?

Không có một công cụ luôn tốt nhất. Hãy xem **kiểu dữ liệu, vòng đời, tải, bảo đảm cần thiết và khả năng vận hành**.

| Nhu cầu | Lựa chọn thường phù hợp | Vì sao / điều cần kiểm tra |
|---|---|---|
| Đơn hàng, thanh toán, dữ liệu có quan hệ và quy tắc chặt chẽ | Database giao dịch như PostgreSQL | Cần giao dịch, ràng buộc, truy vấn, audit và khôi phục phù hợp |
| Thông tin sản phẩm hay đọc, có nguồn gốc trong database | Redis cache | Đọc nhanh, có thể tái tạo; cần TTL và invalidation |
| Bộ đếm, ranking thời gian thực, truy cập theo khóa/cấu trúc dữ liệu | Redis có thể làm database hoặc cache | Quyết định theo việc điểm/bộ đếm có nguồn gốc khác không và yêu cầu phục hồi |
| Phiên người dùng có TTL | Redis làm kho trạng thái phiên | TTL và lookup nhanh; phải chấp nhận hoặc giảm thiểu hậu quả mất phiên |
| Tín hiệu “hãy refresh màn hình” cho người đang online | Redis Pub/Sub | Phát trực tiếp; không cần replay khi offline |
| Sự kiện phải được worker nhận, có ack/retry | Redis Streams hoặc broker chuyên dụng | Cần xử lý pending, retention, idempotency và phục hồi |
| Work queue đơn giản, chấp nhận giao thức do ứng dụng quản lý | Redis Lists | Dễ xây dựng nhưng cần thiết kế ack/retry nếu không được mất việc |
| Lưu lượng sự kiện rất lớn, replay dài hạn, nhiều consumer và retention phức tạp | Cân nhắc hệ thống log/broker chuyên dụng như Kafka | Đánh giá throughput, partition, retention, vận hành và semantics theo yêu cầu cụ thể |
| Định tuyến thông điệp phức tạp, queue/ack theo giao thức broker chuyên biệt | Cân nhắc RabbitMQ hoặc công cụ phù hợp | Đánh giá routing, retry, dead-letter và tính năng broker cần thiết |

Lưu ý: “cân nhắc” không có nghĩa Redis không giải quyết được. Mỗi lựa chọn có trade-off; phải kiểm chứng với workload và failure mode thực tế.

### Bộ câu hỏi ra quyết định

1. **Nếu xóa toàn bộ dữ liệu Redis, điều gì xảy ra?** Chỉ chậm đi → có thể là cache; mất trạng thái không thể tái tạo → database; mất thông điệp chờ xử lý → broker cần retention/bảo đảm giao nhận.
2. **Ai tạo ra giá trị đúng?** Nếu database khác giữ bản gốc, Redis thường là cache hoặc projection; nếu Redis là nơi duy nhất ghi nhận giá trị, đó có thể là database.
3. **Có người nhận bất đồng bộ không?** Nếu có producer/consumer và yêu cầu giao nhận, đang nói về message broker.
4. **Thông điệp có được phép mất khi người nhận offline không?** Có thể mất → Pub/Sub có thể phù hợp; không thể bỏ lỡ → cần cơ chế lưu giữ, ack, retry và khôi phục.
5. **Ứng dụng cần mức độ bảo đảm nào khi crash/failover?** Từ đó chọn persistence, replica, retention và cách phát hiện/khôi phục lỗi.

## 15. Thực hành: tự phân biệt ba vai trò

Các ví dụ dưới đây dùng `redis-cli` trên môi trường thử nghiệm; tên khóa `lab:` tránh trùng với dữ liệu ứng dụng.

### Bài A — Cache có thể tái tạo

~~~redis
SET lab:cache:product:42 "{\"name\":\"Bút bi\"}" EX 60
GET lab:cache:product:42
TTL lab:cache:product:42
DEL lab:cache:product:42
GET lab:cache:product:42
~~~

**Câu hỏi:** Sau `DEL`, sản phẩm thật có bị mất khỏi hệ thống không?

**Gợi ý:** Nếu bản gốc nằm trong database khác thì không; request sau có thể tải lại sản phẩm và ghi cache. Nếu không có bản gốc thì giá trị đã mất và cách phân loại “cache” trước đó là sai.

### Bài B — Dữ liệu chính trong Redis

~~~redis
HSET lab:profile:user:42 name "An" level "3"
HGETALL lab:profile:user:42
HINCRBY lab:profile:user:42 level 1
HGET lab:profile:user:42 level
~~~

**Câu hỏi:** Nếu Redis là nơi duy nhất lưu `level`, vì sao chính sách eviction và backup quan trọng?

**Đáp án:** Mất khóa là mất trạng thái gốc; không thể phục hồi bằng cache miss. Phải xác định độ bền, cách khôi phục và giới hạn tài nguyên.

### Bài C — Pub/Sub bỏ lỡ khi offline

Terminal A:

~~~redis
SUBSCRIBE lab:news
~~~

Terminal B:

~~~redis
PUBLISH lab:news "update-1"
~~~

Ngắt subscriber ở terminal A, publish `update-2` từ B, rồi subscribe lại. **Quan sát:** A không tự nhận lại `update-2` từ lịch sử Pub/Sub. Đây là khác biệt với cơ chế lưu giữ sự kiện.

### Bài D — Stream giữ entry sau khi đọc

~~~redis
XADD lab:events * type "OrderCreated" orderId "1001"
XRANGE lab:events - +
XRANGE lab:events - +
~~~

Hai lần `XRANGE` đều có thể đọc cùng entry, vì đọc stream **không tự xóa entry**. Thử tạo một consumer group và quan sát ack:

~~~redis
XGROUP CREATE lab:events lab-workers 0
XREADGROUP GROUP lab-workers worker-1 STREAMS lab:events >
XPENDING lab:events lab-workers
~~~

Lấy ID thực của entry từ `XREADGROUP`, sau đó:

~~~redis
XACK lab:events lab-workers <ID-thuc-te>
XPENDING lab:events lab-workers
XRANGE lab:events - +
~~~

Thay `<ID-thuc-te>` bằng ID Redis trả về trước khi chạy. Sau `XACK`, pending giảm nhưng entry vẫn còn khi gọi `XRANGE`. Cần retention/trim riêng để dọn stream.

## 16. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| “Redis chạy trong RAM nên chỉ là cache.” | Redis là hệ thống dữ liệu, có persistence và cấu trúc dữ liệu phong phú; cũng có thể đóng vai trò database chính. |
| “Dữ liệu có TTL chắc chắn là cache.” | TTL chỉ là chính sách hết hạn. Một phiên đăng nhập chỉ lưu trong Redis có thể là dữ liệu chính theo vòng đời phiên. |
| “Dùng Redis cache thì không cần database gốc.” | Nếu không có nguồn khác để tái tạo dữ liệu, Redis đang nắm bản gốc và cần bảo đảm tương ứng. |
| “Pub/Sub tương đương queue có replay.” | Pub/Sub không lưu lại thông điệp cho người không có mặt và không có ack/retry tích hợp. |
| “Redis Streams bảo đảm exactly-once.” | Consumer group có ack/pending; nghiệp vụ phải thiết kế idempotency và phục hồi khi nhận trùng. |
| “`XACK` xóa thông điệp khỏi Stream.” | `XACK` xác nhận xử lý trong consumer group, thường không xóa entry khỏi stream. |
| “Có RDB/AOF thì Redis không thể mất ghi.” | Mức bền vững phụ thuộc cấu hình, crash window và failover; cần kiểm thử phục hồi. |
| “Có một Redis Cluster nên mọi thao tác đa khóa đều nguyên tử.” | Multi-key operations có ràng buộc slot; không có transaction nguyên tử xuyên các shard tùy ý. |
| “Ghi database và publish vào stream là một giao dịch.” | Hai thao tác tách biệt có khoảng trống lỗi; dùng outbox/retry/idempotency khi cần. |

## 17. Tổng kết kiến thức cần nắm

Hãy đặt đúng câu hỏi khi thiết kế một khóa hoặc stream trong Redis:

- **Database:** “Đây có phải dữ liệu có thẩm quyền không, và mất nó thì khôi phục thế nào?”
- **Cache:** “Dữ liệu gốc ở đâu, khi nào cache hết hạn và làm sao tránh dữ liệu cũ?”
- **Message broker:** “Thông điệp gửi cho ai, người nhận offline thì sao, ack/retry/retention và idempotency hoạt động thế nào?”

Ba vai trò có thể cùng xuất hiện trong một kiến trúc Redis, nhưng không chia sẻ cùng một hợp đồng về độ bền, vòng đời và giao nhận. Phân biệt đúng chúng giúp thiết kế khóa và TTL phù hợp, chọn cấu trúc String/Hash/Set/Sorted Set/Streams có chủ đích, xác định nhu cầu persistence/replication/clustering, đồng thời xây dựng cache và đường xử lý sự kiện an toàn khi ứng dụng Java có nhiều instance hoạt động đồng thời.
