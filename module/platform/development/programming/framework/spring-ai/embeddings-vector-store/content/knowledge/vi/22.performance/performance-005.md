# Điều chỉnh kết nối, thời hạn chờ và tài nguyên của client theo từng kho

Hiệu năng của ứng dụng Spring AI phụ thuộc vào nhiều client cùng lúc: client gọi embedding provider, client kết nối vector store, connection pool, executor xử lý ingestion và tài nguyên của chính database. Một pool quá nhỏ làm request phải chờ lấy connection; pool quá lớn có thể đẩy database vào tình trạng quá tải. Timeout không hợp lý khiến request treo lâu hoặc bị ngắt trước khi thao tác hợp lệ hoàn tất.

Cần cấu hình riêng theo loại vector store và theo từng tầng của request. `PgVectorStore` dùng JDBC nên phụ thuộc connection pool của `DataSource`; Redis Vector Store phụ thuộc Redis connection factory/client và Search module; các kho từ xa có thể dùng HTTP hoặc gRPC. `EmbeddingModel` lại gọi một provider khác, có timeout, giới hạn tốc độ và connection pool riêng.

## 1. Nhìn toàn bộ đường đi của một request

Một truy vấn semantic search thường có các bước:

1. Ứng dụng nhận request và xác thực quyền.
2. `EmbeddingModel` tạo query embedding qua provider.
3. Vector store lấy connection hoặc mượn HTTP/gRPC channel.
4. Backend chạy vector search và metadata filter.
5. Adapter chuyển kết quả thành `Document`.
6. Ứng dụng xử lý kết quả và trả response.

Luồng ingestion có thêm đọc nguồn, chunking, batch embedding và ghi nhiều document. Vì hai luồng có tải khác nhau, không nên để ingestion chiếm hết connection hoặc thread cần cho truy vấn online.

~~~mermaid
flowchart LR
    A[API request] --> B[Request executor]
    B --> C[EmbeddingModel client]
    C --> D[Provider HTTP]
    D --> E[Query embedding]
    E --> F[VectorStore client]
    F --> G[(Vector database)]
    G --> H[Document results]
    H --> I[Response]
    J[Ingestion workers] --> K[Chunking]
    K --> C
    K --> F
~~~

Các tài nguyên cần quan sát và giới hạn:

| Tầng | Tài nguyên | Dấu hiệu quá tải |
|---|---|---|
| Web/API | Request threads, async executor, queue | Request pending, queue tăng |
| Embedding provider | HTTP connections, concurrent requests, token quota | 429, timeout, rate limit |
| JDBC | Hikari connections, pending borrowers | Connection acquisition timeout |
| Redis | Connections, command queue, server memory | Command timeout, blocked clients |
| HTTP vector store | Connection pool, pending acquire, response buffer | Pool wait, connect/read timeout |
| gRPC vector store | Channel, concurrent RPC, deadline | Deadline exceeded, reconnect |
| Database | CPU, memory, I/O, locks, index | Query latency, saturation |

## 2. Phân biệt các loại timeout

Không có một timeout duy nhất bao phủ mọi thao tác. Mỗi timeout giới hạn một giai đoạn khác nhau:

| Timeout | Giới hạn điều gì? | Ví dụ lỗi |
|---|---|---|
| Connection timeout | Thời gian thiết lập kết nối mới tới server | DNS, TCP hoặc TLS handshake quá lâu |
| Pool acquire timeout | Thời gian chờ lấy connection có sẵn từ pool | Pool đã hết connection |
| Socket/read timeout | Thời gian chờ dữ liệu từ server sau khi gửi request | Query hoặc server phản hồi chậm |
| Statement/query timeout | Thời gian cho phép database thực thi câu SQL | SQL chạy quá lâu |
| HTTP response timeout | Thời gian chờ response của API từ xa | Embedding/vector API không phản hồi |
| gRPC deadline | Thời hạn hoàn tất một RPC | RPC vượt ngân sách request |
| Overall request deadline | Tổng thời gian toàn bộ request được phép chạy | Các tầng cộng dồn vượt SLA |

Ví dụ, Hikari `connection-timeout` chỉ giới hạn thời gian chờ lấy connection từ pool. Nó không giới hạn thời gian PostgreSQL thực thi truy vấn. Ngược lại, JDBC `socketTimeout` giới hạn thời gian đọc từ socket; nếu đặt quá thấp, connection có thể bị đóng khi database vẫn đang xử lý một truy vấn hợp lệ.

Hãy đặt timeout ở từng tầng, sau đó đặt deadline tổng cho request. Timeout của thao tác bên trong nên ngắn hơn deadline của tầng bên ngoài để ứng dụng còn thời gian xử lý lỗi và trả response có kiểm soát.

## 3. Thiết kế ngân sách thời gian

Giả sử API tìm kiếm có SLA 2,5 giây. Có thể phân bổ ngân sách ban đầu như sau:

| Công đoạn | Ngân sách minh họa |
|---|---:|
| Xác thực, điều phối và xử lý API | 250 ms |
| Chờ/gọi embedding provider | 900 ms |
| Chờ connection và vector query | 850 ms |
| Chuyển đổi kết quả, logging và response | 200 ms |
| Phần dự phòng | 300 ms |
| **Tổng** | **2.500 ms** |

Đây là ngân sách mẫu, không phải cấu hình chung cho mọi ứng dụng. Hãy đo p50, p95, p99 và điều chỉnh theo SLA, vị trí mạng, provider và kích thước dữ liệu.

Không đặt mọi timeout thành 30 giây chỉ để tránh lỗi. Nếu request được phép chạy tối đa 2,5 giây, một vector query có timeout 30 giây vẫn có thể giữ connection sau khi client đã bỏ cuộc. Cũng không đặt timeout của database dài hơn nhiều so với deadline của API mà không có lý do vận hành rõ ràng.

Với ingestion chạy nền, ngân sách có thể dài hơn request online. Nên cấu hình riêng executor, batch size và timeout cho ingestion thay vì dùng chung deadline của API tìm kiếm.

## 4. Quản lý vòng đời client

Connection factory, HTTP client, gRPC channel và connection pool nên được tạo một lần ở cấp ứng dụng và tái sử dụng. Tránh tạo client mới cho từng request vì thao tác mở TCP/TLS, xác thực và khởi tạo pool làm tăng latency, socket và tải server.

Các nguyên tắc:

- Dùng singleton bean do Spring quản lý cho client/factory.
- Đóng pool, channel và executor khi application context shutdown.
- Không tự lấy connection rồi quên trả về pool.
- Không giữ connection trong lúc thực hiện embedding call tới provider khác.
- Giữ transaction database ngắn; tránh bao quanh cả quá trình gọi model từ xa trong một transaction.
- Không dùng cùng một pool không giới hạn cho request online và batch ingestion.
- Không tạo nhiều connection pool tới cùng database nếu chưa tính tổng số connection.

Nếu vector store và nghiệp vụ CRUD dùng chung PostgreSQL, hãy đo mức tranh chấp pool. Có thể tách pool cho workload vector nếu cần isolation, nhưng tổng connection của mọi pool phải nằm trong giới hạn database.

## 5. PostgreSQL và PGvector: cấu hình JDBC pool

`PgVectorStore` dùng JDBC thông qua `JdbcTemplate`/`DataSource`. Trong Spring Boot, HikariCP thường là pool mặc định. Các thuộc tính Hikari điều khiển việc mượn connection, số connection tối đa và vòng đời connection.

Ví dụ cấu hình khởi điểm:

~~~yaml
spring:
  datasource:
    url: jdbc:postgresql://localhost:5432/knowledge?connectTimeout=5&socketTimeout=30&tcpKeepAlive=true
    username: DB_USERNAME
    password: DB_PASSWORD
    hikari:
      pool-name: vector-store-pool
      maximum-pool-size: 12
      minimum-idle: 3
      connection-timeout: 2000
      validation-timeout: 1000
      idle-timeout: 600000
      max-lifetime: 1500000
      keepalive-time: 300000
~~~

Ý nghĩa các thuộc tính:

| Thuộc tính | Ý nghĩa |
|---|---|
| `maximum-pool-size` | Số connection tối đa trong pool |
| `minimum-idle` | Số connection nhàn rỗi mục tiêu |
| `connection-timeout` | Thời gian tối đa chờ lấy connection, đơn vị ms |
| `validation-timeout` | Thời gian kiểm tra connection, đơn vị ms |
| `idle-timeout` | Thời gian connection nhàn rỗi có thể bị thu hồi |
| `max-lifetime` | Tuổi thọ tối đa của connection trước khi pool thay mới |
| `keepalive-time` | Chu kỳ kiểm tra connection nhàn rỗi |
| JDBC `connectTimeout` | Thời gian thiết lập kết nối PostgreSQL, đơn vị giây |
| JDBC `socketTimeout` | Thời gian đọc socket PostgreSQL, đơn vị giây |

Các con số trong YAML chỉ là điểm bắt đầu cho môi trường demo. `max-lifetime` nên thấp hơn timeout/connection lifetime do database, proxy hoặc load balancer quy định. `keepalive-time` phải nhỏ hơn `max-lifetime`. `validation-timeout` phải nhỏ hơn `connection-timeout`.

### Chọn kích thước pool

Không đặt `maximum-pool-size` bằng số request threads. Nhiều request có thể đang xử lý embedding hoặc business logic mà chưa cần giữ connection database.

Một cách ước lượng ban đầu dựa trên định luật Little:

`Số request đồng thời trung bình = tốc độ request × thời gian giữ tài nguyên`

Ví dụ vector query đạt 20 request/giây và mỗi query giữ connection trung bình 100 ms:

`20 × 0,1 = 2 connection` đang được sử dụng trung bình.

Pool thực tế cần thêm headroom cho burst, ingestion và các truy vấn khác. Hãy bắt đầu nhỏ, đo số connection active/pending rồi tăng có kiểm soát. Tổng connection của tất cả application instance, batch job và pool khác phải thấp hơn giới hạn PostgreSQL, đồng thời để lại connection cho quản trị và tác vụ vận hành.

### Query timeout ở JDBC/PostgreSQL

Pool acquire timeout không phải query timeout. Để giới hạn thời gian SQL:

- Dùng `JdbcTemplate.setQueryTimeout(...)` nếu ứng dụng tự cấu hình `JdbcTemplate`.
- Dùng `Statement.setQueryTimeout(...)` cho thao tác JDBC cụ thể.
- Có thể cấu hình `statement_timeout` của PostgreSQL ở cấp role/database/session hoặc dùng `SET LOCAL statement_timeout` trong transaction.

Ví dụ PostgreSQL:

~~~sql
SET statement_timeout = '2s';
~~~

`SET` áp dụng theo session hiện tại. Với connection pool, không nên đặt session state tùy tiện rồi để nó ảnh hưởng request kế tiếp. Nếu dùng `SET LOCAL`, lệnh phải nằm trong transaction và chỉ có hiệu lực trong transaction đó.

JDBC `socketTimeout` là lớp bảo vệ mạng; `statement_timeout` là giới hạn thực thi ở PostgreSQL. Nên dùng query timeout phù hợp và giữ socket timeout đủ lớn để database trả lỗi có kiểm soát trước khi socket bị đóng.

## 6. Tách pool cho vector workload khi cần

Nếu cùng một `DataSource` phục vụ cả CRUD nghiệp vụ và vector search, ingestion batch có thể chiếm connection khiến API CRUD bị chậm. Khi đo được hiện tượng này, có thể tạo một `DataSource`/`JdbcTemplate` riêng cho PGvector và truyền vào cấu hình `PgVectorStore` theo API của phiên bản Spring AI đang dùng.

Trước khi tách pool, xác định:

- Số instance ứng dụng và số pool hiện có.
- Giới hạn `max_connections` của PostgreSQL.
- Tải query online và batch ingestion.
- Transaction manager và cách quản lý transaction của từng datasource.
- Pool nào chịu trách nhiệm migration/schema initialization.

Không nhân đôi connection chỉ để “tăng hiệu năng”. Hai pool có thể làm tổng số connection tăng gấp đôi và khiến database chuyển từ chờ pool sang quá tải CPU, memory hoặc I/O.

Với truy vấn vector nặng, hãy kiểm tra execution plan, index, filter selectivity và kích thước `topK`. Tăng pool không làm một câu SQL chậm trở nên nhanh hơn.

## 7. Redis Vector Store: connection và command timeout

Redis Vector Store dùng Redis client/connection factory để gửi lệnh tới Redis Search. Cần phân biệt thời gian thiết lập kết nối với thời gian chờ command. Redis server, mạng và client pool đều có thể là điểm nghẽn.

Ví dụ cấu hình khi adapter sử dụng Jedis:

~~~yaml
spring:
  data:
    redis:
      host: REDIS_HOST
      port: 6379
      username: REDIS_USERNAME
      password: REDIS_PASSWORD
      connect-timeout: 2s
      timeout: 1s
      jedis:
        pool:
          max-active: 24
          max-idle: 12
          min-idle: 4
          max-wait: 500ms
~~~

- `connect-timeout`: giới hạn thiết lập kết nối tới Redis.
- `timeout`: giới hạn thời gian chờ thao tác theo client/connector và phiên bản Spring Data Redis.
- `max-active`: số connection tối đa mà pool có thể cấp.
- `max-idle`/`min-idle`: số connection nhàn rỗi.
- `max-wait`: thời gian chờ lấy connection từ pool.

Tên và semantics của các thuộc tính có thể khác theo phiên bản Spring Boot, Spring Data Redis và client được chọn. Nếu ứng dụng dùng Lettuce, cấu hình pool nằm dưới `spring.data.redis.lettuce.pool`; pool cần thư viện pooling tương ứng. Không cấu hình cả Jedis và Lettuce một cách máy móc. Hãy kiểm tra connection factory thực tế mà starter Redis Vector Store đang sử dụng.

### Tuning Redis theo tải

- Giữ connection factory/client dùng chung thay vì tạo mới cho mỗi truy vấn.
- Đặt `max-active` theo số lệnh đồng thời dự kiến và giới hạn `maxclients` của Redis.
- Đặt `max-wait` hữu hạn để request không xếp hàng vô hạn.
- Giới hạn concurrency của ingestion để batch không chiếm hết connection.
- Theo dõi Redis memory, command latency, connected clients và blocked clients.
- Kiểm tra Search query và index trước khi tăng connection pool.

Redis thường xử lý lệnh nhanh, nhưng KNN search trên index lớn hoặc filter phức tạp vẫn có thể tiêu tốn CPU và memory. Một pool lớn không giúp cải thiện nếu Redis server đã bão hòa.

## 8. HTTP vector stores: Chroma và các dịch vụ từ xa

Một số vector store được truy cập qua HTTP API. Chroma và các dịch vụ vector database managed có thể dùng HTTP client do adapter/SDK tạo. Các client này thường có connection pool riêng, connect timeout, response/read timeout và giới hạn số request đồng thời.

Cần kiểm tra tài liệu đúng phiên bản adapter để biết cách tùy chỉnh client. Không giả định mọi Spring AI vector store đều dùng cùng một property hoặc cùng `RestClient.Builder`.

Các tham số cần kiểm soát:

| Tham số | Mục đích |
|---|---|
| Max connections | Giới hạn số kết nối TCP đồng thời |
| Max connections per host | Tránh một backend chiếm toàn bộ pool |
| Connection acquisition timeout | Giới hạn chờ connection rảnh |
| Connect timeout | Giới hạn thiết lập TCP/TLS |
| Response/read timeout | Giới hạn chờ dữ liệu phản hồi |
| Idle connection eviction | Thu hồi connection nhàn rỗi quá lâu |
| Keep-alive | Tái sử dụng kết nối giữa các request |
| Pending request limit | Giới hạn số request xếp hàng chờ connection |

Ví dụ, nếu adapter dùng `RestClient` với request factory dựa trên Apache HttpClient, pool và timeout phải được cấu hình ở `HttpClient`/connection manager rồi gắn vào request factory mà adapter sử dụng. Nếu adapter tự tạo client nội bộ và không expose builder, dùng cơ chế customization mà phiên bản đó cung cấp hoặc cấu hình qua SDK được hỗ trợ.

Không tạo `RestClient` hoặc `HttpClient` mới trong mỗi lần `similaritySearch`. Một client dùng chung giúp tái sử dụng TCP/TLS connection và giảm chi phí handshake.

## 9. gRPC vector stores: channel và deadline

Các vector database như Milvus thường sử dụng gRPC client. Tài nguyên chính là channel, connection, stream và số RPC đồng thời. Một channel có thể được tái sử dụng cho nhiều request; không tạo channel mới cho mỗi lần search.

Khi cấu hình gRPC:

- Đặt deadline cho từng RPC theo ngân sách của request.
- Đặt keepalive phù hợp với chính sách của server/proxy.
- Giới hạn số RPC đồng thời và kích thước message.
- Dùng channel pool chỉ khi SDK hoặc tải thực tế yêu cầu; không nhân bản channel vô cớ.
- Theo dõi `DEADLINE_EXCEEDED`, `UNAVAILABLE`, reconnect và latency.
- Đóng channel khi ứng dụng shutdown.

Deadline cần được truyền xuyên suốt tới lời gọi SDK nếu API hỗ trợ. Timeout ở gateway không tự động bảo đảm client gRPC dừng server-side work; hãy kiểm tra hành vi cancellation của SDK và backend.

## 10. EmbeddingModel có pool và timeout riêng

`EmbeddingModel` thường gọi provider bên ngoài. Đây là một client khác với vector store. Nếu provider chậm, request có thể giữ thread và làm tăng queue dù PostgreSQL hoặc Redis vẫn khỏe.

Cần cấu hình theo provider/SDK:

- Connect timeout cho TCP/TLS.
- Response/read timeout cho embedding API.
- Max HTTP connections và max pending requests.
- Giới hạn số request đồng thời theo quota provider.
- Batch size theo token limit và giới hạn request.
- Retry policy cho lỗi transient/429 theo `Retry-After` nếu provider trả header.
- Deadline tổng để không retry vượt SLA.

Không giả định `spring.ai.*` có một thuộc tính timeout giống nhau cho mọi provider. Một số provider dùng `RestClient`, một số dùng SDK hoặc HTTP client riêng. Cấu hình request factory/client theo extension point của provider trong đúng phiên bản Spring AI đang dùng.

Nếu query embedding được gọi theo từng request online, đặt concurrency limit riêng cho query path. Ingestion có thể batch nhiều document nhưng cần semaphore hoặc rate limiter để không chiếm toàn bộ quota. Có thể dùng cache query embedding cho các câu hỏi lặp lại nếu chính sách dữ liệu cho phép; cache key phải bao gồm model/profile và preprocessing version.

## 11. Giới hạn concurrency và executor cho ingestion

Tăng thread không đồng nghĩa tăng throughput. Nếu worker nhiều hơn số connection hoặc quota provider, các request chỉ xếp hàng và timeout.

Ví dụ executor có queue hữu hạn:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

import java.util.concurrent.Executor;

@Configuration
public class IngestionExecutorConfig {

    @Bean("ingestionExecutor")
    public Executor ingestionExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(8);
        executor.setQueueCapacity(100);
        executor.setThreadNamePrefix("vector-ingestion-");
        executor.setWaitForTasksToCompleteOnShutdown(true);
        executor.setAwaitTerminationSeconds(30);
        executor.initialize();
        return executor;
    }
}
~~~

Các giá trị chỉ là ví dụ. Queue hữu hạn tạo backpressure: khi worker và queue đều đầy, ứng dụng phải từ chối, trì hoãn hoặc phát thông báo quá tải thay vì giữ task vô hạn trong RAM.

Tách executor cho ingestion khỏi request executor nếu hai workload có đặc tính khác nhau. Có thể dùng semaphore để giới hạn số embedding call hoặc vector write đang hoạt động. Khi batch thất bại, retry theo batch nhỏ và ID ổn định để không ghi trùng.

## 12. Retry, circuit breaker và bulkhead

Retry hữu ích với lỗi mạng tạm thời, nhưng retry vô hạn có thể làm sự cố nặng hơn. Một request có thể giữ connection, timeout, retry rồi giữ thêm connection lần nữa.

Quy tắc thực hành:

- Retry lỗi transient như connection reset hoặc HTTP 503 có thể hồi phục.
- Với HTTP 429, tôn trọng `Retry-After` và quota provider.
- Không retry lỗi cấu hình, sai credential, dimension mismatch, filter không hợp lệ hoặc schema mismatch.
- Dùng exponential backoff có jitter và số lần retry hữu hạn.
- Giữ tổng thời gian retry trong deadline request.
- Với thao tác ghi, dùng ID xác định và cơ chế idempotency trước khi retry.
- Dùng circuit breaker để ngừng gọi backend đang lỗi liên tục.
- Dùng bulkhead để giới hạn số request đồng thời tới từng provider/store.

Đối với vector search, retry một truy vấn đọc thường dễ kiểm soát hơn retry ingestion write. Nếu client timeout sau khi gửi write, không thể luôn biết server đã thực hiện hay chưa. Vì vậy cần chunk ID ổn định, run ID và bước kiểm tra trước khi gửi lại.

## 13. Quan sát pool, timeout và tài nguyên

Không tuning chỉ dựa trên cảm giác. Thu thập metrics trước khi thay đổi cấu hình.

| Backend | Metrics/log cần theo dõi |
|---|---|
| HikariCP | Active, idle, pending, max, connection acquisition timeouts |
| PostgreSQL | `pg_stat_activity`, query duration, locks, CPU, I/O, `pg_stat_statements` |
| Redis | `INFO clients`, connected/blocked clients, command latency, `SLOWLOG`, memory |
| HTTP client | Leased/available/pending connections, acquire timeout, connect/read timeout |
| gRPC | RPC latency, active calls, deadline exceeded, unavailable, reconnect |
| Embedding provider | Request latency, token count, 429, 5xx, retry count, quota |
| Executor | Active threads, queue depth, rejected tasks, task duration |

Ví dụ Hikari metrics:

- `hikaricp.connections.active`
- `hikaricp.connections.idle`
- `hikaricp.connections.pending`
- `hikaricp.connections.timeout`

Nếu `pending` thường xuyên lớn hơn 0 và query latency thấp, pool có thể quá nhỏ hoặc connection bị giữ quá lâu. Nếu pool active luôn chạm max và database CPU cao, tăng pool có thể làm tình trạng tệ hơn; hãy kiểm tra query plan, index và giới hạn backend trước.

Với Redis, `FT.INFO` giúp xem trạng thái index; `INFO clients`, `INFO memory`, `SLOWLOG GET` và `LATENCY DOCTOR` hỗ trợ phân tích connection, memory và command latency.

## 14. Health check và readiness

Liveness chỉ nên trả lời ứng dụng có còn hoạt động hay không. Readiness phản ánh ứng dụng đã sẵn sàng nhận loại request tương ứng hay chưa.

Có thể kiểm tra:

- PostgreSQL/Redis connection ở mức nhẹ.
- Vector index/table tồn tại và có schema đúng.
- Embedding provider credentials và cấu hình được load.
- Dimension model và vector schema đã được xác minh trong startup/deployment check.
- Các executor và connection pool đã khởi tạo.

Không gọi embedding API ở mỗi health probe vì sẽ tốn token, tạo tải và có thể làm health endpoint phụ thuộc vào quota. Nếu cần kiểm tra provider end-to-end, chạy synthetic check theo lịch với tần suất thấp và có giới hạn riêng.

Nếu vector store bắt buộc để phục vụ endpoint tìm kiếm, readiness nên false khi store chưa kết nối hoặc schema chưa hợp lệ. Nếu một provider tùy chọn bị lỗi, có thể chỉ đánh dấu chức năng liên quan không sẵn sàng thay vì làm toàn bộ ứng dụng ngừng nhận mọi request.

## 15. Shutdown và phục hồi connection

Khi ứng dụng dừng:

1. Ngừng nhận ingestion job mới.
2. Ngừng nhận request mới hoặc chuyển instance khỏi load balancer.
3. Chờ task đang chạy trong giới hạn thời gian shutdown.
4. Hoàn tất hoặc đánh dấu batch chưa hoàn thành để retry sau.
5. Đóng executor, HTTP client, gRPC channel và connection pool theo lifecycle của Spring.
6. Không giữ transaction mở trong lúc chờ shutdown dài.

Khi backend restart hoặc network chập chờn, pool cần loại connection hỏng và tạo connection mới. Hikari `max-lifetime` và `keepalive-time` có thể giúp tránh connection cũ bị server/proxy đóng bất ngờ. Với Redis và HTTP/gRPC, cấu hình reconnect/backoff theo client SDK.

Không tự viết vòng lặp reconnect vô hạn ở mỗi request. Để connection factory/client quản lý vòng đời kết nối, còn application layer áp dụng deadline, retry và circuit breaker có giới hạn.

## 16. Quy trình tuning theo số liệu

Một quy trình điều chỉnh thực tế:

1. Đo baseline: throughput, p50/p95/p99, lỗi, CPU, memory và pool metrics.
2. Xác định tầng chiếm thời gian: embedding, pool acquire, network, database query hay xử lý kết quả.
3. Chỉ thay một nhóm cấu hình tại một thời điểm.
4. Chạy tải đại diện gồm query online và ingestion batch.
5. Quan sát latency, error rate, pending queue, pool active và backend saturation.
6. Giữ thay đổi nếu cải thiện p95/p99 mà không làm tăng lỗi hoặc chi phí quá mức.
7. Ghi lại cấu hình, tải thử, phiên bản backend và kết quả để có thể rollback.

Nên kiểm thử ở cả tải bình thường và burst. Một pool có thể đủ ở mức 10 request/giây nhưng cạn khi 100 request đến cùng lúc. Cần thử cả trường hợp embedding provider chậm và vector store chậm để xem backpressure có lan sang toàn ứng dụng hay không.

## 17. Lỗi thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Hikari connection timeout | Pool hết connection hoặc connection bị giữ lâu | Kiểm tra active/pending, transaction và query duration |
| PostgreSQL socket timeout | Query chậm hoặc network gián đoạn | Đo query, kiểm tra `statement_timeout`, socket timeout và network |
| Redis command timeout | Search nặng, server bão hòa hoặc timeout quá thấp | Kiểm tra command latency, index, memory và client timeout |
| HTTP pool acquire timeout | Hết connection tới embedding/vector API | Giới hạn concurrency, điều chỉnh pool và pending queue |
| Provider trả 429 | Vượt rate limit hoặc token quota | Rate limit, batch phù hợp và retry theo `Retry-After` |
| gRPC deadline exceeded | RPC vượt ngân sách hoặc backend chậm | Đo server latency, điều chỉnh deadline theo SLA và giới hạn tải |
| Ingestion làm API tìm kiếm chậm | Dùng chung pool/executor và batch quá lớn | Tách workload, giảm batch/concurrency và áp dụng bulkhead |
| Tăng pool nhưng latency vẫn tăng | Database/Redis đã bão hòa | Tối ưu query/index và giảm tải thay vì tăng connection |
| Request bị xử lý sau khi client timeout | Deadline không truyền tới tầng dưới hoặc cancellation không hoạt động | Truyền timeout/deadline và kiểm tra cancellation behavior |
| Shutdown mất batch đang chạy | Executor dừng ngay hoặc không lưu checkpoint | Drain task, lưu run state và retry theo ID ổn định |

## 18. Checklist cấu hình theo từng kho

- [ ] Xác định loại client thực tế mà Spring AI adapter đang sử dụng.
- [ ] Tạo connection factory/client dùng chung, không tạo theo request.
- [ ] Đặt connection timeout và pool acquire timeout hữu hạn.
- [ ] Đặt query/command/HTTP response/gRPC deadline phù hợp SLA.
- [ ] Tính tổng connection từ mọi application instance và mọi pool.
- [ ] Giới hạn concurrency và queue của ingestion.
- [ ] Tách quota/concurrency của EmbeddingModel khỏi vector store.
- [ ] Chỉ retry lỗi transient, có backoff, jitter và deadline.
- [ ] Bật metrics cho pool, executor, backend và provider.
- [ ] Kiểm tra readiness, shutdown và reconnect.
- [ ] Chạy tải thử trước khi thay đổi pool hoặc timeout trong production.

## 19. Ghi nhớ

- `PgVectorStore` phụ thuộc JDBC `DataSource` và pool; `connection-timeout` của Hikari chỉ là thời gian chờ lấy connection.
- PostgreSQL `statement_timeout` và JDBC `socketTimeout` kiểm soát hai lớp khác nhau.
- Redis cần giới hạn connection, command timeout, pool wait và concurrency theo client thực tế.
- HTTP/gRPC vector store cần pool/channel dùng chung, connect timeout và response timeout/deadline.
- `EmbeddingModel` có pool, quota, timeout và retry độc lập với vector store.
- Giới hạn ingestion bằng executor và queue hữu hạn để bảo vệ query online.
- Tăng pool không giải quyết query chậm hoặc backend bão hòa.
- Dùng metrics và tải thử để điều chỉnh p95/p99, throughput và error rate.

Khi điều chỉnh đúng client, pool, timeout và concurrency theo từng backend, ứng dụng Spring AI có thể giữ latency ổn định, tránh cạn tài nguyên và bảo vệ truy vấn online trước tải ingestion hoặc sự cố từ dịch vụ bên ngoài.
