# Ranh giới tái sử dụng hạ tầng KeyValue trong Spring Data Redis

Spring Data Redis sử dụng nhiều abstraction chung của Spring Data KeyValue để cung cấp Repository cho dữ liệu dạng khóa–giá trị. Nhờ đó, ứng dụng có thể giữ cách làm việc quen thuộc với Repository, metadata entity và template, trong khi adapter Redis chuyển các thao tác thành lệnh phù hợp với Redis. Tuy nhiên, Redis còn có những khả năng riêng như hash, secondary index, TTL, keyspace notifications, geospatial index và các cấu trúc dữ liệu Redis. Những khả năng này nằm ở ranh giới của module Redis và không phải bảo đảm chung của mọi `KeyValueAdapter`.

Trong module `SPRING_DATA_KEY_VALUE`, việc học `KeyValueOperations`, `KeyValueTemplate`, `KeyValueAdapter` và Repository cung cấp nền tảng để hiểu cách Spring Data Redis tái sử dụng hạ tầng. Mục tiêu là nhận biết phần nào có thể chuyển giao giữa các backend, phần nào phụ thuộc Redis, và chọn đúng abstraction khi tích hợp vào ứng dụng Spring Boot.

## 1. Hai lớp trách nhiệm: KeyValue chung và Redis chuyên biệt

Spring Data KeyValue cung cấp mô hình chung cho thao tác với entity theo cặp keyspace và key. Spring Data Redis dùng mô hình đó, sau đó bổ sung adapter và mapping phù hợp với Redis.

| Tầng | Thành phần tiêu biểu | Trách nhiệm |
|---|---|---|
| Ứng dụng | Service, Repository interface | Diễn đạt thao tác nghiệp vụ và truy cập entity |
| Spring Data Repository | Repository proxy, CRUD/query infrastructure | Tạo proxy, xử lý CRUD và query method theo khả năng module |
| KeyValue abstraction | `KeyValueOperations`, `KeyValueTemplate`, `KeyValueAdapter` | Chuẩn hóa API thao tác keyspace, key và value |
| Redis integration | `RedisKeyValueAdapter`, `RedisKeyValueTemplate`, Redis mapping/conversion | Chuyển thao tác KeyValue thành cách lưu và truy vấn trên Redis |
| Redis client | `RedisOperations`, `RedisTemplate`, connection factory | Cung cấp lệnh và cấu trúc dữ liệu Redis |
| Redis server | Hash, Set, String, Sorted Set, GEO và các cấu trúc khác | Lưu trữ và thực thi thao tác ở backend |

```mermaid
flowchart TD
    A[Application service] --> B[PersonRepository]
    B --> C[Spring Data Repository proxy]
    C --> D[KeyValue repository infrastructure]
    D --> E[KeyValueOperations]
    E --> F[RedisKeyValueTemplate]
    F --> G[RedisKeyValueAdapter]
    G --> H[RedisOperations / RedisTemplate]
    H --> I[Redis server]
```

Sơ đồ thể hiện ranh giới kiến trúc ở mức khái niệm. Chi tiết target repository, mapping converter và cách factory tạo bean có thể thay đổi theo phiên bản Spring Data Redis. Điểm ổn định cần nắm là Repository API hướng entity được nối với Redis qua lớp KeyValue và adapter chuyên biệt.

## 2. Phần được tái sử dụng từ Spring Data KeyValue

Những ý tưởng và hợp đồng chung thường được tái sử dụng gồm:

- **Repository abstraction:** ứng dụng khai báo interface theo entity và ID, sau đó Spring Data tạo proxy.
- **CRUD semantics:** các thao tác như lưu, tìm theo ID, đếm và xóa được biểu diễn qua API Repository/operations.
- **Keyspace và ID:** dữ liệu được tổ chức theo namespace của loại entity cùng định danh của từng value.
- **Template/adapter boundary:** template điều phối thao tác; adapter thực hiện công việc trên backend.
- **Metadata và conversion infrastructure:** mapping layer xác định entity, ID và cách chuyển đổi thuộc tính theo cấu hình module.
- **Query method infrastructure:** tên phương thức Repository có thể được phân tích để tạo query nếu module/backend hỗ trợ điều kiện đó.

Nhờ abstraction này, service có thể phụ thuộc vào `PersonRepository` thay vì trực tiếp gọi lệnh Redis cho từng thao tác CRUD. Điều đó giảm sự phụ thuộc vào cấu trúc dữ liệu Redis trong mã nghiệp vụ.

Tái sử dụng abstraction không có nghĩa mọi backend có cùng ngữ nghĩa. `saveAll`, query method, transaction, atomicity, durability và concurrency vẫn chịu ảnh hưởng của adapter cùng backend.

## 3. Phần Redis bổ sung

Redis không chỉ là một Map dùng chung trong nhiều tiến trình. Đây là một data structure server có lệnh, kiểu dữ liệu và cơ chế vận hành riêng. Spring Data Redis tận dụng các khả năng này để cung cấp:

| Khả năng Redis | Cách Spring Data Redis biểu diễn | Lưu ý |
|---|---|---|
| Hash | Lưu các thuộc tính của entity dưới dạng field/value | Phù hợp với mapping entity theo hash |
| Secondary index | Dùng cấu trúc Redis để tra cứu theo thuộc tính được đánh index | Cần khai báo/index hóa property phù hợp |
| TTL | Đặt thời gian sống cho key hoặc entity | Hết hạn phụ thuộc đồng hồ và cơ chế Redis |
| Keyspace notifications | Nhận thông báo khi key hết hạn hoặc có sự kiện tương ứng | Cần cấu hình notifications và listener phù hợp |
| Geospatial | Dùng Redis GEO và metadata tương ứng | Chỉ áp dụng cho dữ liệu tọa độ và query phù hợp |
| Redis data structures | String, List, Set, Sorted Set, Hash, Stream... | Truy cập qua Redis operations khi Repository không diễn đạt được |

Những khả năng này là phần mở rộng của module Redis. Không nên mong đợi `MapKeyValueAdapter` hoặc một custom adapter bất kỳ cung cấp TTL, geo query hay secondary index giống Redis.

## 4. Cấu hình Repository cho Redis

Với Spring Data Redis, `@EnableRedisRepositories` kích hoạt repository scanning cho Redis. Trong ứng dụng Spring Boot, `RedisConnectionFactory` thường được cung cấp bởi auto-configuration nếu dependency và cấu hình kết nối phù hợp đã có.

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.redis.repository.configuration.EnableRedisRepositories;

@Configuration
@EnableRedisRepositories(basePackages = "com.example.people.repository")
public class RedisRepositoryConfiguration {
}
```

Package được chỉ định cần chứa các Repository interface cần đăng ký. Nếu ứng dụng có nhiều backend hoặc nhiều nhóm Repository, hãy tách package scan và cấu hình rõ template/connection tương ứng để tránh gắn nhầm repository vào backend.

Ví dụ Repository:

```java
import java.util.List;

import org.springframework.data.repository.CrudRepository;

public interface PersonRepository extends CrudRepository<Person, String> {

    List<Person> findByFirstname(String firstname);
}
```

`findById` đã được kế thừa từ `CrudRepository`, vì vậy không cần khai báo lại trong interface. Phương thức `findByFirstname` là query method dẫn xuất; để Redis thực thi tìm kiếm theo thuộc tính này, cần cấu hình index tương ứng trên entity.

## 5. Entity Redis với `@RedisHash`

Spring Data Redis cung cấp `@RedisHash` để đánh dấu entity được lưu như một aggregate trong Redis và chỉ định keyspace. `@Id` đánh dấu thuộc tính định danh.

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.redis.core.RedisHash;
import org.springframework.data.redis.core.index.Indexed;

@RedisHash("people")
public class Person {

    @Id
    private String id;

    @Indexed
    private String firstname;

    private String lastname;

    protected Person() {
    }

    public Person(String id, String firstname, String lastname) {
        this.id = id;
        this.firstname = firstname;
        this.lastname = lastname;
    }

    public String getId() {
        return id;
    }

    public String getFirstname() {
        return firstname;
    }

    public String getLastname() {
        return lastname;
    }
}
```

Trong ví dụ:

- `@RedisHash("people")` xác định keyspace của aggregate.
- `@Id` xác định ID của entity.
- `@Indexed` yêu cầu Spring Data Redis duy trì secondary index cho thuộc tính `firstname`.
- `lastname` không được đánh index trong ví dụ này.

Redis Repository có thể lưu entity và truy vấn theo thuộc tính đã đánh index. Không nên suy luận rằng mọi thuộc tính trong object đều có thể tìm kiếm hiệu quả chỉ vì entity được lưu dưới dạng hash.

## 6. Query method phụ thuộc secondary index

Với `PersonRepository.findByFirstname(...)`, Spring Data Redis cần cấu trúc index cho thuộc tính `firstname`. Annotation `@Indexed` cho phép module Redis duy trì index phục vụ việc tra cứu.

```java
Person person = new Person("P-100", "An", "Nguyen");
personRepository.save(person);

List<Person> people = personRepository.findByFirstname("An");
```

Khi lưu entity, Redis integration cập nhật dữ liệu entity và index liên quan theo cơ chế của module. Khi query, adapter sử dụng index để tìm các ID phù hợp rồi đọc entity tương ứng.

Điều này có một số hệ quả:

- Thuộc tính cần tìm kiếm phải được đánh index theo yêu cầu của query.
- Thêm hoặc thay đổi index annotation có thể cần xử lý dữ liệu/index đã tồn tại.
- Xóa entity cần cập nhật các index liên quan.
- Chi phí ghi tăng khi phải duy trì nhiều secondary index.
- Index có thể cần được tái tạo hoặc đối soát nếu dữ liệu được thay đổi trực tiếp ngoài Spring Data Redis.

Query method parser có thể hiểu tên `findByFirstname`, nhưng khả năng thực thi đến từ Redis-specific query/index support. Đây không phải bảo đảm chung của `KeyValueOperations`.

## 7. TTL và vòng đời entity trong Redis

Redis hỗ trợ thời gian sống (time-to-live, TTL) cho key. Spring Data Redis cung cấp cách cấu hình TTL ở mức entity hoặc property.

Có thể đặt TTL mặc định cho entity bằng `@RedisHash`:

```java
@RedisHash(value = "sessions", timeToLive = 1800)
public class UserSession {

    @Id
    private String id;

    private String userId;
}
```

Giá trị `timeToLive` trong `@RedisHash` được tính theo giây. Với TTL thay đổi theo từng entity, có thể dùng `@TimeToLive` trên property hoặc method:

```java
import java.util.concurrent.TimeUnit;

import org.springframework.data.redis.core.TimeToLive;

@TimeToLive(unit = TimeUnit.SECONDS)
private Long expiration;
```

TTL phù hợp với session, cache entry, token tạm thời hoặc dữ liệu có thời hạn. Cần xác định rõ điều gì xảy ra khi TTL không được đặt, bằng 0 hoặc bị thay đổi trong lần cập nhật entity.

TTL là khả năng của Redis, không phải đặc tính của KeyValue abstraction nói chung. `MapKeyValueAdapter` không tự hết hạn dữ liệu theo annotation Redis.

## 8. Keyspace notifications và sự kiện hết hạn

Redis có thể phát keyspace notifications khi key hết hạn. Spring Data Redis có thể sử dụng những thông báo này để phát application event như sự kiện entity hết hạn.

Để nhận thông báo đáng tin cậy, cần quan tâm:

1. Redis server phải bật loại keyspace notifications cần thiết.
2. Spring Data Redis phải được cấu hình để lắng nghe các event tương ứng.
3. Ứng dụng cần đăng ký listener phù hợp và xử lý payload sự kiện.
4. Cần hiểu notification có thể đến trễ so với thời điểm TTL đạt 0 do Redis xử lý expiration theo cơ chế của server.

Spring Data Redis có thể giữ một bản sao tạm thời (phantom copy) của entity để cung cấp nội dung entity trong sự kiện hết hạn sau khi key chính đã bị xóa. Cơ chế này tiêu tốn thêm dung lượng và có vòng đời liên quan TTL. Hãy kiểm tra cấu hình expiration event và hành vi của phiên bản module đang sử dụng trước khi dựa vào payload event.

Không nên dùng expiration notification như một lịch thực thi chính xác đến từng mili giây. Nếu nghiệp vụ cần deadline chính xác hoặc bảo đảm giao việc, cần một scheduler/queue bền vững phù hợp.

## 9. Geospatial và các loại index riêng của Redis

Spring Data Redis hỗ trợ geospatial index thông qua `@GeoIndexed` cho thuộc tính vị trí phù hợp. Khả năng này dựa trên Redis GEO, khác với property index thông thường.

Ví dụ khái niệm:

```java
import org.springframework.data.redis.core.index.GeoIndexed;
import org.springframework.data.geo.Point;

@GeoIndexed
private Point location;
```

Geo index hữu ích khi ứng dụng cần tìm vị trí gần một tọa độ hoặc trong một vùng. Kiểu dữ liệu, cách tạo query và giới hạn khoảng cách cần tuân theo API geospatial của Spring Data Redis.

Các index như `@Indexed` và `@GeoIndexed` là tiện ích Redis-specific. Chúng không nằm trong hợp đồng CRUD chung của `KeyValueOperations` và không thể mang nguyên sang Map adapter nếu không tự triển khai logic tương đương.

## 10. Khi nào dùng Repository/KeyValueTemplate và khi nào dùng RedisOperations?

Spring Data Redis cung cấp cả Repository hướng entity lẫn API thao tác Redis trực tiếp. Chọn API theo loại công việc:

| Nhu cầu | Abstraction nên cân nhắc | Lý do |
|---|---|---|
| CRUD entity theo ID | Redis Repository | Mã nghiệp vụ làm việc với domain object |
| Lưu entity theo keyspace và mapping metadata | Redis KeyValue template/repository | Tái sử dụng mapping và abstraction KeyValue |
| Tìm theo thuộc tính có secondary index | Redis Repository với index phù hợp | Module quản lý index và ánh xạ entity |
| Đặt TTL theo entity | `@RedisHash` hoặc `@TimeToLive` | Biểu diễn vòng đời entity ở mapping layer |
| Thao tác Redis List/Set/Sorted Set/Stream | `RedisOperations` hoặc `RedisTemplate` | Truy cập cấu trúc Redis chuyên biệt |
| Pipeline, Lua script hoặc lệnh Redis riêng | Redis client operations | Cần điều khiển lệnh và semantics Redis cụ thể |
| Atomic update nhiều key theo script | Redis scripting/transaction API | Cần cơ chế nguyên tử do Redis cung cấp |

Ví dụ service dùng Repository cho entity:

```java
public Person register(Person person) {
    return personRepository.save(person);
}
```

Trong khi đó, một thao tác với Redis Set có thể cần `RedisOperations`:

```java
public void addOnlineUser(String userId) {
    redisTemplate.opsForSet().add("online-users", userId);
}
```

`redisTemplate` cần được cấu hình serializer phù hợp với key/value. Đoạn mã thứ hai thao tác trực tiếp lên Redis Set, không phải entity Repository. Không nên ép mọi thao tác Redis vào Repository nếu nghiệp vụ thực sự dựa trên cấu trúc dữ liệu hoặc lệnh Redis.

## 11. Những gì không nên suy ra từ KeyValue abstraction

Việc Spring Data Redis tái sử dụng KeyValue infrastructure không có nghĩa các đặc tính sau được đảm bảo chung:

- **Transaction:** `KeyValueOperations` không tự tạo transaction. Redis transaction cần cấu hình connection/template và transaction manager phù hợp; kiểm tra các thao tác Repository có tham gia cùng transaction hay không.
- **Atomicity của batch:** `saveAll` không tự có nghĩa toàn bộ entity được ghi all-or-nothing.
- **Query support:** parser hiểu query method không có nghĩa backend có thể truy vấn mọi property. Redis cần index/cơ chế riêng.
- **Durability:** Redis có RDB/AOF và các chính sách persistence riêng; mức bền phụ thuộc cấu hình server, replication và vận hành.
- **Expiration event:** TTL không đồng nghĩa ứng dụng chắc chắn nhận notification nếu keyspace notifications chưa được cấu hình.
- **Concurrency:** nhiều lệnh Redis có semantics riêng; một chuỗi nhiều lệnh không tự động nguyên tử nếu không dùng transaction/script phù hợp.
- **Portability:** một Repository có thể chuyển backend nếu chỉ dùng hợp đồng chung, nhưng query, index, TTL và cấu trúc dữ liệu riêng có thể cần thiết kế lại.

Hãy xem `KeyValueOperations` như ranh giới API chung, còn bảo đảm cụ thể phải được xác định từ adapter/backend.

## 12. Tích hợp trong Spring Boot

Trong ứng dụng Spring Boot, dependency Spring Data Redis cùng cấu hình kết nối thường cho phép auto-configuration cung cấp `RedisConnectionFactory` và các bean client. Ứng dụng chỉ cần bật Redis Repository ở package phù hợp nếu không dùng cơ chế auto-enable của cấu hình dự án.

Ví dụ cấu hình đơn giản:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.redis.repository.configuration.EnableRedisRepositories;

@Configuration
@EnableRedisRepositories(basePackages = "com.example.people.repository")
public class RedisConfiguration {
}
```

Thông tin kết nối Redis có thể được cấu hình trong `application.yml` theo property prefix của Spring Boot đang dùng. Không hard-code password hoặc credential vào source code.

Nếu ứng dụng cần nhiều Redis connection factory, nhiều database hoặc cluster khác nhau, cần cấu hình template/repository group rõ ràng và kiểm tra bean được inject vào từng nhóm Repository. Không nên dựa vào bean mặc định khi có nhiều backend.

## 13. Kiểm thử ranh giới KeyValue và Redis

Nên chia test theo tầng để biết phần nào được tái sử dụng và phần nào cần kiểm chứng trên Redis:

1. **Service unit test:** mock Repository hoặc `KeyValueOperations`, xác minh logic nghiệp vụ không phụ thuộc lệnh Redis.
2. **Repository integration test:** chạy `@EnableRedisRepositories` với Redis test instance để kiểm tra proxy, mapping và CRUD.
3. **Index test:** lưu entity có `@Indexed`, truy vấn theo property và xác nhận kết quả/index được cập nhật khi thay đổi hoặc xóa.
4. **TTL test:** đặt TTL ngắn, xác minh key hết hạn theo semantics Redis; tránh test dựa vào một mốc thời gian quá chính xác.
5. **Expiration event test:** bật keyspace notifications, xác nhận listener nhận event và hiểu hành vi phantom copy nếu được bật.
6. **Redis operations test:** kiểm tra các cấu trúc List/Set/Sorted Set hoặc script khi ứng dụng dùng trực tiếp Redis API.
7. **Transaction/concurrency test:** kiểm tra trên Redis backend và cấu hình transaction thật, không suy luận từ mock hoặc Map adapter.
8. **Serialization test:** xác minh key/value serializer, mapping converter và khả năng đọc dữ liệu đã ghi từ phiên bản trước.

Test với `MapKeyValueAdapter` phù hợp để kiểm tra logic repository KeyValue chung trong bộ nhớ. Nó không thay thế integration test Redis cho index, TTL, keyspace notification, Redis commands, transaction hoặc durability.

## 14. Lộ trình chọn abstraction trong ứng dụng

Khi tích hợp Spring Data Redis vào ứng dụng đã học Spring Data KeyValue, có thể ra quyết định theo trình tự:

1. **Xác định dữ liệu là entity hay cấu trúc Redis:** nếu là aggregate/domain entity, bắt đầu với Redis Repository; nếu là counter, leaderboard, set membership hoặc stream, xem Redis operations.
2. **Xác định query pattern:** nếu cần tìm theo thuộc tính, thiết kế `@Indexed` hoặc index phù hợp trước khi viết query method.
3. **Xác định vòng đời:** nếu dữ liệu có TTL, chọn `@RedisHash(timeToLive=...)` hoặc `@TimeToLive`; nếu cần phản ứng khi hết hạn, cấu hình notifications riêng.
4. **Xác định yêu cầu nguyên tử:** nếu nhiều lệnh phải cùng thành công, chọn Redis transaction hoặc Lua script phù hợp và kiểm thử trên backend.
5. **Xác định yêu cầu persistence:** kiểm tra RDB/AOF, replication, backup và recovery của Redis deployment.
6. **Giữ service ở abstraction phù hợp:** dùng Repository cho entity CRUD; dùng RedisOperations khi cần cấu trúc/lệnh Redis chuyên biệt.

## 15. Ghi nhớ

- Spring Data Redis tái sử dụng tư tưởng và hạ tầng Repository/KeyValue nhưng cung cấp adapter, template và mapping chuyên biệt cho Redis.
- `KeyValueOperations`, `KeyValueTemplate` và `KeyValueAdapter` tạo ranh giới chung; Redis-specific implementation chuyển thao tác thành lệnh và cấu trúc Redis.
- `@EnableRedisRepositories` bật repository scanning; `@RedisHash` xác định keyspace và `@Id` xác định ID.
- Query theo thuộc tính cần index phù hợp như `@Indexed`; parser hiểu tên method không tự tạo khả năng query tùy ý trên Redis.
- `@TimeToLive` và `@RedisHash(timeToLive=...)` dùng khả năng expiration của Redis; keyspace notifications cần cấu hình riêng.
- `@GeoIndexed`, secondary index, expiration event và Redis data structures là khả năng riêng của module/backend Redis.
- Dùng Repository cho CRUD entity; dùng `RedisOperations`/`RedisTemplate` cho Redis List, Set, Stream, script, pipeline hoặc lệnh chuyên biệt.
- Không suy ra transaction, batch atomicity, durability, concurrency hoặc query support chung từ abstraction KeyValue.
- Test Map adapter không thay thế integration test với Redis thật cho index, TTL, notifications, transaction và serialization.

