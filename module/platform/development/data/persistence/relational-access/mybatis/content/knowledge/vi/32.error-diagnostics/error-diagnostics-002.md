# Lỗi Invalid bound statement và liên kết namespace

Lỗi `Invalid bound statement (not found)` cho biết MyBatis không tìm được khai báo SQL tương ứng với một phương thức Mapper trong cấu hình đang được sử dụng. Đây là lỗi liên kết giữa phương thức Java và mapped statement, không phải thông báo database từ chối câu SQL.

Một interface đã được Spring tạo thành bean vẫn có thể gặp lỗi này khi gọi phương thức đầu tiên. Nguyên nhân thường là `namespace` hoặc `id` không khớp, XML chưa được nạp, Mapper gắn với nhầm `SqlSessionFactory`, hoặc statement bị loại do cấu hình dành riêng cho từng hệ quản trị cơ sở dữ liệu.

Bài này giải thích cách MyBatis đặt tên statement, cách kiểm tra cấu hình thực tế và quy trình tìm nguyên nhân mà không sửa SQL một cách phỏng đoán.

## 1. Hiểu khóa liên kết giữa Java và SQL

Xét interface:

```java
package com.example.order;

import org.apache.ibatis.annotations.Param;

public interface OrderMapper {
    String findStatusById(@Param("id") long id);
}
```

Với một phương thức được khai báo trực tiếp trong interface, tên statement MyBatis cần tìm có dạng:

```text
Tên đầy đủ của Mapper interface + "." + tên phương thức
```

Trong ví dụ:

```text
com.example.order.OrderMapper.findStatusById
```

XML tương ứng:

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="com.example.order.OrderMapper">
  <select id="findStatusById" resultType="java.lang.String">
    SELECT status
    FROM orders
    WHERE id = #{id}
  </select>
</mapper>
```

Khi XML được nạp, MyBatis ghép:

```text
namespace = com.example.order.OrderMapper
id        = findStatusById
---------------------------------------------------------
statement = com.example.order.OrderMapper.findStatusById
```

Hai phần phải khớp tên Java một cách chính xác. MyBatis không tự suy ra `namespace` từ package của ứng dụng, tên bảng, tên file hay tên bean Spring.

### Những tên dễ bị nhầm

| Thành phần | Ví dụ | Vai trò |
| --- | --- | --- |
| Mapper interface | `com.example.order.OrderMapper` | Kiểu Java mà ứng dụng gọi |
| `namespace` | `com.example.order.OrderMapper` | Phần đầu của tên statement trong XML |
| `select/@id` | `findStatusById` | Phần cuối của tên statement |
| Tên file XML | `OrderMapper.xml` | Tên tài nguyên để hệ thống nạp XML |
| Bean name Spring | Có thể là `orderMapper` | Tên bean trong container Spring |
| `@Param` | `id` | Tên tham số được SQL sử dụng |

Sửa bean name hoặc `@Param` không sửa được một `namespace` đang sai. Đổi tên file XML cũng không tự đổi tên statement bên trong file.

## 2. Đọc thông báo lỗi thành một yêu cầu tra cứu cụ thể

Ví dụ:

```text
org.apache.ibatis.binding.BindingException:
Invalid bound statement (not found):
com.example.order.OrderMapper.findStatusById
```

Hãy lấy nguyên chuỗi sau `(not found):` làm khóa điều tra. Câu hỏi cần trả lời là:

> `Configuration` của `SqlSessionFactory` mà Mapper này sử dụng có statement `com.example.order.OrderMapper.findStatusById` hay không?

Đừng bắt đầu bằng việc đổi SQL từ `SELECT` sang dạng khác. Nếu statement chưa được tìm thấy, MyBatis chưa thể dùng câu SQL của statement đó để tạo và thực thi lệnh JDBC.

Lỗi có thể chỉ xuất hiện khi phương thức được gọi, vì việc đăng ký proxy Mapper không luôn đồng nghĩa mọi phương thức đều đã được kiểm tra có statement ngay khi ứng dụng khởi động. Khởi động thành công vì thế chưa đủ để xác nhận tất cả Mapper đã liên kết đúng.

### Phân biệt với lỗi gần giống

| Biểu hiện | Trọng tâm chẩn đoán |
| --- | --- |
| `Invalid bound statement (not found)` | Tên statement và cấu hình chứa statement |
| `Parameter 'id' not found` | Cách đặt tên, truyền và truy cập tham số |
| `No qualifying bean ... OrderMapper` | Đăng ký hoặc quét Mapper bean trong Spring |
| `Mapped Statements collection already contains key ...` | Khai báo trùng tên statement |
| Không phân tích được Mapper XML | Cú pháp XML, kiểu Java, tham chiếu `resultMap`, SQL fragment hoặc tài nguyên |
| Lỗi cú pháp SQL từ database | SQL đã tới giai đoạn chuẩn bị hoặc thực thi JDBC |

Các lỗi đều có thể nằm trong cùng chuỗi khởi tạo ứng dụng. Hãy đọc nguyên nhân sâu nhất thay vì chỉ dựa vào tên exception bọc bên ngoài.

## 3. Kiểm tra `namespace` và `id` trước

### 3.1. `namespace` phải khớp tên đầy đủ của interface

Sai:

```xml
<mapper namespace="OrderMapper">
```

Sai khi package thực tế là `com.example.order`:

```xml
<mapper namespace="com.example.orders.OrderMapper">
```

Đúng cho ví dụ:

```xml
<mapper namespace="com.example.order.OrderMapper">
```

`namespace` không phải type alias. Việc khai báo alias cho một kiểu model không cho phép rút ngắn tên Mapper interface trong namespace để vẫn giữ nguyên liên kết thông thường.

Một lỗi phổ biến sau khi refactor là IDE đổi package hoặc tên interface nhưng không cập nhật chuỗi namespace trong XML. Tìm theo tên đầy đủ cũ sẽ giúp phát hiện loại sai khác này.

### 3.2. `id` phải khớp tên phương thức

Interface khai báo:

```java
String findStatusById(@Param("id") long id);
```

Nhưng XML dùng:

```xml
<select id="findStatus" resultType="java.lang.String">
  SELECT status FROM orders WHERE id = #{id}
</select>
```

Statement thực tế là `com.example.order.OrderMapper.findStatus`, trong khi Mapper đang tìm `com.example.order.OrderMapper.findStatusById`.

Tên tham số `id` đã đúng cũng không bù được việc tên statement sai. Cần đồng bộ tên phương thức và `select/@id`.

Với XML Mapper, khai báo `id` cục bộ trong namespace:

```xml
<select id="findStatusById" resultType="java.lang.String">
  SELECT status FROM orders WHERE id = #{id}
</select>
```

Không đặt cả tên đầy đủ của interface vào `select/@id`; namespace đã đảm nhận phần đó. Các phần tử statement trong Mapper XML không dùng một `id` chứa dấu chấm để khai báo tên đầy đủ theo cách này.

### 3.3. Chú ý chữ hoa/thường và phương thức mới thêm

Những tên sau là khác nhau:

```text
findStatusById
findStatusByID
findstatusById
```

Một phương thức mới thêm vào interface cũng cần một cách khai báo SQL tương ứng, chẳng hạn XML hoặc annotation phù hợp. MyBatis không tự sinh truy vấn chỉ từ tên phương thức Java như một số cơ chế repository khác.

## 4. Kiểm tra statement thực tế trong `Configuration`

Nếu chỉ nhìn mã nguồn, có thể bạn đang xem đúng XML nhưng ứng dụng lại chạy phiên bản khác hoặc dùng factory khác. Kiểm tra cấu hình runtime giúp phân biệt hai trường hợp này.

```java
import org.apache.ibatis.session.Configuration;
import org.apache.ibatis.session.SqlSessionFactory;

public final class MapperDiagnostics {
    private MapperDiagnostics() {
    }

    public static void verifyOrderMapper(SqlSessionFactory factory) {
        Configuration configuration = factory.getConfiguration();
        String expected =
            "com.example.order.OrderMapper.findStatusById";

        if (!configuration.hasStatement(expected)) {
            throw new IllegalStateException(
                "Missing mapped statement: " + expected
            );
        }
    }
}
```

Đoạn này kiểm tra đăng ký statement, không chạy truy vấn SQL. Tuy nhiên, một số thao tác kiểm tra của MyBatis có thể kích hoạt việc hoàn thiện các khai báo còn chờ xử lý. Nếu xuất hiện lỗi tham chiếu XML trong quá trình này, đọc và sửa lỗi đó trước.

Để điều tra tên gần đúng, có thể liệt kê một vùng namespace:

```java
String prefix = "com.example.order.OrderMapper.";

factory.getConfiguration()
    .getMappedStatementNames()
    .stream()
    .filter(name -> name.startsWith(prefix))
    .sorted()
    .forEach(System.out::println);
```

Nên dùng logger của dự án nếu kiểm tra trong ứng dụng thật. Chỉ cần ghi tên statement liên quan; không cần ghi toàn bộ SQL, giá trị tham số hoặc dữ liệu kết quả.

### Cách diễn giải kết quả

| Kết quả quan sát | Hướng điều tra |
| --- | --- |
| Có `findStatus` nhưng thiếu `findStatusById` | Sai `id` hoặc method đã đổi tên |
| Có statement ở namespace `com.example.orders.OrderMapper` | Sai package trong namespace hoặc đang dùng XML cũ |
| Không có statement nào thuộc namespace mong đợi | XML chưa nạp, sai factory hoặc toàn bộ khai báo liên quan không được chọn |
| Có đúng statement trong factory A nhưng Mapper dùng factory B | Sai liên kết Mapper với session/factory |
| Có đúng statement và đúng factory nhưng vẫn báo lỗi cũ | Xác nhận log, instance, artifact và thời điểm quan sát là cùng một lần chạy |

Không dùng tên ngắn như `findStatusById` để kết luận liên kết Mapper đã đúng. MyBatis có thể duy trì tên ngắn để tra cứu trong một số tình huống, nhưng tên đầy đủ mới thể hiện rõ namespace cần kiểm chứng và tránh nhập nhằng giữa nhiều Mapper.

## 5. XML có được nạp hay chỉ đang tồn tại trong source?

Một file chứa namespace đúng chưa chắc đã được MyBatis đọc. Cần phân biệt:

```text
File tồn tại trong repository
          |
File được đưa vào runtime classpath
          |
Cơ chế nạp chọn được file
          |
XML được phân tích thành công
          |
Statement được đăng ký vào Configuration đang dùng
```

Nếu đứt ở bất kỳ bước nào trước bước cuối, Mapper có thể không tìm thấy SQL.

### 5.1. Với MyBatis thuần

Có thể đăng ký tài nguyên XML trong `mybatis-config.xml`:

```xml
<mappers>
  <mapper resource="mappers/OrderMapper.xml"/>
</mappers>
```

Đường dẫn `resource` tính từ classpath. Với cấu trúc nguồn:

```text
src/main/resources/mappers/OrderMapper.xml
```

thì đường dẫn tài nguyên là:

```text
mappers/OrderMapper.xml
```

Không dùng đường dẫn `src/main/resources/...` làm đường dẫn classpath của artifact đã đóng gói.

Đồng thời xác nhận đúng file cấu hình đang được truyền vào quá trình tạo `SqlSessionFactory`. Sửa một `mybatis-config.xml` khác với file được ứng dụng nạp không tạo ra tác dụng.

### 5.2. Với Spring Boot Starter

Ví dụ cấu hình nạp XML từ thư mục riêng:

```yaml
mybatis:
  mapper-locations: classpath*:/mappers/**/*.xml
```

Và quét interface:

```java
@MapperScan("com.example.order")
```

Hai việc độc lập cần thành công:

1. Đăng ký Mapper interface để có bean/proxy.
2. Nạp các khai báo SQL vào factory mà proxy đó sử dụng.

`@MapperScan` không có nghĩa mọi XML ở mọi thư mục đều được tìm thấy. MyBatis có thể tự tìm XML cùng tên và cùng đường dẫn package với interface trong một số luồng đăng ký Mapper, nhưng không nên suy rộng cơ chế này sang một thư mục XML tùy ý.

Nếu dùng cơ chế tìm XML cạnh interface, một vị trí classpath phù hợp với interface ví dụ là:

```text
com/example/order/OrderMapper.xml
```

File có thể nằm trong `src/main/resources/com/example/order/OrderMapper.xml` ở cây nguồn. Nó không bắt buộc phải nằm cạnh file `.java` để có đúng vị trí classpath.

### 5.3. Xác nhận tài nguyên trong artifact cuối cùng

Nếu IDE chạy được nhưng JAR lỗi, hãy kiểm tra JAR thực tế thay vì chỉ kiểm tra cây nguồn:

```powershell
jar tf '.\target\app.jar' |
    Select-String -SimpleMatch 'OrderMapper.xml'
```

Tên artifact trong ví dụ cần được thay bằng tên thật. Đối với Gradle, artifact thường nằm trong `build/libs`.

JAR thông thường có thể chứa:

```text
mappers/OrderMapper.xml
```

Spring Boot executable JAR có thể chứa:

```text
BOOT-INF/classes/mappers/OrderMapper.xml
```

Cấu hình classpath trong ứng dụng vẫn dùng `mappers/OrderMapper.xml`, không thêm tiền tố vật lý `BOOT-INF/classes`.

Nếu XML thuộc dependency được đặt trong `BOOT-INF/lib`, cần kiểm tra cả JAR dependency tương ứng. Danh sách entry của JAR ngoài không tự hiển thị đệ quy nội dung của mọi JAR lồng bên trong.

Nếu XML không được đóng gói, sửa nguồn tài nguyên hoặc quy trình đóng gói trước. Một pattern tìm kiếm rộng hơn không thể tìm thấy tài nguyên vốn không có trong runtime classpath.

## 6. Xác định đúng `SqlSessionFactory`

Mỗi `SqlSessionFactory` có `Configuration` riêng. Statement đăng ký ở factory này không tự xuất hiện trong factory khác.

Tình huống thường gặp trong ứng dụng nhiều datasource:

```text
OrderMapper ---------> reportingSqlSessionFactory
                              |
                              +-- chỉ có các Reporting statement

ordersSqlSessionFactory
        |
        +-- có com.example.order.OrderMapper.findStatusById
```

XML đã được nạp, tên statement cũng đúng, nhưng Mapper tìm trong một cấu hình khác nên vẫn thất bại.

Trong MyBatis Spring, chỉ định factory khi quét nhóm Mapper tương ứng:

```java
@MapperScan(
    basePackages = "com.example.order",
    sqlSessionFactoryRef = "ordersSqlSessionFactory"
)
```

Tên `ordersSqlSessionFactory` phải là bean factory thực sự được cấu hình để nạp XML của nhóm này. Nếu dùng `sqlSessionTemplateRef`, kiểm tra template đó tiếp tục liên kết tới factory nào.

Khi kiểm tra bằng `hasStatement`, inject đúng factory theo tên thay vì lấy đại một factory có kiểu phù hợp. Ví dụ:

```java
@Autowired
@Qualifier("ordersSqlSessionFactory")
private SqlSessionFactory ordersFactory;
```

Nếu ứng dụng tự tạo `SqlSessionFactoryBean`, xác nhận mã cấu hình có gọi `setMapperLocations(...)` hoặc sử dụng cách nạp XML dự kiến. Không mặc định thuộc tính `mybatis.mapper-locations` sẽ tự áp dụng vào mọi factory được tạo thủ công.

Các profile Spring và cấu hình bên ngoài cũng có thể thay đổi factory, datasource hoặc pattern XML hiệu lực. Điều tra giá trị đang chạy, không chỉ giá trị mặc định trong source.

## 7. Kiểm tra SQL annotation và các trường hợp interface đặc biệt

### 7.1. Mapper dùng annotation cần annotation SQL đúng

Ví dụ không dùng XML cho phương thức này:

```java
package com.example.order;

import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Select;

public interface OrderMapper {
    @Select("SELECT status FROM orders WHERE id = #{id}")
    String findStatusById(@Param("id") long id);
}
```

Annotation phải thuộc MyBatis và Mapper phải được đăng ký trong cấu hình đang dùng. `@Mapper` hoặc `@MapperScan` phục vụ đăng ký interface; bản thân chúng không tạo SQL cho mọi phương thức.

Với `@SelectProvider`, `@InsertProvider` và các provider tương ứng, kiểm tra annotation SQL và cấu hình provider của phương thức. Một lỗi thực thi provider thường có thông báo khác lỗi thiếu mapped statement, nên cần giữ nguyên chuỗi nguyên nhân khi chẩn đoán.

Chọn một nơi khai báo SQL cho cùng một statement. Thêm `@Select` như cách chữa tạm trong khi XML cùng `namespace.id` vẫn được nạp có thể dẫn đến khai báo trùng hoặc làm nguồn SQL khó xác định.

### 7.2. Không dùng overload để định tuyến statement theo kiểu tham số

Ví dụ cần tránh khi muốn hai câu SQL khác nhau:

```java
Order findByKey(long id);
Order findByKey(String businessCode);
```

Tên statement thông thường dựa trên tên phương thức, không chứa chữ ký kiểu tham số. Hai overload không tự tạo thành hai khóa XML riêng biệt để MyBatis chọn theo kiểu đối số.

Nên đặt tên riêng:

```java
Order findById(long id);
Order findByBusinessCode(String businessCode);
```

Rồi khai báo các `id` tương ứng. Đây cũng là cách giúp thông báo lỗi xác định rõ phương thức bị thiếu SQL.

### 7.3. Kế thừa Mapper cần đọc cả nơi khai báo phương thức

Với một phương thức kế thừa từ interface cha, MyBatis có cơ chế tìm statement theo quan hệ interface; việc phân giải không chỉ đơn giản là luôn lấy tên interface con rồi kết thúc.

Khi lỗi xuất hiện ở một cấu trúc kế thừa:

- Xác định interface nào khai báo phương thức Java.
- Xác định namespace chứa statement hiện tại.
- Kiểm tra tên đầy đủ thực sự có trong `Configuration`.
- Tránh khai báo trùng nhiều bản SQL chỉ để thử vượt qua lỗi.

Đừng giả định một `BaseMapper<T>` tự có đầy đủ CRUD chỉ vì interface khai báo các phương thức chung. MyBatis lõi vẫn cần nguồn cung cấp statement phù hợp. Nếu dự án sử dụng thư viện mở rộng để sinh statement, kiểm tra quy trình và factory của chính thư viện đó; không suy diễn hành vi của thư viện mở rộng thành hành vi mặc định của MyBatis.

Các phương thức `default` chỉ điều phối các lời gọi Java khác không nhất thiết cần một statement XML riêng. Nếu lỗi xuất hiện trong chuỗi gọi đó, xác định phương thức Mapper nào bên trong thực sự đang yêu cầu SQL.

## 8. Statement bị loại do `databaseId`

Một Mapper XML có thể có mặt trong JAR và được phân tích, nhưng một statement cụ thể không được chọn vì `databaseId` không phù hợp.

Ví dụ:

```xml
<mapper namespace="com.example.order.OrderMapper">
  <select id="findStatusById"
          databaseId="postgresql"
          resultType="java.lang.String">
    SELECT status FROM orders WHERE id = #{id}
  </select>
</mapper>
```

Nếu `Configuration.databaseId` không phải `postgresql`, statement dành riêng cho giá trị đó không được chọn. Nếu không có khai báo chung thích hợp, phương thức vẫn thiếu statement.

Kiểm tra giá trị runtime:

```java
String databaseId = factory.getConfiguration().getDatabaseId();
```

Điểm cần đối chiếu là giá trị `databaseId` MyBatis thực sự sử dụng, không phải tên driver hay tên profile theo suy đoán. Khi dùng `DatabaseIdProvider`, giá trị có thể được ánh xạ từ tên sản phẩm database sang một tên ngắn do ứng dụng quy định.

Nếu không cần SQL đặc thù, có thể dùng khai báo không có `databaseId`. Nếu cần hỗ trợ nhiều hệ quản trị, cấu hình các biến thể và khai báo chung có chủ đích. Khi có cả biến thể phù hợp và khai báo chung cùng tên, MyBatis có quy tắc chọn biến thể tương ứng; không nên chép ngẫu nhiên nhiều statement cùng `id` để xử lý lỗi.

Lỗi thường phát sinh khi môi trường test và production dùng các database khác nhau, hoặc một factory chưa được gắn `DatabaseIdProvider` như factory còn lại.

## 9. Quy trình chẩn đoán tuần tự

### Bước 1: Giữ nguyên khóa statement từ lỗi

Ghi lại tên đầy đủ, phương thức Mapper được gọi, profile đang hoạt động và artifact đang chạy. Đối chiếu cùng một instance ứng dụng để tránh ghép log từ nhiều lần triển khai.

### Bước 2: Đối chiếu tên Java và XML

So sánh package, tên interface, tên method, `namespace` và `id`. Với phương thức kế thừa, kiểm tra thêm interface cha và nơi khai báo SQL.

### Bước 3: Xác nhận factory gắn với Mapper

Trong ứng dụng một factory, kiểm tra cách khởi tạo factory đó. Trong ứng dụng nhiều factory, lần theo Mapper tới `SqlSessionTemplate` và `SqlSessionFactory` tương ứng.

### Bước 4: Hỏi trực tiếp `Configuration`

Kiểm tra `hasStatement` bằng tên đầy đủ. Liệt kê những tên gần đúng trong namespace liên quan khi cần.

### Bước 5: Nếu thiếu, kiểm tra nguồn nạp

Với XML, kiểm tra runtime resource, pattern và lỗi phân tích XML. Với annotation, kiểm tra SQL annotation và việc đăng ký Mapper. Nếu toàn bộ namespace không có statement, ưu tiên điều tra bước nạp hoặc factory.

### Bước 6: Kiểm tra điều kiện chọn statement

Nếu các statement khác trong cùng XML xuất hiện nhưng chỉ một statement bị thiếu, chú ý `id`, `databaseId` và các khai báo chưa hoàn thiện do tham chiếu liên quan.

### Bước 7: Xác nhận bản sửa bằng artifact mới

Build lại theo quy trình dự án, kiểm tra artifact cuối cùng và chạy luồng sử dụng phương thức bị lỗi trong môi trường kiểm thử. Một lần chạy thành công trong IDE không xác nhận JAR triển khai đã mang theo bản XML mới.

## 10. Kiểm thử liên kết mà không phụ thuộc dữ liệu nghiệp vụ

Có thể thêm kiểm thử tích hợp để xác nhận một nhóm phương thức quan trọng đã có statement:

```java
import java.util.List;

import org.apache.ibatis.session.SqlSessionFactory;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

import static org.junit.jupiter.api.Assertions.assertTrue;

@SpringBootTest
class OrderMapperBindingTest {
    @Autowired
    private SqlSessionFactory sqlSessionFactory;

    @Test
    void registersRequiredStatements() {
        List<String> required = List.of(
            "com.example.order.OrderMapper.findStatusById"
        );

        for (String statement : required) {
            assertTrue(
                sqlSessionFactory.getConfiguration()
                    .hasStatement(statement),
                "Missing mapped statement: " + statement
            );
        }
    }
}
```

Ví dụ dùng JUnit 5, Java có `List.of` và một factory. Môi trường test cần đủ cấu hình để khởi tạo application context, gồm datasource nếu quá trình tạo factory yêu cầu. Với nhiều factory, thêm qualifier đúng tên bean vào chỗ inject.

Kiểm thử này phát hiện sai tên hoặc thiếu nạp statement mà không cần biết database đang có bao nhiêu đơn hàng. Nó không xác minh cú pháp SQL, tên cột, kết quả ánh xạ, hiệu lực giao dịch hoặc hành vi của TypeHandler.

Vì test classpath có thể khác runtime classpath, cần thêm xác minh artifact khi thay đổi cách bố trí tài nguyên hoặc đóng gói. Với SQL phụ thuộc `databaseId`, chạy kiểm thử dưới cấu hình đại diện cho các hệ quản trị được hỗ trợ.

Không cần liệt kê cứng mọi method của mọi Mapper chỉ để tạo một kiểm thử hình thức. Ưu tiên các liên kết đã từng lỗi, ranh giới nhiều factory và các luồng nghiệp vụ quan trọng; kết hợp với kiểm thử tích hợp truy vấn thực tế khi cần kiểm chứng SQL.

## 11. Ba tình huống điển hình

### Tình huống A: đổi package nhưng XML giữ namespace cũ

**Quan sát:** lỗi yêu cầu `com.example.order.OrderMapper.findStatusById`, còn danh sách statement chứa `com.legacy.order.OrderMapper.findStatusById`.

**Nguyên nhân:** XML đã được nạp nhưng khóa đăng ký không khớp interface mới.

**Sửa:** cập nhật namespace, rà soát các tham chiếu XML có tên đầy đủ liên quan và build artifact mới. Không chỉ đổi tên file XML.

**Xác nhận:** statement tên mới tồn tại trong factory đúng và phương thức Mapper chạy được.

### Tình huống B: XML đúng nhưng Mapper dùng nhầm factory

**Quan sát:** `ordersFactory.hasStatement(...)` trả về đúng, nhưng Mapper bị quét vào nhóm dùng factory báo cáo.

**Nguyên nhân:** SQL nằm trong một `Configuration` khác với cấu hình proxy đang tra cứu.

**Sửa:** điều chỉnh vùng package quét Mapper và tham chiếu factory/template cho nhóm đơn hàng.

**Xác nhận:** kiểm tra lại đúng bean factory được liên kết với Mapper, rồi thực hiện luồng đọc kiểm thử. Không chép XML sang cả hai datasource để che liên kết sai.

### Tình huống C: chỉ production thiếu một phương thức

**Quan sát:** cùng XML có nhiều statement hoạt động, nhưng phương thức có `databaseId="postgresql"` bị thiếu; giá trị databaseId runtime lại là `PostgreSQL` hoặc `null`.

**Nguyên nhân:** điều kiện chọn biến thể không khớp cấu hình hiệu lực.

**Sửa:** đồng bộ cấu hình provider và giá trị `databaseId` trên statement, hoặc sử dụng khai báo chung nếu SQL không cần phân biệt database.

**Xác nhận:** factory production tương đương có statement mong đợi; kiểm thử thêm câu SQL trên hệ quản trị mục tiêu.

## 12. Những thay đổi không giải quyết đúng nguyên nhân

- Thêm `@Param` khi statement còn chưa tồn tại: annotation này xử lý tên tham số, không đăng ký SQL.
- Chỉ thêm `@Mapper` khi bean đã được tạo: proxy có mặt chưa bảo đảm SQL đã được nạp.
- Đổi `resultType` hoặc `resultMap` để chữa sai `namespace.id`: việc ánh xạ kết quả diễn ra sau bước tìm statement.
- Chép XML vào nhiều thư mục tùy ý: dễ tạo bản cũ hoặc khai báo trùng, trong khi chưa biết factory đang đọc thư mục nào.
- Bật log SQL và chờ thấy câu SQL của method bị lỗi: nếu chưa tìm được statement, câu SQL đó chưa tới bước thực thi.
- Chỉ khởi động lại một instance khi nhiều instance đang phục vụ: request vẫn có thể đi vào phiên bản artifact cũ.

Cách sửa có thể kiểm chứng luôn trả lời được ba câu hỏi: phương thức Java đang yêu cầu tên statement nào, tên đó đã được đăng ký ở đâu, và Mapper có thực sự sử dụng đúng `Configuration` chứa nó hay không.