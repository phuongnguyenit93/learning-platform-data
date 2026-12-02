# Phát hiện xung đột qua số hàng bị ảnh hưởng

Một câu `UPDATE` hoặc `DELETE` có điều kiện có thể dùng số hàng bị ảnh hưởng để cho biết thay đổi còn hợp lệ hay không. Trong MyBatis, Mapper trả `int` giúp service phân biệt trường hợp đúng một hàng được ghi với trường hợp điều kiện không còn khớp.

Cơ chế này phát huy tác dụng khi điều kiện cạnh tranh nằm ngay trong SQL, chẳng hạn phiên bản bản ghi, trạng thái hiện tại hoặc lượng tồn kho còn lại. Chỉ kiểm tra số hàng của một `UPDATE WHERE id = ...` không tự phát hiện được mọi lost update.

## 1. Đưa điều kiện vào cùng thao tác ghi

Một luồng đọc rồi ghi giá trị mới có thể gặp cạnh tranh:

```text
A đọc tài liệu phiên bản 4
B đọc tài liệu phiên bản 4
A ghi nội dung mới
B ghi nội dung khác dựa trên dữ liệu cũ
```

Nếu cả hai chỉ cập nhật theo ID, mỗi lệnh đều có thể trả 1 dù B ghi đè thay đổi của A. Số hàng bằng 1 ở đây chỉ cho biết có một hàng khớp điều kiện quá yếu.

Thêm phiên bản dự kiến vào `WHERE`:

```sql
UPDATE document
SET title = :newTitle,
    version = version + 1
WHERE id = :id
  AND version = :expectedVersion;
```

Cơ sở dữ liệu kiểm tra điều kiện và ghi trong cùng một statement. Khi một lần ghi thành công nâng phiên bản lên 5, một lệnh khác vẫn yêu cầu phiên bản 4 sẽ không còn khớp theo đường thực thi cạnh tranh thông thường.

Tùy cơ sở dữ liệu và mức cô lập, một số tình huống còn có thể phát sinh lỗi khóa hoặc serialization thay vì chỉ trả 0. Các lỗi đó vẫn cần được xử lý theo chính sách riêng.

## 2. Ý nghĩa của 0, 1 và nhiều hàng

Giả sử câu SQL được thiết kế để tác động tối đa một hàng theo khóa duy nhất:

| Kết quả | Cách diễn giải phù hợp |
|---:|---|
| `1` | Một hàng thỏa toàn bộ điều kiện đã được xử lý theo hợp đồng statement/driver |
| `0` | Không có hàng thỏa điều kiện tại thời điểm thực thi; có thể là xung đột hoặc một trạng thái khác |
| Lớn hơn `1` | Không phù hợp kỳ vọng một hàng; cần xem lại điều kiện, khóa và SQL thực tế |
| Exception | SQL không hoàn tất bình thường; không coi như kết quả 0 |

Để cách diễn giải đáng tin cậy, schema phải bảo đảm khóa dùng trong điều kiện có phạm vi đúng. Nếu `id` chỉ duy nhất trong tenant, cần đưa cả tenant vào điều kiện và ràng buộc tương ứng.

Một kết quả 1 cũng chưa đồng nghĩa giao dịch đã commit. Statement có thể thành công nhưng bước sau của cùng giao dịch thất bại và khiến thay đổi bị rollback.

## 3. Mapper optimistic locking đầy đủ

Giả sử bảng `document` có ID duy nhất, tenant và cột phiên bản không null:

```sql
CREATE TABLE document (
    id BIGINT PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    title VARCHAR(255) NOT NULL,
    version BIGINT NOT NULL DEFAULT 0
);
```

Mapper:

```java
package example.document;

import org.apache.ibatis.annotations.Param;

public interface DocumentMapper {
    int updateTitle(@Param("tenantId") long tenantId,
                    @Param("id") long id,
                    @Param("title") String title,
                    @Param("expectedVersion") long expectedVersion);
}
```

XML:

```xml
<mapper namespace="example.document.DocumentMapper">
    <update id="updateTitle">
        UPDATE document
        SET title = #{title},
            version = version + 1
        WHERE tenant_id = #{tenantId}
          AND id = #{id}
          AND version = #{expectedVersion}
    </update>
</mapper>
```

Phiên bản và thay đổi dữ liệu nằm trong cùng một câu SQL. MyBatis không tự thêm điều kiện version chỉ vì model Java có trường tên `version`.

Việc tăng version khi ghi thành công còn bảo đảm statement thực sự thay đổi trạng thái phiên bản, kể cả khi tiêu đề mới giống tiêu đề cũ. Điều này giúp hợp đồng cập nhật rõ hơn trước sự khác biệt giữa số hàng khớp và số hàng có giá trị thay đổi ở một số driver.

## 4. Service phải biến kết quả thành quyết định nghiệp vụ

```java
public class DocumentWriteConflictException extends RuntimeException {
    public DocumentWriteConflictException(long documentId,
                                           long expectedVersion) {
        super("Không thể cập nhật tài liệu " + documentId
                + " với phiên bản " + expectedVersion);
    }
}
```

```java
@Service
public class DocumentService {
    private final DocumentMapper documentMapper;

    public DocumentService(DocumentMapper documentMapper) {
        this.documentMapper = documentMapper;
    }

    @Transactional
    public void rename(long tenantId,
                        long documentId,
                        String title,
                        long expectedVersion) {
        int affected = documentMapper.updateTitle(
                tenantId, documentId, title, expectedVersion);

        if (affected == 0) {
            throw new DocumentWriteConflictException(
                    documentId, expectedVersion);
        }
        if (affected != 1) {
            throw new IllegalStateException(
                    "Cập nhật tài liệu tác động số hàng không mong muốn: "
                            + affected);
        }
    }
}
```

Ví dụ giả định Mapper dùng Executor thông thường như `SIMPLE`/`REUSE`, transaction manager cùng nguồn dữ liệu và phương thức được gọi qua proxy Spring. Dữ liệu đầu vào như tiêu đề và phiên bản cần được kiểm tra theo hợp đồng ứng dụng.

Khi trả 0, cơ sở dữ liệu chưa nhất thiết ném lỗi SQL. Service chủ động ném runtime exception để luồng nghiệp vụ thất bại và quy tắc rollback mặc định của Spring được áp dụng cho cả đơn vị công việc.

Có thể dùng một loại lỗi optimistic locking phù hợp của Spring thay cho exception riêng nếu đó là quy ước dự án. Điều quan trọng là không bỏ qua kết quả 0 rồi báo cập nhật thành công.

## 5. Không suy diễn mọi kết quả 0 thành cùng một nguyên nhân

Trong ví dụ, 0 có thể do:

- Bản ghi không tồn tại.
- Bản ghi thuộc tenant khác nên không khớp phạm vi.
- Phiên bản đã thay đổi.
- Bản ghi đã bị xóa hoặc có điều kiện bổ sung không còn đúng.

Số hàng tác động chỉ cho biết toàn bộ điều kiện không khớp; nó không cung cấp một mã nguyên nhân chi tiết cho từng mệnh đề `WHERE`.

Nếu API cần phân biệt những trường hợp này, có thể phải đọc thêm dữ liệu theo chính sách truy cập và giao dịch phù hợp. Nhưng một SELECT sau đó mô tả trạng thái lúc đọc thêm, không tự chứng minh chính xác trạng thái ở khoảnh khắc câu UPDATE trước đó trả 0.

Một hợp đồng “không còn cập nhật được với điều kiện đã cung cấp” thường đủ cho luồng chỉnh sửa có version. Không nhất thiết phải cố suy ra một nguyên nhân quá chi tiết từ một số đếm.

## 6. Điều kiện số lượng: giảm tồn kho nguyên tử

Cùng cơ chế có thể bảo vệ một điều kiện về lượng:

```java
int decreaseStock(@Param("id") long id,
                  @Param("quantity") int quantity);
```

```xml
<update id="decreaseStock">
    UPDATE stock
    SET available = available - #{quantity}
    WHERE id = #{id}
      AND available &gt;= #{quantity}
</update>
```

Với `quantity > 0` và khóa ID duy nhất:

- Trả 1 cho biết điều kiện lượng đã được đáp ứng và thao tác ghi diễn ra.
- Trả 0 cho biết không có hàng thỏa điều kiện; có thể là không đủ tồn kho hoặc không tìm thấy hàng.

Service phải chặn quantity bằng 0 hoặc âm theo nghiệp vụ. SQL này không có nghĩa “số âm cũng là một yêu cầu giảm hợp lệ”; giá trị âm có thể đảo ngược ý nghĩa phép trừ.

Một ràng buộc cơ sở dữ liệu phù hợp cho trạng thái tồn kho cũng có thể bổ sung lớp bảo vệ chung. Điều kiện UPDATE và constraint giải quyết những khía cạnh liên quan nhưng không thay thế mọi quy tắc của nhau.

## 7. Điều kiện trạng thái: chỉ một tác vụ nhận quyền xử lý

Giả sử nhiều worker cùng nhìn thấy một công việc ở trạng thái `READY`. Thay vì chỉ SELECT rồi tự nhận, có thể dùng chuyển trạng thái có điều kiện:

```sql
UPDATE background_job
SET state = 'RUNNING',
    worker_id = :workerId
WHERE id = :id
  AND state = 'READY';
```

Worker chỉ tiếp tục theo hợp đồng khi statement báo đúng một hàng. Worker nhận 0 không coi mình đã nhận quyền xử lý thành công.

Đây là một dạng compare-and-set ở tầng dữ liệu: ghi chỉ khi trạng thái cũ còn đúng. Khi triển khai thật còn phải xác định commit quyền nhận việc, xử lý worker dừng giữa chừng, thời hạn quyền xử lý và cách chạy lại.

Một kết quả 0 trong trường hợp này có thể là luồng bình thường “worker khác đã nhận”, không nhất thiết phải được báo như một lỗi hệ thống.

## 8. DELETE cũng có thể kiểm tra phiên bản

```xml
<delete id="deleteIfVersionMatches">
    DELETE FROM document
    WHERE tenant_id = #{tenantId}
      AND id = #{id}
      AND version = #{expectedVersion}
</delete>
```

Nếu tài liệu đã đổi sau khi người dùng tải màn hình xác nhận, lệnh xóa trả 0 thay vì xóa phiên bản mới chỉ dựa trên ID.

Số hàng statement báo thường nói về đối tượng trực tiếp của lệnh; không nên coi nó là tổng số mọi tác động liên quan qua trigger hoặc cascade trên các bảng khác.

Với xóa mềm, có thể kết hợp version và trạng thái chưa xóa trong một UPDATE. Quy tắc diễn giải số hàng vẫn phải khớp điều kiện cụ thể của statement đó.

## 9. Số hàng khớp và số hàng thay đổi có thể khác nhau

Xét câu SQL:

```sql
UPDATE product
SET name = 'Book'
WHERE id = 10;
```

Nếu tên đã là `Book`, một môi trường có thể báo theo số hàng khớp điều kiện, môi trường khác có thể báo theo số hàng có giá trị thực sự thay đổi. Một số driver và tùy chọn kết nối, đặc biệt trong hệ MySQL, ảnh hưởng cách biểu diễn update count.

Vì thế, với một UPDATE không làm đổi giá trị, không nên khẳng định 0 luôn có nghĩa hàng không tồn tại hoặc version xung đột.

Mẫu optimistic locking tăng version giúp mỗi lần khớp thành công có một thay đổi rõ ràng. Tuy nhiên, vẫn cần kiểm chứng bằng driver, cấu hình kết nối và statement thực tế, nhất là khi dùng stored procedure, upsert hoặc nhiều kết quả cập nhật.

Các câu upsert có thể dùng quy ước update count khác insert/update đơn giản. Không lấy quy tắc 0/1 của một statement rồi áp dụng cho mọi câu SQL cùng mang thẻ `<insert>` hoặc `<update>`.

## 10. Chọn kiểu trả về giữ được thông tin cần thiết

MyBatis hỗ trợ các cách khai báo kết quả ghi như số nguyên, số dài, boolean hoặc void theo hợp đồng Mapper. Với thao tác cần kiểm tra đúng một hàng, `int` thường thể hiện ý định rõ nhất:

```java
int updateTitle(...);
```

Nếu trả boolean, việc chuyển thành đúng/sai có thể làm mất khả năng phát hiện số hàng lớn hơn 1. Nếu trả void, service không còn trực tiếp kiểm tra update count của lời gọi đó.

Không thêm một SELECT trước UPDATE chỉ để thay cho số hàng trả về. SELECT có thể giúp đọc dữ liệu cho nghiệp vụ, nhưng điều kiện kiểm soát cạnh tranh vẫn cần được kiểm tra tại lệnh ghi.

## 11. Executor BATCH không cung cấp cùng kết quả tức thời

Với `ExecutorType.BATCH`, lời gọi ghi có thể mới thêm statement vào batch. Giá trị trả về ngay không phải số hàng đã được JDBC thực thi cho từng lệnh theo cách ví dụ service phía trên đang kỳ vọng.

```java
int affected = batchMapper.updateTitle(...);
// Không diễn giải giá trị tức thời này như update count cuối cùng.
```

Kết quả thực thi batch được xem khi flush, thông qua `BatchResult` và update counts mà driver cung cấp. Cần xử lý cả các giá trị đặc biệt của JDBC như `SUCCESS_NO_INFO`, vốn không khẳng định số hàng chính xác của từng lệnh.

Nếu yêu cầu là quyết định ngay sau từng UPDATE xem đúng một hàng có được ghi hay không, một Executor thực thi thông thường có thể phù hợp hơn. Nếu vẫn dùng batch, phải thiết kế cách gắn kết quả flush với từng tham số, kiểm tra các số đếm và rollback khi hợp đồng không được đáp ứng.

Flush batch cũng chưa phải commit giao dịch. Một số lệnh có thể đã được gửi trước khi lỗi batch xuất hiện; khả năng hoàn tác còn phụ thuộc giao dịch và tài nguyên đang sử dụng.

## 12. Không biến mọi lỗi thành kết quả 0

Những tình huống như vi phạm unique, mất kết nối, deadlock hoặc SQL sai có thể ném exception. Chúng không tương đương một câu UPDATE đã hoàn tất bình thường nhưng không khớp hàng nào.

Tránh cách làm:

```java
try {
    return mapper.updateTitle(...);
} catch (RuntimeException ex) {
    return 0;
}
```

Nó che mất khác biệt giữa xung đột nghiệp vụ, lỗi hạ tầng và lỗi lập trình. Cần giữ loại lỗi cùng nguyên nhân gốc để chính sách retry, rollback và phản hồi có đủ thông tin.

Ngược lại, kết quả 0 không tự đánh dấu rollback trong mọi luồng. Nếu trước đó đã ghi các bảng khác và đơn vị nghiệp vụ cần nguyên tử, service phải chủ động làm giao dịch thất bại theo chính sách phù hợp.

## 13. Retry cần đọc và đánh giá lại nghiệp vụ

Khi optimistic UPDATE trả 0, không chỉ tăng `expectedVersion` rồi lặp lại cùng dữ liệu một cách máy móc. Cách đó có thể biến phát hiện xung đột thành ghi đè thay đổi của người khác.

Tùy tình huống, ứng dụng có thể:

- Trả lỗi để người dùng tải lại và quyết định hợp nhất thay đổi.
- Đọc trạng thái mới rồi tính lại một thao tác có thể lặp an toàn.
- Thực hiện số lần retry giới hạn trong một giao dịch mới phù hợp.

Những phép toán có thể tính lại như tăng một bộ đếm và những thao tác thay toàn bộ nội dung tài liệu có hợp đồng rất khác nhau. Chọn chính sách theo ý nghĩa dữ liệu, không chỉ theo cùng một số 0.

## 14. Kiểm chứng bằng dữ liệu và giao dịch thật

Một phép thử optimistic locking có thể bắt đầu từ cùng ID và version, để hai tác vụ gửi hai cập nhật cạnh tranh. Mỗi tác vụ dùng phiên/giao dịch riêng và hoàn tất giao dịch đúng cách.

Trong kịch bản mức cô lập phù hợp mà cạnh tranh được thể hiện bằng update count, kỳ vọng một lần ghi thành công còn lần dùng version cũ không ghi được hàng. Cũng cần phân loại riêng các lỗi serialization hoặc khóa mà cơ sở dữ liệu có thể trả theo cấu hình.

Không bắt hai tác vụ cùng phải vượt qua UPDATE rồi mới cho phép commit: một tác vụ có thể đang chờ khóa của tác vụ kia.

| Phép thử | Điều cần xác nhận |
|---|---|
| ID và version đúng | Đúng một hàng được cập nhật, version tăng |
| Version cũ | Không ghi đè dữ liệu mới |
| ID hoặc tenant không khớp | Kết quả 0 được diễn giải theo hợp đồng |
| Giá trị mới giống giá trị cũ | Hành vi update count được hiểu đúng, nhất là với driver thực tế |
| Lỗi sau một lần ghi trước đó | Service làm rollback toàn bộ đơn vị nghiệp vụ khi cần |
| Nhiều worker cùng nhận việc | Chỉ worker có kết quả hợp lệ tiếp tục theo quyền nhận việc |
| Đường BATCH | Không dùng số đếm tức thời thay cho kết quả flush |

Mock Mapper trả 0 hữu ích để kiểm tra service có phản ứng đúng. Muốn xác nhận cơ chế cạnh tranh và update count của driver, cần đi qua SQL cùng cơ sở dữ liệu đại diện thật.

## 15. Quy tắc sử dụng

Đưa điều kiện còn hợp lệ vào `WHERE`, thiết kế khóa để giới hạn phạm vi tác động và giữ số hàng trả về trong hợp đồng Mapper. Service diễn giải 0, 1 hoặc nhiều hàng theo statement cụ thể và quyết định rollback hoặc phản hồi nghiệp vụ.

Khi kết hợp cách đó với phiên/giao dịch đúng phạm vi, MyBatis cung cấp một đường kiểm tra cạnh tranh rõ ràng: cơ sở dữ liệu thực hiện điều kiện và thay đổi trong cùng lệnh, còn ứng dụng chịu trách nhiệm hành động dựa trên kết quả thực tế.
