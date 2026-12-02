# Phân biệt kiểm thử giả lập với hành vi máy chủ thực

Một kiểm thử có thể xác minh rằng service đã gọi `increment(key)` nhưng chưa chứng minh Redis chấp nhận byte đang nằm trong key đó. Nó cũng có thể cho mock trả về một transaction thành công dù chuỗi lệnh thực tế không hợp lệ. Để kết luận đúng, cần biết phần nào của hệ thống thật sự được thực thi trong mỗi loại kiểm thử.

Giả lập hữu ích để kiểm tra quyết định của ứng dụng: cache miss có gọi nguồn dữ liệu không, một lỗi có được retry đúng chính sách không, hay kết quả nghiệp vụ có được xác nhận sau xử lý không. Máy chủ Redis thực cần thiết khi câu hỏi liên quan tới ngữ nghĩa lệnh, kiểu dữ liệu, TTL, transaction, Lua, giao thức và cách client hoạt động với server.

Bài học phân biệt các phạm vi đó, đưa ra một ví dụ tích hợp Java bằng Testcontainers và giải thích vì sao một Redis standalone trong container vẫn chưa đại diện cho mọi điều kiện của hệ thống triển khai.

## 1. “Giả lập” gồm nhiều loại khác nhau

| Thành phần thay thế | Đặc điểm | Ví dụ về điều có thể kiểm tra |
|---|---|---|
| Stub | Trả một kết quả đã định trước | Cache miss làm service gọi repository |
| Mock | Có thể đặt kỳ vọng và xác minh tương tác | Không xác nhận message khi handler lỗi |
| Fake | Có implementation đơn giản hơn hệ thật | Một store dùng Map cho các thao tác CRUD cần trong unit test |
| Server emulator | Cố mô phỏng giao thức hoặc một phần lệnh Redis | Client gửi được lệnh trong tập tính năng emulator hỗ trợ |
| Máy chủ Redis thật | Chạy Redis engine và giao thức thật | WRONGTYPE, TTL, Lua, WATCH và các lệnh thực tế |

Những loại này không tương đương về bằng chứng. Một fake có Map đồng bộ không tự mô phỏng hết cơ chế expiration, giới hạn số nguyên, transaction và mạng của Redis.

Cũng cần phân biệt cách đóng gói với bản chất máy chủ. Một công cụ mang tên “embedded Redis” có thể khởi chạy binary Redis thật như một tiến trình con, hoặc có thể mô phỏng hành vi bằng mã khác. Muốn phân loại, phải biết nó thực thi engine nào, phiên bản nào và cấu hình gì.

Redis thật chạy không có persistence vẫn là máy chủ Redis thật; nó chỉ không cung cấp cùng cấu hình lưu bền của môi trường khác. Ngược lại, một fake được gọi là “in-memory Redis” không trở thành engine Redis vì nó cũng dùng bộ nhớ.

## 2. Chọn loại kiểm thử theo câu hỏi

Một câu hỏi tốt xác định trước hành vi cần chứng minh:

| Câu hỏi | Cách kiểm tra phù hợp |
|---|---|
| Khi cache có value, service có bỏ qua database không? | Unit test với stub/mock có thể đủ |
| Khi Redis báo lỗi, service có dùng fallback được phép không? | Unit test cho chính sách và test tích hợp cho loại lỗi thực tế |
| Serializer có tạo đúng payload mẫu không? | Test contract byte, không nhất thiết cần server |
| Payload đó có dùng được với INCR không? | Chạy trên Redis thật |
| Transaction có rollback khi một lệnh sai kiểu không? | Chạy trên Redis thật và kiểm tra từng tác động |
| Lua có chạy và trả đúng kiểu kết quả không? | Chạy script thật qua client thật |
| Client Cluster có xử lý redirect đúng không? | Topology Cluster thật hoặc môi trường tương ứng |
| Failover có giữ được cam kết dữ liệu không? | Kiểm thử topology, persistence và lỗi được thiết kế riêng |

Không phải mọi test cần Redis thật. Cũng không phải một test dùng Redis thật là đủ cho mọi câu hỏi. Phạm vi được chọn phải khớp kết luận muốn rút ra.

## 3. Một mock có thể tạo ra bằng chứng vòng tròn

Ví dụ giả sử `values` là mock của ValueOperations:

```java
when(values.increment("counter")).thenReturn(42L);
when(values.get("counter")).thenReturn("42");

assertThat(values.increment("counter")).isEqualTo(42L);
assertThat(values.get("counter")).isEqualTo("42");
```

Các lệnh Mockito và AssertJ ở đây chỉ minh họa vấn đề. Test đã tự định nghĩa kết quả rồi xác nhận đúng các kết quả đó. Nó không chứng minh `INCR` thật tăng từ 41 lên 42, và không chứng minh serializer tạo ra byte số nguyên hợp lệ.

Một test dùng mock có giá trị hơn khi xác minh hành vi thuộc ứng dụng:

```text
given: cache đọc thất bại bằng loại lỗi tạm thời đã quy định
when: service nhận một yêu cầu đọc
then: service gọi nguồn sự thật một lần, trả kết quả và ghi metric fallback
```

Hoặc:

```text
given: xử lý nghiệp vụ ném lỗi trước commit
when: consumer xử lý message
then: ứng dụng không gọi XACK cho message đó
```

Các kết luận này không yêu cầu mock trở thành Redis. Chúng kiểm tra quyết định của code khi nhận một tín hiệu đầu vào đã xác định.

Không dùng một mock có `save` và `get` được thiết kế đồng bộ với nhau để suy ra transaction Redis đã nguyên tử. Chính implementation giả có thể đang cung cấp bảo đảm mà hệ thật không có.

## 4. Những hành vi Redis mà giả lập dễ bỏ sót

### 4.1. Byte và kiểu dữ liệu

Redis phân biệt String, Hash, List, Set, Sorted Set và Stream theo key. `GET` trên Hash gặp sai kiểu; fake có thể chỉ lấy một object trong Map và trả về mà không kiểm tra.

Một Java Long được serialize bằng cơ chế native không tự là chuỗi số Redis chấp nhận cho `INCR`. Mock nhìn thấy tham số Java không đủ kiểm tra hợp đồng byte.

### 4.2. TTL và thời điểm quan sát

Fake có thể xóa key bằng timer đơn giản hoặc chỉ kiểm tra hạn khi đọc. Redis có cơ chế expiration và thông báo hết hạn riêng. Sự kiện nhận được không phải một timer chính xác tuyệt đối tại mốc TTL lý thuyết.

Test cần phân biệt key đã không còn đọc được với việc listener đã nhận sự kiện. Đây là hai quan sát khác nhau.

### 4.3. Transaction và Lua

Redis transaction không rollback tổng quát các lệnh đã thực thi khi một lệnh khác lỗi runtime. Lua cũng không tự hoàn tác mọi ghi trước một lỗi runtime. Một fake dùng transaction của Map hoặc rollback snapshot có thể che sự khác biệt này.

Lua còn có kiểu trả về, giới hạn thực thi và cách khai báo key thật. Chỉ xác minh chuỗi script đã được truyền vào mock không chứng minh script chạy được.

### 4.4. Streams và công việc chưa hoàn tất

Một hàng đợi giả có thao tác lấy ra rồi xóa không mô phỏng đầy đủ consumer group, Pending Entries List, claim, XACK và payload bị trim. Hành vi khi consumer chết phải được kiểm chứng trên mô hình giao nhận thực tế cần dùng.

### 4.5. Lỗi mạng và kết quả chưa rõ

Một mock ném exception trước khi chạy tác dụng phụ thường tạo một loại lỗi rất rõ ràng. Mạng thật có thể mất phản hồi sau khi Redis đã ghi thành công. Nếu test chỉ mô phỏng “exception đồng nghĩa chưa thực thi”, chính sách retry có thể gây ghi lặp ở production.

## 5. Tách test contract serializer khỏi test engine

Serializer có thể được kiểm tra với byte fixture mà không cần server:

```text
DTO -> serializer -> byte mong đợi
byte của writer cũ -> reader mới -> DTO mong đợi
payload không hợp lệ -> lỗi hoặc kết quả theo hợp đồng
```

Những test này có giá trị vì định dạng byte là đầu ra thật của thành phần được kiểm tra. Tuy nhiên, chúng không chứng minh endpoint đúng, ACL đúng hoặc lệnh server chấp nhận payload đó.

Một test tích hợp bổ sung có thể ghi bằng serializer thật, thực hiện một lệnh Redis liên quan rồi đọc lại. Ví dụ, nếu ứng dụng định dùng `INCR` trên value, phải xác minh byte được ghi thực sự là biểu diễn số nguyên Redis hỗ trợ.

Round-trip writer mới và reader mới cũng chưa kiểm tra tương thích với dữ liệu cũ. Cần fixture của các phiên bản cần hỗ trợ, thay vì chỉ serialize rồi deserialize bằng cùng một cấu hình hiện tại.

## 6. Dựng một Redis thật có phiên bản cố định

Testcontainers có thể khởi chạy Redis trong container và cấp host/port thực tế cho test. Không nên cố định port host 6379, vì máy CI hoặc test chạy song song có thể đang dùng port đó.

Một cấu hình dependency minh họa cho dự án Java đã có JUnit Jupiter, AssertJ và quản lý phiên bản Lettuce:

```kotlin
dependencies {
    testImplementation(platform("org.testcontainers:testcontainers-bom:1.19.8"))
    testImplementation("org.testcontainers:junit-jupiter")
    testImplementation("io.lettuce:lettuce-core")
}
```

Các phiên bản này là mốc ví dụ, không phải lựa chọn tự động cho mọi dự án. Hãy dùng bộ phiên bản tương thích đã khóa trong dự án và image Redis phù hợp với môi trường cần kiểm chứng.

Container cần runtime tương thích và khả năng tải image hoặc dùng image đã chuẩn bị. Nếu CI không có điều kiện đó, test tích hợp đang thiếu hạ tầng; thay nó bằng mock rồi vẫn báo rằng đã kiểm chứng Redis thật là một kết luận sai.

## 7. Ví dụ Java kiểm tra ngữ nghĩa máy chủ

Ví dụ sau dùng JUnit 5, Testcontainers, Lettuce và AssertJ. Image Redis được chỉ định cụ thể để kết quả không âm thầm thay đổi theo một tag di động.

```java
import static org.assertj.core.api.Assertions.assertThat;
import static org.junit.jupiter.api.Assertions.assertThrows;

import io.lettuce.core.RedisClient;
import io.lettuce.core.RedisCommandExecutionException;
import io.lettuce.core.RedisURI;
import io.lettuce.core.api.StatefulRedisConnection;
import java.time.Duration;
import java.util.UUID;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.testcontainers.containers.GenericContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

@Testcontainers
class RedisServerBehaviorTest {
    @Container
    static final GenericContainer<?> REDIS = new GenericContainer<>(
            DockerImageName.parse("redis:7.2.4"))
            .withExposedPorts(6379);

    private RedisClient client;
    private StatefulRedisConnection<String, String> connection;

    @BeforeEach
    void connect() {
        RedisURI uri = RedisURI.Builder
                .redis(REDIS.getHost(), REDIS.getMappedPort(6379))
                .withTimeout(Duration.ofSeconds(2))
                .build();
        client = RedisClient.create(uri);
        connection = client.connect();
    }

    @AfterEach
    void close() {
        try {
            if (connection != null) {
                connection.close();
            }
        } finally {
            if (client != null) {
                client.shutdown();
            }
        }
    }

    @Test
    void incrementChangesTheValueStoredByRedis() {
        String key = "test:server:" + UUID.randomUUID();
        var commands = connection.sync();
        try {
            commands.set(key, "41");

            Long result = commands.incr(key);

            assertThat(result).isEqualTo(42L);
            assertThat(commands.get(key)).isEqualTo("42");
        } finally {
            commands.del(key);
        }
    }

    @Test
    void hashCommandRejectsAStringKey() {
        String key = "test:server:" + UUID.randomUUID();
        var commands = connection.sync();
        try {
            commands.set(key, "plain-text");

            RedisCommandExecutionException error = assertThrows(
                    RedisCommandExecutionException.class,
                    () -> commands.hget(key, "field"));

            assertThat(error.getMessage()).contains("WRONGTYPE");
            assertThat(commands.get(key)).isEqualTo("plain-text");
        } finally {
            commands.del(key);
        }
    }
}
```

Test thứ nhất không dựng trước phản hồi `42`. Nó ghi giá trị 41 thật, gọi `INCR` thật và kiểm tra cả kết quả lẫn trạng thái đọc lại. Test thứ hai xác minh lỗi kiểu dữ liệu và dữ liệu String không bị thay đổi bởi lệnh Hash không hợp lệ.

Test dùng key riêng và cleanup trong `finally`, tránh `FLUSHDB` trên một Redis có thể được nhiều test chia sẻ. Container có vòng đời theo lớp trong ví dụ này; mô hình khác phải giữ vòng đời endpoint tương thích với client và application context.

Hai test vẫn chưa kiểm tra serializer DTO, Spring wiring, TLS, ACL, persistence hoặc Cluster. Kết luận đúng là các hành vi đã nêu hoạt động với client và server trong cấu hình thử này.

## 8. TTL cần kiểm tra theo khoảng chờ có giới hạn

Một test dễ flaky là:

```text
ghi key với TTL 2 giây
sleep đúng 2 giây
assert key vừa hết hạn tại đúng mốc đó
```

Scheduler, mạng và môi trường CI có thể làm thời điểm quan sát khác dự đoán. Kiểm tra TTL nên dựa vào điều kiện với deadline, không yêu cầu một timestamp chính xác không cần thiết.

Ví dụ ý tưởng dùng Awaitility trên connection của bài:

```java
String key = "test:ttl:" + UUID.randomUUID();
var commands = connection.sync();
try {
    commands.psetex(key, 2000, "temporary");

    await().atMost(Duration.ofSeconds(10))
            .until(() -> commands.get(key) == null);

    assertThat(commands.pttl(key)).isEqualTo(-2L);
} finally {
    commands.del(key);
}
```

`await` là static method của Awaitility và cần dependency test tương ứng. Deadline phải phù hợp với mục tiêu và môi trường test; không dùng chờ vô hạn để che hệ thống treo.

Ví dụ xác minh key không còn đọc được trong cửa sổ cho phép. Nó chưa xác minh sự kiện hết hạn tới listener, cleanup index của Repository hoặc việc TTL có bị đặt lại sau update. Những câu hỏi đó cần test riêng có cấu hình listener và hành động cập nhật tương ứng.

Không yêu cầu `PTTL` đọc lại phải bằng chính xác 2000 ngay sau khi ghi: thời gian đã trôi giữa hai lệnh.

## 9. Transaction cần kiểm tra cả tác động sau lỗi

Một test dùng fake có thể khẳng định mọi lệnh đều rollback khi một lệnh lỗi. Trên Redis thật, cần kiểm tra đúng ngữ nghĩa.

Một kịch bản:

```redis
SET test:tx:type text
MULTI
HSET test:tx:type field value
SET test:tx:other completed
EXEC
```

`HSET` gặp sai kiểu tại lúc thực thi. Lệnh ghi `test:tx:other` vẫn có thể thành công. Test nên xác minh từng kết quả và trạng thái cuối, không chỉ rằng client đã ném ngoại lệ hoặc `EXEC` có phản hồi.

Nếu muốn kiểm tra WATCH, phải dùng hai connection thật có thứ tự điều phối rõ:

```text
A WATCH và đọc key
B thay đổi key
A MULTI, queue thay đổi và EXEC
xác minh EXEC bị hủy theo giao thức/client
```

Dùng latch hoặc barrier để đặt đúng thứ tự. Chỉ chạy hai thread rồi sleep ngẫu nhiên có thể không tạo ra cửa sổ cạnh tranh cần kiểm tra.

Một transaction thành công trong container cũng không chứng minh nguyên tử với cơ sở dữ liệu bên ngoài. Đó là một ranh giới khác cần được thiết kế và thử bằng tình huống lỗi phù hợp.

## 10. Lua cần chạy thật qua đường client thật

Unit test có thể xác minh ứng dụng chọn đúng script và truyền đúng key/argument. Nhưng những điểm sau cần Redis thực thi:

- Cú pháp script và các lệnh gọi bên trong.
- Kiểu key hiện có và lỗi WRONGTYPE.
- Giải mã kiểu kết quả về Java.
- Tính nguyên tử đối với client khác trong phạm vi script.
- Lỗi runtime sau một phần thay đổi.
- `EVALSHA`, trường hợp `NOSCRIPT` và fallback.

Test fallback `NOSCRIPT` phải phân biệt lỗi rõ ràng “script không có trong cache” với timeout chưa rõ script đã chạy hay chưa. Retry một script ghi sau timeout có thể áp dụng tác dụng phụ lần nữa.

Nếu script chạm nhiều khóa, test trên standalone không chứng minh nó hoạt động trên Cluster với các key thuộc slot khác nhau. Phải kiểm tra cấu trúc key và topology mà ứng dụng thật sự dựa vào.

## 11. Giả lập lỗi cần thể hiện cả trước và sau tác dụng phụ

Hai tình huống có cùng ngoại lệ phía client nhưng ý nghĩa khác nhau:

```text
A. Chưa gửi tới Redis -> lỗi kết nối -> chưa có tác dụng phụ
B. Redis đã ghi -> mất phản hồi -> client timeout -> tác dụng phụ có thể đã có
```

Unit test nên mô tả cả hai mô hình nếu chính sách retry cần xử lý chúng. Một fake có thể chủ động ghi trạng thái rồi ném một lỗi “chưa rõ kết quả” để kiểm tra logic idempotency của ứng dụng.

Tuy nhiên, fake đó vẫn không chứng minh client, socket và reconnect tạo ra cùng tín hiệu. Một số thử nghiệm tích hợp lỗi mạng có thể cần proxy hoặc cơ chế điều khiển kết nối, với ranh giới lỗi được xác định rõ.

Không dùng riêng một lệnh dừng container để tuyên bố đã mô phỏng chính xác “phản hồi bị mất sau commit”. Dừng máy chủ có thể tạo nhiều cửa sổ lỗi khác nhau. Cần có bằng chứng tác dụng phụ đã xảy ra trước khi gây lỗi nếu đó là điều test muốn kiểm tra.

Với thao tác không idempotent, test cần quan sát kết quả nghiệp vụ cuối cùng, không chỉ số lần gọi retry. Hai lần gọi `INCR` thành công sau một phản hồi bị mất có thể tạo giá trị sai dù retry policy tuân thủ đúng số lần đã cấu hình.

## 12. Redis thật trong container vẫn có giới hạn môi trường

Một container standalone mặc định không đại diện cho:

| Điều kiện triển khai | Vì sao cần phạm vi bổ sung |
|---|---|
| TLS và ACL | Kết nối không xác thực không kiểm tra trust store hoặc quyền key |
| Sentinel failover | Standalone không có khám phá master và chuyển primary |
| Redis Cluster | Không kiểm tra slot, redirect và topology nhiều node |
| Replication bất đồng bộ | Một node không thể hiện khoảng trễ replica |
| AOF/RDB và phục hồi | Container không cấu hình dữ liệu bền vững không chứng minh RPO |
| Giới hạn bộ nhớ/eviction | Một test nhỏ không tạo áp lực bộ nhớ tương ứng |
| Mạng triển khai | Local loopback không có cùng độ trễ và hạ tầng trung gian |
| Dịch vụ Redis được quản lý | Có thể khác quyền lệnh cấu hình và tính năng được cung cấp |

Nên có một baseline gần với phiên bản máy chủ và cấu hình production cần hỗ trợ. Những test topology hoặc độ bền cần được chọn theo cam kết thực tế, không nhất thiết chạy toàn bộ trong mọi unit-test cycle.

Đừng khẳng định “đã test với Redis thật nên chắc chắn đúng khi failover”. Bằng chứng phải nêu cả cấu hình và lỗi thật sự được tạo ra.

## 13. Kiểm tra đường Spring đang dùng

Một test trực tiếp bằng Lettuce kiểm tra client và server nhưng không kiểm tra bean mà service Spring inject. Nếu ứng dụng dùng RedisTemplate, RedisCacheManager hoặc Repository, cần có test tích hợp tương ứng đi qua chính abstraction đó.

Các điều cần xác minh:

- Host và mapped port của container được cấp vào đúng thuộc tính của dòng Boot.
- Profile test không còn trỏ tới Redis local hoặc một môi trường ngoài ý muốn.
- Template và cache manager dùng đúng serializer và prefix.
- Proxy caching hoặc transaction cần thiết thực sự tham gia lời gọi.
- Vòng đời container không ngắn hơn application context đang giữ endpoint.

Với `@DynamicPropertySource`, phải đăng ký host/port từ container, thay vì hard-code port mà Docker đã ánh xạ ngẫu nhiên. Nếu context được tái sử dụng nhưng container đã dừng hoặc đổi port, lỗi sau đó có thể đến từ vòng đời test chứ không phải logic ứng dụng.

Một test `@Cacheable` cần gọi bean qua Spring proxy, không `new` service rồi mong interceptor hoạt động. Một test serializer không nên bị nhầm với test mapping Hash của Repository hoặc serialization pair của cache manager.

## 14. Isolation và dữ liệu thử

Test thật dễ chịu ảnh hưởng từ dữ liệu còn lại nếu không có phạm vi sở hữu rõ:

- Dùng namespace hoặc ID riêng cho mỗi test khi chia sẻ server.
- Cleanup đúng những key test sở hữu.
- Tránh giả định test chạy theo một thứ tự cố định.
- Không dùng `FLUSHALL` hoặc `FLUSHDB` trên endpoint dùng chung ngoài phạm vi test được kiểm soát.
- Tính cả key phụ trợ của Repository, Streams group, index và shadow copy khi cần cleanup.
- Giới hạn thời gian chờ connection, lệnh, latch và điều kiện bất đồng bộ.

Một database số khác có thể hữu ích trên standalone nhưng không là cơ chế isolation chuyển nguyên trạng sang Redis Cluster, nơi dùng database 0. Prefix có chủ đích hoặc server test tách biệt thường tạo phạm vi rõ hơn.

Fixture cần dữ liệu tối thiểu để tạo ra tình huống. Không sao chép dữ liệu nhạy cảm production chỉ để có payload “thật”. Có thể giữ cấu trúc và trường hợp biên trong dữ liệu đã được tạo hoặc làm sạch phù hợp.

## 15. Đừng nhầm lỗi hạ tầng test với lỗi sản phẩm

Một test đỏ có thể do:

- Runtime container không hoạt động.
- Image không tải được.
- Port hoặc DNS từ tiến trình test không đúng.
- CI thiếu tài nguyên hoặc deadline quá ngắn.
- Phiên bản client không tương thích như dự tính.
- Ứng dụng vi phạm hành vi Redis thật.

Cần giữ log startup và lỗi client đủ để phân loại. Không tăng timeout vô hạn hoặc bỏ assertion cho tới khi test xanh mà chưa biết nguyên nhân.

Ngược lại, một test xanh do mock trả kết quả mong đợi không phải bằng chứng thay thế khi test tích hợp không chạy. Báo cáo nên phân biệt đã chạy, bị skip vì thiếu điều kiện và thất bại.

Nếu một kiểm thử bắt buộc để bảo vệ ngữ nghĩa quan trọng, môi trường CI cần làm việc thiếu hạ tầng đó trở nên rõ ràng. Không để nó bị bỏ qua âm thầm rồi xem toàn bộ suite là đã bao phủ Redis thực tế.

## 16. Tổ chức bộ kiểm thử theo trách nhiệm

Một cấu trúc có thể gồm:

| Nhóm | Nội dung chính | Giá trị |
|---|---|---|
| Unit | Nhánh nghiệp vụ, fallback, điều kiện retry, thứ tự xử lý/ack | Nhanh và định vị logic ứng dụng |
| Contract byte | Key, JSON, kiểu số, fixture phiên bản cũ | Giữ hợp đồng dữ liệu rõ |
| Integration Redis | Lệnh, TTL, Lua, transaction, serializer qua server | Xác minh ngữ nghĩa và tương tác thật |
| Integration Spring | Bean, property binding, proxy, cache manager, Repository | Xác minh đường framework thực tế |
| Topology và fault | Cluster, failover, mất phản hồi, phục hồi | Kiểm tra các cam kết khi có lỗi |

Không cần kiểm tra cùng một nhánh thuần Java ở mọi tầng. Tầng rộng hơn nên tập trung vào điều mà tầng hẹp không chứng minh được.

Khi một lỗi production bị phát hiện, đặt test ở tầng thấp nhất vẫn tái hiện đúng nguyên nhân. Nếu lỗi là JSON double-encoding, một contract test có thể giữ được bài học. Nếu lỗi là CROSSSLOT hoặc transaction không rollback, mock đơn thuần không giữ được cùng bằng chứng.

## 17. Nêu đúng kết luận sau mỗi test

Một kết quả kiểm thử nên được diễn đạt cùng phạm vi:

```text
Đã xác minh service không ack khi handler ném lỗi bằng unit test.
Đã xác minh INCR thay đổi byte String bằng Lettuce và Redis image đã chỉ định.
Đã xác minh reader mới đọc fixture của writer cũ.
Chưa kiểm tra failover hoặc persistence trong các test đó.
```

Các câu này giúp reviewer hiểu phần nào đã có bằng chứng và phần nào còn cần một loại test khác. Chúng chính xác hơn câu “Redis đã được mock đầy đủ” hoặc “mọi thứ chạy trong container nên giống production”.

Giả lập kiểm tra được cách ứng dụng phản ứng trong những tình huống đã mô tả. Redis thật kiểm tra được hành vi engine và tương tác qua client trong cấu hình được dựng. Khi hai loại bằng chứng được dùng đúng phạm vi, bộ kiểm thử vừa nhanh ở phần logic vừa đủ thực tế ở những điểm quyết định tính đúng của hệ thống dữ liệu.