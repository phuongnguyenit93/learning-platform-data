# Cấu hình đường dẫn XML bằng mybatis.mapper-locations

`mybatis.mapper-locations` cho MyBatis Spring Boot Starter biết các tài nguyên XML mapper cần nạp khi tạo `SqlSessionFactory`. Thuộc tính này làm việc với **đường dẫn tài nguyên**, không phải tên package của mapper interface và cũng không phải tên namespace bên trong XML.

Cấu hình thường dùng:

```yaml
mybatis:
  mapper-locations: classpath*:mybatis/mapper/**/*.xml
```

Để cấu hình hoạt động, các file XML phải được đóng gói đúng vào classpath, mẫu đường dẫn phải tìm được chúng và factory thực tế phải nhận các tài nguyên đó. Bài học đi từ một cấu trúc dự án đơn giản đến cách chẩn đoán trường hợp chạy trong IDE được nhưng lỗi khi đóng gói JAR.

## 1. Từ thư mục source đến đường dẫn classpath

Cấu trúc minh họa:

```text
src/
  main/
    java/
      com/example/catalog/
        CatalogApplication.java
        persistence/ProductMapper.java
        model/ProductRow.java
    resources/
      application.yml
      mybatis/
        mapper/
          ProductMapper.xml
          reporting/
            ProductReportMapper.xml
```

Khi build theo cấu hình Java/Maven/Gradle thông thường, nội dung của `src/main/resources` được đưa vào output resources. Phần `src/main/resources` không còn là một đoạn trong tên tài nguyên classpath.

Vì vậy:

| File trong source | Đường dẫn tài nguyên cần tìm |
|---|---|
| `src/main/resources/mybatis/mapper/ProductMapper.xml` | `mybatis/mapper/ProductMapper.xml` |
| `src/main/resources/mybatis/mapper/reporting/ProductReportMapper.xml` | `mybatis/mapper/reporting/ProductReportMapper.xml` |

Không cấu hình theo đường dẫn source:

```yaml
# Không dùng đường dẫn source làm mẫu classpath.
mybatis:
  mapper-locations: classpath:src/main/resources/mybatis/mapper/*.xml
```

Cách đúng cho cấu trúc trên:

```yaml
mybatis:
  mapper-locations: classpath*:mybatis/mapper/**/*.xml
```

## 2. Mapper scan và mapper-locations là hai việc khác nhau

| Cấu hình | Mục đích |
|---|---|
| `@MapperScan("com.example.catalog.persistence")` | Tìm interface mapper và đăng ký mapper bean trong Spring |
| `mybatis.mapper-locations` | Tìm XML mapper để nạp statement, result map và các cấu hình XML liên quan vào factory |
| `namespace` trong `<mapper>` | Định danh nhóm statement; với mapper interface thường là tên đầy đủ của interface |
| `type-aliases-package` | Đăng ký alias cho kiểu Java, không phải đường nạp XML |

Ví dụ ứng dụng:

```java
package com.example.catalog;

import org.mybatis.spring.annotation.MapperScan;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
@MapperScan("com.example.catalog.persistence")
public class CatalogApplication {
    public static void main(String[] args) {
        SpringApplication.run(CatalogApplication.class, args);
    }
}
```

Mapper interface có thể được inject thành công nhưng lần gọi đầu báo `Invalid bound statement` nếu XML chưa được nạp hoặc namespace/ID không khớp.

Chiều ngược lại, nạp XML vào cấu hình MyBatis không tự thay thế toàn bộ công việc đăng ký mapper bean trong Spring. Muốn inject interface, vẫn cần đường scan hoặc cấu hình mapper bean thích hợp.

## 3. Ý nghĩa của classpath và classpath*

Spring cung cấp cơ chế tìm tài nguyên dùng tiền tố và mẫu đường dẫn.

### 3.1. `classpath:`

Ví dụ một tài nguyên cụ thể:

```yaml
mybatis:
  mapper-locations: classpath:mybatis/mapper/ProductMapper.xml
```

Tiền tố này tìm tài nguyên trên classpath theo cơ chế class loader. Với mẫu có wildcard, việc tìm thường xuất phát từ một tài nguyên gốc phù hợp. Không nên dựa vào nó để gom mọi thư mục cùng tên nằm trong nhiều JAR khác nhau.

### 3.2. `classpath*:`

Ví dụ:

```yaml
mybatis:
  mapper-locations: classpath*:mybatis/mapper/**/*.xml
```

Tiền tố `classpath*:` cho phép tìm các tài nguyên phù hợp trên nhiều vị trí classpath, bao gồm các JAR dependency nếu chúng chứa tài nguyên ở đường dẫn tương ứng.

Nó đặc biệt hữu ích khi dự án có nhiều module đóng gói XML vào các JAR riêng. Tuy nhiên, phạm vi rộng hơn cũng có thể nạp nhầm XML không thuộc factory hiện tại nếu các module dùng chung cấu trúc tên quá tổng quát.

### 3.3. Nên có thư mục gốc cố định trước wildcard

Thay vì tìm quá rộng:

```text
classpath*:**/*.xml
```

hãy giới hạn:

```text
classpath*:mybatis/mapper/**/*.xml
```

Thư mục gốc cụ thể giúp thu hẹp phạm vi, tránh XML không phải mapper và giảm phụ thuộc vào các hạn chế tìm kiếm tài nguyên tại gốc của một số cách đóng gói/class loader.

`classpath*:` không có nghĩa là quét toàn bộ ổ đĩa. Nó vẫn hoạt động trong các vị trí mà classpath và cơ chế resource resolver cung cấp.

## 4. Các mẫu wildcard thường dùng

| Mẫu | Phạm vi minh họa |
|---|---|
| `mybatis/mapper/ProductMapper.xml` | Một tài nguyên cụ thể |
| `mybatis/mapper/*.xml` | XML ngay trong thư mục mapper |
| `mybatis/mapper/**/*.xml` | XML trong mapper và các thư mục con |
| `mybatis/mapper/*Mapper.xml` | File ngay trong thư mục có tên kết thúc bằng `Mapper.xml` |

Trong mẫu đường dẫn kiểu Ant, `*` áp dụng trong một đoạn tên; `**` cho phép đi qua nhiều cấp thư mục, bao gồm trường hợp không có cấp con.

Vì vậy, nếu đang dùng:

```yaml
mybatis:
  mapper-locations: classpath*:mybatis/mapper/*.xml
```

thì XML ở `mybatis/mapper/reporting/` không nằm trong phạm vi đó. Đổi sang `**/*.xml` nếu chủ đích là tìm đệ quy.

Dùng dấu `/` trong đường dẫn tài nguyên kể cả khi phát triển trên Windows. Không đưa đường dẫn ổ đĩa hoặc dấu `\` vào cấu hình classpath chỉ vì file source đang nằm trên Windows.

Cũng cần giữ đúng chữ hoa/chữ thường. Một tên được hệ thống file cục bộ xử lý linh hoạt có thể không còn khớp khi tài nguyên nằm trong JAR với tên entry cụ thể.

## 5. Khai báo nhiều vị trí

Dùng danh sách YAML giúp cấu hình dễ đọc:

```yaml
mybatis:
  mapper-locations:
    - classpath*:mybatis/catalog/**/*.xml
    - classpath*:mybatis/inventory/**/*.xml
```

Trong file properties, có thể khai báo danh sách theo cách binding phù hợp, chẳng hạn:

```properties
mybatis.mapper-locations[0]=classpath*:mybatis/catalog/**/*.xml
mybatis.mapper-locations[1]=classpath*:mybatis/inventory/**/*.xml
```

Mỗi mục là một biểu thức tài nguyên. Không viết tên package Java vào đó:

```text
com.example.catalog.persistence
```

trừ khi đã chuyển nó thành đường dẫn tài nguyên thực tế có các đoạn `/` và đuôi XML tương ứng.

Nếu profile thay thế danh sách mapper locations, cần kiểm tra cấu hình hiệu lực. Không mặc định danh sách của profile được nối thêm với danh sách gốc theo đúng ý muốn; binding danh sách và thứ tự nguồn cấu hình có thể làm một danh sách thay thế danh sách khác.

## 6. Một ví dụ XML, mapper và DTO khớp nhau

Mapper:

```java
package com.example.catalog.persistence;

import com.example.catalog.model.ProductRow;
import org.apache.ibatis.annotations.Param;

public interface ProductMapper {
    ProductRow findById(@Param("id") long id);
}
```

DTO:

```java
package com.example.catalog.model;

import java.math.BigDecimal;

public class ProductRow {
    private Long id;
    private String displayName;
    private BigDecimal price;

    public Long getId() { return id; }
    public void setId(Long id) { this.id = id; }
    public String getDisplayName() { return displayName; }
    public void setDisplayName(String displayName) {
        this.displayName = displayName;
    }
    public BigDecimal getPrice() { return price; }
    public void setPrice(BigDecimal price) { this.price = price; }
}
```

File `src/main/resources/mybatis/mapper/ProductMapper.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="com.example.catalog.persistence.ProductMapper">

    <resultMap id="productRowMap"
               type="com.example.catalog.model.ProductRow">
        <id property="id" column="id"/>
        <result property="displayName" column="display_name"/>
        <result property="price" column="price"/>
    </resultMap>

    <select id="findById" resultMap="productRowMap">
        SELECT id, display_name, price
        FROM product
        WHERE id = #{id}
    </select>
</mapper>
```

`application.yml`:

```yaml
spring:
  datasource:
    url: ${DB_URL}
    username: ${DB_USERNAME}
    password: ${DB_PASSWORD}

mybatis:
  mapper-locations: classpath*:mybatis/mapper/**/*.xml
```

Ứng dụng cần starter, JDBC driver phù hợp và các biến môi trường datasource được cung cấp. Ví dụ dùng tên kiểu Java đầy đủ trong XML để không phụ thuộc cấu hình type alias.

Có bốn điểm cần khớp:

1. File XML được đóng gói tại đường dẫn resource đã cấu hình.
2. Namespace trùng tên đầy đủ của `ProductMapper`.
3. ID `findById` trùng phương thức Java.
4. `#{id}` khớp tên `@Param("id")`.

`mapper-locations` chỉ trực tiếp giải quyết điểm đầu. Nó không tự sửa ba điểm còn lại.

## 7. Tên file XML có bắt buộc trùng tên interface không?

Khi tài nguyên đã được nạp tường minh qua `mapper-locations`, việc liên kết statement với mapper chủ yếu dựa vào namespace và ID. Tên file hữu ích cho tổ chức, nhưng không thay namespace.

Ví dụ một file tên `product-queries.xml` vẫn có thể chứa namespace `com.example.catalog.persistence.ProductMapper` nếu được nạp đúng và statement không xung đột.

MyBatis còn có cơ chế tìm XML theo quy ước đặt cùng đường dẫn classpath với mapper interface trong một số luồng đăng ký mapper. Điều này giải thích vì sao có dự án vẫn chạy mà không khai báo `mapper-locations` cho một XML cụ thể.

Tuy nhiên, không nên dựa vào quy ước đó để mong nó tìm mọi XML ở một thư mục tùy ý như `mybatis/mapper/`. Với cấu trúc resource riêng, khai báo đường dẫn rõ ràng làm việc đóng gói và kiểm tra dễ dự đoán hơn.

## 8. XML đặt trong src/main/java có thể không được đóng gói

Một lỗi thường gặp là đặt XML cạnh interface ở source:

```text
src/main/java/com/example/catalog/persistence/ProductMapper.xml
```

Trong cấu hình build Java thông thường, `src/main/java` là thư mục source Java; không phải mọi file XML ở đó đều được tự sao chép thành resource.

Nếu IDE có cơ chế sao chép riêng, ứng dụng có thể chạy tại IDE nhưng JAR build từ CI lại thiếu XML. Khi đó, sửa mẫu `mapper-locations` không tạo ra tài nguyên vốn không có trong artifact.

Cách đơn giản là chuyển XML sang `src/main/resources`, có thể giữ cấu trúc package tương ứng nếu muốn. Nếu dự án chủ đích đặt XML trong cây source Java, cần cấu hình resource inclusion cho công cụ build và kiểm tra output đóng gói thật.

Không thêm `src/main/java` vào đường dẫn classpath để chữa triệu chứng; đường resource trong JAR vẫn phải được xác định rõ.

## 9. Kiểm tra output build và JAR

Với Maven, tài nguyên thường xuất hiện ở output dưới `target/classes`. Với Gradle Java, output resource thường nằm dưới thư mục build tương ứng trước khi đóng gói. Cấu hình tùy chỉnh có thể thay đổi các đường này.

Điều cần kiểm tra là tên tài nguyên thực tế, chẳng hạn:

```text
mybatis/mapper/ProductMapper.xml
```

Trong executable JAR của Spring Boot, tài nguyên ứng dụng thường nằm dưới khu vực classes của gói, còn dependency có thể nằm trong các JAR thư viện được nhúng. Cấu hình vẫn dùng đường classpath logic, không cần thêm đường đóng gói nội bộ vào `mapper-locations`.

Ví dụ lệnh quan sát trên PowerShell, thay tên artifact bằng JAR thực tế:

```powershell
jar tf target/mybatis-demo.jar |
    Select-String 'mybatis/mapper/.*\.xml'
```

Nếu không thấy XML trong artifact đúng cần triển khai, hãy sửa bước resource packaging. Nếu đã có XML, đối chiếu chính xác đường và chữ hoa/chữ thường với mẫu.

Một kiểm tra quan trọng là chạy artifact đã đóng gói, không chỉ chạy classpath do IDE xây dựng. Hai môi trường có thể đưa vào các resource khác nhau.

## 10. Nhiều module và nhiều JAR

Giả sử hai module đóng gói:

```text
catalog-data.jar:
  mybatis/catalog/ProductMapper.xml

inventory-data.jar:
  mybatis/inventory/StockMapper.xml
```

Ứng dụng có thể dùng:

```yaml
mybatis:
  mapper-locations:
    - classpath*:mybatis/catalog/**/*.xml
    - classpath*:mybatis/inventory/**/*.xml
```

Các JAR phải thật sự có mặt trên runtime classpath, không chỉ là dependency test hoặc dependency của IDE.

Cần tránh nạp hai bản khác nhau của cùng statement. Ví dụ cùng namespace và `id="findById"` xuất hiện trong một XML thuộc ứng dụng và một XML thuộc JAR dependency. MyBatis có thể báo lỗi trùng mapped statement khi hai tài nguyên khác nhau cùng định nghĩa khóa đó.

Các pattern chồng nhau có thể làm cùng tài nguyên được tìm thấy nhiều lần; MyBatis có cơ chế nhận biết một số tài nguyên đã nạp, nhưng không nên dùng sự xử lý này làm chiến lược tổ chức. Hai file khác nhau có cùng namespace/ID vẫn là xung đột cần giải quyết.

Giới hạn mẫu theo module giúp tránh vô tình nạp XML ví dụ, tài nguyên cũ hoặc mapper của datasource khác.

## 11. Khi tự khai báo SqlSessionFactory

`mybatis.mapper-locations` có hiệu lực khi giá trị được hạ tầng tạo factory áp dụng. Nếu ứng dụng tự tạo `SqlSessionFactory`, cơ chế tự cấu hình của starter có thể lùi lại; bean do ứng dụng tạo không tự nhận mọi thuộc tính chỉ vì chúng tồn tại trong YAML.

Ví dụ cần chủ động chuyển thuộc tính sang factory:

```java
@org.springframework.context.annotation.Configuration
@org.springframework.boot.context.properties.EnableConfigurationProperties(
    org.mybatis.spring.boot.autoconfigure.MybatisProperties.class
)
public class CustomFactoryConfig {

    @org.springframework.context.annotation.Bean
    public org.apache.ibatis.session.SqlSessionFactory sqlSessionFactory(
            javax.sql.DataSource dataSource,
            org.mybatis.spring.boot.autoconfigure.MybatisProperties properties)
            throws Exception {
        org.mybatis.spring.SqlSessionFactoryBean bean =
            new org.mybatis.spring.SqlSessionFactoryBean();
        bean.setDataSource(dataSource);
        bean.setMapperLocations(properties.resolveMapperLocations());
        return bean.getObject();
    }
}
```

Ví dụ này chỉ minh họa việc chuyển mapper locations. Nó không tái tạo toàn bộ logic tự cấu hình của starter như configuration, plugin, TypeHandler hoặc các tùy chỉnh khác. Chỉ tự tạo factory khi thực sự cần và áp dụng đầy đủ các phần cấu hình mà ứng dụng sử dụng.

Với nhiều factory/datasource, mỗi factory cần đúng bộ XML của nó, và mapper scan cần tham chiếu đúng factory/template. Không nên đặt một mẫu toàn cục rộng rồi mặc định mọi factory đều tự chia phần XML theo datasource.

## 12. Phân biệt tìm thấy resource và nạp thành công statement

Quá trình có ba mức:

```text
Resource resolver tìm thấy XML
    -> MyBatis phân tích XML và các tham chiếu
    -> Configuration có mapped statement cần gọi
```

Có thể kiểm tra resource bằng resolver trong một bài test chẩn đoán:

```java
var resolver = new org.springframework.core.io.support
    .PathMatchingResourcePatternResolver();

org.springframework.core.io.Resource[] resources = resolver.getResources(
    "classpath*:mybatis/mapper/**/*.xml"
);

for (org.springframework.core.io.Resource resource : resources) {
    System.out.println(resource.getDescription());
}
```

Đoạn này cho biết mẫu tìm thấy gì trong classpath của test, nhưng chưa chứng minh factory thực tế đã dùng chính mẫu đó.

Sau khi Spring khởi tạo factory, có thể kiểm tra statement:

```java
boolean registered = sqlSessionFactory.getConfiguration().hasStatement(
    "com.example.catalog.persistence.ProductMapper.findById"
);
```

Một test tích hợp có thể assert giá trị này và inject `ProductMapper`. Sau đó, chạy một truy vấn trên fixture để kiểm chứng SQL, binding và result map.

Không chỉ kiểm tra số lượng XML lớn hơn 0: mẫu có thể tìm đúng một file khác nhưng thiếu mapper đang cần.

## 13. Chẩn đoán theo triệu chứng

| Triệu chứng | Hướng kiểm tra |
|---|---|
| Ứng dụng khởi động nhưng lần gọi mapper báo thiếu statement | Mẫu không tìm được XML, factory không áp dụng property, namespace hoặc ID sai |
| Không inject được mapper bean | Mapper scan/đăng ký bean; đây không chỉ là vấn đề mapper locations |
| XML trong thư mục con không được nạp | Đang dùng `*.xml` thay vì mẫu đệ quy phù hợp |
| IDE chạy được nhưng JAR lỗi | Resource chưa được đóng gói, khác classpath hoặc sai chữ hoa/chữ thường |
| Module dependency có XML nhưng ứng dụng không thấy | Dependency không ở runtime, mẫu không khớp hoặc cần `classpath*:` |
| Lỗi trùng mapped statement | Hai tài nguyên định nghĩa cùng namespace và ID, có bản XML cũ còn trong artifact |
| Lỗi parse XML hoặc result map | Tài nguyên đã được tìm thấy, nhưng nội dung/kiểu Java/tham chiếu không hợp lệ |
| Đổi YAML nhưng không thay đổi hành vi | Profile khác ghi đè, property đặt sai cấp hoặc factory được tạo thủ công |

Không phải cấu hình không khớp nào cũng làm ứng dụng thất bại ngay khi khởi động. Một số trường hợp chỉ lộ ra lúc gọi phương thức cần statement chưa được nạp. Vì vậy, kiểm tra statement đích và chạy truy vấn thật là bước cần thiết.

Nếu có lỗi liên quan DTD, hãy kiểm tra khai báo mapper và thông báo parser cụ thể. Không xóa hàng loạt phần khai báo XML chỉ để đổi một lỗi tài nguyên thành một lỗi khác.

## 14. Đường dẫn file ngoài classpath

Resource resolver có thể hỗ trợ các tiền tố khác như `file:` cho tài nguyên hệ thống file. Chỉ dùng khi việc nạp XML bên ngoài artifact là một yêu cầu triển khai có chủ đích.

Một đường dẫn tương đối kiểu `file:./...` phụ thuộc thư mục làm việc của tiến trình. Nó có thể khác giữa IDE, service Windows, container và CI. Ngoài ra, XML bên ngoài artifact cần được quản lý phiên bản và đồng bộ với mapper interface của ứng dụng.

Với ứng dụng thông thường, đóng gói mapper XML trong resources giúp triển khai dễ tái tạo hơn. Không đổi sang đường dẫn file tuyệt đối trên máy phát triển để che một lỗi đóng gói.

## 15. Cách cấu hình dễ bảo trì

Hãy chọn một thư mục resource có tên riêng cho MyBatis, dùng mẫu vừa đủ rộng và giữ namespace/ID nhất quán với interface. Khi có nhiều module hoặc datasource, phân vùng tài nguyên rõ ràng rồi kiểm tra từng factory.

Một cấu hình mapper locations được coi là đúng khi XML có trong artifact, resource resolver tìm được đúng file và factory đăng ký được statement mà mapper cần gọi. Ba điều đó phải cùng đúng; chỉ nhìn thấy một dòng YAML hợp lệ chưa đủ để kết luận đường nạp XML đã hoạt động.