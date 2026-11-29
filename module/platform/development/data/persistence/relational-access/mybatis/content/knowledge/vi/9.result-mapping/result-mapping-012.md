# Kiểm chứng hình dạng kết quả khi SQL hoặc mô hình Java thay đổi

Một câu SQL vẫn chạy được chưa chứng minh Mapper còn trả đúng dữ liệu sau khi thay đổi. Đổi alias có thể khiến một thuộc tính giữ `null`; thêm join có thể nhân số dòng; đổi `Long` thành `long` có thể che trạng thái thiếu dữ liệu; đổi tên thuộc tính Java có thể làm hợp đồng ánh xạ lệch đi mà trình biên dịch không phát hiện.

Bài này thuộc chương **Ánh xạ kết quả** của module **MYBATIS**. Trong cách làm chủ động viết SQL, chúng ta cần kiểm chứng đồng thời projection SQL, `resultType` hoặc `resultMap`, kiểu trả về Mapper và ý nghĩa của đối tượng Java. Bài học trình bày cách mô tả hợp đồng kết quả, chọn dữ liệu kiểm thử và phát hiện cả lỗi rõ ràng lẫn sai lệch âm thầm.

## 1. Hình dạng kết quả gồm những gì?

“Hình dạng” không chỉ là tên một lớp Java. Với một truy vấn, hãy xét các chiều sau:

| Chiều cần kiểm chứng | Câu hỏi |
| --- | --- |
| Nhãn cột | SQL trả những nhãn nào để MyBatis ánh xạ? |
| Kiểu dữ liệu | Mỗi giá trị đi vào kiểu Java nào, có chuyển đổi được không? |
| Khả năng `NULL` | Cột nào có thể không có giá trị trong projection thực tế? |
| Số lượng | Có một kết quả, nhiều kết quả hay không có kết quả? |
| Định danh | Điều gì phân biệt hai đối tượng hoặc gộp nhiều hàng join? |
| Cấu trúc | Kết quả phẳng, đối tượng lồng nhau hay collection con? |
| Thứ tự | Có thứ tự được SQL bảo đảm và tiêu chí xử lý khi bằng nhau không? |
| Ý nghĩa | Giá trị đã ánh xạ có đúng đại lượng nghiệp vụ cần dùng không? |

Ví dụ, thuộc tính `totalSpent` có kiểu `BigDecimal` và khác `null` vẫn có thể sai nếu câu SQL vô tình cộng cả đơn đã hủy. Kiểu dữ liệu đúng chưa đủ để chứng minh ý nghĩa đúng.

## 2. Hợp đồng trải qua nhiều tầng

```text
Schema và dữ liệu
        |
        v
SQL cuối cùng sau xử lý động
        |
        v
ResultSet: nhãn cột, kiểu, giá trị, số hàng
        |
        v
TypeHandler + resultType/resultMap
        |
        v
Đối tượng được ánh xạ
        |
        v
Kiểu trả về Mapper: một đối tượng, List, Map, Cursor...
        |
        v
Lớp nghiệp vụ sử dụng kết quả
```

Mỗi thay đổi cần được xem ở đúng tầng:

- Đổi tên cột trong schema: SQL có thể phải sửa, dù thuộc tính Java giữ nguyên.
- Đổi alias: ánh xạ có thể phải sửa, dù SQL vẫn hợp lệ.
- Đổi tên thuộc tính Java: `resultMap`, alias hoặc quy ước auto mapping có thể phải sửa.
- Thêm join: số hàng và giá trị tổng hợp có thể thay đổi.
- Đổi kiểu trả về Mapper: hợp đồng một kết quả hay nhiều kết quả thay đổi.
- Đổi `TypeHandler`: giá trị có thể được diễn giải khác dù nhãn cột không đổi.

Đây là lý do kiểm tra biên dịch và một lần chạy câu SQL độc lập không thay thế kiểm thử Mapper thật.

## 3. Ví dụ nền: báo cáo chi tiêu theo khách hàng

Nhu cầu: trả một dòng cho mỗi khách hàng, gồm tên hiển thị, số đơn đã thanh toán và tổng tiền của những đơn ấy. Khách hàng chưa có đơn đã thanh toán vẫn phải xuất hiện với số lượng và tổng tiền bằng không.

### 3.1. Schema và dữ liệu phân biệt các trường hợp

```sql
CREATE TABLE customer (
    id BIGINT PRIMARY KEY,
    display_name VARCHAR(100) NOT NULL
);

CREATE TABLE purchase_order (
    id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    total_amount DECIMAL(12, 2) NOT NULL,
    status VARCHAR(20) NOT NULL,
    FOREIGN KEY (customer_id) REFERENCES customer(id)
);

INSERT INTO customer (id, display_name)
VALUES (101, 'Nguyễn Linh');

INSERT INTO customer (id, display_name)
VALUES (102, 'Trần An');

INSERT INTO customer (id, display_name)
VALUES (103, 'Lê Bình');

INSERT INTO purchase_order (id, customer_id, total_amount, status)
VALUES (1001, 101, 100.00, 'PAID');

INSERT INTO purchase_order (id, customer_id, total_amount, status)
VALUES (1002, 101, 50.00, 'PAID');

INSERT INTO purchase_order (id, customer_id, total_amount, status)
VALUES (1003, 103, 0.00, 'PAID');

INSERT INTO purchase_order (id, customer_id, total_amount, status)
VALUES (1004, 103, 500.00, 'CANCELLED');
```

Dữ liệu này cố ý có:

- Một khách hàng có hai đơn đã thanh toán.
- Một khách hàng không có đơn.
- Một khách hàng có một đơn đã thanh toán với số tiền bằng không.
- Một đơn đã hủy không được cộng vào báo cáo.

Nếu chỉ tạo một khách hàng với một đơn, nhiều lỗi join hoặc tổng hợp sẽ không lộ ra.

### 3.2. Mô hình Java

```java
package com.example.report;

import java.math.BigDecimal;

public class CustomerSpendView {
    private Long customerId;
    private String displayName;
    private Long orderCount;
    private BigDecimal totalSpent;

    public CustomerSpendView() {
    }

    public Long getCustomerId() {
        return customerId;
    }

    public void setCustomerId(Long customerId) {
        this.customerId = customerId;
    }

    public String getDisplayName() {
        return displayName;
    }

    public void setDisplayName(String displayName) {
        this.displayName = displayName;
    }

    public Long getOrderCount() {
        return orderCount;
    }

    public void setOrderCount(Long orderCount) {
        this.orderCount = orderCount;
    }

    public BigDecimal getTotalSpent() {
        return totalSpent;
    }

    public void setTotalSpent(BigDecimal totalSpent) {
        this.totalSpent = totalSpent;
    }
}
```

Dùng kiểu bao cho các thuộc tính số giúp kiểm thử nhìn thấy giá trị chưa được gán thay vì tự coi giá trị mặc định nguyên thủy là dữ liệu hợp lệ. Hợp đồng báo cáo vẫn yêu cầu chúng khác `null`.

### 3.3. Mapper và ánh xạ tường minh

```java
package com.example.report;

import java.util.List;

public interface CustomerReportMapper {
    List<CustomerSpendView> findSpendReport();
}
```

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">

<mapper namespace="com.example.report.CustomerReportMapper">
    <resultMap id="customerSpendResult"
               type="com.example.report.CustomerSpendView"
               autoMapping="false">
        <id column="customer_id" property="customerId"/>
        <result column="display_name" property="displayName"/>
        <result column="order_count" property="orderCount"/>
        <result column="total_spent" property="totalSpent"/>
    </resultMap>

    <select id="findSpendReport"
            resultMap="customerSpendResult">
        SELECT c.id AS customer_id,
               c.display_name AS display_name,
               COUNT(o.id) AS order_count,
               COALESCE(SUM(o.total_amount), 0) AS total_spent
        FROM customer c
        LEFT JOIN purchase_order o
          ON o.customer_id = c.id
         AND o.status = 'PAID'
        GROUP BY c.id, c.display_name
        ORDER BY c.id
    </select>
</mapper>
```

`autoMapping="false"` làm hợp đồng trong ví dụ dễ đọc: chỉ các ánh xạ đã khai báo được dùng. Điều này không tự chứng minh mọi cột bắt buộc luôn có trong projection; kiểm thử vẫn phải xác nhận giá trị.

### 3.4. Ghi rõ hợp đồng trước khi sửa

| Thuộc tính | Nhãn SQL | Yêu cầu |
| --- | --- | --- |
| `customerId` | `customer_id` | Không null, duy nhất trong danh sách |
| `displayName` | `display_name` | Tên đúng khách hàng, không null theo dữ liệu hiện tại |
| `orderCount` | `order_count` | Số đơn `PAID`; bằng không khi chưa có đơn phù hợp |
| `totalSpent` | `total_spent` | Tổng tiền đơn `PAID`; bằng không khi không có giá trị để cộng |

Danh sách ngoài phải có ba phần tử theo thứ tự ID trong dữ liệu mẫu. Cùng tổng tiền bằng không nhưng khách hàng `102` có `orderCount = 0`, còn khách hàng `103` có `orderCount = 1`.

## 4. Kiểm thử Mapper bằng các giá trị phân biệt được lỗi

Phần xác nhận JUnit có thể viết như sau, giả định fixture đã được nạp và `mapper` là Mapper thật:

```java
List<CustomerSpendView> rows = mapper.findSpendReport();

assertEquals(3, rows.size());
assertEquals(
    List.of(101L, 102L, 103L),
    rows.stream()
        .map(CustomerSpendView::getCustomerId)
        .toList()
);

Map<Long, CustomerSpendView> byId = rows.stream()
    .collect(Collectors.toMap(
        CustomerSpendView::getCustomerId,
        Function.identity()
    ));

CustomerSpendView linh = byId.get(101L);
assertNotNull(linh);
assertEquals("Nguyễn Linh", linh.getDisplayName());
assertEquals(Long.valueOf(2L), linh.getOrderCount());
assertNotNull(linh.getTotalSpent());
assertEquals(0, new BigDecimal("150.00").compareTo(linh.getTotalSpent()));

CustomerSpendView an = byId.get(102L);
assertNotNull(an);
assertEquals(Long.valueOf(0L), an.getOrderCount());
assertNotNull(an.getTotalSpent());
assertEquals(0, BigDecimal.ZERO.compareTo(an.getTotalSpent()));

CustomerSpendView binh = byId.get(103L);
assertNotNull(binh);
assertEquals(Long.valueOf(1L), binh.getOrderCount());
assertNotNull(binh.getTotalSpent());
assertEquals(0, BigDecimal.ZERO.compareTo(binh.getTotalSpent()));
```

Đoạn kiểm tra dùng `java.util`, `java.util.stream.Collectors`, `java.util.function.Function`, `BigDecimal` và các assertion của JUnit. `Stream.toList()` cần Java hỗ trợ; trên phiên bản cũ hơn có thể thu thập bằng `Collectors.toList()`.

Các xác nhận có mục đích cụ thể:

- Kích thước danh sách phát hiện mất hoặc nhân bản khách hàng.
- Danh sách ID phát hiện sai thứ tự khi thứ tự là hợp đồng.
- `Collectors.toMap` không có hàm gộp giúp làm lộ ID trùng ngoài ý định.
- Tên hiển thị phát hiện lệch alias hoặc thuộc tính.
- Số đơn và tổng tiền phát hiện lỗi logic join, lọc và tổng hợp.
- `compareTo` kiểm tra giá trị số tiền mà không phụ thuộc khác biệt scale không liên quan tới hợp đồng này.

Không chỉ kiểm tra `rows != null`. Điều đó gần như không nói gì về việc các cột đã được ánh xạ đúng.

## 5. Khi SQL đổi alias hoặc danh sách cột

### 5.1. Đổi nhãn nhưng quên cập nhật mapping

Giả sử sửa:

```sql
c.display_name AS display_name
```

thành:

```sql
c.display_name AS customer_name
```

nhưng giữ nguyên:

```xml
<result column="display_name" property="displayName"/>
```

SQL có thể vẫn chạy. Tuy nhiên, nhãn mà mapping chờ đã không còn trong projection. Thuộc tính `displayName` có thể không được gán như trước.

Chọn một trong hai hướng có chủ đích:

- Giữ nhãn cũ để duy trì hợp đồng ánh xạ.
- Cập nhật mapping và các kiểm thử liên quan theo nhãn mới.

Không suy ra rằng vì tên cột thật trong bảng chưa đổi nên alias không ảnh hưởng MyBatis. Mapping thường làm việc với nhãn cột do truy vấn trả thông qua JDBC.

### 5.2. Bỏ một cột khỏi projection

Xóa `order_count` trong SQL không tự xóa `orderCount` khỏi Java. Với một số đường ánh xạ, thuộc tính có thể giữ `null` hoặc mặc định thay vì lập tức tạo lỗi dễ thấy.

Nếu cột không còn là một phần của hợp đồng, hãy thay đổi rõ kiểu đích và nơi sử dụng. Nếu cột vẫn cần, kiểm thử giá trị bắt buộc phải phát hiện việc nó bị mất.

### 5.3. Thêm một cột

Thêm cột có thể không ảnh hưởng một `resultMap` tường minh đang tắt auto mapping. Nhưng trong auto mapping hoặc kết quả Map, cột mới có thể trở thành dữ liệu mới phía Java hoặc gây cảnh báo cột không biết.

Đây là một lý do nên dùng projection cụ thể thay cho `SELECT *` trong các Mapper có hợp đồng ổn định.

## 6. Khi thay đổi JavaBean, constructor hoặc kiểu thuộc tính

### 6.1. Đổi tên thuộc tính

Nếu `displayName` đổi thành `name`, ánh xạ sau không tự cập nhật theo refactor Java:

```xml
property="displayName"
```

Một công cụ refactor có thể không hiểu toàn bộ quan hệ giữa XML, annotation, SQL alias và mô hình Java. Hãy kiểm tra statement tương ứng và chạy kiểm thử Mapper.

Với auto mapping, đổi tên Java còn có thể phá quy ước giữa `display_name` và `displayName`. Bật `mapUnderscoreToCamelCase` không làm `display_name` tự tương ứng với mọi tên có nghĩa giống nhau.

### 6.2. Đổi kiểu dữ liệu

Những thay đổi như:

```text
Long -> Integer
BigDecimal -> double
String -> enum
LocalDateTime -> kiểu thời gian khác
```

đều có thể thay đổi miền giá trị, độ chính xác hoặc cách diễn giải dữ liệu.

Một vài giá trị nhỏ có thể khiến thay đổi `Long -> Integer` trông an toàn dù dữ liệu thực tế lớn hơn giới hạn. Một số tiền đơn giản có thể không làm lộ vấn đề độ chính xác khi đổi `BigDecimal` sang số thực nhị phân.

Hãy thêm dữ liệu biên có ý nghĩa và kiểm chứng trên kiểu cột thực tế. Khi dùng enum với mã lưu trong cơ sở dữ liệu, cần xác định `TypeHandler` phù hợp; không mặc định mã như `P` tự tương ứng với tên enum `PAID`.

### 6.3. Đổi wrapper thành primitive

Đổi `Long orderCount` thành `long orderCount` làm mất khả năng biểu diễn trạng thái chưa được gán. Một lỗi mapping có thể bị che bằng giá trị mặc định `0`.

Hãy kiểm thử dữ liệu mà kết quả phải khác không. Với ví dụ nền, khách hàng `101` phải có `orderCount = 2`; chỉ kiểm tra khách hàng không có đơn sẽ không phát hiện được lỗi khiến trường luôn bằng không.

### 6.4. Đổi sang kiểu bất biến hoặc record

Khi bỏ setter và chuyển sang constructor, cần kiểm tra cách MyBatis chọn constructor và truyền đối số. Thứ tự cột, kiểu đối số, tên đối số hoặc ánh xạ constructor tường minh có thể trở thành phần quan trọng của hợp đồng.

Không cho rằng SQL giữ nguyên là đủ để một lớp Java có cách khởi tạo hoàn toàn khác vẫn nhận dữ liệu đúng.

## 7. Khi thay đổi join, tổng hợp hoặc số lượng kết quả

### 7.1. Đưa điều kiện từ `ON` xuống `WHERE`

Truy vấn nền đặt điều kiện đơn đã thanh toán trong `ON`:

```sql
LEFT JOIN purchase_order o
  ON o.customer_id = c.id
 AND o.status = 'PAID'
```

Nếu sửa thành:

```sql
LEFT JOIN purchase_order o
  ON o.customer_id = c.id
WHERE o.status = 'PAID'
```

thì các hàng phía đơn không tồn tại có giá trị `NULL` và không thỏa điều kiện `WHERE`. Khách hàng chưa có đơn phù hợp có thể biến mất khỏi báo cáo.

Mapping không báo lỗi vì những hàng còn lại vẫn có đủ cột và kiểu dữ liệu. Kiểm thử phải có khách hàng không có đơn để phát hiện thay đổi ý nghĩa này.

### 7.2. Đổi `COUNT(o.id)` thành `COUNT(*)`

Với `LEFT JOIN`, một khách hàng không có đơn vẫn tạo hàng phía khách hàng. `COUNT(*)` có thể đếm hàng đó thay vì đếm các ID đơn thực sự tồn tại.

Ca khách hàng `102` phải có `orderCount = 0` giúp bắt được lỗi này. Cùng nhãn `order_count` và cùng kiểu `Long` không có nghĩa đại lượng vẫn đúng.

### 7.3. Thêm một join một-nhiều khác

Một khách hàng có nhiều đơn và nhiều nhãn có thể làm các hàng nhân lên khi join đồng thời. Tổng tiền hoặc số đơn có thể tăng mà JavaBean vẫn được ánh xạ hoàn hảo.

Không thêm `DISTINCT` một cách máy móc để che vấn đề. Phải xác định đơn vị tổng hợp, vị trí tổng hợp và quan hệ giữa các bảng. Ví dụ, `SUM(DISTINCT amount)` có thể sai khi hai đơn khác nhau có cùng số tiền.

### 7.4. Đổi hợp đồng một đối tượng thành nhiều đối tượng

`resultType` mô tả kiểu một kết quả; kiểu trả về Mapper quyết định cách nhận một hay nhiều kết quả.

```java
CustomerSpendView findOneReport();
List<CustomerSpendView> findSpendReport();
```

Phương thức trả một đối tượng không tự giới hạn câu SQL. Nếu số kết quả tăng lên, MyBatis thuần có thể ném `TooManyResultsException` thay vì tự chọn dòng đầu.

## 8. Khi thay đổi cấu trúc lồng nhau

Với `association` hoặc `collection`, kiểm thử còn cần xác nhận số đối tượng gốc, số phần tử con và mối quan hệ giữa chúng.

Ví dụ yêu cầu:

```text
Khách hàng A
├── Đơn 1
└── Đơn 2

Khách hàng B
└── Không có đơn
```

Nên kiểm tra:

- Chỉ có một đối tượng gốc cho A.
- Danh sách đơn của A có đúng hai phần tử với đúng ID.
- B vẫn xuất hiện khi hợp đồng yêu cầu.
- Không có một đơn giả chỉ gồm các thuộc tính `null`.
- Các hàng có ID giống nhau hoặc khác nhau được gộp đúng theo định danh.

Đổi alias của cột ID trong một `resultMap` lồng nhau có thể tác động tới cách MyBatis nhận diện và gộp đối tượng, không chỉ làm mất một giá trị hiển thị.

Nếu thêm phân trang, cần kiểm tra rằng giới hạn áp vào đúng đơn vị nghiệp vụ. Giới hạn trực tiếp số hàng join có thể cắt dở collection con hoặc làm một trang có ít đối tượng gốc hơn dự kiến. Một thiết kế thường cần chọn tập đối tượng gốc trước rồi mới lấy các quan hệ cần thiết.

## 9. Kiểu Map, `@MapKey` và thứ tự cũng cần hợp đồng

### 9.1. Map của một hàng

Với `Map<String, Object>`, đổi alias có thể đổi key mà phía sử dụng đang đọc. Mã `row.get("display_name")` không được trình biên dịch kiểm tra tên key.

Kiểm thử nên xét cả key hiện diện và giá trị. Khi cột nullable, `get` trả `null` không tự phân biệt key không có với key có giá trị null; cần `containsKey` nếu sự hiện diện là một phần hợp đồng.

### 9.2. Map lập chỉ mục nhiều đối tượng

Với:

```java
@MapKey("customerId")
Map<Long, CustomerSpendView> indexReport();
```

thuộc tính `customerId` phải còn tồn tại và mỗi key phải phù hợp mục đích lập chỉ mục. Nếu SQL thay đổi làm xuất hiện nhiều kết quả cùng key, một Map thông thường không giữ nhiều giá trị độc lập cho cùng key; các giá trị có thể ghi đè nhau.

Kiểm tra số key và mối liên hệ giữa key với đối tượng, không chỉ kiểm tra Map khác rỗng.

### 9.3. Thứ tự

Không có `ORDER BY` thì một lần chạy trả theo ID tăng dần không phải cam kết cho các lần sau.

Nếu đổi sắp xếp từ ID sang tổng tiền, hãy đặt tiêu chí phụ để xử lý bằng nhau nếu nghiệp vụ cần kết quả ổn định:

```sql
ORDER BY total_spent DESC, customer_id ASC
```

Một kiểm thử thứ tự cần có dữ liệu bằng nhau ở tiêu chí chính. Dữ liệu mọi giá trị khác nhau không kiểm tra được cách xử lý trường hợp hòa.

## 10. SQL động: kiểm tra các nhánh tạo projection thực tế

Một Mapper có thể không chỉ có một câu SQL cuối cùng. `<if>`, `<choose>`, `<foreach>` và tham số lọc tạo ra nhiều nhánh.

Các nhánh đáng kiểm tra gồm:

- Không có bộ lọc tùy chọn.
- Có bộ lọc với giá trị thường.
- Boolean `false` hoặc số `0` vẫn là dữ liệu hợp lệ.
- Tham số nullable theo đúng hợp đồng.
- Danh sách đầu vào rỗng, một phần tử và nhiều phần tử.
- Một nhánh join thêm bảng hoặc đổi biểu thức tổng hợp.

Nên giữ projection của một DTO ổn định giữa các nhánh khi có thể. Nếu nhánh này trả `order_count`, nhánh khác không trả mà vẫn dùng cùng DTO, các thuộc tính mặc định có thể che phần hợp đồng bị thiếu.

Không cần thử mọi tổ hợp vô nghĩa. Hãy chọn những nhánh thực sự làm thay đổi điều kiện, join, projection hoặc khả năng trả `NULL`.

## 11. Setting chẩn đoán giúp được gì và không giúp được gì?

Một cấu hình liên quan tới auto mapping là:

```xml
<setting name="autoMappingUnknownColumnBehavior" value="FAILING"/>
```

Nó có thể làm lộ cột hoặc thuộc tính không ánh xạ được trong quá trình auto mapping. Các giá trị gồm `NONE`, `WARNING`, `FAILING`.

Nhưng setting này không chứng minh:

- Tất cả thuộc tính bắt buộc đều xuất hiện trong projection.
- Giá trị tổng hợp có đúng ý nghĩa.
- Số hàng có đúng hợp đồng.
- Một quan hệ con có đủ phần tử.
- Thứ tự có ổn định.

Nó cũng không thay thế kiểm thử đối với một `resultMap` đang chủ động tắt auto mapping như ví dụ nền.

Tương tự, `mapUnderscoreToCamelCase` hỗ trợ quy ước tên nhưng không tự hiểu việc đổi `displayName` thành `name`. `callSettersOnNulls` điều khiển gán null, không phát hiện hộ mọi cột bị mất. Cần hiểu setting đang bảo vệ khía cạnh nào thay vì xem một chế độ nghiêm ngặt là bảo đảm toàn bộ kết quả.

## 12. Kiểm tra metadata khi cần xác nhận projection

Trong một số thay đổi nhạy cảm, có thể kiểm tra nhãn cột thực tế do JDBC trả. Nên lấy SQL từ statement đang dùng thay vì chép một bản SQL riêng vào kiểm thử rồi để hai bản khác nhau.

Với statement nền không có tham số:

```java
MappedStatement statement = sqlSessionFactory
    .getConfiguration()
    .getMappedStatement(
        "com.example.report.CustomerReportMapper.findSpendReport"
    );

String sql = statement.getBoundSql(null).getSql();

try (Connection connection = dataSource.getConnection();
     PreparedStatement query = connection.prepareStatement(sql);
     ResultSet resultSet = query.executeQuery()) {

    ResultSetMetaData metadata = resultSet.getMetaData();
    List<String> labels = new ArrayList<>();

    for (int column = 1; column <= metadata.getColumnCount(); column++) {
        labels.add(
            metadata.getColumnLabel(column).toLowerCase(Locale.ROOT)
        );
    }

    assertEquals(4, labels.size());
    assertEquals(
        Set.of("customer_id", "display_name", "order_count", "total_spent"),
        new HashSet<>(labels)
    );
}
```

Đoạn này cần các lớp JDBC, collection, `MappedStatement` và assertion của kiểm thử. Nó giả định DataSource là nguồn mà factory thực sự sử dụng và statement không có dấu `?` cần bind.

Với statement có tham số, không chỉ lấy chuỗi SQL rồi bỏ qua parameter mapping. Hãy dùng đường thực thi có bind tham số đúng hoặc một công cụ kiểm tra phù hợp để không kiểm thử một câu lệnh khác với ứng dụng.

Metadata có thể cho biết tên và kiểu JDBC, nhưng các biểu thức tổng hợp hoặc driver khác nhau có thể cung cấp chi tiết kiểu và nullability khác nhau. Đừng dùng một tên kiểu riêng của driver làm kỳ vọng di động cho mọi hệ quản trị nếu đó không phải hợp đồng cần bảo đảm.

Kiểm tra metadata bổ sung cho kiểm tra giá trị, không thay thế nó. Nhãn `total_spent` đúng vẫn có thể chứa một tổng tính sai.

## 13. Chọn phạm vi kiểm thử và môi trường đúng

Có ba lớp bằng chứng khác nhau:

| Cách kiểm tra | Chứng minh được | Giới hạn |
| --- | --- | --- |
| Biên dịch và kiểm tra mã | Kiểu Java và lời gọi hợp lệ trong phạm vi trình biên dịch thấy | Không chứng minh dữ liệu JDBC khớp XML |
| Kiểm thử dùng mock Mapper | Mã nghiệp vụ xử lý kết quả giả theo mong đợi | Không thực thi SQL hoặc ánh xạ thật |
| Kiểm thử tích hợp Mapper | SQL, JDBC và MyBatis tạo kết quả thực tế | Cần dữ liệu và môi trường đại diện |

Cơ sở dữ liệu trong bộ nhớ có ích cho phản hồi nhanh, nhưng không mặc định đại diện đầy đủ cho hệ quản trị triển khai. Kiểu của biểu thức SQL, boolean, thời gian, chữ hoa/thường của alias và những cú pháp riêng có thể khác.

Khi thay đổi liên quan tới các điểm này, nên chạy kiểm thử trên hệ quản trị đích với driver phù hợp. Ghi nhận phiên bản và cấu hình có ảnh hưởng thay vì chỉ ghi “đã chạy trên máy tôi”.

Nếu ứng dụng có nhiều DataSource, hãy bảo đảm kiểm thử đúng Mapper và đúng `SqlSessionFactory`. Một factory bật chuyển snake case không đại diện cho factory khác chưa bật.

## 14. Một quy trình thay đổi có thể áp dụng hằng ngày

### Bước 1: Viết ngắn hợp đồng đang cần giữ

Nêu rõ kiểu phần tử, collection ngoài, cột bắt buộc, nullability, số lượng và ý nghĩa các giá trị. Với báo cáo nền: một dòng cho mỗi khách hàng, chỉ cộng đơn `PAID`, giữ khách chưa có đơn.

### Bước 2: Xác định những tầng bị thay đổi

Đổi alias, schema, JavaBean, constructor, TypeHandler, join hay kiểu trả về? Tìm và cập nhật các khai báo có quan hệ trực tiếp với thay đổi đó.

### Bước 3: Chọn fixture có khả năng làm lộ lỗi

Một-nhiều, không có quan hệ con, `NULL`, số không, giá trị bằng nhau khi sắp xếp và dữ liệu bị loại bởi điều kiện là những tình huống thường có giá trị.

### Bước 4: Chạy statement thật qua Mapper

Xác nhận dữ liệu và hình dạng, không chỉ việc không ném exception. Nếu vấn đề nằm ở driver hoặc projection, thêm phép kiểm tra JDBC có mục tiêu.

### Bước 5: Xác nhận hợp đồng ở nơi sử dụng

Nếu đổi ý nghĩa `totalSpent`, nơi tính toán tiếp theo cần được kiểm tra. Nếu đổi kiểu DTO trả API, hợp đồng JSON hoặc tài liệu API là một tầng riêng cần được quản lý theo phạm vi thay đổi.

### Bước 6: Giữ những kiểm thử bảo vệ ý nghĩa

Không cần lặp lại cùng một kiểm tra cho từng dòng giống nhau. Giữ các ca phân biệt được những lỗi mà thay đổi SQL hoặc mô hình có thể gây ra.

## 15. Những kiểm thử dễ tạo cảm giác an toàn giả

| Kiểm thử yếu | Vì sao chưa đủ? | Cách tăng giá trị |
| --- | --- | --- |
| Chỉ kiểm tra danh sách khác `null` | Không xác nhận trường hoặc số lượng | Kiểm tra ID, số phần tử và giá trị đại diện |
| Chỉ có một hàng dữ liệu | Không phát hiện nhân bản, gộp sai hoặc thứ tự | Có một-nhiều và nhiều đối tượng gốc |
| Chỉ có giá trị khác `NULL` | Không phát hiện mất nullability | Thêm dữ liệu nullable và LEFT JOIN vắng phía con |
| Tất cả tổng đều khác không | Không kiểm tra hợp đồng rỗng và số không thật | Có trường hợp không có dòng và có dòng bằng không |
| Kỳ vọng sinh từ chính SQL đang kiểm tra | Có thể sao chép cùng một lỗi | Tính kỳ vọng từ fixture nhỏ và quy tắc nghiệp vụ |
| Snapshot lớn toàn đối tượng | Khó đọc sự thay đổi có ý nghĩa | Kiểm tra những giá trị và quan hệ quan trọng |
| Chỉ chạy với mock | Không chạm tới JDBC và mapping | Thêm kiểm thử tích hợp cho statement liên quan |

Một kiểm thử có vài xác nhận đúng trọng tâm thường hữu ích hơn một ảnh chụp khổng lồ nhưng không ai đánh giá được tại sao thay đổi là đúng.

## 16. Bài thực hành

Dùng báo cáo chi tiêu trong ví dụ và lần lượt thử các thay đổi sau, mỗi lần xác định điều gì trong hợp đồng bị ảnh hưởng:

1. Đổi alias `display_name` thành `customer_name` nhưng chưa sửa `resultMap`.
2. Đổi `COUNT(o.id)` thành `COUNT(*)`.
3. Chuyển điều kiện `o.status = 'PAID'` từ `ON` xuống `WHERE`.
4. Đổi tên Java `displayName` thành `name` và cập nhật mapping có chủ đích.
5. Đổi cách sắp xếp sang tổng tiền giảm dần, thêm tiêu chí phụ và dữ liệu hòa.
6. Thêm một DTO chỉ lấy một phần projection, xác định rõ cột nào còn thuộc hợp đồng.

Với mỗi thay đổi, nêu một kiểm thử sẽ thất bại nếu hợp đồng bị phá và giải thích vì sao. Bài đạt yêu cầu khi bạn phát hiện được cả lỗi “SQL không chạy” lẫn lỗi “SQL chạy nhưng kết quả sai ý nghĩa”.

## 17. Các điểm cần ghi nhớ

- Hình dạng kết quả bao gồm nhãn cột, kiểu, `NULL`, số lượng, định danh, cấu trúc và thứ tự.
- SQL hợp lệ không đồng nghĩa mapping còn đúng; Java biên dịch được cũng không đồng nghĩa XML đã được cập nhật.
- Kiểm thử Mapper thật cần dữ liệu phân biệt một-nhiều, không có dữ liệu, số không và điều kiện loại trừ.
- Setting chẩn đoán chỉ bảo vệ một phần cơ chế, không chứng minh toàn bộ hợp đồng.
- Khi đổi join hoặc tổng hợp, phải kiểm tra ý nghĩa số liệu cùng với hình dạng đối tượng.
- Với kiểu và hành vi đặc thù, kiểm chứng trên hệ quản trị và driver đại diện cho môi trường triển khai.
- Hãy giữ các kiểm thử thể hiện hợp đồng mà người đọc có thể giải thích được từ fixture và nhu cầu nghiệp vụ.