# Vòng đời `StructuredTaskScope` trong `try-with-resources`

## 1. Mục tiêu bài học và trạng thái theo phiên bản

`StructuredTaskScope` là API của **Structured Concurrency**, một cách tổ chức nhiều tác vụ đồng thời thành **một đơn vị công việc có vòng đời rõ ràng**. Thay vì để các `Future` hoặc thread con sống ngoài phạm vi của hàm gọi, scope quản lý việc tạo subtasks, chờ kết quả, xử lý thất bại và kết thúc các subtasks trước khi rời phạm vi.

Bài này thuộc chương **Structured Concurrency** trong module **JAVA_VERSION_JAVA24**. Đề bài cụ thể là **vòng đời của `StructuredTaskScope` trong `try-with-resources`**: tạo scope, `fork`, `join`, xử lý kết quả, `shutdown` và `close`, kể cả các đường đi lỗi, hủy, timeout và interrupt.

> **Quan trọng khi dùng kiến thức hiện nay (29/11/2026):** `StructuredTaskScope` trong **JDK 24 là preview lần thứ tư theo JEP 499**. Từ **JDK 25**, API thay đổi lớn: dùng `StructuredTaskScope.open(...)` và chính sách `Joiner` thay cho các constructor/`ShutdownOnFailure`/`ShutdownOnSuccess` của Java 24. **JDK 27 vẫn là preview lần bảy (JEP 533)**. **JEP 543 đã được tích hợp vào mã nguồn JDK 28** để chuẩn hóa API, nhưng **JDK 28 chưa phát hành GA** vào ngày viết bài. Do vậy, cú pháp Java 24 dưới đây được giữ nhằm **hiểu, kiểm thử và di trú đúng mã Java 24**, không phải mẫu để chép nguyên vào dự án mới nhắm JDK 27/28.

| JDK | Trạng thái Structured Concurrency | Cách mở scope chủ đạo |
| --- | --- | --- |
| Java 19–20 | Incubator — JEP 428/437 | API incubator, chỉ dùng để đối chiếu lịch sử |
| Java 21–23 | Preview 1–3 — JEP 453/462/480 | Dạng `new StructuredTaskScope...` |
| **Java 24** | **Preview lần 4 — JEP 499** | **`new StructuredTaskScope<>()` hoặc `new StructuredTaskScope.ShutdownOnFailure()`**, cần `--enable-preview` |
| Java 25 | Preview lần 5 — JEP 505; **thiết kế API thay đổi** | `StructuredTaskScope.open(...)`, `Joiner` |
| Java 26 | Preview lần 6 — JEP 525 | `open(...)`, `Joiner` có chỉnh sửa chữ ký |
| **Java 27** | **Preview lần 7 — JEP 533** | `open(...)`; vẫn cần `--enable-preview` |
| **Java 28 (đang phát triển)** | **JEP 543 đã integrated, dự kiến chuẩn hóa**; chưa có GA tính tới 29/11/2026 | Theo API JDK 27, nhưng chỉ nên đánh giá qua JDK 28 EA và kiểm tra khi GA |

Những **nguyên tắc** như cha–con, `fork → join → close`, giới hạn thời gian tồn tại của subtask và cancellation hợp tác vẫn hữu ích lâu dài. **Không đồng nhất những nguyên tắc ấy với chữ ký Java 24 đã bị thay thế trong các JDK sau.**

Sau bài học, bạn có thể:

1. Giải thích ai là **owner thread**, một scope được mở/đóng khi nào và vì sao `close()` là “ranh giới an toàn” chứ không chỉ giải phóng một đối tượng.
2. Phân biệt `fork`, `join`, `joinUntil`, `shutdown` và `close`; hiểu khi nào có thể đọc `Subtask.get()` hoặc `Subtask.exception()`.
3. Sử dụng `try-with-resources` đúng với ba chính sách trong **Java 24**: scope thường, `ShutdownOnFailure` và `ShutdownOnSuccess`.
4. Chẩn đoán việc quên `join`, gọi từ thread không sở hữu, timeout, interrupt, subtask không đáp ứng hủy và lồng scope sai cấu trúc.
5. Chuyển sang cách viết mới theo Javadoc **Java 25–27**, đồng thời đánh giá JEP 543 cho Java 28 thay vì dựa vào ví dụ preview cũ.

Nguồn chính: [JEP 499 — Structured Concurrency (Fourth Preview)](https://openjdk.org/jeps/499), [Oracle JDK 24 — Structured Concurrency](https://docs.oracle.com/en/java/javase/24/core/structured-concurrency.html), [Javadoc JDK 24 — StructuredTaskScope](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html).

## 2. Vì sao một task scope cần có vòng đời hữu hạn?

Giả sử một request phải truy vấn hai dịch vụ song song rồi ghép kết quả:

```text
Request (owner)
  ├─ Subtask A: tải thông tin khách hàng
  └─ Subtask B: tải quyền truy cập
       ↓
    Tập hợp kết quả
       ↓
    Trả response
```

Nếu tự khởi tạo thread hoặc `CompletableFuture` mà không quản lý đủ đường đi ngoại lệ, request có thể đã kết thúc nhưng A/B vẫn chạy, hoặc A lỗi mà B tiếp tục tiêu tốn tài nguyên vô ích. Structured Concurrency đề xuất **cấu trúc cây**: subtasks thuộc về một scope do owner mở ra, và owner chỉ có thể rời scope sau khi các thread con đã kết thúc.

```mermaid
flowchart TD
    A[Owner mở scope trong try-with-resources] --> B[scope.fork A]
    B --> C[scope.fork B]
    C --> D[scope.join hoặc joinUntil]
    D --> E{Kết quả và chính sách}
    E -->|Đủ thành công| F[Owner đọc Subtask.get]
    E -->|Lỗi, timeout hoặc interrupt| G[Xử lý lỗi / hủy]
    F --> H[Tự động scope.close]
    G --> H
    H --> I[Ngắt subtasks chưa xong và CHỜ thread con chấm dứt]
    I --> J[Owner đi tiếp ngoài try]
```

Sơ đồ biểu diễn **cấu trúc vòng đời**, không phải thứ tự kết thúc thực tế. A và B thực thi đồng thời; chính sách `ShutdownOnFailure` hoặc `ShutdownOnSuccess` có thể cho `join` thức dậy **trước khi tất cả subtasks thực sự dừng**, nhưng **`close` vẫn chờ** các thread còn lại kết thúc.

### 2.1. Owner thread là gì?

**Owner** là thread gọi constructor tạo `StructuredTaskScope` trên JDK 24. Tùy constructor, mặc định mỗi lần `fork(Callable)` bắt đầu **một virtual thread** riêng. `fork` trả về một `StructuredTaskScope.Subtask<T>`, tức handle theo dõi kết quả của subtask; nó **không** phải `Future` và không đồng nghĩa với `Thread`.

Javadoc JDK 24 áp đặt quy tắc **owner-only** cho `join`/`joinUntil` và `close`. Riêng `fork` và `shutdown` có thể được gọi bởi **owner hoặc một thread nằm trong scope (kể cả scope con)**, với những kiểm tra về cấu trúc và scoped-value bindings. Thread hoàn toàn ở ngoài cấu trúc này không được thao tác với scope. Không chuyền scope ra một thread tùy ý để gọi `join()` hoặc `close()`; việc đó gây `WrongThreadException`. Các subtasks có thể tự mở **scope con** trong thread của mình; đây là một phần của cấu trúc cha–con hợp lệ.

### 2.2. Vì sao phải dùng `try-with-resources`?

`StructuredTaskScope` thực hiện `AutoCloseable`. Khi viết:

```java
try (var scope = new StructuredTaskScope<Object>()) {
    // fork, join, đọc kết quả
} // Java tự gọi scope.close() kể cả khi khối try ném ngoại lệ
```

JVM thực hiện `close()` trên cả **đường bình thường** lẫn **đường bất thường** (ví dụ lỗi khi tạo tác vụ, exception từ code xử lý kết quả, hoặc owner bị interrupt). Đây là cơ chế bảo đảm các tác vụ con không đơn giản bị bỏ lại sau khi request cha rời phạm vi. Tuy nhiên, **`close` có thể chờ rất lâu** nếu subtask không chịu kết thúc khi bị interrupt.

## 3. Vòng đời Java 24: `open → fork → join → results → close`

### 3.1. Các hành động và điều kiện hợp lệ

| Bước | Thao tác trên JDK 24 | Ý nghĩa và điều cần nhớ |
| --- | --- | --- |
| **Tạo** | `new StructuredTaskScope<Object>()` | Owner là thread hiện tại; mặc định sẽ tạo virtual threads |
| **Fork** | `scope.fork(callable)` | Mở một subtask, tạo thread chạy `Callable.call()`, trả `Subtask<T>` |
| **Join** | `scope.join()` | Owner chờ mọi subtask hoàn thành hoặc scope bị shutdown/owner bị interrupt |
| **Đọc kết quả** | `subtask.state()`, `subtask.get()`, `subtask.exception()` | Owner cần gọi `join` trước; chỉ `get` khi state là `SUCCESS`, `exception` khi `FAILED` |
| **Shutdown sớm** | `scope.shutdown()` | Ngăn bắt đầu tác vụ mới, gửi interrupt tới các thread chưa xong, đánh thức owner đang `join` |
| **Close** | `scope.close()` ngầm ở cuối `try` | Shutdown nếu cần, sau đó **chờ tất cả thread con dừng hẳn**, rồi giải phóng scope |

`join()` **không đóng scope**; `shutdown()` **không đồng nghĩa với `close()`**. Đặc biệt, trong scope thường của Java 24, một subtask thất bại **không tự động làm `join` ném lỗi của subtask**; sau khi `join`, owner phải kiểm tra từng `Subtask.State` hoặc sử dụng chính sách `ShutdownOnFailure` khi cần fail-fast.

### 3.2. Ba trạng thái của `Subtask`

Java 24 định nghĩa:

- **`SUCCESS`:** subtask đã hoàn thành và có thể lấy kết quả bằng `get()`, kể cả khi kết quả là `null`.
- **`FAILED`:** subtask hoàn thành bằng exception, xem qua `exception()`.
- **`UNAVAILABLE`:** kết quả/exception chưa sẵn có, bao gồm khi chưa hoàn thành, hoàn thành sau khi scope bị shutdown, hoặc được fork khi scope đã shutdown.

**Không có một trạng thái riêng tên `CANCELLED` trong enum `Subtask.State` của JDK 24.** Không được suy ra “mọi subtask sau khi scope.shutdown đã `FAILED`”; tác vụ bị gián đoạn và hoàn thành muộn có thể mang trạng thái `UNAVAILABLE` theo chính sách và thời điểm xảy ra.

Đối với **owner**, Javadoc yêu cầu đã thực hiện `join`/`joinUntil` sau `fork` trước khi gọi `get()` hoặc `exception()`. Đọc `get()` trước `join` gây `IllegalStateException`, ngay cả khi bạn nghĩ subtask đã chạy xong. Điều này giúp ngăn xử lý kết quả theo thời điểm bất định.

## 4. Ví dụ 1 — Scope thường với `try-with-resources` trên JDK 24

Tạo `ScopeLifecycle24.java`:

```java
import java.util.concurrent.StructuredTaskScope;
import java.util.concurrent.StructuredTaskScope.Subtask;

public class ScopeLifecycle24 {
    private static String loadProfile() throws InterruptedException {
        Thread.sleep(100); // đại diện cho một thao tác chờ I/O
        return "user-42";
    }

    private static Integer loadPermissionCount() throws InterruptedException {
        Thread.sleep(80);
        return 3;
    }

    public static void main(String[] args) throws InterruptedException {
        try (var scope = new StructuredTaskScope<Object>()) {
            Subtask<String> profile = scope.fork(
                    ScopeLifecycle24::loadProfile);
            Subtask<Integer> permissions = scope.fork(
                    ScopeLifecycle24::loadPermissionCount);

            scope.join(); // owner đã đợi cả hai subtask

            if (profile.state() == Subtask.State.SUCCESS
                    && permissions.state() == Subtask.State.SUCCESS) {
                System.out.println(profile.get() + " / " + permissions.get());
            } else {
                System.out.println("Some subtasks failed");
            }
        } // tự gọi close; không còn subtask nào chạy sau đây
        System.out.println("scope closed");
    }
}
```

Trên **JDK 24**:

```bash
java --version
javac --version
javac --enable-preview --release 24 ScopeLifecycle24.java
java --enable-preview ScopeLifecycle24
```

Kết quả logic mong đợi:

```text
user-42 / 3
scope closed
```

Vì `Thread.sleep` minh họa một tác vụ chờ, hai subtasks có thể thực thi đồng thời; không có lời hứa chính xác về thời gian mỗi task được scheduler chạy. `try-with-resources` đảm bảo scope được đóng dù có ngoại lệ. Nếu cần thử nhanh một file, trên đúng JDK 24 cũng có thể dùng:

```bash
java --enable-preview --source 24 ScopeLifecycle24.java
```

**Cấu hình preview:** Trong `javac`, dùng `--enable-preview` cùng `--release 24` hoặc `-source 24`. Runtime cũng cần `--enable-preview` khi chạy class từ preview. JDK mới hơn không thể “bật lại API preview Java 24” bằng `--release 24 --enable-preview`; phải build theo API và quy tắc **của JDK đích**.

## 5. Ví dụ 2 — Scope fail-fast: `ShutdownOnFailure`

Trong nhiều request, **cần đủ cả hai kết quả**; nếu một task thất bại, kết quả task còn lại trở nên vô ích. Java 24 cung cấp `StructuredTaskScope.ShutdownOnFailure` để **ghi nhận lỗi đầu tiên**, gửi interrupt tới các task chưa hoàn thành và đánh thức owner đang join.

Tạo `FailurePolicy24.java`:

```java
import java.util.concurrent.ExecutionException;
import java.util.concurrent.StructuredTaskScope;

public class FailurePolicy24 {
    public static void main(String[] args)
            throws InterruptedException, ExecutionException {
        try (var scope = new StructuredTaskScope.ShutdownOnFailure()) {
            var account = scope.fork(() -> {
                Thread.sleep(40);
                return "account-A";
            });
            var balance = scope.fork(() -> {
                Thread.sleep(80);
                return 150;
            });

            scope.join().throwIfFailed();

            // Chỉ tới đây nếu không subtask nào thất bại
            System.out.println(account.get() + " / " + balance.get());
        }
    }
}
```

Chạy trên JDK 24 với:

```bash
javac --enable-preview --release 24 FailurePolicy24.java
java --enable-preview FailurePolicy24
```

Nếu thay thân `balance` bằng `throw new IllegalStateException("service unavailable");`, `scope.join()` có thể thức dậy khi phát hiện thất bại, và `throwIfFailed()` ném `ExecutionException` chứa exception từ subtask làm `cause`. `close()` vẫn chạy trên đường exception và **chờ** các thread còn lại kết thúc. Có thể bắt `ExecutionException` ở ngoài `try` để chuyển thành mã lỗi HTTP phù hợp hoặc gắn correlation ID.

**Hai hiểu nhầm cần tránh:** `join()` của `ShutdownOnFailure` có thể **trả về sớm**, không có nghĩa mọi task đã dừng ngay. Ngoài ra, **interrupt không phải “kill thread”**: mã đang chạy cần hỗ trợ interrupt đúng cách. Một subtask mắc kẹt trong native I/O không interruptible có thể kéo dài `close`.

### 5.1. Timeout: `joinUntil(Instant)` không phải hard deadline của `close`

Ví dụ Java 24:

```java
import java.time.Instant;
import java.util.concurrent.StructuredTaskScope;
import java.util.concurrent.TimeoutException;

public class Timeout24 {
    public static void main(String[] args) throws Exception {
        try (var scope = new StructuredTaskScope.ShutdownOnFailure()) {
            var slow = scope.fork(() -> {
                Thread.sleep(5_000);
                return "slow-response";
            });

            // Deadline tuyệt đối được tính ở thời điểm đợi.
            scope.joinUntil(Instant.now().plusMillis(200)).throwIfFailed();
            System.out.println(slow.get());
        } catch (TimeoutException timeout) {
            System.out.println("request timed out");
        }
    }
}
```

Ở JDK 24, `joinUntil` ném `TimeoutException` nếu vượt deadline; khi block `try` thoát, `close` shutdown và chờ những subtasks chưa xong. Nếu subtasks tôn trọng interrupt, thời gian chờ bổ sung thường nhỏ, nhưng **không có bảo đảm request sẽ thoát đúng 200 ms**. Với tác vụ giao tiếp mạng/DB, cần cấu hình timeout ở chính thư viện I/O, deadline tổng thể và khả năng hủy của client; `joinUntil` không thay tất cả các timeout đó.

## 6. Ví dụ 3 — `ShutdownOnSuccess`: dừng khi đã có kết quả hợp lệ

Một use case khác là gọi nhiều nguồn **thay thế lẫn nhau**: lấy kết quả thành công đầu tiên từ cache/CDN và dịch vụ dự phòng. Java 24 cung cấp `ShutdownOnSuccess<T>`:

```java
import java.util.concurrent.StructuredTaskScope;

public class FirstSuccess24 {
    public static void main(String[] args) throws Exception {
        try (var scope = new StructuredTaskScope.ShutdownOnSuccess<String>()) {
            scope.fork(() -> {
                Thread.sleep(70);
                return "primary";
            });
            scope.fork(() -> {
                Thread.sleep(100);
                return "fallback";
            });

            scope.join();
            String selected = scope.result();
            System.out.println("winner=" + selected);
        } // close chờ task bị interrupt thực sự kết thúc
    }
}
```

Ví dụ này in một kết quả thành công; trong điều kiện bình thường `primary` có thể thắng, **nhưng không bảo đảm** kết quả “primary” trên mọi máy vì lịch chạy không tất định. Nếu tất cả subtasks thất bại, `result()` ném `ExecutionException`. Các subtasks chưa cần nữa được **yêu cầu** dừng bằng interrupt; `close()` vẫn bảo đảm không rời scope khi thread con còn chạy.

**So sánh chính sách của đúng Java 24:**

| Chính sách | Điều kiện `join()` có thể kết thúc | Owner lấy gì sau `join`? | Điều kiện hủy subtasks còn lại |
| --- | --- | --- | --- |
| `new StructuredTaskScope<T>()` | Tất cả hoàn thành hoặc scope shutdown/owner bị interrupt | Từng `Subtask.State`, sau đó `get`/`exception` hợp lệ | Không tự shutdown chỉ vì một subtask ném exception |
| `new StructuredTaskScope.ShutdownOnFailure()` | Tất cả hoàn thành **hoặc** phát hiện lỗi đầu tiên | `throwIfFailed()`, rồi đọc `Subtask.get()` nếu thành công | Khi có lỗi subtask, scope shutdown và interrupt task chưa xong |
| `new StructuredTaskScope.ShutdownOnSuccess<T>()` | Thành công đầu tiên **hoặc** tất cả không thành công | `result()` hoặc exception khi không có thành công | Khi đã có kết quả thành công, scope shutdown và interrupt task khác |

Tất cả các cách trên vẫn phải đặt trong `try-with-resources` và để `close` thực hiện việc chờ kết thúc cuối cùng.

## 7. `close()` làm gì khi rời `try`?

Đây là phần cốt lõi của **vòng đời có cấu trúc**:

1. **`close` yêu cầu shutdown** nếu scope chưa shutdown: chặn các thread mới khởi chạy trong scope, gửi interrupt đến các thread đang chạy chưa xong.
2. **Chờ mọi thread con của scope kết thúc**, kể cả khi `join` đã thức dậy sớm nhờ chính sách hoặc bị ngắt.
3. **Bảo vệ cấu trúc**: `close` phải được owner gọi; việc quên `join` sau khi đã fork, đóng scope lồng nhau sai thứ tự hoặc sai phạm cấu trúc scoped values có thể khiến `close` ném exception **sau khi đã thực hiện cleanup**.
4. Trả quyền điều khiển cho owner **chỉ sau** khi các thread con đã hoàn tất.

### 7.1. Vì sao `close` không thay thế `join`?

**Sai:** cố dùng `close` làm phép chờ duy nhất:

```java
// MÃ CỐ Ý SAI VỀ GIAO THỨC SCOPE (JDK 24)
try (var scope = new StructuredTaskScope<Object>()) {
    scope.fork(() -> {
        Thread.sleep(100);
        return "work";
    });
    // Quên scope.join().
} // close vẫn dọn dẹp, nhưng sau đó ném IllegalStateException
```

Javadoc Java 24 quy định **owner phải thực hiện `join`/`joinUntil` sau khi fork**. Nếu không, `close()` vẫn shutdown/chờ subtasks, rồi ném `IllegalStateException`. Vì vậy, `close` **không phải** cách hợp lệ để thay cho `join` trong đường chạy bình thường. Một ngoại lệ được ném **trước khi kịp gọi join** vẫn kích hoạt cleanup nhờ `try-with-resources`, nhưng hãy tính đến khả năng có thêm `IllegalStateException` trong xử lý ngoại lệ.

**Đúng:**

```java
try (var scope = new StructuredTaskScope<Object>()) {
    var subtask = scope.fork(() -> "ready");
    scope.join();
    System.out.println(subtask.get());
}
```

### 7.2. `shutdown` không xóa ngay một subtask

`scope.shutdown()` khác `scope.close()`:

- `shutdown()` **bắt đầu** hủy: ngăn công việc mới, interrupt các thread chưa xong và đánh thức owner đang join.
- `close()` **kết thúc** vòng đời: bảo đảm chờ các thread con thực sự dừng.
- Không kết luận rằng một subtask đã hủy chỉ vì `isShutdown()` trả `true`; cần kiểm tra trạng thái và tính đáp ứng interrupt của code tác vụ.

**Trong `try-with-resources`**, `close()` vẫn được gọi khi owner ném exception ở bất kỳ thời điểm nào trong block, nhưng một subtask **bỏ qua interrupt** có thể kéo dài hoặc làm tắc quá trình đóng scope. Không có cách hợp lệ an toàn để ép buộc dừng tùy ý một thread Java.

### 7.3. Ngoại lệ trong khối và ngoại lệ lúc đóng

`try-with-resources` tuân thủ cơ chế exception của Java: nếu thân `try` đã ném một exception và `close()` cũng ném, exception từ `close` thường trở thành **suppressed exception** trên ngoại lệ ban đầu. Do vậy, khi thấy lỗi gián tiếp từ việc **quên join** hoặc **vi phạm cấu trúc**, kiểm tra cả `getSuppressed()` thay vì chỉ xem exception đầu tiên.

## 8. Chủ sở hữu, scope lồng nhau, Scoped Values và observability

### 8.1. Sai thread sở hữu

**Không** làm như sau:

```java
// Mã minh họa một lần gọi sai owner, nhưng bắt lỗi để quan sát.
// Đặt trong phương thức khai báo throws InterruptedException,
// sau khi import java.util.concurrent.StructuredTaskScope.
try (var scope = new StructuredTaskScope<Object>()) {
    var subtask = scope.fork(() -> "done");
    Thread helper = Thread.ofVirtual().start(() -> {
        try {
            scope.join(); // LỖI RUNTIME: helper không phải scope owner
        } catch (java.lang.WrongThreadException expected) {
            System.out.println("join from wrong owner");
        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
        }
    });
    helper.join();
    scope.join(); // ĐÚNG: owner thực hiện join
    System.out.println(subtask.get());
}
```

Đoạn này minh họa: `scope.join()` thuộc **owner**, nên gọi từ helper độc lập sẽ ném `WrongThreadException` dù helper là một virtual thread. Một thread **được scope tạo ra hoặc thuộc scope con** có thể gọi `fork`/`shutdown` theo Javadoc JDK 24, nhưng **không được thay owner gọi `join` hoặc `close`**. Khi chỉ cần hai tác vụ đồng thời, cách dễ đọc nhất vẫn là để owner điều phối `fork → join → close`.

### 8.2. Scope lồng nhau phải đóng đúng thứ tự

Một subtask có thể là owner của **scope con** do chính nó tạo. Nếu muốn chạy các tác vụ con ở nhiều tầng, hãy mở và đóng các scope theo dạng cây và hoàn thành theo cấu trúc `try-with-resources`. Đóng một scope trong khi những scope lồng thuộc cùng owner vẫn đang mở hoặc thay đổi scoped-value bindings không đúng thứ tự có thể dẫn tới `StructureViolationException`. Đừng giữ một scope trong field rồi truyền cho callback để đóng ở thời điểm không xác định.

Trong Java 24, **Scoped Values (JEP 487)** cũng đang ở preview và có thể được **kế thừa có cấu trúc** bởi các subtasks của `StructuredTaskScope`. Khi mở scope, binding của owner được ghi nhận để dùng cho các subtasks; `close` bảo đảm chúng không tồn tại vượt qua phạm vi binding cha. Trên JDK 25 trở đi, Scoped Values đã được chuẩn hóa qua JEP 506, nhưng **Structured Concurrency tiếp tục tiến hóa độc lập**; phải kiểm tra trạng thái và chữ ký đúng bản JDK.

### 8.3. Quan sát và kiểm thử

Thread dump của JDK mới hỗ trợ nhìn các **mối quan hệ giữa owner và subtasks** (khả năng hiển thị phụ thuộc công cụ, bản JDK và chế độ dump). Ví dụ có thể tạo thread dump bằng:

```bash
jcmd <PID> Thread.dump_to_file -format=json threads.json
```

Các chỉ số cần kiểm tra: **tốc độ tạo scope**, số subtasks đồng thời, latencies từ `fork` đến `join`, timeout rate, failure rate, thời gian `close` chờ hủy, số thread còn sống và mức đáp ứng interrupt. JFR và thread dumps giúp tìm chỗ bị treo, nhưng không chứng minh các luồng đã hoàn thành tốt về nghiệp vụ nếu không có các bài kiểm thử kết quả.

## 9. Bảng chẩn đoán lỗi thường gặp

| Biểu hiện | Nguyên nhân thường gặp | Hướng xử lý |
| --- | --- | --- |
| `Subtask.get()` trả `IllegalStateException` | Owner đọc trước `join` hoặc subtask chưa `SUCCESS` | Gọi `join`, kiểm tra `state()` rồi mới đọc |
| `close()` ném `IllegalStateException` | Owner đã fork nhưng không thực hiện `join`/`joinUntil` | Bảo đảm `join` ở đường chạy bình thường; kiểm tra suppressed exceptions trên đường lỗi |
| `WrongThreadException` | Thread không phải owner gọi `join`/`close`, hoặc thread nằm ngoài cả cây scope gọi `fork`/`shutdown` | Giữ `join`/`close` ở owner; chỉ cho owner/threads thuộc scope `fork` và `shutdown` theo Javadoc |
| `join()` đã trả nhưng vẫn thấy thread con đang chạy | `ShutdownOnFailure`/`ShutdownOnSuccess` đã shutdown sớm | `close` vẫn chờ; kiểm tra tính đáp ứng interrupt |
| `joinUntil(...)` ném `TimeoutException` | Deadline `Instant` đã đến trước khi đạt điều kiện join | Bắt lỗi, dọn dẹp bằng `try-with-resources` và áp timeout riêng cho downstream |
| Đóng scope kéo dài bất thường | Subtask chặn ở native I/O hoặc không chịu hủy | Sửa điểm blocking, thêm timeout/interruptible I/O; không dùng `close` như “kill” |
| `StructureViolationException` | Lồng scope/scoped value sai cấu trúc | Giữ thứ tự đóng LIFO, không làm scope thoát khỏi lexical block |
| `class StructuredTaskScope.ShutdownOnFailure not found` trên JDK 25+ | API 24 **đã thay đổi** | Chuyển sang `StructuredTaskScope.open(...)` và chính sách `Joiner` của JDK đích |
| `--enable-preview` không kích hoạt được ví dụ Java 24 trên JDK 27 | Preview là theo **mỗi release**, không bảo đảm tương thích API cũ | Biên dịch lại và sửa mã theo Javadoc JDK 27 |
| Ứng dụng chậm dù có virtual threads | Dịch vụ ngoài, lock, connection pool hoặc blocking I/O | Phân biệt throughput/latency/giới hạn tài nguyên, không quy mọi lỗi cho scope |

## 10. Nâng cấp: giữ ý tưởng, thay đúng API của JDK mới

### 10.1. Bước ngoặt Java 25

Từ **Java 25 (JEP 505)**, `StructuredTaskScope` không còn có các public constructors và nested policy classes của Java 24. Thay vào đó, API dùng **`StructuredTaskScope.open(...)`** và **`StructuredTaskScope.Joiner`**. `join()` mang outcome của scope và chính sách fail-fast được quản lý khác với `join().throwIfFailed()` của JDK 24. Các phiên bản 26/27 tiếp tục sửa chữ ký `Joiner`, kiểu trả về và exception. Vì thế **không** nâng cấp máy chạy Java rồi giữ nguyên mã nguồn Java 24 một cách máy móc.

### 10.2. Ví dụ riêng cho Java 27 — không dùng để chạy trên Java 24

**Ví dụ chỉ minh họa hình dạng API JDK 27 (JEP 533):**

```java
import java.util.concurrent.StructuredTaskScope;

public class Scope27 {
    public static void main(String[] args) throws Exception {
        try (var scope = StructuredTaskScope.open()) {
            var left = scope.fork(() -> "left");
            var right = scope.fork(() -> 27);

            scope.join(); // trên JDK 27 có thể ném ExecutionException
            System.out.println(left.get() + " / " + right.get());
        }
    }
}
```

Trên **JDK 27**, thử:

```bash
javac --enable-preview --release 27 Scope27.java
java --enable-preview Scope27
```

Đầu ra mẫu: `left / 27`. Ví dụ này dùng **`StructuredTaskScope.open()`**, không dùng `ShutdownOnFailure` cũ. Javadoc Java 27 mô tả scope là **sealed interface có ba type parameters** `<T, R, R_X extends Throwable>`, trong đó tham số thứ ba gắn với exception của `join`. Nhớ đọc **đúng tài liệu** khi port code cho Java 25, 26 hoặc 27: không gộp chúng thành “cùng một API `open` hoàn toàn giống nhau”.

### 10.3. JDK 28: đã tích hợp JEP 543, chưa GA

JEP 543 được **tích hợp vào nhánh phát triển JDK 28 trong tháng 10/2026** với mục tiêu đưa Structured Concurrency thành API chuẩn **không còn preview**, dựa trên thiết kế API Java 27. Đến **29/11/2026**, bản GA mới nhất đã phát hành là **JDK 27**, vì vậy:

- Khi viết tài liệu cho **Java 24**, luôn giữ nhãn **Fourth Preview** và mẫu constructor đúng bản 24.
- Khi **triển khai hiện nay** trên JDK 27, vẫn phải bật preview và kiểm thử theo JEP 533.
- Khi thử **JDK 28 Early Access**, kiểm tra Javadoc/build thực tế và coi đó là môi trường thử nghiệm; **không mô tả JDK 28 như một bản GA đã phát hành**.
- Khi JDK 28 GA, ưu tiên đọc đặc tả bản phát hành để quyết định bỏ cờ preview và chính thức hóa các tích hợp.

Trong sản phẩm cần độ ổn định mà chưa thể phụ thuộc một API preview, có thể giữ luồng nghiệp vụ với **virtual threads đã chính thức từ Java 21** và `Executors.newVirtualThreadPerTaskExecutor()`, dùng `Future.get()`/`cancel(true)` trong `try-with-resources`, đồng thời tự kiểm tra kết quả, timeout, hủy và bảo đảm tác vụ kết thúc. Tuy nhiên, `ExecutorService` **không tự cấp đầy đủ chính sách structured concurrency giống `StructuredTaskScope`**; đoạn thay thế phải được thiết kế và kiểm thử để không làm thất lạc subtasks. Không khuyến nghị quay về các cách tạo thread thủ công thiếu quản lý vòng đời.

### 10.4. Checklist khi review một scope

1. **Ghi phiên bản JDK và JEP** thực sự: JDK 24/499, 25/505, 26/525, 27/533, hay JDK 28 EA/543.
2. **Xác nhận owner** mở scope, gọi `join` và `close`; `fork`/`shutdown` có thể do owner hoặc thread chứa trong scope gọi, nhưng không đưa scope ra thread tùy ý hoặc giao đóng cho thread khác.
3. **Fork trước, join sau:** không đọc `Subtask.get()` quá sớm; không coi `close` là phép thay thế `join`.
4. **Chọn chính sách đúng:** tất cả kết quả, fail-fast hoặc first-success; không trộn chữ ký `ShutdownOn...` của 24 với `Joiner` của 25+.
5. **Giải quyết hủy hợp tác:** subtask phải trả về/thoát sớm sau interrupt; có timeout tại các HTTP/DB/native APIs cần thiết.
6. **Giữ thứ tự close của scopes lồng nhau**, xử lý cả suppressed exceptions và đảm bảo scoped-value bindings không thoát phạm vi.
7. **Kiểm tra failure path:** một subtask lỗi, tất cả lỗi, một subtask treo, owner bị interrupt, timeout và exception ném giữa các lần fork.
8. **Biên dịch/chạy trên JDK đích**, dùng đúng `--enable-preview` cho bản vẫn preview; đo latency, tài nguyên và các đường đi retry/hủy.

## 11. Tài liệu chính thức và nguồn theo phiên bản

1. [JEP 499 — Structured Concurrency (Fourth Preview)](https://openjdk.org/jeps/499): phạm vi **Java 24** và mục tiêu quản lý thời gian sống của subtasks.
2. [Oracle JDK 24 — Structured Concurrency](https://docs.oracle.com/en/java/javase/24/core/structured-concurrency.html): hướng dẫn tạo scope trong `try-with-resources`, `fork`, `join` và hai chính sách phổ biến.
3. [Javadoc Java 24 — StructuredTaskScope](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html): `join`, `joinUntil`, `shutdown`, `close`, owner-only và cấu trúc lồng nhau.
4. [Javadoc Java 24 — ShutdownOnFailure](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/concurrent/StructuredTaskScope.ShutdownOnFailure.html), [ShutdownOnSuccess](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/concurrent/StructuredTaskScope.ShutdownOnSuccess.html), [Subtask](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/concurrent/StructuredTaskScope.Subtask.html): trạng thái và chính sách Java 24.
5. [Oracle JDK 25 — Structured Concurrency](https://docs.oracle.com/en/java/javase/25/core/structured-concurrency.html) và [Javadoc Java 25 — StructuredTaskScope](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html): **mốc đổi API sang `open` và `Joiner`**.
6. [Oracle JDK 27 — Structured Concurrency](https://docs.oracle.com/en/java/javase/27/core/structured-concurrency.html), [Javadoc Java 27 — StructuredTaskScope](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html), [JDK 27 release notes](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html): **JEP 533 — Seventh Preview**, trạng thái GA hiện hành.
7. [JEP 543 — Structured Concurrency](https://openjdk.org/jeps/543) và [OpenJDK review triển khai JEP 543](https://www.mail-archive.com/core-libs-dev%40openjdk.org/msg75715.html): đã tích hợp chuẩn hóa vào **JDK 28 đang phát triển**, không đồng nghĩa Java 28 đã GA.
