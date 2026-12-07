# Phân biệt callback với bất đồng bộ và với tính thuần khiết

Một hàm `filter` nhận lambda; một nút giao diện nhận hàm xử lý sự kiện; một `CompletableFuture` nhận hàm trong `thenApply`. Cả ba đều có điểm chung: **một hàm được truyền cho thành phần khác để thành phần ấy gọi lại**. Tuy nhiên, chúng **không nhất thiết chạy bất đồng bộ**, và callback cũng **không tự động là hàm thuần khiết**.

Trong **Functional Programming**, hàm bậc cao (*higher-order function*) là một trong những công cụ quan trọng để tách thuật toán khỏi hành vi được cung cấp: hàm có thể **nhận hàm như dữ liệu đầu vào** hoặc **trả về một hàm**. Callback là một cách sử dụng cụ thể của ý tưởng đó. Để thiết kế đúng, ta phải tách ba câu hỏi khác nhau:

1. **Có truyền một hàm để bên khác gọi không?** — Câu hỏi về callback/hàm bậc cao.
2. **Lời gọi diễn ra lúc nào, trên luồng nào, và caller có phải đợi không?** — Câu hỏi về đồng bộ, bất đồng bộ, trì hoãn và lịch thực thi.
3. **Hàm có phụ thuộc trạng thái ẩn hay gây tác dụng phụ không?** — Câu hỏi về tính thuần khiết và khả năng thay thế biểu thức.

Bài này thuộc chương **Hàm bậc cao** của module **FUNCTIONAL_PROGRAMMING**. Mục tiêu là nhận diện chính xác callback, hiểu tác dụng phụ và cách hợp thành của hàm, đồng thời đánh giá những đánh đổi về thứ tự, ngoại lệ, dữ liệu bất biến, concurrency và hiệu năng. Các ví dụ dùng **Java 8** với lambda, `Predicate`, `Function`, `Consumer`, `Runnable`, `Executor` và `CompletableFuture`. Một chương trình hoàn chỉnh có thể chạy độc lập được trình bày ở phần 9.

> **Phạm vi:** “Callback” trong bài là **hàm/hành vi được đăng ký hoặc truyền để bên nhận quyết định lúc và cách gọi**. Nó không mang sẵn cam kết “chạy ở thread khác” hoặc “không có side effect”. Đừng suy luận từ tên API; hãy đọc **hợp đồng gọi lại** của API đó.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích callback là gì và tại sao nó là một trường hợp thường gặp của **hàm bậc cao**.
2. Phân biệt **callback đồng bộ**, **callback được trì hoãn**, **callback bất đồng bộ** và **callback chạy lặp**.
3. Chỉ ra vì sao lambda/callback **không đồng nghĩa** với pure function hoặc thread-safe function.
4. Đọc đúng vai trò của `Function`, `Predicate`, `Consumer`, `Supplier` và `Runnable` trong Java 8.
5. Giải thích khác nhau giữa `CompletableFuture.thenApply`, `thenApplyAsync`, `thenCompose` và `join`.
6. Tránh giả định callback chỉ được gọi một lần, luôn trên thread riêng hoặc luôn sau khi hàm đăng ký trả về.
7. Xử lý state capture, reentrancy, exception, completion, cancellation và race theo hợp đồng.
8. Tách callback tính toán thuần khiết khỏi callback I/O trong kiến trúc **functional core / imperative shell**.
9. Viết kiểm thử xác định, không dựa vào `Thread.sleep` hay thời gian máy để chứng minh tính đúng của callback.
10. Đánh giá thiết kế API nhận callback theo **lifecycle, ownership, threading, lỗi và số lần gọi**.

## 1. Ba trục độc lập: callback, thời điểm thực thi và purity

Hãy xét ba thuộc tính:

| Trục | Câu hỏi | Ví dụ |
|---|---|---|
| **Callback** | Hành vi có được truyền/đăng ký để thành phần khác gọi không? | `list.forEach(action)`, `future.thenApply(f)` |
| **Scheduling** | Khi nào và ở đâu hành vi được gọi? | Ngay trong `filter`; sau khi I/O hoàn thành; trên executor |
| **Purity** | Kết quả có chỉ phụ thuộc đầu vào và không có hiệu ứng quan sát được không? | `x -> x * 2` so với `x -> logAndSave(x)` |

Ba thuộc tính này **không suy ra lẫn nhau**. Một callback hoàn toàn có thể là:

- **Đồng bộ và thuần khiết**: `numbers.stream().map(x -> x * 2)` khi terminal operation tiêu thụ Stream tuần tự.
- **Đồng bộ và có tác dụng phụ**: `items.forEach(System.out::println)`.
- **Bất đồng bộ và thuần khiết**: `CompletableFuture.supplyAsync(() -> square(5), executor)`, với `square` chỉ tính toán từ input.
- **Bất đồng bộ và có tác dụng phụ**: một callback trên executor ghi dữ liệu vào database.

**Lưu ý:** ví dụ `Stream.map` là callback **được gọi khi pipeline được tiêu thụ**, không nhất thiết tại thời điểm ta viết `map(...)`. “Đồng bộ” ở đây nói tới việc duyệt tuần tự bên trong terminal operation, không phải khẳng định intermediate operation chạy ngay lúc khai báo.

### 1.1. Sơ đồ ba câu hỏi

```text
     HÀM ĐƯỢC TRUYỀN CHO BÊN KHÁC?
             |
        Có: callback
             |
             v
        AI GỌI, KHI NÀO?
         /             \
    Trong lời gọi      Sau đó / qua scheduler
      hiện tại         (deferred hoặc async)
         \             /
          \           /
           v         v
      CALLBACK CÓ ĐỌC/ĐỔI
      TRẠNG THÁI NGOÀI KHÔNG?
          /          \
     Không         Có
     Pure (*)      Effectful

(*) Với điều kiện dữ liệu đầu vào bất biến,
    không có dependency ẩn và phép tính
    không có tác dụng phụ quan sát được.
```

Không có một nhánh “vì có callback nên chắc chắn async” hay “vì callback là lambda nên chắc chắn pure”.

### 1.2. Mức độ độc lập quan trọng với refactor

Nếu thay một vòng lặp đồng bộ bằng callback của `parallelStream`, ta có thể đã thay:

- Thứ tự và luồng thực thi.
- Số lần cùng một vùng logic được đánh giá hoặc cách chia phần việc.
- Khả năng xảy ra race nếu callback đụng tới shared state.

Nhưng **hình dạng callback** `x -> transform(x)` không tự giải quyết các thay đổi ấy. Nếu thay một callback có tác dụng phụ bằng callback thuần khiết, ta có thể cải thiện tính xác định **mà không cần chuyển sang bất đồng bộ**.

## 2. Callback là gì trong một API hàm bậc cao?

**Hàm bậc cao** (*higher-order function*) có thể nhận hàm hoặc trả hàm. Trong Java 8, một callback thường được biểu diễn bằng một **functional interface** — interface có một abstract method theo quy tắc của Java.

```java
static int apply(
        java.util.function.IntUnaryOperator operation,
        int input
) {
    return operation.applyAsInt(input);
}

int result = apply(x -> x + 3, 5);
// result = 8.
```

Ở đây:

1. `x -> x + 3` là một **hành vi có thể gọi**.
2. `apply` là **hàm bậc cao** vì nhận `IntUnaryOperator`.
3. Bên trong `apply`, `operation.applyAsInt(input)` **gọi callback**.
4. Lời gọi xảy ra **ngay trong call stack đồng bộ** của `apply`.
5. Callback này **thuần khiết** vì chỉ dùng `x` để tạo kết quả, không đọc hoặc sửa trạng thái ngoài.

### 2.1. Callback không phải cú pháp bắt buộc của lambda

Callback có thể được cung cấp bằng:

```java
// Lambda.
apply(x -> x + 3, 5);

// Method reference tới phương thức tĩnh.
apply(Math::abs, -5);

// Một instance của functional interface.
java.util.function.IntUnaryOperator increment =
        new java.util.function.IntUnaryOperator() {
            @Override
            public int applyAsInt(int x) {
                return x + 1;
            }
        };
apply(increment, 5);
```

Đều là **truyền hành vi**. Cú pháp truyền hàm và chính sách scheduling là hai vấn đề độc lập.

### 2.2. Không phải mọi hàm bậc cao đều đăng ký callback chạy sau

Một hàm có thể **trả về một hàm**:

```java
static java.util.function.IntUnaryOperator add(int amount) {
    return x -> x + amount;
}

java.util.function.IntUnaryOperator addFive = add(5);
System.out.println(addFive.applyAsInt(7)); // 12.
```

Đây là **higher-order function** vì kết quả là một hàm. `add(5)` không bắt buộc gọi callback nào, không làm I/O và không tạo thread. Hành vi được trả về có thể được caller dùng sau.

### 2.3. Ba kiểu quan hệ thường gặp

| Hình dạng | Diễn giải | Ví dụ |
|---|---|---|
| `A -> B` | Hàm thường, biến đổi giá trị | `square(3)` |
| `(A -> B, A) -> B` | Nhận hàm rồi gọi | `apply(f, a)` |
| `A -> (B -> C)` | Nhận đầu vào rồi trả một hàm | `add(amount)` |

Hình dạng này chưa nói gì về **thời gian**, **thread**, **I/O** hoặc **purity**. Hợp đồng thực thi quyết định các đặc tính đó.

## 3. Callback có thể chạy đồng bộ

Một API đồng bộ gọi callback **trước khi lời gọi API trả về**:

```java
static void twice(
        int value,
        java.util.function.IntConsumer action
) {
    action.accept(value);
    action.accept(value);
}

twice(7, System.out::println);
// In ra 7 hai lần trước khi twice trả về
// nếu System.out bình thường và không có ngoại lệ.
```

`twice` nhận một callback rồi gọi **hai lần trên luồng thực hiện `twice`** trong ví dụ hiện tại. Không có scheduler, thread mới hay event loop.

### 3.1. Ví dụ `List.forEach`

```java
java.util.List<Integer> numbers =
        java.util.Arrays.asList(1, 2, 3);

numbers.forEach(n -> System.out.println(n * 2));
```

Trong cách dùng tuần tự thông thường của `List.forEach`, callback được thực thi trong quá trình lời gọi `forEach`. Nó vẫn là callback dù không bất đồng bộ. Việc in ra console là **tác dụng phụ**, không phải pure mapping.

### 3.2. Callback có thể trả giá trị

```java
static int transform(
        int value,
        java.util.function.IntUnaryOperator operation
) {
    return operation.applyAsInt(value);
}

int doubled = transform(10, x -> x * 2);
// 20.
```

Không phải callback nào cũng dùng `void`. Trong mô hình functional, những callback **trả giá trị** thường dễ hợp thành hơn khi mỗi bước chỉ dùng đầu vào và trả đầu ra.

### 3.3. Callback và vòng lặp truyền thống

```java
for (Integer number : numbers) {
    System.out.println(number);
}

numbers.forEach(System.out::println);
```

Hai cách đều có thể tạo cùng output theo trình tự của List trong ngữ cảnh đơn luồng, nhưng hình thức thứ hai **chuyển hành vi xử lý một phần tử** cho API `forEach`. Việc chuyển từ vòng lặp sang callback **không tự thay đổi thành async**.

### 3.4. Callback có thể ném exception ngay vào caller

```java
try {
    numbers.forEach(n -> {
        if (n == 2) {
            throw new IllegalArgumentException("bad number");
        }
    });
} catch (IllegalArgumentException expected) {
    System.out.println("Caught during synchronous traversal");
}
```

Khi callback được gọi ngay trong `forEach` và ném exception, exception có thể truyền **trực tiếp ra lời gọi `forEach`**. Với callback bất đồng bộ, exception có thể đi vào **future thất bại** hoặc kênh báo lỗi khác; đây là khác biệt cần được thiết kế.

## 4. Trì hoãn, lazy và bất đồng bộ không đồng nghĩa

Một callback có thể được **lưu để gọi sau**, nhưng “sau” chưa đủ để chứng minh một tác vụ đang chạy đồng thời.

### 4.1. Deferred callback do caller kích hoạt

```java
java.util.function.Supplier<Integer> lazyCalculation =
        () -> 20 + 22;

// Chỉ mới tạo/lưu callback, chưa yêu cầu tính.
int answer = lazyCalculation.get();
// answer = 42, chạy ngay trong lời gọi get().
```

`Supplier` trong ví dụ là **hành vi được giữ lại**. Nó không tự tạo thread. Chỉ khi `get()` được gọi, phép tính mới diễn ra.

### 4.2. Stream intermediate operation là lazy

```java
java.util.stream.Stream<Integer> pipeline =
        java.util.Arrays.asList(1, 2, 3).stream()
                .map(x -> x * 2);

// map callback chưa nhất thiết chạy.
java.util.List<Integer> result =
        pipeline.collect(java.util.stream.Collectors.toList());
// [2, 4, 6].
```

`map` đăng ký logic cho pipeline, terminal operation tiêu thụ nó. Với một Stream tuần tự, callback vẫn có thể chạy trên **luồng caller của terminal operation**. **Lazy** không có nghĩa là **async**.

Một Stream thường chỉ được **tiêu thụ một lần**; sau terminal operation không được coi nó như một reusable collection.

### 4.3. Callback sự kiện

```java
// Pseudocode API có event listener:
button.onClick(() -> showDialog());
```

Callback ở đây được **đăng ký** tại thời điểm gọi `onClick`, và thường chỉ chạy khi có sự kiện click. Việc listener chạy trên UI thread, event loop hay worker thread phụ thuộc framework. Một callback sự kiện không tự có quyền chạy trên thread bất kỳ; với UI toolkit, thường có **thread affinity** bắt buộc.

### 4.4. Bất đồng bộ theo API

```java
java.util.concurrent.CompletableFuture<Integer> future =
        java.util.concurrent.CompletableFuture.supplyAsync(
                () -> 20 + 22,
                executor
        );
```

`executor` là một `Executor` phù hợp được cung cấp bởi ứng dụng. `supplyAsync` **xếp công việc để thực thi trên executor**, rồi trả về một `CompletableFuture` đại diện cho kết quả sẽ có. Callback `() -> 20 + 22` thuần khiết; **việc scheduling** mới tạo khía cạnh bất đồng bộ.

Khi gọi:

```java
int answer = future.join();
```

`join()` có thể **chặn thread gọi** cho đến khi kết quả sẵn sàng. Một API trả future là bất đồng bộ về cách khởi chạy, nhưng **caller vẫn có thể tự đồng bộ hóa** bằng cách chờ.

### 4.5. “Chạy sau” không đồng nghĩa “chạy đồng thời”

Một event loop đơn luồng có thể:

```text
Đăng ký callback A
Làm việc khác trên cùng thread
Lúc event đến: gọi A trên thread đó
```

Không nhất thiết có hai callback chạy đồng thời. Ngược lại, thread pool có thể chạy nhiều callback cùng lúc. Từ **asynchronous** (không chờ kết quả tại chỗ) không đủ để kết luận có **parallelism**, và **parallelism** không đồng nhất với việc một API nhận callback.

## 5. Callback có thể thuần khiết hoặc có hiệu ứng

### 5.1. Callback thuần khiết

```java
java.util.function.IntUnaryOperator square = x -> x * x;

int a = square.applyAsInt(3); // 9.
int b = square.applyAsInt(3); // 9.
```

Với cùng `int x`, callback này trả cùng kết quả và không sửa trạng thái ngoài. Nó có thể được dùng trong những phép hợp thành hàm như `andThen`, `map` hoặc `reduce` nếu những luật còn lại được thỏa.

### 5.2. Callback chỉ đọc nhưng không thuần khiết

```java
final java.util.concurrent.atomic.AtomicInteger rate =
        new java.util.concurrent.atomic.AtomicInteger(10);

java.util.function.IntUnaryOperator quote =
        price -> price + rate.get();

int first = quote.applyAsInt(100); // 110.
rate.set(20);
int second = quote.applyAsInt(100); // 120.
```

`quote` không sửa `rate`, nhưng **đọc trạng thái mutable bên ngoài**. Với cùng đối số `100`, kết quả đổi khi rate được cập nhật. Việc capture biến `final rate` không làm trạng thái bên trong `AtomicInteger` bất biến.

### 5.3. Callback tạo tác dụng phụ

```java
final java.util.concurrent.atomic.AtomicInteger calls =
        new java.util.concurrent.atomic.AtomicInteger();

java.util.function.IntUnaryOperator measured =
        x -> {
            calls.incrementAndGet();
            return x * 2;
        };
```

`measured` có thể trả cùng **giá trị số học** cho cùng `x`, nhưng nó làm tăng bộ đếm mỗi lần. Do đó **không thể thay tùy ý lời gọi bằng giá trị trả về** mà không đổi hành vi quan sát được.

### 5.4. Callback chạy bất đồng bộ không làm nó pure hơn

```java
// Nếu saveToDatabase thực hiện I/O, callback vẫn effectful.
CompletableFuture.runAsync(
        () -> saveToDatabase(record),
        executor
);
```

`record`, `saveToDatabase` và `executor` là các thành phần giả định. Chuyển hành động I/O lên executor **thay vị trí/thời điểm thực thi**, không loại bỏ I/O. Ngoài ra, thao tác lưu có thể thất bại ngay cả khi scheduling thành công.

### 5.5. Bất biến và purity là hai khía cạnh khác nhau

Một callback có thể nhận đối số immutable nhưng vẫn gọi đồng hồ hoặc logger. Ngược lại, một thuật toán có thể dùng **mutation cục bộ không rò rỉ** để xây một kết quả nhưng vẫn có hành vi thuần khiết theo input khi không có hiệu ứng quan sát bên ngoài. Quan trọng là **đường phụ thuộc và quyền sở hữu trạng thái**, không phải cú pháp không xuất hiện dấu `=`.

## 6. Tính trong suốt tham chiếu: phép thử cho callback

Tính trong suốt tham chiếu (*referential transparency*) cho phép thay biểu thức bằng giá trị của nó mà không đổi hành vi quan sát được.

```java
int result = square.applyAsInt(4)
        + square.applyAsInt(4);
```

Với `square` thuần khiết, trong miền `int` của Java ta có thể thay mỗi lần gọi bằng `16` mà không đổi hành vi.

Với callback đo số lần:

```java
int result = measured.applyAsInt(4)
        + measured.applyAsInt(4);
```

Kết quả số học vẫn là `16 + 16`, nhưng bỏ hai lời gọi sẽ khiến `calls` không tăng hai lần. Biểu thức **không thể bị thay thế mà bảo toàn toàn bộ hành vi**.

### 6.1. Một bộ câu hỏi kiểm tra purity

Đối với một callback được truyền vào API:

- Nó có đọc `Instant.now()`, random, biến global, file, database hoặc config live không?
- Nó có sửa object input, biến capture, counter hoặc shared collection không?
- Nó có ghi log, gửi email, cập nhật cache hoặc phát HTTP request không?
- Nếu cùng input được dùng **hai lần**, callback có trả cùng kết quả và không tạo dấu vết bên ngoài không?
- Các object được capture là **immutable values** hay chỉ là tham chiếu `final` tới object mutable?
- API có thể **gọi callback lại**, bỏ không gọi, hay đổi thứ tự khi thực thi song song không?

Để khẳng định tính thuần khiết, phải kiểm tra **cả callback lẫn các helper mà nó gọi**. Một lambda chỉ một dòng có thể che bên trong lời gọi repository đầy hiệu ứng.

### 6.2. Purity và thread safety là hai thuộc tính khác nhau

Một callback thuần khiết trên input immutable thường dễ chạy song song hơn, vì không có shared mutable state phải phối hợp. Nhưng an toàn của toàn bộ chương trình còn phụ thuộc:

- Nguồn dữ liệu có bị sửa đồng thời không?
- Thư viện/helper có đọc mutable cache ẩn không?
- Collector/accumulator có thuộc sở hữu riêng của từng worker không?
- Kết quả có được xuất bản và tiêu thụ an toàn không?

Ngược lại, `AtomicInteger.incrementAndGet()` là thao tác atomic/thread-safe ở cấp bộ đếm, nhưng callback gọi nó **vẫn có tác dụng phụ** và không pure.

## 7. Các functional interface phổ biến và hợp đồng callback

Java 8 có nhiều functional interface sẵn:

| Kiểu | Phương thức | Chức năng thường dùng | Tự đảm bảo pure/async? |
|---|---|---|---|
| `Function<T,R>` | `apply(T) → R` | Biến đổi dữ liệu | Không |
| `Predicate<T>` | `test(T) → boolean` | Kiểm tra điều kiện | Không |
| `Consumer<T>` | `accept(T) → void` | Thực hiện hành động/tiêu thụ | Không |
| `Supplier<T>` | `get() → T` | Cung cấp giá trị khi gọi | Không |
| `Runnable` | `run() → void` | Công việc không nhận/trả giá trị | Không |
| `BiFunction<A,B,R>` | `apply(A,B) → R` | Kết hợp hai input | Không |
| `UnaryOperator<T>` | `apply(T) → T` | Biến đổi giữ nguyên kiểu | Không |
| `BinaryOperator<T>` | `apply(T,T) → T` | Kết hợp hai giá trị | Không |
| `IntUnaryOperator` | `applyAsInt(int) → int` | Biến đổi số nguyên không boxing | Không |

### 7.1. Ý nghĩa kiểu khác ý nghĩa thời gian

Một `Supplier<Order>` có thể:

- Tạo `Order` mới lập tức trong `get`.
- Đọc `Order` từ database trong `get`.
- Trả một `Order` được capture từ trước.
- Ném exception trong `get`.

Chỉ nhìn chữ ký `get()` **không biết** nó có đọc I/O, cache hay trạng thái ngoài không; nó cũng **không phải Future**.

### 7.2. `Consumer` thường có tác dụng phụ, nhưng không có định luật bắt buộc

Vì `Consumer.accept` không trả kết quả, nó thường được dùng cho logging, lưu trữ, callback sự kiện hoặc cập nhật UI. Tuy nhiên, interface **không kiểm tra purity**. Một `Consumer` bỏ qua input mà không làm gì là pure về hành vi; một `Function` trả giá trị nhưng đồng thời cập nhật DB vẫn effectful.

Không nên dùng tên interface làm hệ thống phân loại tuyệt đối về tác dụng phụ.

### 7.3. `Predicate.and` và `Function.andThen` là hợp thành, không tạo thread

```java
java.util.function.Predicate<Integer> positive =
        x -> x > 0;
java.util.function.Predicate<Integer> even =
        x -> x % 2 == 0;

java.util.function.Predicate<Integer> selected =
        positive.and(even);

java.util.function.Function<Integer, Integer> doubled =
        x -> x * 2;
java.util.function.Function<Integer, String> labeled =
        doubled.andThen(x -> "v=" + x);

System.out.println(selected.test(4)); // true.
System.out.println(labeled.apply(4)); // "v=8".
```

Các phép hợp thành này vẫn được gọi **khi client gọi `test`/`apply`**, không tạo executor. `Predicate.and` có **short-circuit**: không gọi predicate thứ hai nếu predicate đầu trả false. Nếu predicate thứ hai có tác dụng phụ, số lần tác dụng phụ xảy ra phụ thuộc giá trị đầu vào — lý do nên giữ predicate thuần khiết khi dùng để lọc.

### 7.4. Một callback có thể được gọi 0, 1 hoặc nhiều lần

```java
// Optional.map gọi mapper nếu Optional có giá trị.
java.util.Optional<Integer> value =
        java.util.Optional.of(3);
java.util.Optional<Integer> transformed =
        value.map(x -> x * 2);

// Nếu empty, mapper không chạy.
java.util.Optional<Integer> none =
        java.util.Optional.<Integer>empty()
                .map(x -> x * 2);
```

`Optional.map` gọi mapper khi có giá trị; `Stream.map` có thể xử lý nhiều phần tử; một retry policy có thể gọi lại callback; một event listener có thể được kích hoạt vô số lần. **Số lần gọi là một phần hợp đồng API**, không phải thuộc tính của lambda.

## 8. Tình huống nghiệp vụ: lọc và tính báo giá đơn hàng

Giả sử một dịch vụ nhận danh sách `Order` bất biến và `PricingRule` bất biến. Yêu cầu:

- Chỉ xử lý đơn có `quantity >= rule.minimumQuantity`.
- Mỗi đơn hợp lệ có `subtotal = quantity × unitPriceCents`.
- Chiết khấu tính theo `discountBasisPoints` (phần mười nghìn), làm tròn xuống cent.
- `payable = subtotal - discount`, không âm.
- Kết quả giữ **thứ tự đơn trong nguồn**.
- Logic đánh giá giá **không đọc database, thời gian hiện tại, biến global hay ghi log**.

Ta có thể tách ba trách nhiệm:

```text
INPUT                       PURE CORE                      OUTPUT
List<Order> --filter(eligible)--> Order --map(toQuote)--> List<Quote>
            PricingRule                PricingRule

                        ^
                        |
               ĐIỀU PHỐI / SHELL
                đọc order/rule
                chạy sync hoặc
                giao executor chạy async
                gửi kết quả hoặc audit
```

### 8.1. Callback chỉ biểu diễn phép biến đổi

```java
java.util.function.Predicate<Order> eligible =
        order -> order.quantity() >= rule.minimumQuantity();

java.util.function.Function<Order, Quote> toQuote =
        order -> calculateQuote(order, rule);
```

`Order`, `PricingRule` và `Quote` là những value object được định nghĩa trong chương trình mẫu ở phần 9. Hai callback trên **giữ cố định một `rule` bất biến**, nên mỗi lời gọi xử lý một `Order` theo cùng một chính sách.

### 8.2. Lựa chọn đồng bộ

```java
List<Quote> quotes = orders.stream()
        .filter(eligible)
        .map(toQuote)
        .collect(java.util.stream.Collectors.toList());
```

Đoạn mã trên thực thi pipeline **khi `collect` tiêu thụ** trên Stream tuần tự. Nó không trả future, không tự tạo thread.

### 8.3. Lựa chọn bất đồng bộ

```java
CompletableFuture<List<Quote>> future =
        CompletableFuture.supplyAsync(
                () -> calculateQuotes(ordersSnapshot, rule),
                executor
        );
```

`ordersSnapshot` là danh sách dữ liệu đầu vào ổn định đã chụp trước khi scheduling; `calculateQuotes` là hàm thuần khiết. **Cùng phép tính** có thể được điều phối đồng bộ hoặc qua executor. Bản thân `calculateQuotes` không cần biết caller đã chọn cách nào.

### 8.4. Audit là một nhiệm vụ khác

Nếu cần ghi sự kiện “đã tạo báo giá”, shell có thể:

```java
future.thenAccept(quotes -> auditPort.record(quotes));
```

`auditPort` là cổng I/O giả định. Callback trong `thenAccept` có **tác dụng phụ**, trái với callback `toQuote`. Hợp đồng hoàn thành, lỗi và số lần ghi audit phải được xử lý riêng; **đừng tuyên bố `thenAccept` bảo đảm ghi exactly once**.

Khi giá hoặc quyền sử dụng thay đổi giữa lúc tính và lúc commit, tính báo giá thuần khiết **không thay thế** transaction/version check của bước ghi.

## 9. Chương trình Java 8 độc lập: callback không quyết định scheduling hoặc purity

Đặt toàn bộ mã sau vào file **`CallbackPurityAsyncDemo.java`**. Chương trình không cần thư viện ngoài và không dựa vào `Thread.sleep`. Các kiểm tra cho thấy:

1. `applyTwice` gọi callback đồng bộ hai lần.
2. Một lambda pure và một lambda cập nhật counter có thể cùng mang kiểu `IntUnaryOperator`.
3. Một listener được đăng ký trước nhưng chỉ được gọi khi `fire`; trong ví dụ, `fire` gọi listener **đồng bộ**.
4. `CompletableFuture.thenApply` có thể được gắn trước khi future hoàn thành; callback chưa chạy khi chưa có giá trị.
5. `supplyAsync` giao phép tính thuần khiết cho executor; `join` lấy kết quả và có thể chặn caller.
6. `thenApply` và `thenApplyAsync` đều dùng callback nhưng **khác hợp đồng scheduling**.
7. Exception trong stage được biểu diễn thành **future thất bại**; `handle` biến nó thành dữ liệu fallback theo chính sách.
8. Data snapshot bảo vệ thao tác async trước việc caller sửa cấu trúc List **sau khi** scheduling.

```java
import java.math.BigInteger;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.List;
import java.util.Objects;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.Consumer;
import java.util.function.Function;
import java.util.function.IntUnaryOperator;
import java.util.function.Predicate;
import java.util.stream.Collectors;

public final class CallbackPurityAsyncDemo {
    private CallbackPurityAsyncDemo() {}

    static final class Order {
        private final String id;
        private final int quantity;
        private final long unitPriceCents;

        Order(String id, int quantity, long unitPriceCents) {
            this.id = Objects.requireNonNull(id, "id");
            if (id.trim().isEmpty()
                    || quantity <= 0
                    || unitPriceCents < 0L) {
                throw new IllegalArgumentException(
                        "Invalid order"
                );
            }
            this.quantity = quantity;
            this.unitPriceCents = unitPriceCents;
        }

        String id() { return id; }
        int quantity() { return quantity; }
        long unitPriceCents() { return unitPriceCents; }
    }

    static final class PricingRule {
        private final int minimumQuantity;
        private final int discountBasisPoints;

        PricingRule(int minimumQuantity, int discountBasisPoints) {
            if (minimumQuantity <= 0
                    || discountBasisPoints < 0
                    || discountBasisPoints > 10_000) {
                throw new IllegalArgumentException(
                        "Invalid pricing rule"
                );
            }
            this.minimumQuantity = minimumQuantity;
            this.discountBasisPoints = discountBasisPoints;
        }

        int minimumQuantity() { return minimumQuantity; }
        int discountBasisPoints() {
            return discountBasisPoints;
        }
    }

    static final class Quote {
        private final String orderId;
        private final long subtotalCents;
        private final long discountCents;
        private final long payableCents;

        Quote(String orderId, long subtotalCents, long discountCents) {
            this.orderId = Objects.requireNonNull(
                    orderId, "orderId"
            );
            if (subtotalCents < 0L
                    || discountCents < 0L
                    || discountCents > subtotalCents) {
                throw new IllegalArgumentException(
                        "Invalid quote"
                );
            }
            this.subtotalCents = subtotalCents;
            this.discountCents = discountCents;
            this.payableCents = Math.subtractExact(
                    subtotalCents, discountCents
            );
        }

        String orderId() { return orderId; }
        long subtotalCents() { return subtotalCents; }
        long discountCents() { return discountCents; }
        long payableCents() { return payableCents; }

        @Override
        public boolean equals(Object other) {
            if (this == other) return true;
            if (!(other instanceof Quote)) return false;
            Quote that = (Quote) other;
            return orderId.equals(that.orderId)
                    && subtotalCents == that.subtotalCents
                    && discountCents == that.discountCents
                    && payableCents == that.payableCents;
        }

        @Override
        public int hashCode() {
            return Objects.hash(
                    orderId, subtotalCents,
                    discountCents, payableCents
            );
        }

        @Override
        public String toString() {
            return orderId + ":discount=" + discountCents
                    + ",due=" + payableCents;
        }
    }

    // Hàm bậc cao ĐỒNG BỘ; gọi callback đúng hai lần.
    static int applyTwice(
            IntUnaryOperator operation, int value
    ) {
        Objects.requireNonNull(operation, "operation");
        return operation.applyAsInt(
                operation.applyAsInt(value)
        );
    }

    // Pure core: tính toán chỉ từ value objects được truyền.
    static boolean eligible(Order order, PricingRule rule) {
        return order.quantity() >= rule.minimumQuantity();
    }

    static Quote calculateQuote(Order order, PricingRule rule) {
        Objects.requireNonNull(order, "order");
        Objects.requireNonNull(rule, "rule");

        long subtotal = Math.multiplyExact(
                order.unitPriceCents(), (long) order.quantity()
        );

        // Tránh tràn tích subtotal * discountBasisPoints.
        BigInteger rawDiscount = BigInteger.valueOf(subtotal)
                .multiply(BigInteger.valueOf(
                        rule.discountBasisPoints()
                ))
                .divide(BigInteger.valueOf(10_000L));

        long discount = rawDiscount.longValueExact();
        return new Quote(order.id(), subtotal, discount);
    }

    static List<Quote> calculateQuotes(
            List<Order> orders, PricingRule rule
    ) {
        Objects.requireNonNull(orders, "orders");
        Objects.requireNonNull(rule, "rule");

        Predicate<Order> predicate =
                order -> eligible(order, rule);
        Function<Order, Quote> mapper =
                order -> calculateQuote(order, rule);

        List<Quote> result = orders.stream()
                .filter(predicate)
                .map(mapper)
                .collect(Collectors.toList());
        return Collections.unmodifiableList(
                new ArrayList<>(result)
        );
    }

    // Scheduling là trách nhiệm của lớp điều phối.
    static CompletableFuture<List<Quote>> calculateAsync(
            List<Order> source,
            PricingRule rule,
            ExecutorService executor
    ) {
        Objects.requireNonNull(source, "source");
        Objects.requireNonNull(rule, "rule");
        Objects.requireNonNull(executor, "executor");

        // Copy ở boundary để caller sửa cấu trúc sau đó
        // không thay đổi danh sách công việc đã nộp.
        // Nguồn phải ổn định trong khi copy.
        final List<Order> snapshot =
                Collections.unmodifiableList(
                        new ArrayList<>(source)
                );
        return CompletableFuture.supplyAsync(
                () -> calculateQuotes(snapshot, rule),
                executor
        );
    }

    static final class EventSource {
        private final List<Consumer<String>> listeners =
                new ArrayList<>();

        // Ví dụ ĐƠN LUỒNG: không có bảo đảm thread-safe.
        void subscribe(Consumer<String> callback) {
            listeners.add(Objects.requireNonNull(callback));
        }

        void fire(String event) {
            for (Consumer<String> callback : listeners) {
                callback.accept(event);
            }
        }
    }

    static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    public static void main(String[] args) {
        IntUnaryOperator pureDouble = x -> x * 2;
        check(applyTwice(pureDouble, 3) == 12,
                "Synchronous pure callback");

        AtomicInteger effects = new AtomicInteger();
        IntUnaryOperator effectfulDouble = x -> {
            effects.incrementAndGet();
            return x * 2;
        };
        check(applyTwice(effectfulDouble, 3) == 12,
                "Same numeric result");
        check(effects.get() == 2,
                "Effectful callback was invoked twice");

        EventSource events = new EventSource();
        List<String> received = new ArrayList<>();
        events.subscribe(received::add);
        check(received.isEmpty(),
                "Registering must not call listener");
        events.fire("ready");
        check(received.equals(Arrays.asList("ready")),
                "fire() invokes listener synchronously");
        events.fire("done");
        check(received.equals(Arrays.asList("ready", "done")),
                "Listener may be called more than once");

        CompletableFuture<Integer> pending =
                new CompletableFuture<>();
        AtomicInteger deferredCalls = new AtomicInteger();
        CompletableFuture<Integer> transformed =
                pending.thenApply(value -> {
                    deferredCalls.incrementAndGet();
                    return value * 2;
                });
        check(deferredCalls.get() == 0,
                "No input: callback has not run");
        check(!transformed.isDone(),
                "Dependent stage is still incomplete");
        pending.complete(7);
        check(transformed.join() == 14,
                "Deferred callback result");
        check(deferredCalls.get() == 1,
                "Callback invoked once on completion");

        PricingRule rule = new PricingRule(2, 1_000);
        List<Order> source = new ArrayList<>(Arrays.asList(
                new Order("O-1", 2, 1_000L),
                new Order("O-2", 1, 1_000L),
                new Order("O-3", 3, 2_000L)
        ));

        List<Quote> sync = calculateQuotes(source, rule);
        check(sync.size() == 2, "Filtering");
        check(sync.get(0).orderId().equals("O-1"),
                "First quote order");
        check(sync.get(0).discountCents() == 200L,
                "First discount");
        check(sync.get(1).orderId().equals("O-3"),
                "Second quote order");
        check(sync.get(1).discountCents() == 600L,
                "Second discount");

        ExecutorService executor =
                Executors.newSingleThreadExecutor();
        try {
            CompletableFuture<List<Quote>> future =
                    calculateAsync(source, rule, executor);

            // Thay đổi List nguồn SAU khi đã nộp công việc.
            // Chỉ là ví dụ đơn luồng tại caller; snapshot
            // được tạo trước khi supplyAsync.
            source.clear();

            List<Quote> async = future.join();
            check(sync.equals(async),
                    "Same pure core under async scheduling");

            CompletableFuture<Integer> count =
                    future.thenApply(List::size);
            check(count.join() == 2,
                    "thenApply transforms future value");

            CompletableFuture<Integer> asyncCount =
                    future.thenApplyAsync(List::size, executor);
            check(asyncCount.join() == 2,
                    "thenApplyAsync also transforms value");

            // thenCompose gộp hai giai đoạn Future thay vì
            // trả về CompletableFuture<CompletableFuture<Integer>>.
            CompletableFuture<Integer> composed =
                    CompletableFuture.completedFuture(5)
                            .thenCompose(n ->
                                    CompletableFuture.supplyAsync(
                                            () -> n * 3, executor
                                    ));
            check(composed.join() == 15,
                    "Flatten a future-returning callback");

            CompletableFuture<Integer> failed =
                    CompletableFuture.supplyAsync(() -> {
                        throw new IllegalStateException(
                                "Synthetic failure");
                    }, executor);
            CompletableFuture<Integer> recovered =
                    failed.handle((value, error) ->
                            error == null ? value : -1);
            check(recovered.join() == -1,
                    "handle sees exceptional completion");
        } finally {
            executor.shutdown();
        }

        System.out.println(
                "PASS: callback, purity, deferred, async");
    }
}
```

### 9.1. Biên dịch và chạy

```bash
javac -encoding UTF-8 CallbackPurityAsyncDemo.java
java CallbackPurityAsyncDemo
```

Nếu mọi phép kiểm tra đều đúng, chương trình in:

```text
PASS: callback, purity, deferred, async
```

### 9.2. Những điều chương trình **không** khẳng định

- Nó **không** đo tốc độ thực thi của sync so với async.
- Nó **không** khẳng định `thenApply` chạy trên thread nào; khi stage trước đã hoàn thành, callback có thể được thực thi bởi thread gọi hàm gắn stage hoặc thread hoàn thành future, theo hợp đồng của `CompletableFuture`.
- Nó **không** dùng `Thread.sleep` để chứng minh concurrent execution hay giả định callback đến sau một khoảng thời gian nhất định.
- `EventSource` cố ý **chỉ dành cho ví dụ đơn luồng**; không nên gọi `subscribe` và `fire` đồng thời mà chưa có cơ chế đồng bộ.
- `calculateAsync` chụp **cấu trúc danh sách** trước khi scheduling; nó không cung cấp snapshot nguyên tử nếu nguồn bị sửa đồng thời **trong khi copy**.
- Dữ liệu `Order` và `PricingRule` trong ví dụ là immutable, nên chia sẻ cho worker không làm đổi giá trị nghiệp vụ.
- Exception được khôi phục bằng `-1` chỉ là chính sách minh họa; trong hệ thống thật nên dùng kiểu kết quả/lỗi có nghĩa, không che mất thông tin thất bại tùy tiện.

### 9.3. Cùng logic, hai chế độ thực thi

`calculateQuotes` là một phép tính:

\[
\operatorname{calculateQuotes}:
(\mathrm{List<Order>},\mathrm{PricingRule})
\rightarrow\mathrm{List<Quote>}.
\]

Phương thức `calculateAsync` là một **adapter điều phối**:

\[
\operatorname{calculateAsync}:
(\mathrm{List<Order>},\mathrm{PricingRule},\mathrm{Executor})
\rightarrow\mathrm{Future<List<Quote>>}.
\]

Không nên gọi `calculateAsync` là pure function theo mọi nghĩa, vì bản thân scheduling/executor là một hành động điều phối có trạng thái. Nhưng **phép tính chạy bên trong** có thể thuần khiết và được tái sử dụng trong cả hai chế độ.

### 9.4. Một callback trả cùng số vẫn có thể mang tác dụng phụ

`pureDouble` và `effectfulDouble` đều trả `x * 2`. Chỉ `effectfulDouble` cập nhật `effects`. Nếu optimizer hoặc API thay đổi số lần gọi callback, **giá trị cuối** có thể giống nhưng **số lần tăng counter** khác. Đây là lý do không dùng `map` hoặc `peek` làm phương tiện audit bắt buộc.

### 9.5. Giá trị đã có và future của giá trị

`List<Quote>` là danh sách đã được tính. `CompletableFuture<List<Quote>>` là **đối tượng đại diện cho một phép tính có thể đang chờ/đang chạy/đã hoàn thành**, không phải một List được bọc “chỉ để khác kiểu”. Caller phải chọn cách tiếp tục bằng stage, xử lý thất bại hoặc chờ kết quả theo hợp đồng.

## 10. `CompletableFuture`: phân biệt callback biến đổi với chính sách scheduling

`CompletableFuture` cho phép xây **chuỗi công việc phụ thuộc nhau**. Những phương thức gắn callback có tên giống nhau nhưng hợp đồng **khác thời điểm và nơi thực thi**.

### 10.1. `thenApply`: biến đổi kết quả, không tự bảo đảm thread mới

```java
CompletableFuture<Integer> price =
        CompletableFuture.completedFuture(100);

CompletableFuture<Integer> discounted =
        price.thenApply(x -> x - 10);
```

Hàm `x -> x - 10` là callback. Khi stage `price` hoàn thành bình thường, nó biến đổi giá trị sang stage `discounted`. Theo chính sách của `CompletableFuture`, một hành động **không dùng hậu tố `Async`** có thể được thực hiện bởi thread hoàn thành stage trước hoặc thread khác gọi phương thức liên quan đến completion. **Không hứa thread riêng**.

Đặc biệt, khi `price` **đã hoàn thành**, việc gọi `thenApply` có thể khiến callback được thực thi ngay trong quá trình gắn stage. Vì vậy không được mặc định “đăng ký callback là luôn trả về trước khi callback chạy”.

### 10.2. `thenApplyAsync`: chọn một đường điều phối async

```java
CompletableFuture<Integer> discounted =
        price.thenApplyAsync(x -> x - 10, executor);
```

Ở đây `executor` quyết định nơi chạy hành động. Việc dùng `thenApplyAsync` với executor **xếp việc qua executor**, chứ không phải tự hứa luôn có một OS thread mới cho từng lời gọi. Nếu executor là single-thread executor, các action đi qua cùng worker theo chính sách của nó.

Không truyền executor:

```java
price.thenApplyAsync(x -> x - 10);
```

thì stage dùng cơ chế thực thi async mặc định của `CompletableFuture` (thường liên quan common pool theo tài liệu Java và điều kiện runtime). Với server application, ta thường cần **quyết định rõ executor** nhằm kiểm soát tài nguyên và tránh trộn workload I/O/blocking vào pool tính toán không thích hợp.

### 10.3. `thenCompose`: callback trả về một future

Giả sử một thao tác trả:

```java
CompletableFuture<Customer> loadCustomer(String id);
CompletableFuture<Quote> makeQuote(Customer customer);
```

`Customer` và `Quote` là kiểu giả định trong ví dụ API. Câu hỏi là: sau khi load customer hoàn thành, tiếp tục make quote như thế nào?

```java
CompletableFuture<Quote> quote =
        loadCustomer(id).thenCompose(
                customer -> makeQuote(customer)
        );
```

Nếu dùng `thenApply`:

```java
CompletableFuture<CompletableFuture<Quote>> nested =
        loadCustomer(id).thenApply(
                customer -> makeQuote(customer)
        );
```

ta có **future lồng future**. `thenCompose` giúp flatten một bước. Đây là một sự liên hệ thực tế với `flatMap`/**Monad** trong FP: callback tạo **giá trị trong ngữ cảnh bất đồng bộ** và phép hợp thành giữ ngữ cảnh đó.

**Quan trọng:** `thenCompose` **không tự tạo thao tác bất đồng bộ từ hư không**. Việc `makeQuote` trả một Future thường nghĩa là nó tự sử dụng một cơ chế completion/scheduling; `thenCompose` điều phối kết quả đó. Dạng `thenComposeAsync` có quy tắc scheduling cho **hành động compose** khác `thenCompose`.

### 10.4. `thenAccept`, `thenRun` và `whenComplete`

| Phương thức | Callback nhận gì? | Stage nhận gì từ callback? | Tình huống dùng |
|---|---|---|---|
| `thenApply(f)` | Giá trị `T` | Giá trị mới `R` | Biến đổi thuần khiết |
| `thenCompose(f)` | `T` | `CompletionStage<R>` được hợp nhất | Chuỗi hai thao tác async |
| `thenAccept(action)` | Giá trị `T` | `Void` | Tiêu thụ/kết thúc một nhánh |
| `thenRun(action)` | Không nhận kết quả `T` | `Void` | Chạy action khi hoàn thành bình thường |
| `whenComplete(action)` | Giá trị **hoặc** lỗi | Giữ kết quả chính, nhưng action có thể tác động exceptional completion | Quan sát/cleanup |
| `handle(fn)` | Giá trị **và** throwable (một trong hai có thể null theo trạng thái) | Giá trị mới `R` | Ánh xạ cả thành công và lỗi |
| `exceptionally(fn)` | Lỗi | Giá trị thay thế `T` | Fallback khi lỗi |

Không dùng các callback loại `Consumer`/`whenComplete` làm một cơ chế đảm bảo I/O **exactly once**. Chúng là continuation gắn vào future, không phải transactional outbox.

### 10.5. `join()` làm caller chờ

```java
CompletableFuture<Quote> future = makeQuoteAsync(order);
Quote quote = future.join();
```

`join()` có thể chặn thread gọi cho tới khi future hoàn thành. Nó không “làm callback trở nên đồng bộ ngay từ đầu”; nó tạo một **điểm đồng bộ hóa** trong dòng điều khiển caller.

`join` khi kết quả thất bại có thể ném `CompletionException` với nguyên nhân tương ứng, trong khi `get()` dùng checked exceptions `ExecutionException`/`InterruptedException` theo contract của `Future`. Phải xử lý khác biệt đó trong API shell.

### 10.6. Không block trên chính executor duy nhất đang cần để hoàn thành

Một dạng deadlock:

```java
// PHẢN VÍ DỤ: single-thread executor.
executor.execute(() -> {
    CompletableFuture<Integer> nested =
            CompletableFuture.supplyAsync(
                    () -> 42, executor);
    int result = nested.join(); // Có thể chờ vô hạn.
});
```

Worker duy nhất đang chạy callback ngoài và **đợi** tác vụ mới được xếp vào chính executor ấy. Tác vụ trong queue không có worker rảnh để chạy. Không nên gọi `join`/`get` bất cẩn trong callback đang chiếm tài nguyên cần để hoàn tất tương lai nó đang chờ.

**Giải pháp thiết kế:** hợp thành các future bằng `thenCompose` và trả future cho tầng ngoài thay vì block; hoặc có kiến trúc executor độc lập/chính sách tránh vòng chờ nếu thực sự cần blocking.

## 11. Callback và quyền kiểm soát: ai gọi, khi nào, bao nhiêu lần?

Khi ta viết một hàm và gọi trực tiếp, caller kiểm soát **thời điểm gọi**. Khi truyền callback vào API, ta chuyển một phần quyền kiểm soát cho **bên nhận**.

Đây là một dạng *inversion of control*:

```text
Gọi trực tiếp:
  main -> calculate(x) -> return

Truyền callback:
  main -> register(callback) -> return
                    |
                    v
           API/framework quyết định
           khi nào gọi callback
```

Nhưng không phải callback nào cũng được **lưu**. `apply(f,x)` có thể gọi ngay rồi trả về. Tên *inversion of control* mô tả việc **bên nhận quyết định cách sử dụng hàm**, không chứng minh luôn có delayed execution.

### 11.1. Một checklist hợp đồng callback

Khi thiết kế hoặc review API nhận callback, nên trả lời:

1. Callback chạy **ngay trong lời gọi đăng ký**, khi caller tiêu thụ, hay sau một sự kiện?
2. Nó chạy **bao nhiêu lần**: đúng một, tối đa một, không xác định, hay mỗi sự kiện?
3. Nó chạy **ở thread nào** hoặc executor do ai cấp?
4. Có thể **chạy đồng thời** nhiều invocation của cùng callback không?
5. Có bảo đảm **thứ tự callback** không?
6. Nếu callback **ném exception**, nơi nào nhận lỗi?
7. Có được **unregister/hủy** không? Hủy có chặn callback đã bắt đầu không?
8. Bên nhận giữ callback **bao lâu**; có rủi ro memory leak không?
9. Có thể **gọi lại khi retry** không? Hành động side effect có idempotent không?
10. Callback nhận dữ liệu **bất biến/snapshot** hay reference mutable có thể thay đổi?
11. Có được gọi lại API đăng ký ngay **từ trong callback** không (*reentrancy*)?
12. Caller có thể đã bị đóng/hủy trước khi callback được gọi không?

Nếu API thiếu những cam kết quan trọng, không nên “đoán” chỉ dựa trên kinh nghiệm với một framework khác.

### 11.2. Callback chạy **trước khi register trả về** là tình huống hợp lệ

```java
static void onValueReady(
        int value, java.util.function.IntConsumer callback
) {
    callback.accept(value); // gọi ngay.
}
```

Một số API có thể gọi callback ngay nếu dữ liệu **đã có sẵn**, nhưng trì hoãn nếu dữ liệu chưa có. Nếu caller chỉ khởi tạo một biến **sau khi đăng ký** và callback dùng biến đó, sẽ có race/lỗi reentrancy. Thiết kế cần xử lý cả hai đường.

### 11.3. Callback được gọi từ callback khác

```java
static int mapped(
        int input,
        java.util.function.IntUnaryOperator first,
        java.util.function.IntUnaryOperator second
) {
    return second.applyAsInt(first.applyAsInt(input));
}
```

Đây là hợp thành **đồng bộ**. Mọi lỗi hoặc tác dụng phụ của `first` xảy ra trước khi `second` được gọi. Nếu `first` ném exception, `second` không chạy. Không nên chuyển các callback có I/O vào parallel execution rồi xem đó là refactor tương đương.

### 11.4. Không coi `void callback` là xác nhận thành công

```java
interface SaveCallback {
    void completed();
}
```

Thiết kế này không biểu diễn **thất bại**. Nếu thao tác I/O có thể lỗi, cần:

```java
interface SaveCallback {
    void completed(SaveResult result);
}
```

với `SaveResult` có thể chứa thành công/thất bại có kiểu, hoặc dùng `CompletionStage<SaveResult>`. Nếu dùng cả `onSuccess` và `onError` riêng, phải quy định **hai nhánh loại trừ và số lần gọi**, tránh cả hai được gọi hoặc không nhánh nào được gọi dù thao tác đã kết thúc.

## 12. Capture và closure: giá trị được giữ hay trạng thái được chia sẻ?

Một lambda có thể đọc những biến nằm ngoài danh sách tham số của nó. Java yêu cầu biến local được capture là **final hoặc effectively final**. Tuy vậy, chính đối tượng được trỏ tới có thể mutable.

### 12.1. Capture biến immutable

```java
final int offset = 7;
java.util.function.IntUnaryOperator addOffset =
        x -> x + offset;
```

Với `int offset` đã chốt, cùng `x` cho cùng output, không cần trạng thái ngoài. Callback có thể được coi là phép tính thuần khiết theo `x` với một tham số đã được giữ cố định.

### 12.2. Capture object mutable

```java
final int[] offset = { 7 };
java.util.function.IntUnaryOperator addOffset =
        x -> x + offset[0];

System.out.println(addOffset.applyAsInt(10)); // 17.
offset[0] = 9;
System.out.println(addOffset.applyAsInt(10)); // 19.
```

Biến `offset` là final reference; **phần tử array vẫn có thể thay đổi**. Trong thực tế, mẫu array một phần tử làm “hộp mutable” để lambda sửa được counter là dấu hiệu nên xét lại ownership/purity.

### 12.3. Snapshot một giá trị trước khi tạo callback

```java
int captured = offset[0];
java.util.function.IntUnaryOperator stable =
        x -> x + captured;

offset[0] = 100;
System.out.println(stable.applyAsInt(10)); // 19.
```

`captured` bằng 9 khi tạo callback, nên kết quả tiếp tục là 19. Đây là **snapshot giá trị primitive**. Nếu capture một `List` hoặc object mutable, cần defensive copy/immutable value thích hợp; chỉ copy reference không tạo snapshot sâu.

### 12.4. Callback sống lâu hơn phạm vi nghiệp vụ

Một listener được lưu trong event source có thể **giữ reference tới object mà lambda capture**, ngăn garbage collector giải phóng object đó. Ví dụ:

```java
// Pseudocode: globalBus lưu listener lâu dài.
globalBus.subscribe(event -> this.handle(event));
```

Lambda capture `this`, nên nếu `globalBus` sống lâu hơn màn hình/đối tượng hiện tại, có thể gây memory leak. Cần hợp đồng `unsubscribe`, quản lý lifecycle hoặc weak reference nếu framework và use case phù hợp.

**Không thể kết luận mọi lambda capture `this` đều gây leak**: nó phụ thuộc nơi lưu callback, khả năng hủy và thời gian sống của các đối tượng.

## 13. Callback đồng thời và rủi ro shared mutable state

Một callback có thể đúng khi chạy tuần tự nhưng sai khi API gọi đồng thời:

```java
java.util.List<Integer> output =
        new java.util.ArrayList<>();

numbers.parallelStream()
        .forEach(number -> output.add(number));
```

`ArrayList` không an toàn cho nhiều worker `add` đồng thời; kết quả có thể thiếu phần tử, lỗi hoặc có thứ tự không mong muốn. Đổi vòng lặp đồng bộ thành `parallelStream().forEach(...)` không phải refactor ngữ nghĩa vô hại.

### 13.1. Dùng collector đúng mục tiêu

```java
java.util.List<Integer> doubled = numbers.parallelStream()
        .map(x -> x * 2)
        .collect(java.util.stream.Collectors.toList());
```

Với nguồn có **encounter order** như `List` và phép `map` thuần khiết, collector của Stream chịu trách nhiệm tạo/gộp cấu trúc kết quả theo hợp đồng. Điều này khác việc nhiều thread tự gọi `add` lên cùng một List ngoài.

Không nên diễn giải rằng `Collectors.toList()` luôn trả một List immutable hoặc một kiểu List cụ thể; API không hứa điều đó.

### 13.2. `AtomicInteger` là an toàn ở thao tác, không pure

```java
java.util.concurrent.atomic.AtomicInteger counter =
        new java.util.concurrent.atomic.AtomicInteger();

numbers.parallelStream().forEach(
        n -> counter.incrementAndGet());
```

`incrementAndGet` có tính atomic đối với bộ đếm. Nhưng callback **ghi shared state**, nên không pure; số thứ tự tăng tương ứng với từng phần tử không xác định theo encounter order. Nếu cần **đếm số phần tử**, `numbers.parallelStream().count()` rõ nghĩa hơn và có thể được API tối ưu.

### 13.3. Side effect trong `Stream.peek` không phải cơ chế nghiệp vụ

```java
numbers.stream()
        .peek(n -> auditPort.record(n))
        .count();
```

Trong đó `auditPort` là cổng I/O giả định. Theo các tối ưu hợp lệ của Stream (đặc biệt khi có thể suy được số phần tử từ nguồn), một số callback trung gian như `peek` **có thể không được gọi** dù terminal operation trả kết quả đúng. Short-circuit và parallel execution còn làm thay đổi số lần/thứ tự gọi trong những pipeline khác.

Vì vậy, **không dùng `peek` để bảo đảm audit, gửi thông báo hoặc ghi database cho mọi phần tử**. Hãy tách phép tính thuần khiết và bước I/O có hợp đồng riêng.

### 13.4. Visibility và dữ liệu chụp tại ranh giới

Một callback chạy ở thread khác không tự bảo đảm việc đọc nhiều trường mutable thấy **cùng phiên bản logic**. Một `AtomicReference<ImmutableConfig>` có thể dùng để công bố một snapshot hoàn chỉnh. Nhưng nếu callback gọi `currentConfig.get()` nhiều lần, các lời gọi vẫn có thể thấy các version khác nhau.

Đọc snapshot **một lần** ở shell, rồi capture một value object bất biến sẽ giúp callback xử lý cùng input, miễn việc tạo/công bố snapshot tuân thủ Java Memory Model và ranh giới I/O.

## 14. Exception và thất bại: đồng bộ và bất đồng bộ có đường báo khác nhau

Một callback có thể ném lỗi dù nó là pure callback hoặc callback có tác dụng phụ. Điều quan trọng là **lỗi được chuyển ra đâu**.

### 14.1. Callback đồng bộ có thể ném thẳng ra caller

```java
static int execute(
        int value,
        java.util.function.IntUnaryOperator callback
) {
    return callback.applyAsInt(value);
}

try {
    execute(-1, x -> {
        if (x < 0) {
            throw new IllegalArgumentException("negative");
        }
        return x * 2;
    });
} catch (IllegalArgumentException expected) {
    // Bắt ở lời gọi execute.
}
```

Đoạn này dùng một lỗi **xác định theo input**. Bản thân phép kiểm tra và ném exception không có I/O ẩn; một hệ thống vẫn có thể chọn trả `Result` thay vì exception để dễ hợp thành.

### 14.2. Callback trong future bị lỗi làm stage thất bại

```java
CompletableFuture<Integer> future =
        CompletableFuture.completedFuture(-1)
                .thenApply(x -> {
                    if (x < 0) {
                        throw new IllegalArgumentException(
                                "negative");
                    }
                    return x * 2;
                });
```

`future` được hoàn thành **exceptionally**. Khi gọi `join()`, caller có thể nhận `CompletionException` chứa nguyên nhân thực tế. Một `try/catch` quanh việc **đăng ký stage** không phải cách tổng quát để nhận thất bại xảy ra **sau khi phương thức đăng ký đã trả về**.

### 14.3. Xử lý thất bại như dữ liệu

```java
CompletableFuture<Integer> result =
        future.handle((value, error) -> {
            if (error != null) {
                return -1; // Chính sách fallback minh họa.
            }
            return value;
        });
```

Trong hệ thống thực, trả `-1` có thể nhập nhằng với giá trị hợp lệ. Một thiết kế tốt hơn là:

```text
Result<Quote, QuoteError> =
    Success(Quote)
  | Failure(QuoteError)
```

Đây là mô hình **Result**; Java 8 chuẩn **không có generic `Result<T,E>`**. Ứng dụng có thể tự định nghĩa hoặc dùng thư viện có hợp đồng phù hợp. Quan trọng là **không che timeout thành “không tìm thấy” hoặc “giá bằng 0”**.

### 14.4. `whenComplete` để quan sát, `handle` để biến đổi cả thành công/lỗi

```java
CompletableFuture<Integer> observed =
        future.whenComplete((value, error) -> {
            // Ví dụ: telemetry hoặc cleanup; có hiệu ứng.
        });

CompletableFuture<String> classified =
        future.handle((value, error) ->
                error == null ? "OK" : "FAILED");
```

`whenComplete` thường giữ kết quả/exception của stage trước nếu action không ném lỗi, còn `handle` tạo **kết quả mới** từ cả đường thành công và thất bại. Không nên tưởng rằng gắn `whenComplete` rồi không làm gì là đã xử lý lỗi.

### 14.5. Ngoại lệ trong callback xử lý lỗi

Nếu callback của `handle` hoặc `whenComplete` tự ném exception, stage tiếp theo cũng có thể hoàn thành thất bại theo chính sách của API. Khi thiết kế một error handler, cần hỏi **nó được phép ném lỗi mới không**, và caller có biết cách quan sát lỗi ấy không.

### 14.6. Callback có thể không được gọi vì stage trước thất bại

```java
CompletableFuture<Integer> failed =
        new CompletableFuture<>();

CompletableFuture<Integer> mapped =
        failed.thenApply(x -> x * 2);

failed.completeExceptionally(
        new IllegalStateException("load failed"));
```

`mapped` không gọi mapper `x -> x * 2` vì không có giá trị thành công; stage phụ thuộc sẽ thất bại. Vì vậy không dùng mapper thuần của `thenApply` làm nơi “phải chạy cleanup bất kể thành công/thất bại”.

## 15. Retry: callback có thể được gọi nhiều lần

Một hệ thống có thể chạy lại callback khi bị lỗi tạm thời:

```java
static <T> T retryOnce(
        java.util.function.Supplier<T> task
) {
    try {
        return task.get();
    } catch (RuntimeException first) {
        return task.get(); // Có thể gọi lần hai.
    }
}
```

Đây chỉ là **ví dụ đồng bộ tối giản** để thấy số lần gọi; không phải retry policy production: không phân loại lỗi, không giới hạn theo thời gian, không jitter/backoff và không xử lý interrupt.

### 15.1. Callback thuần khiết thường dễ retry hơn

Nếu `task` chỉ tính `square(7)` từ giá trị bất biến, gọi hai lần tạo cùng kết quả và không ghi trạng thái ngoài. Việc retry có thể gây thêm chi phí CPU nhưng không làm phát sinh hai lần gửi tiền.

### 15.2. Callback I/O có thể tạo hiệu ứng trước khi ném lỗi

```java
retryOnce(() -> {
    remotePayment.charge(paymentRequest);
    return receipt;
});
```

`remotePayment`, `paymentRequest` và `receipt` là các thành phần giả định. Nếu lần đầu **đã trừ tiền** nhưng response bị timeout, callback có thể ném lỗi và lần hai **trừ thêm**. Đây là vấn đề **at-least-once invocation**, cần giao thức idempotency/transaction/reconciliation từ hệ thống nhận.

**Không có API callback hoặc Future nào tự tạo exactly-once business effect** chỉ vì lời gọi được đóng gói trong lambda.

### 15.3. Định nghĩa ranh giới retry

Một thiết kế tốt cần biết:

- Lỗi nào được retry, lỗi nào không?
- Có giới hạn số lần và thời gian không?
- Khi client hủy, retry có tiếp tục không?
- Dùng cùng request ID/idempotency key hay tạo mới?
- Callback có giữ state từ lần trước không?
- Có cần nhận diện tình huống **thành công ở server nhưng thất bại ở client** không?

Nếu một callback được đưa vào hàm `retry`, hãy xem nó như **có thể được gọi nhiều lần**, trừ khi hợp đồng bảo đảm khác.

### 15.4. Memoization và retry khác nhau

**Memoization** cố gắng dùng lại kết quả cho cùng input. **Retry** chủ động thực hiện lại thao tác sau thất bại. Với callback thuần khiết, cả hai đều dễ suy luận; với callback đọc trạng thái live hoặc gây I/O, hai cơ chế có thể tạo kết quả khác nhau hoặc hiệu ứng trùng.

## 16. Cancellation và timeout: hủy Future không phải hủy mọi side effect

Một `CompletableFuture` biểu diễn trạng thái hoàn thành của một phép tính, nhưng **hủy future** và **dừng tác vụ thực tế** không phải cùng khái niệm.

### 16.1. `cancel` không tự bảo đảm worker ngừng chạy

```java
CompletableFuture<Integer> future =
        CompletableFuture.supplyAsync(
                () -> longRunningCalculation(),
                executor
        );

boolean cancelled = future.cancel(true);
```

`longRunningCalculation` là phép tính giả định. `CompletableFuture.cancel` có chính sách riêng: đối số `mayInterruptIfRunning` **không dùng để điều khiển xử lý**, vì cơ chế của CompletableFuture không dùng interruption để điều khiển việc thực thi các computation theo cách `FutureTask` có thể làm. Worker có thể vẫn đang chạy; tác dụng phụ đã xảy ra **không tự được hoàn tác**.

Nếu cần hủy một tác vụ đang làm việc thật, phải thiết kế **cooperative cancellation**, resource closing, interrupt handling hoặc API hủy chuyên biệt theo loại executor/IO.

### 16.2. Một deadline không làm thao tác đã gửi biến mất

Giả sử shell có chính sách “người dùng chờ tối đa 2 giây”:

```text
0s: gửi request thanh toán
2s: client hết thời gian chờ và hiển thị timeout
3s: server trả kết quả đã commit
```

Timeout ở caller **không chứng minh server chưa thực hiện giao dịch**. Cần idempotency key, trạng thái giao dịch và cơ chế tra cứu lại. Không nên gán nghĩa “failed, safe to retry blindly” chỉ từ việc một future timeout.

### 16.3. Java 8 và các tiện ích timeout

`CompletableFuture.orTimeout` và `completeOnTimeout` được bổ sung ở **Java 9**, **không phải Java 8**. Trong Java 8, có thể dùng `get(timeout, unit)` để giới hạn **thời gian thread caller đợi**, hoặc tổ chức timeout bằng scheduler riêng. Nhưng `get(timeout)` ném `TimeoutException` cho caller **không tự cancel** computation.

```java
try {
    Quote quote = future.get(
            2, java.util.concurrent.TimeUnit.SECONDS
    );
} catch (java.util.concurrent.TimeoutException timeout) {
    // Hết thời gian chờ; chưa suy ra công việc đã dừng.
}
```

Đây là snippet rút gọn: `Future.get` còn ném `InterruptedException` và `ExecutionException`, nên code thực tế phải xử lý hoặc khai báo chúng. Nếu thread bị interrupt, thường phải bảo toàn chính sách interrupt và cleanup thích hợp.

### 16.4. Listener lifecycle

Một callback sự kiện được đăng ký có thể tiếp tục nhận event cho đến khi:

- Bên nhận cho phép unregister và ta gọi unsubscribe.
- Object/event source được giải phóng.
- Framework đóng subscription/scope.

Nếu API có subscription handle:

```java
Subscription subscription =
        eventSource.subscribe(this::handleEvent);

// Khi owner không còn sống:
subscription.close();
```

`Subscription`/`eventSource` là interface giả định. Hợp đồng phải nêu `close` có loại bỏ callback **đã được xếp queue nhưng chưa chạy** hay không; không thể suy từ tên `close`.

## 17. Callback đăng ký, callback gọi lại và reentrancy

**Reentrancy** xảy ra khi một thao tác đang chạy và trong quá trình ấy lại bị gọi vào trước khi lời gọi ban đầu kết thúc. Callback đồng bộ có thể kích hoạt tình huống này:

```java
// PHẢN VÍ DỤ về cấu trúc API:
statefulService.update(value, updated -> {
    statefulService.update(updated, again -> {
        // Có thể tái nhập cùng service đang xử lý.
    });
});
```

Nếu `update` đang giữ lock hoặc trạng thái “đang cập nhật”, callback gọi lại `update` có thể dẫn đến deadlock, recursion không giới hạn hoặc invariant tạm thời bị quan sát. Không được giả định callback **luôn chạy sau khi service đã thoát khỏi hàm đăng ký**.

### 17.1. Không gọi callback khi object đang ở trạng thái nửa chừng, nếu hợp đồng không cho phép

```java
// PHẢN VÍ DỤ:
this.current = partialState;
callback.accept(partialState); // Callback có thể gọi lại service.
this.current = completedState;
```

Nếu callback reenter và đọc `this.current`, nó thấy `partialState`. Một thiết kế an toàn hơn là **xây dữ liệu hoàn chỉnh bất biến trước**, công bố theo giao thức phù hợp, rồi gọi callback tại điểm có invariant ổn định hoặc định nghĩa rõ trạng thái tạm.

### 17.2. Không giữ lock xuyên qua callback ngoài nếu có thể tránh

Nếu gọi **hàm do caller cung cấp** trong lúc đang giữ lock, callback có thể block, reenter hoặc lấy lock theo thứ tự khác, dẫn đến deadlock/latency không kiểm soát. Một pattern thường được cân nhắc:

```text
lock
  cập nhật invariant
  chụp event/snapshot bất biến
unlock

gọi callback(event)
```

Tuy nhiên, việc dời callback ra ngoài lock **có thể thay đổi thứ tự sự kiện** khi có nhiều thread. Nếu nghiệp vụ cần thứ tự tổng quát, thiết kế thêm hàng đợi, sequence number hoặc giao thức công bố có kiểm soát. Không có một thủ thuật “luôn gọi sau unlock” bảo đảm mọi thuộc tính.

### 17.3. Callback có thể unregister chính nó

Một listener có thể muốn hủy đăng ký trong lúc xử lý:

```java
// Pseudocode:
Subscription s = eventBus.subscribe(event -> {
    if (event.isFinal()) {
        // Có thể unsubscribe trong callback?
    }
});
```

Nếu danh sách listener bị sửa trong lúc duyệt, có thể gặp `ConcurrentModificationException` hoặc bỏ sót callback tùy implementation. API event source phải định nghĩa **chính sách sửa danh sách listeners khi dispatch** và các bảo đảm thread-safe. Chương trình mẫu `EventSource` cố ý không hỗ trợ concurrent mutation hoặc unsubscribe.

## 18. Thứ tự và số lần callback là một phần hợp đồng

Một API streaming hoặc callback event không nhất thiết bảo đảm **thứ tự thực thi** bằng **thứ tự kết quả**.

### 18.1. Encounter order và execution order

Với ordered source `List`:

```java
List<Integer> doubled = numbers.parallelStream()
        .map(x -> x * 2)
        .collect(Collectors.toList());
```

Kết quả trong `doubled` giữ **encounter order** theo hợp đồng của ordered Stream/collector phù hợp, nhưng callback `x -> x * 2` có thể chạy trên các worker khác nhau theo thứ tự không tuần tự.

Không dùng `Thread.currentThread().getName()` hoặc println bên trong `map` làm bằng chứng thứ tự nghiệp vụ. Log có thể xen kẽ dù kết quả cuối có thứ tự.

### 18.2. `forEach` và `forEachOrdered`

```java
numbers.parallelStream()
        .forEach(System.out::println); // Không hứa encounter order.

numbers.parallelStream()
        .forEachOrdered(System.out::println); // Theo encounter order.
```

`forEachOrdered` có ràng buộc về encounter order nếu nguồn có thứ tự; điều đó có thể **giảm lợi ích song song**. Cả hai vẫn có side effect in console; không nên dùng println làm business logic cần exactly once khi hệ thống có lỗi/retry.

### 18.3. Short-circuit có thể bỏ không gọi callback

```java
boolean any = numbers.stream()
        .anyMatch(x -> x > 5);
```

`anyMatch` có thể dừng khi tìm thấy một phần tử phù hợp. Không nên gắn side effect “xử lý tất cả phần tử” vào predicate vì API **không hứa sẽ duyệt toàn bộ nguồn**. Với Stream song song, một số phần tử có thể đã được đánh giá dù kết quả có thể được xác định từ phần tử khác; API không bảo đảm tập phần tử callback đã chạy đúng như traversal tuần tự.

### 18.4. Callback được gọi nhiều lần vì retry hoặc event, không phải vì functional interface

`Consumer<Event>` không tự quy định số lần `accept`. Sự kiện click có thể kích hoạt nhiều lần, retry có thể gọi lại, hay service có thể từ chối lời đăng ký. Chọn kiểu dữ liệu đúng chỉ là **bước đầu**; API phải ghi rõ **lifecycle, completion và số lần gọi**.

## 19. Bất đồng bộ, song song và không chặn thread

Ba khái niệm này thường bị gộp làm một:

**Bất đồng bộ (asynchronous):** client bắt đầu/đăng ký công việc rồi có thể tiếp tục thực hiện bước khác; kết quả được báo qua callback, future, event hoặc cơ chế completion khác.

**Song song (parallel):** nhiều phần công việc có thể **thực thi đồng thời trên nhiều tài nguyên xử lý**. Một executor nhiều worker hoặc parallel stream có thể cho phép parallelism, nhưng overhead và ràng buộc thứ tự còn quan trọng.

**Không chặn (non-blocking):** thao tác không khiến thread caller đợi **tại thời điểm đó** hoặc sử dụng cơ chế I/O không chiếm thread khi chờ, tùy định nghĩa API. Một hàm trả Future nhanh có thể vẫn chạy **blocking I/O trên worker thread**.

### 19.1. Future không chứng minh I/O bên dưới là non-blocking

```java
CompletableFuture<Report> future =
        CompletableFuture.supplyAsync(
                () -> blockingRepository.loadReport(),
                ioExecutor
        );
```

`blockingRepository` và `ioExecutor` là các thành phần giả định. Caller thường không bị chặn khi scheduling thành công, nhưng worker của `ioExecutor` có thể bị giữ trong lúc chờ database. **Đưa blocking I/O lên thread pool không biến driver I/O thành non-blocking**.

### 19.2. CPU-bound và I/O-bound cần chính sách khác nhau

- **CPU-bound:** phép tính thuần, tiêu tốn CPU; lượng worker thường liên quan số CPU cores và đặc tính workload.
- **I/O-bound:** worker có thể chờ mạng/đĩa; cần quản lý pool, kết nối, deadline và queue/backpressure.
- **UI/event loop:** thường không nên thực thi tính toán nặng hoặc blocking I/O trên thread chuyên xử lý sự kiện.

Không có một executor chung phù hợp mọi workload; thread pool có thể quá tải khi đẩy hàng nghìn callback blocking mà không giới hạn.

### 19.3. Callback không tự cung cấp backpressure

Một nguồn sự kiện có thể phát 100.000 event/giây; listener tiêu thụ được 5.000 event/giây. Nếu mỗi event lập tức schedule một callback, queue có thể tăng không giới hạn.

```text
Producer: 100,000 events/s
        |
        v
Queue (tăng liên tục nếu không có giới hạn)
        |
        v
Consumer: 5,000 events/s
```

Cần một chính sách **giới hạn hàng đợi, từ chối, batch, drop/coalesce, demand hoặc backpressure** theo yêu cầu. Việc API dùng callback hay CompletableFuture **không tự giải quyết kiểm soát tốc độ**.

### 19.4. Asynchronous overhead không phải lúc nào có lợi

Với phép tính `x -> x + 1`, scheduling từng phần tử lên executor có thể đắt hơn nhiều so với thực hiện ngay. Nếu thao tác rất nhỏ, tạo hàng nghìn `CompletableFuture` có thể làm tăng allocation, queue contention và context switching.

**Chọn async khi cần điều phối, responsiveness hoặc concurrency có ý nghĩa**, không chỉ vì nó “hiện đại hơn” callback đồng bộ.

## 20. Tách functional core và imperative shell khi dùng callback

Một kiến trúc dễ suy luận có hai phần:

```text
       IMPERATIVE SHELL
     đọc config, DB, clock
              |
              v
       immutable snapshots
              |
              v
         FUNCTIONAL CORE
       pure eligibility/quote
              |
              v
        Result / Decision
              |
              v
       IMPERATIVE SHELL
     lưu, gửi, audit, retry
```

Callback vẫn xuất hiện ở cả hai phía, nhưng **hợp đồng khác nhau**.

### 20.1. Callback của pure core

```java
static <T, R> java.util.List<R> mapList(
        java.util.List<T> source,
        java.util.function.Function<? super T, ? extends R> mapper
) {
    java.util.List<R> result = new java.util.ArrayList<>();
    for (T item : source) {
        result.add(mapper.apply(item));
    }
    return java.util.Collections.unmodifiableList(result);
}
```

Hàm bậc cao `mapList` **có thể hành xử như phép tính thuần khiết** nếu:

- Source và các phần tử ổn định trong lúc duyệt.
- Mapper thuần khiết.
- Không làm lộ một accumulator mutable trước khi kết thúc.
- Kết quả mới không cho caller sửa ảnh hưởng ngược lên dữ liệu đầu vào; nếu phần tử đầu ra mutable và chia sẻ, phải xét thêm ownership.

Vì `Function` **không mã hóa purity**, chữ ký Java trên không thể bảo đảm điều kiện thứ hai ở compile time. Một cách dùng là **ghi rõ contract callback** và kiểm tra qua code review/test.

### 20.2. Callback của shell

```java
// API giả định với kết quả bất đồng bộ.
paymentGateway.submitPayment(
        request,
        result -> paymentLog.record(result)
);
```

`paymentGateway` và `paymentLog` là các port I/O. Callback này có tác dụng phụ; phải định nghĩa chính sách lỗi, retry/idempotency và vị trí thread thực thi. Nếu ghi log audit quan trọng thất bại, chương trình cần một cơ chế đảm bảo (ví dụ transaction/outbox phù hợp), không chỉ hy vọng callback luôn chạy.

### 20.3. Callback thuần có thể được dùng ở cả hai chế độ

```java
java.util.function.Function<Order, Quote> compute =
        order -> calculateQuote(order, rule);

Quote immediate = compute.apply(order);

CompletableFuture<Quote> later =
        CompletableFuture.supplyAsync(
                () -> compute.apply(order),
                executor
        );
```

`Order`, `Quote`, `rule` và `calculateQuote` là các thành phần từ bài toán ở phần 9. **Cùng phép tính được tái sử dụng**, còn scheduling do caller quyết định.

### 20.4. Một dependency được tiêm chưa chắc là một giá trị thuần

```java
static boolean eligible(
        Order order,
        java.util.function.Supplier<PricingRule> currentRule
) {
    return order.quantity()
            >= currentRule.get().minimumQuantity();
}
```

Nếu `currentRule.get()` đọc cấu hình live, phép tính vẫn có input ẩn theo **nội dung mutable được đọc tại thời điểm gọi**. Việc truyền một `Supplier` có thể giúp **kiểm thử bằng fake**, nhưng không tự biến logic thành pure.

Một lựa chọn rõ hơn:

```java
PricingRule snapshot = ruleProvider.currentSnapshot();
boolean accepted = eligible(order, snapshot);
```

Trong đó `eligible(Order,PricingRule)` là pure core đã có, còn `currentSnapshot()` là phép đọc effectful ở shell.

### 20.5. Function interface là kiểu hình dạng, không phải hệ hiệu ứng

Những ngôn ngữ/thư viện khác có thể phân biệt `IO<A>`, `Task<A>`, `Future<A>` hay effect types để truyền đạt thao tác phụ thuộc môi trường. Java `Function<T,R>` và `Supplier<T>` **chỉ định hình dạng lời gọi**, không ghi rõ “không có I/O”. Đừng đặt quá nhiều kỳ vọng vào type system mà mình chưa thiết kế.

## 21. Kiểm thử callback xác định mà không phụ thuộc `Thread.sleep`

Kiểm thử asynchronous behavior dễ trở thành flaky nếu dựa trên “chờ 100 ms rồi hy vọng callback đã chạy”. Nên có các **điểm điều phối xác định**:

### 21.1. Kiểm thử callback đồng bộ bằng danh sách sự kiện

```java
java.util.List<String> events = new java.util.ArrayList<>();

events.add("before");
twice(5, x -> events.add("value=" + x));
events.add("after");

java.util.List<String> expected =
        java.util.Arrays.asList(
                "before", "value=5", "value=5", "after"
        );

if (!events.equals(expected)) {
    throw new AssertionError("Unexpected callback order");
}
```

`twice` là hàm đồng bộ đã định nghĩa ở phần 3. Không cần thread hay sleep: kết quả thể hiện **hợp đồng đồng bộ và hai lần gọi**.

### 21.2. Kiểm thử deferred completion bằng CompletableFuture chưa hoàn thành

```java
CompletableFuture<Integer> pending =
        new CompletableFuture<>();
java.util.concurrent.atomic.AtomicInteger calls =
        new java.util.concurrent.atomic.AtomicInteger();

CompletableFuture<Integer> mapped =
        pending.thenApply(x -> {
            calls.incrementAndGet();
            return x + 1;
        });

if (calls.get() != 0 || mapped.isDone()) {
    throw new AssertionError("Callback ran too early");
}

pending.complete(9);
if (mapped.join() != 10 || calls.get() != 1) {
    throw new AssertionError("Completion wrong");
}
```

Test trên chủ động **điều khiển thời điểm hoàn thành** của `pending`, thay vì phụ thuộc thời gian máy. Nó không chứng minh một thread mới được tạo; đó chính là điều cần phân biệt.

### 21.3. Kiểm thử callback chạy trên executor được cấp

Với contract yêu cầu **scheduling qua executor**, có thể cung cấp **manual executor** trong unit test:

```java
final class ManualExecutor implements java.util.concurrent.Executor {
    private final java.util.List<Runnable> queued =
            new java.util.ArrayList<>();

    @Override
    public void execute(Runnable task) {
        queued.add(task); // Chỉ lưu; không chạy ngay.
    }

    int queuedTasks() {
        return queued.size();
    }

    void runAll() {
        java.util.List<Runnable> batch =
                new java.util.ArrayList<>(queued);
        queued.clear();
        for (Runnable task : batch) {
            task.run();
        }
    }
}

ManualExecutor executor = new ManualExecutor();
CompletableFuture<Integer> future =
        CompletableFuture.supplyAsync(() -> 42, executor);

if (future.isDone() || executor.queuedTasks() != 1) {
    throw new AssertionError("Scheduling contract");
}
executor.runAll();
if (future.join() != 42) {
    throw new AssertionError("Task result");
}
```

Đây là **mẫu unit test đơn luồng** kiểm tra tác vụ được xếp rồi được chạy khi test chủ động `runAll`. Không phải một executor an toàn để dùng nhiều thread hoặc production. Nếu pipeline tạo các stage async **mới sau khi chạy batch**, một lần `runAll` có thể chưa chạy hết tất cả queue; test phải điều phối theo số bước đã xác định hoặc dùng một executor test được thiết kế cho tiến trình đó.

### 21.4. Kiểm thử multithreading thật bằng synchronization primitive

Khi cần test một race/ordering cụ thể, sử dụng `CountDownLatch` hoặc `CyclicBarrier` để phối hợp:

```java
java.util.concurrent.CountDownLatch entered =
        new java.util.concurrent.CountDownLatch(1);
java.util.concurrent.CountDownLatch release =
        new java.util.concurrent.CountDownLatch(1);

Runnable worker = () -> {
    entered.countDown();
    try {
        release.await();
    } catch (InterruptedException interrupted) {
        Thread.currentThread().interrupt();
        return;
    }
    // Tiếp tục xử lý sau khi test release.
};
```

Đây là khung logic, chưa khởi tạo thread/executor. Test thực phải **giới hạn thời gian chờ**, bảo đảm `release.countDown()` ở nhánh cleanup và đóng executor để tránh treo test. Không dùng một lần chạy race thành công để chứng minh mọi lịch thực thi đều an toàn.

### 21.5. Kiểm thử exception theo đúng đường thất bại

Một stage `thenApply` bị lỗi có thể được kiểm tra bằng `handle`:

```java
CompletableFuture<String> result =
        CompletableFuture.<Integer>completedFuture(-1)
                .thenApply(x -> {
                    if (x < 0) throw new IllegalArgumentException();
                    return x;
                })
                .handle((value, error) ->
                        error == null ? "ok" : "failed");

if (!"failed".equals(result.join())) {
    throw new AssertionError("Exception propagation");
}
```

Ở đây type của stage trước `handle` là `Integer`, còn kết quả xử lý lỗi là `String`. Test không phụ thuộc thứ tự scheduler khi dùng future đã hoàn thành và handler được điều phối đúng theo CompletionStage.

### 21.6. Test purity độc lập với scheduling

Cho cùng `Order` và `PricingRule` bất biến:

```java
Quote a = calculateQuote(order, rule);
Quote b = calculateQuote(order, rule);

if (!a.equals(b)) {
    throw new AssertionError("Pure core is not repeatable");
}
```

Test ấy chứng minh một trường hợp về **hành vi giá trị**, không chứng minh toàn bộ chương trình không có I/O ẩn. Cần kết hợp phân tích dependency với các trường hợp biên, property-based tests và integration tests.

### 21.7. Test async phải biết chính xác đang kiểm tra điều gì

| Muốn kiểm tra | Cách phù hợp | Không nên suy ra |
|---|---|---|
| Callback sync chạy hai lần | Ghi sự kiện và so sánh thứ tự | Mọi API callback đều sync |
| Callback deferred chưa chạy | `CompletableFuture` chưa complete | Đã tạo thread nào đó |
| API schedule qua executor | ManualExecutor/spy executor | Worker production luôn giống test |
| Stage hoàn thành đúng | Future completion và `join` trong test | Mọi callback đều cùng thread |
| Lỗi được truyền đi | `handle` hoặc kiểm tra exceptional completion | I/O thực không bao giờ thất bại |
| Race cụ thể | Latch/barrier với timeout | Đã chứng minh toàn bộ concurrency correctness |
| Pure core | Same input → same output, kiểm tra không sửa input | Callback được gọi đúng một lần bởi mọi caller |

## 22. Chuyển API callback truyền thống sang `CompletableFuture`

Một thư viện Java cũ có thể dùng dạng:

```java
interface LegacyCallback<T> {
    void onSuccess(T value);
    void onError(Throwable error);
}

interface LegacyApi<T> {
    void start(LegacyCallback<T> callback);
}
```

Client muốn hợp thành thao tác với những future khác, thay vì viết nhiều callback lồng nhau. Có thể dựng một adapter ở shell:

```java
static <T> CompletableFuture<T> toFuture(
        LegacyApi<T> api
) {
    Objects.requireNonNull(api, "api");
    CompletableFuture<T> future = new CompletableFuture<>();

    try {
        api.start(new LegacyCallback<T>() {
            @Override
            public void onSuccess(T value) {
                future.complete(value);
            }

            @Override
            public void onError(Throwable error) {
                future.completeExceptionally(
                        Objects.requireNonNull(
                                error, "error")
                );
            }
        });
    } catch (RuntimeException registrationError) {
        future.completeExceptionally(registrationError);
    }

    return future;
}
```

Đây là đoạn minh họa có thể đặt cùng các interface phía trên, với `CompletableFuture` và `Objects` đã import. Nó chuyển **một giao thức callback** thành **một future hoàn thành một lần**.

### 22.1. Callback có thể chạy ngay trong `start`

`api.start(callback)` có thể gọi `onSuccess` ngay khi dữ liệu đã được cache. Lúc `toFuture` trả về, `future` đã hoàn thành. Khi dữ liệu cần mạng, nó có thể hoàn thành sau.

Adapter **không nên giả định** future chắc chắn incomplete khi vừa trả về, hoặc callback luôn chạy ở thread khác.

### 22.2. Nếu thư viện gọi callback hai lần?

`CompletableFuture.complete` trả boolean, true nếu lần này hoàn thành future thành công, false nếu đã được hoàn thành trước. Adapter trên bỏ qua kết quả boolean đó; như vậy future thể hiện **lần hoàn thành đầu tiên**, nhưng **không làm thư viện cũ đúng hợp đồng**.

Nếu việc callback hai lần là bug nghiêm trọng, có thể:

- Dùng kết quả boolean để phát hiện, ghi telemetry và báo lỗi ngoài cơ chế đã hoàn thành.
- Sửa adapter/source để enforce đúng một completion.
- Chọn API explicit lifecycle và unsubscribe nếu đó là một **stream nhiều sự kiện**, thay vì cố ép mọi event vào một future.

Không nên dùng một `CompletableFuture<T>` để biểu diễn **dòng sự kiện vô hạn** rồi tưởng mọi event được giữ lại; future chỉ cung cấp **một kết quả completion**.

### 22.3. Nếu một callback báo success(null)?

`CompletableFuture.complete(null)` là hợp lệ; future hoàn thành bình thường với giá trị null. Nếu domain không cho phép null, adapter nên validate và chuyển thành lỗi có nghĩa. Đừng giả định success(null) đồng nghĩa `Optional.empty()` khi API cũ không có hợp đồng như vậy.

### 22.4. Nếu đăng ký lỗi sau khi callback đã thành công?

Một legacy API lỗi thiết kế có thể gọi `onSuccess` rồi ném RuntimeException trước khi `start` trả về. Adapter trên đã hoàn thành future bằng success; `completeExceptionally` sau đó trả false. Ta phải **quyết định rõ chính sách** khi phát hiện giao thức vi phạm, không thể “đảo ngược” một CompletableFuture đã hoàn thành.

Điều này cho thấy **vấn đề không nằm ở cú pháp lambda**, mà ở **hợp đồng sự kiện và trạng thái** của API nguồn.

### 22.5. Cancellation cần adapter riêng

Nếu caller gọi `future.cancel(...)`, `LegacyApi` có thể vẫn đang xử lý và gọi callback sau đó. Muốn cancellation thật sự chuyển tới nguồn, API cũ phải có **cơ chế hủy** (subscription handle, request handle, cancel token), và adapter phải kết nối hai bên đúng cách.

### 22.6. Từ callback hell sang hợp thành dữ liệu

Với hai thao tác phụ thuộc:

```java
CompletableFuture<Customer> customerFuture =
        toFuture(customerApi);

CompletableFuture<Quote> quoteFuture =
        customerFuture.thenCompose(
                customer -> loadQuoteAsync(customer)
        );
```

`customerApi`, `Customer`, `Quote` và `loadQuoteAsync` là các thành phần giả định. `thenCompose` giữ cấu trúc **một future của kết quả**, thay vì lồng nhiều callback `onSuccess` trong nhau. Nhưng nếu `loadQuoteAsync` làm I/O, toàn bộ chuỗi vẫn có **hiệu ứng ngoài**; nó chỉ được điều phối rõ hơn.

## 23. Chọn thiết kế API: callback, Future hay trả giá trị?

Không nên chọn chỉ dựa trên “framework này dùng callback”. Trước tiên xác định **bản chất kết quả**:

| Nhu cầu | Hình dạng thường phù hợp | Cần làm rõ |
|---|---|---|
| Tính kết quả ngay từ input bất biến | `R compute(T input)` | Purity, lỗi, độ phức tạp |
| Truyền quy tắc xử lý nhiều phần tử | `List<R> map(List<T>, Function<T,R>)` | Số lần gọi, nguồn ổn định, thứ tự |
| Chạy việc sau trên executor | `CompletionStage<R> computeAsync(T)` | Executor, lỗi, cancellation |
| Nhận một kết quả async | Callback một lần hoặc `CompletableFuture<R>` | Success/error, exactly one completion |
| Nhận nhiều event theo thời gian | Listener/subscription/stream | Hủy, backpressure, ordering, lifecycle |
| Hoàn thành một command I/O | `CompletionStage<CommitResult>` | Transaction, idempotency, retry |
| Gọi tác vụ tuần tự có thể lỗi | `Result<R,Error>` hoặc exception | Nghĩa lỗi, không biến I/O thành pure |
| Tính toán lười theo yêu cầu caller | `Supplier<R>` | Khi nào `get` chạy, cache hay mỗi lần tính |

### 23.1. Một API tốt làm rõ trách nhiệm thời gian

So sánh:

```java
void loadCustomer(String id, Consumer<Customer> callback);
```

với:

```java
CompletionStage<Customer> loadCustomerAsync(String id);
```

API thứ nhất thiếu **kênh lỗi** nếu chỉ có Consumer; callback có thể chạy hoặc không chạy, và không thể suy ra scheduling. API thứ hai có kiểu biểu diễn completion, failure và composition rõ hơn, nhưng vẫn cần **tài liệu về executor, deadline, cancellation và thread affinity**.

### 23.2. Future không phải luôn là API tốt nhất

Nếu phép tính chỉ thực hiện `x * 2`, một hàm trả `int` trực tiếp có thể đơn giản và hiệu quả hơn `CompletableFuture<Integer>`. Future hợp lý khi caller cần **không chờ tại chỗ**, kết quả sẵn có sau hoặc cần ghép với các công việc async khác.

### 23.3. Callback một lần khác stream nhiều sự kiện

```text
fetchOnce(id):
    một completion: Success(value) hoặc Failure(error)

subscribeChanges(id):
    event 1, event 2, ..., event N, ...
    có thể có một tín hiệu complete/error riêng
```

Một `CompletableFuture` biểu diễn tình huống đầu tốt hơn tình huống thứ hai. Một nguồn nhiều sự kiện cần một **subscription protocol** hoặc reactive stream phù hợp, trong đó rõ số lần gọi, backpressure, unsubscribe và lỗi cuối dòng.

### 23.4. Kết quả bất đồng bộ không tự bảo đảm thứ tự commit

Hai future có thể hoàn thành theo thứ tự khác thứ tự yêu cầu được gửi. Nếu nghiệp vụ cần “sửa A rồi sửa B”, phải **xâu chuỗi phụ thuộc** hoặc dùng transaction/giao thức phù hợp, không chỉ tạo cả hai Future rồi chờ chúng cùng hoàn thành.

### 23.5. Callback I/O không nên lẫn vào `equals`, `hashCode` hoặc pure predicate

Những hàm như `equals` và `hashCode` cần ổn định để dùng trong collection; việc chúng gọi callback I/O hay lấy dữ liệu live có thể khiến `HashMap` không tìm được key, đồng thời gây block/lỗi ở nơi không ngờ tới. Một predicate `filter` cũng nên xử lý các snapshot ổn định, không gọi repository cho mỗi phần tử nếu hợp đồng không yêu cầu.

## 24. Lỗi hiểu sai thường gặp

| Khẳng định sai | Giải thích đúng |
|---|---|
| “Có lambda là async” | Lambda là cách biểu diễn hàm; `apply`/`forEach` có thể gọi đồng bộ |
| “Callback luôn chạy sau khi đăng ký trả về” | API có thể gọi callback ngay nếu đã có kết quả |
| “Callback luôn chạy ở thread khác” | Có thể cùng thread; `thenApply` không hứa một worker riêng |
| “Async luôn song song” | Event loop có thể bất đồng bộ trên một thread |
| “Trả Future nghĩa là non-blocking I/O” | Worker có thể đang block trên driver I/O |
| “Future.join không block” | `join` có thể chặn caller đến khi hoàn thành |
| “Callback lambda là pure” | Callback có thể đọc config live hoặc cập nhật DB |
| “Tham số final trong lambda là immutable” | Reference final vẫn có thể trỏ object mutable |
| “AtomicInteger làm callback pure” | Atomic thao tác thread-safe, nhưng vẫn có side effect |
| “Dùng `thenApplyAsync` bảo đảm nhanh hơn” | Scheduling có overhead, executor có thể bận |
| “`thenCompose` tự tạo thread mới” | Nó flatten Future-returning stage; scheduling phụ thuộc stage và biến thể Async |
| “Callback chạy đúng một lần” | Retry, event, Stream hoặc contract có thể cho 0/n lần |
| “`peek` luôn được gọi cho mọi phần tử” | Tối ưu/short-circuit có thể bỏ qua callback |
| “Cancellation hoàn tác HTTP/database” | Hủy completion không tự undo effect đã xảy ra |
| “Timeout nghĩa là phía server chưa commit” | Server có thể hoàn thành sau timeout |
| “Retry một callback ghi tiền là an toàn” | Cần idempotency/transaction/reconciliation |
| “Đổi sang `parallelStream` là refactor tương đương” | Execution order và side effects có thể khác |
| “Dùng List unmodifiable là snapshot đầy đủ” | Có thể là view của source mutable; cần ownership/copy |
| “Callback ngoài gọi trong lock luôn an toàn” | Có nguy cơ reentrancy/deadlock/latency |
| “Future hoàn thành là I/O chắc đã được ghi” | Tùy adapter có thật sự đợi commit/ack và hợp đồng lỗi |

### 24.1. Một ví dụ phân loại nhanh

```java
// A
numbers.forEach(x -> System.out.println(x));

// B
numbers.stream().map(x -> x * x)
        .collect(Collectors.toList());

// C
CompletableFuture.supplyAsync(
        () -> calculateQuote(order, rule), executor);

// D
CompletableFuture.runAsync(
        () -> remoteGateway.send(event), executor);
```

| Ví dụ | Có callback? | Scheduling | Pure callback? |
|---|---|---|---|
| A | Có, `Consumer` | Đồng bộ trong `forEach` tuần tự | Không, in console |
| B | Có, `Function` | Lazy rồi chạy khi `collect` trên Stream tuần tự | Có, với `int` và phép `x*x` thuần |
| C | Có, `Supplier` | Bất đồng bộ qua executor | Có, nếu Order/Rule bất biến và core không I/O |
| D | Có, `Runnable` | Bất đồng bộ qua executor | Không, gọi gateway |

Không nên dùng bảng này để tuyên bố mọi `Stream.map` đều pure hoặc mọi `CompletableFuture.supplyAsync` đều chạy trên thread khác mà không đọc hợp đồng executor. Mỗi ví dụ được phân loại theo **hành vi cụ thể**.

### 24.2. Nhầm “hàm không trả giá trị” với callback

Một phương thức `void save()` gọi trực tiếp chưa chắc là callback; callback được phân biệt bởi **hành vi được truyền/đăng ký để bên khác quyết định gọi**. Ngược lại, `Function<T,R>` có return value vẫn là callback khi truyền vào hàm bậc cao.

### 24.3. Nhầm thời điểm tạo lambda với thời điểm đọc trạng thái

```java
final java.util.Map<String, Integer> config =
        new java.util.HashMap<>();
config.put("rate", 10);

java.util.function.IntUnaryOperator f =
        x -> x + config.get("rate");

config.put("rate", 20);
System.out.println(f.applyAsInt(5)); // 25.
```

Tạo lambda **không chụp sâu nội dung Map**. Callback đọc Map khi thực thi. Trong đa luồng, `HashMap` mutable cần cơ chế đồng bộ hoặc snapshot trước; snippet này chỉ minh họa **một thread**.

## 25. Bài thực hành: refactor API có callback lẫn trạng thái ngoài

Để đánh giá tư duy, hãy xét một API legacy:

```java
interface LegacyOrderService {
    void calculate(
            String orderId,
            java.util.function.Consumer<Quote> onResult
    );
}
```

Phần implementation giả định:

```java
// Pseudocode mô tả hệ thống cũ:
void calculate(String orderId, Consumer<Quote> onResult) {
    Order order = repository.load(orderId);
    PricingRule rule = config.currentRule();
    Quote quote = calculateQuote(order, rule);
    audit.record(orderId);
    onResult.accept(quote);
}
```

API có **callback**, nhưng:

- Không nói rõ callback **chạy đồng bộ hay bất đồng bộ**.
- Không có kênh lỗi khi `repository.load` thất bại.
- `config.currentRule()` là nguồn dữ liệu thay đổi, không hiện trong input của `calculateQuote` nếu hàm lấy rules ẩn.
- `audit.record` là I/O riêng, có thể thất bại.
- Không nói callback chạy một lần hay nhiều lần.
- Nếu callback ném exception, ai bắt? `audit` đã ghi chưa?
- Nếu chạy async, `Order`/`PricingRule` có được chụp bất biến không?

### 25.1. Chặng A — Phân loại ba trục

Trước khi sửa, trả lời:

1. **Callback:** `onResult` có phải callback không? Có: được truyền cho service để gọi.
2. **Scheduling:** Có thể kết luận async không? **Không**; implementation ví dụ đang gọi callback trực tiếp sau khi tính, nhưng interface không công bố hợp đồng.
3. **Purity:** `onResult` có pure không? **Không thể biết** nếu không có implementation của consumer. `calculate` có pure không? Không: nó đọc repository/config và ghi audit.

**Checkpoint:** Đừng nhầm “hàm nhận callback” với “hàm tự đọc DB là pure vì nó chỉ trả `void`”.

### 25.2. Chặng B — Trích pure core

```java
static Quote calculateQuote(
        Order order, PricingRule rule
);
```

Contract:

- `Order` và `PricingRule` là snapshot bất biến.
- Cùng cặp giá trị input cho cùng Quote.
- Không đọc clock, repository hoặc mutable global.
- Không sửa input, gửi event hay log.
- Định nghĩa chính sách overflow/rounding.

**Checkpoint:** Hàm này có thể test với input in-memory mà không cần thread hoặc DB.

### 25.3. Chặng C — Cho ranh giới I/O có kiểu lỗi

Ở mức thiết kế:

```text
loadOrder(orderId): CompletionStage<Result<Order,LoadError>>
loadRules(): CompletionStage<Result<PricingRule,ConfigError>>

calculateQuote(order, rule): Quote

publishQuote(quote): CompletionStage<PublishResult>
```

Đây là các chữ ký khái niệm: `Result` không thuộc thư viện chuẩn Java 8, nên ứng dụng cần định nghĩa hoặc chọn thư viện phù hợp. Không nhất thiết mọi thao tác đọc phải async; nếu repository thật là blocking, có thể dùng API đồng bộ riêng và điều phối một cách rõ ràng.

**Checkpoint:** Phân biệt **không tìm thấy đơn**, **config sai**, **timeout DB** và **Quote bị từ chối do nghiệp vụ**. Không gộp mọi tình huống thành `null`.

### 25.4. Chặng D — Chọn một hợp đồng scheduling

Nếu nghiệp vụ cần async, một hình dạng:

```java
CompletionStage<QuoteResult> calculateAsync(String orderId);
```

`QuoteResult` là một kiểu kết quả có nhãn. Cần ghi rõ:

- Executor/thread context cho callback tiếp theo.
- Cách timeout/cancel và lifecycle được quản lý.
- Snapshot rules được chọn ở đâu.
- Quá trình audit là bắt buộc trước completion hay một tác vụ best-effort?
- Nếu một bước fail, stage nào phản ánh lỗi đó?

Nếu nghiệp vụ nhỏ, thuần tính toán và có đủ input, một API **đồng bộ** `Quote calculateQuote(Order,Rule)` sẽ dễ hiểu hơn.

### 25.5. Chặng E — Tránh gọi handler với trạng thái nửa chừng

Một callback của caller có thể **gọi lại service**. Vì vậy, trước khi công bố kết quả:

- Xây value object Quote đầy đủ.
- Không giữ lock chung khi gọi code bên ngoài nếu không có hợp đồng rõ.
- Không giả định callback không ném exception.
- Không thay đổi dữ liệu đang được callback tham chiếu.
- Khi cần bảo đảm thứ tự event, có sequence number/queue contract.

**Checkpoint:** Một API callback một lần nên nêu rõ “completed exactly once” ở mức **giao thức callback**; đó vẫn **không phải bảo đảm exactly-once database effect**.

### 25.6. Chặng F — Viết test không dùng `sleep`

Gợi ý test:

1. Gọi `calculateQuote` hai lần với cùng value input, so sánh Quote theo giá trị.
2. Test callback đồng bộ ghi vào List; assert sự kiện xuất hiện trước khi lời gọi trả về.
3. Với Future chưa complete, assert stage kế tiếp chưa có kết quả.
4. Chủ động `complete` Future để assert callback chạy đúng một lần.
5. Dùng manual executor để kiểm tra việc schedule.
6. Inject fake repository trả lỗi để kiểm tra đường thất bại.
7. Dùng fake config snapshot version 1/2 để bảo đảm mỗi quyết định dùng đúng version.
8. Với callback gửi I/O, kiểm tra xử lý lỗi và idempotency qua adapter/integration test; không lấy một lần test unit làm bằng chứng exactly once.

### 25.7. Rubric đánh giá bài thực hành

| Tiêu chí | Trọng số gợi ý | Dấu hiệu đạt |
|---|---:|---|
| Phân loại đúng ba trục | 20% | Không đồng nhất callback/async/pure |
| Pure core và value input | 20% | Không đọc state ẩn; input bất biến |
| Async scheduling contract | 15% | Nêu executor/thread và completion |
| Error/cancel/retry | 15% | Phân loại thất bại, không hứa undo I/O |
| Callback lifecycle | 10% | Số lần gọi, unsubscribe/reentrancy rõ |
| Kiểm thử | 15% | Future điều khiển tay, test biên và lỗi |
| Khả năng đọc/hiệu năng | 5% | API rõ, không async hóa mọi phép tính nhỏ |

Một lời giải tốt **không cần có nhiều lambda**. Nó cần làm người sử dụng API hiểu **bên nào sở hữu quyết định thời gian, kết quả, dữ liệu và tác dụng phụ**.

## 26. Checklist review một API nhận callback

Trước khi đưa callback hoặc Future vào một API nghiệp vụ, hãy kiểm tra:

1. **Vì sao cần callback?** Cần cấu hình hành vi, lazy evaluation, xử lý event hay thực thi async?
2. **Hình dạng hành vi:** nên là `Function`, `Predicate`, `Consumer`, `Supplier`, `Runnable` hay một interface có tên nghiệp vụ?
3. **Pure/effectful:** callback được yêu cầu không có I/O/side effects hay cho phép làm command?
4. **Input:** truyền value object/snapshot hay reference mutable?
5. **Khi nào:** gọi ngay, khi tiêu thụ, khi event đến hay khi Future hoàn thành?
6. **Số lần:** 0/1/n, retry, duplicate notifications, short-circuit?
7. **Thread:** same-thread, UI thread, executor riêng hay không quy định?
8. **Parallel/reentrancy:** hai callback có thể chạy đồng thời hoặc gọi lại API không?
9. **Thứ tự:** có encounter order hay total ordering guarantee không?
10. **Lỗi:** callback có thể ném gì, future thất bại thế nào, ai quan sát lỗi?
11. **Cleanup:** có unsubscribe, cancel, close và chống memory leak không?
12. **Timeout:** timeout caller chờ hay timeout thực sự dừng I/O?
13. **Retry/idempotency:** tác dụng phụ có thể đã xảy ra trước lỗi; cơ chế chống trùng là gì?
14. **Backpressure:** producer có thể nhanh hơn consumer không; queue có giới hạn không?
15. **Blocking:** có code blocking trên executor/thread không thích hợp không?
16. **Kiểm thử:** có thể điều khiển callback bằng future/manual executor/fake clock mà không sleep không?
17. **Tương đương:** refactor có đổi thứ tự/số lần callback hoặc tác dụng phụ không?
18. **Hiệu năng:** scheduling từng item có thực sự đáng chi phí so với xử lý tuần tự không?

### 26.1. Câu hỏi code review ngắn gọn

> Với cùng dữ liệu đầu vào, callback này có thể cho kết quả khác hoặc gây hiệu ứng khác không? Nếu có, điều đó do **nguồn dữ liệu**, **thời điểm gọi**, **thread/lịch thực thi** hay **tác dụng phụ**? API đang biểu diễn các yếu tố ấy bằng hợp đồng nào?

Một câu hỏi như vậy giúp chỉ ra lỗi thực, thay vì tranh luận “lambda hay callback-style hiện đại hơn”.

### 26.2. Các quyết định cần thể hiện trong tài liệu API

```text
API: fetchQuoteAsync(orderId)

Result:
  CompletionStage<QuoteResult>

Threading:
  I/O ở pool riêng; continuation phụ thuộc phương thức
  thenApply/thenApplyAsync và executor do caller chọn

Lifecycle:
  Một kết quả completion cho mỗi lời gọi

Failures:
  NotFound / BusinessRejected / InfrastructureError
  có kênh riêng và không biến timeout thành NotFound

Cancellation:
  Đóng future chưa chắc hủy I/O đã gửi

Idempotency:
  Bước commit sử dụng request key và bảo đảm tại storage

Pure core:
  calculateQuote(OrderSnapshot, PricingRuleSnapshot)
```

Đây là **hình thức tài liệu minh họa**, không phải một chuẩn Java bắt buộc. Giá trị của nó là làm những giả định trước đây bị giấu trong callback trở nên có thể kiểm tra được.

## 27. Bài tập tự kiểm tra

Các câu dưới đây kiểm tra **cả nghĩa khái niệm lẫn việc suy luận từ code**. Khi trả lời, đừng chỉ gắn nhãn “async” hoặc “pure”; hãy nêu **vì sao**, và các giả thiết về source/đầu vào nếu cần.

**Câu 1.** Callback là gì? Một callback có bắt buộc phải chạy trên thread khác không?

**Câu 2.** Hàm bậc cao khác gì một hàm thông thường? Một hàm **trả về hàm** nhưng không gọi callback có phải higher-order function không?

**Câu 3.** Phân loại `apply(x -> x * 2, 4)` khi `apply` gọi `operation.applyAsInt` ngay rồi trả về. Đây là callback, async hay pure?

**Câu 4.** `numbers.forEach(System.out::println)` sử dụng callback loại nào? Nó có thuần khiết không và có mặc định bất đồng bộ không?

**Câu 5.** `Supplier<Integer> s = () -> 42` có tạo thread khi được khai báo không? Phép tính diễn ra khi nào?

**Câu 6.** Với `Stream.map(x -> x * 2)` chưa có terminal operation, callback đã bắt buộc chạy chưa? Vì sao lazy evaluation không đồng nghĩa async?

**Câu 7.** Một callback `x -> x + rate.get()` đọc `AtomicInteger rate`. Tại sao nó không pure dù chỉ đọc và `rate` được khai báo `final`?

**Câu 8.** Một callback trả `x * 2` nhưng đồng thời tăng `AtomicInteger calls`. Vì sao chỉ so sánh giá trị trả về không đủ để kết luận referential transparency?

**Câu 9.** `Consumer<T>` có bắt buộc là callback có tác dụng phụ không? `Function<T,R>` có bắt buộc pure không?

**Câu 10.** `Predicate.and` tạo thread hay không? Predicate thứ hai có luôn được gọi không?

**Câu 11.** `Optional.empty().map(f)` có gọi `f` không? Điều này cho thấy điều gì về số lần callback chạy?

**Câu 12.** Khi gọi `CompletableFuture.supplyAsync(supplier, executor)`, điều gì tạo khía cạnh async? `supplier` có mặc định pure không?

**Câu 13.** Một thao tác async trả Future; caller ngay lập tức gọi `join()`. Caller có thể bị chặn không? Async và non-blocking có đồng nghĩa không?

**Câu 14.** So sánh `thenApply(f)` và `thenApplyAsync(f, executor)` về callback và hợp đồng scheduling. Có thể khẳng định `thenApply` luôn chạy trên thread khác không?

**Câu 15.** Với `CompletableFuture.completedFuture(5).thenApply(x -> x + 1)`, callback có thể chạy ngay khi gọi `thenApply` không?

**Câu 16.** Một callback `loadQuote(customer)` trả `CompletableFuture<Quote>`. Nếu sử dụng `thenApply` sau future của customer, kiểu kết quả là gì? `thenCompose` thay đổi điều gì?

**Câu 17.** `thenAccept` khác `thenApply` ở điểm nào? Có nên dùng `thenAccept` để ghi giao dịch tài chính mà không có giao thức idempotency không?

**Câu 18.** `whenComplete` có tự chuyển mọi exceptional completion thành success không? `handle` có thể làm gì khác?

**Câu 19.** Callback đồng bộ ném `IllegalArgumentException` và callback trong `thenApply` ném cùng exception. Caller thường quan sát thất bại qua những đường nào?

**Câu 20.** Nếu stage trước đã thất bại, mapper `thenApply(x -> x * 2)` có được gọi không? Nếu muốn cleanup dù thành công/thất bại, nên cân nhắc kiểu callback nào?

**Câu 21.** Trong Java, một lambda capture tham chiếu `final int[] holder = {7}` rồi đọc `holder[0]`. Sau khi `holder[0]` đổi thành 9, callback dùng giá trị cũ hay mới? Cách chụp một giá trị ổn định?

**Câu 22.** Tại sao một listener capture `this` rồi được đăng ký vào event bus sống suốt vòng đời ứng dụng có thể gây memory leak?

**Câu 23.** Một callback được gọi lại từ trong chính lời gọi đăng ký (*synchronous reentrancy*). Rủi ro nào xuất hiện nếu service đang giữ lock hoặc invariant chưa hoàn chỉnh?

**Câu 24.** `parallelStream().forEach(output::add)` với `ArrayList` bên ngoài có an toàn không? Nếu muốn tạo List kết quả, nên làm gì?

**Câu 25.** `AtomicInteger.incrementAndGet()` là thread-safe ở mức thao tác. Điều đó có làm callback gọi nó thuần khiết không?

**Câu 26.** Sự khác biệt giữa **encounter order** và **execution order** là gì? `parallelStream().map(f).collect(toList())` trên nguồn ordered có thể bảo toàn một thứ tự nào?

**Câu 27.** Tại sao không nên dùng `peek(auditPort::record)` để bảo đảm audit cho tất cả phần tử? Nêu ít nhất hai lý do.

**Câu 28.** Một retry wrapper có thể gọi `Supplier` hai lần. Nếu callback gửi lệnh trừ tiền và lần đầu đã commit nhưng bị timeout, điều gì có thể xảy ra? Cần cơ chế gì?

**Câu 29.** `CompletableFuture.cancel(true)` có bảo đảm thread thực thi bị interrupt hoặc database operation được rollback không?

**Câu 30.** Trong Java 8, có thể dùng `future.get(2,SECONDS)` làm gì? Nó có tự dừng computation khi timeout không? Các phương thức `orTimeout`/`completeOnTimeout` thuộc Java nào?

**Câu 31.** Một event source phát 100.000 event/giây còn consumer xử lý 5.000 event/giây. Chỉ dùng callback hoặc Future có giải quyết được vấn đề queue lớn dần không?

**Câu 32.** Vì sao một thread pool dùng cho blocking I/O có thể vẫn tiêu tốn worker chờ mạng dù API trả Future rất nhanh?

**Câu 33.** Một callback style API đôi khi gọi `onSuccess` ngay, đôi khi gọi sau. Khi chuyển nó sang `CompletableFuture`, caller có thể giả định future luôn incomplete tại lúc trả về không?

**Câu 34.** Nếu API legacy gọi `onSuccess` hai lần, `CompletableFuture.complete` xử lý như thế nào? Điều đó có làm source tự đúng hợp đồng không?

**Câu 35.** Một API chỉ nhận `Consumer<Quote> onResult` có vấn đề gì khi thao tác có thể timeout hoặc không tìm thấy dữ liệu?

**Câu 36.** Một API fetch báo giá cần **một kết quả**, còn API subscribe cập nhật giá cần **nhiều event**. Nên dùng những hình thức nào và vì sao?

**Câu 37.** Phân biệt tính thuần khiết của `calculateQuote(Order,Rule)` với tính bất đồng bộ của `calculateAsync(Order,Rule,Executor)`. Cùng logic có thể dùng ở hai chế độ không?

**Câu 38.** Một unit test dùng `Thread.sleep(200)` rồi assert callback đã chạy. Vì sao nó dễ flaky? Hãy đề xuất hai cách test chắc chắn hơn.

**Câu 39.** Một callback trả kết quả đúng nhưng gọi HTTP trong `equals` của value object. Có thể gây lỗi gì trong `HashMap` hoặc `HashSet`?

**Câu 40.** Kể ít nhất sáu mục cần có trong tài liệu contract của một API callback chạy bất đồng bộ.

<details>
<summary>Đáp án và giải thích</summary>

1. Callback là hàm/hành vi được **truyền hoặc đăng ký để thành phần nhận quyết định gọi**. Nó có thể chạy cùng thread, ngay trong lời gọi hiện tại, hoặc được điều phối sau; không bắt buộc thread khác.
2. Hàm bậc cao nhận hàm làm đối số **hoặc trả về một hàm**. `add(amount) -> (x -> x + amount)` là higher-order function dù không gọi callback khi tạo hàm.
3. `x -> x*2` là callback thuần khiết, được gọi **đồng bộ** bởi `apply`; không có async nếu `apply` không scheduling. Hàm nhận callback là higher-order function.
4. `System.out::println` là `Consumer`; in console là **side effect**. `List.forEach` tuần tự thông thường gọi callback trong lời gọi hiện tại, không tự async.
5. Không. Việc tạo `Supplier` chỉ tạo/lưu hành vi; `get()` mới kích hoạt phép tính, trừ khi ai đó gọi `get`. Không có thread được tự tạo do cú pháp lambda.
6. Chưa. `map` là intermediate lazy operation; terminal như `collect` mới tiêu thụ pipeline. Callback có thể chạy đồng bộ khi terminal được gọi, nên lazy khác async.
7. `rate.get()` đọc trạng thái mutable bên ngoài; cùng `x` có thể cho output khác khi rate đổi. `final` giữ nguyên reference, không làm nội dung `AtomicInteger` bất biến.
8. Vì hai lần gọi làm tăng counter, khác với thay lời gọi bằng một giá trị hằng; **hành vi quan sát được** đã thay đổi dù output số học giống.
9. Không bắt buộc. `Consumer` thường dùng cho side effect nhưng có thể là no-op; `Function` thường dùng biến đổi nhưng có thể gọi database/log. Functional interface **không mã hóa purity**.
10. `Predicate.and` hợp thành logic, không tự scheduling. Theo short-circuit, predicate thứ hai **không được gọi** khi predicate đầu trả false.
11. Không. Với Optional rỗng, mapper không có giá trị để xử lý; callback được gọi 0 lần. Số lần gọi do **ngữ nghĩa API**, không do lambda quy định.
12. `supplyAsync` và `Executor` xác định cách giao việc bất đồng bộ. `Supplier` là callback có thể pure hoặc effectful, tùy code bên trong.
13. Có. `join` chặn caller nếu kết quả chưa sẵn sàng. Asynchronous là cách điều phối kết quả, còn non-blocking là thuộc tính cụ thể của thao tác/đường chờ; không đồng nghĩa.
14. Cả hai nhận callback biến đổi giá trị. `thenApply` **không hứa thread mới**; `thenApplyAsync` dùng cơ chế async với executor chỉ định. Executor có thể chọn cách thực thi nên không tự hứa một OS thread mới cho mỗi callback.
15. Có. Khi stage trước đã complete, `thenApply` có thể chạy ngay trong lúc gắn callback và trả future đã complete. Không được giả định callback luôn được trì hoãn.
16. `thenApply` trên future của Customer với hàm trả future tạo `CompletableFuture<CompletableFuture<Quote>>`. `thenCompose` flatten để nhận `CompletableFuture<Quote>`.
17. `thenApply` trả một giá trị mới để đi vào stage tiếp theo; `thenAccept` tiêu thụ giá trị và trả stage `Void`. Cả hai không tự cung cấp exactly-once effect; ghi tài chính cần transaction/idempotency.
18. Không. `whenComplete` chủ yếu quan sát cả success/error mà không chủ đích thay đổi giá trị/lỗi thành kiểu mới; `handle` có thể ánh xạ cả hai sang kết quả mới hoặc fallback.
19. Đồng bộ: exception thường truyền trực tiếp qua lời gọi API chứa callback. Async stage: future có thể hoàn thành exceptionally, caller nhận lỗi qua `handle`/`exceptionally`/`join` hoặc `get` và exception wrapper tương ứng.
20. Mapper `thenApply` không chạy nếu stage trước thất bại. Dùng `whenComplete`/`handle` hoặc một cơ chế cleanup có hợp đồng đúng; nhớ action cleanup có thể tự thất bại và cần báo lỗi.
21. Lambda đọc `holder[0]` lúc chạy, nên dùng **9** sau khi cập nhật. Muốn cố định, lấy `final int captured = holder[0]` rồi capture `captured`; với object mutable cần snapshot sâu thích hợp.
22. Listener giữ reference đến lambda; lambda capture `this`. Nếu event bus sống lâu, nó có thể giữ owner trong bộ nhớ. Cần unsubscribing/lifecycle hoặc cơ chế phù hợp với framework.
23. Callback có thể gọi lại service khi invariant tạm thời chưa hoàn thành, gây quan sát dữ liệu nửa chừng, recursion hoặc deadlock do lock order. Nên có ranh giới trạng thái/khóa rõ và contract reentrancy.
24. Không. `ArrayList` không thread-safe cho concurrent `add`, và `forEach` parallel không hứa encounter order. Dùng phép `map` stateless và `collect(Collectors.toList())` với source/order đúng, hoặc collector/ownership thích hợp.
25. Không. `incrementAndGet` sửa bộ đếm ngoài, là tác dụng phụ. Atomic/thread-safe không phải pure.
26. Encounter order là thứ tự logic của phần tử trong nguồn/kết quả; execution order là thời điểm callback thực thi trên worker. Với ordered Stream và collector List phù hợp, kết quả có thể bảo toàn encounter order dù callback chạy xen kẽ.
27. `peek` có thể bị bỏ qua bởi tối ưu/short-circuit và callback có thể chạy theo thứ tự không mong muốn trong parallel pipeline. Hơn nữa nếu I/O fail/retry, `peek` không bảo đảm exactly-once. Audit nên là một hành động shell với hợp đồng riêng.
28. Giao dịch có thể bị **trừ hai lần** khi callback chạy lại. Cần idempotency key được storage/gateway thực thi, chính sách retry theo lỗi, kiểm tra trạng thái và reconciliation khi timeout.
29. Không. `CompletableFuture.cancel` không dùng tham số `mayInterruptIfRunning` để bảo đảm interrupt tác vụ, và không tự rollback side effect đã xảy ra. Cần cancellation/transaction protocol phù hợp.
30. `get(2,SECONDS)` giới hạn **thời gian caller đợi** và có thể ném `TimeoutException`; không tự dừng computation. `orTimeout`/`completeOnTimeout` được bổ sung từ **Java 9**.
31. Không. Callback/Future không tự tạo backpressure. Cần bounded queue, demand, batch, drop/coalesce hoặc chính sách khác để không tăng bộ nhớ vô hạn.
32. `supplyAsync` có thể chỉ dời **blocking repository call** sang pool. Worker vẫn bị giữ trong lúc chờ driver/mạng; future nhanh ở caller không chứng minh I/O non-blocking.
33. Không. Callback có thể complete future ngay trong `start`. Adapter phải chấp nhận một future đã hoàn thành trước khi trả về hoặc hoàn thành sau đó.
34. `complete` trả true ở lần hoàn thành đầu, false nếu future đã có kết quả; future giữ kết quả hoàn thành đầu tiên. Điều này không làm nguồn nhiều-completion trở thành API đúng hợp đồng; cần detect/giải quyết vi phạm nếu quan trọng.
35. `Consumer<Quote>` chỉ biểu diễn nhánh nhận Quote, không có kiểu cho lỗi/not-found/timeout và không nói số lần gọi. Cần callback có `Result`/kênh lỗi riêng hoặc `CompletionStage<QuoteResult>` với hợp đồng rõ.
36. Một kết quả có thể dùng `CompletionStage<Result>`/callback một lần. Nhiều event theo thời gian cần listener/subscription hoặc stream có lifecycle, ordering, backpressure và kênh completion/error thích hợp.
37. `calculateQuote` chỉ biến đổi snapshot đầu vào thành Quote, nên có thể pure. `calculateAsync` tổ chức scheduling qua Executor/Future, có hiệu ứng điều phối; **cùng pure core** vẫn dùng được trong cả hai chế độ.
38. Sleep phụ thuộc tốc độ máy, scheduler, CI load; có thể timeout giả hoặc test pass tình cờ. Dùng `CompletableFuture` tự `complete`, manual executor hoặc latch/barrier có timeout và cleanup.
39. Equality có thể block I/O, lỗi/timeout, đổi kết quả giữa các lần so sánh, phá `hashCode` consistency và làm Map/Set lookup khó dự đoán. Value equality nên dựa vào các dữ kiện bất biến có sẵn.
40. Ít nhất: thời điểm gọi, số lần, thread/executor, thứ tự, reentrancy/concurrency, đường lỗi, cancellation, timeout, ownership/snapshot, retry/idempotency, unsubscribe/lifecycle và backpressure.

</details>

## 28. Ghi nhớ

- **Callback** là hành vi được truyền/đăng ký để bên nhận gọi lại; nó **không tự có nghĩa bất đồng bộ**.
- **Scheduling** là lựa chọn riêng: callback có thể chạy ngay, lazy, sau sự kiện, trên event loop hoặc qua executor. **Async không tự đồng nghĩa parallel hay non-blocking I/O**.
- **Purity** là một lựa chọn/hợp đồng khác: callback có thể thuần khiết hoặc đọc mutable state, ghi log, gọi API và làm thay đổi thế giới ngoài.
- **Functional interface chỉ mô tả hình dạng lời gọi**; `Function`, `Consumer`, `Supplier` và `Runnable` không mã hóa purity hoặc thread safety.
- **`thenApply` không hứa thread riêng**; `thenApplyAsync` có chính sách scheduling qua executor; `thenCompose` hợp nhất một callback trả future. `join` có thể chặn thread caller.
- **Số lần và thời điểm gọi callback phụ thuộc API**: có thể 0, 1, nhiều lần, synchronous reentrant, short-circuit hoặc retry. Không dùng callback Stream làm audit exactly once.
- **Capture final reference không đóng băng object mutable.** Hãy đưa snapshot/value object bất biến vào pure core, giữ I/O tại shell và bảo vệ ownership khi chạy async.
- **Exception, cancellation, timeout và retry cần hợp đồng riêng**. Future thất bại không giống một exception ném trực tiếp; hủy Future không tự dừng I/O; retry có thể lặp side effect đã xảy ra.
- **Kiểm thử bằng completion/latch/manual executor**, không bằng `Thread.sleep` và phỏng đoán thời điểm scheduler.
- **Chọn API theo bản chất công việc**: trả giá trị khi tính ngay, Future cho một kết quả async, subscription cho nhiều event, và transaction/idempotency cho hiệu ứng nghiệp vụ quan trọng.

Tư duy trọng tâm của bài là **đặt đúng câu hỏi cho đúng trục**: “Có truyền hành vi không?”, “Ai gọi, khi nào và ở đâu?”, “Hành vi có phụ thuộc trạng thái ngoài hoặc tạo tác dụng phụ không?”. Khi ba câu hỏi ấy được tách rõ, callback trở thành công cụ mạnh để **hợp thành các hàm bậc cao**, trong khi những yêu cầu thực tế về bất đồng bộ, tài nguyên, lỗi và nhất quán vẫn được xử lý đúng ranh giới.
