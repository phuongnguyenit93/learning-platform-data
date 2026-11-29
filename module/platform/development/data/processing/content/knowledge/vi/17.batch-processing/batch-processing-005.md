# Chọn kích thước khối và ranh giới giao dịch

> **Chương:** Xử lý theo lô  
> **Module:** DATA_PROCESSING  
> **Mục tiêu:** Chọn kích thước khối xử lý (*chunk*) dựa trên chi phí, bộ nhớ, giới hạn cơ sở dữ liệu và yêu cầu phục hồi; xác định ranh giới giao dịch (*transaction boundary*) tương ứng với dữ liệu đầu ra và vị trí tiến độ; dùng Java Collections và Stream API để thực hiện chuẩn hóa, lọc, dedup, nhóm và tổng hợp theo lô mà không bỏ sót hoặc tính lặp dữ liệu.

Một pipeline nạp 120.000 giao dịch thanh toán có thể thực hiện **một giao dịch cho mỗi bản ghi**, **một giao dịch cho mỗi 500 bản ghi**, hoặc **một giao dịch cho toàn bộ tệp**. Kết quả nghiệp vụ kỳ vọng có thể giống nhau, nhưng tốc độ, dung lượng bộ nhớ, thời gian giữ khóa, chi phí rollback và lượng công việc phải chạy lại sau lỗi rất khác nhau.

Hai lựa chọn cần được thiết kế cùng nhau nhưng **không phải một khái niệm**:

- **Kích thước khối:** Có bao nhiêu bản ghi/bao nhiêu byte/bao lâu được gom cho một đợt tính toán hoặc ghi dữ liệu?
- **Ranh giới giao dịch:** Chính xác những thay đổi nào phải cùng thành công hoặc cùng thất bại, và khi nào nguồn có thể được xác nhận là đã xử lý an toàn?

Một chunk 500 bản ghi có thể được ghi bằng **một transaction**, **nhiều transaction**, hoặc ghi vào một sink không có transaction truyền thống. Vì vậy, không thể kết luận “chunkSize=500” có nghĩa toàn bộ 500 bản ghi đã được commit nguyên tử.

## 1. Phân biệt chunk, batch, transaction, checkpoint và commit

| Thuật ngữ | Định nghĩa trong pipeline | Ví dụ |
| --- | --- | --- |
| Batch/job | Tập đầu vào hữu hạn có phạm vi xác định | Tệp thanh toán của ngày 29/11 |
| Chunk | Phần nhỏ được đưa vào xử lý theo một lần hoặc nhóm việc | 500 dòng, tối đa 8 MiB |
| Transaction | Đơn vị thay đổi bền vững cùng commit hoặc rollback trong hệ có giao dịch | Ghi output + ghi cursor trong một DB transaction |
| Checkpoint | Ảnh chụp nhất quán của state và tiến độ để phục hồi | State aggregation và next source offset |
| Source cursor | Vị trí dữ liệu đã xử lý theo semantics nguồn | Tệp + nextRowIndex, hoặc topic + partition + nextOffset |
| Publish boundary | Lúc một revision dữ liệu được coi là sẵn sàng cho người dùng | Chuyển con trỏ report từ R3 sang R4 |
| Idempotency key | Khóa nhận diện một tác động logic để retry không gây thêm hiệu lực | (inputSnapshot, chunkId) hoặc (revision, eventId) |

**Chunk** chủ yếu quyết định cách giới hạn công việc/tài nguyên; **transaction** quyết định tính nguyên tử của các thay đổi; **checkpoint/cursor** quyết định có thể tiếp tục từ đâu; **publish** quyết định khi nào kết quả được nhìn thấy bên ngoài.

Ví dụ job có 100 chunk, mỗi chunk ghi thành công vào staging riêng. Điều đó chưa có nghĩa **toàn bộ report đã publish**. Có thể cần kiểm chứng đủ cả 100 chunk rồi mới chuyển report sang revision mới.

## 2. Vì sao không chọn chunk quá nhỏ hoặc quá lớn?

| Kích thước | Ưu điểm | Rủi ro |
| --- | --- | --- |
| Mỗi bản ghi một transaction | Ranh giới lỗi rất nhỏ; rollback ít công việc | Rất nhiều commit, round trip và chi phí điều phối |
| Chunk nhỏ | Memory/lock time dễ giới hạn; lỗi ảnh hưởng ít dòng | Overhead commit, network, scheduler tăng |
| Chunk trung bình | Cân bằng overhead và chi phí hồi phục | Cần đo theo phân phối kích thước và thời gian thực |
| Chunk rất lớn | Có thể tận dụng bulk operation, giảm số commit | Tăng RAM, lock duration, transaction log, rollback/retry, timeout |
| Toàn bộ batch trong một transaction | Có thể nguyên tử ở phạm vi một DB nếu được hỗ trợ | Khó mở rộng, nguy cơ khóa lâu và transaction vượt giới hạn |

Không có một kích thước tối ưu chung như “cứ 1.000 dòng” cho mọi hệ. Một dòng CSV 200 byte và một JSON chứa ảnh lớn 5 MiB không thể dùng cùng giới hạn số dòng mà bỏ qua bộ nhớ.

**Kích thước khối thực tế nên xét đồng thời:** số bản ghi, tổng byte, thời gian xử lý, giới hạn câu lệnh SQL, khả năng chịu tải của sink, lượng state, số chunk xử lý song song và chi phí rollback.

## 3. Mô hình chi phí để chọn điểm khởi đầu

Giả sử một lô gồm \(N\) dòng, mỗi dòng cần \(t_r\) giây xử lý, mỗi lần commit tốn khoảng \(t_c\) giây chi phí cố định, và mỗi chunk có \(B\) dòng.

Một mô hình tuần tự đơn giản:

\[
T(B) \approx N \times t_r + \left\lceil\frac{N}{B}\right\rceil t_c.
\]

Mô hình này **chỉ** là điểm khởi đầu. Nó chưa phản ánh throughput sink thay đổi theo kích thước batch, lock contention, garbage collection, retry, serialization, network, concurrent workers và thời gian commit tăng theo lượng ghi.

### Ví dụ đo chi phí lý tưởng hóa

Giả sử:

- \(N=120.000\) dòng.
- \(t_r=0,4\ \text{ms/dòng}\).
- \(t_c=20\ \text{ms/commit}\).
- Mỗi dòng sau parse có footprint tạm 16 KiB.
- Công việc chạy tuần tự, không có lỗi và chưa xét chi phí bộ nhớ phụ trợ.

| Chunk B | Số commit | Thời gian tính | Overhead commit | Tổng lý tưởng | Dữ liệu tạm mỗi chunk |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 50 | 2.400 | 48,0 s | 48,0 s | 96,0 s | ~0,78 MiB |
| 500 | 240 | 48,0 s | 4,8 s | 52,8 s | ~7,81 MiB |
| 2.000 | 60 | 48,0 s | 1,2 s | 49,2 s | ~31,25 MiB |
| 10.000 | 12 | 48,0 s | 0,24 s | 48,24 s | ~156,25 MiB |

Các con số trên cho thấy khi chunk lớn hơn, overhead cố định giảm, nhưng **lợi ích biên giảm dần**: từ 500 lên 2.000 chỉ tiết kiệm 3,6 s trong mô hình, đổi lại vùng dữ liệu tạm tăng gấp bốn.

Mô hình thực tế có thể **đảo ngược kết luận** nếu transaction quá lớn gây timeout, flush/GC, lock wait hoặc fail khiến phải xử lý lại hàng nghìn dòng.

### Chọn một giới hạn bộ nhớ có kiểm chứng

Nếu ngân sách dành riêng cho các chunk đang xử lý là **20 MiB**, mỗi dòng trung bình 16 KiB và có **hai chunk đồng thời**, thì giới hạn dựa trên dung lượng trung bình xấp xỉ:

\[
B \leq \left\lfloor
\frac{20\times1024}{2\times16}
\right\rfloor=640\text{ dòng}.
\]

Chunk 500 dòng dùng khoảng 15,63 MiB cho **hai buffer**, dưới ngân sách giả định; chunk 2.000 dòng vượt xa. Tuy nhiên đây chỉ là ước lượng theo **trung bình**, chưa tính Map/HashMap, JSON decoder, object overhead, JDBC driver, transaction log, skew và bản ghi ngoại cỡ. Thực tế cần thêm headroom và giới hạn theo byte, không chỉ theo row count.

**Kết luận thực dụng:** Dùng phép tính làm điểm khởi đầu, sau đó benchmark nhiều kích thước trên dữ liệu đại diện; chọn giá trị nằm trong vùng ổn định thay vì luôn chọn giá trị nhanh nhất trong một lần chạy.

## 4. Ranh giới giao dịch được quyết định bởi bất biến dữ liệu

Một transaction nên bao trùm những thay đổi **không được tồn tại riêng lẻ** theo hợp đồng nghiệp vụ.

Ví dụ hệ nhận chunk thanh toán cần:

1. Ghi hoặc cập nhật bản ghi chuẩn hóa theo eventId.
2. Ghi quyết định DUPLICATE/INVALID cho những dòng không được áp.
3. Cập nhật aggregate hoặc staging liên quan, nếu thiết kế dùng cập nhật trực tiếp.
4. Ghi rằng chunk/cursor nguồn đã được xử lý an toàn.
5. Đảm bảo mọi phần cần thiết của cùng **ranh giới commit** được ghi thành công.

Nếu bước 4 commit trước bước 1, crash có thể khiến hệ thống **bỏ qua thanh toán chưa được lưu**. Nếu bước 1 commit nhưng bước 4 chưa, bản tin sẽ đến lại và có thể bị tính hai lần nếu không idempotent.

Một cấu hình mạnh khi source progress và kết quả cùng lưu trong **một relational database**:

~~~text
BEGIN TRANSACTION
  upsert accepted events by stable event key
  write quarantine/decisions with stable row keys
  update affected aggregates or staging rows
  record processed chunk / next input cursor
COMMIT
~~~

Đây là **sơ đồ logic**, không phải cú pháp SQL cụ thể cho mọi database. Nếu source là broker và sink là database khác, không thể mặc nhiên đưa cả offset broker vào transaction DB và coi chúng nguyên tử. Khi đó cần idempotent writes, outbox/inbox, transactional integration phù hợp hoặc quy trình checkpoint/commit do framework hỗ trợ.

### Ba câu hỏi kiểm tra ranh giới transaction

- Nếu crash ngay **trước** COMMIT, có phải mọi tác động của chunk đều chưa xuất hiện không?
- Nếu crash ngay **sau** COMMIT nhưng chưa nhận ACK, retry có tạo thêm tác động hay không?
- Nếu sink bên ngoài thất bại sau khi DB COMMIT, có cách nào giao lại tác động mà không mất/nhân bản không?

Một thiết kế không trả lời được cả ba câu hỏi chưa có giao thức phục hồi hoàn chỉnh.

## 5. Transaction theo chunk không đồng nghĩa transaction cho cả batch

Với 100 chunk, có thể chọn:

**Phương án A — Commit từng chunk rồi publish từng phần.** Phù hợp output cho phép quan sát trạng thái tiến dần hoặc có version/provisional. Nhược điểm: consumer có thể thấy báo cáo chưa đủ nếu không phân biệt đã chốt hay chưa.

**Phương án B — Commit từng chunk vào staging, sau đó publish một revision sau validation.** Phù hợp báo cáo phải nhất quán ở mức toàn bộ batch. Đầu ra staging được lưu bền vững từng phần để không cần chạy lại toàn bộ, nhưng người dùng vẫn thấy phiên bản cũ đến khi đủ điều kiện công bố.

**Phương án C — Một transaction duy nhất cho toàn bộ batch.** Chỉ phù hợp khi khối lượng, DB và contention cho phép. Nếu batch lớn, rollback/retry và log dài khiến lựa chọn này kém an toàn.

~~~mermaid
flowchart TD
    A["Immutable input snapshot"] --> B["Split into bounded chunks"]
    B --> C["Process chunk"]
    C --> D["Transaction: output + progress"]
    D --> E["Staging revision"]
    E --> F{"Đủ chunks và validation PASS?"}
    F -- "Không" --> G["Retry / quarantine / stop"]
    F -- "Có" --> H["Publish revision atomically"]
~~~

**Tính nguyên tử có phạm vi:** Một transaction của chunk không tự bao trùm việc publish toàn bộ job. Ngược lại, atomic swap con trỏ report không bảo đảm các chunk staging bên dưới đã đầy đủ nếu không có quality gate.

## 6. Chọn chunk theo bản ghi, byte, thời gian hay khóa?

| Chính sách chia chunk | Ví dụ | Phù hợp | Điều phải chú ý |
| --- | --- | --- | --- |
| Số bản ghi | Tối đa 500 rows | Bản ghi tương đối đồng đều | Bản ghi lớn bất thường |
| Dung lượng | Tối đa 8 MiB canonical data | JSON có kích thước dao động | Chi phí object/driver có thể lớn hơn bytes |
| Thời gian | Chốt sau tối đa 1 giây | Micro-batch latency-sensitive | Kích thước biến động theo tải |
| Kết hợp các giới hạn | 500 rows **hoặc** 8 MiB **hoặc** 1 giây | Hệ vận hành thật | Cần chính sách flush khi nguồn rỗng |
| Theo khóa nghiệp vụ | Giữ mọi dòng cùng orderId trong đơn vị xử lý | Cần tính toàn bộ một aggregate | Hot key/đơn lớn vượt giới hạn |
| Theo partition và khoảng nguồn | (partition, startOffset, endOffset) | Checkpoint/replay theo vị trí | Chia/chuyển partition phải giữ thứ tự và ownership |

**Mỗi chunk không nhất thiết phải có cùng số dòng.** Chunk cuối có thể chỉ có 1 dòng. Một dòng quá lớn có thể vượt giới hạn byte; cần chính sách riêng (stream decode, reject/quarantine, lưu tham chiếu), không bỏ qua âm thầm hoặc buộc máy giữ toàn payload.

### Chunk không được cắt ngang một đơn vị nguyên tử của nghiệp vụ

Nếu một order có header và 20 order lines, quy tắc “500 rows per chunk” có thể đặt header vào chunk 1 và một nửa lines vào chunk 2. Nếu mỗi chunk được publish độc lập như **order hoàn tất**, dữ liệu có thể xuất hiện thiếu dòng.

Cách xử lý tùy mô hình:

- Gom và ghi theo **orderId** nếu toàn bộ order phải nguyên tử và không quá lớn.
- Ghi từng line có idempotency vào staging, chỉ **đánh dấu order hoàn chỉnh** khi đủ lines theo manifest/count.
- Dùng transaction hoặc commit marker ở mức aggregate khi ranh giới nghiệp vụ đòi hỏi.
- Nếu một key quá lớn, chia thành các chunk phụ nhưng giữ một **finalization barrier** cho đơn vị nghiệp vụ.

Không chọn đơn vị chunk chỉ từ hiệu năng nếu nó xung đột với yêu cầu nhất quán của output.

## 7. Phân biệt “đã đọc”, “đã xử lý”, “đã commit” và “đã công bố”

Với nguồn file 10 dòng, một job có thể đang ở những vị trí:

~~~text
nextReadIndex = 10
nextProcessedIndex = 9
nextDurablyCommittedIndex = 6
publishedRevision = R2
stagingRevision = R3
~~~

Điều đó có nghĩa có thể đã đọc tới hết nguồn, nhưng chỉ có thể **khôi phục an toàn từ index 6** nếu snapshot/state và sink của các bước sau chưa commit. “Đã đọc hết” không được tự suy thành “batch đã hoàn thành”.

Với log phân vùng, cần lưu vị trí theo từng (topic, partition); **offset 100 của partition A không so sánh với offset 80 của partition B**. Một số API hiển thị last processed offset, một số dùng next offset; phải định nghĩa và dùng nhất quán.

Với file, lưu kèm **input snapshot ID/checksum**. Nếu file bị ghi đè giữa hai lần chạy, cursor dòng 500 có thể không còn trỏ tới bản ghi cũ; resume theo số dòng mà không kiểm tra snapshot có thể bỏ sót hoặc lặp dữ liệu.

Một bộ metadata chunk nên có:

~~~text
inputSnapshotId
batchId
chunkId
sourceRangeStartInclusive
sourceRangeEndExclusive
ruleVersion
schemaVersion
referenceSnapshotId
attemptId
transactionCommitId
status: PLANNED / STAGED / COMMITTED / VALIDATED
outputRevision
~~~

**attemptId** thay đổi khi retry; **chunkId** và ranh giới nguồn giữ nguyên cho cùng công việc logic. Đừng dùng attemptId làm khóa output duy nhất nếu mục tiêu là tránh ghi hai lần khi retry.

## 8. Thiết kế đơn vị xử lý có thể retry

Một chunk nên được xác định bằng **phạm vi nguồn bất biến** và **phiên bản xử lý**, không phải bằng thời điểm worker bắt đầu:

\[
\mathrm{ChunkKey}=(\mathrm{snapshotId},\mathrm{start},\mathrm{end},\mathrm{ruleVersion}).
\]

Trong đó khoảng nguồn là **[start, end)**, lấy start nhưng không lấy end. Ví dụ chunk đầu có index 0–2 là [0,3); chunk tiếp theo [3,6). Ranh giới này tránh để một dòng nằm trong cả hai chunk.

### Các yêu cầu tối thiểu

1. **Stable identity:** Chunk có key nhất quán qua mọi lần retry.
2. **Deterministic input:** Cùng key trỏ tới cùng snapshot/phạm vi nguồn.
3. **Idempotent effect:** Một chunk được commit hai lần về mặt attempt vẫn chỉ có một tác động logic.
4. **Durable decision:** Các dòng được chấp nhận, lọc hợp lệ, trùng và invalid đều có kết quả xử lý có thể truy vết.
5. **Consistent progress:** Vị trí resume chỉ tiến khi các tác động bắt buộc đã bền vững.
6. **Observable status:** Có số liệu để biết chunk mới lên kế hoạch, đang chạy, đã ghi staging, đã commit hay lỗi.
7. **Recovery policy:** Khi lỗi giữa chunk, hoặc rollback toàn phần, hoặc có cơ chế xác định chính xác phần đã commit.

Nếu mỗi chunk thực hiện nhiều transaction nhỏ, một cờ **chunkDone=true** chỉ được ghi sau khi chứng minh toàn bộ sub-transactions đã thành công. Khi retry, phải biết sub-unit nào đã commit, hoặc phải làm lại an toàn bằng upsert/idempotency.

## 9. Fixture để kiểm chứng ranh giới chunk

Xét nguồn đã được đóng băng gồm **10 dòng**, xử lý theo thứ tự, với chunk size **3**. Trong bài, một eventId chỉ duy nhất ở phạm vi nguồn này; sản phẩm A/B; số tiền USD. Chỉ cộng tiền những sự kiện **PAID** hợp lệ và duy nhất.

| Row | eventId | product | amountText | status | Phân loại |
| ---: | --- | --- | --- | --- | --- |
| 1 | E01 | A | 100.00 | PAID | ACCEPT |
| 2 | E02 | B | 40.00 | PAID | ACCEPT |
| 3 | E03 | A | 80.00 | PENDING | FILTER |
| 4 | E04 | A | 50.00 | PAID | ACCEPT |
| 5 | E02 | B | 40.00 | PAID | DUPLICATE |
| 6 | E05 | B | 30.00 | PAID | ACCEPT |
| 7 | E06 | A | abc | PAID | INVALID |
| 8 | E07 | A | 20.00 | PAID | ACCEPT |
| 9 | E08 | B | 60.00 | PAID | ACCEPT |
| 10 | E09 | A | 10.00 | PAID | ACCEPT |

Các chunk theo **index bắt đầu từ 0**:

| chunkId | Khoảng nguồn [start,end) | Rows con người đọc | Kết quả |
| --- | --- | --- | --- |
| C0 | [0,3) | 1, 2, 3 | 2 ACCEPT, 1 FILTER |
| C1 | [3,6) | 4, 5, 6 | 2 ACCEPT, 1 DUPLICATE |
| C2 | [6,9) | 7, 8, 9 | 2 ACCEPT, 1 INVALID |
| C3 | [9,10) | 10 | 1 ACCEPT |

**Đối soát:** 10 raw = 7 ACCEPT + 1 FILTER + 1 DUPLICATE + 1 INVALID.

Tổng tiền từ dòng ACCEPT:

\[
\mathrm{total}(A)=100+50+20+10=180{,}00\ \mathrm{USD}.
\]

\[
\mathrm{total}(B)=40+30+60=130{,}00\ \mathrm{USD}.
\]

\[
\mathrm{grandTotal}=310{,}00\ \mathrm{USD}.
\]

Dòng E02 ở chunk C1 là replay của E02 ở C0. Nếu state dedup chỉ được khởi tạo lại ở **mỗi chunk**, bản E02 trong C1 sẽ bị tính hai lần, tăng B thành 170.00 và grand total thành 350.00. Do đó **ranh giới chunk không mặc nhiên là ranh giới tính duy nhất của event**.

Dòng invalid E06 phải được ghi nhận trong một nhánh quarantine có khóa nguồn, nhưng vẫn có thể được coi là **đã giải quyết theo policy** khi chunk C2 commit thành công. Nó không được cộng vào doanh thu.

## 10. Java 17: Mô phỏng commit chunk và khôi phục sau crash

Ví dụ dùng ba cấu trúc Java Collections:

- **seen**: Map eventId → nội dung canonical đã chấp nhận theo schema; chặn replay giữa các chunk.
- **totals**: Map productId → tổng tiền PAID đang được materialize.
- **quarantine**: Danh sách tham chiếu dòng invalid, để đối soát; production nên là bảng hoặc queue bền vững.
- **nextIndex**: Ranh giới tiếp tục đọc snapshot theo [start,end).

Chương trình tạo **một trạng thái mới** từ bản đã commit, sau đó chỉ thay tham chiếu trạng thái khi hoàn thành xử lý chunk. Đây là **mô phỏng nguyên tử trong RAM**, không phải giao dịch cơ sở dữ liệu hoặc checkpoint bền vững. Nó minh họa lý do cần gắn các thay đổi vào **cùng ranh giới commit**.

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.*;
import java.util.stream.Stream;

public class BatchChunkBoundaryDemo {
    enum Status { PAID, PENDING }

    record RawRow(
        int rowNumber, String eventId, String productId,
        String amountText, String statusText
    ) {}

    record Payment(
        String eventId, String productId,
        BigDecimal amount, Status status
    ) {}

    record State(
        Map<String, Payment> seen,
        Map<String, BigDecimal> totals,
        List<String> quarantine,
        int nextIndex,
        long accepted, long filtered,
        long invalid, long replay
    ) {
        State {
            seen = Map.copyOf(seen);
            totals = Map.copyOf(totals);
            quarantine = List.copyOf(quarantine);
        }

        static State empty() {
            return new State(
                Map.of(), Map.of(), List.of(),
                0, 0, 0, 0, 0
            );
        }
    }

    static String required(String text) {
        if (text == null || text.isBlank()) {
            throw new IllegalArgumentException("Missing field");
        }
        return text.trim();
    }

    static Payment normalize(RawRow raw) {
        String id = required(raw.eventId());
        String product = required(raw.productId());
        if (!Set.of("A", "B").contains(product)) {
            throw new IllegalArgumentException("Unknown product");
        }

        BigDecimal amount = new BigDecimal(
            required(raw.amountText())
        ).setScale(2, RoundingMode.UNNECESSARY);
        if (amount.signum() <= 0) {
            throw new IllegalArgumentException("Invalid amount");
        }

        Status status = Status.valueOf(
            required(raw.statusText())
                .toUpperCase(Locale.ROOT)
        );
        return new Payment(id, product, amount, status);
    }

    static final class Engine {
        private State committed = State.empty();

        State current() {
            return committed;
        }

        void processChunk(
                List<RawRow> input,
                int chunkSize,
                boolean crashBeforeCommit) {
            if (chunkSize <= 0) {
                throw new IllegalArgumentException("chunkSize <= 0");
            }
            int start = committed.nextIndex();
            if (start >= input.size()) {
                return;
            }
            int end = Math.min(input.size(), start + chunkSize);

            // Xây bản copy, chưa thay đổi trạng thái committed.
            Map<String, Payment> seen =
                new LinkedHashMap<>(committed.seen());
            Map<String, BigDecimal> totals =
                new HashMap<>(committed.totals());
            List<String> quarantine =
                new ArrayList<>(committed.quarantine());

            long accepted = committed.accepted();
            long filtered = committed.filtered();
            long invalid = committed.invalid();
            long replay = committed.replay();

            for (int i = start; i < end; i++) {
                RawRow raw = input.get(i);
                Payment payment;
                try {
                    payment = normalize(raw);
                } catch (IllegalArgumentException
                         | ArithmeticException ex) {
                    // Ví dụ chỉ lưu tham chiếu row và reason hữu hạn.
                    quarantine.add(
                        "row " + raw.rowNumber() + ":INVALID_INPUT"
                    );
                    invalid++;
                    continue;
                }

                Payment first = seen.putIfAbsent(
                    payment.eventId(), payment
                );
                if (first != null) {
                    if (!first.equals(payment)) {
                        throw new IllegalStateException(
                            "CONFLICT_EVENT_ID: "
                            + payment.eventId()
                        );
                    }
                    replay++;
                    continue;
                }

                if (payment.status() == Status.PENDING) {
                    filtered++;
                } else {
                    accepted++;
                    totals.merge(
                        payment.productId(),
                        payment.amount(),
                        BigDecimal::add
                    );
                }
            }

            State candidate = new State(
                seen, totals, quarantine, end,
                accepted, filtered, invalid, replay
            );

            // Giả lập crash sau khi tính nhưng trước khi commit.
            if (crashBeforeCommit) {
                throw new IllegalStateException(
                    "SIMULATED_CRASH_BEFORE_COMMIT"
                );
            }

            // Chỉ lúc này mới coi toàn bộ chunk đã commit
            // trong mô hình RAM: state + cursor cùng thay.
            committed = candidate;
        }
    }

    static RawRow row(
        int num, String id, String product,
        String amount, String status
    ) {
        return new RawRow(num, id, product, amount, status);
    }

    public static void main(String[] args) {
        List<RawRow> input = List.of(
            row(1, "E01", "A", "100.00", "PAID"),
            row(2, "E02", "B", "40.00", "PAID"),
            row(3, "E03", "A", "80.00", "PENDING"),
            row(4, "E04", "A", "50.00", "PAID"),
            row(5, "E02", "B", "40.00", "PAID"),
            row(6, "E05", "B", "30.00", "PAID"),
            row(7, "E06", "A", "abc", "PAID"),
            row(8, "E07", "A", "20.00", "PAID"),
            row(9, "E08", "B", "60.00", "PAID"),
            row(10, "E09", "A", "10.00", "PAID")
        );

        int chunkSize = 3;

        // Đường chạy liên tục làm kết quả tham chiếu.
        Engine baseline = new Engine();
        while (baseline.current().nextIndex() < input.size()) {
            baseline.processChunk(input, chunkSize, false);
        }

        // Đường có crash ngay trước commit chunk C1.
        Engine recovering = new Engine();
        recovering.processChunk(input, chunkSize, false);
        State checkpoint = recovering.current();

        boolean crashObserved = false;
        try {
            recovering.processChunk(input, chunkSize, true);
        } catch (IllegalStateException ex) {
            if (!"SIMULATED_CRASH_BEFORE_COMMIT".equals(
                    ex.getMessage())) {
                throw ex;
            }
            crashObserved = true;
        }

        if (!crashObserved
                || !checkpoint.equals(recovering.current())) {
            throw new AssertionError(
                "Crash leaked uncommitted state"
            );
        }

        // Retry cùng chunk C1 rồi hoàn tất các chunk sau.
        while (recovering.current().nextIndex() < input.size()) {
            recovering.processChunk(input, chunkSize, false);
        }

        State end = recovering.current();
        if (!baseline.current().equals(end)) {
            throw new AssertionError(
                "Recovery state differs from baseline"
            );
        }

        // Stream API tổng hợp từ snapshot đã commit.
        long classified = Stream.of(
            end.accepted(), end.filtered(),
            end.invalid(), end.replay()
        ).mapToLong(Long::longValue).sum();

        BigDecimal grandTotal = end.totals().values().stream()
            .reduce(BigDecimal.ZERO, BigDecimal::add);

        if (classified != input.size()
                || end.accepted() != 7
                || end.filtered() != 1
                || end.invalid() != 1
                || end.replay() != 1
                || grandTotal.compareTo(
                    new BigDecimal("310.00")
                ) != 0) {
            throw new AssertionError(
                "Accounting invariant failed"
            );
        }

        System.out.println("raw=" + input.size());
        System.out.println(
            "accepted=" + end.accepted()
            + ", filtered=" + end.filtered()
            + ", invalid=" + end.invalid()
            + ", replay=" + end.replay()
        );
        System.out.println(
            "totals=" + new TreeMap<>(end.totals())
        );
        System.out.println("grandTotal=" + grandTotal);
        System.out.println("nextIndex=" + end.nextIndex());
        System.out.println(
            "quarantine=" + end.quarantine()
        );
        System.out.println("recoveryMatches=true");
    }
}
~~~

Đầu ra chính được kỳ vọng:

~~~text
raw=10
accepted=7, filtered=1, invalid=1, replay=1
totals={A=180.00, B=130.00}
grandTotal=310.00
nextIndex=10
quarantine=[row 7:INVALID_INPUT]
recoveryMatches=true
~~~

### Tại sao ví dụ dùng vòng lặp và bản sao trạng thái?

- **Vòng lặp tuần tự:** Phải giữ thứ tự dòng/offset của nguồn và state dedup. Không dùng parallelStream với một HashMap chung không đồng bộ để cập nhật seen và nextIndex.
- **Tạo candidate trước khi commit:** Tất cả kết quả chunk chỉ trở thành committed khi candidate đã đầy đủ. Crash trước đó không làm cursor nhảy hoặc tổng tăng.
- **State dedup xuyên chunk:** Replay E02 ở C1 được phát hiện nhờ seen từ C0, không cộng thêm 40.00.
- **Các dòng invalid/filtered vẫn được tính trong tiến độ:** Chúng có quyết định riêng theo policy; không bị bỏ không dấu vết.
- **Stream API sau commit:** Phù hợp để kiểm tra bất biến và tính tổng từ một snapshot ổn định.
- **So baseline và recovery:** Cùng snapshot đầu vào, retry chunk bị lỗi phải tạo cùng trạng thái cuối.

**Hạn chế chủ động:** Sao chép toàn bộ Map ở mỗi chunk tốn CPU/RAM, chỉ để mô phỏng tính nguyên tử. Một hệ thật nên dùng transaction database hoặc state store/checkpoint có bảo đảm phù hợp; không nên sao chép toàn bộ state lịch sử mỗi lần. Tên trạng thái committed trong ví dụ chỉ biểu diễn **cam kết trong RAM**, không bao gồm fsync, broker acknowledgment hoặc một sink ngoài. Đồng thời, bắt lỗi dữ liệu dự kiến không đồng nghĩa bắt mọi lỗi hệ thống và tự đánh dấu INVALID.

## 11. Từ Java demo sang transaction của cơ sở dữ liệu

Với hệ relational DB, một thiết kế có thể có các bảng logic:

~~~text
input_decisions:
  primary key (input_snapshot_id, source_row_key)
  event_id, route, reason, algorithm_version

seen_events:
  primary key (source_namespace, event_id)
  canonical_payload_reference, first_seen_at

payment_aggregates:
  primary key (output_revision, product_id)
  total_amount

processed_chunks:
  primary key (input_snapshot_id, rule_version, chunk_id)
  start_index, end_index, status, committed_at
~~~

Với một DB hỗ trợ transaction, có thể thực hiện những bước sau **trong một transaction của chunk**:

~~~sql
BEGIN;

-- Kiểm tra/khóa chunk key để tránh hai worker cùng commit.
-- Ghi quyết định từng source row bằng khóa duy nhất.
-- Ghi tác động nghiệp vụ theo event identity bằng upsert hợp lệ.
-- Điều chỉnh aggregate từ những sự kiện mới đã xác nhận.
-- Ghi processed_chunks với end_index đã commit.

COMMIT;
~~~

Đây là pseudocode SQL; cú pháp idempotent upsert, row locks, isolation level và cách xử lý xung đột phụ thuộc engine. **Điều quan trọng là ràng buộc duy nhất và ranh giới transaction**, không phải tên bảng.

### Race khi có hai worker

Hai worker có thể cùng xử lý chunk C1 do lease hết hạn hoặc retry song song:

1. Worker A đọc thấy C1 chưa commit.
2. Worker B cũng đọc thấy C1 chưa commit.
3. Cả hai đều định tăng aggregate.

Nếu chỉ kiểm tra một cờ bằng SELECT rồi UPDATE không có khóa/giao dịch phù hợp, có thể **double count**. Cần dùng unique constraint/chunk ownership/fencing hoặc biến đổi tính phí thành upsert trên key logic; không dựa vào “chắc chắn scheduler chỉ chạy một worker”.

### Giới hạn của transaction isolation

Ngay cả khi từng chunk commit nguyên tử, nếu hai chunk của cùng một aggregate được cập nhật song song, có thể gặp lost update hoặc write skew tùy database và isolation level. Hãy dùng atomic update có khóa, version/optimistic locking, serialization theo key hoặc rebuild aggregate từ bảng fact đã commit.

**Không tự coi READ COMMITTED đủ cho mọi phép đọc–sửa–ghi.** Cần kiểm chứng đặc điểm engine và các race thực tế.

## 12. Khi nguồn và nơi nhận không cùng transaction

Một trường hợp phổ biến: nguồn là message broker, sink là database. Có thể xảy ra lỗi ở mọi vị trí:

| Trạng thái DB | Trạng thái ack source | Điều xảy ra khi crash |
| --- | --- | --- |
| Chưa commit | Chưa ack | Retry, thường có thể xử lý lại |
| Đã commit | Chưa ack | Nhận lại bản tin; cần idempotent sink |
| Chưa commit | Đã ack | **Nguy cơ mất dữ liệu** |
| Đã commit | Đã ack | Đúng nếu các tác động cần thiết đã được bảo đảm |

Vì vậy, một lựa chọn thực tế trong cơ chế **at-least-once delivery** là ghi DB idempotent trước, rồi ack source sau. Khi ack thất bại, bản tin được xử lý lại nhưng unique constraint, state version hoặc output idempotency key ngăn tác động lặp.

Đây không phải bảo đảm exactly-once end-to-end tự động: phần external API, gửi email, ghi file hoặc cập nhật nhiều database cần cơ chế bổ sung.

### Outbox cho tác động ra hệ thống khác

Nếu chunk ghi vào DB và cần gửi notification/event downstream, có thể dùng **transactional outbox**:

~~~text
BEGIN DB TRANSACTION
  write payment decision/state
  write outbox row with stable idempotency key
  write committed progress/chunk record
COMMIT

separate publisher:
  read outbox rows
  send downstream (may retry)
  mark delivery status after confirmed delivery
~~~

Outbox ngăn trường hợp nghiệp vụ đã commit nhưng thông điệp cần gửi biến mất vì crash ngay sau commit. Tuy nhiên publisher có thể gửi trùng nếu crash sau khi gửi thành công nhưng trước khi đánh dấu đã gửi; consumer downstream vẫn cần idempotency.

**Không đưa mọi HTTP call vào một transaction DB mở lâu** rồi hy vọng có tính nguyên tử xuyên nhiều hệ. Network timeout không xác định chắc phía ngoài đã thực hiện tác động hay chưa. Giao thức idempotency theo operationId và outbox giúp xử lý trạng thái mơ hồ này.

## 13. Chunk chạy song song: Không được nhảy cursor qua lỗ hổng

Một job batch có thể chia source snapshot thành các phạm vi không giao nhau:

~~~text
C0 = [0,100)
C1 = [100,200)
C2 = [200,300)
C3 = [300,400)
~~~

Bốn worker có thể chạy đồng thời. Giả sử C0, C2 và C3 đã commit nhưng C1 vẫn lỗi. Nếu chỉ lấy **max committed end = 400** làm cursor tiếp theo, restart từ 400 sẽ **bỏ sót [100,200)**.

Thay vào đó, lưu trạng thái commit riêng của các chunk:

| Chunk | Status | Vị trí |
| --- | --- | --- |
| C0 | COMMITTED | [0,100) |
| C1 | FAILED/RETRY | [100,200) |
| C2 | COMMITTED | [200,300) |
| C3 | COMMITTED | [300,400) |

**Contiguous commit frontier** của snapshot này mới là **100**, vì chỉ [0,100) chắc chắn đã hoàn tất liên tiếp từ đầu. Các chunk C2/C3 đã commit có thể được ghi nhận trong bảng task để không phải chạy lại, nhưng không được kết luận cả dải [0,400) đã xong.

### Hai lựa chọn kiểm soát tiến độ

**Giữ tập committed ranges:** Có bảng chunk status bền vững và khi resume chỉ chạy những phạm vi chưa hoàn tất. Frontier tiến qua những chunk liền kề đã commit.

**Phân vùng theo nguồn:** Mỗi partition giữ thứ tự đọc và next offset riêng, trong khi một hay nhiều worker có thể xử lý các partition khác nhau. Nếu cần processing/out-of-order nội bộ partition, checkpoint phải có đủ state để biểu diễn các khoảng chưa hoàn tất.

Cả hai cách đều cần chính sách ownership/fencing để tránh worker đã mất lease ghi bản kết quả cũ.

### Nhất quán khi một chunk tạo nhiều hàng

Một chunk có thể chứa sự kiện thuộc A và B, và mỗi sự kiện có thể sinh nhiều dòng sau JOIN. Chunk được xem là COMMITTED chỉ khi tất cả **tác động bắt buộc** theo hợp đồng đã được xác nhận bền vững. Nếu chỉ ghi aggregate A thành công nhưng B thất bại mà vẫn đánh dấu chunk hoàn tất, không một giá trị chunkSize nào cứu được tính đúng.

Khi không thể commit tất cả các sink trong một transaction, cần dùng **staging/commit marker, outbox hoặc revision** và xem trạng thái giao hàng của từng sink một cách riêng biệt.

## 14. Micro-batch và streaming: Ranh giới xử lý khác cửa sổ nghiệp vụ

Một hệ streaming cũng có thể gom dữ liệu thành micro-batch 500 bản ghi hoặc 1 giây để giảm overhead. Tuy nhiên:

- **Processing chunk/micro-batch:** Tập message mà worker xử lý trong một đợt theo tốc độ và tài nguyên.
- **Event-time window:** Tập sự kiện thuộc cùng khoảng thời gian nghiệp vụ, ví dụ [09:00,09:05).
- **Checkpoint interval:** Tần suất lưu state và source positions.
- **Output transaction:** Đơn vị thay đổi được commit ở sink.

Bốn ranh giới **không bắt buộc trùng nhau**.

Ví dụ một micro-batch nhận các sự kiện có eventTime 09:04, 09:06 và 09:03 do dữ liệu đến sai thứ tự. Chúng có thể thuộc **hai cửa sổ event time khác nhau** dù cùng một micro-batch xử lý.

### Watermark và late data

**Watermark** giúp runtime ước lượng tiến độ event time để chốt hoặc cập nhật cửa sổ theo policy. Nó không phải source offset và không bảo đảm mọi sự kiện đã tới.

Nếu một payment eventTime 09:04 đến khi window [09:00,09:05) đã phát provisional, pipeline có thể:

1. Chấp nhận late event trong allowed lateness, cập nhật aggregate và xuất revision.
2. Phát retraction + addition để sink điều chỉnh đúng một lần.
3. Chuyển sự kiện tới correction/backfill nếu window đã final theo policy.

Thay chunkSize từ 500 sang 1.000 không được thay đổi **cửa sổ nghiệp vụ** của payment; nó chỉ đổi cách tổ chức việc xử lý. Nếu đầu ra bị thay do chunk boundary, cần kiểm tra thuật toán aggregate, trạng thái và policy của event time.

### Dedup xuyên micro-batch

Một bản replay sau 20 phút không được coi là event mới chỉ vì nó thuộc micro-batch khác. Dedup TTL phải dựa trên khả năng retry/replay, không chỉ độ dài chunk hoặc khoảng checkpoint. Nếu TTL không còn đủ, cần idempotency ở sink hoặc quy trình rebuild có kiểm soát.

### Khi một micro-batch thất bại

Engine có thể chạy lại cả micro-batch, nhưng operator state, source progress và sink effect phải có ranh giới phục hồi nhất quán. Một sink append không idempotent có thể nhân đôi payment dù engine xử lý lại đúng. Bảo đảm của framework phải được đối chiếu với behavior cụ thể của sink và side outputs.

## 15. Đo đạc để chọn kích thước khối bằng dữ liệu thực

Các tiêu chí nên được đo trong một benchmark có thể lặp lại:

| Chỉ số | Diễn giải | Khi xấu đi |
| --- | --- | --- |
| Throughput end-to-end | Dòng hợp lệ/giây hoặc MiB/giây đã commit | Dữ liệu backlog tăng |
| p50/p95/p99 chunk latency | Thời gian một chunk từ nhận tới commit | Tail latency cao, timeout |
| Commit latency | Thời gian giao dịch bền vững | Round trip, log, lock contention |
| Peak/live heap và GC pause | Chi phí bộ nhớ của nhiều chunk đồng thời | OOM, GC kéo dài |
| Transaction log / WAL growth | Lượng log phải giữ/flush | Thiếu disk, replication lag |
| Lock wait / deadlock rate | Tắc nghẽn DB do giao dịch | Suy giảm throughput khi tăng B |
| Failed/retried chunks | Độ rủi ro và chi phí phục hồi | Phải chạy lại nhiều công việc |
| DB/API batch limits | Số parameters, packet/statement max | Request bị từ chối |
| Source lag và queue depth | Mức chậm và backpressure | SLA latency không đạt |
| Time to recover | Khôi phục sau crash và replay | Downtime dài |
| Data quality rate | Invalid/replay/conflict per chunk | Có thể làm một chunk thất bại toàn bộ |

**Không chỉ chọn theo throughput trên một lần chạy không lỗi.** Với batch có dữ liệu nhạy cảm hoặc báo cáo SLA, cần kiểm tra phục hồi và khả năng đối soát sau crash.

### Quy trình benchmark gợi ý

1. Lấy **một input snapshot bất biến**, gồm cả bản ghi nhỏ/lớn, lỗi, replay và các khóa nóng.
2. Đặt cố định số worker, cấu hình DB, network, schema/ruleVersion và cơ chế sink.
3. Thử nhiều giới hạn, ví dụ **50, 200, 500, 1.000, 2.000** dòng, thêm **byte/time cap** như giới hạn vận hành thực tế.
4. Chạy nhiều vòng, loại ảnh hưởng warm-up khi cần, báo median và tail latency.
5. Đo end-to-end throughput **đã commit**, không chỉ số bản ghi được đọc/parse.
6. Gây lỗi đúng ranh giới: trước COMMIT, sau COMMIT/trước ACK, trong khi publish và khi worker rebalance.
7. Kiểm tra invariants sau mỗi vòng: raw = accepted + filtered + duplicate + invalid và tổng tiền đúng.
8. Chọn giá trị đáp ứng memory, timeout, lock, throughput **và recovery SLO**, có headroom cho tải đột biến.

### Một ví dụ về tiêu chí chấp nhận

Giả sử yêu cầu nội bộ của một job là: phần bộ nhớ dành cho chunk không vượt 20 MiB, p99 commit dưới 2 giây, retry một chunk không vượt 30 giây, và report phải đủ 100% source rows trước publish. Đây là **ngưỡng minh họa**, không phải mặc định của mọi hệ.

Dù chunk 2.000 dòng có throughput cao hơn vài phần trăm khi không lỗi, nó vẫn không phải lựa chọn hợp lệ nếu khiến bộ nhớ/chunk concurrency vượt ngưỡng hoặc khả năng rollback không đáp ứng SLA.

## 16. Có nên điều chỉnh chunkSize động?

Với workload biến động, có thể điều chỉnh kích thước theo **tín hiệu vận hành**:

- Nếu commit latency, memory hoặc lock wait tăng cao: giảm chunkSize hoặc concurrency.
- Nếu overhead commit cao mà tài nguyên dư: tăng chunkSize trong giới hạn an toàn.
- Nếu có bản ghi rất lớn: flush sớm theo byte cap.
- Nếu sink đang bị rate limit: giảm request rate/backoff, thay vì tăng batch vô hạn.
- Nếu nguồn rỗng lâu: flush chunk chưa đủ số dòng theo timeout/close signal để không giữ mãi.

**Một cách điều chỉnh an toàn:** Chỉ đổi chunkSize **trước khi tạo một chunk mới**, không thay ranh giới của một chunk đang có task key, output staging hoặc trạng thái commit.

Nếu task ID phụ thuộc vào (start,end), việc đổi chunkSize trong lúc retry có thể tạo phạm vi chồng lấn. Cần giữ **manifest các phạm vi đã lên kế hoạch** cho phiên chạy hiện tại, hoặc có idempotency ở mức source row/event đủ mạnh để xử lý các phạm vi có thể khác nhau.

### Adaptive batch không thay đổi ranh giới nguyên tử

Một thuật toán tự tăng B để cải thiện throughput không được tự động mở rộng transaction qua nhiều đơn vị nghiệp vụ vốn cần finalization riêng, cũng không được chia nhỏ một đơn vị bắt buộc all-or-nothing mà không bổ sung commit barrier. Hạn chế tài nguyên và **bất biến nghiệp vụ** đều là ràng buộc bắt buộc.

## 17. Các lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách sửa |
| --- | --- | --- |
| Một transaction cho cả tập dữ liệu rất lớn | Lock/log/rollback/timeout cao | Chunk vừa phải + staging/publish barrier |
| Commit mỗi dòng khi không cần | Chi phí round trip cao | Bulk write có transaction giới hạn |
| Chỉ giới hạn số dòng, bỏ qua bytes | Một chunk có thể OOM | Kết hợp row cap, byte cap và time cap |
| Lấy max end của các chunk song song làm cursor | Bỏ sót khoảng lỗi ở giữa | Theo dõi committed ranges và contiguous frontier |
| Đánh dấu chunk done trước khi ghi sink | Có thể mất output sau crash | Commit output và progress theo giao thức an toàn |
| Ghi sink rồi retry append | Nhân đôi tác động | Unique key, upsert, replace hoặc transaction |
| Dedup state chỉ sống trong chunk | Replay ở chunk khác bị tính lại | Giữ identity xuyên chunk theo policy |
| Coi status PENDING nghiệp vụ là lỗi dữ liệu | Ghi sai invalid rate | Phân biệt filtered và invalid |
| Khi parse lỗi vẫn cộng cursor, không ghi reason | Dòng dữ liệu biến mất không dấu vết | Quarantine/decision bền vững |
| Cắt ngang entity rồi publish entity hoàn chỉnh | Báo cáo thiếu dòng con | Finalization theo entity/aggregate |
| Hai worker cùng commit chunk | Lost update/double count | Lease, fencing và DB uniqueness |
| Chọn B bằng benchmark không lỗi | Không đáp ứng recovery SLO | Inject fault và đo retry |
| Coi checkpoint nội bộ là transaction sink | Rủi ro duplicate ngoài hệ | Kiểm tra sink idempotency/transaction |
| Đổi chunk range khi job đang retry | Chồng lấn hoặc hở nguồn | Freeze chunk manifest/snapshot |
| Chia chunk theo processing time để group event time | Sai cửa sổ nghiệp vụ | Dùng eventTime/window state đúng |
| Tăng số worker không giới hạn | DB/sink quá tải, lock contention | Giới hạn concurrency/backpressure |

## 18. Kiểm thử ranh giới transaction và phục hồi

Một bộ kiểm thử cần kiểm tra cả **kết quả tính toán** lẫn **kết quả bền vững sau lỗi**.

| Test case | Đầu vào / cách gây lỗi | Kết quả kỳ vọng |
| --- | --- | --- |
| Chunk nhỏ hơn dữ liệu | 10 dòng, chunkSize=3 | 4 chunk với phạm vi [0,3), [3,6), [6,9), [9,10) |
| Chunk lớn hơn dữ liệu | 10 dòng, chunkSize=100 | Một chunk, không vượt phạm vi nguồn |
| Chunk cuối không đủ | 10 dòng, chunkSize=3 | Dòng 10 vẫn được xử lý và commit |
| Input rỗng | 0 dòng | Không tạo ảnh hưởng nghiệp vụ, trạng thái hoàn tất theo policy |
| Một dòng quá lớn | Vượt byte cap | Hành vi có policy, không OOM âm thầm |
| Replay qua hai chunk | E02 ở C0 và C1 | Chỉ một khoản B=40.00 từ E02 |
| Lỗi parse trong chunk | Row 7 amount=abc | Một quyết định INVALID/quarantine |
| PENDING nghiệp vụ | E03 | FILTER, không tăng doanh thu |
| Crash trước commit C1 | Candidate chưa công bố | Cursor vẫn là 3, dữ liệu C1 chưa có hiệu lực |
| Retry C1 | Chạy lại cùng phạm vi | Kết quả như không crash |
| Crash sau DB commit/trước source ACK | Source gửi lại | Sink không bị nhân đôi |
| Hai worker xử lý cùng chunk | Cùng chunk key | Một tác động logic, conflict được kiểm soát |
| Chunk C1 lỗi nhưng C2/C3 thành công | Ranges song song | Frontier không vượt qua C1 |
| Source snapshot bị đổi | File checksum khác | Không resume như cùng job |
| Conflict eventId | Cùng ID, payload khác | Không âm thầm coi là duplicate |
| Transaction timeout | Commit quá lâu | Retry có kiểm soát và không báo thành công |
| Sink chậm/backpressure | Tăng concurrent chunks | Queue hữu hạn, lag được giám sát |
| JOIN nhân dòng | Một fact khớp nhiều dimension | Kiểm tra cardinality, không nhân tiền sai |
| Chunk có nhiều currency | USD và VND | Không cộng trực tiếp khác đơn vị |
| Window late event | Event time thuộc window cũ | Policy correction, không dựa chunk boundary |
| Publish sau một phần chunks | Thiếu một task | Không đánh dấu report final |

### Đối soát fixture

\[
N_{\mathrm{raw}} =
N_{\mathrm{accepted}}+N_{\mathrm{filtered}}+
N_{\mathrm{invalid}}+N_{\mathrm{replay}}
=7+1+1+1=10.
\]

\[
\mathrm{grandTotal}
=
\mathrm{total}(A)+\mathrm{total}(B)
=180+130=310\ \mathrm{USD}.
\]

Đối soát theo **cùng input snapshot, ruleVersion và reference version**. Một phép tính đúng trên một phần input khác không đủ để xác nhận công việc hoàn tất.

### Thử nghiệm crash-matrix

Thực hiện các tình huống:

1. Crash trước khi bắt đầu transaction.
2. Crash sau khi tính trong RAM nhưng trước COMMIT.
3. Crash đúng thời điểm COMMIT đang chờ xác nhận.
4. Crash sau khi DB đã commit nhưng trước khi source ACK.
5. Crash sau khi ghi staging nhưng trước khi update chunk status.
6. Crash sau khi validate nhưng trước khi publish revision.
7. Crash sau publish nhưng trước khi ghi nhận đã ACK kết quả publish.

Với từng trường hợp, phải mô tả **trạng thái có thể tồn tại**, **cách kiểm tra commit thật sự xảy ra hay chưa**, **retry hoặc rollback từ đâu**, và chứng minh **một logical effect duy nhất**.

Nếu transaction outcome mơ hồ do network timeout, không quyết định “chắc chắn thất bại” rồi append lại. Truy vấn bằng transaction/chunk key hoặc thực hiện idempotent retry.

## 19. Bài thực hành từ đơn giản tới phân tán

### Bài 1 — Tính chi phí kích thước khối

Với 120.000 dòng, t_r=0,4 ms, t_c=20 ms, tự tính số commit và tổng thời gian lý tưởng cho B=50, 500, 2.000. Sau đó đưa giới hạn 20 MiB và hai chunk đồng thời vào lựa chọn.

**Đạt khi:** Nêu được vì sao B=2.000 nhanh hơn một chút trong mô hình lý tưởng nhưng có thể không đáp ứng ngân sách memory.

### Bài 2 — Thực hành Java Collections và Stream API

Chạy ví dụ phần 10. Đổi chunkSize từ 3 sang 2 rồi 5; so kết quả trạng thái cuối với baseline. Thêm một bản replay ở chunk xa hơn và một dòng invalid mới.

**Đạt khi:** Mọi cách chia chunk trên cùng snapshot có số ACCEPT/FILTER/INVALID/DUPLICATE và tổng tiền chính xác, với quy tắc đếm nhất quán.

### Bài 3 — Transaction scope và progress

Tạo bảng input_decisions, seen_events, processed_chunks trong một database thử nghiệm. Thiết kế một transaction ghi quyết định và committed end cùng nhau. Gây crash trước và sau COMMIT.

**Đạt khi:** Không mất dòng, không nhân đôi output, và không nhảy cursor qua thay đổi chưa bền vững.

### Bài 4 — Chunk song song

Chia 400 dòng thành C0–C3, cố tình cho C1 lỗi trong khi C2/C3 commit. Viết thuật toán tìm contiguous frontier và danh sách chunk cần retry.

**Đạt khi:** Frontier dừng tại 100, C1 được retry, C2/C3 không cần tính lại nếu output đã được chứng minh commit đầy đủ.

### Bài 5 — Thay chunkSize khi retry

Lập manifest với chunkSize=500 rồi gây lỗi ở C2. Trong lúc retry, thử đổi B=200 mà không tạo manifest mới. Tìm những khoảng có thể bị chồng lấn; đề xuất cách giữ stable chunk keys hoặc idempotency per event.

**Đạt khi:** Có chiến lược không bỏ sót hoặc đếm lặp dù tối ưu chunk giữa các lần chạy.

### Bài 6 — Batch và micro-batch

Tạo eventTime thuộc hai window khác nhau nhưng nằm cùng một chunk nhận. Thêm event đến muộn và replay sau 20 phút. Thiết kế watermark, dedup TTL, checkpoint và finality.

**Đạt khi:** Kết quả window không phụ thuộc cách chia processing chunk, và tác động sink không nhân đôi.

### Bài 7 — Outbox và sink ngoài

Mô phỏng ghi một thanh toán vào DB cùng một outbox row, rồi crash trước lúc publish sự kiện downstream. Retry publisher và kiểm chứng consumer idempotent.

**Đạt khi:** Không mất notification logic; biết vì sao delivery attempts có thể lớn hơn số tác động nghiệp vụ duy nhất.

## 20. Checklist khi chọn kích thước chunk và transaction

- [ ] Phân biệt batch/job, chunk, transaction, checkpoint và publish revision.
- [ ] Chốt input snapshot/checksum cùng schema/rule/reference version.
- [ ] Chọn chunk theo row/byte/time cap và mức độ biến động của bản ghi.
- [ ] Đo throughput, p95/p99 latency, memory, WAL/lock, retry cost và recovery SLO.
- [ ] Giới hạn tổng memory cho tất cả chunk đang inflight, không chỉ một chunk.
- [ ] Không cắt ngang đơn vị nghiệp vụ phải all-or-nothing mà không có finalization barrier.
- [ ] Xác định những thay đổi phải commit cùng nhau theo invariant dữ liệu.
- [ ] Progress/cursor chỉ tiến sau khi tác động bắt buộc đã bền vững theo protocol.
- [ ] Mỗi chunk có key và source range ổn định qua retry.
- [ ] Có dedup theo event identity **xuyên chunk** khi contract yêu cầu.
- [ ] Các dòng filtered/invalid/duplicate được ghi nhận quyết định, không bị bỏ âm thầm.
- [ ] Sink có idempotent upsert/transaction/replace để replay không double count.
- [ ] Nhiều sink có outbox/revision và trạng thái delivery riêng nếu không có transaction chung.
- [ ] Chạy song song có committed ranges và contiguous frontier, không lấy max end bỏ qua lỗ hổng.
- [ ] Có lease/fencing/unique constraint để ngăn hai worker commit cùng một chunk.
- [ ] Chỉ publish toàn batch khi đủ mọi chunk và validation PASS nếu report yêu cầu nhất quán toàn cục.
- [ ] Phân biệt micro-batch processing với event-time window và watermark.
- [ ] TTL state, allowed lateness và checkpoint không bị đồng nhất với chunkSize.
- [ ] Điều chỉnh chunkSize động không phá vỡ các phạm vi đã lên kế hoạch.
- [ ] Thử crash trước/sau COMMIT, trước/sau ACK, trước/sau publish.
- [ ] Đối soát số dòng và tổng nghiệp vụ trên cùng snapshot; không chỉ tin log “SUCCESS”.
- [ ] Có monitoring queue/backpressure, retry và tài nguyên để phục hồi sau quá tải.

**Điểm cốt lõi:** **Kích thước khối** là một quyết định về hiệu năng và giới hạn tài nguyên; **ranh giới giao dịch** là một quyết định về tính nhất quán và khả năng phục hồi. Một thiết kế batch đúng chọn chunk đủ lớn để giảm overhead nhưng đủ nhỏ để giới hạn memory/lock/retry, đồng thời chỉ đánh dấu tiến độ khi mọi tác động bắt buộc của phạm vi đó đã được commit an toàn. Với DATA_PROCESSING, Java Collections và Stream API giúp tổ chức normalize, filter, dedup và aggregate; còn ở batch thực tế, micro-batch streaming và xử lý phân tán, phải bổ sung stable source ranges, idempotent sink, checkpoint, backpressure, publish gate và kiểm thử lỗi để **không mất và không đếm lặp dữ liệu**.



