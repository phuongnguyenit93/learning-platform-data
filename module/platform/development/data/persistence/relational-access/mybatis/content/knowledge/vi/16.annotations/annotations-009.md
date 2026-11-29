# Nhận khóa sinh bằng @SelectKey

Sau khi tạo một bản ghi, ứng dụng thường cần định danh để tạo bản ghi con, trả phản hồi API hoặc đọc lại dữ liệu. Với MyBatis dùng annotation, `@SelectKey` cho phép khai báo một statement lấy khóa và gán kết quả vào thuộc tính của đối tượng tham số.

Điểm cần nhớ là có hai kết quả khác nhau: phương thức Mapper có thể trả số dòng bị tác động, còn khóa được ghi vào `keyProperty` của đối tượng đầu vào. Đổi kiểu trả về của phương thức thành `long` không tự biến số dòng thành khóa sinh.

Bài học dùng hai cách sinh khóa cụ thể: lấy giá trị sequence trước `INSERT` trên PostgreSQL và lấy `AUTO_INCREMENT` sau `INSERT` trên MySQL. SQL lấy khóa phụ thuộc cơ sở dữ liệu; không sao chép một hàm identity giữa các hệ quản trị mà không thay đổi cách triển khai.

## 1. @SelectKey thực hiện việc gì?

Có thể hình dung hai luồng:

```text
before = true
  Chạy statement lấy khóa
       -> Gán khóa vào đối tượng tham số
       -> Chạy INSERT dùng khóa đó

before = false
  Chạy INSERT để cơ sở dữ liệu sinh khóa
       -> Chạy statement đọc khóa vừa sinh
       -> Gán khóa vào đối tượng tham số
```

`@SelectKey` không tự tạo sequence, không thêm thuộc tính `AUTO_INCREMENT` cho cột và không tự chọn hàm lấy identity theo database. Schema cùng SQL cần được thiết kế trước; annotation chỉ điều phối truy vấn lấy khóa và phép gán ở phía Java.

| Thuộc tính | Vai trò |
|---|---|
| `statement` | SQL lấy khóa; có thể khai báo một chuỗi hoặc mảng chuỗi |
| `keyProperty` | Đường dẫn thuộc tính của đối tượng tham số nhận khóa |
| `resultType` | Kiểu Java của kết quả statement lấy khóa |
| `before` | Chọn chạy statement lấy khóa trước hay sau statement ghi |
| `keyColumn` | Tên cột kết quả dùng trong ánh xạ khóa khi cần, đặc biệt với nhiều thuộc tính |
| `statementType` | Cách tạo JDBC statement, mặc định `PREPARED` |
| `databaseId` | Chọn biến thể ứng với database khi đã cấu hình cơ chế database ID |

`statement`, `keyProperty`, `resultType`, `before` là các thuộc tính bắt buộc. Xem [API @SelectKey của MyBatis](https://mybatis.org/mybatis-3/apidocs/org/apache/ibatis/annotations/SelectKey.html).

Annotation này dùng cùng các statement ghi được hỗ trợ như `@Insert` hoặc `@InsertProvider`, cũng có thể áp dụng cho `@Update`/`@UpdateProvider`. Nó không biến một phương thức `@Select` thông thường thành cơ chế nhận khóa sinh.

## 2. Đối tượng tham số cần có nơi nhận khóa

Dùng một JavaBean đơn giản cho bản ghi mới:

```java
package com.example.orders;

public class NewOrder {
    private Long id;
    private String note;

    public NewOrder() {}

    public Long getId() { return id; }
    public void setId(Long id) { this.id = id; }
    public String getNote() { return note; }
    public void setNote(String note) { this.note = note; }
}
```

`Long` cho phép biểu diễn trạng thái chưa có định danh bằng `null`. Kiểu này cũng phù hợp với cột `BIGINT` có miền giá trị nằm trong phạm vi số nguyên có dấu của Java `long`.

Trong ví dụ, MyBatis gán khóa qua thuộc tính `id`. Đối tượng đầu vào phải khác `null`, đường dẫn `keyProperty` phải trỏ đúng và thuộc tính đích phải có khả năng nhận giá trị. Một getter chỉ để đọc không đồng nghĩa có hợp đồng ghi khóa phù hợp.

Không nên dựa vào việc framework có thể phản chiếu để sửa field `final` của một lớp bất biến. Nếu đầu vào nghiệp vụ là immutable, có thể chuyển sang một đối tượng nội bộ chuyên nhận khóa, hoặc chọn chiến lược tạo định danh trước khi tạo đối tượng bất biến.

## 3. Ví dụ before=true: lấy sequence trước INSERT trên PostgreSQL

### 3.1. Schema và sequence

Ví dụ PostgreSQL dùng sequence tách riêng và truyền khóa tường minh vào câu `INSERT`:

```sql
CREATE SEQUENCE purchase_order_id_seq AS BIGINT START WITH 1;

CREATE TABLE purchase_order (
    id BIGINT PRIMARY KEY,
    note VARCHAR(500)
);
```

Bảng trong ví dụ không khai báo default sinh `id`, vì Mapper sẽ lấy sequence trước rồi gửi giá trị vào cột `id`. Tài khoản ứng dụng cần quyền phù hợp trên cả bảng và sequence.

### 3.2. Mapper

```java
package com.example.orders;

import org.apache.ibatis.annotations.Insert;
import org.apache.ibatis.annotations.SelectKey;

public interface PostgresOrderMapper {
    @Insert({
        "INSERT INTO purchase_order (id, note)",
        "VALUES (#{id}, #{note,jdbcType=VARCHAR})"
    })
    @SelectKey(
        statement = "SELECT nextval('purchase_order_id_seq')",
        keyProperty = "id",
        resultType = Long.class,
        before = true
    )
    int insert(NewOrder order);
}
```

Lời gọi:

```java
NewOrder order = new NewOrder();
order.setNote("Giao trong giờ hành chính");

int affectedRows = mapper.insert(order);
Long generatedId = order.getId();
```

Với executor cập nhật thông thường, trình tự là:

1. MyBatis thực thi `SELECT nextval('purchase_order_id_seq')`.
2. Giả sử nhận giá trị `41`, MyBatis gán `order.id = 41`.
3. MyBatis bind `#{id}` bằng `41` rồi thực thi `INSERT`.
4. `affectedRows` thường bằng `1` nếu chèn thành công một dòng; `generatedId` bằng `41`.

`nextval` cấp giá trị sequence theo cơ chế an toàn khi nhiều session cùng sử dụng. Tuy nhiên, giá trị đã cấp không được thu hồi khi giao dịch PostgreSQL rollback, nên sequence có thể có khoảng trống. Xem [tài liệu PostgreSQL về sequence](https://www.postgresql.org/docs/current/functions-sequence.html).

Không dùng sequence theo kỳ vọng “đơn hàng sau luôn có số liền kề đơn hàng trước” hoặc “id lớn hơn nghĩa là commit sau”. Cấp định danh và thứ tự hoàn tất giao dịch là hai việc khác nhau.

### 3.3. Vì sao INSERT cần dùng lại khóa đã lấy?

Trong luồng `before=true`, statement lấy khóa đã tạo giá trị cần dùng. Nếu `INSERT` lại gọi một lần `nextval` khác thay vì bind `#{id}`, đối tượng Java và bản ghi có thể mang hai định danh khác nhau:

```text
SELECT nextval(...) -> 41 -> order.id = 41
INSERT dùng nextval(...) lần nữa -> bản ghi có id = 42
```

Mapper mẫu tránh việc đó bằng cách gửi chính `#{id}` vào câu `INSERT`.

Tương tự, nếu người gọi đã điền `id` trước khi gọi phương thức, `@SelectKey(before=true)` vẫn có thể gán giá trị mới vào thuộc tính đó. Hợp đồng tạo mới cần thống nhất ai sở hữu việc cấp định danh; không đồng thời coi đây là “id do người gọi chọn” và “id luôn được lấy từ sequence”.

## 4. Ví dụ before=false: lấy AUTO_INCREMENT sau INSERT trên MySQL

### 4.1. Schema MySQL

Đây là schema thay thế dành cho ví dụ MySQL, không phải phần mở rộng chạy tiếp trên bảng PostgreSQL ở trên:

```sql
CREATE TABLE purchase_order (
    id BIGINT NOT NULL AUTO_INCREMENT PRIMARY KEY,
    note VARCHAR(500)
) ENGINE=InnoDB;
```

### 4.2. Mapper

```java
package com.example.orders;

import org.apache.ibatis.annotations.Insert;
import org.apache.ibatis.annotations.SelectKey;

public interface MysqlOrderMapper {
    @Insert({
        "INSERT INTO purchase_order (note)",
        "VALUES (#{note,jdbcType=VARCHAR})"
    })
    @SelectKey(
        statement = "SELECT LAST_INSERT_ID()",
        keyProperty = "id",
        resultType = Long.class,
        before = false
    )
    int insert(NewOrder order);
}
```

Ở đây câu `INSERT` không gửi `id`. MySQL sinh giá trị cho cột `AUTO_INCREMENT`, sau đó statement lấy khóa đọc lại giá trị đó.

Luồng thực thi thông thường:

```text
order.id chưa có
   -> INSERT ...
   -> Cơ sở dữ liệu cấp id
   -> SELECT LAST_INSERT_ID()
   -> Gán vào order.id
```

`LAST_INSERT_ID()` giữ trạng thái theo connection. Hoạt động của connection khác không làm thay đổi giá trị mà connection hiện tại đọc được. Với một statement chèn nhiều dòng, hàm này chỉ trả khóa sinh của dòng đầu tiên, không trả danh sách khóa. Xem [tài liệu MySQL về LAST_INSERT_ID](https://dev.mysql.com/doc/refman/8.4/en/information-functions.html#function_last-insert-id).

Vì vậy, ví dụ chỉ dành cho `INSERT` một dòng theo cách thực thi thông thường. Không suy luận rằng chỉ cần đổi tham số thành `List<NewOrder>` là MyBatis sẽ tự gán đúng mọi khóa bằng một scalar trả từ `LAST_INSERT_ID()`.

## 5. Cùng connection là điều kiện của cách lấy khóa theo session

Một lỗi thiết kế thường gặp là tự tách thành hai thao tác độc lập:

```text
Mapper A insert bản ghi
Mapper B gọi LAST_INSERT_ID()
```

Nếu hai thao tác chạy qua hai connection khác nhau do phạm vi session hoặc giao dịch khác nhau, kết quả đọc khóa không còn đại diện cho lần insert cần tìm. Không sửa được vấn đề này bằng cách thêm `ORDER BY` hoặc lấy `MAX(id)`.

`@SelectKey` gắn statement lấy khóa vào quy trình của statement ghi. MyBatis thực hiện phần lấy khóa với transaction của executor cha. Điều này phù hợp với nhu cầu giữ cùng ngữ cảnh connection của các hàm như `LAST_INSERT_ID()`. Xem [cách SelectKeyGenerator thực thi truy vấn lấy khóa](https://mybatis.org/mybatis-3/xref/org/apache/ibatis/executor/keygen/SelectKeyGenerator.html).

Không chia sẻ một `SqlSession` giữa nhiều thread để “giữ cùng connection”. Mỗi tác vụ cần vòng đời session/giao dịch đúng của nó. Nếu dùng MyBatis-Spring trong Spring Boot, hãy để Mapper tham gia giao dịch được cấu hình cho service; không tự mở một session khác chỉ để đọc khóa.

Không dùng cách sau để tìm khóa vừa tạo:

```sql
SELECT MAX(id) FROM purchase_order;
```

`MAX(id)` trả giá trị lớn nhất theo tập dữ liệu truy vấn thấy được, không mang danh tính của lần insert của người gọi. Một giao dịch khác có thể đã tạo bản ghi khác, hoặc cách cấp khóa không phản ánh thứ tự ghi mà ứng dụng kỳ vọng.

## 6. Phân biệt số dòng, khóa và trạng thái commit

Đoạn mã sau thể hiện đúng hai kênh kết quả:

```java
NewOrder order = new NewOrder();
order.setNote("Gọi trước khi giao");

int rows = mapper.insert(order); // Số dòng bị tác động.
Long id = order.getId();        // Khóa đã được gán.
```

Khai báo `long insert(NewOrder order)` thay cho `int` vẫn không có nghĩa phương thức trả khóa. Giá trị cập nhật được chuyển sang kiểu trả về mà MyBatis hỗ trợ; cơ chế nhận khóa vẫn nằm ở đối tượng tham số.

Một service có thể trả khóa sau khi kiểm tra kết quả:

```java
package com.example.orders;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderService {
    private final PostgresOrderMapper mapper;

    public OrderService(PostgresOrderMapper mapper) {
        this.mapper = mapper;
    }

    @Transactional
    public Long create(String note) {
        NewOrder order = new NewOrder();
        order.setNote(note);

        int rows = mapper.insert(order);
        if (rows != 1 || order.getId() == null) {
            throw new IllegalStateException("Không tạo được đơn hàng hợp lệ");
        }
        return order.getId();
    }
}
```

Ví dụ giả định MyBatis-Spring và transaction manager đã được cấu hình đúng, Mapper được đăng ký và service được gọi qua cơ chế proxy của Spring. Kiểm tra dữ liệu nghiệp vụ cần được bổ sung theo ứng dụng.

Việc có `order.id` không chứng minh bản ghi đã commit:

- Với `before=true`, khóa có thể đã được gán trước khi câu `INSERT` thất bại.
- Với `before=false`, khóa có thể đã được gán nhưng một thao tác phía sau trong giao dịch thất bại.
- Rollback cơ sở dữ liệu không tự đưa field `id` của đối tượng Java về `null`.
- Khi service tham gia một giao dịch bên ngoài, giao dịch đó có thể chỉ commit sau khi service trả về.

Nếu cần gửi sự kiện hoặc thông báo chỉ sau khi dữ liệu đã bền vững, hãy gắn việc đó với ranh giới commit phù hợp. Không coi phép gán `id` là tín hiệu hoàn tất giao dịch.

## 7. Khi có @Param, keyProperty phải theo đúng đường dẫn

Tham số được đặt tên làm thay đổi cấu trúc truy cập:

```java
import org.apache.ibatis.annotations.Param;

@Insert({
    "INSERT INTO purchase_order (id, note)",
    "VALUES (#{order.id}, #{order.note,jdbcType=VARCHAR})"
})
@SelectKey(
    statement = "SELECT nextval('purchase_order_id_seq')",
    keyProperty = "order.id",
    resultType = Long.class,
    before = true
)
int insertNamed(@Param("order") NewOrder order);
```

Có hai đường dẫn cần cùng thống nhất:

```text
@Param("order")
     |
     +-- keyProperty = "order.id"  -> nơi gán khóa
     |
     +-- #{order.id}               -> nơi đọc khóa để INSERT
```

`keyProperty` là đường dẫn thuộc tính Java trong đối tượng tham số, không phải tên cột SQL. Nếu cột là `order_id` nhưng JavaBean có `getId()`/`setId()`, tên đích vẫn là `id` hoặc `order.id`, tùy cách bọc tham số.

| Cách khai báo đầu vào | keyProperty thông thường |
|---|---|
| `insert(NewOrder order)` | `id` |
| `insert(@Param("order") NewOrder order)` | `order.id` |
| `insert(@Param("order") NewOrder order, @Param("tenantId") Long tenantId)` | `order.id` |

Với nhiều tham số, hãy đặt tên rõ và dùng tiền tố chính xác. Nếu gán vào một đường dẫn không tồn tại hoặc không có khả năng ghi, lỗi xảy ra ở bước lấy/gán khóa thay vì âm thầm trở thành định danh hợp lệ của đối tượng nghiệp vụ.

## 8. resultType, keyColumn và điều kiện của kết quả lấy khóa

Với khóa đơn `BIGINT`, ví dụ dùng:

```java
resultType = Long.class
```

Đây là kiểu kết quả của statement lấy khóa, không phải kiểu trả về của phương thức `insert` và cũng không phải kiểu của toàn bộ `NewOrder`.

Statement lấy khóa cần trả đúng một dòng phù hợp. MyBatis báo lỗi khi không có dòng hoặc có nhiều dòng. Một dòng chứa giá trị null cũng không phải một khóa hợp lệ cho cột khóa chính; schema cùng mã ứng dụng cần bảo đảm giá trị nhận được có ý nghĩa.

Đừng thay statement bằng truy vấn mọi định danh:

```sql
SELECT id FROM purchase_order;
```

Dù bảng hiện chỉ có một dòng trong môi trường thử nghiệm, hợp đồng này sẽ hỏng khi bảng có thêm dữ liệu.

Với nhiều thuộc tính khóa hoặc nhiều giá trị được trả về, `keyProperty` và `keyColumn` có thể khai báo các tên phân tách bằng dấu phẩy. Khi dùng nhiều `keyColumn`, số lượng phải khớp số thuộc tính đích và kết quả phải có các tên cột/thuộc tính tương ứng. Trường hợp này cần một kiểu kết quả chứa được nhiều giá trị, không phải `Long.class`.

Không cần đưa cấu hình nhiều khóa vào ví dụ khóa đơn chỉ để “cho đầy đủ”. Càng đơn giản hóa hợp đồng lấy khóa, càng dễ nhìn ra một lỗi như sai kiểu, sai alias hoặc gán sai đối tượng.

## 9. Chọn giữa @SelectKey và JDBC generated keys

MyBatis còn hỗ trợ nhận khóa qua JDBC bằng `@Options`:

```java
import org.apache.ibatis.annotations.Options;

@Insert({
    "INSERT INTO purchase_order (note)",
    "VALUES (#{note,jdbcType=VARCHAR})"
})
@Options(useGeneratedKeys = true, keyProperty = "id")
int insertUsingJdbcKeys(NewOrder order);
```

Đây là **phương án thay thế** cho ví dụ MySQL dùng `@SelectKey`, với điều kiện cơ sở dữ liệu và driver hỗ trợ đúng nhu cầu.

| Tình huống | Phương án đáng cân nhắc |
|---|---|
| Cần lấy sequence trước khi ghi | `@SelectKey(before=true)` |
| Có statement lấy identity riêng và cần kiểm soát tường minh | `@SelectKey(before=false)` |
| Driver hỗ trợ nhận khóa tự sinh phù hợp | `@Options(useGeneratedKeys=true, ...)` |
| Ứng dụng tự cấp UUID/định danh trước khi ghi | Bind định danh đã có, có thể không cần cả hai |
| Statement ghi trả trực tiếp dữ liệu như `RETURNING`/`OUTPUT` | Thiết kế mapping dữ liệu trả về phù hợp database và phiên bản MyBatis |

Khi có `@SelectKey` cho statement, MyBatis dùng cơ chế đó và bỏ qua cấu hình generated key tương ứng từ `@Options` hoặc cấu hình chung. Không khai báo cả hai với kỳ vọng chúng hợp tác lấy hai loại khóa. Xem [tài liệu Java API về @SelectKey](https://mybatis.org/mybatis-3/java-api.html#mapper-annotations).

`@Options` còn có các tùy chọn khác như timeout hoặc cache; việc chọn cơ chế khóa không có nghĩa mọi tùy chọn không liên quan đều bị vô hiệu. Điểm cần tránh là cấu hình hai cơ chế cạnh tranh cho cùng một nhiệm vụ nhận khóa.

Nếu cần hỗ trợ nhiều database, `databaseId` chỉ hữu ích khi đã cấu hình `DatabaseIdProvider` hoặc cơ chế database ID tương ứng. Annotation không tự đoán cú pháp sequence/identity từ một chuỗi JDBC URL tùy ý. Mỗi biến thể vẫn phải được kiểm chứng trên database đích.

## 10. Batch, chèn nhiều dòng và retry cần thiết kế riêng

Các ví dụ chính giả định chèn một đối tượng bằng executor thông thường. Khi đổi sang `ExecutorType.BATCH`, thời điểm thực thi statement và xử lý khóa có thể chuyển đến lúc flush. Không mặc định rằng ngay sau từng lời gọi Mapper, cơ sở dữ liệu đã nhận dòng mới và mọi khóa hậu kiểm đều đã sẵn sàng.

Đặc biệt, cách lấy khóa kiểu “identity gần nhất của connection” không tự tạo được ánh xạ một-một giữa nhiều đối tượng đã xếp batch và nhiều khóa sinh. Hãy kiểm chứng chính xác tổ hợp database, driver, kiểu batch và cơ chế key generator trước khi sử dụng.

Cũng không suy ra khóa của các dòng còn lại bằng cách cộng `1` từ khóa đầu tiên. Khoảng trống, cơ chế cấp phát, trigger và các tùy chọn chèn có thể làm giả định đó sai.

Khi retry sau một lỗi giao dịch:

- Đối tượng Java cũ có thể vẫn giữ khóa đã được gán.
- Sequence có thể cấp một khóa khác cho lần thử mới.
- Một lỗi kết nối có thể khiến ứng dụng không biết chắc giao dịch trước đã commit hay chưa.

Chính sách retry và chống tạo trùng phải dựa trên hợp đồng nghiệp vụ, chẳng hạn một mã yêu cầu duy nhất có constraint phù hợp. Việc nhận được khóa không thay thế cơ chế idempotency.

## 11. Chẩn đoán và kiểm chứng

| Biểu hiện | Điểm nên kiểm tra |
|---|---|
| `id` vẫn null | Mapper có đúng `@SelectKey`, tham số có tồn tại, đường dẫn đích có đúng không |
| Lỗi không có thuộc tính ghi | Setter/field đích, tiền tố `@Param`, loại đối tượng tham số |
| Lỗi lấy khóa không có dữ liệu | Statement có trả một dòng trong đúng ngữ cảnh database không |
| Lỗi lấy khóa có nhiều giá trị | Điều kiện truy vấn có bảo đảm đúng một dòng không |
| Khóa Java khác khóa bản ghi | INSERT có gọi cơ chế cấp khóa lần thứ hai hoặc bỏ qua khóa đã lấy không |
| Khóa sai khi tải cao | Có dùng `MAX(id)`, sai connection hoặc giả định sai về batch không |
| Sau rollback vẫn thấy id trong Java | Phân biệt trạng thái bộ nhớ với trạng thái giao dịch cơ sở dữ liệu |
| SQL chạy ở database này nhưng lỗi ở database khác | Cú pháp sequence/identity, quyền truy cập, schema và driver |

Những ca kiểm thử tích hợp có ý nghĩa:

1. Tạo một bản ghi, xác nhận số dòng phù hợp và `id` được gán.
2. Đọc lại bằng `id`, xác nhận đó chính là bản ghi vừa tạo với dữ liệu mong đợi.
3. Tạo hai bản ghi ở các giao dịch độc lập, xác nhận mỗi đối tượng nhận đúng khóa của mình.
4. Làm câu `INSERT` thất bại sau bước lấy sequence, xác nhận ứng dụng không coi id đã gán là bằng chứng tạo thành công.
5. Rollback sau khi gán khóa, xác nhận không có bản ghi đã commit dù đối tượng trong bộ nhớ còn giữ id.
6. Kiểm chứng riêng phương thức có `@Param`, đặc biệt `keyProperty="order.id"`.
7. Nếu dùng batch hoặc chèn nhiều dòng, kiểm chứng đúng cấu hình đó thay vì suy rộng từ bài kiểm thử chèn một dòng.

Nên chạy các ca này với database và driver thực tế hoặc môi trường tương đương. Một cơ sở dữ liệu in-memory có hàm identity khác hoặc một mock Mapper không kiểm chứng được semantics của `nextval`, `LAST_INSERT_ID()` và connection.

Hợp đồng cốt lõi của `@SelectKey` gồm statement cấp/đọc khóa, thời điểm chạy và nơi gán kết quả. Khi ba phần đó khớp schema cùng vòng đời giao dịch, ứng dụng có thể nhận định danh một cách rõ ràng mà vẫn giữ quyền kiểm soát SQL trong MyBatis.