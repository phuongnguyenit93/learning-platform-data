# Phân biệt nhật ký dữ liệu và nhật ký chẩn đoán ứng dụng

Trong một ứng dụng Java lưu trạng thái bằng tệp, từ “log” thường được dùng cho hai loại dữ liệu rất khác nhau. Nhật ký dữ liệu (data journal) ghi lại thay đổi nghiệp vụ đã được chấp nhận để ứng dụng có thể khôi phục trạng thái sau khi dừng đột ngột. Nhật ký chẩn đoán (diagnostic log) ghi lại điều gì đang xảy ra trong ứng dụng để người vận hành tìm lỗi, theo dõi hiệu năng và điều tra sự cố.

Hai loại nhật ký có thể cùng chứa timestamp, transaction ID hoặc thông tin về một thao tác, nhưng chúng có hợp đồng khác nhau. Nhật ký dữ liệu là một phần của cơ chế lưu trữ và phục hồi; mất hoặc ghi sai record có thể làm thay đổi trạng thái nghiệp vụ. Nhật ký chẩn đoán phục vụ quan sát; một dòng log bị mất có thể làm khó điều tra nhưng không được làm thay đổi kết quả giao dịch đã commit. Vì vậy, không nên dùng một tệp hoặc một logger chung cho cả hai mục đích.

## 1. Hai loại nhật ký trả lời hai câu hỏi khác nhau

- Nhật ký dữ liệu trả lời: **Những thay đổi nghiệp vụ nào đã được commit, theo thứ tự nào, và phải replay ra sao để khôi phục trạng thái?**
- Nhật ký chẩn đoán trả lời: **Ứng dụng đã làm gì, ở đâu, mất bao lâu, gặp lỗi gì và cần điều tra điều gì tiếp theo?**

| Tiêu chí | Nhật ký dữ liệu (data journal) | Nhật ký chẩn đoán (diagnostic log) |
|---|---|---|
| Mục đích | Lưu thay đổi trạng thái và hỗ trợ recovery/replay. | Quan sát hoạt động, phát hiện lỗi và điều tra. |
| Vai trò | Có thể là nguồn sự thật hoặc một phần của write-ahead log. | Không phải nguồn sự thật của trạng thái nghiệp vụ. |
| Nội dung | Record có schema, sequence, transaction ID, payload và kiểm tra toàn vẹn. | Level, timestamp, message, exception, request/trace ID và context. |
| Thứ tự | Thứ tự commit phải được xác định và kiểm chứng. | Timestamp và thứ tự ghi chủ yếu hỗ trợ điều tra, không xác định thứ tự commit. |
| Độ bền | Phải tuân theo hợp đồng durability trước khi xác nhận commit. | Có thể buffered/asynchronous; mức mất log được chấp nhận theo chính sách vận hành. |
| Khi ghi lỗi | Có thể phải từ chối giao dịch và đưa store vào trạng thái recovery. | Thường không được đảo ngược giao dịch đã commit chỉ vì logger không ghi được. |
| Format | Ổn định, có version, framing và quy tắc tương thích. | Linh hoạt hơn, có thể thay đổi field và message theo phiên bản ứng dụng. |
| Rotation | Theo checkpoint, generation và quy tắc replay/backup. | Theo dung lượng, thời gian, retention hoặc hệ thống thu thập log. |
| Người/đối tượng đọc | Recovery engine, parser dữ liệu, công cụ migration. | Developer, SRE, hệ thống log aggregation và alerting. |

Ví dụ: khi tài khoản được nạp tiền, journal có thể ghi record `DepositCommitted` với sequence 81 và transaction ID ổn định. Diagnostic log có thể ghi “deposit request accepted”, thời gian xử lý, request ID và kết quả commit. Nếu dòng diagnostic bị mất, số dư vẫn phải khôi phục đúng từ journal. Nếu journal record bị mất sau khi ứng dụng đã xác nhận commit, dữ liệu nghiệp vụ có thể bị sai.

## 2. Nhật ký dữ liệu là một phần của giao thức lưu trữ

Nhật ký dữ liệu thường được gọi là journal, append-only log hoặc write-ahead log (WAL), tùy kiến trúc. Nó ghi các thay đổi theo một định dạng mà ứng dụng có thể đọc lại một cách xác định.

Một record dữ liệu thường cần các thành phần:

- **Format version:** chọn parser và quy tắc tương thích.
- **Sequence:** xác định thứ tự record trong phạm vi journal.
- **Transaction ID:** nhận diện giao dịch và hỗ trợ retry idempotent.
- **Event/operation type:** cho biết thay đổi nghiệp vụ nào được ghi.
- **Payload:** dữ liệu cần để replay hoặc xác minh thay đổi.
- **Length/framing:** xác định ranh giới record.
- **Checksum:** phát hiện record bị hỏng hoặc ghi thiếu.

Ví dụ cấu trúc khái niệm:

```text
magic | formatVersion | recordLength | sequence
      | transactionId | eventType | payload
      | checksum
```

Định dạng thực tế có thể là binary hoặc văn bản. Dù chọn dạng nào, parser phải biết chính xác record bắt đầu/kết thúc ở đâu và xử lý thế nào khi file kết thúc giữa record.

### 2.1. Sequence xác định thứ tự commit

Timestamp không thay thế sequence. Đồng hồ hệ thống có thể lệch, lùi, có độ phân giải không đủ hoặc hai tiến trình ghi cùng thời điểm. Sequence được cấp dưới cùng giao thức khóa/commit giúp xác định thứ tự record.

Khi replay, ứng dụng có thể yêu cầu sequence tăng liên tục hoặc theo quy tắc được định nghĩa. Sequence trùng, nhảy bất thường hoặc lùi có thể chỉ ra record bị thiếu, append trùng hoặc corruption.

### 2.2. Transaction ID hỗ trợ retry

Nếu client không nhận được phản hồi sau khi ghi, client có thể gửi lại cùng yêu cầu. Ứng dụng cần kiểm tra transaction ID để biết thao tác đã được commit hay chưa. Nếu journal đã có transaction ID đó, ứng dụng trả lại kết quả cũ thay vì áp dụng nghiệp vụ lần thứ hai.

Không dùng timestamp làm transaction ID. ID cần ổn định qua lần retry và đủ duy nhất trong phạm vi lưu trữ.

### 2.3. Record phải có framing và kiểm tra toàn vẹn

Nếu dùng record length, parser phải kiểm tra length nằm trong giới hạn trước khi cấp phát buffer. Nếu dùng delimiter hoặc newline, parser phải tuân thủ đầy đủ quy tắc escaping và framing. Checksum có thể phát hiện byte thay đổi hoặc record bị cắt, nhưng không xác minh ý nghĩa nghiệp vụ của payload.

Một record có checksum đúng vẫn có thể chứa số tiền âm trái quy tắc hoặc sequence sai. Vì vậy, recovery cần cả kiểm tra cấu trúc lẫn validation nghiệp vụ.

## 3. Nhật ký chẩn đoán phục vụ quan sát vận hành

Diagnostic log ghi lại các sự kiện hữu ích cho người phát triển và vận hành, ví dụ:

- Ứng dụng khởi động, dừng hoặc nạp cấu hình.
- Một request bắt đầu, kết thúc hoặc bị từ chối.
- Thời gian đọc snapshot, replay journal hoặc publish generation.
- Lỗi I/O, exception, retry và timeout.
- Lock contention, số lần retry, kích thước journal và checkpoint lag.
- Kết quả backup, cleanup và recovery.

Một diagnostic event thường có:

| Field | Mục đích |
|---|---|
| `timestamp` | Thời điểm log event, thường theo UTC. |
| `level` | `TRACE`, `DEBUG`, `INFO`, `WARN`, `ERROR` hoặc mức tương đương. |
| `service` | Tên service/module phát sinh event. |
| `event` | Tên sự kiện ổn định, ví dụ `journal.replay.completed`. |
| `requestId` / `traceId` | Liên kết nhiều log thuộc cùng request hoặc trace. |
| `transactionId` | Tham chiếu giao dịch nếu có; không thay payload journal. |
| `durationMs` | Thời gian thực hiện. |
| `exception` | Loại lỗi và stack trace theo chính sách. |
| `context` | Các thuộc tính hỗ trợ điều tra, đã được kiểm soát dữ liệu nhạy cảm. |

Diagnostic log nên có cấu trúc để công cụ có thể lọc và tổng hợp. Ví dụ một dòng JSON:

```json
{
  "timestamp": "2026-12-09T03:40:12.481Z",
  "level": "INFO",
  "service": "file-persistence",
  "event": "snapshot.publish.completed",
  "accountId": "acct-42",
  "generation": 43,
  "durationMs": 18,
  "requestId": "req-8f31"
}
```

Dòng này mô tả hoạt động đã diễn ra; nó không phải record để recovery tự động áp dụng số dư hoặc trạng thái tài khoản. Nội dung diagnostic có thể được bổ sung hoặc thay đổi theo phiên bản ứng dụng mà không làm thay đổi schema journal.

## 4. Vì sao không dùng diagnostic log để khôi phục dữ liệu?

Diagnostic log thường không có các bảo đảm cần thiết cho replay:

1. **Không bảo đảm mọi thay đổi đều được ghi.** Một logger asynchronous có thể buffer event trong queue; process crash trước khi flush thì event bị mất.
2. **Không có thứ tự commit được xác định.** Timestamp có thể trùng hoặc sai lệch giữa process và máy.
3. **Message không phải schema ổn định.** Developer có thể đổi câu chữ, field hoặc level giữa các phiên bản.
4. **Có thể bị sampling hoặc filtering.** Hệ thống vận hành có thể giảm log ở mức DEBUG/INFO hoặc bỏ event theo cấu hình.
5. **Rotation và retention phục vụ dung lượng.** Log cũ có thể bị xóa theo ngày hoặc size, không theo checkpoint dữ liệu.
6. **Có thể bị redact.** Token, email hoặc trường payload có thể bị che để bảo mật; dữ liệu đã redact không đủ để replay.
7. **Có thể bị duplicate.** Retry logger, appender hoặc collector có thể gửi cùng event nhiều lần.

Vì vậy, không được đọc các dòng kiểu `balance updated to 120` trong diagnostic log để dựng lại trạng thái. Hãy replay journal có schema và commit protocol. Diagnostic log chỉ giúp tìm hiểu vì sao journal có một record, vì sao thao tác thất bại hoặc recovery mất bao lâu.

## 5. Vì sao không dùng data journal thay diagnostic log?

Journal cũng không phải nơi phù hợp để ghi mọi thông tin vận hành:

- Stack trace, debug message và metric có thể tạo lượng dữ liệu lớn, làm journal tăng nhanh.
- Diagnostic event không phải thay đổi nghiệp vụ nên replay chúng làm phức tạp mô hình dữ liệu.
- Câu chữ debug thay đổi thường xuyên, không nên trở thành schema lưu trữ lâu dài.
- Thông tin nhạy cảm trong exception hoặc request context có thể không được phép lưu trong journal.
- Rotation journal phải bảo toàn khả năng recovery; không thể xóa theo tuổi như log chẩn đoán.

Journal nên chứa dữ liệu tối thiểu nhưng đủ để tái dựng trạng thái đã commit. Diagnostic log có thể tham chiếu transaction ID và sequence để người vận hành nối các sự kiện mà không sao chép toàn bộ payload.

## 6. Thứ tự ghi: commit dữ liệu trước, chẩn đoán sau

Một luồng cập nhật có thể diễn ra như sau:

```text
Nhận request
    |
    v
Validate request
    |
    v
Lấy lock và đọc trạng thái hiện hành
    |
    v
Tạo data journal record
    |
    v
Append đủ byte + force theo durability policy
    |
    v
Commit được xác nhận
    |
    +----> Publish cache / trả kết quả
    |
    +----> Ghi diagnostic event với transactionId + sequence
```

Diagnostic event “commit completed” chỉ nên phát sau khi journal đã đạt điểm commit theo hợp đồng. Nếu ghi journal thất bại, ứng dụng không được log thành công hoặc trả kết quả thành công.

Nếu journal đã được commit nhưng diagnostic logger không ghi được, không được rollback giao dịch chỉ vì log vận hành bị lỗi. Thay vào đó, báo lỗi logger qua metric/health channel khác nếu có và tiếp tục theo chính sách vận hành. Đây là khác biệt quan trọng giữa lỗi lưu dữ liệu và lỗi quan sát.

### 6.1. Ghi diagnostic trước commit có thể gây hiểu nhầm

Nếu log `transaction committed` trước khi append/force journal xong, người vận hành có thể tin rằng giao dịch đã hoàn tất dù dữ liệu chưa commit. Nếu cần ghi nhận request đến hoặc bắt đầu xử lý, dùng event khác như `transaction.requested` hoặc `transaction.started`, rồi phát `transaction.committed` sau điểm commit.

### 6.2. Kết quả commit chưa rõ

Một lỗi có thể xảy ra sau khi byte đã được ghi nhưng trước khi ứng dụng xác nhận force hoặc publish. Khi đó không thể luôn kết luận transaction chưa tồn tại. Diagnostic log cần ghi trạng thái như `outcome=unknown` hoặc `recovery_required`, kèm transaction ID, để hỗ trợ điều tra.

Caller retry bằng cùng transaction ID; recovery engine quét journal, kiểm tra framing/checksum/sequence và xác định record đã commit hay chưa. Diagnostic log không được tự quyết định kết quả này.

## 7. Ví dụ append data journal bằng FileChannel

Đoạn mã dưới đây minh họa nguyên tắc: lấy lock ổn định, xác định cuối file sau khi có lock, append toàn bộ frame rồi gọi `force(true)`. `encodeRecord` phải tạo framing có version, length, sequence, transaction ID và checksum; phần triển khai serializer phụ thuộc schema của ứng dụng.

```java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static void writeFully(FileChannel channel, ByteBuffer buffer)
        throws IOException {
    while (buffer.hasRemaining()) {
        int count = channel.write(buffer);
        if (count <= 0) {
            throw new IOException("Journal write made no progress");
        }
    }
}

static void appendJournal(Path lockPath, Path journalPath,
                          DataRecord record) throws IOException {
    try (FileChannel lockChannel = FileChannel.open(
                lockPath,
                StandardOpenOption.CREATE,
                StandardOpenOption.READ,
                StandardOpenOption.WRITE);
         FileLock lock = lockChannel.lock();
         FileChannel journal = FileChannel.open(
                journalPath,
                StandardOpenOption.CREATE,
                StandardOpenOption.READ,
                StandardOpenOption.WRITE)) {

        // Phải đọc size/sequence sau khi đã lấy exclusive lock.
        long end = journal.size();
        journal.position(end);

        ByteBuffer frame = encodeRecord(record);
        writeFully(journal, frame);
        journal.force(true);
    }
}
```

Ví dụ giả định mọi process dùng cùng lock file và cùng giao thức. Nếu journal có phần đuôi bị cắt từ lần chạy trước, recovery phải xác định valid end và xử lý phần đuôi trước khi append record mới; không nối record mới vào giữa một frame chưa hoàn chỉnh. Nếu `force` báo lỗi, kết quả commit có thể chưa rõ và cần recovery bằng transaction ID.

Lock ở đây là exclusive vì append journal cần cấp sequence và cập nhật cuối file. Nếu thiết kế cho phép nhiều writer append song song, cần một cơ chế cấp sequence và append atomic được chứng minh trên provider; không giả định `FileChannel.write` tự bảo vệ nhiều record khỏi xen kẽ.

## 8. Ví dụ ghi diagnostic event

Diagnostic logger thường được cung cấp bởi `java.util.logging`, SLF4J, Log4j hoặc một thư viện tương đương. Mục tiêu là ghi context có cấu trúc, không phải tạo một record có thể replay.

Ví dụ với `java.util.logging`:

```java
import java.util.logging.Level;
import java.util.logging.Logger;

private static final Logger LOGGER =
        Logger.getLogger(AccountService.class.getName());

void logCommitCompleted(String transactionId,
                        long sequence,
                        long durationMillis) {
    LOGGER.log(Level.INFO,
            "event=transaction.commit.completed "
                    + "transactionId={0} sequence={1} durationMs={2}",
            new Object[] { transactionId, sequence, durationMillis });
}
```

Đây là ví dụ tối giản. Trong production, ưu tiên logger hỗ trợ structured fields thay vì tự nối chuỗi; cấu hình formatter để xuất JSON hoặc định dạng dễ truy vấn. Không đưa payload nghiệp vụ đầy đủ, token, mật khẩu hoặc dữ liệu cá nhân không cần thiết vào message.

Diagnostic logger có thể được cấu hình bất đồng bộ để giảm latency. Khi đó cần hiểu queue policy: nếu queue đầy, event có thể bị drop, block caller hoặc chuyển sang fallback. Với diagnostic log, đây là quyết định vận hành; với data journal, không được áp dụng chính sách drop record tương tự.

## 9. Durability và xử lý lỗi khác nhau

### 9.1. Data journal

Khi journal là một phần của commit protocol:

- Ghi đủ frame; xử lý partial write.
- Đồng bộ theo durability policy trước khi trả thành công.
- Dùng lock hoặc single-writer để ngăn record xen kẽ và cấp sequence đúng.
- Có framing, checksum, transaction ID và quy tắc replay.
- Nếu append/force thất bại, dừng hoặc chuyển store sang recovery-required.
- Không xóa record chỉ vì cũ; chỉ truncate/rotate sau checkpoint và backup đã xác minh.

### 9.2. Diagnostic log

Với log chẩn đoán:

- Có thể buffer hoặc ghi bất đồng bộ để giảm ảnh hưởng lên request latency.
- Có level để điều chỉnh độ chi tiết.
- Có thể rotate theo thời gian hoặc dung lượng.
- Có thể gửi đến collector từ xa và retry theo chính sách.
- Nếu logger hỏng, phát metric/alert hoặc dùng fallback phù hợp.
- Không để logger failure làm thay đổi trạng thái giao dịch đã commit.

Không có một quy tắc rằng diagnostic log luôn được phép mất. Một số hệ thống có yêu cầu audit hoặc regulatory logging nghiêm ngặt. Khi đó phải xác định riêng hợp đồng audit và cách ứng dụng phản ứng nếu audit sink không khả dụng; không mặc định diagnostic logger thông thường đáp ứng yêu cầu đó.

## 10. Rotation và retention

### 10.1. Data journal: rotation theo checkpoint

Journal không nên rotate chỉ vì đến nửa đêm hoặc vượt một kích thước bất kỳ. Trước khi xóa hoặc archive segment cũ, ứng dụng phải bảo đảm:

1. Snapshot/checkpoint đã bao gồm mọi record đến sequence cần loại bỏ.
2. Snapshot đã được ghi, force, kiểm tra checksum và publish.
3. Manifest ghi rõ snapshot generation và journal segment tiếp theo cần replay.
4. Backup có thể restore snapshot cùng các segment cần thiết.
5. Không còn reader hoặc recovery process cần segment cũ.

Ví dụ:

```text
journal-000001.log   records 1..5000
journal-000002.log   records 5001..9000
snapshot-000009000.snap
manifest.current -> snapshot 9000 + journal-000003.log
```

Sau khi snapshot sequence 9000 được xác minh và manifest công bố, journal segment kết thúc ở 9000 có thể được archive hoặc xóa theo retention. Không xóa trước khi manifest và backup đủ điều kiện.

### 10.2. Diagnostic log: rotation theo vận hành

Diagnostic log thường rotate theo:

- Kích thước tối đa mỗi file.
- Ngày/giờ, thường dùng UTC để tránh nhập nhằng múi giờ.
- Tổng dung lượng hoặc số ngày retention.
- Chính sách lưu trữ tập trung và quy định tuân thủ.

Ví dụ tên:

```text
application-2026-12-09.0.log
application-2026-12-09.1.log
application-2026-12-10.0.log
```

Rotation phải tránh ghi đồng thời vào cùng file theo cách gây hỏng dữ liệu. Nếu nhiều process cùng ghi, dùng appender/provider được thiết kế cho multi-process hoặc mỗi process ghi file riêng rồi collector hợp nhất. Không giả định một `FileHandler` hay file appender bất kỳ tự phối hợp liên tiến trình trên mọi filesystem.

### 10.3. Retention không giống nhau

Data journal được giữ theo khả năng phục hồi và nghĩa vụ lưu trữ. Diagnostic log được giữ theo nhu cầu điều tra, dung lượng và chính sách bảo mật. Nếu dùng cùng một retention rule, có thể xóa journal cần cho recovery hoặc giữ diagnostic chứa thông tin nhạy cảm lâu hơn mức cần thiết.

## 11. Đồng bộ nhiều thread và nhiều process

Data journal cần một thứ tự append nhất quán. Các lựa chọn phổ biến:

- Một writer thread/queue duy nhất nhận record và append theo thứ tự.
- `ReentrantLock` trong JVM kết hợp `FileLock` liên tiến trình.
- Partition journal theo đối tượng để giảm contention, nếu giao dịch không cần atomic giữa partition.

Sequence phải được cấp trong cùng vùng đồng bộ với append. Nếu cấp sequence trước rồi chờ ghi, một thread khác có thể append sequence sau trước, làm thứ tự journal không còn khớp thứ tự cấp số.

Diagnostic logger thường hỗ trợ nhiều thread trong cùng JVM, nhưng multi-process append/rotation phụ thuộc implementation và cấu hình. Nên dùng một file riêng cho mỗi process hoặc một logging agent/collector nếu cần tổng hợp. Timestamp, trace ID và transaction ID giúp nối các event giữa process; chúng không tạo thứ tự commit thay cho sequence của journal.

## 12. Phân biệt diagnostic log, audit log và data journal

Một số hệ thống còn có audit log. Đây là loại thứ ba cần được định nghĩa riêng:

| Loại | Mục đích | Ví dụ | Có thể thay thế loại khác? |
|---|---|---|---|
| Data journal | Khôi phục trạng thái đã commit. | `AccountDeposited`, sequence 81. | Không thay bằng diagnostic hoặc audit message. |
| Diagnostic log | Điều tra và vận hành. | `journal.append.completed`, duration 4 ms. | Không phải nguồn sự thật. |
| Audit log | Chứng minh ai thực hiện hành động nào theo yêu cầu kiểm soát. | User 17 được cấp quyền, admin thay đổi cấu hình. | Không mặc định được thay bằng data journal hay diagnostic log. |

Audit log có thể cần chống sửa đổi, kiểm soát truy cập, retention dài, chữ ký hoặc hash chain và quy trình xuất báo cáo. Data journal có thể chứa sự kiện nghiệp vụ nhưng không nhất thiết đáp ứng yêu cầu audit về danh tính người thực hiện, mục đích truy cập hoặc bằng chứng chống can thiệp. Diagnostic log có thể ghi audit event để điều tra nhưng không nên được xem là audit record nếu chưa có hợp đồng phù hợp.

## 13. Bảo mật và quyền riêng tư

Nhật ký là một kênh có nguy cơ rò rỉ dữ liệu. Hai loại log cần chính sách riêng:

- Data journal chỉ lưu payload cần thiết để khôi phục và xác minh trạng thái. Mã hóa khi lưu nếu dữ liệu nhạy cảm cần được bảo vệ.
- Diagnostic log tránh ghi password, token, session cookie, khóa bí mật hoặc payload đầy đủ.
- Mask hoặc pseudonymize thông tin cá nhân trong diagnostic context.
- Hạn chế quyền đọc journal vì nó có thể chứa toàn bộ lịch sử nghiệp vụ.
- Hạn chế quyền sửa/xóa journal và bảo vệ checksum/manifest/backup.
- Ghi log việc truy cập hoặc thay đổi file lưu trữ theo chính sách audit riêng.
- Bảo vệ log khỏi log injection bằng structured logging và encoding đúng format.

Không dùng checksum không khóa làm bằng chứng chống giả mạo. CRC hoặc SHA-256 phát hiện thay đổi ngoài ý muốn; nếu cần chống người có quyền sửa file, phải dùng cơ chế integrity key/signature, quyền hệ thống và lưu trữ bất biến phù hợp.

## 14. Theo dõi sức khỏe của hai loại log

Các metric hữu ích cho data journal:

- Sequence hiện tại và sequence đã checkpoint.
- Số byte và số segment journal.
- Append latency và force latency.
- Số lần recovery, record lỗi và tail bị truncate.
- Kích thước backlog cần replay.
- Thời gian snapshot và độ trễ publish.

Các metric hữu ích cho diagnostic logging:

- Số event theo level.
- Số event bị drop do queue đầy.
- Queue depth và appender latency.
- Lỗi ghi file/collector và số lần retry.
- Dung lượng hiện tại, số lần rotate và thời gian retention.

Nếu diagnostic pipeline bị nghẽn, cảnh báo phải đi qua một kênh khác còn hoạt động, ví dụ metric/health endpoint hoặc hệ thống giám sát bên ngoài. Không chỉ ghi “logger failed” vào chính logger đang hỏng.

## 15. Kiểm thử

### 15.1. Data journal

- Ghi record rồi restart; trạng thái replay phải giống trạng thái trước khi dừng.
- Cắt file tại nhiều offset; recovery chỉ nhận prefix record hợp lệ theo framing.
- Làm sai checksum, length, sequence và transaction ID; parser phải từ chối đúng trường hợp.
- Mô phỏng lỗi ghi và `force`; giao dịch không được báo thành công khi commit chưa xác định.
- Gửi lại cùng transaction ID; không áp dụng giao dịch hai lần.
- Chạy nhiều writer/thread/process; sequence và thứ tự append phải nhất quán.
- Rotate journal sau checkpoint; restore từ backup phải tái dựng đúng trạng thái.

### 15.2. Diagnostic log

- Kiểm tra level filtering và structured fields.
- Kiểm tra stack trace và correlation ID xuất hiện đúng.
- Kiểm tra rotation theo size/time và retention.
- Làm đầy queue async; xác minh chính sách block/drop/fallback.
- Làm mất kết nối collector; xác minh retry và cảnh báo.
- Kiểm tra dữ liệu nhạy cảm đã được redact.
- Kiểm tra nhiều process không ghi đè file hoặc làm hỏng rotation.

### 15.3. Kiểm tra sự độc lập

Một test quan trọng là cố ý làm diagnostic appender thất bại sau khi journal đã commit. Kết quả nghiệp vụ vẫn phải thành công và có thể replay đúng. Ngược lại, làm journal append/force thất bại trước commit phải khiến request không được xác nhận thành công, dù diagnostic log vẫn ghi được cảnh báo.

## 16. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách xử lý |
|---|---|---|
| Replay diagnostic message để dựng trạng thái | Message không có schema/sequence/commit guarantee. | Replay data journal. |
| Dùng journal để ghi stack trace và debug | Journal phình to, schema khó ổn định. | Diagnostic log riêng. |
| Log `committed` trước khi force | Log nói thành công trong khi commit chưa được xác nhận. | Phát event commit sau điểm commit. |
| Logger lỗi làm rollback giao dịch đã commit | Trạng thái nghiệp vụ bị đảo ngược sai. | Tách failure policy của journal và diagnostic. |
| Rotate journal theo ngày | Có thể xóa record cần replay. | Rotate theo checkpoint/manifest. |
| Rotate diagnostic log theo checkpoint dữ liệu | Gắn retention vận hành với trạng thái nghiệp vụ không cần thiết. | Rotate theo size/time/retention. |
| Dùng timestamp làm thứ tự journal | Clock có thể trùng hoặc lùi. | Dùng sequence được đồng bộ. |
| Dùng diagnostic log làm audit log | Thiếu bảo đảm danh tính, integrity và retention. | Định nghĩa audit stream riêng nếu cần. |
| Cho rằng checksum chống giả mạo | Hash không khóa có thể được tính lại sau khi sửa. | Dùng signature/MAC và kiểm soát truy cập khi cần. |

## 17. Checklist thiết kế hai loại nhật ký

- [ ] Đã xác định journal có phải nguồn sự thật hoặc WAL của storage hay không.
- [ ] Journal có format version, framing, sequence, transaction ID và checksum.
- [ ] Replay không phụ thuộc message, level hoặc timestamp của diagnostic log.
- [ ] Journal chỉ xác nhận giao dịch sau khi đạt điểm commit/durability đã định.
- [ ] Journal append được đồng bộ bằng một writer/lock protocol rõ ràng.
- [ ] Recovery phân biệt record cuối bị cắt với corruption ở giữa log.
- [ ] Rotation journal dựa trên checkpoint, manifest và backup đã xác minh.
- [ ] Diagnostic log có timestamp, level, event name và correlation ID.
- [ ] Diagnostic log không chứa payload/bí mật không cần thiết.
- [ ] Chính sách async queue, drop, retry và fallback được xác định.
- [ ] Diagnostic logging failure không làm thay đổi giao dịch đã commit.
- [ ] Diagnostic rotation/retention tách biệt với journal retention.
- [ ] Audit log được thiết kế riêng nếu có yêu cầu kiểm soát hoặc tuân thủ.
- [ ] Có test độc lập cho journal failure và diagnostic appender failure.

## Kết luận

Nhật ký dữ liệu và nhật ký chẩn đoán có thể cùng mô tả một thao tác nhưng phục vụ hai hợp đồng khác nhau. Journal lưu những thay đổi đã commit theo schema, sequence, transaction ID, framing và checksum để recovery có thể replay chính xác. Diagnostic log ghi hoạt động, lỗi, thời gian và context để con người cùng hệ thống giám sát hiểu ứng dụng đang vận hành ra sao.

Hãy commit journal theo durability policy trước khi phát diagnostic event báo thành công. Nếu journal thất bại, giao dịch phải dừng hoặc chuyển sang recovery; nếu diagnostic logger thất bại sau commit, không được đảo ngược trạng thái nghiệp vụ. Rotation, retention, bảo mật và concurrency cũng phải được thiết kế riêng cho từng loại. Khi tách đúng hai luồng, ứng dụng vừa khôi phục dữ liệu đáng tin cậy vừa có thông tin đủ tốt để vận hành và điều tra sự cố.
