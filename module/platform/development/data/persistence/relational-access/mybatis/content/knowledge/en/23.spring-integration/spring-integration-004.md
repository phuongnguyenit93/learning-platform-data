# Đăng ký Mapper bằng @MapperScan

`@MapperScan` yêu cầu MyBatis-Spring tìm các Mapper interface trong những package được chỉ định và đăng ký chúng thành bean của Spring. Nhờ đó, service có thể inject Mapper mà không cần tự mở `SqlSession` hoặc viết lớp triển khai cho interface.

Đăng ký Mapper là một bước riêng với việc nạp SQL. Để một phương thức chạy được, ứng dụng cần đồng thời quét đúng interface, liên kết đúng `SqlSessionFactory` hoặc `SqlSessionTemplate` và nạp đúng mapped statement của MyBatis.

## 1. Kết quả của việc quét Mapper

Giả sử có interface:

```java
package example.persistence.mapper;

import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Select;

public interface ProductMapper {
    @Select("SELECT id, name FROM product WHERE id = #{id}")
    ProductRow findById(@Param("id") long id);
}
```

Một cấu hình quét:

```java
package example.config;

import org.mybatis.spring.annotation.MapperScan;
import org.springframework.context.annotation.Configuration;

@Configuration
@MapperScan("example.persistence.mapper")
public class MapperConfig {
}
```

MyBatis-Spring không tìm một lớp `ProductMapperImpl` viết tay. Nó đăng ký cơ chế tạo Mapper proxy, thông qua `MapperFactoryBean`, rồi cung cấp đối tượng đó cho Spring container.

```text
@MapperScan
    |
    +-- tìm ProductMapper interface
    |
    +-- đăng ký bean tạo Mapper
    |
    +-- Mapper proxy dùng SqlSessionTemplate
    |
    +-- service được inject ProductMapper
```

Ví dụ này giả định ứng dụng đã có hạ tầng MyBatis-Spring phù hợp, đặc biệt một factory hoặc template xác định được. Chỉ thêm `@MapperScan` vào một ứng dụng chưa có nguồn dữ liệu và factory không đủ để thực thi SQL.

## 2. Cấu hình phải nằm trong Spring context

`@MapperScan` thường được đặt trên một lớp `@Configuration` hoặc lớp khởi động của ứng dụng Spring Boot. Lớp đó phải được Spring nạp qua component scan, `@Import` hoặc cơ chế cấu hình tương ứng.

```java
@Configuration
@MapperScan(basePackages = "example.persistence.mapper")
public class PersistenceMapperConfig {
}
```

Nếu file Java tồn tại nhưng lớp cấu hình nằm ngoài phạm vi quét của ứng dụng, annotation không tự có hiệu lực. Khi báo lỗi thiếu bean Mapper, cần kiểm tra cả việc lớp chứa `@MapperScan` có thực sự được đăng ký không.

Thuộc tính `value` là cách viết ngắn cho phạm vi package; cách viết `basePackages` thường rõ hơn khi cấu hình có thêm lựa chọn khác.

## 3. Chọn package quét rõ ràng

### 3.1. Một package chuyên chứa Mapper

```java
@MapperScan(basePackages = "example.persistence.mapper")
```

Cách đơn giản nhất là dành package này cho các interface Mapper. Theo cách quét mặc định, không nhất thiết mỗi interface phải có `@Mapper`.

Không nên quét cả package gốc quá rộng chỉ vì muốn bảo đảm không bỏ sót. Nếu không đặt bộ lọc, những interface không phải Mapper trong phạm vi quét cũng có thể bị xem là ứng viên đăng ký, gây bean thừa hoặc lỗi ánh xạ khó hiểu.

### 3.2. Nhiều package

```java
@MapperScan(basePackages = {
        "example.catalog.persistence.mapper",
        "example.order.persistence.mapper"
})
```

Danh sách package giúp thể hiện các nhóm dữ liệu cần được đăng ký. Nếu chúng dùng các factory khác nhau, không gộp vào cùng một scan không phân biệt; cần tách cấu hình liên kết tài nguyên như phần nhiều nguồn dữ liệu ở dưới.

### 3.3. Dùng lớp hoặc interface để chỉ định package

```java
@Configuration
@MapperScan(basePackageClasses = ProductMapper.class)
public class MapperConfig {
}
```

`basePackageClasses` lấy package chứa kiểu được chỉ định làm gốc quét. Nó không có nghĩa chỉ đăng ký duy nhất `ProductMapper`.

Cách này giảm việc viết tên package dưới dạng chuỗi, thuận tiện khi IDE refactor. Có thể dùng một kiểu marker đặt trong package cần quét, nhưng vẫn cần bảo đảm các interface không phải Mapper không vô tình bị đăng ký.

## 4. Phân biệt @MapperScan, @Mapper và component scan

| Thành phần | Vai trò |
|---|---|
| `@MapperScan` | Cấu hình việc tìm và đăng ký một nhóm Mapper interface vào Spring |
| `@Mapper` | Đánh dấu một interface là Mapper; có thể được bộ quét phù hợp sử dụng để lọc |
| `@ComponentScan` | Quét các component Spring theo cơ chế thông thường; không thay thế cơ chế tạo Mapper proxy |

Trong một ứng dụng Spring cấu hình thủ công, chỉ gắn `@Mapper` lên interface không có nghĩa Spring component scan thông thường đã tự tạo được Mapper bean. Cần cơ chế quét hoặc đăng ký Mapper của MyBatis-Spring.

Với MyBatis Spring Boot starter, tự cấu hình có thể quét các interface được đánh dấu `@Mapper` trong phạm vi phù hợp. Nếu chọn khai báo `@MapperScan` tường minh, hãy thiết kế phạm vi quét đầy đủ cho ứng dụng thay vì giả định mọi cơ chế quét tự động khác vẫn tiếp tục bổ sung các package còn thiếu.

Không bắt buộc dùng cả `@Mapper` và `@MapperScan` trong package chuyên chứa Mapper. Có thể chọn một quy ước rõ ràng cho dự án:

- Quét package chỉ chứa Mapper và không yêu cầu marker trên từng interface.
- Quét một phạm vi có bộ lọc, chỉ đăng ký các interface được đánh dấu phù hợp.

Điều cần tránh là mỗi module dùng một cách khác nhau mà không ai xác định được interface nào được đăng ký bởi bộ quét nào.

## 5. Lọc bằng annotationClass

Nếu package chứa nhiều loại interface, có thể yêu cầu chỉ quét interface có annotation cụ thể:

```java
import org.apache.ibatis.annotations.Mapper;
import org.mybatis.spring.annotation.MapperScan;
import org.springframework.context.annotation.Configuration;

@Configuration
@MapperScan(
        basePackages = "example.persistence",
        annotationClass = Mapper.class
)
public class MapperConfig {
}
```

Các Mapper cần đăng ký phải được đánh dấu:

```java
@Mapper
public interface ProductMapper {
    ProductRow findById(@Param("id") long id);
}
```

Ở cấu hình này, một interface không có `@Mapper` có thể bị bỏ qua dù nằm đúng package. Đây là khác biệt quan trọng với scan mặc định không yêu cầu annotation.

Cũng có thể dùng một annotation riêng của dự án:

```java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Target(ElementType.TYPE)
@Retention(RetentionPolicy.RUNTIME)
public @interface PersistenceMapper {
}
```

```java
@MapperScan(
        basePackages = "example.persistence",
        annotationClass = PersistenceMapper.class
)
```

Khi đã chọn annotation riêng, cần dùng nó nhất quán trên các interface mong muốn. Annotation không tự tạo SQL; các mapped statement vẫn phải được định nghĩa bằng XML hoặc annotation SQL tương ứng.

## 6. Lọc bằng markerInterface

Một lựa chọn khác là để các Mapper kế thừa một interface đánh dấu:

```java
public interface ApplicationMapper {
}
```

```java
public interface ProductMapper extends ApplicationMapper {
    ProductRow findById(@Param("id") long id);
}
```

```java
@MapperScan(
        basePackages = "example.persistence",
        markerInterface = ApplicationMapper.class
)
```

Trong cách này, quan hệ kế thừa giúp bộ quét nhận diện nhóm Mapper. Marker nên có ý nghĩa đơn giản, không vô tình đưa vào các phương thức không có chiến lược ánh xạ SQL.

Nếu khai báo đồng thời nhiều tiêu chí lọc, cần hiểu cách bộ quét kết hợp các bộ lọc, thay vì tự giả định đó là điều kiện “phải thỏa tất cả”. Với cấu hình thông thường, chọn một quy ước nhận diện rõ ràng sẽ dễ kiểm tra hơn.

Không cần kết hợp mọi tính năng quét trong một dự án nhỏ. Package chuyên biệt thường đã đủ; annotation hoặc marker hữu ích khi cấu trúc module có nhu cầu phân loại rõ ràng.

## 7. Đăng ký interface không đồng nghĩa nạp Mapper XML

Ví dụ Mapper Java:

```java
package example.persistence.mapper;

import org.apache.ibatis.annotations.Param;

public interface ProductMapper {
    ProductRow findById(@Param("id") long id);
}
```

Mapper XML tương ứng:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE mapper
        PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
        "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="example.persistence.mapper.ProductMapper">

    <select id="findById" resultType="example.persistence.mapper.ProductRow">
        SELECT id, name
        FROM product
        WHERE id = #{id}
    </select>

</mapper>
```

Cần đồng thời thỏa các điều kiện:

- Namespace trùng tên đầy đủ của Mapper interface.
- Statement ID khớp phương thức tương ứng, ở đây là `findById`.
- XML được đưa vào classpath và được MyBatis nạp.
- Model `ProductRow` có cấu trúc phù hợp với cách ánh xạ đã chọn.

MyBatis có thể tìm XML đặt cùng vị trí classpath và cùng tên với Mapper theo quy ước. Nếu tài nguyên được tổ chức riêng dưới `mapper/`, cấu hình `mapperLocations` hoặc thiết lập tương ứng của starter cần bao phủ vị trí đó.

Ví dụ khi sử dụng cơ chế cấu hình MyBatis Spring Boot starter:

```yaml
mybatis:
  mapper-locations: classpath*:mapper/**/*.xml
```

`@MapperScan` nhận tên package Java, còn `mapper-locations` nhận mẫu vị trí tài nguyên. Không đưa `classpath*:mapper/**/*.xml` vào `basePackages` và không đưa tên package interface vào thuộc tính tài nguyên như thể hai khái niệm là một.

Nếu phương thức đã có SQL qua `@Select`, không đồng thời tạo một statement XML trùng ID cho cùng namespace mà không có chủ đích và cơ chế cấu hình phù hợp. Đăng ký trùng statement có thể gây lỗi khởi tạo.

## 8. Inject và sử dụng Mapper

Service chỉ cần phụ thuộc interface:

```java
package example.service;

import example.persistence.mapper.ProductMapper;
import example.persistence.mapper.ProductRow;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class ProductService {
    private final ProductMapper productMapper;

    public ProductService(ProductMapper productMapper) {
        this.productMapper = productMapper;
    }

    @Transactional(readOnly = true)
    public ProductRow findProduct(long id) {
        return productMapper.findById(id);
    }
}
```

Trong ví dụ, `ProductRow` có thể là JavaBean với hai thuộc tính `Long id` và `String name`. Service được Spring quản lý và phương thức được gọi qua proxy nếu muốn giao dịch khai báo có hiệu lực.

Không viết `new ProductMapper()` và không mở một `SqlSession` khác chỉ để lấy lại cùng Mapper trong service. Mapper đã được inject đi qua cơ chế quản lý phiên của MyBatis-Spring.

`@MapperScan` cũng không tự đặt giao dịch cho mọi phương thức service. Chọn ranh giới `@Transactional` theo đơn vị nghiệp vụ, đặc biệt khi nhiều thao tác ghi phải thành công hoặc thất bại cùng nhau.

## 9. Chọn SqlSessionFactory hoặc SqlSessionTemplate tường minh

Nếu chỉ có một hạ tầng MyBatis phù hợp, bộ quét thường có thể liên kết Mapper với bean tương ứng. Khi cấu hình có nhiều factory hoặc template, cần chỉ định rõ.

### 9.1. Liên kết theo factory

```java
@MapperScan(
        basePackages = "example.catalog.persistence.mapper",
        sqlSessionFactoryRef = "catalogSqlSessionFactory"
)
```

### 9.2. Liên kết theo template

```java
@MapperScan(
        basePackages = "example.catalog.persistence.mapper",
        sqlSessionTemplateRef = "catalogSqlSessionTemplate"
)
```

Các giá trị `...Ref` là **tên bean Spring**, không phải tên lớp hoặc đường dẫn tài nguyên. Bean được tham chiếu phải tồn tại trong context.

Hai đoạn trên minh họa hai cách liên kết. Nên chọn cách phù hợp với kiến trúc thay vì đặt cả hai thuộc tính với những bean không khớp rồi kỳ vọng bộ quét tự giải quyết.

Liên kết template đặc biệt hữu ích khi ứng dụng đã tạo template với cấu hình Executor mong muốn. Việc quét Mapper không tự thay đổi một template thường thành template batch.

## 10. Nhiều nguồn dữ liệu: tách phạm vi quét và giao dịch

Giả sử ứng dụng có hai nhóm:

| Nhóm Mapper | Factory mong muốn | Transaction manager tương ứng |
|---|---|---|
| `example.catalog.persistence.mapper` | `catalogSqlSessionFactory` | `catalogTransactionManager` |
| `example.order.persistence.mapper` | `orderSqlSessionFactory` | `orderTransactionManager` |

Có thể tổ chức các scan như sau:

```java
import org.mybatis.spring.annotation.MapperScan;
import org.mybatis.spring.annotation.MapperScans;
import org.springframework.context.annotation.Configuration;

@Configuration
@MapperScans({
        @MapperScan(
                basePackages = "example.catalog.persistence.mapper",
                sqlSessionFactoryRef = "catalogSqlSessionFactory"
        ),
        @MapperScan(
                basePackages = "example.order.persistence.mapper",
                sqlSessionFactoryRef = "orderSqlSessionFactory"
        )
})
public class MultiDatabaseMapperConfig {
}
```

Ví dụ giả định hai factory đã được tạo với đúng nguồn dữ liệu. Service thao tác đơn vị nghiệp vụ của từng nguồn cần chọn transaction manager phù hợp, chẳng hạn:

```java
@Transactional(transactionManager = "catalogTransactionManager")
public void renameProduct(long id, String name) {
    productMapper.rename(id, name);
}
```

Chọn đúng factory cho Mapper và chọn đúng transaction manager cho service là hai việc liên quan nhưng không thay thế nhau. Một annotation quét Mapper không tạo ra giao dịch nguyên tử trên nhiều cơ sở dữ liệu.

Tránh để hai scan có phạm vi chồng lấn khiến cùng interface bị đăng ký nhiều lần hoặc được gắn với hạ tầng không rõ ràng.

## 11. Tên bean và nguy cơ đăng ký trùng

Theo quy ước đặt tên mặc định thường dùng, `ProductMapper` có bean name như `productMapper`. Nếu hai package đều có một interface cùng tên đơn giản, việc quét cả hai có thể tạo xung đột tên bean.

Các hướng tổ chức gồm đặt tên interface phân biệt, tách context phù hợp hoặc dùng chiến lược đặt tên bean thông qua cấu hình `nameGenerator` khi dự án cần. Đừng giải quyết bằng cách bật ghi đè bean mà chưa biết Mapper nào bị thay thế.

Một nguồn trùng khác là kết hợp nhiều cách đăng ký cùng interface: scan package, khai báo `MapperFactoryBean` thủ công và các cấu hình scan ở module phụ. Khi gặp cảnh báo bỏ qua hoặc xung đột bean Mapper, hãy xác định ai là nơi sở hữu việc đăng ký.

## 12. Chẩn đoán theo giai đoạn lỗi

| Hiện tượng | Những điểm cần kiểm tra |
|---|---|
| Không inject được Mapper bean | Lớp cấu hình có được nạp, package có đúng, bộ lọc có loại interface ra không |
| Có nhiều bean không phân biệt được | Scan trùng, tên bean xung đột hoặc nhiều cấu hình đăng ký cùng kiểu |
| Thiếu factory/template hoặc chọn bean không rõ ràng | `sqlSessionFactoryRef`, `sqlSessionTemplateRef` và các bean thực tế |
| Inject được nhưng báo không tìm thấy mapped statement | Namespace, statement ID, XML trên classpath và mẫu `mapperLocations` |
| Mapper truy cập nhầm cơ sở dữ liệu | Liên kết scan với factory/template và nguồn dữ liệu phía sau |
| Lệnh ghi không tham gia giao dịch mong muốn | Transaction manager, nguồn dữ liệu và cách gọi service qua proxy |
| Có interface nghiệp vụ không phải Mapper bị đăng ký | Phạm vi scan quá rộng hoặc thiếu bộ lọc phù hợp |

Phân loại theo giai đoạn giúp tránh sửa sai tầng. Lỗi thiếu bean thường thuộc đăng ký Spring; lỗi statement không tồn tại thường thuộc nạp và định danh SQL; lỗi rollback thường cần xem cấu hình giao dịch cùng tài nguyên.

## 13. Một cách kiểm chứng ngắn gọn

Sau khi cấu hình scan, kiểm chứng bằng một Mapper thật và một truy vấn nhỏ:

1. Khởi tạo Spring context với cấu hình dữ liệu thực sự cần dùng.
2. Inject Mapper bằng constructor vào service hoặc thành phần kiểm thử.
3. Gọi một phương thức có mapped statement rõ ràng và dữ liệu kiểm soát được.
4. Quan sát truy vấn chạy trên đúng nguồn dữ liệu và kết quả ánh xạ đúng.
5. Nếu có nhiều factory, kiểm tra một Mapper đại diện của từng nhóm quét.

Chỉ kiểm tra context khởi động thành công chưa đủ chứng minh mọi XML đã được tìm thấy hoặc mọi phương thức Mapper đều có statement. Một lời gọi thực tế giúp xác minh được cả chuỗi đăng ký interface, chọn factory, nạp SQL và ánh xạ kết quả.

Một cấu hình `@MapperScan` dễ duy trì cần có phạm vi rõ ràng, quy ước nhận diện Mapper nhất quán và liên kết tài nguyên tường minh khi kiến trúc phức tạp. Khi đó, service chỉ phụ thuộc interface, còn MyBatis-Spring chịu trách nhiệm tạo proxy và quản lý phiên phía sau.
