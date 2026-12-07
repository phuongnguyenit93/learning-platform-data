# Tính xác định khi trạng thái và tác dụng phụ cùng tồn tại

> **Ý chính:** Một pipeline dataflow có thể giữ được tính xác định ngay cả khi duy trì trạng thái và thực hiện tác dụng phụ, nhưng cần kiểm soát rõ thứ tự sự kiện, quy tắc chuyển trạng thái và ranh giới thực thi side effect. Cùng một input chỉ tạo cùng kết quả khi trạng thái ban đầu, thứ tự xử lý có ý nghĩa, phiên bản logic và các dữ liệu môi trường liên quan đều được xác định. Nếu nhiều nhánh cùng sửa state hoặc gọi hệ thống ngoài theo lịch không kiểm soát, kết quả có thể phụ thuộc thứ tự chạy, retry và thời điểm lỗi.

Bài học thuộc chương **Trạng thái và phản hồi** của module **DATAFLOW_PROGRAMMING**. Nội dung liên hệ tính xác định với mô hình dataflow, pipeline, ghép luồng, lập lịch, xử lý phân tán và cách hiện thực bằng Java `CompletableFuture` hoặc Reactive Streams. Trọng tâm là thiết kế state transition có thể kiểm thử, điều phối side effect, xử lý retry/idempotency và duy trì khả năng tái tạo kết quả.

## 1. Vì sao state và side effect làm bài toán khó hơn?

Một phép biến đổi thuần nhận input và trả output. Với cùng input, nó trả cùng output:

~~~text
normalize("  DataFlow ") -> "dataflow"
normalize("  DataFlow ") -> "dataflow"
~~~

Một bước có state còn phụ thuộc trạng thái trước đó:

~~~text
State: inventory = 10
Event: Reserve(3)
Result: inventory = 7
~~~

Nếu cùng sự kiện `Reserve(3)` được áp dụng lần nữa, state có thể thành 4. Kết quả vì thế phụ thuộc vào state ban đầu và việc sự kiện đã được áp dụng hay chưa.

Side effect làm phạm vi phụ thuộc rộng hơn. Ví dụ một actor vừa cập nhật số dư vừa gửi email hoặc gọi API thanh toán. Hệ thống ngoài có thể timeout sau khi đã nhận yêu cầu; caller không biết thao tác đã xảy ra hay chưa. Retry có thể thực hiện side effect lần thứ hai.

~~~mermaid
flowchart LR
    I["Input event"] --> P["Pure decision"]
    P --> D["State transition"]
    D --> S["Persist state"]
    D --> C["Effect command"]
    C --> X["External system"]
    X --> O["Observed result"]
    O --> F["Feedback event"]
    F --> I
~~~

Sơ đồ thể hiện luồng xử lý điển hình: quyết định nghiệp vụ, cập nhật state, phát lệnh tác dụng phụ và nhận kết quả từ bên ngoài dưới dạng feedback. Mỗi ranh giới cần có hợp đồng về thứ tự, retry và tính duy nhất.

### Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt tính xác định của phép tính thuần, state transition và side effect.
2. Mô hình hóa state bằng hàm chuyển trạng thái có input và output rõ ràng.
3. Nhận diện race condition và ảnh hưởng của thứ tự sự kiện.
4. Tách quyết định nghiệp vụ khỏi thao tác I/O và hệ thống bên ngoài.
5. Thiết kế idempotency, transaction, outbox, retry và replay.
6. Dùng `CompletableFuture` hoặc Reactor để điều phối xử lý có thứ tự và concurrency có giới hạn.

## 2. Tính xác định cần những điều kiện nào?

Có thể phát biểu tính xác định theo một hợp đồng:

> Với cùng phiên bản logic, cùng input stream theo cùng thứ tự, cùng state ban đầu và cùng các giá trị môi trường đã được ghi nhận, hệ thống tạo ra cùng chuỗi state/output/command theo ngữ nghĩa đã định.

Các điều kiện thường cần:

- **Input xác định:** nội dung và thứ tự sự kiện được biết.
- **Initial state xác định:** cùng snapshot hoặc cùng trạng thái khởi tạo.
- **Transition xác định:** cùng state và event dẫn đến cùng next state và decision.
- **Scheduling có hợp đồng:** các thao tác không giao hoán phải được sắp thứ tự hoặc tuần tự hóa.
- **Environment được kiểm soát:** thời gian, random value, response bên ngoài và cấu hình phải được truyền vào hoặc ghi nhận.
- **Side effect có danh tính:** retry có thể nhận diện cùng một yêu cầu để không tạo tác động trùng ngoài ý muốn.

Nếu thiếu một điều kiện, cần xác định đó là nguồn bất định được chấp nhận hay lỗi thiết kế.

### 2.1. Determinism không đồng nghĩa với chạy tuần tự toàn hệ thống

Một hệ thống vẫn có thể chạy song song mà kết quả xác định nếu các phần việc độc lập hoặc có cách phối hợp rõ ràng.

Ví dụ hai actor cập nhật hai tài khoản khác nhau có thể chạy song song. Nhưng hai actor cùng trừ tiền từ một tài khoản cần đồng bộ theo account ID hoặc dùng phép cập nhật nguyên tử với điều kiện phù hợp.

Mục tiêu là tuần tự hóa **những thao tác có phụ thuộc**, không phải loại bỏ mọi concurrency.

## 3. Mô hình state transition thuần

Một cách thiết kế dễ kiểm thử là biểu diễn logic nghiệp vụ bằng hàm:

\[
\delta(S,E) = (S', O, C)
\]

Trong đó:

- \(S\): state hiện tại.
- \(E\): event đầu vào.
- \(S'\): state tiếp theo.
- \(O\): output nghiệp vụ có thể phát ra.
- \(C\): command yêu cầu thực hiện side effect.

Hàm \(\delta\) không trực tiếp ghi database, gửi email hay gọi HTTP. Nó chỉ quyết định hệ thống nên chuyển sang state nào và cần phát lệnh gì.

Ví dụ state tồn kho:

~~~text
State:
    available = 10
    version = 7

Event:
    Reserve(orderId="O-42", quantity=3)

Decision:
    nextState.available = 7
    nextState.version = 8
    output = ReservationAccepted("O-42")
    command = SendReservationNotice("O-42")
~~~

Nếu tồn kho chỉ còn 2, hàm trả state không đổi và output `ReservationRejected`. Cùng state và event luôn cho cùng decision.

### 3.1. Functional core và imperative shell

Có thể chia ứng dụng thành hai vùng:

- **Functional core:** validate, tính toán, chọn rule và tạo decision bằng hàm thuần.
- **Imperative shell:** đọc input, tải state, ghi transaction, gọi API, phát message và xử lý lỗi I/O.

~~~mermaid
flowchart LR
    A["Event + State"] --> F["Functional core"]
    F --> D["Next state + commands"]
    D --> T["Transaction / state store"]
    D --> E["Effect executor"]
    E --> X["Database / HTTP / Email"]
    X --> R["Result event"]
~~~

Tách vùng như vậy giúp unit test logic nghiệp vụ mà không cần database hoặc network. Side effect vẫn cần kiểm thử tích hợp riêng, vì tính xác định của hàm không chứng minh dịch vụ ngoài luôn phản hồi giống nhau.

## 4. Thứ tự sự kiện có thể làm thay đổi kết quả

Một state transition thường không giao hoán: đổi thứ tự event có thể đổi kết quả.

Giả sử state ban đầu là `status = ACTIVE`:

~~~text
Event A: SuspendAccount
Event B: ChargePayment
~~~

Nếu xử lý A trước B, payment có thể bị từ chối vì tài khoản đã bị suspend. Nếu B trước A, payment có thể được chấp nhận rồi tài khoản mới bị suspend.

\[
\delta(\delta(S,A),B) \ne \delta(\delta(S,B),A)
\]

Vì vậy, nếu nghiệp vụ yêu cầu thứ tự, runtime phải duy trì thứ tự đó.

### 4.1. Sequence number và partition key

Một số cách xác định thứ tự:

- Gắn sequence number tăng dần cho mỗi entity.
- Partition theo account ID/order ID để sự kiện cùng entity đi cùng luồng.
- Dùng optimistic concurrency với state version.
- Từ chối event có version cũ hoặc phát hiện gap sequence.
- Dùng một coordinator/actor chịu trách nhiệm cho state của một khóa.

Không nên giả định thứ tự đến ở các worker phân tán chính là thứ tự nghiệp vụ. Message broker, retry và network có thể làm sự kiện đến lệch thứ tự.

### 4.2. Phép toán giao hoán và xử lý song song

Một số phép toán có thể kết hợp an toàn khi đổi thứ tự, ví dụ cộng các số nguyên không tràn:

\[
(a+b)+c = a+(b+c), \qquad a+b=b+a.
\]

Các phép tổng hợp như count hoặc sum thường dễ phân vùng và gộp kết quả. Nhưng cập nhật trạng thái kiểu “ghi giá trị mới nhất”, “trừ tồn kho”, “chuyển trạng thái đơn hàng” thường không thể tùy ý đổi thứ tự.

Ngay cả phép cộng cũng cần chú ý kiểu số học: số nguyên có thể tràn; số thực dấu phẩy động có thể cho kết quả khác nhau do thứ tự cộng. Nếu cần kết quả bit-for-bit ổn định, phải chọn biểu diễn số và thứ tự reduction phù hợp.

## 5. Race condition khi nhiều actor cùng sửa state

Một lỗi phổ biến là read-modify-write không nguyên tử:

~~~text
State balance = 100

Worker A đọc balance = 100
Worker B đọc balance = 100
Worker A ghi balance = 70
Worker B ghi balance = 80
~~~

Nếu A trừ 30 và B trừ 20, kết quả đúng phải là 50. Nhưng do cả hai đọc cùng giá trị cũ, lần ghi cuối có thể ghi đè cập nhật trước và tạo balance = 80.

Đây là **lost update**. Các biện pháp thường dùng:

- Lock hoặc actor serialization theo khóa.
- Atomic operation/compare-and-set.
- Optimistic locking với version.
- Transaction isolation phù hợp.
- Partition để một worker sở hữu state của mỗi key trong một khoảng thời gian.

### 5.1. Optimistic concurrency

Với optimistic locking, state có version. Khi ghi, ứng dụng yêu cầu version hiện tại vẫn bằng version đã đọc:

~~~sql
UPDATE account
SET balance = 70, version = 8
WHERE account_id = 'A-1' AND version = 7;
~~~

Nếu số dòng cập nhật bằng 0, một worker khác đã thay đổi state. Ứng dụng cần đọc lại, tính lại decision hoặc trả conflict theo hợp đồng.

Optimistic locking phát hiện cạnh tranh; nó không tự quyết định event nào phải thắng. Quy tắc nghiệp vụ và thứ tự vẫn phải được xác định.

## 6. Side effect và bất định từ môi trường

Side effect là thao tác quan sát hoặc thay đổi môi trường bên ngoài hàm, ví dụ:

- Ghi database hoặc file.
- Gửi email/SMS.
- Gọi HTTP API.
- Publish message.
- Đọc đồng hồ hệ thống hoặc nguồn random.
- Thực hiện thanh toán hoặc điều khiển thiết bị.

Cùng một command có thể cho kết quả khác do môi trường:

~~~text
ChargePayment(orderId="O-42", amount=100)

Lần 1: timeout, không biết provider đã charge chưa
Lần 2: provider trả success
~~~

Không thể suy ra chỉ từ timeout rằng thao tác thất bại. Nếu retry mù, có thể charge hai lần.

### 6.1. Đưa dữ liệu môi trường thành input tường minh

Thay vì gọi clock hoặc random bên trong hàm nghiệp vụ, hãy truyền giá trị vào:

~~~text
decide(
    state,
    event,
    eventTime,
    generatedId,
    exchangeRateSnapshot
)
~~~

Khi các giá trị này được ghi nhận, có thể chạy lại hàm với cùng input để tái tạo decision.

Tương tự, response từ dịch vụ ngoài nên được chuyển thành một event/record có thể lưu, ví dụ `PaymentAuthorized` hoặc `PaymentDeclined`. Logic tiếp theo xử lý event đó như dữ liệu đầu vào.

## 7. Retry, idempotency và xử lý message trùng

Trong hệ thống phân tán, message có thể được giao lại khi consumer xử lý xong nhưng chưa kịp xác nhận offset/ack. Vì vậy, nhiều hệ thống thực tế phải thiết kế theo hướng **at-least-once delivery**.

Một thao tác idempotent có thể được thực hiện nhiều lần mà kết quả quan sát không thay đổi sau lần đầu:

~~~text
SetOrderStatus(orderId="O-42", status="PAID")
SetOrderStatus(orderId="O-42", status="PAID")
~~~

Gọi lặp cùng một lệnh đặt trạng thái có thể an toàn hơn lệnh kiểu `IncreaseBalance(100)`.

### 7.1. Idempotency key

Mỗi command có thể mang một khóa duy nhất ổn định:

~~~text
commandId = "payment:O-42:attempt-1"
~~~

Consumer hoặc provider lưu khóa đã xử lý. Khi nhận lại cùng command ID, hệ thống trả kết quả cũ hoặc bỏ qua side effect trùng.

Cần chọn phạm vi và thời hạn lưu idempotency key đủ dài so với thời gian retry/replay. Nếu xóa key quá sớm, một message cũ có thể tạo tác động lần nữa.

### 7.2. Exactly-once cần nhìn end-to-end

Một broker có thể bảo đảm xử lý message trong một phạm vi transaction nhất định, nhưng điều đó không tự động bảo đảm side effect ở mọi hệ thống ngoài xảy ra đúng một lần.

Ví dụ database đã commit thanh toán nội bộ, nhưng HTTP call gửi thông báo timeout. Hệ thống cần biết command nào đã được phát, command nào đã hoàn tất và có thể retry ra sao. Exactly-once là thuộc tính của toàn bộ cách phối hợp nguồn, state store, message broker và sink, không phải chỉ một cờ cấu hình.

## 8. Transactional outbox: nối state và side effect đáng tin cậy

Một lỗi thường gặp:

1. Ghi state vào database thành công.
2. Process crash trước khi publish message.
3. State đã đổi nhưng downstream không bao giờ nhận event.

Lỗi ngược lại cũng có thể xảy ra: publish thành công nhưng transaction state rollback.

**Transactional outbox** giải quyết khoảng hở này bằng cách ghi state và một bản ghi outbox trong cùng transaction database.

~~~mermaid
flowchart TD
    E["Input event"] --> D["Pure decision"]
    D --> T["DB transaction"]
    T --> S["Update state"]
    T --> O["Insert outbox row"]
    O --> R["Outbox relay"]
    R --> B["Message broker"]
    B --> C["Idempotent consumer"]
~~~

Quy trình:

1. Đọc state/version và quyết định next state cùng command.
2. Trong một transaction, ghi next state và outbox record.
3. Relay đọc outbox và publish ra broker.
4. Khi publish thành công, relay đánh dấu record đã gửi hoặc lưu checkpoint phù hợp.
5. Consumer downstream dùng event ID/idempotency key để xử lý message trùng an toàn.

Relay có thể publish lại nếu crash sau khi gửi nhưng trước khi đánh dấu hoàn tất. Vì vậy consumer vẫn cần idempotency.

Outbox giúp state change và ý định phát message được commit nguyên tử trong cùng database. Nó không tạo một transaction phân tán tự động bao trùm mọi dịch vụ ngoài.

## 9. Event sourcing và tái tạo state

Trong event sourcing, hệ thống lưu chuỗi event đã được chấp nhận thay vì chỉ lưu state hiện tại. State được tạo bằng cách áp dụng các event theo thứ tự:

\[
S_n = \delta(\delta(\ldots\delta(S_0,E_1),E_2)\ldots,E_n).
\]

Ví dụ:

~~~text
S0: balance = 0
E1: Deposit(100)  -> balance = 100
E2: Withdraw(30)  -> balance = 70
E3: Deposit(20)   -> balance = 90
~~~

Ưu điểm:

- Có lịch sử thay đổi để audit.
- Có thể dựng lại state bằng replay.
- Có thể tạo projection khác từ cùng event log.
- Dễ kiểm tra một quyết định đã được đưa ra từ event nào.

Điều kiện để replay tái tạo kết quả:

- Event log giữ đúng thứ tự cần thiết.
- Logic projection có version rõ.
- Transition không tự gọi clock, random hoặc API ngoài không được ghi nhận.
- Schema event có quy tắc tương thích và migration.
- Side effect không bị thực hiện lại như thể là event mới.

### 9.1. Snapshot

Với event log dài, dựng state từ đầu có thể tốn thời gian. Snapshot lưu state tại một sequence number, sau đó replay phần event mới hơn:

~~~text
Snapshot at sequence 10,000
    + Event 10,001
    + Event 10,002
    + ...
    = Current state
~~~

Snapshot là điểm tăng tốc, không thay thế event log. Nên lưu phiên bản schema/logic và sequence number tương ứng để biết chính xác phần nào cần replay.

## 10. Feedback loop và trạng thái vòng lặp

Trong dataflow, output của một bước có thể quay lại làm input cho bước trước. Ví dụ hệ thống điều khiển nhiệt độ:

~~~mermaid
flowchart LR
    S["Set point"] --> C["Controller"]
    C --> A["Actuator"]
    A --> P["Physical process"]
    P --> M["Sensor"]
    M --> C
~~~

Controller đọc sensor feedback, so sánh với set point rồi phát lệnh điều chỉnh. State có thể gồm giá trị tích lũy, sai số trước đó và trạng thái actuator.

Feedback loop có thể tạo dao động hoặc phản hồi lặp nếu:
- Sensor gửi lại cùng giá trị mà không có sequence/version.
- Lệnh điều khiển được retry nhưng actuator không idempotent.
- Nhiều controller cùng điều khiển một actuator.
- Độ trễ feedback lớn khiến controller dựa trên state cũ.
- Không có giới hạn tốc độ hoặc điều kiện dừng.

### 10.1. Làm feedback có thể dự đoán

Một feedback loop rõ ràng cần:

- Sequence number hoặc timestamp có ý nghĩa cho mỗi observation.
- Một chủ thể chịu trách nhiệm state/control của từng thiết bị hoặc khóa.
- Quy tắc xử lý observation trùng và đến muộn.
- Giới hạn tốc độ phát lệnh và timeout.
- Command ID để actuator nhận diện retry.
- Điều kiện dừng, ngưỡng an toàn và hành vi khi mất feedback.

Với vòng lặp có trạng thái, không nên chỉ nhìn topology của graph. Phải xác định token khởi tạo, state ban đầu, thứ tự feedback và cách kết thúc vòng đời.

## 11. Java: tách quyết định thuần khỏi side effect

Ví dụ Java 17 biểu diễn state transition thành một hàm thuần. Hàm trả state mới và command; lớp bên ngoài mới thực thi command.

~~~java
import java.util.List;

public class DeterministicTransition {
    record State(int available, long version) {}
    record Reserve(String orderId, int quantity) {}
    record Command(String type, String orderId) {}
    record Decision(State next, String result, List<Command> commands) {}

    static Decision decide(State state, Reserve event) {
        if (event.quantity() <= 0) {
            return new Decision(
                state, "INVALID_QUANTITY", List.of());
        }

        if (state.available() < event.quantity()) {
            return new Decision(
                state, "REJECTED", List.of());
        }

        State next = new State(
            state.available() - event.quantity(),
            state.version() + 1
        );

        Command command =
            new Command("SEND_RESERVATION_NOTICE", event.orderId());

        return new Decision(
            next, "ACCEPTED", List.of(command));
    }

    public static void main(String[] args) {
        State initial = new State(10, 7);
        Reserve event = new Reserve("O-42", 3);

        Decision first = decide(initial, event);
        Decision second = decide(initial, event);

        System.out.println(first.equals(second)); // true
        System.out.println(first.next());         // State[available=7, version=8]
    }
}
~~~

Với cùng state và event, `decide` trả cùng decision. Trong ứng dụng thực tế, phần điều phối sẽ:

1. Đọc state cùng version.
2. Gọi `decide`.
3. Ghi state mới bằng transaction/optimistic lock.
4. Ghi command vào outbox trong cùng transaction.
5. Để relay thực thi side effect và ghi nhận kết quả.

Không nên gọi email/HTTP trực tiếp bên trong `decide`, vì như vậy retry hàm có thể lặp side effect.

## 12. Java CompletableFuture: thứ tự theo entity và concurrency giữa các entity

`CompletableFuture` cho phép ghép các bước bất đồng bộ. Nếu hai event cùng sửa một entity, có thể nối chúng theo chuỗi để giữ thứ tự. Các entity độc lập vẫn có thể xử lý song song.

~~~java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.Executor;

public class PerKeySequencer {
    private final ConcurrentHashMap<String, CompletableFuture<Void>> tails =
        new ConcurrentHashMap<>();

    private final Executor executor;

    public PerKeySequencer(Executor executor) {
        this.executor = executor;
    }

    public CompletableFuture<Void> submit(
            String key, Runnable action) {
        return tails.compute(key, (k, previous) -> {
            CompletableFuture<Void> start =
                previous == null
                    ? CompletableFuture.completedFuture(null)
                    : previous.handle((ignored, error) -> null);

            CompletableFuture<Void> next =
                start.thenRunAsync(action, executor);

            return next;
        });
    }
}
~~~

Mỗi key có một future cuối chuỗi. Event mới của cùng key nối sau event trước; key khác có thể chạy song song.

Đây là minh họa đơn giản cho một process trong một JVM. Production code cần xử lý vòng đời map, giới hạn số key, lỗi nghiệp vụ, shutdown và bảo đảm chỉ một instance sở hữu thứ tự của key đó. `ConcurrentHashMap` không cung cấp tuần tự hóa xuyên nhiều process hoặc nhiều máy.

Nếu cần bảo toàn lỗi, không nên luôn nuốt lỗi bằng `handle`; cần quyết định event sau có được tiếp tục khi event trước thất bại hay không. Có thể ghi lỗi vào state, retry có giới hạn hoặc dừng partition theo hợp đồng.

## 13. Reactor: concatMap và flatMap

Trong Project Reactor, `concatMap` xử lý từng phần tử theo thứ tự và chỉ chuyển sang phần tử tiếp theo khi inner Publisher hiện tại hoàn tất:

~~~java
Flux<Decision> decisions = events.concatMap(event ->
    loadState(event.key())
        .map(state -> decide(state, event))
        .flatMap(decision -> persistAndPublishIntent(decision))
);
~~~

`loadState`, `decide` và `persistAndPublishIntent` là các hàm do ứng dụng định nghĩa. Cách ghép này biểu diễn một luồng tuần tự trên subscription đó; nó không tự bảo đảm thứ tự toàn cục khi có nhiều subscription hoặc nhiều instance.

`flatMap` cho phép các inner Publisher chạy đồng thời:

~~~java
Flux<Result> results = events.flatMap(
    event -> processIndependentEvent(event),
    16
);
~~~

Dùng `flatMap` khi các event độc lập hoặc khi state store có cơ chế đồng bộ/version phù hợp. Nếu hai event cùng thay đổi state mà thứ tự quan trọng, concurrency có thể làm kết quả khác nhau.

Một thiết kế thường gặp là partition event theo key, sau đó tuần tự hóa trong từng partition và chạy nhiều partition song song. Cần kiểm tra hot key, ordering, retry và khả năng khôi phục khi worker đổi chủ.

## 14. Kiểm thử tính xác định và side effect

Có thể kiểm tra theo nhiều lớp:

### 14.1. Unit test state transition

Với cùng state và event, gọi transition nhiều lần và so sánh toàn bộ decision:

- Next state.
- Output nghiệp vụ.
- Command được phát.
- Version/sequence.
- Lỗi hoặc rejection.

Kiểm thử thêm event không hợp lệ, state biên, số lượng âm, version cũ và sự kiện trùng.

### 14.2. Kiểm thử thứ tự và concurrency

- Gửi hai event không giao hoán theo cả hai thứ tự và xác nhận kết quả khác nhau như hợp đồng dự kiến.
- Gửi nhiều event cùng key đồng thời để kiểm tra serialization.
- Gửi event ở key khác nhau để xác nhận vẫn có thể chạy song song.
- Tạo race khi hai worker cùng đọc một version và xác nhận một worker nhận conflict.
- Kiểm tra sequence gap và event đến muộn.

### 14.3. Kiểm thử side effect và phục hồi

- Timeout sau khi provider có thể đã nhận request.
- Crash sau DB commit nhưng trước publish.
- Crash sau publish nhưng trước khi đánh dấu outbox.
- Gửi lại cùng message/command ID.
- Replay event log từ snapshot.
- Restart khi feedback loop còn command đang chờ.

Kết quả mong đợi là side effect có thể được retry mà không tạo tác động trùng ngoài ý muốn, và state có thể được phục hồi theo đúng sequence.

## 15. Quy trình thiết kế pipeline có state và side effect

1. **Xác định state owner:** actor, partition hoặc service nào chịu trách nhiệm mỗi state key?
2. **Định nghĩa event:** schema, event ID, sequence, timestamp và version.
3. **Viết transition thuần:** input state/event, output state/output/command.
4. **Xác định thứ tự:** event nào bắt buộc tuần tự, event nào giao hoán và có thể chạy song song?
5. **Chọn cơ chế ghi state:** transaction, optimistic lock, actor ownership hoặc atomic operation.
6. **Tách side effect:** outbox, command handler hoặc workflow có trạng thái.
7. **Thiết kế retry:** timeout, backoff, idempotency key, deduplication và dead-letter.
8. **Định nghĩa feedback:** correlation ID, sequence, timeout, late response và điều kiện kết thúc.
9. **Thiết kế replay:** event log, snapshot, version logic và chính sách không lặp side effect.
10. **Quan sát:** state version, command status, retry count, duplicate count, lag và conflict rate.

Một quyết định kiến trúc tốt cần nêu rõ thứ tự nào được bảo đảm, side effect nào có thể retry, và kết quả nào có thể tái tạo.

## 16. Bài thực hành: đặt chỗ tồn kho và gửi thông báo

Một hệ thống nhận hai event cho cùng SKU:

~~~text
Initial state:
SKU-1 available = 5, version = 10

Event A:
Reserve(orderId="O-1", quantity=4)

Event B:
Reserve(orderId="O-2", quantity=3)
~~~

Hai event đến gần như đồng thời từ hai partition. Sau khi chấp nhận reservation, hệ thống phải gửi thông báo cho đơn hàng.

Hãy trả lời:

1. Vì sao xử lý hai event song song với read-modify-write có thể tạo tồn kho âm hoặc lost update?
2. Nếu xử lý A trước B, kết quả nào hợp lệ?
3. Nếu xử lý B trước A, kết quả nào hợp lệ?
4. Dùng version/optimistic locking hoặc actor per SKU để bảo vệ state thế nào?
5. Vì sao không nên gửi thông báo trước khi transaction state commit?
6. Nếu outbox relay publish thành công rồi crash trước khi đánh dấu sent, consumer nên xử lý ra sao?
7. Khi replay event log để dựng lại tồn kho, làm thế nào tránh gửi lại thông báo cho các reservation cũ?

<details>
<summary>Gợi ý lời giải</summary>

Tổng nhu cầu là 7 nhưng tồn kho chỉ có 5, nên chỉ một reservation có thể được chấp nhận. Nếu A trước B, O-1 được chấp nhận và tồn kho còn 1; O-2 bị từ chối. Nếu B trước A, O-2 được chấp nhận và tồn kho còn 2. Nếu nghiệp vụ cần ưu tiên theo thời điểm hoặc thứ tự tiếp nhận, phải định nghĩa sequence/ordering rõ ràng.

Dùng một owner cho SKU-1 hoặc optimistic locking để chỉ một transition ghi được version hiện tại. Ghi state và outbox row trong cùng transaction; relay có thể publish lại nên consumer dùng command/event ID để deduplicate. Replay chỉ tái tạo state/decision; không tự chạy lại side effect lịch sử. Nếu cần phát side effect cho event mới trong quá trình replay, phải có chế độ và checkpoint riêng.

</details>

### Câu hỏi tự kiểm tra

1. **Cùng input có luôn tạo cùng state không?** Chỉ khi state ban đầu, thứ tự, logic và các giá trị môi trường liên quan được cố định.
2. **Hai event cùng key có luôn an toàn khi xử lý song song không?** Không; cần xem transition có giao hoán không và state có được bảo vệ không.
3. **Tại sao nên tách pure decision khỏi HTTP/email?** Để retry và replay không vô tình thực hiện lại side effect.
4. **Idempotency key dùng để làm gì?** Nhận diện cùng một command/request khi được gửi lại.
5. **Outbox bảo đảm điều gì?** State và ý định publish được ghi cùng transaction; relay vẫn có thể gửi lặp nên consumer cần idempotency.
6. **concatMap có bảo đảm thứ tự giữa nhiều instance không?** Không; nó tuần tự hóa trong subscription đó.
7. **Event sourcing replay cần điều kiện nào?** Event có thứ tự, transition ổn định/versioned và side effect được tách khỏi quá trình dựng state.

## 17. Thuật ngữ cần nhớ

| Thuật ngữ | Ý nghĩa |
| --- | --- |
| **Determinism** | Cùng input, state ban đầu và hợp đồng thứ tự tạo cùng kết quả |
| **State transition** | Quy tắc biến state hiện tại và event thành state tiếp theo |
| **Pure function** | Hàm không sửa môi trường ngoài và cùng input cho cùng output |
| **Side effect** | Thao tác đọc/ghi hoặc tác động đến môi trường bên ngoài |
| **Functional core** | Phần logic thuần tạo decision |
| **Imperative shell** | Phần điều phối I/O và side effect |
| **Race condition** | Kết quả phụ thuộc thứ tự xen kẽ của các thao tác đồng thời |
| **Lost update** | Cập nhật bị ghi đè do nhiều worker cùng đọc state cũ |
| **Idempotency** | Gọi lặp cùng thao tác không tạo thêm tác động ngoài ý muốn |
| **Optimistic locking** | Phát hiện xung đột bằng version khi ghi state |
| **Transactional outbox** | Ghi state và ý định publish trong cùng transaction |
| **Event sourcing** | Lưu event làm lịch sử gốc để dựng lại state |
| **Replay** | Phát lại event đã lưu để tái tạo state hoặc kết quả |
| **Feedback loop** | Output quay lại làm input cho một phần của pipeline |

## 18. Kết luận

Tính xác định có thể được duy trì khi pipeline có state và side effect nếu state transition được mô hình hóa rõ, thứ tự của event không giao hoán được kiểm soát và các thao tác bên ngoài có danh tính cùng chính sách retry. Hàm nghiệp vụ thuần giúp tái tạo quyết định; transaction và optimistic locking bảo vệ state; idempotency cùng outbox giúp xử lý side effect đáng tin cậy; event log và snapshot hỗ trợ replay.

Concurrency vẫn hữu ích cho các event độc lập, nhưng phải phân vùng theo state key và tuần tự hóa nơi nghiệp vụ yêu cầu. Với feedback loop, cần thêm sequence, correlation, timeout và điều kiện dừng. Khi các hợp đồng này được xác định, hệ thống có thể vừa tận dụng xử lý song song vừa giữ kết quả có thể giải thích, kiểm thử và phục hồi.
