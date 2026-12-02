# Kiểm thử tích hợp với Redis thật và Testcontainers

## 1. Cần kiểm tra hợp đồng với Redis, không chỉ cách gọi mock

Một unit test có thể xác nhận service đã gọi `cache.put(id, value)`. Nó không chứng minh serializer ghi được byte tương thích, lệnh có gắn TTL, script chạy được trên phiên bản Redis đang dùng hoặc connection factory thật sự trỏ tới đúng endpoint.

**Kiểm thử tích hợp với Redis thật** chạy phần mã cần kiểm tra cùng một Redis server để xác nhận các ranh giới đó. Testcontainers giúp tạo dependency ngắn hạn bằng container, lấy địa chỉ/cổng lúc chạy và quản lý vòng đời theo test.

“Redis thật” ở đây nghĩa là server Redis thực thi giao thức và lệnh thực, không phải một Map Java giả lập. Một Redis standalone trong container vẫn chưa đại diện cho mọi đặc tính của Cluster, Sentinel, mạng nhiều vùng hoặc lưu bền production; phạm vi test phải được nói rõ.

Sau bài này, người học có thể:

- Tạo Redis container có image/version xác định và cổng host được cấp động.
- Kết nối Lettuce hoặc Spring tới container thay vì Redis cài sẵn trên máy.
- Kiểm tra round-trip, TTL, ghi có điều kiện và cạnh tranh bằng điều kiện có ý nghĩa.
- Cô lập dữ liệu giữa test và giữ đúng vòng đời client/container.
- Chạy trên CI và phân loại lỗi môi trường khác với lỗi hợp đồng ứng dụng.

## 2. Chọn nội dung cần kiểm thử ở đúng tầng

| Loại test | Mục tiêu phù hợp | Điều chưa chứng minh được |
| --- | --- | --- |
| Unit test với fake/mock | Quyết định nghiệp vụ, nhánh fallback, policy retry | Lệnh và byte thật trên Redis |
| Adapter integration test | Key, serializer, TTL, command/script và kết quả | Toàn bộ cấu hình Spring hoặc đường HTTP |
| Spring integration test | Bean, properties, cache manager, proxy và driver | Hành vi mọi topology production |
| Test topology/lỗi | Discovery, redirect, timeout, reconnect, failover | SLA ở mọi hạ tầng thực tế |
| Test tải chuyên biệt | Năng lực, latency và bão hòa | Tính đúng nghiệp vụ nếu assertion quá yếu |

Không cần viết test riêng chỉ để chứng minh Redis có `SET` và `GET`. Dùng các lệnh thật để kiểm tra hợp đồng do **ứng dụng** quyết định: tên key, byte, cách ghi TTL, kết quả khi thiếu dữ liệu và điều kiện cạnh tranh.

Mock vẫn hữu ích cho lỗi khó tạo lặp lại hoặc cho logic thuần. Tránh tự viết một Redis giả gần đầy đủ trong unit test rồi coi kết quả của nó là bằng chứng semantics Redis.

## 3. Chuẩn bị môi trường và phiên bản

Cần JVM/test framework phù hợp, container runtime mà Testcontainers hỗ trợ và quyền tạo/chạy dependency thử nghiệm. Trên nhiều máy Windows, Redis Linux image chạy qua môi trường Linux containers của Docker Desktop hoặc một runtime tương ứng.

Kiểm tra môi trường thực thi test, không chỉ terminal cá nhân: IDE, daemon build và CI runner phải truy cập được runtime và registry cần thiết. Các yêu cầu được mô tả tại [Testcontainers: container runtime requirements](https://java.testcontainers.org/supported_docker_environment/).

Một fixture nên ghi rõ:

```text
JDK và test framework
Phiên bản Testcontainers
Phiên bản Redis image, ưu tiên tag cụ thể hoặc digest
Phiên bản Java client giống ứng dụng cần kiểm tra
Cấu hình Redis có liên quan tới kịch bản
```

Không dùng `redis:latest` cho một bài kiểm tra cần tái lập. Nếu production dùng Redis 7.4, test chỉ trên một nhánh mới hơn có thể bỏ sót việc ứng dụng vô tình dùng lệnh chưa được hỗ trợ ở production.

Các ví dụ dưới dùng `redis:7.4.12-alpine` làm fixture cụ thể; đây là một tag có trong danh sách image chính thức được đối chiếu khi biên soạn. Chọn lại image/digest theo phiên bản triển khai và chính sách dependency của dự án, không hiểu fixture của bài là khuyến nghị nâng/hạ Redis production. Tham khảo [danh sách Docker Official Images cho Redis](https://raw.githubusercontent.com/docker-library/official-images/master/library/redis).

## 4. Dependency cho ví dụ Java độc lập

Ví dụ Gradle dưới đây minh họa một bộ dependency cho Java 17, JUnit Jupiter và Testcontainers 2.x. Nếu dự án đã dùng BOM của Spring Boot hoặc có bộ version quản lý tập trung, giữ chúng tương thích; không ép nâng riêng Testcontainers/client mà chưa kiểm tra cả bộ.

```groovy
plugins {
    id 'java'
}

repositories {
    mavenCentral()
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

dependencies {
    implementation 'io.lettuce:lettuce-core:7.9.0.RELEASE'

    testImplementation platform('org.junit:junit-bom:5.13.4')
    testImplementation 'org.junit.jupiter:junit-jupiter'
    testRuntimeOnly 'org.junit.platform:junit-platform-launcher'

    testImplementation platform('org.testcontainers:testcontainers-bom:2.0.5')
    testImplementation 'org.testcontainers:testcontainers'
    testImplementation 'org.testcontainers:testcontainers-junit-jupiter'

    testImplementation 'org.awaitility:awaitility:4.3.0'
}

test {
    useJUnitPlatform()
}
```

Các version là mốc của ví dụ, không phải tuyên bố chúng luôn mới nhất. Testcontainers 2.x dùng artifact `testcontainers-junit-jupiter`; nhiều bài viết 1.x dùng tên artifact khác. Không trộn tên artifact theo một thế hệ với BOM của thế hệ kia. Xem [JUnit quickstart của Testcontainers](https://java.testcontainers.org/quickstart/junit_5_quickstart/).

JUnit 5.13.4 là một release xác định có thể dùng làm mốc ví dụ; thông tin release tại [JUnit 5.13.4](https://github.com/junit-team/junit-framework/releases/tag/r5.13.4). Khi tích hợp vào dự án đang có JUnit, tránh kéo nhiều engine/platform version mâu thuẫn.

`GenericContainer` đủ để chạy Redis image cho bài này. Các module Redis khác có thể cung cấp tiện ích, nhưng không bắt buộc cài thêm một module chỉ để khởi động một standalone Redis và expose port.

## 5. Adapter nhỏ nhưng có hợp đồng thật

Giả sử ứng dụng cache tên sản phẩm theo ID. Hợp đồng là key có namespace, value UTF-8, mọi ghi có TTL và phép ghi-if-absent không ghi đè entry đã có.

File `ProductNameCache.java` trong package phù hợp của ứng dụng:

```java
import io.lettuce.core.SetArgs;
import io.lettuce.core.api.sync.RedisCommands;

import java.time.Duration;
import java.util.Objects;
import java.util.Optional;

public final class ProductNameCache {
    private final RedisCommands<String, String> commands;
    private final String prefix;
    private final long ttlMillis;

    public ProductNameCache(
            RedisCommands<String, String> commands,
            String prefix,
            Duration ttl) {
        this.commands = Objects.requireNonNull(commands);
        this.prefix = Objects.requireNonNull(prefix);
        this.ttlMillis = Objects.requireNonNull(ttl).toMillis();
        if (prefix.isBlank() || ttlMillis <= 0) {
            throw new IllegalArgumentException("Prefix and positive TTL required");
        }
    }

    public void put(String productId, String name) {
        commands.set(key(productId), Objects.requireNonNull(name),
            SetArgs.Builder.px(ttlMillis));
    }

    public boolean putIfAbsent(String productId, String name) {
        String reply = commands.set(key(productId), Objects.requireNonNull(name),
            SetArgs.Builder.nx().px(ttlMillis));
        return "OK".equals(reply);
    }

    public Optional<String> find(String productId) {
        return Optional.ofNullable(commands.get(key(productId)));
    }

    private String key(String productId) {
        if (productId == null || !productId.matches("[0-9]+")) {
            throw new IllegalArgumentException("Numeric productId required");
        }
        return prefix + productId;
    }
}
```

Mã ví dụ không tạo/đóng client vì adapter mượn một command interface do thành phần khác quản lý. Lỗi kết nối được truyền ra, khác kết quả thiếu key được biểu diễn bằng `Optional.empty()`.

`SET` kèm TTL và tùy chọn NX là một yêu cầu đơn. Không thay bằng “kiểm tra tồn tại rồi ghi” hoặc “ghi rồi đặt TTL” nếu hợp đồng cần tránh cửa sổ xen kẽ/crash giữa các lệnh.

## 6. Fixture JUnit với Redis container và cổng động

File test đặt cùng package với adapter:

```java
import io.lettuce.core.RedisClient;
import io.lettuce.core.RedisURI;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.parallel.Execution;
import org.junit.jupiter.api.parallel.ExecutionMode;
import org.testcontainers.containers.GenericContainer;
import org.testcontainers.containers.wait.strategy.Wait;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

import java.time.Duration;
import java.util.UUID;

import static org.awaitility.Awaitility.await;
import static org.junit.jupiter.api.Assertions.*;

@Testcontainers
@Execution(ExecutionMode.SAME_THREAD)
class RedisCacheIntegrationTest {
    @Container
    static final GenericContainer<?> REDIS = new GenericContainer<>(
        DockerImageName.parse("redis:7.4.12-alpine")
    )
        .withExposedPorts(6379)
        .waitingFor(Wait.forListeningPort())
        .withStartupTimeout(Duration.ofSeconds(60));

    private RedisClient client;
    private StatefulRedisConnection<String, String> connection;
    private RedisCommands<String, String> commands;
    private ProductNameCache cache;
    private String prefix;

    @BeforeEach
    void setUp() {
        RedisURI uri = RedisURI.Builder
            .redis(REDIS.getHost(), REDIS.getMappedPort(6379))
            .withTimeout(Duration.ofSeconds(2))
            .build();
        client = RedisClient.create(uri);
        connection = client.connect();
        commands = connection.sync();
        assertEquals("PONG", commands.ping());

        prefix = "it:" + UUID.randomUUID() + ":product-name:";
        cache = new ProductNameCache(commands, prefix, Duration.ofSeconds(30));
    }

    @AfterEach
    void tearDown() {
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
    void roundTripsUtf8AndKeepsProductsSeparate() {
        assertTrue(cache.find("42").isEmpty());

        cache.put("42", "Cà phê rang mộc ☕");
        cache.put("43", "Trà sen");

        assertEquals("Cà phê rang mộc ☕", cache.find("42").orElseThrow());
        assertEquals("Trà sen", cache.find("43").orElseThrow());
        assertEquals("Cà phê rang mộc ☕", commands.get(prefix + "42"));
        assertEquals("string", commands.type(prefix + "42"));
    }

    @Test
    void putIfAbsentPreservesFirstValueAndAttachesTtl() {
        assertTrue(cache.putIfAbsent("42", "first"));
        assertFalse(cache.putIfAbsent("42", "second"));
        assertEquals("first", cache.find("42").orElseThrow());

        long remaining = commands.pttl(prefix + "42");
        assertTrue(remaining > 0 && remaining <= 30_000,
            "Expected a positive remaining TTL, got " + remaining);
    }

    @Test
    void writtenEntryEventuallyExpires() {
        ProductNameCache shortLived = new ProductNameCache(
            commands, prefix, Duration.ofSeconds(2)
        );
        shortLived.put("42", "temporary");
        assertEquals("temporary", shortLived.find("42").orElseThrow());

        await()
            .pollInterval(Duration.ofMillis(100))
            .atMost(Duration.ofSeconds(15))
            .untilAsserted(() -> assertTrue(shortLived.find("42").isEmpty()));
    }
}
```

Đây là một bộ test adapter standalone, không cần khởi động toàn bộ Spring context. Không chỉ test kết quả trả về: test còn xác nhận key thực tế, kiểu dữ liệu và TTL của đường ghi có điều kiện.

`getMappedPort(6379)` chỉ dùng khi container đã được khởi động; trong ví dụ extension thực hiện việc đó trước `@BeforeEach`. Dùng `getHost()` thay vì giả định host luôn là localhost. Cơ chế mapping được mô tả tại [Testcontainers networking](https://java.testcontainers.org/features/networking/).

Cổng 6379 là cổng **bên trong** Redis container. Host port do Testcontainers cấp có thể khác mỗi lần chạy, nên không ghim host port 6379 khiến hai build tranh chấp hoặc kết nối nhầm Redis cài sẵn.

## 7. Startup, readiness và kiểm tra giao thức

Một process chạy không đồng nghĩa nó đã sẵn sàng phục vụ hợp đồng ứng dụng. Wait strategy xác định điều kiện readiness mà Testcontainers đợi, còn startup timeout giới hạn thời gian fixture được phép chờ.

Ví dụ đợi cổng lắng nghe rồi dùng `PING` qua client sau khi kết nối. Với cấu hình phức tạp hơn, có thể cần healthcheck hoặc điều kiện log/giao thức phù hợp. Không chỉ `Thread.sleep(5000)` sau start rồi hy vọng mọi máy đều đủ nhanh. Các loại wait/startup có tại [Waiting for containers](https://java.testcontainers.org/features/startup_and_waits/).

`PING` thành công mới xác nhận đường giao tiếp cơ bản; nó chưa chứng minh ACL cho script/Streams, TLS, serializer hoặc cache manager đã đúng. Những phần đó cần assertion riêng theo kịch bản.

Nếu ứng dụng dùng password/ACL/TLS, một test hoàn toàn không có chúng vẫn có ích cho adapter, nhưng không được coi là đã kiểm tra cấu hình bảo mật kết nối. Tạo fixture phù hợp hoặc nhóm test riêng cho yêu cầu đó.

## 8. TTL: kiểm tra điều kiện cuối với ngân sách chờ

Ba câu hỏi khác nhau nên có bằng chứng khác nhau:

1. Entry được ghi thành công và đọc được ngay trong cửa sổ hợp lý.
2. Key có một hạn sống dương, thay vì persistent.
3. Sau khi thời gian trôi, đọc không còn thấy entry.

Test hết hạn chỉ chờ tới khi `GET` thiếu có thể PASS ngay nếu adapter không hề ghi. Vì vậy ví dụ xác nhận có dữ liệu trước khi đợi thiếu. Test TTL chính xác bằng 2.000 ms dễ lỗi vì thời gian đã trôi giữa ghi và đọc; dùng khoảng/bound có ý nghĩa thay vì bằng tuyệt đối.

Awaitility poll điều kiện cho tới khi đúng hoặc hết deadline. Nó không thay đổi thời gian Redis hay bảo đảm hệ thống chạy đúng ở một mili giây cụ thể. Cách dùng `atMost`, polling và assertion có tại [Awaitility Usage](https://github.com/awaitility/awaitility/wiki/Usage).

Khi CI bị dừng lịch quá lâu, cả assertion “đọc ngay còn tồn tại” cũng có thể thất bại với TTL rất ngắn. Chọn thời lượng đủ cho môi trường và tách test gắn TTL khỏi test hết hạn nếu cần; đừng tăng mọi TTL lên hàng phút làm cả suite chậm.

Không chờ notification `expired` đúng lúc TTL chạm 0 để chứng minh semantics đọc. Event hết hạn có thời điểm phát phụ thuộc việc dọn và subscriber có thể mất message. Kiểm tra đọc/key deadline và kiểm tra notification là hai bài toán khác nhau.

Không dùng `ignoreExceptions()` rộng trong vòng await: lỗi mạng kéo dài không nên được coi như một lần điều kiện chưa đạt hoặc một cache miss hợp lệ.

## 9. Cô lập dữ liệu giữa test

Static container trong ví dụ dùng chung cho các phương thức của một class. Mỗi test có namespace UUID riêng nên không phụ thuộc test trước đã ghi gì.

Các chiến lược có thể chọn:

| Chiến lược | Lợi ích | Đánh đổi |
| --- | --- | --- |
| Container mới mỗi test method | Cô lập process/dữ liệu mạnh | Startup lặp nhiều, suite chậm |
| Một container mỗi class, key riêng mỗi method | Tốc độ tốt cho nhiều hợp đồng adapter | Phải quản lý namespace và tài nguyên dùng chung |
| Container dùng chung nhiều class | Giảm startup thêm | Lifecycle/context/isolation phức tạp hơn |
| Logical database riêng | Có thể thuận tiện trong standalone | Không đại diện Cluster, không tách RAM/CPU |

Với `@Container`, static field dùng chung trong phạm vi class; instance field có lifecycle theo từng test method. Extension JUnit của Testcontainers cần được sử dụng theo khả năng hỗ trợ của phiên bản; tài liệu lưu ý giới hạn với test execution song song. Ví dụ đặt chế độ tuần tự rõ ràng. Xem [Testcontainers JUnit integration](https://github.com/testcontainers/testcontainers-java/blob/main/docs/test_framework_integration/junit_5.md).

Tránh `FLUSHALL`/`FLUSHDB` để dọn dữ liệu khi test khác đang dùng cùng Redis. Namespace riêng không cứu được test khác nếu một test xóa cả database.

Với fixture riêng hoàn toàn và đã xác nhận endpoint, dọn cả database có thể là một lựa chọn kiểm soát được, nhưng phải là hợp đồng của fixture, không là lệnh cleanup mặc định được mang tới mọi môi trường.

Bộ test nhỏ có thể để container cuối class giải phóng toàn bộ dữ liệu. Suite lớn dùng chung lâu cần dọn các key đã tạo hoặc theo namespace bằng cơ chế giới hạn; không dựa vào TTL để ngay lập tức thu hồi mọi RAM.

## 10. Kiểm tra cạnh tranh bằng điểm xuất phát được điều phối

Một test tuần tự không đủ chứng minh mẫu ghi-if-absent chống được hai caller cùng lúc. Có thể thêm test sau vào class, dùng một nhóm tác vụ với latch thay vì sleep để tạo cơ hội cạnh tranh:

```java
@Test
void onlyOneCallerCreatesAnAbsentEntry() throws Exception {
    int contenders = 8;
    var executor = java.util.concurrent.Executors.newFixedThreadPool(contenders);
    var ready = new java.util.concurrent.CountDownLatch(contenders);
    var start = new java.util.concurrent.CountDownLatch(1);
    var futures = new java.util.ArrayList<java.util.concurrent.Future<Boolean>>();

    try {
        for (int i = 0; i < contenders; i++) {
            String candidate = "candidate-" + i;
            futures.add(executor.submit(() -> {
                ready.countDown();
                if (!start.await(5, java.util.concurrent.TimeUnit.SECONDS)) {
                    throw new IllegalStateException("Start signal not received");
                }
                return cache.putIfAbsent("42", candidate);
            }));
        }

        assertTrue(ready.await(5, java.util.concurrent.TimeUnit.SECONDS));
        start.countDown();

        int winners = 0;
        for (var future : futures) {
            if (future.get(5, java.util.concurrent.TimeUnit.SECONDS)) {
                winners++;
            }
        }
        assertEquals(1, winners);
        assertTrue(cache.find("42").orElseThrow().startsWith("candidate-"));
    } finally {
        start.countDown();
        executor.shutdownNow();
        assertTrue(executor.awaitTermination(5, java.util.concurrent.TimeUnit.SECONDS));
    }
}
```

Các lệnh thường có thể chia sẻ connection Lettuce theo mô hình của ví dụ. Không mang cùng giả định đó sang connection Jedis thô hoặc `MULTI`/lệnh blocking dùng chung.

Assertion kiểm tra tổng số caller được chấp nhận, không áp đặt luồng nào phải thắng. Đây là một kịch bản cạnh tranh có kiểm soát, không phải bằng chứng bao phủ mọi lịch thực thi hoặc một benchmark năng lực.

Test cần hoàn tất mọi future trước khi teardown connection/container. Một tác vụ còn chạy sau test có thể viết vào Redis ở lúc test khác đã bắt đầu hoặc tạo lỗi khó tái lập.

## 11. Spring integration: cấp endpoint động cho bean thật

Khi muốn kiểm tra `StringRedisTemplate`, serializer của template hoặc cache manager/proxy, khởi động Spring context với endpoint của container. Với Spring Boot dùng nhóm property `spring.data.redis.*`, một fragment test có thể là:

```java
@SpringBootTest
@ActiveProfiles("redis-it")
@Testcontainers
class ProductCacheSpringIntegrationTest {
    @Container
    static final GenericContainer<?> REDIS = new GenericContainer<>(
        DockerImageName.parse("redis:7.4.12-alpine")
    ).withExposedPorts(6379);

    @DynamicPropertySource
    static void redisProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.data.redis.host", REDIS::getHost);
        registry.add("spring.data.redis.port", () -> REDIS.getMappedPort(6379));
        registry.add("spring.data.redis.database", () -> 0);
    }

    @Autowired
    StringRedisTemplate redis;

    @Test
    void configuredTemplateUsesRedis() {
        String key = "it:" + UUID.randomUUID() + ":spring-check";
        redis.opsForValue().set(key, "ready", Duration.ofSeconds(30));
        try {
            assertEquals("ready", redis.opsForValue().get(key));
            Long ttl = redis.getExpire(key, java.util.concurrent.TimeUnit.MILLISECONDS);
            assertNotNull(ttl);
            assertTrue(ttl > 0 && ttl <= 30_000);
        } finally {
            redis.delete(key);
        }
    }
}
```

Đây là fragment cho dự án có Spring Boot application và các import/dependency Spring test tương ứng. `@DynamicPropertySource` là static method nhận registry; các supplier cấp giá trị khi property được giải quyết. Cơ chế được mô tả tại [Spring Dynamic Property Sources](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/ctx-management/dynamic-property-sources.html).

Profile test phải loại bỏ cấu hình mâu thuẫn như Redis URL, Sentinel, Cluster, TLS hoặc credentials production nếu fixture không cung cấp chúng. Chỉ thay host/port chưa đủ nếu một thuộc tính URL/topology khác mới là đường cấu hình được ứng dụng ưu tiên. Không để test fallback âm thầm tới Redis local khi Docker lỗi.

Với ứng dụng tự tạo client từ property riêng, phải cấp đúng property mà bean đó thật sự đọc. Đổi `spring.data.redis.port` không tác động một client tự tạo từ `REDIS_URI` nếu mã ứng dụng bỏ qua cấu hình Spring.

## 12. Service connection và vòng đời Spring context

Một lựa chọn khác trong các phiên bản Boot hỗ trợ là để container là bean test và dùng service connection:

```java
@TestConfiguration(proxyBeanMethods = false)
class RedisTestInfrastructure {
    @Bean
    @ServiceConnection(name = "redis")
    GenericContainer<?> redisContainer() {
        return new GenericContainer<>(
            DockerImageName.parse("redis:7.4.12-alpine")
        ).withExposedPorts(6379);
    }
}
```

Import cấu hình này vào test Spring phù hợp và dùng dependency `spring-boot-testcontainers` theo BOM của dự án. Trong mẫu này Spring Boot quản lý container bean; không đồng thời gắn một lifecycle JUnit khác lên cùng tài nguyên rồi dừng nó theo hai chủ sở hữu.

`name = "redis"` là gợi ý để Boot nhận diện dịch vụ khi kiểu bean là GenericContainer; tên repository mirror nội bộ có thể không tự nhận diện được. Cơ chế và điều kiện được trình bày trong [Spring Boot Testcontainers](https://docs.spring.io/spring-boot/reference/testing/testcontainers.html).

Điểm quan trọng với context caching:

```text
Spring context còn sống → connection factory/client còn dùng endpoint cũ
Container do một class test quản lý đã dừng → endpoint không còn phục vụ
Class test sau tái sử dụng context → lỗi kết nối dù cấu hình nguồn nhìn giống nhau
```

Không ghép container static dừng cuối class với một context dùng chung lâu hơn mà không đánh giá vòng đời. Có thể chọn container bean sống theo context, một lifecycle chung được thiết kế rõ, hoặc chủ động làm mới context ở ranh giới phù hợp. Không thêm `@DirtiesContext` ở mọi nơi để che lỗi sở hữu tài nguyên mà chưa hiểu chi phí.

## 13. Kiểm tra serializer và cấu trúc dữ liệu có chủ đích

Sau test String đơn giản, mở rộng theo hợp đồng ứng dụng:

| Hợp đồng | Assertion có ý nghĩa |
| --- | --- |
| JSON cache | Round-trip DTO; field/version đúng; raw bytes phù hợp reader khác |
| Hash | Đúng key, field/value; `putAll` có semantics merge được mong đợi |
| Counter | Phép tăng không mất cập nhật; value thật là dạng số Redis xử lý được |
| Set | Member trùng không tăng số lượng theo biểu diễn đã serialize |
| Sorted Set | Cập nhật score cùng member; truy vấn đúng thứ hạng/ngưỡng |
| Streams | ID, đọc group, ACK/PEL và phục hồi theo hợp đồng |
| Lua | Nhánh chấp nhận/từ chối; trạng thái cuối khi đầu vào không hợp lệ |

Round-trip cùng serializer hiện tại chưa chứng minh đọc được dữ liệu từ phiên bản trước. Dùng fixture byte lịch sử hoặc ma trận writer–reader nếu dữ liệu sống qua nhiều lần deploy.

Với schema số tiền, timestamp, ID lớn hoặc enum, kiểm tra ý nghĩa chứ không chỉ parser chạy không lỗi. Key có Unicode/định dạng khác nhau cũng có thể làm client đọc một key khác dù log hiển thị gần giống.

Cần kiểm tra `TYPE` hoặc byte thật ở một vài ranh giới quan trọng, nhưng không buộc mọi test phải biết mọi chi tiết nội bộ của adapter. Assertion nên gắn với hợp đồng cần giữ, không sao chép từng dòng triển khai thành một test tương ứng.

## 14. Test lỗi phải có trạng thái và deadline rõ ràng

Tắt container giữa một bộ test có thể kiểm tra một đường mất kết nối, nhưng nó cũng phá fixture cho các test còn lại nếu container dùng chung. Tách test gây gián đoạn thành class/fixture riêng hoặc có quy trình khôi phục được xác minh.

Các lỗi cần phân biệt:

- **Kết nối bị từ chối:** endpoint không phục vụ ở thời điểm mở kết nối.
- **Đường mạng bị giữ hoặc response bị chậm:** khác lỗi kết nối tức thời.
- **Server trả lỗi Redis:** sai kiểu, quyền, script hoặc bộ nhớ.
- **Mất response sau lệnh ghi:** kết quả có thể chưa biết, không được suy lệnh chưa thực hiện.
- **Client/pool đầy:** tài nguyên ứng dụng bão hòa dù Redis còn chạy.

Chọn công cụ tạo lỗi theo mục tiêu. Một network proxy phù hợp có thể tạo latency/disconnect; một cấu hình ACL thật kiểm tra `NOPERM`; một giới hạn memory thật kiểm tra lỗi ghi. Không thay tất cả bằng một câu `throw new RuntimeException()` rồi gọi là test tích hợp mạng.

Mỗi kịch bản cần xác định mốc kích hoạt, kết quả mong đợi, deadline và trách nhiệm dữ liệu còn lại. Với retry, kiểm tra tác dụng phụ và số lần thực thi, không chỉ cuối cùng lời gọi có trả thành công hay không.

## 15. Cấu hình server phải khớp giả thuyết đang thử

Container mặc định có thể đủ cho key/TTL cơ bản, nhưng không tự kiểm tra lưu bền, eviction hoặc replication. Một số ví dụ khác cần fixture riêng:

| Giả thuyết | Fixture cần thiết |
| --- | --- |
| AOF bảo vệ dữ liệu qua restart theo chính sách | Cấu hình persistence và vòng đời storage/process cụ thể |
| Hành vi khi `maxmemory` đầy | Ngân sách memory/policy được đặt có kiểm soát |
| ACL và TLS | User, quyền, certificate và endpoint tương ứng |
| Sentinel failover | Nhiều Redis/Sentinel với địa chỉ announce truy cập được |
| Cluster redirect/cross-slot | Redis Cluster thật và đường mạng tới node được công bố |
| Đọc replica có độ trễ | Topology replication và điểm đọc đúng vai trò |

Không coi restart một container không gắn storage cần thiết là test khôi phục dữ liệu bền. Cũng không gắn volume dùng lại tình cờ rồi cho dữ liệu test rò sang lần chạy sau.

Với Cluster, cổng động và địa chỉ mà node công bố phải được xử lý cho cả giao tiếp client–node và node–node. Một standalone Redis không phát ra các ràng buộc `MOVED`/`ASK`/slot tương ứng, nên test đó không thể xác nhận client Cluster đã cấu hình đúng.

## 16. CI: tái lập môi trường và giữ lỗi có thể chẩn đoán

Một pipeline cần đủ tài nguyên cho runtime, pull image, khởi động fixture và JVM. Startup timeout nên xét thời gian máy CI có thể cần, nhưng không dùng timeout rất lớn để che một image không chạy hoặc endpoint sai.

Các thông tin hữu ích khi lỗi gồm:

- Test case và bước đang thực hiện.
- Redis image/tag hoặc digest.
- Phiên bản client/Testcontainers/JDK.
- Container logs và exit code nếu có.
- Endpoint được mapping, đã che thông tin bí mật.
- Exception đầy đủ và các mốc startup/connect/command.

Phân loại lỗi pull image, registry rate limit, runtime không truy cập được và assertion nghiệp vụ. Thử chạy lại mãi một assertion sai làm CI xanh không tạo được bằng chứng đúng.

Nếu test bắt buộc cần Redis, không mặc định bỏ qua toàn bộ khi không có Docker rồi báo build đã xác minh tích hợp. Có thể có nhóm test opt-in cho một workflow cụ thể, nhưng kết quả phải thể hiện rõ nhóm nào đã chạy và nhóm nào chưa.

Container reuse qua nhiều lần chạy là một cơ chế khác với static container dùng chung trong một class. Testcontainers ghi rõ reuse còn mang tính experimental và không phù hợp làm mặc định CI; nó giữ container qua lần chạy nên cần đánh giá dữ liệu và cleanup. Xem [Reusable Containers](https://java.testcontainers.org/features/reuse/).

## 17. Tốc độ suite và độ tin cậy

Có thể giảm thời gian bằng cách dùng một container cho nhóm test tương thích, giữ setup nhỏ và chỉ khởi động Spring context khi cần kiểm tra wiring thật. Không phải mọi adapter test đều cần `@SpringBootTest`.

Giữ các nguyên tắc:

- Mỗi test tạo dữ liệu mình cần và không dựa vào thứ tự chạy.
- Không để clock, UUID, random hoặc thread schedule quyết định một kết quả phải cố định ngoài ý muốn.
- Với kết quả có thể nhiều thứ tự hợp lệ, kiểm tra bất biến đúng thay vì ép thứ tự ngẫu nhiên.
- Mọi future/task được chờ có deadline và kết thúc trước teardown.
- Client/connection/executor do test tạo được đóng theo quyền sở hữu.
- Retry của chính bài test không được che lỗi không ổn định mà chưa có nguyên nhân.

Một test tích hợp chức năng không phải benchmark. Nếu nó hoàn tất 1.000 command trong một thời gian trên laptop, chưa thể suy năng lực production. Test hiệu năng cần mô hình tải, môi trường, thống kê và tiêu chí riêng.

## 18. Bài thực hành mở rộng

Từ ví dụ adapter, thực hiện lần lượt trong dự án thử nghiệm:

1. Chạy test từ IDE và build tool mà không có Redis cài sẵn trên cổng 6379.
2. Cố tình đổi adapter thành `SET` không TTL, xác nhận test bắt được lỗi hợp đồng.
3. Cố tình tách ghi-if-absent thành “GET rồi SET”, quan sát vì sao test cạnh tranh cần thiết và không đảm bảo lịch nào cũng lộ race ngay.
4. Thêm fixture byte có tiếng Việt và một payload lịch sử để kiểm tra serializer.
5. Thêm test Hash field numeric hoặc Sorted Set theo nhu cầu ứng dụng.
6. Tạo một lớp Spring test xác nhận cache manager/prefix thực tế, không chỉ template đọc được.
7. Tách một fixture riêng để kiểm tra lỗi kết nối và kết quả unknown của một lệnh ghi.
8. Ghi rõ những gì standalone test đã xác minh và những gì cần bộ test topology riêng.

Những bước cố ý làm sai chỉ dành cho bài tập/nhánh thử nghiệm để đánh giá chất lượng assertion; không giữ triển khai sai trong mã ứng dụng sau khi hoàn tất.

## 19. Câu hỏi tự kiểm tra

1. Mock `RedisTemplate` chưa kiểm chứng được những hợp đồng byte/TTL nào?
2. Vì sao phải dùng `getHost()` và `getMappedPort()` thay vì cố định localhost:6379?
3. Static `@Container` khác instance `@Container` ở vòng đời nào?
4. Một test chỉ chờ tới khi key thiếu có thể PASS sai trong trường hợp nào?
5. Vì sao namespace riêng vẫn không ngăn được test khác gọi FLUSHDB làm hỏng dữ liệu?
6. Một Spring context được cache lâu hơn container của class test có thể gây lỗi gì?
7. Tắt Redis container và tạo response timeout sau lệnh ghi có phải cùng một kịch bản lỗi không?
8. Một Redis standalone trong Testcontainers có chứng minh logic failover Sentinel/Cluster đúng không?

Một bộ test tích hợp hữu ích kiểm chứng hợp đồng ứng dụng trên server thật trong một fixture có phiên bản, lifecycle và dữ liệu rõ ràng. Testcontainers cung cấp dependency có thể tái lập; độ tin cậy của bằng chứng vẫn đến từ assertion đúng, giới hạn chờ hợp lý và phạm vi kiểm thử được xác định cụ thể.