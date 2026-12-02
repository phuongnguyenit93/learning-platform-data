# Ảnh hưởng của auto-commit tới nhiều câu lệnh liên tiếp

Hai câu lệnh được gọi liên tiếp trong cùng một phương thức Java chưa chắc thuộc cùng một giao dịch. Nếu kết nối bật auto-commit, câu lệnh đầu có thể đã được commit trước khi câu lệnh sau bắt đầu. Khi câu sau thất bại, rollback không thể hủy thay đổi đã được commit trước đó.

Với MyBatis, cần chọn ranh giới giao dịch theo đơn vị công việc nghiệp vụ, giữ các câu lệnh trên cùng session/transaction phù hợp và chỉ commit khi toàn bộ phần việc cần tính nguyên tử đã hoàn tất.

## 1. Một ví dụ cần hai thay đổi cùng thành công

Để đặt hàng, ứng dụng thực hiện:

1. Giảm tồn kho của sản phẩm.
2. Thêm bản ghi đơn hàng.

Giả sử tồn kho ban đầu là 10 và số lượng đặt là 3. Yêu cầu nghiệp vụ là một trong hai kết quả:

```text
Thành công:
    Tồn kho còn 7 và có đơn hàng mới.

Thất bại:
    Không có đơn hàng mới và tồn kho vẫn là 10.
```

Trạng thái “tồn kho còn 7 nhưng đơn mới không được tạo” là một phần việc dang dở mà giao dịch cần ngăn chặn.

Ví dụ giả định `inventory` và `purchase_order` nằm trong cùng cơ sở dữ liệu, dùng cơ chế lưu trữ hỗ trợ giao dịch và các câu lệnh DML tương ứng tham gia cùng transaction.

## 2. Auto-commit true chia chuỗi thành các ranh giới riêng

```java
try (org.apache.ibatis.session.SqlSession session = factory.openSession(true)) {
    OrderMapper mapper = session.getMapper(OrderMapper.class);
    mapper.decreaseStock(productId, quantity);
    mapper.insertOrder(orderId, productId, quantity);
}
```

Một lịch thực thi có thể là:

```text
S1: Giảm tồn kho từ 10 xuống 7
    -> Commit tự động

S2: Thêm đơn hàng
    -> Lỗi, chẳng hạn trùng mã đơn
```

Sau lỗi ở S2, thay đổi của S1 đã được xác nhận. `session.rollback()` được gọi sau đó không đưa tồn kho từ 7 trở lại 10.

Auto-commit vận hành theo statement JDBC và thời điểm statement được hoàn tất theo cơ chế của driver. Nó không hiểu rằng hai mapper call thuộc một nghiệp vụ cần tính nguyên tử.

Cũng không có thao tác “commit chung” ở cuối để ghép ngược các statement đã commit thành một giao dịch. Một lần `session.commit()` sau cả hai lời gọi không thay đổi lịch commit đã xảy ra.

## 3. Auto-commit false giữ các thay đổi chưa commit trong giao dịch

```text
S1: Giảm tồn kho từ 10 xuống 7
    -> Chưa commit

S2: Thêm đơn hàng
    -> Nếu thành công: commit cả giao dịch
    -> Nếu thất bại: rollback phần việc chưa commit
```

So sánh khi S2 lỗi:

| Chế độ | Trạng thái S1 khi S2 lỗi | Kết quả sau xử lý lỗi |
| --- | --- | --- |
| Auto-commit true | S1 đã commit | Tồn kho đã giảm, không có đơn mới |
| Auto-commit false, rollback đúng | S1 chưa commit | Tồn kho được phục hồi, không có đơn mới |
| Auto-commit false nhưng commit sau khi nuốt lỗi | Tùy trạng thái transaction và hệ quản trị | Không bảo đảm đúng yêu cầu nghiệp vụ |

Tắt auto-commit là điều kiện để điều khiển nhiều statement trong một giao dịch JDBC thủ công, nhưng chưa đủ. Còn phải giữ đúng connection/session, không commit giữa chừng và xử lý lỗi theo một chính sách rõ ràng.

## 4. Mapper cho thao tác đặt hàng

```java
package example.persistence;

import org.apache.ibatis.annotations.Insert;
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Update;

public interface OrderMapper {

    @Update("UPDATE inventory "
            + "SET available_quantity = available_quantity - #{quantity} "
            + "WHERE product_id = #{productId} "
            + "AND available_quantity >= #{quantity}")
    int decreaseStock(
            @Param("productId") long productId,
            @Param("quantity") int quantity);

    @Insert("INSERT INTO purchase_order "
            + "(id, product_id, quantity, status) "
            + "VALUES (#{orderId}, #{productId}, #{quantity}, 'CREATED')")
    int insertOrder(
            @Param("orderId") long orderId,
            @Param("productId") long productId,
            @Param("quantity") int quantity);
}
```

Ví dụ dùng mã đơn được cung cấp bởi ứng dụng để không trộn thêm cơ chế generated keys vào vấn đề transaction.

Điều kiện tồn kho nằm trong cùng lệnh giảm số lượng. Nếu tồn kho không đủ hoặc sản phẩm không tồn tại, câu lệnh không cập nhật một dòng theo mong muốn. Không cần đọc tồn kho về Java rồi ghi lại một số lượng tuyệt đối mà không có kiểm soát đồng thời.

Tính nguyên tử của câu giảm tồn kho không thay thế tính nguyên tử của cả nghiệp vụ. S1 có điều kiện đúng vẫn có thể bị lưu riêng nếu S2 chạy trong chế độ auto commit.

## 5. Quản lý giao dịch đúng với MyBatis trực tiếp

Các ví dụ quản lý thủ công giả định `JdbcTransactionFactory` và executor thực thi thông thường.

```java
package example.service;

import example.persistence.OrderMapper;
import java.util.Objects;
import org.apache.ibatis.session.SqlSession;
import org.apache.ibatis.session.SqlSessionFactory;

public final class OrderService {
    private final SqlSessionFactory factory;

    public OrderService(SqlSessionFactory factory) {
        this.factory = Objects.requireNonNull(factory);
    }

    public void placeOrder(long orderId, long productId, int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity must be positive");
        }

        try (SqlSession session = factory.openSession(false)) {
            try {
                OrderMapper mapper = session.getMapper(OrderMapper.class);

                int stockRows = mapper.decreaseStock(productId, quantity);
                if (stockRows != 1) {
                    throw new IllegalStateException(
                            "Product is missing or stock is insufficient");
                }

                int orderRows = mapper.insertOrder(orderId, productId, quantity);
                if (orderRows != 1) {
                    throw new IllegalStateException(
                            "Expected one inserted order, got " + orderRows);
                }

                session.commit();
            } catch (RuntimeException exception) {
                session.rollback();
                throw exception;
            }
        }
    }
}
```

Factory phải được cấu hình và `OrderMapper` đã được đăng ký. Session được mở một lần cho cả nghiệp vụ; mapper của session đó thực hiện cả hai câu lệnh; commit chỉ nằm sau khi các kết quả đều đạt yêu cầu.

`try-with-resources` đóng session dù thành công hay lỗi. Nó không có nghĩa là tự commit khi ra khỏi khối. Phần commit/rollback là quyết định tường minh của mã nghiệp vụ.

Các kiểm tra số dòng trong ví dụ áp dụng cho cách thực thi thông thường. Nếu chuyển sang `ExecutorType.BATCH`, cần thay cách đọc kết quả theo hợp đồng batch, không giữ nguyên giả định mỗi mapper call đã trả số dòng thực thi cuối cùng.

## 6. “Cùng session” và “cùng transaction” cần được hiểu đúng

Một raw session có thể tồn tại qua nhiều giao dịch kế tiếp nhau:

```text
Mở session không auto commit
    -> S1
    -> commit
    -> S2
    -> rollback
Đóng session
```

Rollback sau S2 không hủy S1 đã commit. Do đó, “cùng session” chưa đủ nếu có commit giữa đơn vị công việc.

Ngược lại, hai raw session mở riêng từ cùng một factory không tự tham gia một giao dịch JDBC chung. Nếu method A mở session riêng để giảm tồn kho rồi commit, còn method B mở session khác để tạo đơn, một method Java bên ngoài gọi liên tiếp A và B không tạo ra tính nguyên tử.

Trong ứng dụng MyBatis trực tiếp, hãy truyền quyền thực hiện trong cùng một phạm vi session hoặc tổ chức một tầng nghiệp vụ giữ session cho toàn bộ phần việc. Trong ứng dụng Spring, dùng mapper được quản lý và transaction ở service theo cấu hình tích hợp.

## 7. Bắt ngoại lệ không đồng nghĩa rollback

Mẫu sau làm mất tín hiệu thất bại tại ranh giới nghiệp vụ:

```java
try {
    mapper.insertOrder(orderId, productId, quantity);
} catch (RuntimeException exception) {
    logger.warn("Cannot insert order", exception);
}
session.commit();
```

Nếu trước đó đã giảm tồn kho, việc chỉ ghi log rồi tiếp tục commit có thể lưu một phần công việc. Một số hệ quản trị còn đánh dấu transaction ở trạng thái lỗi sau lỗi SQL và không cho tiếp tục như bình thường; hành vi không nên được suy luận đồng nhất cho mọi hệ thống.

Cần quyết định rõ: lỗi này có làm toàn bộ nghiệp vụ thất bại không? Nếu có, để lỗi đi tới ranh giới rollback hoặc rollback rồi báo thất bại theo hợp đồng.

Một câu lệnh trả `0` dòng cũng có thể là thất bại nghiệp vụ dù không có SQLException. Trong ví dụ, không giảm được tồn kho phải ngăn bước tạo đơn và dẫn tới kết thúc giao dịch phù hợp.

## 8. Không đổi auto-commit giữa chuỗi để “chữa” lỗi

Đổi `Connection.setAutoCommit(...)` giữa đơn vị công việc không phải một cách thay thế cho commit/rollback có chủ đích. Theo hợp đồng JDBC, khi đổi chế độ auto-commit trong một giao dịch đang hoạt động, giao dịch hiện tại được commit.

Nếu MyBatis đang quản lý session và theo dõi trạng thái của nó, tự điều khiển connection ở giữa còn có thể làm thiết lập thực tế lệch với giả định của luồng quản lý session.

Chọn chế độ khi mở session hoặc tại cơ chế quản lý giao dịch phù hợp. Không đợi tới sau S1 mới tắt auto-commit với kỳ vọng S1 sẽ trở lại trạng thái chưa commit; thời điểm đó đã quá muộn.

## 9. Auto-commit không thay thế isolation

Auto-commit quyết định ranh giới kết thúc giao dịch. Isolation quyết định các hiện tượng đọc đồng thời được cho phép trong giao dịch.

| Câu hỏi | Khái niệm liên quan |
| --- | --- |
| S1 và S2 có thể rollback cùng nhau không? | Ranh giới giao dịch, auto-commit và commit/rollback |
| Hai lần đọc có thấy thay đổi do giao dịch khác commit không? | Isolation và cơ chế cơ sở dữ liệu |
| Có đọc lại dữ liệu từ bộ nhớ MyBatis không? | Cache và đường thực thi truy vấn |

Tắt auto-commit không tự bảo đảm hai lần `SELECT` luôn thấy cùng một snapshot. Ở một mức như `READ_COMMITTED`, các statement có thể thấy những commit khác nhau theo hành vi hệ quản trị.

Bật một mức isolation cao cũng không ghép hai statement auto commit thành một đơn vị nghiệp vụ duy nhất. Cần giải quyết đúng cả ranh giới và yêu cầu nhất quán.

## 10. Batch làm thời điểm thực thi khác thời điểm gọi mapper

Với `ExecutorType.BATCH`, mapper call có thể chỉ đưa lệnh vào batch. Lỗi SQL có thể xuất hiện khi flush hoặc commit, thay vì ngay tại dòng gọi mapper.

```text
Gọi mapper nhiều lần
    -> Tích lũy batch
    -> flushStatements(): thực thi batch
    -> commit(): xác nhận giao dịch khi không auto commit
```

`flushStatements()` không có nghĩa là commit trong một giao dịch không auto commit. Nó đưa các lệnh đang chờ tới JDBC; các thay đổi vẫn cần kết thúc giao dịch phù hợp.

Ngược lại, auto-commit true kết hợp batch không cung cấp lời hứa mọi phần tử batch cùng thành công hoặc cùng rollback. Driver và cơ sở dữ liệu có cách báo lỗi và thực thi batch riêng; không lấy việc gọi một lần flush làm bằng chứng batch đã nguyên tử.

Nếu nghiệp vụ batch cần tính nguyên tử, đặt toàn bộ giai đoạn thêm lệnh, flush và commit trong phạm vi xử lý lỗi của một giao dịch phù hợp. Đọc số dòng từ kết quả batch theo API thay vì dựa vào giá trị trả ngay của mỗi method mapper.

## 11. Khi dùng Spring quản lý transaction

Trong ứng dụng MyBatis–Spring, mapper thường được inject và ranh giới nghiệp vụ đặt tại service:

```java
@org.springframework.transaction.annotation.Transactional
public void placeOrder(long orderId, long productId, int quantity) {
    if (quantity <= 0) {
        throw new IllegalArgumentException("quantity must be positive");
    }
    if (orderMapper.decreaseStock(productId, quantity) != 1) {
        throw new IllegalStateException("Stock is insufficient");
    }
    if (orderMapper.insertOrder(orderId, productId, quantity) != 1) {
        throw new IllegalStateException("Order was not inserted");
    }
}
```

Đoạn method giả định mapper, transaction manager và data source được tích hợp đúng, lời gọi đi qua proxy transaction có hiệu lực. Không tự mở thêm `factory.openSession(true)` bên trong để thực thi một phần thao tác, vì nó có thể tách phần đó khỏi transaction đang quản lý.

Mặc định rollback của Spring phân biệt ngoại lệ runtime với ngoại lệ checked; nếu nghiệp vụ dùng checked exception để báo thất bại cần rollback, hãy cấu hình quy tắc rollback thích hợp. Không xem việc method có annotation là đủ nếu lỗi đã bị bắt và chuyển thành kết quả thành công.

Transaction thông thường của Spring gắn với ngữ cảnh luồng. Submit các mapper call vào worker khác không tự đưa chúng vào cùng transaction của service đang chạy.

## 12. Rollback có phạm vi giới hạn

Rollback chỉ có thể hủy những thay đổi chưa được commit và thuộc phạm vi giao dịch mà cơ sở dữ liệu quản lý. Nó không tự hủy:

- Statement đã commit trước đó do auto-commit hoặc commit tường minh.
- Giao dịch độc lập trên một connection khác.
- Tác động tới hệ thống bên ngoài như một yêu cầu mạng đã hoàn tất.
- Những thao tác có quy tắc transaction đặc biệt của hệ quản trị, chẳng hạn một số lệnh DDL.

Vì vậy, không dùng “có rollback ở cuối” như một bảo đảm toàn bộ mọi tác động trong method đều được hoàn tác. Với thông báo hoặc tác động ngoài cơ sở dữ liệu cần tính nhất quán, phải có thiết kế phối hợp riêng, chẳng hạn lưu ý định xử lý cùng transaction rồi thực hiện theo cơ chế đáng tin cậy.

Các bảng hoặc engine không hỗ trợ transaction đầy đủ cũng không nhận được khả năng nguyên tử chỉ bằng cách mở `SqlSession(false)`. Ví dụ DML trong bài giả định khả năng transaction phù hợp của môi trường dữ liệu.

## 13. Lỗi lúc commit và chính sách chạy lại

Có trường hợp kết nối bị gián đoạn đúng lúc commit. Ứng dụng có thể không nhận được xác nhận, trong khi phía cơ sở dữ liệu đã commit hoặc chưa commit. Không phải mọi lỗi trả về đều chứng minh không có gì đã được lưu.

Với một nghiệp vụ như tạo đơn, nên có định danh hoặc khóa idempotency phù hợp để kiểm tra và xử lý một yêu cầu lặp. Không tự động chạy lại một chuỗi không idempotent mà chưa xác định kết quả trước đó.

Auto-commit true làm tình huống chạy lại còn khó hơn: lần thử trước có thể đã giảm tồn kho nhưng chưa tạo đơn, còn lần thử sau tiếp tục giảm tồn kho trước khi lại gặp mã đơn trùng hoặc lỗi khác.

Với giao dịch nguyên tử và chính sách định danh đúng, ứng dụng có cơ sở tốt hơn để đối chiếu kết quả. Tuy vậy, retry sau lỗi đồng thời hoặc lỗi kết nối vẫn cần được thiết kế ở cấp đơn vị công việc, không chỉ chạy lại một câu SQL bất kỳ ở giữa.

## 14. Kiểm thử tác động của auto-commit

Một kiểm thử tích hợp dễ quan sát có thể chuẩn bị tồn kho 10 và một mã đơn đã tồn tại để câu insert tiếp theo vi phạm ràng buộc duy nhất.

| Kịch bản | Kết quả cần xác nhận |
| --- | --- |
| Auto-commit true, giảm 3 rồi insert lỗi | Tồn kho có thể đã còn 7; không có đơn mới được tạo |
| Auto-commit false, cùng chuỗi và rollback | Tồn kho vẫn 10; không có đơn mới |
| Auto-commit false, cả hai câu thành công và commit | Tồn kho 7; có đúng đơn mới |
| Hết tồn kho, câu giảm trả 0 | Không tạo đơn và báo thất bại nghiệp vụ |
| Ngoại lệ ứng dụng sau câu đầu | Phần giảm tồn kho chưa commit được rollback |

Sau khi session xử lý kết thúc, đọc kết quả bằng session hoặc connection khác để xác nhận trạng thái đã lưu. Không chỉ nhìn đối tượng hoặc local cache của chính session vừa thao tác.

Nếu kiểm thử batch, gây lỗi trong một phần tử và xác nhận cả thời điểm lỗi lẫn trạng thái dữ liệu sau rollback. Nếu kiểm thử Spring, cần đi qua service/proxy thật để xác nhận các mapper call cùng tham gia transaction.

## 15. Các lỗi thiết kế thường gặp

| Cách làm | Hệ quả |
| --- | --- |
| Mở `openSession(true)` cho nghiệp vụ nhiều bước cần nguyên tử | Các bước có thể được lưu riêng |
| Gọi commit sau từng mapper call | Rollback cuối không hủy những phần đã commit |
| Mỗi helper tự mở session và commit | Method ngoài không có một transaction chung |
| Bắt lỗi rồi tiếp tục commit | Có thể xác nhận một phần công việc |
| Chỉ kiểm tra SQLException, bỏ qua số dòng 0 | Bỏ sót thất bại nghiệp vụ |
| Tắt auto-commit sau câu lệnh đầu | Không đưa câu đã commit trở lại giao dịch mới |
| Coi flush batch là commit | Nhầm thời điểm thực thi với ranh giới xác nhận |
| Retry toàn bộ mà không có chính sách định danh | Có thể lặp tác động hoặc tạo trạng thái khó đối chiếu |

Đối với chuỗi câu lệnh liên tiếp, hãy xác định trước phần nào phải cùng thành công. Giữ chúng trong cùng ranh giới giao dịch, chọn auto-commit phù hợp, kiểm tra cả lỗi kỹ thuật lẫn kết quả nghiệp vụ và chỉ commit tại điểm hoàn tất đơn vị công việc đó.