# Tách cấu trúc SQL khỏi giá trị tham số được ràng buộc

Khi viết SQL Provider, ứng dụng có thể dùng Java để chọn điều kiện, phép join và cách sắp xếp. Tuy nhiên, việc tạo cấu trúc SQL không đồng nghĩa đưa mọi giá trị đầu vào vào chuỗi SQL. Cấu trúc do ứng dụng kiểm soát; giá trị dữ liệu nên được bind bằng `#{...}` để MyBatis và JDBC xử lý.

Ranh giới này giúp câu lệnh giữ đúng cú pháp, bảo toàn kiểu dữ liệu và tránh việc dữ liệu bên ngoài bị diễn giải thành một phần của câu SQL.

## 1. Cấu trúc và giá trị là hai loại đầu vào khác nhau

Xét câu truy vấn:

```sql
SELECT id
FROM product
WHERE category_id = #{categoryId}
  AND unit_price >= #{minPrice}
ORDER BY unit_price ASC, id ASC
```

| Thành phần | Thuộc loại nào? | Cách kiểm soát |
| --- | --- | --- |
| `product` | Tên bảng trong cấu trúc SQL | Định nghĩa trong mã hoặc chọn từ tập được phép |
| `category_id`, `unit_price` | Tên cột | Định nghĩa trong cấu trúc truy vấn |
| `>=`, `AND` | Toán tử và từ nối | Do logic tạo SQL lựa chọn |
| `ASC` | Hướng sắp xếp | Chọn từ các mảnh cú pháp cố định |
| Giá trị của `categoryId` | Dữ liệu | Bind qua `#{categoryId}` |
| Giá trị của `minPrice` | Dữ liệu | Bind qua `#{minPrice}` |

Một placeholder JDBC đại diện cho giá trị, không đại diện cho một đoạn ngữ pháp SQL tùy ý. Không thể giải quyết mọi loại đầu vào bằng cách đặt chúng trong `#{...}`.

Ví dụ, `ORDER BY #{columnName}` không có nghĩa là thay tên cột. Nó bind một giá trị vào vị trí biểu thức và có thể sắp xếp theo một hằng hoặc bị hệ quản trị từ chối. Tên cột cần được chọn bằng logic cấu trúc khác.

## 2. Pipeline từ provider tới JDBC

Provider nên trả SQL còn chứa placeholder MyBatis:

```java
return "SELECT id FROM product WHERE category_id = #{categoryId}";
```

MyBatis tiếp tục xử lý:

```text
SQL từ provider:
    WHERE category_id = #{categoryId}

SQL gửi tới PreparedStatement:
    WHERE category_id = ?

Giá trị bind:
    categoryId = 10L
```

Provider không cần tự gọi `PreparedStatement.setLong`. Nó cũng không cần tự mở kết nối để thực thi câu lệnh đang xây. Mapper, MyBatis, TypeHandler và JDBC phối hợp thực hiện các bước đó.

Không chỉ trả SQL chứa dấu `?` rồi kỳ vọng MyBatis tự biết mỗi dấu đó tương ứng với tham số nào. Với cơ chế placeholder thông thường, `#{...}` tạo thông tin parameter mapping để MyBatis bind đúng giá trị.

## 3. Ví dụ hoàn chỉnh: điều kiện tùy chọn, IN và sắp xếp

Ví dụ dùng Java 17, bảng `product` có `id`, `category_id`, `unit_price`. Phương thức chỉ trả danh sách mã để tập trung vào cấu trúc và giá trị bind.

### Tập sắp xếp được cho phép

```java
package example.persistence;

public enum ProductSort {
    ID_ASC,
    PRICE_ASC,
    PRICE_DESC
}
```

### Mapper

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
            @Param("minPrice") BigDecimal minPrice,
            @Param("ids") List<Long> ids,
            @Param("sort") ProductSort sort);
}
```

### Provider

```java
package example.persistence;

import java.util.List;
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

        List<?> ids = (List<?>) parameters.get("ids");
        if (ids != null) {
            if (ids.isEmpty()) {
                sql.append("AND 1 = 0 ");
            } else {
                sql.append("AND id IN (");
                for (int index = 0; index < ids.size(); index++) {
                    if (index > 0) {
                        sql.append(", ");
                    }
                    sql.append("#{ids[").append(index).append("]}");
                }
                sql.append(") ");
            }
        }

        ProductSort sort = (ProductSort) parameters.get("sort");
        if (sort == null) {
            sort = ProductSort.ID_ASC;
        }

        switch (sort) {
            case PRICE_ASC:
                sql.append("ORDER BY unit_price ASC, id ASC");
                break;
            case PRICE_DESC:
                sql.append("ORDER BY unit_price DESC, id ASC");
                break;
            default:
                sql.append("ORDER BY id ASC");
        }

        return sql.toString();
    }
}
```

Provider dùng đầu vào để quyết định có thêm từng điều kiện hay không. Các giá trị mã và giá không được nối vào SQL. Vòng lặp chỉ nối chỉ số do chương trình tạo để hình thành các đường dẫn placeholder như `#{ids[0]}`.

Tên `ids` xuất phát từ `@Param("ids")`; từng giá trị trong danh sách được MyBatis lấy theo chỉ số khi bind.

Với lời gọi:

```java
mapper.findIds(
        10L,
        new java.math.BigDecimal("100000"),
        java.util.List.of(3L, 7L),
        ProductSort.PRICE_ASC);
```

SQL của provider có dạng:

```sql
SELECT id FROM product WHERE 1 = 1
AND category_id = #{categoryId}
AND unit_price >= #{minPrice}
AND id IN (#{ids[0]}, #{ids[1]})
ORDER BY unit_price ASC, id ASC
```

SQL JDBC tương ứng:

```sql
SELECT id FROM product WHERE 1 = 1
AND category_id = ?
AND unit_price >= ?
AND id IN (?, ?)
ORDER BY unit_price ASC, id ASC
```

Các giá trị được bind lần lượt là `10L`, `100000`, `3L`, `7L` theo thứ tự placeholder trong câu lệnh.

## 4. Chính sách collection là một phần của hợp đồng

Trong ví dụ:

| Giá trị `ids` | Ý nghĩa được chọn |
| --- | --- |
| `null` | Không áp dụng bộ lọc mã |
| Danh sách rỗng | Không có mã nào được yêu cầu; kết quả phải rỗng |
| Có phần tử | Giới hạn vào những mã đã cung cấp |

Nhánh danh sách rỗng tạo `AND 1 = 0`. Nếu chỉ bỏ điều kiện `IN`, một đầu vào rỗng có thể vô tình trở thành đọc mọi sản phẩm. Nếu tạo `IN ()`, SQL có thể không hợp lệ với cơ sở dữ liệu.

Đây là chính sách minh họa; một API khác có thể từ chối danh sách rỗng ngay tại tầng dịch vụ. Điều quan trọng là hành vi phải được quyết định, thay vì xuất hiện ngẫu nhiên do cách nối chuỗi.

Tầng dịch vụ cũng cần xác định có chấp nhận phần tử null hay không. Thông thường, với danh sách mã dùng để lọc, nên yêu cầu các phần tử đều là mã hợp lệ. Số lượng phần tử lớn còn có thể chạm giới hạn bind parameter của hệ quản trị hoặc driver, cần một chiến lược truy vấn phù hợp hơn.

Một danh sách được bind an toàn vẫn có thể không phù hợp về hiệu năng hoặc ngữ nghĩa. Bind parameter giải quyết cách truyền giá trị, không thay thế việc thiết kế đầu vào.

## 5. Vì sao không nối trực tiếp giá trị?

Cách sau đưa dữ liệu vào cú pháp:

```java
sql.append("AND display_name = '")
   .append(parameters.get("displayName"))
   .append("' ");
```

Một tên như `Bàn phím O'Key` đã chứa dấu nháy đơn. Việc tự thêm dấu nháy quanh chuỗi không đủ để đảm bảo SQL đúng, và dữ liệu được chèn vào còn có thể làm thay đổi cấu trúc truy vấn.

Cách cần dùng là:

```java
sql.append("AND display_name = #{displayName} ");
```

với `displayName` là một tham số mapper đã được đặt tên phù hợp.

Tự thay dấu nháy bằng phép `replace` không phải một giải pháp thay thế tổng quát cho bind parameter. Nó dễ phụ thuộc dialect, kiểu dữ liệu và ngữ cảnh SQL. Với dữ liệu thông thường, hãy để driver xử lý giá trị qua JDBC.

Điều tương tự áp dụng cho số thập phân, ngày giờ, chuỗi Unicode và dữ liệu nhị phân. Việc biến mọi thứ thành chuỗi SQL còn có thể làm mất kiểu hoặc tạo ra định dạng không phù hợp.

## 6. ${...} vẫn là thay thế văn bản khi dùng provider

Không nên trả SQL dạng:

```java
return "SELECT id FROM product WHERE display_name = '${name}'";
```

Provider không vô hiệu hóa cơ chế `${...}` của MyBatis. Đây vẫn là thay thế văn bản, không phải bind parameter. Dấu nháy đơn bao quanh không làm nó trở thành placeholder JDBC an toàn.

Cần dùng:

```java
return "SELECT id FROM product WHERE display_name = #{name}";
```

Cũng không nên dùng `${sort}` với dữ liệu request chỉ vì tên cột không bind được. Vấn đề tên cột phải được giải quyết bằng lựa chọn cấu trúc từ tập được phép, như enum `ProductSort` và các mảnh `ORDER BY` cố định trong ví dụ.

## 7. Danh sách cho phép kiểm soát cấu trúc

Một API có thể nhận chuỗi `PRICE_ASC`. Tầng chuyển đổi request nên ánh xạ nó sang một lựa chọn đã biết, sau đó provider chọn mảnh SQL tương ứng.

```text
Đầu vào API
    -> Giá trị được kiểm tra / enum
    -> Một nhánh cố định trong provider
    -> ORDER BY đã được ứng dụng định nghĩa
```

Không cho phép chuỗi tùy ý trở thành tên bảng, tên cột, toán tử hoặc một mảnh điều kiện. Một cấu trúc quá linh hoạt có thể khó bảo đảm đúng ngay cả khi các giá trị riêng lẻ đều được bind.

Nếu hệ thống cần chọn bảng theo một quy tắc như phân vùng hoặc tenant, quy tắc ánh xạ phải do ứng dụng kiểm soát và có tập tên hợp lệ rõ ràng. Không đặt nguyên tên bảng do request cung cấp vào SQL.

Cột `id` làm tiêu chí phụ trong sắp xếp giá giúp thứ tự xác định khi nhiều dòng có cùng giá. Cách sắp thứ tự các giá trị SQL `NULL` có thể khác giữa các hệ quản trị; nếu ảnh hưởng API, cần định nghĩa thêm theo dialect đang dùng.

## 8. Giá trị tính trong provider không tự thành tham số bind

Xét đoạn Java:

```java
String namePattern = "%" + keyword + "%";
return "SELECT id FROM product WHERE display_name LIKE #{namePattern}";
```

Nếu `namePattern` chỉ là biến cục bộ của provider và không có trong đối tượng tham số mà MyBatis dùng, placeholder không tự tìm thấy biến đó. MyBatis không đọc các biến cục bộ trong stack Java của provider.

Có thể chuẩn bị pattern ở tầng gọi và truyền nó như một tham số mapper:

```java
@SelectProvider(type = NameSqlProvider.class, method = "findIdsByName")
java.util.List<Long> findIdsByName(
        @Param("namePattern") String namePattern);
```

Provider tương ứng:

```java
public static String findIdsByName() {
    return "SELECT id FROM product "
            + "WHERE display_name LIKE #{namePattern} ORDER BY id";
}
```

Trong ví dụ này, `NameSqlProvider` là lớp do ứng dụng định nghĩa chứa method trên. Tầng dịch vụ tạo `namePattern` rồi gọi mapper với giá trị đó. Một cách khác là dùng cơ chế `<bind>` của một script được language driver phù hợp xử lý; cần thiết kế rõ nguồn của biến được bind.

Bind parameter giữ pattern dưới dạng dữ liệu, nhưng `%` và `_` vẫn mang ý nghĩa wildcard trong `LIKE`. Nếu API yêu cầu tìm ký tự nguyên văn, cần quy tắc escape wildcard theo hệ quản trị, không chỉ bind chuỗi rồi giả định đó là tìm kiếm chính xác.

## 9. NULL cần một quyết định về cấu trúc

Hai câu sau không có cùng ý nghĩa:

```sql
unit_price = #{price}
```

```sql
unit_price IS NULL
```

Nếu bind `price = null` vào phép so sánh `=`, SQL không tự chuyển phép so sánh đó thành `IS NULL`. Trong logic ba giá trị của SQL, kết quả so sánh với `NULL` không hoạt động như một phép so sánh bằng thông thường để chọn dòng.

Provider cần chọn theo hợp đồng:

| Ý nghĩa đầu vào | Cấu trúc cần tạo |
| --- | --- |
| Không muốn lọc theo giá | Bỏ điều kiện giá |
| Muốn tìm giá bằng một số cụ thể | `unit_price = #{price}` |
| Muốn tìm dòng chưa có giá | `unit_price IS NULL` |

Vì vậy, một biến nullable không phải lúc nào cũng đủ để biểu diễn mọi lựa chọn. Có thể cần một trường chế độ hoặc bộ lọc phân biệt rõ ba trạng thái.

Khai báo `#{price,jdbcType=DECIMAL}` giúp xác định kiểu JDBC khi bind trong ngữ cảnh thích hợp; nó không đổi toán tử `=` thành `IS NULL` và không biến `NULL` thành `0`.

## 10. SQL builder không thay thế ranh giới bind

Có thể dùng `org.apache.ibatis.jdbc.SQL` để tổ chức cấu trúc:

```java
org.apache.ibatis.jdbc.SQL sql = new org.apache.ibatis.jdbc.SQL();
sql.SELECT("id");
sql.FROM("product");
sql.WHERE("category_id = #{categoryId}");
sql.ORDER_BY("id");
return sql.toString();
```

Builder quản lý các mệnh đề và từ nối. Nếu thay dòng `WHERE` bằng chuỗi đã nối dữ liệu người dùng, vấn đề vẫn tồn tại. Builder không tự phân tích mọi fragment để tách đâu là cấu trúc và đâu là dữ liệu cần bind.

Ngược lại, dùng `StringBuilder` không mặc nhiên sai. Ví dụ đầy đủ đầu bài vẫn giữ giá trị qua placeholder và chỉ nối các mảnh cú pháp được kiểm soát. Cần đánh giá cách tạo câu lệnh thay vì chỉ nhìn tên công cụ xây chuỗi.

## 11. Kiểm tra SQL và parameter mapping bằng BoundSql

Sau khi đăng ký mapper, có thể kiểm tra câu lệnh mà MyBatis chuẩn bị mà chưa cần chạy JDBC:

```java
org.apache.ibatis.session.Configuration configuration =
        new org.apache.ibatis.session.Configuration();
configuration.addMapper(ProductMapper.class);

java.util.Map<String, Object> parameters = new java.util.HashMap<>();
parameters.put("categoryId", 10L);
parameters.put("minPrice", new java.math.BigDecimal("100000"));
parameters.put("ids", java.util.List.of(3L, 7L));
parameters.put("sort", ProductSort.PRICE_ASC);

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

Với đầu vào trên, các property trong parameter mapping theo thứ tự là:

```text
categoryId
minPrice
ids[0]
ids[1]
```

SQL trong `BoundSql` chứa dấu `?`, còn các đường dẫn property cho biết MyBatis sẽ lấy giá trị từ đâu. Đây là bằng chứng cụ thể rằng giá trị không chỉ được nối thành văn bản SQL.

Đoạn kiểm tra này sử dụng map có các tên giống tham số mapper để đánh giá statement. Một bài kiểm thử tích hợp vẫn cần gọi mapper thật để xác nhận bước chuyển tham số của mapper, cách driver bind kiểu và hành vi của cơ sở dữ liệu.

## 12. Những kiểm thử nên có

| Trường hợp | Điều cần xác nhận |
| --- | --- |
| Tên có dấu nháy đơn | Giá trị được xử lý như dữ liệu, không phá cú pháp |
| Chuỗi trông giống một mảnh SQL | Vẫn là một giá trị tìm kiếm thông thường |
| Giá tối thiểu bằng 0 | Bộ lọc không bị loại vì kiểm tra truthiness |
| Danh sách null | Không áp dụng bộ lọc mã theo hợp đồng |
| Danh sách rỗng | Không biến thành truy vấn đọc toàn bộ |
| Danh sách nhiều mã | Mỗi phần tử có placeholder riêng, đúng thứ tự |
| Lựa chọn sắp xếp | Chỉ sinh những mảnh `ORDER BY` đã định nghĩa |
| Yêu cầu tìm SQL NULL | Dùng `IS NULL` theo chế độ lọc, không dựa vào `= NULL` |

Với cùng một hình dạng truy vấn, thay giá trị `categoryId` nên giữ nguyên cấu trúc SQL và thay giá trị bind. Khi số phần tử `IN` hoặc một nhánh tùy chọn thay đổi, cấu trúc SQL có thể thay đổi hợp lệ.

Cấu trúc ổn định có thể hỗ trợ việc sử dụng prepared statement và cơ chế cache kế hoạch của driver/cơ sở dữ liệu, nhưng không bảo đảm tự động có kế hoạch tối ưu. Vẫn cần đo truy vấn thật, xét chỉ mục và phân bố dữ liệu.

## 13. Các lỗi thường gặp

| Cách làm | Vấn đề |
| --- | --- |
| Nối số hoặc chuỗi vào SQL chỉ vì đã kiểm tra sơ bộ | Dễ làm lẫn cấu trúc và dữ liệu; mất lợi ích của kiểu bind |
| Tự escape dấu nháy cho mọi dữ liệu | Không phải giải pháp tổng quát cho mọi kiểu và dialect |
| Dùng `#{columnName}` cho tên cột | Placeholder là giá trị, không phải identifier |
| Dùng `${sort}` với chuỗi request | Thay văn bản thành cấu trúc SQL ngoài tập được kiểm soát |
| Trả `IN (#{ids})` với một `List` thông thường | Không tự mở rộng thành một placeholder cho từng phần tử |
| Tạo `namePattern` cục bộ rồi dùng `#{namePattern}` | Biến cục bộ không tự nằm trong tham số mapper |
| Bind null vào `= #{value}` để tìm cột null | Sai ngữ nghĩa SQL NULL |
| Chỉ kiểm tra chuỗi SQL provider trả về | Chưa xác nhận parameter mapping và bind thực tế |

Khi lỗi bind xảy ra, đối chiếu tên `@Param`, đường dẫn trong placeholder và đối tượng tham số mà MyBatis sử dụng. Khi truy vấn có kết quả sai nhưng bind đúng, kiểm tra lại logic điều kiện, chính sách null và tập lựa chọn cấu trúc.

## 14. Áp dụng nguyên tắc vào provider hiện có

Với mỗi phần được nối vào SQL, hãy xác định nó là mảnh cú pháp do ứng dụng chọn hay là giá trị dữ liệu. Giữ mảnh cú pháp trong các lựa chọn rõ ràng; chuyển giá trị sang placeholder có tên khớp mapper.

Tiếp theo, kiểm tra các trường hợp dễ làm thay đổi phạm vi: collection rỗng, bộ lọc vắng mặt, yêu cầu tìm null và lựa chọn sắp xếp không hợp lệ. Cuối cùng, xác minh cả `BoundSql` và kết quả từ mapper thật.

Một SQL Provider được tổ chức đúng không cần tự làm công việc của JDBC. Nó tạo cấu trúc câu lệnh có chủ đích, còn giá trị đi qua hợp đồng tham số của MyBatis để được bind đúng kiểu và đúng vị trí.