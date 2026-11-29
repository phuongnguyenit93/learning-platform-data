# Dùng cấu hình mybatis.configuration hoặc tệp config-location

MyBatis Spring Boot starter cho phép khai báo thiết lập MyBatis trực tiếp trong `application.yml` qua `mybatis.configuration`, hoặc nạp một tệp cấu hình MyBatis XML qua `mybatis.config-location`. Hai cách cùng nhằm tạo cấu hình cho `SqlSessionFactory`, nhưng là hai nguồn thay thế nhau cho phần cấu hình lõi.

Chọn rõ một nguồn giúp tránh lỗi khởi động và tình trạng cùng một thiết lập nằm rải rác ở YAML, XML, profile và code Java. Bài này giải thích cách dùng từng lựa chọn, những thuộc tính vẫn cần đặt riêng và cách kiểm tra cấu hình cuối cùng mà ứng dụng thực sự đang sử dụng.

## 1. Bốn phần cấu hình thường bị nhầm

| Phần | Mục đích |
|---|---|
| `spring.datasource` | Cấu hình kết nối cơ sở dữ liệu theo hạ tầng Spring Boot |
| `mybatis.configuration` | Bind các thiết lập lõi MyBatis từ thuộc tính Spring Boot |
| `mybatis.config-location` | Trỏ tới tệp cấu hình MyBatis XML |
| `mybatis.mapper-locations` | Chỉ ra các tài nguyên mapper XML chứa SQL và result mapping |

Một ví dụ có thể dùng đồng thời datasource, mapper locations và một trong hai nguồn thiết lập lõi:

```text
application.yml
  |
  +-- spring.datasource --------------------> DataSource
  |
  +-- mybatis.mapper-locations -------------> Mapper XML
  |
  +-- mybatis.configuration ----------------+
  |                                         |
  |       hoặc                              v
  |                                  SqlSessionFactory
  +-- mybatis.config-location -> XML --------+
```

`config-location` không phải đường dẫn tới `application.yml` và cũng không phải một mapper XML. Tệp cấu hình MyBatis có phần tử gốc `<configuration>`; mapper XML có phần tử gốc `<mapper>`.

## 2. Điều kiện áp dụng

Các ví dụ giả định ứng dụng dùng MyBatis Spring Boot starter tương thích với bộ phiên bản Java và Spring Boot của dự án, có JDBC driver phù hợp và có datasource hoạt động.

Nếu ứng dụng tự tạo `SqlSessionFactory` bằng Java configuration, không mặc định mọi thuộc tính `mybatis.*` vẫn được tự áp dụng vào factory đó. Khi auto-configuration nhường cho bean thủ công, code tạo bean phải chịu trách nhiệm nạp cấu hình cần thiết.

Bài tập trung vào nhánh thông thường nơi starter tạo factory. Với nhiều datasource/factory, cần xác định nguồn cấu hình cho từng factory thay vì giả định một nhóm thuộc tính toàn cục đã mô tả được mọi nguồn.

## 3. Cách một: khai báo mybatis.configuration trong YAML

Ví dụ `src/main/resources/application.yml`:

```yaml
spring:
  datasource:
    url: jdbc:postgresql://localhost:5432/java_learning
    username: java_learning
    password: ${APP_DB_PASSWORD}

mybatis:
  mapper-locations: classpath*:mybatis/mapper/**/*.xml
  configuration:
    map-underscore-to-camel-case: true
    default-statement-timeout: 30
```

Hai thiết lập lõi ở đây:

- `map-underscore-to-camel-case=true`: cho phép ánh xạ tên cột dạng `display_name` sang thuộc tính `displayName` trong các trường hợp ánh xạ tự động phù hợp.
- `default-statement-timeout=30`: timeout statement mặc định tính bằng giây, theo cách hạ tầng JDBC và driver áp dụng.

Không tạo thêm một lớp `settings` dưới `configuration`:

```yaml
# Không phải cấu trúc thuộc tính cần dùng.
mybatis:
  configuration:
    settings:
      map-underscore-to-camel-case: true
```

Trong YAML, các thuộc tính lõi được đặt trực tiếp dưới `configuration`. Cấu trúc `<settings>` là cách tổ chức của tệp XML MyBatis, không phải cấu trúc YAML tương ứng.

### 3.1. Cách viết trong application.properties

Nếu dự án dùng properties:

```properties
mybatis.mapper-locations=classpath*:mybatis/mapper/**/*.xml
mybatis.configuration.map-underscore-to-camel-case=true
mybatis.configuration.default-statement-timeout=30
```

Chọn định dạng đang dùng của dự án. Không cần tạo thêm cả YAML lẫn properties chỉ để khai báo cùng một thiết lập.

### 3.2. Ưu điểm

Cách này thuận tiện khi số thiết lập không nhiều và ứng dụng muốn quản lý chúng bằng cơ chế cấu hình, profile và nguồn thuộc tính của Spring Boot.

Tên thuộc tính trong YAML thường dùng dạng kebab case. Đó là cách bind thuộc tính của Spring Boot, trong khi tên thiết lập trong XML MyBatis dùng dạng camel case.

### 3.3. Những điều cấu hình này không tự làm

Bật ánh xạ dấu gạch dưới không tự giải quyết mọi quan hệ giữa cột và thuộc tính. Nếu cột mang tên hoàn toàn khác, kết quả có đồ thị lồng hoặc cần constructor mapping đặc biệt, vẫn phải dùng alias cột hoặc `resultMap` phù hợp.

Timeout statement cũng không phải timeout cho toàn bộ request HTTP, toàn bộ giao dịch hoặc mọi đoạn code Java. Cần phân biệt các giới hạn thời gian theo tầng.

## 4. Cách hai: dùng mybatis.config-location

Ví dụ bố trí tài nguyên:

```text
src/main/resources/
  application.yml
  mybatis/
    mybatis-config.xml
    mapper/
      CustomerMapper.xml
```

`application.yml`:

```yaml
spring:
  datasource:
    url: jdbc:postgresql://localhost:5432/java_learning
    username: java_learning
    password: ${APP_DB_PASSWORD}

mybatis:
  config-location: classpath:mybatis/mybatis-config.xml
  mapper-locations: classpath*:mybatis/mapper/**/*.xml
```

`mybatis/mybatis-config.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE configuration
  PUBLIC "-//mybatis.org//DTD Config 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-config.dtd">
<configuration>
    <settings>
        <setting name="mapUnderscoreToCamelCase" value="true"/>
        <setting name="defaultStatementTimeout" value="30"/>
    </settings>
</configuration>
```

Cấu hình này tương ứng về hai thiết lập lõi với ví dụ YAML trước. `mapper-locations` vẫn được đặt riêng để nạp mapper XML theo cấu trúc thư mục của ứng dụng.

### 4.1. Vì sao vẫn dùng mapper-locations?

Tệp `mybatis-config.xml` có thể có phần `<mappers>`, nhưng không bắt buộc phải chứa nó khi starter đã nhận tài nguyên mapper qua `mapper-locations`.

Nên chọn một cách nạp mapper rõ ràng, tránh đăng ký cùng tài nguyên qua nhiều đường khó theo dõi. Ví dụ trong bài giữ settings ở cấu hình XML và giữ danh sách tài nguyên mapper ở thuộc tính Spring Boot.

### 4.2. Không dùng environments để thay thế datasource Spring

Trong tích hợp Spring, datasource được đưa vào factory bởi hạ tầng Spring. Không nên sao chép nguyên cấu hình MyBatis thuần có `<environments>` và một datasource riêng rồi kỳ vọng nó tự thay thế `spring.datasource`.

Hãy để Spring quản lý datasource và transaction manager, còn XML MyBatis tập trung vào các thiết lập, alias, handler hoặc cấu trúc cấu hình phù hợp với ứng dụng.

### 4.3. Khi nào XML hữu ích?

- Dự án đã có một tệp MyBatis được duy trì từ trước.
- Cấu hình có nhiều thành phần và nhóm muốn quản lý chúng trong cấu trúc XML MyBatis.
- Nhiều môi trường cần dùng một tài nguyên cấu hình đã được kiểm soát phiên bản.

Không bắt buộc chuyển sang XML chỉ vì ứng dụng bắt đầu có nhiều mapper. Số mapper và lựa chọn nguồn settings là hai quyết định liên quan nhưng không đồng nhất.

## 5. Không cấu hình đồng thời hai nguồn lõi

Cấu hình sau gây xung đột:

```yaml
mybatis:
  config-location: classpath:mybatis/mybatis-config.xml
  configuration:
    map-underscore-to-camel-case: true
```

Trong đường tích hợp thông thường, `SqlSessionFactoryBean` không nhận đồng thời một đối tượng `Configuration` đã được cung cấp và một tài nguyên `configLocation` làm hai nguồn cạnh tranh. Starter có thể bind phần `configuration` rồi truyền nó xuống factory, khiến cấu hình trên bị từ chối khi khởi tạo.

Không coi đây là quan hệ “XML làm nền, YAML ghi đè một vài settings”. Nếu muốn YAML là nguồn chính, bỏ `config-location`; nếu muốn XML là nguồn chính, chuyển các thiết lập lõi sang XML và bỏ nhóm `mybatis.configuration` tương ứng.

### 5.1. Khác với các thuộc tính cùng tồn tại hợp lệ

Cấu hình sau không có mâu thuẫn chỉ vì có nhiều thuộc tính `mybatis`:

```yaml
mybatis:
  config-location: classpath:mybatis/mybatis-config.xml
  mapper-locations: classpath*:mybatis/mapper/**/*.xml
  type-aliases-package: com.example.shop.persistence.model
```

`mapper-locations` và `type-aliases-package` là các đầu vào tích hợp riêng. Chúng không phải một đối tượng cấu hình lõi thay thế cạnh tranh với XML theo cách `mybatis.configuration` làm.

Tuy vậy, tránh khai báo lặp cùng alias hoặc cùng mapper cả trong XML lẫn các thuộc tính riêng nếu điều đó tạo ghi đè hoặc nạp trùng. Cấu hình hợp lệ về loại đầu vào vẫn có thể khó bảo trì nếu nhiều nơi cùng sở hữu một định nghĩa.

## 6. Phân biệt các thuộc tính thường dùng

| Thuộc tính | Nằm ở đâu? | Vai trò |
|---|---|---|
| `map-underscore-to-camel-case` | `mybatis.configuration` | Thiết lập ánh xạ tự động của MyBatis |
| `default-statement-timeout` | `mybatis.configuration` | Timeout mặc định cho statement, đơn vị giây |
| `default-fetch-size` | `mybatis.configuration` | Gợi ý kích thước fetch theo hỗ trợ của driver |
| `local-cache-scope` | `mybatis.configuration` | Phạm vi cache cục bộ, ví dụ `SESSION` hoặc `STATEMENT` |
| `cache-enabled` | `mybatis.configuration` | Cho phép hạ tầng cache cấp hai |
| `mapper-locations` | Trực tiếp dưới `mybatis` | Tìm tài nguyên mapper XML |
| `type-aliases-package` | Trực tiếp dưới `mybatis` | Quét model để đăng ký alias |
| `type-handlers-package` | Trực tiếp dưới `mybatis` | Quét TypeHandler |
| `config-location` | Trực tiếp dưới `mybatis` | Tài nguyên cấu hình MyBatis XML |
| `executor-type` | Trực tiếp dưới `mybatis` | Lựa chọn executor type cho template do starter tạo |

Một số thiết lập có liên hệ nhưng không cùng tầng. Ví dụ `defaultExecutorType` của cấu hình lõi và lựa chọn executor type của `SqlSessionTemplate` đều liên quan tới cách thực thi, nhưng không nên khai báo mâu thuẫn rồi dựa vào phỏng đoán về thứ tự áp dụng.

Fetch size không giới hạn số hàng SQL trả về và không thay thế phân trang. `cache-enabled=true` cũng không tự tạo cache cấp hai cho mọi namespace; mapper vẫn cần khai báo cache phù hợp.

## 7. Tên XML khác tên YAML

Ví dụ chuyển đổi:

| YAML dưới mybatis.configuration | Tên setting trong XML |
|---|---|
| `map-underscore-to-camel-case` | `mapUnderscoreToCamelCase` |
| `default-statement-timeout` | `defaultStatementTimeout` |
| `default-fetch-size` | `defaultFetchSize` |
| `local-cache-scope` | `localCacheScope` |
| `cache-enabled` | `cacheEnabled` |

Ví dụ phạm vi cục bộ:

```yaml
mybatis:
  configuration:
    local-cache-scope: STATEMENT
```

XML tương ứng, dùng trong phương án `config-location`:

```xml
<settings>
    <setting name="localCacheScope" value="STATEMENT"/>
</settings>
```

Đây là hai phương án thay thế. Không đặt cả hai vào ứng dụng chỉ để thể hiện rằng chúng cùng giá trị.

## 8. configuration-properties là biến đầu vào, không phải settings

Một thuộc tính khác dễ nhầm là `mybatis.configuration-properties`:

```yaml
mybatis:
  config-location: classpath:mybatis/mybatis-config.xml
  configuration-properties:
    schemaName: app_catalog
```

Đây là các thuộc tính biến có thể được dùng trong quá trình xử lý cấu hình MyBatis, không phải cấu trúc tương đương `mybatis.configuration`.

Ví dụ một mapper được cấu hình dùng tên schema đã kiểm soát:

```xml
<select id="countCustomers" resultType="long">
    SELECT COUNT(*)
    FROM ${schemaName}.customer_account
</select>
```

`${schemaName}` là thay thế văn bản từ cấu hình, không phải tham số JDBC dạng `#{...}`. Chỉ dùng giá trị cấu hình được kiểm soát và có tập giá trị hợp lệ. Không đưa dữ liệu tùy ý từ request vào vị trí tên schema này.

Vì `configuration-properties` đóng vai trò biến, việc nó xuất hiện cùng `config-location` không có cùng ý nghĩa với xung đột giữa `configuration` và `config-location`.

Cũng cần phân biệt nơi một placeholder được xử lý: Spring Boot có cơ chế thay thế thuộc tính trong `application.yml`, còn MyBatis xử lý biến của cấu hình/XML theo ngữ cảnh của nó. Không mặc định mọi placeholder ở mọi file đều được hai hệ thống hiểu giống nhau.

## 9. Ví dụ kiểm chứng ánh xạ display_name

Giả sử model `Customer` có thuộc tính `id`, `displayName`, constructor mặc định và getter/setter phù hợp.

Mapper:

```java
package com.example.shop.persistence.mapper;

import com.example.shop.persistence.model.Customer;
import org.apache.ibatis.annotations.Mapper;
import org.apache.ibatis.annotations.Param;

@Mapper
public interface CustomerMapper {
    Customer findById(@Param("id") long id);
}
```

Mapper XML được nạp bởi `mapper-locations`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="com.example.shop.persistence.mapper.CustomerMapper">
    <select id="findById"
            resultType="com.example.shop.persistence.model.Customer">
        SELECT id, display_name
        FROM customer_account
        WHERE id = #{id}
    </select>
</mapper>
```

Với `mapUnderscoreToCamelCase=true` thực sự được áp dụng, `display_name` có thể được ánh xạ vào `displayName` theo quy tắc tự động. Có thể kiểm tra bằng một hàng dữ liệu đã biết.

Nếu `displayName` vẫn là `null`, cần xem:

1. Factory đang dùng có thiết lập đó không?
2. Mapper đã nạp vào đúng factory chưa?
3. Tên cột, dữ liệu và property có đúng không?
4. Có `resultMap`, alias hoặc plugin nào làm thay đổi đường ánh xạ không?

Đừng chỉ nhìn thấy dòng YAML rồi kết luận thiết lập đã đi tới factory, nhất là khi ứng dụng có cấu hình Java thủ công.

## 10. Profile có thể vô tình ghép cả hai cách

Một lỗi thường gặp:

`application.yml`:

```yaml
mybatis:
  configuration:
    map-underscore-to-camel-case: true
```

`application-prod.yml`:

```yaml
mybatis:
  config-location: classpath:mybatis/mybatis-config.xml
```

Khi profile `prod` hoạt động, thuộc tính được ghép từ nhiều nguồn. Việc thêm `config-location` không mặc định xóa toàn bộ nhánh `configuration` từ file chung. Kết quả có thể là cả hai cùng tồn tại và factory không khởi tạo được.

### 10.1. Tách phần chung khỏi nguồn lõi

Một cách tổ chức rõ hơn:

`application.yml` chỉ chứa phần chung:

```yaml
mybatis:
  mapper-locations: classpath*:mybatis/mapper/**/*.xml
```

`application-dev.yml`:

```yaml
mybatis:
  configuration:
    map-underscore-to-camel-case: true
    default-statement-timeout: 30
```

`application-prod.yml`:

```yaml
mybatis:
  config-location: classpath:mybatis/mybatis-config.xml
```

Cách này chỉ phù hợp nếu hai profile không cùng được kích hoạt và dự án thực sự muốn dùng hai nguồn khác nhau. Thường dễ bảo trì hơn khi giữ cùng một cách cấu hình giữa các môi trường, chỉ thay giá trị cần thay.

Nguồn dòng lệnh hoặc cấu hình ngoài ứng dụng cũng có thể thêm `config-location` trong khi YAML vẫn có `configuration`. Khi gặp xung đột, hãy xét các nguồn thuộc tính đang có hiệu lực, không chỉ một file đang mở trong IDE.

## 11. Đường dẫn classpath và tệp bên ngoài

Ví dụ tài nguyên đóng gói cùng ứng dụng:

```yaml
mybatis:
  config-location: classpath:mybatis/mybatis-config.xml
```

Tệp phải thực sự nằm trong artifact tại vị trí classpath tương ứng. Đường dẫn tới thư mục `src/main/resources` trên máy phát triển không phải đường dẫn runtime phù hợp khi ứng dụng chạy từ JAR.

Nếu cần dùng tệp ngoài theo cơ chế resource của Spring, có thể cấu hình một tài nguyên file, chẳng hạn trên Windows:

```yaml
mybatis:
  config-location: file:C:/app/config/mybatis-config.xml
```

Đường dẫn thực tế phải phù hợp máy chạy và được cung cấp theo quy trình triển khai của dự án. Với tệp ngoài, cần kiểm soát phiên bản và khả năng truy cập để tránh môi trường chạy dùng một cấu hình khác mà đội phát triển không biết.

`config-location` dùng cho một cấu hình MyBatis chính, không phải một glob gom nhiều file cấu hình độc lập. Nếu cần nhiều nhóm với cấu hình khác nhau, hãy thiết kế các factory tương ứng thay vì đưa nhiều XML cấu hình vào một pattern như mapper locations.

## 12. Cấu hình Java và customizer

Ứng dụng có thể có bean tùy chỉnh cấu hình MyBatis, ví dụ `ConfigurationCustomizer` của starter. Khi đó phải biết customizer thuộc đường tạo factory nào và được áp dụng ở nhánh nào.

Không nên dựa vào giả định một `ConfigurationCustomizer` cho cấu hình được tạo bằng Java sẽ luôn sửa được cấu hình nạp từ `config-location`. Trong nhánh dùng XML, cách tạo và nạp cấu hình khác; hãy dùng cơ chế tùy chỉnh phù hợp với starter đang dùng và kiểm tra giá trị cuối cùng.

Nếu tự khai báo factory hoàn toàn:

```java
@Bean
public SqlSessionFactoryBean sqlSessionFactory(DataSource dataSource) {
    SqlSessionFactoryBean factoryBean = new SqlSessionFactoryBean();
    factoryBean.setDataSource(dataSource);
    // Ứng dụng phải truyền các thiết lập và mapper cần dùng.
    return factoryBean;
}
```

Đoạn này không tự có mọi thiết lập từ `mybatis.configuration` chỉ vì các thuộc tính vẫn còn trong YAML. Có thể giữ starter quản lý factory và dùng điểm tùy chỉnh phù hợp, hoặc chủ động truyền cấu hình trong code; tránh một trạng thái nửa thủ công, nửa tự động mà không rõ nơi sở hữu.

Với nhiều factory, từng factory có thể có cách cấu hình riêng, nhưng nên giữ quy tắc nhất quán và tên nguồn cấu hình dễ theo dõi.

## 13. Kiểm tra cấu hình cuối cùng

Một kiểm tra trực tiếp trên factory hữu ích hơn việc chỉ đọc file cấu hình:

```java
org.apache.ibatis.session.Configuration configuration =
        sqlSessionFactory.getConfiguration();

assertTrue(configuration.isMapUnderscoreToCamelCase());
assertEquals(Integer.valueOf(30), configuration.getDefaultStatementTimeout());
assertTrue(configuration.hasStatement(
        "com.example.shop.persistence.mapper.CustomerMapper.findById"));
```

Các assertion là của JUnit Jupiter và kỳ vọng phù hợp ví dụ trong bài. Với nhiều factory, phải tiêm hoặc chọn đúng factory bằng qualifier.

Một kiểm thử Spring Boot có thể kích hoạt profile cần xác nhận:

```java
@SpringBootTest
@ActiveProfiles("dev")
class MyBatisSettingsTest {
    @Autowired
    private SqlSessionFactory sqlSessionFactory;

    @Test
    void appliesExpectedSettings() {
        org.apache.ibatis.session.Configuration configuration =
                sqlSessionFactory.getConfiguration();

        assertTrue(configuration.isMapUnderscoreToCamelCase());
        assertEquals(
                Integer.valueOf(30),
                configuration.getDefaultStatementTimeout());
    }
}
```

Cần các import Spring Boot Test, Spring Test, Spring injection, MyBatis và JUnit tương ứng. Test cũng cần datasource thử nghiệm được cấu hình đúng.

Kiểm tra tiếp bằng truy vấn có dữ liệu cố định để xác nhận ánh xạ. Nếu kiểm tra timeout, cần một kiểm thử tích hợp phù hợp với driver/cơ sở dữ liệu, không chỉ assertion trên metadata. Giá trị cấu hình đúng chưa chứng minh mọi driver thực thi giới hạn thời gian giống nhau.

## 14. Chuyển từ YAML sang XML hoặc ngược lại

Một trình tự chuyển đổi dễ kiểm soát:

1. Liệt kê các thiết lập lõi hiện có và giá trị đang có hiệu lực.
2. Chuyển chúng sang cú pháp của nguồn mới.
3. Giữ rõ nơi nạp mapper, alias và handler; tránh đăng ký trùng.
4. Bỏ nguồn lõi cũ khỏi mọi profile và nguồn cấu hình liên quan.
5. Khởi động ứng dụng với các profile cần hỗ trợ.
6. Kiểm tra giá trị trên factory và chạy truy vấn/kiểm thử đại diện.

Khi chuyển YAML sang XML, đừng chỉ thêm `config-location` rồi để nguyên `configuration`. Khi chuyển XML sang YAML, đừng bỏ cả `mapper-locations` nếu mapper vẫn nằm trong thư mục riêng cần nạp.

## 15. Các lỗi thường gặp

| Biểu hiện | Hướng kiểm tra |
|---|---|
| Lỗi không cho dùng `configuration` cùng `configLocation` | Hai nguồn đang cùng có hiệu lực, có thể do ghép profile hoặc cấu hình ngoài |
| Không tìm thấy tài nguyên cấu hình | Sai `config-location`, tệp chưa vào artifact hoặc file ngoài không tồn tại |
| XML báo sai phần tử gốc | Đã trỏ nhầm mapper XML vào `config-location` |
| Mapper bean có nhưng thiếu statement | `mapper-locations`, namespace/ID hoặc factory đang dùng không đúng |
| Setting trong XML không được nhận | Sai tên camel case hoặc setting không thuộc cấu hình của phiên bản đang dùng |
| YAML không tạo hành vi mong đợi | Sai vị trí thuộc tính, dùng cấu trúc `settings` hoặc factory được tạo thủ công |
| Có giá trị khác giữa môi trường | Profile, dòng lệnh hoặc nguồn thuộc tính khác đang ghi đè/ghép cấu hình |
| Alias hoặc statement bị định nghĩa trùng | Nhiều nguồn cùng đăng ký một định nghĩa |

Khi lỗi xảy ra ở lúc tạo `sqlSessionFactory`, đọc nguyên nhân sâu nhất trong chuỗi ngoại lệ. Phần lỗi bên ngoài có thể chỉ nói không tạo được bean, trong khi lỗi thật là XML, resource hoặc hai nguồn cấu hình cạnh tranh.

## 16. Quy tắc áp dụng

Dùng `mybatis.configuration` khi muốn khai báo settings bằng cơ chế thuộc tính Spring Boot; dùng `mybatis.config-location` khi muốn XML là nguồn cấu hình lõi. Giữ mapper locations, datasource và các thành phần tích hợp đúng vai trò của chúng.

Điều quan trọng là có một nơi sở hữu rõ ràng cho mỗi thiết lập và xác minh trên factory đang chạy. Khi profile, cấu hình Java và tài nguyên đóng gói cùng tuân theo quy tắc đó, việc thay đổi cấu hình MyBatis sẽ dễ dự đoán và ít gây lỗi lúc triển khai hơn.