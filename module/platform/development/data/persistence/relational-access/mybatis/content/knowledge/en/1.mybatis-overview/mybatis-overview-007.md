# Trách nhiệm của ứng dụng, MyBatis, JDBC driver và hệ quản trị

## Mục tiêu bài học

Khi sử dụng MyBatis trong ứng dụng Java, lập trình viên vẫn chủ động viết SQL. MyBatis giúp liên kết câu SQL với phương thức Java, gắn tham số và ánh xạ kết quả; việc thực thi SQL và bảo đảm các ràng buộc dữ liệu thuộc về những thành phần khác trong hệ thống.

Bài thuộc chương **Định hướng** của module **MYBATIS**. Mục tiêu là phân định trách nhiệm trước khi đi sâu vào Mapper, `SqlSession`, `resultMap`, SQL động, `TypeHandler`, giao dịch, cache, batch và tích hợp Spring Boot. Khi hiểu ranh giới này, bạn sẽ biết nên sửa nghiệp vụ, cấu hình ánh xạ, driver hay thiết kế cơ sở dữ liệu khi gặp vấn đề.

Sau bài học, bạn có thể:

- Giải thích vai trò của ứng dụng, MyBatis, JDBC driver và hệ quản trị cơ sở dữ liệu.
- Theo dõi một lời gọi Mapper từ Java đến cơ sở dữ liệu rồi quay về đối tượng Java.
- Phân biệt việc điều phối giao dịch với việc thực thi và bảo đảm giao dịch.
- Xác định nơi phù hợp để đặt kiểm tra nghiệp vụ, ràng buộc dữ liệu và xử lý lỗi.
- Tránh kỳ vọng MyBatis tự sửa SQL, tự chọn chỉ mục hoặc tự bảo đảm tính nhất quán nghiệp vụ.

## 1. Bốn lớp cùng tham gia một thao tác dữ liệu

Giả sử hệ thống cần tạo hồ sơ khách hàng. Người dùng nhập email; ứng dụng kiểm tra đầu vào, gọi Mapper; MyBatis chuẩn bị thao tác JDBC; driver trao đổi với cơ sở dữ liệu; hệ quản trị thực thi `INSERT` và trả kết quả.

```mermaid
sequenceDiagram
    participant A as Ứng dụng Java
    participant M as MyBatis
    participant J as JDBC driver
    participant D as Hệ quản trị
    A->>A: Kiểm tra quyền và quy tắc nghiệp vụ
    A->>M: Gọi CustomerMapper.insert(customer)
    M->>M: Chọn mapped statement, tạo SQL và tham số
    M->>J: Chuẩn bị statement, gắn tham số, thực thi
    J->>D: Gửi yêu cầu theo giao thức của hệ quản trị
    D->>D: Kiểm tra ràng buộc, thực thi, quản lý khóa
    D-->>J: Số dòng ảnh hưởng hoặc lỗi
    J-->>M: Kết quả JDBC hoặc SQLException
    M-->>A: Kết quả Mapper hoặc ngoại lệ
    A->>M: Commit khi toàn bộ công việc thành công
    M->>J: Commit trên connection của giao dịch
    J->>D: Yêu cầu commit
    D-->>A: Kết quả được trả qua các lớp trung gian
```

Sơ đồ mô tả trường hợp ứng dụng quản lý giao dịch bằng `SqlSession`. Trong Spring, transaction manager thường điều phối commit và rollback thay cho đoạn mã nghiệp vụ. Ngoài ra, nếu một truy vấn được đáp ứng từ cache của MyBatis thì lời gọi đó có thể không đi tới driver và hệ quản trị.

### Bảng trách nhiệm tổng quát

| Thành phần | Trách nhiệm chính | Không tự quyết định thay cho lớp khác |
|---|---|---|
| Ứng dụng Java | Quyền truy cập, quy tắc nghiệp vụ, luồng xử lý, phạm vi giao dịch, lựa chọn dữ liệu cần đọc/ghi | Kế hoạch thực thi SQL bên trong hệ quản trị |
| MyBatis | Liên kết Mapper với SQL, dựng SQL động theo khai báo, bind tham số, ánh xạ kết quả, quản lý thao tác thông qua session | Tính đúng đắn nghiệp vụ, thiết kế chỉ mục, tính hợp lệ của mọi SQL trên mọi hệ quản trị |
| JDBC driver | Cung cấp triển khai JDBC, chuyển các lời gọi JDBC thành trao đổi với hệ quản trị, biểu diễn dữ liệu và lỗi qua JDBC | Chính sách nghiệp vụ, cấu trúc đối tượng miền, thiết kế truy vấn tối ưu |
| Hệ quản trị cơ sở dữ liệu | Phân tích và thực thi SQL, lập kế hoạch truy vấn, lưu trữ, ràng buộc, khóa, cơ chế giao dịch và phục hồi | Quyền nghiệp vụ của người dùng cuối nếu ứng dụng không truyền hoặc thiết lập ngữ cảnh phù hợp |

Bốn lớp phối hợp chặt chẽ, nhưng không thể thay thế lẫn nhau. Ví dụ, gắn tham số an toàn là công việc của MyBatis kết hợp JDBC; quyền được xem hồ sơ khách hàng vẫn phải được thiết kế ở ứng dụng và, khi phù hợp, bổ sung bằng cơ chế của cơ sở dữ liệu.

## 2. Trách nhiệm của ứng dụng Java

### 2.1. Quyết định công việc cần thực hiện

Ứng dụng xác định yêu cầu nghiệp vụ: ai được tạo khách hàng, trường nào bắt buộc, trạng thái ban đầu là gì, khi nào gửi thông báo và thao tác nào cần thành công cùng nhau.

Ví dụ:

```text
Yêu cầu tạo khách hàng
    1. Xác thực người gọi và kiểm tra quyền.
    2. Kiểm tra email bắt buộc, độ dài và quy tắc định dạng.
    3. Chuẩn hóa email theo chính sách của hệ thống.
    4. Tạo khách hàng với trạng thái ACTIVE.
    5. Ghi những thay đổi dữ liệu thuộc cùng một đơn vị công việc.
    6. Hoàn tất giao dịch rồi trả kết quả phù hợp.
```

MyBatis không biết `ACTIVE` có phải trạng thái khởi tạo hợp lệ hay không. Nó cũng không biết một người dùng có được phép tạo khách hàng cho tổ chức khác hay không. Nếu SQL thiếu điều kiện giới hạn tổ chức, MyBatis vẫn có thể thực thi SQL đó thành công.

### 2.2. Xác định ranh giới giao dịch

Ứng dụng quyết định những thao tác nào tạo thành một đơn vị công việc. Chẳng hạn, tạo khách hàng và ghi bản ghi kiểm toán vào cùng cơ sở dữ liệu có thể cần chung một giao dịch.

Điều đó đòi hỏi các thao tác dùng cùng tài nguyên giao dịch theo cấu hình thực tế. Hai Mapper cùng nằm trong một phương thức Java chưa đủ để bảo đảm chúng sử dụng cùng connection hoặc cùng giao dịch.

Nếu còn gửi email hay gọi dịch vụ bên ngoài, rollback cơ sở dữ liệu không tự thu hồi email hoặc hoàn tác lời gọi HTTP. Ứng dụng cần thiết kế việc phối hợp, ví dụ ghi sự kiện vào bảng outbox trong cùng giao dịch rồi gửi sau. Đây là quyết định kiến trúc, không phải tính năng tự phát sinh từ Mapper.

### 2.3. Quản lý cách sử dụng tài nguyên và xử lý lỗi

Trong MyBatis thuần, mã ứng dụng thường chịu trách nhiệm mở, đóng `SqlSession`, commit và rollback. Khi tích hợp Spring, ứng dụng sử dụng cơ chế quản lý session và giao dịch của tích hợp đó.

Ứng dụng còn phải quyết định:

- Lỗi nào chuyển thành phản hồi nghiệp vụ, chẳng hạn email đã tồn tại.
- Lỗi nào cần ghi log và báo sự cố vận hành.
- Thao tác nào có thể thử lại, với điều kiện nào và giới hạn bao nhiêu lần.
- Trường hợp nào kết quả commit chưa rõ ràng do mất kết nối.

Không nên thử lại mọi lỗi một cách mù quáng. Một lần ghi có thể đã được commit trước khi kết nối bị đứt ở phía trả kết quả. Muốn thử lại an toàn, ứng dụng cần cơ chế như khóa định danh yêu cầu hoặc quy tắc xử lý lặp phù hợp.

## 3. Trách nhiệm của MyBatis

### 3.1. Liên kết phương thức Mapper với câu SQL

Mapper interface tạo một giao diện Java để gọi các thao tác dữ liệu. MyBatis tìm mapped statement tương ứng theo cấu hình, thường dựa trên namespace của Mapper và tên phương thức.

```java
public interface CustomerMapper {
    Customer findById(@Param("id") long id);
    int insert(Customer customer);
}
```

`@Param` ở đây là `org.apache.ibatis.annotations.Param`. Với Mapper XML, namespace phải trỏ đến tên đầy đủ của interface và `id` của statement phải khớp phương thức tương ứng.

MyBatis không suy luận toàn bộ SQL chỉ từ chữ `findById`. Lập trình viên cung cấp SQL qua XML, annotation hoặc cơ chế provider thích hợp.

### 3.2. Dựng SQL và gắn tham số

MyBatis xử lý SQL động được khai báo bằng các thành phần như `if`, `choose`, `where`, `set` và `foreach`. Nó tạo câu SQL cuối cùng cùng danh sách tham số cần đưa xuống JDBC.

Ví dụ:

```xml
<select id="findById" resultMap="customerResultMap">
    SELECT id, email, status
    FROM customers
    WHERE id = #{id}
</select>
```

Với câu SQL này, `#{id}` tạo vị trí tham số JDBC, thường được biểu diễn bằng dấu `?`. Giá trị được gắn thông qua thao tác JDBC thích hợp thay vì ghép trực tiếp vào văn bản SQL.

```text
SQL:       SELECT id, email, status FROM customers WHERE id = ?
Tham số:   42
```

`#{...}` dành cho giá trị. Nó không thay thế tên bảng, tên cột hay từ khóa SQL. Ngược lại, `${...}` chèn văn bản vào SQL, nên nội dung không tin cậy có thể làm thay đổi cấu trúc truy vấn. Nếu cần chọn cột sắp xếp, ứng dụng phải ánh xạ lựa chọn đầu vào sang danh sách tên cột cho phép hoặc dùng các nhánh SQL đã kiểm soát.

Ngay cả khi dùng `#{...}` đúng cách, MyBatis vẫn không tự bổ sung điều kiện quyền truy cập hoặc giới hạn tổ chức còn thiếu trong truy vấn.

### 3.3. Ánh xạ kiểu dữ liệu và đối tượng

MyBatis dùng `TypeHandler` để phối hợp chuyển đổi giữa giá trị Java và biểu diễn JDBC. Khi đọc kết quả, MyBatis sử dụng cấu hình ánh xạ như `resultMap`, tên cột, alias và quy tắc tự động để tạo hoặc điền thuộc tính đối tượng Java.

```xml
<resultMap id="customerResultMap" type="example.Customer">
    <id property="id" column="id"/>
    <result property="email" column="email"/>
    <result property="status" column="status"/>
</resultMap>
```

Công việc được chia thành nhiều chặng:

1. Hệ quản trị trả giá trị cột theo kiểu dữ liệu của nó.
2. Driver biểu diễn dữ liệu qua API JDBC như `ResultSet`.
3. `TypeHandler` đọc giá trị bằng thao tác JDBC tương ứng và chuyển thành kiểu Java cần dùng.
4. MyBatis đưa giá trị vào đối tượng theo cấu hình ánh xạ.

Nếu cột có thể là `NULL`, kiểu Java và quy tắc chuyển đổi phải thể hiện được ý nghĩa đó. Ví dụ, `Long` có thể biểu diễn giá trị vắng mặt, còn `long` không biểu diễn trực tiếp được `null`. Chọn kiểu và cấu hình sai có thể gây lỗi hoặc khiến giá trị vắng mặt bị hiểu sai.

### 3.4. Điều phối thao tác trong session

`SqlSession` là điểm làm việc với MyBatis: lấy Mapper, gọi statement và điều phối thao tác commit, rollback, flush hoặc đóng session tùy cách sử dụng.

Một `SqlSession` thông thường không được chia sẻ tùy tiện giữa nhiều luồng. Khi dùng Spring, Mapper hoặc session do tích hợp quản lý có cơ chế sử dụng riêng; không nên áp quy tắc vòng đời của MyBatis thuần bằng cách tự mở và đóng session xen kẽ.

MyBatis còn có các khả năng như cache và thực thi batch. Chúng tác động đến số lần truy cập cơ sở dữ liệu, thời điểm gửi lệnh hoặc thời điểm nhận lỗi. Chúng không tự biến thao tác nghiệp vụ sai thành đúng và không thay thế cơ chế nhất quán của hệ quản trị.

## 4. Trách nhiệm của JDBC driver

JDBC là tập API chuẩn của Java cho việc làm việc với dữ liệu quan hệ. JDBC driver là triển khai giúp ứng dụng sử dụng API đó để giao tiếp với một hệ quản trị cụ thể.

Khi MyBatis gọi `Connection`, `PreparedStatement` hoặc `ResultSet`, driver thực hiện phần giao tiếp tương ứng. Tùy driver và cấu hình, một số công việc như chuẩn bị câu lệnh, đệm dữ liệu, truyền batch hoặc lấy kết quả có thể được thực hiện theo các cách khác nhau.

Driver thường đảm nhiệm:

- Thiết lập và duy trì kết nối theo giao thức của hệ quản trị.
- Gửi câu lệnh và tham số, nhận kết quả hoặc lỗi từ phía máy chủ.
- Cung cấp các đối tượng JDBC để ứng dụng và framework làm việc với kết quả.
- Chuyển dữ liệu giữa biểu diễn JDBC và biểu diễn trao đổi với hệ quản trị.
- Thực hiện các yêu cầu JDBC như commit, rollback và thay đổi thuộc tính connection theo khả năng được hỗ trợ.

### Driver không phải bộ tối ưu nghiệp vụ

Driver không biết truy vấn trả về một triệu dòng có thực sự cần thiết cho màn hình hay không. Nó cũng không tự thêm điều kiện phân trang, kiểm tra quyền hoặc sửa thuật toán gọi một truy vấn cho mỗi phần tử trong danh sách.

Việc chọn driver đúng và cấu hình phù hợp rất quan trọng, nhưng nâng phiên bản driver không thay thế việc sửa SQL sai hoặc thiết kế truy cập dữ liệu kém hiệu quả.

### Connection pool là thành phần riêng

Trong ứng dụng máy chủ, `DataSource` thường được cung cấp bởi một connection pool. Pool quản lý việc cấp phát và tái sử dụng các connection; driver cung cấp khả năng giao tiếp JDBC bên dưới.

```text
Ứng dụng / MyBatis
        ↓ lấy connection
DataSource / Connection pool
        ↓ sử dụng connection JDBC
JDBC driver
        ↓ giao thức cơ sở dữ liệu
Hệ quản trị
```

Đóng một connection được pool bọc thường là trả connection về pool theo cơ chế của pool, thay vì luôn đóng ngay kết nối vật lý. Vì vậy, thiếu tài nguyên có thể bắt nguồn từ session chưa đóng, giao dịch kéo dài hoặc pool bị giới hạn; không nên quy mọi trường hợp hết connection cho driver.

## 5. Trách nhiệm của hệ quản trị cơ sở dữ liệu

### 5.1. Hiểu và thực thi SQL

Hệ quản trị phân tích cú pháp, kiểm tra đối tượng và quyền truy cập ở cơ sở dữ liệu, lập kế hoạch rồi thực thi SQL. Nó quyết định cách truy cập bảng và chỉ mục dựa trên SQL, thống kê, cấu hình và cơ chế tối ưu của mình.

MyBatis gửi một câu SQL có `WHERE email = ?` không đồng nghĩa hệ quản trị chắc chắn dùng chỉ mục trên `email`. Kiểu tham số, phép chuyển kiểu, phân bố dữ liệu, biểu thức trong điều kiện và nhiều yếu tố khác có thể ảnh hưởng kế hoạch thực thi.

Trách nhiệm được nối tiếp như sau:

- Người phát triển và người vận hành thiết kế SQL, schema, chỉ mục và cấu hình.
- MyBatis cùng driver chuyển yêu cầu xuống cơ sở dữ liệu.
- Bộ tối ưu của hệ quản trị chọn kế hoạch thực thi trong điều kiện hiện có.

### 5.2. Bảo vệ các ràng buộc dữ liệu

Các ràng buộc như `PRIMARY KEY`, `UNIQUE`, `NOT NULL`, khóa ngoại và `CHECK` được khai báo trong schema thuộc phạm vi thực thi của hệ quản trị.

Ví dụ, quy tắc email khách hàng phải duy nhất cần được biểu diễn bằng ràng buộc phù hợp trong cơ sở dữ liệu, đồng thời thống nhất với chính sách chuẩn hóa và so sánh email của ứng dụng.

Chỉ kiểm tra trước khi ghi sẽ có khoảng đua:

```text
Yêu cầu A: kiểm tra email → chưa tồn tại
Yêu cầu B: kiểm tra email → chưa tồn tại
Yêu cầu A: INSERT
Yêu cầu B: INSERT
```

Nếu không có ràng buộc duy nhất hoặc cơ chế đồng bộ phù hợp, cả hai lần ghi có thể thành công. Kiểm tra ở ứng dụng giúp đưa ra thông báo sớm; ràng buộc ở cơ sở dữ liệu bảo vệ dữ liệu trước các lần ghi đồng thời và cả những nguồn ghi khác.

Ứng dụng vẫn phải xử lý trường hợp hệ quản trị từ chối một lần ghi do vi phạm ràng buộc.

### 5.3. Thực thi giao dịch và điều khiển đồng thời

Hệ quản trị cung cấp cơ chế commit, rollback, khóa, phát hiện xung đột và các mức cô lập được hỗ trợ. Ứng dụng hoặc transaction manager yêu cầu bắt đầu, hoàn tất hay hủy đơn vị công việc thông qua tài nguyên JDBC.

Cần phân biệt:

| Câu hỏi | Nơi chịu trách nhiệm chủ yếu |
|---|---|
| Những thao tác nào phải thành công cùng nhau? | Thiết kế ứng dụng |
| Các thao tác có tham gia cùng giao dịch được quản lý không? | Cấu hình và cách sử dụng session, connection, transaction manager |
| Gửi yêu cầu commit/rollback tới máy chủ bằng cách nào? | MyBatis hoặc transaction manager phối hợp với JDBC driver |
| Ghi nhận thay đổi và áp dụng cơ chế đồng thời như thế nào? | Hệ quản trị |
| Có nên thử lại sau xung đột hoặc lỗi kết nối không? | Chính sách ứng dụng dựa trên loại lỗi và tính chất thao tác |

Chỉ đặt các thao tác trong một giao dịch chưa đủ để bảo vệ mọi bất biến nghiệp vụ. Những luồng đọc rồi ghi còn cần mức cô lập, khóa, điều kiện cập nhật hoặc cơ chế kiểm soát phiên bản phù hợp.

## 6. Ví dụ xuyên suốt: tạo khách hàng bằng MyBatis thuần

Ví dụ dưới đây minh họa trách nhiệm, sử dụng MyBatis thuần với session do ứng dụng quản lý. Giả sử `SqlSessionFactory` đã được cấu hình với `DataSource`, Mapper XML đã được đăng ký và các thư viện cần thiết đã có sẵn.

### 6.1. Đối tượng và Mapper

```java
package example;

public class Customer {
    private Long id;
    private String email;
    private String status;

    public Long getId() { return id; }
    public void setId(Long id) { this.id = id; }

    public String getEmail() { return email; }
    public void setEmail(String email) { this.email = email; }

    public String getStatus() { return status; }
    public void setStatus(String status) { this.status = status; }
}
```

```java
package example;

import org.apache.ibatis.annotations.Param;

public interface CustomerMapper {
    Customer findById(@Param("id") long id);
    int insert(Customer customer);
}
```

Mapper XML tương ứng:

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="example.CustomerMapper">
    <resultMap id="customerResultMap" type="example.Customer">
        <id property="id" column="id"/>
        <result property="email" column="email"/>
        <result property="status" column="status"/>
    </resultMap>

    <select id="findById" resultMap="customerResultMap">
        SELECT id, email, status
        FROM customers
        WHERE id = #{id}
    </select>

    <insert id="insert" useGeneratedKeys="true" keyProperty="id">
        INSERT INTO customers (email, status)
        VALUES (#{email}, #{status})
    </insert>
</mapper>
```

Ví dụ giả định `customers.id` được cơ sở dữ liệu sinh và driver hỗ trợ trả khóa sinh theo cấu hình này. `useGeneratedKeys` yêu cầu MyBatis sử dụng khả năng lấy khóa của JDBC; nó không tự tạo chiến lược sinh khóa cho mọi hệ quản trị. Tùy cơ sở dữ liệu và driver, có thể cần cấu hình cột khóa hoặc sử dụng cách lấy khóa khác.

### 6.2. Dịch vụ ứng dụng sở hữu ranh giới giao dịch

```java
package example;

import org.apache.ibatis.session.SqlSession;
import org.apache.ibatis.session.SqlSessionFactory;

public class CustomerService {
    private final SqlSessionFactory sessionFactory;

    public CustomerService(SqlSessionFactory sessionFactory) {
        this.sessionFactory = sessionFactory;
    }

    public Customer create(String rawEmail) {
        if (rawEmail == null || rawEmail.trim().isEmpty()) {
            throw new IllegalArgumentException("Email không được rỗng");
        }

        Customer customer = new Customer();
        customer.setEmail(rawEmail.trim());
        customer.setStatus("ACTIVE");

        try (SqlSession session = sessionFactory.openSession(false)) {
            try {
                CustomerMapper mapper = session.getMapper(CustomerMapper.class);
                int affected = mapper.insert(customer);
                if (affected != 1) {
                    throw new IllegalStateException("Không tạo được đúng một khách hàng");
                }
                session.commit();
                return customer;
            } catch (RuntimeException ex) {
                try {
                    session.rollback();
                } catch (RuntimeException rollbackEx) {
                    ex.addSuppressed(rollbackEx);
                }
                throw ex;
            }
        }
    }
}
```

Đây là ví dụ tập trung vào vòng đời session và giao dịch. Kiểm tra email mới dừng ở điều kiện bắt buộc; ứng dụng thực tế cần bổ sung quyền truy cập, giới hạn độ dài và các quy tắc nghiệp vụ đã xác định. Không nên tự suy rằng mọi hệ thống đều chuẩn hóa email theo cùng một cách.

Phân tích trách nhiệm trong ví dụ:

1. **Ứng dụng** kiểm tra đầu vào, chọn trạng thái ban đầu và quyết định commit sau khi thao tác thành công.
2. **MyBatis** tìm statement `example.CustomerMapper.insert`, đọc thuộc tính Java, gắn tham số và xử lý khóa trả về.
3. **Driver** thực hiện trao đổi JDBC với hệ quản trị và cung cấp kết quả cho MyBatis.
4. **Hệ quản trị** ghi hàng mới, sinh khóa theo schema, kiểm tra các ràng buộc và xử lý commit.
5. **Ứng dụng** nhận đối tượng sau khi commit thành công; session được đóng bởi `try-with-resources`.

Số dòng ảnh hưởng không phải khóa chính. Trong ví dụ, `affected` kiểm tra kết quả `INSERT`; khóa sinh được MyBatis gán vào `customer.id` qua `keyProperty` nếu cơ chế trả khóa hoạt động đúng.

Nếu có lỗi commit do mất kết nối, việc gọi rollback tiếp theo không chứng minh lần ghi chưa được commit ở máy chủ. Ứng dụng cần phân biệt lỗi rõ ràng trước commit với tình huống kết quả giao dịch chưa xác định.

### 6.3. Khi chuyển sang Spring Boot

Trong cấu hình MyBatis tích hợp Spring thông thường, dịch vụ được gọi qua cơ chế quản lý giao dịch của Spring và dùng Mapper được inject. Transaction manager cùng tích hợp MyBatis–Spring quản lý tài nguyên tham gia giao dịch.

Không sao chép nguyên cách tự mở session, commit và rollback ở ví dụ trên vào một phương thức đang được Spring quản lý giao dịch. Trước hết phải xác định rõ ai sở hữu giao dịch, Mapper dùng `DataSource` nào và lời gọi có thực sự đi qua cơ chế giao dịch đã cấu hình hay không.

`@Transactional` biểu đạt phạm vi giao dịch ở tầng ứng dụng theo cấu hình và quy tắc của Spring. Nó không làm cho hệ thống bên ngoài tự tham gia cùng giao dịch và không khiến SQL thiếu điều kiện nghiệp vụ trở nên đúng.

## 7. Xác định lớp cần kiểm tra khi gặp lỗi

Một lỗi có thể xuất hiện ở nhiều lớp. Nơi ném ngoại lệ không nhất thiết là nơi phát sinh nguyên nhân gốc.

| Hiện tượng | Câu hỏi nên kiểm tra trước | Trách nhiệm liên quan |
|---|---|---|
| Không tìm thấy mapped statement | Namespace, statement id và đăng ký Mapper có khớp không? | Cấu hình MyBatis |
| Hệ quản trị báo sai cú pháp SQL | SQL cuối cùng sau xử lý động có hợp lệ với hệ quản trị đang dùng không? | SQL do người phát triển viết, MyBatis dựng, hệ quản trị kiểm tra |
| Thuộc tính Java nhận sai dữ liệu | Tên cột, alias, `resultMap`, kiểu Java và `TypeHandler` có đúng không? | Ánh xạ MyBatis kết hợp biểu diễn JDBC |
| Email trùng bị từ chối | Có vi phạm ràng buộc duy nhất không, chính sách chuẩn hóa có thống nhất không? | Hệ quản trị bảo vệ ràng buộc; ứng dụng chuyển lỗi |
| Truy vấn đúng nhưng chậm | Đang chậm ở lấy connection, truyền dữ liệu, thực thi SQL hay ánh xạ? | Cần đo xuyên suốt các lớp |
| Một phần dữ liệu vẫn được ghi sau lỗi | Các lệnh có dùng cùng giao dịch không, có bật auto-commit hoặc mở session khác không? | Ứng dụng và cấu hình quản lý tài nguyên |
| Hết connection trong pool | Session/giao dịch có kéo dài, bị rò rỉ hoặc chờ khóa không? | Vòng đời tài nguyên, pool và hoạt động cơ sở dữ liệu |
| Dữ liệu đọc có vẻ cũ | Có cache, giao dịch đọc dài hoặc nguồn đọc khác nhau không? | Chính sách cache và kiến trúc đọc, cơ chế cô lập của hệ quản trị |

Ví dụ, thông báo lỗi đi qua MyBatis không đủ để kết luận MyBatis làm sai. Hệ quản trị có thể đã từ chối dữ liệu vì một ràng buộc hợp lệ. Ngược lại, việc SQL chạy được trong công cụ quản trị chưa chứng minh Mapper đúng: tham số, kiểu JDBC, quyền của tài khoản và ngữ cảnh giao dịch có thể khác.

Khi cần chẩn đoán, ghi nhận SQL cuối cùng, tham số ở mức an toàn, chuỗi nguyên nhân ngoại lệ, thời điểm và ngữ cảnh giao dịch. Không ghi trực tiếp mật khẩu, token hoặc dữ liệu nhạy cảm vào log.

## 8. Phân định trách nhiệm khi tối ưu và kiểm thử

### Tối ưu hiệu năng

Tổng thời gian một lời gọi Mapper có thể bao gồm chờ connection, chuẩn bị câu lệnh, truyền qua mạng, chờ khóa, thực thi SQL, truyền kết quả và ánh xạ đối tượng. Chỉ nhìn thời gian toàn bộ lời gọi không đủ để biết cần tối ưu ở đâu.

- **Ứng dụng:** giới hạn lượng dữ liệu cần lấy, tránh gọi truy vấn lặp lại cho từng phần tử khi có thể thiết kế truy vấn phù hợp hơn.
- **MyBatis:** kiểm soát cách ánh xạ, SQL động, nested select, cache và batch theo nhu cầu.
- **Driver và pool:** kiểm tra khả năng lấy dữ liệu, timeout, kích thước pool và các tùy chọn theo driver đang sử dụng.
- **Hệ quản trị:** phân tích kế hoạch thực thi, chỉ mục, thống kê, khóa và tài nguyên máy chủ.

Batch có thể giảm số lần trao đổi, nhưng không tự giảm mọi chi phí thực thi hoặc giải quyết tranh chấp khóa. Cache có thể giảm truy vấn, nhưng cần chính sách cập nhật và phạm vi phù hợp với các nguồn thay đổi dữ liệu.

### Kiểm thử theo ranh giới

Các lớp cần những loại bằng chứng khác nhau:

| Phạm vi kiểm thử | Điều cần chứng minh |
|---|---|
| Nghiệp vụ ứng dụng | Đầu vào không hợp lệ bị từ chối, quyền được kiểm tra, luồng xử lý đúng |
| Mapper tích hợp | SQL chạy được trên hệ quản trị mục tiêu, tham số và kết quả được ánh xạ đúng |
| Schema và ràng buộc | Trường bắt buộc, tính duy nhất và quan hệ dữ liệu được bảo vệ đúng |
| Giao dịch tích hợp | Các thay đổi thực sự cùng commit hoặc rollback khi có lỗi |
| Tình huống đồng thời | Quy tắc nghiệp vụ vẫn đúng khi nhiều yêu cầu đọc/ghi cạnh tranh |

Mock Mapper có thể giúp kiểm thử quyết định nghiệp vụ, nhưng không chứng minh SQL hợp lệ, khóa sinh được trả đúng hoặc `resultMap` hoạt động. Cơ sở dữ liệu kiểm thử khác hệ quản trị mục tiêu cũng có thể bỏ sót khác biệt về cú pháp, kiểu dữ liệu và cơ chế giao dịch.

## 9. Những nhầm lẫn cần tránh

**“Có Mapper là không cần quan tâm SQL.”** Mapper là giao diện gọi thao tác dữ liệu; người phát triển vẫn sở hữu nội dung SQL, lựa chọn cột và điều kiện truy vấn.

**“Dùng `#{...}` thì truy vấn đã an toàn hoàn toàn.”** Bind tham số xử lý giá trị ở vị trí tham số. Kiểm tra quyền, phạm vi dữ liệu và kiểm soát phần SQL được chèn bằng văn bản vẫn cần thiết.

**“MyBatis tự commit khi phương thức service kết thúc.”** Điều này phụ thuộc cơ chế giao dịch thực tế. Với MyBatis thuần trong ví dụ, ứng dụng gọi commit; với Spring, transaction manager hoàn tất giao dịch theo cấu hình và kết quả thực thi.

**“Đã kiểm tra trùng ở Java thì không cần `UNIQUE`.”** Các yêu cầu đồng thời có thể cùng vượt qua bước kiểm tra. Ràng buộc ở cơ sở dữ liệu bảo vệ tính duy nhất tại nơi thực hiện ghi.

**“Driver làm cho SQL chạy được trên mọi cơ sở dữ liệu.”** JDBC thống nhất giao diện lập trình; cú pháp SQL, kiểu dữ liệu, sinh khóa và nhiều hành vi vẫn phụ thuộc hệ quản trị và khả năng driver.

**“Commit thành công nghĩa là mọi tác động bên ngoài cũng hoàn tất.”** Commit cơ sở dữ liệu chỉ áp dụng cho những tài nguyên thực sự thuộc giao dịch đó. Các bước gửi thông báo hoặc gọi dịch vụ khác cần cơ chế phối hợp riêng.

## 10. Tự kiểm tra

1. Một SQL thiếu điều kiện `tenant_id` nhưng vẫn trả kết quả đúng cú pháp là lỗi thuộc trách nhiệm thiết kế nào?
2. Vì sao Mapper trả `int` sau `INSERT` không đồng nghĩa giá trị đó là khóa chính vừa sinh?
3. Khi email bị trùng, hệ quản trị và ứng dụng mỗi bên phải làm gì?
4. Vì sao hai thao tác gọi trong cùng một phương thức Java vẫn có thể nằm ở hai giao dịch khác nhau?
5. Khi SQL chạy nhanh trong công cụ quản trị nhưng Mapper chậm, cần đo thêm những giai đoạn nào?
6. Vì sao kiểm thử với Mapper giả lập không phát hiện được một `resultMap` sai?

### Gợi ý trả lời

1. Người phát triển phải thiết kế và thực thi phạm vi dữ liệu đúng ở ứng dụng/SQL; MyBatis không tự hiểu quy tắc phân quyền tổ chức.
2. `int` thường biểu diễn số dòng ảnh hưởng trong cách thực thi thông thường của ví dụ. Khóa sinh được lấy qua cơ chế riêng và gán vào thuộc tính đã cấu hình.
3. Hệ quản trị thực thi ràng buộc duy nhất; ứng dụng xử lý lỗi và trả thông báo nghiệp vụ phù hợp.
4. Các thao tác có thể mở session khác, dùng connection khác, bật auto-commit hoặc tham gia những cấu hình giao dịch khác nhau.
5. Cần xem thời gian lấy connection, tham số và kiểu bind, chờ khóa, truyền kết quả, số lần truy vấn, ánh xạ và ngữ cảnh giao dịch thực tế.
6. Mapper giả lập không chạy SQL, không nhận `ResultSet` từ driver và không thực thi ánh xạ của MyBatis.

Khi thiết kế một thao tác dữ liệu, hãy chỉ rõ bốn việc: ứng dụng yêu cầu điều gì, MyBatis chuyển yêu cầu thành thao tác dữ liệu ra sao, driver vận chuyển yêu cầu bằng cách nào và hệ quản trị bảo đảm điều gì khi thực thi. Ranh giới rõ ràng giúp việc viết SQL, tích hợp giao dịch, kiểm thử và chẩn đoán lỗi có căn cứ.