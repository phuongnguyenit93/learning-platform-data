# Tách an toàn luồng khỏi tính đúng đắn của giao dịch

Một thành phần truy cập dữ liệu có thể an toàn để nhiều luồng cùng gọi nhưng nghiệp vụ vẫn sai khi hai giao dịch cập nhật cùng dữ liệu. Ngược lại, một câu SQL có cơ chế chống xung đột đúng cũng không làm một `SqlSession` dùng chung giữa các luồng trở nên an toàn.

Trong MyBatis, cần giải quyết riêng hai câu hỏi: các đối tượng Java được chia sẻ như thế nào và cơ sở dữ liệu bảo vệ điều kiện nghiệp vụ giữa các giao dịch ra sao. Chỉ thêm `@Transactional`, đổi collection sang kiểu concurrent hoặc dùng một mapper proxy dùng chung chưa đủ để trả lời cả hai.

## 1. Hai phạm vi correctness khác nhau

| Phạm vi | Câu hỏi | Ví dụ lỗi |
|---|---|---|
| An toàn luồng của đối tượng Java | Nhiều luồng có làm hỏng hoặc trộn trạng thái của cùng đối tượng không? | Chia sẻ `DefaultSqlSession`, ghi đè trường tạm trong singleton service |
| Tính đúng đắn giữa giao dịch | Các thao tác đồng thời có giữ được bất biến dữ liệu không? | Hai giao dịch cùng bán lượng hàng vượt khả dụng |

Có thể hình dung:

```text
Nhiều thread
    |
    v
Hạ tầng Java an toàn để gọi đồng thời
    |
    v
Nhiều session/giao dịch độc lập
    |
    v
Cùng đọc và cập nhật một dữ liệu
    |
    v
Vẫn cần SQL, khóa, phiên bản và mức cô lập phù hợp
```

An toàn ở tầng trên không tự làm các giao dịch ở tầng dưới chạy tuần tự theo nghiệp vụ.

## 2. Những đối tượng MyBatis có thể chia sẻ ra sao?

| Thành phần | Cách sử dụng thông thường |
|---|---|
| `SqlSessionFactory` | Xây dựng ở giai đoạn khởi động rồi dùng lại để tạo session; không tùy tiện sửa cấu hình lúc nhiều luồng đang dùng |
| `DefaultSqlSession`/session MyBatis thuần | Không dùng chung giữa nhiều luồng; giữ trong phạm vi công việc phù hợp |
| Mapper lấy từ session MyBatis thuần | Gắn với session đó, không tách khỏi quy tắc vòng đời/an toàn luồng của session |
| `SqlSessionTemplate` của MyBatis-Spring | Được thiết kế cho việc dùng chung, điều phối session theo ngữ cảnh Spring |
| Mapper proxy qua tích hợp Spring | Có thể tiêm vào service dùng chung theo mô hình thông thường; session thực tế do hạ tầng điều phối |
| Bean/DTO trả về | Không tự bất biến hoặc tự an toàn khi nhiều luồng cùng sửa |

Điểm quan trọng là kiểu interface `SqlSession` không đủ nói lên mọi đặc tính. `DefaultSqlSession` và `SqlSessionTemplate` cùng liên quan tới API session nhưng có mô hình sử dụng khác nhau.

Không mở một session lúc khởi động, lấy mapper từ đó rồi đặt mapper vào một singleton cho tất cả request. Mapper đó vẫn gắn với session thuần đang bị chia sẻ.

## 3. Lỗi an toàn luồng ở Java

### 3.1. Dùng chung session thuần

Ví dụ sai về phạm vi sử dụng:

```java
SqlSession sharedSession = sqlSessionFactory.openSession();
InventoryMapper sharedMapper = sharedSession.getMapper(InventoryMapper.class);

// Nhiều tác vụ cùng dùng sharedMapper/sharedSession.
```

Các lời gọi có thể cùng tác động lên executor, cache cục bộ, statement và giao dịch của một session. Không coi session như một bộ điều phối thread-safe chỉ vì nó kết nối tới một cơ sở dữ liệu có khóa.

Với MyBatis thuần, mỗi luồng/công việc cần session riêng và chịu trách nhiệm commit, rollback, close. Với Spring, tiêm mapper được quản lý qua `SqlSessionTemplate` để dùng hạ tầng đúng thay vì tự giữ session dùng chung.

### 3.2. Trường tạm trong singleton service

Ngay cả khi mapper dùng template đúng, service vẫn có thể tạo race ở Java:

```java
@Service
public class UnsafeInventoryService {
    private int nextAvailableQuantity;

    public void change(...) {
        nextAvailableQuantity = calculate(...);
        // Luồng khác có thể ghi đè trường này.
        mapper.writeQuantity(..., nextAvailableQuantity);
    }
}
```

Đưa dữ liệu từng lần gọi vào biến cục bộ giúp loại một nguồn chia sẻ không cần thiết:

```java
int nextAvailableQuantity = calculate(...);
mapper.writeQuantity(..., nextAvailableQuantity);
```

Tuy nhiên, thay đổi này chỉ sửa trạng thái Java. Nếu `calculate` dựa trên số lượng đọc từ cơ sở dữ liệu rồi ghi lại sau đó, vẫn có thể còn race giữa các giao dịch.

## 4. Service không có trạng thái vẫn có thể làm mất cập nhật

Giả sử lượng hàng ban đầu là 10. Hai giao dịch đều muốn giữ 6 sản phẩm.

Luồng xử lý không an toàn:

```java
int available = inventoryMapper.findAvailable(skuId);
if (available < quantity) {
    throw new InsufficientStockException();
}
int remaining = available - quantity;
inventoryMapper.writeQuantity(skuId, remaining);
reservationMapper.insert(...);
```

SQL ghi dùng một giá trị đã tính ở Java:

```sql
UPDATE inventory
SET available_quantity = #{remaining}
WHERE sku_id = #{skuId};
```

Dòng thời gian có thể là:

| Bước | Giao dịch A | Giao dịch B |
|---|---|---|
| 1 | Đọc available = 10 | |
| 2 | | Đọc available = 10 |
| 3 | Tính remaining = 4 | Tính remaining = 4 |
| 4 | Ghi 4 và bản ghi giữ 6, commit | |
| 5 | | Ghi 4 và bản ghi giữ 6, commit |

Cuối cùng, hai bản ghi đã giữ tổng cộng 12, nhưng tồn khả dụng lại là 4. Hai lần `UPDATE` đều có thể tác động đúng một hàng.

Khóa ghi của cơ sở dữ liệu có thể tuần tự hóa thời điểm thực hiện hai lệnh cập nhật, nhưng lệnh thứ hai vẫn ghi một số 4 đã tính từ dữ liệu cũ. Việc phải chờ khóa không tự chạy lại toàn bộ logic Java.

Đây là lỗi nghiệp vụ giữa giao dịch, dù mỗi luồng có session riêng và service không có trường mutable.

## 5. @Transactional giải quyết tính nguyên tử của nhóm thao tác

Đặt hai mapper trong cùng giao dịch giúp bảo đảm:

```text
Giảm tồn thành công + ghi giữ hàng thành công -> cùng commit
Ghi giữ hàng thất bại                     -> rollback giảm tồn
```

Nhưng nó không mặc định biến mọi chuỗi `SELECT -> kiểm tra -> UPDATE` thành một thuật toán tuần tự. Mức cô lập và SQL vẫn quyết định những gì hai giao dịch có thể cùng quan sát hoặc thay đổi.

Có ba câu hỏi riêng:

1. Các bước của một nghiệp vụ có cùng commit/rollback không?
2. Hai nghiệp vụ đồng thời có giữ được bất biến không?
3. Các đối tượng Java có được dùng đúng phạm vi luồng không?

Một annotation giao dịch chủ yếu khai báo ranh giới cho câu thứ nhất; nó cần phối hợp với các cơ chế khác để trả lời các câu còn lại.

## 6. Cập nhật có điều kiện cho bất biến một hàng

Với tồn kho, có thể đưa phép trừ và điều kiện đủ hàng vào cùng statement:

```sql
UPDATE inventory
SET available_quantity = available_quantity - #{quantity}
WHERE sku_id = #{skuId}
  AND available_quantity >= #{quantity};
```

Khi statement tác động một hàng, điều kiện đã được thỏa theo cơ chế cập nhật/đồng thời của cơ sở dữ liệu. Giao dịch khác không dùng một số lượng đã đọc từ trước để ghi đè trực tiếp.

Schema minh họa:

```sql
CREATE TABLE inventory (
    sku_id BIGINT PRIMARY KEY,
    available_quantity INTEGER NOT NULL,
    CHECK (available_quantity >= 0)
);

CREATE TABLE stock_reservation (
    reservation_id VARCHAR(64) PRIMARY KEY,
    sku_id BIGINT NOT NULL,
    quantity INTEGER NOT NULL,
    CHECK (quantity > 0),
    FOREIGN KEY (sku_id) REFERENCES inventory(sku_id)
);
```

Mapper:

```java
package example.inventory;

import org.apache.ibatis.annotations.Param;

public interface InventoryMapper {
    int decreaseIfEnough(@Param("skuId") long skuId,
                         @Param("quantity") int quantity);
}
```

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE mapper
  PUBLIC "-//mybatis.org//DTD Mapper 3.0//EN"
  "https://mybatis.org/dtd/mybatis-3-mapper.dtd">
<mapper namespace="example.inventory.InventoryMapper">
    <update id="decreaseIfEnough">
        UPDATE inventory
        SET available_quantity = available_quantity - #{quantity}
        WHERE sku_id = #{skuId}
          AND available_quantity &gt;= #{quantity}
    </update>
</mapper>
```

`ReservationMapper.insert` cần một mapped statement chèn bản ghi giữ hàng với các tham số tương ứng.

Service:

```java
@Service
public class InventoryReservationService {
    private final InventoryMapper inventoryMapper;
    private final ReservationMapper reservationMapper;

    public InventoryReservationService(
            InventoryMapper inventoryMapper,
            ReservationMapper reservationMapper) {
        this.inventoryMapper = inventoryMapper;
        this.reservationMapper = reservationMapper;
    }

    @Transactional
    public void reserve(String reservationId, long skuId, int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException("Số lượng phải lớn hơn 0");
        }

        int affectedRows = inventoryMapper.decreaseIfEnough(skuId, quantity);
        if (affectedRows != 1) {
            throw new InsufficientStockException();
        }

        int insertedRows = reservationMapper.insert(
                reservationId, skuId, quantity);
        if (insertedRows != 1) {
            throw new IllegalStateException("Không ghi được yêu cầu giữ hàng");
        }
    }
}
```

`InsufficientStockException` trong ví dụ là runtime exception. Trường hợp 0 hàng có thể do SKU không tồn tại hoặc không đủ hàng; API có thể phân biệt thêm nếu nghiệp vụ cần, nhưng không được bỏ qua việc cập nhật thất bại.

Ví dụ giả định mapper dùng executor thông thường như `SIMPLE`, cơ sở dữ liệu có giao dịch phù hợp và hai mapper cùng datasource/giao dịch. Với `BATCH`, phải xử lý kết quả và thời điểm flush riêng, không áp dụng máy móc việc kiểm tra số hàng tức thời.

Điều kiện một hàng không tự bảo vệ mọi bất biến nhiều hàng, chẳng hạn một giới hạn tổng trên nhiều SKU. Phạm vi invariant phải khớp cơ chế được chọn.

## 7. Khóa lạc quan cho cập nhật dựa trên một phiên bản

Nếu nghiệp vụ cần đọc dữ liệu rồi tính thay đổi phức tạp, có thể dùng cột phiên bản:

```sql
UPDATE inventory
SET available_quantity = #{newQuantity},
    version = version + 1
WHERE sku_id = #{skuId}
  AND version = #{expectedVersion};
```

Nếu một giao dịch khác đã đổi phiên bản, lệnh tác động 0 hàng. Code phải xem đó là xung đột, không báo cập nhật thành công.

MyBatis không mặc định thêm điều kiện phiên bản vào mọi statement chỉ vì model có trường `version`. SQL, tham số phiên bản và cách xử lý số hàng phải được khai báo hoặc thực hiện bởi một thành phần tùy biến đã được kiểm chứng.

Khi retry, cần đọc lại trạng thái, kiểm tra lại điều kiện và tính lại thay đổi trong một lần thử phù hợp. Gửi lại nguyên giá trị tính từ phiên bản cũ không tự giải quyết xung đột.

Khóa lạc quan có thể phù hợp khi xung đột không quá thường xuyên và nghiệp vụ chấp nhận từ chối hoặc thử lại. Nó không thay thế tính nguyên tử giữa cập nhật tồn và bản ghi giữ hàng nếu cả hai vẫn phải cùng commit.

## 8. Khóa bi quan khi cần khóa trước lúc quyết định

Một lựa chọn khác là đọc có khóa trong cùng giao dịch:

```sql
SELECT available_quantity
FROM inventory
WHERE sku_id = #{skuId}
FOR UPDATE;
```

Sau đó kiểm tra và ghi trong khi khóa vẫn được giữ theo cơ chế của hệ quản trị. Muốn cách này có ý nghĩa:

- Lần đọc khóa phải thật sự đi tới cơ sở dữ liệu.
- Lệnh đọc và lệnh ghi phải nằm trong giao dịch phù hợp, dùng đúng datasource/session.
- Khóa phải tồn tại tới lúc hoàn tất công việc cần bảo vệ.
- Thứ tự lấy nhiều khóa cần nhất quán để hạn chế deadlock.

Một kết quả lấy từ cache không có tác dụng tạo khóa cơ sở dữ liệu. Truy vấn khóa cần được cấu hình để không bị cache cấp hai thay thế; đồng thời phải đánh giá cache cục bộ và đường gọi để bảo đảm câu SQL khóa được thực hiện khi cần. `useCache=false` chỉ điều khiển cấp hai, không phải lệnh tắt mọi cache.

Không giữ khóa trong khi chờ người dùng hoặc dịch vụ ngoài lâu. Khóa bi quan chuyển xung đột thành chờ đợi/khả năng deadlock và cần ngân sách thời gian phù hợp.

## 9. Ràng buộc cơ sở dữ liệu vẫn cần thiết

Một race khác là:

```text
A: kiểm tra mã yêu cầu chưa tồn tại
B: kiểm tra mã yêu cầu chưa tồn tại
A: chèn mã
B: chèn cùng mã
```

Kiểm tra trước ở Java không thay thế một ràng buộc duy nhất ở cơ sở dữ liệu. Primary key hoặc unique constraint là nơi bảo vệ tính duy nhất trước các nguồn ghi đồng thời.

Tương tự, `CHECK`, foreign key và các ràng buộc phù hợp giúp bảo vệ miền dữ liệu. Tuy nhiên, một `CHECK available_quantity >= 0` không tự phát hiện ví dụ ghi đè 4 ở phần trước: số 4 vẫn không âm dù tổng giữ hàng đã sai.

Cần dùng ràng buộc làm lớp bảo vệ đúng loại, kết hợp SQL/giao dịch để bảo vệ quan hệ nghiệp vụ rộng hơn.

## 10. synchronized và ConcurrentHashMap không thay khóa giao dịch

`synchronized` có thể phối hợp các luồng cùng truy cập một đối tượng trong cùng JVM. Nó không bao phủ một instance ứng dụng khác hoặc một tác vụ ghi trực tiếp vào cơ sở dữ liệu.

Nó cũng không tự gắn phạm vi khóa Java với thời điểm commit thật. Với proxy giao dịch, cần hiểu phần code nào chạy trước/sau khi khóa Java được giải phóng; chỉ thêm từ khóa vào một phương thức không mặc định khóa được giữ tới khi giao dịch đã kết thúc.

`ConcurrentHashMap` bảo vệ các thao tác theo hợp đồng của map. Nó không làm chuỗi đọc database rồi cập nhật nhiều bảng trở thành nguyên tử.

Có thể dùng cơ chế đồng bộ Java cho trạng thái nội bộ của ứng dụng, nhưng bất biến của dữ liệu dùng chung qua nhiều tiến trình thường cần được bảo vệ ở nơi mọi nguồn ghi cùng tuân thủ.

## 11. Giao dịch không tự đi sang luồng mới

Trong mô hình JDBC thông thường của Spring, giao dịch hiện hành gắn với ngữ cảnh thực thi theo luồng. Tạo tác vụ bằng executor hoặc `CompletableFuture` không tự đưa tác vụ đó vào giao dịch của caller.

```text
Thread A: @Transactional
    |
    +-- gửi tác vụ sang Thread B
            |
            +-- gọi mapper

Không được mặc định A và B cùng một giao dịch JDBC.
```

Nếu tác vụ cần giao dịch riêng, gọi một bean transactional từ chính luồng thực thi tác vụ. Khi đó nó có giao dịch của nó, không tự trở thành một phần commit/rollback chung với luồng đã gửi tác vụ.

Không truyền session hoặc mapper lấy từ session thuần sang task khác để cố chia sẻ giao dịch. Đó là dùng sai cả mô hình luồng lẫn tài nguyên.

`SqlSessionTemplate` giúp nhiều thread gọi hạ tầng đúng cách; nó không làm giao dịch của các thread trở thành một giao dịch duy nhất.

## 12. Kết quả mutable và cache là một phạm vi chia sẻ khác

Một bean nhận từ MyBatis có setter không tự an toàn nếu được đặt vào bộ nhớ dùng chung rồi nhiều luồng sửa. Cache hoặc danh sách concurrent chỉ bảo vệ một số thao tác lên cấu trúc chứa, không tự bảo vệ mọi trường của phần tử.

Trong cùng session, cache cục bộ có thể trả lại cùng đối tượng ở các lần truy vấn phù hợp. Với cấp hai `readOnly=true`, cách dùng cũng đòi hỏi đối tượng được xem như bất biến để tránh lan thay đổi tham chiếu.

Dù cache thread-safe về cấu trúc, dữ liệu cache vẫn có thể cũ so với cơ sở dữ liệu. Tắt cache có thể loại một nguồn đọc cũ nhưng không tuần tự hóa hai giao dịch cùng chạy `SELECT -> UPDATE`.

Khi dùng khóa lạc quan, một phiên bản cũ đọc từ cache phải dẫn tới cập nhật 0 hàng và được xử lý như xung đột, thay vì bỏ điều kiện phiên bản để cập nhật “cho qua”.

## 13. Lỗi đồng thời và retry

Deadlock, timeout chờ khóa hoặc lỗi serialization có thể là kết quả của việc nhiều giao dịch cạnh tranh. Hệ thống cần quy tắc xử lý phù hợp với loại lỗi và khả năng thử lại.

Một lần retry đúng thường cần:

- Kết thúc giao dịch lỗi và bắt đầu lần thử với ngữ cảnh hợp lệ.
- Đọc lại dữ liệu cần thiết.
- Có giới hạn số lần và khoảng chờ phù hợp.
- Giữ các tác động bên ngoài và yêu cầu lặp theo hợp đồng idempotency.

Không retry vô hạn bên trong một giao dịch đã bị đánh dấu rollback-only. Cũng không tự động lặp toàn bộ nghiệp vụ nếu mỗi lần thử có thể gửi thêm email hoặc gọi một API có tác động chưa được chống lặp.

## 14. Kiểm thử phải tạo nhiều giao dịch thật

Một bài kiểm thử tuần tự không phát hiện race. Một bài kiểm thử dùng nhiều thread nhưng cùng chia sẻ một session thuần lại đang kiểm tra cấu hình sai khác, không phải hành vi nhiều giao dịch hợp lệ.

Với ví dụ tồn kho:

1. Chuẩn bị SKU có lượng khả dụng 10.
2. Hai task gọi service giữ 6, mỗi task có giao dịch riêng.
3. Dùng cơ chế đồng bộ trong test để tạo cạnh tranh có kiểm soát.
4. Đợi cả hai task kết thúc, bao gồm commit/rollback.
5. Đọc trạng thái bằng một ngữ cảnh độc lập.

Với thuật toán cập nhật có điều kiện, kỳ vọng là một lần thành công và một lần bị từ chối/xử lý thất bại theo hợp đồng, tồn còn 4 và tổng lượng giữ thành công là 6.

Không chỉ kiểm tra “không có exception” hoặc `available_quantity >= 0`. Cần kiểm tra bất biến giữa dữ liệu tồn và các bản ghi nghiệp vụ.

### 14.1. Dùng barrier ở đúng vị trí

Để tái hiện lỗi đọc-rồi-ghi, test có thể phối hợp để cả hai giao dịch đã đọc giá trị ban đầu trước khi cho ghi. Không nên dựa vào một `sleep` ngẫu nhiên.

Với thuật toán khóa hoặc cập nhật nguyên tử, không đặt barrier buộc cả hai phải hoàn tất thao tác giữ cùng khóa rồi mới tiếp tục: task thứ hai có thể đang chờ khóa của task thứ nhất, tạo ra bế tắc do chính test.

Giới hạn thời gian chờ và bảo đảm dọn executor/tài nguyên sau phép thử để test lỗi không treo vô hạn.

### 14.2. Chú ý giao dịch của Spring Test

Giao dịch test ở luồng chính không tự truyền sang các worker. Dữ liệu fixture chưa commit ở luồng chính có thể chưa được worker nhìn thấy.

Hãy chuẩn bị dữ liệu và ranh giới giao dịch rõ ràng, gọi service qua proxy Spring ở mỗi worker, rồi đọc kiểm chứng sau khi các giao dịch worker đã hoàn tất. Không kết luận concurrency đúng chỉ vì một test chung luôn rollback ở cuối.

## 15. Ma trận kiểm tra hai loại an toàn

| Kiểm tra | Thuộc phạm vi nào? | Điều cần quan sát |
|---|---|---|
| Nhiều thread gọi mapper Spring | An toàn sử dụng hạ tầng | Không chia sẻ session thuần ngoài ý muốn |
| Service không giữ dữ liệu request trong trường | An toàn Java | Không có giá trị bị trộn giữa lời gọi |
| Hai giao dịch giảm cùng tồn | Bất biến database | Không vượt khả dụng và xử lý đúng số hàng |
| Hai giao dịch cập nhật cùng version | Xung đột nghiệp vụ | Một bên nhận xung đột và xử lý rõ |
| Ghi bước sau thất bại | Nguyên tử giao dịch | Bước ghi trước được rollback |
| Hai instance ứng dụng | Phạm vi bảo vệ toàn hệ thống | Không dựa vào một khóa Java cục bộ |
| Unique constraint bị cạnh tranh | Ràng buộc dữ liệu | Chỉ một giá trị duy nhất được lưu, lỗi được xử lý |
| Retry sau lỗi đồng thời | Vòng đời và nghiệp vụ | Lần thử mới hợp lệ, không tạo tác động lặp ngoài mong muốn |

Đo tải và hiệu năng cũng cần tách khỏi correctness. Một cơ chế có thể giữ đúng dữ liệu nhưng chờ khóa quá lâu; khi đó cần tối ưu truy vấn, thứ tự thao tác hoặc mức cạnh tranh, không bỏ điều kiện bảo vệ để làm số đo nhanh hơn.

## 16. Cách suy nghĩ khi thiết kế một thao tác đồng thời

Trước hết, viết rõ bất biến cần giữ, chẳng hạn “tổng lượng giữ thành công không vượt lượng có thể cấp”. Sau đó xác định mọi nguồn ghi, số hàng tham gia và ranh giới commit/rollback.

Ở tầng Java, giữ session và dữ liệu mutable đúng phạm vi; dùng template/mapper Spring theo hợp đồng. Ở tầng dữ liệu, chọn cập nhật có điều kiện, phiên bản, khóa và ràng buộc phù hợp, rồi kiểm thử bằng nhiều giao dịch thực sự.

Hai tầng bổ sung cho nhau. Hạ tầng an toàn luồng giúp lời gọi không làm hỏng trạng thái Java; thiết kế SQL và giao dịch giúp các lời gọi hợp lệ cùng giữ được dữ liệu đúng khi chạy đồng thời.