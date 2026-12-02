# Đăng ký tường minh với MapperFactoryBean

`MapperFactoryBean` là thành phần của MyBatis-Spring dùng để đăng ký một mapper interface thành bean Spring một cách tường minh. Thay vì quét cả package, ứng dụng chỉ rõ interface nào cần tạo proxy và proxy đó sử dụng `SqlSessionFactory` hoặc `SqlSessionTemplate` nào.

Cách này phù hợp khi số mapper nhỏ, cần kiểm soát danh sách mapper, đang duy trì cấu hình XML hoặc có nhiều datasource và muốn thể hiện quan hệ từng mapper với hạ tầng truy cập dữ liệu. Sau khi đăng ký, service vẫn tiêm interface mapper như thông thường; không cần tự viết class triển khai các phương thức SQL.

## 1. MapperFactoryBean tạo ra đối tượng gì?

Giả sử có interface:

```java
public interface CustomerMapper {
    String findDisplayNameById(long id);
}
```

Không thể dùng `new CustomerMapper()` vì đây là interface. MyBatis tạo proxy để chuyển lời gọi phương thức thành lời gọi mapped statement. `MapperFactoryBean` đưa proxy đó vào vòng đời quản lý bean của Spring.

```text
MapperFactoryBean<CustomerMapper>
            |
            | tạo/cung cấp sản phẩm
            v
Proxy triển khai CustomerMapper
            |
            v
SqlSessionTemplate
            |
            v
SqlSessionFactory -> DataSource -> Cơ sở dữ liệu
```

Ba khái niệm dễ nhầm:

| Thành phần | Sản phẩm hoặc vai trò |
|---|---|
| `SqlSessionFactoryBean` | Xây dựng `SqlSessionFactory` |
| `MapperFactoryBean<T>` | Cung cấp proxy triển khai interface mapper `T` |
| `SqlSessionTemplate` | Thực hiện thao tác session phù hợp với tích hợp Spring |

`MapperFactoryBean` không tự tạo datasource, không tự tạo bảng và không tự suy ra SQL từ tên phương thức. SQL phải được khai báo bằng mapper XML hoặc annotation MyBatis tương ứng.

## 2. Khi nào chọn đăng ký tường minh?

| Tình huống | Lợi ích |
|---|---|
| Chỉ có vài mapper | Thấy ngay danh sách bean truy cập dữ liệu |
| Module chỉ cho phép một tập mapper cụ thể | Không đăng ký nhầm interface khác trong package |
| Nhiều datasource/factory | Thể hiện trực tiếp mapper dùng template nào |
| Dự án cấu hình Spring XML | Không cần thay toàn bộ cách cấu hình chỉ để thêm mapper |
| Kiểm thử một phần tầng persistence | Chọn đúng mapper cần đưa vào context |

Khi có hàng trăm mapper có cùng quy tắc liên kết, `@MapperScan` thường giảm cấu hình lặp. Hai cách đều dựa trên hạ tầng tạo mapper proxy; khác biệt chính là cách khai báo những interface được đăng ký.

Không đăng ký tường minh rồi đồng thời quét trùng cùng interface với cùng tên bean. Điều đó có thể gây xung đột, ghi đè hoặc khiến quan hệ giữa mapper và factory không còn rõ ràng.

## 3. Điều kiện trước khi tạo bean

Ứng dụng cần:

- Các dependency MyBatis, MyBatis-Spring và Spring tương thích với bộ phiên bản của dự án.
- Một `DataSource` được Spring quản lý.
- Một `SqlSessionFactory` được tạo từ datasource đó.
- Một nguồn mapped statement hợp lệ: mapper XML hoặc annotation.
- Transaction manager phù hợp nếu mapper tham gia giao dịch Spring.

Bài này dùng cấu hình Java trước, sau đó trình bày cách tương ứng bằng XML. Ví dụ giả định bean `DataSource` đã tồn tại; ứng dụng có thể cung cấp nó từ pool kết nối, cấu hình riêng hoặc hạ tầng tự cấu hình đang sử dụng.

## 4. Khai báo interface và SQL

### 4.1. Mapper interface

```java
package example.persistence.mapper;

import org.apache.ibatis.annotations.Param;

public interface CustomerMapper {
    String findDisplayNameById(@Param("id") long id);

    int rename(@Param("id") long id,
               @Param("displayName") String displayName);
}
```

Interface không cần `@Component` hoặc `@Repository` để cấu hình `MapperFactoryBean` hoạt động. Bean sẽ được đăng ký bằng phương thức `@Bean` ở bước tiếp theo.

`@Mapper` cũng không phải điều kiện bắt buộc trong cách đăng ký này. Việc đánh dấu interface và việc đăng ký bean là hai vấn đề khác nhau; ở đây ứng dụng trực tiếp chỉ định interface cho factory bean.

### 4.2. Mapper XML

Đặt tài nguyên ở:

```text
src/main/resources/mybatis/mapper/CustomerMapper.xml
```

Nội dung:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="example.persistence.mapper.CustomerMapper">
    <select id="findDisplayNameById"
            resultType="java.lang.String">
        SELECT display_name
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

Namespace phải khớp tên đầy đủ của interface; ID statement phải khớp phương thức tương ứng. Tên tham số trong XML được cung cấp bởi `@Param`.

Bảng minh họa:

```sql
CREATE TABLE customer_account (
    id BIGINT PRIMARY KEY,
    display_name VARCHAR(120) NOT NULL
);

INSERT INTO customer_account(id, display_name)
VALUES (10, 'Nguyen An');
```

Schema cần được chuẩn bị bằng migration hoặc cơ chế kiểm thử của dự án. Tạo mapper bean không tự chạy các câu SQL tạo bảng này.

## 5. Cấu hình Java đầy đủ

Ví dụ dưới đây tạo factory, template, transaction manager và đăng ký đúng một mapper. Không dùng `@MapperScan` cho package này.

```java
package example.config;

import java.io.IOException;
import javax.sql.DataSource;

import example.persistence.mapper.CustomerMapper;
import org.apache.ibatis.session.SqlSessionFactory;
import org.mybatis.spring.SqlSessionFactoryBean;
import org.mybatis.spring.SqlSessionTemplate;
import org.mybatis.spring.mapper.MapperFactoryBean;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.io.Resource;
import org.springframework.core.io.support.PathMatchingResourcePatternResolver;
import org.springframework.jdbc.datasource.DataSourceTransactionManager;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.annotation.EnableTransactionManagement;

@Configuration
@EnableTransactionManagement
public class PersistenceConfig {

    @Bean
    public SqlSessionFactoryBean sqlSessionFactory(DataSource dataSource)
            throws IOException {
        SqlSessionFactoryBean factoryBean = new SqlSessionFactoryBean();
        factoryBean.setDataSource(dataSource);

        Resource[] mapperResources =
                new PathMatchingResourcePatternResolver()
                        .getResources("classpath*:mybatis/mapper/CustomerMapper.xml");

        if (mapperResources.length == 0) {
            throw new IllegalStateException("Không tìm thấy CustomerMapper.xml");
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
    public MapperFactoryBean<CustomerMapper> customerMapper(
            SqlSessionTemplate sqlSessionTemplate) {
        MapperFactoryBean<CustomerMapper> factoryBean =
                new MapperFactoryBean<>(CustomerMapper.class);
        factoryBean.setSqlSessionTemplate(sqlSessionTemplate);
        return factoryBean;
    }

    @Bean
    public PlatformTransactionManager transactionManager(
            DataSource dataSource) {
        return new DataSourceTransactionManager(dataSource);
    }
}
```

### 5.1. Phương thức @Bean trả factory bean

Phương thức `customerMapper` trả `MapperFactoryBean<CustomerMapper>`, để Spring quản lý vòng đời của thành phần này. Khi service yêu cầu `CustomerMapper`, Spring cung cấp sản phẩm của factory bean: proxy mapper.

Không cần gọi `getObject()` thủ công trong phương thức trên. Việc để Spring khởi tạo factory bean giúp các bước kiểm tra cấu hình và đăng ký mapper diễn ra theo vòng đời phù hợp.

Tên bean mặc định là tên phương thức, tức `customerMapper`. Có thể đổi tên tường minh:

```java
@Bean("customerReadMapper")
public MapperFactoryBean<CustomerMapper> customerReadMapper(
        SqlSessionTemplate template) {
    MapperFactoryBean<CustomerMapper> factoryBean =
            new MapperFactoryBean<>(CustomerMapper.class);
    factoryBean.setSqlSessionTemplate(template);
    return factoryBean;
}
```

Đây là ví dụ thay thế về tên bean, không cần thêm một bean thứ hai chỉ để áp dụng tên mới.

### 5.2. Tại sao liên kết qua SqlSessionTemplate?

`SqlSessionTemplate` tích hợp thao tác MyBatis với quản lý giao dịch và tài nguyên của Spring. Mapper proxy dùng template để lấy session phù hợp với ngữ cảnh thực thi, thay vì giữ cố định một session tự mở cho toàn bộ vòng đời ứng dụng.

Có thể tiêm mapper bean vào singleton service. Điều đó không có nghĩa một `DefaultSqlSession` được dùng chung tùy ý giữa mọi luồng. Template điều phối session theo hạ tầng Spring; code nghiệp vụ vẫn phải tự quản lý tính an toàn của dữ liệu mutable và trạng thái riêng của service.

### 5.3. Có thể dùng setter thay constructor

Hai cách sau có cùng mục đích chỉ định interface:

```java
MapperFactoryBean<CustomerMapper> factoryBean =
        new MapperFactoryBean<>(CustomerMapper.class);
```

```java
MapperFactoryBean<CustomerMapper> factoryBean =
        new MapperFactoryBean<>();
factoryBean.setMapperInterface(CustomerMapper.class);
```

Dùng constructor thường làm đầu vào bắt buộc dễ nhìn hơn. Khi dùng XML, thuộc tính `mapperInterface` tương ứng thường được khai báo bằng setter.

## 6. Liên kết trực tiếp với SqlSessionFactory

Nếu không cần chọn một template đã cấu hình riêng, có thể cung cấp factory:

```java
@Bean
public MapperFactoryBean<CustomerMapper> customerMapper(
        SqlSessionFactory sqlSessionFactory) {
    MapperFactoryBean<CustomerMapper> factoryBean =
            new MapperFactoryBean<>(CustomerMapper.class);
    factoryBean.setSqlSessionFactory(sqlSessionFactory);
    return factoryBean;
}
```

Hạ tầng hỗ trợ của MyBatis-Spring sử dụng một `SqlSessionTemplate` tương ứng khi cấu hình theo cách này. Đây vẫn là mapper tích hợp Spring, không phải mapper lấy từ một session tự mở rồi giữ mãi.

Hai lựa chọn nên được thể hiện rõ:

| Đầu vào | Khi phù hợp |
|---|---|
| `setSqlSessionTemplate(...)` | Muốn dùng đúng template đã được cấu hình hoặc chọn riêng |
| `setSqlSessionFactory(...)` | Muốn liên kết mapper với factory, không cần template riêng ở điểm khai báo |

Chọn một cách làm nguồn liên kết rõ ràng cho mapper, tránh đặt cả hai chỉ để “chắc chắn”. Đặc biệt, nếu có template dùng executor type hoặc tùy chỉnh riêng, cung cấp chính template đó sẽ thể hiện ý định tốt hơn.

Đoạn này thay thế phương thức `customerMapper` trong cấu hình chính; không khai báo thêm một bean trùng tên.

## 7. Đăng ký tường minh bằng Spring XML

Với dự án sử dụng Spring XML, cấu hình tương ứng có thể viết như sau. Ví dụ giả định bean `dataSource` đã được khai báo trong context này hoặc context liên quan.

```xml
<?xml version="1.0" encoding="UTF-8"?>
<beans xmlns="http://www.springframework.org/schema/beans"
       xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
       xmlns:tx="http://www.springframework.org/schema/tx"
       xsi:schemaLocation="
         http://www.springframework.org/schema/beans
         https://www.springframework.org/schema/beans/spring-beans.xsd
         http://www.springframework.org/schema/tx
         https://www.springframework.org/schema/tx/spring-tx.xsd">

    <bean id="sqlSessionFactory"
          class="org.mybatis.spring.SqlSessionFactoryBean">
        <property name="dataSource" ref="dataSource"/>
        <property name="mapperLocations"
                  value="classpath*:mybatis/mapper/CustomerMapper.xml"/>
    </bean>

    <bean id="sqlSessionTemplate"
          class="org.mybatis.spring.SqlSessionTemplate">
        <constructor-arg ref="sqlSessionFactory"/>
    </bean>

    <bean id="customerMapper"
          class="org.mybatis.spring.mapper.MapperFactoryBean">
        <property name="mapperInterface"
                  value="example.persistence.mapper.CustomerMapper"/>
        <property name="sqlSessionTemplate" ref="sqlSessionTemplate"/>
    </bean>

    <bean id="transactionManager"
          class="org.springframework.jdbc.datasource.DataSourceTransactionManager">
        <constructor-arg ref="dataSource"/>
    </bean>

    <tx:annotation-driven transaction-manager="transactionManager"/>
</beans>
```

Spring chuyển giá trị tên class ở `mapperInterface` sang kiểu `Class` phù hợp. Giá trị này là interface Java, không phải đường dẫn XML hoặc namespace tùy ý không tồn tại dưới dạng interface.

Nếu chọn liên kết qua factory, thay thuộc tính `sqlSessionTemplate` bằng:

```xml
<property name="sqlSessionFactory" ref="sqlSessionFactory"/>
```

Không cần thay đổi interface mapper hoặc service khi chuyển cách khai báo bean giữa Java và XML. Hãy dùng một cấu hình sở hữu rõ ràng để tránh cùng mapper bị đăng ký từ cả hai nguồn.

## 8. Tiêm mapper vào service và quản lý giao dịch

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
    public String renameAndRead(long id, String displayName) {
        int affectedRows = customerMapper.rename(id, displayName);
        if (affectedRows != 1) {
            throw new IllegalStateException("Không cập nhật đúng một khách hàng");
        }
        return customerMapper.findDisplayNameById(id);
    }
}
```

Service cần được Spring đăng ký bằng component scan hoặc khai báo bean. Đăng ký mapper không tự quét hoặc tạo mọi service sử dụng nó.

Khi phương thức được gọi qua proxy giao dịch và cấu hình datasource/transaction manager đúng, các thao tác mapper tham gia giao dịch Spring tương ứng. Với quy tắc mặc định, `IllegalStateException` là runtime exception nên làm rollback.

Không tự gọi `commit`, `rollback` hoặc `close` trên session do tích hợp Spring quản lý. Ngoài ra, lời gọi nội bộ trong cùng service thường không đi qua proxy để tạo thêm hành vi `@Transactional` theo kiểu proxy mặc định.

`MapperFactoryBean` cũng không có nghĩa mỗi phương thức mapper tự tạo một giao dịch bao trùm toàn bộ nghiệp vụ. Ranh giới giao dịch nhiều thao tác thường được đặt ở service.

## 9. Interface được đăng ký vào cấu hình MyBatis thế nào?

Ngoài việc trở thành bean Spring, interface còn phải được MyBatis biết đến. Theo hành vi mặc định, `MapperFactoryBean` có thể thêm mapper interface vào cấu hình nếu nó chưa được đăng ký. Thuộc tính liên quan là `addToConfig`, mặc định `true`.

```java
factoryBean.setAddToConfig(true);
```

Thông thường không cần đặt lại giá trị mặc định này.

Nếu cấu hình:

```java
factoryBean.setAddToConfig(false);
```

ứng dụng phải bảo đảm interface đã được đăng ký vào cấu hình MyBatis bằng con đường phù hợp. Nếu chưa, việc tạo hoặc sử dụng mapper có thể lỗi vì MyBatis không biết interface đó.

Không dùng `addToConfig=false` như một cách “tắt kiểm tra cho chạy nhanh hơn”. Đây là lựa chọn về trách nhiệm đăng ký mapper, không phải nút sửa lỗi thiếu SQL.

### 9.1. Đăng ký interface không tạo SQL từ tên phương thức

Một interface được MyBatis biết đến nhưng không có statement cho phương thức vẫn có thể gây lỗi khi phương thức đó được gọi. Cần kiểm tra cả hai:

```java
configuration.hasMapper(CustomerMapper.class);
```

```java
configuration.hasStatement(
        "example.persistence.mapper.CustomerMapper.findDisplayNameById");
```

Điều kiện đầu không thay thế điều kiện sau.

### 9.2. XML theo vị trí quy ước

Trong quá trình đăng ký mapper, MyBatis có thể tìm XML theo vị trí quy ước trùng đường dẫn package của interface. Ví dụ interface `example.persistence.mapper.CustomerMapper` có tài nguyên tương ứng `example/persistence/mapper/CustomerMapper.xml` trên classpath.

Tuy nhiên, XML ở thư mục tùy chọn như `mybatis/mapper/CustomerMapper.xml` cần được nạp bằng cấu hình thích hợp, như `setMapperLocations` trong ví dụ. Không mặc định `MapperFactoryBean` sẽ quét mọi file XML trong tài nguyên của dự án.

## 10. Nhiều factory và chọn đúng mapper

Giả sử ứng dụng có một datasource nghiệp vụ và một datasource báo cáo. Việc đăng ký tường minh cho thấy mapper nào sử dụng template nào:

```java
@Bean("businessCustomerMapper")
public MapperFactoryBean<CustomerMapper> businessCustomerMapper(
        @Qualifier("businessSqlSessionTemplate") SqlSessionTemplate template) {
    MapperFactoryBean<CustomerMapper> factoryBean =
            new MapperFactoryBean<>(CustomerMapper.class);
    factoryBean.setSqlSessionTemplate(template);
    return factoryBean;
}
```

```java
@Bean("reportCustomerMapper")
public MapperFactoryBean<CustomerMapper> reportCustomerMapper(
        @Qualifier("reportSqlSessionTemplate") SqlSessionTemplate template) {
    MapperFactoryBean<CustomerMapper> factoryBean =
            new MapperFactoryBean<>(CustomerMapper.class);
    factoryBean.setSqlSessionTemplate(template);
    return factoryBean;
}
```

`@Qualifier` nằm trong `org.springframework.beans.factory.annotation`. Mỗi template và factory thực tế phải được cấu hình trước, với mapped statement phù hợp trong chính cấu hình MyBatis của nó.

Khi tiêm theo cùng một interface, cần chọn bean:

```java
public CustomerService(
        @Qualifier("businessCustomerMapper") CustomerMapper customerMapper) {
    this.customerMapper = customerMapper;
}
```

Đây là ví dụ về lựa chọn bean; trong dự án thực tế, các mapper đọc/ghi thường có thể được tách interface để thể hiện quyền thao tác rõ hơn. Chỉ đổi tên bean không tự ngăn một mapper có phương thức ghi truy cập datasource báo cáo.

Ranh giới giao dịch cũng phải chọn transaction manager tương ứng. Một mapper được gắn đúng template không tự làm một transaction manager của datasource khác quản lý nó.

## 11. FactoryBean và sản phẩm trong ApplicationContext

Có thể kiểm tra cơ chế `FactoryBean` bằng cách lấy bean:

```java
CustomerMapper mapper =
        context.getBean("customerMapper", CustomerMapper.class);

MapperFactoryBean<?> factoryBean =
        context.getBean("&customerMapper", MapperFactoryBean.class);
```

- `customerMapper` trả sản phẩm mapper proxy.
- `&customerMapper` trả chính đối tượng factory bean.

Trong service, tiêm `CustomerMapper` là đủ. Không tiêm `MapperFactoryBean` rồi gọi `getObject()` cho từng lần truy vấn.

Factory bean công bố sản phẩm singleton theo hợp đồng của nó trong Spring. Điều đó giúp tái sử dụng mapper proxy, còn session thực tế được template điều phối. Không suy ra rằng tất cả kết quả trả về từ mapper đều bất biến hoặc an toàn để nhiều luồng cùng sửa.

## 12. Kiểm tra cấu hình

Một kiểm tra ban đầu có thể xác nhận:

```java
CustomerMapper mapper = context.getBean(CustomerMapper.class);
SqlSessionFactory factory = context.getBean(SqlSessionFactory.class);

if (!factory.getConfiguration().hasMapper(CustomerMapper.class)) {
    throw new IllegalStateException("Mapper chưa có trong cấu hình MyBatis");
}

if (!factory.getConfiguration().hasStatement(
        "example.persistence.mapper.CustomerMapper.findDisplayNameById")) {
    throw new IllegalStateException("Chưa nạp statement đọc khách hàng");
}
```

Việc lấy được bean và có statement chỉ xác nhận một phần cấu hình. Kiểm thử tích hợp nên dùng schema và dữ liệu đại diện để xác nhận:

1. Gọi `findDisplayNameById(10)` trả tên đã chuẩn bị.
2. Gọi service qua Spring để cập nhật và đọc lại trong giao dịch.
3. Tạo ngoại lệ sau một lệnh ghi để kiểm tra rollback.
4. Dùng một lần đọc độc lập sau khi giao dịch kết thúc để kiểm tra trạng thái thật.

Với nhiều factory, kiểm tra trên đúng factory mà mapper được liên kết, đồng thời kiểm tra datasource thực sự được truy cập. Một test chỉ nhìn thấy statement trong factory mặc định có thể bỏ sót việc mapper nghiệp vụ đang dùng factory khác.

Không dùng mock mapper để kết luận `MapperFactoryBean` và mapper XML đã hoạt động. Mock hữu ích cho kiểm thử service, nhưng bỏ qua chính phần tích hợp cần xác nhận ở đây.

## 13. Các lỗi thường gặp

| Biểu hiện | Hướng kiểm tra |
|---|---|
| Không tìm thấy bean mapper | Lớp cấu hình chưa được nạp hoặc bean tường minh chưa được khai báo |
| Có nhiều bean cùng interface | Dùng qualifier, tên bean hoặc điều chỉnh cấu hình trùng |
| Bean trùng tên với kết quả quét | Không quét trùng interface đã đăng ký tường minh |
| Không có `SqlSessionFactory` hoặc `SqlSessionTemplate` | Factory bean mapper chưa được liên kết với hạ tầng session |
| Interface chưa được MyBatis biết đến | Kiểm tra `addToConfig` và đăng ký interface |
| `Invalid bound statement (not found)` | XML chưa nạp, namespace/ID sai hoặc mapper dùng nhầm factory |
| Chạy được trên IDE nhưng lỗi khi đóng gói | XML chưa vào artifact hoặc vị trí classpath không đúng |
| Giao dịch không bao phủ mapper | Template, factory và transaction manager không cùng datasource tương ứng |
| Lấy bean trả về kiểu ngoài dự kiến | Phân biệt tên bean thường với tên có tiền tố `&` |

Khi lỗi tạo bean được bọc nhiều lớp, hãy đọc nguyên nhân sâu nhất. Một statement XML sai có thể được báo bên ngoài như lỗi khởi tạo mapper hoặc factory; sửa tên bean không giải quyết lỗi SQL mapping bên trong.

## 14. So sánh với quét mapper

| Tiêu chí | MapperFactoryBean tường minh | Mapper scan |
|---|---|---|
| Danh sách mapper | Khai báo từng interface | Tìm theo package và điều kiện quét |
| Liên kết template/factory | Thể hiện tại mỗi bean hoặc cấu hình dùng chung | Theo cấu hình scanner tương ứng |
| Số lượng cấu hình | Tăng theo số mapper | Gọn khi nhiều mapper cùng quy tắc |
| Kiểm soát phạm vi | Rõ từng bean | Phụ thuộc package và điều kiện quét |
| Cách gọi từ service | Tiêm interface mapper | Tiêm interface mapper |

Không có yêu cầu phải chọn một cách duy nhất cho toàn ứng dụng, nhưng phạm vi mỗi cách phải rõ để không trùng đăng ký. Với Spring Boot, cũng cần xem hạ tầng tự cấu hình và quét đang được kích hoạt để không dựa vào giả định rằng bean thủ công hoàn toàn tách biệt khỏi các bean tự tạo.

## 15. Nguyên tắc áp dụng

- Chỉ định interface Java đúng cho `MapperFactoryBean`.
- Chọn rõ `SqlSessionTemplate` hoặc `SqlSessionFactory` mà mapper sử dụng.
- Nạp SQL bằng XML hoặc annotation; không nhầm đăng ký interface với khai báo statement.
- Để Spring quản lý vòng đời factory bean và proxy được tạo.
- Tiêm mapper interface vào service, đặt giao dịch ở ranh giới nghiệp vụ phù hợp.
- Tránh quét trùng mapper và dùng qualifier khi có nhiều bean cùng kiểu.
- Kiểm tra cả cấu hình và truy vấn thật, đặc biệt với nhiều datasource.

Đăng ký tường minh giúp quan hệ giữa mapper và hạ tầng session được nhìn thấy ngay trong cấu hình. Khi quan hệ đó đúng, service sử dụng một interface Java rõ ràng, còn MyBatis-Spring chịu trách nhiệm kết nối lời gọi với SQL, session và giao dịch do Spring quản lý.