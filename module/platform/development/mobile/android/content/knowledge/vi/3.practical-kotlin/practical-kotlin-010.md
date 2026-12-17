# Đọc mã Java hiện có để chuyển đổi từng phần sang Kotlin

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Đọc một lớp Java trong ứng dụng Android để tìm **đầu vào, đầu ra, tác dụng phụ, phụ thuộc, quy tắc lỗi và luồng thực thi** trước khi sửa mã.
2. Chọn ranh giới chuyển đổi nhỏ, giữ ứng dụng chạy khi mã Java và Kotlin cùng tồn tại.
3. Chuyển một lớp Java sang Kotlin mà vẫn duy trì hành vi, tên API và dữ liệu lưu trữ mà mã cũ đang sử dụng.
4. Nhận diện khác biệt quan trọng về `null`, getter/setter, `static`, callback, ngoại lệ, generic, thread và tương thích từ phía Java.
5. Lập kế hoạch từng bước cho ứng dụng Android dùng Activity/XML hiện có, sau đó tiến dần tới ViewModel, Compose, Room và WorkManager.

**Bối cảnh:** ứng dụng học Android có những màn hình Java/XML, một lớp lưu tiến độ bằng `SharedPreferences` và một repository Java tải bài học. Nhóm muốn viết tính năng mới bằng Kotlin và Jetpack Compose, nhưng vẫn phải đọc được tiến độ cũ, hỗ trợ người học ngoại tuyến và phát hành ổn định. Đây là bài tập **đọc hiểu mã nguồn và chuyển đổi có kiểm soát**; chuyển hẳn kiến trúc sang Compose, Room hoặc WorkManager sẽ là những thay đổi tiếp theo, có yêu cầu riêng.

---

## 1. Vì sao cần đọc Java trước khi chuyển?

Android hỗ trợ mã Java và Kotlin trong cùng một ứng dụng. Lớp Kotlin biên dịch ra mã chạy trên JVM/Android, nên một lớp Java có thể gọi lớp Kotlin và ngược lại. Nhờ đó, không cần chuyển toàn bộ dự án trong một lần.

Tuy nhiên, việc đổi cú pháp chưa bảo đảm giữ nguyên hành vi. Chẳng hạn:

- `@Nullable String` bên Java thường tương ứng `String?` ở Kotlin; dùng `String` sẽ từ chối giá trị `null`.
- Một getter Java có thể che giấu thao tác đọc cơ sở dữ liệu; khi đổi thành property, **tác dụng phụ vẫn tồn tại**, dù cú pháp trông giống đọc biến.
- Đổi từ callback sang `suspend fun` có thể thay đổi thời điểm trả kết quả, cách bắt lỗi và khả năng gọi từ Java.
- Đổi một POJO Java thành `data class` có thể thay đổi `equals()`, `hashCode()` và cách so sánh đối tượng.
- Đổi vị trí lưu dữ liệu hoặc khóa `SharedPreferences` có thể làm ứng dụng tưởng tiến độ của người dùng đã mất.

**Nguyên tắc:** trong lượt chuyển đầu tiên, giữ nguyên giao diện bên ngoài và hành vi quan sát được; chỉ làm mới thiết kế sau khi đã kiểm chứng phiên bản Kotlin hoạt động tương đương.

### 1.1. Bản đồ đọc nhanh cú pháp Java

| Khi đọc Java, gặp... | Cần hiểu | Tương ứng thường gặp ở Kotlin |
|---|---|---|
| `public final class A` | Lớp công khai, không cho kế thừa | `class A` (mặc định `public` và `final`) |
| `extends Base` / `implements I` | Kế thừa lớp / triển khai interface | `: Base(), I` |
| `private final int count` | Thuộc tính không gán lại sau khi khởi tạo | `private val count: Int` |
| `private int count` | Thuộc tính có thể gán lại | `private var count: Int` |
| `@Nullable String` | Có thể trả/nhận `null` | `String?` |
| `@NonNull String` | Theo hợp đồng là không `null` | `String` |
| `void save(...)` | Không trả giá trị hữu ích | `fun save(...)` (trả về `Unit`) |
| `String getTitle()` | Hàm getter công khai | `val title: String` sinh `getTitle()` cho Java |
| `static` | Thành viên thuộc lớp, không cần đối tượng | `companion object` / `object` / top-level |
| `new Handler(...)` | Tạo đối tượng | `Handler(...)` |
| `try { ... } catch (...)` | Đường lỗi cần được giữ nguyên | `try/catch`; Kotlin không buộc khai báo checked exception |
| `Executor.execute(...)` | Công việc chạy trên executor được cung cấp | Giữ `executor.execute { ... }` trước khi đổi mô hình bất đồng bộ |

Bảng chỉ giúp **định vị ý nghĩa**. Chưa nên dịch máy móc từng dòng: cần kiểm tra lớp đó được gọi từ đâu và có gì phải giữ.

---

## 2. Cách đọc một lớp Java theo luồng chạy

Khi nhận một file `.java` lạ, hãy đọc theo thứ tự sau.

### 2.1. Xác định ranh giới và người gọi

- **`package` và tên lớp** cho biết tên đầy đủ, ví dụ `com.example.learning.data.LessonProgressStore`. Tên này có thể được gọi trong Java khác, Kotlin, reflection hoặc cấu hình Android.
- **Constructor** cho biết lớp cần những phụ thuộc nào và tạo tài nguyên gì.
- **Phương thức `public` hoặc `protected`** là các điểm mà phần khác của ứng dụng có thể đang dựa vào.
- **Annotation** như `@Nullable`, `@NonNull`, `@WorkerThread`, `@MainThread`, annotation của Room hoặc JSON serializer cung cấp thêm hợp đồng.
- **Lời gọi vào lớp** mới cho thấy tính năng thật sự. Cần lần từ màn hình/worker vào repository rồi xuống lưu trữ, thay vì chỉ đọc một file độc lập.

Một sơ đồ thường gặp trong ứng dụng học tập:

~~~mermaid
flowchart TD
    UI[Activity Java / màn hình XML] --> VM[ViewModel hoặc presenter]
    VM --> Repo[LessonRepository Java]
    Repo --> Pref[LessonProgressStore Java]
    Repo --> Dao[DAO / dữ liệu cục bộ]
    VM --> Job[WorkManager đồng bộ khi có mạng]
    Job --> API[Máy chủ]
    Pref --> Disk[(SharedPreferences)]
~~~

Đây là sơ đồ minh họa các thành phần **có thể** có trong dự án, không mặc định mọi ứng dụng đều đã dùng ViewModel hoặc WorkManager.

### 2.2. Lập một “phiếu đọc mã”

Trước khi chuyển, ghi lại tối thiểu:

| Câu hỏi | Ví dụ cần ghi nhận |
|---|---|
| Ai tạo lớp, sống bao lâu? | Activity tạo lúc `onCreate()` hay repository singleton sống lâu? |
| Đầu vào và đầu ra nào có thể `null`? | `findById(id)` trả về `null` khi không tìm thấy? |
| Có tác dụng phụ không? | Ghi `SharedPreferences`, ghi Room, gọi API, phát event? |
| Đang chạy ở thread nào? | Hàm đồng bộ, executor I/O, callback trên main thread? |
| Lỗi được xử lý ra sao? | Ném `IllegalArgumentException`, gọi `onError()` hay trả giá trị mặc định? |
| Trạng thái và khóa dữ liệu nào phải giữ? | Tên preferences, khóa `page_<id>`, đơn vị thời gian, định dạng JSON? |
| Ai đang gọi API công khai? | Java caller, Kotlin caller, test, framework Android, phản chiếu (reflection)? |

Các câu trả lời trở thành **tiêu chí đối chiếu trước/sau**, đặc biệt quan trọng với ứng dụng cần tiếp tục đọc dữ liệu ngoại tuyến của phiên bản cũ.

---

## 3. Ví dụ xuyên suốt: đọc một lớp Java lưu tiến độ bài học

Giả sử ứng dụng đang dùng lớp sau. Để minh họa rõ hợp đồng, lớp khai báo `@NonNull` tại những tham số phải có giá trị.

**`LessonProgressStore.java` — mã hiện có:**

~~~java
package com.example.learning.data;

import android.content.Context;
import android.content.SharedPreferences;
import androidx.annotation.NonNull;

public final class LessonProgressStore {
    private static final String PREF_NAME = "lesson_progress";
    private final SharedPreferences preferences;

    public LessonProgressStore(@NonNull Context context) {
        preferences = context.getApplicationContext()
                .getSharedPreferences(PREF_NAME, Context.MODE_PRIVATE);
    }

    public int readPage(@NonNull String lessonId) {
        return preferences.getInt("page_" + lessonId, 0);
    }

    public void savePage(@NonNull String lessonId, int page) {
        if (page < 0) {
            throw new IllegalArgumentException("page must be >= 0");
        }

        preferences.edit()
                .putInt("page_" + lessonId, page)
                .apply();
    }
}
~~~

### 3.1. Đọc từng thành phần trước khi sửa

1. `public final class`: lớp được các phần khác gọi, không cho kế thừa; không có yêu cầu đa hình.
2. `private static final PREF_NAME`: hằng tên vùng dữ liệu. **Đổi chuỗi này sẽ đổi nơi đọc dữ liệu cũ.**
3. `getApplicationContext()`: dùng context cấp ứng dụng, tránh giữ Activity sau khi màn hình bị hủy.
4. `readPage(...)`: đọc kiểu `int` theo khóa `"page_" + lessonId`, trả `0` nếu chưa lưu.
5. `savePage(...)`: từ chối trang âm bằng `IllegalArgumentException` có thông điệp xác định.
6. `apply()`: cập nhật trạng thái `SharedPreferences` trong bộ nhớ ngay và ghi xuống đĩa bất đồng bộ. Không tự đổi thành `commit()` vì cách thực thi và kết quả trả về khác nhau.
7. Không có executor, coroutine hay thread riêng. Gọi các phương thức ở đâu và bao lâu là trách nhiệm của bên gọi.

Những quan sát cần giữ sau khi chuyển:

| Trường hợp | Kết quả Java hiện có |
|---|---|
| Chưa có khóa cho bài `kotlin-01` | `readPage("kotlin-01")` trả `0` |
| `savePage("kotlin-01", 7)` rồi đọc lại | Trả `7` |
| `savePage("kotlin-01", -1)` | Ném `IllegalArgumentException` với thông điệp `page must be >= 0` |
| Đã lưu từ phiên bản ứng dụng trước | Vẫn tìm đúng preference `lesson_progress` và khóa `page_kotlin-01` |
| Java caller đang tạo lớp | `new LessonProgressStore(context)` vẫn phải biên dịch |

### 3.2. Chọn lát cắt chuyển đổi đầu tiên

Lớp này tương đối phù hợp để chuyển trước vì:

- Phụ thuộc rõ ràng vào `Context` và `SharedPreferences`.
- Không có ràng buộc vòng đời Activity/Fragment hay chuỗi callback phức tạp.
- Giao diện công khai nhỏ: một constructor, hai phương thức.
- Có thể kiểm tra hành vi bằng các tình huống đầu vào/đầu ra cụ thể.

Trong một dự án thật, cần xác định **toàn bộ nơi gọi** trước khi sửa, kể cả code Java ngoài module, tests và lời gọi thông qua reflection. Không nên chọn lớp “trông ngắn” nhưng đang là giao diện công khai chưa được thống kê.

---

## 4. Chuyển sang Kotlin và giữ nguyên hợp đồng

**`LessonProgressStore.kt` — bản chuyển đổi tương đương ở mức API đang dùng:**

~~~kotlin
package com.example.learning.data

import android.content.Context
import android.content.SharedPreferences

class LessonProgressStore(context: Context) {
    private val preferences: SharedPreferences =
        context.applicationContext.getSharedPreferences(
            PREF_NAME,
            Context.MODE_PRIVATE
        )

    fun readPage(lessonId: String): Int =
        preferences.getInt("page_$lessonId", 0)

    fun savePage(lessonId: String, page: Int) {
        require(page >= 0) { "page must be >= 0" }

        preferences.edit()
            .putInt("page_$lessonId", page)
            .apply()
    }

    private companion object {
        const val PREF_NAME = "lesson_progress"
    }
}
~~~

### 4.1. Đối chiếu thay đổi

| Java | Kotlin | Điều cần xác minh |
|---|---|---|
| `public final class` | `class` | Kotlin mặc định `public`, `final`; không thêm `data class` |
| Constructor có `@NonNull Context` | `context: Context` | Bên Java không truyền `null` theo hợp đồng |
| `private final SharedPreferences` | `private val preferences` | Chỉ gán khi khởi tạo, không đổi điểm lưu trữ |
| `private static final String` | `private const val` trong companion | Giá trị `lesson_progress` giữ nguyên |
| `"page_" + lessonId` | `"page_$lessonId"` | Khóa lưu trữ giống nhau |
| `int readPage(...)` | `fun readPage(...): Int` | Java vẫn thấy kiểu `int` và tên phương thức |
| `if (page < 0) throw ...` | `require(page >= 0) { ... }` | Cùng loại exception và thông điệp |
| `SharedPreferences.Editor.apply()` | `apply()` | Không đổi hành vi ghi |

Một nơi gọi Java hiện tại có thể tiếp tục dùng:

~~~java
LessonProgressStore store = new LessonProgressStore(context);
store.savePage("kotlin-01", 7);
int page = store.readPage("kotlin-01");
~~~

Một nơi gọi Kotlin có thể dùng:

~~~kotlin
val store = LessonProgressStore(context)
store.savePage("kotlin-01", 7)
val page = store.readPage("kotlin-01")
~~~

**Cần phân biệt tương thích nguồn và tương thích nhị phân:** giữ tên lớp/constructor/method khiến code nguồn Java vẫn gọi được nếu biên dịch lại, nhưng Kotlin compiler có thể tạo chi tiết bytecode/annotation khác. Nếu lớp nằm trong thư viện có client nhị phân đã phát hành mà không biên dịch lại, cần kiểm tra public JVM signatures và binary compatibility riêng. Khi chỉ biên dịch lại toàn bộ APK cùng nhau, kiểm tra Java callers và hành vi ứng dụng thường là trọng tâm.

### 4.2. Vì sao chưa đổi SharedPreferences sang Room ngay?

Nhu cầu dài hạn của module là lưu trữ bằng Room, đồng bộ khi mất mạng và xử lý tác vụ nền bằng WorkManager. Nhưng ở bước **Java → Kotlin**, nếu đồng thời đổi nơi lưu dữ liệu thì khi tiến độ không còn đọc được sẽ rất khó xác định nguyên nhân đến từ cú pháp, API hay di chuyển dữ liệu.

Trình tự an toàn hơn:

1. Đổi lớp lưu tiến độ Java thành Kotlin nhưng **giữ nguyên khóa và cách đọc/ghi**.
2. Đối chiếu dữ liệu tạo bởi phiên bản Java với dữ liệu đọc bởi phiên bản Kotlin.
3. Khi bước chuyển cú pháp đã được kiểm chứng, thiết kế thay thế bằng Room (nếu phù hợp) cùng chiến lược chuyển dữ liệu cũ; kiểm tra các bản ghi còn đủ.
4. Tiếp đó dùng WorkManager cho đồng bộ theo điều kiện mạng, thiết kế retry và tránh gửi trùng. Đây là bước thay đổi hành vi độc lập.

---

## 5. Đọc Java bất đồng bộ: đừng đánh mất hợp đồng về thread

Nhiều dự án Java dùng `Executor` + `Handler` để gọi repository trên thread I/O rồi báo kết quả về main thread. Chuyển đổi phải đọc được **cả đường thành công lẫn đường lỗi**.

### 5.1. Đoạn Java cần phân tích

Giả sử `LessonDao` là một API Java đã có phương thức blocking `findById(String)`, trả về `Lesson` hoặc `null`. Các lớp `Lesson` và `LessonDao` được giữ nguyên trong lượt chuyển này.

~~~java
public final class LessonReader {
    public interface Callback {
        void onLoaded(@Nullable Lesson lesson);
        void onError(@NonNull Exception error);
    }

    private final LessonDao dao;
    private final Executor diskExecutor;
    private final Handler mainHandler = new Handler(Looper.getMainLooper());

    public LessonReader(@NonNull LessonDao dao,
                        @NonNull Executor diskExecutor) {
        this.dao = dao;
        this.diskExecutor = diskExecutor;
    }

    public void load(@NonNull String id, @NonNull Callback callback) {
        diskExecutor.execute(() -> {
            try {
                Lesson lesson = dao.findById(id);
                mainHandler.post(() -> callback.onLoaded(lesson));
            } catch (Exception error) {
                mainHandler.post(() -> callback.onError(error));
            }
        });
    }
}
~~~

Các import Java tương ứng gồm `android.os.Handler`, `android.os.Looper`, `java.util.concurrent.Executor` và `androidx.annotation.Nullable`/`NonNull`. Từ đoạn mã, suy ra:

- `load` lập lịch công việc rồi trả về, **không trả trực tiếp bài học**.
- `dao.findById` chạy trên `diskExecutor` đã được truyền vào, không chạy trong callback UI.
- `onLoaded` nhận `Lesson?` vì không tìm thấy có thể trả `null`.
- `onLoaded` và `onError` được đăng để chạy ở **main looper**.
- `Exception` được bắt từ công việc trong `try`; mã không bắt mọi `Throwable`.
- Callback vẫn có thể được gọi sau khi màn hình tạo yêu cầu đã bị hủy. Đây là rủi ro vòng đời vốn có cần giải quyết ở một thay đổi thiết kế khác.
- Nếu `execute` từ chối tác vụ trước khi chạy (ví dụ `RejectedExecutionException`), đoạn mã hiện tại không chuyển lỗi đó qua `onError`; không tự âm thầm thay hợp đồng ở lượt chuyển cú pháp.

### 5.2. Bản Kotlin giữ callback và executor

~~~kotlin
import android.os.Handler
import android.os.Looper
import java.util.concurrent.Executor

class LessonReader(
    private val dao: LessonDao,
    private val diskExecutor: Executor
) {
    interface Callback {
        fun onLoaded(lesson: Lesson?)
        fun onError(error: Exception)
    }

    private val mainHandler = Handler(Looper.getMainLooper())

    fun load(id: String, callback: Callback) {
        diskExecutor.execute {
            try {
                val lesson: Lesson? = dao.findById(id)
                mainHandler.post { callback.onLoaded(lesson) }
            } catch (error: Exception) {
                mainHandler.post { callback.onError(error) }
            }
        }
    }
}
~~~

Đây là chuyển đổi có giới hạn: tên lớp, phương thức, interface callback, kiểu null và chỗ chuyển thread vẫn tương ứng. Cú pháp lambda của Kotlin thay Java lambda và SAM `Runnable`, nhưng luồng công việc chính không đổi.

Lớp `LessonDao` Java không có annotation nullability có thể hiển thị kiểu nền tảng (`Lesson!`) trong Kotlin. Khai báo biến rõ `Lesson?` thể hiện hợp đồng đang được minh họa; ở dự án thật phải đối chiếu implementation, schema Room nếu có và các trường hợp không tìm thấy.

### 5.3. Khi nào mới dùng coroutine?

Nếu sau đó muốn tích hợp repository với ViewModel và `StateFlow`, có thể thiết kế một API mới như:

~~~kotlin
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext

class SuspendingLessonReader(private val dao: LessonDao) {
    suspend fun load(id: String): Lesson? =
        withContext(Dispatchers.IO) {
            dao.findById(id)
        }
}
~~~

Đoạn này **không thay thế tương đương ngay** cho `LessonReader.load(id, callback)`:

| Callback cũ | API suspend mới |
|---|---|
| Có hai callback kết quả và lỗi | Trả `Lesson?` hoặc ném exception tới coroutine caller |
| Chủ động `post` về main looper | Kết quả trở lại context của coroutine gọi |
| Java caller dùng interface `Callback` | Java không gọi `suspend fun` như một phương thức Java thông thường |
| Executor do bên ngoài cấp | Ví dụ dùng `Dispatchers.IO`; có thể đổi điều kiện lập lịch |
| Không có hủy tác vụ theo vòng đời trong ví dụ | Coroutine có cơ chế cancellation nếu caller dùng scope phù hợp |

Muốn chuyển thật, cần thiết kế adapter cho Java callers, xác định luồng bắt lỗi và kiểm tra cancellation khi Activity/Fragment biến mất. Với Room hỗ trợ DAO `suspend`, không nên tự động bao bọc mọi DAO bằng `withContext(Dispatchers.IO)` khi không có nhu cầu; trước tiên hiểu API đang dùng.

---

## 6. Những bẫy tương thích Java ↔ Kotlin

### 6.1. Nullability và platform types

Java không ép nullability như Kotlin nếu mã không có annotation. Một method Java khai báo `String findTitle()` nhưng không có `@NonNull` hoặc `@Nullable` có thể được Kotlin nhìn thấy dưới dạng `String!` (platform type). Dấu `!` mô tả rằng Kotlin không biết chắc nó có `null` hay không.

~~~java
@Nullable String findTitle(String lessonId);
~~~

Có thể dùng phía Kotlin:

~~~kotlin
val title: String? = legacyRepository.findTitle("kotlin-01")
val displayTitle = title ?: "Chưa có tiêu đề"
~~~

Đừng sử dụng `!!` như một cách chuyển đổi hàng loạt. Nó có thể gây crash nếu dữ liệu thực tế `null`. Hãy đọc annotation, dữ liệu trả về, đường xử lý lỗi và viết kiểu `String` hoặc `String?` theo hợp đồng.

**Khác biệt có chủ ý:** chuyển tham số Java chưa khai báo `@NonNull` sang `String` trong Kotlin có thể khiến Java caller truyền `null` bị lỗi kiểm tra runtime sớm hơn. Muốn coi là tương đương, cần chắc chắn không caller hợp lệ nào dựa vào việc truyền `null`.

### 6.2. Thuộc tính, getter/setter và Java callers

~~~java
public final class Course {
    private final String name;

    public Course(String name) {
        this.name = name;
    }

    public String getName() {
        return name;
    }
}
~~~

Có thể chuyển thành:

~~~kotlin
class Course(val name: String)
~~~

Bên Java vẫn dùng `course.getName()`; bên Kotlin gọi `course.name`. Nếu dùng `var name` thì có thêm setter Java `setName(...)`. Tuy nhiên, khi Java cũ có getter thực hiện công việc phức tạp hoặc ném exception, cần giữ logic đó thay vì coi property như một biến thuần.

**Không tự đổi thành `data class Course(...)`** nếu lớp Java trước đó so sánh đối tượng theo danh tính. `data class` tự sinh so sánh theo giá trị, `copy` và `componentN`, có thể ảnh hưởng collection, cache hoặc logic nhận dạng.

### 6.3. `static`, overload, checked exception

Ví dụ Java khác đang gọi `PageRules.clamp(page)`:

~~~kotlin
object PageRules {
    @JvmStatic
    fun clamp(page: Int): Int = page.coerceAtLeast(0)
}
~~~

`@JvmStatic` cho phép Java tiếp tục gọi dạng `PageRules.clamp(page)`. Nếu không có annotation này, Java thường cần truy cập `PageRules.INSTANCE.clamp(page)`. Khi thay một Java utility class, cần kiểm tra toàn bộ chữ ký và cách gọi từ Java trước khi đổi thành `object` hoặc top-level function.

Các chi tiết tương tự:

- **Default arguments:** `fun read(id: String, fallback: Int = 0)` tiện cho Kotlin, nhưng Java không tự nhìn thấy overload chỉ có `id`. Cân nhắc overload tường minh hoặc `@JvmOverloads` khi thực sự cần.
- **`@JvmField`:** dùng khi cần cung cấp trường JVM trực tiếp thay vì accessor, theo hợp đồng cũ; không thêm bừa cho mọi property.
- **`@Throws(IOException::class)`:** có ích khi một Kotlin function cần công bố checked exception cho Java callers. Kotlin tự nó không bắt buộc `throws` hoặc `catch` checked exception như Java.
- **`open`:** Kotlin class và method là `final` mặc định. Nếu Java subclass trước đây kế thừa/override một phương thức, phải kiểm tra việc thêm `open`.
- **Top-level functions:** Java thường truy cập qua lớp sinh ra như `UtilsKt` hoặc tên chỉ định bằng `@file:JvmName`, nên có thể thay đổi API nếu chuyển static method lên top-level.
- **Cấu hình thư viện:** Room, serializer, dependency injection, test mock có thể dùng annotation processing hoặc code generation. Cần cấu hình Kotlin compiler plugin/KSP/KAPT phù hợp với phiên bản dự án; đổi file từ Java sang Kotlin không tự bảo đảm generated code hoạt động.

### 6.4. So sánh và collections

Java `a == b` với object so sánh **tham chiếu**, còn Kotlin `a == b` gọi so sánh theo giá trị (`equals`) khi đối tượng khác `null`. Kotlin `a === b` mới là so sánh tham chiếu. Chuyển đoạn Java dùng `==` để nhận biết cùng instance thành Kotlin `==` có thể đổi hành vi.

Về collections:

- Kotlin `List<T>` là giao diện **chỉ đọc** từ phía Kotlin, nhưng không đảm bảo collection bên dưới là bất biến.
- Java có thể truyền danh sách có thể sửa vào Kotlin; đừng mặc định mọi `List` đều an toàn khi dùng đa luồng.
- Java collection không ghi rõ nullability của phần tử có thể yêu cầu xác minh thêm trước khi ánh xạ thành `List<Lesson>` hay `List<Lesson?>`.
- Với các lớp dùng reflection hoặc JSON/Room mapping, sự thay đổi constructor, tên field, getter, annotation có thể ảnh hưởng dữ liệu được đọc dù code vẫn biên dịch.

### 6.5. Thread, vòng đời và trạng thái

Việc xóa `Executor` hoặc `Handler` khỏi mã Java mà không hiểu vì sao nó tồn tại có thể gây treo UI, gọi cập nhật UI sai thread hoặc thay đổi thứ tự callback. Cũng tương tự, đổi `synchronized`/`volatile` sang property Kotlin thông thường có thể làm mất bảo đảm đồng bộ. Cần giữ khóa, atomic operations hoặc cơ chế điều phối tương ứng.

Trên Android, không giữ tham chiếu Activity sống quá lâu chỉ vì coroutine callback hoặc repository được viết lại bằng Kotlin. Khi thiết kế lại luồng dữ liệu, ViewModel và `viewModelScope` có thể phù hợp với tác vụ gắn với màn hình; WorkManager phù hợp với công việc cần hoàn tất đáng tin cậy sau khi ứng dụng rời foreground. Hai cơ chế phục vụ thời gian sống khác nhau.

---

## 7. Chuyển Android Activity mà chưa đổi giao diện sang Compose

Một lượt chuyển nhỏ khác là đổi **lớp Activity Java sang Kotlin** nhưng giữ layout XML đang chạy. Ví dụ:

**Java hiện có:**

~~~java
import android.os.Bundle;
import androidx.annotation.Nullable;
import androidx.appcompat.app.AppCompatActivity;

public class LessonActivity extends AppCompatActivity {
    @Override
    protected void onCreate(@Nullable Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        setContentView(R.layout.activity_lesson);
    }
}
~~~

**Kotlin chuyển cú pháp:**

~~~kotlin
import android.os.Bundle
import androidx.appcompat.app.AppCompatActivity

class LessonActivity : AppCompatActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContentView(R.layout.activity_lesson)
    }
}
~~~

Các điểm cần đối chiếu:

1. Vẫn dùng lớp tên `LessonActivity` trong cùng package nên khai báo component tương ứng ở `AndroidManifest.xml` có thể giữ nguyên.
2. `onCreate(savedInstanceState: Bundle?)` phản ánh bundle có thể `null`.
3. Vẫn gọi `super.onCreate` và `setContentView` với cùng resource ID, nên chưa cần viết lại giao diện.
4. Kotlin class mặc định `final`. Nếu có lớp khác cần kế thừa `LessonActivity`, phải kiểm tra hợp đồng kế thừa và khai báo `open` khi cần.
5. Những tương tác vòng đời như đăng ký receiver, lắng nghe callback, giải phóng tài nguyên vẫn cần được đối chiếu theo `onStart`/`onStop`, `onResume`/`onPause`, v.v.

Khi bước này ổn định, có thể đưa Compose vào từng vùng UI với một chiến lược riêng. **Chuyển Java sang Kotlin** và **chuyển Views/XML sang Compose** là hai trục thay đổi khác nhau, dù thường nằm trên cùng lộ trình hiện đại hóa.

---

## 8. Quy trình áp dụng theo từng lượt nhỏ

~~~mermaid
flowchart TD
    A[Đọc Java + tìm callers] --> B[Ghi hợp đồng đầu vào / đầu ra / side effect]
    B --> C[Chọn một lớp hoặc một lát cắt nhỏ]
    C --> D[Chuyển sang Kotlin, giữ API và hành vi]
    D --> E[Biên dịch Java + Kotlin, kiểm tra call sites]
    E --> F{Hành vi tương đương?}
    F -->|Không| G[Sửa lệch so với hợp đồng]
    G --> E
    F -->|Có| H[Đưa thay đổi vào nhánh ổn định]
    H --> I[Chọn lát cắt kế tiếp]
~~~

### 8.1. Trước chuyển đổi

1. Xác nhận dự án đã cấu hình Kotlin Android plugin và có thể biên dịch mã `.kt` cùng `.java`. Đừng sao chép một cấu hình Gradle hoặc phiên bản plugin chưa đối chiếu với dự án.
2. Tìm **call sites** và các API cần giữ: constructor, method, field, tên class trong Manifest, reflection, serialization.
3. Ghi lại hành vi cơ bản: giá trị mặc định, điều kiện lỗi, định dạng dữ liệu, thread callback, dữ liệu ngoại tuyến và trạng thái khi process bị hủy.
4. Chọn một lớp có phụ thuộc rõ, không đổi giao diện và kiến trúc trong cùng commit/lượt chuyển.
5. Chụp lại ví dụ đầu vào/đầu ra có ý nghĩa và mức kiểm tra đang tồn tại. Với dữ liệu thật, dùng môi trường kiểm thử phù hợp, không đưa dữ liệu cá nhân vào test mẫu.

### 8.2. Trong khi chuyển

- Có thể dùng chức năng **Convert Java File to Kotlin File** của Android Studio làm điểm khởi đầu, nhưng phải đọc lại kiểu `?`, `!!`, `lateinit`, những property sinh ra và vòng đời callback.
- Giữ nguyên `package`, tên lớp và phương thức công khai nếu Java callers vẫn cần chúng.
- Kiểm tra công cụ tự chuyển có dùng `!!` hoặc thêm `data class` gây lệch hợp đồng không.
- Với code Android, không chuyển công việc blocking lên main thread chỉ để code ngắn hơn.
- Không đổi storage schema/khóa dữ liệu, network semantics và lịch chạy background trong cùng lượt nếu không bắt buộc.
- Biên dịch cả Java callers lẫn Kotlin callers; một lớp Kotlin hợp lệ chưa chắc giữ API đúng cho Java.

### 8.3. Sau khi chuyển

| Lớp cần kiểm tra | Câu hỏi trọng tâm |
|---|---|
| Unit tests / kiểm tra logic | Giá trị mặc định, lỗi, nullability và format dữ liệu còn đúng? |
| Compilation / Java interoperability | Java callers còn gọi được constructor và method như trước? |
| Android UI / lifecycle | Mở màn hình, xoay, nền/foreground, quay lại app có lỗi? |
| Dữ liệu offline | Dữ liệu đã lưu từ phiên bản Java còn đọc được ở Kotlin? |
| Async / thread | Callback vẫn về đúng thread, lỗi không bị nuốt, không treo main thread? |
| Background | WorkManager/Service hiện có còn được lên lịch và hoạt động đúng điều kiện? |
| Hiệu năng | Startup, khung hình và thao tác đọc/ghi có thoái hóa đáng kể? |

Ở project thật, chọn task kiểm thử theo cấu trúc Gradle, ví dụ `:app:testDebugUnitTest`, `:app:assembleDebug`, `:app:connectedDebugAndroidTest` nếu có cấu hình tương ứng. Chỉ biên dịch thành công **không chứng minh** dữ liệu và hành vi đã giữ nguyên.

### 8.4. Gợi ý trình tự hiện đại hóa

| Lượt | Phạm vi thay đổi | Tiêu chí hoàn thành |
|---|---|---|
| 1 | Java utility/model đơn giản → Kotlin | Java callers hoạt động; semantics giữ nguyên |
| 2 | Data adapter/repository Java → Kotlin | Kiểm tra giá trị, exception, thread, dữ liệu cũ |
| 3 | Activity/Fragment Java → Kotlin, giữ XML | Manifest, vòng đời và UI hiện tại ổn định |
| 4 | Đổi callback sang coroutine/Flow khi cần | Thiết kế rõ exception, cancellation, thread, Java adapter |
| 5 | Chuyển dần sang ViewModel/Compose | State, navigation và lifecycle hoạt động như mong đợi |
| 6 | Nâng cấp lưu trữ và đồng bộ | Room migration (nếu dùng Room), WorkManager retry, offline-first được kiểm chứng |

Trình tự này là gợi ý, có thể đảo thứ tự theo cấu trúc code và rủi ro của dự án. Điểm mấu chốt là **mỗi lượt có phạm vi và tiêu chí kiểm chứng riêng**.

---

## 9. Bài thực hành: chuyển utility Java đang được Java code gọi

### 9.1. Đề bài

Ứng dụng đang dùng `PendingBadge` để hiển thị tên bài và số nội dung chờ đồng bộ. Code Java hiện tại:

~~~java
import androidx.annotation.NonNull;
import androidx.annotation.Nullable;

public final class PendingBadge {
    private PendingBadge() {}

    @NonNull
    public static String format(@Nullable String title, int pendingCount) {
        if (title == null || title.length() == 0) {
            return "Chưa đặt tên";
        }
        return title + ": " + Math.max(pendingCount, 0);
    }
}
~~~

Phần Java khác đang gọi:

~~~java
String badge = PendingBadge.format("Kotlin", 3);
~~~

**Yêu cầu:**

1. Đọc code Java để xác định tham số nào có thể `null`, giá trị mặc định và cách xử lý số âm.
2. Viết một bản Kotlin cho `PendingBadge` sao cho Java caller vẫn có thể dùng `PendingBadge.format(title, count)` sau khi biên dịch lại.
3. Nêu vì sao không nên tự thay đoạn này bằng `data class`.
4. Tự đối chiếu với bốn trường hợp trong bảng dưới.

| Đầu vào | Kết quả mong đợi |
|---|---|
| `format(null, 5)` | `Chưa đặt tên` |
| `format("", 2)` | `Chưa đặt tên` |
| `format("Kotlin", 3)` | `Kotlin: 3` |
| `format("Android", -4)` | `Android: 0` |

Hãy tự viết trước khi đọc lời giải.

### 9.2. Lời giải tham khảo

~~~kotlin
object PendingBadge {
    @JvmStatic
    fun format(title: String?, pendingCount: Int): String {
        if (title.isNullOrEmpty()) {
            return "Chưa đặt tên"
        }

        return "$title: ${pendingCount.coerceAtLeast(0)}"
    }
}
~~~

Giải thích:

- `title: String?` giữ khả năng nhận `null` theo `@Nullable` của Java.
- `title.isNullOrEmpty()` tương ứng điều kiện `title == null || title.length() == 0` trong trường hợp này.
- `pendingCount.coerceAtLeast(0)` tương ứng `Math.max(pendingCount, 0)`.
- `object PendingBadge` là singleton Kotlin; `@JvmStatic` tạo phương thức tĩnh cần thiết để Java caller còn gọi `PendingBadge.format(...)`.
- Không tạo `data class` vì đây là utility cung cấp hàm định dạng, không phải một đối tượng dữ liệu với các property và so sánh theo giá trị.

**Đối chiếu thêm:** Kotlin caller cũng dùng `PendingBadge.format("Kotlin", 3)`. Nếu bỏ `@JvmStatic`, Kotlin có thể vẫn gọi thuận tiện nhưng Java caller theo mẫu cũ không còn cú pháp static tương ứng.

---

## 10. Danh sách tự kiểm tra khi xem một thay đổi Java → Kotlin

Trước khi chấp nhận lượt chuyển, tự trả lời:

- [ ] Tôi đã đọc **các nơi gọi**, không chỉ lớp được chuyển.
- [ ] Tôi biết những giá trị `null` nào hợp lệ và đã chọn `T`/`T?` có cơ sở.
- [ ] Tên package, class, constructor, method và các API Java quan trọng vẫn tương ứng.
- [ ] Tôi không vô tình đổi `equals`/`hashCode`, field/property hay phạm vi kế thừa.
- [ ] Tôi giữ đường thành công, đường lỗi, thread và thứ tự callback cần thiết.
- [ ] Tôi giữ dữ liệu cũ: schema, preference name, key, format và giá trị mặc định.
- [ ] Tôi đã đối chiếu trên code Java callers và các trường hợp runtime có ý nghĩa.
- [ ] Tôi tách chuyển cú pháp khỏi việc chuyển sang Compose, Room, Flow hoặc WorkManager nếu chưa có tiêu chí cho những thay đổi đó.

**Kết quả học tập mong đợi:** khi gặp một lớp Java Android chưa biết, bạn có thể vẽ ra ai gọi nó, nó đọc/ghi gì, luồng nào thực thi, API nào đang phụ thuộc; từ đó viết một phiên bản Kotlin nhỏ, dễ đối chiếu và không làm mất dữ liệu người dùng.

---

## Tài liệu tham khảo

- [Android Developers — Add Kotlin to an existing app](https://developer.android.com/kotlin/add-kotlin)
- [Kotlin — Calling Java from Kotlin](https://kotlinlang.org/docs/java-interop.html)
- [Kotlin — Calling Kotlin from Java](https://kotlinlang.org/docs/java-to-kotlin-interop.html)
- [Kotlin — Null safety](https://kotlinlang.org/docs/null-safety.html)
- [Android Developers — ViewModel](https://developer.android.com/topic/libraries/architecture/viewmodel)
- [Android Developers — Room](https://developer.android.com/training/data-storage/room)
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager)
