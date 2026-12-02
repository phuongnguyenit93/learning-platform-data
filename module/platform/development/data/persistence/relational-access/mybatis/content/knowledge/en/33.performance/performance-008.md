# Đánh giá SIMPLE, REUSE và BATCH bằng phép đo phù hợp

`ExecutorType` quyết định cách MyBatis tổ chức một phần công việc với JDBC statement. Nó không thay đổi nghiệp vụ của SQL, không tự làm một truy vấn thiếu chỉ mục nhanh hơn và không bảo đảm mọi driver có cùng hành vi tối ưu.

Trong chương **Hiệu năng** của module **MYBATIS**, bài học này so sánh `SIMPLE`, `REUSE` và `BATCH` theo đúng cơ chế, ranh giới giao dịch và thời điểm công việc thực sự diễn ra. Mục tiêu là chọn executor bằng phép đo phản ánh toàn bộ công việc, đặc biệt tránh kết luận sai từ các lời gọi batch chưa được flush.

## 1. Ba executor giải quyết những việc gì?

| Executor | Cơ chế chính | Tình huống cần đánh giá |
| --- | --- | --- |
| `SIMPLE` | Chuẩn bị statement cho từng thao tác cần thực thi | Mặc định rõ ràng, workload hỗn hợp |
| `REUSE` | Tái sử dụng statement theo SQL trong phạm vi executor | Nhiều lần thực thi cùng hình dạng SQL trong một session phù hợp |
| `BATCH` | Gom thao tác ghi vào JDBC batch và thực thi khi flush | Nhiều thao tác ghi có thể tổ chức theo nhóm |

Bảng mô tả đường thực thi khi cần JDBC. Cache có thể khiến một truy vấn không đi đến database; các lớp wrapper và cấu hình tích hợp cũng cần được xét khi đo.

Không đồng nhất ba cơ chế sau:

- MyBatis giữ lại một `Statement`/`PreparedStatement` để dùng lại.
- Driver hoặc connection pool có statement cache riêng.
- Server database giữ hoặc tái sử dụng kế hoạch thực thi.

Chúng có thể cùng tồn tại và ảnh hưởng kết quả, nhưng `ExecutorType.REUSE` không tự là một cache kế hoạch toàn hệ thống.

## 2. SIMPLE: mốc cơ sở phải đo đúng

Với `SIMPLE`, mỗi thao tác cần thực thi tạo/chuẩn bị statement theo đường xử lý MyBatis, bind tham số, chạy và đóng tài nguyên statement theo vòng đời tương ứng.

Ưu điểm thực tế là hành vi dễ dự đoán. Với một lời gọi mapper ghi thông thường, công việc thực thi diễn ra trong lời gọi đó thay vì được gom chờ như batch.

Tuy nhiên, “mỗi thao tác chuẩn bị statement” không có nghĩa là server luôn phân tích và lập kế hoạch từ đầu theo cùng một chi phí. Driver, server-side prepare hoặc cache tầng khác có thể giảm một số công việc.

`SIMPLE` là baseline tốt vì giúp biết overhead nào có thể được giảm bằng reuse/batch. Nếu phần lớn thời gian nằm ở lock, I/O hoặc SQL đọc quá nhiều dữ liệu, đổi executor có thể chỉ tạo khác biệt nhỏ.

## 3. REUSE: hình dạng SQL và phạm vi session rất quan trọng

`REUSE` giữ statement để dùng lại cho SQL tương ứng trong executor. Vì vậy, lợi ích phụ thuộc vào:

- Cùng SQL xuất hiện nhiều lần.
- Các lần thực thi nằm trong phạm vi executor/session còn tái sử dụng được.
- Statement chưa bị đóng hoặc bị dọn ở ranh giới flush/giao dịch liên quan.
- Driver/pool chưa tối ưu phần chi phí đó đến mức lợi ích còn lại rất nhỏ.

Ví dụ cùng một SQL nhưng tham số khác:

```sql
UPDATE inventory
SET available = ?
WHERE tenant_id = ? AND product_id = ?
```

Hình dạng SQL ổn định thuận lợi cho reuse. Ngược lại, một mapper SQL động có thể sinh:

```sql
UPDATE inventory SET available = ? WHERE product_id = ?
```

và:

```sql
UPDATE inventory SET available = ?, reserved = ? WHERE product_id = ?
```

Đây là hai SQL khác nhau, dù cùng mapper id. Một `IN` với số placeholder thay đổi cũng tạo các hình dạng khác nhau.

Không chỉ đo số method mapper được gọi. Cần biết phân bố SQL cuối cùng và số lần mỗi hình dạng được thực thi trong một phạm vi session.

### REUSE không sống qua mọi giao dịch tùy ý

Tài nguyên statement được dọn theo vòng đời executor và hoạt động flush/commit/rollback liên quan. Không giả định một statement được giữ mãi qua các session hoặc qua mọi lần commit.

Trong ứng dụng Spring, session có thể gắn với giao dịch. Nếu mỗi lời gọi mapper ngoài giao dịch tạo một session ngắn riêng, `REUSE` có rất ít cơ hội tái sử dụng giữa các lời gọi đó. Đo một vòng lặp trong một session dài rồi suy ra lợi ích tương tự cho workload mỗi request một lời gọi là không hợp lý.

## 4. BATCH: lời gọi mapper chưa phải hoàn tất thao tác ghi

Với `BATCH`, MyBatis bind tham số và đưa thao tác vào JDBC batch. Công việc gửi/thực thi batch được thực hiện ở thời điểm flush phù hợp.

```text
mapper.insert(a) -> đưa vào batch
mapper.insert(b) -> đưa vào batch
mapper.insert(c) -> đưa vào batch
flushStatements() -> thực thi batch
commit() -> hoàn tất giao dịch nếu thành công
```

Việc driver gửi dữ liệu và tối ưu batch cụ thể phụ thuộc implementation, cấu hình và loại câu lệnh. Không khẳng định mỗi batch luôn trở thành một SQL nhiều hàng hoặc đúng một lượt mạng.

### Giá trị trả về của update chưa phải số hàng thực tế

Một method mapper trả `int` trong executor batch có thể nhận giá trị đánh dấu nội bộ thay vì update count cuối cùng. Không cộng các giá trị trả về từ `insert()`/`update()` rồi báo số hàng đã ghi.

Kết quả thực thi batch được quan sát sau flush qua `BatchResult` và update counts của JDBC. Các giá trị đặc biệt như `Statement.SUCCESS_NO_INFO` nghĩa là thực thi thành công nhưng không có số hàng cụ thể; `Statement.EXECUTE_FAILED` thể hiện phần tử thất bại khi driver trả về theo cơ chế tương ứng.

Nếu driver ném `BatchUpdateException`, thông tin kết quả có thể chỉ phản ánh một phần batch. Không suy ra mọi lệnh sau đó đã chạy, hay những lệnh chạy trước đã commit.

### Generated key thường chỉ sẵn sàng sau giai đoạn thực thi phù hợp

Với generated key do JDBC trả về, việc gán key cho các đối tượng batch thường gắn với giai đoạn thực thi batch theo cấu hình key generator và khả năng driver. Không dùng id như thể nó chắc chắn đã có ngay sau mỗi `mapper.insert()`.

Nếu nghiệp vụ cần key để tạo bản ghi con ngay, phải thiết kế rõ thứ tự flush, cơ chế sinh id hoặc chiến lược ghi. Đừng đưa code vốn phụ thuộc key tức thời sang `BATCH` mà không kiểm thử lại.

## 5. Batch được nhóm theo SQL, statement và thứ tự

Trong cơ chế batch mặc định của MyBatis, các thao tác liên tiếp phù hợp về SQL và mapped statement có thể được gom cùng nhóm. Việc xen kẽ statement khác hoặc thay đổi SQL động có thể tạo thêm nhóm.

Ví dụ:

```text
A, A, A, A -> thuận lợi cho một nhóm liên tiếp
A, B, A, B -> có thể bị chia thành nhiều nhóm
```

Cùng mapper id chưa đủ nếu SQL cuối thay đổi. Cùng chuỗi SQL từ hai mapped statement khác nhau cũng không nên được giả định luôn gộp thành một nhóm.

Tổ chức thao tác theo nhóm có thể cải thiện batch, nhưng đổi thứ tự có thể ảnh hưởng ràng buộc khóa ngoại, khóa dữ liệu, trigger và nghiệp vụ. Chỉ sắp lại khi các thao tác thực sự cho phép.

Một query cần đi tới database trong executor batch có thể làm các thao tác ghi đang chờ được flush trước khi đọc. Không đặt SELECT vào giữa vòng lặp rồi vẫn giả định toàn bộ ghi được giữ lại đến cuối. Đồng thời, không khẳng định mọi lời gọi SELECT luôn tạo round trip hoặc luôn flush, vì cache và các lớp thực thi có thể tác động đường đi thực tế.

## 6. Flush, commit và kích thước giao dịch là ba quyết định khác nhau

- **Flush:** đưa batch đang chờ sang thực thi JDBC và lấy kết quả tương ứng.
- **Commit:** xác nhận giao dịch.
- **Chia giao dịch:** kết thúc giao dịch này rồi bắt đầu phạm vi độc lập khác.

Flush mỗi 500 bản ghi không có nghĩa là commit mỗi 500 bản ghi. Các bản ghi đã flush vẫn có thể thuộc một giao dịch lớn chưa commit, tiếp tục giữ lock và sử dụng log giao dịch theo cơ chế database.

Ngược lại, commit mỗi bản ghi làm thay đổi mạnh chi phí và tính nguyên tử. Không so sánh `SIMPLE` commit từng hàng với `BATCH` commit một lần cho cả tập rồi kết luận toàn bộ lợi ích do executor.

Kích thước flush cần cân bằng:

| Nhóm quá nhỏ | Nhóm quá lớn |
| --- | --- |
| Overhead execute batch thường xuyên | Giữ nhiều tham số/đối tượng trong bộ nhớ |
| Khó khai thác lợi ích gom lệnh | Payload và chi phí driver lớn |
| Có thể nhiều trao đổi hơn | Lỗi xuất hiện muộn, khó khoanh vùng hơn |
| | Nguy cơ chạm giới hạn hoặc timeout |

Không có một kích thước phù hợp mọi driver, câu SQL và độ rộng dữ liệu. Ngoài số hàng, cần xét kích thước byte và số bind parameter của mỗi thao tác.

## 7. Ví dụ batch trong MyBatis thuần

Ví dụ sau minh họa một giao dịch chứa nhiều lần flush. `InventoryUpdate` là đối tượng tham số; `InventoryMapper.updateAvailable` có SQL ổn định và không phụ thuộc kết quả ghi trước khi flush.

```java
import java.sql.Statement;
import java.util.List;
import org.apache.ibatis.executor.BatchResult;
import org.apache.ibatis.session.ExecutorType;
import org.apache.ibatis.session.SqlSession;

public void updateInventory(List<InventoryUpdate> updates, int flushSize) {
    if (flushSize <= 0) {
        throw new IllegalArgumentException("flushSize must be positive");
    }

    try (SqlSession session = sqlSessionFactory.openSession(
            ExecutorType.BATCH, false)) {
        try {
            InventoryMapper mapper = session.getMapper(InventoryMapper.class);
            int pending = 0;

            for (InventoryUpdate update : updates) {
                mapper.updateAvailable(update);
                pending++;
                if (pending == flushSize) {
                    verifyBatchResults(session.flushStatements());
                    pending = 0;
                }
            }

            if (pending > 0) {
                verifyBatchResults(session.flushStatements());
            }
            session.commit();
        } catch (RuntimeException failure) {
            session.rollback();
            throw failure;
        }
    }
}

private static void verifyBatchResults(List<BatchResult> results) {
    for (BatchResult result : results) {
        for (int count : result.getUpdateCounts()) {
            if (count == Statement.EXECUTE_FAILED) {
                throw new IllegalStateException(
                    "A batch element failed: "
                        + result.getMappedStatement().getId()
                );
            }
        }
    }
}
```

`sqlSessionFactory` là dependency của lớp. Mẫu dùng MyBatis thuần, không phải cách tự quản lý session bên trong một giao dịch MyBatis-Spring đã được quản lý sẵn.

Hàm kiểm tra chỉ minh họa phát hiện dấu hiệu thất bại được trả về. Nó không chứng minh mỗi UPDATE đã tác động đúng một hàng. Nếu nghiệp vụ yêu cầu chính xác số hàng, cần xử lý cả update count bằng 0, giá trị thành công không có số lượng và khả năng driver cung cấp thông tin cần thiết.

Driver cũng có thể ném lỗi ngay trong `flushStatements()` thay vì trả về một mảng chứa `EXECUTE_FAILED`. Khi lỗi, đọc chuỗi cause, `BatchUpdateException`, các next exception và thông tin nhóm batch.

Đóng session giúp giải phóng tài nguyên. Xử lý rollback trong ứng dụng thực tế cần bảo toàn lỗi gốc nếu chính thao tác rollback gặp lỗi; không dùng một lớp logging làm mất ngoại lệ thực thi ban đầu.

## 8. Chọn executor trong Spring cần đúng ranh giới

Với MyBatis-Spring, executor được lựa chọn qua cấu hình hoặc `SqlSessionTemplate`/factory phù hợp. Một template dành cho batch có thể có dạng:

```java
new SqlSessionTemplate(sqlSessionFactory, ExecutorType.BATCH)
```

Đây là biểu thức cấu hình minh họa, chưa tự gắn các mapper vào template đó. Mapper dùng factory/template nào phải được cấu hình nhất quán.

Không đổi executor tùy ý giữa chừng trong một session đã gắn với giao dịch. MyBatis-Spring có ràng buộc về executor type của session đang tham gia giao dịch; một thao tác dùng template khác trong cùng phạm vi có thể bị từ chối nếu không tương thích.

Nếu dùng giao dịch riêng cho batch, cần thiết kế rõ phạm vi, cách gọi qua Spring proxy và tính nguyên tử mong muốn. Chia một nghiệp vụ thành nhiều giao dịch chỉ để né ràng buộc executor có thể làm xuất hiện trạng thái commit một phần.

Đo workload Spring bằng đúng cấu hình production dự kiến, gồm transaction manager, datasource, session lifecycle và mapper binding. Một benchmark `openSession()` thuần có thể giúp hiểu cơ chế nhưng không thay thế đánh giá đường chạy tích hợp.

## 9. Thiết kế phép đo công bằng

Chọn một câu hỏi cụ thể, chẳng hạn: “Với 10.000 UPDATE cùng hình dạng SQL, một giao dịch, driver hiện tại và flush theo nhóm, executor nào đạt throughput tốt nhất trong ngân sách bộ nhớ?”

Các biến cần giữ tương đương:

| Yếu tố | Cần kiểm soát |
| --- | --- |
| SQL và dữ liệu | Cùng điều kiện, cột cập nhật, phân bố khóa và độ rộng giá trị |
| Tác động thực tế | Cùng số hàng khớp, constraint, trigger và generated key |
| Giao dịch | Cùng số giao dịch và ranh giới commit |
| Thứ tự thao tác | Cùng thứ tự khi so sánh executor, hoặc ghi rõ thay đổi |
| Driver/database | Cùng phiên bản và tùy chọn liên quan |
| Session | Phạm vi tương ứng với use case |
| Tải | Cùng mức đồng thời và tốc độ đưa việc vào |
| Cache/warm-up | Ghi rõ trạng thái và cách chuẩn bị |

Nếu thử thêm kích thước batch, coi đó là một chiều thí nghiệm riêng. Đừng đổi đồng thời executor, commit size, SQL và cấu hình driver rồi gán kết quả cho một yếu tố duy nhất.

Cần đo trên dữ liệu đại diện. UPDATE cùng một vài hàng trong vòng lặp có thể chỉ đo tranh chấp khóa/cache của một tình huống khác hẳn cập nhật hàng nghìn khóa phân tán.

## 10. Bắt đầu và kết thúc timer ở đâu?

### 10.1. Đo tổng công việc thành công

Với thao tác ghi, timer chính nên bao trùm các phần cần thiết của use case:

```text
mở phạm vi session/giao dịch cần thiết
  -> mọi lời gọi mapper
  -> mọi lần flush
  -> commit
  -> kết thúc/giải phóng theo ranh giới đã định nghĩa
```

Có thể đo thêm phần lấy connection hoặc tách khỏi timer theo câu hỏi, nhưng phải dùng cùng định nghĩa giữa các phương án.

Nếu timer dừng ngay sau vòng lặp `mapper.update()` trong `BATCH`, phần thực thi đáng kể có thể chưa xảy ra. Số đo đó chỉ phản ánh giai đoạn đưa công việc vào batch, không phải throughput ghi đã hoàn tất.

### 10.2. Đo các pha để hiểu nguyên nhân

Các timer phụ có thể gồm:

- Thời gian enqueue/bind qua mapper.
- Thời gian mỗi lần `flushStatements()`.
- Thời gian commit.
- Thời gian lấy connection và tổng thời gian giữ connection.

Những timer con nằm trong timer tổng, không cộng lại vào tổng một lần nữa. Nếu commit tự flush phần còn lại, cần ghi nhận điều đó khi diễn giải thời gian commit.

Đo bằng đồng hồ đơn điệu như `System.nanoTime()` trong JVM. Không lấy timestamp tuyệt đối từ hai máy chưa được đồng bộ rồi trừ để suy ra chi phí một pha nhỏ.

## 11. Những số liệu cần báo cáo

| Số liệu | Mục đích |
| --- | --- |
| Thời gian toàn use case | Độ trễ công việc hoàn tất theo ranh giới đã chọn |
| Throughput thành công | Số hàng/thao tác xác nhận thành công theo thời gian |
| Phân phối p50/p95 | Biến động và đuôi chậm dưới tải |
| Prepare/execute/batch count | Kiểm chứng cơ chế giảm overhead |
| Số nhóm và kích thước batch | Biết batch thực sự được gom ra sao |
| CPU, allocation, GC | Chi phí phía Java |
| Bộ nhớ giữ lại khi chờ flush | Rủi ro nhóm lớn |
| Database CPU/I/O/lock | Nút thắt phía server |
| Lỗi và timeout | Tránh throughput đẹp do bỏ qua việc thất bại |

Phải phân biệt số thao tác đã yêu cầu, đã thực thi và đã commit. Khi driver báo `SUCCESS_NO_INFO`, không tự tạo ra một tổng update count chính xác từ thông tin không có.

Đo cả số hàng dữ liệu cuối cùng hoặc điều kiện nghiệp vụ cần giữ. Một phương án nhanh vì UPDATE không khớp bản ghi không tương đương phương án thực sự sửa đủ hàng.

## 12. Đọc kết quả theo cơ chế, không theo tên executor

Một số kiểu kết quả có thể gặp:

### REUSE gần bằng SIMPLE

Các giả thuyết cần kiểm tra:

- Mỗi session chỉ có một vài thao tác.
- SQL động tạo nhiều hình dạng khác nhau.
- Driver/pool đã giảm phần lớn chi phí chuẩn bị.
- Database thực thi SQL mới là phần chiếm ưu thế.

Không kết luận `REUSE` bị hỏng chỉ vì không thấy cải thiện rõ.

### BATCH nhanh ở vòng lặp nhưng tổng thời gian không đổi

Có thể phép đo chỉ dồn công việc sang flush/commit. Kiểm tra timer tổng và số liệu server. Cũng có thể overhead mạng giảm nhưng lock/I/O vẫn chiếm ưu thế.

### Batch lớn hơn làm p95 và bộ nhớ xấu đi

Có thể nhóm giữ nhiều tham số, tạo đợt công việc lớn hoặc tăng áp lực driver/server. Throughput trung bình tăng chưa đủ nếu vượt ngân sách đuôi trễ và bộ nhớ của ứng dụng.

### Một tối ưu driver làm BATCH thay đổi mạnh

Một số driver có khả năng tối ưu hoặc viết lại batch theo điều kiện và cấu hình nhất định. Cần kiểm tra loại statement, generated key, tính tương đương và dữ liệu thực tế; không khẳng định một tùy chọn có hiệu lực cho mọi câu SQL.

Khi báo cáo, nêu cấu hình ảnh hưởng kết quả và workload mà kết luận áp dụng.

## 13. Các trường hợp cần phép đo riêng

- **SELECT lặp:** `REUSE` có thể ảnh hưởng prepare; `BATCH` không biến SELECT thành tập kết quả được đọc theo batch ghi.
- **Cursor:** thời gian tạo cursor chưa gồm toàn bộ tiêu thụ; executor không thay yêu cầu quản lý vòng đời tài nguyên.
- **SQL nhiều hàng:** một INSERT nhiều tuple và nhiều INSERT đưa vào JDBC batch là hai chiến lược khác nhau.
- **Generated key:** cách lấy và ánh xạ key có thể thay đổi overhead và khả năng gom nhóm.
- **Lỗi giữa batch:** thời điểm phát hiện và thông tin phần tử lỗi khác với thực thi từng lệnh.
- **Thao tác ghi rồi đọc:** query xen kẽ có thể làm batch flush và thay đổi khả năng gom.
- **Nhiều luồng:** mỗi tác vụ cần phạm vi session phù hợp; `SqlSession` thuần không phải đối tượng chia sẻ đồng thời tùy ý.

Không dùng kết quả của một loại công việc để quyết định mọi mapper trong ứng dụng nên dùng cùng executor.

## 14. Checklist lựa chọn

1. Xác định workload đọc/ghi, số thao tác và nhu cầu key/update count tức thời.
2. Giữ SQL, dữ liệu và ranh giới commit tương đương khi so sánh.
3. Với `REUSE`, kiểm tra SQL thực sự lặp trong cùng session.
4. Với `BATCH`, kiểm tra nhóm liên tiếp, flush, generated key và lỗi.
5. Đo cả mapper, flush và commit trong tổng thời gian cần đánh giá.
6. Xác nhận kết quả nghiệp vụ và số hàng thực sự thành công.
7. Quan sát bộ nhớ, pool và database khi tăng kích thước nhóm hoặc tải.
8. Chọn phương án đạt mục tiêu của use case, rồi kiểm thử bằng cấu hình tích hợp thực tế.

`SIMPLE`, `REUSE` và `BATCH` là các công cụ tổ chức thực thi với điểm mạnh khác nhau. Kết luận đáng tin cậy đến từ công việc đã hoàn tất, phạm vi giao dịch rõ ràng và số đo giải thích được cơ chế thay đổi, thay vì chỉ từ thời gian một vòng lặp mapper.