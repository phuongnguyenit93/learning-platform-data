# Phân biệt lập trình hàm, bất đồng bộ, hướng sự kiện và reactive

Một đoạn mã có thể dùng lambda, trả về **CompletableFuture**, phát **event** và sử dụng **Publisher/Subscriber**. Điều đó dễ khiến người học nghĩ rằng *lập trình hàm (functional programming, FP)*, *lập trình bất đồng bộ (asynchronous programming)*, *kiến trúc hướng sự kiện (event-driven)* và *lập trình reactive* là bốn cách gọi khác nhau cho cùng một điều. Thực tế, chúng trả lời **những câu hỏi thiết kế khác nhau**, tuy có thể kết hợp trong cùng ứng dụng.

Ví dụ, hàm **calculateTotal(items)** có thể hoàn toàn thuần túy dù chạy trên một thread. Lệnh đọc dữ liệu từ mạng có thể bất đồng bộ dù callback sửa một biến toàn cục. Một event handler có thể được gọi đồng bộ ngay trên thread phát sự kiện. Một reactive pipeline có thể chạy đồng bộ nếu nguồn và toán tử không tạo ranh giới scheduling. Ngược lại, một hệ thống có thể kết hợp **phần lõi thuần túy**, **I/O bất đồng bộ**, **thông điệp sự kiện** và **dòng dữ liệu reactive có backpressure**.

Bài thuộc chương **Đồng thời và song song** của module **FUNCTIONAL_PROGRAMMING**, liên kết tư duy **pure function, dữ liệu bất biến, hàm bậc cao, hợp thành, lazy evaluation, Functor/Monad và quản lý tác dụng phụ** với các mô hình điều phối công việc hiện đại. Mục đích là giúp bạn gọi đúng tên khái niệm, hiểu rõ các bảo đảm thật sự và lựa chọn mô hình theo vấn đề nghiệp vụ thay vì theo cú pháp lambda.

Các ví dụ sử dụng **Java 8+** trừ phần **java.util.concurrent.Flow** và **SubmissionPublisher** cần **Java 9+**. Những đoạn ghi *phác thảo* minh họa ý tưởng kiến trúc, không phải chương trình độc lập.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt chính xác **FP**, **đồng bộ/bất đồng bộ**, **concurrency/parallelism**, **event-driven** và **reactive** theo mục tiêu của từng mô hình.
2. Giải thích vì sao **lambda không đồng nghĩa hàm thuần túy**, **Future không đồng nghĩa chạy song song**, **event không đồng nghĩa bất đồng bộ** và **reactive không đồng nghĩa chạy trên nhiều thread**.
3. Viết logic thuần túy bằng Java rồi phối hợp với **CompletableFuture** mà không giấu tác dụng phụ trong core.
4. Mô tả event producer, subscriber/handler, event payload, delivery và tác động của thứ tự, retry, duplicate.
5. Hiểu một dòng reactive có **Publisher**, **Subscriber**, **Subscription** và **backpressure**, phân biệt với **Stream** tuần tự hoặc callback push không kiểm soát tốc độ.
6. Phân tích lifecycle, thất bại, timeout, cancellation, ordering, lưu lượng và trách nhiệm quản lý tài nguyên của từng mô hình.
7. Chọn một giải pháp phù hợp cho CPU-bound, I/O-bound, tương tác người dùng, xử lý sự kiện và dòng dữ liệu nhiều phần tử.
8. Thiết kế kiểm thử tách phần logic quyết định thuần túy khỏi scheduling, event delivery và lỗi I/O.

## 1. Bốn khái niệm nằm trên các trục khác nhau

Hãy bắt đầu bằng **câu hỏi mà mỗi khái niệm trả lời**:

| Mô hình | Câu hỏi trung tâm | Đặc trưng | Không tự bảo đảm |
| --- | --- | --- | --- |
| **Functional programming** | Biểu diễn tính toán và thay đổi dữ liệu thế nào để dễ suy luận? | Pure function, bất biến, hàm bậc cao, hợp thành | Bất đồng bộ, nhiều thread, backpressure |
| **Asynchronous programming** | Làm sao không phải chờ công việc hoàn tất trên luồng gọi? | Future, callback, promise, completion, continuation | Chạy song song thật, pure function, xử lý dòng vô hạn |
| **Event-driven architecture/programming** | Thành phần nào phản ứng khi một sự kiện xảy ra? | Event producer, dispatcher/broker, consumer, handler | Bất đồng bộ, thứ tự toàn cục, exactly-once |
| **Reactive programming / streams** | Làm sao mô tả và điều phối dữ liệu/biến động theo thời gian? | Dòng giá trị, toán tử biến đổi, subscription; trong Reactive Streams có demand/backpressure | Luôn đa luồng, tự tối ưu hiệu năng, giao dịch |

### 1.1. Có thể vừa FP vừa bất đồng bộ

~~~java
import java.util.concurrent.CompletableFuture;

static int square(int n) {
    return n * n; // Pure trong phạm vi số nguyên Java.
}

CompletableFuture<Integer> future =
    CompletableFuture.supplyAsync(() -> square(7));
~~~

**square** nhận giá trị và trả giá trị, không phụ thuộc đồng hồ, mạng hay trạng thái mutable bên ngoài. **supplyAsync** mô tả **cách lên lịch** chạy phép tính. Hai thuộc tính thuộc **hai trục khác nhau**.

### 1.2. Có thể hướng sự kiện nhưng vẫn đồng bộ

~~~java
import java.util.function.Consumer;

static void emit(String event, Consumer<String> listener) {
    listener.accept(event); // Gọi ngay trong cùng call stack.
}

emit("ORDER_CREATED", name -> System.out.println(name));
~~~

Hàm **emit** gọi listener **đồng bộ**. Kiến trúc vẫn hướng sự kiện vì xử lý được kích hoạt bởi event. Sẽ là sai nếu từ chữ *event* suy ra có queue, thread nền hoặc broker.

### 1.3. Có thể reactive nhưng vẫn chạy trên một thread

Một API reactive có thể phát giá trị và gọi các toán tử đồng bộ nếu không có ranh giới scheduling. Chỉ khi có **scheduler/executor/nguồn vốn bất đồng bộ** phù hợp, một phần công việc mới được chuyển sang thread khác. **Reactive là một mô hình dòng dữ liệu và quan hệ thời gian**, không phải từ đồng nghĩa của **parallel()**.

### 1.4. Có thể bất đồng bộ nhưng callback không thuần túy

~~~java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.atomic.AtomicInteger;

AtomicInteger calls = new AtomicInteger();

CompletableFuture<Integer> answer =
    CompletableFuture.supplyAsync(() -> calls.incrementAndGet());
~~~

Callback phụ thuộc vào bộ đếm được chia sẻ; kết quả khác nhau tùy trạng thái. AtomicInteger giúp thao tác tăng đếm có tính nguyên tử theo hợp đồng của nó, **không làm callback trở thành pure function**.

### 1.5. Sơ đồ tư duy

~~~mermaid
flowchart TD
    A["Vấn đề cần giải quyết"] --> B{"Đó là vấn đề gì?"}
    B -->|"Suy luận về phép tính"| C["FP: pure + immutable + compose"]
    B -->|"Chờ I/O / tác vụ lâu"| D["Async: Future + completion"]
    B -->|"Phản ứng với sự kiện"| E["Event-driven: producer → handler"]
    B -->|"Dòng dữ liệu theo thời gian"| F["Reactive: Publisher → operators → Subscriber"]
    D --> G["Có thể kết hợp"]
    C --> G
    E --> G
    F --> G
    G --> H["Thiết kế hệ thống với ranh giới hiệu ứng rõ ràng"]
~~~

Từ đây, mỗi khi nhìn một API mới, hãy hỏi **nó diễn đạt giá trị, lịch hoàn tất, sự kiện hay dòng dữ liệu?** Trả lời câu này thường quan trọng hơn việc API dùng lambda hay fluent chaining.

## 2. Cần phân biệt thêm: đồng bộ, bất đồng bộ, đồng thời và song song

Trước khi đi sâu vào bốn mô hình, phải tách các cặp thuật ngữ rất dễ bị dùng lẫn.

### 2.1. Synchronous và asynchronous

**Đồng bộ (synchronous)**: lời gọi thường trả kết quả hoặc ném lỗi sau khi công việc của lời gọi đã hoàn tất. Luồng gọi có thể phải đợi.

**Bất đồng bộ (asynchronous)**: lời gọi trả về một cơ chế đại diện cho việc **chưa hoàn tất** (Future, completion callback, event, subscription...), rồi kết quả được báo về sau. Bên gọi có thể tiếp tục công việc khác.

~~~text
Đồng bộ:
Caller  --- gọi read() --- [đợi / xử lý] --- nhận kết quả --- tiếp tục

Bất đồng bộ:
Caller  --- bắt đầu readAsync() --- nhận Future --- tiếp tục
Worker/sự kiện                     ... hoàn tất ... → Future nhận kết quả
~~~

Nhưng **lập trình bất đồng bộ không bảo đảm mọi phép toán không bao giờ block**: gọi **future.get()** hoặc **join()** trên một Future chưa hoàn tất vẫn có thể chặn thread đang gọi.

### 2.2. Concurrency và parallelism

- **Concurrency (đồng thời)**: hệ thống quản lý nhiều công việc có khoảng thời gian tiến triển chồng lấp nhau; có thể luân phiên trên một CPU.
- **Parallelism (song song)**: nhiều công việc **thực sự đang được thực thi đồng thời**, thường trên nhiều lõi xử lý hoặc thiết bị.

~~~text
Concurrency trên một worker:
Thời gian → A A B B A B A B

Parallelism trên hai worker:
Worker 1 → A A A A A
Worker 2 → B B B B B
           cùng khoảng thời gian
~~~

Một HTTP server xử lý nhiều kết nối có thể mang tính concurrent dù handler được điều phối trên một event loop đơn. Một tác vụ nhân ma trận trên nhiều core là parallel. Một pipeline **CompletableFuture** có thể được chạy trên nhiều thread nhưng bản thân CompletableFuture không chứng minh rằng những phần việc độc lập đã thực sự chạy song song.

### 2.3. Blocking và non-blocking khác với synchronous/asynchronous

**Blocking** mô tả khả năng thread phải đợi (ví dụ đợi I/O, lock, **Future.get**). **Non-blocking** cần được đọc theo hợp đồng thuật toán/API: một API sử dụng callback có thể nhanh chóng trả quyền điều khiển, nhưng những thao tác trong callback vẫn có thể block.

~~~java
import java.util.concurrent.CompletableFuture;

CompletableFuture<String> result =
    CompletableFuture.supplyAsync(() -> "OK");

// Callback đăng ký để xử lý khi hoàn tất:
result.thenAccept(System.out::println);

// join() sẽ chờ nếu future chưa hoàn tất:
String value = result.join();
~~~

Gắn nhãn “non-blocking” cho toàn bộ chương trình chỉ vì nó dùng Future là không đủ. Cần xem **nguồn I/O, executor, callback, hàng đợi và các điểm chờ**.

### 2.4. Bảng đối chiếu nhanh

| Thuộc tính | Câu hỏi kiểm tra |
| --- | --- |
| **Pure** | Cùng đầu vào có cho cùng kết quả và không có tác dụng phụ quan sát được không? |
| **Immutable** | Dữ liệu đã công bố có thể bị sửa qua alias không? |
| **Asynchronous** | Kết quả có thể tới sau khi lời gọi khởi tạo trả về không? |
| **Concurrent** | Hệ thống có thể điều phối nhiều công việc cùng tiến triển không? |
| **Parallel** | Có hơn một tác vụ thực sự chạy cùng thời điểm không? |
| **Event-driven** | Xử lý được kích hoạt bởi thông báo về sự kiện nào? |
| **Reactive** | Dữ liệu được tổ chức thành luồng và subscription/toán tử thế nào? |
| **Backpressure** | Consumer có cơ chế thông báo khả năng nhận thêm dữ liệu không? |

**Không một dòng trong bảng tự suy ra từ dòng khác.** Đó là nguyên tắc giúp tránh tranh luận sai về tên gọi công nghệ.

## 3. Functional programming: điều quan trọng là hàm và giá trị

Trong FP, ta ưu tiên biểu diễn logic theo kiểu **giá trị vào → giá trị ra**, giảm sự phụ thuộc vào trạng thái thay đổi và tách phần tác dụng phụ khỏi phép tính dễ kiểm thử.

### 3.1. Ví dụ một hàm thuần túy

~~~java
static long payableCents(long unitPriceCents, int quantity) {
    if (unitPriceCents < 0L || quantity < 0) {
        throw new IllegalArgumentException("Giá/số lượng âm");
    }
    return Math.multiplyExact(unitPriceCents, quantity);
}

System.out.println(payableCents(1500L, 3)); // 4500
~~~

Với cùng hai tham số hợp lệ, hàm cho cùng kết quả và không thay đổi trạng thái bên ngoài. **Math.multiplyExact** còn ném lỗi khi tràn miền long, làm chính sách lỗi rõ ràng hơn việc âm thầm wraparound.

### 3.2. Phân biệt lambda với pure function

~~~java
import java.util.function.Function;

Function<Integer, Integer> pure = x -> x * 2;

int[] state = {0};
Function<Integer, Integer> impure = x -> {
    state[0] += 1;
    return x + state[0];
};
~~~

Hai đoạn đều là lambda Java. Chỉ một đoạn không phụ thuộc/trở lại trạng thái mutable bên ngoài. **Cú pháp lambda là cách truyền hành vi**, không phải chứng chỉ “đây là lập trình hàm thuần túy”.

### 3.3. Bất biến hỗ trợ các tác vụ diễn ra ở thời điểm khác nhau

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.List;

List<Long> source = new ArrayList<>(
    Arrays.asList(1000L, 2000L, 3000L)
);
List<Long> prices = Collections.unmodifiableList(
    new ArrayList<>(source)
);
~~~

Nếu nguồn và mọi phần tử thật sự bất biến, các phép tính chỉ đọc có thể dễ suy luận khi dùng nhiều thread. **Collections.unmodifiableList(source)** nếu không sao chép chỉ ngăn sửa qua view; ở đây ta tạo bản sao cấu trúc. Bản sao vẫn là *shallow copy*, nên nếu phần tử là object mutable phải xử lý thêm các alias của phần tử.

### 3.4. FP không quy định lịch thực thi

~~~java
import java.util.List;
import java.util.Arrays;
import java.util.stream.Collectors;

List<Integer> outputs = Arrays.asList(1, 2, 3)
    .stream()
    .map(x -> x * 2)
    .collect(Collectors.toList());
~~~

Đây là cách viết theo phong cách hàm nhưng hoàn toàn có thể chạy **tuần tự, đồng bộ**. Muốn thực thi song song cần một cơ chế riêng như **parallelStream** (khi phù hợp), executor hoặc cấu trúc công việc phân tán. Ngay cả khi dùng parallelStream, callback vẫn phải thỏa các yêu cầu về non-interference, statelessness và phép kết hợp.

### 3.5. FP giúp gì khi kết hợp những mô hình khác?

Hãy để:

- **Hàm thuần túy** xử lý quy tắc nghiệp vụ (tính tiền, chuẩn hóa, xác thực, chuyển trạng thái).
- **Value object bất biến** mang dữ liệu qua Future, event hoặc pipeline mà ít nguy cơ bị thay đổi sau khi phát.
- **Lớp điều phối** thực hiện HTTP, database, gửi message, scheduling và retry.

Một callback gọi từ Future/event/reactive stream **vẫn nên được suy luận như hàm đầu vào → đầu ra** nếu nó chỉ biến đổi dữ liệu, nhưng phần kiểm soát I/O và thời gian ở ngoài phải có hợp đồng riêng.

## 4. Asynchronous programming: điều phối kết quả chưa hoàn tất

Khi thao tác đọc database, gọi API hoặc chờ thiết bị, vấn đề chính thường không phải “tính một giá trị như thế nào” mà là **“làm gì trong khi công việc chưa hoàn thành, và tiếp tục xử lý khi có kết quả ra sao?”**

### 4.1. Future: đại diện cho kết quả sẽ có sau

~~~java
import java.util.concurrent.CompletableFuture;

CompletableFuture<String> profileFuture =
    CompletableFuture.supplyAsync(() -> loadProfile("U-42"));

// Giả định loadProfile(String) là phương thức do ứng dụng cung cấp.
// Nó có thể gọi I/O đồng bộ bên trong task nền.
~~~

**CompletableFuture<String>** là một object đại diện cho **một lần hoàn tất**: thành công với String, hoặc thất bại bằng lỗi. Nó **không phải** một luồng nhiều phần tử như một Publisher, và bản thân nó không lưu lịch sử mọi thay đổi tương lai của profile.

**supplyAsync** không có executor tường minh thường dùng **ForkJoinPool.commonPool** theo quy tắc API, với cơ chế dự phòng khi common pool có độ song song không đủ. Không nên mặc định rằng đây luôn là lựa chọn tối ưu cho **blocking I/O**; một executor có giới hạn/giám sát rõ thường dễ điều phối hơn trong ứng dụng.

### 4.2. thenApply: biến đổi một kết quả đã có

~~~java
import java.util.concurrent.CompletableFuture;

CompletableFuture<Integer> lengthFuture =
    CompletableFuture.completedFuture("Alice")
        .thenApply(String::length);

System.out.println(lengthFuture.join()); // 5
~~~

**thenApply** nhận **T → R**, tương tự **map** bên trong ngữ cảnh Future: khi stage trước hoàn tất thành công, nó áp dụng phép biến đổi cho giá trị.

~~~text
CompletableFuture<String>
        |
        | thenApply(String::length)
        v
CompletableFuture<Integer>
~~~

Đoạn này có thể chạy ngay trên thread gọi vì future đã hoàn tất. **Việc dùng thenApply không đồng nghĩa tự sinh thread mới.** Callback của các phương thức *không mang hậu tố Async* có thể được thực thi bởi thread hoàn tất stage hoặc thread khác đang gọi phương thức completion; không nên đặt logic phụ thuộc danh tính thread vào chúng.

### 4.3. thenCompose: nối một thao tác trả Future khác

Giả sử phải đọc account từ ID người dùng rồi đọc lịch sử từ account ấy:

~~~java
import java.util.concurrent.CompletableFuture;

static CompletableFuture<String> loadAccountId(String userId) {
    return CompletableFuture.completedFuture("ACC-" + userId);
}

static CompletableFuture<Integer> loadTransactionCount(String accountId) {
    return CompletableFuture.completedFuture(accountId.length());
}

CompletableFuture<Integer> count =
    loadAccountId("U-42")
        .thenCompose(Example::loadTransactionCount);
~~~

Ví dụ giả định hai phương thức static trên nằm trong class **Example**. Chúng mô phỏng API trả Future; bản mô phỏng dùng completedFuture nên không chứng minh có I/O hoặc parallelism thật.

Về kiểu:

~~~text
thenApply(f: T -> R):
  CompletableFuture<T> -> CompletableFuture<R>

thenCompose(f: T -> CompletableFuture<R>):
  CompletableFuture<T> -> CompletableFuture<R>

Nếu dùng thenApply với hàm trả Future:
  CompletableFuture<CompletableFuture<R>>
~~~

**thenCompose** làm phẳng một tầng Future, tương tự **flatMap/bind** với cấu trúc ngữ cảnh. Đây là điểm giao giữa **hợp thành hàm** và **async**, không phải bằng chứng rằng mọi Future API đều có đầy đủ tính chất Monad trong mọi tình huống tác dụng phụ/cancellation.

### 4.4. thenCombine: phối hợp hai kết quả độc lập

~~~java
import java.util.concurrent.CompletableFuture;

CompletableFuture<Integer> price =
    CompletableFuture.supplyAsync(() -> 120);

CompletableFuture<Integer> shipping =
    CompletableFuture.supplyAsync(() -> 30);

CompletableFuture<Integer> total =
    price.thenCombine(shipping, Integer::sum);

System.out.println(total.join()); // 150
~~~

Hai task **có thể** tiến triển chồng lấp nhau nếu executor có năng lực, nhưng một lần chạy không bảo đảm chúng thật sự chiếm hai CPU core tại cùng thời điểm. **thenCombine** mô tả phụ thuộc kết quả: chỉ tính tổng khi cả hai stage cần thiết hoàn tất thành công.

### 4.5. thenApplyAsync khác thenApply ở chính sách scheduling

~~~java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

ExecutorService executor = Executors.newFixedThreadPool(2);
try {
    CompletableFuture<String> result =
        CompletableFuture.supplyAsync(() -> "hello", executor)
            .thenApplyAsync(String::toUpperCase, executor);

    System.out.println(result.join()); // HELLO
} finally {
    executor.shutdown();
}
~~~

**thenApplyAsync** yêu cầu action được lên lịch thực thi bất đồng bộ theo executor cung cấp. **thenApply** không tạo một ranh giới async mặc định. Tuy nhiên, một executor quá nhỏ cùng các tác vụ tự **chờ lẫn nhau** vẫn có nguy cơ nghẽn hoặc deadlock; tách thread không tự khắc phục điều phối sai.

### 4.6. Lỗi và timeout là một phần hợp đồng

~~~java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.TimeUnit;

CompletableFuture<Integer> response =
    CompletableFuture.supplyAsync(() -> {
        throw new IllegalStateException("Gateway lỗi");
    });

int fallback = response
    .exceptionally(error -> 0)
    .join();

System.out.println(fallback); // 0
~~~

Chọn fallback 0 trong ví dụ **chỉ hợp lệ nếu nghiệp vụ thực sự chấp nhận 0 khi lỗi**. Không được biến mất lỗi thanh toán hay lỗi tính tiền thành 0 một cách tùy tiện. Các phương thức **exceptionally**, **handle** và **whenComplete** có ý nghĩa khác nhau: phục hồi giá trị, xử lý cả hai nhánh hoặc quan sát trạng thái hoàn tất.

Trên Java 8 có thể đặt giới hạn chờ ở bên gọi:

~~~java
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

try {
    Integer value = response.get(2, TimeUnit.SECONDS);
} catch (TimeoutException ex) {
    // Bên gọi thôi chờ; công việc nguồn có thể vẫn đang chạy.
}
~~~

**Timeout của get** chỉ giới hạn thời gian bên gọi chờ; nó **không tự hủy công việc bên dưới**. Java 9+ có những helper như **orTimeout/completeOnTimeout**, nhưng vẫn phải xem cơ chế hủy/cleanup của tác vụ nguồn theo thư viện cụ thể.

### 4.7. Cancellation không mặc định lan qua toàn bộ chuỗi

~~~java
import java.util.concurrent.CompletableFuture;

CompletableFuture<String> source =
    new CompletableFuture<>();

CompletableFuture<Integer> derived =
    source.thenApply(String::length);

derived.cancel(true);
// Không được mặc định điều này đã dừng nguồn I/O
// hoặc ngắt một thread đang thực thi source.
~~~

Trong CompletableFuture, cancellation có ngữ nghĩa **hoàn tất Future bằng trạng thái hủy**; việc truyền tham số mayInterruptIfRunning không bảo đảm có thread bị ngắt trong cơ chế CompletableFuture. Với một request mạng, job hoặc database query thật, cần API hủy **riêng của tài nguyên bên dưới** và quy tắc propagating cancellation chủ động.

**Kết luận:** async giải bài toán **lịch hoàn tất và phối hợp kết quả**. Nó không thay thế mô hình domain, không tự cho backpressure một dòng nhiều phần tử và không làm tác dụng phụ trở thành thuần túy.

## 5. Event-driven: một hành động được kích hoạt bởi sự kiện

Trong mô hình hướng sự kiện, thành phần **producer** phát tín hiệu “điều gì đó đã xảy ra”, còn **handler/consumer** phản ứng theo trách nhiệm của mình. Producer có thể không cần biết chi tiết ai xử lý event.

~~~mermaid
flowchart LR
    A["Order service"] -->|"OrderPlaced"| B["Dispatcher / Broker"]
    B --> C["Email handler"]
    B --> D["Inventory handler"]
    B --> E["Analytics handler"]
~~~

### 5.1. Event là một thông điệp về sự kiện, không chỉ một lời gọi hàm

Một event tốt thường có:

- **Loại sự kiện**: ví dụ OrderPlaced.
- **ID/khóa domain**: orderId, aggregateId; giúp xác định tác động.
- **Payload**: dữ liệu cần thiết để phản ứng, lý tưởng là snapshot bất biến.
- **Metadata**: eventId, thời điểm phát sinh, schemaVersion, correlationId khi cần.

~~~java
import java.time.Instant;
import java.util.Objects;

final class OrderPlaced {
    final String eventId;
    final String orderId;
    final long totalCents;
    final Instant occurredAt;

    OrderPlaced(String eventId, String orderId,
                long totalCents, Instant occurredAt) {
        this.eventId = Objects.requireNonNull(eventId);
        this.orderId = Objects.requireNonNull(orderId);
        this.totalCents = totalCents;
        this.occurredAt = Objects.requireNonNull(occurredAt);
    }
}
~~~

**Instant** và String là bất biến; event này có các field final. Constructor vẫn có thể cần kiểm tra domain như total không âm hoặc tính duy nhất eventId tùy ứng dụng. Việc có field final không tự bảo đảm một hệ thống broker cung cấp delivery chính xác.

### 5.2. Event dispatcher đồng bộ tối giản

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.function.Consumer;

final class EventBus<T> {
    private final List<Consumer<? super T>> listeners =
        new ArrayList<>();

    void subscribe(Consumer<? super T> listener) {
        listeners.add(listener);
    }

    void publish(T event) {
        for (Consumer<? super T> listener : listeners) {
            listener.accept(event);
        }
    }
}

EventBus<String> events = new EventBus<>();
events.subscribe(e -> System.out.println("Logging " + e));
events.subscribe(e -> System.out.println("Notify " + e));

events.publish("ORDER_PLACED");
~~~

Đây là **event-driven đồng bộ**: **publish** gọi handler ngay trên thread gọi và chỉ trả về sau khi handlers hoàn tất (hoặc khi một handler ném lỗi). Implementation tối giản **không an toàn khi subscribe/publish đồng thời** và không cô lập lỗi: nếu handler đầu ném exception, các handler tiếp theo có thể không được gọi. Những đặc tính đó cần được thiết kế riêng.

### 5.3. Dùng executor để dispatch bất đồng bộ

~~~java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

ExecutorService executor = Executors.newFixedThreadPool(2);

// Phác thảo: một handler chạy thành task riêng:
executor.execute(() -> processOrderPlaced(event));

// Ứng dụng quản lý vòng đời executor, shutdown,
// xử lý lỗi, hàng đợi và giới hạn tải.
~~~

Đưa một handler vào executor làm việc **dispatch** có thể trở thành async. Nhưng event-driven **vốn không đòi hỏi async**, và **async không có nghĩa đã có event bus**.

### 5.4. Event-driven không đồng nghĩa có broker

Event có thể đến từ:

1. **UI event loop**: click, nhập liệu, timer.
2. **In-process dispatcher**: listener/observer trong một ứng dụng.
3. **Message broker**: message được trao đổi qua network/hàng đợi giữa dịch vụ.
4. **Domain event**: quyết định nghiệp vụ tạo event, có thể lưu/phát sau khi transaction hoàn tất.

Các cơ chế ấy có **hợp đồng khác nhau** về độ bền, delivery, ordering, retry và transaction. Không gộp chúng thành một khái niệm “listener sẽ tự chạy ở nền”.

### 5.5. Delivery, duplicate, ordering và idempotency

Khi producer và consumer nằm trên những tiến trình khác nhau, cần xem:

| Vấn đề | Câu hỏi cần trả lời |
| --- | --- |
| **Delivery** | Broker có thể mất hoặc gửi lại message không? Có acknowledgement không? |
| **Ordering** | Thứ tự được đảm bảo trong một partition, một key, hay không có thứ tự? |
| **Duplicate** | EventId có được lưu để xử lý lặp an toàn không? |
| **Retry** | Khi handler lỗi, retry bao nhiêu lần, có backoff/dead-letter không? |
| **Transaction** | Ghi DB và phát event có nguy cơ lệch nhau không? |
| **Schema** | Phiên bản event có tương thích với consumer cũ không? |
| **Observability** | Theo dõi lỗi, độ trễ và mối quan hệ request-event thế nào? |

Không có thư viện event-driven chung nào tự hứa **exactly-once end-to-end effect** cho mọi database/API bên ngoài. Thực tế thường cần **idempotent handler, outbox/inbox, khóa xử lý, transaction hoặc deduplication** theo hệ thống.

### 5.6. Event-driven không nhất thiết là event sourcing

**Event-driven** chỉ nói thành phần phản ứng với sự kiện. **Event sourcing** là một cách lưu **chuỗi event làm nguồn sự thật** để tái tạo trạng thái aggregate. Một ứng dụng phát OrderPlaced nhưng vẫn lưu Order state trong database **không tự động là event-sourced system**.

### 5.7. Giá trị bất biến hữu ích cho event payload

Nếu producer phát một đối tượng mutable rồi tiếp tục sửa nó, in-process listener đọc sau có thể quan sát payload đã khác thời điểm phát. Snapshot bất biến hoặc defensive copy giúp event thể hiện **điều đã xảy ra** ổn định. Trong broker phân tán, serialization thường tạo bản sao dữ liệu; vẫn phải định nghĩa schema và domain invariant, không dựa vào điều đó để chứng minh thread safety của code bên producer.

## 6. Reactive programming: mô hình hóa sự thay đổi thành luồng

**Reactive programming** thường mô tả quan hệ giữa **nguồn dữ liệu có thể phát nhiều giá trị theo thời gian**, các toán tử chuyển đổi luồng và nơi tiêu thụ kết quả. Thay vì tự viết một handler rời rạc cho mỗi tình huống, chương trình có thể mô tả một pipeline:

~~~text
Nguồn giá trị theo thời gian
   |
   | map: chuyển đổi mỗi giá trị
   v
Dòng kết quả
   |
   | filter: chỉ giữ giá trị hợp lệ
   v
Dòng đã lọc
   |
   | subscribe: tiêu thụ giá trị / lỗi / hoàn tất
   v
Subscriber
~~~

Ở mức **reactive programming nói chung**, các hệ sinh thái có nhiều biến thể: functional reactive programming (FRP), Observable, stream composition và các mô hình signal cập nhật. **Không phải mọi API được gọi là reactive đều có backpressure theo giao thức Reactive Streams**.

### 6.1. Reactive Streams là một hợp đồng cụ thể

Trong **Reactive Streams**, các thành phần chính gồm:

- **Publisher<T>**: nguồn phát 0, 1 hoặc nhiều giá trị kiểu T.
- **Subscriber<T>**: bên nhận thông báo subscription, dữ liệu, lỗi và hoàn tất.
- **Subscription**: quan hệ giữa Publisher và Subscriber; cung cấp **request(n)** để khai báo nhu cầu và **cancel()** để ngừng nhận.
- **Processor<T,R>** (khi cần): vừa là Subscriber<T>, vừa là Publisher<R>, có thể đóng vai trò toán tử trong pipeline.

Java 9+ có các giao diện tương ứng trong **java.util.concurrent.Flow**, dựa trên mô hình Reactive Streams:

~~~java
import java.util.concurrent.Flow;

Flow.Publisher<Integer> publisher;
Flow.Subscriber<Integer> subscriber;
Flow.Subscription subscription;
Flow.Processor<Integer, String> processor;
~~~

Đây chỉ là **các khai báo minh họa kiểu**, chưa khởi tạo đối tượng. **Flow** định nghĩa protocol; nó **không tự cung cấp một DSL đầy đủ kiểu map/filter/flatMap như thư viện Reactor/RxJava**, và không tự chọn một scheduler cho mọi publisher.

### 6.2. Tín hiệu dữ liệu, lỗi và hoàn tất

~~~text
Publisher                         Subscriber
    |                                 |
    | --- onSubscribe(subscription) ->|
    |                                 |
    |<------ request(2) --------------|
    |                                 |
    |------------ onNext(A) --------->|
    |------------ onNext(B) --------->|
    |                                 |
    |<------ request(1) --------------|
    |------------ onNext(C) --------->|
    |                                 |
    |---------- onComplete() -------->|  (hoặc onError)
~~~

Đây là một đường đi minh họa **một subscription thành công**. Giao thức quy định **onSubscribe** mở đầu; các tín hiệu onNext chịu giới hạn nhu cầu; onError/onComplete là tín hiệu terminal và không có onNext sau terminal hợp lệ. Lỗi được thông báo **trên kênh terminal**, không phải một giá trị T bình thường (trừ khi ứng dụng cố ý biểu diễn lỗi bằng kiểu Result trong dòng dữ liệu).

Các tín hiệu đối với một Subscriber cần được **tuần tự hóa theo hợp đồng**, nhưng không vì thế suy ra toàn bộ hệ thống có một thread duy nhất hoặc nhiều subscriber nhìn thấy một lịch giống nhau.

### 6.3. Backpressure: người tiêu thụ khai báo nhu cầu

Giả sử producer có thể phát 100.000 sự kiện/giây nhưng consumer chỉ xử lý được 1.000 sự kiện/giây. Nếu producer cứ push vào danh sách không giới hạn, bộ nhớ có thể tăng liên tục.

**Backpressure** đưa ra một cơ chế phối hợp theo nhu cầu:

~~~text
Consumer ---- request(10) ----> Publisher
         <--- tối đa 10 onNext ---
Consumer xử lý rồi mới request thêm
~~~

**request(n)** khai báo **nhu cầu cộng dồn** cho subscription; thông thường n phải dương. Publisher tuân thủ hợp đồng không phát **onNext vượt quá nhu cầu còn lại**. Điều này **không tự chứng minh nguồn vật lý đã giảm tốc**: một nguồn nóng bên ngoài có thể vẫn tạo dữ liệu và implementation phải quyết định **buffer, drop, fail, block, hoặc điều khiển upstream** theo chính sách.

### 6.4. Backpressure khác “chạy nhanh hơn”

Backpressure chủ yếu là **điều phối tốc độ và mức dữ liệu đang chờ**, không phải một phép tối ưu làm tăng năng lực xử lý CPU của consumer.

~~~text
Incoming: 10.000 event/giây
Consumer: 1.000 event/giây

Không backpressure + hàng đợi vô hạn:
  tồn đọng tăng dần

Có demand / buffer bounded / admission policy:
  tốc độ phát đến consumer bị giới hạn theo chính sách

Nếu upstream vật lý không thể chậm lại:
  phải quyết định drop / lưu bền / spill / fail / scale
~~~

Muốn thiết kế đúng, cần trả lời **điều gì xảy ra khi tải kéo dài vượt năng lực**, không chỉ xem có phương thức request(n) là đủ.

### 6.5. Reactive không mặc định bất đồng bộ hoặc parallel

Một Publisher có thể phát dữ liệu ngay khi subscribe/request theo cách **đồng bộ**; một implementation khác lên lịch trên executor. Các toán tử map/filter trong thư viện reactive thường chỉ là phép biến đổi logic; muốn chuyển scheduler phải sử dụng API scheduling thích hợp của thư viện đó.

**Không có quan hệ kéo theo**:

~~~text
reactive => parallel      SAI
reactive => non-blocking  Không tự suy ra nếu callback block
reactive => pure          SAI
reactive => backpressure  Chỉ đúng với các giao thức hỗ trợ,
                          không đúng với mọi API mang nhãn reactive
~~~

### 6.6. Hot và cold source

Một phân biệt thường gặp trong thư viện reactive:

- **Cold source**: mỗi subscription thường kích hoạt một luồng phát/nguồn tính toán riêng; ví dụ chạy lại một truy vấn khi subscribe, tùy implementation.
- **Hot source**: có thể phát dữ liệu độc lập với việc từng subscriber có bắt đầu lắng nghe hay chưa; ví dụ live sensor, shared message feed.

**Không có quy tắc mọi Publisher đều cold hoặc mọi event bus đều hot theo cùng một nghĩa**. Cần đọc tài liệu operator/source cụ thể, đặc biệt khi nhiều subscriber, replay, caching hoặc lỡ sự kiện là vấn đề nghiệp vụ.

### 6.7. Subscription có vòng đời và tài nguyên

Một reactive consumer cần xác định **khi nào đăng ký**, **khi nào hủy**, **khi nào nguồn đóng**, và **điều gì xảy ra khi lỗi**. Với subscription dài hạn như WebSocket, notification hoặc stream từ broker, quên hủy có thể gây giữ tài nguyên, nhận dữ liệu dư, trùng listener hoặc rò rỉ.

**cancel()** yêu cầu hủy subscription; đó không phải bảo đảm rollback cho các hành động đã chạy hay tự động hủy mọi công việc I/O ở tầng sâu. Phải xem hợp đồng cancellation của nguồn cụ thể.

## 7. Java 9+ với Flow: một Publisher có demand thật

**SubmissionPublisher** là implementation có sẵn trong JDK để minh họa cơ chế Publisher. Nó cho phép submit các phần tử, dispatch thông báo qua executor và duy trì bộ đệm theo subscriber.

### 7.1. Ví dụ đầy đủ: yêu cầu từng phần tử

Đặt đoạn sau trong file **FlowDemandDemo.java**, dùng **Java 9+**:

~~~java
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.Flow;
import java.util.concurrent.SubmissionPublisher;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicReference;

public final class FlowDemandDemo {
    public static void main(String[] args) throws Exception {
        final CountDownLatch finished = new CountDownLatch(1);
        final AtomicReference<Throwable> failure =
            new AtomicReference<>();
        final List<Integer> received = new ArrayList<>();

        Flow.Subscriber<Integer> subscriber =
            new Flow.Subscriber<Integer>() {
                private Flow.Subscription subscription;

                @Override
                public void onSubscribe(Flow.Subscription s) {
                    this.subscription = s;
                    s.request(1); // Yêu cầu đúng một phần tử.
                }

                @Override
                public void onNext(Integer item) {
                    received.add(item * 2);
                    subscription.request(1); // Xử lý xong mới yêu cầu thêm.
                }

                @Override
                public void onError(Throwable error) {
                    failure.set(error);
                    finished.countDown();
                }

                @Override
                public void onComplete() {
                    finished.countDown();
                }
            };

        try (SubmissionPublisher<Integer> publisher =
                 new SubmissionPublisher<Integer>()) {
            publisher.subscribe(subscriber);
            publisher.submit(1);
            publisher.submit(2);
            publisher.submit(3);
        } // close() báo hoàn tất sau khi các tín hiệu đến hạn được xử lý.

        if (!finished.await(5, TimeUnit.SECONDS)) {
            throw new AssertionError("Subscriber không hoàn tất");
        }
        if (failure.get() != null) {
            throw new AssertionError("Publisher thất bại", failure.get());
        }
        if (!received.equals(Arrays.asList(2, 4, 6))) {
            throw new AssertionError("Dữ liệu sai: " + received);
        }

        System.out.println(received); // [2, 4, 6]
    }
}
~~~

**Chú ý về phiên bản:** Flow và SubmissionPublisher có từ **Java 9**; cú pháp try-with-resources dùng SubmissionPublisher là hợp lệ vì class này triển khai AutoCloseable. CountDownLatch giúp main không kiểm tra received trước khi subscriber nhận xong; các callback của cùng subscription phải được tuần tự hóa theo hợp đồng.

### 7.2. Điều gì ở ví dụ là reactive, điều gì là FP?

- **Flow.Subscription.request(1)** minh họa demand/backpressure.
- **SubmissionPublisher** quản lý việc phát và dispatch sự kiện.
- Phép tính **item * 2** là một phép biến đổi thuần túy khi xét riêng giá trị; nhưng **onNext** còn ghi vào List received và yêu cầu thêm phần tử, vì vậy toàn bộ onNext **có tác dụng phụ**.
- **CountDownLatch** dùng để kiểm soát lifecycle của bài demo, không phải API reactive tự động đợi.
- Nhân đôi trong Subscriber làm rõ hợp đồng, **không biến Java Flow thành thư viện có operator map built-in**.

### 7.3. Giới hạn của SubmissionPublisher

**SubmissionPublisher** dùng một bộ đệm cho mỗi subscriber và có thể dùng executor để dispatch. Với phương thức **submit**, nếu subscriber chậm và buffer không còn chỗ, lời gọi submit **có thể block** cho tới khi đủ chỗ theo hợp đồng. Một số overload **offer** cho phép chính sách xử lý khi không thể thêm đúng hạn, nhưng không mặc định bảo đảm lưu bền hoặc giao đủ mọi dữ liệu.

Vì vậy, dùng SubmissionPublisher không chứng minh mọi nguồn phía trên là non-blocking. Nếu publisher lấy dữ liệu từ database hoặc message broker, cần cấu hình thêm **tốc độ nạp, queue capacity, overflow policy, retry và tài nguyên**.

### 7.4. Giới hạn của một pipeline Flow thuần JDK

Java **Stream<T>** và **Flow.Publisher<T>** có giao thức khác nhau:

| Thuộc tính | Stream<T> | Flow.Publisher<T> |
| --- | --- | --- |
| Giao thức | Duyệt/terminal operation, thường pull | Subscribe + signal + demand |
| Số lượng | Có thể hữu hạn/vô hạn; xử lý khi terminal | Có thể phát giá trị theo thời gian |
| Backpressure | Không có Subscription.request(n) | Có request(n) trên mỗi subscription |
| Lifecycle | Stream dùng một lần; terminal/close với nguồn cần đóng | Subscribe, cancel, onComplete/onError |
| Scheduling | Sequential/parallel theo Stream | Tùy Publisher/Processor/executor |
| Toán tử map/filter | Có sẵn trong Stream API | Flow là protocol, tự implementation hoặc thư viện cung cấp |

Không thể thay đối tượng Stream thành Publisher chỉ bằng cast. Nếu cần chuyển đổi, phải dùng adapter quản lý **subscription, demand, lỗi, tài nguyên và thời điểm phát** đúng hợp đồng.

### 7.5. Flow không tự tương đương với React/Web UI

Trong frontend, thuật ngữ “reactive UI” có thể chỉ cơ chế **phụ thuộc trạng thái → tính lại giao diện**. Trong Java, “Reactive Streams” thường chỉ hợp đồng Publisher/Subscriber/backpressure. Chúng có họ hàng ở tư duy **phản ứng trước thay đổi**, nhưng chi tiết scheduling, demand và lifecycle **không nhất thiết giống nhau**.

## 8. Cùng một nghiệp vụ nhìn qua bốn mô hình

Giả sử hệ thống cần tính giá đơn hàng, cập nhật một giao diện và gửi tín hiệu cho bộ phận vận hành. Hãy dùng **cùng một quy tắc nghiệp vụ** để thấy mỗi mô hình bổ sung điều gì.

### 8.1. Bước lõi FP: tính giá không I/O

~~~java
final class OrderInput {
    final String orderId;
    final long unitPriceCents;
    final int quantity;

    OrderInput(String orderId, long unitPriceCents, int quantity) {
        if (orderId == null || orderId.isEmpty() ||
            unitPriceCents < 0L || quantity < 0) {
            throw new IllegalArgumentException("Đơn không hợp lệ");
        }
        this.orderId = orderId;
        this.unitPriceCents = unitPriceCents;
        this.quantity = quantity;
    }
}

static long totalCents(OrderInput order) {
    return Math.multiplyExact(order.unitPriceCents, order.quantity);
}
~~~

Đây là **phép tính giá trị**. Chưa có Promise, thread, listener hay Publisher. Nếu input không đổi, kết quả không đổi; bất kỳ logic I/O nào cần nằm ngoài hàm này.

### 8.2. Bước async: kết quả đến sau thao tác tải đơn

~~~java
import java.util.concurrent.CompletableFuture;

// Phác thảo: fetchOrderAsync do tầng I/O cung cấp.
CompletableFuture<Long> totalFuture =
    fetchOrderAsync("O-42").thenApply(Models::totalCents);
~~~

Đoạn này giả định phương thức **totalCents** nằm trong class **Models** và **fetchOrderAsync** trả CompletableFuture<OrderInput>. **thenApply** giữ phần logic tính toán; Future mô tả **khi nào kết quả sẽ có**. Nó không tự tạo luồng sự kiện gồm nhiều cập nhật giá.

### 8.3. Bước event-driven: thông báo khi đơn được duyệt

~~~java
// Phác thảo:
//
// OrderQuoted event = new OrderQuoted(orderId, total);
// eventDispatcher.publish(event);
//
// Handler 1: hiển thị trên UI.
// Handler 2: ghi log audit.
// Handler 3: gửi thông báo.
~~~

Event cho phép các thành phần **phản ứng khi có kết quả hoặc trạng thái mới**. Nếu dispatcher là đồng bộ, các handler vẫn chạy trong lời gọi publish. Nếu dùng broker, event có thể tới muộn, lặp lại hoặc sai thứ tự tùy hợp đồng.

### 8.4. Bước reactive: dòng nhiều cập nhật

~~~text
OrderUpdate Publisher
     |
     | map: tính lại tổng giá từ mỗi OrderInput
     v
PriceUpdate Publisher
     |
     | filter: chỉ giữ những đơn cần cảnh báo
     v
Alert Publisher
     |
     | Subscription.request(n)
     v
Alert Subscriber
~~~

Ở đây yêu cầu không còn là **một lần** nhận kết quả, mà là **nhiều sự kiện cập nhật theo thời gian**, cần quản lý subscription, demand, lỗi và đời sống kết nối. Thư viện reactive có thể cung cấp các toán tử map/filter cho dòng, nhưng Flow JDK chỉ cung cấp protocol và một số implementation cơ bản.

### 8.5. Một ứng dụng có thể dùng cả bốn

~~~mermaid
flowchart LR
    A["Request HTTP"] --> B["Async I/O: đọc Order"]
    B --> C["Pure function: tính tiền"]
    C --> D["Async persistence: ghi bản cập nhật"]
    D --> E["Event: OrderQuoted"]
    E --> F["Reactive Publisher: nhiều bản cập nhật"]
    F -->|"demand"| G["Subscriber UI/analytics"]
~~~

**Vấn đề phải tách biệt**: tính tiền cần đúng domain; đọc/ghi I/O cần lịch hoàn tất, timeout, transaction; event cần policy delivery; luồng reactive cần chính sách demand/backpressure. Kết hợp các mô hình **không khiến ranh giới trách nhiệm biến mất**.

## 9. Chương trình Java 8 hoàn chỉnh: FP + async + event-driven

Đoạn dưới minh họa **một phép tính pure**, **một stage bất đồng bộ** và **một event bus đồng bộ**. Lưu nội dung vào file **ModelsDemo.java**, biên dịch trên Java 8+.

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.Consumer;

public final class ModelsDemo {
    static final class OrderInput {
        final String id;
        final long unitPriceCents;
        final int quantity;

        OrderInput(String id, long unitPriceCents, int quantity) {
            this.id = Objects.requireNonNull(id, "id");
            if (id.trim().isEmpty() ||
                unitPriceCents < 0L || quantity < 0) {
                throw new IllegalArgumentException("Order sai");
            }
            this.unitPriceCents = unitPriceCents;
            this.quantity = quantity;
        }
    }

    static final class Quote {
        final String id;
        final long totalCents;

        Quote(String id, long totalCents) {
            this.id = id;
            this.totalCents = totalCents;
        }
    }

    static final class EventBus<T> {
        private final List<Consumer<? super T>> listeners =
            new ArrayList<>();

        void subscribe(Consumer<? super T> listener) {
            listeners.add(Objects.requireNonNull(listener));
        }

        void publish(T event) {
            for (Consumer<? super T> listener : listeners) {
                listener.accept(event);
            }
        }
    }

    // Phép tính domain: không đọc mạng, đồng hồ hay trạng thái ngoài.
    static Quote calculate(OrderInput input) {
        long total = Math.multiplyExact(
            input.unitPriceCents, input.quantity
        );
        return new Quote(input.id, total);
    }

    // Dữ liệu mẫu: chạy trong executor để minh họa ranh giới async.
    static OrderInput loadOrder(String id) {
        return new OrderInput(id, 1_500L, 3);
    }

    public static void main(String[] args) {
        ExecutorService executor = Executors.newFixedThreadPool(2);
        try {
            EventBus<Quote> bus = new EventBus<>();
            AtomicInteger handled = new AtomicInteger();

            bus.subscribe(q -> {
                System.out.println(
                    "Event quote: " + q.id + ", " + q.totalCents
                );
                handled.incrementAndGet();
            });

            CompletableFuture<Void> complete =
                CompletableFuture
                    .supplyAsync(
                        () -> loadOrder("O-42"),
                        executor
                    )
                    .thenApply(ModelsDemo::calculate)
                    .thenAccept(bus::publish);

            complete.join(); // Chờ toàn bộ chuỗi, kể cả publish.

            if (handled.get() != 1) {
                throw new AssertionError("Sai số event");
            }

            Quote first = calculate(
                new OrderInput("O-42", 1_500L, 3)
            );
            Quote second = calculate(
                new OrderInput("O-42", 1_500L, 3)
            );
            if (first.totalCents != 4_500L ||
                first.totalCents != second.totalCents) {
                throw new AssertionError("Pure core sai");
            }

            System.out.println("PASS");
        } finally {
            executor.shutdown();
        }
    }
}
~~~

### 9.1. Ranh giới quan trọng

- **calculate** là core: nhận OrderInput bất biến trong phạm vi ví dụ, trả Quote mới, không I/O.
- **supplyAsync** là scheduling: đưa phép tải dữ liệu mẫu vào executor. Trong code thật, loadOrder có thể là blocking I/O; executor cần sizing và giám sát.
- **thenApply** diễn đạt phép biến đổi sau hoàn tất, không tự yêu cầu một thread riêng.
- **thenAccept(bus::publish)** là hiệu ứng: gọi event dispatcher đồng bộ từ continuation.
- **complete.join()** nằm ở ranh giới demo, đợi cả việc dispatch; không nên rải join vào callback của một event loop hoặc executor quá nhỏ.
- **AtomicInteger** ở đây chỉ phục vụ quan sát/test số event được xử lý, không phải nội dung tính toán của pure core.

### 9.2. Vì sao event bus này không phải reactive stream?

EventBus không có **request(n)**, **cancel()**, **onComplete/onError** hoặc chính sách backpressure cho subscriber. Nếu producer phát nhanh hơn consumer, đoạn synchronous bus sẽ bị chậm theo handler; chuyển sang executor không giải quyết được bài toán **hàng đợi có giới hạn** nếu không thêm policy.

Nó cũng không phải hệ thống message broker bền vững: không có persistence, ack, retry hay duplicate handling. Đây là ví dụ **event-driven trong tiến trình** để phân biệt khái niệm.

### 9.3. Nếu cần liên tục phát bản cập nhật

Hệ thống cần **đăng ký dài hạn và backpressure** có thể bổ sung một Flow.Publisher hoặc thư viện Reactive Streams. Lúc ấy phải xác định việc adapter **chuyển event vào Publisher** xử lý overflow thế nào, và liệu subscriber mới có thấy các event đã phát trước khi đăng ký hay không.

**Bài học:** cùng một hàm calculate có thể sử dụng trong hàm đồng bộ, stage Future, event handler hoặc reactive operator. **Bản thân hàm tính toán không quyết định mô hình điều phối.**

## 10. Chọn mô hình theo bài toán

### 10.1. Chỉ cần tính toán trên dữ liệu đã có

Ưu tiên **pure function + collection/Stream API** nếu:

- Toàn bộ dữ liệu đã nằm trong bộ nhớ.
- Đầu ra được xác định bởi đầu vào.
- Không cần chờ I/O hay đăng ký luồng cập nhật dài hạn.

~~~java
long total = prices.stream()
    .mapToLong(Long::longValue)
    .sum();
~~~

Nếu cần parallel CPU, đánh giá nguồn có thể phân chia, callback stateless, reduction có identity/associativity và hiệu năng thực tế. **Bật parallel không thay đổi bản chất của phép tính FP**.

### 10.2. Một I/O request có kết quả duy nhất

**CompletableFuture** hoặc API async tương đương thường phù hợp khi:

- Gửi request rồi nhận **một kết quả hoặc một lỗi**.
- Muốn nối các continuation, phối hợp hai kết quả độc lập.
- Cần timeout/cancellation ở ranh giới I/O.

Không nhất thiết cần một reactive library đầy đủ chỉ để ghép hai lời gọi trả một giá trị. Nhưng một hệ thống dùng reactive web stack có thể đã chuẩn hóa mọi I/O theo Publisher đơn phần tử; khi đó chọn theo kiến trúc tổng thể, không dựa trên khẩu hiệu “Future luôn tốt hơn”.

### 10.3. Một hành động nghiệp vụ phát tín hiệu cho nhiều bên

**Event-driven** phù hợp khi:

- OrderPlaced kích hoạt gửi email, analytics, inventory.
- Thành phần phát muốn giảm phụ thuộc trực tiếp vào người xử lý.
- Có chính sách rõ về delivery, retry, deduplication và schema.

Không phải mọi sự kiện đều cần broker. Sự kiện UI trong một tiến trình có thể dispatch đồng bộ; event liên dịch vụ cần các hợp đồng bền vững hơn.

### 10.4. Dòng dữ liệu nhiều phần tử, cập nhật liên tục

**Reactive streams** phù hợp khi:

- Phải xử lý hàng loạt phần tử đến **theo thời gian**, không biết trước số lượng.
- Có nhiều toán tử biến đổi/lọc/hợp nhất luồng.
- Consumer có thể chậm hơn producer, cần demand/backpressure.
- Cần quản lý subscribe, cancel, complete và failure trong cùng một giao thức.

Một reactive pipeline có nhiều phần tử không tự là message broker bền vững. Nếu dữ liệu không được phép mất sau crash, còn cần persistence/ack phù hợp.

### 10.5. Bảng lựa chọn

| Tình huống | Mô hình nổi bật | Kết hợp thêm khi cần |
| --- | --- | --- |
| Tính giá tiền, áp dụng quy tắc thuế | FP | Async nếu đọc dữ liệu từ mạng |
| Gọi hai API độc lập và gộp kết quả | Async + FP | Event khi có thay đổi cần thông báo |
| Nút bấm trên giao diện | Event-driven | Async cho tác vụ dài, FP cho state update |
| Đơn hàng được tạo, nhiều dịch vụ cần phản ứng | Event-driven | FP trong handler, async/broker để phân phối |
| Nhận cảm biến liên tục, xử lý theo nhu cầu | Reactive stream | FP cho map/filter, event-driven ở nguồn |
| Tính thống kê CPU trên tập dữ liệu lớn | FP + parallelism | Async nếu gọi từ UI/service và không chặn thread yêu cầu |
| Phát thông báo realtime qua WebSocket | Event-driven + reactive hoặc async | Backpressure/overflow policy, reconnect và authentication |
| Workflow thanh toán nhiều bước | Async orchestration + domain logic | Event cho trạng thái, transaction/outbox và idempotency |

**Khuyến nghị:** phân tích **shape của dữ liệu** (một giá trị hay nhiều giá trị theo thời gian), **shape của tiến trình** (đợi hay không đợi), **nhu cầu consistency** (giao dịch hay eventual) và **mức tải** trước khi chọn framework.

## 11. Lỗi, cancellation, ordering và tài nguyên: mỗi mô hình một hợp đồng

Một ứng dụng có thể sử dụng cả bốn mô hình đúng tên nhưng vẫn thất bại khi tải lớn nếu không thiết kế **đường đi lỗi** và **vòng đời tài nguyên**.

### 11.1. Lỗi được biểu diễn khác nhau

| Mô hình | Thất bại thường xuất hiện ở đâu? | Cần quyết định |
| --- | --- | --- |
| FP đồng bộ | Exception hoặc kiểu Result/Either trả về | Lỗi nào là dữ liệu nghiệp vụ, lỗi nào là bug? |
| Async/Future | Future hoàn tất exceptional; continuation xử lý | Có fallback/retry/timeout không? Có dừng nguồn không? |
| Event-driven | Handler lỗi, ack/nack, retry/dead-letter tùy broker | Event có được gửi lại? Handler có idempotent? |
| Reactive Streams | onError là tín hiệu terminal cho subscription | Có retry, resubscribe, fallback hay đóng tài nguyên không? |

Ví dụ, trong một phép parse tiền:

~~~java
static int parsePositiveInt(String text) {
    int value = Integer.parseInt(text);
    if (value <= 0) {
        throw new IllegalArgumentException("Phải là số dương");
    }
    return value;
}
~~~

Hàm này có thể được gọi **đồng bộ**, trong **thenApply**, trong **event handler** hoặc trong một **reactive map operator**. Nhưng đường lỗi ra bên ngoài sẽ khác nhau: lời gọi đồng bộ ném exception trực tiếp; Future hoàn tất exceptional; handler cần policy retry; reactive pipeline có thể chuyển tới onError. **Mô hình điều phối quyết định cách báo lỗi, không thay đổi bản chất điều kiện sai.**

### 11.2. Timeout của người gọi khác với ngừng công việc

~~~text
Caller bắt đầu tác vụ I/O  --------->  tác vụ đang chạy
Caller đợi tối đa 2 giây
       |
       +--- timeout, thôi đợi

Tác vụ I/O có thể vẫn tiếp tục nếu không có hủy riêng.
~~~

Với Future, có thể dùng get(timeout), cancel hoặc API timeout của thư viện. Với reactive subscription, dùng cancel/dispose theo implementation. Với message broker, timeout phía consumer **không có nghĩa event đã bị xóa**; broker có thể giao lại theo policy.

Muốn quản lý hủy đầy đủ, cần xét:

1. **Cancellation token hoặc handle** có được truyền đến tài nguyên bên dưới không?
2. **Kết quả đã hoàn tất/được ghi** trước khi hủy có bị bỏ không?
3. **Task có quyền ngắt** hay chỉ được đánh dấu “không còn cần kết quả”?
4. **Cleanup** (socket, file, subscription, executor, transaction) ở đâu?

### 11.3. Ordering của kết quả không phải ordering thực thi

~~~java
import java.util.Arrays;
import java.util.List;
import java.util.stream.Collectors;

List<Integer> result = Arrays.asList(1, 2, 3, 4)
    .parallelStream()
    .map(n -> n * 2)
    .collect(Collectors.toList());

System.out.println(result); // [2, 4, 6, 8]
~~~

Với nguồn List ordered và Collectors.toList, kết quả giữ encounter order dù map có thể chạy trên những thread/thời điểm khác nhau. Ngược lại:

- **CompletableFuture** ghép hai kết quả bằng thenCombine không hứa chúng hoàn tất theo thứ tự khởi tạo.
- **Event broker** có thể chỉ hứa thứ tự **theo partition/key**, không có thứ tự toàn cục.
- **Reactive Streams** cần tuần tự hóa tín hiệu trên từng subscription; khi dùng toán tử merge nhiều nguồn, thứ tự toàn cục có thể thay đổi theo cách toán tử hoạt động.

Nếu nghiệp vụ cần **đơn hàng O-1 phải được xử lý trước O-2**, phải xác định thứ tự ở đúng cấp: aggregate, partition key, workflow state machine hoặc operator giữ order. Một danh sách kết quả được sắp xếp sau cùng **không hoàn tác side effect đã xảy ra sai thứ tự**.

### 11.4. Retry có thể lặp tác dụng phụ

~~~text
Request gửi thanh toán
   |
   | Gateway nhận và trừ tiền
   v
Response bị mất / timeout
   |
   | Retry tự động
   v
Gateway có thể nhận yêu cầu lần hai
~~~

Không được tự đặt retry vào một pipeline bất đồng bộ/reactive rồi mặc định không trừ tiền hai lần. Những hành động quan trọng cần **idempotency key, kiểm tra trạng thái giao dịch, deduplication hoặc transactional outbox** theo bối cảnh.

**Pure function** không tự đảm bảo exactly-once. Nó chỉ làm phần tính toán dễ chạy lại; các tác dụng phụ của I/O vẫn cần chính sách riêng.

### 11.5. Tài nguyên tồn tại lâu hơn lời gọi ban đầu

Một HTTP request async có thể trả Future trong khi socket còn đang được sử dụng. Một reactive subscription có thể sống nhiều phút/giờ. Một listener trên event bus có thể tồn tại cho tới khi unregister. Vì vậy cần biết:

- **Ai tạo** executor, connection pool, Publisher và listener?
- **Ai có trách nhiệm đóng/hủy** và vào lúc nào?
- **Làm sao tránh backlog** khi consumer không còn hoạt động?
- **Có timeout, heartbeat, reconnect và retry policy nào?**
- **Dừng ứng dụng** có chờ công việc cần thiết hoàn tất không?

**Bất biến giúp kiểm soát dữ liệu**, nhưng không giải phóng socket, thread hay subscription cho bạn.

## 12. Backpressure và queue: khác biệt vận hành quan trọng

Sự khác nhau giữa callback push, message queue và reactive demand rõ nhất khi **consumer chậm hơn producer**.

### 12.1. Synchronous observer

~~~java
static void publish(String event, java.util.function.Consumer<String> h) {
    h.accept(event);
}
~~~

Nếu handler mất 200 ms, producer gọi publish cũng bị chặn khoảng thời gian tương ứng. Hệ thống **tự bị làm chậm bởi lời gọi đồng bộ** nhưng không có khả năng tách biệt nhịp của hai bên. Dùng event bus đồng bộ có thể hoàn toàn phù hợp khi handler nhẹ và ta muốn lỗi lan ngay.

### 12.2. Async queue không giới hạn

~~~text
Producer ----------> Queue không giới hạn ---------> Consumer
  1000/s                                          100/s

Backlog +900 message/s, ngày càng tăng.
~~~

Chuyển event bus sang một executor với queue không giới hạn làm producer bớt chờ trước mắt, nhưng **dồn chi phí vào bộ nhớ và độ trễ**. Nếu không quản lý capacity, đây có thể là một bước lùi về ổn định hệ thống.

### 12.3. Queue có giới hạn và admission policy

Một queue bounded có thể chọn:

1. **Block producer** cho tới khi có chỗ, nếu hợp đồng cho phép.
2. **Reject/fail fast** và báo lỗi để caller quyết định.
3. **Drop** theo policy (ví dụ dữ liệu telemetry có thể bỏ mẫu khi quá tải).
4. **Coalesce** nhiều cập nhật thành trạng thái mới nhất (ví dụ redraw UI).
5. **Ghi bền ra đĩa/broker** để xử lý sau, với chi phí và giới hạn riêng.

Không có một policy đúng cho mọi loại dữ liệu. **Thanh toán** không được lặng lẽ drop như một frame preview; **sensor dashboard** có thể dùng giá trị mới nhất thay vì xử lý mọi cập nhật cũ.

### 12.4. Reactive demand

Với Reactive Streams, Subscriber dùng **request(n)** để nêu nhu cầu. Một publisher tuân thủ giao thức sẽ không đẩy quá số phần tử đã được yêu cầu, nhờ đó consumer có quyền điều tiết dữ liệu **trên subscription**.

Tuy vậy, nếu sensor phần cứng vẫn phát dữ liệu không thể điều tiết, một tầng adapter phải dùng queue/buffer/drop hoặc policy khác. Backpressure **không xóa đi chênh lệch năng lực vật lý**.

### 12.5. Thứ tự và liveness khi request

Subscriber yêu cầu quá ít nhưng quên request tiếp có thể **không bao giờ nhận được những phần tử tiếp theo**, dù nguồn còn dữ liệu. Subscriber request **Long.MAX_VALUE** thường thể hiện nhu cầu gần như không giới hạn trong giao thức; nó có thể phù hợp nếu consumer thực sự chịu được tải, nhưng đánh mất khả năng điều tiết từng phần tử.

~~~java
// Minh họa trong Subscriber:
// onSubscribe(s) { s.request(1); }
// onNext(item) {
//     handle(item);
//     subscription.request(1);
// }
~~~

Trong trường hợp xử lý async bên trong onNext, **request(1) ngay sau khi khởi tạo task** không đồng nghĩa đã xử lý xong phần tử. Nếu yêu cầu giới hạn đúng số việc đang xử lý, phải chỉ request tiếp **sau khi task hoàn tất** hoặc dùng operator có giới hạn concurrency thích hợp.

### 12.6. Reactive Streams không tự bảo đảm giao nhận bền vững

**request(n)** quản lý demand, **không định nghĩa persistence, transaction, offset commit hay redelivery** giữa các dịch vụ. Khi nối một broker với reactive Publisher, cần phân biệt:

~~~text
Reactive request(n): consumer có thể nhận thêm bao nhiêu tín hiệu?
Broker ack/commit: message nào đã xử lý bền vững?
~~~

Hai cơ chế có thể được phối hợp bằng adapter, nhưng không tương đương. Một phần tử được phát đến onNext **không đồng nghĩa side effect nghiệp vụ đã commit thành công**.

## 13. Reactive programming và Reactive Systems không phải cùng định nghĩa

Thuật ngữ **reactive** còn xuất hiện trong kiến trúc hệ thống phân tán. Một **reactive system** thường nhấn mạnh các thuộc tính như **responsive**, **resilient**, **elastic** và **message-driven**. Trong khi đó **reactive programming** nhấn mạnh **dòng tín hiệu/dữ liệu và sự lan truyền thay đổi**; Reactive Streams nhấn mạnh **xử lý luồng bất đồng bộ với backpressure không chặn theo giao thức**.

| Thuật ngữ | Trọng tâm |
| --- | --- |
| Reactive programming | Mô hình hóa phép biến đổi và phản ứng theo thay đổi |
| Reactive Streams | Protocol publisher/subscriber/demand và xử lý luồng |
| Reactive system | Đặc tính vận hành của toàn hệ thống: phản hồi, chống lỗi, co giãn, thông điệp |
| Event-driven architecture | Các thành phần phản ứng với event; có thể là một phần của reactive system |
| Async programming | Khi công việc hoàn tất và continuation được gọi |

Một service dùng Reactive Streams **không tự trở thành hệ thống resilient/elastic**. Nó còn cần quản trị tải, fault isolation, replication, giám sát, tài nguyên, triển khai và chính sách dữ liệu.

Ngược lại, một hệ thống message-driven resilient có thể được xây bằng actor, queue, Future hoặc những cơ chế khác mà không nhất thiết dùng một thư viện Observable/Flux cụ thể.

## 14. Kiểm thử đúng từng lớp thay vì chỉ kiểm thử “có chạy”

### 14.1. Kiểm thử phần lõi FP

~~~java
static long total(long unitCents, int count) {
    return Math.multiplyExact(unitCents, count);
}

if (total(1500L, 3) != 4500L) {
    throw new AssertionError("Tổng tiền sai");
}
~~~

Phép thử deterministic không cần thread, network hoặc sleep. Với hàm kiểm tra invariant, test thêm giá trị biên, đầu vào không hợp lệ, overflow và dữ liệu rỗng.

### 14.2. Kiểm thử Future theo trạng thái hoàn tất

~~~java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.TimeUnit;

CompletableFuture<Integer> source =
    new CompletableFuture<>();

CompletableFuture<Integer> mapped =
    source.thenApply(n -> n * 2);

source.complete(21);

int result = mapped.get(1, TimeUnit.SECONDS);
if (result != 42) {
    throw new AssertionError("Completion sai");
}
~~~

Khi có thể, **tự điều khiển Future hoàn tất** thay vì sleep với thời gian đoán chừng. Nên có test cho exceptional completion, timeout ở bên gọi, propagation lỗi và chính sách hủy thực tế của nguồn.

### 14.3. Kiểm thử event handler

Một test event-driven nên tạo bus giả, đăng ký listener, phát event và kiểm tra **payload, số lần gọi và tác dụng phụ nghiệp vụ mong đợi**. Với broker, cần kiểm thử thêm **duplicate delivery, out-of-order, retry, dead-letter** và mất kết nối. Không chỉ đếm số lần callback nếu mục tiêu thực sự là kiểm tra trạng thái database.

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.function.Consumer;

List<String> observed = new ArrayList<>();
Consumer<String> handler = observed::add;
handler.accept("ORDER-1");

if (!observed.equals(
        java.util.Collections.singletonList("ORDER-1"))) {
    throw new AssertionError("Handler sai");
}
~~~

Ở đây handler được gọi trực tiếp để minh họa test không phụ thuộc hệ thống bên ngoài. Với bus thực, kiểm tra chính cơ chế dispatch của bus trong một integration test riêng.

### 14.4. Kiểm thử Reactive Streams theo demand

Một bộ kiểm thử Subscriber/Publisher nên xác minh:

- **onSubscribe** trước onNext và terminal signal.
- **Không phát onNext quá demand**.
- **request thêm** cho phép các phần tử tiếp theo xuất hiện.
- **cancel** chặn/giới hạn những tín hiệu tiếp theo theo đúng hợp đồng nguồn.
- **onError/onComplete terminal**, không gửi tiếp tín hiệu dữ liệu hợp lệ sau terminal.
- **Đóng resource** trong success/failure/cancellation.
- **Consumer chậm** không làm bộ nhớ tăng vô hạn nếu đã công bố policy bounded.

Nếu dùng thư viện reactive, nên dùng **test subscriber/virtual time/test scheduler** của chính thư viện khi có thể, thay vì dùng Thread.sleep để mong đợi một lịch thực thi cố định.

### 14.5. Kiểm thử concurrency có giới hạn

Các tình huống race condition có thể không xuất hiện trong lần chạy đầu. Dùng **latch/barrier**, test nhiều lần, static analysis và giám sát phù hợp; tránh biến “không ném exception” thành bằng chứng thread-safe. Cần phân biệt:

- **Đúng giá trị kết quả** theo domain.
- **Đúng thứ tự hiệu ứng** khi có yêu cầu.
- **Không mất/nhân đôi dữ liệu** khi under load.
- **Dọn tài nguyên** khi lỗi và hủy.
- **Không deadlock/starvation** khi executor bị giới hạn.

### 14.6. Đặt ranh giới I/O để test không phụ thuộc mạng

~~~java
import java.util.concurrent.CompletableFuture;

interface ProfileGateway {
    CompletableFuture<String> loadName(String userId);
}

// Test double deterministic:
ProfileGateway fake = id ->
    CompletableFuture.completedFuture("Alice");
~~~

Khi core nhận gateway qua interface, ta có thể thử **workflow async** với Future hoàn tất lập tức mà không cần HTTP thật. Với event-driven, truyền một **EventSink** giả thu lại event; với reactive, dùng **Publisher test** điều khiển demand và các tín hiệu. Đừng để test nghiệp vụ phải dựa vào thời gian chờ mạng nếu yêu cầu thực sự chỉ là chuyển đổi giá trị.

## 15. Những nhầm lẫn và anti-pattern thường gặp

| Nhận định sai | Vì sao sai | Hướng hiểu đúng |
| --- | --- | --- |
| “Dùng lambda là lập trình hàm thuần túy” | Lambda có thể mutate state/gọi I/O | Kiểm tra input-output và side effects |
| “Async chính là chạy parallel” | Async mô tả lịch hoàn tất | Parallel đòi thực thi đồng thời thật |
| “Future luôn non-blocking” | join/get vẫn có thể chặn | Tránh chờ tại event loop hoặc worker bị giới hạn |
| “Event listener chắc chắn chạy ở thread khác” | Dispatcher có thể đồng bộ | Đọc hợp đồng dispatch |
| “Event-driven có nghĩa event sourcing” | Event sourcing lưu log nguồn sự thật | Hai khái niệm khác nhau |
| “Reactive luôn tạo thread riêng” | Scheduler phụ thuộc implementation | Chỉ đổi execution context khi dùng API thích hợp |
| “Reactive luôn có backpressure” | Không phải mọi Observable/signal hỗ trợ demand | Phân biệt Reactive Streams và nhãn reactive chung |
| “Flow là Stream API async” | Flow.Publisher dùng subscribe/request | Cần adapter, không cast trực tiếp |
| “request(1) chắc chắn đã xử lý xong trước request tiếp” | Có thể onNext chỉ khởi tạo task async | Demand theo completion thực tế |
| “Có backpressure thì không thể quá tải” | Nguồn vật lý có thể vẫn nhanh | Bounded queue/drop/spill/fail/admission policy |
| “Broker ack tương đương request(n)” | Một bên delivery bền vững, một bên demand | Phối hợp nhưng không đồng nhất |
| “Callback pure đảm bảo exactly-once” | I/O có thể retry hoặc trùng | Idempotency/transaction/dedup |
| “Timeout đã hủy HTTP request” | Deadline bên gọi có thể chỉ thôi chờ | Cancel/cấp phát tài nguyên ở tầng nguồn |
| “Concurrent collections tự giải quyết business ordering” | An toàn từng thao tác không phải thứ tự nghiệp vụ | Thiết kế ordering theo key/version |
| “Reactive library thay thế kiến trúc resilient” | Protocol không tự xử lý deployment/failover | Thiết kế hệ thống, đo tải, quan sát lỗi |

### 15.1. Không lồng lời chờ block vào callback của chính executor bị giới hạn

~~~java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

ExecutorService single = Executors.newSingleThreadExecutor();

// CẦN TRÁNH: task trên single tự chờ task khác
// cũng phải chạy trên single.
//
// single.execute(() -> {
//     CompletableFuture<String> nested =
//         CompletableFuture.supplyAsync(() -> "OK", single);
//     System.out.println(nested.join()); // Có thể deadlock/starvation.
// });
~~~

Một executor chỉ có một worker đang bận **join** không thể chạy nested task cùng executor cho tới khi worker được giải phóng. **Thêm Future không tự tăng năng lực thực thi**. Hãy thiết kế continuation không chặn, tách tài nguyên hoặc đổi workflow.

### 15.2. Đừng che ngoại lệ bằng fallback giả hợp lệ

~~~java
// Cần xem xét cẩn thận:
// paymentFuture.exceptionally(error -> PaymentStatus.PAID);
~~~

Nếu lỗi gateway được biến thành PAID, nghiệp vụ có thể xác nhận thanh toán chưa có thật. Một fallback phải thể hiện **ngữ nghĩa domain rõ**: UNKNOWN, RETRYABLE_FAILURE hoặc một lỗi typed; không dùng giá trị “thành công” chỉ để pipeline không ném exception.

### 15.3. Không dùng event handler như transaction phân tán vô hình

~~~text
OrderSaved event
    |
    +--> Email handler (đã gửi)
    +--> Inventory handler (thất bại)
~~~

Không thể tự mặc định các handler rollback cùng nhau. Nếu yêu cầu nghiệp vụ cần **tính nhất quán xuyên dịch vụ**, cần transaction phù hợp, saga/compensation hoặc cơ chế điều phối thiết kế minh bạch; đừng coi fan-out event là một giao dịch nguyên tử.

### 15.4. Không coi mỗi thay đổi UI là một message broker

UI state có thể được cập nhật theo reactive signal hoặc event handler đơn giản mà không cần broker phân tán, retry hay event sourcing. Thêm tầng messaging phức tạp chỉ vì từ “reactive” có thể làm ứng dụng khó kiểm thử và vận hành hơn.

### 15.5. Không tự tin quá mức vào parallelism của thư viện

Các phép toán như map, flatMap, subscribe và thenApply **có thể có ngữ nghĩa scheduling khác nhau giữa các thư viện**. Chỉ dựa vào tên method mà suy luận thread hay thứ tự là rủi ro. Khi chọn framework, đọc **hợp đồng thực thi**, không chỉ ví dụ fluent chaining.

## 16. Bài tập thực hành

### Bài 1 — Phân loại theo trục thiết kế

Cho bốn tình huống:

1. Hàm nhận hai Money và trả Money mới mà không sửa đầu vào.
2. Một API trả CompletableFuture<User> cho thao tác lấy dữ liệu.
3. Một OrderPlaced được gửi tới nhiều handler.
4. Một nguồn phát giá cổ phiếu liên tục theo subscription có request(n).

Hãy phân loại mô hình nổi bật và giải thích vì sao **không thể dùng cùng một nhãn cho cả bốn tình huống**.

### Bài 2 — Lambda có phải FP thuần túy?

~~~java
AtomicInteger count = new AtomicInteger();

Function<Integer, Integer> f = n -> {
    count.incrementAndGet();
    return n * 2;
};
~~~

Hàm f có thuần túy không? AtomicInteger giải quyết vấn đề gì, không giải quyết vấn đề gì? Viết lại để f chỉ nhận n và trả giá trị.

### Bài 3 — Asynchronous có nghĩa parallel?

Một tác vụ I/O được khởi tạo qua Future rồi hoàn tất trên một event loop chỉ có một thread. Có thể gọi nó là bất đồng bộ không? Có thể kết luận tính toán đang chạy trên nhiều core không?

### Bài 4 — thenApply và thenCompose

Cho:

~~~java
CompletableFuture<String> loadName(String userId);
CompletableFuture<Integer> loadScore(String name);
~~~

Giả sử hai phương thức là các API đã được khai báo. Hãy viết pipeline từ userId để nhận CompletableFuture<Integer>. Nếu dùng thenApply ở bước hai, kiểu kết quả sẽ là gì?

### Bài 5 — thenCombine

Cho hai Future độc lập **priceFuture: CompletableFuture<Integer>** và **shippingFuture: CompletableFuture<Integer>**. Viết phép kết hợp để thu tổng hai số. Nó bảo đảm hai task nguồn cùng chạy trên hai thread riêng biệt không?

### Bài 6 — Future và chờ block

~~~java
CompletableFuture<String> future =
    CompletableFuture.supplyAsync(() -> "OK");

String result = future.join();
~~~

Tại sao code vẫn có thể chặn caller? Điều gì thay đổi nếu callback được đăng ký bằng thenAccept thay vì chờ ngay?

### Bài 7 — Deadlock trên executor một worker

Một task đang chạy trên single-thread executor và gọi join để chờ task thứ hai được gửi vào **chính executor đó**. Mô tả lý do deadlock/starvation có thể xảy ra và một phương án sửa.

### Bài 8 — Event-driven nhưng đồng bộ

Viết một dispatcher tối giản với hai Consumer<String>; gọi publish và mô tả thứ tự xử lý. Nếu handler thứ nhất ném lỗi, điều gì có thể xảy ra với handler thứ hai trong thiết kế gọi trực tiếp?

### Bài 9 — Event-driven khác event sourcing

Một ứng dụng phát OrderPlaced sau khi lưu Order vào một bảng trạng thái hiện tại, nhưng không lưu event log làm nguồn sự thật. Nó có event-driven không? Có được coi là event-sourced system không?

### Bài 10 — Event payload mutable

Producer phát một List<String> vào một event bus bất đồng bộ, rồi ngay lập tức thêm phần tử mới vào list. Consumer đọc event muộn có thể thấy gì? Đề xuất cách thiết kế payload không thay đổi sau thời điểm phát.

### Bài 11 — Delivery và exactly-once

Một broker giao OrderPaid hai lần vì lần đầu consumer xử lý xong nhưng acknowledgment bị mất. Hãy đề xuất cách consumer bảo đảm không gửi hàng hai lần. Có thể giải quyết bài toán chỉ bằng việc dùng pure function không?

### Bài 12 — Backpressure theo request

Một Subscriber đã gọi request(3), Publisher phát ba onNext hợp lệ nhưng Subscriber chưa request tiếp. Theo giao thức Reactive Streams, Publisher được phép phát onNext thứ tư không? Có được gửi onComplete khi luồng đã thực sự hết dữ liệu không?

### Bài 13 — Nguồn vật lý nhanh hơn consumer

Một sensor gửi 10.000 sự kiện mỗi giây, consumer chỉ xử lý được 500. Subscriber dùng request(1) mỗi lần. Liệu nhu cầu ở subscription tự động làm sensor vật lý ngừng phát không? Đề xuất hai chiến lược cho dữ liệu telemetry và cho sự kiện thanh toán.

### Bài 14 — Flow và Stream

Hãy so sánh **Stream<T>.map** và **Flow.Publisher<T>** theo cách nhận dữ liệu, tính một lần/nhiều lần, subscription, backpressure và scheduling. Có thể cast Stream<T> thành Flow.Publisher<T> để có demand không?

### Bài 15 — Xác định thread

~~~java
CompletableFuture<Integer> f =
    CompletableFuture.completedFuture(10)
        .thenApply(n -> n + 1);
~~~

Có thể khẳng định callback luôn chạy trên thread nền không? Nếu cần tạo ranh giới lập lịch rõ hơn, nên dùng phương thức nào và tham số gì?

### Bài 16 — Lỗi trong reactive stream

Publisher phát 1, 2 rồi gặp lỗi dữ liệu không hợp lệ. Mô tả đường tín hiệu hợp lệ tới Subscriber: onSubscribe, request, onNext, onError. Có được tiếp tục onNext(3) trên cùng subscription sau onError không?

### Bài 17 — Bài toán UI realtime

Người dùng kéo thanh trượt liên tục 1000 lần/giây nhưng màn hình chỉ cần vẽ khoảng 60 khung/giây. Bạn sẽ xử lý mọi event, chọn giá trị mới nhất, hay queue vô hạn? Giải thích vì sao chính sách coalescing/debounce/throttle có thể hợp hơn gửi mọi cập nhật qua broker bền vững.

### Bài 18 — Tính thuần túy của logic trên reactive operator

Một pipeline reactive dùng phép biến đổi **n -> n * 2**, rồi ghi database trong callback của Subscriber. Phép biến đổi có thể là pure function không? Toàn pipeline có pure không? Cần ranh giới lỗi/retry thế nào khi ghi database?

### Bài 19 — Phân loại kiến trúc hỗn hợp

Hệ thống có các thành phần:

~~~text
HTTP request
  -> async load customer
  -> pure price calculation
  -> save order with optimistic locking
  -> publish OrderCreated
  -> broker
  -> reactive stream of notifications with request(n)
  -> subscribers
~~~

Hãy gắn nhãn FP, async, event-driven, reactive và chỉ ra **hai điểm** cần xử lý nhất quán/khôi phục lỗi ngoài logic pure.

### Bài 20 — Thiết kế test không phụ thuộc thời gian

Một workflow CompletableFuture nhận dữ liệu, chuyển thành giá trị domain, phát event. Hãy đề xuất cách tạo **Future đã hoàn tất**, **event sink giả** và **assertion trên kết quả** mà không dùng Thread.sleep. Nếu có subscription dài hạn, cần thêm những assertion nào về cancel/complete?

### Bài 21 — Một lần hay một dòng?

API A trả kết quả xác thực của **một lần đăng nhập**. API B phát **mọi lần thay đổi vị trí GPS** trong một phiên. Trường hợp nào nên đại diện bằng Future một lần, trường hợp nào phù hợp hơn với Publisher/stream nhiều giá trị? Tại sao?

### Bài 22 — Reactive không phải giải pháp mọi vấn đề

Một module tính tổng 20 số nguyên trong bộ nhớ được viết lại bằng một framework reactive với scheduler và Publisher nhiều lớp. Những chi phí nào có thể xuất hiện? Khi nào lựa chọn Stream tuần tự hoặc một vòng lặp là hợp lý hơn?

## 17. Gợi ý đáp án và tiêu chí đánh giá

**Bài 1.** (1) FP vì giá trị vào → giá trị ra và không mutate; (2) async vì một Future đại diện kết quả tới sau; (3) event-driven vì nhiều handler phản ứng khi một event xảy ra; (4) reactive stream có demand vì nhiều giá trị theo thời gian và Subscription.request. Các nhãn không loại trừ nhau: logic xử lý trong cả bốn trường hợp đều có thể dùng hàm thuần túy.

**Bài 2.** Lambda không thuần túy vì ghi vào counter, dù trả giá trị n*2. AtomicInteger giúp cập nhật counter an toàn theo thao tác nguyên tử, không loại bỏ state. Sửa:

~~~java
java.util.function.Function<Integer, Integer> f = n -> n * 2;
~~~

Nếu nghiệp vụ cần đếm số yêu cầu, đặt tác vụ ghi metric ở ranh giới quan sát riêng, không nhầm nó với bản chất pure của phép tính.

**Bài 3.** Có thể là bất đồng bộ vì caller không phải đợi kết quả ngay. Không thể kết luận có parallel CPU vì event loop một thread có thể luân phiên nhiều công việc trong thời gian chờ I/O. Async nói về thời điểm hoàn tất, parallel nói về thực thi cùng lúc trên nhiều tài nguyên.

**Bài 4.** Dùng **thenCompose**:

~~~java
// Giả sử trong class Example với các method được cung cấp:
CompletableFuture<Integer> result =
    loadName("U-42").thenCompose(Example::loadScore);
~~~

Nếu dùng thenApply:

~~~java
CompletableFuture<CompletableFuture<Integer>> nested =
    loadName("U-42").thenApply(Example::loadScore);
~~~

thenCompose làm phẳng một tầng Future. Khi mô tả bằng hàm bậc cao, đây là cách nối T → Future<R> với một Future<T>.

**Bài 5.** Dùng:

~~~java
CompletableFuture<Integer> total =
    priceFuture.thenCombine(shippingFuture, Integer::sum);
~~~

thenCombine chờ cả hai kết quả thành công để kết hợp. Nó không bảo đảm hai Future chạy trên thread riêng, thậm chí các Future có thể hoàn tất sẵn.

**Bài 6.** Future có thể chưa hoàn tất lúc join được gọi, nên caller phải chờ. thenAccept cho phép đăng ký một callback continuation; callback có thể chạy ngay khi stage đã hoàn tất hoặc khi một thread hoàn tất stage. Muốn biết toàn bộ chuỗi đã xong, giữ Future do thenAccept trả về và hoàn tất/chờ tại ranh giới phù hợp.

**Bài 7.** Worker duy nhất đang block tại join, trong khi nested task phải dùng worker đó mới chạy được: vòng phụ thuộc khiến công việc không tiến triển. Có thể tránh join bằng **thenCompose/continuation**, không khởi động nested task trên executor bị chiếm, hoặc thiết kế lại executor và workflow với giới hạn phù hợp.

**Bài 8.** Gọi hai Consumer lần lượt trong publish là **đồng bộ**. Nếu handler đầu ném exception mà dispatcher không bắt và cô lập lỗi, vòng lặp có thể dừng và handler sau không được gọi. Muốn fan-out bền vững cần định rõ isolate error, tiếp tục, retry hoặc báo lỗi.

**Bài 9.** Ứng dụng có thể **event-driven** vì phát OrderPlaced cho các bên khác. Nó **không tự là event-sourced** vì trạng thái Order trong bảng hiện tại vẫn là nguồn sự thật, không phải log event dùng để tái tạo aggregate.

**Bài 10.** Consumer có thể thấy phần tử được thêm sau khi publish do List mutable bị dùng chung theo tham chiếu. Hãy tạo snapshot:

~~~java
List<String> frozen =
    java.util.Collections.unmodifiableList(
        new java.util.ArrayList<>(original)
    );
~~~

Thực hiện bản sao **trước khi phát** và bảo đảm phần tử bên trong cũng bất biến hoặc được sao chép nếu cần. Một view unmodifiable trên chính original mà không copy chưa đủ.

**Bài 11.** Consumer nên nhận diện event bằng eventId/orderId, dùng **idempotent operation** hoặc **inbox/deduplication** để một event giao lại không tạo thêm lần gửi hàng. Với side effect bên ngoài, cần dùng khóa idempotency hoặc quy trình kiểm tra trạng thái. Pure function giúp tính quyết định giao hàng lặp lại được, **không bảo đảm hành động I/O chỉ xảy ra một lần**.

**Bài 12.** Publisher không được phát onNext thứ tư nếu không còn demand. **onComplete** có thể được phát khi Publisher đã thực sự phát xong dữ liệu và các tín hiệu trước đó theo protocol; terminal signal không phải một onNext tiêu thụ thêm demand. Không được dùng onComplete như cách lén bỏ những dữ liệu đã hứa phải phát.

**Bài 13.** Demand chỉ điều tiết **subscription**, không tự ngăn sensor vật lý phát. Với telemetry, có thể dùng latest-value, coalescing, drop theo policy hoặc buffer có hạn. Với thanh toán, thường cần **ghi bền, backpressure/admission, retry và kiểm soát idempotency**, không lặng lẽ bỏ message.

**Bài 14.** Stream<T> là giao diện duyệt/thu thập theo pipeline với terminal operation. Flow.Publisher<T> dùng subscribe, subscription, request(n), onNext và terminal signal. Không thể cast chúng thành nhau vì khác kiểu và hợp đồng; adapter phải quản lý demand, lỗi, hủy và thời điểm phát.

**Bài 15.** thenApply trên completedFuture có thể chạy đồng bộ ngay ở lời gọi; không được mặc định worker nền. Nếu muốn lên lịch qua executor được chỉ định, dùng **thenApplyAsync(function, executor)**. Việc chọn executor không tự làm callback an toàn với shared mutable state.

**Bài 16.** Một đường đi hợp lệ là onSubscribe(s), request(2), onNext(1), onNext(2), onError(error). Sau onError, không được gửi onNext(3) trên cùng subscription theo hợp đồng. Muốn thử lại, cần một subscription/pipeline mới hoặc một toán tử retry có chính sách rõ.

**Bài 17.** UI thường quan tâm **trạng thái mới nhất** để vẽ ở tần suất phù hợp, nên có thể coalesce/throttle/debounce tùy ý nghĩa: throttle giảm tần suất, debounce chờ tín hiệu ngưng trong khoảng, sampling/latest lấy giá trị gần nhất. Queue vô hạn tạo backlog lỗi thời. Không tự áp dụng chiến lược drop này cho nghiệp vụ không cho phép mất thông tin, ví dụ giao dịch.

**Bài 18.** **n -> n * 2** có thể là pure, nhưng onNext ghi database tạo side effect nên toàn pipeline không thuần túy. Cần định nghĩa lỗi ghi DB, retry/deduplication, acknowledgement, idempotency và cancellation; không mặc định exception hoặc onError sẽ rollback những bản ghi đã commit.

**Bài 19.** Async: load customer/ghi dữ liệu trả Future. FP: price calculation. Event-driven: OrderCreated + broker. Reactive: dòng notifications + request(n). Các ranh giới khó là **save order + publish event** (cần outbox/transaction hoặc quy tắc khôi phục) và **consumer xử lý event bị giao lại** (cần idempotency/dedup). Cũng cần timeout/hủy I/O và backlog policy.

**Bài 20.** Inject một gateway giả trả **CompletableFuture.completedFuture(domainData)** hoặc Future do test tự complete; event sink giả ghi lại event vào danh sách an toàn theo ngữ cảnh test; chờ Future workflow cuối với timeout rồi assert domain output và event. Với subscription, kiểm tra request/demand, cancel, onComplete/onError, không có tín hiệu sai sau terminal; tránh Thread.sleep đoán chừng.

**Bài 21.** Một lần đăng nhập thường cho **một kết quả hoặc lỗi**, phù hợp Future/CompletionStage nếu cần async. GPS là **dòng nhiều vị trí theo thời gian**, phù hợp Publisher/subscription hoặc API sự kiện nhiều lần, nhất là khi cần kiểm soát backpressure và hủy. Chọn theo **cardinality, lifecycle và tải**, không chỉ vì một API được gọi là “hiện đại”.

**Bài 22.** Reactive framework có thể thêm object trung gian, scheduling, quản lý subscription, stack trace bất đồng bộ và độ phức tạp test. Nếu chỉ tính tổng 20 số đã có trong bộ nhớ, một vòng lặp hoặc Stream tuần tự với phép reduce đúng thường đủ, rõ hơn và dễ đo hơn. Reactive phù hợp khi **nguồn/đầu ra thật sự là dòng hoặc cần điều phối bất đồng bộ**, không phải vì một phép tính giản đơn cần nhiều kiểu trừu tượng.

## 18. Quy trình ra quyết định trong dự án

### Bước 1 — Đặt câu hỏi về dữ liệu

Nguồn là **một giá trị đã có**, **một kết quả sẽ có sau**, **một tín hiệu sự kiện**, hay **một dòng nhiều phần tử theo thời gian**? Nếu chỉ là một phép biến đổi trong bộ nhớ, đừng vội chọn executor, broker hoặc publisher.

### Bước 2 — Đặt câu hỏi về thời gian

Caller có cần tiếp tục làm việc khi chờ I/O không? Có cần task độc lập chạy đồng thời không? Có phụ thuộc thứ tự hoặc phải đợi một số task trước khi đi tiếp không? Chọn async/parallel theo đặc tính thật, không đồng nhất hai từ.

### Bước 3 — Đặt câu hỏi về tác dụng phụ

Làm sao tách phần **quyết định** khỏi phần **thực thi**? Giá trị đưa qua thread/event có bất biến không? Callback có phụ thuộc biến toàn cục hoặc clock không? Retry có nhân đôi side effect không?

### Bước 4 — Đặt câu hỏi về delivery và áp lực tải

Consumer chậm hơn producer thì sao? Có thể **drop**, phải **queue bền**, hay phải **chặn/reject**? Broker acknowledgment, HTTP retry và reactive demand là các cơ chế **khác nhau**, không thay thế trực tiếp.

### Bước 5 — Đặt câu hỏi về hủy và kết thúc

Ai hủy Future, subscription, listener? Ai đóng executor/connection? Khi caller timeout, công việc bên dưới vẫn chạy hay được dừng? Cần chính sách timeout và cleanup ở mọi ranh giới.

### Bước 6 — Thiết kế kiểm thử và quan sát

Kiểm thử pure function không I/O, sau đó kiểm thử Future completion, event dispatch/deduplication, reactive demand/error/cancel, rồi integration test với network/broker/DB thật. Đo **latency, throughput, backlog, error rate, contention và memory** trước khi kết luận một mô hình nhanh hơn.

## 19. Ghi nhớ: các khác biệt cốt lõi

| Câu hỏi | Câu trả lời ngắn |
| --- | --- |
| FP giải quyết điều gì? | **Mô hình tính toán và quản lý tác dụng phụ**, không quyết định thread |
| Async giải quyết điều gì? | **Kết quả chưa hoàn tất và continuation**, không bảo đảm chạy parallel |
| Event-driven giải quyết điều gì? | **Kích hoạt xử lý từ sự kiện**, có thể đồng bộ hoặc qua broker |
| Reactive giải quyết điều gì? | **Dòng tín hiệu/giá trị theo thời gian**; Reactive Streams có demand/backpressure |
| Event-driven và reactive có thể cùng tồn tại không? | Có: event có thể là nguồn của một Publisher |
| Lambda có luôn pure không? | Không, lambda có thể sửa trạng thái ngoài hoặc gọi I/O |
| Future có luôn non-blocking không? | Không, join/get có thể block |
| Reactive có luôn multithread không? | Không, scheduler/execution phụ thuộc implementation |
| Backpressure có tự đảm bảo giao dịch không mất dữ liệu không? | Không, cần persistence/ack/overflow policy riêng |
| FP có thể giúp ba mô hình còn lại không? | Có: pure core và immutable payload làm dễ suy luận, retry và test |

### Tóm tắt bằng một luồng thiết kế

~~~mermaid
flowchart TD
    A["Yêu cầu mới"] --> B{"Dữ liệu đang ở dạng nào?"}
    B -->|"Đã có sẵn"| C["Pure function / Stream / vòng lặp"]
    B -->|"Một kết quả đến sau"| D["Future / async"]
    B -->|"Khi có sự kiện"| E["Event handler / broker"]
    B -->|"Nhiều giá trị theo thời gian"| F["Reactive Publisher / subscription"]
    C --> G["Kiểm tra tính thuần túy và dữ liệu bất biến"]
    D --> H["Timeout, error, cancellation, executor"]
    E --> I["Delivery, ordering, retry, idempotency"]
    F --> J["Demand, backpressure, lifecycle"]
    G --> K["Kiểm thử + giám sát"]
    H --> K
    I --> K
    J --> K
~~~

**Lập trình hàm không phải một phiên bản khác của bất đồng bộ, event-driven hay reactive.** Nó chủ yếu giúp biểu diễn **quyết định và phép biến đổi** theo cách dễ kiểm tra. Bất đồng bộ nói về **thời điểm hoàn tất**, event-driven nói về **sự kiện kích hoạt**, còn reactive nói về **dòng dữ liệu và mối quan hệ giữa nguồn với nơi tiêu thụ theo thời gian**. Một kiến trúc tốt có thể sử dụng cả bốn, nhưng phải công bố rõ **trách nhiệm, lịch thực thi, lỗi, thứ tự, backpressure và tác dụng phụ** thay vì dựa vào tên gọi.
