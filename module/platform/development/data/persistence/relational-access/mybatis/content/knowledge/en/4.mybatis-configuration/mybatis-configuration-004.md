# Cấu hình environments và lựa chọn môi trường

## 1. Mục tiêu và phạm vi

Trong chương **Cấu hình** của module **MYBATIS**, `environments` xác định ngữ cảnh kết nối và quản lý giao dịch mà một `SqlSessionFactory` sử dụng. Nhờ đó, cùng một tập Mapper có thể được dùng với các nguồn dữ liệu khác nhau khi khởi tạo ứng dụng, miễn là schema và SQL tương thích.

MyBatis giúp chủ động viết SQL và ánh xạ tham số, kết quả về đối tượng Java. Tuy nhiên, SQL đúng vẫn có thể chạy nhầm database nếu chọn sai environment. Vì vậy, cần hiểu việc chọn môi trường trước khi đi sâu vào SqlSession, resultMap, SQL động, TypeHandler, cache, batch và kiểm thử truy vấn.

Sau bài học, bạn có thể:

- Đọc cấu trúc `environments`, `environment`, `transactionManager` và `dataSource`.
- Phân biệt environment mặc định với environment được chọn tường minh khi xây dựng factory.
- Giải thích vì sao một factory chỉ có một environment đang được cấu hình để sử dụng.
- Tổ chức properties và kiểm tra cấu hình đã chọn.
- Tránh nhầm environment ID với tên database, database vendor hoặc Spring profile.
- Áp dụng đúng ranh giới giữa MyBatis thuần và MyBatis-Spring/Spring Boot.

Các ví dụ XML và Java trong bài mô tả cách cấu hình MyBatis 3. Chúng cần các phụ thuộc, JDBC driver và tài nguyên tương ứng trước khi thực thi.

## 2. Environment là một bộ cấu hình, không phải câu SQL

Một environment gồm các phần cốt lõi:

```text
Environment
    ├── id
    ├── TransactionFactory
    └── DataSource
```

| Thành phần | Vai trò |
| --- | --- |
| `id` | Định danh environment để lựa chọn khi xây dựng cấu hình |
| `transactionManager` | Chọn cơ chế tạo và phối hợp transaction trong MyBatis thuần |
| `dataSource` | Cung cấp kết nối JDBC tới database đích |

Ví dụ:

```xml
<environments default="dev">
    <environment id="dev">
        <transactionManager type="JDBC" />
        <dataSource type="UNPOOLED">
            <property name="driver" value="org.h2.Driver" />
            <property name="url"
                      value="jdbc:h2:mem:mybatis_dev;DB_CLOSE_DELAY=-1" />
            <property name="username" value="sa" />
            <property name="password" value="" />
        </dataSource>
    </environment>
</environments>
```

Đoạn XML khai báo một database H2 trong bộ nhớ cho ví dụ cục bộ. Nó không tạo bảng, không nạp dữ liệu mẫu và không đăng ký Mapper. Những việc đó cần các bước hoặc cấu hình riêng.

`id="dev"` là tên do người cấu hình lựa chọn. MyBatis không tự gán ý nghĩa “được phép xóa dữ liệu” hay “chỉ có dữ liệu thử” cho cái tên đó.

## 3. Cấu trúc XML và thứ tự phần tử

Trong cấu hình XML MyBatis, các phần tử cấp cao phải tuân theo thứ tự cấu hình được hỗ trợ. Với các thành phần dùng trong bài, thứ tự là:

```text
properties
    -> environments
    -> mappers
```

Nếu bổ sung `settings`, `typeAliases`, `typeHandlers` hoặc các thành phần khác, chúng cũng phải được đặt ở vị trí tương ứng trong cấu trúc cấu hình, không chèn tùy ý sau `mappers`.

Một cấu hình đầy đủ tối thiểu cho hai environment:

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE configuration
  PUBLIC "-//mybatis.org//DTD Config 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-config.dtd">
<configuration>
    <properties resource="database.properties" />

    <environments default="dev">
        <environment id="dev">
            <transactionManager type="JDBC" />
            <dataSource type="UNPOOLED">
                <property name="driver" value="${dev.jdbc.driver}" />
                <property name="url" value="${dev.jdbc.url}" />
                <property name="username" value="${dev.jdbc.username}" />
                <property name="password" value="${dev.jdbc.password}" />
            </dataSource>
        </environment>

        <environment id="test">
            <transactionManager type="JDBC" />
            <dataSource type="UNPOOLED">
                <property name="driver" value="${test.jdbc.driver}" />
                <property name="url" value="${test.jdbc.url}" />
                <property name="username" value="${test.jdbc.username}" />
                <property name="password" value="${test.jdbc.password}" />
            </dataSource>
        </environment>
    </environments>

    <mappers>
        <mapper class="example.persistence.UserMapper" />
    </mappers>
</configuration>
```

Tài nguyên `database.properties` tương ứng:

```properties
dev.jdbc.driver=org.h2.Driver
dev.jdbc.url=jdbc:h2:mem:mybatis_dev;DB_CLOSE_DELAY=-1
dev.jdbc.username=sa
dev.jdbc.password=

test.jdbc.driver=org.h2.Driver
test.jdbc.url=jdbc:h2:mem:mybatis_test;DB_CLOSE_DELAY=-1
test.jdbc.username=sa
test.jdbc.password=
```

Các tên tài nguyên ở đây là ví dụ cho dự án áp dụng bài học. `mybatis-config.xml` và `database.properties` phải được đóng gói trên classpath, còn `example.persistence.UserMapper` phải là interface thực tế đã được đăng ký theo cách phù hợp.

Hai URL chỉ khác tên database trong bộ nhớ. Chính sự khác nhau đó giúp tách dữ liệu `dev` và `test` trong cùng ngữ cảnh chạy H2. Chỉ đổi environment ID mà giữ nguyên URL chưa tạo ra sự tách biệt dữ liệu.

## 4. Quy tắc lựa chọn environment

### 4.1. Không truyền ID: dùng default trong XML

```java
try (Reader reader = Resources.getResourceAsReader("mybatis-config.xml")) {
    SqlSessionFactory factory = new SqlSessionFactoryBuilder().build(reader);
}
```

Với XML ở trên, factory được xây dựng theo environment `dev` vì `<environments default="dev">`.

`default` là một cơ chế chọn cấu hình khi không chỉ định environment qua API. Nó không phải thứ tự ưu tiên kết nối hay một danh sách chuyển dự phòng nếu database bị lỗi.

Nếu kết nối `dev` thất bại, MyBatis không tự chuyển sang `test` chỉ vì XML cũng có environment đó.

### 4.2. Truyền ID: chọn environment cụ thể

```java
try (Reader reader = Resources.getResourceAsReader("mybatis-config.xml")) {
    SqlSessionFactory factory = new SqlSessionFactoryBuilder()
        .build(reader, "test");
}
```

Lúc này environment được yêu cầu là `test`, dù `default` trong XML vẫn là `dev`.

Các ID cần khớp chính xác. Không nên kỳ vọng tên `TEST`, `test ` hoặc `testing` tự động được chuẩn hóa thành `test`.

### 4.3. Các dạng build thường gặp

| Lời gọi với Reader | Environment được yêu cầu | Properties bổ sung |
| --- | --- | --- |
| `build(reader)` | Default trong XML | Không truyền qua API |
| `build(reader, "test")` | `test` | Không truyền qua API |
| `build(reader, properties)` | Default trong XML | Có |
| `build(reader, "test", properties)` | `test` | Có |

`properties` là một đối tượng `java.util.Properties`, không phải một environment khác. Các overload giúp lựa chọn hai khía cạnh riêng: environment nào được dùng và giá trị placeholder nào được cung cấp.

### 4.4. Không dựa vào việc build thành công để kết luận ID hợp lệ

Nếu ID được yêu cầu không khớp environment nào, không nên mặc định rằng mọi đường khởi tạo đều sẽ phát hiện ngay theo cùng một cách. Với cách phân tích cấu hình thông thường, có thể đi đến trạng thái `Configuration` không có environment được chọn và chỉ phát sinh lỗi ở bước sử dụng tiếp theo.

Ứng dụng nên kiểm tra sớm rằng environment thực tế tồn tại và khớp ID được yêu cầu, thay vì chờ đến câu SQL đầu tiên.

## 5. Ví dụ bootstrap có kiểm tra lựa chọn

Lớp sau chỉ chấp nhận hai environment đã được khai báo trong ví dụ và yêu cầu lựa chọn tường minh:

```java
package example.config;

import java.io.IOException;
import java.io.Reader;
import java.util.Arrays;
import java.util.HashSet;
import java.util.Properties;
import java.util.Set;

import org.apache.ibatis.io.Resources;
import org.apache.ibatis.mapping.Environment;
import org.apache.ibatis.session.SqlSessionFactory;
import org.apache.ibatis.session.SqlSessionFactoryBuilder;

public final class MyBatisFactories {
    private static final Set<String> ALLOWED_ENVIRONMENTS =
        new HashSet<>(Arrays.asList("dev", "test"));

    private MyBatisFactories() {
    }

    public static SqlSessionFactory build(
            String environmentId,
            Properties overrides) throws IOException {
        if (!ALLOWED_ENVIRONMENTS.contains(environmentId)) {
            throw new IllegalArgumentException("Environment không được hỗ trợ");
        }

        SqlSessionFactory factory;
        try (Reader reader = Resources.getResourceAsReader(
                "mybatis-config.xml")) {
            factory = new SqlSessionFactoryBuilder().build(
                reader, environmentId, overrides
            );
        }

        Environment selected = factory.getConfiguration().getEnvironment();
        if (selected == null || !environmentId.equals(selected.getId())) {
            throw new IllegalStateException("Không chọn được environment yêu cầu");
        }

        return factory;
    }
}
```

Ví dụ gọi:

```java
Properties overrides = new Properties();
overrides.setProperty(
    "test.jdbc.url",
    "jdbc:h2:mem:mybatis_test_case_01;DB_CLOSE_DELAY=-1"
);

SqlSessionFactory testFactory = MyBatisFactories.build("test", overrides);
```

Đây là quy ước kiểm tra của ứng dụng mẫu, không phải yêu cầu mọi dự án phải đặt tên environment là `dev` và `test`.

Reader được đóng sau khi factory được tạo. Factory tiếp tục sống và có thể được dùng để mở nhiều session. Không cần giữ tài nguyên XML mở trong suốt vòng đời ứng dụng.

Bước kiểm tra trên chỉ xác nhận lựa chọn cấu hình. Nó chưa chứng minh JDBC driver có thể kết nối, tài khoản có quyền hoặc schema đã sẵn sàng.

## 6. Properties và thứ tự ưu tiên

Một placeholder như `${test.jdbc.url}` nhận giá trị từ các properties mà MyBatis tổng hợp trong quá trình đọc cấu hình.

Thứ tự ưu tiên thông thường, từ thấp đến cao:

1. Giá trị khai báo trực tiếp trong phần `<properties>`.
2. Giá trị từ tài nguyên `resource` hoặc `url` của phần đó.
3. Giá trị `Properties` truyền trực tiếp vào phương thức build.

Ví dụ:

```xml
<properties resource="database.properties">
    <property name="test.jdbc.url"
              value="jdbc:h2:mem:fallback_test;DB_CLOSE_DELAY=-1" />
</properties>
```

Nếu `database.properties` cũng có `test.jdbc.url`, giá trị trong tài nguyên sẽ thay giá trị khai báo bên trong. Nếu mã Java tiếp tục truyền `test.jdbc.url` qua `overrides`, giá trị truyền qua API có ưu tiên cao hơn.

Điều cần phân biệt:

```text
Chọn environment "test"
    -> Chọn khối <environment id="test">.

Ghi đè "test.jdbc.url"
    -> Thay đích kết nối mà khối đó tham chiếu.
```

Bạn có thể chọn đúng ID `test` nhưng vô tình ghi đè URL thành database dùng cho môi trường khác. Vì vậy, kiểm tra ID chỉ là một lớp xác nhận, không phải bằng chứng hoàn chỉnh về đích dữ liệu.

Ngoài ra, các key như `dev.jdbc.url` chỉ là quy ước tên properties. Chúng không tự có ý nghĩa phân quyền hoặc ràng buộc với environment có tên `dev`.

### 6.1. `${...}` ở đây khác với tham số SQL

Trong cấu hình, `${test.jdbc.url}` là placeholder dùng để tạo giá trị cấu hình.

Trong Mapper, `#{id}` dùng cho bind tham số SQL; `${...}` trong SQL là thay nội dung trực tiếp và có hệ quả riêng. Không áp dụng nhầm quy tắc placeholder cấu hình để ghép giá trị người dùng vào SQL.

### 6.2. Properties không tự đọc mọi biến môi trường hệ điều hành

Một key `${DB_PASSWORD}` trong XML không tự có giá trị chỉ vì máy chạy ứng dụng có biến môi trường cùng tên, nếu chưa có cơ chế đưa giá trị đó vào tập properties của cấu hình.

Ứng dụng có thể đọc nguồn cấu hình triển khai rồi tạo `Properties` để truyền vào builder, hoặc để framework tích hợp đảm nhiệm. Phải biết cơ chế nào thực sự cung cấp giá trị; đừng chỉ dựa vào tên placeholder.

Khi cần xác nhận cấu hình, nên quan sát environment ID, tên nguồn cấu hình và các đặc điểm đích đã được làm rõ cho mục đích vận hành. Không cần in toàn bộ Properties hoặc JDBC URL chứa thông tin truy cập để chứng minh việc chọn môi trường.

## 7. Transaction manager trong environment

Trong MyBatis thuần, hai kiểu cấu hình có sẵn thường gặp là `JDBC` và `MANAGED`.

### 7.1. JDBC

```xml
<transactionManager type="JDBC" />
```

Kiểu này sử dụng cơ chế giao dịch JDBC để phối hợp commit, rollback và tài nguyên kết nối theo vòng đời tương ứng.

Ví dụ thao tác ghi:

```java
try (SqlSession session = testFactory.openSession()) {
    UserMapper mapper = session.getMapper(UserMapper.class);
    mapper.updateName(1L, "Tên kiểm thử");
    session.commit();
}
```

Ví dụ giả định `UserMapper.updateName` đã được định nghĩa. Việc dùng transaction manager JDBC không có nghĩa mọi session đều tự commit; `openSession()` thông thường không bật auto-commit.

### 7.2. MANAGED

```xml
<transactionManager type="MANAGED" />
```

Kiểu này dành cho bối cảnh giao dịch do bên ngoài quản lý. Không nên chọn nó chỉ vì tên gợi ý rằng MyBatis sẽ “tự quản lý tốt hơn”. Nó không tự cung cấp một transaction coordinator cho ứng dụng độc lập.

Hành vi đóng kết nối cũng cần tương thích với bên quản lý bên ngoài và các thuộc tính cấu hình liên quan. Nếu không có hạ tầng giao dịch thích hợp, đổi từ JDBC sang MANAGED có thể làm mất kỳ vọng commit/rollback của ứng dụng.

Đặc biệt, `MANAGED` trong XML không phải cách thay thế cấu hình giao dịch của MyBatis-Spring. Phần tích hợp Spring có cơ chế riêng được trình bày ở phần sau.

## 8. DataSource trong environment

Ba loại cấu hình thường gặp trong MyBatis XML:

| Loại | Ý nghĩa khái quát | Điều cần hiểu |
| --- | --- | --- |
| `UNPOOLED` | Không dùng pool của MyBatis cho các kết nối được cấp phát | Đơn giản cho ví dụ; vẫn phải đóng session/kết nối đúng vòng đời |
| `POOLED` | Dùng connection pool do MyBatis cung cấp | Cần cấu hình và theo dõi giới hạn pool theo tải thực tế |
| `JNDI` | Tra cứu DataSource từ môi trường đặt tên bên ngoài | Chỉ phù hợp khi hạ tầng JNDI tương ứng đã tồn tại |

Bài dùng `UNPOOLED` để việc lựa chọn environment ít thành phần phụ thuộc. Nó không phải kết luận rằng mọi ứng dụng triển khai đều nên dùng cùng loại DataSource đó.

Nếu dùng một pool bên ngoài hoặc framework quản lý DataSource, có thể cấu hình MyBatis theo API hoặc cơ chế tích hợp phù hợp. Không cần tạo thêm một pool MyBatis bên trong chỉ để có một environment.

Dù dùng loại nào, các điểm sau vẫn quan trọng:

- URL phải trỏ đúng database và schema mong muốn.
- Driver phải có trên runtime classpath.
- Tài khoản phải có quyền phù hợp với công việc.
- Session phải được đóng hoặc được framework quản lý đúng.
- Schema phải được chuẩn bị bằng quy trình riêng.

## 9. Một factory chọn một environment

Nhiều environment trong XML là nhiều phương án khởi tạo. Chúng không biến một factory thành một bộ định tuyến tự động giữa mọi database.

```text
mybatis-config.xml
    ├── environment dev
    └── environment test

build(..., "dev")
    -> Factory A -> Environment dev -> DataSource dev

build(..., "test")
    -> Factory B -> Environment test -> DataSource test
```

### 9.1. Không đổi environment của factory đang phục vụ yêu cầu

Không nên sửa `Configuration` của một factory đang được dùng để “chuyển sang test” cho một lời gọi. Các session, cache, transaction và tham chiếu tài nguyên liên quan không được thiết kế như một biến lựa chọn tùy ý theo từng yêu cầu.

Nếu ứng dụng thật sự cần nhiều nguồn dữ liệu đồng thời, hãy tạo các factory hoặc cơ chế định tuyến có trách nhiệm rõ ràng. Mapper và giao dịch phải được gắn với nguồn dữ liệu tương ứng.

### 9.2. Hai factory không tạo một giao dịch chung

Một giao dịch mở qua factory A và một giao dịch mở qua factory B không tự trở thành một đơn vị nguyên tử. Nếu commit ở A thành công rồi thao tác ở B thất bại, việc đóng session B không hoàn tác phần đã commit ở A.

Yêu cầu giao dịch nhiều tài nguyên cần một thiết kế riêng. Không suy ra khả năng đó từ việc XML chứa nhiều `<environment>`.

### 9.3. Cache factory phải có khóa phù hợp

Nếu ứng dụng có một hàm xây dựng factory rồi cache kết quả trong biến static duy nhất, lần gọi đầu tiên với `dev` có thể khiến lần yêu cầu `test` sau đó tiếp tục nhận factory `dev` nếu mã cache được viết sai.

Nên xác định factory theo ngữ cảnh cấu hình ngay từ lúc khởi động. Nếu quản lý nhiều factory, bộ định danh phải phản ánh đúng nguồn dữ liệu và các khác biệt cấu hình cần thiết.

## 10. Kiểm chứng từ cấu hình đến database thực tế

Có thể kiểm tra theo ba lớp:

### Lớp 1: Đã chọn đúng environment chưa?

```java
Environment environment = factory.getConfiguration().getEnvironment();
if (environment == null) {
    throw new IllegalStateException("Chưa có environment được chọn");
}

String environmentId = environment.getId();
```

So sánh ID với giá trị mà ứng dụng yêu cầu. Đây là kiểm tra cấu hình trong bộ nhớ, chưa mở kết nối.

### Lớp 2: DataSource có cấp kết nối được không?

```java
try (Connection connection = environment.getDataSource().getConnection()) {
    String databaseProduct = connection.getMetaData().getDatabaseProductName();
    if (databaseProduct == null || databaseProduct.isEmpty()) {
        throw new IllegalStateException("Không đọc được thông tin database");
    }
}
```

Ví dụ cần import `java.sql.Connection` và xử lý ngoại lệ JDBC theo hợp đồng của ứng dụng. Tên sản phẩm giúp nhận biết loại hệ quản trị; nó không đủ để phân biệt hai database khác nhau cùng dùng H2 hoặc cùng dùng PostgreSQL.

### Lớp 3: Schema và dữ liệu có đúng không?

Trong dự án kiểm thử, có thể dùng một bảng đánh dấu môi trường, một dữ liệu mẫu xác định trước hoặc một phép xác nhận schema theo quy ước dự án.

Ví dụ, sau khi khởi tạo database `test`, một Mapper đọc số dòng mẫu phải trả đúng kết quả dự kiến. Nếu database `dev` cố ý có tập dữ liệu khác, phép kiểm tra giúp phát hiện trường hợp hai environment cùng trỏ nhầm một URL.

Một kết nối thành công không chứng minh bảng đã tồn tại. MyBatis không tự chạy migration chỉ vì environment đã chọn xong.

## 11. Chuyển từ ví dụ sang database triển khai

Nếu thêm một environment `production`, có thể cần driver, URL và cơ chế cấp thông tin truy cập khác. Một đoạn cấu hình minh họa đặt bên trong `<environments>`:

```xml
<environment id="production">
    <transactionManager type="JDBC" />
    <dataSource type="UNPOOLED">
        <property name="driver" value="org.postgresql.Driver" />
        <property name="url" value="${production.jdbc.url}" />
        <property name="username" value="${production.jdbc.username}" />
        <property name="password" value="${production.jdbc.password}" />
    </dataSource>
</environment>
```

Đây là ví dụ về cấu trúc và placeholder, không phải bộ cấu hình vận hành hoàn chỉnh. Cần cung cấp driver và các giá trị thực qua nguồn cấu hình triển khai, đồng thời chọn DataSource/pool theo yêu cầu hệ thống.

Việc thêm khối XML không tự bảo đảm:

- SQL H2 tương thích với PostgreSQL.
- Schema đã được tạo hoặc nâng cấp.
- TypeHandler đang dùng phù hợp với kiểu cột và driver.
- Giới hạn kết nối, timeout và tải truy vấn đã được điều chỉnh.
- Cache hoặc batch có hành vi phù hợp với môi trường mới.

Nếu dùng lớp bootstrap có danh sách ID được chấp nhận như phần trước, cũng phải cập nhật hợp đồng lựa chọn của ứng dụng khi bổ sung environment. Thay XML nhưng quên phần kiểm tra Java có thể khiến environment mới không được chọn.

## 12. Environment, databaseId và Spring profile là các khái niệm khác nhau

| Khái niệm | Nó phân biệt điều gì? | Ví dụ |
| --- | --- | --- |
| Environment ID | Bộ kết nối/giao dịch được chọn cho factory | `dev`, `test`, `production` |
| Tên database hoặc schema | Đích dữ liệu thực tế | `mybatis_test`, schema `PUBLIC` |
| Database vendor/databaseId | Biến thể SQL theo hệ quản trị khi cấu hình cơ chế tương ứng | PostgreSQL, Oracle |
| Spring profile | Nhóm cấu hình hoặc bean của ứng dụng Spring | `local`, `integration` |

Cùng một environment ID có thể trỏ tới database khác nếu properties thay đổi. Hai environment ID cũng có thể trỏ nhầm cùng một database.

Cơ chế `databaseIdProvider` dùng để hỗ trợ lựa chọn biến thể statement theo đặc điểm hệ quản trị. Nó không phải cơ chế chọn environment và không tự dịch mọi SQL giữa các hệ quản trị.

Tương tự, đặt environment ID là `test` không tự kích hoạt Spring profile `test`, và kích hoạt một profile Spring không tự chọn `<environment id="test">` trong mọi cách tích hợp.

## 13. Khi sử dụng MyBatis-Spring hoặc Spring Boot

Trong cấu hình thông thường qua `SqlSessionFactoryBean` của MyBatis-Spring, DataSource và transaction được phối hợp qua Spring. Thành phần tích hợp xây dựng environment phù hợp từ cấu hình đó; phần `<environments>` trong XML MyBatis không phải nơi quyết định đích DataSource theo cách MyBatis thuần trong các ví dụ trước.

Vì vậy, nếu đang dùng Spring Boot:

- Xác định DataSource bean nào được dùng để tạo SqlSessionFactory.
- Xác định profile hoặc nguồn cấu hình nào cung cấp thuộc tính của bean đó.
- Khi có nhiều factory, xác định Mapper được quét và gắn với factory nào.
- Xác định transaction manager quản lý cùng tài nguyên mà Mapper dùng.

Không chỉ sửa `default="test"` trong XML rồi kết luận ứng dụng Spring đã chuyển database. Cũng không tự tạo thêm một factory thuần song song để thử “ép” environment mà chưa kiểm tra cấu hình tích hợp.

Với Mapper do MyBatis-Spring quản lý, commit/rollback và vòng đời session tuân theo cơ chế tích hợp, thường kết hợp với ranh giới giao dịch ở service. Không áp dụng máy móc mẫu quản lý session thuần vào các bean đã được framework điều phối.

## 14. Chẩn đoán các lỗi thường gặp

| Biểu hiện | Khả năng cần xét | Hướng kiểm tra |
| --- | --- | --- |
| Đổi default nhưng vẫn dùng môi trường cũ | Mã Java truyền ID tường minh hoặc factory cũ vẫn được tái sử dụng | Kiểm tra overload build và vòng đời factory |
| Environment trong Configuration là null | ID không khớp hoặc thiếu cấu hình chọn environment | Kiểm tra ID yêu cầu và các khối XML |
| Chọn test nhưng thấy dữ liệu dev | Hai khối dùng cùng URL hoặc properties bị ghi đè | Đối chiếu giá trị kết nối hiệu lực |
| Lỗi driver hoặc URL | Driver thiếu hoặc placeholder chưa được cấp đúng | Kiểm tra runtime classpath và tập properties |
| Kết nối được nhưng không có bảng | Database rỗng, sai schema hoặc chưa khởi tạo | Kiểm tra đích thật và migration/schema |
| Lỗi thứ tự phần tử XML | Thành phần cấp cao đặt sai vị trí | Kiểm tra cấu trúc cấu hình |
| Spring không đổi DataSource sau khi sửa environments | DataSource thực tế do Spring quản lý | Kiểm tra bean, profile và factory tích hợp |
| Ghi ở hai factory nhưng chỉ một phía rollback | Hai giao dịch độc lập | Xem lại thiết kế giao dịch nhiều tài nguyên |
| Environment ID đúng nhưng database vẫn sai | ID chỉ là nhãn cấu hình | Kiểm tra DataSource và dấu hiệu nhận diện database thực tế |

Khi điều tra, hãy đi theo thứ tự: **ai tạo factory, ID nào được yêu cầu, properties nào có hiệu lực, DataSource nào được tạo và database nào thực sự được truy cập**.

## 15. Tự kiểm tra

1. Với `<environments default="dev">`, lời gọi `build(reader, "test")` chọn môi trường nào?
2. Hai environment khác ID nhưng cùng JDBC URL có tách dữ liệu không?
3. Properties truyền vào builder có ưu tiên thế nào so với file resource?
4. Vì sao factory được build xong chưa chứng minh schema đã sẵn sàng?
5. Có nên sửa environment của một factory đang dùng để định tuyến từng yêu cầu không?
6. Environment ID có phải tên databaseId dùng để chọn biến thể SQL không?
7. Trong ứng dụng MyBatis-Spring, vì sao sửa `default` trong XML có thể không đổi DataSource thực tế?

**Gợi ý trả lời:**

1. Chọn `test`; ID truyền tường minh được dùng thay lựa chọn mặc định.
2. Không tự tách. Đích dữ liệu phụ thuộc URL và các thuộc tính kết nối thực tế.
3. Giá trị truyền qua API có ưu tiên cao hơn giá trị từ resource và các giá trị khai báo trực tiếp trong `<properties>`.
4. Build chủ yếu tạo cấu hình; kết nối, quyền truy cập và khởi tạo schema cần được xác nhận riêng.
5. Không. Nên thiết kế factory hoặc cơ chế định tuyến có phạm vi, tài nguyên và giao dịch rõ ràng.
6. Không. Environment chọn bộ kết nối/giao dịch; databaseId hỗ trợ lựa chọn statement theo hệ quản trị.
7. Thành phần tích hợp lấy DataSource và cơ chế giao dịch từ cấu hình Spring thay vì dùng lựa chọn environments của bootstrap MyBatis thuần.

Một cấu hình môi trường dễ kiểm soát phải giải thích được ba điều: **factory chọn bộ cấu hình nào, bộ đó nhận giá trị từ đâu và các giá trị ấy dẫn tới database nào**. Làm rõ ba điểm này giúp các Mapper và câu SQL phía trên hoạt động trong đúng ngữ cảnh dữ liệu đã dự kiến.