# Khai báo statement theo databaseId

MyBatis cho phép khai báo nhiều biến thể SQL có cùng ID mapper và gắn mỗi biến thể với một `databaseId`. Khi xây dựng cấu hình, MyBatis chọn statement phù hợp với database ID hiện hành. Service vẫn gọi cùng một phương thức Java, còn SQL có thể khác theo hệ quản trị.

Cơ chế này hữu ích cho phân trang, upsert, hàm đặc thù hoặc cách sinh khóa. Nó không tự dịch mọi SQL sang nhiều phương ngữ và không thay cơ chế chọn datasource. Muốn dùng đúng, cần thống nhất database ID, quy tắc fallback và hợp đồng kết quả của từng biến thể.

## 1. Ba định danh cần phân biệt

| Định danh | Ví dụ | Vai trò |
|---|---|---|
| Namespace mapper | `example.product.ProductMapper` | Nhóm mapped statement, thường khớp interface Java |
| ID statement | `findPage` | Liên kết với phương thức mapper |
| Database ID | `postgresql`, `mysql` | Chọn biến thể phù hợp trong cấu hình hiện hành |

ID đầy đủ của một statement vẫn là:

```text
example.product.ProductMapper.findPage
```

Ứng dụng không gọi thêm hậu tố `.postgresql` hoặc `.mysql`. Thuộc tính `databaseId` là dữ liệu để MyBatis chọn định nghĩa, không phải phần cần thêm vào tên phương thức.

```text
ProductMapper.findPage(...)
          |
          v
Factory có databaseId = postgresql
          |
          v
Biến thể findPage dành cho postgresql
```

## 2. Database ID đến từ đâu?

Cách phổ biến là cấu hình `DatabaseIdProvider`. `VendorDatabaseIdProvider` đọc thông tin hệ quản trị từ JDBC metadata và ánh xạ sang tên ngắn do dự án quy định.

Ví dụ các tên ngắn:

```text
PostgreSQL            -> postgresql
MySQL                 -> mysql
Microsoft SQL Server  -> sqlserver
```

Tên bên trái liên quan tới tên sản phẩm mà JDBC driver cung cấp, không phải tên driver class, URL JDBC hoặc tên datasource bean. Tên bên phải là chuỗi sẽ xuất hiện trong thuộc tính `databaseId` của mapper XML.

Nếu dự án dùng `pg` trong provider nhưng XML dùng `postgresql`, hai giá trị đó không tự được xem là tương đương. Hãy giữ một quy ước thống nhất và chính xác về hoa thường.

## 3. Cấu hình provider trong MyBatis XML

Phần khai báo có thể đặt trong `<configuration>` theo thứ tự cấu hình MyBatis, sau phần môi trường nếu có và trước phần mapper:

```xml
<databaseIdProvider type="DB_VENDOR">
    <property name="PostgreSQL" value="postgresql"/>
    <property name="MySQL" value="mysql"/>
    <property name="Microsoft SQL Server" value="sqlserver"/>
</databaseIdProvider>
```

`DB_VENDOR` là alias tích hợp cho provider theo tên sản phẩm. Provider cần datasource của môi trường tương ứng để đọc metadata.

Nếu không có mapping thuộc tính, provider theo vendor có thể dùng tên sản phẩm JDBC làm database ID. Nếu có mapping, cần bảo đảm tên sản phẩm thực tế được ánh xạ theo quy tắc của provider; một sản phẩm không khớp mapping có thể cho database ID null.

Vì vậy, kiểm tra giá trị database ID cuối cùng tốt hơn việc giả định nó đúng chỉ từ URL bắt đầu bằng `jdbc:postgresql:`.

Cơ chế đọc metadata cũng có thể cần truy cập cơ sở dữ liệu khi xây factory. Nếu datasource không kết nối được, lỗi khởi tạo provider/factory cần được chẩn đoán như một phần đường cấu hình, không phải lỗi tên statement.

## 4. Cấu hình provider bằng bean trong Spring Boot

Với MyBatis Spring Boot starter đang tự cấu hình factory, có thể khai báo:

```java
package example.config;

import java.util.Properties;

import org.apache.ibatis.mapping.DatabaseIdProvider;
import org.apache.ibatis.mapping.VendorDatabaseIdProvider;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class DatabaseVendorConfig {

    @Bean
    public DatabaseIdProvider databaseIdProvider() {
        VendorDatabaseIdProvider provider = new VendorDatabaseIdProvider();

        Properties vendorNames = new Properties();
        vendorNames.setProperty("PostgreSQL", "postgresql");
        vendorNames.setProperty("MySQL", "mysql");
        vendorNames.setProperty("Microsoft SQL Server", "sqlserver");

        provider.setProperties(vendorNames);
        return provider;
    }
}
```

Lớp cấu hình phải được Spring nạp. Với factory do ứng dụng tự tạo, cần truyền provider vào chính factory bean:

```java
factoryBean.setDatabaseIdProvider(databaseIdProvider);
```

Một bean tồn tại trong context không tự bảo đảm mọi factory thủ công đều sử dụng nó.

Chọn nơi sở hữu provider rõ ràng. Nếu XML đã khai báo provider, không thêm một provider Spring cạnh tranh mà không kiểm tra cách hai nguồn cấu hình tương tác trong đường tạo factory của dự án.

## 5. Quy tắc chọn statement

MyBatis có hai loại định nghĩa:

- Định nghĩa không có `databaseId`: bản chung, có thể làm fallback.
- Định nghĩa có `databaseId`: bản dành cho database ID tương ứng.

Với cùng namespace và ID:

| Database ID của cấu hình | Các định nghĩa có sẵn | Statement được chọn |
|---|---|---|
| `postgresql` | Chung và `postgresql` | Bản `postgresql` |
| `mysql` | Chung và `postgresql` | Bản chung |
| `mysql` | Chỉ có `postgresql` | Không có statement phù hợp |
| null | Chung và các bản theo vendor | Bản chung |
| null | Chỉ có các bản theo vendor | Không có statement phù hợp |

Nếu có cả bản chung và bản khớp database ID, bản khớp được ưu tiên. Không cần dựa vào việc “định nghĩa nào nằm cuối XML” để ghi đè.

Hai định nghĩa cùng ID và cùng database ID trong một cấu hình không phải cơ chế override hợp lệ. Chúng có thể gây lỗi trùng mapped statement; cần loại khai báo trùng hoặc tài nguyên bị nạp hai lần.

## 6. Ví dụ phân trang: giữ nguyên interface Java

Ví dụ dưới đây dùng một statement chung với `OFFSET/FETCH`, một biến thể PostgreSQL dùng `LIMIT/OFFSET` và một biến thể MySQL dùng cú pháp `LIMIT offset, count`.

Bản chung chỉ được coi là hợp lệ trên những hệ quản trị/phiên bản thực sự hỗ trợ cú pháp đó. “Không gắn databaseId” không có nghĩa MyBatis chứng nhận SQL chạy ở mọi database.

### 6.1. Model và mapper

```java
package example.product;

public class ProductRow {
    private long id;
    private String name;

    public long getId() {
        return id;
    }

    public void setId(long id) {
        this.id = id;
    }

    public String getName() {
        return name;
    }

    public void setName(String name) {
        this.name = name;
    }
}
```

```java
package example.product;

import java.util.List;
import org.apache.ibatis.annotations.Param;

public interface ProductMapper {
    List<ProductRow> findPage(@Param("offset") long offset,
                              @Param("limit") int limit);
}
```

Caller cần kiểm tra offset không âm, limit dương và có mức tối đa phù hợp. Thứ tự theo `id` duy nhất giúp kết quả phân trang xác định trên tập dữ liệu tĩnh.

### 6.2. Mapper XML

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="example.product.ProductMapper">
    <resultMap id="productRow" type="example.product.ProductRow">
        <id property="id" column="id"/>
        <result property="name" column="name"/>
    </resultMap>

    <select id="findPage" resultMap="productRow">
        SELECT id, name
        FROM product
        ORDER BY id
        OFFSET #{offset} ROWS
        FETCH NEXT #{limit} ROWS ONLY
    </select>

    <select id="findPage"
            databaseId="postgresql"
            resultMap="productRow">
        SELECT id, name
        FROM product
        ORDER BY id
        LIMIT #{limit}
        OFFSET #{offset}
    </select>

    <select id="findPage"
            databaseId="mysql"
            resultMap="productRow">
        SELECT id, name
        FROM product
        ORDER BY id
        LIMIT #{offset}, #{limit}
    </select>
</mapper>
```

Cả ba định nghĩa có cùng ID và cùng result map. Một factory chỉ chọn định nghĩa phù hợp theo quy tắc ở trên.

Với provider đã minh họa:

| Giá trị cấu hình | Định nghĩa được dùng trong ví dụ |
|---|---|
| `postgresql` | Có `databaseId="postgresql"` |
| `mysql` | Có `databaseId="mysql"` |
| `sqlserver` | Bản chung không có databaseId, với phiên bản SQL Server hỗ trợ OFFSET/FETCH |
| null hoặc giá trị khác | Bản chung được chọn về mặt mapping; cú pháp có chạy được hay không vẫn phải xác minh |

## 7. Khi không muốn fallback chung

Nếu không có một SQL chung đã được kiểm chứng cho các vendor còn lại, có thể chỉ khai báo các biến thể được hỗ trợ:

```xml
<select id="findPage" databaseId="postgresql" resultMap="productRow">
    SELECT id, name
    FROM product
    ORDER BY id
    LIMIT #{limit} OFFSET #{offset}
</select>

<select id="findPage" databaseId="mysql" resultMap="productRow">
    SELECT id, name
    FROM product
    ORDER BY id
    LIMIT #{offset}, #{limit}
</select>
```

Khi database ID không có bản phù hợp, statement có thể không được đăng ký và lời gọi mapper sẽ lỗi nếu không kiểm tra trước. Có thể chủ động kiểm tra các statement bắt buộc lúc khởi động để báo cấu hình không hỗ trợ sớm hơn.

Việc thiếu fallback có thể là lựa chọn có chủ đích để tránh chạy một phương ngữ chưa được kiểm chứng. Ngược lại, nếu đã có bản chung đúng, dùng fallback giúp giảm SQL lặp.

## 8. Fallback là quy tắc nạp, không phải xử lý lỗi runtime

MyBatis không có quy trình:

```text
Chạy SQL PostgreSQL
   -> nếu lỗi thì thử MySQL
   -> nếu vẫn lỗi thì chạy bản chung
```

Statement được chọn khi xây cấu hình/nạp mapping. Nếu SQL đã chọn có lỗi cú pháp hoặc không tương thích phiên bản database, lời gọi thất bại; nó không tự chuyển sang một định nghĩa khác.

Do đó, fallback không nên được dùng như một cơ chế thử-và-sai để khám phá database lúc runtime.

## 9. Database ID không chọn datasource theo từng request

Database ID được xác định cho cấu hình/factory trong quá trình xây dựng. Nó không tự đọc lại tên sản phẩm ở mỗi lần gọi mapper.

Nếu ứng dụng có PostgreSQL và MySQL đồng thời, cách thông thường là tạo factory tương ứng với từng datasource, mỗi factory nhận database ID của nguồn đó, rồi liên kết mapper đúng nhóm.

```text
Factory A -> PostgreSQL -> databaseId postgresql -> biến thể PostgreSQL
Factory B -> MySQL      -> databaseId mysql      -> biến thể MySQL
```

Một datasource định tuyến đổi giữa các hệ quản trị khác nhau dưới cùng một factory không tự làm MyBatis chọn lại các mapped statement cho mỗi request. Nếu factory đã nạp biến thể của một vendor, đổi connection phía dưới có thể đưa SQL sai sang vendor khác.

Cần thiết kế cơ chế định tuyến/factory phù hợp thay vì sửa `Configuration.databaseId` trên một factory dùng chung đang hoạt động. Thay đổi thuộc tính đó không tự tái nạp an toàn mọi statement đã được chọn trước đó.

## 10. So sánh với biến _databaseId trong SQL động

MyBatis cũng cung cấp `_databaseId` cho SQL động trong ngữ cảnh phù hợp. Có thể dùng một statement với các nhánh nhỏ:

```xml
<select id="findPageDynamic" resultMap="productRow">
    SELECT id, name
    FROM product
    ORDER BY id
    <choose>
        <when test="_databaseId == 'mysql'">
            LIMIT #{offset}, #{limit}
        </when>
        <otherwise>
            OFFSET #{offset} ROWS
            FETCH NEXT #{limit} ROWS ONLY
        </otherwise>
    </choose>
</select>
```

Đây là cách thay thế khi phần khác biệt nhỏ và fallback được hỗ trợ. Nếu dùng thật, interface cần phương thức `findPageDynamic` tương ứng.

| Cách | Khi phù hợp |
|---|---|
| Nhiều statement cùng ID, khác databaseId | SQL khác đáng kể, muốn từng biến thể độc lập và dễ đọc |
| Một statement có `_databaseId` | Chỉ một đoạn ngắn thay đổi, phần chung lớn |

`_databaseId` vẫn phản ánh cấu hình của factory, không biến một factory thành bộ tự chuyển phương ngữ theo datasource của từng request.

Không dùng chuỗi vendor do client tùy ý gửi lên để ghép một nhánh SQL bằng `${...}`. Giá trị tham số dữ liệu vẫn cần bind bằng `#{...}`.

## 11. Hợp đồng của các biến thể phải tương đương

Giữ cùng tên phương thức chưa đủ nếu các biến thể có ý nghĩa khác nhau. Cần xác nhận:

- Các cột trả về và alias khớp result mapping.
- Thứ tự sắp xếp và cách xử lý giá trị trùng/null phù hợp hợp đồng.
- Offset, limit và quy tắc giới hạn có cùng ý nghĩa.
- Kiểu dữ liệu số, thời gian và chuỗi được ánh xạ đúng.
- Với DML, số hàng và generated keys được xử lý đúng theo driver/hệ quản trị.

Ví dụ các dạng upsert của nhiều hệ quản trị có thể khác về số hàng được báo hoặc cách trả khóa. Không dùng cùng một phép kiểm tra `affectedRows == 1` cho mọi biến thể mà chưa xác minh hợp đồng.

Tương tự, hai hàm có tên gần giống nhưng một hàm trả thời điểm bắt đầu giao dịch còn một hàm trả đồng hồ hiện tại không mặc định tương đương về nghiệp vụ.

## 12. Database ID không mặc định biểu đạt phiên bản tính năng

Hai phiên bản cùng hệ quản trị có thể cung cấp cùng tên sản phẩm JDBC nhưng hỗ trợ cú pháp khác nhau. Mapping `sqlserver` hoặc `postgresql` không tự chứng minh mọi tính năng của SQL đang dùng đều tồn tại ở phiên bản triển khai.

Hãy xác định phạm vi phiên bản được hỗ trợ và kiểm thử trên phạm vi đó. Nếu thật sự cần tách theo khả năng/phiên bản, có thể thiết kế một provider tùy chỉnh hoặc cách tổ chức cấu hình phù hợp, nhưng cần giữ quy tắc đơn giản và dễ quan sát.

Không mở rộng database ID thành một tập tên tùy tiện đến mức mỗi mapper phải đoán ý nghĩa riêng. Tên ID là hợp đồng chung của toàn bộ cấu hình.

## 13. Kiểm tra statement đã được chọn

Kiểm tra metadata trên đúng factory:

```java
org.apache.ibatis.session.Configuration configuration =
        sqlSessionFactory.getConfiguration();

String actualDatabaseId = configuration.getDatabaseId();

String statementId = "example.product.ProductMapper.findPage";
MappedStatement statement = configuration.getMappedStatement(statementId);

System.out.println("Configuration databaseId = " + actualDatabaseId);
System.out.println("Selected statement databaseId = " + statement.getDatabaseId());
```

`MappedStatement` thuộc `org.apache.ibatis.mapping`.

Hai giá trị có thể khác theo ý nghĩa:

- Cấu hình là `postgresql`, bản chọn có `postgresql`: đã chọn biến thể riêng.
- Cấu hình là `sqlserver`, bản chọn có database ID null: đang dùng bản chung trong ví dụ.

Database ID null ở mapped statement không tự chứng minh provider thất bại. Cần xem cả database ID của cấu hình và tập biến thể đã khai báo.

Có thể kiểm tra trước statement bắt buộc:

```java
if (!configuration.hasStatement("example.product.ProductMapper.findPage")) {
    throw new IllegalStateException("Không có statement findPage phù hợp");
}
```

Nếu ứng dụng có nhiều factory, kiểm tra từng factory; kết quả ở factory mặc định không chứng minh mapper khác đã được liên kết đúng.

## 14. Kiểm thử trên từng hệ quản trị được hỗ trợ

Một ma trận kiểm tra nên bao gồm:

| Trường hợp | Điều cần xác minh |
|---|---|
| PostgreSQL với ID `postgresql` | Chọn đúng biến thể và truy vấn trả trang đúng |
| MySQL với ID `mysql` | Thứ tự tham số LIMIT đúng offset/count |
| Vendor dùng bản chung | SQL fallback thực sự được hỗ trợ |
| Provider trả null | Hành vi bản chung/thiếu statement rõ ràng |
| Database ID sai tên | Phát hiện được biến thể không được chọn |
| Trùng định nghĩa cùng ID/vendor | Cấu hình lỗi được nhận diện, không ghi đè âm thầm |
| DML có biến thể | Số hàng, khóa sinh và rollback đúng hợp đồng |
| Bản đóng gói | Provider và mapper XML có trong runtime artifact |

Với truy vấn phân trang mẫu, chuẩn bị dữ liệu có thứ tự biết trước rồi kiểm tra trang đầu, trang giữa, trang cuối và giới hạn biên.

Không chỉ chạy trên một database in-memory rồi kết luận các biến thể vendor đã hoạt động. Database thử nghiệm có thể chấp nhận một phần cú pháp của hệ khác nhưng khác driver, kiểu dữ liệu hoặc semantics.

Có thể tái sử dụng cùng các ca kiểm tra hợp đồng mapper trên nhiều môi trường database thật/đại diện để giảm lệch hành vi giữa các biến thể.

## 15. Các lỗi thường gặp

| Biểu hiện | Hướng kiểm tra |
|---|---|
| Bản riêng không được dùng | Database ID cuối cùng có khớp chính xác thuộc tính XML không? |
| Có mapper bean nhưng thiếu statement | Không có bản chung hoặc bản khớp vendor; XML cũng có thể chưa được nạp |
| Dùng bản chung ngoài dự kiến | Provider trả ID khác/null hoặc mapping sản phẩm không đúng |
| Lỗi cú pháp dù có fallback | Fallback không tự chạy sau lỗi; statement đã được chọn từ lúc cấu hình |
| Statement trùng | Cùng ID/vendor bị khai báo lặp hoặc XML nạp nhiều lần |
| Chạy đúng ở một factory, sai ở factory khác | Provider, datasource và mapper linkage không tương ứng |
| SQL sai khi đổi nguồn định tuyến | Một factory không tự chọn lại mapped statement theo mỗi connection |
| Chạy được ở bản database mới nhưng lỗi ở bản cũ | Database ID chỉ nhận diện vendor theo hợp đồng đã cấu hình, chưa đủ biểu đạt khả năng phiên bản |

Khi chẩn đoán, bắt đầu từ `Configuration.getDatabaseId()`, sau đó xem mapped statement được chọn và SQL thực tế. Đừng chỉ nhìn một thuộc tính `databaseId` trong XML mà kết luận biến thể đó chắc chắn đang được dùng.

## 16. Nguyên tắc tổ chức

Đặt một quy ước database ID chung cho module, chọn provider ở một nơi rõ ràng và giữ biến thể SQL cùng hợp đồng tham số/kết quả. Dùng bản chung cho phần đã được kiểm chứng là dùng chung; dùng biến thể riêng cho khác biệt thật sự và kiểm tra thiếu hỗ trợ sớm khi cần.

`databaseId` giúp giữ interface Java ổn định trong khi SQL thể hiện rõ phương ngữ. Giá trị của cơ chế này nằm ở việc lựa chọn có thể quan sát và kiểm thử, không phải ở việc che mọi khác biệt giữa các hệ quản trị khỏi thiết kế ứng dụng.