# Quy tắc owner thread, đóng scope và StructureViolationException

> **Chương:** Structured Concurrency · **Module:** `JAVA_VERSION_JAVA24` · **Cập nhật:** 29/11/2026.  
> Bài học giải thích vòng đời, quyền sở hữu và tính toàn vẹn cấu trúc của `StructuredTaskScope`, tập trung vào ba câu hỏi thực tế: **Ai được fork/join/close? Vì sao close phải đợi các subtask kết thúc? Khi nào StructureViolationException xuất hiện?** Các ví dụ chính sử dụng API **JDK 27 (JEP 533, Seventh Preview)**; những khác biệt của JDK 24 được ghi rõ để phục vụ nâng cấp mã nguồn, tránh áp dụng cú pháp preview cũ cho dự án mới.

## 1. Trạng thái hiện hành: Structured Concurrency vẫn là preview

**Structured Concurrency chưa trở thành API chuẩn trong Java 24 hay Java 27.** Đây là nhóm API được thiết kế để gắn vòng đời các công việc con với một phạm vi công việc cha, cải thiện kiểm soát lỗi, hủy tác vụ, khả năng quan sát và chia sẻ `ScopedValue`.

| Bản Java | JEP | Trạng thái / hình dạng API | Ý nghĩa đối với bài này |
| --- | --- | --- | --- |
| **JDK 24** | [JEP 499](https://openjdk.org/jeps/499) | **Fourth Preview**; `StructuredTaskScope<T>` là **class**, tạo bằng constructor, có `ShutdownOnFailure`/`ShutdownOnSuccess` | Hiểu code legacy Java 24 và quy tắc owner/đóng scope |
| **JDK 25** | [JEP 505](https://openjdk.org/jeps/505) | **Fifth Preview**; thiết kế lại thành **sealed interface** với `open(...)` và `Joiner` | Nguồn mã JDK 24 thường cần sửa mới biên dịch |
| **JDK 26** | [JEP 525](https://openjdk.org/jeps/525) | **Sixth Preview**; tiếp tục hoàn thiện cơ chế join và lỗi | Không mặc nhiên dùng cùng chữ ký với JDK 25 |
| **JDK 27** | [JEP 533](https://openjdk.org/jeps/533) | **Seventh Preview**; `StructuredTaskScope<T,R,R_X extends Throwable>` | API mới nhất để minh họa ở thời điểm 11/2026 |

Nguồn kiểm tra: [Oracle JDK 24 Release Notes](https://www.oracle.com/java/technologies/javase/24-relnote-issues.html), [Oracle JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html), [Javadoc `StructuredTaskScope` JDK 24](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html) và [Javadoc `StructuredTaskScope` JDK 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html).

**Điểm bền vững về thiết kế:** Chạy nhiều subtask liên quan trong **một phạm vi có điểm vào/ra rõ ràng**, để tiến trình cha không đi qua điểm kết thúc scope trong khi các subtask do scope quản lý còn chạy. **Điểm phải kiểm tra theo từng release:** constructor, kiểu generic, policy join, timeout, callback và các checked exception. Vì vẫn là preview, có thể thay đổi hoặc bị rút trong release tương lai.

Trên JDK **27**, biên dịch và chạy ví dụ cần:

```text
javac --enable-preview --release 27 OwnerScopeDemo.java
java --enable-preview OwnerScopeDemo
```

Các lệnh trên cần **JDK 27 thực sự**, không chỉ cài một JDK khác rồi dùng `--release 27` tùy ý. Với Java 24 preview, thay cả compiler/runtime bằng JDK 24 và `--release 24`, đồng thời **đổi source sang API JDK 24**. Java 24 hiện không còn là lựa chọn runtime được hỗ trợ lâu dài; dùng riêng để tái hiện/kiểm thử phiên bản cũ.

## 2. Mô hình: scope tạo cây nhiệm vụ có vòng đời hữu hạn

Một request có thể phải thực hiện song song hai việc: lấy hồ sơ khách hàng và đọc tồn kho. Mục tiêu của structured concurrency là cả hai subtask đều **thuộc về** một lời gọi request; khi thoát request, không còn thread của scope chạy “mồ côi”.

```mermaid
flowchart TD
    A["Owner thread: xử lý request"] --> B["open scope S"]
    B --> C["fork T1: lấy hồ sơ"]
    B --> D["fork T2: lấy tồn kho"]
    C --> E["Scope S quản lý T1 và T2"]
    D --> E
    E --> F["Owner gọi join()"]
    F --> G["Xử lý kết quả / lỗi / hủy"]
    G --> H["close() trong try-with-resources"]
    H --> I["Thoát block khi các subtask đã kết thúc"]
```

### Các vai trò không được đánh đồng

- **Owner thread**: **chính thread đã tạo/mở scope**. `main` có thể là owner, nhưng một virtual thread được fork trong scope khác cũng có thể tự mở một **scope con mới** và trở thành owner của scope mới.
- **Subtask thread**: thread được `fork(Callable)` hoặc `fork(Runnable)` tạo để chạy công việc con. Thông thường API dùng **virtual thread** theo cấu hình mặc định.
- **Parent/child scope**: phạm vi mở bên trong một scope còn sống, hoặc phạm vi do một subtask mở, hình thành quan hệ lồng nhau. Đây là **quan hệ vòng đời**, không phải chỉ quan hệ trong cây object.
- **Joiner (JDK 25+)**: quyết định khi nào một outcome đủ điều kiện, cách hủy phần còn lại, và `join()` trả kết quả hay ném lỗi. `Joiner` không thay đổi danh tính owner thread.
- **Close**: đóng phạm vi, hủy công việc chưa kết thúc (nếu cần), **đợi thread của scope kết thúc** trước khi kết thúc thao tác đóng.

**Một scope có owner duy nhất; nhiều thread có thể nằm trong cây nhiệm vụ của nó.** Việc một subtask “thuộc” scope không tự cho thread đó quyền `close()`, `join()`, hoặc `fork()` trên **cùng scope** khi dùng API JDK 27.

## 3. Quy tắc owner trong API JDK 27

Trong **JDK 27**, Javadoc `StructuredTaskScope` ghi rõ:

> `fork`, `join` và `close` chỉ được gọi từ **owner thread**, tức thread mở scope.

| Phương thức / thao tác | Ai được gọi ở JDK 27? | Ghi chú |
| --- | --- | --- |
| `StructuredTaskScope.open(...)` | Bất kỳ thread thích hợp nào | Thread gọi `open` **trở thành owner của scope mới** |
| `scope.fork(Callable/Runnable)` | **Owner của scope ấy** | Chỉ trong giai đoạn trước `join`; scoped value bindings phải nhất quán |
| `scope.join()` | **Owner của scope ấy** | Nhận outcome theo chính sách; mặc định tất cả thành công hoặc lỗi đầu tiên |
| `scope.close()` | **Owner của scope ấy** | Thường do `try-with-resources`; luôn đợi subtasks kết thúc |
| `Subtask.get()` | Theo hợp đồng handle sau khi có outcome | Nên truy xuất sau `join` thành công và kiểm tra policy, không dùng để tự thay `join` |
| Tạo scope con trong code của subtask | **Thread đang chạy subtask** | Subtask sẽ là owner của **scope con mà nó mở** |
| Đóng scope của thread cha từ subtask | **Không** | Gây `WrongThreadException` theo Javadoc JDK 27 |

**Thay đổi quan trọng từ JDK 24:** Javadoc Java 24 cho phép `fork` được gọi bởi **owner hoặc thread nằm trong cây scope**; `join` và `close` vẫn chỉ của owner. Trên **JDK 25–27**, cả `fork` cũng được ràng buộc chỉ owner. Do đó mã JDK 24 mà một subtask gọi `parentScope.fork(...)` có thể bị `WrongThreadException` trên JDK 27. Cách nâng cấp: **mở scope con ngay trong subtask**, thay vì điều khiển scope của thread cha.

Nguồn: [JDK 24 `StructuredTaskScope.fork`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html), [JDK 27 `StructuredTaskScope.fork`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html).

### Vì sao owner là ràng buộc đúng đắn?

Nếu nhiều thread cùng quyết định thời điểm fork, join và close của một scope, trạng thái rất dễ rơi vào tình huống:

1. Thread A nghĩ đã fork đủ và bắt đầu tính kết quả.
2. Thread B mới fork thêm công việc, hoặc đóng scope quá sớm.
3. Các thread con chạy quá vòng đời dự kiến; kết quả hoặc ngoại lệ không còn được giám sát thống nhất.

Mô hình **một owner** loại bỏ nhiều trường hợp tranh chấp vòng đời. Nó **không tự đồng bộ** dữ liệu mutable được chia sẻ giữa subtasks: vẫn cần tuân thủ Java Memory Model, immutable objects hoặc các API đồng bộ phù hợp.

## 4. Ví dụ đúng trên JDK 27: mở → fork → join → close

Tạo `OwnerScopeDemo.java`, chạy **JDK 27 với preview được bật**:

```java
import java.util.concurrent.StructuredTaskScope;

public class OwnerScopeDemo {
    record Dashboard(String profile, int remaining) {}

    static String fetchProfile() throws InterruptedException {
        Thread.sleep(80);             // Giả lập gọi I/O có thể bị ngắt.
        return "customer-17";
    }

    static int fetchInventory() throws InterruptedException {
        Thread.sleep(40);
        return 12;
    }

    static Dashboard loadDashboard() throws Exception {
        // Thread đang thực thi loadDashboard() trở thành owner.
        try (var scope = StructuredTaskScope.open()) {
            var profile = scope.fork(OwnerScopeDemo::fetchProfile);
            var inventory = scope.fork(OwnerScopeDemo::fetchInventory);

            scope.join();              // Owner đợi outcome.
            return new Dashboard(profile.get(), inventory.get());
        }                               // Owner close() dù body trả về / ném lỗi.
    }

    public static void main(String[] args) throws Exception {
        System.out.println(loadDashboard());
        // Dashboard[profile=customer-17, remaining=12]
    }
}
```

```text
javac --enable-preview --release 27 OwnerScopeDemo.java
java --enable-preview OwnerScopeDemo
```

Giải thích:

1. `StructuredTaskScope.open()` trong JDK 27 trả về scope có policy mặc định: chờ tất cả subtask thành công, hoặc hủy scope khi có subtask lỗi và ném `ExecutionException`.
2. `scope.fork(...)` được **owner** gọi hai lần, tạo hai subtask (mặc định virtual threads). Các phương thức trả `String` và `int`; việc trả khác kiểu là hợp lệ ở scope được suy luận phù hợp.
3. `scope.join()` là điểm chủ động chờ outcome. Khi join thành công, `profile.get()` và `inventory.get()` lấy kết quả.
4. `try-with-resources` gọi `close()` trên **cùng owner** ngay cả khi return hoặc phát sinh exception. Scope không bị thoát trước khi subtasks do nó tạo đã hoàn tất.

**Không suy:** `join()` có nghĩa “mọi subtask đã trả kết quả thành công”. Joiner có thể **cancel/short-circuit**, khiến `join()` hoàn tất với một outcome khi vài thread vẫn đang xử lý việc ngắt. `close()` mới là ranh giới đảm bảo thread do scope quản lý không còn chạy khi rời block.

### Xử lý lỗi subtask với policy mặc định

```java
import java.util.concurrent.ExecutionException;
import java.util.concurrent.StructuredTaskScope;

static String load() throws InterruptedException {
    try (var scope = StructuredTaskScope.open()) {
        scope.fork(() -> { throw new IllegalStateException("remote failed"); });
        scope.fork(() -> { Thread.sleep(500); return "ok"; });
        scope.join();               // Có thể ném ExecutionException.
        return "all good";
    } catch (ExecutionException e) {
        // e.getCause() là lỗi từ subtask bị thất bại.
        return "fallback for: " + e.getCause().getClass().getSimpleName();
    }
}
```

Đoạn trên là **mẫu phương thức** (đặt vào một class khi chạy), minh họa rằng lỗi subtask đi qua `join()` như một outcome; `close()` vẫn đợi các thread còn lại ngừng chạy. Nếu công việc con không phản hồi `interrupt`, close có thể bị trì hoãn lâu hoặc vô hạn: cần timeout ở I/O, hủy đúng cách và không nuốt interrupt.

## 5. Quy tắc đóng scope: luôn rời scope từ trong ra ngoài

**`StructureViolationException`** là ngoại lệ runtime được ném khi cơ chế structured concurrency phát hiện **vòng đời scope/binding không còn tuân thủ cấu trúc**. Hai trường hợp được Javadoc nhấn mạnh:

1. **Đóng scope cha khi scope con vẫn mở.**
2. **Đóng scope trong khi có scoped value bindings được thiết lập sau khi scope đã mở** (chẳng hạn mở scope ngoài `ScopedValue.where(...).run(...)`, rồi đóng scope trong block binding).

Javadoc quy định `close()` **đóng các construct liên quan trước khi ném `StructureViolationException`**; có thể tự động đóng các scope con theo **thứ tự ngược lúc mở**. Đừng dựa vào hành vi dọn dẹp đó để viết mã theo cấu trúc sai: nó giúp không bỏ sót tài nguyên, nhưng không biến một vòng đời sai thành vòng đời hợp lệ.

### 5.1. Đúng: dùng nested `try-with-resources`

```java
import java.util.concurrent.StructuredTaskScope;

static String nestedScopes() throws Exception {
    try (var outer = StructuredTaskScope.open()) {
        var part = outer.fork(() -> {
            // Thread chạy part là OWNER của inner, không phải của outer.
            try (var inner = StructuredTaskScope.open()) {
                var leaf = inner.fork(() -> "leaf result");
                inner.join();
                return leaf.get();  // Inner đóng trước khi part trả kết quả.
            }
        });

        outer.join();
        return part.get();           // Outer đóng sau khi subtask đã xong.
    }
}
```

Thứ tự tự nhiên là **mở outer → mở inner → đóng inner → đóng outer**. Khi scope con được mở trong thread con, ranh giới đóng vẫn phải hoàn thành **trong thread owner của inner**, trước khi task đó được coi là kết thúc.

```mermaid
sequenceDiagram
    participant O as Owner outer
    participant S as Subtask outer
    participant L as Subtask inner
    O->>O: open outer
    O->>S: outer.fork
    S->>S: open inner (S là owner)
    S->>L: inner.fork
    S->>S: inner.join()
    L-->>S: kết quả / kết thúc
    S->>S: inner.close()
    S-->>O: kết quả / kết thúc
    O->>O: outer.join()
    O->>O: outer.close()
```

### 5.2. Sai: đóng outer khi inner vẫn mở

```java
// Minh họa SAI: đừng dùng trong ứng dụng.
var outer = StructuredTaskScope.open();
var inner = StructuredTaskScope.open();
outer.close();  // StructureViolationException: inner chưa đóng.
```

Đoạn sai này cố ý bỏ qua `try-with-resources` để làm rõ lỗi. Trong mã thật, dùng nested `try` như ví dụ trước. Không dùng `catch (StructureViolationException ignored)` để “cho phép” thứ tự đóng tùy ý; ngoại lệ là tín hiệu bug về vòng đời.

**Lưu ý:** `StructureViolationException` không có nghĩa JVM luôn ném lỗi ngay tại dòng đầu tạo scope sai. API có thể phát hiện vi phạm **khi close hoặc khi fork**, sau khi làm dọn dẹp. Không dựa vào thời điểm quan sát exception để xác định tất cả thread đã an toàn: xem hợp đồng `close` và kiểm thử hủy thực tế.

## 6. `ScopedValue` và nghĩa vụ giữ đúng binding khi fork/close

`ScopedValue` cung cấp cách mang ngữ cảnh theo phạm vi động. Từ **JDK 25**, `ScopedValue` là API chuẩn; còn **Structured Concurrency JDK 27 vẫn là preview**. Một scope nắm giữ các bindings có hiệu lực **khi mở scope** để có thể kế thừa vào các subtasks của nó.

**Quy tắc quan trọng:**

- Tạo binding **trước khi mở scope** nếu muốn các subtask kế thừa binding.
- Chỉ fork khi **bindings hiện tại khớp với bindings đã chụp lúc mở scope**; nếu khác, `fork` có thể ném `StructureViolationException`.
- Đóng scope **trước khi thoát khỏi dynamic extent của binding**; nếu mở scope ngoài binding rồi đóng trong binding mới, vi phạm cấu trúc.
- Giá trị được chia sẻ nên **immutable**, hoặc phải đồng bộ quyền truy cập nếu là mutable. ScopedValue giúp truyền context, không thay thế lock/volatile.

### 6.1. Đúng: binding bọc scope

```java
import java.util.concurrent.StructuredTaskScope;

public class RequestContextDemo {
    private static final ScopedValue<String> REQUEST_ID =
            ScopedValue.newInstance();

    static String withRequestId(String requestId) throws Exception {
        return ScopedValue.where(REQUEST_ID, requestId).call(() -> {
            try (var scope = StructuredTaskScope.open()) {
                var first = scope.fork(() -> REQUEST_ID.get() + "/first");
                var second = scope.fork(() -> REQUEST_ID.get() + "/second");
                scope.join();
                return first.get() + ", " + second.get();
            }
        });
    }

    public static void main(String[] args) throws Exception {
        System.out.println(withRequestId("req-42"));
        // req-42/first, req-42/second
    }
}
```

```text
javac --enable-preview --release 27 RequestContextDemo.java
java --enable-preview RequestContextDemo
```

Ở đây, `REQUEST_ID` đã được bind khi thread owner gọi `open()`. Mọi subtask mới kế thừa giá trị đó. `scope.close()` xảy ra trước khi `ScopedValue.where(...).call(...)` trả về và **hủy binding**.

### 6.2. Sai: thay đổi bindings sau khi mở scope rồi fork

```java
// Minh họa SAI về cấu trúc bindings.
private static final ScopedValue<String> USER = ScopedValue.newInstance();

static void badBindings() {
    try (var scope = StructuredTaskScope.open()) {
        ScopedValue.where(USER, "duke").run(() -> {
            scope.fork(() -> USER.get());
            // StructureViolationException ở fork:
            // bindings hiện tại khác bindings khi scope được mở.
        });
    }
}
```

Ở ví dụ trên, cùng thread vẫn là owner, nhưng **binding môi trường thay đổi**, nên lỗi là `StructureViolationException` chứ **không phải `WrongThreadException`. Cách sửa là đưa `ScopedValue.where(...)` **ra ngoài** `StructuredTaskScope.open()` như ví dụ đúng.

### 6.3. Sai: đóng scope bên trong binding tạo sau scope

```java
// SAI: scope được mở trước binding USER.
var scope = StructuredTaskScope.open();
ScopedValue.where(USER, "duke").run(() -> {
    scope.close(); // StructureViolationException ở close.
});
```

Vấn đề không phải thread owner khác: vẫn cùng thread, nhưng **thứ tự dynamic scopes không hợp lệ**. Mã đúng phải dùng `try-with-resources` bọc bên trong scope `ScopedValue.where(...)`, để đóng scope trước khi binding kết thúc.

Nguồn: [JDK 27 `StructuredTaskScope` — Inheritance of scoped value bindings](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html), [JDK 27 `ScopedValue`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/ScopedValue.html), [JDK 27 `StructureViolationException`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructureViolationException.html).

## 7. Phân biệt bốn loại lỗi vòng đời thường bị nhầm

| Triệu chứng / lỗi | Nguyên nhân trực tiếp | Cách sửa |
| --- | --- | --- |
| **`WrongThreadException`** | Thread **không phải owner** gọi `fork`/`join`/`close` trên scope JDK 27 | Chỉ owner gọi các hàm đó; subtask cần scope riêng thì tự mở scope con |
| **`StructureViolationException`** | Cấu trúc **scope lồng nhau hoặc scoped value bindings** không nhất quán | Đóng theo thứ tự LIFO; bind trước open; đóng trước khi thoát binding |
| **`IllegalStateException`** tại `close` | Đã **fork** nhưng owner **không attempt `join`** trước khi đóng | Luôn gọi `join` trong đường đi chủ động; xử lý failure/interrupt đúng |
| **`IllegalStateException`** tại `fork`/`join` | Đã `join` rồi lại `fork`; `join` lặp sai; hoặc scope đã đóng | Giữ thứ tự `open → fork* → join → close` |
| **`InterruptedException`** tại `join` | Owner bị interrupt lúc chờ outcome | Xử lý hủy, bảo toàn chính sách interrupt; close vẫn đợi subtasks kết thúc |
| **`ExecutionException`** tại `join` mặc định | Một subtask lỗi hoặc timeout được cấu hình | Xem `getCause()`, ứng xử theo nguyên nhân; không coi đây là lỗi cấu trúc |
| `Subtask.get()` sớm hoặc khi task chưa thành công | Lấy kết quả trước khi outcome được xác nhận | Đợi `join` theo policy rồi mới đọc kết quả thích hợp |

### 7.1. Trường hợp thiếu join vẫn phải được dọn dẹp

```java
// SAI với JDK 27: fork mà không join.
try (var scope = StructuredTaskScope.open()) {
    scope.fork(() -> {
        Thread.sleep(200);
        return "done";
    });
} // close(): hủy và đợi subtask, SAU ĐÓ ném IllegalStateException.
```

Sự tồn tại của `try-with-resources` **không miễn trách nhiệm `join`**. `close()` có thể dọn dẹp an toàn rồi ném `IllegalStateException` để báo đã bỏ qua bước quan trọng của giao thức.

Đặc biệt, nếu body đã ném một exception khác, `close()` được gọi tự động; Java có thể gắn exception phát sinh từ close thành **suppressed exception** trên lỗi chính. Khi điều tra nên xem **cả `Throwable.getCause()` và `Throwable.getSuppressed()`**. Không tự kết luận sự vắng mặt của `StructureViolationException` ở top-level nghĩa là không có vi phạm.

### 7.2. Thread khác không được đóng “hộ” scope

```java
// SAI: outer đã được owner mở trong thread A.
try (var scope = StructuredTaskScope.open()) {
    var child = scope.fork(() -> {
        // Nếu thử gọi scope.close() hoặc scope.join() ở đây:
        // -> WrongThreadException vì child chạy trên thread B.
        return 42;
    });
    scope.join();
    System.out.println(child.get());
}
```

Đừng chuyển `StructuredTaskScope` sang một executor khác rồi yêu cầu executor `close()` hộ. Hãy chuyển **dữ liệu/công việc**, và để thread được chọn làm owner quản lý toàn bộ vòng đời scope. Quy tắc owner bảo vệ cấu trúc dù thread con là virtual thread.

### 7.3. Một lần join, rồi xử lý outcome

JDK 27 cho phép `join()` **một lần** để lấy kết quả hoặc exception, **trừ** trường hợp lần gọi trước ném `InterruptedException`. Không dùng `join` như vòng lặp polling nhiều lần. Nếu cần theo dõi trạng thái trước join, dùng dữ liệu/monitoring phù hợp thay vì thay đổi giao thức.

**Đúng:** sau tất cả `fork`, owner gọi `join`, đọc result của policy, rồi đóng scope. **Sai:** fork sau join, join lặp để “chờ thêm”, hoặc lấy kết quả trước khi có outcome.

## 8. Hủy subtasks, interrupt và khả năng close bị kẹt

Khi scope bị cancel (ví dụ một subtask lỗi trong policy mặc định), API sẽ cố **interrupt** các subtask chưa xong. Nhưng **`Thread.interrupt` là yêu cầu hợp tác**, không phải lệnh cưỡng chế kết thúc; code con có thể đang chờ I/O không hỗ trợ interrupt hoặc vòng lặp bỏ qua tín hiệu ngắt.

`close()` trong JDK 27 **đợi tất cả thread do scope tạo kết thúc**, kể cả khi `join()` đã ném `ExecutionException` hay bị interrupt. Vì vậy, nếu một subtask không bao giờ hoàn thành, **close có thể đợi vô hạn**. Cấu trúc giúp ràng buộc vòng đời và làm lỗi dễ quan sát, nhưng không thay thế timeout, deadline thực tế, cách hủy và backpressure.

### Mẫu subtask hợp tác với interrupt

```java
static String cancellableWork() throws InterruptedException {
    for (int attempt = 0; attempt < 10; attempt++) {
        // Chờ giả lập I/O; Thread.sleep ném InterruptedException khi bị ngắt.
        Thread.sleep(100);
    }
    return "done";
}
```

Ở tầng `Callable`, có thể để `InterruptedException` truyền ra cho scope xử lý. Nếu API thiết kế bắt buộc bắt lỗi:

```java
static String workWithCleanup() {
    try {
        return cancellableWork();
    } catch (InterruptedException e) {
        Thread.currentThread().interrupt();
        // Giải phóng tài nguyên cục bộ nếu có.
        throw new IllegalStateException("Đã hủy công việc", e);
    }
}
```

Không nên vừa bắt `InterruptedException` vừa **lặp lại vô hạn** hoặc ngủ tiếp không điều kiện, vì điều đó phá mục tiêu hủy. Nếu đã cần thực thi cleanup rất lâu, nên đánh giá timeout và hủy của chính thư viện I/O.

### Timeout theo API JDK 27

JDK 27 cấu hình timeout **từ khi scope được mở**:

```java
import java.time.Duration;
import java.util.concurrent.StructuredTaskScope;

static String withTimeout() throws Exception {
    try (var scope = StructuredTaskScope.open(
            cf -> cf.withTimeout(Duration.ofSeconds(2)))) {
        var task = scope.fork(() -> {
            Thread.sleep(100);
            return "ok";
        });
        scope.join();
        return task.get();
    }
}
```

Nếu timeout xảy ra khi đợi các subtask, `join` mặc định có thể ném `ExecutionException` với **`CancelledByTimeoutException` là nguyên nhân**. Dù timeout đã xảy ra, `close` vẫn cần đợi subtasks dừng; đó **không phải bảo đảm cứng về thời gian thoát** khi subtask không chịu hủy.

Trên **JDK 24**, API cũ dùng `joinUntil(Instant)`; trên **JDK 27**, áp dụng `open(config -> config.withTimeout(Duration))`. Không copy nguyên lời gọi `joinUntil` qua các bản preview.

Nguồn: [JDK 27 `StructuredTaskScope` — Configuration and close](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html), [JDK 27 Structured Concurrency Guide](https://docs.oracle.com/en/java/javase/27/core/structured-concurrency.html).

## 9. Mã JDK 24 cần chuyển đổi khi nâng lên JDK mới

Ví dụ **JDK 24 (JEP 499) để đọc mã cũ**, không phải cú pháp được khuyến nghị dùng cho dự án JDK 27:

```java
// Chỉ áp dụng cho preview API JDK 24.
import java.util.concurrent.StructuredTaskScope;

static String fetchBoth24() throws Exception {
    try (var scope = new StructuredTaskScope.ShutdownOnFailure()) {
        var a = scope.fork(() -> "A");
        var b = scope.fork(() -> "B");
        scope.join();
        scope.throwIfFailed();
        return a.get() + b.get();
    }
}
```

Cách diễn đạt tương ứng theo **JDK 27 (JEP 533)**:

```java
// Preview API JDK 27; yêu cầu --enable-preview.
import java.util.concurrent.StructuredTaskScope;

static String fetchBoth27() throws Exception {
    try (var scope = StructuredTaskScope.open()) {
        var a = scope.fork(() -> "A");
        var b = scope.fork(() -> "B");
        scope.join(); // Default joiner ném ExecutionException nếu subtask lỗi.
        return a.get() + b.get();
    }
}
```

| Tác vụ | JDK 24 | **JDK 27** |
| --- | --- | --- |
| Khởi tạo scope mặc định | `new StructuredTaskScope<>()` | `StructuredTaskScope.open()` |
| “Tất cả thành công hoặc báo lỗi” | `new StructuredTaskScope.ShutdownOnFailure()` + `join` + `throwIfFailed` | `StructuredTaskScope.open()` + `join` (mặc định báo lỗi) |
| “Kết quả thành công đầu tiên” | `new StructuredTaskScope.ShutdownOnSuccess<T>()` | `StructuredTaskScope.open(Joiner.<T>anySuccessfulOrThrow())` |
| Timeout | `joinUntil(Instant)` | `open(cf -> cf.withTimeout(Duration))` |
| Chính sách tự viết | Subclass `StructuredTaskScope`, override `handleComplete` | Triển khai `Joiner` theo contract mới |
| Quyền gọi fork | Owner **hoặc contained thread** | **Chỉ owner** |
| Quyền gọi join/close | **Chỉ owner** | **Chỉ owner** |
| Cấu trúc đóng scope | LIFO; `StructureViolationException` | **Vẫn LIFO**; `StructureViolationException` |
| Preview flag | Có, trên **JDK 24** | Có, trên **JDK 27** |

**Vì sao cần kiểm tra migration sớm?** Nguồn đã biên dịch bằng API preview Java 24 thường có class-file **`major=68, minor=65535`**, chỉ chạy được trên **JVM Java 24 có bật preview**. JVM 27 không được phép nạp bytecode preview của release khác. Cần **nâng mã nguồn và biên dịch lại** trên JDK 27, không chỉ sửa `--enable-preview` hoặc thay path `JAVA_HOME`.

Cũng không tự xem Structured Concurrency là API chuẩn chỉ vì **virtual threads đã chuẩn hóa từ Java 21**, **Stream Gatherers/Class-File API được chuẩn hóa trong Java 24**, hay **Scoped Values được chuẩn hóa trong Java 25**. Đây là **những tính năng độc lập có vòng đời hỗ trợ khác nhau**.

## 10. Kiểm thử cấu trúc và quan sát thực tế

### Bảng test nên có trong code sử dụng scope

| Test case | Điều cần kiểm chứng |
| --- | --- |
| Owner mở, fork hai subtask, join, close theo thứ tự | Không có exception cấu trúc; kết quả chính xác |
| Một subtask ném exception | `join` đưa đúng exception/cause theo joiner; các subtask khác được hủy theo policy |
| Owner bị interrupt khi join | Có `InterruptedException`; `close` vẫn đợi tác vụ ngừng |
| Subtask bỏ qua interrupt | Close bị chậm; hệ thống cần timeout ở I/O và biện pháp xử lý |
| Subtask gọi `scope.close()` của cha | `WrongThreadException` trên JDK 27 |
| Owner `fork` sau `join` | `IllegalStateException` |
| Scope có fork nhưng không attempt join | `close` dọn dẹp rồi ném `IllegalStateException` |
| Đóng outer trước inner còn mở | `StructureViolationException`; điều tra cấu trúc nested scope |
| Fork khi scoped bindings đã khác lúc mở | `StructureViolationException` |
| Mở scope trước binding rồi close bên trong binding | `StructureViolationException` |
| Kế thừa `ScopedValue` đúng thứ tự | Các subtasks thấy đúng giá trị; scope đóng trước khi binding thoát |
| JDK 24 source chạy theo toolchain JDK 27 không sửa | Lỗi API/compile hoặc preview-version; có kế hoạch migrate |

Với **test cố ý ném exception**, chạy trong quy trình kiểm thử riêng để xác nhận loại lỗi. Không đưa các ví dụ sai vào code production rồi “để hệ thống tự chữa”. Với test concurrency, dùng `CountDownLatch` hoặc `Semaphore` để điều phối thứ tự; tránh kiểm thử dựa trên `Thread.sleep` và giả định scheduler luôn công bằng.

### Quan sát cây scope bằng công cụ JDK

Khi sử dụng structured concurrency, JSON thread dump hỗ trợ nhìn quan hệ giữa các thread/task scope và thread owner (cấu trúc phụ thuộc JVM). Dùng:

```text
jcmd <PID> Thread.dump_to_file -format=json threads.json
```

Tìm tên scope, virtual threads, thread đang join và subtask chưa hoàn tất. Trên JDK 27, có thể đặt tên scope/thread factory bằng cấu hình `StructuredTaskScope.open(cf -> ...)` để việc phân tích dễ hơn; tham khảo [Oracle Java 27 — Scope Hierarchies and Observability](https://docs.oracle.com/en/java/javase/27/core/structured-concurrency.html).

Thread dump chỉ là **một thời điểm quan sát**, không xác nhận mọi race condition hay vòng đời đúng trong tất cả lần chạy. Kết hợp logging request ID, thời gian join/close, số tác vụ bị hủy, timeout downstream và kiểm thử tải.

## 11. Checklist trước khi đưa vào ứng dụng

- [ ] Xác định **phiên bản JDK đích**; tại 11/2026 Structured Concurrency **vẫn preview trên JDK 27**.
- [ ] Dùng đúng chữ ký `StructuredTaskScope` theo phiên bản; không trộn JEP 499 và JEP 533.
- [ ] Bật `--enable-preview` ở **compiler và runtime** khi thật sự dùng API này.
- [ ] Có **một owner rõ ràng** cho mỗi scope; owner điều khiển fork, join, close.
- [ ] Dùng `try-with-resources` và đảm bảo **join sau fork** trong đường xử lý chủ động.
- [ ] Đóng scope lồng nhau theo **thứ tự ngược lúc mở**; subtask mở scope riêng và tự đóng.
- [ ] Bind `ScopedValue` **trước khi mở scope**, fork dưới cùng binding và close trước khi binding thoát.
- [ ] Phân loại đúng `WrongThreadException`, `StructureViolationException`, `IllegalStateException` và lỗi từ subtask.
- [ ] Các subtask phải đáp ứng interrupt/timeout, tránh giữ close không thể kết thúc.
- [ ] Kiểm thử lỗi, hủy, timeout, nested scope, scoped bindings, và hiệu năng trên **runtime thực tế**.
- [ ] Nếu dự án bắt buộc API ổn định hoặc JDK không có Structured Concurrency preview, dùng những thành phần `java.util.concurrent` đã chuẩn như `ExecutorService`, `Future`, `CompletableFuture` và quản lý hủy/đóng vòng đời thủ công theo hợp đồng phù hợp.

## 12. Câu hỏi ôn tập và tình huống suy luận

**1. Owner là “thread main” hay “thread tạo scope”?** Là thread **mở scope**. Một virtual thread con có thể tự mở scope khác và trở thành owner của **scope đó**.

**2. Một subtask JDK 27 gọi `parent.fork(...)` để tạo thêm việc, có hợp lệ không?** Không. `fork` trên parent chỉ do owner parent gọi. Subtask có thể **tự mở child scope** và fork trong đó.

**3. Tại sao `close()` đôi khi ném `IllegalStateException` dù đã dọn dẹp?** Vì owner đã fork nhưng không attempt `join` trước khi đóng. API buộc chương trình xác nhận outcome thay vì mặc nhiên bỏ qua các subtask.

**4. `StructureViolationException` khác `WrongThreadException` ra sao?** `WrongThreadException` kiểm tra **danh tính thread gọi**; `StructureViolationException` kiểm tra **thứ tự cấu trúc scope / scoped-value binding**.

**5. `join()` ném `ExecutionException`; liệu `close()` có bỏ qua thread còn lại không?** Không. Close luôn đợi các subtask do scope quản lý kết thúc; nếu chúng không đáp ứng hủy, việc đóng có thể đợi lâu.

**6. Có thể lấy mã `new StructuredTaskScope.ShutdownOnFailure()` của JDK 24 biên dịch nguyên trên JDK 27 không?** Không theo API mới. Trong JDK 27 dùng `StructuredTaskScope.open()` (mặc định có chính sách failure) hoặc `open(Joiner...)`; cần đọc tài liệu đúng release.

## Tài liệu tham khảo chính thức

1. [JEP 499 — Structured Concurrency (Fourth Preview)](https://openjdk.org/jeps/499) và [Javadoc `StructuredTaskScope` JDK 24](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html): mô hình JDK 24, giới hạn owner và đóng scope.
2. [JEP 505 — Fifth Preview](https://openjdk.org/jeps/505), [JEP 525 — Sixth Preview](https://openjdk.org/jeps/525), [JEP 533 — Seventh Preview](https://openjdk.org/jeps/533): thay đổi API qua các phiên bản gần đây.
3. [Javadoc `StructuredTaskScope` JDK 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html): owner, lifecycle, `join`, `close`, cancel, scoped values, `StructureViolationException`.
4. [Javadoc `StructureViolationException` JDK 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructureViolationException.html): lỗi cấu trúc trong API preview.
5. [Oracle JDK 27 — Structured Concurrency Guide](https://docs.oracle.com/en/java/javase/27/core/structured-concurrency.html): cơ chế open/fork/join/close, joiners, cấu hình và quan sát cây tác vụ.
6. [Javadoc `ScopedValue` JDK 27](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/ScopedValue.html): binding theo phạm vi và chia sẻ giữa các thread con.
7. [Oracle JDK 24 Release Notes](https://www.oracle.com/java/technologies/javase/24-relnote-issues.html) và [Oracle JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html): xác minh **Fourth Preview** và **Seventh Preview**.
8. [Java SE 27 — Thread Interruption](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Thread.html): cơ chế interrupt và yêu cầu hợp tác để hủy thread.

> **Ghi nhớ:** Structured Concurrency là **preview API** đến JDK 27; quy tắc bền vững là **scope có owner xác định, fork có kiểm soát, join lấy outcome, close đợi subtasks và đóng scope/bindings theo cấu trúc lồng nhau**. `WrongThreadException` báo thao tác sai thread; `StructureViolationException` báo phá cấu trúc scope/bindings. Khi nâng từ Java 24, hãy chuyển sang API phiên bản đích và kiểm thử lại toàn bộ giao thức, không chỉ đổi JDK runtime.
