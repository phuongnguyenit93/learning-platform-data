# Kiểm tra khả năng phục hồi, quản lý trạng thái và nơi ghi của công cụ

> **Phạm vi:** Công cụ xử lý dữ liệu trong module **DATA_PROCESSING**. Bài học tập trung vào cách kiểm chứng một pipeline vẫn tạo ra kết quả đúng khi gặp lỗi, cách giữ và khôi phục trạng thái, và cách chọn cũng như kiểm soát nơi ghi kết quả (*sink*). Những nguyên tắc này áp dụng cho pipeline chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp bằng Java Collections/Stream API, cũng như hệ thống batch, streaming và xử lý phân tán.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **khả năng phục hồi**, **trạng thái xử lý** và **tính đúng đắn của nơi ghi**; xác định ranh giới lỗi của từng thành phần.
2. Giải thích các mức bảo đảm *at-most-once*, *at-least-once*, *effectively-once* và điều kiện để có *exactly-once* trong phạm vi cụ thể.
3. Thiết kế khóa định danh, trạng thái, checkpoint và chiến lược replay cho pipeline có tổng hợp, join hoặc cửa sổ thời gian.
4. Chọn cách ghi an toàn ra file, cơ sở dữ liệu hoặc hệ thống thông điệp; xử lý retry, ghi trùng, ghi dở và lỗi một phần.
5. Xây dựng bài kiểm thử có chủ đích gây lỗi, đo khả năng phục hồi và xác minh kết quả sau khi chạy lại.

## 2. Bài toán xuyên suốt: tổng hợp doanh thu đơn hàng

Giả sử một nguồn cung cấp bản ghi `{eventId, orderId, customerId, amountCents, eventTime}`. Pipeline phải lọc bản ghi không hợp lệ, chuẩn hóa dữ liệu, nhóm theo khách hàng và ngày, rồi ghi tổng doanh thu vào cơ sở dữ liệu để báo cáo.

```mermaid
flowchart LR
    S[Source: file / queue] --> V[Validate + normalize]
    V --> D[Loại trùng theo eventId]
    D --> G[Group / window / aggregate]
    G --> K[(State / checkpoint)]
    G --> O[(Sink: DB / file / queue)]
    O --> C[Đánh dấu tiến độ nguồn]
    K -. khôi phục .-> G
```

Ở lần chạy bình thường, dữ liệu xuất hiện đúng một lần và kết quả có vẻ chính xác. Nhưng cần trả lời thêm:

- Nếu tiến trình dừng **sau khi đã ghi DB nhưng trước khi lưu offset**, bản ghi được đọc lại có làm tăng doanh thu hai lần không?
- Nếu công cụ ghi được nửa file rồi hết dung lượng, người đọc có nhìn thấy file lỗi không?
- Nếu process restart, tập `eventId` đã xử lý và tổng theo cửa sổ nằm ở đâu?
- Nếu sự kiện đến muộn hoặc sai thứ tự, tổng kết đã công bố có được cập nhật đúng không?
- Nếu sink chậm hơn nguồn, hàng đợi và bộ nhớ có tăng không giới hạn không?

Đây là các câu hỏi phải kiểm tra bằng thực nghiệm; một lần chạy thành công chỉ chứng minh *happy path*.

## 3. Ba lớp bảo đảm cần xét cùng nhau

| Lớp | Cần bảo vệ | Ví dụ lỗi | Cách xử lý / kiểm chứng |
| --- | --- | --- | --- |
| Nguồn và tiến độ đọc | Bản ghi được đọc lại khi cần; không bỏ sót | Process chết trước khi commit offset | Replay từ vị trí đã lưu, kiểm tra số bản ghi đầu vào |
| Trạng thái xử lý | Dữ liệu tổng hợp, cửa sổ, khóa join, tập chống trùng | Restart làm mất `HashMap` trong RAM | Snapshot/checkpoint bền vững hoặc tính lại từ nguồn |
| Nơi ghi (*sink*) | Không thiếu, trùng, sai thứ tự hoặc lộ kết quả chưa hoàn tất | Ghi DB thành công nhưng client nhận timeout | Ghi có khóa idempotency, transaction, atomic publish |

**Không thể suy ra độ tin cậy của toàn pipeline từ riêng một thư viện.** `Stream.map()`, `filter()`, `collect()` giúp biểu diễn phép biến đổi; `parallelStream()` và `CompletableFuture` hỗ trợ thực thi đồng thời nhưng không tự cung cấp checkpoint bền vững, replay, transaction liên hệ với source hay bảo đảm chống ghi trùng. Các framework streaming/phân tán có thể cung cấp cơ chế này, song vẫn phải cấu hình phù hợp với sink.

### 3.1. Hiểu đúng mức bảo đảm xử lý

| Mức bảo đảm | Điều thường xảy ra khi lỗi | Điều kiện hoặc giới hạn |
| --- | --- | --- |
| *At-most-once* | Có thể mất bản ghi, thường không lặp lại | Đánh dấu tiến độ trước khi xử lý, không replay |
| *At-least-once* | Không bỏ qua bản ghi đã được nguồn lưu bền vững trong giả định phục hồi, nhưng có thể xử lý lại | Chỉ đánh dấu tiến độ sau khi xử lý thành công; nguồn còn giữ dữ liệu |
| *Effectively-once* ở sink | Có thể thực thi lại nhưng tác dụng nghiệp vụ chỉ xuất hiện một lần | Khóa idempotency hoặc upsert/transaction đúng thiết kế |
| *Exactly-once* trong một ranh giới | Trạng thái và kết quả quan sát được tương đương với việc áp dụng mỗi sự kiện một lần | Cần cơ chế phối hợp nhất quán giữa state, nguồn và sink, chẳng hạn checkpoint + transactional sink hoặc một transaction chung |

Ví dụ, việc đọc Kafka theo *at-least-once* rồi dùng `eventId` để chống trùng trong PostgreSQL có thể tạo **hiệu ứng đúng một lần tại bảng đích**. Điều đó chưa chứng minh một email, lệnh gọi HTTP bên ngoài hay cả pipeline nhiều hệ thống cũng có *exactly-once*.

### 3.2. Thứ tự quan trọng của một lần ghi

Đối với nguồn cho phép replay và sink có idempotency:

1. Đọc bản ghi, kiểm tra tính hợp lệ và tính khóa định danh ổn định.
2. Ghi kết quả và dấu chống trùng trong **cùng một transaction** tại sink (nếu có thể).
3. Chỉ sau khi sink xác nhận commit, đánh dấu tiến độ đọc (offset/checkpoint) ở nguồn.
4. Nếu bước 3 thất bại, đọc lại bản ghi và cho sink nhận ra bản ghi đã áp dụng.

Nếu đánh dấu tiến độ **trước** khi sink commit, crash ở giữa có thể gây mất dữ liệu. Nếu sink nhận ghi lặp mà thao tác là `total = total + amount` không chống trùng, crash ở thời điểm ngược lại có thể đếm hai lần.

## 4. Thiết kế và quản lý trạng thái

*State* là mọi thông tin cần giữ qua nhiều bản ghi hoặc nhiều lần chạy. Ngoài kết quả cuối cùng, trạng thái thường bao gồm:

| Loại state | Ví dụ | Điều cần quyết định |
| --- | --- | --- |
| Tổng hợp theo khóa | Tổng doanh thu theo `customerId` và ngày | Khóa, kiểu dữ liệu, cập nhật đồng thời, tràn số |
| Join | Bản ghi đơn hàng chưa tìm thấy thông tin khách hàng | Thời hạn lưu, cách xử lý bên thiếu, dữ liệu đến muộn |
| Window | Tổng theo cửa sổ 5 phút | Event time hay processing time, watermark, late data |
| Chống trùng | `eventId` đã áp dụng | Thời hạn lưu đủ dài so với khả năng replay |
| Tiến độ | File position, partition offset, batch ID | Cách commit, tương thích khi chia lại partition |
| Phiên bản | Schema và version của snapshot | Nâng cấp, đọc snapshot cũ, rollback |

**State trong RAM** (`HashMap`, `HashSet`) hữu ích cho batch nhỏ hoặc xử lý có thể chạy lại toàn bộ. Nó mất khi process chết và không an toàn nếu nhiều worker cập nhật cùng khóa mà không đồng bộ. **State bền vững** có thể nằm trong DB, state store chuyên dụng, checkpoint trên storage bền vững, hoặc được xây dựng lại từ log đầu vào còn lưu.

Các nguyên tắc vận hành:

- Dùng khóa ổn định, có ý nghĩa nghiệp vụ. Với cửa sổ, khóa có thể là `(customerId, windowStart)`; đừng dùng thời điểm máy xử lý làm khóa nếu yêu cầu theo thời điểm sự kiện.
- Phân vùng dữ liệu theo khóa để các phép cập nhật state của cùng một khóa có thứ tự rõ ràng; phép cộng phân tán phải xét đồng thời và khả năng lặp lại.
- Checkpoint cần lưu **cả state tương ứng và vị trí nguồn** hoặc đảm bảo có thể tái tạo cùng kết quả từ vị trí nguồn. Lưu state mới nhưng offset cũ có thể khiến cập nhật bị áp dụng lại.
- Xác định thời gian lưu state và cơ chế dọn dẹp (TTL); xóa `eventId` chống trùng quá sớm có thể biến replay muộn thành bản ghi mới.
- Với streaming theo *event time*, mô tả rõ watermark, cửa sổ cho phép đến muộn (*allowed lateness*) và cách sửa kết quả đã phát hành. TTL, watermark và chính sách replay phải nhất quán.
- Giữ snapshot có version và metadata đầu vào; thử restore trên phiên bản mới trước khi triển khai. Snapshot bị hỏng phải được phát hiện (ví dụ checksum), không âm thầm khởi tạo state rỗng.

**Ví dụ:** Nếu doanh thu theo ngày được chốt lúc 00:05 nhưng đơn hàng có thể đến muộn 30 phút, pipeline phải có chính sách cập nhật lại cửa sổ, ghi bản sửa đổi hoặc chuyển sự kiện sang luồng đối soát. Tự bỏ qua sự kiện muộn có thể cho số liệu thiếu dù chương trình không hề phát sinh exception.

## 5. Nơi ghi quyết định khả năng phục hồi quan sát được

Một sink tốt cần có **khóa kết quả**, **quy tắc commit**, **cơ chế phát hiện trùng** và **cách đọc dữ liệu hoàn tất**. Chọn sink theo tính chất dữ liệu và yêu cầu truy vấn:

| Sink | Điểm mạnh | Điểm cần kiểm soát |
| --- | --- | --- |
| Bộ nhớ / collection | Rất nhanh, tiện kiểm thử và bước trung gian | Mất khi restart; cần xuất bền vững nếu là kết quả cuối |
| File cục bộ / CSV / JSON | Dễ trao đổi, phù hợp batch | Ghi dở, tên file trùng, atomic rename và độ bền filesystem |
| Object storage | Phù hợp batch lớn và dữ liệu theo phiên bản | Publish qua manifest/pointer; nhiều object không cùng một transaction |
| Cơ sở dữ liệu quan hệ | Transaction, khóa duy nhất, upsert | Contention, lock, timeout mơ hồ, schema/index, batch size |
| Message broker / log | Phát cho nhiều consumer, hỗ trợ replay | Offset/transaction, thứ tự theo partition, consumer vẫn cần idempotency |
| API / hệ thống ngoài | Tích hợp trực tiếp | Retry sau timeout có thể gọi lặp; cần idempotency key hoặc cơ chế đối soát |

**Đừng coi một lần gọi `write()` trả về thành công là dữ liệu đã an toàn trong mọi hoàn cảnh.** Cần phân biệt dữ liệu nằm ở buffer, file đã đóng, transaction đã commit, kết quả đã được publish và bản sao lưu đã tồn tại. Mỗi mức có các giả định độ bền khác nhau.

### 5.1. Ví dụ: sink PostgreSQL có idempotency trong một transaction

Giả sử yêu cầu là cộng `amountCents` theo khách hàng; `eventId` duy nhất cho từng sự kiện nghiệp vụ. Hai bảng nằm **trong cùng một PostgreSQL database**:

```sql
CREATE TABLE processed_events (
    event_id VARCHAR(128) PRIMARY KEY
);

CREATE TABLE customer_totals (
    customer_id VARCHAR(128) PRIMARY KEY,
    total_cents BIGINT NOT NULL DEFAULT 0
);
```

Hàm Java sử dụng JDBC; nguồn đầu vào đã được kiểm tra hợp lệ ở bước trước:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import javax.sql.DataSource;

record RevenueEvent(String eventId, String customerId, long amountCents) {}

final class RevenueWriter {
    static void applyOnce(DataSource ds, RevenueEvent event) throws SQLException {
    try (Connection connection = ds.getConnection()) {
        connection.setAutoCommit(false);
        try {
            int inserted;
            try (PreparedStatement mark = connection.prepareStatement("""
                    INSERT INTO processed_events(event_id)
                    VALUES (?) ON CONFLICT DO NOTHING
                    """)) {
                mark.setString(1, event.eventId());
                inserted = mark.executeUpdate();
            }

            if (inserted == 1) {
                try (PreparedStatement total = connection.prepareStatement("""
                        INSERT INTO customer_totals(customer_id, total_cents)
                        VALUES (?, ?)
                        ON CONFLICT (customer_id) DO UPDATE
                        SET total_cents = customer_totals.total_cents
                                          + EXCLUDED.total_cents
                        """)) {
                    total.setString(1, event.customerId());
                    total.setLong(2, event.amountCents());
                    total.executeUpdate();
                }
            }
            connection.commit();
        } catch (SQLException | RuntimeException failure) {
            try {
                connection.rollback();
            } catch (SQLException rollbackError) {
                failure.addSuppressed(rollbackError);
            }
            throw failure;
        }
    }
}
}
```

Tại sao ví dụ có thể phục hồi?

- `PRIMARY KEY` trên `processed_events.event_id` khiến một event chỉ được đánh dấu một lần; với event trùng, `inserted == 0`, tổng không cộng lại.
- Dấu chống trùng và thay đổi tổng **commit hoặc rollback cùng nhau**. Nếu process lỗi trước commit, lần chạy lại có thể thực hiện từ đầu; nếu đã commit nhưng chưa kịp lưu offset, chạy lại sẽ bỏ qua.
- Câu lệnh `ON CONFLICT ... DO UPDATE` thực hiện tăng giá trị ở DB, tránh cách đọc tổng vào Java rồi ghi đè dễ gây mất cập nhật khi chạy song song.

**Giới hạn cần nói rõ:** `ON CONFLICT` là cú pháp PostgreSQL, không phải SQL chung cho mọi DB; mã yêu cầu event ID đủ ổn định, không tái sử dụng cho một sự kiện khác và nên phát hiện trường hợp cùng ID nhưng payload mâu thuẫn. Nếu giao dịch mất kết nối lúc `commit()`, client có thể không biết commit đã xảy ra hay chưa: cần đọc lại/cho replay với cùng `eventId`, không suy đoán thất bại để cộng tay. Bản ghi đã xử lý cần được giữ đủ lâu theo chính sách replay hoặc được thay bằng cơ chế đối soát bền vững. Cách này đảm bảo tác dụng ở **hai bảng của một DB**, không tự bảo đảm atomicity cho API hoặc file ghi bên ngoài.

### 5.2. Ví dụ: xuất file batch qua file tạm rồi publish nguyên tử

Không ghi trực tiếp kết quả đang xây dựng vào đường dẫn mà hệ thống đọc. Với filesystem hỗ trợ atomic move trong cùng filesystem, có thể ghi một file tạm nằm cùng thư mục và chỉ công bố khi đã hoàn tất:

```java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;

final class BatchFileWriter {
static void publishBatch(Path destination, byte[] content) throws IOException {
    Path target = destination.toAbsolutePath();
    Path directory = target.getParent();
    Files.createDirectories(directory);
    Path temporary = Files.createTempFile(directory, "batch-", ".tmp");
    try {
        Files.write(temporary, content,
                StandardOpenOption.WRITE, StandardOpenOption.TRUNCATE_EXISTING);
        try (FileChannel channel = FileChannel.open(
                temporary, StandardOpenOption.WRITE)) {
            channel.force(true);
        }
        Files.move(temporary, target, StandardCopyOption.ATOMIC_MOVE);
    } finally {
        Files.deleteIfExists(temporary);
    }
}
}
```

Nên chọn **tên đích bất biến theo `batchId`** để một batch không ghi đè batch khác. Nếu đích đã tồn tại, phải kiểm tra có phải cùng nội dung/batch hay không; không mặc định overwrite. `ATOMIC_MOVE` có thể ném `AtomicMoveNotSupportedException`; khi tính nguyên tử là yêu cầu bắt buộc, **không** tự động hạ cấp sang move thường. `FileChannel.force(true)` tăng độ bền của nội dung file, nhưng atomic rename không đồng nghĩa đồng bộ mọi metadata thư mục xuống đĩa; yêu cầu độ bền trước mất điện cần kiểm tra đặc tính filesystem và cơ chế đồng bộ thư mục tương ứng. Với object storage, thường dùng tên object bất biến rồi công bố manifest hoặc pointer sau khi upload và kiểm tra đầy đủ.

## 6. Retry, backpressure và các loại lỗi cần phân biệt

Không phải exception nào cũng nên retry. Chính sách đề xuất:

| Tình huống | Hành động phù hợp |
| --- | --- |
| Timeout mạng, sink tạm quá tải | Retry có giới hạn, exponential backoff và jitter; giữ cùng idempotency key |
| Dữ liệu sai schema, thiếu trường bắt buộc | Đưa vào vùng cách ly/DLQ với lý do, theo chính sách dữ liệu; không retry vô hạn |
| Trùng event hợp lệ | Bỏ qua tác dụng lặp, ghi metric chống trùng |
| Thiếu dung lượng lưu trữ | Dừng/giảm nhận dữ liệu, cảnh báo và bảo vệ state; chỉ tiếp tục khi có đủ tài nguyên |
| State/checkpoint lỗi hoặc không tương thích | Không khởi tạo rỗng rồi coi là thành công; restore bản hợp lệ hoặc replay được kiểm chứng |
| Sink chậm hơn nguồn lâu dài | Backpressure, hàng đợi hữu hạn, giới hạn concurrency và batch size; xử lý độ trễ tăng |

Khi xử lý song song bằng `ExecutorService`, `CompletableFuture` hoặc nhiều partition, giới hạn **số tác vụ đang chờ**, độ lớn batch, thời gian timeout và kích thước state. Unbounded queue dễ làm tiến trình hết RAM trước khi cơ chế retry giúp được gì. Nếu phải dừng giữa chừng, cần giữ điểm khôi phục nhất quán và bảo đảm những công việc đang chạy không tiếp tục ghi sai sau khi batch đã bị đánh dấu thất bại.

## 7. Kiểm thử phục hồi bằng cách gây lỗi có kiểm soát

Thiết lập một bộ input nhỏ nhưng có thể tính kết quả bằng tay:

| `eventId` | `customerId` | `amountCents` | Ghi chú |
| --- | --- | ---: | --- |
| `e-01` | `A` | 1.000 | Hợp lệ |
| `e-02` | `A` | 2.000 | Hợp lệ |
| `e-01` | `A` | 1.000 | Bản phát lại của `e-01` |
| `e-03` | `B` | 500 | Hợp lệ |

Kết quả kỳ vọng sau xử lý và mọi lần khôi phục: `A = 3.000`, `B = 500` (đơn vị cents), **ba eventId duy nhất**. Cần phân biệt việc đã đọc 4 dòng với việc áp dụng 3 sự kiện: một bản phát lại hợp lệ không được cộng thêm.

### 7.1. Ma trận thử nghiệm tối thiểu

| Phép thử | Điểm tiêm lỗi | Bằng chứng PASS |
| --- | --- | --- |
| Chạy chuẩn | Không lỗi | Số bản ghi hợp lệ, tổng, số output đúng với oracle |
| Crash trước commit sink | Sau khi tính state hoặc ngay trước `commit()` | Restart/replay không mất sự kiện; dữ liệu chưa commit không xuất hiện |
| Crash sau commit sink | Sau `commit()`, trước commit offset | Replay không tăng tổng lần hai; tiến độ cuối cùng hội tụ |
| Mất phản hồi khi ghi | Sink commit xong nhưng client timeout | Retry cùng key cho một hiệu ứng nghiệp vụ |
| Restart từ checkpoint | Sau vài batch/window | Restore state và offset nhất quán; kết quả bằng chạy sạch từ đầu |
| Sự kiện trùng / đảo thứ tự | Phát lại và đổi thứ tự input | Tổng đúng theo hợp đồng; xử lý late data đúng chính sách |
| Dữ liệu hỏng / poison event | Sai schema hoặc giá trị bất hợp lệ | Cô lập, quan sát và quyết định xử lý; các event lành vẫn đi tiếp theo chính sách |
| Sink chậm / nghẽn | Giảm tốc sink, tăng tốc nguồn | Bộ nhớ, hàng đợi, thời gian chờ nằm trong ngưỡng; backpressure phát huy tác dụng |
| Hết dung lượng / đứt kết nối | Trong lúc ghi file, state hoặc DB | Không công bố output dở; lỗi được báo và có đường khôi phục |
| Restore khác phiên bản | Snapshot từ phiên bản ứng dụng trước | Tương thích hoặc báo lỗi rõ ràng và có quy trình migration |

### 7.2. Quy trình kiểm thử có thể lặp lại

1. **Chốt hợp đồng:** xác định event ID, dữ liệu hợp lệ, timezone/event time, chính sách duplicate và late event, dữ liệu nào được coi là đã commit.
2. **Tạo oracle độc lập:** với dữ liệu nhỏ, tính tổng kỳ vọng không dựa vào chính đoạn code production đang kiểm thử.
3. **Chạy một lần sạch:** lưu checksum output, đếm input/valid/invalid/duplicate, state và offset cuối.
4. **Chèn điểm lỗi rõ ràng:** ngay trước hoặc sau `commit`, sau checkpoint, lúc publish file và lúc nhận timeout; có thể dùng fake sink, proxy cắt kết nối hoặc tắt tiến trình trong môi trường kiểm thử.
5. **Restart/replay đúng quy trình vận hành:** không xóa DB, state hay checkpoint trước khi phục hồi; việc chạy lại từ đầu trên dữ liệu trống chỉ kiểm tra khả năng tính lại, chưa kiểm tra recovery.
6. **So sánh bằng bất biến:** tổng tiền, số ID duy nhất, số output, không có bản ghi ghi dở, trạng thái/offset và kết quả theo từng khóa phải khớp oracle. Với sink không bảo đảm thứ tự, so sánh theo khóa hoặc tập kết quả thay vì thứ tự dòng.
7. **Lặp trên các thời điểm lỗi:** đặc biệt tại ranh giới *commit sink* và *commit tiến độ nguồn*; ghi log đủ để truy vết batch ID, event ID và checkpoint ID.

Các kiểm thử quan trọng nên chạy như bài **integration test** cùng DB/broker hoặc storage thực tế của môi trường thử nghiệm. Mock thuần túy không chứng minh được transaction isolation, hành vi timeout, atomic rename hay điều kiện tranh chấp khi nhiều worker hoạt động.

### 7.3. Đo khả năng phục hồi

Theo dõi tối thiểu: số event đã đọc / hợp lệ / lỗi / chống trùng, số lần retry, kích thước backlog, độ trễ đầu-cuối, thời gian checkpoint, thời gian restore, số bản ghi cần replay, số lỗi sink và chênh lệch số liệu so với nguồn. Các khái niệm hữu ích:

- **RTO** (*Recovery Time Objective*): khoảng gián đoạn tối đa chấp nhận được trước khi dịch vụ xử lý hoạt động trở lại.
- **RPO** (*Recovery Point Objective*): mức mất mát dữ liệu tối đa chấp nhận được, thường diễn đạt theo thời gian; phải gắn với độ bền và khả năng replay thực tế của nguồn/state.
- **Độ trễ và backlog sau khôi phục:** process sống lại nhưng backlog không giảm thì chưa khôi phục được khả năng đáp ứng nghiệp vụ.

Một hệ thống có RPO kỳ vọng bằng 0 chỉ thực tế khi nguồn còn giữ dữ liệu và các ranh giới commit cho phép replay mà không mất tác dụng hoặc áp dụng trùng. RTO/RPO cần được **đo trong diễn tập** và gắn với giới hạn vận hành, thay vì chỉ ghi trên tài liệu.

## 8. Lỗi thiết kế thường gặp và hướng sửa

| Biểu hiện | Nguyên nhân có thể | Hướng sửa |
| --- | --- | --- |
| Tổng tăng sau mỗi lần restart | Replay cộng dồn không có idempotency | Dùng event ID bền vững và transaction chống trùng |
| File kết quả thi thoảng bị cắt cụt | Ghi trực tiếp vào tên file đang được đọc | Ghi tạm, hoàn tất, rồi publish nguyên tử hoặc qua manifest |
| Không crash nhưng số liệu thiếu | Bỏ qua late event, lỗi parse bị nuốt, TTL quá ngắn | Metric/cách ly dữ liệu, chính sách event time và đối soát |
| State sau restore khác chạy sạch | Checkpoint không khớp offset hoặc serialization đổi | Snapshot/offset nhất quán, version state, kiểm thử migration |
| CPU/RAM tăng vô hạn khi sink chậm | Retry không giới hạn, buffer không có chặn | Backpressure, queue hữu hạn, giới hạn retry/concurrency |
| Báo thành công dù một vài partition lỗi | Không thu thập lỗi từ task/future | Tổng hợp kết quả từng tác vụ, đánh dấu batch fail nếu chưa hoàn tất |
| Xử lý trùng sau khi dọn state | TTL ngắn hơn khoảng replay | Thiết kế retention theo hợp đồng replay và kiểm thử replay muộn |

## 9. Checklist trước khi dùng công cụ xử lý trong production

- [ ] Xác định kết quả mong đợi và khóa định danh đầu vào/đầu ra; có dữ liệu đối soát độc lập.
- [ ] Chỉ rõ phạm vi *at-least-once*, idempotency hay *exactly-once*, và tại ranh giới nào.
- [ ] Định nghĩa state, thời gian giữ, partition key, checkpoint và cách restore; thử nâng cấp version.
- [ ] Với phép join/window, chốt event time, watermark, allowed lateness và cách cập nhật output.
- [ ] Sink có cơ chế chống trùng hoặc publish nguyên tử; ghi dở không thể bị hiểu là kết quả hoàn chỉnh.
- [ ] Chọn thứ tự commit sink và nguồn hợp lý; có kịch bản xử lý timeout không rõ commit thành công hay chưa.
- [ ] Retry có giới hạn, phân biệt lỗi tạm thời với dữ liệu hỏng; có DLQ/vùng cách ly và giám sát.
- [ ] Queue, concurrency, memory và tốc độ nguồn được điều tiết khi sink chậm.
- [ ] Đã thử crash trước/sau commit, replay, ghi trùng, sự kiện đến muộn, hết dung lượng và restore checkpoint.
- [ ] Có dashboard/alert cho backlog, lỗi sink, retry, restore time và sai lệch dữ liệu; diễn tập RTO/RPO.

## 10. Tự kiểm tra

1. **Vì sao retry sau timeout DB có thể nguy hiểm?** Vì timeout không cho biết transaction đã commit hay chưa; thao tác tăng tổng không chống trùng có thể được áp dụng hai lần.
2. **Nếu dùng `parallelStream().collect(groupingBy(...))` để tính tổng, đã có phục hồi chưa?** Chưa; cần quyết định cách lưu input/progress, state, sink và cách chạy lại khi lỗi.
3. **Khi nào có thể xóa dấu `eventId` đã xử lý?** Chỉ khi chính sách giữ dữ liệu, khả năng replay và yêu cầu nghiệp vụ cho phép, hoặc có cơ chế bền vững khác để chống trùng.
4. **File được đóng rồi có chắc là publish an toàn không?** Chưa; cần tránh độc giả nhìn thấy file dở, kiểm tra atomic publish và mức bảo đảm durability của filesystem/object store.
5. **Một bài kiểm thử recovery đạt yêu cầu phải so sánh gì?** Kết quả sau crash + restore + replay với oracle/chạy sạch, gồm output, state, tiến độ nguồn, duplicate và các bất biến nghiệp vụ.

**Kết luận thực hành:** Khi đánh giá công cụ xử lý dữ liệu, hãy kiểm tra một bản ghi đi qua **nguồn → state → sink → tiến độ commit** như thế nào trong cả lần chạy bình thường lẫn lúc gặp lỗi. Tính đúng đắn sau replay và tính quan sát được của output mới là tiêu chí quyết định khả năng phục hồi.
