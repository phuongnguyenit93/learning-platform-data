# Nạp cấu hình từ classpath bằng Resources

## 1. Mục tiêu của việc nạp cấu hình

Một ứng dụng Java dùng MyBatis cần đọc cấu hình trước khi tạo `SqlSessionFactory`. Cấu hình có thể khai báo nguồn dữ liệu, giao dịch, thiết lập ánh xạ và những Mapper chứa SQL do ứng dụng tự viết.

Trong chương **Thiết lập** của module **MYBATIS**, lớp `org.apache.ibatis.io.Resources` giúp tìm và mở các tài nguyên của ứng dụng qua classloader. Đây là cách thường dùng để nạp `mybatis-config.xml` từ classpath mà không phụ thuộc thư mục hiện tại của tiến trình.

Sau bài học, người học cần thực hiện được các việc sau:

- Đặt cấu hình và Mapper XML vào đúng vùng tài nguyên.
- Phân biệt đường dẫn classpath với đường dẫn hệ thống tệp.
- Mở cấu hình bằng `Resources` và dựng `SqlSessionFactory`.
- Chọn đúng cách đọc ký tự và đóng tài nguyên.
- Xác định lỗi nằm ở việc tìm tài nguyên, phân tích XML, nạp Mapper hay kết nối cơ sở dữ liệu.

Nạp được file là bước đầu của chuỗi cấu hình. Để tham số và kết quả được ánh xạ nhất quán, MyBatis còn phải đọc đúng Mapper, tìm đúng kiểu Java và thực thi trên nguồn dữ liệu hợp lệ.

## 2. Classpath là gì trong ngữ cảnh này?

Classpath là các vị trí mà cơ chế nạp của Java sử dụng để tìm lớp và tài nguyên. Một tài nguyên có thể nằm trong thư mục lớp đã biên dịch hoặc bên trong JAR; nó không nhất thiết tồn tại như một file độc lập trên đĩa.

Cấu trúc nguồn thường gặp:

```text
src/
  main/
    java/
      com/
        example/
          App.java
          persistence/
            HealthMapper.java
    resources/
      mybatis-config.xml
      mapper/
        HealthMapper.xml
```

Sau bước đóng gói thông thường, các tài nguyên được đưa vào vùng classpath tương ứng:

```text
classpath root/
  com/example/App.class
  com/example/persistence/HealthMapper.class
  mybatis-config.xml
  mapper/HealthMapper.xml
```

Vì thế, tên tài nguyên để mở là:

```java
Resources.getResourceAsReader("mybatis-config.xml");
```

Không phải:

```java
Resources.getResourceAsReader("src/main/resources/mybatis-config.xml");
```

`src/main/resources` là vị trí trong cây mã nguồn. Nó thường được công cụ build dùng làm đầu vào để sao chép tài nguyên, không phải một phần của tên tài nguyên lúc ứng dụng chạy.

### Bảng đối chiếu đường dẫn

| Tài nguyên trong mã nguồn | Tên dùng khi nạp từ classpath |
| --- | --- |
| `src/main/resources/mybatis-config.xml` | `mybatis-config.xml` |
| `src/main/resources/mybatis/config.xml` | `mybatis/config.xml` |
| `src/main/resources/mapper/HealthMapper.xml` | `mapper/HealthMapper.xml` |
| `src/main/resources/config/database.properties` | `config/database.properties` |

Dùng dấu `/` để phân tách thành phần trong tên tài nguyên, kể cả khi phát triển trên Windows. Không dùng đường dẫn tuyệt đối của máy phát triển làm tên tài nguyên classpath.

## 3. Resources làm gì và không làm gì?

`Resources` là lớp tiện ích của MyBatis để mở tài nguyên, URL hoặc nạp một số loại dữ liệu liên quan. Với cấu hình nằm trong classpath, các phương thức thường gặp gồm:

| Phương thức | Giá trị nhận được | Khi phù hợp |
| --- | --- | --- |
| `getResourceAsReader` | `Reader` | Đọc tài nguyên dưới dạng ký tự |
| `getResourceAsStream` | `InputStream` | Đọc byte hoặc để parser xử lý encoding |
| `getResourceURL` | `URL` | Kiểm tra vị trí tài nguyên mà classloader tìm thấy |
| `getResourceAsProperties` | `Properties` | Đọc properties theo quy tắc của phương thức nạp tương ứng |

`Resources` không tự xây dựng `SqlSessionFactory`, không tự tạo schema và không chứng minh thông tin đăng nhập cơ sở dữ liệu là đúng.

Luồng trách nhiệm có thể biểu diễn như sau:

```mermaid
flowchart LR
    A[Tên tài nguyên classpath] --> B[Resources mở Reader hoặc InputStream]
    B --> C[SqlSessionFactoryBuilder đọc cấu hình]
    C --> D[Configuration và các Mapper được nạp]
    D --> E[SqlSessionFactory]
    E --> F[Mở phiên và gọi Mapper]
    F --> G[JDBC và cơ sở dữ liệu]
```

Nếu không tìm được file ở bước mở tài nguyên, chưa cần kiểm tra câu SQL nghiệp vụ. Nếu XML đã đọc được nhưng driver không tồn tại, lỗi thuộc giai đoạn sau.

## 4. Cách nạp cơ bản bằng Reader

Mẫu MyBatis thuần thường dùng:

```java
import java.io.IOException;
import java.io.Reader;
import org.apache.ibatis.io.Resources;
import org.apache.ibatis.session.SqlSessionFactory;
import org.apache.ibatis.session.SqlSessionFactoryBuilder;

public final class MyBatisBootstrap {
    private MyBatisBootstrap() {
    }

    public static SqlSessionFactory createFactory() throws IOException {
        String resource = "mybatis-config.xml";
        try (Reader reader = Resources.getResourceAsReader(resource)) {
            return new SqlSessionFactoryBuilder().build(reader);
        }
    }
}
```

Các bước diễn ra:

1. `Resources` tìm `mybatis-config.xml` qua cơ chế classloader mà MyBatis sử dụng.
2. Một `Reader` được mở để cung cấp ký tự cho builder.
3. Builder phân tích cấu hình và nạp các Mapper đã khai báo.
4. Factory được trả về sau khi quá trình dựng thành công.
5. Tài nguyên đọc được đóng khi kết thúc khối `try`.

Không mở một Reader duy nhất rồi giữ lại để nhiều luồng cùng xây cấu hình. Reader có trạng thái vị trí đọc; sau khi đã đọc hoặc đóng, nó không phải nguồn có thể tái sử dụng tùy ý.

Factory đã dựng không cần giữ Reader sống để phục vụ từng truy vấn. Ứng dụng thường giữ factory để mở các phiên ngắn hạn, thay vì đọc lại XML cho mỗi request.

## 5. Ví dụ có thể ghép thành ứng dụng MyBatis thuần

### 5.1. Điều kiện của ví dụ

Ví dụ dùng:

- Thư viện MyBatis trong classpath.
- JDBC driver H2 trong runtime classpath.
- Cấu hình và Mapper XML được sao chép vào vùng tài nguyên của ứng dụng.
- Java có hỗ trợ `try-with-resources`.

Tọa độ thư viện tương ứng là `org.mybatis:mybatis` và `com.h2database:h2`. Phiên bản được chọn theo cơ chế quản lý phụ thuộc của dự án; bài học này tập trung vào nạp tài nguyên, không quy định phiên bản mới nhất.

H2 chạy trong bộ nhớ được dùng để giảm phần thiết lập máy chủ cơ sở dữ liệu. Trong ứng dụng thực, thay nguồn dữ liệu theo môi trường và quản lý vòng đời kết nối thích hợp.

### 5.2. File mybatis-config.xml

Đặt nội dung dưới đây tại `src/main/resources/mybatis-config.xml` trong ứng dụng minh họa:

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE configuration
  PUBLIC "-//mybatis.org//DTD Config 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-config.dtd">
<configuration>
  <settings>
    <setting name="mapUnderscoreToCamelCase" value="true"/>
    <setting name="defaultStatementTimeout" value="5"/>
  </settings>

  <environments default="local">
    <environment id="local">
      <transactionManager type="JDBC"/>
      <dataSource type="UNPOOLED">
        <property name="driver" value="org.h2.Driver"/>
        <property name="url"
                  value="jdbc:h2:mem:resources_demo;DB_CLOSE_DELAY=-1"/>
        <property name="username" value="sa"/>
        <property name="password" value=""/>
      </dataSource>
    </environment>
  </environments>

  <mappers>
    <mapper resource="mapper/HealthMapper.xml"/>
  </mappers>
</configuration>
```

Thông tin `sa` và mật khẩu rỗng chỉ thuộc cơ sở dữ liệu H2 cục bộ của ví dụ. `UNPOOLED` được chọn để cấu hình gọn; không suy ra rằng ứng dụng phục vụ tải thực tế nên luôn tạo kết nối theo cách này.

`DB_CLOSE_DELAY=-1` giữ cơ sở dữ liệu H2 trong bộ nhớ sau khi kết nối cuối cùng đóng, cho tới khi cơ sở dữ liệu được tắt hoặc tiến trình kết thúc. Với truy vấn hằng số dưới đây, chưa cần tạo bảng.

Thứ tự các nhóm trong `mybatis-config.xml` phải phù hợp cấu trúc XML MyBatis: ví dụ đặt `settings` trước `environments` và `mappers` ở sau.

### 5.3. Interface Mapper

Đặt lớp trong package `com.example.persistence`:

```java
package com.example.persistence;

public interface HealthMapper {
    int ping();
}
```

### 5.4. File Mapper XML

Đặt tại `src/main/resources/mapper/HealthMapper.xml`:

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="com.example.persistence.HealthMapper">
  <select id="ping" resultType="int">
    SELECT 1
  </select>
</mapper>
```

`namespace` trùng tên đầy đủ của interface; `id="ping"` trùng tên phương thức. Trong mô hình đăng ký XML này, MyBatis có thể liên kết namespace với interface tương ứng khi interface tồn tại trong classpath.

Không cần annotation `@Mapper` của cơ chế quét Spring để chạy ví dụ MyBatis thuần này. Việc nạp đã được thể hiện bằng `<mapper resource="..."/>`.

### 5.5. Mã khởi chạy

```java
package com.example;

import java.io.IOException;
import java.io.Reader;
import com.example.persistence.HealthMapper;
import org.apache.ibatis.io.Resources;
import org.apache.ibatis.session.SqlSession;
import org.apache.ibatis.session.SqlSessionFactory;
import org.apache.ibatis.session.SqlSessionFactoryBuilder;

public final class App {
    private App() {
    }

    public static void main(String[] args) throws IOException {
        SqlSessionFactory factory;
        try (Reader reader =
                Resources.getResourceAsReader("mybatis-config.xml")) {
            factory = new SqlSessionFactoryBuilder().build(reader);
        }

        try (SqlSession session = factory.openSession()) {
            HealthMapper mapper = session.getMapper(HealthMapper.class);
            int result = mapper.ping();
            if (result != 1) {
                throw new IllegalStateException("Kết quả kiểm tra không đúng");
            }
            System.out.println("MyBatis đã nạp cấu hình và truy vấn thành công");
        }
    }
}
```

Khi chương trình in thông báo thành công, nó đã đi qua nhiều bước: tìm cấu hình, phân tích XML, nạp Mapper, tìm driver, lấy kết nối, thực thi `SELECT 1` và chuyển kết quả về `int`.

Truy vấn này chứng minh đường đi cơ bản hoạt động. Nó chưa chứng minh schema nghiệp vụ, giao dịch nhiều bước, TypeHandler tùy chỉnh, cache hoặc truy vấn phức tạp đã đúng.

## 6. Đường dẫn Mapper không tự tương đối với file cấu hình

Giả sử cấu trúc tài nguyên là:

```text
src/main/resources/
  mybatis/
    mybatis-config.xml
    mapper/
      HealthMapper.xml
```

Ứng dụng mở cấu hình bằng:

```java
Resources.getResourceAsReader("mybatis/mybatis-config.xml");
```

Trong XML, đường dẫn Mapper cần là:

```xml
<mappers>
  <mapper resource="mybatis/mapper/HealthMapper.xml"/>
</mappers>
```

Thuộc tính `resource` của Mapper là tên tài nguyên classpath. Không tự hiểu `mapper/HealthMapper.xml` là đường dẫn tương đối với thư mục chứa `mybatis-config.xml`.

Quy tắc tương tự áp dụng khi dùng `<properties resource="..."/>`: tên được tìm theo cơ chế tài nguyên classpath, không phải dựa vào vị trí file cấu hình hiện tại.

Điều này giải thích một lỗi phổ biến: ứng dụng đọc được cấu hình nhưng báo thiếu Mapper sau khi chuyển file cấu hình vào một thư mục con.

## 7. Reader, InputStream và encoding

### 7.1. Reader đã giải mã byte thành ký tự

Khi builder nhận một `Reader`, dữ liệu đã được giải mã thành ký tự trước khi XML parser sử dụng. Dòng `encoding="UTF-8"` trong XML không thể sửa lại những ký tự đã bị giải mã sai từ trước.

`Resources.getResourceAsReader` sử dụng charset đã thiết lập cho `Resources`, hoặc charset mặc định của môi trường Java khi không chỉ định. Không nên dựa vào việc charset mặc định tình cờ giống nhau giữa máy phát triển và nơi triển khai.

Nếu XML chỉ chứa ký tự ASCII, lỗi encoding có thể bị che khuất. Khi thêm chú thích hoặc giá trị tiếng Việt, vấn đề mới lộ ra.

### 7.2. Chỉ định UTF-8 cho lần đọc cụ thể

Có thể mở byte stream bằng `Resources` rồi tạo Reader với charset tường minh:

```java
import java.io.InputStreamReader;
import java.io.Reader;
import java.nio.charset.StandardCharsets;

SqlSessionFactory factory;
try (Reader reader = new InputStreamReader(
        Resources.getResourceAsStream("mybatis-config.xml"),
        StandardCharsets.UTF_8)) {
    factory = new SqlSessionFactoryBuilder().build(reader);
}
```

Reader bao ngoài sở hữu stream bên dưới; đóng Reader sẽ đóng stream. Cách này cho biết rõ file được lưu UTF-8 và được đọc bằng UTF-8, đồng thời không thay đổi charset dùng chung của lớp `Resources`.

Nếu tài nguyên thực tế dùng encoding khác, phải chọn charset phù hợp hoặc chuẩn hóa file trước. Chỉ thêm `UTF_8` vào mã không tự chuyển dữ liệu cũ thành UTF-8.

### 7.3. Để XML parser đọc trực tiếp InputStream

Builder cũng nhận `InputStream`:

```java
import java.io.InputStream;

SqlSessionFactory factory;
try (InputStream input =
        Resources.getResourceAsStream("mybatis-config.xml")) {
    factory = new SqlSessionFactoryBuilder().build(input);
}
```

Trong cách này, XML parser nhận byte và xử lý encoding theo quy tắc XML, bao gồm thông tin khai báo encoding và dấu hiệu nhận diện liên quan.

Cần bảo đảm khai báo XML phù hợp với encoding thật của file. Đây là khác biệt quan trọng với Reader: khi nhận Reader, parser không còn quyền chọn cách giải mã byte ban đầu.

### 7.4. Thiết lập charset chung khi bootstrap

Một lựa chọn khác là:

```java
Resources.setCharset(StandardCharsets.UTF_8);
```

Sau đó, các lời gọi `getResourceAsReader` sử dụng charset này. Đây là thiết lập dùng chung của lớp tiện ích trong phạm vi classloader nạp lớp đó, không phải tùy chọn riêng cho một request.

Nếu chọn cách này, đặt nhất quán trong giai đoạn khởi tạo. Không đổi charset qua lại giữa nhiều request để đọc các file khác encoding; hãy dùng Reader có charset tường minh cho từng tài nguyên cần khác biệt.

## 8. Nạp properties và truyền biến môi trường cho builder

### 8.1. Tài nguyên properties trong classpath

Giả sử XML thay các giá trị kết nối bằng placeholder:

```xml
<properties resource="config/database.properties"/>

<!-- Các phần tử khác của configuration nằm ở đúng thứ tự. -->
```

Trong phần data source:

```xml
<property name="driver" value="${jdbc.driver}"/>
<property name="url" value="${jdbc.url}"/>
<property name="username" value="${jdbc.username}"/>
<property name="password" value="${jdbc.password}"/>
```

File `config/database.properties` cũng phải có trong runtime classpath. Việc tìm được XML chính không chứng minh các tài nguyên mà nó tham chiếu đều tồn tại.

### 8.2. Truyền Properties trực tiếp

Có thể đọc giá trị từ môi trường chạy và truyền vào builder:

```java
Properties variables = new Properties();
variables.setProperty("jdbc.driver", "org.postgresql.Driver");
variables.setProperty("jdbc.url", requireEnvironment("APP_JDBC_URL"));
variables.setProperty("jdbc.username", requireEnvironment("APP_JDBC_USERNAME"));
variables.setProperty("jdbc.password", requireEnvironment("APP_JDBC_PASSWORD"));

try (Reader reader = new InputStreamReader(
        Resources.getResourceAsStream("mybatis-config.xml"),
        StandardCharsets.UTF_8)) {
    return new SqlSessionFactoryBuilder()
        .build(reader, "production", variables);
}
```

Trong ví dụ này, XML cần có environment `id="production"` và các placeholder tương ứng; đây là biến thể triển khai, không dùng nguyên trạng với environment `local` của ví dụ H2.

Hàm hỗ trợ có thể là:

```java
private static String requireEnvironment(String name) {
    String value = System.getenv(name);
    if (value == null) {
        throw new IllegalStateException("Thiếu biến môi trường: " + name);
    }
    return value;
}
```

`Properties` thuộc `java.util`. Kiểm tra thiếu giá trị trước khi gọi `setProperty` cũng giúp thông báo lỗi dễ hiểu hơn việc để giá trị `null` đi sâu vào quá trình bootstrap.

Với cơ chế properties của MyBatis, giá trị trong nội dung `<properties>` được áp dụng trước, tài nguyên `resource` hoặc `url` được áp dụng tiếp, và `Properties` truyền vào builder được áp dụng sau cùng. Cần phân biệt thứ tự này với cơ chế cấu hình của Spring Boot khi có lớp tích hợp bên ngoài.

### 8.3. Encoding của file properties là một vấn đề riêng

`Resources.getResourceAsProperties` nạp properties qua cơ chế `Properties.load(InputStream)`. Quy tắc ký tự của API này không giống việc đọc XML UTF-8 bằng Reader; dữ liệu ngoài tập ký tự tương ứng cần được biểu diễn bằng escape Unicode theo quy tắc properties.

Nếu chủ động đọc một file properties UTF-8, có thể dùng:

```java
Properties variables = new Properties();
try (Reader reader = new InputStreamReader(
        Resources.getResourceAsStream("config/messages.properties"),
        StandardCharsets.UTF_8)) {
    variables.load(reader);
}
```

Việc gọi `Resources.setCharset(UTF_8)` cho Reader không có nghĩa mọi phương thức nạp properties hoặc mọi tài nguyên tham chiếu trong XML đều đổi cách giải mã theo. Chọn đúng API cho đúng định dạng tài nguyên.

## 9. Classloader và cú pháp tên tài nguyên

### 9.1. Không dùng prefix của framework khác một cách máy móc

Trong một số framework, chuỗi `classpath:mybatis-config.xml` có ý nghĩa đặc biệt. Với `Resources.getResourceAsReader`, nên truyền tên tài nguyên trực tiếp:

```java
Resources.getResourceAsReader("mybatis-config.xml");
```

Không giả định lớp tiện ích này phân tích prefix `classpath:` giống một bộ nạp tài nguyên của Spring. Tương tự, không truyền `file:` rồi mong API tìm classpath tự chuyển sang đọc file hệ thống.

### 9.2. Dùng tên từ gốc classpath

Để cách viết nhất quán, dùng `mybatis/mybatis-config.xml` thay vì dựa vào hành vi chấp nhận dấu `/` đầu chuỗi của từng API nạp tài nguyên.

Các API Java có quy tắc khác nhau: `Class.getResource` có khái niệm tên tương đối theo package, trong khi tên tài nguyên qua classloader thường được hiểu từ gốc. Khi dùng `Resources`, hãy coi tên tài nguyên là tên từ gốc classpath và không suy ra package của lớp gọi sẽ được tự thêm vào.

### 9.3. Classloader tường minh khi cần

`Resources` có các overload nhận classloader:

```java
ClassLoader loader = App.class.getClassLoader();
try (Reader reader = Resources.getResourceAsReader(
        loader, "mybatis-config.xml")) {
    SqlSessionFactory factory =
        new SqlSessionFactoryBuilder().build(reader);
}
```

Cách này có thể hữu ích khi ứng dụng chạy trong môi trường có nhiều classloader. MyBatis còn có cơ chế lựa chọn và thử các classloader liên quan; không nên dựa vào một thứ tự phỏng đoán để xử lý tài nguyên trùng tên.

Truyền classloader cho lần mở XML chính cũng không nên được hiểu là đã cấu hình tường minh toàn bộ cơ chế nạp lớp và tài nguyên phát sinh ở mọi tầng. Nếu môi trường triển khai có cấu trúc nạp đặc biệt, cần xác nhận cả Mapper, driver và các tài nguyên tham chiếu đều nhìn thấy được khi bootstrap.

## 10. Đóng gói JAR và lý do không chuyển tài nguyên thành File

Một tài nguyên trong thư mục lớp có thể có URL dạng `file:...`, nhưng cùng tài nguyên đó khi đóng gói có thể có URL dạng `jar:...` hoặc dạng do classloader của môi trường chạy cung cấp.

Vì vậy, không dùng cách sau như giải pháp chung:

```java
// Không phải mọi classpath resource đều là file độc lập.
URL url = Resources.getResourceURL("mybatis-config.xml");
File file = new File(url.getFile());
```

Đường dẫn lấy từ URL còn có thể được mã hóa. Quan trọng hơn, entry bên trong JAR không phải một file hệ thống riêng để mở theo cách này.

Đọc qua `Reader` hoặc `InputStream` giữ nguyên khả năng làm việc với tài nguyên classpath bất kể nó nằm trong thư mục hay archive.

### Tài nguyên phải có trong sản phẩm đã đóng gói

Nếu IDE chạy được nhưng bản JAR thất bại, hãy kiểm tra:

- Công cụ build có sao chép `src/main/resources` không.
- Có cấu hình loại trừ XML hoặc properties khỏi sản phẩm không.
- Tên file và chữ hoa/thường có khớp không.
- Có đặt nhầm file chỉ vào `src/test/resources` không.
- Artifact đang chạy có phải artifact vừa được tạo không.

Với JAR thực thi có cấu trúc riêng như ứng dụng Spring Boot, tài nguyên có thể nằm dưới vùng nội bộ như `BOOT-INF/classes`. Tên logic dùng với classloader của ứng dụng vẫn là tên tài nguyên từ gốc ứng dụng, chẳng hạn `mybatis-config.xml`; không tự thêm đường dẫn nội bộ đó vào mọi lời gọi `Resources`.

## 11. Kiểm tra vị trí tài nguyên trước khi dựng factory

Khi cần chẩn đoán, có thể quan sát URL mà MyBatis tìm thấy:

```java
import java.net.URL;

URL location = Resources.getResourceURL("mybatis-config.xml");
System.out.println("Vị trí cấu hình: " + location);
```

Thông tin này hữu ích để phát hiện file cấu hình được nạp từ nhầm thư mục test hoặc dependency.

Nếu có nhiều tài nguyên trùng tên, một cách quan sát bổ sung là liệt kê qua classloader được chọn:

```java
import java.util.Enumeration;

ClassLoader loader = App.class.getClassLoader();
Enumeration<URL> candidates =
    loader.getResources("mybatis-config.xml");

while (candidates.hasMoreElements()) {
    System.out.println(candidates.nextElement());
}
```

Danh sách này phản ánh góc nhìn của classloader được sử dụng trong đoạn kiểm tra, không thay thế toàn bộ cơ chế tìm tài nguyên của mọi framework. Khi thấy nhiều bản cùng tên, nên làm rõ cấu trúc đóng gói thay vì phụ thuộc vào việc bản nào tình cờ được ưu tiên.

Không ghi toàn bộ XML ra log nếu cấu hình chứa thông tin kết nối nhạy cảm. Thông thường chỉ cần đường dẫn tài nguyên và giai đoạn đang xử lý.

## 12. Phân loại lỗi theo giai đoạn

| Biểu hiện | Giai đoạn cần kiểm tra trước | Hướng xác minh |
| --- | --- | --- |
| Không tìm thấy `mybatis-config.xml` | Mở tài nguyên classpath | Tên, vị trí sao chép, runtime classpath, artifact thực tế |
| Đọc được cấu hình nhưng thiếu Mapper XML | Nạp tài nguyên được tham chiếu | `resource` tính từ gốc classpath, tên file, đóng gói |
| Lỗi phân tích XML | Đọc cấu trúc cấu hình | XML có hợp lệ, thứ tự phần tử, ký tự đặc biệt, encoding |
| Không tìm thấy lớp hoặc alias | Nạp kiểu Java | Tên đầy đủ, đăng ký alias, dependency trong runtime classpath |
| Mapper method không có statement tương ứng | Liên kết Mapper với SQL | XML có nạp, namespace và statement ID có khớp |
| Không tìm thấy JDBC driver | Nạp driver | Dependency driver có ở runtime và tên lớp có đúng |
| Kết nối bị từ chối hoặc sai mật khẩu | JDBC/cơ sở dữ liệu | URL, máy chủ, cổng, thông tin xác thực |
| Chỉ sai chữ tiếng Việt | Giải mã ký tự | Encoding thật của file và API Reader/InputStream |
| IDE chạy được nhưng JAR không chạy | Đóng gói và classloader | Nội dung artifact và môi trường khởi chạy |

`Resources` thường báo lỗi không tìm thấy tài nguyên qua `IOException`. Builder có thể báo lỗi cấu hình dưới dạng ngoại lệ runtime kèm nguyên nhân lồng bên trong. Đọc chuỗi nguyên nhân giúp phân biệt “file không tồn tại” với “file tồn tại nhưng nội dung không hợp lệ”.

Một cách bọc lỗi tại điểm khởi tạo:

```java
public static SqlSessionFactory createFactory() {
    String resource = "mybatis-config.xml";
    try (Reader reader = new InputStreamReader(
            Resources.getResourceAsStream(resource),
            StandardCharsets.UTF_8)) {
        return new SqlSessionFactoryBuilder().build(reader);
    } catch (IOException failure) {
        throw new IllegalStateException(
            "Không mở hoặc đọc được tài nguyên: " + resource,
            failure
        );
    }
}
```

Giữ nguyên `failure` làm cause để không mất thông tin gốc. Không bắt lỗi rồi trả về `null` như thể factory đã khởi tạo thành công, vì lỗi thật sẽ bị đẩy tới một vị trí khác khó hiểu hơn.

## 13. Những điều nạp cấu hình không tự thực hiện

### 13.1. Không tự nạp lại khi sửa file

Factory giữ cấu hình đã được xây dựng. Sửa `mybatis-config.xml` trong cây nguồn hoặc trong một thư mục không tự khiến factory đang chạy đọc lại.

Nếu cần cấu hình mới, phải có quy trình khởi tạo hoặc thay factory phù hợp. Khi triển khai bằng JAR, chỉnh file trong mã nguồn càng không trực tiếp thay đổi tài nguyên của tiến trình đang chạy.

### 13.2. Không xác nhận toàn bộ SQL nghiệp vụ

Dựng factory thành công không có nghĩa mọi bảng, cột và câu SQL đều đã được chạy thử. Nhiều lỗi SQL chỉ xuất hiện khi gọi Mapper trên cơ sở dữ liệu thật.

Một truy vấn kiểm tra như `ping` giúp xác nhận đường đi tối thiểu. Sau đó vẫn cần kiểm tra ánh xạ kết quả, tham số, giao dịch và hành vi của các câu SQL nghiệp vụ.

### 13.3. Không thay thế cấu hình tích hợp Spring

Khi dùng MyBatis–Spring hoặc Spring Boot, framework có thể đảm nhiệm việc dựng factory và nạp tài nguyên. Không tự tạo một factory thứ hai trong service chỉ vì đã học mẫu `Resources` của MyBatis thuần.

Cần xác định ứng dụng đang dùng cơ chế bootstrap nào. Nếu factory do Spring quản lý, cấu hình tài nguyên nên đi qua cơ chế tích hợp được dự án sử dụng để Mapper và transaction manager cùng tham chiếu đúng nguồn dữ liệu.

## 14. Bài tập thực hành và tự kiểm tra

### Bài tập 1: Chuyển cấu hình vào thư mục con

Chuyển cấu hình minh họa thành `mybatis/mybatis-config.xml`, giữ Mapper ở `mapper/HealthMapper.xml` từ gốc classpath. Cần sửa những đường dẫn nào?

**Gợi ý:** lời gọi mở cấu hình đổi thành `mybatis/mybatis-config.xml`. Đường dẫn Mapper vẫn là `mapper/HealthMapper.xml` vì nó không tự tương đối theo thư mục cấu hình.

### Bài tập 2: Chẩn đoán lỗi triển khai

Chương trình dùng `new FileReader("src/main/resources/mybatis-config.xml")` chạy được trong IDE nhưng thất bại khi triển khai JAR. Hãy giải thích và thay bằng mẫu phù hợp.

**Gợi ý:** đường dẫn đang phụ thuộc thư mục mã nguồn và working directory. Dùng `Resources.getResourceAsReader` hoặc `getResourceAsStream` với tên tài nguyên classpath.

### Bài tập 3: Kiểm tra encoding

XML chứa một giá trị tiếng Việt, file được lưu UTF-8 nhưng Reader được tạo bằng charset khác. Thêm `encoding="UTF-8"` vào XML có bảo đảm sửa được kết quả không?

**Gợi ý:** không. Reader đã giải mã byte; cần chọn đúng charset khi tạo Reader hoặc đưa InputStream cho XML parser xử lý encoding.

### Bài tập 4: Phân loại thành công của bootstrap

Factory dựng thành công nhưng Mapper báo thiếu bảng khi chạy truy vấn đầu tiên. Đây có nhất thiết là lỗi `Resources` không?

**Gợi ý:** không. Cấu hình có thể đã được mở và phân tích đúng. Cần kiểm tra schema, nguồn dữ liệu thực tế và SQL được gọi.

### Bài tập 5: Phát hiện tài nguyên trùng tên

Một dependency và ứng dụng đều có `mybatis-config.xml`. Hãy nêu cách quan sát tài nguyên được tìm thấy và cách giảm sự phụ thuộc vào thứ tự classloader.

**Gợi ý:** quan sát `getResourceURL`, liệt kê các ứng viên bằng classloader thích hợp, rồi tổ chức tên hoặc vị trí cấu hình rõ ràng thay vì dựa vào việc ưu tiên tình cờ.

## 15. Những điểm cần ghi nhớ

Tên truyền cho `Resources` là tên tài nguyên trong runtime classpath. Nó thường không chứa `src/main/resources`, không phụ thuộc working directory và dùng dấu `/` để thể hiện các thư mục logic.

Mở Reader hoặc InputStream trong phạm vi tài nguyên rõ ràng, dựng factory rồi đóng nguồn đọc. Factory được dùng lại; các phiên truy cập dữ liệu được mở và đóng theo công việc.

Khi gặp lỗi, xác định đúng giai đoạn: tìm tài nguyên, giải mã ký tự, phân tích XML, nạp Mapper, nạp driver hay thực thi SQL. Cách tách này giúp hoàn thiện thiết lập MyBatis và tạo nền tảng ổn định cho ánh xạ, giao dịch, cache, batch và tích hợp ứng dụng Java.