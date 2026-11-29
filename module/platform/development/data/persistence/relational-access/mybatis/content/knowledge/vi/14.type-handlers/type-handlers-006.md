# EnumOrdinalTypeHandler và rủi ro khi thay đổi thứ tự enum

Trong MYBATIS, ứng dụng chủ động viết SQL và khai báo cách ánh xạ tham số, kết quả về Java. Với enum, TypeHandler quyết định giá trị nào được lưu và cách dựng lại hằng enum khi đọc. `EnumOrdinalTypeHandler` dùng vị trí khai báo của hằng enum, thông qua `ordinal()`, làm giá trị số lưu trữ.

Cách này tạo một hợp đồng quan trọng: thứ tự khai báo enum trở thành một phần ý nghĩa của dữ liệu đã lưu. Đổi thứ tự hoặc chèn hằng vào giữa có thể khiến một số nguyên cũ được đọc thành một trạng thái khác mà SQL không báo lỗi.

Bài học thuộc chương **TypeHandler**, tập trung vào cơ chế ordinal, các kiểu thay đổi gây rủi ro, cấu hình Mapper và cách kiểm chứng tính tương thích giữa các phiên bản. Nội dung cũng liên quan đến migration, giao dịch và triển khai ứng dụng Java hoặc Spring Boot có nhiều phiên bản cùng hoạt động.

## 1. Mục tiêu

Sau bài học, bạn có thể:

- Giải thích `EnumOrdinalTypeHandler` ghi và đọc enum như thế nào.
- Phân biệt ordinal với tên, mã nghiệp vụ và nhãn hiển thị.
- Cấu hình handler tại một ánh xạ cụ thể hoặc đăng ký cho một enum.
- Phân tích hậu quả của chèn, đổi chỗ, xóa và nối thêm hằng enum.
- Viết kiểm tra dữ liệu cũ thay vì chỉ ghi–đọc trong cùng một phiên bản.
- Lập kế hoạch chuyển sang một biểu diễn ổn định khi cần.

## 2. Ordinal là vị trí bắt đầu từ 0

Một enum:

```java
package com.example.order;

public enum OrderStatus {
    CREATED,
    PAID,
    CANCELLED
}
```

Có bảng vị trí:

| Hằng enum | ordinal() |
| --- | --- |
| `CREATED` | 0 |
| `PAID` | 1 |
| `CANCELLED` | 2 |

`ordinal()` không được tính từ tên, không phải một mã trạng thái do bạn khai báo và không bắt đầu từ 1.

Ví dụ:

```java
System.out.println(OrderStatus.PAID.ordinal()); // 1
```

Nếu enum còn có constructor và thuộc tính `code`, `EnumOrdinalTypeHandler` không tự chuyển sang dùng `code`. Nó vẫn dựa trên vị trí của hằng.

## 3. Handler dùng số đó theo hai chiều

Luồng ghi khái quát:

```text
OrderStatus.PAID
    → ordinal() = 1
    → truyền số nguyên qua JDBC
    → cột lưu giá trị 1
```

Luồng đọc khái quát:

```text
Cột có giá trị 1
    → đọc số nguyên qua JDBC
    → chọn hằng tại vị trí 1 trong enum hiện được nạp
    → OrderStatus.PAID trong phiên bản ban đầu
```

Điểm quyết định nằm ở chữ **phiên bản hiện được nạp**. Dữ liệu số 1 không chứa thông tin rằng lúc ghi nó có tên PAID.

Với giá trị không nằm trong miền ordinal của enum đang dùng, handler không có một hằng hợp lệ để trả về và thao tác đọc có thể thất bại với lỗi được MyBatis bọc theo đường thực thi.

Ngược lại, một số vẫn nằm trong miền nhưng đã đổi ý nghĩa có thể được đọc thành công. Đây là loại lỗi khó nhận biết hơn vì cấu trúc SQL, kiểu JDBC và ràng buộc số đều có thể vẫn hợp lệ.

## 4. Ví dụ hoàn chỉnh với cấu hình tường minh

### 4.1. Schema

```sql
CREATE TABLE purchase_order (
    id BIGINT PRIMARY KEY,
    order_number VARCHAR(40) NOT NULL UNIQUE,
    status_ordinal INTEGER NOT NULL,
    CHECK (status_ordinal IN (0, 1, 2))
);
```

Tên `status_ordinal` làm rõ cột đang lưu vị trí, không phải một mã số nghiệp vụ tùy ý. Ràng buộc CHECK giới hạn miền số của phiên bản minh họa, nhưng không biết tên hằng Java tương ứng.

### 4.2. JavaBean

```java
package com.example.order;

public class OrderRecord {
    private Long id;
    private String orderNumber;
    private OrderStatus status;

    public Long getId() { return id; }
    public void setId(Long id) { this.id = id; }

    public String getOrderNumber() { return orderNumber; }
    public void setOrderNumber(String orderNumber) {
        this.orderNumber = orderNumber;
    }

    public OrderStatus getStatus() { return status; }
    public void setStatus(OrderStatus status) { this.status = status; }
}
```

### 4.3. Mapper interface

```java
package com.example.order;

import org.apache.ibatis.annotations.Param;

public interface OrderMapper {
    int insert(OrderRecord order);

    OrderRecord findById(@Param("id") Long id);
}
```

### 4.4. Mapper XML

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper
    PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
    "https://mybatis.org/dtd/mybatis-3-mapper.dtd">

<mapper namespace="com.example.order.OrderMapper">

    <resultMap id="orderRecordMap"
               type="com.example.order.OrderRecord"
               autoMapping="false">
        <id property="id" column="id" />
        <result property="orderNumber" column="order_number" />
        <result property="status"
                column="status_ordinal"
                javaType="com.example.order.OrderStatus"
                jdbcType="INTEGER"
                typeHandler="org.apache.ibatis.type.EnumOrdinalTypeHandler" />
    </resultMap>

    <insert id="insert">
        INSERT INTO purchase_order (
            id,
            order_number,
            status_ordinal
        )
        VALUES (
            #{id,jdbcType=BIGINT},
            #{orderNumber,jdbcType=VARCHAR},
            #{status,jdbcType=INTEGER,typeHandler=org.apache.ibatis.type.EnumOrdinalTypeHandler}
        )
    </insert>

    <select id="findById" resultMap="orderRecordMap">
        SELECT
            id,
            order_number,
            status_ordinal
        FROM purchase_order
        WHERE id = #{id,jdbcType=BIGINT}
    </select>

</mapper>
```

Handler được chỉ định cho cả ghi và đọc. `javaType` trong ánh xạ đọc công bố enum cần được dựng từ số nguyên.

Đối tượng đầu vào JavaBean có thuộc tính `status` kiểu cụ thể giúp MyBatis xác định loại enum. Với các cấu trúc tham số không thể suy ra kiểu rõ, chẳng hạn Map chứa giá trị null, cần công bố kiểu Java phù hợp thay vì giả định handler tự biết mọi enum.

Id được phía gọi cung cấp trong ví dụ. Các thuộc tính bắt buộc cần được kiểm tra trước khi gọi Mapper.

### 4.5. Giá trị thật được lưu

```java
OrderRecord order = new OrderRecord();
order.setId(100L);
order.setOrderNumber("ORD-100");
order.setStatus(OrderStatus.PAID);

mapper.insert(order);
```

Dòng lưu trữ:

```text
id = 100
order_number = ORD-100
status_ordinal = 1
```

Nếu nhìn trực tiếp cơ sở dữ liệu, cần bảng hợp đồng để hiểu số 1 mang nghĩa PAID. Tên enum không đi cùng số trong cột này.

## 5. Các cách đăng ký và phạm vi ảnh hưởng

Thay cho khai báo cục bộ ở từng điểm, có thể đăng ký cho một enum trong cấu hình MyBatis:

```xml
<typeHandlers>
    <typeHandler
        javaType="com.example.order.OrderStatus"
        handler="org.apache.ibatis.type.EnumOrdinalTypeHandler" />
</typeHandlers>
```

Khi dựa vào đăng ký, những ánh xạ thích hợp có thể chọn handler theo kiểu Java. Vẫn cần kiểm tra cách từng statement được cấu hình, đặc biệt nếu có ánh xạ cục bộ ghi đè hoặc những đường đọc/ghi dùng kiểu khác.

Một cấu hình toàn cục còn có thể chọn handler mặc định cho enum:

```xml
<settings>
    <setting name="defaultEnumTypeHandler"
             value="org.apache.ibatis.type.EnumOrdinalTypeHandler" />
</settings>
```

Hai ví dụ trên là những lựa chọn cấu hình có phạm vi khác nhau, không phải các bước bắt buộc phải bật cùng lúc.

Đổi handler mặc định toàn cục có thể tác động tới nhiều enum và nhiều cột đang lưu tên hoặc mã theo hợp đồng khác. Không dùng thay đổi toàn cục để sửa riêng một thuộc tính mà chưa đánh giá các Mapper còn lại.

Trong cấu hình thông thường của MyBatis, `EnumTypeHandler` là cách xử lý enum dựa trên tên. `EnumOrdinalTypeHandler` là một lựa chọn riêng; chỉ đặt thuộc tính Java thành enum không có nghĩa cơ sở dữ liệu tự chuyển sang lưu ordinal.

## 6. Chèn hằng ở giữa: lỗi có thể âm thầm

Phiên bản ban đầu:

```java
public enum OrderStatus {
    CREATED,     // 0
    PAID,        // 1
    CANCELLED    // 2
}
```

Một phiên bản mới thêm bước kiểm tra:

```java
public enum OrderStatus {
    CREATED,     // 0
    REVIEWING,   // 1
    PAID,        // 2
    CANCELLED    // 3
}
```

Bảng đối chiếu dữ liệu đã lưu:

| Giá trị DB cũ | Ý nghĩa khi được ghi | Phiên bản mới đọc thành |
| --- | --- | --- |
| 0 | CREATED | CREATED |
| 1 | PAID | REVIEWING |
| 2 | CANCELLED | PAID |

Các giá trị 0, 1, 2 vẫn là các ordinal hợp lệ của enum mới. Handler có thể đọc bình thường, nhưng đơn đã hủy bị hiểu thành đã thanh toán.

CHECK `IN (0,1,2)` của schema cũ không phát hiện được sai nghĩa khi đọc các dòng này. Nếu mã mới ghi CANCELLED với ordinal 3, schema cũ có thể từ chối; việc nới CHECK cho phép số 3 cũng chưa sửa ý nghĩa các số cũ.

Một thay đổi enum tưởng nhỏ đã trở thành thay đổi định dạng dữ liệu.

## 7. Đổi chỗ, xóa và nối thêm có hậu quả khác nhau

| Thay đổi | Điều có thể xảy ra với dữ liệu |
| --- | --- |
| Đổi chỗ hai hằng | Các số liên quan đổi nghĩa dù vẫn trong miền hợp lệ |
| Chèn hằng vào đầu/giữa | Những vị trí sau điểm chèn bị dịch |
| Xóa hằng ở giữa | Một số giá trị đổi nghĩa, một số có thể ra ngoài miền |
| Xóa hằng cuối | Những dòng lưu ordinal cuối không còn hằng để đọc |
| Nối thêm hằng cuối | Giá trị cũ giữ vị trí, nhưng giá trị mới có thể không đọc được ở phiên bản cũ |
| Đổi tên hằng, giữ nguyên vị trí | Ordinal không đổi; vẫn cần đánh giá ý nghĩa và các hợp đồng khác |

### 7.1. Xóa ở giữa có thể vừa sai nghĩa vừa báo lỗi

Ban đầu `CREATED, PAID, CANCELLED`, sau đó xóa PAID để còn `CREATED, CANCELLED`:

```text
DB 1 trước là PAID → giờ thành CANCELLED.
DB 2 trước là CANCELLED → không còn vị trí 2.
```

Không có một kiểu lỗi duy nhất cho mọi dòng sau thay đổi.

### 7.2. Nối thêm cuối chưa bảo đảm tương thích hai chiều

Thêm SHIPPED ở cuối giữ các ordinal 0, 1, 2 cũ. Mã mới đọc dữ liệu cũ có thể phù hợp về vị trí.

Nhưng nếu mã mới ghi ordinal 3, một instance cũ chỉ có ba hằng không có cách đọc vị trí đó. Rolling deployment, tác vụ nền, consumer hoặc phiên bản rollback vẫn có thể gặp lỗi.

Vì vậy, “thêm cuối không đổi dữ liệu cũ” không đồng nghĩa “toàn bộ hệ thống tương thích mọi phiên bản”.

### 7.3. Đổi tên không thay ordinal nhưng có thể đổi ý nghĩa

Ordinal giữ nguyên không chứng minh trạng thái nghiệp vụ giữ nguyên. Đổi PAID thành một tên khác nhưng đồng thời đổi cách xử lý trạng thái có thể là một migration ngữ nghĩa dù số không đổi.

Ngoài ra, JSON, message, log hoặc API có thể dùng tên enum. Một thay đổi an toàn với cột ordinal chưa chắc an toàn với những hợp đồng đó.

## 8. Rủi ro khi nhiều phiên bản cùng hoạt động

Giả sử phiên bản A dùng bảng vị trí cũ, phiên bản B dùng bảng có REVIEWING ở giữa.

```text
Phiên bản A ghi PAID = 1.
Phiên bản B đọc 1 thành REVIEWING.

Phiên bản B ghi PAID = 2.
Phiên bản A đọc 2 thành CANCELLED.
```

Cả hai đều có thể chạy SQL thành công. Một giao dịch chỉ bảo đảm các thao tác của nó theo cơ chế DB; nó không khiến hai tiến trình Java thống nhất lại bảng ordinal đang khác nhau.

Cũng không giải quyết bằng cách xóa cache đơn thuần. Cache có thể là một khía cạnh cần xử lý sau thay đổi dữ liệu, nhưng sai hợp đồng lưu–đọc vẫn tồn tại dù đọc trực tiếp từ DB.

Trước khi thay đổi định dạng, cần xác định các thành phần đọc/ghi:

- Các instance ứng dụng còn chạy phiên bản cũ.
- Tác vụ batch, cron và công cụ vận hành.
- Dịch vụ hoặc consumer khác cùng dùng dữ liệu.
- Script báo cáo, import/export và dữ liệu khôi phục.
- Khả năng rollback ứng dụng sau khi dữ liệu mới đã được ghi.

Ordinal là một phần hợp đồng lưu trữ chung, không chỉ chi tiết riêng trong một file enum.

## 9. Giá trị ngoài miền và null

### 9.1. Số không có hằng tương ứng

Nếu enum hiện có ba hằng, những số như -1 hoặc 99 không có vị trí hợp lệ. Handler không nên được kỳ vọng tự tìm một trạng thái gần nhất.

Một lỗi đọc rõ ràng thường dễ chẩn đoán hơn việc im lặng đổi mã không nhận diện thành một trạng thái có hành vi nghiệp vụ mạnh như PAID.

Tuy nhiên, không dựa vào lỗi ngoài miền như một cơ chế bảo vệ đầy đủ: số 1 có thể vẫn hợp lệ nhưng đã sai ý nghĩa sau khi đổi thứ tự.

### 9.2. Null không phải ordinal 0

Với cột nullable, SQL NULL cần được phân biệt với số 0 đại diện cho hằng đầu tiên. Khi đọc số nguyên qua JDBC, kiểm tra trạng thái null là phần quan trọng của handler; không tự viết một bộ chuyển đổi chỉ dùng `getInt()` rồi luôn lấy phần tử vị trí 0 cho giá trị null.

Khi ghi null, `jdbcType=INTEGER` có thể giúp driver biết kiểu null của cột. Cột NOT NULL trong ví dụ vẫn cần validation/ràng buộc; handler không vượt qua schema.

Không dùng CREATED làm giá trị thay thế cho mọi null hoặc mã sai nếu nghiệp vụ cần phân biệt chưa có trạng thái với trạng thái thật.

## 10. Vì sao một test ghi–đọc cùng phiên bản có thể bỏ sót lỗi?

Sau khi chèn REVIEWING, mã mới có thể:

```text
Ghi PAID → 2.
Đọc lại 2 → PAID.
```

Test round-trip vượt qua vì cả chiều ghi và đọc cùng dùng bảng ordinal mới. Nhưng dữ liệu cũ có `2 = CANCELLED` vẫn bị đọc thành PAID.

Do đó cần hai nhóm kiểm tra:

| Nhóm | Bảo vệ điều gì? |
| --- | --- |
| Ghi–đọc trong phiên bản hiện tại | Hai chiều handler và JDBC/schema hoạt động cùng nhau |
| Đọc fixture số đã lưu theo hợp đồng cũ | Ý nghĩa dữ liệu qua thời gian không bị đổi ngoài ý muốn |

Một fixture độc lập với enum hiện tại:

```sql
INSERT INTO purchase_order (id, order_number, status_ordinal)
VALUES (100, 'ORD-100', 0);

INSERT INTO purchase_order (id, order_number, status_ordinal)
VALUES (101, 'ORD-101', 1);

INSERT INTO purchase_order (id, order_number, status_ordinal)
VALUES (102, 'ORD-102', 2);
```

Những kỳ vọng theo hợp đồng cũ:

```java
assertEquals(OrderStatus.CREATED, mapper.findById(100L).getStatus());
assertEquals(OrderStatus.PAID, mapper.findById(101L).getStatus());
assertEquals(OrderStatus.CANCELLED, mapper.findById(102L).getStatus());
```

Các hàm assert thuộc framework kiểm thử, giả định Mapper và fixture đã được chuẩn bị. Nếu fixture cũng gọi `.ordinal()` của enum mới để sinh số, nó lại thay đổi theo mã và có thể che chính lỗi cần phát hiện.

Nếu ordinal đang là hợp đồng phải giữ, các assertion vị trí như `PAID.ordinal() == 1` còn có thể là một chốt phát hiện đổi định dạng sớm. Con số ở đây có ý nghĩa lưu trữ bên ngoài mã Java, không chỉ kiểm tra một chi tiết ngẫu nhiên của triển khai.

## 11. Các biểu diễn thay thế và đánh đổi

### 11.1. Lưu tên bằng EnumTypeHandler

Một cột chuỗi có thể lưu:

```text
CREATED
PAID
CANCELLED
```

Đổi thứ tự khai báo không đổi tên lưu trữ. Người vận hành cũng có thể đọc ý nghĩa dễ hơn so với 0, 1, 2.

Tuy nhiên, đổi tên hằng hoặc bỏ tên cũ vẫn là thay đổi hợp đồng dữ liệu nếu dùng tên làm biểu diễn. Không có handler nào tự làm mọi thay đổi enum tương thích.

### 11.2. Dùng mã ổn định do nghiệp vụ công bố

Một enum khác có thể tách mã khỏi vị trí:

```java
public enum StableOrderStatus {
    CREATED(10),
    PAID(20),
    CANCELLED(90);

    private final int databaseCode;

    StableOrderStatus(int databaseCode) {
        this.databaseCode = databaseCode;
    }

    public int getDatabaseCode() {
        return databaseCode;
    }

    public static StableOrderStatus fromDatabaseCode(int code) {
        switch (code) {
            case 10: return CREATED;
            case 20: return PAID;
            case 90: return CANCELLED;
            default:
                throw new IllegalArgumentException(
                    "Mã trạng thái không nhận diện: " + code
                );
        }
    }
}
```

Một TypeHandler cho chiến lược này phải ghi `getDatabaseCode()` và đọc bằng bảng tra mã tương ứng. Dùng `EnumOrdinalTypeHandler` với enum có field databaseCode vẫn lưu ordinal 0, 1, 2; nó không tự biết getter mã.

Mã ổn định cho phép sắp xếp lại source mà không đổi số lưu. Nhưng mã đã công bố vẫn cần được quản lý: không tái dùng số cũ cho nghĩa khác, không khai báo trùng và có chính sách cho mã không nhận diện/null.

### 11.3. Bảng trạng thái và khóa ngoại

Nếu trạng thái có metadata hoặc cần được quản lý như dữ liệu, có thể có bảng mã với khóa ổn định. Mô hình Java cần phản ánh yêu cầu thực tế; không phải mọi tập trạng thái có thể thay đổi bằng dữ liệu đều nên bị đóng cứng thành enum.

| Biểu diễn | Độc lập với thứ tự source? | Điều vẫn cần quản lý |
| --- | --- | --- |
| Ordinal | Không | Vị trí cố định, tương thích phiên bản |
| Tên enum | Có | Đổi tên/xóa tên, chuỗi cũ |
| Mã ổn định | Có | Bảng mã và ý nghĩa không được tái sử dụng sai |
| Khóa tới bảng trạng thái | Có nếu khóa ổn định | Schema, metadata và quy tắc nghiệp vụ |

## 12. Chuyển dữ liệu ordinal sang mã ổn định

Không chỉ đổi TypeHandler rồi triển khai. Cột cũ có số 1 mang nghĩa PAID; handler mã mới có thể mong số 20 cho PAID. Thay đổi một phía làm hợp đồng bị lệch.

Một kế hoạch cần bắt đầu bằng bảng ánh xạ được xác nhận:

```text
Định dạng cũ, theo phiên bản đã ghi dữ liệu:
    0 → CREATED
    1 → PAID
    2 → CANCELLED

Định dạng mới:
    CREATED   → 10
    PAID      → 20
    CANCELLED → 90
```

### 12.1. Kiểm kê trước khi chuyển

```sql
SELECT status_ordinal, COUNT(*)
FROM purchase_order
GROUP BY status_ordinal
ORDER BY status_ordinal;
```

Cần xác định có giá trị null/ngoài miền, có nhiều phiên bản đã ghi với những bảng ordinal khác nhau hay không và có đủ bằng chứng để giải thích các số hiện tại không.

Nếu trước đó đã có hai phiên bản cùng ghi cùng số với nghĩa khác, một CASE theo số có thể không phục hồi được dữ liệu. Cần tìm thêm version, lịch sử sự kiện, log hoặc nguồn nghiệp vụ để phân loại; không đoán từ thứ tự enum hiện tại.

### 12.2. Minh họa chuyển qua cột mới

Ví dụ SQL theo PostgreSQL, chỉ dành cho trường hợp bảng ánh xạ cũ đã được xác nhận:

```sql
ALTER TABLE purchase_order
ADD COLUMN status_code_v2 INTEGER;

UPDATE purchase_order
SET status_code_v2 = CASE status_ordinal
    WHEN 0 THEN 10
    WHEN 1 THEN 20
    WHEN 2 THEN 90
    ELSE NULL
END;
```

Dùng cột mới giúp giữ lại biểu diễn cũ trong giai đoạn đối chiếu. Nhánh ELSE NULL không phải chính sách hoàn tất cho dữ liệu không nhận diện; nó làm lộ những dòng cần xử lý trước khi áp dụng hợp đồng mới.

Kiểm tra tương quan:

```sql
SELECT status_ordinal, status_code_v2, COUNT(*)
FROM purchase_order
GROUP BY status_ordinal, status_code_v2
ORDER BY status_ordinal, status_code_v2;
```

Sau khi đối chiếu và xử lý dữ liệu không hợp lệ, mới đặt ràng buộc NOT NULL/CHECK phù hợp cho định dạng mới theo quy trình migration.

### 12.3. Phối hợp ứng dụng và dữ liệu

Các chiến lược có thể gồm dừng ghi trong một cửa sổ chuyển đổi hoặc mở rộng–chuyển tiếp–thu gọn với cột mới. Lựa chọn cần xét kích thước dữ liệu, khóa/giao dịch và khả năng nhiều phiên bản cùng chạy.

Cần xác định rõ:

- Phiên bản nào đọc cột nào ở từng giai đoạn.
- Có dual write hay không và hai cột được giữ nhất quán thế nào.
- Khi nào backfill hoàn tất và được đối chiếu.
- Khi nào bắt đầu ghi trạng thái mới mà phiên bản cũ chưa hiểu.
- Rollback mã ứng dụng có đọc được dữ liệu đã chuyển hay không.
- Khi nào có thể bỏ cột/handler cũ.

Không chạy lại một phép chuyển ordinal trên cột đã được chuyển sang mã như thể dữ liệu vẫn ở định dạng cũ. Mỗi bước cần có trạng thái và điều kiện áp dụng rõ ràng.

## 13. Khi hệ thống buộc phải tiếp tục dùng ordinal

Một hệ thống hiện hữu có thể chưa chuyển đổi ngay. Khi đó, cần xem bảng vị trí như hợp đồng lưu trữ:

- Công bố và kiểm tra ordinal đã được lưu.
- Không đổi chỗ hoặc chèn vào giữa một cách tùy ý.
- Không xóa hằng cũ khi dữ liệu vẫn dùng vị trí của nó; có thể cần giữ một hằng cũ không cho ghi mới theo quy trình rõ ràng.
- Nếu nối thêm cuối, đánh giá đọc dữ liệu mới bằng phiên bản cũ.
- Không tái dùng một vị trí cũ cho nghĩa mới.
- Có fixture dữ liệu lịch sử và kiểm tra các thành phần đọc/ghi khác.

Những biện pháp này làm hợp đồng được quản lý có chủ đích, không xóa đi sự phụ thuộc giữa vị trí source và dữ liệu.

Không cần chuyển mọi hệ thống sang một biểu diễn khác trong một lần sửa nhỏ. Nhưng mọi thay đổi enum đang lưu ordinal cần được đánh giá như thay đổi dữ liệu, không chỉ là chỉnh thứ tự trình bày code.

## 14. Ma trận kiểm thử nên có

Các ca sau là hướng dẫn kiểm thử trong ứng dụng, không phải những lệnh đã được chạy trong bài.

| Ca | Điều cần xác nhận |
| --- | --- |
| Ghi từng hằng hợp lệ | DB nhận đúng số theo hợp đồng |
| Đọc fixture số cố định | Giữ ý nghĩa dữ liệu lịch sử |
| Null khi được phép | Không bị biến thành hằng vị trí 0 |
| Số âm hoặc vượt miền | Báo lỗi/phản ứng đúng chính sách |
| Chèn/đổi thứ tự trong bản thử | Kiểm tra tương thích phát hiện sai nghĩa |
| Nối thêm cuối | Mã mới đọc cũ và mã cũ đọc mới được đánh giá riêng |
| Đổi handler cho một enum | Các đường ghi/đọc cùng áp dụng đúng chiến lược |
| Thay mặc định toàn cục | Những enum khác không bị đổi định dạng ngoài ý muốn |
| Migration | Đủ số dòng, đúng cặp mã cũ–mới, không còn dòng chưa xử lý |
| Rollback/rolling deployment | Không có hai bảng mã xung đột cùng ghi vào một cột |

CHECK constraint có thể chặn giá trị ngoài tập cho phép, nhưng không chứng minh số 1 vẫn có nghĩa PAID. Test phải có kỳ vọng ngữ nghĩa độc lập với bảng ordinal hiện tại.

Một vòng round-trip cũng chưa kiểm tra hết migration. Cần xác nhận dữ liệu tồn tại trước khi mã mới chạy, và các giá trị mới mà mã cũ có thể còn nhìn thấy.

## 15. Quy trình chẩn đoán trạng thái đọc sai

1. Xác định cột đang lưu ordinal, tên enum hay mã riêng.
2. Xem handler thực tế ở cả placeholder ghi và resultMap/đăng ký đọc.
3. Liệt kê thứ tự enum của các phiên bản đã và đang hoạt động.
4. Quan sát số thô trong DB, không chỉ JSON sau khi enum đã được dựng.
5. Đối chiếu dữ liệu đó với bảng hợp đồng tại thời điểm ghi.
6. Phân biệt số ngoài miền với số trong miền nhưng đổi nghĩa.
7. Xác định mức độ lan tới cache, message, báo cáo và thao tác nghiệp vụ.
8. Chọn cách sửa dữ liệu/mã dựa trên bằng chứng về nguồn ghi.

Không sửa bằng cách sắp enum lại cho một vài dòng “trông đúng” mà chưa kiểm kê toàn tập dữ liệu và các phiên bản ghi khác. Một thứ tự làm nhóm dữ liệu này đúng có thể làm nhóm dữ liệu khác sai.

## 16. Bài tập thực hành

### Bài tập 1: tính bảng ordinal

Cho enum `NEW, APPROVED, REJECTED`. Viết giá trị lưu cho mỗi hằng. Sau đó chèn `REVIEWING` ở vị trí thứ hai và đối chiếu cách mã mới đọc các số cũ 0, 1, 2.

### Bài tập 2: round-trip vẫn vượt qua

Thiết kế một ca ghi–đọc cùng enum mới vẫn thành công, nhưng một fixture số cũ bị đọc sai. Giải thích vì sao hai ca xác nhận hai hợp đồng khác nhau.

### Bài tập 3: tương thích nhiều phiên bản

Một phiên bản mới chỉ nối thêm hằng cuối. Xét riêng dữ liệu cũ được mã mới đọc, dữ liệu mới được mã cũ đọc và khả năng rollback. Nêu những điều kiện phải đáp ứng trước khi bắt đầu ghi ordinal mới.

### Bài tập 4: mã số độc lập

Tạo enum với mã 10, 20, 90. Mô tả chiều ghi/đọc của TypeHandler cho mã đó và giải thích vì sao EnumOrdinalTypeHandler không sử dụng getter mã.

### Bài tập 5: migration có bằng chứng

Lập bảng chuyển từ ordinal cũ sang mã mới, cách tìm dữ liệu không nhận diện và các phép đối chiếu trước khi đổi ứng dụng sang đọc cột mới. Xác định thông tin cần thêm nếu trước đây đã có nhiều thứ tự enum cùng ghi dữ liệu.

## 17. Ghi nhớ

`EnumOrdinalTypeHandler` lưu vị trí khai báo bắt đầu từ 0 và đọc theo vị trí của enum đang chạy. Thay đổi thứ tự có thể làm dữ liệu cũ đổi nghĩa mà không gây lỗi kiểu hoặc cú pháp SQL.

Hãy quản lý ordinal như hợp đồng dữ liệu, kiểm thử bằng fixture số cố định và đánh giá cả đọc cũ/ghi mới lẫn đọc mới/ghi cũ. Khi cần độc lập với thứ tự source, chọn biểu diễn ổn định và chuyển dữ liệu cùng cấu hình theo một kế hoạch nhất quán.