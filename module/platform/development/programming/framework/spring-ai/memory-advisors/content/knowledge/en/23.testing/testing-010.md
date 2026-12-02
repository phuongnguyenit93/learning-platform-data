# Kiểm thử cạnh tranh cập nhật, retry và xóa khi còn yêu cầu chạy

Một chatbot quản lý lịch sử hội thoại có thể chạy đúng trong mọi bài kiểm thử tuần tự nhưng vẫn sai khi **hai yêu cầu cùng cập nhật một conversation**, khi client gửi lại một request vì timeout, hoặc khi người dùng xóa lịch sử trong lúc mô hình vẫn đang tạo phản hồi. Các lỗi đó đặc biệt khó phát hiện: đôi khi chúng không gây exception mà chỉ làm mất Message, tạo hai câu trả lời giống nhau, đảo thứ tự các lượt, hoặc **làm dữ liệu đã xóa xuất hiện trở lại**.

Bài thuộc chương **Kiểm thử** của module **SPRING_AI_MEMORY_ADVISORS**. Chúng ta sẽ thiết kế chiến lược kiểm thử chủ động tạo ra các interleaving giữa **ChatClient, Memory Advisor, ChatMemory, ChatMemoryRepository**, kiến trúc Session Memory và Vector Store. Nội dung đi từ mô hình trạng thái, lịch thực thi có kiểm soát, kiểm thử JUnit/Mockito/Reactor StepVerifier, đến integration test JDBC đa instance và kiểm tra quyền riêng tư.

**Mục tiêu:** không chỉ chứng minh “chatbot vẫn trả lời” mà còn chứng minh các thuộc tính an toàn khi cập nhật, retry và xóa: **không trộn tenant, không ghi trùng lượt, không ghi lại dữ liệu thuộc thế hệ đã xóa, không âm thầm làm mất dữ kiện**, và biết chính xác thành phần nào có trách nhiệm bảo đảm từng thuộc tính.

> **Phạm vi API:** Ví dụ ChatMemory sử dụng giao diện phổ biến của Spring AI 1.x với các phương thức add/get/clear và MessageChatMemoryAdvisor. Tài liệu Spring AI hiện hành đánh dấu nhóm ChatMemory/ChatMemoryRepository/MessageChatMemoryAdvisor deprecated từ **2.1.0** và khuyến nghị **Session Memory**; VectorStoreChatMemoryAdvisor vẫn được hỗ trợ. Các bảo đảm cạnh tranh, transaction và retry **không được suy ra chỉ từ tên API**: phải kiểm thử đúng backend, phiên bản và thiết kế của ứng dụng.

## 1. Những bất biến cần viết thành test trước khi viết code

**Bất biến (invariant)** là điều hệ thống phải luôn đúng, kể cả khi nhiều request chạy cùng lúc hoặc một thành phần lỗi.

| Mã | Bất biến | Ví dụ vi phạm |
| --- | --- | --- |
| **I1 — Tenant isolation** | User chỉ đọc/ghi/xóa lịch sử mà mình được cấp quyền | Tenant A ghi vào conversation của tenant B |
| **I2 — Turn identity** | Một requestId/turnId đã commit không tạo lượt thứ hai khi retry | Client reconnect làm lặp UserMessage + AssistantMessage |
| **I3 — No lost committed turn** | Với chính sách giữ đầy đủ transcript, hai lượt đã commit không làm mất nhau | Last writer overwrite toàn bộ history của writer trước |
| **I4 — Ordering policy** | Thứ tự Message phù hợp chính sách sản phẩm | B trả lời sau A về mặt giao diện nhưng DB lưu trước A không có quy tắc |
| **I5 — Delete fencing** | Request thuộc thế hệ trước khi clear/delete không được ghi trở lại | A hoàn thành sau clear rồi lưu AssistantMessage |
| **I6 — Stream outcome** | Partial output khi error/cancel không bị lưu thành phản hồi đã hoàn tất | Một câu dở dang thành AssistantMessage bình thường |
| **I7 — Tool idempotency** | Tool có side effect không được thực thi lặp ngoài chủ đích | Retry yêu cầu tạo đơn hàng hai lần |
| **I8 — Durable readback** | Dữ liệu đã xác nhận commit được đọc lại đúng theo backend | JDBC mất lượt sau restart |
| **I9 — Evidence isolation** | Vector Store không trả tài liệu sai tenant/thread | Truy vấn similarity lấy ký ức từ tổ chức khác |

**Không phải mọi ứng dụng đều yêu cầu một thứ tự duy nhất.** Nếu sản phẩm cho phép hai câu hỏi cùng thread chạy song song, có thể chấp nhận kết quả được lưu theo thời điểm hoàn tất. Nhưng phải **ghi rõ chính sách** và test theo nó. Nếu sản phẩm yêu cầu mỗi lượt nhìn thấy toàn bộ lượt trước, phải tuần tự hóa hoặc có version/queue theo conversation.

**ChatMemory có thể chỉ giữ một cửa sổ.** Khi dùng MessageWindowChatMemory, I3 không có nghĩa “mọi Message từ ngày đầu vẫn nằm trong cửa sổ”. I3 cần được áp dụng cho **kho transcript đầy đủ** hoặc cho các lượt chưa đến ngưỡng eviction; với cửa sổ, test phải tách **eviction có chủ đích** khỏi **mất cập nhật ngoài ý muốn**.

## 2. Ba race condition tiêu biểu

### Race A: hai lượt cùng cập nhật một conversation

~~~text
T0  Memory: [U0, A0]
T1  Request R1 đọc [U0, A0]
T2  Request R2 cũng đọc [U0, A0]
T3  R1 tạo câu trả lời A1, chuẩn bị lưu [U0, A0, U1, A1]
T4  R2 tạo câu trả lời A2, chuẩn bị lưu [U0, A0, U2, A2]
T5  R1 ghi toàn bộ danh sách
T6  R2 ghi đè toàn bộ danh sách
Kết quả có thể: [U0, A0, U2, A2] — mất lượt R1
~~~

**Đây là lịch giả định của cách cập nhật read–modify–write không được bảo vệ**, không phải kết luận rằng mọi ChatMemoryRepository hiện hành chắc chắn ghi đè như vậy. Kết quả thực tế phụ thuộc cách implementation tổ chức add, saveAll, transaction, khóa và cách MessageWindowChatMemory tính cửa sổ.

### Race B: timeout rồi retry sau khi server đã commit

~~~text
T0  Client gửi requestId=R-42
T1  ChatModel trả lời hoàn chỉnh
T2  Backend lưu Message thành công
T3  Mạng đứt trước khi client nhận ACK
T4  Client retry R-42
T5  Backend gọi model và ghi thêm lượt R-42 lần nữa
~~~

Nếu không có **idempotency key** và trạng thái lượt bền vững, chỉ kiểm tra HTTP 200/500 không đủ xác định lời gọi đã ghi hay chưa.

### Race C: clear khi một stream còn chạy

~~~text
T0  Request A bắt đầu: đọc memoryKey=X, epoch=8
T1  Model A bắt đầu stream các delta
T2  Owner clear conversation X và tăng epoch thành 9
T3  Repository đã xóa history X
T4  Model A stream xong
T5  Memory Advisor/service A ghi lại UserMessage + AssistantMessage vào X
T6  Lượt sau nhìn thấy dữ liệu thuộc thế hệ 8
~~~

**I5 yêu cầu reject ở T5.** Chỉ kiểm tra quyền ở T0 chưa đủ nếu quyền, trạng thái hoặc epoch thay đổi trong lúc model chạy.

### Sơ đồ các luồng đồng thời

~~~mermaid
sequenceDiagram
    autonumber
    participant A as Request A
    participant B as Request B
    participant M as Memory
    participant L as ChatModel
    participant C as Clear/Delete

    par A đang chạy
        A->>M: get(id), epoch 8
        M-->>A: History
        A->>L: Prompt A
    and B đang chạy
        B->>M: get(id), epoch 8
        M-->>B: History
        B->>L: Prompt B
    end
    L-->>B: Câu trả lời B
    B->>M: commit với epoch 8
    C->>M: clear(id), epoch = 9
    L-->>A: Câu trả lời A
    A->>M: commit với epoch 8
    Note over M: Phải reject A nếu clear đã có hiệu lực
~~~

Cần nhớ: **getOrder của Advisor chỉ sắp xếp các Advisor trong một lời gọi**, không khóa các lời gọi ChatClient độc lập của cùng conversation.

## 3. Xác định ranh giới dữ liệu để test đúng

Trong một ứng dụng hoàn chỉnh có thể có nhiều bản sao:

~~~mermaid
flowchart TD
    CLIENT["Client / requestId / threadId"] --> AUTH["AuthN + ACL tenant/thread"]
    AUTH --> TURN["Turn coordinator / state / epoch"]
    TURN --> CC["ChatClient + Memory Advisor"]
    CC --> CM["ChatMemory"]
    CM --> REP[("ChatMemoryRepository")]
    CC --> MODEL["ChatModel"]
    CC --> VEC[("Vector Store")]
    TURN --> LOG[("Application turn log / transcript")]
    TURN --> AUDIT[("Audit và trạng thái request")]
~~~

Ba tầng test khác nhau:

1. **Unit test bất biến:** dùng một coordinator/store giả kiểm soát được, không gọi ChatModel thật.
2. **Component test Spring AI:** dùng ChatMemory, Memory Advisor và stub model; kiểm tra Message thực sự được nạp và lưu.
3. **Integration test backend:** dùng JDBC/SessionRepository/Vector Store thật, nhiều kết nối và instance; xác nhận race, durability, transaction, migration.

Không nên viết một test chỉ có **ConcurrentHashMap** rồi tuyên bố nó đã chứng minh PostgreSQL hoặc Redis không bị lost update. Ngược lại, test với LLM thật dễ không ổn định do nội dung sinh khác nhau, nên cũng không thích hợp làm tầng đầu tiên để phát hiện race.

## 4. Phân biệt một lượt, một yêu cầu HTTP và một lần gọi model

Một lượt logic cần định danh để có thể thử lại:

| Định danh | Ai cấp/quản lý? | Vòng đời |
| --- | --- | --- |
| **tenantId** | Xác thực và quyền ở server | Phạm vi tổ chức |
| **threadId** | Service nghiệp vụ sau ACL | Phạm vi hội thoại |
| **memoryKey/conversationId** | Server ánh xạ từ thread được phép | Khóa ChatMemory/Session Memory |
| **requestId/turnId** | Client hoặc server cấp, server xác minh | Một lượt logic qua retry |
| **attemptId** | Server cấp | Một lần xử lý thực tế, có thể nhiều attempt |
| **epoch/version** | Kho trạng thái có transaction | Thế hệ hội thoại và kiểm soát cập nhật |

**Một HTTP request không nhất thiết tương đương một lượt.** Cùng requestId có thể tới server hai lần do retry. Ngược lại, một lượt có thể gồm nhiều lời gọi ChatModel vì tool calling hoặc retrieval. Test phải phân biệt **call count** với **số lượt được commit**.

Ví dụ tập dữ liệu cố định:

~~~text
tenant = alpha
thread = 44b...
memoryKey = mem-opaque-X
requestId = turn-202
attemptId = attempt-202-1
epoch = 12
~~~

Không dùng requestId như một mật khẩu. Khi retry, server vẫn phải xác minh người gọi có quyền trên thread và requestId thuộc đúng tenant/thread, không được trả lại nội dung của user khác chỉ vì biết requestId.

## 5. Thiết kế trạng thái lượt phục vụ kiểm thử

Một mô hình dễ kiểm soát:

~~~mermaid
stateDiagram-v2
    [*] --> RECEIVED
    RECEIVED --> RUNNING: accept + reserve
    RUNNING --> COMPLETED: response + commit thành công
    RUNNING --> FAILED: lỗi model/tool
    RUNNING --> CANCELLED: user dừng
    RUNNING --> INVALIDATED: clear/revoke/epoch thay đổi
    FAILED --> RUNNING: retry hợp lệ, cùng turnId
    CANCELLED --> RUNNING: nếu chính sách cho retry
    COMPLETED --> COMPLETED: cùng turnId, replay kết quả
    INVALIDATED --> [*]: không commit sang epoch mới
~~~

Đây là **state machine ứng dụng**, không phải enum sẵn có của Spring AI. Nếu sản phẩm không lưu bản nháp, trạng thái RECEIVED/RUNNING vẫn có thể nằm trong **bảng turn metadata** riêng, không cần thêm partial AssistantMessage vào ChatMemory.

Với yêu cầu tính nhất quán cao, cần:

- **Unique** theo tenant + thread + requestId, để không tạo hai lượt khi client retry.
- **Trạng thái bền vững** xác định request đã hoàn tất hay chưa, ngay cả khi HTTP ACK bị mất.
- **Epoch** để từ chối request cũ sau clear hoặc thu hồi quyền.
- **Commit atomic** giữa kiểm tra trạng thái và cập nhật dữ liệu chịu ràng buộc, hoặc một giao thức chuyển giao/idempotent đủ chặt.
- **Không phát lại side effect** như tạo đơn hàng/email/thanh toán khi chỉ cần replay câu trả lời đã có.

**Không suy ra ChatMemory.add tự thực hiện tất cả các việc này.** ChatMemory tập trung vào lịch sử Message, còn requestId, ACL, epoch và transaction nghiệp vụ thường do ứng dụng quản lý.

## 6. Lịch test cần điều khiển được, không dùng Thread.sleep để “canh”

Một test không ổn định thường làm:

~~~java
// Không nên lấy sleep làm cơ chế tái hiện race.
Thread.sleep(50);
service.clear(threadId);
Thread.sleep(100);
assertTrue(...);
~~~

Khi máy CI chậm, lịch thực thi đổi và test có thể pass dù bug còn đó. Thay bằng:

- **CountDownLatch** để dừng thread tại điểm đã định.
- **CyclicBarrier** để hai tác vụ cùng bắt đầu bước tranh chấp.
- **CompletableFuture/ExecutorService** để lấy kết quả có timeout.
- **StepVerifier/VirtualTimeScheduler** cho luồng reactive và thời gian logic khi phù hợp.
- **Fake repository/hook có kiểm soát** để tạm dừng đúng trước commit.
- **Awaitility hoặc polling có deadline** chỉ khi cần chờ điều kiện bất đồng bộ thật, không dùng delay tùy ý.

Quy trình chuẩn:

~~~text
1. Arrange: thread ở version 8.
2. Pause A sau khi đọc version 8.
3. Thực hiện B hoặc clear.
4. Xác nhận B/clear đã commit.
5. Release A.
6. Assert: A bị reject hoặc retry theo chính sách.
7. Kiểm tra state và history bằng repository mới nếu cần.
~~~

Nên gắn **timeout** cho mọi await/future trong test để một deadlock thật kết thúc bằng lỗi có thể chẩn đoán, không treo CI vô hạn.

## 7. Một mô hình reference nhỏ cho kiểm thử nguyên tử

Để tách lỗi của chính sách nghiệp vụ khỏi Spring AI, ta bắt đầu với một kho **mô phỏng do ứng dụng tự viết**. Nó không thay thế ChatMemoryRepository production, nhưng có thể kiểm tra chính xác ba nguyên tắc:

- Hai request cùng requestId chỉ tạo một turn.
- Clear tăng epoch và làm mất hiệu lực những request đang chạy với epoch cũ.
- Một turn cùng ID nhưng nội dung khác không được âm thầm coi như replay hợp lệ.

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.AtomicReference;

public final class VersionedTurnStore {

    public record Turn(
            String requestId,
            String userText,
            String assistantText) {}

    public enum Result {
        INSERTED,
        ALREADY_COMMITTED,
        INVALIDATED,
        CONFLICT
    }

    private record State(long epoch, List<Turn> turns) {}

    private final ConcurrentHashMap<String, State> threads =
            new ConcurrentHashMap<>();

    public long currentEpoch(String threadKey) {
        return threads.computeIfAbsent(
                threadKey,
                k -> new State(0, List.of())
        ).epoch();
    }

    public List<Turn> readTurns(String threadKey) {
        return List.copyOf(threads.computeIfAbsent(
                threadKey,
                k -> new State(0, List.of())
        ).turns());
    }

    public void clear(String threadKey) {
        threads.compute(threadKey, (key, old) -> {
            long nextEpoch = old == null ? 1 : old.epoch() + 1;
            return new State(nextEpoch, List.of());
        });
    }

    public Result commit(
            String threadKey,
            long expectedEpoch,
            Turn turn) {

        AtomicReference<Result> outcome =
                new AtomicReference<>();

        threads.compute(threadKey, (key, old) -> {
            State before = old == null
                    ? new State(0, List.of())
                    : old;

            if (before.epoch() != expectedEpoch) {
                outcome.set(Result.INVALIDATED);
                return before;
            }

            for (Turn existing : before.turns()) {
                if (existing.requestId().equals(turn.requestId())) {
                    outcome.set(existing.equals(turn)
                            ? Result.ALREADY_COMMITTED
                            : Result.CONFLICT);
                    return before;
                }
            }

            List<Turn> next = new ArrayList<>(before.turns());
            next.add(turn);
            outcome.set(Result.INSERTED);
            return new State(
                    before.epoch(),
                    List.copyOf(next)
            );
        });

        return outcome.get();
    }
}
~~~

**Cách đọc đúng ví dụ:**

- **ConcurrentHashMap.compute** làm thay đổi trạng thái của một key theo một đoạn đồng bộ do implementation hỗ trợ. Kết quả đủ để thử nghiệm **trong một JVM**.
- **State** là immutable snapshot; **List.copyOf** tránh người gọi tự sửa history.
- **currentEpoch** là thời điểm lượt bắt đầu; **clear** tăng epoch và xóa danh sách.
- **commit** so sánh epoch và requestId trong cùng đoạn cập nhật trạng thái.
- **CONFLICT** phát hiện cùng requestId có hai nội dung khác nhau; sản phẩm không được im lặng lấy bản sau.
- Nếu muốn retry lấy lại phản hồi cũ, service đọc kết quả đã commit tương ứng; không bắt đầu gọi LLM lại một cách mù quáng.

**Giới hạn nghiêm trọng:** VersionedTurnStore là **fake in-memory, không bền vững, không hỗ trợ nhiều instance, không kiểm tra ACL và không ghi ChatMemory**. Không được dùng nó làm bằng chứng rằng việc gọi **chatMemory.add** sau một lần kiểm tra epoch độc lập có tính atomic. Khi triển khai thực tế, kiểm tra–ghi phải được gắn vào **cùng transaction hoặc một giao thức commit được bảo vệ**, không chỉ hai phương thức đặt cạnh nhau.

## 8. Unit test retry: cùng requestId không tạo hai lượt

Đây là test đầu tiên cần có. Nó không gọi mô hình thật:

~~~java
import java.util.List;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class VersionedTurnStoreTest {

    @Test
    void duplicateCommitIsReplayedNotAppended() {
        VersionedTurnStore store = new VersionedTurnStore();
        String thread = "tenant-a:thread-1";

        long epoch = store.currentEpoch(thread);
        var turn = new VersionedTurnStore.Turn(
                "req-100", "Xin chào", "Chào bạn");

        assertEquals(
                VersionedTurnStore.Result.INSERTED,
                store.commit(thread, epoch, turn)
        );

        assertEquals(
                VersionedTurnStore.Result.ALREADY_COMMITTED,
                store.commit(thread, epoch, turn)
        );

        assertEquals(1, store.readTurns(thread).size());
        assertEquals(turn, store.readTurns(thread).get(0));
    }

    @Test
    void sameRequestIdWithDifferentAnswerIsConflict() {
        VersionedTurnStore store = new VersionedTurnStore();
        String thread = "tenant-a:thread-2";
        long epoch = store.currentEpoch(thread);

        var first = new VersionedTurnStore.Turn(
                "req-200", "Câu hỏi", "Trả lời A");
        var different = new VersionedTurnStore.Turn(
                "req-200", "Câu hỏi", "Trả lời B");

        assertEquals(
                VersionedTurnStore.Result.INSERTED,
                store.commit(thread, epoch, first)
        );
        assertEquals(
                VersionedTurnStore.Result.CONFLICT,
                store.commit(thread, epoch, different)
        );

        assertEquals(List.of(first), store.readTurns(thread));
    }
}
~~~

Trong test thứ hai cần import **java.util.List**. Một triển khai production nên trả kết quả từ **bản ghi đã commit** và không ghi transcript hai lần khi cùng requestId được gửi lại.

### Vì sao requestId phải được ràng buộc với tenant/thread?

Nếu service chỉ tra bảng theo requestId = req-100 mà không kèm tenant/thread, một client biết ID của người khác có thể nhận lại nội dung câu trả lời của họ. Unique key nên gắn **phạm vi đã xác thực**, ví dụ (tenant_id, thread_id, request_id), hoặc một khóa có uniqueness toàn cục đi kèm kiểm tra quyền tài nguyên.

RequestId cũng không tự xác nhận quyền: trước cả thao tác replay, server phải kiểm tra actor được phép đọc thread tương ứng.

## 9. Test xóa trong lúc request còn chạy bằng CountDownLatch

Không cần gọi LLM để tạo tình huống “request cũ đến muộn”. Ta cho worker A **chụp epoch rồi chờ**, trong khi thread test thực hiện clear; sau đó mới thả A để commit.

~~~java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class ClearInFlightTest {

    @Test
    void lateAnswerCannotResurrectClearedHistory() throws Exception {
        VersionedTurnStore store = new VersionedTurnStore();
        String thread = "tenant-a:shared-thread";

        long initialEpoch = store.currentEpoch(thread);
        var initial = new VersionedTurnStore.Turn(
                "req-0", "Dữ kiện cũ", "Đã ghi nhớ");

        assertEquals(
                VersionedTurnStore.Result.INSERTED,
                store.commit(thread, initialEpoch, initial)
        );

        CountDownLatch snapshotTaken = new CountDownLatch(1);
        CountDownLatch mayCommit = new CountDownLatch(1);

        ExecutorService pool = Executors.newSingleThreadExecutor();

        try {
            Future<VersionedTurnStore.Result> late =
                    pool.submit(() -> {
                        long captured = store.currentEpoch(thread);
                        snapshotTaken.countDown();

                        if (!mayCommit.await(5, TimeUnit.SECONDS)) {
                            throw new IllegalStateException(
                                    "Không nhận tín hiệu release");
                        }

                        return store.commit(
                                thread,
                                captured,
                                new VersionedTurnStore.Turn(
                                        "req-late",
                                        "Trả lời yêu cầu cũ",
                                        "Phản hồi đã hết hiệu lực")
                        );
                    });

            assertTrue(snapshotTaken.await(5, TimeUnit.SECONDS));

            store.clear(thread);
            assertTrue(store.readTurns(thread).isEmpty());

            mayCommit.countDown();

            assertEquals(
                    VersionedTurnStore.Result.INVALIDATED,
                    late.get(5, TimeUnit.SECONDS)
            );
            assertTrue(store.readTurns(thread).isEmpty());
        }
        finally {
            mayCommit.countDown();
            pool.shutdownNow();
        }
    }
}
~~~

- **snapshotTaken** buộc test chỉ clear sau khi worker đã đọc epoch.
- **mayCommit** bảo đảm A commit sau khi clear hoàn tất.
- Timeout ngăn CI treo vô hạn khi deadlock thực sự xảy ra.
- Assert cả **kết quả commit** và **danh sách turn đọc lại**.

Nếu bỏ so sánh epoch khỏi commit, test sẽ phát hiện việc “hồi sinh” dữ liệu. Đây là regression test trực tiếp cho bất biến **I5**.

**Giới hạn:** test này chỉ chạy trên kho giả trong một JVM. Với hệ thống thật, phải đặt hook tại đường commit của repository/Session Memory hoặc service tự lưu; không được coi test này là bằng chứng ChatMemory mặc định đã có fencing.

## 10. Test hai lượt cập nhật đồng thời bằng CyclicBarrier

Ta cho hai request cùng đọc **một epoch** và đến điểm commit gần như cùng lúc. Kỳ vọng: **hai lượt khác requestId cùng được giữ**, không mất do ghi đè.

~~~java
import java.util.Set;
import java.util.concurrent.Callable;
import java.util.concurrent.CyclicBarrier;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class ConcurrentTurnCommitTest {

    @Test
    void concurrentDifferentTurnsDoNotOverwriteEachOther()
            throws Exception {

        VersionedTurnStore store = new VersionedTurnStore();
        String key = "tenant-a:thread-44";

        long epoch = store.currentEpoch(key);
        CyclicBarrier ready = new CyclicBarrier(2);
        ExecutorService pool = Executors.newFixedThreadPool(2);

        Callable<VersionedTurnStore.Result> first = () -> {
            ready.await(5, TimeUnit.SECONDS);
            return store.commit(
                    key, epoch,
                    new VersionedTurnStore.Turn(
                            "req-A", "Hỏi A", "Đáp A")
            );
        };

        Callable<VersionedTurnStore.Result> second = () -> {
            ready.await(5, TimeUnit.SECONDS);
            return store.commit(
                    key, epoch,
                    new VersionedTurnStore.Turn(
                            "req-B", "Hỏi B", "Đáp B")
            );
        };

        try {
            Future<VersionedTurnStore.Result> a = pool.submit(first);
            Future<VersionedTurnStore.Result> b = pool.submit(second);

            assertEquals(
                    VersionedTurnStore.Result.INSERTED,
                    a.get(5, TimeUnit.SECONDS)
            );
            assertEquals(
                    VersionedTurnStore.Result.INSERTED,
                    b.get(5, TimeUnit.SECONDS)
            );

            var ids = store.readTurns(key).stream()
                    .map(VersionedTurnStore.Turn::requestId)
                    .collect(java.util.stream.Collectors.toSet());

            assertEquals(Set.of("req-A", "req-B"), ids);
            assertEquals(2, store.readTurns(key).size());
        }
        finally {
            pool.shutdownNow();
        }
    }
}
~~~

**Test không assert A đứng trước B.** Barrier chỉ cho hai tác vụ tới điểm tranh chấp cùng một thời điểm logic. Thứ tự scheduler là nondeterministic và không cần thiết cho bất biến **không mất lượt**.

Nếu sản phẩm yêu cầu **thứ tự tuyến tính theo lúc nhận request**, phải cấp sequence number bằng transaction hoặc queue theo thread, rồi assert thứ tự theo sequence.

### Test cùng requestId đến đồng thời

Tạo hai worker cùng commit **một Turn giống hệt**, dùng CyclicBarrier như trên. Kết quả hợp lệ: **một INSERTED và một ALREADY_COMMITTED**, cuối cùng chỉ có **một** turn.

~~~java
// Pseudocode assertion sau hai Future:
assertEquals(1, numberOfInserted);
assertEquals(1, numberOfAlreadyCommitted);
assertEquals(1, store.readTurns(thread).size());
~~~

Không assert worker A luôn insert trước; điều quan trọng là trạng thái cuối. Với database thật, unique key **(tenant_id, thread_id, request_id)** nên được enforce ở mức DB. Chỉ SELECT “chưa có lượt” trước INSERT mà không có unique/transaction vẫn có thể dẫn tới hai bản ghi.

## 11. Lost update: thử cả chiến lược ghi đè và nối thêm

Không phải mọi repository có cùng hợp đồng cập nhật. Một ứng dụng tự viết repository theo kiểu:

~~~text
read(conversationId) -> Message hiện có
append(newMessage) -> ghép vào List cũ
saveAll(conversationId, newFullList) -> ghi đè danh sách
~~~

có thể bị lost update khi hai request cùng đọc snapshot rồi lưu toàn bộ:

~~~text
R1 read(version=7) ------- pause -------- saveFull(history + A)
R2 read(version=7) ---- saveFull(history + B)
                                   |
R1 resume -------------------------+
~~~

Kết quả kiểu ghi đè không an toàn có thể mất A hoặc B. Đây là **mô hình lỗi phải kiểm tra**, không khẳng định mọi JdbcChatMemoryRepository chắc chắn mắc lỗi này.

| Chiến lược | Bất biến | Kiểm thử |
| --- | --- | --- |
| **Serialize by conversation** | Mỗi lượt chạy sau lượt trước | Queue/lock đa instance, timeout, fairness |
| **Optimistic concurrency** | Writer dùng version cũ bị reject/retry | UPDATE theo expectedVersion |
| **Atomic append log** | Hai event khác ID không ghi đè | Unique ID, sequence, transaction |
| **Last-write-wins** | Chấp nhận dữ liệu mới ghi đè | Phải là lựa chọn nghiệp vụ có chủ đích |
| **Windowed replacement** | Chỉ giữ lượt gần nhất | Phân biệt eviction hợp lệ với mất cập nhật |
| **Session event log** | Log các event và sinh active view | Append/read/replay/compaction và transaction |

Không nên gọi ChatMemory.get rồi ChatMemory.add ở hai dòng riêng và suy luận chúng luôn atomic. Nếu yêu cầu mạnh hơn, ràng buộc phải nằm tại **repository/log hoặc coordinator**, và cần integration test trên backend thật.

### Expected state trong test lost update

Giả sử cửa sổ đủ lớn, không eviction:

~~~text
Có thể chấp nhận:
  U0, A0, U1, A1, U2, A2
hoặc
  U0, A0, U2, A2, U1, A1

Không được chấp nhận:
  U0, A0, U1, A1   (mất R2)
  U0, A0, U2, A2   (mất R1)
~~~

Với MessageWindowChatMemory, cần chọn kích thước cửa sổ **đủ lớn cho test tranh chấp**. Viết test eviction riêng để tránh xem việc loại lượt theo chính sách là bug mất dữ liệu.

## 12. Kiểm thử ChatMemory API trước khi chạy ChatClient

Trước khi kiểm thử Advisor, làm một contract test đơn giản cho add/get/clear:

~~~java
import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.memory.repository.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.messages.AssistantMessage;
import org.springframework.ai.chat.messages.UserMessage;

import static org.junit.jupiter.api.Assertions.*;

class ChatMemoryContractTest {

    @Test
    void addGetClearAreScopedByConversationId() {
        ChatMemory memory = MessageWindowChatMemory.builder()
                .chatMemoryRepository(
                        new InMemoryChatMemoryRepository())
                .maxMessages(50)
                .build();

        memory.add(
                "tenant-a:thread-1",
                List.of(
                        new UserMessage("Tôi chọn Java."),
                        new AssistantMessage("Đã rõ.")
                )
        );

        memory.add(
                "tenant-b:thread-1",
                List.of(
                        new UserMessage("Tôi chọn Kotlin."),
                        new AssistantMessage("Đã rõ.")
                )
        );

        assertEquals(2, memory.get("tenant-a:thread-1").size());
        assertEquals(2, memory.get("tenant-b:thread-1").size());

        memory.clear("tenant-a:thread-1");

        assertTrue(memory.get("tenant-a:thread-1").isEmpty());
        assertEquals(2, memory.get("tenant-b:thread-1").size());
    }
}
~~~

Test chứng minh API **tách dữ liệu theo key** với repository in-memory trong luồng tuần tự. Nó không chứng minh user thuộc tenant A không thể tự yêu cầu memoryKey của B. ACL phải được kiểm tra trước khi tạo/truyền conversation ID.

### Kiểm thử eviction riêng

1. Tạo conversation gồm nhiều **turn hoàn chỉnh**.
2. Cấu hình maxMessages nhỏ nhưng đủ cho một turn đại diện.
3. Thêm lượt mới khiến tổng số Message vượt ngưỡng.
4. Xác minh các Message cũ được loại theo **ranh giới turn** và SystemMessage được giữ theo chính sách bản đang chạy.
5. Kiểm tra không còn ToolResponseMessage mồ côi hoặc một AssistantMessage bị cắt khỏi UserMessage cùng lượt.

Số Message còn lại có thể **nhỏ hơn maxMessages**, vì ranh giới turn có thể không trùng vị trí cắt lý thuyết. Không khẳng định maxMessages là giới hạn token hay retention tổng thể.

## 13. Retry do mất HTTP ACK: phân biệt đã commit và chưa commit

Một lượt có các điểm thất bại khác nhau:

| Thời điểm lỗi | Điều có thể đã xảy ra | Chiến lược retry |
| --- | --- | --- |
| **Trước model call** | Chưa dùng token, chưa ghi Assistant | Có thể chạy lại sau khi tra trạng thái |
| **Đang sinh câu trả lời** | Đã dùng token, có thể chạy tool | Kiểm tra trạng thái, cancel và idempotency của tool |
| **Sau model, trước commit** | Câu trả lời đã sinh nhưng chưa được lưu | Có thể retry commit một kết quả đã lưu tạm |
| **Sau commit, trước ACK** | Server đã ghi nhưng client chưa biết | **Replay dữ liệu đã commit**, không sinh lượt khác |
| **Sau clear/revoke** | Epoch hoặc quyền đã đổi | Không replay/ghi trái quyền mới |

Một HTTP 504 không chứng minh server chưa làm gì. Nó có thể xảy ra **sau khi ChatMemory hoặc tool đã commit**.

### Pseudocode đường xử lý idempotent

~~~text
handle(actor, threadId, requestId, question):
    thread = authorize(actor, threadId)
    existing = turnLedger.find(thread, requestId)

    if existing is COMPLETED:
        return replay(existing.finalAnswer)

    if existing is RUNNING:
        return attachToRunningOrReportProcessing()

    if existing is FAILED and retryAllowed:
        reserveSameTurnIdAtomically()

    response = generateWithChatClient()
    commitTurnIfCurrentEpochAndAuthorized(
        thread, requestId, response)
    return acknowledgePersistedResult()
~~~

Đây là **pseudocode của ứng dụng**, không phải API có sẵn trong ChatMemory. Một bước reserve FAILED → RUNNING cũng phải atomic, nếu không hai worker cùng thấy FAILED rồi cùng gọi model.

### Test mất ACK

1. Tạo ChatModel stub trả **“Đã cập nhật”** và tăng counter mỗi lần gọi.
2. Xử lý requestId R-42 và commit thành công.
3. Mô phỏng **đứt kết nối trước khi client nhận ACK**.
4. Client retry cùng actor/thread/requestId.
5. Service đọc bản lượt đã commit và replay nội dung.
6. Assert số lần gọi model **vẫn là 1**, số lượt **vẫn là 1**.
7. Thử đổi question nhưng giữ requestId → reject CONFLICT.
8. Thử requestId cũ với user/tenant khác → không replay dữ liệu trái quyền.

Với một lượt RUNNING lâu do process crash, cần lease/timeout cùng fencing để không khóa requestId mãi mãi.

## 14. Idempotent turn commit không đồng nghĩa tool side effect idempotent

Giả sử:

~~~text
Attempt 1:
  ChatModel -> createOrder()
  OrderService tạo order #123
  Kết nối hỏng trước khi lưu AssistantMessage

Attempt 2:
  ChatModel -> createOrder()
  OrderService tạo order #124
  ChatMemory chỉ lưu một AssistantMessage cuối
~~~

Dù memory chỉ ghi **một lượt**, hệ thống đã tạo **hai đơn hàng**. Phải phân biệt:

- **Turn idempotency:** chỉ một bản ghi lượt hội thoại.
- **Tool action idempotency:** hành động không bị thực thi lại ngoài ý muốn.
- **Vector ingestion idempotency:** không tạo hai Document embeddings giống nhau.
- **Response replay idempotency:** retry nhận lại đúng kết quả đã hoàn tất.

Tool có side effect cần **idempotency key riêng**, được backend xác minh và ràng buộc bằng transaction/unique constraint. Key có thể dẫn từ turnId + logicalActionId nhưng phải ổn định qua retry, không phụ thuộc ID ngẫu nhiên mà mô hình tạo lại.

Không xem câu “Đã tạo đơn hàng” của ChatModel là bằng chứng hành động thành công. **Hệ thống nguồn** mới xác nhận có hay không một đơn hàng thực tế.

### Test retry tool có side effect

Dùng fake OrderService với Map requestKey → Order:

~~~text
createOrder(key="tenant-a:thread-1:req-200:create-order")
  lần đầu: trả Order #123, lưu unique key
  lần sau cùng key: trả lại Order #123
  payload khác cùng key: CONFLICT
~~~

Khi test gọi tool qua hai attempt, assert **số order được tạo là 1** dù số lời gọi tool có thể lớn hơn 1. Đảm bảo dữ liệu của tenant khác không được tìm thấy chỉ vì biết một key tương tự.

## 15. Retry có thể làm thay đổi thứ tự và nội dung

Ví dụ hai request cùng thread:

~~~text
A bắt đầu, đọc history version 10.
B bắt đầu, đọc history version 10.
B commit version 11.
A phát hiện stale, chạy lại với history version 11.
~~~

Khi A retry bằng Prompt mới có lượt B, câu trả lời A **có thể thay đổi**. Đó không nhất thiết là lỗi, nhưng phải quyết định một chính sách:

| Chính sách | Hành vi | Test bắt buộc |
| --- | --- | --- |
| **Reject stale** | Báo conflict cho client | Không ghi trên history cũ |
| **Regenerate** | Chạy model lại sau re-read | Bản lưu cuối dùng đúng version mới |
| **Serialize** | Xếp hàng A và B theo thread | Lượt sau thấy lượt trước |
| **Completion order** | Ghi theo thời điểm xong | Không mất lượt, không hứa thứ tự input |
| **Event merge** | Append event có ID độc lập | Không có event mồ côi và đúng active view |

Nếu ứng dụng cho phép chạy song song, test không nên đòi thứ tự nhận request trong dữ liệu cuối nếu không có quy tắc đó. Ngược lại, khi UI cam kết hội thoại tuần tự, test phải chủ động bác bỏ mọi interleaving sai thứ tự.

**Retry phải có giới hạn**, tránh vòng lặp tranh chấp gây tăng chi phí ChatModel. Backoff/jitter là cách giảm tải, không thay thế bất biến an toàn.

## 16. Streaming: phân biệt onComplete, onError và cancel

Với ChatClient:

~~~java
import reactor.core.publisher.Flux;

Flux<String> deltas = chatClient.prompt()
        .user("Hãy giải thích ChatMemory.")
        .advisors(spec -> spec.param(
                ChatMemory.CONVERSATION_ID,
                authorizedConversationId))
        .stream()
        .content();
~~~

Mỗi chunk **không phải** một AssistantMessage. Khi service tự quản lý việc lưu, cần **tổng hợp nội dung đúng thứ tự và chỉ commit sau khi luồng hoàn tất thành công**. Nếu đã dùng Memory Advisor, không ghi thêm cùng lượt trong service; phải test hành vi của Advisor khi stream complete/error/cancel theo đúng phiên bản.

### Helper để kiểm thử thứ tự tín hiệu

~~~java
import java.util.function.Consumer;

import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

public final class StreamCommitSupport {

    private StreamCommitSupport() {}

    public static Flux<String> streamAndCommit(
            Flux<String> source,
            Consumer<String> persist) {

        return Flux.defer(() -> {
            StringBuilder buffer = new StringBuilder();

            return source
                    .doOnNext(buffer::append)
                    .concatWith(
                            Mono.fromRunnable(
                                    () -> persist.accept(
                                            buffer.toString()))
                                .thenMany(Flux.<String>empty())
                    );
        });
    }
}
~~~

Helper **không có Memory Advisor**; nó chỉ minh họa cách một service có thể phát ngay delta rồi subscribe bước persist sau khi upstream complete. Nó chưa có giới hạn buffer, ACL, quota, tool messages, transaction, idempotency hoặc scheduling cho JDBC đồng bộ.

**concatWith không bảo đảm exactly-once qua reconnect**, vì subscriber mới có thể khởi chạy lại source. Không dùng StringBuilder chung cho các request hoặc xử lý append song song không bảo toàn thứ tự.

### Test thành công

~~~java
import java.util.concurrent.atomic.AtomicReference;
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

import static org.junit.jupiter.api.Assertions.*;

class StreamCommitSuccessTest {

    @Test
    void joinsChunksBeforeCommit() {
        AtomicReference<String> stored = new AtomicReference<>();

        Flux<String> out = StreamCommitSupport.streamAndCommit(
                Flux.just("Xin ", "chào ", "bạn."),
                stored::set);

        StepVerifier.create(out)
                .expectNext("Xin ", "chào ", "bạn.")
                .verifyComplete();

        assertEquals("Xin chào bạn.", stored.get());
    }
}
~~~

### Test lỗi sau khi phát một phần

~~~java
import java.util.concurrent.atomic.AtomicReference;
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

import static org.junit.jupiter.api.Assertions.*;

class StreamCommitErrorTest {

    @Test
    void errorDoesNotCommitPartialAnswer() {
        AtomicReference<String> stored = new AtomicReference<>();

        Flux<String> source = Flux.concat(
                Flux.just("Một phần."),
                Flux.error(new IllegalStateException("model-error"))
        );

        Flux<String> out = StreamCommitSupport.streamAndCommit(
                source, stored::set);

        StepVerifier.create(out)
                .expectNext("Một phần.")
                .expectError(IllegalStateException.class)
                .verify();

        assertNull(stored.get());
    }
}
~~~

### Test hủy giữa chừng

~~~java
import java.util.concurrent.atomic.AtomicReference;
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

import static org.junit.jupiter.api.Assertions.*;

class StreamCommitCancelTest {

    @Test
    void cancelDoesNotCommitPartialAnswer() {
        AtomicReference<String> stored = new AtomicReference<>();

        Flux<String> out = StreamCommitSupport.streamAndCommit(
                Flux.just("Đoạn 1", "Đoạn 2"),
                stored::set);

        StepVerifier.create(out.take(1))
                .expectNext("Đoạn 1")
                .verifyComplete();

        assertNull(stored.get());
    }
}
~~~

**Điểm dễ nhầm:** take(1) có thể làm **luồng giới hạn ở subscriber** complete sau một delta nhưng **hủy upstream**; bước commit sau completion của source gốc chưa được chạy.

Những test này **không chứng minh cơ chế commit thực tế của MessageChatMemoryAdvisor**; cần component/integration test riêng với ChatClient và ChatMemoryRepository đang triển khai.

## 17. Cold Flux và reconnect có thể gọi model hai lần

Anti-pattern:

~~~java
Flux<String> source = chatClient.prompt()
        .user(question)
        .stream()
        .content();

source.subscribe(delta -> audit(delta)); // Subscriber thứ nhất.
return source;                             // HTTP subscriber thứ hai.
~~~

Một Flux lạnh có thể kích hoạt **hai lần gọi mô hình** khi được subscribe hai lần. Dùng stub để thấy điều đó:

~~~java
import java.util.concurrent.atomic.AtomicInteger;
import reactor.core.publisher.Flux;

AtomicInteger subscriptions = new AtomicInteger();

Flux<String> source = Flux.defer(() -> {
    subscriptions.incrementAndGet();
    return Flux.just("A", "B");
});
~~~

Nếu có hai subscriber, **subscriptions == 2** trong ví dụ. Đừng hiểu “xây một đối tượng Flux” là “chỉ một lần gọi mô hình”.

### Checklist cho test reconnect

1. Client dùng cùng **requestId** hay tạo requestId mới?
2. Server replay/attach vào lượt cũ hay tạo lời gọi model khác?
3. Nếu lượt trước đã commit, retry có trả đúng AssistantMessage đã lưu không?
4. Nếu stream cancel, bản nháp có bị lưu như phản hồi hoàn chỉnh không?
5. Nếu tool có side effect đã chạy, reconnect có thực thi lại?
6. Nếu clear xảy ra giữa hai lần subscribe, requestId cũ có bị invalidated?
7. Nếu token user hết hạn/quyền bị thu hồi, reconnect có xác thực lại?

Một hệ thống có thể dùng **turn ledger, sequence number sự kiện SSE, idempotency key và replay có phân quyền**. Chỉ thêm retry() cho Flux không giải quyết đủ những vấn đề này.

## 18. Lỗi commit sau khi client đã nhận đủ chữ

Pipeline có thể phát hết các chunk nhưng commit JDBC vẫn thất bại:

~~~text
Model gửi: "A", "B", "C"
UI đã hiển thị: "ABC"
Persist đến JDBC: lỗi
Flux cuối: onError
~~~

UI **không được hiện saved=true** chỉ vì đã thấy “ABC”. Test mô phỏng persist ném exception và kiểm tra:

- Tất cả chunk được phát đúng thứ tự.
- Luồng kết thúc bằng **onError**, không phải onComplete.
- Không có thông báo “đã lưu” được phát.
- Trạng thái lượt phản ánh lỗi commit, có thể là FAILED hoặc COMPLETED_NOT_SAVED.
- Retry dùng requestId và ledger, tránh sinh một câu trả lời thứ hai tùy tiện.

Nếu database thực sự ghi thành công nhưng kết nối bị đứt trước khi driver nhận xác nhận, trạng thái trở thành **unknown outcome**. Không mặc định đó là rollback: phải tra dữ liệu bền vững và requestId trước khi thử commit lại.

### Test commit phát lỗi

~~~java
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

class StreamPersistFailureTest {

    @Test
    void emitsErrorWhenPersistFailsAfterText() {
        Flux<String> out = StreamCommitSupport.streamAndCommit(
                Flux.just("A", "B", "C"),
                text -> {
                    throw new IllegalStateException("jdbc unavailable");
                });

        StepVerifier.create(out)
                .expectNext("A", "B", "C")
                .expectError(IllegalStateException.class)
                .verify();
    }
}
~~~

Test chứng minh hook persist ném lỗi vào đường tín hiệu. Nó chưa chứng minh một HTTP/SSE endpoint thực sự đã **chuyển tín hiệu lỗi** tới client, vì gateway/transport có thể đóng kết nối mà không phát được event cuối. Endpoint cần integration test riêng.

## 19. ChatMemory và Session Memory yêu cầu những bộ test khác nhau

**ChatMemory API** quản lý danh sách Message theo conversation ID:

~~~java
chatMemory.add(conversationId, messages);
chatMemory.get(conversationId);
chatMemory.clear(conversationId);
~~~

**Session Memory** trong Spring AI 2.1 quản lý **event log append-only** và xây active view cho Prompt. Compaction có thể thay view mà không xóa event log:

| Bất biến | ChatMemory | Session Memory |
| --- | --- | --- |
| Đọc lịch sử | Message trong cửa sổ | Event log và view hiện tại |
| Không mất lượt | Phụ thuộc repository/window | Không mất event commit ngoài chính sách |
| Retry | requestId do ứng dụng bổ sung | Event/turn identity cần kiểm tra theo thiết kế |
| Clear | clear(conversationId) | API xóa/trạng thái session tương ứng |
| Tool call | Một số repository không lưu đủ Message tool | Session có event cấu trúc, cần test liên kết tool |
| Compaction | Eviction MessageWindow | Active view thay đổi, event log có thể vẫn còn |
| Restart | In-memory hay JDBC repository | In-memory hay JDBC SessionRepository |

Khi nâng cấp từ ChatMemory sang Session Memory, **phải chạy lại tất cả test race/retry/clear**. Không thay một tên bean rồi mặc định semantics concurrency, transaction và retention vẫn như trước.

### Tool call có cấu trúc

Nếu lượt có ToolResponseMessage, test cần giữ liên kết **AssistantMessage chứa toolCallId ↔ ToolResponseMessage có ID tương ứng**. Không nên cắt những Message này thành một nửa của cặp chỉ để giảm cửa sổ.

JdbcChatMemoryRepository thuộc ChatMemory API có giới hạn lưu Message tool ở các bản hiện hành. Nếu cần replay toàn bộ tool transcript, dùng SessionRepository hoặc backend hỗ trợ thích hợp và xác minh bằng **readback sau restart**, không chỉ kiểm tra đối tượng trước lúc save.

## 20. Tại sao fake in-memory chưa đủ: ranh giới transaction trong JDBC

Một kho giả dùng ConcurrentHashMap.compute có thể bảo đảm thao tác atomic **bên trong một JVM**. Nhưng production thường có:

~~~text
Instance 1: Request A, ChatClient/Advisor A
Instance 2: Request B, ChatClient/Advisor B

Cùng kết nối tới PostgreSQL hoặc SessionRepository
Cùng dùng conversation/thread
~~~

Để chống race, **bảo đảm phải đặt ở nguồn dữ liệu chia sẻ**:

- **Unique constraint** cho requestId trong phạm vi tenant/thread.
- **Version hoặc epoch** được kiểm tra và cập nhật atomically.
- **Transaction** để kiểm tra quyền/trạng thái và commit lượt trong cùng boundary nếu dữ liệu nằm trong một DB.
- **Sequence/event ID** nếu hệ thống cần thứ tự đọc lại đáng tin cậy.
- **Không tạo side effect ngoài DB** rồi cho rằng rollback DB sẽ tự hoàn tác chúng.
- **Không giả định ChatMemory.add** thuộc cùng transaction chỉ vì gọi trong phương thức có annotation giao dịch.

### Schema nghiệp vụ tối thiểu để test JDBC

Ví dụ PostgreSQL sau là **schema do ứng dụng sở hữu**, độc lập với bảng lưu của JdbcChatMemoryRepository:

~~~sql
CREATE TABLE conversation_guard (
    tenant_id   UUID NOT NULL,
    thread_id   UUID NOT NULL,
    epoch       BIGINT NOT NULL DEFAULT 0,
    state       VARCHAR(20) NOT NULL DEFAULT 'ACTIVE',
    version     BIGINT NOT NULL DEFAULT 0,
    PRIMARY KEY (tenant_id, thread_id)
);

CREATE TABLE conversation_turn (
    tenant_id       UUID NOT NULL,
    thread_id       UUID NOT NULL,
    request_id      VARCHAR(120) NOT NULL,
    committed_epoch BIGINT NOT NULL,
    user_text       TEXT NOT NULL,
    assistant_text  TEXT NOT NULL,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (tenant_id, thread_id, request_id),
    FOREIGN KEY (tenant_id, thread_id)
        REFERENCES conversation_guard (tenant_id, thread_id)
);
~~~

Mục đích của schema:

1. conversation_guard lưu **epoch/trạng thái** cho từng tenant/thread.
2. conversation_turn lưu **lượt đã commit** theo requestId.
3. Primary key ngăn cùng requestId được commit hai lần trong cùng thread.
4. Mỗi requestId phải được ràng buộc với dữ liệu input; nếu dùng lại ID cho câu hỏi khác thì **CONFLICT**, không trả lời cũ như thể cùng request hợp lệ.
5. Một lượt được ghi sau khi kiểm tra rằng conversation chưa bị clear/revoke.

**Không coi đây là schema mặc định của Spring AI.** Tầng ChatMemory/SessionRepository của framework có thể dùng bảng khác và không tự áp dụng transaction của bảng này.

### Quy trình commit có transaction và khóa row

Trong một transaction trên **cùng database**, service có thể thực hiện:

~~~sql
BEGIN;

SELECT epoch, state
FROM conversation_guard
WHERE tenant_id = :verifiedTenantId
  AND thread_id = :authorizedThreadId
FOR UPDATE;

-- Code server so sánh state = ACTIVE
-- và epoch = :expectedEpoch. Nếu sai: ROLLBACK và reject.

INSERT INTO conversation_turn (
    tenant_id, thread_id, request_id,
    committed_epoch, user_text, assistant_text
)
VALUES (
    :verifiedTenantId, :authorizedThreadId, :requestId,
    :expectedEpoch, :userText, :assistantText
)
ON CONFLICT (tenant_id, thread_id, request_id)
DO NOTHING;

-- Phải kiểm tra số row insert: 1 = bản mới,
-- 0 = đã tồn tại; đọc và so sánh payload để quyết định
-- ALREADY_COMMITTED hay CONFLICT.
-- Chỉ tiếp tục tăng version khi INSERT đã tạo lượt mới.

UPDATE conversation_guard
SET version = version + 1
WHERE tenant_id = :verifiedTenantId
  AND thread_id = :authorizedThreadId;

COMMIT;
~~~

**Lưu ý quan trọng:** các bước comment là logic thực thi của service, **không phải chỉ cần copy tất cả câu SQL vào một lần gọi mà sẽ tự có exception rollback**. Nếu phát hiện state/epoch sai, phải rollback **trước khi INSERT**. Nếu INSERT xảy ra conflict và payload khác, phải báo lỗi, không coi là thành công.

**Lock row** có thể tuần tự hóa việc commit vào cùng conversation, nhưng không tự làm cho **Prompt của request B chứa kết quả A** nếu hai request đã gọi ChatModel đồng thời trước commit. Để có thứ tự mô hình nhìn thấy lịch sử, cần tuần tự hóa sớm hơn hoặc tái tạo Prompt khi phát hiện version thay đổi.

### Clear bằng cùng nguyên tắc khóa

~~~sql
BEGIN;

SELECT epoch, state
FROM conversation_guard
WHERE tenant_id = :verifiedTenantId
  AND thread_id = :authorizedThreadId
FOR UPDATE;

-- App kiểm tra quyền CLEAR và trạng thái trước khi tiếp tục.

UPDATE conversation_guard
SET epoch = epoch + 1,
    version = version + 1
WHERE tenant_id = :verifiedTenantId
  AND thread_id = :authorizedThreadId;

DELETE FROM conversation_turn
WHERE tenant_id = :verifiedTenantId
  AND thread_id = :authorizedThreadId;

COMMIT;
~~~

Nếu request cũ cố commit với epoch trước đó, nó phải bị reject trong transaction. Nhưng nếu còn **ChatMemoryRepository hoặc Vector Store riêng**, việc xóa ở chúng có thể không thuộc cùng DB transaction. Cần trạng thái **DELETING/epoch fencing**, quy trình đa kho, retry idempotent và kiểm tra tại đường ghi của từng thành phần.

**Không đủ an toàn:** gọi kiểm tra epoch ở service, sau đó gọi ChatMemory.add bên ngoài transaction không có ràng buộc. Clear có thể diễn ra **giữa hai bước**. Khi yêu cầu chống hồi sinh mạnh, cần repository/commit coordinator thực sự enforce invariant hoặc một kiến trúc không cho phép writer cũ ghi.

## 21. Dùng Testcontainers để test trên PostgreSQL thật

Unit test concurrency trên in-memory store thường không tái hiện:

- Isolation level và row lock của database.
- Unique constraint khi hai instance cùng INSERT.
- Deadlock, lock wait, transaction timeout hoặc connection pool.
- Thứ tự Message sau restart và migration.
- Vấn đề hai JVM khác nhau không dùng chung synchronized/AtomicLong.

Một kế hoạch integration test với Testcontainers PostgreSQL:

~~~java
import org.junit.jupiter.api.Test;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.junit.jupiter.api.Assertions.*;

@Testcontainers
class PostgresTurnLedgerIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    @Test
    void containerIsAvailableForTransactionTests() {
        assertTrue(postgres.isRunning());
        assertNotNull(postgres.getJdbcUrl());
    }
}
~~~

Đây là **khung kiểm tra hạ tầng**, không phải test tự động của conversation_guard. Để triển khai thành bài test thật:

1. Tạo schema ứng dụng bằng migration.
2. Khởi tạo **hai connection/transaction độc lập**, mỗi bên đọc cùng thread.
3. Dùng CountDownLatch/Barrier dừng sau khi đã lấy snapshot và trước bước commit.
4. Trong một transaction commit R1; bên còn lại thử commit R2 theo version/epoch.
5. Assert đúng **no lost update/reject stale** theo chính sách.
6. Test hai INSERT có cùng requestId, unique constraint chỉ cho một bản.
7. Test clear bằng transaction và writer cũ đến muộn: writer bị invalidated.
8. Dùng **kết nối mới** đọc lại dữ liệu, không chỉ kiểm tra state cache của một service.
9. Restart context hoặc tạo instance repository mới để test durability.
10. Lặp lại với connection pool và ít nhất hai instance ứng dụng nếu sản phẩm chạy phân tán.

**Không cần cố tình đặt Thread.sleep** để hai transaction “may mắn” tranh chấp. Chủ động giữ latch tại điểm đã chọn; dùng timeout và luôn release worker trong finally để không treo CI.

### Cẩn thận với @Transactional trong test

Một test được bọc trong transaction của test framework có thể làm thay đổi hành vi khóa và ẩn lỗi, đặc biệt khi fixture chưa commit nhưng worker khác mở connection riêng. Khi test race:

- Commit fixture trước khi khởi tạo worker.
- Mỗi worker có transaction/connection thật sự độc lập.
- Đừng để một outer test transaction vô tình bao toàn bộ tình huống.
- Xác minh isolation level thực tế, không chỉ giả định default.
- Test rollback/commit bằng truy vấn sau khi transaction kết thúc.

Nếu muốn test deadlock, đặt timeout thấp và tách test chuyên biệt; không biến toàn bộ suite thành một test phụ thuộc lịch scheduler.

## 22. Integration test Memory Advisor với ChatClient

Một component test nên đảm bảo **Memory Advisor thật** được kích hoạt, không chỉ một ChatMemory được mock:

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.ai.chat.memory.repository.InMemoryChatMemoryRepository;
import org.springframework.ai.chat.model.ChatModel;

ChatMemory memory = MessageWindowChatMemory.builder()
        .chatMemoryRepository(
                new InMemoryChatMemoryRepository())
        .maxMessages(40)
        .build();

ChatClient chatClient = ChatClient.builder(fakeChatModel)
        .defaultAdvisors(
                MessageChatMemoryAdvisor.builder(memory).build()
        )
        .build();

String answer = chatClient.prompt()
        .user("Hãy tiếp tục lịch sử.")
        .advisors(spec -> spec.param(
                ChatMemory.CONVERSATION_ID,
                authorizedConversationId))
        .call()
        .content();
~~~

**fakeChatModel** là stub được định nghĩa trong test, chưa được triển khai trong đoạn này. Không dùng mô hình thật để assert nội dung ngẫu nhiên trong race test.

### Các điều cần đo bằng stub model

- Prompt nhận đúng **Message từ conversation được cấp quyền**.
- Thiếu ChatMemory.CONVERSATION_ID được xử lý theo contract, không dùng key mặc định chung.
- Mỗi lượt thành công ghi đúng Message/role/thứ tự theo version.
- Với retry cùng requestId, **ứng dụng** ngăn gọi lại ChatClient nếu đã commit.
- Với stream error/cancel, state memory phản ánh chính sách đã được test.
- Khi clear đồng thời với call, commit cũ không hồi sinh dữ liệu **nếu sản phẩm đã thiết kế fencing**.
- Nếu có các Advisor khác, verify thứ tự getOrder và vị trí memory/retreival/validation.

**Không khẳng định built-in MessageChatMemoryAdvisor tự biết requestId hoặc epoch.** Nếu sản phẩm đòi các invariant đó, phải có coordinator/repository phù hợp và test qua API công khai của sản phẩm.

### Một câu trả lời có thể đã được lưu ở nhiều nơi

Nếu service vừa dùng Memory Advisor, vừa tự gọi ChatMemory.add sau call(), test cần phát hiện Message lặp. Khi có transcript đầy đủ và Vector Store, **một lượt có thể có bản ghi ở nhiều kho theo chủ đích**; điều cần ngăn là **lặp trong cùng một kho/vai trò** hoặc mất khả năng xóa chính xác các bản sao.

## 23. Multi-tenant: retry và clear không được trở thành BOLA

Các test đồng thời thường tập trung tính nhất quán mà bỏ qua quyền riêng tư. Nhưng khi retry/reconnect:

~~~text
Client Alpha:
  threadId = thread-Beta
  requestId = R-42
  question = "Nhắc lại dữ kiện cũ"

Nếu server chỉ dùng requestId để replay,
có thể trả dữ liệu Beta dù không chạy model.
~~~

**Đường replay cũng phải đi qua ACL**. Tương tự, endpoint clear không được chỉ dựa vào conversationId đoán được rồi gọi ChatMemory.clear.

### Ma trận kiểm thử quyền

| Tình huống | Kết quả bắt buộc |
| --- | --- |
| Alpha retry requestId thuộc Beta | Không truy xuất lượt đã commit của Beta |
| User chỉ có READ thử CLEAR | Từ chối trước repository |
| Two tenants có threadId giống nhau | Memory key/turn ledger tách biệt |
| Tool bị yêu cầu đọc thread khác | Kiểm tra quyền ở backend tool |
| Vector Store search cho Alpha | Filter tenant/thread/ACL trước khi đưa kết quả vào Prompt |
| Clear thread nhóm | Chỉ actor có quyền CLEAR được phép |
| Sau revoke, request đang chạy hoàn thành | Commit bị chặn theo chính sách epoch/quyền |
| Retry cùng requestId sau clear | Không replay dữ liệu cũ trái phạm vi xóa |
| Cache kết quả theo requestId | Key và quyền không cho user khác lấy dữ liệu |
| Lỗi/timeout | Không log Prompt, token hoặc lịch sử nhạy cảm |

### Test quyền bị thu hồi khi stream còn chạy

1. User A hợp lệ ở epoch 4, bắt đầu stream và được cấp quyền theo thread.
2. Test giữ request trước commit bằng latch.
3. Admin thu hồi quyền của A và tăng authorization version/epoch.
4. Thả request A để tiếp tục.
5. Assert **không commit vào memory/thread**, không phát event “saved=true”.
6. Bắt đầu request mới của A, assert bị từ chối **trước khi nạp history**.
7. User B còn quyền phải tiếp tục truy cập bình thường nếu thread không bị xóa.

**Quan trọng:** quyền ở thời điểm bắt đầu và quyền ở thời điểm commit là hai câu hỏi. Nếu sản phẩm đòi chặn hoàn toàn cả việc phát tiếp nội dung sau khi revoke, cần kiểm tra thêm ở **đường phát stream**, không chỉ đường ghi memory.

## 24. Vector Store và cleanup: không cho indexer cũ phục hồi ký ức

Một hệ thống có thể clear ChatMemory nhưng vẫn dùng pipeline tạo embedding bất đồng bộ:

~~~text
T0: Trợ lý tạo câu trả lời, job embedding E được xếp hàng.
T1: User yêu cầu xóa thread và memory.
T2: Cleanup xóa các Document đã biết khỏi Vector Store.
T3: Job E hoàn thành, ghi Document mới thuộc thread đã xóa.
T4: Retrieval ở lượt sau có thể tìm lại dữ kiện cũ.
~~~

Đây là cùng loại **late-write resurrection** với ChatMemory.

Kiểm thử cần:

1. Dùng fake embedding service tạm dừng trước vectorStore.add.
2. Tạo Document gắn **tenant, threadId, sourceTurnId, epoch**.
3. Clear thread và tăng epoch, xóa Document cũ theo ID.
4. Thả job embedding cũ.
5. Assert việc ghi bị reject hoặc bị bỏ qua bởi write fence.
6. Tìm lại với bộ lọc hợp lệ, assert dữ liệu đã xóa không còn hit.
7. Thử với retry của job cũ để không tạo lại Document ở epoch mới.

**Chỉ lọc kết quả search sau khi dữ liệu sai đã được index** không thay thế kiểm soát write. Trường hợp này cần lifecycle và epoch chung hoặc chính sách tích hợp riêng giữa transcript, ChatMemory và Vector Store.

### Đừng nhầm đồng nhất log với đồng nhất view

Nếu hệ thống dùng Session Memory hoặc transcript bất biến:

- Event log có thể vẫn chứa dữ liệu trong thời hạn retention được phép.
- Active view có thể ẩn/compact Message cũ.
- Yêu cầu xóa dữ liệu phải dùng cơ chế delete/retention tương ứng, không chỉ giảm EventFilter.
- Kiểm thử phải kiểm tra đúng **phạm vi xóa đã được hứa**, gồm những kho phụ liên quan.

## 25. Ma trận kiểm thử tối thiểu trước production

Không nên chỉ chạy một test “hai thread đồng thời” rồi coi hệ thống an toàn. Lỗi thường xuất hiện khi **kết hợp concurrency với timeout, quyền và backend**.

| Nhóm | Kịch bản | Kết quả mong đợi |
| --- | --- | --- |
| Update | Hai request cùng thread, khác requestId | Không mất lượt chưa bị eviction |
| Update | Hai request hoàn tất đảo thứ tự | Đúng chính sách ordering |
| Update | Hai request khác thread | Không trộn history |
| Retry | Retry sau khi đã commit | Replay, không ghi trùng |
| Retry | Cùng requestId, payload khác | CONFLICT |
| Retry | Hai attempt cùng RUNNING | Không cùng sinh lượt nếu chính sách cấm |
| Retry | Tool có side effect bị chạy lại | Không tạo thực thể nghiệp vụ trùng |
| Retry | Lỗi DB sau model | Không báo đã lưu sai |
| Clear | Clear khi không có request chạy | Xóa đúng scope |
| Clear | Writer cũ commit sau clear | Bị reject bởi epoch |
| Clear | Clear khi DB transaction còn mở | Có thứ tự atomic |
| Clear | Indexer cũ ghi vector sau clear | Không được hồi sinh ký ức |
| Revoke | Thu hồi quyền giữa stream | Chặn phát/commit theo chính sách |
| Stream | onComplete | Tổng hợp và lưu đúng một lượt |
| Stream | onError/cancel giữa chừng | Không lưu bản nháp như câu trả lời cuối |
| Stream | Client reconnect | Không sinh lượt/tool side effect trùng |
| Storage | Restart backend | Đọc lại dữ liệu đã commit |
| Storage | Hai instance chung JDBC | Không lệ thuộc lock JVM |
| Storage | Window eviction | Không cắt sai turn/tool pair |
| Privacy | Alpha dùng requestId của Beta | Không replay dữ liệu Beta |
| Privacy | User không có quyền CLEAR | Từ chối trước repository |
| RAG | Search sau yêu cầu xóa | Không trả Document cũ trong scope đã xóa |
| Migration | ChatMemory sang Session Memory | Giữ bất biến qua backend mới |

**Contract test** ép lịch interleaving cố định và khẳng định invariant; nên chạy trong CI thường xuyên. **Stress/soak test** tạo nhiều request thực để phát hiện tải, lock và deadlock hiếm, nhưng không thay thế contract test: hàng nghìn lượt chạy may mắn không chứng minh không có race.

## 26. Quan sát bằng chứng khi race thất bại

Một lỗi concurrent rất khó truy vết nếu log chỉ ghi “500”. Những trường kỹ thuật hữu ích gồm:

~~~text
requestId
attemptId
tenantScopeAlias
threadScopeAlias
expectedEpoch
observedEpoch
turnStateBefore
turnStateAfter
operation = read | reserve | model | commit | clear
outcome = success | stale | conflict | denied | error
timestamp
durationMs
~~~

**Không ghi nguyên văn Message, Prompt, JWT hay retrieved Document** chỉ để debug race. Các ID có thể được pseudonymize và bảo vệ theo quyền. RequestId/threadId cũng không phù hợp làm nhãn Prometheus có cardinality cao.

| Metric | Tác dụng |
| --- | --- |
| turn_commit_conflict_total | Số lượt stale/conflict |
| turn_retry_total | Tình hình retry tăng |
| idempotency_replay_total | Retry lấy lại kết quả cũ |
| stale_epoch_reject_total | Writer cũ bị từ chối đúng chính sách |
| in_flight_turns | Bao nhiêu lượt đang chạy |
| memory_commit_duration | Tắc khóa/slow write |
| stream_cancel_total | Tỷ lệ hủy giữa chừng |
| delete_incomplete_total | Các kho xóa chưa xong |
| vector_late_write_rejected_total | Ingestion thuộc epoch cũ |

Số lượt bị **reject bởi epoch** tăng chưa chắc là bug: sau khi người dùng xóa hoặc thu hồi quyền, từ chối writer cũ là hành vi đúng. Bug cần phát hiện là **có Message nào vượt qua write fence hay không**.

Khi chẩn đoán data xuất hiện sau clear, thu thập thời điểm request bắt đầu, thời điểm clear commit, epoch đầu vào, thời điểm commit Memory, backend/instance và các job Vector Store chưa hoàn tất. Không kết luận từ UI còn hiển thị chữ cũ: cần đọc lại repository và kiểm tra dữ liệu còn tìm được hay không.

## 27. Troubleshooting

| Triệu chứng | Nguyên nhân khả dĩ | Cách kiểm chứng |
| --- | --- | --- |
| Hai lượt cùng thread chỉ còn một | Read–modify–write ghi đè | Latch và atomic append/CAS |
| Test race thất bại không ổn định | Dựa vào Thread.sleep | Barrier/latch tại điểm tranh chấp |
| CI bị treo | Latch không release khi assert fail | finally, timeout, shutdown |
| Retry tạo hai Message | Không có requestId/unique | Ledger và DB constraint |
| Retry trả lời khác lần trước | Gọi model lại sau commit | Replay response cũ |
| Retry tool tạo hai đơn hàng | Idempotency chỉ áp dụng ở memory | Unique idempotency ở tool |
| Clear xong Message xuất hiện lại | Thiếu epoch fencing | Atomic check-and-commit |
| Sau revoke vẫn phát delta | Chưa có chính sách stream revoke | Reauthorize/hủy theo nghiệp vụ |
| Test in-memory pass, JDBC fail | Không mô phỏng transaction/lock | Testcontainers và connection độc lập |
| B không thấy lượt A dù DB giữ cả hai | Prompt dựng song song | Serialize sớm hoặc regenerate |
| Memory thiếu lượt cũ | Eviction hoặc lost update | Test phân biệt với window lớn |
| ToolResponseMessage mất sau restart | Repository không hỗ trợ loại Message | Session/backend phù hợp |
| SSE reconnect gọi model thêm lần nữa | Cold Flux được subscribe lại | RequestId và replay |
| UI báo saved khi JDBC error | ACK được gửi trước commit | Assert persisted state |
| Vector Store còn dữ kiện đã xóa | Cleanup thiếu kho/indexer ghi muộn | Write fence + verify search |
| Replay dữ liệu khác tenant | Lookup requestId thiếu ACL | Key đúng scope, reauthorize |
| JDBC fixture không xuất hiện | Outer test transaction chưa commit | Commit fixture trước worker |
| Model test cho đáp án khác | Output không deterministic | Stub ChatModel và tool |

## 28. Bài thực hành tích hợp

Hãy xây chatbot Spring AI sử dụng **ChatClient, MessageChatMemoryAdvisor, ChatMemoryRepository**, một **turn ledger** do ứng dụng sở hữu và tùy chọn Vector Store; không cần gọi model thật.

**Giai đoạn A — Tạo invariant và deterministic test**

1. Ghi I1–I9 theo yêu cầu sản phẩm.
2. Test VersionedTurnStore với ba turn và một thread.
3. Retry cùng requestId phải trả ALREADY_COMMITTED.
4. Dùng lại requestId với payload khác phải CONFLICT.
5. Clear tăng epoch và xóa lượt.
6. Dùng CountDownLatch giữ writer trước commit, clear, rồi release; assert INVALIDATED.
7. Dùng CyclicBarrier cho hai requestId khác nhau; assert đủ hai lượt.

**Giai đoạn B — Spring AI và streaming**

1. Test ChatMemory.add/get/clear cho hai conversation ID.
2. Cấu hình ChatClient với MessageChatMemoryAdvisor và ChatModel stub.
3. Assert model nhận đúng Message/role của thread đã được phép.
4. Stream các delta cố định bằng StepVerifier.
5. Test complete, error và cancel trước commit.
6. Test persist ném lỗi sau khi UI nhận đủ delta; không phát ACK saved=true.
7. Không tự thêm memory.add khi Advisor đã làm việc ghi.

**Giai đoạn C — Retry và công cụ**

1. Tạo requestId R-42, commit rồi mô phỏng mất HTTP ACK.
2. Retry R-42, assert không gọi ChatModel lần nữa.
3. Tạo tool giả có idempotency key cho một side effect.
4. Hai attempt cùng gọi tool; assert chỉ một thực thể mới được tạo.
5. Test cùng requestId từ tenant khác không replay trái quyền.

**Giai đoạn D — JDBC, multi-instance và xóa**

1. Khởi tạo Testcontainers PostgreSQL và migration app-owned.
2. Dùng hai transaction/connection riêng cho hai worker.
3. Test unique requestId và lock/version trên cùng thread.
4. Test clear khi writer cũ sắp commit.
5. Dùng connection mới để đọc lại sau transaction.
6. Chạy hai instance ứng dụng cùng DB; không phụ thuộc synchronized cục bộ.
7. Nếu dùng JdbcChatMemoryRepository, kiểm tra durability và thứ tự Message theo bản Spring AI cụ thể.

**Giai đoạn E — Vector Store và quyền riêng tư**

1. Index Document có sourceTurnId, tenant, thread và epoch.
2. Tạm dừng indexer cũ trước vectorStore.add.
3. Clear, tăng epoch và xóa Document, rồi release indexer.
4. Assert late write bị từ chối, similaritySearch không tìm thấy ký ức đã xóa.
5. Kiểm tra quyền CLEAR tách với WRITE trên thread nhóm.
6. Kiểm tra log/metrics không tiết lộ Prompt/Message thô.

### Tiêu chí nghiệm thu

| Tiêu chí | Bằng chứng |
| --- | --- |
| Không lost update | Barrier + DB readback |
| Retry lượt không ghi trùng | Unique requestId + replay |
| Tool side effect an toàn | Idempotency test |
| Clear không hồi sinh dữ liệu | Latch + epoch fence |
| Partial stream không thành Message cuối | StepVerifier error/cancel |
| Save lỗi không báo thành công | HTTP/SSE integration test |
| JDBC hoạt động nhiều kết nối | Testcontainers, transaction |
| Không lộ dữ liệu giữa tenant | Negative ACL test |
| Vector Store không late index | Test ingestion sau clear |
| Migration không làm mất invariant | Contract suite dùng lại |
| Test không flaky | Barrier, timeout, không sleep |

## 29. Câu hỏi tự đánh giá

1. Lost update khác eviction hợp lệ của MessageWindowChatMemory thế nào?
2. Vì sao getOrder của Advisor không tuần tự hóa hai request?
3. Một idempotency key phải được ràng buộc với tenant/thread ra sao?
4. Vì sao HTTP 504 không có nghĩa server chưa commit?
5. Vì sao retry sau commit nên replay thay vì gọi ChatModel lại?
6. CONFLICT khác ALREADY_COMMITTED thế nào?
7. Vì sao tool có side effect cần idempotency riêng?
8. Latch/Barrier có lợi ích gì so với Thread.sleep?
9. Vì sao cần release latch trong finally?
10. Hai turn cùng được lưu nhưng Prompt có thể thiếu dữ liệu của nhau ra sao?
11. Epoch bảo vệ điều gì khi clear diễn ra?
12. Vì sao kiểm tra epoch trước ChatMemory.add chưa chắc đủ?
13. Tại sao phải kiểm thử transaction/unique trên database thật?
14. Khi có hai instance, synchronized bảo vệ được gì?
15. take(1) khiến source bị cancel ra sao?
16. Tại sao hiển thị đủ delta không có nghĩa đã lưu?
17. Event log khác active view của Session Memory thế nào?
18. Vector Store có thể còn “nhớ” gì sau ChatMemory.clear?
19. Những test nào phát hiện replay dữ liệu khác tenant?
20. Một suite concurrency hoàn chỉnh cần kết hợp test nào?

## Tài liệu tham khảo chính thức

- Spring AI — Chat Memory: https://docs.spring.io/spring-ai/reference/api/chat-memory.html
- Spring AI — Session Memory: https://docs.spring.io/spring-ai/reference/api/session.html
- Spring AI — ChatClient: https://docs.spring.io/spring-ai/reference/api/chatclient.html
- Spring AI — Advisors: https://docs.spring.io/spring-ai/reference/api/advisors.html
- Reactor — Testing: https://projectreactor.io/docs/core/release/reference/testing.html
- JUnit User Guide: https://docs.junit.org/current/user-guide/
- Testcontainers PostgreSQL: https://java.testcontainers.org/modules/databases/postgres/
- PostgreSQL — Explicit Locking: https://www.postgresql.org/docs/current/explicit-locking.html
- PostgreSQL — Transaction Isolation: https://www.postgresql.org/docs/current/transaction-iso.html

Những schema, fake VersionedTurnStore, state machine và pseudocode trong bài là **mô hình do ứng dụng tự định nghĩa**, không phải khả năng requestId, CAS, epoch hay transaction xuyên ChatMemoryRepository/Vector Store tự động có sẵn trong Spring AI. Cần chốt phiên bản và kiểm tra trên backend thực tế trước production.

## Tổng kết

**Kiểm thử cạnh tranh, retry và xóa khi còn yêu cầu chạy phải chứng minh bất biến dữ liệu, không chỉ xác nhận HTTP 200.** Hãy dùng lịch thực thi có kiểm soát để tái hiện lost update và late commit; dùng requestId/idempotency cho lượt và các tool có side effect; dùng epoch cùng transaction để ngăn ghi lại sau clear. Kiểm thử cả call và stream theo complete/error/cancel, phân biệt chữ đã hiện ở UI với dữ liệu đã commit. Cuối cùng, chạy integration test JDBC/Session Memory và Vector Store để kiểm chứng durability, nhiều instance và quyền tenant/thread. Khi bất biến được xác nhận bằng test có thể tái hiện và đọc lại từ kho thật, chatbot Spring AI mới có thể xử lý hội thoại đồng thời một cách nhất quán và tôn trọng yêu cầu xóa dữ liệu.
