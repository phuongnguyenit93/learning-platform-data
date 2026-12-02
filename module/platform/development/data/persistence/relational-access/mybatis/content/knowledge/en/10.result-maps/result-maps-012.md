# Xác định khi nào đối tượng con nên được tạo bằng notNullColumn

Một câu `LEFT JOIN` vẫn trả bản ghi cha khi phía con không có dữ liệu. Trong kết quả JDBC, các cột phía con khi đó thường là NULL. Tuy nhiên, alias, biểu thức mặc định và cấu hình ánh xạ có thể khiến ứng dụng nhận một đối tượng con trông như tồn tại dù không có bản ghi con tương ứng.

Trong chương **resultMap** của MYBATIS, `notNullColumn` giúp khai báo rõ cột nào phải có ít nhất một giá trị khác NULL để một mapping con được xem xét tạo từ hàng kết quả. Cơ chế này hỗ trợ ứng dụng Java chủ động viết SQL mà vẫn biểu diễn đúng sự tồn tại của các quan hệ tùy chọn.

Bài học tập trung vào nested result mapping từ một truy vấn join: đơn hàng có hoặc không có địa chỉ giao hàng. Ví dụ SQL dùng PostgreSQL và các JavaBean thông thường.

## 1. Vấn đề nằm ở sự tồn tại của quan hệ

Giả sử ứng dụng cần cấu trúc:

```text
OrderView {
    id,
    code,
    shippingAddress: ShippingAddress hoặc null
}
```

Nếu đơn không có địa chỉ giao hàng, kết quả mong muốn là:

```text
shippingAddress = null
```

Một đối tượng như sau mang ý nghĩa khác:

```text
shippingAddress = {
    id: null,
    recipientName: null,
    line1: null,
    city: "Chưa cập nhật"
}
```

Đối tượng thứ hai có thể khiến tầng gọi tưởng rằng quan hệ địa chỉ tồn tại nhưng thiếu thông tin. Nó cũng có thể làm giao diện, kiểm tra nghiệp vụ hoặc dữ liệu API đi theo một nhánh khác.

Cần phân biệt hai câu hỏi:

1. Có bản ghi địa chỉ tương ứng hay không?
2. Nếu có, các thông tin mô tả của địa chỉ đã đầy đủ chưa?

Một trường mô tả như `city` không phải lúc nào cũng là dấu hiệu phù hợp để trả lời câu hỏi thứ nhất.

## 2. Hành vi mặc định và ảnh hưởng của biểu thức SQL

Theo cách dùng thông thường, MyBatis có thể tạo đối tượng con khi có giá trị được ánh xạ khác NULL. Nếu tất cả giá trị liên quan đều NULL, quan hệ có thể được biểu diễn bằng `null`, tùy cấu hình và cấu trúc mapping.

Nhưng SQL có thể thay đổi tình huống này:

```sql
COALESCE(a.city, 'Chưa cập nhật') AS address_city
```

Khi không có hàng địa chỉ ở phía phải của `LEFT JOIN`, `a.city` là NULL nhưng biểu thức vẫn trả chuỗi `Chưa cập nhật`. Một trường của đối tượng con vì thế có dữ liệu khác NULL.

Nếu ứng dụng để việc tạo đối tượng con dựa vào những giá trị như vậy, có thể nhận một địa chỉ không có ID chỉ vì một giá trị phục vụ hiển thị.

`notNullColumn` giúp tách quyết định tồn tại khỏi những giá trị hiển thị hoặc mặc định khác.

## 3. Cú pháp và ý nghĩa chính xác

Dạng không dùng prefix:

```xml
<association property="shippingAddress"
             resultMap="shippingAddressMap"
             notNullColumn="address_id"/>
```

Dạng dùng prefix:

```xml
<association property="shippingAddress"
             resultMap="shippingAddressMap"
             columnPrefix="address_"
             notNullColumn="id"/>
```

Ở dạng thứ hai, tên cần kiểm tra sau khi áp dụng prefix là `address_id`.

`notNullColumn` được dùng để kiểm tra dữ liệu cột trong hàng kết quả hiện tại. Nó không:

- Tạo ràng buộc `NOT NULL` trong cơ sở dữ liệu.
- Loại bản ghi cha khỏi kết quả.
- Kiểm tra rằng giá trị là `true`, lớn hơn `0` hay không rỗng.
- Thay thế quy tắc xác thực đầy đủ của đối tượng con.
- Tự chạy truy vấn để xác minh bản ghi phía con.

Khi điều kiện không đạt, MyBatis không đi tiếp theo đường tạo và liên kết đối tượng con của nested result mapping đó từ hàng hiện tại. Khi điều kiện đạt, quá trình ánh xạ con vẫn phải có kiểu đích, mapping và dữ liệu phù hợp.

## 4. Schema minh họa quan hệ tùy chọn một–một

```sql
CREATE TABLE purchase_order (
    order_id BIGINT PRIMARY KEY,
    order_code VARCHAR(40) NOT NULL
);

CREATE TABLE shipping_address (
    address_id BIGINT PRIMARY KEY,
    order_id BIGINT NOT NULL UNIQUE,
    recipient_name VARCHAR(100),
    line1 VARCHAR(200),
    city VARCHAR(100),
    FOREIGN KEY (order_id) REFERENCES purchase_order(order_id)
);

INSERT INTO purchase_order (order_id, order_code)
VALUES
    (1001, 'ORD-1001'),
    (1002, 'ORD-1002'),
    (1003, 'ORD-1003');

INSERT INTO shipping_address (
    address_id, order_id, recipient_name, line1, city
)
VALUES
    (5001, 1001, 'Nguyễn An', '12 Nguyễn Huệ', 'TP. Hồ Chí Minh'),
    (5003, 1003, NULL, NULL, NULL);
```

Ba trường hợp có ý nghĩa khác nhau:

| Đơn hàng | Dữ liệu phía địa chỉ | Kết quả mong muốn |
|---|---|---|
| `1001` | Có địa chỉ và có thông tin mô tả | Có đối tượng địa chỉ |
| `1002` | Không có hàng địa chỉ | `shippingAddress == null` |
| `1003` | Có hàng địa chỉ nhưng các trường mô tả NULL | Có đối tượng địa chỉ, vì bản ghi thực sự tồn tại |

Cột `address_id` là dấu hiệu ổn định trong ví dụ: nếu có hàng địa chỉ, nó không NULL theo khóa chính. Tên người nhận hoặc thành phố có thể NULL dù hàng địa chỉ tồn tại.

## 5. Mô hình Java

### 5.1. ShippingAddress

```java
package example.orders;

public class ShippingAddress {
    private Long id;
    private String recipientName;
    private String line1;
    private String city;

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public String getRecipientName() {
        return recipientName;
    }

    public void setRecipientName(String recipientName) {
        this.recipientName = recipientName;
    }

    public String getLine1() {
        return line1;
    }

    public void setLine1(String line1) {
        this.line1 = line1;
    }

    public String getCity() {
        return city;
    }

    public void setCity(String city) {
        this.city = city;
    }
}
```

### 5.2. OrderView

```java
package example.orders;

public class OrderView {
    private Long id;
    private String code;
    private ShippingAddress shippingAddress;

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public String getCode() {
        return code;
    }

    public void setCode(String code) {
        this.code = code;
    }

    public ShippingAddress getShippingAddress() {
        return shippingAddress;
    }

    public void setShippingAddress(ShippingAddress shippingAddress) {
        this.shippingAddress = shippingAddress;
    }
}
```

Quan hệ tùy chọn bắt đầu bằng `null`. Không khởi tạo sẵn `new ShippingAddress()` nếu hợp đồng muốn dùng `null` để biểu diễn không có địa chỉ.

Nếu lớp đã tự tạo đối tượng con trước khi mapping, việc MyBatis không tạo hoặc không liên kết một đối tượng mới không đồng nghĩa nó sẽ tự xóa đối tượng đã được lớp khởi tạo. `notNullColumn` không phải cơ chế khôi phục trạng thái mặc định của mọi bean.

## 6. resultMap với columnPrefix và notNullColumn

Interface:

```java
package example.orders;

import java.util.List;
import org.apache.ibatis.annotations.Param;

public interface OrderMapper {
    OrderView findById(@Param("id") Long id);

    List<OrderView> findAll();
}
```

Các mapping:

```xml
<resultMap id="shippingAddressMap"
           type="example.orders.ShippingAddress"
           autoMapping="false">
    <id property="id" column="id"/>
    <result property="recipientName" column="recipient_name"/>
    <result property="line1" column="line1"/>
    <result property="city" column="city"/>
</resultMap>

<resultMap id="orderMap"
           type="example.orders.OrderView"
           autoMapping="false">
    <id property="id" column="order_id"/>
    <result property="code" column="order_code"/>

    <association property="shippingAddress"
                 resultMap="shippingAddressMap"
                 columnPrefix="address_"
                 notNullColumn="id"/>
</resultMap>
```

Với `columnPrefix="address_"`, các tên được đối chiếu như sau:

| Khai báo trong mapping con | Cột kết quả thực tế |
|---|---|
| `column="id"` | `address_id` |
| `column="recipient_name"` | `address_recipient_name` |
| `column="line1"` | `address_line1` |
| `column="city"` | `address_city` |
| `notNullColumn="id"` | Kiểm tra `address_id` |

Đừng viết `notNullColumn="address_id"` trong đúng cấu hình có prefix này với giả định tên đã đầy đủ. Khi prefix được thêm vào, có thể thành một tên không tồn tại như `address_address_id`.

Nếu không dùng prefix, cần khai báo trực tiếp các nhãn đầy đủ một cách nhất quán trong mapping và điều kiện kiểm tra.

## 7. Truy vấn cung cấp các nhãn cột tương ứng

Các XML của ví dụ đặt trong:

```xml
<mapper namespace="example.orders.OrderMapper">
    <!-- Các resultMap và statement đặt trong phần tử này. -->
</mapper>
```

Có thể dùng một SQL fragment cho phần join:

```xml
<sql id="orderAddressColumnsAndJoin">
    SELECT
        o.order_id AS order_id,
        o.order_code AS order_code,
        a.address_id AS address_id,
        a.recipient_name AS address_recipient_name,
        a.line1 AS address_line1,
        COALESCE(a.city, 'Chưa cập nhật') AS address_city
    FROM purchase_order o
    LEFT JOIN shipping_address a ON a.order_id = o.order_id
</sql>

<select id="findById" resultMap="orderMap">
    <include refid="orderAddressColumnsAndJoin"/>
    WHERE o.order_id = #{id}
</select>

<select id="findAll" resultMap="orderMap">
    <include refid="orderAddressColumnsAndJoin"/>
    ORDER BY o.order_id
</select>
```

Cột `address_city` cố ý có giá trị mặc định để thể hiện vai trò của `notNullColumn`:

- Đơn `1002` vẫn có `address_city = 'Chưa cập nhật'` trong hàng SQL.
- Nhưng `address_id` là NULL nên association không được tạo từ hàng đó.
- Đơn `1003` có `address_id = 5003`, nên địa chỉ tồn tại dù thông tin mô tả còn thiếu; city nhận giá trị biểu thức của truy vấn.

Không nên dùng `COALESCE` lên chính cột đang kiểm tra tồn tại:

```sql
COALESCE(a.address_id, 0) AS address_id
```

Nếu làm vậy, hàng không có địa chỉ vẫn có một `address_id` khác NULL. Giá trị `0` không bị coi là NULL chỉ vì ứng dụng muốn dùng nó như một giá trị đặc biệt.

## 8. Danh sách nhiều cột có nghĩa là OR

Có thể khai báo:

```xml
notNullColumn="id,recipient_name"
```

Trong cấu hình có prefix `address_`, điều đó có nghĩa:

```text
address_id khác NULL
    HOẶC address_recipient_name khác NULL
```

Nó không yêu cầu cả hai cột đều có dữ liệu.

| Cột thứ nhất | Cột thứ hai | Điều kiện cho phép xét mapping con |
|---|---|---|
| NULL | NULL | Không đạt |
| Khác NULL | NULL | Đạt |
| NULL | Khác NULL | Đạt |
| Khác NULL | Khác NULL | Đạt |

Vì vậy, thêm một cột mô tả có default vào danh sách có thể làm điều kiện rộng hơn mong muốn. Nếu mục tiêu là xác định một hàng địa chỉ thật sự tồn tại, cột khóa chính không NULL thường rõ nghĩa hơn trong schema của ví dụ.

`notNullColumn` không kiểm tra sự đầy đủ của đối tượng. Một địa chỉ có ID nhưng thiếu tên người nhận có thể vẫn được tạo đúng theo dữ liệu; việc địa chỉ đó đủ điều kiện giao hàng hay không thuộc kiểm tra nghiệp vụ riêng.

## 9. Khi cần tất cả thành phần khóa đều có giá trị

Với một schema khác có khóa ghép, giả sử muốn chỉ cho phép mapping khi cả `tenant_id` và `address_no` của phía con đều khác NULL.

Khai báo hai tên trong `notNullColumn` không diễn đạt điều kiện AND đó. Có thể tính một cột dấu hiệu trong SQL:

```sql
CASE
    WHEN a.tenant_id IS NOT NULL
     AND a.address_no IS NOT NULL
    THEN 1
    ELSE NULL
END AS address_present
```

Sau đó, với prefix `address_`, dùng:

```xml
<association property="shippingAddress"
             resultMap="compositeAddressMap"
             columnPrefix="address_"
             notNullColumn="present"/>
```

Đây là minh họa cho một schema và mapping khóa ghép riêng, không phải thay trực tiếp tên cột vào bảng một khóa của ví dụ chính. `compositeAddressMap` vẫn phải ánh xạ đủ các thành phần khóa và dữ liệu cần thiết.

Điểm quan trọng là dấu hiệu phải có **NULL khi điều kiện không đạt**. Biểu thức sau không có cùng ý nghĩa:

```sql
CASE WHEN ... THEN 1 ELSE 0 END AS address_present
```

Cả `1` và `0` đều khác NULL, nên `notNullColumn` không phân biệt được điều kiện đúng/sai theo mong muốn. Tương tự, một giá trị boolean `FALSE` vẫn là giá trị khác NULL.

## 10. notNullColumn cũng hữu ích với collection từ join

Giả sử một DTO khác có `List<OrderItem> items`, và truy vấn dùng `LEFT JOIN` tới các dòng hàng. Một mapping dạng:

```xml
<collection property="items"
            ofType="example.orders.OrderItem"
            notNullColumn="item_id">
    <id property="id" column="item_id"/>
    <result property="sku" column="item_sku"/>
</collection>
```

giúp không xem hàng join có `item_id = NULL` là một phần tử thực sự của collection.

Đây là cấu trúc minh họa cho DTO có collection tương ứng; lớp `OrderView` của ví dụ chính chỉ có association địa chỉ.

Cần phân biệt:

- Association tùy chọn không có hàng con thường cần giá trị `null`.
- Collection không có phần tử thường cần một danh sách rỗng, không phải danh sách chứa một đối tượng toàn trường NULL.

`<id>` trong mapping con giúp nhận diện các phần tử khi dữ liệu join lặp lại. `notNullColumn` quyết định điều kiện tồn tại từ hàng kết quả. Hai khai báo có vai trò khác nhau và có thể cùng cần thiết.

## 11. Các thiết lập khác không thay thế điều kiện tồn tại

### 11.1. returnInstanceForEmptyRow

Thiết lập này liên quan việc có trả một đối tượng rỗng khi mọi giá trị của hàng đều NULL hay không. Nó có phạm vi rộng hơn một quan hệ cụ thể.

Trong ví dụ có `COALESCE(city, ...)`, dữ liệu phía địa chỉ không còn hoàn toàn NULL theo những giá trị được ánh xạ. Chỉ dựa vào chính sách hàng rỗng không biểu đạt được ý nghĩa “phải có address_id”.

`notNullColumn` làm điều kiện đó rõ ngay tại association cần kiểm soát. Khi điều kiện cho phép, mapping con vẫn cần hoạt động bình thường; một cột dấu hiệu khác NULL không tự bảo đảm mọi thuộc tính của con đã được điền.

### 11.2. callSettersOnNulls

Thiết lập gọi setter cho giá trị NULL không phải quyết định có tạo một quan hệ hay không. Nó không sửa một cột dấu hiệu đã bị thay NULL bằng `0`, cũng không tự xóa một đối tượng con do bean khởi tạo sẵn.

### 11.3. autoMapping

Tắt tự động ánh xạ giúp kiểm soát những thuộc tính nào được điền, nhưng một mapping tường minh vẫn có thể điền giá trị `COALESCE` vào một đối tượng con không mong muốn nếu điều kiện tồn tại chưa rõ.

Các cơ chế này cần được hiểu theo vai trò riêng thay vì dùng một thiết lập toàn cục để che một quan hệ đang thiếu hợp đồng.

## 12. Không sửa vấn đề mapping bằng cách vô tình loại bản ghi cha

Nếu thêm:

```sql
WHERE a.address_id IS NOT NULL
```

vào truy vấn danh sách, những đơn hàng không có địa chỉ bị loại khỏi tập kết quả. Đó không phải cùng hành vi với việc giữ đơn hàng và cho `shippingAddress = null`.

| Cách làm | Tác động |
|---|---|
| Điều kiện lọc trong SQL | Thay đổi tập hàng mà cơ sở dữ liệu trả về |
| `notNullColumn` trong association | Kiểm soát việc xét mapping con từ hàng đã được trả về |

Nếu nghiệp vụ muốn mọi đơn hàng, kể cả đơn chưa có địa chỉ, cần giữ điều kiện SQL phù hợp rồi khai báo association tùy chọn đúng cách.

Bài học này cũng không dùng `notNullColumn` như điều kiện chạy một truy vấn con tùy ý. Nó đang kiểm soát nested result mapping từ các cột của cùng hàng join. Với association dùng `select` để gọi truy vấn phụ, cần hiểu cơ chế tham số và tải quan hệ riêng của kiểu mapping đó.

## 13. Quan sát ba trường hợp tại điểm gọi

Đoạn mã sau giả định `SqlSessionFactory sqlSessionFactory` đã được cấu hình và mapper được đăng ký:

```java
try (org.apache.ibatis.session.SqlSession session =
         sqlSessionFactory.openSession()) {
    OrderMapper mapper = session.getMapper(OrderMapper.class);

    OrderView complete = mapper.findById(1001L);
    OrderView absent = mapper.findById(1002L);
    OrderView incomplete = mapper.findById(1003L);

    if (complete == null || absent == null || incomplete == null) {
        throw new IllegalStateException("Thiếu đơn hàng mẫu");
    }

    System.out.println(complete.getShippingAddress().getId());
    System.out.println(absent.getShippingAddress() == null);
    System.out.println(incomplete.getShippingAddress().getId());
    System.out.println(incomplete.getShippingAddress().getCity());
}
```

Kết quả mong muốn theo dữ liệu và SQL của ví dụ:

```text
5001
true
5003
Chưa cập nhật
```

Tầng gọi phải xử lý association có thể NULL trước khi dùng getter sâu hơn. Khi địa chỉ tồn tại nhưng thiếu thông tin, cần đi theo quy tắc nghiệp vụ tương ứng, không tự xem đó là quan hệ không có hàng.

## 14. Chẩn đoán những lỗi thường gặp

| Hiện tượng | Điều cần kiểm tra |
|---|---|
| Không có hàng con nhưng vẫn có đối tượng con | Cột default/COALESCE có làm mapping nhận giá trị khác NULL không; bean có khởi tạo sẵn con không |
| Có hàng con nhưng association lại NULL | Cột trong `notNullColumn` có thực sự được chọn, đúng alias và đúng prefix không |
| Driver báo không tìm thấy cột | Có lặp prefix như `address_address_id` hoặc dùng tên vật lý thay nhãn kết quả không |
| Danh sách nhiều cột vẫn cho phép một thành phần NULL | Đang hiểu OR thành AND hay không |
| Dấu hiệu `0` hoặc `FALSE` vẫn cho phép mapping | `notNullColumn` chỉ kiểm tra NULL, không kiểm tra đúng/sai |
| Collection chứa phần tử thiếu định danh | Cột kiểm tra tồn tại và `<id>` của phần tử đã phù hợp chưa |
| Đơn hàng biến mất sau một cách sửa | Đã đổi tập kết quả bằng WHERE thay vì chỉ kiểm soát association hay không |
| Mapping con có dữ liệu nhưng chưa hợp lệ nghiệp vụ | Có đang nhầm điều kiện tồn tại với kiểm tra đầy đủ dữ liệu không |

Hãy xem trực tiếp các nhãn cột và giá trị của hàng SQL cho cả trường hợp có và không có quan hệ. Một giá trị NULL trong bảng không nhất thiết còn là NULL sau các biểu thức của truy vấn.

## 15. Bài tập thực hành

Với schema và mapper của bài:

1. Đọc ba đơn hàng và xác định sự khác nhau giữa không có địa chỉ với có địa chỉ nhưng thiếu thông tin mô tả.
2. Trong một cấu hình thực hành riêng, bỏ `notNullColumn` khi vẫn giữ `COALESCE(address_city)`; đối chiếu đối tượng của đơn `1002`.
3. Giữ `notNullColumn="id"` và xác định tại sao prefix khiến cột được kiểm tra là `address_id`.
4. Thử danh sách hai cột và giải thích kết quả theo bảng OR.
5. Thiết kế một dấu hiệu AND cho khóa ghép và chỉ ra vì sao nhánh không đạt phải trả NULL thay vì `0`.
6. Phân tích hậu quả nếu `OrderView` tự tạo `new ShippingAddress()` ngay khi khởi tạo.
7. Mở rộng mô hình thực hành với collection dòng hàng và xác định ID nào dùng làm dấu hiệu tồn tại của từng phần tử.

Một điều kiện `notNullColumn` tốt dựa trên cột thể hiện sự tồn tại thật sự của đối tượng con trong hình dạng SQL đang dùng. Cột đó phải giữ đúng nhãn, prefix và ý nghĩa NULL, trong khi mapping còn lại tiếp tục mô tả định danh cùng các thuộc tính của đối tượng.