# Kế thừa cấu hình resultMap bằng extends

Nhiều cấu trúc đọc dữ liệu có chung một nhóm trường nền: ID, tên hoặc mã nghiệp vụ. Một truy vấn chỉ cần nhóm trường đó, còn truy vấn chi tiết cần thêm email, hạn mức và trạng thái. Nếu khai báo lặp lại mọi cặp cột–thuộc tính ở mỗi resultMap, các định nghĩa dễ lệch nhau khi được sửa ở những thời điểm khác nhau.

Trong chương **resultMap** của MYBATIS, thuộc tính `extends` cho phép một resultMap nhận lại các mapping của một resultMap khác rồi bổ sung hoặc thay thế các mapping cần thiết. Cơ chế này hỗ trợ ứng dụng Java chủ động viết SQL, đồng thời giữ việc chuyển kết quả JDBC về đối tượng nhất quán.

Bài học xây dựng mapping khách hàng nền và chi tiết, minh họa cách ghi đè một thuộc tính, tham chiếu khác namespace và những giới hạn cần hiểu trước khi dùng kế thừa.

## 1. extends kế thừa cấu hình nào?

```xml
<resultMap id="customerDetailMap"
           type="example.customers.CustomerDetailView"
           extends="customerBaseMap"
           autoMapping="false">
    <result property="email" column="email_address"/>
</resultMap>
```

Khai báo này có nghĩa:

1. Tìm resultMap nền có định danh `customerBaseMap`.
2. Dùng lại các mapping tương thích từ định nghĩa nền.
3. Kết hợp với mapping được khai báo tại `customerDetailMap`.
4. Dùng cấu hình đã kết hợp để tạo đối tượng `CustomerDetailView` khi một statement tham chiếu nó.

`extends` không chạy truy vấn của mapper nền. Nó cũng không gọi một phương thức Java của lớp cha khi đọc từng hàng. Quan hệ kế thừa được xử lý như một phần của cấu hình ánh xạ.

Có thể phân biệt:

| Cơ chế | Việc được dùng lại |
|---|---|
| Nhiều statement cùng `resultMap="customerDetailMap"` | Toàn bộ một định nghĩa kết quả đã có |
| Một resultMap `extends="customerBaseMap"` | Các mapping nền để tạo một định nghĩa kết quả khác |
| Java `class A extends B` | Thuộc tính, phương thức và quan hệ kiểu Java |
| SQL fragment với `<include>` | Một đoạn văn bản SQL |

Bốn cơ chế không tự thay thế cho nhau.

## 2. Schema thực hành và mô hình Java

### 2.1. Bảng customer

Ví dụ SQL sau có thể thực hành trên PostgreSQL:

```sql
CREATE TABLE customer (
    customer_id BIGINT PRIMARY KEY,
    full_name VARCHAR(100) NOT NULL,
    email_address VARCHAR(200),
    credit_limit NUMERIC(15, 2),
    is_active BOOLEAN
);

INSERT INTO customer (
    customer_id, full_name, email_address, credit_limit, is_active
)
VALUES (
    101, 'Nguyễn An', 'an@example.test', 5000000.00, TRUE
);

INSERT INTO customer (
    customer_id, full_name, email_address, credit_limit, is_active
)
VALUES (
    102, 'Trần Bình', NULL, 2000000.00, FALSE
);
```

### 2.2. DTO nền

```java
package example.customers;

public class CustomerBaseView {
    private Long id;
    private String name;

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

### 2.3. DTO chi tiết

```java
package example.customers;

import java.math.BigDecimal;

public class CustomerDetailView extends CustomerBaseView {
    private String email;
    private BigDecimal creditLimit;
    private Boolean active;

    public String getEmail() {
        return email;
    }

    public void setEmail(String email) {
        this.email = email;
    }

    public BigDecimal getCreditLimit() {
        return creditLimit;
    }

    public void setCreditLimit(BigDecimal creditLimit) {
        this.creditLimit = creditLimit;
    }

    public Boolean getActive() {
        return active;
    }

    public void setActive(Boolean active) {
        this.active = active;
    }
}
```

Trong ví dụ này có cả kế thừa Java và kế thừa resultMap để quan hệ dễ quan sát. Tuy nhiên, `extends` của resultMap không tự tạo dòng `extends CustomerBaseView` trong Java.

Một resultMap nền và con cũng có thể cùng dùng một lớp Java. Điều cần bảo đảm là lớp đích của resultMap con nhận được mọi thuộc tính đã kế thừa, với kiểu phù hợp. Nếu hai lớp độc lập đều có các thuộc tính tương thích, quan hệ kế thừa cấu hình cũng không tự biến chúng thành cùng một hệ phân cấp Java.

## 3. Khai báo mapping nền và mapping con

Interface mapper:

```java
package example.customers;

import java.util.List;
import org.apache.ibatis.annotations.Param;

public interface CustomerMapper {
    List<CustomerBaseView> findBaseViews();

    CustomerDetailView findDetailById(@Param("id") Long id);

    CustomerDetailView findDisplayById(@Param("id") Long id);
}
```

XML cho hai luồng nền và chi tiết:

```xml
<mapper namespace="example.customers.CustomerMapper">
    <resultMap id="customerBaseMap"
               type="example.customers.CustomerBaseView"
               autoMapping="false">
        <id property="id" column="customer_id"/>
        <result property="name" column="full_name"/>
    </resultMap>

    <resultMap id="customerDetailMap"
               type="example.customers.CustomerDetailView"
               extends="customerBaseMap"
               autoMapping="false">
        <result property="email" column="email_address"/>
        <result property="creditLimit" column="credit_limit"/>
        <result property="active" column="is_active"/>
    </resultMap>

    <select id="findBaseViews" resultMap="customerBaseMap">
        SELECT customer_id, full_name
        FROM customer
        ORDER BY customer_id
    </select>

    <select id="findDetailById" resultMap="customerDetailMap">
        SELECT
            customer_id,
            full_name,
            email_address,
            credit_limit,
            is_active
        FROM customer
        WHERE customer_id = #{id}
    </select>
</mapper>
```

Phương thức `findDisplayById` được dùng ở phần ghi đè phía dưới; khi ghép ví dụ, thêm resultMap và statement tương ứng vào cùng mapper.

### Những mapping có hiệu lực ở cấu hình con

| Thuộc tính | Cột kết quả | Nguồn khai báo |
|---|---|---|
| `id` | `customer_id` | Mapping nền |
| `name` | `full_name` | Mapping nền |
| `email` | `email_address` | Mapping con |
| `creditLimit` | `credit_limit` | Mapping con |
| `active` | `is_active` | Mapping con |

Statement chỉ cần tham chiếu `customerDetailMap`. Không cần đồng thời khai báo `resultMap="customerBaseMap,customerDetailMap"` để yêu cầu gộp hai cấu hình.

## 4. type và autoMapping vẫn phải được xác định tại từng resultMap

### 4.1. type là lớp đích của cấu hình hiện tại

Mapping con khai báo:

```xml
type="example.customers.CustomerDetailView"
```

để MyBatis biết phải tạo một đối tượng chi tiết. Không bỏ kiểu đích với giả định `extends` sẽ suy ra chính xác lớp con mong muốn.

Nếu mapping con dùng một kiểu không có thuộc tính `name` hoặc không nhận được kiểu mà mapping nền yêu cầu, việc kế thừa tạo ra cấu hình không tương thích. Lỗi có thể xuất hiện khi nạp cấu hình hoặc khi đọc dữ liệu, tùy tình huống cụ thể.

Kiểu trả về trong interface cũng cần tương thích với đối tượng thực sự được resultMap tạo ra. `extends` không làm phép ép kiểu bất kỳ trở nên hợp lệ.

### 4.2. autoMapping là chính sách của từng cấu hình

Không coi `extends` là thao tác sao chép nguyên mọi thuộc tính của thẻ XML cha. Chính sách `autoMapping` cần được đọc tại resultMap hiện tại; khi không khai báo, hành vi còn dựa trên cấu hình toàn cục và ngữ cảnh ánh xạ.

Ví dụ chủ động ghi `autoMapping="false"` ở cả nền và con để mọi thuộc tính cần dùng đều đến từ mapping tường minh. Như vậy, không cần dựa vào quy tắc camelCase cho cặp `credit_limit`–`creditLimit`.

Nếu lớp Java có thêm một thuộc tính mới và SQL dùng `SELECT *`, bật tự động ở cấu hình con có thể làm hình dạng đối tượng thay đổi ngoài nhóm mapping đã kế thừa. Cần chọn chính sách đó có chủ đích.

## 5. Ghi đè một mapping theo property

Giả sử một màn hình muốn hiển thị tên có thêm mã khách hàng:

```text
Nguyễn An #101
```

Không cần sao chép lại mọi mapping chi tiết. Có thể tạo một cấu hình con khác và khai báo lại thuộc tính `name`:

```xml
<resultMap id="customerDisplayMap"
           type="example.customers.CustomerDetailView"
           extends="customerDetailMap"
           autoMapping="false">
    <result property="name" column="display_name"/>
</resultMap>
```

Statement tương ứng:

```xml
<select id="findDisplayById" resultMap="customerDisplayMap">
    SELECT
        customer_id,
        CONCAT(full_name, ' #', customer_id) AS display_name,
        email_address,
        credit_limit,
        is_active
    FROM customer
    WHERE customer_id = #{id}
</select>
```

Với mapping thuộc tính thông thường, khai báo ở cấu hình con cho cùng `property` sẽ thay thế mapping kế thừa tương ứng. Ở đây:

```text
customerDetailMap.name  ← full_name
customerDisplayMap.name ← display_name
```

`customerDetailMap` vẫn giữ mapping gốc. Thêm cấu hình con không sửa ngược cấu hình nền.

### Ghi đè không phải chắp vá từng thuộc tính XML

Khi khai báo lại mapping cùng property, hãy coi đó là một mapping thay thế. Nếu mapping nền có `javaType`, `jdbcType` hoặc `typeHandler` đặc biệt mà mapping mới vẫn cần, phải xác định lại những thông tin cần thiết.

Không giả định chỉ đổi `column` thì mọi thiết lập tùy chỉnh của phần tử cũ sẽ được giữ lại tự động. Mapping mới có thể được suy ra kiểu hoặc chọn handler theo cách khác.

### Giữ vai trò định danh khi ghi đè ID

Nếu cần đổi nguồn của thuộc tính định danh, nên khai báo bằng `<id>` tương ứng:

```xml
<id property="id" column="archived_customer_id"/>
```

Đừng thay một mapping `<id>` bằng một `<result>` cùng property mà bỏ qua việc nó còn cần vai trò định danh, nhất là khi cấu hình được dùng trong ánh xạ kết quả lồng nhau.

## 6. Không khai báo lại không có nghĩa là loại bỏ

Một mapping con kế thừa `email` nhưng không nhắc đến `email` vẫn nhận lại mapping đó.

```xml
<resultMap id="anotherDetailMap"
           type="example.customers.CustomerDetailView"
           extends="customerDetailMap"
           autoMapping="false">
    <!-- Không nhắc email không làm email biến mất khỏi cấu hình kế thừa. -->
</resultMap>
```

Nếu một truy vấn không nên có email trong hợp đồng kết quả, nên chọn một DTO/resultMap phù hợp hoặc một định nghĩa nền nhỏ hơn. Không dùng việc bỏ cột khỏi `SELECT` như một cơ chế xóa mapping có chủ đích.

Khi cột không được chọn, thuộc tính có thể không được điền, nhưng điều đó khác với một giá trị SQL NULL và cũng khác một mô hình không có trường email.

Một định nghĩa nền nên chứa các mapping mà những cấu hình con thực sự cần dùng chung. Đưa quá nhiều trường vào nền khiến cấu hình con khó thu hẹp về sau.

## 7. Tham chiếu extends sang namespace khác

Tên cục bộ `customerBaseMap` được phân giải theo namespace hiện tại. Khi một mapper khác cần kế thừa định nghĩa này, dùng tên đầy đủ:

```xml
<mapper namespace="example.reports.CustomerReportMapper">
    <resultMap id="customerReportMap"
               type="example.customers.CustomerDetailView"
               extends="example.customers.CustomerMapper.customerBaseMap"
               autoMapping="false">
        <result property="email" column="email_address"/>
        <result property="creditLimit" column="credit_limit"/>
        <result property="active" column="is_active"/>
    </resultMap>

    <select id="findCustomersForReport" resultMap="customerReportMap">
        SELECT
            customer_id,
            full_name,
            email_address,
            credit_limit,
            is_active
        FROM customer
        ORDER BY customer_id
    </select>
</mapper>
```

Interface tương ứng:

```java
package example.reports;

import example.customers.CustomerDetailView;
import java.util.List;

public interface CustomerReportMapper {
    List<CustomerDetailView> findCustomersForReport();
}
```

Tên đầy đủ được tạo từ:

```text
namespace của mapping nền + "." + id của mapping nền
```

Cả định nghĩa nền và cấu hình con cần được nạp vào cùng cấu hình MyBatis. Nếu ứng dụng có nhiều `SqlSessionFactory`, không mặc định một resultMap trong factory này tồn tại trong factory khác.

Đổi namespace hoặc ID của nền là thay đổi có ảnh hưởng đến mọi tham chiếu `extends` đầy đủ. Đổi tên file XML không tự sửa các định danh bên trong.

## 8. Chuỗi kế thừa cần ngắn và không có vòng

Ví dụ màn hình sử dụng một chuỗi:

```text
customerBaseMap
    → customerDetailMap
        → customerDisplayMap
```

Để biết cột nào đi vào `name` ở lớp cuối, cần đọc cả khai báo nền lẫn phần ghi đè tại các cấp sau.

MyBatis không dùng cú pháp danh sách nhiều cha như:

```xml
<!-- Không phải cách khai báo nhiều resultMap nền bằng extends. -->
<resultMap id="combinedMap" extends="baseMap,contactMap" .../>
```

`extends` tham chiếu một định nghĩa nền. Nếu cần kết hợp trách nhiệm, hãy tổ chức lại nền, cấu hình con hoặc các mapping quan hệ phù hợp.

Không tạo vòng như:

```text
mapA extends mapB
mapB extends mapA
```

Một cấu hình con cần có nền có thể được phân giải. Chuỗi sâu hoặc phụ thuộc chéo phức tạp cũng làm việc chẩn đoán lỗi khó hơn, dù không tạo vòng.

Có thể giữ một chuỗi dài hơn nếu thực sự có ý nghĩa, nhưng cần biết mỗi cấp bổ sung trách nhiệm nào. Không thêm cấp chỉ để tránh lặp một phần tử XML rất nhỏ.

## 9. Kế thừa cấu hình không kế thừa truy vấn SQL

`customerDetailMap` có mapping `email_address`, nhưng câu SQL vẫn phải chọn cột đó với nhãn phù hợp.

`extends` không tự thêm:

- Danh sách cột vào `SELECT`.
- `JOIN` tới bảng chứa dữ liệu bổ sung.
- Điều kiện trạng thái hoặc giới hạn tenant.
- `ORDER BY`, phân trang hoặc tiêu chí duy nhất.
- Điều kiện `WHERE` theo ID.

Nếu một truy vấn cha từng lọc dữ liệu theo tenant, việc dùng lại resultMap của nó không mang bộ lọc sang truy vấn con. Mapping và điều kiện truy vấn là những hợp đồng riêng cần được bảo đảm.

Nếu muốn tái sử dụng một danh sách cột, có thể dùng SQL fragment:

```xml
<sql id="customerDetailColumns">
    customer_id,
    full_name,
    email_address,
    credit_limit,
    is_active
</sql>
```

rồi `<include refid="customerDetailColumns"/>` trong statement thích hợp. Đây là tái sử dụng SQL, không phải phần tự động của `extends`.

## 10. Những mapping phức tạp cần đọc kỹ khi kế thừa

### 10.1. association và collection

Các mapping quan hệ trong nền có thể trở thành một phần của cấu hình con. Điều đó kéo theo yêu cầu về alias, prefix, định danh và hình dạng kết quả tương ứng.

Không kế thừa một nền có collection nếu truy vấn con chỉ cung cấp vài cột phẳng rồi mong quan hệ sẽ tự đầy đủ. Nếu quan hệ dùng truy vấn phụ, cũng cần xem tác động lên số câu truy vấn thay vì chỉ nhìn số dòng XML giảm đi.

### 10.2. Constructor mapping

Constructor mapping có cách xử lý riêng. Khi cấu hình con tự khai báo constructor mapping, không nên coi các tham số constructor ở nền sẽ được ghép đơn giản vào constructor con như danh sách thuộc tính bean.

Cần xác định constructor thực tế của kiểu đích, thứ tự hoặc tên tham số được dùng và kiểu từng giá trị. Nếu dùng một mô hình bất biến, hãy kiểm tra hợp đồng constructor độc lập với giả định kế thừa setter của bean.

### 10.3. Không sao chép nguyên mọi thành phần cấu hình

`extends` chủ yếu dùng lại các mapping kết quả. Không xem nó như thao tác chép toàn bộ XML rồi chỉnh vài dòng, bao gồm mọi thuộc tính của resultMap và những cấu trúc điều khiển khác.

Những cấu hình như kiểu đích, tự động ánh xạ hoặc discriminator cần được xác định theo đúng vai trò của cấu hình hiện tại. Khi có một trường hợp nâng cao, nên đọc cấu trúc kết quả có hiệu lực thay vì suy từ hình thức “lớp cha–lớp con”.

## 11. Gọi mapper và đối chiếu nguồn dữ liệu

Đoạn mã sau giả định `SqlSessionFactory sqlSessionFactory` đã được cấu hình và toàn bộ statement của ví dụ được đăng ký:

```java
try (org.apache.ibatis.session.SqlSession session =
         sqlSessionFactory.openSession()) {
    CustomerMapper mapper = session.getMapper(CustomerMapper.class);

    java.util.List<CustomerBaseView> baseViews = mapper.findBaseViews();
    CustomerDetailView detail = mapper.findDetailById(101L);
    CustomerDetailView display = mapper.findDisplayById(101L);

    if (detail == null || display == null) {
        throw new IllegalStateException("Không tìm thấy khách hàng mẫu");
    }

    System.out.println(baseViews.size());
    System.out.println(detail.getName());
    System.out.println(detail.getEmail());
    System.out.println(display.getName());
}
```

Với dữ liệu mẫu:

```text
detail.name  = Nguyễn An
display.name = Nguyễn An #101
```

Cả hai đối tượng vẫn có cùng ID và email từ những mapping còn hiệu lực. Phần ghi đè chỉ thay đổi nguồn của `name` tại `customerDisplayMap`.

Kiểm tra một đối tượng khác NULL chưa đủ để chứng minh kế thừa đúng. Cần đối chiếu những thuộc tính kế thừa, thuộc tính bổ sung và thuộc tính ghi đè bằng giá trị cụ thể.

## 12. Lỗi thường gặp khi dùng extends

| Hiện tượng | Nguyên nhân cần kiểm tra | Hướng xử lý |
|---|---|---|
| Không phân giải được mapping nền | Sai ID, thiếu namespace hoặc XML nền chưa được nạp | Dùng định danh đúng và đăng ký tài nguyên trong cùng cấu hình |
| Con không nhận thuộc tính nền | Kiểu đích không tương thích hoặc SQL không trả cột đúng nhãn | Đối chiếu lớp Java và hợp đồng cột kế thừa |
| Một thuộc tính ghi đè bị sai chuyển đổi | Mapping mới không còn handler hoặc kiểu tùy chỉnh cần thiết | Khai báo đủ cấu hình cho mapping thay thế |
| ID không còn được dùng đúng như định danh trong mapping lồng nhau | Ghi đè `<id>` bằng một mapping thông thường | Giữ vai trò `<id>` khi cần |
| Bỏ khai báo một trường ở con nhưng nó vẫn được điền | Mapping đó vẫn được kế thừa | Chọn nền nhỏ hơn hoặc một cấu hình độc lập phù hợp |
| Thêm trường ở nền làm nhiều truy vấn con thay đổi | Nền là hợp đồng dùng chung của nhiều cấu hình | Xem lại tất cả nơi kế thừa trước khi đổi nền |
| Kết quả con thiếu dữ liệu dù cấu hình nạp được | Mong extends tự bổ sung SELECT hoặc JOIN | Sửa SQL để cung cấp đúng các cột cần thiết |
| Hành vi tự động khác mong muốn | Không khai báo rõ chính sách của resultMap hiện tại | Xác định `autoMapping` cục bộ và cấu hình toàn cục |

Một định nghĩa nền dùng chung là điểm tập trung thay đổi. Sửa một mapping nền có thể tác động đến nhiều statement mà không sửa trực tiếp XML của chúng, nên cần biết những cấu hình con nào đang phụ thuộc vào nó.

## 13. Bài tập thực hành

Với dữ liệu và mapper của bài:

1. Đọc danh sách nền và đối tượng chi tiết của khách hàng `101`; xác định thuộc tính nào đến từ mapping nền.
2. Đọc bằng `customerDisplayMap`; kiểm tra tên đã đổi nguồn trong khi ID, email, hạn mức và trạng thái vẫn đúng.
3. Tạm bỏ `email` khỏi phần khai báo của một cấu hình con đang kế thừa `customerDetailMap`; giải thích vì sao mapping email vẫn được nhận lại.
4. Đổi alias nguồn của một thuộc tính ghi đè và xác định cột mà truy vấn mới phải cung cấp.
5. Tạo mapper báo cáo kế thừa bằng tên đầy đủ; xác nhận cả hai namespace được nạp vào cùng cấu hình thực hành.
6. Phân tích một thay đổi thêm thuộc tính vào mapping nền: những truy vấn nào cần được xem lại về danh sách cột và kiểu đích?

Dùng `extends` hiệu quả khi nhóm mapping nền có ý nghĩa ổn định, kiểu đích tương thích và mỗi cấu hình con thể hiện rõ phần bổ sung hoặc ghi đè. SQL vẫn phải cung cấp đúng dữ liệu cho cấu hình có hiệu lực, dù phần XML được tái sử dụng qua bao nhiêu cấp.