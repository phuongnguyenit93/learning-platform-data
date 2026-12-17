# Tổ chức dependency injection bằng Hilt theo phạm vi sống

**Chương:** Kiến trúc ứng dụng  
**Học phần:** `ANDROID_APPLICATION_DEVELOPMENT` — Xây dựng ứng dụng Android bằng Kotlin và Jetpack Compose.  
**Trọng tâm:** Tổ chức các đối tượng của ứng dụng bằng Hilt, chọn component và scope theo **chủ sở hữu thực tế**, tránh tạo trùng hoặc giữ tài nguyên quá lâu, đồng thời đưa repository vào ViewModel, Room và WorkManager đúng vòng đời.

Khi ứng dụng Android phát triển từ một màn hình Compose thành nhiều tính năng có ViewModel, Room, API mạng và đồng bộ offline, việc tự khởi tạo phụ thuộc tại từng nơi dễ gây ra các vấn đề: hai ViewModel dùng hai repository trong bộ nhớ khác nhau, mỗi màn hình mở lại tạo một database mới, một singleton giữ `Activity` đã bị hủy, hoặc một đối tượng đáng ra riêng cho mỗi màn hình lại bị chia sẻ toàn ứng dụng.

**Dependency injection (DI)** giúp khai báo *đối tượng này cần gì* thay vì để nó tự tìm và tạo mọi thứ. **Hilt** xây dựng trên Dagger và tích hợp với vòng đời Android. Tuy nhiên, Hilt không tự chọn scope nghiệp vụ thay lập trình viên: bạn phải quyết định **đối tượng cần được chia sẻ với ai, trong bao lâu và khi nào được hủy**.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt dependency, DI container, binding, component và scope trong Hilt.
2. Cấu hình Hilt cho dự án Kotlin/Compose bằng `@HiltAndroidApp`, `@AndroidEntryPoint`, `@Inject` và trình xử lý annotation KSP.
3. So sánh `@Singleton`, `@ActivityRetainedScoped`, `@ViewModelScoped`, `@ActivityScoped`, `@FragmentScoped`, `@ViewScoped` và `@ServiceScoped`.
4. Dùng constructor injection cho lớp thông thường, `@Binds` cho interface và `@Provides` cho đối tượng cần factory như Room database.
5. Tạo `@HiltViewModel` với repository, `SavedStateHandle` và Compose `hiltViewModel()`; xác định ViewModel thuộc Activity hay Navigation back stack entry.
6. Tổ chức phạm vi phụ thuộc cho Room, tác vụ đồng bộ WorkManager và coroutine mà không giữ `Activity Context` trong đối tượng toàn ứng dụng.
7. Sử dụng qualifier khi có nhiều dependency cùng kiểu và kiểm thử bằng fake thay vì lệ thuộc Hilt cho mọi unit test.
8. Chẩn đoán lỗi compilation Hilt thường gặp do scope, binding hoặc component hierarchy.

**Kiến thức đầu vào:** Kotlin class/interface, constructor, coroutine, ViewModel, StateFlow và một màn hình Compose cơ bản. Các ví dụ giả định dự án Android Studio đã được cấu hình Kotlin và Compose.

## 2. Dependency injection giải quyết vấn đề gì?

Giả sử màn hình danh sách bài học cần repository:

```kotlin
class LessonsViewModel : ViewModel() {
    private val repository = InMemoryLessonRepository()
}
```

Với cách này, ViewModel **tự quyết định triển khai repository**. Khi cần thay bằng Room, mock để test hoặc chia sẻ dữ liệu giữa hai ViewModel, bạn phải sửa code bên trong lớp. Một cách tốt hơn:

```kotlin
class LessonsViewModel(
    private val repository: LessonRepository
) : ViewModel()
```

ViewModel chỉ biết **hợp đồng** `LessonRepository`; đối tượng bên ngoài cấp triển khai tại lúc tạo ViewModel. Hilt tự thực hiện phần lắp ráp đó dựa trên những binding đã khai báo.

### 2.1. Từ constructor injection đến đồ thị phụ thuộc

```text
LessonsRoute (Compose)
       |
       v
LessonsViewModel
       |
       v
LessonRepository (interface)
       |
       v
RoomLessonRepository
       |
       +----------> LessonDao
                        |
                        v
                    AppDatabase
                        |
                        v
               Application Context
```

Đây là **đồ thị phụ thuộc** (*dependency graph*). Những đối tượng trên được tạo theo nhu cầu, nhưng **không phải tất cả đều nên có cùng thời gian sống**:

- `LessonsViewModel` sống theo owner của màn hình.
- Một phiên chỉnh sửa nháp có thể chỉ cần sống theo **một ViewModel**.
- `AppDatabase` nên được tạo một lần trong **tiến trình ứng dụng**, không phải mỗi lần mở trang.
- Một đối tượng điều khiển animation gắn trực tiếp với Activity/View không nên bị giữ trong singleton.

### 2.2. Các thuật ngữ cần phân biệt

| Thuật ngữ | Ý nghĩa thực tế |
| --- | --- |
| **Dependency** | Đối tượng được một lớp khác cần để hoạt động, ví dụ `LessonRepository`. |
| **Binding** | Quy tắc Hilt/Dagger dùng để lấy một kiểu: constructor `@Inject`, `@Binds` hoặc `@Provides`. |
| **Component** | Container quản lý tập binding và mối quan hệ cha–con, ví dụ `ViewModelComponent`. |
| **Scope** | Quy tắc tái sử dụng **một instance trong một instance component** tương ứng. |
| **Unscoped** | Binding không có scope; Hilt/Dagger có thể tạo instance mới cho mỗi lần được yêu cầu. |
| **Qualifier** | Nhãn phân biệt các binding có **cùng kiểu** nhưng khác chức năng, ví dụ dispatcher IO và Default. |

**Quan trọng:** `@Singleton` không biến một lớp thành “biến toàn cục tồn tại vĩnh viễn”. Nó chỉ yêu cầu chia sẻ instance trong **một `SingletonComponent` của tiến trình hiện tại**. Khi tiến trình bị hệ điều hành kết thúc rồi khởi động lại, những đối tượng trong RAM phải được tạo lại.

## 3. Hilt component hierarchy: ai nhìn thấy binding của ai?

Hilt sinh các component bám theo vòng đời Android. Mô hình chính:

```text
SingletonComponent                 (Application / tiến trình)
├── ActivityRetainedComponent      (một Activity logic qua config change)
│   ├── ViewModelComponent         (một ViewModel)
│   └── ActivityComponent          (một instance Activity)
│       ├── FragmentComponent      (một Fragment)
│       │   └── ViewWithFragmentComponent
│       └── ViewComponent
└── ServiceComponent               (một Service)
```

Một binding được khai báo trong **component cha** có thể được dùng bởi các component **con**. Chiều ngược lại không đúng: một singleton không thể yêu cầu trực tiếp binding chỉ có trong `ActivityComponent`, và một `ViewModelComponent` không tự nhìn thấy binding ở `ActivityComponent` vì hai component thuộc các nhánh anh em.

### 3.1. Bảng vòng đời và scope

| Component | Scope gắn với component | Khi nào được tạo/hủy về mặt logic? | Ví dụ phù hợp |
| --- | --- | --- | --- |
| `SingletonComponent` | `@Singleton` | Theo `Application` của tiến trình. | Room database, API client cấu hình dùng chung. |
| `ActivityRetainedComponent` | `@ActivityRetainedScoped` | Tạo với Activity logic lần đầu; **giữ qua thay đổi cấu hình**, hủy khi Activity thực sự kết thúc. | Bộ điều phối trạng thái dùng chung cho nhiều ViewModel của cùng Activity. |
| `ViewModelComponent` | `@ViewModelScoped` | Tạo khi ViewModel được tạo; hủy khi ViewModel được clear. | Session chỉnh sửa riêng theo màn hình/ViewModel. |
| `ActivityComponent` | `@ActivityScoped` | Theo **một instance Activity** từ tạo đến hủy. | Bộ hỗ trợ UI gắn với Activity hiện tại. |
| `FragmentComponent` | `@FragmentScoped` | Theo vòng đời instance Fragment. | Bộ điều phối dành riêng cho Fragment. |
| `ViewComponent` | `@ViewScoped` | Theo một instance View. | Adapter/hỗ trợ gắn với View cụ thể. |
| `ViewWithFragmentComponent` | `@ViewScoped` | Theo View dùng `@WithFragmentBindings`. | Custom View cần binding có ở Fragment parent. |
| `ServiceComponent` | `@ServiceScoped` | Theo một instance Service. | Tài nguyên gắn với vòng đời Service. |

Một `BroadcastReceiver` được Hilt inject thông qua binding ở `SingletonComponent`, **không** có component receiver riêng. Không có `@ComposableScoped` mặc định cho từng composable; Compose sử dụng component của Activity/ViewModel/Navigation owner cùng những công cụ state và effect phù hợp.

### 3.2. Ba phạm vi dễ nhầm nhất

Giả sử ứng dụng có một Activity chứa hai ViewModel: `LessonsViewModel` và `ProfileViewModel`.

```text
Lần mở Activity A
  ActivityRetainedComponent #A
       |                       |
       +-- ViewModelComponent #Lessons
       |      -> DraftSession instance #1
       |
       +-- ViewModelComponent #Profile
              -> DraftSession instance #2

Xoay màn hình:
  Activity A cũ bị hủy -> ActivityComponent cũ mất
  Activity A mới được tạo -> ActivityComponent mới
  ActivityRetainedComponent #A vẫn được giữ
  Các ViewModel được giữ lại và tiếp tục dùng dependency cũ
  (nếu ViewModelStoreOwner tương ứng vẫn được giữ)

Rời Activity thực sự / pop navigation destination:
  ViewModel tương ứng được clear -> ViewModelComponent mất
  Khi Activity logic kết thúc -> ActivityRetainedComponent mất
```

**So sánh:**

- `@ViewModelScoped`: một instance cho **mỗi ViewModel**; hai ViewModel khác nhau không mặc định chia sẻ instance.
- `@ActivityRetainedScoped`: một instance cho **một Activity logic**, có thể dùng chung giữa các ViewModel của Activity ấy và tồn tại qua config change.
- `@ActivityScoped`: một instance cho **mỗi Activity object**, bị tạo mới khi Activity được tái tạo do xoay màn hình.

Khi dùng Compose Navigation, một ViewModel thường được gắn vào `NavBackStackEntry`. Nó có thể bị clear khi entry đó được loại khỏi back stack, **không** phải mỗi lần composable recompose.

### 3.3. Không gắn scope nếu không cần

Hilt cho phép **unscoped binding**, và đó là lựa chọn hợp lý cho đối tượng nhẹ, không có state cần chia sẻ. Ví dụ một lớp `FormatLessonTitle` chỉ biến đổi chuỗi:

```kotlin
class FormatLessonTitle @Inject constructor() {
    operator fun invoke(raw: String): String = raw.trim()
}
```

Không cần `@Singleton` chỉ vì lớp này được dùng ở nhiều nơi. Scope làm tăng khả năng chia sẻ instance, đồng thời có thể tăng thời gian giữ tài nguyên và rủi ro giữ nhầm state.

**Quy tắc chọn scope:** dùng phạm vi **hẹp nhất nhưng đủ dài** cho mục đích chia sẻ thực tế. Một dependency được inject vào một đối tượng dài hạn phải hợp lệ khi owner ngắn hạn đã bị hủy.

## 4. Thiết lập Hilt trong dự án Kotlin + Compose

### 4.1. Gradle: plugin và trình xử lý annotation

Ở project root, cấu hình plugin Hilt và KSP tương thích với phiên bản Kotlin của dự án. Ví dụ khi project dùng **Gradle Version Catalog**:

```kotlin
// Root build.gradle.kts — ví dụ phần plugin Hilt/KSP.
plugins {
    alias(libs.plugins.hilt.android) apply false
    alias(libs.plugins.ksp) apply false
}
```

Trong module app:

```kotlin
// app/build.gradle.kts — đoạn minh họa.
plugins {
    alias(libs.plugins.android.application)
    alias(libs.plugins.kotlin.android)
    alias(libs.plugins.hilt.android)
    alias(libs.plugins.ksp)
}

dependencies {
    implementation(libs.hilt.android)
    ksp(libs.hilt.compiler)

    // hiltViewModel() thuộc artifact Compose Hilt đời mới.
    implementation(libs.androidx.hilt.lifecycle.viewmodel.compose)

    // Những dependency Compose, Lifecycle và Coroutines khác
    // tiếp tục dùng cấu hình hiện có của dự án.
}
```

Các alias `libs.*` trong ví dụ **phải được khai báo trong `gradle/libs.versions.toml` của dự án**; tên alias không phải thuộc tính tự có của mọi project. Với artifact mặc định:

| Tác dụng | Artifact/plugin |
| --- | --- |
| Plugin Gradle Hilt | `com.google.dagger.hilt.android` |
| Plugin KSP | `com.google.devtools.ksp` |
| Hilt runtime | `com.google.dagger:hilt-android` |
| Hilt processor | `com.google.dagger:hilt-compiler` qua `ksp(...)` |
| Hilt ViewModel cho Compose (AndroidX 1.3+) | `androidx.hilt:hilt-lifecycle-viewmodel-compose` |

**Lưu ý về API hiện hành:** Từ AndroidX Hilt **1.3.0**, `hiltViewModel()` được đưa vào artifact `hilt-lifecycle-viewmodel-compose` với package `androidx.hilt.lifecycle.viewmodel.compose`. Các tài liệu hoặc codebase cũ có thể dùng `androidx.hilt.navigation.compose.hiltViewModel` và artifact `hilt-navigation-compose`; đừng trộn import và dependency không tương thích. Xem [release notes AndroidX Hilt](https://developer.android.com/jetpack/androidx/releases/hilt) khi chọn phiên bản. KSP phải phù hợp với Kotlin và Android Gradle Plugin mà dự án đang chạy.

### 4.2. Application là gốc dependency graph

Tạo lớp `LearningApplication.kt`:

```kotlin
package com.example.learning

import android.app.Application
import dagger.hilt.android.HiltAndroidApp

@HiltAndroidApp
class LearningApplication : Application()
```

Khai báo trong `AndroidManifest.xml`:

```xml
<application
    android:name=".LearningApplication"
    android:label="@string/app_name">
    <!-- Các activity và cấu hình khác của ứng dụng. -->
</application>
```

Một ứng dụng Hilt bình thường có **một Application được đánh dấu `@HiltAndroidApp`**. Nếu đã có Application custom, hãy thêm annotation vào lớp đang sử dụng thay vì tạo hai Application cạnh tranh.

### 4.3. AndroidEntryPoint cho điểm vào Android

```kotlin
package com.example.learning

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.compose.material3.MaterialTheme
import dagger.hilt.android.AndroidEntryPoint

@AndroidEntryPoint
class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContent {
            MaterialTheme {
                LessonsRoute()
            }
        }
    }
}
```

Không cần đánh dấu `@AndroidEntryPoint` lên từng composable: đó là hàm Kotlin chạy trong UI. Trong ứng dụng Compose một Activity, `MainActivity` là điểm vào Android; `@HiltViewModel` giúp tạo ViewModel qua factory tương ứng. Đối với Fragment, Activity chứa nó cũng cần được hỗ trợ bằng `@AndroidEntryPoint`.

## 5. Constructor injection và interface binding

Đây là ví dụ end-to-end **độc lập mạng và Room** để tập trung vào vòng đời. Tạo các tệp trong cùng package `com.example.learning` rồi đổi package theo dự án của bạn.

### 5.1. Model và hợp đồng repository

```kotlin
package com.example.learning

import kotlinx.coroutines.flow.Flow

data class Lesson(
    val id: String,
    val title: String,
    val completed: Boolean
)

interface LessonRepository {
    fun observeLessons(): Flow<List<Lesson>>
    suspend fun markCompleted(id: String)
}
```

`LessonRepository` không phụ thuộc Hilt, Compose hoặc công nghệ lưu trữ. Điều này cho phép UI test/unit test thay implementation bằng fake.

### 5.2. Implementation in-memory với constructor injection

```kotlin
package com.example.learning

import javax.inject.Inject
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update

class InMemoryLessonRepository @Inject constructor() : LessonRepository {
    private val state = MutableStateFlow(
        listOf(
            Lesson("kotlin", "Kotlin thực hành", false),
            Lesson("compose", "Jetpack Compose", false),
            Lesson("room", "Room và lưu trữ", false)
        )
    )

    override fun observeLessons() = state.asStateFlow()

    override suspend fun markCompleted(id: String) {
        delay(250) // Giả lập công việc suspend, không chặn main thread.
        state.update { lessons ->
            lessons.map { lesson ->
                if (lesson.id == id) {
                    lesson.copy(completed = true)
                } else {
                    lesson
                }
            }
        }
    }
}
```

Vì constructor có `@Inject`, Hilt biết cách tạo `InMemoryLessonRepository`. Nhưng Hilt **chưa biết** rằng khi ai đó yêu cầu kiểu `LessonRepository`, nó phải chọn implementation này; đó là nhiệm vụ của `@Binds`.

### 5.3. Module ánh xạ interface sang implementation

```kotlin
package com.example.learning

import dagger.Binds
import dagger.Module
import dagger.hilt.InstallIn
import dagger.hilt.components.SingletonComponent
import javax.inject.Singleton

@Module
@InstallIn(SingletonComponent::class)
abstract class LessonRepositoryModule {
    @Binds
    @Singleton
    abstract fun bindLessonRepository(
        implementation: InMemoryLessonRepository
    ): LessonRepository
}
```

Ở đây:

1. `@Module` khai báo tập binding.
2. `@InstallIn(SingletonComponent::class)` đặt binding trong phạm vi application component, để ViewModel, Activity và Worker có thể yêu cầu nó.
3. `@Binds` nói “cung cấp `LessonRepository` bằng `InMemoryLessonRepository`”.
4. `@Singleton` **trên binding interface** quy định một instance `LessonRepository` được tái sử dụng trong một `SingletonComponent`.

Lưu ý: khi injection trực tiếp kiểu **`InMemoryLessonRepository`** thay vì interface `LessonRepository`, bạn đang yêu cầu một binding **khác**. Trong ví dụ, binding của concrete class vẫn unscoped; muốn tất cả nơi dùng cùng một instance, hãy thống nhất inject **interface**, hoặc thiết kế scope/binding concrete rõ ràng. Tránh gắn thêm cùng scope một cách tùy tiện khi không hiểu quan hệ alias.

**Không dùng `@Provides` để trả về một implementation mà constructor Hilt đã tạo được nếu `@Binds` đủ đáp ứng.** `@Binds` là khai báo đơn giản, không cần thực thi hàm factory.

## 6. HiltViewModel + Compose: một luồng nghiệp vụ hoàn chỉnh

### 6.1. ViewModel nhận dependency qua constructor

```kotlin
package com.example.learning

import androidx.lifecycle.SavedStateHandle
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import dagger.hilt.android.lifecycle.HiltViewModel
import java.io.IOException
import javax.inject.Inject
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.stateIn
import kotlinx.coroutines.launch

@HiltViewModel
class LessonsViewModel @Inject constructor(
    private val repository: LessonRepository,
    private val savedStateHandle: SavedStateHandle
) : ViewModel() {

    val lessons = repository.observeLessons().stateIn(
        scope = viewModelScope,
        started = SharingStarted.WhileSubscribed(5_000),
        initialValue = emptyList()
    )

    private val _message = MutableStateFlow<String?>(null)
    val message = _message.asStateFlow()

    // Nếu Navigation cung cấp tham số "lessonId", có thể lấy từ SavedStateHandle.
    val openedLessonId: String? = savedStateHandle["lessonId"]

    fun markCompleted(id: String) {
        viewModelScope.launch {
            try {
                repository.markCompleted(id)
                _message.value = "Đã đánh dấu bài học"
            } catch (error: IOException) {
                _message.value = error.message ?: "Không thể lưu tiến độ"
            }
        }
    }
}
```

`@HiltViewModel` kết hợp `@Inject constructor` cho phép factory Hilt tạo ViewModel cùng dependency; không cần bạn tự viết ViewModel factory chỉ để truyền repository. `SavedStateHandle` được Hilt cung cấp trong `ViewModelComponent` phù hợp.

`viewModelScope` quản lý coroutine theo ViewModel, **khác** với Hilt scope: `@ViewModelScoped` quyết định instance của dependency có được chia sẻ trong ViewModel hay không; `viewModelScope` quyết định coroutine được hủy khi ViewModel clear. Hai cơ chế cùng bám một owner nhưng giải quyết hai vấn đề khác nhau.

`SharingStarted.WhileSubscribed(5_000)` cho phép upstream Flow ngừng thu thập sau khoảng 5 giây không còn subscriber; việc này **không** làm Hilt hủy repository hoặc `SingletonComponent`.

### 6.2. Compose nhận ViewModel qua hiltViewModel

```kotlin
package com.example.learning

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.Button
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import androidx.hilt.lifecycle.viewmodel.compose.hiltViewModel
import androidx.lifecycle.compose.collectAsStateWithLifecycle

@Composable
fun LessonsRoute(
    viewModel: LessonsViewModel = hiltViewModel()
) {
    val lessons by viewModel.lessons.collectAsStateWithLifecycle()
    val message by viewModel.message.collectAsStateWithLifecycle()

    Column(modifier = Modifier.padding(16.dp)) {
        message?.let { Text(it) }

        LazyColumn(
            verticalArrangement = Arrangement.spacedBy(8.dp)
        ) {
            items(
                items = lessons,
                key = { it.id }
            ) { lesson ->
                Column(modifier = Modifier.fillMaxWidth()) {
                    Text(lesson.title)
                    Button(
                        onClick = {
                            viewModel.markCompleted(lesson.id)
                        },
                        enabled = !lesson.completed
                    ) {
                        Text(
                            if (lesson.completed) "Đã học"
                            else "Đánh dấu đã học"
                        )
                    }
                }
            }
        }
    }
}
```

**Luồng chạy:**

```text
MainActivity (@AndroidEntryPoint)
  -> LessonsRoute()
  -> hiltViewModel<LessonsViewModel>()
       -> Hilt tạo ViewModel qua constructor
          -> Hilt cung cấp LessonRepository
              -> binding @Binds trả InMemoryLessonRepository @Singleton
  -> StateFlow danh sách -> collectAsStateWithLifecycle -> UI
  -> người dùng bấm "Đánh dấu đã học"
       -> ViewModel.viewModelScope
       -> repository.markCompleted()
       -> Flow phát danh sách mới
       -> Compose recompose (KHÔNG tự gọi markCompleted lần nữa)
```

Nếu bấm nút mà composable chỉ recompose, Hilt **không tạo lại repository theo mỗi lần render**. Việc tạo hay tái sử dụng dependency được quyết định bởi owner/component và scope của binding, không bởi số lần gọi `@Composable`.

### 6.3. ViewModel thuộc owner nào?

`hiltViewModel()` lấy ViewModel theo `ViewModelStoreOwner` hiện tại. Khi có Navigation Compose:

```kotlin
NavHost(
    navController = navController,
    startDestination = "lessons"
) {
    composable("lessons") { backStackEntry ->
        val vm: LessonsViewModel = hiltViewModel(backStackEntry)
        LessonsRoute(viewModel = vm)
    }
}
```

Đoạn trên là phần minh họa **đặt trong một composable đã có `navController`**, không phải file độc lập; import `NavHost` và `composable` từ Navigation Compose. Khi truyền `backStackEntry`, owner là destination tương ứng. Nếu một ViewModel cần dùng chung cho nhiều destination trong **cùng navigation graph**, hãy chọn `ViewModelStoreOwner` của graph đó có chủ đích, thay vì chỉ gọi `hiltViewModel()` ở mỗi màn hình rồi kỳ vọng các instance là một.

Một ViewModel có thể được giữ lại qua thay đổi cấu hình nếu owner tương ứng còn sống. Khi entry bị pop và ViewModel clear, `ViewModelComponent` bị hủy, nhưng repository `@Singleton` của ví dụ vẫn tồn tại trong tiến trình.

## 7. ViewModelScoped: chia sẻ trong một ViewModel, tách giữa các ViewModel

Một tình huống khác với repository toàn ứng dụng là **bản nháp riêng của một màn hình chỉnh sửa**. Hai use case của cùng ViewModel cần thấy cùng bản nháp, nhưng ViewModel của màn hình khác không được thấy bản nháp đó.

### 7.1. Dependency mang state theo màn hình

```kotlin
package com.example.learning

import dagger.hilt.android.scopes.ViewModelScoped
import javax.inject.Inject

@ViewModelScoped
class DraftBuffer @Inject constructor() {
    var text: String = ""
}

class UpdateDraft @Inject constructor(
    private val buffer: DraftBuffer
) {
    fun execute(value: String) {
        buffer.text = value
    }
}

class ReadDraft @Inject constructor(
    private val buffer: DraftBuffer
) {
    fun execute(): String = buffer.text
}
```

Cả `UpdateDraft` và `ReadDraft` đều nhận `DraftBuffer`. Vì `DraftBuffer` có `@ViewModelScoped`, khi hai use case được inject vào **cùng một `ViewModelComponent`**, chúng sẽ nhận **cùng một DraftBuffer**. Nếu có ViewModel khác cùng kiểu hoặc khác kiểu nhưng thuộc một `ViewModelComponent` khác, nó nhận DraftBuffer khác.

### 7.2. Inject hai use case vào một ViewModel

```kotlin
package com.example.learning

import androidx.lifecycle.ViewModel
import dagger.hilt.android.lifecycle.HiltViewModel
import javax.inject.Inject

@HiltViewModel
class DraftViewModel @Inject constructor(
    private val updateDraft: UpdateDraft,
    private val readDraft: ReadDraft
) : ViewModel() {

    fun onTextChanged(text: String) {
        updateDraft.execute(text)
    }

    fun currentDraft(): String = readDraft.execute()
}
```

Ví dụ dùng biến `text` thuần để làm rõ **identity của dependency**, không nhằm thay thế Compose state. Với UI thật, bản nháp nên được đưa vào `StateFlow`/Compose state để cập nhật giao diện; muốn phục hồi sau process death, cần `SavedStateHandle` hoặc lưu bền vững. `@ViewModelScoped` **chỉ giữ instance khi ViewModel còn sống**, không phải cơ chế lưu trữ lâu dài.

### 7.3. ViewModelScoped với SavedStateHandle

Khi một đối tượng phục vụ **một destination** cần biết tham số điều hướng, có thể cung cấp qua `ViewModelComponent`:

```kotlin
import androidx.lifecycle.SavedStateHandle
import dagger.Module
import dagger.Provides
import dagger.hilt.InstallIn
import dagger.hilt.android.components.ViewModelComponent
import dagger.hilt.android.scopes.ViewModelScoped

data class LessonSelection(val lessonId: String)

@Module
@InstallIn(ViewModelComponent::class)
object SelectionModule {
    @Provides
    @ViewModelScoped
    fun provideSelection(
        handle: SavedStateHandle
    ): LessonSelection =
        LessonSelection(
            lessonId = checkNotNull(handle["lessonId"]) {
                "Destination cần tham số lessonId"
            }
        )
}
```

Trong ví dụ, `lessonId` phải là key thật sự được destination/ViewModel cung cấp. Nếu màn hình không có tham số này, đừng dùng `checkNotNull` như “mẹo” cho mọi trang; hãy định nghĩa hợp đồng route đúng, xử lý optional argument hoặc dùng mặc định phù hợp. `LessonSelection` sống theo ViewModel và có thể được dùng chung bởi nhiều dependency trong cùng `ViewModelComponent`.

**Không cài module `SelectionModule` vào `SingletonComponent`** chỉ để “dễ inject”: `SavedStateHandle` thuộc ViewModel, không có trong singleton graph.

## 8. ActivityRetainedScoped khác ActivityScoped như thế nào?

Khi xoay màn hình, Android có thể hủy Activity hiện tại và tạo Activity mới. Đây là điểm kiểm tra tốt để phân biệt scope.

```kotlin
import dagger.hilt.android.scopes.ActivityRetainedScoped
import dagger.hilt.android.scopes.ActivityScoped
import javax.inject.Inject

@ActivityRetainedScoped
class SharedScreenCoordinator @Inject constructor() {
    val identity: Any = Any()
}

@ActivityScoped
class ActivityUiAdapter @Inject constructor() {
    val identity: Any = Any()
}
```

| Tình huống | `SharedScreenCoordinator` | `ActivityUiAdapter` |
| --- | --- | --- |
| Yêu cầu nhiều lần trong cùng component | Cùng instance | Cùng instance |
| Xoay Activity (config change có recreate) | **Thường cùng instance** vì retained component còn sống | **Instance mới** cho Activity mới |
| Activity kết thúc thực sự | Instance mất theo retained component | Instance mất theo Activity |
| Mở Activity độc lập khác | Retained component khác, instance khác | Activity component khác, instance khác |
| Process death | Không bảo toàn instance | Không bảo toàn instance |

`SharedScreenCoordinator` không giữ tham chiếu đến `Activity` hoặc `View`. Đó là điều kiện quan trọng khi object sống qua việc Activity cũ bị destroy. Nếu cần context cấp Activity cho một đối tượng chỉ sống cùng Activity, dùng `@ActivityContext` trong phạm vi phù hợp; nếu cần context dài hạn cho database hoặc client, dùng `@ApplicationContext`.

**Cảnh báo về thứ bậc:** `@ActivityScoped` nằm trong `ActivityComponent`; ViewModel thuộc `ViewModelComponent` **không thể yêu cầu trực tiếp** Activity scoped binding. ViewModel cũng không nên phụ thuộc một Activity instance cụ thể, vì ViewModel có thể sống qua config change.

## 9. @Provides, Room và Android Context: trường hợp không tự tạo bằng @Inject

Hilt không thể tự thêm `@Inject constructor` vào lớp thư viện bên ngoài như `RoomDatabase`. Dùng `@Provides` trong một Hilt module để mô tả cách tạo:

### 9.1. Entity, DAO và Database

```kotlin
package com.example.learning

import androidx.room.Dao
import androidx.room.Database
import androidx.room.Entity
import androidx.room.PrimaryKey
import androidx.room.Query
import androidx.room.RoomDatabase
import kotlinx.coroutines.flow.Flow

@Entity(tableName = "lessons")
data class LessonEntity(
    @PrimaryKey val id: String,
    val title: String,
    val completed: Boolean
)

@Dao
interface LessonDao {
    @Query("SELECT * FROM lessons ORDER BY title")
    fun observeAll(): Flow<List<LessonEntity>>

    @Query("UPDATE lessons SET completed = 1 WHERE id = :id")
    suspend fun markCompleted(id: String)
}

@Database(
    entities = [LessonEntity::class],
    version = 1,
    exportSchema = true
)
abstract class LearningDatabase : RoomDatabase() {
    abstract fun lessonDao(): LessonDao
}
```

### 9.2. Module cung cấp database và DAO

```kotlin
package com.example.learning

import android.content.Context
import androidx.room.Room
import dagger.Module
import dagger.Provides
import dagger.hilt.InstallIn
import dagger.hilt.android.qualifiers.ApplicationContext
import dagger.hilt.components.SingletonComponent
import javax.inject.Singleton

@Module
@InstallIn(SingletonComponent::class)
object DatabaseModule {
    @Provides
    @Singleton
    fun provideDatabase(
        @ApplicationContext context: Context
    ): LearningDatabase =
        Room.databaseBuilder(
            context,
            LearningDatabase::class.java,
            "learning.db"
        ).build()

    @Provides
    fun provideLessonDao(
        database: LearningDatabase
    ): LessonDao = database.lessonDao()
}
```

**Vì sao `LearningDatabase` có `@Singleton`?** Một instance Room database dùng chung trong tiến trình quản lý kết nối và nguồn dữ liệu, tránh tạo nhiều database object không cần thiết. Tuy nhiên singleton **không** thay thế storage bền vững: dữ liệu trên đĩa do Room quản lý, còn instance database trong RAM vẫn bị tạo lại sau process death.

`LessonDao` không bắt buộc gắn `@Singleton` riêng vì được lấy từ database đã có scope. Nếu muốn gắn scope cho DAO, phải đảm bảo dùng đúng component và có lý do rõ ràng.

**Quan trọng về Context:** `@ApplicationContext` phù hợp vì database có thể sống lâu hơn Activity. Không inject `@ActivityContext` vào singleton database/repository; nếu giữ Activity trong một singleton sẽ có nguy cơ leak khi Activity bị hủy.

### 9.3. Thay repository in-memory bằng repository dùng Room

```kotlin
package com.example.learning

import javax.inject.Inject
import kotlinx.coroutines.flow.map

class RoomLessonRepository @Inject constructor(
    private val dao: LessonDao
) : LessonRepository {
    override fun observeLessons() =
        dao.observeAll().map { entities ->
            entities.map { entity ->
                Lesson(
                    id = entity.id,
                    title = entity.title,
                    completed = entity.completed
                )
            }
        }

    override suspend fun markCompleted(id: String) {
        dao.markCompleted(id)
    }
}
```

Thay **duy nhất** binding `LessonRepository` ở mục 5.3:

```kotlin
@Module
@InstallIn(SingletonComponent::class)
abstract class LessonRepositoryModule {
    @Binds
    @Singleton
    abstract fun bindLessonRepository(
        implementation: RoomLessonRepository
    ): LessonRepository
}
```

**Không giữ đồng thời hai module cùng cung cấp `LessonRepository` mà không có qualifier**, vì Hilt/Dagger sẽ báo **duplicate bindings**. Đây là thao tác **thay thế** implementation cho cùng hợp đồng; code ViewModel/Compose ở mục 6 không cần thay đổi.

Nếu chạy ví dụ Room độc lập, database bắt đầu trống; cần thêm thao tác seed hoặc màn hình tạo bài học để có dữ liệu hiển thị. Ví dụ ở mục 5 dùng in-memory để lập tức có ba bài; ví dụ Room ở đây nhằm minh họa cấu trúc DI và khả năng thay thế source of truth.

### 9.4. Module phạm vi theo mục đích

Không phải mọi `@Provides` đều phải cài vào `SingletonComponent`. Câu hỏi đúng là: ai phải được phép yêu cầu binding?

- Database, dispatcher, API client cấu hình dùng chung: thường ở `SingletonComponent`.
- Một dependency cần `SavedStateHandle`: ở `ViewModelComponent`.
- Một bộ hỗ trợ view dùng `Activity`/`Fragment`: ở component UI tương ứng.

Binding ở component **cha** được các component con yêu cầu, không có nghĩa mọi binding ở cha cần gắn `@Singleton`. **Vị trí `@InstallIn`** và **scope annotation** là hai quyết định độc lập.

## 10. Qualifier: hai đối tượng cùng kiểu nhưng khác mục đích

Nếu một class cần hai `CoroutineDispatcher`, Hilt không thể tự suy đoán khi nào dùng IO, khi nào dùng Default.

### 10.1. Định nghĩa annotation phân biệt

```kotlin
package com.example.learning

import javax.inject.Qualifier

@Qualifier
@Retention(AnnotationRetention.BINARY)
annotation class IoDispatcher

@Qualifier
@Retention(AnnotationRetention.BINARY)
annotation class DefaultDispatcher
```

### 10.2. Module cấp dispatcher

```kotlin
package com.example.learning

import dagger.Module
import dagger.Provides
import dagger.hilt.InstallIn
import dagger.hilt.components.SingletonComponent
import kotlinx.coroutines.CoroutineDispatcher
import kotlinx.coroutines.Dispatchers

@Module
@InstallIn(SingletonComponent::class)
object DispatcherModule {
    @Provides
    @IoDispatcher
    fun provideIo(): CoroutineDispatcher = Dispatchers.IO

    @Provides
    @DefaultDispatcher
    fun provideDefault(): CoroutineDispatcher = Dispatchers.Default
}
```

### 10.3. Inject đúng dispatcher

```kotlin
import kotlinx.coroutines.CoroutineDispatcher
import kotlinx.coroutines.withContext
import javax.inject.Inject

class FileImportRepository @Inject constructor(
    @IoDispatcher private val ioDispatcher: CoroutineDispatcher
) {
    suspend fun readBlockingFile(): String =
        withContext(ioDispatcher) {
            // Minh họa: thay bằng API I/O đồng bộ thực tế của dự án.
            "Nội dung file"
        }
}
```

Qualifier không làm dispatcher trở thành singleton và không tạo coroutine scope mới; nó chỉ giúp chọn **đúng binding theo tên mục đích**. Trong ví dụ nhỏ này, `Dispatchers.IO` là đối tượng được Kotlin Coroutines cấp sẵn, nên không cần ép gắn `@Singleton` lên provider.

Hãy đặt qualifier lên **cả provider lẫn tham số yêu cầu**. Nếu một trong hai phía không khớp, Hilt có thể báo `MissingBinding` mặc dù bạn nhìn thấy một `@Provides` cùng kiểu trong project.

`@Named("io")` cũng là qualifier hợp lệ, nhưng annotation tự định nghĩa thường rõ nghĩa hơn, dễ tìm kiếm và an toàn hơn khi đổi tên.

## 11. Hilt và WorkManager: công việc bền vững không thuộc ViewModel

Trong lộ trình Android, ứng dụng có thể lưu tiến độ tại Room rồi **đồng bộ khi có mạng**. Việc này có thể cần tiếp tục sau khi người dùng rời màn hình hoặc khi hệ thống tạo lại tiến trình; **`viewModelScope` không phải owner phù hợp** cho yêu cầu bền vững.

Hilt hỗ trợ WorkManager bằng `@HiltWorker` và `@AssistedInject`.

### 11.1. Worker nhận dependency

```kotlin
package com.example.learning

import android.content.Context
import androidx.hilt.work.HiltWorker
import androidx.work.CoroutineWorker
import androidx.work.WorkerParameters
import dagger.assisted.Assisted
import dagger.assisted.AssistedInject
import java.io.IOException

@HiltWorker
class ProgressSyncWorker @AssistedInject constructor(
    @Assisted appContext: Context,
    @Assisted params: WorkerParameters,
    private val repository: LessonRepository
) : CoroutineWorker(appContext, params) {

    override suspend fun doWork(): Result {
        return try {
            // Minh họa: thay bằng hàm đồng bộ thực sự của repository.
            repository.observeLessons()
            Result.success()
        } catch (error: IOException) {
            Result.retry()
        }
    }
}
```

Đoạn worker **chỉ minh họa cách inject và khung xử lý**: gọi `observeLessons()` đơn thuần tạo/nhận Flow chứ **không thực hiện đồng bộ mạng**. Khi triển khai thật, mở rộng hợp đồng repository bằng `suspend fun syncPendingProgress()`, xử lý phản hồi server, lỗi vĩnh viễn và cancellation; chỉ trả `Result.success()` khi công việc đã thực sự hoàn tất.

### 11.2. Quy tắc scope của HiltWorker

- Worker có thể được chạy sau khi ViewModel và Activity đã bị hủy.
- Các dependency được inject trực tiếp vào `@HiltWorker` phải **truy cập được từ `SingletonComponent`**; binding có thể unscoped hoặc `@Singleton`.
- Không inject `@ActivityScoped`, `@ViewModelScoped` hoặc `SavedStateHandle` của màn hình vào Worker.
- Dữ liệu cần đồng bộ phải được lưu bằng cơ chế bền vững (ví dụ Room), không chỉ nằm trong một `DraftBuffer` ở RAM.
- WorkManager có thể hủy, retry hoặc chạy lại work theo chính sách; code phía server hoặc storage cần có idempotency nếu yêu cầu không tạo trùng.

### 11.3. Cấu hình worker factory

Để Hilt tạo Worker, ứng dụng cần thêm artifact `androidx.hilt:hilt-work` và processor AndroidX Hilt `androidx.hilt:hilt-compiler` (cùng processor Hilt của Dagger), rồi đăng ký `HiltWorkerFactory` vào cấu hình WorkManager.

Ví dụ **thay thế** lớp `LearningApplication` ở mục 4.2 nếu ứng dụng triển khai WorkManager bằng Hilt:

```kotlin
package com.example.learning

import android.app.Application
import androidx.hilt.work.HiltWorkerFactory
import androidx.work.Configuration
import dagger.hilt.android.HiltAndroidApp
import javax.inject.Inject

@HiltAndroidApp
class LearningApplication : Application(), Configuration.Provider {
    @Inject lateinit var workerFactory: HiltWorkerFactory

    override val workManagerConfiguration: Configuration
        get() = Configuration.Builder()
            .setWorkerFactory(workerFactory)
            .build()
}
```

Đây là **một phiên bản Application**, không phải lớp thứ hai cùng tên. Khi dùng custom `Configuration.Provider`, cần kiểm tra và loại bỏ cấu hình khởi tạo WorkManager mặc định **theo hướng dẫn WorkManager phù hợp phiên bản đang sử dụng** để tránh khởi tạo trước khi factory có hiệu lực. Tên artifact và cách cấu hình có thể thay đổi theo release; đối chiếu [Hilt + Jetpack](https://developer.android.com/training/dependency-injection/hilt-jetpack) và [WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager).

## 12. Chọn scope theo bài toán: sơ đồ quyết định

Trước khi thêm `@Singleton` hoặc `@ViewModelScoped`, hãy trả lời:

```text
Dependency có cần giữ cùng một instance giữa nhiều nơi sử dụng?
   |
   +-- KHÔNG --> Unscoped @Inject / @Provides
   |
   +-- CÓ --> Ai phải chia sẻ cùng instance?
                   |
                   +-- Mọi màn hình / Worker cùng tiến trình
                   |       --> SingletonComponent + @Singleton
                   |
                   +-- Các ViewModel cùng một Activity logic,
                   |   kể cả khi xoay màn hình
                   |       --> ActivityRetainedComponent
                   |           + @ActivityRetainedScoped
                   |
                   +-- Chỉ các dependency của một ViewModel
                   |       --> ViewModelComponent
                   |           + @ViewModelScoped
                   |
                   +-- Chỉ một Activity instance
                   |       --> ActivityComponent + @ActivityScoped
                   |
                   +-- Chỉ một Fragment / View / Service
                           --> Component tương ứng + scope tương ứng
```

**Một số câu hỏi tự kiểm tra khi quyết định:**

1. Đối tượng có giữ `Activity`, `Fragment`, `View`, `NavController` hoặc callback UI không? Nếu có, **không đặt nó vào singleton/retained component** mà không xem lại thiết kế.
2. Nó có cần tồn tại qua xoay màn hình không? Nếu có, `@ActivityScoped` thường không phù hợp.
3. Nó có cần được chia sẻ giữa **hai ViewModel** không? Nếu có, `@ViewModelScoped` là phạm vi quá hẹp.
4. Nó có cần sống sau khi toàn bộ Activity/ViewModel bị xóa không? Hãy xem lại scope, và nếu cần bền vững qua process death thì phải **lưu state và đặt lịch work**, không dựa vào singleton.
5. Nó là dependency nhẹ, stateless? Để unscoped thường đơn giản hơn.

### 12.1. Những trường hợp điển hình trong ứng dụng học Android

| Dependency | Scope nên cân nhắc | Giải thích |
| --- | --- | --- |
| Room database | `@Singleton` | Chia sẻ database object trong tiến trình. |
| Retrofit/OkHttp client cấu hình dùng chung | `@Singleton` | Tái sử dụng kết nối và cấu hình chung, tránh tạo nhiều client không cần thiết. |
| Repository offline-first, cache chung | `@Singleton` hoặc unscoped tùy thiết kế | Chọn singleton nếu có state/cache cần chia sẻ và hợp lệ toàn tiến trình; interface còn có thể bind đến DAO singleton. |
| Use case thuần không lưu state | Unscoped | Không cần identity dùng chung. |
| Bản nháp riêng một destination/ViewModel | `@ViewModelScoped` | Không chia sẻ bản nháp giữa các màn hình khác nhau. |
| Bộ điều phối giữa nhiều ViewModel của cùng Activity logic | `@ActivityRetainedScoped` | Sống qua config change, nhưng không phải toàn ứng dụng. |
| Bộ hỗ trợ gắn trực tiếp Activity hiện tại | `@ActivityScoped` | Không giữ Activity cũ sau recreation. |
| Helper dùng trong một custom View | `@ViewScoped` | Sống cùng View, không nên nâng lên singleton. |
| Dependency cho `@HiltWorker` | Binding ở `SingletonComponent` | Worker sống độc lập với màn hình. |
| `CoroutineScope` của công việc màn hình | `viewModelScope`, **không phải một Hilt scope** | Dùng owner coroutine riêng; không tạo job vô chủ. |

## 13. Kiểm thử DI và vòng đời

### 13.1. Unit test nên kiểm tra logic không phụ thuộc vào Hilt runtime

Một lợi ích lớn của constructor injection là bạn có thể tự đưa fake vào lớp nghiệp vụ mà không cần khởi tạo cả graph:

```kotlin
class FakeLessonRepository : LessonRepository {
    var markedIds = mutableListOf<String>()
    override fun observeLessons() =
        kotlinx.coroutines.flow.flowOf(
            listOf(Lesson("compose", "Jetpack Compose", false))
        )

    override suspend fun markCompleted(id: String) {
        markedIds += id
    }
}
```

Bạn có thể tạo `LessonsViewModel(fake, SavedStateHandle())` trong unit test, cấu hình `Dispatchers.Main` bằng `kotlinx-coroutines-test` rồi kiểm tra rằng `markCompleted("compose")` chỉ gọi fake một lần. Hilt là **công cụ lắp ráp**; không cần dùng Hilt trong mỗi test logic nếu dependency đã tách qua constructor.

### 13.2. Hilt instrumentation test cho đồ thị phụ thuộc

Khi mục tiêu là xác minh **binding, qualifier hoặc scope thực sự của Hilt**, dùng `@HiltAndroidTest` và `HiltAndroidRule` trong `androidTest`:

```kotlin
package com.example.learning

import androidx.test.ext.junit.runners.AndroidJUnit4
import dagger.hilt.android.testing.HiltAndroidRule
import dagger.hilt.android.testing.HiltAndroidTest
import javax.inject.Inject
import org.junit.Assert.assertSame
import org.junit.Before
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith

@HiltAndroidTest
@RunWith(AndroidJUnit4::class)
class RepositoryGraphTest {
    @get:Rule
    val hiltRule = HiltAndroidRule(this)

    @Inject lateinit var repositoryA: LessonRepository
    @Inject lateinit var repositoryB: LessonRepository

    @Before
    fun setup() {
        hiltRule.inject()
    }

    @Test
    fun singletonBindingIsSharedWithinComponent() {
        assertSame(repositoryA, repositoryB)
    }
}
```

Trong project thực tế, test này cần `hilt-android-testing`, processor cho source set `androidTest`, test runner Hilt phù hợp (chẳng hạn `HiltTestApplication` hoặc custom test application theo hướng dẫn), và test dependencies AndroidX. Khi cấu hình Hilt/AndroidX thay đổi theo phiên bản, tham khảo [Testing with Hilt](https://developer.android.com/training/dependency-injection/hilt-testing).

Test trên chứng minh hai injection của **cùng binding `LessonRepository @Singleton`** trong test component nhận cùng instance. Nó **không** kiểm tra `ViewModelScoped`, vì test field injection ở test component không tạo hai ViewModel components riêng.

### 13.3. Ma trận kiểm thử vòng đời

| Thử nghiệm | Kết quả mong đợi |
| --- | --- |
| Inject `LessonRepository` hai lần trong cùng singleton graph | Cùng instance, nếu binding gắn `@Singleton`. |
| Tạo hai ViewModel khác nhau cùng yêu cầu `DraftBuffer @ViewModelScoped` | Hai instance khác nhau. |
| Hai use case cùng ViewModel yêu cầu `DraftBuffer` | Cùng instance. |
| Xoay Activity và giữ cùng ViewModel owner | `DraftBuffer` tiếp tục là instance cũ; `ActivityScoped` thì được tạo mới. |
| Tạo Activity logic khác | `ActivityRetainedScoped` mới. |
| Pop destination khiến ViewModel clear | `ViewModelComponent` tương ứng bị hủy. |
| Kill process rồi mở lại | Mọi instance Hilt trong RAM phải được tạo lại; state bền vững cần đến Room/DataStore/SavedStateHandle thích hợp. |
| Chạy Worker khi không có màn hình | Worker không phụ thuộc Activity/ViewModel scoped binding. |

Để kiểm tra chính xác identity của `ViewModelScoped`, cần chủ động tạo hai `ViewModelStoreOwner` hoặc hai destination có vòng đời khác nhau, inject các dependency bên trong mỗi ViewModel rồi so sánh identity; đừng chỉ so sánh hai trường trong Activity và suy ra scope ViewModel.

## 14. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| `[Dagger/MissingBinding] LessonRepository cannot be provided` | Chỉ có interface, thiếu `@Binds`/`@Provides` hoặc module đặt sai component. | Khai báo binding cụ thể; kiểm tra `@InstallIn` và các module có nằm trong graph app. |
| Duplicate bindings cho `LessonRepository` | Hai module cùng bind một interface không có qualifier. | Chỉ giữ một binding production; nếu có hai implementation có chủ đích, dùng qualifier. |
| Scope annotation incompatible với component | Dùng `@ViewModelScoped` cho binding ở `SingletonComponent`, hoặc tương tự. | Scope phải khớp component (`ViewModelComponent` cho `@ViewModelScoped`). |
| ViewModel không inject được dependency `@ActivityScoped` | ViewModelComponent không phải con của ActivityComponent. | Chuyển nghiệp vụ sang binding phù hợp; không inject Activity/UI object vào ViewModel. |
| Instance cũ bị giữ sau xoay, gây leak | Singleton/retained object giữ `Activity`, `View` hoặc listener có owner ngắn hơn. | Chỉ dùng `@ApplicationContext` trong dependency sống dài; tách UI object ra Activity/Fragment scope. |
| Mỗi ViewModel có cache khác nhau dù cần chung | Dùng `@ViewModelScoped` hoặc unscoped thay vì scope được chia sẻ. | Cân nhắc `@ActivityRetainedScoped` hoặc `@Singleton`, tùy owner. |
| Hai màn hình dùng chung nháp dù cần riêng | Đặt DraftBuffer ở `@Singleton`. | Đổi thành `@ViewModelScoped`. |
| Dữ liệu mất sau khi force stop/process death | Hiểu nhầm `@Singleton` là lưu trữ bền vững. | Sử dụng Room/DataStore hoặc backend; tái tạo graph khi chạy lại. |
| `hiltViewModel()` không tìm thấy | Thiếu artifact Compose Hilt hoặc dùng import cũ không khớp phiên bản. | Kiểm tra `hilt-lifecycle-viewmodel-compose` và package mới từ AndroidX Hilt 1.3+. |
| Build không sinh binding Hilt | Chưa áp plugin, thiếu KSP processor hoặc phiên bản Kotlin/KSP không tương thích. | Kiểm tra Gradle plugin, compiler dependencies và Gradle Sync. |
| Hilt inject không hoạt động trong Activity | Thiếu `@AndroidEntryPoint` hoặc Application không có `@HiltAndroidApp`. | Bổ sung annotation và manifest đúng class. |
| `@HiltWorker` không tạo được | Thiếu HiltWorkerFactory hoặc WorkManager khởi tạo bằng factory mặc định. | Cấu hình WorkManager với HiltWorkerFactory và kiểm tra initializer. |
| Worker yêu cầu `SavedStateHandle` hoặc `@ViewModelScoped` | Dependency không nằm ở SingletonComponent. | Worker dùng dependency ở singleton graph và dữ liệu bền vững. |
| Test Hilt không inject được | Thiếu test application, annotation processor cho test hoặc gọi `inject()`. | Thiết lập `@HiltAndroidTest`, `HiltAndroidRule` và runner theo hướng dẫn. |

**Đọc lỗi Hilt theo thứ tự:** (1) kiểu dependency, (2) qualifier, (3) binding có tồn tại không, (4) module cài vào component nào, (5) component yêu cầu có nhìn thấy binding không, (6) scope có khớp component không. Cách này nhanh hơn sửa annotation ngẫu nhiên.

## 15. Bài thực hành: tổ chức DI cho ứng dụng ghi chú học Android

**Bối cảnh:** Ứng dụng gồm một Activity Compose với hai màn hình **Danh sách bài học** và **Chỉnh sửa ghi chú**. Dữ liệu bài học lưu trong Room; tiến độ cần đồng bộ khi có mạng bằng WorkManager. Khi người dùng thay đổi cấu hình, bản nháp của màn hình chỉnh sửa nên còn trong ViewModel; khi mở **hai màn hình chỉnh sửa độc lập**, bản nháp không được chia sẻ nhầm.

### Yêu cầu

1. Cấu hình Hilt trong project, thêm một `@HiltAndroidApp Application` và `@AndroidEntryPoint MainActivity`.
2. Định nghĩa `LessonRepository` và tạo implementation đọc/ghi Room qua `LessonDao`.
3. Tạo `DatabaseModule` trong `SingletonComponent` cấp `LearningDatabase @Singleton` và DAO.
4. Dùng `@Binds` ánh xạ `LessonRepository` sang implementation Room; giải thích có cần `@Singleton` trên binding hay không.
5. Tạo `DraftBuffer @ViewModelScoped` và ít nhất hai use case thao tác trên buffer trong cùng `DraftViewModel`.
6. Chứng minh hai use case của **cùng ViewModel** nhìn cùng bản nháp; hai ViewModel khác nhau không chia sẻ nháp.
7. Trong Compose Navigation, dùng `hiltViewModel()` theo destination owner thích hợp. Khi pop màn hình chỉnh sửa rồi mở lại, kiểm tra scope của draft mới.
8. Giải thích vì sao `@ActivityScoped` khác `@ActivityRetainedScoped` khi xoay thiết bị, và vì sao không nên dùng `Activity Context` trong singleton repository.
9. Tạo một `@HiltWorker` khung để thực hiện đồng bộ dữ liệu đã lưu; dependency của worker phải truy cập được từ `SingletonComponent`.
10. Viết ít nhất một test Hilt kiểm tra cùng binding singleton được tái sử dụng, và một unit test logic của ViewModel với fake repository.

### Tiêu chí tự đánh giá

| Hạng mục | Đạt khi |
| --- | --- |
| DI đúng vai trò | ViewModel không tự `Room.databaseBuilder(...)` hoặc tự tạo repository trong constructor. |
| Hilt entry points | Application và Activity khai báo đúng; ViewModel có `@HiltViewModel` và `@Inject constructor`. |
| Binding | Không thiếu hoặc trùng binding interface; `@Provides` dành cho đối tượng cần factory. |
| Scope | Database dùng singleton; draft riêng ViewModel; dependency UI gắn với owner ngắn hơn. |
| Navigation | ViewModel identity phụ thuộc `ViewModelStoreOwner` phù hợp, không phụ thuộc số lần recomposition. |
| Coroutine | Tác vụ màn hình dùng `viewModelScope`; tác vụ bền vững dùng WorkManager. |
| Process death | Không khẳng định singleton hay ViewModelScoped là nơi lưu dữ liệu lâu dài. |
| Test | Có test kiểm tra identity của binding được scope và test nghiệp vụ không cần khởi tạo cả graph. |

### Gợi ý tự đối chiếu

Một cấu trúc package đơn giản:

```text
com.example.learning/
├── LearningApplication.kt
├── data/
│   ├── LessonEntity.kt
│   ├── LessonDao.kt
│   ├── LearningDatabase.kt
│   └── RoomLessonRepository.kt
├── domain/
│   ├── LessonRepository.kt
│   └── DraftBuffer.kt
├── di/
│   ├── DatabaseModule.kt
│   ├── LessonRepositoryModule.kt
│   └── DispatcherModule.kt
├── ui/
│   ├── MainActivity.kt
│   ├── LessonsViewModel.kt
│   └── DraftViewModel.kt
└── worker/
    └── ProgressSyncWorker.kt
```

Đây là gợi ý phân tách trách nhiệm, **không** yêu cầu các package phải đúng y hệt. Nếu dùng nhiều Gradle module, hãy bảo đảm app nhìn thấy transitively những Hilt modules và constructor-injected classes cần thiết để code generation tạo graph.

### Câu hỏi phân tích khi tự kiểm tra

- Vì sao Room database thuộc `SingletonComponent` nhưng một đối tượng giữ nút bấm của Activity lại không?
- Nếu hai ViewModel trong cùng Activity cần một danh sách chọn chung, dùng `@ViewModelScoped` có phù hợp không?
- Nếu một Worker chạy khi app ở background, liệu nó có thể nhận `@ActivityRetainedScoped` session do màn hình cũ tạo ra không?
- Việc một ViewModel sống qua xoay màn hình có đồng nghĩa ViewModel sống qua process death không?
- Khi test một use case đơn giản, tại sao tự inject fake vào constructor là tốt hơn việc khởi tạo Hilt graph thật?

## 16. Câu hỏi tự kiểm tra

**1. `@InstallIn(SingletonComponent::class)` và `@Singleton` có cùng ý nghĩa không?**  
Không. `@InstallIn` xác định component **cung cấp** binding. `@Singleton` xác định **một instance được tái sử dụng trong component đó**. Binding cài trong SingletonComponent có thể vẫn unscoped.

**2. Một lớp có `@Inject constructor` có tự động trở thành singleton không?**  
Không. Constructor injection cung cấp cách tạo; phải có scope thích hợp trên binding nếu muốn tái sử dụng một instance.

**3. Tại sao `@ActivityScoped` không bảo toàn instance qua xoay màn hình khi Activity được recreate?**  
Vì nó gắn với một `ActivityComponent` của một Activity instance. Xoay có thể tạo Activity mới và component mới.

**4. Dùng `@ViewModelScoped` có làm hai ViewModel chia sẻ cùng bản nháp không?**  
Không. Mỗi `ViewModelComponent` có instance riêng. Muốn chia sẻ giữa ViewModel cần owner rộng hơn hoặc nguồn dữ liệu chung.

**5. `@ActivityRetainedScoped` và `@Singleton` khác nhau ở đâu?**  
Retained scope chỉ chia sẻ trong một Activity logic và sống qua config change của Activity đó. Singleton chia sẻ trong tiến trình ứng dụng, rộng hơn và không gắn một Activity cụ thể.

**6. Nên dùng `@Binds` hay `@Provides` khi có `interface LessonRepository` và implementation có `@Inject constructor`?**  
`@Binds` là lựa chọn đơn giản để ánh xạ interface sang implementation. `@Provides` phù hợp khi cần code factory hoặc không thể chỉnh constructor của lớp được cấp.

**7. ViewModel có thể inject `@ActivityContext Context` vì dùng Compose trong Activity không?**  
Không nên. ViewModel có thể sống qua việc Activity cũ bị hủy, và ViewModelComponent không phải con của ActivityComponent. Hãy tách nghiệp vụ khỏi Activity và chọn dependency có vòng đời hợp lệ.

**8. `@Singleton` có đảm bảo một repository vẫn là cùng instance sau khi hệ điều hành kill process không?**  
Không. Singleton instance chỉ tồn tại trong graph của tiến trình. Dữ liệu cần lưu qua process death phải dùng storage bền vững.

**9. Tại sao `@HiltWorker` không thể inject trực tiếp một `@ViewModelScoped` DraftBuffer?**  
Worker hoạt động độc lập với màn hình và chỉ dùng dependency truy cập từ SingletonComponent; ViewModelScoped sống trong component con theo một ViewModel cụ thể.

**10. `hiltViewModel()` trong Compose có tạo ViewModel mới mỗi lần recomposition không?**  
Không. Nó sử dụng factory/owner hiện tại và trả lại instance theo `ViewModelStoreOwner`, cho đến khi owner kết thúc.

**11. Khi có hai binding `CoroutineDispatcher` không có qualifier, lỗi gì có thể xảy ra?**  
Hilt không phân biệt được hai binding cùng kiểu hoặc báo duplicate bindings. Gắn qualifier rõ ràng ở provider và injection site.

**12. Có cần dùng Hilt cho mọi unit test?**  
Không. Các lớp có constructor injection nhận fake trực tiếp thường có unit test nhanh và rõ ràng; dùng Hilt instrumentation test khi cần kiểm tra graph, scope hoặc cơ chế integration.

## 17. Tài liệu tham khảo chính thức

- [Android Developers — Dependency injection with Hilt](https://developer.android.com/training/dependency-injection/hilt-android): thiết lập Hilt, `@AndroidEntryPoint`, `@Binds`, `@Provides` và dependency graph.
- [Android Developers — Hilt component hierarchy and scopes](https://developer.android.com/training/dependency-injection/hilt-android#component-lifetimes): bảng vòng đời component, scope và quan hệ cha–con.
- [Android Developers — Hilt and other Jetpack libraries](https://developer.android.com/training/dependency-injection/hilt-jetpack): `@HiltViewModel`, `@ViewModelScoped`, Navigation Compose và `@HiltWorker`.
- [AndroidX Hilt releases](https://developer.android.com/jetpack/androidx/releases/hilt): thay đổi artifact và package `hiltViewModel()` từ phiên bản AndroidX Hilt 1.3.
- [Android Developers — Hilt testing](https://developer.android.com/training/dependency-injection/hilt-testing): `@HiltAndroidTest`, `HiltAndroidRule`, thay thế binding cho test.
- [Android Developers — Guide to app architecture](https://developer.android.com/topic/architecture): tách UI, domain, data layer, repository và state.
- [Android Developers — ViewModel overview](https://developer.android.com/topic/libraries/architecture/viewmodel): `ViewModelStoreOwner` và vòng đời ViewModel.
- [Android Developers — Dependency injection best practices](https://developer.android.com/training/dependency-injection): quy tắc DI và cách tránh phụ thuộc quá chặt.
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager): công việc nền bền vững, retry và ràng buộc.
- [Dagger — Hilt components](https://dagger.dev/hilt/components.html): chi tiết `@InstallIn`, quan hệ component và default bindings.
- [Dagger — Hilt View Models](https://dagger.dev/hilt/view-model.html): vòng đời và các binding có sẵn trong ViewModelComponent.

**Điều cần ghi nhớ:** **Dependency injection chỉ thực sự bền vững khi instance được chia sẻ theo đúng chủ sở hữu.** Dùng `@Inject`, `@Binds` và `@Provides` để mô tả cách tạo; dùng `@InstallIn` để xác định component nào cung cấp dependency; chỉ gắn scope khi cần cùng một instance trong vòng đời đó. Room database thường sống theo `@Singleton`, bản nháp riêng màn hình có thể dùng `@ViewModelScoped`, và công việc đồng bộ bền vững cần WorkManager cùng dữ liệu lưu trữ thực sự — không dựa vào một object trong RAM để sống qua process death.
