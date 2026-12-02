# Sử dụng bí danh cột để thể hiện hợp đồng kết quả

Trong MYBATIS, ứng dụng chủ động viết SQL và khai báo cách đưa kết quả truy vấn về đối tượng Java. Giữa hai phía đó có một hợp đồng: câu SQL trả về những dữ liệu nào, dưới những tên nào và các tên ấy được ánh xạ vào thuộc tính nào. Bí danh cột, thường viết bằng `AS`, giúp thể hiện hợp đồng này ngay trong danh sách `SELECT`.

Bài học thuộc chương **Ánh xạ kết quả**, tập trung vào cách đặt bí danh có ý nghĩa, tránh tên trùng khi join và giữ quan hệ giữa SQL với DTO/resultMap rõ ràng. Đây là nền tảng để tiếp tục dùng Mapper, SqlSession, truy vấn động và tích hợp Spring Boot mà vẫn kiểm soát hình dạng dữ liệu trả về.

## 1. Mục tiêu

Sau bài học, bạn có thể:

- Phân biệt tên cột vật lý, bí danh bảng, nhãn cột kết quả và thuộc tính Java.
- Dùng bí danh để mô tả vai trò nghiệp vụ của dữ liệu.
- Ánh xạ kết quả bằng `resultMap` hoặc ánh xạ tự động có quy ước rõ ràng.
- Tránh nhãn cột trùng trong phép join.
- Nhận biết thay đổi nào giữ hợp đồng kết quả và thay đổi nào làm nó bị phá vỡ.
- Kiểm chứng cả nhãn, kiểu, giá trị và khả năng `NULL` của dữ liệu trả về.

## 2. Bí danh cột là tên của dữ liệu trong kết quả

Xét câu truy vấn:

```sql
SELECT
    c.full_name AS buyer_display_name
FROM customer c;
```

Có bốn khái niệm khác nhau:

| Thành phần | Vai trò |
| --- | --- |
| `customer` | Bảng nguồn trong cơ sở dữ liệu |
| `c` | Bí danh bảng để viết biểu thức SQL ngắn và rõ |
| `full_name` | Cột vật lý được đọc |
| `buyer_display_name` | Nhãn của cột trong tập kết quả |

Nếu DTO có thuộc tính `buyerDisplayName`, MyBatis cần một quy tắc nối nhãn `buyer_display_name` với thuộc tính đó. Có thể khai báo trực tiếp bằng `resultMap` hoặc dùng quy ước tự động phù hợp.

Bí danh không đổi tên cột trong schema. Câu truy vấn phía trên không tạo ra một cột vật lý mới tên `buyer_display_name`, cũng không làm các câu `UPDATE` tự biết phải ghi vào `full_name`.

### 2.1. Hợp đồng kết quả không chỉ có tên

Một cột kết quả cần được hiểu qua nhiều khía cạnh:

```text
buyer_display_name
    tên/nhãn: tên hiển thị của người mua
    kiểu: chuỗi
    khả năng NULL: có thể NULL nếu truy vấn không tìm được người mua
    ý nghĩa: tên của người mua, không phải tên người bán
```

Hai truy vấn cùng đặt `AS buyer_display_name` nhưng một truy vấn đọc tên người mua, truy vấn kia đọc tên người bán vẫn có hợp đồng ngữ nghĩa khác nhau. Bí danh giúp công bố ý định; tính đúng của biểu thức nguồn vẫn là trách nhiệm của người viết SQL.

## 3. Vì sao không chỉ dùng tên cột gốc?

### 3.1. Cùng một tên có nhiều vai trò

Bảng đơn hàng và bảng khách hàng có thể cùng có `id`, `status`, `created_at`. Câu truy vấn:

```sql
SELECT
    po.id,
    po.status,
    c.id,
    c.status
FROM purchase_order po
JOIN customer c
    ON c.id = po.buyer_id;
```

không có tên cột nguồn mơ hồ vì đã ghi tiền tố bảng. Tuy nhiên, các nhãn kết quả vẫn có thể là `id`, `status`, `id`, `status`.

Bí danh bảng giải quyết câu hỏi **đọc từ bảng nào**; bí danh cột giải quyết câu hỏi **dữ liệu trả về mang vai trò gì**:

```sql
SELECT
    po.id AS order_id,
    po.status AS order_status,
    c.id AS buyer_id,
    c.status AS buyer_status
FROM purchase_order po
JOIN customer c
    ON c.id = po.buyer_id;
```

Không trông chờ MyBatis tự suy ra vai trò của hai cột tên `id` từ thứ tự chúng xuất hiện. Truy cập kết quả bằng nhãn trùng không tạo ra một hợp đồng ánh xạ nên dựa vào.

### 3.2. Biểu thức không có tên phù hợp với Java

Các biểu thức như:

```sql
COALESCE(po.total_amount, 0)
```

cần một nhãn ổn định nếu được đưa vào DTO:

```sql
COALESCE(po.total_amount, 0) AS normalized_total
```

Nếu không đặt alias, tên mà JDBC metadata cung cấp cho biểu thức có thể khó đọc hoặc phụ thuộc cơ sở dữ liệu. Không nên dùng nguyên chuỗi biểu thức làm tên hợp đồng ở phía Java.

### 3.3. Tên vật lý và tên dùng trong một use case khác nhau

Cột `customer.full_name` có thể đóng vai trò `buyer_display_name` trong màn hình đơn hàng, nhưng là `recipient_name` trong một màn hình giao nhận khác nếu mô hình nghiệp vụ thực sự sử dụng nó theo vai trò đó.

Một alias có nghĩa theo use case giúp DTO phản ánh dữ liệu mà màn hình hoặc dịch vụ đang cần. Nó không buộc toàn bộ dự án dùng chung một tên quá tổng quát như `name`.

## 4. Ví dụ hoàn chỉnh: hợp đồng kết quả của đơn hàng

### 4.1. Schema minh họa

```sql
CREATE TABLE customer (
    id BIGINT PRIMARY KEY,
    full_name VARCHAR(120) NOT NULL
);

CREATE TABLE purchase_order (
    id BIGINT PRIMARY KEY,
    buyer_id BIGINT,
    status VARCHAR(20) NOT NULL,
    total_amount DECIMAL(12, 2),
    FOREIGN KEY (buyer_id) REFERENCES customer(id)
);
```

Ví dụ cho phép `buyer_id` và `total_amount` là `NULL` để làm rõ cách hợp đồng kết quả biểu diễn giá trị chưa có. Schema thực tế có thể áp dụng ràng buộc khác theo nghiệp vụ.

### 4.2. DTO Java

```java
package com.example.order;

import java.math.BigDecimal;

public class OrderSummary {
    private Long orderId;
    private String orderStatus;
    private Long buyerId;
    private String buyerDisplayName;
    private BigDecimal totalAmount;

    public Long getOrderId() {
        return orderId;
    }

    public void setOrderId(Long orderId) {
        this.orderId = orderId;
    }

    public String getOrderStatus() {
        return orderStatus;
    }

    public void setOrderStatus(String orderStatus) {
        this.orderStatus = orderStatus;
    }

    public Long getBuyerId() {
        return buyerId;
    }

    public void setBuyerId(Long buyerId) {
        this.buyerId = buyerId;
    }

    public String getBuyerDisplayName() {
        return buyerDisplayName;
    }

    public void setBuyerDisplayName(String buyerDisplayName) {
        this.buyerDisplayName = buyerDisplayName;
    }

    public BigDecimal getTotalAmount() {
        return totalAmount;
    }

    public void setTotalAmount(BigDecimal totalAmount) {
        this.totalAmount = totalAmount;
    }
}
```

Dùng `Long` cho `buyerId` để thể hiện trường hợp không có người mua trong phép nối ngoài. `BigDecimal` phù hợp với giá trị tiền thập phân của ví dụ. Alias chỉ đặt tên; nó không tự chọn kiểu Java thay cho mô hình và cơ chế ánh xạ.

### 4.3. Mapper interface

```java
package com.example.order;

import org.apache.ibatis.annotations.Param;

public interface OrderMapper {
    OrderSummary findSummaryById(@Param("id") Long id);
}
```

### 4.4. Mapper XML với alias và resultMap

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
    PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
    "https://mybatis.org/dtd/mybatis-3-mapper.dtd">

<mapper namespace="com.example.order.OrderMapper">

    <resultMap id="orderSummaryMap"
               type="com.example.order.OrderSummary"
               autoMapping="false">
        <id property="orderId" column="order_id" />
        <result property="orderStatus" column="order_status" />
        <result property="buyerId" column="buyer_id" />
        <result property="buyerDisplayName" column="buyer_display_name" />
        <result property="totalAmount" column="total_amount" />
    </resultMap>

    <select id="findSummaryById" resultMap="orderSummaryMap">
        SELECT
            po.id AS order_id,
            po.status AS order_status,
            c.id AS buyer_id,
            c.full_name AS buyer_display_name,
            po.total_amount AS total_amount
        FROM purchase_order po
        LEFT JOIN customer c
            ON c.id = po.buyer_id
        WHERE po.id = #{id}
    </select>

</mapper>
```

Đọc ánh xạ theo chuỗi:

```text
purchase_order.id
    → nhãn order_id
    → resultMap column="order_id"
    → OrderSummary.orderId

customer.full_name
    → nhãn buyer_display_name
    → resultMap column="buyer_display_name"
    → OrderSummary.buyerDisplayName
```

`column` trong `resultMap` tham chiếu nhãn cột kết quả khi MyBatis sử dụng column label, không phải biểu thức `c.full_name` trong SQL. Vì vậy, không khai báo `column="c.full_name"` chỉ vì biểu thức nguồn có tiền tố bảng.

`autoMapping="false"` giúp ví dụ chỉ ánh xạ các thuộc tính đã khai báo. Nó không phải một bộ kiểm tra tự động rằng mọi cột bắt buộc đều hiện diện hoặc mọi trường đã nhận đúng giá trị; phần kiểm chứng hợp đồng vẫn cần được thực hiện.

## 5. useColumnLabel và tên JDBC cung cấp

JDBC phân biệt tên cột nguồn với nhãn cột trong kết quả. MyBatis có cấu hình `useColumnLabel` để quyết định cách lấy thông tin tên cột từ metadata.

Một fragment cấu hình thể hiện ý định dùng nhãn:

```xml
<settings>
    <setting name="useColumnLabel" value="true" />
</settings>
```

Khi thiết kế hợp đồng dựa trên `AS buyer_display_name`, hãy bảo đảm cách cấu hình và driver thực tế sử dụng nhãn như mong đợi. Không thay đổi `useColumnLabel` trên toàn dự án chỉ để sửa một Mapper mà chưa đánh giá những ánh xạ khác.

Với các vấn đề liên quan đến tên do driver trả về, có thể quan sát metadata trong một kiểm thử JDBC chẩn đoán:

```java
java.sql.ResultSetMetaData metadata = resultSet.getMetaData();

for (int index = 1; index <= metadata.getColumnCount(); index++) {
    System.out.println(
        metadata.getColumnName(index)
            + " -> "
            + metadata.getColumnLabel(index)
    );
}
```

Đoạn mã giả định `resultSet` đang mở. Nó giúp phân biệt cột nguồn và nhãn mà driver cung cấp; không thay thế phép kiểm thử qua Mapper.

## 6. Alias khi dùng ánh xạ tự động

Với một DTO phẳng, có thể chọn `resultType` thay cho `resultMap`, miễn là quy tắc ghép tên rõ ràng.

### 6.1. Alias khớp tên thuộc tính Java

```xml
<select id="findSummaryById"
        resultType="com.example.order.OrderSummary">
    SELECT
        po.id AS orderId,
        po.status AS orderStatus,
        c.id AS buyerId,
        c.full_name AS buyerDisplayName,
        po.total_amount AS totalAmount
    FROM purchase_order po
    LEFT JOIN customer c
        ON c.id = po.buyer_id
    WHERE po.id = #{id}
</select>
```

Đây là phương án thay thế cho statement cùng `id` ở ví dụ trước, không khai báo đồng thời hai statement trùng nhau trong một namespace.

Cơ sở dữ liệu có thể chuẩn hóa chữ hoa/thường của identifier không được quote; MyBatis có quy tắc ghép tên tự động của nó. Hãy kiểm tra theo cơ sở dữ liệu và driver thực tế, đặc biệt khi kết quả còn được dùng ở nơi yêu cầu chính xác cách viết khóa.

### 6.2. Alias snake_case kết hợp quy ước camelCase

Có thể giữ các alias như `order_id`, `buyer_display_name` và bật:

```xml
<settings>
    <setting name="useColumnLabel" value="true" />
    <setting name="mapUnderscoreToCamelCase" value="true" />
</settings>
```

Khi ánh xạ tự động hoạt động theo cấu hình này, tên chứa dấu gạch dưới có thể được ghép với thuộc tính camelCase tương ứng.

Cần phân biệt:

- `mapUnderscoreToCamelCase` là quy tắc ghép tên ở lớp ánh xạ.
- Alias là tên mà câu SQL công bố trong kết quả.
- Tên cột thật trong `WHERE`, `JOIN`, `INSERT`, `UPDATE` vẫn phải đúng với schema.

Nếu đã có `resultMap` khai báo `column="buyer_display_name"` và `property="buyerDisplayName"`, quan hệ đó đã tường minh; không cần dựa vào việc tự đổi dấu gạch dưới cho thuộc tính này.

### 6.3. Chọn một hợp đồng dễ lần theo

`resultType` với alias rõ phù hợp với nhiều DTO đơn giản. `resultMap` hữu ích khi tên khác nhiều, có quan hệ lồng nhau, kiểu tùy chỉnh hoặc muốn công bố rõ từng cặp cột–thuộc tính.

Đừng vừa dựa vào alias, vừa đổi cấu hình tự động, vừa thêm ánh xạ riêng một cách không nhất quán khiến người đọc không biết cơ chế nào đang quyết định kết quả.

## 7. Đặt tên alias theo vai trò, giữ nhãn duy nhất

Một tập quy ước dễ áp dụng:

| Nhu cầu | Alias có ý nghĩa | Alias nên cân nhắc lại |
| --- | --- | --- |
| Mã đơn hàng | `order_id` | `id1` |
| Mã người mua | `buyer_id` | `id2` |
| Tên người mua | `buyer_display_name` | `name` khi còn có người bán |
| Tổng tiền | `total_amount` | `value` |
| Số dòng chi tiết | `line_count` | `count` không rõ đếm gì |

### 7.1. Cùng một bảng, hai vai trò

Một đơn hàng có thể tham chiếu cùng bảng `customer` qua vai trò người mua và người nhận:

```sql
SELECT
    po.id AS order_id,
    buyer.id AS buyer_id,
    buyer.full_name AS buyer_display_name,
    recipient.id AS recipient_id,
    recipient.full_name AS recipient_display_name
FROM purchase_order po
LEFT JOIN customer buyer
    ON buyer.id = po.buyer_id
LEFT JOIN customer recipient
    ON recipient.id = po.recipient_id;
```

Ví dụ mở rộng giả định schema có cột `recipient_id`. Alias bảng thể hiện nguồn theo vai trò; alias cột giữ vai trò ấy trong kết quả để DTO không bị nhầm người.

### 7.2. Tránh từ khóa và cách quote khó di chuyển

Ưu tiên những tên rõ, ít phụ thuộc quy tắc quote identifier của một hệ quản trị, chẳng hạn `order_id` thay vì một tên dễ xung đột như `order`.

Nếu cần quote alias, dùng cú pháp mà cơ sở dữ liệu đang dùng hỗ trợ. Không xem dấu nháy đơn dành cho chuỗi là một quy ước quote identifier có thể dùng giống nhau ở mọi hệ quản trị.

### 7.3. Không alias trùng ngay trong cùng phép chiếu

```sql
SELECT
    buyer.id AS person_id,
    recipient.id AS person_id
```

Hai nhãn giống nhau vẫn gây nhập nhằng dù đã có `AS`. Alias cần duy nhất trong phạm vi hợp đồng kết quả đang ánh xạ, trừ khi có một thiết kế đặc thù đã xử lý rõ bằng cơ chế khác.

## 8. Alias cho biểu thức và phép tổng hợp

### 8.1. Đặt tên thể hiện ý nghĩa sau biến đổi

```sql
SELECT
    po.id AS order_id,
    COALESCE(po.total_amount, 0) AS normalized_total
FROM purchase_order po;
```

`normalized_total` thể hiện đây là giá trị đã áp dụng quy tắc thay `NULL` bằng `0`. Nếu tiếp tục đặt là `total_amount`, cần bảo đảm phía sử dụng hiểu hợp đồng đã thay đổi từ “có thể chưa có tổng tiền” thành “luôn có số, dùng 0 khi thiếu”.

`COALESCE` không phải trang trí cho tên cột: nó thay đổi giá trị và khả năng `NULL` của kết quả. Chỉ dùng khi quy tắc này đúng với nghiệp vụ.

### 8.2. Phân biệt loại số đếm

Với bảng `order_line` có khóa `id` và khóa ngoại `order_id`, một truy vấn thống kê có thể là:

```sql
SELECT
    po.id AS order_id,
    COUNT(ol.id) AS line_count
FROM purchase_order po
LEFT JOIN order_line ol
    ON ol.order_id = po.id
GROUP BY po.id;
```

`line_count` đếm các dòng chi tiết có `ol.id` không null. Trong phép nối ngoài này, dùng `COUNT(*)` sẽ đếm cả dòng kết quả phía đơn hàng khi không có chi tiết phù hợp, nên không có cùng ý nghĩa.

DTO thống kê nên có thuộc tính và kiểu phù hợp cho số đếm, chẳng hạn `Long lineCount`, với ánh xạ được kiểm tra trên môi trường sử dụng. Alias không tự làm hai biểu thức tổng hợp trở nên tương đương.

### 8.3. Alias không sửa số dòng của truy vấn

Join trực tiếp một đơn hàng với nhiều dòng chi tiết có thể trả nhiều dòng cho một đơn hàng. Đặt `AS order_id` không làm kết quả tự có đúng một dòng cho mỗi đơn hàng.

Hợp đồng kết quả phải xét cả số lượng và ý nghĩa các dòng. Nếu DTO là một bản tóm tắt mỗi đơn hàng, cần truy vấn tổng hợp hoặc một thiết kế ánh xạ quan hệ phù hợp, không chỉ đổi tên cột.

## 9. Alias có phạm vi sử dụng trong SQL

Không mặc định alias của danh sách `SELECT` có thể được dùng ở mọi mệnh đề trong cùng truy vấn.

Ví dụ sau không phải một cách viết có thể dựa vào trên mọi cơ sở dữ liệu:

```sql
SELECT
    COALESCE(total_amount, 0) AS normalized_total
FROM purchase_order
WHERE normalized_total > 0;
```

Trong nhiều hệ quản trị, `WHERE` ở cùng cấp truy vấn không tham chiếu được alias vừa khai báo trong `SELECT`. Có thể viết lại biểu thức:

```sql
SELECT
    COALESCE(total_amount, 0) AS normalized_total
FROM purchase_order
WHERE COALESCE(total_amount, 0) > 0;
```

Hoặc đưa phép chiếu thành một truy vấn con:

```sql
SELECT
    summary.order_id,
    summary.normalized_total
FROM (
    SELECT
        id AS order_id,
        COALESCE(total_amount, 0) AS normalized_total
    FROM purchase_order
) summary
WHERE summary.normalized_total > 0;
```

Nhiều cơ sở dữ liệu cho phép dùng alias trong `ORDER BY`, nhưng quy tắc với `GROUP BY`, `HAVING` hoặc cách xử lý tên trùng có thể khác. Khi viết Mapper, hãy theo đúng dialect mà ứng dụng sử dụng.

## 10. Giữ hợp đồng khi schema hoặc DTO thay đổi

### 10.1. Đổi tên cột nguồn, giữ nhãn kết quả

Giả sử cột `customer.full_name` đổi thành `customer.display_name`, nhưng phía Java vẫn cần `buyerDisplayName`.

Có thể sửa biểu thức nguồn và giữ alias:

```sql
c.display_name AS buyer_display_name
```

`resultMap` đọc `buyer_display_name` vẫn thể hiện cùng hợp đồng tên. Điều này giúp giới hạn ảnh hưởng của đổi tên vật lý đến nơi cần thay đổi.

Alias không tự cập nhật migration, câu ghi hoặc các Mapper khác. Nó chỉ giữ một ranh giới tên cho truy vấn này.

### 10.2. Đổi alias, chưa đổi ánh xạ

Nếu SQL đổi thành:

```sql
c.full_name AS buyer_name
```

nhưng `resultMap` vẫn chờ:

```xml
<result property="buyerDisplayName" column="buyer_display_name" />
```

thì hai phía đã không còn thống nhất. SQL vẫn có thể chạy và trả một dòng, nhưng thuộc tính Java không còn được điền đúng như mong đợi, tùy cơ chế và cấu hình ánh xạ.

Không đánh giá một thay đổi Mapper chỉ bằng tiêu chí “truy vấn không báo lỗi”. Hợp đồng tên cần được đối chiếu với đối tượng nhận.

### 10.3. Giữ alias nhưng đổi ý nghĩa hoặc kiểu

Đổi từ `po.total_amount AS total_amount` sang một biểu thức tính tiền sau khuyến mại có thể là thay đổi nghiệp vụ dù alias không đổi. Đổi kiểu biểu thức cũng có thể ảnh hưởng TypeHandler và kiểu Java.

Khi review, đọc cả biểu thức nguồn, không chỉ đọc những tên sau `AS`.

### 10.4. Thêm cột khi dùng SELECT *

`SELECT *` làm hình dạng kết quả phụ thuộc vào toàn bộ cột của các bảng nguồn, tăng nguy cơ tên trùng hoặc vô tình đưa thêm dữ liệu vào luồng xử lý. Danh sách tường minh với alias có nghĩa làm hợp đồng ổn định và dễ xem thay đổi hơn.

Điều này không tự bảo đảm truy vấn nhanh: kế hoạch thực thi còn phụ thuộc điều kiện, index, join và thống kê. Lợi ích trực tiếp của alias là giao tiếp và ánh xạ dữ liệu rõ ràng.

## 11. Bí danh không thay cho tham số SQL

Alias là một phần cấu trúc SQL. Giá trị tham số là dữ liệu được liên kết. Hai thứ không thể thay thế lẫn nhau:

```sql
SELECT total_amount AS total_amount
FROM purchase_order
WHERE id = ?;
```

Trong Mapper, `#{id}` liên kết giá trị của điều kiện. `#{columnName}` không biến một chuỗi thành tên cột hoặc alias.

Nếu màn hình cho phép chọn cách sắp xếp, không đưa nguyên chuỗi do người dùng gửi vào `${sortColumn}`. Hãy ánh xạ lựa chọn hợp lệ sang các biểu thức hoặc alias đã định nghĩa trong SQL. `AS` không làm chuỗi SQL động trở nên an toàn.

Một hợp đồng kết quả cũng không nên đổi nhãn tùy ý theo mỗi yêu cầu nếu phía nhận luôn là cùng một DTO cố định. Khi hình dạng dữ liệu thật sự thay đổi, cần mô hình và cơ chế ánh xạ phù hợp cho thay đổi đó.

## 12. Kiểm chứng hợp đồng alias trong ứng dụng

Một kiểm thử tích hợp nên quan sát kết quả qua Mapper thật. Dữ liệu thử cần phân biệt các vai trò, đặc biệt khi hai bảng hoặc hai phép nối có những cột cùng tên.

Ví dụ bộ dữ liệu:

```text
customer.id = 20
customer.full_name = Nguyễn An

purchase_order.id = 100
purchase_order.buyer_id = 20
purchase_order.status = PAID
purchase_order.total_amount = 125000.00
```

Các kỳ vọng qua Mapper:

```java
OrderSummary summary = mapper.findSummaryById(100L);

assertNotNull(summary);
assertEquals(Long.valueOf(100L), summary.getOrderId());
assertEquals("PAID", summary.getOrderStatus());
assertEquals(Long.valueOf(20L), summary.getBuyerId());
assertEquals("Nguyễn An", summary.getBuyerDisplayName());
assertNotNull(summary.getTotalAmount());
assertEquals(
    0,
    new java.math.BigDecimal("125000.00")
        .compareTo(summary.getTotalAmount())
);
```

Ví dụ dùng các hàm assert của framework kiểm thử, giả định schema, dữ liệu và Mapper đã được chuẩn bị. So sánh `BigDecimal` theo giá trị số ở đây tránh gắn kỳ vọng vào scale ngoài yêu cầu của ca thử.

Nên có thêm các tình huống theo phạm vi truy vấn:

- Một đơn hàng có người mua để xác nhận các trường được điền đúng.
- Một đơn hàng không có `buyer_id` để xác nhận `buyerId`, `buyerDisplayName` có thể `null` đúng như hợp đồng `LEFT JOIN`.
- Giá trị `total_amount` là `NULL` nếu schema cho phép, để kiểm tra có giữ hay chuẩn hóa `NULL` theo quyết định thiết kế.
- Khi có cả người mua và người nhận, dùng tên và id khác nhau để phát hiện ánh xạ nhầm vai trò.
- Khi thay nguồn cột nhưng giữ alias, kiểm tra thuộc tính Java vẫn mang cùng ý nghĩa.

Chỉ kiểm tra `summary != null` không phát hiện được việc một alias bị đổi khiến các thuộc tính còn `null` hoặc nhận sai dữ liệu.

## 13. Bài tập thực hành

### Bài tập 1: đặt nhãn theo vai trò

Cho truy vấn:

```sql
SELECT
    po.id,
    po.status,
    c.id,
    c.full_name
FROM purchase_order po
LEFT JOIN customer c
    ON c.id = po.buyer_id;
```

Hãy:

1. Đặt alias duy nhất cho từng cột.
2. Chọn tên thuộc tính Java tương ứng.
3. Viết `resultMap` thể hiện đầy đủ các cặp ánh xạ.
4. Giải thích vì sao thêm `po.` và `c.` chưa đủ để giải quyết tên trùng trong kết quả.

### Bài tập 2: tìm điểm lệch hợp đồng

SQL trả:

```sql
SELECT c.full_name AS customer_label
FROM customer c;
```

Ánh xạ khai báo:

```xml
<result property="buyerDisplayName" column="buyer_display_name" />
```

Hãy sửa một trong hai phía để thống nhất hợp đồng, rồi chỉ ra kiểu kiểm thử có thể phát hiện lỗi trước khi sửa.

### Bài tập 3: bảo toàn ý nghĩa NULL

So sánh:

```sql
po.total_amount AS total_amount
```

và:

```sql
COALESCE(po.total_amount, 0) AS total_amount
```

Trong tình huống nào thay đổi này chỉ đơn giản hóa dữ liệu hiển thị, và trong tình huống nào nó làm mất thông tin “chưa xác định”? Hãy chọn tên alias và kiểu DTO phù hợp với quyết định của bạn.

### Bài tập 4: schema thay đổi

Cột `full_name` đổi thành `display_name`. Hãy cập nhật truy vấn để DTO `OrderSummary` không phải đổi tên thuộc tính, đồng thời liệt kê những câu lệnh khác ngoài `SELECT` có thể cần cập nhật theo migration.

## 14. Ghi nhớ

Bí danh cột là một phần của hợp đồng kết quả giữa SQL và Java. Hãy đặt nhãn theo vai trò nghiệp vụ, giữ mỗi nhãn rõ ràng và ánh xạ nhất quán bằng `resultMap` hoặc quy ước tự động đã chọn.

Một hợp đồng tốt còn thể hiện đúng kiểu, khả năng `NULL`, ý nghĩa giá trị và số dòng trả về. Alias giúp làm những điều đó dễ nhìn thấy; phép kiểm chứng qua Mapper xác nhận kết quả thực sự đáp ứng hợp đồng.