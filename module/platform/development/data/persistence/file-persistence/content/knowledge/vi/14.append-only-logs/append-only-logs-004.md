# Đánh số thứ tự và nhận diện bản ghi đã áp dụng

Nhật ký nối tiếp (*append-only log*) lưu các thay đổi bằng cách ghi thêm record ở cuối tệp. Khi ứng dụng khởi động lại, nó đọc log để phát lại các thay đổi chưa có trong snapshot. Nhưng quá trình replay có thể bị chạy lại sau crash, một record có thể được nhận nhiều lần, hoặc reader có thể phát hiện sequence bị thiếu. Nếu không có cách nhận diện record và theo dõi tiến độ đã áp dụng, ứng dụng có thể cộng một khoản tiền hai lần, gửi lại một thông báo hoặc bỏ sót một thay đổi.

Một log đáng tin cậy thường gắn mỗi record với **sequence number** tăng theo thứ tự commit. Khi replay, ứng dụng so sánh sequence với checkpoint `lastAppliedSequence`: record cũ hơn hoặc bằng checkpoint đã được áp dụng; record kế tiếp có thể được áp dụng; record nhảy vượt sequence mong đợi cho thấy có khoảng trống cần điều tra hoặc xử lý theo protocol. Sequence cần được lưu cùng record và được bảo vệ bởi framing/checksum để reader có thể xác minh.

Sequence number không thay thế event ID, transaction ID hoặc revision của từng thực thể. Các định danh này giải quyết các câu hỏi khác nhau. Bài học này trình bày cách chọn và cấp sequence, phát hiện duplicate/gap, lưu checkpoint cùng trạng thái, xử lý crash trong lúc replay, và thiết kế idempotency để việc đọc lại log không làm áp dụng một thay đổi nhiều lần.

## 1. Vì sao cần đánh số thứ tự?

Một append-only log có thể chứa các thay đổi như:

```text
PUT account-A balance=1000
PUT account-B balance=2500
DELETE account-C
```

Nếu các record không có sequence, reader khó xác định thứ tự commit, phát hiện record bị thiếu hoặc biết snapshot đã áp dụng đến đâu. Gắn sequence tạo ra một trật tự rõ ràng:

```text
sequence=101  PUT account-A balance=1000
sequence=102  PUT account-B balance=2500
sequence=103  DELETE account-C
```

Sequence hỗ trợ:

- Phát hiện record bị lặp hoặc record bị bỏ sót.
- Replay phần log nằm sau checkpoint.
- Xác định snapshot bao gồm các thay đổi đến đâu.
- So sánh tiến độ của nhiều consumer.
- Xác định điểm bắt đầu khi compact hoặc tạo segment mới.
- Chẩn đoán thứ tự sự kiện sau khi phục hồi.

Sequence chỉ có ý nghĩa trong phạm vi đã định nghĩa, ví dụ một log hoặc một partition. Nó không tự chứng minh record hợp lệ, không xác thực nội dung và không bảo đảm thao tác nghiệp vụ chỉ được thực hiện đúng một lần.

## 2. Phân biệt sequence, event ID, transaction ID và revision

Không nên dùng một trường ID cho mọi mục đích:

| Trường | Trả lời câu hỏi | Phạm vi thường gặp |
|---|---|---|
| `sequence` | Record đứng ở vị trí nào trong thứ tự log? | Một log hoặc partition |
| `eventId` | Đây có phải cùng một sự kiện được gửi lại không? | Toàn hệ thống hoặc phạm vi nghiệp vụ |
| `transactionId` | Các record này thuộc cùng một giao dịch nào? | Một giao dịch có thể gồm nhiều record |
| `aggregateId` | Record tác động đến thực thể nào? | Một tài khoản, đơn hàng hoặc đối tượng nghiệp vụ |
| `revision` | Đây là phiên bản thứ mấy của một thực thể? | Riêng từng aggregate |
| `checkpoint` | Consumer đã áp dụng đến vị trí nào? | Một consumer trên một log/partition |

Ví dụ, một sự kiện `PaymentCaptured` có `eventId` cố định. Nếu caller retry sau timeout, sự kiện được gửi lại vẫn giữ cùng `eventId`, dù nó có thể được ghi vào một vị trí sequence mới tùy kiến trúc. Một transaction chuyển tiền có thể chứa hai record cập nhật tài khoản và một commit marker; cả ba record có thể có sequence riêng nhưng cùng `transactionId`.

`revision` của một tài khoản không giống sequence toàn log. Hai tài khoản có thể cùng ở revision 7, trong khi log có sequence 1200 và 1201. Revision giúp phát hiện cập nhật cũ hoặc xung đột trên một thực thể; sequence giúp xác định thứ tự của log.

## 3. Đặt sequence trong cấu trúc record

Một record nhị phân có thể có cấu trúc như sau:

```text
+------------+---------+----------+------------+-------------+----------+
| magic      | version | length   | sequence   | eventId     | payload  |
+------------+---------+----------+------------+-------------+----------+
| checksum / record trailer                                         ... |
+-----------------------------------------------------------------------+
```

Đặc tả cần quy định:

- Sequence có kiểu 64 bit signed hay unsigned và byte order nào.
- Sequence bắt đầu từ giá trị nào.
- Sequence có liên tục giữa các record đã commit hay có thể có khoảng trống.
- Sequence được cấp trước khi ghi, trong lúc ghi hay tại điểm commit.
- Sequence được reset khi tạo log mới hay tiếp tục qua segment.
- Checksum bao gồm sequence, event ID, header và payload hay không.
- Version mới xử lý sequence và event ID như thế nào.

Với log văn bản như JSON Lines, có thể lưu trường `sequence` trong mỗi JSON object. Dù dùng văn bản hay nhị phân, sequence phải nằm trong phần dữ liệu được checksum bảo vệ; nếu sequence bị sửa mà checksum không bao phủ nó, reader có thể nhận sai thứ tự.

## 4. Chọn phạm vi sequence

Có hai kiểu phổ biến:

### Sequence toàn log

Một bộ đếm tăng đơn điệu cho tất cả record trong một log. Cách này dễ replay và tạo một watermark duy nhất. Nó phù hợp khi có một writer được điều phối hoặc mọi writer cùng lấy một khóa để cấp sequence.

### Sequence theo partition

Mỗi partition có sequence riêng. Ví dụ `orders-0` có sequence 1, 2, 3; `orders-1` cũng có sequence 1, 2, 3. Consumer lưu checkpoint riêng cho từng partition. Cách này tăng khả năng ghi song song, nhưng không tạo một thứ tự toàn cục giữa các partition.

Không dùng timestamp hệ thống thay cho sequence. Đồng hồ có thể lùi, hai record có cùng thời điểm, máy khác nhau có độ lệch giờ và độ phân giải thời gian không đảm bảo thứ tự commit. Có thể lưu `occurredAt` hoặc `recordedAt` để quan sát, nhưng sequence mới là trật tự được protocol xác nhận.

## 5. Cấp sequence đúng khi append

Với một log có một writer logic, cách đơn giản là:

1. Giữ exclusive writer lock.
2. Lấy `lastCommittedSequence` đã xác minh.
3. Tính sequence kế tiếp.
4. Serialize record với sequence đó.
5. Append toàn bộ record và commit marker nếu protocol cần.
6. Force theo chính sách durability.
7. Chỉ sau khi commit thành công mới cập nhật bộ đếm trong bộ nhớ và xác nhận cho caller.

Không cho hai writer cùng đọc `lastSequence = 50`, rồi cùng tạo record sequence 51. Một trong hai record sẽ bị trùng sequence. Khóa phải bao trùm cả việc đọc sequence, tạo record và append/commit.

Nếu append hoặc `force` báo lỗi, trạng thái commit có thể chưa rõ: một phần hoặc toàn bộ record có thể đã đến filesystem. Writer không nên tiếp tục tăng bộ đếm trong bộ nhớ như thể giao dịch chắc chắn thất bại. Hãy dừng ghi, chạy recovery dưới khóa độc quyền để quét record/commit marker đã xác minh, rồi mới xác định sequence kế tiếp. Việc dùng lại sequence của một record tail chưa commit chỉ an toàn nếu protocol định nghĩa sequence duy nhất giữa các record đã commit và phần tail được truncate/cách ly trước.

Ví dụ tính sequence kế tiếp:

```java
static long nextSequence(long lastCommittedSequence) {
    if (lastCommittedSequence < 0) {
        throw new IllegalArgumentException("Invalid last sequence");
    }
    if (lastCommittedSequence == Long.MAX_VALUE) {
        throw new IllegalStateException("Sequence space exhausted");
    }
    return lastCommittedSequence + 1;
}
```

Không để `long` tràn rồi quay về số âm hoặc số nhỏ. Khi gần cạn sequence, cần tạo epoch/log generation mới hoặc chuyển sang một định dạng có phạm vi sequence khác. Việc rollover phải được đặc tả để không tạo hai record có cùng identity.

## 6. Sequence liên tục hay cho phép khoảng trống?

Một protocol có thể chọn một trong hai quy tắc:

| Quy tắc | Ý nghĩa | Xử lý khi thấy gap |
|---|---|---|
| Liên tục giữa record đã commit | Record kế tiếp phải là `previous + 1` | Dừng replay và báo thiếu/hỏng record |
| Cho phép gap có chủ đích | Một số sequence được reserve hoặc bỏ qua | Cần tombstone/skip marker hoặc metadata giải thích gap |

Với log đơn giản, sequence liên tục giữa các record đã commit dễ kiểm tra hơn. Sequence của record cuối chưa hoàn chỉnh không được xem là đã commit; sau khi tail được phục hồi và truncate, sequence đó có thể được dùng lại nếu protocol định nghĩa sequence chỉ duy nhất giữa record đã commit.

Nếu hệ thống reserve một block sequence trước rồi crash, có thể xuất hiện gap. Khi đó, reader không thể phân biệt gap hợp lệ với record bị mất nếu không có metadata hoặc skip marker. Hãy ghi rõ quy tắc thay vì cho phép gap một cách ngầm định.

## 7. Nhận diện record đã được áp dụng bằng checkpoint

Checkpoint là watermark cho biết consumer đã áp dụng log đến sequence nào. Một snapshot có thể lưu:

```json
{
  "formatVersion": 2,
  "lastAppliedSequence": 1204,
  "state": {
    "account-A": 1000,
    "account-B": 2500
  }
}
```

Khi khởi động:

1. Đọc snapshot và xác minh version/checksum.
2. Lấy `lastAppliedSequence`.
3. Quét log từ đầu hoặc từ checkpoint/index phù hợp.
4. Bỏ qua record có sequence nhỏ hơn hoặc bằng checkpoint.
5. Áp dụng các record mới theo thứ tự và cập nhật watermark trong trạng thái đang dựng.
6. Lưu snapshot mới cùng watermark theo một quy trình commit an toàn.

Nếu snapshot đã bao gồm sequence 1204, record 1204 được đọc lại từ log không được áp dụng lần nữa. Record 1205 là record kế tiếp cần xử lý nếu protocol yêu cầu sequence liên tục.

Checkpoint phải được gắn với đúng log/partition và generation. Một con số `1204` không đủ nếu ứng dụng có nhiều log độc lập hoặc log đã được tạo lại từ đầu.

## 8. Phân loại duplicate, next record và gap

Với sequence liên tục và checkpoint `lastAppliedSequence`, quyết định cơ bản là:

| Điều kiện | Phân loại | Hành động |
|---|---|---|
| `sequence <= lastAppliedSequence` | Đã áp dụng hoặc record cũ | Bỏ qua sau khi xác minh identity theo policy |
| `sequence == lastAppliedSequence + 1` | Record kế tiếp | Áp dụng |
| `sequence > lastAppliedSequence + 1` | Gap | Dừng hoặc yêu cầu phục hồi record bị thiếu |
| `sequence <= 0` hoặc sai miền | Không hợp lệ | Báo corruption |

Mã minh họa:

```java
enum ReplayDecision {
    DUPLICATE_OR_OLD,
    APPLY_NEXT,
    GAP
}

static ReplayDecision classify(long sequence, long lastAppliedSequence) {
    if (sequence <= 0 || lastAppliedSequence < 0) {
        throw new IllegalArgumentException("Invalid sequence");
    }
    if (sequence <= lastAppliedSequence) {
        return ReplayDecision.DUPLICATE_OR_OLD;
    }
    if (lastAppliedSequence == Long.MAX_VALUE) {
        throw new IllegalStateException("Sequence space exhausted");
    }
    if (sequence == lastAppliedSequence + 1) {
        return ReplayDecision.APPLY_NEXT;
    }
    return ReplayDecision.GAP;
}
```

Trong hệ thống thật, record cũ hơn checkpoint có thể bị bỏ qua nhanh nếu checkpoint và snapshot đã được xác minh. Nếu log có thể bị sửa hoặc ghép segment sai, cần xác minh checksum, sequence và generation trước khi tin watermark.

## 9. Không cập nhật checkpoint trước trạng thái

Một lỗi nghiêm trọng là lưu `lastAppliedSequence` trước khi thay đổi trạng thái được lưu bền vững. Giả sử checkpoint được tăng lên 1210 nhưng ứng dụng crash trước khi ghi trạng thái của record 1210. Khi khởi động lại, reader thấy checkpoint 1210 và bỏ qua record đó, khiến thay đổi bị mất vĩnh viễn.

Trình tự an toàn cho snapshot là lưu trạng thái và watermark như một đơn vị:

1. Áp dụng record vào trạng thái mới trong bộ nhớ.
2. Tạo snapshot chứa cả state và `lastAppliedSequence` mới.
3. Ghi snapshot vào tệp tạm.
4. Force và xác minh tệp tạm.
5. Công bố snapshot mới bằng thao tác thay thế an toàn theo provider.
6. Chỉ sau khi công bố thành công mới coi watermark mới là đã lưu.

Nếu crash trước khi snapshot mới được công bố, snapshot cũ vẫn có state và checkpoint cũ; record sẽ được replay lại. Nếu crash sau khi snapshot mới được công bố, state và checkpoint cùng tiến lên. Việc gói chúng trong một snapshot tránh tình huống checkpoint đi trước state.

## 10. Hai cửa sổ crash khi áp dụng record

Giả sử consumer nhận record sequence 1211:

| Thời điểm crash | Điều có thể xảy ra | Cách thiết kế |
|---|---|---|
| Sau khi thay đổi state nhưng trước khi lưu checkpoint | Replay lại 1211 và có nguy cơ áp dụng hai lần | State + checkpoint cùng snapshot hoặc thao tác idempotent |
| Sau khi lưu checkpoint nhưng trước khi thay đổi state | Record bị bỏ qua dù state chưa đổi | Không lưu checkpoint trước state |
| Trong khi ghi snapshot tạm | Tệp tạm dở, snapshot cũ vẫn được dùng | Ghi temp, force, validate, publish |
| Sau khi snapshot mới được công bố | State và checkpoint mới cùng tồn tại nếu cùng một snapshot | Replay bắt đầu sau watermark mới |

Với một trạng thái nằm hoàn toàn trong bộ nhớ, process crash làm mất state đó; khi khởi động lại, state được dựng từ snapshot cũ và replay lại log. Với trạng thái bên ngoài như database, email hoặc API, không thể tự động rollback tác động đã xảy ra; cần idempotency hoặc transaction ở hệ thống đích.

## 11. Idempotency giúp replay an toàn

Một thao tác idempotent có thể được thực hiện nhiều lần mà kết quả cuối vẫn giống thực hiện một lần. Ví dụ:

- Gán `status = PAID` có thể idempotent nếu việc gán lặp không tạo side effect mới.
- Tăng `balance` thêm 100 không idempotent: replay hai lần sẽ tăng 200.
- Gửi email hoặc tạo hóa đơn thường tạo side effect mới mỗi lần.

Đối với thao tác không idempotent, cần nhận diện event đã xử lý bằng `eventId` hoặc transaction ID và lưu dấu dedupe cùng trạng thái được cập nhật. Một inbox/deduplication table có thể giữ event ID đã áp dụng; việc cập nhật state và ghi event ID phải nằm trong cùng transaction của storage đích.

Sequence giúp bỏ qua prefix cũ của cùng log. Event ID giúp nhận ra cùng một sự kiện được gửi lại, kể cả khi nó xuất hiện qua retry hoặc một đường truyền khác. Hai cơ chế bổ sung cho nhau.

## 12. Exactly-once không đến từ sequence đơn lẻ

Giả sử consumer gọi một API thanh toán rồi mới lưu checkpoint:

1. API thanh toán thực hiện thành công.
2. Consumer crash trước khi checkpoint được lưu.
3. Khi khởi động lại, consumer replay record và gọi API lần nữa.

Nếu lưu checkpoint trước khi gọi API, tình huống ngược lại có thể xảy ra: checkpoint đã tiến lên nhưng consumer crash trước khi API được gọi, khiến tác động bị bỏ sót.

Do đó, sequence và checkpoint đơn thuần thường cung cấp nền tảng cho at-least-once replay, không tự bảo đảm exactly-once side effect. Muốn tránh tác động lặp, hệ thống đích cần hỗ trợ idempotency key, deduplication transaction hoặc một giao thức transactional inbox/outbox. Ví dụ, gửi `eventId` làm idempotency key để API đích chỉ thực hiện tác động một lần.

## 13. Giao dịch gồm nhiều record

Một giao dịch có thể ghi nhiều record:

```text
sequence=2101  BEGIN tx-88
sequence=2102  UPDATE account-A
sequence=2103  UPDATE account-B
sequence=2104  COMMIT tx-88
```

Mỗi record có sequence riêng, nhưng ứng dụng chỉ áp dụng toàn bộ giao dịch khi có commit marker hợp lệ. Cần phân biệt:

- `lastValidSequence`: sequence của record cuối có framing và checksum hợp lệ.
- `lastCommittedSequence`: sequence cuối thuộc giao dịch đã commit.
- `lastAppliedSequence`: sequence cuối mà consumer đã áp dụng bền vững.

Ba watermark có thể khác nhau. Nếu log kết thúc sau `UPDATE account-A` nhưng trước `COMMIT`, record có thể hợp lệ về byte nhưng transaction chưa commit. Replay không được áp dụng riêng update đó. Checkpoint nên nằm ở ranh giới transaction đã commit, không chỉ ở ranh giới record hợp lệ.

## 14. Sequence và event ID khi retry ghi

Một request có thể được gửi lại vì caller không nhận được phản hồi dù record đã được commit. Có hai chiến lược:

1. **Giữ event ID cố định:** mỗi lần retry dùng cùng `eventId`; writer kiểm tra dedupe index để không append cùng sự kiện lần nữa.
2. **Append lại nhưng nhận diện duplicate khi replay:** retry tạo record mới với sequence mới nhưng cùng `eventId`; consumer dùng event ID để phát hiện sự kiện đã được áp dụng.

Chiến lược thứ nhất giảm record trùng trong log nhưng cần dedupe index nhất quán với log. Chiến lược thứ hai giữ đầy đủ lịch sử retry nhưng yêu cầu consumer có cơ chế dedupe bền vững. Không tạo `eventId` mới cho mỗi lần retry nếu mục tiêu là nhận diện cùng một yêu cầu.

## 15. Kiểm tra sequence khi quét log

Reader nên xác minh sequence cùng lúc với framing và checksum:

1. Đọc header đầy đủ.
2. Kiểm tra magic, version và length giới hạn.
3. Đọc đủ payload và checksum.
4. Xác minh checksum bao gồm trường sequence.
5. Kiểm tra sequence theo quy tắc của log.
6. Chỉ sau đó mới chuyển record lên replay.

Nếu sequence bị lùi, lặp hoặc nhảy không được phép, dừng replay và báo lỗi. Không tự sắp xếp lại record theo sequence vì thứ tự vật lý của log có thể chính là thứ tự commit; việc sắp xếp có thể che giấu corruption hoặc vi phạm protocol.

Nếu có nhiều segment, mỗi segment nên có header chứa generation, partition ID và `firstSequence`; manifest ghi dải sequence của segment. Reader xác minh segment liền nhau theo quy tắc retention/compaction. Không chỉ dựa vào tên tệp hoặc timestamp để ghép thứ tự.

## 16. Checkpoint cho nhiều consumer

Một log có thể được nhiều consumer đọc với tốc độ khác nhau. Mỗi consumer cần checkpoint riêng:

| Consumer | Checkpoint |
|---|---:|
| Search indexer | 1204 |
| Analytics | 1180 |
| Notification worker | 1198 |

Không dùng một checkpoint chung nếu consumer có thể áp dụng độc lập. Search indexer đã đến 1204 không có nghĩa analytics đã xử lý đến đó.

Nếu log được partition, checkpoint thường là map từ partition ID sang sequence:

```json
{
  "consumer": "analytics-v2",
  "offsets": {
    "partition-0": 1204,
    "partition-1": 982,
    "partition-2": 1107
  }
}
```

Checkpoint cần được lưu bền vững cùng metadata nhận diện log generation. Nếu partition được tạo lại hoặc sequence reset mà checkpoint cũ vẫn còn, consumer có thể bỏ qua record mới. Vì vậy, checkpoint phải gắn với partition identity/epoch chứ không chỉ là một số nguyên.

## 17. Compaction và retention dựa trên watermark

Khi log tăng lớn, ứng dụng có thể tạo snapshot rồi xóa hoặc archive segment cũ. Không nên xóa segment chỉ vì snapshot mới đã được ghi. Cần xác định mọi consumer bắt buộc đã tiến qua sequence đó chưa.

Một watermark retention có thể là sequence nhỏ nhất trong các consumer cần bảo đảm:

```text
consumer A checkpoint = 1204
consumer B checkpoint = 1180
consumer C checkpoint = 1198

minimum required watermark = 1180
```

Nếu consumer B cần replay từ log, không thể xóa dữ liệu sau 1180 mà chưa có snapshot hoặc cơ chế bootstrap thay thế. Các consumer bị bỏ lâu dài cần chính sách expiry, snapshot riêng hoặc đăng ký lại từ đầu.

Compaction nên tạo generation mới, xác minh snapshot và manifest rồi mới xóa segment cũ theo retention policy. Backup phải giữ đủ dữ liệu để khôi phục snapshot và các log cần thiết.

## 18. Khi sequence có khoảng trống hoặc thứ tự không toàn cục

Trong hệ thống nhiều partition, sequence 105 của partition A không nhất thiết xảy ra trước sequence 106 của partition B. Không so sánh hai sequence thuộc hai không gian độc lập như một đồng hồ toàn cục.

Nếu một nghiệp vụ cần thứ tự giữa nhiều partition, phải có cơ chế điều phối bổ sung, ví dụ một sequencer chung, transaction coordinator hoặc quan hệ nhân quả được ghi rõ. Timestamp chỉ là metadata hỗ trợ quan sát, không thay thế một giao thức ordering.

Nếu protocol cho phép skip sequence, cần record `SKIP` hoặc metadata xác nhận sequence đã được bỏ qua. Reader chỉ tiến watermark qua gap khi có bằng chứng theo protocol; không tự nhảy đến sequence lớn nhất vừa thấy.

## 19. Ví dụ replay theo checkpoint

Ví dụ sau minh họa logic replay cho một log đơn, sequence liên tục và checkpoint được lưu cùng snapshot:

```java
long lastApplied = snapshot.lastAppliedSequence();
State working = snapshot.state().copy();

for (LogRecord record : verifiedRecords) {
    ReplayDecision decision = classify(record.sequence(), lastApplied);

    switch (decision) {
        case DUPLICATE_OR_OLD -> {
            // Record đã nằm trong snapshot; không áp dụng lần nữa.
        }
        case APPLY_NEXT -> {
            working.apply(record);
            lastApplied = record.sequence();
        }
        case GAP -> throw new IOException(
                "Missing sequence before " + record.sequence());
    }
}

Snapshot next = new Snapshot(working, lastApplied);
writeSnapshotAtomically(next);
```

`verifiedRecords` phải là các record đã qua kiểm tra framing, checksum, sequence và transaction commit. `working` là bản trạng thái tạm; ứng dụng chỉ công bố snapshot mới sau khi toàn bộ batch replay hợp lệ. `writeSnapshotAtomically` phải ghi state và watermark trong cùng snapshot, force, xác minh và publish theo chính sách storage.

Nếu một transaction gồm nhiều record, hãy nhóm record theo transaction và chỉ gọi `working.applyTransaction(...)` khi commit marker hợp lệ. Khi đó, `lastApplied` chỉ tiến đến sequence commit của transaction.

## 20. Xử lý checkpoint không khớp log

Khi startup, cần phát hiện các tình huống:

| Tình huống | Diễn giải | Hướng xử lý |
|---|---|---|
| Checkpoint thấp hơn sequence cuối log | Còn record cần replay | Replay phần sau checkpoint |
| Checkpoint bằng sequence cuối log | Snapshot đã bắt kịp log | Không cần replay thêm |
| Checkpoint lớn hơn sequence cuối log | Snapshot có thể thuộc generation khác hoặc log bị thiếu | Dừng và xác minh generation/backup; không tự chấp nhận |
| Checkpoint nằm giữa một transaction | Snapshot không ở ranh giới commit | Từ chối hoặc phục hồi theo transaction protocol |
| Partition ID/epoch không khớp | Checkpoint không thuộc log hiện tại | Tạo bootstrap/recovery theo policy |
| Cùng sequence nhưng event ID/payload khác | Trùng sequence hoặc dữ liệu bị thay đổi | Báo corruption/conflict |

Nếu log đã compact và segment cũ bị xóa, checkpoint lớn hơn sequence đầu tiên còn lại có thể hợp lệ. Khi đó manifest/snapshot phải chứng minh generation và dải sequence được giữ. Không áp dụng quy tắc “checkpoint lớn hơn log cuối luôn sai” mà bỏ qua metadata compaction.

## 21. Kiểm thử duplicate, gap và crash

Tạo fixture và kiểm thử ít nhất các trường hợp:

| Trường hợp | Kết quả mong đợi |
|---|---|
| Sequence 1, 2, 3 theo thứ tự | Replay đủ ba record |
| Replay lại sequence đã nằm trong checkpoint | Bỏ qua, state không thay đổi lần nữa |
| Sequence kế tiếp đúng | Áp dụng và tăng watermark |
| Sequence nhảy từ 10 lên 12 khi cần liên tục | Báo gap, không tiến checkpoint qua 11 |
| Sequence lặp nhưng payload khác | Báo conflict/corruption |
| Event ID gửi lại với sequence mới | Dedupe theo event ID nếu protocol yêu cầu |
| Crash trước khi snapshot được publish | Dùng snapshot cũ và replay lại record |
| Crash sau khi snapshot state+checkpoint được publish | Bắt đầu replay sau checkpoint mới |
| Checkpoint được ghi trước state (fixture lỗi) | Phát hiện thiết kế không an toàn; không bỏ record |
| Transaction thiếu commit marker | Không áp dụng transaction |
| Hai writer cùng cấp một sequence | Khóa writer phải ngăn trùng sequence |
| Sequence overflow | Báo hết không gian sequence hoặc rollover theo epoch |
| Consumer partition mới nhưng checkpoint cũ | Phát hiện epoch/partition mismatch |

Kiểm thử crash cần dừng tiến trình tại các điểm giữa apply, snapshot write, force và publish. Process kill không mô phỏng đầy đủ OS crash hoặc power loss; nếu cần chứng minh durability ở các mức đó, phải kiểm thử trên VM/filesystem/thiết bị phù hợp.

## 22. Quan sát và vận hành

Các số liệu hữu ích:

- `lastCommittedSequence`: sequence cuối đã commit trong log.
- `lastAppliedSequence`: watermark của từng consumer.
- `consumerLag`: chênh lệch giữa sequence cuối log và checkpoint consumer trong cùng partition/epoch.
- Số duplicate bị bỏ qua.
- Số gap hoặc sequence conflict.
- Số event ID bị dedupe.
- Thời gian replay và thời gian ghi checkpoint.
- Generation/partition ID của log và snapshot.

Không tính lag bằng cách trừ sequence thuộc hai partition khác nhau. Không log payload nhạy cảm; sequence, event ID và transaction ID thường đủ để truy vết.

Nếu duplicate tăng đột biến, kiểm tra retry policy, timeout và ranh giới lưu checkpoint. Nếu gap xuất hiện, kiểm tra writer concurrency, segment rotation, retention và corruption. Nếu consumer lag tăng, kiểm tra tốc độ replay, side effect bên ngoài và chi phí ghi snapshot.

## 23. Checklist thiết kế

Trước khi đưa sequence và checkpoint vào production, hãy xác nhận:

- Sequence có phạm vi rõ ràng: toàn log hay partition.
- Sequence được ghi trong record và nằm trong vùng checksum.
- Writer được điều phối khi cấp sequence và append.
- Quy tắc liên tục/gap được đặc tả.
- Sequence không bị tràn hoặc reset mà thiếu epoch.
- Event ID, transaction ID và aggregate revision có mục đích riêng.
- Reader phân loại duplicate, next record và gap.
- Checkpoint gắn với log generation/partition identity.
- State và `lastAppliedSequence` được công bố như một đơn vị.
- Transaction nhiều record chỉ tiến checkpoint sau commit marker.
- Side effect bên ngoài có idempotency key hoặc dedupe ở đích.
- Mỗi consumer có checkpoint riêng.
- Compaction giữ dữ liệu cần cho consumer và backup.
- Có kiểm thử duplicate, gap, retry, crash và checkpoint mismatch.

Sequence number tạo ra thứ tự có thể kiểm tra cho các record trong một log; event ID nhận diện cùng một sự kiện; transaction ID nhóm các thay đổi cần commit cùng nhau; checkpoint cho biết consumer đã áp dụng đến đâu. Khi lưu state và checkpoint cùng một snapshot, replay từ log hợp lệ và dùng idempotency cho side effect, ứng dụng có thể xử lý việc đọc lại sau crash mà không áp dụng nhầm một thay đổi nhiều lần. Những quy tắc này biến sequence từ một con số gắn trên record thành một phần của protocol lưu trữ và phục hồi có thể kiểm chứng.
