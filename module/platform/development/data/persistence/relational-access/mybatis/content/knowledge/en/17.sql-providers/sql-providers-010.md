# Chẩn đoán lỗi tìm phương thức hoặc trả về SQL không hợp lệ

Một lệnh mapper dùng SQL Provider đi qua nhiều giai đoạn: tìm provider method, gọi method để lấy SQL, tạo thông tin bind tham số, thực thi JDBC rồi ánh xạ kết quả. Lỗi ở mỗi giai đoạn cần được xử lý tại đúng hợp đồng tương ứng.

Cách chẩn đoán hiệu quả là xác định bước nào đã thành công, lấy một ví dụ đầu vào nhỏ có thể tái hiện, rồi đối chiếu đồng thời annotation, chữ ký provider và SQL thực tế. Không nên sửa SQL khi MyBatis còn chưa tìm được method, cũng không nên đổi tên provider khi lỗi thật sự là cú pháp tại cơ sở dữ liệu.

## 1. Phân loại lỗi theo giai đoạn

```text
Đăng ký mapper
    -> Xác định lớp và method provider
    -> Gọi provider với đầu vào
    -> Nhận SQL và xử lý language driver
    -> Tạo BoundSql, bind tham số
    -> JDBC thực thi
    -> Ánh xạ kết quả
```

| Giai đoạn | Ví dụ lỗi | Bằng chứng cần lấy |
| --- | --- | --- |
| Liên kết provider | Sai `method`, method không public, nhiều ứng viên cùng tên | Annotation và các chữ ký method thực tế |
| Gọi provider | Không tạo được instance, sai tham số, lỗi trong thân method | Chuỗi nguyên nhân và đầu vào tối thiểu |
| Tạo SQL | Trả null/rỗng, script XML không hợp lệ | Giá trị SQL provider trả về cho đúng đầu vào |
| Bind tham số | Placeholder sai tên, có dấu nháy quanh placeholder | `BoundSql`, parameter mapping và tham số mapper |
| JDBC | Sai dialect, tên bảng/cột, mệnh đề SQL không hợp lệ | SQL cuối cùng, lỗi từ driver/cơ sở dữ liệu |
| Ánh xạ kết quả | Sai kiểu trả về, thiếu result mapping | Projection và kiểu đối tượng đích |

Các ngoại lệ ngoài cùng có thể là ngoại lệ MyBatis hoặc ngoại lệ đã được Spring dịch. Tên và cách bọc cụ thể thay đổi theo lớp tích hợp; cần đọc các nguyên nhân bên trong thay vì chỉ căn cứ vào một dòng đầu stack trace.

## 2. Một ví dụ đúng để làm mốc đối chiếu

Ví dụ sau trả danh sách mã sản phẩm, giúp tập trung vào provider mà không thêm độ phức tạp của DTO.

Mapper:

```java
package example.persistence;

import java.math.BigDecimal;
import java.util.List;
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.SelectProvider;

public interface ProductMapper {

    @SelectProvider(type = ProductSqlProvider.class, method = "findIds")
    List<Long> findIds(
            @Param("categoryId") Long categoryId,
            @Param("minPrice") BigDecimal minPrice);
}
```

Provider:

```java
package example.persistence;

import java.util.Map;

public final class ProductSqlProvider {

    private ProductSqlProvider() {
    }

    public static String findIds(Map<String, Object> parameters) {
        StringBuilder sql = new StringBuilder();
        sql.append("SELECT id FROM product WHERE 1 = 1 ");

        if (parameters.get("categoryId") != null) {
            sql.append("AND category_id = #{categoryId} ");
        }
        if (parameters.get("minPrice") != null) {
            sql.append("AND unit_price >= #{minPrice} ");
        }

        sql.append("ORDER BY id");
        return sql.toString();
    }
}
```

Ba hợp đồng cùng hiện diện:

1. `type` và `method` chỉ đúng một public static method cung cấp SQL.
2. Các tên `categoryId`, `minPrice` thống nhất giữa `@Param`, map trong provider và placeholder.
3. SQL có câu cơ sở hoàn chỉnh, kể cả khi không thêm bộ lọc.

Trong ví dụ, mọi bộ lọc null có nghĩa là đọc tất cả mã. Nếu ứng dụng không cho phép phạm vi đó, cần từ chối đầu vào hoặc thêm giới hạn theo hợp đồng; không thay chính sách một cách ngầm định chỉ để tránh SQL lỗi.

## 3. Không tìm thấy phương thức provider

Giả sử annotation viết:

```java
@SelectProvider(type = ProductSqlProvider.class, method = "searchProducts")
```

nhưng lớp chỉ có:

```java
public static String findIds(Map<String, Object> parameters) {
    // Phần tạo SQL.
    return "SELECT id FROM product";
}
```

Đây là lỗi liên kết. Java vẫn có thể biên dịch vì `method` là một chuỗi; trình biên dịch không kiểm tra chuỗi đó có trùng với tên method trong provider hay không. MyBatis mới thực hiện bước tìm method khi xây cấu hình statement.

Cần kiểm tra:

| Điểm đối chiếu | Ví dụ đúng |
| --- | --- |
| Lớp trong `type` | `ProductSqlProvider.class` |
| Method tồn tại trong lớp | `findIds` |
| Tên trong annotation | `method = "findIds"` |
| Khả năng truy cập | `public` |
| Kiểu trả về SQL | `String` là lựa chọn rõ ràng |

Không viết tên đầy đủ của lớp vào `method`:

```java
method = "example.persistence.ProductSqlProvider.findIds"
```

`type` đã chỉ lớp; `method` thông thường chỉ nhận tên method cần tìm trong lớp đó.

Một method `private static String findIds(...)` không đáp ứng hợp đồng tìm public provider method. Cũng cần bảo đảm lớp provider có mặt trên classpath của ứng dụng được triển khai; mã tồn tại trong dự án chưa có nghĩa artifact cuối cùng đã đóng gói đúng.

## 4. Method có tồn tại nhưng không phải ứng viên hợp lệ

### Kiểu trả về không phù hợp

Provider cần cung cấp SQL dạng văn bản. Nên dùng:

```java
public static String findIds(Map<String, Object> parameters)
```

Không dùng:

```java
public static ProductView findIds(Map<String, Object> parameters)
```

Provider không trả kết quả truy vấn đã được ánh xạ. Kết quả đó chỉ được tạo sau khi SQL thực thi.

Một method khai báo trả `Object` nhưng thực tế trả một `String` cũng không phải cách khai báo tốt: cơ chế chọn method dựa trên chữ ký đã khai báo, không chỉ giá trị thực tế mà method có thể trả. `String` đáp ứng trực tiếp hợp đồng SQL văn bản và làm ý định rõ nhất.

### Nhiều overload cùng tên

Nếu lớp có hai public method cùng tên, cùng là ứng viên cung cấp SQL:

```java
public static String findIds() {
    return "SELECT id FROM product";
}

public static String findIds(Map<String, Object> parameters) {
    return "SELECT id FROM product";
}
```

MyBatis có thể báo không xác định được duy nhất method cần dùng. Không giả định nó chọn overload giống trình biên dịch Java dựa vào chữ ký phương thức mapper.

Dùng tên riêng như `findAllIds`, `findIdsByFilter` và cập nhật annotation theo từng mục đích. Nếu dùng một cơ chế resolver tùy chỉnh, kiểm tra chính quy tắc resolver đó thay vì suy đoán từ tên.

## 5. Lỗi khởi tạo provider hoặc resolver

Với method instance, MyBatis cần tạo được đối tượng provider theo cơ chế đang dùng. Public constructor không tham số là một cách tổ chức rõ ràng cho provider instance thông thường.

Các tình huống cần kiểm tra:

- Lớp chỉ có constructor nhận service hoặc `DataSource`.
- Constructor không truy cập được.
- Constructor tự ném ngoại lệ.
- Provider là inner class cần instance của lớp bao ngoài.

Không mặc định `type = SomeProvider.class` sẽ lấy một bean Spring đã được inject dependency. Provider mặc định không có cùng hợp đồng vòng đời với một service được Spring quản lý.

Một lựa chọn đơn giản khi không cần trạng thái là dùng `public static` method và khai báo `method` tường minh, như ví dụ đầu bài. Khi ấy MyBatis không cần khởi tạo instance để gọi method static.

Tuy nhiên, nếu bỏ `method` và dùng một provider implement `ProviderMethodResolver`, MyBatis có thể cần tạo đối tượng resolver để chọn method trước. Trong trường hợp đó, static method cuối cùng không có nghĩa là constructor private luôn phù hợp.

## 6. Không khai báo method và lỗi quy ước tên

Khi dùng `ProviderMethodResolver` mặc định để chọn method theo tên phương thức mapper, một thao tác đổi tên có thể làm liên kết hỏng:

```text
Trước:
    Mapper.findIds
    Provider.findIds

Sau khi chỉ đổi mapper:
    Mapper.searchIds
    Provider.findIds
```

Nếu mapper không khai báo `method` rõ ràng, quy tắc tìm theo tên có thể không còn thấy method phù hợp. Một unit test gọi trực tiếp `Provider.findIds(...)` vẫn thành công vì nó không đi qua resolver.

Cách xử lý là khôi phục sự nhất quán theo quy ước hoặc khai báo `method` tường minh. Không nên chỉ tạo thêm các overload gần giống nhau để thử làm lỗi biến mất.

## 7. Provider được gọi nhưng thân method ném lỗi

Một lỗi “gọi provider thất bại” có thể bắt nguồn từ chính logic Java:

```java
parameters.get("minPrice").toString();
```

Nếu giá trị là null, đoạn này lỗi trước khi trả SQL. Tương tự, ép kiểu sai có thể gây `ClassCastException`, còn truy cập danh sách ngoài chỉ số gây lỗi chỉ số.

Với map tham số tạo từ các `@Param`, cần dùng đúng khóa. Map nội bộ của MyBatis có thể báo lỗi khi truy cập một tên không tồn tại; không nên coi một tên viết sai là tham số hợp lệ có giá trị null.

Ví dụ:

```text
Mapper có @Param("categoryId")
Provider đọc parameters.get("category")
```

Một unit test tự tạo `HashMap` có thể chỉ nhận null cho khóa sai và làm bộ lọc bị bỏ. Khi chạy mapper thật, map tham số của MyBatis có thể ném lỗi tìm tham số. Đây là lý do cần kiểm thử qua mapper, ngoài việc gọi provider trực tiếp.

Lấy đúng đầu vào tái hiện, đặt điểm kiểm tra tại nhánh Java tương ứng hoặc gọi method provider bằng dữ liệu tối thiểu. Khi lỗi ở thân method đã rõ, sửa logic đó trước khi phân tích cú pháp SQL.

## 8. Provider trả null, rỗng hoặc chỉ một mảnh câu lệnh

Mọi nhánh được phép của provider phải trả một SQL hoàn chỉnh hoặc chủ động từ chối đầu vào. Các cách trả sau không có nghĩa là “không chạy gì” một cách hợp lệ:

```java
return null;
```

```java
return "";
```

```java
return "WHERE category_id = #{categoryId}";
```

SQL null có thể làm bước tạo nguồn SQL thất bại; chuỗi rỗng hoặc mảnh không đầy đủ có thể lỗi khi chuẩn bị hoặc thực thi statement. Thời điểm và lớp ngoại lệ phụ thuộc đường xử lý, nhưng nguyên nhân vẫn là hợp đồng giá trị trả về không được đáp ứng.

Nếu đầu vào bắt buộc vắng mặt, có thể từ chối rõ:

```java
if (parameters.get("categoryId") == null) {
    throw new IllegalArgumentException("categoryId is required");
}
```

Nếu đầu vào hợp lệ và truy vấn phải trả rỗng, tạo một câu SQL hoàn chỉnh có điều kiện không khớp theo chính sách, chẳng hạn `WHERE 1 = 0`. Không dùng chuỗi rỗng như một tín hiệu thay thế cho kết quả rỗng.

## 9. SQL chỉ hỏng với một số tổ hợp điều kiện

Provider động có thể đúng khi mọi bộ lọc đều có giá trị nhưng hỏng khi một nhánh bị loại.

| SQL sinh ra | Lỗi thường gặp |
| --- | --- |
| `SELECT id FROM product WHERE` | Luôn thêm `WHERE` nhưng không có điều kiện |
| `SELECT id FROM product WHERE AND category_id = ?` | Thêm từ nối sai ở điều kiện đầu |
| `SELECT id FROM productAND category_id = ?` | Thiếu khoảng trắng khi nối chuỗi |
| `... id IN ()` | Chưa có chính sách collection rỗng |
| `... id IN` | Bỏ nội dung vòng lặp nhưng giữ phần cấu trúc bên ngoài |
| `UPDATE product SET WHERE id = ?` | Không có trường nào được cập nhật |
| `UPDATE product SET name = ?, WHERE id = ?` | Dấu phẩy thừa trước `WHERE` |

Để sửa, lập ma trận đầu vào và kiểm tra câu lệnh cho từng nhánh, thay vì chỉ kiểm tra một trường hợp “đầy đủ”. Có thể dùng SQL builder hoặc cấu trúc `<where>`, `<set>`, `<foreach>` trong script phù hợp để quản lý từ nối và dấu phân cách, nhưng chính sách đầu vào rỗng vẫn cần được xác định.

Với lệnh ghi, một bộ lọc bị bỏ còn có thể tạo SQL hợp lệ nhưng tác động quá rộng. Vì vậy, ngoài cú pháp, phải xác nhận điều kiện định danh bắt buộc luôn được giữ theo hợp đồng thao tác.

## 10. Phân biệt lỗi XML với lỗi SQL

Provider có thể trả SQL tĩnh hoặc một script cho language driver phù hợp. Hai dạng có quy tắc khác nhau.

### SQL thông thường

```java
return "SELECT id FROM product WHERE unit_price <= #{maxPrice}";
```

Ở đây không có script XML, nên toán tử `<=` là SQL thông thường.

### Script XML

```java
return "<script>"
        + "SELECT id FROM product "
        + "<where>"
        + "<if test='maxPrice != null'>"
        + "AND unit_price &lt;= #{maxPrice} "
        + "</if>"
        + "</where>"
        + "</script>";
```

Với XML language driver mặc định, nội dung script phải là XML hợp lệ. Dấu `<` trong toán tử được escape thành `&lt;` để parser nhận diện đúng.

Nếu trả SQL thường nhưng để nguyên `&lt;=`, cơ sở dữ liệu không tự hiểu đó là toán tử `<=`. Ngược lại, nếu trả script XML với dấu `<` chưa escape đúng vị trí, lỗi có thể xuất hiện ở bước parse XML trước khi JDBC chạy.

Khi thấy lỗi parser về tag, ký tự hoặc cấu trúc XML, kiểm tra lớp script. Khi driver báo lỗi cú pháp tại một token SQL, xem SQL cuối cùng sau xử lý language driver. Đừng trộn hai lớp cú pháp thành cùng một vấn đề.

## 11. SQL nhìn hợp lệ nhưng bind sai

### Placeholder sai tên

```text
Mapper: @Param("minPrice")
SQL:    unit_price >= #{price}
```

SQL sau chuyển đổi có thể nhìn đúng với dấu `?`, nhưng MyBatis không có tham số tên `price` cần bind. Sửa sự thống nhất của tên thay vì thay dấu `?` bằng một giá trị ghép trực tiếp.

### Dấu nháy quanh placeholder

Không viết:

```sql
WHERE display_name = '#{name}'
```

MyBatis tạo parameter mapping cho placeholder, nhưng SQL có thể trở thành một literal `'?'` thay vì vị trí bind mà JDBC nhận diện. Hậu quả có thể là lỗi chỉ số tham số hoặc kết quả sai theo cách driver xử lý.

Cách đúng:

```sql
WHERE display_name = #{name}
```

Tương tự, không viết `LIKE '%#{keyword}%'`. Hãy chuẩn bị một pattern làm tham số, hoặc dùng cách tạo pattern được thiết kế rõ, rồi bind bằng `LIKE #{namePattern}`.

### Placeholder trỏ tới biến cục bộ

Một biến chỉ được tạo bên trong provider không tự tồn tại trong tham số mapper:

```java
String normalizedName = "keyboard";
return "SELECT id FROM product WHERE display_name = #{normalizedName}";
```

Cần cung cấp giá trị qua hợp đồng tham số thích hợp, không kỳ vọng MyBatis đọc biến cục bộ Java của provider.

## 12. Dùng BoundSql để quan sát đúng điểm

Khi đã có `Configuration` chứa mapper, có thể lấy SQL và parameter mapping mà chưa chạy JDBC:

```java
java.util.Map<String, Object> parameters = new java.util.HashMap<>();
parameters.put("categoryId", 10L);
parameters.put("minPrice", new java.math.BigDecimal("100000"));

org.apache.ibatis.mapping.MappedStatement statement =
        configuration.getMappedStatement(
                "example.persistence.ProductMapper.findIds");
org.apache.ibatis.mapping.BoundSql boundSql =
        statement.getBoundSql(parameters);

System.out.println(boundSql.getSql());
for (org.apache.ibatis.mapping.ParameterMapping mapping
        : boundSql.getParameterMappings()) {
    System.out.println(mapping.getProperty());
}
```

Kỳ vọng với ví dụ đầu bài:

```sql
SELECT id FROM product WHERE 1 = 1
AND category_id = ?
AND unit_price >= ?
ORDER BY id
```

Các property cần bind theo thứ tự:

```text
categoryId
minPrice
```

Nếu lỗi xảy ra ngay khi đăng ký mapper, chưa lấy được `MappedStatement`, hãy xử lý liên kết provider trước. Nếu `getBoundSql` lỗi, kiểm tra provider, language driver và tên tham số. Nếu `BoundSql` hợp lệ nhưng thực thi lỗi, chuyển sang driver, schema, kiểu bind và SQL dialect.

Nên kiểm tra với cấu hình tương ứng ứng dụng, nhất là khi có language driver hoặc TypeHandler tùy chỉnh. Một `Configuration` tối giản có thể không tái hiện được mọi hành vi của môi trường thật.

## 13. SQL hợp lệ về cấu trúc vẫn có thể sai với cơ sở dữ liệu

Các lỗi sau không được giải quyết bằng đổi tên method provider:

- Tên bảng hoặc cột không có trong schema đang kết nối.
- Cú pháp phân trang không phù hợp với hệ quản trị hiện tại.
- Một tên dùng làm identifier lại là từ khóa cần được xử lý theo dialect.
- Phép so sánh hoặc giá trị bind không tương thích với kiểu cột.
- Kết nối trỏ vào schema khác với schema dùng khi thử truy vấn thủ công.

Đối chiếu URL kết nối, schema và SQL thực tế của ứng dụng. Nếu thử trong công cụ SQL, dùng cùng loại cơ sở dữ liệu và các giá trị đại diện đúng kiểu. Một truy vấn chạy trên một hệ quản trị khác chưa chứng minh SQL hợp lệ trong môi trường triển khai.

Đừng sửa lỗi bind bằng cách nối dữ liệu vào SQL để “chạy thử cho nhanh” rồi giữ lại cách đó. Điều này thay đổi chính cơ chế cần kiểm tra và có thể tạo vấn đề mới.

## 14. Quy trình tái hiện và sửa lỗi

1. Ghi nhận đúng phương thức mapper, đầu vào và thời điểm lỗi.
2. Đọc chuỗi nguyên nhân để xác định giai đoạn sớm nhất thất bại.
3. Đối chiếu `type`, `method`, khả năng truy cập và kiểu trả về của provider.
4. Nếu dùng instance hoặc resolver, xác nhận cách khởi tạo.
5. Lấy SQL provider trả về cho đúng đầu vào gây lỗi.
6. Kiểm tra `BoundSql`, tên và thứ tự các tham số bind.
7. Chạy kiểm thử mapper với cơ sở dữ liệu phù hợp.
8. Thêm kiểm thử hồi quy cho nhánh đã gây lỗi.

Bằng chứng nên đủ nhỏ để thấy nguyên nhân: một annotation, một provider method, một bộ tham số và một SQL cuối cùng. Chỉ mở rộng sang plugin hoặc cấu hình khác khi những phần này đã đúng mà lỗi vẫn còn.

## 15. Ma trận kiểm thử hồi quy

| Nhóm | Trường hợp cần bao phủ |
| --- | --- |
| Liên kết | Mapper đăng ký được và gọi đúng provider method |
| Không bộ lọc | SQL hoàn chỉnh và phạm vi đúng hợp đồng |
| Một bộ lọc | Không thiếu khoảng trắng hoặc sai `AND` đầu |
| Nhiều bộ lọc | Điều kiện kết hợp đúng, placeholder đủ và đúng thứ tự |
| Giá trị biên | `0`, chuỗi có dấu nháy, giá trị null theo chính sách |
| Collection | Null, rỗng, một phần tử và nhiều phần tử |
| Ghi dữ liệu | Không trường cập nhật, điều kiện định danh bắt buộc và số dòng tác động |
| Quy ước tên | Đổi tên mapper/provider vẫn giữ resolver hoặc annotation đồng bộ |

Kiểm thử trực tiếp provider giúp xác minh các nhánh tạo SQL. Kiểm thử qua mapper xác minh liên kết, truyền tham số và phối hợp với JDBC. Cần chọn cả hai theo phần đã thay đổi, thay vì chỉ kiểm tra việc Java biên dịch.

Chẩn đoán provider là quá trình thu hẹp lỗi tại từng ranh giới: method nào được chọn, SQL nào được trả, giá trị nào được bind và cơ sở dữ liệu phản hồi ra sao. Khi giữ riêng những bằng chứng đó, lỗi tìm method và lỗi SQL không hợp lệ trở nên cụ thể, có thể tái hiện và sửa tại đúng nơi.