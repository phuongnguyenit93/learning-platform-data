# Phục hồi giao dịch chưa hoàn tất theo giao thức đã thiết kế

Process có thể dừng ở bất kỳ thời điểm nào: khi đang ghi tệp tạm, sau khi force nội dung, giữa lúc tạo manifest, ngay trước khi thay con trỏ CURRENT hoặc ngay sau khi thay con trỏ nhưng trước khi ghi nhận kết quả vào journal. Khi khởi động lại, ứng dụng phải xác định giao dịch nào đã commit, giao dịch nào chưa commit và dữ liệu nào cần được làm lại hoặc loại bỏ.

Phục hồi sau sự cố (crash recovery) là quá trình đưa kho dữ liệu trở về một trạng thái nhất quán theo giao thức đã định. Việc phục hồi không thể chỉ dựa vào tên tệp, thời gian sửa đổi hoặc việc một thư mục generation có vẻ đầy đủ. Nó phải dựa trên các dấu mốc bền vững như journal record, manifest, generation, commit sequence và con trỏ hiện hành.

Trong lưu trữ bền vững bằng tệp trong Java, một thiết kế phù hợp là ghi nội dung mới vào vùng staging hoặc blob bất biến, xác minh nội dung, ghi manifest cho candidate generation, lưu ý định commit một cách bền vững rồi công bố CURRENT bằng cơ chế thay thế đã được kiểm thử. Khi restart, recovery đối chiếu journal với CURRENT và manifest để quyết định redo, abort hoặc dừng để xử lý conflict.

## 1. Mục tiêu của crash recovery

Recovery cần trả lời được bốn câu hỏi:

1. Giao dịch nào đã được bắt đầu?
2. Giao dịch nào đã chuẩn bị đủ dữ liệu để commit?
3. Điểm commit đã xảy ra hay chưa?
4. Những tệp hoặc metadata nào cần hoàn tất, giữ lại, cách ly hoặc thu hồi?

Một giao dịch nhiều tệp chỉ được xem là commit khi điểm công bố chung của nó đã được xác nhận. Nếu hệ thống dùng generation và manifest, điểm đó thường là CURRENT trỏ tới manifest của generation mới. Việc một blob hoặc manifest đã tồn tại chưa chứng minh giao dịch đã commit.

Các mục tiêu cụ thể:

- Không công bố một tập tệp chỉ được ghi một phần.
- Không bỏ mất giao dịch đã commit chỉ vì process dừng trước khi ghi log kết quả.
- Không thực hiện một giao dịch chưa có quyết định commit bền vững.
- Có thể chạy recovery nhiều lần mà không nhân đôi thay đổi.
- Phát hiện journal, manifest hoặc blob bị hỏng thay vì âm thầm bỏ qua.
- Chỉ mở readiness cho request sau khi trạng thái lưu trữ đã được xác minh.

## 2. Phân biệt prepare, commit và cleanup

Một giao dịch cần chia thành các giai đoạn có ranh giới rõ ràng:

~~~text
BEGIN
  |
  v
PREPARE
  - ghi tệp/blob mới
  - xác minh checksum và schema
  - tạo manifest candidate
  - force dữ liệu cần thiết
  |
  v
PREPARED
  |
  v
COMMIT INTENT
  - ghi quyết định commit vào journal
  - force journal
  |
  v
PUBLISH
  - thay CURRENT bằng candidate pointer
  |
  v
COMMITTED
  - đối chiếu pointer thực tế
  - ghi terminal record vào journal
  |
  v
CLEANUP
  - dọn staging/orphan sau retention
~~~

Ba giai đoạn có ý nghĩa khác nhau:

| Giai đoạn | Ý nghĩa | Có được reader coi là dữ liệu hiện hành? |
|---|---|---|
| Prepare | Nội dung mới đang được tạo và xác minh | Không |
| Commit | Con trỏ chung đã chuyển sang generation mới | Có |
| Cleanup | Thu hồi dữ liệu không còn được tham chiếu | Không làm thay đổi quyết định commit |

Không xóa dữ liệu cũ trước khi commit mới được xác minh. Cleanup có thể chạy sau, retry nhiều lần và không được làm thay đổi trạng thái transaction đã commit.

## 3. Chọn một điểm commit có thể kiểm tra

Với giao thức generation/manifest, CURRENT là điểm công bố:

~~~text
CURRENT -> generation 70

Transaction tx-71:
  blobs đã ghi và force
  manifest generation 71 đã xác minh
  journal đã ghi COMMIT_INTENT

Atomic replace CURRENT:
  CURRENT -> generation 71

Transaction tx-71 được commit
~~~

Recovery không cần đoán dựa trên timestamp. Nó kiểm tra CURRENT:

- Nếu CURRENT trỏ đúng generation và transaction ID của candidate, commit đã xảy ra.
- Nếu CURRENT vẫn trỏ base generation, commit chưa được công bố.
- Nếu CURRENT trỏ một generation khác, cần kiểm tra quan hệ generation cha và commit sequence; không được tự ghi đè con trỏ mới.

Nếu hệ thống dùng một giao thức khác, chẳng hạn journal redo/undo trên các tệp mutable, phải xác định rõ commit record hoặc transaction marker tương đương. Không được trộn hai định nghĩa commit trong cùng một kho dữ liệu.

## 4. State machine của transaction

Một state machine tối thiểu:

~~~text
NEW
 |
 v
PREPARING
 |
 v
PREPARED
 |
 v
COMMITTING
 |
 v
COMMITTED

PREPARING / PREPARED
       |
       +----> ABORTED

COMMITTING
       |
       +----> CONFLICT (chỉ khi không thể xác nhận hoặc tiếp tục an toàn)
~~~

Ý nghĩa:

| State | Bằng chứng cần có | Hành động recovery |
|---|---|---|
| NEW | Transaction ID và base generation | Bỏ transaction rỗng hoặc tiếp tục nếu protocol cho phép |
| PREPARING | Một phần staging/blob | Không publish; cleanup hoặc tiếp tục theo checkpoint đã xác minh |
| PREPARED | Candidate manifest và mọi blob hợp lệ | Chưa commit nếu chưa có commit intent |
| COMMITTING | Commit intent đã được force | Đối chiếu CURRENT; redo publish hoặc hoàn tất ghi nhận |
| COMMITTED | CURRENT xác nhận candidate | Giữ generation; cleanup sau |
| ABORTED | Quyết định abort bền vững | Dọn candidate theo retention |
| CONFLICT | Base hoặc invariant không còn hợp lệ | Không tự publish; cần rebase hoặc xử lý riêng |

State trong journal là bằng chứng về tiến trình, nhưng không phải tất cả state đều có quyền quyết định trạng thái cuối. Đặc biệt, một record COMMITTING có thể đã được ghi bền vững trong khi CURRENT chưa được thay, hoặc CURRENT đã được thay nhưng record COMMITTED chưa kịp ghi. Recovery phải đối chiếu journal với commit point thực tế.

## 5. Journal phải ghi được tới đâu?

Journal append-only giúp recovery biết transaction đã đi qua các bước nào. Một record có thể chứa:

| Trường | Mục đích |
|---|---|
| formatVersion | Version framing và schema journal |
| recordSequence | Thứ tự record trong journal |
| transactionId | Nhận diện giao dịch |
| recordType | BEGIN, PREPARED, COMMIT_INTENT, COMMITTED, ABORTED |
| baseGeneration | Generation mà transaction đọc |
| targetGeneration | Generation candidate |
| commitSequence | Thứ tự commit dự kiến |
| manifestPath | Đường dẫn manifest candidate |
| manifestDigest | Xác minh manifest |
| payloadLength | Độ dài payload |
| checksum | Phát hiện record hỏng hoặc ghi dở |

Không lưu một object Java tùy ý rồi giả định serialization luôn tương thích giữa các phiên bản ứng dụng. Định dạng journal cần có framing, encoding, version và giới hạn kích thước rõ ràng.

## 6. Quy tắc ghi journal bền vững

Một record commit intent phải được ghi và force trước khi ứng dụng bắt đầu công bố CURRENT:

1. Serialize record theo format version.
2. Ghi header gồm magic, version, record type và payload length.
3. Ghi transaction ID và payload.
4. Ghi checksum.
5. Force journal channel theo chính sách durability.
6. Chỉ sau khi force thành công mới thực hiện publish.

Thứ tự này tạo ra quy tắc:

~~~text
COMMIT_INTENT durable
        happens-before
CURRENT publication
~~~

Nếu CURRENT được thay trước khi COMMIT_INTENT bền vững, crash có thể để lại một generation mới được công bố nhưng journal không có bằng chứng về quyết định commit. Điều đó khiến recovery khó phân biệt commit hợp lệ với trạng thái bất thường.

Nếu journal được buffer trong ứng dụng, phải flush buffer tới FileChannel trước khi gọi force. Đóng stream không thay thế cho yêu cầu force tại đúng ranh giới commit.

## 7. Phân biệt record bị ghi dở và journal bị hỏng

Journal append-only có thể kết thúc bằng một record chưa ghi đủ khi process hoặc máy dừng đột ngột. Reader cần phân biệt:

- Header cuối bị thiếu.
- Payload cuối ngắn hơn payloadLength.
- Checksum cuối không khớp.
- Record lỗi nằm giữa journal, sau đó vẫn còn bytes hoặc record khác.

Chính sách:

| Tình huống | Xử lý |
|---|---|
| EOF ngay sau một record hợp lệ | Journal kết thúc bình thường |
| EOF trong header cuối | Xem là torn tail; giữ offset cuối hợp lệ |
| EOF trong payload cuối | Xem là torn tail; giữ offset cuối hợp lệ |
| Checksum sai ở record cuối | Cách ly hoặc dừng theo format; chỉ truncate nếu protocol xác định đây là tail chưa hoàn tất và có bằng chứng độ dài |
| Checksum sai ở giữa journal | Corruption; dừng recovery và bảo toàn artifact |
| Record sequence lặp hoặc nhảy sai quy tắc | Corruption hoặc protocol conflict |

Không được quét tìm magic bytes rồi bỏ qua vùng lỗi để tiếp tục như thể journal vẫn đúng. Một byte hỏng có thể làm lệch framing và khiến recovery đọc nhầm transaction.

Nếu chỉ có một tail chưa hoàn tất, ứng dụng có thể truncate về offset cuối của record hợp lệ sau khi đã giữ bản sao hoặc ghi nhận chẩn đoán theo chính sách. Không truncate khi chưa xác định chắc chắn ranh giới record.

## 8. Khởi động recovery dưới một khóa độc quyền

Recovery không nên chạy đồng thời với writer khác. Trước khi đọc và sửa journal hoặc CURRENT:

1. Tạo hoặc mở stable recovery lock file.
2. Lấy local mutex trong JVM.
3. Lấy FileLock độc quyền giữa các process.
4. Chặn request ghi và giữ service ở trạng thái not-ready.
5. Chạy recovery theo đúng thứ tự.
6. Xác minh CURRENT, manifest và dữ liệu cần thiết.
7. Ghi nhận kết quả recovery bền vững.
8. Nhả khóa và chỉ sau đó mới mở readiness.

Lock file phải có đường dẫn ổn định, tách biệt với data file hoặc CURRENT có thể được thay thế. Không xóa hoặc rename lock file để xử lý stale lock. Nếu một writer không tuân thủ cùng protocol, FileLock không thể bảo vệ kho dữ liệu trước writer đó trên filesystem dùng advisory locking.

## 9. Thứ tự recovery tổng quát

Một trình tự có thể triển khai:

~~~text
Process starts
    |
    v
Acquire recovery lock
    |
    v
Set readiness = NOT_READY
    |
    v
Validate storage root and CURRENT
    |
    v
Read journal to last valid record
    |
    v
Reconcile every non-terminal transaction
    |
    v
Verify active manifest and referenced files
    |
    v
Rebuild derived indexes/caches
    |
    v
Persist recovery completion marker
    |
    v
Release lock and set readiness = READY
~~~

Recovery marker có thể ghi generation đã xác minh, journal sequence cuối và thời điểm hoàn tất. Marker chỉ là thông tin hỗ trợ; mỗi lần khởi động vẫn phải kiểm tra các invariant cần thiết và không được tin marker nếu CURRENT hoặc journal đã thay đổi sau đó.

## 10. Thuật toán quyết định cho một transaction chưa hoàn tất

Giả sử transaction lưu:

- baseGeneration và baseCommitSequence;
- targetGeneration và targetCommitSequence;
- transactionId;
- manifestDigest;
- state cuối cùng trong journal.

Recovery đọc CURRENT và áp dụng:

| CURRENT thực tế | Journal state | Quyết định |
|---|---|---|
| Trỏ candidate đúng transaction | COMMITTING | Commit đã xảy ra; ghi bổ sung COMMITTED |
| Trỏ candidate đúng transaction | COMMITTED | Xác minh idempotent, không làm lại dữ liệu |
| Vẫn trỏ base generation | COMMITTING | Xác minh candidate; nếu intent và mọi artifact hợp lệ, redo publish |
| Vẫn trỏ base generation | PREPARED | Chưa có commit intent bền vững; abort candidate theo protocol mặc định |
| Vẫn trỏ base generation | PREPARING | Không publish; cleanup staging hoặc resume từ checkpoint hợp lệ |
| Trỏ generation hậu duệ có chain chứa candidate | COMMITTING | Transaction đã commit rồi được generation mới hơn kế thừa; hoàn tất metadata |
| Trỏ generation khác không có quan hệ hậu duệ xác minh được | Bất kỳ | Conflict/unknown; không tự ghi đè CURRENT |

Đừng chỉ so sánh số generation. Phải xác minh transaction ID, manifest digest và quan hệ parent/ancestor. Một generation có sequence lớn hơn nhưng không kế thừa candidate có thể đến từ một writer khác hoặc một kho dữ liệu đã bị thay thế.

## 11. Khi nào recovery thực hiện redo?

Redo là thực hiện lại một hành động đã có quyết định commit bền vững nhưng chưa hoàn tất trên storage.

Trong giao thức manifest:

- COMMIT_INTENT đã được force.
- Candidate manifest và mọi blob đã được xác minh.
- CURRENT vẫn trỏ base generation.
- Base generation vẫn là active generation.

Recovery có thể công bố lại pointer candidate. Nếu publish operation đã xảy ra nhưng process không nhận được kết quả, đọc CURRENT trước; nếu pointer đã trỏ candidate thì không publish lần nữa.

Redo phải idempotent. Việc chạy hai lần không tạo thêm transaction, không cấp sequence mới và không thay đổi nội dung blob. Transaction ID và commit sequence giữ nguyên trong lần recovery.

## 12. Khi nào recovery thực hiện abort?

Nếu transaction mới chỉ ở PREPARING hoặc PREPARED và chưa có COMMIT_INTENT bền vững, protocol mặc định coi transaction chưa được commit. Recovery giữ nguyên CURRENT cũ và đánh dấu candidate là abandoned/ABORTED. Nếu ứng dụng có yêu cầu nghiệp vụ tiếp tục một candidate đã PREPARED, nó phải tạo quyết định commit mới và force COMMIT_INTENT trước khi publish; không suy ra quyết định đó chỉ từ sự tồn tại của candidate.

Cleanup staging không nên xóa ngay trong lúc xác định trạng thái. Đầu tiên ghi nhận quyết định abort bền vững; sau đó cleanup theo retention. Nếu process dừng giữa cleanup, lần recovery tiếp theo có thể tiếp tục.

Không abort transaction chỉ vì thiếu record COMMITTED. Nếu COMMIT_INTENT đã được force và CURRENT đã trỏ candidate, transaction đã commit dù terminal journal record chưa được ghi.

## 13. Trạng thái COMMITTING và kết quả publish không rõ ràng

Một tình huống thường gặp:

1. Journal ghi COMMIT_INTENT và force thành công.
2. Writer gọi atomic move để thay CURRENT.
3. Hệ điều hành/provider thực hiện move.
4. Lỗi I/O hoặc process dừng trước khi writer ghi COMMITTED.

Khi restart, journal vẫn ghi COMMITTING. Recovery phải đọc CURRENT:

- Nếu transactionId, generation và manifest digest khớp candidate, ghi COMMITTED.
- Nếu CURRENT vẫn là base, xác minh candidate rồi redo publish.
- Nếu CURRENT là generation hậu duệ, xác minh chain và đánh dấu transaction đã được kế thừa.
- Nếu CURRENT không đọc được hoặc không thể xác định quan hệ, dừng và báo trạng thái UNKNOWN.

Không tự retry bằng cách ghi pointer mới với sequence khác. Điều đó có thể tạo hai commit logic cho cùng một transaction.

## 14. Java: mô hình dữ liệu cho quyết định recovery

Ví dụ dùng record và enum để mô tả thông tin đã đọc từ journal và CURRENT:

~~~java
enum TxState {
    PREPARING,
    PREPARED,
    COMMITTING,
    COMMITTED,
    ABORTED
}

enum RecoveryAction {
    MARK_COMMITTED,
    REPUBLISH_CANDIDATE,
    ABORT_CANDIDATE,
    ALREADY_TERMINAL,
    CONFLICT,
    UNKNOWN
}

record TxRecord(
        String transactionId,
        TxState state,
        long baseSequence,
        String baseGeneration,
        long targetSequence,
        String targetGeneration,
        String manifestDigest) {
}

record CurrentPointer(
        long commitSequence,
        String generation,
        String transactionId,
        String manifestDigest) {
}
~~~

Ví dụ dùng record (Java 16 trở lên) và switch expression (Java 14 trở lên); nếu dự án dùng Java 11, thay record bằng class bất biến và switch expression bằng switch statement. Hàm quyết định sau minh họa các trường hợp trực tiếp. Việc xác minh chain hậu duệ và checksum phải được thực hiện bởi repository trước khi gọi hàm:

~~~java
static RecoveryAction decide(
        TxRecord tx,
        CurrentPointer current,
        boolean currentDescendsFromCandidate) {

    boolean pointsToCandidate =
            tx.transactionId().equals(current.transactionId())
            && tx.targetGeneration().equals(current.generation())
            && tx.manifestDigest().equals(current.manifestDigest());

    if (pointsToCandidate) {
        if (tx.state() == TxState.ABORTED) {
            return RecoveryAction.CONFLICT;
        }
        return tx.state() == TxState.COMMITTED
                ? RecoveryAction.ALREADY_TERMINAL
                : RecoveryAction.MARK_COMMITTED;
    }

    if (currentDescendsFromCandidate) {
        return tx.state() == TxState.ABORTED
                ? RecoveryAction.CONFLICT
                : RecoveryAction.MARK_COMMITTED;
    }

    boolean stillAtBase =
            tx.baseSequence() == current.commitSequence()
            && tx.baseGeneration().equals(current.generation());

    if (!stillAtBase) {
        return RecoveryAction.CONFLICT;
    }

    return switch (tx.state()) {
        case COMMITTING -> RecoveryAction.REPUBLISH_CANDIDATE;
        case PREPARING, PREPARED -> RecoveryAction.ABORT_CANDIDATE;
        case COMMITTED -> RecoveryAction.UNKNOWN;
        case ABORTED -> RecoveryAction.ALREADY_TERMINAL;
    };
}
~~~

Đây là phần quyết định thuần dựa trên metadata đã xác minh, không tự đọc tệp hay thực hiện publish. currentDescendsFromCandidate chỉ được true sau khi đã đọc và xác minh chuỗi manifest cha từ CURRENT tới candidate. Nếu pointer thiếu transactionId, cần so sánh các trường commit metadata tương đương đã được định nghĩa trong format, không tự suy luận từ tên generation.

## 15. Thực hiện recovery theo hướng idempotent

Một hàm recovery cần kiểm tra trạng thái trước mỗi thao tác:

~~~java
static void recoverOne(
        TxRecord tx,
        CurrentPointer current,
        RecoveryRepository repository) throws IOException {

    RecoveryAction action = decide(
            tx,
            current,
            repository.currentDescendsFrom(tx));

    switch (action) {
        case MARK_COMMITTED -> {
            repository.verifyPublishedCandidate(tx);
            repository.appendCommittedIfAbsent(tx);
        }
        case REPUBLISH_CANDIDATE -> {
            repository.verifyPreparedCandidate(tx);
            repository.publishIfCurrentStillAtBase(tx);
            repository.verifyPublishedCandidate(tx);
            repository.appendCommittedIfAbsent(tx);
        }
        case ABORT_CANDIDATE -> {
            repository.appendAbortedIfAbsent(tx);
            repository.scheduleCandidateCleanup(tx);
        }
        case ALREADY_TERMINAL -> {
            // Không cần thay đổi dữ liệu.
        }
        case CONFLICT, UNKNOWN ->
                throw new IOException(
                        "Không thể tự động recovery transaction "
                        + tx.transactionId() + ": " + action);
    }
}
~~~

RecoveryRepository là interface minh họa các thao tác storage cụ thể của ứng dụng. publishIfCurrentStillAtBase phải kiểm tra CURRENT dưới commit lock và không được ghi đè nếu base đã đổi. appendCommittedIfAbsent và appendAbortedIfAbsent phải idempotent theo transactionId và record type.

Nếu recovery dừng sau publish nhưng trước append COMMITTED, lần chạy sau sẽ thấy CURRENT trỏ candidate và chỉ bổ sung terminal record. Nếu recovery dừng sau append ABORTED nhưng trước cleanup, lần sau chỉ tiếp tục cleanup.

## 16. Kiểm tra manifest và dữ liệu trước khi redo

Không publish một candidate chỉ vì journal có COMMIT_INTENT. Recovery cần xác minh:

- Manifest tồn tại và đúng digest đã ghi trong journal.
- Manifest có đúng transactionId, base generation và target generation.
- Mọi blob được tham chiếu đều tồn tại.
- Kích thước và checksum blob khớp manifest.
- Schema version được hỗ trợ.
- Các logical path không thoát khỏi root.
- Các invariant xuyên tệp vẫn đúng.
- Commit sequence phù hợp với base và quy tắc cấp sequence.

Nếu bất kỳ artifact nào thiếu hoặc hỏng, không publish candidate. Ghi nhận corruption, giữ nguyên CURRENT hợp lệ gần nhất và chuyển service sang not-ready hoặc degraded theo chính sách.

## 17. Đọc CURRENT và xử lý pointer lỗi

CURRENT là nguồn quyết định snapshot hiện hành. Recovery phải phân biệt:

- File không tồn tại.
- File rỗng.
- File có framing không hợp lệ.
- Checksum sai.
- Manifest path không tồn tại.
- Manifest tồn tại nhưng digest không khớp.
- Lỗi quyền hoặc I/O tạm thời.

Không coi mọi lỗi đọc CURRENT là “chưa có dữ liệu”. Nếu kho đã từng có commit mà CURRENT biến mất, đây là tình huống cần phục hồi từ pointer backup hoặc bản sao lưu đã xác minh.

Nếu có CURRENT.prev hoặc hai slot pointer, xác minh từng pointer, manifest và dữ liệu được tham chiếu. Chỉ chọn pointer hợp lệ theo quy tắc sequence và chain đã định. Nếu không có pointer nào chứng minh được trạng thái commit, dừng và yêu cầu quy trình recovery thủ công.

## 18. Recovery của journal append-only

Khi đọc journal:

1. Bắt đầu từ offset 0.
2. Kiểm tra magic và format version.
3. Đọc record header và payload length có giới hạn.
4. Kiểm tra đủ bytes trước khi cấp phát payload.
5. Xác minh checksum.
6. Kiểm tra record sequence tăng đúng quy tắc.
7. Cập nhật transaction state map.
8. Ghi nhớ offset cuối cùng của record hợp lệ.

Payload length phải bị giới hạn để journal lỗi không khiến ứng dụng cấp phát bộ nhớ quá lớn. Không dùng độ dài từ file mà không kiểm tra âm, overflow hoặc vượt giới hạn cấu hình.

Nếu phát hiện tail chưa hoàn tất, có thể lưu phần bytes đó vào file chẩn đoán và truncate về validEndOffset theo protocol. Nếu lỗi nằm giữa journal, không tiếp tục bỏ qua record; dừng và giữ nguyên journal để điều tra.

## 19. Snapshot journal để rút ngắn recovery

Journal có thể tăng rất lớn. Ứng dụng có thể tạo recovery checkpoint hoặc snapshot của transaction metadata:

- Ghi checkpoint chứa journal sequence cuối đã áp dụng.
- Ghi trạng thái các transaction chưa terminal.
- Force checkpoint.
- Công bố checkpoint bằng tệp tạm và atomic move.
- Chỉ sau khi checkpoint được xác minh mới archive hoặc truncate journal cũ theo retention.

Checkpoint phải có checksum, format version và sequence. Nếu checkpoint hỏng, có thể đọc lại journal từ một checkpoint cũ hoặc từ đầu nếu journal còn đầy đủ.

Không truncate journal trước khi checkpoint mới bền vững và đã được xác minh. Nếu checkpoint được công bố nhưng journal cũ bị xóa quá sớm và checkpoint lại hỏng, hệ thống có thể mất toàn bộ bằng chứng recovery.

## 20. Phục hồi dữ liệu mutable bằng undo/redo

Không phải kho dữ liệu nào cũng dùng immutable generation. Nếu giao thức ghi trực tiếp lên data file, journal cần chứa đủ thông tin để undo hoặc redo:

| Kiểu | Dữ liệu cần lưu | Cách phục hồi |
|---|---|---|
| Undo logging | Giá trị cũ hoặc bản sao trước cập nhật | Hoàn tác transaction chưa commit |
| Redo logging | Giá trị mới hoặc operation có thể phát lại | Phát lại transaction đã commit |
| Undo/redo logging | Cả giá trị cũ và mới | Undo giao dịch chưa commit, redo giao dịch đã commit |

WAL yêu cầu log record liên quan phải bền vững trước khi data page/file tương ứng được ghi theo giao thức. Nếu data được ghi trước log cần thiết, crash có thể khiến recovery không biết phải hoàn tác hoặc phát lại điều gì.

Với nhiều tệp, undo/redo phải có transaction ID và record commit chung. Nếu mỗi tệp có log riêng nhưng không có một quyết định commit chung, các tệp có thể được phục hồi về các trạng thái khác nhau.

Nếu đã chọn giao thức generation/manifest, không áp dụng thêm một undo protocol độc lập lên các blob bất biến. Chỉ cleanup candidate chưa được tham chiếu; không sửa nội dung generation đã commit.

## 21. Giao dịch có side effect bên ngoài

Commit một manifest chỉ kiểm soát dữ liệu trong kho tệp. Nó không tự bảo đảm một email, webhook hoặc yêu cầu thanh toán bên ngoài được thực hiện đúng một lần.

Nếu transaction cần phát sự kiện:

- Ghi outbox event vào cùng generation/manifest như dữ liệu nghiệp vụ.
- Sau commit, worker đọc outbox và gửi event.
- Dùng transactionId/eventId làm idempotency key.
- Ghi nhận trạng thái gửi và retry theo backoff.
- Consumer cũng phải xử lý duplicate event.

Không gửi sự kiện trước khi dữ liệu commit rồi hy vọng có thể rollback tác động bên ngoài nếu process dừng. Recovery cần có thể xác định event nào đã được commit vào outbox và event nào còn phải phát.

## 22. Recovery nhiều transaction theo thứ tự

Nếu journal có nhiều transaction:

1. Đọc record theo recordSequence.
2. Gom record theo transactionId.
3. Xác minh thứ tự phụ thuộc giữa các transaction.
4. Đối chiếu CURRENT với commit sequence hiện hành.
5. Xử lý transaction theo thứ tự commit logic hoặc dependency chain.
6. Không redo transaction cũ nếu CURRENT đã vượt qua nó mà không xác minh ancestry.
7. Ghi terminal state idempotent.

Không xử lý các transaction theo thứ tự từ điển của transactionId hoặc thứ tự file trong thư mục. Thứ tự đó không đại diện cho thứ tự commit.

Nếu transaction 51 đã commit và transaction 52 chưa commit, recovery phải giữ generation 51. Nếu transaction 52 là hậu duệ hợp lệ của 51 và đã được công bố, transaction 51 vẫn được coi là đã commit dù CURRENT hiện tại trỏ tới 52.

## 23. Phân biệt corruption, conflict và lỗi tạm thời

Không phải mọi recovery failure đều giống nhau:

| Loại | Ví dụ | Hành động |
|---|---|---|
| Transient I/O | Volume tạm mất kết nối, permission service chưa sẵn sàng | Retry có giới hạn, giữ not-ready |
| Torn tail | Record cuối journal chưa đủ bytes | Cắt về offset hợp lệ theo protocol |
| Corruption | Checksum sai giữa journal, manifest hỏng | Dừng tự động recovery, giữ artifact |
| Conflict | CURRENT đã tiến sang nhánh khác | Không ghi đè; rebase hoặc can thiệp |
| Missing artifact | Manifest tham chiếu blob không tồn tại | Dừng và phục hồi từ backup |
| Unknown commit outcome | Move lỗi và pointer không đọc được | Không retry mù; reconciliation hoặc operator |

Retry lỗi tạm thời có giới hạn và có backoff. Không retry vô hạn trong startup khiến service không bao giờ báo trạng thái rõ ràng.

## 24. Readiness và chế độ phục vụ sau recovery

Service nên ở NOT_READY trong suốt quá trình recovery. Sau khi recovery xong:

- READY nếu CURRENT, manifest, blob cần thiết và index đã xác minh.
- DEGRADED nếu chỉ một phần dữ liệu có thể phục vụ theo chính sách đã định và request được giới hạn.
- NOT_READY nếu commit outcome chưa rõ, dữ liệu gốc hỏng hoặc invariant quan trọng chưa được khôi phục.

Liveness chỉ cho biết process còn chạy. Không dùng liveness thay cho readiness. Không nhận write mới khi recovery vẫn đang sửa journal hoặc reconcile CURRENT.

Nếu giữ snapshot cũ để phục vụ đọc trong khi xây lại index, phải bảo đảm snapshot đó vẫn hợp lệ và không bị cleanup. Khi chuyển sang generation mới, data snapshot và index snapshot phải có cùng generation ID.

## 25. Kiểm thử crash recovery

Test phải mô phỏng process dừng tại từng ranh giới, không chỉ ném exception trong cùng một method. Có thể chạy một child process, gửi lệnh dừng hoặc kết thúc process sau checkpoint đã định, rồi khởi động process khác để recovery.

Các điểm cần kiểm thử:

- Sau BEGIN nhưng trước khi ghi blob.
- Giữa lúc ghi blob.
- Sau force blob nhưng trước manifest.
- Giữa lúc ghi manifest.
- Sau khi manifest đã force nhưng trước PREPARED.
- Sau PREPARED nhưng trước COMMIT_INTENT.
- Sau force COMMIT_INTENT nhưng trước publish CURRENT.
- Ngay sau atomic move CURRENT.
- Sau publish nhưng trước COMMITTED record.
- Sau COMMITTED nhưng trước cleanup.
- Trong lúc truncate torn journal tail.
- Trong lúc ghi recovery checkpoint.
- Khi CURRENT bị thiếu hoặc checksum sai.
- Khi manifest tham chiếu blob thiếu hoặc hỏng.
- Hai process cùng cố recovery.
- Writer khởi động trong lúc recovery đang giữ lock.

Với mỗi test, xác minh:

- CURRENT trỏ tới generation hợp lệ.
- Reader chỉ thấy toàn bộ transaction cũ hoặc toàn bộ transaction mới.
- Không có transaction chưa có commit intent được tự động publish.
- Transaction đã publish không bị đánh dấu abort.
- Chạy recovery lần hai không làm thay đổi kết quả.
- Blob và generation đang được tham chiếu không bị cleanup.

## 26. Ma trận crash point và kết quả mong đợi

| Điểm dừng | Bằng chứng còn lại | Kết quả recovery |
|---|---|---|
| Trước BEGIN | Không có transaction record | Không có gì để phục hồi |
| Sau BEGIN | Transaction chưa có candidate | Abort hoặc bỏ record rỗng |
| Giữa PREPARING | Staging chưa hoàn chỉnh | Không publish; cleanup sau |
| Sau PREPARED | Candidate hợp lệ, chưa có commit intent | Abort candidate; chưa có quyết định commit |
| Sau COMMIT_INTENT | Candidate hợp lệ, CURRENT còn base | Redo publish |
| Sau atomic move | CURRENT trỏ candidate, journal còn COMMITTING | Ghi bổ sung COMMITTED |
| Sau COMMITTED | Pointer và terminal record khớp | Không làm lại; cleanup nếu đủ điều kiện |
| Trong cleanup | Transaction terminal, còn orphan | Tiếp tục cleanup idempotent |

Ma trận này chỉ đúng khi protocol đảm bảo COMMIT_INTENT được force trước publish và CURRENT là điểm commit duy nhất. Nếu thứ tự hoặc điểm commit khác, phải thay ma trận tương ứng.

## 27. Những sai lầm thường gặp

- **Dựa vào tên file hoặc timestamp để quyết định commit:** không chứng minh transaction đã được công bố. Dựa vào journal và commit pointer.
- **Coi thiếu COMMITTED là transaction chưa commit:** CURRENT có thể đã được thay. Reconcile trước.
- **Publish trước khi force COMMIT_INTENT:** crash có thể tạo dữ liệu mới không có quyết định commit bền vững.
- **Redo mọi transaction PREPARED:** PREPARED chưa có nghĩa đã commit. Cần commit intent theo protocol.
- **Abort mọi transaction COMMITTING:** transaction có thể đã publish rồi. Kiểm tra CURRENT trước.
- **Retry move mà không đọc pointer:** có thể tạo commit trùng hoặc ghi đè generation mới hơn.
- **Bỏ qua record journal lỗi ở giữa:** có thể làm sai thứ tự transaction. Dừng khi framing bị hỏng.
- **Cleanup trước khi ghi terminal state:** crash có thể khiến recovery không biết artifact đã bị dọn vì lý do gì.
- **Chỉ dùng local mutex khi có nhiều process:** recovery và writer từ JVM khác có thể chạy đồng thời.
- **Mở readiness trước khi rebuild index:** request có thể đọc dữ liệu mới bằng index cũ.
- **Xóa generation cũ ngay sau recovery:** reader hoặc rollback có thể vẫn cần nó.

## 28. Quy trình vận hành đề xuất

Một quy trình phục hồi có thể thực hiện:

1. Khởi động process ở trạng thái NOT_READY.
2. Lấy local recovery mutex và FileLock độc quyền trên lock file ổn định.
3. Xác minh root, quyền truy cập, CURRENT và pointer backup.
4. Đọc journal tới record hợp lệ cuối cùng; xác định torn tail hoặc corruption.
5. Truncate tail chỉ khi protocol chứng minh được offset hợp lệ và đã giữ artifact chẩn đoán.
6. Gom transaction theo ID và dựng state machine từ record sequence.
7. Xác minh manifest/blob của từng candidate cần recovery.
8. Đối chiếu COMMIT_INTENT với CURRENT, base generation, target generation và ancestry.
9. Redo publish cho transaction có intent hợp lệ và CURRENT vẫn ở base.
10. Ghi bổ sung COMMITTED nếu CURRENT đã trỏ candidate.
11. Abort transaction chưa có commit intent theo chính sách.
12. Dừng và báo conflict/unknown nếu pointer hoặc journal không đủ bằng chứng.
13. Xác minh active manifest và mọi dữ liệu được tham chiếu.
14. Rebuild index/cache dẫn xuất từ generation hiện hành.
15. Ghi recovery checkpoint hoặc completion marker theo protocol.
16. Nhả khóa và chỉ mở readiness khi mọi invariant bắt buộc đã đạt.
17. Cleanup orphan sau theo retention, pin và transaction state.

## Kết luận

Phục hồi giao dịch chưa hoàn tất phải dựa trên state machine và bằng chứng bền vững. Journal ghi transaction ID, base/target generation và commit intent; dữ liệu candidate cùng manifest phải được force và xác minh trước khi publish; CURRENT là điểm commit mà recovery dùng để phân biệt redo với abort. Khi pointer đã chuyển nhưng journal chưa ghi COMMITTED, recovery hoàn tất metadata thay vì chạy lại giao dịch. Khi pointer vẫn ở base và commit intent hợp lệ, recovery có thể redo publish sau khi xác minh candidate. Mọi bước phải idempotent, có khóa độc quyền và giữ service not-ready cho tới khi dữ liệu cùng index đã nhất quán.
