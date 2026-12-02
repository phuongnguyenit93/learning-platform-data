# Vai trò fetchSize và điều kiện phụ thuộc JDBC driver

`fetchSize` là gợi ý cho JDBC driver về số hàng nên lấy khi cần thêm dữ liệu từ một `ResultSet`. Trong MyBatis, có thể đặt giá trị này ở mức cấu hình hoặc statement để điều chỉnh cách đọc kết quả lớn.

Điều quan trọng là `fetchSize` không giới hạn tổng số hàng truy vấn và không tự biến kết quả `List` thành một luồng xử lý ít bộ nhớ. Hiệu quả thực tế phụ thuộc JDBC driver, chế độ kết nối, loại `ResultSet` và cách mã Java tiêu thụ dữ liệu.

## 1. fetchSize tác động ở tầng nào?

Một luồng đọc có nhiều lớp giữ hoặc xử lý dữ liệu:

```text
Cơ sở dữ liệu tạo kết quả
    |
    +-- JDBC driver nhận và đệm dữ liệu
            |
            +-- MyBatis đọc ResultSet và ánh xạ từng hàng
                    |
                    +-- ứng dụng giữ List hoặc xử lý dần
```

`fetchSize` liên quan chủ yếu tới cách driver lấy thêm hàng. Nó không trực tiếp điều khiển mọi vùng nhớ ở cả bốn lớp.

Ví dụ truy vấn trả 500.000 hàng và đặt `fetchSize=500`:

- Tổng kết quả vẫn có thể là 500.000 hàng.
- Driver có thể dùng thông tin 500 để điều phối lấy dữ liệu theo đợt nếu chế độ hiện tại hỗ trợ.
- Nếu Mapper trả `List<OrderRow>`, MyBatis vẫn có thể tạo danh sách chứa toàn bộ 500.000 đối tượng trước khi phương thức trả về.

Do đó, “đặt fetch size nhỏ” và “không giữ toàn bộ kết quả trong heap” là hai yêu cầu cần giải quyết riêng.

## 2. Phân biệt với LIMIT, kích thước trang và Cursor

| Công cụ | Mục đích chính | Có tự giới hạn tổng hàng SQL không? |
|---|---|---|
| `LIMIT`, `FETCH NEXT` hoặc cú pháp tương ứng | Giới hạn tập hàng truy vấn trả về | Có, theo cú pháp đã viết |
| Kích thước trang của API | Hợp đồng trả dữ liệu cho người gọi | Chỉ khi được triển khai thành giới hạn phù hợp |
| JDBC `fetchSize` | Gợi ý cách lấy thêm dữ liệu của ResultSet | Không |
| MyBatis `Cursor` | Cho ứng dụng duyệt kết quả dần | Không tự thêm giới hạn SQL |
| MyBatis `ResultHandler` | Xử lý kết quả qua callback | Không tự thêm giới hạn SQL |

Để đọc một truy vấn lớn với bộ nhớ ứng dụng được kiểm soát, thường cần kết hợp cách tiêu thụ dần với chế độ driver thực sự không đệm toàn bộ kết quả.

Ngược lại, một trang SQL chỉ 20 hàng có thể không cần một fetch size lớn. Việc tối ưu phụ thuộc lượng dữ liệu thật được đọc, không chỉ phụ thuộc tên setting.

## 3. Cấu hình trong MyBatis

### 3.1. Theo từng statement XML

```xml
<select id="scanOrders"
        resultType="example.order.OrderRow"
        fetchSize="500"
        resultSetType="FORWARD_ONLY"
        useCache="false">
    SELECT id, order_code, created_at
    FROM purchase_order
    WHERE created_at &gt;= #{from}
      AND created_at &lt; #{to}
    ORDER BY id
</select>
```

`fetchSize` của statement được dùng để cấu hình JDBC statement tương ứng. `FORWARD_ONLY` thể hiện nhu cầu đọc tiến; nó phù hợp với nhiều luồng quét dữ liệu nhưng vẫn cần kiểm tra điều kiện driver.

`useCache="false"` nhằm tránh cache cấp hai cho statement theo chính sách ví dụ; nó không phải công tắc bật streaming của driver.

### 3.2. Giá trị mặc định của MyBatis

```xml
<settings>
    <setting name="defaultFetchSize" value="500"/>
</settings>
```

Với cơ chế cấu hình tương ứng của MyBatis Spring Boot starter:

```yaml
mybatis:
  configuration:
    default-fetch-size: 500
```

Statement có thể có giá trị riêng thay cho mặc định. Không nhất thiết nên đặt một giá trị lớn cho mọi truy vấn, đặc biệt khi ứng dụng có cả truy vấn đơn hàng nhỏ, truy vấn LOB và tác vụ xuất dữ liệu.

Nếu không đặt fetch size, driver dùng hành vi mặc định của nó. Không nên coi mọi giá trị mặc định đều là cùng một số hàng trên tất cả driver.

### 3.3. Mapper annotation

```java
@Options(fetchSize = 500, resultSetType = ResultSetType.FORWARD_ONLY)
@Select("SELECT id, order_code FROM purchase_order ORDER BY id")
List<OrderRow> findAll();
```

`@Options` và `@Select` thuộc MyBatis; `ResultSetType` thuộc `org.apache.ibatis.mapping`. Ví dụ cấu hình fetch size hợp lệ ở mức annotation, nhưng kiểu trả `List` vẫn cho thấy ứng dụng yêu cầu tích lũy toàn bộ kết quả.

## 4. Giá trị 0, số dương và quy ước riêng của driver

Theo cách dùng JDBC thông thường, số dương là gợi ý kích thước lấy dữ liệu; giá trị 0 để driver chọn hành vi mặc định phù hợp.

Không suy luận rằng số dương luôn được tuân thủ đúng từng hàng, từng lượt mạng hoặc từng gói TCP. Driver có thể có bộ đệm, cơ chế prefetch hoặc điều kiện riêng.

Một số driver có quy ước đặc biệt ngoài cách dùng chung. Ví dụ Connector/J của MySQL có chế độ streaming sử dụng giá trị đặc biệt `Integer.MIN_VALUE` trong điều kiện statement phù hợp.

Đó là quy ước riêng của driver, không phải giá trị fetch size âm có thể đưa vào cấu hình dùng chung cho PostgreSQL, Oracle hoặc SQL Server. Giá trị không được hỗ trợ có thể bị từ chối hoặc có hành vi khác mong đợi.

## 5. PostgreSQL: cần kết hợp giao dịch và loại ResultSet

Với PostgreSQL JDBC driver, đọc theo cơ chế cursor từng đợt thường cần những điều kiện như:

- Kết nối không chạy ở chế độ auto-commit cho truy vấn đó.
- Fetch size là một số dương.
- ResultSet phù hợp với đọc tiến, thường là `TYPE_FORWARD_ONLY`.
- Câu lệnh và chế độ thực thi đáp ứng điều kiện cursor của driver.

Nếu chỉ đặt `fetchSize=500` nhưng vẫn dùng đường thực thi auto-commit không phù hợp, không nên kỳ vọng driver tự giữ một cursor giao dịch để lấy từng đợt như mong muốn.

Trong MyBatis-Spring, một phương thức `@Transactional` được cấu hình đúng có thể cung cấp ranh giới giao dịch cần thiết. Việc đọc cursor phải diễn ra khi giao dịch và kết nối vẫn còn mở.

```text
Bắt đầu giao dịch
    --> mở truy vấn/cursor
    --> lấy và xử lý dần kết quả
    --> đóng cursor
    --> hoàn tất giao dịch
```

`readOnly=true` có thể thể hiện ý định của tác vụ đọc, nhưng không thay thế điều kiện giao dịch thực sự đang hoạt động. Phương thức vẫn cần được gọi qua cơ chế proxy Spring phù hợp và dùng đúng transaction manager/nguồn dữ liệu.

## 6. MySQL Connector/J: phân biệt cursor fetching và streaming

Connector/J có các chế độ đọc kết quả khác nhau. Chỉ đặt một fetch size dương không đủ để suy luận rằng chế độ mặc định đã chuyển từ đệm toàn bộ sang lấy từng đợt.

### 6.1. Cursor fetching với kích thước dương

Một cấu hình minh họa cho đường cursor phù hợp của Connector/J có thể gồm:

```yaml
spring:
  datasource:
    url: jdbc:mysql://localhost:3306/app?useServerPrepStmts=true&useCursorFetch=true
```

Kết hợp với statement có fetch size dương và loại kết quả phù hợp, driver có thể dùng cơ chế cursor fetching. Những thuộc tính này cần được kiểm chứng với phiên bản Connector/J và cách tạo statement thực tế của ứng dụng.

Đừng coi URL này là thiết lập dùng chung cho mọi driver mang tên MySQL hoặc cho driver MariaDB. Các thư viện khác nhau có thể có thuộc tính và cơ chế khác nhau.

### 6.2. Streaming bằng giá trị đặc biệt

Connector/J cũng có chế độ streaming gắn với statement đọc tiến/chỉ đọc và fetch size đặc biệt `Integer.MIN_VALUE`. Đây là một hợp đồng riêng cần áp dụng đúng điều kiện của driver.

Trong chế độ streaming tương ứng, việc chạy một truy vấn khác trên cùng kết nối khi kết quả trước chưa được tiêu thụ hoặc đóng có thể bị hạn chế. Điều này liên quan trực tiếp tới nested select, lazy loading hoặc mã callback gọi thêm Mapper khi đang duyệt kết quả.

Không đổi sang giá trị đặc biệt ở cấu hình mặc định toàn cục chỉ để xử lý một tác vụ xuất lớn. Chọn statement và đường tiêu thụ dữ liệu phù hợp rồi kiểm chứng vòng đời kết nối.

## 7. Oracle và SQL Server: xem cả cơ chế đệm của driver

Với Oracle JDBC, fetch size có quan hệ với việc prefetch hàng và số lượt lấy dữ liệu. Cần xét kích thước hàng, các kiểu dữ liệu lớn và cách driver áp dụng cấu hình; không chỉ lấy một số lớn làm mặc định cho mọi truy vấn.

Với Microsoft JDBC Driver for SQL Server, các chế độ đệm phản hồi, loại ResultSet và cách dùng cursor có thể ảnh hưởng mạnh đến việc giữ dữ liệu. Một giá trị fetch size không phải toàn bộ chính sách đệm của driver.

Điểm chung cần giữ là kiểm chứng trên driver cụ thể. Hai ứng dụng cùng đặt `fetchSize=500` nhưng dùng hai hệ quản trị hoặc hai chế độ statement khác nhau có thể có lượng bộ nhớ, số lượt mạng và thời gian giữ tài nguyên rất khác.

## 8. Dùng Cursor trong phạm vi giao dịch đang mở

Mapper có thể trả `Cursor` để ứng dụng tiêu thụ dần:

```java
package example.order;

import java.time.LocalDateTime;
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.cursor.Cursor;

public interface OrderMapper {
    Cursor<OrderRow> scanOrders(@Param("from") LocalDateTime from,
                                @Param("to") LocalDateTime to);
}
```

Phương thức này tương ứng với statement `scanOrders` ở ví dụ XML. Model `OrderRow` có các thuộc tính ánh xạ phù hợp.

Service xử lý toàn bộ vòng đời bên trong phương thức giao dịch:

```java
@Service
public class OrderScanner {
    private final OrderMapper orderMapper;

    public OrderScanner(OrderMapper orderMapper) {
        this.orderMapper = orderMapper;
    }

    @Transactional(readOnly = true)
    public void scan(LocalDateTime from,
                     LocalDateTime to,
                     Consumer<OrderRow> sink) throws IOException {
        try (Cursor<OrderRow> cursor = orderMapper.scanOrders(from, to)) {
            for (OrderRow row : cursor) {
                sink.accept(row);
            }
        }
    }
}
```

`Consumer` thuộc `java.util.function`; `IOException` thuộc `java.io` vì cursor có thể cần xử lý lỗi đóng tài nguyên. Các annotation service/transaction thuộc Spring. Ví dụ giả định lời gọi đi qua proxy giao dịch và manager dùng cùng nguồn dữ liệu với Mapper.

Điểm quan trọng là cursor được duyệt và đóng trước khi phương thức kết thúc. Không trả cursor ra tầng gọi rồi để giao dịch đóng trước lúc bắt đầu duyệt.

`sink` cũng phải xử lý dần. Nếu callback chỉ thêm mọi `OrderRow` vào một danh sách lớn, ứng dụng vẫn giữ toàn bộ dữ liệu và làm mất lợi ích bộ nhớ ở tầng tiêu thụ.

## 9. Cursor của MyBatis chưa bảo đảm driver không đệm toàn bộ

`Cursor` giúp MyBatis không phải dựng ngay một `List` đầy đủ cho người gọi. Nhưng nếu driver đã nhận toàn bộ kết quả vào bộ đệm của nó, một phần lớn bộ nhớ vẫn có thể đã được sử dụng trước khi vòng lặp Java xử lý dần.

Vì vậy, cần kiểm tra cả hai phía:

```text
MyBatis tiêu thụ dần?
    +-- Có: Cursor hoặc ResultHandler phù hợp

Driver lấy/đệm dần?
    +-- Cần fetch size và các điều kiện riêng được thỏa
```

Nested result mapping còn có thể cần giữ trạng thái để dựng đồ thị đối tượng. Nếu tác vụ chỉ cần xuất dữ liệu phẳng, một model kết quả gọn với các cột cần thiết thường dễ kiểm soát hơn một đồ thị association/collection phức tạp.

Không dùng `fetchSize` để che việc truy vấn chọn quá nhiều cột hoặc tải các LOB lớn không cần thiết. Một hàng riêng lẻ rất lớn vẫn có thể gây áp lực bộ nhớ dù fetch size chỉ bằng 1.

## 10. Cân bằng lượt mạng và bộ nhớ

Fetch size nhỏ hơn có thể giảm lượng dữ liệu giữ cho mỗi đợt nhưng tạo nhiều lần lấy thêm dữ liệu. Fetch size lớn hơn có thể giảm số lượt lấy nhưng tăng lượng dữ liệu đệm và mức dùng bộ nhớ.

Một ước lượng sơ bộ:

```text
dữ liệu mỗi đợt ≈ số hàng mỗi đợt × kích thước dữ liệu một hàng
```

Nếu một hàng khoảng 2 KiB, 500 hàng tương ứng khoảng 1 MiB dữ liệu thô. Đây chưa tính bộ đệm driver, cấu trúc JDBC, đối tượng Java, chuỗi, collection và dữ liệu phụ của ánh xạ.

Không dùng công thức đó như giới hạn heap được bảo đảm. Nó chỉ giúp so sánh quy mô khi chọn những giá trị ứng viên để đo.

Một nhóm giá trị thử như 100, 500 và 2.000 có thể cho dữ liệu so sánh ban đầu, nhưng không có một con số tối ưu chung cho mọi câu truy vấn hoặc mọi đường truyền mạng.

## 11. Thời gian giữ kết nối cũng là một chi phí

Một luồng đọc dần có thể giữ kết nối, statement và giao dịch trong suốt thời gian tiêu thụ. Nếu nơi nhận dữ liệu chậm, tài nguyên cơ sở dữ liệu có thể bị giữ lâu dù heap ứng dụng đã giảm.

Ví dụ xuất dữ liệu trực tiếp tới một nơi nhận chậm có thể làm kết nối nằm trong pool ở trạng thái đang sử dụng lâu hơn nhiều so với thời gian đọc thô từ cơ sở dữ liệu.

Cần đo cả:

- Thời gian từ lúc mở truy vấn đến hàng đầu tiên.
- Tổng thời gian đọc và xử lý.
- Số kết nối đang dùng và thời gian chờ pool.
- Bộ nhớ driver cùng heap của tầng ứng dụng.
- Ảnh hưởng của giao dịch đọc dài lên cơ sở dữ liệu.

Với tác vụ quá dài, chia phạm vi bằng phân trang theo khóa hoặc xử lý theo các lô có ranh giới tài nguyên rõ ràng có thể phù hợp hơn một cursor sống rất lâu. Lựa chọn đó cần xét yêu cầu snapshot và khả năng chạy lại của tác vụ.

## 12. Kiểm chứng bằng driver và dữ liệu đại diện

Một phép thử hữu ích không chỉ kiểm tra statement có giá trị fetch size đúng. Cần chạy qua driver thật với đủ hàng và kích thước hàng đại diện:

| Kịch bản | Mục đích quan sát |
|---|---|
| Mapper trả List, thay đổi fetch size | Thấy việc tối ưu driver không loại bỏ danh sách đầy đủ ở ứng dụng |
| Cursor với điều kiện driver chưa phù hợp | Phát hiện khả năng driver vẫn đệm nhiều dữ liệu |
| Cursor với điều kiện driver phù hợp | Đo bộ nhớ và thời gian lấy dữ liệu dần |
| Dừng giữa chừng | Xác nhận cursor và tài nguyên được đóng đúng |
| Callback phát sinh lỗi | Xác nhận kết nối/giao dịch không bị giữ ngoài ý muốn |
| Kết quả có hàng lớn hoặc nested mapping | Đánh giá chi phí ngoài số lượng hàng đơn thuần |

Kiểm tra cấu hình runtime: driver nào được nạp, phiên bản nào, URL có các thuộc tính cần thiết không, giao dịch có thực sự hoạt động và ResultSet được tạo theo chế độ nào.

Không mock Mapper để kết luận fetch size làm giảm bộ nhớ của driver. Mock chỉ kiểm tra logic Java phía trên, không đi qua cơ chế lấy dữ liệu JDBC.

## 13. Những ngộ nhận cần tránh

| Ngộ nhận | Cách hiểu đúng |
|---|---|
| `fetchSize=500` khiến truy vấn chỉ trả 500 hàng | Tổng hàng vẫn do SQL quyết định |
| Có Cursor thì bộ nhớ luôn nhỏ | Driver hoặc tầng tiêu thụ vẫn có thể giữ nhiều dữ liệu |
| Một setting dùng giống nhau trên mọi driver | Điều kiện cursor, streaming và buffering phụ thuộc driver |
| `useCache=false` tự bật streaming | Cache cấp hai và chế độ đọc JDBC là hai vấn đề khác nhau |
| Giá trị càng lớn càng nhanh | Có đánh đổi giữa lượt lấy dữ liệu, bộ nhớ và cách driver xử lý |
| Có `@Transactional` trong mã là đủ | Phải có giao dịch thực sự qua proxy và đúng tài nguyên |
| Duyệt cursor sau khi service trả về vẫn an toàn | Phiên/giao dịch có thể đã đóng trước khi dữ liệu được đọc |

## 14. Cách lựa chọn thực tế

Trước tiên xác định tổng dữ liệu cần đọc bằng SQL và cách ứng dụng sẽ tiêu thụ kết quả. Nếu cần đọc dần, giữ vòng đời Cursor/ResultHandler trong phạm vi tài nguyên hợp lệ và kiểm tra các điều kiện của JDBC driver.

Sau đó chọn fetch size bằng phép đo, đồng thời theo dõi bộ nhớ, lượt lấy dữ liệu và thời gian giữ kết nối. Một cấu hình hiệu quả cần phối hợp SQL, MyBatis, driver và mã xử lý kết quả, thay vì chỉ đặt một con số trong XML.
