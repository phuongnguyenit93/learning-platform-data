# Tránh retry lồng nhau giữa ứng dụng, Spring và driver

## 1. Vì sao retry đúng ở từng tầng vẫn có thể làm hệ thống lỗi nặng hơn?

Một request HTTP của ứng dụng Java có thể đi qua API gateway, controller, application service, Spring AOP/Retry, repository và NoSQL driver trước khi tới MongoDB, Redis, Cassandra hoặc Neo4j. Mỗi tầng có thể phát hiện lỗi tạm thời và muốn thử lại, nhưng nếu **không có một chính sách phối hợp**, các lần retry sẽ lồng nhau.

Ví dụ:

- API gateway thử lại tối đa 2 lần.
- Một application service tự chạy vòng lặp 3 lần.
- Phương thức Spring có `@Retryable(maxAttempts = 3)`.
- Driver retry tối đa 2 lần đối với một loại thao tác đủ điều kiện.

Nếu các cơ chế đều thực sự chạy đến giới hạn và mỗi lượt gọi bên ngoài khởi động lại mọi lượt bên trong, **một ý định nghiệp vụ** có thể kích hoạt tối đa:

```text
2 × 3 × 3 × 2 = 36 lần thử ở tầng thấp nhất
```

Trong thực tế, retry của nhiều driver phụ thuộc loại lỗi, deadline và đôi khi không dựa vào số lần cố định. Phép nhân trên là mô hình giải thích **retry amplification**, không phải khẳng định mọi driver dùng đúng hai lượt.

Khi database đã quá tải, 100 yêu cầu có thể biến thành hàng trăm hoặc hàng nghìn lần kết nối/truy vấn. Điều này làm tăng hàng đợi, timeout và số retry tiếp theo: **retry storm**.

Bài học thuộc chương **Xử lý lỗi** của module `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS`. Trọng tâm là cách Java làm việc với các driver MongoDB, Redis/Lettuce, Cassandra và Neo4j mà không để **ứng dụng, Spring và driver cùng retry một công việc không kiểm soát**.

Sau bài, bạn cần:

1. Nhận diện tất cả vị trí có retry thực sự, kể cả gateway, consumer, client thư viện và callback transaction.
2. Phân biệt **retry của một lệnh**, **retry một transaction**, **retry toàn use case** và **reconnect**.
3. Chọn **một tầng chịu trách nhiệm retry chính** cho một thao tác, hoặc phân chia phạm vi có giới hạn rõ.
4. Chỉ retry khi lỗi có khả năng tạm thời **và** thao tác có ngữ nghĩa thực hiện lại an toàn.
5. Thiết kế deadline tổng, backoff, jitter, retry budget, backpressure và observability.
6. Xử lý đúng kết quả ghi **UNKNOWN** khi server có thể đã commit nhưng ACK bị mất.

## 2. Retry là gì và nó không phải là gì?

**Retry** là thực hiện lại cùng một thao tác hoặc một đơn vị công việc sau khi một lượt trước thất bại hoặc có kết quả không đủ rõ.

Cần phân biệt với:

| Cơ chế | Ý nghĩa | Có phải luôn phát lại yêu cầu nghiệp vụ? |
| --- | --- | --- |
| **Retry một lệnh** | Phát lại command/read/query tới database | Có thể, theo API và loại lỗi |
| **Retry transaction** | Chạy lại một transaction/callback theo quy tắc driver | Có thể chạy lại nhiều statement |
| **Reconnect** | Tạo lại đường truyền TCP/TLS sau mất kết nối | Không đồng nghĩa lệnh đã gửi được thực thi lại an toàn |
| **Failover / server selection** | Chọn node khác đủ điều kiện | Có thể thay node mà chưa phát lại toàn use case |
| **Circuit breaker** | Từ chối nhanh khi dependency đang lỗi | Không phải retry |
| **Timeout / deadline** | Giới hạn thời gian chờ cho thao tác | Không hủy được mọi tác dụng đã xảy ra ở server |
| **Queue redelivery** | Broker giao lại message chưa ACK | Có thể xử lý lại toàn bộ event |
| **Compensation** | Thực hiện tác vụ bù sau một bước đã commit | Không tương đương rollback ACID xuyên kho |

Một client tái kết nối thành công không chứng minh một lệnh vừa timeout **chưa chạy**. Và transaction callback được driver chạy lại có thể lặp cả đoạn mã Java bên trong callback, không chỉ một gói TCP.

### 2.1. “Spring tự retry” có đúng không?

**Không mặc định.** Spring Framework, Spring Data và `@Transactional` không tự động retry mọi exception. Retry chỉ xuất hiện khi ứng dụng bật/cấu hình một cơ chế, chẳng hạn Spring Retry (`@EnableRetry`, `@Retryable` hoặc `RetryTemplate`), Resilience4j, interceptor của HTTP client, logic tự viết hoặc các cơ chế riêng của Spring Kafka/broker.

Tương tự, **exception translation** của Spring Data chuyển ngoại lệ driver thành nhóm `DataAccessException` không phải là hành động retry. Tên lớp exception chỉ giúp phân loại; bản thân việc chuyển loại không gửi lệnh lần hai.

Vì vậy phải **kiểm kê cấu hình đang chạy**, không suy đoán có hay không retry chỉ từ việc dự án dùng Spring Boot.

## 3. Retry khuếch đại tải theo cấp số nhân

Giả sử gateway cho **2 attempts**, Spring Retry cho **3 attempts** và driver cho **2 attempts** trên một truy vấn đọc đủ điều kiện. Trần lý thuyết:

```text
HTTP request
└── Gateway attempt 1
    └── Spring attempt 1
        ├── Driver attempt 1
        └── Driver attempt 2
    └── Spring attempt 2
        ├── Driver attempt 1
        └── Driver attempt 2
    └── Spring attempt 3
        ├── Driver attempt 1
        └── Driver attempt 2
└── Gateway attempt 2
    └── Spring attempt 1..3, mỗi attempt có Driver attempt 1..2

Tổng tối đa: 2 × 3 × 2 = 12 database attempts
```

Nếu có **200 request** cùng gặp lỗi thoáng qua, lượng attempt tối đa tăng từ 200 lên **2.400**. Với database đang ở giới hạn CPU, connection pool hoặc queue, tải bổ sung có thể làm quá trình phục hồi khó hơn.

### 3.1. Tại sao backoff ở từng tầng chưa đủ?

Giả sử driver đợi trước retry, Spring lại đợi giữa các lượt gọi driver và gateway tiếp tục đợi trước khi phát lại cả request. Tổng latency có thể cộng dồn nhiều chu kỳ đợi; request chạm timeout của client ngay cả khi một attempt đơn lẻ chưa quá chậm.

Mỗi tầng còn có thể đặt timeout khác nhau:

```text
Gateway deadline:        800 ms
Spring retry attempts:  3 lần
Driver request timeout: 500 ms/lần
Backoff Spring:          100 ms, 200 ms
```

Nếu không có **deadline tổng**, cấu hình trên không thể hoàn tất ba lượt driver trong 800 ms. Lúc gateway hết thời gian rồi retry toàn request, server vẫn có thể đang xử lý một số thao tác trước đó.

Backoff giảm tốc độ gửi lại giữa các attempt, nhưng **không thay thế** việc chọn một retry owner, đặt giới hạn tổng và hủy/bỏ công việc quá hạn ở những điểm cho phép.

### 3.2. Điều gì nguy hiểm khi nhiều replica cùng retry?

Một node database ngừng phục vụ 10 giây. Hàng chục replica Java cùng gặp timeout và khởi động retry với lịch giống hệt nhau:

```text
T0:        500 requests thất bại
T0+100ms: 500 retries cùng lúc
T0+300ms: 500 retries cùng lúc
T0+700ms: 500 retries cùng lúc
```

Hiện tượng này là **thundering herd**. Randomized jitter giúp phân tán thời điểm gửi lại, nhưng nếu không giới hạn số lệnh in-flight và retry budget thì tổng tải vẫn có thể quá cao.

## 4. Hai điều kiện trước khi retry: lỗi tạm thời và thao tác an toàn

Một chính sách retry tốt phải trả lời **cả hai câu hỏi**:

1. **Lỗi có khả năng tự phục hồi khi thử lại trong thời gian hợp lý không?**
2. **Thực thi lại có giữ đúng kết quả nghiệp vụ không, kể cả khi lượt trước đã được server áp dụng?**

Chỉ đáp ứng câu hỏi thứ nhất là chưa đủ. Network timeout có thể hết ở lần sau, nhưng một lần `INCR` Redis hoặc trừ tiền có thể đã được thực hiện. Retry mù sẽ tạo **hai tác dụng**.

### 4.1. Bảng phân loại ban đầu

| Tình huống | Có nên retry tự động? | Lý do |
| --- | --- | --- |
| Đọc theo ID bị lỗi mạng ngắn hạn | Có thể, nếu còn deadline và có giới hạn | Thường không tạo side effect |
| Không tìm thấy khóa | Thông thường không | `NOT_FOUND` là kết quả hợp lệ, không phải transport failure |
| MongoDB lỗi validation/schema | Không | Gửi lại cùng dữ liệu không sửa được lỗi |
| Cassandra LWT `[applied]=false` | Không theo cơ chế retry lỗi hạ tầng | Điều kiện bị từ chối; cần xử lý conflict |
| Neo4j constraint violation | Không retry nguyên xi | Cần thay dữ liệu/ý định nghiệp vụ |
| Redis `INCR` timeout sau gửi | Không retry mù | Có thể tăng hai lần |
| MongoDB write concern/transport timeout sau gửi | Cần phân loại, có thể `UNKNOWN` | Không chứng minh chưa commit |
| Connection reset trước khi request thật sự được gửi, có bằng chứng | Có thể nếu thao tác đủ điều kiện | Phải biết rõ giai đoạn lỗi và API driver |
| Pool acquisition timeout vì toàn hệ bão hòa | Thường phải giảm tải trước | Retry ngay có thể tăng nghẽn |
| Lỗi quyền, mật khẩu, TLS configuration sai | Không | Cấu hình không tự sửa chỉ sau vài mili-giây |
| Server tạm chuyển primary/leader | Có thể trong phạm vi driver hỗ trợ | Phải giữ deadline và điều kiện an toàn |

Bảng là quy tắc tư duy, **không phải danh sách tên exception dùng được cho mọi phiên bản**. Error code, label và ngữ nghĩa của driver cụ thể quyết định việc retry hợp lệ.

### 4.2. Đọc cũng có thể mang side effect ở cấp ứng dụng

Một hàm tên `getProduct()` có thể đồng thời ghi audit, làm nóng cache, gửi analytics hoặc tăng lượt xem. Nếu Spring Retry lặp **toàn service method**, các tác dụng này cũng bị lặp, dù truy vấn cơ sở dữ liệu bên trong là read-only.

Do đó đơn vị retry nên đủ nhỏ: **lặp đúng thao tác đọc**, không lặp các hiệu ứng bên ngoài chỉ vì tên service có chữ “get”.

## 5. Idempotency: yếu tố quyết định an toàn cho ghi

**Idempotency** nghĩa là việc thực hiện lại cùng một ý định sẽ không tạo thêm hiệu ứng nghiệp vụ vượt ngoài một lần thực hiện theo contract.

Ví dụ:

- Gán trạng thái cố định `SET status=ACTIVE` có vẻ idempotent ở mức key, nhưng nếu một người khác vừa đổi thành `PAUSED`, retry trễ có thể **ghi lùi trạng thái**.
- `INCR counter` không idempotent theo cùng ý định “tăng một lần”.
- Tạo đơn hàng với ID mới mỗi retry có thể tạo nhiều đơn.
- `UPDATE product WHERE version=7 SET ... version=8` ngăn một lần CAS cũ áp dụng hai lần, nhưng sau timeout, lượt retry có thể trả conflict dù lượt đầu đã thành công.

### 5.1. Ba lớp thường dùng cùng nhau

| Cơ chế | Giải quyết vấn đề nào? | Còn thiếu gì? |
| --- | --- | --- |
| Khóa nghiệp vụ/ID xác định | Tránh tạo vô tình nhiều bản cùng danh tính | Không tự phân biệt hai ý định cùng khóa |
| CAS / expected version | Ngăn ghi đè trạng thái đã thay đổi | Không xác nhận request nào đã thắng sau timeout |
| **Idempotency key / operation ID** | Tra cứu kết quả của cùng một ý định gửi lại | Cần lưu và tra kết quả trong ranh giới nguyên tử đáng tin |

Một request thanh toán hoặc cập nhật nhạy cảm nên có `operationId` **ổn định qua mọi attempt**, không tạo UUID mới mỗi lần retry.

### 5.2. Bẫy rất thường gặp trong code

```java
// SAI nếu retry wrapper gọi lại method này:
void placeOrder(CreateOrderCommand command) {
    String orderId = UUID.randomUUID().toString();
    orders.insert(orderId, command);
}
```

Nếu response của lần insert đầu mất, attempt tiếp theo tạo ID mới. Cách đúng đòi hỏi định nghĩa request ID ở **ranh giới tiếp nhận yêu cầu**, có unique constraint/operation record và một thuật toán đảm bảo một ý định nghiệp vụ không được áp dụng trùng.

```java
record CreateOrderCommand(
    String operationId, // giữ nguyên qua retry
    String customerId,
    List<String> productIds
) {}
```

Chỉ thêm `operationId` vào DTO chưa đủ: nó phải được **ghi/kiểm tra cùng với thay đổi** theo bảo đảm của kho, và trả kết quả cũ khi thấy yêu cầu đã xử lý.

## 6. Chọn một retry owner cho một đơn vị công việc

Một cách tránh retry lồng nhau là thiết kế rõ **tầng nào có quyền quyết định gửi lại**.

### 6.1. Ma trận phân trách nhiệm gợi ý

| Loại thao tác | Retry owner thường phù hợp | Tầng cần hạn chế |
| --- | --- | --- |
| MongoDB point read đủ điều kiện retry | Driver (nếu bật retry reads) | Spring không retry lại cùng point read không cần thiết |
| MongoDB eligible write đơn lẻ | Driver khi cơ chế retryable writes đáp ứng yêu cầu | Không thêm vòng lặp ghi toàn use case thiếu idempotency |
| Neo4j managed transaction | Neo4j driver transaction function | Spring không tự retry bao quanh `executeWrite`/`executeRead` |
| Cassandra CQL theo RetryPolicy | Driver theo statement/consistency/idempotency | Adapter không retry lại toàn batch thiếu kiểm soát |
| Redis GET đơn giản | Adapter hoặc một wrapper được chỉ định, có giới hạn | Không nhân đôi thêm retry bên HTTP/app |
| Redis INCR / transaction trạng thái | Logic nghiệp vụ có idempotency/đối soát | Không retry thô theo mọi timeout |
| Workflow nhiều kho | Application/workflow coordinator theo step và operation ID | Không lặp lại toàn saga chỉ vì một bước projection lỗi |

Đây không phải quy định “driver luôn tốt hơn Spring”. Trong nhiều ứng dụng, retry ở application là hợp lý vì cần **hiểu ý nghĩa nghiệp vụ**. Điều bắt buộc là các tầng phải phối hợp để không nhân attempts và không phát lại side effect vô tình.

### 6.2. Một nơi ghi chính sách thay vì rải trong từng repository

Ví dụ bản thiết kế:

```text
HTTP gateway
  -> deadline chung, không retry POST nhạy cảm một cách mù
Application service
  -> phân loại ý định và operationId
Storage adapter
  -> driver có retry mặc định đã được kiểm kê
NoSQL driver
  -> retry các lỗi/command được tài liệu cho phép
Database
```

Nếu một thao tác cần retry ở cấp application, **tài liệu hóa tương tác với retry của driver**: hoặc tắt retry chồng lặp khi có thể và an toàn, hoặc chấp nhận có hai mức nhưng tính **cả attempts, deadline và idempotency** trong một budget. Không “tắt tất cả retry driver” vì đôi khi driver biết nhiều hơn về request có được gửi hay chưa và có cơ chế retryable write đặc thù an toàn hơn việc application tự lặp.

### 6.3. Retry owner không nhất thiết là owner timeout

Deadline tổng thường do request/application boundary sở hữu. Driver vẫn cần connect/socket/request timeout cục bộ. Điểm khác là **mọi lần thử phải bị giới hạn bởi ngân sách thời gian còn lại**, chứ mỗi lần lại được cấp trọn một timeout lớn.

## 7. Spring Retry: tránh chú thích `@Retryable` trên service có nhiều side effect

Giả sử service:

```java
@Service
public class CheckoutService {
    @Retryable(
        retryFor = RuntimeException.class,
        maxAttempts = 3
    )
    public Receipt checkout(CheckoutCommand command) {
        inventory.reserve(command);
        paymentGateway.charge(command);
        orderRepository.save(command);
        emailService.sendConfirmation(command);
        return Receipt.ok();
    }
}
```

Đây là **anti-pattern minh họa**:

- Bất cứ `RuntimeException` nào, kể cả lỗi validation hoặc thiếu quyền, đều có thể kích hoạt retry.
- Nếu `paymentGateway.charge` thành công rồi `orderRepository.save` timeout, callback chạy lại có thể tính tiền hai lần.
- Nếu `emailService` lỗi, service chạy lại cả reserve/charge/save dù các bước trước đã áp dụng.
- Nếu bên trong repository còn có driver retry, số lần thử nhân lên.

**Không bao toàn bộ use case nhiều side effect bằng retry rộng** khi chưa thiết kế idempotency, bước bù, transaction và sổ kết quả.

### 7.1. Giới hạn retry cho một thao tác đọc

Nếu quyết định **Spring là retry owner** cho một thao tác đọc idempotent cụ thể, có thể cấu hình riêng:

```java
@Configuration
@EnableRetry
class RetryConfiguration {
}

@Service
public class ProductLookup {
    private final ProductReadPort readPort;

    ProductLookup(ProductReadPort readPort) {
        this.readPort = readPort;
    }

    @Retryable(
        retryFor = TemporarilyUnavailableException.class,
        maxAttempts = 3,
        backoff = @Backoff(
            delay = 100,
            multiplier = 2.0,
            maxDelay = 300
        )
    )
    public Product loadFromStore(String id) {
        return readPort.findRequired(id);
    }
}
```

Trong ví dụ:

- `TemporarilyUnavailableException` là exception **ứng dụng tự định nghĩa** sau khi adapter phân loại lỗi.
- Lệnh đọc phải thực sự an toàn khi gọi lại.
- Annotation chỉ hoạt động khi Spring Retry/AOP được cấu hình phù hợp và lời gọi **đi qua proxy**.
- Phải kiểm tra và phối hợp với driver retry đang có; nếu driver cũng retry thì vẫn có nhiều tầng. Cấu hình này **không tự đảm bảo deadline tổng**.

Có thể dùng `RetryTemplate` hoặc Resilience4j để đặt chính sách rõ hơn (ví dụ predicate, retry event, budget), nhưng không nên đồng thời lồng thêm một cơ chế khác chỉ để “chắc ăn”.

### 7.2. Spring proxy và self-invocation

Trong mô hình AOP proxy thông thường:

```java
@Service
class CatalogService {
    public Product get(String id) {
        return loadWithRetry(id);  // gọi nội bộ: có thể BỎ QUA proxy
    }

    @Retryable(
        retryFor = TemporarilyUnavailableException.class,
        maxAttempts = 3
    )
    public Product loadWithRetry(String id) {
        return ...;
    }
}
```

Lời gọi `this.loadWithRetry()` từ cùng object thường không đi qua proxy nên `@Retryable` có thể không được áp dụng như mong đợi. Điều này khiến môi trường có nơi retry, có nơi không. Tách method retry ra bean được inject và kiểm thử số attempts thực tế, hoặc dùng cấu hình AOP thích hợp thay vì dựa vào giả định.

### 7.3. `@Transactional` và thứ tự advice

`@Transactional` không phải retry. Khi kết hợp `@Transactional` và `@Retryable` trên cùng hoặc các method lồng nhau, phải hiểu **thứ tự interceptor** và nơi transaction bắt đầu/kết thúc cho mỗi attempt.

Một cấu trúc cần cân nhắc là **mỗi attempt tạo một transaction riêng** (khi nghiệp vụ cho phép) thay vì retry bên trong một transaction đã bị đánh dấu rollback. Tuy vậy, nếu transaction bao nhiều bước hoặc đã phát side effect ra ngoài, retry cả transaction có thể lặp tác dụng đó.

Tránh dựa vào thứ tự mặc định mà không kiểm chứng bằng test. Với MongoDB/Neo4j, các callback transaction của driver còn có cơ chế retry riêng; kết hợp nhiều lớp càng cần rà soát.

## 8. MongoDB Java Driver: retryable reads/writes và callback transaction

MongoDB Java Driver có các cơ chế **retryable reads** và **retryable writes** cho những thao tác đủ điều kiện, với những ràng buộc về deployment, topology và command.

### 8.1. Phân biệt phạm vi retry của driver

- **Retryable reads:** driver có thể thử lại một số thao tác đọc khi gặp lỗi phù hợp.
- **Retryable writes:** driver có thể thử lại các lệnh ghi thuộc loại hỗ trợ, theo điều kiện và cơ chế nhận dạng thao tác của MongoDB.
- **Transaction callback:** API tiện ích như `ClientSession.withTransaction` có thể retry transaction callback hoặc commit theo các loại lỗi/label được hỗ trợ.

Không thể kết luận “driver luôn thử lại tất cả lệnh” hoặc “bất kỳ update nào cũng an toàn khi application lặp lại”. Thao tác không đủ điều kiện có thể lỗi trực tiếp; những lựa chọn như write concern và topology ảnh hưởng bảo đảm.

### 8.2. Cấu hình minh họa

```java
MongoClientSettings settings = MongoClientSettings.builder()
    .applyConnectionString(new ConnectionString(mongoUri))
    .retryReads(true)
    .retryWrites(true)
    .build();

MongoClient client = MongoClients.create(settings);
```

Khi giữ cơ chế retry này, **không bọc tất cả MongoRepository bằng Spring `@Retryable(RuntimeException.class)`** theo thói quen. Đối với từng use case, xác định trường hợp lỗi nào driver đã xử lý và trường hợp nào cần trả lỗi/`UNKNOWN` ra application.

Các tùy chọn có thể tắt retry ở driver trong tình huống được thiết kế đặc biệt (ví dụ cấu hình `retryReads(false)`, `retryWrites(false)` hoặc connection string tương ứng), nhưng **tắt retryable writes không làm application tự có bảo đảm idempotency**. Lựa chọn phải dựa trên semantics và nhu cầu thật.

### 8.3. Transaction callback có thể chạy lại

```java
try (ClientSession session = client.startSession()) {
    session.withTransaction(() -> {
        products.updateOne(
            session,
            Filters.eq("_id", productId),
            Updates.set("status", "ACTIVE")
        );
        outbox.insertOne(
            session, new Document("eventId", eventId)
        );
        return null;
    });
}
```

Ví dụ nêu mục đích: cập nhật sản phẩm và outbox trong **cùng transaction MongoDB**; cần có uniqueness/idempotency khi xử lý `eventId` và mọi precondition nghiệp vụ.

**Không làm** trong callback:

```java
session.withTransaction(() -> {
    products.updateOne(session, ...);
    paymentGateway.charge(...); // Side effect ngoài transaction!
    emailService.send(...);      // Có thể bị lặp nếu callback retry
    return null;
});
```

Nếu callback bị chạy lại, MongoDB có thể rollback các ghi thuộc transaction thất bại trước đó, nhưng không rollback cuộc gọi HTTP hoặc email bên ngoài. Dùng outbox và consumer xử lý sau commit nếu cần phát sự kiện đáng tin cậy.

### 8.4. Lỗi với kết quả commit chưa rõ

Có những trường hợp driver gặp lỗi tại giai đoạn commit hoặc mất ACK mà **không thể xác định chắc** kết quả cuối. MongoDB cung cấp error labels và quy tắc xử lý riêng cho transaction, ví dụ các loại lỗi có thể yêu cầu retry commit hay retry transaction theo hướng dẫn driver.

Ứng dụng không nên bắt mọi `MongoException` rồi gọi lại **toàn create-order service**. Nếu server đã commit transaction, việc tạo order mới với ID khác có thể gây trùng. Cần operation ID, tra kết quả và chính sách riêng cho các trường hợp chưa xác định.

## 9. Redis/Lettuce: auto-reconnect không đồng nghĩa retry lệnh an toàn

Lettuce dùng connection có trạng thái và hỗ trợ tái kết nối theo cấu hình. Khi network chập chờn, một số lệnh có thể ở hàng đợi, chờ được gửi hoặc có kết quả chưa rõ. Chính sách ở đây khác MongoDB retryable writes.

### 9.1. Lệnh nào dễ retry hơn?

| Lệnh/nhóm | Nhận định ban đầu | Lưu ý |
| --- | --- | --- |
| `GET` | Có thể retry khi cần, giới hạn deadline | Dữ liệu có thể đổi giữa các lần đọc |
| `EXISTS` | Thường không tạo side effect | Kết quả phản ánh thời điểm đọc lại |
| `SET key fixedValue` | Có vẻ idempotent tại key | Retry trễ có thể ghi đè thay đổi mới |
| `DEL key` | Trạng thái đích “không có key” có vẻ idempotent | Key có thể được tạo lại giữa hai lần gửi |
| `INCR`, `DECR` | **Không retry mù** | Có thể tăng/giảm hai lần |
| `LPUSH`, `RPUSH` | **Không retry mù** | Có thể thêm phần tử hai lần |
| `MULTI/EXEC` | Cần kiểm tra trạng thái connection và kết quả | ACK mất có thể làm commit không rõ |
| Lua script thay đổi nhiều field | Phụ thuộc script | Script atomic ở Redis không mặc định idempotent khi chạy hai lần |

### 9.2. Cấu hình reconnection là chính sách transport

Lettuce có tùy chọn quản lý reconnect và hành vi command khi mất kết nối. Nó không cho phép ứng dụng khẳng định một lần timeout nghĩa là Redis chưa thực thi command.

Ví dụ:

```java
RedisClient redisClient = RedisClient.create(redisUri);

StatefulRedisConnection<String, String> connection =
    redisClient.connect();

RedisCommands<String, String> commands =
    connection.sync();

String value = commands.get("product:P-101");

// Khi shutdown: connection.close(); redisClient.shutdown();
```

Trong production, cần thiết lập command timeout, số lệnh đang chờ, reconnect, backpressure và các chính sách khi connection không sẵn sàng. **Đừng** gọi `commands.incr(...)` bên trong vòng retry tùy ý chỉ vì bắt được `RedisException` hoặc `RedisCommandTimeoutException`.

### 9.3. Lua script với operation ID khi cần chính xác một lần

Nếu nghiệp vụ bắt buộc “một request chỉ tăng counter một lần”, có thể thiết kế Lua script **kiểm tra operation ID và thực hiện tăng trong cùng một script** trên các key cùng slot/instance phù hợp.

Phác thảo:

```lua
-- KEYS[1]: counter key
-- KEYS[2]: processed operations set
-- ARGV[1]: operationId
--
-- Ví dụ khái niệm: cần thiết kế TTL/retention và xử lý khi set
-- operations tăng quá lớn; hai key phải cùng slot nếu dùng Cluster.

if redis.call('SISMEMBER', KEYS[2], ARGV[1]) == 1 then
    return {0, redis.call('GET', KEYS[1])}
end

local after = redis.call('INCR', KEYS[1])
redis.call('SADD', KEYS[2], ARGV[1])
return {1, after}
```

Script minh họa cách đặt **kiểm tra + cập nhật + đánh dấu** trong một phạm vi atomic Redis; không phải thiết kế production hoàn chỉnh. Phải xử lý script error, giá trị counter không hợp lệ, bộ nhớ của tập operation IDs, TTL sao cho marker **không hết hạn trước khi request có thể được retry**, replication/failover và khả năng đọc kết quả sau timeout. Nếu cần phản hồi đúng y hệt cho request đã xử lý, phải lưu **kết quả theo operation ID**, không chỉ cờ đã xử lý.

### 9.4. Retry sai trong cache-aside

Giả sử Redis timeout khi đọc, service quyết định fallback MongoDB. Nếu đồng thời Spring Retry lại toàn `ProductService.get`, ứng dụng có thể vừa retry cache nhiều lần vừa gọi nguồn nhiều lần, tạo **cache stampede**.

Với cache không phải nguồn thẩm quyền, nên có quy tắc rõ: sau một lỗi/miss, fallback nguồn với bounded concurrency, có thể dùng single-flight hoặc TTL jitter để tránh nhiều request cùng tải một key. Đừng biến lỗi cache không quan trọng thành retry storm ở database nguồn.

## 10. Cassandra Java Driver: RetryPolicy, idempotence và consistency

Cassandra Java Driver 4.x có cơ chế chính sách retry và xử lý một số lỗi truy vấn theo ngữ nghĩa của driver. Cấu hình policy cần phù hợp với **consistency level**, loại lỗi và câu CQL.

### 10.1. Không tự coi mọi statement là idempotent

Một statement idempotent có cùng hiệu ứng dữ liệu khi thực thi lại trong điều kiện hợp đồng được định nghĩa. Trong Cassandra:

- Một upsert giá trị cố định có thể được xem là idempotent trong một số điều kiện, nhưng timestamp server, TTL, counter hoặc các side effect liên quan có thể thay đổi ngữ nghĩa.
- CQL counter update thông thường **không được retry mù** khi có khả năng lượt đầu đã áp dụng.
- LWT `IF version = ?` cần kiểm tra `[applied]`; một lần timeout chưa chứng minh điều kiện đã không thỏa.
- Batch nhiều partition không tự biến thành transaction SQL và không cho phép retry tùy ý.

### 10.2. Khai báo idempotence phải đúng với câu lệnh

```java
PreparedStatement prepared = cqlSession.prepare(
    "SELECT name FROM product_by_id WHERE product_id = ?"
);

BoundStatement statement = prepared.bind(productId)
    .setIdempotent(true)
    .setConsistencyLevel(
        DefaultConsistencyLevel.LOCAL_QUORUM
    );

Row row = cqlSession.execute(statement).one();
```

Đoạn này dùng `SELECT` theo partition key, không có side effect ứng dụng và có thể phân loại idempotent theo đúng mục đích. Không gọi `setIdempotent(true)` như một mẹo chung “bật retry cho nhanh” trên mọi `INSERT`, `UPDATE` hoặc counter.

### 10.3. Retry policy có biết điều gì application không biết?

Driver có thông tin như loại lỗi đọc/ghi, số replica đáp ứng, loại request/consistency, khả năng gửi lại theo chính sách. Vì vậy một RetryPolicy ở driver có thể đưa ra quyết định tốt hơn một `catch (Exception) { retry(); }` ở service.

Tuy nhiên policy vẫn **không hiểu hoàn toàn ý định nghiệp vụ**, như “đây là lần trừ tồn kho duy nhất cho đơn hàng X”. Với mutation có thể tạo tác dụng trùng, tầng nghiệp vụ cần operation ID/condition và đối soát.

### 10.4. LWT conflict là kết quả, không phải lỗi retryable

```java
PreparedStatement cas = cqlSession.prepare(
    "UPDATE product_by_id " +
    "SET name = ?, version = ? " +
    "WHERE product_id = ? IF version = ?"
);

Row result = cqlSession.execute(
    cas.bind(newName, nextVersion, productId, expectedVersion)
).one();

if (result == null) {
    throw new IllegalStateException("Missing LWT result");
}
boolean applied = result.getBoolean("[applied]");

if (!applied) {
    // VERSION_CONFLICT theo hợp đồng nghiệp vụ.
    // Không retry lại cùng expectedVersion như xử lý transient error.
}
```

Dù lời gọi `execute` không ném exception, `[applied] = false` vẫn là một kết quả điều kiện không thỏa. Retry nhiều tầng trên “mọi kết quả không thành công” làm tăng tải Paxos/LWT và không giải quyết contention.

## 11. Neo4j Java Driver: managed transaction function có thể chạy lại

Neo4j Java Driver có `Session.executeRead` và `Session.executeWrite` (trên các phiên bản hỗ trợ) thực thi **managed transaction functions**. Driver có thể tự retry callback cho một số lỗi transient.

### 11.1. Ví dụ transaction callback

```java
try (Session session = driver.session()) {
    session.executeWrite(tx -> {
        tx.run(
            "MATCH (p:Product {id: $id}) " +
            "SET p.name = $name",
            Map.of("id", productId, "name", newName)
        ).consume();

        return null;
    });
}
```

Nếu driver retry callback, phần chạy lại là **nội dung callback**, có thể bao gồm nhiều query. Không đặt email, charge API, ghi file hoặc phát event ngoài Neo4j trong callback khi chúng không idempotent.

### 11.2. Lồng thêm Spring Retry có thể nhân transaction attempts

```java
@Retryable(
    retryFor = RuntimeException.class,
    maxAttempts = 3
)
public void updateGraph(String id, String name) {
    try (Session session = driver.session()) {
        session.executeWrite(tx -> {
            tx.run("...", Map.of("id", id, "name", name))
              .consume();
            return null;
        });
    }
}
```

Đây là **anti-pattern nếu không có chủ ý và budget**: Neo4j driver có thể đã retry transaction function trước khi cuối cùng ném exception; Spring khởi tạo một session và chạy **toàn transaction** nhiều lần nữa. Nếu service còn xử lý side effect ngoài transaction, mức rủi ro tăng.

Tốt hơn là xác định **driver là retry owner** cho managed transaction theo chính sách lỗi của Neo4j, dùng giới hạn thời gian thử lại có cấu hình và để application xử lý failure/unknown sau khi driver kết thúc.

### 11.3. Retry time-based, không phải lúc nào có số attempts cố định

Neo4j Driver có cấu hình thời gian tối đa dành cho managed-transaction retries, ví dụ thuộc `Config` trong những phiên bản driver hỗ trợ. Vì thế **không nên tính trần attempt Neo4j bằng một số cố định** trừ khi đã đo hoặc có cấu hình thật.

Phải cân đối tổng thời gian retry của driver với HTTP deadline và timeout của những dependency khác. Một retry còn trong budget của driver nhưng đã quá deadline caller vẫn có thể tạo tải thừa.

### 11.4. Auto-commit khác managed transaction

Lệnh chạy theo auto-commit, explicit transaction và managed transaction có **đường xử lý lỗi/retry khác nhau**. Không suy ra một câu Cypher bất kỳ đều được driver retry chỉ vì `executeWrite` có cơ chế đó. Tương tự, một transaction commit ở Neo4j không rollback tác dụng đã gửi đến MongoDB, Redis hoặc broker.

## 12. So sánh bốn driver qua lăng kính retry

| Hệ/Java driver | Cơ chế thường cần kiểm kê | Loại thao tác phải đặc biệt thận trọng | Hướng chính sách |
| --- | --- | --- | --- |
| **MongoDB Sync Driver** | Retryable reads/writes, transaction callback, commit retry | Ghi sau timeout, side effect trong `withTransaction` | Để driver xử lý các loại retry hỗ trợ; app có operation ID và không retry toàn workflow mù |
| **Redis Lettuce** | Reconnect, command queue/replay behavior, timeout, custom retry | `INCR`, `LPUSH`, Lua, `MULTI/EXEC`, cached write | Chọn adapter/app owner theo lệnh; kiểm soát command uncertainty và TTL |
| **Cassandra Driver 4.x** | RetryPolicy, speculative execution nếu bật, idempotence flag | Counter, LWT, TTL/timestamp-sensitive mutation | Policy gắn với statement và loại lỗi; không lồng fan-out retry ở Spring |
| **Neo4j Driver** | Managed transaction callback retry, routing/failover | Callback có external side effect, ghi không idempotent | Driver sở hữu retry transaction; application xử lý sau cùng |
| **Spring/app** | `@Retryable`, `RetryTemplate`, Resilience4j, vòng lặp tự viết, broker redelivery | Service gọi nhiều database/gateway | Chỉ retry bước có hợp đồng rõ, với budget chung |

**Speculative execution** trong một số driver là việc gửi thêm một attempt khi request chưa hoàn tất đủ nhanh, không phải retry sau khi lỗi. Nó vẫn có thể **nhân tải** và chỉ nên áp dụng cho thao tác thật sự an toàn theo hợp đồng.

## 13. Không retry cả chuỗi thao tác phân tán

Một use case cập nhật sản phẩm:

```text
1. MongoDB: sửa giá (nguồn sự thật)
2. Redis: DEL cache
3. Neo4j: cập nhật graph projection
4. Cassandra: ghi event thống kê
5. HTTP: trả response
```

Nếu bọc cả hàm bằng `@Retryable` và bước 3 lỗi sau bước 1 thành công, attempt tiếp theo có thể chạy lại bước 1, thậm chí đổi version, tạo outbox/event trùng hoặc đưa dữ liệu vào trạng thái sai.

### 13.1. Sơ đồ đường đi có thể gây lỗi

```mermaid
flowchart TD
    A["Spring @Retryable - whole service"] --> M["MongoDB write"]
    M --> R["Redis invalidate"]
    R --> N["Neo4j projection"]
    N --> C["Cassandra event"]
    N -->|Timeout| X["Spring retry service"]
    X --> M
```

Điểm nguy hiểm là **retry ở service bắt đầu lại từ MongoDB**, dù MongoDB đã commit trước lần lỗi.

### 13.2. Chọn nguồn thẩm quyền và workflow riêng

Mẫu tốt hơn:

```mermaid
flowchart TD
    API["Java application service"] --> DB["MongoDB transaction\nsource change + outbox"]
    DB --> RESP["Trả kết quả nguồn đã commit"]
    DB --> PUB["Outbox publisher"]
    PUB --> BUS["Broker"]
    BUS --> R["Redis invalidation consumer"]
    BUS --> N["Neo4j projection consumer"]
    BUS --> C["Cassandra event consumer"]

    R --> RD["Retry riêng theo eventId"]
    N --> ND["Retry riêng theo eventId/version"]
    C --> CD["Retry riêng theo eventId"]
```

Lưu ý:

- Ghi nguồn và outbox trong **cùng một transaction được kho hỗ trợ**.
- Publisher có thể phát event trùng khi mất ACK; consumer phải idempotent.
- Mỗi consumer retry **đúng một bước** theo operation/event ID, không yêu cầu lặp cả API.
- Khi consumer tạm lỗi lâu, quản lý hàng đợi/delay/dead-letter và đối soát, tránh vòng lặp quá nhanh.
- API cần công bố trạng thái rõ: **nguồn đã commit** khác **tất cả projection đã đồng bộ**.

Nếu một business invariant bắt buộc atomicity xuyên nhiều kho, outbox/eventual consistency không tự thỏa điều đó. Có thể phải đổi ranh giới dữ liệu hoặc dùng workflow có trạng thái và compensation thiết kế chính thức.

## 14. Retry budget: cả attempts, thời gian và mức tải

Một retry policy đầy đủ nên giới hạn:

1. **Số attempts:** bao gồm attempt đầu tiên. Ví dụ `maxAttempts=3` nghĩa là tối đa ba lượt gọi ở tầng đó, không phải ba lượt retry cộng một.
2. **Deadline tổng:** thời gian tối đa từ đầu đến khi không còn chờ thêm.
3. **Thời gian một attempt:** connect/read/request timeout của dependency.
4. **Backoff/jitter:** khoảng cách và độ ngẫu nhiên giữa các lần thử.
5. **Concurrency/bulkhead:** số request được phép chạy đồng thời.
6. **Retry budget toàn hệ:** tỉ lệ hoặc số retry bổ sung cho phép so với request mới, đặc biệt khi outage.
7. **Cancellation:** khi caller đã hủy, không tiếp tục gửi lệnh mới không còn ý nghĩa; hiểu rằng hủy phía client không rollback server.

### 14.1. Ví dụ phân bổ thời gian

Một endpoint có deadline 900 ms. Sau validation, auth và serialization dự kiến còn ~650 ms cho bước DB. Có thể chọn:

```text
Deadline request: 900 ms
Budget DB:        tối đa 650 ms
Attempt 1:        timeout 200 ms
Backoff + jitter: 50..100 ms
Attempt 2:        timeout <= thời gian còn lại
Return/fallback:  trước deadline request
```

Các con số chỉ minh họa. **Không** cấu hình Spring thử 3 lần, mỗi lần driver timeout 500 ms rồi trông đợi endpoint hoàn tất trong 900 ms.

### 14.2. Cơ chế dừng khi đã quá hạn

Pseudocode:

```java
long deadlineNanos = System.nanoTime()
    + totalBudget.toNanos();

for (int attempt = 1; attempt <= maxAttempts; attempt++) {
    long remainingNanos =
        deadlineNanos - System.nanoTime();

    if (remainingNanos <= 0) {
        throw new DeadlineExceededException();
    }

    // Phải truyền một per-attempt timeout <= remainingNanos
    // tới client/driver phù hợp, không chỉ kiểm tra ở Java.
    try {
        return store.readWithTimeout(
            productId, Duration.ofNanos(remainingNanos)
        );
    } catch (TemporarilyUnavailableException ex) {
        if (attempt == maxAttempts ||
            !retryClassifier.canRetry(ex)) {
            throw ex;
        }

        Duration pause = backoffWithJitter(attempt);
        if (pause.toNanos() >=
            deadlineNanos - System.nanoTime()) {
            throw new DeadlineExceededException();
        }

        // Sleep hoặc scheduler phù hợp với mô hình sync/async.
        pauseBeforeNextAttempt(pause);
    }
}
throw new IllegalStateException("Unreachable");
```

Các lớp `DeadlineExceededException`, `TemporarilyUnavailableException` và helper trong ví dụ là **khái niệm do ứng dụng tự triển khai**, không phải API có sẵn của mọi driver. Trong production cần bảo toàn trạng thái interrupt, không block event loop của Lettuce/Netty và xử lý cancellation theo API bất đồng bộ tương ứng.

### 14.3. Exponential backoff có jitter

Một cách thiết kế:

```text
maxDelay = 1.000 ms
base = 100 ms

attempt 1 failure: delay tùy chính sách, không > base
attempt 2 failure: delay tối đa 200 ms
attempt 3 failure: delay tối đa 400 ms
...
Giới hạn ở maxDelay; thêm random jitter.
```

Ví dụ *full jitter*: chọn ngẫu nhiên trong `[0, min(maxDelay, base × 2^k)]`. Cần giới hạn overflow khi tính mũ và luôn cắt theo deadline còn lại. Không dùng một lịch cố định cho mọi replica nếu có nguy cơ thundering herd.

### 14.4. Vì sao retry budget còn quan trọng khi request riêng lẻ an toàn?

Nếu tất cả 10.000 request đọc đều retry đúng một lần khi database ngừng hoạt động, tải vẫn tăng gần gấp đôi đúng lúc nguồn không còn khả năng xử lý. Retry budget giúp **cắt bớt các retry phụ** để giữ capacity cho request mới và quá trình phục hồi. Circuit breaker/bulkhead/load shedding có thể hữu ích bên cạnh retry, nhưng mỗi cơ chế phải có trách nhiệm và metric rõ.

## 15. Phân loại lỗi tại adapter, không lan truyền tùy tiện exception driver

Application service nên hiểu **hành vi và trách nhiệm** thay vì phụ thuộc tất cả tên lỗi của MongoDB, Redis, Cassandra hay Neo4j.

Một mô hình:

```java
public enum FailureKind {
    VALIDATION,
    NOT_FOUND,
    CONFLICT,
    AUTHORIZATION,
    TEMPORARY_UNAVAILABLE,
    OVERLOADED,
    TIMEOUT_UNKNOWN_COMMIT,
    PERMANENT_STORAGE_FAILURE
}

public record StoreFailure(
    FailureKind kind,
    String safeCode,
    boolean retryPermitted,
    String operationId
) {}
```

Trường `retryPermitted` không nên được tính chỉ từ mã exception; phải xem **thao tác cụ thể**, trạng thái đã gửi, idempotency và deadline. Cũng không nên cho phép caller tự gửi lại chỉ vì `retryPermitted=true` nếu caller không sở hữu retry.

### 15.1. Phân biệt bốn trạng thái sau ghi

| Tình huống | Kết luận | Hướng xử lý |
| --- | --- | --- |
| Có ACK thành công đúng mức đã yêu cầu | `APPLIED` | Trả kết quả |
| CAS/LWT nhận phản hồi điều kiện sai | `CONFLICT` | Người gọi tải lại/merge, không retry hạ tầng |
| Validate thất bại trước khi gửi | `REJECTED` | Sửa input |
| Mất response sau khi có thể đã gửi và commit | `UNKNOWN` | Tra operation record/đối soát, không tự khẳng định thất bại |

`UNKNOWN` là lý do đặc biệt để **không lặp thao tác mutation mù**. Một số driver hỗ trợ retry cho những command có cơ chế nhận dạng transaction/statement đủ an toàn; đó là chính sách của chính driver theo điều kiện của nó, không cho phép application tự khởi tạo một ý định mới.

### 15.2. Không coi NOT_FOUND là lỗi retryable

Repository có thể trả `Optional.empty()` khi không tìm thấy sản phẩm. Nếu service ném exception “không tồn tại” rồi Spring tự retry ba lần, database chỉ bị truy vấn thêm vô ích. Với eventual consistency, có use case **cần chờ một projection bắt kịp**, nhưng đây là hợp đồng khác: retry/chờ có deadline dựa trên `minVersion` hoặc event ack, không đánh đồng “khóa thiếu” với “mạng lỗi”.

## 16. Retry HTTP, gateway và broker: kiểm kê bên ngoài Java service

Retry có thể diễn ra **trước khi** request tới Spring:

- Reverse proxy/API gateway có thể retry một số HTTP method/response theo cấu hình.
- Load balancer hoặc service mesh có thể tự thử lại sau lỗi kết nối.
- Một HTTP client khác trong service có thể retry request gửi sang dịch vụ phụ.
- Spring Kafka hoặc consumer framework có thể redeliver message khi chưa ACK.
- Scheduler/job có thể chạy lại tác vụ sau restart hoặc failure.

Nếu business action phải thực hiện đúng một lần theo ý định, **chỉ tắt Spring Retry không đủ**. Cần nhìn toàn bộ chuỗi call và bảo đảm operation ID không đổi qua redelivery/HTTP retries.

### 16.1. HTTP method không tự chứng minh idempotency của toàn workflow

GET được kỳ vọng safe theo HTTP semantics, nhưng code sai có thể có side effect. PUT được mô tả idempotent về ý định cập nhật resource, nhưng nếu service thực hiện thanh toán hoặc phát thông báo mỗi lượt, behavior thực tế có thể không idempotent.

POST thông thường **không nên retry mù** khi không có cơ chế idempotency. Nếu gateway retry POST sau mất ACK, cả hai HTTP request có thể đến server; cần idempotency key và cơ chế lưu kết quả bền vững để tránh lặp.

### 16.2. Redelivery là lặp toàn consumer, không phải retry một statement

Ví dụ consumer Neo4j:

```text
Receive ProductUpdated(eventId=evt-101, version=9)
  -> Update Neo4j transaction committed
  -> Consumer crashes before ACK
Broker delivers evt-101 again
```

Lúc này consumer phải phát hiện **event đã xử lý** hoặc áp dụng update có điều kiện theo version. Không dựa vào việc Neo4j managed transaction đã retry nội bộ; broker redelivery là **một cấp ngoài hoàn toàn khác**.

## 17. Khi retry tăng thêm tải: circuit breaker, bulkhead, fallback

Retry không nên là phản ứng duy nhất khi kho đang lỗi kéo dài.

### 17.1. Circuit breaker

Khi liên tục gặp lỗi đủ điều kiện, circuit breaker có thể từ chối nhanh một phần request để không tiếp tục tạo tải vào backend chưa khỏe. Khi mở thử lại (half-open), chỉ cho lượng probe có giới hạn.

Cần chọn ngưỡng theo metric và hiểu loại lỗi: **business conflict** không nên được tính như database outage. Nếu tính mọi `CONFLICT` vào breaker, một ngày người dùng sửa nhiều cùng sản phẩm có thể làm cả hệ thống bị từ chối không cần thiết.

### 17.2. Bulkhead

Giới hạn số thao tác cùng chạy/chờ trên một dependency để lỗi hoặc truy vấn chậm không nuốt hết thread/connection pool. Với Cassandra async fan-out, Redis pipeline và query graph tốn kém, đây thường là phần quan trọng hơn tăng số lần retry.

### 17.3. Fallback có ý nghĩa nghiệp vụ

- Redis cache lỗi: có thể fallback MongoDB khi tải nguồn cho phép.
- Neo4j gợi ý lỗi: có thể trả danh sách mặc định nếu hợp đồng cho phép.
- Cassandra thống kê lượt xem lỗi: có thể ghi vào queue để xử lý sau nếu không được mất sự kiện.
- MongoDB nguồn giá thanh toán lỗi: không nên dùng giá cache cũ để chốt đơn chỉ vì “fallback luôn tốt”.

Đường fallback cũng phải có **giới hạn concurrency, timeout và metric**; một cache outage có thể chuyển toàn bộ tải đọc sang MongoDB và gây outage dây chuyền.

## 18. Observability: đo attempts thực tế, không chỉ exception

Để phát hiện retry lồng nhau, cần theo dõi **số thao tác tới database** trên một yêu cầu nghiệp vụ và biết **tầng nào retry**.

| Chỉ số / trace attribute | Ý nghĩa |
| --- | --- |
| `request_id` / `operation_id` | Liên hệ những attempts thuộc cùng ý định |
| `retry.owner` | `driver`, `spring`, `application`, `gateway`, `consumer` |
| `retry.attempt` | Thứ tự attempt trong phạm vi owner |
| `retry.reason` | Mã lỗi đã phân loại an toàn |
| `db.commands.total` | Số lệnh thực sự đã gửi tới database |
| `retry.additional_attempts_total` | Số attempt thêm ngoài attempt đầu |
| `retry_exhausted_total` | Hết attempts hoặc deadline |
| `retry_budget_rejected_total` | Retry bị chặn để bảo vệ capacity |
| `unknown_write_total` | Số ghi chưa xác minh sau lỗi |
| `db.pool.wait` | Thời gian chờ connection; có overload không? |
| `p95/p99 request latency` | Retry có làm tail latency tăng không? |

Giữ số nhãn (metric cardinality) ở mức có kiểm soát: không dùng mỗi `operationId` hoặc `productId` làm **metric tag** vì sẽ tạo lượng time series khổng lồ. Đưa correlation ID vào tracing/log có kiểm soát quyền riêng tư thay vì tag metric.

### 18.1. Trace giúp phát hiện nhân attempts

```text
HTTP request req-301
 └─ Spring ProductService.load  [attempt 1/3]
     └─ MongoDB find             [driver attempt 1]
     └─ MongoDB find             [driver attempt 2]
 └─ Spring ProductService.load  [attempt 2/3]
     └─ MongoDB find             [driver attempt 1]
     └─ MongoDB find             [driver attempt 2]
 └─ Spring ProductService.load  [attempt 3/3]
     └─ MongoDB find             [driver attempt 1]
     └─ MongoDB find             [driver attempt 2]

Một request -> tối đa 6 database attempts
```

Một số driver không xuất mọi internal retry thành span riêng theo mặc định; có thể cần command listener, tracing integration hoặc counter ở adapter phù hợp. Không suy ra chỉ dựa trên số exception ứng dụng, vì nhiều retry đã được driver xử lý và không thành exception ở service.

### 18.2. Log an toàn

Ví dụ log:

```json
{
  "operationId": "req-301",
  "component": "product-read-adapter",
  "retryOwner": "spring",
  "attempt": 2,
  "reason": "TEMPORARY_UNAVAILABLE",
  "remainingDeadlineMs": 220
}
```

Không log URI chứa credential, password, token, payload có dữ liệu nhạy cảm hay stack trace tràn lan ở mỗi attempt. Có thể log chi tiết cuối cùng với exception chain đủ chẩn đoán, và counter tóm tắt cho các attempt trước.

## 19. Kiểm thử retry lồng nhau: đếm số lần thật sự gửi

### 19.1. Không chỉ test cuối cùng “thành công”

Một test nơi lần đầu lỗi, lần sau thành công có thể pass dù hệ đã gọi database 12 lần thay vì hai lần. Phải kiểm tra:

- Số lần gọi port/driver thấp nhất.
- Tầng nào chủ động retry.
- Kết quả khi lỗi vĩnh viễn, lỗi tạm thời và timeout không rõ commit.
- Không lặp side effect ngoài transaction.
- Hết deadline thì dừng gửi attempt mới.
- Khi nhiều request cùng lỗi, retry được giới hạn theo capacity.

### 19.2. Ví dụ unit test với Spring Retry

Giả sử bean `ProductLookup` được Spring tạo qua proxy như mục 7, adapter giả ném lỗi tạm thời hai lần đầu:

```java
@Test
void retriesOnlyTransientReadThreeAttempts() {
    ProductReadPort port = mock(ProductReadPort.class);

    when(port.findRequired("P-101"))
        .thenThrow(new TemporarilyUnavailableException())
        .thenThrow(new TemporarilyUnavailableException())
        .thenReturn(new Product("P-101", "Áo navy"));

    // Lấy bean ProductLookup từ Spring test context có @EnableRetry.
    Product actual = productLookup.loadFromStore("P-101");

    assertEquals("P-101", actual.id());
    verify(port, times(3)).findRequired("P-101");
}
```

Ví dụ là **phần lõi test**, cần xây Spring test context và các lớp dự án. Nó chưa đo internal retry driver. Nếu port giả đại diện một MongoDB driver đã bật retry, kiểm thử này chỉ thấy ba lượt *gọi port*; driver bên dưới có thể phát nhiều lệnh hơn. Cần integration test hoặc listener của driver để xác minh tổng attempts.

### 19.3. Ma trận test tối thiểu

| Tình huống | Kỳ vọng |
| --- | --- |
| Đọc thành công lần đầu | Không retry |
| Đọc lỗi tạm thời rồi thành công | Chỉ retry theo owner/budget |
| Validation error | Không retry |
| `NOT_FOUND` | Không retry theo chính sách lỗi hạ tầng |
| MongoDB write đã commit nhưng mất ACK | Không tạo ý định ghi mới; đối soát |
| Redis `INCR` timeout | Không tăng hai lần do automatic app retry |
| Cassandra LWT `[applied]=false` | Trả conflict, không gửi lại như transient |
| Neo4j callback tự được driver retry | Spring không nhân thêm attempts ngoài budget |
| Spring self-invocation | Test cho thấy `@Retryable` có hoạt động không |
| Outage kéo dài | Breaker/budget giới hạn thêm tải |
| Nhiều request cùng retry | Jitter/bulkhead ngăn bùng nổ đồng loạt |
| Broker redeliver cùng event | Consumer idempotent |
| Deadline hết giữa backoff | Không gửi attempt tiếp |
| Hủy request Java | Không khẳng định lệnh đã commit được rollback |

### 19.4. Fault injection và lịch sử thực thi

Nên tạo các tình huống:

1. Ngắt kết nối **trước khi gửi** command.
2. Ngắt mạng **sau khi server áp dụng nhưng trước khi client nhận ACK**.
3. Chuyển primary/leader trong lúc ghi.
4. Làm chậm database đến khi vượt request deadline.
5. Cho pool hết connection.
6. Cho lỗi đến từ bước phụ sau khi bước nguồn đã commit.

Test cần quan sát operation ID, số row/version, transaction log hoặc sổ kết quả. Đặc biệt, test “ngắt ACK sau commit” là cách xác minh ứng dụng biết xử lý **UNKNOWN** thay vì cứ retry.

## 20. Cách tái cấu trúc ứng dụng đang có retry chồng lớp

Giả sử hệ hiện tại dùng:

```text
Gateway retry = 2
Spring @Retryable = 3
Custom RetryTemplate = 3
Mongo driver retryWrites = true
Mongo transaction withTransaction callback retry
```

Không sửa bằng cách tìm một dòng `@Retryable` rồi xóa ngay mà chưa hiểu use case. Quy trình:

1. **Lập bản đồ retry:** liệt kê caller, interceptor, library, driver, broker/job; ghi rõ retry predicate, attempts và thời gian mỗi nơi.
2. **Phân loại thao tác:** read, idempotent write, conditional write, counter, transaction, multi-store workflow.
3. **Chọn chủ sở hữu:** driver cho lệnh/transaction mà driver hiểu tốt; application cho workflow theo operation ID; không để mọi tầng lặp cùng một đoạn code.
4. **Đặt deadline tổng:** phân bổ thời gian từng step, điều chỉnh các timeout để không vượt budget.
5. **Xác định retry không an toàn:** ghi sau timeout, callback chứa HTTP/email, counter, tạo ID mới trong attempt.
6. **Đưa idempotency vào business boundary:** request ID cố định, unique constraints, operation result, outbox nếu cần.
7. **Tối ưu retry có ích:** transient error riêng, max attempts/budget, backoff+jitter, bulkhead.
8. **Đo trước và sau:** database attempts/request, error rate, p95/p99, unknown writes, tải server.
9. **Fault-test:** timeout sau commit, failover, redelivery, concurrency cao và rollback/fallback.
10. **Công bố contract:** client biết khi nào “thất bại chắc chắn”, khi nào “đã commit”, khi nào “đang đối soát”.

Một hệ được thiết kế tốt có thể **không retry** một số thao tác nguy hiểm, nhưng lại **retry hiệu quả** các read/transient errors trong một ngân sách nhỏ.

## 21. Bài tập thực hành

### Bài tập A: tính retry amplification

Một request đi qua gateway tối đa 2 attempts, Spring tối đa 4 attempts và driver tối đa 2 attempts. Có 100 request cùng gặp lỗi, mọi tầng chạy đủ lượt.

**Câu hỏi:** trần số database attempts và vì sao con số thực tế có thể khác?

**Hướng trả lời:** `100 × 2 × 4 × 2 = 1.600` attempts. Thực tế có thể ít hơn vì mỗi tầng chỉ retry một số lỗi, timeout/deadline chặn sớm, driver retry theo điều kiện và breaker có thể từ chối. Nhưng **cấu hình đủ để tạo nguy cơ tải gấp 16 lần**.

### Bài tập B: Redis counter timeout

Hệ tăng lượt mua bằng `INCR sales:P-101`. Driver báo timeout sau khi gửi. Một Spring service có `@Retryable(maxAttempts=3)` gọi lại toàn method.

**Câu hỏi:** vì sao kết quả có thể tăng 2–3 lần? Thiết kế thay thế.

**Hướng trả lời:** server có thể đã tăng nhưng ACK mất. Không retry mù. Dùng event/operation ID ổn định với cơ chế idempotent tăng một lần trong ranh giới nguyên tử phù hợp; hoặc ghi sự kiện vào nguồn bền và tính projection từ event đã dedupe.

### Bài tập C: Neo4j và email

`executeWrite` callback tạo quan hệ `(User)-[:FOLLOWS]->(Product)` rồi gửi email. Neo4j gặp transient error, callback được chạy lại.

**Câu hỏi:** email có thể gửi mấy lần và cách sửa?

**Hướng trả lời:** có thể nhiều lần nếu gửi email trước khi transaction cuối thành công. Chỉ ghi thay đổi/ý định sự kiện trong transaction Neo4j nếu kiến trúc hỗ trợ, hoặc dùng outbox/workflow phù hợp, gửi email sau commit với eventId/idempotent consumer. Không phát email trực tiếp trong callback retryable.

### Bài tập D: Cassandra LWT không applied

`UPDATE ... IF version=7` trả `[applied]=false`. Spring Retry đang retry mọi kết quả khác `APPLIED`.

**Câu hỏi:** có nên retry như lỗi tạm thời không?

**Hướng trả lời:** không. Đây là conflict theo điều kiện, không phải request timeout; cần tải lại hoặc yêu cầu nghiệp vụ giải quyết xung đột. Retry lại cùng expectedVersion chỉ làm tăng tải.

### Bài tập E: kiểm thử có đủ không?

Test mock một repository đọc, khiến nó lỗi hai lần rồi trả kết quả, kiểm tra `verify(repo,times(3))`. MongoDB driver bên trong được cấu hình retryable reads.

**Câu hỏi:** test đó đã chứng minh có đúng ba database attempts chưa?

**Hướng trả lời:** chưa. Nó chỉ đo số lần gọi repository; mỗi lượt có thể gồm internal driver retries. Phải kiểm tra driver listener/tracing hoặc tạo integration test với fault injection và đếm attempts phù hợp.

### Bài tập F: lựa chọn owner

Một API cần đọc cache Redis, fallback MongoDB nếu cache lỗi, rồi ghi event “product viewed” vào Cassandra.

**Nhiệm vụ:** chia rõ ba ranh giới công việc; quyết định nơi retry, nơi không retry, nơi cần idempotency; nêu hành vi khi Redis bị outage và khi ghi event Cassandra có kết quả chưa rõ.

**Hướng trả lời:** đọc Redis có timeout ngắn và fallback; giới hạn số request fallback vào MongoDB, tránh cache stampede. Không retry toàn API chỉ vì event Cassandra lỗi sau khi response đã có dữ liệu. Ghi event có `eventId` ổn định, dùng queue/outbox hoặc workflow bền phù hợp, dedupe khi tiêu thụ, giữ trạng thái `UNKNOWN` khi không rõ event đã ghi. Chọn retry owner riêng cho từng bước và ngân sách tổng rõ ràng.

## 22. Checklist review pull request có retry

Trước khi merge, hãy trả lời:

1. Lớp này **đang retry ở đâu**: gateway, Spring, custom code, driver, broker hay job?
2. Mỗi cơ chế retry **cùng một lệnh** hay một phạm vi lớn hơn?
3. Tầng nào là **owner chính** cho thao tác và tại sao?
4. `maxAttempts` đã bao gồm attempt đầu chưa, tổng attempts tối đa là bao nhiêu?
5. Có **deadline tổng** và per-attempt timeout không?
6. Chỉ retry lỗi tạm thời phù hợp, không retry validation, auth, conflict, NOT_FOUND thông thường chứ?
7. Thao tác thực sự **idempotent**, hay có operation ID và sổ kết quả để nhận diện attempt trùng?
8. Nếu server **đã commit nhưng ACK mất**, ứng dụng có trả `UNKNOWN` và đối soát thay vì tạo ý định mới không?
9. Callback MongoDB/Neo4j transaction có side effect ngoài database không?
10. Retry có gọi lại toàn bộ workflow nhiều kho sau một bước đã commit không?
11. Spring `@Retryable` có đi qua proxy đúng cách và có tương tác rõ với `@Transactional` không?
12. Có kiểm soát bulkhead, circuit breaker, backoff+jitter và retry budget để giảm storm không?
13. Có **metric attempts/request** theo tầng owner và trace liên kết operation ID không?
14. Test đã đếm driver/database attempts thực tế, thử outage, failover, timeout sau commit và consumer redelivery chưa?
15. Đã kiểm tra chính sách theo **phiên bản driver và deployment topology** đang chạy chưa?

## 23. Ghi nhớ

- **Retry nhiều tầng có thể nhân số request xuống database.** Một số lần thử lại nhỏ ở gateway, Spring và driver có thể tạo hàng chục database attempts cho một nghiệp vụ.
- **Spring không mặc định retry mọi lỗi.** Phải bật/cấu hình Spring Retry, Resilience4j hay cơ chế riêng; `@Transactional` và exception translation không phải retry.
- **Chọn retry owner cho từng đơn vị công việc**, xác định rõ khi nào driver xử lý, khi nào application cần idempotency/đối soát và khi nào không nên retry.
- **Retry phải xét cả loại lỗi lẫn tính an toàn thực thi lại.** Đọc idempotent khác với `INCR`, thanh toán, gửi email và transaction có side effect ngoài kho.
- **MongoDB** có retryable reads/writes và retry transaction callback theo điều kiện; không cộng thêm retry Spring vô hạn bên ngoài.
- **Redis/Lettuce** reconnect không chứng minh command chưa chạy; xử lý uncertainty khi timeout, nhất là counter, queue, Lua và transaction.
- **Cassandra** có RetryPolicy gắn với consistency/idempotence; LWT `[applied]=false` là conflict, không phải lỗi transient để retry.
- **Neo4j** managed transaction functions có thể chạy callback nhiều lần; không đặt email/thanh toán bên ngoài trong callback.
- **Ghi timeout có thể đã commit.** Dùng operation ID ổn định, idempotency, version và sổ kết quả để đối soát, không biến mọi timeout thành thất bại chắc chắn.
- **Deadline, backoff+jitter, circuit breaker, bulkhead và retry budget** giới hạn tác động của sự cố; cần quan sát attempts thực sự, không chỉ số exception.
- **Không retry mù cả một workflow đa kho sau khi một bước đã commit.** Outbox, consumer idempotent và orchestration theo step giúp xử lý lỗi cục bộ, tránh ghi trùng nguồn.
