# Tái sử dụng điều kiện mà không che mất quy tắc truy vấn

Trong MYBATIS, ứng dụng chủ động viết SQL và khai báo cách ánh xạ tham số, kết quả về Java. Khi một màn hình có truy vấn danh sách và truy vấn đếm, hoặc nhiều thao tác đọc cùng áp dụng một phạm vi dữ liệu, việc lặp lại điều kiện dễ dẫn đến sửa một nơi nhưng bỏ sót nơi khác. Fragment `<sql>` và `<include>` giúp chia sẻ những phần đó.

Tuy nhiên, tái sử dụng không chỉ là chuyển một chuỗi `WHERE` sang nơi khác. Nếu fragment giấu điều kiện bắt buộc, phụ thuộc alias, tự thêm JOIN hoặc mang các nhánh đặc biệt của nhiều use case, người đọc có thể không còn hiểu một statement thực sự chọn dữ liệu nào.

Bài học thuộc chương **Tái sử dụng SQL**, tập trung vào cách chia sẻ điều kiện mà vẫn giữ quy tắc truy vấn nhìn thấy được. Nội dung kết nối SQL động, Mapper, resultMap, kiểm thử và tối ưu truy vấn, áp dụng khi dùng SqlSession trực tiếp hoặc tích hợp Spring Boot.

## 1. Mục tiêu

Sau bài học, bạn có thể:

- Phân biệt phạm vi bắt buộc, bộ lọc tùy chọn và điều kiện riêng của từng thao tác.
- Xác định hợp đồng của một fragment điều kiện.
- Dùng chung điều kiện giữa danh sách và câu đếm mà không trộn sắp xếp/phân trang.
- Giữ alias, tham số và nhóm AND/OR rõ ràng.
- Nhận biết khi cùng biểu thức cần ý nghĩa khác nhau ở WHERE hoặc ON.
- Kiểm chứng những statement phụ thuộc khi sửa fragment chung.

## 2. Cùng vài dòng SQL chưa chắc cùng một quy tắc

Hai câu truy vấn đều có:

```sql
status = ?
```

nhưng một câu lọc trạng thái sản phẩm, câu kia lọc trạng thái đơn hàng. Chúng giống cú pháp mà không nhất thiết có cùng hợp đồng tham số, tập giá trị hoặc ý nghĩa nghiệp vụ.

Một ranh giới tái sử dụng có ích thường gắn với một quy tắc có thể đặt tên:

```text
Phạm vi sản phẩm trong tenant.
Chỉ những sản phẩm chưa xóa mềm.
Các bộ lọc của tìm kiếm danh mục sản phẩm.
Đơn hàng có ít nhất một dòng phù hợp.
```

Tên như `commonWhere`, `condition1` hoặc `allFilters` không cho biết những quy tắc nào đang được áp dụng. Khi cần mở fragment mới biết truy vấn có bỏ sản phẩm xóa mềm hay không, tên tốt giúp người đọc biết nơi cần kiểm tra; một tên mơ hồ dễ làm phụ thuộc đó bị bỏ qua.

Tái sử dụng nên dựa trên ý nghĩa và phạm vi ổn định, không chỉ dựa trên những dòng văn bản trùng nhau.

## 3. Phân loại điều kiện trước khi chia fragment

| Nhóm điều kiện | Ví dụ | Cách xử lý cần có |
| --- | --- | --- |
| Phạm vi bắt buộc | `tenant_id = #{tenantId}` | Không biến thành tùy chọn khi đầu vào thiếu |
| Chính sách hiển thị của một nhóm truy vấn | `deleted_at IS NULL` | Đặt tên rõ và dùng ở đúng các thao tác |
| Bộ lọc tùy chọn | trạng thái, giá, từ khóa | Có hợp đồng null/rỗng và tham số riêng |
| Điều kiện riêng | id cần đọc, phiên bản khi cập nhật | Thường nằm rõ tại statement sở hữu thao tác |
| Hình dạng kết quả | sắp xếp, giới hạn, tổng hợp | Không nhét vào fragment lọc dùng chung chỉ vì tiện |

Một điều kiện như xóa mềm có thể bắt buộc với truy vấn công khai nhưng không áp dụng cho màn hình phục hồi. Không gọi nó là quy tắc chung của mọi truy vấn nếu thực tế có các nhóm hợp đồng khác nhau.

## 4. Ví dụ hoàn chỉnh: tìm kiếm và đếm sản phẩm

### 4.1. Schema và hợp đồng

Ví dụ dùng cú pháp phân trang PostgreSQL để giữ phần SQL cụ thể. Với hệ quản trị khác, điều chỉnh phần giới hạn theo dialect tương ứng.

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

Các quy tắc của nhóm truy vấn danh sách này:

```text
Luôn ở trong một tenant được phép truy cập.
Không lấy sản phẩm đã xóa mềm.
Có thể lọc status, giá tối thiểu và một chuỗi text.
Text khớp chính xác SKU hoặc tên sản phẩm.
Filter null nghĩa là không có bộ lọc tùy chọn.
Danh sách có thứ tự id tăng và có giới hạn/offset.
Câu đếm đếm toàn bộ sản phẩm phù hợp, không áp dụng giới hạn trang.
```

Chuỗi trắng được chuẩn hóa hoặc từ chối trước Mapper. `text` trong ví dụ dùng so sánh bằng để tập trung vào hợp đồng tái sử dụng; nếu thay bằng LIKE, cần định nghĩa thêm mẫu và quy tắc wildcard.

### 4.2. Đối tượng bộ lọc

```java
package com.example.catalog;

import java.math.BigDecimal;

public class ProductSearchFilter {
    private String status;
    private String text;
    private BigDecimal minPrice;

    public String getStatus() { return status; }
    public void setStatus(String status) { this.status = status; }

    public String getText() { return text; }
    public void setText(String text) { this.text = text; }

    public BigDecimal getMinPrice() { return minPrice; }
    public void setMinPrice(BigDecimal minPrice) {
        this.minPrice = minPrice;
    }
}
```

### 4.3. Đối tượng phần tử danh sách

```java
package com.example.catalog;

import java.math.BigDecimal;

public class ProductSummary {
    private Long id;
    private String sku;
    private String name;
    private String status;
    private BigDecimal price;

    public Long getId() { return id; }
    public void setId(Long id) { this.id = id; }

    public String getSku() { return sku; }
    public void setSku(String sku) { this.sku = sku; }

    public String getName() { return name; }
    public void setName(String name) { this.name = name; }

    public String getStatus() { return status; }
    public void setStatus(String status) { this.status = status; }

    public BigDecimal getPrice() { return price; }
    public void setPrice(BigDecimal price) { this.price = price; }
}
```

### 4.4. Mapper interface

```java
package com.example.catalog;

import java.util.List;
import org.apache.ibatis.annotations.Param;

public interface ProductQueryMapper {
    List<ProductSummary> search(
        @Param("tenantId") Long tenantId,
        @Param("filter") ProductSearchFilter filter,
        @Param("limit") int limit,
        @Param("offset") long offset
    );

    long countMatching(
        @Param("tenantId") Long tenantId,
        @Param("filter") ProductSearchFilter filter
    );
}
```

Danh sách và câu đếm nhận cùng tên tham số của bộ lọc. Limit và offset chỉ thuộc phương thức danh sách, không là những dữ liệu mà fragment lọc được phép đòi hỏi.

### 4.5. Mapper XML

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
    PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
    "https://mybatis.org/dtd/mybatis-3-mapper.dtd">

<mapper namespace="com.example.catalog.ProductQueryMapper">

    <sql id="productTenantScope">
        AND p.tenant_id = #{tenantId}
    </sql>

    <sql id="productNotDeletedCondition">
        AND p.deleted_at IS NULL
    </sql>

    <sql id="productSearchConditions">
        <if test="filter != null and filter.status != null">
            AND p.status = #{filter.status}
        </if>

        <if test="filter != null and filter.text != null">
            AND (
                p.sku = #{filter.text}
                OR p.product_name = #{filter.text}
            )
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
        <result property="status" column="status" />
        <result property="price" column="price" />
    </resultMap>

    <select id="search" resultMap="productSummaryMap">
        SELECT
            p.id,
            p.sku,
            p.product_name,
            p.status,
            p.price
        FROM product p
        <where>
            <include refid="productTenantScope" />
            <include refid="productNotDeletedCondition" />
            <include refid="productSearchConditions" />
        </where>
        ORDER BY p.id
        LIMIT #{limit}
        OFFSET #{offset}
    </select>

    <select id="countMatching" resultType="java.lang.Long">
        SELECT COUNT(*)
        FROM product p
        <where>
            <include refid="productTenantScope" />
            <include refid="productNotDeletedCondition" />
            <include refid="productSearchConditions" />
        </where>
    </select>

</mapper>
```

Ngay tại mỗi statement, người đọc thấy ba quyết định được áp dụng: phạm vi tenant, bỏ xóa mềm và bộ lọc tìm kiếm. Phần sắp xếp/giới hạn chỉ có ở danh sách, còn cách đếm vẫn nhìn thấy trong câu đếm.

Các fragment ngắn trong ví dụ phục vụ những nơi đã có nhu cầu chia sẻ. Nếu một quy tắc chỉ dùng một lần và việc tách không giúp hiểu thêm, có thể giữ trực tiếp tại statement.

## 5. Hợp đồng của fragment cần nói rõ phần nó sở hữu

Ví dụ `productSearchConditions` có hợp đồng:

```text
Ngữ cảnh:
    Alias p đã có trong FROM hoặc JOIN.
    Tham số filter có tên đúng và có thể null.

Nội dung:
    Chỉ tạo các điều kiện tùy chọn nối bằng AND.
    Một nhóm text tự giữ ngoặc OR của nó.

Không sở hữu:
    WHERE bên ngoài.
    Phạm vi tenant.
    Quy tắc bỏ xóa mềm.
    ORDER BY, LIMIT, OFFSET.
    Danh sách cột trả về hoặc resultMap.
```

Các fragment scope trong ví dụ cũng bắt đầu bằng AND. `<where>` ở statement ngoài sở hữu từ khóa WHERE và xử lý tiền tố đầu phù hợp.

Không đặt một fragment có `WHERE` bên trong một `<where>` khác. Không dùng một fragment bắt đầu bằng AND ở ngữ cảnh không có mệnh đề hoặc cơ chế ghép tương ứng.

Những quy ước này cần được giữ khi sửa fragment. Việc thêm `ORDER BY` vào fragment điều kiện có thể làm danh sách sinh hai mệnh đề sắp xếp và câu đếm mang cấu trúc không phù hợp.

## 6. Giữ điều kiện bắt buộc thật sự bắt buộc

Một cách dễ làm sai:

```xml
<sql id="optionalTenant">
    <if test="tenantId != null">
        AND p.tenant_id = #{tenantId}
    </if>
</sql>
```

Nếu thiếu tenant, fragment không tạo điều kiện. Nó biến dữ liệu bắt buộc thành tùy chọn thay vì báo lỗi hoặc xử lý theo hợp đồng.

Với ví dụ chính, lớp dịch vụ cần kiểm tra trước Mapper:

```java
if (tenantId == null) {
    throw new IllegalArgumentException("Thiếu tenantId");
}
if (limit <= 0 || limit > maximumPageSize || offset < 0) {
    throw new IllegalArgumentException("Thông số trang không hợp lệ");
}
```

`maximumPageSize` là giới hạn ứng dụng đã xác định. Tenant phải đến từ hoặc được xác nhận bởi ngữ cảnh quyền truy cập phù hợp, không chỉ là một số có mặt trong request.

Việc đặt fragment tên rõ không tự cưỡng chế mọi Mapper trong hệ thống dùng nó. Một statement quên include vẫn là một lỗi cần được phát hiện qua tổ chức mã, review và kiểm thử phạm vi dữ liệu.

Nếu một nhóm truy vấn cần quy tắc bắt buộc khác, hãy đặt tên và tổ chức nhóm đó rõ ràng. Không thêm một cờ tùy ý để mọi người có thể tắt phạm vi truy vấn chung mà không nhìn thấy quyết định đó tại nơi gọi.

## 7. Một nhóm OR nên tự giữ ranh giới logic

Fragment text trong ví dụ chứa:

```sql
AND (
    p.sku = ?
    OR p.product_name = ?
)
```

Dấu ngoặc là một phần hợp đồng của nhóm. Không để statement ngoài phải biết bên trong fragment có OR rồi tự nhớ thêm ngoặc.

Nếu bỏ ngoặc:

```sql
WHERE p.tenant_id = ?
  AND p.deleted_at IS NULL
  AND p.sku = ?
   OR p.product_name = ?
```

nhánh tên có thể làm điều kiện khác không còn áp dụng cho toàn nhóm như mong đợi. Câu SQL vẫn có thể hợp lệ nên chỉ kiểm tra nạp Mapper sẽ không phát hiện được lỗi ý nghĩa.

Khi fragment được ghép vào một biểu thức lớn hơn, cần xác định nó là:

- Một điều kiện AND hoàn chỉnh.
- Một nhóm OR đã đóng ngoặc.
- Hay chỉ một biểu thức để statement ngoài tự ghép.

Không dùng cùng một fragment như cả ba loại mà chưa có hợp đồng cấu trúc rõ.

## 8. Alias và tham số là phụ thuộc cần nhìn thấy

### 8.1. Alias bảng

Các fragment chính dùng `p`. Statement gọi phải khai báo `FROM product p` hoặc một nguồn tương thích.

Nếu một truy vấn dùng `FROM product item`, fragment không tự đổi `p.status` thành `item.status`.

Có hai lựa chọn:

1. Chuẩn hóa alias trong những statement chia sẻ điều kiện.
2. Dùng thuộc tính tĩnh của `<include>` khi alias thật sự cần thay đổi.

Ví dụ cho lựa chọn thứ hai:

```xml
<sql id="productTenantScopeByAlias">
    AND ${sourceAlias}.tenant_id = #{tenantId}
</sql>
```

Nơi dùng:

```xml
<include refid="productTenantScopeByAlias">
    <property name="sourceAlias" value="p" />
</include>
```

`p` là giá trị cấu hình tĩnh do Mapper cung cấp. Không chuyển nó thành một chuỗi identifier tùy ý đến từ người dùng.

### 8.2. Tên và ý nghĩa tham số

Cả hai phương thức ví dụ có `@Param("filter")`. Fragment đọc `filter.status` vì cùng hợp đồng tham số.

Nếu một statement dùng tham số tên `criteria`, fragment không tự tìm dữ liệu dưới tên mới. Đừng sửa bằng cách thêm một lớp chuyển tên quá phức tạp khi có thể thống nhất hợp đồng Mapper hoặc giữ điều kiện cục bộ dễ đọc hơn.

Ngay cả khi cùng tên `status`, cần chắc chắn đó là trạng thái sản phẩm cùng miền giá trị. Một fragment dùng chung giữa nhiều loại đối tượng chỉ vì cùng có trường status dễ che khác biệt nghiệp vụ.

## 9. Chia sẻ điều kiện không tự bảo đảm câu đếm đúng

Trong ví dụ không có join làm tăng số hàng, mỗi hàng của bảng `product` tương ứng một sản phẩm nên `COUNT(*)` trên cùng điều kiện có ý nghĩa rõ.

Nếu thêm quan hệ nhãn một–nhiều:

```sql
FROM product p
JOIN product_tag pt ON pt.product_id = p.id
```

một sản phẩm có thể xuất hiện nhiều hàng. Dùng cùng fragment WHERE chưa làm `COUNT(*)` tự trở thành số sản phẩm duy nhất.

Các hướng cần cân nhắc theo hợp đồng:

- Dùng EXISTS nếu chỉ cần kiểm tra sản phẩm có nhãn phù hợp.
- Đếm đủ khóa cha khác nhau bằng cấu trúc phù hợp.
- Thiết kế tập cha trước khi phân trang/lấy quan hệ.

Fragment lọc có thể được chia sẻ trong một thiết kế đúng, nhưng JOIN, tổng hợp và đơn vị đếm vẫn do statement chịu trách nhiệm.

Ngoài ra, câu đếm và danh sách là hai lần đọc. Nếu dữ liệu thay đổi giữa hai statement, dùng cùng điều kiện không tự bảo đảm chúng thấy cùng một ảnh chụp. Yêu cầu nhất quán cần được giải quyết bằng ranh giới giao dịch, mức cô lập và chính sách của ứng dụng.

## 10. Điều kiện ở ON và WHERE có thể có nghĩa khác nhau

Xét một truy vấn đơn hàng cần giữ cha dù chưa có khách hàng đang hoạt động:

```sql
FROM purchase_order o
LEFT JOIN customer c
    ON c.id = o.customer_id
   AND c.status = 'ACTIVE'
```

Đưa cùng biểu thức trạng thái xuống WHERE:

```sql
FROM purchase_order o
LEFT JOIN customer c
    ON c.id = o.customer_id
WHERE c.status = 'ACTIVE'
```

có thể loại các đơn không có khách hàng phù hợp. Hai truy vấn không có cùng hợp đồng về đối tượng cha.

Vì vậy, một fragment chứa `AND c.status = ...` không nên được dùng ở bất kỳ nơi nào chỉ vì cú pháp nối bằng AND đều có thể chạy.

Cần đặt tên và mô tả theo mục đích:

```text
Điều kiện giới hạn phía khách hàng được join.
Điều kiện chỉ chọn đơn hàng có khách hàng phù hợp.
```

Nếu không có một hợp đồng dùng chung đủ rõ giữa hai nơi, giữ biểu thức ngắn trực tiếp có thể làm ý nghĩa truy vấn dễ đánh giá hơn.

## 11. Không dùng bộ lọc đọc tùy chọn thay cho phạm vi ghi

Một bộ lọc tìm kiếm có thể cho phép mọi thuộc tính null. Khi đó danh sách vẫn hợp lệ và trả nhiều sản phẩm trong tenant.

Nếu dùng nguyên fragment đó cho DELETE hoặc UPDATE, thiếu bộ lọc có thể làm thao tác ghi rộng hơn yêu cầu “sửa/xóa những bản ghi đã chọn”.

Ví dụ cần tránh về thiết kế:

```xml
<delete id="deleteSelected">
    DELETE FROM product p
    <where>
        <include refid="productTenantScope" />
        <include refid="productSearchConditions" />
    </where>
</delete>
```

Đây là minh họa nguy cơ hợp đồng; cú pháp alias cho DELETE còn phụ thuộc dialect. Vấn đề cốt lõi là khi filter null, điều kiện lựa chọn tùy chọn biến mất và thao tác có thể bao phủ toàn tenant.

Một thao tác ghi cần xác định độc lập:

- Khóa hoặc tập khóa bắt buộc.
- Ý nghĩa danh sách null/rỗng.
- Điều kiện trạng thái/phiên bản nếu nghiệp vụ yêu cầu.
- Quyền thực hiện và số dòng tác động mong đợi.
- Giao dịch khi thao tác gồm nhiều statement.

Có thể chia sẻ một phần phạm vi ổn định như tenant nếu đúng hợp đồng, nhưng không suy ra rằng toàn bộ bộ lọc đọc là đủ để giới hạn ghi.

## 12. Khi nào nên tách hoặc giữ điều kiện cục bộ?

### 12.1. Có ngoại lệ nghiệp vụ rõ

Màn hình phục hồi cần xem sản phẩm đã xóa mềm, trong khi danh sách thông thường loại chúng. Có thể tổ chức statement phục hồi chỉ dùng tenant scope và điều kiện riêng về xóa mềm của nó.

Không thêm nhiều cờ như `ignoreDeleted`, `adminMode`, `showAll` vào một fragment khổng lồ nếu những cờ đó làm người đọc khó nhận ra quy tắc của từng truy vấn.

### 12.2. Khác alias hoặc dữ liệu nguồn đáng kể

Nếu muốn tái sử dụng đòi truyền tên bảng, nhiều tên cột, toán tử và các đoạn SQL nguyên chuỗi, lợi ích giảm lặp có thể không bù cho chi phí hiểu cấu trúc.

Chia sẻ một quy tắc cùng ý nghĩa khác với xây một bộ ghép SQL tổng quát bằng chuỗi.

### 12.3. Điều kiện ngắn nhưng làm rõ một thao tác đặc biệt

`AND p.id = #{id}` hoặc `AND version = #{expectedVersion}` thường dễ hiểu khi nằm ngay trong statement sở hữu thao tác. Không cần tách mọi dòng trùng thành fragment.

### 12.4. Chuỗi include quá sâu

Một statement gọi fragment tổng, fragment tổng gọi nhiều tầng khác, mỗi tầng lại có ngoại lệ khiến người đọc phải lần qua nhiều nơi để biết điều kiện thật.

Giữ số tầng đủ nhỏ để có thể đọc một truy vấn như một hợp đồng hoàn chỉnh. Khi nhóm truy vấn có nhiều biến thể, cân nhắc tách Mapper hoặc các fragment theo mục đích thực tế thay vì chỉ thêm tầng trung gian.

## 13. Kiểm chứng quy tắc chung và quy tắc riêng

Các đoạn dưới đây là hướng dẫn kiểm thử trong ứng dụng, giả định schema, fixture và framework kiểm thử đã được chuẩn bị.

### 13.1. Dữ liệu làm lộ phạm vi và chính sách xóa mềm

```sql
INSERT INTO product (
    id, tenant_id, sku, product_name, status, price, deleted_at
)
VALUES (10, 7, 'KB-001', 'Bàn phím', 'ACTIVE', 100, NULL);

INSERT INTO product (
    id, tenant_id, sku, product_name, status, price, deleted_at
)
VALUES (20, 7, 'MS-001', 'Chuột', 'ACTIVE', 200, NULL);

INSERT INTO product (
    id, tenant_id, sku, product_name, status, price, deleted_at
)
VALUES (
    30, 7, 'CB-001', 'Bàn phím', 'ACTIVE', 300,
    TIMESTAMP '2026-01-01 09:00:00'
);

INSERT INTO product (
    id, tenant_id, sku, product_name, status, price, deleted_at
)
VALUES (40, 8, 'KB-001', 'Bàn phím', 'ACTIVE', 100, NULL);
```

Một sản phẩm đã xóa mềm và một sản phẩm tenant khác cùng khớp tên được đặt vào fixture để kiểm tra những quy tắc không được phép biến mất.

### 13.2. Danh sách và câu đếm chia sẻ cùng tập phù hợp

```java
ProductSearchFilter filter = new ProductSearchFilter();
filter.setText("Bàn phím");

List<ProductSummary> items = mapper.search(7L, filter, 10, 0L);
long total = mapper.countMatching(7L, filter);

assertEquals(1L, total);
assertEquals(1, items.size());
assertEquals(Long.valueOf(10L), items.get(0).getId());
```

Dòng 30 bị loại do xóa mềm và dòng 40 bị loại do tenant. Nếu nhóm OR thiếu ngoặc hoặc một statement quên scope, fixture có thể làm lộ lỗi.

### 13.3. Giới hạn chỉ áp dụng cho danh sách

```java
List<ProductSummary> items = mapper.search(7L, null, 1, 0L);
long total = mapper.countMatching(7L, null);

assertEquals(1, items.size());
assertEquals(Long.valueOf(10L), items.get(0).getId());
assertEquals(2L, total);
```

Không kỳ vọng `total == items.size()` cho mọi trang. Câu đếm mô tả tập cha phù hợp trước khi phân trang.

### 13.4. Những ca cần có theo phạm vi dùng chung

| Ca | Điều cần xác nhận |
| --- | --- |
| Filter null hoặc rỗng | Tenant và xóa mềm vẫn được áp dụng |
| Mỗi bộ lọc riêng lẻ | Đúng đường dẫn tham số và biểu thức |
| Nhiều bộ lọc cùng có | Các nhóm kết hợp đúng logic |
| Text khớp tên ở tenant khác | Ngoặc OR giữ phạm vi bắt buộc |
| Trang đầu, offset vượt cuối | Danh sách theo trang, total vẫn theo tập phù hợp |
| Thêm điều kiện vào fragment chung | Cả danh sách và count có hành vi mong muốn |
| Một truy vấn ngoại lệ có chủ đích | Không vô tình nhận chính sách của nhóm khác |
| Truy vấn có join làm tăng hàng | Đơn vị đếm và phân trang đúng hợp đồng |

Nếu chỉ gọi một statement trong test, chưa xác nhận các statement khác include fragment trong đúng ngữ cảnh. Nếu chỉ kiểm tra SQL không báo lỗi, chưa xác nhận các quy tắc dữ liệu được giữ.

## 14. Quan sát SQL thực tế khi chẩn đoán

Khi một điều kiện dường như bị thiếu hoặc thừa, có thể quan sát BoundSql của đúng statement đã nạp hoặc SQL log phù hợp trong môi trường kiểm thử.

Lần theo:

```text
Statement ngoài
    → danh sách include
    → fragment và thuộc tính tĩnh nếu có
    → các if/choose theo tham số runtime
    → SQL cùng placeholder cuối cùng
    → dữ liệu cơ sở dữ liệu trả về
```

Những câu hỏi có ích:

- Alias mà fragment dùng có trong FROM/JOIN không?
- Có đúng một WHERE ở phạm vi đó không?
- Mỗi nhóm OR có ngoặc đúng không?
- Phạm vi tenant và xóa mềm có xuất hiện trong cả hai statement không?
- Câu đếm có vô tình nhận ORDER BY/LIMIT không?
- Fragment có giả định một tham số chỉ tồn tại ở một phương thức không?
- Hai statement có cùng WHERE nhưng khác số hàng do join không?

Không nên sao chép SQL sang một chỗ khác rồi chỉ kiểm tra bản sao, vì nó có thể lệch Mapper mà ứng dụng thực sự chạy. Cũng không cần ghi mọi giá trị nhạy cảm vào log để xác nhận cấu trúc điều kiện.

## 15. Quy trình thay đổi một điều kiện dùng chung

Một thay đổi như thêm quy tắc trạng thái hoặc xóa mềm cần được nhìn như thay đổi hợp đồng cho các nơi phụ thuộc:

1. Xác định fragment sở hữu quy tắc nào và các statement đang dùng nó.
2. Phân biệt yêu cầu áp dụng cho mọi nơi với yêu cầu chỉ thuộc một use case.
3. Giữ tên, tham số và quy ước prefix/AND/ngoặc thống nhất.
4. Kiểm tra danh sách, count và các biến thể có join hoặc tổng hợp khác nhau.
5. Kiểm tra cả dữ liệu phải được giữ và dữ liệu phải bị loại.
6. Nếu một nơi cần ngoại lệ, công bố ngoại lệ rõ thay vì tạo một cờ ngầm khó lần theo.

Khi một quy tắc không còn chung, tách nó là một thay đổi hợp lý. Không duy trì một fragment trung tâm chỉ để giữ số dòng lặp ở mức thấp nhất.

## 16. Bài tập thực hành

### Bài tập 1: phân chia điều kiện

Một truy vấn đơn hàng có tenant, xóa mềm, trạng thái, id cụ thể và ORDER BY. Hãy xác định phần nào là phạm vi bắt buộc, bộ lọc tùy chọn, điều kiện riêng và hình dạng kết quả. Chọn những phần đáng dùng chung giữa danh sách và câu đếm.

### Bài tập 2: bảo vệ nhóm OR

Tạo fragment tìm theo mã hoặc tên. Viết một fixture có dòng tenant khác khớp tên và một dòng xóa mềm khớp mã, rồi kiểm tra các quy tắc bắt buộc vẫn áp dụng cho toàn nhóm.

### Bài tập 3: count có join

Một sản phẩm có ba nhãn. Danh sách và count cùng dùng fragment WHERE nhưng count đang dùng `COUNT(*)` sau join nhãn. Hãy giải thích vì sao tái sử dụng điều kiện chưa đủ và đề xuất một cấu trúc chọn sản phẩm phù hợp.

### Bài tập 4: ngoại lệ phục hồi

Thiết kế một truy vấn phục hồi xem sản phẩm đã xóa mềm trong tenant. Chọn những fragment được chia sẻ với tìm kiếm thông thường và những điều kiện cần giữ riêng để ý nghĩa truy vấn hiện rõ.

### Bài tập 5: đọc và ghi khác hợp đồng

Một fragment tìm kiếm cho phép filter null. Hãy phân tích điều gì xảy ra nếu dùng nó làm toàn bộ điều kiện một lệnh xóa các id đã chọn, rồi thiết kế lại phạm vi lệnh ghi.

## 17. Ghi nhớ

Chia sẻ điều kiện có ích khi các statement thật sự dùng chung một quy tắc có tên và hợp đồng rõ. Giữ phạm vi bắt buộc, bộ lọc tùy chọn và quyết định riêng của từng truy vấn nhìn thấy được ngay tại nơi ghép SQL.

Một fragment đúng vẫn cần ngữ cảnh đúng về alias, tham số, JOIN, nhóm logic, đơn vị đếm và phạm vi ghi. Kiểm chứng các nơi phụ thuộc bằng dữ liệu đủ phân biệt để việc giảm lặp không che mất ý nghĩa truy vấn.