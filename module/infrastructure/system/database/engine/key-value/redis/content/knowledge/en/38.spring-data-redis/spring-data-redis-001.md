# Cấu hình kết nối trong Spring Boot

Spring Boot có thể tạo các thành phần kết nối Redis từ dependency và cấu hình ứng dụng. Spring Data Redis cung cấp connection factory, template và các API làm việc với dữ liệu; Redis client bên dưới chịu trách nhiệm giao tiếp mạng, xác thực và điều hướng kết nối.

Cấu hình đúng cần nhiều hơn host và port. Ứng dụng phải chọn đúng topology, credential, TLS, timeout, phạm vi tài nguyên và cách xác định sẵn sàng. Bài học đi từ một kết nối local tới cấu hình triển khai có quản lý, đồng thời giải thích khi nào nên giữ auto-configuration và những dấu hiệu giúp chẩn đoán kết nối thất bại.

Các ví dụ thuộc tính dưới đây lấy Spring Boot 3.2 làm mốc cụ thể, dùng namespace `spring.data.redis`. Khi dùng một dòng Boot khác, cần đối chiếu metadata cấu hình và API của dòng đó; không giả định mọi ví dụ trên Internet dùng cùng prefix hoặc cùng tên thuộc tính.

## 1. Các lớp tham gia vào một lệnh Redis

Một lời gọi `StringRedisTemplate.opsForValue().get(key)` thường đi qua:

```mermaid
flowchart LR
    S[Service nghiệp vụ] --> T[StringRedisTemplate hoặc RedisTemplate]
    T --> F[RedisConnectionFactory]
    F --> C[Lettuce hoặc Jedis]
    C --> N[Mạng, TLS, xác thực]
    N --> R[Redis standalone, Sentinel hoặc Cluster]
```

Mỗi lớp có trách nhiệm riêng:

| Thành phần | Trách nhiệm |
|---|---|
| Spring Boot | Đọc cấu hình và tạo bean theo các điều kiện auto-configuration |
| Spring Data Redis | Cung cấp abstraction kết nối, template và thao tác dữ liệu |
| RedisConnectionFactory | Cấp kết nối theo mô hình client và topology |
| Lettuce/Jedis | Gửi lệnh, quản lý kết nối và các hành vi client tương ứng |
| Redis | Thực thi lệnh theo quyền, kiểu dữ liệu và topology máy chủ |

Có dependency Spring Data Redis không có nghĩa Spring Boot tự khởi chạy một Redis server. Endpoint phải tồn tại và có thể truy cập từ môi trường chạy ứng dụng.

## 2. Thêm dependency bằng cơ chế quản lý phiên bản của Boot

Với Gradle và dự án đã dùng dependency management của Spring Boot:

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-data-redis")
}
```

Với Maven trong một dự án đã dùng parent hoặc BOM phù hợp:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-data-redis</artifactId>
</dependency>
```

Starter này thường đưa Lettuce vào đường dependency của cấu hình mặc định tương ứng. Không tự gắn các phiên bản Spring Data, Lettuce và Netty khác nhau nếu không có lý do và kiểm tra tương thích; BOM của Boot giúp quản lý một tập phiên bản đồng bộ.

Nếu cần Jedis, phải có dependency Jedis tương thích và chọn client phù hợp. Chỉ đặt `client-type: jedis` khi thư viện cần thiết chưa có không tạo ra một Jedis client bằng phép biến đổi cấu hình.

Một ứng dụng dùng API reactive còn cần các thành phần và mô hình thực thi tương ứng. Việc kết nối Redis thành công không làm một lời gọi đồng bộ tự trở thành thao tác không chặn thread.

## 3. Cấu hình local tối thiểu có timeout rõ ràng

Ví dụ `application.yml`:

```yaml
spring:
  data:
    redis:
      client-type: lettuce
      host: 127.0.0.1
      port: 6379
      database: 0
      connect-timeout: 1s
      timeout: 500ms
```

Ý nghĩa:

- `client-type` chọn implementation client trong các điều kiện được hỗ trợ.
- `host` và `port` chỉ endpoint Redis mà ứng dụng kết nối.
- `database` chọn logical database trên topology hỗ trợ; Redis Cluster dùng database 0.
- `connect-timeout` giới hạn giai đoạn thiết lập kết nối theo client.
- `timeout` cấu hình thời hạn liên quan tới thao tác chờ lệnh theo cơ chế tương ứng.

Các timeout trên là ví dụ để diễn đạt ý định, không phải giá trị phù hợp cho mọi tải. Chúng không tự bao trùm toàn bộ deadline HTTP, thời gian đợi executor và mọi thời gian chờ pool.

Trong Boot 2.x, nhiều ví dụ dùng namespace `spring.redis`. Với mốc Boot 3.2 của bài này, dùng `spring.data.redis`. Một thuộc tính đặt sai namespace có thể không cấu hình bean như dự định, khiến ứng dụng tiếp tục dùng giá trị khác mà người triển khai không nhận ra.

### 3.1. Host phải đúng từ nơi ứng dụng chạy

`127.0.0.1` là máy hoặc network namespace của tiến trình Java. Trong container, đó thường là container ứng dụng, không phải máy host và cũng không phải một container Redis khác.

Trong môi trường container, dùng DNS service hoặc hostname có thể truy cập từ ứng dụng, chẳng hạn tên service Redis được cấu hình trong mạng triển khai. Không dùng địa chỉ bind `0.0.0.0` của server như một endpoint client thông thường.

Kết nối thành công từ terminal trên máy phát triển chưa chứng minh pod ứng dụng có cùng DNS, route, chứng chỉ và quyền truy cập.

## 4. Dùng StringRedisTemplate để xác minh đường dữ liệu

Khi auto-configuration phù hợp và không bị bean tùy chỉnh thay thế, Spring Boot có thể cung cấp các bean template cho ứng dụng.

Ví dụ service nhỏ dùng dữ liệu String:

```java
import java.time.Duration;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.stereotype.Service;

@Service
public class DemoCache {
    private final StringRedisTemplate redis;

    public DemoCache(StringRedisTemplate redis) {
        this.redis = redis;
    }

    public void put(String id, String value) {
        redis.opsForValue().set(
                "demo:cache:" + id,
                value,
                Duration.ofMinutes(5));
    }

    public String get(String id) {
        return redis.opsForValue().get("demo:cache:" + id);
    }
}
```

`get` có thể trả `null` khi khóa không tồn tại hoặc đã hết hạn; đó không tự động là lỗi kết nối. Ứng dụng cần phân biệt cache miss với ngoại lệ truy cập Redis.

Dùng String ở bước xác minh giúp quan sát key và value dễ hơn. Một `RedisTemplate<String, SomeObject>` không tự chọn định dạng JSON chỉ vì có generic type `SomeObject`. Serializer là một cấu hình khác, cần được định nghĩa và thống nhất riêng.

Không tạo `LettuceConnectionFactory`, pool hoặc `RedisClient` mới trong mỗi lần gọi `get` hoặc `put`. Template và factory do Spring quản lý cần có vòng đời cấp ứng dụng.

## 5. Tách cấu hình môi trường và thông tin bí mật

Một cấu hình triển khai có thể nằm trong `application-prod.yml`:

```yaml
spring:
  data:
    redis:
      client-type: lettuce
      host: ${REDIS_HOST}
      port: ${REDIS_PORT:6379}
      username: ${REDIS_USERNAME}
      password: ${REDIS_PASSWORD}
      database: 0
      connect-timeout: 2s
      timeout: 1s
      ssl:
        enabled: true
```

Cấu hình này giả định endpoint yêu cầu ACL username/password và TLS. Nếu môi trường không dùng một cơ chế nào đó, cần cấu hình theo hợp đồng thật thay vì để placeholder bắt buộc mà không có giá trị.

Các tên `REDIS_HOST` và `REDIS_PASSWORD` ở đây là biến được tham chiếu rõ qua placeholder. Có thể cấp chúng bằng môi trường tiến trình, cơ chế secret của nền tảng hoặc nguồn cấu hình được dự án quản lý.

Spring Boot cũng hỗ trợ binding từ biến môi trường theo quy tắc của nó, ví dụ `SPRING_DATA_REDIS_HOST`. Cần phân biệt biến được tự ánh xạ với biến do chính mình tham chiếu trong YAML.

Một file `.env` không tự trở thành nguồn cấu hình của mọi ứng dụng Spring Boot. IDE, công cụ chạy container hoặc một cơ chế nạp riêng có thể đọc nó; cần kiểm tra đường cấp biến thực tế thay vì chỉ kiểm tra file đã tồn tại.

### 5.1. Profile và giá trị có hiệu lực

Kích hoạt profile theo cách triển khai đã chọn, chẳng hạn biến môi trường `SPRING_PROFILES_ACTIVE=prod`. Không giả định `application-prod.yml` được dùng chỉ vì nó nằm trong thư mục cấu hình.

Các nguồn cấu hình có thứ tự ưu tiên. Biến môi trường hoặc tham số chạy có thể ghi đè giá trị trong file. Khi chẩn đoán, cần xác định host, port, topology và các lựa chọn không nhạy cảm đang có hiệu lực; không in toàn bộ cấu hình chứa password ra log.

Cũng tránh cấu hình đồng thời URL và từng trường host/port/credential mà không hiểu quy tắc ưu tiên của auto-configuration đang dùng. URI có thể chứa nhiều phần thông tin kết nối và dễ trở thành nguồn mâu thuẫn hoặc làm lộ secret khi được log nguyên chuỗi.

## 6. ACL và TLS giải quyết hai lớp khác nhau

Username/password xác thực danh tính; ACL giới hạn những lệnh và khóa danh tính đó được phép sử dụng. TLS bảo vệ đường truyền và xác minh đầu cuối theo cấu hình tin cậy.

Một kết nối có thể:

- Thiết lập TCP thành công nhưng xác thực thất bại.
- Xác thực thành công nhưng bị từ chối một lệnh hoặc một key pattern.
- Có credential đúng nhưng TLS handshake thất bại.
- Kết nối đúng server nhưng không tin cậy chứng chỉ hoặc hostname.

Vì thế, `WRONGPASS`, `NOPERM` và lỗi handshake cần các hướng điều tra khác nhau. Không giải quyết lỗi TLS bằng cách tắt xác minh hoặc giải quyết `NOPERM` bằng cách cấp quyền quản trị cho mọi ứng dụng.

Với TLS, trust store, certificate chain và hostname phải phù hợp với môi trường Java. Nếu cần cơ chế chứng chỉ hoặc client certificate đặc biệt, cấu hình phải theo API và khả năng của dòng Boot/client đang dùng.

Password không nên nằm trong mã nguồn, exception tự tạo hoặc metric label. Cũng cần tránh log URI chứa credential. Khi xoay vòng secret, kiểm tra cách connection hiện có được tái xác thực hoặc tái tạo; thay giá trị nguồn cấu hình không tự bảo đảm mọi socket đang mở lập tức dùng credential mới.

## 7. Chọn đúng topology trước khi tinh chỉnh pool

Có ba mô hình phổ biến:

| Topology | Ứng dụng cần biết | Vai trò của client |
|---|---|---|
| Standalone | Endpoint Redis phục vụ dữ liệu | Kết nối trực tiếp theo cấu hình |
| Sentinel | Tên master và các Sentinel để khám phá | Tìm endpoint dữ liệu và theo dõi failover |
| Cluster | Một tập seed node và quy tắc topology | Điều hướng key theo slot và xử lý redirect |

Host/port của standalone không thay thế cấu hình Sentinel hoặc Cluster. Một endpoint thuộc hệ thống Cluster cũng không làm client standalone tự có đầy đủ năng lực định tuyến Cluster.

Nên dùng cấu hình hoặc profile tách bạch theo topology. Không để ba mẫu cấu hình cùng tồn tại rồi dựa vào giả định về mẫu nào sẽ được ưu tiên.

### 7.1. Ví dụ Sentinel

```yaml
spring:
  data:
    redis:
      client-type: lettuce
      username: ${REDIS_USERNAME}
      password: ${REDIS_PASSWORD}
      database: 0
      connect-timeout: 2s
      timeout: 1s
      sentinel:
        master: commerce-master
        nodes:
          - sentinel-a.internal:26379
          - sentinel-b.internal:26379
          - sentinel-c.internal:26379
        username: ${REDIS_SENTINEL_USERNAME}
        password: ${REDIS_SENTINEL_PASSWORD}
```

Tên master phải khớp tên Sentinel đang quản lý. Credential Sentinel và credential Redis data node là hai phạm vi riêng; không mặc định chúng giống nhau hoặc chỉ cần xác thực một phía.

Các endpoint dữ liệu mà Sentinel trả về phải truy cập được từ ứng dụng. Kết nối được tới Sentinel không chứng minh đã kết nối được tới master. Cấu hình TLS cho hạ tầng Sentinel và data node cũng cần phù hợp với mô hình triển khai và khả năng client.

### 7.2. Ví dụ Cluster

```yaml
spring:
  data:
    redis:
      client-type: lettuce
      username: ${REDIS_USERNAME}
      password: ${REDIS_PASSWORD}
      database: 0
      connect-timeout: 2s
      timeout: 1s
      cluster:
        nodes:
          - redis-a.internal:6379
          - redis-b.internal:6379
          - redis-c.internal:6379
        max-redirects: 5
      lettuce:
        cluster:
          refresh:
            adaptive: true
            period: 30s
```

Seed node chỉ là điểm vào để khám phá topology. Các địa chỉ node được quảng bá trong Cluster phải có DNS, route, port và chứng chỉ phù hợp từ nơi Java chạy.

Refresh theo chu kỳ và theo tín hiệu topology giúp client cập nhật thay đổi, nhưng cũng tạo thêm hoạt động quản lý. Các giá trị ví dụ cần được đánh giá theo kích thước cụm và yêu cầu failover.

Cluster dùng database 0. Các lệnh nhiều khóa vẫn phải tuân theo điều kiện hash slot; auto-configuration không biến một thao tác `CROSSSLOT` thành một transaction phân tán hợp lệ.

## 8. Timeout cần khớp workload

Hai timeout cấu hình cơ bản không giải quyết mọi thời gian chờ:

```text
chờ thread hoặc executor
    + chờ connection pool khi có
    + thiết lập kết nối
    + gửi lệnh và chờ phản hồi
    + retry hoặc reconnect
    + xử lý kết quả
```

Một request có deadline 800 ms không nên được phép chờ pool hai giây trước khi command timeout bắt đầu. Cần xét toàn bộ ngân sách ở cấp ứng dụng.

Workload cũng quan trọng. Các lệnh cache ngắn có thể dùng deadline khác vòng đọc `XREADGROUP BLOCK`. Nếu Redis được yêu cầu chờ dữ liệu hai giây mà client chỉ cho phép đợi 500 ms, vòng đọc có thể timeout liên tục dù server đang hoạt động đúng.

Reconnect không đồng nghĩa mọi lệnh đang chạy được retry an toàn. Timeout sau một lệnh ghi có thể để lại kết quả chưa rõ; với `INCR`, thêm job hoặc tác dụng phụ nghiệp vụ, cần idempotency hoặc đối soát thay vì tự thử lại vô điều kiện.

## 9. Pool là lựa chọn theo mô hình client

Lettuce có thể chia sẻ một kết nối native cho nhiều lệnh thông thường. Pool hữu ích trong các đường sử dụng cần tài nguyên riêng, nhưng không nên được bật chỉ vì ứng dụng có nhiều thread.

Ví dụ cấu hình pool Lettuce khi đã có dependency pool phù hợp:

```yaml
spring:
  data:
    redis:
      lettuce:
        pool:
          enabled: true
          max-active: 16
          max-idle: 8
          min-idle: 2
          max-wait: 100ms
```

Với mô hình tương ứng, cần dependency Commons Pool 2 theo quản lý phiên bản của dự án:

```kotlin
implementation("org.apache.commons:commons-pool2")
```

Các giá trị trên chỉ minh họa. `max-active` của pool không mặc nhiên là trần của mọi loại connection trong ứng dụng. Với `LettuceConnectionFactory` dùng shared native connection, các lệnh thường và các đường cần kết nối riêng có cách dùng tài nguyên khác nhau.

Không suy luận rằng bật pool làm mọi `GET` đều mượn một socket riêng. Cần hiểu cấu hình factory và đường thao tác của Spring Data Redis đang dùng.

Đối với workload blocking hoặc transaction, tách tài nguyên và quyền sở hữu connection phù hợp. Đặt timeout mượn hữu hạn, theo dõi số người chờ và không giữ connection qua những bước gọi downstream không cần Redis.

## 10. Khi nào cần tự tạo connection factory?

Auto-configuration phù hợp khi các thuộc tính chuẩn đã mô tả được topology, credential, TLS và timeout. Tự tạo `RedisConnectionFactory` là lựa chọn cho yêu cầu thực sự cần quyền kiểm soát khác, chẳng hạn nhiều Redis độc lập hoặc cấu hình client đặc thù.

Khi tự khai báo bean, điều kiện auto-configuration có thể không còn tạo bean mặc định. Những thuộc tính trong `spring.data.redis` cũng không tự được áp dụng vào mọi object Java mà ứng dụng tự tạo.

Trước khi thêm cấu hình thủ công, cần xác định:

- Bean nào được ứng dụng inject và bean nào bị auto-configuration bỏ qua.
- Host, port, credential, TLS, database và timeout được đọc từ đâu.
- Topology nào được hỗ trợ bởi factory tùy chỉnh.
- Ai đóng client và tài nguyên I/O khi ứng dụng dừng.
- Nếu có nhiều factory/template, bean nào là mặc định và nơi nào cần qualifier.

Một lỗi phổ biến là YAML được chỉnh đúng nhưng một `@Bean` thủ công vẫn hard-code `localhost:6379`. Khi đó thay biến môi trường không làm connection thực tế thay đổi.

Nếu chỉ cần một điều chỉnh nhỏ mà dòng Boot hỗ trợ customizer phù hợp, dùng cơ chế đó có thể giữ được phần auto-configuration còn lại. Tuy nhiên, customizer cũng cần được kiểm tra xem có ghi đè lựa chọn khác hay không.

## 11. Kiểm tra kết nối và xác định chính sách startup

Việc tạo được bean không phải lúc nào cũng chứng minh Redis đã sẵn sàng cho mọi thao tác. Một số tài nguyên hoặc đường kết nối có thể được thiết lập muộn, và một lần `PING` thành công cũng không kiểm tra hết quyền nghiệp vụ.

Nếu Redis là phụ thuộc bắt buộc và yêu cầu ứng dụng không nhận việc khi chưa kết nối được, có thể thêm kiểm tra startup có chủ đích:

```java
import org.springframework.boot.ApplicationRunner;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.redis.core.RedisCallback;
import org.springframework.data.redis.core.StringRedisTemplate;

@Configuration(proxyBeanMethods = false)
public class RedisStartupCheck {
    @Bean
    ApplicationRunner verifyRedisConnection(StringRedisTemplate redis) {
        return args -> {
            String reply = redis.execute(
                    (RedisCallback<String>) connection -> connection.ping());
            if (!"PONG".equals(reply)) {
                throw new IllegalStateException("Redis connection is not ready");
            }
        };
    }
}
```

Callback để Spring quản lý connection theo cơ chế template. Không đóng connection factory được inject sau kiểm tra.

Đây là chính sách fail startup, không phải yêu cầu cho mọi ứng dụng. Nếu Redis chỉ là cache có fallback đã được thiết kế, việc từ chối khởi động khi cache tạm thời không hoạt động có thể không phù hợp. Ngược lại, một service phụ thuộc Redis để giữ công việc hoặc điều phối trạng thái có thể không nên nhận tải khi Redis chưa sẵn sàng.

`PING` kiểm tra đường lệnh cơ bản. Để xác minh quyền key và serializer, có thể dùng một phép đọc/ghi trong namespace kiểm tra được cho phép và có vòng đời rõ ràng, thay vì chạm tùy tiện dữ liệu nghiệp vụ.

## 12. Health, readiness và liveness

Với Actuator và cấu hình phù hợp, health contributor Redis có thể cung cấp tín hiệu phụ thuộc. Cần phân biệt:

| Tín hiệu | Câu hỏi |
|---|---|
| Liveness | Tiến trình có cần bị khởi động lại để phục hồi chính nó không? |
| Readiness | Instance có nên nhận công việc mới không? |
| Health của Redis | Đường kiểm tra Redis có đang đáp ứng theo cách được kiểm tra không? |

Không tự đưa mọi lỗi Redis vào liveness. Restart hàng loạt pod không sửa được một Redis đang gián đoạn và có thể tạo thêm bão kết nối.

Nếu Redis là phụ thuộc bắt buộc, có thể cân nhắc đưa Redis vào readiness group theo cấu hình của dòng Boot. Nếu là cache tùy chọn, readiness cần phản ánh đúng khả năng phục vụ có fallback.

Health check không thay thế xử lý lỗi từng lệnh. Giữa một lần kiểm tra thành công và request tiếp theo, mạng hoặc topology vẫn có thể thay đổi. Cần theo dõi command timeout, lỗi xác thực, reconnect, pool wait và độ trễ nghiệp vụ.

## 13. Chẩn đoán theo loại lỗi

| Triệu chứng | Điều cần kiểm tra |
|---|---|
| Connection refused | Endpoint, port, server có lắng nghe và route từ môi trường Java |
| Không phân giải được hostname | DNS, tên service, namespace và cấu hình mạng |
| Connect timeout | Route, firewall, endpoint sai hoặc quá tải thiết lập kết nối |
| TLS handshake thất bại | Chế độ TLS, certificate chain, trust store và hostname |
| WRONGPASS hoặc NOAUTH | Credential đúng phạm vi, username và nguồn secret đang có hiệu lực |
| NOPERM | ACL cho lệnh và key pattern cần thiết |
| Command timeout | Deadline, tải server, mạng, chờ trong client hoặc lệnh blocking |
| MOVED/ASK ngoài xử lý dự kiến | Có dùng đúng client Cluster và topology truy cập được không |
| CROSSSLOT | Các khóa của thao tác nhiều khóa không cùng slot |
| Luôn kết nối localhost dù YAML đã đổi | Profile, prefix, nguồn override và bean thủ công |
| Kết nối đúng nhưng dữ liệu nhìn như nhị phân | Serializer của key/value, không chỉ cấu hình mạng |

Khi cần so sánh bằng công cụ dòng lệnh, chạy từ môi trường có cùng khả năng truy cập và cơ chế xác thực phù hợp. Một `redis-cli` trên máy host không có cùng điều kiện với container Java trong một mạng khác.

Tránh log mật khẩu trong quá trình điều tra. Thay vào đó, ghi tên profile, loại topology, hostname không nhạy cảm, cổng và loại lỗi. Chỉ bật mức log chi tiết của client trong phạm vi và thời gian đủ cho chẩn đoán.

## 14. Vòng đời và shutdown

Factory, template và client do Spring quản lý thường có vòng đời theo container. Service dùng chúng không nên tự đóng factory sau mỗi thao tác.

Khi ứng dụng tự tạo thêm client, pool hoặc tài nguyên I/O chia sẻ, phải đăng ký cleanup và thứ tự đóng phù hợp. Một tài nguyên được tạo ngoài container không tự được Spring biết để giải phóng.

Khi dừng dịch vụ, nên ngừng nhận công việc mới, dừng vòng tạo tác vụ, chờ các tác vụ đang chạy theo giới hạn rồi mới đóng đường kết nối cần thiết. Với Streams, không xác nhận công việc chưa hoàn tất chỉ để shutdown sạch; để pending và đường phục hồi xử lý phần còn lại.

Trong rollout, pod cũ và mới có thể cùng giữ connection. Tổng kết nối Redis phải đủ cho giai đoạn đó, kể cả các đường blocking, subscription, topology và pool theo node.

## 15. Các tình huống kiểm chứng cấu hình

Một cấu hình kết nối nên được kiểm tra bằng hành vi có thể quan sát:

1. Profile đúng được kích hoạt và host/port có hiệu lực đúng môi trường.
2. Ứng dụng đọc và ghi được trong namespace cho phép, không chỉ `PING`.
3. Password sai tạo lỗi xác thực rõ ràng, không bị nuốt rồi trả cache miss.
4. ACL thiếu quyền được phân biệt với lỗi mạng.
5. TLS dùng chuỗi tin cậy và hostname hợp lệ.
6. Redis ngắt tạm thời không làm số client và thread tăng không giới hạn.
7. Timeout nằm trong deadline nghiệp vụ và không xung đột với lệnh blocking.
8. Sentinel failover hoặc Cluster chuyển topology được client xử lý theo cam kết.
9. Một bean cấu hình thủ công không âm thầm bỏ qua cấu hình đã triển khai.
10. Shutdown giải phóng tài nguyên đúng chủ sở hữu và giữ đường phục hồi công việc đang chạy.

Cấu hình kết nối tốt mô tả đúng endpoint, topology, danh tính, đường truyền và giới hạn chờ, đồng thời giữ quyền sở hữu tài nguyên rõ ràng. Với nền tảng đó, các bài về cấu trúc dữ liệu, cache, transaction và Streams có thể tập trung vào nghiệp vụ thay vì bị chi phối bởi những lỗi kết nối khó truy nguyên.