# Xử lý nguồn kết thúc, nguồn gián đoạn và nguồn không có dữ liệu

Trong **DATA_PROCESSING**, đọc dữ liệu là điểm khởi đầu của pipeline chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp. Tuy nhiên, việc một lần đọc **không trả về bản ghi** có thể mang nhiều ý nghĩa: một file đã hết, một API tạm thời chưa có kết quả, một kết nối bị ngắt, một partition đang nhàn rỗi hoặc một nguồn thực sự không có dữ liệu trong kỳ báo cáo.

Nếu nhầm những trường hợp này, pipeline dễ **dừng quá sớm**, **chờ mãi**, **đọc trùng khi khôi phục**, **công bố kết quả thiếu** hoặc **đánh dấu thất bại cho một batch rỗng nhưng hợp lệ**. Bài thuộc chương **Đọc dữ liệu** này xây dựng một hợp đồng đọc rõ ràng để có thể áp dụng cho chương trình Java Collections và Stream API, xử lý batch, streaming và hệ thống phân tán.

## 1. Ba tình huống chính và các trạng thái cần tách biệt

### Nguồn kết thúc: đã có tín hiệu kết thúc hợp lệ

**Nguồn kết thúc** (*end of source*, *end of stream*, EOF trong ngữ cảnh phù hợp) nghĩa là theo **hợp đồng của nguồn**, không còn dữ liệu nào thuộc phạm vi lần đọc hiện tại.

Ví dụ: đọc hết một file CSV **bất biến**; duyệt hết kết quả truy vấn tại một snapshot; một API phân trang trả tín hiệu `hasMore=false`; một bounded stream xác nhận tất cả partition đầu vào đều kết thúc.

Điều kiện quan trọng: **kết thúc của kết nối, cursor hoặc phần đọc hiện tại không tự động là kết thúc của dữ liệu nghiệp vụ mãi mãi**. `read() == -1` trên socket cho biết đầu bên kia kết thúc luồng byte của kết nối đó; một dịch vụ có thể còn dữ liệu sau khi kết nối lại. Ngược lại, `readLine() == null` trên file snapshot thường là đủ để kết luận đã hết file.

### Nguồn gián đoạn: có vấn đề khi truy cập hoặc tiến trình bị tạm dừng

**Nguồn gián đoạn** có thể là lỗi mạng, timeout, giới hạn tốc độ, broker unavailable, mất quyền truy cập tạm thời, worker bị restart hoặc người vận hành yêu cầu dừng.

Cần phân biệt:

- **Lỗi tạm thời có thể thử lại**: kết nối timeout, HTTP 503, broker tạm unavailable, yêu cầu bị rate limit và có chính sách retry.
- **Lỗi cần dừng và xử lý**: sai schema, sai credentials, dữ liệu không thể phân tích, mất quyền truy cập, offset không còn tồn tại; chỉ retry khi chính sách và nguyên nhân cho phép.
- **Dừng do yêu cầu chủ động**: hủy tác vụ, shutdown, deadline hết. Đây là một trạng thái điều khiển riêng, không được tính nhầm là thành công hoặc EOF.

Gián đoạn có thể xảy ra **sau khi đọc được một phần dữ liệu** và **trước khi checkpoint/commit**; đây là rủi ro quan trọng nhất khi khởi động lại.

### Nguồn không có dữ liệu: lần đọc hợp lệ nhưng chưa có bản ghi

**Không có dữ liệu** (*no data available now*, *idle*) có nghĩa thao tác đọc thành công nhưng **không nhận bản ghi tại thời điểm này**. Ví dụ broker được poll nhưng không có message mới, API trả danh sách rỗng ở thời điểm kiểm tra, nguồn IoT không gửi mẫu trong vài phút.

Đối với streaming, trạng thái này là bình thường và **không chứng minh nguồn đã kết thúc**. Đối với batch hữu hạn, một tập đầu vào rỗng đôi khi là **kết quả hợp lệ đã hoàn tất**, chẳng hạn báo cáo của ngày không phát sinh giao dịch.

Cũng cần phân biệt hai loại “rỗng”:

- **Rỗng tại nguồn**: không đọc được bản ghi đầu vào nào.
- **Rỗng sau xử lý**: đã đọc bản ghi, nhưng toàn bộ bị lọc vì không thỏa điều kiện hoặc bị đưa vào nhánh lỗi. Không được dùng số bản ghi đầu ra bằng 0 để suy ra nguồn không có dữ liệu.

### Bảng quyết định nhanh

| Tín hiệu thực nhận | Diễn giải đúng | Hành động mặc định |
|---|---|---|
| Nhận một hoặc nhiều bản ghi | Có dữ liệu để xử lý | Validate → transform → ghi kết quả → checkpoint |
| Lần poll thành công, tạm không có bản ghi | Nguồn đang rỗng/idle | Giữ trạng thái, chờ theo chính sách, tiếp tục poll |
| Nguồn bounded gửi tín hiệu terminal rõ ràng | Đã hết phạm vi dữ liệu đã cam kết | Hoàn tất dữ liệu đang chờ, commit, xác nhận kết thúc |
| Timeout/HTTP 503/ngắt mạng tạm thời | Đường đọc gặp sự cố | Phân loại, retry có giới hạn và backoff, tiếp tục từ checkpoint |
| Lỗi không thể phục hồi theo chính sách | Không thể tiếp tục an toàn | Ghi nhận lỗi, cảnh báo, fail hoặc cách ly dữ liệu |
| Nhận yêu cầu hủy/shutdown | Pipeline bị điều khiển dừng | Dừng tiếp nhận, hoàn tất hoặc rollback phần đang xử lý theo hợp đồng |

**Nguyên tắc:** API đọc phải giúp người gọi phân biệt rõ **có dữ liệu**, **chưa có dữ liệu**, **đã kết thúc** và **bị gián đoạn**. Đừng trả về cùng một giá trị `null` hoặc danh sách rỗng cho mọi trường hợp.

## 2. Đọc đúng tín hiệu kết thúc của từng kiểu nguồn

Các nguồn đọc không có một định nghĩa EOF chung:

| Nguồn | Dấu hiệu cần hiểu | Điều không nên suy diễn |
|---|---|---|
| File snapshot với `BufferedReader.readLine()` | Trả `null` nghĩa là hết file theo stream đã mở | Một dòng rỗng `""` không phải EOF |
| `InputStream.read()` | Trả `-1` là hết byte theo stream đó | `0` không đại diện cho kết thúc; với đọc vào buffer, độ dài 0 có thể tạo kết quả 0 |
| JDBC `ResultSet.next()` | Trả `false` khi đã đi hết cursor kết quả | Bảng cơ sở dữ liệu sẽ không có bản ghi mới trong tương lai |
| API phân trang | Chỉ kết thúc khi **hợp đồng API** xác nhận hết trang (ví dụ `nextPageToken == null` hoặc `hasMore == false`) | Trang có `items=[]` không nhất thiết là trang cuối |
| HTTP polling | `204 No Content` hoặc `200 []` thường chỉ nói lần gọi không có nội dung | Không kết luận dịch vụ không còn dữ liệu về sau |
| Broker/queue polling | Batch rỗng hoặc timeout poll là “chưa có message được trả về” | Không kết luận topic/queue đã hết vĩnh viễn |
| Socket/TCP stream | `-1` hoặc đóng kết nối biểu thị đầu đọc của kết nối này đã kết thúc | Không kết luận nguồn nghiệp vụ đã đóng hoặc toàn bộ sự kiện được chuyển |
| Bounded stream phân tán | Marker hoàn thành theo **từng partition** và xác nhận hoàn thành ở toàn nguồn | Một partition rỗng/đóng không đồng nghĩa mọi partition đã xong |

**Lưu ý về file đang được ghi nối tiếp:** với file snapshot bất biến, EOF là kết thúc bình thường; với file được “tail” liên tục, đạt EOF tại một thời điểm chỉ có nghĩa chưa có byte nào khác để đọc **lúc đó**. Cần cơ chế chờ tăng trưởng file, nhận biết rotation/truncation, hoặc chuyển sang cơ chế streaming phù hợp. Không dùng vòng lặp “đọc đến null rồi thoát” nếu yêu cầu là bám theo file đang cập nhật.

**Lưu ý về pagination:** một API có thể trả trang rỗng nhưng có continuation token hợp lệ do lọc server-side, dữ liệu thay đổi hoặc cách tổ chức phân trang. Chỉ đọc `items.isEmpty()` để dừng sẽ bỏ sót các trang tiếp theo.

## 3. Định nghĩa hợp đồng đọc có trạng thái

Trước khi viết xử lý dữ liệu, xác định **mode** của nguồn:

- **Bounded**: tập dữ liệu hữu hạn được xác định tại một thời điểm/snapshot. Có thể nhận tín hiệu hoàn tất và chuyển trạng thái sang `COMPLETED`.
- **Unbounded**: nguồn tồn tại liên tục, ví dụ sự kiện đơn hàng qua broker. Không có “đã hết mãi mãi” khi một lần poll rỗng.
- **Hybrid / micro-batch**: mỗi đợt có phạm vi hữu hạn nhưng cả pipeline chạy liên tục. Một đợt rỗng có thể hoàn thành; pipeline tiếp tục đợt kế tiếp.

Một mô hình trạng thái minh họa:

```mermaid
flowchart TD
    A[Khởi tạo nguồn và checkpoint] --> B[Đọc hoặc poll]
    B --> C{Kết quả đọc}
    C -->|DATA| D[Validate, lọc, biến đổi, join, tổng hợp]
    D --> E[Ghi và commit đầu ra]
    E --> F[Checkpoint đầu vào]
    F --> B
    C -->|NO_DATA| G[Theo dõi idle và backoff]
    G --> B
    C -->|INTERRUPTED| H{Có thể phục hồi?}
    H -->|Có| I[Retry có giới hạn và backoff]
    I --> B
    H -->|Không| J[FAIL và cảnh báo]
    C -->|END theo hợp đồng| K[Flush và xác nhận dữ liệu còn chờ]
    K --> L[Commit cuối và hoàn tất]
    C -->|CANCEL| M[Đóng tài nguyên, ghi trạng thái hủy]
```

Trong thực tế, một lần đọc có thể trả về **dữ liệu + token tiến độ**; việc ghi kết quả và checkpoint không phải lúc nào cũng nguyên tử. Với nguồn có nhiều partition, cần duy trì tiến độ theo partition. Với một hệ thống có state/window, terminal cũng có thể kích hoạt xử lý cuối cửa sổ nhưng không được bỏ qua dữ liệu chưa commit.

### Hợp đồng tối thiểu

| Thuộc tính | Câu hỏi thiết kế |
|---|---|
| Phạm vi đọc | Snapshot nào, topic/partition nào, từ offset hoặc timestamp nào? |
| Bounded/unbounded | Có bao giờ được kết thúc, và ai xác nhận? |
| Result protocol | API trả tín hiệu `DATA`, `NO_DATA`, `END` và `ERROR` theo cách nào? |
| Checkpoint/cursor | Lưu vị trí ở đâu, lúc nào được phép xác nhận đã xử lý? |
| No-data behavior | Poll tiếp sau bao lâu, có heartbeat/health check không? |
| Error policy | Mã lỗi nào transient/permanent, giới hạn retry và thời gian retry? |
| Deadline | Đợt batch cần kết thúc trước khi nào; stream cần giữ độ trễ bao nhiêu? |
| Output/consistency | Khi không có dữ liệu thì xuất kết quả gì; khi replay thì dedup ra sao? |
| Resource budget | Hạn mức kết nối, RAM, queue, concurrency và dung lượng lưu trạng thái? |

## 4. Batch: EOF hợp lệ không đồng nghĩa batch thất bại

Với một job đọc file hoặc kết quả truy vấn hữu hạn, trình tự điển hình là:

1. **Mở snapshot/nguồn**; ghi run ID, mốc cutoff và phiên bản dữ liệu nếu cần.
2. **Đọc cho tới khi gặp terminal signal**; validate, chuẩn hóa, lọc và chuyển đổi. Phân biệt bản ghi lỗi với dòng trống.
3. **Đối soát số lượng**: đếm dòng/bản ghi đọc, bản ghi hợp lệ, bản ghi bị lọc, bản ghi lỗi, bản ghi được ghi ra.
4. **Ghi và commit kết quả**; xác nhận các bước join/aggregate đã hoàn tất.
5. **Đánh dấu job thành công** khi đầu vào thực sự kết thúc và đầu ra thỏa hợp đồng, kể cả khi tổng số bản ghi bằng 0.

Một bảng điều kiện kết thúc batch:

| Tình huống | Trạng thái đề xuất | Hành động |
|---|---|---|
| File rỗng, file hợp lệ, báo cáo chấp nhận “không phát sinh” | `COMPLETED_EMPTY` hoặc `COMPLETED` kèm số bản ghi 0 | Ghi manifest/count=0, không tạo dữ liệu giả |
| File có 500 dòng nhưng tất cả bị lọc hợp lệ | `COMPLETED`, input=500/output=0 | Ghi rõ số bản ghi bị lọc và lý do |
| Nguồn mất kết nối ở 70% | `FAILED/RETRYING` | Khôi phục từ checkpoint hoặc đọc lại theo chính sách |
| Đọc hết nhưng sink chưa commit | Chưa `COMPLETED` | Retry/rollback ghi đích hoặc khôi phục với idempotency |
| File chưa xuất hiện dù đúng lịch đã chạy | Tùy hợp đồng: chờ, cảnh báo hoặc fail | Không xem “không thấy file” như “file rỗng hợp lệ” |

### Ví dụ Java 17: đọc file hữu hạn và phân biệt dòng trống với EOF

```java
import java.io.BufferedReader;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.function.Consumer;

public final class FiniteFileReader {
    record Counts(long linesRead, long skipped, long accepted) {}

    static Counts readSnapshot(Path path, Consumer<String> accept)
            throws IOException {
        long linesRead = 0;
        long skipped = 0;
        long accepted = 0;

        try (BufferedReader reader = Files.newBufferedReader(
                path, StandardCharsets.UTF_8)) {
            String line;
            while ((line = reader.readLine()) != null) {
                linesRead++;
                if (line.isBlank() || line.startsWith("#")) {
                    skipped++;
                    continue;
                }
                // Demo: bản ghi là một dòng không rỗng; thực tế cần parse/validate.
                accept.accept(line);
                accepted++;
            }
        }  // Đóng file cả khi lỗi.
        return new Counts(linesRead, skipped, accepted);
    }

    public static void main(String[] args) throws IOException {
        Counts counts = readSnapshot(
                Path.of("orders.txt"),
                line -> System.out.println("accepted: " + line));

        System.out.printf(
                "linesRead=%d skipped=%d accepted=%d%n",
                counts.linesRead(), counts.skipped(), counts.accepted());
    }
}
```

Cách hiểu kết quả:

- File **0 byte** → `linesRead=0`, `accepted=0` và đọc xong hợp lệ.
- File có ba dòng rỗng → `linesRead=3`, `skipped=3`, `accepted=0` và đọc xong hợp lệ.
- File có bản ghi → `accepted > 0` sau khi xử lý.
- File bị lỗi I/O khi đọc → ném `IOException`; không trả `Counts` để giả vờ hoàn thành.

`BufferedReader.readLine()` trả `null` khi hết dòng; một dòng rỗng trả chuỗi `""`. Ví dụ sử dụng text đơn giản, **không phải parser CSV chuẩn** (CSV cho phép dấu phẩy/line break bên trong trường có dấu ngoặc kép). Khi xử lý CSV thật, cần thư viện parser theo đặc tả dữ liệu. Nếu consumer ghi xuống hệ thống ngoài rồi phát sinh lỗi, phải áp dụng chính sách commit/idempotency ở cấp job; ví dụ chưa xử lý giao dịch đầu ra.

### Khi dùng Java Stream API để đọc file

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.List;
import java.util.stream.Stream;

public class ReadLinesWithStream {
    static List<String> readNonBlankLines(Path path) throws IOException {
        try (Stream<String> lines =
                     Files.lines(path, StandardCharsets.UTF_8)) {
            return lines
                    .filter(line -> !line.isBlank())
                    .map(String::trim)
                    .toList();
        }
    }
}
```

`Files.lines` tạo stream đọc lazily và cần đóng bằng `try-with-resources`. `toList()` **vật chất hóa tất cả kết quả vào RAM**; với file lớn, nên ghi từng chunk hoặc dùng consumer/collector được kiểm soát. `List.of().stream().findAny()` rỗng hay `count() == 0` chỉ phản ánh **kết quả pipeline sau lọc**, không phân biệt “file không có dòng” với “mọi dòng bị lọc”.

## 5. Streaming: một lần poll không có bản ghi không phải EOF

Trong hệ thống streaming, nguồn có thể không phát sinh sự kiện trong nhiều phút mà vẫn hoạt động bình thường. Nếu pipeline thấy `poll()` rỗng rồi thoát, nó sẽ bỏ lỡ sự kiện kế tiếp. Nếu nó chạy vòng lặp ngay lập tức không có độ trễ, nó có thể gây **busy loop**, tiêu tốn CPU và request quota.

Đối với nguồn liên tục, cần:

- Giữ kết nối/consumer hợp lệ, thực hiện poll theo hợp đồng nguồn.
- Có **backoff hoặc long polling** để tránh gọi liên tục khi không có dữ liệu.
- Có **heartbeat / liveness** riêng, vì “không có bản ghi” chưa đủ chứng minh nguồn còn khỏe hoặc bị hỏng.
- Giữ **offset, cursor, sequence number** khi không có dữ liệu; không tự ý tiến checkpoint vượt quá bản ghi đã xử lý.
- Hỗ trợ shutdown có kiểm soát khi hệ thống yêu cầu dừng.
- Ghi metric để phân biệt **nguồn thật sự nhàn rỗi** và **consumer mắc kẹt**.

Một API trả `200 OK` với `items=[]` có thể cần poll lại sau vài giây; một API trả `503` cần retry theo chính sách lỗi, có thể tôn trọng `Retry-After`; một API trả trạng thái `finished=true` mới được chuyển sang hoàn tất nếu hợp đồng xác định như vậy.

### API đọc kiểu kết quả tường minh trong Java 17

Ví dụ sau định nghĩa rõ trạng thái. Các adapter nguồn thực tế (queue, API, broker) sẽ ánh xạ phản hồi riêng của chúng sang các kết quả này. Đây là **khung tích hợp**, không phải client thư viện broker cụ thể.

```java
import java.io.IOException;
import java.time.Duration;
import java.time.Instant;
import java.util.List;
import java.util.Objects;
import java.util.function.BooleanSupplier;

public final class SourceReadLoop {
    record Event(String id, Instant occurredAt, long value) {}

    sealed interface ReadOutcome
            permits Records, NoData, TemporaryFailure, SourceFinished {}

    record Records(List<Event> items, String checkpoint)
            implements ReadOutcome {
        Records {
            items = List.copyOf(items);
            Objects.requireNonNull(checkpoint);
        }
    }

    record NoData(Duration retryAfter) implements ReadOutcome {
        NoData {
            Objects.requireNonNull(retryAfter);
        }
    }

    record TemporaryFailure(String reason) implements ReadOutcome {}

    record SourceFinished() implements ReadOutcome {}

    interface Reader extends AutoCloseable {
        ReadOutcome poll() throws IOException;

        // Token ở đây xác nhận tiến độ đầu vào đã được xử lý.
        void commit(String checkpoint) throws IOException;

        @Override
        void close() throws IOException;
    }

    interface Sink {
        // Phải an toàn khi cùng batch bị replay sau crash.
        void writeIdempotently(List<Event> items) throws IOException;
    }

    static void run(Reader reader, Sink sink, BooleanSupplier running)
            throws IOException, InterruptedException {

        int consecutiveFailures = 0;
        try (reader) {
            while (running.getAsBoolean()) {
                ReadOutcome outcome = reader.poll();

                if (outcome instanceof Records data) {
                    sink.writeIdempotently(data.items());
                    // Chỉ checkpoint sau khi ghi đầu ra thành công.
                    reader.commit(data.checkpoint());
                    consecutiveFailures = 0;

                } else if (outcome instanceof NoData idle) {
                    long millis = Math.max(1,
                            Math.min(10_000, idle.retryAfter().toMillis()));
                    Thread.sleep(millis);

                } else if (outcome instanceof TemporaryFailure failure) {
                    consecutiveFailures++;
                    if (consecutiveFailures > 5) {
                        throw new IOException(
                                "Source unavailable: " + failure.reason());
                    }
                    long backoffMillis = Math.min(
                            5_000, 200L << (consecutiveFailures - 1));
                    Thread.sleep(backoffMillis);

                } else if (outcome instanceof SourceFinished) {
                    // Adapter chỉ phát tín hiệu này khi nguồn bounded
                    // xác nhận đã hết toàn bộ dữ liệu thuộc phạm vi.
                    return;
                } else {
                    throw new IOException("Unknown read outcome");
                }
            }
        }
    }
}
```

Những điểm cần giữ khi chuyển ví dụ thành production:

1. `Records` có thể chứa danh sách rỗng nhưng **checkpoint vẫn tiến** (ví dụ adapter đã bỏ qua một trang không có bản ghi hợp lệ). Trạng thái `NoData` là “chưa có tiến độ cần xác nhận”, không phải mọi danh sách rỗng đều có nghĩa như nhau.
2. `SourceFinished` phải đến từ **tín hiệu kết thúc tin cậy** của adapter. Không tạo nó sau một số lần `NoData` tùy ý.
3. Ví dụ chỉ retry khi adapter **đã phân loại lỗi là tạm thời**. `IOException` chưa biết nguyên nhân sẽ được ném ra ngoài, tránh retry vô hạn với lỗi sai cấu hình/dữ liệu.
4. `Thread.sleep` ném `InterruptedException` khi bị ngắt; người điều phối phải xử lý hủy và giữ cờ interrupt nếu bắt lỗi. Trong dịch vụ thực tế, có thể dùng scheduler và retry có jitter để tránh nhiều instance cùng thử lại.
5. `reader.commit` là thao tác tách biệt với `sink.writeIdempotently`. Nếu ghi đích thành công nhưng commit offset thất bại, lần chạy kế tiếp có thể đọc lại cùng batch; vì vậy **idempotency, transaction hoặc cơ chế exactly-once phù hợp framework** cần được thiết kế rõ. Ví dụ không tự đảm bảo exactly-once.
6. Giới hạn retry theo **số lần và deadline**, thêm quan sát/cảnh báo; sau khi vượt ngưỡng phải chuyển sang trạng thái cần can thiệp thay vì âm thầm mất dữ liệu.
7. Trong ví dụ, một đối tượng `Reader` đại diện một luồng tiến độ đơn. Với nhiều partition, checkpoint cần mang partition và offset/cursor tương ứng.

## 6. Khôi phục an toàn khi nguồn bị gián đoạn

Thứ tự hành động rất quan trọng. Xét trang dữ liệu `P42` có checkpoint `offset=1000`.

**Tình huống A — ghi đích thành công, mất kết nối trước checkpoint:**

```text
read P42 -> transform -> write sink OK -> (mất kết nối) -> chưa commit offset
restart -> read P42 lại -> write sink một lần nữa
```

Nếu sink dùng thao tác cộng trực tiếp mà không có khóa chống trùng, doanh thu có thể bị cộng hai lần. Nếu sink dùng upsert theo khóa kết quả + phiên bản hoặc dedup theo event ID, replay có thể an toàn hơn.

**Tình huống B — checkpoint trước, ghi đích thất bại:**

```text
read P42 -> commit offset=1000 -> write sink FAILED
restart -> đọc từ sau offset=1000 -> P42 bị bỏ qua
```

Đây là lý do **không xác nhận tiến độ đầu vào trước khi đầu ra được ghi bền vững**, trừ khi pipeline có giao thức transaction/rollback bảo đảm đúng.

### Checklist cho retry và resume

| Câu hỏi | Quyết định cần mô tả |
|---|---|
| Khôi phục từ đâu? | Offset đã commit, cursor bền vững hoặc snapshot ID |
| Có thể đọc lại từ nguồn? | Retention, giới hạn tuổi message, cursor hết hạn |
| Dữ liệu có thể trùng? | Dedup bằng event ID hoặc idempotent write |
| Dữ liệu có thể thay đổi giữa hai lần đọc? | Snapshot isolation, version, ETag hoặc watermark |
| Backoff thế nào? | Exponential backoff có giới hạn, jitter và retry budget |
| Đến khi nào phải dừng? | Deadline batch, giới hạn số lần, lỗi permanent |
| Khi lỗi giữa batch? | Ghi trạng thái incomplete, tránh công bố kết quả thiếu như đã hoàn tất |

**Gián đoạn không tự động làm mọi bản ghi đã đọc trở thành vô hiệu**; cũng không thể mặc định tất cả đã được lưu an toàn. Cần tách **đã nhận**, **đã xử lý**, **đã commit đầu ra** và **đã checkpoint nguồn**.

Với file input có thể bị thay thế hoặc xoay vòng, chỉ lưu byte offset có thể thiếu an toàn: offset 500 của file mới không đại diện offset 500 của file cũ. Hãy nhận diện cả file version/inode/ETag hoặc snapshot ID phù hợp môi trường; với dữ liệu nén, offset byte không luôn là vị trí có thể resume trực tiếp.

## 7. Khi không có dữ liệu: kết quả nghiệp vụ nên là gì?

“No data” là một tín hiệu kỹ thuật; ý nghĩa của đầu ra còn phụ thuộc **hợp đồng nghiệp vụ**.

Ví dụ pipeline thống kê doanh thu theo ngày:

| Tình huống | Đầu ra đúng theo hợp đồng minh họa |
|---|---|
| Batch đã hoàn tất và chứng minh không có đơn hợp lệ | Có thể xuất `total=0` với ngày và trạng thái `FINAL` nếu nghiệp vụ xác nhận “không có đơn” tương đương doanh thu 0 |
| Không truy cập được nguồn vì timeout | Không xuất `total=0` như một sự thật; báo `INCOMPLETE` hoặc `UNKNOWN` |
| Có 100 đơn nhưng toàn bộ bị filter do trạng thái hủy | `accepted=100`, `selected=0`; tổng tính theo tập “đơn hợp lệ” có thể bằng 0 nếu quy tắc cho phép |
| Streaming tạm không có event mới | Giữ kết quả đã commit và trạng thái freshness; không tự sinh giá trị 0 cho mọi cửa sổ |
| Một nguồn join chưa có dữ liệu tham chiếu | Áp dụng chính sách join (chờ, left join, side output hoặc fail) chứ không tùy tiện điền giá trị 0/null |
| Một partition im lặng, các partition khác còn hoạt động | Không kết luận toàn nguồn đã kết thúc; kiểm tra watermark và trạng thái partition |

Trong Java, `Optional.empty()`, `Collections.emptyList()`, `Stream.empty()` và `null` mang những hợp đồng khác nhau. Chúng không đủ thông tin để đồng thời biểu diễn “không tìm thấy”, “chưa có”, “kết thúc” và “lỗi”. Trường hợp đọc dữ liệu vận hành nên dùng **kiểu kết quả có nhãn trạng thái** hoặc exception có phân loại.

Khi tổng hợp dữ liệu, cần cân nhắc phép toán trên tập rỗng: `Stream.mapToLong(...).sum()` trả 0; `average()` trả `OptionalDouble.empty()`. Hai kết quả có ý nghĩa toán học khác nhau. “Trung bình số tiền khi không có đơn” thường là **không xác định**, không đương nhiên bằng 0.

## 8. Nguồn rỗng và watermark trong streaming

Streaming xử lý theo **event time** thường giữ state trong cửa sổ thời gian, ví dụ tổng hợp số đơn theo từng phút. Nguồn không có dữ liệu mới có thể tác động đến cách cửa sổ đóng.

Giả sử có hai partition:

```text
Partition A: event 10:01, 10:02, 10:03 -> watermark tiếp tục tiến
Partition B: event 10:01, rồi im lặng       -> watermark của B dừng
                              |
                   watermark tổng có thể bị giữ lại
                              |
                     kết quả cửa sổ công bố muộn
```

Trong một số engine, watermark downstream lấy **mốc thấp nhất** từ các input đang hoạt động. Một partition idle lâu có thể giữ lại việc hoàn tất cửa sổ dù những partition khác đã tiến. Cần cấu hình **idle-partition detection** nếu framework hỗ trợ, với ngưỡng phù hợp và cơ chế tránh coi mất kết nối là idle lành mạnh.

Khác biệt quan trọng:

- **Nguồn idle:** không có bản ghi gần đây nhưng nguồn vẫn được xác định là sống; có thể áp dụng chính sách idle cho watermark.
- **Nguồn bị gián đoạn:** sức khỏe không rõ hoặc không thể nhận; tự ý đánh dấu idle rồi phát watermark có thể chốt cửa sổ trước khi dữ liệu trễ quay lại.
- **Nguồn đã hoàn thành:** với bounded source có marker terminal, engine có thể xử lý hết và đóng các cửa sổ còn lại theo ngữ nghĩa của framework.

Khi partition trở lại sau thời gian im lặng, các sự kiện có event time cũ có thể bị xem là **late**, dẫn tới drop, side output hoặc cập nhật lại aggregate. Vì vậy phải phối hợp chính sách idle, watermark, allowed lateness, TTL, phục hồi state và cách sink chấp nhận điều chỉnh.

Một lần poll rỗng **không đủ** để đẩy watermark lên thời gian tường hiện tại. Với event time, watermark phải tuân theo hợp đồng của nguồn/engine và bảo đảm giới hạn cho dữ liệu đến trễ.

## 9. Phân tán: hoàn thành từng partition khác hoàn thành toàn nguồn

Trong pipeline phân tán, mỗi worker có thể quản lý nhiều partition và mỗi partition có trạng thái riêng:

| Partition | Trạng thái | Có thể kết luận toàn nguồn xong chưa? |
|---|---|---|
| P0 | `COMPLETED` | Chưa |
| P1 | `NO_DATA`, đang chờ | Chưa |
| P2 | `RETRYING` sau lỗi tạm thời | Chưa |
| P3 | `COMPLETED` | Chưa |

Đối với bounded source, để đánh dấu **toàn nguồn hoàn tất**, cần thỏa điều kiện về tập partition/đơn vị công việc đã phân bổ, terminal signal đáng tin của **tất cả đơn vị bắt buộc**, dữ liệu in-flight đã xử lý và đầu ra đã commit. Đừng lấy trạng thái của worker nhanh nhất hoặc một partition để quyết định trạng thái global.

Với nguồn có dynamic partition/assignment, còn phải xác định lúc nào danh sách partition của snapshot được đóng; nếu danh sách còn thay đổi, “đã xử lý xong các partition hiện thấy” chưa chắc là hết toàn bộ phạm vi.

Phân tán cũng tạo các vấn đề:

- Worker mất kết nối có thể bị **reassign partition**: checkpoint cần được lưu và cập nhật phù hợp để worker mới đọc tiếp.
- Các bản ghi **in flight** cần kiểm soát khi chuyển chủ sở hữu; nếu hai worker xử lý chồng chéo có thể ghi trùng.
- Partition im lặng không phản ánh toàn hệ thống im lặng.
- Hệ thống có thể **scale in** hoặc **drain** mà không có sự kiện nghiệp vụ mới; phải hỗ trợ hủy/đóng mềm.
- Kết quả join nhiều nguồn chưa hoàn tất chỉ vì một nguồn hoặc một partition đã EOF; cần watermark/cutoff và quy tắc join.

## 10. Điều tiết tải và tài nguyên khi nguồn chậm hoặc gián đoạn

Một pipeline đọc dữ liệu có thể thất bại vì **cách chờ**, không chỉ vì dữ liệu sai. Ví dụ loop gọi API 1000 lần/giây khi không có bản ghi sẽ tốn CPU, socket, quota và sinh log khổng lồ. Ngược lại, retry đồng loạt mỗi 100 ms khi một broker đang lỗi có thể làm dịch vụ càng khó phục hồi.

Một số cơ chế:

| Vấn đề | Giải pháp |
|---|---|
| Poll rỗng quá thường xuyên | Long polling hoặc backoff theo chỉ dẫn API |
| Nhiều instance retry cùng lúc | Jitter, exponential backoff có trần |
| Broker/API chậm khiến buffer đầy | Queue giới hạn kích thước và backpressure |
| Đọc file quá lớn | Streaming qua buffer/chunk, tránh `toList()` không giới hạn |
| Kết nối không được đóng khi lỗi | `try-with-resources` và xử lý shutdown |
| Retry lâu quá deadline batch | Ngân sách retry theo thời gian còn lại, fail/alert khi quá hạn |
| Không còn consumer nhưng nguồn vẫn phát | Đo lag/backlog, scale có kiểm soát trong giới hạn tài nguyên |
| State/offset không được lưu | Checkpoint bền vững và chạy lại an toàn |

### Ví dụ ngân sách retry

Job batch phải hoàn thành lúc 02:10; tại 02:09:55 nó đang chờ nguồn phục hồi. Nếu một lần retry có thể mất 30 giây, không thể tiếp tục thử vô hạn rồi vẫn báo thành công đúng hạn. Nên tính **thời gian còn lại tới deadline**, dự trù chi phí xử lý/commit và quyết định dừng sớm với trạng thái lỗi rõ ràng.

Với streaming liên tục, không nhất thiết có deadline kết thúc toàn job, nhưng cần SLO về **độ trễ nhận → commit**, thời gian phục hồi, backlog cho phép và ngưỡng cảnh báo khi dữ liệu ngừng đến bất thường.

## 11. Giám sát để phân biệt “im lặng bình thường” và “kẹt”

Chỉ nhìn “số sự kiện mới = 0” không đủ. Bộ metric tối thiểu:

| Metric | Mục đích |
|---|---|
| `read_attempt_total{result="data/no_data/end/error"}` | Đếm từng kết quả đọc theo trạng thái |
| `records_read_total` | Tổng bản ghi nhận được từ nguồn |
| `records_valid_total`, `records_filtered_total`, `records_rejected_total` | Phân biệt rỗng nguồn với rỗng sau lọc |
| `last_successful_poll_timestamp_seconds` | Mốc lần cuối truy cập nguồn thành công, kể cả kết quả không có dữ liệu |
| `last_record_received_timestamp_seconds` | Mốc lần cuối nhận bản ghi mới |
| `source_unavailable_seconds` | Thời gian mất kết nối hoặc lỗi truy cập |
| `read_retry_total`, `read_failure_total` | Đo tần suất lỗi và retry |
| `consumer_lag`, `queue_depth`, `oldest_unprocessed_age_seconds` | Quan sát tắc nghẽn và backlog |
| `checkpoint_age_seconds`, `last_committed_offset` | Kiểm tra tiến độ bền vững |
| `source_partition_state`, `watermark_lag_seconds` | Theo dõi partition idle/finished và tiến độ event time |
| `batch_completion_status`, `batch_input_count`, `batch_output_count` | Đánh giá batch kết thúc hợp lệ, rỗng hay lỗi |

Hãy thiết kế cảnh báo theo **kỳ vọng của từng nguồn**:

- Nguồn sự kiện hoạt động 24/7 với lưu lượng cao mà không có bản ghi trong 10 phút có thể đáng báo động.
- Nguồn báo cáo tháng không có dữ liệu trong nhiều ngày có thể hoàn toàn bình thường.
- `last_successful_poll` vẫn mới nhưng `last_record_received` đã cũ: nguồn có thể đang idle bình thường.
- `last_successful_poll` cũ, retry liên tục, kết nối lỗi: khả năng cao nguồn gián đoạn.
- `records_read` tăng nhưng `records_valid` không tăng: cần xem schema/filter/quality, không gán nhãn nguồn rỗng.

Nên gắn metric theo `source`, `partition` ở phạm vi cardinality kiểm soát được; tránh gắn mỗi `eventId` làm nhãn. Log/trace theo correlation ID phục vụ điều tra bản ghi cụ thể.

## 12. Tình huống kiểm thử để nghiệm thu

| Tình huống | Cách mô phỏng | Điều phải xảy ra |
|---|---|---|
| File rỗng hợp lệ | File 0 byte tại đúng snapshot | Batch kết thúc thành công với input=0, output được xác định bởi hợp đồng |
| File chỉ có dòng trống | Nhiều dòng `""` hoặc whitespace | Không nhầm dòng rỗng với EOF; số dòng đọc > 0 |
| Hết file sau một số bản ghi | File 100 dòng | Đọc đủ 100 dòng trước terminal, commit đầu ra đúng |
| File mất khi đang đọc | I/O exception giữa chừng | Không báo completed; fail hoặc resume theo chính sách |
| Poll streaming rỗng nhiều lần | Nguồn hoạt động nhưng tạm không có message | Không kết thúc, backoff, tiếp tục khi có sự kiện mới |
| Trang API rỗng nhưng còn token | `items=[]` với `nextPageToken` hợp lệ | Tiếp tục phân trang, không bỏ dữ liệu |
| Nguồn lỗi 503 rồi phục hồi | Lỗi ngắt quãng trong vài lần poll | Retry giới hạn, resume từ checkpoint |
| Lỗi schema/permanent | Nhận bản ghi không thể parse | Quarantine/fail đúng chính sách, không retry vô hạn |
| Ghi sink OK nhưng commit offset lỗi | Ngắt đúng lúc sau ghi | Replay không tạo bản ghi trùng ngoài hợp đồng |
| Commit offset trước khi ghi | Chủ động giả lập lỗi ghi | Test phát hiện nguy cơ mất bản ghi; sửa thứ tự hoặc transaction |
| Hủy giữa chừng | Gửi shutdown/interrupt khi đang chờ | Giải phóng tài nguyên, giữ checkpoint hợp lệ |
| Một partition idle | P0 có dữ liệu, P1 im lặng | Watermark và tiến độ toàn nguồn đúng chính sách |
| Có input nhưng filter ra 0 output | Đưa 20 bản ghi bị loại hợp lệ | Báo input=20, filtered=20, output=0 |
| Kết thúc tất cả partition bounded | Gửi marker terminal đáng tin cho toàn bộ partition | Flush state/sink rồi mới completed |

Kiểm chứng nên ghi **input count, output count, checkpoint, trạng thái cuối và dữ liệu sink thực tế**. Với retry/restart, chỉ so sánh số lần hàm được gọi là chưa đủ; cần so sánh dữ liệu cuối cùng để phát hiện mất hoặc trùng.

## 13. Những lỗi triển khai phổ biến

1. **`if (batch.isEmpty()) break;` trong streaming.** Một lần poll rỗng không có nghĩa là hết nguồn.
2. **`while(true) poll()` không backoff.** Gây busy loop và tăng tải vô ích.
3. **Coi mọi `IOException` như EOF.** Lỗi mạng và lỗi đĩa phải được phân loại; âm thầm bỏ lỗi khiến kết quả thiếu.
4. **Coi HTTP 204/200 [] là kết thúc API phân trang.** Phải xem tín hiệu kết thúc theo hợp đồng phân trang.
5. **Đánh dấu batch thành công ngay khi reader EOF.** Còn phải flush, ghi/commit sink và xác nhận toàn bộ công đoạn đã hoàn thành.
6. **Checkpoint trước khi ghi kết quả.** Crash giữa hai thao tác có thể làm mất bản ghi; checkpoint và commit phải có quy tắc nhất quán.
7. **Retry mà không có idempotency.** Ghi trùng khi dữ liệu bị phát lại.
8. **Coi “không có giao dịch” và “không đọc được nguồn” đều là doanh thu 0.** Phải phân biệt `EMPTY_VALID` với `UNKNOWN/FAILED`.
9. **Tự đẩy watermark khi nguồn im lặng.** Có nguy cơ chốt cửa sổ sớm và đánh dấu dữ liệu hồi phục là late.
10. **Quên trạng thái partition.** Một phân vùng đã hết không có nghĩa toàn bộ distributed job đã hết.

## 14. Checklist triển khai hợp đồng đọc dữ liệu

- [ ] Đã xác định nguồn bounded, unbounded hay micro-batch; phạm vi snapshot/offset/partition rõ ràng.
- [ ] Đã phân biệt kết quả `DATA`, `NO_DATA`, `END`, `ERROR` và `CANCELLED` ở lớp adapter.
- [ ] Có điều kiện EOF đúng theo từng API nguồn, không dùng “danh sách rỗng” làm tiêu chuẩn chung.
- [ ] Có backoff/long polling, heartbeat, retry budget, timeout, giới hạn tài nguyên và shutdown.
- [ ] Đã xác định thời điểm lưu checkpoint sau khi ghi/commit đầu ra; replay không tạo mất/trùng dữ liệu ngoài hợp đồng.
- [ ] Có trạng thái batch hoàn thành rỗng hợp lệ, hoàn thành có dữ liệu, thất bại và chưa hoàn tất.
- [ ] Có quy tắc riêng cho cửa sổ, watermark, idle partition và late event với streaming.
- [ ] Có metric, log và kịch bản kiểm thử để phân biệt nguồn không có dữ liệu, nguồn gián đoạn và pipeline bị nghẽn.
- [ ] Đã đối soát đầu vào/đầu ra khi filter, join, aggregate và khi worker restart.

**Ghi nhớ:** **EOF** chỉ được công nhận khi nguồn phát tín hiệu hoàn tất đáng tin theo phạm vi đọc; **gián đoạn** cần khôi phục hoặc báo lỗi có kiểm soát; **không có dữ liệu** thường là trạng thái hợp lệ cần tiếp tục theo dõi. Phân biệt ba trường hợp ngay tại lớp đọc giúp pipeline DATA_PROCESSING bảo toàn kết quả, xử lý đúng batch và streaming, duy trì tính nhất quán khi chạy phân tán và tránh tiêu tốn tài nguyên không cần thiết.
