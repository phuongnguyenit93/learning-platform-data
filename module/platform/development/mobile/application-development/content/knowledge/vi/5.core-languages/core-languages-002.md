# Java interoperability trong dự án Android có mã cũ

Trong mô-đun **MOBILE_APPLICATION_DEVELOPMENT**, người học thiết kế, kiểm thử và phát hành ứng dụng Android/iOS; làm việc với SDK gốc, vòng đời ứng dụng, quyền truy cập, lưu trữ ngoại tuyến và tác vụ nền, đồng thời đánh giá giải pháp đa nền tảng khi phù hợp. Riêng trên Android, nhiều sản phẩm đã tồn tại nhiều năm có `Activity`, `Fragment`, model, repository hoặc thư viện viết bằng **Java**, trong khi tính năng mới được viết bằng **Kotlin**. Không nhất thiết phải chuyển toàn bộ mã Java sang Kotlin trước khi cải tiến ứng dụng.

**Java interoperability** là khả năng **gọi và trao đổi kiểu dữ liệu hai chiều giữa Kotlin và Java trên JVM**. Cả hai ngôn ngữ có thể tham gia cùng một dự án Android, nhưng các quy tắc về `null`, thuộc tính, kiểu tập hợp, ngoại lệ, tên phương thức JVM và bất đồng bộ không hoàn toàn tương đương. Một thay đổi trông đúng ở Kotlin đôi khi lại làm hỏng mã Java đang gọi API cũ.

Bài học tập trung vào cách duy trì mã cũ an toàn, tạo ranh giới giao tiếp rõ ràng, viết mã tương thích và kiểm tra trước khi đưa bản cập nhật lên thiết bị thật.

## 1. Mục tiêu và tình huống thực hành

Sau bài này, người học có thể:

1. Giải thích cơ chế Kotlin–Java cùng chạy trên JVM và cấu hình cần thiết trong một module Android.
2. Viết mã **Kotlin gọi Java** và **Java gọi Kotlin**, gồm constructor, getter, interface và hàm tĩnh trên JVM.
3. Nhận diện và xử lý rủi ro của **platform type**, annotation nullability, generics, collections, default arguments và checked exceptions.
4. Thiết kế lớp adapter để thay từng phần Java cũ mà không làm rò rỉ API lưu trữ, vòng đời Android và chi tiết luồng xử lý sang giao diện mới.
5. Thực hiện lộ trình chuyển đổi có kiểm thử hai chiều, kiểm thử ngoại tuyến và xác nhận khả năng hoạt động trên thiết bị Android thật.

### Bài toán xuyên suốt

Ứng dụng **Nhật ký công việc** đã chạy trên Android bằng Java. Phiên bản cũ có:

- `LegacyTaskActivity` hiển thị danh sách công việc.
- `LegacyTask` là model Java với `id`, `title`, `completed`.
- `LegacyTaskStore` cung cấp hàm đọc và ghi công việc từ kho cục bộ.

Nhóm muốn thêm chức năng quản lý công việc bằng Kotlin nhưng vẫn giữ màn hình Java cũ hoạt động. Ứng dụng phải tiếp tục **đọc và lưu công việc khi không có mạng**, không tự ý thay đổi ý nghĩa của dữ liệu. Khi thay module hoặc đổi UI, nhóm cần kiểm tra quyền truy cập, vòng đời, tác vụ nền và hiệu năng theo hành vi cụ thể; khả năng gọi chung Kotlin/Java không tự giải quyết các yêu cầu đó.

## 2. Kotlin và Java tương tác ra sao trên Android?

Kotlin/JVM và Java đều tạo ra bytecode chạy trên Android Runtime sau các bước biên dịch và chuyển đổi cần thiết của bộ công cụ Android. Nhờ đó:

- Kotlin có thể khởi tạo lớp Java, gọi phương thức Java, triển khai Java interface và dùng nhiều thư viện Java.
- Java có thể gọi constructor, phương thức, getter và API công khai do Kotlin tạo ra trên JVM.
- Hai phía có thể chuyển đối tượng, `String`, kiểu nguyên thủy và `List` qua cùng một phương thức; vẫn phải xác định rõ **quyền sửa dữ liệu** và tính nullable.
- Kotlin hỗ trợ các thành phần đặc trưng như `suspend`, default parameters, extension functions và `Flow`, nhưng Java **không dùng các cơ chế này theo cùng cú pháp**; thường cần một lớp API trung gian.

```mermaid
flowchart LR
    JA["Màn hình Java cũ"] --> KA["Kotlin TaskApi / Adapter"]
    KU["Màn hình Kotlin mới"] --> KA
    KA --> JS["LegacyTaskStore (Java)"]
    JS --> DB["Lưu trữ cục bộ"]
```

Đồ thị cho thấy hướng gọi ở thời điểm chạy. Trong thiết kế thực, module chứa `TaskApi` có thể phụ thuộc interface Java của `LegacyTaskStore` mà không cần giao diện Java phụ thuộc implementation cơ sở dữ liệu. **Java–Kotlin interoperability là khả năng kỹ thuật; kiến trúc module vẫn phải kiểm soát hướng phụ thuộc.**

### Chuẩn bị dự án Android có hai ngôn ngữ

Với module Android đã dùng Java, bật hỗ trợ **Kotlin Android Gradle plugin** tương thích với Android Gradle Plugin, Gradle và JDK của dự án. Các tệp `.java` và `.kt` có thể cùng thuộc một source set Android; thường gặp:

```text
app/
  src/main/java/com/example/legacy/LegacyTask.java
  src/main/java/com/example/legacy/LegacyTaskStore.java
  src/main/java/com/example/tasks/Task.kt
  src/main/java/com/example/tasks/LegacyTaskAdapter.kt
  src/main/java/com/example/tasks/TaskApi.kt
```

Dự án cũng có thể dùng `src/main/kotlin` khi cấu hình source set tương ứng. Trong dự án nhiều module, mỗi module chứa Kotlin phải được cấu hình plugin phù hợp, và các module cần có dependency đúng chiều. Đừng tự đặt phiên bản plugin hoặc target JVM chỉ vì một ví dụ trên mạng: **đối chiếu bộ công cụ hiện có**, cấu hình Java/Kotlin target tương thích và kiểm tra thư viện sử dụng có phụ thuộc desugaring/phiên bản Android hay không.

## 3. Kotlin gọi Java: giữ kho dữ liệu cũ, thêm logic mới

Giả sử Java hiện có model và hợp đồng lưu trữ như sau. Hai đoạn mã này minh họa API Java; phần implementation của kho dữ liệu đang tồn tại trong ứng dụng không được chép vào bài.

**`LegacyTask.java`**

```java
package com.example.legacy;

import androidx.annotation.NonNull;

public final class LegacyTask {
    private final String id;
    private final String title;
    private final boolean completed;

    public LegacyTask(
            @NonNull String id,
            @NonNull String title,
            boolean completed
    ) {
        this.id = id;
        this.title = title;
        this.completed = completed;
    }

    @NonNull public String getId() { return id; }
    @NonNull public String getTitle() { return title; }
    public boolean isCompleted() { return completed; }
}
```

**`LegacyTaskStore.java`**

```java
package com.example.legacy;

import androidx.annotation.NonNull;
import androidx.annotation.Nullable;

public interface LegacyTaskStore {
    @Nullable LegacyTask findById(@NonNull String id);
    void save(@NonNull LegacyTask task);
}
```

Hai annotation `@NonNull` và `@Nullable` trong ví dụ đến từ `androidx.annotation`, cần dependency tương ứng nếu dự án chưa có. Đây là **hợp đồng người viết cam kết**; bản thân annotation không tự ngăn code Java truyền `null` khi chạy. Khi có nguy cơ dữ liệu đầu vào sai, implementation phải chủ động kiểm tra và báo lỗi.

### 3.1. Định nghĩa model Kotlin

**`Task.kt`**

```kotlin
package com.example.tasks

data class Task(
    val id: String,
    val title: String,
    val completed: Boolean
)
```

Kotlin `data class` tự sinh `equals`, `hashCode`, `toString`, `copy` và `componentN`. Khi Java gọi lớp này, nó có thể dùng constructor và getter như `getId()`, `getTitle()`, `getCompleted()`. `val` nghĩa là không gán lại được thuộc tính của đối tượng; nó **không** đồng nghĩa mọi dữ liệu bên trong luôn bất biến trong mọi kiểu tập hợp.

### 3.2. Adapter Kotlin gọi API Java

**`LegacyTaskAdapter.kt`**

```kotlin
package com.example.tasks

import com.example.legacy.LegacyTask
import com.example.legacy.LegacyTaskStore

class LegacyTaskAdapter(
    private val store: LegacyTaskStore
) {
    fun load(id: String): Task? =
        store.findById(id)?.let { row ->
            Task(
                id = row.id,             // gọi getId() của Java
                title = row.title,       // gọi getTitle() của Java
                completed = row.isCompleted()
            )
        }

    fun save(task: Task) {
        val row = LegacyTask(
            task.id,
            task.title,
            task.completed
        )
        store.save(row)
    }
}
```

**Những gì đang diễn ra:**

1. `store.findById(id)` là lời gọi Kotlin đến phương thức Java.
2. `row.id` và `row.title` là **cú pháp thuộc tính Kotlin** để truy cập các JavaBean getter tương ứng; không đòi lớp Java có field `public`.
3. `?.let` chỉ chuyển đổi khi `findById` trả về đối tượng; nếu không tìm thấy thì `load` trả `null`.
4. Tầng Kotlin dùng model `Task`, không phụ thuộc từng chi tiết `LegacyTask` trong mọi màn hình.
5. Khi ghi, adapter ánh xạ `Task` trở lại `LegacyTask`; logic ghi cục bộ vẫn do store sở hữu.

**Ranh giới quan trọng:** `LegacyTaskStore` ở ví dụ dùng phương thức **đồng bộ**. Nếu implementation đọc/ghi database hoặc mạng, **không gọi các phương thức này trên main thread**. Đoạn trên chỉ minh họa chuyển kiểu và hợp đồng; phần sử dụng thực cần chọn dispatcher/executor phù hợp.

## 4. Java gọi Kotlin: tạo API rõ ràng cho mã cũ

Java không có cú pháp Kotlin cho named arguments và default arguments; ngoài ra một `object` Kotlin bình thường được Java truy cập qua `INSTANCE`. Nếu cần API Java dễ dùng và ổn định, có thể đặt một facade có phương thức tĩnh trên JVM.

**`TaskApi.kt`**

```kotlin
package com.example.tasks

object TaskApi {
    @JvmStatic
    @JvmOverloads
    fun newTask(
        id: String,
        title: String,
        completed: Boolean = false
    ): Task = Task(id, title, completed)

    @JvmStatic
    fun load(adapter: LegacyTaskAdapter, id: String): Task? =
        adapter.load(id)

    @JvmStatic
    fun save(adapter: LegacyTaskAdapter, task: Task) {
        adapter.save(task)
    }
}
```

Java có thể gọi facade này:

```java
package com.example.legacy;

import com.example.tasks.LegacyTaskAdapter;
import com.example.tasks.Task;
import com.example.tasks.TaskApi;

public final class LegacyTaskUseCase {
    private LegacyTaskUseCase() {}

    // adapter được app cung cấp bằng DI hoặc constructor ở mã thực
    public static String saveAndRead(LegacyTaskAdapter adapter) {
        Task task = TaskApi.newTask("T-101", "Kiểm tra ngoại tuyến");
        TaskApi.save(adapter, task);

        Task loaded = TaskApi.load(adapter, "T-101");
        return loaded != null
                ? loaded.getTitle()
                : "Không tìm thấy";
    }
}
```

Các đoạn mã đủ thể hiện chữ ký hai chiều; để chạy độc lập còn cần implementation `LegacyTaskStore`, cấu hình module và dependency annotation. Hàm `saveAndRead` chỉ dùng trong test hoặc trên luồng phù hợp với implementation của store, **không đặt trực tiếp vào callback giao diện nếu store có I/O chặn**.

- `@JvmStatic` tạo phương thức static mà Java có thể gọi `TaskApi.newTask(...)`; nếu không có nó, Java thường gọi qua `TaskApi.INSTANCE`.
- `@JvmOverloads` tạo thêm overload cho các **tham số có giá trị mặc định ở cuối chuỗi có thể bỏ qua**. Java ở ví dụ gọi phiên bản hai tham số; Kotlin có thể gọi `newTask(id, title, completed = true)`.
- `Task?` ở Kotlin biểu thị có thể trả `null`; phía Java cần kiểm tra `loaded != null` hoặc dùng annotation/IDE hỗ trợ kiểm tra.
- Chuyển `fun newTask` hoặc đổi tên/chữ ký public có thể làm **hỏng mã Java đã compile** hoặc mã nguồn Java đang gọi. Cần coi API liên ngôn ngữ như một hợp đồng.

Không nhất thiết phải đặt tất cả phương thức qua một `object` duy nhất. Nếu `LegacyTaskAdapter` có API Java tự nhiên và được truyền bằng DI, Java cũng có thể gọi trực tiếp `adapter.load("T-101")`. Facade hữu ích khi muốn **ổn định tên gọi**, che cú pháp Kotlin và kiểm soát bề mặt public cho mã Java cũ.

## 5. Nullability và platform types: rủi ro quan trọng nhất

Kotlin phân biệt `String` (không nullable) và `String?` (nullable), nhưng Java truyền thống không có ký hiệu bắt buộc tương tự trong hệ kiểu ngôn ngữ. Khi Java method không có annotation nullability được Kotlin nhận diện, giá trị thường được xem là **platform type** (thường mô tả là `String!`).

Ký hiệu dấu `!` chỉ xuất hiện khi mô tả kiểu trong công cụ/tài liệu; đó **không phải cú pháp khai báo kiểu Kotlin**. Kotlin cho phép dùng platform type khá linh hoạt để tương thích Java, vì vậy lỗi `NullPointerException` có thể chỉ xuất hiện khi chạy.

### 5.1. Thí dụ Java chưa khai báo rõ hợp đồng null

```java
// Java cũ; hàm có thể trả null nhưng không khai báo annotation
public String getDisplayName() {
    return cachedDisplayName;
}
```

```kotlin
val name = legacyUser.displayName // kiểu đến từ Java chưa rõ nullability
val length = name.length          // có thể lỗi nếu tên thật sự null
```

Đưa thêm annotation và xử lý tại biên:

```java
@Nullable
public String getDisplayName() {
    return cachedDisplayName;
}
```

```kotlin
val name: String = legacyUser.displayName
    ?.trim()
    ?.takeIf { it.isNotEmpty() }
    ?: "Người dùng chưa đặt tên"
```

Annotation giúp compiler Kotlin phân tích rõ hơn **nếu annotation được phiên bản công cụ nhận diện**, nhưng runtime vẫn phải tôn trọng hợp đồng. Khi không thể sửa lớp Java (ví dụ thư viện nhị phân bên thứ ba), kiểm tra null ở **adapter** và chuyển sang model Kotlin có kiểu rõ ràng.

### 5.2. Trường hợp cần phân biệt `null` với lỗi

Với `LegacyTaskStore.findById`, `null` có nghĩa **không tìm thấy** theo hợp đồng ví dụ. Đừng cũng trả `null` khi database không mở được hoặc thao tác đọc bị lỗi; nếu làm vậy UI không phân biệt “không có dữ liệu” với “đọc dữ liệu thất bại”. Tại ranh giới repository, dùng exception được xử lý có chủ đích hoặc một kiểu kết quả có trạng thái rõ khi cần.

**Quy tắc migrate:** ưu tiên thêm annotation và kiểm tra `null` ở ranh giới Java–Kotlin trước khi refactor sâu. Kiểm tra cả giá trị trả về, tham số, thuộc tính của DTO, phần tử trong collection và callback. Có annotation `@NonNull` trên `List` chưa chứng minh tất cả **phần tử của List** đều không null.

## 6. Các khác biệt về ngôn ngữ và chữ ký JVM

| Vấn đề | Kotlin nhìn thấy Java hoặc Java nhìn thấy Kotlin | Hệ quả thực hành |
|---|---|---|
| **Getter/setter** | Kotlin thường dùng `user.name` cho Java `getName()`; Java dùng `getName()` với `val name` Kotlin | Đừng nhầm getter với field public; xem tên getter thực trên JVM |
| **Boolean** | `val enabled` thường sinh `getEnabled()`; `val isEnabled` thường sinh `isEnabled()` | Đổi tên thuộc tính có thể thay đổi API mà Java đang gọi |
| **Default arguments** | Kotlin có giá trị mặc định; Java không được hỗ trợ cú pháp đó trực tiếp | Dùng overload tường minh hoặc `@JvmOverloads` khi cần |
| **Static** | `object`/companion không tương đương hoàn toàn Java static | Dùng `@JvmStatic` cho API tiện gọi từ Java, khi phù hợp |
| **Field public** | `val` thường được truy cập bằng getter trong Java | `@JvmField` dành cho trường hợp thực sự muốn phơi field; cân nhắc đóng gói |
| **Hàm top-level** | Kotlin tạo lớp JVM tương ứng tên file, ví dụ `TaskUtilsKt` | Dùng `@file:JvmName("TaskUtils")` nếu cần tên lớp gọi ổn định từ Java |
| **Extension function** | Java thấy hàm static với receiver thành tham số đầu | Không giả định Java có cú pháp `receiver.ext()` của Kotlin |
| **Checked exception** | Kotlin không bắt buộc khai báo/bắt checked exception kiểu Java | Dùng `@Throws` cho API Kotlin mà Java cần nhận `throws` rõ ràng |
| **Generics** | Java wildcards, Kotlin variance (`in`, `out`) và JVM erasure tác động chữ ký | Kiểm tra signature biên dịch; dùng `@JvmSuppressWildcards`/`@JvmWildcard` có chủ đích |
| **Collections** | Kotlin `List<T>` là interface đọc trong Kotlin, Java nhìn thấy Java `List` | Đừng coi truyền `List` qua Java là snapshot bất biến |
| **SAM/lambda** | Kotlin thường truyền lambda vào Java interface có một abstract method | Ràng buộc thread, lifecycle và unsubscribe vẫn phải tự quản lý |
| **`suspend`/`Flow`** | Java không gọi như một phương thức trả kết quả đồng bộ thông thường | Viết API callback, `LiveData` hoặc wrapper thích hợp tại ranh giới |

### 6.1. Đặt tên hàm top-level cho Java

```kotlin
@file:JvmName("TaskText")

package com.example.tasks

fun normalizeTitle(raw: String): String = raw.trim()
```

Java gọi `TaskText.normalizeTitle(" Việc A ")`. Nếu không có `@file:JvmName`, lớp JVM thường có tên dựa trên file, chẳng hạn `TaskTextKt` nếu file là `TaskText.kt`. Cần giữ ổn định tên file/class khi đó là API đã được consumer Java sử dụng.

### 6.2. Ngoại lệ Java và `@Throws`

Trong Java, checked exception như `IOException` thường buộc caller bắt hoặc khai báo. Kotlin có thể gọi API Java đó mà không bắt buộc khai báo ở compile time. Ngược lại, khi Kotlin phơi một phương thức có thể ném `IOException` cho Java, dùng:

```kotlin
import java.io.IOException

@Throws(IOException::class)
fun readTaskExport(): String {
    throw IOException("Không đọc được tệp xuất")
}
```

Java sẽ thấy chữ ký có `throws IOException` và xử lý theo quy tắc checked exceptions. **`@Throws` không tự sinh cơ chế xử lý lỗi và không tự tạo exception**; nó khai báo metadata/chữ ký cho phía Java, nên hợp đồng thực thi vẫn phải chính xác.

### 6.3. Collections, generic và mutability

```kotlin
fun displayTitles(titles: List<String>) {
    titles.forEach(::println)
}
```

`List<String>` trong Kotlin là **giao diện chỉ đọc đối với mã Kotlin**. Nó có thể trỏ đến danh sách có thể sửa ở nơi khác, kể cả từ Java. Nếu adapter cần snapshot ổn định, tạo bản sao và tránh để caller giữ quyền sửa dữ liệu nội bộ. Nếu API cần biến đổi danh sách, dùng một hợp đồng `MutableList`/kết quả trả rõ ràng và cân nhắc đồng bộ hóa khi có nhiều luồng.

Khi generics xuất hiện trong public API, chữ ký Java có thể chứa `? extends`/`? super`; chỉ dùng `@JvmSuppressWildcards` hay `@JvmWildcard` sau khi đã kiểm tra kiểu mong muốn từ Java. JVM **xóa kiểu generic** khi liên kết phương thức, vì vậy hai overload Kotlin chỉ khác `List<String>` và `List<Int>` có thể xung đột chữ ký trên JVM. Chọn tên API rõ thay vì cố dựa vào generic để overload.

## 7. Bất đồng bộ: không để mã cũ chặn giao diện

Trong Android, vấn đề thường gặp khi thêm Kotlin không phải lỗi cú pháp mà là **dịch vụ Java đồng bộ được gọi từ Activity/Fragment**. Nếu `LegacyTaskStore` đang thực hiện I/O, lời gọi `adapter.load(id)` trên main thread có thể làm giật hoặc đứng giao diện; với Room, truy cập database trên main thread còn có thể bị chặn theo cấu hình mặc định.

### 7.1. Một ranh giới callback cho màn hình Java

Java cũ thường dùng callback. Kotlin mới có thể triển khai adapter bất đồng bộ bằng coroutine và trả kết quả cho Java qua interface có thể hiểu được. Ví dụ giản lược:

```kotlin
package com.example.tasks

import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.Job
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext

interface TaskResultCallback {
    fun onSuccess(task: Task?)
    fun onError(error: Throwable)
}

class TaskAsyncBridge(
    private val adapter: LegacyTaskAdapter,
    // Scope được chủ sở hữu vòng đời cung cấp, không tự tạo global scope.
    private val scope: CoroutineScope
) {
    fun load(id: String, callback: TaskResultCallback): Job =
        scope.launch {
            val result: Result<Task?> = try {
                Result.success(
                    withContext(Dispatchers.IO) { adapter.load(id) }
                )
            } catch (cancelled: CancellationException) {
                throw cancelled
            } catch (error: Exception) {
                Result.failure(error)
            }
            result.fold(callback::onSuccess, callback::onError)
        }
}
```

Ví dụ yêu cầu thư viện `kotlinx.coroutines`. Nếu `scope` có dispatcher **Main** và được hủy đúng theo vòng đời màn hình, callback được gọi trở lại trên Main sau `withContext(Dispatchers.IO)`. Không khẳng định callback luôn trên Main nếu caller cấp scope dùng dispatcher khác; **thread của callback phải là một phần hợp đồng**. Đặc biệt, việc hủy coroutine không bảo đảm lập tức ngắt một lời gọi Java đồng bộ đang chặn I/O; adapter/storage cần chiến lược hủy phù hợp.

Ở Activity Java, callback phải kiểm tra màn hình còn hợp lệ trước khi cập nhật UI, và hủy công việc khi màn hình kết thúc nếu công việc thuộc vòng đời màn hình. Không giữ `Activity` trong singleton hay coroutine scope tồn tại vô hạn. Nếu tác vụ phải tiếp tục **sau khi màn hình đóng** hoặc theo điều kiện hệ thống, chuyển việc đó sang cơ chế dành cho công việc nền phù hợp, chẳng hạn WorkManager, thay vì giữ callback UI sống mãi.

### 7.2. Những gì không nên làm

- **Không gọi trực tiếp `suspend fun` từ Java như hàm đồng bộ.** Ở bytecode JVM, API suspend có cơ chế continuation không thuận tiện cho Java thông thường; wrapper callback hoặc API Java-friendly sẽ rõ hơn.
- **Không dùng `runBlocking` trong xử lý click hoặc lifecycle callback của Android.** Nó chặn luồng gọi và có thể khiến giao diện không phản hồi.
- **Không gán `Thread.sleep` để “đợi dữ liệu”.** Sử dụng callback, coroutine, executor hoặc luồng dữ liệu có cơ chế hủy phù hợp.
- **Không trộn “đã lưu cục bộ” và “đã đồng bộ lên server”.** Lớp adapter phải giữ ngữ nghĩa kết quả theo hợp đồng nghiệp vụ.
- **Không biến việc gọi từ Java thành lý do bỏ qua quyền người dùng.** Quyền ảnh, vị trí, thông báo hay camera vẫn phải xin và kiểm tra tại thời điểm phù hợp.

## 8. Những điểm Android đặc thù cần giữ nguyên khi chuyển ngôn ngữ

### Vòng đời và tài nguyên

Khi chuyển `Activity` hoặc `Fragment` từ Java sang Kotlin, vẫn phải giữ vòng đời view, `onStart`/`onStop`, hủy đăng ký listener và giải phóng tài nguyên đúng lúc. Tên ngôn ngữ không thay đổi quy tắc Android Runtime. Cần kiểm tra sau xoay màn hình, đưa ứng dụng xuống nền, tiến trình bị thu hồi và quay lại app.

### Quyền và API nền tảng

Các lớp Java dùng API permission cũ có thể tiếp tục hoạt động trong giai đoạn chuyển dần, nhưng khi sửa luồng xin quyền cần kiểm tra quy định phiên bản Android đang hỗ trợ. Một callback Java trả quyền từ chối phải được Kotlin xử lý như trạng thái nghiệp vụ có thể quan sát, không tự động xem là lỗi không thể phục hồi.

### Lưu trữ ngoại tuyến

Nếu mã Java sử dụng SQLite hoặc Room, Kotlin chỉ nên giao tiếp qua repository/DAO được thiết kế rõ. Với model và schema hiện tại, việc đổi `LegacyTask` thành Kotlin data class **không tự động migrate dữ liệu trên đĩa**. Mọi thay đổi cấu trúc bảng, cột, khóa hay quy tắc serialization phải có chiến lược migration và test nâng cấp từ phiên bản cũ.

### Tác vụ nền

WorkManager, alarm, notification và dịch vụ nền vẫn chịu chính sách Android độc lập với Java/Kotlin. Việc đổi worker từ Java sang Kotlin không bảo đảm chạy đúng giây, và đổi callback sang coroutine không làm công việc tự tồn tại qua process death. Phải phân biệt công việc thuộc **vòng đời màn hình** và công việc cần **hệ thống quản lý bền vững**.

### Build, thư viện và annotation processing

Khi dự án dùng Room, DI hoặc thư viện tạo mã, xem lại công cụ annotation processing được cấu hình trong từng module (`kapt`, `ksp` hay cơ chế dành cho Java), thay vì tự động thêm cả hai cho mọi nơi. Không mặc định chuyển một Java entity sang data class sẽ giữ nguyên constructor, getter, annotation, visibility và schema. Hãy build cả consumer Java lẫn Kotlin sau mỗi lần chỉnh API công khai.

## 9. Lộ trình chuyển dần mã Java cũ

Một cách tiếp cận ít rủi ro là **giữ hoạt động của phiên bản hiện tại**, dựng hợp đồng rõ tại điểm giao nhau rồi thay một luồng nhỏ mỗi lần.

| Giai đoạn | Việc làm | Sản phẩm và điều kiện chuyển tiếp |
|---|---|---|
| **1. Khảo sát** | Liệt kê class Java quan trọng, consumer, API public, nơi lưu dữ liệu và xử lý main/background | Sơ đồ Java call sites, danh sách hành vi cần bảo toàn |
| **2. Bảo vệ bằng test** | Viết test cho tải/lưu, dữ liệu `null`, ngoại tuyến, lỗi đọc, trường hợp người dùng rời màn hình | Test có thể tái hiện trên mã cũ |
| **3. Chuẩn hóa nullability** | Thêm annotation nơi đúng, kiểm tra dữ liệu không hợp lệ và ý nghĩa của `null` | Hợp đồng đọc được từ cả Java/Kotlin |
| **4. Tạo adapter Kotlin** | Viết model mới, chuyển đổi qua `LegacyTaskAdapter`; chưa thay kho lưu thực | Test Kotlin gọi implementation Java thành công |
| **5. Phơi API cho Java** | Thêm facade/chữ ký Java-friendly cần thiết, giữ consumer cũ | Test mã Java compile và chạy với API mới |
| **6. Chuyển một feature** | Thay luồng UI/logic nhỏ bằng Kotlin, giữ repository cũ dưới adapter | Ca nghiệp vụ cũ vẫn PASS; không chặn main thread |
| **7. Đối chiếu bản phát hành** | Kiểm thử offline, khôi phục, quyền, lỗi trên emulator và máy thật | Có bằng chứng không mất dữ liệu, không crash, không lùi chức năng |
| **8. Dọn phần thay thế** | Chỉ xóa API Java đã hết consumer; kiểm tra source/binary compatibility nếu có thư viện bên ngoài | Đồ thị phụ thuộc rõ, không còn đường gọi cũ không dùng |

Android Studio có thể hỗ trợ chuyển mã Java sang Kotlin, nhưng **kết quả chuyển tự động cần được review**: điều kiện null, đồng bộ hóa, scope, anonymous class/lambda, field Java, API reflection và những phương thức được gọi từ bên ngoài có thể đổi hành vi hoặc chữ ký. Với code quan trọng, ưu tiên refactor có test trước khi chuyển.

### Tiêu chí dừng hoặc hoãn migration

Không phải file Java nào cũng cần chuyển ngay. Giữ nguyên lớp cũ khi API đang ổn định, không có lợi ích rõ từ việc đổi ngôn ngữ, hoặc chưa có test bảo vệ đường lưu dữ liệu quan trọng. Tập trung chuyển nơi Kotlin giúp tăng độ an toàn kiểu, giảm mã lặp, nâng khả năng kiểm thử hoặc hỗ trợ tính năng mới. **Mục tiêu là hệ thống an toàn và dễ bảo trì**, không phải đạt tỷ lệ Kotlin tối đa.

## 10. Ma trận kiểm thử tương tác Java–Kotlin

| Mã | Điều kiện thử | Kết quả mong đợi | Tầng kiểm tra |
|---|---|---|---|
| **JI-01** | Kotlin gọi `LegacyTaskStore.findById` với ID có dữ liệu | Adapter trả đúng `Task`, đúng `id/title/completed` | Unit hoặc integration |
| **JI-02** | Java gọi `TaskApi.newTask(id, title)` | Java compile thành công; `completed == false` | Test nguồn Java |
| **JI-03** | Java dùng `TaskApi.save/load` | Không sai tên phương thức, kiểu dữ liệu, constructor hoặc getter | Test nguồn Java/integration |
| **JI-04** | `findById` trả `null` | Adapter trả `null`; giao diện hiển thị trạng thái “Không tìm thấy”, không crash | Unit/UI |
| **JI-05** | Java trả `null` trái hợp đồng `@NonNull` ở dữ liệu xấu | Lỗi được phát hiện/biến đổi có chủ đích ở ranh giới, không âm thầm lưu dữ liệu sai | Unit dữ liệu không hợp lệ |
| **JI-06** | Tạo và sửa Task khi tắt toàn bộ kết nối mạng | Ghi cục bộ thành công, mở lại vẫn đúng trạng thái, không cần API từ xa | Integration + thiết bị thật |
| **JI-07** | Kho lưu mất quyền truy cập hoặc báo lỗi đọc/ghi | Hiển thị lỗi phù hợp; không nhầm `null` với “không tìm thấy” | Unit/integration |
| **JI-08** | Tác vụ đang tải, người dùng xoay màn hình/đóng màn hình | Không cập nhật UI không còn hợp lệ; không rò rỉ Activity; xử lý hủy phù hợp | UI/instrumentation |
| **JI-09** | Nhiều lần gọi API liên ngôn ngữ từ UI | Không chặn main thread, phản hồi đúng thread, không phát sinh nhiều callback không cần thiết | Profiler/UI |
| **JI-10** | Đổi tên hoặc sửa chữ ký `TaskApi` trong Kotlin | Bản build consumer Java phát hiện tương thích hoặc lỗi trước phát hành | Build/integration |
| **JI-11** | Nâng cấp từ bản cũ có dữ liệu trên đĩa | Không mất dữ liệu; mọi migration schema cần thiết đã được kiểm chứng | Device upgrade test |
| **JI-12** | Tính năng mở rộng cần quyền hoặc tác vụ nền | Từ chối quyền/giới hạn nền được xử lý đúng trên thiết bị tương ứng | Thiết bị thật |

Khi dùng `FakeLegacyTaskStore` để test JI-01, cần thêm test với implementation database thực cho JI-06 và JI-11: fake không thể chứng minh dữ liệu bền vững hoặc migration schema chính xác. Java API test phải thực sự **được biên dịch bằng Java**; test chỉ viết bằng Kotlin có thể bỏ sót lỗi `@JvmStatic`, overload hoặc getter.

### Mẫu test Java cho API Kotlin

Đoạn sau chỉ kiểm tra **chữ ký Java-visible** và giá trị mặc định; có thể đặt trong Java unit test khi dự án đã cấu hình JUnit:

```java
import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertFalse;

import com.example.tasks.Task;
import com.example.tasks.TaskApi;
import org.junit.Test;

public class TaskApiJavaTest {
    @Test
    public void javaCanUseDefaultOverload() {
        Task task = TaskApi.newTask("T-200", "Chuẩn bị họp");

        assertEquals("T-200", task.getId());
        assertEquals("Chuẩn bị họp", task.getTitle());
        assertFalse(task.getCompleted());
    }
}
```

Test này không xác nhận database hay Android lifecycle; nó chỉ là một lát cắt cần thiết để kiểm tra giao diện Kotlin cung cấp cho mã Java.

### Ghi biên bản lỗi tương thích

Ghi rõ: phiên bản Android, phiên bản build, Java class/Kotlin class liên quan, câu lệnh đang gọi, input, expected, actual, stack trace đã loại dữ liệu riêng tư và bước tái hiện. Nếu lỗi chỉ xuất hiện sau nâng cấp app có dữ liệu cũ, **không xóa dữ liệu app rồi kết luận đã sửa**; phải thử nâng cấp từ trạng thái lưu trữ đại diện.

## 11. Lỗi phổ biến và cách sửa

| Hiện tượng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| `NullPointerException` tại `legacyUser.name.length` | Java method thiếu annotation hoặc vi phạm hợp đồng non-null | Thêm nullability, kiểm tra ở adapter, test case `null` |
| Java không tìm thấy `TaskApi.newTask(String, String)` | Kotlin default argument không tự tạo overload Java | Dùng `@JvmOverloads` hoặc overload tường minh; build lại consumer Java |
| Java phải gọi `TaskApi.INSTANCE` | `object` Kotlin không phơi static method như mong đợi | Dùng `@JvmStatic` ở API cần thiết |
| Java không gọi `task.title` được | `val` thường sinh getter, không phơi public field | Dùng `getTitle()`; chỉ cân nhắc `@JvmField` nếu hợp đồng yêu cầu |
| Java không bắt buộc xử lý `IOException` từ Kotlin | Chữ ký Java không có `throws` tương ứng | Xem xét `@Throws(IOException::class)` khi đúng ngữ nghĩa API |
| Java không gọi `suspend fun` như callback thường | Suspend có chữ ký JVM riêng | Cung cấp Java-friendly async facade và hợp đồng về thread/lifecycle |
| UI đứng khi lưu công việc | Java store đồng bộ bị gọi trên main thread | Chạy I/O trên dispatcher/executor thích hợp; không dùng `runBlocking` UI |
| Mã mới sửa dữ liệu danh sách mà UI cũ thay đổi bất ngờ | Java/Kotlin cùng giữ tham chiếu collection mutable | Xác định owner, tạo snapshot và quy định quyền sửa |
| Đổi tên Kotlin property làm Java compile lỗi | Getter JVM hoặc API public thay đổi | Review chữ ký Java-visible; thêm lớp tương thích nếu cần |
| Dữ liệu mất sau chuyển Java entity thành Kotlin model | Đã thay schema/serialization nhưng thiếu migration | Kiểm tra schema, khóa, dữ liệu thật từ bản cũ và test upgrade |
| Android build lỗi sau thêm Kotlin | Plugin/target JVM, source set, annotation processing hoặc dependency module không đồng bộ | Xác minh cấu hình tương thích toàn module, kiểm tra log lỗi gốc |
| Background callback cập nhật Activity đã đóng | Scope và lifecycle không đúng; giữ tham chiếu Activity | Hủy callback/công việc theo lifecycle, chỉ dùng worker hệ thống cho tác vụ bền vững |

## 12. Bài tập thực hành có thể tự kiểm chứng

**Đề bài:** Bạn tiếp nhận một ứng dụng Android Java cũ, có `LegacyTaskStore` với hai phương thức `findById` và `save` như ví dụ ở mục 3. Cần viết một lớp Kotlin hiển thị danh sách công việc, nhưng màn hình Java cũ vẫn phải tạo và lưu được công việc qua API Kotlin. Dữ liệu phải không mất khi ngắt mạng và mở lại ứng dụng.

Hãy thực hiện:

1. Chỉ rõ `LegacyTask`, `LegacyTaskStore`, `Task`, `LegacyTaskAdapter` và `TaskApi` thuộc vùng trách nhiệm nào. Vẽ chiều phụ thuộc, tránh để UI mới truy cập trực tiếp DAO/SQLite.
2. Viết `Task` Kotlin và adapter chuyển đổi hai chiều. Định nghĩa ý nghĩa `null` từ `findById` và cách báo lỗi thật của storage.
3. Tạo một phương thức Java-visible có giá trị mặc định `completed = false`, rồi viết **một test bằng Java** gọi phương thức đó.
4. Chuyển thao tác đọc/ghi kho cục bộ ra khỏi main thread; chỉ rõ callback hoặc lifecycle scope bị hủy ở thời điểm nào.
5. Chạy ca kiểm thử dữ liệu đã lưu khi offline, mở lại ứng dụng và nâng cấp từ phiên bản cũ có dữ liệu. Nếu chưa có máy thật, đánh dấu thử nghiệm trên thiết bị thật là **chưa thực hiện**, không coi emulator là đủ.
6. Viết một đoạn giải thích: nếu ngày mai thêm iOS bằng SDK gốc hoặc Flutter/React Native, phần **quy tắc nghiệp vụ/hợp đồng** có thể giữ tương đồng ở đâu và implementation Java Android nào vẫn đặc thù nền tảng.

### Bảng kiểm nộp bài

- [ ] Có ít nhất một lời gọi **Kotlin → Java** và một lời gọi **Java → Kotlin** được biên dịch thành công.
- [ ] Giá trị nullable và non-null được mô tả rõ tại ranh giới; không dựa hoàn toàn vào platform type.
- [ ] Java gọi được API Kotlin mà không cần biết `Continuation` hoặc cú pháp default argument Kotlin.
- [ ] Dữ liệu `Task` sau lưu có thể đọc lại chính xác; lỗi đọc/ghi không bị giả làm “không tìm thấy”.
- [ ] Tất cả I/O nặng chạy ngoài main thread; callback UI tôn trọng vòng đời.
- [ ] Có test bằng Java kiểm tra API được phơi ra từ Kotlin và test tích hợp với store thật.
- [ ] Có kiểm tra trên bản nâng cấp chứa dữ liệu cũ; không tự ý đổi schema chưa có migration.
- [ ] Kết luận phạm vi test Android/iOS, SDK gốc hoặc đa nền tảng được ghi trung thực.

### Tự đối chiếu

1. Vì sao `String!` từ Java không bảo đảm an toàn null như `String` Kotlin? Có nên giữ kiểu này lan khắp feature mới không?
2. Tại sao `@JvmStatic` và `@JvmOverloads` có ý nghĩa với Java caller, nhưng không cần áp dụng tùy tiện cho mọi hàm Kotlin?
3. Vì sao đổi Java class sang Kotlin data class chưa đủ để bảo đảm dữ liệu Room/SQLite cũ vẫn đọc được?
4. Nếu Java `LegacyTaskStore` có phương thức blocking, đặt `suspend` ở method gọi phía trên đã chắc chắn tránh chặn main thread chưa? Cần xử lý thêm điều gì?
5. Nếu `TaskApi` thay chữ ký trả về và Java consumer vẫn đang dùng phiên bản cũ, bạn kiểm tra tương thích nguồn và nhị phân bằng cách nào?

**Kết quả cuối:** một ranh giới Java–Kotlin rõ nghĩa giúp ứng dụng Android nâng cấp từng phần, không ép di trú toàn bộ một lúc. Giá trị của interoperability nằm ở **hợp đồng kiểu dữ liệu rõ, API ổn định cho caller, xử lý bất đồng bộ đúng vòng đời và kiểm thử dữ liệu cũ**. Những yêu cầu về lưu trữ ngoại tuyến, quyền, tác vụ nền và phát hành Android/iOS vẫn cần được kiểm chứng bằng hành vi thực tế của ứng dụng.
