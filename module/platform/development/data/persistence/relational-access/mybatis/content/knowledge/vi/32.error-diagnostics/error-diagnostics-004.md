# Không tìm thấy Mapper XML trong tài nguyên đóng gói

Một Mapper chạy được trong IDE nhưng lỗi khi chạy JAR thường cho thấy tài nguyên XML đã đi theo hai đường khác nhau. IDE có thể đưa một thư mục nguồn trực tiếp vào classpath, trong khi bản build chỉ đóng gói những thư mục được khai báo là tài nguyên. MyBatis cần đọc được Mapper XML bằng classloader hoặc cơ chế nạp tài nguyên của ứng dụng; việc nhìn thấy file trong cây mã nguồn chưa chứng minh ứng dụng đã mang theo file đó.

Bài này hướng dẫn chẩn đoán lỗi thiếu Mapper XML trong ứng dụng Java dùng MyBatis, từ vị trí file nguồn đến tài nguyên thực sự có trong JAR. Mục tiêu là xác định chính xác bước làm mất hoặc không nạp file, sửa cấu hình tương ứng và kiểm tra lại bản đóng gói sẽ triển khai.

## 1. Hiểu chuỗi nạp Mapper XML

Một file Mapper XML thường phải đi qua chuỗi sau:

```text
src/main/resources/mappers/OrderMapper.xml
                  |
                  | xử lý tài nguyên khi build
                  v
target/classes/mappers/OrderMapper.xml          Maven
build/resources/main/mappers/OrderMapper.xml    Gradle
                  |
                  | đóng gói
                  v
mappers/OrderMapper.xml                        JAR thông thường
BOOT-INF/classes/mappers/OrderMapper.xml       Spring Boot executable JAR
                  |
                  | classloader + cơ chế chọn tài nguyên
                  v
MyBatis đọc XML và đăng ký mapped statements
                  |
                  v
Gọi OrderMapper.countByStatus(...)
```

Đường dẫn trong JAR Spring Boot có tiền tố `BOOT-INF/classes/`, nhưng đường dẫn tài nguyên ứng dụng dùng để tra cứu vẫn là `mappers/OrderMapper.xml`. Trình nạp của Spring Boot ánh xạ nội dung tại vị trí đó vào classpath ứng dụng khi chạy đúng executable JAR.

Có bốn câu hỏi độc lập cần trả lời:

1. File nguồn nằm ở đâu và có thuộc tài nguyên của source set chính không?
2. File có xuất hiện trong đầu ra xử lý tài nguyên và artifact cuối cùng không?
3. Cấu hình lúc chạy có chọn được file đó không?
4. Factory MyBatis đang được Mapper sử dụng có đăng ký statement cần gọi không?

Không nên chuyển ngay sang sửa SQL hoặc `resultMap` khi câu hỏi thứ hai còn chưa có câu trả lời.

## 2. Đọc đúng dấu hiệu lỗi

Các thông báo dưới đây là dấu hiệu định hướng, không phải bằng chứng đủ để kết luận cùng một nguyên nhân.

| Dấu hiệu | Điều đã biết | Điều cần kiểm tra tiếp |
| --- | --- | --- |
| `Could not find resource mappers/OrderMapper.xml` | Một đường dẫn tài nguyên cụ thể không được tìm thấy | Đường dẫn, chữ hoa/thường, artifact, classloader |
| `Failed to parse mapping resource` | Quá trình nạp hoặc phân tích tài nguyên thất bại | Đọc nguyên nhân sâu nhất; có thể XML sai, kiểu Java không tồn tại hoặc tài nguyên bên trong bị thiếu |
| `Invalid bound statement (not found): com.example.order.OrderMapper.countByStatus` | Configuration đang dùng không có statement được gọi | XML có được nạp không, `namespace`, `id`, và đúng `SqlSessionFactory` chưa |
| Không tạo được bean Mapper | Chưa có Mapper bean sử dụng được | Quét interface, cấu hình Spring và chuỗi nguyên nhân; không mặc định là thiếu XML |
| Chạy IDE được, chạy JAR lỗi | Môi trường phát triển và artifact có khác biệt | Danh sách file trong JAR, profile build, lệnh khởi động và cấu hình runtime |

`Invalid bound statement` đặc biệt dễ gây chẩn đoán nhầm. XML có thể nằm đúng trong JAR nhưng khai báo sai `namespace`, sai `id`, hoặc được nạp vào một factory khác. Ngược lại, interface Mapper vẫn có thể được đăng ký thành bean dù XML SQL tương ứng chưa được nạp.

Khi đọc log, giữ lại cả chuỗi `Caused by`, tên tài nguyên và tên statement đầy đủ. Một thông báo bọc bên ngoài thường chỉ nói rằng khởi tạo bean thất bại.

## 3. Dùng một ví dụ tối thiểu để xác định đường dẫn mong đợi

Giả sử ứng dụng có cấu trúc sau:

```text
src/main/java/
└── com/example/order/
    └── OrderMapper.java

src/main/resources/
├── application.yml
└── mappers/
    └── OrderMapper.xml
```

Interface:

```java
package com.example.order;

import org.apache.ibatis.annotations.Param;

public interface OrderMapper {
    Long countByStatus(@Param("status") String status);
}
```

Mapper XML:

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="com.example.order.OrderMapper">
  <select id="countByStatus" resultType="java.lang.Long">
    SELECT COUNT(*)
    FROM orders
    WHERE status = #{status}
  </select>
</mapper>
```

Statement mong đợi là:

```text
com.example.order.OrderMapper.countByStatus
```

Trong ứng dụng Spring Boot dùng MyBatis Spring Boot Starter và một datasource, có thể khai báo rõ:

```yaml
mybatis:
  mapper-locations: classpath*:/mappers/**/*.xml
```

Đồng thời quét interface:

```java
package com.example;

import org.mybatis.spring.annotation.MapperScan;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
@MapperScan("com.example.order")
public class Application {
    public static void main(String[] args) {
        SpringApplication.run(Application.class, args);
    }
}
```

Hai cấu hình có nhiệm vụ khác nhau:

- `@MapperScan` tìm interface để đăng ký Mapper bean.
- `mapper-locations` chỉ định tài nguyên XML để nạp các khai báo SQL và ánh xạ.

MyBatis cũng có cơ chế nạp XML cùng đường dẫn package và cùng tên với interface khi đăng ký Mapper, chẳng hạn `com/example/order/OrderMapper.xml`. Cơ chế đó không có nghĩa MyBatis tự tìm mọi XML trong mọi thư mục. Với cách bố trí XML riêng dưới `mappers/`, hãy cấu hình nơi nạp một cách rõ ràng.

## 4. Kiểm tra artifact trước khi sửa cấu hình runtime

### 4.1. Kiểm tra đầu ra tài nguyên của công cụ build

Sau khi thực hiện quy trình build của dự án, kiểm tra file tương ứng. Ví dụ trong PowerShell:

```powershell
# Maven
Test-Path -LiteralPath '.\target\classes\mappers\OrderMapper.xml'

# Gradle
Test-Path -LiteralPath '.\build\resources\main\mappers\OrderMapper.xml'
```

Với Maven, tài nguyên chính thường được chép vào `target/classes`. Với Gradle Java plugin, đầu ra mặc định của tài nguyên chính thường là `build/resources/main`, còn class Java ở đầu ra khác. Không kết luận Gradle thiếu XML chỉ vì không thấy XML trong `build/classes/java/main`.

Nếu dự án đổi thư mục build hoặc cấu hình source set riêng, dùng đầu ra tương ứng. Trong dự án nhiều module, phải kiểm tra module sở hữu XML và module tạo artifact chạy thực tế.

### 4.2. Liệt kê nội dung JAR sẽ triển khai

Dùng `jar` từ JDK để đọc danh sách entry; không cần giải nén toàn bộ:

```powershell
# Thay tên bằng artifact thực tế của dự án.
jar tf '.\target\app.jar' |
    Select-String -SimpleMatch 'mappers/OrderMapper.xml'
```

Các kết quả hợp lệ thường gặp:

```text
mappers/OrderMapper.xml
```

hoặc, với Spring Boot executable JAR:

```text
BOOT-INF/classes/mappers/OrderMapper.xml
```

Đọc cả mã thoát và đầu ra của lệnh `jar` nếu lệnh thất bại. Không có dòng khớp do chỉ nhầm đường dẫn JAR khác với việc đã liệt kê thành công nhưng artifact thiếu XML.

Với Gradle, kiểm tra JAR thực tế trong `build/libs`. Một dự án có thể tạo cả JAR thông thường và executable JAR; triển khai nhầm artifact có thể làm thiếu dependency hoặc thay đổi cách khởi động.

### 4.3. Phân biệt XML của ứng dụng và XML trong dependency

Nếu XML nằm trong một module thư viện, JAR Spring Boot có thể chỉ hiển thị dependency tương ứng dưới `BOOT-INF/lib/`. Lệnh `jar tf app.jar` liệt kê entry của JAR ngoài, không liệt kê đệ quy mọi file trong các JAR lồng bên trong.

Khi đó, kiểm tra trực tiếp JAR thư viện được build hoặc được phân giải để xác nhận nó chứa XML, rồi xác nhận đúng phiên bản thư viện xuất hiện trong ứng dụng. Không kết luận thiếu XML chỉ vì không thấy tên XML khi tìm trong danh sách entry của JAR ngoài.

Nếu XML có trong JAR thư viện nhưng dependency không được đưa vào runtime, sửa dependency của module ứng dụng. Đặc biệt kiểm tra dependency chỉ có phạm vi test, cấu hình chỉ phục vụ biên dịch, hoặc exclusion làm mất thư viện khi đóng gói.

## 5. File không có trong JAR: sửa phần build

### 5.1. Đặt XML trong `src/main/resources`

Cách bố trí dễ kiểm soát là:

```text
src/main/resources/mappers/OrderMapper.xml
```

Với cấu hình Java thông thường của Maven hoặc Gradle, thư mục tài nguyên chính này được xử lý và đưa vào artifact. Không cần đặt XML cạnh file Java chỉ để MyBatis sử dụng được.

Một lỗi phổ biến là đặt XML tại:

```text
src/main/java/com/example/order/OrderMapper.xml
```

Trình biên dịch Java xử lý `.java`; việc một thư mục chứa mã Java không bảo đảm các file XML bên cạnh được đóng gói. IDE có thể che khuất khác biệt này bằng cách tự chép tài nguyên hoặc tạo classpath riêng.

Nếu chuyển XML sang `src/main/resources/com/example/order/OrderMapper.xml`, đường dẫn classpath vẫn là `com/example/order/OrderMapper.xml`. Tên thư mục nguồn `src/main/resources` không xuất hiện trong đường dẫn classpath.

### 5.2. Nếu bắt buộc giữ XML cạnh mã Java trong Maven

Có thể khai báo thêm nguồn tài nguyên, đồng thời giữ nguồn tài nguyên mặc định:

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
        <include>**/*Mapper.xml</include>
      </includes>
    </resource>
  </resources>
</build>
```

Mẫu trên giả định các file cần chép đều kết thúc bằng `Mapper.xml`. Nếu dự án có quy ước khác, sửa mẫu include để khớp tên thật. Giữ đường dẫn tương đối trong cây nguồn để XML vẫn có vị trí package mong đợi.

Nếu dự án đã có `<resources>`, hợp nhất cấu hình thay vì tạo một khối cạnh tranh. Kiểm tra các `includes`, `excludes`, profile và cấu hình plugin có thể ghi đè nguồn tài nguyên. Khai báo lại nguồn tài nguyên không đầy đủ có thể làm mất `application.yml` hoặc các tài nguyên đang được sử dụng.

`filtering=false` giúp giữ nội dung Mapper XML nguyên vẹn trong ví dụ. Nếu dự án cần resource filtering ở nơi khác, cấu hình riêng cho từng nhóm tài nguyên. Cú pháp `${...}` của MyBatis có thể xung đột với một số thiết lập lọc biến; đây là vấn đề biến đổi nội dung, khác với file hoàn toàn không được đóng gói.

### 5.3. Nếu bắt buộc giữ XML cạnh mã Java trong Gradle

Với Gradle Groovy DSL và Java plugin, có thể bổ sung nguồn cho tác vụ xử lý tài nguyên:

```groovy
tasks.named('processResources') {
    from('src/main/java') {
        include '**/*Mapper.xml'
    }
}
```

Cấu hình này bổ sung việc chép XML và vẫn giữ cơ chế xử lý `src/main/resources` hiện có. Điều chỉnh theo convention plugin hoặc cấu hình source set mà dự án thực sự dùng.

Nếu XML cùng đường dẫn tương đối đã tồn tại ở cả hai nguồn, xử lý bản trùng tại nguồn và thống nhất một nơi sở hữu. Không dùng tùy chọn bỏ qua mọi duplicate để che việc đóng gói hai bản Mapper khác nhau.

### 5.4. Kiểm tra các trường hợp làm mất tài nguyên khác

- XML đặt trong `src/test/resources`, nên chỉ có trên test classpath.
- File chưa được đưa vào hệ thống quản lý phiên bản, máy cá nhân có nhưng CI không có.
- Profile build làm thay đổi resource directory hoặc danh sách include/exclude.
- Bộ lọc đóng gói, cấu hình assembly, shading hoặc quy tắc loại tài nguyên bỏ XML.
- Docker image hoặc gói triển khai sao chép nhầm JAR cũ, nhầm module hoặc nhầm artifact.

Hãy kiểm tra artifact sau bước đóng gói cuối cùng. Việc XML xuất hiện ở thư mục trung gian chưa đủ nếu một bước sau đó tiếp tục biến đổi artifact.

## 6. File có trong JAR: sửa đường dẫn và cơ chế nạp

### 6.1. Dùng đường dẫn classpath, không dùng đường dẫn cây nguồn

Với file tại `src/main/resources/mappers/OrderMapper.xml`, các ví dụ sau khác nhau:

| Khai báo | Ý nghĩa |
| --- | --- |
| `classpath:/mappers/OrderMapper.xml` | Một tài nguyên theo đường dẫn classpath được Spring phân giải |
| `classpath*:/mappers/**/*.xml` | Dùng cơ chế tìm tài nguyên của Spring trên các vị trí classpath phù hợp |
| `file:./mappers/OrderMapper.xml` | File bên ngoài, tương đối với thư mục làm việc của tiến trình |
| `src/main/resources/mappers/OrderMapper.xml` | Đường dẫn cây nguồn, không phải vị trí tài nguyên chuẩn của bản đóng gói |

Với tài nguyên đã đóng gói, tránh phụ thuộc vào thư mục làm việc hay thư mục source trên máy phát triển. Nếu ứng dụng cố ý dùng XML bên ngoài, phải đưa file đó vào gói triển khai và cấu hình đường dẫn ngoài tương ứng.

Không thêm `BOOT-INF/classes` vào `mapper-locations` để khớp danh sách entry của executable JAR. Cấu hình cần mô tả đường dẫn trên classpath, không mô tả cấu trúc vật lý của file ZIP.

### 6.2. Phân biệt `classpath:` và `classpath*:`

Trong cơ chế phân giải tài nguyên của Spring, tiền tố `classpath*:` hữu ích khi các Mapper XML phân bố ở nhiều classpath root, đặc biệt khi nhiều dependency đều có thư mục `mappers`.

```yaml
mybatis:
  mapper-locations: classpath*:/mappers/**/*.xml
```

Phần thư mục cố định `mappers/` giúp giới hạn vùng tìm kiếm. Tránh mở rộng thành mọi XML trên toàn classpath chỉ để một file được tìm thấy; ứng dụng có thể kéo thêm Mapper ngoài ý muốn hoặc gặp khai báo trùng.

Đổi từ `classpath:` sang `classpath*:` không thể khôi phục một file đã bị loại khỏi artifact. Trước tiên phải chứng minh file tồn tại trong runtime classpath.

### 6.3. Kiểm tra chữ hoa/thường

Các đường dẫn sau không nên được xem là tương đương:

```text
mappers/OrderMapper.xml
mappers/ordermapper.xml
Mappers/OrderMapper.xml
```

Máy phát triển Windows có thể làm sai khác chữ hoa/thường khó nhận ra khi truy cập file trực tiếp. Entry trong JAR và tra cứu tài nguyên phải dùng tên chính xác; môi trường triển khai Linux cũng thường làm lộ sai khác này.

Nếu chỉ đổi chữ hoa/thường trong tên file, xác nhận thay đổi đã thực sự được hệ thống quản lý phiên bản ghi nhận và xuất hiện trong artifact mới.

### 6.4. Không áp dụng cú pháp Spring cho MyBatis thuần

Trong ứng dụng MyBatis thuần, có thể đăng ký XML bằng `mybatis-config.xml`:

```xml
<mappers>
  <mapper resource="mappers/OrderMapper.xml"/>
</mappers>
```

Đây là một đường dẫn tài nguyên classpath chính xác. Không thay bằng:

```xml
<!-- Không phải cú pháp pattern của thuộc tính resource trong MyBatis. -->
<mapper resource="classpath*:/mappers/**/*.xml"/>
```

`classpath*:` và mẫu `**` trong ví dụ Spring được xử lý bởi cơ chế tài nguyên Spring. Thuộc tính `resource` của MyBatis không tự cung cấp cùng cơ chế đó.

Nếu ứng dụng tạo `SqlSessionFactory` bằng Java thuần, kiểm tra `mybatis-config.xml` thực sự được truyền cho `SqlSessionFactoryBuilder` là file nào. Sửa một file cấu hình chưa được dùng sẽ không thay đổi kết quả.

## 7. Spring Boot: kiểm tra factory nào thực sự nhận XML

Cấu hình trong `application.yml` chỉ có tác dụng khi thành phần tạo factory đọc và sử dụng cấu hình đó. Một ứng dụng tự tạo `SqlSessionFactory` có thể đã thay thế đường tự cấu hình thông thường của Starter.

Ví dụ khi cấu hình thủ công bằng MyBatis Spring:

```java
SqlSessionFactoryBean factoryBean = new SqlSessionFactoryBean();
factoryBean.setDataSource(dataSource);
factoryBean.setMapperLocations(
    new PathMatchingResourcePatternResolver()
        .getResources("classpath*:/mappers/**/*.xml")
);
SqlSessionFactory sqlSessionFactory = factoryBean.getObject();
```

Các kiểu trong đoạn trên là `org.mybatis.spring.SqlSessionFactoryBean` và `org.springframework.core.io.support.PathMatchingResourcePatternResolver`. Đoạn mã minh họa điểm gắn tài nguyên; khi dùng trong cấu hình thật, cần đăng ký bean và các thành phần giao dịch theo cấu trúc ứng dụng.

Không tạo thêm factory chỉ để chữa lỗi tìm XML khi Starter đã cấu hình đúng factory đang dùng. Trước hết xác định ứng dụng đang dùng cấu hình tự động hay tự cấu hình.

Với nhiều datasource, kiểm tra đồng thời:

- Mỗi factory được gán đúng tập XML.
- `@MapperScan` của từng nhóm interface trỏ đến đúng `sqlSessionFactoryRef` hoặc session template tương ứng.
- Statement cần gọi có trong `Configuration` của chính factory mà Mapper đang dùng.

Một XML được nạp thành công vào factory A không giúp Mapper đang liên kết với factory B tìm thấy SQL.

Cũng cần kiểm tra profile đang hoạt động và các giá trị cấu hình được ghi đè bởi biến môi trường, tham số dòng lệnh hoặc file cấu hình ngoài. Nội dung đúng trong `application.yml` của source chưa chứng minh giá trị runtime cũng giống như vậy.

## 8. Xác minh ở ba mức

### 8.1. Mức tài nguyên: classloader có đọc được file không?

Một kiểm tra tạm thời trong ngữ cảnh ứng dụng có thể dùng:

```java
String resourceName = "mappers/OrderMapper.xml";
ClassLoader loader = OrderMapper.class.getClassLoader();
java.net.URL location = loader.getResource(resourceName);

if (location == null) {
    throw new IllegalStateException("Missing resource: " + resourceName);
}
```

Với `ClassLoader.getResource`, dùng đường dẫn không có dấu `/` ở đầu. Kiểm tra này trả lời liệu classloader gắn với Mapper có nhìn thấy tài nguyên hay không; nó chưa chứng minh XML đã được MyBatis phân tích hoặc đăng ký.

Không biến URL trả về thành `java.io.File` với giả định mọi tài nguyên đều là file vật lý. Bên trong JAR, tài nguyên thường cần được đọc qua URL, stream hoặc abstraction tài nguyên của Spring.

### 8.2. Mức cấu hình: statement đã đăng ký chưa?

Trong một kiểm thử tích hợp Spring Boot dùng JUnit 5, có thể kiểm tra:

```java
@SpringBootTest
class MapperPackagingTest {
    @Autowired
    private SqlSessionFactory sqlSessionFactory;

    @Test
    void registersOrderStatement() {
        String statement =
            "com.example.order.OrderMapper.countByStatus";

        assertTrue(
            sqlSessionFactory.getConfiguration().hasStatement(statement),
            "Mapped statement is missing: " + statement
        );
    }
}
```

Các import chính:

```java
import org.apache.ibatis.session.SqlSessionFactory;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

import static org.junit.jupiter.api.Assertions.assertTrue;
```

Ví dụ giả định ứng dụng có một factory và môi trường test đã cấu hình được datasource cần thiết. Với nhiều factory, inject factory cụ thể bằng qualifier phù hợp. Nếu kiểm thử đã lỗi khi khởi tạo context, đọc nguyên nhân khởi tạo trước khi phân tích assertion.

Kiểm tra `hasStatement` hữu ích vì không cần gọi truy vấn để chứng minh statement được đăng ký. Tuy nhiên, nó không chứng minh SQL tương thích với database, ánh xạ kết quả chính xác hoặc giao dịch hoạt động đúng.

### 8.3. Mức triển khai: chạy đúng artifact

Một kiểm thử chạy trên test classpath có thể thấy tài nguyên mà JAR sản xuất không có. Vì vậy, hoàn tất xác minh bằng artifact cuối cùng:

1. Dùng quy trình build sạch của dự án để tránh đầu ra cũ che mất cấu hình sai.
2. Liệt kê JAR cuối cùng và xác nhận XML ở vị trí mong đợi.
3. Với Spring Boot executable JAR, chạy theo cơ chế được đóng gói hỗ trợ, thường là `java -jar app.jar`.
4. Khởi động với profile và cấu hình tương đương môi trường đích.
5. Thực hiện một luồng đọc dữ liệu an toàn đi qua Mapper cần kiểm tra trên database kiểm thử.

Không chạy executable JAR như một JAR classpath thông thường rồi giả định class Java và dependency bên trong sẽ tự xuất hiện. Cơ chế launcher quyết định cách đưa các thành phần lồng trong JAR lên runtime classpath.

Nếu triển khai qua container, xác minh bản JAR đã được đưa vào image và image đang chạy là bản vừa build. Kết quả kiểm tra một file ở máy phát triển không xác nhận nội dung của container đang phục vụ.

## 9. Quy trình chẩn đoán theo nhánh

```text
Mapper lỗi khi khởi động hoặc khi gọi phương thức
                  |
                  v
XML có trong artifact/dependency runtime không?
        | Không                         | Có
        v                               v
Kiểm tra resource directory,     Classloader nhìn thấy XML không?
include/exclude, module,                | Không             | Có
artifact triển khai                    v                   v
                              Đường dẫn, chữ hoa,    XML có được nạp vào
                              dependency, launcher   factory đang dùng không?
                                                        | Không        | Có
                                                        v              v
                                                 mapper-locations,  Kiểm tra namespace,
                                                 cấu hình thủ công, id và factory gắn
                                                 profile runtime    với Mapper
```

Sau mỗi thay đổi, kiểm tra lại đúng nhánh vừa sửa. Ví dụ, nếu sửa Maven để chép XML, bằng chứng đầu tiên cần có là entry xuất hiện trong JAR mới. Chỉ chỉnh thêm `mapper-locations` nếu XML đã có nhưng cơ chế nạp vẫn chưa chọn đúng file.

Không xử lý lỗi này bằng cách thêm hàng loạt annotation, đổi tên method hoặc bật các tùy chọn nạp chậm khi chưa xác định file bị mất ở đâu. Các thay đổi đó có thể làm biểu hiện lỗi khác đi nhưng không sửa chuỗi đóng gói và nạp tài nguyên.

## 10. Tình huống thực tế

### Tình huống A: IDE chạy được, Maven JAR thiếu XML

**Hiện trạng:** `OrderMapper.xml` nằm trong `src/main/java/com/example/order`; artifact chỉ có `OrderMapper.class`.

**Nguyên nhân:** file XML chưa thuộc nguồn tài nguyên Maven được đóng gói. IDE đang tạo điều kiện chạy khác với bản build.

**Cách sửa:** chuyển XML sang `src/main/resources` với đường dẫn phù hợp, hoặc khai báo bổ sung nguồn tài nguyên nếu dự án yêu cầu giữ XML cạnh Java.

**Bằng chứng sửa thành công:** XML có trong `target/classes`, trong JAR cuối cùng, và statement xuất hiện trong factory khi chạy artifact mới.

### Tình huống B: XML trong JAR nhưng pattern sai

**Hiện trạng:** JAR có `BOOT-INF/classes/mappers/order/OrderMapper.xml`, cấu hình lại dùng `classpath:/mapper/*.xml`.

**Nguyên nhân:** sai tên thư mục và không khớp cấu trúc thư mục con của file.

**Cách sửa:** cấu hình pattern tương ứng, chẳng hạn `classpath*:/mappers/**/*.xml`, sau khi xác nhận đây là vùng Mapper cần nạp.

**Bằng chứng sửa thành công:** cơ chế phân giải tài nguyên chọn đúng XML và factory đăng ký `com.example.order.OrderMapper.countByStatus`.

### Tình huống C: XML được nạp nhưng vẫn `Invalid bound statement`

**Hiện trạng:** XML dùng `namespace="com.example.orders.OrderMapper"`, còn interface là `com.example.order.OrderMapper`.

**Nguyên nhân:** statement được khai báo dưới tên khác với phương thức Mapper cần gọi.

**Cách sửa:** đồng bộ `namespace` với tên đầy đủ của interface và `id` với tên phương thức. Nếu tên đã đúng, kiểm tra tiếp factory mà Mapper được liên kết.

**Bằng chứng sửa thành công:** `hasStatement` trả về đúng với tên statement đầy đủ trong factory sử dụng thực tế.

## 11. Tiêu chí hoàn tất

Một lỗi không tìm thấy Mapper XML được coi là xử lý xong khi có đủ các bằng chứng phù hợp với ứng dụng:

- File nguồn thuộc quy trình tài nguyên chính của module sở hữu.
- Artifact hoặc dependency runtime chứa XML với đường dẫn và chữ hoa/thường chính xác.
- Cơ chế khởi động đưa artifact đó lên classpath đúng cách.
- Cấu hình hiệu lực lúc chạy chọn được tài nguyên.
- Factory gắn với Mapper đăng ký đúng `namespace.id`.
- Luồng sử dụng Mapper chạy được trong môi trường kiểm thử từ bản đóng gói mới.

Thứ tự kiểm tra này giúp giữ việc sửa lỗi sát nguyên nhân: trước hết chứng minh file được mang theo ứng dụng, sau đó chứng minh MyBatis đã nạp và sử dụng đúng khai báo SQL của file đó.