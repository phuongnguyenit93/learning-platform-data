# Tạo bản chụp, hợp nhất nhật ký và kiểm tra thế hệ đang dùng

Một file store thường có hai loại dữ liệu: bản chụp (snapshot) chứa trạng thái đã tổng hợp tới một mốc sequence, và nhật ký append-only chứa các thay đổi phát sinh sau mốc đó. Snapshot giúp startup không phải replay toàn bộ lịch sử; journal giữ lại các thay đổi mới nhất và cung cấp bằng chứng để phục hồi sau crash.

Tạo snapshot không chỉ là copy một file đang được ghi. Nếu snapshot lấy state tại một thời điểm nhưng watermark lấy ở thời điểm khác, hệ thống có thể bỏ sót hoặc áp dụng lặp một record. Tương tự, khi hợp nhất journal vào snapshot, không thể xóa log cũ ngay sau khi ghi xong candidate. Generation mới phải được xây dựng, kiểm tra, công bố và xác minh theo một commit protocol.

Bài thực hành tích hợp này xây dựng quy trình: chụp một state nhất quán tại watermark W, giữ các journal segment cần thiết, replay chính xác các record committed từ W+1 tới T, tạo generation bất biến mới, publish CURRENT, rồi kiểm tra generation đang hoạt động. Người học sẽ xử lý concurrent append, sequence gap, duplicate replay, crash ở từng phase, reader pinning, journal retention và garbage collection.

## 1. Kịch bản thực hành

Ứng dụng quản lý tồn kho lưu trạng thái trong snapshot và các thay đổi trong journal:

~~~text
store/
  generations/
    gen-000041/
      snapshot.bin
      manifest.json
    gen-000042/
      snapshot.bin
      manifest.json
  journal/
    segment-000101.log
    segment-000102.log
    segment-000103.log
  CURRENT
  locks/
    writer.lock
    snapshot.lock
~~~

Generation 41 chứa snapshot tại sequence 120. Journal có các record committed từ 121 trở đi:

~~~text
snapshot gen-41:
  watermark = 120
  item-A quantity = 50

journal:
  121: item-A -2       COMMITTED
  122: item-B +10      COMMITTED
  123: item-A +5       COMMITTED
  124: item-C -1       INCOMPLETE
~~~

State hợp lệ tới sequence 123 là:

- item-A = 53
- item-B = 10

Record 124 chưa commit nên không được áp dụng. Trong protocol của bài này, sequence chỉ được cấp khi commit thành công; sau khi recovery loại bỏ tail chưa commit, record committed tiếp theo sẽ dùng sequence 124. Bài thực hành sẽ tạo generation 42 có snapshot watermark 123 và journal tail bắt đầu từ sequence 124. Nếu một hệ thống cấp sequence trước commit, nó phải có quy tắc abort/skip sequence tường minh và manifest phải phản ánh đúng quy tắc đó.

## 2. Mục tiêu và tiêu chí hoàn thành

Sau bài thực hành, người học cần:

- Xác định snapshot watermark và committed journal watermark.
- Tạo snapshot phản ánh đúng state tại một mốc sequence W.
- Giữ journal segment trong lúc snapshot/replay cần dùng.
- Hợp nhất record committed sau W đúng thứ tự và đúng một lần.
- Phát hiện gap, duplicate, checksum mismatch và tail chưa commit.
- Tạo generation bất biến và manifest mô tả artifact.
- Công bố generation bằng CURRENT pointer có checksum.
- Xác minh generation đang dùng trước khi mở readiness.
- Chỉ xóa journal/generation cũ sau khi commit mới và retention condition đã đạt.
- Kiểm thử crash, concurrent append, snapshot build và recovery.

## 3. Phân biệt snapshot, journal và generation

| Thành phần | Vai trò | Quy tắc |
|---|---|---|
| Snapshot | Trạng thái tổng hợp tại watermark W | Bất biến sau khi publish |
| Journal | Các thay đổi có thứ tự sau snapshot | Append-only; record committed mới được replay |
| Generation | Một tập snapshot, index và metadata cùng watermark | Artifact bất biến, có manifest |
| Manifest | Mô tả generation và checksum/inventory | Chỉ được publish khi artifact hoàn chỉnh |
| CURRENT | Commit pointer tới generation đang hoạt động | Đọc một lần cho mỗi operation |
| Reader pin/lease | Giữ generation không bị GC khi đang dùng | Release khi operation hoàn tất |

Không lấy file snapshot mới nhất theo timestamp rồi ghép với journal segment mới nhất. Tất cả artifact phải thuộc cùng một generation và có quan hệ watermark rõ ràng.

## 4. Sequence là trục thời gian của store

Mỗi thay đổi committed có một sequence đơn điệu:

~~~text
120 -> 121 -> 122 -> 123 -> 124 -> 125
~~~

Sequence phải được cấp theo thứ tự commit đã xác định. Không dùng timestamp làm thứ tự vì clock có thể lệch hoặc hai record có cùng thời gian.

Với transaction có nhiều record, watermark phải chỉ tới ranh giới transaction đã commit, không được dừng giữa một transaction. Ví dụ:

~~~text
TX-9 BEGIN
  seq 121: debit account-A
  seq 122: credit account-B
TX-9 COMMIT at seq 123
~~~

Snapshot watermark 122 là không hợp lệ nếu transaction yêu cầu cả hai thay đổi cùng atomic. Chọn watermark 120 hoặc 123.

## 5. Watermark phải biểu diễn commit, không phải EOF

Không dùng kích thước file hoặc vị trí cuối file làm committed watermark. Journal có thể chứa:

- Record đã ghi đủ và commit.
- Record đã ghi một phần.
- Record payload đầy đủ nhưng thiếu commit marker.
- Transaction begin/event nhưng chưa có commit.
- Padding hoặc metadata của segment.

lastCommittedSequence phải được lấy từ journal protocol sau khi xác minh commit marker và thứ tự. Bytes nằm sau watermark không tự động là dữ liệu đã commit.

Trong protocol mẫu, writer ghi đủ record và checksum, ghi commit marker, force journal theo durability policy, rồi mới công bố transaction cho state trong memory và acknowledgement cho caller. lastCommittedSequence chỉ được nâng sau khi commit marker đã được xác minh và force thành công. Nếu force trả lỗi với outcome chưa rõ, writer phải reconcile transaction trước khi tiếp tục cấp sequence hoặc xác nhận commit.

## 6. Quy trình tổng thể

Một snapshot/merge cycle:

~~~text
READ CURRENT GENERATION G
          |
          v
CAPTURE CONSISTENT STATE AT W
          |
          v
PIN JOURNAL RANGE AFTER W
          |
          v
WRITE SNAPSHOT CANDIDATE
          |
          v
FORCE + VERIFY SNAPSHOT
          |
          v
CAPTURE COMMITTED TARGET WATERMARK T
          |
          v
REPLAY COMMITTED RECORDS W+1 .. T
          |
          v
VERIFY STATE AND INDEXES
          |
          v
WRITE + FORCE MANIFEST
          |
          v
PUBLISH IMMUTABLE GENERATION
          |
          v
PUBLISH CURRENT POINTER
          |
          v
VERIFY ACTIVE GENERATION
          |
          v
RELEASE PINS / GC WHEN SAFE
~~~

Trong lúc build candidate, writer có thể tiếp tục append record lớn hơn T nếu protocol pin và watermark được thực hiện đúng. Generation mới chỉ bao phủ tới T; các record sau T vẫn nằm trong journal tail.

## 7. Tạo một consistent cut

Snapshot phải phản ánh state và watermark tại cùng một điểm logic. Có hai cách phổ biến:

**Cách đơn giản cho bài thực hành**

- Lấy exclusive writer lock.
- Hoàn tất transaction đang chạy.
- Xác định W là last committed sequence.
- Copy state vào một immutable snapshot object hoặc serialize snapshot.
- Ghi nhận W cùng snapshot candidate.
- Nhả writer lock sau khi state snapshot đã độc lập với mutable state.

**Cách tối ưu cho production**

- Dùng copy-on-write, immutable data structure hoặc MVCC để chụp state view nhanh dưới lock.
- Ghi nhận W trong cùng thao tác capture.
- Giữ snapshot view ổn định trong lúc serialize ngoài lock.
- Pin journal segments cần replay từ W+1.

Không đọc state từng phần trong khi writer đang cập nhật mà không có snapshot isolation. Nếu state được copy mà không có lock/version barrier, một số object có thể phản ánh trước transaction, object khác phản ánh sau transaction.

Nếu ứng dụng duy trì state trong memory từ journal, thứ tự commit và apply phải nhất quán: không để snapshot capture một mutation đã apply vào memory nhưng journal transaction tương ứng chưa commit. Có thể force journal trước rồi apply state dưới cùng writer barrier; hoặc dùng state version/watermark để chỉ capture state đã áp dụng tới W.

## 8. Snapshot capture và watermark phải đi cùng nhau

Một snapshot candidate cần lưu:

~~~text
generationId
snapshotWatermark = W
schemaVersion
recordCount
payloadLength
checksum
~~~

Watermark không được tính sau khi serialize xong bằng cách đọc current sequence tùy ý. Writer có thể đã append thêm record trong lúc serialize, khiến snapshot chứa state tới W nhưng metadata ghi T lớn hơn W.

Nếu snapshot source là immutable view tại W, serialize có thể kéo dài mà không ảnh hưởng độ chính xác. Mọi journal record sau W phải được giữ để merge.

## 9. Pin journal segment trong suốt snapshot build

Giả sử snapshot ở W=120 nhưng quá trình serialize kéo dài. Writer tiếp tục append và journal rotation tạo segment mới. Nếu retention job xóa segment chứa 121-130 trước khi merge, snapshot candidate không thể bắt kịp state.

Khi bắt đầu snapshot:

1. Xác định journal segment chứa sequence W+1.
2. Đăng ký snapshot job pin các segment cần thiết.
3. Pin được lưu trong metadata phối hợp hoặc lock/lease mà cleanup tôn trọng.
4. Khi target watermark T được chốt, xác định chính xác các segment cần tới T.
5. Chỉ release pin sau khi generation mới đã publish và verification đạt.

Không chỉ giữ file handle mở rồi giả định GC sẽ không xóa path. Trên một số filesystem, file có thể bị unlink dù handle còn mở; protocol retention phải được thực thi ở tầng ứng dụng.

## 10. Xác định target watermark T

Sau khi snapshot tại W đã sẵn sàng, cần chọn một mốc T để kết thúc merge. Một cách đơn giản:

1. Lấy writer/commit barrier trong thời gian ngắn.
2. Chờ transaction đang commit hoàn tất.
3. Đọc lastCommittedSequence = T.
4. Đánh dấu journal range W+1..T là immutable/pinned.
5. Nhả barrier.

Writer có thể tiếp tục ghi sequence lớn hơn T sau đó. Snapshot candidate chỉ cần replay tới T.

Nếu journal segment có thể bị sửa hoặc truncate sau khi barrier nhả, cần pin/segment sealing hoặc immutable segment protocol để đảm bảo bytes W+1..T không đổi trong lúc replay.

Mọi journal writer phải tuân thủ cùng commit barrier khi append/commit và cập nhật lastCommittedSequence. Writer barrier dùng để capture state W phải phối hợp với nơi apply committed record vào memory; commit barrier dùng để chốt T phải phối hợp với nơi xác nhận commit marker. Nếu hai barrier là hai lock khác nhau, định nghĩa thứ tự acquire thống nhất và chứng minh không có khoảng thời gian state đã apply nhưng watermark chưa cập nhật (hoặc ngược lại).

## 11. Hợp nhất journal sau snapshot

Bắt đầu từ state snapshot tại W, replay các record committed theo thứ tự sequence:

~~~text
state = snapshot(W)

for record in journal:
    if record.sequence <= W:
        skip (already included)
    else if record.sequence <= T:
        verify(record)
        require(record.sequence == expected)
        apply(record)
        expected++
    else:
        stop (belongs to journal tail after T)
~~~

Với transaction nhiều record, chỉ apply khi commit marker xác nhận transaction hoàn chỉnh. Nếu record 121-123 thuộc một transaction, phải áp dụng toàn bộ transaction hoặc không áp dụng record nào.

## 12. Kiểm tra sequence continuity

Nếu snapshot watermark W=120, record committed tiếp theo phải bắt đầu ở sequence 121. Nếu thấy 122 mà không có 121, không được âm thầm bỏ qua:

~~~text
expected = 121
actual   = 122
result   = COMMITTED_SEQUENCE_GAP
~~~

Gap có thể do segment thiếu, manifest inventory sai, retention xóa quá sớm hoặc corruption. Dừng merge và giữ candidate ở staging.

Duplicate sequence cũng phải được phân loại:

- Cùng sequence và cùng transaction/digest do segment overlap có thể là duplicate artifact; xử lý theo protocol xác định.
- Cùng sequence nhưng payload/digest khác là conflict/corruption.
- Record sequence <= W đã nằm trong snapshot nên được bỏ qua khi replay range rộng hơn, nhưng vẫn cần xác minh journal identity nếu protocol yêu cầu.

## 13. Idempotent replay và transaction identity

Replay có thể chạy lại sau crash. Vì vậy, reducer phải có quy tắc idempotent:

- Mỗi record có sequence ổn định.
- Mỗi transaction có transaction ID.
- Commit marker xác định transaction hoàn chỉnh.
- Snapshot watermark xác định record nào đã được hấp thụ.
- Dedup metadata được snapshot cùng state nếu cần xử lý operation retry.

Không chỉ kiểm tra sequence rồi áp dụng record nếu transaction có thể được replay từ nhiều nguồn. Nếu hai record khác nhau có cùng sequence, phải fail closed.

## 14. Ví dụ hợp nhất cụ thể

Snapshot gen-41:

~~~json
{
  "generation": "gen-41",
  "watermark": 120,
  "items": {
    "item-A": 50,
    "item-B": 0,
    "item-C": 4
  }
}
~~~

Journal committed:

~~~text
121: item-A -= 2
122: item-B += 10
123: item-A += 5
~~~

Replay:

| Sequence | Phép biến đổi | item-A | item-B | item-C |
|---:|---|---:|---:|---:|
| 120 | Snapshot ban đầu | 50 | 0 | 4 |
| 121 | item-A -= 2 | 48 | 0 | 4 |
| 122 | item-B += 10 | 48 | 10 | 4 |
| 123 | item-A += 5 | 53 | 10 | 4 |

Generation mới:

~~~json
{
  "generation": "gen-42",
  "watermark": 123,
  "items": {
    "item-A": 53,
    "item-B": 10,
    "item-C": 4
  }
}
~~~

Journal sau khi gen-42 được publish phải tiếp tục từ sequence 124 theo protocol. Nếu 124 chưa commit, record đó không được coi là phần committed tail.

## 15. Tạo generation bất biến

Không ghi đè generation đang hoạt động. Tạo thư mục staging mới:

~~~text
generations/
  gen-000041/
  .staging-gen-000042-7f3a/
~~~

Trong staging:

- snapshot.bin
- index files nếu có
- manifest.json
- checksum metadata

Ghi từng artifact hoàn chỉnh, force theo durability policy, verify lại checksum và record count. Sau đó đổi tên staging thành tên generation bất biến hoặc publish manifest theo protocol của filesystem.

Generation đã publish không được chỉnh sửa tại chỗ. Nếu cần sửa, tạo generation mới.

## 16. Manifest mô tả toàn bộ generation

Manifest cần ít nhất:

~~~json
{
  "formatVersion": 1,
  "generationId": "gen-000042",
  "parentGenerationId": "gen-000041",
  "snapshotWatermark": 123,
  "schemaVersion": 3,
  "snapshot": {
    "file": "snapshot.bin",
    "size": 4096,
    "sha256": "..."
  },
  "indexes": [],
  "journalStartSequence": 124,
  "createdAt": "2026-12-09T05:00:00Z"
}
~~~

Trong hệ thống thật, manifest còn có thể chứa record count, transaction watermark, dedup watermark, journal segment inventory, encryption/compression metadata và digest của từng index. Path artifact phải là relative path đã validate, không cho path traversal ra ngoài generation directory.

Manifest phải khớp với bytes thực tế. Không tạo manifest từ số liệu dự kiến trước khi file được ghi và verify.

## 17. Công bố CURRENT pointer

CURRENT là commit point để reader biết generation nào đang hoạt động:

~~~text
CURRENT.tmp:
  formatVersion = 1
  generationId = gen-000042
  manifestSha256 = ...
  pointerChecksum = ...
~~~

Quy trình:

1. Ghi CURRENT.tmp trong cùng thư mục với CURRENT.
2. Force CURRENT.tmp.
3. Atomic move CURRENT.tmp thành CURRENT theo semantics đã kiểm thử.
4. Force parent directory nếu platform hỗ trợ và durability contract yêu cầu.
5. Đọc lại CURRENT và xác minh generation/manifest.

Không xóa CURRENT trước rồi move file mới vào. Không cho reader đọc manifest bằng cách đoán generation mới nhất theo timestamp.

## 18. Atomic publication và durability

Atomic move giúp reader không thấy CURRENT ở trạng thái ghi dở nếu provider hỗ trợ. Nó không tự đảm bảo metadata directory đã bền vững qua power loss.

Một commit protocol cần xác định:

- File snapshot đã force chưa?
- Index đã force chưa?
- Manifest đã force chưa?
- Generation directory entry đã được publish chưa?
- CURRENT đã được atomic replace chưa?
- Directory metadata có được force theo khả năng platform không?

Java NIO không có API portable để force directory trên mọi provider. Cần kiểm thử OS/filesystem/volume thật. Nếu directory force không được hỗ trợ, phải ghi rõ giới hạn durability và dựa vào recovery protocol/backend guarantee phù hợp; không tuyên bố power-loss guarantee vượt quá bằng chứng.

## 19. Chốt base generation trước khi publish

Snapshot job bắt đầu từ gen-41. Trong lúc build, một snapshot job khác có thể đã publish gen-42. Candidate của job đầu có thể dựa trên state cũ hơn.

Trước khi publish:

1. Lấy publication lock.
2. Đọc lại CURRENT.
3. Xác minh base generation vẫn là gen-41 hoặc xác định candidate đã bao phủ watermark mới hơn.
4. Nếu CURRENT đã đổi và candidate không còn là descendant hợp lệ, không publish candidate cũ.
5. Rebase/replay phần journal còn thiếu hoặc bỏ candidate và chạy lại.
6. Publish generation mới theo thứ tự generation/commit protocol.

Atomic replacement một CURRENT pointer không ngăn một snapshot builder stale ghi đè kết quả của builder mới. Cần publication lock, version check hoặc fencing token.

## 20. Writer append trong lúc snapshot đang chạy

Writer và snapshot builder có thể cùng hoạt động nếu protocol rõ:

~~~text
Writer                         Snapshot job
------                         ------------
append seq 121
commit 121
                               capture state at W=121
append seq 122
commit 122
                               serialize snapshot(W=121)
append seq 123
commit 123
                               capture target T=123
                               replay 122..123
                               publish snapshot at T=123
append seq 124
commit 124
~~~

Ví dụ trên giả định snapshot capture tại W=121, nên replay chỉ từ 122. Không được replay lại sequence 121. Nếu W được capture tại 120, replay 121-123. Mọi range phải xuất phát từ watermark được ghi trong snapshot candidate.

## 21. Rotation journal và segment sealing

Journal có thể chia segment:

~~~text
segment-101: 1..100
segment-102: 101..200
segment-103: 201..300
~~~

Khi segment đầy:

- Writer đóng segment hiện tại theo protocol.
- Ghi/force metadata kết thúc segment.
- Publish segment mới.
- Record sequence tiếp tục liên tục.

Snapshot pin phải giữ các segment có record sau W đến T. Segment chỉ được xóa khi generation mới đã commit và retention/reader/backup policy cho phép.

Nếu segment đang append không thể đọc ổn định, writer có thể seal segment tại T hoặc tạo immutable segment boundary. Không replay một file đang bị thay đổi mà không có upper watermark và framing protocol.

## 22. Reader phải pin generation

Reader thực hiện:

1. Lấy generation registry lock dùng chung với GC.
2. Đọc CURRENT một lần và xác minh cú pháp/checksum cơ bản.
3. Đăng ký reader pin/lease cho đúng generation trước khi nhả registry lock.
4. Nhả registry lock.
5. Đọc manifest, xác minh digest và mở snapshot/index/journal tail từ generation đã pin.
6. Hoàn tất operation.
7. Release pin.

GC phải lấy registry lock độc quyền trước khi đánh dấu generation retiring và kiểm tra lease. Như vậy reader không bị race giữa lúc đọc CURRENT và lúc đăng ký pin. Nếu generation đã bị retiring trước khi reader pin, reader phải đọc lại CURRENT theo protocol thay vì tiếp tục mở generation đó.

Không đọc CURRENT lại giữa operation để lấy index hoặc snapshot khác generation. Nếu làm vậy, reader có thể kết hợp snapshot gen-41 với index gen-42.

Reader pin cần được GC tôn trọng. Có thể dùng lease có thời hạn và heartbeat; nếu process chết, lease hết hạn. Lease phải tránh xóa generation mà reader còn dùng do clock skew hoặc pause dài.

## 23. Kiểm tra generation đang dùng

Một lần verify active generation cần đi theo pointer:

~~~text
CURRENT
  |
  v
generationId + manifestDigest
  |
  v
manifest.json
  |
  +--> generationId matches
  +--> snapshot watermark
  +--> snapshot checksum/size
  +--> index generation/checksum
  +--> journal start and segment inventory
  |
  v
ACTIVE GENERATION VERIFIED
~~~

Không chỉ kiểm tra thư mục generation tồn tại. Một thư mục có thể còn lại từ candidate chưa publish hoặc generation cũ.

## 24. Các invariant khi verify active generation

Ít nhất phải xác minh:

- CURRENT parse được và checksum hợp lệ.
- Generation ID hợp lệ, không chứa path traversal.
- Manifest digest khớp với CURRENT.
- Manifest generation ID khớp với CURRENT.
- Snapshot file tồn tại, size và checksum khớp.
- Snapshot watermark hợp lệ và không vượt committed watermark.
- Index bắt buộc thuộc cùng generation/watermark.
- Journal tail bắt đầu đúng sequence kế tiếp.
- Segment inventory liên tục và không thiếu committed range.
- Schema/format version được binary hỗ trợ.
- Dedup/transaction metadata có watermark nhất quán.

Nếu một invariant bắt buộc không đạt, không mở readiness với generation đó.

## 25. Journal tail sau snapshot

Giả sử snapshot watermark T=123. Journal tail đang hoạt động bắt đầu từ 124:

~~~text
snapshot: 1..123
journal tail: 124..lastCommitted
~~~

Startup load snapshot rồi replay tail từ 124. Nếu journal còn một physical tail chưa commit ở sequence 124, recovery phải truncate/bỏ tail theo framing protocol trước khi writer tiếp tục; sequence committed tiếp theo vẫn là 124 theo quy tắc cấp sequence của bài. Nếu manifest/commit metadata chứng minh sequence 124 đã commit nhưng segment bắt đầu từ 125, đây là gap và recovery phải fail.

Manifest có thể ghi journalStartSequence=124 cùng danh sách segment và start/end sequence. Verify không chỉ dựa vào tên segment.

## 26. Hợp nhất và dedup metadata

Nếu ứng dụng hỗ trợ idempotency key, snapshot cần mang theo dedup state tới cùng watermark:

~~~text
snapshot watermark = 123
dedup watermark = 123
~~~

Nếu state đã bao gồm operation tại sequence 123 nhưng dedup receipt chỉ tới 120, caller retry operation 122 có thể áp dụng lại. Nếu dedup metadata đi trước snapshot, server có thể từ chối một operation chưa phản ánh vào state.

Manifest phải ghi rõ watermark hoặc generation của dedup index. Khi merge journal, cập nhật state và dedup metadata cùng transaction boundary.

## 27. Java: model cho snapshot và generation

Ví dụ dùng Java 17:

~~~java
import java.nio.file.Path;
import java.util.List;

record SnapshotImage(
        long watermark,
        Path stagedFile,
        long recordCount,
        String sha256) {
}

record JournalRange(
        long fromSequenceInclusive,
        long toSequenceInclusive,
        List<Path> immutableSegments) {
}

record GenerationManifest(
        String generationId,
        String parentGenerationId,
        long snapshotWatermark,
        long journalStartSequence,
        String snapshotSha256,
        long snapshotSize,
        int schemaVersion) {
}

record CurrentPointer(
        String generationId,
        String manifestSha256) {
}
~~~

Các record này là model minh họa; manifest thực tế phải serialize theo format có version, checksum và parser giới hạn kích thước.

## 28. Java: orchestration của snapshot merge

Tách protocol khỏi codec, journal parser và storage provider:

~~~java
import java.io.IOException;

final class SnapshotCoordinator {

    private final SnapshotStore snapshots;
    private final JournalStore journal;
    private final GenerationPublisher publisher;
    private final StoreLocks locks;

    SnapshotCoordinator(
            SnapshotStore snapshots,
            JournalStore journal,
            GenerationPublisher publisher,
            StoreLocks locks) {
        this.snapshots = snapshots;
        this.journal = journal;
        this.publisher = publisher;
        this.locks = locks;
    }

    String createAndPublish() throws IOException {
        try (LockHandle snapshotJobLock =
                     locks.acquireSnapshotJobLock()) {
            return createAndPublishUnderJobLock();
        }
    }

    private String createAndPublishUnderJobLock() throws IOException {
        SnapshotImage base;
        long baseWatermark;
        String baseGenerationId;
        JournalPin pin;
        String snapshotJobId = createSnapshotJobId();

        try (LockHandle writerBarrier = locks.acquireWriterBarrier()) {
            baseGenerationId = publisher.currentGenerationId();
            baseWatermark = journal.lastCommittedSequence();
            base = snapshots.captureImmutableState(
                    snapshotJobId, baseGenerationId, baseWatermark);
            if (base.watermark() != baseWatermark) {
                throw new IOException("Snapshot watermark mismatch");
            }
            pin = journal.pinAfter(snapshotJobId, baseWatermark);
        }

        boolean publishedAndVerified = false;
        String candidateGenerationId = null;
        try {
            snapshots.writeAndForce(snapshotJobId, base);

            long targetWatermark;
            try (LockHandle commitBarrier = locks.acquireCommitBarrier()) {
                targetWatermark = journal.lastCommittedSequence();
            }
            if (targetWatermark < baseWatermark) {
                throw new IOException("Committed watermark moved backwards");
            }
            JournalRange range = pin.rangeThrough(targetWatermark);

            SnapshotImage merged = journal.replayInto(
                    base, range, targetWatermark);
            if (merged.watermark() != targetWatermark) {
                throw new IOException("Merged snapshot watermark mismatch");
            }
            snapshots.verify(merged);

            candidateGenerationId =
                    publisher.buildGeneration(
                            merged, targetWatermark, baseGenerationId);
            publisher.verifyGeneration(candidateGenerationId);

            try (LockHandle publishLock = locks.acquirePublicationLock()) {
                publisher.verifyBaseStillCurrent(baseGenerationId);
                publisher.publishCurrent(candidateGenerationId);
                publisher.verifyCurrent(candidateGenerationId);
            }

            publishedAndVerified = true;
            return candidateGenerationId;
        } finally {
            if (publishedAndVerified) {
                try {
                    pin.release();
                } catch (IOException releaseFailure) {
                    journal.recordPinReleaseFailure(
                            snapshotJobId, releaseFailure);
                }
            } else {
                pin.retainForRecovery(snapshotJobId);
                snapshots.retainOrCleanupCandidate(snapshotJobId, base);
                publisher.retainOrCleanupJobArtifacts(
                        snapshotJobId, candidateGenerationId);
            }
        }
    }

    private static String createSnapshotJobId() {
        return java.util.UUID.randomUUID().toString();
    }

    interface SnapshotStore {
        SnapshotImage captureImmutableState(
                String jobId, String baseGenerationId, long watermark)
                throws IOException;
        void writeAndForce(String jobId, SnapshotImage image)
                throws IOException;
        void verify(SnapshotImage image) throws IOException;
        void retainOrCleanupCandidate(String jobId, SnapshotImage image)
                throws IOException;
    }

    interface JournalStore {
        long lastCommittedSequence() throws IOException;
        JournalPin pinAfter(String jobId, long watermark)
                throws IOException;
        SnapshotImage replayInto(
                SnapshotImage base,
                JournalRange range,
                long targetWatermark) throws IOException;
        void recordPinReleaseFailure(
                String jobId, IOException failure);
    }

    interface GenerationPublisher {
        String currentGenerationId() throws IOException;
        String buildGeneration(
                SnapshotImage merged,
                long watermark,
                String parentGenerationId) throws IOException;
        void verifyGeneration(String generationId) throws IOException;
        void verifyBaseStillCurrent(String expectedBaseGenerationId)
                throws IOException;
        void publishCurrent(String generationId) throws IOException;
        void verifyCurrent(String generationId) throws IOException;
        void retainOrCleanupJobArtifacts(
                String jobId, String candidateGenerationId)
                throws IOException;
    }

    interface StoreLocks {
        LockHandle acquireSnapshotJobLock() throws IOException;
        LockHandle acquireWriterBarrier() throws IOException;
        LockHandle acquireCommitBarrier() throws IOException;
        LockHandle acquirePublicationLock() throws IOException;
    }

    interface LockHandle extends AutoCloseable {
        @Override
        void close() throws IOException;
    }

    interface JournalPin {
        JournalRange rangeThrough(long targetWatermark) throws IOException;
        void release() throws IOException;
        void retainForRecovery(String jobId) throws IOException;
    }
}
~~~

Đây là skeleton để thể hiện thứ tự, không phải implementation hoàn chỉnh. LockHandle thu hẹp contract close xuống IOException để try-with-resources có thể dùng trong method này. Snapshot job ghi lại base generation, watermark và job ID trong metadata; JournalPin là token riêng của job, phải được lưu bền vững và giữ toàn bộ range W+1..T. Publication lock kiểm tra CURRENT vẫn là base generation đã capture; nếu một builder khác đã publish generation mới, candidate stale phải bị từ chối và rebase/retry. Chỉ release token sau khi CURRENT mới đã publish và verify; nếu kết quả publish chưa rõ, retainForRecovery giữ pin để reconciliation. Nếu pin release thất bại sau commit, ghi metric/event cleanup failure và để lease tiếp tục chặn GC; không biến commit đã xác minh thành write failure cho caller. Không release pin chỉ vì snapshot base đã ghi xong.

Để tránh ambiguity, bài tập yêu cầu triển khai pin token rõ ràng thay cho API pin theo watermark trong production. retainOrCleanupJobArtifacts chạy theo snapshotJobId kể cả khi buildGeneration thất bại trước khi trả generation ID; nó phải đọc lại CURRENT và tuyệt đối không xóa generation nếu pointer đang tham chiếu tới nó. Nếu bất kỳ phase nào sau publish ném lỗi, trạng thái CURRENT phải được đọc lại trước khi quyết định candidate đã commit hay chưa.

## 29. Java: kiểm tra CURRENT và manifest

Verifier nên nhận một snapshot của pointer rồi xác minh tất cả artifact từ cùng generation:

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

final class ActiveGenerationVerifier {

    private final Path generationsRoot;
    private final PointerCodec pointerCodec;
    private final ManifestCodec manifestCodec;
    private final ArtifactVerifier artifacts;

    ActiveGenerationVerifier(
            Path storeRoot,
            PointerCodec pointerCodec,
            ManifestCodec manifestCodec,
            ArtifactVerifier artifacts) {
        this.generationsRoot = storeRoot.toAbsolutePath()
                .normalize().resolve("generations").normalize();
        this.pointerCodec = pointerCodec;
        this.manifestCodec = manifestCodec;
        this.artifacts = artifacts;
    }

    VerifiedGeneration verify(Path currentFile) throws IOException {
        CurrentPointer pointer =
                pointerCodec.readAndVerify(readBounded(currentFile, 4096));
        return verify(pointer);
    }

    VerifiedGeneration verify(CurrentPointer pointer) throws IOException {
        validateGenerationId(pointer.generationId());
        Path generation = generationsRoot.resolve(
                pointer.generationId()).normalize();
        if (!generation.startsWith(generationsRoot.normalize())) {
            throw new IOException("Generation path escapes storage root");
        }
        if (Files.isSymbolicLink(generation)) {
            throw new IOException("Generation directory must not be a symbolic link");
        }

        Path manifestPath = generation.resolve("manifest.json");
        if (Files.isSymbolicLink(manifestPath)) {
            throw new IOException("Manifest must not be a symbolic link");
        }
        byte[] manifestBytes = readBounded(manifestPath, 1024 * 1024);
        GenerationManifest manifest =
                manifestCodec.decodeAndVerify(
                        manifestBytes, pointer.manifestSha256());

        if (!manifest.generationId().equals(pointer.generationId())) {
            throw new IOException("CURRENT and manifest generation differ");
        }

        artifacts.verifySnapshot(generation, manifest);
        artifacts.verifyIndexes(generation, manifest);
        artifacts.verifyJournalTail(manifest);

        return new VerifiedGeneration(pointer, manifest, generation);
    }

    private static void validateGenerationId(String id)
            throws IOException {
        if (id == null || !id.matches("gen-[0-9]{1,12}")) {
            throw new IOException("Invalid generation ID");
        }
    }

    private static byte[] readBounded(Path path, long maximumBytes)
            throws IOException {
        if (Files.isSymbolicLink(path)) {
            throw new IOException("Metadata file must not be a symbolic link");
        }
        try (FileChannel channel = FileChannel.open(
                path, StandardOpenOption.READ)) {
            long size = channel.size();
            if (size < 1 || size > maximumBytes
                    || size > Integer.MAX_VALUE) {
                throw new IOException(
                        "Metadata size is outside allowed bounds");
            }
            ByteBuffer buffer = ByteBuffer.allocate((int) size);
            while (buffer.hasRemaining()) {
                int count = channel.read(buffer);
                if (count < 0) {
                    throw new IOException("Metadata file was truncated");
                }
                if (count == 0) {
                    throw new IOException("Metadata read made no progress");
                }
            }
            return buffer.array();
        }
    }

    interface PointerCodec {
        CurrentPointer readAndVerify(byte[] bytes) throws IOException;
    }

    interface ManifestCodec {
        GenerationManifest decodeAndVerify(
                byte[] bytes, String expectedSha256) throws IOException;
    }

    interface ArtifactVerifier {
        void verifySnapshot(Path generation, GenerationManifest manifest)
                throws IOException;
        void verifyIndexes(Path generation, GenerationManifest manifest)
                throws IOException;
        void verifyJournalTail(GenerationManifest manifest)
                throws IOException;
    }

    record VerifiedGeneration(
            CurrentPointer pointer,
            GenerationManifest manifest,
            Path directory) {
    }
}
~~~

Ví dụ tập trung vào luồng kiểm tra. Trong production, cần giới hạn kích thước CURRENT/manifest trước readAllBytes, validate mọi relative path trong manifest, kiểm tra symbolic link theo policy, xác minh schema/sequence continuity và giữ reader pin trước khi GC có thể xóa generation.

## 30. Một operation chỉ dùng một VerifiedGeneration

Kết quả verifier nên là object bất biến được truyền xuyên suốt operation:

~~~java
try (GenerationLease lease = generationRegistry.pinCurrent()) {
    VerifiedGeneration active =
            verifier.verify(lease.pointerSnapshot());
    Snapshot snapshot = snapshotReader.open(active);
    Index index = indexReader.open(active);
    serveRequest(snapshot, index);
}
~~~

Không gọi verifier riêng cho snapshot rồi đọc CURRENT lại để tìm index. Cả hai phải mở từ cùng active reference. GenerationLease giữ pin tới khi request hoàn tất; pointerSnapshot trả về CurrentPointer đã được đọc trong lúc registry lock bảo vệ thao tác pin. Khi verify thất bại, try-with-resources vẫn release lease. Nếu dùng verify(Path), caller phải bảo đảm generation đã được pin trước khi GC có thể xóa nó.

## 31. Garbage collection generation cũ

Không xóa generation cũ ngay sau khi CURRENT đổi. Có thể còn:

- Reader đang dùng generation cũ.
- Backup job đang copy generation.
- Snapshot/merge job khác đang dùng segment.
- Rollback window chưa kết thúc.
- Recovery cần fallback generation.

Điều kiện GC:

1. Generation không còn là CURRENT.
2. Không có reader lease hợp lệ.
3. Không có backup/replication pin.
4. Không có recovery hoặc snapshot job tham chiếu.
5. Retention window đã qua.
6. Có ít nhất một generation/backup đã verify để phục hồi theo policy.

GC nên idempotent và có dry-run/audit. Không xóa generation chỉ vì tên sequence nhỏ hơn CURRENT.

## 32. Journal retention sau khi merge

Sau khi generation 42 có watermark 123 được publish, journal tới 123 có thể đã được hấp thụ vào snapshot. Tuy nhiên, không xóa ngay:

- CURRENT mới phải được verify.
- Directory/manifest commit phải đạt durability policy.
- Backup cần giữ journal cũ có thể chưa hoàn tất.
- Reader/recovery pin có thể còn tham chiếu.
- Retention policy có thể yêu cầu giữ một khoảng lịch sử.

Journal segment chỉ được GC khi mọi điều kiện retention đã đạt. Nếu generation mới chưa được xác minh, journal cũ vẫn là nguồn phục hồi quan trọng.

## 33. Crash matrix cho snapshot/merge

| Crash point | Trạng thái có thể còn | Recovery |
|---|---|---|
| Trước capture W | Generation cũ và journal | Dùng CURRENT cũ |
| Sau capture W, trước snapshot write | Snapshot view tạm | Bỏ candidate; journal vẫn là nguồn |
| Giữa snapshot write | File tạm dở dang | Không publish; cleanup theo job ownership |
| Sau force snapshot, trước replay | Snapshot candidate tại W | Có thể resume nếu metadata/pin còn hợp lệ; nếu không, tạo lại |
| Trong replay W+1..T | Candidate state dở dang | Không publish; replay lại từ snapshot W |
| Sau replay, trước manifest | Candidate merged state | Verify/rebuild manifest; chưa commit |
| Sau manifest force, trước CURRENT | Generation candidate đầy đủ nhưng chưa active | Giữ hoặc cleanup; CURRENT cũ vẫn active |
| Trong CURRENT publish | Kết quả có thể chưa rõ | Đọc lại CURRENT và xác minh digest |
| Sau CURRENT publish, trước directory force | Generation mới có thể visible; power-loss durability chưa rõ | Reconcile CURRENT và backend |
| Sau verify CURRENT | Generation mới active theo contract | Có thể bắt đầu retention/GC theo policy |
| Trong GC | Một số artifact cũ có thể đã xóa | GC phải idempotent; không xóa artifact đang pinned |

Không chọn candidate mới chỉ vì thư mục staging có timestamp gần nhất. Chỉ CURRENT/commit metadata xác định generation active.

## 34. Phân biệt lỗi candidate với lỗi active generation

| Artifact lỗi | Active CURRENT có trỏ tới nó? | Hành động |
|---|---|---|
| Staging snapshot checksum sai | Không | Bỏ candidate, giữ CURRENT cũ |
| Candidate manifest thiếu | Không | Không publish; cleanup sau |
| Candidate generation verify fail | Không | Dừng job, giữ journal pin và CURRENT cũ |
| CURRENT pointer checksum sai | Không xác định | Không mở readiness; recovery pointer theo policy |
| Active snapshot checksum sai | Có | Integrity incident, không phục vụ generation |
| Old generation checksum sai nhưng không còn tham chiếu | Không | Ghi incident/retention audit; không ảnh hưởng current nếu isolation được chứng minh |

Phân loại đúng giúp tránh dừng store vì một candidate chưa commit, nhưng cũng tránh bỏ qua corruption trong generation đang phục vụ.

## 35. Kiểm thử sequence gap và duplicate

Tạo các fixture:

- Snapshot W=120, journal bắt đầu 121: hợp lệ.
- Snapshot W=120, journal bắt đầu 122: gap nếu 121 committed.
- Snapshot W=120, journal có hai record 121 cùng digest: xử lý theo overlap protocol đã định nghĩa.
- Snapshot W=120, hai record 121 khác digest: conflict/corruption.
- Record 121 payload đủ nhưng thiếu commit marker: chưa commit.
- Transaction 121-123 thiếu commit marker: không apply transaction.
- Snapshot W=123 nhưng manifest ghi W=122: metadata mismatch.

Assertion: không generation candidate nào được publish khi committed range không liên tục hoặc transaction boundary không hợp lệ.

## 36. Kiểm thử concurrent append và snapshot

Trong lúc snapshot job chạy:

1. Writer append và commit nhiều record.
2. Snapshot capture state tại W.
3. Writer tiếp tục append tới T và sau T.
4. Snapshot job replay W+1..T.
5. Snapshot job publish generation tại T.
6. Startup/reload generation mới rồi replay journal tail sau T.

Kiểm tra:

- Không mất record trong W+1..T.
- Không apply record <= W lần nữa.
- Record > T vẫn còn trong journal tail.
- Snapshot watermark và manifest watermark bằng nhau.
- Journal start sequence khớp T+1 hoặc protocol tail boundary.
- Tổng state cuối giống replay toàn bộ journal từ generation gốc.

Dùng latch/barrier để tạo lịch xác định; không dựa vào Thread.sleep.

## 37. Kiểm thử crash ở từng phase

Fault injection:

~~~text
after capture W
after journal pin
after snapshot partial write
after snapshot force
after target watermark T
after replay record N
after merged snapshot verify
after manifest force
after generation publish
after CURRENT publish
after CURRENT verify
before journal GC
during generation GC
~~~

Sau mỗi crash:

- Restart từ CURRENT.
- Xác minh generation đang dùng.
- Replay journal tail.
- So sánh state với kết quả kỳ vọng.
- Kiểm tra không có duplicate/lost record.
- Kiểm tra journal pin không bị release quá sớm.
- Kiểm tra GC không xóa artifact còn được tham chiếu.

Process kill không mô phỏng đầy đủ power loss. Durability qua mất điện cần test storage stack phù hợp.

## 38. Kiểm thử active generation verifier

Các trường hợp:

- CURRENT hợp lệ, manifest và snapshot đúng.
- CURRENT trỏ generation không tồn tại.
- CURRENT checksum sai.
- Manifest digest không khớp pointer.
- Manifest generation ID khác CURRENT.
- Snapshot size/checksum sai.
- Index thuộc generation cũ.
- Journal tail thiếu sequence.
- Schema version không được hỗ trợ.
- Manifest path chứa ../.
- CURRENT đổi trong lúc reader đang dùng generation.
- GC chạy trong lúc reader giữ lease.

Verifier phải fail closed với artifact bắt buộc không hợp lệ. Reader đã pin generation cũ vẫn hoàn tất operation theo snapshot đó nếu policy cho phép.

## 39. Kiểm thử journal retention và garbage collection

Test:

- Generation cũ vẫn được giữ khi reader pin.
- Generation cũ vẫn được giữ khi backup pin.
- Journal segment W+1..T không bị xóa khi snapshot job đang replay.
- GC chỉ xóa segment đã được snapshot active bao phủ và retention cho phép.
- GC crash giữa batch rồi chạy lại vẫn an toàn.
- Lease hết hạn sau process death được xử lý đúng.
- Một lease stale không làm giữ vô hạn toàn bộ journal.

GC là một phần correctness của storage. Xóa sớm có thể phá recovery; giữ mãi có thể làm đầy volume.

## 40. Observability cho snapshot và merge

Metric gợi ý:

| Metric | Ý nghĩa |
|---|---|
| snapshot_jobs_total | Số lần bắt đầu snapshot |
| snapshot_jobs_failed_total | Snapshot job thất bại |
| snapshot_duration_seconds | Thời gian capture/serialize |
| snapshot_bytes_written | Bytes snapshot |
| snapshot_watermark | Watermark của snapshot candidate/active |
| journal_records_replayed_total | Record đã replay |
| journal_replay_failures_total | Lỗi replay |
| journal_gap_detected_total | Sequence gap |
| journal_pinned_segments | Segment đang được pin |
| generation_publish_failures_total | Lỗi publish generation/CURRENT |
| active_generation_verified | 1 nếu active generation đã verify |
| active_generation_watermark | Watermark của generation đang active |
| generation_gc_bytes_total | Bytes đã GC |
| generation_gc_blocked_total | GC bị chặn do pin/retention |

Tránh đưa generation ID, segment ID hoặc full path có cardinality cao vào label metric. Dùng structured log để giữ reference chi tiết.

## 41. Structured log cho snapshot cycle

Ví dụ:

~~~json
{
  "event": "snapshot_merge_completed",
  "snapshotJobId": "snapshot-2026-12-09-004",
  "baseGeneration": "gen-000041",
  "newGeneration": "gen-000042",
  "baseWatermark": 120,
  "targetWatermark": 123,
  "recordsReplayed": 3,
  "snapshotSha256": "sha256:...",
  "manifestSha256": "sha256:...",
  "currentPublished": true,
  "activeGenerationVerified": true
}
~~~

Log failure phải có phase, base generation, W, T nếu đã xác định, pin token/reference, exception class và commit state. Không ghi payload nghiệp vụ.

## 42. Runbook khi snapshot merge thất bại

1. Xác định snapshotJobId và phase.
2. Đọc CURRENT để biết generation active hiện tại.
3. Xác minh active generation trước khi quyết định tiếp tục.
4. Kiểm tra base generation, W và target T.
5. Xác minh journal segments W+1..T còn đủ và không bị thay đổi.
6. Kiểm tra checksum/sequence/transaction commit marker.
7. Giữ pin nếu candidate có thể resume; nếu không, giữ evidence và tạo job mới.
8. Không publish candidate chưa verify.
9. Không xóa journal segment trước khi generation mới active và retention condition đạt.
10. Sau publish, verify CURRENT và active generation trước khi mở readiness hoặc GC.

Nếu CURRENT không đọc được hoặc generation active không verify, chuyển not-ready và chạy recovery policy riêng.

## 43. Những sai lầm thường gặp

- **Copy file snapshot trong lúc writer đang sửa:** snapshot có thể không nhất quán. Capture immutable state tại watermark.
- **Lấy watermark sau khi serialize:** metadata có thể đi trước bytes. Capture W cùng snapshot view.
- **Replay từ đầu journal:** record đã nằm trong snapshot bị áp dụng lại. Replay sau W.
- **Replay tới EOF:** có thể áp dụng record chưa commit hoặc record append sau target cut. Chốt T.
- **Bỏ qua sequence gap:** tạo state thiếu dữ liệu. Dừng merge.
- **Xóa journal ngay sau khi ghi snapshot:** crash trước publish có thể mất nguồn recovery. Chờ CURRENT verify và retention.
- **Ghi đè generation cũ:** reader có thể đang dùng. Dùng immutable generation.
- **Publish CURRENT trước manifest/snapshot:** reader có thể thấy generation thiếu artifact. Verify candidate trước publish.
- **Chọn generation theo timestamp:** timestamp không phải commit point. Dùng CURRENT.
- **Đọc CURRENT nhiều lần trong một request:** snapshot/index có thể lệch generation. Pin một pointer.
- **GC không biết reader/backup pin:** xóa artifact còn được dùng. Dùng lease/retention.
- **Hai snapshot builder publish không phối hợp:** builder stale có thể ghi đè CURRENT. Dùng publication lock/base check.
- **Coi atomic move là power-loss durability:** cần force và semantics của provider/backend.

## 44. Quy trình thực hành hoàn chỉnh

Thực hiện theo thứ tự:

1. Tạo store có generation 41, snapshot watermark 120 và journal committed tới 123.
2. Xây parser xác minh framing, length, checksum và commit marker.
3. Xây state reducer áp dụng record theo sequence.
4. Capture immutable snapshot state tại W=120.
5. Pin journal segments bắt đầu sau W.
6. Ghi snapshot candidate, force và verify checksum.
7. Chốt target watermark T=123 dưới commit barrier.
8. Replay record 121-123 theo thứ tự và kiểm tra continuity.
9. Verify state cuối và dedup/transaction metadata.
10. Ghi generation 42 bất biến và manifest.
11. Force artifact và manifest theo durability policy.
12. Lấy publication lock và xác minh base CURRENT chưa đổi.
13. Publish CURRENT trỏ gen-42.
14. Đọc lại CURRENT và verify active generation.
15. Mở reader pin trên gen-42, sau đó thử snapshot gen-43 để xác minh reader cũ vẫn nhất quán.
16. Chỉ release journal pin và GC segment cũ khi retention/reader/backup conditions đạt.
17. Thêm crash injection ở mọi boundary và chạy recovery.

## 45. Tiêu chí nghiệm thu

| Tiêu chí | Kết quả mong đợi |
|---|---|
| Snapshot capture | State và watermark W thuộc cùng consistent cut |
| Journal pin | Segment sau W không bị GC trong snapshot job |
| Replay | Chỉ apply committed records W+1..T |
| Sequence | Không gap hoặc duplicate không được giải quyết |
| Transaction | Không snapshot/replay giữa transaction chưa commit |
| Snapshot artifact | Checksum và record count hợp lệ |
| Manifest | Generation, watermark và inventory nhất quán |
| CURRENT | Trỏ tới generation đã publish và verify |
| Reader | Dùng một generation xuyên suốt operation |
| Journal tail | Record sau T vẫn còn và bắt đầu đúng boundary |
| Crash trước CURRENT | Generation cũ vẫn active |
| Crash quanh CURRENT | Recovery xác minh pointer và candidate |
| GC | Không xóa generation/segment còn pinned |
| Concurrent snapshot jobs | Candidate stale không ghi đè generation mới hơn |
| Startup | Chỉ mở readiness sau active generation verification |

## Kết luận

Snapshot và journal chỉ có thể hợp nhất an toàn khi snapshot phản ánh một consistent cut tại watermark W, journal cần thiết được pin, và các record committed từ W+1 tới target watermark T được replay đúng thứ tự, đúng một lần. Candidate phải trở thành generation bất biến, có manifest và checksum được xác minh trước khi CURRENT được publish. Reader đọc CURRENT một lần và pin generation trong suốt operation; GC chỉ xóa artifact khi không còn reader, backup, recovery hoặc snapshot job tham chiếu. Nếu crash xảy ra quanh publication, đọc lại commit point và verify generation thay vì chọn file theo timestamp. Quy trình hoàn chỉnh phải kiểm tra sequence continuity, transaction boundary, journal tail, active generation và retention trước khi service tiếp tục phục vụ.
