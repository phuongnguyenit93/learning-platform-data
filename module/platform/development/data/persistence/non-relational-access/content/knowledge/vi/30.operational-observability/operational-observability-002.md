# Theo dõi số kết nối, yêu cầu đang xử lý, timeout và retry

Một ứng dụng Java đọc khóa học từ MongoDB, lấy cache ở Redis, tra dữ liệu phân tích theo khóa tại Cassandra và đi qua Neo4j để đọc quan hệ khóa học. Bình thường, API trả về trong 80 ms. Đến giờ cao điểm, **p99 tăng tới vài giây**; đội vận hành thấy số kết nối MongoDB không tăng thêm nên kết luận rằng database vẫn ổn. Nhưng sự thật có thể là **pool đã đạt giới hạn, các request đang đợi lấy kết nối**, rồi timeout và retry khiến số thao tác thực tế tăng gấp nhiều lần so với lưu lượng HTTP ban đầu.

Một hệ thống NoSQL quan sát được phải trả lời bằng số liệu: **có bao nhiêu kết nối vật lý**, **bao nhiêu kết nối đang được sử dụng hoặc chờ cấp phát**, **bao nhiêu yêu cầu logic và bao nhiêu lần thử thực đang tiến hành**, **timeout xảy ra ở tầng nào**, và **retry đang phục hồi lỗi hay khuếch đại tải**. Chỉ đo thời gian HTTP, một biến đếm số connection hoặc một số lượng lỗi tổng là chưa đủ.

Bài thuộc chương **Quan sát vận hành** của module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**. Trong bối cảnh Java dùng driver/SDK truy cập NoSQL dạng document, key-value, wide-column và graph qua MongoDB, Redis, Cassandra, Neo4j, chúng ta sẽ thiết kế metrics, logs, traces, dashboards, alerts và quy trình điều tra. Các phương pháp áp dụng cả synchronous lẫn asynchronous/reactive driver, với điều chỉnh theo khả năng quan sát thực tế của từng phiên bản.

Sau bài này, bạn có thể:

- Phân biệt **open/idle/checked-out connections**, **pending acquires**, **in-flight logical operations**, **driver requests** và **retry attempts**.
- Đo **pool utilization, queue time, request latency, timeout rate, retry amplification** mà không trộn đơn vị hoặc tầng đo.
- Xác định **connect timeout, pool checkout timeout, socket/read timeout, command timeout, server timeout, application deadline** và ranh giới hủy.
- Thiết kế instrumentation Java với **Micrometer**, Spring Boot Actuator, OpenTelemetry và các hooks driver, không làm tăng cardinality hay lộ dữ liệu nhạy cảm.
- Đọc đúng tín hiệu của MongoDB, Redis Lettuce/Jedis, Cassandra Java Driver và Neo4j Java Driver.
- Tạo dashboard kết hợp **RED/USE**, biểu thức PromQL, ngưỡng cảnh báo, SLO, runbook và bài tập fault injection.
- Chứng minh bằng kiểm thử rằng timeout/retry/cancellation được đếm đúng, không gây retry storm hoặc làm đầy thread/connection pools.

## 1. Những câu hỏi vận hành phải trả lời được

Đặt giả thuyết cho một API:

~~~text
HTTP client request
    |
    +--> auth / validation
    |
    +--> Redis GET
    |       connection / pending commands / timeout
    |
    +--> MongoDB find
    |       pool checkout / driver command / retry
    |
    +--> Cassandra query (nếu cần)
    |       node connection / in-flight requests / paging
    |
    +--> Neo4j traversal (nếu cần)
    |       session / acquire / transaction / result consumption
    |
    +--> map DTO / respond
~~~

Nếu HTTP 5xx tăng, tối thiểu cần phân biệt:

1. **Chưa lấy được kết nối:** pool bão hòa, đang chờ acquire/checkout.
2. **Đã có kết nối nhưng command chậm:** network, DB query plan, hot partition, lock/transaction, server overload.
3. **Request bị ứng dụng timeout trước driver:** client thấy lỗi, nhưng driver work có thể còn chạy.
4. **Driver hoặc SDK tự retry:** một HTTP request tạo nhiều network attempts.
5. **Application tự retry trên tầng driver:** có thể nhân số attempts lên nữa.
6. **Consumer/caller hủy subscription:** logical operation đã kết thúc nhưng I/O nguồn chưa chắc dừng.
7. **Connection chập chờn hoặc failover:** số reconnect, lỗi chọn node và retry tăng, dù số open sockets không đổi nhiều.

Không chọn một metric duy nhất làm “sức khỏe database”. **Số kết nối thấp** có thể là tốt do multiplexing, hoặc xấu do không cấp được kết nối. **Số kết nối cao** có thể là bình thường nếu pool được cấu hình phù hợp, hoặc là rò rỉ khi connections không trả về.

## 2. Bốn tầng đo: từ request nghiệp vụ tới socket

Một request của người dùng không tương đương một truy vấn database:

~~~mermaid
flowchart TD
    A["HTTP request / logical operation"] --> B["Application retry policy"]
    B --> C["Một hoặc nhiều logical DB invocations"]
    C --> D["Driver retry / speculative execution / routing"]
    D --> E["Một hoặc nhiều physical attempts"]
    E --> F["Connection acquire / checkout"]
    F --> G["Socket / network command"]
    G --> H["NoSQL server xử lý"]
    H --> I["Response / error / timeout"]
~~~

### 2.1. Định nghĩa và đơn vị

| Metric/khái niệm | Đếm cái gì? | Đơn vị | Điều không nên suy ra |
| --- | --- | --- | --- |
| **Logical HTTP requests** | Một request HTTP vào API | requests | Số DB commands |
| **Logical DB operations** | Một lần xử lý ý định đọc/ghi ở app repository | operations | Số network attempts |
| **Driver command attempts** | Mỗi lần driver/SDK thử gửi command | attempts | Số request HTTP |
| **Open connections** | Sockets/connections đang tồn tại trong pool | connections | Đều đang bận |
| **Idle connections** | Kết nối sẵn có nhưng chưa được cấp phát | connections | Tất cả connections khác đều quá tải |
| **Checked-out/in-use connections** | Connections được mượn hoặc dùng theo pool semantics | connections | Đúng bằng số requests đang chạy |
| **Pending acquires** | Tasks đang đợi lấy connection | waiters | Mọi request đều đang chờ pool |
| **In-flight operations** | Operations bắt đầu nhưng chưa terminal theo một ranh giới | operations | Số physical sockets |
| **Queue/acquire duration** | Thời gian chờ kết nối | milliseconds/seconds | Thời gian server chạy query |
| **Command duration** | Từ lúc driver gửi/bắt đầu tới kết quả/error theo hook | milliseconds/seconds | Toàn bộ HTTP latency |
| **Retries** | Lần thử bổ sung sau lần đầu | retry attempts | Số logical requests lỗi |
| **Timeouts** | Sự kiện quá deadline ở một tầng | events | Server chắc chắn hủy work |

**Chú ý:** các driver dùng khái niệm và tên metric khác nhau. Một connection có thể phục vụ nhiều commands đồng thời nhờ multiplexing/pipelining; một operation có thể mượn nhiều connection theo retry/failover. Định nghĩa của **in-use**, **pending** và **active requests** cần đọc theo đúng driver/version.

### 2.2. Metrics có hai dạng: gauge và counter/histogram

- **Gauge** biểu diễn trạng thái tại thời điểm đo: open connections, checked-out, pending acquires, in-flight.
- **Counter** tăng theo sự kiện: operations started, completed, timed out, retry attempts, connection failures.
- **Timer/histogram** biểu diễn phân phối thời gian: acquire wait, command latency, logical operation latency, backoff, end-to-end request.
- **Long-task timer** hoặc active request gauge có thể quan sát công việc chạy lâu, tùy nhu cầu và instrumentation.

Không cộng các gauge đo ở những thời điểm khác nhau như một tổng số sự kiện; không lấy counter tích lũy từ lúc app khởi động để so với một giới hạn “trong 5 phút”. Dùng **rate/increase** theo cửa sổ cho counter; dùng gauge hiện tại hoặc max_over_time khi cần quan sát cực đại.

## 3. Các connection metrics quan trọng nhất

### 3.1. Open, idle, checked-out, pending khác nhau

Ví dụ pool ở một instance Java:

~~~text
configured max connections       = 50
currently open                   = 50
checked-out/in-use               = 48
idle                              = 2
pending checkout                  = 70 requests
checkout wait p95                 = 450 ms
DB command p95                    = 30 ms
~~~

Database xử lý command tương đối nhanh, nhưng **request đợi connection lâu hơn nhiều so với query**. Nếu chỉ nhìn command latency 30 ms và open sockets 50, có thể kết luận sai. Điểm nghẽn ở **pool acquisition hoặc số công việc đồng thời**.

Một ví dụ ngược:

~~~text
configured max connections       = 50
currently open                   = 20
checked-out/in-use               = 5
pending checkout                  = 0
DB command p95                    = 3.2 s
~~~

Ở trường hợp này, tăng max connections khó chữa một truy vấn chậm. Cần kiểm tra **query plan, index, lock/transaction, partition, server CPU, disk I/O hoặc network**.

### 3.2. Công thức utilization có giới hạn

Với pool có max cố định:

\[
\text{pool utilization}=\frac{\text{checked-out connections}}{\text{max configured connections}}
\]

Nếu 48/50 = 96%, pool gần bão hòa. Tuy nhiên:

- Một số driver gọi **active** là borrowed connections; số khác đếm request slots hoặc channels.
- Có thể có **min/max per host/node**, không phải một pool toàn cluster.
- Trong Redis multiplexed connections, “checked-out” không ánh xạ 1:1 tới commands in-flight.
- Pool có thể tự tăng số connections; so với max là **headroom capacity**, so với open hiện tại là **độ sử dụng tập kết nối đang mở** — hai tỷ lệ khác nhau.

Vì vậy, hiển thị utilization cùng **pending acquires, acquire wait, command latency, error/timeout rate**.

### 3.3. Không nhầm connection với session, cursor hoặc transaction

MongoDB **cursor** có thể giữ trạng thái server và tiếp tục gọi getMore; Neo4j **session/transaction** có lifecycle riêng; Cassandra **CqlSession** thường quản lý nhiều connections; Redis StatefulRedisConnection có thể multiplex commands. Một session đang mở không nhất thiết giữ một physical socket độc quyền suốt vòng đời, và một socket đang mở không chứng minh đang có query.

Để điều tra rò tài nguyên cần đo thêm:

- Active cursors, số lần đóng và cursor tồn tại quá lâu.
- Session/transaction lifetime và tình trạng close/rollback.
- Pool checked-out không về mức nền sau tải.
- Số in-flight operations sau khi client cancel hoặc timeout.
- Kết nối được tạo mới và đóng mỗi giây; reconnect churn.

### 3.4. Pool saturation: không chỉ tăng kích thước pool

Khi pending checkout tăng:

1. Có query nào đột nhiên chậm, giữ kết nối lâu hơn?
2. Có retries/speculative executions làm số attempts tăng?
3. Có bị N+1 queries hoặc fan-out quá mức?
4. Pool có đang kết nối sai host/region/cluster topology?
5. Có rò cursor/transaction hoặc thiếu close?
6. DB đã đạt CPU/IOPS/request limit chưa?
7. Timeout/acquire queue có đang quá dài?

Tăng max pool khi database đã quá tải có thể làm **độ trễ và lỗi tăng thêm**. Cần ưu tiên giảm query cost, đặt concurrency limits, thời hạn chờ, chọn đúng index/partition và kiểm soát retry.

## 4. In-flight requests: số việc chưa xong ở ranh giới nào?

**In-flight** là số công việc bắt đầu nhưng chưa kết thúc theo một định nghĩa. Đừng hiển thị “in-flight: 100” mà không nêu rõ:

~~~text
HTTP in-flight                 100
logical Mongo read in-flight    80
physical Mongo command active  120
Redis commands pending          65
Neo4j transactions active        5
~~~

Các số này có thể đều đúng. Một HTTP request có thể đọc Redis trước, fallback MongoDB sau, rồi một retry làm physical commands tăng. Một pipeline reactive có thể có operations đã bị downstream cancel nhưng driver/network chưa dừng, gây chênh lệch giữa **logical in-flight** và **physical active**.

### 4.1. Trạng thái một logical operation

~~~mermaid
flowchart TD
    A["operation created"] --> B["operation subscribed/started"]
    B --> C["in-flight +1"]
    C --> D{"terminal signal?"}
    D -- "complete" --> E["in-flight -1; success +1"]
    D -- "error" --> F["in-flight -1; error +1"]
    D -- "cancel" --> G["in-flight -1; canceled +1"]
    E --> H["duration recorded"]
    F --> H
    G --> H
~~~

Trong Reactor, callback **doFinally** cho biết completion/error/cancel theo signal type, phù hợp để giảm gauge **logical**. Tuy nhiên, một synchronous driver đang chạy trên boundedElastic có thể tiếp tục I/O sau khi subscription đã cancel; gauge này **không phải** số câu lệnh còn chạy tại server. Muốn đo physical work, cần driver hook/server-side metrics.

### 4.2. Little's Law như một phép kiểm tra

Khi hệ tương đối ổn định:

\[
L \approx \lambda W
\]

Trong đó:

- \(L\): số operations in-flight trung bình.
- \(\lambda\): tốc độ hoàn thành/đến ổn định, operations/giây.
- \(W\): thời gian nằm trong hệ, giây.

Nếu API có 200 logical DB operations/s và W trung bình 0,1 s, in-flight trung bình ước lượng khoảng 20. Nếu timeout làm W tăng tới 1 s ở cùng throughput, in-flight có thể tăng khoảng 200. Đây là một **heuristic quan sát**, không thay đo thực tế khi hệ chưa ổn định, có queue bỏ yêu cầu, hoặc sampling khác phạm vi.

### 4.3. Đừng nhầm active HTTP với pending driver work

Nếu Redis client timeout sau 500 ms rồi fallback sang MongoDB, **logical Redis operation** có thể đã kết thúc ở tầng ứng dụng, nhưng command đã gửi có thể còn tồn tại trong client/server queue tùy cancellation semantics. Khi điều tra overload, cần metrics tại **application, driver và server** để biết việc nào thật sự đã được hủy.

## 5. Timeout: phải gắn tên tầng và deadline

“Timeout tăng” chưa đủ để kết luận database lỗi. Các tầng có thể có thời hạn độc lập:

| Timeout | Bắt đầu đếm từ đâu? | Điều được báo | Có dừng server query không? |
| --- | --- | --- | --- |
| **DNS/connect timeout** | Thiết lập kết nối/host | Không kết nối kịp | Chưa chắc đã có query |
| **TLS/auth handshake timeout** | Khởi tạo transport/auth | Không hoàn tất kết nối | Thường chưa chạy query |
| **Pool checkout/acquire timeout** | Bắt đầu chờ connection | Không lấy được connection | Thường chưa gửi command |
| **Socket/read timeout** | Chờ dữ liệu trên socket theo driver semantics | Không nhận kết quả kịp | Tùy driver/protocol |
| **Driver command/request timeout** | Driver gửi/schedule operation | Operation vượt timeout | Không tự là rollback |
| **Server execution limit** | Server xử lý query | Query vượt giới hạn server | Phụ thuộc engine/method và tính năng |
| **Application/Reactive timeout** | Subscription hoặc logical operation | Caller ngừng chờ tín hiệu | Cancel upstream không bảo đảm server ngừng |
| **Gateway/HTTP deadline** | Request từ người dùng | Gateway trả 504/đóng kết nối | Work backend có thể tiếp tục |

### 5.1. Deadline budget: đặt theo thứ tự hợp lý

Ví dụ cho một request đọc:

~~~text
HTTP end-to-end deadline       2.0 s
MongoDB logical operation      1.2 s
MongoDB pool acquisition       0.2 s
MongoDB server query target    <= 0.7 s
Budget cho serialization,
fallback, network và cleanup   phần thời gian còn lại
~~~

Những con số này là **giả định minh họa**; không thể cộng cứng mọi timeout nếu các bước chồng lấp nhau. Nên dùng một **deadline tuyệt đối hoặc remaining-time budget** ở mỗi tầng để tránh:

~~~text
Gateway 2 s
  -> App retry 3 attempts
       -> mỗi DB attempt timeout 2 s
=> API đã trả timeout, nhưng backend còn cố làm việc.
~~~

### 5.2. Phân loại timeout thay vì gộp tất cả vào “DB timeout”

Một pool checkout timeout là **thiếu slot connection**; một query execution timeout có thể là **truy vấn tốn tài nguyên**; một application timeout là **deadline logic**. Cần tag **timeout_stage** hoặc **error_kind** hữu hạn, ví dụ:

~~~text
stage = connect | acquire | command | server | application | gateway
kind  = timeout | unavailable | throttled | auth | validation | conflict
~~~

Không để mọi exception có chữ “timeout” trở thành **retryable**. Phân loại theo exception types/codes của driver, operation semantics, idempotency và khả năng backend đã commit.

### 5.3. Timeout trên write có kết quả không xác định

Một update đã được MongoDB/Neo4j/Cassandra hoặc Redis xử lý nhưng response bị mất. Khi caller thấy timeout, **không thể mặc định kết luận write chưa xảy ra**. Nếu retry lệnh như INCR hoặc tạo đơn hàng không có idempotency key, có thể nhân side effect. Metrics nên phân biệt **known failure**, **timeout/unknown outcome**, **confirmed success** ở đúng tầng.

**Timeout không phải rollback.** Trước khi retry một write, phải dùng idempotent operation ID, conditional update/version hoặc quy trình reconciliation phù hợp engine.

## 6. Retry: đo cả lần thử đầu tiên và số lần thử bổ sung

Một hệ thống có thể retry tại nhiều tầng:

~~~mermaid
flowchart TD
    A["Một logical HTTP request"] --> B["Application retry: tối đa 3 attempts"]
    B --> C["Driver request attempt"]
    C --> D{"Driver có retry/failover?"}
    D -- "Có" --> E["Thêm physical attempt"]
    D -- "Không" --> F["Một physical attempt"]
    E --> G["DB server"]
    F --> G
~~~

Nếu application cho phép **3 attempts tổng**, và driver có thể tạo **2 physical attempts cho mỗi app attempt**, một logical request **có thể** tạo tới 6 physical attempts trong tình huống giả định này. Không nhất thiết lúc nào cũng như vậy; còn phụ thuộc điều kiện retry, driver/server topology và cancellation. Chính vì thế, metrics ở **mỗi tầng** là điều kiện để hiểu retry amplification.

### 6.1. Ba số đo không thể thay thế nhau

| Metric | Khi tăng | Câu hỏi |
| --- | --- | --- |
| **logical_operations_total** | Khi bắt đầu một thao tác nghiệp vụ | Có bao nhiêu thao tác người dùng yêu cầu? |
| **db_attempts_total** | Mỗi lần driver/application thật sự thử một request theo hook đã chọn | Hệ tạo bao nhiêu lần thử? |
| **retry_attempts_total** | Từ lần thử thứ hai trở đi tại một tầng cụ thể | Tầng nào đang retry? |

Tỷ lệ tham khảo:

\[
\text{attempt amplification} =
\frac{\text{physical attempts}}{\text{logical operations}}
\]

Nếu một logical operation thường chỉ cần một physical command, tỷ lệ nền gần 1. Nhưng với một operation thiết kế đọc nhiều pages, chạy nhiều queries hoặc scatter/gather theo nhiều nodes, **amplification lớn hơn 1 là bình thường**; không dùng công thức ấy để gọi mọi attempt bổ sung là retry. Nên đo thêm **attempts per driver command**, **retry attempts by reason** và **command count per logical request**.

### 6.2. Retry rate phải có mẫu số chính xác

~~~text
100 logical reads
  90 đọc thành công trong 1 attempt
   8 đọc thành công trong 2 attempts
   2 thất bại sau 3 attempts

Logical operations:         100
Physical attempts:         90 + 16 + 6 = 112
Retry attempts bổ sung:    12
Logical failures:           2
~~~

Ở đây:

- **Logical error rate** = 2/100 = 2%.
- **Extra retry attempts per logical operation** = 12/100 = 0,12.
- **Attempts per logical operation** = 112/100 = 1,12.
- **Tỷ lệ attempts là retry** = 12/112 ≈ 10,7%.

Các tỷ lệ nói về các hiện tượng khác nhau. Nếu dashboard chỉ hiển thị **2% HTTP error**, bạn có thể bỏ qua sự gia tăng 12% physical load ở database và retry latency làm chậm phần còn lại.

### 6.3. Chính sách retry cần giới hạn

Cho các operations phù hợp, cân nhắc:

- **Max attempts**, không retry vô hạn.
- **Exponential backoff** và jitter để tránh các instances retry đồng loạt.
- **Deadline tổng**; không để retry tràn quá thời gian người dùng chờ.
- **Retry budget** hoặc rate limit riêng để giảm storm khi backend down.
- Chỉ retry các **transient errors** được driver/operation contract cho phép.
- **Idempotency** cho writes, đặc biệt khi timeout có unknown outcome.
- Tránh retry lồng nhau mà không biết driver/SDK đã tự retry.
- Khi bị throttling, tôn trọng rate-limit feedback và circuit breaker/admission control.

### 6.4. Metrics retry cần có lý do, nhưng không chứa secrets

Tags hữu hạn có thể dùng:

~~~text
db_system      mongodb | redis | cassandra | neo4j
operation      course_read | course_update | graph_lookup
retry_layer    application | driver
retry_reason   timeout | unavailable | throttled | topology | transient
outcome        success | error | cancel
~~~

Không tạo tag **exception_message**, **raw_cql**, **collection per tenant**, **redis_key**, **courseId**, **userId**, **traceId** hoặc **full URL** cho counters/histograms: cardinality có thể tăng không giới hạn và làm lộ dữ liệu. Những chi tiết cần điều tra có thể nằm ở **traces/logs có quyền truy cập và sampling** thích hợp.

### 6.5. Retry storm: vòng phản hồi dương

~~~mermaid
flowchart LR
    A["DB latency cao"] --> B["Timeout nhiều hơn"]
    B --> C["App/driver retry tăng"]
    C --> D["Operations in-flight tăng"]
    D --> E["Pool/DB queue tăng"]
    E --> A
~~~

Một hệ thống chịu tải không thể tự chữa chỉ bằng tăng maxAttempts. Khi backend đã bão hòa, retry làm **lưu lượng thực tăng**. Giảm số attempts, áp budget, giãn backoff, giới hạn concurrency và phát hiện chính xác nguyên nhân gốc có thể hiệu quả hơn.

## 7. Metric inventory: đặt tên, đơn vị và trách nhiệm

Trước khi thêm dashboard, định nghĩa một **metric contract** để tránh mỗi service hiểu một từ theo cách khác nhau.

| Metric đề xuất (tên khái niệm) | Loại | Unit | Ghi khi nào / nguồn |
| --- | --- | --- | --- |
| **app.db.operations** | Counter | operations | Một logical DB operation bắt đầu |
| **app.db.operation.duration** | Timer | seconds | Từ subscribe/start tới terminal |
| **app.db.operations.inflight** | Gauge | operations | Logical operations chưa terminal |
| **app.db.operation.errors** | Counter | errors | Logical operation kết thúc lỗi |
| **app.db.operation.canceled** | Counter | cancellations | Downstream cancel |
| **app.db.operation.timeouts** | Counter | timeouts | Timeout xác định theo tầng |
| **app.db.attempts** | Counter | attempts | Mỗi attempt tại tầng đã định nghĩa |
| **app.db.retry.attempts** | Counter | retries | Retry attempts thực sự khởi chạy |
| **app.db.retry.backoff** | Timer | seconds | Thời gian chờ giữa attempts |
| **app.db.pool.connections** | Gauge | connections | Open/idle/in-use theo driver |
| **app.db.pool.pending** | Gauge | waiters | Acquire/checkout pending |
| **app.db.pool.acquire.duration** | Timer | seconds | Checkout wait của pool |
| **app.db.command.duration** | Timer | seconds | Command duration ở driver hook |
| **app.db.connection.failures** | Counter | failures | Thiết lập/acquire connection lỗi |

**Đây là tên chuẩn hóa ở application layer**, không khẳng định driver MongoDB/Redis/Cassandra/Neo4j tự xuất ra đúng tên như vậy. Có thể giữ native driver metrics và ánh xạ sang dashboard chung bằng recording rules. Luôn ghi rõ nguồn nào là **real driver hook**, nguồn nào là **ước lượng tại application**; không dựng một gauge “active connections” bằng số HTTP requests.

### 7.1. Labels ở mức nào?

Mẫu nhãn hữu hạn:

~~~text
service      course-api | recommendation-worker
environment  prod | staging
db_system    mongodb | redis | cassandra | neo4j
operation    read_by_id | list_by_tenant | update_course
pool         mongo-primary | redis-cache | cassandra-local
outcome      success | error | cancel
timeout_stage acquire | command | application
~~~

Labels **pool** và **operation** phải đến từ một allowlist do backend định nghĩa, không sinh tự động từ connection IDs hoặc query text. Theo dõi per-node/host cần cân nhắc cardinality của topology labels; IP/node IDs có thể thay đổi trong Kubernetes và gây churn. Không dùng raw tenant ID làm metric label trừ khi có quyết định quản trị cardinality và quyền dữ liệu rất rõ.

### 7.2. Tổng quan metric pipeline

~~~mermaid
flowchart LR
    A["Java app: Micrometer / Actuator"] --> E["Prometheus hoặc metric backend"]
    B["Driver hooks / connection pool"] --> A
    C["DB server metrics/JMX/INFO"] --> E
    D["OpenTelemetry traces/logs"] --> F["Trace/log backend"]
    E --> G["Dashboard + Alerts"]
    F --> G
~~~

**Không nhất thiết phải dùng đúng Prometheus/Grafana/OpenTelemetry**: bài áp dụng cho các hệ metrics/tracing khác, miễn là có semantic contract tương đương. Ở môi trường managed database, một số chỉ số server chỉ có qua cloud monitoring; ở môi trường on-prem có thể thu từ exporter/JMX/INFO.

## 8. Java Micrometer: đếm logical in-flight đúng lifecycle

Ví dụ dưới dùng **Micrometer MeterRegistry** và **Project Reactor**, minh họa một scope có thể đưa vào repository adapter. Mục tiêu không phải “đếm connection” mà là đếm **logical DB operations đang sống** đúng thời điểm subscription/terminal.

~~~java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import reactor.core.publisher.Mono;
import reactor.core.publisher.SignalType;

import java.util.Objects;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.Supplier;

public final class DbOperationObserver {
    private final AtomicInteger inflight = new AtomicInteger();
    private final Counter started;
    private final Counter failures;
    private final Counter canceled;
    private final Counter completed;
    private final Timer duration;

    public DbOperationObserver(
            MeterRegistry registry,
            String dbSystem,
            String operation) {

        // dbSystem và operation phải đến từ allowlist do code định nghĩa.
        started = Counter.builder("app.db.operations")
            .tags("db_system", dbSystem,
                  "operation", operation)
            .register(registry);

        failures = Counter.builder("app.db.operation.errors")
            .tags("db_system", dbSystem,
                  "operation", operation)
            .register(registry);

        canceled = Counter.builder("app.db.operation.canceled")
            .tags("db_system", dbSystem,
                  "operation", operation)
            .register(registry);

        completed = Counter.builder("app.db.operation.completed")
            .tags("db_system", dbSystem,
                  "operation", operation)
            .register(registry);

        duration = Timer.builder("app.db.operation.duration")
            .tags("db_system", dbSystem,
                  "operation", operation)
            .register(registry);

        Gauge.builder(
                "app.db.operations.inflight",
                inflight, AtomicInteger::get)
            .tags("db_system", dbSystem,
                  "operation", operation)
            .strongReference(true)
            .register(registry);
    }

    public <T> Mono<T> observe(
            Supplier<Mono<T>> sourceFactory) {
        return Mono.defer(() -> {
            long startNanos = System.nanoTime();
            started.increment();
            inflight.incrementAndGet();

            Mono<T> source;
            try {
                source = Objects.requireNonNull(
                    sourceFactory.get(),
                    "sourceFactory returned null");
            } catch (Throwable error) {
                source = Mono.error(error);
            }

            return source
                .doFinally(signal -> {
                    duration.record(
                        System.nanoTime() - startNanos,
                        TimeUnit.NANOSECONDS);

                    switch (signal) {
                        case ON_COMPLETE -> completed.increment();
                        case ON_ERROR -> failures.increment();
                        case CANCEL -> canceled.increment();
                        default -> { }
                    }

                    inflight.decrementAndGet();
                });
        });
    }
}
~~~

### 8.1. Vì sao dùng Mono.defer?

**Mono** có thể được tạo sớm nhưng chỉ được subscribe về sau. Đếm in-flight ở lúc assembly sẽ làm gauge tăng mà không giảm nếu không có subscription. **Mono.defer** đưa sự kiện *start* tới lúc subscribe, gọi **sourceFactory** khi cần và phát tín hiệu đúng lifecycle. Nếu sourceFactory ném lỗi đồng bộ, ví dụ chuyển nó thành Mono.error để **doFinally** vẫn giảm gauge.

Ví dụ sử dụng với native async Mongo/Redis:

~~~java
Mono<Course> observed = courseObserver.observe(
    () -> reactiveCourseRepository.find(tenantId, courseId)
);
~~~

**courseObserver** là singleton/app-scoped instrument tương ứng operation allowlisted; không khởi tạo Counter/Gauge mới theo từng request. **ReactiveCourseRepository.find** phải thật sự non-blocking hoặc có cách offload đúng; instrumentation **không sửa lời gọi blocking**.

### 8.2. Cần cảnh giác về ý nghĩa của cancel

**doFinally(CANCEL)** làm logical in-flight giảm theo Reactor signal, nhưng nếu nó bọc **Mono.fromCallable(syncMongoCall).subscribeOn(boundedElastic)** thì worker có thể vẫn chờ socket, hoặc server query vẫn chạy. Một gauge app-level không thể thay driver-level active commands và server execution metrics.

### 8.3. Tránh đếm hai lần

Giả sử:

~~~java
Mono<Course> result = observer.observe(
    () -> mongoReactive.find(tenantId, courseId)
        .retryWhen(retryPolicy)
);
~~~

**observer** nằm ngoài retry policy nên một subscription của logical operation được đếm một lần, dù retry thực hiện nhiều subscriptions của nguồn bên trong. Nếu đặt observer **bên trong nguồn được retry**, counter started có thể tăng mỗi attempt — vẫn có thể hợp lý nếu tên metric là **attempts**, nhưng không còn là logical operations.

**Không dùng app.db.operations để đại diện đồng thời cho cả logical calls và driver physical attempts**. Định nghĩa riêng để dashboard không tự mâu thuẫn.

### 8.4. Không tạo metric series theo mọi course ID

Sai:

~~~java
Counter.builder("app.db.reads")
    .tag("courseId", courseId)
    .register(registry)
    .increment();
~~~

Một triệu khóa học có thể tạo hàng triệu time series, gây tốn memory ở Java/metric backend và lộ metadata. Thay **courseId** bằng **operation="course_read"** có cardinality thấp; giữ courseId ở trace/log đã sanitize và có quyền truy cập phù hợp, nếu cần.

## 9. Java Reactor: đếm attempt, timeout và retry ở đúng vị trí

Nếu dùng Spring WebFlux và Reactor, cần chú ý sự khác nhau giữa **Publisher assembly** và **subscription**. Một câu lệnh MongoDB/Redis có thể chỉ được gửi khi subscribe; **retryWhen** thường resubscribe nguồn khi có lỗi. Đếm đúng tầng là một vấn đề thiết kế.

### 9.1. Một pipeline có logical metric và attempt metric tách biệt

~~~java
import io.micrometer.core.instrument.Counter;
import reactor.core.publisher.Mono;
import reactor.util.retry.Retry;

import java.time.Duration;

public final class ObservedCourseReader {
    private final ReactiveCourseRepository repository;
    private final DbOperationObserver logicalObserver;
    private final Counter applicationAttempts;
    private final Counter applicationRetries;

    public ObservedCourseReader(
            ReactiveCourseRepository repository,
            DbOperationObserver logicalObserver,
            Counter applicationAttempts,
            Counter applicationRetries) {
        this.repository = repository;
        this.logicalObserver = logicalObserver;
        this.applicationAttempts = applicationAttempts;
        this.applicationRetries = applicationRetries;
    }

    public Mono<Course> find(String tenantId, String courseId) {
        return logicalObserver.observe(() ->
            Mono.defer(() -> {
                    applicationAttempts.increment();
                    return repository.find(tenantId, courseId);
                })
                .retryWhen(
                    Retry.backoff(2, Duration.ofMillis(100))
                        .maxBackoff(Duration.ofMillis(800))
                        .jitter(0.5)
                        .filter(this::isRetryableReadError)
                        .doBeforeRetry(signal ->
                            applicationRetries.increment())
                )
                .timeout(Duration.ofSeconds(1))
        );
    }

    private boolean isRetryableReadError(Throwable error) {
        // Minh họa: production phải phân loại theo driver/version.
        return error instanceof TransientStorageFailure;
    }
}
~~~

Các kiểu **Course, ReactiveCourseRepository, TransientStorageFailure** là abstractions do ứng dụng định nghĩa. **applicationAttempts** đếm subscription tới lời gọi repository trong phạm vi retry ở đây, còn **applicationRetries** đếm retry decision. Nếu factory có side effects eager hoặc driver tự retry ở dưới, **đó vẫn chưa phải số physical attempts**. Cần driver hooks để đếm physical command attempts. Timeout đặt sau retry áp một deadline cho **logical chain** theo semantics Reactor; phải phối hợp với driver timeout và remaining deadline.

**Chú ý:** **doBeforeRetry** đếm quyết định chuẩn bị retry, không phải chứng cứ network attempt mới đã được thực thi. Nếu cancel trong backoff, số retries dự định và số attempts thực tế có thể lệch. Vì vậy tên metric và định nghĩa ranh giới phải phản ánh chính xác điều được đo.

### 9.2. Attempt khác retry event

Nếu source được subscribe một lần thành công:

~~~text
applicationAttempts = 1
applicationRetries  = 0
~~~

Nếu lỗi transient sau lần đầu và được thử lại thành công:

~~~text
applicationAttempts = 2
applicationRetries  = 1
~~~

Nhưng driver có thể tự retry bên dưới, hoặc một read có nhiều network requests để fetch pages. Không lấy applicationAttempts làm số MongoDB commands thật nếu chưa đo ở driver layer.

### 9.3. Mono.fromFuture cần được tạo lazy

Ví dụ Java async client:

~~~java
Mono<String> readAsync() {
    return Mono.defer(() ->
        Mono.fromCompletionStage(
            redisAsyncCommands.get("course:org-42:100")));
}
~~~

Đây là fragment giả định **redisAsyncCommands** đã được khởi tạo. Tạo future trước Mono.defer có thể **gửi lệnh trước subscription**; instrumentation ngoài chain khi đó không bao phủ toàn bộ thời gian thực hiện. Với **cold reactive API** nhận Publisher, xác minh lệnh thật được gửi ở subscribe hay ngay khi gọi method. **Đừng gọi Future.join()/get()** trên event loop để “đo duration” của future.

### 9.4. Phân loại lỗi bằng API thực của driver

Không dùng:

~~~java
boolean retryable(Throwable error) {
    return error.getMessage().contains("timeout");
}
~~~

Exception message có thể đổi ngôn ngữ/version, chứa thông tin nhạy cảm hoặc không phản ánh commit outcome. Thay bằng một **error taxonomy layer** dùng exception type/code, operation semantics và idempotency:

~~~text
NOT_FOUND         -> không retry
VALIDATION        -> không retry
UNAUTHORIZED      -> không retry; điều tra security
CONFLICT          -> application policy; không mù quáng retry
POOL_ACQUIRE      -> kiểm tra queue/capacity, retry có giới hạn
CONNECTION_LOST   -> transient có điều kiện
DRIVER_TIMEOUT    -> read có thể retry, write cần unknown outcome handling
SERVER_THROTTLED  -> backoff + budget + hạn mức
UNKNOWN_COMMIT    -> reconcile / idempotency key
~~~

Không phải mọi **read** đều retry-safe: một read có side effect phụ hoặc không idempotent access logging bên trong cũng cần được xem lại.

## 10. MongoDB Java Driver: command events và connection-pool events

MongoDB Java Driver cung cấp các hooks theo dõi **commands** và **connection pool**; API cụ thể có thể khác theo driver major version. Chọn driver synchronous hoặc Reactive Streams phù hợp ứng dụng và kiểm tra instrumentation có được đăng ký cho **client thực đang dùng**.

### 10.1. Hai loại listener phục vụ hai câu hỏi khác nhau

| Hook/nguồn | Dùng để đo | Không dùng để đo |
| --- | --- | --- |
| **CommandListener** | Command started/succeeded/failed, name, duration từ driver event | Số logical HTTP requests |
| **ConnectionPoolListener** | Connection created/ready/closed/checked-out/checked-in, checkout failure và wait theo events | Thời gian chạy server query |
| **MongoDB serverStatus/metrics** | Server connections, opcounters, cursors, waits, query behavior theo quyền/config | Callbacks Java nào đã timeout |
| **Slow query/profiler/explain** | Query plan và command tốn tài nguyên | Toàn bộ load nếu chỉ xem mẫu slow |

Ví dụ wiring tổng quát:

~~~java
import com.mongodb.ConnectionString;
import com.mongodb.MongoClientSettings;
import com.mongodb.event.CommandListener;
import com.mongodb.event.ConnectionPoolListener;

MongoClientSettings settings =
    MongoClientSettings.builder()
        .applyConnectionString(new ConnectionString(mongoUri))
        .addCommandListener(commandListener)
        .applyToConnectionPoolSettings(pool ->
            pool.addConnectionPoolListener(poolListener))
        .build();
~~~

**mongoUri**, **commandListener** và **poolListener** là các đối tượng được cấu hình trước. Chỉ minh họa cách cài hooks; cần đảm bảo đúng overload và phiên bản driver đang dùng. Không tạo một MongoClient mới cho mỗi HTTP request.

### 10.2. Ví dụ CommandListener đo duration theo loại command

~~~java
import com.mongodb.event.CommandListener;
import com.mongodb.event.CommandStartedEvent;
import com.mongodb.event.CommandSucceededEvent;
import com.mongodb.event.CommandFailedEvent;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;

import java.util.concurrent.TimeUnit;

final class MongoCommandMetrics implements CommandListener {
    private final MeterRegistry registry;

    MongoCommandMetrics(MeterRegistry registry) {
        this.registry = registry;
    }

    @Override
    public void commandStarted(CommandStartedEvent event) {
        // Đếm command attempts nếu đúng semantics của hook.
        registry.counter(
            "app.db.command.attempts",
            "db_system", "mongodb",
            "command", normalize(event.getCommandName()))
            .increment();
    }

    @Override
    public void commandSucceeded(CommandSucceededEvent event) {
        Timer.builder("app.db.command.duration")
            .tags("db_system", "mongodb",
                  "command", normalize(event.getCommandName()),
                  "outcome", "success")
            .register(registry)
            .record(
                event.getElapsedTime(TimeUnit.NANOSECONDS),
                TimeUnit.NANOSECONDS);
    }

    @Override
    public void commandFailed(CommandFailedEvent event) {
        Timer.builder("app.db.command.duration")
            .tags("db_system", "mongodb",
                  "command", normalize(event.getCommandName()),
                  "outcome", "error")
            .register(registry)
            .record(
                event.getElapsedTime(TimeUnit.NANOSECONDS),
                TimeUnit.NANOSECONDS);
    }

    private String normalize(String name) {
        return switch (name) {
            case "find", "aggregate", "insert",
                 "update", "delete", "getMore",
                 "commitTransaction", "abortTransaction" -> name;
            default -> "other";
        };
    }
}
~~~

**Tính chính xác cần kiểm thử theo driver version:** callback command events có thể bao gồm lệnh phụ/metadata, và retryable write/read có thể tạo thêm command attempt. **getMore** là command riêng cho cursor. Đếm commandStarted không bằng HTTP request count hoặc số documents đã đọc. Không log **event.getCommand()** vì command có thể chứa filters, access tokens, PII, BSON lớn hoặc dữ liệu nhiều tenant. **Timer creation/registration trong callback** phải có tag cardinality thấp và chi phí thấp; tốt hơn có thể cache các meters cho tập command names hữu hạn ở startup.

### 10.3. Pool events: đo cả acquire wait, không chỉ connection count

Các sự kiện cần quan sát (tên chính xác và khả năng API tùy phiên bản):

~~~text
connectionPoolCreated/Ready/Closed
connectionCreated/Ready/Closed
connectionCheckOutStarted
connectionCheckedOut
connectionCheckedIn
connectionCheckOutFailed
~~~

Thiết kế metrics:

- **open connections**: điều chỉnh khi connection thực sự sẵn sàng/đóng, xét trạng thái pools.
- **checked-out connections**: tăng khi checkout thành công, giảm khi checkin; reset khi pool bị cleared/closed theo semantics.
- **checkout wait**: thời gian từ bắt đầu xin connection đến checked-out hoặc thất bại; cần correlation phù hợp và tránh memory leak khi checkout không hoàn tất.
- **pending checkout**: số lượt đang chờ, có thể ước lượng từ checkout started/terminal events nếu thiếu native gauge, nhưng phải cân bằng callbacks và pool reset.
- **connection churn**: số connections created/closed mỗi phút, tách idle expiry khỏi failures.
- **per-server pool**: pool có thể tồn tại theo host/node; không gộp sai thành số tổng toàn cluster.

**Không dùng listener event counts làm một snapshot pool tuyệt đối nếu đã bỏ lỡ events, listener đăng ký muộn, pool reset hoặc metric bị restart**. Khi có native pool gauges đáng tin, ưu tiên; còn event-derived gauges cần reset/reconciliation đúng.

### 10.4. Khi nào nghi Mongo pool bão hòa?

~~~text
Mongo p95 command duration:       25 ms
Mongo p95 checkout wait:        500 ms
Mongo pending checkout:        tăng liên tục
Mongo checked-out/max:         95-100%
HTTP p99:                      tăng
~~~

Khả năng cao vấn đề nằm ở connection pool contention, quá nhiều concurrency, cursor/transaction lâu hoặc pool sizing — **không tự kết luận query không có index**. Ngược lại, nếu checkout 2 ms nhưng command 3 s, hãy xem query plan/index, aggregation cardinality, disk I/O, lock, shard hot spots và server load.

### 10.5. MongoDB đặc điểm cần thêm dashboard

- **getMore/cursor**: batch size, số active cursors, cursor lifetime và số getMore mỗi logical query.
- **Transaction**: duration, retries/commit unknown outcome và checked-out duration.
- **Server selection**: topology/failover, lỗi chọn host, latency tới primary/secondary.
- **Write concern/read concern**: thay đổi consistency requirement có thể làm command latency khác.
- **Sharded cluster**: đo per-router/per-shard khi hợp lý, tránh chỉ nhìn một average.
- **Slow commands**: xem query shape đã redacted, explain plan, index usage và scanned/returned ratio.

## 11. Redis: một connection có thể mang rất nhiều lệnh

**Redis** có hai cách triển khai Java phổ biến: **Jedis** với nhiều API synchronous và **Lettuce** hỗ trợ sync/async/reactive interfaces. Cùng là Redis, việc đo connections phải phản ánh client implementation.

### 11.1. Lettuce multiplexing/pipelining

Một **StatefulRedisConnection** của Lettuce có thể phối hợp nhiều commands mà không mượn một socket riêng cho mỗi GET. Ví dụ:

~~~text
Open Redis connections:        2
Commands queued/in-flight:   500
Command latency p99:         900 ms
Timeouts/s:                  60
~~~

Hai connections không chứng minh Redis client ít tải. Phải đo **command pending/queue depth, command throughput, latency percentiles, timeouts và reconnect**. Đừng áp công thức “active connections ≈ active requests” của blocking JDBC pool cho một async Redis transport có multiplexing.

### 11.2. Lettuce metrics theo phiên bản

Lettuce có cơ chế command latency collection/metrics và ClientResources integration tùy version. Khi triển khai, kiểm tra:

- Có bật command latency collector không, độ phân giải và overhead?
- Metrics được xuất theo command type/node hay đang bị trộn?
- Có đo queue/pending commands riêng không?
- Có timeout của client, latency trên socket và reconnect counters không?
- Auto-reconnect có làm lệnh tồn đọng/đợi lâu hơn deadline logic không?
- Tác vụ callback/JSON decoding có chặn Netty event loop của client không?

**Async RedisFuture hoàn thành không có nghĩa cùng một Redis connection đã idle**, vì các commands khác có thể đang in-flight. Không dùng **Future.join()** trên event loop để tính duration: như vậy tự tạo blocking và làm phép đo sai.

### 11.3. Jedis pool

Với Jedis dùng connection pool, nên lấy các chỉ số từ underlying pool abstraction:

~~~text
maxTotal
numActive
numIdle
numWaiters
borrow wait duration
borrow timeout/failure
returned/destroyed objects
~~~

Tên accessor và integration khác theo Jedis/Commons Pool version. Một **Jedis connection được mượn** cho lời gọi blocking thường có semantics khác Lettuce async commands multiplexed. Nếu ứng dụng tạo Jedis client trực tiếp theo mỗi request, xem thêm **TCP churn**, handshake và số connections trên Redis server.

### 11.4. Redis server-side INFO và slow operations

Công cụ quan sát Redis theo quyền/cấu hình:

~~~text
INFO clients        connected_clients, blocked_clients, ...
INFO stats          instantaneous_ops_per_sec, rejected_connections, ...
INFO memory         used_memory, evictions, ...
INFO commandstats   calls và thời gian theo lệnh
SLOWLOG GET         các command vượt ngưỡng slowlog
LATENCY LATEST      các latency spikes được theo dõi
~~~

Các tên fields/chỉ số có thể khác theo Redis version. **blocked_clients** trên Redis server thường chỉ những clients đang chờ **blocking Redis commands** như BLPOP/XREAD BLOCK theo semantics, **không phải số Java threads đang block do GET**. **SLOWLOG** chủ yếu đo thời gian thực thi lệnh trên server theo ngưỡng cấu hình, không trực tiếp bao gồm toàn bộ network time/pool queue/client serialization.

**Tránh dùng Redis MONITOR trong production như một metric source liên tục**: nó có overhead lớn và có thể lộ commands/keys/values. Sử dụng INFO, metrics collectors và sampling có kiểm soát thay thế.

### 11.5. Redis Cluster: node-level và hot keys

Nếu chỉ có average Redis latency toàn cluster, một hash slot hoặc node quá tải có thể bị che. Xem:

- Latency/timeout per node và command type (khống chế cardinality).
- MOVED/ASK redirects, topology refresh/reconnect khi liên quan.
- Hot keys, payload size, Lua script duration, transaction/pipeline queue.
- Memory pressure, eviction, persistence/failover events.
- Retry amplification khi cluster chuyển vai hoặc network chập chờn.

Không lưu Redis key raw vào metric label. Với multi-tenant keyspace, quan sát per-tenant usage cần cơ chế bảo vệ cardinality và quyền dữ liệu.

## 12. Cassandra Java Driver: đo theo node, streams và trang dữ liệu

Trong Cassandra Java Driver 4.x, một **CqlSession** là entrypoint quản lý kết nối tới nhiều nodes. Mỗi connection có thể gửi nhiều concurrent CQL requests bằng protocol stream IDs. Vì vậy:

~~~text
open connections per node       không bằng in-flight CQL requests
client request started          có thể tạo thêm speculative execution
executeAsync first page         chưa phải toàn bộ rows của query
timeout at client               không xác nhận write chưa thành công
~~~

### 12.1. Các lớp metric cần phân biệt

| Lớp | Quan sát | Ý nghĩa |
| --- | --- | --- |
| **Session/topology** | connected/available nodes, node status | Khả năng chọn coordinator |
| **Pool per node** | open connections, available request slots/streams, in-flight | Năng lực thực thi song song theo host |
| **CQL request** | started/completed, p95/p99, client timeout | Request logic ở driver |
| **Retries/speculative execution** | attempts, retries by reason, speculative attempts | Load phát sinh thêm |
| **Paging** | first-page latency, next-page fetches, page size | Thực tế đọc bao nhiêu trang |
| **Server** | read/write latency, dropped messages, pending tasks, compactions | Nút thắt server |
| **Query/data model** | partition hotness, tombstones, coordinator timeouts | Cost/query path sai |

**Tên native metrics và cách bật** phụ thuộc driver 4.x version, metric provider được đăng ký (Micrometer/Dropwizard/JMX tùy tích hợp) và cấu hình. Không sao chép nguyên một tên metric từ phiên bản khác rồi mặc định tồn tại.

### 12.2. Phân biệt client timeout và server timeout

Một request có thể:

- Bị **client request timeout** do thời gian tổng vượt driver deadline.
- Nhận **read timeout** hoặc **write timeout** từ coordinator Cassandra.
- Bị **overloaded/unavailable** khi replica/coordinator không đáp ứng consistency requirement.
- Trễ vì **pool request queue** hoặc **throttling/limiter** ở client.
- Thất bại ở một attempt, rồi driver retry sang coordinator khác.

Những trường hợp này cần error_kind riêng. Với **write timeout**, dữ liệu có thể đã đến một số replicas hoặc đã được thực hiện ở mức nào đó; retry tùy theo idempotence/consistency và driver retry policy, không coi timeout là một rollback toàn cluster.

### 12.3. Paging và đo độ trễ theo từng trang

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.AsyncResultSet;
import com.datastax.oss.driver.api.core.cql.SimpleStatement;
import reactor.core.publisher.Mono;

public Mono<AsyncResultSet> readFirstPage(
        CqlSession session,
        String tenantId) {
    SimpleStatement stmt = SimpleStatement.builder(
            "SELECT course_id, title FROM courses_by_tenant " +
            "WHERE tenant_id = ?")
        .addPositionalValue(tenantId)
        .setPageSize(100)
        .build();

    return Mono.defer(() ->
        Mono.fromCompletionStage(
            session.executeAsync(stmt)));
}
~~~

Đây là **method fragment** giả định bảng/partition phù hợp, session khởi tạo sẵn và tenant đã được authorize. **First-page latency** không bằng thời gian hoàn tất quét toàn bộ dataset. Nếu application tiếp tục gọi **AsyncResultSet.fetchNextPage()**, hãy đo **page count, bytes, fetch latency, cancellation, pending pages**. Một report chỉ đo executeAsync rồi báo “query 20 ms” trong khi export đọc 1.000 pages suốt 60 giây là sai phạm vi.

### 12.4. Speculative execution ảnh hưởng tải thực

Một số Cassandra driver configurations có thể thử gửi request tới coordinator khác khi lần đầu chậm nhằm giảm tail latency. Tính năng này **khác retry sau lỗi** và có thể tạo nhiều physical attempts đồng thời. Cần đo:

- Logical CQL request count.
- Retry attempts do lỗi và speculative execution attempts do chậm.
- Per-node in-flight/timeout/latency.
- Ảnh hưởng lên capacity và hot partitions.

Không bật speculative execution bừa bãi cho write không idempotent hoặc các thao tác không phù hợp. Kiểm tra chính xác driver behavior theo policy/statement idempotence và benchmark toàn cluster.

### 12.5. Server-side Cassandra metrics

Nguồn dữ liệu có thể là driver metrics, JMX/Prometheus exporter, hệ quản trị cluster hoặc công cụ chẩn đoán theo quyền:

~~~text
Client CQL request latency p95/p99
Coordinator read/write latency
Pending tasks / dropped messages
Compaction backlog, disk I/O, GC
Tombstones và large partitions
Connection errors / node unavailability
Consistency-related timeouts
~~~

**Client latency và coordinator/server latency có thể khác rất nhiều** vì pool wait, network, driver scheduling, serialization và paging. Đừng gộp một p99 theo nhiều loại CQL có chi phí rất khác nhau; phân theo các **query shapes allowlisted**, không theo full CQL string có biến tenant/user.

## 13. Neo4j Java Driver: pool acquisition và query/transaction lifetime

Neo4j cho phép truy vấn graph, nơi query time có thể bị chi phối bởi traversal depth, fan-out, cardinality và transaction lifecycle. Cần tách:

~~~text
Driver connection acquisition
  -> session/transaction start
  -> Cypher RUN
  -> result consumption / streaming
  -> commit/rollback
  -> session/transaction cleanup
~~~

Một Cypher query có thể trả first record nhanh nhưng **toàn bộ result streaming** kéo dài, làm connection/transaction tiếp tục bị giữ theo semantics driver. Chỉ đo thời gian method **run()** có thể bỏ sót phần tiêu thụ result.

### 13.1. Các chỉ số quan trọng

| Metric | Cần nêu ranh giới |
| --- | --- |
| **Pool acquired/in-use** | Connection đang được mượn theo Neo4j driver |
| **Pool acquisition wait** | Chờ tìm connection phù hợp với server/role |
| **Connection creation/failure** | Network/auth/TLS/routing issues |
| **Session active** | Sessions đang mở (không tự bằng socket count) |
| **Transaction active/duration** | Từ bắt đầu tới commit/rollback/close |
| **Cypher run latency** | Gửi query tới lúc có kết quả ban đầu theo API |
| **Result consumption duration** | Từ kết quả đầu tới tiêu thụ hoàn tất |
| **Retries/transient failures** | Driver-managed transaction retries và attempts |
| **Timeout/cancel/rollback** | Kết quả logic và trạng thái transaction |

**Neo4j Java Driver có metrics/config API phụ thuộc major version.** Kiểm tra options và integration do bản driver đang dùng hỗ trợ; không giả định một API tên **driver.metrics()** tồn tại trên mọi phiên bản.

### 13.2. Ví dụ sync transaction: cần đo cả scope

~~~java
import org.neo4j.driver.Driver;
import org.neo4j.driver.Values;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;

public final class GraphCourseLookup {
    private final Driver driver;
    private final Timer fullTransactionDuration;

    public GraphCourseLookup(
            Driver driver, MeterRegistry registry) {
        this.driver = driver;
        this.fullTransactionDuration =
            Timer.builder("app.db.neo4j.lookup.duration")
                .tag("operation", "course_title_read")
                .register(registry);
    }

    public String readTitle(String tenantId, String courseId) {
        return fullTransactionDuration.record(() -> {
            try (var session = driver.session()) {
                return session.executeRead(tx ->
                    tx.run(
                        "MATCH (c:Course {tenantId:$tenant, " +
                        "courseId:$course}) " +
                        "RETURN c.title AS title",
                        Values.parameters(
                            "tenant", tenantId,
                            "course", courseId))
                    .single().get("title").asString());
            }
        });
    }
}
~~~

**Đây là synchronous Neo4j API.** Timer bao gồm thời gian tạo session, acquisition, transaction execution, lấy single result và cleanup trong code scope; kết quả null/not-found và exception handling cần thiết kế theo contract thực tế. **Tenant phải được authorize từ security boundary** trước khi gọi adapter. Trong WebFlux event loop, sync API phải được offload hoặc dùng native reactive/async API tương ứng.

### 13.3. Phân biệt retry của managed transaction

Neo4j managed transaction functions có thể được driver chạy lại khi gặp transient errors theo policy. Nếu callback chứa side effect bên ngoài Neo4j (gửi email, Redis INCR, publish event), callback có thể thực hiện nhiều lần. Metrics nên đếm:

- Logical application transaction.
- Driver transaction attempts (khi instrumentation hỗ trợ).
- Retry reason và attempt duration.
- Commit/rollback outcome.

Giữ callback transaction idempotent cho các side effects được phép hoặc chuyển external effects sang outbox/saga. **Một transaction timeout không chứng minh những external side effects trước đó chưa xảy ra.**

### 13.4. Khi pool thấp nhưng graph query chậm

Nếu acquisition wait thấp, open connections ổn định nhưng graph p99 rất cao, xem:

- Cypher **EXPLAIN/PROFILE** trên dữ liệu thử/production có kiểm soát.
- Index/constraints theo node lookup.
- Traversal depth, variable-length paths, cartesian products, fan-out.
- Result cardinality/streaming và transaction lifetime.
- CPU, heap/page cache, disk I/O và cluster leader routing.

Không mở rộng pool vô hạn để chữa query tự tạo hàng triệu paths.

## 14. Các kho khác: cùng metric contract, khác source

Module tập trung MongoDB, Redis, Cassandra và Neo4j, nhưng các tích hợp NoSQL khác có cấu trúc tương tự:

| Hệ | Quan sát quan trọng | Điểm khác biệt |
| --- | --- | --- |
| **DynamoDB AsyncClient** | SDK API latency, retry count, throttling, HTTP connection pools, capacity | Service-managed capacity/throttling, không quan sát pool server |
| **Elasticsearch/OpenSearch** | Client HTTP pool, in-flight searches, 429/rejections, search latency, shards, refresh lag | Query cost, search thread pools, aggregations, pagination |
| **MongoDB Atlas/managed** | Client pool + service metrics + server-side profiling khi được cấp | Quyền metrics server và tên chỉ số có thể phụ thuộc provider |
| **Redis managed** | Client-side command metrics, service CPU/memory/connections, evictions | Một số INFO/slowlog quyền bị giới hạn |

**Nếu không có quyền xem server metrics**, đừng bịa số pool/server utilization từ latency của client. Ghi rõ **observability gap** và bổ sung client-side signals, cloud provider metrics hoặc request instrumentation phù hợp.

## 15. Tracing: tách acquire, execute và retry trong một trace

Metrics cho biết **có vấn đề ở đâu trên diện rộng**; traces giúp đi theo **một request mẫu**:

~~~text
HTTP GET /courses/{id}                 1.6 s
  auth.check                            12 ms
  redis.get                             480 ms
     redis.command                      480 ms -> timeout
  mongo.find                             900 ms
     pool.acquire                       350 ms
     mongo.command(find)                 25 ms -> transient error
     retry.backoff                      120 ms
     mongo.command(find)                 40 ms -> success
  response.encode                       15 ms
~~~

Đây là **minh họa**; các durations không cần cộng thành đúng HTTP duration vì có thể có operations chồng lấp, span gaps và thời gian chờ/callback. Trace cho thấy lỗi có thể là **Redis timeout cộng Mongo pool wait và backoff**, không phải Mongo query chạy 900 ms.

### 15.1. Gắn thuộc tính tracing theo semantic conventions

Khi dùng OpenTelemetry (phiên bản semantic conventions phụ thuộc instrumentation), các attributes có thể gồm:

~~~text
service.name
db.system.name             (hoặc tên tương ứng theo semantic version)
db.operation.name
db.namespace
server.address             (có kiểm soát)
error.type
retry.attempt              (chỉ trong span/log, không thành metric label)
timeout.stage
trace_id / span_id         (trong context/log liên kết)
~~~

Không khẳng định mọi driver tự phát đúng tập attributes. Các conventions và built-in instrumentation có thể thay đổi theo phiên bản. Dùng **Micrometer Observation/OpenTelemetry bridge** hoặc javaagent theo stack đang sử dụng, đảm bảo không instrument trùng một operation rồi đếm latency hai lần.

### 15.2. Không ghi raw query/command payload

Một Mongo command có thể chứa email/tenantId; Redis key có thể để lộ user/session; Cypher parameters có thể chứa dữ liệu tài khoản. Trong traces/logs:

- Ghi **query shape/name** đã allowlist: read_course_by_id, courses_by_tenant.
- Có thể ghi **parameter count/size bucket** thay vì raw values.
- Mask/redact secrets, access tokens, user email, full document, PII.
- Hạn chế sampling/log volume và quyền xem traces.
- Không đưa **traceId/spanId/requestId** vào metric labels có cardinality cao.
- Nếu buộc log tenant để điều tra, dùng hashed/pseudonymized ID theo chính sách quyền.

### 15.3. Asynchronous spans và propagation

Trong Reactor/CompletableFuture, method có thể trả về trước khi I/O hoàn tất. Nếu tạo span rồi đóng ngay lúc trả **Mono**, duration sẽ đo **assembly** thay vì execution. Cần tạo/đóng span theo **subscription và terminal signal**, truyền context đúng qua scheduler, driver callbacks và cancellation. Dùng instrumentation có hỗ trợ async khi khả thi; với custom spans phải test no-leak và double-close.

### 15.4. Logs phải nêu rõ outcome

Một structured log:

~~~json
{
  "service": "course-api",
  "operation": "read_course_by_id",
  "dbSystem": "mongodb",
  "timeoutStage": "acquire",
  "outcome": "timeout",
  "attempt": 2,
  "elapsedMs": 480,
  "traceId": "sanitized-trace-id",
  "errorKind": "POOL_TIMEOUT"
}
~~~

Nội dung minh họa. TraceId thường là identifier ngẫu nhiên kỹ thuật và có thể được giữ trong hệ log có kiểm soát; ví dụ dùng chuỗi giả để tránh nhầm với một trace thực. Đừng log raw credentials, business IDs hoặc payload. Phân biệt **outcome của attempt** với **outcome cuối của logical request**.

## 16. Spring Boot Actuator và Prometheus: xuất số đo có kiểm soát

Trong một ứng dụng Spring Boot dùng Micrometer, tùy phiên bản/dependencies, Actuator và Prometheus registry có thể xuất các meters Java đã đăng ký. Một cấu hình minh họa:

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: "health,prometheus"
  metrics:
    distribution:
      percentiles-histogram:
        app.db.operation.duration: true
        app.db.command.duration: true
        app.db.pool.acquire.duration: true
~~~

Đây là **cấu hình tham khảo**, cần xác minh property names, registry, exporter và permission với Spring Boot/Micrometer version của dự án. Histograms cần được bật cho những timer phù hợp; nếu chỉ xuất **count/sum** mà không có bucket, không thể áp trực tiếp **histogram_quantile** trên bucket không tồn tại.

### 16.1. Bảo vệ metrics endpoint

Endpoint metrics có thể tiết lộ topology, service versions, hostnames, database pool names và tình trạng sự cố. Không mở **/actuator/prometheus** công khai trên Internet chỉ để tiện scrape. Cần:

- Network policy/ingress ACL/mTLS hoặc authentication phù hợp môi trường.
- Chỉ expose những Actuator endpoints cần thiết.
- Không xuất secrets trong tags/description/custom metrics.
- Giới hạn scrape interval và retention phù hợp.
- Kiểm tra số time series, heap usage và exporter overhead.
- Xác nhận metrics xuất đúng từ **mọi application instances**, không chỉ một pod.

### 16.2. Phân biệt rate, increase và gauge

Với counter **app_db_operations_total**:

~~~promql
sum(rate(app_db_operations_total[5m]))
~~~

Đây là tốc độ logical DB operations/giây tính từ các counters, theo khoảng 5 phút. **rate** thường được dùng khi instance restart làm counter reset; không lấy số counter hiện tại để gọi là requests per minute.

Để đếm số logical operations trong khoảng:

~~~promql
sum(increase(app_db_operations_total[5m]))
~~~

Để xem current in-flight theo service và database:

~~~promql
sum by (service, db_system) (
  app_db_operations_inflight
)
~~~

Đây là **PromQL minh họa dựa trên tên metric chuẩn hóa ở bài**. Tên/labels được Prometheus client thực sự xuất có thể khác tùy phiên bản/registry, và labels như service chỉ xuất hiện khi đã được cấu hình common tags.

### 16.3. p95/p99 logical DB latency

Với histogram buckets đã được bật:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, db_system, operation) (
    rate(app_db_operation_duration_seconds_bucket[5m])
  )
)
~~~

Đối với p99 thay **0.95** bằng **0.99**. Khi nhiều instances, phải cộng theo **le + labels phân nhóm**, không trung bình cộng các p95 từ từng pod — trung bình của percentiles không bằng percentile của phân phối gộp.

**Timer của bài đo logical operation duration**, nên nó có thể bao gồm pool wait, driver command, retry và backoff. Để tách nguyên nhân, cần các histogram khác cho **acquire duration** và **command duration**.

### 16.4. Timeout rate và error rate

Ví dụ logical timeout rate:

~~~promql
sum by (db_system, operation) (
  rate(app_db_operation_timeouts_total[5m])
)
/
clamp_min(
  sum by (db_system, operation) (
    rate(app_db_operations_total[5m])
  ),
  0.000001
)
~~~

**app_db_operation_timeouts_total** là counter bổ sung phải được instrument khi error classifier xác nhận timeout. Mẫu **DbOperationObserver** ở phần trước chỉ đếm error/cancel/completion, **chưa tự tạo counter timeout**; cần bổ sung logic phân loại hoặc metric adapter theo đúng timeout_stage.

Logic tương tự cho logical error rate:

~~~promql
sum by (db_system, operation) (
  rate(app_db_operation_errors_total[5m])
)
/
clamp_min(
  sum by (db_system, operation) (
    rate(app_db_operations_total[5m])
  ),
  0.000001
)
~~~

**Cẩn thận khi denominator gần 0:** clamp_min ngăn chia cho zero, nhưng tại lưu lượng rất thấp kết quả có thể dao động mạnh. Alerts nên có thêm **minimum traffic/count gate** và nhiều cửa sổ quan sát, không page cả đội vì một lỗi duy nhất trên endpoint có 2 calls/ngày nếu SLO không yêu cầu.

### 16.5. Retry rate và attempt amplification

Nếu có đồng nhất instrument:

~~~promql
sum by (db_system) (
  rate(app_db_retry_attempts_total[5m])
)
/
clamp_min(
  sum by (db_system) (
    rate(app_db_operations_total[5m])
  ),
  0.000001
)
~~~

Counter **app_db_retry_attempts_total** phải nói rõ retry ở **application hay driver**, không cộng chung rồi diễn giải một cách mơ hồ. Nếu hệ đo cả hai tầng, có thể một retry application chứa hai driver attempts; khi tổng hợp, giải thích rằng đó là hai loại sự kiện khác nhau.

~~~promql
sum by (db_system) (
  rate(app_db_command_attempts_total[5m])
)
/
clamp_min(
  sum by (db_system) (
    rate(app_db_operations_total[5m])
  ),
  0.000001
)
~~~

Tỷ số này là **commands per logical operation**, không phải “retry factor” thuần túy nếu một logical call bình thường gồm nhiều commands hoặc pagination getMore. Đo tách theo **query shape** và baseline để không báo động giả.

### 16.6. Pool saturation và pending acquire

Giả sử hệ đã chuẩn hóa gauges:

~~~promql
app_db_pool_checked_out
/
clamp_min(app_db_pool_max_connections, 1)
~~~

~~~promql
sum by (db_system, pool) (
  app_db_pool_pending
)
~~~

Những metric tên **app_db_pool_checked_out, app_db_pool_max_connections** là ví dụ normalization; chưa có ở mẫu Java. Với Redis Lettuce multiplexing hoặc Cassandra request streams, thay định nghĩa pool ratio cho đúng **driver capacity model**, không giả gauge socket checkout tồn tại giống JDBC.

### 16.7. Kết hợp những tín hiệu để xác định điểm nghẽn

~~~text
HIGH pool utilization + pending high + checkout wait high
    -> pool bottleneck, leaks, long-lived transactions,
       too many in-flight operations.

LOW checkout wait + HIGH command latency
    -> DB query/host/network/server load.

HIGH retry attempts + HIGH timeout + LOW throughput growth
    -> retry amplification/storm, cần giảm retry budget.

LOW connections + HIGH Redis command queue
    -> multiplexed client, command backlog/hot Redis.
~~~

Đừng đặt alert chỉ trên **connections > 80%**. Cần nhìn xu thế và **pending queue, acquire p95, logical latency/error** để tránh alert noise.

## 17. Dashboard đề xuất: bốn tầng từ người dùng đến server

Một dashboard đủ điều tra thường có các panels sau:

| Hàng | Panel | Mục tiêu |
| --- | --- | --- |
| **1 — User impact** | HTTP RPS, p50/p95/p99, error rate, canceled requests | Xác nhận triệu chứng người dùng |
| **2 — Logical DB** | Operation rate/in-flight, logical latency, timeout by stage | Khoanh vùng service/operation |
| **3 — Driver/Pool** | Open/checked-out/idle, pending, acquire wait p95, command p95, retries | Định vị queue, socket hay retry |
| **4 — Server/Resources** | CPU, disk, memory, network, slow queries, hot partitions, Redis evictions, cluster events | Xác minh nguyên nhân ở storage |

### 17.1. Panel riêng cho từng driver

| Driver | Connection/pool panel | In-flight panel | Timeout/retry panel |
| --- | --- | --- | --- |
| **MongoDB** | Checked-out/idle, checkout wait, per host | Command in-flight, cursors/transactions | Checkout fail, command timeout, retryable read/write |
| **Redis** | Client connections, Jedis borrowed, Lettuce command queue | Pending/pipelined commands | Command timeout, reconnect, redirects/retries |
| **Cassandra** | Per-node connections và available protocol streams | CQL in-flight, active/pending page fetches | Client/server timeout, retry, speculative attempts |
| **Neo4j** | Pool acquired/idle/acquire wait | Sessions/transactions/result consumption | Transaction timeout, transient retries, rollback |

**Bảng là bản thiết kế khái niệm**, không yêu cầu mỗi driver xuất sẵn mọi gauge. Nếu không có native metric, hiển thị rõ **“chưa đo”** và xây adapter được kiểm chứng; không vẽ số 0 giả cho mục không có dữ liệu.

### 17.2. Vì sao cần service dashboard và database dashboard?

**Service view** giúp người phát triển biết endpoint/read path nào lỗi; **database view** giúp đội hạ tầng biết host/partition/pool nào quá tải. Khi MongoDB được chia sẻ bởi nhiều Java services, server CPU tăng không nói ngay service nào gây tăng requests. Dùng tag service/operation và tracing/query shape để kết nối hai góc nhìn, tránh đưa raw tenant/user IDs vào public dashboard.

### 17.3. Units và aggregation

Timer được xuất thành **seconds** theo Prometheus conventions thường gặp. Nếu nhóm hiển thị **milliseconds**, cần đổi đơn vị/label chính xác, tránh sai số gấp 1.000 lần. **Average duration** có thể che tail latency: p99 quan trọng khi một phần nhỏ người dùng timeout trong khi p50 ổn định.

Không lấy **average của p95 trên nhiều instances** làm p95 toàn service; dùng histogram buckets gộp đúng hoặc backend hỗ trợ quantile aggregation phù hợp. Histogram buckets cần có cùng ranh giới (le) trên các instances khi cộng.

## 18. Cảnh báo: gắn triệu chứng với hành động

Thiết kế alert theo **ảnh hưởng người dùng + khả năng xử lý**, tránh page vì một số đẹp:

| Alert | Điều kiện minh họa | Hành động đầu tiên |
| --- | --- | --- |
| **DB logical p99 vượt SLO** | p99 cao bền vững, traffic đủ | So acquire và command latency |
| **Pool gần bão hòa** | Utilization cao + pending/acquire wait tăng | Kiểm tra long transactions, concurrency, leaks |
| **Timeout tăng** | Timeout rate/age vượt ngưỡng và user impact | Phân loại timeout stage/driver |
| **Retry amplification** | Retry/operation tăng nhiều lần baseline | Kiểm tra backoff, nested retries, budget |
| **Redis reconnect storm** | Reconnect + command timeout + cache miss tăng | Kiểm tra network/cluster/failover và fallback |
| **Cassandra node saturation** | Per-node in-flight cao + timeout/dropped tăng | Kiểm tra hot partition/coordinator |
| **Neo4j transaction stuck** | Transaction duration cao + pool pending | Kiểm tra Cypher/result consumption/cleanup |
| **Monitoring blind spot** | Không scrape/no data/collector lỗi | Xác minh telemetry trước khi kết luận hệ ổn |

### 18.1. Ngưỡng số liệu chỉ là ví dụ

~~~text
Logical DB timeout rate > 2% trong 10 phút và đủ số requests
Pool checked-out/max > 90% + pending > 0 trong 5 phút
Acquire wait p95 > 200 ms trong 10 phút
Retry attempts / logical operation > 0.25 so với baseline gần 0.02
DB operation p99 > 1.5 s khi SLO chỉ cho phép 1.0 s
~~~

Các ngưỡng **không phải cấu hình mặc định cho mọi hệ**. Chọn theo SLO, traffic, driver behavior, baseline, giờ cao điểm và khả năng vận hành. Kết hợp **multi-window burn-rate** cho SLO quan trọng; hạn chế nhiều alerts trùng về cùng một sự cố database.

### 18.2. Retry tăng không phải lúc nào cũng cần page

Một đợt failover ngắn có thể làm retry count tăng nhưng giữ error rate gần 0 và latency vẫn trong SLO. Đó là một **tín hiệu cần ghi nhận**, không nhất thiết phải đánh thức on-call giữa đêm. Ngược lại, retry tăng bền vững gây pool saturation dù HTTP success còn cao là dấu hiệu cần điều tra sớm.

### 18.3. Alert khi metrics mất

Nếu dashboard hiển thị zeros do scraper không lấy được metrics, đội vận hành có thể tưởng hệ “không có lỗi”. Giám sát **scrape health**, missing series, exporter restarts và data freshness; phân biệt **giá trị 0 thật** với **chưa đo/không có dữ liệu**.

## 19. Runbook điều tra: từ HTTP p99 tới nguyên nhân

Giả sử cảnh báo:

~~~text
SERVICE=course-api
HTTP p99=3.5 s
logical Mongo read p99=2.9 s
Mongo error rate=3%
~~~

### Bước 1 — Xác định ảnh hưởng

Kiểm tra service/endpoint, môi trường, traffic, tenants/regions chịu ảnh hưởng (theo dashboard có quyền), tỷ lệ thành công và thay đổi gần nhất: deploy, config pool, driver version, index migration, failover. Đừng kết luận bằng dữ liệu của một instance.

### Bước 2 — Tách thời gian ở ứng dụng

So sánh **HTTP total**, **logical DB duration**, **pool acquire wait**, **driver command duration**, **retry backoff** và **serialization** qua tracing. Nếu p99 logical DB cao nhưng command p99 thấp, phần chênh có thể nằm ở **queue/acquisition/retry**.

### Bước 3 — Xem pool và in-flight

~~~text
checked-out/max ≈ 100%
pending acquire tăng
acquire p95 tăng
active cursors/transactions tăng
~~~

Điều tra leaks, long-lived sessions, query fan-out, async cancellation không giải phóng resources, limit concurrency và pool topology. Không tăng max pool ngay khi DB server đang saturated.

### Bước 4 — Xem timeout stage và retry

Nếu timeout chủ yếu ở **pool acquire**, ưu tiên giảm chờ, chỉnh admission control, giới hạn in-flight và giải phóng connections. Nếu timeout ở **command/server**, xem truy vấn và hạ tầng. Nếu **retry attempts** tăng nhanh, kiểm tra driver/application retry policies và tổng deadline.

### Bước 5 — Xem server

MongoDB explain/index/slow commands, Redis commandstats/latency, Cassandra per-node/hot partitions, Neo4j Cypher PROFILE và transaction metrics. Xem server CPU, memory, disk, network và cluster health, đối chiếu với client-side timings.

### Bước 6 — Khắc phục có ưu tiên

Một số lựa chọn:

- Tạm giới hạn concurrency/rate để giảm bão hòa.
- Giảm/bật circuit breaker cho retries không hiệu quả.
- Khôi phục cấu hình/index vừa thay đổi nếu có bằng chứng.
- Sửa query/filter, batch/pagination, pool leaks và transaction lifetime.
- Điều chỉnh pool/timeout chỉ sau khi xác định bottleneck và capacity.
- Scale service/DB khi workload cần, nhưng kiểm soát tổng connections toàn fleet.

**Không làm thay đổi phá hoại database hoặc bỏ authorization/data-consistency để “cứu” latency.** Với thao tác ghi có unknown outcome, đánh giá idempotency trước khi retry lại bằng tay.

### Bước 7 — Xác minh và ghi nhận

Sau mitigations, theo dõi p95/p99, timeout by stage, pool pending, retry amplification và data correctness. Cập nhật dashboard, test regression và runbook, không chỉ đóng alert vì metric vừa xuống dưới threshold một lần.

## 20. Bốn tình huống đối chiếu trong vận hành

### 20.1. Trường hợp A: pool checkout timeout

~~~text
HTTP RPS:                 không đổi
Mongo checked-out/max:    99%
Mongo pending acquire:    200
Acquire p95:              800 ms
Mongo command p95:         40 ms
Logical operation p95:     900 ms
Timeouts stage:           acquire
~~~

**Chẩn đoán ưu tiên:** connection pool contention, long-lived operations hoặc N+1 fan-out. Query server tương đối nhanh, nên thêm index không chắc chữa ngay. Dùng tracing và cursor/transaction metrics để tìm operations giữ connections lâu; giảm in-flight/retry, điều chỉnh pool nếu DB có headroom.

### 20.2. Trường hợp B: query/DB server chậm

~~~text
Checked-out/max:           35%
Pending acquire:            0
Acquire p95:                3 ms
Command p95:             2.5 s
Timeouts stage:         command/server
Server CPU/IOPS:         cao
~~~

**Chẩn đoán ưu tiên:** server query plan/hot partition, disk, lock hoặc cluster overload. Nếu một MongoDB query COLLSCAN nhiều documents, tăng app threads hoặc pool size không sửa chi phí query.

### 20.3. Trường hợp C: retry storm

~~~text
Logical reads/s:           200
Physical attempts/s:      800
Logical error rate:       1%
Retry rate:               tăng mạnh
DB CPU:                   100%
Latency p99:              tăng
~~~

Một phần requests cuối cùng vẫn thành công nhưng cost/attempt tăng gấp bốn. **Giảm retry budgets**, áp jitter/backoff, admission control/circuit breaker, điều tra transient cause trước khi tăng tải backend.

### 20.4. Trường hợp D: Redis queue cao dù connection thấp

~~~text
Redis open connections:       2
Lettuce pending commands:  3,000
Redis command p99:          1.4 s
Redis timeouts/s:            tăng
Mongo fallback/s:           tăng
~~~

Đây có thể là async command backlog, Redis server overload, hot key hoặc network stalls. **Không dùng ít connections để kết luận Redis còn dư capacity**. Giới hạn fallback MongoDB để tránh cache failure lan sang primary DB; kiểm tra command queue, Redis latency, memory/evictions và failover events.

## 21. Kiểm thử instrumentation: bộ đếm phải nhất quán

Instrument một metric rồi thấy con số trên dashboard **không chứng minh nó được đếm đúng**. Hãy kiểm thử các lifecycle scenarios:

| Tình huống | Logical operations | In-flight sau khi kết thúc | Attempts/retry |
| --- | --- | --- | --- |
| Thành công ngay | +1 | Trở về 0 | 1 attempt, 0 retry |
| Lỗi không retry | +1 | Trở về 0 | 1 attempt |
| Lỗi tạm thời, thành công lần hai | +1 | Trở về 0 | 2 attempts, 1 retry |
| 3 attempts đều lỗi | +1 | Trở về 0 | 3 attempts, 2 retries |
| Subscriber cancel trước khi complete | +1 nếu đã subscribe | Trở về 0 theo logical signal | Physical work có thể vẫn chạy |
| Publisher được tạo nhưng không subscribe | 0 | Không thay đổi | 0 attempts |
| Nhiều subscribers cùng cold Mono | Mỗi subscription là một operation theo contract hiện tại | Không âm sau completion/cancel | Tùy nguồn/retry |
| SourceFactory ném exception ngay | +1 rồi error | Trở về 0 | Không nhất thiết đã gửi network command |

**Định nghĩa rất quan trọng:** mẫu DbOperationObserver đếm **mỗi subscription** là một logical operation. Nếu một caller share/caches cùng Publisher cho nhiều subscribers, semantic “mỗi subscription là một logical operation” có thể không tương đương “một HTTP request” hoặc “một DB invocation”. Đặt observer ở đúng boundary nghiệp vụ để tránh đếm quá hoặc đếm thiếu.

### 21.1. JUnit + StepVerifier kiểm tra cancellation gauge

~~~java
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

import static org.junit.jupiter.api.Assertions.*;

class DbOperationObserverTest {
    @Test
    void cancellationReleasesLogicalInflight() {
        try (SimpleMeterRegistry registry =
                 new SimpleMeterRegistry()) {
            var observer = new DbOperationObserver(
                registry, "mongodb", "course_read");

            Mono<String> neverCompletes =
                observer.observe(() -> Mono.never());

            StepVerifier.create(neverCompletes, 0)
                .expectSubscription()
                .then(() ->
                    assertEquals(
                        1.0,
                        registry.get(
                            "app.db.operations.inflight")
                            .tags(
                                "db_system", "mongodb",
                                "operation", "course_read")
                            .gauge().value()))
                .thenCancel()
                .verify();

            assertEquals(
                0.0,
                registry.get("app.db.operations.inflight")
                    .tags("db_system", "mongodb",
                          "operation", "course_read")
                    .gauge().value());
        }
    }
}
~~~

**Điều test này xác minh:** tại subscription logical in-flight tăng, khi cancel giảm. **Điều nó không xác minh:** MongoDB server đã hủy query hoặc connection đã được trả về pool. Cần integration tests với driver/DB để kiểm tra những tầng đó. Test dùng reactor-test và micrometer-core ở dependency test.

### 21.2. JUnit + StepVerifier đếm retry thực

~~~java
import java.io.IOException;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;
import reactor.util.retry.Retry;

import static org.junit.jupiter.api.Assertions.*;

class RetryAttemptTest {
    @Test
    void twoRetriesMeanThreeAttempts() {
        AtomicInteger attempts = new AtomicInteger();
        AtomicInteger retryDecisions = new AtomicInteger();

        Mono<String> observed =
            Mono.defer(() -> {
                    int n = attempts.incrementAndGet();
                    return n < 3
                        ? Mono.<String>error(
                            new IOException("transient"))
                        : Mono.just("ok");
                })
                .retryWhen(
                    Retry.max(2)
                        .filter(e -> e instanceof IOException)
                        .doBeforeRetry(signal ->
                            retryDecisions.incrementAndGet())
                );

        StepVerifier.create(observed)
            .expectNext("ok")
            .verifyComplete();

        assertEquals(3, attempts.get());
        assertEquals(2, retryDecisions.get());
    }
}
~~~

Test này minh họa **application attempts** trên cold source. Driver có thể có retries riêng mà test không thấy. Dưới cancellation trong backoff, số retry decisions và attempts thật có thể khác; xây test riêng nếu metric contract cần độ chính xác đó.

### 21.3. Virtual time test logical timeout

~~~java
import java.time.Duration;
import java.util.concurrent.TimeoutException;
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

class LogicalTimeoutTest {
    @Test
    void reportsTimeoutAfterDeadline() {
        StepVerifier.withVirtualTime(
                () -> Mono.<String>never()
                    .timeout(Duration.ofSeconds(3)))
            .thenAwait(Duration.ofSeconds(3))
            .expectError(TimeoutException.class)
            .verify();
    }
}
~~~

**Virtual time** kiểm tra timer/reactive operator mà không phải đợi 3 giây thật; nó không giả lập socket timeouts, pool acquisition, database execution hoặc cancellation of physical work. Dùng **controlled live dependencies/network proxy** trong integration test để kiểm tra driver timeout.

### 21.4. Kiểm thử semantic lỗi

Tạo adapter phát từng loại lỗi được định nghĩa:

~~~text
PoolAcquireTimeout
DriverCommandTimeout
ApplicationTimeout
ServerTimeout
Throttled
AuthenticationFailure
ValidationFailure
UnknownCommitOutcome
~~~

Kỳ vọng:

- **timeout counter** chỉ tăng nếu event thực sự là timeout theo taxonomy.
- **retryable read** và **non-retryable auth/validation** được phân biệt.
- Logical error được đếm **một lần**, dù các attempts có lỗi trung gian.
- Retry counter không bị đếm hai lần bởi app wrapper và driver listener.
- Một lỗi của cache bị fallback không tự tính là logical HTTP error nếu fallback thành công; vẫn được ghi ở metric của cache attempt/operation.
- Trace/span được đóng khi complete/error/cancel, không để gauge âm hoặc span leak.

### 21.5. Metrics phải có test cardinality

Với 10.000 course IDs khác nhau và 100 tenant IDs khác nhau, số meter series **không được tăng tuyến tính với ID** nếu chỉ đo operations theo allowlisted names. Kiểm tra MeterRegistry có số lượng series bounded theo service, dbSystem, operation, outcome/pool; dùng test/metric filter để từ chối high-cardinality tags ngoài allowlist.

## 22. Integration test: gây sự cố đúng ở tầng cần đo

Một test chỉ dùng Mono.just hoặc mock driver khó phát hiện pool contention. Dùng môi trường thử chuyên dụng với MongoDB replica set, Redis, Cassandra, Neo4j hoặc các test dependencies mô phỏng hợp đồng đủ mức để tái hiện fault.

### 22.1. Test MongoDB pool exhaustion

Thiết lập pool max nhỏ **chỉ trong môi trường test**, tạo đồng thời nhiều requests giữ connection hợp lệ trong thời gian đủ đo. Kiểm tra:

1. Open và checked-out đạt giới hạn theo driver.
2. Pending checkout tăng, acquire latency tăng.
3. Acquire timeout được phân loại **pool/acquire**, không gắn nhầm server query.
4. Sau khi tasks hoàn tất, checked-out/pending trở lại baseline.
5. Cursor/transaction close và listener gauges không bị âm.
6. Nếu client retry, retry count đúng và không tự tạo unbounded tasks.

Tránh dùng lock/blocking commands có thể gây ảnh hưởng lên cluster dùng chung. Không thử tạo pool exhaustion trên production.

### 22.2. Test Redis slow command/network outage

Các lỗi cần tái hiện riêng:

- Redis server xử lý một command lâu.
- Network latency cao nhưng server command execution nhanh.
- Kết nối bị đóng hoặc TLS handshake thất bại.
- Lệnh chờ trong Lettuce command queue; client command timeout.
- Redis Cluster failover/redirect.
- Cache outage gây fallback sang MongoDB, có giới hạn.

Kiểm tra dashboard **command latency**, **connection/reconnect**, **in-flight queue** và **fallback rate** không bị gộp thành một số lỗi chung. Chú ý Redis server-side **SLOWLOG** không nhất thiết phản ánh network latency ở client.

### 22.3. Test Cassandra coordinator timeout

Tạo query/hot partition trong test data có kiểm soát và cấu hình driver retries/speculative execution theo test scenario. Kiểm tra:

- Client timeout và server timeout được phân biệt bằng exception types.
- Per-node metrics cho thấy coordinator nào gặp vấn đề.
- Retry/speculative attempts được đếm riêng nếu instrumentation hỗ trợ.
- Query paging phát sinh nhiều physical requests, không bị hiểu là retry.
- Khi timeout write, test idempotency/consistency thay vì tự giả định rollback.

### 22.4. Test Neo4j long-running transaction

Trong test environment, giữ transaction/result stream lâu hơn baseline và tạo nhiều session requests. Kiểm tra **pool acquire wait**, **transaction duration**, **session cleanup**, **rollback**, **retry callbacks** và resources sau cancellation. Không đưa HTTP/email side effect thật vào callback transaction có thể retry.

### 22.5. Dùng fault injection có giới hạn

Công cụ test network proxy, containers hoặc controlled test service cho phép tạo latency/disconnect/throttling. Quy tắc:

- Mỗi lần chỉ thay đổi **một yếu tố** nếu muốn xác định nguyên nhân.
- Có **baseline trước**, **so sánh sau**, một số mức concurrency khác nhau.
- Ghi rõ phiên bản driver/server, connection pool settings, timeouts/retry config.
- Làm sạch test data, không làm lộ keys/tokens.
- Không chạy gây overload/phá mạng trên production.
- Phân biệt **giá trị metric không có** với **metric bằng 0**.

## 23. Load test và mô hình năng lực: tránh tự đánh lừa bởi pool max

Một service chạy **10 pods**, mỗi pod có MongoDB max pool **50 connections**:

\[
\text{max connections theo cấu hình ở fleet}
= 10 \times 50 = 500
\]

Nếu HPA scale lên 40 pods, fleet có thể cho phép tới **2.000 configured connection slots**, chưa tính nhiều MongoDB servers, connection loại khác, mongos/replica topology hoặc overhead. Đây không phải số sockets thực tế mở, nhưng **capacity envelope** có thể tăng 4 lần khi app scale. Database server có thể hết khả năng tiếp nhận connections hoặc throughput dù từng pod nhìn ổn.

### 23.1. Connection budget toàn đội

Đừng tối ưu một instance riêng lẻ:

~~~text
service A: 20 pods × max 50 connections = 1,000 potential slots
service B: 10 pods × max 40 connections =   400 potential slots
workers:    5 pods × max 30 connections =   150 potential slots

configured fleet envelope = 1,550 slots
~~~

Đối với MongoDB, per-host pools làm phép tính fleet phức tạp hơn; đối với Redis Lettuce và Cassandra, một connection có thể multiplex nhiều operations. **Cách tính trên chỉ là bước capacity planning**, không thay metrics active/open/in-flight thật.

### 23.2. Thử các mức tải có cùng dữ liệu và SLO

| Giai đoạn | Workload | Ghi nhận |
| --- | --- | --- |
| Baseline | 10 concurrent requests | p50/p95, sockets, attempts |
| Tăng vừa | 50 concurrent requests | In-flight, acquire wait, command latency |
| Gần capacity | 200 concurrent requests | Pending, timeouts, retries, saturation |
| Degraded backend | Latency nhân 5 | Backoff, retry amplification, queues |
| Recovery | Backend bình thường lại | Queue drain, gauges baseline, error recovery |

Con số là minh họa; workload hợp lý phải bao gồm đúng **read/write mix, payload sizes, tenant distribution, cache hit ratio, query patterns và request deadlines**. Không chỉ thử cùng một hot key rồi kết luận cho toàn bộ NoSQL module.

### 23.3. Throughput tăng nhưng tail latency xấu hơn

Một app có thể tăng completed RPS bằng cách mở thêm concurrency, nhưng p99 vượt SLO, pool wait tăng và retries bùng lên. Trong trường hợp đó, throughput cao hơn **không nhất thiết là cải tiến**. Đánh giá trên **goodput**: số requests hoàn tất đúng hạn, đúng dữ liệu, đúng mức lỗi/consistency cho phép.

### 23.4. Đánh giá sau một đợt tải

Khi dừng load generator:

- Logical in-flight phải về baseline.
- Pending pool acquire/driver commands phải giảm.
- Connections idle có thể còn do pool giữ, **không cần về 0**.
- Traces không có spans chưa terminal theo contract.
- Cursors/transactions không rò.
- Timeout/retry rates trở về nền.
- Không có writes trùng/unknown outcome chưa được đối soát.

Nếu in-flight logical về 0 nhưng driver work không giảm, có thể cancellation/timeout không giải phóng physical operations như kỳ vọng.

## 24. Bảo mật của hệ thống quan sát và chi phí instrumentation

Observability có thể trở thành **đường rò thông tin** nếu tự động đưa queries, values, tenant IDs hoặc tokens vào telemetry. Trường hợp tệ hơn: một dashboard dùng chung xuất các metric labels theo customer ID và cho phép mọi người xem quy mô/trạng thái hoạt động của các tổ chức khác.

### 24.1. Phân loại dữ liệu telemetry

| Dữ liệu | Cách dùng an toàn hơn |
| --- | --- |
| **dbSystem/operationName/outcome** | Tags hữu hạn do code định nghĩa |
| **Pool name/node role/region** | Tags có giới hạn và quyền xem phù hợp |
| **Tenant/user/course ID** | Không làm labels; chỉ log trace có pseudonymization và access control nếu thật sự cần |
| **Query parameters/Redis key/Neo4j Cypher values** | Không log raw; dùng query shape/template hoặc hashed identifiers khi policy cho phép |
| **Access token, connection string, password** | Không log/tracing/metric; redact/mask |
| **Exception message/stack trace** | Traces/logs có sampling và redaction; metric label dùng error type chuẩn hóa |
| **Server topology/IP/host** | Giới hạn quyền dashboard/metrics endpoint, xem xét network metadata |

### 24.2. Cardinality là một loại resource exhaustion

Nếu mỗi request sinh một metric series cho courseId, tenantId, userId và traceId, số time series có thể tăng tới hàng triệu. Điều này gây:

- Heap cao ở Java process/registry.
- Quá tải collector/scrape và metrics backend.
- Truy vấn dashboard chậm hoặc không còn dữ liệu.
- Chi phí lưu trữ lớn, metadata nhạy cảm bị lộ.

Giải pháp: **allowlisted tags**, bounded outcome/error categories, tên operation cố định, kiểm tra metric count khi load test và governance với mọi custom metric mới. Với cardinality cao, dùng **traces/logs có sampling và truy cập phân quyền**.

### 24.3. Sampling có thể làm tỷ lệ lỗi bị sai nếu dùng thiếu phân biệt

Metrics dạng counters nên được thu đủ tin cậy để đo **error budget**. Traces có thể sample 1% requests. Nếu chỉ lấy 1% traces rồi đếm errors để suy ra toàn bộ timeout rate mà không dùng sampling math/weighting phù hợp, tỷ lệ có thể sai lệch lớn, đặc biệt nếu sampling ưu tiên lỗi. Đừng dùng **trace sample count** thay thế logical operation counters.

### 24.4. Instrumentation cũng có latency

Một CommandListener callback không nên:

- Ghi file đồng bộ hoặc gọi remote metrics service cho mỗi command.
- Serialize toàn bộ command BSON để ghi log.
- Register metric mới với tags không giới hạn trên mỗi request.
- Giữ lock toàn cục lâu hoặc block driver event-loop thread.
- Gọi database khác để “báo lỗi” khi command fail.

Ưu tiên counters/timers chi phí thấp, exporter bất đồng bộ hoặc scrape-based, buffered logging có chính sách drop phù hợp và benchmark overhead. **Không hy sinh data correctness để giảm overhead**; những audit events bắt buộc phải có đường lưu bền riêng thay vì bị drop như debug logs.

### 24.5. Telemetry không thay thế backup/audit

Metrics với retention 15 ngày không phải một audit log bất biến cho lịch sử giao dịch. Traces có sampling không bảo đảm đủ record phục vụ pháp lý. Với nghiệp vụ cần kiểm toán, dùng **audit/outbox/log có durability, integrity và retention riêng**; observability chủ yếu dùng để phát hiện và điều tra hoạt động.

## 25. Checklist triển khai theo từng tầng

### 25.1. Hợp đồng và phạm vi

- Có định nghĩa thống nhất **logical operation**, **driver attempt**, **physical command**?
- Một HTTP request có thể tạo bao nhiêu DB operations? Có query N+1 hoặc fan-out không?
- Mỗi metric có **type/unit/tags/source/owner** rõ?
- Counter được dùng cho sự kiện, gauge cho trạng thái và histogram cho phân phối thời gian?
- Biết metric được đo ở **subscribe**, **driver command**, **pool event**, hay **server**?
- Không đếm logical successes bằng số attempts thành công khi đã retry?
- Có phân biệt **complete, error, cancel**, và **unknown write outcome**?

### 25.2. Kết nối và tài nguyên

- Pool open/idle/checked-out/max và pending được đo đúng theo driver?
- Đo checkout/acquire p95/p99, timeout và failed acquire?
- Có per-host metrics khi driver dùng pool theo node?
- Redis Lettuce multiplexing được đo command queue/in-flight, không nhầm với borrowed connections?
- Cassandra per-node available streams/in-flight, retries/speculative attempts được xem riêng?
- Neo4j transaction/result consumption lifetime có đo tới cleanup?
- Mongod cursor/getMore/long-lived transaction có được quan sát?
- Khi tải dừng, pool checked-out/cursors/transactions có trở lại baseline?
- Đã tính **tổng configured connection budget toàn fleet** khi HPA scale?

### 25.3. Timeout và retry

- Connect/TLS/acquire/command/server/app/gateway timeouts có định nghĩa riêng?
- Timeout classifier dùng exception types/codes, không regex message tùy ý?
- Logical deadline có bao trùm attempts/backoff không?
- Driver có retry mặc định? App retry thêm bao nhiêu?
- Retry có max attempts/backoff/jitter/budget và có bị chồng nhiều tầng?
- Có phân biệt retry reason như transient, throttled, topology?
- Với writes, có idempotency/conditional version/unknown outcome reconciliation?
- Tỷ lệ timeout/retry được so với đúng mẫu số và baseline?
- Có kiểm tra cancellation không tự bảo đảm dừng server-side work?

### 25.4. Telemetry và bảo mật

- Micrometer/Actuator/Prometheus/OTel dependencies và versions tương thích?
- Histogram bucket đã được bật trước khi vẽ percentile?
- Các dashboards hiển thị đúng đơn vị seconds/milliseconds?
- Không dùng raw tenant/user/resource IDs, query text, secrets làm metric labels?
- Traces có propagation qua Reactor/CompletionStage/callbacks đúng?
- Metrics endpoint có bảo vệ network/auth và quyền dashboard?
- Có test cardinality và instrumentation overhead?
- Có scrape health/no data alert, không biến missing thành zero?
- Có logs/traces đủ điều tra nhưng được redact và retention phù hợp?

### 25.5. Kiểm thử và vận hành

- Có JUnit/StepVerifier cho no subscription, success/error/cancel/retry?
- Có driver integration test phân biệt pool acquire timeout với command timeout?
- Có test backend slow, network disconnect, failover, cluster throttle?
- Có kiểm tra driver active work sau logical timeout/cancel?
- Có load test nhiều mức concurrency, read/write/cache mix và p99?
- Có alert gắn user impact, không chỉ connections > threshold?
- Có runbook phân biệt pool bottleneck, query bottleneck và retry storm?
- Có kiểm chứng data correctness/idempotency sau sự cố, không chỉ metric trở về bình thường?

## 26. Những hiểu lầm cần loại bỏ

**“Số open connections thấp thì database đang dư tải.”** Không chắc. Redis async có thể multiplex hàng nghìn commands trên vài connections; server query cũng có thể chậm dù pool chưa bão hòa.

**“Số open connections bằng số requests đang chạy.”** Sai trong nhiều driver: pool reuse, multiplexing, multiple attempts, sessions và cursors làm hai số khác nhau.

**“Connection được mở nhưng không dùng là leak.”** Không nhất thiết. Pool thường giữ idle connections để tái sử dụng; leak thể hiện ở resource không được trả/cleanup theo semantics khi hết tải.

**“Connection pool max=50 nghĩa service không quá 50 logical requests in-flight.”** Sai. Request có thể chờ pool, một connection có thể multiplex requests và app vẫn nhận rất nhiều HTTP requests.

**“Pool utilization 100% nghĩa phải tăng max ngay.”** Không. Phải xem pending/acquire wait, query latency, cursor/transaction lifecycle và DB capacity trước.

**“MongoDB CommandListener thấy 10 find là có 10 HTTP requests.”** Không. Một logical request có thể tạo nhiều commands; retry, getMore, transaction và nhiều endpoints làm lệch.

**“Một Cassandra CqlSession là một TCP connection.”** Không. Session quản lý connections tới nhiều nodes; protocol streams cho phép nhiều CQL operations.

**“Redis blocked_clients bằng số Java threads đang bị chặn khi gọi GET.”** Sai. Đây là metric server về clients đang chờ blocking Redis commands theo semantics.

**“Neo4j tx.run trả về nhanh nên query toàn bộ đã chạy xong.”** Không. Result consumption/streaming và transaction close có thể tiếp tục chiếm thời gian/tài nguyên.

**“Time đo ở HTTP handler chính là DB command duration.”** Sai. HTTP gồm auth, queue, acquire, retry, serialization và network.

**“Logical in-flight giảm về 0 sau cancel nghĩa server query đã dừng.”** Không. Physical I/O có thể còn đang chạy.

**“Timeout của Reactor luôn ngắt synchronous driver đang chờ.”** Không bảo đảm interruption/driver cancellation.

**“Nếu client timeout, write chắc chắn chưa commit.”** Sai. Có thể là unknown outcome; cần idempotency/verify.

**“Tăng timeout sẽ chữa DB slow.”** Không. Có thể chỉ làm requests giữ tài nguyên lâu hơn, tăng in-flight và queue.

**“Retry giảm error nên cứ tăng maxAttempts.”** Không. Retry storm có thể làm DB quá tải, tăng tail latency và thậm chí gây thêm lỗi.

**“Retry attempt count bằng logical error count.”** Sai. Một logical success có thể trải qua nhiều failed attempts.

**“Kafka/CDC consumer retry có cùng ngữ nghĩa với driver request retry.”** Không. Đây là tầng vận hành khác; không gộp counters khi chưa định nghĩa.

**“Metric counter hiện tại 1000 nghĩa 1000 requests trong 5 phút.”** Sai. Counter tích lũy từ khi process khởi động; dùng rate/increase.

**“Average latency của nhiều nodes là đủ phát hiện p99.”** Không. Tail latency bị che khi trộn workload và lấy average.

**“Lấy average p95 của các pods sẽ cho p95 toàn dịch vụ.”** Sai. Phải gộp histograms phù hợp.

**“Có timer Micrometer là histogram_quantile luôn hoạt động.”** Sai. Phải xuất histogram buckets hoặc backend hỗ trợ quantile đúng semantics.

**“Một exception chứa chuỗi timeout là lỗi retryable.”** Không. Dựa trên exception type, stage, operation idempotency và deadline.

**“Label Redis key/tenantId giúp debug tốt hơn nên không có hại.”** Sai. Có thể gây cardinality explosion và lộ dữ liệu.

**“Nếu BlockHound không báo lỗi thì event loop không bị chặn.”** Không đủ. Driver/native calls, queue saturation và tooling limitations vẫn tồn tại.

**“Scrape không có data nghĩa không có lỗi.”** Sai. Monitoring cũng có thể lỗi; cần no-data/scrape-health alerts.

**“Đã hết timeout thì mọi writes đều thành công duy nhất một lần.”** Không chắc. Unknown outcomes và retries có thể tạo duplicate hoặc mất consistency.

**“Chỉ cần tăng pods là tăng throughput vô hạn.”** Sai. Tổng connection envelope và DB capacity có thể gây nghẽn mạnh hơn khi autoscale.

## 27. Bài tập tình huống

**Câu 1 — Open vs in-flight.** Một service Redis dùng Lettuce có 2 connections, 1.000 async GET chưa hoàn tất và 200 command timeouts/phút. Có được kết luận số connections thấp nghĩa Redis chưa quá tải không?

**Câu 2 — Connection pool.** MongoDB pool max=40, open=40, checked-out=39, idle=1, pending=120, acquire p95=600 ms nhưng command p95=20 ms. Nút thắt nào nên điều tra trước?

**Câu 3 — DB query chậm.** MongoDB checked-out/max=30%, pending=0, acquire p95=3 ms, command p95=2 giây. Nên tăng pool max hay xem query plan?

**Câu 4 — Gauge vs counter.** Số operations in-flight=15 được thu thập mỗi 15 giây. Có nên cộng 4 giá trị trong một phút rồi gọi là 60 operations đã chạy?

**Câu 5 — Counter semantics.** Counter logical_operations_total tăng từ 10.000 lên 10.600 trong 5 phút. Có bao nhiêu logical operations trong khoảng, giả sử không có reset?

**Câu 6 — Attempts.** 100 logical reads: 90 thành công ngay, 8 thành công ở attempt thứ hai, 2 lỗi sau attempt thứ ba. Tổng physical attempts và số retry attempts bổ sung là bao nhiêu nếu mỗi app attempt tương ứng một physical command?

**Câu 7 — Multiple retry layers.** Application tối đa 3 attempts, driver có tối đa 2 physical attempts cho mỗi app attempt. Trong giả định không có cancellation và mỗi attempt bị retry tối đa, một logical request có thể gửi bao nhiêu physical attempts?

**Câu 8 — Retry storm.** Trong 10 phút, logical RPS không đổi nhưng physical DB attempts tăng gấp bốn, timeout và p99 đều tăng. Nên tăng maxAttempts hay giảm retry budget và điều tra database?

**Câu 9 — Unknown outcome.** Một Redis INCR gửi tới server nhưng client nhận timeout. Có được retry vô điều kiện để tăng đủ một lần không?

**Câu 10 — Timeout stage.** Ứng dụng báo timeout trước khi có connection; MongoDB command listener không thấy find được gửi. Đây có thể là timeout tầng nào?

**Câu 11 — Deadline.** Gateway giới hạn 2 giây, app retry ba lần với driver timeout 2 giây mỗi attempt. Vấn đề gì ở cấu hình deadline?

**Câu 12 — Reactor cancellation.** StepVerifier cho thấy Mono bị cancel và app in-flight giảm về 0. Điều đó có chứng minh MongoDB query đang chạy đã dừng không?

**Câu 13 — Jedis và Lettuce.** Vì sao cùng có 20 Redis commands đang xử lý nhưng hai client có thể báo số connections rất khác?

**Câu 14 — Redis blocked_clients.** INFO clients cho thấy blocked_clients=2. Có thể suy ra chỉ có 2 Java threads block trên Redis GET không?

**Câu 15 — Redis SLOWLOG.** Client GET p99=1 giây nhưng Redis SLOWLOG không có GET chậm. Có thể là những nguyên nhân nào?

**Câu 16 — Cassandra.** Cassandra CqlSession có 4 connections tới một node và 200 in-flight requests. Đây có phải lỗi metric không?

**Câu 17 — Cassandra paging.** executeAsync first page hoàn tất trong 15 ms; worker đọc thêm 100 pages trong 2 phút. Có nên báo query end-to-end chỉ mất 15 ms không?

**Câu 18 — Speculative execution.** Cassandra bật speculative execution và báo physical attempts cao dù logical CQL requests không tăng. Nó có tương đương retry sau lỗi không?

**Câu 19 — Neo4j.** Cypher run() trả result sau 10 ms nhưng consumer duyệt hàng trăm nghìn records trong 25 giây. Metric nào phải được đo thêm?

**Câu 20 — Neo4j managed transaction.** Callback transaction được driver thử lại do transient error và đã gửi một HTTP notification bên trong. Rủi ro gì?

**Câu 21 — Command listener.** MongoDB CommandListener ghi nhận 1 find và 5 getMore. Có thể gọi đó là 6 logical HTTP requests không?

**Câu 22 — Metrics placement.** DbOperationObserver được đặt bên trong một nguồn Mono bị retry. Counter started tăng ba lần cho một HTTP request. Sửa như thế nào nếu muốn đếm logical operations?

**Câu 23 — Mono assembly.** Code tăng in-flight trong method trả Mono trước khi có subscription. Nếu client không subscribe, điều gì xảy ra?

**Câu 24 — Cold publisher.** Cùng một Mono cold được subscribe hai lần. Nếu mỗi subscription chạy lại query, instrumentation đúng nên đếm bao nhiêu DB invocations?

**Câu 25 — Micrometer histograms.** Dashboard dùng histogram_quantile nhưng exporter chỉ có count và sum. Điều gì thiếu?

**Câu 26 — Aggregated p95.** Hai pods có p95 riêng 10 ms và 1 giây. Lấy trung bình 505 ms có là p95 toàn service không?

**Câu 27 — PromQL rate.** Vì sao phải dùng rate/increase trên counter thay vì lấy giá trị hiện tại để gọi là “requests mỗi 5 phút”?

**Câu 28 — Metric labels.** Một developer tag courseId, tenantId, userId và traceId cho từng DB operation. Rủi ro gì?

**Câu 29 — Trace duration.** Một WebFlux method tạo Mono, tạo span rồi đóng ngay trước khi return Mono. Duration đo được có đúng thời gian database không?

**Câu 30 — Retry classification.** Một query thất bại do authentication denied. Có nên đánh dấu transient và retry theo exponential backoff?

**Câu 31 — Driver timeout vs application timeout.** App timeout sau 1 giây, driver timeout sau 5 giây. Request người dùng đã hủy nhưng DB pool vẫn bận. Vì sao?

**Câu 32 — Horizontal scaling.** 10 pods mỗi pod max 50 Mongo connections. HPA tăng lên 30 pods. Configured connection slot envelope tăng từ bao nhiêu lên bao nhiêu, trước khi xét topology?

**Câu 33 — No-data dashboard.** Prometheus không scrape được app trong 10 phút, chart timeout rate hiện 0. Có nên báo dịch vụ đã khỏe lại không?

**Câu 34 — Metrics và PII.** MongoDB command listener log raw BSON filter chứa email và token. Đây là lỗi gì và nên đo gì thay thế?

**Câu 35 — Pool leak.** Sau khi load test ngừng, open connections vẫn giữ ở max nhưng checked-out=0, idle=max và pending=0. Có chắc bị leak không?

**Câu 36 — Pool leak thật.** Sau khi traffic ngừng, checked-out không giảm, transactions/cursors còn sống và pending requests vẫn cao. Cần xem gì?

**Câu 37 — Test retry.** Retry.max(2) nghĩa tối đa hai attempts tổng hay hai lần retry bổ sung? Một nguồn lỗi hai lần rồi thành công sẽ có bao nhiêu attempts?

**Câu 38 — Fault injection.** Muốn chứng minh pool acquire timeout metrics là đúng, nên làm chậm query server hay tạo contention ở pool trong môi trường test?

**Câu 39 — Alerts.** Pool utilization 90% trong 5 giây nhưng pending=0, p99 tốt, throughput ổn định. Có cần page on-call ngay không?

**Câu 40 — Incident.** HTTP p99=4 giây, Mongo command p95=25 ms, checkout wait p95=900 ms, attempts per logical read=3. Hãy xếp ba bước điều tra đầu tiên.

### Gợi ý trả lời

1. **Không.** Lettuce có thể multiplex nhiều commands trên ít connections; xem command queue, latency, timeouts, Redis server load và network.
2. **Pool saturation/checkout wait**. Điều tra long-lived cursors/transactions, fan-out/concurrency, connection leaks, pool sizing và tổng DB capacity.
3. **Query plan/server**. Acquire nhanh và pool còn headroom, command chậm mới là tín hiệu nổi bật; xem index, scans, locks, disk, CPU và topology.
4. **Không.** Gauge là snapshot, cộng các samples không cho số events; dùng counter started/completed hoặc rate/increase.
5. **600 logical operations** trong 5 phút theo giả định không có reset hoặc dữ liệu thiếu.
6. **112 physical attempts** và **12 extra retry attempts**; số logical failures là 2.
7. Tối đa giả định **6 physical attempts** nếu app có 3 attempts và driver tối đa 2 mỗi lần, chưa kể paging/multi-command.
8. **Giảm retry amplification** bằng budget/backoff/jitter/concurrency và điều tra root cause; tăng maxAttempts có thể làm storm nặng hơn.
9. **Không.** INCR có thể đã được áp; cần idempotent operation ID/script/ledger hoặc đối soát trước khi retry.
10. Có thể là **pool checkout/acquire**, connection establishment hoặc server selection tùy timeline và driver; đo đúng stage.
11. **Deadline không nhất quán**: app/backend có thể tiếp tục retries sau khi gateway đã trả timeout; cần tổng remaining-time budget.
12. **Không.** Logical cancellation không bảo đảm physical socket command hoặc server operation đã dừng; cần driver/server metrics và integration test.
13. Jedis borrowed synchronous connections thường gắn worker; Lettuce có thể multiplex async commands trên cùng connection. Phân biệt pool và command metrics.
14. **Không.** Redis blocked_clients là server-side metric cho clients bị chặn bởi blocking Redis commands, không phản ánh threads chờ GET bên Java.
15. Network latency, client queue/backpressure, pool wait, GC, reconnect, command transmission/response decoding hoặc backend khác; SLOWLOG không gồm mọi thời gian client.
16. **Không nhất thiết.** Cassandra protocol cho phép nhiều streams/in-flight requests mỗi connection, nên đo available streams và request counts.
17. **Không.** 15 ms chỉ first-page latency; đo số trang, từng fetch và duration từ bắt đầu tới tiêu thụ hết kết quả.
18. **Không.** Speculative execution có thể khởi động attempt song song do chậm, khác retry sau lỗi; cần đo riêng để đánh giá load.
19. **Result consumption/transaction duration**, session/connection hold time và số records/pages, không chỉ time tới first result.
20. Callback có thể gửi notification **trùng**, dù transaction ở Neo4j retry hợp lệ; tách side effects qua outbox/idempotency.
21. **Không.** Find/getMore là physical commands; một cursor logic có thể dùng nhiều commands cho một HTTP request.
22. Đặt **logical observer ngoài retryWhen**, tạo riêng **attempt counters** bên trong cold source và driver hooks cho physical calls.
23. Gauge bị tăng khi không có operation chạy và có thể **không bao giờ giảm**; đo ở subscription và doFinally.
24. Nếu mỗi subscription kích hoạt một database query, đếm **2 invocations**; đặt observer tại boundary phù hợp với định nghĩa metric.
25. Thiếu **histogram buckets hoặc quantile support**. Bật histogram phù hợp trong Micrometer/backend, xác minh series rồi mới vẽ.
26. **Không.** Percentiles của các pods không cộng/trung bình trực tiếp; gộp histograms và tính quantile theo toàn phân phối.
27. Counter tích lũy từ startup và reset khi process restart; **rate/increase** theo cửa sổ cho tốc độ và số lượng khoảng thời gian.
28. **Cardinality explosion**, overhead cao, chi phí lưu trữ và rò thông tin tenant/user/trace. Dùng tag allowlist, logs/traces đã bảo vệ.
29. **Không.** Span chỉ đo thời gian assembly; phải bao phủ subscription tới terminal signal, propagate context xuyên async.
30. **Không.** Authentication/authorization failures không phải transient DB errors; điều tra credentials/permission thay vì retry.
31. App ngừng chờ sớm hơn, nhưng driver/network/server có thể tiếp tục tới timeout riêng; cancellation không tự ngắt mọi I/O.
32. **500 → 1.500 configured slots** theo phép nhân pods × max; sockets thực tế và per-host pools có thể khác.
33. **Không.** Không có telemetry không bằng không có lỗi; alert scrape/no-data và xác minh health từ nguồn khác.
34. Lỗi **lộ dữ liệu nhạy cảm/telemetry governance**. Ghi command type/query shape, duration, error type và trace ID có kiểm soát; redact values.
35. **Không.** Pool có thể giữ các idle connections để tái sử dụng. Leak thường thể hiện ở checked-out/resource không được trả về sau work hoàn tất.
36. Xem code path không close cursor/session/transaction, cancellation behavior, async work leak, pool events/trace, thử integration regression.
37. **Hai lần retry bổ sung**, nên tối đa **3 attempts** tổng; nguồn lỗi hai lần rồi thành công sẽ được subscribe ba lần.
38. **Tạo contention ở pool** với max nhỏ trong test và operations giữ connections có kiểm soát; đo acquire wait/pending/timeout, không chỉ làm query chậm chung.
39. **Chưa chắc.** Ưu tiên đánh giá user impact, pending/acquire wait, SLO và thời lượng. Một snapshot utilization cao không đủ cho paging.
40. **(1)** kiểm tra checkout pending/checked-out, long cursors/transactions; **(2)** phân tích retry layers, max attempts, timeout stage và backoff; **(3)** so sánh server capacity/query, giảm concurrency/retry nếu quá tải rồi xác minh p99.

## Ghi nhớ

**Quan sát NoSQL hiệu quả phải tách số kết nối khỏi số công việc, và tách logical request khỏi physical attempt.** Với Java, đo **open/idle/checked-out connections, pending acquisition, in-flight operations, checkout wait, command latency, timeout theo tầng và retry attempts** qua kết hợp Micrometer, driver listeners, server metrics và distributed tracing. **MongoDB** cần theo dõi pool/command/getMore; **Redis** cần xem queue/latency/reconnect và multiplexing; **Cassandra** cần in-flight theo node/stream, paging và speculative attempts; **Neo4j** cần đo connection acquisition, transaction và result consumption. Khi timeout tăng, hỏi **chờ connection hay chờ server?** Khi retry tăng, hỏi **có đang khuếch đại tải không?** Khi request bị cancel, đừng mặc định server work đã dừng. Cuối cùng, xây dashboard có units/labels đúng, alert gắn SLO và kiểm thử crash, pool exhaustion, failover, cancel và unknown write outcomes; đo đúng và an toàn quan trọng hơn việc tạo thật nhiều biểu đồ.
