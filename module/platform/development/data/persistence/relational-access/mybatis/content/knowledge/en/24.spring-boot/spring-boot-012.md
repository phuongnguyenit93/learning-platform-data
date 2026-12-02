# Kiểm tra tài nguyên XML và bean Mapper khi đóng gói ứng dụng

Một ứng dụng MyBatis có thể chạy trong IDE nhưng lỗi khi khởi động từ JAR. Nguyên nhân thường nằm ở tài nguyên không được đưa vào artifact, đường dẫn classpath sai, mapper không được quét trong cấu hình runtime hoặc mapper được gắn với một factory khác.

Cần kiểm tra riêng ba lớp: file XML có trong bản đóng gói, cấu hình MyBatis đã nạp statement và Spring đã đăng ký mapper proxy đúng. Sau đó mới dùng truy vấn thực tế để xác nhận đường tới cơ sở dữ liệu. Chỉ thấy file XML trong source hoặc thấy một bài kiểm thử chạy xanh chưa đủ chứng minh artifact triển khai có đủ những thành phần này.

## 1. Phân biệt các lỗi trước khi sửa

| Biểu hiện | Lớp cần kiểm tra trước |
|---|---|
| Không tìm thấy bean mapper để tiêm | Mapper scan và cấu hình Spring |
| Có mapper bean nhưng `Invalid bound statement (not found)` | Statement XML/annotation, namespace, ID và factory |
| Không tìm thấy tài nguyên cấu hình | Đường dẫn resource và nội dung artifact |
| XML parse lỗi lúc khởi tạo factory | Nội dung XML, định nghĩa trùng hoặc tài nguyên không đúng loại |
| Không tìm thấy bảng/cột khi gọi mapper | SQL đã được gọi; kiểm tra database, schema và migration |
| SQL chạy được nhưng dữ liệu từ nguồn sai | Liên kết mapper với factory/datasource |

Một bean mapper có thể tồn tại dù một phương thức chưa có mapped statement. Ngược lại, XML có thể được nạp vào cấu hình MyBatis nhưng Spring chưa tạo bean mapper để service tiêm.

```text
Source có XML
      |
      v
Build đưa XML vào artifact
      |
      v
Classloader/resource resolver tìm được XML
      |
      v
Factory parse XML và có mapped statement
      |
      v
Mapper bean dùng đúng factory
      |
      v
Truy vấn thực tế chạy đúng
```

Mỗi mũi tên là một bước có thể sai và cần bằng chứng tương ứng.

## 2. Bố trí tài nguyên dễ đóng gói

Một cách tổ chức rõ ràng:

```text
src/main/java/
  com/example/shop/ShopApplication.java
  com/example/shop/persistence/mapper/CustomerMapper.java

src/main/resources/
  application.yml
  mybatis/mapper/CustomerMapper.xml
```

`application.yml`:

```yaml
mybatis:
  mapper-locations: classpath*:mybatis/mapper/**/*.xml
```

Lớp ứng dụng:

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

Mapper interface:

```java
package com.example.shop.persistence.mapper;

import org.apache.ibatis.annotations.Param;

public interface CustomerMapper {
    String findDisplayNameById(@Param("id") long id);
}
```

Mapper XML:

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

Namespace là tên đầy đủ của interface. ID statement là tên phương thức. Đường dẫn XML không bắt buộc trùng đường dẫn package khi `mapper-locations` đã nạp đúng tài nguyên đó.

`src/main/resources` là vị trí thuận tiện vì công cụ build Java thông thường đưa tài nguyên ở đó vào classpath của artifact.

## 3. Vì sao để XML trong src/main/java dễ gây lỗi?

Ví dụ:

```text
src/main/java/com/example/shop/persistence/mapper/CustomerMapper.java
src/main/java/com/example/shop/persistence/mapper/CustomerMapper.xml
```

Một số cấu hình IDE có thể làm XML xuất hiện trên classpath khi chạy phát triển. Tuy nhiên, `src/main/java` chủ yếu là nguồn biên dịch Java, và build mặc định không nhất thiết sao chép XML nằm ở đó vào artifact.

Có hai lựa chọn:

- Chuyển XML sang `src/main/resources` với cấu trúc phù hợp.
- Chủ động cấu hình build sao chép đúng các tài nguyên XML cần thiết.

Ưu tiên một quy ước tài nguyên thống nhất. Không thêm một pattern classpath rộng hơn để sửa lỗi file chưa được đóng gói: resource resolver không thể tìm một tài nguyên vốn không nằm trong bản chạy.

### 3.1. Nếu cần giữ cấu trúc package song song

Có thể đặt:

```text
src/main/resources/com/example/shop/persistence/mapper/CustomerMapper.xml
```

Cách này vẫn đưa XML vào đúng đường dẫn package trên classpath. MyBatis có quy ước tìm XML tương ứng với interface trong một số đường đăng ký; hoặc ứng dụng có thể nạp tường minh bằng pattern phù hợp.

Điều cần nhất quán là đường dẫn thực trong artifact và đường dẫn mà cơ chế nạp mong đợi, không phải việc hai file có nằm cạnh nhau trong cây source hay không.

## 4. Kiểm tra bước xử lý resources của build

### 4.1. Maven

Với bố trí chuẩn, Maven xử lý `src/main/resources` theo cấu hình resources của dự án. Nếu dự án đã sửa `<resources>`, cần xem có vô tình bỏ thư mục mặc định hoặc loại các file XML không.

Nếu buộc phải lấy XML từ `src/main/java`, có thể khai báo bổ sung:

```xml
<build>
    <resources>
        <resource>
            <directory>src/main/resources</directory>
            <filtering>false</filtering>
        </resource>
        <resource>
            <directory>src/main/java</directory>
            <filtering>false</filtering>
            <includes>
                <include>**/*.xml</include>
            </includes>
        </resource>
    </resources>
</build>
```

Ví dụ giữ cả thư mục tài nguyên chính. Không chỉ thêm resource thứ hai rồi vô tình loại `application.yml` và các tài nguyên khác mà ứng dụng cần.

Sau bước xử lý resources/compile, có thể kiểm tra thư mục build như `target/classes` để xem XML đã được sao chép chưa. Đây là bằng chứng trung gian; vẫn phải kiểm tra JAR cuối cùng.

### 4.2. Gradle

Với Gradle Groovy DSL, nếu cần sao chép XML từ cây Java, có thể bổ sung vào `processResources`:

```groovy
tasks.named('processResources') {
    from('src/main/java') {
        include '**/*.xml'
    }
}
```

Khối `include` ở đây chỉ áp dụng cho nguồn bổ sung. Tránh đặt một bộ lọc chỉ nhận XML lên toàn bộ resources rồi làm mất YAML, properties hoặc các tài nguyên khác.

Cần kiểm tra có XML cùng đường dẫn được lấy từ hai nguồn không; tài nguyên trùng có thể gây lỗi build hoặc tạo bản nội dung ngoài dự kiến theo cách xử lý trùng của dự án.

### 4.3. Chú ý resource filtering

Mapper XML có thể chứa `${...}` phục vụ thay thế thuộc tính của MyBatis. Nếu áp dụng filtering hoặc `expand` của công cụ build lên toàn bộ XML, placeholder có thể bị thay đổi tại thời điểm build.

Hãy xác định placeholder thuộc tầng nào và chỉ áp dụng filtering có chủ đích. Với mapper XML không cần thay biến ở build, giữ nguyên nội dung thường dễ kiểm soát hơn.

## 5. Xây sạch rồi kiểm tra đúng artifact

Các lệnh minh họa, chạy tại dự án tương ứng:

Maven:

```text
mvn clean package
```

Gradle, khi dự án dùng Spring Boot plugin và wrapper:

```text
./gradlew clean bootJar
```

Trên Windows có thể dùng wrapper `gradlew.bat` theo cách thiết lập của dự án.

Build sạch giúp loại ảnh hưởng của file cũ còn nằm trong thư mục output. Một mapper XML đã từng được sao chép thủ công có thể làm lần chạy phát triển thành công dù cấu hình build hiện tại không còn đưa nó vào artifact mới.

Nếu thư mục output có cả JAR thường và JAR thực thi Spring Boot, kiểm tra và triển khai đúng file. Một file thường được gắn hậu tố như `plain` có thể không mang cùng cấu trúc và cách chạy với executable JAR.

Tên file dưới đây chỉ minh họa; dùng tên artifact thật của dự án.

## 6. Xem nội dung JAR bằng công cụ jar

Ví dụ Maven:

```text
jar --list --file target/shop.jar
```

Ví dụ Gradle:

```text
jar --list --file build/libs/shop.jar
```

Với executable JAR theo cấu trúc Spring Boot thông thường, tài nguyên của ứng dụng nằm ở các entry như:

```text
BOOT-INF/classes/application.yml
BOOT-INF/classes/mybatis/mapper/CustomerMapper.xml
BOOT-INF/classes/com/example/shop/persistence/mapper/CustomerMapper.class
BOOT-INF/lib/...
```

Với JAR thông thường, tài nguyên có thể nằm trực tiếp ở gốc classpath của JAR, không có tiền tố `BOOT-INF/classes`.

Cần xác nhận cả class mapper và XML tương ứng khi ứng dụng dùng XML. Class có mặt nhưng XML thiếu sẽ không được sửa bằng cách thêm `@Mapper` vào interface.

### 6.1. Không đưa BOOT-INF vào mapper-locations

Đường dẫn runtime vẫn là:

```yaml
mybatis:
  mapper-locations: classpath*:mybatis/mapper/**/*.xml
```

Không đổi thành:

```yaml
# Không phải cách biểu đạt đường dẫn classpath của ứng dụng.
mybatis:
  mapper-locations: classpath*:BOOT-INF/classes/mybatis/mapper/**/*.xml
```

`BOOT-INF/classes` là cấu trúc đóng gói được launcher/classloader xử lý, không phải một phần package resource mà ứng dụng phải thêm vào mọi đường dẫn classpath.

### 6.2. XML trong module phụ thuộc

Nếu mapper nằm trong một module thư viện, tài nguyên có thể nằm trong JAR phụ thuộc dưới `BOOT-INF/lib`. Danh sách entry của JAR ngoài không tự liệt kê toàn bộ entry bên trong từng JAR lồng.

Cần xác nhận dependency đó có trong runtime artifact, rồi kiểm tra nội dung JAR thư viện tương ứng. Dependency chỉ ở phạm vi test hoặc bị loại khỏi đóng gói sẽ không xuất hiện chỉ vì IDE từng tải được class.

## 7. Phân biệt classpath:, classpath*: và đường dẫn file

| Dạng | Mục đích thường gặp |
|---|---|
| `classpath:mybatis/mybatis-config.xml` | Một tài nguyên cấu hình cụ thể trên classpath |
| `classpath*:mybatis/mapper/**/*.xml` | Tìm tài nguyên mapper phù hợp trên nhiều vị trí classpath |
| `file:...` | Tài nguyên nằm ngoài artifact trên hệ thống file |

`classpath*:` hữu ích khi tài nguyên đến từ nhiều module/JAR, nhưng không phải nút sửa mọi vấn đề. Pattern sai, file thiếu, tên khác hoa thường hoặc module chưa được đóng gói vẫn gây lỗi.

Không dùng đường dẫn nguồn như `src/main/resources/mybatis/mapper` làm giả định runtime của bản triển khai. Thư mục đó có thể chỉ tồn tại trên máy phát triển.

Nếu cố ý dùng XML bên ngoài, cấu hình phải trỏ đúng file/thư mục bên ngoài và quy trình triển khai phải cung cấp nó. Khi đó kiểm tra artifact đơn lẻ là chưa đủ; phải kiểm tra cả tài nguyên runtime ngoài artifact.

## 8. Kiểm tra hoa thường và tên tài nguyên

Một khác biệt như:

```text
Pattern:  mybatis/mapper/**/*.xml
Artifact: MyBatis/Mapper/CustomerMapper.xml
```

có thể bị che khuất trong một số thao tác trên hệ thống file không phân biệt hoa thường. Entry trong JAR và việc tra cứu resource cần tên chính xác; môi trường Linux cũng thường làm sai lệch này lộ rõ hơn.

Tương tự, kiểm tra phần mở rộng `.xml`, tên thư mục sau refactor và đường dẫn namespace. Tránh dùng việc chạy được trên máy cá nhân làm bằng chứng duy nhất cho tính đúng của đường dẫn đóng gói.

## 9. Xác nhận mapper scan trong môi trường runtime

Cần biết scanner nào chịu trách nhiệm tạo bean mapper:

- Quét mặc định của starter theo `@Mapper` và phạm vi phù hợp.
- `@MapperScan` tường minh.
- `MapperFactoryBean` được khai báo trực tiếp.

Nếu dùng `@MapperScan`, package phải tồn tại trong artifact và lớp cấu hình chứa annotation phải được Spring nạp. Một cấu hình chỉ nằm trong `src/test/java` sẽ không tự có trong bản triển khai.

Profile cũng có thể thay đổi việc nạp cấu hình. Mapper được đăng ký trong profile phát triển nhưng không có trong profile triển khai sẽ gây thiếu bean dù XML vẫn đầy đủ.

Với nhiều factory, mỗi nhóm mapper phải dùng đúng template/factory và mỗi factory phải nạp XML đúng nhóm. Lỗi liên kết này có thể chỉ xuất hiện khi một profile runtime tạo thêm datasource hoặc thay bean mặc định.

## 10. Kiểm tra resource và statement ngay khi smoke test

Có thể thêm một kiểm tra khởi động được bật riêng cho môi trường xác minh:

```java
package com.example.shop.config;

import com.example.shop.persistence.mapper.CustomerMapper;
import org.apache.ibatis.session.SqlSessionFactory;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.boot.ApplicationRunner;
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.context.ApplicationContext;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.io.Resource;

@Configuration
public class MyBatisPackagingVerificationConfig {
    private static final Logger LOGGER =
            LoggerFactory.getLogger(MyBatisPackagingVerificationConfig.class);

    @Bean
    @ConditionalOnProperty(
            name = "app.mybatis.verify-on-startup",
            havingValue = "true")
    public ApplicationRunner verifyMyBatisPackaging(
            ApplicationContext context,
            SqlSessionFactory sqlSessionFactory) {
        return args -> {
            Resource[] resources = context.getResources(
                    "classpath*:mybatis/mapper/**/*.xml");
            if (resources.length == 0) {
                throw new IllegalStateException("Không tìm thấy mapper XML runtime");
            }

            context.getBean(CustomerMapper.class);

            String statementId =
                    "com.example.shop.persistence.mapper.CustomerMapper"
                    + ".findDisplayNameById";

            if (!sqlSessionFactory.getConfiguration().hasStatement(statementId)) {
                throw new IllegalStateException("Thiếu statement: " + statementId);
            }

            LOGGER.info(
                    "Đã xác minh MyBatis: mapperXmlCount={}, statement={}",
                    resources.length,
                    statementId);
        };
    }
}
```

Ví dụ áp dụng cho ứng dụng có XML và một factory. Với nhiều factory, chọn đúng factory bằng qualifier và xác minh từng nhóm. Với mapper hoàn toàn bằng annotation, không dùng điều kiện bắt buộc phải tìm thấy XML.

Ba phép kiểm tra ở đây xác nhận:

1. Resource resolver runtime tìm thấy XML theo pattern.
2. Spring cung cấp được mapper bean.
3. Factory có statement yêu cầu.

Kiểm tra có ít nhất một XML chưa chứng minh mọi XML cần thiết đều được tìm thấy. Với module quan trọng, nên xác nhận danh sách statement bắt buộc hoặc một tập truy vấn đại diện theo phạm vi ứng dụng.

## 11. Chạy smoke test từ JAR thật

Ví dụ:

```text
java -jar target/shop.jar --spring.profiles.active=smoke --app.mybatis.verify-on-startup=true
```

Môi trường smoke cần datasource thử nghiệm và schema đại diện. Nếu ứng dụng web tiếp tục chạy sau khởi động, pipeline phải có cách chờ kết quả kiểm tra/độ sẵn sàng và kết thúc tiến trình thử nghiệm theo cơ chế của môi trường.

Không chỉ chạy bằng lệnh của IDE hoặc một task dùng classpath thư mục build rồi kết luận JAR đã đúng. Điểm cần kiểm tra là launcher, classloader, tài nguyên đóng gói và cấu hình thực tế của chính artifact sẽ triển khai.

Một smoke test truy vấn đọc với dữ liệu đã chuẩn bị sẽ kiểm tra thêm:

- SQL được parse và gọi đúng.
- Database/schema đúng.
- Driver và kiểu dữ liệu tương thích.
- Kết quả ánh xạ như mong đợi.

Startup check không có truy vấn chỉ xác nhận metadata. Nó không phát hiện một câu SQL tham chiếu cột chưa có trong schema.

## 12. Factory thủ công và SpringBootVFS

Starter thường thiết lập hạ tầng phù hợp để MyBatis hoạt động trong cấu trúc executable JAR. Nếu tự tạo factory, cần kiểm tra những thiết lập từng được auto-configuration cung cấp.

Một điểm liên quan tới quét class cho alias/handler trong môi trường Spring Boot là `SpringBootVFS`:

```java
SqlSessionFactoryBean factoryBean = new SqlSessionFactoryBean();
factoryBean.setDataSource(dataSource);
factoryBean.setVfs(SpringBootVFS.class);
```

`SpringBootVFS` thuộc `org.mybatis.spring.boot.autoconfigure`. Đoạn này là một phần cấu hình khi chủ động tạo factory, không phải yêu cầu thêm vào mọi ứng dụng đã dùng auto-configuration đúng.

VFS không thay thế việc đóng gói XML, không tự sửa `mapper-locations` và không đăng ký một mapper bean bị bỏ sót. Nó giải quyết một lớp vấn đề khác trong việc truy cập/quét tài nguyên của môi trường đóng gói.

Nếu chỉ thiếu một XML, hãy chứng minh file có trong artifact và pattern tìm được nó trước khi thay đổi nhiều cấu hình VFS không liên quan.

## 13. Kiểm thử hiện có có thể bỏ sót điều gì?

| Kiểu kiểm tra | Điều có thể xác nhận | Điều chưa mặc định xác nhận |
|---|---|---|
| Unit test dùng mock mapper | Logic service với dữ liệu giả | Mapper bean, XML và artifact |
| Test gọi mapper trong JVM test | SQL/ánh xạ trên classpath test | Cấu trúc executable JAR cuối cùng |
| Spring context test | Bean và cấu hình trong môi trường test | Profile/resource của bản triển khai |
| Liệt kê entry JAR | Class/XML có trong artifact | Resource đã được nạp và statement chạy được |
| Chạy artifact và truy vấn thật | Đường tích hợp runtime đại diện | Mọi statement hoặc mọi điều kiện tải |

Tài nguyên trong `src/test/resources` có thể làm test vượt qua dù bản triển khai thiếu tài nguyên tương ứng. Tương tự, classpath test có thể chứa module mà runtime artifact không đóng gói.

Vì vậy, nên giữ kiểm thử mapper để kiểm tra hành vi, đồng thời có kiểm tra artifact/smoke nhỏ để xác nhận đường đóng gói. Không cần lặp lại toàn bộ bộ kiểm thử nghiệp vụ chỉ để kiểm tra có file XML hay không.

## 14. Trình tự chẩn đoán lỗi sau đóng gói

### Bước 1: xác nhận đúng file đang chạy

Kiểm tra artifact, phiên bản build và profile runtime. Tránh điều tra source mới trong khi môi trường vẫn chạy một JAR cũ hoặc một JAR thường khác file đã kiểm tra.

### Bước 2: kiểm tra nội dung artifact

Tìm mapper class, XML và file cấu hình liên quan. Nếu thiếu, sửa bước resources/dependency/đóng gói, chưa cần thay mapper scan.

### Bước 3: kiểm tra resource resolution

Dùng cùng pattern runtime để liệt kê hoặc kiểm tra tài nguyên tìm được. Nếu file có trong JAR nhưng không tìm thấy, xem đường dẫn, hoa thường, prefix và classloader/định dạng đóng gói.

### Bước 4: kiểm tra bean mapper

Xác nhận lớp cấu hình scanner được nạp, package đúng, bộ lọc phù hợp và không bị profile bỏ qua. Xem có đăng ký trùng hoặc thiếu hạ tầng factory/template không.

### Bước 5: kiểm tra statement trên đúng factory

Kiểm tra ID đầy đủ `namespace.method`, XML đã parse và mapper được liên kết với factory đó. Có bean không thay thế phép kiểm tra statement.

### Bước 6: gọi truy vấn đại diện

Nếu metadata đã đúng, kiểm tra datasource thực tế, schema, SQL và ánh xạ. Từ đây mới kết luận lỗi nằm ở dữ liệu hoặc cơ sở dữ liệu thay vì packaging.

## 15. Những cách sửa dễ tạo thêm vấn đề

- Mở rộng `@MapperScan` ra toàn bộ package ứng dụng để xử lý XML bị thiếu.
- Thêm cùng XML vào nhiều pattern hoặc nhiều nguồn đăng ký mà không kiểm tra nạp trùng.
- Bật ghi đè bean để bỏ qua xung đột scanner.
- Thêm `BOOT-INF/classes` vào đường dẫn classpath cấu hình.
- Sao chép XML thủ công vào thư mục output rồi không sửa build.
- Đặt tài nguyên chỉ trong `src/test/resources` để test chạy được.
- Cho mọi factory nạp mọi XML để che lỗi liên kết mapper với nguồn dữ liệu.

Một thay đổi đúng cần sửa lớp đã có bằng chứng lỗi. Sau khi sửa, build sạch, kiểm tra entry và chạy lại artifact để xác nhận thay đổi nằm trong kết quả triển khai.

## 16. Tiêu chí hoàn tất kiểm tra đóng gói

Với một ứng dụng dùng mapper XML, cần xác nhận các tài nguyên bắt buộc đã có trong artifact hoặc nguồn runtime được chủ động cung cấp; mapper proxy tồn tại; statement được nạp vào đúng factory; và ít nhất một truy vấn đại diện chạy trên môi trường smoke với dữ liệu kiểm chứng được.

Quy trình này tách rõ lỗi tài nguyên, lỗi đăng ký bean, lỗi mapping và lỗi cơ sở dữ liệu. Nhờ vậy, việc ứng dụng chạy được trong IDE sẽ được nối tiếp bằng bằng chứng rằng chính bản đóng gói cũng có thể hoạt động đúng trong môi trường triển khai.