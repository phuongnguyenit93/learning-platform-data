# Nhận khóa qua `useGeneratedKeys`

Khi cơ sở dữ liệu sinh khóa chính cho một bản ghi mới, ứng dụng thường cần dùng khóa đó ngay sau lệnh `INSERT`: trả mã tài nguyên cho phía gọi, tạo bản ghi con hoặc tải lại dữ liệu vừa lưu. Với MyBatis, `useGeneratedKeys` yêu cầu JDBC trả khóa được sinh và ánh xạ khóa ấy vào đối tượng tham số của Mapper.

Bài này thuộc chương **Khóa sinh** trong module **MYBATIS**. Trọng tâm là chủ động viết câu SQL, khai báo đúng nơi nhận khóa và hiểu thời điểm khóa xuất hiện khi dùng `SqlSession`, giao dịch và batch. Cách nhận khóa này là một phần của việc ánh xạ tham số và kết quả nhất quán; nó không thay thế thiết kế giao dịch hay kiểm tra hành vi của JDBC driver.

## 1. Kết quả cần đạt

Sau bài học, bạn có thể:

- Cấu hình `useGeneratedKeys`, `keyProperty` và `keyColumn` cho một câu `INSERT`.
- Phân biệt số dòng bị tác động với khóa chính được sinh.
- Nhận khóa vào một POJO, tham số có `@Param` hoặc danh sách bản ghi.
- Xác định thời điểm đọc khóa khi chạy thông thường, chạy batch và khi rollback.
- Chẩn đoán các trường hợp khóa vẫn `null`, khóa gán sai đối tượng hoặc chỉ một phần danh sách nhận được khóa.

## 2. MyBatis lấy khóa từ đâu?

Luồng xử lý thông thường có thể hình dung như sau:

```text
Ứng dụng tạo Customer với id = null
                 |
                 v
Mapper thực thi INSERT bằng PreparedStatement
                 |
                 v
Cơ sở dữ liệu chèn dòng và sinh id
                 |
                 v
JDBC driver cung cấp generated keys
                 |
                 v
MyBatis đọc khóa và gán vào customer.id
                 |
                 v
Ứng dụng đọc customer.getId()
```

Ba thành phần cùng tham gia:

| Thành phần | Trách nhiệm |
| --- | --- |
| Cơ sở dữ liệu | Sinh khóa theo định nghĩa bảng, chẳng hạn identity hoặc auto increment |
| JDBC driver | Cung cấp khóa thông qua cơ chế generated keys của JDBC |
| MyBatis | Yêu cầu driver trả khóa, đọc kết quả và gán vào thuộc tính được khai báo |

`useGeneratedKeys` không tự tạo một thuật toán sinh ID trong Java. Nó cũng không thêm một cột tự tăng vào bảng. Nếu schema không sinh khóa và câu SQL không cung cấp khóa phù hợp, chỉ thêm thuộc tính này vào Mapper không giải quyết được vấn đề.

Một điểm cần nhớ: **khóa được gán ngược vào tham số đầu vào**. Nó không tự biến giá trị trả về của phương thức Mapper thành ID.

## 3. Ví dụ nền: thêm một khách hàng và nhận ID

### 3.1. Bảng có khóa do cơ sở dữ liệu sinh

Ví dụ dùng cú pháp identity phù hợp với H2 để dễ tạo môi trường thực hành:

```sql
CREATE TABLE customer (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    email VARCHAR(255) NOT NULL UNIQUE,
    display_name VARCHAR(100) NOT NULL
);
```

Nếu sử dụng một hệ quản trị khác, hãy dùng cách khai báo khóa sinh của hệ quản trị đó. Phần ánh xạ MyBatis phía dưới vẫn dựa trên cùng một nguyên tắc: bỏ cột `id` khỏi `INSERT` và lấy khóa được driver trả lại.

### 3.2. Đối tượng tham số có thuộc tính nhận khóa

```java
package com.example.customer;

public class Customer {
    private Long id;
    private String email;
    private String displayName;

    public Customer() {
    }

    public Customer(String email, String displayName) {
        this.email = email;
        this.displayName = displayName;
    }

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public String getEmail() {
        return email;
    }

    public void setEmail(String email) {
        this.email = email;
    }

    public String getDisplayName() {
        return displayName;
    }

    public void setDisplayName(String displayName) {
        this.displayName = displayName;
    }
}
```

`Long` giúp biểu diễn trạng thái chưa có khóa bằng `null`. Nếu dùng `long`, giá trị mặc định `0` dễ bị hiểu nhầm là một ID đã có. Kiểu thuộc tính phải chứa được miền giá trị của cột khóa; tránh dùng `Integer` cho cột có thể tăng vượt giới hạn số nguyên 32 bit.

Setter làm rõ cách MyBatis ghi khóa vào đối tượng. Trong ví dụ này, hãy dùng POJO có thể cập nhật thuộc tính. Không giả định rằng Java record, đối tượng bất biến hoặc đối tượng chỉ có constructor sẽ tự nhận được khóa theo cách tương tự.

### 3.3. Interface Mapper

```java
package com.example.customer;

public interface CustomerMapper {
    int insert(Customer customer);
}
```

Phương thức trả `int` để thể hiện số dòng bị tác động trong chế độ thực thi thông thường. Khóa được nhận qua `customer.id`.

### 3.4. XML Mapper

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">

<mapper namespace="com.example.customer.CustomerMapper">
    <insert id="insert"
            parameterType="com.example.customer.Customer"
            useGeneratedKeys="true"
            keyProperty="id"
            keyColumn="id">
        INSERT INTO customer (email, display_name)
        VALUES (#{email}, #{displayName})
    </insert>
</mapper>
```

Các điểm quan trọng:

- `namespace` khớp tên đầy đủ của interface.
- `id="insert"` khớp tên phương thức Mapper.
- SQL không truyền `id`, vì schema chịu trách nhiệm sinh nó.
- `#{email}` và `#{displayName}` lấy giá trị từ đối tượng Java và dùng tham số JDBC.
- `keyProperty="id"` chỉ ra thuộc tính Java cần được cập nhật.
- `keyColumn="id"` chỉ ra tên cột khóa trong cơ sở dữ liệu.

Không đổi `#{...}` thành `${...}` để xử lý khóa sinh. `${...}` chèn trực tiếp văn bản vào SQL và không cần thiết trong ví dụ này.

### 3.5. Gọi bằng `SqlSession`

Giả sử `SqlSessionFactory` đã được cấu hình với DataSource, Mapper và giao dịch phù hợp:

```java
Customer customer = new Customer(
    "linh@example.com",
    "Nguyễn Linh"
);

try (SqlSession session = sqlSessionFactory.openSession(false)) {
    CustomerMapper mapper = session.getMapper(CustomerMapper.class);

    int affectedRows = mapper.insert(customer);

    if (affectedRows != 1) {
        throw new IllegalStateException("Số dòng được thêm không hợp lệ");
    }
    if (customer.getId() == null) {
        throw new IllegalStateException("Không nhận được khóa sinh");
    }

    Long generatedId = customer.getId();
    System.out.println("ID vừa nhận: " + generatedId);

    session.commit();
}
```

Với cách thực thi thông thường, sau khi `mapper.insert(customer)` hoàn tất thành công, MyBatis đã có cơ hội gán khóa vào `customer.id`. Khóa có thể được đọc trước `commit`, nhưng dữ liệu chỉ trở thành kết quả đã được xác nhận khi giao dịch commit thành công.

Ví dụ dùng `openSession(false)` để thể hiện rõ việc tắt auto commit. Nếu có lỗi trước `commit`, phiên phải được đóng và giao dịch chưa commit phải được xử lý rollback theo vòng đời phiên. Trong mã nghiệp vụ phức tạp, nên biểu diễn nhánh rollback một cách rõ ràng hoặc giao việc quản lý giao dịch cho Spring.

## 4. Hiểu đúng ba thuộc tính cấu hình

| Thuộc tính | Ý nghĩa | Giá trị trong ví dụ |
| --- | --- | --- |
| `useGeneratedKeys` | Bật việc lấy khóa qua cơ chế generated keys của JDBC | `true` |
| `keyProperty` | Thuộc tính hoặc đường dẫn thuộc tính trong tham số Java cần nhận khóa | `id` |
| `keyColumn` | Tên cột khóa do cơ sở dữ liệu hoặc driver cung cấp | `id` |

### 4.1. `keyProperty` thuộc về Java

Nếu Java dùng tên `customerId` còn bảng dùng tên `customer_id`, cấu hình cần phân biệt hai tên:

```xml
<insert id="insert"
        useGeneratedKeys="true"
        keyProperty="customerId"
        keyColumn="customer_id">
    INSERT INTO customer (email, display_name)
    VALUES (#{email}, #{displayName})
</insert>
```

Đoạn này giả định đối tượng Java có thuộc tính ghi được tên `customerId` và bảng có cột khóa `customer_id`. Không thay tên trong ví dụ mà giữ nguyên POJO chỉ có `id`.

`keyProperty` không phải tên alias trong `SELECT`, cũng không phải tên cột mặc định được suy ra từ một `resultMap`.

### 4.2. `keyColumn` thuộc về cơ sở dữ liệu

Một số tổ hợp cơ sở dữ liệu và driver làm việc tốt khi bỏ `keyColumn`. Một số trường hợp cần chỉ rõ cột, đặc biệt khi driver trả nhiều cột hoặc vị trí cột khóa không phù hợp với giả định mặc định. Với PostgreSQL, việc chỉ rõ cột khóa có thể cần thiết khi cột khóa không nằm đầu danh sách cột của bảng.

Khai báo `keyColumn` bằng tên cột thực tế và kiểm tra trên hệ quản trị đang triển khai. Không giả định rằng mọi driver đều hỗ trợ như nhau việc yêu cầu khóa theo tên cột.

### 4.3. `useGeneratedKeys` không phải `resultMap`

`resultMap` ánh xạ các hàng kết quả của truy vấn vào đối tượng. `keyProperty` xác định nơi MyBatis gán khóa sau khi ghi dữ liệu. Hai cơ chế phục vụ hai thời điểm khác nhau.

Ví dụ, cấu hình chuyển `display_name` thành `displayName` khi đọc khách hàng không tự khai báo nơi nhận khóa khi thêm khách hàng. Bật `mapUnderscoreToCamelCase` cũng không sửa được một `keyProperty` viết sai.

## 5. Giá trị trả về của Mapper có phải ID không?

Xét lời gọi:

```java
int affectedRows = mapper.insert(customer);
Long generatedId = customer.getId();
```

Trong chế độ thông thường:

- `affectedRows` là số dòng bị tác động theo kết quả thực thi câu lệnh.
- `generatedId` là khóa được gán vào tham số.

Ví dụ, lệnh đầu tiên có thể thêm một dòng với ID `57`. Kết quả trả về của `insert` vẫn thường là `1`, trong khi `customer.getId()` là `57`.

Việc đổi chữ ký thành:

```java
Long insert(Customer customer);
```

không làm MyBatis tự trả về khóa sinh. Với kiểu trả về số được hỗ trợ cho lệnh ghi, giá trị đó vẫn phản ánh số dòng bị tác động. Đừng xây dựng API nghiệp vụ dựa trên cách hiểu sai này.

Nếu lớp service muốn trả ID cho bên gọi, hãy viết rõ:

```java
public Long createCustomer(Customer customer) {
    customerMapper.insert(customer);

    Long id = customer.getId();
    if (id == null) {
        throw new IllegalStateException("Thiếu ID sau INSERT");
    }
    return id;
}
```

Phương thức trên cần được gọi trong ranh giới giao dịch phù hợp. Việc nó trả một ID không tự chứng minh giao dịch đã commit; thời điểm commit phụ thuộc nơi quản lý giao dịch.

## 6. Khi tham số có tên với `@Param`

Tên tham số làm thay đổi đường dẫn mà MyBatis nhìn thấy. Nếu bọc tham số dưới tên `customer`, nên dùng đường dẫn đầy đủ cho cả SQL và nơi nhận khóa.

```java
package com.example.customer;

import org.apache.ibatis.annotations.Param;

public interface CustomerMapper {
    int insertNamed(@Param("customer") Customer customer);
}
```

```xml
<insert id="insertNamed"
        useGeneratedKeys="true"
        keyProperty="customer.id"
        keyColumn="id">
    INSERT INTO customer (email, display_name)
    VALUES (#{customer.email}, #{customer.displayName})
</insert>
```

Ở đây:

```text
customer          tên tham số do @Param khai báo
customer.id       đường dẫn đến thuộc tính nhận khóa
customer.email    đường dẫn lấy dữ liệu cho câu INSERT
```

Đường dẫn đầy đủ đặc biệt quan trọng khi một phương thức có nhiều tham số:

```java
int insertForTenant(
    @Param("customer") Customer customer,
    @Param("tenantId") Long tenantId
);
```

Nếu bảng có thêm `tenant_id`, phần ánh xạ có thể là:

```xml
<insert id="insertForTenant"
        useGeneratedKeys="true"
        keyProperty="customer.id"
        keyColumn="id">
    INSERT INTO customer (tenant_id, email, display_name)
    VALUES (#{tenantId}, #{customer.email}, #{customer.displayName})
</insert>
```

Ví dụ nhiều tham số giả định schema đã bổ sung `tenant_id`. Không dùng nguyên câu SQL này với bảng nền chỉ có ba cột.

Không dùng `keyProperty="tenantId"` nếu khóa cần nhận thuộc về `customer.id`. Tên một tham số có sẵn trong phương thức không có nghĩa tham số đó là đích nhận khóa.

## 7. Cấu hình bằng annotation

Nếu dự án đặt SQL trực tiếp trên Mapper, cấu hình tương đương có thể viết như sau:

```java
package com.example.customer;

import org.apache.ibatis.annotations.Insert;
import org.apache.ibatis.annotations.Options;

public interface CustomerMapper {
    @Insert("""
        INSERT INTO customer (email, display_name)
        VALUES (#{email}, #{displayName})
        """)
    @Options(
        useGeneratedKeys = true,
        keyProperty = "id",
        keyColumn = "id"
    )
    int insert(Customer customer);
}
```

Ví dụ dùng text block của Java. Nếu phiên bản Java của dự án chưa hỗ trợ text block, có thể viết chuỗi SQL thông thường.

Với `@Param("customer")`, đổi cả SQL sang `#{customer.email}`, `#{customer.displayName}` và cấu hình thành `keyProperty = "customer.id"`.

Chọn một nơi khai báo statement cho phương thức tương ứng. Không đăng ký trùng cùng một statement bằng cả XML và annotation.

## 8. SQL động có làm thay đổi cách nhận khóa không?

SQL động chỉ thay đổi văn bản và tham số của câu lệnh. Nếu câu `INSERT` cuối cùng vẫn sinh khóa và driver trả khóa đúng, nơi nhận khóa vẫn được xác định bởi `keyProperty`.

Ví dụ chỉ truyền `display_name` khi có giá trị, với điều kiện schema cho phép cột này nhận mặc định hoặc `NULL`:

```xml
<insert id="insertDynamic"
        useGeneratedKeys="true"
        keyProperty="id"
        keyColumn="id">
    INSERT INTO customer
    <trim prefix="(" suffix=")" suffixOverrides=",">
        email,
        <if test="displayName != null">
            display_name,
        </if>
    </trim>
    <trim prefix="VALUES (" suffix=")" suffixOverrides=",">
        #{email},
        <if test="displayName != null">
            #{displayName},
        </if>
    </trim>
</insert>
```

Bảng nền trong mục 3 khai báo `display_name NOT NULL` và không có giá trị mặc định. Vì vậy, với schema đó, hãy luôn cung cấp `displayName`, hoặc điều chỉnh schema phù hợp trước khi thử nhánh bỏ cột.

Không thêm `id = null` vào `INSERT` chỉ vì muốn dùng khóa sinh. Việc bỏ cột khóa hay truyền `NULL` có thể mang ý nghĩa khác nhau giữa các hệ quản trị và từng kiểu identity.

## 9. Chèn nhiều dòng bằng một câu SQL

Một câu `INSERT` nhiều dòng có thể dùng `<foreach>`:

```java
import java.util.List;
import org.apache.ibatis.annotations.Param;

public interface CustomerMapper {
    int insertMany(@Param("customers") List<Customer> customers);
}
```

```xml
<insert id="insertMany"
        useGeneratedKeys="true"
        keyProperty="customers.id"
        keyColumn="id">
    INSERT INTO customer (email, display_name)
    VALUES
    <foreach collection="customers" item="customer" separator=",">
        (#{customer.email}, #{customer.displayName})
    </foreach>
</insert>
```

Ở đây `keyProperty="customers.id"` hướng MyBatis đến thuộc tính `id` của từng phần tử trong danh sách tham số `customers`. `customer` trong `item="customer"` chỉ là biến lặp khi dựng SQL; đó không phải tên tham số gốc để tùy ý dùng làm tiền tố nhận khóa.

Cách gọi:

```java
List<Customer> customers = List.of(
    new Customer("an@example.com", "An"),
    new Customer("binh@example.com", "Bình")
);

int affectedRows = mapper.insertMany(customers);

for (Customer customer : customers) {
    if (customer.getId() == null) {
        throw new IllegalStateException("Có bản ghi chưa nhận được ID");
    }
}
```

Danh sách tạo bằng `List.of` không cho thay đổi cấu trúc, nhưng các phần tử `Customer` trong ví dụ vẫn là các đối tượng có thể cập nhật `id`.

Các điều kiện cần xác nhận trước khi áp dụng:

1. Cơ sở dữ liệu chấp nhận cú pháp `INSERT ... VALUES (...), (...)` đang dùng.
2. Driver trả đủ khóa cho số dòng đã thêm.
3. Thứ tự các khóa driver trả tương ứng với thứ tự đầu vào theo hành vi được hỗ trợ của tổ hợp cơ sở dữ liệu và driver đó.
4. MyBatis và driver đang sử dụng gán được khóa cho toàn bộ danh sách.

Không suy diễn rằng một ví dụ chạy tốt trên một driver sẽ đúng với mọi driver. Cần kiểm thử tích hợp với hệ quản trị thực tế, nhất là khi có trigger, upsert hoặc các tùy chọn tối ưu batch của driver.

Không gọi statement với danh sách rỗng: SQL sẽ thiếu các nhóm giá trị. Lớp service nên trả ngay hoặc từ chối dữ liệu đầu vào trước khi gọi Mapper.

Không suy ra ID của các dòng sau bằng cách cộng `1` vào ID đầu tiên. Sequence, auto increment, trigger, chèn đồng thời và cấu hình tăng khóa có thể khiến các ID không liên tiếp.

## 10. Phân biệt nhiều dòng và `ExecutorType.BATCH`

Hai kỹ thuật có thể cùng hướng đến việc ghi nhiều bản ghi nhưng khác cơ chế:

| Kỹ thuật | Cách gửi lệnh | Thời điểm nên kiểm tra khóa |
| --- | --- | --- |
| Một `INSERT` nhiều dòng | Một câu SQL chứa nhiều nhóm `VALUES` | Sau khi statement thực thi thành công |
| `ExecutorType.BATCH` | Nhiều lần gọi statement được xếp vào batch JDBC | Sau khi batch đã được thực thi, thường qua `flushStatements()` hoặc `commit()` |

Ví dụ batch dùng lại statement `insert` ở mục 3:

```java
import java.util.ArrayList;
import java.util.List;
import org.apache.ibatis.session.ExecutorType;
import org.apache.ibatis.session.SqlSession;

List<Customer> customers = new ArrayList<>();
customers.add(new Customer("ha@example.com", "Hà"));
customers.add(new Customer("minh@example.com", "Minh"));

try (SqlSession session = sqlSessionFactory.openSession(
        ExecutorType.BATCH, false)) {
    try {
        CustomerMapper mapper = session.getMapper(CustomerMapper.class);

        for (Customer customer : customers) {
            mapper.insert(customer);
        }

        session.flushStatements();

        for (Customer customer : customers) {
            if (customer.getId() == null) {
                throw new IllegalStateException("Batch chưa trả đủ khóa");
            }
        }

        session.commit();
    } catch (RuntimeException exception) {
        session.rollback();
        throw exception;
    }
}
```

Điểm cần chú ý:

- Không đọc ID ngay sau mỗi lần gọi `mapper.insert` trong vòng lặp và giả định nó đã có.
- Giá trị trả về của lệnh ghi trong batch không được dùng như số dòng thực tế của từng lệnh tại thời điểm xếp hàng.
- `flushStatements()` thực thi các lệnh đang chờ; nó không đồng nghĩa giao dịch đã commit.
- Việc nhận khóa sau flush vẫn phụ thuộc hỗ trợ của driver cho batch generated keys.
- Mỗi dòng nên dùng một đối tượng tham số riêng. Nếu liên tục sửa và đưa cùng một đối tượng vào batch, việc gán khóa về sau có thể không tương ứng với những đối tượng mà ứng dụng muốn giữ.

Nếu cần ID của bản ghi cha để tạo bản ghi con ngay, hãy bảo đảm lệnh tạo cha đã thực thi và khóa đã được nhận trước khi dựng lệnh ghi con. Với batch, điều đó có thể yêu cầu flush tại ranh giới phù hợp và ảnh hưởng lợi ích hiệu năng.

## 11. Khóa đã có nhưng giao dịch rollback

Khóa sinh và trạng thái commit là hai thông tin khác nhau:

```text
INSERT thành công
       |
       +--> customer.id đã được gán
       |
       v
Lệnh tiếp theo bị lỗi
       |
       v
ROLLBACK
       |
       +--> Dòng dữ liệu không còn trong giao dịch đã commit
       +--> customer.id trong bộ nhớ có thể vẫn giữ giá trị cũ
```

MyBatis không tự đặt `customer.id` về `null` khi rollback. Thuộc tính trên đối tượng Java không phải bản sao được cơ sở dữ liệu tự quản lý theo giao dịch.

Hệ quả thực tế:

- Không dùng `id != null` làm bằng chứng khách hàng đã được lưu bền vững.
- Không công bố kết quả thành công cho hệ thống khác chỉ dựa trên việc đã nhận ID.
- Khi thử lại thao tác, nên tạo đối tượng đầu vào phù hợp với lần thử mới; không vô tình coi ID cũ là một bản ghi đang tồn tại.
- Không kiểm thử bằng giả định ID luôn liên tục hoặc bắt đầu từ `1`. Cơ chế sinh khóa có thể tiêu thụ giá trị ngay cả khi giao dịch rollback.

Trong ứng dụng Spring Boot, Mapper thường tham gia giao dịch do Spring quản lý:

```java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class CustomerService {
    private final CustomerMapper customerMapper;

    public CustomerService(CustomerMapper customerMapper) {
        this.customerMapper = customerMapper;
    }

    @Transactional
    public Long create(String email, String displayName) {
        Customer customer = new Customer(email, displayName);
        customerMapper.insert(customer);

        if (customer.getId() == null) {
            throw new IllegalStateException("Không nhận được khóa sinh");
        }
        return customer.getId();
    }
}
```

Ví dụ giả định MyBatis đã được tích hợp với DataSource và transaction manager của Spring, Mapper đã được đăng ký và phương thức service được gọi qua proxy giao dịch. Không tự mở một `SqlSession` độc lập trong phương thức này. Nếu có giao dịch ngoài bao quanh, commit cuối cùng có thể xảy ra khi giao dịch ngoài kết thúc.

## 12. Những gì `useGeneratedKeys` không tự lấy về

Giả sử bảng còn có các cột:

```sql
created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
status VARCHAR(20) DEFAULT 'ACTIVE'
```

Việc nhận được `id` không có nghĩa các thuộc tính `createdAt` và `status` trên đối tượng Java đã được cập nhật. Phần được gán phụ thuộc các cột được trả và cấu hình nhận khóa cụ thể; ví dụ trong bài chỉ yêu cầu cột `id`.

Nếu API cần toàn bộ trạng thái sau khi lưu, một cách rõ ràng là truy vấn lại bằng khóa vừa nhận:

```java
customerMapper.insert(customer);
Customer saved = customerMapper.findById(customer.getId());
```

Phương thức `findById` cần có statement truy vấn và ánh xạ kết quả tương ứng. Thao tác đọc lại nên dùng trong cùng ngữ cảnh giao dịch nếu nghiệp vụ yêu cầu thấy dữ liệu vừa ghi.

Một số hệ quản trị hỗ trợ trả dữ liệu ngay từ câu lệnh ghi bằng cú pháp riêng như `RETURNING` hoặc `OUTPUT`. Đó là cách ánh xạ khác, cần cấu hình phù hợp với hệ quản trị và phiên bản MyBatis; không chỉ thêm cú pháp vào `INSERT` rồi mặc định cho rằng `useGeneratedKeys` sẽ ánh xạ một đối tượng kết quả bất kỳ.

Nếu khóa cần được lấy trước câu `INSERT`, hoặc driver không cung cấp generated keys theo nhu cầu, có thể cân nhắc một chiến lược khác như `<selectKey>`. Hãy chọn một cơ chế rõ ràng cho statement. Không ghép `<selectKey>` với `useGeneratedKeys` rồi giả định hai cơ chế sẽ bổ sung cho nhau.

## 13. Những lỗi thường gặp

| Hiện tượng | Nguyên nhân cần kiểm tra | Hướng xử lý |
| --- | --- | --- |
| `insert` trả `1` nhưng `id` vẫn `null` | Chưa bật nhận khóa, sai `keyProperty`, driver không trả khóa hoặc đang dùng batch chưa flush | Kiểm tra statement thực tế và thời điểm thực thi |
| Báo không tìm thấy thuộc tính nhận khóa | `keyProperty` sai tên hoặc thiếu tiền tố tham số | Đối chiếu POJO, `@Param` và đường dẫn trong XML |
| Chỉ một phần tử trong danh sách có ID | Driver không trả đủ khóa hoặc ánh xạ danh sách chưa đúng | Kiểm tra multi row/batch với đúng driver; không tự bù ID bằng phép cộng |
| Thuộc tính nhận một giá trị không phải khóa mong muốn | Driver trả cột khác hoặc chưa xác định cột khóa phù hợp | Khai báo đúng `keyColumn`, kiểm tra schema và các cột được trả |
| Tràn số hoặc lỗi chuyển kiểu | Kiểu Java không phù hợp với kiểu và miền giá trị khóa | Chọn kiểu nhận đúng, chẳng hạn `Long` cho khóa số lớn |
| Có ID nhưng không tìm thấy bản ghi sau đó | Giao dịch chưa commit, đã rollback hoặc đang đọc từ nguồn chưa thấy dữ liệu mới | Xem ranh giới giao dịch và nguồn kết nối dùng để đọc |
| Chạy tốt với H2 nhưng lỗi trên môi trường triển khai | Hành vi generated keys hoặc cú pháp SQL khác giữa các hệ quản trị | Kiểm thử tích hợp trên hệ quản trị đích |
| Batch lỗi ở `flushStatements` dù các lời gọi Mapper trước đó chưa lỗi | Lệnh mới được thực thi khi flush | Xử lý lỗi và rollback tại ranh giới thực thi batch |

Khi chẩn đoán, nên đi từ dữ liệu cụ thể:

1. Statement Mapper nào thực sự được gọi?
2. SQL cuối cùng có bỏ cột identity theo đúng schema không?
3. Đối tượng nào được truyền vào và đâu là nơi cần nhận khóa?
4. Lệnh đã thực thi hay mới được xếp vào batch?
5. Driver có trả khóa cho đúng kiểu câu lệnh đó không?
6. Giao dịch đã commit hay đã rollback?

Không sửa ngẫu nhiên `resultMap`, cache hoặc SQL truy vấn khi chưa xác định lỗi nằm ở đâu. Cache không phải nguồn sinh ID. Một `TypeHandler` có thể liên quan nếu kiểu khóa là kiểu Java đặc biệt, nhưng không thay thế việc driver phải cung cấp khóa và `keyProperty` phải trỏ đúng đối tượng.

## 14. Kiểm thử hành vi cần có trong dự án

Mock Mapper chỉ chứng minh rằng mã của bạn gọi một phương thức. Nó không chứng minh JDBC trả khóa hoặc MyBatis gán khóa đúng. Với chức năng này, kiểm thử tích hợp là bằng chứng phù hợp.

Một kiểm thử tối thiểu nên thực hiện:

```text
Tạo Customer mới với id = null
    -> Gọi INSERT
    -> Xác nhận số dòng theo chế độ thực thi đang dùng
    -> Xác nhận id khác null
    -> SELECT theo id vừa nhận
    -> Đối chiếu email và displayName của đúng khách hàng
```

Ví dụ phần kiểm tra với JUnit, giả định bài kiểm thử đã mở một `SqlSession` thông thường và đăng ký các statement cần thiết:

```java
Customer customer = new Customer(
    "test-generated-key@example.com",
    "Khách kiểm thử"
);

assertNull(customer.getId());

int rows = mapper.insert(customer);

assertEquals(1, rows);
assertNotNull(customer.getId());

Customer loaded = mapper.findById(customer.getId());
assertNotNull(loaded);
assertEquals(customer.getId(), loaded.getId());
assertEquals(customer.getEmail(), loaded.getEmail());
```

Đây là phần kiểm tra minh họa, cần bổ sung fixture cơ sở dữ liệu, Mapper `findById` và vòng đời giao dịch của bộ kiểm thử. Không đưa một ID cố định như `1L` vào kỳ vọng nếu điều bạn cần kiểm tra là khả năng nhận đúng khóa của dòng vừa thêm.

Các tình huống nên mở rộng khi dự án có sử dụng:

- Một tham số được đặt tên bằng `@Param`.
- Nhiều tham số, trong đó khóa phải gán vào đúng đối tượng.
- Hai hoặc nhiều dòng trong một `INSERT`, xác nhận ID gắn đúng từng email.
- Batch đã flush, xác nhận mọi đối tượng nhận được khóa và truy vấn ra đúng bản ghi.
- Rollback sau khi nhận khóa, xác nhận đối tượng có thể còn ID nhưng dữ liệu chưa được lưu bền vững.
- Chèn đồng thời từ nhiều kết nối, xác nhận mỗi yêu cầu nhận đúng khóa của chính nó.

Không dùng `SELECT MAX(id)` để thay cho nhận khóa. Trong hệ thống có nhiều giao dịch, giá trị lớn nhất có thể thuộc bản ghi của một yêu cầu khác. Việc đọc khóa thông qua chính statement và kết nối đang thực thi giúp tránh loại nhầm lẫn này.

## 15. Bài thực hành

Tạo bảng `customer` và đối tượng như ví dụ nền, sau đó thực hiện tuần tự:

1. Viết Mapper XML với `useGeneratedKeys="true"`, `keyProperty="id"` và `keyColumn="id"`.
2. Chèn một khách hàng, ghi nhận riêng số dòng bị tác động và ID.
3. Thêm statement truy vấn theo ID để xác nhận khóa thuộc đúng email vừa chèn.
4. Đổi phương thức thành `insertNamed(@Param("customer") Customer customer)` và sửa đường dẫn tham số cho phù hợp.
5. Chèn hai khách hàng bằng một câu `INSERT` nhiều dòng; đối chiếu ID và email của từng phần tử.
6. Thử cùng statement đơn trong `ExecutorType.BATCH`, đọc ID sau `flushStatements()`.
7. Rollback một lần thêm thành công và quan sát sự khác nhau giữa trạng thái đối tượng Java với dữ liệu đã commit.

Bài thực hành đạt yêu cầu khi bạn giải thích được vì sao `insert` thường trả `1`, vì sao ID nằm trên đối tượng tham số, và vì sao có ID vẫn chưa đủ để kết luận giao dịch đã commit.

## 16. Các điểm cần ghi nhớ

- `useGeneratedKeys` dùng cơ chế generated keys của JDBC để nhận khóa do cơ sở dữ liệu sinh.
- `keyProperty` là đường dẫn thuộc tính Java; `keyColumn` là tên cột cơ sở dữ liệu.
- Giá trị trả về của Mapper ghi dữ liệu không tự trở thành ID.
- Với `@Param`, hãy thể hiện rõ đối tượng nhận khóa bằng đường dẫn như `customer.id`.
- Multi row và batch cần được kiểm tra với đúng hệ quản trị và JDBC driver đang sử dụng.
- Trong batch, chỉ kỳ vọng nhận khóa sau khi các statement đã được thực thi.
- Khóa trong đối tượng Java có thể còn nguyên sau rollback; commit mới xác nhận kết quả giao dịch.