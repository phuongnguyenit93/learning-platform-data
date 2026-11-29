# Gom thao tác cập nhật bằng ExecutorType.BATCH

`ExecutorType.BATCH` cho phép MyBatis tích lũy các thao tác ghi vào JDBC batch rồi thực thi khi flush. Với nhiều câu update có cùng cấu trúc, cách này có thể giảm chi phí thực thi lặp lại và khai thác khả năng batch của driver.

Batch làm thay đổi thời điểm thực thi và cách nhận kết quả. Một mapper call thành công chưa có nghĩa SQL đã chạy, giá trị trả ngay không phải số dòng cập nhật cuối cùng, và flush không đồng nghĩa commit giao dịch.

## 1. Từ update từng lần sang tích lũy batch

Với SIMPLE, luồng ghi thông thường có hình dạng:

```text
Mapper call 1 -> Execute update
Mapper call 2 -> Execute update
Mapper call 3 -> Execute update
```

Với BATCH:

```text
Mapper call 1 -> Bind tham số -> Add batch
Mapper call 2 -> Bind tham số -> Add batch
Mapper call 3 -> Bind tham số -> Add batch

Flush -> JDBC executeBatch -> Nhận kết quả
Commit -> Xác nhận transaction nếu không auto commit
```

Driver có thể có cơ chế tối ưu hoặc rewrite riêng. Không nên diễn giải batch là cam kết mọi lệnh chỉ dùng đúng một network round trip hoặc được biến thành một câu SQL duy nhất.

Tính nguyên tử đến từ ranh giới giao dịch và khả năng của cơ sở dữ liệu, không đến từ tên executor.

## 2. Mở session BATCH không auto commit

```java
try (org.apache.ibatis.session.SqlSession session = factory.openSession(
        org.apache.ibatis.session.ExecutorType.BATCH, false)) {
    // Tích lũy lệnh, flush, rồi commit hoặc rollback.
}
```

`ExecutorType.BATCH` và `false` giải quyết hai việc riêng:

| Lựa chọn | Vai trò |
| --- | --- |
| BATCH | Tích lũy statement ghi để thực thi theo JDBC batch |
| Auto-commit false | Giữ các thay đổi đã thực thi chờ quyết định commit/rollback chung |

Không dựa vào auto-commit true để có bảo đảm cả batch cùng thành công hoặc cùng rollback. Nếu driver thực thi một phần rồi gặp lỗi, các phần đã được xác nhận tự động có thể không còn hủy được theo mong muốn.

## 3. MyBatis gom những thao tác nào vào cùng nhóm?

Trong cơ chế BatchExecutor thông thường, việc tiếp tục thêm vào nhóm hiện tại phụ thuộc vào cùng `MappedStatement` và cùng chuỗi SQL đã được tạo, theo thứ tự liền kề.

Ví dụ:

```text
A, A, A       -> Có thể cùng một nhóm batch
A, B, A       -> Các nhóm A, B, A riêng theo thứ tự
```

Dù hai câu lệnh đều cập nhật bảng `product`, chúng không mặc nhiên thuộc cùng nhóm. Một method mapper khác, một nhánh SQL động khác hoặc số placeholder khác có thể tạo cấu trúc SQL khác.

Các giá trị tham số khác nhau không làm mất khả năng gom khi SQL template vẫn giống nhau:

```sql
UPDATE product SET unit_price = ? WHERE id = ?
```

```text
Bộ tham số 1: [120000, 42]
Bộ tham số 2: [150000, 43]
Bộ tham số 3: [180000, 44]
```

Đây là một lý do workload cùng loại update thường phù hợp để đánh giá batch. Nếu muốn sắp xếp lại lệnh cho dễ gom, phải kiểm tra việc đổi thứ tự có thay đổi nghiệp vụ, ràng buộc hoặc hành vi khóa hay không.

## 4. Mapper không đọc số dòng ngay sau mỗi lần gọi

Mapper minh họa dùng `void` để không tạo kỳ vọng có số dòng cuối cùng ngay lập tức:

```java
package example.persistence;

import java.math.BigDecimal;
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Update;

public interface ProductBatchMapper {

    @Update("UPDATE product SET unit_price = #{price} WHERE id = #{id}")
    void updatePrice(@Param("id") long id, @Param("price") BigDecimal price);
}
```

Nếu khai báo mapper trả `int`, BatchExecutor có thể trả một giá trị sentinel cho thao tác đã đưa vào batch. Không dùng:

```java
if (mapper.updatePrice(id, price) != 1) {
    // Không phải cách kiểm tra số dòng cho BATCH.
}
```

Một kiểu trả về `boolean` dựa vào số dòng tức thời cũng không phù hợp để chứng minh cập nhật thành công trong batch. Hãy kiểm tra `BatchResult` sau flush theo chính sách nghiệp vụ.

Một số lỗi bind tham số hoặc lỗi Java vẫn có thể xảy ra ngay lúc thêm lệnh. Các lỗi cần cơ sở dữ liệu thực thi SQL thường xuất hiện muộn hơn khi batch được thực thi.

## 5. Mô hình cập nhật và ví dụ flush theo lô

Ví dụ dùng Java 17:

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

Dịch vụ MyBatis trực tiếp, giữ một transaction cho toàn bộ danh sách nhưng flush mỗi 500 thao tác:

```java
package example.service;

import example.model.PriceChange;
import example.persistence.ProductBatchMapper;
import java.sql.Statement;
import java.util.List;
import org.apache.ibatis.executor.BatchResult;
import org.apache.ibatis.session.ExecutorType;
import org.apache.ibatis.session.SqlSession;
import org.apache.ibatis.session.SqlSessionFactory;

public final class ProductBatchWriter {
    private final SqlSessionFactory factory;

    public ProductBatchWriter(SqlSessionFactory factory) {
        this.factory = factory;
    }

    public void applyChanges(List<PriceChange> changes) {
        try (SqlSession session = factory.openSession(ExecutorType.BATCH, false)) {
            try {
                ProductBatchMapper mapper =
                        session.getMapper(ProductBatchMapper.class);
                int pending = 0;

                for (PriceChange change : changes) {
                    mapper.updatePrice(change.productId(), change.price());
                    pending++;

                    if (pending == 500) {
                        checkResults(session.flushStatements());
                        pending = 0;
                    }
                }

                if (pending > 0) {
                    checkResults(session.flushStatements());
                }
                session.commit();
            } catch (RuntimeException failure) {
                try {
                    session.rollback();
                } catch (RuntimeException rollbackFailure) {
                    failure.addSuppressed(rollbackFailure);
                }
                throw failure;
            }
        }
    }

    private static void checkResults(List<BatchResult> results) {
        for (BatchResult result : results) {
            for (int count : result.getUpdateCounts()) {
                if (count == Statement.EXECUTE_FAILED) {
                    throw new IllegalStateException("A batch command failed");
                }
                if (count == Statement.SUCCESS_NO_INFO) {
                    continue;
                }
                if (count != 1) {
                    throw new IllegalStateException(
                            "Expected one updated row, got " + count);
                }
            }
        }
    }
}
```

Ví dụ giả định mapper đã đăng ký, dùng transaction JDBC phù hợp và các bảng hỗ trợ giao dịch. Mức 500 là kích thước minh họa, không phải giá trị tối ưu cho mọi driver và workload.

Chính sách `checkResults` là: nếu có số dòng cụ thể thì yêu cầu bằng 1; nếu driver báo thành công nhưng không cung cấp số dòng thì chấp nhận trạng thái đó. Nếu nghiệp vụ bắt buộc xác nhận chính xác mỗi lệnh cập nhật một dòng, `SUCCESS_NO_INFO` chưa đủ bằng chứng; cần driver/cấu hình có số dòng phù hợp hoặc một bước xác minh khác theo hợp đồng.

Driver có thể phân biệt matched rows và changed rows khi gán lại đúng giá trị hiện có. Phải kiểm tra điều đó trước khi dùng quy tắc `count == 1` trong môi trường triển khai.

## 6. Flush không chia transaction thành nhiều phần đã commit

Trong ví dụ trên:

```text
500 lệnh -> Flush
500 lệnh -> Flush
200 lệnh -> Flush
Commit một lần
```

Với auto-commit false, ba lần flush đưa các câu lệnh tới cơ sở dữ liệu nhưng không xác nhận từng phần. Nếu lô cuối lỗi và rollback thành công trên cơ sở dữ liệu transactional, các thay đổi của những lô trước trong cùng transaction cũng bị hủy.

So sánh:

| Cách làm | Ranh giới nguyên tử |
| --- | --- |
| Flush mỗi lô, commit cuối | Toàn bộ đơn vị công việc vẫn có một transaction |
| Flush và commit mỗi lô | Mỗi phần đã commit không còn rollback cùng phần sau |

Flush thường giúp giải phóng các statement/đối tượng đang được giữ để chờ batch, nhưng không giải phóng mọi chi phí transaction ở cơ sở dữ liệu. Khóa và tài nguyên transaction có thể còn được giữ tới commit/rollback.

Nếu cần commit từng lô để giảm thời gian transaction, phải xác định rõ nghiệp vụ có cho phép hoàn tất từng phần hay không. Đó là thay đổi hợp đồng, không chỉ đổi kích thước batch.

## 7. Đọc BatchResult đúng cách

`session.flushStatements()` trả danh sách `BatchResult`, thường theo các nhóm statement đã được tích lũy. Mỗi nhóm chứa thông tin như mapped statement, SQL, các đối tượng tham số và kết quả update counts sau khi thực thi thành công.

Các giá trị JDBC quan trọng:

| Giá trị | Ý nghĩa |
| --- | --- |
| Số nguyên không âm | Số dòng mà driver báo cho lệnh |
| `Statement.SUCCESS_NO_INFO` | Lệnh thành công nhưng không có số dòng chính xác |
| `Statement.EXECUTE_FAILED` | Trạng thái thất bại trong thông tin batch mà driver cung cấp |

Không cộng thẳng mọi phần tử của `getUpdateCounts()` như các số dòng bình thường. Các hằng âm có ý nghĩa trạng thái, không phải số dòng âm.

`BatchResult` không bảo đảm một nhóm luôn tương đương toàn bộ vòng lặp. SQL động hoặc mapper khác nhau có thể tạo nhiều nhóm. Khi cần liên hệ một kết quả với đầu vào, dùng thông tin của nhóm và các tham số theo thứ tự tương ứng, đồng thời xử lý giới hạn thông tin của driver.

Một mapper call thêm batch thành công và một update count thành công sau flush vẫn không có nghĩa transaction chắc chắn đã commit.

## 8. Thời điểm lỗi có thể bị dời tới flush hoặc commit

Ví dụ:

```java
mapper.updatePrice(42L, priceA);
mapper.updatePrice(43L, priceB);
mapper.updatePrice(44L, priceC);

session.flushStatements();
```

Một lỗi ràng buộc của lệnh thứ hai có thể chỉ xuất hiện tại `flushStatements()`. Nếu không flush tường minh, lỗi có thể xuất hiện ở `commit()`, vì commit cần xử lý các lệnh đang chờ trước khi kết thúc giao dịch.

Khối xử lý lỗi phải bao quanh cả giai đoạn tích lũy, flush và commit. Không chỉ đặt catch ở từng mapper call rồi coi mọi phần thêm vào batch đã thành công.

Khi JDBC báo lỗi batch, driver có thể đã thực thi một số lệnh trước đó. Với transaction không auto commit và tài nguyên hỗ trợ rollback, ứng dụng có thể hủy phần thay đổi chưa commit chung. Không mặc định mọi phần của batch chưa từng chạy chỉ vì flush ném lỗi.

MyBatis có thể bọc lỗi batch với thông tin nhóm đã chạy và nhóm thất bại. Cần xem chuỗi nguyên nhân, thông tin JDBC và các update counts phù hợp; một thông báo lỗi ngoài cùng chưa đủ để xác định mọi lệnh đã tác động.

## 9. SELECT xen giữa có thể làm flush sớm

BatchExecutor cần xử lý các lệnh ghi đang chờ trước một query thực sự đi xuống executor đó, để query không đọc một trạng thái bỏ qua các lệnh đã tích lũy của chính đơn vị công việc.

```text
Update A -> Add batch
Update B -> Add batch
SELECT thực thi -> Flush batch trước khi query
Update C -> Bắt đầu tích lũy tiếp
```

Nếu xen SELECT sau mỗi update, khả năng gom batch có thể giảm mạnh. Nếu query được đáp ứng từ một lớp cache khác, đường thực thi lại cần được quan sát riêng; không dùng một SELECT bất kỳ như cam kết API rằng mọi batch đã được flush theo đúng ý định.

Khi cần kiểm soát thời điểm thực thi và lấy `BatchResult`, dùng `flushStatements()` tường minh. Tránh query chỉ để “đẩy batch đi” rồi bỏ qua kết quả cần kiểm tra.

## 10. Kích thước batch và bộ nhớ

Trước flush, executor giữ statement và các đối tượng tham số liên quan. Một batch quá lớn có thể tăng bộ nhớ hoặc chạm giới hạn driver/cơ sở dữ liệu.

Những yếu tố cần đo:

- Số lệnh và số nhóm SQL đang chờ.
- Kích thước mỗi đối tượng tham số.
- Chi phí mạng và khả năng tối ưu batch của driver.
- Thời gian thực thi và thời gian giữ transaction.
- Mức cạnh tranh khóa và chi phí rollback.

Flush theo lô giúp kiểm soát phần đang chờ, nhưng nếu caller đã giữ toàn bộ triệu đối tượng trong một `List`, bộ nhớ của danh sách đó vẫn còn. Cần thiết kế cả nguồn dữ liệu đầu vào, không chỉ đặt một số batch size.

Không chia sẻ cùng một raw session BATCH giữa nhiều luồng để tăng tốc. Mỗi session có trạng thái tích lũy, thứ tự lệnh và transaction riêng cần được sở hữu rõ ràng.

## 11. BATCH khác multi-row SQL và update theo tập hợp

Ba cách sau không giống nhau:

| Cách | Hình dạng |
| --- | --- |
| JDBC batch | Nhiều lần bind/thêm lệnh vào statement batch |
| Multi-row insert | Một câu `INSERT` có nhiều bộ giá trị |
| Update theo tập hợp | Một câu SQL tác động nhiều dòng theo điều kiện hoặc dữ liệu liên quan |

Nếu mục tiêu có thể được diễn đạt đúng bằng một update theo tập hợp, nó có thể giảm số mapper call đáng kể. BATCH hữu ích cho chuỗi lệnh tương tự nhau, nhưng không phải lý do để bỏ qua thiết kế SQL phù hợp.

Driver có thể rewrite một số batch thành dạng hiệu quả hơn. Điều đó là khả năng thực thi cụ thể, không làm các hợp đồng API ở tầng Java trở thành một.

## 12. Sử dụng trong MyBatis–Spring

Trong Spring, có thể cấu hình `SqlSessionTemplate` dùng `ExecutorType.BATCH`, rồi để mapper phù hợp sử dụng template đó. Ranh giới transaction phải bao quanh chuỗi mapper call cần tích lũy.

Nếu không có phạm vi giao dịch/session phù hợp và session kết thúc sau từng mapper call, ứng dụng có thể không đạt việc gom nhiều lời gọi như mong muốn. Không chỉ nhìn vào cấu hình BATCH rồi suy ra hệ thống đang chạy batch lớn.

Không tùy ý trộn template SIMPLE và BATCH trong cùng transaction đang hoạt động nếu cơ chế tích hợp không cho phép đổi executor như vậy. Chọn cấu hình nhất quán cho đơn vị công việc.

Có thể khai báo một method mapper dùng annotation `@Flush` để lấy kết quả flush qua mapper:

```java
@org.apache.ibatis.annotations.Flush
java.util.List<org.apache.ibatis.executor.BatchResult> flush();
```

Đây là một lựa chọn phù hợp khi dùng mapper được quản lý, thay vì tự mở một raw session riêng chỉ để flush. Flush vẫn không thay nghĩa vụ transaction của service.

## 13. Kiểm thử batch với dữ liệu thật

Những trường hợp nên có:

| Tình huống | Điều cần xác nhận |
| --- | --- |
| Nhiều update cùng template | Được tích lũy và thực thi theo các lần flush mong muốn |
| SQL động đổi hình dạng | Các nhóm batch và kết quả vẫn được xử lý đúng |
| Số lệnh đúng bằng kích thước lô | Không bỏ sót hoặc thực thi lặp |
| Có phần dư cuối | Phần dư được flush trước commit |
| Một lệnh không khớp dòng | Chính sách số dòng được áp dụng sau flush |
| Lỗi sau khi đã flush một vài lô | Rollback hủy phần chưa commit của toàn transaction |
| Driver trả `SUCCESS_NO_INFO` | Không diễn giải thành số dòng sai |
| SELECT xen giữa | Quan sát được tác động tới thời điểm flush |

So sánh hiệu năng với SIMPLE trên workload đại diện và cùng chính sách commit. So sánh một transaction lớn với một phiên bản commit từng dòng sẽ trộn hai thay đổi khác nhau: executor và ranh giới transaction.

Kiểm thử phải xác nhận dữ liệu cuối cùng, không chỉ đo thời gian hoặc đếm mapper call. Mock mapper không thể chứng minh driver đã batch hoặc hệ thống rollback đúng sau một phần batch bị lỗi.

## 14. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
| --- | --- |
| Mapper trả về nghĩa là update đã chạy | Có thể mới thêm lệnh vào batch |
| Giá trị `int` trả ngay là số dòng | BATCH có sentinel; xem kết quả sau flush |
| Flush nghĩa là commit | Flush thực thi; commit xác nhận transaction |
| Mọi SQL cùng bảng đều vào một nhóm | Còn phụ thuộc mapped statement, chuỗi SQL và thứ tự liền kề |
| Batch size lớn luôn nhanh hơn | Cần cân đối bộ nhớ, driver, khóa và thời gian transaction |
| Batch lỗi nghĩa là chưa lệnh nào chạy | Driver có thể đã thực thi một phần |
| BATCH tự bảo đảm nguyên tử | Cần ranh giới transaction và tài nguyên transactional |

Dùng BATCH như một chiến lược tích lũy có kiểm soát: giữ SQL đủ ổn định để gom, flush ở các điểm có chủ đích, đọc kết quả theo JDBC batch và quyết định commit theo đơn vị nghiệp vụ. Khi các ranh giới đó rõ, tối ưu thực thi không làm mất khả năng kiểm tra tính đúng của dữ liệu.