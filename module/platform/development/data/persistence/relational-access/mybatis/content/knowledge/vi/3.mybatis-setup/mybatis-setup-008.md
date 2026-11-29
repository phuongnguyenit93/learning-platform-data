# Đăng ký Mapper và thực hiện truy vấn đầu tiên

## 1. Kết quả cần đạt

Trong module **MYBATIS**, ứng dụng Java chủ động viết SQL, còn MyBatis bind tham số và ánh xạ dữ liệu trả về đối tượng theo cấu hình. Bài học thuộc chương **Thiết lập**, giúp bạn nối các thành phần đó thành một truy vấn có thể thực thi và giải thích được.

Ta sẽ tìm một khách hàng theo khóa chính bằng Java thuần và PostgreSQL. Ví dụ dùng Mapper interface kết hợp Mapper XML để thấy rõ mối liên hệ giữa tên phương thức, namespace, statement id, tham số và result map.

Sau bài học, bạn cần:

- Đăng ký Mapper với đúng cấu hình MyBatis.
- Hiểu vì sao một interface Java chưa đủ để MyBatis thực thi SQL.
- Lấy Mapper qua SqlSession, gọi truy vấn và đọc đối tượng kết quả.
- Xử lý trường hợp không có dữ liệu.
- Phân biệt lỗi đăng ký Mapper, lỗi không tìm thấy statement, lỗi kết nối và lỗi ánh xạ.

Truy vấn đầu tiên là nền tảng để học tiếp SQL động, TypeHandler, giao dịch, cache, batch và tích hợp Spring Boot. Chưa cần bật các tính năng nâng cao để kiểm chứng đường đi cơ bản.

## 2. Chuẩn bị môi trường và cấu trúc ví dụ

### 2.1. Điều kiện trước khi bắt đầu

Dự án cần có:

- JDK và công cụ build đã được thiết lập phù hợp.
- MyBatis core, tọa độ `org.mybatis:mybatis`, trên compile và runtime classpath.
- PostgreSQL JDBC driver, tọa độ `org.postgresql:postgresql`, trên runtime classpath.
- Một cơ sở dữ liệu thử riêng, tài khoản kết nối và khả năng chạy SQL chuẩn bị dữ liệu.
- Cơ chế đưa `src/main/resources` vào đầu ra và sản phẩm đóng gói.

Chọn phiên bản thư viện theo bộ tương thích của dự án. Ví dụ không yêu cầu Spring, Lombok hoặc một thư viện pool bên ngoài.

Không chạy script tạo bảng mẫu trên cơ sở dữ liệu có dữ liệu nghiệp vụ thật. Dùng môi trường thử để có thể tạo và kiểm tra dữ liệu rõ ràng.

### 2.2. Các thành phần sẽ tạo trong dự án thực hành

```text
src/main/java/
  example/mybatis/Customer.java
  example/mybatis/CustomerMapper.java
  example/mybatis/FirstQueryApp.java
src/main/resources/
  mybatis-config.xml
  mapper/CustomerMapper.xml
```

Tên resource trên classpath là `mybatis-config.xml` và `mapper/CustomerMapper.xml`, không có tiền tố `src/main/resources/`.

### 2.3. Quan hệ giữa các thành phần

```mermaid
flowchart TD
    A[FirstQueryApp] --> B[SqlSessionFactory]
    B --> C[SqlSession]
    C --> D[Proxy CustomerMapper]
    D --> E[Statement theo namespace và id]
    E --> F[SQL với tham số bind]
    F --> G[PostgreSQL]
    G --> H[resultMap]
    H --> I[Customer hoặc null]
```

Ứng dụng không tự tạo implementation cho CustomerMapper. MyBatis tạo proxy và dùng cấu hình đã đăng ký để thực thi phương thức tương ứng.

## 3. Chuẩn bị bảng và dữ liệu mẫu

Trong cơ sở dữ liệu thử đã chọn, chạy:

```sql
CREATE TABLE customers (
    id BIGINT PRIMARY KEY,
    full_name VARCHAR(100) NOT NULL,
    email VARCHAR(200)
);

INSERT INTO customers (id, full_name, email)
VALUES
    (1001, 'Nguyễn An', 'an@example.test'),
    (1002, 'Trần Bình', NULL);
```

Xác nhận bằng SQL trực tiếp:

```sql
SELECT id, full_name, email
FROM customers
WHERE id = 1001;
```

Script trên là script khởi tạo cho một bảng chưa tồn tại, không phải script có thể chạy lặp tùy ý. Nếu bảng đã tồn tại trong môi trường thử, kiểm tra trạng thái hiện tại thay vì tạo lại hoặc xóa dữ liệu mà chưa biết nguồn gốc.

Ta dùng hai bản ghi để kiểm tra cả tên tiếng Việt và cột email có thể `NULL`. Một mã không có trong bảng, ví dụ `9999`, dùng để kiểm tra kết quả không tìm thấy.

Đảm bảo dữ liệu chuẩn bị đã được commit nếu công cụ SQL không bật auto-commit. Nếu dữ liệu mới chỉ tồn tại trong giao dịch chưa commit của công cụ SQL, kết nối ứng dụng khác có thể chưa nhìn thấy nó.

## 4. Định nghĩa đối tượng kết quả

Tạo lớp `Customer` trong package `example.mybatis`:

```java
package example.mybatis;

public class Customer {
    private Long id;
    private String name;
    private String email;

    public Customer() {
    }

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

    public String getEmail() {
        return email;
    }

    public void setEmail(String email) {
        this.email = email;
    }
}
```

Đây là JavaBean với constructor không tham số và getter/setter tường minh. Cách này giúp bài đầu tiên tập trung vào đăng ký và ánh xạ, chưa cần mở rộng sang constructor mapping hoặc các mô hình bất biến.

Tên cột `full_name` khác property Java `name`. Ta sẽ khai báo sự khác biệt đó trong result map để không phụ thuộc vào suy đoán tên tự động.

`email` là kiểu tham chiếu nên có thể nhận `null` tương ứng dữ liệu mẫu. Việc chọn kiểu Java phải phản ánh hợp đồng dữ liệu thực tế, đặc biệt với các cột có thể `NULL`.

## 5. Khai báo Mapper interface

```java
package example.mybatis;

import org.apache.ibatis.annotations.Param;

public interface CustomerMapper {
    Customer findById(@Param("id") long id);
}
```

Hợp đồng phương thức:

| Thành phần | Ý nghĩa |
| --- | --- |
| `CustomerMapper` | API truy cập dữ liệu mà ứng dụng gọi |
| `findById` | Tên thao tác cần liên kết với statement |
| `@Param("id")` | Tên tham số dùng trong biểu thức SQL `#{id}` |
| `Customer` | Một đối tượng kết quả, hoặc `null` nếu không có dòng |

`@Param` ở đây giúp tên tham số tường minh. Bài học không dựa vào tùy chọn biên dịch giữ tên tham số Java.

Không cần viết `CustomerMapperImpl`. Cũng không dùng `new CustomerMapper()`: interface này được thực thi thông qua proxy do MyBatis cung cấp.

Không nên khai báo nhiều phương thức overload rồi kỳ vọng XML tự phân biệt statement theo kiểu tham số. Statement trong namespace được định danh bằng id; ví dụ giữ mỗi thao tác một tên rõ ràng.

## 6. Viết Mapper XML

Nội dung tài nguyên `mapper/CustomerMapper.xml`:

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="example.mybatis.CustomerMapper">
    <resultMap id="customerMap" type="example.mybatis.Customer">
        <id property="id" column="id"/>
        <result property="name" column="full_name"/>
        <result property="email" column="email"/>
    </resultMap>

    <select id="findById" resultMap="customerMap">
        SELECT id, full_name, email
        FROM customers
        WHERE id = #{id}
    </select>
</mapper>
```

### 6.1. Namespace phải khớp interface

Namespace là tên đầy đủ của interface:

```text
example.mybatis.CustomerMapper
```

Không dùng đường dẫn file như `mapper/CustomerMapper.xml` làm namespace. Đường dẫn resource và namespace có hai nhiệm vụ khác nhau: một cái giúp tìm tài nguyên, một cái giúp nhận diện nhóm statement và liên kết Mapper.

### 6.2. Statement id phải khớp phương thức

`<select id="findById">` tương ứng với phương thức `findById`.

Tên đầy đủ của statement trong ví dụ:

```text
example.mybatis.CustomerMapper.findById
```

Đây là thông tin quan trọng khi đọc lỗi hoặc kiểm tra cấu hình. MyBatis không suy luận rằng `selectCustomer` và `findById` là cùng một thao tác chỉ vì chúng có ý nghĩa gần nhau.

### 6.3. Tham số được bind bằng #{id}

SQL cuối cùng được driver xử lý theo cơ chế prepared statement, với một vị trí tham số đại diện cho mã khách hàng. MyBatis lấy giá trị theo tên `id` từ ngữ cảnh tham số và bind nó qua TypeHandler phù hợp.

Không thay bằng `${id}` để sửa một lỗi đặt tên. `${...}` là thay thế văn bản SQL và không có cùng đặc tính bind giá trị như `#{...}`.

### 6.4. resultMap mô tả đường về Java

Các cặp ánh xạ trong ví dụ:

```text
cột id         → property id
cột full_name  → property name
cột email      → property email
```

`<id>` đánh dấu thuộc tính nhận diện trong result map. Với truy vấn đơn giản này, nó ánh xạ khóa chính; ở các ánh xạ lồng nhau sau này, thông tin nhận diện còn giúp tổ chức các đối tượng kết quả.

Không cần khai báo `parameterType` cho ví dụ. MyBatis có thể xử lý tham số được truyền vào; điều quan trọng là tên tham số, kiểu dữ liệu và biểu thức sử dụng khớp nhau.

## 7. Đăng ký Mapper trong cấu hình MyBatis

Tài nguyên `mybatis-config.xml`:

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE configuration
  PUBLIC "-//mybatis.org//DTD Config 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-config.dtd">
<configuration>
    <environments default="local">
        <environment id="local">
            <transactionManager type="JDBC"/>
            <dataSource type="UNPOOLED">
                <property name="driver" value="${db.driver}"/>
                <property name="url" value="${db.url}"/>
                <property name="username" value="${db.username}"/>
                <property name="password" value="${db.password}"/>
            </dataSource>
        </environment>
    </environments>

    <mappers>
        <mapper resource="mapper/CustomerMapper.xml"/>
    </mappers>
</configuration>
```

Ví dụ dùng `UNPOOLED` để không cần quản lý một pool trong chương trình một truy vấn. Khi phát triển ứng dụng có nhiều yêu cầu, việc chọn và cấu hình pool cần được xem xét riêng.

### Hai việc được hoàn thành trong ví dụ này

1. Tài nguyên XML được nạp để đăng ký result map và statement.
2. Với namespace trỏ đến Mapper interface có trên classpath, cơ chế nạp Mapper XML của MyBatis liên kết và đăng ký interface tương ứng khi cần.

Nhờ đó, chương trình có thể lấy `CustomerMapper` từ phiên và statement `findById` có SQL để thực thi.

Các `${db...}` ở đây là placeholder cấu hình được giải quyết từ thuộc tính khởi tạo. Không nhầm chúng với việc chèn đầu vào người dùng vào SQL bằng `${...}`.

Chỉ việc đặt XML vào `src/main/resources` chưa tự làm mọi XML được đăng ký. Cấu hình phải nạp resource hoặc một cơ chế đăng ký khác phải tìm được nó.

## 8. Dựng factory, mở phiên và chạy truy vấn

Ứng dụng sau đọc cấu hình kết nối từ biến môi trường, dựng factory, kiểm tra đăng ký rồi thực hiện truy vấn:

```java
package example.mybatis;

import java.io.IOException;
import java.io.InputStream;
import java.util.Properties;
import org.apache.ibatis.io.Resources;
import org.apache.ibatis.session.SqlSession;
import org.apache.ibatis.session.SqlSessionFactory;
import org.apache.ibatis.session.SqlSessionFactoryBuilder;

public final class FirstQueryApp {
    private FirstQueryApp() {
    }

    public static void main(String[] args) throws IOException {
        long customerId = args.length == 0
                ? 1001L
                : Long.parseLong(args[0]);
        if (customerId <= 0) {
            throw new IllegalArgumentException("Mã khách hàng phải dương");
        }

        Properties properties = new Properties();
        properties.setProperty("db.driver", "org.postgresql.Driver");
        properties.setProperty("db.url", requiredEnvironment("DB_URL"));
        properties.setProperty("db.username",
                requiredEnvironment("DB_USERNAME"));
        properties.setProperty("db.password",
                requiredEnvironment("DB_PASSWORD"));

        SqlSessionFactory factory;
        try (InputStream input =
                 Resources.getResourceAsStream("mybatis-config.xml")) {
            factory = new SqlSessionFactoryBuilder()
                    .build(input, "local", properties);
        }

        if (!factory.getConfiguration().hasMapper(CustomerMapper.class)) {
            throw new IllegalStateException("CustomerMapper chưa được đăng ký");
        }
        String statementId =
                "example.mybatis.CustomerMapper.findById";
        if (!factory.getConfiguration().hasStatement(statementId)) {
            throw new IllegalStateException("Thiếu statement: " + statementId);
        }

        try (SqlSession session = factory.openSession()) {
            CustomerMapper mapper = session.getMapper(CustomerMapper.class);
            Customer customer = mapper.findById(customerId);
            if (customer == null) {
                System.out.println("Không tìm thấy khách hàng: " + customerId);
                return;
            }
            System.out.println("id=" + customer.getId());
            System.out.println("name=" + customer.getName());
            System.out.println("email=" + customer.getEmail());
        }
    }

    private static String requiredEnvironment(String name) {
        String value = System.getenv(name);
        if (value == null || value.isEmpty()) {
            throw new IllegalStateException("Thiếu biến môi trường: " + name);
        }
        return value;
    }
}
```

### 8.1. Cấp cấu hình kết nối

Ví dụ giá trị cho môi trường thử:

```text
DB_URL=jdbc:postgresql://localhost:5432/mybatis_learning
DB_USERNAME=<tài khoản thử đã tạo>
DB_PASSWORD=<mật khẩu được cấp qua môi trường chạy>
```

Các dòng trên mô tả giá trị cần cấp, không phải script tạo tài khoản hoặc cơ sở dữ liệu. Cơ sở dữ liệu `mybatis_learning` và tài khoản phải tồn tại trước khi chạy chương trình.

Cấp biến môi trường qua cấu hình chạy hoặc cơ chế quản lý cấu hình của môi trường. Không ghi mật khẩu thật vào mã nguồn, lịch sử lệnh dùng chung hoặc log. Hàm kiểm tra trong ví dụ yêu cầu các giá trị không rỗng; môi trường xác thực đặc biệt cần được điều chỉnh theo hợp đồng kết nối thực tế.

Nếu IDE đã mở từ trước, kiểm tra tiến trình chạy có thực sự nhận biến môi trường mới hay chưa. Giá trị có trong một terminal không tự chứng minh một cấu hình chạy khác đã nhận nó.

### 8.2. Vì sao có hai khối try-with-resources?

Khối thứ nhất quản lý stream đọc cấu hình. Factory được giữ lại sau khi stream đã đóng.

Khối thứ hai quản lý SqlSession dùng cho đơn vị công việc. Mapper được lấy và gọi bên trong phạm vi phiên đó. Không lưu phiên hoặc Mapper trực tiếp này để dùng sau khi khối kết thúc.

Với ứng dụng có nhiều công việc, factory thường được tạo lúc khởi động và dùng lại. Không dựng factory trước mỗi truy vấn chỉ vì ví dụ một lần chạy gồm cả khởi tạo và thực thi.

### 8.3. Có cần commit cho truy vấn này không?

Ví dụ chỉ đọc dữ liệu, không yêu cầu `commit()` để kết quả SELECT xuất hiện. Phiên vẫn phải được đóng để giải phóng tài nguyên đúng cơ chế cấu hình.

`openSession()` mặc định không bật auto-commit. Khi chuyển sang INSERT, UPDATE hoặc DELETE trong Java thuần, cần thiết kế ranh giới commit/rollback tường minh. Không sao chép ví dụ đọc rồi giả định thao tác ghi cũng tự lưu khi đóng phiên.

## 9. Chạy và đối chiếu kết quả

Biên dịch và chạy `example.mybatis.FirstQueryApp` bằng cơ chế đã cấu hình của dự án, với cả lớp, dependency runtime và resource trên classpath. Nếu chạy từ IDE, chọn đúng module chứa ứng dụng cùng đúng biến môi trường.

### Trường hợp 1: bản ghi tồn tại

Không truyền đối số, chương trình tìm mã `1001`. Với dữ liệu mẫu ban đầu, kết quả mong đợi:

```text
id=1001
name=Nguyễn An
email=an@example.test
```

### Trường hợp 2: cột nullable

Truyền đối số chương trình `1002`:

```text
id=1002
name=Trần Bình
email=null
```

Chuỗi `null` ở đầu ra do Java in giá trị tham chiếu `null`; không có nghĩa cơ sở dữ liệu lưu bốn ký tự `n`, `u`, `l`, `l` trong cột email.

### Trường hợp 3: không tìm thấy

Truyền đối số `9999`, với điều kiện mã đó không có trong dữ liệu thử:

```text
Không tìm thấy khách hàng: 9999
```

Phương thức trả một đối tượng dùng đường truy vấn một kết quả. Không có dòng phù hợp thì kết quả là `null`; có nhiều kết quả không phù hợp với hợp đồng một đối tượng có thể gây `TooManyResultsException`. Điều kiện theo khóa chính trong ví dụ giúp giới hạn tối đa một dòng.

### Bằng chứng hoàn thành

Không chỉ kiểm tra “chương trình không báo lỗi”. Cần xác nhận đúng `id`, đúng tên có dấu, đúng email, xử lý được `NULL` và trường hợp không có bản ghi.

## 10. Những cách đăng ký Mapper khác

Chọn một cách phù hợp với cấu trúc dự án và hiểu tài nguyên nào được cách đó nạp. Các ví dụ dưới đây là phương án thay thế, không phải danh sách cần thêm đồng thời vào cấu hình ban đầu.

### 10.1. Đăng ký theo resource XML

Cách đã dùng:

```xml
<mappers>
    <mapper resource="mapper/CustomerMapper.xml"/>
</mappers>
```

Ưu điểm cho bài đầu là vị trí XML rõ ràng, không yêu cầu đặt XML cạnh tên package của interface.

### 10.2. Đăng ký theo interface class

Có thể đăng ký:

```xml
<mappers>
    <mapper class="example.mybatis.CustomerMapper"/>
</mappers>
```

Nếu SQL vẫn nằm trong XML và dựa vào cơ chế tự tìm XML theo Mapper interface, vị trí resource quy ước cần tương ứng:

```text
example/mybatis/CustomerMapper.xml
```

Trong cấu trúc nguồn phổ biến, đặt ở:

```text
src/main/resources/example/mybatis/CustomerMapper.xml
```

XML giữ namespace `example.mybatis.CustomerMapper`. Không giả định đăng ký interface sẽ tự tìm XML ở mọi thư mục như `mapper/CustomerMapper.xml`.

Một lỗi thường gặp là đổi từ đăng ký resource sang đăng ký class nhưng giữ nguyên XML ở vị trí không được cơ chế tự tìm sử dụng. Interface có thể đã được đăng ký, còn statement XML vẫn thiếu.

### 10.3. Đăng ký package

```xml
<mappers>
    <package name="example.mybatis"/>
</mappers>
```

MyBatis quét Mapper interface trong package theo cơ chế của nó. SQL có thể đến từ annotation hoặc XML được tìm theo quy ước phù hợp. Quét package không biến mọi XML ở mọi thư mục thành tài nguyên tự đăng ký.

Nên tổ chức package Mapper rõ ràng để dễ kiểm soát nội dung được đăng ký.

### 10.4. Đăng ký bằng Configuration trong Java

Trong cấu hình Java thuần, có thể dùng:

```java
configuration.addMapper(CustomerMapper.class);
```

Đây là bước trên một `Configuration` đang được khởi tạo, trước khi đưa factory vào phục vụ công việc. DataSource, Environment và SQL tương ứng vẫn phải được cấu hình.

Nếu dùng XML ở vị trí quy ước, MyBatis có thể nạp XML theo interface. Nếu XML nằm ở một đường tùy ý khác, cần có bước nạp resource phù hợp; chỉ `addMapper(...)` không tự dò mọi thư mục.

### 10.5. SQL ngắn bằng annotation

Một Mapper riêng có thể khai báo SQL trực tiếp:

```java
package example.mybatis;

import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Select;

public interface CustomerNameMapper {
    @Select("SELECT full_name FROM customers WHERE id = #{id}")
    String findNameById(@Param("id") long id);
}
```

Đăng ký `CustomerNameMapper` bằng class hoặc cơ chế tương ứng rồi lấy đúng interface này từ phiên. Mapper trên không cần XML cho statement đã có annotation.

Không khai báo cùng statement SQL bằng cả annotation và XML rồi kỳ vọng MyBatis tự chọn một bản. Việc trùng định nghĩa có thể làm khởi tạo thất bại.

Annotation giúp rút ngắn truy vấn đơn giản; XML thuận tiện để quan sát result map và SQL động khi độ phức tạp tăng. Cả hai vẫn cần đăng ký Mapper.

## 11. Phân biệt Java thuần với tích hợp Spring

Trong Java thuần, `session.getMapper(CustomerMapper.class)` lấy proxy gắn với phiên do bạn mở. Đánh dấu interface bằng `@Mapper` không tự tạo ra một container quét và đăng ký nó trong chương trình Java thuần.

Trong ứng dụng dùng MyBatis-Spring hoặc Spring Boot, cơ chế quét như `@MapperScan` hoặc nhận diện `@Mapper` theo cấu hình tích hợp có thể đăng ký Mapper làm thành phần để inject. Khi đó, Mapper được dùng qua cơ chế quản lý phiên của tích hợp.

| Môi trường | Cách ứng dụng nhận Mapper | Ai quản lý phiên? |
| --- | --- | --- |
| Java thuần trong ví dụ | `session.getMapper(...)` | Mã mở và đóng SqlSession |
| MyBatis-Spring được cấu hình đúng | Inject Mapper được đăng ký | Cơ chế tích hợp với ngữ cảnh Spring |

Không giữ Mapper lấy từ một phiên Java thuần đã đóng rồi inject nó như một thành phần dùng chung. Cũng không tự commit/đóng phiên do MyBatis-Spring quản lý theo cách của ví dụ Java thuần.

Bài đầu tiên nên hoàn thành rõ một mô hình trước. Khi chuyển sang Spring Boot, kiểm tra riêng Mapper scanning, vị trí XML, DataSource, factory và transaction manager.

## 12. Chẩn đoán lỗi theo từng ranh giới

### 12.1. Không tìm thấy cấu hình

Dấu hiệu: không đọc được `mybatis-config.xml`.

Kiểm tra:

- Resource có ở đầu ra runtime và sản phẩm đóng gói không?
- Tên và chữ hoa/chữ thường có khớp không?
- Có truyền nhầm `src/main/resources/mybatis-config.xml` thay cho tên classpath không?
- IDE đang chạy đúng module không?

Không sửa URL cơ sở dữ liệu khi lỗi còn xảy ra trước bước đọc được cấu hình.

### 12.2. Mapper chưa được biết đến

Dấu hiệu thường gặp là thông báo Mapper type chưa được đăng ký trong MapperRegistry.

Kiểm tra phần `<mappers>`, interface trên classpath, namespace XML và cơ chế quét. Có file Java trong dự án chưa đồng nghĩa factory đang dùng đã đăng ký nó.

`hasMapper(CustomerMapper.class)` giúp xác nhận registry của đúng factory đang dùng, không phải một factory khác trong cùng ứng dụng.

### 12.3. Invalid bound statement

Nếu lấy được Mapper nhưng gọi phương thức báo không tìm thấy statement, kiểm tra:

```text
namespace = example.mybatis.CustomerMapper
id        = findById
```

Sau đó kiểm tra XML đã được nạp hay chưa. `hasStatement("example.mybatis.CustomerMapper.findById")` giúp xác nhận statement cụ thể.

Một interface có thể được đăng ký mà phương thức chưa có SQL tương ứng. Đây là lý do cần phân biệt đăng ký Mapper interface với đăng ký các statement của nó.

### 12.4. Parameter not found

Đối chiếu `@Param("id")` với `#{id}`. Nếu đổi một bên thành `customerId`, phải cập nhật đúng hợp đồng tên ở bên còn lại.

Không dùng nối chuỗi SQL để tránh lỗi tên tham số. Sửa tên hoặc cấu trúc parameter object đúng cách.

### 12.5. Không nạp được driver hoặc không kết nối được

Phân biệt:

- Thiếu lớp `org.postgresql.Driver`: kiểm tra dependency runtime.
- Không có driver phù hợp: kiểm tra driver và JDBC URL.
- Connection refused hoặc timeout: kiểm tra địa chỉ, cổng, mạng và dịch vụ.
- Xác thực thất bại: kiểm tra cơ chế xác thực và tài khoản được cấp.

Không ghi mật khẩu vào log khi chẩn đoán. Nếu phải chia sẻ lỗi, chỉ giữ phần thông tin cần thiết và che thông tin nhạy cảm.

### 12.6. Bảng không tồn tại hoặc kết quả không như dữ liệu mẫu

Kiểm tra ứng dụng có kết nối cùng database/schema mà bạn đã chạy script hay không. Với PostgreSQL, các truy vấn chẩn đoán có thể gồm:

```sql
SELECT current_database(), current_schema();
```

Ngoài ra, kiểm tra dữ liệu đã commit, quyền của tài khoản, tên bảng/cột và điều kiện lọc. Không tìm thấy dữ liệu không mặc định là lỗi ánh xạ.

### 12.7. Có dòng nhưng property sai hoặc null

Đối chiếu từng cặp cột/property trong result map. Kiểm tra getter/setter, kiểu Java và dữ liệu thực tế.

Ví dụ nếu đổi cột SELECT thành một alias khác, result map cũng phải tham chiếu đúng nhãn cột trả về. Việc bảng có cột `full_name` không giúp ánh xạ đúng nếu câu SQL thực tế chỉ trả nó với một nhãn khác.

## 13. Quan sát SQL của truy vấn đầu tiên

Trong môi trường học, dùng cơ chế logging đã chọn của dự án để nhìn thấy SQL và thông tin tham số cần thiết. Có thể thử thay mã tìm kiếm từ `1001` sang `1002` và nhận diện giá trị bind đã thay đổi.

Cần phân biệt ba thông tin:

1. SQL có placeholder do MyBatis/driver thực thi.
2. Giá trị tham số được bind cho lần gọi.
3. Kết quả Java sau ánh xạ.

Một dòng log ghép SQL và giá trị để dễ đọc không có nghĩa MyBatis thực hiện bằng phép nối chuỗi đó. Không lấy chuỗi log đã dựng lại làm bằng chứng duy nhất về cách bind.

Nếu gọi lặp cùng truy vấn trong cùng phiên, local cache có thể khiến lần gọi sau không tạo SQL mới. Khi muốn kiểm tra việc thực sự đọc lại từ cơ sở dữ liệu, kiểm soát phạm vi phiên/cache và nêu rõ cách thử.

Trong môi trường thật, chọn mức log và dữ liệu ghi phù hợp; ví dụ đầu tiên chỉ cần dữ liệu thử để xác minh đường đi.

## 14. Quy trình kiểm tra sau khi thiết lập

| Kiểm tra | Bằng chứng mong đợi |
| --- | --- |
| Dependency | MyBatis core và driver có ở runtime classpath |
| Resource | Đọc được cấu hình và đúng Mapper XML |
| Mapper registry | `hasMapper(CustomerMapper.class)` trả `true` |
| Statement registry | `hasStatement` với tên đầy đủ trả `true` |
| Kết nối | Tới đúng database/schema và có quyền SELECT |
| Bind | Mã truyền vào tương ứng `#{id}` |
| Ánh xạ | `full_name` trở thành `name`, email nullable đúng |
| Không có dữ liệu | Caller xử lý `null` rõ ràng |
| Tài nguyên | Phiên đóng khi thành công và khi có ngoại lệ |

Hai kiểm tra registry chỉ chứng minh cấu hình có thành phần cần thiết; chúng chưa thực thi SQL. Truy vấn thật và đối chiếu giá trị mới kiểm chứng tiếp được kết nối, cú pháp và ánh xạ cho trường hợp đang thử.

## 15. Bài thực hành mở rộng có kiểm soát

### Bài 1: thay đổi đầu vào

Chạy ba trường hợp `1001`, `1002`, `9999`. Ghi lại đầu vào, số dòng dự kiến và kết quả Java. Giải thích khác biệt giữa email `NULL` trong một Customer có thật với toàn bộ kết quả Customer bằng `null`.

### Bài 2: kiểm tra lỗi liên kết tên

Trong dự án thử, đổi tạm statement id thành một tên khác nhưng không đổi tên phương thức. Quan sát lỗi khi gọi Mapper, sau đó khôi phục.

Mục tiêu là nhận biết namespace và statement id là một hợp đồng liên kết, không chỉ là tên mô tả tự do.

### Bài 3: chuyển cách đăng ký

Chuyển từ đăng ký resource sang đăng ký class. Nếu vẫn dùng XML tự tìm theo interface, chuyển resource về đường quy ước `example/mybatis/CustomerMapper.xml` trong dự án thử.

Xác minh lại cả Mapper registry, statement registry và kết quả truy vấn. Không chỉ kiểm tra ứng dụng dựng được factory.

### Bài 4: thêm truy vấn danh sách

Thêm một phương thức có tên riêng trả `List<Customer>` và một statement liệt kê dữ liệu theo thứ tự ổn định. Dùng lại `customerMap`.

Đối chiếu hợp đồng danh sách với hợp đồng một đối tượng của `findById`: một kết quả rỗng của truy vấn danh sách thông thường là danh sách rỗng, còn phương thức trả một đối tượng có thể trả `null`.

Các bài thực hành cần chạy trên dữ liệu thử độc lập, thiết lập lại được. Chưa cần thêm cache cấp hai, batch hoặc plugin để hoàn thành bài này.

## 16. Câu hỏi tự kiểm tra

1. Tại sao một Mapper interface chưa có SQL tương ứng vẫn có thể được đăng ký?
2. Đường dẫn `mapper/CustomerMapper.xml` khác namespace ở điểm nào?
3. Tên đầy đủ của statement `findById` trong ví dụ là gì?
4. Vai trò của `@Param("id")` và `#{id}` liên hệ thế nào?
5. Vì sao không cần tự viết implementation của CustomerMapper?
6. Khi nào đăng ký theo class tự tìm được XML và khi nào không?
7. Kết quả Customer bằng `null` khác email của Customer bằng `null` thế nào?
8. Vì sao chỉ đọc dữ liệu vẫn phải đóng SqlSession?
9. Vì sao không gọi `commit()` trong ví dụ SELECT không đồng nghĩa thao tác ghi tự lưu khi đóng phiên?
10. Khi chuyển sang Spring Boot, trách nhiệm đăng ký và quản lý phiên thay đổi ra sao?

Bạn đã hoàn thành truy vấn đầu tiên khi có thể đi từ cấu hình đăng ký đến statement cụ thể, chỉ ra tham số được bind và đối chiếu từng giá trị của đối tượng Java với dòng dữ liệu. Từ đây, có thể mở rộng dần sang CRUD, truy vấn động, ánh xạ quan hệ và giao dịch trên cùng một nền tảng đã được kiểm chứng.