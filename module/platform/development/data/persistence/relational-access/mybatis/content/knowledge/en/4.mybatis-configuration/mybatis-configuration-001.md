# Cấu trúc và thứ tự các phần trong mybatis-config.xml

## 1. Vai trò của cấu hình trong MyBatis

Module MYBATIS hướng đến việc chủ động viết SQL trong ứng dụng Java, đồng thời ánh xạ tham số và kết quả về đối tượng một cách nhất quán. Trước khi thực thi SQL, MyBatis cần biết những chính sách chung, kiểu Java được sử dụng, cách chuyển đổi dữ liệu, nguồn kết nối và các Mapper cần nạp.

`mybatis-config.xml` là tài liệu cấu hình tổng thường dùng để khai báo những thông tin đó. Bài học thuộc chương **Cấu hình**, tập trung vào cấu trúc tài liệu, thứ tự hợp lệ của các phần và quan hệ phụ thuộc giữa chúng. Các cơ chế như TypeHandler, cache, batch và tích hợp Spring Boot sẽ xuất hiện ở mức vai trò cấu hình để làm rõ chúng thuộc phần nào.

Tên `mybatis-config.xml` là quy ước phổ biến. Với MyBatis core, ứng dụng vẫn phải chọn tài nguyên và truyền nó vào quá trình tạo `SqlSessionFactory`; tên file không tự kích hoạt cơ chế tìm cấu hình.

Sau bài học, bạn có thể:

- Viết cấu hình XML đúng phần tử gốc và đúng thứ tự.
- Phân biệt phần bắt buộc theo ngữ cảnh ứng dụng với phần tùy chọn trong cấu trúc XML.
- Xác định nơi đặt properties, settings, aliases, handlers, environment và Mapper.
- Nhận biết vì sao XML đúng cú pháp vẫn có thể không hợp lệ đối với MyBatis.
- Giải thích điểm khác nhau giữa cấu hình Java thuần và cấu hình do Spring quản lý.

## 2. Khung tài liệu và thứ tự tổng thể

### 2.1. Phần tử gốc và khai báo DTD

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE configuration
  PUBLIC "-//mybatis.org//DTD Config 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-config.dtd">
<configuration>
  <!-- Các phần cấu hình đặt tại đây theo đúng thứ tự. -->
</configuration>
```

`configuration` là phần tử gốc của cấu hình tổng. Mapper XML dùng phần tử gốc `mapper` và DTD Mapper riêng; không đặt nguyên tài liệu Mapper vào bên trong `configuration`.

MyBatis có cơ chế phân giải các DTD MyBatis đã biết từ tài nguyên đi kèm thư viện. Không hiểu URL DTD như yêu cầu ứng dụng luôn phải truy cập mạng mỗi lần khởi động. Tuy vậy, thay đổi tùy ý định danh DTD hoặc dùng parser bên ngoài có thể tạo hành vi khác.

### 2.2. Thứ tự hợp lệ của các phần cấp cao

| Thứ tự | Phần tử | Vai trò chính |
| --- | --- | --- |
| 1 | `properties` | Cung cấp biến thay thế cấu hình |
| 2 | `settings` | Thiết lập hành vi của MyBatis |
| 3 | `typeAliases` | Đặt tên ngắn cho các kiểu Java |
| 4 | `typeHandlers` | Đăng ký chuyển đổi Java/JDBC |
| 5 | `objectFactory` | Tùy biến việc tạo đối tượng |
| 6 | `objectWrapperFactory` | Tùy biến lớp bao phục vụ truy cập thuộc tính |
| 7 | `reflectorFactory` | Tùy biến việc cung cấp metadata phản chiếu |
| 8 | `plugins` | Đăng ký interceptor tại các điểm mở rộng được hỗ trợ |
| 9 | `environments` | Khai báo các môi trường dữ liệu của cấu hình core |
| 10 | `databaseIdProvider` | Nhận diện hệ quản trị để chọn biến thể SQL |
| 11 | `mappers` | Đăng ký Mapper và tài nguyên câu lệnh |

Các phần cấp cao này là tùy chọn trong cấu trúc tổng, nhưng phần nào có mặt phải xuất hiện đúng vị trí tương đối. Mỗi phần chỉ xuất hiện tối đa một lần ở cấp gốc; muốn khai báo nhiều setting hoặc Mapper thì đặt nhiều phần tử con trong cùng phần chứa.

Ví dụ, cấu hình chỉ có `settings`, `environments`, `mappers` là một lựa chọn bình thường. Không cần chèn các phần rỗng cho những cơ chế không sử dụng.

“Tùy chọn trong XML” không có nghĩa “ứng dụng nào cũng hoạt động khi bỏ đi”. Một cấu hình core có thể parse mà chưa đủ nguồn dữ liệu để mở session; một cấu hình Spring có thể nhận DataSource từ nơi khác. Tính đủ dùng phụ thuộc cách ứng dụng bootstrap.

### 2.3. Thứ tự tài liệu không phải toàn bộ lịch thực thi nội bộ

Bảng trên là thứ tự hợp lệ của phần tử trong tài liệu. Không suy ra mọi thao tác bên trong parser xảy ra tuyến tính hoàn toàn theo từng dòng XML. Parser có thể đọc trước một số settings hoặc hoàn thiện tham chiếu sau khi tài nguyên phụ thuộc được nạp.

Về mặt thiết kế, các quan hệ quan trọng vẫn rõ ràng: properties cần sẵn sàng để thay placeholder; alias và handler hỗ trợ phân tích ánh xạ; database ID cần được xác định trước khi chọn statement theo hệ quản trị; Mapper tổng hợp các thông tin đã chuẩn bị.

## 3. Properties: cung cấp giá trị cấu hình

### 3.1. Khai báo trực tiếp và đọc tài nguyên

```xml
<properties resource="db.properties">
  <property name="db.username" value="local_user"/>
</properties>
```

Một file `db.properties` trên classpath có thể chứa:

```properties
db.url=jdbc:postgresql://localhost:5432/shop
db.username=shop_app
db.password=replace_with_local_password
```

Sau đó dùng giá trị ở những phần sau:

```xml
<property name="url" value="${db.url}"/>
```

Các tên như `db.url` do ứng dụng quy ước. Chúng không phải setting MyBatis. Tên `url` của property bên trong DataSource lại là thuộc tính mà DataSource factory tương ứng hiểu.

`resource` là tên classpath resource, chẳng hạn `config/db.properties`. Nó không tự tương đối với thư mục chứa `mybatis-config.xml`. Có thể dùng `url` để chỉ một nguồn theo URL, nhưng không cấu hình đồng thời `resource` và `url` trong cùng phần `properties`.

### 3.2. Thứ tự ưu tiên giá trị

Khi cùng một khóa có nhiều nguồn, thứ tự áp dụng từ thấp lên cao là:

1. Các `property` con khai báo trực tiếp.
2. File được chỉ bởi `resource` hoặc `url`.
3. Đối tượng `Properties` truyền từ ứng dụng vào builder.

Nếu khóa `db.username` có ở cả ba nơi, giá trị truyền vào builder được ưu tiên. Đây là cách đưa cấu hình từ bên ngoài vào bootstrap mà không phải tạo ba bản XML gần giống nhau cho ba môi trường.

MyBatis core không tự coi `${DB_PASSWORD}` là yêu cầu đọc biến môi trường hệ điều hành. Ứng dụng phải cung cấp giá trị qua cơ chế đã chọn. Không đặt thông tin xác thực thật trong mã ví dụ hoặc ghi toàn bộ properties ra log khi chẩn đoán.

### 3.3. Phân biệt với tham số SQL

`${db.url}` ở cấu hình phục vụ thay thế giá trị khi khởi tạo. `#{id}` trong Mapper phục vụ ràng buộc tham số của từng lời gọi SQL.

Trong Mapper, `${...}` cũng có thể thực hiện thay thế chuỗi, nhưng không có tính chất ràng buộc giá trị của `PreparedStatement`. Không đưa trực tiếp đầu vào người dùng vào SQL bằng phép thay thế chuỗi.

## 4. Settings: thiết lập hành vi

```xml
<settings>
  <setting name="mapUnderscoreToCamelCase" value="true"/>
  <setting name="defaultStatementTimeout" value="10"/>
  <setting name="defaultExecutorType" value="SIMPLE"/>
  <setting name="cacheEnabled" value="true"/>
</settings>
```

Các thiết lập trên có ý nghĩa:

| Setting | Vai trò | Giới hạn cần hiểu |
| --- | --- | --- |
| `mapUnderscoreToCamelCase` | Hỗ trợ ánh xạ tự động tên cột như `total_amount` sang `totalAmount` | Không tự đặt tên bảng hoặc viết SQL |
| `defaultStatementTimeout` | Timeout mặc định cho statement, tính bằng giây | Statement có thể khai báo riêng; JDBC và giao dịch còn tác động |
| `defaultExecutorType` | Chọn executor mặc định | Dùng `BATCH` cần hiểu thời điểm flush và kết quả cập nhật |
| `cacheEnabled` | Điều khiển việc dùng cache cấp hai được cấu hình | Không tự tạo cache namespace, không đồng nghĩa tắt/bật local cache |

Tên setting phải đúng API cấu hình MyBatis; không dùng `settings` như một kho khóa tùy ý. Ví dụ `databaseUrl` không phải setting để thay cho URL của DataSource. Parser có thể báo lỗi khi gặp tên setting không hợp lệ.

Không cần khai báo lại mọi giá trị mặc định. Nên đặt những quyết định có ý nghĩa với ứng dụng và giải thích lý do nếu một setting làm thay đổi cách quản lý tài nguyên hoặc giao dịch.

## 5. Type aliases: tên ngắn cho kiểu Java

```xml
<typeAliases>
  <typeAlias alias="OrderRow"
             type="example.mybatis.domain.OrderRow"/>
  <typeAlias alias="OrderStatus"
             type="example.mybatis.domain.OrderStatus"/>
</typeAliases>
```

Nhờ đó, Mapper có thể viết `type="OrderRow"` thay vì tên lớp đầy đủ. Alias chỉ định danh kiểu Java; không đổi namespace, tên bảng, tên cột hay statement ID.

Cũng có thể đăng ký theo package:

```xml
<typeAliases>
  <package name="example.mybatis.domain"/>
</typeAliases>
```

Đây là phương án thay cho cách khai báo tường minh ở trên. Khi nhiều package có lớp cùng tên đơn giản, cần kiểm soát xung đột alias, dùng alias riêng hoặc tên lớp đầy đủ khi phù hợp.

Không nhầm ba loại package scan:

- `typeAliases/package` tìm kiểu để đăng ký alias.
- `typeHandlers/package` phục vụ handler.
- `mappers/package` phục vụ Mapper interface.

Cùng có phần tử tên `package` nhưng đối tượng được đăng ký khác nhau theo phần chứa.

## 6. Type handlers: chuyển giữa Java và JDBC

```xml
<typeHandlers>
  <typeHandler javaType="OrderStatus"
               jdbcType="VARCHAR"
               handler="org.apache.ibatis.type.EnumTypeHandler"/>
</typeHandlers>
```

Đoạn này dùng alias `OrderStatus` đã khai báo ở phần trước. `EnumTypeHandler` ghi tên hằng enum và đọc tên đó để xác định enum tương ứng. Ví dụ dữ liệu `PAID` tương ứng `OrderStatus.PAID`; đây không phải ánh xạ theo số thứ tự enum.

MyBatis đã có hỗ trợ enum mặc định; đăng ký tường minh ở đây nhằm minh họa vị trí, kiểu Java và kiểu JDBC được gắn với nhau. Không cần viết handler tùy biến cho mọi enum nếu cơ chế có sẵn phù hợp.

Khi dùng handler nghiệp vụ riêng, lớp đó phải có trên classpath và đáp ứng cách khởi tạo, hợp đồng của MyBatis. Đặt tên lớp vào XML không tự tạo ra phần triển khai còn thiếu.

Không nhầm TypeHandler với result map. Result map chọn thuộc tính/cột và cấu trúc đối tượng; handler xử lý chuyển đổi giá trị giữa Java và JDBC. Hai cơ chế có thể phối hợp nhưng không thay thế nhau.

## 7. Các factory cho đối tượng và metadata phản chiếu

Ba phần này dành cho nhu cầu mở rộng chuyên biệt. Với JavaBean thông thường, thường có thể dùng mặc định.

### 7.1. objectFactory

`ObjectFactory` phụ trách tạo đối tượng khi MyBatis cần vật thể hóa kết quả. Khai báo tường minh triển khai mặc định có dạng:

```xml
<objectFactory type="org.apache.ibatis.reflection.factory.DefaultObjectFactory"/>
```

Đây không phải factory mở session hoặc tạo connection. Muốn hỗ trợ chính sách khởi tạo đặc biệt, ứng dụng có thể cung cấp triển khai phù hợp; việc thêm factory không tự giải quyết mọi lỗi constructor hoặc mapping.

### 7.2. objectWrapperFactory

```xml
<objectWrapperFactory
    type="org.apache.ibatis.reflection.wrapper.DefaultObjectWrapperFactory"/>
```

Thành phần này cho phép cung cấp wrapper tùy biến cho mô hình truy cập thuộc tính của đối tượng. Nó không phải công tắc tự chuyển mọi đối tượng sang map hay JSON.

### 7.3. reflectorFactory

```xml
<reflectorFactory
    type="org.apache.ibatis.reflection.DefaultReflectorFactory"/>
```

`ReflectorFactory` cung cấp metadata phản chiếu về kiểu Java cho cơ chế truy cập thuộc tính. Không liên quan trực tiếp đến chọn DataSource hoặc sửa cú pháp SQL.

Ba ví dụ trên biểu diễn từng khai báo tùy chọn. Chúng không cần được thêm vào cấu hình chỉ để nhắc lại mặc định. Nếu sử dụng cùng lúc, giữ đúng thứ tự `objectFactory`, `objectWrapperFactory`, `reflectorFactory` và đặt trước `plugins`.

## 8. Plugins: đăng ký interceptor

```xml
<plugins>
  <plugin interceptor="example.mybatis.plugin.SlowQueryInterceptor">
    <property name="thresholdMillis" value="200"/>
  </plugin>
</plugins>
```

`SlowQueryInterceptor` trong đoạn này là tên triển khai minh họa do ứng dụng tự cung cấp, không phải lớp có sẵn của MyBatis. Muốn sử dụng phải có lớp triển khai `Interceptor`, khai báo các điểm chặn hợp lệ và xử lý property `thresholdMillis` tương ứng. Nếu chưa có lớp đó, không thêm đoạn này vào cấu hình chạy thử.

Các plugin có thể can thiệp vào phương thức được hỗ trợ của `Executor`, `StatementHandler`, `ParameterHandler` và `ResultSetHandler`. Chúng không phải cơ chế chặn tùy ý mọi phương thức Java trong ứng dụng.

Thứ tự đăng ký nhiều plugin có thể ảnh hưởng cách các proxy được bao quanh nhau. Không mặc định plugin liệt kê trước sẽ luôn là phần chạy đầu tiên ở mọi thời điểm; cần xem điểm chặn và cách gọi `proceed()` của chuỗi. Với cấu hình mới, chỉ thêm plugin thực sự cần thiết.

`plugins` đứng trước `environments` trong cấu trúc tài liệu. Tuy nhiên, vị trí này không có nghĩa plugin sở hữu hoặc tự chọn DataSource.

## 9. Environments: nguồn dữ liệu và giao dịch

```xml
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
```

Một `environment` kết hợp cấu hình quản lý giao dịch và nguồn dữ liệu. Trong cấu trúc XML này, `transactionManager` đặt trước `dataSource`.

| Khai báo | Ý nghĩa trong ví dụ Java thuần |
| --- | --- |
| `default="local"` | ID được chọn khi ứng dụng không truyền environment riêng |
| `environment id="local"` | Định danh môi trường, không phải tên database |
| `transactionManager type="JDBC"` | Dùng quản lý giao dịch qua JDBC |
| `dataSource type="POOLED"` | Dùng nguồn kết nối có pool của MyBatis |

`JDBC`, `POOLED`, `UNPOOLED`, `MANAGED` là những tên alias thường gặp trong các vị trí tương ứng; không phải mọi alias đều có thể đặt vào mọi thuộc tính `type`.

Có thể khai báo nhiều environment và truyền ID vào builder:

```java
SqlSessionFactory factory = new SqlSessionFactoryBuilder()
        .build(input, "test", overrides);
```

Lời gọi trên yêu cầu một environment có ID `test` thực sự tồn tại. Nó không tự chọn lại `local` khi ID bị sai. Tùy đường cấu hình, lỗi thiếu environment hữu dụng có thể chỉ lộ khi mở session; không dùng riêng việc `build(...)` trả về để kết luận môi trường đã chọn đúng.

Một factory core thông thường dùng environment được chọn trong lần build. `openSession()` không tự luân phiên tất cả environment trong XML. Nhiều nguồn dữ liệu độc lập cần thiết kế factory và định tuyến tương ứng.

Tạo DataSource không luôn đồng nghĩa đã kiểm tra kết nối. Một số thành phần có thể cần connection sớm; phần `databaseIdProvider` là ví dụ quan trọng tiếp theo.

## 10. DatabaseIdProvider: nhận diện hệ quản trị

```xml
<databaseIdProvider type="DB_VENDOR">
  <property name="PostgreSQL" value="postgresql"/>
  <property name="MySQL" value="mysql"/>
</databaseIdProvider>
```

Khai báo này nằm sau `environments` và trước `mappers`. Provider có thể lấy thông tin sản phẩm database qua JDBC metadata rồi ánh xạ thành nhãn dùng trong Mapper.

Ví dụ hai biến thể SQL:

```xml
<select id="findFirst" databaseId="postgresql" resultType="OrderRow">
  SELECT id, status, total_amount
  FROM purchase_order
  ORDER BY id
  LIMIT 1
</select>

<select id="findFirst" databaseId="mysql" resultType="OrderRow">
  SELECT id, status, total_amount
  FROM purchase_order
  ORDER BY id
  LIMIT 1
</select>
```

Hai SQL cố ý tương tự để thể hiện cơ chế chọn nhãn. Trong ứng dụng thực tế, biến thể thường phục vụ khác biệt cú pháp hoặc tính năng giữa hệ quản trị. Chúng vẫn thuộc cùng namespace và phải tuân theo quy tắc lựa chọn statement theo database ID.

`databaseId` không thay thế environment: environment quyết định DataSource/giao dịch, còn database ID giúp chọn biến thể câu lệnh trong cấu hình đó.

Provider có thể cần mở connection ngay khi bootstrap để đọc metadata. Vì vậy, việc bổ sung nó có thể làm lỗi kết nối xuất hiện sớm hơn so với cấu hình chưa cần connection lúc tạo factory. Không thêm provider chỉ để gắn nhãn nếu ứng dụng không cần lựa chọn SQL theo hệ quản trị.

## 11. Mappers: nạp hợp đồng và câu lệnh

```xml
<mappers>
  <mapper resource="mapper/OrderMapper.xml"/>
</mappers>
```

`mappers` là phần cuối trong thứ tự cấu hình tổng. Mapper cần sử dụng các alias, handler, settings và database ID đã chuẩn bị để hình thành metadata câu lệnh và ánh xạ.

Các cách đăng ký chính gồm:

| Cách | Ví dụ | Điều cần phân biệt |
| --- | --- | --- |
| Tài nguyên classpath | `<mapper resource="mapper/OrderMapper.xml"/>` | Nạp XML theo tên resource |
| URL | `<mapper url="file:///opt/shop/mapper/OrderMapper.xml"/>` | Nạp theo URL, chỉ dùng khi đường dẫn triển khai được quản lý |
| Interface | `<mapper class="example.mybatis.mapper.OrderMapper"/>` | Đăng ký interface; XML cùng package có thể được tìm theo quy ước |
| Package | `<package name="example.mybatis.mapper"/>` | Quét Mapper interface; không phải glob mọi XML trong thư mục resources |

Mỗi phần tử `mapper` chọn một cách chỉ nguồn phù hợp; không đặt đồng thời `resource`, `url` và `class` như các phương án dự phòng.

Trong MyBatis core, `resource="mapper/**/*.xml"` không tự mở rộng wildcard, và tiền tố `classpath:` không được hiểu như cơ chế Spring Resource. Nếu dùng cách `resource`, liệt kê tên chính xác.

Không nạp cùng một tập XML qua nhiều đường chồng lấn hoặc giữ các bản sao có cùng namespace/statement ID. Việc theo dõi tài nguyên đã nạp không thay cho quy ước đăng ký rõ ràng.

## 12. Ví dụ Java thuần tự chứa

Ví dụ này chỉ dùng các phần cần thiết, không khai báo plugin tùy biến hoặc database ID provider. Ứng dụng cần MyBatis, JDBC driver PostgreSQL và database đã chuẩn bị. Các file dưới đây là tài nguyên của ứng dụng minh họa.

### 12.1. Cấu trúc tài nguyên

```text
src/main/java/
└── example/mybatis/
    ├── Bootstrap.java
    ├── domain/
    │   ├── OrderRow.java
    │   └── OrderStatus.java
    └── mapper/
        └── OrderMapper.java

src/main/resources/
├── mybatis-config.xml
├── db.properties
└── mapper/
    └── OrderMapper.xml
```

`db.properties` có nội dung như ví dụ phần 3, với URL, tài khoản và mật khẩu dành cho môi trường của người học.

### 12.2. mybatis-config.xml hoàn chỉnh

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE configuration
  PUBLIC "-//mybatis.org//DTD Config 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-config.dtd">
<configuration>
  <properties resource="db.properties">
    <property name="db.driver" value="org.postgresql.Driver"/>
  </properties>

  <settings>
    <setting name="mapUnderscoreToCamelCase" value="true"/>
    <setting name="defaultStatementTimeout" value="10"/>
  </settings>

  <typeAliases>
    <typeAlias alias="OrderRow"
               type="example.mybatis.domain.OrderRow"/>
    <typeAlias alias="OrderStatus"
               type="example.mybatis.domain.OrderStatus"/>
  </typeAliases>

  <typeHandlers>
    <typeHandler javaType="OrderStatus"
                 jdbcType="VARCHAR"
                 handler="org.apache.ibatis.type.EnumTypeHandler"/>
  </typeHandlers>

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
    <mapper resource="mapper/OrderMapper.xml"/>
  </mappers>
</configuration>
```

Cấu hình bỏ qua các factory, plugin và database ID provider. Khoảng trống giữa các phần là để đọc dễ, không phải để dành các phần tử rỗng. Nếu thêm `databaseIdProvider`, đặt nó giữa `environments` và `mappers`.

### 12.3. Kiểu Java và Mapper interface

```java
package example.mybatis.domain;

public enum OrderStatus {
    NEW, PAID, CANCELLED
}
```

```java
package example.mybatis.domain;

import java.math.BigDecimal;

public class OrderRow {
    private Long id;
    private OrderStatus status;
    private BigDecimal totalAmount;

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public OrderStatus getStatus() {
        return status;
    }

    public void setStatus(OrderStatus status) {
        this.status = status;
    }

    public BigDecimal getTotalAmount() {
        return totalAmount;
    }

    public void setTotalAmount(BigDecimal totalAmount) {
        this.totalAmount = totalAmount;
    }
}
```

```java
package example.mybatis.mapper;

import example.mybatis.domain.OrderRow;
import org.apache.ibatis.annotations.Param;

public interface OrderMapper {
    OrderRow findById(@Param("id") long id);
}
```

### 12.4. Mapper XML

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="example.mybatis.mapper.OrderMapper">
  <resultMap id="orderRowMap" type="OrderRow">
    <id property="id" column="id"/>
    <result property="status" column="status"
            javaType="OrderStatus" jdbcType="VARCHAR"/>
    <result property="totalAmount" column="total_amount"/>
  </resultMap>

  <select id="findById" resultMap="orderRowMap">
    SELECT id, status, total_amount
    FROM purchase_order
    WHERE id = #{id,jdbcType=BIGINT}
  </select>
</mapper>
```

Dữ liệu `status` phải khớp tên hằng enum nếu dùng `EnumTypeHandler`. Việc alias được giải quyết không bảo đảm mọi giá trị trong database đều hợp lệ cho enum.

### 12.5. Bootstrap và truy vấn

```java
package example.mybatis;

import java.io.IOException;
import java.io.InputStream;
import java.util.Properties;
import example.mybatis.domain.OrderRow;
import example.mybatis.mapper.OrderMapper;
import org.apache.ibatis.io.Resources;
import org.apache.ibatis.session.SqlSession;
import org.apache.ibatis.session.SqlSessionFactory;
import org.apache.ibatis.session.SqlSessionFactoryBuilder;

public final class Bootstrap {
    private Bootstrap() {
    }

    public static SqlSessionFactory createFactory(Properties overrides)
            throws IOException {
        try (InputStream input = Resources.getResourceAsStream(
                "mybatis-config.xml")) {
            return new SqlSessionFactoryBuilder()
                    .build(input, "local", overrides);
        }
    }

    public static void main(String[] args) throws IOException {
        Properties overrides = new Properties();
        SqlSessionFactory factory = createFactory(overrides);

        try (SqlSession session = factory.openSession()) {
            OrderRow order = session.getMapper(OrderMapper.class)
                    .findById(1L);
            System.out.println(order == null ? "Không tìm thấy" : order.getStatus());
        }
    }
}
```

Để quan sát ghi đè properties, có thể đặt `overrides.setProperty("db.url", "...")` trước khi gọi `createFactory`. Chuỗi thay thế phải là URL thật của môi trường đang dùng; không đưa dấu `...` vào cấu hình chạy thực tế.

Bảng dữ liệu tương ứng:

```sql
CREATE TABLE purchase_order (
    id BIGINT PRIMARY KEY,
    status VARCHAR(30) NOT NULL,
    total_amount NUMERIC(18, 2) NOT NULL
);

INSERT INTO purchase_order (id, status, total_amount)
VALUES (1, 'PAID', 250000.00);
```

Factory được khởi tạo một lần cho cấu hình và dùng lại; session có phạm vi công việc và luôn được đóng. Với `POOLED`, ứng dụng còn cần quản lý việc đóng pool lúc dừng. Interface `SqlSessionFactory` không có phương thức `close()` chung để tự giải quyết vòng đời mọi loại DataSource.

## 13. Lỗi thứ tự và lỗi cấu trúc thường gặp

### 13.1. XML đúng cú pháp nhưng sai thứ tự

```xml
<configuration>
  <mappers>
    <mapper resource="mapper/OrderMapper.xml"/>
  </mappers>
  <settings>
    <setting name="mapUnderscoreToCamelCase" value="true"/>
  </settings>
</configuration>
```

Đoạn trên đóng/mở thẻ cân bằng nhưng không tuân theo thứ tự cấu hình: `settings` phải đứng trước `mappers`. Đổi vị trí hai phần là sửa cấu trúc; thêm alias hoặc đổi URL không giải quyết lỗi này.

### 13.2. Lặp phần chứa

```xml
<configuration>
  <settings>
    <setting name="mapUnderscoreToCamelCase" value="true"/>
  </settings>
  <settings>
    <setting name="defaultStatementTimeout" value="10"/>
  </settings>
</configuration>
```

Cần gom hai `setting` vào một `settings`. Cùng nguyên tắc cho việc gom nhiều Mapper vào một `mappers`.

### 13.3. Đặt phần tử đúng tên vào sai phần chứa

`property` trong `properties`, `dataSource` hoặc `plugin` có ngữ cảnh khác nhau. Khai báo một khóa dưới `properties` chỉ tạo biến cấu hình, không tự gọi setter trên DataSource nếu phần DataSource không tham chiếu đến nó.

Không đặt `<select>` trực tiếp trong `<configuration>` hoặc đặt `<settings>` bên trong `<mapper>`. Hai loại tài liệu có schema và trách nhiệm riêng.

### 13.4. Bảng khoanh vùng

| Triệu chứng | Lớp lỗi cần xem | Điểm kiểm tra |
| --- | --- | --- |
| Parser báo nội dung `configuration` không hợp lệ | Thứ tự/phần tử XML | Đối chiếu thứ tự cấp cao và số lần xuất hiện |
| Setting không được nhận diện | Tên setting | Kiểm tra chính tả, đúng nơi khai báo và API đang dùng |
| Alias không resolve được | Registry kiểu | Lớp có trên classpath và alias đã đăng ký đúng không |
| Handler hoặc plugin không tạo được | Triển khai mở rộng | Tên lớp, hợp đồng và cách khởi tạo |
| Không đọc được properties hoặc Mapper | Tài nguyên | Tên classpath resource và đóng gói |
| Không có environment hữu dụng | Chọn môi trường | ID được yêu cầu, environment và nguồn dữ liệu thực tế |
| Khởi động lỗi khi có provider | Nhận diện database | Connection và JDBC metadata được yêu cầu sớm |
| Mapper có interface nhưng thiếu statement | Đăng ký câu lệnh | Namespace, ID, tài nguyên và factory đang sử dụng |
| Truy vấn lỗi sau build thành công | Thực thi | Driver, SQL, schema, quyền và ánh xạ dữ liệu |

MyBatis có thể bọc nguyên nhân trong ngoại lệ ở tầng persistence. Đọc cả chuỗi nguyên nhân và tên tài nguyên đang parse; không chỉ nhìn thông báo ngoài cùng.

## 14. Phân biệt cấu trúc XML với cấu hình Spring Boot

Trong tích hợp MyBatis-Spring, factory thường được xây dựng với DataSource và giao dịch do Spring quản lý. `SqlSessionFactoryBean` có thể nhận file cấu hình MyBatis nhưng vẫn phối hợp các thành phần từ container.

Vì vậy, `mybatis-config.xml` cho một ứng dụng Spring có thể chỉ gồm settings, aliases hoặc handlers. Không cần thêm `environments` chỉ vì thấy nó trong ví dụ Java thuần; môi trường thực thi có thể được thiết lập bởi cơ chế tích hợp.

Ví dụ chọn tài nguyên bằng thuộc tính của starter:

```properties
mybatis.config-location=classpath:mybatis-config.xml
mybatis.mapper-locations=classpath*:mapper/**/*.xml
```

`classpath:` và mẫu `classpath*:` ở đây được xử lý bởi cơ chế tài nguyên Spring. Không sao chép nguyên cú pháp đó vào thuộc tính `resource` của MyBatis core.

Khi XML đã được chọn qua `mapper-locations`, tránh liệt kê chồng lấn cùng nhóm tài nguyên trong `<mappers>`. Scan Mapper interface và nạp XML là hai khía cạnh liên quan nhưng khác nhau; cần đảm bảo cả hợp đồng lẫn statement đi vào đúng factory.

Nếu dùng `config-location`, nên đặt settings trong nguồn cấu hình đã chọn, tránh cấu hình chồng lấn bằng `mybatis.configuration.*` rồi giả định chúng được trộn tùy ý. Hợp đồng của cơ chế tích hợp quyết định cách các nguồn cấu hình được chấp nhận.

Thứ tự phần tử bên trong một file `configuration` vẫn có ý nghĩa dù file đó được core hay framework mở. Cơ chế Spring quản lý DataSource không biến cấu trúc XML thành một tập phần tử có thể đảo tự do.

## 15. Kiểm tra cấu hình sau bootstrap

Trong ứng dụng Java thuần cần environment, có thể kiểm tra metadata mà không ghi các giá trị nhạy cảm:

```java
org.apache.ibatis.session.Configuration configuration =
        factory.getConfiguration();

if (configuration.getEnvironment() == null) {
    throw new IllegalStateException("Chưa có environment cho cấu hình core");
}

System.out.println(configuration.getEnvironment().getId());
System.out.println(configuration.isMapUnderscoreToCamelCase());
System.out.println(configuration.getDefaultStatementTimeout());
System.out.println(configuration.hasMapper(OrderMapper.class));
System.out.println(configuration.hasStatement(
        "example.mybatis.mapper.OrderMapper.findById"));
```

Các kiểm tra này trả lời về cấu hình đã hình thành, chưa xác minh mọi SQL hoặc dữ liệu. Nên phân biệt ba mức:

1. **Đọc được tài nguyên:** stream/config XML được tìm thấy.
2. **Tạo được metadata:** cấu trúc, lớp và các tham chiếu cần thiết đã được xử lý đủ để sử dụng cấu hình.
3. **Thực thi được truy vấn đại diện:** connection, SQL và ánh xạ hoạt động cho trường hợp cụ thể.

Không thay các kiểm tra đó bằng việc bắt exception rồi trả về factory hoặc session `null`. Với thành phần bắt buộc, lỗi bootstrap cần được giữ nguyên ngữ cảnh để ứng dụng không nhận công việc trong trạng thái thiếu cấu hình.

Sau khi công bố factory để nhiều luồng sử dụng, xem cấu hình là ổn định theo thiết kế. API cho truy cập `Configuration` không có nghĩa nên thêm alias, plugin hoặc Mapper tùy ý khi request đang chạy.

## 16. Bài tập thực hành

1. Viết lại cấu hình đầy đủ của ví dụ, chỉ dùng những phần thật sự cần. Đánh số vị trí tương đối theo bảng cấu trúc mà không thêm phần tử đánh số vào XML.
2. Đổi vị trí `settings` và `mappers` trong một bản thử nghiệm để quan sát lỗi cấu trúc, sau đó khôi phục thứ tự.
3. Cung cấp cùng khóa `db.username` ở ba nguồn properties. Giải thích nguồn được ưu tiên mà không ghi mật khẩu hoặc toàn bộ properties ra log.
4. Thay `OrderRow` trong Mapper bằng tên lớp đầy đủ rồi bỏ alias tương ứng. Xác định điều gì thay đổi và điều gì giữ nguyên về namespace và SQL.
5. Giữ enum handler và thử một giá trị trạng thái không tồn tại trong enum trên database thử nghiệm. Phân biệt cấu hình parse thành công với lỗi chuyển đổi dữ liệu khi đọc kết quả.
6. Bổ sung `databaseIdProvider` đúng vị trí. Quan sát vì sao cấu hình này có thể yêu cầu kết nối ngay khi khởi tạo.
7. Giải thích những phần nào được giản lược khi chuyển từ Java thuần sang ứng dụng có DataSource và giao dịch do Spring quản lý.

Bài làm cần chỉ ra được mỗi khai báo thuộc phần nào, phần đó đứng ở đâu trong cấu trúc tổng và thành phần nào sẽ sử dụng thông tin sau khi factory được tạo. Đây là nền tảng để tiếp tục cấu hình Mapper, SQL động, cache, batch và giao dịch có chủ đích.