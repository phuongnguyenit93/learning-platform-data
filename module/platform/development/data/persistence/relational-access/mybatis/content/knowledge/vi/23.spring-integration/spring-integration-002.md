# Tạo SqlSessionFactoryBean từ DataSource

Trong ứng dụng Spring, `DataSource` cung cấp kết nối JDBC, còn MyBatis cần một `SqlSessionFactory` để tạo session và thực thi mapped statement. `SqlSessionFactoryBean` là thành phần của MyBatis-Spring dùng để xây dựng factory đó từ `DataSource` cùng cấu hình mapper, alias, TypeHandler và các thiết lập MyBatis.

Bài này đi từ một `DataSource` do Spring quản lý tới một bộ cấu hình có thể tiêm mapper vào service và tham gia giao dịch Spring. Trọng tâm là mối liên hệ giữa các bean, cách nạp tài nguyên đúng và những lỗi thường gặp khi tạo factory thủ công.

## 1. Các thành phần và trách nhiệm

```text
DataSource do Spring quản lý
            |
            v
SqlSessionFactoryBean
    + thiết lập MyBatis
    + mapper XML
    + type aliases / TypeHandler nếu có
            |
            v
SqlSessionFactory
            |
            v
SqlSessionTemplate
            |
            v
Mapper proxy -> Service

Transaction manager dùng cùng DataSource
để quản lý giao dịch JDBC mà MyBatis tham gia.
```

| Thành phần | Vai trò |
|---|---|
| `DataSource` | Cung cấp kết nối tới cơ sở dữ liệu; có thể là pool kết nối |
| `SqlSessionFactoryBean` | Xây dựng và cung cấp đối tượng `SqlSessionFactory` trong Spring |
| `SqlSessionFactory` | Giữ cấu hình MyBatis và hạ tầng tạo session |
| `SqlSessionTemplate` | Điều phối truy cập session phù hợp với tích hợp Spring và giao dịch hiện hành |
| Mapper proxy | Cung cấp interface Java ánh xạ tới mapped statement |
| Transaction manager | Điều khiển commit, rollback và kết nối JDBC trong giao dịch Spring |

`SqlSessionFactoryBean` không phải một session để chạy truy vấn. Tên có hậu tố `Bean` vì nó triển khai hợp đồng `FactoryBean` của Spring: bean được khai báo là factory bean, nhưng đối tượng thông thường lấy ra theo tên bean là sản phẩm `SqlSessionFactory`.

## 2. Điều kiện trước khi cấu hình

Ứng dụng cần các dependency tương thích với phiên bản Java và Spring đang dùng:

- MyBatis: `org.mybatis:mybatis`.
- Tích hợp Spring: `org.mybatis:mybatis-spring`.
- Spring context, JDBC và transaction.
- JDBC driver của cơ sở dữ liệu.
- Thư viện pool kết nối nếu `DataSource` sử dụng pool, ví dụ HikariCP.

Không nên sao chép một bộ số phiên bản bất kỳ rồi trộn với dự án hiện có. Hãy dùng BOM, dependency management hoặc bộ phiên bản đã được dự án chọn để giữ MyBatis-Spring, Spring và Java tương thích.

Các ví dụ dưới đây sử dụng Java configuration. Phần MyBatis không yêu cầu Spring Boot. Nếu dùng Boot và đã có auto-configuration, cần xác định rõ bean nào được tự tạo và bean nào do ứng dụng chủ động khai báo, tránh hai cấu hình cùng tranh quyền sở hữu một factory.

## 3. Chuẩn bị DataSource do Spring quản lý

Nếu ứng dụng đã có `DataSource`, dùng lại bean đó. Không tạo thêm pool chỉ vì cần cấu hình MyBatis.

Ví dụ riêng cho ứng dụng Spring thông thường dùng HikariCP:

```java
package example.config;

import com.zaxxer.hikari.HikariDataSource;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.PropertySource;
import org.springframework.core.env.Environment;

@Configuration
@PropertySource("classpath:jdbc.properties")
public class DataSourceConfig {

    @Bean(destroyMethod = "close")
    public HikariDataSource dataSource(Environment environment) {
        HikariDataSource dataSource = new HikariDataSource();
        dataSource.setJdbcUrl(
                environment.getRequiredProperty("app.jdbc.url"));
        dataSource.setUsername(
                environment.getRequiredProperty("app.jdbc.username"));
        dataSource.setPassword(
                environment.getRequiredProperty("app.jdbc.password"));
        dataSource.setMaximumPoolSize(
                environment.getProperty("app.jdbc.max-pool-size", Integer.class, 10));
        return dataSource;
    }
}
```

Tài nguyên `src/main/resources/jdbc.properties` có thể khai báo:

```properties
app.jdbc.url=jdbc:postgresql://localhost:5432/java_learning
app.jdbc.username=java_learning
app.jdbc.password=${APP_DB_PASSWORD}
app.jdbc.max-pool-size=10
```

Ví dụ yêu cầu biến môi trường `APP_DB_PASSWORD` được cung cấp khi chạy. Không đặt mật khẩu thật trong mã nguồn. JDBC driver tương ứng phải có trên classpath; ví dụ URL trên dùng PostgreSQL.

Giá trị pool 10 chỉ phục vụ minh họa. Kích thước pool cần phù hợp với mức đồng thời và giới hạn kết nối của cơ sở dữ liệu.

Trong Spring thông thường, một file mang tên `application.properties` không tự được nạp chỉ nhờ có tên đó. Ví dụ dùng `@PropertySource` để thể hiện rõ nguồn cấu hình. Với Spring Boot, cách nạp cấu hình và tạo datasource thường do hạ tầng Boot đảm nhiệm, nên không cần sao chép nguyên lớp trên nếu Boot đã quản lý datasource.

## 4. Khai báo SqlSessionFactoryBean

Dưới đây là cấu hình trung tâm:

```java
package example.config;

import java.io.IOException;
import javax.sql.DataSource;

import org.apache.ibatis.session.SqlSessionFactory;
import org.mybatis.spring.SqlSessionFactoryBean;
import org.mybatis.spring.SqlSessionTemplate;
import org.mybatis.spring.annotation.MapperScan;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.io.Resource;
import org.springframework.core.io.support.PathMatchingResourcePatternResolver;
import org.springframework.jdbc.datasource.DataSourceTransactionManager;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.annotation.EnableTransactionManagement;

@Configuration
@EnableTransactionManagement
@MapperScan(
        basePackages = "example.persistence.mapper",
        sqlSessionTemplateRef = "sqlSessionTemplate")
public class MyBatisConfig {

    @Bean
    public SqlSessionFactoryBean sqlSessionFactory(DataSource dataSource)
            throws IOException {
        SqlSessionFactoryBean factoryBean = new SqlSessionFactoryBean();
        factoryBean.setDataSource(dataSource);

        org.apache.ibatis.session.Configuration myBatisConfiguration =
                new org.apache.ibatis.session.Configuration();
        myBatisConfiguration.setMapUnderscoreToCamelCase(true);
        factoryBean.setConfiguration(myBatisConfiguration);

        factoryBean.setTypeAliasesPackage("example.persistence.model");

        Resource[] mapperResources =
                new PathMatchingResourcePatternResolver()
                        .getResources("classpath*:mybatis/mapper/**/*.xml");

        if (mapperResources.length == 0) {
            throw new IllegalStateException(
                    "Không tìm thấy mapper XML trong mybatis/mapper");
        }

        factoryBean.setMapperLocations(mapperResources);
        return factoryBean;
    }

    @Bean
    public SqlSessionTemplate sqlSessionTemplate(
            SqlSessionFactory sqlSessionFactory) {
        return new SqlSessionTemplate(sqlSessionFactory);
    }

    @Bean
    public PlatformTransactionManager transactionManager(
            DataSource dataSource) {
        return new DataSourceTransactionManager(dataSource);
    }
}
```

Ví dụ giả định ứng dụng dùng mapper XML, nên chủ động báo lỗi nếu không tìm thấy tài nguyên nào. Với ứng dụng hoàn toàn dùng mapper annotation, điều kiện đó không phù hợp và không cần cấu hình `mapperLocations` như trên.

### 4.1. Vì sao dùng tên đầy đủ cho Configuration của MyBatis?

Spring có annotation `org.springframework.context.annotation.Configuration`, còn MyBatis có class `org.apache.ibatis.session.Configuration`. Hai kiểu cùng tên nên dễ import nhầm.

Trong ví dụ, annotation Spring được import, còn class MyBatis được viết bằng tên đầy đủ. Điều đó làm rõ đối tượng chứa thiết lập MyBatis đang được tạo.

### 4.2. Spring khởi tạo factory như thế nào?

Phương thức `@Bean` trả `SqlSessionFactoryBean`. Spring quản lý vòng đời của bean này, xử lý các thuộc tính đã được gán và gọi bước khởi tạo cần thiết. Factory bean xây dựng `SqlSessionFactory` từ cấu hình và datasource.

Ở các điểm tiêm phụ thuộc thông thường:

```java
public SqlSessionTemplate sqlSessionTemplate(
        SqlSessionFactory sqlSessionFactory) {
    return new SqlSessionTemplate(sqlSessionFactory);
}
```

Spring cung cấp sản phẩm `SqlSessionFactory`, không phải đối tượng `SqlSessionFactoryBean`.

Có thể hình dung cách lấy bean theo tên:

```java
SqlSessionFactory factory =
        context.getBean("sqlSessionFactory", SqlSessionFactory.class);

SqlSessionFactoryBean factoryBean =
        context.getBean("&sqlSessionFactory", SqlSessionFactoryBean.class);
```

Dấu `&` là cú pháp của Spring để lấy chính factory bean. Trong code nghiệp vụ, thường không cần truy cập trực tiếp factory bean.

### 4.3. Factory là hạ tầng dùng lại

Thông thường tạo một factory cho một cấu hình MyBatis gắn với datasource tương ứng và để Spring giữ bean đó. Không tạo lại `SqlSessionFactoryBean` trong mỗi request hoặc mỗi lần gọi mapper.

Mỗi lần xây factory phải nạp cấu hình, parse mapper và thiết lập các thành phần liên quan. Đặt thao tác đó trong đường xử lý request vừa tốn chi phí vừa làm vòng đời tài nguyên khó quản lý.

## 5. Nạp mapper XML đúng cách

Ví dụ cấu trúc tài nguyên:

```text
src/main/java/
  example/persistence/mapper/CustomerMapper.java
  example/persistence/model/Customer.java

src/main/resources/
  jdbc.properties
  mybatis/mapper/customer/CustomerMapper.xml
```

`setMapperLocations` nhận các `Resource` của Spring. Đường dẫn có tiền tố classpath giúp cấu hình hoạt động khi ứng dụng được đóng gói, thay vì phụ thuộc thư mục nguồn trên máy phát triển.

```java
resolver.getResources("classpath*:mybatis/mapper/**/*.xml");
```

`classpath*:` có thể tìm tài nguyên phù hợp trên nhiều vị trí classpath, hữu ích khi mapper nằm trong nhiều module hoặc dependency JAR. Tuy nhiên, một pattern quá rộng cũng có thể nạp nhầm hoặc nạp trùng mapper của module khác.

`@MapperScan` và `mapperLocations` giải quyết hai việc khác nhau:

| Cấu hình | Mục tiêu |
|---|---|
| `@MapperScan` | Tìm interface để đăng ký mapper proxy thành bean Spring |
| `setMapperLocations` | Nạp nội dung mapped statement từ mapper XML |

Quét được interface không chứng minh mọi statement XML đã được nạp. Ngược lại, nạp XML không tự bảo đảm ứng dụng đã đăng ký mapper proxy để tiêm vào service theo cách mong muốn.

Tránh vừa chỉ định cùng XML trong `<mappers>` của file cấu hình MyBatis vừa nạp lại qua nhiều đường tài nguyên khác nhau. Hãy chọn cách đăng ký rõ ràng và kiểm tra các mapped statement đã được tạo.

## 6. Ví dụ mapper và result mapping

### 6.1. Bean kết quả

```java
package example.persistence.model;

public class Customer {
    private long id;
    private String displayName;

    public long getId() {
        return id;
    }

    public void setId(long id) {
        this.id = id;
    }

    public String getDisplayName() {
        return displayName;
    }

    public void setDisplayName(String displayName) {
        this.displayName = displayName;
    }
}
```

### 6.2. Interface mapper

```java
package example.persistence.mapper;

import example.persistence.model.Customer;
import org.apache.ibatis.annotations.Param;

public interface CustomerMapper {
    Customer findById(@Param("id") long id);

    int rename(@Param("id") long id,
               @Param("displayName") String displayName);
}
```

### 6.3. Mapper XML

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="example.persistence.mapper.CustomerMapper">
    <select id="findById" resultType="Customer">
        SELECT id, display_name
        FROM customer_account
        WHERE id = #{id}
    </select>

    <update id="rename">
        UPDATE customer_account
        SET display_name = #{displayName}
        WHERE id = #{id}
    </update>
</mapper>
```

Các điểm liên kết cần đúng:

- Namespace là tên đầy đủ của interface `CustomerMapper`.
- ID statement khớp tên phương thức.
- `@Param` cung cấp tên tham số được dùng trong XML.
- `Customer` được đăng ký alias qua `setTypeAliasesPackage`.
- `mapUnderscoreToCamelCase=true` cho phép ánh xạ `display_name` sang `displayName` trong ví dụ đơn giản này.

Với ánh xạ phức tạp, nên khai báo `resultMap` thay vì kỳ vọng quy tắc tự động giải quyết mọi khác biệt tên hoặc quan hệ đối tượng.

Bảng minh họa có thể được chuẩn bị bởi công cụ migration của dự án:

```sql
CREATE TABLE customer_account (
    id BIGINT PRIMARY KEY,
    display_name VARCHAR(120) NOT NULL
);
```

Tạo `SqlSessionFactoryBean` không tự chạy migration hay tạo bảng. Schema phải được chuẩn bị theo vòng đời triển khai và kiểm thử của ứng dụng.

## 7. Để MyBatis tham gia giao dịch Spring

Hai bean quan trọng phải sử dụng cùng datasource tương ứng:

```java
factoryBean.setDataSource(dataSource);
```

```java
return new DataSourceTransactionManager(dataSource);
```

Nếu transaction manager quản lý một datasource còn factory dùng một datasource khác, `@Transactional` có thể không bao phủ các thao tác mapper như ứng dụng kỳ vọng. Với datasource có lớp proxy hoặc định tuyến, cần cấu hình nhất quán cả chuỗi truy cập tài nguyên, không chỉ so sánh URL kết nối.

MyBatis-Spring sử dụng hạ tầng giao dịch phù hợp với Spring; thông thường không cần tự thay transaction factory thành `JdbcTransactionFactory` trong cấu hình này. Việc đưa cấu hình transaction của MyBatis thuần vào ứng dụng Spring mà không hiểu vai trò của nó có thể làm sai cách tham gia giao dịch.

Service mẫu:

```java
package example.application;

import example.persistence.mapper.CustomerMapper;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class CustomerService {
    private final CustomerMapper customerMapper;

    public CustomerService(CustomerMapper customerMapper) {
        this.customerMapper = customerMapper;
    }

    @Transactional
    public void rename(long id, String displayName) {
        int affectedRows = customerMapper.rename(id, displayName);
        if (affectedRows != 1) {
            throw new IllegalStateException(
                    "Không cập nhật đúng một khách hàng");
        }
    }
}
```

Service phải được đăng ký vào Spring bằng component scan hoặc khai báo bean. Phương thức transactional cần được gọi qua cơ chế proxy của Spring để áp dụng hành vi giao dịch theo cấu hình; lời gọi nội bộ thông thường trong cùng đối tượng không tự đi qua proxy.

Với quy tắc mặc định, ngoại lệ runtime như `IllegalStateException` làm giao dịch rollback. Nếu nghiệp vụ dùng checked exception và cần rollback cho trường hợp đó, hãy cấu hình quy tắc rollback tương ứng thay vì giả định mọi loại ngoại lệ đều có cùng hành vi.

Không gọi `commit()`, `rollback()` hoặc `close()` thủ công trên `SqlSessionTemplate` hay session do tích hợp Spring quản lý. Hạ tầng Spring chịu trách nhiệm kết thúc giao dịch và giải phóng tài nguyên.

## 8. Dùng Configuration bằng Java hoặc dùng file XML

Ví dụ chính tạo cấu hình MyBatis bằng Java:

```java
org.apache.ibatis.session.Configuration configuration =
        new org.apache.ibatis.session.Configuration();
configuration.setMapUnderscoreToCamelCase(true);
factoryBean.setConfiguration(configuration);
```

Nếu dự án đã có file `mybatis-config.xml`, có thể thay đoạn đó bằng:

```java
factoryBean.setConfigLocation(
        new ClassPathResource("mybatis/mybatis-config.xml"));
```

Import tương ứng:

```java
import org.springframework.core.io.ClassPathResource;
```

File cấu hình tối thiểu:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE configuration
  PUBLIC "-//mybatis.org//DTD Config 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-config.dtd">
<configuration>
    <settings>
        <setting name="mapUnderscoreToCamelCase" value="true"/>
    </settings>
</configuration>
```

Không cấu hình đồng thời `setConfiguration` và `setConfigLocation` như hai nguồn cấu hình cạnh tranh. Chọn một cách làm nguồn thiết lập chính rồi đặt các thành phần tích hợp khác rõ ràng ở factory bean.

Trong tích hợp này, datasource được truyền từ Spring vào `SqlSessionFactoryBean`. Không nên giữ một khối `<environments>` với datasource riêng trong XML rồi kỳ vọng nó tự thay thế datasource Spring đã truyền. Hãy để XML tập trung vào thiết lập MyBatis và để Spring quản lý kết nối, giao dịch.

## 9. Cách khai báo trả trực tiếp SqlSessionFactory

Một kiểu Java configuration khác là dùng `SqlSessionFactoryBean` như đối tượng xây dựng cục bộ và trả sản phẩm:

```java
@Bean
public SqlSessionFactory sqlSessionFactory(DataSource dataSource)
        throws Exception {
    SqlSessionFactoryBean factoryBean = new SqlSessionFactoryBean();
    factoryBean.setDataSource(dataSource);
    factoryBean.setMapperLocations(
            new PathMatchingResourcePatternResolver()
                    .getResources("classpath*:mybatis/mapper/**/*.xml"));
    return factoryBean.getObject();
}
```

`getObject()` khởi tạo sản phẩm nếu cần. Đoạn này minh họa một lựa chọn thay thế, không đặt thêm vào cùng cấu hình chính vì sẽ tạo hai phương thức bean trùng mục đích.

Hai kiểu có điểm khác nhau về bean được đăng ký:

| Kiểu khai báo | Bean do Spring quản lý trực tiếp |
|---|---|
| Trả `SqlSessionFactoryBean` | Chính factory bean và sản phẩm theo hợp đồng `FactoryBean` |
| Trả `SqlSessionFactory` qua `getObject()` | Sản phẩm được trả từ phương thức; factory bean cục bộ không trở thành bean riêng |

Nếu cần sử dụng đầy đủ hành vi gắn với vòng đời Spring của chính `SqlSessionFactoryBean`, hãy để Spring quản lý nó như ở cấu hình chính. Trong cả hai cách, vẫn cần nạp đầy đủ các thiết lập và mapper mà dự án yêu cầu; đoạn rút gọn không thay thế toàn bộ cấu hình ở trên.

## 10. Mở rộng bằng alias, TypeHandler và plugin

Factory bean là nơi lắp các thành phần MyBatis trước khi factory được sử dụng. Ví dụ:

```java
factoryBean.setTypeAliasesPackage("example.persistence.model");
factoryBean.setTypeHandlersPackage("example.persistence.typehandler");
```

Hoặc truyền các TypeHandler và interceptor đã được Spring tạo, khi cần constructor injection hoặc cấu hình riêng:

```java
factoryBean.setTypeHandlers(customTypeHandler);
factoryBean.setPlugins(sqlInterceptor);
```

`customTypeHandler` phải triển khai hợp đồng `TypeHandler`, còn `sqlInterceptor` phải là `org.apache.ibatis.plugin.Interceptor`. Không phải mọi class có tên “interceptor” trong Spring đều là plugin MyBatis.

Cần tránh đăng ký cùng một thành phần nhiều lần bằng cả package scan và khai báo tường minh nếu điều đó tạo ghi đè hoặc hành vi khó theo dõi. Với type alias, cũng tránh hai class khác package có cùng alias trong phạm vi quét.

Các tùy chỉnh phải được thực hiện trước khi factory hoàn tất xây dựng. Không biến code nghiệp vụ thành nơi thay đổi cấu hình factory trong lúc nhiều request đang sử dụng nó.

## 11. Nhiều DataSource và nhiều factory

Khi có nhiều datasource, tham số chỉ mang kiểu `DataSource` có thể không đủ để Spring chọn đúng bean. Cần dùng tên và `@Qualifier`, đồng thời liên kết mapper scan với đúng template hoặc factory.

Ví dụ rút gọn cho một nhóm:

```java
@Bean("reportSqlSessionFactory")
public SqlSessionFactoryBean reportSqlSessionFactory(
        @Qualifier("reportDataSource") DataSource dataSource) {
    SqlSessionFactoryBean factoryBean = new SqlSessionFactoryBean();
    factoryBean.setDataSource(dataSource);
    return factoryBean;
}
```

```java
@Bean("reportSqlSessionTemplate")
public SqlSessionTemplate reportSqlSessionTemplate(
        @Qualifier("reportSqlSessionFactory") SqlSessionFactory factory) {
    return new SqlSessionTemplate(factory);
}
```

Nhóm mapper tương ứng được quét bằng cấu hình riêng:

```java
@MapperScan(
        basePackages = "example.report.mapper",
        sqlSessionTemplateRef = "reportSqlSessionTemplate")
```

Mỗi nhóm thực tế vẫn cần cấu hình mapper XML, thiết lập và transaction manager đúng với datasource của mình. `@Transactional` cũng phải chọn đúng transaction manager khi có nhiều bean quản lý giao dịch.

Không coi một `DataSourceTransactionManager` là cơ chế tự động commit nguyên tử cho nhiều datasource độc lập. Đó là vấn đề giao dịch nhiều tài nguyên cần được thiết kế riêng.

## 12. Kiểm tra cấu hình đã hoạt động

Kiểm tra khởi động cần xác nhận nhiều hơn việc bean được tạo thành công:

1. Context tạo được datasource và factory.
2. Factory đã nạp statement mà mapper cần.
3. Mapper proxy được đăng ký đúng.
4. Truy vấn thật ánh xạ đúng cột sang thuộc tính.
5. Một thao tác ghi tham gia đúng giao dịch Spring.

Ví dụ kiểm tra metadata trong một bài kiểm thử Spring/JUnit 5:

```java
@SpringJUnitConfig(classes = {
        DataSourceConfig.class,
        MyBatisConfig.class
})
class MyBatisConfigurationTest {
    @Autowired
    private DataSource dataSource;

    @Autowired
    private SqlSessionFactory sqlSessionFactory;

    @Autowired
    private CustomerMapper customerMapper;

    @Test
    void factoryUsesConfiguredDataSourceAndMapper() {
        assertSame(
                dataSource,
                sqlSessionFactory.getConfiguration()
                        .getEnvironment()
                        .getDataSource());

        assertTrue(sqlSessionFactory.getConfiguration().hasStatement(
                "example.persistence.mapper.CustomerMapper.findById"));

        assertNotNull(customerMapper);
    }
}
```

Các annotation dùng `org.springframework.test.context.junit.jupiter.SpringJUnitConfig`, `org.springframework.beans.factory.annotation.Autowired` và JUnit Jupiter. Phép so sánh cùng tham chiếu datasource phù hợp với cấu hình đơn giản trong bài; khi có proxy datasource, hãy kiểm tra quan hệ tài nguyên theo cấu hình tích hợp thực tế.

Kiểm thử metadata chưa chứng minh SQL tương thích schema hoặc giao dịch đúng. Nên có kiểm thử tích hợp với cơ sở dữ liệu đại diện: chuẩn bị một khách hàng, gọi mapper để kiểm tra `displayName`, rồi gọi service qua Spring và tạo ngoại lệ sau ghi để xác minh rollback bằng lần đọc độc lập.

## 13. Các lỗi thường gặp

| Biểu hiện | Nguyên nhân nên kiểm tra |
|---|---|
| Không tìm thấy bean `DataSource` | Chưa nạp cấu hình datasource hoặc thiếu auto-configuration tương ứng |
| Có nhiều bean `DataSource` phù hợp | Thiếu qualifier hoặc cấu hình lựa chọn mặc định không rõ |
| Không tìm thấy mapper bean | Sai package ở `@MapperScan` hoặc chưa nạp lớp cấu hình |
| `Invalid bound statement (not found)` | XML chưa nạp, namespace/ID sai hoặc mapper được gắn vào factory khác |
| Không tìm thấy type alias | Package alias chưa quét, alias sai hoặc model không nằm trên classpath |
| Statement đã tồn tại | Mapper bị nạp trùng hoặc định nghĩa trùng namespace/ID |
| Thuộc tính kết quả nhận `null` ngoài dự kiến | Tên cột và thuộc tính không khớp, thiếu resultMap hoặc thiết lập ánh xạ |
| `@Transactional` không rollback như mong đợi | Sai transaction manager/datasource, gọi không qua proxy hoặc quy tắc ngoại lệ chưa phù hợp |
| Chạy IDE được nhưng bản đóng gói lỗi mapper | Tài nguyên XML chưa được đưa vào artifact hoặc pattern classpath không đúng |
| Không kết nối được cơ sở dữ liệu | URL, tài khoản, driver, mạng hoặc quyền truy cập sai; không phải mọi lỗi đều do factory |

Khi lỗi xảy ra lúc tạo bean, hãy đọc nguyên nhân sâu nhất trong chuỗi ngoại lệ. Một lỗi XML có thể được bọc bên ngoài bằng lỗi tạo `sqlSessionFactory`; sửa tên bean sẽ không giải quyết lỗi XML bên trong.

## 14. Nguyên tắc áp dụng

- Dùng lại `DataSource` do Spring quản lý và gắn transaction manager tương ứng.
- Xây factory ở giai đoạn khởi động, không trong từng request.
- Tách rõ việc quét interface và nạp nội dung XML.
- Giữ namespace, ID statement, alias và tham số nhất quán.
- Chọn nguồn cấu hình MyBatis rõ ràng bằng Java hoặc file XML.
- Tiêm mapper hoặc `SqlSessionTemplate` vào code cần truy cập dữ liệu, để Spring quản lý giao dịch và tài nguyên.
- Kiểm tra cả metadata, truy vấn thực tế và rollback để xác nhận toàn bộ đường tích hợp.

Khi `DataSource`, factory, template và transaction manager được nối đúng, phần nghiệp vụ có thể tập trung vào mapper và SQL. `SqlSessionFactoryBean` là cầu nối xây dựng cấu hình đó một lần để các thao tác MyBatis hoạt động trong vòng đời quản lý của Spring.