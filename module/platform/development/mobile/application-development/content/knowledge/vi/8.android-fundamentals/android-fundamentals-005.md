# Application context, Activity context và lỗi dùng sai vòng đời

## Mục tiêu và bối cảnh

Trên Android, nhiều API yêu cầu một đối tượng `Context`: tạo database, đọc tài nguyên, khởi tạo SDK, mở Activity, xin quyền thiết bị, hiện hộp thoại hoặc lên lịch công việc nền. Nhưng **không phải mọi Context đều tương đương**. Việc truyền nhầm `Activity` vào singleton tồn tại lâu, hoặc dùng `applicationContext` để hiển thị giao diện, có thể dẫn đến rò rỉ bộ nhớ, sai chủ đề (theme), lỗi cửa sổ, hành vi điều hướng không mong đợi và tác vụ tiếp tục tham chiếu màn hình đã bị hủy.

Bài này thuộc chương **Nền tảng Android** của module **MOBILE_APPLICATION_DEVELOPMENT**: thiết kế, kiểm thử và phát hành ứng dụng Android/iOS, làm việc với SDK gốc, vòng đời, quyền truy cập, lưu trữ ngoại tuyến, tác vụ nền, đồng thời cân nhắc công nghệ đa nền tảng khi phù hợp. Nội dung đi sâu vào Android; trên iOS có những vấn đề tương tự về vòng đời và ownership nhưng **không có API `Context` tương đương trực tiếp**.

Sau bài học, người học có thể:

- Phân biệt `Context`, `Application`, `Activity`, `Service` và `ContextWrapper` theo **phạm vi, theme và trách nhiệm**.
- Chọn đúng context để truy cập nguồn lực dài hạn và để thực hiện thao tác gắn với màn hình.
- Giải thích vì sao giữ `Activity` trong singleton, callback, coroutine hoặc SDK nền có thể gây memory leak và sử dụng Activity đã hết hiệu lực.
- Thiết kế ranh giới giữa UI, repository, quyền truy cập và WorkManager để bảo vệ dữ liệu ngoại tuyến.
- Nhận biết các lỗi như `BadTokenException`, sai theme, thiếu `FLAG_ACTIVITY_NEW_TASK` và callback cập nhật màn hình đã hủy.
- Xây dựng kiểm thử xoay màn hình, chuyển nền, thu hồi tiến trình và từ chối quyền theo đúng ý nghĩa của mỗi tình huống.

## 1. `Context` thực sự là gì?

`android.content.Context` là một **giao diện trừu tượng cung cấp quyền truy cập tới môi trường ứng dụng** và các dịch vụ Android: `resources`, `assets`, `getSystemService()`, `ContentResolver`, khu vực lưu trữ, thao tác khởi chạy thành phần, v.v. Context **không phải tự thân là màn hình**, cũng không phải chỉ là một đường dẫn để lấy `strings.xml`.

Những lớp thường gặp:

| Thành phần | Đặc điểm | Phạm vi điển hình |
|---|---|---|
| **`Application`** | Đối tượng `Context` đại diện cho môi trường ứng dụng trong một tiến trình | Sống cùng tiến trình ứng dụng; không phải vô hạn và không bảo đảm sống qua process death |
| **`Activity`** | `Context` gắn với một instance màn hình/window và theme của Activity | Bị tạo lại khi thay đổi cấu hình hoặc bị hủy theo vòng đời |
| **`Service`** | `Context` cho một service, có lifecycle riêng; không đại diện cho cửa sổ Activity | Có thể chạy khi không có Activity, nhưng vẫn chịu quy tắc tiến trình/hệ điều hành |
| **`ContextWrapper`** | Bao một context gốc và có thể thay đổi một số hành vi | Tùy wrapper; không tự động biến thành Activity thật |
| **`ContextThemeWrapper`** | Wrapper bổ sung/chọn theme khi đọc tài nguyên/giao diện | Có ích khi inflate UI hoặc dùng thành phần phụ thuộc theme, nhưng không tự có window token hợp lệ |

`Application` và `Activity` đều là các dạng `Context`, nhưng cung cấp **ngữ cảnh khác nhau**. Đặt tên biến `context` chung chung không cho biết nó có an toàn để giữ lại hay thích hợp để mở dialog.

### 1.1. Hai chiều phải xét khi chọn Context

**Chiều thứ nhất: thời gian sống.** Đối tượng giữ tham chiếu có sống lâu hơn màn hình không? Ví dụ repository singleton thường sống dài hơn nhiều Activity. Nếu nó giữ Activity, Activity cũ có thể không được giải phóng khi người dùng xoay thiết bị.

**Chiều thứ hai: khả năng UI/window/theme.** API được gọi có cần đúng theme, window token, activity result hoặc người dùng đang tương tác với một màn hình không? Nếu có, `applicationContext` thường không thay thế được `Activity`.

Một context có thời gian sống dài hơn **không mặc nhiên phù hợp cho mọi API**, và một `Activity` chỉ sống trong thời gian ngắn **không mặc nhiên là sai**. Sai là khi lựa chọn và giữ tham chiếu **không khớp trách nhiệm thực tế**.

### 1.2. Sơ đồ quyền sở hữu và tham chiếu

```mermaid
flowchart TD
    PROC["Tiến trình ứng dụng"] --> APP["Application context"]
    PROC --> ACT1["Activity A: instance cũ"]
    PROC --> ACT2["Activity B: instance mới"]
    APP --> DB["Database / Repository dài hạn"]
    APP --> WM["WorkManager / Worker"]
    ACT2 --> UI["View, Window, Theme, quyền, navigation"]
    BAD["Singleton giữ Activity A"] --> ACT1
    BAD -. "giữ mạnh không cần thiết" .-> LEAK["Activity A không được thu hồi"]
    DB --> DATA["Dữ liệu cục bộ bền vững"]
    classDef bad fill:#fee2e2,stroke:#b91c1c,color:#7f1d1d
    class BAD,LEAK bad
```

Sơ đồ là hình minh họa trường hợp **có tham chiếu giữ mạnh**. Khi Activity A bị `destroy` nhưng singleton vẫn giữ nó, garbage collector không thể giải phóng toàn bộ cây đối tượng mà Activity còn giữ. **Vòng đời kết thúc không tự cắt mọi tham chiếu trong bộ nhớ.**

## 2. Application context: phù hợp cho tài nguyên không gắn màn hình

Để lấy context của ứng dụng từ Activity:

```kotlin
val appContext: Context = applicationContext
```

Để tạo một `Context` an toàn cho thành phần sống dài, thường nhận `context: Context` rồi chuẩn hóa:

```kotlin
class LocalTaskStore(context: Context) {
    private val appContext = context.applicationContext

    fun fileForCache(): File =
        File(appContext.filesDir, "task-cache.json")
}
```

Ví dụ này chỉ minh họa **lifetime** và đường dẫn nội bộ. Trong sản phẩm, việc lưu dữ liệu cần cơ chế ghi bền vững/atomic, mã hóa khi cần và quản lý version; không nên suy ra chỉ cần ghi một JSON là đủ cho đồng bộ ngoại tuyến.

### 2.1. Trường hợp Application context thường phù hợp

| Thao tác | Tại sao phù hợp | Điều vẫn cần chú ý |
|---|---|---|
| Tạo database singleton (Room/SQLite) | Cơ sở dữ liệu không phụ thuộc vòng đời màn hình | Migration, transaction, lỗi lưu trữ, luồng và đóng kết nối |
| DataStore/SharedPreferences dùng lâu dài | Cấu hình không cần Activity cụ thể | Không ghi token nhạy cảm vào storage không phù hợp; xác định phạm vi tài khoản |
| Truy cập `filesDir`, `cacheDir` | Vùng lưu trữ gắn với ứng dụng | Cache có thể bị dọn; dữ liệu quan trọng cần chính sách lưu bền vững |
| Tạo repository hoặc dịch vụ lâu dài | Không giữ Activity bị recreate | Không tự giữ tham chiếu View/Activity gián tiếp qua callback |
| Khởi tạo `WorkManager`/lên lịch công việc | Công việc không phụ thuộc một màn hình | Lịch chạy theo quyết định OS, không hứa thời điểm tuyệt đối |
| Đọc một số resources/services chung | Không cần theme của Activity | Resource có thể thay đổi theo cấu hình/locale; xem mục 5 |
| Gửi notification qua `NotificationManager` | Không cần Activity đang mở để đăng ký/hiển thị notification | Cần kênh/thông báo/quyền phù hợp; `PendingIntent` đúng danh tính |
| `ContentResolver` cho thao tác dữ liệu có quyền hợp lệ | Truy cập hệ thống qua phạm vi ứng dụng | Quyền URI tạm thời, permission và vòng đời quyền truy cập |

**Application context sống theo tiến trình**, không phải service bảo đảm chạy 24/7. Khi tiến trình bị hệ thống kết thúc, tất cả object singleton và biến RAM biến mất. Một lần khởi động lại sẽ tạo Application mới, còn dữ liệu đã commit vào lưu trữ bền vững có thể được khôi phục. Vì vậy **không đặt hàng đợi đồng bộ quan trọng duy nhất trong một singleton bằng RAM**.

### 2.2. Mẫu repository lưu trữ cục bộ

Ví dụ đặt database dưới quyền sở hữu của application:

```kotlin
@Database(entities = [TaskRow::class], version = 1)
abstract class TasksDatabase : RoomDatabase() {
    abstract fun taskDao(): TaskDao
}

class TasksRepository(context: Context) {
    private val db = Room.databaseBuilder(
        context.applicationContext,
        TasksDatabase::class.java,
        "tasks.db"
    ).build()

    suspend fun loadTasks(): List<TaskRow> = db.taskDao().loadAll()
}
```

`TaskRow`, `TaskDao` và `loadAll()` đại diện cho thành phần schema/DAO phải được định nghĩa trong dự án; đây là **mẫu kiến trúc**, không phải tệp độc lập có thể build ngay. Trong dự án thật, **tránh tạo nhiều Room instance cho cùng một database**, đặc biệt nếu repository bị tạo lặp: dùng dependency injection hoặc một factory quản lý vòng đời của database. Với công việc chạy nền và UI cùng dùng database, cấu hình phải nhất quán.

Nếu repository tạo bằng `TasksRepository(this)` trong Activity, nhưng constructor **chỉ lưu `context.applicationContext`**, nó sẽ không giữ Activity qua trường context ở ví dụ này. Tuy nhiên, repository vẫn có thể gây leak nếu giữ một listener, closure hoặc View khác bắt nguồn từ Activity.

### 2.3. Application context không phải “thuốc chữa bách bệnh”

Không nên dùng `applicationContext` để né hiểu lifecycle:

- Nó **không cấp quyền camera, vị trí hay thông báo** cho ứng dụng.
- Nó **không tạo window token của một Activity** để hiện dialog tương tác gắn với màn hình.
- Nó **không bảo đảm theme của Activity** được áp dụng vào View được inflate.
- Nó **không giữ tiến trình sống** khi hệ điều hành quyết định kết thúc.
- Nó **không tự quản lý** đăng ký receiver, callback SDK hoặc coroutine do ứng dụng tạo.
- Nó **không thay thế** cấu trúc repository/worker bền vững cho yêu cầu đồng bộ sau khi thoát màn hình.

## 3. Activity context: dành cho thao tác gắn với màn hình

Trong một `Activity`, từ khóa `this` (hoặc `this@MainActivity` khi cần phân biệt scope) trỏ đến instance Activity. Activity là Context có thể cung cấp **theme, window và điểm tích hợp với lifecycle của màn hình**.

Ví dụ:

```kotlin
class TaskActivity : ComponentActivity() {
    private fun showDeleteConfirmation(onConfirm: () -> Unit) {
        AlertDialog.Builder(this)
            .setTitle("Xóa công việc?")
            .setMessage("Thao tác này không thể hoàn tác.")
            .setPositiveButton("Xóa") { _, _ -> onConfirm() }
            .setNegativeButton("Hủy", null)
            .show()
    }
}
```

Ở đây `AlertDialog.Builder(this)` cần một context có theme và một Activity đang có khả năng hiển thị cửa sổ hợp lệ. Trong ứng dụng thực, cần bảo đảm chỉ gọi khi Activity còn ở trạng thái thích hợp; nếu callback bất đồng bộ đến **sau khi màn hình đã bị hủy**, việc tạo dialog dù có Activity context vẫn có thể sai.

### 3.1. API nào gắn với màn hình?

| Tác vụ | Context/chủ sở hữu đề xuất | Giải thích |
|---|---|---|
| Dialog/BottomSheet theo UI Android truyền thống | Activity hợp lệ hoặc themed context đúng cùng host UI | Cần theme/window và thời điểm vòng đời phù hợp |
| Inflate View có style của Activity | Activity hoặc `LayoutInflater` với theme phù hợp | Application context có thể thiếu theme của màn hình |
| Xin runtime permission | Activity/Fragment hoặc API host được đăng ký theo lifecycle | Phải có điểm nhận kết quả và giao tiếp với người dùng |
| Activity Result API (camera, picker, đăng nhập) | `ComponentActivity`/`Fragment` hoặc owner tương ứng | Đăng ký launcher đúng vòng đời; không tự gọi từ repository |
| Điều hướng màn hình đang mở | Activity/NavController thuộc UI | Navigation là quyết định presentation, không thuộc database |
| Đọc resource phụ thuộc theme hiện tại | Context của UI được theme phù hợp | Không mặc định theme app và Activity giống hệt |
| Truy cập view/widget | View hoặc Activity còn hợp lệ | Không giữ trong singleton/worker |
| Gọi `startActivity()` từ một Activity | Activity context | Có thể mở trong task hiện tại theo hành vi hệ thống và intent |

Trong Fragment, `requireContext()` và `requireActivity()` chỉ hợp lệ khi Fragment đang gắn với host. Không gọi chúng từ callback tới muộn sau khi Fragment đã tách. Khi cần quản lý View của Fragment, vòng đời của **View** có thể ngắn hơn vòng đời của Fragment; phải hủy binding/observer theo `viewLifecycleOwner` hoặc cơ chế tương đương.

### 3.2. Không dùng Application context để tạo dialog tùy ý

Ví dụ **sai**:

```kotlin
class ErrorReporter(private val context: Context) {
    fun showError() {
        AlertDialog.Builder(context.applicationContext)
            .setMessage("Không kết nối được")
            .show()
    }
}
```

Đoạn này không có host Activity/window thích hợp. Tùy phiên bản OS và cấu hình, có thể gặp lỗi liên quan token cửa sổ hoặc UI không đúng theme. Việc dùng `ContextThemeWrapper` có thể bổ sung theme nhưng **không tự cấp một Activity window token** để biến dialog thành hợp lệ.

**Đúng về kiến trúc:** `ErrorReporter`/repository trả một `UiError` hay kết quả nghiệp vụ; ViewModel phát trạng thái; UI ở Activity/Compose quyết định hiển thị dialog/banner vào lúc có thể tương tác. Nếu lỗi đến khi màn hình không còn, lưu trạng thái cần thiết và hiển thị khi một màn hình thích hợp được tạo lại.

### 3.3. Mở Activity bằng Application context

Một `Context` không phải Activity **có thể** dùng để khởi chạy một Activity trong những điều kiện Android cho phép, nhưng thường phải thêm `Intent.FLAG_ACTIVITY_NEW_TASK`; điều này thay đổi hành vi task/back stack và vẫn chịu các hạn chế khởi chạy UI từ nền.

```kotlin
val intent = Intent(appContext, TaskActivity::class.java)
    .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
appContext.startActivity(intent)
```

Ví dụ này trình bày yêu cầu về task flag, **không phải khuyến nghị repository tự mở màn hình**. Đối với điều hướng do người dùng bấm, hãy dùng Activity/NavController hiện tại. Background worker muốn đưa người dùng đến một màn hình thường nên đăng notification với `PendingIntent` phù hợp thay vì tự bật Activity khi app ở nền. Android có các giới hạn khởi chạy Activity từ nền và chúng thay đổi theo phiên bản.

## 4. Vòng đời Activity và ảnh hưởng lên tham chiếu Context

Một Activity trải qua callback như `onCreate`, `onStart`, `onResume`, `onPause`, `onStop` và `onDestroy`. Các callback mô tả trạng thái instance UI, **không phải một hợp đồng bảo đảm tất cả công việc chạy sau callback đều hoàn tất**.

```mermaid
flowchart TD
    A["Activity A: onCreate / onStart / onResume"] --> B{"Tình huống"}
    B -->|"Xoay màn hình hoặc thay cấu hình cần recreate"| C["A pause/stop/destroy"]
    C --> D["Activity B mới được tạo"]
    B -->|"App ra nền"| E["A pause/stop"]
    E --> F{"Tiến trình còn sống?"}
    F -->|"Còn"| G["Có thể quay lại A"]
    F -->|"Bị hệ thống kết thúc"| H["RAM singleton/View mất"]
    H --> I["Lần mở sau: tiến trình và Activity mới"]
    B -->|"Người dùng rời và Activity kết thúc"| J["A destroy"]
```

**Xoay màn hình** có thể dẫn đến Activity được tạo lại theo cấu hình ứng dụng; không nên giả định tất cả thiết bị hoặc cấu hình đều tái tạo theo một quy luật cố định. **Tiến trình bị hệ thống kết thúc** khi app không ở foreground có thể xảy ra mà không có cơ hội chạy callback `onDestroy()`. Do đó `onDestroy()` không phải nơi duy nhất để lưu dữ liệu quan trọng.

### 4.1. Điều gì được và không được giữ qua lifecycle?

| Loại trạng thái | Phạm vi lưu phù hợp | Điều không nên giả định |
|---|---|---|
| Văn bản người dùng đang nhập (nhỏ, tạm thời) | `rememberSaveable`, `SavedStateHandle` hoặc state restoration thích hợp | Trạng thái UI trong RAM luôn sống qua process death |
| Danh sách hiện tại hiển thị | ViewModel và luồng dữ liệu từ repository | Giữ ViewModel là đủ để không mất dữ liệu đã nhập |
| Phiếu/công việc đã bấm Lưu | Database cục bộ, transaction bền vững | Một trường của Activity/singleton là đủ |
| Thao tác chờ đồng bộ | Outbox trong database | Timer gắn với màn hình sẽ tiếp tục sau khi app bị dừng |
| Camera session/dialog | UI owner có lifecycle phù hợp | Có thể giữ và tái sử dụng vô hạn sau xoay màn hình |
| Token đăng nhập | Cơ chế lưu phù hợp bảo mật và chính sách tài khoản | Có thể nhét vào Bundle hoặc log để “khôi phục” |

**ViewModel** được thiết kế để giữ trạng thái giao diện qua một số thay đổi cấu hình, nhưng không tồn tại qua mọi lần process death. Với dữ liệu trọng yếu, lưu vào Data layer và khôi phục từ lưu trữ; với UI state nhỏ, lưu/khôi phục theo API lifecycle thích hợp.

### 4.2. Vì sao `onDestroy()` không cứu được mọi rò rỉ?

Nếu singleton giữ Activity A, sau khi A kết thúc nó vẫn có thể bị giữ mạnh dù `onDestroy()` đã chạy. Tạm thời có thể hủy listener/đăng ký trong callback phù hợp, nhưng giải pháp gốc là **không để thành phần dài hạn sở hữu Activity** khi không có lý do.

Ngược lại, việc `onDestroy()` **không được gọi** khi tiến trình bị kết thúc đột ngột chứng minh không nên dựa vào callback này để ghi dữ liệu nghiệp vụ; dữ liệu cần được commit ở thời điểm người dùng yêu cầu Lưu.

## 5. Lỗi dùng sai context trong tài nguyên, theme và giao diện

### 5.1. Theme và tài nguyên không phải lúc nào giống nhau

`Activity` có thể áp dụng theme riêng, chế độ tối/sáng, dynamic color và override cấu hình. `applicationContext` thường phản ánh tài nguyên/cấu hình ứng dụng nhưng **không luôn mang đúng theme hoặc override của Activity hiện tại**.

Ví dụ sai về chủ đích:

```kotlin
// Không nên dùng làm mặc định khi view cần theme của Activity.
val inflater = LayoutInflater.from(applicationContext)
val content = inflater.inflate(R.layout.dialog_custom, null)
```

Trong Activity đang hiển thị:

```kotlin
val inflater = LayoutInflater.from(this)
val content = inflater.inflate(R.layout.dialog_custom, null)
```

Hai đoạn minh họa **nguồn context để inflate**; khi đưa view vào dialog/container thật, cần dùng API inflate với parent và tham số `attachToRoot` đúng để hệ thống áp dụng layout params phù hợp. Không phải view nào inflate bằng app context cũng sai, nhưng với view phụ thuộc màu, font, style hoặc theme của Activity, rất dễ cho kết quả khác thiết kế.

**`ContextThemeWrapper`** có thể tạo themed context cho một thao tác về tài nguyên; không dùng nó như giấy phép bỏ qua window ownership hoặc lifecycle.

### 5.2. Không cache `Activity` để “giữ giao diện”

Ví dụ:

```kotlin
object LegacyDialogManager {
    var currentActivity: Activity? = null
}
```

Khi Activity A được thay thế bằng B, biến có thể vẫn giữ A; toàn bộ hierarchy view, drawable, dữ liệu màn hình và các tham chiếu từ A có nguy cơ không được giải phóng. Dù cố cập nhật `currentActivity = null` trong `onDestroy()`, quản lý toàn cục kiểu này vẫn dễ gây lỗi đua tranh, multi-window và callback tới muộn.

Tốt hơn: thay vì manager tự bật dialog, nó phát **sự kiện hoặc trạng thái**; màn hình hiện hữu quyết định hiển thị. Nếu thật sự cần liên lạc với UI khi app không foreground, xem xét notification và đường điều hướng hợp lệ, không giữ một Activity giả định là luôn có mặt.

## 6. Memory leak: nguyên nhân là chuỗi tham chiếu, không chỉ một dòng code

**Memory leak** xảy ra khi đối tượng không còn cần thiết vẫn còn được một đối tượng còn sống giữ tham chiếu, ngăn giải phóng bộ nhớ. Trên Android, `Activity` và `View` thường lớn, nên việc giữ nhầm làm tăng RAM và có thể dẫn tới chậm ứng dụng hoặc thiếu bộ nhớ.

### 6.1. Những tình huống phổ biến

| Tình huống | Chuỗi tham chiếu rủi ro | Cách sửa |
|---|---|---|
| Singleton giữ Activity | Singleton → Activity → View hierarchy | Lưu application context nếu chỉ cần môi trường app; chuyển UI action về Activity |
| Repository giữ callback có capture Activity | Repository → callback → Activity | Không giữ callback UI dài hạn; dùng stream/lifecycle-aware observer và hủy đăng ký |
| Receiver đăng ký bằng Activity nhưng không gỡ | System/registration → receiver → Activity | Đăng ký/hủy theo lifecycle phù hợp; chọn scope rõ |
| Location/camera listener còn hoạt động | SDK manager → listener → View/Activity | Remove listener/stop session vào đúng trạng thái lifecycle |
| Coroutine chạy ngoài scope UI và capture View | Global scope → suspend lambda → View | Dùng `lifecycleScope`/`viewModelScope` thích hợp; không capture View lâu dài |
| Handler/Runnable có delay dài | Message queue → Runnable → Activity | Hủy callback nếu cần; tránh delay nắm giữ UI lâu |
| Dialog/window sau khi Activity kết thúc | Dialog giữ Activity/window bị hủy | Dismiss theo vòng đời; không hiển thị từ callback tới muộn |
| Static field chứa `Context` nhận từ Activity | Static → context Activity | Không lưu Activity trong static; nếu cần lâu dài dùng application context |

**Không nên kết luận mọi callback sau khi Activity bị hủy đều là memory leak vĩnh viễn.** Một callback sắp hoàn thành có thể chỉ giữ Activity tạm thời. Vấn đề là đối tượng sống quá lâu, không hủy được, hoặc cập nhật UI đã hết hiệu lực. Phân biệt **memory retention** có thời hạn với **leak kéo dài**, rồi đo bằng công cụ thích hợp.

### 6.2. Ví dụ một singleton gây leak

```kotlin
object AnalyticsBridge {
    private var context: Context? = null

    // Sai: nếu caller truyền Activity, singleton sẽ giữ Activity.
    fun initialize(context: Context) {
        this.context = context
    }
}

class HomeActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        AnalyticsBridge.initialize(this) // Không nên
    }
}
```

Cách chỉnh cho một SDK chỉ cần context ứng dụng:

```kotlin
object AnalyticsBridge {
    private lateinit var appContext: Context

    fun initialize(context: Context) {
        appContext = context.applicationContext
    }
}
```

Đoạn sửa chỉ giải quyết **tham chiếu Context của singleton**. Nếu SDK còn giữ callback, listener, coroutine hoặc đối tượng Activity ở nơi khác, vẫn phải xem xét từng đường tham chiếu. Một số SDK **thật sự cần Activity để hiển thị UI**: không sửa mù bằng cách chuyển sang application context; phải thay đổi thiết kế gọi để Activity chỉ được dùng trong khoảng cần thiết.

### 6.3. Định vị leak và race condition

Một quy trình điều tra:

1. Tái hiện: vào màn hình → đăng ký listener/gọi SDK → xoay thiết bị hoặc rời màn hình → lặp lại nhiều lần.
2. Quan sát instance Activity cũ có được giải phóng không, có callback nào còn trỏ đến màn hình cũ không.
3. Dùng Android Studio Memory Profiler và công cụ phát hiện leak phù hợp để xem **retaining path**. Công cụ bên thứ ba như LeakCanary có thể hữu ích trong bản debug nếu dự án cho phép.
4. Kiểm tra singleton, static field, coroutine, observer, listener, receiver và SDK bên thứ ba.
5. Sửa đúng owner/cleanup, chạy lại phép thử; xác minh không tạo lỗi mới khi callback đến sau hủy.

Đừng coi việc thiếu crash là bằng chứng không leak. Ngược lại, việc thấy `Activity` cũ còn trong heap ngay sau khi chuyển màn hình chưa đủ để khẳng định leak; cần xem cơ chế giữ tham chiếu và quan sát sau thời gian/GC thích hợp.

## 7. Context và các coroutine, ViewModel, Dependency Injection

### 7.1. ViewModel không nên giữ Activity

ViewModel có thể tồn tại qua việc Activity được tạo lại; lưu Activity/Fragment/View trong ViewModel sẽ giữ **instance UI cũ** và gây lỗi sử dụng đối tượng đã hủy.

Ví dụ **không nên**:

```kotlin
class TaskViewModel(private val activity: Activity) : ViewModel() {
    fun showError() {
        AlertDialog.Builder(activity).setMessage("Lỗi").show()
    }
}
```

Hướng thiết kế tốt hơn: ViewModel phát state hoặc effect; Activity/Compose render dựa trên trạng thái.

```kotlin
data class TaskUiState(
    val isSaving: Boolean = false,
    val message: String? = null
)

class TaskViewModel(
    private val saveTask: SaveTaskUseCase
) : ViewModel() {
    private val _state = MutableStateFlow(TaskUiState())
    val state: StateFlow<TaskUiState> = _state.asStateFlow()

    fun save(title: String) {
        viewModelScope.launch {
            _state.value = _state.value.copy(isSaving = true)
            val result = saveTask(title)
            _state.value = when (result) {
                SaveTaskResult.SavedLocally ->
                    TaskUiState(message = "Đã lưu trên thiết bị")
                SaveTaskResult.InvalidInput ->
                    TaskUiState(message = "Nhập tên công việc")
                SaveTaskResult.Failed ->
                    TaskUiState(message = "Chưa lưu được")
            }
        }
    }
}
```

`SaveTaskUseCase` và `SaveTaskResult` là **hợp đồng minh họa** phải được định nghĩa trong dự án; import ViewModel/coroutines/Flow tương ứng nếu triển khai. Ví dụ không bao quát chống bấm lặp, hủy, ngoại lệ và hiệu ứng một lần. Nội dung thông báo trong sản phẩm nên đưa vào tài nguyên bản địa hóa hoặc mapping UI thay vì nhúng trong domain.

**`AndroidViewModel`** có thể giữ `Application` khi có lý do thực sự. Tuy nhiên, thông thường hãy ưu tiên ViewModel chỉ phụ thuộc các use case/repository, còn những thành phần data có nhu cầu context được tạo ở composition root bằng application context. Tránh `AndroidViewModel` chỉ để lấy `applicationContext` từ mọi chức năng.

### 7.2. Scope bất đồng bộ phải phù hợp vòng đời công việc

| Công việc | Scope/owner gợi ý | Lý do |
|---|---|---|
| Thu thập UI state và render | Lifecycle-aware collection của Activity/Fragment hoặc cơ chế Compose | Dừng cập nhật UI khi màn hình không ở trạng thái phù hợp |
| Tải dữ liệu cho một màn hình | `viewModelScope`/scope UI thích hợp | Hủy khi owner thật sự không còn |
| Quan sát Flow trong Fragment View | `viewLifecycleOwner.lifecycleScope` kết hợp `repeatOnLifecycle` | Không giữ binding/view sau `onDestroyView` |
| Ghi dữ liệu nghiệp vụ cần xác nhận | Use case/repository với transaction rõ ràng | Không nhầm trạng thái coroutine UI với dữ liệu đã commit |
| Đồng bộ cần có khả năng chạy lại sau khi UI biến mất | Hàng đợi bền vững và `WorkManager`/scheduler thích hợp | Không lệ thuộc ViewModel hoặc Activity đang mở |
| Camera/location khi người dùng đang sử dụng màn hình | Owner gắn lifecycle hoặc service đúng loại nếu có cơ sở pháp lý/kỹ thuật | Dừng listener và giải phóng tài nguyên đúng thời điểm |

`lifecycleScope` và `viewModelScope` là những công cụ **hủy công việc theo lifecycle**, không tự biến một thao tác network thành giao dịch bền vững. Cần xác định liệu công việc được phép hủy, cần lưu trạng thái pending, hay cần tái chạy từ hàng đợi.

### 7.3. Tại sao truyền Context qua mọi lớp là một mùi kiến trúc?

Ví dụ: domain use case `CalculateInventoryValue` chỉ tính tổng số lượng × giá. Nó không cần context. Nếu mọi lớp nhận `Context` chỉ để lấy string resource hoặc mở màn hình lúc gặp lỗi, domain sẽ phụ thuộc Android và khó unit test.

Nên phân tách:

```mermaid
flowchart LR
    UI["Activity/Compose: UI + permission + theme"] --> VM["ViewModel"]
    VM --> DOMAIN["Domain use case không phụ thuộc Context"]
    DOMAIN --> PORT["TaskRepository interface"]
    IMPL["RoomTaskRepository"] -. "implements" .-> PORT
    APP["Application context"] --> IMPL
    IMPL --> DB["Database + Outbox"]
    WORKER["WorkManager Worker"] --> IMPL
```

Context thuộc **biên nền tảng/data** khi có nhu cầu thực sự; quy tắc nghiệp vụ nên dựa vào giá trị và interface. Với ứng dụng đa nền tảng, nguyên tắc này càng hữu ích vì phần chia sẻ không phải biết về Android `Activity`.

## 8. Runtime permission: Application context không thể thay UI host

Ứng dụng kiểm kê cần camera để quét mã, nhưng phải có phương án nhập tay nếu quyền bị từ chối. Việc kiểm tra trạng thái quyền có thể dùng API nhận context, nhưng **yêu cầu quyền nguy hiểm ở runtime** phải được thực hiện theo luồng của Activity/Fragment hoặc host tương ứng.

Ví dụ Kotlin với Activity Result API:

```kotlin
class ScanActivity : ComponentActivity() {
    private val cameraPermissionLauncher =
        registerForActivityResult(
            ActivityResultContracts.RequestPermission()
        ) { granted ->
            if (granted) {
                openScanner()
            } else {
                showManualEntry()
            }
        }

    fun onScanPressed() {
        val granted = ContextCompat.checkSelfPermission(
            this, Manifest.permission.CAMERA
        ) == PackageManager.PERMISSION_GRANTED

        if (granted) {
            openScanner()
        } else {
            cameraPermissionLauncher.launch(Manifest.permission.CAMERA)
        }
    }

    private fun openScanner() {
        // Mở màn quét khi có quyền và Activity còn phù hợp.
    }

    private fun showManualEntry() {
        // Hiển thị luồng nhập mã thủ công.
    }
}
```

Ví dụ giả định đã thêm `android.permission.CAMERA` vào manifest và đã import AndroidX/Android API phù hợp. Các phương thức `openScanner()`/`showManualEntry()` là chỗ nối với UI thật. Với một số quyền và phiên bản Android, luồng quyền có quy tắc và trạng thái hạn chế riêng; xin quyền **đúng lúc người dùng sử dụng tính năng**, xử lý bị từ chối/thu hồi và không hiển thị hộp thoại xin quyền lặp vô hạn.

**Sai kiến trúc:** repository khởi tạo bằng `applicationContext`, rồi gọi xin quyền camera hoặc `startActivity()` để ép người dùng cấp quyền trong lúc đồng bộ nền. **Đúng:** presentation quyết định yêu cầu quyền; data/SDK adapter chỉ thực hiện tác vụ khi những điều kiện cần thiết đã được đáp ứng và trả lỗi có ý nghĩa nếu không.

## 9. Compose: `LocalContext.current` cũng phải xét vòng đời

Trong Jetpack Compose, `LocalContext.current` cung cấp Context ở vị trí composition hiện tại. Trong một Activity Compose thường đó là Context liên quan host UI, nhưng **không nên mặc định mọi context đọc từ Compose đều là Application** hoặc có thể lưu lâu dài.

Ví dụ dùng cho thao tác UI ngắn:

```kotlin
@Composable
fun RetryButton(onRetry: () -> Unit) {
    val context = LocalContext.current
    Button(onClick = {
        Toast.makeText(
            context,
            context.getString(R.string.retrying),
            Toast.LENGTH_SHORT
        ).show()
        onRetry()
    }) {
        Text("Thử lại")
    }
}
```

`R.string.retrying` là tài nguyên minh họa cần khai báo. `Toast` phục vụ phản hồi ngắn không quan trọng; không nên dùng Toast thay cho trạng thái dữ liệu có thể thất lạc hoặc thất bại nghiệp vụ cần theo dõi.

**Không làm như sau:**

```kotlin
@Composable
fun HomeScreen() {
    val context = LocalContext.current
    // Sai: cấu hình singleton bằng context đang gắn với UI.
    GlobalSdk.instance.activityContext = context
}
```

Composition có thể chạy lại, context có thể thuộc Activity cũ, và singleton giữ tham chiếu lâu hơn host. Nếu SDK chỉ cần application context, khởi tạo một lần tại composition root hoặc DI phù hợp với `context.applicationContext`; không khởi tạo global SDK trong thân composable theo mỗi lần recomposition.

Với Compose, các API như `remember`, `DisposableEffect`, `LaunchedEffect`, `collectAsStateWithLifecycle` hỗ trợ quản lý trạng thái và công việc theo composition/lifecycle. Mỗi API giải quyết một loại vấn đề: `DisposableEffect` phù hợp đăng ký tài nguyên cần cleanup; `remember` không đồng nghĩa dữ liệu bền vững qua process death; tác vụ đồng bộ cần tồn tại lâu phải ở thành phần độc lập UI.

## 10. Receiver, listener, SDK và khả năng đăng ký/hủy

### 10.1. Receiver đăng ký động

Khi gọi `registerReceiver` (trực tiếp hoặc qua AndroidX API) để nhận một loại sự kiện, phải xác định:

- Context nào thực hiện đăng ký?
- Receiver phải hoạt động khi nào: **chỉ lúc màn hình đang mở** hay cả khi app còn chạy?
- Khi nào gọi `unregisterReceiver`, và bảo đảm chỉ hủy những lần đăng ký hợp lệ?
- Với phiên bản Android mục tiêu, có yêu cầu **exported/not exported flags**, loại broadcast hoặc hạn chế khác không?

Nếu Activity đăng ký receiver để cập nhật UI, hủy trong callback lifecycle phù hợp với chính thời điểm đăng ký; không để receiver giữ view sau `onStop()`/`onDestroy()`. Nếu application đăng ký một receiver cho xử lý lâu hơn, đó vẫn là **đăng ký động trong tiến trình**, không có nghĩa nó nhận sự kiện sau khi process đã bị hệ thống kết thúc. Khi cần bảo đảm tác vụ được lập lịch, phải dùng cơ chế nền đúng loại và tuân thủ giới hạn OS.

### 10.2. Callback từ SDK bên thứ ba

SDK camera, Bluetooth hoặc vị trí có thể yêu cầu Context khi khởi tạo nhưng vẫn lưu listener có tham chiếu Activity. Phải xem **hợp đồng của SDK**:

1. API `initialize(context)` cần application hay Activity?
2. API xin quyền/hiển thị UI có cần một Activity đang foreground?
3. SDK giữ listener bao lâu, có `removeListener`/`stop`/`release` không?
4. Callback chạy trên main thread hay background?
5. Chuyện gì xảy ra khi Activity bị recreate hoặc người dùng đóng màn hình?

Một SDK **cần Activity để thực hiện thanh toán hoặc camera UI** không thể được sửa chỉ bằng `applicationContext`. Cách đúng thường là tách **khởi tạo lâu dài** dùng app context khỏi **phiên thao tác UI** nhận Activity ngắn hạn, có teardown rõ.

## 11. Tác vụ nền và dữ liệu ngoại tuyến không phụ thuộc Activity

Giả sử người dùng tạo một phiếu kiểm kê trên Android, tắt mạng, chuyển app xuống nền. Ứng dụng cần giữ phiếu và đồng bộ khi có cơ hội chạy trở lại. Nếu phiếu chỉ nằm trong `Activity.items` hoặc một biến của ViewModel, process death có thể làm mất dữ liệu.

Luồng đúng:

```mermaid
sequenceDiagram
    actor U as Người dùng
    participant A as Activity/Compose
    participant V as ViewModel
    participant R as Repository
    participant DB as Local DB + Outbox
    participant W as WorkManager Worker
    participant API as Backend
    U->>A: Nhập phiếu rồi bấm Lưu
    A->>V: SavePressed
    V->>R: saveLocally
    R->>DB: Transaction: phiếu + thao tác chờ
    DB-->>R: Commit thành công
    R-->>V: SavedLocally
    V-->>A: Đã lưu trên thiết bị
    Note over A,DB: Activity có thể bị hủy; DB vẫn bền vững
    W->>DB: Đọc thao tác chờ khi được chạy
    W->>API: Gửi cùng operationId
    API-->>W: Xác nhận / lỗi có thể xử lý
    W->>DB: Xác nhận hoặc giữ pending
```

### 11.1. Worker được cấp context của công việc

`ListenableWorker`/các lớp Worker được tạo với `Context` phù hợp môi trường ứng dụng và `WorkerParameters`. Dùng `applicationContext` của Worker để truy cập database/repository; **không truyền Activity** vào worker qua singleton hay callback.

Ví dụ lịch chạy đơn giản:

```kotlin
fun schedulePendingSync(context: Context) {
    val request = OneTimeWorkRequestBuilder<PendingSyncWorker>()
        .setConstraints(
            Constraints.Builder()
                .setRequiredNetworkType(NetworkType.CONNECTED)
                .build()
        )
        .build()

    WorkManager.getInstance(context.applicationContext)
        .enqueueUniqueWork(
            "pending-task-sync",
            ExistingWorkPolicy.KEEP,
            request
        )
}
```

`PendingSyncWorker` là lớp `Worker`/`CoroutineWorker` phải được định nghĩa riêng; cần cấu hình dependencies, thông tin build và import AndroidX WorkManager trong dự án thật. `KEEP` giúp tránh một số công việc trùng theo tên **khi đã có unique work chưa hoàn tất**, nhưng **không thay thế idempotency ở phía server** hoặc transaction outbox. Một job có điều kiện mạng có thể bị trì hoãn; nó **không bảo đảm chạy đúng thời điểm** chỉ vì thiết bị vừa có kết nối.

### 11.2. Retry và trạng thái dữ liệu

Một `CoroutineWorker` có thể đọc outbox và đánh dấu thao tác đã được xác nhận, yêu cầu `Result.retry()` nếu lỗi tạm thời, hoặc dừng theo chính sách với lỗi vĩnh viễn. Điều cần bảo đảm:

- Sau khi lưu cục bộ thành công, phiếu vẫn đọc được dù màn hình đã bị hủy.
- Khi server đã nhận nhưng phản hồi bị mất, retry dùng lại mã thao tác ổn định và server xử lý **idempotent**.
- Không tự xóa outbox khi chưa có bằng chứng chấp nhận từ server.
- Xung đột và lỗi xác thực không được coi là mất mạng để retry vô hạn.
- Worker không gọi `AlertDialog`, không giữ Activity, không điều hướng khi app ở nền.
- Người dùng mở app trở lại sẽ đọc trạng thái đồng bộ từ repository và nhận hành động phù hợp.

`WorkManager` hỗ trợ lên lịch công việc bền vững theo API của Android nhưng không vượt qua mọi giới hạn OS: force-stop, điều kiện pin, scheduler, chính sách tiến trình và loại tác vụ đều ảnh hưởng thời gian chạy. Không hứa hoàn tất chính xác sau 5 phút khi app bị buộc dừng.

## 12. Phân biệt hủy UI với bảo toàn dữ liệu

Một yêu cầu tải ảnh đại diện có thể dừng khi người dùng đóng màn hình; đó là thao tác phục vụ UI tạm thời. Nhưng thao tác “Lưu phiếu” phải có **điểm cam kết**:

| Tình huống | Kết quả được phép công bố | Xử lý kỹ thuật |
|---|---|---|
| Người dùng bấm Lưu nhưng validation thất bại | Chưa lưu | Giữ nội dung, yêu cầu sửa |
| Giao dịch DB thất bại | Chưa lưu trên thiết bị | Trả lỗi, không xác nhận thành công |
| DB commit thành công, chưa gửi server | Đã lưu trên thiết bị, chờ đồng bộ | Outbox bền vững |
| Activity hủy sau commit | Dữ liệu đã lưu vẫn phải tồn tại | Khi mở lại, đọc DB; không dựa vào Activity cũ |
| Worker thất bại mạng | Dữ liệu vẫn chờ đồng bộ | Giữ pending, retry có kiểm soát |
| Server xác nhận | Đã đồng bộ | Cập nhật trạng thái đã xác nhận |

Đây cũng là lý do một `ViewModel` không nên là nơi duy nhất giữ danh sách dữ liệu quan trọng, ngay cả khi nó không giữ Activity context. Lỗi context và lỗi mất dữ liệu là **hai vấn đề khác nhau** nhưng cùng bắt nguồn từ việc đặt trách nhiệm sai vòng đời.

## 13. Ma trận quyết định nhanh: nên truyền context nào?

| Bạn cần làm gì? | Thường chọn | Tránh |
|---|---|---|
| Tạo database singleton | `applicationContext` qua DI/factory | Giữ Activity trong repository singleton |
| Đọc file nội bộ dùng lâu dài | `applicationContext` | Dùng View/Activity làm owner cho bộ lưu trữ |
| Hiển thị dialog trong màn hình | Activity đang hợp lệ/host Compose | `applicationContext` làm dialog context |
| Inflate giao diện theo theme màn hình | Activity hoặc themed UI context | App context không có theme cần thiết |
| Xin quyền camera | Activity/Fragment host với launcher theo lifecycle | Gọi yêu cầu quyền từ Worker/repository |
| Khởi tạo SDK analytics chỉ cần môi trường app | Application context | Truyền Activity mỗi lần mở màn hình |
| Mở camera UI của SDK cần Activity | Activity hiện hành trong phiên thao tác | Giữ Activity trong singleton sau phiên |
| Lên lịch đồng bộ bền vững | WorkManager qua app context | Coroutine/timer của Activity làm lịch chạy duy nhất |
| Điều hướng do người dùng bấm | NavController/Activity thuộc UI | Repository tự gọi `startActivity()` từ app context |
| Gửi notification | App context + NotificationManager, cấu hình quyền | Mở dialog nền để bắt người dùng chú ý |
| Register receiver cập nhật màn hình | Owner UI có cleanup theo lifecycle | Đăng ký bằng Activity rồi không unregister |
| Unit test quy tắc nghiệp vụ | Không cần Context | Đưa `Context` vào mọi use case |

Nếu có một SDK ghi "hãy truyền Context" nhưng không nói loại nào, **không đoán chỉ từ type**. Kiểm tra tài liệu, lifecycle, theme, callback và cách SDK giữ tham chiếu, rồi bọc thành adapter nhỏ để giới hạn ảnh hưởng.

## 14. Kiểm thử lỗi vòng đời trên thiết bị và trong dự án

### 14.1. Kiểm thử một trường hợp có thể tái hiện

Ứng dụng kiểm kê có màn hình `ScanActivity` và repository singleton. Hãy xây các tình huống sau:

| Mã | Tình huống | Quan sát bắt buộc |
|---|---|---|
| CTX-01 | Mở màn hình quét rồi xoay nhiều lần | Không giữ nhiều instance `ScanActivity` cũ; camera/listener cleanup đúng |
| CTX-02 | Mở dialog khi Activity đang hiện, sau đó rời màn hình | Không có callback tới muộn cố hiện dialog trên Activity đã hủy |
| CTX-03 | Dùng theme sáng/tối khác nhau, inflate dialog | Màu, kiểu chữ, style đúng context của UI đang hiển thị |
| CTX-04 | Từ chối quyền camera rồi nhập mã thủ công | Không crash; lưu phiếu thường vẫn hoạt động |
| CTX-05 | Tạo phiếu khi offline rồi đưa app về nền | DB có phiếu và outbox sau khi app được mở lại |
| CTX-06 | Tiến trình bị hệ thống thu hồi khi app ở nền | Khởi động lại được, dữ liệu đã commit vẫn còn |
| CTX-07 | Worker được chạy sau khi không còn Activity | Đồng bộ bằng app context; không hiển thị UI sai |
| CTX-08 | Gửi lại thao tác sau mất ACK | Server không nhân bản phiếu nhờ operation ID/idempotency |
| CTX-09 | Đăng ký receiver và rời màn hình | Không cập nhật View đã hủy; unregister đúng lifecycle |
| CTX-10 | Cài bản Debug và chạy Memory Profiler | Không có chuỗi singleton → Activity cũ bị giữ lâu |
| CTX-11 | Worker chạy khi phiên người dùng hết hạn | Dừng/giữ pending phù hợp; UI yêu cầu xác thực lại khi mở app |
| CTX-12 | Bản staging và production chạy song song | Context/repository/SDK không trộn dữ liệu giữa các danh tính app |

Đoạn CTX-06 cần **mô phỏng process death thật** một cách phù hợp: chuyển app ra nền rồi dùng công cụ thử nghiệm để kết thúc tiến trình; đừng nhầm việc xoay màn hình với process death. Lệnh `force-stop` do người dùng/công cụ chủ động gây ra còn có tác động đến cơ chế lên lịch nền khác việc hệ thống thu hồi tiến trình, nên báo cáo phải ghi rõ phương pháp thử.

### 14.2. Kiểm thử các lớp theo trách nhiệm

| Lớp | Kiểm thử | Điều phải xác minh |
|---|---|---|
| Domain/use case | Unit test bằng fake repository | Quy tắc nghiệp vụ đúng mà không cần `Context` |
| Repository/database | Integration test dùng database thử | Ghi transaction atomic, dữ liệu còn sau mở lại |
| ViewModel | Unit test state từ use case | Không phụ thuộc Activity, trạng thái lỗi/đã lưu/chờ đồng bộ đúng |
| UI Activity/Compose | Instrumented/UI test | Dialog/permission/theme/điều hướng theo lifecycle |
| SDK adapter | Test fake và thử thiết bị | Callback, listener, cleanup, permission và threading đúng |
| Worker | Test WorkManager và môi trường có kiểm soát | Không tham chiếu UI, retry/idempotency và đọc đúng outbox |
| End-to-end | Thiết bị thật, mất mạng, xoay và khởi động lại | Không mất dữ liệu, không leak kéo dài, không nhầm trạng thái |

**Không chỉ unit test bằng mock** rồi kết luận không có leak: việc retain context, theme và window phụ thuộc runtime Android. Ngược lại, không nên dùng instrumentation nặng cho mọi phép tính domain nhỏ nếu có thể kiểm thử thuần Kotlin.

### 14.3. Mẹo chẩn đoán theo biểu hiện

| Biểu hiện | Nghi vấn đầu tiên | Hành động kiểm tra |
|---|---|---|
| `WindowManager.BadTokenException` khi bật dialog | Dialog được mở với context không có window hoặc Activity đã hết hiệu lực | Xem callback/UI owner và thời điểm `show()`, không chuyển tất cả context thành app context |
| UI màu sắc lạ trên một màn hình | Inflate bằng app context không có theme của Activity | Kiểm tra nguồn `LayoutInflater` và wrapper theme |
| Crash khi `startActivity()` từ singleton | Non-Activity context thiếu `FLAG_ACTIVITY_NEW_TASK` hoặc giới hạn nền | Chuyển navigation về UI; nếu thật sự phù hợp, dùng task flag và tuân thủ hạn chế OS |
| RAM tăng sau nhiều lần xoay | Singleton/callback/SDK giữ Activity cũ | Xem retaining path và teardown |
| Callback cố sửa View sau khi đóng màn hình | Coroutine/listener dài hơn lifecycle UI | Hủy theo View lifecycle, không capture View lâu |
| App không khôi phục sau process death | Dữ liệu chỉ có trong Activity/ViewModel/singleton RAM | Ghi DB bền vững, khôi phục từ repository |
| Sync chỉ hoạt động khi mở màn hình | Đồng bộ chạy trong UI scope | Tách outbox và scheduler nền thích hợp |
| Permission dialog không xuất hiện | Xin quyền sai API/vòng đời, trạng thái quyền khác dự kiến | Dùng Activity Result API, kiểm tra manifest và phiên bản OS |
| Receiver vẫn gọi nhiều lần sau recreate | Đăng ký lặp, không unregister | Xác định owner và cleanup; test nhiều vòng |

## 15. Bài thực hành: sửa ứng dụng quét mã đang giữ sai Context

### Đề bài

Ứng dụng **Kiểm Kê Nhanh** trên Android cho phép quét mã bằng camera, nhập thủ công khi từ chối quyền, lưu phiếu offline và đồng bộ sau đó. Một nhóm viết:

```kotlin
object InventoryManager {
    lateinit var context: Context
    val pendingForms = mutableListOf<String>()

    fun init(activity: Activity) {
        context = activity
    }

    fun onSave(code: String) {
        pendingForms.add(code)
        AlertDialog.Builder(context)
            .setMessage("Đã lưu")
            .show()
    }
}

class ScanActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        InventoryManager.init(this)
    }
}
```

Khi người dùng xoay màn hình, rời ứng dụng rồi trở lại, nhóm quan sát RAM tăng; đôi lúc dialog hiện ở màn hình cũ và một số phiếu mất sau khi ứng dụng bị hệ điều hành kết thúc.

Hãy:

1. Chỉ ra **ít nhất sáu vấn đề** liên quan context, lifecycle, dữ liệu và UI.
2. Vẽ lại trách nhiệm của Activity/Compose, ViewModel, use case, repository, database và WorkManager.
3. Xác định nơi sử dụng `applicationContext` và nơi phải nhận Activity/host UI.
4. Giải thích vì sao chỉ thay `context = activity.applicationContext` **chưa phải** một sửa lỗi hoàn chỉnh.
5. Thiết kế hai kiểu kết quả: `SavedLocally` và `SaveFailed`; thêm trạng thái `PendingSync`.
6. Liệt kê ít nhất **bốn kịch bản kiểm thử**: xoay màn hình, quyền camera bị từ chối, offline + process death, worker chạy khi không có Activity.

### Gợi ý tự đối chiếu

**Các lỗi có thể thấy:**

- Singleton `InventoryManager` giữ mạnh Activity qua `context`.
- `AlertDialog` được tạo từ một context có thể thuộc Activity đã bị hủy.
- Logic giao diện nằm trong manager dữ liệu; không có chỗ kiểm tra trạng thái owner.
- `pendingForms` chỉ nằm ở RAM, sẽ mất khi process death.
- Không có database, transaction hoặc outbox bền vững.
- Không phân biệt “đã lưu trên thiết bị” với “đã đồng bộ”.
- Không có chính sách idempotency, retry hoặc xử lý lỗi khi gửi lên máy chủ.
- `mutableListOf` không cung cấp đồng bộ/transaction nếu nhiều luồng truy cập.
- Không có luồng xin quyền camera/fallback nhập thủ công.
- Không có cleanup hoặc cách xử lý callback tới muộn.

**Phân tách có thể làm:**

```text
ScanActivity / Compose
  - Hiển thị UI và xin quyền camera đúng lifecycle.
  - Hiển thị kết quả từ ViewModel, không lấy context từ singleton.

InventoryViewModel
  - Nhận SavePressed(code), gọi SaveInventoryUseCase.
  - Hiển thị "Đã lưu trên thiết bị" hoặc "Chưa lưu được".

SaveInventoryUseCase
  - Kiểm tra mã, quy tắc nghiệp vụ, gọi InventoryRepository.

InventoryRepositoryImpl (tạo với applicationContext)
  - transaction { save form; enqueue outbox }
  - Trả SavedLocally chỉ sau commit.

SyncWorker
  - Nhận application context, đọc outbox khi được OS chạy.
  - Retry có kiểm soát, idempotency phía server, không giữ Activity.
```

**Vì sao thay context chưa đủ?** Nếu singleton dùng `applicationContext` để tạo `AlertDialog`, lại phát sinh vấn đề **window/theme**; dữ liệu vẫn ở RAM và lỗi vòng đời chưa được xử lý. Cần đưa dialog về Activity/Compose và dữ liệu quan trọng về database, không chỉ đổi một loại context.

**Bằng chứng kiểm thử:** Memory Profiler không còn retaining path từ manager tới Activity cũ sau nhiều lần recreate; quyền camera bị từ chối vẫn nhập mã; phiếu còn sau process death; worker đồng bộ từ database độc lập với bất kỳ Activity nào; UI không báo “đã đồng bộ” trước khi server xác nhận.

## 16. Tổng kết và checklist thực tế

Trước khi truyền một `Context` vào constructor hoặc SDK, hãy hỏi:

- **Ai sở hữu đối tượng nhận context?** Nếu là singleton, database, Worker hoặc repository dài hạn, thường dùng `applicationContext`.
- **Có cần UI/window/theme/permission host không?** Nếu có, dùng Activity/Fragment hoặc host UI phù hợp và **không giữ quá vòng đời**.
- **Callback có đến sau khi màn hình bị hủy không?** Nếu có, phải giới hạn scope, hủy đăng ký hoặc chuyển kết quả thành state có thể khôi phục.
- **Dữ liệu có cần sống qua process death không?** Nếu có, commit vào lưu trữ bền vững trước khi báo “đã lưu”; không cất duy nhất trong singleton/ViewModel.
- **Tác vụ có cần tiếp tục sau khi rời màn hình không?** Nếu có, tách khỏi UI, dùng scheduler hợp lệ và outbox; không hứa một thời điểm chạy nền tuyệt đối.
- **Có giới hạn quyền hoặc SDK nền tảng không?** UI xin quyền và có nhánh từ chối; worker/data không tự ép mở giao diện.
- **Đã kiểm thử trên thiết bị thật chưa?** Xoay, chuyển nền, lifecycle callback, theme, memory, permission và process death không thể xác nhận đầy đủ bằng một unit test thuần JVM.

**Điểm cần nhớ:** `Application context` thích hợp cho những phụ thuộc ứng dụng sống dài nhưng **không phải một Activity thay thế**; `Activity context` thích hợp cho UI/theme/window nhưng **không được lưu lâu trong singleton**. Chọn context theo **trách nhiệm và vòng đời của thao tác**, đồng thời đặt dữ liệu quan trọng vào nơi lưu bền vững và để hệ điều hành điều phối công việc nền. Cách tổ chức này làm ứng dụng Android ít rò rỉ, dễ kiểm thử và đáng tin cậy hơn khi chuyển trạng thái, bị thu hồi tiến trình hoặc gặp mạng không ổn định.
