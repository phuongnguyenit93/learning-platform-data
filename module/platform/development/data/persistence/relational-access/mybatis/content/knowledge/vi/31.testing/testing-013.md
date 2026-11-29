# Dùng @MybatisTest khi phù hợp với cấu hình dự án

`@MybatisTest` giúp tạo một phạm vi kiểm thử tập trung vào lớp truy cập dữ liệu MyBatis trong ứng dụng Spring Boot. Nó hữu ích khi cần gọi mapper thật, thực thi SQL và kiểm tra mapping mà không khởi tạo toàn bộ tầng web hoặc các dịch vụ ngoài ứng dụng.

Tuy nhiên, một test slice không tự tương đương cấu hình production. Datasource có thể được xử lý bởi cơ chế test database, một số bean không được nạp và transaction của test có thể che mốc commit thật. Vì vậy, lựa chọn annotation phải đi cùng việc xác nhận những thành phần mà mapper thực sự cần.

Các ví dụ mã trong bài minh họa cách tổ chức API thường dùng với Spring Boot 3 và bộ MyBatis starter tương thích. Với thế hệ Spring Boot khác, cần đối chiếu package annotation, dependency và khả năng tự cấu hình theo bộ phiên bản dự án, thay vì sao chép nguyên import.

## 1. Test slice này phù hợp để chứng minh điều gì?

Những mục tiêu thường phù hợp:

- Mapper interface liên kết đúng với XML/annotation/provider.
- SQL bind đúng tên và kiểu tham số.
- Result map, constructor mapping và TypeHandler hoạt động.
- SQL động trả đúng dữ liệu cho các nhánh đã chọn.
- Constraint và kiểu dữ liệu của database được xử lý như mong muốn.
- Plugin cần thiết phối hợp đúng trong một cấu hình persistence được xác định.

Đây là kiểm thử tích hợp của lớp dữ liệu, không phải một unit test mock mapper. SQL thật vẫn được gửi xuống database của test khi đường chạy không bị cache hoặc một cơ chế khác thay thế.

Nó không tự chứng minh toàn bộ luồng xác thực, HTTP, message broker, service orchestration hoặc cấu hình nhiều datasource phức tạp. Những mục tiêu đó có thể cần một phạm vi tích hợp khác.

## 2. Những thành phần thường có và những thành phần cần xem lại

| Thành phần | Cách nhìn khi dùng slice |
|---|---|
| DataSource và transaction infrastructure | Có cơ chế tự cấu hình phục vụ test, nhưng cần xác nhận datasource thực tế |
| `SqlSessionFactory`, `SqlSessionTemplate` | Được hỗ trợ theo cơ chế auto-configuration của integration |
| Mapper | Cần được tìm và đăng ký đúng package/factory |
| XML mapper | Phải nằm trong resources và khớp cấu hình nạp |
| Service/controller thông thường | Không phải mục tiêu mặc định của slice; import/config riêng có thể bổ sung |
| Plugin/TypeHandler/bean tùy biến | Chỉ có tác dụng nếu cấu hình nạp chúng thực sự hiện diện |
| Migration | Phải được điều phối bằng cơ chế có mặt và được cấu hình trong phiên bản/test hiện tại |

Không suy rằng tất cả `@Component` của ứng dụng đều được nạp. Cũng không suy rằng không thể có bean khác: một `@Import` hoặc cấu hình được tìm thấy vẫn có thể mở rộng context.

Mục tiêu là context nhỏ nhưng đủ đúng, không phải context nhỏ bằng cách bỏ mất những điều kiện làm mapper hoạt động đúng trong ứng dụng.

## 3. Chọn dependency cùng thế hệ với ứng dụng

Artifact hỗ trợ thường dùng là:

```xml
<dependency>
  <groupId>org.mybatis.spring.boot</groupId>
  <artifactId>mybatis-spring-boot-starter-test</artifactId>
  <version>${mybatis-spring-boot.version}</version>
  <scope>test</scope>
</dependency>
```

Property phiên bản phải được quản lý trong dự án và phù hợp với starter ứng dụng cùng thế hệ Spring Boot. Không thêm một phiên bản bất kỳ chỉ vì IDE tìm thấy annotation.

Cần có những thành phần kiểm thử mà test sử dụng, chẳng hạn JUnit Jupiter, Spring Test và JDBC driver cho database test. Kiểm tra dependency tree để hiểu chúng được cung cấp trực tiếp hay qua dependency bắc cầu.

Không trộn nhiều thế hệ Boot/MyBatis starter trong cùng classpath để giải quyết từng import riêng lẻ. Lỗi `NoSuchMethodError`, thiếu class hoặc auto-configuration không hoạt động có thể là lỗi bộ phiên bản chứ không phải lỗi mapper.

## 4. Một mapper nhỏ để kiểm tra đúng ranh giới

Ví dụ Java 17:

```java
package example.order;

public record OrderRow(Long id, String orderCode, String state) {
}
```

Mapper:

```java
package example.order.persistence;

@Mapper
public interface OrderMapper {
    OrderRow findById(
        @Param("tenantId") long tenantId,
        @Param("id") long id
    );
}
```

XML trong resources:

```xml
<mapper namespace="example.order.persistence.OrderMapper">
  <resultMap id="orderRowMap"
             type="example.order.OrderRow"
             autoMapping="false">
    <constructor>
      <idArg column="id" javaType="java.lang.Long"/>
      <arg column="order_code" javaType="java.lang.String"/>
      <arg column="state" javaType="java.lang.String"/>
    </constructor>
  </resultMap>

  <select id="findById" resultMap="orderRowMap">
    SELECT id, order_code, state
    FROM purchase_order
    WHERE tenant_id = #{tenantId}
      AND id = #{id}
  </select>
</mapper>
```

File thực tế cần khai báo XML/DTD phù hợp theo cách quản lý mapper của dự án. Ví dụ tập trung vào namespace, statement và mapping cần kiểm chứng.

Nếu XML đặt dưới `src/main/resources/mapper`, một cấu hình nạp có thể là:

```yaml
mybatis:
  mapper-locations: classpath*:mapper/**/*.xml
```

Đường dẫn cần khớp artifact được build. IDE nhìn thấy file không có nghĩa XML đã được đóng gói và nạp vào factory test.

## 5. Test cơ bản với fixture đã xác định

Giả định schema được chuẩn bị từ migration phù hợp và fixture `db/test/orders-fixture.sql` có:

```sql
INSERT INTO purchase_order (id, tenant_id, order_code, state) VALUES
    (101, 10, 'A-101', 'DRAFT'),
    (201, 20, 'B-201', 'PAID');
```

Fixture phải đáp ứng các cột/constraint thật của migration dự án. Không thay schema bằng một bảng thiếu constraint chỉ để INSERT này chạy được.

Test:

```java
import org.junit.jupiter.api.Test;
import org.mybatis.spring.boot.test.autoconfigure.MybatisTest;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.test.context.jdbc.Sql;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertNull;

@MybatisTest
@Sql("/db/test/orders-fixture.sql")
class OrderMapperTest {
    @Autowired
    private OrderMapper mapper;

    @Test
    void readsOrderInRequestedTenant() {
        OrderRow row = mapper.findById(10L, 101L);

        assertNotNull(row);
        assertEquals(101L, row.id());
        assertEquals("A-101", row.orderCode());
        assertEquals("DRAFT", row.state());
    }

    @Test
    void doesNotReadOrderFromAnotherTenant() {
        assertNull(mapper.findById(20L, 101L));
    }
}
```

Đây là một mảnh kiểm thử tích hợp cần test harness cung cấp database/schema đúng. Annotation không tự suy ra cấu trúc bảng từ `OrderRow`.

Đối chiếu nội dung và trường hợp không có kết quả, không chỉ assertion mapper khác null. Test “context khởi động được” chưa chứng minh SQL và mapping đúng.

## 6. Xác định database thực tế của slice

Test slice có cơ chế hỗ trợ test database. Việc datasource có được thay bằng database nhúng hay được giữ lại phụ thuộc annotation, cấu hình và phiên bản integration.

Không dựa vào một mặc định chưa được kiểm tra. Xác nhận URL/vendor và cấu hình hiệu lực trong môi trường test, đồng thời không ghi credential vào log.

Database nhúng có thể phù hợp khi query và kiểu dữ liệu được kiểm tra không phụ thuộc vendor. Nó không tự đại diện cho PostgreSQL, MySQL hoặc một database khác chỉ vì test SQL đơn giản đã xanh.

Nếu ứng dụng dùng JSON, array, kiểu enum riêng, upsert, phân trang đặc thù hoặc transaction behavior quan trọng, dùng database đại diện thường là cần thiết để chứng minh đúng contract đó.

## 7. Giữ datasource kiểm thử thật khi cần

Với cách tổ chức API Spring Boot 3 trong ví dụ, có thể dùng:

```java
@MybatisTest
@AutoConfigureTestDatabase(replace = AutoConfigureTestDatabase.Replace.NONE)
@ActiveProfiles("mybatis-test")
class OrderMapperDatabaseTest {
    // mapper tests
}
```

Các annotation cần import từ package phù hợp bộ phiên bản dự án; ví dụ Boot 3 dùng nhóm test auto-configuration JDBC và Spring Test tương ứng.

`Replace.NONE` chỉ nói không thay datasource theo cơ chế đó. Nó không tự tạo database, cài driver hoặc chạy migration.

Một profile riêng có thể nhận kết nối từ môi trường kiểm thử:

```yaml
spring:
  datasource:
    url: ${TEST_DB_URL}
    username: ${TEST_DB_USER}
    password: ${TEST_DB_PASSWORD}

mybatis:
  mapper-locations: classpath*:mapper/**/*.xml
```

Không để cấu hình test âm thầm fallback tới một database có dữ liệu cần giữ khi biến môi trường chưa được cung cấp. Database/container tạm hoặc dịch vụ CI riêng đều cần được khởi tạo và cấp thông tin kết nối trước khi context sử dụng datasource.

Nếu dùng cơ chế cấp datasource từ container, chọn cách tích hợp mà phiên bản Boot/Testcontainers của dự án hỗ trợ và vẫn xác nhận rằng cơ chế thay test database không làm test chạy trên một vendor khác ngoài dự định.

## 8. Migration phải sẵn sàng trước fixture và mapper

Vòng đời cần rõ:

```text
Database kiểm thử sẵn sàng
  -> migration tạo schema phiên bản mong đợi
  -> fixture được nạp
  -> test gọi mapper
```

Một số bộ phiên bản slice hỗ trợ auto-configuration cho công cụ migration; cấu hình thực tế còn phụ thuộc dependency và property. Kiểm tra điều đó thay vì mặc định mọi migration của ứng dụng đều có mặt trong mọi slice.

Nếu migration không thuộc cơ chế khởi tạo hiện tại, test harness cần điều phối nó có chủ đích. Tránh vừa auto-run vừa gọi thêm một runner không cần thiết.

Các lỗi “không có bảng” thường cần xem datasource/schema và mốc migration, không phải thêm các bean service vào slice.

Fixture nên nằm trong test resources và có dữ liệu nhỏ, xác định. Nếu chạy song song, cô lập database/schema hoặc có chiến lược tránh reset cùng một trạng thái dùng chung.

## 9. Chỉ import những thành phần cần cho contract mapper

Nếu mapper phụ thuộc vào một TypeHandler hoặc plugin do ứng dụng cung cấp, có thể import cấu hình hẹp:

```java
@MybatisTest
@Import(OrderPersistenceTestConfiguration.class)
class OrderMapperWithExtensionsTest {
    // kiểm tra mapper và những extension cần thiết
}
```

Ví dụ cấu hình test:

```java
@TestConfiguration(proxyBeanMethods = false)
class OrderPersistenceTestConfiguration {
    @Bean
    OrderMoneyTypeHandler orderMoneyTypeHandler() {
        return new OrderMoneyTypeHandler();
    }

    @Bean
    OrderTraceInterceptor orderTraceInterceptor() {
        return new OrderTraceInterceptor();
    }
}
```

Các class trong ví dụ là thành phần của ứng dụng cần được triển khai theo contract riêng. Bean chỉ có tác dụng khi quá trình xây factory thực sự sử dụng chúng theo cơ chế integration được cấu hình.

Không khai báo một bản sao khác hành vi của tenant plugin chỉ để slice dễ khởi động, rồi dùng test đó làm bằng chứng plugin production đã đúng. Nếu phải thay một dependency ngoài phạm vi, ghi rõ phần contract nào được giữ và phần nào chưa được kiểm tra.

## 10. Xác nhận cấu hình cuối khi extension có ý nghĩa

Một kiểm tra cấu hình có thể đọc factory thật:

```java
Configuration configuration =
    sqlSessionFactory.getConfiguration();

List<Interceptor> interceptors = configuration.getInterceptors();
```

Nếu thứ tự plugin quan trọng, đối chiếu danh sách và đường chạy thực tế, không chỉ xem một bean có tồn tại trong Spring context.

Tương tự, TypeHandler có thể được nạp qua bean, package scanning hoặc khai báo mapping. Kiểm tra bằng một giá trị thật đi qua mapper để chứng minh handler được chọn ở vị trí mong muốn.

Test về cấu hình hỗ trợ chẩn đoán, nhưng không thay thế test dữ liệu. Một interceptor có trong danh sách chưa chứng minh nó chặn đúng signature hoặc giữ cache/SQL nhất quán.

## 11. Mapper scanning và cấu hình gốc có thể ảnh hưởng slice

`@MybatisTest` vẫn cần biết cấu hình ứng dụng hoặc test configuration hợp lệ theo cơ chế bootstrap của Spring Boot.

Những tình huống cần kiểm tra:

| Tình huống | Hướng xử lý |
|---|---|
| Không tìm thấy cấu hình Boot | Xem vị trí package test và cấu hình bootstrap phù hợp |
| Mapper không được đăng ký | Kiểm tra `@Mapper`, `@MapperScan`, package và factory mục tiêu |
| Scan quá rộng | Thu hẹp package hoặc dùng cấu hình persistence có phạm vi rõ |
| Cấu hình gốc kéo bean ngoài mục tiêu | Tách cấu hình theo trách nhiệm hoặc chọn phạm vi test khác |
| Một bean import có nhiều dependency | Xem nó có thật sự cần cho contract mapper đang thử không |

Nếu dùng `@MapperScan`, nhớ rằng chọn một package marker thường có nghĩa scan package liên quan, không tự chỉ đăng ký đúng một interface duy nhất.

Không sửa ứng dụng bằng cách gắn thêm scanning trùng nhiều nơi để làm một test hết lỗi. Cần có một đường đăng ký mapper giải thích được cả ở test lẫn runtime.

## 12. Transaction mặc định thuận tiện nhưng có giới hạn

Các test dùng `@MybatisTest` thường được chạy trong transaction kiểm thử và rollback sau test theo cơ chế Spring Test được cấu hình. Điều này tiện cho nhiều test CRUD vì dữ liệu thay đổi không cần được giữ giữa các method.

Nhưng cần xác nhận propagation và annotation thực tế của lớp test. Những cấu hình thêm vào có thể thay đổi vòng đời đó.

Rollback sau test không tự chứng minh:

- Commit của service đã diễn ra.
- Lỗi deferred hoặc lỗi batch tại commit đã được bắt đúng.
- Cache giữa các session giữ đúng dữ liệu sau commit.
- Sequence/identity và các side effect ngoài transaction đã trở về giá trị cũ.

Một SELECT trong cùng transaction cũng có thể thấy dữ liệu chưa commit của chính nó. Không dùng nó như bằng chứng dữ liệu đã bền vững ngoài transaction.

## 13. Test commit hoặc service transaction cần phạm vi khác

Nếu mục tiêu là service tự commit/rollback, transaction bao ngoài của test có thể làm service chỉ tham gia vào transaction chưa kết thúc.

Có thể tách một lớp kiểm tra không có transaction test bao ngoài, chẳng hạn điều khiển propagation test theo cách phù hợp, rồi gọi service qua bean proxy thật. Khi đó cần seed đã được chuẩn bị đúng và cleanup riêng trong database cô lập.

Một lựa chọn minh họa trong Spring Test là:

```java
@MybatisTest
@Import(OrderImportService.class)
@Transactional(propagation = Propagation.NOT_SUPPORTED)
class OrderImportTransactionTest {
    // gọi service qua bean Spring và kiểm tra sau khi lời gọi kết thúc
}
```

Cách này chỉ phù hợp nếu service và các dependency cần thiết đã được cung cấp, và transaction configuration thật sự là điều đang muốn kiểm tra. Nó không biến mọi service phức tạp thành một mapper slice thích hợp.

Khi transaction test bị tắt, gọi mapper trực tiếp có thể không còn được rollback tự động như test CRUD ban đầu. Đừng áp cấu hình đó rộng cho cả bộ test mà không thay chiến lược dữ liệu.

`@Rollback(false)` cũng không tự đặt assertion vào sau mốc commit. Commit có thể diễn ra sau phần thân test, nên lỗi chỉ phát hiện ở đó cần một cách điều phối/quan sát riêng.

## 14. Batch, cursor và lazy loading cần kiểm tra đúng vòng đời

### Batch

Nếu ứng dụng dùng executor batch, test phải cấu hình template/session tương ứng. Lời gọi mapper có thể mới enqueue; cần flush hoặc kết thúc transaction tại mốc cần kiểm chứng.

Không trộn executor type tùy tiện trong một transaction đã gắn session. Một mapper SIMPLE dùng làm bước kiểm chứng có thể xung đột với transaction batch thay vì giúp thấy dữ liệu đã commit.

### Cursor

Cursor cần session và tài nguyên còn hợp lệ trong lúc tiêu thụ. Một transaction test kéo dài có thể khiến code dùng cursor trông hợp lệ dù service production trả cursor sau khi session đã đóng.

Cần có test theo đúng vòng đời mà ứng dụng dùng, không chỉ duyệt được cursor trong phạm vi test rộng hơn.

### Lazy loading

Việc test truy cập quan hệ khi transaction/session test vẫn mở chưa chứng minh quan hệ đó có thể được truy cập ở tầng serialization sau khi service đã kết thúc.

Những giới hạn này không phải lỗi của slice; chúng là lý do phải chọn ranh giới test theo hợp đồng thật.

## 15. Nhiều datasource hoặc routing: đừng mặc định slice đã tái hiện đủ

MyBatis auto-configuration đơn giản thường dựa vào những điều kiện về datasource/candidate phù hợp. Khi ứng dụng có nhiều factory, template và transaction manager, cấu hình tùy biến mới là phần quyết định mapper dùng nguồn dữ liệu nào.

Cần xác nhận:

- Mapper nào gắn với factory/template nào.
- Database test của từng nguồn dữ liệu.
- Migration/resources được nạp vào đúng nguồn.
- Transaction manager nào áp dụng.
- Routing context được thiết lập trước mốc lấy connection nào.
- Plugin/TypeHandler có mặt ở từng factory nào.

Một slice chỉ có một datasource mặc định có thể kiểm tra đúng SQL nhưng không chứng minh routing của ứng dụng.

Nếu phải import nhiều cấu hình để tái hiện phần này, một integration test với cấu hình persistence đầy đủ hoặc `@SpringBootTest` có thể diễn đạt mục tiêu rõ hơn. Không gắn đồng thời `@MybatisTest` và `@SpringBootTest` lên cùng lớp như cách cộng hai phạm vi bootstrap.

## 16. Khi nào dùng slice, khi nào mở rộng phạm vi?

| Mục tiêu | Phạm vi có thể phù hợp |
|---|---|
| XML, binding, resultMap của một nhóm mapper | `@MybatisTest` |
| TypeHandler/plugin với cấu hình persistence nhỏ | Slice và import có chủ đích |
| Service mỏng chỉ phối hợp mapper, dependency ít | Có thể import vào slice nếu contract được giữ rõ |
| Nhiều datasource/routing/transaction tùy biến | Cấu hình tích hợp chuyên biệt hoặc phạm vi ứng dụng rộng hơn |
| Xác thực HTTP tới database | Test toàn luồng phù hợp |
| Logic Java thuần không cần SQL | Unit test không cần Spring context |

Không cần dùng phạm vi rộng nhất cho mọi mapper. Ngược lại, đừng giữ slice bằng mọi giá nếu nó buộc phải thay bỏ chính cấu hình đang gây rủi ro.

Một bộ test có thể kết hợp nhiều mức: phần lớn mapper test chạy nhỏ, một số integration test chứng minh wiring/transaction của ứng dụng thật.

## 17. Giữ assertion và fixture có ý nghĩa

Một test mapper tốt nên đối chiếu những điểm thuộc contract:

- Giá trị và kiểu kết quả, bao gồm null và tiền/thời gian khi liên quan.
- Không có hàng và nhiều hàng.
- Các nhánh SQL động quan trọng.
- Tenant/phạm vi bản ghi nếu mapper thực thi chúng.
- Tác động ghi và hàng ngoài phạm vi không bị thay đổi.
- Constraint hoặc ngoại lệ dự kiến.

Đừng chỉ assertion context hoặc mapper được inject. Với query cần sort, fixture có ít nhất hai hàng có khả năng phân biệt thứ tự và khóa phá hòa.

Không dùng dữ liệu dùng chung đã được sửa bởi test trước. Rollback thuận tiện nhưng vẫn cần hiểu seed nằm trong transaction nào và có test nào commit hoặc chạy bất đồng bộ không.

## 18. Chẩn đoán những lỗi thường gặp

| Biểu hiện | Điều cần kiểm tra |
|---|---|
| Không tìm thấy `@MybatisTest` | Starter test, scope và bộ phiên bản |
| Context thiếu service bean | Service không thuộc slice mặc định; cân nhắc import hoặc đổi phạm vi |
| Mapper không inject được | Scanning, package và factory |
| Invalid bound statement | XML/resources, namespace, statement ID và đăng ký mapper |
| Test chạy database nhúng ngoài dự định | Cấu hình test database và datasource hiệu lực |
| Thiếu bảng | Migration, schema hoặc datasource chưa đúng |
| TypeHandler/plugin không chạy | Bean/config không được nạp hoặc factory không sử dụng nó |
| Test xanh nhưng production lỗi cú pháp | Test dùng vendor hoặc nhánh SQL khác |
| Không thấy lỗi batch/commit | Transaction test chưa kết thúc hoặc chưa flush đúng mốc |
| Cursor test xanh nhưng runtime đóng sớm | Test giữ session/transaction lâu hơn hợp đồng thật |
| Context lớn dần vì nhiều import | Xem lại mục tiêu và ranh giới test |

Khi khoanh vùng, xác nhận lần lượt database, migration, mapper resources, factory configuration và mốc transaction. Thêm bean ngẫu nhiên thường chỉ làm context phức tạp hơn mà chưa giải thích được nguyên nhân.

## 19. Nguyên tắc áp dụng

Dùng `@MybatisTest` khi cần một phạm vi tích hợp tập trung vào mapper và những thành phần persistence liên quan. Chọn dependency tương thích, xác nhận database thực tế và nạp đúng migration, XML cùng các extension cần thiết.

Tận dụng rollback cho test CRUD nhưng tách các mục tiêu commit, batch, cursor và routing theo vòng đời thật. Một slice hữu ích khi nhỏ và đúng contract; khi cấu hình ứng dụng là phần cần chứng minh, mở rộng phạm vi kiểm thử một cách có chủ đích.