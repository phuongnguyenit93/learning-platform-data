# Chọn phạm vi hiển thị và tổ chức package theo trách nhiệm

Trong ứng dụng Android viết bằng **Kotlin và Jetpack Compose**, một màn hình thường phối hợp nhiều thành phần: UI hiển thị dữ liệu, `ViewModel` giữ trạng thái, repository cung cấp dữ liệu, Room lưu cục bộ và WorkManager xử lý việc cần thực hiện nền. Nếu mọi lớp và hàm đều được truy cập tự do, mã nguồn nhanh chóng xuất hiện phụ thuộc chéo, khó thay thế và khó kiểm thử.

Bài học thuộc chương **Kotlin thực hành** này hướng dẫn hai quyết định gắn liền nhau: **ai được phép sử dụng một khai báo Kotlin** (visibility modifier) và **một khai báo nên nằm ở package nào** (trách nhiệm). Mục tiêu là tạo ranh giới rõ ràng từ những dự án Android đầu tiên, đồng thời có thể mở rộng khi ứng dụng có nhiều màn hình, lưu offline và đồng bộ dữ liệu.

## 1. Mục tiêu học tập

Sau khi hoàn thành, bạn có thể:

- Phân biệt `public`, `internal`, `protected`, `private` trên khai báo cấp file và thành viên lớp.
- Chọn phạm vi hiển thị nhỏ nhất đủ cho các nơi thực sự cần sử dụng mã nguồn.
- Giải thích vì sao **package không tạo ra ranh giới truy cập** giống `package-private` của Java.
- Tổ chức code Android theo **tính năng và trách nhiệm**, tránh để UI thao tác trực tiếp với Room hoặc WorkManager.
- Đọc một ví dụ có `ViewModel`, `StateFlow`, repository và Room; xác định đâu là hợp đồng công khai, đâu là chi tiết triển khai.

## 2. Bốn phạm vi hiển thị trong Kotlin

Visibility modifier quyết định mã nguồn nào có thể tham chiếu đến một khai báo, đồng thời truyền đạt ý đồ sử dụng API. Kotlin có bốn modifier:

| Modifier | Với khai báo cấp file (top-level) | Với thành viên lớp |
| --- | --- | --- |
| `public` | Dùng được từ nơi có thể truy cập khai báo và module chứa nó; là **mặc định** nếu không ghi modifier. | Dùng được từ bên ngoài lớp nếu có thể truy cập lớp và thành viên. |
| `internal` | Dùng được trong cùng **module biên dịch Kotlin**. | Dùng được trong cùng module nếu lớp chứa nó cũng truy cập được. |
| `private` | Chỉ dùng được trong **file Kotlin** khai báo nó. | Chỉ dùng được bên trong **lớp** khai báo thành viên đó. |
| `protected` | **Không áp dụng** cho khai báo cấp file. | Dùng được trong lớp khai báo và **lớp con**; không có ý nghĩa “cùng package”. |

Một *module Kotlin* là tập nguồn được biên dịch cùng nhau, thường tương ứng với **Gradle module/source set** trong dự án Android. Nó **không đồng nghĩa** với package hay một thư mục. Các source set hoặc cấu hình kiểm thử có thể có quy tắc truy cập đặc biệt do công cụ build thiết lập; hãy kiểm tra cấu hình thực tế thay vì suy luận từ đường dẫn file.

### 2.1. `private`: giấu chi tiết chỉ dùng ở một nơi

```kotlin
// file: feature/notes/data/NoteMapper.kt
package com.example.notes.feature.notes.data

internal fun normalizeNoteText(input: String): String =
    input.trim().replace(Regex("\\s+"), " ")

private fun hasVisibleText(text: String): Boolean = text.isNotBlank()
```

Trong ví dụ, `normalizeNoteText` có thể được gọi từ file khác **trong cùng module Kotlin**, kể cả file thuộc package khác. Ngược lại, `hasVisibleText` chỉ có thể được gọi trong **chính file** `NoteMapper.kt`. Nếu cả hai chỉ dùng tại file này, hãy chọn `private` cho cả hai.

Với thành viên lớp, `private` thường dùng để giữ quyền ghi trạng thái:

```kotlin
class Counter {
    private var count = 0

    fun increment() {
        count++
    }

    fun currentValue(): Int = count
}
```

Code bên ngoài gọi được `increment()` và `currentValue()` nhưng không được gán trực tiếp `count`. Đây là **đóng gói**: lớp kiểm soát cách dữ liệu thay đổi.

### 2.2. `internal`: chia sẻ trong module mà không mở rộng API ra bên ngoài

```kotlin
// file: data/local/SqlNoteQueries.kt
package com.example.notes.data.local

internal class SqlNoteQueries {
    fun findAllIds(): List<Long> = emptyList() // minh họa
}
```

`SqlNoteQueries` có thể được sử dụng trong các file Kotlin khác của **cùng module**, dù các file nằm trong package `ui` hoặc `sync`. Nếu tách `data` thành Gradle module `:core:data`, module `:feature:notes` không thể trực tiếp tham chiếu `internal class SqlNoteQueries`; đây chính là ranh giới mong muốn khi giữ chi tiết lưu trữ bên trong `:core:data`.

**Lưu ý:** `internal` là ranh giới truy cập ở mức ngôn ngữ/biên dịch; không phải cơ chế bảo mật để bảo vệ khóa API, mật khẩu hay dữ liệu nhạy cảm khỏi việc phân tích ứng dụng đã phát hành.

### 2.3. `protected`: chỉ cho phép lớp con dùng khi thiết kế kế thừa

```kotlin
open class BaseFormatter {
    protected fun trimValue(value: String): String = value.trim()
}

class NoteFormatter : BaseFormatter() {
    fun format(title: String): String = trimValue(title)
}
```

Hàm `trimValue` không phải API công khai cho mọi đối tượng. Một lớp không kế thừa `BaseFormatter` không thể gọi nó chỉ vì cùng package. Trong Android, hãy dùng `protected` khi thực sự có **hợp đồng mở rộng qua kế thừa**; nếu chỉ tái sử dụng hành vi giữa các đối tượng, thường nên cân nhắc **composition** (giữ một đối tượng cộng tác) thay vì tạo lớp cha không cần thiết.

### 2.4. `public`: hợp đồng được chủ ý cho phép sử dụng

```kotlin
package com.example.notes.feature.notes.domain

data class Note(val id: Long, val text: String)

interface NotesRepository {
    suspend fun getNotes(): List<Note>
}
```

Khi không ghi modifier, `Note` và `NotesRepository` là `public`. Việc công khai interface hữu ích nếu các module khác cần dùng hợp đồng này mà **không biết** dữ liệu đang được lấy từ Room, mạng hay bộ nhớ giả để kiểm thử. Nếu chỉ một module sử dụng interface, có thể giảm xuống `internal`.

Đừng để một API `public` làm lộ kiểu dữ liệu `internal` trong chữ ký của nó:

```kotlin
internal data class LocalRecord(val id: Long)

// Sai thiết kế: public API làm lộ kiểu internal.
// fun readRecord(): LocalRecord = LocalRecord(1)
```

Trình biên dịch Kotlin sẽ kiểm tra việc một khai báo công khai để lộ kiểu có phạm vi hẹp hơn. Hãy trả về một **kiểu domain công khai** hoặc thu hẹp phạm vi của hàm cho phù hợp.

## 3. Cách quyết định modifier

Đặt câu hỏi theo thứ tự, bắt đầu từ phạm vi nhỏ nhất:

1. **Chỉ dùng bên trong một lớp hoặc một file?** Chọn `private`.
2. **Lớp con cần gọi thành viên khi mở rộng lớp cha?** Cân nhắc `protected` cho thành viên đó; chỉ dùng khi kế thừa có chủ đích.
3. **Cần chia sẻ giữa nhiều file nhưng chỉ trong cùng module?** Chọn `internal`.
4. **Có caller hợp lệ từ module khác hoặc đây là API được công bố?** Chọn `public`, với đầu vào và đầu ra đủ ổn định để bên ngoài phụ thuộc.

Không tự động biến mọi lớp thành `internal`: nếu lớp cần được một module khác gọi, `internal` sẽ ngăn lời gọi đó. Cũng không nên để mặc định `public` chỉ vì dự án hiện có một module; khi tách module sau này, số lượng API ngoài ý muốn sẽ làm việc bảo trì khó hơn.

## 4. Package giải quyết trách nhiệm, modifier giải quyết quyền truy cập

Package Kotlin được khai báo bằng `package ...` ở đầu file. Package giúp phân nhóm tên, tổ chức import và tránh xung đột tên. **Đặt hai lớp vào cùng package không cho chúng quyền truy cập thành viên `private`; chuyển lớp sang package khác cũng không tự động chặn truy cập `public` hoặc `internal`.** Kotlin không có modifier `package-private` tương đương Java.

Ví dụ với ứng dụng ghi chú có màn hình Compose, lưu dữ liệu bằng Room và đồng bộ bằng WorkManager:

```text
com.example.notes/
├── feature/
│   └── notes/
│       ├── ui/
│       │   ├── NotesScreen.kt
│       │   ├── NotesViewModel.kt
│       │   └── NotesUiState.kt
│       ├── domain/
│       │   ├── Note.kt
│       │   └── NotesRepository.kt
│       ├── data/
│       │   ├── RoomNotesRepository.kt
│       │   └── local/
│       │       ├── NoteDao.kt
│       │       └── NoteEntity.kt
│       └── sync/
│           └── NotesSyncWorker.kt
└── core/
    └── database/
        └── NotesDatabase.kt
```

Đây là **sơ đồ package logic** cho dự án có một module hoặc một nhóm module; không phải quy tắc bắt buộc về Gradle. Khi nhiều tính năng dùng chung database, đặt phần cấu hình Room dùng chung dưới `core/database` là hợp lý. Nếu chỉ tính năng ghi chú sử dụng database, có thể giữ toàn bộ mã Room trong `feature/notes/data/local` để tránh tách nhỏ không cần thiết.

| Package | Trách nhiệm chính | Không nên làm |
| --- | --- | --- |
| `feature.notes.ui` | Composable, `ViewModel`, trạng thái và sự kiện giao diện. | Chạy câu SQL, quản lý `RoomDatabase` hoặc gọi API mạng trực tiếp trong Composable. |
| `feature.notes.domain` | Model dùng trong nghiệp vụ và hợp đồng repository (thêm use case nếu có logic nghiệp vụ đáng tách). | Phụ thuộc vào Widget Compose, lớp `@Entity` Room hay chi tiết lưu trữ. |
| `feature.notes.data` | Triển khai repository, chuyển đổi dữ liệu giữa lưu trữ và domain. | Quyết định cách UI hiển thị trạng thái loading/error. |
| `feature.notes.data.local` | `@Dao`, `@Entity`, truy vấn và chi tiết lưu trữ cục bộ. | Là nguồn định nghĩa trực tiếp mọi model hiển thị trên UI. |
| `feature.notes.sync` | Worker điều phối đồng bộ, xử lý kết quả và retry theo hợp đồng WorkManager. | Dồn logic render màn hình hoặc trạng thái Compose vào Worker. |

Luồng phụ thuộc mong muốn:

```text
Compose UI → ViewModel → NotesRepository (hợp đồng domain)
                                  ↑
                       RoomNotesRepository
                                  ↓
                               Room DAO

WorkManager Worker → NotesRepository (qua lớp triển khai được cấu hình)
```

Sơ đồ mô tả **chiều gọi và phụ thuộc khái niệm**; khi dùng dependency injection, thành phần cấu hình sẽ ghép `NotesRepository` với `RoomNotesRepository`. UI chỉ biết hợp đồng repository, nên có thể thay Room bằng fake repository trong kiểm thử ViewModel. Cấu trúc package đơn thuần không ngăn import sai; cần giữ kỷ luật phụ thuộc và, khi ứng dụng lớn, có thể tách Gradle module để ranh giới được trình biên dịch thực thi.

## 5. Ví dụ xuyên suốt: chọn mức hiển thị cho ứng dụng ghi chú

Giả sử ứng dụng tải các ghi chú đã lưu từ Room và hiển thị trên Compose. Ví dụ sau trình bày những đoạn mã thuộc **các file khác nhau**; tên package và đường dẫn minh họa cần được điều chỉnh theo `namespace` thực tế của dự án.

### 5.1. Domain: hợp đồng không chứa chi tiết Room

```kotlin
// Note.kt — feature/notes/domain
package com.example.notes.feature.notes.domain

data class Note(val id: Long, val text: String)
```

```kotlin
// NotesRepository.kt — feature/notes/domain
package com.example.notes.feature.notes.domain

interface NotesRepository {
    suspend fun getNotes(): List<Note>
}
```

Hai khai báo để `public` vì giả định **một module tính năng khác có thể cần dùng hợp đồng này**. Trong dự án chỉ có một module và không có caller bên ngoài, `internal` cũng hợp lý.

### 5.2. Data: giấu Room và bước chuyển đổi

```kotlin
// NoteEntity.kt — feature/notes/data/local
package com.example.notes.feature.notes.data.local

import androidx.room.Entity
import androidx.room.PrimaryKey

@Entity(tableName = "notes")
internal data class NoteEntity(
    @PrimaryKey val id: Long,
    val text: String
)
```

```kotlin
// NoteDao.kt — feature/notes/data/local
package com.example.notes.feature.notes.data.local

import androidx.room.Dao
import androidx.room.Query

@Dao
internal interface NoteDao {
    @Query("SELECT * FROM notes ORDER BY id")
    suspend fun getAll(): List<NoteEntity>
}
```

```kotlin
// RoomNotesRepository.kt — feature/notes/data
package com.example.notes.feature.notes.data

import com.example.notes.feature.notes.data.local.NoteDao
import com.example.notes.feature.notes.data.local.NoteEntity
import com.example.notes.feature.notes.domain.Note
import com.example.notes.feature.notes.domain.NotesRepository

internal class RoomNotesRepository(
    private val dao: NoteDao
) : NotesRepository {
    override suspend fun getNotes(): List<Note> =
        dao.getAll().map { it.toDomain() }
}

private fun NoteEntity.toDomain(): Note = Note(id = id, text = text)
```

Ở đây:

- `NotesRepository` là **hợp đồng** mà ViewModel sử dụng; `RoomNotesRepository` là chi tiết triển khai `internal`.
- `NoteDao` và `NoteEntity` là mã lưu trữ `internal`, tránh bắt UI phụ thuộc trực tiếp vào schema Room.
- `dao` là thuộc tính `private` của repository; caller không được tự truy vấn dữ liệu qua thuộc tính này.
- `toDomain()` là hàm cấp file `private`, chỉ phục vụ ánh xạ trong `RoomNotesRepository.kt`.

Ví dụ giả định Room, các dependency AndroidX cần thiết và một lớp `RoomDatabase`/cấu hình tạo repository đã được cung cấp. Nếu chuyển DAO và entity sang **Gradle module khác**, phải thiết kế lại API được module đó xuất ra; không thể giữ chúng `internal` rồi gọi trực tiếp từ module khác. Khi tách thành `:feature:notes` và `:core:data`, nên đưa `Note`/`NotesRepository` vào một module hợp đồng dùng chung (ví dụ `:core:domain`) mà cả hai module cùng phụ thuộc; `:app` hoặc module cấu hình DI sẽ ghép implementation với interface. Tránh để `:core:data` phụ thuộc vào `:feature:notes` trong khi `:feature:notes` lại phụ thuộc vào `:core:data`, vì Gradle sẽ gặp **vòng phụ thuộc module**.

### 5.3. UI: chỉ công bố trạng thái đọc, giấu phần có quyền ghi

```kotlin
// NotesViewModel.kt — feature/notes/ui
package com.example.notes.feature.notes.ui

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.example.notes.feature.notes.domain.Note
import com.example.notes.feature.notes.domain.NotesRepository
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch

data class NotesUiState(
    val notes: List<Note> = emptyList(),
    val isLoading: Boolean = false
)

class NotesViewModel(
    private val repository: NotesRepository
) : ViewModel() {
    private val _uiState = MutableStateFlow(NotesUiState())
    val uiState: StateFlow<NotesUiState> = _uiState.asStateFlow()

    fun refresh() {
        viewModelScope.launch {
            _uiState.value = _uiState.value.copy(isLoading = true)
            try {
                val notes = repository.getNotes()
                _uiState.value = NotesUiState(notes = notes)
            } finally {
                _uiState.value = _uiState.value.copy(isLoading = false)
            }
        }
    }
}
```

`_uiState` là `private MutableStateFlow`, nên chỉ ViewModel được quyền gán dữ liệu vào nó. UI nhận `StateFlow` qua `uiState` để **quan sát**. `NotesViewModel` và `NotesUiState` đang là `public`; nếu chỉ được dùng trong cùng module, có thể cân nhắc `internal` cho cả hai để giảm API tiếp xúc. Trên ứng dụng thật cần quyết định cách báo lỗi từ repository (`error` trong `UiState`, event hoặc cơ chế phù hợp); `finally` ở ví dụ đảm bảo trạng thái loading được tắt nhưng không tự xử lý ngoại lệ.

Một màn hình Compose có thể chỉ để `internal` nếu bộ điều hướng sử dụng nó nằm cùng module:

```kotlin
// NotesScreen.kt — feature/notes/ui
package com.example.notes.feature.notes.ui

import androidx.compose.foundation.layout.Column
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.lifecycle.compose.collectAsStateWithLifecycle

@Composable
internal fun NotesScreen(viewModel: NotesViewModel) {
    val state = viewModel.uiState.collectAsStateWithLifecycle().value

    Column {
        if (state.isLoading) Text("Đang tải...")
        state.notes.forEach { note -> Text(note.text) }
    }
}
```

Ví dụ Compose dùng `collectAsStateWithLifecycle()` từ thư viện `androidx.lifecycle:lifecycle-runtime-compose`. Với danh sách dài, dùng `LazyColumn` thay vì dựng mọi item trong `Column`. Khi màn hình được gọi từ **module `:app` khác**, cần cung cấp điểm vào `public` thích hợp (chẳng hạn route hoặc hàm điều hướng), còn các Composable phụ trợ vẫn có thể giữ `internal` hoặc `private`.

### 5.4. WorkManager: giữ nhiệm vụ nền tách khỏi UI

Nếu ứng dụng cần đồng bộ ghi chú khi có kết nối, đặt `NotesSyncWorker` trong `feature.notes.sync`. Worker chịu trách nhiệm gọi use case/repository đồng bộ, trả về `Result.success()`, `Result.retry()` hoặc `Result.failure()` phù hợp. Worker **không gọi Composable** và không giữ tham chiếu trực tiếp tới `ViewModel` của màn hình. Trong hệ thống nhiều module, cấu hình WorkManager/DI cần có khả năng khởi tạo Worker; việc chọn visibility và constructor phải tương thích với cơ chế khởi tạo được sử dụng (ví dụ `WorkerFactory` hoặc Hilt).

Điểm quan trọng: lựa chọn modifier phải dựa vào **caller thực tế và cách Android/framework khởi tạo thành phần**, không chỉ nhìn tên package. Với Activity, Service, Worker và lớp được tạo qua reflection hoặc code generation, cần kiểm tra yêu cầu của manifest, thư viện và công cụ build trước khi thu hẹp visibility.

## 6. Những lỗi thiết kế thường gặp

| Dấu hiệu | Vấn đề | Hướng sửa |
| --- | --- | --- |
| Mọi lớp đều không ghi modifier (`public` mặc định). | Vô tình để lộ nhiều API không cần thiết. | Rà lại caller; dùng `private`/`internal` cho chi tiết triển khai. |
| Chuyển lớp vào package `internal` và nghĩ rằng đã hạn chế quyền truy cập. | Tên package không thay đổi phạm vi hiển thị. | Dùng modifier Kotlin và, nếu cần, ranh giới Gradle module. |
| Composable gọi thẳng `NoteDao`. | UI bị buộc vào schema và luồng dữ liệu của Room. | Gọi `ViewModel`/repository hoặc use case. |
| `ViewModel` công bố `MutableStateFlow` ra ngoài. | Caller có thể thay đổi trạng thái tùy ý. | Giữ `MutableStateFlow` ở `private`, công bố `StateFlow`. |
| Một package `utils` chứa mọi chức năng khó phân loại. | Khó biết ai sở hữu hành vi và vòng đời thay đổi. | Chuyển logic về package có trách nhiệm cụ thể; chỉ tạo `core` khi nhiều tính năng thật sự dùng chung. |
| Một `public` API nhận/trả về entity Room nội bộ. | Caller bị phụ thuộc vào mô hình lưu trữ hoặc phạm vi visibility không hợp lệ. | Dùng model domain/dto phù hợp, map ở data layer. |
| Ép mọi thành phần thành `private`/`internal`. | Gây lỗi truy cập khi hợp đồng cần dùng từ module khác hoặc framework. | Công khai **đúng điểm vào cần thiết**, thu hẹp các chi tiết còn lại. |

## 7. Bài thực hành: cải tổ một tính năng ghi chú

Cho dự án Android có một màn hình danh sách ghi chú bằng Jetpack Compose, lưu ghi chú trong Room và có kế hoạch đồng bộ bằng WorkManager. Hiện các file `NotesScreen.kt`, `NotesViewModel.kt`, `NoteDao.kt`, `NoteEntity.kt`, `RoomNotesRepository.kt`, `NotesSyncWorker.kt` đều nằm trong `com.example.notes`, và các khai báo đều là `public` mặc định. UI đang được tạo trong cùng Gradle module với các file đó.

Hãy thực hiện các yêu cầu:

1. Đề xuất package phù hợp cho từng file; nêu một câu về trách nhiệm của mỗi package.
2. Giữ `NotesRepository` làm hợp đồng giữa ViewModel và data layer. Chọn visibility cho interface, DAO, entity, implementation và các hàm chuyển đổi nội bộ. Giải thích lựa chọn khi **cả tính năng chỉ có một Gradle module**.
3. Refactor `ViewModel` để bên ngoài chỉ đọc được `StateFlow<NotesUiState>`, còn việc thay đổi `MutableStateFlow` chỉ nằm trong ViewModel.
4. Giả sử sau đó tách data sang `:core:data`, UI sang `:feature:notes` và hợp đồng repository sang `:core:domain`; xác định API nào cần được xuất `public`, nơi nào lắp ghép các module và vì sao không thể gọi trực tiếp lớp `internal` của module khác.
5. Tự kiểm tra: khi một màn hình bị đóng, WorkManager có nên tiếp tục đồng bộ bằng cách giữ tham chiếu đến `NotesViewModel` không? Giải thích hướng phụ thuộc hợp lý.

**Gợi ý đối chiếu sau khi tự làm:**

| Quyết định | Kết quả kỳ vọng |
| --- | --- |
| Phân package | `ui` cho Compose/ViewModel, `domain` cho model/hợp đồng, `data/local` cho DAO/entity, `data` cho repository implementation, `sync` cho Worker. |
| Phạm vi trong một module | Ưu tiên `internal` cho lớp chỉ phục vụ tính năng, `private` cho helper/file nội bộ; `public` cho API thực sự cần dùng ngoài module. |
| Trạng thái màn hình | `_uiState: MutableStateFlow` là `private`; `uiState: StateFlow` được công bố để UI collect. |
| Chia Gradle module | `:core:data` và `:feature:notes` cùng phụ thuộc hợp đồng `public` từ `:core:domain`; module cấu hình DI lắp ghép implementation, tránh tạo vòng phụ thuộc hoặc lộ DAO/Entity không cần thiết. |
| WorkManager | Worker làm việc với use case/repository; không giữ ViewModel hay phụ thuộc vào vòng đời màn hình. |

Một cấu trúc tốt cho phép người đọc trả lời hai câu hỏi ngay khi mở file: **“Thành phần này làm gì?”** (package) và **“Ai có quyền gọi hoặc sửa nó?”** (visibility). Duy trì hai ranh giới này nhất quán giúp dự án Kotlin/Android lớn dần mà vẫn dễ đọc, dễ kiểm thử và dễ thay thế công nghệ lưu trữ hoặc đồng bộ.
