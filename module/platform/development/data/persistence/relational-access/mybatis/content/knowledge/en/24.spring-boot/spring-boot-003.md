# Quét Mapper bằng @Mapper và @MapperScan

Trong Spring Boot, mapper interface phải được đăng ký thành bean để service có thể tiêm và gọi SQL qua MyBatis. Hai cách phổ biến là đánh dấu từng interface bằng `@Mapper` để cơ chế quét mặc định của starter nhận diện, hoặc dùng `@MapperScan` để khai báo phạm vi quét tường minh.

Hai annotation giải quyết việc tìm và đăng ký interface. Chúng không tự tạo SQL từ tên phương thức và không thay thế việc nạp mapper XML. Phân biệt rõ đăng ký bean với đăng ký mapped statement giúp xử lý đúng các lỗi “không tìm thấy mapper” và “không tìm thấy statement”.

## 1. Mapper interface cần một proxy

Ví dụ:

```java
public interface CustomerMapper {
    String findDisplayNameById(long id);
}
```

Đây là interface nên Spring không thể tạo một đối tượng nghiệp vụ bằng cách gọi constructor của nó. MyBatis tạo proxy triển khai interface; MyBatis-Spring đưa proxy đó vào Spring context thông qua hạ tầng như `MapperFactoryBean`.

```text
Quét mapper interface
        |
        v
Đăng ký factory bean cho mapper
        |
        v
Proxy triển khai CustomerMapper
        |
        v
SqlSessionTemplate -> SqlSessionFactory -> DataSource
```

`@Mapper` và `@MapperScan` là cách cấu hình đầu vào cho quá trình này. Service cuối cùng chỉ cần tiêm `CustomerMapper`.

## 2. Điều kiện để cách quét của Spring Boot hoạt động

Ví dụ trong bài giả định ứng dụng:

- Có MyBatis Spring Boot starter tương thích với phiên bản Spring Boot và Java của dự án.
- Đã có datasource phù hợp để tạo factory/session template.
- Đặt lớp ứng dụng trong package có tên rõ ràng.
- Có mapper SQL bằng annotation hoặc XML.

Cấu hình datasource minh họa:

```yaml
spring:
  datasource:
    url: jdbc:postgresql://localhost:5432/java_learning
    username: java_learning
    password: ${APP_DB_PASSWORD}
```

Cần JDBC driver tương ứng và biến môi trường mật khẩu khi chạy. Cấu hình quét mapper không tự sửa URL kết nối hoặc tạo schema.

Nếu ứng dụng chủ động khai báo factory, scanner hoặc mapper factory bean, cơ chế tự cấu hình có thể nhường cho cấu hình thủ công theo điều kiện của starter. Vì vậy, không mặc định mọi cơ chế quét được cộng thêm vào nhau vô điều kiện.

## 3. Cách một: dùng @Mapper trên từng interface

Giả sử cấu trúc:

```text
com.example.shop
  ShopApplication.java
  application/CustomerService.java
  persistence/mapper/CustomerMapper.java
```

Lớp ứng dụng:

```java
package com.example.shop;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class ShopApplication {
    public static void main(String[] args) {
        SpringApplication.run(ShopApplication.class, args);
    }
}
```

Mapper:

```java
package com.example.shop.persistence.mapper;

import org.apache.ibatis.annotations.Mapper;
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Select;

@Mapper
public interface CustomerMapper {
    @Select("SELECT display_name FROM customer_account WHERE id = #{id}")
    String findDisplayNameById(@Param("id") long id);
}
```

Với cơ chế quét mặc định của MyBatis starter được kích hoạt, các interface có `@Mapper` trong phạm vi package tự cấu hình của ứng dụng được tìm và đăng ký. Trong cấu trúc trên, package mapper nằm dưới package chứa `ShopApplication`, nên phù hợp với cách tổ chức thông thường.

### 3.1. @Mapper là dấu nhận diện, không phải annotation component thông thường

`@Mapper` thuộc `org.apache.ibatis.annotations`. Nó biểu đạt rằng interface là mapper MyBatis. Trong bối cảnh Spring Boot, starter cung cấp cơ chế đọc dấu nhận diện này để đăng ký proxy.

Chỉ thêm `@Mapper` nhưng không có MyBatis-Spring hoặc không có scanner/hạ tầng thích hợp thì không thể mặc định interface đã trở thành bean Spring. Tương tự, thêm `@Repository` hoặc `@Component` vào interface không tự tạo ra mapper proxy theo cơ chế mặc định.

### 3.2. Ưu điểm và giới hạn

Cách này cho thấy vai trò mapper ngay tại mỗi interface và tránh đưa những interface không được đánh dấu vào danh sách mapper mặc định.

Đổi lại, mỗi mapper cần được đánh dấu và phải nằm trong phạm vi quét phù hợp. Nếu nhóm mapper nằm ngoài package của ứng dụng hoặc ứng dụng có quy tắc quét riêng, cần cấu hình tường minh thay vì chỉ thêm annotation rồi thử lại.

## 4. Cách hai: dùng @MapperScan

Với `@MapperScan`, khai báo package mapper trực tiếp:

```java
package com.example.shop;

import org.mybatis.spring.annotation.MapperScan;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
@MapperScan("com.example.shop.persistence.mapper")
public class ShopApplication {
    public static void main(String[] args) {
        SpringApplication.run(ShopApplication.class, args);
    }
}
```

Trong phạm vi quét này, interface mapper không cần `@Mapper` nếu scanner không được cấu hình bộ lọc yêu cầu annotation đó:

```java
package com.example.shop.persistence.mapper;

import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Select;

public interface CustomerMapper {
    @Select("SELECT display_name FROM customer_account WHERE id = #{id}")
    String findDisplayNameById(@Param("id") long id);
}
```

Đây là cách thay thế cho ví dụ trước, không cần tạo hai interface trùng tên. Có thể giữ `@Mapper` để biểu đạt vai trò theo quy ước dự án, nhưng nó không phải điều kiện bổ sung bắt buộc của scanner đang quét mọi interface phù hợp trong package.

### 4.1. Phạm vi quét phải hẹp

Theo cách dùng mặc định không có bộ lọc riêng, `@MapperScan` tìm các interface phù hợp trong package đã chỉ định và package con. Nó không chỉ tìm interface có phương thức `@Select`.

Nếu quét quá rộng:

```java
@MapperScan("com.example.shop")
```

scanner có thể gặp cả interface service, client hoặc hợp đồng nghiệp vụ không phải mapper. Một bean proxy được tạo nhầm có thể chỉ báo lỗi thiếu statement khi một phương thức bị gọi.

Nên dành package riêng cho mapper và quét đúng package đó:

```java
@MapperScan("com.example.shop.persistence.mapper")
```

Không đặt ứng dụng trong default package hoặc dùng một phạm vi chung quá rộng như toàn bộ `com` chỉ để “không bỏ sót”. Phạm vi càng rõ, lỗi đăng ký nhầm càng dễ tránh.

### 4.2. Có thể đặt trên lớp cấu hình riêng

```java
package com.example.shop.config;

import org.mybatis.spring.annotation.MapperScan;
import org.springframework.context.annotation.Configuration;

@Configuration
@MapperScan("com.example.shop.persistence.mapper")
public class MyBatisMapperConfig {
}
```

Lớp cấu hình phải được Spring nạp, chẳng hạn nằm trong component scan của ứng dụng hoặc được import. Annotation trên một class không được nạp không tạo ra tác dụng.

## 5. So sánh hai cách

| Tiêu chí | @Mapper với quét mặc định của starter | @MapperScan |
|---|---|---|
| Đánh dấu từng interface | Cần để scanner mặc định nhận diện | Không bắt buộc nếu không lọc theo annotation |
| Phạm vi | Theo package tự cấu hình và điều kiện starter | Chỉ định tường minh bằng cấu hình scan |
| Mapper ngoài package ứng dụng | Cần xem lại phạm vi/quy tắc | Có thể chỉ rõ package đó |
| Chọn factory/template | Theo hạ tầng mặc định phù hợp | Có thể liên kết qua ref |
| Giới hạn tập interface | Theo dấu `@Mapper` của cơ chế mặc định | Theo package và các bộ lọc scanner |
| Cách dùng ở service | Tiêm mapper interface | Tiêm mapper interface |

Với ứng dụng nhỏ có một datasource và mapper nằm gọn dưới package ứng dụng, đánh dấu từng interface thường dễ bắt đầu. Khi cần kiểm soát package, nhiều module hoặc nhiều factory, `@MapperScan` làm quan hệ cấu hình rõ hơn.

## 6. Quét package ngoài package ứng dụng

Ví dụ:

```text
com.example.web.ShopApplication
com.example.persistence.mapper.CustomerMapper
```

Package mapper không nằm bên dưới `com.example.web`. Chỉ thêm `@Mapper` vào interface không bảo đảm scanner mặc định đi tới package anh em đó.

Có thể cấu hình:

```java
@SpringBootApplication
@MapperScan("com.example.persistence.mapper")
public class ShopApplication {
    // main(...)
}
```

Việc mở rộng `@SpringBootApplication(scanBasePackages=...)` điều chỉnh component scan không nên được xem là thay thế mặc định cho phạm vi quét mapper của MyBatis. Nếu mục tiêu là tìm mapper, hãy cấu hình mapper scan trực tiếp để ý định rõ ràng.

Với nhiều package:

```java
@MapperScan(basePackages = {
        "com.example.customer.persistence.mapper",
        "com.example.order.persistence.mapper"
})
```

Các package này phải thực sự có trên classpath khi chạy. Annotation scan không tải một module chưa được đưa vào dependency hoặc artifact.

## 7. Tránh chuỗi package bằng basePackageClasses

Thay vì ghi tên package bằng chuỗi, có thể dùng class làm điểm neo:

```java
@MapperScan(basePackageClasses = CustomerMapper.class)
```

Scanner dùng package chứa class/interface được chỉ định làm phạm vi, không có nghĩa chỉ đăng ký đúng một `CustomerMapper`.

Một lựa chọn khác là tạo interface đánh dấu vị trí package:

```java
package com.example.shop.persistence.mapper;

public interface MapperPackageMarker {
}
```

```java
@MapperScan(basePackageClasses = MapperPackageMarker.class)
```

Cần lưu ý rằng một interface marker nằm trong phạm vi scan không lọc có thể cũng trở thành ứng viên mapper. Vì vậy, dùng chính một mapper đã có làm điểm neo thường đơn giản hơn; nếu dùng marker riêng, hãy tổ chức vị trí và bộ lọc phù hợp với cách scanner của dự án hoạt động.

`basePackageClasses` giúp refactor package an toàn hơn chuỗi ký tự, nhưng vẫn cần giới hạn phạm vi và kiểm tra những interface được đăng ký.

## 8. Lọc theo annotation

Nếu muốn quét một package nhưng chỉ nhận interface có `@Mapper`:

```java
@MapperScan(
        basePackages = "com.example.shared.persistence",
        annotationClass = Mapper.class)
```

Trong đó `Mapper` là `org.apache.ibatis.annotations.Mapper`.

Có thể dùng annotation riêng của dự án:

```java
package com.example.shared.persistence;

import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Target(ElementType.TYPE)
@Retention(RetentionPolicy.RUNTIME)
public @interface SqlRepository {
}
```

```java
@SqlRepository
public interface CustomerMapper {
    // Các phương thức có mapped statement tương ứng.
}
```

```java
@MapperScan(
        basePackages = "com.example.shared.persistence",
        annotationClass = SqlRepository.class)
```

Trong cách này, scanner được chỉ dẫn đọc annotation riêng. Annotation tự tạo không tự trở thành cơ chế đăng ký bean nếu không có cấu hình scan phù hợp.

Chọn bộ lọc rõ ràng có ích khi package dùng chung chứa nhiều loại interface, nhưng package mapper riêng vẫn thường dễ bảo trì hơn một phạm vi rộng với nhiều ngoại lệ.

## 9. Lọc theo interface đánh dấu

Một cơ chế khác là dùng `markerInterface`:

```java
public interface SqlMapper {
}
```

```java
public interface CustomerMapper extends SqlMapper {
    // Các phương thức mapper.
}
```

```java
@MapperScan(
        basePackages = "com.example.shop.persistence",
        markerInterface = SqlMapper.class)
```

Chỉ dùng interface đánh dấu rỗng hoặc được thiết kế rõ ràng cho mục đích này. Không thêm tùy tiện các phương thức nghiệp vụ vào marker rồi để mọi mapper kế thừa, vì MyBatis có thể cần xử lý các phương thức đó như một phần hợp đồng mapper.

Nếu cấu hình đồng thời nhiều bộ lọc, cần hiểu quy tắc kết hợp của scanner đang dùng; không mặc định chúng luôn biểu đạt điều kiện “phải thỏa tất cả”. Khi một bộ lọc đơn lẻ đã đủ, tránh tăng cấu hình không cần thiết.

## 10. Đăng ký mapper bean khác với nạp XML

Chuyển ví dụ sang SQL trong XML, interface có thể là:

```java
@Mapper
public interface CustomerMapper {
    String findDisplayNameById(@Param("id") long id);
}
```

Tài nguyên `src/main/resources/mybatis/mapper/CustomerMapper.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="com.example.shop.persistence.mapper.CustomerMapper">
    <select id="findDisplayNameById"
            resultType="java.lang.String">
        SELECT display_name
        FROM customer_account
        WHERE id = #{id}
    </select>
</mapper>
```

Cấu hình nạp XML theo cách bố trí này:

```yaml
mybatis:
  mapper-locations: classpath*:mybatis/mapper/**/*.xml
```

Nếu đang dùng `@MapperScan` không lọc, có thể bỏ `@Mapper` ở interface trên.

Hai quá trình cần phân biệt:

| Quá trình | Kết quả |
|---|---|
| Quét interface | Có bean proxy `CustomerMapper` trong Spring |
| Nạp mapper XML | Có statement `namespace.id` trong cấu hình MyBatis |

MyBatis còn có quy ước tìm XML cùng đường dẫn package với interface trong một số đường đăng ký. Tuy nhiên, không nên cho rằng scanner sẽ tự tìm mọi XML ở thư mục tùy chọn. Với cấu trúc `mybatis/mapper`, cấu hình `mapper-locations` thể hiện rõ nơi tài nguyên được nạp.

Nếu đã đưa SQL vào XML, không giữ lại một định nghĩa annotation trùng cho cùng phương thức chỉ để “dự phòng”. Hãy chọn nơi sở hữu statement rõ ràng để tránh lỗi định nghĩa trùng hoặc hành vi khó theo dõi.

## 11. Tiêm mapper vào service

```java
package com.example.shop.application;

import com.example.shop.persistence.mapper.CustomerMapper;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class CustomerService {
    private final CustomerMapper customerMapper;

    public CustomerService(CustomerMapper customerMapper) {
        this.customerMapper = customerMapper;
    }

    @Transactional(readOnly = true)
    public String loadDisplayName(long id) {
        return customerMapper.findDisplayNameById(id);
    }
}
```

Constructor injection làm phụ thuộc rõ ràng. Service không cần gọi `SqlSessionFactory.openSession()` để lấy mapper mỗi lần.

Mapper scan không tự tạo ranh giới giao dịch nghiệp vụ cho mọi thao tác. Nếu nhiều lời gọi mapper phải cùng commit hoặc rollback, service cần được cấu hình giao dịch phù hợp với datasource/factory đang dùng.

## 12. Nhiều factory cần quét theo từng nhóm

Nếu có nhiều `SqlSessionFactory`, không để scanner tự chọn một bean bất kỳ. Liên kết từng package với factory hoặc template:

```java
@Configuration
@MapperScans({
    @MapperScan(
            basePackages = "com.example.orders.mapper",
            sqlSessionTemplateRef = "ordersSqlSessionTemplate"),
    @MapperScan(
            basePackages = "com.example.reporting.mapper",
            sqlSessionTemplateRef = "reportingSqlSessionTemplate")
})
public class MapperGroupsConfig {
}
```

`MapperScans` và `MapperScan` thuộc `org.mybatis.spring.annotation`. Ví dụ giả định hai template đã được tạo với factory/datasource tương ứng.

Có thể dùng `sqlSessionFactoryRef` thay vì `sqlSessionTemplateRef` khi đó là cách liên kết được chọn:

```java
@MapperScan(
        basePackages = "com.example.orders.mapper",
        sqlSessionFactoryRef = "ordersSqlSessionFactory")
```

Một factory chỉ nạp XML của nhóm mình sẽ giúp phát hiện cấu hình chéo sớm hơn. Chỉ đặt `@Primary` cho một factory không thay thế việc phân nhóm mapper.

Nếu nhiều datasource khiến hạ tầng tự cấu hình không còn xác định được một ứng viên phù hợp, cần cấu hình các bean hạ tầng rõ ràng. Annotation scan không tự tạo toàn bộ một hệ nhiều datasource.

## 13. Tránh quét trùng và trùng tên bean

Các nguồn cấu hình có thể gây chồng lấn:

- `@MapperScan` ở lớp ứng dụng và một `@MapperScan` khác ở lớp cấu hình cùng quét một package.
- Một scanner rộng bao phủ cả package đã được scanner riêng liên kết với factory khác.
- Mapper đã đăng ký bằng `MapperFactoryBean` nhưng vẫn nằm trong phạm vi quét.
- Cấu hình của module thư viện tự quét package trùng với ứng dụng chủ.

Giữ một nơi sở hữu việc đăng ký cho mỗi nhóm mapper.

Hai interface cùng tên đơn giản nhưng khác package, như `orders.mapper.CustomerMapper` và `reporting.mapper.CustomerMapper`, cũng có thể sinh tên bean mặc định trùng. Có thể đặt tên interface thể hiện nhóm, đăng ký tường minh bằng tên bean riêng hoặc dùng chiến lược đặt tên được dự án hỗ trợ.

Không bật ghi đè bean chỉ để làm lỗi biến mất. Cần xác định mapper cuối cùng dùng factory nào và có đúng nguồn dữ liệu không.

## 14. Kiểm tra mapper đã được đăng ký đúng

Một kiểm tra trong Spring context có thể xác nhận bean và statement:

```java
@SpringBootTest
class MapperRegistrationTest {
    @Autowired
    private ApplicationContext applicationContext;

    @Autowired
    private SqlSessionFactory sqlSessionFactory;

    @Test
    void customerMapperIsRegisteredWithStatement() {
        assertNotNull(applicationContext.getBean(CustomerMapper.class));

        assertTrue(sqlSessionFactory.getConfiguration()
                .hasMapper(CustomerMapper.class));

        assertTrue(sqlSessionFactory.getConfiguration().hasStatement(
                "com.example.shop.persistence.mapper.CustomerMapper.findDisplayNameById"));
    }
}
```

Các annotation và assertion dùng Spring Boot Test, Spring injection và JUnit Jupiter. Bài kiểm thử cần cấu hình datasource phù hợp cho môi trường thử nghiệm.

Ba kiểm tra này có ý nghĩa khác nhau:

1. Có bean trong Spring.
2. Interface có trong registry MyBatis của factory.
3. Statement cụ thể đã được nạp.

Sau đó cần một kiểm thử truy vấn thật với dữ liệu đã chuẩn bị để kiểm tra SQL, schema và ánh xạ kết quả. Với nhiều factory, tiêm factory bằng qualifier và kiểm tra mapper thực sự đọc đúng nguồn; không chỉ kiểm tra factory mặc định.

Nếu dự án bật khởi tạo lười, việc context bắt đầu chạy chưa chắc đã khởi tạo mọi mapper. Kiểm thử lấy bean và gọi phương thức cần thiết giúp phát hiện các lỗi bị trì hoãn đến lúc sử dụng.

## 15. Phân biệt các lỗi phổ biến

| Biểu hiện | Nhóm nguyên nhân cần kiểm tra |
|---|---|
| Không có bean `CustomerMapper` | Interface ngoài phạm vi scan, thiếu dấu nhận diện theo bộ lọc hoặc cấu hình chưa được nạp |
| Có bean nhưng `Invalid bound statement (not found)` | XML/annotation chưa cung cấp statement, namespace/ID sai hoặc mapper gắn nhầm factory |
| Không có factory/template | Datasource hoặc điều kiện tự cấu hình chưa phù hợp |
| Có nhiều bean mapper cùng kiểu | Đăng ký trùng hoặc chủ động tạo nhiều mapper nhưng thiếu qualifier |
| Trùng tên bean | Hai interface cùng tên mặc định hoặc scanner chồng lấn |
| Interface không phải mapper bị tạo proxy | Phạm vi `@MapperScan` quá rộng hoặc thiếu bộ lọc |
| Chạy IDE được nhưng artifact lỗi | XML hoặc module chứa mapper chưa được đóng gói đúng |
| SQL chạy được nhưng dữ liệu sai nguồn | Mapper liên kết nhầm factory/template |

Một quy trình chẩn đoán hiệu quả:

1. Xác định interface nằm ở package nào và scanner nào chịu trách nhiệm.
2. Kiểm tra scanner có được kích hoạt, có bộ lọc gì và liên kết tới factory/template nào.
3. Kiểm tra XML hoặc annotation có cung cấp statement đúng ID không.
4. Kiểm tra tài nguyên thật trên classpath của bản đang chạy.
5. Gọi một truy vấn có dữ liệu kiểm chứng được để xác nhận cả đường tích hợp.

Với vấn đề tự cấu hình, báo cáo điều kiện của Spring Boot khi chạy chế độ debug có thể giúp thấy cấu hình nào được áp dụng hoặc nhường cho cấu hình khác. Không nên suy luận chỉ từ việc annotation có mặt trong source code.

## 16. Quy ước áp dụng cho dự án

Chọn một cách đăng ký chính cho từng nhóm mapper và giữ package riêng cho chúng. Với quét mặc định, đánh dấu interface bằng `@Mapper` trong phạm vi phù hợp; với quét tường minh, khai báo package và bộ lọc có chủ đích, đồng thời liên kết factory/template khi ứng dụng có nhiều nhóm.

Sau khi bean được đăng ký, vẫn phải kiểm tra statement, schema và giao dịch. Khi tách rõ các bước này, việc bổ sung mapper mới hoặc di chuyển package sẽ dễ dự đoán hơn và các lỗi MyBatis trong Spring Boot cũng dễ xác định đúng nguyên nhân.