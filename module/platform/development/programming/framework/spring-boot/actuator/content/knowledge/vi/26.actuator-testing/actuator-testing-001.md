# Kiểm thử HealthIndicator và InfoContributor độc lập

HealthIndicator và InfoContributor là những điểm mở rộng của Spring Boot Actuator, nhưng logic bên trong chúng không nhất thiết phải được kiểm tra bằng cách khởi động toàn bộ ứng dụng. Có thể tạo đối tượng trực tiếp, điều khiển dependency và kiểm tra kết quả bằng JUnit.

Trong chương **Kiểm thử Actuator**, bài học này tập trung vào kiểm thử độc lập hai loại contributor: chính sách đánh giá health và nội dung thông tin được công bố. Ví dụ dùng Java 17, JUnit Jupiter và API của Spring Boot 3.5. Các dependency được thay bằng dữ liệu hoặc hàm giả lập, không kết nối dịch vụ bên ngoài.

## 1. Xác định đúng phạm vi của unit test

Hai hợp đồng chính:

| Đối tượng | Đầu vào được kiểm soát | Kết quả cần kiểm tra |
|---|---|---|
| HealthIndicator | Kết quả probe, dữ liệu ngưỡng, lỗi dependency | Health status và details |
| InfoContributor | Metadata đã cung cấp | Những mục được thêm vào Info.Builder |

HealthIndicator cung cấp Health qua health(). InfoContributor thêm dữ liệu vào một builder qua contribute(builder). Có thể kiểm tra cả hai bằng lời gọi Java thông thường; không cần HTTP server chỉ để biết một probe thất bại có tạo DOWN hay không. Xem [HealthIndicator API](https://docs.spring.io/spring-boot/3.5/api/java/org/springframework/boot/actuate/health/HealthIndicator.html) và [InfoContributor API](https://docs.spring.io/spring-boot/3.5/api/java/org/springframework/boot/actuate/info/InfoContributor.html).

Những điều unit test này **chưa chứng minh**:

- Đối tượng đã được Spring đăng ký thành bean.
- Endpoint có được expose hoặc đúng path không.
- Người dùng nào được xem details.
- Health tổng hợp hoặc health group có dùng contributor này không.
- Status được ánh xạ sang HTTP code thế nào.
- JSON được serialize đúng ở endpoint thật.
- Client dependency có timeout và giao thức đúng không.

Các câu hỏi đó cần kiểm thử ở lớp tương ứng. Không dùng một bài test trực tiếp health() để kết luận readiness HTTP đã đúng.

## 2. Dependency kiểm thử tối thiểu

Trong dự án đã dùng dependency management của Boot:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-actuator</artifactId>
</dependency>

<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-test</artifactId>
    <scope>test</scope>
</dependency>
```

Starter test cung cấp JUnit Jupiter và các thư viện kiểm thử phổ biến; dùng phiên bản do Boot quản lý. Xem [Spring Boot: Testing](https://docs.spring.io/spring-boot/3.5/reference/testing/index.html).

Các test trong bài không dùng SpringBootTest, SpringExtension hoặc ApplicationContext. Việc thiếu những annotation này là có chủ đích: chúng đang kiểm tra đối tượng và hợp đồng dữ liệu.

Có thể dùng Mockito khi dependency phức tạp. Với một interface một phương thức, lambda hoặc fake nhỏ thường đủ rõ ràng và không cần thêm cơ chế mocking.

## 3. Viết hợp đồng trước khi viết test

Giả sử ứng dụng cần kiểm tra một dịch vụ tồn kho:

| Tình huống | Status | Details công bố |
|---|---|---|
| Probe trả true | UP | dependency=inventory |
| Probe trả false | DOWN | dependency=inventory, reason=unavailable |
| Probe phát sinh IOException | DOWN | dependency=inventory, reason=probe-io-failure |
| Dependency phục hồi sau lần lỗi | UP ở lần kiểm tra mới | Không giữ reason lỗi của lần trước |

Đây là chính sách ví dụ của ứng dụng. DOWN không phải lựa chọn bắt buộc cho mọi lỗi bên ngoài. Khi áp dụng thực tế, phải xác định contributor này được dùng trong health group nào; không tự đưa mọi dependency dùng chung vào liveness.

Không trả raw exception message trong details của ví dụ. URL có mật khẩu, token hoặc dữ liệu khách hàng có thể nằm trong thông báo lỗi. Test phải kiểm tra cả nội dung được phép công bố, thay vì chỉ kiểm tra status.

## 4. Một HealthIndicator có dependency tường minh

Tệp InventoryHealthIndicator.java:

```java
package com.example.operations;

import java.io.IOException;
import java.util.Objects;
import org.springframework.boot.actuate.health.Health;
import org.springframework.boot.actuate.health.HealthIndicator;

public final class InventoryHealthIndicator implements HealthIndicator {

    private final InventoryProbe probe;

    public InventoryHealthIndicator(InventoryProbe probe) {
        this.probe = Objects.requireNonNull(probe);
    }

    @Override
    public Health health() {
        try {
            if (probe.available()) {
                return Health.up()
                        .withDetail("dependency", "inventory")
                        .build();
            }
            return Health.down()
                    .withDetail("dependency", "inventory")
                    .withDetail("reason", "unavailable")
                    .build();
        }
        catch (IOException ex) {
            return Health.down()
                    .withDetail("dependency", "inventory")
                    .withDetail("reason", "probe-io-failure")
                    .build();
        }
    }

    @FunctionalInterface
    public interface InventoryProbe {
        boolean available() throws IOException;
    }
}
```

Thiết kế tách hai trách nhiệm:

- Probe thực hiện việc đọc trạng thái dependency.
- Indicator ánh xạ kết quả thành Health.

Trong unit test, probe không cần là HTTP client thật. Trong ứng dụng, nó có thể là adapter cho client đã có timeout và chính sách mạng phù hợp.

Ví dụ chỉ bắt IOException theo hợp đồng probe. Không tự diễn giải rằng mọi RuntimeException đều được chuyển DOWN. HealthIndicator là interface, không tự bọc exception của một implementation bất kỳ.

Health cho phép đọc status và details trực tiếp; không cần chuyển sang chuỗi hoặc JSON trước khi assertion. Xem [Health API](https://docs.spring.io/spring-boot/3.5/api/java/org/springframework/boot/actuate/health/Health.html).

## 5. Kiểm thử trạng thái bình thường, lỗi và phục hồi

Tệp InventoryHealthIndicatorTest.java, cùng package trong nguồn test:

```java
package com.example.operations;

import static org.junit.jupiter.api.Assertions.assertAll;
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.io.IOException;
import java.util.Map;
import java.util.concurrent.atomic.AtomicBoolean;
import org.junit.jupiter.api.Test;
import org.springframework.boot.actuate.health.Health;
import org.springframework.boot.actuate.health.Status;

class InventoryHealthIndicatorTest {

    @Test
    void reportsUpWhenInventoryIsAvailable() {
        InventoryHealthIndicator indicator =
                new InventoryHealthIndicator(() -> true);

        Health result = indicator.health();

        assertAll(
                () -> assertEquals(Status.UP, result.getStatus()),
                () -> assertEquals(
                        Map.of("dependency", "inventory"),
                        result.getDetails())
        );
    }

    @Test
    void reportsDownWhenInventoryIsUnavailable() {
        InventoryHealthIndicator indicator =
                new InventoryHealthIndicator(() -> false);

        Health result = indicator.health();

        assertAll(
                () -> assertEquals(Status.DOWN, result.getStatus()),
                () -> assertEquals(
                        Map.of(
                                "dependency", "inventory",
                                "reason", "unavailable"),
                        result.getDetails())
        );
    }

    @Test
    void convertsIoFailureToSanitizedDownDetails() {
        InventoryHealthIndicator indicator =
                new InventoryHealthIndicator(() -> {
                    throw new IOException(
                            "Cannot reach https://secret.example?token=private");
                });

        Health result = indicator.health();

        assertAll(
                () -> assertEquals(Status.DOWN, result.getStatus()),
                () -> assertEquals(
                        Map.of(
                                "dependency", "inventory",
                                "reason", "probe-io-failure"),
                        result.getDetails())
        );
    }

    @Test
    void reportsRecoveryWithoutRetainingPreviousReason() {
        AtomicBoolean available = new AtomicBoolean(false);
        InventoryHealthIndicator indicator =
                new InventoryHealthIndicator(available::get);

        Health first = indicator.health();
        available.set(true);
        Health second = indicator.health();

        assertAll(
                () -> assertEquals(Status.DOWN, first.getStatus()),
                () -> assertEquals(Status.UP, second.getStatus()),
                () -> assertEquals(
                        Map.of("dependency", "inventory"),
                        second.getDetails())
        );
    }
}
```

Test lỗi dùng một message chứa dữ liệu nhạy cảm giả. So sánh toàn bộ map theo hợp đồng giúp phát hiện việc vô tình thêm exception hoặc URL vào kết quả.

Test phục hồi có giá trị riêng: phát hiện indicator giữ builder hoặc cache trạng thái lỗi không đúng, khiến reason cũ còn xuất hiện sau khi dependency tốt lại.

Không assert thứ tự phần tử map. Không so sánh Health.toString() vì cách trình bày không phải hợp đồng mà ví dụ đang bảo vệ. Các assertion trực tiếp được hỗ trợ bởi [JUnit Assertions](https://docs.junit.org/5.11.0/api/org.junit.jupiter.api/org/junit/jupiter/api/Assertions.html).

### Chọn mức assertion phù hợp

So sánh toàn bộ details thích hợp khi tập trường công bố là hợp đồng chặt chẽ. Nếu contributor được thiết kế cho phép thêm metadata, có thể chỉ kiểm tra các mục bắt buộc và những trường bị cấm.

Tránh hai cực:

- Chỉ assert result khác null: bỏ sót status sai và thông tin rò rỉ.
- Snapshot toàn bộ định dạng log/JSON nội bộ: làm test hỏng vì thay đổi không liên quan.

## 6. Khi dùng AbstractHealthIndicator

AbstractHealthIndicator cung cấp phần tạo Health và xử lý Exception từ doHealthCheck theo hướng DOWN. Chỉ phù hợp khi chính sách đó đúng với ứng dụng. Xem [AbstractHealthIndicator API](https://docs.spring.io/spring-boot/3.5/api/java/org/springframework/boot/actuate/health/AbstractHealthIndicator.html).

Nếu lớp của dự án kế thừa nó:

- Gọi health() trong test để đi qua hành vi công khai.
- Không gọi riêng doHealthCheck rồi bỏ qua lớp xử lý exception.
- Không mặc định dùng assertThrows cho lỗi dependency nếu hợp đồng mong đợi DOWN.
- Kiểm tra details sinh ra, vì cách thêm exception có thể công bố thông tin nhiều hơn chính sách của dự án muốn.
- Chỉ kiểm tra phần hành vi mà lớp tùy biến chịu trách nhiệm; không cần viết hàng loạt test để kiểm tra lại mọi builder của framework.

Ngược lại, nếu triển khai HealthIndicator trực tiếp như ví dụ, ứng dụng tự chịu trách nhiệm chính sách lỗi. Đổi superclass có thể đổi hành vi và cần được review bằng chính những test hợp đồng này.

## 7. InfoContributor cần kiểm tra dữ liệu, không phải lời gọi builder

InfoContributor thường công bố metadata như phiên bản ứng dụng, mã commit hoặc thông tin build. Unit test nên dùng **Info.Builder thật**, gọi contributor rồi kiểm tra Info tạo ra.

Không mock Info.Builder chỉ để verify withDetail được gọi. Một lời gọi builder đúng tên chưa chứng minh cấu trúc cuối cùng đúng, nhất là khi có nhiều contributor hoặc dữ liệu lồng nhau.

Info.Builder tạo Info từ các detail đã thêm; xem [Info.Builder API](https://docs.spring.io/spring-boot/3.5/api/java/org/springframework/boot/actuate/info/Info.Builder.html).

Hợp đồng ví dụ:

| Trường | Quy tắc |
|---|---|
| release.version | Bắt buộc, không rỗng; trim khoảng trắng |
| release.commit | Thiếu hoặc trắng thì dùng unknown |
| release.builtAt | Có giá trị thì xuất chuỗi ISO; không có thì bỏ trường |
| Mục của contributor khác | Không bị xóa bởi contributor release |
| Secret | Không được đưa vào nội dung release |

Đây là schema của bài thực hành, không phải schema bắt buộc sẵn có của Spring Boot.

## 8. Một contributor metadata dễ kiểm thử

Tệp ReleaseInfoContributor.java:

```java
package com.example.operations;

import java.time.Instant;
import java.util.LinkedHashMap;
import java.util.Map;
import org.springframework.boot.actuate.info.Info;
import org.springframework.boot.actuate.info.InfoContributor;

public final class ReleaseInfoContributor implements InfoContributor {

    private final String version;
    private final String commit;
    private final Instant builtAt;

    public ReleaseInfoContributor(
            String version, String commit, Instant builtAt) {
        if (version == null || version.isBlank()) {
            throw new IllegalArgumentException(
                    "Release version must not be blank");
        }
        this.version = version.trim();
        this.commit = (commit == null || commit.isBlank())
                ? "unknown" : commit.trim();
        this.builtAt = builtAt;
    }

    @Override
    public void contribute(Info.Builder builder) {
        Map<String, Object> release = new LinkedHashMap<>();
        release.put("version", version);
        release.put("commit", commit);
        if (builtAt != null) {
            release.put("builtAt", builtAt.toString());
        }
        builder.withDetail("release", release);
    }
}
```

Contributor nhận metadata đã có. Nó không gọi Git command, đọc mạng hoặc hỏi đồng hồ hiện tại trong mỗi lần contribute. Vì vậy output có thể được kiểm soát hoàn toàn.

Tập trường được chọn rõ ràng, không sao chép toàn bộ environment hoặc một object cấu hình có thể chứa secret.

Mỗi lần contribute tạo map mới, không giữ một builder dùng chung giữa các request. Trách nhiệm đăng ký bean và đọc metadata build thuộc wiring của ứng dụng, được kiểm tra ở lớp khác.

## 9. Kiểm thử nội dung Info và các trường tùy chọn

Tệp ReleaseInfoContributorTest.java:

```java
package com.example.operations;

import static org.junit.jupiter.api.Assertions.assertAll;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.time.Instant;
import java.util.Map;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.NullAndEmptySource;
import org.junit.jupiter.params.provider.ValueSource;
import org.springframework.boot.actuate.info.Info;

class ReleaseInfoContributorTest {

    @Test
    void contributesReleaseWithoutRemovingExistingDetails() {
        Instant builtAt = Instant.parse("2026-12-05T02:30:00Z");
        ReleaseInfoContributor contributor =
                new ReleaseInfoContributor(
                        " 1.4.2 ", " abc123 ", builtAt);
        Info.Builder builder = new Info.Builder()
                .withDetail("team", Map.of("name", "platform"));

        contributor.contribute(builder);
        Map<String, Object> details = builder.build().getDetails();

        assertAll(
                () -> assertEquals(
                        Map.of(
                                "version", "1.4.2",
                                "commit", "abc123",
                                "builtAt", "2026-12-05T02:30:00Z"),
                        details.get("release")),
                () -> assertEquals(
                        Map.of("name", "platform"),
                        details.get("team"))
        );
    }

    @ParameterizedTest
    @NullAndEmptySource
    @ValueSource(strings = {" ", "\t"})
    void usesUnknownForMissingCommit(String commit) {
        ReleaseInfoContributor contributor =
                new ReleaseInfoContributor("1.4.2", commit, null);
        Info.Builder builder = new Info.Builder();

        contributor.contribute(builder);

        assertEquals(
                Map.of(
                        "version", "1.4.2",
                        "commit", "unknown"),
                builder.build().getDetails().get("release"));
    }

    @ParameterizedTest
    @NullAndEmptySource
    @ValueSource(strings = {" ", "\t"})
    void rejectsMissingVersionAtConstruction(String version) {
        assertThrows(
                IllegalArgumentException.class,
                () -> new ReleaseInfoContributor(
                        version, "abc123", null));
    }

    @Test
    void producesConsistentDetailsForIndependentBuilders() {
        ReleaseInfoContributor contributor =
                new ReleaseInfoContributor(
                        "1.4.2",
                        "abc123",
                        Instant.parse("2026-12-05T02:30:00Z"));
        Info.Builder first = new Info.Builder();
        Info.Builder second = new Info.Builder();

        contributor.contribute(first);
        contributor.contribute(second);

        assertEquals(
                first.build().getDetails(),
                second.build().getDetails());
    }
}
```

Test commit thiếu cũng kiểm tra builtAt bị bỏ khi không có dữ liệu, vì map kỳ vọng không chứa trường này.

Parameterized test làm rõ các trạng thái null, rỗng và chỉ có khoảng trắng. Đó là những đầu vào khác nhau và không nên chỉ thử một trường hợp. Xem [JUnit ParameterizedTest](https://docs.junit.org/5.11.0/api/org.junit.jupiter.params/org/junit/jupiter/params/ParameterizedTest.html).

Test builder đã có team bảo vệ hợp đồng đóng góp: thêm release không làm mất thông tin độc lập. Nó chưa kiểm tra mọi quy tắc thứ tự của danh sách contributor thật trong endpoint.

## 10. Xử lý lỗi của InfoContributor phải có chính sách

InfoContributor không có status UP/DOWN. Thông tin release thiếu không tự trở thành một HealthIndicator lỗi.

Với dữ liệu tĩnh quan trọng, ví dụ chọn fail fast khi version không có. Đây là lỗi cấu hình được phát hiện lúc tạo đối tượng, không đợi một client gọi endpoint mới thấy.

Nếu contributor của dự án gọi một provider có thể thất bại, chọn rõ:

- Bỏ phần tùy chọn.
- Xuất một marker an toàn như unavailable.
- Dùng bản cache hợp lệ trước đó kèm độ mới.
- Hoặc để lỗi lan ra nếu hợp đồng thật sự yêu cầu.

Sau đó kiểm thử đúng chính sách đó. Không bắt mọi exception rồi trả map rỗng chỉ để endpoint luôn trông bình thường; không để exception message thành nội dung công khai.

Một unit test nên phân biệt “metadata không có” với “provider không đọc được”. Hai tình huống có thể cần hành vi khác nhau.

## 11. Sử dụng fake hoặc mock đúng ranh giới

Với health probe boolean, lambda trong ví dụ là đủ. Khi dependency trả nhiều trường, một fake nhỏ giúp biểu diễn các trạng thái rõ ràng.

Chỉ dùng mock khi cần điều khiển hoặc quan sát một ranh giới có ý nghĩa:

- Client trả một kết quả định sẵn.
- Client phát sinh loại lỗi được hợp đồng quy định.
- Health check không gọi thao tác thay đổi dữ liệu.
- Một chính sách giới hạn số lần gọi thực sự cần được bảo vệ.

Không verify mọi lời gọi nội bộ chỉ vì mocking framework cho phép. Việc đổi tên helper hoặc tách method không nên làm test hợp đồng hỏng.

Cũng không mock chính HealthIndicator rồi assert đối tượng mock trả Health.UP. Test như vậy chỉ kiểm tra cấu hình mock, không kiểm tra logic của ứng dụng.

## 12. Giữ test độc lập với thời gian và môi trường

Các nguồn làm test thiếu ổn định:

| Nguồn | Cách kiểm soát |
|---|---|
| Instant.now hoặc LocalDate.now | Inject Clock hoặc nhận thời điểm cố định |
| Environment thực | Truyền cấu hình rõ ràng |
| Git command hoặc build đang chạy | Cung cấp metadata fixture |
| Dịch vụ mạng thật | Fake/mock adapter trong unit test |
| Thư mục làm việc hiện tại | Fixture hoặc đường dẫn được test quản lý |
| Mutable static state | Tạo đối tượng mới hoặc reset có chủ đích |
| Test phụ thuộc thứ tự | Mỗi test tự chuẩn bị đầu vào |

Nếu cần kiểm tra timeout của một HTTP client, đó là hợp đồng adapter và thường cần server giả có kiểm soát. Một lambda trả ngay trong unit test indicator không chứng minh timeout mạng hoạt động.

Không dùng Thread.sleep để chờ trạng thái “hy vọng đã đổi”. Không dùng một ngưỡng vài mili giây của assertTimeout làm bằng chứng về SLA của dependency. Hiệu năng và timeout cần môi trường, phạm vi đo và cách kiểm tra phù hợp.

## 13. Những case bổ sung theo logic thật

Không cần thêm mọi case dưới đây nếu lớp không có hành vi tương ứng:

| Logic | Case có giá trị |
|---|---|
| Ngưỡng dung lượng | Ngay dưới, đúng bằng và ngay trên ngưỡng |
| Cache kết quả health | Trước/sau TTL bằng Clock được điều khiển |
| Trạng thái bảo trì | Ánh xạ OUT_OF_SERVICE theo quy định |
| Lỗi dependency | Phân biệt timeout, từ chối và dữ liệu không hợp lệ |
| Metadata tùy chọn | Trường thiếu, trắng hoặc bị bỏ |
| Dữ liệu nhạy cảm | Trường cho phép và trường không được công bố |
| Nhiều lần gọi | Không giữ lỗi cũ hoặc dùng chung builder sai |
| Dữ liệu mutable | Kết quả cũ không bị thay ngoài ý muốn |

Chọn test từ quyết định nghiệp vụ. Không viết test cho từng dòng setter/builder nếu chúng không bảo vệ một hành vi có thể thay đổi sai.

Nếu cần custom Status, kiểm thử mã trạng thái tại unit test và kiểm tra riêng cách tổng hợp, thứ tự nghiêm trọng và HTTP mapping ở integration test.

## 14. Kết nối với kiểm thử Actuator cấp cao hơn

Sau khi unit test pass, cần những lớp khác tùy mục tiêu:

| Câu hỏi | Lớp kiểm tra phù hợp |
|---|---|
| Logic true/false/error có đúng không? | Unit test đối tượng |
| Bean được đăng ký đúng tên không? | Context test có phạm vi phù hợp |
| Contributor nằm trong readiness không? | Test health group/configuration |
| DOWN trả HTTP code mong đợi không? | Endpoint integration test |
| Details bị ẩn với người vô danh không? | Endpoint và security test |
| Info schema serialize đúng không? | Test HTTP/JSON |
| Timeout thực và giao thức dependency đúng không? | Adapter integration test |
| Hành vi trên artifact triển khai đúng không? | Kiểm chứng môi trường triển khai |

Việc Health chứa details không đồng nghĩa mọi người dùng HTTP nhìn được details. Ngược lại, một map sạch ở unit test không chứng minh những contributor khác cũng không công bố secret.

Health endpoint còn có aggregation, groups, access và exposure. Info endpoint còn có danh sách contributor và cấu hình công bố. Xem [Actuator Endpoints](https://docs.spring.io/spring-boot/3.5/reference/actuator/endpoints.html).

Đừng gọi cả ứng dụng chỉ để lặp lại hàng chục biến thể boolean đã được unit test bảo vệ. Chọn một số integration test có khả năng phát hiện lỗi wiring và cấu hình thật.

## 15. Chạy và đọc kết quả

Các lớp test đặt trong nguồn test cùng package với mã ví dụ. Mỗi public class cần tệp Java tương ứng.

Với dự án Maven có wrapper trên Windows, có thể chạy:

```powershell
.\mvnw.cmd "-Dtest=InventoryHealthIndicatorTest,ReleaseInfoContributorTest" test
```

Lệnh là hướng dẫn cho dự án triển khai các ví dụ, không phải bằng chứng rằng code đã được chạy trong môi trường của bài học.

Khi test hỏng:

1. Đọc expected/actual của status hoặc map.
2. Kiểm tra đầu vào fake có đúng tình huống không.
3. Xác định hợp đồng đổi hay implementation lỗi.
4. Không đổi assertion thành chấp nhận mọi status hoặc mọi map để suite pass.
5. Nếu schema công bố thay đổi có chủ đích, review cả client và quyền truy cập liên quan.

Lỗi import hoặc dependency cần được giải quyết theo phiên bản dự án; không thêm SpringBootTest như một cách sửa mọi lỗi unit test.

## 16. Bài thực hành

1. Tạo hai lớp ví dụ và các unit test.
2. Thay probe trả false thành true, quan sát test nào bảo vệ sự khác biệt.
3. Cố ý thêm exception message vào details, xem test lỗi có phát hiện nội dung ngoài hợp đồng không.
4. Cố ý giữ một builder health dùng chung qua các lần gọi, đánh giá test phục hồi.
5. Đổi builtAt thành null và kiểm tra trường được bỏ.
6. Thử metadata version null, rỗng và chỉ có khoảng trắng.
7. Thêm một mục team trước contribute rồi xác minh nó còn tồn tại.
8. Viết một danh sách ngắn những gì unit test chưa thể kết luận về endpoint thật.

Cần giải thích được:

- Vì sao không cần ApplicationContext cho các test này?
- Vì sao phải kiểm tra details ngoài status?
- Vì sao direct HealthIndicator không tự có error handling của AbstractHealthIndicator?
- Vì sao dùng Info.Builder thật tốt hơn mock lời gọi builder trong ví dụ?
- Vì sao metadata thiếu khác provider lỗi?
- Vì sao unit test DOWN chưa chứng minh readiness HTTP trả 503?
- Case nào cần chuyển sang adapter hoặc endpoint integration test?

Kiểm thử độc lập giúp giữ chính sách health và schema info rõ ràng, dễ chẩn đoán khi thay đổi. Kết hợp nó với những test wiring và HTTP được chọn đúng mục tiêu sẽ tạo bằng chứng đầy đủ hơn cho hành vi Actuator trong vận hành.
