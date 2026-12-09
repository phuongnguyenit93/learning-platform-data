# Kiểm thử phục hồi chạy lặp mà không nhân bản thay đổi

Phục hồi sau crash thường phải đọc lại journal, WAL hoặc event log. Một record có thể được đọc nhiều lần vì process dừng sau khi ghi dữ liệu nhưng trước khi ghi checkpoint, hoặc vì message broker gửi lại một sự kiện chưa được xác nhận. Nếu mỗi lần đọc lại đều áp dụng thay đổi như một thao tác mới, số dư có thể bị cộng hai lần, counter tăng lặp, file được tạo trùng hoặc một side effect được gửi nhiều lần.

Mục tiêu của recovery idempotent là: với cùng checkpoint hợp lệ và cùng tập record đã commit, chạy phục hồi một lần hay nhiều lần phải tạo ra cùng trạng thái logic. Để đạt điều đó, hệ thống cần định danh thao tác ổn định, ranh giới commit rõ ràng, deduplication metadata được lưu bền vững cùng trạng thái, và quy trình publish checkpoint có thể chạy lại sau crash.

Bài học này tập trung vào kiểm thử phục hồi chạy lặp mà không nhân bản thay đổi trong hệ thống lưu trữ bền vững bằng tệp trong Java. Nội dung bao gồm operation ID, committed log, checkpoint và dedup index, thứ tự force/publish, xử lý side effect bên ngoài, crash-point testing, fault injection và các invariant phải giữ qua nhiều lần restart.

## 1. Vì sao recovery có thể áp dụng một thay đổi nhiều lần?

Giả sử một giao dịch cộng 100 vào số dư:

~~~text
balance trước: 500
operation: add 100
balance sau: 600
~~~

Process có thể dừng ở các thời điểm khác nhau:

- Sau khi đọc operation nhưng trước khi áp dụng.
- Sau khi cập nhật state trong memory nhưng trước khi ghi checkpoint.
- Sau khi ghi checkpoint data nhưng trước khi ghi dedup marker.
- Sau khi commit bền vững nhưng trước khi gửi acknowledgement.
- Sau khi gửi side effect ra hệ thống ngoài nhưng trước khi ghi nhận đã gửi.

Khi restart, hệ thống không thể chỉ dựa vào việc process cũ đã từng thực hiện một dòng code hay chưa. Nó phải dựa vào bằng chứng bền vững: operation nào đã commit, checkpoint bao phủ sequence nào, và operation ID nào đã được áp dụng.

Nếu recovery không phân biệt được trạng thái chưa commit với trạng thái đã commit, nó có thể bỏ sót hoặc nhân bản thay đổi.

## 2. Định nghĩa idempotent recovery

Một thao tác phục hồi là idempotent khi chạy lại với cùng đầu vào và cùng trạng thái commit không làm thay đổi kết quả sau lần chạy đầu.

Với hàm chuyển trạng thái F và state S:

~~~text
F(F(S, operation), operation) = F(S, operation)
~~~

Điều này không có nghĩa mọi lệnh ghi đều được thực hiện đúng một lần. Recovery có thể đọc lại cùng record nhiều lần; điều quan trọng là thay đổi logic chỉ được phản ánh một lần.

Ví dụ:

| Thao tác | Không idempotent | Idempotent |
|---|---|---|
| Tăng counter | counter = counter + 1 mỗi lần replay | Ghi nhận operation ID; ID đã áp dụng thì bỏ qua |
| Tạo file | Tạo tên ngẫu nhiên mỗi lần chạy | Tên xác định theo operation ID và xác minh nội dung |
| Ghi trạng thái | Luôn ghi trạng thái mới không kiểm tra version | Chỉ chuyển từ version dự kiến sang version kế tiếp |
| Gửi email | Gửi lại mỗi lần recovery | Outbox ID ổn định và provider hỗ trợ idempotency |
| Xây index | Append entry lặp lại | Rebuild snapshot mới từ nguồn committed |

## 3. Phân biệt retry, replay và duplicate delivery

Các tình huống có thể dẫn đến cùng một operation xuất hiện nhiều lần:

- Retry: caller gửi lại vì không nhận được kết quả.
- Replay: recovery đọc lại journal sau restart.
- Duplicate delivery: broker hoặc transport giao cùng message nhiều lần.
- Rebuild: index hoặc snapshot được dựng lại từ log.
- Failover: process mới tiếp tục từ checkpoint cũ khi process trước chưa ghi trạng thái hoàn tất.

Không thể giả định chỉ có một lần gọi vì một lần request có thể đi qua nhiều tầng retry độc lập. Operation ID phải được tạo ở nơi biết một yêu cầu logic là cùng một yêu cầu, rồi giữ nguyên qua mọi lần retry.

## 4. Operation ID phải ổn định

Mỗi thay đổi logic cần một định danh duy nhất trong phạm vi được quy định:

~~~text
operationId = payment-req-7f29
streamId    = account-42
sequence    = 1082
payload     = debit 100
digest      = SHA-256(canonical operation bytes)
~~~

Operation ID phải được tạo trước lần ghi đầu tiên và được caller giữ lại khi retry. Nếu mỗi lần retry tạo ID mới, deduplication không thể nhận ra đó là cùng một yêu cầu.

Phạm vi uniqueness cần được ghi rõ:

- Toàn bộ store.
- Một tenant.
- Một stream.
- Một aggregate hoặc tài khoản.
- Một producer/consumer pair.

Nếu ID chỉ unique trong một tenant, khóa dedup phải bao gồm tenant ID. Không so sánh ID trần giữa hai namespace độc lập.

## 5. Cùng operation ID nhưng payload khác là conflict

Deduplication không được âm thầm bỏ qua mọi record có cùng ID. Cần so sánh digest của payload đã canonicalize:

| Operation ID | Digest | Kết quả |
|---|---|---|
| op-10 | hash-A, lần đầu | Áp dụng nếu record đã commit |
| op-10 | hash-A, lần sau | Duplicate hợp lệ; bỏ qua thay đổi |
| op-10 | hash-B | Conflict; cùng ID nhưng nội dung khác |

Nếu cùng ID nhưng payload khác, có thể caller tái sử dụng key sai, dữ liệu bị sửa hoặc protocol có lỗi. Recovery phải dừng/đưa transaction vào conflict handling, không chọn tùy ý bản ghi đầu hay cuối.

Digest phải được tính từ bytes hoặc representation canonical đã đọc và xác minh. Không tin digest do file tự khai báo nếu chưa tính lại từ payload.

## 6. Phải phân biệt record được ghi với record đã commit

Một record xuất hiện trong file chưa có nghĩa là operation đã commit. Writer có thể dừng giữa lúc append hoặc trước commit marker.

Một log có thể dùng các loại record:

~~~text
OPERATION(operationId, sequence, payload, checksum)
COMMIT(transactionId, lastSequence, digest)
ABORT(transactionId)
~~~

Reader chỉ replay operation thuộc transaction có commit record hợp lệ và bền vững. Record ở tail chưa có commit marker được xử lý theo protocol như transaction chưa commit; không áp dụng chỉ vì bytes đã tồn tại.

Với transaction đơn giản, operation record và commit marker có thể nằm trong một frame được thiết kế để kiểm tra hoàn chỉnh. Với transaction nhiều record, commit record phải xác định rõ tập record và digest được commit.

## 7. Thứ tự ghi bền vững

Một thứ tự WAL phổ biến:

1. Cấp operation ID và sequence ổn định.
2. Append operation record có framing và checksum.
3. Force phần operation record theo durability policy.
4. Append commit record.
5. Force commit record.
6. Chỉ sau đó mới trả acknowledgement thành công.

Nếu process dừng trước bước 5, recovery không được coi transaction là committed. Nếu dừng sau bước 5 nhưng trước acknowledgement, caller có thể retry; operation ID ổn định giúp nhận ra duplicate.

Không trả thành công cho caller trước khi commit bền vững nếu contract yêu cầu dữ liệu không mất sau crash. Ngược lại, nếu trả thành công trước commit rồi process dừng, caller tin rằng dữ liệu đã lưu trong khi recovery có thể bỏ operation.

## 8. Dedup marker phải cùng commit boundary với state

Giả sử hệ thống lưu hai thứ riêng:

- File state chứa balance.
- File dedup chứa operation ID đã áp dụng.

Nếu cập nhật state trước rồi crash trước khi cập nhật dedup, replay sẽ cộng lần nữa. Nếu ghi dedup trước rồi crash trước state, replay sẽ bỏ qua operation và làm mất thay đổi.

Do đó, state và dedup metadata phải được commit như một đơn vị logic. Có thể dùng:

- Một immutable generation chứa cả state và dedup index.
- Một manifest duy nhất tham chiếu state file và dedup file cùng generation.
- WAL là nguồn sự thật; state và dedup index chỉ là cache có thể rebuild.
- Transaction journal ghi rõ commit và recovery dựng lại cả hai từ cùng log.

Không cập nhật hai file độc lập rồi giả định cả hai cùng nguyên tử.

## 9. Checkpoint cần lưu watermark và dedup state

Một checkpoint không chỉ chứa dữ liệu đã tính. Nó phải cho biết dữ liệu đó đã bao phủ tới đâu:

~~~json
{
  "checkpointVersion": 1,
  "generation": "gen-120",
  "lastCommittedSequence": 1082,
  "stateFile": "state.bin",
  "dedupIndexFile": "applied-operations.bin",
  "stateSha256": "...",
  "dedupIndexSha256": "..."
}
~~~

Checkpoint cần bảo đảm:

- State phản ánh mọi operation đã commit tới watermark.
- Dedup index hoặc operation identity metadata tương ứng với cùng watermark.
- Manifest xác nhận cả hai artifact cùng generation.
- Checksum và format version được xác minh.
- CURRENT chỉ trỏ tới checkpoint sau khi mọi artifact đã được ghi và xác minh.

Nếu checkpoint chứa state tới sequence 1082 nhưng dedup index chỉ tới 1079, recovery có thể áp dụng lặp operation 1080–1082. Nếu dedup index đi trước state, recovery có thể bỏ qua thay đổi chưa được phản ánh.

## 10. Replay từ checkpoint phải xác định

Một quy trình recovery:

~~~text
Read CURRENT
    |
    v
Verify checkpoint manifest and files
    |
    v
Load state + dedup metadata at same generation
    |
    v
Read committed log after checkpoint watermark
    |
    v
Validate framing, checksum and commit records
    |
    v
Apply operations deterministically
    |
    v
Build candidate checkpoint in staging
    |
    v
Verify candidate state and dedup metadata
    |
    v
Publish one manifest/CURRENT commit point
~~~

Recovery không nên ghi đè state hiện hành từng phần trong lúc replay. Xây candidate generation riêng để crash giữa replay không làm mất checkpoint cũ.

Nếu crash trước khi publish candidate, lần chạy sau bắt đầu từ checkpoint cũ và replay cùng committed log. Nếu crash sau publish, CURRENT trỏ candidate mới và watermark cho biết log nào đã được bao phủ.

## 11. Replay phải có thứ tự và kiểm tra sequence

Với một stream tuần tự:

- Record sequence nhỏ hơn hoặc bằng checkpoint watermark phải được xử lý theo quy tắc duplicate/covered.
- Record tiếp theo phải có sequence đúng theo protocol.
- Gap trong committed range là lỗi integrity.
- Sequence lặp với operation ID/digest giống nhau có thể là duplicate.
- Cùng sequence nhưng operation ID hoặc digest khác là conflict.

Không bỏ qua gap rồi tiếp tục áp dụng record sau. Làm vậy có thể tạo trạng thái không tương ứng với bất kỳ lịch sử commit hợp lệ nào.

Với nhiều stream độc lập, duy trì watermark riêng cho từng stream hoặc partition. Không dùng một sequence toàn cục nếu protocol không định nghĩa nó.

## 12. Java: reducer idempotent cho operation đã commit

Ví dụ sau minh họa một reducer thuần trong memory. Nó giả định parser đã xác minh checksum, transaction commit và digest của operation trước khi gọi:

~~~java
import java.io.IOException;
import java.util.HashMap;
import java.util.Map;
import java.util.Objects;

final class RecoveryReducer {

    record CommittedOperation(
            String operationId,
            long sequence,
            long delta,
            String payloadDigest) {
        CommittedOperation {
            Objects.requireNonNull(operationId);
            Objects.requireNonNull(payloadDigest);
        }
    }

    record State(
            long balance,
            long lastSequence,
            Map<String, String> appliedDigests) {
        State {
            appliedDigests = Map.copyOf(appliedDigests);
        }
    }

    static State apply(State state, CommittedOperation operation)
            throws IOException {

        String priorDigest =
                state.appliedDigests().get(operation.operationId());

        if (priorDigest != null) {
            if (!priorDigest.equals(operation.payloadDigest())) {
                throw new IOException(
                        "Operation ID được dùng lại với payload khác");
            }
            if (operation.sequence() == state.lastSequence()) {
                return state;
            }
            if (operation.sequence() < state.lastSequence()) {
                throw new IOException(
                        "Replay suffix có sequence trùng hoặc sai thứ tự");
            }

            final long duplicateExpectedSequence;
            try {
                duplicateExpectedSequence =
                        Math.addExact(state.lastSequence(), 1);
            } catch (ArithmeticException overflow) {
                throw new IOException("Sequence bị overflow", overflow);
            }
            if (operation.sequence() != duplicateExpectedSequence) {
                throw new IOException("Sequence gap hoặc sai thứ tự");
            }

            // Duplicate đã commit ở sequence mới: không đổi balance,
            // nhưng vẫn tiến watermark để replay record kế tiếp.
            return new State(
                    state.balance(),
                    operation.sequence(),
                    state.appliedDigests());
        }

        if (operation.sequence() <= state.lastSequence()) {
            throw new IOException(
                    "Operation cũ nhưng dedup metadata không có");
        }

        final long expectedSequence;
        try {
            expectedSequence = Math.addExact(state.lastSequence(), 1);
        } catch (ArithmeticException overflow) {
            throw new IOException("Sequence bị overflow", overflow);
        }

        if (operation.sequence() != expectedSequence) {
            throw new IOException("Sequence gap hoặc sai thứ tự");
        }

        final long nextBalance;
        try {
            nextBalance = Math.addExact(
                    state.balance(), operation.delta());
        } catch (ArithmeticException overflow) {
            throw new IOException("Balance bị overflow", overflow);
        }

        Map<String, String> nextDedup =
                new HashMap<>(state.appliedDigests());
        nextDedup.put(
                operation.operationId(), operation.payloadDigest());

        return new State(
                nextBalance,
                operation.sequence(),
                nextDedup);
    }
}
~~~

Reducer nhận phần log committed nằm sau checkpoint watermark và yêu cầu sequence tăng liên tục. Scanner phải bỏ qua phần log đã được checkpoint bao phủ trước khi gọi reducer. Cùng operation ID, digest và sequence được áp dụng lại là no-op; cùng sequence nhưng operation khác hoặc sequence lùi là lỗi. Nếu cùng operation ID/digest xuất hiện ở một sequence mới đã commit, reducer không đổi balance nhưng vẫn tiến watermark. Nếu ID trùng nhưng digest khác, nó báo conflict. Nếu sequence cũ nhưng dedup metadata không có, nó từ chối suy đoán rằng operation đã được áp dụng.

Ví dụ yêu cầu Java 16 trở lên vì dùng record và Map.copyOf. Đây là logic reducer, chưa phải storage transaction. Trong hệ thống thật, state mới và appliedDigests phải được ghi vào cùng candidate generation và được publish bằng một commit point chung.

## 13. Giới hạn của dedup index

Lưu mọi operation ID mãi mãi có thể khiến dedup index tăng không giới hạn. Có thể giảm chi phí bằng:

- Sequence watermark theo stream nếu producer bảo đảm thứ tự và không có operation cũ đến muộn.
- Dedup window có retention dài hơn thời gian retry tối đa.
- Bloom filter để hỗ trợ lookup nhanh, nhưng cần nguồn chính xác khi quyết định bỏ operation.
- Partitioned dedup index theo tenant hoặc stream.
- Compaction đưa operation ID và watermark vào checkpoint mới.

Không xóa dedup entry chỉ vì nó cũ nếu caller vẫn có thể retry operation đó. Nếu dedup window hết hạn, contract phải quy định retry cũ sẽ bị từ chối hoặc cần reconciliation, không được âm thầm áp dụng lại.

## 14. Checkpoint compaction không được quên dedup history

Compaction thường bỏ các record đã được gộp vào snapshot. Nếu snapshot chỉ giữ balance cuối cùng mà bỏ operation ID/watermark, một log cũ được replay lại có thể áp dụng thay đổi lần nữa.

Checkpoint sau compaction phải giữ một trong các bằng chứng:

- lastCommittedSequence cho stream tuần tự.
- Dedup index cho operation ID còn trong retry window.
- Transaction ID và digest cho các transaction có thể replay.
- Epoch/watermark theo partition.

Nếu protocol chỉ cho phép replay strictly after watermark, log segment trước watermark có thể được thu hồi sau khi checkpoint commit và retention cho phép. Không xóa log trước khi checkpoint và dedup metadata đã được xác minh.

## 15. Recovery có thể chạy lại nhiều lần

Xem xét ba lần restart liên tiếp:

~~~text
Run 1:
  load checkpoint 100
  replay 101..120
  build candidate
  crash before CURRENT publish

Run 2:
  load checkpoint 100
  replay 101..120
  publish checkpoint 120
  crash after publish

Run 3:
  load checkpoint 120
  replay records after 120
  no duplicate application of 101..120
~~~

Run 2 được phép tính lại các operation vì candidate của Run 1 chưa được publish. Run 3 phải nhận biết checkpoint 120 đã bao phủ các operation đó. Cả ba lần phải tạo ra cùng trạng thái logic cuối cùng.

Không dùng một cờ in-memory như recoveryDone để chứng minh recovery đã hoàn tất. Cờ đó mất khi process restart. Bằng chứng phải nằm trong checkpoint manifest, watermark và commit record.

## 16. Tách replay dữ liệu khỏi side effect bên ngoài

Recovery local nên là phép tính xác định trên dữ liệu committed. Không gửi email, gọi API thanh toán, phát webhook hoặc gửi message trực tiếp trong vòng replay.

Nếu replay vừa cập nhật state vừa gọi hệ thống ngoài, crash có thể xảy ra sau side effect nhưng trước khi ghi marker. Lần recovery tiếp theo sẽ gọi lại side effect.

Dùng transactional outbox:

1. Ghi thay đổi nghiệp vụ và outbox event trong cùng transaction/generation.
2. Commit cả hai cùng một commit point.
3. Publisher đọc outbox event chưa gửi.
4. Gửi event với idempotency key ổn định.
5. Ghi delivery result sau khi provider xác nhận.
6. Retry event nếu kết quả chưa rõ.

Outbox bảo đảm event không bị mất giữa state và việc lên lịch gửi. Nó thường cung cấp at-least-once delivery; để tránh side effect lặp, receiver hoặc provider cũng cần hỗ trợ idempotency.

## 17. Không hứa exactly-once end-to-end nếu không có protocol

Giữa hai hệ thống độc lập, process có thể dừng sau khi hệ thống nhận đã thực hiện side effect nhưng trước khi sender nhận được acknowledgement. Sender không thể biết chắc side effect đã xảy ra hay chưa.

Các lựa chọn:

- Receiver hỗ trợ idempotency key và trả lại kết quả cũ cho retry.
- Dùng transaction phân tán nếu cả hai bên hỗ trợ cùng protocol.
- Dùng outbox/inbox và dedup ở receiver.
- Dùng reconciliation để phát hiện và sửa trạng thái lệch.
- Dùng compensation nếu side effect không thể đảo ngược.

Không gọi retry có giới hạn là exactly-once. Nếu provider không hỗ trợ idempotency và không có cách truy vấn kết quả, không thể bảo đảm tuyệt đối không gửi hai lần chỉ bằng một file local.

## 18. Inbox pattern ở phía consumer

Consumer có thể lưu operation ID đã nhận trong inbox cùng với thay đổi local:

~~~text
receive event
    |
    v
check inbox by eventId
    |
    +-- found same digest --> acknowledge duplicate
    |
    +-- found different digest --> conflict
    |
    v
apply local state change
    |
    v
commit state + inbox marker together
    |
    v
acknowledge message
~~~

Nếu process dừng sau commit nhưng trước acknowledgement, broker gửi lại. Inbox marker giúp consumer bỏ qua duplicate. Nếu marker và state được lưu riêng mà không có transaction, lỗi nhân đôi vẫn xuất hiện.

## 19. Thứ tự acknowledgement

Hai thứ tự sai thường gặp:

| Thứ tự | Crash window | Hậu quả |
|---|---|---|
| Acknowledge trước durable commit | Sau ack, trước commit | Message bị mất nhưng broker không gửi lại |
| Durable commit trước acknowledge | Sau commit, trước ack | Message được gửi lại; cần dedup |

Với consumer có inbox/idempotency, chọn durable commit trước rồi acknowledge. Duplicate delivery là tình huống bình thường mà protocol phải xử lý.

## 20. Kiểm thử invariant thay vì chỉ kiểm tra log

Recovery test nên kiểm tra trạng thái cuối, không chỉ việc process khởi động thành công:

- Mỗi operation ID hợp lệ chỉ ảnh hưởng state một lần.
- Cùng operation ID và digest chạy lại không đổi state.
- Cùng operation ID nhưng digest khác tạo conflict.
- Sequence không bị bỏ qua trong committed range.
- State và dedup watermark thuộc cùng checkpoint generation.
- CURRENT luôn trỏ generation đã xác minh.
- Transaction chưa commit không ảnh hưởng state.
- Transaction đã commit không bị bỏ qua sau restart.
- Side effect chưa xác nhận được retry với cùng idempotency key.
- Recovery lặp lại cho cùng state hash.

Có thể tính state digest từ serialization canonical để so sánh giữa các lần chạy. Serialization phải ổn định; không đưa timestamp hoặc thứ tự Map không xác định vào digest.

## 21. Crash-point matrix

Đặt fault injection tại từng ranh giới:

| Điểm dừng | Bằng chứng còn lại | Kết quả recovery mong đợi |
|---|---|---|
| Trước khi append operation | Không có record | Không áp dụng |
| Giữa operation frame | Tail chưa hoàn chỉnh | Bỏ tail theo framing protocol |
| Sau operation force, trước commit | Operation chưa commit | Không áp dụng |
| Giữa commit frame | Commit record không hợp lệ | Không áp dụng transaction |
| Sau commit force, trước acknowledgement | Transaction committed | Replay hoặc trả kết quả cũ; không áp dụng hai lần |
| Sau replay trong memory, trước checkpoint | Checkpoint cũ còn nguyên | Replay lại từ checkpoint cũ |
| Sau ghi candidate, trước CURRENT | Candidate chưa publish | Bỏ hoặc tiếp tục candidate theo transaction state; không dùng nó như current |
| Sau CURRENT publish, trước cleanup | Checkpoint mới đã commit | Dùng checkpoint mới; cleanup chạy lại idempotent |
| Sau external side effect, trước delivery marker | Kết quả gửi chưa rõ | Retry cùng idempotency key hoặc reconcile |
| Sau durable commit, trước broker ack | Inbox marker đã commit | Bỏ qua duplicate và ack lại |

Test phải xác định chính xác byte/record nào đã force tại mỗi điểm. Chỉ gọi Thread.stop hoặc ném exception trong cùng stack không mô phỏng đầy đủ process crash hay power loss.

## 22. Fault injection có kiểm soát

Có thể tạo hook trong test:

~~~java
enum CrashPoint {
    BEFORE_OPERATION_APPEND,
    AFTER_OPERATION_FORCE,
    AFTER_COMMIT_FORCE,
    AFTER_REPLAY,
    AFTER_CANDIDATE_FORCE,
    AFTER_CURRENT_PUBLISH,
    AFTER_EXTERNAL_SEND
}

@FunctionalInterface
interface FaultInjector {
    void hit(CrashPoint point) throws SimulatedCrash;
}

final class SimulatedCrash extends RuntimeException {
    SimulatedCrash(CrashPoint point) {
        super("Injected crash at " + point);
    }
}
~~~

Trong test unit, injector có thể ném exception tại boundary. Để kiểm tra file descriptor, OS cache, lock và shutdown hook, cần thêm test chạy writer/recovery trong process con rồi kết thúc process tại boundary đã chọn.

Không dùng fault injector trong production để thay thế protocol; hook phải bị giới hạn trong test harness hoặc interface không được bật ở release build.

## 23. Kiểm thử restart bằng process con

Một test integration có thể:

1. Tạo thư mục store tạm trên filesystem test.
2. Khởi chạy process writer với transaction ID cố định.
3. Gửi lệnh chạy tới crash point.
4. Chờ process xác nhận đã tới boundary.
5. Kết thúc process cưỡng bức.
6. Khởi chạy process recovery mới trên cùng store.
7. Chạy recovery một hoặc nhiều lần.
8. Đọc state, watermark, dedup index và journal.
9. So sánh với expected state.

Process con giúp kiểm tra dữ liệu đã ghi trên filesystem và việc JVM thực sự kết thúc. Tuy nhiên, kill process không tương đương mất điện: page cache của OS vẫn có thể flush dữ liệu. Muốn kiểm tra power-loss durability cần môi trường fault-injection ở tầng filesystem/block device hoặc thiết bị test có thể cắt nguồn theo cách kiểm soát.

## 24. Property-based testing cho replay lặp

Thay vì chỉ test một sequence cố định, sinh ngẫu nhiên:

- Operation ID duy nhất và duplicate.
- Payload giống hoặc khác dưới cùng ID.
- Sequence liên tục hoặc có gap.
- Transaction commit/abort.
- Checkpoint watermark ngẫu nhiên.
- Crash point tại các bước ghi/publish.
- Số lần restart từ 1 tới N.

Property chính:

~~~text
recover(checkpoint, committedLog)
==
recover(checkpoint, committedLog) repeated N times
~~~

So sánh state digest, applied operation set, watermark và manifest generation logic. Generation ID vật lý có thể khác nếu mỗi lần build tạo tên mới; so sánh nội dung logic và commit lineage thay vì chỉ so tên file.

## 25. Kiểm thử operation ID bị tái sử dụng

Các trường hợp:

| Lần đầu | Lần sau | Kết quả |
|---|---|---|
| op-A / digest-1 tại cùng sequence | op-A / digest-1 tại cùng sequence | Duplicate, no-op |
| op-A / digest-1 tại sequence 10 | op-A / digest-1 tại sequence 11 | Không đổi state; watermark tiến tới 11 |
| op-A / digest-1 | op-A / digest-2 | Conflict |
| op-A / stream-X | op-A / stream-Y | Theo namespace uniqueness đã định nghĩa |
| op-A / committed | op-A / uncommitted retry | Không tạo side effect mới |
| op-A / aborted | op-A retry | Theo policy: reuse transaction ID hoặc tạo attempt ID mới nhưng giữ logical idempotency key |

Không dùng timestamp làm operation ID. Hai request hợp lệ có thể cùng thời điểm; retry cũng có thể xảy ra ở thời điểm khác.

## 26. Kiểm thử dedup retention và compaction

Nếu dedup metadata có retention window:

- Retry trong window phải được nhận diện.
- Retry ngoài window phải bị từ chối hoặc đưa vào reconciliation theo contract.
- Compaction phải giữ watermark và dedup entry cần thiết.
- Backup/restore phải khôi phục cả state lẫn dedup metadata.
- Rollback về checkpoint cũ phải tính lại operation nào có thể được replay.

Test đặc biệt quan trọng: restore backup cũ rồi nhận lại message đã commit sau backup. Nếu backup không có dedup evidence và broker có thể gửi lại message đó, hệ thống có thể áp dụng lần hai. Cần replay log từ backup watermark hoặc giữ idempotency ledger độc lập có cùng durability.

## 27. Kiểm thử transaction nhiều operation

Một transaction có thể chứa nhiều operation:

~~~text
BEGIN tx-7
  op-1
  op-2
  op-3
COMMIT tx-7
~~~

Recovery phải áp dụng cả transaction theo semantics đã chọn:

- Atomic all-or-nothing: chỉ áp dụng nếu commit record xác nhận toàn bộ tập operation.
- Per-operation commit: mỗi operation có commit boundary riêng.
- Saga: mỗi bước có state và compensation riêng.

Không replay op-1 và op-2 nếu transaction chưa commit nhưng op-3 đã bị ghi dở. Với atomic transaction, commit record cần xác nhận transaction ID, số operation và digest của nội dung.

## 28. Kiểm thử concurrency khi nhiều recovery cùng chạy

Hai process không được cùng publish checkpoint từ cùng base generation mà không có coordination:

~~~text
Recovery A loads checkpoint 100
Recovery B loads checkpoint 100
Recovery A builds candidate 120
Recovery B builds candidate 115
Recovery B publishes after A
~~~

Nếu không có lock hoặc compare-and-swap trên base generation, recovery B có thể ghi đè checkpoint mới hơn bằng checkpoint cũ.

Dùng stable recovery lock hoặc commit protocol kiểm tra CURRENT vẫn bằng base generation mà candidate dựa vào. Nếu base đã đổi, bỏ candidate cũ hoặc rebase từ generation mới.

Test cần khởi chạy hai recovery process đồng thời và xác minh chỉ một candidate được publish từ một base version.

## 29. Kiểm thử side effect qua outbox

Đối với event được gửi ra ngoài:

- Crash trước khi outbox commit: không được gửi event.
- Crash sau outbox commit, trước send: recovery phải gửi.
- Crash sau send, trước delivery marker: retry cùng event ID.
- Receiver nhận cùng event hai lần: chỉ áp dụng một lần nếu hỗ trợ inbox/idempotency.
- Event ID giống nhưng payload khác: conflict.
- Outbox marker đã complete: không gửi lại trừ khi policy yêu cầu reconciliation.

Nếu provider không hỗ trợ idempotency, test phải thể hiện giới hạn này. Có thể query trạng thái từ provider trước retry hoặc đưa event vào manual reconciliation; không khẳng định không thể duplicate.

## 30. Không để thời gian làm recovery mất tính xác định

Recovery không nên phụ thuộc thời gian hiện tại để quyết định có áp dụng operation hay không, trừ khi thời gian là dữ liệu đã commit trong record. Dùng Clock có thể inject trong test cho logic timeout, nhưng quyết định replay transaction nên dựa trên journal state, sequence và commit marker.

Tránh:

- Bỏ operation vì timestamp quá cũ.
- Dùng thời gian file modification làm thứ tự commit.
- Sinh operation ID mới từ thời gian mỗi lần recovery.
- Tạo output khác nhau do serialization map không ổn định.

Nếu operation có business timestamp, lưu timestamp đó trong payload và giữ nguyên qua replay.

## 31. Kiểm tra checksum và torn tail trước dedup

Deduplication chỉ áp dụng sau khi record đã được parse và xác minh:

1. Đọc frame header.
2. Kiểm tra length và giới hạn allocation.
3. Đọc đủ payload và checksum.
4. Xác minh checksum.
5. Xác minh record type/version.
6. Xác minh commit state.
7. Tính payload digest và operation identity.
8. Mới đưa vào reducer/dedup.

Không bỏ qua checksum sai chỉ vì operation ID đã tồn tại. Một record hỏng có thể che giấu payload khác hoặc phá cấu trúc log.

Tail chưa hoàn chỉnh có thể được bỏ theo protocol nếu nó chưa commit. Corruption giữa một log đã commit cần dừng recovery và điều tra; không truncate mọi bytes sau lỗi để làm cho log có vẻ hợp lệ.

## 32. Đối chiếu state sau mỗi lần recovery

Tạo một state digest canonical gồm:

- Generation hoặc logical checkpoint ID.
- Last committed sequence theo từng stream.
- Business state.
- Dedup index hoặc dedup watermark.
- Outbox/inbox state.
- Schema version.

Sau mỗi recovery run, ghi digest và so sánh với kết quả chuẩn. Không đưa các giá trị thay đổi không liên quan như thời điểm chạy, PID hoặc tên file staging ngẫu nhiên vào digest logic.

Nếu state digest giống nhau nhưng dedup index khác nhau, recovery vẫn chưa idempotent: một retry tương lai có thể tạo thay đổi lặp.

## 33. Những sai lầm thường gặp

- **Tạo operation ID mới khi retry:** dedup không nhận ra cùng yêu cầu. Giữ ID ổn định từ lần đầu.
- **Chỉ lưu state mà không lưu watermark/dedup:** replay có thể áp dụng lại operation đã nằm trong state.
- **Ghi dedup trước state:** crash có thể làm mất thay đổi. Commit cả hai cùng generation.
- **Ghi state trước dedup:** crash có thể làm thay đổi bị nhân đôi. Dùng WAL hoặc atomic checkpoint.
- **Replay mọi record có trong file:** record có thể chưa commit. Xác minh commit marker.
- **Acknowledge trước durable commit:** crash có thể làm mất operation. Commit trước rồi ack.
- **Gửi side effect trong replay:** restart có thể gửi lại. Dùng outbox/inbox và idempotency key.
- **Xóa dedup history quá sớm:** retry cũ có thể được áp dụng lại. Định nghĩa retry window.
- **Chỉ test restart một lần:** lỗi có thể xuất hiện ở lần recovery thứ hai. Chạy lặp nhiều lần.
- **Chỉ test exception trong cùng process:** không mô phỏng được mọi hành vi khi process kết thúc. Dùng process con và filesystem fault test.
- **Cho nhiều recovery publish đồng thời:** candidate cũ có thể ghi đè candidate mới. Dùng lock hoặc base-generation check.
- **So sánh chỉ số dư cuối:** dedup/outbox có thể sai dù balance tình cờ đúng. Kiểm tra toàn bộ invariant.

## 34. Quy trình kiểm thử recovery idempotent

Một chiến dịch kiểm thử có thể thực hiện:

1. Tạo fixture checkpoint với state, watermark và dedup metadata hợp lệ.
2. Tạo committed log có operation ID, sequence, payload digest và commit record.
3. Tạo thêm duplicate, conflict, uncommitted tail và record sai thứ tự.
4. Chạy recovery bình thường để lấy expected state.
5. Inject crash tại từng boundary ghi, force, publish và acknowledgement.
6. Restart process trên cùng thư mục store.
7. Chạy recovery lặp từ một tới nhiều lần.
8. So sánh state digest, watermark, dedup index và outbox state.
9. Chạy hai recovery process đồng thời để kiểm tra fencing/locking.
10. Restore checkpoint từ backup và replay log sau watermark.
11. Kiểm tra operation ID cũ được dedup trong retry window.
12. Xác minh CURRENT chỉ trỏ generation đã hoàn chỉnh.
13. Xác minh transaction chưa commit không ảnh hưởng state.
14. Xác minh side effect được retry bằng cùng idempotency key.
15. Lưu crash point, seed dữ liệu, log và kết quả để tái hiện lỗi.

## Kết luận

Recovery chạy lặp an toàn khi cùng checkpoint và committed log luôn tạo ra cùng trạng thái logic, không nhân đôi thay đổi. Cần operation ID ổn định, payload digest để phát hiện reuse sai, commit marker để phân biệt record đã ghi với record đã commit, và checkpoint chứa state cùng watermark/dedup metadata trong một commit boundary. Replay phải xác định, kiểm tra sequence và checksum trước khi áp dụng. Side effect bên ngoài cần outbox/inbox và idempotency ở receiver; không thể hứa exactly-once end-to-end nếu hệ thống ngoài không hỗ trợ protocol. Kiểm thử phải inject crash tại từng boundary, restart process nhiều lần, so sánh state và dedup digest, đồng thời kiểm tra recovery đồng thời và restore từ backup.
