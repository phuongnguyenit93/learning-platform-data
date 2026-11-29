# StatementHandler, ParameterHandler và ResultSetHandler

## 1. Ba trách nhiệm ở ranh giới giữa MyBatis và JDBC

Trong module **MYBATIS**, lập trình viên chủ động viết SQL, còn MyBatis tổ chức việc đưa tham số Java xuống JDBC và chuyển kết quả về đối tượng. Bài học thuộc chương **Kiến trúc**, tập trung vào ba thành phần trực tiếp tham gia quá trình đó:

- **StatementHandler** chuẩn bị và điều phối thực thi JDBC statement.
- **ParameterHandler** gán giá trị tham số vào statement phù hợp, thường là `PreparedStatement`.
- **ResultSetHandler** xử lý kết quả JDBC và ánh xạ chúng theo cấu hình MyBatis.

Ba handler này là các điểm mở rộng và cũng là các mốc hữu ích khi chẩn đoán lỗi. Hiểu chúng giúp phân biệt lỗi tạo SQL, lỗi bind tham số, lỗi thực thi ở cơ sở dữ liệu và lỗi ánh xạ kết quả.

Chúng không thay thế `Mapper` hay `Executor`. Mapper cung cấp API Java cho ứng dụng; Executor điều phối thực thi, giao dịch, cache và các chiến lược như tái sử dụng statement hoặc batch. Các handler thực hiện những phần công việc cụ thể gần JDBC hơn.

Sau bài học, bạn cần giải thích được một lời gọi Mapper đi qua ba trách nhiệm này như thế nào, chọn đúng nơi xử lý lỗi và nhận biết giới hạn khi đo hoặc can thiệp bằng interceptor.

## 2. Bản đồ luồng thực thi thông thường

Sơ đồ dưới đây mô tả một truy vấn dùng `PreparedStatement` khi cần thực sự truy cập cơ sở dữ liệu:

```mermaid
sequenceDiagram
    participant A as Ứng dụng / Mapper
    participant E as Executor
    participant S as StatementHandler
    participant P as ParameterHandler
    participant J as JDBC
    participant R as ResultSetHandler

    A->>E: Yêu cầu thực thi mapped statement
    E->>S: Chuẩn bị statement nếu cần
    S->>J: Tạo PreparedStatement
    E->>S: parameterize(statement)
    S->>P: setParameters(preparedStatement)
    P->>J: Gán giá trị theo vị trí
    E->>S: query(statement, resultHandler)
    S->>J: Thực thi SQL
    S->>R: handleResultSets(statement)
    R->>J: Đọc ResultSet
    R-->>S: Danh sách kết quả đã ánh xạ
    S-->>E: Kết quả
    E-->>A: Giá trị cho lời gọi Mapper
```

Sơ đồ là luồng điển hình, không phải cam kết rằng mọi lời gọi Mapper đều tạo statement mới hoặc luôn đi qua toàn bộ các mốc:

- Cache có thể cung cấp kết quả mà không chạy SQL.
- Executor kiểu `REUSE` có thể dùng lại statement đã chuẩn bị.
- Executor kiểu `BATCH` có thể tích lũy thao tác ghi và thực thi tại thời điểm flush.
- Cursor đọc kết quả theo cách khác với việc tạo ngay một `List` đầy đủ.
- Stored procedure có thể trả nhiều tập kết quả và tham số đầu ra.

Khi đọc log hoặc đếm số lần interceptor được gọi, phải đặt số liệu trong các điều kiện này.

## 3. Các đối tượng đầu vào quan trọng

Trước khi xét từng handler, cần phân biệt ba loại thông tin:

| Đối tượng | Chứa hoặc mô tả điều gì? | Không nên hiểu thành |
| --- | --- | --- |
| `MappedStatement` | Một thao tác đã đăng ký: SQL source, loại câu lệnh, ánh xạ tham số/kết quả và thiết lập liên quan | Một lần thực thi cụ thể với toàn bộ giá trị hiện tại |
| `BoundSql` | SQL sau khi xử lý phần động cho lần gọi, danh sách parameter mapping và ngữ cảnh tham số liên quan | Chuỗi SQL đã nối trực tiếp tất cả giá trị người dùng |
| `ParameterMapping` | Thông tin cho một vị trí tham số: property, kiểu, mode, TypeHandler và thiết lập liên quan | Bản thân giá trị thực tế cần gán |

Ví dụ Mapper XML:

```xml
<select id="findNames" resultType="string">
    SELECT name
    FROM products
    WHERE category_id = #{categoryId}
    <if test="minPrice != null">
        AND price &gt;= #{minPrice}
    </if>
    ORDER BY id
</select>
```

Nếu `minPrice` có giá trị, SQL JDBC điển hình có dạng:

```sql
SELECT name
FROM products
WHERE category_id = ?
  AND price >= ?
ORDER BY id
```

Hai parameter mapping tương ứng với `categoryId` và `minPrice`. Giá trị cụ thể được gán sau đó qua cơ chế bind của JDBC. Nếu `minPrice` là `null`, nhánh `<if>` không sinh ra và SQL chỉ còn một vị trí tham số.

SQL động được giải quyết để có `BoundSql` trước bước bind; ParameterHandler không tự quyết định có thêm điều kiện giá hay không.

## 4. StatementHandler — chuẩn bị và điều phối statement

### 4.1. Trách nhiệm chính

`StatementHandler` là cầu nối giữa chiến lược của Executor và các thao tác JDBC trên statement. Các phương thức tiêu biểu gồm:

| Phương thức | Ý nghĩa |
| --- | --- |
| `prepare(Connection, Integer)` | Chuẩn bị statement trên connection, xét thông tin timeout giao dịch được truyền vào |
| `parameterize(Statement)` | Thực hiện bước thiết lập tham số theo loại statement |
| `query(Statement, ResultHandler)` | Thực thi truy vấn và xử lý kết quả theo luồng danh sách thông thường |
| `update(Statement)` | Thực thi thao tác ghi và xử lý phần liên quan như số dòng tác động |
| `batch(Statement)` | Đưa thao tác vào batch theo cơ chế của loại statement |
| `queryCursor(Statement)` | Tạo kết quả truy vấn theo dạng Cursor |
| `getBoundSql()` | Truy cập SQL cùng thông tin tham số đã được chuẩn bị cho lần gọi |

`StatementHandler` thường điều phối công việc của ParameterHandler và ResultSetHandler thay vì tự thực hiện toàn bộ chi tiết bind và ánh xạ.

### 4.2. Các biến thể theo loại statement

MyBatis có cơ chế điều phối theo `statementType`:

| `statementType` | Handler chuyên trách thường gặp | JDBC API tương ứng |
| --- | --- | --- |
| `STATEMENT` | `SimpleStatementHandler` | `Statement` |
| `PREPARED` | `PreparedStatementHandler` | `PreparedStatement` |
| `CALLABLE` | `CallableStatementHandler` | `CallableStatement` |

`RoutingStatementHandler` lựa chọn thành phần phù hợp. Với mapped statement thông thường, `PREPARED` là lựa chọn mặc định.

`STATEMENT` không có cơ chế bind vị trí giống `PreparedStatement`. Đổi sang `STATEMENT` rồi đưa dữ liệu người dùng vào SQL bằng `${...}` không phải cách sửa lỗi tham số; nó có thể tạo lỗ hổng SQL injection.

### 4.3. Một số thiết lập được đưa xuống JDBC

Tùy loại statement và cấu hình, bước chuẩn bị có thể liên quan đến:

- SQL sẽ được gửi cho driver.
- Timeout câu lệnh và giới hạn từ ngữ cảnh giao dịch.
- Fetch size như một gợi ý/cấu hình cho driver.
- Loại ResultSet.
- Yêu cầu lấy khóa tự sinh trong một số thao tác ghi.

Không nên suy ra chỉ từ việc đặt fetch size rằng mọi driver đều stream dữ liệu giống nhau. Hành vi thực tế còn phụ thuộc driver, chế độ kết nối và cơ sở dữ liệu.

### 4.4. Ranh giới với Executor

StatementHandler không quyết định một giao dịch nghiệp vụ bắt đầu hoặc kết thúc ở đâu. Nó cũng không tự thay Executor lựa chọn cache, phạm vi phiên hay việc commit từng lô.

Nếu hai Mapper mở hai phiên riêng rồi tự commit, can thiệp vào StatementHandler không khiến chúng trở thành một giao dịch nguyên tử. Vấn đề đó thuộc thiết kế phiên và giao dịch.

## 5. ParameterHandler — đưa giá trị Java vào vị trí JDBC

### 5.1. Hợp đồng cơ bản

Hai phương thức cốt lõi của `ParameterHandler` là:

```java
Object getParameterObject();
void setParameters(PreparedStatement statement) throws SQLException;
```

Trong cơ chế mặc định, handler dùng thông tin từ mapped statement, đối tượng tham số và BoundSql để tìm giá trị tương ứng cho từng parameter mapping, sau đó giao việc chuyển kiểu cho TypeHandler phù hợp.

Luồng khái niệm:

```text
parameter mapping theo thứ tự
    → tìm giá trị trong ngữ cảnh tham số
    → xác định TypeHandler và thông tin JDBC liên quan
    → setParameter(statement, vị trí, giá trị, jdbcType)
    → JDBC nhận giá trị
```

Vị trí tham số JDBC bắt đầu từ `1`. Thứ tự bind phải theo thứ tự placeholder trong SQL cuối cùng, không theo thứ tự các field trong lớp Java hoặc thứ tự duyệt tùy ý của một `Map`.

### 5.2. Đối tượng tham số không luôn là một JavaBean

Các trường hợp thường gặp:

| Cách khai báo Mapper | Ngữ cảnh mà MyBatis có thể dùng để tìm giá trị |
| --- | --- |
| Một tham số đơn giản như `long` | Giá trị đơn được xử lý bằng TypeHandler phù hợp |
| Một đối tượng yêu cầu | Các property của đối tượng, có thể gồm đường dẫn lồng nhau |
| Nhiều tham số có `@Param` | Cấu trúc tham số chứa các tên đã khai báo |
| Danh sách dùng trong `foreach` | Ngữ cảnh tập hợp và các tham số bổ sung được tạo khi xử lý SQL động |
| Giá trị tạo bằng `<bind>` | Tham số bổ sung trong BoundSql |

Trong xử lý mặc định, các tham số bổ sung có vai trò quan trọng khi giải quyết những giá trị do SQL động tạo ra. Vì vậy, một interceptor chỉ nhìn vào các field của parameter object có thể không thấy đầy đủ giá trị thực sự cần bind.

### 5.3. Ví dụ nhiều tham số có tên

```java
package example.mybatis;

import java.math.BigDecimal;
import java.util.List;
import org.apache.ibatis.annotations.Param;

public interface ProductNameMapper {
    List<String> findNames(
            @Param("categoryId") long categoryId,
            @Param("minPrice") BigDecimal minPrice);
}
```

Mapper XML ở phần trước phải được đặt trong namespace `example.mybatis.ProductNameMapper` và đăng ký với MyBatis. Dùng `@Param` giúp tên tham số trong SQL tường minh, dễ đối chiếu khi chẩn đoán.

Với `categoryId = 7` và `minPrice = 100000`, các bước bind về mặt ý nghĩa là:

```text
vị trí 1 ← categoryId = 7
vị trí 2 ← minPrice = BigDecimal("100000")
```

Đây không phải việc tạo một chuỗi SQL mới chứa `7` và `100000`. Driver nhận SQL và giá trị tham số theo cơ chế của JDBC.

### 5.4. Vai trò của TypeHandler

ParameterHandler tìm giá trị và tổ chức bind; TypeHandler phụ trách chuyển đổi cụ thể giữa Java và JDBC.

Ví dụ:

- `BigDecimal` được đưa xuống kiểu số phù hợp.
- Một enum nghiệp vụ được chuyển thành mã lưu trữ ổn định nếu dự án có handler tương ứng.
- Giá trị thời gian được xử lý theo kiểu Java, kiểu JDBC và hợp đồng dữ liệu đã chọn.

Nếu enum phải lưu thành `N`, `P`, `C`, việc chuyển đổi này thường thuộc TypeHandler, không nên rải thành nhiều đoạn sửa chuỗi SQL trong StatementHandler.

### 5.5. Giá trị null và jdbcType

Khi giá trị cần bind là `null`, JDBC vẫn có thể cần thông tin kiểu SQL. MyBatis có cấu hình và cơ chế chọn kiểu cho trường hợp này, nhưng mức độ chấp nhận của driver có thể khác nhau.

Một khai báo tường minh khi cần:

```xml
#{description,jdbcType=VARCHAR}
```

Chỉ rõ `jdbcType` phải phù hợp với cột và driver. Không thêm một kiểu bất kỳ chỉ để làm mất thông báo lỗi.

### 5.6. Những việc ParameterHandler không làm

- Không kiểm tra toàn bộ quy tắc nghiệp vụ, chẳng hạn giá phải không âm.
- Không quyết định nhánh `<if>` nào được sinh ra.
- Không tự bảo vệ dữ liệu đã bị nối vào SQL bằng `${...}`.
- Không tự thêm điều kiện tenant hoặc phân quyền nếu thiết kế truy vấn chưa có điều kiện đó.

Prepared statement bảo vệ phần giá trị được bind, không hợp thức hóa mọi cú pháp SQL do ứng dụng tự ghép.

## 6. ResultSetHandler — đọc kết quả và tạo đối tượng

### 6.1. Hợp đồng xử lý kết quả

Các phương thức tiêu biểu của `ResultSetHandler` gồm:

```java
<E> List<E> handleResultSets(Statement statement) throws SQLException;
<E> Cursor<E> handleCursorResultSets(Statement statement) throws SQLException;
void handleOutputParameters(CallableStatement statement) throws SQLException;
```

`Cursor` trong ví dụ thuộc `org.apache.ibatis.cursor`. Ba phương thức thể hiện rằng kết quả không chỉ có một danh sách đối tượng: còn có đọc qua Cursor và tham số đầu ra của stored procedure.

Trong luồng danh sách thông thường, handler lấy ResultSet từ statement, đọc các dòng, chuyển kiểu và xây dựng kết quả theo cấu hình ánh xạ.

### 6.2. Ánh xạ tường minh bằng resultMap

Giả sử lớp Java có cấu trúc sau:

```java
package example.mybatis;

import java.math.BigDecimal;

public class ProductView {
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

Một Mapper XML độc lập cho kiểu kết quả này:

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="example.mybatis.ProductViewMapper">
    <resultMap id="productViewMap" type="example.mybatis.ProductView">
        <id property="id" column="product_id"/>
        <result property="name" column="product_name"/>
        <result property="price" column="unit_price"/>
    </resultMap>

    <select id="findByCategory" resultMap="productViewMap">
        SELECT id AS product_id,
               name AS product_name,
               price AS unit_price
        FROM products
        WHERE category_id = #{categoryId}
        ORDER BY id
    </select>
</mapper>
```

Interface tương ứng:

```java
package example.mybatis;

import java.util.List;
import org.apache.ibatis.annotations.Param;

public interface ProductViewMapper {
    List<ProductView> findByCategory(
            @Param("categoryId") long categoryId);
}
```

ResultSetHandler dùng result map để biết cột `unit_price` đi vào property `price`, đồng thời sử dụng cơ chế chuyển kiểu thích hợp để lấy dữ liệu JDBC về Java.

### 6.3. resultType vẫn có ánh xạ

Khi dùng `resultType`, MyBatis vẫn cần chuyển dữ liệu từ ResultSet về kiểu Java và có thể áp dụng auto-mapping theo cấu hình. Không viết `resultMap` tường minh không có nghĩa ResultSetHandler bị bỏ qua.

Khi truy vấn JOIN, alias rõ ràng giúp tránh nhầm các cột cùng tên. Với một-một và một-nhiều, thông tin `association`, `collection`, khóa nhận diện và chiến lược tải có ảnh hưởng trực tiếp đến kết quả.

Một dòng SQL không luôn tương ứng với một đối tượng gốc: nhiều dòng sau JOIN có thể được ghép thành một đối tượng cha chứa collection con. Việc khai báo đúng các cột nhận diện giúp MyBatis nhận biết các đối tượng trong ánh xạ lồng nhau.

### 6.4. ResultSetHandler và ResultHandler khác nhau

Hai tên này dễ gây nhầm:

| Thành phần | Vai trò |
| --- | --- |
| `ResultSetHandler` | Thành phần nội bộ tổ chức đọc và ánh xạ kết quả JDBC |
| `ResultHandler` | Callback mà caller có thể cung cấp để nhận và xử lý từng kết quả theo API phù hợp |

Có callback `ResultHandler` không làm biến mất trách nhiệm chuyển một dòng hoặc nhóm dòng JDBC thành kết quả Java. Với ánh xạ lồng nhau, cần hiểu các giới hạn của cách xử lý từng kết quả và thứ tự dữ liệu, thay vì giả định callback luôn nhận một đồ thị đối tượng hoàn chỉnh trong mọi cấu hình.

### 6.5. Cursor và vòng đời tài nguyên

Với Cursor, kết quả được đọc dần. Chi phí ánh xạ và việc đọc dữ liệu không nhất thiết hoàn tất tại thời điểm phương thức tạo Cursor trả về.

Vì vậy, một bộ đo chỉ bao quanh `handleResultSets(...)` không bao quát nhánh Cursor. Ngay cả đo `handleCursorResultSets(...)` cũng không đồng nghĩa đã đo toàn bộ quá trình duyệt Cursor.

Caller cần giữ đúng phạm vi phiên và tài nguyên trong lúc tiêu thụ Cursor, rồi đóng tài nguyên theo API sử dụng. Trả Cursor ra khỏi một hàm đã đóng SqlSession có thể khiến caller không còn đọc được dữ liệu.

## 7. Theo dõi một lần gọi từ đầu đến cuối

Xét lời gọi:

```java
List<ProductView> products = mapper.findByCategory(7L);
```

Giả định đây là truy vấn thông thường, không được đáp ứng từ cache và không có plugin thay đổi luồng:

1. Mapper xác định mapped statement tương ứng với `findByCategory`.
2. Executor nhận yêu cầu cùng parameter object.
3. MyBatis lấy BoundSql, trong đó có SQL chứa `?` và thông tin mapping cho `categoryId`.
4. StatementHandler được tạo theo loại statement; với `PREPARED`, nó chuẩn bị `PreparedStatement` khi cần.
5. Bước `parameterize(...)` chuyển trách nhiệm bind cho ParameterHandler.
6. ParameterHandler tìm giá trị `7`, chọn TypeHandler tương ứng và gán vào vị trí JDBC thứ nhất.
7. StatementHandler thực thi truy vấn qua driver.
8. ResultSetHandler đọc các dòng, lấy `product_id`, `product_name`, `unit_price` và tạo các `ProductView`.
9. Kết quả quay về Executor rồi về lời gọi Mapper.
10. Phiên và giao dịch kết thúc theo cách quản lý của ứng dụng hoặc framework tích hợp.

Nếu bước 6 lỗi vì tên tham số không đúng, sửa SQL chạy chậm không giải quyết vấn đề. Nếu bước 8 lỗi do alias hoặc kiểu Java, việc đổi kích thước connection pool cũng không xử lý được nguyên nhân.

## 8. Những biến thể làm thay đổi luồng quan sát

### 8.1. Cache hit

Executor có thể lấy kết quả từ local cache hoặc cache cấp hai đủ điều kiện. Khi đó, không cần chạy lại toàn bộ đường prepare, bind, execute và đọc ResultSet cho lần gọi đó.

Do vậy, số lần gọi Mapper có thể lớn hơn số lần ParameterHandler được gọi. Đây chưa phải bằng chứng rằng interceptor bị hỏng.

Cache cũng có thể ảnh hưởng việc kiểm thử ánh xạ: gọi lại cùng truy vấn trong cùng phiên không luôn tạo một lần đọc ResultSet mới. Khi cần kiểm chứng SQL thực thi lại, phải kiểm soát phạm vi cache và phiên.

### 8.2. Executor REUSE

Một statement phù hợp có thể được dùng lại trong phạm vi executor. Giá trị tham số của lần gọi tiếp theo vẫn cần được thiết lập đúng, nhưng bước chuẩn bị statement mới có thể không lặp lại.

Đếm `prepare(...)` vì vậy không đồng nghĩa đếm mọi lần thực thi SQL.

### 8.3. Executor BATCH

Trong batch, handler có thể bind tham số rồi thêm thao tác vào batch. Việc gửi batch để thực thi và việc báo lỗi có thể diễn ra tại thời điểm flush hoặc commit, không ngay tại lần gọi Mapper ban đầu.

Số dòng trả về ở thời điểm gọi Mapper trong chế độ batch không nên được diễn giải như kết quả update đồng bộ thông thường. Muốn biết kết quả thực thi, phải xét kết quả batch và hành vi driver.

Đo riêng thời gian bind hoặc thêm vào batch không đo được toàn bộ chi phí ghi dữ liệu xuống cơ sở dữ liệu.

### 8.4. Stored procedure

Với `CALLABLE`, có thể cần đăng ký tham số OUT/INOUT, đọc nhiều tập kết quả và lấy giá trị đầu ra sau thực thi. Trách nhiệm đăng ký, bind, thực thi và đọc đầu ra được phối hợp giữa các handler theo đường callable.

Không thể suy luận toàn bộ hành vi stored procedure từ một sơ đồ chỉ có `PreparedStatement` và một ResultSet.

### 8.5. Khóa tự sinh

Khóa của thao tác INSERT có thể được lấy qua cơ chế generated keys hoặc một chiến lược lấy khóa riêng, chẳng hạn một truy vấn đi kèm. Việc gán khóa về đối tượng không nên được quy giản thành “mọi khóa đều do resultMap của truy vấn SELECT chính tạo ra”.

Khi đếm SQL hoặc đo thời gian, cần tính cả các thao tác lấy khóa theo cấu hình của statement.

## 9. Chọn đúng điểm mở rộng

Không phải mọi nhu cầu đều cần interceptor. Ưu tiên cơ chế có phạm vi rõ nhất:

| Nhu cầu | Điểm xử lý thường phù hợp |
| --- | --- |
| Viết điều kiện lọc hoặc JOIN | SQL trong Mapper |
| Chọn nhánh điều kiện tùy đầu vào | SQL động |
| Chuyển enum sang mã cơ sở dữ liệu | TypeHandler |
| Ánh xạ cột và quan hệ | resultMap, alias và mô hình kết quả |
| Xác định giao dịch nghiệp vụ | Service và cơ chế giao dịch |
| Đo một giai đoạn gần JDBC | Interceptor tại phương thức handler phù hợp |
| Theo dõi toàn bộ lời gọi, cache hoặc batch flush | Cần xem thêm lớp Executor và các điểm quan sát khác |

Ví dụ, nếu `unit_price` đang ánh xạ sai vào `price`, sửa result map hoặc kiểu dữ liệu là lựa chọn trực tiếp. Viết plugin sửa đối tượng sau mọi truy vấn làm phạm vi ảnh hưởng lớn hơn và che khuất hợp đồng dữ liệu.

## 10. Ví dụ interceptor đo ba giai đoạn

MyBatis cho phép interceptor tác động vào một số phương thức của các interface được hỗ trợ. Ví dụ sau chỉ đo:

- Chuẩn bị statement.
- Bind tham số.
- Xử lý ResultSet theo luồng danh sách thông thường.

```java
package example.mybatis;

import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.Statement;
import java.util.Properties;
import java.util.logging.Level;
import java.util.logging.Logger;
import org.apache.ibatis.executor.parameter.ParameterHandler;
import org.apache.ibatis.executor.resultset.ResultSetHandler;
import org.apache.ibatis.executor.statement.StatementHandler;
import org.apache.ibatis.plugin.Interceptor;
import org.apache.ibatis.plugin.Intercepts;
import org.apache.ibatis.plugin.Invocation;
import org.apache.ibatis.plugin.Plugin;
import org.apache.ibatis.plugin.Signature;

@Intercepts({
    @Signature(
        type = StatementHandler.class,
        method = "prepare",
        args = {Connection.class, Integer.class}),
    @Signature(
        type = ParameterHandler.class,
        method = "setParameters",
        args = {PreparedStatement.class}),
    @Signature(
        type = ResultSetHandler.class,
        method = "handleResultSets",
        args = {Statement.class})
})
public final class SqlStageTimingInterceptor implements Interceptor {
    private static final Logger LOGGER =
            Logger.getLogger(SqlStageTimingInterceptor.class.getName());

    @Override
    public Object intercept(Invocation invocation) throws Throwable {
        long startedAt = System.nanoTime();
        try {
            return invocation.proceed();
        } finally {
            long elapsedNanos = System.nanoTime() - startedAt;
            String stage = invocation.getMethod()
                    .getDeclaringClass().getSimpleName()
                    + "." + invocation.getMethod().getName();
            LOGGER.log(Level.FINE, "{0}: {1} ns",
                    new Object[] {stage, elapsedNanos});
        }
    }

    @Override
    public Object plugin(Object target) {
        return Plugin.wrap(target, this);
    }

    @Override
    public void setProperties(Properties properties) {
        // Ví dụ này không cần thuộc tính cấu hình riêng.
    }
}
```

Có thể đăng ký trong phần `<plugins>` của cấu hình MyBatis, ở vị trí hợp lệ theo thứ tự phần tử cấu hình:

```xml
<plugins>
    <plugin interceptor="example.mybatis.SqlStageTimingInterceptor"/>
</plugins>
```

Trong Spring, dùng cơ chế đăng ký interceptor của cấu hình tích hợp đang áp dụng, tránh đăng ký trùng cùng plugin bằng nhiều đường. Logger cần bật mức phù hợp nếu muốn thấy bản ghi `FINE` của ví dụ.

### Những điều ví dụ cố ý thể hiện

Biến `startedAt` là biến cục bộ theo lần gọi. Không đặt thời điểm bắt đầu của request vào field có thể bị nhiều luồng ghi đè.

`invocation.proceed()` được gọi đúng một lần và kết quả được trả nguyên về caller. Plugin ghi thời gian trong `finally`, bao gồm trường hợp có lỗi, đồng thời không chủ động nuốt ngoại lệ.

Ví dụ không ghi giá trị tham số, mật khẩu hoặc toàn bộ dữ liệu khách hàng vào log. Đo thời gian không đòi hỏi phải phơi bày nội dung dữ liệu nghiệp vụ.

### Những điều số đo không chứng minh

- `prepare` không phải tổng thời gian truy vấn.
- `setParameters` không bao gồm toàn bộ thực thi SQL ở cơ sở dữ liệu.
- `handleResultSets` có thể bao gồm chờ driver cung cấp thêm dòng, chuyển kiểu và tạo đối tượng; không phải chỉ chi phí gán field.
- Luồng Cursor, tham số OUT và batch flush chưa được bao quát bởi ba chữ ký này.
- Một lỗi trước khi tới điểm intercept sẽ không xuất hiện như một lần gọi của điểm đó.

Nếu đo thêm `StatementHandler.query(...)`, thời gian của nó thường bao gồm cả phần xử lý kết quả mà nó gọi bên trong. Không cộng cơ học thời gian `query` với thời gian `handleResultSets`, vì hai khoảng có thể lồng nhau.

## 11. Giới hạn khi can thiệp vào SQL và tham số

Sửa SQL trong interceptor là công việc có phạm vi ảnh hưởng lớn. Nếu thêm một placeholder `?` nhưng không bổ sung parameter mapping và giá trị tương ứng, bước bind có thể thất bại hoặc gán sai vị trí.

Tương tự, nếu một plugin thay đổi điều kiện SQL quá muộn so với thời điểm tạo cache key, có thể làm thông tin dùng để nhận diện truy vấn không còn khớp SQL thực tế. Tính đúng đắn phải được xem xét trên toàn đường Executor, cache, BoundSql và bind, không chỉ một chuỗi SQL.

Các nguyên tắc cần giữ:

1. Không dùng `String.replace` ngây thơ để chèn điều kiện vào mọi SQL; câu lệnh có thể chứa truy vấn con, alias, chuỗi literal hoặc cú pháp riêng của cơ sở dữ liệu.
2. Không nối giá trị người dùng vào SQL để tránh phải cập nhật parameter mapping.
3. Không tự thay đổi result map toàn cục trong lúc nhiều truy vấn đang chạy.
4. Không thực thi thêm lệnh SQL từ interceptor mà chưa xem xét giao dịch, vòng lặp gọi plugin và chi phí phát sinh.
5. Kiểm tra tương tác giữa các interceptor, đặc biệt khi một plugin thay SQL hoặc thay đối tượng trả về.

Các handler được bọc bằng cơ chế plugin ở các điểm tạo và gọi phù hợp. Không giả định mọi lời gọi nội bộ hoặc tự gọi phương thức bên trong implementation đều đi qua proxy. Chữ ký intercept phải khớp interface và kiểu tham số, không chỉ khớp tên phương thức.

## 12. Chẩn đoán theo giai đoạn

| Triệu chứng | Giai đoạn cần xem trước | Hướng kiểm tra |
| --- | --- | --- |
| Không tìm thấy tên tham số | Chuẩn bị ngữ cảnh tham số hoặc bind | Tên `@Param`, đường dẫn property, tên trong XML |
| Số lượng tham số không phù hợp | SQL cuối cùng và bind | SQL động, placeholder, parameter mapping, plugin sửa SQL |
| Driver báo không chấp nhận kiểu hoặc null | Bind | TypeHandler, `jdbcType`, kiểu cột và driver |
| SQL sai cú pháp | Chuẩn bị hoặc thực thi tùy driver | BoundSql cuối cùng, nhánh động, cú pháp cơ sở dữ liệu |
| Truy vấn chạy nhưng field bị null | Ánh xạ kết quả | Alias, resultMap, property, auto-mapping, dữ liệu thực tế |
| Đối tượng cha hoặc collection sai | Ánh xạ lồng nhau | Khóa nhận diện, JOIN, cột trùng tên, cấu hình association/collection |
| Đọc rất chậm sau khi SQL bắt đầu trả dữ liệu | Đọc và ánh xạ | Số dòng, số cột, driver, nested query, chi phí tạo đối tượng |
| Không thấy log bind ở lần gọi tiếp theo | Đường Executor/cache | Cache hit, nhánh thực thi hoặc điểm đăng ký plugin |
| Lỗi ghi chỉ xuất hiện khi commit | Batch hoặc ranh giới giao dịch | Flush, kết quả batch, lỗi driver, ràng buộc cơ sở dữ liệu |

Giai đoạn báo lỗi là điểm bắt đầu điều tra, không luôn là nơi gây lỗi ban đầu. Một SQL bị plugin sửa sai có thể chỉ lộ ra lúc bind; một result map kích hoạt nested query có thể khiến chậm xuất hiện trong quá trình ánh xạ.

## 13. Liên hệ với giao dịch và Spring Boot

Trong Java thuần, các handler thực hiện công việc bên trong SqlSession đang dùng. Ứng dụng vẫn phải mở, đóng phiên và xác định commit/rollback phù hợp.

Khi tích hợp Spring Boot thông qua MyBatis-Spring, phiên và giao dịch được phối hợp bởi cấu hình tích hợp. Các handler vẫn có vai trò thực thi và ánh xạ, nhưng service nên xác định ranh giới giao dịch bằng cơ chế Spring thay vì cố commit trong interceptor.

Một interceptor có thể được chia sẻ giữa nhiều phiên và nhiều request. Vì vậy:

- Giữ cấu hình plugin ổn định sau khởi tạo.
- Không lưu parameter object, statement hoặc ResultSet của request vào field dùng chung.
- Không tự đóng statement hoặc ResultSet mà luồng MyBatis hiện tại còn cần sử dụng.
- Nếu bổ sung ngữ cảnh truy vết, quản lý vòng đời ngữ cảnh theo cơ chế phù hợp của ứng dụng.

Factory, phiên và các handler nằm ở những phạm vi khác nhau. Biết các handler hoạt động gần JDBC không có nghĩa chúng là nơi phù hợp để đặt mọi quy tắc nghiệp vụ hay mọi xử lý giao dịch.

## 14. Thực hành để nhận diện đúng trách nhiệm

### Thực hành 1: SQL động làm thay đổi số tham số

Gọi `findNames` hai lần trong điều kiện kiểm soát được cache:

1. Có `categoryId`, không có `minPrice`.
2. Có cả `categoryId` và `minPrice`.

Đối chiếu SQL cuối cùng, số placeholder và thứ tự bind. Kết quả cần giải thích được là nhánh động làm thay đổi BoundSql trước khi ParameterHandler gán giá trị.

### Thực hành 2: tạo lỗi bind có chủ đích

Trong dự án thử riêng, đổi tên tham số trong XML thành một tên không tồn tại. Quan sát lỗi rồi khôi phục tên đúng.

Cần xác định lỗi thuộc hợp đồng tên tham số, không phải result map hoặc dữ liệu trả về. Không sửa bằng cách chuyển sang `${...}`.

### Thực hành 3: tạo lỗi ánh xạ

Đổi alias của `unit_price` trong SELECT mà giữ result map cũ, rồi đọc lại dữ liệu bằng một lần truy cập cơ sở dữ liệu mới.

Quan sát kết quả hoặc ngoại lệ theo cấu hình đang dùng. Sau đó sửa alias/result map và kiểm tra giá trị `price` cụ thể. Bài thực hành cần khẳng định dữ liệu đúng, không chỉ “truy vấn không lỗi”.

### Thực hành 4: so sánh các mốc thời gian

Dùng tập dữ liệu đủ lớn để thấy khác biệt giữa prepare, bind và xử lý kết quả. Ghi rõ số dòng cùng điều kiện chạy.

Không cộng các khoảng thời gian lồng nhau và không lấy một lần chạy duy nhất để kết luận hiệu năng. Nếu so sánh cache hit với cache miss, ghi rõ hai đường thực thi có thể không đi qua cùng các handler.

### Thực hành 5: kiểm tra nhánh batch hoặc Cursor

Chọn một nhánh nâng cao:

- Với batch, phân biệt thời điểm gọi Mapper, thêm batch, flush và commit.
- Với Cursor, phân biệt thời điểm tạo Cursor và thời điểm duyệt hết kết quả trong phạm vi tài nguyên hợp lệ.

Mục tiêu là chỉ ra vì sao sơ đồ truy vấn danh sách thông thường chưa đủ để giải thích mọi cách sử dụng MyBatis.

## 15. Câu hỏi tự kiểm tra

1. Ai quyết định nhánh `<if>` được sinh ra, và ParameterHandler nhận phần thông tin nào sau đó?
2. Vì sao thứ tự property của JavaBean không quyết định thứ tự bind?
3. Khi một TypeHandler chuyển enum thành mã dữ liệu, trách nhiệm đó khác StatementHandler như thế nào?
4. Dùng `resultType` có bỏ qua ResultSetHandler không?
5. Vì sao một lời gọi Mapper có thể không tạo ra sự kiện prepare hoặc bind?
6. Tại sao số lần prepare không luôn bằng số lần thực thi SQL?
7. Đo `handleResultSets` có đo được toàn bộ thời gian tiêu thụ Cursor không?
8. Vì sao thêm `?` vào SQL trong plugin đòi hỏi xem xét cả parameter mapping và cache key?
9. ResultHandler khác ResultSetHandler ở điểm nào?
10. Vì sao commit giao dịch nghiệp vụ không nên được đặt vào một interceptor đo thời gian handler?

Mô hình cần giữ là: Executor điều phối đường thực thi; StatementHandler chuẩn bị và thực thi statement; ParameterHandler đưa giá trị vào JDBC; ResultSetHandler đọc và ánh xạ đầu ra. Kết hợp mô hình này với phạm vi SqlSession và giao dịch giúp bạn kiểm thử, tối ưu và chẩn đoán MyBatis dựa trên đúng giai đoạn đang có vấn đề.