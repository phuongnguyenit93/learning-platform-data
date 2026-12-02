# Thử nhóm tác vụ có hủy trên API preview JDK 27

## Mục tiêu thực hành

Trong bài này, bạn sẽ xây dựng một thao tác tổng hợp trang thông tin người dùng. Thao tác chính cần gọi đồng thời hai dịch vụ độc lập:

- Dịch vụ hồ sơ trả về `Profile`.
- Dịch vụ quyền truy cập trả về `Permissions`.

Kết quả cuối cùng là `Dashboard`, chỉ được tạo khi cả hai tác vụ thành công. Bài thực hành giúp bạn:

- Mở `StructuredTaskScope`, fork hai subtask và join chúng như một đơn vị công việc.
- Lấy kết quả sau khi join thành công.
- Xử lý lỗi của một subtask và quan sát việc hủy subtask còn lại.
- Xử lý interruption của thread sở hữu scope.
- Đảm bảo scope được đóng và không để subtask chạy vượt khỏi phạm vi thao tác chính.
- So sánh với cách dùng `ExecutorService` ổn định trong Java hiện đại.

## Trạng thái API: preview lần thứ bảy trong JDK 27

`StructuredTaskScope` thuộc Structured Concurrency, được giới thiệu qua JEP 428 và tiếp tục tiến hóa qua nhiều vòng preview. Trong JDK 27, tính năng này là **preview lần thứ bảy**, theo JEP 533. API nằm trong package `java.util.concurrent` và vẫn yêu cầu bật preview khi biên dịch lẫn chạy chương trình.

Đây chưa phải API ổn định. Chữ ký, chính sách join, cách hủy hoặc cấu trúc API có thể tiếp tục thay đổi hoặc bị loại bỏ trong JDK sau. Không dùng ví dụ từ các preview cũ như thể chúng là hợp đồng API của JDK 27; bài này sử dụng đúng dạng API JDK 27:

```java
StructuredTaskScope<T, R, R_X>
StructuredTaskScope.open()
scope.fork(callable)
scope.join()
scope.close()
```

Các điểm quan trọng của API hiện tại:

- `open()` tạo scope thuộc quyền sở hữu của thread gọi nó.
- `fork(Callable)` khởi chạy một subtask trong thread riêng; mặc định JDK 27 dùng virtual thread.
- `join()` chờ theo chính sách của scope và trả kết quả hoặc ném exception.
- `close()` hủy các subtask chưa hoàn tất rồi chờ các thread của chúng kết thúc.
- Chỉ owner thread được gọi `fork`, `join` và `close`.

## Chuẩn bị môi trường JDK 27

Kiểm tra cả compiler và runtime đều là JDK 27:

```bash
javac --version
java --version
```

Tạo file `StructuredTaskScopeDemo.java` với mã nguồn ở phần tiếp theo. Biên dịch và chạy bằng đúng JDK 27:

```bash
mkdir out
javac --enable-preview --release 27 -d out StructuredTaskScopeDemo.java

java --enable-preview -cp out StructuredTaskScopeDemo success
java --enable-preview -cp out StructuredTaskScopeDemo failure
java --enable-preview -cp out StructuredTaskScopeDemo interrupt
```

Hai tùy chọn có vai trò khác nhau:

- `javac --enable-preview --release 27`: cho phép compiler JDK 27 chấp nhận API preview của release 27 và tạo class file phụ thuộc preview đó.
- `java --enable-preview`: cho phép JVM JDK 27 nạp và chạy class file sử dụng preview feature.

Chỉ bật preview ở một phía là chưa đủ. Class file dùng preview của một release gắn với release đó; không thể lấy class file preview JDK 27 rồi kỳ vọng chạy trên JDK 28 chỉ bằng cách thêm `--enable-preview`. Khi chuyển JDK, hãy biên dịch lại bằng đúng JDK đích và kiểm tra API preview của release đó.

## Bài toán và thiết kế

Giả sử endpoint `GET /users/{id}/dashboard` cần hồ sơ và quyền truy cập. Hai lời gọi không phụ thuộc kết quả của nhau nên có thể chạy song song. Tuy nhiên, trang chỉ có ý nghĩa khi cả hai kết quả đều có mặt.

```mermaid
flowchart TD
    A[Request dashboard] --> B[Open StructuredTaskScope]
    B --> C[Fork loadProfile]
    B --> D[Fork loadPermissions]
    C --> E{Profile result}
    D --> F{Permissions result}
    E --> G[Join]
    F --> G
    G --> H{Cả hai thành công?}
    H -->|Có| I[Build Dashboard]
    H -->|Không| J[Cancel unfinished sibling]
    I --> K[Close scope]
    J --> K
    K --> L[Return / report error]
```

Với `StructuredTaskScope.open()` mặc định, chính sách join là chờ tất cả subtask thành công hoặc hủy scope khi có subtask thất bại. Nếu tất cả thành công, `join()` trả về `null`; nếu một subtask thất bại, `join()` ném `ExecutionException` với exception đầu tiên gây lỗi làm cause. Các subtask chưa hoàn tất bị interrupt.

## Mã nguồn hoàn chỉnh

```java
import java.io.IOException;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.StructuredTaskScope;
import java.util.concurrent.StructuredTaskScope.Subtask;

public class StructuredTaskScopeDemo {

    record Profile(String userId, String displayName) { }

    record Permissions(boolean canRead, boolean canWrite) { }

    record Dashboard(Profile profile, Permissions permissions) { }

    public static void main(String[] args) {
        String mode = args.length == 0 ? "success" : args[0];
        if (!mode.equals("success")
                && !mode.equals("failure")
                && !mode.equals("interrupt")) {
            throw new IllegalArgumentException(
                    "Mode phải là success, failure hoặc interrupt");
        }

        boolean failPermissions = mode.equals("failure");
        boolean slowProfile = mode.equals("failure") || mode.equals("interrupt");
        boolean slowPermissions = mode.equals("interrupt");

        // Chỉ dùng trong bài thực hành để mô phỏng owner bị interrupt.
        if (mode.equals("interrupt")) {
            Thread owner = Thread.currentThread();
            Thread.ofPlatform().daemon(true).name("owner-interrupter").start(() -> {
                try {
                    Thread.sleep(300);
                } catch (InterruptedException e) {
                    return;
                }
                owner.interrupt();
            });
        }

        try (var scope = StructuredTaskScope.<Object>open()) {
            Subtask<Profile> profileTask = scope.fork(
                    () -> loadProfile("user-42", slowProfile));

            Subtask<Permissions> permissionsTask = scope.fork(
                    () -> loadPermissions("user-42", failPermissions, slowPermissions));

            try {
                // Chờ cả hai subtask theo chính sách mặc định.
                scope.join();

                // Chỉ đọc kết quả sau khi join thành công.
                Dashboard dashboard = new Dashboard(
                        profileTask.get(),
                        permissionsTask.get());

                System.out.println("SUCCESS: " + dashboard);

            } catch (ExecutionException e) {
                System.out.println("SUBTASK FAILED: " + e.getCause());
                System.out.println("profile state = " + profileTask.state());
                System.out.println("permissions state = " + permissionsTask.state());
                // Scope đã bị hủy theo chính sách mặc định.
                // Khi rời try block, close() chờ các subtask kết thúc.
            }

        } catch (InterruptedException e) {
            // close() đã chạy trước catch: scope hủy và chờ subtask còn lại.
            // Khôi phục interrupt status để caller phía trên nhận biết.
            Thread.currentThread().interrupt();
            System.out.println(
                    "OWNER INTERRUPTED: unfinished subtasks were cancelled and awaited.");
        }
    }

    private static Profile loadProfile(String userId, boolean slow)
            throws InterruptedException {
        try {
            Thread.sleep(slow ? 10_000 : 150);
        } catch (InterruptedException e) {
            System.out.println("profile: interrupted; stop work and release resources");
            throw e;
        }

        return new Profile(userId, "Lan");
    }

    private static Permissions loadPermissions(
            String userId, boolean fail, boolean slow)
            throws IOException, InterruptedException {
        try {
            Thread.sleep(slow ? 10_000 : 250);
        } catch (InterruptedException e) {
            System.out.println("permissions: interrupted; stop work and release resources");
            throw e;
        }

        if (fail) {
            throw new IOException("permission service unavailable for " + userId);
        }

        return new Permissions(true, false);
    }
}
```

Hai record `Profile` và `Permissions` có kiểu khác nhau, vì vậy scope được mở với kiểu subtask chung `Object`. Mỗi lần `fork` vẫn giữ kiểu kết quả cụ thể trong `Subtask<Profile>` và `Subtask<Permissions>`.

## Chạy kịch bản thành công

Chạy:

```bash
java --enable-preview -cp out StructuredTaskScopeDemo success
```

Kết quả dự kiến:

```text
SUCCESS: Dashboard[profile=Profile[userId=user-42, displayName=Lan], permissions=Permissions[canRead=true, canWrite=false]]
```

Hai subtask chạy đồng thời. `scope.join()` chỉ trở về bình thường khi cả hai đã thành công. Sau đó owner mới gọi `profileTask.get()` và `permissionsTask.get()` để ghép `Dashboard`.

Không gọi `Subtask.get()` trước khi join. Nếu subtask chưa hoàn tất hoặc không thành công, `get()` có thể ném `IllegalStateException`. Nếu subtask thất bại, dùng `exception()` sau khi join để xem exception của subtask có trạng thái `FAILED`.

## Chạy kịch bản một subtask thất bại

Chạy:

```bash
java --enable-preview -cp out StructuredTaskScopeDemo failure
```

`loadPermissions` thất bại sau khoảng 250 ms, trong khi `loadProfile` được mô phỏng là công việc kéo dài. Với chính sách mặc định, khi một subtask thất bại, scope bị hủy và thread đang chạy subtask còn lại nhận interrupt.

Kết quả có dạng:

```text
SUBTASK FAILED: java.io.IOException: permission service unavailable for user-42
profile state = UNAVAILABLE
permissions state = FAILED
profile: interrupted; stop work and release resources
```

Thứ tự các dòng do các thread chạy đồng thời nên có thể khác. `FAILED` nghĩa là subtask đã thất bại; `UNAVAILABLE` nghĩa là kết quả không có sẵn, chẳng hạn subtask còn đang chạy hoặc hoàn tất sau khi scope bị hủy. Không gọi `get()` trên subtask `UNAVAILABLE`.

`ExecutionException.getCause()` chứa lỗi gốc từ subtask. Trong ứng dụng thực tế, có thể phân loại cause thành lỗi nghiệp vụ, lỗi I/O, lỗi timeout hoặc lỗi không mong đợi để ánh xạ sang response phù hợp.

## Chạy kịch bản owner bị interrupt

Chạy:

```bash
java --enable-preview -cp out StructuredTaskScopeDemo interrupt
```

Trong mode này, hai subtask được mô phỏng là công việc kéo dài. Một thread phụ interrupt thread owner sau 300 ms. Khi owner đang chờ trong `scope.join()`, phương thức ném `InterruptedException`.

Trước khi đi vào `catch`, Java tự động gọi `scope.close()` do try-with-resources. `close()` hủy scope nếu chưa bị hủy, interrupt các subtask chưa hoàn tất và chờ tất cả thread của scope kết thúc. Sau đó `catch` khôi phục interrupt status của owner bằng `Thread.currentThread().interrupt()`.

Kết quả dự kiến có dạng:

```text
profile: interrupted; stop work and release resources
permissions: interrupted; stop work and release resources
OWNER INTERRUPTED: unfinished subtasks were cancelled and awaited.
```

Thứ tự hai thông báo từ subtask có thể thay đổi. Điểm cần xác minh là thông báo của owner chỉ xuất hiện sau khi `close()` đã chờ các subtask kết thúc.

## Vai trò của `close()` và quy tắc hủy

`StructuredTaskScope` được thiết kế để dùng trong try-with-resources. Khi rời block, `close()`:

1. Hủy scope nếu nó chưa bị hủy.
2. Gửi interrupt đến thread đang thực thi các subtask chưa hoàn tất.
3. Chờ tất cả thread thuộc scope kết thúc trước khi trả quyền điều khiển cho code bên ngoài block.

Để cơ chế này có hiệu quả, subtask phải hợp tác với interruption:

- Dùng API có thể interrupt hoặc có timeout cho I/O và thao tác chờ.
- Khi nhận `InterruptedException`, dọn dẹp resource rồi ném exception tiếp để kết thúc task.
- Nếu bắt interruption nhưng không ném tiếp, phải kiểm tra trạng thái interrupt và chủ động dừng công việc.
- Không nuốt interrupt rồi tiếp tục vòng lặp vô hạn.
- Đóng socket, stream, response body hoặc resource khác bằng try-with-resources.

`close()` không cưỡng bức dừng một thread Java. Nếu subtask gọi API không thể interrupt hoặc bỏ qua interruption, `close()` có thể chờ rất lâu, thậm chí vô hạn. Vì vậy, hủy task phải được thiết kế ngay trong phần code thực thi subtask, không chỉ ở code owner.

Sau khi đã fork subtask, owner phải gọi `join()` để lấy outcome trước khi scope đóng. Không thoát khỏi block ngay sau `fork()` mà bỏ qua `join()`; JDK 27 có thể ném `IllegalStateException` sau khi đóng nếu owner chưa thử join.

## Mở rộng: hủy các subtask còn lại khi đã có một kết quả tốt

Bài toán dashboard cần cả hai kết quả nên dùng chính sách mặc định. Một trường hợp khác là gửi cùng một truy vấn tới hai replica và chỉ cần câu trả lời thành công đầu tiên. Khi đó, dùng `Joiner.anySuccessfulOrThrow()`:

```java
import java.util.concurrent.ExecutionException;
import java.util.concurrent.StructuredTaskScope;

static String fetchFirstReplica() throws InterruptedException, ExecutionException {
    try (var scope = StructuredTaskScope.open(
            StructuredTaskScope.Joiner.<String>anySuccessfulOrThrow())) {

        scope.fork(() -> fetchReplica("replica-a"));
        scope.fork(() -> fetchReplica("replica-b"));

        // Trả kết quả của subtask thành công đầu tiên.
        // Subtask còn lại bị cancel và nhận interrupt.
        return scope.join();
    }
}

static String fetchReplica(String name) throws InterruptedException {
    // Thay bằng lời gọi mạng có timeout và hỗ trợ interruption.
    Thread.sleep(name.equals("replica-a") ? 150 : 800);
    return "response from " + name;
}
```

Nếu một replica thành công, `join()` trả kết quả của replica đó và scope hủy subtask còn lại. Nếu tất cả replica đều thất bại, `join()` ném `ExecutionException`. `Joiner` là API preview; chỉ dùng ví dụ này với compiler/runtime JDK 27 có `--enable-preview`.

## So sánh với `ExecutorService` ổn định

Nếu cần API ổn định, có thể dùng `ExecutorService` cùng `Future`. `ExecutorService` và `Executors.newVirtualThreadPerTaskExecutor()` là API ổn định; virtual-thread executor có từ JDK 21. Cách này không cần `--enable-preview`.

```java
import java.io.IOException;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

static Dashboard loadWithExecutor(String userId)
        throws IOException, InterruptedException {

    try (ExecutorService executor = Executors.newVirtualThreadPerTaskExecutor()) {
        Future<Profile> profileFuture = executor.submit(
                () -> loadProfile(userId, false));

        Future<Permissions> permissionsFuture = executor.submit(
                () -> loadPermissions(userId, false, false));

        try {
            Profile profile = profileFuture.get();
            Permissions permissions = permissionsFuture.get();
            return new Dashboard(profile, permissions);

        } catch (ExecutionException e) {
            // Future không tự hủy task anh em khi một task thất bại.
            profileFuture.cancel(true);
            permissionsFuture.cancel(true);

            Throwable cause = e.getCause();
            if (cause instanceof IOException ioException) {
                throw ioException;
            }
            throw new IllegalStateException("Subtask failed", cause);

        } catch (InterruptedException e) {
            profileFuture.cancel(true);
            permissionsFuture.cancel(true);
            throw e;
        }
    }
}
```

Với `ExecutorService`, lập trình viên tự quản lý các `Future`, thứ tự lấy kết quả, chính sách lỗi và việc gọi `cancel(true)` cho task còn lại. `cancel(true)` yêu cầu interrupt thread đang chạy task; task vẫn phải hợp tác với interruption. `ExecutorService.close()` thực hiện shutdown có trật tự và chờ các task kết thúc.

Trong ví dụ trên, `get()` được gọi theo thứ tự profile rồi permissions. Nếu permissions thất bại sớm nhưng profile còn chạy lâu, owner vẫn có thể chờ `profileFuture.get()` trước khi nhìn thấy lỗi ở permissions. Đây là điểm cần cải thiện nếu dùng `ExecutorService`, chẳng hạn theo dõi completion order bằng `ExecutorCompletionService` hoặc dùng cơ chế điều phối riêng. `StructuredTaskScope` với chính sách mặc định biểu diễn quan hệ cha-con và fail-fast cancellation trực tiếp hơn.

| Tiêu chí | `StructuredTaskScope` JDK 27 | `ExecutorService` ổn định |
|---|---|---|
| Trạng thái API | Preview lần thứ bảy; cần `--enable-preview`. | Stable; không cần preview. |
| Nhóm task | Scope tạo quan hệ cha-con và giới hạn lifetime theo block. | Phải tự quản lý nhóm Future và executor. |
| Chờ kết quả | `join()` chờ theo một chính sách chung. | Gọi `Future.get()`, `invokeAll()` hoặc `ExecutorCompletionService`. |
| Hủy khi lỗi | Joiner mặc định hủy scope khi một subtask thất bại. | Phải chủ động gọi `cancel(true)` cho Future liên quan. |
| Hủy khi owner bị interrupt | `join()` ném `InterruptedException`; `close()` hủy và chờ subtask. | Bắt `InterruptedException`, cancel Future và quản lý shutdown. |
| Quan sát | `Subtask.State`, scope và quan hệ task hỗ trợ quan sát có cấu trúc. | Phải tự giữ Future, ID và thông tin trạng thái cần thiết. |
| Tương thích release sau | API preview có thể thay đổi hoặc bị loại bỏ. | API ổn định, phù hợp khi cần hợp đồng dài hạn. |

## Bài tập tự kiểm tra

1. Chạy mode `success`. Giải thích vì sao `Dashboard` chỉ được tạo sau khi `join()` trở về bình thường.
2. Chạy mode `failure`. Xác định subtask gây lỗi qua `ExecutionException.getCause()` và giải thích vì sao subtask còn lại nhận interrupt.
3. Quan sát `Subtask.State`: phân biệt `SUCCESS`, `FAILED` và `UNAVAILABLE`. Vì sao không được gọi `get()` khi trạng thái là `UNAVAILABLE`?
4. Chạy mode `interrupt`. Xác định thứ tự `join()`, `close()` và `catch (InterruptedException)` trong try-with-resources.
5. Tạm sửa `loadProfile` để bỏ qua interruption. Quan sát vì sao `close()` bị chậm; sau đó sửa lại để task dừng có kiểm soát.
6. Chạy biến thể `anySuccessfulOrThrow()`. Giải thích tại sao subtask còn lại bị hủy ngay khi đã có một kết quả thành công.
7. Chuyển bài toán sang `ExecutorService`. Liệt kê những thao tác hủy, join và quản lý lifecycle mà bạn phải tự viết.
8. Biên dịch cùng source bằng JDK 27 nhưng bỏ `--enable-preview`. Ghi nhận lỗi compiler và giải thích vì sao runtime cũng cần bật preview.

## Kết quả mong đợi

| Kịch bản | Hành vi cần quan sát |
|---|---|
| `success` | Hai subtask hoàn tất; `join()` thành công; owner lấy hai kết quả và tạo `Dashboard`. |
| `failure` | Một subtask ném `IOException`; `join()` ném `ExecutionException`; scope hủy subtask chưa xong; `close()` chờ chúng kết thúc. |
| `interrupt` | Owner bị interrupt trong lúc join; `join()` ném `InterruptedException`; `close()` hủy và chờ subtask; code khôi phục interrupt status. |
| `anySuccessfulOrThrow()` | Subtask thành công đầu tiên quyết định kết quả; subtask còn lại bị interrupt; nếu tất cả thất bại thì `join()` ném `ExecutionException`. |

Thời gian và thứ tự log có thể thay đổi giữa các lần chạy vì các thread thực thi đồng thời. Điều cần kiểm tra là quan hệ kết thúc và hủy, không phải một thứ tự log cố định.

## Lưu ý khi dùng preview API

- JDK 27 đánh dấu `StructuredTaskScope`, `Joiner`, `Subtask`, `Subtask.State` và các API liên quan là preview.
- Dùng đúng JDK 27 để biên dịch và chạy các class file được biên dịch với preview JDK 27.
- Không coi API này là hợp đồng stable cho thư viện dùng chung hoặc artifact cần chạy trên nhiều release.
- Khi nâng JDK, đọc lại JEP và Javadoc của release mới; có thể cần sửa source rồi biên dịch lại.
- Nếu sản phẩm cần API ổn định ngay, dùng `ExecutorService`/`Future` hoặc các API concurrent stable phù hợp với yêu cầu.
- Không dựa vào `Thread.sleep()` như cơ chế timeout production. Dùng timeout của I/O client hoặc timeout scope phù hợp, đồng thời vẫn bảo đảm task phản ứng với interruption.

## Kết luận

`StructuredTaskScope` JDK 27 giúp coi các subtask liên quan như một đơn vị công việc có lifetime rõ ràng. Với `open()` mặc định, owner fork hai subtask, gọi `join()`, lấy kết quả khi cả hai thành công; nếu một task thất bại, scope hủy các task chưa xong và `join()` báo `ExecutionException`. Nếu owner bị interrupt, `join()` báo `InterruptedException`; try-with-resources gọi `close()` để hủy và chờ các task kết thúc. Cơ chế này chỉ hoạt động nhanh khi subtask hợp tác với interruption. Đây vẫn là preview lần thứ bảy theo JEP 533, cần `--enable-preview` ở cả compile và runtime. `ExecutorService` là phương án stable, nhưng cancellation, kết hợp kết quả và quản lý lifecycle cần được lập trình viên điều phối tường minh hơn.

## Tài liệu tham khảo

- [JEP 533: Structured Concurrency (Seventh Preview)](https://openjdk.org/jeps/533) — trạng thái preview lần thứ bảy trong JDK 27.
- [Oracle Java SE 27 — Structured Concurrency](https://docs.oracle.com/en/java/javase/27/core/structured-concurrency.html) — cách mở scope, fork, join, xử lý lỗi, cancellation và close.
- [Java SE 27 API — `StructuredTaskScope`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html) — chữ ký API hiện hành, ownership, join, close và default policy.
- [Java SE 27 API — `StructuredTaskScope.Joiner`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.Joiner.html) — các chính sách `allSuccessfulOrThrow`, `awaitAllSuccessfulOrThrow`, `anySuccessfulOrThrow` và `allUntil`.
- [Java SE 27 API — `StructuredTaskScope.Subtask`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.Subtask.html) — lấy kết quả, exception và trạng thái subtask sau join.
- [Java SE 27 API — `StructuredTaskScope.Subtask.State`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.Subtask.State.html) — ý nghĩa của `SUCCESS`, `FAILED` và `UNAVAILABLE`.
- [Oracle Java SE 27 — Preview Features](https://docs.oracle.com/en/java/javase/27/language/preview-language-vm-features.html) — bật preview ở compiler/runtime và giới hạn tương thích class file.
- [Oracle Java SE 27 — `ExecutorService`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/ExecutorService.html) — submit, Future, cancellation và lifecycle stable.
- [Oracle Java SE 27 — `Executors`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/Executors.html) — `newVirtualThreadPerTaskExecutor()` stable từ JDK 21.
