# Kiểm tra các tổ hợp nhánh để tránh SQL thiếu hoặc thừa thành phần

Trong MYBATIS, ứng dụng chủ động viết SQL và ánh xạ tham số, kết quả về Java. Với SQL động, một mapped statement có thể tạo nhiều hình dạng câu lệnh tùy theo đầu vào. Một truy vấn chạy đúng khi mọi bộ lọc đều có dữ liệu vẫn có thể sinh `WHERE` rỗng, dấu phẩy thừa hoặc điều kiện bị bỏ khi chỉ một vài nhánh tham gia.

Bài học thuộc chương **SQL động**, tập trung vào cách kiểm tra các tổ hợp nhánh theo hợp đồng đầu vào, cấu trúc SQL và dữ liệu trả về. Nội dung kết nối Mapper, SqlSession, các phần tử động và kiểm thử tích hợp; khi dùng Spring Boot, cơ chế nạp Mapper hoặc quản lý giao dịch không thay thế việc xác nhận từng hình dạng truy vấn cần hỗ trợ.

## 1. Mục tiêu

Sau bài học, bạn có thể:

- Liệt kê các nhánh và những thành phần SQL mà mỗi nhánh tạo ra.
- Phân biệt đầu vào hợp lệ, ranh giới và đầu vào phải bị từ chối.
- Chọn tổ hợp kiểm thử để phát hiện thiếu/thừa thành phần và sai logic.
- Quan sát `BoundSql`, số ánh xạ tham số và SQL được thực thi.
- Kiểm tra dữ liệu mong đợi thay vì chỉ kiểm tra không có exception.
- Bảo vệ điều kiện bắt buộc, nhóm `AND`/`OR`, danh sách `IN` và danh sách cập nhật động.

## 2. Một statement động là một họ câu SQL

Ví dụ:

```xml
<if test="filter.status != null">
    AND p.status = #{filter.status}
</if>

<if test="filter.minPrice != null">
    AND p.price &gt;= #{filter.minPrice}
</if>
```

Hai nhánh độc lập tạo bốn tổ hợp có/không. Khi thêm bộ lọc khác, số tổ hợp tăng nhanh. Nếu chỉ xem trạng thái boolean của n nhánh độc lập, có thể có tới `2^n` tổ hợp trước khi xét các trạng thái như chuỗi rỗng hoặc collection nhiều phần tử.

Không phải mọi tổ hợp đều cần một kiểm thử riêng với fixture lớn. Tuy nhiên, cần biết:

1. Tổ hợp nào hợp lệ theo API?
2. Nhánh nào phụ thuộc nhánh khác?
3. Thành phần nào có thể mất dấu phân cách, thiếu toán hạng hoặc làm rộng phạm vi?
4. Giá trị nào khác nhau nhưng cùng tạo một hình dạng SQL?
5. Những đầu vào nào phải bị chặn trước khi tới Mapper?

Một ma trận có chủ đích giúp trả lời những câu hỏi này tốt hơn việc chỉ chọn vài đầu vào ngẫu nhiên.

## 3. Ba lớp kiểm tra bổ sung cho nhau

| Lớp | Cần xác nhận | Chưa xác nhận được toàn bộ điều gì? |
| --- | --- | --- |
| Hợp đồng đầu vào | Null, rỗng, miền giá trị, tổ hợp mâu thuẫn được xử lý đúng | Cú pháp SQL và việc liên kết giá trị qua JDBC |
| SQL được tạo | Đúng nhánh, dấu phân cách, placeholder và phạm vi cấu trúc | Ý nghĩa nghiệp vụ của dữ liệu, tính tương thích đầy đủ với DB |
| Thực thi qua Mapper | Cơ sở dữ liệu chấp nhận SQL và trả/ghi đúng dữ liệu | Mọi tổ hợp khác chưa có ca bao phủ |

Nạp được XML chỉ xác nhận một phần cấu hình. Những đoạn SQL được sinh ở runtime vẫn có thể sai với một tổ hợp cụ thể.

Tương tự, một SQL không có lỗi cú pháp có thể thiếu điều kiện tenant, dùng `OR` sai nhóm hoặc ghép nhầm hai giá trị cùng kiểu. Vì vậy, “không ném lỗi” không phải tiêu chí đủ cho một ca kiểm thử dữ liệu.

## 4. Ví dụ: tìm sản phẩm với nhiều nhánh tương tác

### 4.1. Hợp đồng đầu vào

Ta cần tìm id sản phẩm theo các quy tắc:

```text
Tenant luôn bắt buộc.
Filter null nghĩa là không thêm bộ lọc tùy chọn.
Status nếu có được kết hợp bằng AND.
SKU và mẫu tên nếu cùng có được kết hợp trong một nhóm OR.
Ids null nghĩa là không lọc theo id.
Ids rỗng nghĩa là không có phần tử nào được chọn, trả rỗng.
Không chấp nhận phần tử null trong ids.
Giá tối thiểu/tối đa nếu có đều bao gồm biên.
Đầu vào giá tối thiểu lớn hơn tối đa bị từ chối.
Kết quả có thứ tự id tăng dần.
```

Các chuỗi được chuẩn hóa và kiểm tra ở ranh giới ứng dụng. Ví dụ coi chuỗi trắng đã được chuyển thành null hoặc bị từ chối theo chính sách trước Mapper; không để XML và validation có hai cách hiểu khác nhau.

### 4.2. JavaBean bộ lọc

```java
package com.example.product;

import java.math.BigDecimal;
import java.util.List;

public class ProductFilter {
    private String status;
    private String sku;
    private String namePattern;
    private List<Long> ids;
    private BigDecimal minPrice;
    private BigDecimal maxPrice;

    public String getStatus() { return status; }
    public void setStatus(String status) { this.status = status; }

    public String getSku() { return sku; }
    public void setSku(String sku) { this.sku = sku; }

    public String getNamePattern() { return namePattern; }
    public void setNamePattern(String namePattern) {
        this.namePattern = namePattern;
    }

    public List<Long> getIds() { return ids; }
    public void setIds(List<Long> ids) { this.ids = ids; }

    public BigDecimal getMinPrice() { return minPrice; }
    public void setMinPrice(BigDecimal minPrice) {
        this.minPrice = minPrice;
    }

    public BigDecimal getMaxPrice() { return maxPrice; }
    public void setMaxPrice(BigDecimal maxPrice) {
        this.maxPrice = maxPrice;
    }
}
```

### 4.3. Schema và dữ liệu có khả năng làm lộ lỗi

```sql
CREATE TABLE product (
    id BIGINT PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    sku VARCHAR(80) NOT NULL,
    product_name VARCHAR(200) NOT NULL,
    status VARCHAR(20) NOT NULL,
    price DECIMAL(12, 2) NOT NULL,
    UNIQUE (tenant_id, sku)
);

INSERT INTO product (id, tenant_id, sku, product_name, status, price)
VALUES (10, 7, 'KB-001', 'Alpha keyboard', 'ACTIVE', 100);

INSERT INTO product (id, tenant_id, sku, product_name, status, price)
VALUES (20, 7, 'MS-001', 'Beta mouse', 'INACTIVE', 200);

INSERT INTO product (id, tenant_id, sku, product_name, status, price)
VALUES (30, 7, 'CB-001', 'Alpha cable', 'ACTIVE', 0);

INSERT INTO product (id, tenant_id, sku, product_name, status, price)
VALUES (40, 8, 'KB-001', 'Alpha keyboard', 'ACTIVE', 100);
```

Dữ liệu có sản phẩm tenant khác khớp tên, có SKU và tên nằm trên các dòng khác nhau, có giá bằng 0 và có giá đúng ở biên. Những khác biệt này giúp phát hiện lỗi mà fixture quá đồng nhất không làm lộ.

### 4.4. Mapper interface

```java
package com.example.product;

import java.util.List;
import org.apache.ibatis.annotations.Param;

public interface ProductMapper {
    List<Long> searchIds(
        @Param("tenantId") Long tenantId,
        @Param("filter") ProductFilter filter
    );
}
```

Kết quả chỉ lấy id để tập trung kiểm tra logic truy vấn. Khi thêm DTO nhiều trường, cần kiểm tra thêm hợp đồng ánh xạ từng thuộc tính.

### 4.5. Mapper XML

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
    PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
    "https://mybatis.org/dtd/mybatis-3-mapper.dtd">

<mapper namespace="com.example.product.ProductMapper">

    <select id="searchIds" resultType="java.lang.Long">
        SELECT p.id
        FROM product p
        WHERE p.tenant_id = #{tenantId}

        <if test="filter != null and filter.status != null">
            AND p.status = #{filter.status}
        </if>

        <if test="filter != null
                  and (filter.sku != null or filter.namePattern != null)">
            <trim prefix="AND (" suffix=")" prefixOverrides="OR ">
                <if test="filter.sku != null">
                    OR p.sku = #{filter.sku}
                </if>
                <if test="filter.namePattern != null">
                    OR p.product_name LIKE #{filter.namePattern}
                </if>
            </trim>
        </if>

        <if test="filter != null and filter.ids != null">
            <choose>
                <when test="filter.ids.size() > 0">
                    AND p.id IN
                    <foreach collection="filter.ids"
                             item="id"
                             open="("
                             separator=","
                             close=")">
                        #{id}
                    </foreach>
                </when>
                <otherwise>
                    AND 1 = 0
                </otherwise>
            </choose>
        </if>

        <if test="filter != null and filter.minPrice != null">
            AND p.price &gt;= #{filter.minPrice}
        </if>

        <if test="filter != null and filter.maxPrice != null">
            AND p.price &lt;= #{filter.maxPrice}
        </if>

        ORDER BY p.id
    </select>

</mapper>
```

Các quyết định cấu trúc được nhìn thấy ngay:

- Tenant không thể bị bỏ bởi nhánh tùy chọn.
- Nhóm OR có ngoặc và chỉ được tạo khi có nội dung.
- Phần tử đầu của nhóm không còn OR thừa.
- Ids rỗng tạo điều kiện sai thay vì bỏ bộ lọc.
- Mỗi phần tử ids dùng `#{id}`, không chèn văn bản vào SQL.
- Phép so sánh giá được escape theo XML.

## 5. Liệt kê nhánh theo thành phần SQL mà nó tạo

Một bảng kiểm kê cho statement trên:

| Nhánh | Trạng thái quan trọng | Thành phần tạo ra |
| --- | --- | --- |
| filter | null, có đối tượng | Có thể bỏ toàn bộ phần tùy chọn |
| status | null, có giá trị | Một AND và một placeholder |
| sku/namePattern | Không có, chỉ SKU, chỉ tên, có cả hai | Không nhóm hoặc nhóm có một/hai toán hạng |
| ids | null, rỗng, một, nhiều | Không lọc, điều kiện sai hoặc IN có số placeholder thay đổi |
| minPrice | null, có giá trị | Một cận dưới |
| maxPrice | null, có giá trị | Một cận trên |
| min/max cùng có | Đúng thứ tự, ngược thứ tự | Truy vấn khoảng hoặc đầu vào bị từ chối |

Đây là các trạng thái có tác động cấu trúc hoặc ngữ nghĩa. Không gom mọi collection “có đối tượng” thành một trạng thái, vì collection rỗng và collection nhiều phần tử tạo những yêu cầu SQL khác nhau.

## 6. Lập ma trận các ca nền và ca tương tác

### 6.1. Nhóm OR cần đủ bốn trạng thái

| SKU | Mẫu tên | SQL mong muốn |
| --- | --- | --- |
| Không có | Không có | Không tạo nhóm |
| Có | Không có | `AND (p.sku = ?)` |
| Không có | Có | `AND (p.product_name LIKE ?)` |
| Có | Có | `AND (p.sku = ? OR p.product_name LIKE ?)` |

Ca chỉ có tên kiểm tra việc bỏ OR đầu trong nhánh thứ hai. Ca cả hai kiểm tra separator và dấu ngoặc. Ca không có cả hai kiểm tra không sinh `AND ()`.

### 6.2. Danh sách IN cần kiểm tra theo kích thước

| ids | Kỳ vọng |
| --- | --- |
| null | Không thêm điều kiện id theo hợp đồng ví dụ |
| Rỗng | AND 1 = 0, không có IN rỗng |
| Một phần tử | IN với một placeholder |
| Nhiều phần tử | Đủ placeholder và dấu phân cách |
| Có phần tử null | Bị validation từ chối |

### 6.3. Kết hợp với phạm vi bắt buộc

Cần ít nhất một ca có nhóm OR và dữ liệu tenant khác khớp nhánh OR. Nếu bỏ ngoặc:

```sql
WHERE p.tenant_id = ?
  AND p.sku = ?
   OR p.product_name LIKE ?
```

nhánh tên có thể làm rộng phạm vi ngoài tenant theo ưu tiên toán tử. SQL vẫn hợp lệ và các test cấu trúc rất sơ sài có thể không phát hiện.

### 6.4. Chọn tương tác theo rủi ro

Những tương tác đáng kiểm tra ở ví dụ:

- OR kết hợp với tenant.
- OR kết hợp status để bảo đảm status áp dụng cho toàn nhóm.
- Ids rỗng kết hợp các điều kiện còn lại để vẫn trả rỗng.
- Hai biên giá bằng nhau để xác nhận phép so sánh bao gồm biên.
- Giá bằng 0 để không bị coi là không có dữ liệu.
- Mọi nhánh có dữ liệu để quan sát trật tự tham số và tổng số placeholder.

Kiểm thử theo cặp có thể giảm số ca cho các nhánh nhiều tổ hợp, nhưng không tự bảo đảm mọi phụ thuộc ba hoặc nhiều nhánh đã được bao phủ. Những tổ hợp có thể làm sai dấu ngoặc, phạm vi hoặc danh sách phải được chọn trực tiếp theo cấu trúc Mapper.

Với ít nhánh, liệt kê toàn bộ các tổ hợp hợp lệ có thể đơn giản hơn tối ưu ma trận. Với nhiều nhánh khó giải thích, có thể cần tách các hợp đồng truy vấn thay vì chỉ tăng số test.

## 7. Kiểm tra đầu vào phải bị chặn

Validation không nên đợi cơ sở dữ liệu báo một SQL khó hiểu cho những tổ hợp đã biết là không hợp lệ.

Một phần kiểm tra ở lớp dịch vụ:

```java
if (tenantId == null) {
    throw new IllegalArgumentException("Thiếu tenantId");
}

if (filter != null) {
    if (filter.getIds() != null
            && filter.getIds().stream().anyMatch(java.util.Objects::isNull)) {
        throw new IllegalArgumentException("Danh sách id có null");
    }

    if (filter.getMinPrice() != null
            && filter.getMaxPrice() != null
            && filter.getMinPrice().compareTo(filter.getMaxPrice()) > 0) {
        throw new IllegalArgumentException("Khoảng giá không hợp lệ");
    }
}
```

Đoạn mã giả định nằm trước lời gọi Mapper trong một phương thức dịch vụ. Chuẩn hóa chuỗi, kiểm tra miền trạng thái, kích thước danh sách và quyền tenant cần được bổ sung theo hợp đồng ứng dụng.

Tách ca validation khỏi ca thực thi SQL giúp biết điều cần xác nhận là yêu cầu bị chặn hay một statement hợp lệ được tạo. Không đưa mọi đầu vào sai xuống Mapper rồi coi exception bất kỳ là một kiểm thử thành công.

## 8. Quan sát BoundSql cho từng hình dạng

Có thể lấy SQL được tạo từ một `MappedStatement` mà không cần thực hiện truy vấn đó:

```java
java.util.Map<String, Object> parameters = new java.util.HashMap<>();
parameters.put("tenantId", 7L);
parameters.put("filter", filter);

org.apache.ibatis.mapping.MappedStatement statement =
    configuration.getMappedStatement(
        "com.example.product.ProductMapper.searchIds"
    );

org.apache.ibatis.mapping.BoundSql boundSql =
    statement.getBoundSql(parameters);

String sql = boundSql.getSql();
int mappingCount = boundSql.getParameterMappings().size();
```

Ví dụ giả định `configuration` đã được nạp với đúng Mapper, còn `filter` là đầu vào ca kiểm thử. Map có các tên tương ứng với `@Param` ở interface.

### 8.1. Những điều có thể xác nhận

Với `filter = null`:

```text
Có điều kiện tenant.
Không có status, nhóm SKU/tên, IN và biên giá.
Có một ánh xạ tham số cho tenant.
```

Với mọi nhánh có dữ liệu, ids có hai phần tử:

```text
tenant: 1
status: 1
sku: 1
namePattern: 1
ids: 2
minPrice: 1
maxPrice: 1
Tổng: 8 ánh xạ tham số.
```

Số lượng này áp dụng cho statement cụ thể trong bài. Nếu cấu trúc SQL đổi, kỳ vọng cần được xem lại theo hợp đồng mới.

### 8.2. So sánh cấu trúc cần tránh quá phụ thuộc khoảng trắng

Một phép chuẩn hóa phục vụ các kiểm tra nhỏ có thể là:

```java
String normalized = boundSql.getSql()
    .replaceAll("\\s+", " ")
    .trim()
    .toUpperCase(java.util.Locale.ROOT);

assertFalse(normalized.contains("WHERE AND"));
assertFalse(normalized.contains("AND ()"));
assertFalse(normalized.contains("IN ()"));
```

Đây là tín hiệu chẩn đoán cho những cấu trúc đã biết, không phải một SQL parser hoặc một bằng chứng tổng quát rằng statement hợp lệ. Một dấu ngoặc sai, điều kiện sai phạm vi hoặc alias chưa khai báo có thể không bị các phép tìm chuỗi này phát hiện.

So sánh nguyên văn toàn bộ SQL cũng dễ thất bại vì định dạng không có ý nghĩa. Nếu dùng snapshot, cần biết snapshot đang bảo vệ hợp đồng cấu trúc nào thay vì chỉ lưu mọi khoảng trắng.

### 8.3. Số placeholder đúng chưa đủ chứng minh giá trị đúng

Hai chuỗi có thể bị gắn nhầm vào SKU và namePattern trong khi tổng số placeholder không đổi. Một test chỉ đếm tham số sẽ không phát hiện.

Với `<foreach>`, MyBatis còn tạo tham số bổ sung phục vụ các biến lặp. Khi cần kiểm tra sâu cách phân giải giá trị, không giả định mọi tên trong `ParameterMapping` đều là thuộc tính trực tiếp của Map đầu vào; cần xét additional parameters của BoundSql theo cơ chế MyBatis.

Cách đơn giản để xác nhận cả đường liên kết là chạy qua Mapper thật với dữ liệu có thể phân biệt giá trị. Đừng tự viết một bản sao thuật toán liên kết chỉ để kiểm tra một câu IN đơn giản.

## 9. Kiểm thử dữ liệu theo ma trận bằng JUnit

Các đoạn mã dưới đây là hướng dẫn xây dựng ca kiểm thử trong ứng dụng. Chúng giả định Mapper, fixture và JUnit Jupiter đã được cấu hình, không phải một file test tự chạy độc lập chỉ bằng cách dán đoạn mã.

Một helper tạo bộ lọc:

```java
private static ProductFilter criteria(
    String status,
    String sku,
    String namePattern,
    java.util.List<Long> ids,
    String minPrice,
    String maxPrice
) {
    ProductFilter filter = new ProductFilter();
    filter.setStatus(status);
    filter.setSku(sku);
    filter.setNamePattern(namePattern);
    filter.setIds(ids);
    filter.setMinPrice(
        minPrice == null ? null : new java.math.BigDecimal(minPrice)
    );
    filter.setMaxPrice(
        maxPrice == null ? null : new java.math.BigDecimal(maxPrice)
    );
    return filter;
}
```

Một tập ca có tên thể hiện điều cần bảo vệ:

```java
static java.util.stream.Stream<org.junit.jupiter.params.provider.Arguments>
searchCases() {
    return java.util.stream.Stream.of(
        org.junit.jupiter.params.provider.Arguments.of(
            "không có bộ lọc",
            null,
            java.util.List.of(10L, 20L, 30L)
        ),
        org.junit.jupiter.params.provider.Arguments.of(
            "chỉ trạng thái",
            criteria("ACTIVE", null, null, null, null, null),
            java.util.List.of(10L, 30L)
        ),
        org.junit.jupiter.params.provider.Arguments.of(
            "chỉ SKU trong nhóm OR",
            criteria(null, "MS-001", null, null, null, null),
            java.util.List.of(20L)
        ),
        org.junit.jupiter.params.provider.Arguments.of(
            "chỉ tên trong nhóm OR",
            criteria(null, null, "Alpha%", null, null, null),
            java.util.List.of(10L, 30L)
        ),
        org.junit.jupiter.params.provider.Arguments.of(
            "SKU hoặc tên vẫn ở trong tenant",
            criteria(null, "MS-001", "Alpha%", null, null, null),
            java.util.List.of(10L, 20L, 30L)
        ),
        org.junit.jupiter.params.provider.Arguments.of(
            "ids rỗng nghĩa là không chọn gì",
            criteria(null, null, null, java.util.List.of(), null, null),
            java.util.List.of()
        ),
        org.junit.jupiter.params.provider.Arguments.of(
            "một id",
            criteria(null, null, null, java.util.List.of(20L), null, null),
            java.util.List.of(20L)
        ),
        org.junit.jupiter.params.provider.Arguments.of(
            "nhiều id, kết quả theo ORDER BY",
            criteria(null, null, null, java.util.List.of(20L, 10L), null, null),
            java.util.List.of(10L, 20L)
        ),
        org.junit.jupiter.params.provider.Arguments.of(
            "giá bằng 0 và biên trên bao gồm",
            criteria(null, null, null, null, "0", "100"),
            java.util.List.of(10L, 30L)
        ),
        org.junit.jupiter.params.provider.Arguments.of(
            "mọi nhóm điều kiện cùng tham gia",
            criteria("ACTIVE", "MS-001", "Alpha%",
                     java.util.List.of(30L, 10L), "0", "100"),
            java.util.List.of(10L, 30L)
        )
    );
}
```

Phương thức kiểm thử:

```java
@org.junit.jupiter.params.ParameterizedTest(name = "{0}")
@org.junit.jupiter.params.provider.MethodSource("searchCases")
void returnsExpectedIds(
    String caseName,
    ProductFilter filter,
    java.util.List<Long> expected
) {
    java.util.List<Long> actual = mapper.searchIds(7L, filter);
    org.junit.jupiter.api.Assertions.assertEquals(expected, actual);
}
```

Trường `mapper` cần là Mapper thật trong vòng đời SqlSession hoặc ngữ cảnh Spring của ca thử. Fixture phải ở trạng thái được kiểm soát, không phụ thuộc kết quả một ca trước đó.

Các ca trên là tập minh họa khởi đầu. Cần bổ sung chỉ cận dưới, chỉ cận trên, khoảng có hai biên bằng nhau, ids rỗng khi các bộ lọc khác đều có dữ liệu và các ca validation theo ứng dụng.

Không chỉ kiểm tra kích thước danh sách: hai tập khác id có thể cùng số phần tử. So sánh đúng các id và thứ tự được công bố sẽ phát hiện rõ hơn lỗi logic hoặc phạm vi.

## 10. Kiểm tra phần thiếu và phần thừa ở UPDATE động

Một statement cập nhật có thể dùng:

```xml
<set>
    <if test="patch.email != null">
        email = #{patch.email},
    </if>
    <if test="patch.displayName != null">
        display_name = #{patch.displayName},
    </if>
    <if test="patch.enabled != null">
        enabled = #{patch.enabled},
    </if>
</set>
```

Các ví dụ phần này giả định có Mapper, JavaBean và bảng tương ứng; chúng minh họa những tổ hợp cấu trúc cần kiểm tra, không bổ sung trực tiếp vào Mapper sản phẩm phía trên.

Với ba phép gán, các ranh giới có ích gồm:

| Tổ hợp | Điều cần bảo vệ |
| --- | --- |
| Chỉ trường đầu | Không còn dấu phẩy trước WHERE |
| Chỉ trường giữa | Không phụ thuộc việc nhánh đầu đã tạo nội dung |
| Chỉ trường cuối | Không mất tiền tố SET |
| Hai trường không liền nhau | Có dấu phân cách giữa các phép gán |
| Tất cả trường | Đúng số phép gán và đúng tham số |
| Không trường nào | Bị chặn hoặc không gọi Mapper theo chính sách |
| enabled false | Nhánh vẫn tham gia khi null mới là không cung cấp |

`<set>` xử lý cấu trúc danh sách, nhưng không tự tạo một phép gán thay thế khi mọi nhánh đều vắng. Nếu luôn có `updated_at = CURRENT_TIMESTAMP` hoặc tăng version, patch rỗng có thể vẫn tạo SQL hợp lệ và vẫn gây ghi dữ liệu. Cần kiểm tra hành vi nghiệp vụ, không chỉ kiểm tra cú pháp.

Sau UPDATE, đọc lại cả trường được đổi và các trường cần giữ nguyên. Một test chỉ xác nhận số dòng tác động không phát hiện được việc cột không được chọn bị ghi đè ngoài ý muốn.

## 11. INSERT động cần đối chiếu hai danh sách

Một INSERT có danh sách cột và danh sách giá trị cùng thay đổi:

```xml
INSERT INTO example_profile
<trim prefix="(" suffix=")" suffixOverrides=",">
    <if test="name != null">display_name,</if>
    <if test="email != null">email,</if>
</trim>
VALUES
<trim prefix="(" suffix=")" suffixOverrides=",">
    <if test="name != null">#{name},</if>
    <if test="email != null">#{email},</if>
</trim>
```

Ví dụ chỉ mô tả cấu trúc, giả định bảng và đầu vào phù hợp. Cần bảo đảm có ít nhất một trường hợp lệ hoặc xử lý dạng chèn mặc định theo dialect; không coi danh sách cột/giá trị cùng rỗng là tự hợp lệ.

Những điều cần kiểm tra:

1. Hai phía sử dụng cùng quy tắc hiện diện.
2. Số cột và số biểu thức giá trị bằng nhau.
3. Thứ tự ghép cột–giá trị nhất quán.
4. Dấu phẩy/ngoặc hợp lệ cho mỗi tổ hợp được hỗ trợ.
5. Cột bị bỏ dùng default hay bị yêu cầu bắt buộc theo schema.

Hai cột chuỗi bị đổi chỗ vẫn có thể chèn thành công. Hãy dùng các giá trị khác biệt và đọc lại từng trường để phát hiện, không chỉ kiểm tra statement ảnh hưởng một dòng.

## 12. Kiểm tra nhánh tạo JOIN, ORDER BY và phân trang

SQL động không chỉ nằm trong WHERE hoặc SET.

### 12.1. JOIN và alias phải xuất hiện cùng các điều kiện sử dụng

Nếu một nhánh bỏ JOIN tới alias `c` nhưng nhánh khác vẫn tạo `c.name = ?`, SQL thiếu nguồn dữ liệu. Ma trận cần có các tổ hợp mà điều kiện sử dụng alias được bật/tắt độc lập với phần join.

Một thiết kế dễ bảo trì thường ghép các thành phần phụ thuộc thành một nhóm hoặc giữ join cố định khi phù hợp, thay vì để nhiều cờ tự do tạo tổ hợp không hợp lệ.

### 12.2. ORDER BY phải là một mệnh đề hợp lệ

Nhiều nhánh sắp xếp độc lập có thể tạo hai từ khóa ORDER BY hoặc dấu phẩy dư. Nếu chỉ được chọn một kiểu sắp xếp, `choose` hoặc một lựa chọn đã validation thường mô tả đúng hơn.

Không truyền nguyên chuỗi người dùng vào `${sort}` để giảm số nhánh. Tập lựa chọn sắp xếp cần được ánh xạ sang cấu trúc SQL đã kiểm soát.

### 12.3. Đúng cú pháp phân trang chưa đủ

Kiểm tra cả vị trí giới hạn và câu đếm. Nếu truy vấn có join một–nhiều, thêm LIMIT ngoài cùng có thể cắt collection hoặc lấy ít thực thể cha hơn page size dù statement hoàn toàn hợp lệ.

Ca phân trang cần có cha nhiều con, cha không con và dữ liệu ở ranh giới trang; một fixture mỗi cha một con không làm lộ lỗi đơn vị phân trang.

## 13. Tránh các kiểm thử tạo cảm giác bao phủ nhưng bỏ sót hợp đồng

| Cách kiểm tra | Điều dễ bị bỏ qua |
| --- | --- |
| Chỉ nạp XML | Lỗi chỉ xuất hiện khi nhánh runtime tham gia |
| Chỉ dùng mọi bộ lọc cùng lúc | Nhánh đầu/cuối vắng làm thiếu tiền tố hoặc separator |
| Chỉ kiểm tra không có exception | SQL hợp lệ nhưng bỏ phạm vi tenant hoặc lọc sai |
| Chỉ đếm placeholder | Giá trị đúng số lượng nhưng sai vị trí |
| Chỉ kiểm tra size của kết quả | Đúng số lượng nhưng sai id hoặc lẫn tenant |
| Chỉ dùng dữ liệu mọi giá trị khác nhau | Không làm lộ nhận diện sai hoặc dữ liệu con trùng mô tả |
| Chỉ dùng giá trị true và số dương | Bỏ sót false, 0 và biên khoảng |
| Mock Mapper trả sẵn dữ liệu | Không đi qua SQL động và JDBC |
| So sánh từng khoảng trắng trong SQL | Dễ bị nhiễu bởi định dạng mà chưa bảo vệ ý nghĩa |
| Copy SQL sang một file khác để thử | Bản thử có thể lệch statement ứng dụng thực sự dùng |

Kiểm tra đúng nguồn Mapper và chọn dữ liệu làm lộ khác biệt giữa hành vi đúng với hành vi sai. Một ca chỉ có dữ liệu mà mọi nhánh đều trả cùng tập kết quả không chứng minh điều kiện đã được thêm đúng.

## 14. Môi trường và vòng đời kiểm thử

Kiểm thử tích hợp cần xác định rõ:

- Schema và migration đang được sử dụng.
- Cơ sở dữ liệu, driver và dialect tương thích với môi trường cần xác nhận.
- Cấu hình MyBatis, Mapper và các interceptor có thể sửa SQL.
- Cách chuẩn bị/reset fixture và phạm vi transaction của từng ca.
- Cache/session có thể làm một lời gọi không thực thi lại SQL như bạn đang nghĩ.

Không mặc định kết quả từ một cơ sở dữ liệu thay thế chứng minh mọi chi tiết cú pháp và kiểu tham số trên production. Cũng không tắt cache ngẫu nhiên như một cách sửa một điều kiện XML sai; cần hiểu ca thử đang quan sát lần thực thi nào.

Với lệnh ghi theo batch, số trả về ngay sau lời gọi xếp batch không phải kết quả hoàn tất từng statement. Cần kiểm tra ở thời điểm flush và sau commit/rollback phù hợp. Các tổ hợp nhánh có thể tạo những hình dạng SQL khác nhau, nên một mapped statement không nhất thiết tương ứng đúng một nhóm batch.

## 15. Quy trình khi thêm hoặc sửa một nhánh

Một cách làm có thể áp dụng lặp lại:

1. Viết rõ ý nghĩa của đầu vào null, rỗng và giá trị có dữ liệu.
2. Xác định nhánh thêm/bỏ những thành phần nào: alias, toán tử, nhóm, placeholder, danh sách.
3. Tìm các nhánh khác phụ thuộc cùng thành phần hoặc phạm vi.
4. Chọn ca chỉ có nhánh mới, không có nhánh mới và ca tương tác rủi ro.
5. Quan sát SQL/BoundSql khi cần để chẩn đoán cấu trúc.
6. Xác nhận dữ liệu thực tế và những điều kiện phải luôn được giữ.
7. Cập nhật ma trận để người bảo trì biết hợp đồng nào đang được bảo vệ.

Nếu sửa một fragment dùng chung, cần xem những statement include nó trong các ngữ cảnh khác. Một fragment bắt đầu bằng AND phù hợp trong WHERE có sẵn chưa chắc phù hợp khi được đưa sang một nhóm hoặc mệnh đề khác.

Không cần lặp lại toàn bộ kiểm thử tốn kém khi thay đổi chỉ tác động một phạm vi đã rõ, nhưng phải bao phủ những phụ thuộc thực tế và các ca ranh giới mới do thay đổi tạo ra.

## 16. Bài tập thực hành

### Bài tập 1: lập ma trận bốn trạng thái

Một nhóm tìm kiếm có email hoặc tên. Viết bốn tổ hợp có/không, SQL mong muốn và dữ liệu giúp phân biệt OR với AND. Thêm một tài khoản tenant khác khớp tên để kiểm tra dấu ngoặc.

### Bài tập 2: danh sách rỗng

Thiết kế hai API khác nhau: bộ lọc id tùy chọn và lấy các id đã chọn. Chỉ ra cùng danh sách rỗng có thể cần hai hành vi khác nhau và viết các ca bảo vệ từng hợp đồng.

### Bài tập 3: UPDATE ba trường

Với email, tên và enabled, chọn tập ca giúp phát hiện dấu phẩy thừa, SET rỗng và false bị bỏ nhánh. Đọc lại cả trường thay đổi lẫn trường cần giữ nguyên.

### Bài tập 4: placeholder đủ nhưng dữ liệu sai

Một INSERT có hai cột chuỗi đã bị gắn nhầm hai giá trị. Hãy giải thích vì sao kiểm tra số tham số và số dòng tác động đều có thể vượt qua, rồi đề xuất ca đọc lại phát hiện lỗi.

### Bài tập 5: giảm số tổ hợp có chủ đích

Một truy vấn có tám bộ lọc độc lập và một nhóm OR ba trường. Hãy phân loại trạng thái, chọn các ranh giới và tương tác cần kiểm tra trực tiếp, rồi giải thích vì sao chỉ kiểm thử từng nhánh đơn lẻ chưa đủ.

## 17. Ghi nhớ

Mỗi tổ hợp nhánh tạo một hợp đồng SQL cần giữ đúng cấu trúc, tham số và ý nghĩa. Hãy kiểm tra cả trạng thái không có nhánh, nhánh đơn lẻ, ranh giới và những tương tác có thể làm thiếu/thừa thành phần.

BoundSql giúp quan sát hình dạng câu lệnh; kiểm thử qua Mapper và dữ liệu phân biệt xác nhận kết quả thực tế. Giữ điều kiện bắt buộc, chính sách null/rỗng và đơn vị truy vấn rõ ràng để tránh một statement hợp lệ nhưng làm sai yêu cầu.