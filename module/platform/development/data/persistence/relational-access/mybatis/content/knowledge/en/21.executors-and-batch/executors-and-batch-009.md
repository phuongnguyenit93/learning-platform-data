# Chọn kích thước lô theo bộ nhớ và giới hạn driver

Kích thước batch quyết định bao nhiêu thao tác ghi được tích lũy trước khi flush. Lô lớn có thể giảm overhead thực thi lặp lại, nhưng cũng giữ nhiều tham số, statement và dữ liệu driver hơn. Một con số phù hợp cho các dòng nhỏ chưa chắc phù hợp khi có chuỗi dài hoặc dữ liệu nhị phân.

Cách chọn đáng tin cậy là xác định các giới hạn thực tế, đo trên dữ liệu đại diện và giữ riêng kích thước flush với kích thước transaction. Không có một batch size tối ưu chung cho mọi MyBatis application, driver và cơ sở dữ liệu.

## 1. “Kích thước lô” có thể đang nói tới bốn thứ khác nhau

| Khái niệm | Ví dụ | Điều nó quyết định |
| --- | --- | --- |
| Số lệnh trước flush | 500 mapper update call | Phần đang chờ tại executor/JDBC |
| Số lệnh trong một transaction | 10000 update rồi commit | Phạm vi rollback, thời gian transaction |
| Số dòng trong một SQL nhiều dòng | Một insert chứa 500 bộ giá trị | Độ dài SQL, số tham số của statement đó |
| Fetch size khi đọc | Gợi ý lấy dữ liệu theo đợt | Cách driver đọc kết quả, không phải batch ghi |

Có thể flush mỗi 500 lệnh nhưng chỉ commit sau 10000 lệnh. Điều đó không tạo 20 transaction; nó vẫn có một transaction nếu không có commit ở giữa.

Trước khi đặt một thuộc tính tên `batchSize`, hãy xác định nó giới hạn gì. Nếu không, một thay đổi tưởng chỉ giảm bộ nhớ có thể vô tình thay đổi yêu cầu “tất cả hoặc không gì” của nghiệp vụ.

## 2. Bộ nhớ batch không chỉ là số đối tượng đầu vào

Trong `ExecutorType.BATCH`, MyBatis giữ thông tin về các nhóm statement và đối tượng tham số cần cho quá trình thực thi/kết quả. Driver có thể giữ thêm giá trị đã bind hoặc bộ đệm biểu diễn dữ liệu.

Một mô hình ước lượng:

```text
Bộ nhớ phần chờ
    ≈ Số lệnh × chi phí tham số giữ lại mỗi lệnh
      + Số lệnh × chi phí bộ đệm driver mỗi lệnh
      + Số nhóm SQL × chi phí statement
      + overhead cấu trúc quản lý
```

Đây là mô hình để định hướng đo, không phải công thức chính xác của mọi JVM/driver. Các tham chiếu có thể trỏ tới dữ liệu vốn đã được caller giữ, nên cần tránh cộng lặp toàn bộ cùng một object graph khi tính bộ nhớ tăng thêm.

Những nguồn chi phí thường bị bỏ sót:

- Đối tượng tham số trỏ tới một graph lớn hơn các trường thực sự được ghi.
- Chuỗi dài, mảng byte hoặc dữ liệu được mã hóa thêm bởi driver.
- Nhiều hình dạng SQL động tạo nhiều statement/group.
- Nguồn đầu vào đã giữ sẵn toàn bộ dữ liệu trong list.
- Hàng đợi tác vụ và nhiều worker cùng tích lũy batch.

Flush có thể giải phóng phần tích lũy của executor, nhưng không giải phóng một danh sách lớn mà mã gọi vẫn giữ tham chiếu.

## 3. Số dòng giống nhau chưa chắc có dung lượng giống nhau

Một lô 500 dòng chỉ chứa mã và số lượng khác xa lô 500 dòng có mô tả dài hoặc tệp đính kèm.

Ví dụ ước lượng thuần minh họa:

```text
Chi phí tăng thêm trung bình khoảng 2 KiB/lệnh
500 lệnh -> khoảng 1000 KiB, trước các overhead khác
8 worker tương tự -> khoảng 8000 KiB phần đó
```

Nếu một số dòng lớn gấp nhiều lần trung bình, giá trị trung bình không còn bảo vệ tốt đỉnh bộ nhớ. Nên xem cả phân bố kích thước và các dòng lớn nhất có thể xuất hiện.

Độ dài `String.length()` không đồng nghĩa số byte truyền tới cơ sở dữ liệu hoặc dung lượng heap chính xác. Kiểu chuỗi, encoding, driver và JVM đều ảnh hưởng. Dữ liệu nhị phân, LOB hoặc trường lớn có thể cần một chính sách riêng.

Do đó, một giới hạn kép thường dễ kiểm soát hơn: tối đa số lệnh và tối đa dung lượng ước tính của phần đang chờ. Ước tính vẫn cần được hiệu chỉnh bằng đo thực tế.

## 4. Giới hạn tham số của một statement khác giới hạn JDBC batch

Giả sử một update có bốn placeholder:

```sql
UPDATE product
SET display_name = ?, unit_price = ?, status = ?
WHERE id = ?
```

Thêm 1000 bộ tham số vào JDBC batch không mặc nhiên biến SQL template thành một statement có 4000 placeholder. Template vẫn có bốn vị trí và nhiều bộ giá trị.

Ngược lại, nếu ứng dụng tạo một multi-row insert với 1000 dòng, mỗi dòng bốn giá trị, câu SQL đó có thể có 4000 placeholder.

| Hình thức | Giới hạn cần đánh giá |
| --- | --- |
| JDBC batch với prepared statement | Số bộ tham số, bộ đệm driver, cách execute/rewrite batch |
| Một SQL multi-row | Tổng placeholder, độ dài SQL và dung lượng statement/request |
| Driver rewrite batch | Giới hạn có thể thay đổi theo cách driver gộp thực thi |

Vì driver có thể rewrite hoặc chia batch, cần kiểm tra đúng cơ chế đang bật. Không áp dụng công thức “giới hạn tham số chia số cột” cho mọi JDBC batch nếu driver không tạo một SQL nhiều dòng theo cách đó.

Cũng không chỉ dựa vào số placeholder. Một lô ít tham số nhưng mỗi giá trị lớn vẫn có thể chạm giới hạn gói tin, bộ đệm hoặc thời gian thực thi.

## 5. Những giới hạn phải xác nhận trong môi trường thật

| Nhóm | Nội dung cần kiểm tra |
| --- | --- |
| JDBC driver | Hỗ trợ batch, cách buffer, rewrite và update counts |
| Database | Giới hạn statement/parameter/request, kích thước dữ liệu và thời gian xử lý |
| Generated keys | Khả năng trả khóa, thứ tự/ánh xạ khóa và giới hạn với batch |
| JVM | Heap khả dụng, tốc độ cấp phát, GC và dữ liệu caller còn giữ |
| Transaction | Thời gian giữ khóa, transaction log/undo và chi phí rollback |
| Connection pool | Số worker giữ connection và thời gian chờ |

Các con số giới hạn phụ thuộc hệ quản trị, phiên bản và cấu hình. Dùng thông tin tương ứng với dependency/driver thực sự của dự án, rồi xác nhận bằng kiểm thử có dữ liệu gần với triển khai.

Một database nhẹ trong test có thể hữu ích cho kiểm tra logic nhưng không chứng minh batch size đó phù hợp với driver production.

## 6. Bắt đầu đo bằng nhiều kích thước ứng viên

Có thể chọn một số mức thử như 100, 250, 500, 1000 để khảo sát; đây là các điểm đo minh họa, không phải khuyến nghị rằng mức lớn nhất hoặc mức 500 luôn tốt nhất.

Giữ cố định những yếu tố sau khi so sánh:

1. Cùng lượng dữ liệu và phân bố kích thước.
2. Cùng SQL, chỉ mục và ràng buộc.
3. Cùng chính sách commit/rollback.
4. Cùng số worker và connection pool.
5. Cùng driver/configuration quan trọng.
6. Cách đo có giai đoạn warm-up phù hợp và số lần lặp đủ để thấy dao động.

Một bảng kết quả để điền từ phép đo:

| Lệnh/flush | Dung lượng lô | Thời gian tổng | Độ trễ flush | Đỉnh heap/GC | Lỗi/chờ khóa |
| --- | --- | --- | --- | --- | --- |
| 100 | Theo dữ liệu thật | Đo | Đo | Đo | Đo |
| 250 | Theo dữ liệu thật | Đo | Đo | Đo | Đo |
| 500 | Theo dữ liệu thật | Đo | Đo | Đo | Đo |
| 1000 | Theo dữ liệu thật | Đo | Đo | Đo | Đo |

Nếu tăng kích thước chỉ cải thiện rất ít nhưng làm độ trễ, bộ nhớ hoặc rollback cost tăng rõ, không cần tiếp tục đẩy batch lớn hơn. Chọn một vùng vận hành có khoảng dự phòng dựa trên số đo, không chỉ một điểm có throughput cao nhất trong thử nghiệm ngắn.

## 7. Mẫu giới hạn cả số lệnh và dung lượng ước tính

Ví dụ dùng Java 17. Đối tượng đầu vào:

```java
package example.model;

import java.util.Objects;

public record DescriptionChange(long productId, String description) {
    public DescriptionChange {
        Objects.requireNonNull(description, "description is required");
    }
}
```

Mapper:

```java
package example.persistence;

import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Update;

public interface ProductBatchMapper {

    @Update("UPDATE product SET description = #{description} WHERE id = #{id}")
    void updateDescription(
            @Param("id") long id,
            @Param("description") String description);
}
```

Dịch vụ nhận hàm ước lượng từ ứng dụng, thay vì khẳng định có một phép tính byte chính xác cho mọi driver:

```java
package example.service;

import example.model.DescriptionChange;
import example.persistence.ProductBatchMapper;
import java.sql.Statement;
import java.util.List;
import java.util.Objects;
import java.util.function.ToLongFunction;
import org.apache.ibatis.executor.BatchResult;
import org.apache.ibatis.session.ExecutorType;
import org.apache.ibatis.session.SqlSession;
import org.apache.ibatis.session.SqlSessionFactory;

public final class BatchDescriptionWriter {
    private final SqlSessionFactory factory;
    private final int maxRows;
    private final long maxEstimatedBytes;
    private final ToLongFunction<DescriptionChange> estimateBytes;

    public BatchDescriptionWriter(
            SqlSessionFactory factory,
            int maxRows,
            long maxEstimatedBytes,
            ToLongFunction<DescriptionChange> estimateBytes) {
        if (maxRows <= 0 || maxEstimatedBytes <= 0) {
            throw new IllegalArgumentException("Batch limits must be positive");
        }
        this.factory = Objects.requireNonNull(factory);
        this.maxRows = maxRows;
        this.maxEstimatedBytes = maxEstimatedBytes;
        this.estimateBytes = Objects.requireNonNull(estimateBytes);
    }

    public void write(Iterable<DescriptionChange> changes) {
        try (SqlSession session = factory.openSession(ExecutorType.BATCH, false)) {
            try {
                ProductBatchMapper mapper =
                        session.getMapper(ProductBatchMapper.class);
                int pendingRows = 0;
                long pendingBytes = 0;

                for (DescriptionChange change : changes) {
                    long itemBytes = estimateBytes.applyAsLong(change);
                    if (itemBytes <= 0 || itemBytes > maxEstimatedBytes) {
                        throw new IllegalArgumentException(
                                "Item requires a separate size policy");
                    }

                    boolean rowLimitReached = pendingRows == maxRows;
                    boolean byteLimitReached =
                            itemBytes > maxEstimatedBytes - pendingBytes;
                    if (pendingRows > 0 && (rowLimitReached || byteLimitReached)) {
                        checkExecution(session.flushStatements());
                        pendingRows = 0;
                        pendingBytes = 0;
                    }

                    mapper.updateDescription(
                            change.productId(), change.description());
                    pendingRows++;
                    pendingBytes += itemBytes;
                }

                if (pendingRows > 0) {
                    checkExecution(session.flushStatements());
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

    private static void checkExecution(List<BatchResult> results) {
        for (BatchResult result : results) {
            for (int count : result.getUpdateCounts()) {
                if (count < 0 && count != Statement.SUCCESS_NO_INFO) {
                    throw new IllegalStateException("Batch execution failed");
                }
            }
        }
    }
}
```

Ví dụ giả định transaction JDBC và bảng hỗ trợ giao dịch. Hàm ước lượng phải được hiệu chỉnh theo dữ liệu và phép đo; giới hạn byte ở đây không phải một bộ đo heap thật hoặc một bảo đảm không vượt giới hạn driver.

Chính sách minh họa từ chối một phần tử vượt riêng giới hạn. Ứng dụng khác có thể xử lý nó bằng một tuyến riêng phù hợp. Không âm thầm coi nó vừa lô chỉ vì giới hạn số dòng chưa chạm.

`checkExecution` kiểm tra trạng thái thực thi, chấp nhận `SUCCESS_NO_INFO` và không yêu cầu mỗi update phải tác động đúng một dòng. Nếu nghiệp vụ cần yêu cầu đó, bổ sung chính sách xác minh số dòng, bao gồm cách xử lý khi driver không cung cấp số chính xác.

## 8. Vì sao dùng Iterable chưa đủ bảo đảm bộ nhớ thấp?

`Iterable` trong ví dụ cho phép nguồn được đọc dần, nhưng caller vẫn có thể truyền một list đã chứa toàn bộ dữ liệu. Trong trường hợp đó, flush không giải phóng list của caller.

Cần xem cả pipeline:

```text
Nguồn dữ liệu
    -> Parse/biến đổi
    -> Hàng đợi hoặc danh sách trung gian
    -> Đối tượng tham số batch
    -> Bộ đệm driver
```

Một hàng đợi không giới hạn giữa producer và writer có thể chiếm nhiều bộ nhớ hơn bản thân batch. Nếu dùng nguồn có tài nguyên như file hoặc cursor, phạm vi đóng của nguồn cũng phải rõ.

Đọc cursor và ghi batch trên cùng connection còn phụ thuộc giới hạn streaming của driver và thứ tự flush/query. Không thay nguồn thành cursor chỉ để giảm list mà bỏ qua vòng đời tài nguyên và khả năng chạy lệnh xen kẽ.

## 9. Số worker làm thay đổi ngân sách tổng

Một batch vừa trong bộ nhớ khi chạy một worker chưa chắc phù hợp khi chạy nhiều worker.

```text
Ngân sách phần chờ toàn ứng dụng
    ≈ Tổng phần chờ của mọi worker
      + dữ liệu nguồn / hàng đợi / kết quả còn giữ
```

Ngoài heap, nhiều worker còn tranh connection, khóa và tài nguyên database. Tăng đồng thời cả batch size lẫn số worker làm khó xác định nguyên nhân khi hệ thống bắt đầu chậm hoặc lỗi.

Nên thay từng chiều trong phép đo và quan sát throughput cùng độ trễ, thời gian chờ pool, GC và chờ khóa. Một mức đồng thời cao hơn không mặc nhiên tăng thông lượng khi database đã bão hòa.

Mỗi worker phải sở hữu raw session riêng; không cho nhiều luồng cùng thêm lệnh vào một session BATCH.

## 10. Nhóm SQL động cũng chiếm tài nguyên

Cùng 500 mapper call nhưng một workload có một SQL template và workload khác có nhiều nhánh update khác nhau có thể giữ số nhóm statement rất khác.

BatchExecutor thường tiếp tục nhóm hiện tại khi mapped statement và SQL khớp theo thứ tự liền kề. Các thay đổi cấu trúc hoặc query xen kẽ có thể làm batch bị chia/flush sớm.

Khi đo, cần ghi nhận kích thước nhóm thực thi thực tế, không chỉ bộ đếm số input. Một thuộc tính `batchSize = 500` không bảo đảm driver nhận các nhóm 500 lệnh nếu giữa vòng lặp có SELECT thực thi sau từng update.

Có thể gom dữ liệu cùng hình dạng nếu đúng nghiệp vụ, nhưng không đổi thứ tự lệnh mà chưa xét ràng buộc và tác động đồng thời.

## 11. Flush nhỏ hơn không tự giảm toàn bộ chi phí transaction

Giả sử xử lý 100000 lệnh, flush mỗi 200 nhưng chỉ commit cuối. Phần đang chờ ở executor được giới hạn, nhưng transaction vẫn có thể rất lớn.

Cơ sở dữ liệu có thể còn giữ:

- Khóa hoặc các thông tin kiểm soát đồng thời.
- Undo/transaction log và các phiên bản cần thiết.
- Connection đang tham gia giao dịch.
- Chi phí hủy toàn bộ phần chưa commit nếu lỗi cuối tác vụ.

Nếu muốn commit mỗi lô, phải xác nhận nghiệp vụ cho phép một phần đã hoàn tất. Nếu cần công bố toàn bộ dữ liệu một lần, có thể cân nhắc thiết kế staging và một bước kích hoạt phù hợp thay vì tự đổi hợp đồng sang commit từng phần.

Batch size, transaction size và chiến lược công bố dữ liệu cần được chọn cùng nhau nhưng không đồng nhất.

## 12. Điều chỉnh khi chạm giới hạn hoặc có lỗi

Phân loại lỗi trước khi giảm batch:

| Lỗi/biểu hiện | Hướng đánh giá |
| --- | --- |
| Bộ nhớ hoặc buffer tăng theo kích thước | Giảm phần chờ, xem nguồn/hàng đợi và phần tử lớn |
| Request/statement vượt giới hạn | Xem cách driver rewrite và kích thước SQL/payload thật |
| Timeout khi flush lớn | Đo SQL, tải server, khóa và thời gian thực thi |
| Vi phạm constraint ở một bản ghi | Sửa dữ liệu/quy tắc; chỉ giảm lô không làm bản ghi hợp lệ |
| Deadlock | Xem thứ tự cập nhật, độ dài transaction và chính sách retry |
| Kết quả commit chưa rõ | Đối chiếu/idempotency; không chỉ chia nhỏ rồi chạy lại mù |

Một cơ chế tự giảm batch sau lỗi cần biết lỗi có thể thử lại hay không và trạng thái transaction hiện tại. Không chạy lại phần dữ liệu trên transaction đã lỗi hoặc giả định chưa có lệnh nào chạy.

Với auto-commit false và tài nguyên transactional, rollback toàn bộ lần thử chưa commit giúp có ranh giới rõ hơn cho retry. Nếu đã commit từng phần, cần checkpoint và định danh xử lý để không lặp tác động ở phần trước.

## 13. Kiểm thử các ranh giới kích thước

Một bộ kiểm thử nên có:

1. Nguồn rỗng, đúng một phần tử và đúng bằng giới hạn số lệnh.
2. Có một phần dư sau lô cuối đầy.
3. Chạm giới hạn dung lượng trước giới hạn số lệnh.
4. Một phần tử riêng lẻ vượt giới hạn ước tính.
5. Dữ liệu có kích thước lệch lớn so với trung bình.
6. Lỗi ở lô sau khi một vài lô đã flush nhưng chưa commit.
7. Driver trả update counts không chính xác từng dòng.
8. Nhiều worker theo mức đồng thời dự kiến.

Ngoài tính đúng của số lần flush, xác nhận dữ liệu cuối cùng và rollback. Nếu hệ thống dùng generated keys, kiểm tra cả việc trả/ánh xạ khóa ở các kích thước thực tế.

Đo đỉnh bộ nhớ và GC trên khối lượng đại diện, không chỉ kiểm tra có tránh được `OutOfMemoryError` trong một lần chạy. Cần có khoảng dự phòng cho dao động dữ liệu và công việc khác của ứng dụng.

## 14. Quy trình chọn giá trị vận hành

Xác định trước ranh giới transaction và chính sách với phần tử quá lớn. Sau đó đo nhiều kích thước trong các giới hạn driver, dùng dữ liệu và mức đồng thời đại diện. Chọn một vùng có throughput phù hợp, độ trễ/GC ổn định và khoảng dự phòng, rồi tiếp tục quan sát khi workload thay đổi.

Một batch size tốt là giới hạn được hỗ trợ bởi bằng chứng của hệ thống đang chạy. Giới hạn số lệnh giữ phần chờ dễ kiểm soát; giới hạn dung lượng xử lý dữ liệu không đồng đều; ranh giới transaction giữ đúng hợp đồng nghiệp vụ. Cả ba cần được thiết kế cùng nhau để batch vừa hiệu quả vừa có thể phục hồi khi lỗi.