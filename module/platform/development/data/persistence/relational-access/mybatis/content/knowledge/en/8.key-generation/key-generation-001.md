# Phân biệt khóa do ứng dụng cấp và khóa do cơ sở dữ liệu sinh

Trong chương **Khóa sinh** của MYBATIS, việc đầu tiên cần xác định là: ai chịu trách nhiệm tạo giá trị định danh cho bản ghi? Câu trả lời ảnh hưởng đến câu lệnh `INSERT`, đối tượng Java, cách lấy khóa sau khi ghi, giao dịch và xử lý yêu cầu gửi lại.

MyBatis giúp ứng dụng Java chủ động viết SQL, đồng thời ánh xạ tham số và kết quả về đối tượng. MyBatis không tự quyết định chính sách định danh thay cho ứng dụng hoặc cơ sở dữ liệu. Cùng một mapper, chỉ cần thay cách thiết kế khóa và câu SQL là luồng tạo bản ghi đã có thể khác hẳn.

Bài học này sử dụng một nghiệp vụ tạo đơn hàng để làm rõ hai cách tiếp cận. Các ví dụ SQL chính dùng MySQL với bảng InnoDB; phần Java sử dụng MyBatis và JDBC. Không ghép nguyên cú pháp `AUTO_INCREMENT` vào PostgreSQL hoặc các hệ quản trị khác: cơ chế identity, sequence và khả năng trả khóa phải được cấu hình theo cơ sở dữ liệu cùng JDBC driver đang dùng.

## 1. Hai trách nhiệm khác nhau: sinh khóa và bảo vệ tính duy nhất

Một khóa chính thường cần thỏa mãn các yêu cầu sau:

- Có giá trị khi bản ghi được lưu.
- Xác định duy nhất một bản ghi trong bảng.
- Ổn định trong vòng đời của bản ghi.
- Có kiểu và miền giá trị phù hợp ở cả Java, JDBC và cơ sở dữ liệu.

**Sinh khóa** là chọn ra một giá trị. **Bảo vệ tính duy nhất** là ngăn hai bản ghi dùng cùng giá trị. Đây là hai trách nhiệm riêng. Dù Java sinh UUID, bảng vẫn cần `PRIMARY KEY` hoặc ràng buộc `UNIQUE` thích hợp. Dù cơ sở dữ liệu cấp số tăng dần, ứng dụng vẫn cần hiểu phạm vi duy nhất của số đó.

Ví dụ, đơn hàng có thể mang đồng thời:

```text
id            = 18427                 // khóa kỹ thuật
order_number  = "VN-2026-004281"       // mã nghiệp vụ
request_id    = "checkout-5f4..."      // định danh yêu cầu tạo đơn
```

Ba giá trị có mục đích khác nhau. Một mã đơn hàng cần thể hiện quy tắc nghiệp vụ không nhất thiết phải là khóa chính. Một khóa chính duy nhất cũng không tự ngăn hai bản ghi khác khóa nhưng cùng đại diện cho một lần thanh toán.

## 2. Khóa do ứng dụng cấp là gì?

Với **khóa do ứng dụng cấp**, ứng dụng tạo hoặc tiếp nhận giá trị khóa trước khi gửi câu lệnh ghi bản ghi. Giá trị này xuất hiện trong đối tượng Java và được MyBatis truyền vào SQL như các tham số khác.

Ví dụ:

```java
String orderId = java.util.UUID.randomUUID().toString();
```

Luồng cơ bản:

```text
Ứng dụng tạo ID
    → gán ID vào đối tượng Java
    → MyBatis đưa ID vào tham số INSERT
    → cơ sở dữ liệu kiểm tra ràng buộc và lưu bản ghi
```

Các cách cấp khóa ở phía ứng dụng có thể gồm UUID, một bộ sinh số phân tán, hoặc một mã đã được hệ thống nguồn xác định. Mỗi cách có giả định riêng. Bộ sinh số phân tán thường cần quản lý worker ID, thời gian hoặc trạng thái; UUID ngẫu nhiên có xác suất trùng cực thấp khi được sinh đúng cách nhưng vẫn cần ràng buộc ở bảng.

Biết ID trước khi lưu có ích khi ứng dụng phải liên kết nhiều đối tượng mới trong bộ nhớ, chuẩn bị dữ liệu trao đổi giữa dịch vụ hoặc giữ một định danh ổn định cho cùng một yêu cầu gửi lại. Tuy nhiên, **đã có ID không có nghĩa bản ghi đã tồn tại**. `INSERT` vẫn có thể thất bại hoặc giao dịch có thể bị rollback.

## 3. Khóa do cơ sở dữ liệu sinh là gì?

Với **khóa do cơ sở dữ liệu sinh**, cơ sở dữ liệu chịu trách nhiệm cấp giá trị, chẳng hạn bằng:

- Cột identity hoặc `AUTO_INCREMENT`.
- Sequence.
- Giá trị mặc định của cột hoặc trigger thực hiện sinh khóa.

Trong trường hợp MySQL `AUTO_INCREMENT`, câu lệnh `INSERT` thường không liệt kê cột khóa. Cơ sở dữ liệu tạo giá trị khi xử lý câu lệnh. Sau đó JDBC và MyBatis có thể đưa giá trị được trả về vào đối tượng Java.

```text
Đối tượng Java chưa có ID
    → MyBatis gửi INSERT không truyền cột ID
    → cơ sở dữ liệu cấp ID
    → JDBC lấy khóa được sinh
    → MyBatis gán ID về đối tượng Java
```

Không nên suy ra rằng mọi khóa do cơ sở dữ liệu sinh đều chỉ có thể biết sau `INSERT`. Với một sequence, ứng dụng có thể lấy giá trị từ cơ sở dữ liệu trước rồi dùng giá trị đó khi ghi bản ghi. Khi ấy, **nguồn cấp khóa vẫn là cơ sở dữ liệu**, dù Java đã biết khóa trước câu `INSERT`. Đây là một lý do MyBatis có cả cơ chế lấy khóa trước và sau khi ghi.

Tương tự, UUID được tạo trong Java là khóa do ứng dụng cấp; UUID được tạo bằng biểu thức hoặc giá trị mặc định trong SQL là khóa do cơ sở dữ liệu sinh. **Kiểu dữ liệu không quyết định bên sinh khóa.**

## 4. Bảng đối chiếu để chọn đúng chiến lược

| Khía cạnh | Ứng dụng cấp khóa | Cơ sở dữ liệu sinh khóa |
|---|---|---|
| Nguồn tạo giá trị | Mã Java, bộ sinh ID hoặc hệ thống nguồn | Identity, sequence, default hoặc trigger của cơ sở dữ liệu |
| ID trong đối tượng trước khi ghi | Thường đã có | Thường chưa có với identity; có thể có nếu lấy sequence trước |
| SQL `INSERT` | Truyền cột khóa với `#{id}` | Thường bỏ cột khóa hoặc dùng cơ chế sinh khóa của hệ quản trị |
| Công việc của MyBatis | Ánh xạ ID vào tham số | Có thể phải lấy khóa và gán lại đúng thuộc tính |
| Dữ liệu nhiều nơi ghi | Cần chiến lược cấp ID phù hợp phạm vi các nơi ghi | Cần hiểu phạm vi cấp khóa của từng cơ sở dữ liệu và cách hợp nhất dữ liệu |
| Tạo quan hệ cha–con | Có thể biết khóa cha trước khi ghi | Với identity, thường phải ghi cha và nhận khóa rồi mới ghi con |
| Retry cùng một yêu cầu | Có thể giữ nguyên ID; vẫn cần quy tắc xử lý yêu cầu lặp | Thường cần một định danh yêu cầu riêng để tránh tạo bản ghi mới ngoài ý muốn |
| Khi rollback | ID đã cấp có thể vẫn còn trong đối tượng | ID đã trả về có thể vẫn còn trong đối tượng; dãy số có thể có khoảng trống |
| Bảo vệ tính duy nhất | Cần ràng buộc trong cơ sở dữ liệu | Cần ràng buộc trong cơ sở dữ liệu |

Không nên chọn chiến lược chỉ vì thấy ID là số hay chuỗi. Cần xét thời điểm phải biết ID, phạm vi hệ thống, khả năng hỗ trợ của driver, cách tạo quan hệ và yêu cầu vận hành.

## 5. Ví dụ A: MySQL sinh khóa và MyBatis gán lại vào Java

### 5.1. Thiết kế bảng

```sql
CREATE TABLE orders_db (
    id BIGINT NOT NULL AUTO_INCREMENT,
    customer_code VARCHAR(50) NOT NULL,
    total DECIMAL(15, 2) NOT NULL,
    PRIMARY KEY (id)
) ENGINE = InnoDB;
```

Cột `id` có cơ chế `AUTO_INCREMENT`. Câu SQL ở mapper sẽ bỏ cột này để MySQL cấp giá trị.

Ví dụ dùng `BIGINT` có dấu và `Long` ở Java. Nếu đổi sang `BIGINT UNSIGNED`, miền giá trị có thể vượt quá `Long`; cần đánh giá lại ánh xạ thay vì giữ nguyên kiểu Java một cách máy móc.

### 5.2. Đối tượng Java có khóa nullable

```java
package example.orders;

import java.math.BigDecimal;

public class DbOrder {
    private Long id;
    private String customerCode;
    private BigDecimal total;

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public String getCustomerCode() {
        return customerCode;
    }

    public void setCustomerCode(String customerCode) {
        this.customerCode = customerCode;
    }

    public BigDecimal getTotal() {
        return total;
    }

    public void setTotal(BigDecimal total) {
        this.total = total;
    }
}
```

Dùng `Long` để biểu diễn trạng thái “chưa có khóa” bằng `null`. Nếu dùng `long`, giá trị mặc định `0` dễ bị nhầm với một khóa đã được cấp. Đối tượng ở ví dụ cũng có setter để MyBatis ghi khóa nhận được vào thuộc tính `id`.

### 5.3. Mapper khai báo cơ chế lấy khóa

Interface:

```java
package example.orders;

public interface DbOrderMapper {
    int insert(DbOrder order);
}
```

XML mapper tương ứng:

```xml
<mapper namespace="example.orders.DbOrderMapper">
    <insert id="insert"
            parameterType="example.orders.DbOrder"
            useGeneratedKeys="true"
            keyProperty="id"
            keyColumn="id">
        INSERT INTO orders_db (customer_code, total)
        VALUES (#{customerCode}, #{total})
    </insert>
</mapper>
```

Ý nghĩa của từng phần:

- `useGeneratedKeys="true"` yêu cầu sử dụng khả năng lấy khóa được sinh của JDBC cho câu lệnh này.
- `keyProperty="id"` chỉ thuộc tính Java sẽ nhận giá trị.
- `keyColumn="id"` chỉ tên cột khóa ở phía cơ sở dữ liệu. Việc có cần khai báo tên cột hay không phụ thuộc tình huống và driver; ví dụ khai báo rõ vì tên cột đã xác định.
- SQL không truyền `id`, nên cơ chế `AUTO_INCREMENT` của bảng chịu trách nhiệm cấp khóa.

`keyProperty` là tên thuộc tính Java, không phải vị trí để điền tên cột SQL tùy ý. Nếu thuộc tính Java tên `orderId` còn cột tên `order_id`, cần cấu hình tương ứng là `keyProperty="orderId"` và `keyColumn="order_id"`.

Trong ví dụ, mapper nhận đúng một đối tượng và không đặt tên bằng `@Param`, nên đường dẫn thuộc tính là `id`. Nếu đổi chữ ký thành `insert(@Param("order") DbOrder order)`, cần dùng đường dẫn phù hợp như `keyProperty="order.id"` và các tham số SQL `#{order.customerCode}`, `#{order.total}`.

### 5.4. Ghi đơn và đọc ID

Đoạn mã sau nằm trong một phương thức dịch vụ đã có `SqlSessionFactory sqlSessionFactory` được cấu hình, với mapper XML đã đăng ký:

```java
DbOrder order = new DbOrder();
order.setCustomerCode("CUS-001");
order.setTotal(new java.math.BigDecimal("250000.00"));

// order.getId() đang là null.
try (org.apache.ibatis.session.SqlSession session =
         sqlSessionFactory.openSession()) {
    DbOrderMapper mapper = session.getMapper(DbOrderMapper.class);
    int affectedRows = mapper.insert(order);

    if (affectedRows != 1 || order.getId() == null) {
        throw new IllegalStateException("Không tạo được đơn hàng và nhận khóa");
    }

    session.commit();
    System.out.println("ID đã lưu: " + order.getId());
}
```

`SqlSession` được mở với chế độ thông thường không tự commit. Đoạn mã chỉ commit khi đã nhận kết quả hợp lệ. Nếu có lỗi trước commit và session được đóng, giao dịch chưa commit được rollback trong luồng MyBatis này.

Có hai kết quả độc lập cần phân biệt:

```text
affectedRows          → số hàng bị tác động bởi INSERT
order.getId()         → khóa MyBatis gán vào đối tượng
```

Không được viết:

```java
long newOrderId = mapper.insert(order); // Sai ý nghĩa: đây là số hàng bị tác động.
```

Giá trị trả về `1` từ mapper không có nghĩa khóa mới là `1`. Khóa có thể là `18427`, còn số hàng được thêm vẫn là `1`.

Cũng cần phân biệt nhận khóa với hoàn tất giao dịch. `order.getId()` có thể đã khác `null` trước `session.commit()`. Nếu commit lỗi hoặc sau đó giao dịch bị rollback, đối tượng vẫn có thể giữ ID dù bản ghi không được lưu thành công.

## 6. Ví dụ B: Java cấp UUID và MyBatis truyền khóa vào SQL

### 6.1. Bảng nhận khóa từ ứng dụng

```sql
CREATE TABLE orders_app (
    id CHAR(36) NOT NULL,
    customer_code VARCHAR(50) NOT NULL,
    total DECIMAL(15, 2) NOT NULL,
    PRIMARY KEY (id)
) ENGINE = InnoDB;
```

Bảng này không có cơ chế tự cấp khóa. Nếu bỏ `id` khỏi câu `INSERT`, cơ sở dữ liệu không có giá trị hợp lệ để lưu vào cột khóa bắt buộc.

Ví dụ dùng biểu diễn UUID dạng chuỗi 36 ký tự để dễ quan sát và ánh xạ qua JDBC. Trong hệ thống thực tế, có thể chọn biểu diễn khác như nhị phân hoặc kiểu UUID của hệ quản trị. Khi dùng kiểu Java `UUID` trực tiếp, cần xác định hỗ trợ của JDBC và cách chuyển đổi, có thể cần `TypeHandler`; đó là một quyết định ánh xạ khác với quyết định bên sinh khóa.

### 6.2. Đối tượng và mapper

```java
package example.orders;

import java.math.BigDecimal;

public class AppOrder {
    private String id;
    private String customerCode;
    private BigDecimal total;

    public String getId() {
        return id;
    }

    public void setId(String id) {
        this.id = id;
    }

    public String getCustomerCode() {
        return customerCode;
    }

    public void setCustomerCode(String customerCode) {
        this.customerCode = customerCode;
    }

    public BigDecimal getTotal() {
        return total;
    }

    public void setTotal(BigDecimal total) {
        this.total = total;
    }
}
```

```java
package example.orders;

public interface AppOrderMapper {
    int insert(AppOrder order);
}
```

```xml
<mapper namespace="example.orders.AppOrderMapper">
    <insert id="insert" parameterType="example.orders.AppOrder">
        INSERT INTO orders_app (id, customer_code, total)
        VALUES (#{id}, #{customerCode}, #{total})
    </insert>
</mapper>
```

Ở đây `id` được truyền qua `#{id}` như một tham số. Không cần `useGeneratedKeys` để lấy lại một giá trị ứng dụng đã biết.

### 6.3. Gán khóa trước khi gọi mapper

```java
AppOrder order = new AppOrder();
order.setId(java.util.UUID.randomUUID().toString());
order.setCustomerCode("CUS-001");
order.setTotal(new java.math.BigDecimal("250000.00"));

String assignedId = order.getId();

try (org.apache.ibatis.session.SqlSession session =
         sqlSessionFactory.openSession()) {
    AppOrderMapper mapper = session.getMapper(AppOrderMapper.class);
    int affectedRows = mapper.insert(order);

    if (affectedRows != 1) {
        throw new IllegalStateException("Không tạo được đơn hàng");
    }

    session.commit();
    System.out.println("ID đã lưu: " + assignedId);
}
```

Ứng dụng biết `assignedId` ngay từ trước câu SQL. MyBatis chỉ truyền giá trị vào `INSERT`; cơ sở dữ liệu lưu nó nếu các ràng buộc đều hợp lệ.

Không đặt `UUID.randomUUID()` trong getter `getId()`. Getter phải trả về giá trị đã lưu trong đối tượng. Nếu mỗi lần gọi getter lại sinh UUID mới, cùng một đơn hàng có thể được tham chiếu bằng nhiều ID khác nhau trong quá trình ánh xạ và ghi dữ liệu.

Một điểm tương tự cần tránh là sinh lại khóa trong mọi lần retry. Nếu một lần tạo đơn đã được gán ID, hãy xác định vòng đời ID theo thao tác nghiệp vụ; việc gửi lại cùng một thao tác thường cần giữ được định danh ổn định của thao tác đó.

## 7. Thời điểm có khóa tác động thế nào đến quan hệ cha–con?

Giả sử một đơn hàng có nhiều dòng chi tiết:

```text
orders.id  ←  order_items.order_id
```

### Khi cơ sở dữ liệu dùng identity cho đơn hàng

Ứng dụng thường thực hiện trong một giao dịch:

1. Tạo đối tượng đơn hàng với `id = null`.
2. Gọi mapper thêm đơn hàng.
3. Nhận `order.id` do cơ sở dữ liệu sinh.
4. Gán `order.id` vào `orderId` của từng dòng chi tiết.
5. Thêm các dòng chi tiết.
6. Commit giao dịch.

Nếu bước thêm chi tiết thất bại, cần rollback cả phần ghi đơn và chi tiết. Khóa đơn đã được cấp có thể vẫn nằm trong đối tượng Java. Không sử dụng trạng thái đó làm bằng chứng rằng đơn đã được lưu.

### Khi ứng dụng cấp khóa cho đơn hàng

Ứng dụng có thể gán khóa đơn và điền khóa ngoại của các dòng chi tiết ngay khi xây dựng dữ liệu trong bộ nhớ. Tuy nhiên, biết ID sớm **không loại bỏ ràng buộc khóa ngoại**. Với cơ sở dữ liệu kiểm tra khóa ngoại ngay khi thực thi từng câu lệnh, vẫn phải ghi bản ghi cha trước bản ghi con.

Việc cấp ID trước giúp chuẩn bị quan hệ, chứ không thay thế giao dịch. Nếu đơn và chi tiết phải cùng thành công hoặc cùng thất bại, vẫn cần một ranh giới giao dịch phù hợp.

Trong chế độ batch, thời điểm MyBatis thực sự gửi lệnh và nhận khóa có thể thay đổi vì các lệnh được gom lại. Không áp dụng máy móc giả định “gọi `insert` xong là có khóa ngay” của executor thông thường cho mọi luồng batch; phải xét thời điểm flush, driver và cơ chế lấy khóa khi triển khai batch.

## 8. Khóa, rollback và yêu cầu gửi lại

### 8.1. Khóa có khoảng trống là bình thường

Một bảng có thể chứa các ID `100`, `101`, `104` mà không có `102`, `103`. Giao dịch thất bại, cơ chế cấp dải số hoặc các thao tác khác có thể để lại khoảng trống.

Không dùng tính liên tục của khóa để đếm bản ghi, suy ra số lượng đơn hợp lệ hay phát hiện chắc chắn một thao tác xóa. Cũng không dùng khóa tăng dần để khẳng định thứ tự commit của các giao dịch: một giao dịch nhận khóa trước có thể commit sau giao dịch khác.

Nếu nghiệp vụ yêu cầu một dãy số chứng từ theo quy tắc riêng, đó là bài toán cấp số nghiệp vụ cần thiết kế riêng với ràng buộc tương ứng. Không mặc định rằng khóa chính `AUTO_INCREMENT` đáp ứng mọi quy tắc đó.

### 8.2. ID duy nhất chưa đủ để chống tạo đơn lặp

Một tình huống dễ gặp:

```text
Client gửi yêu cầu tạo đơn.
Server ghi dữ liệu và commit.
Phản hồi về client bị mất.
Client gửi lại yêu cầu.
```

Nếu mỗi lần xử lý lại sinh một ID mới, bảng có thể nhận hai đơn hàng khác khóa cho cùng một ý định mua hàng. Điều này có thể xảy ra với cả ID do cơ sở dữ liệu sinh lẫn UUID do Java sinh.

Để hỗ trợ idempotency, ứng dụng thường dùng một định danh yêu cầu ổn định và ràng buộc duy nhất phù hợp. Khóa chính có thể đồng thời làm định danh yêu cầu trong một thiết kế cụ thể, nhưng đây phải là quy ước có chủ đích; không phải thuộc tính tự nhiên của UUID.

Khi gặp lỗi trùng khóa, không nên tự động coi yêu cầu là đã thành công. Cần kiểm tra bản ghi đã có có thực sự ứng với cùng yêu cầu, cùng chủ thể và cùng dữ liệu hợp lệ hay không. Nếu giao dịch đang ở trạng thái lỗi, việc tra cứu hoặc thử lại phải được thực hiện với ranh giới giao dịch phù hợp.

## 9. Những lựa chọn cần đánh giá trước khi chốt thiết kế

### 9.1. Một cơ sở dữ liệu hay nhiều nơi cấp dữ liệu?

Một hệ thống CRUD ghi tập trung vào một cơ sở dữ liệu thường dễ vận hành với khóa identity dạng số. Khi nhiều hệ thống ghi độc lập rồi hợp nhất dữ liệu, giá trị `id = 42` ở hai nơi có thể chỉ hai bản ghi khác nhau. Khi đó cần thiết kế lại phạm vi định danh, chẳng hạn một bộ sinh ID chung, định danh phân tán hoặc một cấu trúc khóa có thêm phạm vi nguồn.

UUID do ứng dụng cấp có thể giúp giảm nhu cầu phối hợp trực tiếp lúc tạo ID. Tuy vậy, cần giữ đúng thuật toán, biểu diễn và ràng buộc dữ liệu. Nếu dùng bộ sinh số phụ thuộc worker ID, ứng dụng phải có cách tránh hai tiến trình dùng cấu hình xung đột.

### 9.2. Kích thước khóa và cách tổ chức chỉ mục

Trong các ví dụ, `BIGINT` và `CHAR(36)` có kích thước và cách so sánh khác nhau. Sự khác biệt đến từ biểu diễn khóa, không chỉ từ bên cấp khóa. Ứng dụng cũng có thể cấp khóa số; cơ sở dữ liệu cũng có thể sinh UUID.

Với những hệ quản trị tổ chức dữ liệu theo chỉ mục khóa chính, khóa ngẫu nhiên có thể tạo đặc điểm ghi khác khóa tăng dần, và khóa rộng có thể làm chỉ mục phụ lớn hơn. Tác động cụ thể phụ thuộc hệ quản trị, schema, tải ghi và mẫu truy vấn. Cần đo trên dữ liệu gần với thực tế thay vì kết luận rằng UUID luôn chậm hoặc số tăng dần luôn tốt hơn.

### 9.3. Không đánh đồng ID khó đoán với phân quyền

ID tăng dần dễ dự đoán hơn một UUID ngẫu nhiên. Điều đó không cho phép bỏ kiểm tra quyền truy cập với UUID. Mọi thao tác đọc, sửa hoặc xóa đơn vẫn phải kiểm tra người dùng có quyền với bản ghi tương ứng.

Nếu API cần một định danh công khai khác khóa nội bộ, có thể thiết kế thêm cột định danh đó. Không cần buộc mọi mục đích của hệ thống cùng dùng một giá trị chỉ vì nó đang là khóa chính.

### 9.4. Kiểu Java và ánh xạ cần ổn định

Cần thống nhất các cặp kiểu và đường đi của dữ liệu:

```text
Giá trị sinh ra
    → thuộc tính Java
    → tham số JDBC
    → cột cơ sở dữ liệu
    → kết quả truy vấn ánh xạ về Java
```

Nếu insert dùng chuỗi UUID nhưng truy vấn lại kỳ vọng dạng nhị phân, hoặc `resultMap` ánh xạ nhầm cột `id` vào thuộc tính khác, việc chọn nguồn sinh khóa đúng vẫn chưa bảo đảm ứng dụng hoạt động nhất quán.

## 10. Các lỗi thường gặp khi dùng MyBatis

| Hiện tượng hoặc cách làm | Nguyên nhân cần xem xét | Hướng xử lý |
|---|---|---|
| `INSERT` thành công nhưng `order.id` vẫn `null` | Chưa cấu hình lấy khóa, sai `keyProperty`, đối tượng không nhận được giá trị, hoặc driver/câu lệnh không hỗ trợ cách lấy khóa đang dùng | Kiểm tra cấu hình mapper, đường dẫn thuộc tính và cơ chế trả khóa của driver |
| Bật `useGeneratedKeys` nhưng cột khóa không được sinh | Bảng hoặc câu SQL chưa có cơ chế sinh khóa | Cấu hình nguồn sinh khóa ở cơ sở dữ liệu hoặc chủ động truyền ID |
| Gán kết quả `mapper.insert(order)` làm khóa | Nhầm số hàng bị tác động với giá trị khóa | Lấy khóa từ thuộc tính đã cấu hình sau khi gọi mapper |
| Java cấp UUID nhưng SQL không truyền `id` | Thiết kế đối tượng và câu `INSERT` không thống nhất | Liệt kê cột khóa và truyền `#{id}` |
| SQL truyền `#{id}` nhưng đối tượng chưa có ID | Nhánh cấp khóa ở ứng dụng chưa chạy hoặc dữ liệu bị mất trước khi gọi mapper | Xác định rõ bên cấp khóa và kiểm tra đầu vào tại ranh giới dịch vụ |
| Tự dùng `SELECT MAX(id) + 1` | Hai giao dịch có thể đọc cùng giá trị lớn nhất | Dùng cơ chế cấp khóa có thiết kế an toàn khi đồng thời |
| Sau rollback thấy đối tượng vẫn có ID | Đối tượng Java không được tự động khôi phục theo dữ liệu giao dịch | Quản lý trạng thái đối tượng và không coi có ID là đã commit |
| Tạo hai đơn khi client gửi lại | Mỗi lần xử lý lại sinh ID mới, thiếu quy tắc idempotency | Giữ định danh yêu cầu ổn định và áp dụng ràng buộc nghiệp vụ |

Không thay cơ chế lấy khóa bằng truy vấn `MAX(id)` sau khi insert. Trong hệ thống nhiều giao dịch, giá trị lớn nhất có thể thuộc về một bản ghi khác. Cơ chế trả khóa phải liên kết với đúng câu lệnh hoặc cơ chế cấp khóa đã chọn.

MyBatis cũng không sử dụng `resultMap` của một truy vấn thông thường để tự động điền khóa sau mọi `INSERT`. Với ví dụ identity ở trên, đường gán khóa được quyết định bởi `useGeneratedKeys` và `keyProperty`. `resultMap` có vai trò khi ánh xạ dữ liệu truy vấn hoặc một luồng SQL trả dữ liệu được cấu hình tương ứng.

## 11. Tình huống lựa chọn và bài tập tự thực hành

### Tình huống 1: Ứng dụng quản trị đơn hàng ghi tập trung

Ứng dụng chỉ cần ID sau khi lưu, mọi bản ghi nằm trong một cơ sở dữ liệu và không có yêu cầu cấp ID khi ngoại tuyến. Khóa số do cơ sở dữ liệu sinh là một lựa chọn tự nhiên để bắt đầu. Mapper cần lấy khóa đúng cách nếu dịch vụ phải trả ID hoặc thêm dữ liệu con.

Hãy thực hành tạo một đơn bằng ví dụ `orders_db`, quan sát `order.id` trước mapper, sau mapper và sau commit. Sau đó thay commit bằng rollback trong một lượt thực hành riêng và kiểm tra dữ liệu qua một session mới. Mục tiêu là phân biệt trạng thái đối tượng với trạng thái đã lưu của giao dịch.

### Tình huống 2: Cần gắn định danh cho đơn trước khi gửi đến nơi lưu

Một dịch vụ phải gắn định danh ổn định vào dữ liệu ngay từ lúc tiếp nhận. Khóa do ứng dụng cấp có thể phù hợp. Cần xác định một lần tạo nghiệp vụ sẽ giữ ID trong bao lâu, ai được phép cấp ID và cách xử lý khi cùng ID được gửi lại.

Hãy thực hành với `orders_app`: tạo UUID một lần, insert và commit, rồi thử dùng lại cùng UUID cho một bản ghi khác. Quan sát ràng buộc khóa chính ngăn bản ghi thứ hai. Sau đó xem xét vì sao lỗi trùng khóa chưa đủ để kết luận hai yêu cầu là cùng một thao tác hợp lệ.

### Tình huống 3: ID được lấy trước INSERT bằng sequence

Ứng dụng gọi cơ sở dữ liệu để lấy một số từ sequence, gán vào đối tượng rồi thực hiện `INSERT`. Dù ID có mặt trước khi ghi, đây vẫn là khóa do cơ sở dữ liệu cấp. Điểm cần xác định là nguồn tạo giá trị, không chỉ thứ tự gọi hàm trong Java.

Trước khi viết mapper cho một bảng mới, hãy trả lời được bốn câu hỏi: bên nào sinh khóa, thời điểm nào ứng dụng phải biết khóa, MyBatis truyền hoặc nhận khóa bằng cấu hình nào, và trạng thái giao dịch nào mới chứng minh bản ghi đã được lưu. Những câu trả lời này làm rõ hợp đồng giữa SQL và đối tượng Java cho toàn bộ luồng tạo dữ liệu.