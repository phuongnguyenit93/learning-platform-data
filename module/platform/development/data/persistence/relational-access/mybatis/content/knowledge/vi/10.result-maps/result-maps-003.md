# Khai báo column, property, javaType và jdbcType

Một mapping kết quả cần nói rõ hai việc: giá trị đi từ đâu đến đâu, và nó được đọc bằng kiểu nào. Trong MyBatis, `column` và `property` mô tả nguồn–đích; `javaType` và `jdbcType` tham gia mô tả kiểu dữ liệu cùng cách chọn `TypeHandler`.

Trong chương **resultMap** của MYBATIS, hiểu đúng bốn thuộc tính này giúp ứng dụng Java chủ động viết SQL mà vẫn giữ việc ánh xạ tham số và kết quả nhất quán. Một tên cột đúng không bảo đảm kiểu dữ liệu đúng; một kiểu Java đúng cũng không sửa được việc đang đọc sai cột.

Bài học sử dụng một đối tượng hóa đơn phẳng. Ví dụ SQL có thể thực hành trên PostgreSQL với driver hỗ trợ `LocalDate`. Các kiểu JDBC được khai báo bằng tên của `JdbcType` trong MyBatis, không phải bằng mọi tên kiểu SQL riêng của một hệ quản trị.

## 1. Đọc một mapping theo hai cặp thông tin

```xml
<result property="total"
        column="total_amount"
        javaType="java.math.BigDecimal"
        jdbcType="NUMERIC"/>
```

Có thể đọc như sau:

```text
Cột kết quả total_amount
    → được đọc theo cơ chế kiểu phù hợp
    → trở thành giá trị Java BigDecimal
    → được gán vào thuộc tính total của đối tượng đích
```

| Thuộc tính | Câu hỏi nó trả lời | Ví dụ |
|---|---|---|
| `column` | Đọc giá trị từ cột kết quả nào? | `total_amount` |
| `property` | Gán giá trị vào thuộc tính nào? | `total` |
| `javaType` | Kiểu Java của giá trị đích là gì? | `java.math.BigDecimal` |
| `jdbcType` | Loại JDBC nào được mô tả cho mapping? | `NUMERIC` |

Không dùng `column` để đặt tên thuộc tính Java, cũng không dùng `property` để chỉ tên cột vật lý một cách tùy ý. Hai phía có thể mang tên giống nhau, nhưng đó là hai vai trò riêng.

## 2. Schema và lớp đích cho ví dụ

### 2.1. Bảng invoice

```sql
CREATE TABLE invoice (
    invoice_id BIGINT PRIMARY KEY,
    buyer_label VARCHAR(150) NOT NULL,
    total_amount NUMERIC(19, 4) NOT NULL,
    due_date DATE,
    is_paid BOOLEAN
);

INSERT INTO invoice (
    invoice_id, buyer_label, total_amount, due_date, is_paid
)
VALUES (
    501, 'Công ty Minh An', 1250000.2500,
    DATE '2026-12-15', FALSE
);

INSERT INTO invoice (
    invoice_id, buyer_label, total_amount, due_date, is_paid
)
VALUES (
    502, 'Cửa hàng Bình Minh', 900000.0000,
    NULL, NULL
);
```

### 2.2. Lớp InvoiceView

```java
package example.invoices;

import java.math.BigDecimal;
import java.time.LocalDate;

public class InvoiceView {
    private Long id;
    private String customerName;
    private BigDecimal total;
    private LocalDate dueDate;
    private Boolean paid;

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public String getCustomerName() {
        return customerName;
    }

    public void setCustomerName(String customerName) {
        this.customerName = customerName;
    }

    public BigDecimal getTotal() {
        return total;
    }

    public void setTotal(BigDecimal total) {
        this.total = total;
    }

    public LocalDate getDueDate() {
        return dueDate;
    }

    public void setDueDate(LocalDate dueDate) {
        this.dueDate = dueDate;
    }

    public Boolean getPaid() {
        return paid;
    }

    public void setPaid(Boolean paid) {
        this.paid = paid;
    }
}
```

`Long` và `Boolean` là kiểu tham chiếu. `BigDecimal` phù hợp số tiền thập phân chính xác. `LocalDate` thể hiện ngày đến hạn, không mang giờ hay múi giờ.

Các thuộc tính không cố lặp lại nguyên tên cột SQL. `resultMap` sẽ mô tả quan hệ cụ thể giữa hai phía.

## 3. resultMap khai báo đủ bốn thuộc tính

Interface:

```java
package example.invoices;

import java.util.Map;
import org.apache.ibatis.annotations.Param;

public interface InvoiceMapper {
    InvoiceView findById(@Param("id") Long id);

    Map<String, Object> findAsMap(@Param("id") Long id);
}
```

Mapping cho bean:

```xml
<resultMap id="invoiceViewMap"
           type="example.invoices.InvoiceView"
           autoMapping="false">
    <id property="id"
        column="invoice_id"
        javaType="java.lang.Long"
        jdbcType="BIGINT"/>

    <result property="customerName"
            column="buyer_label"
            javaType="java.lang.String"
            jdbcType="VARCHAR"/>

    <result property="total"
            column="total_amount"
            javaType="java.math.BigDecimal"
            jdbcType="NUMERIC"/>

    <result property="dueDate"
            column="due_date"
            javaType="java.time.LocalDate"
            jdbcType="DATE"/>

    <result property="paid"
            column="is_paid"
            javaType="java.lang.Boolean"
            jdbcType="BOOLEAN"/>
</resultMap>
```

Statement sử dụng:

```xml
<select id="findById" resultMap="invoiceViewMap">
    SELECT invoice_id, buyer_label, total_amount, due_date, is_paid
    FROM invoice
    WHERE invoice_id = #{id}
</select>
```

Các khai báo XML của bài được đặt trong:

```xml
<mapper namespace="example.invoices.InvoiceMapper">
    <!-- Các resultMap và mapped statement đặt ở đây. -->
</mapper>
```

Ví dụ khai báo đầy đủ để thấy vai trò của từng thuộc tính. Trong nhiều bean đơn giản, có thể bỏ `javaType` và `jdbcType` khi MyBatis đã suy ra, chọn handler đúng từ thông tin sẵn có. Khai báo nhiều thuộc tính hơn không tự làm mapping chính xác hơn nếu các giá trị khai báo lại sai.

## 4. column: nguồn là cột của kết quả truy vấn

### 4.1. Cột kết quả không nhất thiết trùng tên vật lý

Với cấu hình thông thường `useColumnLabel=true`, MyBatis đọc theo nhãn cột do JDBC cung cấp. Ví dụ:

```sql
SELECT total_amount AS payable_total
FROM invoice;
```

Nhãn cần dùng trong mapping là:

```xml
<result property="total"
        column="payable_total"
        javaType="java.math.BigDecimal"/>
```

`total_amount` vẫn là cột nguồn trong bảng, nhưng `payable_total` là tên trong bộ kết quả. Đổi alias mà không xem lại `column` có thể làm thuộc tính không còn được điền đúng.

Nếu ứng dụng thay `useColumnLabel`, cần đối chiếu lại cách driver cung cấp tên và nhãn. Không giả định mọi môi trường đã giữ cùng một thiết lập.

### 4.2. Biểu thức cũng cần nhãn rõ ràng

```sql
SELECT SUM(total_amount) AS total_amount
FROM invoice;
```

Kết quả có thể được ánh xạ vào một thuộc tính `total` qua nhãn `total_amount`, dù đây là giá trị tổng hợp chứ không phải một ô nguyên gốc của bảng.

Do đó, cột cùng tên chưa đủ để chứng minh cùng ý nghĩa nghiệp vụ. Một mapping dùng cho một hóa đơn cụ thể không nên bị tái sử dụng tùy tiện cho một báo cáo tổng hợp chỉ vì có một nhãn giống nhau.

### 4.3. Join cần nhãn không mơ hồ

Nếu một join chọn hai cột cùng nhãn `id`, việc đọc theo nhãn có thể không lấy giá trị mong muốn. Nên chọn alias như `invoice_id`, `customer_id` rồi khai báo đúng cho từng thuộc tính hoặc đối tượng con.

`column` không phải một biểu thức SQL sẽ được chạy thêm. Điền `column="i.total_amount"` không khiến MyBatis truy vấn lại bảng alias `i`; tên phải tương ứng với thông tin cột thực sự có trong kết quả.

## 5. property: đích trong mô hình Java

### 5.1. Tên thuộc tính, không phải tên cột

```xml
<result property="customerName" column="buyer_label"/>
```

`customerName` là thuộc tính Java. Trong bean của bài, nó được thể hiện qua trường cùng tên và phương thức `setCustomerName`.

Không viết:

```xml
<!-- Sai với lớp InvoiceView của ví dụ. -->
<result property="buyer_label" column="buyer_label"/>
```

chỉ vì hai phía cùng dùng một chuỗi trông thuận tiện. Lớp Java không có thuộc tính `buyer_label` theo hợp đồng đang khai báo.

MyBatis hỗ trợ cơ chế phản chiếu và nhiều cách truy cập đối tượng, nhưng một bean có getter/setter rõ ràng giúp quan hệ gán dữ liệu dễ kiểm soát. Với mô hình bất biến hoặc constructor đặc biệt, cần cơ chế mapping tương ứng.

### 5.2. property có thể là đường dẫn

Trong một mô hình khác, nếu đối tượng có cấu trúc:

```text
InvoiceWithCustomer
    customer
        name
```

một đường dẫn như `customer.name` có thể mô tả đích lồng nhau. Khi sử dụng, các đối tượng trung gian và khả năng tạo, gán chúng phải phù hợp.

Không suy ra rằng một đường dẫn bất kỳ sẽ luôn hoạt động trên mọi lớp. Với một quan hệ cần định danh, điều kiện tồn tại hoặc tái sử dụng cấu hình con, `association` thường là cấu trúc cần được xem xét rõ ràng.

### 5.3. Với Map, property là tên entry đích

Khi kiểu đích là một map, `property="total"` chỉ key tương ứng thay vì một setter `setTotal`. Điều đó làm `javaType` trở nên hữu ích hơn nếu muốn mô tả kiểu của từng entry.

## 6. javaType: kiểu Java của giá trị được ánh xạ

### 6.1. Khác với type của resultMap

```xml
<resultMap type="example.invoices.InvoiceView" ...>
```

`type` mô tả **cả đối tượng đích**.

```xml
<result javaType="java.math.BigDecimal" .../>
```

`javaType` mô tả **giá trị của một thuộc tính**.

Không dùng `javaType="example.invoices.InvoiceView"` cho thuộc tính `total`. Cũng không đổi `type` của resultMap thành `BigDecimal` chỉ vì một trường tiền cần kiểu đó.

### 6.2. Khi nào có thể bỏ javaType?

Với bean đã biết kiểu thuộc tính, MyBatis thường có thể suy ra:

```xml
<result property="total" column="total_amount"/>
```

từ `InvoiceView.total` là `BigDecimal`.

Tương tự, `dueDate` là `LocalDate` và `paid` là `Boolean` đã có trong lớp Java. Khai báo tường minh có ích khi cần làm rõ hoặc hỗ trợ một tình huống đặc biệt, nhưng không bắt buộc chỉ vì thuộc tính có kiểu không phải `String`.

### 6.3. javaType phải phù hợp với nơi nhận

Nếu setter nhận `BigDecimal` nhưng mapping khai báo một kiểu không tương thích, handler có thể trả giá trị không gán được. Không dùng thuộc tính này để ép đối tượng bất kỳ vào một setter không phù hợp.

Nó cũng không sửa miền giá trị. Chọn `Long` không làm một cột số cực lớn tự nằm trong giới hạn 64 bit; chọn `BigDecimal` không khôi phục được độ chính xác đã mất trước đó khi dữ liệu được lưu trong một kiểu số gần đúng.

### 6.4. Tên đầy đủ và bí danh

MyBatis có các bí danh kiểu Java. Trong bài dùng tên đầy đủ để tránh nhầm lẫn.

Một điểm cần nhớ là các bí danh kiểu primitive và wrapper trong MyBatis có quy tắc riêng. Ví dụ `long` là bí danh của `java.lang.Long`, còn `_long` chỉ kiểu primitive `long`. Nếu chưa cần tận dụng bí danh, viết tên đầy đủ giúp ý định nullable dễ đọc hơn.

Đặt `javaType="java.lang.Long"` không thể biến một thuộc tính Java đã khai báo primitive thành một thuộc tính nhận được NULL. Thiết kế lớp vẫn là phần quyết định khả năng biểu diễn dữ liệu.

## 7. Map với kiểu từng entry được khai báo rõ

Nếu trả một hàng hóa đơn thành map, có thể khai báo:

```xml
<resultMap id="invoiceMapRow"
           type="java.util.HashMap"
           autoMapping="false">
    <id property="id"
        column="invoice_id"
        javaType="java.lang.Long"
        jdbcType="BIGINT"/>

    <result property="customerName"
            column="buyer_label"
            javaType="java.lang.String"
            jdbcType="VARCHAR"/>

    <result property="total"
            column="total_amount"
            javaType="java.math.BigDecimal"
            jdbcType="NUMERIC"/>

    <result property="dueDate"
            column="due_date"
            javaType="java.time.LocalDate"
            jdbcType="DATE"/>

    <result property="paid"
            column="is_paid"
            javaType="java.lang.Boolean"
            jdbcType="BOOLEAN"/>
</resultMap>

<select id="findAsMap" resultMap="invoiceMapRow">
    SELECT invoice_id, buyer_label, total_amount, due_date, is_paid
    FROM invoice
    WHERE invoice_id = #{id}
</select>
```

`Map<String, Object>` trong interface không cho MyBatis một setter có kiểu cố định cho key `"total"`. Khai báo `javaType` làm rõ giá trị cần được đọc thành `BigDecimal`; tương tự `dueDate` được đọc thành `LocalDate`.

Đây là map của một hàng. Nó không phải một map dùng giá trị `invoice_id` làm key ngoài để đánh chỉ mục nhiều hàng; tình huống đó cần một hợp đồng khác như `@MapKey` phù hợp.

Với dữ liệu NULL, sự hiện diện của entry còn chịu ảnh hưởng cấu hình như `callSettersOnNulls`. Khai báo `javaType` không tự bắt buộc map luôn chứa mọi key có giá trị NULL.

## 8. jdbcType: loại JDBC, không phải một lệnh đổi schema

### 8.1. Dùng tên của JdbcType

Ví dụ các giá trị thường gặp:

| Dữ liệu SQL | Tên JDBC thường tương ứng | Kiểu Java minh họa |
|---|---|---|
| Số nguyên lớn | `BIGINT` | `Long` |
| Chuỗi ký tự | `VARCHAR` | `String` |
| Số thập phân chính xác | `NUMERIC` hoặc `DECIMAL` theo kiểu thực tế | `BigDecimal` |
| Ngày | `DATE` | `LocalDate` |
| Boolean | `BOOLEAN` hoặc loại tương ứng của môi trường | `Boolean` |
| Dữ liệu nhị phân | `BINARY`, `VARBINARY` hoặc cơ chế LOB thích hợp | `byte[]` hay mô hình tài nguyên phù hợp |

Không điền nguyên một tên riêng như `NUMERIC(19,4)` hoặc `VARCHAR(150)` vào `jdbcType`. Precision, scale và độ dài là thông tin của schema; `jdbcType` nhận tên loại JDBC.

Tương tự, một tên kiểu đặc thù như `BYTEA` không phải tự động là một hằng `JdbcType`. Cần xem driver biểu diễn loại dữ liệu đó thế nào.

### 8.2. jdbcType tham gia chọn cách xử lý kiểu

MyBatis sử dụng thông tin Java type, JDBC type và đăng ký handler để xác định cách đọc giá trị. Trong nhiều mapping bean tiêu chuẩn, không cần khai báo `jdbcType` cho từng cột vì cơ chế sẵn có đã đủ chọn đúng handler.

Khi có handler tùy chỉnh hoặc nhiều cách xử lý cho cùng một kiểu Java, thông tin JDBC type có thể quan trọng. Cần xem chính đăng ký handler đang dùng thay vì thêm một giá trị cho có.

### 8.3. Những việc jdbcType không làm

Khai báo `jdbcType="NUMERIC"` không:

- Đổi kiểu của cột trong cơ sở dữ liệu.
- Chạy một biểu thức `CAST` thay cho SQL.
- Tự đặt precision hoặc scale của giá trị tiền.
- Biến chuỗi đã định dạng như `"1.250.000 đồng"` thành một số theo mọi quy tắc địa phương.
- Thêm ràng buộc `NOT NULL` hoặc giá trị mặc định.

Nếu SQL cần chuyển kiểu một biểu thức, phải thiết kế phép chuyển trong SQL hoặc cơ chế chuyển đổi phù hợp. Nếu nghiệp vụ cần làm tròn, phải chọn quy tắc đó riêng.

## 9. NULL ở kết quả và NULL ở tham số là hai chiều khác nhau

Trong resultMap:

```xml
<result property="dueDate"
        column="due_date"
        javaType="java.time.LocalDate"
        jdbcType="DATE"/>
```

đang mô tả **chiều đọc kết quả**.

Trong một câu insert hoặc update:

```xml
#{dueDate,jdbcType=DATE}
```

đang mô tả **chiều binding tham số**. Khi giá trị Java là NULL, driver có thể cần biết loại JDBC để thực hiện việc gán NULL thích hợp.

Khai báo `jdbcType` ở resultMap không tự chuyển sang mọi placeholder cùng tên trong một câu ghi khác. Tên thuộc tính giống nhau không tạo quan hệ cấu hình hai chiều tự động.

### NULL không được thay thế chỉ bằng khai báo kiểu

Với hóa đơn `502`, `due_date` và `is_paid` là NULL. `LocalDate` và `Boolean` có thể biểu diễn trạng thái đó.

Nếu dùng primitive `boolean` thay `Boolean`, không thể giữ trạng thái thứ ba chỉ bằng `javaType` trong XML. Giá trị mặc định Java có thể bị nhầm với dữ liệu `FALSE` thực sự.

Cũng cần biết `callSettersOnNulls` không bật theo cấu hình thông thường. Một setter không nhất thiết được gọi với NULL; nếu lớp có giá trị khởi tạo riêng, phải xét ảnh hưởng của giá trị đó. Đây là chính sách gán NULL, không phải lỗi của `column` nếu cột đã khớp.

## 10. TypeHandler là nơi thực hiện chuyển đổi

Có thể hình dung bốn thuộc tính cung cấp một phần hợp đồng cho quá trình đọc:

```text
column xác định nguồn
javaType và jdbcType hỗ trợ chọn cách đọc
TypeHandler tạo giá trị Java
property xác định nơi gán
```

Với các kiểu chuẩn của ví dụ, handler sẵn có thường đủ. Một handler tùy chỉnh phù hợp khi có quy tắc như:

- Mã trạng thái trong cột `VARCHAR` cần chuyển sang enum theo bảng mã riêng.
- Số nguyên trong cơ sở dữ liệu biểu diễn một đơn vị khác với đối tượng Java.
- Một kiểu dữ liệu riêng của driver cần cách đọc và ghi đặc biệt.

Không chỉ đổi `javaType` sang một enum rồi mặc định mọi mã nghiệp vụ trong cột sẽ tự được hiểu. Cần xác định cách handler chuyển mã, xử lý NULL và báo lỗi cho giá trị chưa biết.

Một handler được cấu hình rộng có thể ảnh hưởng nhiều mapper. Khi hành vi chỉ thuộc một cột, cần cân nhắc khai báo cục bộ bằng `typeHandler` để giữ phạm vi rõ ràng.

## 11. Quan sát kết quả tại điểm gọi mapper

Đoạn mã sau giả định `SqlSessionFactory sqlSessionFactory` đã được cấu hình, XML được đăng ký và cả hai resultMap ở trên đã đặt trong namespace của `InvoiceMapper`:

```java
try (org.apache.ibatis.session.SqlSession session =
         sqlSessionFactory.openSession()) {
    InvoiceMapper mapper = session.getMapper(InvoiceMapper.class);

    InvoiceView invoice = mapper.findById(501L);
    java.util.Map<String, Object> row = mapper.findAsMap(501L);

    if (invoice == null || row == null) {
        throw new IllegalStateException("Không tìm thấy hóa đơn mẫu");
    }

    System.out.println(invoice.getCustomerName());
    System.out.println(invoice.getTotal().getClass().getName());
    System.out.println(row.get("total").getClass().getName());
    System.out.println(row.get("dueDate").getClass().getName());
}
```

Với dữ liệu mẫu và mapping đã khai báo, `total` được đọc thành `BigDecimal`, `dueDate` thành `LocalDate`. Cần đối chiếu cả **giá trị** lẫn **kiểu**, không chỉ việc mapper không ném lỗi.

Với số thập phân, chọn tiêu chí so sánh phù hợp: `BigDecimal.equals` còn xét scale, còn `compareTo` so sánh độ lớn số học. Khai báo kiểu chính xác không tự quyết định nghiệp vụ cần tiêu chí nào.

## 12. Chẩn đoán theo đúng lớp vấn đề

| Hiện tượng | Điều cần kiểm tra trước |
|---|---|
| Một thuộc tính không có dữ liệu | SQL có chọn cột không, alias có khớp `column` không, `property` có đúng không |
| Có giá trị nhưng đi vào sai trường | Cột trùng nhãn, mapping nguồn–đích bị đảo hoặc thiếu alias rõ ràng |
| Lỗi gán giá trị vào bean | `javaType`, kiểu thuộc tính và giá trị handler trả về có tương thích không |
| Handler không được chọn như dự kiến | Kiểu Java/JDBC được khai báo và phạm vi đăng ký handler |
| NULL ở câu insert bị lỗi | `jdbcType` của placeholder và khả năng driver, không chỉ resultMap |
| Giá tiền bị mất độ chính xác | Kiểu cột, biểu thức SQL, nguồn giá trị và cách chuyển đổi, không chỉ tên mapping |
| Map nhận kiểu khác mong muốn | Có khai báo kiểu entry hoặc đang dựa hoàn toàn vào metadata JDBC không |
| XML không nhận tên loại JDBC | Giá trị có phải tên `JdbcType` hợp lệ thay vì tên SQL kèm độ dài hay không |

Không sửa một lỗi nhãn cột bằng cách thay `javaType`. Không sửa một lỗi chuyển đổi nghiệp vụ bằng cách đổi `property` sang tên khác. Xác định đúng lớp vấn đề giúp thay đổi mapper có mục tiêu.

## 13. Bài tập thực hành

Với dữ liệu và mapper của bài:

1. Đọc hóa đơn `501` thành bean và map; đối chiếu giá trị cùng kiểu của `total`, `dueDate`, `paid`.
2. Bỏ `javaType` khỏi các mapping bean chuẩn và giải thích thông tin nào trong lớp Java giúp suy ra kiểu.
3. Đọc hóa đơn `502` và phân biệt cột NULL với lỗi không tìm thấy alias.
4. Đổi `total_amount AS payable_total` trong một truy vấn, cập nhật `column` tương ứng rồi đối chiếu kết quả.
5. Xác định vì sao `jdbcType="NUMERIC(19,4)"` không phải cách khai báo precision và scale trong resultMap.
6. Thiết kế một trường trạng thái có mã riêng và chỉ ra phần nào thuộc `column`/`property`, phần nào thuộc quy tắc `TypeHandler`.

Một mapping rõ ràng phải trả lời được: nguồn cột nào, đích thuộc tính nào, kiểu Java gì và cách đọc JDBC nào phù hợp. Khi cần bổ sung chuyển đổi đặc biệt, hãy làm rõ quy tắc tại handler hoặc SQL thay vì để bốn thuộc tính này mang những trách nhiệm mà chúng không thực hiện.