# Dùng trạng thái chia sẻ làm kết quả phụ thuộc lịch thực thi

> **Ý chính:** Trong dataflow, runtime có thể lập lịch các node và phần tử theo nhiều thứ tự hợp lệ, chạy song song trên nhiều worker hoặc thực thi lại một phần công việc sau lỗi. Nếu các phép tính cùng đọc/ghi một biến mutable dùng chung, kết quả có thể phụ thuộc vào thứ tự thread, callback, partition hoặc retry. Lock và atomic giúp bảo vệ một số thao tác khỏi race condition trong một process, nhưng không biến trạng thái chia sẻ thành state phân tán có semantics ổn định. Cách thiết kế an toàn là ưu tiên phép biến đổi thuần, kết quả bất biến, aggregation có phép gộp hợp lệ và state được quản lý theo key/window bởi runtime.

Bài học thuộc chương **Lỗi thường gặp** của module **DATAFLOW_PROGRAMMING**. Module nghiên cứu mô hình lập trình dataflow, nơi dependency được biểu diễn bằng đồ thị và runtime lập lịch công việc khi dữ liệu đầu vào sẵn sàng. Bài này tập trung vào lỗi dùng trạng thái chia sẻ để tạo kết quả, đặc biệt khi pipeline có parallelism, asynchronous callback, phân tán, retry và backpressure. Mục tiêu là phân biệt an toàn bộ nhớ với tính xác định của kết quả, rồi chọn cách quản lý state phù hợp với semantics nghiệp vụ.

## 1. Vì sao trạng thái chia sẻ nguy hiểm trong dataflow?

Trong chương trình tuần tự, một biến mutable thường được cập nhật theo một thứ tự dễ quan sát. Trong dataflow, runtime có quyền thực thi các nhánh độc lập theo lịch khác nhau miễn là vẫn tôn trọng dependency của graph.

Ví dụ, hai phép tính cùng đọc dữ liệu đầu vào rồi cập nhật một biến tổng:

~~~java
static long totalCents = 0L;

void process(Payment payment) {
    totalCents += payment.amountCents();
}
~~~

Biểu thức cộng gán gồm nhiều bước đọc, tính và ghi. Nếu hai thread cùng cập nhật, một lần ghi có thể ghi đè kết quả của lần còn lại. Nếu thay bằng cấu trúc thread-safe, thứ tự cập nhật vẫn có thể khác nhau giữa các lần chạy.

~~~mermaid
flowchart TD
    A["Payment A"] --> X["Shared total"]
    B["Payment B"] --> X
    C["Payment C"] --> X
    X --> R["Final result"]
    S["Runtime scheduler"] -. "order varies" .-> X
~~~

Vấn đề không chỉ là dữ liệu bị hỏng. Ngay cả khi không mất update, logic kiểu “lấy phần tử cuối cùng”, “chọn kết quả đầu tiên”, “append theo thứ tự đến” hoặc “đọc rồi tăng state” vẫn có thể tạo kết quả khác nhau tùy lịch thực thi.

### Mục tiêu học tập

Sau bài học, bạn có thể:

1. Nhận diện shared mutable state trong graph và callback.
2. Phân biệt race condition, visibility, atomicity và nondeterminism.
3. Giải thích vì sao parallelism, retry và worker distribution làm thay đổi lịch thực thi.
4. Hiểu giới hạn của synchronized, volatile, AtomicLong và ConcurrentHashMap.
5. Thiết kế transform thuần và output bất biến.
6. Dùng Combine/reduce khi phép gộp đáp ứng điều kiện toán học.
7. Chọn keyed/window state khi state thực sự thuộc về entity hoặc thời gian.
8. Làm side effect idempotent và kiểm thử nhiều lịch thực thi.

## 2. Dataflow graph không hứa một thứ tự toàn cục

Một dependency graph chỉ yêu cầu node downstream đợi các input mà nó phụ thuộc. Những node độc lập có thể chạy theo thứ tự khác nhau hoặc đồng thời.

Ví dụ:

~~~mermaid
flowchart LR
    S["Read source"] --> A["Calculate tax"]
    S --> B["Calculate discount"]
    A --> C["Build total"]
    B --> C
    C --> D["Persist"]
~~~

Calculate tax và Calculate discount không phụ thuộc nhau. Runtime có thể chạy A trước B, B trước A hoặc đồng thời. Build total phải chờ cả hai kết quả, nhưng không có lý do để giả định thứ tự hoàn tất của A và B.

Nếu logic chỉ kết hợp hai giá trị theo cách xác định, lịch thực thi không ảnh hưởng kết quả. Nếu logic dựa vào biến dùng chung để ghi nhận “ai hoàn thành cuối” hoặc cập nhật một cấu trúc theo thứ tự đến, kết quả có thể đổi.

### 2.1. Dependency order khác arrival order

- **Dependency order:** thứ tự bắt buộc do graph quy định.
- **Arrival order:** thứ tự dữ liệu đến từ source.
- **Execution order:** thứ tự worker thực sự xử lý.
- **Completion order:** thứ tự task hoàn tất.
- **Commit order:** thứ tự kết quả được ghi nhận ở sink.

Các thứ tự này không nhất thiết giống nhau. Nếu nghiệp vụ cần một thứ tự cụ thể, phải đưa thứ tự đó vào dữ liệu và thiết kế contract bảo đảm nó.

## 3. Race condition và lost update

Race condition xảy ra khi kết quả phụ thuộc vào việc các thao tác đồng thời xen kẽ như thế nào.

Ví dụ hai thread cùng tăng counter:

~~~java
static long processed = 0L;

void onElement() {
    processed++;
}
~~~

Một lần tăng không phải một thao tác nguyên tử. Hai thread có thể cùng đọc giá trị 10, cùng tính 11 rồi cùng ghi 11. Một update bị mất.

Các biểu hiện phổ biến:
- Counter thấp hơn số event thật.
- Một entry trong map bị ghi đè.
- Danh sách chứa thiếu hoặc trùng phần tử.
- State chuyển qua trạng thái không hợp lệ.
- Kết quả test thay đổi theo số worker.
- Lỗi chỉ xuất hiện khi tải cao.

Race có thể khó tái hiện vì phụ thuộc timing. Test tuần tự hoặc dữ liệu nhỏ thường che giấu lỗi.

## 4. Atomicity không đồng nghĩa deterministic

AtomicLong có thể làm thao tác tăng counter nguyên tử:

~~~java
private static final AtomicLong processed = new AtomicLong();

void onElement() {
    processed.incrementAndGet();
}
~~~

Điều này tránh lost update cho một phép tăng độc lập trong cùng process. Nhưng nó không bảo đảm:
- Thứ tự event theo nghiệp vụ.
- Cùng một kết quả giữa các lần replay.
- Counter toàn cục trên nhiều worker.
- Exactly-once khi task được retry.
- Một nhóm nhiều field được cập nhật như một transaction.
- Một phép tính phụ thuộc vào giá trị trước đó theo thứ tự ổn định.

Atomicity bảo đảm một thao tác có tính nguyên tử theo contract của primitive; determinism yêu cầu kết quả không thay đổi khi lịch hợp lệ thay đổi. Hai thuộc tính khác nhau.

## 5. Visibility và thứ tự bộ nhớ

Một thread có thể cập nhật field nhưng thread khác chưa nhìn thấy giá trị mới nếu không có cơ chế đồng bộ phù hợp. Java Memory Model quy định quan hệ happens-before để xác định visibility và ordering giữa các thao tác.

Một số cơ chế:
- synchronized lock/unlock.
- volatile read/write.
- Atomic classes và các primitive concurrency.
- Concurrent collection.
- CompletableFuture completion dependency.
- Executor submission và task completion contract.

Các cơ chế này giải quyết vấn đề trong phạm vi JVM/process. Chúng không tự tạo một state store dùng chung giữa nhiều máy hoặc bảo đảm runtime phân tán chỉ thực thi một lần.

### 5.1. Volatile không làm compound update thành atomic

~~~java
private volatile long total;

void add(long amount) {
    total = total + amount;
}
~~~

volatile giúp visibility và ordering cho thao tác đọc/ghi field theo Java Memory Model, nhưng chuỗi đọc-cộng-ghi vẫn có thể bị xen kẽ. Nếu cần atomic increment trong một JVM, dùng AtomicLong hoặc lock; nếu cần aggregate phân tán, dùng phép gộp hoặc state phù hợp.

## 6. synchronized bảo vệ vùng critical section, không bảo đảm thứ tự nghiệp vụ

~~~java
private final Object lock = new Object();
private long total;

void add(long amount) {
    synchronized (lock) {
        total += amount;
    }
}
~~~

Đoạn code bảo đảm mỗi lần cập nhật total diễn ra tuần tự trong process chia sẻ cùng lock. Tuy nhiên:
- Thread nào lấy lock trước vẫn phụ thuộc scheduler.
- Lock không đồng bộ giữa hai worker trên hai máy.
- Worker restart làm mất biến trong memory.
- Retry có thể chạy lại cùng event.
- Lock lớn làm giảm parallelism và throughput.
- Deadlock có thể xuất hiện nếu lock lồng nhau hoặc giữ quá lâu.

Nếu phép cộng số nguyên không overflow và chỉ cần tổng cuối, thứ tự cộng không quan trọng về mặt toán học; khi đó aggregate/Combine là cách phù hợp hơn. Nếu cần thứ tự nghiệp vụ, lock cục bộ không đủ để thiết lập ordering phân tán.

## 7. ConcurrentHashMap vẫn có thể tạo kết quả phụ thuộc lịch

ConcurrentHashMap bảo vệ cấu trúc map trước truy cập đồng thời. Nó không tự xác định kết quả nghiệp vụ khi nhiều event cùng cập nhật một key.

~~~java
ConcurrentHashMap<String, String> latestStatus =
    new ConcurrentHashMap<>();

void updateStatus(String orderId, String status) {
    latestStatus.put(orderId, status);
}
~~~

Nếu event Created, Paid và Cancelled đến không đúng thứ tự, giá trị cuối phụ thuộc thứ tự put thực tế. Map vẫn thread-safe, nhưng trạng thái nghiệp vụ có thể sai.

Có thể dùng compute để thực hiện một phép cập nhật nguyên tử theo key trong một JVM, nhưng cần quy tắc chuyển trạng thái rõ ràng và version/sequence từ nguồn. Thread safety của container không thay thế state transition contract.

## 8. Vì sao phân tán làm shared state local không còn đúng?

Trong pipeline phân tán, một graph có thể được chia thành bundle, partition hoặc task chạy trên nhiều worker/process. Mỗi worker có thể có:
- JVM riêng.
- Classloader riêng.
- Static field riêng.
- Heap riêng.
- Local cache riêng.
- Lifecycle và restart riêng.

Một static counter trên worker A không tự được chia sẻ với worker B. Kể cả khi tất cả worker cùng chạy code giống nhau, mỗi bản sao state vẫn độc lập.

~~~mermaid
flowchart LR
    E["Input events"] --> W1["Worker 1<br/>local state"]
    E --> W2["Worker 2<br/>local state"]
    E --> W3["Worker 3<br/>local state"]
    W1 --> O["Output"]
    W2 --> O
    W3 --> O
~~~

Không dùng static field hoặc singleton mutable làm global state của pipeline. Nếu cần state phân tán, dùng abstraction do framework/runner quản lý hoặc một external store có consistency contract rõ.

## 9. Retry khiến side effect và cập nhật state có thể lặp

Runtime phân tán có thể retry bundle/task khi gặp lỗi. Một operation có thể đã thực hiện side effect nhưng worker chưa kịp ghi nhận completion. Khi retry, side effect có thể xảy ra lần nữa.

Ví dụ nguy hiểm:
- Tăng số dư bằng cách gọi API.
- Gửi email.
- Ghi một dòng append vào bảng.
- Tăng counter trong database.
- Phát message downstream.
- Cập nhật shared cache như thể event chỉ đến một lần.

Không dựa vào biến local để đánh dấu event đã xử lý. Worker restart hoặc task retry có thể làm mất marker.

### 9.1. Idempotency key

Một side effect có thể được thiết kế idempotent bằng event ID hoặc business operation ID. Sink ghi nhận key đã xử lý và từ chối duplicate theo transaction/unique constraint phù hợp.

Idempotency phải được bảo vệ ở boundary có durability. Một ConcurrentHashMap trong worker không chống được duplicate sau restart hoặc khi event chạy ở worker khác.

## 10. Pure function và immutable result

Một transform thuần:
- Chỉ phụ thuộc vào input và configuration rõ ràng.
- Không sửa state dùng chung.
- Trả về output mới.
- Không tạo side effect ẩn.
- Cùng input và cùng configuration cho cùng output.

Ví dụ:

~~~java
OrderSummary summarize(Order order) {
    return new OrderSummary(
        order.id(),
        order.items().size(),
        order.items().stream()
            .mapToLong(item -> item.quantity() * item.unitPriceCents())
            .sum()
    );
}
~~~

Hàm tạo kết quả mới từ Order. Nó không sửa một accumulator static hoặc cập nhật global map.

Immutable output giúp runtime có thể chạy nhiều phần tử song song, retry phép tính và kiểm thử bằng input/output mà không phải dựng lịch thread cụ thể.

### 10.1. Pure không có nghĩa là không bao giờ cần state

Một số bài toán thật sự cần state:
- Tổng theo customer.
- Dedup event theo ID.
- Session theo user.
- Join hai stream.
- Theo dõi số lần retry.
- State machine cho order.

Điều quan trọng là state phải có owner, key, lifecycle, consistency và recovery semantics rõ ràng. Không giấu state trong biến toàn cục của DoFn hoặc callback.

## 11. Dùng Combine/reduce cho aggregation

Nếu cần tính tổng, count, min/max hoặc một phép gộp có thể kết hợp, hãy biểu diễn dữ liệu thành key/value và dùng aggregation.

Ví dụ Java local:

~~~java
Map<String, Long> totals = payments.stream()
    .collect(Collectors.groupingBy(
        Payment::storeId,
        Collectors.summingLong(Payment::amountCents)
    ));
~~~

Trong Beam, có thể biểu diễn KV và dùng Combine.perKey hoặc transform tổng hợp tương ứng:

~~~java
PCollection<KV<String, Long>> storeTotals =
    payments
        .apply("ToStoreAmount", MapElements.into(
            TypeDescriptors.kvs(
                TypeDescriptors.strings(),
                TypeDescriptors.longs()
            ))
            .via(payment ->
                KV.of(payment.storeId(), payment.amountCents())))
        .apply("SumByStore", Sum.longsPerKey());
~~~

Runner có thể tính partial aggregate trên nhiều worker rồi merge kết quả. Không cần một biến total dùng chung.

### 11.1. Phép gộp cần thỏa điều kiện

Để kết quả không phụ thuộc thứ tự merge, phép gộp nên có tính kết hợp (associative). Nếu thứ tự merge thay đổi mà kết quả đổi, cần xem thêm tính giao hoán (commutative) hoặc định nghĩa ordering rõ ràng.

Ví dụ:
- Cộng số nguyên: associative và commutative về mặt toán học, nhưng cần xét overflow.
- Min/max: associative và commutative.
- Nối chuỗi: associative nhưng không commutative.
- Trừ: không associative.
- Chia: không associative.
- Floating-point sum: không hoàn toàn associative do sai số làm tròn.

Nếu phép toán không có các tính chất cần thiết, đừng giả định runner có thể merge partial result theo bất kỳ thứ tự nào mà vẫn giữ cùng kết quả.

## 12. Floating-point aggregation và reproducibility

Số thực IEEE 754 có sai số làm tròn. Vì vậy:

~~~java
double a = (1e16 + -1e16) + 1.0;
double b = 1e16 + (-1e16 + 1.0);
~~~

Hai thứ tự cộng có thể tạo kết quả khác nhau do độ chính xác hữu hạn. Parallel reduction thay đổi thứ tự gộp nên tổng double có thể khác vài đơn vị cuối.

Nếu cần reproducibility:
- Dùng BigDecimal với scale/rounding policy rõ cho nghiệp vụ tiền tệ.
- Dùng integer minor units như cents khi miền giá trị cho phép.
- Cố định thứ tự gộp nếu thật sự cần.
- Định nghĩa tolerance trong test số học.
- Tránh kỳ vọng bit-for-bit giống nhau từ phép cộng floating-point phân tán.

## 13. Dùng keyed state thay cho global mutable state

Trong stream processing, state thường thuộc về một key và có lifecycle xác định. Ví dụ state của customer-42 được tách khỏi customer-77.

~~~mermaid
flowchart TD
    I["Events"] --> K["Partition by key"]
    K --> A["State for customer A"]
    K --> B["State for customer B"]
    K --> C["State for customer C"]
    A --> O["Results"]
    B --> O
    C --> O
~~~

Keyed state giúp:
- Xác định owner logic của state.
- Cho phép runtime partition và restore.
- Giới hạn state theo key/window.
- Định nghĩa timer và cleanup.
- Hỗ trợ checkpoint/recovery theo capability của runner.

Trong Beam, stateful DoFn dùng state và timer API theo key/window. Trong Flink, keyed state gắn với key và managed state backend. Cần tuân thủ semantics cụ thể của framework và runner đang dùng.

### 13.1. State không phải biến static

State framework-managed được lưu theo contract của runtime, có thể được checkpoint hoặc restore. Biến static chỉ nằm trong process và không có cùng lifecycle hoặc consistency guarantee.

Không sao chép state framework vào static map để “tối ưu” nếu điều đó làm mất khả năng recovery hoặc tạo hai nguồn sự thật.

## 14. Window state và event time

State có thể được giới hạn theo window:
- Fixed window cho aggregate theo khoảng thời gian.
- Sliding window cho phạm vi chồng lấp.
- Session window cho hoạt động theo khoảng im lặng.

Window giúp giới hạn lifecycle và cleanup, nhưng allowed lateness, trigger và late event ảnh hưởng thời gian state được giữ.

Không dùng một global accumulator cho mọi window nếu kết quả phải tách theo thời gian. Đưa window semantics vào graph và để runner quản lý state tương ứng.

## 15. CompletableFuture: kết hợp kết quả thay vì cập nhật biến chung

CompletableFuture cho phép biểu diễn dependency giữa các kết quả bất đồng bộ. Thay vì mỗi callback ghi vào một biến chung, hãy trả về kết quả rồi kết hợp qua stage.

Cách dễ gây race:

~~~java
AtomicReference<Invoice> sharedInvoice = new AtomicReference<>();

customerFuture.thenAccept(customer -> {
    sharedInvoice.set(buildPartialInvoice(customer));
});

ordersFuture.thenAccept(orders -> {
    sharedInvoice.updateAndGet(
        current -> mergeOrders(current, orders)
    );
});
~~~

Hai callback có thể hoàn tất theo thứ tự khác nhau. Nếu mergeOrders giả định current đã được tạo, hoặc hai nhánh cùng ghi field không độc lập, kết quả có thể thiếu dữ liệu hoặc phụ thuộc lịch.

Cách biểu diễn dependency rõ hơn:

~~~java
CompletableFuture<Invoice> invoiceFuture =
    customerFuture.thenCombine(
        ordersFuture,
        this::buildInvoice
    );
~~~

thenCombine chỉ chạy hàm kết hợp khi cả hai future hoàn tất bình thường. Kết quả được tạo từ hai input đã xác định, không phụ thuộc callback nào ghi shared variable trước.

### 15.1. thenApply, thenCompose và async executor

- thenApply biến đổi một kết quả thành kết quả khác.
- thenCompose nối một stage trả về CompletionStage để tránh nested future.
- thenCombine kết hợp hai stage độc lập.
- thenApplyAsync/thenComposeAsync chọn thực thi callback bất đồng bộ theo executor được chỉ định hoặc default phù hợp.

Không dùng callback async như cách bảo đảm thứ tự. Dependency được biểu diễn bằng cách nối stage; executor quyết định lịch thực thi trong các giới hạn của graph.

## 16. Reactive Streams: xử lý state theo subscriber và key

Reactive Streams quy định protocol demand giữa Publisher và Subscriber. Nó không cung cấp một global mutable state store.

Một Subscriber có thể giữ state nội bộ khi xử lý chuỗi phần tử, nhưng phải:
- Tôn trọng signal contract.
- Quản lý concurrency theo contract của publisher/operator.
- Không chia sẻ mutable state tùy tiện giữa nhiều subscription.
- Giới hạn buffer và in-flight work.
- Xử lý cancellation và terminal signal.
- Dùng keyed aggregation hoặc external state khi cần state phân tán.

Với một subscription, signal onSubscribe/onNext/onError/onComplete có quy tắc tuần tự theo protocol. Nhưng nhiều subscription, nhiều publisher hoặc callback ngoài stream vẫn có thể chạy đồng thời. Không suy rộng guarantee của một subscription thành ordering toàn hệ thống.

## 17. Event ordering phải được biểu diễn trong dữ liệu

Nếu trạng thái order phải chuyển theo thứ tự Created → Paid → Shipped, không dùng “event nào đến callback cuối thì thắng”.

Đưa sequence/version hoặc event time có quy tắc vào event:

~~~java
record OrderEvent(
    String orderId,
    long version,
    OrderStatus status
) {}
~~~

Khi cập nhật, kiểm tra version:
- Bỏ event có version cũ hơn state hiện tại.
- Chấp nhận version tiếp theo theo policy.
- Phát hiện gap nếu version nhảy.
- Xử lý duplicate idempotently.
- Đưa event out-of-order vào buffer/reconciliation nếu nghiệp vụ yêu cầu.

Event timestamp không phải lúc nào cũng là sequence đáng tin cậy. Nếu cần total order theo entity, producer hoặc nguồn dữ liệu phải cấp version/sequence có semantics rõ.

## 18. Side effect và shared state trong DoFn

DoFn nên xử lý từng element dựa trên input và state được framework cung cấp. Tránh:
- Static mutable counter làm số liệu nghiệp vụ.
- Static HashMap lưu tổng theo key.
- Singleton cache không có giới hạn.
- Gọi API và đánh dấu local “đã gửi” trong memory.
- Dựa vào constructor chạy đúng một lần.
- Dựa vào một instance DoFn được dùng cho mọi worker.
- Dùng mutable field làm giao tiếp giữa các bundle.

Runner có thể tạo nhiều instance, phân phối bundle trên worker và retry công việc. Vòng đời object không phải contract state của pipeline.

Nếu cần cache, hãy giới hạn kích thước/TTL và coi cache là tối ưu hóa có thể mất. Kết quả đúng không được phụ thuộc vào cache local tồn tại sau restart.

## 19. Khi nào lock hoặc atomic vẫn phù hợp?

Lock và atomic vẫn hữu ích cho concurrency trong một process:
- Cập nhật metric local.
- Bảo vệ cache thread-safe có giới hạn.
- Quản lý lifecycle resource.
- Đồng bộ một cấu trúc dữ liệu nội bộ.
- Đảm bảo một lần chuyển trạng thái trong một JVM.

Nhưng cần trả lời:
1. State có chỉ nằm trong một process không?
2. Worker restart có được phép làm mất state không?
3. Retry có thể lặp thao tác không?
4. Nhiều process có cùng cập nhật không?
5. Kết quả có phải độc lập với thứ tự không?
6. Có cần transaction hoặc durable consistency không?

Nếu state là nghiệp vụ phân tán, lock JVM thường không phải giải pháp phù hợp. Chọn keyed state, database transaction, compare-and-set có version, log append-only hoặc workflow/state store tùy contract.

## 20. Kiểm thử tính độc lập với lịch thực thi

Một test chạy một thread không đủ để chứng minh logic an toàn khi song song.

Các cách kiểm tra:
- Chạy với nhiều parallelism khác nhau.
- Xáo trộn thứ tự input.
- Chạy cùng input nhiều lần.
- Tạo burst để tăng concurrency.
- Inject delay khác nhau vào các nhánh độc lập.
- Retry cùng event và kiểm tra idempotency.
- Restart worker/process trong môi trường test.
- So sánh output theo key/version thay vì thứ tự ngẫu nhiên.
- Dùng property-based test cho luật aggregation.
- Kiểm tra invariant sau mọi permutation hợp lệ.

Nếu kết quả thay đổi chỉ vì thay số worker từ 1 lên 8, có thể logic đang phụ thuộc vào lịch thực thi hoặc có shared state không an toàn.

### 20.1. Không chỉ kiểm tra counter tổng

Tổng input và output bằng nhau chưa chứng minh không mất/nhân đôi event. Dùng event ID, key/version, checksum hoặc reconciliation theo partition/window để xác minh.

## 21. Quy trình sửa lỗi shared mutable state

1. **Tìm state:** biến static, singleton, field mutable, collection và callback capture.
2. **Xác định owner:** state thuộc event, key, window, worker hay toàn hệ thống?
3. **Xác định semantics:** cần tổng, latest version, ordered history hay state machine?
4. **Xác định lifecycle:** tạo, cập nhật, expire, checkpoint và restore.
5. **Tách computation:** biến logic thành pure transform khi có thể.
6. **Tạo output bất biến:** mỗi node trả kết quả thay vì sửa object chung.
7. **Chọn aggregation:** Combine/reduce nếu phép gộp có luật phù hợp.
8. **Chọn managed state:** keyed/window state nếu cần giữ trạng thái giữa event.
9. **Bảo vệ side effect:** idempotency key và transaction/durable boundary.
10. **Kiểm thử lịch:** thay parallelism, thứ tự input, delay và retry.
11. **Đo lại:** throughput, queue, contention và correctness.
12. **Loại bỏ state cũ:** chỉ sau khi mọi caller dùng contract mới.

## 22. Bài thực hành: tổng doanh thu phụ thuộc lịch worker

Một pipeline nhận PaymentEvent từ nhiều partition. Code cũ dùng static HashMap để cộng doanh thu theo storeId và một biến latestPayment để lưu payment vừa xử lý. Khi tăng worker từ 1 lên 8, tổng doanh thu đôi lúc thiếu và latestPayment khác nhau giữa các lần chạy.

Hãy trả lời:

1. Vì sao HashMap static không phải global state trong pipeline phân tán?
2. Vì sao phép cộng gán trên Long có thể mất update?
3. Nếu đổi sang ConcurrentHashMap, vấn đề nào được giải quyết và vấn đề nào còn lại?
4. Vì sao latestPayment phụ thuộc execution order?
5. Có thể biểu diễn doanh thu bằng KV<storeId, amount> và Combine.perKey thế nào?
6. Phép cộng số nguyên có điều kiện gì để kết quả merge độc lập thứ tự?
7. Nếu cần payment mới nhất theo nghiệp vụ, cần field version/timestamp nào?
8. Vì sao AtomicReference không tự giải quyết retry duplicate?
9. Khi nào dùng keyed state và khi nào dùng database transaction?
10. Test nào chứng minh kết quả không đổi khi parallelism thay đổi?

<details>
<summary>Gợi ý lời giải</summary>

HashMap static chỉ tồn tại trong một JVM/worker; các worker khác có bản sao riêng. Cập nhật HashMap đồng thời còn có thể làm mất update hoặc hỏng cấu trúc. ConcurrentHashMap cải thiện an toàn truy cập cấu trúc và các thao tác theo key, nhưng không tạo global state và không định nghĩa thứ tự nghiệp vụ. latestPayment dùng last-write-wins theo lịch callback nên không ổn định.

Đưa mỗi payment thành KV(storeId, amount) rồi dùng Combine.perKey/Sum để runtime merge partial aggregate. Phép cộng số nguyên có tính kết hợp và giao hoán trong miền không overflow; nếu overflow, cần quy tắc range/checked arithmetic. Nếu cần latest payment, dùng version hoặc sequence do nguồn cấp và chỉ cập nhật khi version mới hơn. AtomicReference chỉ đồng bộ trong process, không chống retry trên worker khác. Keyed state phù hợp state theo key/window trong stream runtime; database transaction/conditional update phù hợp khi state cần durability và chia sẻ giữa hệ thống. Test với parallelism 1/8, input permutation, duplicate, delay và retry; so sánh aggregate theo store và latest version.

</details>

### Câu hỏi tự kiểm tra

1. **Vì sao dataflow không bảo đảm thứ tự toàn cục?** Chỉ dependency mới ràng buộc thứ tự; nhánh độc lập có thể chạy theo lịch khác nhau.
2. **Race condition là gì?** Kết quả phụ thuộc cách thao tác đồng thời xen kẽ.
3. **AtomicLong giải quyết điều gì?** Atomic update trong một JVM, không tạo global distributed state.
4. **synchronized có đồng bộ nhiều worker không?** Không; lock chỉ điều phối thread chia sẻ cùng monitor trong process.
5. **ConcurrentHashMap bảo đảm gì?** An toàn cấu trúc và thao tác đồng thời theo contract, không bảo đảm semantics nghiệp vụ độc lập lịch.
6. **Pure transform có lợi gì?** Output phụ thuộc input/config rõ ràng, dễ parallelize, retry và test.
7. **Khi nào dùng Combine?** Khi aggregation có phép gộp đáp ứng điều kiện kết hợp và semantics cần thiết.
8. **Vì sao floating-point sum có thể khác?** Phép cộng số thực không hoàn toàn associative do rounding.
9. **Keyed state khác static field thế nào?** Keyed state có ownership/lifecycle theo runtime và có thể hỗ trợ checkpoint/recovery.
10. **Retry ảnh hưởng side effect ra sao?** Có thể thực hiện lặp; cần idempotency hoặc transaction phù hợp.
11. **Làm sao bảo đảm latest event?** Dùng version/sequence hoặc ordering contract, không dựa vào callback hoàn tất cuối.
12. **Test schedule independence thế nào?** Thay parallelism, permutation, delay và retry rồi so sánh kết quả theo contract.

## 23. Thuật ngữ cần nhớ

| Thuật ngữ | Ý nghĩa |
| --- | --- |
| **Shared mutable state** | Trạng thái mutable được nhiều task/thread/worker cùng truy cập |
| **Race condition** | Kết quả phụ thuộc thứ tự xen kẽ thao tác đồng thời |
| **Lost update** | Một cập nhật bị ghi đè bởi cập nhật khác |
| **Atomicity** | Thao tác được thực hiện như một đơn vị không bị xen kẽ theo contract |
| **Visibility** | Thread khác nhìn thấy thay đổi bộ nhớ theo Java Memory Model |
| **Happens-before** | Quan hệ ordering/visibility giữa các thao tác |
| **Determinism** | Cùng input và contract cho cùng kết quả bất kể lịch hợp lệ |
| **Pure function** | Hàm chỉ phụ thuộc input rõ ràng và không có side effect ẩn |
| **Immutable result** | Kết quả không bị sửa sau khi tạo |
| **Associative operation** | Phép gộp có tính kết hợp |
| **Commutative operation** | Phép gộp có tính giao hoán |
| **Keyed state** | State được sở hữu theo key trong runtime |
| **Window state** | State gắn với key và window |
| **Idempotency** | Thực hiện lặp không tạo thêm side effect sai |
| **Retry** | Thực thi lại công việc sau lỗi |
| **Execution order** | Thứ tự runtime thực sự chạy task |
| **Completion order** | Thứ tự task hoàn tất |

## 24. Kết luận

Dùng trạng thái chia sẻ làm kết quả phụ thuộc lịch thực thi là lỗi phổ biến khi chuyển từ tư duy tuần tự sang dataflow. Graph chỉ bảo đảm dependency đã khai báo; node độc lập có thể chạy song song, callback hoàn tất khác thứ tự, worker có state local riêng và retry có thể lặp side effect. Lock, volatile, atomic và concurrent collection giải quyết một phần vấn đề concurrency trong process, nhưng không tự tạo deterministic semantics hoặc distributed state.

Ưu tiên transform thuần và kết quả bất biến; dùng Combine/reduce khi phép gộp có luật phù hợp; dùng keyed/window state hoặc durable store khi nghiệp vụ cần state; gắn version/sequence khi ordering quan trọng; làm side effect idempotent. Cuối cùng, kiểm thử bằng nhiều parallelism, input order, delay và retry. Kết quả đúng phải đến từ contract dữ liệu và dependency rõ ràng, không phải từ một lịch thực thi tình cờ.
