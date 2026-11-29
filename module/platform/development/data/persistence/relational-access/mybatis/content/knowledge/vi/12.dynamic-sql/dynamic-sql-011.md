# Điều kiện cho thuộc tính lồng nhau có thể null

Trong MYBATIS, ứng dụng chủ động viết SQL và khai báo cách ánh xạ tham số, kết quả về Java. Đầu vào của một truy vấn thường là một cấu trúc có nhiều tầng: bộ lọc đơn hàng chứa khách hàng, khách hàng chứa bộ lọc địa chỉ, hoặc một đối tượng khoảng thời gian chứa hai mốc. Mỗi tầng có thể chưa được cung cấp và mang giá trị `null`.

Bài học thuộc chương **SQL động**, tập trung vào cách viết điều kiện cho các đường dẫn thuộc tính như `filter.buyer.address.city`. Mục tiêu là tạo đúng SQL cho từng trạng thái đầu vào, giữ ý nghĩa của bộ lọc tùy chọn và không để việc thiếu dữ liệu bắt buộc biến thành một truy vấn rộng ngoài dự kiến.

Nội dung kết nối Mapper, tham số có tên, ánh xạ kết quả và kiểm thử trong ứng dụng Java hoặc Spring Boot. Các cấu trúc lồng nhau ở đây thuộc **đầu vào truy vấn**; chúng không tự tạo `association` hay `collection` ở kết quả.

## 1. Mục tiêu

Sau bài học, bạn có thể:

- Kiểm tra các đối tượng trung gian trước khi đọc thuộc tính sâu hơn.
- Dùng tính ngắn mạch của biểu thức OGNL trong `test`.
- Giữ đường dẫn giữa `test`, `#{...}` và `@Param` nhất quán.
- Phân biệt đối tượng vắng mặt, đối tượng rỗng và giá trị SQL `NULL`.
- Tách bộ lọc tùy chọn khỏi điều kiện bắt buộc.
- Chọn mô hình đầu vào và ca kiểm thử bao phủ các tầng có thể null.

## 2. Đường dẫn lồng nhau có nhiều điểm có thể vắng mặt

Xét cấu trúc:

```text
filter
    buyer
        id
        address
            city
    createdRange
        fromInclusive
        toExclusive
```

Để đọc `filter.buyer.address.city`, có các trạng thái khác nhau:

| Trạng thái | Có thể đọc gì một cách có chủ đích? |
| --- | --- |
| `filter == null` | Chưa có bộ lọc |
| `filter.buyer == null` | Có filter nhưng chưa có nhóm khách hàng |
| `filter.buyer.address == null` | Có nhóm khách hàng nhưng chưa có nhóm địa chỉ |
| `city == null` | Có các đối tượng trung gian nhưng chưa có bộ lọc thành phố |
| `city` là chuỗi có dữ liệu | Có thể thêm điều kiện thành phố theo hợp đồng |

Một test chỉ nhìn thuộc tính cuối:

```xml
<if test="filter.buyer.address.city != null">
```

không thể hiện đầy đủ các điểm có thể null trên đường đi. Không nên dựa vào một giả định rằng mọi cơ chế truy cập thuộc tính sẽ luôn tự lan truyền null theo cùng cách.

Cách rõ ràng:

```xml
<if test="filter != null
          and filter.buyer != null
          and filter.buyer.address != null
          and filter.buyer.address.city != null">
    AND a.city = #{filter.buyer.address.city}
</if>
```

Đọc từ ngoài vào trong: có filter, có buyer, có address, rồi mới xét city.

## 3. Ngắn mạch trong test khác với thứ tự lọc hàng SQL

Biểu thức `test` dùng OGNL để đánh giá tham số Java. Với phép `and`, khi vế trái sai thì phần bên phải không cần được đánh giá để kết luận toàn biểu thức sai.

Ví dụ:

```text
filter != null and filter.buyer != null
```

Nếu `filter` null, biểu thức dừng ở kiểm tra đầu tiên. Vì vậy, thứ tự các guard có ý nghĩa:

```xml
<!-- Guard ở trước truy cập phụ thuộc vào nó -->
<if test="filter != null and filter.buyer != null">
    ...
</if>
```

Không đảo thành đọc `filter.buyer` trước rồi mới kiểm tra `filter != null` phía sau.

Cũng không thay `and` bằng `or` trong một chuỗi bảo vệ null. Biểu thức `filter != null or filter.buyer != null` không mô tả điều kiện rằng cả đối tượng ngoài lẫn đối tượng con đều phải hiện diện.

Đây là việc tạo SQL từ tham số, trước khi JDBC thực thi statement. Nó khác với giả định thứ tự đánh giá các biểu thức `AND` ở cơ sở dữ liệu. Không suy ra rằng thứ tự văn bản của điều kiện SQL là một cơ chế ngắn mạch có thể dùng giống hệt để bảo vệ mọi phép tính trong truy vấn.

## 4. Mô hình đầu vào cho ví dụ tìm đơn hàng

Hợp đồng của ví dụ:

```text
tenantId bắt buộc.
filter null nghĩa là không thêm bộ lọc tùy chọn.
Mỗi nhóm con null nghĩa là không lọc theo nhóm đó.
Thuộc tính cuối null nghĩa là không dùng điều kiện đó.
Chuỗi rỗng/khoảng trắng được chuẩn hóa hoặc xử lý trước Mapper.
Khoảng thời gian dùng đầu bao gồm, cuối không bao gồm.
```

### 4.1. Bộ lọc địa chỉ

```java
package com.example.order;

public class AddressFilter {
    private String city;

    public String getCity() {
        return city;
    }

    public void setCity(String city) {
        this.city = city;
    }
}
```

### 4.2. Bộ lọc khách hàng

```java
package com.example.order;

public class BuyerFilter {
    private Long id;
    private AddressFilter address;

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public AddressFilter getAddress() {
        return address;
    }

    public void setAddress(AddressFilter address) {
        this.address = address;
    }
}
```

### 4.3. Khoảng thời gian

```java
package com.example.order;

import java.time.LocalDateTime;

public class CreatedRange {
    private LocalDateTime fromInclusive;
    private LocalDateTime toExclusive;

    public LocalDateTime getFromInclusive() {
        return fromInclusive;
    }

    public void setFromInclusive(LocalDateTime fromInclusive) {
        this.fromInclusive = fromInclusive;
    }

    public LocalDateTime getToExclusive() {
        return toExclusive;
    }

    public void setToExclusive(LocalDateTime toExclusive) {
        this.toExclusive = toExclusive;
    }
}
```

### 4.4. Bộ lọc ngoài cùng

```java
package com.example.order;

public class OrderSearchFilter {
    private BuyerFilter buyer;
    private CreatedRange createdRange;

    public BuyerFilter getBuyer() {
        return buyer;
    }

    public void setBuyer(BuyerFilter buyer) {
        this.buyer = buyer;
    }

    public CreatedRange getCreatedRange() {
        return createdRange;
    }

    public void setCreatedRange(CreatedRange createdRange) {
        this.createdRange = createdRange;
    }
}
```

Các lớp không tự khởi tạo mọi đối tượng con. Điều này giữ rõ trạng thái một nhóm chưa được cung cấp. Có thể chọn chính sách khởi tạo khác, nhưng test và validation phải thống nhất với mô hình đó.

## 5. Schema và Mapper cho ví dụ hoàn chỉnh

### 5.1. Schema minh họa

```sql
CREATE TABLE postal_address (
    id BIGINT PRIMARY KEY,
    city VARCHAR(120)
);

CREATE TABLE buyer (
    id BIGINT PRIMARY KEY,
    full_name VARCHAR(120) NOT NULL,
    address_id BIGINT,
    FOREIGN KEY (address_id) REFERENCES postal_address(id)
);

CREATE TABLE purchase_order (
    id BIGINT PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    order_number VARCHAR(40) NOT NULL,
    buyer_id BIGINT,
    created_at TIMESTAMP NOT NULL,
    FOREIGN KEY (buyer_id) REFERENCES buyer(id)
);
```

Đây là schema rút gọn để tập trung vào đường dẫn bộ lọc. Nếu khách hàng/địa chỉ cũng được phân vùng theo tenant, cần đưa phạm vi đó vào schema, quan hệ và điều kiện join theo thiết kế ứng dụng; không chỉ dựa vào các id từ đầu vào.

### 5.2. DTO kết quả phẳng

```java
package com.example.order;

import java.time.LocalDateTime;

public class OrderSummary {
    private Long id;
    private String orderNumber;
    private LocalDateTime createdAt;

    public Long getId() { return id; }
    public void setId(Long id) { this.id = id; }

    public String getOrderNumber() { return orderNumber; }
    public void setOrderNumber(String orderNumber) {
        this.orderNumber = orderNumber;
    }

    public LocalDateTime getCreatedAt() { return createdAt; }
    public void setCreatedAt(LocalDateTime createdAt) {
        this.createdAt = createdAt;
    }
}
```

Bộ lọc lồng nhau nhưng kết quả vẫn có thể là DTO phẳng. MyBatis không buộc hai cấu trúc phải có cùng hình dạng.

### 5.3. Mapper interface

```java
package com.example.order;

import java.util.List;
import org.apache.ibatis.annotations.Param;

public interface OrderMapper {
    List<OrderSummary> search(
        @Param("tenantId") Long tenantId,
        @Param("filter") OrderSearchFilter filter
    );
}
```

### 5.4. Mapper XML bảo vệ mọi đường dẫn được dùng

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
    PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
    "https://mybatis.org/dtd/mybatis-3-mapper.dtd">

<mapper namespace="com.example.order.OrderMapper">

    <resultMap id="orderSummaryMap"
               type="com.example.order.OrderSummary"
               autoMapping="false">
        <id property="id" column="order_id" />
        <result property="orderNumber" column="order_number" />
        <result property="createdAt" column="order_created_at" />
    </resultMap>

    <select id="search" resultMap="orderSummaryMap">
        SELECT
            o.id AS order_id,
            o.order_number AS order_number,
            o.created_at AS order_created_at
        FROM purchase_order o
        LEFT JOIN buyer b
            ON b.id = o.buyer_id
        LEFT JOIN postal_address a
            ON a.id = b.address_id
        <where>
            o.tenant_id = #{tenantId}

            <if test="filter != null
                      and filter.buyer != null
                      and filter.buyer.id != null">
                AND b.id = #{filter.buyer.id}
            </if>

            <if test="filter != null
                      and filter.buyer != null
                      and filter.buyer.address != null
                      and filter.buyer.address.city != null">
                AND a.city = #{filter.buyer.address.city}
            </if>

            <if test="filter != null
                      and filter.createdRange != null
                      and filter.createdRange.fromInclusive != null">
                AND o.created_at &gt;= #{filter.createdRange.fromInclusive}
            </if>

            <if test="filter != null
                      and filter.createdRange != null
                      and filter.createdRange.toExclusive != null">
                AND o.created_at &lt; #{filter.createdRange.toExclusive}
            </if>
        </where>
        ORDER BY o.created_at DESC, o.id DESC
    </select>

</mapper>
```

Các toán tử nhỏ hơn được escape theo cú pháp XML. Khi thực thi, cơ sở dữ liệu nhận toán tử so sánh SQL tương ứng.

Kiểu thời gian cần phù hợp với driver, TypeHandler và quy ước của ứng dụng. Ví dụ dùng `TIMESTAMP` và `LocalDateTime`, không mặc nhiên biểu diễn một thời điểm có múi giờ.

## 6. Test nào bảo vệ placeholder nào?

Mỗi nhánh nên được đọc như một hợp đồng cục bộ:

```xml
<if test="filter != null
          and filter.buyer != null
          and filter.buyer.id != null">
    AND b.id = #{filter.buyer.id}
</if>
```

Test xác nhận đủ các đối tượng cần thiết để đoạn SQL sử dụng giá trị đó. Khi nhánh bị bỏ, placeholder bên trong không nằm trong SQL động cuối cùng.

Không dùng guard của một đường dẫn để bảo vệ một đường dẫn khác sâu hơn:

```xml
<if test="filter != null and filter.buyer != null">
    AND a.city = #{filter.buyer.address.city}
</if>
```

Ở đây chưa xác nhận `address` và chưa nói rõ `city` có phải giá trị được cung cấp hay không. Bộ lọc khách hàng tồn tại không đồng nghĩa bộ lọc địa chỉ đã tồn tại.

Cũng không nên viết một guard rất rộng ngoài cùng rồi dùng các trường con bất kỳ mà không kiểm tra lại từng cấp phụ thuộc.

## 7. Có thể lồng if để giảm lặp đường dẫn

Phần khách hàng trong ví dụ có thể viết lại:

```xml
<if test="filter != null">
    <if test="filter.buyer != null">
        <if test="filter.buyer.id != null">
            AND b.id = #{filter.buyer.id}
        </if>

        <if test="filter.buyer.address != null">
            <if test="filter.buyer.address.city != null">
                AND a.city = #{filter.buyer.address.city}
            </if>
        </if>
    </if>
</if>
```

Đây là phương án thay thế cho các nhánh tương ứng, không thêm lặp cả hai cách trong cùng statement.

| Cách tổ chức | Điểm thuận lợi | Điều cần giữ |
| --- | --- | --- |
| Một test gồm chuỗi guard | Mỗi nhánh tự thể hiện đủ điều kiện | Có thể lặp đường dẫn dài |
| Nhiều if lồng nhau | Chia sẻ guard cho một nhóm | Dễ tăng độ sâu và khó di chuyển nhánh |

Khi di chuyển một `<if>` ra khỏi nhóm ngoài, nó có thể mất những guard trước đó. Hãy đánh giá lại cả đường dẫn thay vì chỉ sao chép test nhỏ bên trong.

Với cấu trúc quá sâu, một bộ lọc phẳng hoặc một bước chuẩn bị dữ liệu có thể dễ bảo trì hơn. Không cần giữ hình dạng JSON gốc đến tận Mapper nếu nó khiến SQL khó đọc.

## 8. Thử các trạng thái để thấy SQL thay đổi

### 8.1. Không có filter

```java
mapper.search(7L, null);
```

SQL chỉ có điều kiện tenant và thứ tự. Không có nhánh buyer/city/range được thêm.

### 8.2. Có filter nhưng không có buyer

```java
OrderSearchFilter filter = new OrderSearchFilter();
mapper.search(7L, filter);
```

Theo hợp đồng ví dụ, kết quả có cấu trúc bộ lọc giống trường hợp không có filter. Tuy nhiên, hai trạng thái vẫn có thể được phân biệt ở lớp API nếu nghiệp vụ cần.

### 8.3. Có buyer nhưng chưa có address

```java
BuyerFilter buyer = new BuyerFilter();
buyer.setId(20L);

OrderSearchFilter filter = new OrderSearchFilter();
filter.setBuyer(buyer);

mapper.search(7L, filter);
```

SQL thêm `AND b.id = ?`, không thêm điều kiện city.

### 8.4. Có thành phố nhưng không có buyer id

```java
AddressFilter address = new AddressFilter();
address.setCity("Da Nang");

BuyerFilter buyer = new BuyerFilter();
buyer.setAddress(address);

OrderSearchFilter filter = new OrderSearchFilter();
filter.setBuyer(buyer);

mapper.search(7L, filter);
```

SQL thêm `AND a.city = ?`. Không cần buyer id có dữ liệu mới được tìm theo thành phố của khách hàng, vì trong hợp đồng này hai tiêu chí có thể được cung cấp độc lập.

Nếu nghiệp vụ yêu cầu city chỉ hợp lệ khi có buyer id, đó là một quy tắc validation hoặc lựa chọn truy vấn khác cần được công bố. Không đưa thêm một guard phụ thuộc ngoài ý muốn chỉ vì các field nằm trong cùng đối tượng.

## 9. Null trong bộ lọc khác với NULL ở dữ liệu

Có ba trạng thái dễ nhầm:

| Trạng thái | Ý nghĩa trong ví dụ |
| --- | --- |
| `filter.buyer == null` | Không có điều kiện tùy chọn về khách hàng |
| `filter.buyer.address.city == null`, khi các cấp ngoài tồn tại | Không thêm điều kiện thành phố |
| Cột `a.city` trong một hàng SQL là NULL | Dữ liệu hoặc quan hệ phía cơ sở dữ liệu không có giá trị thành phố |

Bỏ điều kiện không có nghĩa chỉ lấy các hàng `IS NULL`. Nếu mục tiêu là “đơn hàng chưa có khách hàng”, cần biểu đạt trực tiếp:

```sql
o.buyer_id IS NULL
```

Nếu mục tiêu là “khách hàng có địa chỉ nhưng thành phố chưa được điền”, điều kiện cần phân biệt sự tồn tại của khách hàng/địa chỉ với giá trị city:

```sql
b.id IS NOT NULL
AND a.id IS NOT NULL
AND a.city IS NULL
```

Những yêu cầu này cần các lựa chọn đầu vào rõ ràng, không suy ra từ mọi đường dẫn null.

Tương tự, thêm `AND a.city = #{...}` với giá trị null không thay cho `IS NULL`; so sánh bằng với SQL NULL không có cùng ngữ nghĩa.

## 10. JOIN tùy chọn không bảo đảm cha luôn được giữ khi có bộ lọc

Truy vấn ví dụ dùng `LEFT JOIN` để khi không có bộ lọc buyer/city, đơn hàng chưa có các quan hệ đó vẫn được giữ.

Khi người dùng yêu cầu `city = 'Da Nang'`, điều kiện trong `WHERE` loại những hàng có `a.city` null. Đây là hành vi đúng cho hợp đồng “chỉ chọn các đơn có thành phố khớp”.

Đừng chuyển mọi điều kiện vào `ON` chỉ để giữ số đơn hàng. Nếu đặt điều kiện city vào `ON` mà không có điều kiện lọc cha tương ứng, các đơn không khớp vẫn có thể được trả về với phần địa chỉ null, làm đổi ý nghĩa tìm kiếm.

Guard null ở Java quyết định điều kiện có xuất hiện hay không. `JOIN`, `ON`, `WHERE` quyết định điều kiện đó tác động đến hàng SQL như thế nào. Cần kiểm tra cả hai tầng.

## 11. Chuẩn hóa và validation ở ranh giới ứng dụng

### 11.1. Chuỗi rỗng không tự trở thành null

Test chỉ dùng `city != null` vẫn thêm điều kiện nếu city là `""` hoặc `"   "`.

Có thể chuẩn hóa trước Mapper:

```java
if (filter != null
        && filter.getBuyer() != null
        && filter.getBuyer().getAddress() != null) {
    AddressFilter address = filter.getBuyer().getAddress();
    String city = address.getCity();

    if (city != null) {
        String normalized = city.trim();
        address.setCity(normalized.isEmpty() ? null : normalized);
    }
}
```

Hoặc ứng dụng có thể từ chối chuỗi trống thay vì bỏ bộ lọc. Hãy chọn một chính sách và giữ cùng ý nghĩa giữa API, validation và XML.

Không thêm lời gọi xử lý chuỗi vào `test` trước khi xác nhận đối tượng chứa chuỗi và chính chuỗi đó khác null.

### 11.2. Khoảng thời gian cần quy tắc hợp lệ

Các guard chỉ kiểm tra mốc có được cung cấp, chưa xác nhận khoảng có ý nghĩa:

```java
if (filter != null && filter.getCreatedRange() != null) {
    CreatedRange range = filter.getCreatedRange();

    if (range.getFromInclusive() != null
            && range.getToExclusive() != null
            && !range.getFromInclusive().isBefore(range.getToExclusive())) {
        throw new IllegalArgumentException("Khoảng thời gian không hợp lệ");
    }
}
```

Hợp đồng ví dụ từ chối khoảng có đầu bằng hoặc sau cuối. Nếu API muốn cho phép khoảng rỗng, cần quyết định khác có chủ đích.

Quy tắc đầu bao gồm/cuối không bao gồm giúp biểu đạt khoảng liên tiếp rõ ràng, nhưng không tự chuyển múi giờ hoặc diễn giải một ngày theo lịch cho ứng dụng.

### 11.3. Điều kiện bắt buộc không được biến thành tùy chọn

Trước lời gọi Mapper:

```java
if (tenantId == null) {
    throw new IllegalArgumentException("Thiếu tenantId");
}
```

Không đặt tenant trong một `<if test="tenantId != null">` nếu thiếu tenant là lỗi của yêu cầu. Bỏ điều kiện bắt buộc để tránh null có thể làm phạm vi truy vấn rộng hơn; guard null không phải lý do để chấp nhận mọi thiếu sót đầu vào.

## 12. Các kiểu giá trị cuối cần được kiểm tra đúng cách

### 12.1. Boolean nullable

Giả sử một mô hình khác có `filter.owner.enabled` kiểu `Boolean`:

```xml
<if test="filter != null
          and filter.owner != null
          and filter.owner.enabled != null">
    AND owner.enabled = #{filter.owner.enabled}
</if>
```

Ví dụ giả định tham số/schema có các thành phần đó. Giá trị false vẫn cần được liên kết; không dùng chính giá trị cờ làm test nếu null mới mang nghĩa không lọc.

### 12.2. Số 0

Với thuộc tính số nullable, dùng kiểm tra hiện diện như `!= null` và validation miền giá trị. Không kiểm tra `!= ''` như với chuỗi hoặc dùng số như một cờ boolean khi 0 có ý nghĩa hợp lệ.

### 12.3. Collection bên trong đối tượng nullable

Một ví dụ mở rộng:

```xml
<if test="filter != null
          and filter.buyer != null
          and filter.buyer.ids != null
          and filter.buyer.ids.size() > 0">
    AND b.id IN
    <foreach collection="filter.buyer.ids"
             item="buyerId"
             open="("
             separator=","
             close=")">
        #{buyerId}
    </foreach>
</if>
```

Cần bổ sung thuộc tính `ids` nếu sử dụng ví dụ. Cấu trúc trên có nghĩa null/rỗng thì bỏ bộ lọc; nếu đây là danh sách các khách hàng được chọn và rỗng phải trả rỗng, cần chính sách khác như chặn trước hoặc một nhánh điều kiện sai.

Kiểm tra đủ cấp null không tự chọn ý nghĩa đúng cho danh sách rỗng.

## 13. Tên tham số và tính ổn định của đối tượng đầu vào

### 13.1. Đường dẫn phải khớp @Param

Với:

```java
search(@Param("filter") OrderSearchFilter filter, ...)
```

thì `filter.buyer.id` bắt đầu từ tên đã đặt. Nếu đổi annotation sang `criteria`, cần đổi cả `test` lẫn `#{criteria.buyer.id}` tương ứng.

Nếu phương thức chỉ nhận trực tiếp một JavaBean không bọc `@Param`, đường dẫn thường bắt đầu từ thuộc tính của JavaBean, chẳng hạn `buyer.id`. Không tự thêm tên biến Java vào XML mà chưa xác định cách MyBatis nhận đối tượng tham số.

### 13.2. Không coi mọi ngôn ngữ biểu thức là giống nhau

`test` dùng OGNL theo cơ chế MyBatis, không phải Java, JavaScript hoặc Spring EL. Không mặc nhiên đưa cú pháp truy cập null tùy chọn của một ngôn ngữ khác vào Mapper rồi kỳ vọng nó được hỗ trợ.

Chuỗi guard `!= null and ...` dễ đọc và thể hiện rõ các điểm phụ thuộc.

### 13.3. Getter nên là thao tác đọc ổn định

MyBatis có thể truy cập thuộc tính trong lúc tạo SQL và xử lý tham số. Getter không nên vừa trả giá trị vừa thay cấu trúc bộ lọc, gọi dịch vụ ngoài hoặc làm phát sinh thay đổi khó dự đoán.

Không để luồng khác sửa `filter.buyer` hoặc các đối tượng con khi cùng yêu cầu đang tạo/thực thi statement. Một guard đúng tại thời điểm đánh giá không phải cơ chế đồng bộ hóa một đồ thị tham số đang bị thay đổi đồng thời.

Chuẩn bị bộ lọc hợp lệ, ổn định trước lời gọi Mapper giúp quan hệ giữa test và giá trị được liên kết dễ kiểm chứng hơn.

## 14. Giảm độ sâu khi mô hình quá khó đọc

Có thể chọn một kiểu đầu vào phẳng cho Mapper:

```text
OrderSearchCriteria
    buyerId
    buyerCity
    createdFromInclusive
    createdToExclusive
```

Lớp dịch vụ chuyển yêu cầu lồng nhau sang kiểu này sau validation. XML khi đó có ít đường dẫn và ít điểm có thể null hơn.

Một lựa chọn khác là thêm một phương thức kiểm tra nhỏ trên bộ lọc:

```java
public boolean hasBuyerCity() {
    return buyer != null
        && buyer.getAddress() != null
        && buyer.getAddress().getCity() != null;
}
```

Nếu phương thức nằm trong `OrderSearchFilter`, một test có thể là:

```xml
<if test="filter != null and filter.hasBuyerCity()">
    AND a.city = #{filter.buyer.address.city}
</if>
```

Đây là phương án thay thế cho guard dài, không phải cơ chế MyBatis tự tạo. Phương thức phải thuần đọc, có ý nghĩa rõ ràng và giữ cùng chính sách với phần SQL. Nếu nó còn kiểm tra chuỗi trắng hoặc quyền hạn ngầm, người đọc cần biết những điều đó thay vì chỉ thấy một tên quá tổng quát.

Không nhất thiết tạo lớp mới hoặc phương thức mới cho mọi đường dẫn ngắn. Chọn cách làm hợp đồng dễ hiểu và giảm những quy tắc bị nhân bản.

## 15. Kiểm thử các tầng có thể null

Các kiểm tra dưới đây là hướng dẫn thực hành, giả định framework kiểm thử, Mapper và dữ liệu đã được chuẩn bị.

Một bộ dữ liệu đại diện có thể là:

| Đơn | Tenant | Buyer | Address/city | created_at |
| --- | --- | --- | --- | --- |
| 100 | 7 | 20 | Da Nang | 2026-01-01 09:00 |
| 101 | 7 | 21 | Ha Noi | 2026-01-02 09:00 |
| 102 | 7 | NULL | Không có | 2026-01-03 09:00 |
| 200 | 8 | 20 | Da Nang | 2026-01-01 09:00 |

Chuẩn bị thêm một buyer không có address hoặc một address có city null nếu hợp đồng sử dụng những trạng thái đó.

### 15.1. Filter null vẫn giữ tenant

```java
List<OrderSummary> orders = mapper.search(7L, null);
assertEquals(3, orders.size());
```

Không có đơn tenant 8 xuất hiện. Số lượng ba ở đây phụ thuộc fixture đã nạp như bảng minh họa.

### 15.2. Có thành phố ở tầng sâu

```java
AddressFilter address = new AddressFilter();
address.setCity("Da Nang");

BuyerFilter buyer = new BuyerFilter();
buyer.setAddress(address);

OrderSearchFilter filter = new OrderSearchFilter();
filter.setBuyer(buyer);

List<OrderSummary> orders = mapper.search(7L, filter);
assertEquals(1, orders.size());
assertEquals(Long.valueOf(100L), orders.get(0).getId());
```

Ca này cũng xác nhận thiếu buyer id không tự làm bỏ điều kiện city.

### 15.3. Ma trận cần bao phủ

| Đầu vào | Kỳ vọng theo hợp đồng mẫu |
| --- | --- |
| filter null | Không có điều kiện tùy chọn |
| filter có nhưng buyer null | Không có điều kiện buyer/city |
| buyer có, id null, address null | Không có điều kiện buyer/city |
| buyer id có, address null | Chỉ thêm điều kiện id |
| address có, city null | Không thêm điều kiện city |
| city có, id null | Lọc theo city |
| buyer id và city đều có | Cả hai điều kiện cùng tham gia |
| range null | Không thêm điều kiện thời gian |
| range có, hai mốc null | Không thêm điều kiện thời gian |
| Chỉ có một mốc | Chỉ thêm một biên phù hợp |
| Có hai mốc hợp lệ | Lọc theo cả hai biên |
| Mốc cuối bằng created_at của dòng | Dòng bị loại do biên cuối không bao gồm |
| Chuỗi trắng hoặc khoảng ngược | Được chuẩn hóa/từ chối đúng chính sách |

Cần kiểm tra dữ liệu được lọc đúng, không chỉ kiểm tra “không ném lỗi”. Một guard quá chặt có thể tránh mọi lỗi truy cập null bằng cách bỏ luôn một điều kiện đáng lẽ phải được thêm.

Nếu có cấu trúc lồng nhau ở kết quả, kiểm thử ánh xạ kết quả là một phạm vi bổ sung. Nó không thay cho việc kiểm tra cấu trúc đầu vào và SQL động này.

## 16. Những lỗi thường gặp

| Hiện tượng | Nguyên nhân cần xem |
| --- | --- |
| Chỉ lỗi khi thiếu một nhóm con | Chưa bảo vệ một đối tượng trung gian |
| Có guard nhưng vẫn đọc đường dẫn chưa sẵn sàng | Guard đặt sau truy cập hoặc bảo vệ sai nhánh |
| XML thêm điều kiện khi không có giá trị | Chỉ kiểm tra đối tượng ngoài, chưa xét thuộc tính cuối |
| Có city nhưng không lọc | Guard vô tình yêu cầu thêm buyer id dù hợp đồng không cần |
| Filter rỗng làm query quá rộng | Thông tin bắt buộc bị coi là tùy chọn |
| Muốn tìm dữ liệu null nhưng nhận mọi dòng | Đã coi null ở đầu vào là yêu cầu IS NULL, trong khi XML bỏ điều kiện |
| Sai tên thuộc tính | Đường dẫn không khớp @Param hoặc getter JavaBean |
| Cột NULL trong LEFT JOIN làm mất dòng | Điều kiện WHERE đang lọc những dòng đó theo logic SQL |
| Nhiều if khó đọc | Mô hình đầu vào quá sâu hoặc các nhóm phụ thuộc chưa rõ |
| Cùng đầu vào nhưng tham số thay đổi bất thường | Getter có tác dụng phụ hoặc đối tượng bị sửa đồng thời |

Không giải quyết các lỗi đường dẫn bằng cách đổi `#{...}` thành `${...}`. Thay đổi đó làm mất cơ chế ràng buộc giá trị mà không sửa hợp đồng truy cập thuộc tính.

## 17. Bài tập thực hành

### Bài tập 1: guard theo từng cấp

Cho đường dẫn `filter.owner.department.code`. Liệt kê mọi đối tượng trung gian có thể null và viết một `<if>` có chuỗi guard từ ngoài vào trong.

### Bài tập 2: so sánh hai cách tổ chức

Viết lại cùng nhóm điều kiện bằng một test dài và các if lồng nhau. Chọn cách dễ hiểu hơn khi có ba trường cuối trong cùng department và giải thích những guard sẽ mất nếu chuyển một nhánh ra ngoài nhóm.

### Bài tập 3: null đầu vào và SQL NULL

Một bộ lọc địa chỉ có city null. Thiết kế riêng lựa chọn “không lọc city” và “chỉ tìm địa chỉ có city NULL”. Nêu điều kiện SQL và cách phân biệt địa chỉ không tồn tại với địa chỉ có trường city null.

### Bài tập 4: khoảng thời gian tùy chọn

Cho `filter.timeRange.startInclusive`, `endExclusive`. Viết guard, placeholder, validation và dữ liệu nằm chính xác ở biên đầu/cuối để kiểm tra hợp đồng.

### Bài tập 5: chọn mô hình đầu vào

Một yêu cầu có năm tầng đối tượng trước khi đến mã phòng ban. Đề xuất cách chuyển sang tiêu chí truy vấn phẳng hoặc một hàm kiểm tra nhỏ, rồi giải thích cách giữ ý nghĩa null và phạm vi bắt buộc nhất quán.

## 18. Ghi nhớ

Với thuộc tính lồng nhau có thể null, hãy kiểm tra từng đối tượng cần đi qua từ ngoài vào trong. Dùng guard ngắn mạch trong `test`, giữ đường dẫn placeholder khớp tham số và xác định rõ khi nào một bộ lọc được xem là đã cung cấp.

Null ở đầu vào không tự mang nghĩa SQL IS NULL. Giữ validation, điều kiện bắt buộc và logic JOIN/WHERE rõ ràng, rồi kiểm tra từng trạng thái bằng dữ liệu có thể làm lộ cả lỗi truy cập lẫn lỗi bỏ nhầm điều kiện.