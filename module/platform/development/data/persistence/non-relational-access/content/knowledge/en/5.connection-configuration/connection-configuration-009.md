# Kiểm tra sẵn sàng, kết nối lại và phục hồi sau gián đoạn

Một ứng dụng Java kết nối được MongoDB, Redis, Cassandra hoặc Neo4j khi khởi động **chưa có nghĩa** ứng dụng luôn có thể phục vụ yêu cầu. Mạng có thể đứt trong vài giây, nút đang phục vụ có thể đổi vai trò, kết nối trong pool có thể hết hiệu lực, thông tin xác thực có thể thay đổi, hoặc lệnh ghi đã thực thi nhưng phản hồi bị mất. Nếu chỉ kiểm tra kết nối một lần rồi tiếp tục dùng mãi, hệ thống dễ trả lỗi liên tiếp, xử lý trùng thao tác hoặc mất khả năng phục hồi sau sự cố ngắn.

Trong chương **Kết nối và cấu hình** của module `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS`, bài này xây dựng một cách tiếp cận thực tế cho dịch vụ Java truy cập document, key-value, wide-column và graph database: phân biệt **sẵn sàng** với **còn sống**, chọn cơ chế **kết nối lại**, và khôi phục **đúng trạng thái nghiệp vụ** sau gián đoạn. Các kỹ thuật được minh họa qua MongoDB, Redis, Cassandra và Neo4j, kèm lưu ý về pool, timeout, nhất quán, giao dịch, chỉ mục, mở rộng và xử lý lỗi.

## 1. Ba câu hỏi phải tách riêng

| Câu hỏi | Khái niệm | Ý nghĩa đối với dịch vụ Java |
| --- | --- | --- |
| Tiến trình vẫn hoạt động và có khả năng tự xử lý không? | **Liveness** | Xác định có nên khởi động lại tiến trình vì bản thân tiến trình bị kẹt hoặc lỗi không phục hồi được. |
| Ứng dụng hiện có đủ điều kiện nhận **yêu cầu mới** không? | **Readiness** | Quyết định có nên đưa instance vào tập phục vụ lưu lượng; dựa trên các phụ thuộc **thiết yếu** và trạng thái nội bộ. |
| Ứng dụng đã qua giai đoạn khởi động dài để bắt đầu kiểm tra liveness/readiness thông thường chưa? | **Startup** | Cho phép cấu hình và kết nối ban đầu hoàn tất mà không gây khởi động lại quá sớm. |

Ví dụ dịch vụ học tập phải đọc tiến độ từ MongoDB để trả lời `GET /progress`. Nếu MongoDB hoàn toàn không khả dụng, **readiness** của API đó có thể thất bại. Tuy nhiên tiến trình Java vẫn đang chạy và có khả năng tự kết nối lại; biến lỗi MongoDB thành **liveness failure** sẽ khiến hệ điều phối khởi động lại liên tục mà không sửa được sự cố mạng.

Ngược lại, nếu Redis chỉ là cache và dịch vụ vẫn truy vấn nguồn dữ liệu chính được, mất Redis thường là tình trạng **degraded** thay vì bắt toàn bộ ứng dụng dừng nhận request. Nếu một API lấy gợi ý từ Neo4j là tùy chọn, có thể trả kết quả rỗng hoặc trạng thái “tạm chưa có gợi ý” theo hợp đồng sản phẩm, trong khi chức năng đăng nhập và học bài vẫn phục vụ bình thường.

### 1.1. Định nghĩa rõ dependency nào là thiết yếu

| Phụ thuộc | Vai trò ví dụ | Khi gián đoạn |
| --- | --- | --- |
| MongoDB lưu tiến độ đã xác nhận | **Nguồn dữ liệu chuẩn** cho luồng hoàn thành bài | Nếu không thể đáp ứng tính đúng đắn nghiệp vụ, không nhận yêu cầu ghi tương ứng hoặc trả lỗi có thể phục hồi. |
| Redis cache hồ sơ | Tăng tốc đọc; dữ liệu có thể lấy lại từ nguồn chuẩn | Cache miss/fallback và giới hạn tải dồn lên nguồn chuẩn. |
| Cassandra lưu nhật ký hoạt động | Luồng ghi/đọc theo partition và thời gian | Đánh giá liệu ghi hoạt động có bắt buộc trước khi trả thành công; nếu dùng hàng đợi bền vững, có thể tạm trì hoãn. |
| Neo4j phục vụ gợi ý kết nối | Truy vấn đồ thị tách biệt | Có thể giảm cấp tính năng gợi ý, nhưng không tự động sử dụng dữ liệu gợi ý cũ để kiểm tra quyền. |

**Readiness không phải một giá trị cố định cho mọi dịch vụ**. Một tiến trình chứa nhiều API có thể có chính sách sẵn sàng theo khả năng bắt buộc phải đáp ứng; nếu hệ điều phối chỉ hỗ trợ một readiness endpoint cho toàn bộ tiến trình, cần xác định ranh giới triển khai và chính sách giảm cấp thống nhất.

## 2. Kiểm tra sẵn sàng cần kiểm tra điều gì?

Một phép kiểm tra tốt phải **đủ nhẹ, có timeout rõ ràng, không tạo side effect** và kiểm tra gần với khả năng mà ứng dụng cần. Nó cũng phải phân biệt tín hiệu được kiểm tra với những gì **chưa được chứng minh**.

| Cấp độ | Ví dụ | Chứng minh được | Chưa chứng minh được |
| --- | --- | --- | --- |
| Đối tượng client tồn tại | `client != null` hoặc `connection.isOpen()` | Đối tượng phía Java đã tạo hoặc chưa bị đóng | Máy chủ thật sự nhận lệnh, đường mạng còn sống |
| Network/driver probe | Lệnh `ping`, câu truy vấn đọc nhẹ, `verifyConnectivity()` | Ít nhất một đường kết nối phù hợp đã xử lý probe ở thời điểm đó | Mọi shard/replica đều sẵn sàng, mọi lệnh ghi đều thành công |
| Probe theo nghiệp vụ | Đọc một record mẫu hoặc truy vấn nhỏ bằng quyền đang dùng | Đường truy cập cụ thể đang hoạt động | Không có tranh chấp, đủ tải hoặc bảo đảm nhất quán cho mọi yêu cầu |
| Kiểm tra tổng hợp | Các phụ thuộc quan trọng + trạng thái quá tải của tiến trình | Instance có thể nhận nhóm yêu cầu được định nghĩa | Không có sự cố xảy ra ngay sau probe |

Không nên chạy một giao dịch ghi thật để phục vụ health endpoint mỗi vài giây: phép thử có thể để lại dữ liệu, làm tăng tải, phát sinh sự kiện hoặc cần dọn dẹp khi thất bại giữa chừng. Với yêu cầu xác nhận **khả năng ghi**, cần một chiến lược kiểm tra ít tốn kém và được kiểm soát riêng (ví dụ synthetic test có khóa cố định trong môi trường thích hợp), thay vì khẳng định rằng `ping` bảo đảm thao tác ghi.

### 2.1. Ví dụ probe bằng các Java driver

Các đoạn sau giả định client và kết nối đã được khởi tạo bằng cấu hình có xác thực, TLS, timeout và tài nguyên được quản lý ở nơi khác. Chúng minh họa **lệnh probe**, không phải một health endpoint hoàn chỉnh:

```java
// MongoDB Java Sync Driver: lệnh nhẹ qua driver/topology đã chọn.
MongoDatabase mongoDatabase = mongoClient.getDatabase("learning");
mongoDatabase.runCommand(new org.bson.Document("ping", 1));

// Redis Lettuce: kiểm tra khả năng nhận lệnh qua kết nối hiện tại.
String pong = redisConnection.sync().ping();
boolean redisResponded = "PONG".equals(pong);

// Apache Cassandra Java Driver 4.x: truy vấn nhỏ trên system.local.
Row row = cqlSession.execute(
    SimpleStatement.newInstance("SELECT release_version FROM system.local")
).one();
boolean cassandraResponded = row != null;

// Neo4j Java Driver: xác minh khả năng kết nối qua driver.
neo4jDriver.verifyConnectivity();
```

**Điều kiện sử dụng:** `mongoClient` là `com.mongodb.client.MongoClient`, `redisConnection` là kết nối Lettuce phù hợp, `cqlSession` là `com.datastax.oss.driver.api.core.CqlSession`, `SimpleStatement` là lớp CQL của driver 4.x và `neo4jDriver` là `org.neo4j.driver.Driver`. Các lời gọi có thể ném exception; tầng health chuyển exception thành trạng thái `DOWN` cùng thông tin an toàn, thay vì để exception làm hỏng request health.

Lưu ý từng công nghệ:

- **MongoDB:** `ping` chứng minh một đường lựa chọn server có phản hồi; nó không đảm bảo kết nối tới primary cho mọi thao tác ghi hoặc độ bền của `writeConcern` cụ thể.
- **Redis:** `isOpen()` chỉ cho biết trạng thái đối tượng/kết nối phía client; `PING` thiết thực hơn, nhưng vẫn không bảo đảm replica đã đồng bộ, dữ liệu cache còn tồn tại hoặc một thao tác nhiều khóa trong Redis Cluster chạy được.
- **Cassandra:** truy vấn `system.local` thành công chỉ chứng minh một yêu cầu đã được xử lý. Nó không bảo đảm đủ số replica để đáp ứng mức consistency mà nghiệp vụ yêu cầu. Không nên chạy truy vấn này trên mỗi HTTP request.
- **Neo4j:** `verifyConnectivity()` cho biết driver có thể kết nối tới một endpoint phù hợp tại thời điểm gọi. Nó không thay thế kiểm tra quyền truy cập hoặc kết quả một mẫu Cypher cụ thể trên database đang dùng.

Nếu dịch vụ có hàng trăm instance, probe mỗi giây trên từng instance có thể tự tạo tải đáng kể. Cần đặt khoảng kiểm tra, timeout và ngưỡng chuyển trạng thái hợp lý; hạn chế những probe nặng, sử dụng metric driver bổ trợ và tránh để probe cạnh tranh mạnh với request thật.

### 2.2. Health endpoint và cách điều phối lưu lượng

Một quy ước thường dùng trong hệ thống có orchestration là:

```text
GET /health/live   -> UP khi tiến trình vẫn khỏe và có khả năng tự hồi phục
GET /health/ready  -> UP khi instance đủ điều kiện phục vụ các luồng thiết yếu
GET /health/start  -> UP khi giai đoạn khởi động đã hoàn tất
```

Nếu dùng Spring Boot Actuator, liveness/readiness có thể được gắn với các health group; việc đưa indicator của từng cơ sở dữ liệu vào **readiness group** là quyết định cấu hình cụ thể, không nên mặc định tất cả tự được bao gồm. Một ứng dụng không chạy trong Kubernetes vẫn có thể dùng nguyên tắc phân loại này.

Khi phụ thuộc gặp sự cố ngắn, readiness có thể dao động liên tục. Hãy áp dụng khoảng thời gian kiểm tra và ngưỡng thất bại/thành công phù hợp tại nơi điều phối; không tạo vòng lặp khởi động lại chỉ vì database đang failover. Tuy nhiên, **không cố giữ readiness bằng `UP` giả** nếu request thiết yếu chắc chắn không thực hiện được.

## 3. Quản lý vòng đời client, connection pool và timeout

Driver NoSQL hiện đại thường có cơ chế quản lý kết nối, topology và retry nội bộ. Tầng ứng dụng cần **tái sử dụng đối tượng client dài hạn**, để driver quản lý kết nối và đóng tài nguyên có kiểm soát khi tiến trình dừng.

| Công nghệ | Đối tượng thường tái sử dụng | Điều cần lưu ý |
| --- | --- | --- |
| MongoDB | `MongoClient` | Có pool và giám sát topology; không tạo client mới cho mỗi request. |
| Redis với Lettuce | `RedisClient`/`RedisClusterClient` và kết nối được quản lý | Stateful connection có cách dùng đồng thời tùy loại thao tác; tránh dùng chung bừa bãi kết nối có transaction hoặc trạng thái riêng. |
| Cassandra | `CqlSession` | Driver quản lý nhiều kết nối/nút và khám phá topology; tái sử dụng session thay vì khởi tạo cho mỗi truy vấn. |
| Neo4j | `Driver` | Driver quản lý pool; tạo `Session` ngắn hạn cho tác vụ và đóng session sau khi sử dụng; không chia sẻ session giữa các thread. |

Các timeout phục vụ những mục đích khác nhau:

| Nhóm timeout / giới hạn | Khi nào có tác dụng | Khi đặt sai |
| --- | --- | --- |
| **Connect / handshake timeout** | Thiết lập TCP/TLS/xác thực ban đầu | Quá dài làm startup hoặc reconnect treo; quá ngắn gây thất bại giả khi mạng chậm. |
| **Server selection / routing timeout** | Chờ tìm server/nút phù hợp với role, topology và chính sách | Một replica sống nhưng không có writer phù hợp có thể vẫn làm ghi chờ quá lâu. |
| **Pool acquisition timeout** | Chờ lấy kết nối từ pool khi hết kết nối rảnh | Chờ vô hạn làm nghẽn luồng và lan lỗi sang API khác. |
| **Request/read/socket timeout** | Chờ lệnh được xử lý và nhận phản hồi | Quá lớn khiến request kéo dài; quá nhỏ gây nhiều timeout và retry. |
| **Operation deadline** | Giới hạn toàn bộ request, gồm nhiều nỗ lực/retry | Không có ngân sách tổng khiến các lần retry cộng dồn vượt SLA. |
| **Idle/lifetime và pool size** | Tái sử dụng, làm mới và giới hạn kết nối | Pool quá nhỏ gây chờ; quá lớn làm quá tải server hoặc tiêu tốn tài nguyên. |

Tên thuộc tính cấu hình, giá trị mặc định và ngữ nghĩa timeout **khác nhau giữa các driver và phiên bản**. Một timeout ở client không đảm bảo server đã hủy lệnh ghi đang xử lý. Luôn kiểm tra lại với phiên bản đang sử dụng và cấu hình riêng cho loại tác vụ, không dùng chung một con số tùy tiện.

### 3.1. Ví dụ ngân sách thời gian theo lớp

Giả sử một API có ngân sách tối đa **1.200 ms** (số minh họa). Ta có thể phân bổ đại khái:

```text
HTTP request budget:            1.200 ms
  |-- validation + mapping:       100 ms
  |-- DB operation (incl. retry): 900 ms
  |-- response reserve:           200 ms
```

Nếu một lần gọi datastore đã tiêu tốn 850 ms, còn lại 50 ms trong ngân sách thao tác, việc tự thêm ba lần retry 500 ms sẽ khiến API vi phạm thời gian cam kết. Ngoài timeout mỗi nỗ lực, cần **deadline tổng** và quy tắc bỏ retry khi không còn đủ thời gian.

### 3.2. Tách cấu hình khỏi mã nguồn

Phần sau là **ví dụ cấu hình nghiệp vụ tự định nghĩa**; các khóa này không phải tùy chọn driver được tự động hiểu:

```yaml
datastore-policy:
  critical-read:
    deadline-ms: 900
    max-attempts: 2
  retry:
    initial-backoff-ms: 80
    max-backoff-ms: 400
    jitter: true
  health:
    check-interval-seconds: 10
    probe-timeout-ms: 500
```

Ứng dụng cần ánh xạ cấu hình này sang thư viện thực tế, áp dụng giới hạn cho mỗi driver và kiểm tra bằng đo đạc. URI, mật khẩu, khóa truy cập và chứng chỉ nên lấy từ secret store/biến môi trường đáng tin cậy; không ghi thông tin xác thực vào Markdown, log hay URL hiển thị trên màn hình vận hành.

## 4. Phục hồi kết nối: driver và ứng dụng chịu trách nhiệm khác nhau

Sau mất kết nối, hai việc cần xử lý riêng:

1. **Khôi phục đường truyền:** cập nhật topology, tạo lại TCP/TLS connection, tìm primary/leader, làm đầy pool, xác thực lại.
2. **Khôi phục tính đúng đắn nghiệp vụ:** xác định thao tác đã ghi hay chưa, có cần retry không, tiến độ xử lý sự kiện đang ở đâu, cache và bản sao đọc có bị lệch không.

Phần lớn driver có cơ chế thử kết nối lại và quản lý endpoint. Việc tự đóng/mở toàn bộ client trên mỗi exception có thể làm tình trạng nghiêm trọng hơn: tạo bão kết nối, làm mất pool ổn định, phát sinh xác thực liên tiếp và khiến nhiều request cùng tranh nhau khởi tạo.

```mermaid
flowchart TD
    A[STARTING: khởi tạo client và topology] --> B{Probe thiết yếu thành công?}
    B -->|Có| C[READY: nhận yêu cầu]
    B -->|Không| D[NOT_READY: tiếp tục kiểm tra có giới hạn]
    C --> E{Có lỗi phụ thuộc?}
    E -->|Không| C
    E -->|Có| F[DEGRADED: giới hạn tải hoặc fallback]
    F --> G{Còn phục vụ được luồng thiết yếu?}
    G -->|Có| C
    G -->|Không| D
    D --> H[Driver reconnect / rediscover topology]
    H --> I{Probe và đường truy cập thiết yếu phục hồi?}
    I -->|Có| C
    I -->|Chưa| D
```

Đây là mô hình trạng thái logic của dịch vụ; driver có thể tiếp tục reconnect trong khi request bị từ chối, queue hoặc fallback. Không thực hiện một vòng lặp tự gọi lại không giới hạn ngay trong request HTTP. Việc readiness chuyển sang `READY` chỉ nên diễn ra khi khả năng phục vụ thiết yếu phục hồi, không chỉ vì vừa tạo được một đối tượng client mới.

### 4.1. Backoff, jitter và giới hạn retry

Khi nhiều instance mất kết nối cùng lúc, retry đồng loạt có thể **làm database vừa hồi phục lại quá tải**. Một chiến lược có giới hạn thường dùng là exponential backoff có jitter:

```text
attempt 1: gọi ngay
attempt 2: đợi ngẫu nhiên trong một khoảng nhỏ
attempt 3: tăng khoảng chờ, nhưng không vượt mức trần
stop: hết deadline, vượt số lần cho phép hoặc lỗi không thể phục hồi bằng retry
```

Giới hạn số lần thử trong **một request**, số request đồng thời đang chờ, và số retry trên toàn instance. **Circuit breaker** giúp tránh gửi liên tục vào phụ thuộc đang lỗi; **bulkhead** tách tài nguyên giữa các luồng để lỗi của gợi ý Neo4j không chiếm hết connection/thread của luồng lưu tiến độ MongoDB. Khi circuit breaker thử đóng lại, chỉ cho một lượng yêu cầu kiểm tra phù hợp, tránh dồn tải.

Lỗi do chứng chỉ TLS không hợp lệ, quyền không đủ, sai mật khẩu hoặc URI sai thường **không thể tự lành bằng retry nhanh**. Cần chẩn đoán và sửa cấu hình; có thể hỗ trợ rotation thông tin xác thực và làm mới client theo quy trình có kiểm soát.

## 5. Retry một lệnh không có nghĩa là an toàn để thực hiện lại

Khi Java nhận timeout, có ba khả năng: lệnh chưa tới server, server đã xử lý nhưng phản hồi bị mất, hoặc xử lý còn đang diễn ra. **Timeout không chứng minh thao tác ghi thất bại**. Đây là vấn đề lớn nhất khi thiết kế phục hồi sau gián đoạn.

| Loại thao tác | Ví dụ | Có thể retry mù sau timeout? | Cách làm đúng hơn |
| --- | --- | --- | --- |
| Đọc không tạo side effect | Đọc hồ sơ theo `_id` | Thường có thể, trong deadline và chính sách nhất quán | Giới hạn số lần, đo tải, đảm bảo kết quả đủ mới khi nghiệp vụ yêu cầu. |
| Ghi đặt giá trị cố định | `SET` giá trị cụ thể vào khóa cache | Chỉ khi ghi lặp không phá vỡ thứ tự hoặc giá trị mới hơn | Dùng version, TTL phù hợp và chống ghi đè dữ liệu mới. |
| Ghi tăng/giảm | Redis `INCR`, cộng điểm, trừ số dư | **Không** | Dùng operation ID và cơ chế khử trùng ở nguồn bền vững nếu kết quả phải chính xác. |
| Ghi có điều kiện | MongoDB `updateOne` theo `version`; Cassandra LWT | Có thể chặn ghi trùng, nhưng phản hồi lần thứ hai có thể là `NOT_APPLIED` sau khi lần đầu đã thành công | Đọc lại state/operation ID để kết luận kết quả nghiệp vụ. |
| Ghi tạo bằng khóa idempotency | Insert có uniqueness constraint, `IF NOT EXISTS` | An toàn hơn khi khóa ổn định và payload được kiểm tra | Lưu kết quả theo operation ID; các lần gọi lại trả cùng kết quả hoặc báo xung đột payload. |
| Transaction Neo4j managed retry | `executeWrite`/`executeRead` | Driver có thể thực thi lại callback khi gặp lỗi tạm thời | Không đặt email, HTTP call, phát sự kiện ngoài DB trong callback. |

Đặc biệt, cần phân biệt **idempotent ở mức trạng thái lưu trữ** với **idempotent ở mức phản hồi nghiệp vụ**. Ví dụ một thao tác chuyển `PENDING -> COMPLETED` bằng điều kiện `version = 5` thành công rồi mất phản hồi. Retry nhận `version != 5` không cho biết lần đầu do chính operation này thành công hay do một người khác thay đổi. Muốn trả kết quả chắc chắn, hệ thống có thể ghi `operationId` cùng trạng thái trong cùng ranh giới nguyên tử và tra cứu trạng thái đó khi cần đối soát.

### 5.1. Ví dụ MongoDB: tránh ghi đè khi khôi phục

```java
MongoCollection<Document> progress = mongoDatabase.getCollection("progress");

UpdateResult result = progress.updateOne(
    Filters.and(
        Filters.eq("_id", "u42:lesson17"),
        Filters.eq("state", "IN_PROGRESS"),
        Filters.eq("version", 5)
    ),
    Updates.combine(
        Updates.set("state", "COMPLETED"),
        Updates.set("lastOperationId", "op-99"),
        Updates.inc("version", 1)
    )
);

if (result.getMatchedCount() == 0) {
    // Điều kiện không khớp; có thể do thao tác khác hoặc do lần trước đã ghi.
    // Đọc lại trạng thái/lastOperationId để phân loại theo hợp đồng nghiệp vụ.
}
```

Ví dụ này dựa vào **thao tác ghi nguyên tử trong một tài liệu MongoDB**. `op-99` phải là ID ổn định của yêu cầu nghiệp vụ, được lưu khi cập nhật thành công, không phát sinh ID mới mỗi lần retry. Trong hệ thống có nhiều bước, cần nghĩ thêm về giá trị trả về, tính duy nhất của operation và side effect liên quan.

MongoDB Java Driver có các khả năng retryable reads/writes khi điều kiện triển khai và cấu hình cho phép; các khả năng đó không nên được diễn giải là “mọi lệnh ghi đều exactly once”. Ứng dụng vẫn cần xác định ngữ nghĩa nghiệp vụ khi nhận kết quả không chắc chắn.

### 5.2. Tách lỗi nghiệp vụ và lỗi hạ tầng

Một API ghi có điều kiện nên có những kết quả phân biệt được:

```text
APPLIED           điều kiện thỏa, đã nhận xác nhận thành công
NOT_APPLIED       server xử lý, điều kiện không còn thỏa
UNAVAILABLE       không thể phục vụ trong ngân sách hiện tại
UNKNOWN_OUTCOME   có thể đã ghi nhưng client chưa xác minh được
```

Đây là **mô hình kết quả ở tầng ứng dụng**, không phải bốn mã trả về có sẵn của mọi driver. `NOT_APPLIED` có thể được xử lý như `409 Conflict` tùy API; `UNKNOWN_OUTCOME` đòi hỏi tra cứu theo operation ID hoặc trạng thái, và có thể trả mã/lời nhắn để client kiểm tra kết quả thay vì tạo một yêu cầu mới. Không bắt một exception tổng quát rồi chuyển hết thành “chưa ghi”.

## 6. Hành vi reconnect và failover của bốn hệ quản trị

### 6.1. MongoDB: khám phá topology, lựa chọn server và độ bền ghi

Trong triển khai replica set, primary có thể đổi sau failover. MongoDB Java Driver quản lý giám sát topology và chọn server phù hợp cho mỗi thao tác. Trong thời gian chuyển vai trò, ghi có thể tạm thất bại hoặc chờ đến server selection timeout; tạo `MongoClient` mới liên tục không giúp bầu primary diễn ra nhanh hơn.

Khi thiết kế phục hồi:

- Cấu hình **server selection timeout**, **connect timeout**, pool và request timeout phù hợp với deadline nghiệp vụ.
- Chọn **write concern** và **read concern** theo yêu cầu độ bền/độ mới; lời xác nhận ở một mức không nhất thiết tương đương mức bền vững cao hơn khi failover.
- Đặt chính sách retry ở driver và ứng dụng sao cho không tạo nhiều tầng retry nối tiếp ngoài dự kiến.
- Khi phục hồi luồng sự kiện dùng **change stream**, lưu và quản lý resume token theo đúng thời điểm xử lý; token có thể không còn hợp lệ nếu khoảng oplog/history cần thiết đã hết, khi đó cần có quy trình đồng bộ lại dữ liệu.

Một `ping` thành công sau failover không đủ để khẳng định toàn bộ đường ghi hoạt động. Cần kiểm tra rằng request thật có thể chọn đúng nút, thực hiện điều kiện ghi và nhận mức xác nhận đã yêu cầu.

### 6.2. Redis: tự kết nối lại, queue lệnh và vai trò của cache

Với Lettuce, kết nối có thể tự tái lập khi đứt mạng theo cấu hình; trong lúc ngắt, các thao tác có thể lỗi hoặc bị xếp hàng tùy chế độ client. **Không xem hàng đợi lệnh là bộ đệm bền vững**: tiến trình chết hoặc kết nối đổi trạng thái có thể làm mất lệnh chưa được xác nhận. Cần giới hạn độ dài queue và thời gian chờ, tránh tích tụ lệnh cũ rồi đẩy ồ ạt sau khi Redis phục hồi.

Các điểm cần kiểm tra thêm:

- Nếu dùng **Redis Sentinel** hoặc **Redis Cluster**, client phải biết cơ chế discovery/topology tương ứng; URI trỏ cố định vào một node cũ không bảo đảm phục hồi khi primary thay đổi.
- Trong Redis Cluster, phải tính tới **hash slot**, `MOVED`/`ASK` redirect và thông tin topology được làm mới; nhiều lệnh hoặc script nhiều khóa yêu cầu đúng phạm vi slot.
- Cache có thể **mất hoặc cũ** sau reconnect, eviction, hết TTL hoặc failover. Ứng dụng cần chấp nhận cache miss và tải lại từ nguồn chuẩn với giới hạn tải.
- Redis Pub/Sub có ngữ nghĩa phát thông điệp kiểu **at-most-once**: subscriber bị ngắt có thể mất thông điệp trong khoảng đó. Nếu cần xử lý bền vững, cân nhắc Redis Streams với consumer group, checkpoint/ACK và quy trình claim pending phù hợp.

Không retry mù `INCR` hoặc lệnh không idempotent khi nhận timeout. Redis replication thường bất đồng bộ nên failover có thể có cửa sổ mất ghi gần nhất; cấu hình persistence/replication cần được đánh giá theo yêu cầu dữ liệu.

### 6.3. Cassandra: nhiều node, consistency level và kết quả ghi chưa biết

Apache Cassandra Java Driver theo dõi trạng thái node và có cơ chế reconnection/routing. Khi một node ngắt, driver có thể chọn replica/đường đi khác nếu topology và yêu cầu consistency cho phép; điều đó **không bảo đảm** mọi câu lệnh sẽ thành công khi số replica khả dụng không đủ.

Các yếu tố cấu hình quan trọng gồm:

- **Contact points** và local datacenter chính xác để driver khám phá cluster và định tuyến; việc thay đổi topology cần được driver cập nhật.
- **Consistency level** của từng thao tác: đặt quá yếu có thể vi phạm yêu cầu độ mới; đặt cao hơn số replica đang đáp ứng có thể trả `Unavailable` hoặc timeout.
- **Idempotence của câu lệnh** và chính sách retry/speculative execution. Driver phải biết hoặc được cấu hình đúng khi quyết định gửi lại thao tác. `UPDATE counter` không nên được coi như một phép gán idempotent.
- **Lightweight transaction** (`IF NOT EXISTS`, `IF column = ...`) cần bảo đảm điều kiện và serial consistency phù hợp; sau timeout, có thể phải đọc/đối soát để biết điều kiện đã được áp dụng hay chưa.
- **Partition key và phân phối tải**: reconnect không giải quyết được hot partition; một partition nhận phần lớn truy cập vẫn có thể gây timeout sau khi các node đều đã hoạt động.

Với xử lý sự kiện thời gian dài, một **paging state** của truy vấn không phải cơ chế checkpoint nghiệp vụ vĩnh viễn. Cần định nghĩa cách tiếp tục theo khóa, bucket thời gian và ID sự kiện, cùng quy tắc xử lý sự kiện trùng khi quét lại.

### 6.4. Neo4j: driver, routing và retry managed transaction

Neo4j Java Driver quản lý kết nối và có chế độ routing phù hợp với cluster. Với triển khai clustered, URI và cấu hình routing cần khớp hạ tầng; việc dùng một địa chỉ chỉ tới một node có thể ảnh hưởng khả năng chuyển hướng khi vai trò của node thay đổi. Driver có thể kiểm tra kết nối bằng `verifyConnectivity()`; khi cần phân biệt quyền sử dụng database cụ thể, các thao tác thực tế vẫn phải được kiểm tra.

Ví dụ xử lý giao dịch ghi bằng **managed transaction**:

```java
try (org.neo4j.driver.Session session = neo4jDriver.session()) {
    session.executeWrite(tx -> {
        tx.run("""
            MATCH (u:User {id: $userId}), (l:Lesson {id: $lessonId})
            MERGE (u)-[:COMPLETED]->(l)
            """,
            java.util.Map.of("userId", "u42", "lessonId", "lesson17")
        ).consume();
        return null;
    });
}
```

`executeWrite` có thể thực hiện lại callback khi gặp lỗi tạm thời thuộc loại được driver xử lý. Vì vậy callback chỉ nên chứa thao tác database phù hợp với retry; không gửi email, gọi dịch vụ thanh toán hay phát sự kiện ra ngoài trong callback. `MERGE` tạo hoặc khớp mẫu quan hệ, nhưng cần **ràng buộc duy nhất cho ID node** và xem xét cạnh tranh nếu nghiệp vụ yêu cầu bất biến toàn cục; không coi một lệnh `MERGE` đơn lẻ là bảo đảm exactly-once cho mọi side effect.

Khi nhiều phiên cần đọc tiếp dữ liệu vừa ghi trong cluster, **bookmark/causal chaining** có thể cần được truyền theo yêu cầu nhất quán của phiên đọc sau. Không mặc định rằng một phiên mới, không mang theo thông tin nhân quả, luôn quan sát ngay mọi ghi vừa được thực hiện qua một node khác.

## 7. Phục hồi luồng sự kiện và tác vụ đang dở dang

Một kết nối trở lại hoạt động **không đồng nghĩa toàn bộ công việc bị gián đoạn tự hoàn tất**. Với consumer, batch và tác vụ cập nhật nhiều kho dữ liệu, phải xác định mốc đã xử lý và cách tiếp tục.

```mermaid
sequenceDiagram
    participant P as Producer / API
    participant S as Nguồn chuẩn
    participant W as Worker
    participant D as Read model / cache
    P->>S: Ghi nghiệp vụ và sự kiện bền vững
    S-->>P: Xác nhận theo hợp đồng
    W->>S: Lấy sự kiện chưa xử lý
    W->>D: Áp dụng theo eventId / version
    Note over W,D: Mất kết nối sau khi D đã ghi, trước khi ACK
    W--xS: ACK không thành công
    Note over W,S: Reconnect và nhận lại cùng sự kiện
    W->>D: Thử lại, phát hiện eventId đã xử lý
    D-->>W: Không áp dụng trùng
    W->>S: Ghi checkpoint / ACK bền vững
```

Sơ đồ minh họa **at-least-once delivery** với consumer có khả năng khử trùng. Phải xây dựng checkpoint/event ID bền vững và đặt thời điểm ACK **sau** khi đã bảo đảm kết quả xử lý theo hợp đồng; nếu ACK trước rồi worker chết, sự kiện có thể bị mất khỏi luồng xử lý. Nếu cập nhật read model và lưu dấu đã xử lý là hai thao tác độc lập, vẫn có khoảng trống lỗi; hãy thiết kế ranh giới nguyên tử hoặc thuật toán chịu được việc áp dụng lặp.

| Cơ chế | Có thể dùng để tiếp tục | Rủi ro phục hồi |
| --- | --- | --- |
| MongoDB change stream | Resume token đã lưu sau xử lý an toàn | Token quá cũ/không còn lịch sử cần thiết; cần rebuild hoặc đối soát. |
| Redis Pub/Sub | Subscriber kết nối lại và subscribe | Thông điệp trong thời gian mất kết nối không được phát lại tự động. |
| Redis Streams | Stream ID, consumer group, pending entries và ACK | Quên reclaim pending hoặc ACK sai thời điểm có thể làm kẹt hoặc mất xử lý. |
| Cassandra theo thời gian | Partition/bucket, khóa sắp xếp và ID sự kiện | Đọc lại tạo trùng; dùng dấu mốc và idempotency phù hợp. |
| Neo4j projection | Event ID/version từ nguồn chuẩn để cập nhật graph | Đường graph có thể trễ; phải chặn sự kiện cũ ghi đè kết quả mới. |

Khi nhiều NoSQL datastore cùng tham gia, ứng dụng thường cần **xác định một nguồn chuẩn** cho từng sự kiện nghiệp vụ. Ví dụ MongoDB ghi tiến độ học tập, sau đó một worker cập nhật Redis cache và Neo4j graph. Nếu chỉ gọi lần lượt ba hệ trong cùng HTTP request, sự cố ở bước hai sẽ để lại trạng thái dở dang. Một **outbox** bền vững (hoặc cơ chế sự kiện tương đương với ranh giới nguyên tử rõ ràng) cộng với consumer idempotent cho phép phát lại và hoàn tất sau gián đoạn.

## 8. Quan sát sự cố và quyết định khi nào phục hồi thành công

Vận hành cần biết **khi nào mất khả năng phục vụ**, **bao lâu phục hồi**, và **trong thời gian đó có bỏ sót hoặc xử lý trùng dữ liệu không**. Chỉ đo `ping` thành công là không đủ.

| Chỉ số/tín hiệu | Ý nghĩa |
| --- | --- |
| Readiness/liveness/startup theo thời gian | Có bị readiness flapping hoặc restart loop không? |
| Số request thất bại, timeout, kết quả chưa xác định theo operation | Nghiệp vụ nào đang chịu ảnh hưởng và có nguy cơ ghi trùng? |
| Tỷ lệ retry, số lần thử, backoff và circuit breaker state | Có nguy cơ retry storm hoặc phụ thuộc phục hồi chậm vì tải hay không? |
| Thời gian chờ connection pool, số kết nối đang dùng | Có cạn pool hoặc rò rỉ session/connection không? |
| Thay đổi primary/topology, trạng thái node/replica, độ trễ replication | Có failover hoặc mất quorum/consistency ở một phần cluster không? |
| Lag và backlog của consumer/outbox, thời gian từ sự kiện đến read model | Sau reconnect, dữ liệu đã thực sự bắt kịp hay mới chỉ kết nối được? |
| Số thao tác đối soát, mismatch và sửa sai | Có còn kết quả nghiệp vụ chưa xác định cần xử lý không? |

Ghi log nên có `operationId`, `requestId`, loại dependency, loại lỗi, thời điểm, số lần retry và deadline còn lại; không ghi password, token, chuỗi URI chứa credential hoặc payload nhạy cảm. Với tracing, gắn dependency/operation ở span và tránh để telemetry làm lộ thông tin cá nhân. Metric có nhãn quá chi tiết như `userId` cho từng giá trị có thể gây độ đa dạng nhãn quá cao.

### 8.1. Quy trình ứng phó khi một kho dữ liệu gián đoạn

1. **Nhận diện phạm vi:** API nào lỗi, dependency nào không có phản hồi, lỗi tập trung vào một node hay toàn cluster? Phân biệt sai credential với network timeout và thiếu consistency/quorum.
2. **Giữ khả năng phục vụ cốt lõi:** tách liveness khỏi readiness; chuyển các tính năng tùy chọn sang fallback được cho phép, giới hạn tải dồn lên nguồn chuẩn.
3. **Kiểm soát retry:** đảm bảo backoff/jitter, không retry mù thao tác ghi chưa xác định, không mở client mới cho mỗi request.
4. **Khôi phục đường kết nối:** kiểm tra discovery/topology, DNS, TLS, credential, vai trò node, pool và route. Đo một truy vấn nhẹ phù hợp với đường đọc/ghi thiết yếu.
5. **Khôi phục tiến độ xử lý:** mở lại consumer, resume/đọc lại từ mốc bền vững; chặn trùng bằng event ID/version và đối soát các thao tác không xác định.
6. **Đánh giá toàn diện:** xác minh API thiết yếu, độ trễ, backlog và tính đúng đắn dữ liệu trước khi coi sự cố đã kết thúc.

Không phải mọi lỗi đều nên cho instance `NOT_READY`: một Redis cache bị lỗi trong khi MongoDB nguồn chuẩn còn khỏe có thể phù hợp với trạng thái degraded. Nhưng nếu luồng xác nhận thanh toán hoặc cập nhật tiến độ không thể giữ được các bất biến nghiệp vụ, API cần trả lỗi thích hợp thay vì trả thành công giả.

## 9. Kiểm thử gián đoạn theo tình huống

Các kiểm thử nên tái hiện **điểm đứt kết nối trước, trong và sau thao tác**, vì kết quả khác nhau ảnh hưởng trực tiếp đến retry và khôi phục.

| Tình huống | Kiểm chứng cần có |
| --- | --- |
| DB không có lúc ứng dụng startup | Client không tạo vòng lặp nhanh; startup/readiness phản ánh đúng điều kiện; liveness không restart vô ích. |
| Network mất khi đang đọc | Request kết thúc theo deadline; retry giới hạn; pool không rò rỉ; API phục hồi sau mạng. |
| Mất phản hồi **sau khi server đã ghi** | Retry không nhân đôi `INCR`, thanh toán, sự kiện; có đường xác minh theo operation ID. |
| Failover MongoDB primary | Driver khám phá topology, ghi tiếp tục khi có writer; chính sách write concern và retry giữ đúng nghĩa. |
| Redis node/cluster chuyển vai trò | Client cập nhật topology; queue lệnh có giới hạn; cache miss/fallback hoạt động; Pub/Sub mất thông điệp được xử lý theo hợp đồng. |
| Cassandra mất một số replica | Consistency level tạo kết quả kỳ vọng, không tự giảm yêu cầu nhất quán khi chưa được cho phép. |
| Neo4j cluster đổi writer | Managed transaction retry đúng loại lỗi; callback không gửi side effect ngoài DB; query tiếp tục khi topology ổn định. |
| Worker chết sau ghi read model nhưng trước ACK | Event được phát lại và xử lý idempotent; lag quay về mức bình thường. |
| Credential hết hạn hoặc TLS certificate đổi | Lỗi được phân loại rõ; rotation hoặc cập nhật cấu hình phục hồi được, không tạo retry storm. |
| Phụ thuộc vừa hồi phục nhưng backlog lớn | Circuit breaker/pool không xả tải bùng nổ; phục hồi có giới hạn tốc độ, metric backlog giảm. |

Không cần dựng toàn bộ chaos platform cho bài tập đầu tiên. Có thể bắt đầu từ integration test có container database, cắt kết nối mạng hoặc tạm dừng container tại các điểm xác định, rồi đo **kết quả nghiệp vụ** và thời gian hồi phục. Unit test với mock có thể xác minh chính sách retry, nhưng không chứng minh hành vi failover thật của driver.

## 10. Bài toán vận dụng: người học hoàn thành bài trong lúc MongoDB failover

Ứng dụng có API `POST /users/u42/lessons/l17/complete`, lưu tiến độ chuẩn trong MongoDB; Redis lưu cache danh sách bài đã hoàn thành; Cassandra giữ lịch sử hoạt động; Neo4j phục vụ gợi ý bạn học. Hãy xét trình tự:

1. Java gửi conditional update `IN_PROGRESS -> COMPLETED` với `operationId=op-99` đến MongoDB.
2. MongoDB xử lý xong, nhưng primary bị chuyển vai trò trước khi Java nhận phản hồi.
3. Java nhận timeout. Client gọi lại cùng request sau vài giây.
4. Redis và Cassandra tạm không khả dụng trong thời gian khôi phục.

Để thiết kế luồng đúng, cần trả lời:

- **Readiness/liveness:** Khi MongoDB chưa có writer phù hợp, endpoint nào nên đổi trạng thái? Lỗi Redis/Neo4j có buộc toàn bộ dịch vụ dừng nhận yêu cầu không?
- **Kết quả ghi chưa xác định:** Làm sao tra cứu `operationId=op-99` để biết lần trước đã áp dụng, thay vì báo xung đột sai hoặc tăng số lần hoàn thành?
- **Retry:** Những thao tác nào được gửi lại an toàn và trong ngân sách bao lâu? Vì sao không retry mù `INCR completedCount` trong Redis?
- **Sự kiện:** Làm sao đảm bảo khi MongoDB đã ghi thành công thì cập nhật Cassandra/Redis vẫn có cơ hội chạy sau khi dịch vụ phục hồi? ACK ở đâu?
- **Vận hành:** Chỉ số nào chứng minh dữ liệu cache và lịch sử hoạt động đã bắt kịp trạng thái chuẩn?

**Gợi ý đối chiếu:** Dùng conditional update có `operationId` ổn định trong nguồn chuẩn; lưu bản ghi sự kiện/outbox bền vững cùng ranh giới ghi được bảo đảm, phát sự kiện bằng worker sau đó. Consumer cập nhật Redis và Cassandra theo ID/version và có thể nhận lại cùng sự kiện mà không ghi trùng. Khi mất phản hồi MongoDB, đọc lại trạng thái/operation ID theo yêu cầu nhất quán trước khi kết luận. Dùng deadline tổng, retry có điều kiện, readiness phản ánh luồng thiết yếu và liveness độc lập với outage tạm thời. Chỉ đóng sự cố khi backlog và độ lệch read model đã được xử lý.

## 11. Ghi nhớ khi triển khai Java NoSQL

**Kết nối lại chỉ sửa được đường truyền; khôi phục sau gián đoạn còn phải sửa được tính đúng đắn của dữ liệu và tiến độ nghiệp vụ.** Hãy tách liveness, startup và readiness; tái sử dụng client/pool; đặt timeout và ngân sách retry; lựa chọn primitive idempotent hoặc ghi có điều kiện; và có cơ chế phát lại/đối soát cho kết quả chưa xác định.

MongoDB, Redis, Cassandra và Neo4j có cách quản lý topology, nhất quán và retry khác nhau. Ứng dụng Java nên tận dụng khả năng driver, đồng thời **giữ rõ ranh giới bảo đảm nghiệp vụ**. Một hệ thống chỉ thực sự phục hồi khi API quan trọng hoạt động lại **và** các thao tác dở dang, sự kiện trùng hoặc bản sao đọc bị chậm đã được xử lý theo hợp đồng thiết kế.
