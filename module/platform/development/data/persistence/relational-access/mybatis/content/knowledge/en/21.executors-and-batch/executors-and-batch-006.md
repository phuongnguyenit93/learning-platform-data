# Thời điểm flush và ảnh hưởng của truy vấn xen kẽ

Trong `ExecutorType.BATCH`, lệnh ghi có thể đã được thêm vào batch nhưng chưa chạy tại cơ sở dữ liệu. Flush là bước đưa những lệnh đang chờ tới JDBC. Việc chọn lúc flush quyết định kích thước nhóm thực thi, thời điểm lỗi xuất hiện và lúc ứng dụng có thể đọc kết quả batch.

Một truy vấn xen giữa các lệnh ghi có thể làm batch được flush sớm. Vì vậy, cần quan sát cả thứ tự mapper call lẫn đường thực thi thực tế của query, bao gồm khả năng query được đáp ứng từ cache.

## 1. Bốn thời điểm cần tách riêng

```text
Gọi mapper ghi
    -> Bind tham số và thêm lệnh vào batch
    -> Flush: thực thi batch ở JDBC
    -> Commit: xác nhận transaction
```

| Thời điểm | Điều đã xảy ra |
| --- | --- |
| Mapper call được nhận | Chưa chắc cơ sở dữ liệu đã chạy lệnh |
| Lệnh đã được thêm vào batch | Executor đang giữ trạng thái chờ |
| Flush hoàn tất | JDBC đã thực thi phần đang chờ và có thể trả update counts |
| Commit hoàn tất | Transaction được xác nhận theo cơ chế quản lý |

Với auto-commit false, nhiều lần flush vẫn có thể thuộc cùng một transaction. Flush không phải một commit nhỏ.

## 2. Những điểm nào làm thay đổi trạng thái batch?

| Thao tác | Hành vi thông thường với BATCH |
| --- | --- |
| `session.flushStatements()` | Thực thi các nhóm đang chờ và trả `BatchResult` |
| Query thực sự đi xuống `BatchExecutor` | Flush các lệnh đang chờ trước khi thực thi query |
| `session.commit()` | Xử lý các lệnh chờ trước khi kết thúc transaction |
| `session.rollback()` | Bỏ các lệnh còn chờ và rollback phần đã thực thi chưa commit theo phạm vi transaction |
| `session.clearCache()` | Xóa local cache; không phải lệnh flush batch |
| Chỉ dựng/đọc `BoundSql` | Không tự thực thi batch tại JDBC |
| Đóng session | Không phải cam kết gửi và commit phần chờ; đường đóng/rollback cần được hiểu đúng |

Một lần gọi flush khi không có lệnh đang chờ có thể chỉ trả danh sách rỗng. Số lần gọi API flush không nhất thiết bằng số lần JDBC `executeBatch()` thực sự chạy.

Các nhận định trong bài giả định cơ chế MyBatis thông thường, không có plugin tùy chỉnh thay đổi hành vi thực thi.

## 3. Ví dụ mapper để quan sát truy vấn xen kẽ

```java
package example.persistence;

import java.math.BigDecimal;
import org.apache.ibatis.annotations.Options;
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Select;
import org.apache.ibatis.annotations.Update;

public interface ProductBatchMapper {

    @Update("UPDATE product SET unit_price = #{price} WHERE id = #{id}")
    void updatePrice(@Param("id") long id, @Param("price") BigDecimal price);

    @Select("SELECT COUNT(*) FROM product WHERE unit_price >= #{threshold}")
    @Options(useCache = false)
    long countAtLeast(@Param("threshold") BigDecimal threshold);
}
```

Query minh họa không dùng cache cấp hai để dễ quan sát. Các lệnh ghi thông thường còn xóa local cache của session, nên query sau các lệnh ghi đang chờ đi tới executor để thực thi trong trường hợp này.

`void` ở method update tránh tạo kỳ vọng rằng giá trị trả ngay là số dòng cuối cùng. Với BATCH, kết quả số dòng phải được đọc theo cơ chế batch sau thực thi.

## 4. Timeline của một truy vấn xen giữa

```java
try (org.apache.ibatis.session.SqlSession session = factory.openSession(
        org.apache.ibatis.session.ExecutorType.BATCH, false)) {
    try {
        ProductBatchMapper mapper =
                session.getMapper(ProductBatchMapper.class);

        mapper.updatePrice(1L, new java.math.BigDecimal("100000"));
        mapper.updatePrice(2L, new java.math.BigDecimal("200000"));

        long count = mapper.countAtLeast(new java.math.BigDecimal("150000"));

        mapper.updatePrice(3L, new java.math.BigDecimal("300000"));
        java.util.List<org.apache.ibatis.executor.BatchResult> tail =
                session.flushStatements();

        session.commit();
    } catch (RuntimeException exception) {
        session.rollback();
        throw exception;
    }
}
```

Ví dụ giả định factory/mapper đã được cấu hình, transaction JDBC phù hợp và bảng hỗ trợ giao dịch.

Luồng thực tế:

```text
Update 1 -> Add batch
Update 2 -> Add batch

countAtLeast(...)
    -> Flush nhóm update 1 và 2
    -> Thực thi SELECT trên cùng transaction
    -> Trả số đếm

Update 3 -> Add batch mới
flushStatements()
    -> Thực thi update 3
    -> Trả kết quả cho phần vừa flush

commit()
    -> Không còn update đang chờ trong ví dụ
    -> Commit transaction
```

Query có thể đọc các thay đổi của update 1 và 2 trước commit vì chúng đã được thực thi trên cùng transaction. Việc nhìn thấy dữ liệu mới trong query không có nghĩa các thay đổi đó đã được commit cho mọi transaction khác.

Biến `tail` chỉ chứa kết quả của phần chờ khi flush tường minh, tức update 3 trong ví dụ. Nó không tự chứa lại kết quả update 1 và 2 đã được flush trước query.

## 5. Flush ngầm định có thể làm mất điểm thu thập kết quả mong muốn

Khi BatchExecutor flush trước query, danh sách kết quả flush được dùng trong luồng thực thi nội bộ; method SELECT không trả nó cho caller dưới dạng `BatchResult`.

Nếu sau đó gọi:

```java
session.flushStatements();
```

mà không có ghi mới, kết quả có thể rỗng. Không nên kết luận các lệnh trước chưa từng chạy hoặc tìm lại toàn bộ kết quả batch cũ từ lần flush rỗng đó.

Nếu nghiệp vụ cần kiểm tra update counts trước khi đọc tiếp, hãy flush tường minh trước query:

```java
mapper.updatePrice(1L, new java.math.BigDecimal("100000"));
mapper.updatePrice(2L, new java.math.BigDecimal("200000"));

java.util.List<org.apache.ibatis.executor.BatchResult> results =
        session.flushStatements();

for (org.apache.ibatis.executor.BatchResult result : results) {
    int[] counts = result.getUpdateCounts();
    // Áp dụng chính sách kiểm tra số dòng/trạng thái của ứng dụng tại đây.
}

long count = mapper.countAtLeast(new java.math.BigDecimal("150000"));
```

Sau flush tường minh, query không còn một nhóm ghi đang chờ cần gửi. MyBatis có thể vẫn đi qua phần xử lý flush nội bộ, nhưng không có batch write cũ để thực thi lần nữa.

Khi kiểm tra `counts`, cần xử lý `Statement.SUCCESS_NO_INFO` và các trạng thái JDBC thích hợp; không coi mọi phần tử đều là số dòng không âm. Một driver báo thành công không kèm số dòng chưa đủ chứng minh mỗi lệnh tác động chính xác một dòng nếu nghiệp vụ cần bảo đảm đó.

## 6. Mẫu vòng lặp làm batch bị chia nhỏ

```java
for (PriceChange change : changes) {
    mapper.updatePrice(change.productId(), change.price());
    mapper.countAtLeast(threshold);
}
```

Đoạn này giả định ứng dụng có kiểu đầu vào `PriceChange` chứa mã và giá. Nếu mỗi query thực sự xuống executor, các update có thể bị flush từng lệnh một thay vì gom thành nhóm lớn.

```text
Update A -> Query -> Flush A
Update B -> Query -> Flush B
Update C -> Query -> Flush C
```

Việc chọn BATCH không đủ để đạt lợi ích nếu luồng gọi thường xuyên tạo các điểm flush sớm.

Một cách tổ chức khác, nếu đúng với nghiệp vụ, là:

```text
Tích lũy một lô ghi
    -> Flush tường minh
    -> Kiểm tra BatchResult
    -> Thực hiện query kiểm tra cần thiết cho lô
    -> Tiếp tục lô sau
```

Hoặc chuẩn bị dữ liệu đọc cần thiết trước pha ghi. Tuy nhiên, không đổi thứ tự đọc/ghi nếu việc đó làm thay đổi quyết định nghiệp vụ hay tạo race. Kiểm tra dữ liệu hiện tại quan trọng cần được bảo vệ bằng điều kiện SQL, khóa hoặc ràng buộc phù hợp; một pre-check sớm không tự thay được bảo đảm đó.

## 7. Không phải mọi lời gọi SELECT đều ép flush

Cơ chế flush trước query nằm tại đường thực thi của BatchExecutor. Một query được trả từ cache trước khi đi tới đó có thể không kích hoạt đường flush mà người gọi đang kỳ vọng.

Ví dụ cần chú ý là đọc và ghi ở hai namespace có cache cấp hai riêng. Lệnh ghi có thể invalidation cache của namespace ghi, trong khi query của namespace khác vẫn có một kết quả cache cũ. Khi đó query có thể vừa không quan sát thay đổi đang chờ vừa không đi qua flush trước query như trường hợp truy vấn JDBC thật.

Không dùng quy tắc “cứ gọi SELECT là batch chắc chắn đã chạy” làm hợp đồng ứng dụng. Nếu cần batch đã được thực thi, gọi `flushStatements()` rõ ràng.

Cũng cần nhớ: flush không tự invalidation mọi cache có thể liên quan tới cùng bảng. Sau flush, một query từ một cache khác vẫn cần chính sách nhất quán phù hợp. Xóa local cache không giải quyết mọi cache cấp hai, snapshot hoặc replica lag.

## 8. Cấu trúc SQL và flush cùng quyết định số nhóm

BatchExecutor thường tiếp tục nhóm hiện tại khi cùng mapped statement và cùng chuỗi SQL đã tạo theo thứ tự liền kề. Một flush kết thúc phần đang tích lũy hiện tại.

```text
A, A, A, flush, A, A
    -> Nhóm trước flush
    -> Nhóm mới sau flush
```

Ngay cả khi SQL sau flush giống hệt SQL trước đó, đó vẫn là một lần tích lũy mới.

Nếu xen một mapped statement B khác:

```text
A, A, B, A
```

cũng có thể tạo các nhóm riêng theo thứ tự. Hai nguyên nhân này khác nhau:

| Nguyên nhân chia nhóm | Ví dụ |
| --- | --- |
| Thay đổi mapped statement hoặc SQL | Các nhánh update động có projection/placeholder khác |
| Flush cắt giai đoạn tích lũy | Query JDBC xen giữa hoặc flush tường minh |

Khi tối ưu, cần đo cả hai. Chỉ làm SQL template giống nhau nhưng vẫn SELECT sau từng update có thể không đạt kích thước batch mong muốn.

## 9. Generated keys: flush trước khi lấy giá trị làm tham số đọc

Với insert batch dùng generated keys, khóa có thể chỉ được gán sau khi batch thực thi. Một lỗi tinh tế là:

```java
insertMapper.insert(row);
Product product = readMapper.findById(row.getId());
```

Đoạn này minh họa một mapper insert có cấu hình khóa sinh tự động và đối tượng `row` nhận khóa. Java đánh giá `row.getId()` trước khi gọi `findById`. Nếu khóa đang null vì chưa flush, query nhận tham số null.

Dù query thực tế sau đó làm flush batch, việc đó không quay lại thay giá trị đối số Java đã được đánh giá trước lời gọi.

Cần tách thời điểm:

```java
insertMapper.insert(row);
session.flushStatements();
Long generatedId = row.getId();
Product product = readMapper.findById(generatedId);
```

Ví dụ cần được áp dụng với mapper/kiểu dữ liệu thực tế có generated keys được hỗ trợ đúng bởi driver. Flush giúp khóa được xử lý theo cơ chế đó, nhưng không có nghĩa bản ghi đã commit.

## 10. Lỗi update có thể xuất hiện tại dòng SELECT

Nếu update đang chờ vi phạm ràng buộc, query xen giữa có thể kích hoạt flush và ném lỗi ngay trước khi SELECT thực sự chạy.

Stack trace có thể dẫn người đọc tới method SELECT, nhưng câu gây lỗi là một statement ghi đã tích lũy trước đó.

Khi chẩn đoán:

1. Xác định query có đang kích hoạt flush không.
2. Đọc nguyên nhân JDBC và thông tin nhóm batch thất bại.
3. Đối chiếu mapped statement/SQL ghi cùng các tham số của nhóm đó.
4. Không sửa cú pháp SELECT nếu lỗi thật thuộc update đang chờ.

Một lỗi batch có thể xảy ra sau khi một số lệnh đã thực thi. Với auto-commit false và tài nguyên transactional, rollback có thể hủy phần thay đổi chưa commit chung. Không tự chạy lại riêng câu lệnh được cho là lỗi nếu chưa xác định trạng thái toàn bộ đơn vị công việc.

## 11. Rollback khác với flush gửi lệnh

Giả sử:

```text
Lô A đã flush
Lô B còn chờ
Nghiệp vụ phát sinh lỗi
Rollback
```

Rollback cần giải quyết hai phần:

- Các thay đổi của A đã ở cơ sở dữ liệu nhưng chưa commit: hủy theo transaction.
- Các lệnh B chưa thực thi: bỏ phần chờ, không cần chạy chúng chỉ để rồi hủy.

Không gọi flush trong khối xử lý lỗi với suy nghĩ “phải gửi hết trước rollback”. Điều đó có thể thực thi thêm công việc không còn được yêu cầu và gây lỗi mới.

Đóng session cũng không phải cách yêu cầu lưu batch. Với raw session, phải commit hoặc rollback theo quyết định nghiệp vụ và đóng tài nguyên trong phạm vi rõ ràng; không dựa vào `close()` để tự xác nhận dữ liệu.

## 12. Chọn nhịp flush và nhịp commit riêng

| Nhịp | Mục tiêu |
| --- | --- |
| Flush | Kiểm soát phần đang chờ, thời điểm lỗi và lúc thu thập kết quả |
| Commit | Xác định phần dữ liệu được xác nhận nguyên tử |

Có thể flush mỗi 500 lệnh rồi commit cuối cùng. Cũng có thể commit từng lô nếu nghiệp vụ cho phép hoàn tất từng phần. Không hoán đổi hai mô hình này chỉ vì cùng dùng từ “lô”.

Flush thường giải phóng trạng thái tích lũy ở executor, nhưng transaction dài vẫn có thể giữ connection, khóa hoặc tài nguyên ở server. Nếu mục tiêu là giảm chi phí transaction, chỉ thay số lần flush chưa chắc đủ.

Nếu có query ngầm làm flush giữa các lần đếm, một biến ứng dụng tên `pendingCount` có thể không còn phản ánh số lệnh thực sự đang chờ. Tổ chức pha ghi/đọc và điểm flush rõ ràng giúp chỉ số theo dõi có ý nghĩa.

## 13. Trong MyBatis–Spring

Một template cấu hình BATCH vẫn cần một phạm vi session/transaction bao quanh các mapper call để tích lũy như mong muốn. Nếu session bị hoàn tất sau mỗi call, có thể xảy ra flush sớm theo vòng đời của thành phần tích hợp.

Khi cần lấy kết quả flush qua mapper được quản lý, có thể dùng:

```java
@org.apache.ibatis.annotations.Flush
java.util.List<org.apache.ibatis.executor.BatchResult> flush();
```

Method này là điểm flush tường minh; service vẫn quản lý transaction theo cấu hình Spring. Không mở một raw session khác chỉ để flush vì session đó không chứa batch đang chờ của session ban đầu.

Các query khác trong service, kể cả do code hỗ trợ hoặc mapping quan hệ phát sinh, có thể ảnh hưởng thứ tự thực thi. Khi tối ưu batch, quan sát luồng mapper thực tế thay vì chỉ nhìn vòng lặp update chính.

## 14. Kiểm thử thời điểm thực thi

Nên thiết kế các trường hợp:

| Kịch bản | Điều cần xác nhận |
| --- | --- |
| Nhiều update rồi flush | Batch thực thi tại điểm kiểm soát |
| Update rồi query JDBC | Phần chờ được thực thi trước query |
| Update rồi query được đáp ứng từ cache | Không dựa vào query đó làm bảo đảm flush |
| Flush rồi query rồi flush rỗng | Không thực thi lặp các lệnh cũ |
| Update có lỗi rồi SELECT | Nhận diện lỗi flush thuộc statement ghi |
| Một lô đã flush, lô sau lỗi | Rollback toàn bộ phần chưa commit theo hợp đồng |
| Insert generated keys | Lấy khóa sau thời điểm flush phù hợp rồi mới bind vào query |
| Nhiều lần flush trước commit | Chưa thấy phần ghi từ transaction độc lập theo mức nhất quán được chọn cho tới commit thích hợp |

Có thể quan sát `addBatch`, `executeBatch`, SQL thực thi và transaction boundary bằng công cụ JDBC phù hợp. Không suy ra số lần batch chạy chỉ từ số mapper call hoặc số lần log “flush”.

Để đánh giá hiệu năng, so sánh cùng SQL, cùng lượng dữ liệu và cùng chính sách commit. Nếu một phiên bản thêm SELECT sau mỗi update, đó là một thay đổi luồng thực thi đáng kể cần được ghi nhận trong phép đo.

## 15. Giữ điểm flush có chủ đích

Hãy dùng flush tường minh khi cần kết quả batch hoặc cần kiểm soát thời điểm gửi lệnh. Hạn chế query xen kẽ không cần thiết, nhưng giữ nguyên thứ tự cần cho tính đúng của nghiệp vụ. Sau flush, xử lý số dòng và lỗi trước khi quyết định tiếp tục hay rollback.

Tách rõ phần chờ trong executor, phần đã thực thi chưa commit và phần đã commit giúp giải thích đúng cả dữ liệu đọc lại, thời điểm ngoại lệ lẫn hiệu năng của một luồng MyBatis BATCH.