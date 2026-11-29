# Đánh dấu vị trí đọc và khả năng tiếp tục

## 1. Vấn đề: đọc dữ liệu xong nhưng chưa chắc đã xử lý xong

Trong module **DATA_PROCESSING**, dữ liệu sau khi được đọc sẽ trải qua chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp bằng Java Collections, Stream API hoặc hệ thống xử lý batch, streaming, phân tán. Khi ứng dụng lỗi giữa chừng, điều quan trọng không chỉ là **đọc tiếp từ đâu** mà còn là **những dữ liệu nào đã được xử lý và công bố an toàn**.

Ví dụ, một job đọc 10.000 đơn hàng để tổng hợp doanh thu theo khu vực. Job đã đọc tới dòng 6.000 rồi tiến trình bị dừng. Có ít nhất ba khả năng:

- Job **đã đọc** 6.000 dòng nhưng mới xử lý 5.500 dòng.
- Job đã xử lý 6.000 dòng nhưng **chỉ ghi thành công** kết quả đến dòng 5.800.
- Job đã ghi được tất cả kết quả đến dòng 6.000 nhưng chưa kịp **lưu dấu vị trí đọc**.

Nếu chỉ lưu “đã đọc đến dòng 6.000”, khi khởi động lại có thể bỏ sót dữ liệu chưa được ghi. Nếu cứ đọc lại từ đầu mà đầu ra sử dụng thao tác cộng dồn hoặc append không kiểm soát, có thể tính trùng. Vì vậy, **điểm tiếp tục an toàn** phải gắn với trạng thái xử lý và cam kết đầu ra, không chỉ với vị trí của con trỏ đọc trong bộ nhớ.

Trong chương **Đọc dữ liệu**, bài học này tập trung vào ba câu hỏi: cách biểu diễn vị trí đọc; khi nào được xác nhận vị trí mới; và cách tiếp tục sau lỗi mà không làm sai kết quả nghiệp vụ.

## 2. Phân biệt vị trí đọc, xử lý và xác nhận

| Khái niệm | Ý nghĩa | Có đủ để tiếp tục an toàn? |
| --- | --- | --- |
| **Read position** | Vị trí mà bộ đọc đã lấy dữ liệu ra khỏi nguồn | Chưa: dữ liệu có thể còn nằm trong bộ đệm |
| **Processed position** | Vị trí đã hoàn thành các phép chuẩn hóa, lọc, biến đổi và tính toán | Chưa: đầu ra có thể chưa ghi thành công |
| **Committed / acknowledged position** | Vị trí được nguồn hoặc kho checkpoint ghi nhận là đã hoàn thành theo hợp đồng | Có điều kiện: phải gắn với việc ghi đầu ra an toàn |
| **Checkpoint** | Bản lưu bền vững gồm vị trí đọc đã xác nhận và trạng thái xử lý cần thiết | Dùng để khôi phục khi nhất quán với nguồn và đích |
| **Watermark** | Ước lượng tiến độ theo **thời gian sự kiện** trong xử lý streaming | Không thay thế offset hay checkpoint |

Ví dụ nguồn là danh sách bất biến có chỉ số từ 0. Dấu lưu `nextIndex = 100` có nghĩa **các phần tử có chỉ số nhỏ hơn 100 đã được cam kết**, lần tiếp theo sẽ đọc phần tử có chỉ số 100. Job đọc batch `[100, 103)` gồm các dòng 100, 101, 102, xử lý và ghi đầu ra thành công thì mới nâng `nextIndex` lên **103**.

Cần xác định ngay trong hợp đồng một dấu vị trí nghĩa là **bản ghi cuối đã hoàn thành** hay **bản ghi kế tiếp cần đọc**. Bài này sử dụng quy ước **vị trí kế tiếp**; cách này tránh nhiều lỗi lệch một đơn vị khi xử lý offset.

~~~mermaid
flowchart LR
    A["Nguồn: bắt đầu từ vị trí đã cam kết"] --> B["Đọc batch / sự kiện"]
    B --> C["Chuẩn hóa, lọc, join, tổng hợp"]
    C --> D["Ghi kết quả an toàn"]
    D --> E["Cam kết vị trí tiếp theo + trạng thái"]
    E --> F["Đọc batch tiếp theo"]
    B --> G["Lỗi trước commit"]
    C --> G
    D --> G
    G --> A
~~~

Sơ đồ thể hiện ý tưởng phục hồi: khi lỗi **trước khi commit**, việc đọc lại có thể xảy ra. Muốn an toàn, cần cơ chế ghi kết quả có tính lũy đẳng (*idempotent*) hoặc một giao dịch cam kết dữ liệu và checkpoint nhất quán.

## 3. Vị trí đọc mang hình dạng khác nhau theo từng nguồn

Không có một kiểu số nguyên duy nhất phù hợp với mọi nguồn. Cursor phải mang đủ thông tin để nhận diện **đúng nguồn, phiên bản nguồn và vị trí tiến độ**.

| Kiểu nguồn | Dấu vị trí thường dùng | Điều kiện để có thể tiếp tục |
| --- | --- | --- |
| **Tệp bất biến** | Định danh tệp/phiên bản và **byte offset** hoặc số dòng | Tệp không bị thay nội dung; giữ ranh giới bản ghi và encoding |
| **Nhiều tệp theo manifest** | Manifest/version, tệp hiện tại và offset từng tệp | Danh sách và thứ tự tệp ổn định; không đổi tệp giữa chừng |
| **Cơ sở dữ liệu theo khóa** | Cặp khóa tăng dần như `(created_at, id)` | Thứ tự xác định, snapshot phù hợp, không bỏ sót bản ghi bị sửa |
| **Phân trang API** | Page token/cursor hoặc khóa tiếp nối | Token còn hạn; cùng bộ lọc, quyền và snapshot/trạng thái server |
| **Kafka hoặc log phân vùng** | Topic, partition, offset **của bản ghi kế tiếp** | Offset còn truy xuất được và mỗi partition có tiến độ riêng |
| **CDC** (change data capture) | Log sequence/LSN, vị trí transaction hoặc resume token | Thứ tự log được giữ, schema/transaction được phục hồi nhất quán |

### 3.1. Tệp và byte offset

Nếu lưu byte offset trong tệp UTF-8, dấu đó phải trỏ vào **ranh giới bản ghi**, không được cắt vào giữa một ký tự nhiều byte hoặc một bản ghi CSV có dòng xuống hàng trong trường trích dẫn. Dùng `lineNumber` có thể dễ hiểu, nhưng khôi phục ở dòng thứ một triệu có thể phải quét lại từ đầu; nó cũng không ổn định khi tệp bị thay, xóa hoặc chèn dòng.

Định danh bằng **đường dẫn** thôi chưa đủ nếu ứng dụng khác có thể ghi đè tệp ở cùng đường dẫn. Có thể dùng version/ETag, checksum hoặc định danh đối tượng bất biến để phát hiện nguồn thay đổi. Một bộ đọc phải từ chối tiếp tục khi checkpoint thuộc phiên bản tệp cũ mà dữ liệu hiện tại đã khác.

### 3.2. Phân trang và keyset trong cơ sở dữ liệu

`OFFSET 50000 LIMIT 100` biểu diễn vị trí theo thứ tự trả về và có thể bị lệch khi dữ liệu được thêm hoặc xóa. Với bộ dữ liệu lớn, thường nên dùng khóa tiếp nối xác định:

~~~sql
SELECT id, created_at, amount_cents
FROM orders
WHERE (created_at, id) > (:last_created_at, :last_id)
ORDER BY created_at, id
LIMIT 100;
~~~

Ví dụ này giả định cơ sở dữ liệu hỗ trợ so sánh tuple và bộ khóa có thứ tự đủ ổn định. Nếu `created_at` có thể thay đổi, hoặc có bản ghi được chèn muộn với khóa nhỏ hơn dấu đã lưu, keyset **vẫn có thể bỏ sót dữ liệu**. Cần bổ sung snapshot nhất quán, mốc chặn phía trên hoặc sử dụng CDC theo yêu cầu thực tế. Với phân trang API, không được giả định mọi next-page token đều tồn tại vĩnh viễn hoặc có thể dùng lại sau khi thay bộ lọc.

### 3.3. Log nhiều partition

Một consumer đọc Kafka không có “offset tổng” cho toàn topic; nó có tiến độ **theo từng partition**. Ví dụ:

~~~yaml
source: orders-events
partitions:
  "0": { next_offset: 105 }
  "1": { next_offset: 88 }
  "2": { next_offset: 210 }
~~~

Đây là minh họa về vị trí tiếp theo, không phải ví dụ cấu hình bắt buộc. Khi consumer group rebalance, partition có thể chuyển sang worker khác: worker mới cần đọc **vị trí đã commit** tương ứng partition đó và khôi phục trạng thái liên quan. Không được áp offset partition 0 sang partition 1 hoặc lưu duy nhất offset lớn nhất cho tất cả partition.

## 4. Khi nào được lưu dấu mới?

Một quy trình an toàn cho batch xử lý gồm:

1. **Khôi phục** checkpoint đã cam kết, gồm định danh snapshot và vị trí `nextIndex`.
2. **Đọc** dữ liệu từ vị trí đó, giới hạn một batch theo kích thước hợp đồng.
3. **Xử lý** bằng quy tắc đã chốt: chuẩn hóa, lọc, biến đổi, join, tổng hợp; tách bản ghi lỗi theo chính sách.
4. **Ghi kết quả** bằng thao tác có thể thử lại an toàn, hoặc trong một transaction cùng checkpoint.
5. **Chỉ khi bước ghi đạt điều kiện thành công**, cam kết vị trí tiếp theo.
6. Khi restart, đọc lại từ **vị trí đã cam kết**, không lấy vị trí chỉ còn trong RAM.

### Thứ tự thao tác tạo ra ba kiểu lỗi

| Cách thực hiện | Lỗi xảy ra ở đâu? | Hệ quả |
| --- | --- | --- |
| **Lưu cursor trước khi ghi output** | Job chết sau khi lưu cursor nhưng trước khi ghi đủ output | Có thể **mất dữ liệu** khi tiếp tục từ cursor mới |
| **Ghi output trước rồi lưu cursor riêng** | Job chết sau khi ghi output nhưng trước khi lưu cursor | Có thể **xử lý lại** một số dòng; cần output idempotent |
| **Ghi output và cursor trong cùng transaction** | Job chết khi transaction chưa commit | Hoặc cả hai thành công, hoặc cả hai không; dễ phục hồi nhất khi cùng hệ lưu trữ hỗ trợ |

Nếu nguồn và đích nằm ở hai hệ thống khác nhau, không thể mặc định có một transaction bao trùm cả hai. Có thể dùng sink idempotent với khóa ổn định, transaction được engine hỗ trợ, giao thức giao dịch phân tán phù hợp hoặc kiến trúc outbox tùy phạm vi.

Một khái niệm khác là **at-most-once** (có thể mất dữ liệu khi xác nhận trước) và **at-least-once** (có thể nhận/xử lý lại, cần dedup hoặc idempotence). **Exactly-once** chỉ có giá trị khi chỉ rõ phạm vi nguồn, trạng thái và sink được bảo đảm. Việc ghi được “mỗi bản ghi một lần” ở một bước không mặc nhiên có nghĩa email, API bên ngoài hoặc mọi kết quả kinh doanh cũng chỉ phát sinh một lần.

### Sự khác nhau giữa checkpoint và commit output

Checkpoint có thể lưu **trạng thái nội bộ** của phép tổng hợp, ví dụ tổng doanh thu hiện tại, bộ khóa dedup, những bản ghi trong cửa sổ chưa hoàn tất, cùng vị trí nguồn. Cam kết đầu ra là hành động khiến người tiêu thụ có thể nhìn thấy kết quả. Hai cơ chế phải có **quan hệ nhất quán**: không được phục hồi state đã bao gồm các sự kiện mới nhưng phát lại từ vị trí cũ rồi cộng chúng lần thứ hai.

## 5. Ví dụ đi từng bước

Giả sử nguồn dữ liệu là snapshot bất biến `orders-2026-W47-v1` với các bản ghi theo chỉ số bắt đầu từ 0, đã được xác thực schema. Checkpoint ban đầu `nextIndex = 100`.

| Giai đoạn | Đầu vào đang xử lý | Checkpoint bền vững | Điều xảy ra khi restart |
| --- | --- | --- | --- |
| Trước batch | — | 100 | Đọc từ chỉ số 100 |
| Đọc xong batch | 100, 101, 102 | 100 | Đọc lại 100–102 |
| Biến đổi xong, chưa ghi | 100, 101, 102 | 100 | Đọc lại 100–102 |
| Output đã ghi, chưa commit cursor | 100, 101, 102 | 100 | Đọc lại; sink phải xử lý việc gửi lại an toàn |
| Output và cursor cùng được commit | 100, 101, 102 | 103 | Tiếp tục từ 103 |

**Chính sách cho bản ghi lỗi:** nếu dòng 101 vi phạm schema, pipeline phải quyết định trước là dừng ở 101 hay đưa dòng lỗi vào **quarantine/DLQ** và xác nhận xử lý thất bại theo cách có dấu vết. Không được âm thầm tăng cursor qua dòng 101 rồi coi như dữ liệu hợp lệ. Trong trường hợp có quarantine, việc ghi bản ghi lỗi và việc cam kết cursor cũng cần đồng bộ theo hợp đồng để không thất lạc bằng chứng.

Giả sử mỗi đầu vào có `event_id` duy nhất và output là bảng giao dịch được **upsert theo (source_version, event_id)**. Khi đọc lại dòng 100–102, upsert sẽ không tạo thêm ba dòng trùng. Ngược lại, nếu cứ `INSERT` vào bảng không có khóa duy nhất hoặc làm `total += amount` mỗi khi nhận lại sự kiện, doanh thu có thể bị cộng hai lần.

## 6. Minh họa bằng Java Collections và Stream API

Đoạn mã Java 17 mô hình hóa một **snapshot bất biến đã được nạp thành List**, để tập trung vào logic cursor. Đây là bài minh họa về vị trí và ranh giới commit; một hệ thống thực có thể đọc từng trang từ database, từng block tệp hoặc từng partition của log thay cho `List`.

Chúng ta chọn hợp đồng:

- `Cursor.nextIndex` là **chỉ số của bản ghi tiếp theo chưa cam kết**.
- `sourceVersion` xác định phiên bản tập đầu vào; chạy lại trên snapshot khác phải được xử lý thành công việc riêng.
- `process` là phép biến đổi xác định, không ghi hiệu ứng phụ.
- `commitBatch` phải đảm bảo output và cursor **cùng được lưu bền vững**, đồng thời kiểm tra checkpoint hiện tại bằng `expected` để ngăn hai worker cam kết lùi vị trí.
- Sink lưu đầu ra theo khóa duy nhất `(sourceVersion, eventId)` để retry không nhân bản kết quả.

~~~java
import java.util.*;
import java.util.stream.Collectors;

public final class ResumeReadingExample {
    public record Row(String eventId, String region, long amountCents) {}
    public record Output(
            String sourceVersion, String eventId,
            String region, long amountCents) {}
    public record Cursor(String sourceVersion, int nextIndex) {}

    public interface CommitStore {
        // Với job mới, trả Cursor(sourceVersion, 0).
        Cursor load(String jobId);

        // Một transaction: kiểm tra current == expected,
        // upsert outputs theo (sourceVersion, eventId),
        // rồi thay cursor bằng next trước khi commit.
        void commitBatch(
                String jobId,
                Cursor expected,
                Cursor next,
                List<Output> outputs);
    }

    public static void run(
            String jobId,
            String sourceVersion,
            List<Row> immutableSnapshot,
            int batchSize,
            CommitStore store) {

        Objects.requireNonNull(jobId);
        Objects.requireNonNull(sourceVersion);
        Objects.requireNonNull(immutableSnapshot);
        Objects.requireNonNull(store);
        if (batchSize <= 0) {
            throw new IllegalArgumentException("batchSize must be > 0");
        }

        Cursor checkpoint = Objects.requireNonNull(store.load(jobId));
        if (!checkpoint.sourceVersion().equals(sourceVersion)) {
            throw new IllegalStateException("Snapshot version changed");
        }
        if (checkpoint.nextIndex() < 0
                || checkpoint.nextIndex() > immutableSnapshot.size()) {
            throw new IllegalStateException("Invalid checkpoint position");
        }

        for (int from = checkpoint.nextIndex();
                from < immutableSnapshot.size();) {
            int to = from + Math.min(batchSize,
                    immutableSnapshot.size() - from);
            List<Output> output = immutableSnapshot
                    .subList(from, to)
                    .stream()
                    .map(row -> new Output(
                            sourceVersion,
                            row.eventId(),
                            row.region(),
                            row.amountCents()))
                    .collect(Collectors.toList());

            Cursor next = new Cursor(sourceVersion, to);
            // Thành công mới được tiếp tục; exception giữ nguyên
            // checkpoint bền vững trong kho lưu trữ.
            store.commitBatch(jobId, checkpoint, next, output);
            checkpoint = next;
            from = to;
        }
    }
}
~~~

Trong ví dụ, `Stream.map` chuyển mỗi bản ghi thành đầu ra mang định danh nguồn; `subList(from, to)` giữ đúng khoảng nửa mở `[from, to)`. Mỗi lần `commitBatch` thành công thì `nextIndex` mới tiến lên. Nếu phương thức ném lỗi, chương trình dừng và lần chạy sau bắt đầu từ vị trí đã lưu.

**Giới hạn quan trọng:** giao diện `CommitStore` chỉ mô tả **điều kiện bắt buộc của lớp lưu trữ**, chưa phải một triển khai transaction cụ thể. Nếu chỉ dùng `HashMap` trong RAM hoặc ghi file cursor riêng với file kết quả, không thể nhận bảo đảm phục hồi sau mất điện như mô tả. Snapshot phải không thay đổi trong suốt vòng chạy; với dữ liệu rất lớn, không nên nạp toàn bộ nguồn vào bộ nhớ mà nên thay `subList` bằng bộ đọc phân trang có cursor tương ứng.

### Ví dụ ranh giới commit trong một cơ sở dữ liệu

Ở mức ý tưởng, một lần commit tương ứng với:

~~~text
BEGIN TRANSACTION
  1. Kiểm tra checkpoint hiện tại == expected
  2. UPSERT từng đầu ra theo khóa (source_version, event_id)
  3. UPDATE checkpoint = nextIndex mới cho job_id, source_version
COMMIT TRANSACTION
~~~

Nếu xảy ra xung đột checkpoint do hai worker chạy cùng job, transaction phải từ chối hoặc yêu cầu worker nạp lại trạng thái và xử lý từ vị trí hiện hành. Thao tác upsert và checkpoint cần nằm trong **cùng kho giao dịch** để đạt tính nguyên tử minh họa. Nếu output ở hệ khác, phải thiết kế bảo đảm riêng, thường kết hợp đầu ra idempotent và việc xác nhận tiến độ sau khi ghi.

## 7. Streaming: offset, cửa sổ thời gian và trạng thái

Với streaming, dữ liệu đến liên tục; thường không có một mốc “đọc xong tất cả”. Consumer phải lưu tiến độ theo mỗi partition và **checkpoint trạng thái đang sử dụng**:

1. Đọc sự kiện với khóa và offset.
2. Cập nhật state như đơn hàng mới nhất, bộ khóa chống trùng, số đếm trong cửa sổ hoặc kết quả join chờ nguồn còn lại.
3. Khi checkpoint hoàn tất, ghi dấu các offset đã bao gồm trong state đó.
4. Khi khởi động lại, khôi phục **cùng một checkpoint** của state và source position, rồi tiếp tục nhận sự kiện.

Ví dụ cửa sổ giao hàng theo **event time** có thể chứa đơn đã đến nhưng chưa có sự kiện giao. Nếu chỉ lưu offset nguồn mà bỏ state, sau restart kết quả cửa sổ sẽ thiếu những đơn đang chờ. Nếu chỉ lưu state mà dùng offset quá cũ, một đơn có thể bị cộng thêm lần nữa.

**Watermark** giúp quyết định mức tiến độ theo thời gian sự kiện và chính sách sự kiện đến trễ. Watermark **không** phải offset của Kafka; hai khái niệm phục vụ hai mục đích khác nhau. Khi sự kiện đến muộn được chấp nhận, pipeline có thể cần cập nhật bản kết quả đã phát hành, theo chính sách phiên bản và sửa đổi đã quy định.

### Vị trí consumer khác với dấu commit

Một consumer có thể `poll` đến offset 110 trong RAM nhưng offset đã commit ở 104. Nếu tiến trình lỗi, nó nên bắt đầu theo offset đã commit và có thể **đọc lại** sự kiện 104–109. Khi dùng Kafka, vị trí commit thường biểu thị **offset của bản ghi kế tiếp** sau bản ghi đã xử lý, chứ không đơn thuần là offset vừa nhận được từ lời gọi `poll`.

Trong một batch, sự kiện được xử lý bất đồng bộ có thể kết thúc khác thứ tự. Nếu offset 101 còn đang xử lý mà 102 đã xong, không được cam kết `nextOffset=103` như thể 101 cũng hoàn tất. Tiến độ an toàn cần thể hiện **đoạn liên tục đã được xử lý và ghi thành công**, hoặc phải lưu đủ trạng thái riêng để phát lại những phần còn thiếu.

## 8. Xử lý phân tán và kiểm soát đồng thời

Khi có nhiều worker, mỗi worker có thể sở hữu một phần nguồn. Hợp đồng cần quy định:

- **Phân quyền đọc:** partition hoặc dải khóa nào thuộc worker nào, theo epoch/generation nào; khi chia lại tải phải tránh hai worker đồng thời ghi cùng checkpoint cũ.
- **Checkpoint theo partition:** mỗi partition có vị trí tiến độ riêng. Với phép tổng hợp cần state toàn cục, checkpoint phải tạo một **ảnh nhất quán** về nguồn và state giữa các task, thường bằng cơ chế checkpoint barrier của engine.
- **Tranh chấp đồng thời:** cập nhật checkpoint có điều kiện theo version hoặc fencing token để worker cũ không thể ghi đè trạng thái sau khi mất quyền sở hữu partition.
- **Tác dụng phụ:** đầu ra được commit bằng khóa, transaction hoặc cơ chế idempotent. Retry và tái cân bằng không được làm nhân đôi kết quả nghiệp vụ.
- **Độ đầy đủ của join:** nếu job join hai nguồn, phải phục hồi tiến độ/trạng thái của cả hai nguồn tương ứng. Lưu một cursor của nguồn A rồi khôi phục với trạng thái không tương thích của nguồn B có thể tạo kết quả khác.

Thay số partition, thứ tự nhận hoặc mức song song có thể đổi thứ tự thực thi mà vẫn giữ cùng kết quả nghiệp vụ, **nếu** quy tắc lọc, join và tổng hợp được xác định rõ. Với số thực, thứ tự cộng song song có thể tạo sai khác nhỏ; với số đếm nguyên cần yêu cầu bằng tuyệt đối. Vị trí đọc giúp phục hồi, còn điều kiện **kết quả tương đương** phải do hợp đồng đầu ra xác định.

## 9. Xử lý lỗi, điều tiết tải và độ bền checkpoint

Các tình huống thường gặp:

| Tình huống | Hành động phù hợp |
| --- | --- |
| Lỗi mạng tạm thời khi đọc | Retry có backoff; giữ nguyên checkpoint đã commit |
| Lỗi khi xử lý trước khi ghi | Dừng batch hoặc đưa bản ghi vào nhánh xử lý lỗi; chưa xác nhận vị trí nếu chưa hoàn tất chính sách |
| Bản ghi lỗi vĩnh viễn (*poison pill*) | Retry giới hạn, quarantine/DLQ có id, lý do, vị trí và dấu vết; chỉ vượt qua nếu hợp đồng cho phép |
| Ghi output thành công nhưng lưu cursor thất bại | Đọc lại batch khi restart; dùng sink idempotent hoặc transaction |
| Cursor hiện tại không còn hợp lệ | Phát hiện version/offset/token hết hạn; không tự bắt đầu ở vị trí tùy ý |
| Tệp bị thay đổi/truncate/rotate | So định danh và phiên bản tệp; lập cách chuyển tiếp hoặc khởi động phiên bản nguồn mới |
| Consumer lag tăng do sink chậm | Giảm tốc đọc, giới hạn số batch in-flight, áp dụng backpressure |
| Checkpoint lỗi hoặc hỏng | Không suy đoán vị trí mới; phục hồi checkpoint dự phòng hoặc replay từ nguồn còn đủ lịch sử |

**Checkpoint thường xuyên** giúp giảm khối lượng phải đọc lại, nhưng ghi checkpoint sau mỗi sự kiện có thể làm chậm hệ thống; checkpoint quá thưa khiến replay lớn. Tần suất nên được chọn theo độ trễ chấp nhận, chi phí ghi state, độ lớn dữ liệu và khả năng xử lý lại. Khi dùng buffer, không đồng nhất “đã nhận vào buffer” với “đã xử lý thành công”.

Trong pipeline tổng hợp, trạng thái và cursor phải tuân theo cùng quy tắc lưu bền vững. Không được nâng cursor chỉ vì phép `groupBy` trả về một map trong RAM. Với mỗi bản ghi bị cách ly, cũng cần xác định liệu hành động ghi DLQ đã hoàn thành và có đủ dữ liệu để xử lý lại về sau chưa.

## 10. Quan sát và kiểm chứng khả năng tiếp tục

Mỗi lần chạy cần có metadata để giải thích đã đọc và cam kết đến đâu:

| Trường/metric | Ý nghĩa |
| --- | --- |
| `source_id`, `source_version` | Định danh bất biến của nguồn hoặc source cut |
| `partition_id` | Phân vùng tương ứng, nếu có |
| `read_position` | Vị trí reader đang đọc hoặc đã đệm |
| `committed_next_position` | Vị trí kế tiếp đã được ghi nhận an toàn |
| `checkpoint_id`, `state_version` | Liên kết vị trí nguồn với trạng thái xử lý |
| `run_id`, `attempt_id` | Phân biệt lần chạy logic với những lần retry |
| `input_count`, `success_count`, `quarantine_count` | Đối soát số bản ghi đầu vào và cách xử lý |
| `output_commit_id` | Chứng minh phiên bản đầu ra nào đã công bố |
| `lag`, `retry_count`, `checkpoint_duration` | Theo dõi áp lực và chi phí phục hồi |

Không nhầm `read_position` với `committed_next_position` trong bảng giám sát. Nếu reader đang ở vị trí 2.000 nhưng checkpoint mới tới 1.850, các phần tử từ 1.850 có thể cần phát lại sau restart.

Các tiêu chí kiểm thử có thể đo được:

1. **Crash trước output:** dừng giữa xử lý; khởi động lại từ dấu cũ; không mất bản ghi.
2. **Crash sau output trước checkpoint:** đọc lại batch; đầu ra cuối không có dòng trùng hoặc tổng cộng trùng.
3. **Crash giữa transaction:** sau restart, chỉ thấy trạng thái đã commit hoàn chỉnh.
4. **Thay nguồn:** cùng đường dẫn nhưng checksum/version khác; chương trình từ chối áp cursor cũ.
5. **Nhiều partition:** restart hoặc rebalance vẫn giữ từng cursor riêng, không bỏ sót hoặc dùng sai offset.
6. **Bản ghi lỗi:** không “nhảy qua” bản ghi chưa được xử lý theo hợp đồng; DLQ được đối soát.
7. **Cửa sổ streaming:** checkpoint khôi phục đúng state, watermark và vị trí nguồn; kết quả không đổi ngoài những điều chỉnh được cho phép.
8. **Backpressure:** khi downstream chậm, reader hạn chế lấy thêm dữ liệu; checkpoint đã cam kết vẫn hợp lệ.
9. **Hai worker tranh checkpoint:** cơ chế kiểm tra version/fencing ngăn worker cũ ghi đè tiến độ mới.
10. **Chạy lại toàn bộ snapshot:** kết quả tương đương với một lần xử lý thành công theo khóa nghiệp vụ và quy tắc làm tròn.

Một bất biến quan trọng là: **checkpoint đã cam kết không đi trước phần dữ liệu mà hệ thống có thể chứng minh đã ghi thành công hoặc xử lý lỗi theo hợp đồng**. Ngoài ra, trong mỗi partition, checkpoint không được lùi do một worker đã hết quyền sở hữu.

## 11. Bài thực hành: chọn đúng điểm khôi phục

Một job xử lý 3 sự kiện có chỉ số **20, 21, 22**, bắt đầu với checkpoint `nextIndex = 20`. Job tính toán xong cả ba sự kiện. Sink đã upsert thành công ba đầu ra theo `event_id`, nhưng ứng dụng bị dừng **trước khi** lưu checkpoint `nextIndex = 23`.

**Câu hỏi 1:** Khởi động lại từ chỉ số nào? — **20**, vì đó là checkpoint bền vững cuối cùng; không tự giả định 23 chỉ vì bộ nhớ đã xử lý xong.

**Câu hỏi 2:** Số dòng đầu ra tăng thêm bao nhiêu khi chạy lại? — **0 dòng trùng**, nếu thao tác upsert theo khóa ổn định và nội dung xử lý có tính xác định. Nếu sink append vô điều kiện, có nguy cơ tăng thêm 3 dòng và vi phạm hợp đồng.

**Câu hỏi 3:** Nếu job lưu checkpoint 23 **trước khi** ghi đầu ra rồi chết, có thể mất gì? — Cả ba kết quả 20–22 có thể chưa được ghi nhưng lần sau bị bỏ qua; đây là lỗi mất dữ liệu.

**Câu hỏi 4:** Nếu đây là Kafka hai partition, partition 0 đã commit next offset 23 và partition 1 mới commit 11, có nên dùng 23 cho cả hai? — **Không**. Mỗi partition có offset riêng và phải được khôi phục theo đúng phần nguồn của nó.

**Câu hỏi 5:** Nếu một sự kiện trong nhóm không hợp lệ, có được tăng checkpoint đến 23? — Chỉ khi chính sách cho phép xử lý lỗi hoàn tất, ví dụ ghi bền vững bản ghi lỗi vào quarantine và tính nó vào số lượng đối soát. Nếu lỗi chưa được xử lý, không được cam kết tiến độ bao phủ bản ghi đó.

Trước khi triển khai bộ đọc dữ liệu, nhóm phát triển cần thống nhất **dấu vị trí biểu diễn điều gì, liên kết với phiên bản nguồn nào, khi nào được cam kết, trạng thái nào phải lưu cùng nó, và đầu ra chịu retry theo cách nào**. Khi những điều kiện này rõ ràng, pipeline có thể tiếp tục sau lỗi trên batch, streaming hay hệ thống phân tán mà vẫn giữ đúng kết quả nghiệp vụ.
