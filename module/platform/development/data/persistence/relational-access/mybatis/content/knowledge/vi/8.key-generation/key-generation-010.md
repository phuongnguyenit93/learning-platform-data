# Giới hạn tương thích của cơ chế sinh khóa theo JDBC driver

Một cấu hình MyBatis nhận khóa chạy đúng trên máy phát triển chưa đủ để khẳng định nó sẽ chạy đúng với mọi hệ quản trị hoặc JDBC driver. Cơ sở dữ liệu chịu trách nhiệm sinh giá trị, driver quyết định cách cung cấp giá trị ấy qua JDBC, còn MyBatis gán kết quả vào tham số Java. Chỉ cần một mắt xích có hành vi khác dự kiến, ứng dụng có thể thêm dữ liệu thành công nhưng không nhận được khóa, nhận thiếu khóa hoặc nhận nhầm giá trị.

Bài này thuộc chương **Khóa sinh** của module **MYBATIS**. Trọng tâm là hiểu ranh giới tương thích khi chủ động viết SQL, dùng Mapper và `SqlSession`, đồng thời lựa chọn cách kiểm thử, giao dịch và batch phù hợp. Chúng ta không xây dựng một bảng cam kết rằng một tên driver luôn hỗ trợ mọi tình huống; điều cần xác nhận là tổ hợp cụ thể mà ứng dụng thực sự triển khai.

## 1. “Hỗ trợ sinh khóa” có nhiều nghĩa khác nhau

Khi nói một hệ thống hỗ trợ khóa sinh, cần phân biệt ít nhất bốn khả năng:

1. Cơ sở dữ liệu có thể sinh một giá trị cho cột, chẳng hạn identity, auto increment, sequence hoặc default.
2. JDBC driver có thể trả generated keys sau câu lệnh ghi.
3. Driver có thể trả đúng cột, đúng số hàng và đúng kiểu dữ liệu mà ứng dụng cần.
4. MyBatis có thể gán những giá trị ấy vào đúng thuộc tính của các đối tượng đầu vào.

Bốn khả năng này không tự kéo theo nhau.

Ví dụ, bảng có cột identity không bảo đảm driver trả đủ khóa cho một batch gồm nhiều lệnh. Driver trả một `ResultSet` cũng không bảo đảm cột đầu tiên là khóa chính mà Mapper cần nhận.

Một biểu thức hữu ích để mô tả phạm vi cần kiểm tra là:

```text
Hệ quản trị + phiên bản máy chủ
          + schema và cơ chế sinh khóa
          + JDBC driver và phiên bản
          + thuộc tính kết nối
          + câu SQL cụ thể
          + kiểu thực thi
          + phiên bản và cấu hình MyBatis
```

Kết quả tương thích thuộc về cả tổ hợp này, không chỉ thuộc về tên hệ quản trị.

## 2. Ranh giới trách nhiệm giữa cơ sở dữ liệu, JDBC và MyBatis

```text
Mapper nhận đối tượng chưa có ID
             |
             v
MyBatis chuẩn bị statement có yêu cầu generated keys
             |
             v
Driver gửi lệnh tới cơ sở dữ liệu
             |
             v
Cơ sở dữ liệu ghi dòng và sinh giá trị
             |
             v
Driver trả ResultSet của generated keys
             |
             v
MyBatis chuyển kiểu và gán vào keyProperty
```

| Thành phần | Có trách nhiệm | Không tự bảo đảm |
| --- | --- | --- |
| Cơ sở dữ liệu | Sinh giá trị theo schema và thực thi SQL | Driver sẽ trả giá trị ấy theo mọi API JDBC |
| JDBC driver | Chuyển yêu cầu JDBC thành thao tác phù hợp với máy chủ | Mọi kiểu SQL, batch và danh sách cột đều có cùng mức hỗ trợ |
| MyBatis | Chọn cơ chế nhận khóa, đọc kết quả, gán vào tham số | Khắc phục mọi thiếu hụt hoặc hành vi riêng của driver |
| Ứng dụng | Thiết kế đích nhận, giao dịch và kiểm tra kết quả | Chỉ cần ID khác `null` là biết dữ liệu đã commit đúng |

`useGeneratedKeys="true"` không sinh khóa trong Java. Nó yêu cầu sử dụng cơ chế generated keys của JDBC. Nếu driver không trả khóa phù hợp, MyBatis không thể tự suy ra chính xác khóa của dòng vừa thêm.

## 3. Hai dạng yêu cầu generated keys cần phân biệt

Với `PreparedStatement`, JDBC có thể được yêu cầu trả khóa theo cách tổng quát:

```java
PreparedStatement statement = connection.prepareStatement(
    sql,
    Statement.RETURN_GENERATED_KEYS
);
```

Hoặc theo danh sách tên cột:

```java
PreparedStatement statement = connection.prepareStatement(
    sql,
    new String[] { "customer_id" }
);
```

Sau khi thực thi:

```java
ResultSet keys = statement.getGeneratedKeys();
```

Với statement MyBatis dùng cơ chế khóa JDBC, `keyColumn` liên quan đến việc yêu cầu cột theo tên:

```xml
<insert id="insert"
        useGeneratedKeys="true"
        keyProperty="id"
        keyColumn="customer_id">
    INSERT INTO customer_record (email, display_name)
    VALUES (#{email}, #{displayName})
</insert>
```

Cần phân biệt:

- `keyColumn="customer_id"`: tên cột ở phía cơ sở dữ liệu/driver.
- `keyProperty="id"`: thuộc tính nhận giá trị ở phía Java.

Một driver có thể hỗ trợ yêu cầu tổng quát nhưng có hạn chế với dạng chỉ định tên cột hoặc với một loại statement nhất định. Những hạn chế có thể biểu hiện bằng exception, tập khóa rỗng hoặc kết quả khác mong đợi. Cần kiểm tra đúng overload và kiểu lệnh mà MyBatis đang sử dụng.

Các ví dụ trong bài tập trung vào `PreparedStatement`, là loại statement mặc định thông thường của MyBatis. Không suy rộng khả năng này cho mọi thủ tục lưu trữ hay mọi loại statement khác.

## 4. Điểm khởi đầu: kiểm tra năng lực khai báo của driver

JDBC metadata cung cấp một số tín hiệu ban đầu:

```java
DatabaseMetaData metadata = connection.getMetaData();

System.out.println(metadata.getDatabaseProductName());
System.out.println(metadata.getDatabaseProductVersion());
System.out.println(metadata.getDriverName());
System.out.println(metadata.getDriverVersion());
System.out.println(metadata.supportsGetGeneratedKeys());
System.out.println(metadata.supportsBatchUpdates());
```

Thông tin này giúp trả lời:

- Kết nối thực tế đang đi tới hệ quản trị nào?
- Driver thực tế là driver nào và phiên bản nào?
- Driver khai báo hỗ trợ generated keys hay batch hay không?

Tuy nhiên:

```text
supportsGetGeneratedKeys() = true
supportsBatchUpdates() = true
```

không đồng nghĩa:

```text
Mọi batch đều trả đủ khóa
Mọi câu INSERT nhiều dòng đều giữ thứ tự khóa mong muốn
Mọi cột do trigger hoặc default sinh đều được trả
Mọi kiểu dữ liệu khóa đều được chuyển sang Java đúng
```

Metadata là một đầu vào chẩn đoán, không phải chứng nhận đầy đủ cho một ca nghiệp vụ. Phép thử quan trọng vẫn là thực thi đúng SQL của ứng dụng với đúng cấu hình kết nối.

## 5. Giới hạn về cột được trả

### 5.1. Generated keys không luôn chỉ gồm khóa chính

Tên gọi generated keys dễ khiến người dùng hiểu rằng kết quả chắc chắn chỉ có một cột khóa chính. Trên thực tế, tập cột do driver trả có thể khác nhau tùy cơ chế yêu cầu và hệ quản trị.

Có trường hợp driver trả đúng một cột identity. Có trường hợp nó trả nhiều cột của dòng vừa thêm hoặc một giá trị nhận diện khác với kiểu khóa mà ứng dụng mong đợi.

Xét bảng:

```sql
CREATE TABLE customer_record (
    email VARCHAR(255) NOT NULL UNIQUE,
    customer_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    display_name VARCHAR(100) NOT NULL
);
```

Nếu driver trả các cột theo thứ tự `email`, `customer_id`, `display_name`, một cấu hình chỉ có `keyProperty="id"` không tự có nghĩa là MyBatis sẽ tìm cột `customer_id` theo tên.

Cơ chế nhận khóa JDBC thông thường của MyBatis gán các cột kết quả theo vị trí vào danh sách thuộc tính nhận. Vì vậy, yêu cầu rõ cột khóa bằng `keyColumn` có thể là điều cần thiết.

### 5.2. `keyColumn` cũng phụ thuộc hỗ trợ của driver

```xml
keyProperty="id"
keyColumn="customer_id"
```

Cấu hình trên làm rõ ý định, nhưng cần xác nhận driver chấp nhận tên cột theo cách đó. Quy tắc chữ hoa/thường, định danh có dấu nháy và khả năng yêu cầu một nhóm cột có thể khác nhau.

Không dùng tên thuộc tính Java, alias `@Param` hoặc biểu thức SQL trong `keyColumn`:

```text
customer_id        tên cột mong muốn
customer.id        đường dẫn Java, không phải tên cột trong ví dụ
MAX(customer_id)   biểu thức SQL, không phải khai báo cột generated keys
```

### 5.3. Những kiểu cơ chế sinh khóa cần chú ý

| Cơ chế tại cơ sở dữ liệu | Điều cần kiểm tra |
| --- | --- |
| Identity/auto increment | Cột nào được trả, có cần `keyColumn` không |
| Sequence dùng trong câu `INSERT` | Driver có trả giá trị vừa được dùng làm khóa hay cần chiến lược lấy trước |
| Giá trị mặc định | Cột default có nằm trong kết quả generated keys được hỗ trợ hay không |
| Trigger gán hoặc thay đổi khóa | Giá trị driver trả có phản ánh đúng khóa của dòng mục tiêu hay không |
| Thủ tục lưu trữ | Giá trị cần nhận thuộc generated keys, OUT parameter hay một tập kết quả riêng |

Không mặc định rằng mọi giá trị do máy chủ tính đều xuất hiện trong `getGeneratedKeys()`.

## 6. Giới hạn về số hàng và thứ tự khóa

Một `INSERT` đơn và một `INSERT` nhiều dòng là hai ca kiểm thử khác nhau.

Ví dụ nhiều dòng:

```xml
<insert id="insertMany"
        useGeneratedKeys="true"
        keyProperty="customers.id"
        keyColumn="customer_id">
    INSERT INTO customer_record (email, display_name)
    VALUES
    <foreach collection="customers" item="customer" separator=",">
        (#{customer.email}, #{customer.displayName})
    </foreach>
</insert>
```

Giả định Mapper có:

```java
int insertMany(@Param("customers") List<Customer> customers);
```

Để nhận khóa đúng, cần có đủ các điều kiện:

1. SQL nhiều dòng được hệ quản trị chấp nhận.
2. Driver trả khóa cho các dòng được thêm.
3. Số lượng khóa đủ cho các phần tử cần cập nhật.
4. Thứ tự các hàng khóa phù hợp với việc gán cho danh sách đầu vào.
5. Đích nhận khóa được khai báo đúng và có thể ghi.

Việc có hai khóa khác `null` không chứng minh chúng được gán đúng người. Hãy dùng từng ID đọc lại bản ghi và đối chiếu trường phân biệt, chẳng hạn email.

Không lấp khóa còn thiếu bằng phép tính:

```text
ID dòng thứ hai = ID dòng đầu + 1
```

Sequence có thể có khoảng trống, auto increment có thể dùng bước tăng khác, trigger có thể can thiệp và các giao dịch khác có thể sinh giá trị xen kẽ. Không có cấu hình `keyProperty` hay `keyColumn` nào biến phép cộng này thành một cam kết hợp lệ.

## 7. Batch là một mức tương thích riêng

`ExecutorType.BATCH` đưa nhiều lần gọi statement vào batch JDBC. Nó khác một câu SQL có nhiều nhóm `VALUES`.

```java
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
                throw new IllegalStateException("Thiếu khóa sau batch");
            }
        }

        session.commit();
    } catch (RuntimeException exception) {
        session.rollback();
        throw exception;
    }
}
```

Ví dụ giả định statement `insert` đã cấu hình generated keys, mỗi phần tử là một `Customer` riêng và Mapper đã được đăng ký.

Các giới hạn cần hiểu:

- Trước khi batch thực thi, ID có thể chưa được gán.
- `flushStatements()` thực thi các lệnh đang chờ, nhưng chưa đồng nghĩa commit.
- Driver hỗ trợ batch không có nghĩa nó hỗ trợ đầy đủ batch generated keys.
- Tùy chọn driver tối ưu hoặc viết lại batch có thể làm đường thực thi khác với các câu lệnh đơn.
- Lỗi có thể chỉ xuất hiện khi flush, thay vì ngay lúc gọi từng phương thức Mapper.

Giá trị trả về tạm thời từ một lệnh ghi trong batch không nên được đọc như số dòng thực tế của lệnh đó. Khi đọc kết quả JDBC batch, cần hiểu các trạng thái như `Statement.SUCCESS_NO_INFO`; chúng nói về kết quả cập nhật, không phải khóa sinh.

Mỗi dòng nên có một đối tượng tham số riêng. Tái sử dụng một đối tượng rồi sửa dữ liệu liên tục có thể làm mất mối quan hệ rõ ràng giữa các lệnh đang chờ và nơi cần nhận khóa.

## 8. Cú pháp đặc thù thay đổi ý nghĩa của kết quả

### 8.1. Upsert và bỏ qua xung đột

Một câu lệnh có thể:

- Chèn dòng mới.
- Cập nhật dòng đã tồn tại.
- Bỏ qua dòng do xung đột.

Ba nhánh này không có nghĩa sinh khóa giống nhau. Một đối tượng vẫn có ID cũ từ lần gọi trước còn có thể khiến kiểm tra `id != null` đưa ra kết luận sai.

Không áp dụng nguyên kỳ vọng của `INSERT` đơn vào upsert. Cần xác định rõ ID cần trả trong mỗi nhánh và thử cả nhánh thêm, nhánh cập nhật lẫn nhánh không thay đổi dữ liệu.

### 8.2. `RETURNING` hoặc `OUTPUT`

Một số hệ quản trị có cú pháp trả dữ liệu từ câu lệnh ghi, chẳng hạn:

```sql
INSERT INTO customer_record (email, display_name)
VALUES (?, ?)
RETURNING customer_id;
```

Đây là ví dụ theo cú pháp PostgreSQL. SQL Server có cơ chế `OUTPUT` với cú pháp riêng.

Một tập kết quả do câu lệnh SQL trả trực tiếp và một tập generated keys lấy qua JDBC là hai đường ánh xạ cần được phân biệt. Tùy hệ quản trị và driver, chúng có thể có liên hệ ở tầng triển khai, nhưng ứng dụng không nên xem hai kiểu cấu hình MyBatis là một.

Nếu chọn ánh xạ dữ liệu trả trực tiếp từ lệnh ghi, hãy dùng cấu hình statement phù hợp với phiên bản MyBatis đang sử dụng, bao gồm việc nhận diện statement làm thay đổi dữ liệu và xử lý cache. Không chỉ gắn `RETURNING` vào một `<insert>` rồi mong giá trị trả về của Mapper tự biến thành ID.

### 8.3. Trigger và nhiều thao tác bên trong

Trigger có thể tạo dữ liệu phụ, gán khóa hoặc thay đổi các giá trị. Cần kiểm chứng rằng khóa driver trả thực sự thuộc dòng mà ứng dụng muốn nhận, nhất là khi schema có nhiều bước ghi dữ liệu phía máy chủ.

Một kiểm thử với bảng không có trigger không đại diện đầy đủ cho bảng có trigger trong môi trường triển khai.

## 9. Các hệ quản trị gợi ra những câu hỏi khác nhau

Bảng dưới đây nêu hướng kiểm tra, không phải danh sách hỗ trợ tuyệt đối cho mọi phiên bản driver.

| Hệ quản trị | Điểm thường cần kiểm chứng |
| --- | --- |
| MySQL/MariaDB | Khóa auto increment, nhiều dòng, batch được driver tối ưu, nhánh upsert hoặc bỏ qua xung đột |
| PostgreSQL | Tập cột generated keys, cột khóa không đứng đầu bảng, nhu cầu chỉ rõ `keyColumn`, lựa chọn dùng `RETURNING` |
| SQL Server | Identity, hành vi khi có trigger, lựa chọn giữa generated keys và dữ liệu trả qua `OUTPUT` |
| Oracle Database | Cơ chế identity hoặc sequence, yêu cầu cột trả về của driver, phân biệt khóa nghiệp vụ cần nhận với định danh hàng nếu driver cung cấp loại giá trị khác |
| Cơ sở dữ liệu trong bộ nhớ dùng kiểm thử | Khác biệt với máy chủ thật về cú pháp và generated keys, dù một chế độ tương thích được bật |

Ngay cả khi hai hệ quản trị dùng cùng ý tưởng “khóa tăng tự động”, API driver và dữ liệu trả về vẫn có thể khác. Tránh xây dựng một lớp trừu tượng chỉ dựa trên tên gọi chung này rồi bỏ kiểm thử trên hệ quản trị đích.

## 10. Giới hạn về kiểu dữ liệu của khóa

Khóa đúng cột chưa đủ; kiểu dữ liệu cũng phải phù hợp.

| Kiểu hoặc tình huống | Rủi ro cần xem xét |
| --- | --- |
| `BIGINT` thông thường | Dùng `Integer` ở Java có thể tràn khi dữ liệu lớn |
| Số nguyên không dấu có miền lớn hơn `Long` | `Long` có thể không chứa toàn bộ miền giá trị của cột |
| Khóa số có độ chính xác lớn | Driver có thể cung cấp kiểu số cần được ánh xạ chính xác |
| UUID hoặc kiểu riêng của hệ quản trị | Cần xác nhận kiểu JDBC thực tế và khả năng chuyển sang kiểu Java |
| Giá trị nhận diện hàng đặc thù | Không được mặc định coi đó là khóa số của ứng dụng |

`TypeHandler` có thể giúp chuyển từ kiểu JDBC sang kiểu Java khi cần. Nó không sửa được trường hợp driver trả sai cột, không có hàng khóa hoặc chỉ trả một phần khóa của batch.

Với đối tượng nhận khóa, nên dùng kiểu tham chiếu như `Long` để phân biệt chưa được gán với giá trị mặc định của kiểu nguyên thủy. Đích nhận phải có khả năng cập nhật, chẳng hạn setter phù hợp.

## 11. Một phép thử JDBC để tách vấn đề driver khỏi Mapper

Khi không rõ lỗi thuộc driver hay đường dẫn `keyProperty`, có thể dùng một kiểm thử tích hợp nhỏ gọi JDBC trực tiếp với cùng DataSource.

Ví dụ dưới đây giả định bảng `customer_record` có `customer_id` được sinh bởi cơ sở dữ liệu:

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
            statement.setString(1, "driver-probe@example.com");
            statement.setString(2, "Kiểm tra driver");

            int rows = statement.executeUpdate();
            if (rows != 1) {
                throw new IllegalStateException("Không thêm đúng một dòng");
            }

            try (ResultSet keys = statement.getGeneratedKeys()) {
                ResultSetMetaData resultMetadata = keys.getMetaData();

                for (int column = 1;
                        column <= resultMetadata.getColumnCount();
                        column++) {
                    System.out.println(
                        resultMetadata.getColumnLabel(column)
                        + " / "
                        + resultMetadata.getColumnTypeName(column)
                    );
                }

                if (!keys.next()) {
                    throw new IllegalStateException("Không có hàng khóa");
                }

                Object key = keys.getObject(1);
                if (key == null) {
                    throw new IllegalStateException("Khóa là NULL");
                }

                System.out.println(key.getClass().getName());
                System.out.println(key);
            }
        }
    } finally {
        connection.rollback();
    }
}
```

Ví dụ cần các lớp trong `java.sql` và DataSource đã được cấu hình. Mục đích là quan sát hình dạng dữ liệu driver trả trong môi trường kiểm thử.

Có thể tạo một phép thử riêng dùng `Statement.RETURN_GENERATED_KEYS` rồi so sánh số cột, tên cột và kiểu dữ liệu với dạng chỉ rõ `customer_id`. Mỗi phép thử phải quản lý giao dịch và dữ liệu riêng phù hợp.

Kết quả giúp khoanh vùng:

```text
JDBC trực tiếp không trả khóa đúng
    -> xem SQL, schema, cơ sở dữ liệu, driver và thuộc tính kết nối

JDBC trực tiếp trả đúng nhưng MyBatis không gán được
    -> xem keyProperty, @Param, keyColumn, kiểu thuộc tính và cấu hình statement
```

Không đưa cả phép thử JDBC thủ công lẫn Mapper vào cùng luồng thêm khách hàng. Đây là công cụ chẩn đoán, không phải một cơ chế nhận khóa thứ hai trong nghiệp vụ.

## 12. Giao dịch không đồng nghĩa với việc đã nhận khóa

Một câu `INSERT` có thể trả ID trước khi commit. Điều này cho phép dùng ID để tạo bản ghi con trong cùng giao dịch, nhưng không chứng minh toàn bộ nghiệp vụ đã thành công.

```text
INSERT thành công
    -> driver trả khóa
    -> MyBatis gán ID
    -> lệnh tiếp theo lỗi
    -> rollback
```

Sau rollback:

- Dòng dữ liệu có thể chưa từng trở thành dữ liệu đã commit.
- ID trên đối tượng Java vẫn có thể còn nguyên.
- Bộ sinh khóa có thể đã tiêu thụ một giá trị, tạo khoảng trống trong dãy.

Trong Spring Boot, Mapper cần tham gia đúng DataSource và transaction manager. Nếu tự mở một kết nối khác để truy vấn “khóa cuối cùng”, bạn có thể đã rời ngữ cảnh kết nối tạo ra khóa.

Các hàm hoặc truy vấn lấy giá trị cuối cùng theo phiên kết nối, nếu được dùng trong một chiến lược riêng, phải tuân thủ đúng phạm vi mà hệ quản trị quy định. Không gọi chúng qua một phiên độc lập rồi coi kết quả là khóa của lệnh Mapper trước đó.

Không dùng `SELECT MAX(id)` để tìm khóa vừa tạo. Mức cô lập giao dịch không tự biến cách này thành một giao thức nhận khóa phù hợp cho mọi tình huống chèn đồng thời.

## 13. Khi generated keys không đáp ứng được nhu cầu

### 13.1. Lấy sequence trước bằng `selectKey`

Nếu thiết kế chủ động lấy số sequence trước rồi truyền vào `INSERT`, có thể chọn `selectKey`.

Ví dụ PostgreSQL với một thiết kế bảng dùng khóa số do ứng dụng truyền sau khi lấy sequence:

```sql
CREATE SEQUENCE customer_id_seq;

CREATE TABLE customer_record (
    customer_id BIGINT PRIMARY KEY,
    email VARCHAR(255) NOT NULL UNIQUE,
    display_name VARCHAR(100) NOT NULL
);
```

```xml
<insert id="insertWithSequence">
    <selectKey keyProperty="id"
               resultType="long"
               order="BEFORE">
        SELECT nextval('customer_id_seq')
    </selectKey>

    INSERT INTO customer_record (customer_id, email, display_name)
    VALUES (#{id}, #{email}, #{displayName})
</insert>
```

Ví dụ giả định một POJO không bọc `@Param` ở cấp gốc. Nếu tham số có tên, đường dẫn cần được sửa tương ứng.

Đây là một chiến lược khác với generated keys, dùng schema khác ví dụ identity phía trên. Không thêm nó vào statement đang dùng khóa identity theo cách máy chủ cấm truyền ID và cũng không dùng như cơ chế dự phòng ngầm bên cạnh `useGeneratedKeys`.

Lấy sequence trước vẫn có thể tạo khoảng trống nếu thao tác sau đó thất bại.

### 13.2. Dùng cú pháp trả dữ liệu của hệ quản trị

Nếu cần nhận nhiều giá trị do máy chủ tạo, cú pháp như `RETURNING` hoặc `OUTPUT` có thể phù hợp. Cần cấu hình MyBatis để ánh xạ đúng tập kết quả và quản lý tác động ghi theo khả năng của phiên bản đang dùng.

### 13.3. Sinh ID tại ứng dụng

Với một thiết kế đã chọn khóa do ứng dụng tạo, chẳng hạn UUID, ứng dụng biết khóa trước khi ghi và có thể truyền trực tiếp vào SQL. Lựa chọn này cần phù hợp kiểu cột, ràng buộc duy nhất, kích thước chỉ mục và nhu cầu nghiệp vụ.

Không thay đổi toàn bộ mô hình khóa chỉ để che một lỗi cấu hình `keyProperty`. Trước hết cần biết giới hạn thực tế đang nằm ở đâu.

## 14. Thiết kế kiểm thử tương thích có ý nghĩa

Mock Mapper không kiểm tra được generated keys của driver. Một kiểm thử chỉ chạy trên cơ sở dữ liệu trong bộ nhớ cũng có thể bỏ sót hành vi của môi trường triển khai.

Bộ ca kiểm thử nên bám vào tính năng mà ứng dụng dùng:

| Ca kiểm thử | Điều cần xác nhận |
| --- | --- |
| `INSERT` đơn | Có ID, đúng kiểu, đọc lại đúng bản ghi |
| Cột khóa không đứng đầu bảng | `keyColumn` chọn đúng cột trong môi trường đích |
| Tham số có `@Param` | Gán đúng đối tượng, chẳng hạn `customer.id` |
| Một `INSERT` nhiều dòng | Đủ khóa và đúng ánh xạ giữa ID với dữ liệu từng dòng |
| Batch | Khóa có sau thực thi batch, đủ cho từng đối tượng |
| Upsert hoặc bỏ qua xung đột | Mỗi nhánh có kết quả đúng theo hợp đồng nghiệp vụ |
| Trigger/default thực tế | Giá trị nhận phản ánh đúng khóa cần dùng |
| Rollback | Dữ liệu không commit dù đối tượng có thể còn ID |
| Chèn đồng thời | Mỗi yêu cầu nhận đúng khóa của chính nó |

Một phần xác nhận tối thiểu trong JUnit:

```java
Customer customer = new Customer(
    "compatibility-test@example.com",
    "Kiểm thử tương thích"
);

assertNull(customer.getId());

int rows = mapper.insert(customer);

assertEquals(1, rows);
assertNotNull(customer.getId());

Customer loaded = mapper.findById(customer.getId());
assertNotNull(loaded);
assertEquals(customer.getEmail(), loaded.getEmail());
```

Đoạn này giả định có POJO với `id`, `email`, `displayName`, Mapper thật và fixture cơ sở dữ liệu. Với batch, thời điểm kiểm tra và cách đọc số dòng phải được điều chỉnh theo cơ chế batch.

Điểm quan trọng là kiểm tra mối liên hệ ID với dữ liệu vừa ghi. Không chỉ kiểm tra ID dương, khác `null` hoặc khác ID trước đó.

### Khi nào cần chạy lại?

Những thay đổi sau có thể làm giả định cũ không còn đúng:

- Đổi hoặc nâng cấp JDBC driver.
- Nâng cấp hệ quản trị hoặc MyBatis.
- Bật tùy chọn tối ưu batch của driver.
- Chuyển từ chèn đơn sang nhiều dòng hoặc batch.
- Thêm trigger, đổi cột khóa, đổi cách sinh khóa.
- Đổi sang một DataSource hoặc đường kết nối khác.

Cần ghi nhận phiên bản thực tế và thuộc tính kết nối liên quan trong kết quả kiểm thử, đồng thời tránh đưa thông tin xác thực vào log.

## 15. Quy trình lựa chọn cơ chế nhận khóa

Có thể dùng trình tự sau cho một nhu cầu mới:

1. Xác định khóa do ứng dụng hay cơ sở dữ liệu sinh.
2. Nếu cơ sở dữ liệu sinh, bắt đầu bằng statement đơn và một đối tượng có đích nhận rõ ràng.
3. Khai báo `useGeneratedKeys`, `keyProperty` và `keyColumn` phù hợp.
4. Kiểm chứng trên đúng hệ quản trị, driver và schema.
5. Chỉ mở rộng sang nhiều dòng hoặc batch sau khi có ca kiểm thử riêng.
6. Nếu driver không đáp ứng, chọn một chiến lược khác có hợp đồng rõ ràng.
7. Giữ kiểm thử đó khi nâng cấp hoặc tối ưu hiệu năng.

Cách lựa chọn này tránh việc xem một tùy chọn tăng tốc là thay đổi thuần hiệu năng. Nếu tối ưu batch làm thay đổi hành vi khóa trả về, nó cũng làm thay đổi tính đúng đắn của ứng dụng.

## 16. Bài thực hành

Với hệ quản trị và JDBC driver của dự án:

1. Ghi nhận tên, phiên bản driver và máy chủ bằng JDBC metadata.
2. Tạo một bảng có cột khóa sinh và một trường phân biệt duy nhất như email.
3. Viết statement MyBatis chèn đơn rồi nhận khóa vào POJO.
4. Dùng khóa đó truy vấn lại và xác nhận đúng email.
5. Nếu driver hỗ trợ, so sánh yêu cầu generated keys chung với yêu cầu chỉ rõ tên cột.
6. Thử nhiều dòng và batch bằng các ca độc lập; kiểm tra đủ khóa và đúng dữ liệu từng dòng.
7. Rollback một thao tác đã nhận ID và quan sát trạng thái còn lại trên đối tượng Java.
8. Ghi rõ những kiểu lệnh đã được kiểm chứng và những kiểu lệnh chưa được sử dụng.

Bạn hoàn thành bài khi giải thích được vì sao `supportsGetGeneratedKeys()` không thay thế kiểm thử tích hợp, vì sao driver hỗ trợ batch chưa chắc trả đủ batch generated keys, và khi nào cần cân nhắc một cơ chế khác.

## 17. Các điểm cần ghi nhớ

- Khả năng nhận khóa thuộc về tổ hợp cơ sở dữ liệu, schema, driver, SQL và kiểu thực thi cụ thể.
- `useGeneratedKeys` yêu cầu JDBC trả khóa; MyBatis không thể tự suy ra khóa bị thiếu.
- Cần xác nhận cột, kiểu dữ liệu, số hàng và thứ tự của generated keys.
- `keyColumn` giúp chỉ rõ cột nhưng vẫn phụ thuộc hỗ trợ của driver.
- Chèn đơn, nhiều dòng, batch, upsert và lệnh có trigger là những ca cần kiểm tra riêng.
- Khóa đã gán trên đối tượng không chứng minh giao dịch đã commit.
- Khi generated keys không phù hợp, chọn chiến lược khác có chủ đích và tiếp tục kiểm thử trên hệ quản trị đích.