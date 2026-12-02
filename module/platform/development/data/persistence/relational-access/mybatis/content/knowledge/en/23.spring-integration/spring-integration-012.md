# Cấu hình nhiều SqlSessionFactory và liên kết đúng Mapper

Khi ứng dụng truy cập nhiều cơ sở dữ liệu, mỗi nhóm mapper cần được liên kết với đúng `SqlSessionFactory`, datasource và transaction manager. Một cấu hình sai có thể gây lỗi không tìm thấy statement, nhưng cũng có thể chạy thành công trên nhầm cơ sở dữ liệu nếu schema tương tự nhau.

Bài này xây dựng hai nhóm độc lập: cơ sở dữ liệu đơn hàng và cơ sở dữ liệu báo cáo. Mục tiêu là làm rõ từng quan hệ bằng tên bean, phạm vi mapper scan, đường dẫn XML và ranh giới giao dịch, để việc thêm datasource không tạo phụ thuộc ngầm vào bean mặc định.

## 1. Một factory đại diện cho một cấu hình MyBatis

Cấu trúc mong muốn:

```text
example.orders.mapper
        |
        v
ordersSqlSessionTemplate
        |
        v
ordersSqlSessionFactory
        |
        v
ordersDataSource
        |
        v
Cơ sở dữ liệu đơn hàng

example.reporting.mapper
        |
        v
reportingSqlSessionTemplate
        |
        v
reportingSqlSessionFactory
        |
        v
reportingDataSource
        |
        v
Cơ sở dữ liệu báo cáo
```

Mỗi `SqlSessionFactory` có cấu hình MyBatis riêng: mapped statement, result map, type alias, plugin, thiết lập và các cache liên quan. Hai factory không tự chia sẻ registry chỉ vì chúng nằm trong cùng Spring context.

Quan hệ cần giữ nhất quán:

| Nhóm | Datasource | Factory | Template | Transaction manager |
|---|---|---|---|---|
| Đơn hàng | `ordersDataSource` | `ordersSqlSessionFactory` | `ordersSqlSessionTemplate` | `ordersTransactionManager` |
| Báo cáo | `reportingDataSource` | `reportingSqlSessionFactory` | `reportingSqlSessionTemplate` | `reportingTransactionManager` |

Không tái sử dụng một đối tượng `org.apache.ibatis.session.Configuration` có thể thay đổi cho cả hai factory. Nếu cấu hình bằng Java, hãy tạo đối tượng cấu hình riêng cho mỗi factory và áp dụng các thiết lập chung theo cách có kiểm soát.

## 2. Tách package và tài nguyên trước khi viết bean

Ví dụ cấu trúc:

```text
src/main/java/
  example/config/DataSourceConfig.java
  example/config/OrdersMyBatisConfig.java
  example/config/ReportingMyBatisConfig.java
  example/orders/mapper/OrderMapper.java
  example/reporting/mapper/SalesReportMapper.java

src/main/resources/
  jdbc.properties
  mybatis/orders/OrderMapper.xml
  mybatis/reporting/SalesReportMapper.xml
```

Hai nguyên tắc quan trọng:

- Package mapper của hai nhóm không chồng lấn phạm vi quét.
- Mỗi factory chỉ nạp XML của nhóm mình.

Chỉ tách package mà vẫn cho cả hai factory nạp `classpath*:mybatis/**/*.xml` có thể làm mỗi factory chứa statement của cả hai nhóm. Khi đó lỗi liên kết mapper dễ bị che khuất vì statement tồn tại nhưng SQL chạy trên datasource khác.

Ngược lại, chỉ tách XML mà dùng một mapper scan rộng không chỉ định factory/template có thể dẫn tới lựa chọn bean mơ hồ hoặc dùng nhầm nhóm.

## 3. Tạo hai DataSource có tên rõ ràng

Nếu hạ tầng của ứng dụng đã cung cấp các datasource, dùng lại chúng. Ví dụ sau minh họa cách tạo bằng HikariCP trong Spring thông thường:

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

    @Bean(name = "ordersDataSource", destroyMethod = "close")
    public HikariDataSource ordersDataSource(Environment environment) {
        return createDataSource(environment, "app.datasource.orders", "ordersPool");
    }

    @Bean(name = "reportingDataSource", destroyMethod = "close")
    public HikariDataSource reportingDataSource(Environment environment) {
        return createDataSource(
                environment, "app.datasource.reporting", "reportingPool");
    }

    private HikariDataSource createDataSource(
            Environment environment, String prefix, String poolName) {
        HikariDataSource dataSource = new HikariDataSource();
        dataSource.setPoolName(poolName);
        dataSource.setJdbcUrl(
                environment.getRequiredProperty(prefix + ".jdbc-url"));
        dataSource.setUsername(
                environment.getRequiredProperty(prefix + ".username"));
        dataSource.setPassword(
                environment.getRequiredProperty(prefix + ".password"));
        dataSource.setMaximumPoolSize(
                environment.getProperty(
                        prefix + ".maximum-pool-size", Integer.class, 10));
        return dataSource;
    }
}
```

Tài nguyên `jdbc.properties`:

```properties
app.datasource.orders.jdbc-url=jdbc:postgresql://localhost:5432/orders_db
app.datasource.orders.username=orders_app
app.datasource.orders.password=${ORDERS_DB_PASSWORD}
app.datasource.orders.maximum-pool-size=10

app.datasource.reporting.jdbc-url=jdbc:postgresql://localhost:5432/reporting_db
app.datasource.reporting.username=reporting_app
app.datasource.reporting.password=${REPORTING_DB_PASSWORD}
app.datasource.reporting.maximum-pool-size=5
```

Mật khẩu được cung cấp từ môi trường chạy. Dependency cần có JDBC driver và HikariCP tương ứng với bộ phiên bản của dự án.

Ví dụ gán thuộc tính bằng setter nên mối liên hệ giữa `jdbc-url` và `setJdbcUrl` được viết rõ. Nếu chuyển sang cơ chế bind cấu hình tự động, phải dùng đúng hợp đồng thuộc tính của lớp hoặc lớp cấu hình trung gian đang bind; không mặc định mọi `DataSource` đều có cùng tên thuộc tính URL.

Kích thước hai pool được tính riêng. Tổng kết nối mà ứng dụng có thể mở là tổng của các pool và còn nhân theo số instance, nên không sao chép một mức pool lớn cho mọi datasource mà không tính ngân sách kết nối.

## 4. Cấu hình factory và mapper của đơn hàng

```java
package example.config;

import java.io.IOException;
import javax.sql.DataSource;

import org.apache.ibatis.session.SqlSessionFactory;
import org.mybatis.spring.SqlSessionFactoryBean;
import org.mybatis.spring.SqlSessionTemplate;
import org.mybatis.spring.annotation.MapperScan;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.io.Resource;
import org.springframework.core.io.support.PathMatchingResourcePatternResolver;
import org.springframework.jdbc.datasource.DataSourceTransactionManager;
import org.springframework.transaction.PlatformTransactionManager;

@Configuration
@MapperScan(
        basePackages = "example.orders.mapper",
        sqlSessionTemplateRef = "ordersSqlSessionTemplate")
public class OrdersMyBatisConfig {

    @Bean("ordersSqlSessionFactory")
    public SqlSessionFactoryBean ordersSqlSessionFactory(
            @Qualifier("ordersDataSource") DataSource dataSource)
            throws IOException {
        SqlSessionFactoryBean factoryBean = new SqlSessionFactoryBean();
        factoryBean.setDataSource(dataSource);

        Resource[] mapperResources =
                new PathMatchingResourcePatternResolver()
                        .getResources("classpath*:mybatis/orders/**/*.xml");
        if (mapperResources.length == 0) {
            throw new IllegalStateException("Không tìm thấy mapper XML đơn hàng");
        }
        factoryBean.setMapperLocations(mapperResources);
        return factoryBean;
    }

    @Bean("ordersSqlSessionTemplate")
    public SqlSessionTemplate ordersSqlSessionTemplate(
            @Qualifier("ordersSqlSessionFactory") SqlSessionFactory factory) {
        return new SqlSessionTemplate(factory);
    }

    @Bean("ordersTransactionManager")
    public PlatformTransactionManager ordersTransactionManager(
            @Qualifier("ordersDataSource") DataSource dataSource) {
        return new DataSourceTransactionManager(dataSource);
    }
}
```

Mọi đầu vào có nhiều bean cùng kiểu đều được chọn bằng `@Qualifier`. Mapper scan dùng `sqlSessionTemplateRef` để liên kết nhóm interface với đúng template.

Factory bean có tên `ordersSqlSessionFactory`, nhưng khi tiêm theo tên đó và kiểu `SqlSessionFactory`, Spring cung cấp sản phẩm factory theo hợp đồng `FactoryBean`.

## 5. Cấu hình nhóm báo cáo

Nhóm thứ hai có cấu trúc tương tự nhưng không dùng lại datasource hoặc đường dẫn XML của nhóm thứ nhất:

```java
package example.config;

import java.io.IOException;
import javax.sql.DataSource;

import org.apache.ibatis.session.SqlSessionFactory;
import org.mybatis.spring.SqlSessionFactoryBean;
import org.mybatis.spring.SqlSessionTemplate;
import org.mybatis.spring.annotation.MapperScan;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.io.Resource;
import org.springframework.core.io.support.PathMatchingResourcePatternResolver;
import org.springframework.jdbc.datasource.DataSourceTransactionManager;
import org.springframework.transaction.PlatformTransactionManager;

@Configuration
@MapperScan(
        basePackages = "example.reporting.mapper",
        sqlSessionTemplateRef = "reportingSqlSessionTemplate")
public class ReportingMyBatisConfig {

    @Bean("reportingSqlSessionFactory")
    public SqlSessionFactoryBean reportingSqlSessionFactory(
            @Qualifier("reportingDataSource") DataSource dataSource)
            throws IOException {
        SqlSessionFactoryBean factoryBean = new SqlSessionFactoryBean();
        factoryBean.setDataSource(dataSource);

        Resource[] mapperResources =
                new PathMatchingResourcePatternResolver()
                        .getResources("classpath*:mybatis/reporting/**/*.xml");
        if (mapperResources.length == 0) {
            throw new IllegalStateException("Không tìm thấy mapper XML báo cáo");
        }
        factoryBean.setMapperLocations(mapperResources);
        return factoryBean;
    }

    @Bean("reportingSqlSessionTemplate")
    public SqlSessionTemplate reportingSqlSessionTemplate(
            @Qualifier("reportingSqlSessionFactory") SqlSessionFactory factory) {
        return new SqlSessionTemplate(factory);
    }

    @Bean("reportingTransactionManager")
    public PlatformTransactionManager reportingTransactionManager(
            @Qualifier("reportingDataSource") DataSource dataSource) {
        return new DataSourceTransactionManager(dataSource);
    }
}
```

Một lớp cấu hình gốc có thể nhập các nhóm:

```java
@Configuration
@EnableTransactionManagement
@Import({
        DataSourceConfig.class,
        OrdersMyBatisConfig.class,
        ReportingMyBatisConfig.class
})
public class PersistenceConfig {
}
```

Các annotation trên thuộc `org.springframework.context.annotation`, trừ `EnableTransactionManagement` thuộc `org.springframework.transaction.annotation`.

Nếu ứng dụng đã component scan các lớp cấu hình thì không bắt buộc có thêm lớp gốc theo đúng mẫu này. Điều cần bảo đảm là các cấu hình được nạp một cách rõ ràng, đồng thời không có một scanner rộng khác quét lại hai package mapper.

## 6. Mapper và XML phải khớp nhóm

### 6.1. Mapper đơn hàng

```java
package example.orders.mapper;

import org.apache.ibatis.annotations.Param;

public interface OrderMapper {
    String findStatus(@Param("id") long id);

    int changeStatus(@Param("id") long id,
                     @Param("status") String status);
}
```

Tài nguyên `mybatis/orders/OrderMapper.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="example.orders.mapper.OrderMapper">
    <select id="findStatus" resultType="java.lang.String">
        SELECT status
        FROM sales_order
        WHERE id = #{id}
    </select>

    <update id="changeStatus">
        UPDATE sales_order
        SET status = #{status}
        WHERE id = #{id}
    </update>
</mapper>
```

### 6.2. Mapper báo cáo

```java
package example.reporting.mapper;

import java.math.BigDecimal;
import java.time.LocalDate;
import org.apache.ibatis.annotations.Param;

public interface SalesReportMapper {
    BigDecimal totalForDay(@Param("day") LocalDate day);
}
```

Tài nguyên `mybatis/reporting/SalesReportMapper.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="example.reporting.mapper.SalesReportMapper">
    <select id="totalForDay" resultType="java.math.BigDecimal">
        SELECT COALESCE(SUM(amount), 0)
        FROM daily_sales
        WHERE business_day = #{day}
    </select>
</mapper>
```

Schema của mỗi cơ sở dữ liệu phải được chuẩn bị riêng. Ví dụ có thể dùng `sales_order(id BIGINT, status VARCHAR(...))` ở đơn hàng và `daily_sales(business_day DATE, amount DECIMAL(...))` ở báo cáo, cùng các khóa và ràng buộc do dự án quy định.

Nếu factory cần alias, TypeHandler hoặc plugin, cấu hình chúng cho đúng factory. Một alias đăng ký ở factory đơn hàng không tự xuất hiện ở factory báo cáo. Với TypeHandler hoặc plugin dùng chung, chỉ tái sử dụng instance khi thiết kế của thành phần đó cho phép; tránh trạng thái mutable gắn với riêng một datasource.

## 7. Chọn transaction manager ở service

Service đơn hàng:

```java
@Service
public class OrderService {
    private final OrderMapper orderMapper;

    public OrderService(OrderMapper orderMapper) {
        this.orderMapper = orderMapper;
    }

    @Transactional(transactionManager = "ordersTransactionManager")
    public void changeStatus(long id, String status) {
        int affectedRows = orderMapper.changeStatus(id, status);
        if (affectedRows != 1) {
            throw new IllegalStateException("Không cập nhật đúng một đơn hàng");
        }
    }
}
```

Service báo cáo:

```java
@Service
public class ReportingService {
    private final SalesReportMapper salesReportMapper;

    public ReportingService(SalesReportMapper salesReportMapper) {
        this.salesReportMapper = salesReportMapper;
    }

    @Transactional(
            transactionManager = "reportingTransactionManager",
            readOnly = true)
    public BigDecimal totalForDay(LocalDate day) {
        return salesReportMapper.totalForDay(day);
    }
}
```

Các service phải được đăng ký trong Spring và được gọi qua cơ chế proxy giao dịch phù hợp. Tên transaction manager cho thấy rõ datasource cần quản lý.

`@Transactional` dùng manager đơn hàng không tự quản lý một mapper gắn với datasource báo cáo. Việc gọi hai mapper trong cùng phương thức Java không tạo sẵn một giao dịch nguyên tử trên hai nguồn dữ liệu.

Nếu cần ghi hai datasource và cả hai phải cùng thành công hoặc cùng thất bại, phải chọn cơ chế giao dịch nhiều tài nguyên hoặc quy trình nhất quán khác theo yêu cầu. Hai `DataSourceTransactionManager` riêng không tự tạo ra cam kết đó.

`readOnly=true` cũng không tự biến một datasource thành nguồn chỉ đọc về mặt quyền truy cập. Nếu cần bảo vệ nguồn báo cáo, kết hợp thiết kế interface, tài khoản cơ sở dữ liệu và chính sách vận hành phù hợp.

## 8. sqlSessionFactoryRef hay sqlSessionTemplateRef?

Hai dạng mapper scan thường gặp:

```java
@MapperScan(
        basePackages = "example.orders.mapper",
        sqlSessionFactoryRef = "ordersSqlSessionFactory")
```

```java
@MapperScan(
        basePackages = "example.orders.mapper",
        sqlSessionTemplateRef = "ordersSqlSessionTemplate")
```

| Lựa chọn | Ý nghĩa |
|---|---|
| `sqlSessionFactoryRef` | Liên kết mapper với factory; hạ tầng tạo/sử dụng template phù hợp |
| `sqlSessionTemplateRef` | Dùng chính template được chỉ định |

Ví dụ chính chọn template để thể hiện đầy đủ chuỗi liên kết. Nếu template có executor type riêng như `BATCH`, việc chỉ định template cũng làm lựa chọn đó rõ ràng hơn.

Không khai báo hai scanner cho cùng package chỉ để cung cấp cả hai thuộc tính. Chọn một cách liên kết cho mỗi nhóm và kiểm tra nó xuyên suốt tới datasource.

## 9. Vì sao @Primary không thay thế liên kết rõ ràng?

`@Primary` giúp Spring chọn một bean khi có nhiều ứng viên cùng kiểu trong một số tình huống tiêm phụ thuộc. Nó không tự biết mapper nào thuộc cơ sở dữ liệu nào.

Ví dụ, nếu đặt factory đơn hàng là primary rồi một mapper báo cáo được quét mà không có tham chiếu rõ ràng, ứng dụng có thể chọn factory mặc định thay vì báo lỗi mơ hồ. Điều đó làm cấu hình sai khó phát hiện hơn.

Có thể dùng `@Primary` để biểu đạt mặc định có chủ đích cho các thành phần khác, nhưng vẫn nên liên kết từng nhóm mapper bằng ref và từng factory bằng qualifier. Tương tự, đừng dựa vào một transaction manager mặc định để bao phủ mọi service khi ứng dụng có nhiều datasource.

## 10. Trùng tên mapper bean và quét chồng lấn

Hai interface khác package nhưng cùng tên đơn giản, ví dụ:

```text
example.orders.mapper.CustomerMapper
example.reporting.mapper.CustomerMapper
```

có thể tạo tên bean mặc định trùng nhau. Tách package không tự giải quyết xung đột tên trong cùng Spring context.

Các cách xử lý gồm:

- Đặt tên interface thể hiện nhóm, chẳng hạn `OrdersCustomerMapper` và `ReportingCustomerMapper`.
- Đăng ký bằng `MapperFactoryBean` với tên bean tường minh.
- Dùng chiến lược sinh tên phù hợp nếu cơ chế scan và bộ phiên bản của dự án hỗ trợ, rồi kiểm thử tên bean thực tế.

Nếu dùng đăng ký tường minh cho một mapper, tránh để scanner đồng thời đăng ký lại mapper đó. Không bật ghi đè bean chỉ để che xung đột mà chưa xác định bean cuối cùng dùng factory nào.

## 11. Trường hợp dùng cùng interface cho hai factory

Trong một số hệ thống, hai cơ sở dữ liệu có schema tương thích và cần dùng cùng interface với hai cấu hình. Khi đó đăng ký tường minh thường làm lựa chọn rõ hơn:

```java
@Bean("primaryCustomerMapper")
public MapperFactoryBean<CustomerMapper> primaryCustomerMapper(
        @Qualifier("ordersSqlSessionTemplate") SqlSessionTemplate template) {
    MapperFactoryBean<CustomerMapper> factoryBean =
            new MapperFactoryBean<>(CustomerMapper.class);
    factoryBean.setSqlSessionTemplate(template);
    return factoryBean;
}
```

```java
@Bean("reportCustomerMapper")
public MapperFactoryBean<CustomerMapper> reportCustomerMapper(
        @Qualifier("reportingSqlSessionTemplate") SqlSessionTemplate template) {
    MapperFactoryBean<CustomerMapper> factoryBean =
            new MapperFactoryBean<>(CustomerMapper.class);
    factoryBean.setSqlSessionTemplate(template);
    return factoryBean;
}
```

`MapperFactoryBean` thuộc `org.mybatis.spring.mapper`. Mỗi factory vẫn phải có mapped statement phù hợp với interface đó. Service cần qualifier để chọn đúng bean:

```java
public CustomerService(
        @Qualifier("primaryCustomerMapper") CustomerMapper customerMapper) {
    this.customerMapper = customerMapper;
}
```

Đây là tình huống có chủ đích, khác với vô tình nạp mọi mapper vào cả hai factory. Không sửa datasource hoặc factory của một singleton mapper theo từng request để chuyển nguồn; hãy chọn đúng bean hoặc thiết kế một cơ chế định tuyến riêng nếu đó là yêu cầu thực tế.

## 12. Cache không được chia sẻ tự động giữa các factory

Mỗi factory có cấu hình và hạ tầng cache riêng. Cùng namespace và cùng XML trong hai factory không có nghĩa chúng mặc định chia sẻ một vùng cache trong bộ nhớ.

Các hệ quả cần nhớ:

- Cache cục bộ thuộc session của factory tương ứng.
- Vô hiệu hóa cache cấp hai ở factory A không tự phát tín hiệu tới factory B.
- Nếu hai datasource thực sự trỏ vào cùng tập dữ liệu, một bên ghi có thể làm bên kia đọc kết quả cũ từ cache.
- Nếu báo cáo được đồng bộ từ dữ liệu đơn hàng, độ trễ pipeline là một nguồn dữ liệu cũ khác, không phải chỉ do cache.

Cần phân biệt cấu hình liên kết đúng với yêu cầu dữ liệu mới. Mapper có thể đi đúng database mà vẫn đọc snapshot hoặc dữ liệu báo cáo chưa được cập nhật theo thiết kế.

## 13. Kiểm tra cấu hình bằng quan hệ bean

Một kiểm tra ban đầu có thể xác nhận template dùng đúng factory:

```java
assertSame(
        ordersSqlSessionFactory,
        ordersSqlSessionTemplate.getSqlSessionFactory());

assertSame(
        reportingSqlSessionFactory,
        reportingSqlSessionTemplate.getSqlSessionFactory());
```

Với datasource đơn giản như ví dụ:

```java
assertSame(
        ordersDataSource,
        ordersSqlSessionFactory.getConfiguration()
                .getEnvironment()
                .getDataSource());
```

Các assertion là của JUnit Jupiter. Nếu datasource có proxy/định tuyến, kiểm tra phải phù hợp với chuỗi tài nguyên thực tế thay vì mặc định đối tượng ngoài cùng luôn là cùng tham chiếu với mọi lớp bên trong.

Có thể kiểm tra phạm vi statement:

```java
assertTrue(ordersSqlSessionFactory.getConfiguration().hasStatement(
        "example.orders.mapper.OrderMapper.findStatus"));

assertFalse(ordersSqlSessionFactory.getConfiguration().hasStatement(
        "example.reporting.mapper.SalesReportMapper.totalForDay"));
```

Trong thiết kế tách biệt của bài, factory đơn hàng không nên chứa statement báo cáo. Điều kiện phủ định này giúp phát hiện pattern XML quá rộng hoặc cấu hình nạp chéo.

Tuy nhiên, kiểm tra metadata chưa đủ để chứng minh mapper bean được gắn đúng. MyBatis có thể đăng ký interface vào một cấu hình theo đường khởi tạo mapper; nếu SQL được cung cấp bằng annotation và chạy được ở cả hai database, lỗi có thể không xuất hiện ở giai đoạn startup.

## 14. Kiểm thử tích hợp để phát hiện nhầm nguồn

Nên kiểm thử với hai cơ sở dữ liệu hoặc hai nguồn thử nghiệm thực sự khác nhau, không chỉ hai tên bean trỏ về cùng một database rỗng.

Một cách hiệu quả là chuẩn bị dữ liệu phân biệt rõ:

1. Database đơn hàng có đơn hàng 10 với trạng thái `CREATED`.
2. Database báo cáo có dữ liệu doanh số cố định cho một ngày.
3. Gọi `OrderMapper` và `SalesReportMapper` qua Spring.
4. Xác minh giá trị nhận đúng theo nguồn dự kiến.
5. Kiểm tra giao dịch ghi ở đơn hàng bằng một lỗi sau cập nhật và đọc lại độc lập sau rollback.

Nếu hai nguồn có schema giống nhau, đặt một hàng kiểm tra cùng ID nhưng giá trị khác nhau ở mỗi nguồn. Khi mapper bị gắn nhầm factory, truy vấn vẫn thành công nhưng giá trị kiểm tra sẽ phát hiện nguồn sai.

Các trường hợp nên có trong ma trận kiểm tra:

| Trường hợp | Điều cần xác minh |
|---|---|
| Hai factory khởi tạo | Mỗi factory có datasource và statement đúng nhóm |
| Mapper đọc dữ liệu | Giá trị đến từ đúng nguồn, không chỉ là truy vấn không lỗi |
| Mapper ghi dữ liệu | Chỉ nguồn dự kiến bị thay đổi |
| Rollback ở service đơn hàng | Transaction manager đơn hàng bao phủ mapper tương ứng |
| Thiếu qualifier | Có kiểm tra để tránh phụ thuộc ngầm vào bean mặc định |
| Mapper trùng tên đơn giản | Tên bean được giải quyết có chủ đích |
| Nạp chéo XML | Kiểm tra statement ngoài nhóm không xuất hiện khi không được phép |
| Bản đóng gói | Tài nguyên của cả hai nhóm đều có trên classpath đúng vị trí |

Đừng dùng một datasource in-memory duy nhất cho cả hai tên bean rồi kết luận cấu hình nhiều nguồn đã đúng. Cách đó có thể che mọi lỗi định tuyến mà bài kiểm thử cần phát hiện.

## 15. Các lỗi thường gặp

| Biểu hiện | Nguyên nhân nên kiểm tra |
|---|---|
| `NoUniqueBeanDefinitionException` | Thiếu qualifier hoặc lựa chọn bean mặc định không rõ |
| `Invalid bound statement (not found)` | Mapper dùng nhầm factory hoặc XML chưa được nạp vào factory đó |
| Không tìm thấy bảng | SQL đang chạy ở database/schema khác hoặc migration chưa chạy đúng nguồn |
| Truy vấn chạy được nhưng dữ liệu sai | Hai nguồn có schema giống nhau và mapper liên kết nhầm |
| Chỉ một nguồn rollback | Transaction manager chỉ quản lý tài nguyên của nó |
| Trùng mapped statement | XML bị nạp lặp trong cùng cấu hình |
| Trùng mapper bean | Hai scanner chồng phạm vi hoặc interface cùng tên mặc định |
| Một alias dùng được ở nhóm này nhưng lỗi ở nhóm khác | Alias/TypeHandler chưa được cấu hình cho factory còn lại |
| Tăng datasource làm vượt kết nối DB | Chưa tính tổng số pool và số instance |

Khi chẩn đoán, theo dõi đầy đủ chuỗi mapper → template → factory → datasource → nguồn dữ liệu thực tế. Chỉ nhìn tên phương thức hoặc tên package không chứng minh SQL đang tới đúng database.

## 16. Nguyên tắc giữ cấu hình dễ bảo trì

Đặt tên bean theo cùng một quy tắc cho từng nhóm; tách phạm vi mapper và XML ngay từ cấu trúc dự án; dùng qualifier tại mọi đầu vào có nhiều ứng viên. Ở service, chỉ rõ transaction manager khi cần giao dịch trên một datasource cụ thể.

Mỗi nhóm nên có kiểm thử xác nhận nguồn dữ liệu thật và rollback, bên cạnh kiểm tra bean khởi tạo. Khi thêm một factory mới, hãy bổ sung toàn bộ chuỗi liên kết thay vì chỉ thêm datasource rồi dựa vào các mặc định đang có. Cách tổ chức này giúp ứng dụng mở rộng số nguồn dữ liệu mà vẫn giữ hành vi MyBatis rõ ràng và kiểm chứng được.