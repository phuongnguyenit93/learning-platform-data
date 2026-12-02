# Dùng bind để chuẩn bị giá trị trong ngữ cảnh SQL động

Khi viết SQL động bằng MyBatis, tham số đầu vào không phải lúc nào cũng có đúng hình dạng mà câu SQL cần. Một từ khóa tìm kiếm có thể cần bỏ khoảng trắng và thêm ký tự `%`; một điều kiện dài có thể cần được tính thành một cờ để dùng lại.

Phần tử `<bind>` cho phép đánh giá một biểu thức OGNL, đặt kết quả vào ngữ cảnh SQL động bằng một tên và tham chiếu tên đó ở các phần tiếp theo của mapper.

Trong chương **SQL động** của module **MYBATIS**, `<bind>` giúp chuẩn bị các giá trị nhỏ, gắn trực tiếp với câu truy vấn, đồng thời giữ việc ánh xạ giá trị sang tham số JDBC rõ ràng. Nó không tạo một đoạn SQL, không sửa đối tượng đầu vào một cách mặc định và không thay thế cơ chế bind tham số của `#{...}`.

## 1. Cú pháp và vai trò của từng phần

Cú pháp cơ bản:

```xml
<bind name="keywordPattern"
      value="'%' + query.keyword + '%'"/>
```

| Thành phần | Ý nghĩa |
| --- | --- |
| `bind` | Phần tử xử lý của MyBatis trong script SQL động. |
| `name` | Tên dùng để lưu kết quả trong ngữ cảnh. |
| `value` | Biểu thức OGNL được đánh giá để tạo kết quả. |
| `keywordPattern` | Tên ví dụ do người viết mapper chọn; sau đó có thể tham chiếu ở các phần tiếp theo. |

Nếu `query.keyword` là `"keyboard"`, giá trị được tạo là:

```text
%keyboard%
```

Có thể dùng giá trị này làm tham số:

```xml
AND name LIKE #{keywordPattern}
```

SQL gửi qua JDBC có dạng:

```sql
AND name LIKE ?
```

Giá trị của placeholder là `"%keyboard%"`. Những ký tự `%` nằm trong giá trị được bind, không phải văn bản được chèn trực tiếp vào câu SQL.

### Hai hành động khác nhau cùng được gọi là bind

Cần phân biệt:

1. `<bind>` đánh giá một biểu thức và đặt tên cho kết quả trong ngữ cảnh MyBatis.
2. `#{keywordPattern}` tạo ánh xạ tham số để JDBC nhận giá trị đó.

`<bind>` không tự tạo placeholder. Ngược lại, một giá trị đã có tên trong ngữ cảnh vẫn có thể bị dùng không an toàn nếu bị chèn bằng `${...}`.

## 2. Dòng thời gian từ tham số Java tới SQL

Ví dụ Mapper:

```java
public interface ProductMapper {
    List<Product> search(
        @Param("query") ProductSearch query
    );
}
```

Giả sử `ProductSearch` là JavaBean có thuộc tính `keyword`.

```xml
<select id="search"
        resultType="com.example.product.Product">
    <bind name="keywordPattern"
          value="'%' + query.keyword + '%'"/>

    SELECT id, name, price
    FROM products
    WHERE name LIKE #{keywordPattern}
</select>
```

Ví dụ này giả định `query` và `query.keyword` đã được xác thực không `null`.

Quá trình xử lý:

```text
Tham số query.keyword = "keyboard"
                   |
                   v
      OGNL tính biểu thức trong bind
                   |
                   v
  Ngữ cảnh có keywordPattern = "%keyboard%"
                   |
                   v
     Tạo SQL với name LIKE ?
                   |
                   v
 JDBC bind "%keyboard%" rồi thực thi
```

Biểu thức trong `<bind>` được tính phía Java khi MyBatis dựng SQL động. Nó không được gửi xuống cơ sở dữ liệu để chạy cho từng hàng.

Nếu kết quả truy vấn có 1.000 hàng, điều đó không có nghĩa biểu thức `<bind>` được tính 1.000 lần theo số hàng trả về. Nó thuộc giai đoạn chuẩn bị statement, không phải biểu thức SQL được cơ sở dữ liệu đánh giá trên từng bản ghi.

## 3. Tên tham số phải phù hợp với chữ ký Mapper

Biểu thức trong `value` dùng cùng ngữ cảnh tham số với các biểu thức OGNL khác trong script.

### Có @Param

Với:

```java
List<Product> search(
    @Param("query") ProductSearch query
);
```

đường dẫn là:

```xml
<bind name="keywordPattern"
      value="'%' + query.keyword + '%'"/>
```

Không viết `keyword` đơn lẻ rồi giả định MyBatis sẽ tự tìm bên trong `query`.

### Một JavaBean làm tham số gốc

Với:

```java
List<Product> search(ProductSearch query);
```

mapper thường truy cập trực tiếp thuộc tính của JavaBean:

```xml
<bind name="keywordPattern"
      value="'%' + keyword + '%'"/>
```

Tên biến `query` trong source Java không có nghĩa XML luôn có một phần tử gốc tên `query`.

### Khi dùng _parameter

`_parameter` tham chiếu đối tượng tham số gốc mà MyBatis đang dùng. Nó không luôn là JavaBean tìm kiếm:

- Với một JavaBean trực tiếp, thuộc tính của JavaBean nằm trên đối tượng gốc.
- Với tham số có tên hoặc nhiều tham số, đối tượng gốc có thể là cấu trúc chứa các tham số đó.

Vì vậy, không sao chép một biểu thức dùng `_parameter.keyword` sang mapper dùng `@Param("query")` mà giữ nguyên đường dẫn.

Đặt tên bằng `@Param` và dùng đường dẫn tường minh thường giúp mapper dễ bảo trì hơn khi chữ ký phương thức thay đổi.

## 4. Chuẩn bị giá trị an toàn khi có null hoặc chuỗi trắng

Đoạn đơn giản:

```xml
<bind name="keywordPattern"
      value="'%' + query.keyword.trim() + '%'"/>
```

sẽ không phù hợp nếu `query` hoặc `keyword` có thể `null`. Ngoài ra, một từ khóa chỉ gồm khoảng trắng có thể trở thành mẫu `"%%"`, làm bộ lọc ít có ý nghĩa.

Có thể tách bước chuẩn hóa và bước tạo mẫu:

```xml
<bind name="normalizedKeyword"
      value="(query == null or query.keyword == null)
             ? null
             : query.keyword.trim()"/>

<bind name="keywordPattern"
      value="(normalizedKeyword == null
              or normalizedKeyword.length() == 0)
             ? null
             : '%' + normalizedKeyword + '%'"/>
```

Sau đó chỉ thêm điều kiện khi có mẫu:

```xml
<where>
    <if test="keywordPattern != null">
        AND name LIKE #{keywordPattern}
    </if>
</where>
```

Các trường hợp:

| Đầu vào | `normalizedKeyword` | `keywordPattern` | Bộ lọc |
| --- | --- | --- | --- |
| `query=null` | `null` | `null` | Không thêm. |
| `keyword=null` | `null` | `null` | Không thêm. |
| `keyword=""` | Chuỗi rỗng | `null` | Không thêm. |
| `keyword="   "` | Chuỗi rỗng | `null` | Không thêm. |
| `keyword="  cable  "` | `"cable"` | `"%cable%"` | Thêm điều kiện. |

Toán tử điều kiện `? :` thuộc biểu thức OGNL. Nó lựa chọn giá trị ở phía Java.

Việc bỏ bộ lọc khi từ khóa trống phải phù hợp với hợp đồng tìm kiếm. Nếu ứng dụng yêu cầu bắt buộc có từ khóa, hãy xác thực và từ chối đầu vào trống thay vì tự chuyển sang truy vấn không có bộ lọc.

### Chuẩn hóa không có nghĩa thay đổi đối tượng đầu vào

`normalizedKeyword` là một giá trị mới trong ngữ cảnh. Đoạn bind trên không gọi setter để thay `query.keyword`.

Do đó:

```xml
AND name LIKE #{keywordPattern}
```

và:

```xml
AND name LIKE #{query.keyword}
```

vẫn lấy hai giá trị khác nhau. Nếu đã chuẩn bị giá trị mới, cần tham chiếu đúng tên của nó.

## 5. Tái sử dụng một giá trị trong nhiều điều kiện

Giả sử người dùng tìm từ khóa trong tên hoặc mô tả sản phẩm:

```xml
<if test="keywordPattern != null">
    AND (
        name LIKE #{keywordPattern}
        OR description LIKE #{keywordPattern}
    )
</if>
```

Không cần lặp lại biểu thức nối chuỗi ở từng nhánh. `keywordPattern` được tính trước rồi dùng ở hai vị trí.

SQL vẫn có hai placeholder:

```sql
AND (
    name LIKE ?
    OR description LIKE ?
)
```

Cả hai nhận cùng giá trị. `<bind>` giúp dùng lại giá trị, không gộp nhiều placeholder thành một placeholder.

Dấu ngoặc rất quan trọng khi nhóm `OR` được ghép với những bộ lọc khác:

```sql
WHERE active = ?
  AND (name LIKE ? OR description LIKE ?)
```

`<bind>` không tự bổ sung dấu ngoặc hoặc sửa độ ưu tiên của `AND` và `OR`.

## 6. Ví dụ hoàn chỉnh: tìm sản phẩm theo nhiều bộ lọc

### Tham số Java

```java
public class ProductSearch {
    private String keyword;
    private BigDecimal minPrice;
    private Boolean active;

    // Getter và setter thông thường.
}
```

Mapper:

```java
public interface ProductMapper {
    List<Product> search(
        @Param("query") ProductSearch query
    );
}
```

`Product` có các thuộc tính tương ứng với cột `id`, `name`, `price`, `active`.

### Mapper XML

```xml
<mapper namespace="com.example.product.ProductMapper">

    <select id="search"
            resultType="com.example.product.Product">

        <bind name="normalizedKeyword"
              value="(query == null or query.keyword == null)
                     ? null
                     : query.keyword.trim()"/>

        <bind name="keywordPattern"
              value="(normalizedKeyword == null
                      or normalizedKeyword.length() == 0)
                     ? null
                     : '%' + normalizedKeyword + '%'"/>

        SELECT id,
               name,
               price,
               active
        FROM products
        <where>
            <if test="keywordPattern != null">
                AND (
                    name LIKE #{keywordPattern}
                    OR description LIKE #{keywordPattern}
                )
            </if>

            <if test="query != null and query.minPrice != null">
                AND price >= #{query.minPrice}
            </if>

            <if test="query != null and query.active != null">
                AND active = #{query.active}
            </if>
        </where>
        ORDER BY id

    </select>

</mapper>
```

Với:

```text
keyword = "  cable  "
minPrice = 0
active = false
```

SQL có dạng:

```sql
SELECT id, name, price, active
FROM products
WHERE (
    name LIKE ?
    OR description LIKE ?
)
AND price >= ?
AND active = ?
ORDER BY id
```

Các tham số lần lượt là:

```text
["%cable%", "%cable%", 0, false]
```

Các trách nhiệm được phân biệt rõ:

- `<bind>` chuẩn bị hai giá trị có tên.
- `<if>` quyết định bộ lọc nào xuất hiện.
- `<where>` xử lý từ khóa `WHERE` và toán tử mở đầu.
- `#{...}` ánh xạ giá trị tới tham số JDBC.

Giá 0 và Boolean `false` vẫn được dùng vì điều kiện kiểm tra `!= null`, không coi chúng là dấu hiệu “không có bộ lọc”.

Nếu mọi bộ lọc vắng mặt, ví dụ này không tạo `WHERE`. Trong ứng dụng thực tế, cần quy định việc tìm không có bộ lọc, phân trang và giới hạn kết quả theo ca sử dụng.

## 7. bind cũng có thể tạo cờ điều kiện

Giá trị bind không bắt buộc là String. Nó có thể là Boolean hoặc một giá trị khác mà biểu thức OGNL tạo ra.

Giả sử đối tượng tìm kiếm có thêm collection `categoryIds`:

```xml
<bind name="hasCategoryFilter"
      value="query != null
             and query.categoryIds != null
             and !query.categoryIds.isEmpty()"/>
```

Sau đó:

```xml
<if test="hasCategoryFilter">
    AND category_id IN
    <foreach collection="query.categoryIds"
             item="categoryId"
             open="("
             separator=","
             close=")">
        #{categoryId}
    </foreach>
</if>
```

Cờ có tên giúp tránh lặp lại một điều kiện kiểm tra dài. Tuy nhiên, không cần tạo bind cho mọi biểu thức ngắn. Nếu một điều kiện đơn giản chỉ xuất hiện một lần, viết trực tiếp trong `test` thường rõ hơn.

Cũng cần phân biệt một cờ dùng để quyết định cấu trúc SQL với một giá trị sẽ được lưu hoặc so sánh trong cơ sở dữ liệu. Đặt `hasCategoryFilter` vào ngữ cảnh không tự tạo bất kỳ điều kiện SQL nào.

Việc danh sách danh mục rỗng có nghĩa “không lọc” hay “không có kết quả” vẫn là quyết định nghiệp vụ. Một cờ Boolean không tự giải quyết khác biệt đó.

## 8. Thứ tự khai báo và vòng đời của giá trị bind

### Khai báo trước nơi sử dụng

Các phần tử được xử lý theo luồng tạo SQL động. Nếu một giá trị phụ thuộc giá trị khác, khai báo theo thứ tự:

```xml
<bind name="trimmedKeyword"
      value="query.keyword.trim()"/>

<bind name="keywordPattern"
      value="'%' + trimmedKeyword + '%'"/>
```

Ví dụ này yêu cầu tham số đã được xác thực không `null`.

Không nên tham chiếu một tên rồi giả định nó sẽ được tạo bởi một `<bind>` nằm phía sau. Đặt phần chuẩn bị giá trị trước các nhánh sử dụng giúp cả biểu thức OGNL và SQL dễ theo dõi.

### Bind trong nhánh chỉ được chạy khi nhánh đó chạy

```xml
<if test="query != null and query.keyword != null">
    <bind name="keywordPattern"
          value="'%' + query.keyword + '%'"/>
    AND name LIKE #{keywordPattern}
</if>
```

Khi điều kiện sai, bind bên trong không được thực hiện. Hãy giữ nơi sử dụng cùng nhánh hoặc khai báo một giá trị có thể `null` trước nhánh.

Không xem dấu thụt dòng hoặc cấu trúc XML như một hệ thống biến cục bộ hoàn toàn giống các block trong Java. Điều nên dựa vào là một ngữ cảnh SQL động với thứ tự đánh giá rõ ràng, không phải khả năng cô lập tên do cách trình bày.

### Vòng đời thuộc lần dựng SQL động

Tên bind không trở thành field của Mapper, biến toàn cục hoặc giá trị được giữ để dùng chung cho mọi request.

Khi một lần dựng SQL động khác diễn ra, MyBatis tạo ngữ cảnh cho lần đó. Không dùng bind như bộ nhớ trạng thái giữa các lần gọi.

Đồng thời, tránh thay đổi đối tượng đầu vào trong quá trình mapper đang đọc nó. Giá trị đã được bind là kết quả tại thời điểm biểu thức được đánh giá, không phải một công thức tự cập nhật mỗi khi getter của đối tượng gốc thay đổi.

## 9. Đặt tên để tránh che khuất dữ liệu

Nên chọn tên mô tả rõ giá trị được tạo:

```xml
<bind name="normalizedKeyword" .../>
<bind name="keywordPattern" .../>
<bind name="hasCategoryFilter" .../>
```

Các đoạn có `...` là minh họa tên; khi dùng thực tế phải cung cấp biểu thức `value` hợp lệ.

Tránh dùng tên trùng với:

- Tham số Mapper đã có, chẳng hạn `query` hoặc `tenantId`.
- Biến `item`, `index` trong một vòng `foreach`.
- Tên ngữ cảnh đặc biệt như `_parameter` hoặc `_databaseId`.
- Một bind khác có ý nghĩa khác trong cùng script.

Ví dụ sau làm nguồn dữ liệu khó đọc:

```xml
<bind name="query" value="query.keyword.trim()"/>
```

Tên `query` ban đầu đại diện đối tượng tìm kiếm, nhưng sau đó bị dùng cho một giá trị String trong ngữ cảnh. Các tham chiếu tiếp theo như `query.minPrice` không còn diễn đạt rõ cùng một đối tượng.

Với vòng `foreach`, không nên tạo một bind cùng tên lặp đi lặp lại rồi dựa vào giả định rằng mỗi placeholder bên ngoài đường dẫn phần tử sẽ giữ một bản sao độc lập theo block. Cách dễ dự đoán hơn là chuẩn bị thuộc tính cần dùng trên từng phần tử rồi bind qua đường dẫn như `#{row.keywordPattern}`.

Điều đó cũng giúp tránh phụ thuộc vào chi tiết xử lý ngữ cảnh và tham số giữa các phiên bản.

## 10. bind không tự escape wildcard của LIKE

Một giá trị được bind qua JDBC an toàn về việc không bị diễn giải thành cấu trúc SQL. Nhưng các ký tự trong giá trị vẫn có ý nghĩa đối với toán tử SQL.

Với `LIKE`:

- `%` thường đại diện cho một chuỗi ký tự.
- `_` thường đại diện cho một ký tự.

Nếu người dùng nhập `50%`, mẫu `"%50%%"` có thể khớp rộng hơn việc tìm chuỗi có đúng ký tự phần trăm.

Cần phân biệt hai hợp đồng:

| Nhu cầu | Cách xử lý |
| --- | --- |
| Cho phép người dùng viết wildcard | Giữ ý nghĩa `%` và `_` theo chính sách tìm kiếm. |
| Tìm từ khóa như văn bản thông thường | Escape wildcard và ký tự escape trước khi tạo mẫu. |

Nếu chọn ký tự escape là `!`, một bước chuẩn bị ở Java có thể là:

```java
public static String toContainsPattern(String keyword) {
    if (keyword == null) {
        return null;
    }

    String normalized = keyword.trim();
    if (normalized.isEmpty()) {
        return null;
    }

    String escaped = normalized
        .replace("!", "!!")
        .replace("%", "!%")
        .replace("_", "!_");

    return "%" + escaped + "%";
}
```

Sau đó truyền thuộc tính đã chuẩn bị, ví dụ `query.keywordPattern`, và dùng SQL phù hợp:

```xml
AND name LIKE #{query.keywordPattern} ESCAPE '!'
```

Cần kiểm tra cú pháp `ESCAPE` và hành vi thực tế trên cơ sở dữ liệu của ứng dụng. Thứ tự escape cũng quan trọng: escape chính ký tự `!` trước khi thêm các ký tự `!` mới để xử lý wildcard.

Ví dụ cho thấy lúc quy tắc chuẩn bị phức tạp hơn một phép nối chuỗi, Java có thể là nơi phù hợp hơn XML. Không cần ép mọi phép biến đổi vào `<bind>`.

Ngoài wildcard, việc phân biệt hoa thường, dấu và cách so sánh chuỗi còn phụ thuộc collation cùng thiết kế cơ sở dữ liệu; bind không tự chuẩn hóa các quy tắc đó.

## 11. Không dùng bind để chèn SQL tùy ý

Cách dùng phù hợp cho dữ liệu:

```xml
<bind name="keywordPattern"
      value="'%' + query.keyword + '%'"/>

AND name LIKE #{keywordPattern}
```

Cách sau vẫn chèn văn bản trực tiếp:

```xml
<bind name="sortClause"
      value="'ORDER BY ' + query.sortBy"/>

${sortClause}
```

Nếu `query.sortBy` do người dùng cung cấp, bind không biến nó thành văn bản an toàn. Nó chỉ tính và đặt tên cho chuỗi; `${sortClause}` vẫn có thể đưa nội dung không tin cậy vào SQL.

Khi cần chọn cột sắp xếp, nên dùng các nhánh SQL cố định:

```xml
ORDER BY
<choose>
    <when test='query != null and query.sortBy == "price"'>
        price
    </when>
    <when test='query != null and query.sortBy == "name"'>
        name
    </when>
    <otherwise>
        id
    </otherwise>
</choose>
```

Ví dụ giả định đối tượng tìm kiếm có thuộc tính `sortBy`.

`#{sortColumn}` cũng không thay một tên cột bằng giá trị động theo cách mong muốn, vì placeholder JDBC đại diện cho giá trị, không phải định danh SQL.

Tương tự, không nhận chuỗi biểu thức OGNL từ request để thực thi. Biểu thức trong `value` phải do người viết ứng dụng kiểm soát; dữ liệu đầu vào chỉ là dữ liệu mà biểu thức đã định nghĩa đọc tới.

## 12. Khi nào nên chuẩn bị ở Java?

Dùng `<bind>` khi phép tính:

- Ngắn và dễ hiểu tại vị trí mapper.
- Liên quan trực tiếp tới việc tạo tham số cho truy vấn này.
- Có kết quả rõ kiểu và không tạo tác dụng phụ.
- Giúp giảm lặp lại một biểu thức đáng kể.

Chuẩn bị ở Java thường phù hợp hơn khi cần:

- Xác thực quy tắc nghiệp vụ.
- Escape chuỗi theo chính sách phức tạp.
- Tính khoảng thời gian có múi giờ.
- Kiểm tra tràn số hoặc giới hạn phân trang.
- Dùng cùng một phép biến đổi ở nhiều Mapper.
- Dễ kiểm thử độc lập và đưa ra lỗi đầu vào có ý nghĩa.

Đừng dùng phương thức được gọi từ OGNL để sửa đối tượng, gọi dịch vụ ngoài hoặc thực hiện truy vấn khác. Những tác dụng phụ đó làm thời điểm dựng SQL trở thành một phần khó quan sát của luồng nghiệp vụ.

Một getter được dùng trong biểu thức nên cung cấp dữ liệu có sẵn với hành vi có thể dự đoán.

## 13. Kiểm chứng giá trị bind và SQL tạo ra

Không chỉ kiểm tra câu SQL có từ khóa `LIKE`. Cần kiểm tra cả giá trị được chuẩn bị.

Với ví dụ tìm sản phẩm, nên bao phủ:

| Đầu vào | Điều cần xác nhận |
| --- | --- |
| Đối tượng tìm kiếm `null` | Không truy cập thuộc tính trên đối tượng `null`. |
| Từ khóa `null`, rỗng hoặc chỉ khoảng trắng | Không tạo mẫu ngoài ý muốn; hành vi đúng hợp đồng. |
| Từ khóa có khoảng trắng hai đầu | Giá trị dùng trong SQL đã được chuẩn hóa như dự kiến. |
| Từ khóa có `%` hoặc `_` | Hành vi wildcard đúng chính sách. |
| Mẫu được dùng hai lần | Hai placeholder nhận cùng giá trị đã chuẩn bị. |
| Các bộ lọc có 0 hoặc `false` | Không vô tình bỏ những giá trị hợp lệ. |
| Ký tự như dấu nháy đơn | Được truyền như dữ liệu qua JDBC, không làm đổi cấu trúc SQL. |

Có thể kiểm tra ngữ cảnh của một statement SQL động bằng `BoundSql`:

```java
Configuration configuration =
    sqlSessionFactory.getConfiguration();

MappedStatement statement = configuration.getMappedStatement(
    "com.example.product.ProductMapper.search"
);

Map<String, Object> parameters = new HashMap<>();
parameters.put("query", query);

BoundSql boundSql = statement.getBoundSql(parameters);

String sql = boundSql.getSql();

boolean hasPattern =
    boundSql.hasAdditionalParameter("keywordPattern");

Object pattern =
    boundSql.getAdditionalParameter("keywordPattern");
```

Với mapper và tham số ở ví dụ hoàn chỉnh, có thể đối chiếu `pattern` với `"%cable%"`, đồng thời kiểm tra SQL và danh sách ánh xạ tham số.

Map đầu vào trong đoạn minh họa phản ánh tên `query` mà XML sử dụng. Nếu statement tham chiếu tham số khác, cần cung cấp đầy đủ theo đúng cấu trúc của nó.

`BoundSql` giúp quan sát kết quả dựng SQL; kiểm thử với cơ sở dữ liệu thực tế vẫn cần để xác nhận cách so sánh chuỗi, escape và dữ liệu trả về.

## 14. Các lỗi thường gặp

| Triệu chứng | Nguyên nhân cần kiểm tra |
| --- | --- |
| Lỗi khi dựng SQL dù chưa gọi JDBC | Biểu thức OGNL sai, đường dẫn không tồn tại hoặc gọi phương thức trên `null`. |
| Giá trị tìm kiếm vẫn có khoảng trắng | SQL đang dùng tham số gốc thay vì giá trị bind đã chuẩn hóa. |
| Từ khóa trắng tạo truy vấn rất rộng | Mẫu được tạo thành `%%` hoặc bộ lọc bị bỏ mà không đúng hợp đồng. |
| Không tìm thấy tên bind | Bind nằm trong nhánh không chạy hoặc được khai báo sau nơi phụ thuộc. |
| Một tên lúc là đối tượng, lúc là chuỗi | Bind trùng tên tham số hoặc trùng tên khác trong ngữ cảnh. |
| Tìm dấu `%` khớp quá nhiều dữ liệu | Chưa phân biệt bind tham số với escape wildcard. |
| Có bind nhưng vẫn có SQL injection | Giá trị được chèn bằng `${...}` thay vì được bind bằng `#{...}`. |
| Biểu thức nối chuỗi viết trong `#{...}` không hoạt động | Đang dùng vị trí khai báo tham số như một vị trí tính biểu thức tùy ý. |

Nếu cần tính `'%' + keyword + '%'`, hãy dùng Java hoặc `<bind>`, rồi tham chiếu tên kết quả trong `#{...}`. Không xem `#{...}` là nơi thay thế mọi biểu thức OGNL.

`<bind>` hiệu quả khi làm một việc nhỏ: chuẩn bị một giá trị có tên rõ ràng trong lần dựng SQL động hiện tại. Kết hợp nó với điều kiện đúng kiểu, tên tham số nhất quán và placeholder JDBC giúp mapper thể hiện rõ cả cấu trúc truy vấn lẫn dữ liệu được gửi tới cơ sở dữ liệu.
