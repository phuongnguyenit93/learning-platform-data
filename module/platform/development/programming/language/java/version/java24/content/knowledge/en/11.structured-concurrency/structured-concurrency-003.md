# Fork subtask, join và đọc trạng thái `Subtask` đúng thời điểm

> **Lưu ý phiên bản — 29/11/2026:** **Structured Concurrency vẫn là API *preview*** trong **JDK 27**, ở lần preview thứ bảy theo [JEP 533](https://openjdk.org/jeps/533); **chưa phải tính năng chính thức của Java**. Trong Java 24, nó là lần preview thứ tư ([JEP 499](https://openjdk.org/jeps/499)) và có **API khác**. Bài này lấy cú pháp **JDK 27** làm ví dụ chính, vì đó là bản mới nhất tại thời điểm biên soạn; để biên dịch và chạy, **phải** bật `--enable-preview` **trên đúng JDK 27**. Nếu triển khai dài hạn trên JDK 25 LTS, không sao chép nguyên mã JDK 27: hãy dùng tài liệu API preview riêng của JDK 25 hoặc cân nhắc giải pháp ổn định như virtual threads và `ExecutorService`.

## 1. Mục tiêu và bài toán thực tế

Giả sử dịch vụ xây dựng hồ sơ khách hàng cần gọi **song song** hai nguồn độc lập: một nguồn trả về tên, nguồn còn lại trả về điểm thưởng. Cả hai kết quả đều cần để tạo phản hồi. Ta muốn:

1. **Fork**: bắt đầu từng subtask mà không chờ subtask trước hoàn tất.
2. **Join**: chờ nhóm subtask đạt điều kiện hoàn thành đã chọn, hoặc nhận biết thất bại/hủy.
3. **Đọc kết quả đúng thời điểm**: chỉ gọi `Subtask.get()` sau `join()` và khi `state() == SUCCESS`; chỉ gọi `exception()` khi `state() == FAILED`.
4. **Giới hạn vòng đời**: mọi thread của các subtask phải kết thúc trước khi scope được đóng hoàn toàn, kể cả khi có lỗi hoặc hủy.
5. **Phân biệt phiên bản**: không nhầm API preview JDK 24 với API đang có trong JDK 27, cũng không nhầm preview với API chuẩn như virtual threads (chính thức từ Java 21).

Đây là mô hình *structured concurrency*: các tác vụ con có quan hệ trực tiếp với tác vụ cha, được nhóm dưới một `StructuredTaskScope` có cấu trúc. Nó giúp quản lý lỗi, hủy, thời gian chờ và quan sát tác vụ thuận tiện hơn so với việc tạo thread rời rạc rồi tự lưu những `Future` không có cùng vòng đời.

### Vòng đời một scope

```text
Thread của tác vụ cha (owner)
   |
   +-- mở scope: StructuredTaskScope.open()
   |
   +-- fork subtask A ------> [virtual thread A] -> SUCCESS hoặc FAILED
   |
   +-- fork subtask B ------> [virtual thread B] -> SUCCESS hoặc FAILED
   |
   +-- join() ---------------- chờ theo chính sách Joiner
   |                            |
   |                            +-- nếu hủy: subtask chưa xong -> UNAVAILABLE
   |
   +-- đọc state() rồi dùng get()/exception() nếu hợp lệ
   |
   +-- close() -- chờ thread của các subtask kết thúc
   |
   +-- tiếp tục công việc của cha
```

**Hai thời điểm không đồng nghĩa:** `join()` chờ **điều kiện hoàn thành theo Joiner**, có thể được đánh thức sớm khi nhóm bị hủy; `close()` bảo đảm **các thread con đã kết thúc** trước khi thoát phạm vi. Vì vậy, sau `join()` một subtask có thể có trạng thái `UNAVAILABLE` nếu scope đã bị hủy; không phải mọi subtask đều đã trả về kết quả.

## 2. API hiện hành: vì sao chọn JDK 27 thay vì cú pháp Java 24?

| Phiên bản | Trạng thái | API/tập quán chính | Tính tương thích |
|---|---|---|---|
| **Java 24** | **Fourth Preview**, JEP 499 | `StructuredTaskScope` là lớp được khởi tạo bằng constructor; từng có `ShutdownOnFailure`, `ShutdownOnSuccess`, `joinUntil`. | **Không** xem đây là mã mẫu để sao chép sang JDK 27; các lớp/method này đã được thiết kế lại. |
| **Java 25 LTS** | **Fifth Preview**, JEP 505 | API chuyển sang `StructuredTaskScope.open(...)` và `Joiner`; `join()` theo chính sách, API/exception riêng của preview phiên bản 25. | Cần JDK 25 và tùy chọn preview; không dùng nhầm chữ ký/kiểu trả về mới của 27. |
| **Java 26** | **Sixth Preview**, JEP 525 | Tiếp tục tinh chỉnh hợp đồng Joiner và scope. | Cần đọc Javadoc bản 26 nếu build cho JDK 26. |
| **Java 27** | **Seventh Preview**, JEP 533 | `StructuredTaskScope<T,R,R_X extends Throwable>` là **interface**; `open()`, `fork()`, `join()`, `Joiner`; `join()` có thể trả `List<T>` và ném `ExecutionException` tùy Joiner. | Đây là **API preview mới nhất của bài**; phải bật preview và kiểm thử trên chính JDK 27. |

**Quy tắc:** một tính năng preview có thể thay đổi qua từng phiên bản. Không dùng `--release 25` để biên dịch ví dụ `StructuredTaskScope` của JDK 27; `--release 27` và `--enable-preview` phải đi cùng nhau **khi biên dịch trên JDK 27**. Ngoài ra, bản phát hành Java mới hơn có thể lại thay đổi API.

### Thành phần cần biết trong JDK 27

| Thành phần | Vai trò |
|---|---|
| `StructuredTaskScope.open()` | Mở scope dùng **chính sách mặc định**: tất cả subtask thành công thì `join()` trả `null`; nếu có subtask thất bại thì hủy phần còn lại và ném `ExecutionException`. |
| `scope.fork(Callable<? extends U>)` | Bắt đầu một subtask trả về `U`; trả handle `Subtask<U>`; mặc định chạy bằng **virtual thread**. |
| `scope.fork(Runnable)` | Bắt đầu công việc không cần giá trị trả về; khi thành công, `get()` trả `null`. |
| `scope.join()` | Owner chờ theo chính sách Joiner, có thể ném `InterruptedException` và ngoại lệ theo chính sách. |
| `subtask.state()` | Quan sát `SUCCESS`, `FAILED` hoặc `UNAVAILABLE`. |
| `subtask.get()` | Đọc kết quả thành công, **không phải thao tác chờ kiểu `Future.get()`**. |
| `subtask.exception()` | Đọc nguyên nhân của subtask thất bại; không dùng trên subtask thành công/chưa khả dụng. |
| `StructuredTaskScope.Joiner` | Quy định **khi nào đủ điều kiện dừng/chờ** và kết quả/ngoại lệ của `join()`. |
| `scope.close()` | Kết thúc scope; chờ các thread còn sống kết thúc. Nên dùng `try-with-resources`. |

Với `StructuredTaskScope.open()` mặc định, kiểu tổng quát của scope trên JDK 27 là `StructuredTaskScope<T, Void, ExecutionException>`; kiểu `T` cho phép các subtask trả về kiểu con của `T`. Khi dùng `var` mà không có ngữ cảnh ràng buộc hơn, có thể fork các tác vụ trả về `String` và `Integer` trong cùng scope, giống ví dụ chính thức của Oracle.

## 3. Ví dụ hoàn chỉnh: fork hai subtask, join rồi mới get

Tạo file **`CustomerProfileDemo.java`** trên JDK 27:

```java
import java.util.concurrent.ExecutionException;
import java.util.concurrent.StructuredTaskScope;
import java.util.concurrent.StructuredTaskScope.Subtask;

public class CustomerProfileDemo {
    static String fetchName() throws InterruptedException {
        Thread.sleep(70);
        return "Lan";
    }

    static int fetchPoints() throws InterruptedException {
        Thread.sleep(30);
        return 42;
    }

    public static void main(String[] args) throws InterruptedException {
        try (var scope = StructuredTaskScope.open()) {
            Subtask<String> name = scope.fork(CustomerProfileDemo::fetchName);
            Subtask<Integer> points = scope.fork(
                    CustomerProfileDemo::fetchPoints);

            // KHÔNG gọi name.get() hay points.get() ở đây.
            scope.join(); // chính sách mặc định: đợi cả hai thành công

            // Sau join thành công: cả hai phải có state SUCCESS.
            if (name.state() != Subtask.State.SUCCESS
                    || points.state() != Subtask.State.SUCCESS) {
                throw new IllegalStateException("Unexpected subtask state");
            }
            System.out.println("Khách hàng: " + name.get());
            System.out.println("Điểm: " + points.get());
        } catch (ExecutionException e) {
            System.err.println("Không thể tạo hồ sơ: " + e.getCause());
        }
    }
}
```

Lệnh chạy trên **đúng JDK 27**:

```bash
java -version
javac --enable-preview --release 27 CustomerProfileDemo.java
java --enable-preview CustomerProfileDemo
```

Kết quả khi cả hai subtask thành công:

```text
Khách hàng: Lan
Điểm: 42
```

Thời gian ngủ chỉ giúp mô phỏng hai yêu cầu I/O độc lập; **không dùng `Thread.sleep` làm cơ chế đồng bộ** trong ứng dụng thực. Thứ tự subtask hoàn thành không bắt buộc giống thứ tự `fork`. Việc kết quả được in theo thứ tự tên rồi điểm là do **owner** chỉ in sau khi `join`.

### Điều gì xảy ra khi một subtask thất bại?

Giả sử thay `fetchPoints()` bằng:

```java
static int fetchPoints() {
    throw new IllegalArgumentException("Dịch vụ điểm không hợp lệ");
}
```

Chính sách mặc định hủy scope khi subtask thất bại và `join()` ném `ExecutionException`; lỗi gốc có thể xem qua `getCause()`. Dòng đọc kết quả sau `join()` **không** chạy vì điều khiển chuyển sang `catch`. Subtask chưa xong bị yêu cầu hủy thông qua interrupt; `close()` vẫn đợi thread của nó thoát ra.

Đừng suy ra rằng subtask còn lại chắc chắn có `FAILED`: nếu bị hủy trước khi đưa ra kết quả cuối cùng, trạng thái quan sát của nó có thể là `UNAVAILABLE`. Đó là lý do phải tách **kết quả của `join`** khỏi **trạng thái cụ thể của từng `Subtask`**.

## 4. Subtask.State: ba trạng thái và thời điểm được đọc

Trong JDK 27, `Subtask.State` gồm đúng ba giá trị:

| `state()` | Ý nghĩa | `get()` có hợp lệ? | `exception()` có hợp lệ? |
|---|---|---|---|
| `SUCCESS` | Subtask hoàn thành bình thường, kết quả đã sẵn sàng. | **Có**, **sau khi owner đã join** hoặc trong callback `Joiner.onComplete` phù hợp. | **Không**. |
| `FAILED` | Subtask hoàn thành với exception/error. | **Không**. | **Có**, **sau khi owner đã join** hoặc trong callback `Joiner.onComplete` phù hợp. |
| `UNAVAILABLE` | Chưa có kết quả/lỗi công bố: ví dụ còn đang chạy, được fork khi scope đã hủy, hoặc bị hủy trước khi hoàn tất. | **Không**. | **Không**. |

**Ràng buộc về thời điểm:** lời gọi `state()` có thể thực hiện trước `join()` để **quan sát nhanh**, nhưng kết quả có thể đổi vì subtask đang chạy. **Owner không được gọi `get()`/`exception()` trước khi `join()`**, kể cả nếu `state()` tình cờ đã là `SUCCESS`/`FAILED`. Ngoại lệ hẹp là callback `Joiner.onComplete` được runtime gọi với subtask đã hoàn thành; đoạn callback kiểm tra state trước khi lấy kết quả.

Khi gọi sai, `get()` hoặc `exception()` ném `IllegalStateException`, chứ **không tự đợi** như `Future.get()`. Sau join, vẫn phải kiểm tra state, vì Joiner có thể trả về khi scope bị hủy và còn nhiều subtask `UNAVAILABLE`.

### Mẫu đọc state an toàn

Đoạn sau dành cho code **sau `scope.join()`**, bên trong owner thread:

```java
switch (task.state()) {
    case SUCCESS ->
        System.out.println("Kết quả: " + task.get());
    case FAILED ->
        System.out.println("Lỗi: " + task.exception());
    case UNAVAILABLE ->
        System.out.println("Không có kết quả khả dụng");
}
```

Ngược lại, đoạn dưới là **sai** dù subtask có thể đã chạy xong rất nhanh:

```java
var task = scope.fork(() -> "đã xong");
// SAI: owner chưa join.
// String value = task.get(); // IllegalStateException
scope.join();
String value = task.get();    // ĐÚNG khi task.state() == SUCCESS
```

**Không sử dụng `get()` trong vòng polling `while` để chờ**, và không dùng `Thread.sleep(...)` để thay `join()`. `state()` không phải một tín hiệu đồng bộ thay thế việc owner join theo hợp đồng Structured Concurrency.

## 5. Ví dụ trạng thái SUCCESS và FAILED trong cùng scope

Chính sách mặc định `open()` là **fail-fast**: khi một subtask thất bại, `join()` ném `ExecutionException`, có thể hủy những subtask khác. Vì thế, nếu mục tiêu là **quan sát mọi trạng thái, kể cả lỗi**, ta cần chính sách khác, không cố đọc tất cả `Subtask` sau một `join` đã ném lỗi.

Trong JDK 27, `Joiner.allUntil(Predicate)` trả về **danh sách `Subtask` theo thứ tự fork**. Predicate nhận một subtask vừa hoàn thành; nếu trả `true` thì yêu cầu hủy scope. Để **đợi tất cả thành công hoặc thất bại** trong ví dụ kiểm tra, dùng predicate luôn trả `false`. Như vậy, một thất bại **không** chủ động làm hủy sibling.

Tạo file **`InspectSubtasks.java`**:

```java
import java.util.List;
import java.util.concurrent.StructuredTaskScope;
import java.util.concurrent.StructuredTaskScope.Joiner;
import java.util.concurrent.StructuredTaskScope.Subtask;

public class InspectSubtasks {
    public static void main(String[] args) throws InterruptedException {
        // Chính sách không hủy sớm; kết quả join là danh sách subtask.
        var joiner = Joiner.<Integer>allUntil(task -> false);

        try (var scope = StructuredTaskScope.open(joiner)) {
            scope.fork(() -> 10);
            scope.fork(() -> Integer.parseInt("không phải số"));

            List<Subtask<Integer>> tasks = scope.join();
            for (int i = 0; i < tasks.size(); i++) {
                var task = tasks.get(i);
                switch (task.state()) {
                    case SUCCESS ->
                        System.out.println(i + ": SUCCESS = " + task.get());
                    case FAILED ->
                        System.out.println(i + ": FAILED = "
                                + task.exception().getClass().getSimpleName());
                    case UNAVAILABLE ->
                        System.out.println(i + ": UNAVAILABLE");
                }
            }
        }
    }
}
```

Biên dịch/chạy:

```bash
javac --enable-preview --release 27 InspectSubtasks.java
java --enable-preview InspectSubtasks
```

Đầu ra:

```text
0: SUCCESS = 10
1: FAILED = NumberFormatException
```

Ở đây, vòng lặp duyệt danh sách **sau `scope.join()`**; từng nhánh `switch` chỉ dùng phương thức hợp lệ với state. Dù subtask thứ hai hoàn tất **sớm hơn** subtask thứ nhất, danh sách do `allUntil` tạo vẫn sắp theo **thứ tự fork**, không phải thứ tự hoàn tất.

**Không dùng phương án `allUntil(task -> false)` một cách vô thức trong một service phải fail-fast.** Nó cố ý chờ tất cả tác vụ dù có tác vụ đã thất bại. Khi mọi kết quả đều bắt buộc thành công để tạo phản hồi, chính sách mặc định hoặc `allSuccessfulOrThrow()` hợp lý hơn.

### Khi hủy sớm thì có thể xuất hiện UNAVAILABLE

Thay predicate thành:

```java
var joiner = Joiner.<Integer>allUntil(
        task -> task.state() == Subtask.State.FAILED);
```

Khi một tác vụ thất bại, joiner yêu cầu hủy các tác vụ còn lại. `scope.join()` có thể trả về trước khi mọi thread thực sự kết thúc; danh sách trả về có thể chứa `UNAVAILABLE` cho tác vụ chưa báo kết quả lúc hủy. **Không giả định `UNAVAILABLE` luôn xuất hiện**: thời điểm chạy thực tế quyết định tác vụ nào kịp hoàn thành. Cả `SUCCESS` lẫn `FAILED` đều là trạng thái đã công bố **trước khi hủy**, không có một trạng thái riêng tên `CANCELLED` trong enum.

`Joiner.onComplete(...)` là callback do thread subtask gọi, vì vậy predicate và code tùy biến trong callback phải **thread-safe**; một số callback có thể chạy đồng thời. Predicate nên ngắn và không xử lý nghiệp vụ phức tạp.

## 6. Khi không cần giữ handle: joiner trả về kết quả

Với nhiều subtask **cùng kiểu trả về**, trong JDK 27 có thể dùng `Joiner.<T>allSuccessfulOrThrow()`. Khác cách giữ từng handle, `join()` của scope này trả thẳng **`List<T>`** theo thứ tự fork nếu tất cả thành công; nếu có subtask thất bại, nó ném `ExecutionException` và hủy những tác vụ không còn cần thiết.

Ví dụ riêng:

```java
import java.util.List;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.StructuredTaskScope;
import java.util.concurrent.StructuredTaskScope.Joiner;

public class SuccessfulResultsDemo {
    static List<String> loadNames()
            throws InterruptedException, ExecutionException {
        try (var scope = StructuredTaskScope.open(
                Joiner.<String>allSuccessfulOrThrow())) {
            scope.fork(() -> "An");
            scope.fork(() -> "Bình");
            return scope.join(); // JDK 27: List<String>, không phải Stream
        }
    }

    public static void main(String[] args) throws Exception {
        System.out.println(loadNames());
    }
}
```

Chạy trên JDK 27 với `--enable-preview` như ví dụ trước, kết quả là `[An, Bình]`. Khi dùng joiner trả kết quả trực tiếp, người gọi không cần `Subtask.get()`. Với **nhiều kiểu kết quả khác nhau**, dùng `StructuredTaskScope.open()` mặc định và giữ từng `Subtask<U>` như mục 3.

Một số chính sách hiện hành khác:

| Joiner JDK 27 | Kết quả `join()` | Khi nào dùng |
|---|---|---|
| `awaitAllSuccessfulOrThrow()` | `null` nếu tất cả thành công; `ExecutionException` nếu có lỗi. | Cần từng handle có thể thuộc **kiểu khác nhau**, đọc sau khi join. |
| `allSuccessfulOrThrow()` | `List<T>` nếu tất cả thành công, theo thứ tự fork. | Nhiều `Callable<T>` đồng nhất, cần đủ mọi kết quả. |
| `anySuccessfulOrThrow()` | Một giá trị `T` từ subtask thành công; hủy sibling còn lại. | Đua nhiều nguồn tương đương, chỉ cần **một** phản hồi hợp lệ. |
| `allUntil(predicate)` | `List<Subtask<T>>`, có thể chứa `UNAVAILABLE`. | Quan sát state hoặc tự định nghĩa điều kiện hủy. |

**Đừng dùng sai kiểu kết quả giữa các phiên bản:** tài liệu Structured Concurrency **JDK 25** mô tả `allSuccessfulOrThrow()` trả về **stream các `Subtask`**; tài liệu **JDK 27** mô tả `List<T>`. Khi nâng JDK preview cần sửa code gọi `join()` và cách truy cập `Subtask` tương ứng, không chỉ đổi số phiên bản lệnh biên dịch.

## 7. Chủ sở hữu scope, đóng scope, hủy và xử lý interruption

### Owner là ai?

**Owner** là thread đã gọi `StructuredTaskScope.open(...)`. Theo API JDK 27:

- Owner mở và đóng scope, gọi `fork()`, `join()` và xử lý kết quả.
- Subtask chạy trong thread riêng; mặc định là **virtual thread**.
- Không được giao scope cho một thread bất kỳ để gọi `join()` hoặc `close()`; các thao tác giới hạn owner có thể ném `WrongThreadException`.
- Không gọi thêm `fork()` sau `join()`, không bỏ qua `join()` khi đã fork rồi đóng scope.
- Scope có thể lồng nhau trong subtask để tạo cây tác vụ và kế thừa `ScopedValue` theo hợp đồng của JDK (giá trị chia sẻ nên bất biến hoặc được đồng bộ đúng cách).

**Mẫu cấu trúc được khuyến nghị:**

```java
try (var scope = StructuredTaskScope.open()) {
    var first = scope.fork(() -> firstCall());
    var second = scope.fork(() -> secondCall());

    scope.join(); // có thể trả hoặc ném lỗi theo policy
    // Đọc kết quả có guard state đúng tại đây.
} // close tự động, không để thread con vượt khỏi vòng đời này
```

Đây là khung minh họa, vì `firstCall`/`secondCall` là các hàm do ứng dụng cung cấp; những file Java đầy đủ nằm ở mục 3, 5 và 6.

### `join()` không thay `close()`

`join()` có thể thức dậy khi chính sách thỏa, ví dụ “một subtask thất bại” hoặc “có một kết quả thành công” — **không đồng nghĩa các sibling đã dừng hẳn**. Khi scope bị hủy, runtime yêu cầu dừng các subtask còn chạy (thường qua `interrupt`). `close()` **đợi** các thread đó kết thúc trước khi rời khối `try`.

Nếu subtask bỏ qua interruption hoặc thực hiện I/O không thể interrupt, việc đóng scope có thể chờ rất lâu, thậm chí vô hạn. Vì thế:

- Trong subtask, ưu tiên tác vụ I/O hỗ trợ interrupt và timeout.
- Nếu nhận `InterruptedException` khi công việc không thể tiếp tục, cho phép nó lan ra hoặc khôi phục interruption sau khi cleanup; đừng âm thầm nuốt.
- Không dùng một `while(true)` bận chờ rồi bỏ qua trạng thái interrupt.
- Thiết kế **timeout của scope lẫn timeout phía client mạng/database** khi cần deadline thực tế.
- Không trả `Subtask` ra khỏi scope để consumer khác gọi `get()` trước khi owner join; tốt hơn chuyển ra dữ liệu kết quả sau join.

### Timeout trên JDK 27

Phần cấu hình có overload `open(config -> config.withTimeout(Duration))`. Thời gian bắt đầu tính từ lúc **mở scope**; nếu hết hạn trước hoặc trong `join()`, scope bị hủy. Với chính sách mặc định JDK 27, `join()` ném `ExecutionException` có **cause** là `StructuredTaskScope.CancelledByTimeoutException`.

```java
import java.time.Duration;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.StructuredTaskScope;

static void withDeadline() throws InterruptedException {
    try (var scope = StructuredTaskScope.open(
            config -> config.withTimeout(Duration.ofMillis(200)))) {
        scope.fork(() -> {
            Thread.sleep(1_000);
            return "chậm";
        });
        scope.join();
    } catch (ExecutionException failure) {
        if (failure.getCause()
                instanceof StructuredTaskScope.CancelledByTimeoutException) {
            System.out.println("Quá thời hạn xử lý");
        } else {
            System.out.println("Subtask thất bại: " + failure.getCause());
        }
    }
}
```

Đây là **phương thức trích đoạn**: đặt vào một class và gọi từ `main` để thử. Khi timeout, subtask `Thread.sleep` phản hồi interruption; `close()` phải đợi subtask thoát ra. **Không dùng `joinUntil(Instant)` từ ví dụ Java 24** — đó là cú pháp preview đời cũ. Một `Joiner` tùy biến có thể có chính sách timeout khác, vì vậy luôn kiểm tra tài liệu của Joiner đang dùng.

## 8. Những điểm dễ hiểu sai khi đọc `state()`

| Cách làm / nhận định | Vấn đề | Cách đúng |
|---|---|---|
| “Fork xong thì gọi `subtask.get()`; nó sẽ tự đợi giống `Future.get()`.” | **Sai:** `Subtask.get()` không phải hàm chờ, owner chưa join sẽ nhận `IllegalStateException`. | Owner gọi `scope.join()` trước, sau đó kiểm tra `SUCCESS` rồi `get()`. |
| “`state() == SUCCESS` trước join cho phép owner get luôn.” | **Sai về thời điểm** dù kết quả đã sẵn sàng. | Chờ owner join; ngoại lệ hẹp chỉ ở callback `Joiner.onComplete` thích hợp. |
| “Gọi `exception()` trên mọi subtask sau join để xem có lỗi không.” | `exception()` ném `IllegalStateException` nếu state không là `FAILED`. | `switch(state())`, chỉ truy cập exception khi FAILED. |
| “`UNAVAILABLE` chắc chắn là tác vụ bị hủy thành công.” | Có thể chỉ là đang chạy; sau hủy có thể là không có outcome được công bố. | Dùng nó để biểu thị **không có kết quả/lỗi khả dụng**, không kết luận về thời điểm thread chết. |
| “`join()` mặc định luôn đợi tất cả dù có lỗi.” | Chính sách mặc định hủy khi có lỗi, có thể về sớm. | Tách ngữ nghĩa chờ chính sách và `close()` chờ thread kết thúc. |
| “Sau `join()` bị lỗi cứ đọc `get()` của tất cả subtask.” | Sibling có thể chưa thành công hoặc `UNAVAILABLE`. | Xử lý `ExecutionException`; muốn quan sát từng state hãy dùng Joiner phù hợp. |
| “Các subtask được in theo thứ tự hoàn tất.” | Thứ tự hoàn tất bất định, `allUntil` trả danh sách theo thứ tự **fork**. | Sắp xếp/ghép theo yêu cầu nghiệp vụ sau join. |
| “`StructuredTaskScope` đã final trong Java 24/27.” | **Sai:** JEP 499 và JEP 533 đều thuộc preview. | Ghi rõ phiên bản preview, kích hoạt cờ và xem xét chi phí nâng cấp. |
| “Có thể dùng JDK 27 preview trên JDK 25 chỉ nhờ `--release 25`.” | API preview thay đổi và chỉ dùng đúng phiên bản compiler đang hỗ trợ nó. | Biên dịch với `--release 27 --enable-preview` trên JDK 27; viết code riêng nếu nhắm JDK 25. |

## 9. Khi không muốn phụ thuộc preview: phương án ổn định

Structured Concurrency có giá trị thiết kế lớn, nhưng vì vẫn là **preview trong JDK 27**, một thư viện phát hành rộng hoặc dự án cần giữ tương thích **JDK 25 LTS / JDK 21 LTS** nên cân nhắc **virtual threads và `ExecutorService` ổn định** (virtual threads chính thức từ [JEP 444](https://openjdk.org/jeps/444), Java 21).

Ví dụ **không dùng Structured Concurrency** và **không cần `--enable-preview`**, chạy trên JDK 21+:

```java
import java.util.concurrent.ExecutionException;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

public class StableVirtualThreadDemo {
    public static void main(String[] args) throws Exception {
        try (var executor = Executors.newVirtualThreadPerTaskExecutor()) {
            Future<String> name = executor.submit(() -> "Lan");
            Future<Integer> points = executor.submit(() -> 42);

            try {
                // Future.get() CHỜ nếu task chưa hoàn thành;
                // khác với StructuredTaskScope.Subtask.get().
                System.out.println(name.get() + ": " + points.get());
            } catch (InterruptedException | ExecutionException e) {
                name.cancel(true);
                points.cancel(true);
                throw e;
            }
        }
    }
}
```

Biên dịch/chạy trên JDK 25 (hoặc 21 nếu chọn target 21):

```bash
javac --release 21 StableVirtualThreadDemo.java
java StableVirtualThreadDemo
```

**Khác biệt thực sự:** `ExecutorService` và `Future` đã ổn định, nhưng ứng dụng phải **tự** quyết định chính sách hủy, phối hợp lỗi, kết quả và vòng đời; `Future.get()` đợi riêng từng task và không gom chúng theo `Joiner`. Ví dụ có hủy trong `catch` để tránh quên sibling, nhưng **không phải bản sao hoàn toàn** semantics của Structured Concurrency. Nếu dùng một API preview trong production, phải có chiến lược nâng JDK và kiểm thử trước mỗi lần thay đổi bản preview.

### Liên hệ với các khả năng khác của Java 24

- **Virtual threads:** làm việc chờ I/O hiệu quả hơn trong nhiều trường hợp; `StructuredTaskScope` dùng virtual threads theo mặc định, nhưng **hai tính năng có trạng thái ổn định khác nhau**. Cải tiến về pinning trong Java 24 (JEP 491) không biến Structured Concurrency thành API chính thức.
- **Stream Gatherers / Class-File API:** đều đã chính thức từ Java 24; không dùng cờ preview chỉ để gọi chúng. Không nhầm trạng thái “final” của các API này với Structured Concurrency.
- **AOT và mật mã hậu lượng tử:** thuộc những nhóm khả năng khác, có API/tùy chọn và yêu cầu kiểm thử riêng; không quyết định thời điểm hợp lệ để đọc `Subtask`.

## 10. Checklist kiểm thử và nâng cấp

| Kịch bản | Điều cần quan sát |
|---|---|
| Cả hai tác vụ thành công | Với `open()` mặc định, `join()` trả bình thường; sau đó hai `Subtask.state()` đều `SUCCESS`, `get()` trả đúng giá trị. |
| Một tác vụ ném exception | Scope mặc định hủy sibling và `join()` ném `ExecutionException` có `cause` là lỗi gốc; không được tiếp tục mặc định dùng `get()` trên mọi handle. |
| Một subtask đã xong **trước** `join` | `state()` có thể là `SUCCESS`, nhưng owner **vẫn không được gọi `get()` trước khi join**. |
| Joiner không hủy khi thất bại | Dùng `allUntil(task -> false)`, sau `join` nhận danh sách có thể chứa đồng thời `SUCCESS` và `FAILED`; gọi đúng `get()`/`exception()` theo state. |
| Joiner hủy sớm | Tác vụ không kịp công bố kết quả có thể `UNAVAILABLE`; không gọi `get()` hoặc `exception()` trên nó. |
| Timeout | Với chính sách mặc định JDK 27, kiểm tra `ExecutionException.getCause()` là `CancelledByTimeoutException`; `close()` vẫn đợi subtask thoát. |
| Owner bị interrupt | `join()` có thể ném `InterruptedException`; xử lý cleanup và interruption đúng hợp đồng. |
| Subtask không phản hồi interrupt | `close()` có nguy cơ chờ kéo dài; kiểm tra timeout I/O và khả năng cancel trong từng client thực tế. |
| Chạy trên JDK 25 thay vì 27 | Không giả định code preview biên dịch chéo; kiểm tra signature `StructuredTaskScope`, Joiner, kết quả `join` và exception **theo Javadoc phiên bản 25**. |

Để kiểm tra đầu ra và hiệu năng thực, đừng dựa vào thứ tự `println` từ các virtual threads: lịch chạy thread không tất định. Hãy kiểm tra **invariant quan sát được** (tập kết quả, loại lỗi, thời điểm được phép đọc, tác vụ kết thúc sau close). Với I/O thực tế, cần thêm **deadline, logging, metrics, propagation của context, giới hạn kết nối và test cancellation**. `jcmd` có thể cung cấp thread dump để quan sát cấu trúc nhiệm vụ, nhưng kết quả dump chỉ là công cụ hỗ trợ chẩn đoán, không thay thế test.

### Câu hỏi tự kiểm tra

1. Vì sao owner có thể đọc `subtask.state()` trước `join()` mà vẫn không được gọi `subtask.get()`, kể cả nếu state đã là `SUCCESS`?
2. Nếu một subtask thất bại trong scope dùng chính sách mặc định, `join()` trên **JDK 27** ném gì? Khi nào cần quan sát `getCause()`?
3. Với `allUntil(task -> false)`, vì sao sau `join()` có thể cùng thấy `SUCCESS` và `FAILED` thay vì join ném lỗi?
4. `UNAVAILABLE` có nghĩa là thread đã dừng hẳn hay chỉ là outcome chưa khả dụng? Thành phần nào bảo đảm thread con đã dừng trước khi cha tiếp tục ra ngoài scope?
5. Tại sao `Future.get()` của `ExecutorService` và `Subtask.get()` của `StructuredTaskScope` không thể thay thế cơ học cho nhau?
6. Vì sao mã Java 24 dùng `new StructuredTaskScope.ShutdownOnFailure()` không phải hướng dẫn hiện hành cho JDK 27? Cần đọc tài liệu và chuyển sang cơ chế nào?
7. Với dịch vụ gọi hai backend, khi nào chọn `allSuccessfulOrThrow`, khi nào chọn `anySuccessfulOrThrow`? Tác vụ bị hủy phải phản ứng với interruption như thế nào?

## 11. Tài liệu chính thức và hướng kiểm chứng

- [Oracle — Structured Concurrency, JDK 27](https://docs.oracle.com/en/java/javase/27/core/structured-concurrency.html): ví dụ `open`, `fork`, `join`, `Joiner`, timeout và xử lý exception ở bản preview hiện hành.
- [Oracle — `StructuredTaskScope` JDK 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html): interface ba tham số kiểu, quản lý owner, chính sách mặc định, `open`, `fork`, `join` và `close`.
- [Oracle — `StructuredTaskScope.Subtask` JDK 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.Subtask.html): quy định **thời điểm cho phép** gọi `get()` và `exception()`.
- [Oracle — `Subtask.State` JDK 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.Subtask.State.html): `SUCCESS`, `FAILED` và `UNAVAILABLE`.
- [Oracle — `StructuredTaskScope.Joiner` JDK 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.Joiner.html): `allSuccessfulOrThrow`, `anySuccessfulOrThrow`, `awaitAllSuccessfulOrThrow`, `allUntil`, kết quả typed và ngoại lệ.
- [Oracle — Preview List JDK 27](https://docs.oracle.com/en/java/javase/27/docs/api/preview-list.html): xác nhận Structured Concurrency **vẫn preview**, không phải API ổn định.
- [OpenJDK — JEP 533, Seventh Preview](https://openjdk.org/jeps/533): thiết kế preview của JDK 27.
- [Oracle — Structured Concurrency, JDK 25](https://docs.oracle.com/en/java/javase/25/core/structured-concurrency.html): **chỉ** dùng để chuyển mã hoặc hỗ trợ riêng JDK 25; không trộn ví dụ bản 25 với bản 27.
- [OpenJDK — JEP 505, Fifth Preview](https://openjdk.org/jeps/505), [JEP 525, Sixth Preview](https://openjdk.org/jeps/525), [JEP 499, Fourth Preview](https://openjdk.org/jeps/499): mốc lịch sử để phân biệt API đã thay đổi, không phải khuyến nghị sử dụng cú pháp cũ.
- [OpenJDK — JEP 444, Virtual Threads](https://openjdk.org/jeps/444): lựa chọn concurrency **chính thức từ Java 21** nếu dự án không chấp nhận phụ thuộc preview.

**Ghi nhớ:** **Fork** bắt đầu các subtask, **join** là mốc đồng bộ theo chính sách scope, và **`Subtask.get()` không phải phép chờ**. Sau khi owner đã `join()`, chỉ gọi `get()` nếu `state() == SUCCESS`, chỉ gọi `exception()` nếu `state() == FAILED`, và không đọc hai giá trị ấy khi `UNAVAILABLE`. **JDK 27 vẫn sử dụng preview API**, do đó cách áp dụng hợp lý ngày nay là đánh giá lợi ích, chấp nhận yêu cầu `--enable-preview` và chuẩn bị kiểm thử/điều chỉnh khi nâng JDK.
