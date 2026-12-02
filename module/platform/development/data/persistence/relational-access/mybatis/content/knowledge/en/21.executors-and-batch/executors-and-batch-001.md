# Cơ chế thực thi của ExecutorType.SIMPLE

`ExecutorType.SIMPLE` là chiến lược thực thi mặc định của MyBatis khi cấu hình chưa chọn một executor khác. Khi một câu lệnh thực sự cần đi tới JDBC, executor này chuẩn bị statement cho lần thực thi đó, bind tham số, thực thi rồi giải phóng statement theo vòng đời phù hợp.

SIMPLE không giữ statement để tái sử dụng qua các lần gọi theo cơ chế của REUSE và không tích lũy nhiều lệnh ghi để gọi JDBC batch như BATCH. Tuy nhiên, nó vẫn tham gia cache và giao dịch của MyBatis; tên SIMPLE không có nghĩa là bỏ `PreparedStatement` hoặc tự bật auto-commit.

## 1. Executor đứng ở đâu trong luồng gọi mapper?

```text
Ứng dụng gọi mapper
    -> SqlSession
    -> Executor và các lớp cache liên quan
    -> StatementHandler
    -> Statement JDBC phù hợp
    -> Cơ sở dữ liệu
    -> Result mapping / số dòng tác động
```

`SqlSession` cung cấp API mà ứng dụng thường sử dụng. Executor thực hiện phần chiến lược bên dưới cho query, update, flush, commit và rollback.

Ứng dụng không cần tự tạo một `SimpleExecutor`. Chọn `ExecutorType.SIMPLE` khi cấu hình hoặc mở session để MyBatis tạo chuỗi thành phần phù hợp, bao gồm các wrapper/cache hoặc plugin đã được cấu hình.

## 2. Mở session với SIMPLE

```java
import org.apache.ibatis.session.ExecutorType;
import org.apache.ibatis.session.SqlSession;

try (SqlSession session = factory.openSession(ExecutorType.SIMPLE, false)) {
    ProductMapper mapper = session.getMapper(ProductMapper.class);
    // Thực hiện đơn vị công việc.
}
```

Overload có `false` chọn auto-commit false. Executor và auto-commit là hai lựa chọn khác nhau.

| Lời gọi | Executor | Auto-commit |
| --- | --- | --- |
| `openSession()` | Theo `defaultExecutorType`; mặc định core là SIMPLE | `false` |
| `openSession(ExecutorType.SIMPLE)` | SIMPLE | `false` |
| `openSession(ExecutorType.SIMPLE, false)` | SIMPLE | `false` |
| `openSession(ExecutorType.SIMPLE, true)` | SIMPLE | `true` |

Có thể cấu hình giá trị mặc định trong MyBatis XML:

```xml
<settings>
  <setting name="defaultExecutorType" value="SIMPLE"/>
</settings>
```

Hoặc trong cấu hình Java trước khi factory được sử dụng:

```java
configuration.setDefaultExecutorType(
        org.apache.ibatis.session.ExecutorType.SIMPLE);
```

Một session dùng executor đã được tạo cho nó. Không xem `ExecutorType` là một công tắc tự đổi qua lại tùy ý giữa các mapper call của cùng session.

## 3. SIMPLE vẫn dùng PreparedStatement

Các khái niệm sau điều khiển những khía cạnh khác nhau:

| Khái niệm | Điều khiển |
| --- | --- |
| `ExecutorType` | Chiến lược tạo/tái sử dụng/tích lũy statement ở executor |
| `StatementType` | Loại JDBC statement: prepared, statement thường hoặc callable |
| Auto-commit | Ranh giới xác nhận giao dịch |
| Result mapping | Cách dữ liệu trả về thành đối tượng Java |

Một mapper thông thường dùng `#{...}` và statement type mặc định `PREPARED` vẫn được thực thi qua `PreparedStatement` khi executor là SIMPLE.

```java
@Update("UPDATE product SET unit_price = #{price} WHERE id = #{id}")
int updatePrice(@Param("id") long id, @Param("price") BigDecimal price);
```

SQL JDBC có dạng:

```sql
UPDATE product SET unit_price = ? WHERE id = ?
```

SIMPLE không có nghĩa là đưa tham số vào SQL bằng nối chuỗi. Việc bind vẫn do MyBatis, TypeHandler và JDBC phối hợp thực hiện.

Nếu mapper chọn `STATEMENT` hoặc `CALLABLE`, loại statement bên dưới thay đổi theo cấu hình đó; điều này độc lập với việc executor đang là SIMPLE.

## 4. Vòng đời của một lệnh ghi thông thường

Có thể hình dung một lệnh update như sau:

```text
1. Lấy MappedStatement và đối tượng tham số.
2. Tạo StatementHandler cho lần thực thi.
3. Chuẩn bị statement JDBC.
4. Bind giá trị tham số.
5. Gọi thực thi update.
6. Lấy số dòng và xử lý khóa sinh nếu cấu hình tương ứng.
7. Đóng statement của lần thực thi thông thường.
8. Trả kết quả về mapper caller.
```

Nếu gọi cùng một update ba lần với ba bộ giá trị, SIMPLE không giữ một JDBC statement dùng lại giữa ba lần theo chiến lược executor của MyBatis:

```text
Call 1 -> Prepare -> Bind -> Execute -> Close statement
Call 2 -> Prepare -> Bind -> Execute -> Close statement
Call 3 -> Prepare -> Bind -> Execute -> Close statement
```

Các lần gọi có thể vẫn dùng cùng connection và cùng transaction nếu thuộc cùng session. Đóng statement không có nghĩa đóng connection hoặc commit transaction.

Driver, connection pool hoặc cơ sở dữ liệu có thể có cơ chế cache/tái sử dụng riêng. Vì vậy, không suy ra rằng SQL luôn phải được parse từ đầu tại server chỉ vì MyBatis dùng SIMPLE. Phát biểu chính xác là executor SIMPLE không giữ statement cho các lần thực thi sau theo cơ chế REUSE.

## 5. Mapper call ghi được thực thi ngay, nhưng chưa chắc đã commit

Với SIMPLE, lệnh ghi không được tích lũy vào hàng đợi JDBC batch của `BatchExecutor`. Một câu update thông thường đã được đưa tới JDBC trước khi mapper trả số dòng.

```java
int affectedRows = mapper.updatePrice(42L, new BigDecimal("120000"));
```

`affectedRows` phản ánh kết quả thực thi mà JDBC báo theo hành vi của driver. Nó không phải bằng chứng giao dịch đã commit.

```text
Execute update thành công
    !=
Commit giao dịch thành công
```

Nếu auto-commit false, thay đổi vẫn thuộc transaction đang chờ quyết định. Nếu một thao tác sau đó thất bại và ứng dụng rollback đúng, phần cập nhật trước có thể bị hủy.

Lỗi cú pháp hoặc ràng buộc kiểm tra tại lúc statement chạy thường xuất hiện ngay tại mapper call tương ứng. Tuy nhiên, một số điều kiện hoặc lỗi còn có thể xuất hiện ở commit, chẳng hạn kiểm tra ràng buộc trì hoãn theo hệ quản trị hoặc lỗi kết nối. Không coi mọi mapper call đã trả thành công là toàn bộ nghiệp vụ chắc chắn thành công.

## 6. Ví dụ đầy đủ: nhiều cập nhật trong cùng transaction

Mapper:

```java
package example.persistence;

import java.math.BigDecimal;
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Select;
import org.apache.ibatis.annotations.Update;

public interface ProductMapper {

    @Update("UPDATE product SET unit_price = #{price} WHERE id = #{id}")
    int updatePrice(@Param("id") long id, @Param("price") BigDecimal price);

    @Select("SELECT unit_price FROM product WHERE id = #{id}")
    BigDecimal findPriceById(@Param("id") long id);
}
```

Mô hình đầu vào dùng Java 17:

```java
package example.model;

import java.math.BigDecimal;
import java.util.Objects;

public record PriceChange(long productId, BigDecimal price) {
    public PriceChange {
        Objects.requireNonNull(price, "price is required");
        if (price.signum() < 0) {
            throw new IllegalArgumentException("price must not be negative");
        }
    }
}
```

Dịch vụ dùng MyBatis trực tiếp:

```java
package example.service;

import example.model.PriceChange;
import example.persistence.ProductMapper;
import java.util.List;
import org.apache.ibatis.session.ExecutorType;
import org.apache.ibatis.session.SqlSession;
import org.apache.ibatis.session.SqlSessionFactory;

public final class ProductPriceWriter {
    private final SqlSessionFactory factory;

    public ProductPriceWriter(SqlSessionFactory factory) {
        this.factory = factory;
    }

    public void applyChanges(List<PriceChange> changes) {
        try (SqlSession session = factory.openSession(ExecutorType.SIMPLE, false)) {
            try {
                ProductMapper mapper = session.getMapper(ProductMapper.class);

                for (PriceChange change : changes) {
                    int rows = mapper.updatePrice(
                            change.productId(), change.price());
                    if (rows != 1) {
                        throw new IllegalStateException(
                                "Product was not updated: " + change.productId());
                    }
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

Ví dụ giả định mapper đã được đăng ký, dùng transaction JDBC phù hợp, bảng hỗ trợ giao dịch và hợp đồng dự án mong đợi mỗi update báo một dòng. Hành vi báo matched/changed rows cần được kiểm tra với driver nếu gán lại giá trị đang có.

Mỗi update trong vòng lặp được thực thi theo SIMPLE. Cả vòng lặp vẫn nằm trong một transaction vì chỉ commit ở cuối. Nếu một sản phẩm không đạt điều kiện cập nhật, rollback hủy các phần ghi chưa commit trước đó theo khả năng giao dịch của cơ sở dữ liệu.

Đây là nhiều lệnh tuần tự, không phải JDBC batch. Việc chúng cùng transaction không biến chúng thành một lần `executeBatch()`.

## 7. SELECT không nhất thiết luôn tạo statement mới

SIMPLE mô tả cách thực thi khi cần tới JDBC. Cache có thể ngăn một SELECT đi tới bước đó.

```java
BigDecimal first = mapper.findPriceById(42L);
BigDecimal second = mapper.findPriceById(42L);
```

Nếu cùng session, cùng query/params và local cache đang có hiệu lực, lần đọc thứ hai có thể được đáp ứng từ cache. Cache cấp hai, nếu cấu hình phù hợp, cũng có thể đáp ứng truy vấn trước khi SimpleExecutor phải tạo statement JDBC.

Vì vậy, phát biểu “mỗi mapper call trong SIMPLE luôn tạo một statement mới” quá rộng. Cách hiểu đúng là:

> Mỗi lần thực thi SQL thông thường thực sự đi qua SIMPLE tới JDBC sử dụng statement được chuẩn bị cho lần thực thi đó, thay vì giữ statement ở executor để dùng lại qua các lần gọi.

Các lệnh ghi thông thường qua executor còn xóa local cache, nên một SELECT sau update không đơn giản là giữ nguyên kết quả local cache từ trước update. Cấu hình cache cấp hai và namespace vẫn cần được xem xét riêng.

## 8. flushStatements trong SIMPLE có ý nghĩa gì?

`SqlSession` có API:

```java
java.util.List<org.apache.ibatis.executor.BatchResult> results =
        session.flushStatements();
```

Trong cơ chế SIMPLE mặc định, không có các lệnh ghi đang chờ trong một JDBC batch để flush. Phần flush của SimpleExecutor thông thường không trả các kết quả batch như BatchExecutor.

Không cần gọi `flushStatements()` sau từng update SIMPLE để “gửi SQL đi”. SQL đã được thực thi trong mapper call đó. Điều còn cần quyết định là commit hoặc rollback khi auto-commit false.

Cũng không xem flush như commit. Hai thao tác có vai trò khác nhau, ngay cả khi sau này ứng dụng chuyển sang BATCH.

## 9. Statement được đóng nhưng transaction vẫn sống

Với thao tác update hoặc select trả kết quả đã vật chất hóa thông thường, statement được giải phóng sau phần việc của lần thực thi. Connection và transaction có thể vẫn sống để các mapper call tiếp theo tham gia cùng đơn vị công việc.

```text
Session / transaction
    |-- Statement update A: mở, thực thi, đóng
    |-- Statement update B: mở, thực thi, đóng
    |-- Statement select C: mở, đọc kết quả, đóng
    |-- Commit hoặc rollback
    |-- Đóng session / trả connection
```

Nếu dùng cursor, tài nguyên đọc có vòng đời dài hơn lời gọi trả về cursor. Không áp dụng mô hình “statement chắc chắn đã đóng ngay khi mapper trả” cho một cursor còn đang được duyệt. Cần giữ và đóng cursor/session theo hợp đồng streaming.

Chọn SIMPLE không miễn nghĩa vụ đóng session, không làm session an toàn cho nhiều luồng dùng chung và không tự rút ngắn transaction nếu mã ứng dụng giữ nó mở lâu.

## 10. So sánh ngắn với REUSE và BATCH

| Khía cạnh | SIMPLE | REUSE | BATCH |
| --- | --- | --- | --- |
| Tái sử dụng statement ở executor | Không giữ để tái sử dụng qua các lần thực thi thông thường | Có cơ chế tái sử dụng statement phù hợp | Giữ statement và tích lũy thao tác ghi theo batch |
| Ghi thông thường | Thực thi trong mapper call | Thực thi trong mapper call | Có thể chờ flush |
| Số dòng trả ngay | Theo kết quả JDBC của lần thực thi | Theo kết quả JDBC của lần thực thi | Không diễn giải như số dòng cuối cùng của từng lệnh |
| Commit | Theo ranh giới transaction | Theo ranh giới transaction | Flush và kết thúc transaction theo cơ chế quản lý |

Các chiến lược không thay thế thiết kế transaction. SIMPLE có thể cập nhật nhiều dòng trong một transaction; BATCH cũng có thể bị commit từng phần nếu ứng dụng tự chia ranh giới như vậy.

REUSE không phải cache kết quả, còn BATCH không đồng nghĩa mọi thao tác tự động nguyên tử. Cần tách ba câu hỏi: statement được quản lý thế nào, query có dùng cache không và transaction kết thúc lúc nào.

## 11. Khi SIMPLE là lựa chọn phù hợp

SIMPLE là một mốc thực thi dễ hiểu cho các luồng truy cập dữ liệu thông thường:

- Lệnh ghi cần kết quả số dòng ngay để đưa ra quyết định tiếp.
- Các câu SQL khác nhau, không có lợi ích rõ từ việc giữ statement tại executor.
- Đơn vị công việc có số mapper call vừa phải và chưa có bằng chứng cần batch.
- Cần chẩn đoán lỗi gần với statement đang được gọi.

Không nên đổi executor chỉ vì số lần update trong mã Java nhìn có vẻ nhiều. Cần đo trên dữ liệu, driver và độ trễ thực tế. Một update theo tập hợp được viết đúng SQL đôi khi thay được hàng nghìn mapper call, bất kể chọn executor nào.

SIMPLE có thể phải chuẩn bị statement nhiều lần ở lớp MyBatis, nhưng tổng chi phí còn phụ thuộc driver/pool, server plan cache, transaction và thời gian query. Tên executor không đủ để kết luận một workload nhanh hay chậm.

## 12. Dùng với MyBatis–Spring

Trong Spring, mapper thường đi qua `SqlSessionTemplate`. Executor có thể được cấu hình theo template hoặc giá trị mặc định phù hợp của hệ thống.

Không tự mở một raw session SIMPLE bên trong một service đang có transaction Spring rồi coi nó chắc chắn cùng tham gia transaction đó. Dùng cơ chế tích hợp nhất quán.

Các thành phần tham gia cùng transaction cần executor tương thích theo hợp đồng MyBatis–Spring. Không coi việc có hai template cấu hình khác executor là cho phép tùy ý đổi kiểu trong cùng transaction đang hoạt động.

Đối với một service dùng SIMPLE, ranh giới `@Transactional` vẫn quyết định tính nguyên tử của nhiều mapper call. SIMPLE chỉ quyết định cách các statement được thực thi bên trong ranh giới đó.

## 13. Kiểm thử cơ chế SIMPLE

Một bộ kiểm thử hữu ích có thể xác nhận:

| Tình huống | Điều cần quan sát |
| --- | --- |
| Một update | SQL thực thi và số dòng được trả trước commit |
| Nhiều update rồi rollback | Không lưu các thay đổi chưa commit |
| Update thứ hai lỗi | Lỗi xuất hiện tại luồng thực thi và phần trước được rollback đúng |
| Hai SELECT giống nhau | Có thể hit cache; không dùng trường hợp này để đếm statement một cách ngây thơ |
| SELECT sau ghi | Cache và dữ liệu đọc lại tuân theo cấu hình |
| Gọi flush trong SIMPLE | Không có batch write đang chờ cần được gửi |
| Cursor nếu có | Tài nguyên còn sống đúng tới lúc kết thúc xử lý |

Nếu muốn đếm lần `prepareStatement`, dùng công cụ quan sát JDBC/DataSource phù hợp và kiểm soát cache kết quả. Đừng chỉ đếm mapper call rồi suy ra số statement thực tế.

Muốn kiểm tra commit/rollback, đọc trạng thái bằng session khác khi phạm vi giao dịch đã kết thúc. Một đối tượng còn nằm trong local cache không phải bằng chứng dữ liệu đã được commit.

## 14. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
| --- | --- |
| SIMPLE nghĩa là dùng JDBC Statement thường | Loại statement do `StatementType` quyết định; mặc định thường là PREPARED |
| SIMPLE tự commit từng lệnh | Auto-commit và transaction là cấu hình riêng |
| Mọi mapper call đều chuẩn bị statement | SELECT có thể được đáp ứng từ cache |
| Mỗi update được thực thi nghĩa là không rollback được | Chưa commit thì vẫn thuộc transaction đang chờ kết thúc |
| Cùng một transaction nghĩa là đã batch | SIMPLE vẫn thực thi các lệnh theo từng lần gọi |
| Flush là thao tác bắt buộc để gửi update SIMPLE | Update thông thường đã chạy; flush không tạo batch đang chờ |
| Đóng statement là đóng session | Statement, connection, session và transaction có phạm vi khác nhau |

Khi dùng SIMPLE, đọc mỗi mapper call ghi như một lần thực thi JDBC riêng trong ranh giới transaction đã chọn. Giữ cache, loại statement và commit/rollback thành các khái niệm riêng để đánh giá đúng hành vi của ứng dụng MyBatis.