# Dùng selectKey để lấy hoặc tạo khóa

Trong chương **Khóa sinh** của MYBATIS, `selectKey` là cơ chế cho phép mapper thực hiện một câu lệnh truy vấn khóa trước hoặc sau câu lệnh ghi dữ liệu, rồi gán kết quả vào đối tượng tham số Java. Cơ chế này hữu ích khi SQL cần sử dụng sequence, khi phải gọi một hàm cấp khóa của cơ sở dữ liệu, hoặc khi cần lấy khóa theo một câu truy vấn riêng.

MyBatis cho phép ứng dụng Java chủ động viết SQL và ánh xạ tham số, kết quả về đối tượng một cách nhất quán. Với `selectKey`, ứng dụng vẫn phải quyết định rõ nguồn sinh khóa và cách lấy đúng khóa. MyBatis thực hiện thứ tự đã khai báo và gán giá trị; nó không tự chọn một thuật toán định danh, không tự bảo đảm truy vấn lấy khóa là an toàn khi có nhiều giao dịch.

Bài học sử dụng PostgreSQL và một sequence làm ví dụ chính. Các ví dụ này giả định mỗi lần gọi mapper thực hiện một câu `INSERT` cho một bản ghi, dùng executor thông thường và giao dịch không tự commit. Những lưu ý về batch, chèn nhiều hàng và các hệ quản trị khác được trình bày riêng để tránh áp dụng sai giả định.

## 1. selectKey thực hiện những việc gì?

Một phần tử `<selectKey>` nằm bên trong mapped statement, thường là `<insert>`. Nó gồm một câu SQL trả về khóa và các thuộc tính mô tả nơi nhận giá trị.

```xml
<selectKey keyProperty="id"
           resultType="java.lang.Long"
           order="BEFORE">
    SELECT nextval('purchase_order_id_seq')
</selectKey>
```

Khai báo trên có nghĩa:

1. Thực hiện truy vấn `SELECT nextval(...)` trước câu SQL chính.
2. Đọc kết quả dưới dạng `Long`.
3. Gán giá trị vào thuộc tính `id` của đối tượng tham số.
4. Tiếp tục thực hiện câu SQL chính, lúc này có thể sử dụng `#{id}`.

Bản thân thẻ `selectKey` không phải là một hàm sinh số. Trong ví dụ, **sequence của PostgreSQL sinh giá trị**, còn `selectKey` lấy giá trị đó và đưa về Java.

Có thể phân biệt ba vai trò:

| Thành phần | Trách nhiệm |
|---|---|
| Cơ chế của cơ sở dữ liệu | Cấp khóa bằng sequence, identity, hàm hoặc quy tắc đã thiết kế |
| Câu SQL trong `selectKey` | Lấy giá trị phù hợp với cơ chế cấp khóa |
| MyBatis | Thực hiện câu SQL vào đúng thời điểm và gán kết quả vào thuộc tính Java |

Nếu UUID đã được Java sinh và gán vào đối tượng trước khi gọi mapper, thường chỉ cần truyền `#{id}` vào câu `INSERT`. Không cần thêm `selectKey` chỉ để lấy lại một giá trị mà ứng dụng đã biết.

## 2. BEFORE và AFTER khác nhau ở đâu?

Thuộc tính `order` xác định thời điểm thực thi truy vấn khóa so với câu SQL chính.

### 2.1. Luồng BEFORE

```text
Đối tượng chưa có ID
    → thực hiện SQL trong selectKey
    → gán ID vào đối tượng
    → thực hiện INSERT với ID vừa nhận
    → commit giao dịch
```

`BEFORE` phù hợp khi cần lấy khóa trước để đưa vào `INSERT`, chẳng hạn lấy giá trị tiếp theo của sequence.

Nếu truy vấn khóa thất bại, câu `INSERT` chính chưa được thực thi. Nếu truy vấn thành công nhưng `INSERT` thất bại, đối tượng Java có thể vẫn giữ ID đã được cấp. Việc một đối tượng có ID không chứng minh bản ghi đã được lưu.

### 2.2. Luồng AFTER

```text
Đối tượng chưa có ID
    → thực hiện INSERT để cơ sở dữ liệu sinh khóa
    → thực hiện SQL trong selectKey để lấy khóa
    → gán ID vào đối tượng
    → commit giao dịch
```

`AFTER` phù hợp khi cơ sở dữ liệu cấp khóa trong lúc xử lý `INSERT`, và có một cách truy vấn đúng khóa của câu lệnh vừa thực hiện.

Nếu câu `INSERT` thành công nhưng truy vấn khóa thất bại, toàn bộ lời gọi mapper vẫn có thể ném ngoại lệ. Cần có ranh giới giao dịch để rollback phần ghi khi cần. Khi chạy với auto-commit, không thể mặc định rằng ngoại lệ lấy khóa sẽ hoàn tác một bản ghi đã được commit trước đó.

### 2.3. Vị trí trong XML không thay thế order

Trong các ví dụ dưới đây, `selectKey` được đặt trước phần văn bản `INSERT` để dễ đọc. Chính `order="BEFORE"` hoặc `order="AFTER"` mới quyết định thứ tự thực thi.

Không dựa vào vị trí thẻ trong tài liệu để suy đoán thời điểm chạy. Hãy khai báo `order` rõ ràng ngay tại `selectKey`.

## 3. Các thuộc tính cần hiểu trước khi viết mapper

| Thuộc tính | Ý nghĩa | Ví dụ |
|---|---|---|
| `keyProperty` | Thuộc tính trên đối tượng tham số sẽ nhận khóa | `id`, hoặc `order.id` khi dùng tham số có tên |
| `resultType` | Kiểu Java của kết quả truy vấn khóa | `java.lang.Long`, `java.lang.String` |
| `order` | Truy vấn khóa chạy trước hay sau câu SQL chính | `BEFORE`, `AFTER` |
| `keyColumn` | Tên cột kết quả tương ứng với thuộc tính khóa; hữu ích khi cần chỉ rõ cột hoặc nhiều giá trị | `id` |
| `statementType` | Kiểu JDBC statement dùng để chạy truy vấn khóa | Thường giữ mặc định `PREPARED` |

Với truy vấn một cột trả về giá trị số, cặp thường gặp là:

```xml
keyProperty="id" resultType="java.lang.Long"
```

Hai thuộc tính có vai trò khác nhau. `keyProperty` chỉ **đích gán**, còn `resultType` chỉ **kiểu đọc kết quả**. Nếu thuộc tính Java là `Long`, không khai báo kết quả là `String` chỉ vì trong SQL có một biểu thức có thể chuyển sang chuỗi.

Một truy vấn `selectKey` cần trả về đúng một hàng để MyBatis xử lý khóa. Trả về không có hàng hoặc nhiều hơn một hàng đều là lỗi, không phải cách biểu diễn “không tìm thấy khóa” hoặc “có nhiều khóa để tự chọn”. Ví dụ một câu truy vấn toàn bộ bảng rồi mong MyBatis lấy hàng cuối là sai hợp đồng này.

## 4. Chuẩn bị bảng và đối tượng cho ví dụ PostgreSQL

### 4.1. Sequence và bảng đơn hàng

Chạy DDL sau trong cơ sở dữ liệu thực hành:

```sql
CREATE SEQUENCE purchase_order_id_seq
    AS BIGINT
    START WITH 1000
    INCREMENT BY 1;

CREATE TABLE purchase_order (
    id BIGINT NOT NULL
        DEFAULT nextval('purchase_order_id_seq'),
    customer_code VARCHAR(50) NOT NULL,
    total NUMERIC(15, 2) NOT NULL,
    PRIMARY KEY (id)
);

ALTER SEQUENCE purchase_order_id_seq
    OWNED BY purchase_order.id;
```

Sequence là nguồn cấp số. Cột `id` có giá trị mặc định lấy số từ sequence nếu `INSERT` không truyền cột này.

Thiết kế này cho phép minh họa hai cách riêng:

- `BEFORE`: lấy một số trước, rồi truyền số đó vào `INSERT`; default của cột không được dùng cho lần ghi này.
- `AFTER`: bỏ cột `id` khỏi `INSERT`, để default lấy số, rồi truy vấn giá trị sequence đã được dùng trong connection hiện tại.

Hai cách là các luồng minh họa thay thế cho cùng nguồn cấp khóa. Trong một ứng dụng cụ thể, nên thống nhất cách ghi để dễ hiểu và vận hành. Ví dụ không có trigger hay câu lệnh phụ nào tiếp tục lấy số từ cùng sequence sau khi cấp khóa cho đơn hàng.

### 4.2. Đối tượng Java

```java
package example.orders;

import java.math.BigDecimal;

public class PurchaseOrder {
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

`Long` cho phép biểu diễn trạng thái chưa có ID bằng `null`. Setter giúp thể hiện rõ rằng MyBatis sẽ gán lại giá trị vào đối tượng. Không dùng một đối tượng bất biến rồi giả định `selectKey` luôn có thể thay đổi thuộc tính khóa của nó.

### 4.3. Interface mapper

```java
package example.orders;

public interface PurchaseOrderMapper {
    int insertWithSequence(PurchaseOrder order);

    int insertThenReadSequence(PurchaseOrder order);
}
```

Cả hai phương thức đều nhận một đối tượng, không dùng `@Param`. Vì vậy các biểu thức trong XML truy cập trực tiếp `id`, `customerCode` và `total`.

Giá trị trả về `int` là số hàng bị tác động bởi câu `INSERT`. Nó không đổi thành ID chỉ vì mapper có khai báo `selectKey`.

## 5. BEFORE: lấy giá trị sequence rồi đưa vào INSERT

XML mapper hoàn chỉnh cho phương thức thứ nhất:

```xml
<mapper namespace="example.orders.PurchaseOrderMapper">
    <insert id="insertWithSequence"
            parameterType="example.orders.PurchaseOrder">
        <selectKey keyProperty="id"
                   resultType="java.lang.Long"
                   order="BEFORE">
            SELECT nextval('purchase_order_id_seq')
        </selectKey>

        INSERT INTO purchase_order (id, customer_code, total)
        VALUES (#{id}, #{customerCode}, #{total})
    </insert>
</mapper>
```

Khi sequence cấp `1000`, MyBatis thực hiện luồng tương đương:

```text
SELECT nextval('purchase_order_id_seq') → 1000
order.setId(1000L)
INSERT INTO purchase_order (...) VALUES (1000, ...)
```

`nextval` vừa cấp một giá trị mới, vừa trả giá trị đó cho truy vấn. Sự phối hợp này an toàn hơn cách tự tính `MAX(id) + 1`: nhiều giao dịch cùng dùng sequence được cấp các giá trị theo cơ chế của sequence, thay vì cùng đọc một giá trị lớn nhất rồi chọn trùng số kế tiếp.

### Phải dùng lại đúng ID đã lấy

Sai lầm thường gặp là lấy một giá trị bằng `selectKey`, nhưng câu `INSERT` lại gọi sequence lần nữa:

```xml
<!-- Sai nếu mục tiêu là lưu đúng khóa đã gán vào order.id. -->
<insert id="insertWrong" parameterType="example.orders.PurchaseOrder">
    <selectKey keyProperty="id"
               resultType="java.lang.Long"
               order="BEFORE">
        SELECT nextval('purchase_order_id_seq')
    </selectKey>

    INSERT INTO purchase_order (id, customer_code, total)
    VALUES (nextval('purchase_order_id_seq'), #{customerCode}, #{total})
</insert>
```

Lúc đó `order.id` có thể là `1000`, nhưng bản ghi thực tế mang `1001`. Ứng dụng có thể trả sai ID cho client hoặc gán sai khóa ngoại cho dữ liệu con.

Tương tự, nếu `BEFORE` đã cấp khóa mà câu `INSERT` bỏ cột `id`, default trong DDL trên sẽ lấy thêm một số khác. Với luồng `BEFORE` này, câu SQL chính phải truyền `#{id}`.

### Lưu ý về rollback của sequence

Trong PostgreSQL, giá trị đã lấy bằng `nextval` không được trả lại chỉ vì giao dịch rollback. Nếu lấy `1000` rồi `INSERT` lỗi, lần cấp tiếp theo có thể tiếp tục từ `1001`.

Khoảng trống trong dãy khóa không chứng minh rằng có bản ghi đã bị xóa. Không dùng sequence làm bộ đếm số đơn hợp lệ hoặc mặc định rằng mọi số đã cấp đều phải xuất hiện trong bảng.

## 6. AFTER: INSERT dùng default rồi lấy khóa vừa cấp

Với schema đã tạo, thêm mapped statement sau vào cùng phần tử `<mapper>`:

```xml
<insert id="insertThenReadSequence"
        parameterType="example.orders.PurchaseOrder">
    <selectKey keyProperty="id"
               resultType="java.lang.Long"
               order="AFTER">
        SELECT currval('purchase_order_id_seq')
    </selectKey>

    INSERT INTO purchase_order (customer_code, total)
    VALUES (#{customerCode}, #{total})
</insert>
```

Ở đây câu `INSERT` không truyền `id`. Default của cột gọi `nextval`, sau đó `currval` lấy giá trị sequence gần nhất trong database session hiện tại.

Luồng tương đương:

```text
INSERT INTO purchase_order (...) → default cấp 1002
SELECT currval('purchase_order_id_seq') → 1002
order.setId(1002L)
```

### Vì sao connection là một phần của hợp đồng?

`currval` không có nghĩa là “giá trị sequence lớn nhất trên toàn hệ thống”. Nó dựa trên lần gọi `nextval` của sequence đó trong database session hiện tại. Một connection khác không thể thay thế tùy ý cho connection đã ghi dữ liệu.

Trong luồng MyBatis thông thường này, `selectKey` được thực thi trong ngữ cảnh giao dịch của câu lệnh chính. Không tách phần lấy khóa ra thành một truy vấn tự mở `SqlSession` mới. Connection pool có thể cấp một connection khác; truy vấn khi đó có thể lỗi vì chưa gọi `nextval`, hoặc không mang ý nghĩa mong muốn.

### Phạm vi áp dụng của ví dụ AFTER

Cách này dựa trên các giả định cụ thể:

- `INSERT` thực sự tạo một bản ghi mới và dùng default gọi đúng sequence.
- Không có logic khác lấy thêm giá trị từ cùng sequence giữa lần cấp khóa và truy vấn `currval`.
- Không diễn giải một thao tác bỏ qua ghi hoặc cập nhật bản ghi cũ như một lần cấp khóa mới.
- Không dùng ví dụ một hàng này như một cơ chế tự ánh xạ khóa cho cả batch.

Nếu sửa SQL thành upsert hoặc thêm nhánh bỏ qua khi trùng khóa, truy vấn “giá trị vừa cấp” cần được thiết kế lại. Một connection được tái sử dụng có thể đã có trạng thái sequence từ trước; nhận được một con số không tự chứng minh rằng đó là khóa của bản ghi mong muốn.

Với SQL trả trực tiếp khóa từ câu ghi hoặc với cơ chế JDBC lấy khóa được sinh, có thể có cách ánh xạ thích hợp hơn cho một tình huống cụ thể. Không thay thế các cơ chế đó bằng `currval` một cách máy móc.

## 7. Gọi mapper và quan sát khóa trong đối tượng

Đoạn mã sau giả định đã có `SqlSessionFactory sqlSessionFactory`, interface và XML mapper được đăng ký. Các kiểu `PurchaseOrder` và `PurchaseOrderMapper` là các lớp đã trình bày ở trên.

```java
PurchaseOrder order = new PurchaseOrder();
order.setCustomerCode("CUS-001");
order.setTotal(new java.math.BigDecimal("750000.00"));

try (org.apache.ibatis.session.SqlSession session =
         sqlSessionFactory.openSession()) {
    PurchaseOrderMapper mapper =
        session.getMapper(PurchaseOrderMapper.class);

    int affectedRows = mapper.insertWithSequence(order);

    if (affectedRows != 1 || order.getId() == null) {
        throw new IllegalStateException("Không nhận được kết quả tạo đơn hợp lệ");
    }

    Long newOrderId = order.getId();
    session.commit();

    System.out.println("Đơn hàng đã lưu: " + newOrderId);
}
```

Để thực hành luồng `AFTER`, thay lời gọi bằng:

```java
int affectedRows = mapper.insertThenReadSequence(order);
```

Trong cả hai trường hợp:

```java
int affectedRows = mapper.insertWithSequence(order); // Số hàng INSERT tác động.
Long newOrderId = order.getId();                     // Khóa đã được gán.
```

Không gán `affectedRows` thành ID. `selectKey` không làm thay đổi ý nghĩa thông thường của giá trị trả về từ phương thức insert.

Sau khi mapper trả về thành công trong executor thông thường của ví dụ, thuộc tính khóa đã được gán. Giao dịch vẫn chưa hoàn tất cho đến khi commit thành công. Nếu có lỗi sau đó và giao dịch rollback, `order.id` trong bộ nhớ không tự trở về `null`.

Nếu dùng Spring Boot với mapper được tích hợp qua MyBatis-Spring, nên để dịch vụ và cơ chế giao dịch của Spring quản lý cùng connection. Không mở một `SqlSession` thủ công riêng chỉ để lấy khóa. Một phương thức có `@Transactional` cũng không làm giá trị sequence đã cấp trở lại trạng thái trước khi rollback.

## 8. Khi dùng @Param, keyProperty phải trỏ đúng đối tượng

Giả sử đổi interface để đặt tên tham số:

```java
package example.orders;

import org.apache.ibatis.annotations.Param;

public interface NamedOrderMapper {
    int insert(@Param("order") PurchaseOrder order);
}
```

Khi đó XML cần nhất quán với tên `order`:

```xml
<mapper namespace="example.orders.NamedOrderMapper">
    <insert id="insert">
        <selectKey keyProperty="order.id"
                   resultType="java.lang.Long"
                   order="BEFORE">
            SELECT nextval('purchase_order_id_seq')
        </selectKey>

        INSERT INTO purchase_order (id, customer_code, total)
        VALUES (#{order.id}, #{order.customerCode}, #{order.total})
    </insert>
</mapper>
```

`order.id` là đường dẫn đến thuộc tính `id` trên đối tượng được đặt tên `order`. Nếu sửa chữ ký mapper nhưng giữ cấu hình khóa hoặc tham số SQL cũ, MyBatis có thể không tìm được đúng đích gán.

Tương tự, khi có nhiều tham số, cần xác định rõ đối tượng nào nhận khóa. Đừng giả định MyBatis sẽ tự chọn đối tượng “trông giống đơn hàng nhất”. Tên trong interface và đường dẫn trong XML phải là cùng một hợp đồng.

## 9. Chuyển hệ quản trị không chỉ là đổi tên hàm

Các cơ sở dữ liệu có cú pháp và ngữ nghĩa cấp khóa khác nhau. Bảng sau giúp phân biệt hướng xử lý, không phải một tập câu SQL có thể trộn vào cùng schema:

| Môi trường | Truy vấn thường gặp | Điều cần hiểu |
|---|---|---|
| PostgreSQL sequence | `SELECT nextval('seq_name')` | Cấp một giá trị mới; thích hợp với luồng BEFORE |
| PostgreSQL sequence | `SELECT currval('seq_name')` | Đọc trạng thái của sequence trong database session hiện tại |
| Oracle sequence | `SELECT sequence_name.NEXTVAL FROM dual` | Cấp giá trị mới bằng cú pháp Oracle |
| MySQL `AUTO_INCREMENT` | `SELECT LAST_INSERT_ID()` | Có thể dùng trong luồng AFTER phù hợp, phụ thuộc trạng thái connection và ý nghĩa câu ghi |
| MySQL cấp UUID trong cơ sở dữ liệu | `SELECT UUID()` | Trả về chuỗi khóa; kiểu thuộc tính Java và cột cần tương ứng |

Ví dụ riêng cho MySQL, với một bảng `mysql_order` có cột `id BIGINT AUTO_INCREMENT`:

```xml
<insert id="insertMySqlOrder"
        parameterType="example.orders.PurchaseOrder">
    <selectKey keyProperty="id"
               resultType="java.lang.Long"
               order="AFTER">
        SELECT LAST_INSERT_ID()
    </selectKey>

    INSERT INTO mysql_order (customer_code, total)
    VALUES (#{customerCode}, #{total})
</insert>
```

Đây là mapped statement minh họa cho MySQL, cần một phương thức mapper tương ứng khi sử dụng. Nó không dùng được trên PostgreSQL và không thay thế DDL của ví dụ chính.

`LAST_INSERT_ID()` phải được hiểu theo connection cùng câu lệnh vừa chạy. Đặc biệt, không suy ra rằng nó tự trả về danh sách khóa cho một câu insert nhiều hàng, hoặc luôn là khóa mong muốn của mọi nhánh upsert.

Nếu dùng một hàm tạo UUID trong cơ sở dữ liệu với `BEFORE`, thuộc tính nhận khóa cần là kiểu phù hợp, chẳng hạn `String`; không giữ nguyên `Long` của ví dụ sequence. Thay nguồn sinh khóa thường kéo theo thay đổi kiểu, schema và ánh xạ dữ liệu.

## 10. selectKey và useGeneratedKeys giải quyết hai luồng khác nhau

`useGeneratedKeys` yêu cầu MyBatis sử dụng cơ chế lấy khóa được sinh do JDBC cung cấp. `selectKey` khai báo một câu SQL riêng để lấy khóa.

| Nội dung | `useGeneratedKeys` | `selectKey` |
|---|---|---|
| Nguồn lấy kết quả | Cơ chế trả khóa của JDBC driver | Câu SQL do mapper khai báo |
| SQL lấy khóa riêng trong mapper | Thường không cần | Có |
| Lấy sequence trước INSERT | Không phải vai trò của thuộc tính này | Dùng `order="BEFORE"` |
| Phụ thuộc hệ quản trị | Khả năng driver và câu SQL được hỗ trợ | Cú pháp, ngữ nghĩa SQL trong `selectKey` |
| Đích gán vào Java | Cấu hình bằng `keyProperty` | Cấu hình bằng `keyProperty` |

Với một bảng identity và driver hỗ trợ lấy khóa tốt, `useGeneratedKeys` thường giúp mapper gọn hơn. Với một sequence cần lấy trước để truyền vào SQL, `selectKey BEFORE` biểu đạt luồng rõ ràng.

Không bật cả hai rồi coi đó là hai lớp dự phòng tự động cho nhau. Hãy chọn một cơ chế lấy khóa cho mapped statement và xác định cách nó hoạt động. Cấu hình nhiều cơ chế không sửa được một truy vấn lấy khóa có ngữ nghĩa sai.

`resultMap` của một câu truy vấn khác cũng không tự quyết định nơi nhận khóa của insert. Với `selectKey`, hãy xem trực tiếp `resultType`, `keyProperty` và câu SQL lấy khóa.

## 11. Các giới hạn cần chú ý khi mở rộng luồng ghi

### 11.1. Một selectKey không cấp một danh sách khóa cho foreach

Nếu một mapped statement tạo ra câu `INSERT` nhiều hàng bằng `<foreach>`, phần `selectKey` vẫn thuộc mapped statement đó. Không mặc định rằng nó sẽ chạy một lần cho từng phần tử của `<foreach>`.

Lấy đúng một số bằng `BEFORE` rồi gán số đó cho mọi phần tử có thể gây trùng khóa hoặc làm sai quan hệ. Cần thiết kế cơ chế cấp khóa cho từng bản ghi, chẳng hạn cấp trước cho từng đối tượng hoặc dùng một cơ chế trả nhiều khóa có ánh xạ rõ ràng.

Một truy vấn `selectKey` trả nhiều hàng cũng không phải cách tự động phân phối mỗi hàng cho một đối tượng. Hợp đồng xử lý kết quả khóa của cơ chế này khác với truy vấn danh sách thông thường.

### 11.2. Batch thay đổi thời điểm thực thi

Trong `ExecutorType.BATCH`, các câu ghi được gom lại và thực thi khi flush. Không dùng nguyên giả định về thời điểm nhận khóa của executor thông thường cho batch.

Đặc biệt, `AFTER` dựa trên “giá trị cuối cùng trong connection” có thể không chỉ ra được khóa của từng phần tử sau khi nhiều lệnh đã được thực thi. Cần xét cách executor flush, khả năng driver trả khóa và cách gán khóa cho từng đối tượng.

`BEFORE` lấy sequence cho từng lần gọi có thể giữ được một ID cụ thể cho mỗi đối tượng, nhưng vẫn phát sinh các truy vấn cấp khóa. Khi tối ưu batch, phải tính cả chi phí truy vấn này, không chỉ số lần gửi câu `INSERT`.

### 11.3. selectKey thêm công việc truy vấn

Luồng một bản ghi thường có một truy vấn khóa và một câu ghi. Trên đường mạng có độ trễ cao, chi phí thêm này có thể đáng kể khi lặp nhiều lần.

Không loại bỏ truy vấn cấp khóa bằng một thủ thuật không an toàn như `MAX(id) + 1`. Nếu cần tối ưu, hãy đánh giá cơ chế cấp dải số, khóa ứng dụng, khả năng trả khóa trực tiếp hoặc batch phù hợp với cơ sở dữ liệu, cùng cách ánh xạ chính xác.

### 11.4. Retry cần giữ đúng ý nghĩa nghiệp vụ

Mỗi lần gọi `nextval` lấy một số mới. Nếu client gửi lại cùng một ý định tạo đơn và ứng dụng chạy lại toàn bộ mapper, các lần thử có thể nhận các ID khác nhau.

Khóa chính duy nhất không tự ngăn tạo hai đơn cho cùng một yêu cầu. Cần định danh yêu cầu ổn định hoặc ràng buộc nghiệp vụ phù hợp nếu hệ thống phải xử lý retry theo tính idempotent.

## 12. Chẩn đoán những lỗi thường gặp

| Hiện tượng | Câu hỏi cần kiểm tra |
|---|---|
| Khóa vẫn `null` | `keyProperty` có trỏ đúng đối tượng không? Đối tượng có nhận được giá trị không? Truy vấn có chạy thành công không? |
| Lỗi chuyển kiểu khi gán khóa | `resultType`, kiểu thuộc tính Java và kiểu cột có tương ứng không? |
| Đối tượng có ID khác bản ghi thực tế | Có lấy sequence hai lần hoặc để default sinh số khác sau `BEFORE` không? |
| `AFTER` lấy được một ID cũ | Câu ghi có thực sự sinh khóa mới không? Truy vấn có dựa vào trạng thái connection từ trước không? |
| Không có kết quả hoặc có nhiều kết quả | Truy vấn `selectKey` có trả đúng một hàng không? |
| Dãy số có khoảng trống sau lỗi | Sequence có cấp số dù giao dịch không commit không? Ứng dụng có đang nhầm khóa với số chứng từ liên tục không? |
| ID xuất hiện trong bộ nhớ nhưng không thấy trong bảng | Giao dịch đã commit thành công chưa? Có rollback sau khi cấp khóa không? |
| Batch có nhiều đối tượng nhận cùng giá trị | Cách lấy “khóa cuối” có đang bị áp dụng sai cho nhiều bản ghi không? |

Hai cách lấy khóa cần tránh:

```sql
SELECT MAX(id) FROM purchase_order;
```

Truy vấn này đọc giá trị lớn nhất trong bảng, có thể thuộc bản ghi của giao dịch khác. Nó không xác định chắc chắn khóa của câu `INSERT` vừa thực hiện.

```sql
SELECT MAX(id) + 1 FROM purchase_order;
```

Truy vấn này không phải một bộ cấp số an toàn khi nhiều giao dịch cùng chạy. Các giao dịch có thể cùng chọn một số, và bảng rỗng còn tạo thêm vấn đề về kết quả `NULL` nếu không xử lý. Việc vá trường hợp bảng rỗng vẫn không giải quyết xung đột đồng thời.

## 13. Bài tập thực hành theo luồng dữ liệu

Dùng schema PostgreSQL và mapper của bài để thực hiện lần lượt:

1. Tạo một `PurchaseOrder` mới và ghi bằng `insertWithSequence`. Ghi nhận ID trước mapper, sau mapper và sau commit.
2. Tạo đối tượng mới và ghi bằng `insertThenReadSequence`. Giải thích vì sao câu `INSERT` lần này bỏ cột `id`.
3. Trong một lượt thực hành riêng, gọi mapper rồi rollback. Quan sát đối tượng Java vẫn giữ ID trong khi không có bản ghi đã commit tương ứng.
4. Chạy lại một lượt tạo đơn và quan sát khoảng trống sequence, nếu có. Giải thích vì sao đó không phải lỗi cấp khóa.
5. Đổi mapper sang nhận `@Param("order")`, cập nhật cả `keyProperty` lẫn các biểu thức `#{...}` cho đúng đường dẫn.
6. Phân tích trước khi chạy nếu có ai thay câu SQL của luồng `BEFORE` thành `VALUES (nextval(...), ...)`: khóa trong đối tượng sẽ còn khớp với khóa lưu trong bảng hay không?

Khi đọc một cấu hình `selectKey`, hãy lần theo đúng bốn điểm: SQL nào cấp hoặc lấy khóa, truy vấn chạy trước hay sau câu ghi, thuộc tính Java nào nhận kết quả, và câu `INSERT` có lưu đúng giá trị đó không. Bốn điểm này giúp kiểm soát rõ hợp đồng giữa Mapper, SqlSession, giao dịch và dữ liệu thực tế.