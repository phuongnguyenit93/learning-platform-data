# Khai báo properties và thứ tự ưu tiên giá trị cấu hình

## Mục tiêu bài học

Cùng một khóa cấu hình MyBatis có thể xuất hiện trong phần tử `<properties>`, một file bên ngoài và đối tượng `Properties` do mã Java truyền vào. Nếu không nắm thứ tự ưu tiên, ứng dụng có thể kết nối đúng cú pháp nhưng sai máy chủ, sai tài khoản hoặc dùng một giá trị khác với dự kiến.

Bài thuộc chương **Cấu hình** của module **MYBATIS**, tập trung vào cơ chế properties trong MyBatis core. Đây là nền tảng để cấu hình Mapper, `SqlSession`, ánh xạ kết quả, `TypeHandler`, giao dịch, cache, batch và nguồn dữ liệu; đồng thời giúp phân biệt cấu hình MyBatis với cấu hình do Spring Boot quản lý khi tích hợp sau này.

Sau bài học, bạn có thể:

- Khai báo properties trực tiếp, từ resource trên classpath hoặc từ URL.
- Xác định giá trị cuối cùng khi một khóa có nhiều nguồn.
- Truyền properties từ Java và nối rõ ràng với cấu hình môi trường triển khai.
- Sử dụng placeholder, giá trị mặc định và dấu phân cách mặc định đúng phạm vi.
- Phân biệt `${...}` trong cấu hình với `#{...}` và `${...}` trong SQL Mapper.
- Chẩn đoán lỗi thiếu khóa, sai đường dẫn và ghi đè ngoài ý muốn.

## 1. Properties là các biến dùng khi đọc cấu hình

Ví dụ:

```xml
<dataSource type="POOLED">
    <property name="driver" value="${db.driver}"/>
    <property name="url" value="${db.url}"/>
    <property name="username" value="${db.username}"/>
    <property name="password" value="${db.password}"/>
</dataSource>
```

Các chuỗi `${db.driver}`, `${db.url}`, `${db.username}`, `${db.password}` được thay bằng giá trị từ tập biến cấu hình mà MyBatis đang sử dụng khi đọc tài liệu.

Ví dụ, nếu `db.url` bằng:

```text
jdbc:postgresql://localhost:5432/mybatis_lab
```

thì thuộc tính `url` của nguồn dữ liệu nhận chuỗi đó. Dấu chấm trong tên khóa chỉ là một phần tên; nó không có nghĩa MyBatis tự truy cập một đối tượng Java tên `db`.

Properties không phải tham số JDBC. Việc thay `${db.url}` không tạo một vị trí `?` trong câu SQL và không tham gia vào thao tác bind `PreparedStatement`.

### Tập properties và các nơi sử dụng nó

```mermaid
flowchart TD
    A[Property con trong XML] --> M[Hợp nhất properties]
    B[File resource hoặc URL] --> M
    C[Properties truyền từ Java] --> M
    M --> V[Tập biến cấu hình có hiệu lực]
    V --> E[Environment và DataSource]
    V --> S[Settings và các thuộc tính hỗ trợ placeholder]
    V --> R[Cấu hình Mapper khi được đọc]
```

Việc hợp nhất diễn ra trong quá trình xây dựng cấu hình. Tập biến có hiệu lực và các giá trị đã được chuyển vào đối tượng cấu hình không phải một cơ chế tự cập nhật cho mỗi request.

## 2. Ba nguồn properties và thứ tự ưu tiên

Trong cơ chế `<properties>` của MyBatis core, thứ tự hợp nhất từ thấp đến cao là:

1. Các phần tử `<property>` viết trực tiếp bên trong `<properties>`.
2. Giá trị đọc từ file được chỉ định bởi `resource` hoặc `url`.
3. Giá trị trong `Properties` truyền vào phương thức build của `SqlSessionFactoryBuilder`.

| Nguồn | Mức ưu tiên | Khi trùng tên khóa |
|---|---|---|
| Property con trong XML | Thấp nhất | Có thể bị file ngoài hoặc mã Java ghi đè |
| File ngoài qua `resource` hoặc `url` | Trung gian | Ghi đè property con; có thể bị mã Java ghi đè |
| `Properties` truyền lúc build | Cao nhất trong ba nguồn này | Ghi đè hai nguồn còn lại |

Đây là thứ tự riêng của MyBatis core, không phải bảng ưu tiên của tất cả biến môi trường, system properties hoặc Spring Boot.

### Không phải ghi đè toàn bộ tập biến

Giả sử nguồn có ưu tiên cao chỉ chứa một khóa `db.username`. Khóa đó được ghi đè; những khóa khác như `db.driver` hay `db.url` vẫn có thể giữ giá trị từ nguồn thấp hơn.

```text
Nguồn thấp:  db.driver, db.url, db.username
Nguồn cao:   db.username
Kết quả:     vẫn có cả ba khóa, chỉ db.username đổi giá trị
```

Vì vậy, không nên nghĩ rằng truyền một `Properties` vào builder sẽ tự loại bỏ mọi cấu hình mặc định hoặc file ngoài.

## 3. Khai báo trực tiếp trong XML

```xml
<properties>
    <property name="db.driver" value="org.postgresql.Driver"/>
    <property name="db.url"
              value="jdbc:postgresql://localhost:5432/mybatis_lab"/>
    <property name="db.username" value="local_user"/>
</properties>
```

Cách này phù hợp với các giá trị mặc định không nhạy cảm hoặc một ví dụ thực hành. Không nên đóng gói mật khẩu thật trong file XML của ứng dụng.

Trong tài liệu cấu hình MyBatis, `<properties>` nằm trước các phần cấu hình tiếp theo như `<settings>`, `<typeAliases>`, `<environments>` và `<mappers>` theo thứ tự cấu trúc mà cấu hình yêu cầu.

Không thêm tùy ý nhiều khối `<properties>` rải rác như một cơ chế “ghi đè dần” trong cùng file. Sử dụng đúng cấu trúc của MyBatis và các nguồn hợp nhất được hỗ trợ.

### Một khóa chỉ nên có một vai trò rõ ràng

Các tên như `db.url`, `db.username`, `app.environment` giúp nhận biết phạm vi hơn các tên chung như `url`, `name`, `id`.

Tên có phạm vi cũng giảm nguy cơ trùng với biến trong SQL Mapper, vì các property cấu hình có thể được dùng khi đọc tài liệu Mapper. Tuy nhiên, việc đặt tên không thay thế kiểm tra quyền truy cập hoặc xác thực giá trị.

## 4. Đọc properties từ một resource trên classpath

```xml
<properties resource="config/database.properties">
    <property name="db.driver" value="org.postgresql.Driver"/>
    <property name="db.username" value="xml_user"/>
</properties>
```

Giả sử resource `config/database.properties` có nội dung:

```properties
db.url=jdbc:postgresql://localhost:5432/mybatis_lab
db.username=file_user
```

Sau khi đọc XML và file ngoài:

| Khóa | Giá trị có hiệu lực | Giải thích |
|---|---|---|
| `db.driver` | `org.postgresql.Driver` | Chỉ có ở property con |
| `db.url` | URL trong file | Được bổ sung từ file ngoài |
| `db.username` | `file_user` | File ngoài ghi đè `xml_user` |

Tên `resource` được tìm trên classpath qua cơ chế nạp resource của MyBatis. Trong dự án Maven thông thường, vị trí mã nguồn có thể là:

```text
src/main/resources/config/database.properties
```

Còn tên dùng trong XML vẫn là:

```text
config/database.properties
```

Không gắn cứng đường dẫn `src/main/resources` vào tên resource khi chạy artifact đã đóng gói. Thư mục mã nguồn và classpath runtime là hai khái niệm khác nhau.

Nếu resource được khai báo không tồn tại hoặc không đọc được, không nên kỳ vọng MyBatis tự bỏ qua nó rồi dùng property con. Lỗi nạp nguồn cấu hình cần được phát hiện và xử lý.

## 5. Đọc từ URL

Có thể dùng thuộc tính `url` thay cho `resource`:

```xml
<properties url="file:/opt/myapp/config/database.properties">
    <property name="db.driver" value="org.postgresql.Driver"/>
</properties>
```

`url` phải là một URL hợp lệ, không phải mọi chuỗi đường dẫn hệ điều hành đều tự trở thành URL. Với đường dẫn có khoảng trắng hoặc ký tự đặc biệt, có thể tạo URL/URI từ API Java rồi truyền vào cấu hình thay vì tự nối chuỗi.

### Resource và URL là hai lựa chọn thay thế

Không khai báo cả hai như sau:

```xml
<!-- Cấu hình không hợp lệ -->
<properties resource="config/database.properties"
            url="file:/opt/myapp/config/database.properties"/>
```

MyBatis không diễn giải đây là danh sách hai file để nạp nối tiếp. Với một khối `<properties>`, chọn `resource` hoặc `url`.

Nếu ứng dụng cần hợp nhất nhiều file theo một chính sách riêng, có thể làm rõ thứ tự đó ở mã Java, tạo một `Properties` kết quả rồi truyền vào builder. Khi đó có hai cấp cần phân biệt: thứ tự hợp nhất do mã ứng dụng thực hiện và thứ tự MyBatis áp dụng tập kết quả đó với các nguồn XML.

## 6. Truyền Properties từ Java

Các overload thường dùng của builder cho phép truyền tập properties khi xây dựng factory:

```java
build(reader, properties);
build(reader, environmentId, properties);
```

Ví dụ:

```java
Properties runtimeProperties = new Properties();
runtimeProperties.setProperty("db.username", "runtime_user");
runtimeProperties.setProperty("db.password", requiredEnv("DB_PASSWORD"));

try (Reader reader = Resources.getResourceAsReader("mybatis-config.xml")) {
    SqlSessionFactory factory = new SqlSessionFactoryBuilder()
        .build(reader, "local", runtimeProperties);
}
```

`requiredEnv` là hàm do ứng dụng cung cấp, sẽ được định nghĩa trong ví dụ đầy đủ ở mục 7. MyBatis không tự gọi hàm này hoặc tự chuyển mọi biến hệ điều hành thành property.

### Kết quả khi cả ba nguồn trùng khóa

Tiếp tục ví dụ:

```text
XML:             db.username = xml_user
File ngoài:      db.username = file_user
Java Properties: db.username = runtime_user
```

Giá trị cuối cùng là `runtime_user`.

Nếu Java chỉ truyền `db.password`, `db.username` vẫn là `file_user`. Mức ưu tiên cao chỉ có tác dụng với khóa thực sự có mặt trong tập truyền vào.

### Chuỗi rỗng vẫn là một giá trị

```java
runtimeProperties.setProperty("db.username", "");
```

Khóa này vẫn có mặt và có thể ghi đè giá trị `file_user` bằng chuỗi rỗng. Nó không có nghĩa “bỏ qua khóa này và lấy mặc định”.

Nếu muốn giữ giá trị từ nguồn thấp hơn, không đưa khóa đó vào tập override. Nếu khóa bắt buộc không được rỗng, kiểm tra trước khi build thay vì chờ lỗi xác thực ở bước kết nối.

`Properties.setProperty` nhận chuỗi; không truyền `null` để biểu thị thiếu giá trị. Hãy quyết định bỏ khóa hoặc báo lỗi theo hợp đồng cấu hình của ứng dụng.

## 7. Ví dụ xuyên suốt với đủ ba nguồn

Ví dụ chọn PostgreSQL và MyBatis thuần. Giả sử MyBatis core cùng driver tương thích đã có trên classpath. Mục tiêu là quan sát hợp nhất cấu hình và chạy một truy vấn kiểm tra, không phải tạo schema nghiệp vụ.

### 7.1. File config/database.properties

```properties
db.url=jdbc:postgresql://localhost:5432/mybatis_lab
db.username=file_user
```

### 7.2. File mybatis-config.xml

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE configuration
  PUBLIC "-//mybatis.org//DTD Config 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-config.dtd">
<configuration>
    <properties resource="config/database.properties">
        <property name="db.driver" value="org.postgresql.Driver"/>
        <property name="db.username" value="xml_user"/>
    </properties>

    <environments default="local">
        <environment id="local">
            <transactionManager type="JDBC"/>
            <dataSource type="POOLED">
                <property name="driver" value="${db.driver}"/>
                <property name="url" value="${db.url}"/>
                <property name="username" value="${db.username}"/>
                <property name="password" value="${db.password}"/>
            </dataSource>
        </environment>
    </environments>

    <mappers>
        <mapper class="example.ProbeMapper"/>
    </mappers>
</configuration>
```

### 7.3. Mapper kiểm tra

```java
package example;

import org.apache.ibatis.annotations.Select;

public interface ProbeMapper {
    @Select("SELECT 1")
    Integer ping();
}
```

### 7.4. Chương trình khởi tạo

```java
package example;

import java.io.Reader;
import java.util.Objects;
import java.util.Properties;

import org.apache.ibatis.datasource.pooled.PooledDataSource;
import org.apache.ibatis.io.Resources;
import org.apache.ibatis.session.SqlSession;
import org.apache.ibatis.session.SqlSessionFactory;
import org.apache.ibatis.session.SqlSessionFactoryBuilder;

public class PropertiesDemo {
    private static String requiredEnv(String name) {
        String value = System.getenv(name);
        if (value == null || value.trim().isEmpty()) {
            throw new IllegalStateException("Thiếu biến môi trường: " + name);
        }
        return value;
    }

    public static void main(String[] args) throws Exception {
        Properties overrides = new Properties();
        overrides.setProperty("db.username", requiredEnv("DB_USERNAME"));
        overrides.setProperty("db.password", requiredEnv("DB_PASSWORD"));

        String externalUrl = System.getenv("DB_URL");
        if (externalUrl != null && !externalUrl.trim().isEmpty()) {
            overrides.setProperty("db.url", externalUrl);
        }

        SqlSessionFactory factory;
        try (Reader reader = Resources.getResourceAsReader("mybatis-config.xml")) {
            factory = new SqlSessionFactoryBuilder()
                .build(reader, "local", overrides);
        }

        PooledDataSource pool = (PooledDataSource) factory.getConfiguration()
            .getEnvironment()
            .getDataSource();

        try {
            Properties effective = factory.getConfiguration().getVariables();
            System.out.println("Configured driver: "
                + effective.getProperty("db.driver"));
            System.out.println("Username came from runtime overrides: "
                + Objects.equals(
                    effective.getProperty("db.username"),
                    overrides.getProperty("db.username")
                ));

            try (SqlSession session = factory.openSession()) {
                Integer result = session.getMapper(ProbeMapper.class).ping();
                if (!Objects.equals(result, 1)) {
                    throw new IllegalStateException("Truy vấn kiểm tra thất bại");
                }
                System.out.println("Connection check: PASS");
            }
        } finally {
            pool.forceCloseAll();
        }
    }
}
```

Phép ép kiểu sang `PooledDataSource` hợp lệ vì XML đã chọn `POOLED` của MyBatis. Với HikariCP hoặc nguồn dữ liệu do hạ tầng cung cấp, cách đóng khác và phải tuân theo quyền sở hữu tài nguyên.

Chương trình không in mật khẩu và không in nguyên tập biến cấu hình. `getVariables()` hữu ích để kiểm tra hợp nhất, nhưng tập biến có thể chứa bí mật.

### 7.5. Bảng dự đoán kết quả

Giả sử `DB_USERNAME=runtime_user`, `DB_PASSWORD` đã được cấp và không có `DB_URL`:

| Khóa | Nguồn thắng | Giá trị cuối cùng |
|---|---|---|
| `db.driver` | Property con | `org.postgresql.Driver` |
| `db.url` | File ngoài | URL PostgreSQL trong file |
| `db.username` | Java Properties | `runtime_user` |
| `db.password` | Java Properties | Giá trị từ biến môi trường, không ghi ra log |

Nếu cấp thêm `DB_URL`, chương trình đưa nó vào `overrides`, nên URL đó thắng URL của file ngoài. Chính mã Java tạo ra hành vi này; bản thân tên biến `DB_URL` không phải một quy tắc ánh xạ tự động của MyBatis core.

Truy vấn `SELECT 1` xác nhận đường kết nối cơ bản cho PostgreSQL. Nó chưa chứng minh SQL nghiệp vụ, ánh xạ phức tạp hoặc giao dịch ghi hoạt động đúng.

## 8. Giá trị mặc định trong placeholder

MyBatis hỗ trợ cú pháp giá trị mặc định của property khi bật tính năng tương ứng:

```xml
<properties>
    <property name="org.apache.ibatis.parsing.PropertyParser.enable-default-value"
              value="true"/>
</properties>
```

Sau đó có thể dùng:

```xml
<property name="username" value="${db.username:local_user}"/>
```

Nếu không tìm thấy khóa `db.username`, giá trị mặc định là `local_user`. Tính năng mặc định này không nên được giả định là luôn bật.

### 8.1. Mặc định không thay thế một giá trị rỗng

Nếu khóa `db.username` có mặt với giá trị `""`, giá trị đó vẫn được sử dụng. Cú pháp mặc định không phải hàm “chọn chuỗi đầu tiên không rỗng”.

| Trạng thái khóa | Kết quả khi bật mặc định |
|---|---|
| Không có `db.username` | Dùng `local_user` |
| Có giá trị `runtime_user` | Dùng `runtime_user` |
| Có giá trị chuỗi rỗng | Dùng chuỗi rỗng |

Với khóa bắt buộc như endpoint production hoặc mật khẩu, việc báo thiếu cấu hình thường rõ ràng hơn một mặc định có thể khiến ứng dụng kết nối ngoài ý muốn.

### 8.2. Thay dấu phân cách mặc định

Dấu `:` có thể xung đột với tên property chứa dấu hai chấm hoặc biểu thức được đặt trong `${...}`, chẳng hạn biểu thức ba ngôi trong SQL động.

Có thể chọn dấu phân cách khác:

```xml
<properties>
    <property name="org.apache.ibatis.parsing.PropertyParser.enable-default-value"
              value="true"/>
    <property name="org.apache.ibatis.parsing.PropertyParser.default-value-separator"
              value="?:"/>
</properties>
```

Khi đó cách viết giá trị mặc định tương ứng là:

```xml
<property name="username" value="${db.username?:local_user}"/>
```

Đừng đổi dấu phân cách ở cấu hình nhưng vẫn để các placeholder dùng cú pháp cũ. Cần kiểm tra tất cả nơi sử dụng có liên quan.

Các khóa điều khiển `PropertyParser` cũng là properties. Nguồn có ưu tiên cao hơn có thể thay đổi chúng, nên khi hành vi placeholder khác dự kiến cần kiểm tra cả tập biến hiệu lực.

## 9. Những việc PropertyParser không làm thay cho ứng dụng

### 9.1. Không tự nhập mọi biến hệ điều hành

Trong MyBatis thuần:

```text
DB_USERNAME có trong hệ điều hành
```

không tự đồng nghĩa:

```text
db.username có trong tập biến MyBatis
```

Ứng dụng cần đọc `System.getenv(...)`, tạo khóa thích hợp và truyền `Properties`, như ví dụ mục 7.

Tương tự, system property Java được đọc qua `System.getProperty(...)` không mặc nhiên có thứ tự ưu tiên cao hơn file XML nếu ứng dụng không đưa nó vào tập mà MyBatis sử dụng.

Nếu chủ động truyền `System.getProperties()` vào builder, các khóa có mặt trong tập đó được áp dụng như nguồn Java Properties. Cần cân nhắc phạm vi khóa thay vì đưa vào quá nhiều cấu hình không liên quan.

### 9.2. Không phải một bộ suy diễn cấu hình đệ quy tổng quát

Không thiết kế cấu hình dựa trên giả định MyBatis sẽ giải nhiều tầng placeholder theo mọi thứ tự mong muốn:

```properties
base.host=localhost
db.url=jdbc:postgresql://${base.host}:5432/mybatis_lab
```

Thay thế placeholder không đồng nghĩa có một cơ chế nội suy đệ quy không giới hạn cho mọi giá trị nằm trong file properties. Nếu cần kết hợp nhiều trường để tạo URL, hãy tạo giá trị hoàn chỉnh bằng một bước cấu hình rõ ràng rồi truyền vào.

Cũng không nên đặt nhiều property con phụ thuộc vào thứ tự xuất hiện của nhau và kỳ vọng chúng hoạt động như các phép gán biến trong một chương trình.

### 9.3. Không tự chuyển thành mọi kiểu cấu hình

Properties biểu diễn giá trị chuỗi. Khi một giá trị được dùng cho setting số, boolean hoặc thuộc tính của nguồn dữ liệu, thành phần đọc cấu hình sẽ diễn giải nó theo quy tắc tương ứng.

Một chuỗi có mặt nhưng sai định dạng vẫn có thể gây lỗi khi tạo cấu hình. Kiểm tra “khóa đã tồn tại” chưa đủ để xác nhận giá trị hợp lệ.

## 10. Phân biệt placeholder cấu hình và tham số SQL

| Cú pháp và vị trí | Thời điểm/ý nghĩa chính | Có tạo bind JDBC không? |
|---|---|---|
| `${db.url}` trong cấu hình nguồn dữ liệu | Thay property khi đọc cấu hình | Không |
| `#{customerId}` trong SQL Mapper | Tạo ánh xạ giá trị cho câu lệnh JDBC | Có, trong cách dùng PreparedStatement thông thường |
| `${sortColumn}` còn lại trong SQL động | Chèn văn bản từ ngữ cảnh SQL động | Không |

Ví dụ bind đúng giá trị:

```xml
<select id="findById" resultType="example.Customer">
    SELECT id, email
    FROM customers
    WHERE id = #{customerId}
</select>
```

`customerId` là tham số của lần gọi Mapper, không nên đưa vào properties toàn cục chỉ để thay đổi theo từng người dùng.

### 10.1. Tránh trùng tên với biến SQL động

Một `${...}` trong Mapper có thể được xử lý ở giai đoạn đọc tài liệu nếu nó khớp một property cấu hình. Những biểu thức còn lại có thể được cơ chế SQL động xử lý về sau.

Nếu đặt một property toàn cục tên `sortColumn` và đồng thời dùng `${sortColumn}` với ý định lấy từ tham số mỗi lần gọi, bạn có thể nhận hành vi khác dự kiến do tên đó đã được giải quyết ở giai đoạn cấu hình.

Nên đặt tên property cấu hình có phạm vi rõ và tránh dùng cùng tên cho dữ liệu request. Với lựa chọn cột sắp xếp, ưu tiên `choose` hoặc ánh xạ sang danh sách định sẵn thay vì chèn trực tiếp đầu vào không tin cậy.

### 10.2. Properties không làm cho SQL chèn văn bản trở nên an toàn

Nếu property cấu hình được dùng làm tên schema hoặc một đoạn SQL, giá trị đó vẫn trở thành văn bản SQL. Chỉ nhận các giá trị được kiểm soát và phù hợp ngữ pháp; không chuyển đầu vào request thành property toàn cục rồi dùng `${...}`.

Trong các vị trí là dữ liệu, sử dụng `#{...}`. Đối với định danh như tên cột, tên bảng hoặc schema, cần thiết kế tập lựa chọn và kiểm soát giá trị, vì bind JDBC không thay thế được định danh SQL.

## 11. Thời điểm thay đổi cấu hình có hiệu lực

Một thay đổi ở file properties trên đĩa không tự cập nhật nguồn dữ liệu đã được tạo. Tương tự, sửa đối tượng `Properties` ban đầu sau khi factory đã build không phải cơ chế reload có bảo đảm.

Các bước cần phân biệt:

```text
Hợp nhất property
    → thay placeholder khi đọc cấu hình
    → tạo DataSource, settings, Mapper và các đối tượng liên quan
    → sử dụng cấu hình đã xây dựng
```

Ngay cả khi thay tập variables trong `Configuration`, các giá trị đã chuyển vào DataSource hoặc các chuỗi đã được xử lý không tự quay lại trạng thái placeholder để được dựng lại.

Không thay properties dùng chung theo từng request để định tuyến tenant hoặc đổi tài khoản. Trong ứng dụng nhiều luồng, điều này còn tạo rủi ro các công việc quan sát cấu hình khác nhau. Cần một thiết kế định tuyến nguồn dữ liệu hoặc một vòng đời cấu hình riêng phù hợp với yêu cầu.

Nếu cần nạp lại cấu hình, phải thiết kế việc tạo mới tài nguyên, chuyển công việc và đóng tài nguyên cũ một cách có kiểm soát. Việc đó vượt ra ngoài thao tác sửa một khóa properties.

## 12. Encoding và cách nạp file properties

Cần phân biệt encoding của XML với encoding của file `.properties`.

- XML có khai báo encoding riêng, ví dụ `encoding="UTF-8"`.
- Cách đọc `.properties` phụ thuộc API nạp. Đường nạp resource properties của MyBatis dùng cơ chế Java Properties; không nên suy rằng nó luôn đọc UTF-8 chỉ vì file XML là UTF-8.
- Với cách nạp `Properties.load(InputStream)`, quy tắc truyền thống là ISO-8859-1 và Unicode escape cho các ký tự ngoài phạm vi phù hợp.

Ví dụ escape trong file properties:

```properties
app.label=C\u1ea5u h\u00ecnh MyBatis
```

Nếu muốn quy định UTF-8 rõ ràng cho file do ứng dụng tự đọc, có thể nạp bằng `Reader` có charset rồi truyền tập kết quả vào builder:

```java
import java.io.Reader;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Properties;

Properties properties = new Properties();
try (Reader reader = Files.newBufferedReader(
        Path.of("config", "database.properties"),
        StandardCharsets.UTF_8)) {
    properties.load(reader);
}
```

Đoạn này dùng `Path.of`, cần mức Java hỗ trợ API đó. Nó đọc đường dẫn hệ thống file theo mã ứng dụng, khác với `resource` trên classpath.

Nếu vẫn đồng thời khai báo một file ngoài trong `<properties>`, tập do Java nạp và truyền vào builder có ưu tiên cao hơn cho các khóa trùng nhau. Hãy chọn cách nạp có chủ đích, tránh đọc cùng một file theo hai đường chỉ để tạo thêm một lớp ghi đè khó hiểu.

Ngoài encoding, chú ý escape của định dạng properties đối với dấu gạch chéo ngược và ký tự đặc biệt. Một đường dẫn Windows không nên được sao chép tùy ý vào file properties mà không xét quy tắc escape của định dạng đó.

## 13. Khi tích hợp Spring Boot

Spring Boot có hệ thống cấu hình riêng, có thể tổng hợp từ các file cấu hình, biến môi trường, tham số khởi chạy và nhiều nguồn khác theo cơ chế của Spring.

Thứ tự ở mục 2 chỉ mô tả MyBatis core. Nó không có nghĩa property con trong MyBatis XML luôn đứng thấp hơn mọi biến môi trường hệ điều hành trong bất kỳ ứng dụng Boot nào.

Cần xác định đường dữ liệu thực tế:

```text
Nguồn cấu hình của Spring
    → cơ chế binding / cấu hình tích hợp
    → DataSource hoặc configuration properties được truyền cho MyBatis
    → cơ chế MyBatis áp dụng phần đầu vào mà nó nhận
```

Trong tích hợp Boot thông thường, `spring.datasource.*` được dùng để cấu hình nguồn dữ liệu theo cơ chế Boot. Properties của MyBatis phục vụ cấu hình MyBatis và các placeholder được tích hợp cung cấp. Hai không gian cấu hình này không tự đồng nhất chỉ vì cùng chứa tên `username` hoặc `url`.

Không tạo thêm một environment/DataSource độc lập trong MyBatis XML chỉ để cố override một DataSource đang được Spring quản lý mà chưa hiểu vòng đời và giao dịch. Hãy chọn cơ chế sở hữu nguồn dữ liệu rõ ràng.

Khi giá trị sai trong ứng dụng Boot, cần kiểm tra cả binding phía Spring và giá trị mà đối tượng MyBatis hoặc DataSource thực sự nhận, thay vì áp một bảng ưu tiên duy nhất cho toàn bộ hệ thống.

## 14. Chẩn đoán các tình huống thường gặp

| Hiện tượng | Nguyên nhân cần kiểm tra | Cách xác minh |
|---|---|---|
| Tài khoản khác với giá trị XML | File ngoài hoặc Java Properties ghi đè | Lập bảng nguồn cho đúng khóa |
| URL còn `${db.url}` hoặc ứng dụng báo URL không hợp lệ | Thiếu khóa hoặc không nạp đúng nguồn | Kiểm tra tên khóa và tập biến hiệu lực |
| Biến môi trường có nhưng MyBatis vẫn thiếu khóa | Chưa có bước ánh xạ sang Properties | Kiểm tra mã đọc `System.getenv` và khóa truyền vào |
| Giá trị mặc định không được dùng | Chưa bật tính năng hoặc khóa có giá trị rỗng | Kiểm tra khóa điều khiển parser và trạng thái hiện diện |
| Lỗi khi khai báo cả resource và URL | Hai nguồn thay thế bị dùng đồng thời | Chọn một thuộc tính hoặc tự hợp nhất ở Java |
| File chạy trong IDE nhưng lỗi khi đóng gói | Nhầm classpath resource với đường dẫn mã nguồn | Kiểm tra artifact chứa tài nguyên đúng vị trí |
| Giá trị chữ bị lỗi encoding | Cách nạp properties không khớp encoding file | Quy định API và charset hoặc dùng escape |
| Sửa file nhưng ứng dụng không đổi kết nối | Tài nguyên đã được tạo từ cấu hình cũ | Kiểm tra cơ chế khởi tạo/reload thực tế |
| SQL dùng giá trị cố định ngoài dự kiến | Property toàn cục trùng tên placeholder trong Mapper | Kiểm tra tên property và thời điểm thay placeholder |

Nếu một placeholder chưa được giải quyết, không nên mặc định mọi trường hợp đều báo lỗi ngay ở cùng một chỗ. Giá trị chưa phù hợp có thể chỉ gây lỗi khi chuyển kiểu, tạo nguồn dữ liệu hoặc mở connection. Kiểm tra đầu vào bắt buộc trước khi build giúp lỗi xuất hiện rõ hơn.

Khi chẩn đoán, có thể ghi nhận khóa nào có mặt và nguồn cung cấp nó. Với bí mật, chỉ ghi trạng thái “đã cấp/chưa cấp” hoặc nhãn nguồn, không in giá trị.

## 15. Tự kiểm tra

### Tình huống 1: trùng khóa ở ba nguồn

```text
Property con:   app.mode = local
File ngoài:     app.mode = test
Java Properties: app.mode = staging
```

Giá trị cuối cùng là gì?

**Gợi ý:** `staging`, vì tập truyền từ Java có ưu tiên cao nhất trong ba nguồn MyBatis đang xét.

### Tình huống 2: chỉ override một khóa

Java chỉ truyền `db.password`. File ngoài có `db.url` và `db.username`. Hai khóa trong file có bị mất không?

**Gợi ý:** Không. Hợp nhất theo khóa; các khóa không bị nguồn cao hơn ghi đè vẫn được giữ.

### Tình huống 3: chuỗi rỗng và giá trị mặc định

Đã bật default value, placeholder là `${db.username:local_user}`, Java truyền `db.username=""`. Kết quả có phải `local_user` không?

**Gợi ý:** Không. Khóa có mặt với chuỗi rỗng; mặc định giải quyết trường hợp thiếu khóa, không tự thay chuỗi rỗng.

### Tình huống 4: biến hệ điều hành

Có `DB_URL` nhưng XML dùng `${db.url}`. MyBatis thuần có tự tìm đúng giá trị không?

**Gợi ý:** Không nên giả định vậy. Ứng dụng cần ánh xạ biến môi trường sang property hoặc sử dụng một lớp tích hợp thực hiện rõ việc đó.

### Tình huống 5: dữ liệu từng request

Có nên đặt `customerId` vào properties toàn cục rồi sửa nó trước mỗi lời gọi Mapper không?

**Gợi ý:** Không. Dữ liệu từng lần gọi thuộc tham số Mapper và thường được bind bằng `#{customerId}`. Properties toàn cục thuộc quá trình cấu hình, không phải kênh truyền dữ liệu request.

Khi đọc cấu hình MyBatis, hãy truy một khóa theo ba câu hỏi: nó đến từ nguồn nào, nguồn nào có quyền ghi đè nó và giá trị được sử dụng ở thời điểm nào. Cách truy đó giúp giải thích được cấu hình hiệu lực mà không phải thay đổi ngẫu nhiên XML, biến môi trường hoặc dependency.