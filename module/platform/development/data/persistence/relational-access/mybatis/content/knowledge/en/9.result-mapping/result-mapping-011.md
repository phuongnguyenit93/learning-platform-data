# Tránh trùng nhãn cột khi truy vấn nhiều bảng

Trong MYBATIS, ứng dụng chủ động viết SQL rồi khai báo cách ánh xạ kết quả về đối tượng Java. Khi truy vấn nhiều bảng, những cột quen thuộc như `id`, `status`, `name`, `created_at` rất dễ xuất hiện nhiều lần. Câu SQL có thể hợp lệ, nhưng tập kết quả lại có các nhãn trùng nhau khiến ánh xạ không còn thể hiện rõ dữ liệu thuộc đối tượng nào.

Bài học thuộc chương **Ánh xạ kết quả**, tập trung vào cách thiết kế nhãn cột duy nhất, dùng `resultMap` và `columnPrefix` cho các vai trò trong phép join. Nắm rõ phần này giúp viết Mapper nhất quán, kiểm thử kết quả có chủ đích và tiếp tục dùng SQL động, SqlSession hoặc tích hợp Spring Boot mà không phụ thuộc vào cách driver xử lý nhãn trùng.

## 1. Mục tiêu

Sau bài học, bạn có thể:

- Phân biệt tên cột không mơ hồ trong SQL với nhãn cột không trùng trong kết quả.
- Giải thích vì sao bí danh bảng chưa đủ để giải quyết trùng nhãn.
- Đặt alias theo đối tượng hoặc vai trò nghiệp vụ.
- Ánh xạ kết quả phẳng và kết quả có `association` mà không tranh chấp các cột `id`, `status`.
- Dùng `columnPrefix` để tái sử dụng một resultMap cho nhiều vai trò.
- Kiểm tra cả giá trị được ánh xạ và tình huống không có dòng liên quan khi `LEFT JOIN`.

## 2. SQL không mơ hồ vẫn có thể trả nhãn trùng

Xét câu truy vấn:

```sql
SELECT
    po.id,
    po.status,
    buyer.id,
    buyer.status
FROM purchase_order po
JOIN trading_party buyer
    ON buyer.id = po.buyer_id;
```

Trong SQL, `po.id` và `buyer.id` là hai biểu thức nguồn rõ ràng. Cơ sở dữ liệu biết phải lấy từng cột từ đâu.

Nhưng trong metadata của tập kết quả, nhãn cột có thể là:

```text
Vị trí    Nhãn
1         id
2         status
3         id
4         status
```

Một cấu hình ánh xạ đọc `column="id"` không công bố được ý định muốn `po.id` hay `buyer.id`. Không nên dựa vào cột nào được driver ưu tiên khi truy cập nhãn trùng, cũng không nên đổi thứ tự `SELECT` để cố chọn cột mong muốn.

### 2.1. Hai loại bí danh có vai trò khác nhau

| Cách viết | Giải quyết việc gì? |
| --- | --- |
| `FROM purchase_order po` | Đặt tên ngắn cho bảng trong câu SQL |
| `po.id` | Chỉ rõ cột nguồn thuộc bảng nào |
| `po.id AS order_id` | Đặt nhãn cho cột trong kết quả |

Cách viết ổn định hơn:

```sql
SELECT
    po.id AS order_id,
    po.status AS order_status,
    buyer.id AS buyer_id,
    buyer.status AS buyer_status
FROM purchase_order po
JOIN trading_party buyer
    ON buyer.id = po.buyer_id;
```

Kết quả công bố bốn nhãn khác nhau:

```text
order_id
order_status
buyer_id
buyer_status
```

Ý nghĩa được thể hiện bằng tên, không phải vị trí.

## 3. Những nguồn gây trùng nhãn thường gặp

### 3.1. SELECT * khi join

```sql
SELECT *
FROM purchase_order po
JOIN trading_party buyer
    ON buyer.id = po.buyer_id;
```

Nếu cả hai bảng có `id`, `status`, tập kết quả chứa các nhãn lặp. Thêm cột mới vào một bảng còn có thể làm thay đổi tập kết quả của Mapper dù câu SQL trong mã nguồn không đổi.

Viết `SELECT po.*, buyer.*` vẫn mang cùng vấn đề về nhãn. Tiền tố bảng giúp chọn nguồn, không tự thêm tiền tố vào tên kết quả.

### 3.2. Hai biểu thức cùng được đặt một alias

```sql
SELECT
    po.id AS entity_id,
    buyer.id AS entity_id
```

Có `AS` chưa đủ. Alias cần thể hiện các vai trò khác nhau và duy nhất trong hợp đồng kết quả đang dùng.

### 3.3. Cùng một bảng được join nhiều lần

Một đơn hàng có người mua và người bán, đều lưu trong `trading_party`:

```sql
FROM purchase_order po
LEFT JOIN trading_party buyer
    ON buyer.id = po.buyer_id
LEFT JOIN trading_party seller
    ON seller.id = po.seller_id
```

Nếu chỉ dùng `party_id` cho cả hai vai trò, kết quả vẫn nhập nhằng. Những tên như `buyer_id`, `seller_id` giữ được ý nghĩa đến tận DTO Java.

### 3.4. Fragment SQL được ghép mà chưa có quy ước

Hai fragment đều công bố `id`, `name`, `status` có thể hoạt động riêng nhưng trùng khi được include vào một truy vấn. Tái sử dụng SQL phải xem cả hợp đồng nhãn đầu ra, không chỉ xem biểu thức nguồn có đúng hay không.

## 4. Ví dụ: một đơn hàng với người mua và người bán

### 4.1. Schema minh họa

```sql
CREATE TABLE trading_party (
    id BIGINT PRIMARY KEY,
    display_name VARCHAR(120) NOT NULL,
    status VARCHAR(20) NOT NULL
);

CREATE TABLE purchase_order (
    id BIGINT PRIMARY KEY,
    status VARCHAR(20) NOT NULL,
    buyer_id BIGINT,
    seller_id BIGINT,
    FOREIGN KEY (buyer_id) REFERENCES trading_party(id),
    FOREIGN KEY (seller_id) REFERENCES trading_party(id)
);
```

Mô hình cho phép thiếu một vai trò để minh họa `LEFT JOIN`. Ràng buộc bắt buộc hay tùy chọn trong ứng dụng thật cần theo nghiệp vụ.

Dữ liệu dùng để đối chiếu:

```sql
INSERT INTO trading_party (id, display_name, status)
VALUES (20, 'Người mua An', 'ACTIVE');

INSERT INTO trading_party (id, display_name, status)
VALUES (30, 'Người bán Bình', 'SUSPENDED');

INSERT INTO purchase_order (id, status, buyer_id, seller_id)
VALUES (100, 'PAID', 20, 30);

INSERT INTO purchase_order (id, status, buyer_id, seller_id)
VALUES (101, 'DRAFT', 20, NULL);
```

Id và trạng thái của từng đối tượng được chọn khác nhau. Nếu tất cả cùng là `1` và `ACTIVE`, một lỗi lấy nhầm cột có thể khó lộ ra trong kiểm thử.

### 4.2. Hình dạng đối tượng Java

```text
OrderView
    orderId
    orderStatus
    buyer: PartyView
        id
        displayName
        status
    seller: PartyView
        id
        displayName
        status
```

Lớp `PartyView`:

```java
package com.example.order;

public class PartyView {
    private Long id;
    private String displayName;
    private String status;

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public String getDisplayName() {
        return displayName;
    }

    public void setDisplayName(String displayName) {
        this.displayName = displayName;
    }

    public String getStatus() {
        return status;
    }

    public void setStatus(String status) {
        this.status = status;
    }
}
```

Lớp `OrderView`:

```java
package com.example.order;

public class OrderView {
    private Long orderId;
    private String orderStatus;
    private PartyView buyer;
    private PartyView seller;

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

    public PartyView getBuyer() {
        return buyer;
    }

    public void setBuyer(PartyView buyer) {
        this.buyer = buyer;
    }

    public PartyView getSeller() {
        return seller;
    }

    public void setSeller(PartyView seller) {
        this.seller = seller;
    }
}
```

## 5. Thiết kế danh sách nhãn trước khi viết resultMap

Hợp đồng kết quả của ví dụ:

| Biểu thức nguồn | Nhãn kết quả | Đích Java |
| --- | --- | --- |
| `po.id` | `order_id` | `orderId` |
| `po.status` | `order_status` | `orderStatus` |
| `buyer.id` | `buyer_id` | `buyer.id` |
| `buyer.display_name` | `buyer_display_name` | `buyer.displayName` |
| `buyer.status` | `buyer_status` | `buyer.status` |
| `seller.id` | `seller_id` | `seller.id` |
| `seller.display_name` | `seller_display_name` | `seller.displayName` |
| `seller.status` | `seller_status` | `seller.status` |

SQL:

```sql
SELECT
    po.id AS order_id,
    po.status AS order_status,
    buyer.id AS buyer_id,
    buyer.display_name AS buyer_display_name,
    buyer.status AS buyer_status,
    seller.id AS seller_id,
    seller.display_name AS seller_display_name,
    seller.status AS seller_status
FROM purchase_order po
LEFT JOIN trading_party buyer
    ON buyer.id = po.buyer_id
LEFT JOIN trading_party seller
    ON seller.id = po.seller_id
WHERE po.id = ?;
```

Tên `buyer_id` được lấy từ `buyer.id`, tức phía bảng được nối. Khi không có dòng người mua phù hợp, giá trị này có thể `NULL` và phản ánh đúng việc đối tượng con không hiện diện trong kết quả.

Đừng chọn đồng thời `po.buyer_id AS buyer_id` và `buyer.id AS buyer_id`. Dù chúng thường có cùng giá trị khi join thành công, hai nhãn trùng vẫn tồn tại. Nếu thật sự cần cả khóa tham chiếu lẫn khóa của dòng được nối, hãy dùng hai nhãn có ý nghĩa khác nhau, chẳng hạn `buyer_reference_id` và `buyer_id`.

## 6. Dùng columnPrefix để tái sử dụng ánh xạ đối tượng con

Mapper interface:

```java
package com.example.order;

import org.apache.ibatis.annotations.Param;

public interface OrderMapper {
    OrderView findById(@Param("id") Long id);
}
```

Mapper XML:

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
    PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
    "https://mybatis.org/dtd/mybatis-3-mapper.dtd">

<mapper namespace="com.example.order.OrderMapper">

    <resultMap id="partyViewMap"
               type="com.example.order.PartyView"
               autoMapping="false">
        <id property="id" column="id" />
        <result property="displayName" column="display_name" />
        <result property="status" column="status" />
    </resultMap>

    <resultMap id="orderViewMap"
               type="com.example.order.OrderView"
               autoMapping="false">
        <id property="orderId" column="order_id" />
        <result property="orderStatus" column="order_status" />

        <association property="buyer"
                     resultMap="partyViewMap"
                     columnPrefix="buyer_"
                     notNullColumn="id" />

        <association property="seller"
                     resultMap="partyViewMap"
                     columnPrefix="seller_"
                     notNullColumn="id" />
    </resultMap>

    <select id="findById" resultMap="orderViewMap">
        SELECT
            po.id AS order_id,
            po.status AS order_status,
            buyer.id AS buyer_id,
            buyer.display_name AS buyer_display_name,
            buyer.status AS buyer_status,
            seller.id AS seller_id,
            seller.display_name AS seller_display_name,
            seller.status AS seller_status
        FROM purchase_order po
        LEFT JOIN trading_party buyer
            ON buyer.id = po.buyer_id
        LEFT JOIN trading_party seller
            ON seller.id = po.seller_id
        WHERE po.id = #{id}
    </select>

</mapper>
```

### 6.1. Cách ghép prefix với tên cột

`partyViewMap` khai báo các tên tương đối `id`, `display_name`, `status`. Khi dùng cho `buyer`:

```text
columnPrefix = buyer_

id           → buyer_id
display_name → buyer_display_name
status       → buyer_status
```

Khi dùng cho `seller`:

```text
columnPrefix = seller_

id           → seller_id
display_name → seller_display_name
status       → seller_status
```

Một resultMap được tái sử dụng mà mỗi vai trò vẫn có vùng nhãn riêng trong cùng ResultSet.

### 6.2. Prefix không tự đổi nhãn trong SQL

`columnPrefix="buyer_"` nói cho MyBatis cách tìm các nhãn đã có. Nó không sửa câu `SELECT` để thêm alias và không biến một cột tên `id` thành `buyer_id` ở phía cơ sở dữ liệu.

Nếu SQL vẫn chỉ trả `buyer.id` với nhãn `id`, prefix không tự giải quyết được vấn đề. Cần khai báo cả hai phía nhất quán.

### 6.3. Không lặp prefix hai lần

Với `columnPrefix="buyer_"`, resultMap con dùng:

```xml
<id property="id" column="id" />
```

Nếu đổi cột trong resultMap con thành `buyer_id` mà vẫn giữ prefix, cấu hình sẽ đi tìm tên có tiền tố được ghép thêm, không còn hợp đồng tương đối dự kiến.

Hãy chọn một cách rõ ràng: resultMap riêng chứa tên đầy đủ, hoặc resultMap tái sử dụng chứa tên tương đối và được truyền `columnPrefix`.

### 6.4. notNullColumn cho đối tượng tùy chọn

Trong ví dụ, `notNullColumn="id"` được dùng cùng prefix của từng association. MyBatis kiểm tra cột định danh tương ứng như `buyer_id`, `seller_id` để quyết định đối tượng con có dữ liệu hiện diện hay không.

Đơn hàng `101` không có người bán, nên kỳ vọng `seller` là `null`, không phải một `PartyView` giả có id bằng `0` hoặc các trường rỗng.

Không dùng `COALESCE(seller.id, 0) AS seller_id` chỉ để tránh `NULL` nếu `NULL` đang biểu diễn đúng sự vắng mặt của quan hệ. Biến nó thành `0` có thể làm mất tín hiệu dùng để nhận biết đối tượng không tồn tại.

## 7. Kết quả phẳng cũng cần nhãn theo vai trò

Không phải mọi truy vấn đều cần object lồng nhau. Một DTO phẳng có thể chứa:

```text
orderId
orderStatus
buyerId
buyerDisplayName
sellerId
sellerDisplayName
```

`resultMap` khi đó ánh xạ trực tiếp các nhãn đầy đủ:

```xml
<resultMap id="orderSummaryMap"
           type="com.example.order.OrderSummary"
           autoMapping="false">
    <id property="orderId" column="order_id" />
    <result property="orderStatus" column="order_status" />
    <result property="buyerId" column="buyer_id" />
    <result property="buyerDisplayName" column="buyer_display_name" />
    <result property="sellerId" column="seller_id" />
    <result property="sellerDisplayName" column="seller_display_name" />
</resultMap>
```

Ví dụ giả định có lớp `OrderSummary` với các thuộc tính ghi được tương ứng. `columnPrefix` không cần thiết cho từng `<result>` phẳng như trên; nó đặc biệt hữu ích khi tái sử dụng ánh xạ lồng nhau theo vai trò.

Việc chọn DTO phẳng hay đối tượng lồng nhau thuộc nhu cầu dữ liệu của use case. Cả hai đều cần cùng một nguyên tắc: mỗi nhãn trả về phải được hiểu rõ và không tranh chấp với nhãn khác.

## 8. Những cấu hình không tự sửa được nhãn trùng

### 8.1. Viết tên bảng vào resultMap.column

```xml
<result property="orderId" column="po.id" />
```

không phải cách tổng quát để lấy cột từ alias bảng `po`. `column` tham chiếu tên/nhãn trong kết quả, không thực thi một biểu thức SQL mới.

Hãy đặt `po.id AS order_id` rồi ánh xạ `column="order_id"`.

### 8.2. Khai báo nhiều thẻ id cùng đọc id

```xml
<id property="orderId" column="id" />
```

và trong đối tượng con:

```xml
<id property="id" column="id" />
```

không công bố được hai nguồn khác nhau nếu tập kết quả có hai nhãn `id` trùng. Thẻ `<id>` có vai trò định danh đối tượng trong ánh xạ; nó không phân giải hộ một nhãn cột nhập nhằng.

### 8.3. Bật mapUnderscoreToCamelCase

Quy tắc đổi `buyer_id` thành `buyerId` hữu ích khi nhãn đã được thiết kế đúng. Nó không biến hai cột cùng tên `id` thành `buyerId` và `sellerId`.

### 8.4. Bật auto-mapping rộng hơn

Tự động ánh xạ nhiều hơn không giúp biết hai nhãn giống nhau thuộc hai đối tượng nào. Với kết quả join phức tạp, cấu hình quá rộng còn có thể làm dữ liệu được ghép vào thuộc tính ngoài ý muốn.

Hãy làm rõ nhãn và phạm vi resultMap trước khi điều chỉnh chính sách tự động.

### 8.5. Thêm DISTINCT

`DISTINCT` xử lý sự trùng nhau của các dòng theo các biểu thức được chọn. Nó không đổi tên các cột và không làm `id`, `id` trở thành hai nhãn duy nhất.

### 8.6. Đổi thứ tự SELECT

Không giải quyết ánh xạ bằng cách đưa cột “muốn lấy” lên trước. Cách này tạo phụ thuộc vào xử lý nhãn trùng của driver và có thể làm một đối tượng khác nhận sai dữ liệu.

## 9. Tương tác với JDBC và useColumnLabel

Bí danh cột được công bố dưới dạng column label trong metadata JDBC. Khi hợp đồng Mapper dựa vào alias, cần bảo đảm cấu hình và driver dùng nhãn như dự kiến.

Một fragment cấu hình có thể thể hiện ý định đó:

```xml
<settings>
    <setting name="useColumnLabel" value="true" />
</settings>
```

Không đổi thuộc tính này trên toàn dự án như một cách sửa tạm một câu join. Cần xác nhận những Mapper khác cũng phù hợp với hợp đồng nhãn đang chọn.

Khi gặp vấn đề khó hiểu, có thể quan sát metadata trong một kiểm thử JDBC chẩn đoán:

```java
java.sql.ResultSetMetaData metadata = resultSet.getMetaData();

for (int index = 1; index <= metadata.getColumnCount(); index++) {
    System.out.println(
        index + ": "
            + metadata.getColumnName(index)
            + " -> "
            + metadata.getColumnLabel(index)
    );
}
```

Đoạn mã giả định `resultSet` được mở từ đúng truy vấn đang kiểm tra. Nó giúp xác định driver đang cung cấp nhãn nào; không thay thế kiểm tra dữ liệu trong đối tượng Java.

Ưu tiên các alias rõ ràng, nhất quán như chữ thường và dấu gạch dưới nếu phù hợp với dự án. Nếu dùng identifier có quote hoặc yêu cầu giữ nguyên chữ hoa/thường, cần theo quy tắc của cơ sở dữ liệu và cách phía nhận sử dụng nhãn.

## 10. Kiểm chứng rằng từng đối tượng nhận đúng cột

### 10.1. Ca có đủ hai vai trò

Với dữ liệu đã chuẩn bị cho đơn hàng `100`, kiểm tra qua Mapper thật:

```java
OrderView order = mapper.findById(100L);

assertNotNull(order);
assertEquals(Long.valueOf(100L), order.getOrderId());
assertEquals("PAID", order.getOrderStatus());

assertNotNull(order.getBuyer());
assertEquals(Long.valueOf(20L), order.getBuyer().getId());
assertEquals("Người mua An", order.getBuyer().getDisplayName());
assertEquals("ACTIVE", order.getBuyer().getStatus());

assertNotNull(order.getSeller());
assertEquals(Long.valueOf(30L), order.getSeller().getId());
assertEquals("Người bán Bình", order.getSeller().getDisplayName());
assertEquals("SUSPENDED", order.getSeller().getStatus());
```

Các hàm assert thuộc framework kiểm thử của ứng dụng. Kiểm tra chỉ `order != null` không phát hiện được người mua nhận nhầm id đơn hàng hoặc người bán nhận nhầm trạng thái người mua.

### 10.2. Ca thiếu quan hệ tùy chọn

```java
OrderView order = mapper.findById(101L);

assertNotNull(order);
assertEquals(Long.valueOf(101L), order.getOrderId());
assertEquals("DRAFT", order.getOrderStatus());
assertNotNull(order.getBuyer());
assertEquals(Long.valueOf(20L), order.getBuyer().getId());
assertNull(order.getSeller());
```

Ca này xác nhận nhãn/prefix không chỉ ánh xạ đúng khi có đủ dữ liệu mà còn giữ được ý nghĩa của phép nối ngoài.

### 10.3. Kiểm tra tập nhãn nếu hợp đồng yêu cầu

Trong một phép kiểm thử metadata phù hợp, có thể phát hiện nhãn trùng bằng một tập hợp:

```java
java.util.Set<String> labels = new java.util.HashSet<>();
java.sql.ResultSetMetaData metadata = resultSet.getMetaData();

for (int index = 1; index <= metadata.getColumnCount(); index++) {
    String label = metadata.getColumnLabel(index)
        .toLowerCase(java.util.Locale.ROOT);

    assertTrue(labels.add(label), "Nhãn cột bị trùng: " + label);
}
```

Chuẩn hóa chữ thường là một chính sách kiểm tra theo quy ước của ví dụ. Nếu hợp đồng phụ thuộc cách viết chính xác của nhãn, điều chỉnh phép so sánh tương ứng.

Phép kiểm tra nhãn phát hiện trùng tên. Phép kiểm tra DTO phát hiện lấy nhầm biểu thức nguồn dưới một alias hợp lệ. Cả hai kiểm tra những khía cạnh khác nhau.

## 11. Duy trì quy ước khi truy vấn mở rộng

Khi thêm một bảng hoặc một vai trò vào truy vấn, hãy làm rõ:

1. Vai trò của nguồn dữ liệu mới là gì?
2. Những cột nào thực sự cần trả về?
3. Prefix nào thể hiện vai trò và không trùng với nhãn hiện có?
4. DTO hoặc association nào nhận dữ liệu?
5. Quan hệ có thể vắng mặt không và được biểu diễn thế nào?

Ví dụ thêm người duyệt, dùng `reviewer_id`, `reviewer_display_name`, `reviewer_status` nếu đó là vai trò đúng. Không dùng những tên như `id3`, `name2` chỉ vì dễ thêm nhanh.

Với nhiều tầng association, prefix có thể được ghép qua các tầng. Hãy thiết kế bảng nhãn và đối chiếu tên đầy đủ thay vì chỉ nhìn từng resultMap riêng lẻ. Một cấu hình con đúng khi đứng độc lập vẫn có thể sai khi được sử dụng dưới một prefix khác.

Nếu tái sử dụng fragment SQL, giữ rõ cả alias bảng mà fragment tham chiếu và các nhãn nó công bố. Không nhận prefix hoặc tên cột trực tiếp từ dữ liệu người dùng để chèn vào SQL. Tái sử dụng cấu trúc nên dựa vào các lựa chọn đã kiểm soát trong mã nguồn.

## 12. Trùng nhãn khác với trùng dòng

Một đơn hàng join với nhiều dòng chi tiết có thể xuất hiện nhiều lần trong ResultSet. Đây là vấn đề số lượng dòng và cách biểu diễn quan hệ, khác với nhãn cột trùng.

| Vấn đề | Cách xử lý thuộc phạm vi nào? |
| --- | --- |
| `order_id` và `buyer_id` đều bị đặt là `id` | Thiết kế alias và ánh xạ |
| Một đơn hàng xuất hiện một dòng cho mỗi chi tiết | Thiết kế truy vấn và ánh xạ quan hệ một–nhiều |
| Nhiều dòng chi tiết cần gom vào một collection | `collection`, khóa định danh đối tượng và hợp đồng truy vấn |
| Chỉ cần một dòng thống kê cho mỗi đơn hàng | Tổng hợp dữ liệu hoặc truy vấn phù hợp |

Đặt nhãn duy nhất là điều kiện để ánh xạ rõ ràng, nhưng không tự quyết định cách gộp dòng. Ngược lại, một resultMap quan hệ đúng cũng không nên phải dựa vào những nhãn nhập nhằng.

## 13. Bài tập thực hành

### Bài tập 1: sửa SELECT *

Cho truy vấn:

```sql
SELECT po.*, buyer.*, seller.*
FROM purchase_order po
LEFT JOIN trading_party buyer ON buyer.id = po.buyer_id
LEFT JOIN trading_party seller ON seller.id = po.seller_id;
```

Hãy chỉ lấy id, trạng thái đơn hàng, tên và id của hai vai trò. Viết lại danh sách cột với nhãn duy nhất rồi chọn DTO phẳng hoặc đối tượng lồng nhau phù hợp.

### Bài tập 2: tái sử dụng resultMap

Một resultMap `partyViewMap` dùng các cột `id`, `display_name`, `status`. Hãy khai báo hai association `buyer`, `seller` và xác định đầy đủ những nhãn SQL phải trả để dùng cùng resultMap đó.

### Bài tập 3: tìm lỗi prefix

Cấu hình:

```xml
<association property="buyer"
             resultMap="partyViewMap"
             columnPrefix="buyer_" />
```

Trong `partyViewMap` lại có:

```xml
<id property="id" column="buyer_id" />
```

Hãy giải thích điểm không nhất quán và sửa theo cách dùng tên tương đối trong resultMap con.

### Bài tập 4: thiết kế dữ liệu kiểm thử

Hãy tạo một bộ dữ liệu có id và trạng thái khác nhau cho đơn hàng, người mua, người bán. Viết các kỳ vọng giúp phát hiện:

1. Người mua nhận id đơn hàng.
2. Người bán nhận trạng thái người mua.
3. Đơn hàng không có người bán nhưng lại nhận một đối tượng người bán giả.
4. Hai nhãn bị trùng dù truy vấn vẫn chạy thành công.

## 14. Ghi nhớ

Tiền tố bảng làm rõ nguồn trong SQL; alias cột làm rõ tên dữ liệu trong kết quả. Khi truy vấn nhiều bảng, hãy thiết kế nhãn theo vai trò và giữ chúng duy nhất trong hợp đồng ánh xạ.

Với đối tượng lồng nhau, `columnPrefix` giúp dùng lại resultMap mà vẫn tách dữ liệu từng vai trò. Đối chiếu giá trị cụ thể và quan hệ tùy chọn trong kiểm thử để xác nhận mỗi đối tượng nhận đúng phần dữ liệu của mình.