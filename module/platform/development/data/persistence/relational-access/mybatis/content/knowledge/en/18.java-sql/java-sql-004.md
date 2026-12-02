# Phối hợp SQL builder với phương thức provider

SQL builder và SQL provider giải quyết hai việc khác nhau. `org.apache.ibatis.jdbc.SQL` giúp dựng các mệnh đề của câu SQL trong Java. Phương thức provider là điểm mà MyBatis gọi để lấy chuỗi SQL cho một mapped statement. Khi phối hợp đúng, builder tạo cấu trúc, provider kết nối cấu trúc đó với tham số Mapper, còn MyBatis bind giá trị và ánh xạ kết quả.

Bài học xây dựng một truy vấn tìm sản phẩm có bộ lọc, sắp xếp và phân trang, sau đó dùng chung logic lọc cho truy vấn COUNT. Mục tiêu là có một luồng hoàn chỉnh, dễ kiểm tra từ lời gọi Java tới SQL được thực thi.

Ví dụ dùng Java 17 và phiên bản MyBatis có API `LIMIT(String)`, `OFFSET(String)` trên builder. SQL phân trang hướng tới PostgreSQL; cần điều chỉnh nếu hệ quản trị mục tiêu sử dụng cú pháp khác.

## 1. Ranh giới trách nhiệm

```mermaid
flowchart LR
    A[Service gọi Mapper] --> B[MyBatis đặt tên tham số]
    B --> C[Provider nhận tham số]
    C --> D[SQL builder dựng câu lệnh]
    D --> E[Provider trả String]
    E --> F[MyBatis tạo BoundSql]
    B --> F
    F --> G[JDBC bind và thực thi]
    G --> H[Result mapping]
```

| Thành phần | Trách nhiệm |
| --- | --- |
| Service hoặc tầng nhận yêu cầu | Chuẩn bị tiêu chí hợp lệ, quyết định đơn vị công việc |
| Mapper interface | Công khai tên tham số, kiểu trả về và provider được dùng |
| Provider | Lấy đúng tham số và điều phối việc tạo SQL |
| SQL builder | Ghép các mệnh đề theo cấu trúc đã chỉ định |
| MyBatis và JDBC | Giải quyết placeholder, bind giá trị, thực thi và chuyển kết quả |

Builder không tự đăng ký statement. Provider không tự mở session. Một chuỗi có `#{...}` chưa phải SQL đã được JDBC hiểu nếu chưa qua cơ chế xử lý tương ứng của MyBatis.

## 2. Bài toán và mô hình đầu vào

Giả sử bảng `product` có các cột:

```text
id
name
category_id
unit_price
active
```

API hỗ trợ lọc theo danh mục, giá tối thiểu và trạng thái hoạt động. Bên gọi có thể chọn sắp xếp theo ID hoặc theo giá tăng dần.

### 2.1. Lựa chọn sắp xếp

```java
package com.example.catalog;

public enum ProductSort {
    ID_ASC,
    PRICE_ASC
}
```

### 2.2. Tiêu chí tìm kiếm

```java
package com.example.catalog;

import java.math.BigDecimal;
import java.util.Objects;

public final class ProductQuery {
    private final Long categoryId;
    private final BigDecimal minPrice;
    private final Boolean active;
    private final ProductSort sort;

    public ProductQuery(
            Long categoryId,
            BigDecimal minPrice,
            Boolean active,
            ProductSort sort) {
        if (minPrice != null && minPrice.signum() < 0) {
            throw new IllegalArgumentException("minPrice must not be negative");
        }
        this.categoryId = categoryId;
        this.minPrice = minPrice;
        this.active = active;
        this.sort = Objects.requireNonNull(sort, "sort");
    }

    public Long getCategoryId() {
        return categoryId;
    }

    public BigDecimal getMinPrice() {
        return minPrice;
    }

    public Boolean getActive() {
        return active;
    }

    public ProductSort getSort() {
        return sort;
    }
}
```

Hợp đồng dùng `null` để biểu diễn không áp dụng một bộ lọc. Riêng `Boolean active` có ba trạng thái có ý nghĩa:

| Giá trị | Ý nghĩa |
| --- | --- |
| `null` | Không lọc theo trạng thái |
| `true` | Chỉ sản phẩm đang hoạt động |
| `false` | Chỉ sản phẩm không hoạt động |

Vì vậy, nhánh tạo SQL phải kiểm tra `active != null`, không chỉ kiểm tra giá trị có bằng `true` hay không.

## 3. Đối tượng kết quả

```java
package com.example.catalog;

import java.math.BigDecimal;

public class ProductSummary {
    private Long id;
    private String name;
    private BigDecimal price;

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public String getName() {
        return name;
    }

    public void setName(String name) {
        this.name = name;
    }

    public BigDecimal getPrice() {
        return price;
    }

    public void setPrice(BigDecimal price) {
        this.price = price;
    }
}
```

Cột `unit_price` sẽ được ánh xạ tường minh sang thuộc tính `price`. Điều này giúp tách vấn đề tạo SQL khỏi giả định tên cột phải giống hoàn toàn tên Java.

## 4. Mapper khai báo provider và hợp đồng tham số

```java
package com.example.catalog;

import java.util.List;
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Result;
import org.apache.ibatis.annotations.Results;
import org.apache.ibatis.annotations.SelectProvider;

public interface ProductMapper {

    @SelectProvider(type = ProductSqlProvider.class, method = "search")
    @Results(id = "productSummaryMap", value = {
        @Result(id = true, column = "id", property = "id"),
        @Result(column = "name", property = "name"),
        @Result(column = "unit_price", property = "price")
    })
    List<ProductSummary> search(
            @Param("query") ProductQuery query,
            @Param("limit") int limit,
            @Param("offset") long offset);

    @SelectProvider(type = ProductSqlProvider.class, method = "count")
    long count(@Param("query") ProductQuery query);
}
```

Tên `query`, `limit`, `offset` tạo thành hợp đồng cho provider và các placeholder. Chúng không được suy ra từ tên cột.

Hai phương thức có kiểu trả về khác nhau:

- `search` cần result map cho từng sản phẩm.
- `count` trả một giá trị số, không dùng map của `ProductSummary`.

Không gắn result map của danh sách vào COUNT chỉ vì cả hai cùng sử dụng một bộ lọc.

## 5. Provider dùng builder và một helper lọc chung

```java
package com.example.catalog;

import java.util.Map;
import org.apache.ibatis.jdbc.SQL;

public final class ProductSqlProvider {
    private ProductSqlProvider() {
    }

    public static String search(Map<String, Object> parameters) {
        ProductQuery query = requireQuery(parameters);
        int limit = (Integer) parameters.get("limit");
        long offset = (Long) parameters.get("offset");
        if (limit < 1 || limit > 200 || offset < 0) {
            throw new IllegalArgumentException("Invalid pagination");
        }

        SQL sql = new SQL()
                .SELECT("p.id, p.name, p.unit_price")
                .FROM("product p");
        applyFilters(sql, query);
        applyOrder(sql, query.getSort());

        return sql.LIMIT("#{limit}")
                .OFFSET("#{offset}")
                .toString();
    }

    public static String count(Map<String, Object> parameters) {
        ProductQuery query = requireQuery(parameters);
        SQL sql = new SQL()
                .SELECT("COUNT(*)")
                .FROM("product p");
        applyFilters(sql, query);
        return sql.toString();
    }

    private static ProductQuery requireQuery(Map<String, Object> parameters) {
        Object value = parameters.get("query");
        if (!(value instanceof ProductQuery query)) {
            throw new IllegalArgumentException("query is required");
        }
        return query;
    }

    private static void applyFilters(SQL sql, ProductQuery query) {
        if (query.getCategoryId() != null) {
            sql.WHERE("p.category_id = #{query.categoryId}");
        }
        if (query.getMinPrice() != null) {
            sql.WHERE("p.unit_price >= #{query.minPrice}");
        }
        if (query.getActive() != null) {
            sql.WHERE("p.active = #{query.active}");
        }
    }

    private static void applyOrder(SQL sql, ProductSort sort) {
        switch (sort) {
            case ID_ASC -> sql.ORDER_BY("p.id ASC");
            case PRICE_ASC -> sql.ORDER_BY("p.unit_price ASC, p.id ASC");
        }
    }
}
```

Các helper sửa builder cục bộ do phương thức hiện tại sở hữu. Chúng không giữ lại builder để dùng ở lần gọi khác và không sửa dữ liệu đầu vào.

`applyFilters` có một hợp đồng cụ thể: bảng gốc được đặt alias là `p`, và object tham số được mapper đặt tên là `query`. Việc dùng chung helper chỉ đúng khi cả hai statement giữ hợp đồng đó. Nếu một truy vấn đổi alias hoặc tên tham số, cần sửa hoặc tách helper tương ứng.

COUNT không có ORDER BY và không có phân trang. Nó dùng chung điều kiện lọc, không sao chép toàn bộ SQL của truy vấn trang rồi tìm cách xóa các đoạn bằng thao tác chuỗi.

### Tại sao số trong map được cast khác nhau?

Mapper khai báo `limit` là `int`, nên map tham số chứa `Integer`. Mapper khai báo `offset` là `long`, nên map chứa `Long`. Không cast một wrapper số sang wrapper khác chỉ vì cả hai đều là số.

Nếu provider được thiết kế nhận dữ liệu không chắc kiểu, cần kiểm tra kiểu hoặc chuyển đổi có chủ đích. Trong ví dụ, chữ ký Mapper tạo hợp đồng chặt chẽ cho hai giá trị này.

## 6. Từ builder tới SQL bind được

Giả sử gọi:

```java
ProductQuery query = new ProductQuery(
        10L,
        new BigDecimal("50.00"),
        Boolean.TRUE,
        ProductSort.PRICE_ASC);

List<ProductSummary> page = mapper.search(query, 20, 0L);
```

Provider tạo SQL có hình dạng:

```sql
SELECT p.id, p.name, p.unit_price
FROM product p
WHERE p.category_id = #{query.categoryId}
  AND p.unit_price >= #{query.minPrice}
  AND p.active = #{query.active}
ORDER BY p.unit_price ASC, p.id ASC
LIMIT #{limit} OFFSET #{offset}
```

MyBatis phân tích các đường dẫn và tạo câu JDBC tương đương:

```sql
SELECT p.id, p.name, p.unit_price
FROM product p
WHERE p.category_id = ?
  AND p.unit_price >= ?
  AND p.active = ?
ORDER BY p.unit_price ASC, p.id ASC
LIMIT ? OFFSET ?
```

Giá trị danh mục, giá tối thiểu, trạng thái và phân trang được truyền riêng cho driver. Provider không cần tự escape hoặc đặt dấu nháy quanh từng giá trị.

Builder không tự phân giải `#{query.minPrice}`. Nó giữ biểu thức như văn bản cho MyBatis xử lý sau đó. Đây là lý do không thể lấy nguyên chuỗi provider trả về rồi gửi thẳng vào một JDBC `Statement` và kỳ vọng placeholder MyBatis hoạt động.

## 7. Những lựa chọn cấu trúc phải do ứng dụng kiểm soát

Dữ liệu lọc được bind; định danh SQL và các đoạn cấu trúc cần được chọn từ tập hợp hợp lệ.

Ví dụ dùng enum để chọn một trong hai ORDER BY cố định. Không thay bằng:

```java
sql.ORDER_BY(userSuppliedColumn);
```

và cũng không dùng:

```java
sql.ORDER_BY("#{sortColumn}");
```

Cách đầu chèn trực tiếp văn bản vào SQL. Cách sau bind một giá trị, không diễn giải giá trị đó thành một tên cột để sắp xếp.

Tương tự, `sql.WHERE("p.name = '" + userInput + "'")` vẫn là ghép dữ liệu vào SQL. Việc chuỗi được truyền cho builder không tạo thêm cơ chế bảo vệ. Hãy trả một fragment chứa placeholder và giữ giá trị trong đối tượng tham số.

## 8. Tái sử dụng bộ lọc không đồng nghĩa mọi COUNT đều đơn giản

Trong ví dụ, mỗi hàng của bảng `product` tương ứng một sản phẩm nên `COUNT(*)` đếm đúng số sản phẩm phù hợp.

Nếu thêm JOIN với một bảng có nhiều hàng con cho mỗi sản phẩm, một sản phẩm có thể xuất hiện nhiều lần. Khi đó:

- COUNT có thể phải đếm khóa sản phẩm duy nhất hoặc sử dụng một truy vấn con phù hợp.
- Truy vấn trang cần phân trang đúng thực thể gốc, không cắt giữa các hàng JOIN của cùng một aggregate.
- Một bộ lọc nằm trong JOIN hoặc HAVING có thể không dùng lại nguyên xi như các điều kiện WHERE phẳng.

Không ghép helper chung chỉ để giảm số dòng nếu hai statement không còn cùng ngữ nghĩa. Có thể tách phần xác định tập ID sản phẩm phù hợp rồi dựa vào tập đó cho trang và COUNT, tùy truy vấn thực tế.

Dữ liệu cũng có thể thay đổi giữa hai lần gọi `count` và `search`. Nếu API yêu cầu số tổng và trang phản ánh cùng snapshot, cần thiết kế giao dịch cùng mức cô lập phù hợp với hệ quản trị. Chỉ có hai phương thức dùng chung provider không tạo ra sự nhất quán đó.

## 9. Tổ chức phần phụ thuộc dialect

`SQL` builder không tự nhận biết PostgreSQL, MySQL, SQL Server hoặc Oracle để dịch mọi cú pháp. Các phương thức phân trang tạo dạng SQL tương ứng, không bảo đảm mọi cơ sở dữ liệu đều chấp nhận.

Khi một module hỗ trợ nhiều dialect, có thể:

- Tách provider hoặc phương thức theo biến thể truy vấn có ý nghĩa.
- Dùng `ProviderContext` cùng database ID đã được cấu hình để chọn phần SQL phụ thuộc dialect.
- Dùng helper phân trang riêng nếu các phần còn lại thật sự dùng chung.

Không cần dựng một hệ thống abstraction nhiều tầng cho ứng dụng chỉ dùng một hệ quản trị. Điều cần làm rõ là đoạn nào phụ thuộc dialect và kiểm thử nó trên môi trường nào.

Ngoài cú pháp, driver còn quyết định hỗ trợ bind tham số ở các vị trí cụ thể. Dù builder cho phép truyền một chuỗi placeholder vào LIMIT, vẫn cần xác nhận driver và hệ quản trị mục tiêu xử lý cách dùng đó đúng.

## 10. Kiểm thử provider bằng dữ liệu tham số đúng hợp đồng

Có thể kiểm tra SQL tạo ra mà không mở connection:

```java
Map<String, Object> parameters = Map.of(
        "query", new ProductQuery(
                10L, new BigDecimal("50.00"), false, ProductSort.ID_ASC),
        "limit", 20,
        "offset", 0L);

String sql = ProductSqlProvider.search(parameters);

assertTrue(sql.contains("#{query.categoryId}"));
assertTrue(sql.contains("#{query.minPrice}"));
assertTrue(sql.contains("#{query.active}"));
assertTrue(sql.contains("#{limit}"));
assertTrue(sql.contains("#{offset}"));
```

Giá trị `false` trong ví dụ kiểm tra một ranh giới quan trọng: bộ lọc vẫn phải xuất hiện. Nếu code viết `if (Boolean.TRUE.equals(query.getActive()))`, truy vấn sản phẩm không hoạt động sẽ bị mất điều kiện.

Kiểm tra COUNT không có phân trang và sử dụng đúng các bộ lọc cần thiết. Không chỉ kiểm tra sự tồn tại của một chuỗi `WHERE`; hãy xác nhận các nhánh đầu vào ảnh hưởng SQL đúng hợp đồng.

## 11. Kiểm tra BoundSql của mapped statement

Một lớp kiểm tra tiếp theo là để MyBatis tự phân giải provider và placeholder:

```java
Configuration configuration = new Configuration();
configuration.addMapper(ProductMapper.class);

MappedStatement statement = configuration.getMappedStatement(
        "com.example.catalog.ProductMapper.search");
BoundSql boundSql = statement.getBoundSql(parameters);

List<String> propertyPaths = boundSql.getParameterMappings().stream()
        .map(ParameterMapping::getProperty)
        .toList();

assertEquals(List.of(
        "query.categoryId",
        "query.minPrice",
        "query.active",
        "limit",
        "offset"), propertyPaths);
```

Các import thuộc:

```java
import org.apache.ibatis.session.Configuration;
import org.apache.ibatis.mapping.MappedStatement;
import org.apache.ibatis.mapping.BoundSql;
import org.apache.ibatis.mapping.ParameterMapping;
```

`parameters` là map đã tạo ở phần trước. Kiểm tra này cho thấy MyBatis tìm đúng phương thức provider và phân tích đúng đường dẫn. Nó chưa thực thi SQL và chưa chứng minh giá trị JDBC hay result mapping đúng.

Nếu đổi `@Param("query")` thành một tên khác, kiểm tra BoundSql cùng kiểm thử mapper thật sẽ giúp phát hiện các placeholder chưa được cập nhật.

## 12. Kiểm thử tích hợp theo hành vi tìm kiếm

Một tập dữ liệu nhỏ có thể làm các ranh giới dễ quan sát:

| id | name | category_id | unit_price | active |
| --- | --- | --- | --- | --- |
| 1 | Sách | 10 | 100.00 | true |
| 2 | Bút | 10 | 20.00 | false |
| 3 | Túi | 20 | 200.00 | true |
| 4 | Cốc | 10 | 80.00 | true |

Với danh mục 10, giá tối thiểu 50 và `active = true`, kết quả phù hợp là ID 4 rồi ID 1 khi sắp theo giá. COUNT phải là 2. Trang kích thước 1 lần lượt trả hai sản phẩm khi offset là 0 và 1.

Các trường hợp cần xác nhận thêm:

| Trường hợp | Kỳ vọng |
| --- | --- |
| Tất cả bộ lọc null | Truy vấn toàn bộ tập phù hợp với phân trang đã giới hạn |
| `active = false` | Chỉ sản phẩm không hoạt động, không phải bỏ bộ lọc |
| Một bộ lọc không có kết quả | Danh sách rỗng và COUNT bằng 0 |
| Hai sản phẩm cùng giá | Tiêu chí ID giữ thứ tự ổn định |
| Limit ngoài khoảng hoặc offset âm | Bị từ chối theo hợp đồng provider |
| Gọi nhiều tiêu chí liên tiếp | Không có điều kiện từ lần gọi trước bị giữ lại |
| Cột giá | `unit_price` được ánh xạ đúng vào `price` |

Kiểm thử phải đi qua Mapper thật trên cấu hình phù hợp với hệ quản trị. Mock trả sẵn `List<ProductSummary>` không kiểm tra được provider, placeholder hoặc mapping.

## 13. Áp dụng cùng mẫu cho provider ghi dữ liệu

Cách phối hợp này cũng dùng được với `@InsertProvider`, `@UpdateProvider` và `@DeleteProvider`:

- Provider nhận tham số đã được đặt tên rõ ràng.
- Builder dùng `INSERT_INTO` và `VALUES`, `UPDATE` và `SET`, hoặc `DELETE_FROM`.
- SQL giữ placeholder cho dữ liệu.
- Mapper khai báo kiểu trả về DML và các options cần thiết.

Tuy nhiên, provider ghi cần kiểm soát thêm phạm vi tác động. Một nhánh không thêm WHERE có thể biến thao tác theo ID thành cập nhật hoặc xóa toàn bảng. Một patch không thêm SET có thể tạo SQL không hợp lệ.

Generated keys, số hàng tác động, batch và rollback không do builder giải quyết. Khi chuyển một câu INSERT cố định sang provider, cần giữ cấu hình nhận khóa và hợp đồng giao dịch của nó, không chỉ chuyển chuỗi SQL.

## 14. Lỗi thường gặp khi ghép hai cơ chế

| Lỗi | Hệ quả | Hướng sửa |
| --- | --- | --- |
| Provider trả builder thay vì chuỗi theo hợp đồng yêu cầu | MyBatis không nhận được SQL đúng kiểu | Trả `sql.toString()` |
| Placeholder theo tên biến helper | Bind không tìm được tham số Mapper | Dùng tên từ `@Param` và đường dẫn property đúng |
| Dùng builder static | Điều kiện rò rỉ hoặc lỗi đồng thời | Tạo builder cục bộ mỗi lần |
| COUNT sao chép cả ORDER BY, LIMIT | Đếm sai mục đích hoặc cú pháp không phù hợp | Dùng chung điều kiện, dựng phần SELECT và phân trang riêng |
| Boolean false bị coi như vắng mặt | Kết quả rộng hơn yêu cầu | Phân biệt null với false |
| Ghép giá trị vào WHERE | Dữ liệu trở thành cấu trúc SQL | Dùng placeholder |
| Mặc định builder hiểu dialect | Câu lệnh lỗi trên hệ quản trị khác | Tách phần phụ thuộc dialect và kiểm thử |
| Chỉ kiểm tra SQL bằng chuỗi | Bỏ sót bind, JDBC và mapping | Thêm kiểm thử BoundSql và tích hợp theo ranh giới |

## 15. Những điểm cần nhớ

Provider là cầu nối giữa hợp đồng Mapper và hàm tạo SQL. Builder giúp cấu trúc hóa câu lệnh; MyBatis tiếp tục chịu trách nhiệm phân tích placeholder, bind và ánh xạ.

Một thiết kế dễ bảo trì giữ tên tham số nhất quán, dùng builder mới trong mỗi lần gọi và chia sẻ các phần thật sự có cùng ngữ nghĩa. Với truy vấn trang và COUNT, tái sử dụng bộ lọc giúp giảm sai lệch, nhưng vẫn cần xem xét cardinality của JOIN, phân trang thực thể gốc và yêu cầu snapshot của nghiệp vụ.