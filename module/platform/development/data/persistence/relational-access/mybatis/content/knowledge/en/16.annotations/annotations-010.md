# Viết SQL động bằng script trong annotation

Một truy vấn tìm kiếm thường có các bộ lọc tùy chọn: nhóm sản phẩm, khoảng giá, từ khóa hoặc danh sách mã. Viết một câu SQL riêng cho mọi tổ hợp sẽ nhanh chóng tạo nhiều phương thức gần giống nhau. MyBatis cho phép đặt SQL động trong annotation bằng thẻ `<script>`, sau đó dùng các thẻ điều kiện để tạo câu SQL phù hợp với từng lời gọi.

Các giá trị vẫn được bind qua `#{...}`. Phần động quyết định cấu trúc SQL, còn dữ liệu đầu vào đi qua cơ chế tham số JDBC như ở truy vấn tĩnh.

## 1. Script trong annotation hoạt động như thế nào?

Với language driver XML mặc định của MyBatis, một chuỗi SQL bắt đầu bằng `<script>` được xử lý như nội dung SQL động:

```java
@Select("""
    <script>
    SELECT id, display_name
    FROM product
    <where>
      <if test="categoryId != null">
        AND category_id = #{categoryId}
      </if>
    </where>
    ORDER BY id
    </script>
    """)
```

Mỗi lần gọi mapper, MyBatis đánh giá biểu thức trong `test`, dựng SQL cuối cùng và tạo các tham số cần bind.

```text
Tham số mapper
    -> Đánh giá các nhánh script
    -> Tạo SQL có các placeholder ?
    -> Bind giá trị theo nhánh đã chọn
    -> Chạy qua JDBC
    -> Ánh xạ kết quả
```

Ví dụ, nếu `categoryId = 10`, truy vấn có `WHERE category_id = ?`. Nếu `categoryId = null`, điều kiện đó không được đưa vào SQL.

Không đặt một tài liệu mapper XML hoàn chỉnh vào annotation. Bên trong `<script>` là SQL và các dynamic SQL tag được language driver hỗ trợ, không phải `<mapper>` hay một phần tử `<select>` mới. Cơ chế khai báo `<sql>` và xử lý `<include>` trong file XML mapper cũng không nên được xem là có thể sao chép nguyên vào script annotation.

## 2. Ví dụ hoàn chỉnh: tìm sản phẩm với bộ lọc tùy chọn

Giả sử bảng `product` có các cột `id`, `category_id`, `display_name`, `unit_price`. Đối tượng kết quả là một JavaBean:

```java
package example.model;

import java.math.BigDecimal;

public class ProductView {
    private Long id;
    private String displayName;
    private BigDecimal unitPrice;

    public ProductView() {
    }

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public String getDisplayName() {
        return displayName;
    }

    public void setDisplayName(String displayName) {
        this.displayName = displayName;
    }

    public BigDecimal getUnitPrice() {
        return unitPrice;
    }

    public void setUnitPrice(BigDecimal unitPrice) {
        this.unitPrice = unitPrice;
    }
}
```

Mapper dùng các tên tham số tường minh:

```java
package example.persistence;

import example.model.ProductView;
import java.math.BigDecimal;
import java.util.List;
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Select;

public interface ProductMapper {

    @Select("""
        <script>
        SELECT id,
               display_name AS displayName,
               unit_price AS unitPrice
        FROM product
        <where>
          <if test="categoryId != null">
            AND category_id = #{categoryId}
          </if>
          <if test="minPrice != null">
            AND unit_price &gt;= #{minPrice}
          </if>
          <if test="maxPrice != null">
            AND unit_price &lt;= #{maxPrice}
          </if>
          <if test="keyword != null and keyword.trim().length() > 0">
            <bind name="namePattern" value="'%' + keyword.trim() + '%'"/>
            AND display_name LIKE #{namePattern}
          </if>
        </where>
        ORDER BY id
        </script>
        """)
    List<ProductView> search(
            @Param("categoryId") Long categoryId,
            @Param("minPrice") BigDecimal minPrice,
            @Param("maxPrice") BigDecimal maxPrice,
            @Param("keyword") String keyword);
}
```

Ví dụ dùng text block, có từ Java 15. Alias trong SQL giúp các cột `displayName`, `unitPrice` khớp tên thuộc tính Java mà không phụ thuộc vào việc có bật quy tắc chuyển dấu gạch dưới sang camel case hay không.

Một số lời gọi:

```java
mapper.search(10L, null, null, null);
mapper.search(null, new BigDecimal("100000"), null, null);
mapper.search(10L, null, new BigDecimal("500000"), "keyboard");
```

Với lời gọi thứ ba, SQL có hình dạng:

```sql
SELECT id,
       display_name AS displayName,
       unit_price AS unitPrice
FROM product
WHERE category_id = ?
  AND unit_price <= ?
  AND display_name LIKE ?
ORDER BY id
```

Giá trị bind tương ứng là `10`, `500000`, `%keyboard%`. MyBatis không cần chèn các giá trị này trực tiếp vào chuỗi SQL.

Nếu mọi bộ lọc đều vắng mặt, truy vấn ví dụ đọc toàn bộ sản phẩm theo thứ tự `id`. Đây phải là một quyết định của API. Với dữ liệu lớn, tầng dịch vụ có thể yêu cầu ít nhất một bộ lọc hoặc áp dụng phân trang theo thiết kế của hệ thống.

## 3. <if>: thêm từng điều kiện độc lập

Mỗi `<if>` được đánh giá riêng. Nếu ba điều kiện cùng đúng, cả ba đoạn SQL được đưa vào kết quả.

```xml
<if test="minPrice != null">
  AND unit_price &gt;= #{minPrice}
</if>
<if test="maxPrice != null">
  AND unit_price &lt;= #{maxPrice}
</if>
```

Kiểm tra `!= null` phù hợp với bộ lọc số tùy chọn vì `0` vẫn là một giá trị có ý nghĩa. Không nên viết điều kiện theo cách chỉ thêm bộ lọc khi giá trị được xem là đúng hoặc khác không, nếu giá bằng không là đầu vào hợp lệ.

Tương tự, một tham số `Boolean` tùy chọn có ba trạng thái: không lọc, lọc `true`, lọc `false`. Điều kiện kiểm tra sự hiện diện phải phân biệt `null` với `false`, thay vì chỉ kiểm tra giá trị đúng.

Nếu có nhiều tham số mapper, dùng `@Param` và để tên trong `test`, `#{...}` nhất quán:

```text
@Param("minPrice")
    -> test="minPrice != null"
    -> #{minPrice}
```

Nếu đặt một đối tượng điều kiện dưới tên `filter`, đường dẫn tương ứng sẽ là `filter.minPrice`, không phải mặc nhiên vẫn là `minPrice`.

Biểu thức trong `test` thuộc ngôn ngữ biểu thức OGNL mà MyBatis dùng cho dynamic SQL; nó không phải một đoạn Java được trình biên dịch Java kiểm tra như thân phương thức. Lỗi tên thuộc tính có thể chỉ xuất hiện khi script được đánh giá.

## 4. <where>: quản lý WHERE và AND/OR đầu tiên

Cách ghép thủ công sau có vấn đề:

```xml
WHERE
<if test="categoryId != null">
  AND category_id = #{categoryId}
</if>
```

Nếu không có bộ lọc, SQL kết thúc bằng `WHERE`. Nếu có bộ lọc, SQL có thể thành `WHERE AND ...`.

`<where>` giải quyết phần cấu trúc này:

```xml
<where>
  <if test="categoryId != null">
    AND category_id = #{categoryId}
  </if>
  <if test="minPrice != null">
    AND unit_price &gt;= #{minPrice}
  </if>
</where>
```

Nó chỉ thêm `WHERE` khi phần bên trong tạo nội dung và loại từ nối `AND` hoặc `OR` ở đầu theo quy tắc xử lý của nó. Nhờ đó, các nhánh có thể viết nhất quán với `AND` ở đầu.

`<where>` không tự sửa mọi lỗi logic. Ví dụ:

```sql
category_id = ? AND display_name LIKE ? OR sku LIKE ?
```

không có cùng nghĩa với:

```sql
category_id = ? AND (display_name LIKE ? OR sku LIKE ?)
```

Khi có nhóm điều kiện kết hợp `AND` và `OR`, người viết phải đặt dấu ngoặc theo đúng nghiệp vụ. Dynamic tag quản lý việc ghép chuỗi, không suy luận thứ tự ưu tiên mong muốn.

## 5. <choose>: chọn một nhánh thay vì cộng mọi nhánh

`<choose>`, `<when>`, `<otherwise>` thích hợp khi các lựa chọn loại trừ nhau. Ví dụ chọn cách sắp xếp từ một tập giá trị cho phép:

```xml
ORDER BY
<choose>
  <when test="sortKey == 'PRICE_ASC'">
    unit_price ASC, id ASC
  </when>
  <when test="sortKey == 'PRICE_DESC'">
    unit_price DESC, id ASC
  </when>
  <otherwise>
    id ASC
  </otherwise>
</choose>
```

Để dùng đoạn này, phương thức mapper cần thêm tham số `@Param("sortKey") String sortKey`, đồng thời thay `ORDER BY id` trong script bằng phần chọn trên.

`<choose>` lấy nhánh `<when>` đầu tiên thỏa điều kiện; nếu không có nhánh nào thỏa thì dùng `<otherwise>`. Đây là khác biệt với nhiều `<if>` độc lập, nơi nhiều nhánh có thể cùng được thêm.

Các tên cột và hướng sắp xếp trong ví dụ đều do developer viết cố định. Không ghép trực tiếp giá trị request bằng `${sortKey}`. Tên cột không phải giá trị có thể bind bằng `#{sortKey}`, nên một tập lựa chọn SQL cố định là cách thể hiện rõ và dễ kiểm tra.

Cột `id` được thêm để phân định thứ tự khi nhiều sản phẩm cùng giá. Nếu thứ tự của các giá trị SQL `NULL` ảnh hưởng giao diện hoặc phân trang, cần xác định thêm quy tắc phù hợp với cơ sở dữ liệu đang dùng.

## 6. <foreach>: tạo điều kiện IN

Một danh sách mã cần được mở rộng thành nhiều placeholder, không phải một placeholder duy nhất:

```java
@Select("""
    <script>
    SELECT id,
           display_name AS displayName,
           unit_price AS unitPrice
    FROM product
    <where>
      <choose>
        <when test="ids != null and ids.size() > 0">
          id IN
          <foreach collection="ids" item="itemId"
                   open="(" separator="," close=")">
            #{itemId}
          </foreach>
        </when>
        <otherwise>
          1 = 0
        </otherwise>
      </choose>
    </where>
    ORDER BY id
    </script>
    """)
List<ProductView> findByIds(@Param("ids") List<Long> ids);
```

Đoạn phương thức này được thêm vào `ProductMapper` của ví dụ đầu.

Với `ids = [3, 7, 9]`, phần điều kiện trở thành:

```sql
WHERE id IN (?, ?, ?)
```

Các phần quan trọng:

| Thuộc tính | Ý nghĩa |
| --- | --- |
| `collection="ids"` | Tên danh sách được lấy từ ngữ cảnh tham số |
| `item="itemId"` | Tên biến đại diện cho từng phần tử |
| `open="("`, `close=")"` | Dấu bao quanh danh sách |
| `separator=","` | Dấu phân cách giữa các phần tử |
| `#{itemId}` | Bind từng giá trị độc lập |

### Quyết định rõ khi danh sách rỗng

Trong ví dụ, danh sách null hoặc rỗng có nghĩa là không có mã nào được yêu cầu, nên truy vấn dùng `1 = 0` và trả danh sách rỗng.

Không nên chỉ bỏ toàn bộ điều kiện `IN` khi collection rỗng nếu điều đó vô tình biến truy vấn thành lấy tất cả sản phẩm. Cũng không nên để SQL thành `id IN ()` hoặc còn lại một đoạn `id IN` chưa hoàn chỉnh.

Việc một tùy chọn cho phép `<foreach>` chấp nhận collection null không tự xác định được ý nghĩa nghiệp vụ của một collection rỗng và không sửa các phần SQL nằm bên ngoài vòng lặp. Xử lý tại nhánh bao quanh vẫn cần được thiết kế rõ.

Một danh sách rất lớn tạo nhiều placeholder và có thể chạm giới hạn tham số của driver hoặc cơ sở dữ liệu. Khi đó cần chia lô hoặc chọn chiến lược truy vấn khác theo hệ quản trị, không chỉ tiếp tục tăng kích thước collection.

`ORDER BY id` trong ví dụ sắp theo mã tăng dần, không bảo toàn thứ tự đầu vào của danh sách `ids`. Nếu API yêu cầu thứ tự đầu vào, đó là một yêu cầu bổ sung cần được triển khai riêng.

## 7. <bind>: tạo giá trị trung gian rồi vẫn bind như dữ liệu

Trong truy vấn tìm kiếm, đoạn:

```xml
<bind name="namePattern" value="'%' + keyword.trim() + '%'"/>
AND display_name LIKE #{namePattern}
```

tạo một biến tên `namePattern` trong ngữ cảnh dynamic SQL. Giá trị cuối cùng vẫn đi qua `#{namePattern}`, nên nó được bind vào JDBC thay vì ghép thành cú pháp SQL.

`<bind>` hữu ích để tránh lặp cùng một phép tạo giá trị trong nhiều chỗ, nhưng không phải một lớp xác thực nghiệp vụ. Tầng dịch vụ vẫn cần quyết định độ dài từ khóa, phạm vi tìm kiếm và việc có chấp nhận truy vấn quá rộng hay không.

Ngoài ra, bind parameter không làm ký tự `%` và `_` mất ý nghĩa wildcard của `LIKE`. Nếu người dùng nhập `%`, truy vấn mẫu có thể khớp phạm vi rộng. Nếu API yêu cầu tìm đúng ký tự, cần thiết kế quy tắc escape wildcard và mệnh đề `ESCAPE` phù hợp với cơ sở dữ liệu. Đây là yêu cầu ngữ nghĩa tìm kiếm, khác với việc phòng ghép dữ liệu thành SQL.

## 8. <set>: cập nhật các trường được cung cấp

Script không chỉ dành cho `@Select`. Với `@Update`, `<set>` thêm `SET` và loại dấu phẩy thừa cuối danh sách phép gán:

```java
import org.apache.ibatis.annotations.Update;

@Update("""
    <script>
    UPDATE product
    <set>
      <if test="displayName != null">
        display_name = #{displayName},
      </if>
      <if test="unitPrice != null">
        unit_price = #{unitPrice},
      </if>
    </set>
    WHERE id = #{id}
    </script>
    """)
int updateFields(
        @Param("id") long id,
        @Param("displayName") String displayName,
        @Param("unitPrice") BigDecimal unitPrice);
```

Phương thức này được đặt trong mapper đã có các import của ví dụ đầu, và thêm import `Update` ở đầu file.

Cần bảo vệ hợp đồng đầu vào tại tầng dịch vụ trước khi gọi mapper:

```java
if (displayName == null && unitPrice == null) {
    throw new IllegalArgumentException("At least one field must be supplied");
}
if (displayName != null && displayName.isBlank()) {
    throw new IllegalArgumentException("displayName must not be blank");
}
if (unitPrice != null && unitPrice.signum() < 0) {
    throw new IllegalArgumentException("unitPrice must not be negative");
}

int affectedRows = mapper.updateFields(id, displayName, unitPrice);
```

Nếu mọi nhánh trong `<set>` đều bị bỏ, `<set>` không thể tự nghĩ ra một phép gán hợp lệ. SQL sẽ thiếu phần cập nhật cần thiết. Có thể từ chối đầu vào hoặc bỏ qua thao tác theo hợp đồng API, nhưng không để việc đó xảy ra tình cờ ở cơ sở dữ liệu.

`WHERE id = #{id}` được giữ cố định trong ví dụ để phạm vi cập nhật luôn được xác định. Không đặt điều kiện định danh duy nhất vào một nhánh có thể bị loại nếu việc đó dẫn tới cập nhật toàn bảng.

### null nghĩa là bỏ qua hay gán NULL?

Trong script trên, `displayName = null` nghĩa là không cập nhật tên. Nó không có nghĩa là gán cột thành SQL `NULL`.

Nếu API cần phân biệt “không gửi trường” với “gửi trường để xóa giá trị”, cần một mô hình patch có dấu hiệu hiện diện riêng. Chỉ một tham chiếu nullable không biểu diễn được cả hai ý nghĩa đó mà không có thêm quy ước.

## 9. <trim> cho quy tắc ghép tùy chỉnh

`<where>` và `<set>` là các dạng ghép thường gặp. `<trim>` cho phép điều khiển chi tiết hơn phần tiền tố, hậu tố và phần cần loại bỏ:

```xml
<trim prefix="WHERE" prefixOverrides="AND |OR ">
  <if test="categoryId != null">
    AND category_id = #{categoryId}
  </if>
  <if test="minPrice != null">
    AND unit_price &gt;= #{minPrice}
  </if>
</trim>
```

Dạng tương đương cho phần cập nhật có thể dùng:

```xml
<trim prefix="SET" suffixOverrides=",">
  <if test="displayName != null">
    display_name = #{displayName},
  </if>
  <if test="unitPrice != null">
    unit_price = #{unitPrice},
  </if>
</trim>
```

Khoảng trắng trong các mẫu override có ý nghĩa đối với việc nhận diện phần cần loại. Nếu `<where>` hoặc `<set>` đã diễn đạt đúng yêu cầu, dùng chúng thường dễ hiểu hơn một cấu hình trim tùy chỉnh.

## 10. Escape XML trong chuỗi Java

Script đi qua hai lớp cú pháp: chuỗi Java và XML của language driver. Text block giảm việc escape dấu nháy kép cho Java, nhưng không loại yêu cầu viết XML hợp lệ.

| Nội dung cần biểu diễn | Cách viết thường dùng trong script |
| --- | --- |
| Dấu nhỏ hơn `<` | `&lt;` |
| Toán tử nhỏ hơn hoặc bằng `<=` | `&lt;=` |
| Dấu lớn hơn `>` | Có thể dùng `>` hoặc `&gt;` trong nội dung phù hợp |
| Ký tự `&` | `&amp;` nếu là ký tự văn bản trong XML |

Ví dụ:

```xml
AND unit_price &lt;= #{maxPrice}
```

Sau khi XML được xử lý, SQL thực tế chứa `<=`, không phải chuỗi `&lt;=`.

Có thể dùng CDATA cho một đoạn toán tử hoặc văn bản SQL khi phù hợp, nhưng không bọc toàn bộ các dynamic tag vào CDATA. Nếu `<if>` nằm trong CDATA, nó trở thành văn bản thay vì một phần tử động được xử lý.

Với SQL annotation tĩnh không dùng `<script>`, không áp dụng máy móc mọi quy tắc escape của XML. Cần biết chuỗi đang được language driver xử lý theo hình thức nào.

### Dùng mảng chuỗi với Java cũ hơn

```java
@Select({
    "<script>",
    "SELECT id, display_name AS displayName, unit_price AS unitPrice",
    "FROM product",
    "<where>",
    "  <if test='categoryId != null'>",
    "    AND category_id = #{categoryId}",
    "  </if>",
    "</where>",
    "ORDER BY id",
    "</script>"
})
```

Mỗi phần là một mảnh của cùng một script, không phải một câu truy vấn riêng. Đặt `<script>` ở đầu chuỗi script được cung cấp cho language driver; tránh thêm các ký tự hoặc khoảng trắng dẫn đầu ngoài dự kiến làm chuỗi không được nhận diện theo cách mong muốn.

## 11. Giữ dữ liệu đầu vào tách khỏi cấu trúc SQL

SQL động không đồng nghĩa nối mọi giá trị thành chuỗi. Trong ví dụ:

```xml
<if test="categoryId != null">
  AND category_id = #{categoryId}
</if>
```

developer điều khiển cấu trúc `AND category_id = ...`; người gọi chỉ cung cấp giá trị được bind.

Không đổi thành:

```xml
AND category_id = ${categoryId}
```

`${...}` thực hiện thay văn bản và không tạo tham số JDBC. Với dữ liệu không được kiểm soát phù hợp, nó có thể làm thay đổi cú pháp SQL. Thêm dấu nháy đơn quanh `${...}` không biến cơ chế thay văn bản thành bind parameter.

Đối với cấu trúc như tên cột sắp xếp hoặc một vài kiểu điều kiện, hãy viết các nhánh SQL cố định. Các biểu thức OGNL cũng nên được developer khai báo trong mapper, thay vì dựng một ngôn ngữ truy vấn tùy ý từ chuỗi request.

## 12. Kiểm tra SQL được sinh và kết quả thực thi

Cần xác minh cả cấu trúc được sinh ra lẫn hành vi trên cơ sở dữ liệu. Việc interface Java biên dịch thành công chưa chứng minh mọi nhánh script tạo SQL hợp lệ.

Một ma trận kiểm tra cho ví dụ tìm kiếm:

| Đầu vào | Điều cần xác nhận |
| --- | --- |
| Mọi bộ lọc null | Không có `WHERE` rỗng; phạm vi truy vấn đúng hợp đồng |
| Chỉ có `categoryId` | Một điều kiện và một tham số bind |
| Chỉ có `minPrice = 0` | Bộ lọc vẫn được thêm vì 0 là giá trị hợp lệ |
| Có cả min và max | Hai điều kiện, đúng thứ tự và giá trị bind |
| Từ khóa null hoặc trắng | Không thêm điều kiện `LIKE` |
| Từ khóa có dấu nháy đơn | Được bind như dữ liệu |
| Danh sách mã null hoặc rỗng | Trả kết quả rỗng theo chính sách, không đọc toàn bảng |
| Danh sách có nhiều mã | Đủ placeholder, không thiếu dấu phân cách |
| Cập nhật một trường | Không có dấu phẩy thừa trước `WHERE` |
| Cập nhật không có trường nào | Bị xử lý theo chính sách trước khi gọi SQL |

Có thể dùng `MappedStatement.getBoundSql(...)` để kiểm tra hình dạng SQL và danh sách parameter mapping của từng nhánh mà không thực thi truy vấn. Khi tự tạo map tham số cho dạng kiểm tra này, các khóa phải khớp những tên mà script dùng.

Kiểm tra `BoundSql` không thay thế được kiểm thử tích hợp: nó chưa chứng minh SQL hợp lệ với dialect, kiểu JDBC hay schema thật. Với các nhánh quan trọng, cần gọi mapper trên cơ sở dữ liệu phù hợp và xác nhận dữ liệu kết quả hoặc số dòng bị tác động.

Khi bật logging, hãy đọc cả SQL và giá trị tham số cần thiết để chẩn đoán. Không suy ra lỗi chỉ từ một dòng SQL chứa `?`; placeholder là kết quả bình thường của bind parameter.

## 13. Những lỗi thường gặp

| Biểu hiện | Điểm cần kiểm tra |
| --- | --- |
| `<if>` không được xử lý như mong muốn | Thiếu hoặc đặt sai phần mở đầu `<script>`, hay dùng language driver khác |
| Lỗi parse XML | Dấu `<` hoặc `&` chưa escape, tag chưa đóng, thuộc tính XML không hợp lệ |
| Không tìm được tham số | Tên trong OGNL hoặc `#{...}` không khớp với `@Param` và đường dẫn thuộc tính |
| `WHERE AND ...` | Ghép điều kiện thủ công hoặc cấu trúc `<where>` không đúng |
| `IN ()` hoặc còn đoạn `IN` dở dang | Chưa xử lý collection rỗng ở đúng cấp cấu trúc |
| `UPDATE` không có phép gán | Mọi nhánh `<set>` đều bị loại và chưa có guard đầu vào |
| Truy vấn trả quá nhiều dữ liệu | Bộ lọc bị bỏ ngoài dự kiến hoặc chính sách mặc định quá rộng |
| SQL đúng nhưng kết quả sai logic | Thiếu dấu ngoặc AND/OR, so sánh NULL sai hoặc ngữ nghĩa wildcard chưa rõ |

Nếu `minPrice` lớn hơn `maxPrice`, script vẫn có thể tạo SQL hợp lệ nhưng trả rỗng. Tầng dịch vụ nên quyết định từ chối khoảng giá sai hay chấp nhận tập rỗng; language driver không tự kiểm tra quy tắc đó.

## 14. Khi nào nên chuyển khỏi script annotation?

Script annotation phù hợp khi câu SQL và các nhánh vẫn đủ ngắn để đọc cùng phương thức mapper. Nếu phải theo dõi quá nhiều lớp `<choose>`, `<foreach>`, nhóm điều kiện và mapping phức tạp, việc đặt toàn bộ vào annotation làm review khó hơn.

Có thể chuyển sang XML mapper để tổ chức các mảnh SQL và result map, hoặc dùng SQL provider khi việc sinh SQL bằng Java phù hợp với dự án. Dù chọn hình thức nào, vẫn phải giải quyết cùng các yêu cầu: tên tham số rõ, SQL `NULL` có ý nghĩa xác định, collection rỗng có chính sách, phạm vi cập nhật được bảo vệ và dữ liệu được bind đúng cách.

Một script tốt tạo SQL hợp lệ cho từng nhánh đầu vào được cho phép, đồng thời giữ rõ ranh giới giữa cấu trúc truy vấn do ứng dụng quyết định và giá trị dữ liệu do người gọi cung cấp.