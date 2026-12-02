# Phân biệt mô hình đọc bất biến với mô hình dùng cho cập nhật

Trong ứng dụng MyBatis, đối tượng nhận từ `SELECT` và đối tượng truyền vào `UPDATE` có thể cùng chứa `id`, `status` hoặc `version`, nhưng chúng phục vụ hai hợp đồng khác nhau. Mô hình đọc trả lời câu hỏi “dữ liệu hiện có hình dạng gì để phục vụ ca sử dụng này?”. Mô hình cập nhật trả lời câu hỏi “người gọi được phép yêu cầu thay đổi điều gì, với điều kiện nào?”.

Bất biến là đặc tính của một đối tượng Java sau khi được tạo. Nó không có nghĩa bản ghi trong cơ sở dữ liệu không bao giờ thay đổi. Một đơn hàng có thể được cập nhật nhiều lần, trong khi mỗi lần đọc tạo ra một snapshot bất biến riêng.

Bài học này dùng MyBatis để ánh xạ kết quả vào constructor, truyền tham số cập nhật qua command và kiểm soát xung đột bằng SQL. Mục tiêu là chủ động viết truy vấn, giữ hợp đồng đọc và ghi rõ ràng, đồng thời tránh biến DTO hiển thị thành một yêu cầu cập nhật toàn bộ dữ liệu.

## 1. Hai chiều ánh xạ, hai trách nhiệm

```text
Cơ sở dữ liệu -- SELECT / resultMap --> OrderView bất biến
                                             |
                                  hiển thị, tính toán, trả API

Yêu cầu nghiệp vụ --> ChangeOrderNote --> UPDATE có điều kiện
                                             |
                                  số dòng bị tác động
                                             |
                              SELECT lại khi cần kết quả mới
```

MyBatis thực thi statement mà ứng dụng gọi. Việc đọc một đối tượng rồi thay đổi nó trong Java không tự tạo ra câu `UPDATE`. Ngược lại, một đối tượng không có setter vẫn có thể cung cấp các giá trị đầu vào cho statement cập nhật thông qua getter.

| Khía cạnh | Mô hình đọc bất biến | Mô hình dùng cho cập nhật |
|---|---|---|
| Mục đích | Biểu diễn kết quả truy vấn tại một thời điểm | Biểu diễn thay đổi được yêu cầu |
| Nguồn dữ liệu | Cột và biểu thức trong `SELECT` | Đầu vào đã được kiểm tra, ngữ cảnh nghiệp vụ |
| Hình dạng | Có thể join, tổng hợp, đổi tên cột | Chỉ mang dữ liệu cần cho thao tác ghi |
| Trường chỉ hiển thị | Có thể có `customerName`, `totalLabel` | Thường không nhận các trường này |
| Trường kiểm soát | Có thể có `version` để người gọi biết snapshot | Có thể có `expectedVersion` để kiểm tra xung đột |
| Tính bất biến | Nên được giữ khi chia sẻ hoặc trả ra ngoài | Cũng có thể bất biến |
| Kết quả sử dụng | Một snapshot, danh sách hoặc projection | Số dòng cập nhật, kết quả nghiệp vụ hoặc snapshot mới |

Không nên phân loại theo quy tắc “đọc thì immutable, ghi thì mutable”. Một command bất biến giúp giữ nguyên ý định cập nhật từ lúc kiểm tra đến lúc thực thi SQL. Nếu cần một JavaBean có setter để phục vụ cơ chế persistence cụ thể, hãy xem đó là lựa chọn kỹ thuật bên trong, không phải yêu cầu bắt buộc của MyBatis cho mọi `UPDATE`.

## 2. Vì sao không nên dùng trực tiếp snapshot đọc để cập nhật?

Giả sử màn hình chi tiết đơn hàng đọc các thông tin sau:

```text
id = 42
customerName = "Nguyễn An"
status = "DRAFT"
note = "Giao giờ hành chính"
total = 1250000
version = 7
```

Người dùng chỉ sửa `note`. Trong thời gian màn hình đang mở, một tiến trình khác thay đổi tổng tiền và tăng `version` lên 8.

Nếu ứng dụng gửi toàn bộ snapshot cũ vào SQL dạng sau, nó có thể ghi đè tổng tiền mới bằng giá trị cũ:

```sql
UPDATE purchase_order
SET status = :status,
    note = :note,
    total = :total
WHERE id = :id;
```

Đây là ví dụ SQL khái niệm; mapper MyBatis thực tế dùng cú pháp `#{...}` để bind giá trị. Có hai vấn đề độc lập:

1. Phạm vi cập nhật quá rộng: thao tác sửa ghi chú không cần quyền sửa trạng thái hay tổng tiền.
2. Không có điều kiện phát hiện snapshot cũ: hệ thống không biết dữ liệu đã thay đổi từ lúc người dùng đọc.

Tách command nhỏ giải quyết vấn đề thứ nhất. Điều kiện phiên bản hoặc một cơ chế đồng thời phù hợp giải quyết vấn đề thứ hai. Bất biến của đối tượng Java tự nó không ngăn được lost update trong cơ sở dữ liệu.

Một projection đọc còn có thể chứa `customerName` lấy từ bảng khách hàng hoặc tổng số dòng hàng được tính bằng `COUNT`. Những giá trị đó không có quan hệ ghi ngược tự động về một bảng duy nhất. `resultMap` mô tả cách đọc dữ liệu, không xác lập chính sách ghi ngược toàn bộ đối tượng.

## 3. Xây dựng mô hình đọc bất biến bằng constructor

Ví dụ dùng các lớp trong package `com.example.orders`. Giả định bảng `purchase_order` có các cột `id`, `customer_id`, `status`, `note`, `total`, `version`; bảng `customer` có `id`, `name`. Các cột định danh, tổng tiền và phiên bản trong ví dụ không được `NULL`; `note` được phép `NULL`.

```java
package com.example.orders;

import java.math.BigDecimal;
import java.util.Objects;

public final class OrderView {
    private final Long id;
    private final String customerName;
    private final String status;
    private final String note;
    private final BigDecimal total;
    private final Long version;

    public OrderView(Long id, String customerName, String status,
                     String note, BigDecimal total, Long version) {
        this.id = Objects.requireNonNull(id);
        this.customerName = Objects.requireNonNull(customerName);
        this.status = Objects.requireNonNull(status);
        this.note = note;
        this.total = Objects.requireNonNull(total);
        this.version = Objects.requireNonNull(version);
    }

    public Long getId() { return id; }
    public String getCustomerName() { return customerName; }
    public String getStatus() { return status; }
    public String getNote() { return note; }
    public BigDecimal getTotal() { return total; }
    public Long getVersion() { return version; }
}
```

Lớp không có setter và chỉ giữ những giá trị cũng bất biến: `Long`, `String`, `BigDecimal`. Với cấu trúc này, người nhận không thể làm đổi snapshot qua API công khai của lớp.

Mapper đọc:

```java
package com.example.orders;

import org.apache.ibatis.annotations.Param;

public interface OrderReadMapper {
    OrderView findById(@Param("id") long id);
}
```

`findById` trả về `null` khi không có đơn hàng phù hợp. Lớp ứng dụng phải chuyển trường hợp đó thành kết quả “không tìm thấy” phù hợp với API của mình.

File XML tương ứng:

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
        "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="com.example.orders.OrderReadMapper">

    <resultMap id="orderViewMap"
               type="com.example.orders.OrderView"
               autoMapping="false">
        <constructor>
            <idArg column="order_id" javaType="java.lang.Long"/>
            <arg column="customer_name" javaType="java.lang.String"/>
            <arg column="order_status" javaType="java.lang.String"/>
            <arg column="order_note" javaType="java.lang.String"/>
            <arg column="order_total" javaType="java.math.BigDecimal"/>
            <arg column="order_version" javaType="java.lang.Long"/>
        </constructor>
    </resultMap>

    <select id="findById" resultMap="orderViewMap" useCache="false">
        SELECT o.id AS order_id,
               c.name AS customer_name,
               o.status AS order_status,
               o.note AS order_note,
               o.total AS order_total,
               o.version AS order_version
        FROM purchase_order o
        JOIN customer c ON c.id = o.customer_id
        WHERE o.id = #{id}
    </select>
</mapper>
```

`<constructor>` cho phép MyBatis truyền kết quả vào constructor. Ví dụ không dùng thuộc tính `name`, nên thứ tự và kiểu của các phần tử `idArg`/`arg` phải khớp constructor. Dùng tên lớp đầy đủ giúp phân biệt wrapper `Long` với primitive `long`. Xem [tài liệu constructor mapping của MyBatis](https://mybatis.org/mybatis-3/sqlmap-xml.html#constructor).

Các alias cột được ghi rõ để tránh nhầm `id` hoặc `name` khi join. `autoMapping="false"` giữ hợp đồng mapping tường minh. Nếu đổi thứ tự tham số constructor, cần cập nhật mapping tương ứng.

Giả định của truy vấn cũng là một phần hợp đồng đọc: `JOIN` này loại đơn hàng không có khách hàng tương ứng. Nếu nghiệp vụ cho phép khách hàng bị thiếu và cần `LEFT JOIN`, constructor phải chấp nhận `customerName` có thể `null` hoặc truy vấn phải cung cấp cách biểu diễn thay thế được thống nhất.

## 4. Command cập nhật diễn đạt đúng một ý định

Thao tác sửa ghi chú chỉ cần định danh đơn hàng, phiên bản người dùng đã đọc và giá trị ghi chú mới:

```java
package com.example.orders;

import java.util.Objects;

public final class ChangeOrderNote {
    private final Long orderId;
    private final Long expectedVersion;
    private final String newNote;

    public ChangeOrderNote(Long orderId, Long expectedVersion,
                           String newNote) {
        this.orderId = Objects.requireNonNull(orderId);
        this.expectedVersion = Objects.requireNonNull(expectedVersion);
        if (orderId <= 0 || expectedVersion < 0) {
            throw new IllegalArgumentException("Định danh hoặc phiên bản không hợp lệ");
        }
        if (newNote != null && newNote.length() > 500) {
            throw new IllegalArgumentException("Ghi chú vượt quá 500 ký tự");
        }
        this.newNote = newNote;
    }

    public Long getOrderId() { return orderId; }
    public Long getExpectedVersion() { return expectedVersion; }
    public String getNewNote() { return newNote; }
}
```

Trong hợp đồng này, `newNote = null` có nghĩa chủ động xóa ghi chú. Command không có `total`, `customerName` hoặc `status`, vì thao tác này không cần cập nhật các giá trị ấy.

```java
package com.example.orders;

public interface OrderWriteMapper {
    int changeNote(ChangeOrderNote command);
}
```

```xml
<?xml version="1.0" encoding="UTF-8" ?>
<!DOCTYPE mapper PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
        "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="com.example.orders.OrderWriteMapper">

    <update id="changeNote">
        UPDATE purchase_order
        SET note = #{newNote,jdbcType=VARCHAR},
            version = version + 1
        WHERE id = #{orderId}
          AND version = #{expectedVersion}
    </update>
</mapper>
```

MyBatis đọc getter của command để bind tham số. Đối tượng đầu vào không cần bị sửa trong quá trình này. `jdbcType=VARCHAR` làm rõ kiểu bind khi người gọi chủ động gửi `null`; `#{...}` tạo tham số cho prepared statement. Xem [tài liệu tham số và statement cập nhật](https://mybatis.org/mybatis-3/sqlmap-xml.html).

Sau khi câu lệnh thành công, `command.getExpectedVersion()` vẫn giữ phiên bản cũ. Điều đó đúng với ý nghĩa “phiên bản mà yêu cầu này kỳ vọng”. Phiên bản mới nằm trong cơ sở dữ liệu; nó không được MyBatis tự tăng trong command.

Với executor thực thi cập nhật thông thường, kiểm tra số dòng bị tác động:

- `1`: đơn hàng có phiên bản phù hợp và đã được cập nhật.
- `0`: không có bản ghi thỏa điều kiện; có thể đơn hàng không tồn tại, đã bị xóa hoặc đã đổi phiên bản.
- Lớn hơn `1`: không phù hợp giả định `id` là khóa duy nhất; cần xem lại schema hoặc SQL.

Không thể chỉ dựa vào `0` để kết luận chắc chắn đó là xung đột phiên bản. Nếu sản phẩm cần phân biệt “không tồn tại” với “đã thay đổi”, phải thiết kế thêm cách đọc và chính sách phản hồi; dữ liệu vẫn có thể tiếp tục thay đổi giữa các statement.

Ví dụ này dùng kiểm tra phiên bản do ứng dụng tự viết trong SQL. Chỉ thêm trường tên `version` vào một lớp Java không làm MyBatis tự áp dụng optimistic locking.

## 5. Snapshot cũ vẫn là snapshot cũ sau khi ghi

Lớp ứng dụng có thể trả snapshot mới bằng cách cập nhật rồi đọc lại trong cùng giao dịch. Trong Spring Boot đã tích hợp MyBatis-Spring và transaction manager phù hợp, lớp service có thể viết như sau:

```java
package com.example.orders;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderNoteService {
    private final OrderReadMapper readMapper;
    private final OrderWriteMapper writeMapper;

    public OrderNoteService(OrderReadMapper readMapper,
                            OrderWriteMapper writeMapper) {
        this.readMapper = readMapper;
        this.writeMapper = writeMapper;
    }

    @Transactional
    public OrderView changeNote(ChangeOrderNote command) {
        // Kiểm tra quyền truy cập đơn hàng trước khi thực hiện ghi.
        int changed = writeMapper.changeNote(command);
        if (changed != 1) {
            throw new IllegalStateException(
                    "Không thể cập nhật: đơn hàng không còn phù hợp với yêu cầu");
        }

        OrderView current = readMapper.findById(command.getOrderId());
        if (current == null) {
            throw new IllegalStateException("Không đọc được đơn hàng sau cập nhật");
        }
        return current;
    }
}
```

Ví dụ tập trung vào ranh giới đọc/ghi. Kiểm tra quyền, giới hạn dữ liệu và chuyển lỗi thành phản hồi nghiệp vụ cần được triển khai theo ứng dụng thực tế. `@Transactional` cần được gọi qua cơ chế proxy của Spring để có hiệu lực; mapper phải tham gia đúng giao dịch và cùng nguồn dữ liệu dự kiến.

Một đối tượng `OrderView` đã lấy trước đó vẫn giữ `note` và `version` cũ. Service trả về đối tượng mới; nó không sửa đối tượng cũ để giả lập trạng thái hiện tại. Nếu một màn hình tiếp tục giữ snapshot cũ, màn hình phải thay bằng kết quả mới hoặc tải lại dữ liệu.

Trong XML đọc, `useCache="false"` bỏ qua cache cấp hai cho truy vấn này. Hai mapper trong ví dụ có namespace khác nhau; khi bật cache cấp hai, cần thiết kế invalidation xuyên namespace thích hợp, chẳng hạn chia sẻ cache bằng `cache-ref`. Bất biến chỉ giúp tránh sửa nhầm đối tượng đã cache, không bảo đảm cache còn mới. Xem [tài liệu cache của MyBatis](https://mybatis.org/mybatis-3/sqlmap-xml.html#cache).

Nếu chọn `ExecutorType.BATCH`, không áp dụng trực tiếp logic kiểm tra `changed == 1` ngay sau từng lời gọi mapper như ví dụ này. Phải xử lý kết quả batch sau khi flush và kiểm tra hành vi driver. Ca cập nhật cần phát hiện xung đột ngay thường dễ triển khai hơn bằng executor không gom batch.

## 6. Không nhầm giá trị null với việc bỏ qua cập nhật

Mô hình đọc chỉ cần mô tả giá trị hiện có. Mô hình cập nhật từng phần còn phải diễn đạt sự hiện diện của một yêu cầu.

| Trạng thái đầu vào | Ý nghĩa nghiệp vụ | Hành động mong muốn |
|---|---|---|
| Không gửi trường `note` | Không yêu cầu sửa ghi chú | Không đưa cột `note` vào phần cập nhật |
| Gửi `note = null` | Chủ động xóa ghi chú | Ghi SQL `NULL` vào cột `note` |
| Gửi `note = "Gọi trước khi giao"` | Thay ghi chú | Ghi giá trị mới |

Một trường Java `String note` đơn lẻ thường không đủ phân biệt cả ba trạng thái nếu tầng nhận request làm mất thông tin trường có được gửi hay không.

Với `ChangeOrderNote`, bản thân việc gọi thao tác đã diễn đạt “cần sửa ghi chú”, nên `newNote` chỉ cần hai trạng thái: giá trị hoặc `null`. Nếu xây dựng một command PATCH gồm nhiều trường tùy chọn, có thể dùng cờ hiện diện riêng, kiểu wrapper ba trạng thái hoặc danh sách trường được cập nhật đã được kiểm soát.

Ví dụ dưới đây là đoạn XML minh họa cho một command khác có getter `isNoteSpecified()`, `getNewNote()`, `getOrderId()` và `getExpectedVersion()`:

```xml
<update id="patchOrder">
    UPDATE purchase_order
    <set>
        <if test="noteSpecified">
            note = #{newNote,jdbcType=VARCHAR},
        </if>
        version = version + 1
    </set>
    WHERE id = #{orderId}
      AND version = #{expectedVersion}
</update>
```

Phải từ chối PATCH không có thay đổi tại tầng ứng dụng nếu hợp đồng không cho phép cập nhật rỗng. Nếu thiếu kiểm tra này, đoạn SQL trên vẫn chỉ tăng phiên bản dù không thay đổi ghi chú.

`<set>` hỗ trợ ghép danh sách cột và bỏ dấu phẩy thừa; nó không quyết định ý nghĩa của trường vắng mặt hay `null` thay cho ứng dụng. Xem [tài liệu Dynamic SQL](https://mybatis.org/mybatis-3/dynamic-sql.html#trim-where-set).

Không nên dùng điều kiện `newNote != null` khi `null` là một giá trị cập nhật hợp lệ, vì thao tác xóa ghi chú sẽ bị bỏ qua. Cũng không nhận tên cột bất kỳ từ request rồi ghép bằng `${...}` để tạo chức năng PATCH; tập trường cho phép ghi cần được xác định rõ trong mã và SQL.

## 7. Mô hình cập nhật không thay thế quy tắc nghiệp vụ

Tách lớp là bước thiết kế hợp đồng, chưa phải cơ chế kiểm soát quyền đầy đủ.

- `orderId` xác định bản ghi, không chứng minh người gọi có quyền sửa bản ghi đó.
- `expectedVersion` bảo vệ trước thay đổi đồng thời theo giao thức phiên bản, không xác nhận trạng thái chuyển đổi là hợp lệ.
- Chỉ có getter không bảo đảm giá trị đầu vào đúng; constructor, validator và service vẫn phải kiểm tra dữ liệu.
- Command nhỏ giảm bề mặt ghi nhầm, nhưng SQL vẫn phải chỉ cập nhật các cột được phép.

Nếu ghi chú chỉ được sửa khi đơn hàng còn `DRAFT`, có thể thêm điều kiện nghiệp vụ ngay trong statement:

```sql
UPDATE purchase_order
SET note = ?, version = version + 1
WHERE id = ?
  AND version = ?
  AND status = 'DRAFT';
```

Điều kiện SQL này được đánh giá cùng thao tác ghi, tránh khoảng trống giữa một lần kiểm tra trạng thái và lần cập nhật sau đó. Khi có thêm điều kiện, kết quả `0` cũng có thể mang nghĩa trạng thái không còn cho phép thao tác. Service phải chọn chính sách lỗi phù hợp, không mặc định mọi thất bại đều là xung đột phiên bản.

Mọi đường ghi có liên quan phải tuân thủ giao thức phiên bản. Nếu một tác vụ nền đổi đơn hàng nhưng không tăng `version`, yêu cầu dựa vào snapshot cũ có thể không phát hiện được thay đổi đó.

## 8. Khi nào cần nhiều lớp riêng, khi nào có thể đơn giản hơn?

Không cần tách thành một hệ thống CQRS với hai cơ sở dữ liệu chỉ để có read model và command riêng. Hai lớp có thể dùng cùng một bảng, cùng datasource, cùng giao dịch và cùng module ứng dụng.

Nên tách rõ khi:

- Truy vấn đọc có join, số liệu tổng hợp hoặc trường chỉ để hiển thị.
- Mỗi thao tác ghi có tập cột và quyền riêng, như sửa ghi chú, đổi địa chỉ giao hàng, hủy đơn.
- Cần kiểm soát phiên bản, điều kiện chuyển trạng thái hoặc PATCH có giá trị `null`.
- API đọc và API ghi có vòng đời phát triển khác nhau.

Một màn hình quản trị CRUD nhỏ có thể dùng lớp chung nếu hợp đồng thực sự trùng nhau và SQL ghi được kiểm soát chặt. Quyết định này nên dựa trên ý nghĩa dữ liệu, không chỉ vì tên trường giống nhau. Khi bắt đầu phải gắn nhiều cờ như “trường này chỉ để đọc”, “trường kia không được cập nhật”, việc tách lớp thường giúp giảm nhầm lẫn.

Không nên dùng một DTO hàng chục trường với mọi giá trị có thể `null` để đại diện cho tất cả thao tác ghi. Các tên như `ChangeOrderNote`, `CancelOrder` hoặc `ChangeShippingAddress` làm lộ ý định rõ hơn một phương thức `save` chung.

## 9. Bất biến sâu và các điểm dễ bỏ sót

Một lớp có các field `final` nhưng chứa `List<MutableLine>` chưa chắc bất biến sâu. Bên ngoài có thể sửa danh sách hoặc sửa từng phần tử nếu lớp để lộ chúng. Khi mở rộng `OrderView` với danh sách dòng hàng, cần sao chép bảo vệ danh sách và dùng phần tử bất biến, hoặc chuyển dữ liệu sang cấu trúc bất biến ở ranh giới đọc.

Tương tự, tạo bản sao từ snapshot chỉ tạo thêm một giá trị Java. Đoạn mã có dạng `oldView.withNote("Mới")` không ghi dữ liệu vào cơ sở dữ liệu trừ khi ứng dụng gọi statement cập nhật tương ứng. Bản sao ấy cũng không mặc nhiên có `version` hợp lệ cho trạng thái sau commit.

Với thao tác tạo mới và khóa do cơ sở dữ liệu sinh, cần cân nhắc riêng: `useGeneratedKeys`/`keyProperty` hướng tới gán khóa trở lại đối tượng tham số. Không nên giả định MyBatis sẽ sửa được mọi command bất biến. Có thể sinh định danh trước ở ứng dụng, dùng đối tượng nội bộ có chỗ nhận khóa hoặc chọn cơ chế trả dữ liệu được cơ sở dữ liệu và phiên bản MyBatis hỗ trợ. Thiết kế này không làm mất giá trị của read model bất biến.

## 10. Các tình huống kiểm chứng quan trọng

Đây là các tình huống nên được hiện thực thành kiểm thử tích hợp với cơ sở dữ liệu và cấu hình mapper của dự án:

| Tình huống | Kết quả cần quan sát |
|---|---|
| Đọc đơn hàng có ghi chú | Constructor nhận đúng alias, kiểu và thứ tự tham số |
| Đọc đơn hàng có `note = NULL` | Tạo snapshot thành công với `getNote() == null` |
| Cập nhật bằng phiên bản hiện tại | Chỉ `note` thay đổi, `version` tăng một |
| Gửi command cùng phiên bản lần hai | Không cập nhật thêm; service xử lý kết quả không phù hợp |
| Hai người cùng đọc phiên bản 7 | Sau khi một người ghi thành công, yêu cầu còn lại không ghi đè âm thầm |
| Gửi `newNote = null` | Cột `note` trở thành SQL `NULL` |
| Đơn hàng không tồn tại | Không xem là cập nhật thành công |
| Đọc lại sau cập nhật | Snapshot mới chứa dữ liệu mới, snapshot cũ vẫn giữ giá trị cũ |
| PATCH không có trường được gửi | Bị từ chối hoặc xử lý đúng chính sách cập nhật rỗng đã công bố |
| Người gọi không có quyền sửa | Không thực hiện ghi trái phép dù biết `id` và `version` |

Khi kiểm thử đồng thời, nên dùng các kết nối hoặc giao dịch độc lập để mô phỏng hai người dùng. Chỉ gọi hai mapper liên tiếp trong một giao dịch không tái hiện đầy đủ tranh chấp thực tế.

Điểm cần giữ xuyên suốt là sự khác nhau giữa **một giá trị mô tả dữ liệu đã đọc** và **một yêu cầu thay đổi có điều kiện**. Với MyBatis, constructor mapping tạo snapshot; command cung cấp tham số; SQL xác định phạm vi ghi; giao dịch và kiểm tra đồng thời quyết định việc thay đổi có được chấp nhận hay không.