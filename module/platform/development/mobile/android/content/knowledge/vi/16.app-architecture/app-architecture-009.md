# Chọn ranh giới module cùng chiều phụ thuộc để dễ thay đổi và kiểm thử

## Mục tiêu học tập

Khi ứng dụng **Android bằng Kotlin và Jetpack Compose** mở rộng, việc đặt toàn bộ màn hình, ViewModel, lớp Room, HTTP client và WorkManager trong một module **:app** có thể khiến thay đổi ở một phần kéo theo nhiều phần khác. Một tính năng nhỏ đôi khi phải biên dịch lại cả ứng dụng, các bài test phụ thuộc vào Android framework không cần thiết và lớp UI biết quá nhiều chi tiết lưu trữ.

**Modularization** là cách chia mã nguồn thành các đơn vị có **ranh giới trách nhiệm** và **đồ thị phụ thuộc rõ ràng**. Nhưng chia càng nhiều module không tự động tốt hơn: module phải có mức gắn kết hợp lý, public API phù hợp và **hướng phụ thuộc hỗ trợ thay đổi**.

Bài thuộc chương **Kiến trúc ứng dụng** hướng dẫn **chọn ranh giới module cùng chiều phụ thuộc để dễ thay đổi và kiểm thử**. Ví dụ xuyên suốt là ứng dụng ghi chú Android sử dụng **Jetpack Compose**, **ViewModel/StateFlow**, **Room** làm dữ liệu ngoại tuyến, **WorkManager** đồng bộ khi có mạng; ứng dụng được kiểm thử trên thiết bị, đo hiệu năng và chuẩn bị phát hành qua Google Play.

Sau bài học, bạn có thể:

- Phân biệt **package**, **Gradle module**, **tầng kiến trúc** và **tính năng nghiệp vụ**.
- Thiết kế đồ thị phụ thuộc không có vòng lặp; đọc đúng ý nghĩa của mũi tên **A → B**.
- Chọn ranh giới theo **trách nhiệm thay đổi**, khả năng kiểm thử và phạm vi chia sẻ thay vì chỉ theo tên lớp.
- Dùng **interface thuộc tầng hợp đồng** để UI và Worker không phụ thuộc trực tiếp Room/Retrofit.
- Bố trí **:app** làm nơi kết nối module và dependency injection; không để module feature tham chiếu lẫn nhau tùy tiện.
- Dùng **implementation** và **api** trong Gradle Kotlin DSL với ý thức về public API.
- Viết unit test dùng fake, integration test cho Room/network, test UI cho Compose và kiểm tra Worker độc lập.
- Quyết định **khi nào chưa nên tách module**, đồng thời lập lộ trình tách từ monolith có thể đo lường được.

> **Phạm vi ví dụ:** Đây là đề xuất kiến trúc học tập chứ không phải cấu trúc bắt buộc của mọi dự án Android. Các mẩu Kotlin/Gradle là minh họa của những module khác nhau; khi ghép thành dự án chạy được cần thêm package/import, plugin, dependency, Hilt/Room/WorkManager setup và cấu hình phiên bản phù hợp. Không chạy build hoặc test trong bài học này.

## 1. Gradle module không đồng nghĩa với package hoặc layer

Trước khi chia ranh giới, cần hiểu bốn khái niệm:

| Khái niệm | Định nghĩa | Ví dụ | Có tạo biên giới biên dịch? |
|---|---|---|---|
| **Kotlin package** | Namespace để nhóm lớp và tránh xung đột tên | **com.example.notes.ui** | Không tự tạo một Gradle module mới |
| **Gradle module** | Đơn vị build có plugin, dependency và mã/tài nguyên riêng | **:feature:notes**, **:data:notes** | Có, với cấu hình classpath và sản phẩm build riêng |
| **Tầng kiến trúc** | Vai trò trong dòng phụ thuộc và xử lý dữ liệu | UI, domain, data | Là quy ước thiết kế; có thể trùng hoặc không trùng module |
| **Tính năng (feature)** | Năng lực người dùng nhận biết | Danh sách/sửa ghi chú, cài đặt | Có thể gồm một hoặc nhiều module |

Ví dụ một dự án chỉ có **:app** nhưng phân package:

~~~text
app/
  src/main/java/com/example/notes/
    ui/
    domain/
    data/
    sync/
~~~

Cấu trúc này có **sự phân nhóm về mặt tên**, nhưng toàn bộ lớp vẫn nằm trong cùng module. Một composable có thể import trực tiếp **NoteDao** mà Gradle không tự ngăn. Vì thế, đổi package **không tự động thực thi chiều phụ thuộc**.

Khi chia module:

~~~text
app/
feature/notes/
domain/notes/
data/notes/
core/database/
core/network/
sync/notes/
core/designsystem/
~~~

Mỗi module có build configuration của riêng nó. Nếu **:feature:notes** không khai báo phụ thuộc **:core:database**, code trong feature **không thể import NoteDao** từ module đó qua classpath thông thường. Đây là một cơ chế thực thi ranh giới, không chỉ quy ước viết tài liệu.

**Chú ý:** Một module có thể chứa nhiều package; một tầng có thể có nhiều module; một feature có thể trải qua UI, domain và data. Không cần tạo một module cho từng class hoặc mỗi package.

## 2. Vì sao ranh giới module ảnh hưởng khả năng thay đổi?

Giả sử màn hình danh sách ghi chú được viết như sau:

~~~kotlin
class NotesViewModel(
    private val dao: NoteDao,
    private val api: NotesApi,
    private val workManager: WorkManager
) : ViewModel() {
    // UI phối hợp trực tiếp SQLite, HTTP và lên lịch công việc.
}
~~~

Đoạn mã trên không nhất thiết lỗi ngay, nhưng ViewModel đang biết ba công nghệ và chi tiết thực thi. Những thay đổi sau có thể ảnh hưởng thẳng UI:

- **Room:** thay bảng **notes**, tên cột hoặc câu SQL.
- **Network:** thay API endpoint, DTO, cơ chế xác thực.
- **WorkManager:** đổi chính sách enqueue, constraints hoặc tên Worker.
- **Kiểm thử:** cần tạo hoặc mock nhiều dependency Android để kiểm tra một quy tắc đơn giản như “lưu cục bộ rồi yêu cầu đồng bộ”.

Một hướng tốt hơn là để UI làm việc với **hợp đồng nghiệp vụ ổn định**:

~~~kotlin
class NotesViewModel(
    private val observeNotes: ObserveNotes,
    private val saveNote: SaveNote
) : ViewModel() {
    // Không cần biết NoteDao, Retrofit hay WorkManager.
}
~~~

Khi Room đổi schema, thay đổi tập trung ở module lưu trữ/triển khai. Khi WorkManager đổi cách lên lịch, hợp đồng **NotesSyncScheduler** có thể giữ nguyên. Unit test của ViewModel có thể truyền **fake** của các interface/use case.

**Mục tiêu không phải giấu mọi chi tiết phía sau interface.** Interface chỉ có giá trị khi nó nằm tại một ranh giới thực sự có lý do để thay đổi hoặc giúp kiểm thử. Một lớp có một implementation duy nhất và không vượt ranh giới module có thể chưa cần interface.

## 3. Đọc chiều phụ thuộc đúng cách

Trong bài, ký hiệu **A → B** nghĩa là:

> **Module A có dependency tại thời điểm biên dịch lên module B**. A được phép dùng những API mà B công khai; B **không** cần biết A.

Đây **không phải** mũi tên mô tả mọi lời gọi tại runtime. Một dependency injection container có thể khởi tạo đối tượng triển khai ở module data rồi cấp cho interface mà ViewModel sử dụng, dù UI **không import** lớp triển khai.

Một đồ thị tốt là **directed acyclic graph (DAG)**: từ mỗi module đi theo các mũi tên dependency sẽ **không quay lại chính module đó**.

~~~mermaid
flowchart TD
    APP[":app<br/>composition root"] --> FEATURE[":feature:notes<br/>Compose + ViewModel"]
    APP --> DATA[":data:notes<br/>repository implementation"]
    APP --> WORK[":sync:notes<br/>WorkManager implementation"]
    APP --> DESIGN[":core:designsystem<br/>Material theme"]
    FEATURE --> DOMAIN[":domain:notes<br/>model + contracts + use cases"]
    FEATURE --> DESIGN
    DATA --> DOMAIN
    DATA --> DATABASE[":core:database<br/>Room"]
    DATA --> NETWORK[":core:network<br/>HTTP client"]
    WORK --> DOMAIN
~~~

### Điều gì xảy ra ở runtime?

Luồng **lưu ghi chú** lại đi theo quan hệ đối tượng:

~~~mermaid
sequenceDiagram
    actor User as Người dùng
    participant UI as Compose/ViewModel
    participant UC as SaveNote use case
    participant R as NotesRepository interface
    participant DB as Room implementation
    participant S as NotesSyncScheduler interface
    participant WM as WorkManager implementation
    User->>UI: Nhấn Lưu
    UI->>UC: save(note)
    UC->>R: saveLocally(note)
    R->>DB: upsert pendingSync
    DB-->>R: Hoàn tất ghi
    R-->>UC: Hoàn tất
    UC->>S: requestSync()
    S->>WM: enqueueUniqueWork(...)
    UC-->>UI: Lưu cục bộ thành công
~~~

Mũi tên runtime **R → DB** không có nghĩa module **:domain:notes** compile-depend vào **:core:database**. **R** là một interface do domain định nghĩa; object triển khai nằm ở **:data:notes** và được kết nối khi ứng dụng khởi chạy.

**Đây là điểm quan trọng nhất của hướng phụ thuộc:** tầng chính sách và UI cần **hợp đồng**, còn adapter công nghệ phụ thuộc ngược vào hợp đồng ấy. Tầng domain không import Android Context, Room Entity hay WorkManager Result chỉ để phục vụ một implementation.

## 4. Từ ứng dụng nhỏ đến hệ module nhiều ranh giới

Không nên tách tám module ngay khi một dự án chỉ có một màn hình nhỏ. Có thể tiến hóa qua ba mức:

| Mức | Tổ chức | Khi phù hợp | Đánh đổi |
|---|---|---|---|
| **Nhỏ** | Một **:app** với package ui/domain/data | Prototype, nhóm nhỏ, vài lớp | Ranh giới chỉ là quy ước; nguy cơ import ngược khi lớn lên |
| **Trung bình** | **:app**, **:feature:notes**, **:core:data** hoặc **:data:notes** và hợp đồng được tách nếu cần | Tính năng tăng, UI cần test độc lập | Cần quản lý Gradle dependency và API giữa module |
| **Lớn hơn** | **:app**, **:feature:\***, **:domain:\***, **:data:\***, **:core:\*** và module worker | Nhiều nhóm/tính năng, thay đổi độc lập, thời gian build đáng quan tâm | Thêm cấu hình build, DI, test fixtures và quy ước API |

Ví dụ học tập của bài dùng cấu trúc đầy đủ để chỉ rõ ranh giới. **Đây không phải lời khuyên áp dụng nguyên xi cho mọi project.**

Các dấu hiệu đáng tách module:

- Hai phần ứng dụng thường được thay đổi và kiểm thử **độc lập**.
- Nhiều màn hình cùng dùng một **hợp đồng ổn định** nhưng triển khai data thay đổi thường xuyên.
- Feature UI có thể test mà không cần build database hoặc HTTP client thật.
- Mỗi nhóm có phạm vi code sở hữu rõ ràng.
- Một phần có dependency nặng/chuyên biệt mà phần khác không nên nhìn thấy.
- Đồ thị module giúp phát hiện import sai chiều và loại bỏ chu trình trước khi tích lũy nợ kỹ thuật.

Các dấu hiệu **chưa nên** tách:

- Module chỉ chứa một class chuyển tiếp vô nghĩa, mọi thay đổi đều phải sửa cùng lúc nhiều module.
- Public API bị đổi liên tục và mọi tầng buộc import implementation của nhau.
- Module chỉ được tạo để “có kiến trúc sạch” nhưng không có test, chủ sở hữu hoặc lợi ích cụ thể.
- Ranh giới buộc hàng chục DTO giống nhau được sao chép mà không có chính sách ánh xạ rõ ràng.

## 5. Chọn ranh giới theo năng lực nghiệp vụ và mức độ ổn định

Ví dụ ứng dụng ghi chú có các nhóm trách nhiệm:

| Module | Trách nhiệm chính | Có thể thay đổi vì lý do gì? | Không nên biết về |
|---|---|---|---|
| **:app** | Entry point, navigation tổng thể, kết nối DI, cấu hình ứng dụng | Điều hướng, build variant, khởi tạo app | Chi tiết SQL hoặc API nội bộ |
| **:feature:notes** | Compose screen, ViewModel, UI state/sự kiện | Thay đổi UX, thiết kế màn hình ghi chú | Room DAO, HTTP DTO, Worker class |
| **:domain:notes** | Model, interface, quy tắc nghiệp vụ/use case | Quy tắc ghi chú, lưu offline, điều phối save | Context, Room Entity, Retrofit, WorkManager |
| **:data:notes** | Triển khai NotesRepository, ánh xạ local/remote | Thay schema, API, chính sách sync dữ liệu | Composable và điều hướng |
| **:core:database** | RoomDatabase, DAO, Entity | Schema và migration | UI state, HTTP response |
| **:core:network** | HTTP API, DTO, client | Endpoint, API contract, auth transport | Compose |
| **:sync:notes** | Worker và scheduler thực thi công việc nền | Retry/constraints/policy | Màn hình ghi chú |
| **:core:designsystem** | Theme, typography, reusable UI | Thiết kế thương hiệu, dark mode | Repository của ghi chú |

**Đơn vị ranh giới nên xoay quanh lý do thay đổi.** Một module **:core:common** cho mọi thứ rất dễ biến thành “thùng chứa chung”: lớp UI, SQL helper và event nghiệp vụ cùng nằm trong đó. Nếu phải chia sẻ, nên đặt tên theo **trách nhiệm cụ thể**: **:core:designsystem**, **:core:database**, **:core:network**.

### Khi nào feature nên tách nhiều module?

Nếu ứng dụng có cả **ghi chú**, **tài khoản**, **cài đặt** và **thư viện ảnh**, các tính năng có thể có module riêng:

~~~text
:feature:notes
:feature:account
:feature:settings
:feature:gallery
~~~

Tuy nhiên, không phải vì có bốn màn hình thì bắt buộc có bốn module. Có thể nhóm các màn hình **cùng một năng lực và vòng thay đổi** vào một module. Ví dụ danh sách và chi tiết ghi chú thường có thể cùng thuộc **:feature:notes** ở giai đoạn đầu.

Một bài học về “chia theo feature” không có nghĩa bỏ hoàn toàn layer data/domain. **Feature module** tập trung code UI của năng lực; **data/domain** có thể chia theo cùng năng lực hoặc được gộp ở mức thích hợp, tùy quy mô.

## 6. Khai báo các module bằng Gradle Kotlin DSL

Ví dụ cấu trúc thư mục:

~~~text
notes-android/
  settings.gradle.kts
  app/
    build.gradle.kts
  feature/notes/
    build.gradle.kts
  domain/notes/
    build.gradle.kts
  data/notes/
    build.gradle.kts
  core/database/
    build.gradle.kts
  core/network/
    build.gradle.kts
  core/designsystem/
    build.gradle.kts
  sync/notes/
    build.gradle.kts
~~~

Trong **settings.gradle.kts**, khai báo đường dẫn Gradle module:

~~~kotlin
include(":app")
include(":feature:notes")
include(":domain:notes")
include(":data:notes")
include(":core:database")
include(":core:network")
include(":core:designsystem")
include(":sync:notes")
~~~

Đây là ví dụ **những dòng include**; một settings file thực tế còn cần phần cấu hình plugin repositories, dependency resolution và root project theo dự án.

### Chọn plugin phù hợp

- **:app**: dùng plugin **com.android.application**.
- **:feature:notes**, **:data:notes**, **:core:database**, **:core:network** (nếu chứa Android code), **:core:designsystem**, **:sync:notes**: thường là **com.android.library** và plugin Kotlin cho Android theo phiên bản công cụ.
- **:domain:notes**: có thể là **Kotlin JVM library** nếu chỉ có model/interface/use case và không cần Android Context/resources. Điều này giúp unit test nhanh, dễ chạy ngoài thiết bị.

Một số dự án dùng **convention plugins** hoặc **version catalog** để tránh lặp cấu hình Java/Kotlin target, Compose, KSP/Hilt và test dependencies ở từng module. Nhưng không cần tạo cả hệ build logic ngay cho một dự án nhỏ; dùng cách thiết lập nhất quán với toolchain.

### Dependency ví dụ cho UI

Trong **feature/notes/build.gradle.kts**:

~~~kotlin
dependencies {
    implementation(project(":domain:notes"))
    implementation(project(":core:designsystem"))

    // Thêm Compose Material 3, Lifecycle, Hilt và test
    // dependencies bằng version catalog của dự án.
}
~~~

Ở đây **:feature:notes** **không** thêm dependency vào **:data:notes**, **:core:database**, **:core:network** hoặc **:sync:notes**. Đó là cách cấu hình build thực thi quy tắc UI không biết implementation.

Trong **data/notes/build.gradle.kts**:

~~~kotlin
dependencies {
    implementation(project(":domain:notes"))
    implementation(project(":core:database"))
    implementation(project(":core:network"))
}
~~~

Trong **sync/notes/build.gradle.kts**:

~~~kotlin
dependencies {
    implementation(project(":domain:notes"))

    // WorkManager + integration DI tùy dự án.
}
~~~

Và trong **app/build.gradle.kts**:

~~~kotlin
dependencies {
    implementation(project(":feature:notes"))
    implementation(project(":data:notes"))
    implementation(project(":sync:notes"))
    implementation(project(":core:designsystem"))
}
~~~

**:app** có nhiệm vụ kết nối các implementation; việc nó phụ thuộc cả feature và data **không có nghĩa** feature phụ thuộc data. Khi sử dụng Hilt hoặc cách DI tương tự, cần cấu hình đầy đủ plugin/annotation processor và bảo đảm các bindings ở module library được đóng gói/khám phá từ app.

### implementation khác api

| Cú pháp | Ý nghĩa sử dụng | Hướng dẫn |
|---|---|---|
| **implementation(project(":domain:notes"))** | Module hiện tại dùng dependency trong phần triển khai | Lựa chọn mặc định cho đa số dependency |
| **api(project(":domain:notes"))** | Công khai dependency cho consumer thông qua API dependency | Chỉ dùng khi consumer thực sự cần API công khai của dependency đó |
| **testImplementation(...)** | Dependency cho source set kiểm thử của module | Dùng fake, JUnit, coroutines-test,... |
| **androidTestImplementation(...)** | Dependency cho instrumented Android tests | Dùng Compose UI test, Room instrumented tests,... |

Dùng **api** quá rộng khiến classpath consumer lớn hơn và rò rỉ chi tiết implementation, làm thay đổi nhỏ ở một module có thể ảnh hưởng nhiều nơi. Dùng **implementation** giúp che dependency ở compile API khi có thể. Tuy nhiên, nếu public API của module lộ kiểu từ dependency khác, consumer có thể vẫn cần biết kiểu đó; hãy thiết kế API rõ ràng thay vì chỉ đổi keyword để che một dependency không phù hợp.

**Không mặc định thêm mọi module vào :app như api.** Thường **implementation** là đủ. Phụ thuộc để chạy được (runtime) và phụ thuộc public API phải được suy xét riêng.

## 7. Đặt hợp đồng nghiệp vụ ở nơi UI và implementation cùng nhìn thấy

Đây là bước quan trọng nhất để **đổi Room/API mà không sửa UI**. Trong **:domain:notes**, định nghĩa model và hợp đồng:

~~~kotlin
package com.example.notes.domain

import kotlinx.coroutines.flow.Flow

data class Note(
    val id: Long,
    val title: String,
    val body: String,
    val pendingSync: Boolean = false
)

interface NotesRepository {
    fun observeNotes(): Flow<List<Note>>

    suspend fun saveLocally(note: Note)

    suspend fun synchronizePending()
}

interface NotesSyncScheduler {
    fun requestSync()
}
~~~

**Không có import Room, Retrofit, Context hoặc WorkManager** trong những hợp đồng này. Domain chỉ cần Kotlin và coroutines Flow. Đây là đặc điểm giúp unit test và thay implementation dễ hơn.

### Model chung không đồng nghĩa database entity

Một **Note** của domain phục vụ cách ứng dụng hiểu dữ liệu; **NoteEntity** phục vụ schema Room; **NotePayload** phục vụ network contract.

Không nên đặt annotation Room **@Entity** trực tiếp lên **Note** chỉ để tiết kiệm việc ánh xạ nếu làm vậy buộc feature/domain phụ thuộc công nghệ lưu trữ. Việc ánh xạ có chi phí code nhưng đổi lại cho phép API, schema và UI tiến hóa tách biệt. Với app rất nhỏ, có thể chấp nhận chia sẻ model có chủ đích, nhưng phải hiểu đánh đổi.

### Use case diễn đạt thứ tự nghiệp vụ

Một use case ở **:domain:notes** có thể điều phối quy tắc **lưu cục bộ trước, rồi yêu cầu đồng bộ**:

~~~kotlin
package com.example.notes.domain

class SaveNote(
    private val repository: NotesRepository,
    private val syncScheduler: NotesSyncScheduler
) {
    suspend operator fun invoke(note: Note) {
        repository.saveLocally(note)
        syncScheduler.requestSync()
    }
}
~~~

Điểm đáng chú ý:

1. **saveLocally()** là suspend function được chờ hoàn tất.
2. Chỉ sau khi ghi cục bộ thành công mới gọi **requestSync()**.
3. **NotesSyncScheduler** là interface, không có WorkManager trong domain.
4. Unit test có thể thay cả repository lẫn scheduler bằng fake.

**Phân biệt kết quả:** nếu ghi Room đã thành công nhưng yêu cầu enqueue thất bại, dữ liệu local vẫn có thể đã lưu. Không nên tùy tiện tuyên bố toàn bộ thao tác “chưa lưu” rồi xóa bản nháp. Khi triển khai, cần phân biệt **LocalSaveSuccess/SyncQueued/SyncSchedulingFailed** hoặc có cơ chế quét các bản ghi pending để thử lên lịch lại. Đây là quyết định nghiệp vụ offline-first quan trọng.

**Chỉ tạo use case khi nó có vai trò.** Nếu thao tác chỉ chuyển tiếp thẳng một hàm repository, một ViewModel nhỏ có thể gọi interface trực tiếp. Trong bài này, SaveNote chứa **quy tắc thứ tự và hai hợp đồng**, nên là điểm tách có lý do.

## 8. :core:database giữ Room; :core:network giữ HTTP

### Room trong :core:database

Ví dụ đơn giản:

~~~kotlin
@Entity(tableName = "notes")
data class NoteEntity(
    @PrimaryKey val id: Long,
    val title: String,
    val body: String,
    val updatedAt: Long,
    val pendingSync: Boolean
)

@Dao
interface NoteDao {
    @Query("SELECT * FROM notes ORDER BY updatedAt DESC")
    fun observeAll(): Flow<List<NoteEntity>>

    @Upsert
    suspend fun upsert(note: NoteEntity)

    @Query(
        "SELECT * FROM notes " +
            "WHERE pendingSync = 1 ORDER BY updatedAt ASC"
    )
    suspend fun pendingNotes(): List<NoteEntity>

    @Query(
        "UPDATE notes SET pendingSync = 0 " +
            "WHERE id = :id AND updatedAt = :expectedUpdatedAt"
    )
    suspend fun markSyncedIfUnchanged(
        id: Long,
        expectedUpdatedAt: Long
    ): Int
}
~~~

**Giả định:** đã khai báo các import Room (**Entity**, **PrimaryKey**, **Dao**, **Query**, **Upsert**) và dependency Room cần thiết. **updatedAt** ở đây được dùng làm dấu phiên bản minh họa; trong hệ thống thật nên có version/revision ổn định để tránh hai lần cập nhật có timestamp trùng nhau và xử lý tranh chấp.

Điều kiện **updatedAt = expectedUpdatedAt** khi xác nhận đồng bộ nhằm tránh việc một Worker gửi phiên bản cũ rồi xóa nhầm cờ **pendingSync** của một phiên bản mới vừa được người dùng sửa. Đây chỉ là một phần của giải pháp đồng bộ, chưa thay thế hoàn toàn conflict resolution và transaction.

Lớp **NoteDao** không cần biết giao diện Compose. Đồng thời **:feature:notes** cũng không được compile-depend vào DAO này.

### HTTP trong :core:network

Ví dụ giao diện API:

~~~kotlin
data class NotePayload(
    val title: String,
    val body: String,
    val updatedAt: Long
)

interface NotesRemoteApi {
    @PUT("notes/{id}")
    suspend fun putNote(
        @Path("id") id: Long,
        @Body payload: NotePayload
    )
}
~~~

Đây là dạng API minh họa tương thích phong cách Retrofit. Đường dẫn và phương thức **PUT** chỉ là ví dụ giả định; backend thực tế có thể yêu cầu xác thực, version, ETag, idempotency key hoặc response riêng. Module network không trả Compose **UiState**.

**Đặt DTO gần API mà nó phục vụ.** Khi API thay schema, adapter data có thể đổi ánh xạ mà không buộc UI và domain sửa tất cả màn hình.

## 9. :data:notes thực thi repository bằng Room và mạng

Module **:data:notes** có thể import cả domain contract, DAO và HTTP API. Một triển khai rút gọn:

~~~kotlin
class RoomFirstNotesRepository(
    private val dao: NoteDao,
    private val remoteApi: NotesRemoteApi,
    private val clock: Clock
) : NotesRepository {

    override fun observeNotes(): Flow<List<Note>> =
        dao.observeAll().map { entities ->
            entities.map { entity ->
                Note(
                    id = entity.id,
                    title = entity.title,
                    body = entity.body,
                    pendingSync = entity.pendingSync
                )
            }
        }

    override suspend fun saveLocally(note: Note) {
        val entity = NoteEntity(
            id = note.id,
            title = note.title,
            body = note.body,
            updatedAt = clock.nowEpochMillis(),
            pendingSync = true
        )
        dao.upsert(entity)
    }

    override suspend fun synchronizePending() {
        for (entity in dao.pendingNotes()) {
            currentCoroutineContext().ensureActive()

            remoteApi.putNote(
                id = entity.id,
                payload = NotePayload(
                    title = entity.title,
                    body = entity.body,
                    updatedAt = entity.updatedAt
                )
            )

            dao.markSyncedIfUnchanged(
                id = entity.id,
                expectedUpdatedAt = entity.updatedAt
            )
        }
    }
}
~~~

**Clock** ở đây là một interface nhỏ để thay thời gian hệ thống bằng đồng hồ giả trong test:

~~~kotlin
interface Clock {
    fun nowEpochMillis(): Long
}

class SystemClock : Clock {
    override fun nowEpochMillis(): Long =
        System.currentTimeMillis()
}
~~~

Để tránh rối ranh giới, **Clock** có thể nằm trong module data như chi tiết kiểm thử của implementation, không bắt buộc là public API của domain. Ví dụ **currentCoroutineContext().ensureActive()** giúp vòng lặp dài tôn trọng cancellation; cần import **kotlinx.coroutines** tương ứng.

**Cần bổ sung khi triển khai thực tế:**

- Ghi và cập nhật trạng thái local theo transaction khi cần bảo đảm tính nhất quán.
- Xử lý phiên bản bản ghi để tránh mất chỉnh sửa cạnh tranh.
- Quy tắc retry cho lỗi mạng, mã HTTP và lỗi xác thực.
- Bảo đảm thao tác gửi lên server là **idempotent** hoặc được bảo vệ bằng request ID phù hợp.
- Lưu/khôi phục việc cần đồng bộ sau process death.
- Nếu clock không đơn điệu hoặc hai lần lưu có timestamp bằng nhau, dùng **revision/version** do database quản lý thay vì chỉ dựa vào thời gian.
- Không đánh dấu đồng bộ thành công nếu request HTTP lỗi hoặc server không xác nhận theo contract.

**Không đưa logic hiển thị Snackbar/Toast hoặc Modifier vào lớp này.** Repository có thể ném lỗi miền nghiệp vụ hoặc trả kết quả có cấu trúc; ViewModel/UI quyết định cách diễn đạt.

### Vì sao tách :core:database và :data:notes?

**:core:database** biết cách lưu và truy vấn bảng, trong khi **:data:notes** quyết định **khi nào lưu**, **khi nào lấy từ local/remote**, **ánh xạ dữ liệu** và **quy tắc đồng bộ**. Nếu ngày mai thay đổi API remote, database không cần đổi. Nếu schema Room đổi, UI và domain không cần import Entity mới.

Ở ứng dụng nhỏ, hai trách nhiệm này có thể ở chung một module **:data:notes** nhưng tách package bên trong. Khi nhiều feature sử dụng cùng một AppDatabase, tách module database có thể hợp lý hơn.

## 10. WorkManager ở :sync:notes, không nằm trong ViewModel

Một công việc đồng bộ có thể cần chạy tiếp sau khi người dùng đóng màn hình. Vì thế **viewModelScope** không phải nơi sở hữu lâu dài của lần đồng bộ. **WorkManager** đảm nhiệm việc lên lịch và thực thi theo điều kiện hệ thống.

Module **:sync:notes** chứa implementation của **NotesSyncScheduler**:

~~~kotlin
class WorkManagerNotesSyncScheduler(
    private val workManager: WorkManager
) : NotesSyncScheduler {

    override fun requestSync() {
        val request =
            OneTimeWorkRequestBuilder<NotesSyncWorker>()
                .setConstraints(
                    Constraints.Builder()
                        .setRequiredNetworkType(
                            NetworkType.CONNECTED
                        )
                        .build()
                )
                .build()

        workManager.enqueueUniqueWork(
            "notes-sync",
            ExistingWorkPolicy.KEEP,
            request
        )
    }
}
~~~

**WorkManager**, **OneTimeWorkRequestBuilder**, **Constraints**, **NetworkType** và **ExistingWorkPolicy** thuộc AndroidX WorkManager. Scheduler biết Worker cụ thể; domain chỉ biết **NotesSyncScheduler** interface.

Worker gọi lại repository interface:

~~~kotlin
class NotesSyncWorker(
    appContext: Context,
    params: WorkerParameters,
    private val repository: NotesRepository
) : CoroutineWorker(appContext, params) {

    override suspend fun doWork(): Result =
        try {
            repository.synchronizePending()
            Result.success()
        } catch (cancelled: CancellationException) {
            throw cancelled
        } catch (network: IOException) {
            Result.retry()
        } catch (unexpected: Exception) {
            Result.failure()
        }
}
~~~

Đây là **mô hình constructor để hiểu dependency**, **chưa phải Worker có thể được WorkManager khởi tạo trực tiếp**. Ứng dụng phải cấu hình **WorkerFactory** hoặc tích hợp Hilt với **@HiltWorker/@AssistedInject**, **@Assisted Context/WorkerParameters** và factory tương ứng. Không dùng constructor có tham số repository tùy ý mà kỳ vọng WorkManager tự biết tạo nó.

### Vì sao hướng phụ thuộc vẫn đúng?

- **:sync:notes → :domain:notes** vì Worker và scheduler dùng contract ở domain.
- **:data:notes → :domain:notes** vì repository implementation tuân theo contract.
- **:app** biết hai implementation để kết nối DI.
- **:sync:notes không cần → :data:notes**; Worker không import lớp **RoomFirstNotesRepository**.

Khi người dùng nhấn Lưu, use case gọi scheduler interface; WorkManager thực thi Worker khi đủ điều kiện, Worker gọi repository interface; DI cấp implementation dữ liệu. Đây là một chuỗi runtime **đi qua những interface ổn định**, trong khi đồ thị compile-time vẫn không có vòng lặp.

### Cẩn thận với ExistingWorkPolicy.KEEP

**KEEP** tránh enqueue một công việc trùng khi unique work tương ứng vẫn đang hoạt động. Nó có thể phù hợp để gộp nhiều yêu cầu đồng bộ, nhưng **không bảo đảm tự chạy thêm một lượt** nếu một bản ghi mới xuất hiện sau khi Worker đã đọc danh sách pending trong lúc công việc hiện tại vẫn đang chạy.

Giải pháp hệ thống cần cân nhắc:

- Worker xử lý đến khi không còn dữ liệu cần đồng bộ trong một ngưỡng thực thi hợp lý.
- Có cơ chế yêu cầu lại hoặc khởi tạo lại quét pending khi ứng dụng mở/lifecycle hoặc định kỳ.
- Duy trì trạng thái pending bền vững trong Room để lần đồng bộ tiếp theo không bỏ sót.
- Chọn chính sách unique work phù hợp với semantics và kiểm thử race condition thực tế.

**WorkManager có thể retry hoặc chạy lại công việc.** Tầng data phải an toàn với lặp yêu cầu; không thiết kế nghiệp vụ với giả định “Worker luôn thực thi chính xác một lần”.

## 11. :app là composition root: nối interface với implementation

Để module feature chỉ biết interface mà runtime vẫn sử dụng Room và WorkManager, cần một nơi **kết nối các đối tượng**. Đó thường là **:app**, có thể sử dụng Hilt, Dagger hoặc manual dependency injection.

### Manual DI để hiểu bản chất

~~~kotlin
val repository: NotesRepository =
    RoomFirstNotesRepository(
        dao = noteDao,
        remoteApi = notesApi,
        clock = SystemClock()
    )

val scheduler: NotesSyncScheduler =
    WorkManagerNotesSyncScheduler(workManager)

val saveNote = SaveNote(repository, scheduler)
~~~

Các biến **noteDao**, **notesApi** và **workManager** được giả định đã được tạo bởi phần khởi tạo ứng dụng; ví dụ chỉ thể hiện cách cấp instance, không phải mã khởi tạo Android hoàn chỉnh.

Khi test, thay bằng:

~~~kotlin
val saveNote = SaveNote(
    repository = FakeNotesRepository(),
    syncScheduler = FakeNotesSyncScheduler()
)
~~~

Không cần Room, Retrofit hoặc WorkManager để kiểm tra thứ tự điều phối của use case.

### Ví dụ binding Hilt

Trong module **:data:notes**, nếu implementation có constructor injection hợp lệ, tạo binding:

~~~kotlin
@Module
@InstallIn(SingletonComponent::class)
abstract class NotesRepositoryBindings {

    @Binds
    abstract fun bindNotesRepository(
        implementation: RoomFirstNotesRepository
    ): NotesRepository
}
~~~

Với Hilt, **RoomFirstNotesRepository** cần được cung cấp bằng **@Inject constructor** hoặc provider phù hợp; các dependency **NoteDao/NotesRemoteApi/Clock** cũng cần binding. Module **:sync:notes** tương tự bind **WorkManagerNotesSyncScheduler** sang **NotesSyncScheduler**; **SaveNote** cần provider hoặc constructor injection.

**:app** phải thiết lập Hilt application và module dependencies phù hợp, cùng cấu hình WorkerFactory cho CoroutineWorker nếu dùng Hilt Worker. Đây là yêu cầu build/runtime thực tế; mẩu annotation trên chưa phải cấu hình DI đầy đủ.

**Dependency injection không làm biến mất compile dependency.** Hilt giúp runtime tạo object nhưng không tự sửa một đồ thị module có vòng lặp hoặc ngăn feature import nhầm DAO. Hai khía cạnh phải được thiết kế cùng nhau:

1. **Gradle graph** quyết định module nào được compile-time nhìn thấy.
2. **DI bindings** quyết định implementation nào phục vụ interface tại runtime.

## 12. Compose và ViewModel chỉ nhận domain contract

Trong **:feature:notes**, ViewModel quản lý trạng thái hiển thị, không tạo RoomDatabase hoặc WorkManager từ Android Context.

~~~kotlin
data class NotesUiState(
    val notes: List<Note> = emptyList(),
    val isSaving: Boolean = false,
    val saveError: Boolean = false
)

class NotesViewModel(
    private val repository: NotesRepository,
    private val saveNote: SaveNote
) : ViewModel() {

    private val _saving = MutableStateFlow(false)
    private val _saveError = MutableStateFlow(false)

    val uiState: StateFlow<NotesUiState> =
        combine(
            repository.observeNotes(),
            _saving,
            _saveError
        ) { notes, saving, error ->
            NotesUiState(notes, saving, error)
        }.stateIn(
            scope = viewModelScope,
            started = SharingStarted.WhileSubscribed(5_000L),
            initialValue = NotesUiState()
        )

    fun save(note: Note) {
        if (_saving.value) return

        viewModelScope.launch {
            if (_saving.value) return@launch
            _saving.value = true
            _saveError.value = false

            try {
                saveNote(note)
            } catch (cancelled: CancellationException) {
                throw cancelled
            } catch (error: Exception) {
                _saveError.value = true
            } finally {
                _saving.value = false
            }
        }
    }
}
~~~

Đây là ViewModel rút gọn cho bài học về ranh giới module. Cần import các API **ViewModel**, **viewModelScope**, **Flow**, **combine**, **MutableStateFlow**, **stateIn**, **SharingStarted**, **CancellationException** và **launch**. Ứng dụng thật nên biểu diễn kết quả **đã lưu local nhưng chưa enqueue work** riêng với lỗi ghi dữ liệu để không báo sai trạng thái.

**Chú ý đồng thời:** kiểm tra **_saving.value** trước khi launch là hướng giảm thao tác lặp, nhưng nếu có nhiều nguồn sự kiện đồng thời, cần bảo đảm serialize/atomicity theo chính sách sản phẩm; chỉ một Boolean không thay thế cơ chế idempotency hoặc transaction ở repository.

### UI stateless và Route thu thập StateFlow

~~~kotlin
@Composable
fun NotesScreen(
    state: NotesUiState,
    onSave: (Note) -> Unit,
    onOpenNote: (Long) -> Unit
) {
    Column {
        if (state.saveError) {
            Text("Có lỗi khi lưu hoặc lên lịch đồng bộ")
        }

        LazyColumn {
            items(
                items = state.notes,
                key = { note -> note.id }
            ) { note ->
                Row {
                    Text(
                        text = note.title,
                        modifier = Modifier.weight(1f)
                    )
                    TextButton(
                        onClick = { onOpenNote(note.id) }
                    ) {
                        Text("Mở")
                    }
                }
            }
        }

        // Form editor thật có thể gọi onSave(note) khi xác nhận.
    }
}
~~~

Trong một ứng dụng có hỗ trợ bản địa hóa, các chuỗi trực tiếp trong code ví dụ nên được chuyển sang **strings.xml**. Composable này không cần import DAO/Retrofit/Hilt, thuận lợi cho Preview và Compose UI test.

Route nối ViewModel với UI:

~~~kotlin
@Composable
fun NotesRoute(
    viewModel: NotesViewModel,
    onOpenNote: (Long) -> Unit
) {
    val state by viewModel.uiState.collectAsStateWithLifecycle()

    NotesScreen(
        state = state,
        onSave = viewModel::save,
        onOpenNote = onOpenNote
    )
}
~~~

**onOpenNote** là callback điều hướng do **:app** cung cấp. Nhờ vậy feature không phụ thuộc một navigation graph toàn cục hoặc module feature khác.

### Navigation không nên kéo feature này vào feature khác

Một anti-pattern:

~~~kotlin
// Nằm trong :feature:notes — không nên bắt buộc phụ thuộc
// trực tiếp vào màn hình của feature khác:
AccountScreen(...)
~~~

Thay vào đó, UI feature phát một sự kiện **onOpenAccount()** và **:app** quyết định chuyển màn hình. Nếu hai feature cần truyền dữ liệu, ưu tiên **ID hoặc kiểu hợp đồng nhỏ và ổn định** thay vì truyền cả Activity, DAO hoặc state holder của feature kia.

Ví dụ cấu hình navigation ở **:app**:

~~~kotlin
NavHost(
    navController = navController,
    startDestination = "notes"
) {
    composable("notes") {
        NotesRoute(
            viewModel = notesViewModel,
            onOpenNote = { id ->
                navController.navigate("note/$id")
            }
        )
    }

    composable("note/{id}") { entry ->
        // Tầng app chọn route chi tiết và truyền noteId.
    }
}
~~~

**notesViewModel** trong đoạn này là instance được lấy theo lifecycle/DI thích hợp; đây không phải mã điều hướng hoàn chỉnh. Khi sử dụng navigation có kiểu route, có thể dùng API type-safe tương ứng phiên bản. Điểm kiến trúc vẫn là **:app sở hữu navigation graph**, feature cung cấp UI entry point và các callback.

## 13. Public API module: càng hẹp càng dễ thay đổi

Một module có hai loại code:

1. **Public contract**: kiểu và hàm mà module khác được phép dùng.
2. **Internal implementation**: lớp ánh xạ, DAO, DTO, helper, chi tiết UI chỉ cần trong module.

Kotlin có từ khóa **internal**, giới hạn tính nhìn thấy trong module Kotlin tương ứng:

~~~kotlin
internal fun NoteEntity.toDomain(): Note =
    Note(
        id = id,
        title = title,
        body = body,
        pendingSync = pendingSync
    )
~~~

Nếu function này ở **:data:notes**, module feature không nên truy cập nó; feature nhận Note từ NotesRepository.

**Không phải mọi API public đều xấu.** Nhưng mỗi kiểu public làm tăng khả năng module khác phụ thuộc vào chi tiết hiện tại. Khi schema đổi, số chỗ cần sửa có thể tăng theo số consumer của kiểu ấy.

### Interface nên thuộc phía nào?

Có hai cách thường gặp:

- **Contract ở module domain/API ổn định** mà cả feature và implementation phụ thuộc vào.
- **Contract ở module consumer** nếu một feature là nơi duy nhất cần một khả năng hẹp và cấu trúc cho phép adapter triển khai phụ thuộc theo đúng chiều.

Điều bắt buộc không phải tên **domain**, mà là **module sử dụng hợp đồng không bị buộc phụ thuộc vào implementation**. Trong ví dụ này, đặt **NotesRepository** trong **:domain:notes** vì UI và Worker cùng cần, còn RoomFirstNotesRepository tuân theo interface.

Tránh kiểu “tạo một module **:core:interfaces** chứa mọi interface của toàn công ty” nếu hợp đồng thực ra chỉ thuộc một nghiệp vụ. Điều đó tạo ra ranh giới mơ hồ và tăng thay đổi lan truyền.

### Bảo vệ định dạng dữ liệu trong public API

Không nên cho UI nhận:

~~~kotlin
Flow<List<NoteEntity>>
~~~

nếu **NoteEntity** là Room schema nội bộ. Một field mới, migration hoặc việc đổi ORM có thể làm UI phụ thuộc trực tiếp vào chi tiết persistence.

Thay bằng:

~~~kotlin
Flow<List<Note>>
~~~

với Note là domain model nhỏ, có ý nghĩa nghiệp vụ. Nếu UI chỉ cần title và ID, có thể dùng **NoteListItemUiModel** được ViewModel ánh xạ từ Note; không nhất thiết đem toàn bộ nội dung body qua một list item.

## 14. Kiểm thử qua ranh giới module bằng fake và contract

Khi **:domain:notes** không phụ thuộc Android framework, có thể dùng **JVM unit test** nhanh để xác nhận quy tắc điều phối mà không phải dựng cơ sở dữ liệu thật.

### Kiểm tra thứ tự lưu rồi yêu cầu đồng bộ

Ví dụ test của **SaveNote**:

~~~kotlin
class FakeNotesRepository(
    private val events: MutableList<String>
) : NotesRepository {
    private val values = MutableStateFlow<List<Note>>(emptyList())

    override fun observeNotes(): Flow<List<Note>> = values

    override suspend fun saveLocally(note: Note) {
        events += "save-local"
        values.value = values.value + note
    }

    override suspend fun synchronizePending() {
        events += "sync"
    }
}

class FakeNotesSyncScheduler(
    private val events: MutableList<String>
) : NotesSyncScheduler {
    override fun requestSync() {
        events += "schedule"
    }
}

class SaveNoteTest {
    @Test
    fun savesLocallyBeforeScheduling() = runTest {
        val events = mutableListOf<String>()

        val useCase = SaveNote(
            repository = FakeNotesRepository(events),
            syncScheduler = FakeNotesSyncScheduler(events)
        )

        useCase(
            Note(
                id = 7L,
                title = "Kotlin Flow",
                body = "Luồng dữ liệu"
            )
        )

        assertEquals(
            listOf("save-local", "schedule"),
            events
        )
    }
}
~~~

Đoạn test cần import **MutableStateFlow**, **Flow**, **runTest**, **@Test** và **assertEquals** từ các thư viện Kotlin coroutines-test/JUnit. Không có **RoomDatabase**, **WorkManager** hay Android Context nào được tạo.

### Kiểm tra ghi thất bại thì không lên lịch

~~~kotlin
class FailingNotesRepository : NotesRepository {
    override fun observeNotes(): Flow<List<Note>> =
        flowOf(emptyList())

    override suspend fun saveLocally(note: Note) {
        throw IllegalStateException("Local write failed")
    }

    override suspend fun synchronizePending() = Unit
}

class SaveNoteFailureTest {
    @Test
    fun doesNotScheduleWhenLocalSaveFails() = runTest {
        val events = mutableListOf<String>()
        val useCase = SaveNote(
            repository = FailingNotesRepository(),
            syncScheduler = FakeNotesSyncScheduler(events)
        )

        try {
            useCase(Note(9L, "Bản nháp", "Nội dung"))
            fail("Đã mong đợi lỗi ghi")
        } catch (expected: IllegalStateException) {
            // Ghi local thất bại.
        }

        assertTrue(events.isEmpty())
    }
}
~~~

**Test thứ hai dùng class JUnit 4** và tái sử dụng FakeNotesSyncScheduler đã khai báo ở ví dụ trước. Cần thêm import **flowOf**, **runTest**, **@Test**, **assertTrue**, **fail** và các kiểu ứng dụng khi đưa vào tệp test của dự án. Điều quan trọng là **lỗi lưu local ngăn việc requestSync**, còn ghi thành công cho phép yêu cầu scheduler.

### Vì sao fake hữu ích hơn mock framework trong tình huống này?

Fake mô phỏng **hành vi thực của interface** ở mức đơn giản: ghi lại events, phát Flow, có thể ném lỗi. Nó kiểm tra quy tắc theo thứ tự mà không ràng buộc test vào số lượng các lời gọi nội bộ như **dao.upsert** hay HTTP request.

Mock có thể hợp lý trong một số test, nhưng nếu unit test của ViewModel phải giả lập hàng chục lời gọi Room/Retrofit/WorkManager thì đó là tín hiệu ranh giới module hoặc hợp đồng chưa đủ gọn.

### Kiểm thử theo từng tầng

| Tầng/module | Loại test nên ưu tiên | Cần Android runtime/thiết bị? |
|---|---|---|
| **:domain:notes** | JVM unit test cho use case, validation, retry policy thuần Kotlin | Thường không |
| **:feature:notes** | ViewModel test với fake repository/scheduler; Compose UI test với state/callback mẫu | ViewModel JVM test thường không; Compose UI test thường instrumented hoặc môi trường hỗ trợ |
| **:core:database** | Room migration, DAO query, transaction với in-memory DB | Tùy loại test; Room instrumented test là lựa chọn phổ biến |
| **:core:network** | API/DTO serialization, contract test với mock HTTP server | Có thể JVM nếu networking lib hỗ trợ |
| **:data:notes** | Integration test mapper và repository với fake DAO/HTTP; race/version logic | Tùy cách thay dependency |
| **:sync:notes** | Worker/scheduler test với WorkManager test helpers/fake repo | Thường cần Android test environment |
| **:app** | Navigation, khởi tạo DI, end-to-end và smoke tests | Có thể cần Emulator/thiết bị |

**Bí quyết:** không bắt unit test của domain phải khởi chạy cả ứng dụng chỉ vì domain import một lớp thuộc Android. Nếu test nhỏ vẫn cần Room thật, hãy xem lại public API và hướng phụ thuộc.

## 15. Kiểm tra đồ thị dependency và ngăn chu trình

Một đồ thị phụ thuộc tốt cần dễ đọc và dễ kiểm tra. Có thể xem cấu hình dependency Gradle của từng module bằng các lệnh phù hợp:

~~~text
./gradlew :feature:notes:dependencies --configuration debugCompileClasspath
./gradlew :app:dependencies --configuration debugRuntimeClasspath
~~~

Lệnh trên là **tham khảo để người học chạy trong dự án thật**, không phải lệnh đã được thực thi trong bài. Với module Kotlin JVM thuần hoặc một build variant khác, tên configuration tương ứng có thể khác; cần xem các configuration thực tế của project.

### Phát hiện chu trình

Ví dụ sai:

~~~text
:feature:notes → :data:notes
:data:notes → :feature:notes
~~~

Nếu cả hai khai báo Gradle dependency lên nhau, đây là **cycle**. Nhưng ngay cả khi Gradle chưa tạo cycle, hướng phụ thuộc vẫn có thể sai:

~~~text
:feature:notes → :data:notes → :domain:notes
~~~

Đồ thị trên không có vòng nhưng UI vẫn compile-depend vào data implementation, khiến thay đổi chi tiết Room hoặc HTTP dễ lan đến feature. **Không có cycle là điều kiện cần, chưa đủ để có kiến trúc dễ thay đổi.**

Một ví dụ đảo chiều hợp lý:

~~~text
:feature:notes → :domain:notes
:data:notes    → :domain:notes
:app           → :feature:notes, :data:notes
~~~

### Kiểm tra dependency leak qua api

Nếu **:feature:notes** sử dụng:

~~~kotlin
api(project(":data:notes"))
~~~

và không có lý do API công khai để expose data, consumer có thể dần import lớp data thông qua module feature. Thay vì chữa bằng quy ước miệng, nên loại dependency UI→data không cần thiết và chỉ khai báo **implementation(project(":domain:notes"))**.

Có thể bổ sung **architecture tests** hoặc quy tắc build logic kiểm tra dependency được phép. Nhưng quy tắc phải phản ánh đồ thị đã chốt, không chỉ chặn tên package theo regex mà không hiểu ngữ cảnh.

## 16. Một thay đổi thật ảnh hưởng module nào?

Đo tác dụng của kiến trúc bằng **kịch bản thay đổi**, không chỉ bằng hình vẽ.

| Thay đổi được yêu cầu | Module chính cần sửa | Module lý tưởng không cần sửa |
|---|---|---|
| Thay kiểu card Compose, thêm Dark Mode | **:feature:notes**, **:core:designsystem** | **:core:database**, **:core:network** |
| Đổi cột **updatedAt** hoặc migration Room | **:core:database**, mapping tại **:data:notes** | **:feature:notes**, **:domain:notes** nếu contract giữ nguyên |
| Đổi endpoint và payload API | **:core:network**, **:data:notes** | **:feature:notes**, **:domain:notes** nếu nghiệp vụ không đổi |
| Đổi thời điểm đồng bộ, thêm network constraints | **:sync:notes** | **:feature:notes**, **:core:database** |
| Đổi quy tắc “lưu local rồi enqueue” | **:domain:notes** use case và test | Theme, UI component nếu API giữ nguyên |
| Thêm một nhãn UI được dịch | **:feature:notes** resources | Repository, DAO, Worker |
| Thay navigation root | **:app** | DAO, HTTP DTO, domain model |
| Thêm một tính năng người dùng mới | Module feature mới, app navigation, các hợp đồng cần thiết | Các feature khác không liên quan |

**Giới hạn của bảng:** nếu một thay đổi thực sự làm đổi nghiệp vụ/domain contract, UI và data có thể cùng phải sửa. Module hóa **không hứa mọi thay đổi chỉ chạm một file**; nó giúp phạm vi thay đổi **có thể dự đoán**, API được kiểm soát và test theo tầng.

### Định lượng thay vì cảm giác

Khi cân nhắc split module, nhóm có thể theo dõi:

- **Số module chạm tới** khi sửa một tính năng.
- **Thời gian incremental build** của thay đổi UI so với thay đổi data.
- **Số test cần chạy lại** và tỷ lệ flakiness.
- **Số import vượt ranh giới** hoặc public API bị lộ không chủ ý.
- **Tần suất sửa đồng thời** hai module được cho là độc lập.
- **Chi phí setup** Gradle/DI/test fixture phát sinh sau split.

Không kết luận build chắc chắn nhanh hơn chỉ vì số module tăng. Thời gian build còn phụ thuộc Gradle configuration, annotation processing, KSP, remote/local cache, cấu hình build và khả năng biên dịch song song.

## 17. Những anti-pattern thường gặp

| Anti-pattern | Tại sao gây khó đổi/test? | Hướng sửa |
|---|---|---|
| **One module per class** | Quá nhiều Gradle project, public API rời rạc | Gộp theo năng lực và lý do thay đổi |
| **:core:common chứa mọi thứ** | Mọi feature đều phụ thuộc module khổng lồ | Tách trách nhiệm chung cụ thể hoặc để code gần nơi sử dụng |
| **Feature import DAO** | UI bị ràng buộc schema và database runtime | Feature dùng domain repository/use case |
| **Domain import Android Context** | Unit test bị kéo vào Android framework | Đẩy platform API xuống adapter module, trừ trường hợp abstraction thật sự cần platform |
| **DTO Retrofit truyền thẳng đến Composable** | Endpoint đổi làm UI đổi theo | Map DTO → domain → UiState |
| **Feature A gọi màn hình Feature B trực tiếp** | Dependency chéo giữa features, navigation khó thay | Callback/route contract, app wiring |
| **Worker import ViewModel** | Job nền phụ thuộc lifecycle UI | Worker gọi contract/repository; ViewModel quan sát trạng thái |
| **Mọi thứ đều có interface, kể cả helper private** | Tăng boilerplate và làm contract khó hiểu | Interface ở biên thực sự có consumer/test seam |
| **Dùng api thay implementation mọi nơi** | Compile classpath và API leak lớn hơn | Mặc định implementation, api khi công khai thật sự cần |
| **Chia module nhưng có cycle** | Gradle build không tạo được đồ thị hợp lệ | Dời hợp đồng về module ổn định, đảo chiều implementation |
| **:app chứa mọi business logic** | Composition root biến thành “god module” | App wiring; domain/use case điều phối nghiệp vụ |
| **Hilt được xem là giải pháp thay module boundary** | DI không tự ngăn compile dependency sai | Thiết kế Gradle DAG và binding riêng |
| **Unit test luôn dựng Room/WorkManager thật** | Test chậm, khó cô lập lỗi | Dùng fake contract; integration test riêng cho adapter |
| **Đổi interface liên tục vì từng màn hình** | Hợp đồng thiếu ổn định, mọi module phải sửa | Định nghĩa hợp đồng theo năng lực thực, tránh đưa UI state vào domain |

### Bẫy “kiến trúc sạch chỉ là ba thư mục”

Có thể đặt các thư mục **ui**, **domain**, **data** nhưng không giới hạn hướng import; sau một thời gian, code lại gọi ngược nhau. Cấu trúc package có ích để đọc source, nhưng **chưa đủ bảo đảm kiến trúc** nếu không có code review, test, hoặc Gradle/module dependency thực thi ranh giới.

### Bẫy trừu tượng hóa sớm

Một màn hình tĩnh với một nguồn dữ liệu nội bộ chưa chắc cần 8 module, 15 interface, 12 use case và một framework DI lớn. Hãy bắt đầu với **biên giới có giá trị hiện tại**, rồi tách khi trách nhiệm thay đổi và kiểm thử cho thấy lợi ích cụ thể. Kiến trúc tốt **giảm tổng độ phức tạp**, không chỉ tăng số lượng lớp trông “đúng mẫu”.

## 18. Lộ trình tách một monolith :app mà không phá chức năng

Giả sử dự án đã có các package **ui**, **database**, **network**, **sync** trong một **:app**. Một lộ trình an toàn:

1. **Vẽ dependency hiện tại.** Ghi module/package nào import lớp nào. Xác định chu trình logic và nơi UI gọi DAO/API.
2. **Khoanh một năng lực ổn định**, ví dụ ghi chú, tránh tách nhiều feature cùng lúc.
3. **Rút hợp đồng NotesRepository** và model Note ra nơi không phụ thuộc Android nếu phù hợp. Viết unit test cho hợp đồng/use case.
4. **Thay UI sử dụng contract**, không gọi Room DAO hoặc WorkManager trực tiếp từ ViewModel.
5. **Tách module domain**, kiểm tra compilation của domain và test JVM trước.
6. **Tách module data và adapter**, giữ mapper cho Entity/DTO, chạy integration test DAO/API và xác minh không đổi hành vi offline.
7. **Tách feature UI**, chuyển resource và Compose screen phù hợp; :app giữ navigation wiring.
8. **Tách Worker/scheduler nếu có lợi**, bảo đảm WorkManager factory và dependency injection vẫn tạo được worker khi app chạy.
9. **Chạy smoke tests**, điều hướng màn hình, nhập/lưu ghi chú, mất mạng rồi đồng bộ và process recreation.
10. **Đo chi phí/hiệu quả**, theo dõi build time, thời gian test, số dependency leak và số file cần sửa trong một thay đổi; điều chỉnh ranh giới khi cần.

**Nguyên tắc migration:** mỗi bước nên để ứng dụng **build và chạy lại được** trước khi tách bước tiếp theo. Không chuyển hàng loạt lớp theo tên package mà bỏ qua DI bindings, AndroidManifest merge, resource namespace, Room migration và WorkerFactory.

### Giữ nguyên hành vi offline-first khi tách module

Việc di chuyển file sang module mới **không được thay đổi** các bất biến dữ liệu:

- Ghi local thành công trước khi UI báo đã lưu cục bộ.
- Bản ghi pendingSync được giữ bền vững cho tới khi server xác nhận.
- Lỗi mạng không xóa dữ liệu cục bộ.
- WorkManager có thể retry, worker tôn trọng cancellation.
- UI quan sát Room Flow và hiển thị trạng thái mới sau khi thay đổi.
- Các thay đổi schema có migration và kiểm thử cần thiết.

Nếu sau modularization app có vẻ chạy nhưng không khôi phục dữ liệu sau process death, đó là lỗi chức năng chứ không phải “chuyện nhỏ của build”.

## 19. Bài thực hành: chọn module và chiều phụ thuộc

### Đề bài

Nhóm đang phát triển ứng dụng ghi chú với các chức năng:

- **Màn hình ghi chú:** Compose hiển thị danh sách và biểu mẫu sửa.
- **Nghiệp vụ:** Lưu ghi chú cục bộ trước, sau đó yêu cầu đồng bộ.
- **Lưu trữ:** Room lưu ghi chú và cờ pendingSync.
- **Mạng:** API gửi dữ liệu lên server.
- **Tác vụ nền:** WorkManager đồng bộ khi có mạng.
- **Giao diện dùng chung:** Material theme, spacing và thành phần button.

Các thành viên đề xuất phụ thuộc:

~~~text
:feature:notes → :core:database
:feature:notes → :sync:notes
:data:notes → :feature:notes
:sync:notes → :data:notes
:app → mọi module
~~~

**Yêu cầu:**

1. Chỉ ra **ít nhất ba vấn đề** của đồ thị đề xuất.
2. Thiết kế đồ thị mới **không có cycle** và cho phép UI test bằng fake repository mà không cần Room.
3. Gán từng trách nhiệm vào **:app, :feature:notes, :domain:notes, :data:notes, :core:database, :core:network, :sync:notes, :core:designsystem**.
4. Định nghĩa một interface phù hợp để ViewModel quan sát danh sách ghi chú và yêu cầu lưu local, một interface phù hợp để use case yêu cầu đồng bộ.
5. Viết unit test xác nhận **saveLocally** hoàn tất trước **requestSync**, và không requestSync nếu saveLocally thất bại.
6. Mô tả những module phải thay đổi khi API server đổi payload nhưng nghiệp vụ ghi chú không đổi.
7. Thảo luận một tình huống **chưa đáng tách thành 8 module** và cách tổ chức nhẹ hơn.

### Gợi ý tự đối chiếu: đồ thị đề xuất

~~~text
:app → :feature:notes
:app → :data:notes
:app → :sync:notes
:app → :core:designsystem

:feature:notes → :domain:notes
:feature:notes → :core:designsystem

:data:notes → :domain:notes
:data:notes → :core:database
:data:notes → :core:network

:sync:notes → :domain:notes
~~~

Mũi tên này là compile-time dependency, không phải luồng object runtime.

**Các vấn đề trong đồ thị ban đầu:**

- **:feature:notes → :core:database**: UI biết công nghệ và schema lưu trữ.
- **:feature:notes → :sync:notes**: UI bị ràng buộc trực tiếp vào Worker/WorkManager implementation.
- **:data:notes → :feature:notes**: tầng data phụ thuộc vào UI, trái chiều trách nhiệm.
- **:sync:notes → :data:notes** có thể tránh bằng interface ở domain, giúp worker test bằng fake. Một dependency từ sync sang data không luôn tạo cycle, nhưng trong ví dụ có lợi hơn khi đảo sang hợp đồng.
- **:app → mọi module** chưa chắc sai về DI wiring, nhưng app nên import những gì cần để khởi tạo và điều hướng, không trở thành nơi gọi chi tiết DAO và business logic.

**Một đáp án tốt** đặt **NotesRepository** và **NotesSyncScheduler** trong **:domain:notes**; **:data:notes** và **:sync:notes** lần lượt triển khai. Use case **SaveNote** phụ thuộc hai interface để thực hiện thứ tự.

### Tự kiểm tra các tình huống thay đổi

| Tình huống độc lập | Module dự kiến sửa | Điều không cần đổi nếu contract ổn định |
|---|---|---|
| API đổi tên trường trong payload | **:core:network**, mapping **:data:notes** | **:feature:notes**, **:domain:notes** |
| Đổi màu chủ đạo Material 3 | **:core:designsystem** | Room DAO, HTTP API |
| Thay chính sách WorkManager từ KEEP sang chiến lược khác | **:sync:notes**, test scheduler | Form Compose và DAO nếu contract giữ nguyên |
| Thêm nhãn lỗi trong màn hình | **:feature:notes** resources/UI | API/Room |
| Tách tìm kiếm ghi chú thành feature mới | Feature, navigation và hợp đồng cần thiết | Không buộc sửa schema nếu dữ liệu/contract giữ nguyên |

Mỗi hàng là **một trường hợp độc lập**. Không cộng dồn các thay đổi giả định thành một yêu cầu duy nhất.

### Câu hỏi mở

- Nếu **:domain:notes** liên tục đổi mỗi khi :feature:notes chỉnh màu và khoảng cách, ranh giới nào có thể đang bị vi phạm?
- Nếu mọi lần sửa một DTO HTTP đều buộc test ViewModel sửa mock theo DTO mới, interface đang lộ chi tiết nào?
- Nếu tách 8 module làm build chậm hơn đáng kể và không tăng test isolation, nhóm nên đo, gộp hay tiếp tục tách?
- Nếu WorkManager enqueue thất bại sau khi Room đã ghi thành công, câu “Lưu thành công” cần có ý nghĩa gì với người dùng?
- Nếu hai feature cùng dùng một kiểu dữ liệu, nên chia sẻ **domain model**, **DTO của mạng**, hay **Entity của database**?

**Gợi ý trả lời:** UI style không nên lan vào domain; DTO transport không nên rò tới ViewModel; cần đo tác động thực rồi cân nhắc gộp có chủ đích; local save và sync scheduling là hai kết quả cần phân biệt; chia sẻ model/hợp đồng có ý nghĩa nghiệp vụ thay vì đưa DTO/Entity ra giao diện.

## 20. Checklist nghiệm thu

- [ ] Mỗi module có **một trách nhiệm chính** và lý do thay đổi tương đối rõ.
- [ ] Đồ thị Gradle dependency không có cycle.
- [ ] **UI feature không import Room DAO, Retrofit DTO, Worker implementation** nếu không có ràng buộc nghiệp vụ đặc biệt được giải thích.
- [ ] Hợp đồng đặt tại nơi UI và implementation cùng phụ thuộc theo chiều phù hợp.
- [ ] Domain không bị buộc dùng Android Context/resources nếu chỉ chứa logic Kotlin thuần.
- [ ] :app giữ trách nhiệm kết nối DI và navigation, tránh thành “god module”.
- [ ] Đã chọn **implementation** mặc định và chỉ dùng **api** khi public dependency là chủ ý.
- [ ] Room Entity và HTTP DTO được ánh xạ sang model miền hoặc UI model phù hợp.
- [ ] ViewModel/Composable có thể test bằng fake mà không phải tạo Room/WorkManager thật.
- [ ] WorkManager chạy qua repository contract; policy retry, idempotency và trạng thái pending được xác định.
- [ ] Không nhầm “lưu cục bộ” với “đồng bộ server đã hoàn tất”.
- [ ] Module feature giao tiếp với nhau qua navigation callback hoặc contract, không tham chiếu màn hình nội bộ tùy tiện.
- [ ] Có unit test domain, integration test data, Worker test và UI/smoke test theo nhu cầu.
- [ ] Quyết định split đã được cân nhắc với build time, test isolation, quyền sở hữu và chi phí thiết lập.
- [ ] Khi refactor module, dữ liệu Room, migration, DI, manifest, resources và hành vi offline-first vẫn đúng.

## 21. Tổng kết

**Chọn ranh giới module cùng chiều phụ thuộc** là cách bảo vệ thay đổi và tạo những điểm kiểm thử có ý nghĩa. **Gradle module** thực thi quyền nhìn thấy code; **interface/hợp đồng** bảo vệ UI và nghiệp vụ khỏi triển khai Room, HTTP và WorkManager; **:app** kết nối các phần khi runtime. Đồ thị phụ thuộc lý tưởng **không có chu trình** và hướng về **hợp đồng ổn định**, không hướng từ domain về UI hay từ feature về DAO/DTO.

Trong ứng dụng ghi chú Android dùng Kotlin, Jetpack Compose, ViewModel, Room và WorkManager, cách chia minh họa cho phép đổi UI mà không sửa database, đổi API mà ít ảnh hưởng màn hình, và viết unit test **SaveNote** bằng fake mà không khởi động thiết bị. Nhưng module hóa chỉ đáng làm khi **lợi ích cô lập thay đổi và kiểm thử lớn hơn chi phí module mới**. Hãy bắt đầu từ năng lực, thử một thay đổi thật, đo tác động rồi điều chỉnh ranh giới.

### Tài liệu tham khảo

- [Android Developers — Guide to app architecture](https://developer.android.com/topic/architecture)
- [Android Developers — Guide to Android app modularization](https://developer.android.com/topic/modularization)
- [Android Developers — Common modularization patterns](https://developer.android.com/topic/modularization/patterns)
- [Android Developers — Architecture recommendations](https://developer.android.com/topic/architecture/recommendations)
- [Android Developers — Dependency injection with Hilt](https://developer.android.com/training/dependency-injection/hilt-android)
- [Android Developers — Kotlin Flow and Room](https://developer.android.com/training/data-storage/room/async-queries)
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager)
- [Android Developers — Testing in Android](https://developer.android.com/training/testing)
- [Gradle User Manual — API and implementation separation](https://docs.gradle.org/current/userguide/java_library_plugin.html#sec:java_library_separation)

