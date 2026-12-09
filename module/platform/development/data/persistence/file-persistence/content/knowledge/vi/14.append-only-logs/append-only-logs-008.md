# Phát lại nhật ký để dựng trạng thái trong bộ nhớ

Trong ứng dụng Java lưu dữ liệu bằng tệp, trạng thái trong RAM thường chỉ là bản biểu diễn hiện thời của dữ liệu đã được commit xuống đĩa. Khi process khởi động lại, các object, map, cache và index trong bộ nhớ đều mất. Ứng dụng phải đọc snapshot/checkpoint cùng nhật ký dữ liệu, xác minh các record đã commit rồi áp dụng chúng theo đúng thứ tự để dựng lại trạng thái.

Quá trình này gọi là phát lại nhật ký (journal replay). Replay không phải đọc từng dòng log chẩn đoán rồi đoán trạng thái. Nó là một bước recovery có quy tắc: chọn điểm bắt đầu hợp lệ, parse record theo schema, kiểm tra sequence và checksum, áp dụng từng thay đổi bằng logic xác định, sau đó chỉ công bố trạng thái khi toàn bộ vùng dữ liệu cần phục hồi đã hợp lệ.

## 1. Trạng thái trong bộ nhớ được dựng từ đâu?

Một hệ thống file persistence thường có hai thành phần dữ liệu chính:

- **Snapshot:** ảnh chụp trạng thái tại một sequence/checkpoint. Snapshot giúp giảm số record phải replay.
- **Journal:** chuỗi record mô tả các thay đổi đã commit sau checkpoint hoặc từ lúc khởi tạo hệ thống.

Nếu chưa có snapshot, ứng dụng có thể bắt đầu từ trạng thái ban đầu rồi replay toàn bộ journal. Khi journal dài, cách này làm thời gian khởi động tăng. Snapshot cho phép bắt đầu từ trạng thái đã biết tại sequence `C` rồi chỉ replay các record sau `C`.

```text
Trạng thái ban đầu
       |
       | record 1..100
       v
Snapshot tại sequence 100
       |
       | replay record 101..125
       v
Trạng thái trong RAM tại sequence 125
```

Trạng thái sau replay phải tương đương trạng thái ứng dụng đã commit trước khi process dừng. Các cấu trúc dẫn xuất như index, cache tra cứu hoặc thống kê có thể được dựng lại từ trạng thái chính hoặc từ journal theo quy tắc riêng.

### 1.1. Snapshot không thay thế journal

Snapshot là một checkpoint của trạng thái, còn journal giữ lịch sử thay đổi sau checkpoint. Nếu snapshot tại sequence 100 đã được công bố hợp lệ, recovery không cần áp dụng lại record 1 đến 100. Nhưng phải xác minh snapshot thực sự đại diện cho sequence 100 và journal tiếp tục từ sequence phù hợp.

### 1.2. Journal không phải diagnostic log

Replay chỉ sử dụng journal có schema và commit protocol. Diagnostic log có thể bị lọc, rotate, ghi bất đồng bộ hoặc mất khi crash; nó không đủ điều kiện làm nguồn khôi phục trạng thái. Diagnostic event có thể giúp theo dõi tiến độ replay, nhưng không được tham gia tính toán trạng thái nghiệp vụ.

## 2. Quy trình recovery khi khởi động

Một quy trình khởi động điển hình gồm các bước:

1. Đọc cấu hình storage root và xác minh thư mục dữ liệu.
2. Lấy khóa recovery/exclusive lock để ngăn writer khác thay đổi journal và snapshot trong lúc phục hồi.
3. Đọc manifest hoặc metadata để xác định snapshot generation và journal segment cần dùng.
4. Xác minh snapshot: magic, format version, length, checksum, generation và last applied sequence.
5. Nạp snapshot vào trạng thái tạm trong bộ nhớ; nếu không có snapshot hợp lệ, dùng trạng thái ban đầu hoặc backup đã được chọn theo recovery policy.
6. Đọc journal từ sequence tiếp theo, xác minh framing, checksum, transaction boundary và thứ tự sequence.
7. Áp dụng từng record đã commit bằng reducer xác định.
8. Kiểm tra bất biến nghiệp vụ và dựng lại index/cache dẫn xuất.
9. Công bố trạng thái đã dựng vào service và chuyển readiness sang `READY`.
10. Nhả recovery lock theo giao thức triển khai.

Nếu một bước bắt buộc thất bại, không đưa service vào trạng thái sẵn sàng ghi. Tùy policy, ứng dụng có thể dừng khởi động, chuyển read-only nếu có snapshot hợp lệ hoặc yêu cầu restore/repair. Không trả về một trạng thái RAM chỉ replay được một phần mà không đánh dấu rõ giới hạn của nó.

## 3. Replay phải xử lý record đã commit theo đúng thứ tự

Một journal record thường có:

| Trường | Vai trò khi replay |
|---|---|
| `formatVersion` | Chọn parser hoặc migration/upcaster tương ứng. |
| `sequence` | Xác định vị trí của thay đổi trong lịch sử. |
| `transactionId` | Nhận diện giao dịch, hỗ trợ retry và phát hiện duplicate. |
| `eventType` | Chọn quy tắc áp dụng thay đổi. |
| `payloadLength` | Xác định ranh giới payload và giới hạn cấp phát. |
| `payload` | Dữ liệu cần để cập nhật trạng thái. |
| `checksum` | Phát hiện record bị thay đổi hoặc ghi thiếu. |
| Commit marker/boundary | Xác định record hoặc nhóm record đã được commit. |

Ví dụ định dạng khái niệm:

```text
magic | version | length | sequence | transactionId
      | eventType | payload | checksum | commit-marker
```

Định dạng thực tế có thể khác. Điều quan trọng là recovery biết chắc record nào hoàn chỉnh và đã commit. Nếu một giao dịch gồm nhiều record, phải có transaction boundary hoặc commit record để replay toàn bộ giao dịch theo một đơn vị. Không áp dụng một nửa giao dịch rồi dừng giữa chừng.

### 3.1. Sequence và thứ tự áp dụng

Nếu journal quy định sequence liên tục, record tiếp theo phải có sequence bằng `lastAppliedSequence + 1`. Record trùng, nhảy sequence hoặc đi lùi phải được xử lý theo format/recovery policy; không tự sắp xếp record theo timestamp để “sửa” thứ tự.

Sequence phải được cấp trong cùng giao thức đồng bộ với append/commit. Nếu cấp sequence ở một thread rồi append ở thread khác không theo thứ tự, journal có thể chứa thứ tự khác với thứ tự số sequence.

Một số hệ thống cho phép sequence nhảy vì có record bị hủy hoặc dùng sequence toàn cục trên nhiều partition. Khi đó quy tắc kiểm tra phải phản ánh schema thực tế; không áp đặt tính liên tục nếu format không cam kết điều đó.

### 3.2. Chỉ replay record đã commit

Nếu record chỉ được xem là commit sau khi frame hoàn chỉnh, checksum đúng và commit marker đã được force, recovery phải tuân thủ đúng định nghĩa đó. Nếu có `BEGIN`, nhiều event và `COMMIT`, chỉ áp dụng nhóm event sau khi commit record của transaction hợp lệ.

Không suy luận commit chỉ từ việc byte còn nằm trong tệp. Một lần ghi có thể đã đến filesystem cache nhưng process chết trước khi hoàn tất giao thức commit; recovery phải căn cứ vào framing và commit boundary đã thiết kế.

## 4. Reducer phải xác định và có thể lặp lại

Reducer là logic chuyển trạng thái từ phiên bản hiện tại sang phiên bản tiếp theo khi áp dụng một event/record.

```text
State(n) + Event(n+1) -> State(n+1)
```

Với cùng trạng thái đầu vào và cùng chuỗi event hợp lệ, reducer phải tạo ra cùng trạng thái kết quả. Tính xác định này giúp replay trên máy khác, sau lần khởi động khác hoặc trong test cho kết quả nhất quán.

Reducer không nên:

- Đọc giờ hiện tại để quyết định trạng thái nếu timestamp không được ghi trong event.
- Sinh random ID mới trong lúc replay.
- Gọi HTTP, gửi email hoặc phát side effect ra hệ thống bên ngoài.
- Đọc file cấu hình có thể thay đổi để diễn giải lại event cũ.
- Phụ thuộc thứ tự iteration không ổn định của collection.

Nếu nghiệp vụ cần thời điểm hoặc ID, hãy lưu giá trị đó trong event lúc commit. Replay dùng đúng giá trị đã ghi, không tạo lại.

### 4.1. Event lưu kết quả cần thiết, không chỉ lưu ý định mơ hồ

Ví dụ, record `BalanceSet(120)` dễ replay xác định hơn record `DepositRequested(20)` nếu cách tính phí, tỷ giá hoặc quy tắc làm tròn có thể thay đổi theo phiên bản. Nếu lưu event dạng command, reducer phải bảo đảm logic lịch sử vẫn tương thích hoặc event có đủ dữ liệu để tái hiện kết quả cũ.

Với hệ thống có thay đổi quy tắc nghiệp vụ, có thể lưu event chứa kết quả đã tính như số tiền thực ghi có, phí, currency và version quy tắc. Điều này tránh việc replay một command cũ bằng logic mới tạo ra trạng thái khác.

### 4.2. Không phát side effect khi replay

Replay có thể chạy lại nhiều lần sau mỗi lần process khởi động. Nếu reducer gửi email hoặc gọi dịch vụ thanh toán, mỗi lần recovery có thể lặp side effect.

Chỉ cập nhật trạng thái nội bộ trong reducer. Nếu cần phát thông báo sau commit, dùng outbox hoặc một cơ chế delivery riêng có transaction ID/idempotency key. Recovery có thể dựng lại outbox state, còn worker gửi thông báo sẽ xử lý retry độc lập.

## 5. Ví dụ reducer dựng trạng thái tài khoản

Ví dụ đơn giản dùng trạng thái bất biến và các event đã chứa kết quả nghiệp vụ:

```java
final class AccountState {
    private final long balanceMinor;
    private final long lastSequence;

    AccountState(long balanceMinor, long lastSequence) {
        this.balanceMinor = balanceMinor;
        this.lastSequence = lastSequence;
    }

    long balanceMinor() {
        return balanceMinor;
    }

    long lastSequence() {
        return lastSequence;
    }

    AccountState with(long nextBalance, long sequence) {
        return new AccountState(nextBalance, sequence);
    }
}

final class AccountEvent {
    enum Type { BALANCE_SET, DEPOSIT_POSTED, WITHDRAWAL_POSTED }

    final Type type;
    final long amountMinor;
    final long resultingBalanceMinor;

    AccountEvent(Type type, long amountMinor, long resultingBalanceMinor) {
        this.type = type;
        this.amountMinor = amountMinor;
        this.resultingBalanceMinor = resultingBalanceMinor;
    }
}

static AccountState apply(AccountState current,
                          long sequence,
                          AccountEvent event) {
    long expectedSequence = Math.addExact(current.lastSequence(), 1L);
    if (sequence != expectedSequence) {
        throw new IllegalStateException("Unexpected journal sequence");
    }

    long nextBalance;
    switch (event.type) {
        case BALANCE_SET:
        case DEPOSIT_POSTED:
        case WITHDRAWAL_POSTED:
            nextBalance = event.resultingBalanceMinor;
            break;
        default:
            throw new IllegalArgumentException("Unsupported event type");
    }

    if (nextBalance < 0) {
        throw new IllegalStateException("Negative account balance");
    }
    return current.with(nextBalance, sequence);
}
```

Ví dụ này minh họa reducer thuần và sequence check; một schema thực tế cần kiểm tra event type, currency, amount range, transaction ID và các bất biến khác. Trường `amountMinor` chỉ được giữ để minh họa payload; nếu reducer không cần nó, có thể bỏ khỏi model hoặc dùng để kiểm tra consistency.

### 5.1. Vì sao state bất biến hữu ích?

Với immutable state, reducer tạo object mới thay vì sửa object đang được reader sử dụng. Nếu replay thất bại giữa chừng, trạng thái tạm chưa được publish và trạng thái service chưa bị thay đổi. Khi replay hoàn tất, ứng dụng có thể công bố một tham chiếu tới root state mới.

Với trạng thái lớn, copy toàn bộ object cho mỗi record có thể tốn chi phí. Có thể dùng mutable builder chỉ tồn tại trong recovery thread, sau đó đóng băng hoặc publish snapshot bất biến khi hoàn tất. Không chia sẻ builder đang mutate với request thread.

## 6. Thuật toán replay từ snapshot và journal

Pseudocode Java dưới đây thể hiện các bước chính. `Snapshot`, `JournalReader`, `JournalRecord` và `Reducer` là abstraction của format cụ thể:

```java
static RecoveredState replay(Snapshot snapshot,
                             JournalReader journal,
                             Reducer reducer) throws IOException {
    AccountState state = snapshot.state();
    long expectedSequence = Math.addExact(
            snapshot.lastSequence(), 1L);

    for (JournalRecord record : journal.readCommittedAfter(
            snapshot.lastSequence())) {
        if (record.sequence() != expectedSequence) {
            throw new IOException("Journal sequence gap or duplicate at "
                    + record.sequence());
        }

        if (!record.checksumValid()) {
            throw new IOException("Journal checksum mismatch at "
                    + record.sequence());
        }

        state = reducer.apply(state, record);
        validateState(state);
        expectedSequence = Math.addExact(expectedSequence, 1L);
    }

    return new RecoveredState(state, expectedSequence - 1L);
}
```

Đây là skeleton minh họa. Trong implementation thật, `readCommittedAfter` phải xử lý byte framing, transaction boundary, partial tail và giới hạn length trước khi tạo `JournalRecord`. Không nên tin một boolean checksum từ object chưa được parser xác minh; parser phải chịu trách nhiệm xác thực byte gốc.

### 6.1. Nạp snapshot trước, replay phần đuôi sau

Snapshot phải ghi `lastSequence` hoặc checkpoint tương đương. Recovery chỉ đọc journal record có sequence sau checkpoint. Nếu journal segment bắt đầu tại sequence 101 nhưng snapshot nói checkpoint 100, điều đó khớp. Nếu snapshot nói 120 nhưng journal segment chỉ có record 101 trở đi, cần biết segment cũ có được giữ vì backup hay manifest sai; không tự replay lại record 101 lên trạng thái 120.

### 6.2. Không có snapshot hợp lệ

Nếu không có snapshot, có thể replay từ trạng thái ban đầu khi journal đầy đủ từ sequence đầu tiên. Nếu journal đã được truncate theo checkpoint mà snapshot mất/hỏng, không thể dựng lại bằng phần journal còn lại. Cần restore snapshot từ backup hoặc một generation khác đã xác minh.

Không chọn snapshot chỉ vì tên file có sequence lớn nhất. Chọn generation theo manifest đã commit và xác minh checksum/version. File lớn nhất có thể là file tạm hoặc snapshot chưa được publish.

## 7. Phục hồi phần đuôi journal và phát hiện corruption

Khi process chết giữa lúc append, phần cuối journal có thể chứa một frame chưa hoàn chỉnh. Recovery cần phân biệt:

- **Tail chưa hoàn chỉnh:** EOF xảy ra trước khi đủ header/payload/checksum/commit marker theo framing. Nếu format và commit protocol cho phép, có thể cắt về offset cuối của record/transaction hợp lệ.
- **Record hoàn chỉnh nhưng checksum sai:** có thể là corruption, lỗi thiết bị hoặc ghi sai; không tự động bỏ qua như một tail bình thường.
- **Corruption ở giữa journal:** có record hợp lệ phía sau vùng hỏng hoặc sequence không thể tiếp tục. Cần dừng và dùng quy trình repair/restore đã định.
- **Record hợp lệ nhưng vi phạm nghiệp vụ:** checksum đúng không làm payload trở nên hợp lệ; dừng replay và điều tra schema/logic.

Chỉ truncate tail dưới exclusive recovery lock và sau khi parser xác định chính xác `validEnd`. Giữ bản sao hoặc lưu forensic artifact nếu chính sách yêu cầu. Không dùng `readLine()` hoặc tìm newline cuối cùng nếu journal dùng binary framing hay payload có thể chứa newline.

### 7.1. Không bỏ qua record lỗi để replay tiếp

Nếu record sequence 42 lỗi nhưng record 43 vẫn có mặt, bỏ qua 42 rồi áp dụng 43 có thể tạo trạng thái không hợp lệ. Ví dụ record 42 tạo tài khoản, record 43 nạp tiền; bỏ qua record tạo tài khoản khiến record sau tham chiếu một đối tượng không tồn tại.

Recovery nên fail closed, đánh dấu store cần repair và bảo toàn dữ liệu để điều tra. Chỉ có thể bỏ qua loại record nếu schema quy định rõ nó không ảnh hưởng trạng thái hoặc có cơ chế transaction abort/tombstone hợp lệ.

### 7.2. Transaction nhiều record

Nếu một giao dịch ghi nhiều event, có thể dùng cấu trúc:

```text
BEGIN transaction-9
EVENT sequence-51 ...
EVENT sequence-52 ...
COMMIT transaction-9 checksum-...
```

Replay gom các event theo transaction ID và chỉ áp dụng sau khi commit record hợp lệ. Nếu EOF trước `COMMIT`, transaction chưa hoàn chỉnh và không được áp dụng. Nếu record ở giữa transaction sai checksum, recovery dừng theo corruption policy.

## 8. Xử lý duplicate và idempotency

Duplicate có thể xuất hiện do retry sau timeout, lỗi phản hồi hoặc giao thức append có kết quả chưa rõ. Replay phải dựa trên quy tắc định danh giao dịch:

- Nếu sequence là duy nhất và liên tục, record trùng sequence phải bị phát hiện.
- Transaction ID đã áp dụng không được làm nghiệp vụ chạy lần thứ hai.
- Nếu cùng transaction ID xuất hiện với payload khác, đó là xung đột nghiêm trọng, không phải duplicate hợp lệ.
- Nếu format cho phép duplicate delivery, reducer hoặc dedup index phải xác định record nào đã được áp dụng.

Một cách là lưu `lastAppliedSequence` cùng một tập transaction ID gần đây hoặc một index dedup có thể dựng lại. Nếu cần chống duplicate trong toàn bộ lịch sử, index dedup phải có retention tương ứng hoặc journal schema phải bảo đảm transaction ID duy nhất.

Nếu snapshot là điểm bắt đầu replay, mọi thông tin dedup cần thiết cho các giao dịch trước checkpoint phải được lưu trong snapshot hoặc một index bền vững có cùng generation. Nếu không, recovery có thể quên transaction cũ đã áp dụng và nhận lại cùng transaction ID như một giao dịch mới.

Không dùng `HashSet` chỉ trong RAM làm nguồn duy nhất nếu trạng thái dedup cần tồn tại sau restart. Hãy lưu transaction ID trong journal/snapshot hoặc dựng lại index từ journal.

## 9. Rebuild index và cache dẫn xuất

Sau khi trạng thái chính được replay, ứng dụng thường cần dựng lại các cấu trúc phục vụ truy vấn:

- Map từ account ID đến account state.
- Index từ transaction ID đến sequence/offset.
- Index theo tên, ngày hoặc loại record.
- Cache tổng hợp như số lượng bản ghi hoặc số dư theo nhóm.
- Lookup table cho quan hệ giữa các đối tượng.

Nếu những cấu trúc này là dữ liệu dẫn xuất, có thể dựng lại từ state hoặc journal. Chúng không nên được coi là nguồn sự thật độc lập nếu không có giao thức đồng bộ riêng.

Có hai cách phổ biến:

1. **Rebuild sau replay:** dựng index từ trạng thái chính đã khôi phục. Dễ kiểm chứng nhưng có thể tốn thời gian và bộ nhớ.
2. **Rebuild trong lúc replay:** mỗi event cập nhật cả state và index tạm. Nhanh hơn khi thiết kế đúng, nhưng reducer phải giữ nhất quán nhiều cấu trúc và không được publish một phần.

Nếu index được lưu thành file để tăng tốc, header cần ghi source generation/checkpoint và checksum. Khi checkpoint không khớp hoặc index hỏng, bỏ index và dựng lại từ nguồn sự thật. Không dùng index stale như thể nó tương ứng với trạng thái mới nhất.

## 10. Versioning và thay đổi schema qua thời gian

Journal có thể tồn tại lâu hơn phiên bản ứng dụng đã ghi nó. Khi schema thay đổi, recovery phải biết cách đọc record cũ.

Các chiến lược thường gặp:

- **Versioned parser:** chọn parser theo `formatVersion` của record.
- **Upcaster:** chuyển payload cũ sang model event hiện hành trước khi reducer áp dụng.
- **Migration:** tạo journal/snapshot generation mới theo schema mới và giữ backup.
- **Compatibility window:** hỗ trợ đọc một số version cũ trong thời gian xác định.

Ví dụ, version 1 lưu `amount` theo đơn vị đồng; version 2 lưu `amountMinor` theo đơn vị nhỏ nhất của currency. Upcaster phải chuyển đổi chính xác theo quy tắc cũ, không dựa vào cấu hình hiện tại hoặc locale.

Nếu gặp event type hoặc version không hỗ trợ, không bỏ qua rồi tiếp tục replay trừ khi format có quy định rõ đó là extension không ảnh hưởng trạng thái. Dừng recovery và báo lỗi tương thích.

## 11. Replay không phải chạy lại command hiện tại

Command là yêu cầu đầu vào như “nạp 20” hoặc “đặt chỗ”. Event là kết quả đã được chấp nhận và commit như “đã ghi có 20”, “phí 2”, “số dư mới 118”. Replay áp dụng event đã commit, không gọi lại command handler với các dependency hiện tại.

Nếu replay command bằng code mới, kết quả có thể thay đổi vì:

- Quy tắc tính phí đã đổi.
- Tỷ giá hoặc cấu hình hiện tại khác.
- Thời gian hiện tại khác.
- Dữ liệu tham chiếu bên ngoài đã đổi.
- Một dịch vụ phụ thuộc không còn khả dụng.

Vì vậy, journal cần lưu đủ dữ liệu để áp dụng thay đổi đã quyết định tại thời điểm commit. Nếu thiết kế dùng command log, phải version hóa logic xử lý và bảo đảm tính xác định qua thời gian.

## 12. Công bố trạng thái sau khi replay hoàn tất

Trong lúc replay, state đang được dựng chỉ là trạng thái tạm. Request thread không nên truy cập nó cho đến khi:

- Snapshot và journal đã được xác minh.
- Tất cả record cần thiết đã được áp dụng.
- Sequence cuối đã được xác định.
- Các bất biến nghiệp vụ đã đạt.
- Index/cache cần thiết đã sẵn sàng hoặc có cơ chế lazy-build rõ ràng.

Một cách là giữ root state trong biến local, sau đó gán vào một trường `volatile` hoặc `AtomicReference` duy nhất khi hoàn tất:

```java
private volatile RecoveredState published;

void startRecovery() throws IOException {
    RecoveredState recovered = loadSnapshotAndReplay();
    validateRecoveredState(recovered);
    this.published = recovered;
}

RecoveredState currentState() {
    RecoveredState state = published;
    if (state == null) {
        throw new IllegalStateException("Store is not ready");
    }
    return state;
}
```

Ví dụ này giả định `RecoveredState` và toàn bộ object graph được publish là immutable hoặc không còn bị mutate trong recovery thread. Nếu state mutable, cần đồng bộ mọi lần đọc/ghi và không để tham chiếu nội bộ thoát ra ngoài.

### 12.1. Readiness là một trạng thái rõ ràng

Không chỉ dựa vào việc constructor hoàn tất. Store có thể có trạng thái:

- `RECOVERING`: đang xác minh và replay.
- `READY`: có thể nhận request theo chế độ bình thường.
- `READ_ONLY`: cho phép đọc từ snapshot đã xác minh nhưng không nhận ghi.
- `RECOVERY_REQUIRED`: phát hiện lỗi cần can thiệp hoặc restore.
- `FAILED`: không thể khởi động an toàn.

Health check và request handler phải phản ánh trạng thái này. Không trả về dữ liệu rỗng như thể đó là trạng thái hợp lệ khi replay thất bại.

## 13. Recovery lock và nhiều process

Nếu nhiều process có thể dùng cùng storage root, startup replay phải phối hợp với writer đang hoạt động. Nếu process A replay trong khi process B append journal hoặc publish snapshot, A có thể dựng trạng thái từ một tập dữ liệu không nhất quán.

Một quy trình đơn giản:

1. Mở stable lock file.
2. Lấy exclusive `FileLock` cho toàn bộ store hoặc partition.
3. Đọc manifest/snapshot/journal và replay.
4. Xác minh sequence và generation cuối.
5. Công bố trạng thái trong process A.
6. Nhả lock theo giao thức.

Nếu cần nhiều process cùng phục vụ reader, có thể dùng shared lock khi đọc generation bất biến; writer lấy exclusive lock khi commit. Nhưng mỗi process vẫn cần dựng state riêng trong RAM. Khi process khác commit sau khi A replay xong, A phải có cơ chế refresh, polling sequence, subscription hoặc từ chối mô hình multi-writer/multi-reader không đồng bộ.

FileLock không tự gửi thông báo rằng journal đã có record mới. Khóa chỉ điều phối truy cập trong thời gian giữ khóa.

## 14. Tối ưu thời gian replay

Khi journal lớn, replay có thể làm startup chậm. Các cách tối ưu:

- Tạo snapshot định kỳ theo sequence hoặc dung lượng journal.
- Dùng record framing gọn và parser streaming thay vì nạp toàn bộ journal vào RAM.
- Dùng buffer có kích thước giới hạn và kiểm tra payload length trước cấp phát.
- Dựng index trong cùng lượt replay nếu điều đó giảm đọc lại dữ liệu.
- Phân vùng journal khi các partition độc lập và không có giao dịch chéo cần thứ tự toàn cục.
- Theo dõi checkpoint lag để chủ động tạo snapshot trước khi recovery quá lâu.
- Lưu progress metrics theo sequence, nhưng không ghi progress đó vào nguồn sự thật theo cách tạo vòng lặp side effect.

Không chia replay song song chỉ bằng cách chia file thành nhiều đoạn byte. Các event có thể phụ thuộc nhau; cần xác định partition và thứ tự áp dụng trong từng partition. Nếu có invariant toàn cục, cần một bước merge/validation sau khi replay.

### 14.1. Snapshot mới phải nhất quán với journal

Khi tạo snapshot, hệ thống cần một checkpoint sequence `C` nhất quán. Snapshot phải chứa đúng state sau khi áp dụng đến `C`; journal sau đó phải tiếp tục từ `C + 1` theo schema. Có thể dùng lock hoặc cơ chế snapshot isolation/generation để bảo đảm writer không làm thay đổi state giữa lúc snapshot đang được tạo.

Chỉ sau khi snapshot được ghi, force, kiểm tra checksum và publish qua manifest mới được coi là checkpoint hợp lệ. Journal cũ chỉ được archive/xóa sau khi backup và retention policy cho phép.

## 15. Theo dõi và chẩn đoán replay

Diagnostic log/metrics có thể ghi:

- Snapshot generation và checkpoint sequence đã chọn.
- Sequence bắt đầu và sequence cuối sau replay.
- Số record và transaction đã áp dụng.
- Thời gian parse, checksum validation, reducer và index rebuild.
- Số byte journal đã đọc và số byte tail không hoàn chỉnh.
- Event type không hỗ trợ, sequence gap hoặc checksum mismatch.
- Kết quả cuối: `READY`, `READ_ONLY`, `RECOVERY_REQUIRED` hoặc `FAILED`.

Không ghi toàn bộ payload nghiệp vụ vào diagnostic log. Log chỉ tham chiếu sequence/transaction ID và thông tin cần điều tra. Nếu diagnostic logger không khả dụng, recovery vẫn phải tuân theo journal và có thể dùng metric/health channel khác.

## 16. Kiểm thử replay và phục hồi

Các kiểm thử quan trọng:

| Tình huống | Kết quả mong đợi |
|---|---|
| Không có snapshot, journal đầy đủ | Dựng đúng state từ trạng thái ban đầu. |
| Snapshot tại sequence C và journal từ C+1 | Dựng state tương đương replay toàn bộ lịch sử. |
| Snapshot checksum sai | Không nạp snapshot; dùng fallback/restore policy rõ ràng. |
| Record có checksum sai ở giữa journal | Dừng recovery, không bỏ qua để tiếp tục. |
| EOF giữa frame cuối | Xử lý tail theo commit/framing policy; không áp dụng record chưa hoàn chỉnh. |
| Sequence trùng hoặc nhảy trái schema | Báo lỗi và chuyển recovery-required. |
| Transaction nhiều event thiếu commit marker | Không áp dụng transaction một phần. |
| Transaction ID duplicate cùng payload | Xử lý idempotent theo hợp đồng. |
| Transaction ID duplicate khác payload | Báo xung đột. |
| Event version cũ | Upcast/migrate đúng hoặc từ chối rõ ràng. |
| Event type không hỗ trợ | Không âm thầm bỏ qua. |
| Reducer thất bại giữa replay | Không publish state tạm. |
| Diagnostic logger thất bại | Không làm thay đổi kết quả replay. |
| Process khác append trong lúc recovery | Lock protocol ngăn thay đổi không nhất quán. |
| Replay hoàn tất nhưng index rebuild lỗi | Chỉ vào READY nếu index là tùy chọn và có đường dựng lại; nếu bắt buộc thì recovery thất bại. |

Nên có test property-based: tạo một chuỗi event hợp lệ, áp dụng trực tiếp trong một lần chạy, sau đó snapshot ở nhiều checkpoint và replay phần còn lại. Kết quả cuối phải bằng trạng thái tham chiếu. Thêm fault injection tại các điểm ghi record, commit marker, force, snapshot publish và index rebuild.

## 17. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
|---|---|---|
| Replay diagnostic log | Message không có schema và commit guarantee. | Replay data journal. |
| Áp dụng record theo timestamp | Thứ tự có thể sai khi clock lệch/trùng. | Dùng sequence và commit order. |
| Replay record chưa commit | Áp dụng giao dịch dở dang. | Xác minh commit boundary trước reducer. |
| Reducer gọi HTTP hoặc gửi email | Side effect lặp lại mỗi lần recovery. | Dùng reducer thuần và outbox. |
| Dùng giờ hiện tại/random khi replay | Cùng journal tạo state khác nhau. | Ghi kết quả/time/ID trong event. |
| Bỏ qua checksum lỗi để tiếp tục | State có thể thiếu dependency. | Dừng và repair/restore theo policy. |
| Chọn snapshot theo tên lớn nhất | Có thể chọn generation chưa publish. | Chọn theo manifest và xác minh checksum. |
| Publish cache giữa chừng | Reader thấy trạng thái chỉ replay một phần. | Dựng state tạm rồi publish một lần. |
| Append sau tail lỗi mà không recovery | Frame mới nối vào record dở. | Xác định valid end và xử lý tail dưới lock. |
| Xem index là nguồn sự thật | Index stale/hỏng làm sai truy vấn. | Rebuild từ state/journal. |

## 18. Checklist thiết kế replay

- [ ] Snapshot có generation, format version, checksum và last applied sequence.
- [ ] Manifest xác định snapshot/journal generation được công bố.
- [ ] Journal record có framing, sequence, transaction ID và commit boundary.
- [ ] Chỉ record/transaction đã commit mới được áp dụng.
- [ ] Parser kiểm tra length và giới hạn trước khi cấp phát.
- [ ] Replay theo sequence/commit order, không theo timestamp.
- [ ] Reducer xác định, không gọi external side effect và không dùng dữ liệu hiện tại để diễn giải lịch sử.
- [ ] Event version cũ có upcaster/migration hoặc bị từ chối rõ ràng.
- [ ] Tail chưa hoàn chỉnh được phân biệt với corruption và checksum mismatch.
- [ ] Transaction nhiều record được áp dụng toàn bộ hoặc không áp dụng.
- [ ] Duplicate transaction ID được xử lý idempotent và phát hiện payload conflict.
- [ ] Index/cache dẫn xuất được rebuild hoặc xác minh checkpoint.
- [ ] State chỉ được publish sau khi replay và validation hoàn tất.
- [ ] Readiness chặn request trong lúc recovery hoặc khi store lỗi.
- [ ] Nhiều process được phối hợp bằng lock/generation protocol.
- [ ] Có test snapshot, replay, corruption, crash, version migration và concurrency.

## Kết luận

Phát lại nhật ký là quy trình dựng trạng thái trong bộ nhớ từ snapshot/checkpoint và các thay đổi đã commit trong journal. Recovery phải xác minh format, checksum, sequence và transaction boundary trước khi áp dụng record. Reducer cần xác định và không phát side effect; các index/cache dẫn xuất được dựng lại hoặc kiểm tra theo generation tương ứng.

Hãy dựng trạng thái trong vùng tạm, giữ khóa phù hợp trong lúc recovery, phân biệt tail chưa hoàn chỉnh với corruption và chỉ công bố state khi toàn bộ bước bắt buộc đã thành công. Snapshot giúp giảm thời gian replay nhưng phải khớp checkpoint với journal. Khi thiết kế đúng, ứng dụng Java có thể khởi động lại và tái tạo trạng thái nhất quán mà không phụ thuộc vào các object RAM đã mất hoặc diagnostic log không có bảo đảm phục hồi.
