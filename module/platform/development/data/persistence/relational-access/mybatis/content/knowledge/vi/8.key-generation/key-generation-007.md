# Nhận khóa khi tham số được đặt tên bằng `@Param`

Khi một phương thức Mapper dùng `@Param`, đối tượng đầu vào được đặt dưới một tên trong ngữ cảnh tham số của MyBatis. Tên đó cần xuất hiện đúng chỗ trong SQL và trong đường dẫn nhận khóa. Với `@Param("customer")`, cấu hình rõ ràng thường là `keyProperty="customer.id"`, còn dữ liệu SQL được lấy qua `#{customer.email}`.

Bài này thuộc chương **Khóa sinh** của module **MYBATIS**. Mục tiêu là viết SQL chủ động nhưng vẫn ánh xạ nhất quán từ tham số Java đến câu lệnh JDBC và từ khóa sinh trở lại đúng đối tượng. Nội dung liên hệ Mapper, `SqlSession`, batch, giao dịch và tích hợp Spring Boot tại những điểm ảnh hưởng trực tiếp đến việc nhận khóa.

## 1. Vấn đề xuất hiện khi thêm `@Param`

Ban đầu Mapper có thể chỉ nhận một POJO:

```java
int insert(Customer customer);
```

XML tương ứng:

```xml
<insert id="insert"
        useGeneratedKeys="true"
        keyProperty="id"
        keyColumn="id">
    INSERT INTO customer (email, display_name)
    VALUES (#{email}, #{displayName})
</insert>
```

Đối tượng `Customer` là ngữ cảnh trực tiếp của các đường dẫn trên. Sau đó, bạn đặt tên tham số để câu SQL rõ ràng hơn:

```java
int insert(@Param("customer") Customer customer);
```

Lúc này, hãy biểu diễn đường dẫn từ tên đã khai báo:

```xml
<insert id="insert"
        useGeneratedKeys="true"
        keyProperty="customer.id"
        keyColumn="id">
    INSERT INTO customer (email, display_name)
    VALUES (#{customer.email}, #{customer.displayName})
</insert>
```

Hai nhóm cấu hình phải được xem cùng nhau:

- `#{customer.email}`: đọc dữ liệu từ đối tượng để truyền vào SQL.
- `keyProperty="customer.id"`: ghi khóa sinh trở lại thuộc tính của đối tượng đó.

Chỉ sửa placeholder trong SQL nhưng giữ một đường dẫn nhận khóa không rõ đích có thể khiến câu lệnh ghi thành công mà việc gán khóa thất bại.

## 2. Mô hình tham số: tên là một phần của đường dẫn

Với phương thức:

```java
int insert(@Param("customer") Customer customer);
```

có thể hình dung ngữ cảnh tham số theo mô hình khái niệm:

```text
Ngữ cảnh tham số của statement
└── customer
    ├── id = null
    ├── email = "linh@example.com"
    └── displayName = "Nguyễn Linh"
```

Khóa cần được gán vào:

```text
customer -> id
```

Tương ứng:

```xml
keyProperty="customer.id"
```

MyBatis có thể còn tạo những alias nội bộ như `param1`, `param2`. Mô hình trên chỉ thể hiện các tên mà hợp đồng Mapper chủ động khai báo. Không nên phụ thuộc các alias theo vị trí nếu bạn đã có tên rõ ràng bằng `@Param`.

Ba điều cần phân biệt:

| Tên | Thuộc về đâu? | Ví dụ |
| --- | --- | --- |
| Tên trong `@Param` | Gốc đường dẫn tham số MyBatis | `customer` |
| Tên thuộc tính Java | Phần tiếp theo của đường dẫn | `id`, `displayName` |
| Tên cột cơ sở dữ liệu | SQL và cấu hình cột khóa | `id`, `display_name` |

`@Param` không đổi tên thuộc tính trong POJO và không đổi schema của bảng. Nó đặt một tên để MyBatis truy cập đối số của phương thức Mapper.

## 3. Ví dụ nền có thể triển khai

### 3.1. Schema

Ví dụ dùng cú pháp identity phù hợp với H2 để thực hành:

```sql
CREATE TABLE customer (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    email VARCHAR(255) NOT NULL UNIQUE,
    display_name VARCHAR(100) NOT NULL,
    source VARCHAR(30) NOT NULL DEFAULT 'WEB'
);
```

Nếu dùng hệ quản trị khác, thay phần khai báo khóa sinh bằng cú pháp tương thích. Các ví dụ MyBatis vẫn dựa trên nguyên tắc không truyền `id` trong `INSERT`, để cơ sở dữ liệu sinh rồi nhận khóa qua JDBC.

Cột `source` có giá trị mặc định để ví dụ một tham số có thể chỉ chèn email và tên. Các ví dụ nhiều tham số phía sau sẽ truyền cột này một cách tường minh.

### 3.2. POJO nhận khóa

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

`Long id` cho phép biểu diễn trạng thái chưa nhận khóa bằng `null`. Đối tượng có setter để MyBatis gán khóa sau khi câu lệnh được thực thi.

Không mặc định áp dụng cách gán này cho một DTO bất biến hoặc Java record chứa trực tiếp trường ID chỉ đọc. Đích nhận khóa phải có khả năng được cập nhật phù hợp.

### 3.3. Mapper interface

```java
package com.example.customer;

import org.apache.ibatis.annotations.Param;

public interface CustomerMapper {
    int insert(@Param("customer") Customer customer);

    Customer findById(@Param("id") Long id);
}
```

Giá trị trả về của `insert` là số dòng bị tác động trong chế độ thực thi thông thường. Khóa sinh nằm trên đối tượng `customer`, không tự trở thành giá trị trả về của phương thức.

### 3.4. XML Mapper

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">

<mapper namespace="com.example.customer.CustomerMapper">
    <resultMap id="customerResult"
               type="com.example.customer.Customer">
        <id column="id" property="id"/>
        <result column="email" property="email"/>
        <result column="display_name" property="displayName"/>
    </resultMap>

    <insert id="insert"
            useGeneratedKeys="true"
            keyProperty="customer.id"
            keyColumn="id">
        INSERT INTO customer (email, display_name)
        VALUES (#{customer.email}, #{customer.displayName})
    </insert>

    <select id="findById" resultMap="customerResult">
        SELECT id, email, display_name
        FROM customer
        WHERE id = #{id}
    </select>
</mapper>
```

Ví dụ không khai báo `parameterType` cho statement có `@Param`. MyBatis xác định ngữ cảnh tham số khi gọi Mapper. Khi nhiều đối số được đặt tên, ngữ cảnh đó không đơn giản chỉ là một `Customer` ở gốc.

`resultMap` phục vụ truy vấn `findById`. Nó không tự quyết định nơi nhận khóa sau `insert`; đích nhận khóa vẫn cần được mô tả bằng `keyProperty`.

### 3.5. Gọi bằng `SqlSession`

```java
Customer customer = new Customer(
    "linh@example.com",
    "Nguyễn Linh"
);

try (SqlSession session = sqlSessionFactory.openSession(false)) {
    try {
        CustomerMapper mapper = session.getMapper(CustomerMapper.class);

        int affectedRows = mapper.insert(customer);
        if (affectedRows != 1) {
            throw new IllegalStateException("Số dòng thêm không hợp lệ");
        }
        if (customer.getId() == null) {
            throw new IllegalStateException("Không nhận được ID");
        }

        Customer loaded = mapper.findById(customer.getId());
        if (loaded == null
                || !customer.getEmail().equals(loaded.getEmail())) {
            throw new IllegalStateException("ID không thuộc đúng khách hàng");
        }

        session.commit();
    } catch (RuntimeException exception) {
        session.rollback();
        throw exception;
    }
}
```

Ví dụ giả định DataSource, `SqlSessionFactory` và Mapper đã được đăng ký. Với cách thực thi thông thường, khóa được gán trước khi lời gọi Mapper hoàn tất. Việc có ID và việc giao dịch đã commit vẫn là hai sự kiện khác nhau.

## 4. Một tham số có tên: nên viết đường dẫn đầy đủ

Với một tham số duy nhất, một số trường hợp MyBatis có thể suy ra đối tượng nhận khóa khi `keyProperty` không có tiền tố. Tuy nhiên, khi chủ động dùng `@Param`, đường dẫn đầy đủ giúp tránh sự phụ thuộc vào việc suy luận đó và chuẩn bị cho lúc phương thức có thêm đối số.

Cấu hình nên dùng:

```java
int insert(@Param("customer") Customer customer);
```

```xml
keyProperty="customer.id"
```

Tính nhất quán quan trọng hơn việc cố làm đường dẫn ngắn nhất. Một người đọc Mapper có thể nhìn vào `customer.id` và biết ngay đối tượng nào sẽ được thay đổi.

Nếu đổi tên annotation:

```java
int insert(@Param("entity") Customer customer);
```

hãy đổi các đường dẫn thành:

```xml
keyProperty="entity.id"
```

và:

```xml
VALUES (#{entity.email}, #{entity.displayName})
```

Tên biến Java vẫn là `customer` không làm tên `customer` tiếp tục tồn tại như hợp đồng đã khai báo bằng `@Param("entity")`.

## 5. Nhiều tham số: chỉ rõ đối tượng nào nhận khóa

Giả sử ngoài khách hàng, service còn truyền nguồn đăng ký:

```java
int insertWithSource(
    @Param("customer") Customer customer,
    @Param("source") String source
);
```

Ngữ cảnh tham số lúc này có hai nhánh:

```text
Tham số statement
├── customer
│   ├── id
│   ├── email
│   └── displayName
└── source
```

XML:

```xml
<insert id="insertWithSource"
        useGeneratedKeys="true"
        keyProperty="customer.id"
        keyColumn="id">
    INSERT INTO customer (email, display_name, source)
    VALUES (
        #{customer.email},
        #{customer.displayName},
        #{source}
    )
</insert>
```

Lời gọi:

```java
Customer customer = new Customer("an@example.com", "An");

int rows = mapper.insertWithSource(customer, "MOBILE");
Long generatedId = customer.getId();
```

Ở đây `keyProperty="id"` không thể hiện ID thuộc nhánh nào trong tập tham số. Cấu hình `customer.id` giải quyết trực tiếp sự mơ hồ đó.

Không dùng `keyProperty="source"` chỉ vì đây là một tham số có tên ở cấp gốc. `source` là dữ liệu đầu vào kiểu chuỗi, không phải nơi chứa khóa của khách hàng.

Khi nhiều đối tượng cùng có thuộc tính `id`, tiền tố càng quan trọng:

```java
int insertWithContext(
    @Param("customer") Customer customer,
    @Param("context") RegistrationContext context
);
```

Nếu SQL thêm dòng khách hàng, đích nhận khóa cần là `customer.id`. Không để cấu hình chỉ có `id` rồi trông chờ MyBatis hiểu đối tượng nào có vai trò chính trong nghiệp vụ.

## 6. Đường dẫn lồng nhau: `command.customer.id`

Tên `@Param` có thể trỏ đến một đối tượng bao ngoài, bên trong lại chứa đối tượng cần nhận khóa.

```java
public class CreateCustomerCommand {
    private final Customer customer;
    private final String source;

    public CreateCustomerCommand(Customer customer, String source) {
        this.customer = customer;
        this.source = source;
    }

    public Customer getCustomer() {
        return customer;
    }

    public String getSource() {
        return source;
    }
}
```

Mapper:

```java
int insertCommand(
    @Param("command") CreateCustomerCommand command
);
```

XML:

```xml
<insert id="insertCommand"
        useGeneratedKeys="true"
        keyProperty="command.customer.id"
        keyColumn="id">
    INSERT INTO customer (email, display_name, source)
    VALUES (
        #{command.customer.email},
        #{command.customer.displayName},
        #{command.source}
    )
</insert>
```

Từng phần của đường dẫn có ý nghĩa cụ thể:

| Thành phần | Cách MyBatis truy cập |
| --- | --- |
| `command` | Tên từ `@Param` |
| `customer` | Thuộc tính đọc được trên `CreateCustomerCommand` |
| `id` | Thuộc tính ghi được trên `Customer` |

Lời gọi:

```java
Customer customer = new Customer("binh@example.com", "Bình");
CreateCustomerCommand command = new CreateCustomerCommand(
    customer,
    "PARTNER"
);

mapper.insertCommand(command);

Long id = command.getCustomer().getId();
```

Đối tượng bao ngoài không cần thay thế tham chiếu `customer` để gán `customer.id`; bản thân đối tượng `Customer` vẫn cập nhật được. Tuy nhiên, hãy khởi tạo đầy đủ các đối tượng trên đường dẫn. Không thiết kế dựa trên giả định MyBatis sẽ tự tạo một cây đối tượng lồng nhau đang `null` chỉ để nhận khóa.

Đường dẫn nhận khóa càng sâu, việc hiểu tác dụng phụ càng khó. Nếu cấu trúc command quá phức tạp, có thể truyền trực tiếp đối tượng cần nhận khóa cùng những giá trị phụ bằng các tham số có tên rõ ràng.

## 7. `keyColumn` không đi theo đường dẫn `@Param`

Nếu bảng dùng cột `customer_id` còn POJO vẫn dùng `id`, cấu hình có thể là:

```xml
<insert id="insert"
        useGeneratedKeys="true"
        keyProperty="customer.id"
        keyColumn="customer_id">
    INSERT INTO customer_record (email, display_name)
    VALUES (#{customer.email}, #{customer.displayName})
</insert>
```

Đoạn này giả định bảng tương ứng là `customer_record` với cột khóa `customer_id`.

Phân biệt:

```text
customer.id   -> đường dẫn trên tham số Java
customer_id   -> tên cột cơ sở dữ liệu
```

Không viết `keyColumn="customer.id"` để diễn đạt nơi nhận khóa. Annotation `@Param("customer")` không đặt một tên bảng, schema hay alias SQL.

Bật `mapUnderscoreToCamelCase` cũng không thay thế tiền tố tham số. Đó là một cấu hình khác với việc xác định đối tượng nhận generated keys.

## 8. Cấu hình bằng annotation

Cùng một hợp đồng có thể được viết hoàn toàn trên interface:

```java
package com.example.customer;

import org.apache.ibatis.annotations.Insert;
import org.apache.ibatis.annotations.Options;
import org.apache.ibatis.annotations.Param;

public interface CustomerMapper {
    @Insert("""
        INSERT INTO customer (email, display_name, source)
        VALUES (
            #{customer.email},
            #{customer.displayName},
            #{source}
        )
        """)
    @Options(
        useGeneratedKeys = true,
        keyProperty = "customer.id",
        keyColumn = "id"
    )
    int insertWithSource(
        @Param("customer") Customer customer,
        @Param("source") String source
    );
}
```

Text block yêu cầu Java có hỗ trợ cú pháp này; nếu cần, thay bằng chuỗi SQL thông thường.

Cả `@Options.keyProperty` và thuộc tính XML `keyProperty` đều dùng đường dẫn thuộc tính. Chúng không tự đổi thành tên cột do SQL đặt trong annotation.

Không định nghĩa lại cùng statement bằng XML nếu phương thức đã có SQL annotation tương ứng.

## 9. Danh sách có tên: `customers.id`

Một câu `INSERT` nhiều dòng có thể nhận danh sách cùng một tham số phụ:

```java
import java.util.List;
import org.apache.ibatis.annotations.Param;

public interface CustomerMapper {
    int insertMany(
        @Param("customers") List<Customer> customers,
        @Param("source") String source
    );
}
```

XML:

```xml
<insert id="insertMany"
        useGeneratedKeys="true"
        keyProperty="customers.id"
        keyColumn="id">
    INSERT INTO customer (email, display_name, source)
    VALUES
    <foreach collection="customers" item="item" separator=",">
        (#{item.email}, #{item.displayName}, #{source})
    </foreach>
</insert>
```

Có hai tên dễ bị nhầm:

- `customers`: tên danh sách trong tham số statement, khai báo bằng `@Param`.
- `item`: biến lặp chỉ tồn tại trong phạm vi dựng phần SQL của `<foreach>`.

`keyProperty="customers.id"` chỉ đích nhận khóa trên các phần tử của danh sách. Không đổi nó thành `item.id` chỉ vì placeholder trong vòng lặp dùng `item.email`.

Lời gọi:

```java
List<Customer> customers = List.of(
    new Customer("ha@example.com", "Hà"),
    new Customer("minh@example.com", "Minh")
);

int rows = mapper.insertMany(customers, "IMPORT");

for (Customer customer : customers) {
    if (customer.getId() == null) {
        throw new IllegalStateException("Có khách hàng chưa nhận ID");
    }
}
```

Dù danh sách `List.of` không cho thay đổi cấu trúc, các đối tượng `Customer` bên trong vẫn có thể được gán ID.

Các điều kiện cần xác nhận:

1. Hệ quản trị chấp nhận cú pháp nhiều nhóm `VALUES` đang dùng.
2. JDBC driver trả đủ khóa cho các dòng thực sự được thêm.
3. Thứ tự khóa được trả phù hợp việc gán cho danh sách.
4. Phiên bản MyBatis và driver của dự án hỗ trợ đường thực thi cụ thể đó.

`@Param` giải quyết cách gọi tên và tìm đúng danh sách, không tự tạo khả năng trả nhiều khóa cho driver. Hãy kiểm thử bằng cách đọc lại từng ID và đối chiếu email của đúng phần tử.

Danh sách rỗng phải được xử lý trước khi gọi Mapper. Không suy ra khóa còn thiếu bằng phép cộng từ khóa đầu tiên.

## 10. Batch với tham số có tên

Với `ExecutorType.BATCH`, gọi phương thức Mapper có thể chỉ đưa lệnh vào batch. Việc gán khóa diễn ra khi batch thực sự được thực thi và JDBC trả generated keys.

```java
List<Customer> customers = new ArrayList<>();
customers.add(new Customer("lan@example.com", "Lan"));
customers.add(new Customer("nam@example.com", "Nam"));

try (SqlSession session = sqlSessionFactory.openSession(
        ExecutorType.BATCH, false)) {
    try {
        CustomerMapper mapper = session.getMapper(CustomerMapper.class);

        for (Customer customer : customers) {
            mapper.insertWithSource(customer, "BATCH_IMPORT");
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

Ví dụ cần `java.util.List`, `java.util.ArrayList`, `ExecutorType` và `SqlSession`, cùng cấu hình MyBatis đã đăng ký Mapper.

`keyProperty="customer.id"` vẫn có cùng ý nghĩa ở mỗi lần gọi. Điều thay đổi là thời điểm câu lệnh được thực thi.

Cần giữ các nguyên tắc:

- Không giả định ID đã có ngay sau mỗi lời gọi trong vòng lặp batch.
- Không dùng giá trị trả về tạm thời của lệnh ghi trong batch như số dòng thực tế của từng lệnh.
- Dùng một đối tượng `Customer` riêng cho mỗi dòng cần nhận khóa.
- Đọc ID sau `flushStatements()` hoặc sau thời điểm thực thi phù hợp.
- `flushStatements()` không phải `commit`; lỗi về sau vẫn có thể làm giao dịch rollback.

Không tái sử dụng cùng một `Customer`, thay email rồi gọi lặp lại để mong nhận một tập ID độc lập. Các đối tượng tham số cần được giữ đúng mối quan hệ với các lệnh đang chờ xử lý.

## 11. Những thiết kế không nhận khóa theo cách mong muốn

### 11.1. Truyền một biến `Long` rồi chờ biến ấy đổi giá trị

Ví dụ thiết kế dễ gây nhầm:

```java
Long generatedId = null;
mapper.insertRaw("a@example.com", generatedId);
```

với ý định rằng sau lời gọi, biến cục bộ `generatedId` tự chứa khóa.

Java truyền tham số theo giá trị và `Long` là kiểu bất biến. Không nên thiết kế Mapper theo hướng cập nhật biến cục bộ của phía gọi thông qua một tham số scalar như vậy. Việc một ngữ cảnh tham số nội bộ có thể được thay đổi không làm biến ở ngoài phương thức tự nhận giá trị mới.

Dùng một đối tượng mang thuộc tính ghi được:

```java
Customer customer = new Customer("a@example.com", "A");
mapper.insert(customer);
Long generatedId = customer.getId();
```

### 11.2. Đổi kiểu trả về thành `Long` để mong nhận ID

```java
Long insert(@Param("customer") Customer customer);
```

Chỉ đổi kiểu trả về sang một kiểu số được hỗ trợ không biến số dòng bị tác động thành khóa sinh. Với statement ghi thông thường, hãy phân biệt:

```java
int rows = mapper.insert(customer);
Long id = customer.getId();
```

Nếu API service muốn trả khóa, service đọc nó từ đối tượng sau khi Mapper chạy:

```java
public Long create(Customer customer) {
    customerMapper.insert(customer);
    if (customer.getId() == null) {
        throw new IllegalStateException("Không nhận được khóa");
    }
    return customer.getId();
}
```

Ranh giới giao dịch cần được quản lý phù hợp ngoài hoặc trên phương thức service này.

### 11.3. Dùng alias vị trí thay cho tên hợp đồng

Một cấu hình như `keyProperty="param1.id"` có thể bộc lộ sự phụ thuộc vào thứ tự đối số. Khi phương thức được sửa, người bảo trì có thể không nhận ra rằng một alias vị trí đang được dùng ở nơi nhận khóa.

Nếu đã đặt `@Param("customer")`, hãy dùng `customer.id`. Đổi tên hoặc đổi chữ ký Mapper vẫn cần cập nhật các đường dẫn liên quan, nhưng hợp đồng có tên dễ đọc và dễ đối chiếu hơn.

### 11.4. Sửa tên biến Java nhưng tưởng đã sửa tên `@Param`

```java
int insert(@Param("customer") Customer entity);
```

Tên dùng trong XML vẫn là `customer`. Tên biến `entity` của mã Java không thay thế giá trị annotation. Khi tìm lỗi, hãy đọc chính giá trị trong `@Param`.

## 12. Giao dịch và Spring Boot

Khi MyBatis được tích hợp với Spring Boot, việc nhận khóa vẫn do Mapper và JDBC thực hiện. Spring quản lý giao dịch không tự sửa `keyProperty` thiếu tiền tố.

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
            throw new IllegalStateException("Thiếu ID sau INSERT");
        }
        return customer.getId();
    }
}
```

Ví dụ giả định Mapper đã được đăng ký và cùng tham gia DataSource, transaction manager của Spring; phương thức service được gọi qua cơ chế giao dịch của Spring.

Ở chế độ thực thi thông thường, service có thể đọc ID sau lời gọi Mapper. Nhưng nếu giao dịch rollback, MyBatis không tự đặt ID trên đối tượng Java trở lại `null`.

```text
Cơ sở dữ liệu sinh ID
        -> MyBatis gán customer.id
        -> nghiệp vụ tiếp theo bị lỗi
        -> giao dịch rollback
        -> customer.id trong bộ nhớ vẫn có thể còn giá trị
```

Đừng dùng điều kiện `customer.getId() != null` để kết luận dữ liệu đã được commit. Nếu có giao dịch ngoài bao quanh, thời điểm xác nhận cuối cùng có thể nằm ở khi giao dịch ngoài kết thúc.

## 13. Chẩn đoán theo đường đi của khóa

Khi khóa không được gán, đi theo từng tầng giúp tránh sửa sai chỗ:

```text
SQL đã thực thi chưa?
       |
       v
Driver có trả đúng khóa không?
       |
       v
Tên @Param có đúng không?
       |
       v
keyProperty có trỏ đúng đối tượng và thuộc tính không?
       |
       v
Thuộc tính có nhận được kiểu giá trị đó không?
```

| Hiện tượng | Cần kiểm tra |
| --- | --- |
| Báo không tìm thấy tham số `customer` | Giá trị thật của `@Param`, tên trong placeholder và tên trong `keyProperty` |
| Nhiều tham số nhưng không xác định được đối tượng nhận khóa | Dùng đường dẫn đầy đủ như `customer.id` |
| Tìm thấy đối tượng nhưng không có thuộc tính nhận khóa | Tên `id`, getter/setter và kiểu của POJO |
| SQL thêm được dòng nhưng ID vẫn `null` | `useGeneratedKeys`, `keyColumn`, driver, batch và thời điểm flush |
| Trả `1` nhưng ID kỳ vọng là một số khác | Phân biệt số dòng bị tác động với thuộc tính khóa sinh |
| ID gán vào nhầm đối tượng | Đối chiếu tiền tố trong `keyProperty` với `@Param` |
| Danh sách chỉ nhận được một phần khóa | Đường dẫn danh sách và khả năng trả nhiều khóa của driver |
| Có ID nhưng đọc lại không thấy dòng | Giao dịch, rollback và nguồn đọc; không chỉ xem đường dẫn tham số |

`resultMap` và cache không quyết định tên tham số đầu vào cho generated keys. Nếu kiểu ID là một kiểu Java đặc biệt, `TypeHandler` có thể liên quan tới chuyển đổi giá trị, nhưng không thay thế việc xác định đúng đường dẫn `customer.id`.

Nếu nghi ngờ driver, kiểm tra trên đúng hệ quản trị và driver của môi trường triển khai. Nếu nghi ngờ đường dẫn, trước hết dùng một POJO đơn giản có `Long id`, một tham số được đặt tên và một `INSERT` đơn để làm rõ điểm sai.

## 14. Kiểm thử hợp đồng tên tham số

Mock Mapper không chứng minh rằng MyBatis tìm được `customer.id`. Chức năng này cần kiểm thử tích hợp có XML hoặc annotation thật, cơ sở dữ liệu và driver thật cho môi trường cần bảo đảm.

Phần xác nhận tối thiểu với JUnit có thể là:

```java
Customer customer = new Customer(
    "param-key-test@example.com",
    "Kiểm thử Param"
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

Đoạn minh họa cần fixture cơ sở dữ liệu, phiên làm việc và vòng đời giao dịch của bộ kiểm thử.

Nếu dự án có các chữ ký tương ứng, nên thêm ca:

- Một POJO có `@Param("customer")`.
- POJO cùng một scalar như `source`, xác nhận ID chỉ được gán vào khách hàng.
- Command lồng một `Customer`, xác nhận `command.customer.id` được cập nhật.
- Danh sách có tên, đối chiếu từng ID với email của từng phần tử.
- Batch, xác nhận ID sau khi các statement đã được flush.

Không khẳng định ID phải bằng `1` hoặc liên tiếp với ID trước. Cần chứng minh khóa đúng dòng, không cần chứng minh cơ chế sinh khóa không có khoảng trống.

Khi đổi tên `@Param`, hãy chạy lại các kiểm thử nhận khóa chứ không chỉ kiểm thử phần SQL đọc đầu vào. Một placeholder đã được sửa đúng không đồng nghĩa `keyProperty` cũng đã được cập nhật.

## 15. Bài thực hành

Dùng schema `customer` trong ví dụ nền và hoàn thành lần lượt:

1. Tạo Mapper nhận `@Param("customer") Customer customer` và cấu hình `customer.id`.
2. Chèn một khách hàng, ghi nhận riêng số dòng và ID.
3. Thêm tham số `@Param("source") String source`, giữ đích nhận khóa trên khách hàng.
4. Đổi tên annotation từ `customer` thành `entity`, cập nhật cả SQL và `keyProperty`.
5. Thêm một phương thức nhận command lồng nhau, nhận khóa vào `command.customer.id`.
6. Nếu hệ quản trị và driver hỗ trợ, chèn một danh sách rồi xác nhận từng ID trỏ đúng email.
7. Thử batch và quan sát khóa sau `flushStatements()`.

Bạn hoàn thành bài khi có thể giải thích đường dẫn nhận khóa bắt đầu từ đâu, từng đoạn trong đường dẫn đại diện cho đối tượng nào, và vì sao biến lặp `<foreach>` không tự trở thành tên gốc để nhận khóa.

## 16. Các điểm cần ghi nhớ

- `@Param` đặt tên cho đối số trong ngữ cảnh tham số của MyBatis.
- Với `@Param("customer")`, dùng đường dẫn rõ ràng như `keyProperty="customer.id"`.
- Nhiều tham số cần xác định cụ thể đối tượng nào nhận khóa.
- Tên cột trong `keyColumn` độc lập với tên tham số và thuộc tính Java.
- Với danh sách có tên, đường dẫn nhận khóa dùng tên danh sách như `customers.id`; biến `item` của `<foreach>` phục vụ dựng SQL.
- Khóa được gán vào đối tượng, còn Mapper ghi dữ liệu trả số dòng theo chế độ thực thi tương ứng.
- Batch làm thay đổi thời điểm có khóa; rollback có thể để ID còn trên đối tượng dù dữ liệu không được commit.