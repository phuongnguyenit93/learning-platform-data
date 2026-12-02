# Vai trò của databaseIdProvider

`databaseIdProvider` giúp MyBatis xác định một ID đại diện cho cơ sở dữ liệu mà `SqlSessionFactory` đang sử dụng. ID này cho phép cấu hình chọn mapped statement phù hợp khi các hệ quản trị cần cú pháp SQL khác nhau.

Cơ chế này hữu ích khi ứng dụng giữ cùng Mapper interface nhưng hỗ trợ nhiều dialect. Nó không tự chuyển đổi SQL và không tự định tuyến mỗi request sang một cơ sở dữ liệu khác; lập trình viên vẫn phải viết các biến thể SQL và cấu hình nguồn dữ liệu đúng.

## 1. Bài toán mà provider giải quyết

Giả sử cùng một chức năng đọc trang sản phẩm nhưng hai cơ sở dữ liệu dùng cú pháp khác nhau:

```sql
-- Một dạng LIMIT/OFFSET.
ORDER BY id
LIMIT :limit OFFSET :offset;
```

```sql
-- Một dạng OFFSET/FETCH.
ORDER BY id
OFFSET :offset ROWS FETCH NEXT :limit ROWS ONLY;
```

Service không nhất thiết cần hai interface như `MySqlProductMapper` và `SqlServerProductMapper` chỉ vì chi tiết cú pháp này khác nhau. Có thể giữ một phương thức `findPage` và để cấu hình MyBatis chọn statement theo database ID của factory.

```text
Mapper interface: ProductMapper.findPage(...)
    |
    +-- factory có databaseId=mysql     --> SQL dành cho mysql
    +-- factory dùng một ID khác        --> biến thể phù hợp hoặc SQL mặc định
```

Provider cung cấp căn cứ lựa chọn. Nó không biết nghiệp vụ phân trang hoặc tự thêm mệnh đề đúng vào một SQL chưa được viết.

## 2. Thời điểm xác định database ID

Trong cấu hình tích hợp thông thường, database ID được xác định khi xây dựng `SqlSessionFactory`, trước hoặc trong quá trình nạp các statement liên quan.

```text
DataSource đã chọn
    --> databaseIdProvider đọc thông tin DB
    --> đặt databaseId trong Configuration
    --> nạp Mapper XML và chọn biến thể statement
    --> factory phục vụ các lời gọi Mapper
```

Provider tích hợp theo vendor sử dụng metadata JDBC của kết nối, đặc biệt tên sản phẩm cơ sở dữ liệu. Vì vậy, quá trình tạo factory có thể cần lấy một kết nối hợp lệ ngay lúc khởi tạo.

Đây là một quyết định của cấu hình factory, không phải một tham số được suy lại tùy tiện cho từng lần gọi Mapper. Nếu backend thay đổi, không nên mặc định factory hiện có sẽ tự nạp lại toàn bộ biến thể SQL.

## 3. VendorDatabaseIdProvider và tên rút gọn

MyBatis có `VendorDatabaseIdProvider`. Trong XML cấu hình MyBatis, bí danh `DB_VENDOR` dùng cho provider này.

Ví dụ fragment cấu hình:

```xml
<databaseIdProvider type="DB_VENDOR">
    <property name="PostgreSQL" value="postgres"/>
    <property name="MySQL" value="mysql"/>
    <property name="Oracle" value="oracle"/>
    <property name="Microsoft SQL Server" value="sqlserver"/>
</databaseIdProvider>
```

Fragment cần đặt ở vị trí hợp lệ trong file cấu hình MyBatis, cùng phần môi trường và Mapper của ứng dụng. Các khóa `name` được so với tên sản phẩm JDBC phù hợp; các giá trị `value` là ID ngắn mà dự án muốn dùng trong statement.

| Tên sản phẩm được nhận diện | Database ID của ví dụ |
|---|---|
| PostgreSQL | `postgres` |
| MySQL | `mysql` |
| Oracle | `oracle` |
| Microsoft SQL Server | `sqlserver` |

Những ID ngắn này là quy ước của ứng dụng, không phải các từ bắt buộc của MyBatis. Nếu chọn `postgresql` thay vì `postgres`, mọi `databaseId` và điều kiện liên quan phải dùng cùng giá trị.

### 3.1. Khi có hoặc không có bảng ánh xạ

Nếu không khai báo bảng chuyển tên, provider có thể dùng trực tiếp tên sản phẩm do metadata trả về. Khi có properties ánh xạ, provider chuyển tên được nhận diện sang ID đã cấu hình; trường hợp không khớp có thể dẫn đến database ID bằng `null`.

Provider vendor dùng việc khớp tên sản phẩm theo cơ chế của nó, không phải một bộ phân tích dialect đầy đủ. Tránh tạo các khóa chồng lấn như một tên quá rộng cùng tên cụ thể hơn rồi dựa vào thứ tự properties để chọn ý nghĩa.

Đừng suy luận mọi driver của một họ cơ sở dữ liệu đều trả chính xác cùng chuỗi product name. Kiểm tra metadata và giá trị thực tế của factory trong môi trường được hỗ trợ.

## 4. Đăng ký provider trong Spring Boot

Với cơ chế tích hợp tương ứng của MyBatis Spring Boot starter, có thể cung cấp provider dưới dạng bean:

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

        Properties vendors = new Properties();
        vendors.setProperty("PostgreSQL", "postgres");
        vendors.setProperty("MySQL", "mysql");
        vendors.setProperty("Oracle", "oracle");
        vendors.setProperty("Microsoft SQL Server", "sqlserver");

        provider.setProperties(vendors);
        return provider;
    }
}
```

Starter có thể đưa bean này vào factory tự cấu hình. Nếu ứng dụng tự tạo `SqlSessionFactoryBean`, cần liên kết provider trong chính mã tạo factory:

```java
factoryBean.setDataSource(dataSource);
factoryBean.setDatabaseIdProvider(databaseIdProvider);
```

Có bean provider trong Spring context không tự chứng minh mọi factory thủ công đều sử dụng nó. Trong ứng dụng nhiều nguồn dữ liệu, kiểm tra từng factory riêng.

Không khai báo lặp cùng một chính sách ở nhiều nơi mà chưa xác định nguồn cấu hình nào được dùng. Cấu hình XML, bean provider và factory thủ công cần tạo thành một đường liên kết rõ ràng.

## 5. Chọn statement bằng thuộc tính databaseId

Mapper có thể giữ một API:

```java
package example.catalog;

import java.util.List;
import org.apache.ibatis.annotations.Param;

public interface ProductMapper {
    List<ProductRow> findPage(@Param("offset") long offset,
                              @Param("limit") int limit);
}
```

XML có hai biến thể với cùng ID:

```xml
<mapper namespace="example.catalog.ProductMapper">

    <select id="findPage"
            databaseId="mysql"
            resultType="example.catalog.ProductRow">
        SELECT id, name
        FROM product
        ORDER BY id
        LIMIT #{limit} OFFSET #{offset}
    </select>

    <select id="findPage"
            databaseId="postgres"
            resultType="example.catalog.ProductRow">
        SELECT id, name
        FROM product
        ORDER BY id
        LIMIT #{limit} OFFSET #{offset}
    </select>

    <select id="findPage" resultType="example.catalog.ProductRow">
        SELECT id, name
        FROM product
        ORDER BY id
        OFFSET #{offset} ROWS FETCH NEXT #{limit} ROWS ONLY
    </select>

</mapper>
```

`ProductRow` là model có `id` và `name` tương ứng. XML thực tế cần khai báo đầy đủ theo định dạng MyBatis mà dự án sử dụng.

Ví dụ dùng các biến thể cụ thể cho MySQL/PostgreSQL và một biến thể mặc định theo cú pháp OFFSET/FETCH. Biến thể mặc định chỉ thích hợp với những hệ quản trị và phiên bản mà cú pháp đó thực sự được hỗ trợ, chẳng hạn các môi trường SQL Server/Oracle tương ứng.

Không có `databaseId` không có nghĩa “SQL này chạy được ở mọi cơ sở dữ liệu”. Nó chỉ có nghĩa đây là statement mặc định theo quy tắc lựa chọn của MyBatis.

## 6. Quy tắc ưu tiên giữa statement riêng và mặc định

Với cùng namespace và statement ID:

1. Biến thể có `databaseId` khớp database ID hiện tại được ưu tiên.
2. Biến thể không có `databaseId` có thể làm mặc định khi không có biến thể riêng phù hợp.
3. Biến thể gắn một database ID khác không được xem là statement hiện tại chỉ vì nó có cùng tên phương thức.

Áp dụng cho ví dụ:

| Database ID của factory | Statement được dùng |
|---|---|
| `mysql` | Biến thể `databaseId="mysql"` |
| `postgres` | Biến thể `databaseId="postgres"` |
| `sqlserver` | Statement mặc định, nếu không có biến thể `sqlserver` riêng |
| `oracle` | Statement mặc định, nếu không có biến thể `oracle` riêng |
| `null` hoặc một ID chưa có biến thể | Có thể dùng mặc định; tính hợp lệ SQL vẫn do ứng dụng chịu trách nhiệm |

Nếu chỉ khai báo các statement chuyên biệt và không có biến thể khớp hoặc mặc định, mapped statement cần gọi có thể không được nạp. Khi gọi Mapper, ứng dụng có thể gặp lỗi không tìm thấy statement.

Hai khai báo cùng một ID không phải lúc nào cũng là lỗi trùng: biến thể theo database ID là một cơ chế được hỗ trợ. Nhưng hai khai báo trùng cho cùng trường hợp lựa chọn vẫn có thể gây lỗi cấu hình, đặc biệt khi nhiều file XML bị nạp lặp.

## 7. _databaseId trong SQL động

Khi có database ID trong cấu hình, SQL động có thể dùng biến `_databaseId` để chọn một phần cú pháp:

```xml
<select id="findPage" resultType="example.catalog.ProductRow">
    SELECT id, name
    FROM product
    ORDER BY id
    <choose>
        <when test="_databaseId == 'mysql' or _databaseId == 'postgres'">
            LIMIT #{limit} OFFSET #{offset}
        </when>
        <otherwise>
            OFFSET #{offset} ROWS FETCH NEXT #{limit} ROWS ONLY
        </otherwise>
    </choose>
</select>
```

Đây là cách viết thay thế cho ví dụ nhiều statement cùng ID, không phải yêu cầu thêm cả hai thiết kế vào cùng namespace.

SQL động phù hợp khi khác biệt nhỏ và phần chung còn dễ đọc. Nếu mỗi vendor cần cấu trúc truy vấn khác đáng kể, các statement riêng thường dễ xem xét và kiểm thử hơn một khối `<choose>` quá lớn.

`_databaseId` là ngữ cảnh của cấu hình, không phải một tham số do người gọi tùy ý truyền để đổi nguồn dữ liệu của statement đang thực thi.

## 8. Provider không phải bộ chuyển đổi dialect

Sau khi biết `databaseId=mysql`, MyBatis không tự làm những việc như:

- Chuyển `LIMIT` sang `OFFSET/FETCH` hoặc ngược lại.
- Thay cú pháp sequence, identity hoặc generated keys cho đúng vendor.
- Viết lại upsert, hàm thời gian, kiểu JSON hoặc cách khóa hàng.
- Làm mọi kiểu dữ liệu và quy tắc null/boolean giống nhau giữa các hệ quản trị.

Những khác biệt này cần được thể hiện trong SQL, mapping, TypeHandler hoặc cấu hình phù hợp. Provider chỉ tạo một khóa chọn để cấu hình phân nhánh có chủ đích.

Các biến thể phải giữ cùng hợp đồng nghiệp vụ khi đó là mục tiêu. Ví dụ phương thức `findPage` cần cùng thứ tự, cùng ý nghĩa offset/limit và cùng trường kết quả ở mọi hệ được hỗ trợ.

Nếu một vendor trả thêm dữ liệu hoặc có cách hiểu thời gian khác, việc cùng dùng một tên phương thức chưa làm các kết quả tương đương.

## 9. Product name không mô tả mọi khả năng phiên bản

Hai máy chủ cùng product name có thể khác phiên bản hoặc khả năng được bật. Một ID `oracle` không tự cho biết máy chủ có hỗ trợ mọi cú pháp Oracle mà dự án muốn dùng.

Nếu thật sự cần lựa chọn theo phiên bản hoặc một đặc tính khác, có thể viết một `DatabaseIdProvider` phù hợp với hợp đồng API để đọc metadata cần thiết và trả ID được thiết kế rõ ràng.

Không nên chia quá nhiều ID chỉ để che việc chưa xác định các phiên bản cơ sở dữ liệu được hỗ trợ. Trước hết đặt phạm vi hỗ trợ của ứng dụng, sau đó chỉ tách biến thể khi có một khác biệt cần thiết.

Khi không nhận diện được hệ quản trị mong đợi, cân nhắc phát hiện sớm thay vì âm thầm dùng mặc định có thể sai cú pháp. Chính sách fail-fast cần được thiết kế cùng cấu hình và phép kiểm tra khởi tạo.

## 10. Quan hệ với nhiều DataSource và routing

Với hai factory cố định:

```text
factory A --> PostgreSQL --> databaseId=postgres
factory B --> MySQL      --> databaseId=mysql
```

Mỗi factory giữ cấu hình và các statement phù hợp của nó. Mapper phải được liên kết với đúng factory/template; provider không làm thay việc `@MapperScan` hoặc qualifier chọn nguồn.

Với một routing datasource có thể đi đến nhiều vendor phía sau, không nên giả định một provider được gọi lúc tạo factory sẽ chọn lại dialect cho từng request. Kết nối dùng để nhận diện lúc khởi tạo có thể chỉ phản ánh một tuyến tại thời điểm đó.

Nếu các tuyến thực sự có dialect khác nhau, cần một kiến trúc factory/statement phù hợp và được kiểm chứng. Đổi một biến routing sau khi mapped statement đã được nạp không tự khiến SQL bên trong được biên dịch lại theo vendor mới.

Provider cũng không định nghĩa giao dịch xuyên nguồn. Việc một factory biết vendor nào đang dùng không tạo một cơ chế commit chung cho nhiều cơ sở dữ liệu.

## 11. Quan sát cấu hình đã được chọn

Có thể kiểm tra database ID sau khi factory hoàn tất:

```java
org.apache.ibatis.session.Configuration configuration =
        sqlSessionFactory.getConfiguration();

System.out.println(configuration.getDatabaseId());

MappedStatement statement = configuration.getMappedStatement(
        "example.catalog.ProductMapper.findPage");

System.out.println(statement.getDatabaseId());
```

`MappedStatement` thuộc `org.apache.ibatis.mapping`. Giá trị ID của statement bằng `null` có thể có nghĩa biến thể mặc định đã được chọn; nó không tự đồng nghĩa statement bị thiếu.

Nếu ID của factory không như mong đợi, kiểm tra provider có được liên kết không, factory thực sự dùng nguồn dữ liệu nào và metadata tên sản phẩm mà driver trả về.

Nếu ID đúng nhưng SQL sai, kiểm tra giá trị `databaseId` trong XML, namespace/ID, fallback mặc định và tài nguyên đã được nạp. Hai vấn đề này nằm ở hai bước khác nhau của chuỗi cấu hình.

## 12. Kiểm chứng trên từng hệ quản trị được hỗ trợ

Một bộ kiểm thử nên xác nhận cả lựa chọn và hành vi:

| Phép kiểm | Mục đích |
|---|---|
| Database ID của factory | Provider nhận diện đúng nguồn dữ liệu thực tế |
| Biến thể statement được nạp | Quy tắc ưu tiên và fallback đúng thiết kế |
| Gọi Mapper thật | SQL hợp lệ với driver, schema và phiên bản đích |
| So sánh kết quả nghiệp vụ | Các biến thể trả cùng ý nghĩa, thứ tự và kiểu dữ liệu mong muốn |
| Vendor không được hỗ trợ | Có hành vi phát hiện hoặc fallback rõ ràng |
| Nhiều factory | Mỗi factory giữ ID và registry riêng phù hợp |

Không chỉ chạy trên một cơ sở dữ liệu thử rồi coi tất cả nhánh XML đã được kiểm chứng. Các statement của vendor khác có thể không được lựa chọn trong factory của bài thử đó.

Một phép thử chỉ nhìn chuỗi SQL cũng chưa xác nhận được kiểu JDBC, cách bind tham số hoặc cú pháp theo phiên bản máy chủ. Với những biến thể quan trọng, cần truy vấn tích hợp trên hệ đại diện phù hợp.

## 13. Nguyên tắc sử dụng

Dùng `databaseIdProvider` để nhận diện rõ ngữ cảnh vendor của factory, đặt ID ổn định và viết các biến thể giữ cùng hợp đồng Mapper. Chọn fallback có chủ đích thay vì xem statement mặc định là SQL phổ quát.

Khi kết hợp provider với nguồn dữ liệu, Mapper scan và kiểm thử từng dialect, ứng dụng có thể giữ API Java nhất quán mà vẫn thể hiện chính xác những khác biệt SQL cần thiết của từng hệ quản trị.
