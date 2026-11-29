# Ranh giới giao dịch Redis và giao dịch cơ sở dữ liệu quan hệ

## 1. Một phương thức Java không đồng nghĩa một điểm commit

Xét một phương thức cập nhật sản phẩm:

```java
@Transactional
public void renameProduct(long productId, String name) {
    jdbcTemplate.update(
        "update product set name = ? where id = ?", name, productId
    );
    redisTemplate.opsForValue().set("product:" + productId + ":name", name);
}
```

Nhìn ở mức mã nguồn, hai lệnh nằm trong cùng một phương thức có `@Transactional`. Nhưng có ít nhất hai hệ thống tài nguyên: database quan hệ và Redis. Cần biết transaction manager đang quản lý gì, RedisTemplate có tham gia synchronization không, và nếu một bên commit rồi bên kia lỗi thì ai sửa trạng thái.

Các khái niệm phải tách biệt:

- **Transaction cục bộ của database:** các thay đổi thuộc database và connection do transaction manager quản lý.
- **Redis transaction:** các lệnh được xếp hàng bằng `MULTI` và thực thi bằng `EXEC` trên một phạm vi Redis phù hợp.
- **Spring transaction synchronization:** callback phối hợp tài nguyên theo vòng đời một transaction đang được quản lý.
- **Giao dịch phân tán nguyên tử:** tất cả tài nguyên cùng đi đến một kết quả commit/abort theo một giao thức hỗ trợ tương ứng.

Bật một tính năng thuộc nhóm thứ ba không tự cung cấp nhóm thứ tư.

## 2. Redis transaction bảo đảm điều gì?

Một Redis transaction cơ bản:

```redis
MULTI
SET demo:{42}:status ready
INCR demo:{42}:updates
EXEC
```

Các lệnh sau `MULTI` được xếp hàng; `EXEC` kích hoạt thực thi. Trong lúc thực thi batch, lệnh từ client khác không chen vào giữa các lệnh của batch đó. `DISCARD` bỏ các lệnh còn đang xếp hàng, không đảo ngược lệnh đã được thực thi trước đó.

`WATCH` cung cấp kiểm tra thay đổi theo cơ chế optimistic locking cho key Redis. Nó không theo dõi một hàng trong database quan hệ và không tạo liên kết transaction với JDBC. Xem [Redis Transactions](https://redis.io/docs/latest/develop/using-commands/transactions/).

So sánh ở mức cần thiết:

| Khía cạnh | Redis `MULTI`/`EXEC` | Database quan hệ |
| --- | --- | --- |
| Phạm vi chính | Batch lệnh Redis trên kết nối và phạm vi triển khai cho phép | Tài nguyên database thuộc transaction đó |
| Chờ thực thi | Lệnh được queue cho tới EXEC | Tùy DB; thay đổi thường thực hiện trong transaction trước commit |
| Đọc kết quả giữa batch | Lệnh queue chưa có kết quả thực thi | Có semantics đọc trong transaction theo isolation của DB |
| Rollback lỗi runtime | Không có rollback tổng quát của lệnh đã chạy | Theo transaction engine và quy tắc lỗi tương ứng |
| Ràng buộc nghiệp vụ | Lệnh/script và kiểm tra do ứng dụng thiết kế | Có thể có constraint, lock, isolation theo cấu hình |
| Tự bao gồm hệ thống khác | Không | Một transaction DB cục bộ cũng không tự bao gồm Redis |

Không suy từ từ “transaction” rằng mọi hệ thống có cùng cơ chế undo, isolation hay lưu bền. Với Cluster, các thao tác transaction nhiều key còn chịu ràng buộc hash slot; một annotation Java không loại bỏ giới hạn đó.

## 3. Lỗi trong Redis transaction không luôn có nghĩa không lệnh nào chạy

Ví dụ trên key thử nghiệm:

```redis
SET demo:{42}:counter not-an-integer
MULTI
INCR demo:{42}:counter
SET demo:{42}:flag completed
EXEC
```

`INCR` có thể lỗi vì value không phải số nguyên, trong khi lệnh `SET` sau đó vẫn thực hiện. Đây khác kỳ vọng “một câu lệnh lỗi thì hoàn tác tất cả” mà người học thường mang từ database sang Redis.

Cần phân biệt lỗi ở giai đoạn queue với lỗi khi batch được thực thi. Lỗi cú pháp hoặc điều kiện khiến Redis từ chối queue có thể dẫn tới batch không được thực hiện; lỗi kiểu/value khi chạy là một trường hợp khác. Ứng dụng phải đọc kết quả hoặc exception theo driver, không coi “đã gọi EXEC” là bằng chứng mọi command thành công.

Nếu mất kết nối sau khi gửi `EXEC` nhưng trước khi nhận kết quả, client có thể không biết batch đã chạy hay chưa. Gửi lại toàn bộ batch có thể làm `INCR`, `XADD` hoặc thao tác có tác dụng phụ lặp. Idempotency và đối soát vẫn cần thiết.

`DISCARD` sau một lỗi kết nối chỉ là nỗ lực dọn trạng thái queue nếu còn; nó không thu hồi một EXEC đã được Redis thực hiện.

## 4. RedisTemplate mặc định và `@Transactional`

Mặc định RedisTemplate không tham gia transaction được Spring quản lý. Một `@Transactional` dùng transaction manager JDBC/JPA không tự làm các lệnh Redis được rollback cùng database.

Để RedisTemplate dùng Redis transaction gắn với một Spring transaction đang hoạt động, có thể bật transaction support cho template đó:

```java
@Bean("transactionalRedis")
StringRedisTemplate transactionalRedis(RedisConnectionFactory factory) {
    StringRedisTemplate template = new StringRedisTemplate(factory);
    template.setEnableTransactionSupport(true);
    return template;
}
```

Ví dụ giả định ứng dụng đã cấu hình connection factory và một `PlatformTransactionManager` phù hợp. Spring Data Redis không cung cấp sẵn một `PlatformTransactionManager` riêng để biến Redis thành database transaction theo nghĩa JDBC. Hướng dẫn và điều kiện có tại [Spring Data Redis: Redis Transactions](https://docs.spring.io/spring-data/redis/reference/redis/transactions.html).

Những điều cấu hình này **không** có nghĩa:

- Không tự tạo transaction đang hoạt động chỉ bằng cách bật cờ.
- Không thay mọi template/connection khác trong ứng dụng.
- Không tạo XA resource hoặc pha prepare cho Redis.
- Không tạo khả năng rollback Redis sau khi lệnh đã thực thi.

Nên có tên bean và mục đích rõ ràng. Template dùng cho cache đọc thường xuyên có thể không cần cùng chính sách với template dùng để queue một batch Redis theo vòng đời transaction.

## 5. Hai timeline khác nhau khi database rollback

### 5.1. Transaction support tắt

```text
T1: transaction database bắt đầu
T2: UPDATE product trong database
T3: Redis SET thực hiện ngay và trả thành công
T4: có lỗi nghiệp vụ
T5: database ROLLBACK

Kết quả có thể là: database giữ dữ liệu cũ, Redis chứa dữ liệu mới.
```

Việc exception xảy ra sau `SET` không tự phát một lệnh Redis bù hoặc khôi phục value trước đó. Nếu Redis là cache, ứng dụng có thể đã làm lộ dữ liệu chưa từng commit.

### 5.2. Transaction support bật và tham gia đúng transaction

```text
T1: transaction database bắt đầu
T2: UPDATE product trong database
T3: Redis SET được xếp hàng trên kết nối transaction-bound
T4: có lỗi khiến transaction chính rollback
T5: Redis queue được bỏ theo synchronization

Các lệnh Redis đang queue chưa được thực thi sẽ không được áp dụng.
```

Hành vi thứ hai hữu ích, nhưng chỉ mô tả đường rollback trước khi Redis batch thực thi. Nó chưa giải quyết cửa sổ database commit thành công rồi Redis EXEC lỗi.

Cũng cần xác định exception có thực sự làm transaction rollback hay không. Nếu bắt lỗi rồi trả bình thường, hoặc dùng loại lỗi không nằm trong quy tắc rollback được cấu hình, kết quả transaction có thể khác kỳ vọng.

## 6. Điểm commit của database và EXEC Redis vẫn tách rời

Trong cơ chế synchronization hiện hành của Spring Data Redis, Redis transaction được kết thúc ở callback `afterCompletion`: trạng thái chính đã commit thì gọi `EXEC`, rollback/unknown thì bỏ queue theo nhánh tương ứng. Có thể đối chiếu tại [RedisConnectionUtils](https://raw.githubusercontent.com/spring-projects/spring-data-redis/main/src/main/java/org/springframework/data/redis/core/RedisConnectionUtils.java).

Một đường thất bại vẫn tồn tại:

```text
Database                         Redis
   │                               │
UPDATE                             MULTI + queue
   │                               │
COMMIT thành công                  │
   │                               │
   ├── JVM chết / mạng lỗi ─────────┤
   │                               │
Dữ liệu mới đã bền             EXEC chưa chạy hoặc chưa biết kết quả
```

Không thể rollback database đã commit chỉ bằng việc callback Redis báo lỗi. Cách exception được log hoặc phản hồi về caller còn phụ thuộc callback/framework; dù caller có thấy lỗi, không được suy rằng database chắc chắn đã rollback.

Các callback sau commit/hoàn tất chạy sau khi transaction chính đã có kết quả. Spring mô tả rõ thời điểm này trong [TransactionSynchronization](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/transaction/support/TransactionSynchronization.html).

Đảo thứ tự thành Redis commit trước database chỉ đổi loại cửa sổ lỗi: Redis có thể đã đổi trong khi database rollback. Hai điểm commit độc lập không trở thành một điểm commit chung chỉ vì được gọi gần nhau.

## 7. Không dựa vào read-your-writes của một Redis queue

Khi Redis transaction support tham gia transaction Spring, các lệnh ghi được queue. Những phép đọc được Spring phân loại là read-only có thể đi qua một kết nối không bị ràng buộc để có kết quả đọc ngay.

Ví dụ:

```java
@Transactional
public String updateAndRead(long id, String newName) {
    transactionalRedis.opsForValue().set("product:" + id + ":name", newName);
    return transactionalRedis.opsForValue().get("product:" + id + ":name");
}
```

Không nên kỳ vọng kết quả chắc chắn bằng `newName`: lệnh ghi có thể chưa thực hiện. Nếu key đã tồn tại, phép đọc có thể thấy value cũ; nếu chưa có, có thể thấy thiếu.

Với manual `MULTI`, command queue cũng chưa có kết quả thật tại thời điểm gọi. Các giá trị `null` trong ngữ cảnh deferred response không luôn là cache miss hoặc điều kiện nghiệp vụ thất bại.

Nếu cần tính toán dựa vào dữ liệu Redis rồi cập nhật nguyên tử, cân nhắc một script hoặc cơ chế WATCH/CAS phù hợp trong Redis. Nếu điều kiện dựa trên dữ liệu quan hệ authoritative, thực hiện kiểm tra và thay đổi quan hệ trong transaction database đúng ranh giới.

## 8. Transaction Redis cục bộ bằng SessionCallback

Khi cần gom các lệnh Redis trên cùng một connection, dùng `SessionCallback`; không tự ghép các lời gọi `multi()`/ghi/`exec()` độc lập mà bỏ qua cách template lấy connection.

Ví dụ manual transaction riêng cho Redis, gọi ngoài transaction Spring khác đang hoạt động:

```java
import org.springframework.dao.DataAccessException;
import org.springframework.data.redis.core.RedisOperations;
import org.springframework.data.redis.core.SessionCallback;

import java.time.Duration;
import java.util.List;

List<Object> results = stringRedisTemplate.execute(
    new SessionCallback<List<Object>>() {
        @Override
        @SuppressWarnings({"rawtypes", "unchecked"})
        public List<Object> execute(RedisOperations operations)
                throws DataAccessException {
            try {
                operations.multi();
                operations.opsForValue().set(
                    "demo:tx:{42}:status", "ready", Duration.ofMinutes(5)
                );
                operations.opsForValue().increment("demo:tx:{42}:updates", 1L);
                return operations.exec();
            } catch (RuntimeException original) {
                try {
                    operations.discard();
                } catch (RuntimeException cleanupError) {
                    original.addSuppressed(cleanupError);
                }
                throw original;
            }
        }
    }
);
```

Đoạn callback dùng kiểu raw ở điểm hợp đồng generic của `SessionCallback`, theo phạm vi `StringRedisTemplate` của ví dụ; các key/value ở đây đều là String. Giữ serializer nhất quán khi đọc kết quả EXEC.

Hai key có cùng tag `{42}` để phù hợp với transaction cùng slot nếu dùng Redis Cluster. Kết quả/exception cần được kiểm tra theo phiên bản driver và Spring; client có thể biểu diễn lỗi batch bằng exception thay vì chỉ một phần tử lỗi trong list.

Nhánh cleanup cố bỏ queue khi có lỗi. Nếu mất mạng khiến không xác định được trạng thái kết nối, cần cơ chế loại bỏ/reset kết nối theo driver/pool; không trả một kết nối còn ở trạng thái transaction không rõ ràng để request khác dùng. Một DISCARD thành công cũng không chứng minh EXEC trước đó chưa từng chạy.

`SessionCallback` giải quyết phạm vi kết nối Redis cho nhiều lời gọi. Nó không tạo transaction với JDBC chỉ vì được gọi từ cùng service.

## 9. Vai trò của transaction manager, proxy và luồng

Một annotation chỉ có tác dụng khi đi qua hạ tầng transaction tương ứng. Cần kiểm tra:

| Điểm cấu hình | Câu hỏi |
| --- | --- |
| Transaction manager | JDBC/JPA nào đang được chọn? Có nhiều manager không? |
| Entry point | Lời gọi có đi qua Spring proxy không? |
| Rollback rule | Loại lỗi này có làm rollback không? |
| Redis template | Có bật transaction support và đúng factory đang dùng không? |
| Luồng | Redis/JDBC có chạy trong cùng ngữ cảnh transaction không? |
| Propagation | Có transaction độc lập hoặc savepoint nào làm kỳ vọng thay đổi không? |

Trong proxy mode thông thường, self-invocation không tự kích hoạt transaction mới chỉ vì phương thức được gọi có annotation. Không suy transaction còn nguyên khi chuyển việc sang `@Async`, một executor tự tạo hoặc callback chạy ở luồng khác. Hướng dẫn về proxy và chọn manager có tại [Using @Transactional](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative/annotations.html).

`REQUIRES_NEW` mở một transaction quan hệ độc lập theo manager đó, không gắn hai hệ thống thành một commit. Một database savepoint cũng không tự ánh xạ thành khả năng undo một phần Redis queue hoặc các lệnh Redis đã thực thi.

Các ví dụ của bài thuộc mô hình imperative. Transaction reactive dùng context và manager khác; không chuyển nguyên giả định ThreadLocal của template imperative sang reactive rồi coi là cùng cơ chế.

## 10. Khi Redis là cache: chờ database commit rồi mới làm cache

Với database là nguồn authoritative, cache nên phản ánh dữ liệu đã commit. Một hướng thường dùng là cập nhật database trước rồi invalidation cache sau commit.

### 10.1. Event gắn với commit

Ví dụ sau minh họa luồng cập nhật rồi phát event trong transaction JDBC. `jdbcTemplate` và transaction manager phải dùng cùng DataSource theo cấu hình ứng dụng.

```java
public record ProductChanged(long productId) {}

@Service
public class ProductService {
    private final JdbcTemplate jdbc;
    private final ApplicationEventPublisher events;

    public ProductService(JdbcTemplate jdbc, ApplicationEventPublisher events) {
        this.jdbc = jdbc;
        this.events = events;
    }

    @Transactional
    public void rename(long id, String name) {
        int updated = jdbc.update(
            "update product set name = ? where id = ?", name, id
        );
        if (updated != 1) {
            throw new IllegalStateException("Product not found");
        }
        events.publishEvent(new ProductChanged(id));
    }
}
```

Một listener:

```java
@Component
public class ProductCacheInvalidator {
    private final StringRedisTemplate cacheRedis;

    public ProductCacheInvalidator(
            @Qualifier("cacheRedis") StringRedisTemplate cacheRedis) {
        this.cacheRedis = cacheRedis;
    }

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void on(ProductChanged event) {
        cacheRedis.delete("product:" + event.productId() + ":name");
    }
}
```

Các annotation, event publisher, JDBC và template thuộc Spring tương ứng. Ví dụ yêu cầu `cacheRedis` là đường cache thực hiện thao tác ngay tại listener, không đang bị giữ trong một Redis MULTI chưa EXEC. Nếu ứng dụng còn dùng template transaction-aware trên cùng connection factory, phải kiểm tra tài nguyên bound; chỉ đặt tên bean khác hoặc tắt cờ trên một template không tự tạo factory/kết nối độc lập.

Listener `AFTER_COMMIT` chỉ chạy theo điều kiện transaction đã commit; mặc định khi không có transaction, event listener kiểu này không chạy nếu không bật fallback tương ứng. Xem [Transaction-bound Events](https://docs.spring.io/spring-framework/reference/data-access/transaction/event.html).

### 10.2. Những gì after-commit chưa giải quyết

- JVM có thể chết sau database commit nhưng trước khi invalidation chạy.
- Redis có thể không truy cập được khi listener chạy.
- Một event trong bộ nhớ không tự được giữ lại sau restart.
- Lỗi sau commit không quay lại rollback dữ liệu quan hệ đã commit.
- Reader đang tái tạo cache đồng thời có thể ghi dữ liệu cũ sau invalidation.

Vì thế after-commit cải thiện thứ tự và tránh ghi cache cho một transaction rollback, nhưng chưa phải cơ chế chuyển giao bền cho mọi thay đổi.

Không ghi một hàng database mới trong listener sau commit rồi giả định nó sẽ được commit thêm bởi transaction cũ. Nếu cần một ghi database mới, dùng một transaction mới theo cơ chế phù hợp; tốt hơn, bản ghi cần được bảo đảm cùng nghiệp vụ nên được tạo trước commit trong transaction gốc.

## 11. Transaction-aware cache khác transaction support của template

Spring Cache có thể dùng `RedisCacheManager` cấu hình transaction-aware:

```java
RedisCacheManager manager = RedisCacheManager.builder(connectionFactory)
    .transactionAware()
    .build();
```

Đây là cơ chế của cache abstraction. Nó không tương đương với `RedisTemplate.setEnableTransactionSupport(true)` và không tự thay đổi mọi thao tác trực tiếp qua template. Xem [Redis Cache](https://docs.spring.io/spring-data/redis/reference/redis/redis-cache.html).

Transaction-aware cache có thể trì hoãn các thao tác như `put`, `evict`, `clear` tới sau commit thành công của transaction Spring. Những thao tác cần có kết quả tức thời như `putIfAbsent` hoặc `evictIfPresent` có semantics khác và không được trì hoãn theo cùng cách. Quy tắc được mô tả tại [TransactionAwareCacheDecorator](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/cache/transaction/TransactionAwareCacheDecorator.html).

Vẫn cần giải quyết lỗi Redis sau database commit, cửa sổ mất tác vụ do crash và các đua cache-fill. “Transaction-aware” nghĩa là nhận biết vòng đời transaction, không có nghĩa Redis đã trở thành một phần XA của database.

## 12. Vì sao invalidation sau commit vẫn có thể đọc cũ?

Một race có thể xảy ra:

```text
Reader A                            Writer B
   │                                    │
cache miss                              │
đọc DB phiên bản 1                       │
   │                              cập nhật DB phiên bản 2
   │                              COMMIT
   │                              DEL cache
SET cache phiên bản 1                   │
   │                                    │
Reader sau có thể thấy phiên bản 1 cho tới khi cache được sửa/hết hạn.
```

Thứ tự “commit rồi DEL” đã đúng hơn việc cache dữ liệu chưa commit, nhưng không tự ngăn một cache fill cũ hoàn tất muộn.

Các lựa chọn phụ thuộc yêu cầu:

- Chấp nhận cửa sổ stale có giới hạn và đặt TTL/fallback theo hợp đồng.
- Dùng version/revision để không cho một bản cũ ghi đè bản mới đã biết.
- Phối hợp generation/fencing cho cache fill và invalidation theo một giao thức được thiết kế rõ.
- Với thao tác bắt buộc thấy dữ liệu mới, đọc nguồn authoritative hoặc xác nhận revision cần thiết.

Không hứa rằng một Lua script chỉ nhìn dữ liệu Redis có thể tự chứng minh transaction database nào đã commit. Script cần đầu vào và quy tắc phối hợp đúng; nó không quan sát được database quan hệ một cách nguyên tử.

## 13. Outbox: lưu ý định đồng bộ cùng với dữ liệu nghiệp vụ

Nếu không được phép mất ý định invalidation/phát sự kiện sau commit, dùng một bản ghi outbox nằm trong **cùng database và cùng transaction** với cập nhật nghiệp vụ.

```text
Transaction database:
    UPDATE product
    INSERT outbox_event
    COMMIT cả hai hoặc rollback cả hai trong phạm vi database

Relay:
    đọc outbox đã commit
    → cập nhật/invalidate Redis hoặc phát message
    → ghi nhận đã chuyển giao theo giao thức
```

Một cấu trúc dữ liệu minh họa:

```text
outbox_event
  event_id             định danh duy nhất
  aggregate_id         sản phẩm liên quan
  aggregate_version    revision nếu dùng
  event_type
  payload
  created_at
  published_at         hoặc trạng thái chuyển giao
  attempts
  next_attempt_at
```

Outbox không làm Redis và database commit cùng lúc. Nó biến ý định cần thực hiện sau thành dữ liệu bền trong transaction nguồn, để relay có thể tiếp tục sau khi ứng dụng phục hồi.

Điều kiện quan trọng:

1. Ghi outbox phải thực sự dùng cùng transaction/database của dữ liệu nghiệp vụ.
2. Relay chỉ đọc các bản ghi đã commit theo cơ chế claim/phân công phù hợp.
3. Không đánh dấu đã chuyển trước khi thực hiện bước chuyển giao theo hợp đồng.
4. Chịu được crash sau khi Redis đã nhận nhưng trước khi outbox được đánh dấu.
5. Có retry có giới hạn/tần suất, cảnh báo và quy trình xử lý sự kiện bị kẹt.

Nếu relay dùng Redis Streams, có thể phát cùng `event_id` nhiều lần khi mất response. Consumer phải idempotent theo sự kiện/nghiệp vụ; `XADD` có ID mới không tự loại trùng. Nếu relay chỉ invalidation cache, lặp DEL thường phù hợp hơn lặp một phép tăng số, nhưng vẫn cần hiểu ảnh hưởng tới cache fill đang diễn ra.

Tính bền cuối cùng còn phụ thuộc cấu hình Redis, retention và cách xác nhận chuyển giao. Không coi một response nhận ở primary là bảo đảm vô hạn rằng mọi replica/đĩa đã giữ sự kiện.

## 14. Idempotency, thứ tự và đối soát

Một retry đáng tin cần định danh ổn định. Với yêu cầu tạo/cập nhật nghiệp vụ quan trọng, ràng buộc duy nhất hoặc sổ idempotency tại nguồn authoritative giúp tránh thực hiện lại khi caller không biết commit đã thành công hay chưa.

Dấu Redis có TTL có thể hữu ích trong một cửa sổ chống lặp cụ thể, nhưng không tự thay thế một ràng buộc bền của nghiệp vụ nếu dữ liệu Redis bị mất hoặc TTL kết thúc.

Khi xử lý sự kiện theo aggregate:

- Dùng `event_id` để nhận diện bản gửi lặp.
- Dùng revision/thứ tự phù hợp để phát hiện sự kiện cũ hơn trạng thái đã áp dụng.
- Xác định hành động khi có khoảng trống version, đảo thứ tự hoặc payload chưa hỗ trợ.
- Có đường đối soát từ nguồn authoritative khi trạng thái phụ không khớp.

Với cache, việc tái tạo lại từ database có thể đơn giản hơn cố hoàn tác từng lần ghi. Với chỉ mục, bộ đếm hoặc một hệ thống phụ có tác dụng riêng, cần hợp đồng phục hồi cụ thể thay vì một catch chung rồi DEL mọi thứ.

## 15. Những cách phối hợp không tạo nguyên tử phân tán

| Cách làm | Điều nó giúp | Điều còn thiếu |
| --- | --- | --- |
| `@Transactional` với JDBC | Transaction quan hệ theo manager | Redis không tự tham gia |
| Bật transaction support của template | Queue Redis theo vòng đời transaction | Hai điểm commit vẫn tách |
| `SessionCallback` + MULTI/EXEC | Cùng connection và batch Redis | Không bao gồm JDBC |
| Lua | Logic nguyên tử trong Redis theo phạm vi cho phép | Không bao gồm database/API ngoài |
| After-commit listener | Chạy tác vụ sau DB commit | Không tự lưu tác vụ qua crash |
| Transaction-aware cache | Trì hoãn một số thao tác cache | Không XA, vẫn có lỗi sau commit |
| Lock Redis bao quanh cập nhật DB | Điều phối cạnh tranh trong một giao thức | Không hợp nhất commit, cần xét lease/fencing |
| Outbox | Giữ bền ý định chuyển giao tại nguồn | Đồng bộ đích vẫn có độ trễ và cần chống lặp |

Redis `MULTI`/`EXEC` native không cung cấp pha XA prepare/commit để tự ghép với JDBC thành 2PC. Một cơ chế tuần tự commit hai resource hoặc một khóa phân tán cũng không tạo được khả năng rollback nguyên tử khi tiến trình chết giữa chừng.

Nếu hệ thống yêu cầu mọi bất biến quan trọng được commit tại một điểm, ưu tiên đặt dữ liệu quyết định bất biến đó trong một nguồn transaction phù hợp. Redis có thể là cache hoặc projection được tái tạo theo hợp đồng nhất quán riêng.

## 16. Kiểm thử các cửa sổ lỗi, không chỉ kết quả cuối

Các bài kiểm thử tích hợp nên dùng database và Redis theo phiên bản thực tế, gọi qua proxy Spring và có cách quan sát kết quả sau khi transaction thật sự kết thúc.

| Kịch bản | Điều cần xác nhận |
| --- | --- |
| DB rollback, Redis support tắt | Lệnh Redis ghi ngay có thể vẫn tồn tại |
| DB rollback, Redis support bật | Queue phù hợp bị bỏ, không nhầm kết quả với đường mặc định |
| DB commit, Redis lỗi ở giai đoạn hoàn tất | DB không tự quay lại trạng thái cũ |
| Redis runtime error trong EXEC | Các command khác có thể đã chạy |
| GET sau queued SET | Không giả định đọc được value vừa queue |
| Self-invocation | Annotation có thực sự tạo transaction trong đường gọi đó không? |
| Chuyển sang executor | Không tự mang nguyên transaction ThreadLocal |
| Crash sau DB commit trước listener | Event in-memory có thể bị mất |
| Relay gửi xong rồi chết trước đánh dấu | Sự kiện gửi lặp không làm tác dụng phụ lặp |
| Cache fill cũ kết thúc sau invalidation | Có chính sách stale/version rõ |

Một test tự được đánh dấu `@Transactional` và rollback ở cuối có thể không kích hoạt nhánh after-commit cần kiểm tra. Cần chủ động commit hoặc dùng ranh giới test phù hợp; xác nhận sau commit bằng một ngữ cảnh/connection thích hợp, không chỉ đọc trạng thái chưa commit trong cùng transaction.

Theo dõi thêm outbox lag, retry, decode error, invalidation failure, số trường hợp kết quả chưa biết và thời gian dữ liệu phụ lệch nguồn. Lỗi synchronization bị log mà không làm caller thất bại vẫn là lỗi cần quan sát.

## 17. Câu hỏi tự kiểm tra

1. Một phương thức có JDBC và Redis nằm dưới `@Transactional` bảo đảm điều gì khi Redis transaction support chưa bật?
2. Bật `setEnableTransactionSupport(true)` có biến Redis thành XA resource không?
3. Vì sao database đã commit nhưng Redis EXEC vẫn có thể thất bại?
4. `DISCARD` khác rollback của một thay đổi Redis đã thực thi như thế nào?
5. Vì sao đọc sau queued SET có thể thấy value cũ hoặc thiếu?
6. `SessionCallback` giải quyết phạm vi nào và không giải quyết phạm vi nào?
7. After-commit listener khác outbox ở khả năng giữ ý định qua crash như thế nào?
8. Vì sao TTL và DEL cache sau commit vẫn chưa đủ hứa hẹn mọi reader luôn thấy dữ liệu mới nhất?

Một thiết kế đúng ranh giới giao dịch phải nêu rõ nguồn authoritative, thời điểm commit của từng hệ thống và cách xử lý khi một bước đã thành công còn bước sau chưa hoàn tất. Spring giúp phối hợp vòng đời; tính nhất quán giữa Redis và database vẫn cần một hợp đồng dữ liệu, chuyển giao và phục hồi được thiết kế cụ thể.