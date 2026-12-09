# Phát hiện bản ghi bị thiếu, lặp hoặc sai thứ tự

Một kho dữ liệu dạng tệp có thể vẫn mở được dù nội dung đã mất một bản ghi, chứa cùng một bản ghi hai lần hoặc lưu các bản ghi sai thứ tự. Những lỗi này nguy hiểm vì parser có thể đọc thành công từng tệp, checksum từng record có thể vẫn hợp lệ và ứng dụng vẫn trả về kết quả có vẻ bình thường. Muốn phát hiện chúng, hệ thống cần một quy tắc định danh và thứ tự rõ ràng cho bản ghi, một mốc cho biết dữ liệu nào đáng lẽ phải tồn tại, cùng bước kiểm tra toàn bộ chuỗi trước khi công bố hoặc sử dụng dữ liệu.

Với lưu trữ bền vững bằng tệp trong Java, cách phổ biến là gắn mỗi bản ghi với stream ID, sequence và event ID; đóng khung record bằng length và checksum; ghi lại watermark đã commit trong manifest hoặc checkpoint; sau đó kiểm tra gap, duplicate và ordering khi đọc segment hoặc khôi phục index. Bài học này trình bày cách thiết kế các định danh đó, cách phát hiện ba nhóm lỗi, cách xử lý dữ liệu không nhất quán và cách kiểm thử để tránh âm thầm chấp nhận dữ liệu sai.

## 1. Ba loại lỗi cần phân biệt

| Lỗi | Dấu hiệu | Ví dụ |
|---|---|---|
| Thiếu bản ghi (missing record) | Một sequence trong phạm vi kỳ vọng không xuất hiện | Có 100, 101, 103; thiếu 102 |
| Bản ghi lặp (duplicate record) | Cùng sequence hoặc cùng event ID xuất hiện nhiều lần | Hai record đều có sequence 103 |
| Sai thứ tự (out-of-order) | Thứ tự vật lý trong log không tuân theo thứ tự logic đã cam kết | File chứa 100, 102, 101 |

Ba lỗi có thể cùng xuất hiện. Ví dụ, chuỗi 100, 102, 102, 101 có một sequence lặp và thứ tự vật lý không tăng; sau khi loại bản sao trùng, sequence 101 vẫn xuất hiện nhưng ở vị trí muộn hơn. Vì vậy, không thể chỉ nhìn một chỉ số như số lượng bản ghi để kết luận dữ liệu toàn vẹn.

Một record cũng có thể bị hỏng nội dung nhưng vẫn có sequence đúng. Kiểm tra thứ tự không thay thế checksum, và checksum không chứng minh chuỗi sequence đầy đủ.

## 2. Muốn phát hiện thiếu bản ghi phải biết phạm vi kỳ vọng

Nếu file có các sequence 100, 101, 103, ta chỉ kết luận thiếu 102 khi biết phạm vi kỳ vọng bao gồm 102. Phạm vi đó thường được xác định bởi:

- firstSequence: sequence đầu tiên của segment hoặc stream.
- committedThrough: watermark cao nhất đã được commit.
- expectedCount: số record dự kiến trong phạm vi.
- manifest: danh sách segment cùng sequence range.
- checkpoint: vị trí đã được xác minh trước đó.
- skip marker: bằng chứng cho sequence được chủ động bỏ qua theo protocol.

Chỉ biết sequence lớn nhất trong file là chưa đủ. Nếu writer chưa từng cấp sequence 102, sự vắng mặt của 102 không phải mất dữ liệu. Nếu sequence 102 đã được commit hoặc được xác nhận trong watermark, việc không tìm thấy nó mới là một gap cần điều tra.

Do đó, sequence và watermark phải được ghi bền vững theo giao thức. Không lấy lastModifiedTime, số lượng file hoặc thời gian hệ thống làm bằng chứng thay thế.

## 3. Phạm vi của sequence

Sequence phải có một phạm vi xác định. Các lựa chọn thường gặp:

- Một sequence toàn cục cho toàn bộ kho.
- Một sequence riêng cho mỗi stream.
- Một sequence riêng cho mỗi partition hoặc shard.
- Một sequence riêng cho mỗi transaction log.

Nếu hai partition có sequence 10, điều đó không có nghĩa chúng là cùng một record. Không so sánh sequence giữa các stream độc lập.

Một record nên mang cả stream ID và sequence:

~~~java
record RecordKey(String streamId, long sequence) {
}
~~~

streamId xác định chuỗi logic; sequence xác định vị trí trong chuỗi đó. Nếu stream được chia segment, sequence vẫn tiếp tục qua các segment trừ khi manifest quy định rõ một epoch mới.

Nếu cần reset sequence, hãy tăng epoch hoặc tạo stream ID mới. Không quay sequence về 0 trong cùng stream mà không có định danh epoch, vì record cũ và mới có thể trùng khóa.

## 4. Phân biệt sequence, event ID và timestamp

Ba trường này giải quyết ba vấn đề khác nhau:

| Trường | Dùng để | Không nên dùng để |
|---|---|---|
| Sequence | Thứ tự logic trong một stream | Định danh một sự kiện toàn cục nếu phạm vi sequence không duy nhất |
| Event ID | Nhận diện cùng một sự kiện qua retry/replication | Sắp xếp sự kiện |
| Timestamp | Thời điểm nghiệp vụ hoặc thời điểm ghi nhận | Chứng minh thứ tự commit tuyệt đối |

Đồng hồ hệ thống có thể lệch, chỉnh lùi hoặc có độ phân giải không đủ. Hai event có thể cùng timestamp; event được tạo trước cũng có thể tới storage sau. Dùng sequence do writer cấp dưới giao thức tuần tự hóa để xác định thứ tự commit. Dùng event ID ổn định để nhận diện retry.

Ví dụ:

~~~text
eventId = order-8f2a-paid
streamId = orders-eu
sequence = 9124
timestamp = 2026-12-09T04:12:30Z
~~~

Nếu cùng event được gửi lại, event ID giữ nguyên. Nếu một event mới xuất hiện, nó nhận sequence mới trong stream tương ứng.

## 5. Thiết kế record envelope

Một định dạng record có framing giúp phát hiện thiếu bytes, record hỏng và sai ranh giới:

~~~text
+---------+---------+--------------+-----------+-----------+
| magic   | version | headerLength | payloadLen| flags     |
+---------+---------+--------------+-----------+-----------+
| streamId | sequence | eventId | transactionId             |
+-----------------------------------------------------------+
| payload bytes                                             |
+-----------------------------------------------------------+
| CRC32C(header + payload)                                  |
+-----------------------------------------------------------+
~~~

Các trường nên có:

- Magic bytes để nhận dạng loại record.
- Format version để giải mã đúng schema.
- Header length và payload length có giới hạn.
- Stream ID và sequence.
- Event ID hoặc idempotency key.
- Transaction ID nếu record thuộc một giao dịch nhiều record.
- Payload.
- Checksum cho header và payload theo quy tắc đã định.

Parser phải kiểm tra length trước khi cấp phát bộ nhớ, tránh integer overflow và từ chối record vượt giới hạn cấu hình. Nếu length khai báo lớn hơn số byte còn lại, có thể là tail bị ghi dở; nếu lỗi nằm giữa segment đã sealed, đó là corruption cần dừng hoặc cách ly.

## 6. Phân biệt checksum với kiểm tra chuỗi

Checksum trả lời: “Các byte đọc được có khớp với checksum đã ghi không?” Nó không trả lời: “Có đủ mọi record cần có không?”.

Ví dụ, record 101 và 103 đều có CRC hợp lệ nhưng record 102 bị mất. Mỗi record còn lại vẫn qua checksum; chỉ kiểm tra sequence range mới phát hiện gap.

Ngược lại, record 102 có thể tồn tại đúng vị trí nhưng payload bị lật bit. Sequence liên tục không phát hiện được; checksum sẽ phát hiện.

Vì vậy, cần nhiều lớp kiểm tra:

1. Framing và length.
2. Checksum của từng record.
3. Sequence và event ID.
4. Count, range và watermark của segment.
5. Quan hệ logic giữa các record.
6. Checksum của segment hoặc manifest.

CRC32C phù hợp để phát hiện lỗi ngẫu nhiên. Nếu cần xác thực chống sửa đổi có chủ đích, dùng MAC hoặc chữ ký số và bảo vệ khóa; CRC và SHA-256 đơn thuần không chứng minh nguồn gốc dữ liệu nếu kẻ tấn công có thể sửa cả nội dung lẫn checksum.

Ví dụ tính CRC32C bằng Java 9 trở lên:

~~~java
import java.util.zip.CRC32C;

static long crc32c(byte[] headerAndPayload) {
    CRC32C checksum = new CRC32C();
    checksum.update(headerAndPayload, 0, headerAndPayload.length);
    return checksum.getValue();
}
~~~

Writer và reader phải tính trên đúng cùng byte range và cùng thứ tự. Nếu checksum bao gồm header, hãy định nghĩa rõ các trường nào được đưa vào phép tính và không đưa chính trường checksum vào dữ liệu được băm.

## 7. Phát hiện gap trong append-only log

Với một log được thiết kế để append theo sequence tăng liên tục, reader có thể duy trì expectedSequence. Mỗi record tiếp theo phải có đúng sequence đang chờ:

~~~text
expected = 100

read 100 -> OK, expected = 101
read 101 -> OK, expected = 102
read 103 -> GAP: missing 102
read 104 -> tiếp tục ghi nhận
~~~

Khi gặp sequence lớn hơn expected, có một khoảng thiếu. Khi gặp sequence nhỏ hơn expected, có duplicate hoặc record sai thứ tự. Để phân biệt hai trường hợp, reader cần lưu sequence đã thấy hoặc so sánh event ID và digest.

Không tự động tăng expected qua gap rồi bỏ qua cảnh báo. Có thể tiếp tục scan để thu thập thêm chẩn đoán, nhưng segment không được đánh dấu hợp lệ cho tới khi gap được giải thích hoặc sửa.

## 8. Phát hiện thứ tự vật lý sai

Trong một append-only stream, thứ tự byte trên đĩa thường phải trùng thứ tự sequence. Khi scan:

~~~text
100, 101, 102, 103  -> đúng
100, 102, 101, 103  -> sai thứ tự vật lý
100, 101, 101, 102  -> sequence lặp
~~~

Nếu writer có nhiều thread, cần tuần tự hóa việc cấp sequence và append record. Cấp sequence trước rồi để các thread ghi tùy ý có thể tạo ra thứ tự vật lý khác thứ tự logic. Có thể dùng một writer thread, một lock bao quanh cấp sequence và append, hoặc mỗi writer ghi stream/segment riêng rồi merge bằng một protocol có thứ tự.

Nếu định dạng cho phép ghi không theo thứ tự, không thể áp dụng quy tắc append-only đơn giản. Khi đó cần sắp xếp theo sequence, phát hiện duplicate và gap trên tập dữ liệu đã gom; thứ tự vật lý vẫn nên được lưu để phục vụ audit nếu có ý nghĩa.

## 9. Phát hiện duplicate theo sequence và event ID

Hai khóa cần được kiểm tra riêng:

- Duplicate sequence trong cùng stream: hai record tranh cùng vị trí logic.
- Duplicate event ID: cùng một sự kiện được ghi nhiều lần, có thể ở sequence khác nhau.

Các trường hợp:

| Trường hợp | Diễn giải |
|---|---|
| Cùng sequence, cùng event ID, cùng digest | Có thể là retry ghi trùng; vẫn cần xử lý theo idempotency policy |
| Cùng sequence, khác event ID | Xung đột sequence nghiêm trọng |
| Cùng sequence, cùng event ID, khác digest | Cùng định danh nhưng payload khác; corruption hoặc protocol violation |
| Khác sequence, cùng event ID, cùng digest | Duplicate delivery được ghi ở hai vị trí |
| Khác sequence, cùng event ID, khác digest | Event ID bị tái sử dụng sai hoặc dữ liệu bị sửa |

Không tự động xóa một bản ghi trùng chỉ dựa trên payload giống nhau. Cần xác định event ID, transaction ID và commit state. Hai sự kiện nghiệp vụ giống byte không nhất thiết là cùng một sự kiện.

## 10. Ví dụ kiểm tra một dải sequence trong Java

Đoạn code sau minh họa kiểm tra dữ liệu đã được parser chuyển thành metadata record. Nó kiểm tra thứ tự vật lý, duplicate sequence, duplicate event ID, checksum và gap trong phạm vi đã biết:

~~~java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.TreeSet;

final class IntegrityInspector {

record ParsedRecord(
        String streamId,
        long sequence,
        String eventId,
        String payloadDigest,
        boolean checksumValid) {
    ParsedRecord {
        Objects.requireNonNull(streamId);
        Objects.requireNonNull(eventId);
        Objects.requireNonNull(payloadDigest);
    }
}

record SequenceGap(long first, long last) {
}

record IntegrityReport(
        List<SequenceGap> missing,
        List<Long> duplicateSequences,
        List<Long> sequenceConflicts,
        List<Long> outOfOrderSequences,
        List<String> duplicateEventIds,
        List<String> eventIdConflicts,
        List<Long> checksumFailures,
        List<Long> outOfRange) {
}

static IntegrityReport inspect(
        List<ParsedRecord> records,
        String expectedStream,
        long firstExpected,
        long committedThrough) {

    Objects.requireNonNull(expectedStream);
    if (firstExpected < 0
            || committedThrough < firstExpected
            || committedThrough == Long.MAX_VALUE) {
        throw new IllegalArgumentException("Sequence range không hợp lệ");
    }

    TreeSet<Long> uniqueSequences = new TreeSet<>();
    Map<Long, String> digestBySequence = new HashMap<>();
    Map<Long, String> eventIdBySequence = new HashMap<>();
    Map<String, String> digestByEventId = new HashMap<>();
    List<Long> duplicateSequences = new ArrayList<>();
    List<Long> sequenceConflicts = new ArrayList<>();
    List<Long> outOfOrder = new ArrayList<>();
    List<String> duplicateEventIds = new ArrayList<>();
    List<String> eventIdConflicts = new ArrayList<>();
    List<Long> checksumFailures = new ArrayList<>();
    List<Long> outOfRange = new ArrayList<>();
    Long previousPhysicalSequence = null;

    for (ParsedRecord record : records) {
        if (!expectedStream.equals(record.streamId())) {
            throw new IllegalArgumentException("Record thuộc stream khác");
        }

        long sequence = record.sequence();
        if (sequence < firstExpected || sequence > committedThrough
                || sequence == Long.MAX_VALUE) {
            outOfRange.add(sequence);
            continue;
        }

        if (previousPhysicalSequence != null
                && sequence < previousPhysicalSequence) {
            outOfOrder.add(sequence);
        }
        previousPhysicalSequence = sequence;

        String oldDigest = digestBySequence.putIfAbsent(
                sequence, record.payloadDigest());
        String oldEventId = eventIdBySequence.putIfAbsent(
                sequence, record.eventId());
        if (oldDigest != null) {
            duplicateSequences.add(sequence);
            if (!oldDigest.equals(record.payloadDigest())
                    || !oldEventId.equals(record.eventId())) {
                sequenceConflicts.add(sequence);
            }
        }
        uniqueSequences.add(sequence);

        String oldEventDigest = digestByEventId.putIfAbsent(
                record.eventId(), record.payloadDigest());
        if (oldEventDigest != null) {
            duplicateEventIds.add(record.eventId());
            if (!oldEventDigest.equals(record.payloadDigest())) {
                eventIdConflicts.add(record.eventId());
            }
        }

        if (!record.checksumValid()) {
            checksumFailures.add(sequence);
        }
    }

    List<SequenceGap> missing = new ArrayList<>();
    long expected = firstExpected;
    for (long sequence : uniqueSequences) {
        if (sequence > expected) {
            missing.add(new SequenceGap(expected, sequence - 1));
        }
        if (sequence >= expected) {
            expected = sequence + 1;
        }
    }
    if (expected <= committedThrough) {
        missing.add(new SequenceGap(expected, committedThrough));
    }

    return new IntegrityReport(
            List.copyOf(missing),
            List.copyOf(duplicateSequences),
            List.copyOf(sequenceConflicts),
            List.copyOf(outOfOrder),
            List.copyOf(duplicateEventIds),
            List.copyOf(eventIdConflicts),
            List.copyOf(checksumFailures),
            List.copyOf(outOfRange));
}
}
~~~

Ví dụ dùng record và List.copyOf, yêu cầu Java 16 trở lên. payloadDigest phải được tính từ payload đã đọc, không lấy giá trị do file tự khai báo làm kết quả xác minh. sequenceConflicts và eventIdConflicts tách trường hợp trùng định danh nhưng nội dung khác khỏi duplicate có cùng digest. Đoạn kiểm tra gap tính các sequence thiếu thô; nếu protocol có skip marker, caller phải xác minh marker và loại các range được phép bỏ qua trước khi phân loại gap là missing record.

Đoạn code giữ metadata của toàn bộ dải trong bộ nhớ, phù hợp với một segment vừa phải. Với log rất lớn, nên scan theo luồng, ghi sequence vào cấu trúc ngoài bộ nhớ hoặc chia theo partition để không giữ toàn bộ record trong heap.

## 11. Kiểm tra sequence khi log rất lớn

Một TreeSet hoặc HashMap cho mọi record có thể tốn nhiều heap. Có một số cách:

- **Strict streaming:** nếu file phải tăng liên tục, chỉ cần expectedSequence, sequence trước và một tập nhỏ để nhận diện duplicate gần nhất; dừng khi phát hiện lỗi.
- **BitSet theo cửa sổ:** dùng khi sequence nằm trong một khoảng giới hạn và mật độ record cao.
- **Sorted runs:** ghi các cặp sequence/event ID thành các run đã sắp xếp, rồi merge các run để phát hiện duplicate và gap.
- **Partition:** chia dữ liệu theo stream hoặc shard, kiểm tra từng phạm vi độc lập.
- **External sort:** phù hợp với import không đảm bảo thứ tự và dữ liệu lớn hơn bộ nhớ.

Nếu chỉ cần xác minh append-only log nghiêm ngặt, streaming là đơn giản nhất. Nếu cần xác minh file import có thể đảo thứ tự, phải thu thập và sắp xếp sequence trước khi kết luận gap.

## 12. Sequence bị bỏ qua có chủ đích

Không phải mọi gap đều là mất dữ liệu. Một số protocol cấp số trước khi commit; transaction có thể bị abort và để lại sequence trống. Nếu hệ thống cho phép điều này, phải ghi bằng chứng:

- SKIP record hoặc tombstone cho sequence bị bỏ.
- Abort marker có transaction ID và sequence.
- Manifest khai báo skippedRanges cùng lý do.
- Quy tắc cấp sequence chỉ khi commit, tránh tạo gap do transaction chưa commit.

Ví dụ:

~~~text
100 DATA
101 DATA
102 SKIP (transaction tx-102 aborted)
103 DATA
~~~

Ở đây 102 không phải record nghiệp vụ bị mất nếu SKIP marker hợp lệ theo protocol. Validator phải kiểm tra marker và lý do, không chỉ bỏ qua mọi số thiếu.

Nếu manifest khai báo range bỏ qua, cần xác minh range không giao với record thực tế và không vượt watermark. Không chấp nhận skippedRanges do người dùng tự sửa nếu không có checksum, chữ ký hoặc nguồn có thẩm quyền.

## 13. Watermark và high-water mark

Watermark xác định phạm vi đã được commit hoặc xác nhận hoàn tất. Ví dụ:

~~~json
{
  "streamId": "orders-eu",
  "firstSequence": 100,
  "committedThrough": 150,
  "recordCount": 51
}
~~~

Nếu sequence liên tục từ 100 tới 150, số lượng dự kiến là 51. Nếu có skip marker, recordCount có thể thấp hơn và manifest cần khai báo các range bỏ qua.

Không lấy max(sequence) từ dữ liệu rồi coi đó là committedThrough. Nếu record cuối bị mất, max sequence cũng giảm theo và gap ở cuối sẽ biến mất khỏi phép kiểm tra. Watermark phải được lưu độc lập trong commit metadata hoặc manifest đã được công bố.

## 14. Kiểm tra nhiều segment liên tiếp

Một stream lớn thường được chia thành nhiều segment:

~~~text
segment-0001: 100..199
segment-0002: 200..299
segment-0003: 300..349
~~~

Manifest nên ghi:

| Segment | First sequence | Last sequence | Count | Trạng thái |
|---|---:|---:|---:|---|
| 0001 | 100 | 199 | 100 | Sealed |
| 0002 | 200 | 299 | 100 | Sealed |
| 0003 | 300 | 349 | 50 | Active |

Validator kiểm tra:

- Segment range không overlap.
- Segment tiếp theo bắt đầu đúng sau segment trước, trừ skip range đã khai báo.
- Count khớp range và skip marker.
- Checksum segment khớp manifest.
- Chỉ active segment cuối được phép có tail chưa hoàn tất theo protocol.
- Segment đã sealed không được thay đổi sau khi manifest công bố.

Nếu segment 0002 bị thiếu, manifest hoặc inventory phải phát hiện range 200..299 không có file tương ứng. Nếu chỉ duyệt các file còn lại rồi lấy min/max, ứng dụng có thể không phát hiện segment đã biến mất.

## 15. Phân biệt tail bị ghi dở với record bị mất ở giữa

Với append-only log, process crash có thể làm record cuối bị ghi chưa đủ:

~~~text
100 complete
101 complete
102 partial header/payload
EOF
~~~

Nếu protocol đảm bảo chỉ writer append ở cuối và record 102 chưa được commit, recovery có thể giữ phần log hợp lệ tới 101, cách ly bytes tail và tiếp tục theo quy trình đã thiết kế.

Tình huống khác:

~~~text
100 complete
101 missing
102 complete
103 complete
~~~

Đây không phải tail bị ghi dở. Nó là gap ở giữa phạm vi đã commit và cần điều tra. Không truncate toàn bộ phần sau để che lỗi; cũng không tự tạo record 101 giả.

Nếu log có commit watermark 103, gap 101 phải được xử lý như một lỗi toàn vẹn. Nếu watermark chỉ là 100, record 102 và 103 có thể là dữ liệu chưa được công bố hoặc đến từ nhánh khác; cần xác minh generation trước khi sử dụng.

## 16. Đảm bảo writer không tạo duplicate hoặc out-of-order

Phát hiện ở reader là lớp phòng vệ. Writer cũng cần ngăn lỗi từ nguồn:

- Cấp sequence dưới cùng một lock hoặc sequencer.
- Append record theo đúng thứ tự sequence.
- Ghi một record đầy đủ bằng framing và kiểm soát partial write.
- Force theo durability policy trước khi công bố watermark.
- Dùng event ID ổn định khi retry.
- Chỉ tăng committed watermark sau khi record đã được commit.
- Với nhiều writer, dùng một sequencer chung hoặc tách stream rõ ràng.

Nếu nhiều thread cùng ghi vào một FileChannel, cần điều phối để bytes của hai record không xen kẽ. Một lock chỉ bao quanh việc lấy sequence nhưng không bao quanh append có thể vẫn tạo thứ tự vật lý sai.

Nếu dùng nhiều process, ReentrantLock trong một JVM không đủ. Cần stable lock file và FileLock hoặc một cơ chế sequencing liên tiến trình phù hợp với filesystem triển khai.

## 17. Xử lý duplicate khi nhận lại sự kiện

Retry thường là nguyên nhân hợp lệ khiến cùng event được gửi nhiều lần. Dùng idempotency key:

1. Caller tạo event ID ổn định.
2. Writer kiểm tra event ID đã commit chưa.
3. Nếu đã có cùng digest, trả kết quả cũ mà không append lần nữa.
4. Nếu chưa có, cấp sequence mới và ghi record.
5. Cập nhật event ID index trong cùng transaction hoặc generation.

Nếu event ID đã tồn tại nhưng payload khác, trả conflict và giữ cả bằng chứng để điều tra. Không ghi đè sự kiện cũ.

Index event ID phải được xây dựng từ dữ liệu đã commit và có generation đồng nhất với log. Nếu index bị mất, rebuild từ log; không dùng cache cũ để quyết định uniqueness khi chưa xác minh generation.

## 18. Xử lý dữ liệu sai thứ tự khi import hoặc merge

Import từ nhiều nguồn có thể đến không theo thứ tự. Có thể chấp nhận reorder nếu protocol nói rõ:

1. Đọc record và kiểm tra framing/checksum.
2. Kiểm tra stream ID, sequence range và event ID.
3. Ghi record vào staging.
4. Sắp xếp theo stream ID và sequence.
5. Phát hiện duplicate/conflict.
6. Phát hiện gap theo watermark.
7. Chỉ sau khi validate mới tạo segment đã sắp xếp và manifest.

Không sửa trực tiếp segment đang hoạt động để sắp xếp lại. Tạo generation mới, xác minh rồi công bố bằng manifest. Nếu dữ liệu nguồn không có sequence đáng tin, cần một quy tắc thứ tự nghiệp vụ khác; không tự gán thứ tự dựa trên tên file hoặc thời gian đến.

## 19. Phát hiện lỗi qua nhiều nguồn

Khi có replica hoặc backup, có thể so sánh:

- Dải sequence đã commit của từng replica.
- Event ID và payload digest.
- Segment checksum.
- Manifest generation và watermark.
- Hash chain hoặc Merkle root nếu được dùng.

Một replica có watermark 150 nhưng chỉ có record tới 149 có thể đang thiếu record cuối hoặc chưa hoàn tất replication. Replica có watermark 149 nhưng không có 150 có thể chưa nhận commit mới. Phải so sánh cùng stream, cùng epoch và cùng commit history.

Không tự động chọn replica có số record nhiều nhất. Replica có thể chứa duplicate hoặc record chưa commit. Chọn nguồn phục hồi dựa trên commit metadata, checksum và lịch sử sequence đã xác minh.

## 20. Kiểm tra hash chain và giới hạn của nó

Một log có thể liên kết record với hash của record trước:

~~~text
H0 = hash(header0 + payload0)
H1 = hash(H0 + header1 + payload1)
H2 = hash(H1 + header2 + payload2)
~~~

Nếu một record bị thay đổi hoặc chèn/xóa ở giữa, các hash sau nó sẽ không khớp nếu chain được xác minh tới một anchor đáng tin. Tuy nhiên:

- Hash chain không tự chứng minh record cuối không bị cắt nếu không có expected head hash hoặc watermark bên ngoài.
- Kẻ tấn công có thể tính lại toàn bộ chain nếu có thể sửa cả chain và anchor.
- Hash chain không thay thế event ID, sequence và checksum framing.

Có thể lưu head hash trong manifest đã được bảo vệ hoặc checkpoint ký số. Với hệ thống chỉ cần phát hiện lỗi ngẫu nhiên, CRC32C cộng checksum segment và manifest có thể đủ; chọn mức bảo vệ theo threat model.

## 21. Chính sách khi phát hiện thiếu, lặp hoặc sai thứ tự

Không nên tự động sửa mọi lỗi. Một số chính sách:

| Chính sách | Hành vi | Khi phù hợp |
|---|---|---|
| Strict fail | Không công bố index/snapshot; service not-ready | Dữ liệu cần đầy đủ và có tính kiểm toán |
| Read-only degraded | Cho đọc phần dữ liệu đã xác minh, chặn ghi | Có thể phục vụ một phần với giới hạn rõ |
| Quarantine segment | Cách ly segment lỗi và giữ bằng chứng | Có quy trình repair và audit |
| Restore from backup/replica | Khôi phục range bị thiếu từ nguồn đã xác minh | Có backup/replica đáng tin |
| Rebuild from event source | Tái tạo log từ nguồn sự kiện có sequence/idempotency | Nguồn sự kiện còn đầy đủ |

Duplicate có thể được loại bỏ chỉ khi xác minh hai bản ghi là cùng một event theo idempotency key và digest. Gap phải được bổ sung từ nguồn có thẩm quyền hoặc được giải thích bằng skip marker. Out-of-order có thể được sắp xếp trong một import staging area nếu protocol cho phép; không âm thầm reorder log đã commit.

## 22. Repair phải tạo generation mới

Khi cần sửa dữ liệu đã công bố:

1. Giữ nguyên segment và manifest cũ để audit.
2. Ghi nhận incident ID và range lỗi.
3. Lấy bản ghi thay thế từ backup, replica hoặc nguồn có thẩm quyền.
4. Kiểm tra sequence, event ID, checksum và quan hệ nghiệp vụ.
5. Tạo segment/generation mới trong vùng staging.
6. Ghi manifest mới, bao gồm nguồn repair và watermark.
7. Xác minh toàn bộ range bị ảnh hưởng và các range lân cận.
8. Công bố generation mới qua commit pointer.
9. Giữ generation cũ theo retention.

Không mở file đã sealed và sửa tại chỗ. Việc thay đổi segment cũ làm mất khả năng tái dựng chính xác trạng thái trước repair và có thể ảnh hưởng reader đang mở.

## 23. Không nhầm duplicate vật lý với duplicate nghiệp vụ

Hai record có payload giống nhau chưa chắc là duplicate. Ví dụ, hai đơn hàng khác nhau có thể cùng số tiền và cùng sản phẩm. Ngược lại, cùng một event ID có thể được serialize khác nhau do field không ổn định hoặc format version.

Quy tắc dedup nên dựa trên:

- Event ID ổn định do producer tạo.
- Stream ID hoặc tenant scope.
- Transaction ID nếu sự kiện thuộc transaction.
- Payload digest sau canonicalization có version.
- Trạng thái commit và nguồn gốc record.

Không dùng hash payload làm khóa duy nhất nếu hai sự kiện hợp lệ có thể có nội dung giống nhau. Không dùng event ID toàn cục nếu phạm vi thực tế chỉ unique trong một tenant mà không thêm tenant ID vào khóa.

## 24. Kiểm tra manifest trước khi mở reader

Manifest segment có thể chứa:

~~~json
{
  "manifestVersion": 1,
  "streamId": "orders-eu",
  "epoch": 4,
  "committedThrough": 349,
  "segments": [
    {
      "path": "segment-0001.log",
      "firstSequence": 100,
      "lastSequence": 199,
      "recordCount": 100,
      "sha256": "..."
    },
    {
      "path": "segment-0002.log",
      "firstSequence": 200,
      "lastSequence": 299,
      "recordCount": 100,
      "sha256": "..."
    },
    {
      "path": "segment-0003.log",
      "firstSequence": 300,
      "lastSequence": 349,
      "recordCount": 50,
      "sha256": "..."
    }
  ]
}
~~~

Reader cần kiểm tra:

- Stream ID và epoch nhất quán.
- Segment path nằm trong root được phép.
- Range không overlap.
- Gap chỉ tồn tại nếu có skip marker hợp lệ.
- Record count khớp range sau khi tính skip.
- Last sequence cuối cùng khớp committedThrough.
- Checksum segment đúng.
- Segment sealed không thay đổi sau khi manifest công bố.

Nếu manifest chỉ liệt kê các segment còn tồn tại mà không ghi expected range hoặc watermark độc lập, việc mất cả segment có thể không được phát hiện. Manifest phải phản ánh phạm vi commit đã được xác nhận.

## 25. Readiness và xây dựng index

Không công bố index hoặc đánh dấu service READY trước khi integrity validation đạt:

~~~text
Read CURRENT / manifest
       |
       v
Verify segment files and checksums
       |
       v
Scan framing and parse records
       |
       v
Check sequence, gaps, duplicates, order
       |
       v
Check cross-record invariants
       |
       v
Build immutable index snapshot
       |
       v
Publish index and mark READY
~~~

Nếu validation phát hiện lỗi, giữ candidate index ở trạng thái chưa công bố. Với degraded mode, index phải ghi rõ các range không thể phục vụ. Reader không được nhận kết quả như thể dữ liệu đầy đủ.

Index cần mang stream ID, epoch và committedThrough tương ứng. Khi generation của dữ liệu thay đổi, index cũ không được dùng để chứng minh sequence mới đã tồn tại.

## 26. Kiểm thử phát hiện thiếu, lặp và sai thứ tự

Một bộ test nên có:

- Sequence liên tục từ firstExpected tới committedThrough.
- Thiếu một record ở giữa.
- Thiếu record cuối nhưng watermark vẫn bao gồm nó.
- Sequence duplicate với payload giống nhau.
- Sequence duplicate với payload khác nhau.
- Event ID duplicate ở hai sequence.
- Event ID duplicate nhưng payload khác.
- Record sai thứ tự nhưng không thiếu sequence.
- Vừa thiếu vừa duplicate.
- Skip marker hợp lệ và skip marker sai.
- Segment thiếu khỏi manifest inventory.
- Hai segment overlap sequence range.
- Gap giữa hai segment.
- Checksum record sai.
- Checksum segment sai.
- File bị truncate ở tail.
- File bị truncate giữa segment đã sealed.
- Watermark thấp hơn hoặc cao hơn dữ liệu thực tế.
- Hai partition có sequence giống nhau nhưng stream ID khác nhau.
- Sequence reset nhưng epoch không đổi.
- Import nhiều file với thứ tự tên file khác thứ tự sequence.

Test cần xác minh cả kết quả phân loại lẫn hành vi service: strict fail, degraded, quarantine hoặc repair. Đặc biệt, test thiếu record cuối phải chứng minh watermark độc lập phát hiện gap; chỉ dùng max sequence từ file sẽ không bắt được trường hợp này.

## 27. Quan sát và chẩn đoán

Metric hữu ích:

| Metric | Ý nghĩa |
|---|---|
| records_scanned | Tổng record đã scan |
| sequence_gaps | Số gap được phát hiện |
| missing_sequence_count | Tổng sequence thiếu trong committed range |
| duplicate_sequences | Số sequence xuất hiện nhiều lần |
| duplicate_event_ids | Số event ID bị lặp |
| out_of_order_records | Số record sai thứ tự vật lý |
| checksum_failures | Số record/segment checksum sai |
| invalid_record_frames | Số frame không parse được |
| active_watermark | Watermark đang được xác minh |
| integrity_validation_duration | Thời gian kiểm tra |
| quarantined_segments | Số segment bị cách ly |

Log nên ghi stream ID, epoch, segment ID, sequence range, event ID đã che nếu cần, transaction ID, checksum và incident ID. Không ghi toàn bộ payload nhạy cảm.

Khi phát hiện gap, log khoảng thiếu gọn như 102..109 thay vì tạo một log cho từng sequence nếu range lớn. Cần giới hạn kích thước chẩn đoán để một file lỗi không tạo hàng triệu log entries.

## 28. Những sai lầm thường gặp

- **Chỉ đếm số bản ghi:** count đúng vẫn có thể chứa duplicate và thiếu một record khác. Kiểm tra sequence và event ID.
- **Lấy max sequence làm watermark:** mất record cuối có thể không tạo gap theo phép kiểm tra sai này. Lưu committedThrough độc lập.
- **Dùng timestamp để sắp xếp:** đồng hồ có thể lệch và event đến muộn. Dùng sequence trong phạm vi stream.
- **So sánh sequence giữa các stream:** các sequence độc lập không có cùng namespace. Luôn kèm stream ID/epoch.
- **Bỏ qua gap vì nghĩ sequence có thể nhảy:** cần skip marker hoặc protocol ghi rõ sequence được phép bỏ.
- **Tự xóa duplicate:** có thể xóa hai sự kiện hợp lệ hoặc che conflict. So sánh event ID, digest và transaction.
- **Reorder log đã commit âm thầm:** thay đổi lịch sử quan sát được. Import/rebuild trong generation mới và audit.
- **Chỉ kiểm tra CRC:** checksum không phát hiện record bị mất nếu các record còn lại đều hợp lệ.
- **Chỉ kiểm tra từng segment:** có thể bỏ sót gap hoặc overlap giữa segment.
- **Sửa sealed segment tại chỗ:** làm mất khả năng audit và có thể ảnh hưởng reader. Tạo generation mới.
- **Mở READY trước validation:** request có thể đọc index thiếu hoặc sai. Chỉ publish index sau kiểm tra.

## 29. Quy trình vận hành đề xuất

Một quy trình kiểm tra toàn vẹn có thể thực hiện:

1. Đọc manifest và lấy stream ID, epoch, firstSequence, committedThrough.
2. Xác minh danh sách segment, range, count và checksum.
3. Đọc từng record theo framing có giới hạn.
4. Xác minh CRC/checksum và schema.
5. Kiểm tra sequence thuộc đúng stream và epoch.
6. Phát hiện duplicate sequence và duplicate event ID.
7. Kiểm tra thứ tự vật lý nếu stream yêu cầu append-only.
8. Tính gap trong committed range, tính đến skip marker hợp lệ.
9. Kiểm tra quan hệ nghiệp vụ giữa các record.
10. Phân loại lỗi là corruption, conflict, gap, duplicate hay out-of-order.
11. Chọn strict fail, degraded, quarantine hoặc restore theo policy.
12. Nếu repair, tạo segment/generation mới và ghi audit metadata.
13. Xây immutable index từ dữ liệu đã xác minh.
14. Publish index và mở readiness khi watermark cùng generation khớp.
15. Ghi metric, incident và kết quả validation.

## Kết luận

Phát hiện bản ghi bị thiếu, lặp hoặc sai thứ tự cần một giao thức định danh và commit rõ ràng. Sequence phải có phạm vi stream/epoch và watermark độc lập; event ID nhận diện retry; framing và checksum kiểm tra tính toàn vẹn của bytes. Validator kiểm tra thứ tự vật lý, duplicate sequence, duplicate event ID, gap trong committed range và các range giữa segment. Gap chỉ được chấp nhận khi có skip marker hợp lệ; duplicate chỉ được deduplicate khi idempotency key và nội dung xác nhận cùng một sự kiện. Khi dữ liệu đã công bố bị lỗi, hãy giữ bằng chứng, phục hồi từ nguồn đáng tin và tạo generation mới thay vì sửa segment sealed tại chỗ.
