# Tránh trừu tượng hóa SQL thành chuỗi include khó theo dõi

Trong MYBATIS, ứng dụng chủ động viết SQL và khai báo cách ánh xạ tham số, kết quả về đối tượng Java. `<sql>` và `<include>` giúp chia sẻ danh sách cột hoặc những điều kiện có cùng ý nghĩa. Nhưng nếu một statement chỉ còn một lời include, bên trong lại gọi nhiều tầng fragment khác, người bảo trì có thể phải đi qua nhiều nơi mới biết truy vấn đọc bảng nào, áp dụng phạm vi gì và có phân trang hay không.

Bài học thuộc chương **Tái sử dụng SQL**, tập trung vào ranh giới giữa tái sử dụng có ích và một chuỗi ghép cấu trúc khó đánh giá. Mục tiêu là giữ các quyết định quan trọng nhìn thấy được, chia sẻ đúng phần ổn định và kiểm chứng hành vi khi đơn giản hóa Mapper.

Những nguyên tắc này hỗ trợ Mapper, resultMap, SQL động, kiểm thử và tối ưu truy vấn trong ứng dụng Java hoặc Spring Boot. Chúng không yêu cầu loại bỏ include; chúng giúp dùng include ở nơi giảm được sự lặp mà vẫn đọc hiểu được SQL.

## 1. Mục tiêu

Sau bài học, bạn có thể:

- Nhận biết các phụ thuộc ngầm trong một chuỗi include.
- Quyết định phần nào nên nằm trực tiếp tại statement.
- Chọn fragment có hợp đồng đủ rõ và có nơi dùng thực tế.
- Phân biệt cấu trúc source XML với SQL thật được cơ sở dữ liệu thực thi.
- Đơn giản hóa một Mapper mà vẫn giữ tham số, nhãn cột và ý nghĩa truy vấn.
- Kiểm tra những nơi phụ thuộc khi sửa fragment chung.

## 2. Tái sử dụng cần giảm chi phí hiểu và sửa

Một fragment danh sách cột dùng ở ba truy vấn có thể giúp cập nhật hợp đồng kết quả nhất quán. Một nhóm bộ lọc dùng ở danh sách và câu đếm có thể tránh sửa lệch điều kiện.

Ngược lại, tách FROM, WHERE, tên bảng, alias và từng dấu phân cách sang các fragment nhỏ chưa chắc tạo được những phần có ý nghĩa độc lập. Nó có thể chỉ chuyển vài dòng SQL từ nơi dễ thấy sang những nơi khác.

Hai câu hỏi cần xem cùng nhau:

```text
Có tránh được việc duy trì cùng một quy tắc ở nhiều nơi không?
Người đọc có còn hiểu statement và phạm vi thay đổi một cách trực tiếp không?
```

Số dòng XML trùng nhau không phải chỉ số duy nhất. Một Mapper ngắn ở bề mặt nhưng cần mở nhiều tầng để hiểu có thể khó bảo trì hơn một Mapper dài hơn một chút với cấu trúc rõ.

Không có một số tầng include tối đa đúng cho mọi dự án. Độ sâu là tín hiệu để xem xét, còn vấn đề thực sự là những quyết định và phụ thuộc nào đang bị giấu.

## 3. Ví dụ một chuỗi include đã phát triển quá xa

Giả sử cấu hình có những fragment như sau:

```xml
<sql id="productProjection">
    p.id,
    p.sku,
    p.product_name,
    p.price
</sql>

<sql id="productSelectAndFrom">
    SELECT <include refid="productProjection" />
    FROM product p
</sql>

<sql id="productReadScope">
    AND p.tenant_id = #{tenantId}
    AND p.deleted_at IS NULL
</sql>

<sql id="productOptionalFilters">
    <if test="filter != null and filter.status != null">
        AND p.status = #{filter.status}
    </if>
    <if test="filter != null and filter.minPrice != null">
        AND p.price &gt;= #{filter.minPrice}
    </if>
</sql>

<sql id="productAllConditions">
    <include refid="productReadScope" />
    <include refid="productOptionalFilters" />
</sql>

<sql id="productWhere">
    <where>
        <include refid="productAllConditions" />
    </where>
</sql>

<sql id="productSearchCore">
    <include refid="productSelectAndFrom" />
    <include refid="productWhere" />
</sql>

<sql id="productSearchTail">
    ORDER BY p.id
    LIMIT #{limit}
    OFFSET #{offset}
</sql>

<sql id="productSearchStatement">
    <include refid="productSearchCore" />
    <include refid="productSearchTail" />
</sql>

<select id="searchPage" resultMap="productSummaryMap">
    <include refid="productSearchStatement" />
</select>
```

Đây là một trích đoạn mô tả cách tổ chức, giả định có namespace và resultMap phù hợp. Nhiều fragment có thể được tạo dần vì những nhu cầu ban đầu có vẻ hợp lý, nhưng kết quả là một statement không còn công bố những quyết định chính ngay tại nơi sử dụng.

Muốn sửa câu đếm, người đọc có thể phải tự tìm một mức đủ thấp để tái sử dụng phần lọc mà không kéo theo SELECT, ORDER BY hoặc LIMIT. Muốn kiểm tra tenant, phải đi từ statement qua nhiều tầng mới tới `productReadScope`.

Đường đi phụ thuộc:

```text
searchPage
    → productSearchStatement
        → productSearchCore
            → productSelectAndFrom
                → productProjection
            → productWhere
                → productAllConditions
                    → productReadScope
                    → productOptionalFilters
        → productSearchTail
```

Vấn đề không nằm ở việc SQL nhất định sai. Nó có thể chạy đúng, nhưng những thay đổi và đánh giá thông thường phải lần theo quá nhiều chi tiết ghép văn bản.

## 4. Những phụ thuộc ngầm trong ví dụ

| Phụ thuộc | Nó đang được giữ ở đâu? | Rủi ro khi sửa |
| --- | --- | --- |
| Alias `p` | FROM ở một fragment, điều kiện ở fragment khác | Đổi alias một nơi làm những nơi khác không hợp lệ |
| Phạm vi tenant | Fragment sâu bên trong | Statement mới có thể chọn nhầm mức include và bỏ phạm vi |
| Xóa mềm | Cùng read scope | Truy vấn phục hồi có thể phải thêm ngoại lệ khó thấy |
| `filter` có tên cụ thể | Các if trong fragment | Một Mapper khác dùng tên criteria không tương thích |
| Limit/offset | Tail | Câu đếm hoặc export có thể vô tình nhận phân trang |
| Nhãn kết quả | Projection và resultMap | Sửa danh sách cột ảnh hưởng đối tượng nhận ở nơi khác |
| WHERE/AND | Nhiều cấp ghép | Di chuyển fragment có thể tạo WHERE kép hoặc thiếu từ khóa |

Một tên tổng quát như `productSearchStatement` không giúp người đọc biết những phụ thuộc nào được đưa vào. Nếu muốn dùng lại chỉ một phần, phải hiểu cấu trúc nội bộ nhiều hơn mức một hợp đồng tái sử dụng nên yêu cầu.

## 5. Bắt đầu đơn giản hóa từ hợp đồng truy vấn

Trước khi gộp hay xóa fragment, hãy mô tả statement cần làm gì:

```text
searchPage:
    Đọc sản phẩm của tenant được chỉ định.
    Loại sản phẩm đã xóa mềm.
    Lọc status và minPrice nếu được cung cấp.
    Trả ProductSummary.
    Sắp theo id tăng, áp dụng limit/offset.

countMatching:
    Đếm cùng tập sản phẩm phù hợp trước phân trang.
    Không cần danh sách cột DTO hoặc phần sắp xếp.
```

Từ hai hợp đồng này, phần chia sẻ thực tế là những điều kiện tìm kiếm cùng ý nghĩa. Cấu trúc SELECT và cách kết thúc của mỗi statement có thể được giữ ngay tại statement.

Nếu một phạm vi tenant/xóa mềm được nhiều nhóm truy vấn chủ động chia sẻ, có thể giữ một fragment có tên rõ cho phạm vi đó. Trong ví dụ sau, hai điều kiện ngắn được viết trực tiếp để người đọc nhìn thấy ngay những ràng buộc bắt buộc.

Đây là một lựa chọn về tổ chức, không phải quy tắc rằng điều kiện tenant tuyệt đối không được dùng chung.

## 6. Một cách tổ chức lại có thể đọc trực tiếp

### 6.1. Schema minh họa

Các câu SQL phân trang bên dưới dùng cú pháp PostgreSQL. Cần điều chỉnh dialect nếu dự án sử dụng hệ quản trị khác.

```sql
CREATE TABLE product (
    id BIGINT PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    sku VARCHAR(80) NOT NULL,
    product_name VARCHAR(200) NOT NULL,
    status VARCHAR(20) NOT NULL,
    price DECIMAL(12, 2) NOT NULL,
    deleted_at TIMESTAMP,
    UNIQUE (tenant_id, sku)
);
```

### 6.2. Bộ lọc và kiểu kết quả

```java
package com.example.catalog;

import java.math.BigDecimal;

public class ProductFilter {
    private String status;
    private BigDecimal minPrice;

    public String getStatus() { return status; }
    public void setStatus(String status) { this.status = status; }

    public BigDecimal getMinPrice() { return minPrice; }
    public void setMinPrice(BigDecimal minPrice) {
        this.minPrice = minPrice;
    }
}
```

```java
package com.example.catalog;

import java.math.BigDecimal;

public class ProductSummary {
    private Long id;
    private String sku;
    private String name;
    private BigDecimal price;

    public Long getId() { return id; }
    public void setId(Long id) { this.id = id; }

    public String getSku() { return sku; }
    public void setSku(String sku) { this.sku = sku; }

    public String getName() { return name; }
    public void setName(String name) { this.name = name; }

    public BigDecimal getPrice() { return price; }
    public void setPrice(BigDecimal price) { this.price = price; }
}
```

### 6.3. Mapper interface

```java
package com.example.catalog;

import java.util.List;
import org.apache.ibatis.annotations.Param;

public interface ProductQueryMapper {
    List<ProductSummary> searchPage(
        @Param("tenantId") Long tenantId,
        @Param("filter") ProductFilter filter,
        @Param("limit") int limit,
        @Param("offset") long offset
    );

    long countMatching(
        @Param("tenantId") Long tenantId,
        @Param("filter") ProductFilter filter
    );
}
```

### 6.4. Mapper XML đầy đủ

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
    PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
    "https://mybatis.org/dtd/mybatis-3-mapper.dtd">

<mapper namespace="com.example.catalog.ProductQueryMapper">

    <sql id="optionalProductSearchConditions">
        <if test="filter != null and filter.status != null">
            AND p.status = #{filter.status}
        </if>
        <if test="filter != null and filter.minPrice != null">
            AND p.price &gt;= #{filter.minPrice}
        </if>
    </sql>

    <resultMap id="productSummaryMap"
               type="com.example.catalog.ProductSummary"
               autoMapping="false">
        <id property="id" column="id" />
        <result property="sku" column="sku" />
        <result property="name" column="product_name" />
        <result property="price" column="price" />
    </resultMap>

    <select id="searchPage" resultMap="productSummaryMap">
        SELECT
            p.id,
            p.sku,
            p.product_name,
            p.price
        FROM product p
        WHERE p.tenant_id = #{tenantId}
          AND p.deleted_at IS NULL
        <include refid="optionalProductSearchConditions" />
        ORDER BY p.id
        LIMIT #{limit}
        OFFSET #{offset}
    </select>

    <select id="countMatching" resultType="java.lang.Long">
        SELECT COUNT(*)
        FROM product p
        WHERE p.tenant_id = #{tenantId}
          AND p.deleted_at IS NULL
        <include refid="optionalProductSearchConditions" />
    </select>

</mapper>
```

Khi mở `searchPage`, có thể thấy nguồn dữ liệu, phạm vi bắt buộc, kiểu kết quả, sắp xếp và phân trang. Khi mở `countMatching`, có thể thấy câu đếm không bị kéo theo một projection hoặc tail của danh sách.

Fragment còn lại có hợp đồng nhỏ:

```text
Alias p đã được khai báo.
Tham số filter có cùng tên ở các nơi sử dụng và có thể null.
Chỉ thêm những điều kiện AND tùy chọn.
Không sở hữu WHERE, JOIN, ORDER BY hoặc giới hạn.
```

Lớp dịch vụ vẫn phải xác nhận tenant hợp lệ và có quyền truy cập, limit dương trong phạm vi được hỗ trợ, offset không âm và các giá trị bộ lọc hợp lệ. Include không thực hiện validation hoặc phân quyền thay ứng dụng.

## 7. Những phần nào đáng giữ lại dưới dạng fragment?

Một bảng quyết định theo mục đích:

| Phần SQL | Khi chia sẻ có ích | Khi nên giữ trực tiếp |
| --- | --- | --- |
| Danh sách cột | Nhiều truy vấn cùng hợp đồng kết quả | Chỉ dùng một lần hoặc projection rất khác nhau |
| Nhóm điều kiện tìm kiếm | Danh sách và count thật sự lọc cùng tập | Mỗi use case có nhiều ngoại lệ riêng |
| Một quy tắc phạm vi | Nhiều statement chủ động áp dụng cùng chính sách | Tách ra khiến một điều kiện riêng ngắn khó thấy hơn |
| JOIN một quan hệ | Cùng ý nghĩa, cardinality và alias ổn định | Những nơi dùng có ON/WHERE hoặc mục tiêu giữ cha khác nhau |
| ORDER BY | Một thứ tự dùng chung đã có hợp đồng rõ | Tách ra chỉ để giảm vài từ khóa hoặc làm count nhận nhầm |
| Toàn bộ SELECT | Có một nhu cầu tổ chức rất rõ và vẫn dễ lần theo | Bọc một statement duy nhất qua nhiều tầng không thêm ý nghĩa |

Không yêu cầu phải có một số nơi dùng tối thiểu cố định mới được tách. Tuy nhiên, một fragment được tạo cho “có thể cần về sau” cần được đánh giá theo lợi ích hiện tại, không chỉ theo giả định về khả năng mở rộng.

## 8. Fragment nên có một vai trò ngữ pháp rõ ràng

Một fragment cần được nhận diện như một trong những dạng:

```text
Danh sách cột không có dấu phẩy cuối.
Những điều kiện bắt đầu bằng AND, đặt trong WHERE đã có.
Một nhóm OR đã giữ đủ dấu ngoặc.
Một JOIN hoàn chỉnh với alias được công bố.
```

Nếu cùng fragment lúc chứa WHERE, lúc chỉ chứa AND, lúc tự thêm ORDER BY tùy theo nhiều cờ, statement bên ngoài phải biết quá nhiều chi tiết để ghép đúng.

Quy tắc hữu ích:

- Thành phần nào tạo dấu mở ngoặc nên chịu trách nhiệm giữ nhóm đó hợp lệ.
- Statement hoặc wrapper cụ thể nên sở hữu từ khóa WHERE/SET theo hợp đồng.
- Dấu phẩy giữa các fragment projection cần có chủ sở hữu rõ.
- Phạm vi alias được dùng phải được công bố.
- Tham số bắt buộc không được trở thành tùy chọn chỉ để fragment “dùng được nhiều nơi”.

Các quy tắc này làm một fragment giống một phần có hợp đồng, thay vì một mảnh chuỗi chỉ ghép đúng khi đặt vào một vị trí tình cờ.

## 9. Quá nhiều thuộc tính cấu trúc cũng là một dấu hiệu

Một fragment tổng quát có thể bắt đầu bằng hai thuộc tính alias và prefix, rồi dần nhận thêm tên bảng, danh sách cột, toán tử, kiểu join và đuôi câu lệnh.

Ví dụ khái quát:

```xml
<include refid="genericQuery">
    <property name="source" value="..." />
    <property name="projection" value="..." />
    <property name="joinPart" value="..." />
    <property name="conditionPart" value="..." />
    <property name="tail" value="..." />
</include>
```

Đây không phải cấu hình hoàn chỉnh để chạy. Nó cho thấy nơi gọi phải cung cấp gần như toàn bộ cấu trúc SQL dưới dạng những thuộc tính văn bản.

Nếu người đọc phải mở fragment để biết các chuỗi sẽ được nối ở đâu, rồi quay lại nơi gọi để hiểu từng chuỗi, cơ chế tổng quát có thể đang làm việc đọc SQL khó hơn.

Thuộc tính tĩnh cho alias hoặc tiền tố nhãn có thể rất hữu ích khi nhu cầu rõ ràng. Giữ tập thuộc tính nhỏ, có ý nghĩa và đến từ cấu hình kiểm soát. Dữ liệu của lần gọi Mapper tiếp tục dùng `#{...}`.

Không chuyển các thuộc tính cấu trúc này thành những chuỗi tùy ý từ request chỉ để tránh viết các truy vấn riêng. Việc đó thay đổi cả hợp đồng và cách tạo SQL.

## 10. Đặt tên theo ý nghĩa và ngữ cảnh

Những tên dễ hiểu:

```text
optionalProductSearchConditions
visibleProductColumns
orderLineColumns
customerJoinForOrderSummary
```

Tên cần phản ánh đúng nội dung thực tế. `visibleProductColumns` chỉ nên mô tả projection, không bí mật kèm một điều kiện xóa mềm vì chữ visible có vẻ bao quát được cả hai.

Những tên mơ hồ:

```text
aPart
commonSql
baseQuery2
queryBody
allConditions
```

có thể làm người đọc khó biết fragment sở hữu quyết định nào.

Dùng comment ngắn để công bố một phụ thuộc không thể hiện qua tên, chẳng hạn “yêu cầu alias p và tham số filter”. Không bù một cấu trúc quá khó hiểu bằng một trang comment mà mỗi lần sửa lại dễ bị lệch khỏi SQL.

Nếu một fragment phục vụ nhiều Mapper, cần nơi sở hữu và phạm vi sử dụng rõ. Một kho fragment chung cho toàn hệ thống dễ làm thay đổi nhỏ ở một use case ảnh hưởng nhiều nhóm truy vấn không cùng hợp đồng.

## 11. Include không tạo thêm một truy vấn cơ sở dữ liệu

Một chuỗi include là cách tổ chức source SQL trong cấu hình. MyBatis mở rộng fragment để xây dựng statement; cơ sở dữ liệu nhận câu SQL được tạo, không thực thi mỗi include như một lượt gọi riêng.

Vì vậy:

```text
10 include trong một statement
không có nghĩa
10 lượt truy vấn JDBC.
```

Đơn giản hóa include chủ yếu cải thiện khả năng đọc, đánh giá và thay đổi. Nếu SQL cuối cùng, giá trị tham số và cấu hình thực thi vẫn giống nhau, không nên hứa hẹn tốc độ truy vấn tăng chỉ vì XML có ít fragment hơn.

Hiệu năng cần được xem ở SQL thật: JOIN, projection, điều kiện, index, kế hoạch thực thi, số hàng và số statement thực tế.

Cũng cần phân biệt include với nested select trong resultMap. Một association dùng statement khác có thể phát sinh truy vấn bổ sung; đó là cơ chế lấy dữ liệu quan hệ, khác với việc ghép fragment cấu hình.

## 12. Không cần dùng một fragment cho những hợp đồng khác nhau

Một vài khác biệt cần hiện rõ:

### 12.1. Danh sách và count

Có thể dùng chung bộ lọc, nhưng count không cần cùng projection, sắp xếp hoặc giới hạn. Khi có join một–nhiều, còn phải chọn đúng đơn vị đếm; dùng chung WHERE chưa bảo đảm `COUNT(*)` là số cha.

### 12.2. Danh sách và export

Cùng điều kiện lọc không có nghĩa cùng giới hạn trang hoặc cùng các cột. Một fragment tail chứa LIMIT có thể vô tình cắt dữ liệu export.

### 12.3. Đọc thông thường và phục hồi xóa mềm

Một truy vấn cần loại bản ghi đã xóa, truy vấn khác có thể cần tìm chính những bản ghi đó. Nếu fragment chung liên tục nhận cờ để đảo chính sách, các statement riêng có thể dễ hiểu hơn.

### 12.4. Đọc và ghi

Bộ lọc tìm kiếm cho phép mọi trường tùy chọn vắng mặt không tự trở thành phạm vi an toàn cho UPDATE/DELETE những dòng được chọn. Điều kiện khóa, version, danh sách rỗng và quyền ghi cần hợp đồng riêng.

### 12.5. JOIN ở những vị trí khác nhau

Một điều kiện dùng trong ON của LEFT JOIN có thể giữ cha, còn cùng biểu thức ở WHERE có thể loại cha. Không đưa chúng vào một fragment chung chỉ vì chuỗi điều kiện giống nhau.

Những khác biệt này không phải trở ngại cần che đi bằng nhiều cờ cấu hình. Chúng là quy tắc của truy vấn cần được đọc thấy và kiểm tra.

## 13. Cách đơn giản hóa một Mapper hiện hữu

Khi thực hiện trong một dự án, có thể đi theo từng bước nhỏ:

1. Liệt kê các statement, kiểu kết quả và các fragment mà chúng tham chiếu.
2. Vẽ đường phụ thuộc đủ để thấy những tầng chỉ bọc lại nội dung.
3. Viết hợp đồng ngắn cho từng statement: nguồn, phạm vi, bộ lọc, thứ tự, giới hạn.
4. Giữ lại những fragment có cùng ý nghĩa ở nhiều nơi.
5. Đưa các wrapper chỉ chuyển tiếp hoặc cấu trúc riêng về gần statement sở hữu.
6. Giữ nguyên tên tham số, nhãn kết quả và chính sách null/rỗng trong lần thay đổi cấu trúc.
7. Kiểm chứng các statement bị ảnh hưởng rồi mới thay đổi thêm hành vi nếu có yêu cầu.

Đừng vừa tháo chuỗi include, đổi điều kiện nghiệp vụ, đổi DTO và thay chiến lược phân trang trong một lần sửa mà không có lý do rõ. Nếu hành vi thay đổi, cần mô tả và kiểm tra thay đổi đó một cách riêng biệt để người đọc biết kết quả mong muốn là gì.

Khi xóa một fragment trong dự án, cần xác nhận không còn tham chiếu ở namespace khác hoặc các include lồng nhau. Tên fragment có thể được dùng qua refid đầy đủ gồm namespace; nhìn trong một file chưa chắc đã thấy mọi nơi phụ thuộc.

Đây là quy trình thực hành cho người học, không phải yêu cầu phải sửa mọi Mapper hiện hữu chỉ vì nó có nhiều include.

## 14. Kiểm chứng hành vi sau khi thay đổi tổ chức

Các ví dụ kiểm tra dưới đây giả định ứng dụng có schema, fixture và framework kiểm thử phù hợp.

### 14.1. Chọn dữ liệu làm lộ phạm vi bị mất

```sql
INSERT INTO product (
    id, tenant_id, sku, product_name, status, price, deleted_at
)
VALUES (10, 7, 'KB-001', 'Bàn phím', 'ACTIVE', 100, NULL);

INSERT INTO product (
    id, tenant_id, sku, product_name, status, price, deleted_at
)
VALUES (20, 7, 'MS-001', 'Chuột', 'INACTIVE', 200, NULL);

INSERT INTO product (
    id, tenant_id, sku, product_name, status, price, deleted_at
)
VALUES (
    30, 7, 'CB-001', 'Cáp', 'ACTIVE', 300,
    TIMESTAMP '2026-01-01 09:00:00'
);

INSERT INTO product (
    id, tenant_id, sku, product_name, status, price, deleted_at
)
VALUES (40, 8, 'KB-001', 'Bàn phím khác tenant', 'ACTIVE', 100, NULL);
```

Các dòng đã xóa mềm và khác tenant cần tồn tại trong fixture để một lần bỏ mất phạm vi có thể bị phát hiện.

### 14.2. Không có bộ lọc tùy chọn

```java
List<ProductSummary> items = mapper.searchPage(7L, null, 10, 0L);
long total = mapper.countMatching(7L, null);

assertEquals(2, items.size());
assertEquals(Long.valueOf(10L), items.get(0).getId());
assertEquals(Long.valueOf(20L), items.get(1).getId());
assertEquals(2L, total);
```

### 14.3. Có bộ lọc và có giới hạn trang

```java
ProductFilter filter = new ProductFilter();
filter.setStatus("ACTIVE");
filter.setMinPrice(new java.math.BigDecimal("100"));

List<ProductSummary> items = mapper.searchPage(7L, filter, 1, 0L);
long total = mapper.countMatching(7L, filter);

assertEquals(1, items.size());
assertEquals(Long.valueOf(10L), items.get(0).getId());
assertEquals("Bàn phím", items.get(0).getName());
assertEquals(1L, total);
```

Cần có thêm ca không lọc nhưng page size 1 để xác nhận count vẫn bằng 2, còn danh sách chỉ có một phần tử. Kỳ vọng theo vị trí dựa vào ORDER BY của ví dụ.

### 14.4. Những thứ cần đối chiếu

| Khía cạnh | Cần bảo toàn nếu chỉ đổi cách tổ chức XML |
| --- | --- |
| Tham số | Tên, kiểu, đường dẫn và thứ tự liên kết có ý nghĩa |
| SQL | Nguồn dữ liệu, điều kiện, nhóm logic, sắp xếp và giới hạn |
| Kết quả | Nhãn cột, kiểu phần tử, giá trị và số lượng |
| Null/rỗng | Các trường hợp bỏ lọc, trả rỗng hoặc từ chối đầu vào |
| Phạm vi | Tenant, xóa mềm, quyền truy cập theo thiết kế |
| Nơi phụ thuộc | Các statement dùng chung fragment, gồm count/export nếu có |

Có thể quan sát BoundSql để xem câu lệnh sau mở rộng. SQL cùng số placeholder chưa chứng minh mọi giá trị được đặt đúng chỗ; kiểm tra dữ liệu thực tế vẫn cần thiết.

Nếu so sánh cách tổ chức trước và sau, dùng fixture và trạng thái dữ liệu được kiểm soát. Hai lần truy vấn trên dữ liệu đang thay đổi đồng thời có thể khác kết quả vì thời điểm đọc, không phải vì include.

Không viết lại thuật toán include trong kiểm thử để xác nhận MyBatis đã mở rộng đúng. Ưu tiên quan sát đúng cấu hình được nạp và gọi Mapper thật qua driver của môi trường cần kiểm chứng.

## 15. Những dấu hiệu cần dừng và xem lại cấu trúc

| Dấu hiệu | Câu hỏi cần đặt ra |
| --- | --- |
| Statement chỉ còn một include tổng | Những quyết định nào đang không còn thấy ở nơi sở hữu? |
| Một fragment chỉ include một fragment khác | Tầng này có hợp đồng hoặc trách nhiệm thực tế không? |
| Đổi alias cần sửa nhiều nơi xa nhau | Có nên cố định alias hoặc công bố một thuộc tính tĩnh nhỏ? |
| Mỗi use case thêm một cờ vào fragment | Những use case có còn thật sự cùng hợp đồng không? |
| Count phải tìm một tầng đặc biệt để tránh tail | Phần lọc và phần hình dạng đã bị trộn chưa? |
| Chỉ một nơi dùng nhưng có nhiều property | Có thể viết trực tiếp để dễ đọc hơn không? |
| Một fragment xuất hiện ở cả đọc và xóa | Chính sách null/rỗng và phạm vi ghi có đúng không? |
| Sửa một dòng gây ảnh hưởng khó liệt kê | Phạm vi dùng chung và chủ sở hữu có rõ không? |
| Khó xem SQL dù đã biết nghiệp vụ | Đang giảm lặp hay chỉ tăng số bước ghép? |

Không cần xóa một fragment chỉ vì nó trùng một dấu hiệu. Hãy đánh giá lợi ích tái sử dụng so với chi phí hiểu và phạm vi thay đổi của chính fragment đó.

## 16. Bài tập thực hành

### Bài tập 1: vẽ phụ thuộc

Chọn một statement có nhiều tầng include trong ví dụ đầu bài. Vẽ các nút và đường tham chiếu, đánh dấu nơi sở hữu SELECT, FROM, phạm vi bắt buộc, bộ lọc và giới hạn. Chỉ ra tầng nào chỉ chuyển tiếp nội dung.

### Bài tập 2: thiết kế lại danh sách và count

Viết một Mapper danh sách phòng ban và câu đếm. Giữ những điều kiện thật sự dùng chung trong một fragment có tên rõ, còn projection, thứ tự và giới hạn ở statement phù hợp. Nêu những hợp đồng alias/tham số mà fragment yêu cầu.

### Bài tập 3: đánh giá một fragment tổng quát

Một include nhận table, projection, joins, conditions và tail dưới dạng property. Hãy chọn một use case cụ thể và so sánh việc đọc cấu hình đó với một SQL trực tiếp có một hoặc hai fragment hẹp.

### Bài tập 4: bảo toàn hành vi

Tạo fixture có bản ghi tenant khác, bản ghi xóa mềm, nhiều trạng thái và giá ở biên. Lập những kỳ vọng cần giữ khi đơn giản hóa chuỗi include, bao gồm cả count và trang rỗng.

### Bài tập 5: phân biệt hiệu năng và cấu trúc source

Hai Mapper có số tầng include khác nhau nhưng tạo cùng SQL và tham số. Giải thích vì sao số include chưa cho biết số truy vấn hoặc tốc độ cơ sở dữ liệu. Xác định những dữ liệu thực thi cần quan sát nếu có một vấn đề hiệu năng thật.

## 17. Ghi nhớ

Include có ích khi nó chia sẻ một phần SQL có ý nghĩa ổn định và hợp đồng dễ hiểu. Một chuỗi include chỉ chuyển tiếp cấu trúc có thể làm mất khả năng nhìn trực tiếp nguồn dữ liệu, phạm vi và hình dạng của statement.

Giữ những quyết định riêng của truy vấn ở gần nơi sở hữu, tách phần dùng chung đủ nhỏ và công bố phụ thuộc alias/tham số. Khi thay đổi cách tổ chức, kiểm chứng SQL mở rộng cùng kết quả thực tế để khả năng bảo trì được cải thiện mà hợp đồng dữ liệu vẫn rõ ràng.