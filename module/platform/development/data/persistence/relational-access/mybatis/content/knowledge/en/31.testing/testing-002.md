# Giới hạn của mock Mapper và cơ sở dữ liệu thay thế

Một unit test dùng mock Mapper có thể xác nhận service phản ứng đúng khi mapper trả 0 hoặc 1. Nó không chạy SQL, không đọc mapper XML và không chứng minh tham số đã được bind đúng.

Một test dùng database thay thế như H2 đi xa hơn: nó có JDBC, truy vấn thật và mapping thật nếu cấu hình đúng. Tuy nhiên, kết quả đó vẫn không tự chứng minh SQL sẽ có cùng hành vi trên PostgreSQL, MySQL, SQL Server hoặc database đích khác.

Với MyBatis, cần xác định mỗi test đang chứng minh điều gì, rồi chọn môi trường tương ứng. Mock, database nhẹ và database cùng loại với production giải quyết những nhóm câu hỏi khác nhau.

## 1. Ba mức độ bằng chứng

| Loại test | Thực sự chạy | Có thể chứng minh tốt | Không tự chứng minh |
|---|---|---|---|
| Service với mock Mapper | Logic Java và hợp đồng đã stub | Điều phối, nhánh nghiệp vụ, phản ứng với kết quả/lỗi | SQL, binding, `resultMap`, driver, transaction thực |
| MyBatis với database thay thế | Mapper và JDBC trên engine thay thế | Liên kết statement, nhiều lỗi mapping, hành vi cơ bản trên engine đó | Toàn bộ dialect, kiểu dữ liệu và đồng thời của engine đích |
| MyBatis với database cùng loại | SQL và driver theo cấu hình kiểm thử gần đích hơn | Cú pháp đích, kiểu dữ liệu, constraint, key, transaction theo kịch bản | Mọi đặc tính vận hành và hiệu năng production |

Không có test nào tự chứng minh mọi thứ chỉ vì nó mang tên “integration test”. Cần xem nó có thật sự nạp XML, dùng mapper thật, dùng driver nào và kết nối tới database nào.

## 2. Mock Mapper dừng trước ranh giới SQL

Giả sử service hủy đơn hàng thông qua mapper:

```java
public class OrderService {
    private final OrderMapper mapper;

    public OrderService(OrderMapper mapper) {
        this.mapper = mapper;
    }

    public void cancel(long tenantId, long orderId) {
        int affectedRows = mapper.cancelIfCreated(tenantId, orderId);
        if (affectedRows != 1) {
            throw new IllegalStateException("Order cannot be cancelled");
        }
    }
}
```

Một test JUnit 5 và Mockito:

```java
import static org.junit.jupiter.api.Assertions.assertDoesNotThrow;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import org.junit.jupiter.api.Test;

class OrderServiceTest {
    private final OrderMapper mapper = mock(OrderMapper.class);
    private final OrderService service = new OrderService(mapper);

    @Test
    void acceptsSuccessfulCancellation() {
        when(mapper.cancelIfCreated(7L, 10L)).thenReturn(1);

        assertDoesNotThrow(() -> service.cancel(7L, 10L));

        verify(mapper).cancelIfCreated(7L, 10L);
    }

    @Test
    void rejectsCancellationWhenNoRowWasUpdated() {
        when(mapper.cancelIfCreated(7L, 10L)).thenReturn(0);

        assertThrows(
            IllegalStateException.class,
            () -> service.cancel(7L, 10L)
        );
    }
}
```

Các test này có ý nghĩa nếu hợp đồng của service là xử lý kết quả cập nhật như trên. Chúng không thừa nhận rằng câu UPDATE thật đã đúng; chúng chỉ giả định mapper trả những kết quả được chỉ định.

Nếu XML bị xóa, namespace sai hoặc SQL cập nhật mọi đơn hàng, hai test này vẫn có thể pass. Mockito không cần mở file XML để trả giá trị đã stub.

Ví dụ giả định executor thực thi ngay để số dòng trả về có ý nghĩa phù hợp. Với BATCH, hợp đồng service và thời điểm có kết quả cập nhật cần được thiết kế khác; mock cũng không tự phát hiện sự thay đổi đó.

## 3. Những lỗi mock không nhìn thấy

### Statement và resource

- Namespace XML không khớp interface.
- ID statement không khớp method.
- XML không được đóng gói vào classpath.
- Mapper được gắn vào sai `SqlSessionFactory`.
- Hai resource khai báo trùng mapped statement.

### Tham số và SQL động

- `@Param("criteria")` nhưng XML dùng property không có prefix phù hợp.
- Null hoặc collection rỗng sinh SQL không hợp lệ.
- `<foreach>` và additional parameters không được xử lý đúng trong một extension.
- Thứ tự mapping khác thứ tự dấu `?`.
- `${...}` nhận dữ liệu không được kiểm soát.

### Kết quả và kiểu

- Alias cột không khớp `resultMap`.
- `TypeHandler` ghi hoặc đọc sai giá trị.
- Primitive không phù hợp với cột nullable.
- Nested mapping ghép sai đối tượng hoặc lặp dữ liệu.
- Generated key không được điền vào property mong đợi.

### Cơ chế thực thi

- Transaction không bao quanh use case thật.
- Local cache hoặc second-level cache làm hành vi khác dự kiến.
- Batch chỉ báo lỗi khi flush.
- Cursor cần session còn mở trong lúc duyệt.
- Plugin không được đăng ký hoặc có thứ tự khác.

Có thể viết nhiều stub để mô phỏng các tình huống đó, nhưng kết quả vẫn chỉ chứng minh phản ứng của Java trước mô phỏng. Nó không thay thế việc kiểm tra cơ chế thật.

## 4. Database thay thế kiểm tra được nhiều hơn, nhưng là hệ thống khác

H2 hoặc một database nhẹ có thể hữu ích cho test nhanh. Nó cung cấp SQL engine và JDBC thật, nên phát hiện được nhiều lỗi mà mock không thấy.

Giới hạn nằm ở việc engine và driver đó không phải engine/driver đích. Chế độ tương thích có thể hỗ trợ một phần cú pháp hoặc hành vi quen thuộc, nhưng không phải bản triển khai đầy đủ mọi đặc tính của database được mô phỏng.

| Khía cạnh | Khác biệt có thể ảnh hưởng MyBatis |
|---|---|
| Dialect | Phân trang, upsert, hàm, cú pháp JOIN/UPDATE, CTE |
| Kiểu dữ liệu | JSON/JSONB, array, UUID, enum, binary, timezone |
| JDBC metadata | Tên/kiểu cột, alias, generated key, kiểu giá trị trả về |
| Null và thứ tự | So sánh, unique với null, thứ tự null, biểu thức sort |
| Identifier | Hoa thường, quoting, schema và search path |
| Số và thời gian | Precision/scale, làm tròn, timestamp, timezone/session settings |
| Constraint | Thời điểm kiểm tra, mã lỗi, thông điệp driver |
| Đồng thời | Lock, isolation, deadlock, timeout, cạnh tranh cập nhật |
| DDL và migration | Cú pháp và ngữ nghĩa giao dịch của thay đổi lược đồ |

Không nên diễn đạt chung rằng một tính năng “không bao giờ được hỗ trợ” ở database thay thế; mức hỗ trợ còn phụ thuộc phiên bản và chế độ. Điều cần xác minh là test có đang dựa vào một khác biệt có ý nghĩa với sản phẩm hay không.

## 5. Hai hướng sai lệch của kết quả kiểm thử

### Test pass nhưng database đích có thể lỗi

Ví dụ:

- Database thay thế chấp nhận một phép chuyển kiểu mà driver đích không xử lý như vậy.
- SQL dùng identifier không quote và tình cờ khớp cách xử lý hoa thường ở test.
- Cách lấy generated key ở test hoạt động, nhưng metadata của driver đích khác.
- Một bài test đồng thời không tạo lock hoặc xung đột giống engine đích.
- Migration được viết lại cho test nên không kiểm tra đúng script triển khai thật.

### Test fail dù SQL đích hợp lệ

Một truy vấn dùng tính năng riêng của database đích có thể bị engine thay thế từ chối. Nếu sửa SQL nghiệp vụ chỉ để test thay thế chạy, có thể làm mất tính năng hoặc tối ưu hợp lệ mà sản phẩm cần.

Khi gặp lỗi, trước hết phân loại: đây là lỗi mapper, lỗi SQL đích hay giới hạn của môi trường test? Không mở rộng một chế độ tương thích rồi mặc định mọi khác biệt còn lại đã biến mất.

## 6. Ví dụ cần kiểm tra SQL thực

Mapper thật:

```java
package com.example.order.persistence.mybatis;

import org.apache.ibatis.annotations.Param;

public interface OrderMapper {
    int cancelIfCreated(
        @Param("tenantId") long tenantId,
        @Param("orderId") long orderId
    );
}
```

XML:

```xml
<mapper namespace="com.example.order.persistence.mybatis.OrderMapper">
  <update id="cancelIfCreated">
    UPDATE shop.orders
    SET status = 'CANCELLED',
        version = version + 1
    WHERE tenant_id = #{tenantId}
      AND id = #{orderId}
      AND status = 'CREATED'
  </update>
</mapper>
```

Để kiểm tra có ý nghĩa, fixture nên tạo hai đơn có cùng ID cục bộ ở hai tenant, với khóa dữ liệu phù hợp:

| tenant_id | id | status | version |
|---|---|---|---|
| 7 | 10 | CREATED | 0 |
| 8 | 10 | CREATED | 0 |

Sau khi hủy đơn `(7, 10)`, cần xác nhận:

- Một hàng được cập nhật.
- Đơn tenant 7 có trạng thái CANCELLED và version 1.
- Đơn tenant 8 không đổi.
- Hủy lại theo cùng điều kiện trả về 0.

Fixture này phát hiện được cả việc thiếu tenant lẫn việc thiếu điều kiện trạng thái. Nếu chỉ tạo một đơn duy nhất rồi kiểm tra mapper trả 1, test yếu hơn đáng kể.

## 7. Mẫu integration test không thay datasource ngoài ý muốn

Ví dụ sau dùng MyBatis Spring Boot test slice, Spring JDBC và JUnit 5. Database kiểm thử là PostgreSQL đã được provision riêng; có thể do container, dịch vụ CI hoặc một cơ chế kiểm thử khác cung cấp.

Điều kiện chuẩn bị:

- Dependency test và Spring Boot/MyBatis integration tương thích.
- Datasource trỏ đến database kiểm thử biệt lập.
- Migration của dự án đã tạo `shop.orders` với các cột của ví dụ và khóa `(tenant_id, id)`.
- XML ở đúng resource location được cấu hình.

```java
package com.example.order.persistence.mybatis;

import static org.junit.jupiter.api.Assertions.assertEquals;

import java.sql.Connection;
import javax.sql.DataSource;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.mybatis.spring.annotation.MapperScan;
import org.mybatis.spring.boot.test.autoconfigure.MybatisTest;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.jdbc.AutoConfigureTestDatabase;
import org.springframework.jdbc.core.JdbcTemplate;

@MybatisTest(properties = {
    "mybatis.mapper-locations=classpath*:mybatis/order/**/*.xml"
})
@AutoConfigureTestDatabase(
    replace = AutoConfigureTestDatabase.Replace.NONE
)
@MapperScan("com.example.order.persistence.mybatis")
class OrderMapperIntegrationTest {
    @Autowired
    private OrderMapper mapper;

    @Autowired
    private JdbcTemplate jdbc;

    @Autowired
    private DataSource dataSource;

    @BeforeEach
    void prepareRows() {
        jdbc.update("DELETE FROM shop.orders");
        jdbc.update(
            "INSERT INTO shop.orders "
                + "(tenant_id, id, status, version) "
                + "VALUES (?, ?, ?, ?)",
            7L, 10L, "CREATED", 0L
        );
        jdbc.update(
            "INSERT INTO shop.orders "
                + "(tenant_id, id, status, version) "
                + "VALUES (?, ?, ?, ?)",
            8L, 10L, "CREATED", 0L
        );
    }

    @Test
    void usesTheExpectedDatabaseEngine() throws Exception {
        try (Connection connection = dataSource.getConnection()) {
            assertEquals(
                "PostgreSQL",
                connection.getMetaData().getDatabaseProductName()
            );
        }
    }

    @Test
    void cancelsOnlyTheCreatedOrderInTheRequestedTenant() {
        assertEquals(1, mapper.cancelIfCreated(7L, 10L));

        assertEquals(
            "CANCELLED",
            jdbc.queryForObject(
                "SELECT status FROM shop.orders "
                    + "WHERE tenant_id = ? AND id = ?",
                String.class,
                7L, 10L
            )
        );
        assertEquals(
            Long.valueOf(1L),
            jdbc.queryForObject(
                "SELECT version FROM shop.orders "
                    + "WHERE tenant_id = ? AND id = ?",
                Long.class,
                7L, 10L
            )
        );
        assertEquals(
            "CREATED",
            jdbc.queryForObject(
                "SELECT status FROM shop.orders "
                    + "WHERE tenant_id = ? AND id = ?",
                String.class,
                8L, 10L
            )
        );
        assertEquals(0, mapper.cancelIfCreated(7L, 10L));
    }
}
```

Đây là fixture tối giản cho bảng của ví dụ. Nếu lược đồ thật có thêm cột bắt buộc hoặc constraint, fixture phải cung cấp dữ liệu hợp lệ tương ứng.

`replace = NONE` thể hiện ý định không để test slice tự thay datasource đã cấu hình bằng database nhúng. Cách cung cấp URL/credential và chạy migration phải được thiết kế rõ trong hạ tầng test; annotation này không tự khởi động PostgreSQL.

Dọn bảng trong ví dụ chỉ dành cho database test biệt lập. Với test chạy song song, mỗi nhóm cần cơ chế cô lập dữ liệu, schema hoặc database phù hợp để không xóa fixture của nhau.

### Test này chứng minh gì?

Nó chạy statement thật qua MyBatis, kiểm tra tenant, trạng thái và version trên engine được xác nhận. Nó chưa chứng minh toàn bộ ranh giới giao dịch của `OrderService`, vì service chưa được gọi trong test này.

Việc dùng JDBC trực tiếp để xác nhận trạng thái giúp quan sát dữ liệu lưu trữ, thay vì chỉ gọi một mapper đọc khác có thể chứa cùng giả định sai hoặc cache chưa phù hợp.

## 8. Container cùng engine giúp giảm khoảng cách, không tạo production thu nhỏ

Một container PostgreSQL hoặc MySQL với phiên bản được chọn rõ thường gần hành vi đích hơn database khác loại. Nó có thể chạy migration và driver tương ứng, đồng thời cho phép môi trường CI tái tạo.

Tuy nhiên, vẫn cần xác định:

- Phiên bản engine và driver JDBC.
- Extension cần thiết.
- Charset, collation, timezone và thiết lập session liên quan.
- Quyền tài khoản runtime.
- Schema, migration và index.
- Cách cấu hình pool và transaction manager.

Một container ít dữ liệu trên máy test không tái hiện tự động network latency, tài nguyên, replica lag, dữ liệu lệch phân bố hoặc contention production.

Không dùng một tag ảnh luôn trôi theo phiên bản mới mà không có quy trình nâng cấp nếu mục tiêu là tái tạo lỗi. Cũng không coi một bản engine cũ hơn production là tương đương khi dự án dùng tính năng mới.

## 9. Transaction là nơi test rất dễ tạo cảm giác đúng

Một test tích hợp thường được framework bao quanh bằng transaction và rollback sau test. Điều này hữu ích cho cô lập dữ liệu, nhưng có thể che một lỗi kiến trúc:

```text
Service thực tế không có ranh giới transaction đúng.
Test đã tự mở transaction bên ngoài.
Các thao tác trong test vẫn rollback cùng nhau.
Test pass nhưng production có thể commit từng phần.
```

Để chứng minh transaction của use case, cần gọi thành phần được quản lý thật qua đường kích hoạt transaction và quan sát dữ liệu ở các ranh giới phù hợp. Có thể cần không bọc test bằng một transaction ngoài đang che hành vi service.

Một số kịch bản cần thiết kế riêng:

- Ghi bước 1 thành công, bước 2 lỗi, kiểm tra dữ liệu được rollback theo hợp đồng.
- Sự kiện hoặc công việc chỉ diễn ra sau commit.
- Hai transaction cạnh tranh trên cùng đối tượng.
- Deadlock/timeout hoặc optimistic locking.
- Batch lỗi tại flush/commit.

Dùng hai mock hoặc hai method gọi tuần tự không tạo ra hai transaction cạnh tranh thật. Cần connection, lịch thực thi và điều kiện đồng bộ phù hợp nếu test nhằm chứng minh hành vi đồng thời.

## 10. Cache, cursor và plugin cũng cần đường chạy thật

### Cache

Mock trả một object cố định không mô phỏng đầy đủ local cache hoặc second-level cache. Test cache cần kiểm soát session, transaction, cập nhật dữ liệu và namespace có liên quan.

Hai lời gọi trong cùng session và hai lời gọi qua hai session khác nhau không phải cùng một kịch bản. Không kết luận cache đã được kiểm tra chỉ vì method được gọi hai lần.

### Cursor

Một mock trả list không chứng minh cursor có thể được duyệt sau khi method kết thúc. Kiểm tra streaming cần xét thời điểm dữ liệu được đọc, ai giữ session và ai đóng tài nguyên.

### Plugin

Cấu hình test phải thật sự gắn interceptor vào factory đang dùng. Một interceptor có unit test riêng vẫn có thể không được đăng ký trong application context thật.

SQL cuối cùng, binding và cache key có thể bị thay đổi bởi sự kết hợp các plugin. Database cùng engine vẫn chưa đủ nếu test bỏ qua chính chuỗi plugin production dựa vào.

## 11. Chọn chiến lược theo rủi ro và phạm vi

| Phần cần xác minh | Cách bắt đầu phù hợp |
|---|---|
| Service xử lý mapper trả 0, 1 hoặc lỗi | Unit test với mock hoặc fake phù hợp |
| Nhánh SQL động, tham số, resultMap | Test MyBatis thật; ưu tiên engine đích khi có khác biệt liên quan |
| Query dùng JSON, array, upsert hoặc cú pháp riêng | Integration test trên engine đích |
| Migration và dữ liệu lịch sử | Chạy migration trên database tương ứng, kiểm tra đường nâng cấp |
| Commit/rollback use case | Test tích hợp ranh giới transaction thật |
| Lock và cạnh tranh | Nhiều transaction trên engine đích |
| Hiệu năng query | Dữ liệu và thiết lập đủ đại diện, phân tích kế hoạch thực thi phù hợp |

Có thể giữ H2 cho một tập test nhanh nếu các giới hạn được chấp nhận và có test bù cho vùng rủi ro. Không cần cấm database thay thế trong mọi trường hợp.

Ngược lại, khi một query phụ thuộc sâu vào database cụ thể, dùng thẳng engine đó cho integration test có thể đơn giản hơn việc duy trì hai bộ SQL và nhiều cấu hình tương thích.

## 12. Tránh tạo một sản phẩm khác chỉ để test

Các dấu hiệu cần xem lại:

- Test có schema viết tay khác migration thật.
- Test dùng một mapper XML khác với runtime mà không có lý do rõ.
- `TypeHandler` đặc thù bị thay bằng mock nên không kiểm tra được chuyển đổi.
- Constraint hoặc index bị bỏ để fixture dễ insert.
- Engine thay thế dùng kiểu VARCHAR cho dữ liệu production lưu JSON/UUID mà hành vi của kiểu là điều cần kiểm tra.
- Mọi lỗi driver được giả lập bằng một exception Java chung, dù service cần phân loại lỗi cụ thể.

Mỗi sự thay thế làm test dễ chạy hơn nhưng cũng làm hẹp điều nó chứng minh. Hãy giữ sự thay thế khi nó phục vụ mục tiêu unit test, và dùng đường tích hợp thật khi cần bằng chứng về database.

Cũng tránh viết test quá phụ thuộc khoảng trắng hoặc toàn bộ chuỗi SQL nếu mục tiêu là kết quả nghiệp vụ. Những khác biệt định dạng không đáng kể có thể làm test dễ vỡ mà không tăng khả năng phát hiện sai dữ liệu.

## 13. Đọc kết quả test theo đúng phạm vi

Một báo cáo hữu ích có thể phân biệt:

```text
Unit test service:
    Đã kiểm tra các nhánh phản ứng với kết quả mapper.

Mapper integration test PostgreSQL:
    Đã kiểm tra SQL, binding và dữ liệu cập nhật ở các kịch bản đã chọn.

Transaction test:
    Đã kiểm tra rollback use case khi bước ghi sau thất bại.
```

Không gọi toàn bộ những bằng chứng đó là “đã test database” nếu thực tế chỉ có một mock.

Mock Mapper có giá trị để cô lập logic Java. Database thay thế có giá trị cho các kiểm tra phù hợp với ngữ nghĩa của nó. Database cùng loại giúp chứng minh các đặc tính mà MyBatis, driver và engine đích cùng quyết định. Chọn đúng ranh giới kiểm thử giúp mỗi kết quả pass có ý nghĩa cụ thể và giúp tìm ra những lỗi còn nằm ngoài phạm vi đã được kiểm chứng.