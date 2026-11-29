# Theo dõi batch thất bại và các tác vụ cần đối soát

Một tác vụ batch có thể gọi mapper thành công hàng nghìn lần rồi mới báo lỗi khi flush hoặc commit. Khi kết nối bị mất, ứng dụng còn có thể không biết giao dịch đã được database commit hay chưa. Nếu chỉ ghi “batch failed” rồi chạy lại toàn bộ, tác vụ có nguy cơ bỏ sót hoặc lặp tác dụng phụ.

Bài học thuộc chương **Vận hành** của module **MYBATIS**. Mục tiêu là theo dõi batch theo đúng nhóm thực thi và giao dịch, phân biệt thất bại đã xác nhận với kết quả chưa xác định, đồng thời thiết kế đối soát để quyết định xử lý lại bằng bằng chứng.

## 1. Ba mức tiến độ khác nhau

Với `ExecutorType.BATCH`, cần tách:

| Mức | Điều đã biết | Điều chưa được bảo đảm |
| --- | --- | --- |
| Đã gọi mapper | Tham số được xử lý/đưa vào batch theo đường thực thi | SQL đã chạy thành công |
| Đã flush | Driver đã được yêu cầu thực thi batch và có kết quả tương ứng | Giao dịch đã commit |
| Đã commit được xác nhận | Ứng dụng nhận kết quả commit thành công | Tác dụng phụ ngoài giao dịch đã hoàn tất |

Flush không phải commit. Một giao dịch có thể chứa nhiều lần flush; nếu sau đó rollback thành công, những thay đổi thuộc giao dịch đó vẫn bị hủy theo cơ chế database.

Ngược lại, một tác vụ có thể chia nhiều chunk thành nhiều giao dịch. Nếu chunk đầu đã commit rồi chunk sau lỗi, rollback của chunk sau không hủy chunk đầu.

Mọi báo cáo tiến độ phải nói rõ đang đếm ở mức nào. “Đã xử lý 10.000 bản ghi” quá mơ hồ nếu đó chỉ là số lần gọi `mapper.update()`.

## 2. Không suy ra kết quả cuối từ một ngoại lệ

Một lỗi có thể xảy ra ở các điểm:

```text
đọc đầu vào
  -> bind/enqueue
  -> flush batch
  -> commit
  -> ghi nhận thành công ở hệ điều phối
  -> gửi thông báo hoặc cập nhật hệ thống ngoài
```

Ví dụ:

- Lỗi binding trước flush có thể khiến một phần công việc chưa được gửi.
- Lỗi JDBC trong flush có thể cho biết một số phần tử đã thực thi, nhưng chưa commit.
- Mất kết nối trong lúc commit có thể khiến client chưa biết kết quả thật.
- Commit thành công nhưng ghi trạng thái tác vụ thất bại có thể làm scheduler chạy lại công việc đã có tác dụng.

Thông điệp vận hành phải phân biệt **lỗi thực thi**, **kết quả giao dịch** và **trạng thái điều phối tác vụ**. Ba thông tin này không luôn giống nhau.

## 3. Đơn vị theo dõi: job, chunk, attempt và item

Một mô hình định danh hữu ích:

| Định danh | Ý nghĩa |
| --- | --- |
| Job/batch id | Công việc logic cần thực hiện |
| Chunk id/index | Phần công việc có ranh giới ổn định |
| Attempt id | Một lần thử cụ thể của chunk |
| Item/source id | Phần tử nghiệp vụ hoặc sự kiện nguồn |
| Statement id | Mapped statement thực thi một loại thao tác |

Không dùng attempt id thay cho khóa idempotency. Mỗi retry có attempt mới nhưng vẫn phải đại diện cùng công việc logic để có thể phát hiện đã áp dụng trước đó.

Cần giữ cách chia chunk ổn định khi dùng khóa `(jobId, chunkIndex)` để chống lặp. Nếu retry chia lại cùng dữ liệu thành chunk khác, khóa chunk cũ có thể không còn bảo vệ tác dụng phụ. Với nguồn có thể chia lại, idempotency theo từng source item hoặc khóa nghiệp vụ có thể phù hợp hơn.

Thông tin nên lưu cho chunk gồm phạm vi nguồn, số phần tử, phiên bản payload hoặc hash đã chuẩn hóa, thời điểm bắt đầu, lần thử và trạng thái. Hash giúp phát hiện cùng một khóa logic bị dùng cho nội dung khác; nó không thay thế việc lưu đủ dữ liệu nguồn để tái dựng công việc khi cần.

## 4. Trạng thái phải phản ánh mức chắc chắn

Một bộ trạng thái minh họa:

```text
PENDING
  -> RUNNING
     -> COMMITTED
     -> ROLLED_BACK
     -> UNKNOWN
```

Ý nghĩa:

- `PENDING`: công việc chưa được thực hiện theo hệ điều phối.
- `RUNNING`: một attempt đang sở hữu hoặc xử lý.
- `COMMITTED`: có bằng chứng phù hợp rằng thay đổi đã commit.
- `ROLLED_BACK`: biết giao dịch không còn áp dụng thay đổi của attempt đó.
- `UNKNOWN`: chưa xác định được kết quả, cần đối soát.

Một worker chết để lại `RUNNING` không tự có nghĩa là rollback. Nó có thể chết sau khi commit nhưng trước khi cập nhật trạng thái điều phối.

Lease hết hạn giúp phát hiện owner không còn hoạt động theo cơ chế điều phối, nhưng không tự chứng minh giao dịch database cũ đã kết thúc hoặc tác dụng phụ chưa xảy ra. Quyết định lấy lại công việc phải đi cùng idempotency và đối soát.

Trạng thái tên gì tùy hệ thống; điều quan trọng là không gộp `UNKNOWN` vào “thất bại có thể retry ngay”.

## 5. Đọc thông tin batch thất bại của MyBatis và JDBC

Các đối tượng thường liên quan:

- `org.apache.ibatis.executor.BatchExecutorException`.
- `java.sql.BatchUpdateException`.
- `org.apache.ibatis.executor.BatchResult`.
- Các `SQLException` trong cause và `getNextException()`.

`BatchExecutorException` có thể cung cấp thông tin nhóm statement thất bại, SQL liên quan và các nhóm đã thực thi thành công trước đó. “Thành công trước đó” trong ngữ cảnh này không đồng nghĩa các nhóm đã commit.

Với `BatchUpdateException`, xem:

```java
int[] counts = batchException.getUpdateCounts();
String sqlState = batchException.getSQLState();
int vendorCode = batchException.getErrorCode();
SQLException next = batchException.getNextException();
```

Các count có thể là:

| Giá trị | Ý nghĩa |
| --- | --- |
| Không âm | Số hàng theo thông tin driver trả về |
| `Statement.SUCCESS_NO_INFO` | Thành công nhưng không biết số hàng chính xác |
| `Statement.EXECUTE_FAILED` | Phần tử thất bại theo cách driver báo cáo |

Driver có thể dừng tại phần tử lỗi hoặc tiếp tục một số phần tử khác; độ dài mảng và thông tin trả về phụ thuộc driver/cơ chế thực thi. Không mặc định luôn có một count cho mọi item đầu vào.

Nếu cần số lượng lớn vượt miền `int` và đường JDBC tương ứng hỗ trợ, có API update count dạng lớn; nhưng phải kiểm tra cả MyBatis/driver và cách ứng dụng đang dùng, không trộn hai loại count mà không hiểu nguồn dữ liệu.

## 6. Chỉ số lỗi phải gắn đúng nhóm tham số

MyBatis có thể gom các thao tác liên tiếp thành các nhóm batch theo SQL và mapped statement phù hợp. Một chunk nghiệp vụ có thể tạo nhiều nhóm do:

- Xen kẽ mapper khác nhau.
- SQL động tạo hình dạng khác nhau.
- Query xen giữa làm phát sinh flush trên đường thực thi cần đọc database.
- Ứng dụng chủ động flush nhiều lần trong một chunk.

Vì vậy, chỉ số 7 trong update counts của một nhóm không nhất thiết là item 7 của toàn job, thậm chí chưa chắc là item 7 của chunk.

Cần duy trì quan hệ có kiểm soát giữa:

```text
chunk -> lần flush -> nhóm statement -> thứ tự tham số -> source item
```

Không cần log toàn bộ đối tượng tham số. Có thể giữ manifest/phạm vi đầu vào ổn định và ghi khóa tham chiếu đã được phép sử dụng. Khi điều tra, truy xuất dữ liệu theo cơ chế có phân quyền.

Nếu không đủ thông tin để quy chính xác item lỗi, báo giới hạn đó và đối soát theo chunk. Đừng tạo một danh sách “item chắc chắn thất bại” từ một giả định chỉ số chưa được xác nhận.

## 7. Sự kiện và metric nên thu thập

Một sự kiện lỗi minh họa:

```json
{
  "event": "batch.attempt.failed",
  "jobId": "job-example",
  "chunkIndex": 12,
  "attemptId": "attempt-example",
  "statementId": "com.example.inventory.InventoryMapper.applyDelta",
  "phase": "flush",
  "transactionOutcome": "unknown",
  "inputCount": 500,
  "sqlState": "example-state",
  "reconciliationRequired": true,
  "traceId": "trace-example"
}
```

Các giá trị chỉ minh họa. Không điền `transactionOutcome=rolled_back` chỉ vì đã gọi `rollback()`; cần xác nhận hành vi/kết quả phù hợp của phạm vi giao dịch. Khi mất kết nối, nên giữ trạng thái chưa xác định cho đến khi có bằng chứng.

Metric khởi điểm:

- Số chunk/attempt theo trạng thái và pha lỗi.
- Thời gian enqueue, flush, commit và tổng chunk.
- Kích thước nhóm batch, số nhóm và số item đầu vào.
- Số retry và số chunk cần đối soát.
- Tuổi của chunk UNKNOWN/RUNNING quá hạn.
- Số item lỗi dữ liệu bị cách ly và số xung đột idempotency.

Job id, attempt id và source id không nên trở thành nhãn metric vô hạn. Dùng chúng trong log/trace hoặc kho theo dõi công việc; metric dùng các nhóm ổn định như loại job, datasource, pha và nhóm lỗi.

Không cộng mọi giá trị `int` trả từ mapper batch để báo số hàng thành công. Đó có thể là giá trị đánh dấu của executor, chưa phải update count.

## 8. Biên nhận giao dịch giúp đối soát kết quả chưa xác định

Một mẫu hữu ích khi dữ liệu nghiệp vụ và biên nhận cùng nằm trong một database giao dịch là ghi receipt trong **cùng giao dịch** với thay đổi nghiệp vụ.

Bảng minh họa theo PostgreSQL:

```sql
CREATE TABLE batch_receipt (
    job_id       varchar(80) NOT NULL,
    chunk_index  bigint NOT NULL,
    payload_hash varchar(64) NOT NULL,
    item_count   integer NOT NULL,
    recorded_at  timestamptz NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (job_id, chunk_index)
);
```

`recorded_at` là thời điểm database ghi nhận theo semantics của biểu thức thời gian, không phải bằng chứng timestamp commit chính xác.

Luồng giao dịch:

```text
bắt đầu giao dịch
  -> đăng ký receipt có khóa logic duy nhất
  -> áp dụng mọi thay đổi của chunk
  -> flush và xác minh điều kiện cần thiết
  -> commit
```

Receipt chỉ có giá trị chứng minh khi ứng dụng bảo đảm nó và toàn bộ thay đổi cần xác nhận cùng commit hoặc cùng rollback. Không ghi receipt bằng một giao dịch riêng rồi dùng nó để kết luận dữ liệu nghiệp vụ đã commit.

Nếu mất phản hồi commit, hệ đối soát có thể đọc receipt từ nguồn có tính nhất quán phù hợp, thường là primary, rồi so payload hash và item count theo hợp đồng.

- Có receipt hợp lệ: có bằng chứng chunk đã commit theo thiết kế giao dịch đó.
- Có cùng khóa nhưng payload khác: xung đột dữ liệu, không coi là đã xử lý đúng.
- Chưa thấy receipt: chưa đủ để kết luận rollback nếu giao dịch cũ có thể vẫn đang chạy hoặc nguồn đọc đang trễ.

Chỉ sau khi xác định attempt cũ không còn có thể commit và việc đọc đủ tin cậy, sự vắng mặt mới có thể hỗ trợ kết luận chưa áp dụng theo mẫu này. Quy trình phải phản ánh kiến trúc failover/replication thực tế.

## 9. Idempotency bảo vệ khi xử lý lại

Một thao tác như:

```sql
UPDATE inventory
SET available = available + ?
WHERE tenant_id = ? AND product_id = ?;
```

không tự idempotent. Chạy lại cùng delta hai lần sẽ áp dụng hai lần nếu không có cơ chế bảo vệ.

Với receipt duy nhất cùng giao dịch, một lần thử lại có thể phát hiện chunk đã áp dụng. Nếu hai attempt cạnh tranh, ràng buộc duy nhất và luồng xử lý phải bảo đảm không có cả hai cùng commit tác dụng cho cùng công việc logic.

Điểm cần thiết kế rõ:

- Khóa logic ổn định qua retry.
- Payload tương ứng khóa không bị thay đổi âm thầm.
- Receipt và tác dụng nghiệp vụ cùng giao dịch.
- Khi gặp xung đột receipt, xác nhận nội dung và kết quả trước khi báo thành công.
- Không nuốt lỗi unique của một constraint khác rồi coi đó là duplicate job.

Không phải mọi use case cần receipt theo chunk. Một nguồn sự kiện có id duy nhất có thể cần bảng dedup theo từng event; một cập nhật trạng thái có version có thể dùng điều kiện optimistic locking. Chọn đơn vị idempotency theo tác dụng nghiệp vụ, không chỉ theo tiện ích của vòng lặp batch.

Nếu tác vụ còn gọi hệ thống ngoài, receipt database không chứng minh hệ ngoài đã hoàn tất. Cần cơ chế như outbox và consumer idempotent hoặc quy trình phối hợp phù hợp. Không gán nhãn “exactly once” cho toàn bộ luồng chỉ vì một bảng có unique key.

## 10. Quy trình đối soát một chunk UNKNOWN

1. Xác định job/chunk/attempt, payload và ranh giới giao dịch dự kiến.
2. Ngăn hai tác vụ đối soát/xử lý lại cùng sở hữu công việc bằng cơ chế điều phối phù hợp.
3. Xác minh attempt cũ còn hoạt động hoặc giao dịch cũ còn có thể hoàn tất không.
4. Đọc biên nhận và dữ liệu cần thiết từ nguồn có mức nhất quán phù hợp.
5. Đối chiếu khóa logic, payload, số lượng và điều kiện nghiệp vụ.
6. Phân loại: đã áp dụng, chưa áp dụng, xung đột hoặc vẫn chưa đủ bằng chứng.
7. Chỉ retry/repair khi quyết định dựa trên hợp đồng idempotency và bằng chứng.
8. Ghi lại quyết định, người/cơ chế thực hiện và liên kết bằng chứng.

Không chỉ COUNT số hàng rồi kết luận đúng. Một tác vụ cập nhật 500 hàng có thể vẫn có 500 hàng trước và sau; cần kiểm tra version, dấu vết áp dụng, giá trị kỳ vọng hoặc invariant phù hợp.

Đối soát cũng cần quan sát được: số công việc còn tồn, tuổi công việc, số lần không kết luận được và thời gian hoàn tất. Một bảng UNKNOWN không được theo dõi chỉ chuyển sự cố sang nơi ít nhìn thấy hơn.

## 11. Chọn retry theo nhóm lỗi

| Tình huống | Cách xem xét |
| --- | --- |
| Lỗi binding/mapping hoặc SQL sai | Sửa code/cấu hình; retry cùng đầu vào thường không giúp |
| Dữ liệu vi phạm constraint nghiệp vụ | Phân loại item, kiểm tra quy tắc và dữ liệu nguồn |
| Deadlock/serialization được xác định phù hợp | Có thể retry toàn phạm vi giao dịch với giới hạn/backoff |
| Timeout hoặc mất kết nối trong commit | Đối soát kết quả/idempotency trước khi áp dụng lại |
| Quá tải pool/database | Giảm tốc/giới hạn đồng thời; retry dồn dập có thể làm nặng hơn |
| Hệ ngoài thành công nhưng ghi trạng thái lỗi | Đối soát theo khóa idempotency của hệ ngoài và quy trình phối hợp |

Không retry riêng một câu trong giao dịch đã bị database đánh dấu lỗi rồi giả định giao dịch vẫn tiếp tục bình thường. Cần xử lý lại ở ranh giới phù hợp với database và transaction manager.

Số lần thử, backoff và deadline cần được giới hạn. Retry không giới hạn có thể chiếm tài nguyên và che một lỗi dữ liệu cố định.

## 12. Cách ly item lỗi mà giữ đúng hợp đồng

Khi một batch chứa item lỗi dữ liệu, có thể muốn tách nhỏ để tìm item gây lỗi. Việc đó chỉ an toàn nếu đã hiểu:

- Giao dịch vừa thất bại đã kết thúc với kết quả nào.
- Những chunk nào trước đó đã commit.
- Việc chia lại có còn giữ idempotency không.
- Item có phụ thuộc thứ tự hoặc toàn bộ tập cần nguyên tử không.
- Có được phép áp dụng item hợp lệ và bỏ qua item lỗi không.

Nếu hợp đồng yêu cầu “tất cả hoặc không có gì”, bỏ riêng item lỗi làm thay đổi nghiệp vụ. Nếu hợp đồng cho phép thành công một phần, cần báo rõ item được áp dụng, bị cách ly và cần xử lý tiếp.

Không log toàn bộ payload của item bị cách ly vào log vận hành. Lưu ở kho phù hợp với chính sách dữ liệu, kèm tham chiếu trong sự kiện lỗi.

## 13. Kiểm thử tình huống lỗi tại các ranh giới

Một bộ kiểm thử/diễn tập cần bao phủ:

| Điểm gây lỗi | Điều phải kiểm chứng |
| --- | --- |
| Trước flush | Tiến độ không bị báo là đã commit |
| Giữa batch | Cause, nhóm lỗi và quan hệ item được giữ đúng |
| Sau vài lần flush, trước commit | Rollback hủy toàn bộ giao dịch đó theo hợp đồng |
| Chunk sau lỗi khi chunk trước đã commit | Không báo toàn job rollback |
| Mất phản hồi commit | Trạng thái UNKNOWN và quy trình đối soát hoạt động |
| Commit xong, worker chết trước báo thành công | Retry không lặp tác dụng phụ |
| Hai attempt cùng chunk | Khóa idempotency và điều phối ngăn áp dụng hai lần |
| Payload đổi nhưng dùng lại khóa | Phát hiện xung đột, không báo thành công giả |
| Đọc từ replica trễ | Không kết luận chưa áp dụng chỉ vì chưa thấy receipt |

Kết quả kiểm thử cần kiểm tra dữ liệu/invariant, trạng thái job và sự kiện quan sát. Chỉ khẳng định “có exception” chưa chứng minh luồng phục hồi đúng.

Với Spring, giữ cấu hình transaction manager và ranh giới proxy giống đường chạy dự kiến. Một test luôn được rollback bởi giao dịch ngoài của framework có thể che khác biệt giữa nhiều chunk commit riêng.

## 14. Checklist vận hành

1. Định danh ổn định cho job, chunk, attempt và nguồn item.
2. Ghi rõ ranh giới flush và ranh giới commit.
3. Thu lỗi MyBatis/JDBC cùng phase, không chỉ thông báo ngoài cùng.
4. Không đồng nhất update count với kết quả commit.
5. Có trạng thái riêng cho kết quả chưa xác định.
6. Thiết kế receipt/idempotency theo tác dụng nghiệp vụ và giao dịch thực tế.
7. Theo dõi tuổi công việc cần đối soát và quyết định xử lý lại.
8. Kiểm thử crash, timeout, commit mất phản hồi và retry cạnh tranh.

Theo dõi batch tốt là biết công việc nào đã được áp dụng, công việc nào chắc chắn chưa áp dụng và công việc nào chưa đủ bằng chứng. Khi các trạng thái đó được giữ rõ, MyBatis batch có thể được vận hành và phục hồi mà không phải đánh cược bằng cách chạy lại toàn bộ dữ liệu.