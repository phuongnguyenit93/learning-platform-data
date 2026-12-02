# Vai trò `keyColumn` khi driver và hệ quản trị yêu cầu

Khi MyBatis nhận khóa do cơ sở dữ liệu sinh, có hai câu hỏi khác nhau: **cần lấy cột nào từ JDBC** và **cần gán giá trị ấy vào thuộc tính Java nào**. `keyColumn` giải quyết câu hỏi thứ nhất; `keyProperty` giải quyết câu hỏi thứ hai.

Bài này thuộc chương **Khóa sinh** của module **MYBATIS**. Trong cách phát triển chủ động viết SQL của MyBatis, việc nhận khóa cũng cần được khai báo chính xác như ánh xạ tham số và `resultMap`. Chúng ta sẽ tập trung vào vai trò của `keyColumn`, những khác biệt giữa JDBC driver và hệ quản trị, cách cấu hình Mapper, cùng cách kiểm tra hành vi trên cơ sở dữ liệu thực tế.

## 1. Vì sao đã có `keyProperty` mà vẫn cần `keyColumn`?

Giả sử ứng dụng có đối tượng:

```java
public class Customer {
    private Long id;
    private String email;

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
}
```

Mapper có cấu hình:

```xml
<insert id="insert"
        useGeneratedKeys="true"
        keyProperty="id">
    INSERT INTO customer (email)
    VALUES (#{email})
</insert>
```

`keyProperty="id"` nói rằng MyBatis cần ghi khóa vào `customer.id`. Tuy nhiên, cấu hình ấy không tự bảo đảm rằng cột đầu tiên driver trả qua generated keys chính là cột `id` trong bảng.

Nếu driver trả một cột duy nhất chứa đúng khóa, cấu hình trên có thể hoạt động tốt. Nếu driver trả nhiều cột hoặc cần được chỉ rõ tên cột muốn lấy, chỉ có `keyProperty` có thể chưa đủ.

Cấu hình rõ cả nguồn và đích:

```xml
<insert id="insert"
        useGeneratedKeys="true"
        keyProperty="id"
        keyColumn="id">
    INSERT INTO customer (email)
    VALUES (#{email})
</insert>
```

Không nên diễn giải câu này thành “MyBatis dùng `resultMap` tìm cột có tên `id`”. Với cơ chế generated keys, `keyColumn` tham gia yêu cầu lấy cột khóa tại tầng JDBC; việc gán các giá trị được trả còn phụ thuộc thứ tự cột trong kết quả generated keys.

## 2. Ba khái niệm phải tách rõ

| Cấu hình | Thuộc về phía nào? | Vai trò |
| --- | --- | --- |
| `useGeneratedKeys="true"` | Cơ chế thực thi MyBatis/JDBC | Yêu cầu lấy giá trị sinh sau lệnh ghi qua generated keys |
| `keyColumn="customer_id"` | Cơ sở dữ liệu và JDBC | Xác định tên cột muốn driver trả về |
| `keyProperty="id"` | Đối tượng Java | Xác định thuộc tính nhận giá trị |

Một cách nhớ bằng luồng dữ liệu:

```text
Cột customer_id trong cơ sở dữ liệu
                  |
                  | keyColumn="customer_id"
                  v
ResultSet do JDBC getGeneratedKeys() trả về
                  |
                  | gán giá trị vào keyProperty="id"
                  v
Thuộc tính Customer.id trong Java
```

Tên cột và tên thuộc tính không cần giống nhau. Ví dụ:

```text
customer_id  ->  id
order_id     ->  orderId
payment_no   ->  paymentNumber
```

Nếu chúng khác nhau, hãy giữ nguyên sự khác biệt trong cấu hình. Đừng đổi tên cột thành tên Java chỉ vì dự án bật chuyển đổi underscore sang camel case.

## 3. `keyColumn` tác động tới JDBC như thế nào?

Với statement dùng `PreparedStatement`, có thể hình dung hai cách chuẩn bị câu lệnh sau. Đây là mã JDBC giải thích cơ chế, không phải mã cần thêm thủ công vào Mapper.

Khi không chỉ rõ cột:

```java
PreparedStatement statement = connection.prepareStatement(
    sql,
    Statement.RETURN_GENERATED_KEYS
);
```

Khi có danh sách cột cần lấy:

```java
PreparedStatement statement = connection.prepareStatement(
    sql,
    new String[] { "customer_id" }
);
```

Sau khi thực thi, khóa được đọc qua:

```java
ResultSet keys = statement.getGeneratedKeys();
```

Với `useGeneratedKeys`, MyBatis tổ chức các bước này và gán giá trị về tham số Mapper. Khi có `keyColumn`, tên cột được dùng để yêu cầu generated keys phù hợp thay vì chỉ sử dụng yêu cầu chung `RETURN_GENERATED_KEYS`.

Điều này dẫn tới ba hệ quả:

1. Driver phải hỗ trợ cơ chế yêu cầu và trả khóa tương ứng.
2. Tên trong `keyColumn` phải phù hợp cách driver nhận diện cột của hệ quản trị đó.
3. Chỉ thêm `keyColumn` không thể sửa mọi hạn chế của driver, cú pháp SQL hoặc trigger.

Cách xử lý còn phụ thuộc loại statement được chọn. Các ví dụ trong bài dùng `PreparedStatement`, là loại mặc định thông thường của MyBatis. Không suy rộng nguyên xi đoạn JDBC trên cho mọi loại statement hay thủ tục lưu trữ.

## 4. Trường hợp điển hình: cột khóa không đứng đầu bảng

Xét bảng có cột `email` được khai báo trước cột identity:

```sql
CREATE TABLE customer (
    email VARCHAR(255) NOT NULL UNIQUE,
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    display_name VARCHAR(100) NOT NULL
);
```

Đây là ví dụ dùng cú pháp identity chuẩn được một số hệ quản trị hỗ trợ. Khi thực hành, hãy dùng cú pháp schema tương thích với cơ sở dữ liệu của dự án.

Câu SQL thêm khách hàng:

```sql
INSERT INTO customer (email, display_name)
VALUES (?, ?);
```

Có tổ hợp hệ quản trị và driver chỉ trả cột khóa. Có tổ hợp có thể trả nhiều cột của dòng mới chèn khi được yêu cầu generated keys theo cách chung. Với PostgreSQL, việc khai báo cột khóa đặc biệt đáng chú ý khi khóa không phải cột đầu tiên của bảng.

Nếu kết quả generated keys có dạng:

| Vị trí | Tên cột | Giá trị minh họa |
| --- | --- | --- |
| 1 | `email` | `linh@example.com` |
| 2 | `id` | `42` |
| 3 | `display_name` | `Nguyễn Linh` |

thì chỉ khai báo `keyProperty="id"` không có nghĩa MyBatis sẽ tự tìm cột thứ hai theo tên thuộc tính. Việc gán theo vị trí có thể làm nó đọc cột đầu tiên để gán vào `Long id`, dẫn tới lỗi chuyển kiểu.

Nguy hiểm hơn, nếu cột đầu tiên cũng là một kiểu số phù hợp, việc gán có thể không ném lỗi nhưng mang một giá trị sai về mặt nghiệp vụ.

Cách cấu hình mong muốn:

```xml
<insert id="insert"
        useGeneratedKeys="true"
        keyProperty="id"
        keyColumn="id">
    INSERT INTO customer (email, display_name)
    VALUES (#{email}, #{displayName})
</insert>
```

`keyColumn="id"` yêu cầu driver trả cột `id` cho thao tác nhận khóa. Không cần đổi thứ tự các cột trong bảng chỉ để phù hợp một giả định ngầm của ứng dụng.

## 5. Ví dụ hoàn chỉnh khi tên cột khác tên thuộc tính

### 5.1. Schema và đối tượng Java

Bảng minh họa:

```sql
CREATE TABLE customer_record (
    email VARCHAR(255) NOT NULL UNIQUE,
    customer_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    display_name VARCHAR(100) NOT NULL
);
```

Đối tượng Java dùng `id`, không dùng `customer_id`:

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

### 5.2. Mapper interface

```java
package com.example.customer;

public interface CustomerMapper {
    int insert(Customer customer);
    Customer findById(Long id);
}
```

### 5.3. XML Mapper

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">

<mapper namespace="com.example.customer.CustomerMapper">
    <resultMap id="customerResult"
               type="com.example.customer.Customer">
        <id column="customer_id" property="id"/>
        <result column="email" property="email"/>
        <result column="display_name" property="displayName"/>
    </resultMap>

    <insert id="insert"
            parameterType="com.example.customer.Customer"
            useGeneratedKeys="true"
            keyProperty="id"
            keyColumn="customer_id">
        INSERT INTO customer_record (email, display_name)
        VALUES (#{email}, #{displayName})
    </insert>

    <select id="findById"
            resultMap="customerResult">
        SELECT customer_id, email, display_name
        FROM customer_record
        WHERE customer_id = #{id}
    </select>
</mapper>
```

Có hai ánh xạ cùng nhắc tới `customer_id` nhưng thực hiện hai công việc khác nhau:

- `<id column="customer_id" property="id"/>` dùng khi đọc hàng của truy vấn `findById`.
- `keyColumn="customer_id"` và `keyProperty="id"` dùng khi nhận khóa sau `insert`.

`resultMap` của truy vấn không tự cấu hình phần nhận khóa cho statement ghi.

### 5.4. Gọi và đối chiếu dữ liệu

```java
Customer customer = new Customer(
    "linh@example.com",
    "Nguyễn Linh"
);

try (SqlSession session = sqlSessionFactory.openSession(false)) {
    try {
        CustomerMapper mapper = session.getMapper(CustomerMapper.class);

        int rows = mapper.insert(customer);
        if (rows != 1 || customer.getId() == null) {
            throw new IllegalStateException("Không nhận được khóa hợp lệ");
        }

        Customer loaded = mapper.findById(customer.getId());
        if (loaded == null
                || !customer.getEmail().equals(loaded.getEmail())) {
            throw new IllegalStateException("Khóa không trỏ tới đúng khách hàng");
        }

        session.commit();
    } catch (RuntimeException exception) {
        session.rollback();
        throw exception;
    }
}
```

Ví dụ giả định `SqlSessionFactory`, DataSource và Mapper đã được đăng ký. Việc truy vấn lại bằng ID giúp kiểm tra cả “có khóa” lẫn “khóa thuộc đúng dòng vừa chèn”. Chỉ kiểm tra `id != null` chưa đủ để phát hiện trường hợp một cột số khác bị gán nhầm.

## 6. `@Param` làm đổi `keyProperty`, không làm đổi tên cột

Giả sử Mapper đặt tên tham số:

```java
import org.apache.ibatis.annotations.Param;

public interface CustomerMapper {
    int insertNamed(@Param("customer") Customer customer);
}
```

Cấu hình tương ứng:

```xml
<insert id="insertNamed"
        useGeneratedKeys="true"
        keyProperty="customer.id"
        keyColumn="customer_id">
    INSERT INTO customer_record (email, display_name)
    VALUES (#{customer.email}, #{customer.displayName})
</insert>
```

Ở đây:

```text
customer.id       đường dẫn bên Java
customer_id       tên cột bên cơ sở dữ liệu
```

Không viết:

```xml
keyColumn="customer.customer_id"
```

với ý định mô tả đường dẫn trong đối tượng Java. `customer` trong `@Param` không phải tên schema hoặc bảng tại tầng JDBC.

Tương tự, không viết `keyProperty="customer_id"` nếu POJO chỉ có thuộc tính `id`. Cách chuyển underscore sang camel case của truy vấn không tự sửa đích nhận khóa này.

## 7. Annotation `@Options` có cùng ý nghĩa

Nếu sử dụng annotation thay XML:

```java
package com.example.customer;

import org.apache.ibatis.annotations.Insert;
import org.apache.ibatis.annotations.Options;
import org.apache.ibatis.annotations.Param;

public interface CustomerMapper {
    @Insert("""
        INSERT INTO customer_record (email, display_name)
        VALUES (#{customer.email}, #{customer.displayName})
        """)
    @Options(
        useGeneratedKeys = true,
        keyProperty = "customer.id",
        keyColumn = "customer_id"
    )
    int insertNamed(@Param("customer") Customer customer);
}
```

Text block trong ví dụ yêu cầu Java có hỗ trợ cú pháp này; có thể thay bằng chuỗi thông thường khi cần.

Tên cột vẫn là `customer_id`, bất kể SQL được đặt trong XML hay annotation. Không đăng ký cùng một statement hai lần bằng cả hai hình thức.

## 8. Driver và hệ quản trị có thể khác nhau ở đâu?

`keyColumn` là lời yêu cầu thông qua JDBC. Cơ sở dữ liệu và driver quyết định mức hỗ trợ thực tế.

| Điểm khác biệt | Ảnh hưởng có thể gặp |
| --- | --- |
| Mặc định trả một cột hay nhiều cột | Cấu hình chỉ có `keyProperty` có thể hoạt động ở một môi trường và sai ở môi trường khác |
| Hỗ trợ yêu cầu generated keys theo tên cột | Driver có thể chấp nhận, hạn chế hoặc từ chối dạng chuẩn bị statement với danh sách tên cột |
| Cách xử lý tên không đặt trong dấu nháy | Tên cột có thể được chuẩn hóa chữ hoa hoặc chữ thường |
| Cột identity, sequence, default hoặc trigger | Không phải mọi giá trị được sinh đều được trả theo cùng cách |
| Chèn nhiều dòng và batch | Số lượng, thứ tự khóa và khả năng trả đủ khóa có thể khác |
| Upsert hoặc lệnh bỏ qua xung đột | Có thể không có dòng mới, hoặc kết quả khóa khác với `INSERT` đơn giản |

Vì thế, câu hỏi đúng không chỉ là “hệ quản trị có hỗ trợ khóa tự tăng không?”, mà còn là:

> Với đúng SQL, schema, phiên bản driver và kiểu thực thi của ứng dụng, JDBC trả những cột nào và MyBatis gán chúng vào đâu?

Có thể ghi nhận thông tin môi trường từ JDBC metadata trong công cụ chẩn đoán:

```java
DatabaseMetaData metadata = connection.getMetaData();

System.out.println(metadata.getDatabaseProductName());
System.out.println(metadata.getDatabaseProductVersion());
System.out.println(metadata.getDriverName());
System.out.println(metadata.getDriverVersion());
System.out.println(metadata.supportsGetGeneratedKeys());
```

`supportsGetGeneratedKeys()` giúp biết driver khai báo hỗ trợ tổng quát hay không. Giá trị `true` không tự chứng minh mọi cú pháp SQL, danh sách cột hoặc chế độ batch đều được hỗ trợ đúng theo mong đợi. Vẫn cần kiểm tra ca sử dụng cụ thể.

### Tên cột, chữ hoa và dấu nháy

Nếu schema dùng tên cột bình thường như `customer_id`, hãy bắt đầu bằng tên cột thật đó. Nếu schema dùng định danh có dấu nháy và phân biệt chữ hoa/thường, hãy giữ đúng tên và kiểm tra quy tắc driver.

Không coi `keyColumn` là một mảnh SQL tự do. Giá trị như `customer_id AS id`, `MAX(customer_id)` hoặc đường dẫn Java không phải cách khai báo tên cột nhận khóa thông thường.

Cũng không mặc định thêm tên bảng hay schema vào `keyColumn`. Phần này được gửi tới API JDBC nhận tên cột; cách dùng tên có định danh đầy đủ phải dựa trên hỗ trợ thực tế của driver.

## 9. Nhận nhiều cột sinh: cần giữ đúng cặp và thứ tự

MyBatis cho phép khai báo nhiều thuộc tính và nhiều cột bằng danh sách phân cách dấu phẩy:

```xml
<insert id="insertWithGeneratedValues"
        useGeneratedKeys="true"
        keyProperty="id,externalCode"
        keyColumn="customer_id,external_code">
    INSERT INTO customer_record (email, display_name)
    VALUES (#{email}, #{displayName})
</insert>
```

Đây là ví dụ cấu hình, giả định:

- Schema có `customer_id` và `external_code` được sinh theo cơ chế phù hợp.
- POJO có hai thuộc tính ghi được là `id` và `externalCode`.
- Driver hỗ trợ trả cả hai cột theo yêu cầu.
- Kết quả driver trả có thứ tự cột tương ứng với các thuộc tính cần gán.

Cặp mong đợi:

| Vị trí | Cột được yêu cầu | Thuộc tính nhận |
| --- | --- | --- |
| 1 | `customer_id` | `id` |
| 2 | `external_code` | `externalCode` |

Với bộ nhận khóa JDBC thông thường, MyBatis đọc các cột của generated keys theo vị trí để gán vào các `keyProperty`. Không nên giả định nó sẽ dùng tên từng thuộc tính để tự sắp xếp lại một tập cột bị đảo thứ tự.

Nếu đảo `keyProperty` nhưng giữ `keyColumn`, bạn có thể nhận lỗi chuyển kiểu hoặc dữ liệu sai. Nếu cấu hình hai thuộc tính nhưng driver chỉ trả một cột, việc gán cũng không thể thực hiện đúng theo mong muốn.

Chỉ khai báo những giá trị mà ứng dụng thực sự cần và driver đã được kiểm chứng hỗ trợ. Khi cần một đối tượng chứa nhiều giá trị mặc định hoặc dữ liệu do trigger cập nhật, truy vấn lại theo khóa hoặc dùng một cơ chế trả kết quả phù hợp với hệ quản trị có thể rõ ràng hơn.

## 10. Nhiều dòng, batch và giới hạn của `keyColumn`

### 10.1. Một câu `INSERT` nhiều dòng

```java
int insertMany(@Param("customers") List<Customer> customers);
```

```xml
<insert id="insertMany"
        useGeneratedKeys="true"
        keyProperty="customers.id"
        keyColumn="customer_id">
    INSERT INTO customer_record (email, display_name)
    VALUES
    <foreach collection="customers" item="item" separator=",">
        (#{item.email}, #{item.displayName})
    </foreach>
</insert>
```

`keyColumn` vẫn chỉ tên cột cần nhận. Nó không bảo đảm driver sẽ trả đủ một khóa cho mỗi phần tử trong danh sách, cũng không tự sửa thứ tự các hàng khóa.

Cần kiểm tra:

- Có khóa cho mọi dòng được thêm hay không.
- Khóa thứ nhất gắn với khách hàng thứ nhất và tương tự cho các dòng sau hay không.
- Cấu hình driver có thay đổi hành vi khi tối ưu các câu ghi nhiều dòng hay không.

Danh sách rỗng cần được xử lý trước khi gọi statement để tránh SQL không có nhóm `VALUES`.

### 10.2. `ExecutorType.BATCH`

Khi dùng batch, các lời gọi Mapper có thể mới xếp statement vào hàng đợi. Chỉ sau khi batch thực thi, chẳng hạn tại `flushStatements()`, MyBatis mới có các kết quả do JDBC trả để xử lý khóa.

```java
for (Customer customer : customers) {
    mapper.insert(customer);
}

session.flushStatements();

for (Customer customer : customers) {
    if (customer.getId() == null) {
        throw new IllegalStateException("Chưa nhận đủ khóa sau batch");
    }
}
```

Đoạn trên minh họa phần lõi của một phiên batch; vòng đời phiên, rollback và commit phải được quản lý đầy đủ bên ngoài.

Thêm `keyColumn` không làm ID xuất hiện ngay sau mỗi lời gọi nếu statement chưa chạy. Nó cũng không biến giá trị trả về của phương thức Mapper trong batch thành số dòng thực tế tại thời điểm xếp hàng.

Không suy ra các khóa còn lại bằng cách lấy khóa đầu tiên cộng thêm chỉ số. Đó là giả định không được bảo đảm bởi việc khai báo `keyColumn`.

## 11. Cách chẩn đoán khi nhận khóa sai hoặc không nhận được khóa

### 11.1. Trước hết xác định lỗi ở nguồn hay ở đích

Nguồn là kết quả generated keys của JDBC. Đích là đối tượng và thuộc tính mà MyBatis phải cập nhật.

```text
Không có khóa hoặc sai cột từ JDBC
    -> kiểm tra SQL, schema, driver, keyColumn

Có đúng khóa nhưng không gán đúng đối tượng Java
    -> kiểm tra keyProperty, @Param, kiểu thuộc tính, khả năng ghi

Khóa chỉ xuất hiện muộn
    -> kiểm tra batch và thời điểm flush
```

Ví dụ, lỗi chuyển chuỗi email thành `Long` sau `INSERT` có thể gợi ý rằng cột đầu tiên của generated keys không phải cột khóa mong muốn. Trong khi đó, lỗi không tìm thấy setter `customerId` thường dẫn tới việc kiểm tra tên thuộc tính Java trước.

### 11.2. Kiểm tra trực tiếp bằng JDBC khi cần cô lập vấn đề

Nếu chưa rõ driver trả gì, có thể tạo một kiểm thử tích hợp nhỏ, dùng đúng DataSource và câu SQL của ứng dụng:

```java
String sql = """
    INSERT INTO customer_record (email, display_name)
    VALUES (?, ?)
    """;

try (Connection connection = dataSource.getConnection()) {
    connection.setAutoCommit(false);

    try {
        try (PreparedStatement statement = connection.prepareStatement(
                sql, new String[] { "customer_id" })) {
            statement.setString(1, "jdbc-check@example.com");
            statement.setString(2, "Kiểm tra JDBC");
            statement.executeUpdate();

            try (ResultSet keys = statement.getGeneratedKeys()) {
                ResultSetMetaData resultMetadata = keys.getMetaData();
                int columnCount = resultMetadata.getColumnCount();

                for (int index = 1; index <= columnCount; index++) {
                    System.out.println(
                        index + ": " + resultMetadata.getColumnLabel(index)
                    );
                }

                if (!keys.next()) {
                    throw new IllegalStateException("Driver không trả khóa");
                }

                long generatedId = keys.getLong(1);
                if (keys.wasNull()) {
                    throw new IllegalStateException("Khóa JDBC là NULL");
                }

                System.out.println("Khóa JDBC: " + generatedId);
            }
        }
    } finally {
        connection.rollback();
    }
}
```

Ví dụ cần các lớp trong `java.sql` và một DataSource đã được cấu hình. Nó dùng rollback để giữ đây là phép thử hành vi, nhưng cơ chế sinh khóa của cơ sở dữ liệu vẫn có thể đã tiêu thụ một giá trị ID.

Có thể so sánh phép thử dùng danh sách tên cột với phép thử dùng `Statement.RETURN_GENERATED_KEYS`, bằng hai lần chạy độc lập và dữ liệu đầu vào phù hợp. Kết quả so sánh cho biết `keyColumn` có thay đổi tập cột được trả ở môi trường đó hay không.

Không đưa kiểm tra JDBC thủ công này vào luồng nghiệp vụ song song với Mapper. Mục đích của nó là cô lập hành vi driver trong quá trình chẩn đoán.

### 11.3. Bảng lỗi thường gặp

| Hiện tượng | Cần kiểm tra |
| --- | --- |
| Chèn thành công nhưng ID là `null` | `useGeneratedKeys`, `keyProperty`, hỗ trợ driver, thời điểm flush |
| Gán vào ID gây lỗi chuyển kiểu từ một cột khác | Tập cột generated keys, `keyColumn`, thứ tự cột |
| Driver báo tên cột không hợp lệ | Tên cột thực, quy tắc định danh, hỗ trợ overload theo tên cột |
| Một tham số có tên nhưng báo không xác định được nơi gán khóa | Tiền tố trong `keyProperty`, chẳng hạn `customer.id` |
| Khóa có giá trị nhưng trỏ tới sai dòng | Thứ tự cột/hàng trả về, kiểu tham số, cấu hình nhiều cột hoặc batch |
| Chỉ lỗi sau khi đổi driver hoặc hệ quản trị | Hành vi generated keys đã thay đổi; cần chạy lại kiểm thử tích hợp |
| ID đã có nhưng truy vấn sau đó không thấy dòng | Giao dịch, rollback, nguồn đọc dữ liệu; không mặc định là lỗi `keyColumn` |

## 12. Giao dịch và Spring Boot không thay đổi tên cột khóa

Trong ứng dụng Spring Boot tích hợp MyBatis, cùng một cấu hình `keyColumn` vẫn được khai báo ở statement XML hoặc `@Options`. Việc Spring quản lý DataSource và giao dịch không tự suy ra tên cột khóa từ entity.

Lớp service có thể đọc ID sau khi gọi Mapper trong chế độ thông thường:

```java
@Transactional
public Long createCustomer(String email, String displayName) {
    Customer customer = new Customer(email, displayName);
    customerMapper.insert(customer);

    if (customer.getId() == null) {
        throw new IllegalStateException("Không có ID sau INSERT");
    }
    return customer.getId();
}
```

Ví dụ giả định service được Spring quản lý, phương thức được gọi qua cơ chế giao dịch của Spring và Mapper dùng đúng DataSource tham gia giao dịch.

Cần giữ hai ý riêng biệt:

- `keyColumn` chọn cột để nhận giá trị sinh.
- Giao dịch quyết định thay đổi dữ liệu có được commit hay bị rollback.

Rollback không tự xóa ID đã được gán trên đối tượng Java. Vì vậy, `id != null` không phải bằng chứng dữ liệu đã được commit.

Ngoài ra, cache truy vấn không tham gia chọn cột khóa cho `getGeneratedKeys()`. Thay đổi cấu hình cache không phải cách sửa một `keyColumn` sai. Nếu ứng dụng dùng kiểu khóa Java đặc biệt, `TypeHandler` có thể cần để chuyển giá trị, nhưng vẫn phải nhận đúng cột từ JDBC trước.

## 13. Khi `keyColumn` chưa phải giải pháp phù hợp

Có những nhu cầu vượt khỏi mục đích chọn cột generated keys:

| Nhu cầu | Hướng xem xét |
| --- | --- |
| Lấy sequence trước khi ghi và dùng khóa ấy trong `INSERT` | Một chiến lược lấy khóa trước, chẳng hạn `selectKey` phù hợp hệ quản trị |
| Nhận cả bản ghi với nhiều giá trị do trigger/default tạo | Truy vấn lại theo khóa hoặc ánh xạ kết quả của cú pháp trả dữ liệu phù hợp |
| Driver không hỗ trợ generated keys cho câu SQL đang dùng | Cách lấy khóa khác được hệ quản trị và phiên bản MyBatis hỗ trợ |
| ID do ứng dụng tạo trước | Truyền ID trong SQL; không yêu cầu cơ sở dữ liệu sinh lại nếu thiết kế không cần |
| Lệnh upsert có thể chèn hoặc cập nhật | Xác định rõ kết quả của từng nhánh và kiểm thử cơ chế trả khóa riêng |

Không cấu hình đồng thời nhiều cơ chế rồi hy vọng MyBatis tự phối hợp theo ý định nghiệp vụ. Đặc biệt, đừng thêm `selectKey` như một cách dự phòng ngầm cho generated keys trên cùng statement.

Không dùng `SELECT MAX(customer_id)` để tìm khóa của dòng vừa chèn. Trong môi trường có nhiều kết nối, giá trị lớn nhất có thể thuộc một yêu cầu khác. Đây không phải cách thay thế an toàn cho driver chưa trả đúng khóa.

## 14. Kiểm thử giúp phát hiện phụ thuộc vào driver

Bộ kiểm thử cho chức năng nhận khóa nên dùng đúng hệ quản trị đích ở những ca quan trọng. Một cơ sở dữ liệu thay thế trong bộ nhớ có thể có hành vi trả khóa khác môi trường triển khai.

Các xác nhận có ích:

1. Trước khi thêm, `customer.id` chưa có giá trị.
2. Sau lệnh ghi đã thực thi, ID được gán đúng kiểu.
3. Dùng ID ấy đọc lại được đúng email vừa chèn.
4. Cột khóa không đứng đầu bảng vẫn được nhận đúng khi có `keyColumn`.
5. Với `@Param`, ID được gán vào đúng đối tượng lồng bên trong tham số.
6. Nếu dùng nhiều dòng hoặc batch, từng đối tượng nhận đúng khóa của mình.

Phần kiểm tra minh họa với JUnit:

```java
Customer customer = new Customer(
    "key-column-test@example.com",
    "Kiểm thử keyColumn"
);

assertNull(customer.getId());

int affectedRows = mapper.insert(customer);

assertEquals(1, affectedRows);
assertNotNull(customer.getId());

Customer persisted = mapper.findById(customer.getId());
assertNotNull(persisted);
assertEquals(customer.getEmail(), persisted.getEmail());
assertEquals(customer.getDisplayName(), persisted.getDisplayName());
```

Đoạn này cần fixture cơ sở dữ liệu, Mapper đã đăng ký và vòng đời giao dịch của kiểm thử. Không cần khẳng định ID bằng `1` hoặc liên tiếp với lần thêm trước: tính liên tục của ID không phải điều `keyColumn` bảo đảm.

Khi nâng cấp driver, hãy giữ ca cột khóa không nằm đầu bảng và ca nhiều dòng nếu dự án sử dụng. Chúng có thể phát hiện những giả định mà một kiểm thử chỉ chèn vào bảng có ID ở cột đầu tiên sẽ bỏ sót.

## 15. Bài thực hành

Dùng bảng `customer_record` với `email` được khai báo trước `customer_id`:

1. Viết Mapper nhận khóa vào thuộc tính `Customer.id`.
2. Khai báo rõ `keyColumn="customer_id"` và `keyProperty="id"`.
3. Chèn một khách hàng rồi truy vấn lại theo ID để đối chiếu email.
4. Đổi phương thức sang tham số `@Param("customer")`, giữ nguyên tên cột và sửa đường dẫn nhận khóa.
5. Quan sát metadata của generated keys bằng một phép thử JDBC nếu cần hiểu driver trả gì.
6. Nếu hệ quản trị cho phép, so sánh cấu hình có và không có `keyColumn`; mô tả kết quả thực tế thay vì giả định hai môi trường sẽ giống nhau.

Bạn đã hiểu nội dung khi giải thích được vì sao `keyProperty="customer.id"` có thể đúng nhưng `keyColumn="customer.id"` lại không mô tả cùng một thứ, và vì sao việc đặt khóa ở đầu bảng không nên trở thành một yêu cầu ngầm của Mapper.

## 16. Các điểm cần ghi nhớ

- `keyColumn` chỉ tên cột cơ sở dữ liệu cần yêu cầu qua generated keys; `keyProperty` chỉ đích nhận trong Java.
- Khi driver trả nhiều cột hoặc cần chỉ rõ cột khóa, `keyColumn` giúp loại bỏ sự phụ thuộc vào lựa chọn mặc định.
- Cột khóa không đứng đầu bảng là một tình huống cần chú ý, đặc biệt với hành vi generated keys của PostgreSQL.
- Việc gán nhiều giá trị cần giữ đúng thứ tự giữa các cột được trả và các thuộc tính nhận.
- `keyColumn` không bảo đảm driver hỗ trợ mọi kiểu lệnh, nhiều dòng hoặc batch.
- Kiểm tra bằng cách dùng ID vừa nhận để đọc lại đúng bản ghi có giá trị hơn chỉ kiểm tra ID khác `null`.
- Khóa đã được gán vẫn cần được xem trong ngữ cảnh giao dịch; nó không tự chứng minh commit thành công.