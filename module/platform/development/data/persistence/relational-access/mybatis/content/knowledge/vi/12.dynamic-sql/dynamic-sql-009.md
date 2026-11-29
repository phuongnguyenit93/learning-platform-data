# Xử lý collection null hoặc rỗng trước khi tạo điều kiện

Một câu tìm theo danh sách ID thường có dạng `WHERE product_id IN (...)`. Nhưng trước khi dùng `foreach` để tạo phần trong ngoặc, ứng dụng phải quyết định danh sách không được truyền, danh sách rỗng và danh sách chứa phần tử NULL có ý nghĩa gì.

Trong chương **SQL động** của MYBATIS, quyết định này thuộc hợp đồng giữa đối tượng Java, Mapper và SQL được sinh ra. MyBatis giúp bind từng tham số và ánh xạ kết quả về đối tượng; nó không tự biết một collection rỗng nghĩa là “bỏ bộ lọc”, “không có bản ghi phù hợp” hay “đầu vào không hợp lệ”.

Bài học dùng danh sách ID sản phẩm để minh họa cách chọn chính sách, bảo vệ phần điều kiện và xử lý IN/NOT IN. SQL chính dùng PostgreSQL; các nhận xét về collection và `foreach` được trình bày theo mapper XML của MyBatis.

## 1. Ba trạng thái khác nhau của đầu vào

```java
List<Long> absent = null;
List<Long> empty = java.util.Collections.emptyList();
List<Long> selected = java.util.Arrays.asList(101L, 103L);
```

Chúng có thể mang những ý nghĩa khác nhau:

| Đầu vào | Điều có thể được biểu đạt |
|---|---|
| `null` | Không truyền bộ lọc hoặc thiếu một tham số bắt buộc |
| Danh sách rỗng | Có yêu cầu chọn nhưng không có ID nào |
| Danh sách có phần tử | Áp dụng điều kiện cho tập giá trị đã chọn |

Ngoài ra còn có trạng thái thứ tư cần xử lý:

```java
List<Long> containsNull = java.util.Arrays.asList(101L, null);
```

Collection này không NULL và cũng không rỗng. Một guard chỉ kiểm tra collection sẽ không phát hiện phần tử NULL bên trong.

Không nên gộp mọi trạng thái ngay từ đầu nếu nghiệp vụ cần phân biệt chúng. Ví dụ, tự đổi collection NULL thành danh sách rỗng có thể làm mất thông tin “người gọi không yêu cầu bộ lọc”.

## 2. Chọn chính sách trước khi viết foreach

Không có một quy tắc đúng cho mọi truy vấn. Cần xác định theo mục đích:

| Trường hợp sử dụng | Collection NULL | Collection rỗng |
|---|---|---|
| Tìm kiếm với bộ lọc ID tùy chọn | Có thể bỏ bộ lọc | Có thể trả không có hàng nếu đây là tập lựa chọn rỗng |
| Đọc các bản ghi đã được chọn | Thường từ chối vì thiếu tham số | Có thể trả danh sách rỗng mà không gọi cơ sở dữ liệu |
| Cập nhật các ID được chọn | Thường từ chối | Có thể trả số hàng bằng 0 mà không chạy UPDATE |
| Danh sách loại trừ tùy chọn | Theo hợp đồng không loại trừ hoặc từ chối | Thường không có giá trị cần loại trừ |
| Tập ID được phép truy cập do dịch vụ tính ra | Cần xử lý đúng lỗi hoặc trạng thái chưa xác định | Không có ID được phép, không được tự mở rộng thành toàn bộ dữ liệu |

Bài học dùng hai hợp đồng đọc riêng:

1. **findSelected:** dịch vụ yêu cầu một danh sách được truyền rõ; NULL là lỗi, rỗng trả kết quả rỗng.
2. **searchOptionalIds:** NULL nghĩa là không lọc theo ID; danh sách rỗng nghĩa là không chọn bản ghi nào.

Hai phương thức có thể dùng cùng bảng nhưng không nên mơ hồ dùng cùng một quy tắc cho mọi caller.

## 3. foreach không tự tạo một điều kiện hợp lệ khi danh sách rỗng

Cấu hình thường gặp:

```xml
AND product_id IN
<foreach collection="ids"
         item="id"
         open="(" separator="," close=")">
    #{id}
</foreach>
```

Khi danh sách có hai phần tử, SQL tương đương:

```sql
AND product_id IN (?, ?)
```

Nhưng với danh sách rỗng, `foreach` không tạo phần mở, các phần tử và phần đóng như một danh sách bình thường. Đoạn `AND product_id IN` nằm ngoài vòng lặp vẫn còn, làm SQL thiếu nội dung.

Không nên cố tạo `IN ()` như một giải pháp chung. Cú pháp đó không phải cách diễn đạt tập rỗng có thể áp dụng an toàn trên mọi hệ quản trị; trong PostgreSQL của ví dụ, nó không hợp lệ.

### Đưa cả IN vào open có một hệ quả khác

```xml
<foreach collection="ids"
         item="id"
         open="AND product_id IN ("
         separator=","
         close=")">
    #{id}
</foreach>
```

Khi collection rỗng, toàn bộ phần điều kiện này có thể không xuất hiện. SQL có thể hợp lệ về cú pháp nhưng không còn lọc theo ID.

Nếu yêu cầu là đọc đúng tập ID đã chọn, việc bỏ điều kiện đã thay đổi ý nghĩa từ tập rỗng thành phạm vi rộng hơn. Chọn vị trí của `open` không thay thế chính sách nghiệp vụ.

## 4. Guard phải bao quanh toàn bộ điều kiện

Với một bộ lọc mà cả NULL lẫn rỗng đều được định nghĩa là bỏ lọc, có thể viết:

```xml
<if test="ids != null and ids.size() &gt; 0">
    AND product_id IN
    <foreach collection="ids"
             item="id"
             open="(" separator="," close=")">
        #{id}
    </foreach>
</if>
```

Guard bao quanh cả `AND product_id IN` và vòng lặp. Như vậy không để lại một mảnh cú pháp khi vòng lặp không tạo nội dung.

Tuy nhiên, cấu hình trên chỉ đúng nếu bỏ lọc cho cả hai trạng thái là điều đã được quyết định. Nó không phù hợp một cách tự động với truy vấn “đọc các ID được chọn”.

Trong OGNL, kiểm tra `ids != null` trước giúp biểu thức phía sau không gọi `size()` trên collection NULL.

Không dùng:

```xml
<if test="ids">
    ...
</if>
```

để mặc định kiểm tra danh sách có phần tử. Một đối tượng collection không NULL không được coi như điều kiện “size lớn hơn 0” chỉ vì người viết mong muốn như vậy.

## 5. Dữ liệu thực hành

```sql
CREATE TABLE product (
    product_id BIGINT PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    category_id BIGINT,
    product_name VARCHAR(150) NOT NULL,
    active BOOLEAN NOT NULL
);

INSERT INTO product (
    product_id, tenant_id, category_id, product_name, active
)
VALUES
    (101, 1, 10, 'Sổ tay', TRUE),
    (102, 1, 20, 'Bút máy', TRUE),
    (103, 1, NULL, 'Sản phẩm chưa phân loại', FALSE),
    (201, 2, 10, 'Sổ tenant khác', TRUE);
```

Điều kiện tenant được giữ độc lập với danh sách ID. Một ID có trong đầu vào không tự chứng minh bản ghi đó thuộc phạm vi caller được phép đọc hoặc sửa.

`category_id` cho phép NULL để minh họa thêm sự khác nhau giữa phần tử NULL trong danh sách và điều kiện SQL `IS NULL`.

## 6. JavaBean và interface mapper

### 6.1. ProductView

```java
package example.products;

public class ProductView {
    private Long id;
    private Long categoryId;
    private String name;
    private Boolean active;

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public Long getCategoryId() {
        return categoryId;
    }

    public void setCategoryId(Long categoryId) {
        this.categoryId = categoryId;
    }

    public String getName() {
        return name;
    }

    public void setName(String name) {
        this.name = name;
    }

    public Boolean getActive() {
        return active;
    }

    public void setActive(Boolean active) {
        this.active = active;
    }
}
```

### 6.2. ProductMapper

```java
package example.products;

import java.util.List;
import org.apache.ibatis.annotations.Param;

public interface ProductMapper {
    List<ProductView> findSelected(
        @Param("tenantId") Long tenantId,
        @Param("ids") List<Long> ids
    );

    List<ProductView> searchOptionalIds(
        @Param("tenantId") Long tenantId,
        @Param("ids") List<Long> ids
    );

    int disableSelected(
        @Param("tenantId") Long tenantId,
        @Param("ids") List<Long> ids
    );
}
```

Dùng `@Param("ids")` làm tên collection rõ ràng. Nếu tên tham số đổi, phải cập nhật cả biểu thức guard lẫn `collection="..."`.

Các quy ước tên như `list` hoặc `collection` trong một số chữ ký không thay thế việc hiểu tên thực tế mà mapper đang sử dụng. Một tên sai không phải một danh sách rỗng hợp lệ để tùy ý bỏ qua.

## 7. Mapping tập ID được chọn: không có phần tử thì không có hàng

Các XML của bài được đặt trong:

```xml
<mapper namespace="example.products.ProductMapper">
    <!-- ResultMap và các statement đặt tại đây. -->
</mapper>
```

Khai báo kết quả:

```xml
<resultMap id="productViewMap"
           type="example.products.ProductView"
           autoMapping="false">
    <id property="id" column="product_id"/>
    <result property="categoryId" column="category_id"/>
    <result property="name" column="product_name"/>
    <result property="active" column="active"/>
</resultMap>
```

Statement:

```xml
<select id="findSelected" resultMap="productViewMap">
    SELECT product_id, category_id, product_name, active
    FROM product
    WHERE tenant_id = #{tenantId}
    <choose>
        <when test="ids != null and ids.size() &gt; 0">
            AND product_id IN
            <foreach collection="ids"
                     item="id"
                     open="(" separator="," close=")">
                #{id}
            </foreach>
        </when>
        <otherwise>
            AND 1 = 0
        </otherwise>
    </choose>
    ORDER BY product_id
</select>
```

Ở dịch vụ, NULL được xem là đầu vào không hợp lệ và collection rỗng có thể được trả ngay. Nhánh mặc định trong XML còn giữ tính chất không mở rộng truy vấn nếu mapper được gọi trực tiếp với NULL hoặc rỗng.

`AND 1 = 0` là một điều kiện sai tường minh. Không cần dùng một ID đặc biệt như `-1` rồi giả định hệ thống sẽ không bao giờ có ID đó.

Hai cách có cùng ý nghĩa tập kết quả nhưng khác chi phí:

| Cách xử lý danh sách rỗng | Kết quả | Có thực thi SQL không? |
|---|---|---|
| Dịch vụ trả ngay danh sách rỗng | Không có phần tử | Không |
| Mapper dùng nhánh `AND 1 = 0` | Không có hàng | Có một câu SQL |

Nhánh trong mapper không tự thực hiện validation ở tầng dịch vụ. Cần giữ rõ trách nhiệm của mỗi lớp.

## 8. NULL bỏ lọc, rỗng trả không có hàng

Với hợp đồng tìm kiếm tùy chọn, có thể dùng:

```xml
<select id="searchOptionalIds" resultMap="productViewMap">
    SELECT product_id, category_id, product_name, active
    FROM product
    WHERE tenant_id = #{tenantId}

    <if test="ids != null">
        <choose>
            <when test="ids.size() &gt; 0">
                AND product_id IN
                <foreach collection="ids"
                         item="id"
                         open="(" separator="," close=")">
                    #{id}
                </foreach>
            </when>
            <otherwise>
                AND 1 = 0
            </otherwise>
        </choose>
    </if>

    ORDER BY product_id
</select>
```

Ba kết quả của tenant 1:

| ids | Điều kiện thêm | Kết quả mẫu |
|---|---|---|
| NULL | Không thêm bộ lọc ID | `101`, `102`, `103` |
| `[]` | `AND 1 = 0` | Không có hàng |
| `[101, 103]` | `AND product_id IN (?, ?)` | `101`, `103` |

Không nên tự chuyển NULL thành `Collections.emptyList()` trước khi gọi phương thức này nếu cần giữ hai ý nghĩa khác nhau. Ngược lại, một API khác có thể chủ động gộp hai trạng thái; điều quan trọng là làm rõ hợp đồng.

Ví dụ không có phân trang để tập trung vào chính sách collection. Trong một chức năng danh sách lớn, cần bổ sung giới hạn và thứ tự theo hợp đồng truy vấn, nhất là ở nhánh NULL bỏ lọc ID.

## 9. Chuẩn hóa danh sách ở dịch vụ

Với truy vấn theo tập ID được chọn, có thể xác định chính sách:

- NULL: từ chối.
- Rỗng: trả kết quả rỗng.
- Phần tử NULL hoặc ID không hợp lệ: từ chối.
- ID lặp: loại trùng vì điều kiện IN có ngữ nghĩa tập hợp.

Một helper minh họa:

```java
private static java.util.List<Long> normalizeSelectedIds(
        java.util.List<Long> ids) {
    if (ids == null) {
        throw new IllegalArgumentException("Danh sách ID phải được truyền rõ");
    }

    java.util.List<Long> snapshot = new java.util.ArrayList<>(ids);
    for (Long id : snapshot) {
        if (id == null || id <= 0) {
            throw new IllegalArgumentException("ID phải là số dương khác null");
        }
    }

    return new java.util.ArrayList<>(
        new java.util.LinkedHashSet<>(snapshot)
    );
}
```

Quy tắc ID dương là lựa chọn của ví dụ, không phải yêu cầu chung của MyBatis. Chỉ áp dụng nó nếu miền ID thực tế có quy tắc đó.

Tạo một bản sao cũng giúp tránh việc caller thay đổi cùng danh sách trong lúc mapper đang tạo SQL và tham số. Không chia sẻ một collection đang bị sửa đồng thời cho quá trình binding.

Loại trùng ở đây giảm placeholder dư và giữ thứ tự đầu vào trong danh sách đã chuẩn hóa. Tuy nhiên, SQL vẫn trả theo `ORDER BY product_id`; nó không tự giữ thứ tự của danh sách IN.

## 10. Gọi mapper sau khi xử lý collection rỗng

Đoạn mã sau nằm trong một phương thức đã có `SqlSessionFactory sqlSessionFactory` và dữ liệu tenant phù hợp:

```java
java.util.List<Long> requestedIds =
    java.util.Arrays.asList(103L, 101L, 101L);
java.util.List<Long> ids = normalizeSelectedIds(requestedIds);

java.util.List<ProductView> result;
if (ids.isEmpty()) {
    result = java.util.Collections.emptyList();
} else {
    try (org.apache.ibatis.session.SqlSession session =
             sqlSessionFactory.openSession()) {
        ProductMapper mapper = session.getMapper(ProductMapper.class);
        result = mapper.findSelected(1L, ids);
    }
}
```

Với dữ liệu mẫu, kết quả gồm sản phẩm `101` và `103` theo thứ tự SQL. ID trùng trong đầu vào không tạo hai bản sao của cùng sản phẩm do chính điều kiện IN.

Nếu đầu vào có ID không tồn tại hoặc không thuộc tenant, kết quả có thể ít hơn số ID phân biệt. Không coi việc số hàng thấp hơn độ dài danh sách là lỗi ánh xạ một cách tự động.

Khi dịch vụ cần phân biệt ID không tồn tại với ID không thuộc phạm vi, phải có quy tắc nghiệp vụ phù hợp; không được bỏ điều kiện tenant để làm số lượng kết quả khớp đầu vào.

## 11. Với UPDATE, không để danh sách rỗng biến thành phạm vi rộng hơn

Một mapper cập nhật tập được chọn có thể giữ cấu trúc:

```xml
<update id="disableSelected">
    UPDATE product
    SET active = FALSE
    WHERE tenant_id = #{tenantId}
    <choose>
        <when test="ids != null and ids.size() &gt; 0">
            AND product_id IN
            <foreach collection="ids"
                     item="id"
                     open="(" separator="," close=")">
                #{id}
            </foreach>
        </when>
        <otherwise>
            AND 1 = 0
        </otherwise>
    </choose>
</update>
```

Dịch vụ có thể dùng cùng helper cho hợp đồng tập chọn, rồi trả `0` ngay khi danh sách rỗng. Nhánh trong XML vẫn không biến rỗng thành cập nhật toàn tenant nếu có một đường gọi trực tiếp.

Cách viết chỉ có:

```xml
<if test="ids != null and ids.size() &gt; 0">
    AND product_id IN ...
</if>
```

sẽ bỏ toàn bộ điều kiện ID khi danh sách rỗng. Nếu UPDATE chỉ còn điều kiện tenant, phạm vi đã khác yêu cầu “cập nhật các ID được chọn”.

Validation và điều kiện SQL cần nhất quán với nhau. Không dùng việc truy vấn rỗng không báo lỗi như bằng chứng rằng mapper đã giữ đúng phạm vi.

Nếu cập nhật được chia thành nhiều lô, giao dịch cần phản ánh yêu cầu cùng thành công hoặc cùng thất bại của thao tác nghiệp vụ. Số hàng bị tác động còn phụ thuộc bản ghi thực sự khớp và ngữ nghĩa cập nhật của môi trường, không đơn giản bằng độ dài danh sách đầu vào.

## 12. nullable của foreach không quyết định ý nghĩa bộ lọc

Từ MyBatis 3.5.9, `foreach` có thuộc tính `nullable`; cấu hình toàn cục có `nullableOnForEach`. Ví dụ:

```xml
<foreach collection="ids"
         item="id"
         nullable="true"
         open="AND product_id IN ("
         separator=","
         close=")">
    #{id}
</foreach>
```

`nullable="true"` cho phép bỏ qua vòng lặp khi biểu thức collection được đánh giá ra NULL, thay vì xử lý như một lỗi collection NULL theo chính sách không cho phép.

Khi không chỉ định thuộc tính cục bộ, thiết lập toàn cục có thể được dùng. Mặc định của `nullableOnForEach` là `false`; cần đối chiếu phiên bản và cấu hình ứng dụng thực tế trước khi sử dụng thuộc tính này.

Điều cần phân biệt:

| Cơ chế | Điều nó giải quyết |
|---|---|
| `nullable` | Cách foreach xử lý collection được đánh giá ra NULL |
| Kiểm tra size/isEmpty | Có phần tử để lặp hay không |
| Choose/if hoặc xử lý dịch vụ | Bộ lọc nên bị bỏ, trả tập rỗng hay bị từ chối |
| Kiểm tra từng phần tử | Giá trị bên trong danh sách có hợp lệ không |

Nullable không tự thêm `AND 1 = 0`, không tạo một tập rỗng theo nghiệp vụ và không kiểm tra mọi phần tử. Nó cũng không sửa một tên tham số sai hay mọi lỗi truy cập đường dẫn lồng nhau trong biểu thức collection.

Nếu `AND product_id IN` đặt ngoài foreach, cho phép bỏ vòng lặp NULL vẫn có thể để lại SQL thiếu. Nếu cả điều kiện nằm trong `open`, bỏ vòng lặp lại có thể làm điều kiện biến mất. Cần chọn chính sách trước rồi mới chọn cấu trúc phù hợp.

## 13. Phần tử NULL và logic ba giá trị của SQL

Giả sử một danh sách danh mục là:

```text
[10, NULL]
```

Nó không tương đương với:

```sql
category_id = 10 OR category_id IS NULL
```

SQL:

```sql
category_id IN (10, NULL)
```

không tự xem NULL là một giá trị so sánh bằng NULL. Hàng `category_id IS NULL` không được chọn chỉ vì danh sách có một phần tử NULL.

Nếu nghiệp vụ cần “danh mục thuộc tập hoặc chưa phân loại”, nên mô hình hóa bằng hai dữ liệu rõ ràng:

```text
categoryIds = [10]
includeUncategorized = true
```

Sau đó tạo nhóm điều kiện có ngoặc tương ứng khi cần. Khi tập categoryIds rỗng, nhánh `IS NULL` vẫn có thể hợp lệ nếu cờ được bật; đó là một bảng chính sách cần quyết định riêng, không dùng nguyên guard của productIds một cách máy móc.

Đối với ID bắt buộc khác NULL của ví dụ, từ chối phần tử NULL ở dịch vụ giữ hợp đồng đơn giản hơn việc để driver bind một giá trị NULL rồi dựa vào kết quả SQL.

## 14. NOT IN cần chính sách riêng cho tập rỗng và NULL

Với điều kiện loại trừ:

```sql
product_id NOT IN (101, NULL)
```

những ID khác 101 không vì thế đều được chọn. Thành phần so sánh với NULL có thể làm biểu thức trở thành UNKNOWN; WHERE chỉ giữ những hàng thỏa TRUE. Kết quả có thể khác xa ý định loại trừ một danh sách ID thông thường.

Không tự dùng cùng danh sách chưa kiểm tra cho IN và NOT IN.

Nếu hợp đồng là “loại các ID đã truyền”, thì:

- Danh sách loại trừ rỗng thường nghĩa là không loại bản ghi nào theo danh sách đó.
- Danh sách loại trừ NULL phải được định nghĩa là không yêu cầu hoặc lỗi.
- Phần tử NULL cần được từ chối hoặc chuyển thành một chính sách SQL rõ ràng.

Với cột có thể NULL, ngay cả `NOT IN` chỉ chứa giá trị không NULL cũng không tự chọn những hàng có cột NULL. Nếu muốn giữ chúng, cần biểu thức như `... OR category_id IS NULL` được nhóm đúng với các điều kiện chung.

Không thay một `NOT IN` rỗng bằng điều kiện sai của IN rỗng. Hai phép toán có ý nghĩa tập hợp khác nhau:

```text
x thuộc tập rỗng       → không có phần tử phù hợp
x không thuộc tập rỗng → không loại x vì tập đó
```

Các trạng thái SQL NULL vẫn cần được xem riêng bên cạnh ý nghĩa tập hợp đó.

## 15. Collection trong DTO, array và Map

Khi mapper nhận:

```java
search(@Param("filter") SearchFilter filter)
```

và danh sách ở `filter.ids`, guard cần bảo vệ cả đối tượng chứa nếu nó được phép NULL:

```xml
<when test="filter != null and filter.ids != null and filter.ids.size() &gt; 0">
    ...
</when>
```

Một guard cho `ids` không tự áp dụng vào một đường dẫn khác. Các placeholder và `collection` cũng phải dùng đúng đường dẫn.

Các cấu trúc Java khác nhau có cách kiểm tra phù hợp:

| Dữ liệu | Ví dụ kiểm tra trước khi lặp |
|---|---|
| `List` hoặc `Set` | Khác NULL và `size() > 0` hoặc không `isEmpty()` |
| Array | Khác NULL và `length > 0` |
| Map | Khác NULL và không `isEmpty()`, đồng thời xác định rõ muốn lặp key hay value |

Không thay một chuỗi `"101,103"` vào vị trí `List<Long>` rồi mong foreach tự phân tách. Binding một chuỗi vào một placeholder IN cũng không tạo hai tham số số nguyên.

Cần parse và kiểm tra dữ liệu đầu vào thành kiểu Java đúng. Không ghép danh sách thô vào SQL bằng `${...}` để tránh mô hình collection.

## 16. Danh sách lớn và chia nhóm không được làm đổi chính sách rỗng

Danh sách có hàng nghìn ID có thể gặp giới hạn số tham số, kích thước SQL hoặc chi phí kế hoạch theo hệ quản trị và driver. Sau khi xử lý NULL, rỗng, phần tử và loại trùng, có thể cần một giới hạn nghiệp vụ hoặc chiến lược tải phù hợp.

Nếu chia thành nhiều nhóm trong cùng biểu thức:

```text
IN nhóm 1 OR IN nhóm 2
```

cần có ngoặc để các điều kiện chung vẫn áp dụng cho toàn bộ các nhóm.

Với loại trừ, cách kết hợp tương ứng là:

```text
NOT IN nhóm 1 AND NOT IN nhóm 2
```

khi các phần tử không NULL và hợp đồng phù hợp. Dùng OR như IN sẽ làm thay đổi ý nghĩa loại trừ.

Nếu chia thành nhiều truy vấn, việc hợp nhất cần giữ đúng tính duy nhất, thứ tự và phân trang toàn cục. Chạy LIMIT riêng trên mỗi nhóm rồi nối kết quả không tự tạo một trang đúng của cả tập.

Một số cơ sở dữ liệu có cách truyền tập giá trị bằng array, bảng tạm hoặc cơ chế khác. Dù chọn cách nào, NULL và tập rỗng vẫn cần chính sách rõ; công nghệ truyền tham số không thay thế ý nghĩa của đầu vào.

## 17. Ma trận quan sát hành vi

Với tenant 1 và các mapper của bài:

| Đầu vào | findSelected qua dịch vụ | searchOptionalIds theo hợp đồng |
|---|---|---|
| NULL | Báo thiếu danh sách | Bỏ bộ lọc ID |
| `[]` | Trả ngay danh sách rỗng | SQL có điều kiện sai, không có hàng |
| `[101]` | Sản phẩm 101 | Sản phẩm 101 |
| `[101, 103]` | Hai sản phẩm tương ứng | Hai sản phẩm tương ứng |
| `[101, 101]` | Một ID sau chuẩn hóa, một bản ghi | Không tự tạo bản sao chỉ vì IN có giá trị lặp |
| `[9999]` | Không có hàng | Không có hàng |
| `[201]` | Không có hàng thuộc tenant 1 | Không có hàng thuộc tenant 1 |
| `[101, NULL]` | Từ chối theo chính sách phần tử | Cần áp dụng chính sách phần tử đã xác định trước mapper |

Với đường gọi mapper trực tiếp của `findSelected`, NULL hoặc rỗng đi vào nhánh `AND 1 = 0`. Điều đó khác cách dịch vụ từ chối NULL hoặc bỏ lượt SQL cho danh sách rỗng; cần biết đang quan sát lớp nào.

Đối chiếu cả SQL cuối, số placeholder, giá trị bind và tập kết quả. Một SQL không lỗi cú pháp nhưng mất điều kiện ID vẫn có thể sai phạm vi.

## 18. Bài tập thực hành

Với dữ liệu và mapper của bài:

1. Chạy luồng chọn ID với NULL, rỗng, một và nhiều ID; mô tả lớp nào xử lý từng trạng thái.
2. So sánh NULL và rỗng trong phương thức tìm kiếm tùy chọn; xác định vì sao không được chuẩn hóa hai trạng thái giống nhau trong hợp đồng này.
3. Phân tích hai vị trí đặt `AND product_id IN`: ngoài foreach và trong open; xác định lỗi cú pháp hoặc thay đổi phạm vi khi collection rỗng.
4. Quan sát một danh sách ID lặp và một ID ngoài tenant; đối chiếu số hàng với ý nghĩa của IN cùng bộ lọc chung.
5. Thử thiết kế một bộ lọc danh mục có includeUncategorized thay vì đưa NULL vào danh sách.
6. Phân tích NOT IN với phần tử NULL và đề xuất chính sách loại trừ rõ ràng.
7. Thiết kế cập nhật tập chọn sao cho NULL bị từ chối, rỗng không sửa dữ liệu và mapper không bỏ điều kiện ID ngoài ý muốn.
8. Xây dựng một trường hợp danh sách lớn cần chia nhóm, chỉ ra cách giữ ngoặc, điều kiện chung và thứ tự kết quả.

Xử lý collection đúng bắt đầu từ việc định nghĩa ý nghĩa của NULL, tập rỗng và từng phần tử. Khi chính sách đó rõ, dịch vụ có thể chuẩn hóa hoặc trả sớm, còn mapper tạo một điều kiện hoàn chỉnh và giữ nguyên phạm vi dữ liệu được yêu cầu.