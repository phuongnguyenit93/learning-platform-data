# Phối hợp bản chụp với vị trí đã áp dụng trong nhật ký

Snapshot giúp ứng dụng khôi phục trạng thái nhanh mà không phải phát lại toàn bộ nhật ký từ đầu. Để snapshot có thể dùng làm điểm bắt đầu đáng tin cậy, nó phải lưu cùng trạng thái dữ liệu một mốc cho biết **đến vị trí nào trong log các bản ghi đã được áp dụng đầy đủ**. Khi khởi động, ứng dụng nạp snapshot rồi chỉ phát lại các bản ghi nằm sau mốc đó.

Mốc này thường được gọi là applied position, applied-through sequence hoặc checkpoint. Nó không đồng nghĩa với vị trí cuối cùng đã ghi vào log. Một bản ghi có thể đã được append và force xuống đĩa nhưng chưa được áp dụng vào trạng thái đang chụp. Nếu snapshot ghi nhầm vị trí đã append thay vì vị trí đã áp dụng, recovery có thể bỏ mất cập nhật. Nếu snapshot ghi mốc thấp hơn trạng thái thực tế, recovery có thể áp dụng trùng một thao tác.

Bài học thuộc module DATA_PERSISTENCE_FILE_PERSISTENCE: thiết kế lưu trữ bền vững bằng tệp trong Java qua Path, Files, định dạng bản ghi và tổ chức thư mục. Snapshot cần phối hợp với append-only log, ghi nguyên tử, checksum, khóa writer, retention, backup và kiểm thử crash. Mục tiêu là tạo ra một checkpoint nhất quán, có thể xác minh và có thể dùng để tiếp tục replay đúng từ phần log còn lại.

Sau bài học, người học có thể:

- Phân biệt log position đã ghi với log position đã áp dụng.
- Chọn quy ước mốc inclusive hoặc exclusive và áp dụng nhất quán.
- Chụp trạng thái cùng applied position tại một consistent cut.
- Lưu generation, log identity, sequence và checksum trong snapshot.
- Publish snapshot an toàn trước khi cập nhật con trỏ hiện hành.
- Khôi phục bằng cách nạp snapshot rồi replay phần log phía sau checkpoint.
- Chỉ xóa log segment đã được snapshot bao phủ và không còn consumer cần đến.
- Xử lý log phân đoạn, nhiều partition, bản ghi trùng, gap và snapshot lỗi.
- Kiểm thử crash ở từng ranh giới ghi, force, rename và truncate.

## 1. Snapshot và log giải quyết hai phần khác nhau

Log lưu lịch sử các thao tác theo thứ tự. Snapshot lưu một biểu diễn trạng thái đã được tính từ một phần lịch sử đó.

Ví dụ, log có các bản ghi:

    LSN 101: tạo tài khoản A
    LSN 102: nạp 500 vào tài khoản A
    LSN 103: trừ 120 từ tài khoản A
    LSN 104: tạo tài khoản B

Nếu snapshot chứa trạng thái sau khi áp dụng bản ghi 102, metadata của snapshot phải ghi applied-through LSN là 102. Khi recovery:

- Khôi phục trạng thái từ snapshot.
- Bỏ qua LSN 101 và 102 vì chúng đã được phản ánh trong snapshot.
- Replay LSN 103 và 104 theo đúng thứ tự.

Trạng thái cuối cùng phải tương đương với việc replay cả bốn bản ghi từ trạng thái rỗng.

Snapshot không phải bản sao của log. Nó thường không giữ đủ thông tin để tái tạo lịch sử, audit hoặc trả lời mọi truy vấn lịch sử. Nếu ứng dụng cần lịch sử đầy đủ, cần giữ log hoặc một kho archive riêng theo chính sách.

## 2. Phân biệt vị trí đã ghi và vị trí đã áp dụng

Một log writer có thể đã append nhiều bản ghi vào tệp, trong khi state machine mới áp dụng đến một bản ghi trước đó.

Giả sử:

- Log đã ghi và force đến LSN 210.
- State trong bộ nhớ đã áp dụng hoàn tất đến LSN 208.
- LSN 209 và 210 đang chờ xử lý.

Snapshot chụp state hiện tại phải ghi applied-through = 208. Nếu ghi 210, recovery sẽ bỏ qua hai thao tác chưa được phản ánh trong snapshot.

Ngược lại, nếu state đã áp dụng đến 210 nhưng snapshot ghi applied-through = 208, recovery có thể áp dụng lại 209 và 210. Với thao tác không idempotent như cộng số dư, việc này làm sai dữ liệu.

Ba khái niệm cần tách biệt:

| Khái niệm | Ý nghĩa |
| --- | --- |
| Appended position | Bản ghi cuối cùng đã được thêm vào log |
| Durable/committed position | Bản ghi cuối cùng đã được bảo đảm bền vững theo giao thức commit |
| Applied position | Bản ghi cuối cùng đã được áp dụng đầy đủ vào state được snapshot |

Trong một thiết kế write-ahead log, bản ghi phải được ghi bền vững trước khi state dựa trên bản ghi đó được công bố là committed. Applied position có thể thấp hơn durable position trong lúc hệ thống đang xử lý backlog. Snapshot phải lưu mốc thực sự tương ứng với payload state của nó.

## 3. Chọn quy ước checkpoint rõ ràng

Một checkpoint có thể diễn đạt theo hai cách:

- Inclusive: snapshot đã áp dụng mọi bản ghi đến và bao gồm LSN N. Recovery bắt đầu từ bản ghi có LSN lớn hơn N.
- Exclusive: snapshot đã áp dụng mọi bản ghi có LSN nhỏ hơn N. Recovery bắt đầu từ bản ghi N.

Ví dụ, snapshot chứa state đến hết LSN 500:

    appliedThrough = 500
    replay condition: record.lsn > appliedThrough

Không trộn hai quy ước trong cùng hệ thống. Tên field nên thể hiện rõ ý nghĩa, chẳng hạn appliedThroughLsn thay vì position chung chung.

### 3.1. Nếu vị trí là byte offset

Với log là tệp nhị phân, checkpoint có thể lưu byte offset sau bản ghi cuối cùng đã áp dụng. Offset phải nằm đúng ranh giới record, thường là byte đầu của bản ghi kế tiếp.

Không lưu một offset mà không kèm định danh segment. Khi log được rotate, offset trong mỗi segment bắt đầu lại từ đầu. Một vị trí đầy đủ có thể là:

    logGeneration = 7
    segmentId = 42
    nextByteOffset = 8192

Nếu có thể, dùng LSN tăng đơn điệu làm mốc logic và lưu thêm segment/offset để định vị vật lý. LSN giúp recovery và retention ít phụ thuộc vào việc file được rotate hoặc di chuyển.

### 3.2. Nếu log có nhiều partition

Một snapshot bao phủ nhiều log partition cần một vector checkpoint:

    partition-0: appliedThrough = 1200
    partition-1: appliedThrough = 845
    partition-2: appliedThrough = 991

Không thay vector bằng một số lớn nhất. Mỗi partition có thứ tự riêng. Nếu các thao tác giữa partition phụ thuộc nhau, snapshot còn cần một consistent cut bảo đảm không bao gồm hiệu ứng ở phía sau nhưng bỏ qua nguyên nhân ở phía trước.

## 4. Các invariant của snapshot và log

Một thiết kế đáng tin cậy cần giữ các invariant sau:

1. Payload snapshot và applied position mô tả cùng một trạng thái tại cùng một thời điểm logic.
2. Applied position chỉ tiến sau khi thao tác tương ứng đã được áp dụng đầy đủ.
3. Recovery chỉ replay các bản ghi sau checkpoint theo quy ước đã chọn.
4. Mọi bản ghi cần replay vẫn còn trong log hoặc archive có thể truy cập.
5. Snapshot mới phải được ghi và xác minh trước khi con trỏ hiện hành trỏ đến nó.
6. Chỉ truncate log sau khi snapshot và metadata công bố checkpoint đã bền vững.
7. Một snapshot hỏng hoặc không tương thích không được dùng làm cơ sở phục hồi.
8. Không có hai writer cùng cập nhật snapshot pointer hoặc truncate log mà thiếu giao thức khóa.

Hai invariant đầu đặc biệt quan trọng. Nếu payload phản ánh đến LSN 700 nhưng metadata ghi 699, recovery có thể áp dụng trùng LSN 700. Nếu payload mới chỉ phản ánh đến 699 nhưng metadata ghi 700, recovery bỏ qua một cập nhật.

## 5. Chụp consistent cut giữa state và applied position

Snapshot phải đọc state và applied position như một cặp nhất quán. Không đọc state trước, chờ một lúc rồi đọc position sau nếu writer vẫn đang cập nhật.

Ví dụ lỗi:

1. Snapshot thread sao chép state khi state đã áp dụng đến LSN 40.
2. Writer áp dụng LSN 41.
3. Snapshot thread đọc applied position = 41.
4. Snapshot lưu payload đến 40 nhưng metadata ghi 41.

Recovery sẽ bỏ qua LSN 41 và làm mất cập nhật.

### 5.1. Chụp dưới cùng một khóa

Nếu writer cập nhật state và applied position dưới cùng một khóa JVM, snapshot thread có thể lấy khóa đó để sao chép cả hai:

    SnapshotInput captureSnapshot() {
        stateLock.lock();
        try {
            State immutableCopy = state.deepCopy();
            long applied = lastAppliedLsn;
            return new SnapshotInput(immutableCopy, applied);
        } finally {
            stateLock.unlock();
        }
    }

Việc cập nhật state và lastAppliedLsn cũng phải nằm trong cùng vùng tới hạn:

    stateLock.lock();
    try {
        applyRecord(record);
        lastAppliedLsn = record.lsn();
    } finally {
        stateLock.unlock();
    }

Trong ví dụ, deepCopy phải tạo một bản sao độc lập. Nếu nó chỉ sao chép tham chiếu đến các map/list có thể thay đổi, việc serialize sau khi nhả khóa vẫn có thể đọc một state hỗn hợp.

### 5.2. Serialize ngoài khóa bằng bản sao bất biến

Giữ khóa trong suốt quá trình serialize một state lớn có thể chặn writer quá lâu. Một cách phổ biến:

1. Lấy khóa.
2. Sao chép state sang cấu trúc bất biến hoặc copy-on-write.
3. Đọc lastAppliedLsn trong cùng vùng khóa.
4. Nhả khóa.
5. Serialize và ghi bản sao bất biến ra đĩa.

Snapshot vẫn nhất quán vì payload và position cùng được chụp tại một điểm. Các log record mới có thể tiếp tục được áp dụng vào state sống trong khi snapshot cũ được serialize.

### 5.3. Snapshot nhiều cấu phần

Nếu state gồm nhiều tệp hoặc nhiều aggregate, cần một cơ chế tạo snapshot nhất quán trên toàn bộ cấu phần. Có thể dùng một khóa toàn kho, barrier giữa các writer hoặc một giao thức consistent cut. Không ghép tùy tiện file A chụp ở LSN 100 với file B chụp ở LSN 110 nếu chúng có invariant phụ thuộc lẫn nhau.

## 6. Định dạng snapshot nên chứa những gì?

Snapshot cần đủ metadata để kiểm tra nó thuộc log nào, schema nào và đã bao phủ lịch sử đến đâu.

Một envelope có thể chứa:

    magic
    formatVersion
    snapshotGeneration
    storeId
    logId
    appliedThroughLsn
    createdAt
    payloadLength
    payloadChecksum
    payload

Ý nghĩa:

| Field | Mục đích |
| --- | --- |
| magic | Nhận diện file snapshot |
| formatVersion | Phiên bản cấu trúc envelope |
| snapshotGeneration | Phân biệt các lần tạo snapshot |
| storeId | Ngăn nạp snapshot từ kho dữ liệu khác |
| logId | Xác nhận snapshot thuộc đúng log |
| appliedThroughLsn | Mốc inclusive cuối cùng đã áp dụng |
| createdAt | Hỗ trợ quan sát và chẩn đoán |
| payloadLength | Phát hiện file bị cắt hoặc length sai |
| payloadChecksum | Kiểm tra tính toàn vẹn payload |
| payload | State được serialize |

Nếu dùng nhiều partition, thay appliedThroughLsn bằng vector checkpoint hoặc cấu trúc tương ứng. Nếu log có generation/epoch, snapshot cần lưu identity đó để không replay nhầm log đã được tạo lại.

Checksum nên bao phủ cả metadata quan trọng lẫn payload, hoặc dùng một checksum envelope bao gồm tất cả các field có ảnh hưởng đến diễn giải snapshot. Nếu chỉ checksum payload mà applied position bị thay đổi, file có thể vẫn vượt qua checksum nhưng recovery sẽ sai.

## 7. Ghi snapshot an toàn

Không ghi trực tiếp đè snapshot hiện hành. Nếu process chết giữa lúc ghi, snapshot duy nhất có thể bị cắt cụt. Hãy ghi một generation mới vào tệp tạm rồi publish sau khi xác minh.

Quy trình tổng quát:

1. Capture state và applied position nhất quán.
2. Serialize snapshot generation mới.
3. Ghi vào tệp tạm trong cùng filesystem với thư mục snapshot.
4. Gọi force để đẩy nội dung và metadata tệp theo khả năng của provider.
5. Đọc lại hoặc xác minh checksum, length và metadata.
6. Đổi tên tệp tạm thành tên generation bất biến.
7. Force thư mục nếu nền tảng/provider có cơ chế hỗ trợ và yêu cầu durability cần điều đó.
8. Cập nhật con trỏ CURRENT bằng một lần ghi tạm và atomic replace.
9. Chỉ sau khi checkpoint đã công bố bền vững mới xem xét retention log cũ.

Tên file ví dụ:

    snapshots/
      snapshot-000041.bin
      snapshot-000042.bin
      CURRENT

Không tái sử dụng tên generation đã tồn tại. Generation bất biến giúp recovery có thể quay về snapshot cũ nếu snapshot mới hỏng hoặc pointer chưa được cập nhật hoàn chỉnh.

### 7.1. Force dữ liệu snapshot

Với FileChannel, có thể dùng force(true) sau khi ghi:

    try (FileChannel channel = FileChannel.open(
            temp,
            StandardOpenOption.CREATE_NEW,
            StandardOpenOption.WRITE)) {
        writeSnapshot(channel, snapshot);
        channel.force(true);
    }

CREATE_NEW giúp tránh ghi đè tệp tạm của một lần chạy khác. Tên tạm nên duy nhất theo generation hoặc UUID. force(true) yêu cầu đồng bộ nội dung và metadata của tệp theo hợp đồng provider; nó không tự bảo đảm metadata thư mục cha đã bền vững trên mọi hệ điều hành. Nếu yêu cầu durability bao gồm cả việc tên file mới tồn tại sau mất điện, cần xác minh cách đồng bộ directory entry trên nền tảng triển khai; Java không có một API portable bảo đảm fsync thư mục trên mọi provider.

### 7.2. Xác minh trước publish

Trước khi pointer trỏ đến generation mới, xác minh:

- Magic và format version hợp lệ.
- Store ID và log ID khớp kho hiện tại.
- Payload length đúng với kích thước thực.
- Checksum đúng.
- Applied position không vượt durable/committed position hợp lệ.
- Payload có thể deserialize và qua kiểm tra invariant nghiệp vụ.

Nếu xác minh thất bại, bỏ generation mới khỏi danh sách có thể dùng và giữ snapshot cũ.

## 8. Publish snapshot qua con trỏ CURRENT

Một cách an toàn là để snapshot generation bất biến và dùng file CURRENT nhỏ để chỉ generation hiện hành:

    CURRENT.tmp -> ghi "snapshot-000042.bin"
    force(CURRENT.tmp)
    atomic replace CURRENT.tmp thành CURRENT

Khi crash:

- Nếu generation mới chưa được publish, CURRENT vẫn trỏ snapshot cũ.
- Nếu generation mới đã hoàn tất nhưng CURRENT chưa đổi, snapshot mới chỉ là file mồ côi; có thể kiểm tra và dùng trong lần recovery sau theo chính sách.
- Nếu CURRENT đã đổi, generation được trỏ tới phải tồn tại và qua xác minh.

Atomic rename cần cùng filesystem và phụ thuộc provider. Java có thể hỗ trợ ATOMIC_MOVE; nếu provider không hỗ trợ, không được giả định thao tác thay thế vẫn nguyên tử. Có thể dùng journal cho pointer update hoặc giữ hai pointer/generation để recovery phân loại.

Nếu cập nhật CURRENT không rõ đã thành công hay chưa, không xóa generation cũ hoặc log cũ. Đọc lại CURRENT, xác minh target và quyết định theo trạng thái thực tế.

## 9. Recovery: nạp snapshot rồi replay phần log phía sau

Một thuật toán khôi phục điển hình:

1. Đọc CURRENT và tìm generation được chỉ định.
2. Xác minh snapshot: magic, version, store/log identity, length, checksum và schema.
3. Nếu snapshot không hợp lệ, thử generation trước đó hoặc khởi tạo từ checkpoint khác còn hợp lệ.
4. Deserialize payload thành state.
5. Đặt lastAppliedLsn bằng appliedThroughLsn trong snapshot.
6. Tìm log record đầu tiên có LSN lớn hơn appliedThroughLsn.
7. Kiểm tra thứ tự, tính liên tục và checksum của từng record.
8. Áp dụng record theo đúng thứ tự.
9. Chỉ cập nhật lastAppliedLsn sau khi apply hoàn tất.
10. Khi replay đến durable log tail, xác minh invariant rồi mới cho ứng dụng nhận request mới.

Snapshot generation cũ chỉ là phương án fallback nếu các log segment từ checkpoint cũ đến durable tail vẫn còn và đúng log identity. Nếu các segment đó đã bị truncate, snapshot cũ không thể tự phục hồi những thao tác nằm sau nó. Vì vậy, retention của snapshot và retention của log phải được lập kế hoạch cùng nhau.

Ví dụ:

    Snapshot:
      appliedThroughLsn = 500

    Log:
      498, 499, 500, 501, 502, 503

    Recovery:
      skip 498..500
      apply 501, 502, 503

Không bắt đầu replay từ record có LSN bằng checkpoint nếu checkpoint là inclusive. Một lỗi lệch một đơn vị có thể gây duplicate hoặc mất dữ liệu.

## 10. Xử lý log hỏng, thiếu hoặc có gap

Trong lúc replay, có thể gặp:

- Record cuối cùng bị ghi dở do crash.
- Checksum record sai.
- LSN bị lặp.
- LSN nhảy cóc.
- Segment cần thiết đã bị xóa quá sớm.
- Log generation không khớp snapshot.

Ứng dụng phải có quy tắc rõ ràng:

| Tình huống | Cách xử lý |
| --- | --- |
| Tail record chưa hoàn chỉnh, không có record hợp lệ phía sau | Có thể cắt bỏ tail chưa commit theo định dạng log |
| Checksum sai ở giữa log | Dừng recovery và báo corruption; không bỏ qua để tiếp tục |
| LSN trùng | Xác minh duplicate/retry theo idempotency; không apply mù quáng |
| LSN bị thiếu | Dừng nếu log yêu cầu liên tục; tìm segment/archive còn thiếu |
| Log ID/generation không khớp | Từ chối replay log đó |
| Snapshot checksum sai | Thử snapshot generation cũ hoặc backup đã xác minh |

Chỉ cắt tail không hoàn chỉnh khi định dạng và commit protocol chứng minh các byte cuối chưa tạo thành một record đã commit. Không xóa record hỏng ở giữa rồi tiếp tục vì có thể che giấu mất dữ liệu.

## 11. Vì sao phải giữ log đến khi snapshot được công bố bền vững?

Giả sử snapshot mới đã được ghi xong nhưng CURRENT vẫn trỏ snapshot cũ. Nếu ứng dụng xóa các log record mà snapshot mới bao phủ trước khi cập nhật CURRENT bền vững, crash sẽ để lại:

- Snapshot cũ là checkpoint duy nhất được CURRENT công bố.
- Log cần replay sau snapshot cũ đã bị xóa.
- Snapshot mới tồn tại nhưng chưa được công bố hoặc không được recovery tin cậy.

Khi đó không còn đường khôi phục đầy đủ.

Thứ tự an toàn:

    1. Capture consistent state + applied position.
    2. Write snapshot generation.
    3. Force and validate snapshot.
    4. Publish snapshot generation.
    5. Force/publish CURRENT pointer.
    6. Verify CURRENT points to valid snapshot.
    7. Only then consider deleting covered log segments.

Retention có thể giữ lại một hoặc nhiều snapshot cũ để dự phòng. Log cũng có thể cần giữ cho replica, backup, consumer, audit hoặc tiến trình đang replay độc lập.

## 12. Tính toán log segment nào có thể truncate

Với log chia segment, metadata segment nên lưu khoảng LSN bao phủ:

    segment-0001: firstLsn=1,   lastLsn=100
    segment-0002: firstLsn=101, lastLsn=200
    segment-0003: firstLsn=201, lastLsn=300

Nếu snapshot đã áp dụng đến LSN 250, segment 0001 và 0002 được snapshot bao phủ hoàn toàn. Segment 0003 vẫn chứa LSN 251..300 cần cho recovery.

Chỉ xem xét xóa segment nếu:

- Snapshot checkpoint đã publish và xác minh.
- Segment có lastLsn nhỏ hơn hoặc bằng appliedThroughLsn.
- Không còn reader, replica hoặc consumer cần segment.
- Backup/archive cần thiết đã hoàn tất theo chính sách.
- Log retention policy cho phép xóa.

Không xóa một segment chỉ vì tên hoặc timestamp của nó cũ hơn snapshot. Dựa trên LSN và metadata đã xác minh.

### 12.1. Giữ lại segment cũ hơn để rollback

Nếu dung lượng cho phép, giữ một khoảng log hoặc snapshot generation cũ có thể giúp rollback khi phát hiện snapshot mới bị lỗi logic sau publish. Tuy nhiên, rollback snapshot không đơn giản nếu hệ thống đã nhận thêm write mới; cần biết log nào còn để replay lại và tránh công bố trạng thái lùi.

## 13. Phối hợp snapshot với nhiều log hoặc partition

Khi một state được cập nhật từ nhiều log độc lập, một checkpoint đơn lẻ không mô tả đủ tiến độ.

Ví dụ:

    snapshot generation: 18
    log-A appliedThrough: 900
    log-B appliedThrough: 740
    log-C appliedThrough: 1120

Snapshot phải lưu vector position và recovery phải replay phần còn lại của từng log tương ứng.

### 13.1. Consistent cut cho thao tác có quan hệ

Nếu một giao dịch tạo record ở log A rồi tham chiếu nó trong log B, không thể chụp snapshot ở trạng thái đã áp dụng tham chiếu B nhưng chưa áp dụng record A. Cần barrier hoặc protocol ghi nhận quan hệ nhân quả giữa các log.

Các lựa chọn:

- Một global sequence cho toàn bộ thao tác.
- Coordinator phát checkpoint barrier cho tất cả partition.
- Ghi dependency hoặc transaction commit marker đủ để recovery xác định thứ tự.
- Tạm dừng apply ở ranh giới đã chọn, capture vector position rồi tiếp tục.

Không tự ý lấy giá trị lớn nhất trong vector làm một checkpoint chung.

### 13.2. Hợp nhất snapshot từ nhiều nguồn

Nếu merge snapshot của nhiều shard, mỗi snapshot phải có shard identity, generation và checkpoint riêng. Merge cần một quy tắc xung đột xác định: version, timestamp đáng tin cậy, sequence toàn cục hoặc quy tắc nghiệp vụ. Không dùng timestamp máy cục bộ như thứ tự tuyệt đối khi đồng hồ giữa máy có thể lệch.

Sau khi merge, tạo một snapshot mới với metadata mô tả chính xác các checkpoint nguồn đã được kết hợp. Nếu merge tạo ra state mới, không giả vờ nó thuộc một LSN duy nhất nếu không có global ordering tương ứng.

## 14. Tránh áp dụng trùng và mất bản ghi

Checkpoint giúp tránh replay phần log đã được snapshot phản ánh, nhưng recovery vẫn cần xử lý duplicate do retry, crash hoặc log replication.

Các biện pháp:

- Mỗi record có LSN hoặc event ID duy nhất trong phạm vi log.
- Apply và cập nhật applied position theo cùng một giao thức.
- Nếu operation có thể được gọi lại, thiết kế idempotent hoặc có deduplication key.
- Kiểm tra sequence liên tục nếu định dạng yêu cầu.
- Không nâng applied position trước khi apply thành công.

Với một state machine chạy trong bộ nhớ, crash làm mất cả state lẫn applied position trong RAM; recovery bắt đầu từ snapshot bền vững rồi replay. Nếu applied position được lưu riêng trên đĩa, việc cập nhật nó và state phải có một giao thức atomic/transaction tương ứng. Ghi state trước rồi ghi position sau có thể dẫn đến duplicate; ghi position trước state có thể dẫn đến mất update.

### 14.1. Apply phải có ranh giới lỗi rõ ràng

Không phải mọi hàm apply đều tự động atomic. Nếu apply(record) thay đổi một phần map rồi ném exception trước khi hoàn tất, lastAppliedLsn vẫn chưa tăng nhưng state trong bộ nhớ đã bị thay đổi một phần. Nếu ứng dụng bắt lỗi rồi tiếp tục, retry record đó có thể áp dụng một phần thao tác hai lần.

Khi apply thất bại, chọn một chính sách rõ ràng:

- Thực hiện thay đổi trên bản sao hoặc transaction riêng rồi mới thay state hiện hành.
- Có undo/rollback đủ tin cậy để đưa state về trước khi apply.
- Đánh dấu store không sẵn sàng, bỏ state trong bộ nhớ và dựng lại từ snapshot cùng log.

Không tiếp tục nhận write hoặc tạo snapshot từ state đã biết là có thể bị apply dở. Applied position chỉ được tăng sau khi toàn bộ thay đổi của record hoàn tất.

## 15. Ví dụ Java: ghi envelope snapshot

Ví dụ sau minh họa cấu trúc dữ liệu và checksum. Đây là mã rút gọn; ứng dụng cần định nghĩa serializer, giới hạn payload và quy tắc byte order cụ thể.

    record SnapshotMetadata(
            int formatVersion,
            long generation,
            String storeId,
            String logId,
            long appliedThroughLsn,
            long payloadLength,
            byte[] checksum) {}

    record SnapshotEnvelope(
            SnapshotMetadata metadata,
            byte[] payload) {}

Hai khai báo record dùng cú pháp Java 16 trở lên. Với Java 8 hoặc Java 11, thay chúng bằng các lớp immutable có constructor, field final và accessor tương ứng.

Khi serialize, tính checksum trên phần metadata được chuẩn hóa và payload. Không serialize byte[] checksum vào chính vùng được checksum theo cách tạo vòng lặp. Một định dạng dễ kiểm tra là:

    [magic]
    [format version]
    [generation]
    [store id length + bytes]
    [log id length + bytes]
    [applied-through LSN]
    [payload length]
    [payload checksum]
    [payload bytes]

Khi đọc, giới hạn độ dài trước khi cấp phát bộ nhớ. Không tin payloadLength từ file mà chưa kiểm tra nó nằm trong giới hạn cấu hình và không vượt kích thước file thực tế.

## 16. Ví dụ Java: capture và ghi snapshot generation

Ví dụ sau mô tả thứ tự capture rồi ghi file tạm:

    SnapshotInput input = captureSnapshot();
    long generation = nextGeneration();
    Path temp = snapshotDir.resolve(
        "snapshot-" + generation + ".tmp"
    );
    Path published = snapshotDir.resolve(
        "snapshot-" + generation + ".bin"
    );

    byte[] payload = serializer.serialize(input.state());
    byte[] encoded = encodeEnvelope(
        generation,
        storeId,
        logId,
        input.appliedThroughLsn(),
        payload
    );

    try (FileChannel channel = FileChannel.open(
            temp,
            StandardOpenOption.CREATE_NEW,
            StandardOpenOption.WRITE)) {
        ByteBuffer buffer = ByteBuffer.wrap(encoded);
        while (buffer.hasRemaining()) {
            channel.write(buffer);
        }
        channel.force(true);
    }

    validateSnapshot(temp);
    Files.move(
        temp,
        published,
        StandardCopyOption.ATOMIC_MOVE
    );

Sau bước này, snapshot generation đã có tên bất biến. Còn phải cập nhật CURRENT bằng giao thức ghi tạm/force/atomic replace trước khi xem generation là checkpoint hiện hành.

Nếu ATOMIC_MOVE không được hỗ trợ, không tự động thay bằng move thường rồi tuyên bố có atomic publication. Có thể dùng journal pointer, hai slot metadata hoặc một giao thức recovery khác đã được kiểm thử trên provider triển khai.

## 17. Ví dụ Java: replay đúng sau checkpoint

Một vòng replay có thể diễn đạt:

    long lastApplied = snapshot.appliedThroughLsn();

    for (LogRecord record : log.readFrom(lastApplied)) {
        if (record.lsn() <= lastApplied) {
            continue;
        }

        if (record.lsn() != lastApplied + 1) {
            throw new LogGapException(
                "Thiếu LSN sau " + lastApplied
            );
        }

        apply(record);
        lastApplied = record.lsn();
    }

Ví dụ giả định LSN liên tục và log.readFrom có thể trả cả record tại vị trí bắt đầu. Nếu log cho phép sequence có khoảng trống hoặc dùng partition, thay kiểm tra bằng quy tắc sequence thực tế. Cập nhật lastApplied chỉ sau khi apply thành công.

Nếu apply ném lỗi, dừng recovery và giữ nguyên snapshot/log để chẩn đoán. Không tiếp tục sang record tiếp theo vì thứ tự state machine có thể đã bị phá vỡ.

## 18. Kiểm thử crash và fault injection

Kiểm thử snapshot cần mô phỏng process chết tại từng ranh giới, không chỉ kiểm tra rằng file snapshot có tồn tại.

| Điểm crash | Trạng thái có thể còn lại | Kết quả recovery mong đợi |
| --- | --- | --- |
| Trước khi capture | Snapshot cũ và log | Dùng snapshot cũ |
| Trong lúc ghi temp | Temp chưa hoàn chỉnh | Bỏ temp, dùng snapshot cũ |
| Sau force temp, trước validate | Temp có thể đầy đủ | Chỉ dùng nếu validate đạt |
| Sau validate, trước publish generation | Temp hợp lệ | Dùng snapshot cũ; temp là orphan |
| Sau publish generation, trước CURRENT | Generation mới và pointer cũ | Dùng snapshot cũ hoặc adopt generation theo policy |
| Trong lúc ghi CURRENT.tmp | Pointer cũ và temp dở | Dùng pointer cũ |
| Sau force CURRENT.tmp, trước replace | Pointer cũ và temp mới | Dùng pointer cũ |
| Sau replace CURRENT, trước truncate | Snapshot mới được công bố, log cũ còn | Nạp snapshot mới, replay phần sau |
| Trong lúc truncate segment cũ | Có thể thiếu một phần log | Chỉ an toàn nếu checkpoint đã durable và segment được xác định chính xác |
| Trong lúc replay | Snapshot và log vẫn còn | Khởi động lại từ snapshot rồi replay lại |

### 18.1. Các test bắt buộc

- Snapshot payload và applied position được capture cùng một lock/barrier.
- Writer tiếp tục apply trong khi snapshot copy được serialize.
- Crash sau append/force log nhưng trước apply.
- Crash sau apply nhưng trước cập nhật applied position.
- Snapshot position thấp hơn hoặc cao hơn payload để xác nhận validator phát hiện.
- Checksum sai ở metadata và payload.
- Snapshot thuộc storeId hoặc logId khác.
- CURRENT trỏ đến file không tồn tại.
- Snapshot mới hỏng nhưng snapshot cũ còn hợp lệ.
- Log bị thiếu segment sau khi checkpoint được publish.
- Duplicate LSN và gap LSN trong replay.
- Nhiều writer cùng yêu cầu snapshot hoặc truncate.

### 18.2. Kiểm tra tương đương trạng thái

Một test quan trọng là so sánh hai cách tạo state:

1. Replay toàn bộ log từ trạng thái ban đầu.
2. Nạp snapshot tại LSN N rồi replay phần log sau N.

Hai kết quả phải tương đương về state nghiệp vụ, checksum chuẩn hóa hoặc invariant. Chạy test với nhiều vị trí N, bao gồm ngay trước/sau các thao tác cập nhật quan trọng.

## 19. Các lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách sửa |
| --- | --- | --- |
| Lưu last appended thay vì last applied | Bỏ mất record chưa apply | Capture applied position cùng state |
| Snapshot state và position ở hai thời điểm khác nhau | Metadata không mô tả payload | Capture dưới cùng lock/barrier |
| Replay từ LSN bằng checkpoint inclusive | Apply trùng thao tác | Replay strictly greater than checkpoint |
| Replay từ LSN sau checkpoint exclusive | Bỏ mất một record | Xác định quy ước inclusive/exclusive |
| Ghi đè snapshot hiện hành trực tiếp | Crash làm mất snapshot tốt | Ghi generation bất biến rồi publish |
| Đổi CURRENT trước khi snapshot durable | Pointer trỏ file chưa hoàn chỉnh | Force, validate snapshot trước |
| Truncate log trước khi CURRENT bền vững | Mất đường recovery | Publish checkpoint trước, truncate sau |
| Chỉ checksum payload | Metadata position có thể bị sửa | Checksum cả metadata quan trọng |
| Dùng offset mà thiếu segment ID | Replay nhầm sau rotation | Lưu log generation/segment/offset |
| Dùng max LSN cho nhiều partition | Bỏ sót tiến độ từng partition | Lưu vector checkpoint |
| Bỏ qua gap hoặc corruption giữa log | Tạo state không đầy đủ | Dừng recovery và báo lỗi |
| Giữ một snapshot duy nhất | Không có fallback khi file hỏng | Giữ generation cũ theo retention |

## 20. Checklist trước khi đưa vào vận hành

- [ ] Định nghĩa applied position là inclusive hay exclusive.
- [ ] Phân biệt appended, durable/committed và applied position.
- [ ] Capture payload và checkpoint tại cùng consistent cut.
- [ ] Snapshot chứa store ID, log ID/generation, format version và checksum.
- [ ] Ghi snapshot generation mới vào temp bằng CREATE_NEW.
- [ ] Force và xác minh snapshot trước khi publish.
- [ ] CURRENT chỉ trỏ đến generation đã hoàn chỉnh.
- [ ] Recovery xác minh snapshot trước khi deserialize và replay.
- [ ] Replay đúng phần log sau checkpoint và kiểm tra sequence/gap.
- [ ] Giữ log cho đến khi checkpoint mới được publish bền vững.
- [ ] Truncate theo LSN/segment đã xác minh và retention của consumer.
- [ ] Giữ snapshot cũ hoặc backup để fallback.
- [ ] Kiểm thử crash ở mọi ranh giới publish và truncate.
- [ ] So sánh recovery từ snapshot với replay toàn bộ log.
- [ ] Có metric cho snapshot generation, applied LSN, log tail, replay lag và thời gian recovery.

Phối hợp snapshot với applied position biến snapshot thành một checkpoint có ý nghĩa rõ ràng trong lịch sử log. Khi payload và mốc áp dụng được capture nhất quán, snapshot được publish bền vững trước khi log bị truncate, và recovery kiểm tra rồi replay đúng phần còn lại, ứng dụng có thể rút ngắn thời gian khởi động mà vẫn giữ được tính toàn vẹn của dữ liệu.
