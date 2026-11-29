# Điều kiện tự cấu hình DataSource, SqlSessionFactory và SqlSessionTemplate

MyBatis Spring Boot starter có thể tạo `SqlSessionFactory` và `SqlSessionTemplate` từ hạ tầng nguồn dữ liệu của ứng dụng. Nhưng đây là cơ chế có điều kiện: thư viện cần hiện diện, phải xác định được `DataSource` phù hợp và những bean mà người dùng đã cung cấp có thể khiến từng phần tự cấu hình rút lui.

`DataSource` thường được hạ tầng JDBC của Spring Boot cấu hình trước; phần tự cấu hình MyBatis sau đó dùng nguồn dữ liệu ấy. Hiểu chuỗi điều kiện này giúp giải thích vì sao cùng một file YAML có thể hoạt động ở dự án đơn giản nhưng không tạo ra các bean mong muốn trong dự án có nhiều nguồn dữ liệu hoặc cấu hình thủ công.

## 1. Chuỗi phụ thuộc cần được hình thành

```text
Classpath + thuộc tính kết nối + điều kiện của Spring Boot
    |
    +-- DataSource
            |
            +-- điều kiện tự cấu hình MyBatis được thỏa
                    |
                    +-- SqlSessionFactory nếu chưa có bean phù hợp
                            |
                            +-- SqlSessionTemplate nếu chưa có bean phù hợp
                                    |
                                    +-- Mapper proxy được đăng ký riêng
```

Mỗi mũi tên thể hiện một phụ thuộc, không phải lời hứa rằng mọi ứng dụng có starter đều được tạo toàn bộ chuỗi này.

| Bean | Vai trò | Bên thường cung cấp tự động |
|---|---|---|
| `DataSource` | Cung cấp kết nối JDBC | Hạ tầng JDBC của Spring Boot hoặc cấu hình của ứng dụng |
| `SqlSessionFactory` | Cấu hình và tạo phiên MyBatis | Tự cấu hình của MyBatis starter khi đủ điều kiện |
| `SqlSessionTemplate` | Quản lý lời gọi phiên theo ngữ cảnh Spring | Tự cấu hình của MyBatis starter khi đủ điều kiện |

Factory có thể dùng `DataSource` mà ứng dụng tự tạo. Không bắt buộc nguồn dữ liệu phải do Boot tạo, nhưng nó phải là bean mà cấu hình MyBatis xác định được theo điều kiện lựa chọn.

## 2. Điều kiện về thư viện trên classpath

Phần tự cấu hình MyBatis cần những lớp hạ tầng như `SqlSessionFactory` và `SqlSessionFactoryBean`. Starter thông thường đưa vào các phụ thuộc MyBatis và MyBatis-Spring cần thiết cho sự tích hợp này.

Chỉ thêm thư viện MyBatis lõi không có nghĩa ứng dụng đã có đầy đủ cơ chế tự cấu hình của starter. Ngược lại, có starter mà thiếu JDBC driver cho cơ sở dữ liệu đích thì vẫn không thể tạo kết nối thành công.

Một cấu hình phụ thuộc Maven thường có dạng:

```xml
<dependency>
    <groupId>org.mybatis.spring.boot</groupId>
    <artifactId>mybatis-spring-boot-starter</artifactId>
    <version>${mybatis-spring-boot.version}</version>
</dependency>

<dependency>
    <groupId>org.postgresql</groupId>
    <artifactId>postgresql</artifactId>
    <scope>runtime</scope>
</dependency>
```

Ví dụ dùng PostgreSQL. Thuộc tính phiên bản starter cần được khai báo bằng phiên bản tương thích với Spring Boot và Java của dự án; phiên bản driver cần được quản lý bởi cấu hình dependency phù hợp. Không xem đoạn XML này là bảng phiên bản áp dụng cho mọi thế hệ Boot.

Nếu dự án loại trừ một dependency hoặc loại trừ auto-configuration, hãy kiểm tra lại classpath và điều kiện thực tế thay vì chỉ nhìn thấy tên starter trong file build.

## 3. Điều kiện để Spring Boot tạo DataSource

Trong ứng dụng JDBC thông thường, Boot xem các thư viện hiện diện, loại nguồn dữ liệu có thể sử dụng, các thuộc tính `spring.datasource` và những bean người dùng đã khai báo.

Với một cơ sở dữ liệu bên ngoài, cấu hình thường cần URL và thông tin xác thực phù hợp, cùng driver có thể được nạp:

```yaml
spring:
  datasource:
    url: jdbc:postgresql://localhost:5432/app
    username: ${DB_USER}
    password: ${DB_PASSWORD}
```

Các biến môi trường trong ví dụ phải được cung cấp khi chạy. Trong những trường hợp được hỗ trợ, Boot có thể suy ra driver từ URL; điều đó không thay thế yêu cầu có thư viện driver trên classpath.

Nếu không khai báo URL, Boot có thể chọn cơ sở dữ liệu nhúng khi có thư viện phù hợp và điều kiện tự cấu hình cho phép. Không nên suy luận rằng ứng dụng luôn tự tạo được một cơ sở dữ liệu khi thiếu thông tin kết nối.

Với pool kết nối, Boot chọn triển khai dựa trên cấu hình và thư viện sẵn có. Trong nhiều dự án starter JDBC thông thường, HikariCP là lựa chọn mặc định khi hiện diện; không nên coi tên một pool là điều kiện bắt buộc của MyBatis.

### 3.1. Khi ứng dụng đã có DataSource

Nếu ứng dụng tự khai báo một nguồn dữ liệu phù hợp, phần tự cấu hình JDBC thông thường sẽ không tạo thêm một nguồn dữ liệu mặc định để thay thế bean đó.

```java
@Bean("appDataSource")
public DataSource appDataSource() {
    // Tạo DataSource theo cấu hình của ứng dụng.
}
```

Đây là đoạn khung minh họa điểm thay thế bean, không phải phương thức hoàn chỉnh. Sau khi người dùng sở hữu việc tạo `DataSource`, cần bảo đảm các thuộc tính kết nối đã được bind vào chính bean đó; các giá trị trong YAML không tự áp dụng cho mọi đối tượng do mã tự tạo.

MyBatis vẫn có thể tự cấu hình trên bean nguồn dữ liệu này nếu các điều kiện phía MyBatis được thỏa.

## 4. Điều kiện chọn được một DataSource cho MyBatis

Tự cấu hình MyBatis thông thường cần một ứng viên `DataSource` xác định được. Trường hợp đơn giản nhất là context chỉ có một bean `DataSource`.

Khi có nhiều nguồn dữ liệu, cơ chế điều kiện một ứng viên có thể chấp nhận nguồn được đánh dấu mặc định rõ ràng, chẳng hạn một bean `@Primary`. Nếu không xác định được một ứng viên duy nhất theo quy tắc lựa chọn, phần tự cấu hình MyBatis mặc định không nên được kỳ vọng tự đoán một nguồn.

| Tình huống | Ý nghĩa đối với cấu hình MyBatis mặc định |
|---|---|
| Một `DataSource` | Có một nguồn rõ ràng để cấu hình factory |
| Nhiều `DataSource`, không có lựa chọn mặc định duy nhất | Không có căn cứ để tự chọn một nguồn cho cấu hình mặc định |
| Nhiều `DataSource`, một ứng viên mặc định hợp lệ | Có thể tạo bộ factory/template mặc định từ ứng viên đó |
| Không có `DataSource` | Thiếu đầu vào của tự cấu hình MyBatis JDBC thông thường |

Một `@Primary` không khiến starter tạo một factory cho từng nguồn dữ liệu. Nó giúp chọn một ứng viên mặc định; các bộ MyBatis khác vẫn cần được thiết kế và khai báo nếu ứng dụng muốn sử dụng chúng.

## 5. Điều kiện tạo SqlSessionFactory

Khi phần tự cấu hình MyBatis đã hoạt động và context chưa có bean `SqlSessionFactory` phù hợp làm điều kiện rút lui, starter có thể dùng `SqlSessionFactoryBean` để tạo factory.

Trong quá trình này, starter liên kết nguồn dữ liệu đã chọn với những thiết lập MyBatis được hỗ trợ, chẳng hạn:

- Vị trí Mapper XML qua `mybatis.mapper-locations`.
- File cấu hình MyBatis nếu dùng `mybatis.config-location`.
- Thiết lập cấu hình qua nhóm `mybatis.configuration` khi dùng cách cấu hình tương ứng.
- Type alias, TypeHandler và các thành phần mở rộng được tích hợp theo cấu hình của starter.

Một cấu hình tối giản cho truy vấn XML:

```yaml
mybatis:
  mapper-locations: classpath*:mapper/**/*.xml
  configuration:
    map-underscore-to-camel-case: true
```

`map-underscore-to-camel-case` giúp ánh xạ tên như `product_name` sang thuộc tính `productName` trong những trường hợp ánh xạ tự động phù hợp. Nó không sửa được một `resultMap` sai hoặc một SQL không chọn ra cột cần thiết.

Không đồng thời chọn nhiều nguồn cấu hình MyBatis có thể xung đột mà chưa hiểu cách starter áp dụng chúng. Ví dụ dùng file cấu hình qua `config-location` và cấu hình Java/YAML trực tiếp cần được tổ chức theo cơ chế được hỗ trợ.

### 5.1. Bean factory tự tạo khiến phần tạo factory mặc định rút lui

```java
@Bean("customSqlSessionFactory")
public SqlSessionFactory customSqlSessionFactory(...) {
    // Cấu hình factory theo nhu cầu riêng.
}
```

Điểm quan trọng là **kiểu bean**, không chỉ tên bean. Một factory tự khai báo không cần có đúng tên `sqlSessionFactory` để ảnh hưởng điều kiện tạo factory mặc định.

Khi tự tạo factory, không mặc định rằng mọi thuộc tính `mybatis.*` vẫn được starter áp dụng vào đối tượng đó. Mã tạo factory phải cấu hình hoặc sử dụng các thành phần hỗ trợ thích hợp để đạt hành vi mong muốn.

## 6. Điều kiện tạo SqlSessionTemplate

Khi tự cấu hình MyBatis đang hoạt động, có factory sử dụng được và chưa có bean `SqlSessionTemplate` phù hợp làm điều kiện rút lui, starter có thể tạo template.

Template được liên kết với factory đã chọn. Loại Executor có thể được cấu hình qua thiết lập của starter, ví dụ:

```yaml
mybatis:
  executor-type: SIMPLE
```

Nếu không chỉ định riêng, cơ chế tạo template dùng lựa chọn mặc định tương ứng của cấu hình MyBatis. Đừng thay đổi ExecutorType giữa những lời gọi đang dùng cùng phiên trong một giao dịch chỉ bằng cách sửa một thuộc tính cấu hình.

### 6.1. Có factory thủ công nhưng chưa có template

Trong trường hợp phần tự cấu hình MyBatis vẫn đủ điều kiện hoạt động, một factory do người dùng cung cấp có thể khiến bước tạo factory rút lui, trong khi bước tạo template vẫn chạy nếu chưa có template và có thể xác định được factory để inject.

Điều này giải thích vì sao tự tạo factory không nhất thiết đồng nghĩa phải tự tạo mọi bean còn lại. Nhưng nếu có nhiều factory và không có lựa chọn rõ ràng, việc inject factory cho template mặc định có thể không xác định được.

Ngoài ra, điều kiện cấp ngoài như lựa chọn `DataSource` vẫn cần được thỏa. Có một factory thủ công không tự làm mọi điều kiện của lớp tự cấu hình MyBatis biến mất.

### 6.2. Có template thủ công

Nếu đã có `SqlSessionTemplate`, starter không cần tạo một template mặc định khác. Tuy nhiên, nó vẫn có thể tạo factory nếu bước tạo factory chưa bị một bean hiện có làm rút lui và các điều kiện khác còn thỏa.

Vì thế, cần kiểm tra template thủ công đang trỏ tới factory nào. Việc context có một factory được tạo tự động không chứng minh mọi Mapper đều dùng factory đó.

## 7. Bảng các tình huống thường gặp

| Cấu hình ứng dụng | Hành vi cần kỳ vọng |
|---|---|
| Starter đầy đủ, một DataSource, chưa có factory/template | Có thể tự tạo bộ factory và template mặc định |
| Một DataSource do người dùng tạo, chưa có factory/template | MyBatis có thể dùng bean đó để tạo bộ mặc định |
| Một DataSource, một factory thủ công, chưa có template | Factory mặc định rút lui; template có thể được tạo từ factory hiện có nếu lựa chọn rõ ràng |
| Một DataSource, template thủ công | Template mặc định rút lui; cần kiểm tra factory phía sau và bước tạo factory riêng |
| Nhiều DataSource không có ứng viên mặc định | Không kỳ vọng starter tự chọn một nguồn ngẫu nhiên |
| Nhiều DataSource với một ứng viên mặc định | Có thể tạo một bộ mặc định; không tự cấu hình đầy đủ từng nguồn |
| Nhiều factory thủ công | Cần liên kết template và Mapper rõ ràng, tránh inject theo kiểu mơ hồ |
| Thiếu lớp hạ tầng MyBatis hoặc đã loại trừ auto-configuration | Điều kiện tự cấu hình có thể không được thỏa |

Từ “có thể” ở đây nhấn mạnh rằng các điều kiện khác vẫn cần hợp lệ: nguồn dữ liệu khởi tạo được, cấu hình không xung đột và tài nguyên Mapper không gây lỗi xây dựng factory.

## 8. Ví dụ một ứng dụng Boot tối giản

Lớp khởi động:

```java
package example;

import org.mybatis.spring.annotation.MapperScan;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
@MapperScan("example.persistence.mapper")
public class Application {
    public static void main(String[] args) {
        SpringApplication.run(Application.class, args);
    }
}
```

Mapper:

```java
package example.persistence.mapper;

import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Select;

public interface ProductMapper {
    @Select("SELECT name FROM product WHERE id = #{id}")
    String findNameById(@Param("id") long id);
}
```

Trong ví dụ này, URL và thông tin xác thực được cấu hình qua `spring.datasource`, driver phù hợp có trên classpath và schema đã được chuẩn bị. Không tự khai báo factory/template nếu chưa có nhu cầu thay thế cấu hình mặc định.

Nếu chọn SQL trong XML thay cho `@Select`, cần bảo đảm XML được đóng gói và nạp đúng. Khả năng tạo factory không tự bảo đảm mọi phương thức Mapper đều có statement hợp lệ.

## 9. Tự cấu hình thành công chưa đồng nghĩa Mapper đã dùng được

Ba bean hạ tầng có thể tồn tại nhưng Mapper vẫn thiếu hoặc SQL chưa được nạp. Cần phân biệt:

```text
Có DataSource
    != đã tạo được SqlSessionFactory

Có SqlSessionFactory
    != mọi Mapper interface đã thành bean

Có Mapper bean
    != mọi phương thức có mapped statement đúng
```

`@MapperScan` hoặc cơ chế quét Mapper tự động tương ứng chịu trách nhiệm đăng ký interface. `mapper-locations`, namespace và statement ID chịu trách nhiệm liên kết XML với phương thức.

Tương tự, transaction manager là một phần của hạ tầng giao dịch Spring. Không diễn giải rằng MyBatis tự tạo một transaction manager riêng chỉ vì nó đã tạo factory/template. Cần kiểm tra manager mà `@Transactional` chọn và nguồn dữ liệu được quản lý.

## 10. Chẩn đoán bằng báo cáo điều kiện

Spring Boot cung cấp báo cáo điều kiện tự cấu hình. Có thể khởi động ứng dụng với tùy chọn debug để quan sát các cấu hình khớp và không khớp:

```text
java -jar app.jar --debug
```

Trong báo cáo, tìm các mục liên quan đến tự cấu hình nguồn dữ liệu và MyBatis. Cần phân biệt hai nhóm tình huống:

- **Điều kiện không khớp:** cấu hình không tham gia, chẳng hạn thiếu ứng viên DataSource hoặc đã có bean thay thế.
- **Điều kiện khớp nhưng tạo bean thất bại:** cấu hình đã được chọn nhưng gặp lỗi driver, kết nối, XML hoặc cấu hình MyBatis.

Hai nhóm này cần hướng sửa khác nhau. Thêm `@MapperScan` không sửa được lỗi tạo pool; thêm driver không sửa được việc Mapper XML có statement trùng ID.

### 10.1. Quan sát các bean thực tế

Trong một cấu hình chẩn đoán cục bộ, có thể liệt kê tên bean:

```java
@Bean
public ApplicationRunner inspectPersistence(ApplicationContext context) {
    return args -> {
        System.out.println(context.getBeansOfType(DataSource.class).keySet());
        System.out.println(
                context.getBeansOfType(SqlSessionFactory.class).keySet());
        System.out.println(
                context.getBeansOfType(SqlSessionTemplate.class).keySet());
    };
}
```

`ApplicationRunner` thuộc Spring Boot; `ApplicationContext` thuộc Spring. Đoạn mã được đặt trong một lớp cấu hình đang được nạp và giả định các kiểu còn lại được import phù hợp.

Số lượng và tên bean giúp thấy cấu hình đã tạo ra điều gì. Khi có nhiều factory/template, cần kiểm tra thêm mối liên kết phía sau và Mapper scan nào sử dụng từng bean, không chỉ đếm số lượng.

## 11. Một quy trình tìm nguyên nhân theo thứ tự

| Giai đoạn | Câu hỏi cần trả lời |
|---|---|
| Classpath | Có starter, MyBatis-Spring và driver phù hợp không? |
| Nguồn dữ liệu | DataSource nào tồn tại, có khởi tạo được và có ứng viên mặc định rõ ràng không? |
| Factory | Tự cấu hình có tạo factory hay đã rút lui vì bean thủ công? |
| Thuộc tính | Các giá trị `mybatis.*` có được áp dụng vào factory thực sự dùng không? |
| Template | Template nào được tạo và đang trỏ tới factory nào? |
| Mapper | Package nào được quét, XML nào được nạp và Mapper gắn với template/factory nào? |
| Giao dịch | Transaction manager nào quản lý DataSource tương ứng? |

Quy trình này giúp tránh một kiểu sửa phổ biến: thêm cấu hình thủ công cho tất cả bean ngay khi gặp lỗi đầu tiên. Việc thêm bean có thể làm những phần tự cấu hình trước đó hoạt động tốt bị rút lui, tạo thêm một chuỗi thay đổi khó theo dõi.

## 12. Khi nào nên chuyển sang cấu hình tường minh?

Tự cấu hình phù hợp với trường hợp một nguồn dữ liệu và các tùy chọn MyBatis thông thường. Cấu hình tường minh hữu ích khi ứng dụng có nhiều nguồn, nhiều factory/template, loại Executor khác nhau hoặc nhu cầu tùy biến vòng đời tạo factory.

Khi tự khai báo, hãy thể hiện cả bộ liên kết: nguồn dữ liệu, factory, template hoặc lựa chọn template của Mapper, cùng transaction manager. Đặt tên bean rõ ràng và tránh các phạm vi scan chồng lấn.

Không cần chọn “tất cả tự động” hoặc “tất cả thủ công” cho mọi dự án. Cơ chế điều kiện cho phép thay thế từng phần, nhưng người viết ứng dụng phải biết phần nào đã được thay thế và phần nào vẫn đang do starter tạo.

## 13. Cách kiểm chứng kết quả

Sau khi context khởi động, dùng một Mapper thật để chạy truy vấn nhỏ trên nguồn dữ liệu mong muốn. Nếu có giao dịch ghi, kiểm tra thêm một luồng commit và một luồng rollback sau nhiều thao tác.

Một cấu hình thành công cần đáp ứng cả hai mặt: các bean cần thiết được tạo đúng điều kiện, và đường thực thi Mapper đi qua đúng factory, template, nguồn dữ liệu cùng giao dịch. Báo cáo điều kiện giải thích vì sao bean tồn tại; phép thử truy cập dữ liệu xác nhận những bean ấy phối hợp đúng trong ứng dụng.
