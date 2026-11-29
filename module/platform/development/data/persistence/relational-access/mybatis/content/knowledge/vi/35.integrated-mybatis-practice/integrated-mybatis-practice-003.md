# Xây bộ lọc động có phân trang và kiểm soát thứ tự sắp xếp

Bài thực hành này xây một chức năng tìm đơn hàng bằng MyBatis: lọc tùy chọn theo trạng thái, tên khách hàng, khoảng tiền và khoảng thời gian; phân trang tại database; cho phép sắp xếp trên một tập cột được kiểm soát.

Mục tiêu không chỉ là tạo được SQL động. Mapper phải giữ đúng phạm vi tenant, truy vấn đếm phải dùng cùng bộ lọc với truy vấn dữ liệu, các trang phải có thứ tự xác định và dữ liệu người dùng không được trở thành một đoạn SQL tùy ý.

Bài thuộc chương **Thực hành tổng hợp** của **MYBATIS**. Ví dụ dùng Java 17, MyBatis tích hợp Spring Boot và PostgreSQL. Các phần dùng `ILIKE`, `LIMIT`, `OFFSET` mang dialect PostgreSQL; khi đổi database, cần điều chỉnh SQL và kiểm thử với driver tương ứng.

## 1. Hợp đồng của chức năng

API tìm kiếm nhận:

| Trường | Ý nghĩa |
|---|---|
| `status` | Trạng thái tùy chọn: `NEW`, `PAID`, `CANCELLED` |
| `keyword` | Tìm chuỗi con trong tên khách hàng, không coi `%` và `_` của người dùng là wildcard |
| `minTotal`, `maxTotal` | Khoảng tiền đóng ở hai đầu, nếu được cung cấp |
| `createdFrom`, `createdTo` | Khoảng thời gian nửa mở: từ thời điểm bắt đầu, trước thời điểm kết thúc |
| `page` | Số trang bắt đầu từ 0 |
| `size` | Từ 1 đến 100 |
| `sortBy` | Chỉ chấp nhận `createdAt` hoặc `totalAmount` |
| `direction` | Chỉ chấp nhận `asc` hoặc `desc`, không phân biệt hoa thường |

Tenant được lấy từ ngữ cảnh mà ứng dụng đã xác thực, không lấy như một bộ lọc tùy chọn có thể bỏ qua.

Kết quả gồm danh sách, tổng số bản ghi phù hợp, số trang và kích thước trang. Ví dụ dùng một loại tiền thống nhất cho bảng mẫu, nên điều kiện khoảng tiền không trộn nhiều loại tiền.

Các quy tắc bổ sung:

- Chuỗi bộ lọc rỗng sau khi trim được coi là không cung cấp.
- Giá trị bộ lọc không hợp lệ bị từ chối, không bị âm thầm bỏ đi.
- Mặc định sắp theo `createdAt desc`.
- Luôn có `id` làm khóa sắp xếp phụ.
- Giới hạn offset trong ví dụ là 100.000; đây là chính sách minh họa có thể thay theo sản phẩm.

## 2. Tạo schema mẫu

```sql
CREATE TABLE sales_order (
    id BIGINT PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    customer_name VARCHAR(200) NOT NULL,
    status VARCHAR(20) NOT NULL
        CHECK (status IN ('NEW', 'PAID', 'CANCELLED')),
    total_amount NUMERIC(18, 2) NOT NULL
        CHECK (total_amount >= 0),
    created_at TIMESTAMP NOT NULL
);

CREATE INDEX ix_order_tenant_created_id
    ON sales_order (tenant_id, created_at DESC, id DESC);
```

Ứng dụng cần thống nhất quy ước thời gian trước khi tạo input. Trong ví dụ, `LocalDateTime` và cột `TIMESTAMP` được sử dụng theo cùng một quy ước; không có chuyển đổi múi giờ ngầm được kỳ vọng từ bộ lọc.

Index trên là một điểm bắt đầu cho truy vấn theo tenant và thời gian. Nó không bảo đảm mọi cách lọc và sắp xếp đều có cùng hiệu năng, đặc biệt khi sắp theo tổng tiền hoặc tìm chuỗi con.

## 3. Tách input bên ngoài khỏi tham số mapper

Input chỉ biểu diễn dữ liệu từ API:

```java
package example.order;

import java.math.BigDecimal;
import java.time.LocalDateTime;

public record OrderSearchInput(
        String status,
        String keyword,
        BigDecimal minTotal,
        BigDecimal maxTotal,
        LocalDateTime createdFrom,
        LocalDateTime createdTo,
        int page,
        int size,
        String sortBy,
        String direction) {
}
```

Đầu vào này không được đưa nguyên vẹn vào một `${sortBy}` trong XML. Service sẽ kiểm tra, chuẩn hóa và chuyển nó thành một đối tượng tham số có các lựa chọn đã được xác định.

### Đối tượng criteria dành cho mapper

Dùng JavaBean getter để XML đọc các thuộc tính rõ ràng:

```java
package example.order;

import java.math.BigDecimal;
import java.time.LocalDateTime;

public final class OrderSearchCriteria {

    public enum SortField {
        CREATED_AT,
        TOTAL_AMOUNT
    }

    private final long tenantId;
    private final String status;
    private final String customerPattern;
    private final BigDecimal minTotal;
    private final BigDecimal maxTotal;
    private final LocalDateTime createdFrom;
    private final LocalDateTime createdTo;
    private final SortField sortField;
    private final boolean ascending;
    private final int limit;
    private final long offset;

    public OrderSearchCriteria(
            long tenantId,
            String status,
            String customerPattern,
            BigDecimal minTotal,
            BigDecimal maxTotal,
            LocalDateTime createdFrom,
            LocalDateTime createdTo,
            SortField sortField,
            boolean ascending,
            int limit,
            long offset) {
        this.tenantId = tenantId;
        this.status = status;
        this.customerPattern = customerPattern;
        this.minTotal = minTotal;
        this.maxTotal = maxTotal;
        this.createdFrom = createdFrom;
        this.createdTo = createdTo;
        this.sortField = sortField;
        this.ascending = ascending;
        this.limit = limit;
        this.offset = offset;
    }

    public long getTenantId() { return tenantId; }
    public String getStatus() { return status; }
    public String getCustomerPattern() { return customerPattern; }
    public BigDecimal getMinTotal() { return minTotal; }
    public BigDecimal getMaxTotal() { return maxTotal; }
    public LocalDateTime getCreatedFrom() { return createdFrom; }
    public LocalDateTime getCreatedTo() { return createdTo; }
    public boolean isAscending() { return ascending; }
    public int getLimit() { return limit; }
    public long getOffset() { return offset; }

    public boolean isSortByTotal() {
        return sortField == SortField.TOTAL_AMOUNT;
    }
}
```

XML không cần nhận tên cột tùy ý. Nó chỉ đọc `sortByTotal` và `ascending` để chọn giữa các đoạn SQL hằng đã viết sẵn.

Các lời gọi mapper trong ứng dụng phải đi qua bước tạo criteria hợp lệ của service. Nếu có nhiều đường gọi, đặt bước chuẩn hóa vào một thành phần dùng chung thay vì để mỗi nơi tự diễn giải input.

## 4. Tạo kiểu kết quả và mapper

DTO kết quả có các thuộc tính đúng với projection:

```java
package example.order;

import java.math.BigDecimal;
import java.time.LocalDateTime;

public class OrderRow {
    private Long id;
    private String customerName;
    private String status;
    private BigDecimal totalAmount;
    private LocalDateTime createdAt;

    public Long getId() { return id; }
    public void setId(Long id) { this.id = id; }

    public String getCustomerName() { return customerName; }
    public void setCustomerName(String customerName) {
        this.customerName = customerName;
    }

    public String getStatus() { return status; }
    public void setStatus(String status) { this.status = status; }

    public BigDecimal getTotalAmount() { return totalAmount; }
    public void setTotalAmount(BigDecimal totalAmount) {
        this.totalAmount = totalAmount;
    }

    public LocalDateTime getCreatedAt() { return createdAt; }
    public void setCreatedAt(LocalDateTime createdAt) {
        this.createdAt = createdAt;
    }
}
```

Kết quả phân trang:

```java
package example.order;

import java.util.List;

public record OrderPage(
        List<OrderRow> items,
        long total,
        int page,
        int size) {

    public OrderPage {
        items = List.copyOf(items);
    }
}
```

Mapper dùng cùng tên tham số `q` cho cả hai statement:

```java
package example.order;

import java.util.List;
import org.apache.ibatis.annotations.Mapper;
import org.apache.ibatis.annotations.Param;

@Mapper
public interface OrderSearchMapper {
    long count(@Param("q") OrderSearchCriteria criteria);

    List<OrderRow> findPage(
            @Param("q") OrderSearchCriteria criteria);
}
```

Vì có `@Param("q")`, mọi đường dẫn trong XML bắt đầu từ `q`, chẳng hạn `q.status`, không phải trực tiếp `status`.

## 5. Viết mapper XML với điều kiện dùng chung

Lưu XML theo cấu trúc tài nguyên của dự án, chẳng hạn `src/main/resources/mappers/OrderSearchMapper.xml`:

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
    PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
    "https://mybatis.org/dtd/mybatis-3-mapper.dtd">

<mapper namespace="example.order.OrderSearchMapper">

    <resultMap id="orderRowMap"
               type="example.order.OrderRow"
               autoMapping="false">
        <id property="id" column="id"/>
        <result property="customerName" column="customer_name"/>
        <result property="status" column="status"/>
        <result property="totalAmount" column="total_amount"/>
        <result property="createdAt" column="created_at"/>
    </resultMap>

    <sql id="searchWhere">
        WHERE o.tenant_id = #{q.tenantId,jdbcType=BIGINT}

        <if test="q.status != null">
            AND o.status = #{q.status,jdbcType=VARCHAR}
        </if>

        <if test="q.customerPattern != null">
            AND o.customer_name ILIKE
                #{q.customerPattern,jdbcType=VARCHAR} ESCAPE '!'
        </if>

        <if test="q.minTotal != null">
            AND o.total_amount &gt;=
                #{q.minTotal,jdbcType=DECIMAL}
        </if>

        <if test="q.maxTotal != null">
            AND o.total_amount &lt;=
                #{q.maxTotal,jdbcType=DECIMAL}
        </if>

        <if test="q.createdFrom != null">
            AND o.created_at &gt;=
                #{q.createdFrom,jdbcType=TIMESTAMP}
        </if>

        <if test="q.createdTo != null">
            AND o.created_at &lt;
                #{q.createdTo,jdbcType=TIMESTAMP}
        </if>
    </sql>

    <select id="count" resultType="long" useCache="false">
        SELECT COUNT(*)
        FROM sales_order o
        <include refid="searchWhere"/>
    </select>

    <select id="findPage"
            resultMap="orderRowMap"
            useCache="false">
        SELECT o.id,
               o.customer_name,
               o.status,
               o.total_amount,
               o.created_at
        FROM sales_order o
        <include refid="searchWhere"/>

        ORDER BY
        <choose>
            <when test="q.sortByTotal">o.total_amount</when>
            <otherwise>o.created_at</otherwise>
        </choose>
        <choose>
            <when test="q.ascending">ASC</when>
            <otherwise>DESC</otherwise>
        </choose>,
        o.id
        <choose>
            <when test="q.ascending">ASC</when>
            <otherwise>DESC</otherwise>
        </choose>

        LIMIT #{q.limit,jdbcType=INTEGER}
        OFFSET #{q.offset,jdbcType=BIGINT}
    </select>

</mapper>
```

Cấu hình nạp tài nguyên nếu dự án dùng đường dẫn trên:

```yaml
mybatis:
  mapper-locations: classpath:/mappers/*.xml
```

Ứng dụng Spring Boot cần quét được package có mapper và service. Annotation `@Mapper` ở ví dụ phù hợp với cơ chế đăng ký mapper của starter; nếu dự án dùng `@MapperScan`, giữ cấu hình quét nhất quán và tránh đăng ký trùng.

### Những điểm thiết kế đáng chú ý

- Điều kiện tenant luôn có mặt, không nằm trong `if`.
- `count` và `findPage` dùng đúng cùng fragment `searchWhere` và cùng alias `o`.
- Truy vấn đếm không mang theo `ORDER BY`, `LIMIT` hay `OFFSET`.
- Projection chỉ chọn các cột của DTO danh sách.
- `&lt;` và `&gt;=` là cách biểu diễn toán tử trong XML.
- Cột sắp xếp và hướng sắp xếp đều là SQL hằng trong `choose`.
- Không có `${...}` chứa dữ liệu người dùng.
- `useCache=false` tránh sử dụng L2 cho hai statement của ví dụ; nó không tự tắt local cache của session.

## 6. Chuẩn hóa và kiểm tra input tại service

```java
package example.order;

import java.math.BigDecimal;
import java.util.Collections;
import java.util.List;
import java.util.Locale;
import java.util.Objects;
import java.util.Set;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Isolation;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderSearchService {

    private static final Set<String> STATUSES =
            Set.of("NEW", "PAID", "CANCELLED");
    private static final int MAX_SIZE = 100;
    private static final long MAX_OFFSET = 100_000L;

    private final OrderSearchMapper mapper;

    public OrderSearchService(OrderSearchMapper mapper) {
        this.mapper = mapper;
    }

    @Transactional(
        readOnly = true,
        isolation = Isolation.REPEATABLE_READ
    )
    public OrderPage search(
            long authorizedTenantId,
            OrderSearchInput input) {
        Objects.requireNonNull(input, "input is required");

        if (authorizedTenantId <= 0) {
            throw new IllegalArgumentException("Invalid tenant");
        }
        if (input.page() < 0) {
            throw new IllegalArgumentException("page must be non-negative");
        }
        if (input.size() < 1 || input.size() > MAX_SIZE) {
            throw new IllegalArgumentException("size must be from 1 to 100");
        }

        long offset = (long) input.page() * input.size();
        if (offset > MAX_OFFSET) {
            throw new IllegalArgumentException("Requested page is too deep");
        }

        String status = optionalText(input.status());
        if (status != null) {
            status = status.toUpperCase(Locale.ROOT);
            if (!STATUSES.contains(status)) {
                throw new IllegalArgumentException("Unsupported status");
            }
        }

        String keyword = optionalText(input.keyword());
        if (keyword != null && keyword.length() > 100) {
            throw new IllegalArgumentException("keyword is too long");
        }
        String pattern = keyword == null
                ? null
                : "%" + escapeLike(keyword) + "%";

        validateAmountRange(input.minTotal(), input.maxTotal());
        if (input.createdFrom() != null && input.createdTo() != null
                && !input.createdFrom().isBefore(input.createdTo())) {
            throw new IllegalArgumentException(
                    "createdFrom must be before createdTo");
        }

        String sortBy = optionalText(input.sortBy());
        OrderSearchCriteria.SortField sortField = switch (
                sortBy == null ? "createdAt" : sortBy) {
            case "createdAt" ->
                    OrderSearchCriteria.SortField.CREATED_AT;
            case "totalAmount" ->
                    OrderSearchCriteria.SortField.TOTAL_AMOUNT;
            default -> throw new IllegalArgumentException(
                    "Unsupported sort field");
        };

        String direction = optionalText(input.direction());
        boolean ascending = switch (direction == null
                ? "DESC"
                : direction.toUpperCase(Locale.ROOT)) {
            case "ASC" -> true;
            case "DESC" -> false;
            default -> throw new IllegalArgumentException(
                    "Unsupported sort direction");
        };

        OrderSearchCriteria criteria = new OrderSearchCriteria(
                authorizedTenantId,
                status,
                pattern,
                input.minTotal(),
                input.maxTotal(),
                input.createdFrom(),
                input.createdTo(),
                sortField,
                ascending,
                input.size(),
                offset);

        long total = mapper.count(criteria);
        List<OrderRow> items = total == 0 || offset >= total
                ? Collections.emptyList()
                : mapper.findPage(criteria);

        return new OrderPage(items, total, input.page(), input.size());
    }

    private static String optionalText(String value) {
        if (value == null) {
            return null;
        }
        String trimmed = value.trim();
        return trimmed.isEmpty() ? null : trimmed;
    }

    private static String escapeLike(String value) {
        return value.replace("!", "!!")
                .replace("%", "!%")
                .replace("_", "!_");
    }

    private static void validateAmountRange(
            BigDecimal min,
            BigDecimal max) {
        if ((min != null && min.signum() < 0)
                || (max != null && max.signum() < 0)) {
            throw new IllegalArgumentException("Amounts must be non-negative");
        }
        if (min != null && max != null && min.compareTo(max) > 0) {
            throw new IllegalArgumentException("minTotal must not exceed maxTotal");
        }
    }
}
```

Phép nhân được chuyển sang `long` trước khi tính offset, tránh tràn `int` trong `page * size`. Với kiểu input `int` và size đã giới hạn như ví dụ, phép nhân này nằm trong miền `long`.

Giới hạn offset không làm các trang sâu tự nhiên nhanh hơn; nó là một chính sách không cho đường đọc này vượt quá phạm vi đã chọn. Nếu sản phẩm cần duyệt sâu, cân nhắc keyset pagination thay vì chỉ tăng giới hạn.

### Tại sao escape LIKE khi đã dùng #{}?

`#{...}` giữ giá trị người dùng trong tham số JDBC, không đưa nó thành cấu trúc SQL. Tuy nhiên, `%` và `_` vẫn có ý nghĩa wildcard của `LIKE` hoặc `ILIKE` bên trong giá trị.

Với hợp đồng tìm chuỗi con nguyên văn, input `A_100%` cần được chuyển thành pattern có escape phù hợp. Hàm trên tạo:

```text
%A!_100!%%
```

Hai dấu `%` ngoài cùng do ứng dụng thêm để tìm chuỗi con; các ký tự `%` và `_` của người dùng đã được escape bằng `!`. Ký tự `!` tự nó cũng được escape trước.

Nếu sản phẩm chủ đích cho phép wildcard, đó là một hợp đồng khác và không cần giả vờ tìm nguyên văn. Cả hai trường hợp vẫn cần bind giá trị qua `#{...}`.

## 7. Vì sao không bind tên cột bằng #{}?

SQL sau không chọn cột sắp xếp theo tên người dùng mong muốn:

```xml
ORDER BY #{sortBy}
```

Placeholder JDBC đại diện cho một giá trị, không phải tên định danh hoặc từ khóa SQL. Thay bằng `${sortBy}` với input trực tiếp lại cho phép dữ liệu điều khiển cấu trúc câu lệnh.

Bài thực hành giải quyết bằng hai lớp kiểm soát:

1. Service chỉ nhận hai tên sắp xếp công khai và hai hướng hợp lệ.
2. XML chỉ phát các tên cột và từ khóa đã viết sẵn.

Ví dụ `sortBy="totalAmount DESC"` bị từ chối vì không phải tên công khai hợp lệ. Người dùng không được gửi một biểu thức SQL ghép cả cột và hướng.

Khóa phụ `id` dùng cùng hướng với cột chính. Vì `id` duy nhất và các cột sắp xếp ở schema mẫu không null, thứ tự là xác định khi các giá trị chính trùng nhau.

## 8. Count và data có thể lệch nhau khi có cập nhật đồng thời

Dùng chung fragment bảo đảm hai câu lệnh có cùng logic lọc. Nó chưa tự bảo đảm hai câu nhìn cùng một phiên bản dữ liệu.

Ví dụ dưới mức cô lập cho phép mỗi statement thấy một snapshot mới:

```text
COUNT thấy 20 dòng.
Một transaction khác thêm hoặc xóa dòng rồi commit.
SELECT trang nhìn thấy tập dữ liệu khác.
```

Service mẫu yêu cầu `REPEATABLE_READ` để hai truy vấn đọc cùng snapshot trong PostgreSQL khi ranh giới transaction thực sự được tạo như mong muốn.

Cần kiểm tra các điều kiện tích hợp:

- Phương thức được gọi qua proxy transactional của Spring.
- Mapper dùng đúng datasource và transaction manager.
- Không vô tình tham gia một transaction bên ngoài có mức cô lập yếu hơn mà vẫn kỳ vọng annotation bên trong tự nâng mức cô lập.
- Cache cấp hai không trả kết quả từ một ngữ cảnh khác với snapshot đang kiểm tra.

Nếu sản phẩm chấp nhận total và items có thể chênh nhẹ do cập nhật đồng thời, có thể chọn một chính sách khác và mô tả rõ. Nếu chỉ cần biết có trang tiếp theo, truy vấn `size + 1` dòng và trả `hasNext` có thể tránh truy vấn count, nhưng đó là một API khác.

Không giữ transaction đọc mở xuyên nhiều lần người dùng chuyển trang để cố tạo một snapshot dài. Bài mẫu chỉ bảo đảm ngữ cảnh của hai statement trong một lời gọi service khi các điều kiện transaction đã nêu được đáp ứng.

## 9. Chuẩn bị fixture có thể phát hiện lỗi

Dữ liệu kiểm thử:

```sql
INSERT INTO sales_order
    (id, tenant_id, customer_name, status, total_amount, created_at)
VALUES
    (101, 7, 'Alice', 'PAID', 100.00, '2026-01-01 10:00:00'),
    (102, 7, 'Bob', 'PAID', 200.00, '2026-01-01 10:00:00'),
    (103, 7, 'A_100%', 'PAID', 300.00, '2026-01-01 11:00:00'),
    (104, 7, 'Charlie', 'NEW', 400.00, '2026-01-01 12:00:00'),
    (201, 8, 'Alice', 'PAID', 999.00, '2026-01-01 13:00:00');
```

Fixture này có:

- Dữ liệu ngoài tenant đang tìm.
- Trạng thái không phù hợp.
- Hai dòng cùng thời điểm để kiểm tra khóa sắp xếp phụ.
- Nhiều dòng hơn một trang size 2.
- Tên chứa ký tự wildcard để kiểm tra tìm nguyên văn.

Với tenant 7, trạng thái PAID, sắp mặc định và size 2:

```text
Trang 0: 103, 102. Total: 3.
Trang 1: 101.      Total: 3.
```

Tìm keyword `_` chỉ khớp ID 103 theo hợp đồng của bài, không khớp mọi tên có ít nhất một ký tự.

## 10. Viết kiểm thử tích hợp qua mapper thật

Lưu DDL và fixture phía trên thành tài nguyên kiểm thử của dự án, chẳng hạn `schema-order-search.sql` và `data-order-search.sql`. Ví dụ sau giả định một datasource PostgreSQL dành riêng cho kiểm thử đã được cấu hình.

```java
package example.order;

import java.util.List;

import org.junit.jupiter.api.Test;
import org.mybatis.spring.boot.test.autoconfigure.MybatisTest;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.jdbc.AutoConfigureTestDatabase;
import org.springframework.context.annotation.Import;
import org.springframework.test.context.jdbc.Sql;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

@MybatisTest
@AutoConfigureTestDatabase(
    replace = AutoConfigureTestDatabase.Replace.NONE
)
@Import(OrderSearchService.class)
@Sql(scripts = {
    "/schema-order-search.sql",
    "/data-order-search.sql"
})
class OrderSearchIntegrationTest {

    @Autowired
    private OrderSearchService service;

    @Test
    void filtersPagesAndControlsSorting() {
        OrderPage first = service.search(
                7L, input(0, null, null, null));
        assertEquals(3L, first.total());
        assertEquals(List.of(103L, 102L), ids(first));

        OrderPage second = service.search(
                7L, input(1, null, null, null));
        assertEquals(3L, second.total());
        assertEquals(List.of(101L), ids(second));

        OrderPage byAmount = service.search(
                7L, input(0, null, "totalAmount", "asc"));
        assertEquals(List.of(101L, 102L), ids(byAmount));

        OrderPage literalWildcard = service.search(
                7L, input(0, "_", null, null));
        assertEquals(1L, literalWildcard.total());
        assertEquals(List.of(103L), ids(literalWildcard));

        assertThrows(
                IllegalArgumentException.class,
                () -> service.search(
                        7L,
                        input(0, null, "totalAmount DESC", "desc")));
    }

    private static OrderSearchInput input(
            int page,
            String keyword,
            String sortBy,
            String direction) {
        return new OrderSearchInput(
                "PAID", keyword,
                null, null,
                null, null,
                page, 2,
                sortBy, direction);
    }

    private static List<Long> ids(OrderPage page) {
        return page.items().stream()
                .map(OrderRow::getId)
                .toList();
    }
}
```

Ví dụ có một phương thức test dùng schema sạch. Khi mở rộng thành nhiều test hoặc dùng migration chung, quản lý việc tạo và dọn schema theo cơ chế kiểm thử của dự án, tránh tạo lại bảng cùng tên một cách không kiểm soát.

Test slice thường đã mở transaction cho test. Với fixture tĩnh ở trên, điều đó không ảnh hưởng các assertion kết quả. Để kiểm thử riêng tính nhất quán count/data khi có writer đồng thời, cần thiết kế transaction của test và các luồng riêng, không mặc định annotation service sẽ thay đổi isolation của transaction test đang tồn tại.

Mock mapper không thể kiểm tra fragment XML, escape LIKE, thứ tự SQL hoặc giới hạn tại database. Kiểm thử này phải đi qua mapper thật và dialect phù hợp.

### Các trường hợp cần bổ sung

| Nhóm | Trường hợp |
|---|---|
| Validation | Page âm, size 0, size vượt giới hạn, offset quá sâu |
| Khoảng tiền | Hai đầu bằng nhau, chỉ một đầu, min lớn hơn max, số âm |
| Thời gian | Chỉ from, chỉ to, hai đầu hợp lệ, dòng đúng tại to phải bị loại |
| Chuỗi | Null, rỗng, khoảng trắng, ký tự `!`, `%`, `_`, Unicode |
| Sắp xếp | Cả hai cột và hai hướng, giá trị chính trùng nhau |
| Dữ liệu | Không có kết quả, trang vượt total, tenant khác |
| Tích hợp | XML được đóng gói đúng, mapper gắn đúng factory |
| Đồng thời | Count và data theo đúng chính sách snapshot đã chọn |

## 11. Kiểm tra hiệu năng của các tổ hợp lọc

Một bộ lọc đúng chưa chắc mọi tổ hợp đều nhanh như nhau.

Cần xem execution plan cho các đường thường dùng:

- Tenant, sắp theo thời gian, trang đầu.
- Tenant và status.
- Khoảng thời gian chọn lọc.
- Khoảng tổng tiền, sắp theo tổng tiền.
- Tìm chuỗi con bằng `ILIKE '%...%'`.
- Offset gần giới hạn cho phép.

Index B-tree thông thường không nên được kỳ vọng xử lý mọi tìm kiếm chuỗi con có wildcard đầu một cách hiệu quả. Nếu đây là đường dùng nhiều, cần một chiến lược tìm kiếm và index phù hợp với PostgreSQL và workload.

Không tạo index cho mọi tổ hợp bộ lọc theo cảm tính. Đo độ chọn lọc, tần suất, số hàng xử lý và chi phí ghi trước khi thêm.

Truy vấn count có thể trở thành phần đắt hơn truy vấn trang, vì nó phải xác định tổng số phù hợp thay vì dừng sau một trang. Nếu total không thật sự cần, xem lại hợp đồng API thay vì tối ưu phần Java trong khi vẫn chạy count lớn mỗi lần.

## 12. Mở rộng sang keyset pagination khi cần

OFFSET trong bài dễ sử dụng cho số trang, nhưng database có thể phải đi qua nhiều dòng ở trang sâu. Nếu giao diện chủ yếu đi tiếp, một cursor dựa trên cột sắp xếp và `id` có thể phù hợp hơn.

Với `created_at DESC, id DESC`, điều kiện trang tiếp có dạng:

```sql
AND (
    created_at < ?
    OR (created_at = ? AND id < ?)
)
ORDER BY created_at DESC, id DESC
LIMIT ?;
```

Nếu cho phép sắp theo tổng tiền, cursor cũng phải chứa giá trị tổng tiền và ID tương ứng. Không dùng một cursor chỉ có thời gian cho mọi chế độ sắp xếp.

Khi đổi filter hoặc sort, cursor cũ cần bị từ chối hoặc được kiểm tra theo hợp đồng mới. Đây là lý do thông tin về bộ lọc và lựa chọn sắp xếp là một phần của thiết kế phân trang, không chỉ là vài tham số SQL bổ sung.

## 13. Những lỗi cần tránh khi hoàn thiện bài

| Lỗi | Hệ quả | Cách giữ đúng hợp đồng |
|---|---|---|
| Tenant là một `if` tùy chọn | Có thể mở rộng phạm vi đọc | Luôn có điều kiện tenant từ ngữ cảnh đã xác định |
| `${sortBy}` nhận input thẳng | Input trở thành cấu trúc SQL | Allowlist ở service và SQL hằng trong `choose` |
| `ORDER BY #{sortBy}` | Bind giá trị thay vì chọn tên cột | Chọn định danh bằng cấu trúc SQL được kiểm soát |
| Count viết bộ lọc riêng | Total và items khác điều kiện | Dùng fragment chung và kiểm thử cả hai |
| Chỉ sort theo cột không duy nhất | Thứ tự ranh giới trang không xác định | Thêm `id` làm khóa phụ |
| Lọc và cắt trang sau `selectList` lớn | Tải dữ liệu thừa | Đưa điều kiện và giới hạn vào SQL |
| Không escape wildcard dù yêu cầu nguyên văn | Keyword có `%` hoặc `_` mang nghĩa khác | Escape theo ký tự đã chọn và khai báo `ESCAPE` |
| Tính offset bằng `int` trước | Có thể tràn số | Chuyển kiểu trước phép nhân và giới hạn phạm vi |
| Cho rằng shared fragment bảo đảm cùng snapshot | Có thể lệch total khi có writer | Xác định chính sách transaction và cache |
| Chỉ kiểm thử trang đầu với ít dữ liệu | Bỏ sót lỗi tie, trang sau và tenant | Fixture có dữ liệu phân biệt các trường hợp |

Sau bài thực hành, kết quả cần đạt là một đường tìm kiếm có input được kiểm tra, SQL động tường minh, projection gọn, count và data cùng điều kiện, thứ tự xác định và kiểm thử qua MyBatis thật. Khi mở rộng bộ lọc, hãy bổ sung đồng thời quy tắc input, fragment SQL, trường hợp kiểm thử và phép đo của tổ hợp truy vấn mới.