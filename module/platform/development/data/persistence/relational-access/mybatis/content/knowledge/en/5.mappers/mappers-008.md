# Tổ chức Mapper XML trong tài nguyên được đóng gói

## Mục tiêu bài học

Mapper XML chỉ có tác dụng khi MyBatis thực sự đọc được nó ở thời điểm chạy. Một tệp nằm trong cửa sổ IDE chưa bảo đảm tệp đó có trong JAR, cũng chưa bảo đảm cấu hình đang dùng trỏ đúng đường dẫn bên trong artifact.

Trong chương **Mapper** của module **MYBATIS**, bài này hướng dẫn tổ chức tài nguyên XML từ source đến ứng dụng đã đóng gói. Thiết lập đúng giúp ứng dụng Java chủ động viết SQL và duy trì ánh xạ tham số, kết quả nhất quán qua các môi trường. Đây cũng là nền vận hành cho `resultMap`, SQL động, `TypeHandler`, giao dịch, cache, batch và tích hợp Spring Boot.

Sau bài học, bạn có thể:

- Phân biệt đường dẫn trong source, đường dẫn classpath và vị trí trong JAR.
- Chọn một cách tổ chức Mapper XML dễ quản lý.
- Đăng ký đúng tài nguyên trong MyBatis thuần hoặc cơ chế tích hợp Spring.
- Tránh mất XML, thay đổi nội dung ngoài ý muốn và xung đột tài nguyên khi build.
- Kiểm tra artifact cuối và chẩn đoán tình huống chỉ chạy được trong IDE.

## 1. Ba lớp đường dẫn cần phân biệt

Giả sử source có tệp:

```text
src/main/resources/mybatis/shop/catalog/ProductMapper.xml
```

Đường dẫn tài nguyên để MyBatis đọc trên classpath là:

```text
mybatis/shop/catalog/ProductMapper.xml
```

Trong một JAR ứng dụng thông thường, entry tương ứng có thể là:

```text
mybatis/shop/catalog/ProductMapper.xml
```

`src/main/resources` là thư mục source mà công cụ build xử lý. Nó không trở thành phần tiền tố bắt buộc trong tên tài nguyên khi chạy ứng dụng.

| Loại đường dẫn | Ví dụ | Được dùng bởi |
| --- | --- | --- |
| Source | `src/main/resources/mybatis/shop/catalog/ProductMapper.xml` | Người viết mã, IDE và công cụ build |
| Classpath resource | `mybatis/shop/catalog/ProductMapper.xml` | MyBatis hoặc class loader lúc chạy |
| JAR entry thông thường | `mybatis/shop/catalog/ProductMapper.xml` | Cấu trúc bên trong JAR thư viện/ứng dụng thông thường |
| JAR entry trong Spring Boot executable JAR | `BOOT-INF/classes/mybatis/shop/catalog/ProductMapper.xml` | Cấu trúc đóng gói riêng của executable JAR |

Trong trường hợp Spring Boot ở hàng cuối, ứng dụng vẫn thường yêu cầu tài nguyên bằng tên classpath `mybatis/shop/catalog/ProductMapper.xml`. Không thêm `BOOT-INF/classes` vào cấu hình Mapper chỉ vì nhìn thấy tiền tố đó khi mở JAR.

## 2. Luồng từ source đến MyBatis

```mermaid
flowchart TD
    A[Mapper XML trong source resources] --> B[Bước xử lý tài nguyên]
    B --> C[Thư mục đầu ra của build]
    C --> D[JAR hoặc artifact triển khai]
    D --> E[Runtime classpath và class loader]
    E --> F[Cấu hình nạp Mapper]
    F --> G[Mapped statements trong Configuration]
    G --> H[Lời gọi Mapper thực thi SQL]
```

Có thể lỗi tại từng mắt xích:

- Source đặt ngoài vùng tài nguyên được build.
- Quy tắc build loại bỏ XML hoặc đổi cấu trúc thư mục.
- Artifact triển khai không phải artifact vừa kiểm tra.
- Thư viện chứa Mapper không có trên runtime classpath.
- Cấu hình nạp Mapper trỏ sai tên tài nguyên.
- XML được đọc nhưng namespace hoặc ID không khớp interface.

Vì vậy, “đã có file XML” và “đã có statement trong MyBatis” là hai điều khác nhau. Tài nguyên phải đi qua toàn bộ luồng mới trở thành câu lệnh có thể gọi.

## 3. Hai cách tổ chức Mapper XML phổ biến

### 3.1. Theo thư mục tài nguyên riêng

Ví dụ:

```text
src/main/java/
  vn/example/shop/catalog/Product.java
  vn/example/shop/catalog/ProductMapper.java

src/main/resources/
  mybatis-config.xml
  mybatis/shop/catalog/ProductMapper.xml
  mybatis/shop/inventory/StockMapper.xml
```

Ưu điểm là tập trung SQL vào vùng tài nguyên riêng, có thể chia theo nghiệp vụ. Cách này phù hợp khi đăng ký từng resource hoặc dùng cơ chế nạp theo mẫu đường dẫn của Spring.

Với MyBatis thuần, cần khai báo tên resource rõ ràng:

```xml
<mappers>
    <mapper resource="mybatis/shop/catalog/ProductMapper.xml" />
    <mapper resource="mybatis/shop/inventory/StockMapper.xml" />
</mappers>
```

Đây là ví dụ cấu hình cho hai tài nguyên giả định đều tồn tại. Nếu ứng dụng chỉ có ProductMapper thì chỉ đăng ký tài nguyên đó; không để tham chiếu tới XML chưa được tạo.

### 3.2. Theo đường dẫn package của interface

Ví dụ khác:

```text
src/main/java/
  vn/example/shop/catalog/ProductMapper.java

src/main/resources/
  vn/example/shop/catalog/ProductMapper.xml
```

Interface có tên đầy đủ:

```text
vn.example.shop.catalog.ProductMapper
```

XML có tên classpath theo quy ước:

```text
vn/example/shop/catalog/ProductMapper.xml
```

Khi đăng ký interface, MyBatis có cơ chế tìm XML tương ứng tại đường dẫn theo tên interface. Đây là một lý do cách đặt này thuận tiện cho cấu hình theo class hoặc quét package Mapper.

Không cần đặt XML cạnh tệp Java ngay trong `src/main/java` để đạt quan hệ đó. Hai tệp có thể nằm trong hai cây source khác nhau nhưng đi tới vị trí classpath tương ứng sau build.

### 3.3. Chọn theo cách nạp tài nguyên

| Cách tổ chức | Cách nạp phù hợp | Điều cần giữ đúng |
| --- | --- | --- |
| `mybatis/shop/...` | Resource tường minh hoặc resolver tích hợp | Cấu hình khớp đường dẫn tài nguyên |
| Theo package interface | Đăng ký interface với XML theo quy ước, hoặc resource tường minh | Tên XML và đường dẫn package khớp interface |

Không bắt buộc một kiểu cho mọi dự án. Điều quan trọng là nhóm hiểu rõ cách nạp và không vô tình trộn nhiều quy ước khiến một số Mapper chỉ được IDE tìm thấy.

## 4. Ví dụ một Mapper được đóng gói rõ ràng

Ví dụ chính của bài chọn vùng tài nguyên riêng:

```text
mybatis/shop/catalog/ProductMapper.xml
```

### 4.1. Hợp đồng Java

```java
package vn.example.shop.catalog;

import org.apache.ibatis.annotations.Param;

public interface ProductMapper {
    Product findById(@Param("id") long id);
}
```

Đối tượng nhận kết quả:

```java
package vn.example.shop.catalog;

public class Product {
    private Long id;
    private String name;

    public Product() {
    }

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public String getName() {
        return name;
    }

    public void setName(String name) {
        this.name = name;
    }
}
```

### 4.2. Nội dung XML

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
    PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
    "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="vn.example.shop.catalog.ProductMapper">
    <resultMap id="productResult" type="vn.example.shop.catalog.Product">
        <id property="id" column="id" />
        <result property="name" column="name" />
    </resultMap>

    <select id="findById" resultMap="productResult">
        SELECT id, name
        FROM product
        WHERE id = #{id}
    </select>
</mapper>
```

Namespace dùng tên đầy đủ của interface, không dùng đường dẫn `mybatis/shop/catalog`. Statement có ID đầy đủ là:

```text
vn.example.shop.catalog.ProductMapper.findById
```

Nếu chuyển XML sang thư mục khác, namespace vẫn có thể giữ nguyên. Chỉ khi đổi tên hoặc package interface thì liên kết namespace cần được cập nhật tương ứng.

### 4.3. Đăng ký trong MyBatis thuần

Trong `mybatis-config.xml` đã có cấu hình nguồn dữ liệu và giao dịch phù hợp, thêm phần:

```xml
<mappers>
    <mapper resource="mybatis/shop/catalog/ProductMapper.xml" />
</mappers>
```

Builder đọc tệp cấu hình từ classpath:

```java
try (Reader reader = Resources.getResourceAsReader("mybatis-config.xml")) {
    SqlSessionFactory factory = new SqlSessionFactoryBuilder().build(reader);
    // Đưa factory vào thành phần quản lý vòng đời ứng dụng.
}
```

Các kiểu được import từ `java.io`, `org.apache.ibatis.io` và `org.apache.ibatis.session`. Factory thường được tạo ở giai đoạn bootstrap rồi dùng lại; reader có thể đóng sau khi cấu hình đã được đọc.

Đừng viết resource là `src/main/resources/mybatis/shop/catalog/ProductMapper.xml`. Đó là vị trí source, không phải tên tài nguyên mà artifact chuẩn sẽ cung cấp.

## 5. MyBatis thuần không tự hiểu mọi mẫu đường dẫn

### 5.1. Resource là tên tài nguyên cụ thể

Với cấu hình XML MyBatis thuần:

```xml
<mapper resource="mybatis/shop/catalog/ProductMapper.xml" />
```

Thuộc tính `resource` không phải cơ chế tổng quát để mở rộng wildcard của Spring. Không mặc nhiên dùng:

```xml
<!-- Không coi đây là mẫu quét hợp lệ của MyBatis thuần. -->
<mapper resource="classpath*:mybatis/**/*.xml" />
```

Nếu muốn nạp nhiều XML trong MyBatis thuần, hãy liệt kê resource hoặc dùng cơ chế đăng ký phù hợp của ứng dụng. Đừng lấy cú pháp của một framework rồi đưa vào thuộc tính chỉ nhận tên tài nguyên của framework khác.

### 5.2. Quét interface không thay thế quét XML tùy ý

Đăng ký:

```xml
<mappers>
    <package name="vn.example.shop.catalog" />
</mappers>
```

giúp tìm các Mapper interface theo cơ chế đăng ký package. Với SQL nằm ở XML, cần XML được nạp theo quy ước hoặc cách đăng ký khác.

Một XML ở `mybatis/shop/catalog/ProductMapper.xml` không trở thành tài nguyên đồng vị trí với interface `vn.example.shop.catalog.ProductMapper` chỉ vì chúng cùng chứa từ `catalog`.

### 5.3. Chọn một đường đăng ký dễ lần theo

Không cần đăng ký cùng một Mapper qua resource, class, package scan và nhiều bộ quét khác chỉ để “chắc chắn được nạp”. MyBatis có theo dõi một số tài nguyên đã đọc, nhưng các đường đăng ký chồng chéo vẫn làm cấu hình khó hiểu và có thể dẫn tới statement bị định nghĩa trùng.

Giữ một nguồn cấu hình chính cho cách nạp XML; bổ sung đường khác chỉ khi có mục đích rõ ràng và đã kiểm tra quan hệ giữa chúng.

## 6. Tài nguyên đi qua bước build như thế nào?

### 6.1. Thư mục resources tiêu chuẩn

Với bố cục Java thông dụng, `src/main/resources` được xử lý như tài nguyên chính. Kết quả thường thấy:

| Công cụ/bố cục | Vị trí đầu ra tài nguyên thường dùng |
| --- | --- |
| Maven tiêu chuẩn | `target/classes/mybatis/shop/catalog/ProductMapper.xml` |
| Gradle Java plugin tiêu chuẩn | `build/resources/main/mybatis/shop/catalog/ProductMapper.xml` |

Đây là đường dẫn đầu ra phổ biến của bố cục tương ứng, không phải cam kết rằng mọi dự án đều giữ mặc định. Khi có tùy biến source set, task hoặc plugin đóng gói, phải kiểm tra cấu hình thực tế.

Các tệp Java được biên dịch thành `.class`; XML được sao chép như tài nguyên. XML không tự được đưa vào JAR chỉ vì nằm cạnh một tệp Java mà compiler đã biên dịch.

### 6.2. Không đặt XML ngoài vùng tài nguyên mà thiếu cấu hình

Một lỗi phổ biến là:

```text
src/main/java/vn/example/shop/catalog/ProductMapper.java
src/main/java/vn/example/shop/catalog/ProductMapper.xml
```

IDE có thể hỗ trợ hoặc được cấu hình sao chép XML từ vị trí này, còn build ở CI không làm như vậy. Khi đó ứng dụng chạy trong IDE nhưng artifact thiếu Mapper.

Giải pháp dễ hiểu là đưa XML sang `src/main/resources` với đường dẫn mong muốn. Nếu dự án bắt buộc dùng bố cục khác, phải cấu hình vùng tài nguyên riêng có quy tắc include rõ ràng và kiểm tra artifact cuối.

Không đánh dấu toàn bộ source Java là tài nguyên một cách tùy tiện vì có thể kéo theo các tệp không cần triển khai. Mục tiêu là đóng gói đúng XML, không sao chép mọi nội dung source.

### 6.3. Include, exclude và profile có thể làm mất XML

Kiểm tra những tùy biến như:

- Chỉ include `*.properties` nên bỏ sót `*.xml`.
- Exclude một thư mục quá rộng chứa Mapper.
- Thay toàn bộ danh sách resource directories và quên thư mục mặc định.
- Một profile chỉ bật ở máy phát triển mới thêm thư mục XML.
- Task đóng gói lấy đầu ra classes nhưng quên đầu ra resources.
- Bước tối giản artifact hoặc shading loại bỏ tài nguyên cần thiết.

Khi chẩn đoán, kiểm tra cả đầu ra xử lý tài nguyên và artifact cuối. Có XML ở đầu ra trung gian vẫn chưa chứng minh bước đóng gói hoặc triển khai đã giữ nó.

## 7. Giữ nguyên nội dung Mapper qua bước xử lý tài nguyên

### 7.1. Resource filtering có thể đụng cú pháp MyBatis

Mapper có thể chứa:

```xml
FROM ${app.schema}.product
WHERE id = #{id}
```

`${app.schema}` có thể được thiết kế để MyBatis thay bằng properties khi nạp cấu hình. Một bộ lọc tài nguyên của công cụ build cũng có thể nhận cùng cú pháp `${...}`.

Nếu build thay trước, artifact có thể chứa schema đã cố định mà nhóm không dự định. Với một `${sortColumn}` dùng cho SQL động, bước thay văn bản ngoài ý muốn còn có thể làm hành vi khác giữa source và runtime.

Vì vậy, cần xác định **thành phần nào được phép thay mỗi loại placeholder**: công cụ build, MyBatis hay cơ chế cấu hình runtime. Không để nhiều lớp cùng thay một biểu thức mà không có quy ước.

### 7.2. Ví dụ cấu hình Maven không lọc tài nguyên

Trong một cấu hình build tối giản muốn giữ nguyên tài nguyên:

```xml
<build>
    <resources>
        <resource>
            <directory>src/main/resources</directory>
            <filtering>false</filtering>
        </resource>
    </resources>
</build>
```

Đoạn này minh họa chính sách không filtering cho cả vùng resources. Nếu dự án cần lọc những loại tài nguyên khác, hãy thiết kế các vùng/include/exclude để Mapper XML được giữ nguyên mà không phá yêu cầu của tài nguyên đó.

Đây là cấu hình minh họa để người học áp dụng vào dự án thích hợp, không phải yêu cầu thay mọi cấu hình build đang có bằng đoạn tối giản này.

### 7.3. Với Gradle và các pipeline khác

Khi dùng bước xử lý tài nguyên như `processResources`, kiểm tra những thao tác mở rộng biến, thay chuỗi hoặc lọc nội dung đã được thêm vào. Không áp dụng một phép `expand` cho mọi tệp nếu Mapper cần giữ lại `${...}` để xử lý lúc chạy.

Sau build, so sánh nội dung XML trong artifact với source ở những vị trí có placeholder, encoding và ký tự XML đặc biệt. Không chỉ xác nhận tên tệp có tồn tại.

Không đưa mật khẩu triển khai vào Mapper bằng filtering. Mapper nên chứa cấu trúc SQL, còn thông tin kết nối và bí mật thuộc cơ chế cấu hình phù hợp của ứng dụng.

## 8. Nạp tài nguyên khi tích hợp Spring Boot

### 8.1. Tách quét interface và nạp XML

Trong ứng dụng tích hợp MyBatis với Spring Boot, có hai việc liên quan:

1. Đăng ký Mapper interface để có proxy inject vào service.
2. Nạp XML để các statement có mặt trong cấu hình factory tương ứng.

Quét interface thành công không chứng minh mọi XML ở thư mục tùy ý đã được tìm thấy. Ngược lại, tài nguyên XML tồn tại cũng không tự chứng minh Mapper proxy đang dùng đúng factory.

### 8.2. Ví dụ mẫu đường dẫn của bộ tích hợp

Với bộ tích hợp cung cấp property tương ứng, có thể cấu hình trong định dạng properties:

```properties
mybatis.mapper-locations=classpath*:/mybatis/shop/**/*.xml
```

Mẫu này thuộc cơ chế giải quyết tài nguyên của Spring và tích hợp MyBatis, khác với thuộc tính `resource` của MyBatis thuần.

`classpath*:` được dùng khi cần tìm tài nguyên phù hợp trên nhiều vị trí classpath, bao gồm các JAR phụ thuộc. `classpath:` và `classpath*:` không phải hai tiền tố có thể hoán đổi tùy ý trong mọi tình huống, đặc biệt khi dùng wildcard và nhiều JAR.

Giữ một thư mục gốc cụ thể như `mybatis/shop/` giúp hạn chế vùng tìm và giảm nguy cơ nạp nhầm XML không thuộc ứng dụng. Không quét toàn bộ `**/*.xml` chỉ vì muốn bao phủ mọi Mapper.

### 8.3. Khi tự tạo factory

Nếu ứng dụng tự cấu hình factory hoặc có nhiều nguồn dữ liệu, không mặc nhiên cho rằng một property auto-configuration sẽ điều khiển mọi factory tự tạo. Cần nạp đúng tập XML vào từng factory và gắn đúng Mapper vào nó.

Một XML chứa statement trong factory A không giúp Mapper proxy thuộc factory B tìm thấy câu lệnh. Khi debug, xem cả đường dẫn tài nguyên và mối liên kết Mapper–factory–DataSource.

## 9. JAR thông thường, executable JAR và thư viện phụ thuộc

### 9.1. JAR thông thường

Một artifact thư viện có thể chứa:

```text
vn/example/shop/catalog/ProductMapper.class
vn/example/shop/catalog/Product.class
mybatis/shop/catalog/ProductMapper.xml
```

Nếu thư viện đó có trên runtime classpath, tài nguyên có thể được đọc bằng class loader phù hợp. Việc thư viện xuất hiện ở compile time chưa đủ nếu cấu hình dependency làm nó vắng mặt lúc chạy.

### 9.2. Spring Boot executable JAR

Artifact có thể có dạng:

```text
BOOT-INF/classes/vn/example/shop/catalog/ProductMapper.class
BOOT-INF/classes/mybatis/shop/catalog/ProductMapper.xml
BOOT-INF/lib/catalog-library.jar
```

XML của một thư viện phụ thuộc có thể nằm bên trong JAR của chính thư viện đó dưới `BOOT-INF/lib`, không xuất hiện như entry XML trực tiếp ở cấp ngoài.

Vì thế, chỉ liệt kê các entry ngoài rồi không thấy XML chưa đủ để kết luận thiếu Mapper từ dependency. Cần kiểm tra thư viện chứa tài nguyên và cách runtime resolver đọc nó.

### 9.3. Không giả định resource là File

Mã sau có thể chỉ phù hợp khi tài nguyên nằm trên filesystem:

```java
File file = new File("src/main/resources/mybatis/shop/catalog/ProductMapper.xml");
```

Sau đóng gói, XML có thể ở trong JAR hoặc cấu trúc nested JAR. Hãy dùng API tài nguyên như `Resources.getResourceAsStream`, `getResourceAsReader` hoặc resolver của framework, thay vì yêu cầu một đường dẫn file vật lý.

URL tài nguyên cũng không phải lúc nào có thể chuyển trực tiếp thành `Path`. Scheme và cấu trúc URL phụ thuộc cách đóng gói; đọc dưới dạng stream thường thích hợp hơn khi mục tiêu là nạp nội dung XML.

## 10. Tránh xung đột tài nguyên và statement

### 10.1. Hai JAR cùng có một resource path

Nếu nhiều dependency đều chứa:

```text
mybatis/ProductMapper.xml
```

việc chọn tài nguyên theo một tên đơn có thể phụ thuộc class loader và thứ tự classpath. Với resolver tìm nhiều vị trí, cả hai có thể được phát hiện rồi gây xung đột nội dung hoặc statement.

Giảm rủi ro bằng một tiền tố thể hiện phạm vi ứng dụng/thư viện và nghiệp vụ:

```text
mybatis/shop/catalog/ProductMapper.xml
mybatis/accounting/invoice/InvoiceMapper.xml
```

Tên classpath khác nhau vẫn cần namespace và ID đầy đủ không trùng ngoài ý muốn. Hai tài nguyên khác đường dẫn nhưng cùng định nghĩa `vn.example.shop.catalog.ProductMapper.findById` không trở thành hai lựa chọn SQL tự động.

### 10.2. Shading hoặc đổi package cần kiểm tra cả XML

Nếu quá trình đóng gói di chuyển package lớp Java, các chuỗi namespace, tên kiểu trong `resultMap` và tham chiếu đầy đủ bên trong XML cũng phải còn khớp. Không mặc nhiên cho rằng công cụ đổi package bytecode sẽ sửa mọi chuỗi trong tài nguyên theo đúng quy tắc MyBatis.

### 10.3. Tài nguyên test có thể che mất lỗi chính

Ví dụ có cùng một tên tài nguyên trong:

```text
src/main/resources/mybatis/shop/catalog/ProductMapper.xml
src/test/resources/mybatis/shop/catalog/ProductMapper.xml
```

Tùy runtime classpath của bài test, tài nguyên test có thể được ưu tiên hoặc làm xuất hiện nhiều ứng viên. Kiểm thử thành công khi đó chưa chắc đã sử dụng XML sẽ được phát hành.

Nên đặt fixture test ở đường dẫn khác nếu không chủ đích thay thế. Khi cần thay thế, phải có thêm bước xác minh artifact chính và cấu hình chạy thực tế.

## 11. Kiểm tra tài nguyên đã đóng gói

### 11.1. Kiểm tra entry của JAR

Người học có thể dùng công cụ `jar` của JDK để liệt kê artifact sau build:

```text
jar tf application.jar
```

Đây là lệnh minh họa; cần trỏ tới đúng artifact trong dự án thực hành. Hãy kiểm tra đường dẫn XML theo bố cục JAR, đồng thời xem các thư viện phụ thuộc nếu Mapper nằm trong dependency.

Không lấy việc thấy XML trong source hoặc thư mục build cũ làm bằng chứng cho artifact đang triển khai. Tên artifact, phiên bản và nội dung cần khớp với lần chạy được kiểm tra.

### 11.2. Kiểm tra bằng API tài nguyên ở runtime

Một kiểm tra tối thiểu với MyBatis:

```java
String resource = "mybatis/shop/catalog/ProductMapper.xml";

try (InputStream input = Resources.getResourceAsStream(resource)) {
    if (input.read() == -1) {
        throw new IllegalStateException("Mapper XML rỗng");
    }
}
```

Các import là `java.io.InputStream` và `org.apache.ibatis.io.Resources`; phương thức bao ngoài cần xử lý `IOException`. Nếu không mở được resource, tiếp tục kiểm tra classpath và artifact trước khi phân tích SQL.

Đoạn này chỉ xác nhận đọc được tài nguyên không rỗng. Nó không xác nhận XML hợp lệ, statement đã đăng ký hoặc SQL chạy đúng.

### 11.3. Phát hiện nhiều tài nguyên trùng tên

Có thể dùng class loader phù hợp với ứng dụng để xem các URL cùng tên:

```java
ClassLoader loader = Thread.currentThread().getContextClassLoader();
if (loader == null) {
    loader = ProductMapper.class.getClassLoader();
}

Enumeration<URL> locations = loader.getResources(
    "mybatis/shop/catalog/ProductMapper.xml"
);

while (locations.hasMoreElements()) {
    System.out.println(locations.nextElement());
}
```

Đoạn này dùng `java.net.URL`, `java.util.Enumeration` và xử lý `IOException` ở phương thức bao ngoài. Trong runtime có class loader đặc thù, chọn đúng loader/resolver mà ứng dụng thực sự sử dụng để kết quả chẩn đoán có ý nghĩa.

Nếu thấy nhiều vị trí, hãy xác định từng bản đến từ artifact nào. Không sửa bằng cách dựa vào thứ tự ngẫu nhiên để một bản “thắng”.

### 11.4. Kiểm tra mapped statement và truy vấn

Sau khi factory được dựng:

```java
boolean registered = factory.getConfiguration().hasStatement(
    "vn.example.shop.catalog.ProductMapper.findById"
);
if (!registered) {
    throw new IllegalStateException("Chưa đăng ký statement findById");
}
```

Bước tiếp theo là gọi Mapper với dữ liệu mẫu trong DB thử nghiệm và xác nhận kết quả. Các kiểm tra tạo thành chuỗi bằng chứng:

```text
Có entry trong artifact
    → Runtime đọc được resource
    → MyBatis đăng ký được statement
    → Mapper gọi được SQL và nhận đúng dữ liệu
```

Mỗi bước giải quyết một câu hỏi khác nhau. Chỉ xác nhận factory khác null không bao phủ toàn bộ chuỗi này.

## 12. Quy trình chẩn đoán “IDE chạy, JAR lỗi”

| Dấu hiệu | Kiểm tra ban đầu |
| --- | --- |
| Không tìm thấy XML khi khởi động | Artifact có chứa resource đúng tên không? |
| Interface được inject nhưng gọi phương thức báo thiếu statement | XML đã nạp vào đúng factory chưa, namespace/ID có khớp không? |
| Chỉ CI làm mất XML | Resource directories, include/exclude, profile và đầu ra task đóng gói |
| Chỉ executable JAR lỗi | Cách truy cập resource có đang đòi File vật lý không? |
| Cấu hình wildcard tìm không đúng | Đang dùng resolver nào, tiền tố và thư mục gốc có phù hợp không? |
| Statement bị định nghĩa trùng | Tài nguyên trùng trong dependency hoặc nhiều đường đăng ký chồng chéo |
| Source đúng nhưng runtime khác SQL | Artifact cũ, filtering hoặc tài nguyên cùng tên bị chọn từ nơi khác |
| Test chạy nhưng bản phát hành lỗi | XML trong test resources có đang che XML chính không? |

Trình tự xử lý nên đi từ artifact đến runtime rồi tới MyBatis:

1. Xác định đúng artifact và lệnh khởi động đang dùng.
2. Kiểm tra entry XML, bao gồm dependency liên quan.
3. Kiểm tra tên classpath mà cấu hình yêu cầu.
4. Xác nhận runtime mở được resource bằng loader/resolver phù hợp.
5. Xác nhận factory có statement đầy đủ.
6. Sau đó kiểm tra tham số, SQL, giao dịch và ánh xạ kết quả.

Không sao chép XML vào một đường dẫn tuyệt đối trên máy triển khai chỉ để né lỗi đóng gói nếu thiết kế ứng dụng vốn dùng classpath. Cần sửa đúng quy trình đưa tài nguyên vào artifact và nạp nó.

## 13. Bài tập tự kiểm tra

### Bài 1 — Chuyển đường dẫn source sang classpath

XML nằm tại `src/main/resources/mybatis/shop/order/OrderMapper.xml`. Với JAR thông thường theo bố cục chuẩn, tên resource cần đăng ký là gì?

**Hướng trả lời:** `mybatis/shop/order/OrderMapper.xml`, không bao gồm `src/main/resources`.

### Bài 2 — Nạp theo quy ước interface

Interface có tên `vn.example.shop.order.OrderMapper`. Nhóm muốn đăng ký theo class và dựa vào XML đồng vị trí. XML nên nằm ở đâu trong cây resources?

**Hướng trả lời:** `src/main/resources/vn/example/shop/order/OrderMapper.xml`. Nếu chọn thư mục riêng khác, cần cấu hình nạp tài nguyên phù hợp thay vì dựa vào quy ước đồng vị trí.

### Bài 3 — Phát hiện nhầm framework

Một cấu hình MyBatis thuần dùng `<mapper resource="classpath*:mybatis/**/*.xml" />` và không nạp được Mapper. Sai lệch chính là gì?

**Hướng trả lời:** đưa cú pháp resolver của Spring vào thuộc tính resource vốn dùng tên tài nguyên cụ thể. Cần liệt kê resource hoặc dùng đúng cơ chế nạp của môi trường tích hợp.

### Bài 4 — Tìm lỗi filtering

Source có `${app.schema}` nhưng XML trong JAR đã chứa `schema_build`. Thay properties lúc khởi động có còn chắc chắn tác động đúng biểu thức đó không?

**Hướng trả lời:** không. Placeholder đã bị thay trước khi MyBatis đọc XML. Cần kiểm tra chính sách filtering và xác định lớp nào chịu trách nhiệm thay biến.

### Bài 5 — Phân biệt tài nguyên và statement

Runtime mở được XML nhưng `hasStatement` trả false cho ID cần gọi. Những điểm nào cần kiểm tra tiếp?

**Hướng trả lời:** cấu hình có thực sự nạp XML vào factory đó không, namespace và ID có khớp interface/phương thức không, có đang dùng nhầm factory hoặc nhầm bản tài nguyên không. Đọc được file chưa tự đăng ký nội dung vào MyBatis.

## 14. Điểm cần ghi nhớ

Mapper XML phải được tổ chức như tài nguyên runtime: có đường dẫn ổn định, được build đưa vào artifact, được class loader hoặc resolver đọc đúng và được nạp vào cấu hình MyBatis thích hợp.

Hãy kiểm tra liên tục từ **source → đầu ra resources → artifact → classpath → mapped statement → truy vấn thực tế**. Khi chuỗi này rõ ràng, thay đổi cách đóng gói hoặc triển khai sẽ dễ chẩn đoán hơn, và SQL trong Mapper tiếp tục hoạt động nhất quán ngoài môi trường IDE.
