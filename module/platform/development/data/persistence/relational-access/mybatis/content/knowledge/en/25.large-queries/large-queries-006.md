# Dùng Cursor để duyệt kết quả và đóng tài nguyên đúng lúc

`Cursor<T>` của MyBatis cho phép duyệt kết quả theo iterator mà không cần tạo một `List<T>` chứa toàn bộ kết quả ngay từ đầu. Nó phù hợp với các tác vụ đọc lớn như xuất dữ liệu hoặc xử lý tuần tự, nhưng giữ các tài nguyên JDBC trong suốt quá trình duyệt.

Vấn đề quan trọng không chỉ là đổi kiểu trả về của mapper. Cursor phải được tiêu thụ khi `SqlSession`, kết nối và giao dịch còn hợp lệ; sau đó phải được đóng cả khi đọc hết, dừng sớm hoặc xử lý lỗi. Hành vi lấy dữ liệu theo lô còn phụ thuộc JDBC driver và cấu hình fetch.

## 1. Cursor khác List ở đâu?

| Đặc điểm | List<T> | Cursor<T> |
|---|---|---|
| Thời điểm xây toàn bộ danh sách | Thường trước khi mapper trả kết quả | Ánh xạ trong quá trình duyệt |
| Truy cập ngẫu nhiên | Có thể theo index | Không phải mục tiêu sử dụng |
| Duyệt nhiều lần | Có thể nếu danh sách còn tồn tại | Không nên; cursor chỉ có một iterator để tiêu thụ |
| Phụ thuộc tài nguyên JDBC sau khi trả về | Kết quả thông thường đã vật chất hóa | Có, trong thời gian duyệt |
| Nghĩa vụ đóng | Không có thao tác close của danh sách | Phải đóng cursor và đúng phạm vi session/giao dịch |
| Bộ nhớ | Tăng theo toàn bộ kết quả được giữ | Có thể thấp hơn nếu driver lấy theo lô và ứng dụng không tích lũy |

Cursor không phải `java.util.stream.Stream` và không phải token phân trang của API. Nó là đối tượng đang gắn với việc đọc một tập kết quả trong tiến trình hiện tại.

```text
Mapper trả Cursor
      |
      v
Iterator lấy phần tử tiếp theo
      |
      v
Đọc/ánh xạ dữ liệu từ ResultSet
      |
      v
Ứng dụng xử lý và bỏ tham chiếu khi không còn cần
```

Lệnh SQL có thể đã được chuẩn bị và thực thi lúc mapper được gọi. Tính lười ở đây không có nghĩa cơ sở dữ liệu chỉ bắt đầu làm việc khi lần đầu gọi `next`, cũng không bảo đảm driver chưa nạp dữ liệu trước vào bộ đệm.

## 2. Quan hệ tài nguyên cần giữ

```text
Giao dịch hoặc phạm vi SqlSession
  |
  +-- Kết nối JDBC
        |
        +-- Statement
              |
              +-- ResultSet
                    |
                    +-- Cursor/iterator đọc kết quả
```

Đóng cursor chủ yếu kết thúc phần tài nguyên kết quả mà nó quản lý. Việc trả kết nối về pool còn phụ thuộc session và giao dịch. Vì vậy, không nên hiểu `cursor.close()` là thay thế cho việc kết thúc toàn bộ session hoặc giao dịch.

Ngược lại, session kết thúc trước thường khiến cursor không còn dùng được, ngay cả khi biến cursor vẫn tồn tại trong Java.

Ba đường kết thúc đều cần được xử lý:

- Đọc hết kết quả.
- Dừng giữa chừng theo nghiệp vụ.
- Có ngoại lệ trong lúc đọc hoặc xử lý một hàng.

`try-with-resources` giúp thực hiện việc đóng theo phạm vi cho cả ba trường hợp.

## 3. Mapper và result mapping đơn giản

Ví dụ dùng bảng đơn hàng có các cột `id`, `tenant_id`, `status`, `total_amount`. DTO chỉ giữ các trường cần xuất để giảm chi phí đối tượng.

```java
package example.orders;

import java.math.BigDecimal;

public class OrderExportRow {
    private long id;
    private BigDecimal totalAmount;

    public long getId() {
        return id;
    }

    public void setId(long id) {
        this.id = id;
    }

    public BigDecimal getTotalAmount() {
        return totalAmount;
    }

    public void setTotalAmount(BigDecimal totalAmount) {
        this.totalAmount = totalAmount;
    }
}
```

Mapper interface:

```java
package example.orders;

import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.cursor.Cursor;

public interface OrderExportMapper {
    Cursor<OrderExportRow> scanPaidOrders(@Param("tenantId") long tenantId);
}
```

Mapper XML:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="example.orders.OrderExportMapper">
    <resultMap id="exportRowResult" type="example.orders.OrderExportRow">
        <id property="id" column="id"/>
        <result property="totalAmount" column="total_amount"/>
    </resultMap>

    <select id="scanPaidOrders"
            resultMap="exportRowResult"
            resultSetType="FORWARD_ONLY"
            fetchSize="500"
            useCache="false">
        SELECT id, total_amount
        FROM orders
        WHERE tenant_id = #{tenantId}
          AND status = 'PAID'
        ORDER BY id ASC
    </select>
</mapper>
```

Các lựa chọn cần hiểu:

- `FORWARD_ONLY` phù hợp luồng duyệt tiến, không yêu cầu cuộn ngược result set.
- `fetchSize=500` là gợi ý fetch cho driver, không phải giới hạn tổng số hàng trả về.
- `useCache=false` thể hiện truy vấn này không nhằm tái sử dụng danh sách qua cấp hai; đường `queryCursor` không đọc/ghi cache kết quả như truy vấn thông thường trả `List`.
- `ORDER BY` tạo thứ tự ổn định phù hợp với tác vụ; nó vẫn cần chỉ mục/kế hoạch thực thi hợp lý.

Cursor không tự sửa một truy vấn join chậm, thiếu chỉ mục hoặc trả quá nhiều cột không cần thiết.

## 4. MyBatis thuần: đóng Cursor trước SqlSession

Với factory MyBatis thuần được cấu hình giao dịch JDBC, có thể mở session và cursor trong cùng một phạm vi:

```java
public long exportPaidOrders(
        SqlSessionFactory sqlSessionFactory,
        long tenantId,
        Writer writer) throws IOException {
    long exportedRows = 0;

    try (SqlSession session = sqlSessionFactory.openSession(false);
         Cursor<OrderExportRow> cursor = session
                 .getMapper(OrderExportMapper.class)
                 .scanPaidOrders(tenantId)) {

        for (OrderExportRow row : cursor) {
            writer.write(Long.toString(row.getId()));
            writer.write(',');
            writer.write(row.getTotalAmount().toPlainString());
            writer.write('\n');
            exportedRows++;
        }
    }

    return exportedRows;
}
```

Các import cần có gồm `Writer`, `IOException`, `Cursor`, `SqlSession` và `SqlSessionFactory`. Ví dụ giả định `total_amount` không null. Vì chỉ ghi hai giá trị số, ví dụ không trình bày quy tắc escape CSV cho các cột văn bản.

Tài nguyên được đóng theo thứ tự ngược khai báo: cursor trước, session sau. Nếu `writer.write` ném `IOException`, khối vẫn đóng cursor và session.

`openSession(false)` thể hiện session không auto-commit trong mô hình MyBatis/JDBC thuần. Cấu hình giao dịch thực tế của factory vẫn phải được kiểm tra; không mang cách mở session thủ công này vào một luồng Spring rồi mặc định nó tham gia giao dịch do Spring quản lý.

Phương thức nhận `Writer` do caller cung cấp nên không tự đóng nó trong ví dụ. Caller sở hữu việc flush/close writer theo ngữ cảnh file hoặc response. Quyền sở hữu tài nguyên cần rõ ràng ở cả phía dữ liệu vào lẫn nơi xuất dữ liệu.

## 5. Không trả Cursor sau khi session đã đóng

Ví dụ sai về vòng đời:

```java
public Cursor<OrderExportRow> loadCursor(SqlSessionFactory factory, long tenantId) {
    try (SqlSession session = factory.openSession()) {
        return session.getMapper(OrderExportMapper.class)
                .scanPaidOrders(tenantId);
    }
}
```

Phương thức trả đối tượng cursor nhưng `try-with-resources` đã đóng session trước khi caller duyệt. Biến Java vẫn có, tài nguyên phía dưới đã kết thúc.

Không sửa bằng cách bỏ `close()` rồi trả cursor mà không có hợp đồng sở hữu session. Cách đó đổi lỗi dùng tài nguyên đã đóng thành nguy cơ rò kết nối.

Một hợp đồng đơn giản hơn là để phương thức mở tài nguyên cũng thực hiện toàn bộ quá trình duyệt, hoặc truyền callback xử lý hàng bên trong phạm vi đó.

## 6. Spring: tiêu thụ Cursor bên trong giao dịch

Với MyBatis-Spring, mapper thường sử dụng `SqlSessionTemplate`. Nếu không có giao dịch bao phủ quá trình duyệt, session của lời gọi mapper có thể đã kết thúc sau khi mapper trả về; cursor không còn tài nguyên để tiếp tục đọc.

Cách thông thường là đặt cả mở và duyệt cursor trong một service có giao dịch:

```java
package example.orders;

import java.io.IOException;
import java.io.Writer;

import org.apache.ibatis.cursor.Cursor;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderExportService {
    private final OrderExportMapper orderExportMapper;

    public OrderExportService(OrderExportMapper orderExportMapper) {
        this.orderExportMapper = orderExportMapper;
    }

    @Transactional(readOnly = true)
    public long exportPaidOrders(long tenantId, Writer writer) throws IOException {
        long exportedRows = 0;

        try (Cursor<OrderExportRow> cursor =
                     orderExportMapper.scanPaidOrders(tenantId)) {
            for (OrderExportRow row : cursor) {
                writer.write(Long.toString(row.getId()));
                writer.write(',');
                writer.write(row.getTotalAmount().toPlainString());
                writer.write('\n');
                exportedRows++;
            }
        }

        return exportedRows;
    }
}
```

Service phải là bean Spring, được gọi qua proxy giao dịch phù hợp, và transaction manager phải quản lý datasource mà mapper dùng. Lời gọi nội bộ trong cùng đối tượng không tự đi qua proxy theo cơ chế proxy mặc định.

Không gọi `commit`, `rollback` hoặc `close` thủ công trên `SqlSessionTemplate`. Trong ví dụ, code chỉ đóng cursor do nó mở; session và giao dịch do Spring quản lý.

`IOException` là checked exception. Với phương thức chỉ đọc, quy tắc rollback không làm hoàn nguyên các byte đã ghi ra ngoài. Nếu bổ sung các lệnh ghi cơ sở dữ liệu vào cùng phương thức, cần thiết kế lại ranh giới và quy tắc rollback thay vì mặc định mọi ngoại lệ đều có cùng hành vi.

### 6.1. Annotation trên phương thức trả Cursor vẫn chưa đủ

Ví dụ sau vẫn có vấn đề:

```java
@Transactional(readOnly = true)
public Cursor<OrderExportRow> openCursor(long tenantId) {
    return orderExportMapper.scanPaidOrders(tenantId);
}
```

Giao dịch của phương thức có thể kết thúc ngay khi trả cursor. Nếu caller duyệt sau đó mà không có giao dịch ngoài phù hợp còn hoạt động, tài nguyên đã không còn trong phạm vi cần thiết.

Ranh giới giao dịch phải bao cả quá trình tiêu thụ, không chỉ lời gọi tạo cursor.

## 7. Callback bất đồng bộ và response streaming

Một controller có thể tạo callback xuất dữ liệu, còn framework thực thi callback sau khi phương thức controller đã trả về. Đặt `@Transactional` quanh việc tạo callback không bảo đảm giao dịch còn tồn tại khi cursor được duyệt.

Với `StreamingResponseBody` của Spring MVC, ý tưởng đúng là gọi service transactional từ bên trong callback:

```java
return outputStream -> {
    Writer writer = new BufferedWriter(
            new OutputStreamWriter(outputStream, StandardCharsets.UTF_8));

    orderExportService.exportPaidOrders(tenantId, writer);
    writer.flush();
};
```

Đoạn này minh họa phần callback; `tenantId` phải được xác định/kiểm tra theo ngữ cảnh truy cập của ứng dụng. Service được tiêm là bean Spring, và lời gọi transactional diễn ra ở luồng thực sự đọc dữ liệu.

Không mở cursor ở luồng request rồi chuyển nó sang một tác vụ khác để duyệt. Cursor, session và giao dịch JDBC theo luồng không phải một gói tài nguyên có thể chuyển tùy ý giữa các thread.

Nếu client ngắt kết nối, thao tác ghi có thể lỗi. Khối `try-with-resources` trong service phải bảo đảm cursor được đóng; kết thúc phạm vi giao dịch tiếp tục giải phóng session/kết nối theo hạ tầng Spring.

Việc client đã nhận một phần tệp không thể được rollback bằng giao dịch JDBC. Nếu cần kết quả xuất hoàn chỉnh trước khi cung cấp, có thể cần mô hình job tạo file trước rồi cho tải, thay vì truyền trực tiếp toàn bộ qua một request dài.

## 8. fetchSize và điều kiện của driver

Cursor giảm việc MyBatis xây một danh sách lớn, nhưng driver có thể vẫn nạp nhiều hoặc toàn bộ kết quả nếu không đáp ứng điều kiện fetch phù hợp.

Với PostgreSQL JDBC, cơ chế fetch theo lô thường cần fetch size dương và kết nối không ở auto-commit, cùng các điều kiện result set phù hợp. `fetchSize=500` đơn lẻ không nên được xem là bằng chứng rằng 500 là số hàng tối đa trong bộ nhớ của toàn bộ đường xử lý.

Các driver khác có cơ chế và tùy chọn riêng. Khi dùng MySQL hoặc một hệ quản trị khác, cần xác minh chế độ đọc theo cursor/streaming mà phiên bản driver đang dùng hỗ trợ, thay vì sao chép nguyên cấu hình của PostgreSQL.

Cách kiểm tra thực tế gồm:

- Dùng tập kết quả đủ lớn để quan sát khác biệt.
- Theo dõi heap và cách nó thay đổi trong quá trình đọc.
- Quan sát số lượt fetch hoặc hoạt động JDBC phù hợp với driver.
- Kiểm tra auto-commit và ranh giới giao dịch thực tế.
- Đo tác động của giá trị fetch size khác nhau lên độ trễ và bộ nhớ.

Fetch size nhỏ có thể tăng số lượt trao đổi; fetch size lớn có thể tăng bộ đệm. Không có một giá trị tối ưu chung cho mọi kích thước hàng và độ trễ mạng.

## 9. Cursor chỉ được tiêu thụ một lần

Cursor phục vụ một iterator. Không thiết kế code như sau:

```java
for (OrderExportRow row : cursor) {
    validate(row);
}

for (OrderExportRow row : cursor) {
    write(row); // Không phải danh sách có thể duyệt lại từ đầu.
}
```

Nếu cần kiểm tra rồi ghi từng hàng, làm trong cùng vòng lặp. Nếu cần hai lượt toàn bộ dữ liệu, phải thiết kế truy vấn lại hoặc một nơi lưu trung gian có dung lượng phù hợp.

Không dùng `parallelStream` để biến cursor thành xử lý đồng thời trực tiếp. Việc đọc JDBC cần giữ đúng vòng đời và thứ tự; nếu muốn pipeline song song, cần một tầng đệm có giới hạn và thiết kế rõ ai sở hữu việc đọc, xử lý lỗi và đóng tài nguyên.

## 10. Dừng sớm và trạng thái Cursor

Ví dụ dừng sau một số hàng:

```java
try (Cursor<OrderExportRow> cursor = mapper.scanPaidOrders(tenantId)) {
    int processed = 0;
    for (OrderExportRow row : cursor) {
        process(row);
        processed++;
        if (processed == 1000) {
            break;
        }
    }
}
```

`break` chỉ kết thúc vòng lặp; khối `try-with-resources` sau đó đóng cursor. Không cần đọc nốt hàng triệu hàng chỉ để tài nguyên được giải phóng.

Một số phương thức trạng thái:

| Phương thức | Ý nghĩa cần hiểu |
|---|---|
| `isOpen()` | Cursor đang ở trạng thái mở để duyệt; có thể chưa true ngay lúc mới được tạo trước khi bắt đầu lấy dữ liệu |
| `isConsumed()` | Kết quả đã được tiêu thụ hết theo quá trình đọc |
| `getCurrentIndex()` | Chỉ số phần tử đã đọc hiện tại; với trường hợp không có offset, trước khi đọc là -1 |

Đóng sớm không đồng nghĩa đã tiêu thụ hết. `isConsumed()` có thể vẫn false sau khi chủ động dừng giữa chừng.

Không dùng `isOpen()` làm điều kiện duy nhất để quyết định có bắt đầu vòng lặp không. Một cursor mới có thể chưa chuyển sang trạng thái mở dù hoàn toàn hợp lệ để duyệt.

## 11. ResultMap có collection cần thứ tự kết quả phù hợp

Đọc một DTO phẳng thường dễ kiểm soát hơn đọc đồ thị cha-con lớn. Nếu `resultMap` có collection từ kết quả join, MyBatis cần biết khi nào một đối tượng cha đã nhận đủ các hàng con.

Theo hợp đồng sử dụng cursor cho kiểu ánh xạ này, cần sắp xếp các hàng theo khóa định danh của result map và khai báo `resultOrdered=true` phù hợp:

```xml
<select id="scanOrdersWithLines"
        resultMap="orderWithLines"
        resultOrdered="true"
        resultSetType="FORWARD_ONLY"
        fetchSize="500">
    SELECT o.id AS order_id,
           l.id AS line_id,
           l.quantity
    FROM orders o
    LEFT JOIN order_line l ON l.order_id = o.id
    ORDER BY o.id, l.id
</select>
```

`orderWithLines` phải khai báo định danh cha/con và mapping tương ứng. `resultOrdered=true` là lời khẳng định rằng dữ liệu đã được sắp xếp để các hàng của một nhóm xuất hiện liền nhau; nó không tự chèn `ORDER BY` vào SQL.

Nếu các hàng cùng cha bị xen kẽ, không thể dựa vào cờ này để tự sửa thứ tự. Đồng thời, một đơn hàng có số lượng dòng hàng cực lớn vẫn có thể tạo một đồ thị đối tượng lớn dù chỉ trả từng đơn qua cursor.

Nếu mục tiêu là xuất dữ liệu theo dòng, DTO phẳng cho từng hàng có thể phù hợp hơn việc dựng toàn bộ collection.

## 12. Tránh N+1 và truy vấn lồng khi đang duyệt

Một mapper cursor đọc nhiều đơn hàng nhưng mỗi hàng lại kích hoạt truy vấn lấy khách hàng hoặc dòng hàng có thể tạo N+1. Các truy vấn lồng cũng có thể tương tác với cache và tài nguyên của cùng session.

Một số driver không cho phép tự do mở thao tác khác trên cùng kết nối khi result set đang được đọc. Vì vậy, không mặc định có thể vừa duyệt cursor vừa gọi mọi mapper ghi/đọc khác trên cùng connection mà không ảnh hưởng.

Nên xem xét:

- Join hoặc DTO chứa đủ trường cần dùng.
- Batch lookup có giới hạn và thiết kế tài nguyên rõ ràng.
- Tách đọc theo trang/lô nếu cần vừa đọc vừa ghi phức tạp.
- Tránh lazy loading làm phát sinh SQL khi đối tượng đã thoát khỏi phạm vi session.

Bản thân đường cursor không giữ danh sách kết quả thông thường trong cache truy vấn, nhưng các truy vấn lồng phát sinh vẫn có cơ chế và chi phí riêng. Không dùng một khẳng định “đã dùng Cursor thì không có cache/N+1” để bỏ qua việc đo SQL.

## 13. Bộ nhớ vẫn có thể tăng nếu ứng dụng tích lũy

Ví dụ làm mất lợi ích chính:

```java
List<OrderExportRow> allRows = new ArrayList<>();
for (OrderExportRow row : cursor) {
    allRows.add(row);
}
```

Cursor không thể giải phóng những đối tượng mà ứng dụng vẫn giữ. Tương tự, một hàng đợi không giới hạn, bộ đệm response lớn hoặc một bộ tổng hợp giữ mọi dữ liệu vẫn có thể làm heap tăng theo số hàng.

Thiết kế xử lý nên có lượng dữ liệu đang giữ được giới hạn: ghi từng hàng, tổng hợp với trạng thái nhỏ hoặc dùng lô có giới hạn. Với cột lớn như văn bản dài hoặc dữ liệu nhị phân, chỉ chọn khi tác vụ thực sự cần.

## 14. Chi phí giữ kết nối và giao dịch lâu

Một cursor duyệt chậm thường giữ kết nối trong suốt thời gian đó. Nếu xuất dữ liệu tới client chậm, thời gian giữ kết nối có thể dài hơn rất nhiều so với thời gian cơ sở dữ liệu tìm ra kết quả.

Cần theo dõi:

- Thời gian kết nối được giữ và số kết nối đang hoạt động.
- Thời lượng giao dịch đọc và ảnh hưởng lên cơ sở dữ liệu.
- Timeout ở statement, mạng và tầng ứng dụng.
- Lượng dữ liệu đang chờ ghi ra phía nhận.
- Hành vi khi job bị hủy hoặc client ngắt kết nối.

Không tăng pool vô hạn để bù cho mọi request xuất dữ liệu giữ một connection lâu. Có thể cần giới hạn số job đồng thời, chuyển sang job nền hoặc đọc theo các trang khóa khi yêu cầu nhất quán cho phép.

Cursor không tự tạo snapshot xuyên mọi điều kiện; dữ liệu nhìn thấy phụ thuộc câu SQL và mức cô lập/giao dịch của cơ sở dữ liệu.

## 15. Phân biệt Cursor của MyBatis với cursor phân trang

| Khái niệm | Cursor<T> của MyBatis | Cursor token của keyset pagination |
|---|---|---|
| Tồn tại ở đâu? | Đối tượng Java gắn với tài nguyên đang mở | Giá trị được truyền giữa các lần gọi |
| Giữ kết nối khi chờ lần tiếp theo? | Có trong quá trình duyệt | Thường không giữ kết nối giữa các request |
| Có thể gửi cho client để dùng sau? | Không | Có, theo hợp đồng API |
| Khôi phục sau khi tiến trình dừng? | Không bằng chính đối tượng này | Có thể dùng khóa/checkpoint phù hợp |

Nếu cần tác vụ có thể tiếp tục sau sự cố, `getCurrentIndex()` không tự trở thành một checkpoint SQL ổn định. Cần lưu khóa nghiệp vụ hoặc điểm tiếp tục phù hợp và xử lý khả năng trùng/lặp theo thiết kế.

Không tự retry toàn bộ luồng xuất đang gửi dở mà không xét các hàng hoặc byte đã được nơi nhận xử lý.

## 16. Kiểm thử vòng đời và giải phóng tài nguyên

Một kiểm thử có ý nghĩa cần dùng driver/cơ sở dữ liệu đại diện và đủ dữ liệu để phát hiện vấn đề. Mock `Cursor` không xác nhận fetch size hoặc việc trả kết nối về pool.

Các tình huống nên kiểm tra:

| Tình huống | Kỳ vọng |
|---|---|
| Duyệt hết | Đúng số hàng/thứ tự, tài nguyên được kết thúc |
| Không có hàng | Kết thúc sạch, không lỗi do giả định có phần tử |
| Dừng sớm bằng break | Cursor đóng và session/giao dịch kết thúc đúng |
| Consumer ném ngoại lệ | Tài nguyên vẫn được giải phóng |
| Writer ném IOException | Không giữ cursor/kết nối sau khi phạm vi kết thúc |
| Cursor thoát khỏi session | Test thể hiện đây là hợp đồng sai cần tránh |
| Gọi service qua proxy Spring | Giao dịch bao phủ cả quá trình duyệt |
| Callback xuất dữ liệu | Giao dịch mở ở luồng thực thi callback, không chỉ ở lúc tạo callback |
| Tập kết quả lớn | Heap không tăng theo toàn bộ số hàng nếu pipeline không tích lũy |
| ResultMap có collection | Đúng nhóm cha/con và dữ liệu được sắp xếp phù hợp |

Khi quan sát pool, cần đo sau khi toàn bộ phạm vi giao dịch đã kết thúc. Cursor đóng nhưng phương thức transactional vẫn đang chạy thì kết nối có thể vẫn thuộc giao dịch; điều đó không tự chứng minh rò rỉ.

Nếu kiểm thử nằm trong một giao dịch test kéo dài, nó có thể che việc service thực tế không giữ đúng ranh giới. Thiết kế test theo luồng gọi runtime và kiểm tra cả đường lỗi, không chỉ vòng lặp thành công.

## 17. Nguyên tắc sử dụng

Mở và tiêu thụ cursor trong cùng phạm vi session/giao dịch, đóng bằng `try-with-resources` và không chuyển đối tượng đó sang nơi không còn giữ tài nguyên hợp lệ. Xác minh chế độ fetch của driver thay vì chỉ nhìn giá trị `fetchSize` trong XML.

Giữ DTO và pipeline xử lý gọn, theo dõi thời gian giữ kết nối và chọn cách đọc theo lô khác nếu cần checkpoint hoặc tránh giao dịch dài. Khi quyền sở hữu tài nguyên được thể hiện rõ, Cursor giúp xử lý kết quả lớn mà không buộc MyBatis tạo một danh sách toàn bộ dữ liệu trong bộ nhớ.