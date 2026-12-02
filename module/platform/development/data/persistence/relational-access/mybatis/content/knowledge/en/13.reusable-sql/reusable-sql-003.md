# Truyền thuộc tính tĩnh vào đoạn SQL dùng chung

Trong MYBATIS, ứng dụng chủ động viết SQL và khai báo cách ánh xạ tham số, kết quả về Java. Những truy vấn có cùng danh sách cột hoặc cùng một phần cấu trúc có thể dùng chung fragment `<sql>`. Khi nơi sử dụng có alias bảng khác nhau, thuộc tính tĩnh trong `<include>` giúp điều chỉnh fragment mà vẫn giữ phần dùng chung dễ đọc.

Bài học thuộc chương **Tái sử dụng SQL**, tập trung vào `<include>`, `<property>` và sự thay thế cấu hình trong fragment. Cần phân biệt cơ chế này với tham số dữ liệu của Mapper: alias và tiền tố nhãn được chọn trong cấu hình, còn id, trạng thái hoặc chuỗi tìm kiếm vẫn được ràng buộc bằng `#{...}` khi thực thi.

Cách phân biệt đó giúp giữ Mapper, resultMap và hợp đồng truy vấn nhất quán khi dùng SqlSession, SQL động hoặc tích hợp MyBatis vào ứng dụng Spring Boot.

## 1. Mục tiêu

Sau bài học, bạn có thể:

- Khai báo fragment có những chỗ cần thay thế tĩnh.
- Truyền giá trị bằng `<property>` trong từng `<include>`.
- Phân biệt thuộc tính cấu hình với tham số JDBC runtime.
- Dùng alias nguồn và tiền tố nhãn kết quả độc lập.
- Truyền tiếp thuộc tính qua một include lồng nhau khi có nhu cầu rõ ràng.
- Kiểm chứng SQL đã mở rộng và dữ liệu được ánh xạ đúng ở các nơi dùng chung.

## 2. Fragment SQL là một phần cấu trúc được ghép vào statement

Fragment đơn giản:

```xml
<sql id="productColumns">
    p.id,
    p.sku,
    p.product_name,
    p.price
</sql>
```

Nơi sử dụng:

```xml
SELECT
    <include refid="productColumns" />
FROM product p
```

Cách này dùng được nếu mọi nơi đều dùng alias `p`. Nếu một truy vấn dùng alias `item`, fragment vẫn chứa `p.id` và có thể không còn hợp lệ.

Một lựa chọn là cố định alias chung theo quy ước. Khi thật sự cần dùng nhiều alias, có thể khai báo một chỗ thay thế tĩnh:

```xml
<sql id="productColumns">
    ${sourceAlias}.id,
    ${sourceAlias}.sku,
    ${sourceAlias}.product_name,
    ${sourceAlias}.price
</sql>
```

Và tại nơi include:

```xml
<include refid="productColumns">
    <property name="sourceAlias" value="p" />
</include>
```

Giá trị `p` được viết trong Mapper. Mục tiêu là mở rộng fragment thành `p.id`, `p.sku`, ... khi xử lý cấu hình Mapper, không phải chờ người dùng truyền alias ở mỗi lần gọi.

## 3. Hai thời điểm và hai loại giá trị khác nhau

Có thể hình dung:

```text
Khi xây dựng cấu hình Mapper
    fragment + include property
        → SQL có alias và nhãn cụ thể

Khi gọi Mapper
    tham số Java + SQL động nếu có
        → BoundSql và các giá trị liên kết JDBC
        → thực thi trên cơ sở dữ liệu
```

Ví dụ:

```xml
<sql id="idCondition">
    ${sourceAlias}.id = #{id}
</sql>
```

với `sourceAlias = p` tĩnh sẽ thành:

```sql
p.id = ?
```

khi dùng tham số id ở runtime.

| Cấu hình/biểu thức | Đầu vào đến từ đâu? | Vai trò |
| --- | --- | --- |
| `<property name="sourceAlias" value="p" />` | Nội dung cấu hình include | Chọn alias cố định cho nơi dùng fragment |
| `${sourceAlias}` trong fragment đã có property tương ứng | Cơ chế thay thế cấu hình | Chèn phần cấu trúc đã chọn vào fragment |
| `#{id}` | Tham số Java của lần gọi | Ràng buộc một giá trị JDBC |
| `#{status}` | Tham số Java của lần gọi | Ràng buộc trạng thái tìm kiếm |

Không chọn cú pháp chỉ theo cảm giác “cả hai đều là biến”. Chúng có thời điểm và mục đích khác nhau.

## 4. Ví dụ hoàn chỉnh: dùng chung danh sách cột với alias khác nhau

### 4.1. Schema minh họa

```sql
CREATE TABLE product (
    id BIGINT PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    sku VARCHAR(80) NOT NULL,
    product_name VARCHAR(200) NOT NULL,
    price DECIMAL(12, 2) NOT NULL,
    UNIQUE (tenant_id, sku)
);
```

Ta muốn hai phương thức:

```text
findById: dùng alias p, tìm theo id.
findBySku: dùng alias item, tìm theo SKU trong tenant.

Cả hai trả ProductView với cùng hợp đồng kết quả.
```

Việc dùng hai alias ở đây để minh họa cơ chế cấu hình; với Mapper nhỏ, một alias thống nhất cũng là một lựa chọn đơn giản.

### 4.2. JavaBean kết quả

```java
package com.example.product;

import java.math.BigDecimal;

public class ProductView {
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

### 4.3. Mapper interface

```java
package com.example.product;

import org.apache.ibatis.annotations.Param;

public interface ProductMapper {
    ProductView findById(
        @Param("tenantId") Long tenantId,
        @Param("id") Long id
    );

    ProductView findBySku(
        @Param("tenantId") Long tenantId,
        @Param("sku") String sku
    );
}
```

Interface không có tham số `sourceAlias` hoặc `outputPrefix`. Những tên này thuộc cấu hình include, không thuộc hợp đồng dữ liệu của lần gọi Mapper.

### 4.4. Mapper XML

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
    PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
    "https://mybatis.org/dtd/mybatis-3-mapper.dtd">

<mapper namespace="com.example.product.ProductMapper">

    <sql id="productColumns">
        ${sourceAlias}.id AS ${outputPrefix}id,
        ${sourceAlias}.sku AS ${outputPrefix}sku,
        ${sourceAlias}.product_name AS ${outputPrefix}name,
        ${sourceAlias}.price AS ${outputPrefix}price
    </sql>

    <resultMap id="productViewMap"
               type="com.example.product.ProductView"
               autoMapping="false">
        <id property="id" column="product_id" />
        <result property="sku" column="product_sku" />
        <result property="name" column="product_name" />
        <result property="price" column="product_price" />
    </resultMap>

    <select id="findById" resultMap="productViewMap">
        SELECT
            <include refid="productColumns">
                <property name="sourceAlias" value="p" />
                <property name="outputPrefix" value="product_" />
            </include>
        FROM product p
        WHERE p.tenant_id = #{tenantId}
          AND p.id = #{id}
    </select>

    <select id="findBySku" resultMap="productViewMap">
        SELECT
            <include refid="productColumns">
                <property name="sourceAlias" value="item" />
                <property name="outputPrefix" value="product_" />
            </include>
        FROM product item
        WHERE item.tenant_id = #{tenantId}
          AND item.sku = #{sku}
    </select>

</mapper>
```

Cấu hình giả định MyBatis/JDBC sử dụng nhãn cột theo hợp đồng alias của truy vấn. Nếu dự án thay đổi chính sách `useColumnLabel`, cần xác nhận ánh xạ vẫn đọc được các nhãn như dự kiến.

### 4.5. SQL sau khi mở rộng fragment

Với `findById`:

```sql
SELECT
    p.id AS product_id,
    p.sku AS product_sku,
    p.product_name AS product_name,
    p.price AS product_price
FROM product p
WHERE p.tenant_id = ?
  AND p.id = ?;
```

Với `findBySku`:

```sql
SELECT
    item.id AS product_id,
    item.sku AS product_sku,
    item.product_name AS product_name,
    item.price AS product_price
FROM product item
WHERE item.tenant_id = ?
  AND item.sku = ?;
```

Alias nguồn thay đổi, nhưng nhãn kết quả vẫn giống nhau nên hai statement có thể dùng cùng `productViewMap`.

`tenantId`, `id`, `sku` tiếp tục là giá trị ràng buộc. Việc nạp cấu hình không biết hoặc không cần biết id cụ thể mà người dùng sẽ tìm sau này.

## 5. Alias nguồn và prefix kết quả không cùng nhiệm vụ

Hai thuộc tính trong ví dụ giải quyết hai phía của truy vấn:

```text
sourceAlias
    → đọc cột từ nguồn nào trong SQL?

outputPrefix
    → dữ liệu được công bố dưới nhãn gì trong ResultSet?
```

Ví dụ:

```xml
<property name="sourceAlias" value="item" />
<property name="outputPrefix" value="product_" />
```

tạo:

```sql
item.id AS product_id
```

Không nhất thiết alias bảng và tiền tố nhãn phải giống nhau. Giữ chúng độc lập giúp một fragment phục vụ nhiều vai trò mà không buộc DTO phải đổi tên theo alias ngắn của SQL.

Tuy nhiên, thêm nhiều thuộc tính chỉ có ích khi mỗi thuộc tính có ý nghĩa ổn định. Nếu mọi nơi đều dùng nhãn cố định `product_id`, có thể viết nhãn cố định trong fragment và chỉ tham số hóa alias nguồn.

## 6. Dùng cùng fragment cho hai vai trò trong một JOIN

Giả sử một truy vấn so sánh hai sản phẩm, dùng alias `left_product` và `right_product`. Hai lần include có thể là:

```xml
SELECT
    <include refid="productColumns">
        <property name="sourceAlias" value="left_product" />
        <property name="outputPrefix" value="left_" />
    </include>,
    <include refid="productColumns">
        <property name="sourceAlias" value="right_product" />
        <property name="outputPrefix" value="right_" />
    </include>
FROM product left_product
JOIN product right_product
    ON right_product.tenant_id = left_product.tenant_id
WHERE left_product.tenant_id = #{tenantId}
  AND left_product.id = #{leftId}
  AND right_product.id = #{rightId}
```

Đây là phần mở rộng minh họa, cần một statement/interface và kiểu kết quả tương ứng nếu đưa vào ứng dụng.

Hai vùng nhãn không trùng:

```text
left_id, left_sku, left_name, left_price
right_id, right_sku, right_name, right_price
```

Có thể dùng một DTO phẳng, hoặc hai association tham chiếu một map con:

```xml
<resultMap id="productPartMap"
           type="com.example.product.ProductView"
           autoMapping="false">
    <id property="id" column="id" />
    <result property="sku" column="sku" />
    <result property="name" column="name" />
    <result property="price" column="price" />
</resultMap>
```

Trong một map ngoài có các thuộc tính `leftProduct`, `rightProduct`:

```xml
<association property="leftProduct"
             resultMap="productPartMap"
             columnPrefix="left_"
             notNullColumn="id" />

<association property="rightProduct"
             resultMap="productPartMap"
             columnPrefix="right_"
             notNullColumn="id" />
```

`outputPrefix` của fragment tạo các nhãn trong SQL. `columnPrefix` của association nói cho MyBatis cách tìm các nhãn đó. Hai cấu hình cần khớp nhau; chúng không tự đồng bộ vì có cùng chữ prefix.

Dấu phẩy giữa hai `<include>` do statement ngoài sở hữu. Fragment ví dụ không có dấu phẩy cuối, giúp mỗi nơi dùng biết rõ trách nhiệm phân cách của mình.

## 7. Phạm vi của thuộc tính include

Thuộc tính được truyền ở một lần include phục vụ việc mở rộng fragment ở ngữ cảnh đó. Hai lần include không phải hai lời gọi hàm runtime làm thay đổi trạng thái của một biến dùng chung.

```xml
<include refid="productColumns">
    <property name="sourceAlias" value="p" />
    <property name="outputPrefix" value="main_" />
</include>
```

và:

```xml
<include refid="productColumns">
    <property name="sourceAlias" value="r" />
    <property name="outputPrefix" value="replacement_" />
</include>
```

có những bộ giá trị cấu hình riêng cho từng nơi dùng.

Các biến cấu hình ở ngữ cảnh ngoài có thể được kế thừa khi xử lý include, còn thuộc tính cục bộ cho phép chỉ rõ giá trị ở nơi sử dụng. Để một fragment dễ đọc, nên công bố những thuộc tính mà nó cần ngay cạnh định nghĩa hoặc qua cách đặt tên nhất quán, thay vì buộc người bảo trì đoán một giá trị toàn cục đang ngầm cung cấp.

Không khai báo trùng cùng tên property trong một include như một cách tạo thứ tự ghi đè tùy ý. Hãy dùng một giá trị rõ ràng cho mỗi tên trong ngữ cảnh đó.

Cũng không dựa vào thứ tự các property cùng một include để thiết kế một chuỗi tính giá trị tuần tự. Nếu cần truyền tiếp qua các tầng, nên tạo ranh giới include rõ ràng và kiểm chứng kết quả mở rộng.

## 8. Truyền tiếp thuộc tính qua include lồng nhau

Khi có một fragment bọc ngoài thật sự hữu ích, nó có thể nhận thuộc tính rồi chuyển tiếp cho fragment con:

```xml
<sql id="productProjection">
    <include refid="productColumns">
        <property name="sourceAlias" value="${tableAlias}" />
        <property name="outputPrefix" value="${resultPrefix}" />
    </include>
</sql>
```

Nơi dùng:

```xml
<include refid="productProjection">
    <property name="tableAlias" value="p" />
    <property name="resultPrefix" value="product_" />
</include>
```

Đường đi cấu hình:

```text
Nơi dùng:
    tableAlias = p
    resultPrefix = product_
          |
          v
Fragment bọc:
    sourceAlias = p
    outputPrefix = product_
          |
          v
Fragment cột:
    p.id AS product_id, ...
```

Các giá trị tiếp tục đến từ cấu hình include, không từ tham số Java của lời gọi Mapper.

Ví dụ này minh họa cơ chế truyền tiếp, không có nghĩa cần thêm một tầng chỉ để đổi tên hai property. Mỗi tầng phải có lý do tổ chức rõ ràng. Một chuỗi include dài làm người đọc khó tìm SQL thật và tăng những hợp đồng tên cần duy trì.

Nếu dùng fragment ở namespace khác, có thể tham chiếu bằng tên đầy đủ như `com.example.shared.CatalogSql.productColumns`, với điều kiện cấu hình chứa fragment được nạp và các thuộc tính cần thiết được cung cấp đúng. Việc đặt fragment ở nơi dùng chung không tự loại các phụ thuộc đó.

## 9. Fragment có thể chứa SQL động nhưng hai cơ chế vẫn khác nhau

Một fragment có cả phần cấu trúc tĩnh và nhánh runtime:

```xml
<sql id="optionalStatusCondition">
    <if test="status != null">
        AND ${sourceAlias}.status = #{status}
    </if>
</sql>
```

Nơi include:

```xml
<include refid="optionalStatusCondition">
    <property name="sourceAlias" value="p" />
</include>
```

Giả định statement và phương thức Mapper có tham số `status` tương ứng, còn bảng nguồn có cột này.

Có hai giai đoạn:

1. Mở rộng cấu hình: `${sourceAlias}` được thay bằng `p` trong fragment.
2. Khi gọi Mapper: `test="status != null"` quyết định có thêm `AND p.status = #{status}` hay không; giá trị status được liên kết ở runtime.

`<property name="status" value="ACTIVE" />` không tự tạo một tham số Java `status` cho `#{status}` hoặc cho OGNL `test="status != null"`.

Nếu muốn một trạng thái là điều kiện cố định của statement, cần viết hợp đồng đó rõ ràng trong SQL/cấu hình. Nếu muốn trạng thái thay đổi theo yêu cầu, dùng tham số Mapper. Không trộn hai cơ chế chỉ vì cùng dùng một tên.

## 10. Những cách dùng sai thường gặp

### 10.1. Dùng placeholder giá trị cho alias SQL

```xml
<sql id="wrongColumns">
    #{sourceAlias}.id
</sql>
```

Placeholder JDBC không đại diện cho tên bảng hay alias. Nó có thể tạo một dấu `?` ở nơi SQL cần identifier, không phải câu `p.id` mà người viết muốn.

Tên cấu trúc được chọn trong Mapper cần được mở rộng theo cơ chế cấu hình phù hợp. Giá trị dữ liệu của điều kiện tiếp tục dùng `#{...}`.

### 10.2. Truyền biểu thức runtime như thể property là đối số hàm

```xml
<property name="sourceAlias" value="#{aliasFromRequest}" />
```

không yêu cầu MyBatis lấy giá trị tham số rồi biến nó thành một alias hợp lệ trước khi tạo SQL. Hai giai đoạn đã bị nhầm lẫn.

Với ví dụ trong bài, alias là chuỗi cố định `p`, `item`, `left_product`, ... do người viết Mapper lựa chọn.

### 10.3. Cho dữ liệu người dùng quyết định văn bản SQL

Cùng cú pháp `${...}` còn có thể được dùng trong SQL động runtime để chèn văn bản. Ngữ cảnh đó khác với một include property có giá trị tĩnh đã được cung cấp trong cấu hình.

Không suy ra rằng vì `${sourceAlias}` dùng được trong fragment tĩnh thì có thể truyền mọi chuỗi từ request làm tên bảng, alias hoặc mệnh đề sắp xếp.

Khi cần nhiều lựa chọn cấu trúc, xác định các lựa chọn hợp lệ và ánh xạ sang các fragment/nhánh đã kiểm soát. Liên kết giá trị bằng JDBC không thể thay thế kiểm soát identifier; ngược lại, chèn văn bản không thay cho liên kết giá trị.

### 10.4. Quên cung cấp property

Nếu fragment cần `sourceAlias` nhưng nơi dùng không truyền đúng tên, không nên mặc định mọi token chưa được thay sẽ luôn bị bắt ngay ở thời điểm nạp Mapper.

Một token chưa được giải quyết có thể còn lại ở bước xử lý sau và dẫn đến lỗi hoặc cách hiểu runtime ngoài ý định. Vì vậy, cần kiểm chứng SQL cuối cùng và không để tham số runtime tình cờ bù cho một thuộc tính tĩnh bị thiếu.

### 10.5. Đổi prefix kết quả nhưng giữ resultMap cũ

Đổi `outputPrefix` thành `item_` tạo nhãn `item_id`, trong khi `productViewMap` vẫn đọc `product_id`. SQL có thể chạy nhưng đối tượng không còn được điền như hợp đồng.

Include không tự sửa `resultMap`, `columnPrefix` hoặc DTO khi giá trị prefix thay đổi.

## 11. Thiết kế hợp đồng fragment đủ nhỏ và rõ

Một fragment nên công bố những thông tin cần biết khi dùng:

```text
Fragment: productColumns
Cần:
    sourceAlias: alias bảng product đã được khai báo ở FROM/JOIN.
    outputPrefix: tiền tố nhãn kết quả, ví dụ product_.
Trả:
    một danh sách id, sku, name, price.
Quy ước:
    không có dấu phẩy cuối.
    không có SELECT hoặc FROM.
```

Những quy tắc này có thể thể hiện qua tên, comment ngắn trong XML hoặc tài liệu theo quy ước dự án.

Không làm fragment thành một bộ dựng mọi truy vấn bằng hàng chục property như tên bảng, tên cột, toán tử, kiểu join và điều kiện nguyên chuỗi. Cách đó có thể giảm lặp văn bản nhưng làm hợp đồng khó kiểm tra và tăng khả năng ghép cấu trúc không hợp lệ.

Các câu hỏi trước khi tham số hóa một phần:

1. Phần đó thay đổi có cùng ý nghĩa ở mọi nơi dùng không?
2. Giá trị có được chọn cố định trong cấu hình không?
3. Những tên nhãn và kiểu kết quả có giữ nhất quán không?
4. Người đọc có thể mở rộng fragment bằng mắt mà không phải lần qua quá nhiều tầng không?
5. Khi sửa fragment, những statement nào chịu ảnh hưởng?

Với một danh sách chỉ dùng một lần, viết trực tiếp có thể rõ hơn tạo fragment và hai thuộc tính không có nơi tái sử dụng thực tế.

## 12. Kiểm chứng SQL sau khi include được mở rộng

Trong ứng dụng thực hành, có thể quan sát BoundSql của đúng statement đã nạp:

```java
java.util.Map<String, Object> parameters = java.util.Map.of(
    "tenantId", 7L,
    "id", 10L
);

org.apache.ibatis.mapping.BoundSql boundSql = configuration
    .getMappedStatement("com.example.product.ProductMapper.findById")
    .getBoundSql(parameters);

String sql = boundSql.getSql();
int parameterCount = boundSql.getParameterMappings().size();
```

Ví dụ giả định `configuration` chứa Mapper của bài và môi trường kiểm thử đã được chuẩn bị.

Các kỳ vọng cấu trúc có ý nghĩa:

```text
Có p.id AS product_id.
Có p.product_name AS product_name.
Không còn token sourceAlias/outputPrefix chưa được thay.
Alias p đã được khai báo ở FROM.
Có hai ánh xạ tham số: tenantId và id.
Không có tham số runtime sourceAlias hoặc outputPrefix.
```

Với `findBySku`, kiểm tra nguồn đổi thành `item` nhưng các nhãn vẫn là `product_*`, số tham số là tenantId và sku.

Kiểm tra không có token chưa thay chỉ là một phần. Một alias tĩnh sai như `unknown_alias` vẫn có thể được thay hoàn toàn nhưng SQL không có nguồn tương ứng. Cần thực thi qua Mapper thật để kiểm tra với cơ sở dữ liệu.

Không so sánh mọi khoảng trắng như một hợp đồng bắt buộc nếu mục tiêu chỉ là xác nhận tên nguồn, nhãn và tham số. Việc quan sát cấu trúc nên bổ sung cho kiểm tra dữ liệu cụ thể.

## 13. Kiểm thử ánh xạ và các nơi dùng chung

Dữ liệu minh họa:

```sql
INSERT INTO product (id, tenant_id, sku, product_name, price)
VALUES (10, 7, 'KB-001', 'Bàn phím', 450000.00);

INSERT INTO product (id, tenant_id, sku, product_name, price)
VALUES (20, 8, 'KB-001', 'Sản phẩm tenant khác', 900000.00);
```

Các kỳ vọng qua Mapper:

```java
ProductView byId = mapper.findById(7L, 10L);
ProductView bySku = mapper.findBySku(7L, "KB-001");

assertNotNull(byId);
assertNotNull(bySku);
assertEquals(Long.valueOf(10L), byId.getId());
assertEquals(Long.valueOf(10L), bySku.getId());
assertEquals("KB-001", byId.getSku());
assertEquals("Bàn phím", bySku.getName());
assertNotNull(byId.getPrice());
assertEquals(
    0,
    new java.math.BigDecimal("450000.00").compareTo(byId.getPrice())
);
```

Các hàm assert thuộc framework kiểm thử của ứng dụng. Kiểm tra này giả định schema/fixture được chuẩn bị và tham số bắt buộc đã được lớp gọi xác thực.

Cần kiểm tra nhiều nơi include vì mỗi nơi có thể truyền một bộ property khác nhau. Một ca `findById` thành công không chứng minh `findBySku` đã dùng đúng alias `item`.

Với truy vấn hai vai trò, dùng hai sản phẩm có id, SKU và giá khác nhau. Xác nhận từng association nhận đúng dữ liệu, không chỉ xác nhận hai đối tượng đều khác null.

Khi sửa fragment dùng chung:

- Xác định những statement phụ thuộc và các bộ property đang được truyền.
- Kiểm tra dấu phẩy, alias nguồn và nhãn đầu ra ở từng ngữ cảnh có hình dạng khác nhau.
- Kiểm tra map kết quả hoặc map con nhận prefix tương ứng.
- Nếu fragment có thẻ động, thêm ca nhánh runtime có/không như hợp đồng.

Đây là hướng dẫn kiểm thử cho người học; khả năng mở rộng đúng cấu hình và khả năng thực thi đúng SQL là hai lớp cần được xác nhận trong ứng dụng.

## 14. Bảng chẩn đoán nhanh

| Hiện tượng | Nguyên nhân cần xem |
| --- | --- |
| SQL còn token alias chưa thay | Thiếu property, sai tên hoặc sai phạm vi include |
| SQL đọc p.id nhưng FROM chỉ có item | Giá trị sourceAlias không khớp nơi dùng |
| Có ? ở vị trí tên cột/alias | Dùng placeholder giá trị cho identifier |
| Mapper yêu cầu tham số alias ngoài ý định | Thuộc tính tĩnh chưa được giải quyết, đang bị hiểu ở bước runtime |
| DTO có trường null dù SQL có dữ liệu | Nhãn outputPrefix không khớp resultMap |
| Hai vai trò nhận nhầm dữ liệu | Prefix kết quả trùng hoặc map con/prefix không đúng |
| Dấu phẩy thừa giữa fragment | Chưa thống nhất nơi sở hữu dấu phân cách |
| Một thay đổi fragment ảnh hưởng nhiều truy vấn | Hợp đồng dùng chung và phụ thuộc chưa được kiểm tra |
| Property status có giá trị nhưng #{status} không nhận | Nhầm thuộc tính include với tham số Java |
| Khó hiểu SQL thật | Quá nhiều tầng include hoặc quá nhiều thuộc tính cấu trúc |

Sửa đúng giai đoạn: lỗi cấu trúc include cần xem cấu hình và cách mở rộng; lỗi giá trị đầu vào cần xem Mapper parameter và placeholder. Đừng đổi qua lại `${...}` với `#{...}` mà chưa xác định phần đó là identifier hay dữ liệu.

## 15. Bài tập thực hành

### Bài tập 1: alias nguồn thay đổi

Tạo fragment cột nhân viên có `sourceAlias`. Dùng nó trong hai truy vấn với alias `e` và `employee_row`, giữ nhãn đầu ra ổn định để dùng cùng resultMap.

### Bài tập 2: hai vai trò trong một kết quả

Một đơn hàng có người mua và người bán từ cùng bảng. Tạo fragment nhận alias và outputPrefix, rồi lập bảng các nhãn cần có cho hai association dùng prefix khác nhau.

### Bài tập 3: phân biệt hai loại tham số

Cho fragment `${sourceAlias}.status = #{status}`. Xác định giá trị nào thuộc include property, giá trị nào thuộc phương thức Mapper và vì sao truyền `<property name="status" value="ACTIVE" />` chưa tạo được một tham số Java cùng tên.

### Bài tập 4: truyền tiếp thuộc tính

Viết một include bọc ngoài nhận `tableAlias`, sau đó chuyển thành `sourceAlias` cho fragment con. Vẽ đường đi của giá trị và giải thích thời điểm từng bước được giải quyết.

### Bài tập 5: tìm lỗi hợp đồng

Một nơi include đổi outputPrefix từ `product_` thành `item_` nhưng giữ nguyên resultMap. Viết các kỳ vọng cấu trúc và dữ liệu giúp phát hiện lỗi dù truy vấn SQL vẫn trả một dòng.

## 16. Ghi nhớ

Thuộc tính trong `<include>` dùng để điều chỉnh fragment bằng những giá trị cấu hình tĩnh, chẳng hạn alias nguồn và tiền tố nhãn. Chúng không phải đối số JDBC và không tự xuất hiện như thuộc tính của đối tượng tham số runtime.

Giữ phần cấu trúc có chủ sở hữu rõ trong Mapper, tiếp tục dùng `#{...}` cho dữ liệu của mỗi lần gọi và kiểm chứng cả SQL mở rộng lẫn kết quả ở các nơi dùng chung. Tái sử dụng có ích khi nó giữ hợp đồng dễ hiểu, dễ đối chiếu và ít phụ thuộc ngầm.