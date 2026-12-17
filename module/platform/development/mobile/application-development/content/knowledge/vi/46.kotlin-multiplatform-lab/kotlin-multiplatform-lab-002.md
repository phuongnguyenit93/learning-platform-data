# Tách commonMain, androidMain và iosMain để giữ mã nghiệp vụ độc lập với giao diện

> **Chương:** Kotlin Multiplatform thực hành  
> **Phạm vi học phần:** MOBILE_APPLICATION_DEVELOPMENT — thiết kế, kiểm thử và phát hành ứng dụng Android/iOS; làm việc với SDK native, vòng đời, quyền truy cập, lưu trữ offline và tác vụ nền; đánh giá khi nào nên chia sẻ mã và khi nào nên giữ triển khai native.  
> **Mục tiêu:** Thiết kế một shared module Kotlin Multiplatform (KMP) có business/domain logic trong commonMain, phần phụ thuộc Android trong androidMain và phần phụ thuộc Apple platforms trong iosMain. Tích hợp shared logic vào Android UI và iOS UI native mà không buộc business layer phụ thuộc framework giao diện.  
> **Công nghệ tham chiếu:** Kotlin Multiplatform, Kotlin coroutines/Flow, Gradle source sets, Android SDK/Jetpack Compose và Swift/SwiftUI. Dependency/API versions phải được chọn tương thích với Kotlin Gradle Plugin, Android Gradle Plugin, Xcode và các targets thực tế của dự án.

Một nhóm sản phẩm muốn phát hành ứng dụng ghi chú công việc trên Android và iOS. Hai ứng dụng cần dùng chung quy tắc kiểm tra tiêu đề, trạng thái công việc, lọc/tìm kiếm, sắp xếp và một số use cases. Tuy nhiên Android dùng Jetpack Compose, ViewModel, Room và Android lifecycle; iOS dùng SwiftUI, Swift concurrency, Keychain/Core Data hoặc storage native và scene lifecycle. Nếu đưa toàn bộ code vào một module chung rồi để nó phụ thuộc Android Context, UIKit hoặc Compose, phần chia sẻ sẽ bị khóa vào một nền tảng. Nếu cố chia sẻ mọi thứ, UI và platform behavior có thể trở nên gượng ép.

Kotlin Multiplatform cho phép chia sẻ mã theo source set. Trong bài thực hành này, **commonMain** giữ domain model, business rules, use cases và contracts trung lập nền tảng; **androidMain** chứa adapter cần Android SDK; **iosMain** chứa adapter cần Foundation/UIKit hoặc Apple frameworks. Android UI và iOS UI vẫn được xây bằng công nghệ native tương ứng. Shared code không quyết định pixel layout, navigation presentation hay permission prompt; nó chỉ cung cấp quy tắc và dữ liệu mà hai UI cùng sử dụng.

## 1. Bài toán và mục tiêu kiến trúc

### 1.1. Dự án FieldTasks

FieldTasks là ứng dụng quản lý công việc offline. Người dùng có thể tạo task, sửa tiêu đề/mô tả, đánh dấu hoàn thành, tìm kiếm và lọc theo trạng thái. App có thể thêm sync/reminders sau này, nhưng phiên bản bài học tập trung vào business logic dùng chung và ranh giới native.

### 1.2. Những gì nên chia sẻ

- Domain models và value objects không phụ thuộc Android/iOS.
- Validation và business invariants.
- Use cases: tạo task, đổi trạng thái, lọc, sắp xếp và tính derived state.
- Repository interfaces và error/result contracts.
- Serialization/domain mapping nếu không phụ thuộc platform API.
- Quy tắc retry/backoff hoặc sync policy nếu có thể mô tả độc lập UI/OS.
- Unit tests cho business behavior trong commonTest.

### 1.3. Những gì thường nên giữ native

- UI widgets, layout, animations và navigation presentation.
- Android Activity/Service/WorkManager/permission APIs.
- iOS UIViewController/SwiftUI/scene lifecycle/BGTaskScheduler.
- Camera, Bluetooth, HealthKit, Core Location và các permission prompts.
- Platform storage/keychain/keystore adapters.
- Push registration và OS-specific notification handling.
- Native SDK integration khi API hoặc lifecycle khác biệt đáng kể.

### 1.4. Không chia sẻ vì mục tiêu phần trăm

Không cần ép mọi dòng code vào commonMain. Một module chỉ nên chia sẻ phần có semantics thực sự giống nhau. UI native có thể tạo trải nghiệm tốt hơn và tận dụng platform conventions. Shared business rules giảm duplication; platform adapters giữ quyền truy cập SDK và lifecycle đúng cách.

### 1.5. Acceptance criteria

1. Domain rules có thể chạy trong commonTest mà không cần Android emulator hoặc iOS simulator.
2. commonMain không import android.*, UIKit, SwiftUI, Room Android-only hoặc Context.
3. Android app gọi shared use cases từ Kotlin và render bằng Compose.
4. iOS app gọi shared use cases từ Swift và render bằng SwiftUI.
5. Platform-specific dependencies được inject qua composition root hoặc factory rõ ràng.
6. Hai app dùng cùng rule validation/status/filter và cho kết quả tương đương.
7. Build target Android và ít nhất một iOS target được xác minh trong CI phù hợp môi trường.

### 1.6. Sơ đồ kiến trúc

~~~mermaid
flowchart TB
    subgraph AND["Android application"]
        AC["Compose UI / ViewModel"]
        AA["Android adapters"]
    end
    subgraph IOS["iOS application"]
        IC["SwiftUI / Swift state"]
        IA["iOS adapters"]
    end
    subgraph SHARED["Kotlin Multiplatform shared module"]
        CM["commonMain: domain, rules, use cases, contracts"]
    end
    AC --> CM
    IC --> CM
    AA --> CM
    IA --> CM
    AC --> AA
    IC --> IA
~~~

UI gọi shared API; platform adapters cung cấp clock/storage/network/OS services theo contract. Shared code không cần biết UI framework đang dùng.

### 1.7. Ba câu hỏi trước khi tạo source set

- Quy tắc nào thực sự giống nhau giữa Android/iOS?
- API nào phụ thuộc OS, lifecycle, hardware hoặc permission?
- Ai tạo và inject implementation vào shared use case ở mỗi app composition root?

Nếu không trả lời được câu thứ ba, rất dễ tạo singleton hoặc expect/actual factory không rõ vòng đời.

## 2. Source sets và ranh giới trách nhiệm

### 2.1. commonMain

commonMain là source set dùng chung cho mọi target đã cấu hình. Đặt domain model, validation, business rules, interfaces, shared use cases và code chỉ dùng API có sẵn trong common Kotlin. Không import java.io, Android Context, UIKit, SwiftUI hay framework chỉ tồn tại trên một target.

### 2.2. androidMain

androidMain chứa implementation phụ thuộc Android SDK: Context, Android Room driver, DataStore Android, Keystore, WorkManager, Android-specific network/storage adapters và platform entry points. Không đặt business rule chung ở đây nếu iOS cũng cần cùng rule.

### 2.3. iosMain

iosMain chứa implementation dùng chung cho iOS targets: Foundation, Apple platform APIs qua Kotlin/Native interop, native database driver, Keychain adapter hoặc platform factory. Source set này thường được chia sẻ bởi iosArm64, iosSimulatorArm64 và các iOS targets khác qua default hierarchy template.

### 2.4. commonTest

commonTest chứa test cho domain/use cases và contracts không phụ thuộc platform. Những test này có thể chạy trên các targets hỗ trợ; một số target/host cần cấu hình riêng. Không giả mọi test commonTest tự động chạy trên mọi simulator chỉ vì source set tồn tại.

### 2.5. Source set hierarchy

| Source set | Phạm vi | Ví dụ |
| --- | --- | --- |
| commonMain | Tất cả targets | Task, validation, use cases |
| commonTest | Shared tests | Rule và invariant tests |
| androidMain | Android target | Android storage/clock adapter |
| androidUnitTest | Android host tests nếu project cấu hình | Adapter tests không cần device |
| iosMain | Các iOS targets | Foundation/Native adapter |
| iosTest | iOS tests theo hierarchy/plugin config | Native adapter tests |
| iosArm64Main / iosSimulatorArm64Main | Chỉ target cụ thể khi cần | API/interop chỉ hỗ trợ target đó |

Tên test source set và hierarchy cụ thể phụ thuộc KMP plugin/toolchain version; kiểm source set tree do Gradle tạo trong project.

### 2.6. Dependency rule

Platform source set có thể phụ thuộc commonMain. commonMain không được phụ thuộc ngược androidMain/iosMain. Android UI module và iOS app tiêu thụ shared module qua public API. Không để domain module import Compose hoặc SwiftUI.

### 2.7. Ví dụ dependency direction

~~~mermaid
flowchart LR
    AND["androidApp"] --> SH["shared"]
    IOS["iosApp"] --> SH
    AND --> AD["androidMain adapter"]
    IOS --> ID["iosMain adapter"]
    AD --> CONTRACT["commonMain contracts"]
    ID --> CONTRACT
    SH --> CONTRACT
~~~

Sơ đồ rút gọn. Trong một Gradle KMP module, androidMain/iosMain là source sets của shared; app modules gọi public API của shared và có thể tự cung cấp platform dependencies.

### 2.8. UI độc lập với shared module

Android UI có thể dùng Compose/ViewModel/Navigation; iOS UI có thể dùng SwiftUI/NavigationStack/Observable state. Hai UI không cần giống nhau về cấu trúc component. Chúng chỉ cần gọi cùng use case và thể hiện cùng business semantics.

### 2.9. Tránh commonMain chứa AndroidX

Một số thư viện có multiplatform artifacts, một số chỉ có Android artifact. Chỉ thêm dependency vào commonMain nếu artifact hỗ trợ tất cả targets cần build. Nếu chỉ hỗ trợ Android, đặt trong androidMain hoặc Android app module.

### 2.10. Tránh commonMain chứa Apple framework

Foundation/UIKit/SwiftUI không phải common Kotlin API. Kotlin/Native có thể gọi Apple frameworks trong iosMain; code này không thể biên dịch cho Android/common target. Giữ interop tại adapter boundary.

## 3. Cấu trúc repository và Gradle KMP

### 3.1. Cấu trúc thư mục gợi ý

~~~text
fieldtasks/
  androidApp/
    src/main/
      AndroidManifest.xml
      kotlin/.../MainActivity.kt
      kotlin/.../TaskScreens.kt
  iosApp/
    FieldTasks.xcodeproj/
    FieldTasks/
      App.swift
      TaskListView.swift
      TaskDetailView.swift
  shared/
    build.gradle.kts
    src/
      commonMain/kotlin/com/example/fieldtasks/
        model/
        rules/
        repository/
        usecase/
        service/
      commonTest/kotlin/com/example/fieldtasks/
      androidMain/kotlin/com/example/fieldtasks/
        storage/
        platform/
      iosMain/kotlin/com/example/fieldtasks/
        storage/
        platform/
  gradle/
    libs.versions.toml
  settings.gradle.kts
  build.gradle.kts
~~~

### 3.2. Trách nhiệm của từng thư mục

androidApp và iosApp là app shells: manifest/Info.plist, native UI, app lifecycle, navigation, platform DI và distribution configuration. shared là KMP library chứa source sets. Không đặt Xcode project bên trong commonMain; không đưa Android Activity vào shared common source.

### 3.3. Plugin và targets

~~~kotlin
plugins {
    alias(libs.plugins.kotlin.multiplatform)
    alias(libs.plugins.android.library)
}

kotlin {
    androidTarget()
    iosArm64()
    iosSimulatorArm64()

    sourceSets {
        commonMain.dependencies {
            // Dependencies phải hỗ trợ tất cả targets được khai báo.
        }
        commonTest.dependencies {
            implementation(kotlin("test"))
        }
        androidMain.dependencies {
            // Android-only libraries.
        }
        iosMain.dependencies {
            // Kotlin/Native compatible libraries.
        }
    }
}

android {
    namespace = "com.example.fieldtasks.shared"
    compileSdk = 35
    defaultConfig {
        minSdk = 26
    }
}
~~~

Đây là skeleton minh họa, không phải build.gradle.kts hoàn chỉnh. Plugin aliases, Android target DSL và block android phụ thuộc Kotlin Gradle Plugin/AGP version; compileSdk/minSdk ở đây chỉ là ví dụ. Cấu hình đúng theo compatibility matrix và Android plugin hiện dùng trong repository.

### 3.4. iOS targets

Khai báo targets theo thiết bị cần hỗ trợ, thường có iosArm64 cho thiết bị thật và iosSimulatorArm64 cho Apple Silicon simulator. iosX64 chỉ cần nếu còn hỗ trợ Intel simulator. Không thêm target không có trong support matrix vì nó tăng build/test cost.

### 3.5. Default hierarchy template

Kotlin Gradle Plugin có thể tạo source set hierarchy cho targets. iosMain thường là source set trung gian dùng chung giữa iOS device/simulator targets. Nếu cần custom hierarchy, kiểm cấu hình để không tạo source set trùng hoặc làm mất default hierarchy.

### 3.6. Framework binary

~~~kotlin
kotlin {
    iosArm64()
    iosSimulatorArm64()

    targets.withType<org.jetbrains.kotlin.gradle.plugin.mpp.KotlinNativeTarget>()
        .configureEach {
            binaries.framework {
                baseName = "Shared"
                isStatic = true
            }
        }
}
~~~

Ví dụ tạo framework để iOS app link. Static/dynamic framework, framework export và integration method cần quyết định theo Xcode/build setup; không copy nguyên snippet nếu target configuration khác. Một số plugin versions cung cấp DSL/target APIs khác.

### 3.7. iOS integration

Có thể tích hợp framework KMP vào Xcode bằng direct integration/Gradle build phase hoặc CocoaPods plugin theo toolchain và project setup. Đảm bảo Xcode build gọi đúng Gradle task cho device/simulator architecture. Không link framework build cho simulator vào device archive.

### 3.8. Version catalog

Quản lý Kotlin, KMP plugin, AGP, Compose, Room/SQLDelight/Ktor và test libraries qua version catalog. Pin version rõ, kiểm release notes và compatibility. Không để version plugin khác nhau giữa root và shared module.

### 3.9. Dependency placement

| Dependency type | Source set gợi ý |
| --- | --- |
| Kotlin standard library/common coroutines | commonMain nếu multiplatform-compatible |
| Shared serialization/validation | commonMain nếu hỗ trợ targets |
| Android Room/AndroidX API | androidMain hoặc androidApp |
| Android Keystore/WorkManager | androidMain hoặc androidApp |
| NativeSqliteDriver/Apple APIs | iosMain |
| SwiftUI/UIKit | iosApp |
| Jetpack Compose UI | androidApp hoặc Android-specific source set |

### 3.10. Build tasks và kiểm tra target

Các Gradle task sinh ra phụ thuộc targets/plugin. Dùng tasks list của project để xem task thực tế; không đoán tên task iOS framework/test. CI phải build Android target và framework cho iOS simulator/device target được hỗ trợ.

### 3.11. Không dùng platform source set như nơi chứa mọi code khó chia sẻ

Nếu một rule nghiệp vụ chỉ được implement trong androidMain và iOS phải copy lại, xem có thể chuyển rule đó về commonMain dưới dạng pure Kotlin hay không. Ngược lại, không đẩy OS lifecycle/permission vào commonMain chỉ để đạt tỷ lệ chia sẻ cao.

### 3.12. Build configuration và secrets

Shared library không nên chứa signing credentials, API secrets hoặc environment-specific endpoints hardcode. App modules cấu hình signing/distribution; runtime config được inject theo environment. Build constants có thể chia sẻ qua interface nhưng không được coi client-side value là secret.

## 4. Xây domain model và business rules trong commonMain

### 4.1. Domain model

~~~kotlin
package com.example.fieldtasks.model

enum class TaskStatus {
    OPEN,
    DONE
}

data class Task(
    val id: String,
    val title: String,
    val description: String,
    val status: TaskStatus,
    val createdAtEpochMillis: Long,
    val updatedAtEpochMillis: Long
)
~~~

Model chỉ dùng Kotlin types. Không chứa Compose state, Android Uri, NSDate, NSManagedObject hoặc Room Entity. Nếu platform UI cần display model riêng, map ở app layer.

### 4.2. Invariants

- ID không rỗng và không đổi khi sửa task.
- Title sau trim phải có ít nhất một ký tự.
- Description có thể rỗng.
- Task mới bắt đầu ở OPEN.
- Chuyển trạng thái không đổi createdAt.
- updatedAt thay đổi khi mutation thành công.
- Business logic không đọc system clock trực tiếp; nhận clock dependency.

### 4.3. Validation result

~~~kotlin
sealed interface TitleValidation {
    data object Valid : TitleValidation
    data object Empty : TitleValidation
    data class TooLong(val maxLength: Int) : TitleValidation
}

fun validateTitle(
    value: String,
    maxLength: Int = 80
): TitleValidation {
    val normalized = value.trim()
    return when {
        normalized.isEmpty() -> TitleValidation.Empty
        normalized.length > maxLength ->
            TitleValidation.TooLong(maxLength)
        else -> TitleValidation.Valid
    }
}
~~~

Đây là pure Kotlin rule có thể chạy trong commonTest. Giới hạn 80 ký tự là product rule minh họa; cần quyết định length semantics (UTF-16 code units, Unicode code points hoặc grapheme clusters) nếu text đa ngôn ngữ có yêu cầu chính xác. UI tự map validation result thành localized strings.

### 4.4. Use case tạo task

~~~kotlin
interface Clock {
    fun nowEpochMillis(): Long
}

interface IdGenerator {
    fun newId(): String
}

interface TaskRepository {
    fun observeAll(): Flow<List<Task>>
    suspend fun findById(id: String): Task?
    suspend fun save(task: Task)
    suspend fun delete(id: String)
}

sealed interface CreateTaskResult {
    data class Created(val task: Task) : CreateTaskResult
    data class InvalidTitle(val reason: TitleValidation) : CreateTaskResult
}

class CreateTask(
    private val repository: TaskRepository,
    private val clock: Clock,
    private val idGenerator: IdGenerator
) {
    suspend operator fun invoke(
        title: String,
        description: String
    ): CreateTaskResult {
        val validation = validateTitle(title)
        if (validation != TitleValidation.Valid) {
            return CreateTaskResult.InvalidTitle(validation)
        }

        val now = clock.nowEpochMillis()
        val task = Task(
            id = idGenerator.newId(),
            title = title.trim(),
            description = description.trim(),
            status = TaskStatus.OPEN,
            createdAtEpochMillis = now,
            updatedAtEpochMillis = now
        )
        repository.save(task)
        return CreateTaskResult.Created(task)
    }
}
~~~

Đây là shared use case. Repository, clock và ID generator được inject; use case không biết UI, Android Context hay iOS framework. Production cần định nghĩa error mapping cho storage failure và ID collision; ví dụ chỉ tập trung business contract.

### 4.5. Use case đổi trạng thái

~~~kotlin
class SetTaskStatus(
    private val repository: TaskRepository,
    private val clock: Clock
) {
    suspend operator fun invoke(
        id: String,
        status: TaskStatus
    ): Boolean {
        val current = repository.findById(id) ?: return false
        if (current.status == status) return true

        repository.save(
            current.copy(
                status = status,
                updatedAtEpochMillis = clock.nowEpochMillis()
            )
        )
        return true
    }
}
~~~

Để tránh lost update nếu nhiều writer cùng sửa một record, repository có thể cung cấp atomic updateStatus thay vì read-copy-save. Ví dụ minh họa business rule; storage concurrency strategy thuộc repository contract/implementation.

### 4.6. Derived state cho list

~~~kotlin
enum class TaskFilter {
    ALL,
    OPEN,
    DONE
}

fun List<Task>.filtered(
    query: String,
    filter: TaskFilter
): List<Task> {
    val normalized = query.trim().lowercase()
    return filter { task ->
        val matchesQuery =
            normalized.isEmpty() ||
            task.title.lowercase().contains(normalized) ||
            task.description.lowercase().contains(normalized)
        val matchesStatus = when (filter) {
            TaskFilter.ALL -> true
            TaskFilter.OPEN -> task.status == TaskStatus.OPEN
            TaskFilter.DONE -> task.status == TaskStatus.DONE
        }
        matchesQuery && matchesStatus
    }.sortedByDescending { it.updatedAtEpochMillis }
}
~~~

Code rút gọn dùng lowercase mặc định; nếu search phải nhất quán theo locale, chuẩn hóa bằng rule được thống nhất và test đa ngôn ngữ. Với dataset lớn, repository/DAO thực hiện query hiệu quả thay vì filter toàn bộ trong memory.

### 4.7. Domain errors

Dùng sealed result/error model chung cho lỗi nghiệp vụ có semantics giống nhau: invalid title, task not found, conflict. Lỗi OS/storage cụ thể có thể được map thành repository failure category. Không đưa NSError, SQLiteException hoặc Android SecurityException vào commonMain.

### 4.8. Business rule không chứa UI text

commonMain trả enum/result codes, không trả tiếng Việt/tiếng Anh đã format. Android dùng string resources; iOS dùng Localizable strings. Cách này giữ localization và accessibility presentation ở từng UI native.

### 4.9. Time và timezone

Business logic nhận epoch/Instant abstraction hoặc Clock interface. Không gọi System.currentTimeMillis/NSDate trong use case. Date-only, instant và local time là ba semantics khác nhau; model phải định nghĩa rõ. Platform UI format theo locale/time zone phù hợp.

### 4.10. Pure function và side effects

Validation/filtering/sorting nên là pure functions khi có thể. Repository writes, file access, network, logging và platform APIs là side effects; đặt sau interfaces để tests có thể inject fakes. Pure core dễ kiểm tra và dễ chia sẻ hơn.

## 5. Repository contracts và platform adapters

### 5.1. Interface trong commonMain

TaskRepository mô tả hành vi domain cần, không tiết lộ Room/Core Data/SQLDelight implementation. Android và iOS có thể chọn storage khác nhau nếu semantics nhất quán. Nếu cả hai dùng SQLDelight/shared SQL, query/repository implementation có thể nằm commonMain còn driver ở platform source sets.

### 5.2. Adapter trên Android

~~~kotlin
class AndroidClock : Clock {
    override fun nowEpochMillis(): Long =
        System.currentTimeMillis()
}

class AndroidIdGenerator : IdGenerator {
    override fun newId(): String =
        java.util.UUID.randomUUID().toString()
}
~~~

Đặt trong androidMain. Android app composition root tạo repository (ví dụ Room-backed) và inject Clock/ID generator. Không import java.util.UUID hoặc System API vào commonMain.

### 5.3. Adapter trên iOS

~~~kotlin
import platform.Foundation.NSDate
import platform.Foundation.NSUUID

class IosClock : Clock {
    override fun nowEpochMillis(): Long =
        (NSDate().timeIntervalSince1970 * 1000.0).toLong()
}

class IosIdGenerator : IdGenerator {
    override fun newId(): String =
        NSUUID().UUIDString
}
~~~

Đặt trong iosMain. Cú pháp Foundation interop có thể khác theo Kotlin/Native compiler/API version; kiểm compile trên iOS target. Shared use case chỉ thấy Clock/IdGenerator interfaces.

### 5.4. Storage strategy

Có ba lựa chọn phổ biến:

1. **Native stores:** Android dùng Room, iOS dùng Core Data/SwiftData hoặc SQLite wrapper; mỗi platform có repository adapter riêng.
2. **Shared multiplatform database:** dùng SQLDelight/SQLite-compatible layer trong commonMain; Android/iOS cung cấp driver tương ứng ở source set platform.
3. **Remote repository:** shared client logic dùng Ktor/common networking; platform cung cấp engine, credentials và secure storage.

Chọn theo offline requirements, schema migration, query complexity, native ecosystem và team skill. Không trộn nhiều persistence technologies nếu không có lý do.

### 5.5. Composition root Android

~~~kotlin
class AndroidDependencies(
    context: Context
) {
    private val database = FieldTasksDatabase.build(context)
    private val repository: TaskRepository =
        RoomTaskRepository(database.taskDao())
    private val clock: Clock = AndroidClock()
    private val ids: IdGenerator = AndroidIdGenerator()

    val createTask = CreateTask(repository, clock, ids)
    val setTaskStatus = SetTaskStatus(repository, clock)
}
~~~

Đây là pseudocode: FieldTasksDatabase/DAO/RoomTaskRepository là các adapter Android cần triển khai. Context phải là application context; DI container thực tế có thể dùng Hilt/Koin/manual DI. Không tạo database mỗi lần Activity recreate.

### 5.6. Composition root iOS

~~~kotlin
class IosDependencies {
    private val repository: TaskRepository =
        IosTaskRepository.create()
    private val clock: Clock = IosClock()
    private val ids: IdGenerator = IosIdGenerator()

    val createTask = CreateTask(repository, clock, ids)
    val setTaskStatus = SetTaskStatus(repository, clock)
}
~~~

Ví dụ iOS-side container viết bằng Kotlin trong iosMain để expose factory cho Swift. IosTaskRepository cần implementation thật và storage lifecycle phù hợp. Nếu iOS app muốn tự cung cấp repository từ Swift, định nghĩa bridge API ổn định và test interop; đừng để SwiftUI view trực tiếp thao tác database của shared module.

### 5.7. expect/actual khi cần

~~~kotlin
// commonMain
expect fun currentPlatformName(): String

// androidMain
actual fun currentPlatformName(): String = "Android"

// iosMain
actual fun currentPlatformName(): String = "iOS"
~~~

expect/actual hữu ích cho primitive thật sự khác theo target. Không dùng nó để đưa toàn bộ business logic vào từng platform source set. Với nhiều dependency hoặc service, interface + dependency injection thường dễ mock/test và mở rộng hơn.

### 5.8. Không lạm dụng expect/actual

Nếu mỗi function trong commonMain đều cần actual, phần chia sẻ có thể quá mỏng. Ưu tiên API common có sẵn; sau đó interface injection; chỉ dùng expect/actual cho platform primitive nhỏ hoặc API cần compile-time binding. Tránh expect class khổng lồ gom database, permissions, clock và navigation.

### 5.9. Adapter errors

Android Room/SQLite exceptions và iOS NSError được map sang repository error model chung ở adapter boundary. Giữ technical cause cho diagnostics an toàn, nhưng không rò platform exception vào UI/shared domain. CancellationException/coroutine cancellation phải được truyền tiếp, không đổi thành generic error.

### 5.10. Transaction và consistency

Repository contract phải nói rõ save/delete là atomic, duplicate ID xử lý thế nào, Flow phát dữ liệu khi nào và lỗi được biểu diễn ra sao. Nếu Android Room và iOS Core Data có semantics khác, adapter phải chuẩn hóa contract hoặc domain phải chấp nhận khác biệt có chủ ý.

### 5.11. Threading

Suspend functions/Flow không tự đảm bảo implementation chạy trên background dispatcher. Adapter chịu trách nhiệm không block UI thread; common use case không gọi blocking I/O. Cancellation phải hủy công việc an toàn và không commit state nửa chừng.

### 5.12. Offline-first

Nếu app cần offline, local repository là source of truth cho UI và sync state được mô hình hóa riêng. Không giả network success khi offline. Shared domain có thể chia sẻ conflict policy/merge rules; background scheduling vẫn do WorkManager/BGTaskScheduler native adapters điều khiển.

## 6. Giao diện native tiêu thụ shared logic

### 6.1. Android Compose

Android ViewModel gọi shared use case trong viewModelScope, chuyển result thành Android UI state và render bằng Compose. Navigation, snackbar, keyboard, permission prompt và theme thuộc Android app. Không để commonMain import androidx.compose.runtime hoặc NavController.

### 6.2. Android ViewModel wrapper

~~~kotlin
data class TaskEditorUiState(
    val title: String = "",
    val error: String? = null,
    val isSaving: Boolean = false
)

class TaskEditorViewModel(
    private val createTask: CreateTask
) : ViewModel() {
    private val _state = MutableStateFlow(TaskEditorUiState())
    val state: StateFlow<TaskEditorUiState> = _state.asStateFlow()

    fun save(title: String, description: String) {
        viewModelScope.launch {
            _state.update { it.copy(isSaving = true, error = null) }
            when (val result = createTask(title, description)) {
                is CreateTaskResult.Created ->
                    _state.update { it.copy(isSaving = false) }
                is CreateTaskResult.InvalidTitle ->
                    _state.update {
                        it.copy(
                            isSaving = false,
                            error = result.reason.toUiError()
                        )
                    }
            }
        }
    }
}
~~~

Đây là Android-side wrapper. toUiError() ánh xạ common result sang Android string resource; trong code thực tế nên expose resource key/enum thay vì hardcode text. Constructor được DI cung cấp, không tự new repository trong ViewModel.

### 6.3. Compose screen

~~~kotlin
@Composable
fun TaskEditorScreen(
    state: TaskEditorUiState,
    onSave: (String, String) -> Unit
) {
    var title by rememberSaveable { mutableStateOf("") }
    var description by rememberSaveable { mutableStateOf("") }

    Column {
        OutlinedTextField(
            value = title,
            onValueChange = { title = it },
            label = { Text("Tiêu đề") }
        )
        OutlinedTextField(
            value = description,
            onValueChange = { description = it },
            label = { Text("Mô tả") }
        )
        state.error?.let { Text(it) }
        Button(
            enabled = !state.isSaving,
            onClick = { onSave(title, description) }
        ) {
            Text("Lưu")
        }
    }
}
~~~

UI state/draft trong ví dụ chỉ minh họa. App thực tế cần nối field values với ViewModel state, validate accessibility/focus, clear draft sau success và xử lý duplicate submit. Compose code nằm trong Android app, không trong commonMain.

### 6.4. iOS SwiftUI

iOS app có thể tạo observable state wrapper bằng Swift, gọi shared use case qua Kotlin framework bridge và render bằng SwiftUI. SwiftUI quản lý NavigationStack, sheet, focus, localization và accessibility; shared module trả domain result, không trả SwiftUI View.

### 6.5. Swift wrapper concept

~~~swift
@MainActor
final class TaskEditorModel: ObservableObject {
    @Published var title = ""
    @Published var description = ""
    @Published var errorMessage: String?
    @Published var isSaving = false

    private let service: SharedTaskService

    init(service: SharedTaskService) {
        self.service = service
    }

    func save() {
        isSaving = true
        // Call the exported Kotlin suspend API through the
        // interop shape generated by the project's KMP version.
        // Map the shared result into localized SwiftUI state.
    }
}
~~~

Swift snippet là concept, không phải API call hoàn chỉnh. Kotlin suspend/Flow interop thay đổi theo compiler/tooling và có thể dùng completion handlers, async bridge hoặc thư viện hỗ trợ. Chốt một façade Swift-friendly, giữ cancellation/lifecycle semantics và test trên Xcode version thật.

### 6.6. SwiftUI screen

~~~swift
struct TaskEditorView: View {
    @StateObject var model: TaskEditorModel

    var body: some View {
        Form {
            TextField("Tiêu đề", text: $model.title)
            TextField("Mô tả", text: $model.description)
            if let error = model.errorMessage {
                Text(error)
            }
            Button("Lưu") {
                model.save()
            }
            .disabled(model.isSaving)
        }
    }
}
~~~

SwiftUI UI độc lập với Compose. Shared module không điều khiển sheet, navigation destination, focus hoặc accessibility labels. iOS app map business result thành localized UI state.

### 6.7. Swift/Kotlin interop boundary

Chỉ expose public API cần cho iOS. Tránh public API có quá nhiều generic/nested sealed classes/inline value wrappers nếu interop khó. Tạo façade với method names rõ, DTO ổn định và error/result representation Swift-friendly. Không export internal implementation/DAO types.

### 6.8. Flow và StateFlow sang Swift

Kotlin Flow không tự trở thành native Swift AsyncSequence trong mọi cấu hình. Chọn bridge/library phù hợp hoặc cung cấp callback/async façade. Định nghĩa subscription lifecycle, cancellation, thread dispatch và memory ownership; test không leak collector sau khi SwiftUI view biến mất.

### 6.9. Suspend functions

Suspend API có thể được export thành completion-handler form tùy Kotlin/Native interop version; các tool mới có thể cung cấp async/await integration. Đừng viết Swift code dựa vào một signature đoán. Inspect generated framework headers/API và đóng gói bridge trong một wrapper được test.

### 6.10. Error mapping

Common domain result như InvalidTitle/NotFound được map sang Android string resources hoặc iOS Localizable strings. Storage/network failures được map sang retry/offline messages. Không hiển thị exception class/message nội bộ cho người dùng.

### 6.11. Navigation remains native

Android Navigation Compose và iOS NavigationStack có back behavior/lifecycle khác nhau. Shared use case không phát lệnh navigate. UI nhận result và quyết định pop/push theo platform design. Điều này tránh commonMain phụ thuộc navigation framework cụ thể.

### 6.12. Permission remains native

Camera/location/notification/Health permissions được request bằng platform API tại đúng điểm trong UI flow. Shared business layer nhận kết quả capability qua interface/value state nếu nghiệp vụ cần, nhưng không tự mở system prompt. Permission denial được map thành feature unavailable/fallback.

### 6.13. Accessibility và localization

Shared validation không trả UI text. Compose semantics/TalkBack và SwiftUI accessibility labels/VoiceOver được thiết kế ở từng app. Date/number formatting theo locale và platform convention; common domain giữ giá trị có semantics rõ.

### 6.14. Native performance

Không đưa toàn bộ list qua bridge nhiều lần mỗi frame. Chỉ chuyển DTO cần thiết; paging/filter có thể ở shared repository hoặc native data layer theo architecture. Tránh serialization/copy lớn giữa Kotlin/Native và Swift khi scroll.

## 7. expect/actual, interfaces và dependency injection

### 7.1. Ba cách kết nối platform code

| Cách | Khi phù hợp | Trade-off |
| --- | --- | --- |
| Interface + DI | Service có nhiều method, cần fake/test, lifecycle rõ | Cần composition root inject implementation |
| expect/actual | Primitive nhỏ cần implementation theo target | Compile-time coupling và cần actual cho từng target |
| Platform factory | Tạo object phức tạp ở app/platform boundary | Factory ownership/lifecycle phải rõ |

Không có một cách duy nhất cho mọi service. Chọn cách làm rõ ai tạo object, ai sở hữu vòng đời và ai test behavior.

### 7.2. Interface cho clock và ID

Clock/IdGenerator là ví dụ phù hợp interface injection: business logic chỉ cần “thời điểm hiện tại” và “ID mới”. Android/iOS cung cấp implementation native; commonTest dùng fake clock và deterministic ID. Test không phụ thuộc đồng hồ thật hoặc random UUID.

### 7.3. expect/actual cho platform primitive

~~~kotlin
// commonMain
expect val platformInfo: PlatformInfo

data class PlatformInfo(
    val name: String,
    val isDebug: Boolean
)

// androidMain
actual val platformInfo: PlatformInfo =
    PlatformInfo(name = "Android", isDebug = BuildConfig.DEBUG)

// iosMain
actual val platformInfo: PlatformInfo =
    PlatformInfo(name = "iOS", isDebug = false)
~~~

Đây là ví dụ minh họa; BuildConfig generation và debug flag cần cấu hình theo project, còn iOS debug/release có thể được cung cấp từ build configuration. Không để commonMain đọc BuildConfig trực tiếp.

### 7.4. Khi nào không nên dùng expect/actual

Không tạo expect/actual cho business rules, UI state hoặc use case chỉ vì Android/iOS đang có hai bản copy. Nếu rule giống nhau, chuyển về commonMain. Không dùng expect/actual để che một abstraction quá lớn như “PlatformManager” có hàng chục method không liên quan.

### 7.5. Dependency injection

DI có thể là Hilt/Koin ở Android app, manual container ở iOS app hoặc multiplatform DI nếu team chọn. Shared module không cần biết DI framework của UI app. Composition root tạo adapters và inject vào use cases; tránh global service locator mutable trong commonMain.

### 7.6. Lifecycle và object scope

Repository/database thường sống application scope; screen state sống theo ViewModel/navigation entry; SwiftUI observable model sống theo view/navigation ownership. Không giữ Activity/UIViewController trong shared singleton. Nếu shared service có Flow subscription, expose start/stop/cancel rõ và gắn với native lifecycle.

### 7.7. Cancellation

Coroutine cancellation là control flow. Khi Swift screen biến mất hoặc Android ViewModel bị clear, cancel job/subscription tương ứng. Không catch Throwable rồi biến CancellationException thành lỗi nghiệp vụ. Platform adapters phải đóng resource và không commit partial data sau cancellation.

### 7.8. Threading contract

commonMain định nghĩa suspend/Flow API nhưng adapter chịu trách nhiệm không block main thread. Không gọi blocking JDBC/SQLite/network trong common function trên UI dispatcher. Chọn dispatcher strategy phù hợp với thư viện multiplatform và kiểm trên Kotlin/Native.

### 7.9. StateFlow semantics

StateFlow là state holder có giá trị hiện tại và conflation; không phải event log. Dùng cho screen/domain state có snapshot. Event one-shot như navigation/snackbar cần API/consumption semantics riêng. Khi bridge sang Swift, kiểm collector cancellation và duplicate subscription.

### 7.10. Error boundary

Common domain errors biểu diễn tình huống có nghĩa nghiệp vụ; platform exceptions được map ở adapter. Không để NSError/Throwable platform cụ thể trở thành contract công khai nếu iOS UI không cần biết implementation. Giữ cause cho diagnostics đã redacted.

### 7.11. Logging

Inject logger interface nếu shared logic cần diagnostics. Android có Logcat/Crashlytics; iOS có OSLog/crash reporter. Common module không cần import cả hai. Redact user text, tokens, precise location và sensitive health data; logging level có thể khác debug/release.

### 7.12. Feature flags và configuration

Shared use case nhận configuration/value object qua constructor hoặc method. Android/iOS app lấy config từ nguồn tương ứng rồi inject. Không đọc BuildConfig, Info.plist hoặc remote config SDK trực tiếp từ domain. Config cần schema/version/default rõ để hai platform dùng cùng semantics.

### 7.13. Platform-specific persistence adapters

Nếu Android dùng Room và iOS dùng Core Data/SwiftData, cả hai implement TaskRepository contract. Định nghĩa ordering, null handling, transaction, date/time và conflict semantics chung. Nếu semantics storage khác, chuẩn hóa trong adapter hoặc document rõ difference.

### 7.14. Shared database alternative

SQLDelight hoặc multiplatform database có thể đặt query/repository implementation trong commonMain và cung cấp driver ở androidMain/iosMain. Lợi ích là query/schema dùng chung; chi phí là học migration/driver/tooling và có thể ít native integration hơn. Test migration trên mọi platform.

### 7.15. Không leak platform type qua public API

Tránh public API nhận Context, Activity, UIViewController, NSURLSession hoặc NSManagedObject trong commonMain. Nếu một use case cần file, location hay permission, định nghĩa domain-friendly interface/data type hoặc giữ operation ở app layer.

## 8. Lưu trữ, network và background work trong KMP

### 8.1. Chia sẻ contract, không nhất thiết chia sẻ driver

TaskRepository contract có thể dùng chung dù Android/iOS chọn database khác nhau. Nếu dùng shared SQLDelight, SQL queries và mapping có thể dùng chung; driver tạo connection vẫn thuộc platform source set. Lựa chọn dựa offline-first, migration và query requirements.

### 8.2. Database schema

Schema là contract dữ liệu dài hạn. Version, migration, nullable/default semantics và transaction phải được kiểm trên Android và iOS. Nếu shared DB, một migration script dùng chung vẫn cần chạy trên mọi driver. Nếu native DB riêng, hai migration path cần tests đảm bảo cùng domain semantics.

### 8.3. Date/time storage

Common domain nên dùng instant/epoch hoặc date-only representation có semantics rõ. Android Room type converters và iOS persistence adapters map về cùng domain type. Không lưu local time không timezone rồi diễn giải khác nhau ở hai platform.

### 8.4. Network client

Ktor là một lựa chọn HTTP client multiplatform; engine được chọn theo target. CommonMain có thể chứa API client, serialization và repository orchestration. Auth token storage, certificate pinning, proxy, connectivity monitoring và OS network policy cần platform review.

### 8.5. Offline queue

Nếu app cần offline writes, model outbox/operation ID và retry state trong repository/domain. Không giữ pending operation chỉ trong ViewModel. Background sync execution là platform concern; business merge/conflict rules có thể shared.

### 8.6. Background scheduling

Android có WorkManager/foreground service/AlarmManager tùy semantics; iOS có BGTaskScheduler/background modes theo giới hạn OS. commonMain có thể mô tả SyncUseCase và retry policy, nhưng không quyết định lịch chạy hoặc hứa thời gian thực thi. Platform adapter lập lịch và gọi shared use case.

### 8.7. Permissions

Permission prompt là native UI/API. Shared business logic nhận capability result như Granted/Denied/Restricted nếu cần điều kiện nghiệp vụ. Không đặt Android permission constants hoặc iOS authorization status enums vào commonMain.

### 8.8. Secure storage

Android Keystore/Encrypted storage và iOS Keychain có semantics/backup/accessibility khác nhau. Đặt interface cho token/secret storage nếu shared network client cần; implementation platform-specific. Không lưu credential vào plain preferences hoặc common database chỉ vì dễ truy cập.

### 8.9. File system

URI, URL, content resolver, security-scoped bookmarks và sandbox paths khác nhau. Common API có thể nhận opaque document reference hoặc byte stream abstraction; platform adapter xử lý file picker, persist permission và file lifecycle. Không hardcode absolute path trong commonMain.

### 8.10. Connectivity

Android connectivity callbacks và iOS path monitoring khác nhau. Nếu business logic cần trạng thái network, inject connectivity interface hoặc để repository xử lý retry; không coi một boolean online là bảo đảm request thành công. Network may fail giữa check và request.

### 8.11. Serialization

Shared DTO/serialization có thể dùng kotlinx.serialization nếu dependency hỗ trợ targets. Version schema và unknown fields phải có policy. Không serialize platform objects hoặc UI state vào API payload. Backend contract nên độc lập với screen model.

### 8.12. Error mapping và retry

Map HTTP/storage errors sang shared categories khi meaning giống nhau; giữ platform-specific diagnostic code riêng. Retry policy dùng exponential backoff/jitter và idempotency keys khi phù hợp. Không retry validation/permission denied như lỗi transient.

### 8.13. Transaction và sync conflicts

Nếu hai thiết bị sửa cùng Task, domain cần conflict policy: last-write-wins, version check, merge fields hoặc user resolution. Timestamp từ device có thể sai; backend revision/server ordering đáng tin hơn nếu có sync. Shared code có thể triển khai merge rules, platform storage lưu conflict metadata.

### 8.14. Resource cleanup

Close database cursor, HTTP response, file handle và platform observer đúng lifecycle. Flow collection cancellation cần giải phóng resources. KMP không xóa khác biệt lifecycle; từng adapter phải có ownership rõ.

### 8.15. Battery và data usage

Không chạy polling liên tục để “giữ sync giống nhau” trên hai platform. Android/iOS có background quotas/policies khác nhau. Share sync algorithm, nhưng scheduling/batching/network constraints phải native và được đo.

## 9. Kiểm thử shared code và platform integration

### 9.1. Test pyramid cho KMP

~~~mermaid
flowchart TD
    A["End-to-end Android / iOS"] --> B["Native UI and lifecycle integration"]
    B --> C["Platform adapter tests"]
    C --> D["commonTest: domain and use cases"]
    D --> E["Static checks and compile targets"]
~~~

commonTest chứng minh business rules dùng chung; nó không chứng minh Android permission flow, iOS Swift interop hoặc native lifecycle. Cần test từng boundary ở nơi nó được triển khai.

### 9.2. commonTest

Đặt validation, state transition, filter/sort, use case và repository contract tests ở commonTest. Dùng fake repository, fixed clock và deterministic ID generator. Test không cần Android Context, XCTest UI hoặc simulator.

### 9.3. Fake repository

~~~kotlin
class FakeTaskRepository : TaskRepository {
    private val items = MutableStateFlow<List<Task>>(emptyList())

    override fun observeAll(): Flow<List<Task>> = items

    override suspend fun findById(id: String): Task? =
        items.value.firstOrNull { it.id == id }

    override suspend fun save(task: Task) {
        items.update { current ->
            current.filterNot { it.id == task.id } + task
        }
    }

    override suspend fun delete(id: String) {
        items.update { current -> current.filterNot { it.id == id } }
    }
}
~~~

Fake minh họa cho tests, không thay production repository. Nếu production contract cần ordering, transaction hoặc duplicate handling, fake cũng phải thể hiện semantics đủ để test đúng behavior.

### 9.4. Test validation

~~~kotlin
class TitleValidationTest {
    @Test
    fun blankTitleIsRejected() {
        assertEquals(
            TitleValidation.Empty,
            validateTitle("   ")
        )
    }

    @Test
    fun validTitleIsAccepted() {
        assertEquals(
            TitleValidation.Valid,
            validateTitle("Plan release")
        )
    }
}
~~~

Test minh họa dùng Kotlin test. Cần bổ sung boundary length, Unicode, trim behavior và rule changes. Test phải chạy trên common target được cấu hình.

### 9.5. Test use case

Fake clock trả cùng timestamp; fake ID generator trả ID cố định. Gọi CreateTask với title hợp lệ, kiểm repository nhận Task đúng fields/status/timestamps. Gọi title rỗng, kiểm không gọi save. Điều này xác minh business logic không phụ thuộc thời gian/random thật.

### 9.6. Repository contract tests

Viết contract suite dùng lại cho Android Room repository và iOS repository: save → find, observe emits update, delete → find null, duplicate save behavior, transaction consistency, ordering và error mapping. Có thể đặt contract assertions ở commonTest với repository instance do platform test setup cung cấp.

### 9.7. Android adapter tests

Test Room schema/migration, DAO Flow, dispatcher/threading, Android clock/ID adapter và DI graph. Instrumentation tests cần device/emulator; host unit tests chỉ phù hợp phần không cần Android runtime. Kiểm Room in-memory database và migration fixtures.

### 9.8. iOS adapter tests

Test native database driver, Foundation date/UUID adapter, Swift façade mapping, cancellation và Flow subscription lifecycle. Dùng XCTest/iOS test target hoặc KMP iOS tests theo project configuration. Kiểm cả device/simulator target khi binary/tooling khác nhau.

### 9.9. UI tests tách biệt

Android Compose UI tests kiểm semantics/navigation/permission prompt integration. iOS XCTest/SwiftUI tests kiểm VoiceOver labels/navigation/state presentation. Không đưa UI assertions vào commonTest vì UI không nằm trong commonMain.

### 9.10. Cross-platform parity tests

Chạy cùng input/output fixtures cho business rules trên Android và iOS. Ví dụ validation title, status transitions, filter/sort và conflict resolution. So kết quả serialized/domain values; không so screenshot UI vì presentation có thể khác có chủ đích.

### 9.11. Compile matrix

Build shared module cho Android target, iOS device target và iOS simulator target. Build iOS framework từ macOS runner có Xcode. Một commonMain file có thể compile trên Android nhưng fail Kotlin/Native do API/platform dependency; compile all targets là release gate.

### 9.12. Dependency compatibility

Mỗi dependency commonMain phải hỗ trợ tất cả targets. Nếu dependency chỉ hỗ trợ Android/JVM, đặt trong androidMain. Kiểm release notes, native memory/threading support và transitive dependencies; tránh JVM-only class lẻn vào commonMain qua import.

### 9.13. Deterministic tests

Không dùng System clock, random UUID, network thật hoặc sleep cố định trong common tests. Inject clock/ID/repository/network fake; dùng coroutine test scheduler. Tests chạy độc lập và không chia sẻ mutable global state giữa targets.

### 9.14. Kotlin/Native debugging

Khi lỗi chỉ xuất hiện iOS, lấy Kotlin/Native stack, Xcode crash report, exact framework build, architecture và Swift call site. Kiểm memory ownership, cancellation, thread dispatch, Objective-C interop và generated headers. Không suy lỗi là “Swift bug” chỉ vì stack hiển thị ở boundary.

### 9.15. API compatibility tests

Public API shared framework được Swift consume là một contract. Khi đổi package/class/method/type visibility, inspect generated framework headers và compile iOS app. Không chỉ chạy Kotlin tests; thay đổi export có thể phá Swift call sites.

### 9.16. Test cancellation

Start shared suspend/Flow operation, rời screen hoặc cancel Task, kiểm coroutine dừng và adapter giải phóng resource. Không để collector giữ Swift/UIView/Activity references. Test cả cancel trước và sau khi repository commit.

### 9.17. Performance tests

Đo serialization/copy qua interop, list mapping, query latency, memory và startup. Tránh bridge từng row mỗi frame; batch/paging hoặc expose query-specific operations. So Android/iOS bằng workload tương đương, không so device khác phân khúc rồi kết luận KMP chậm.

### 9.18. Test evidence

Mỗi test record ghi source commit, KGP/AGP/Xcode versions, target architecture, device/OS, test suite, result và report path. Common tests PASS không thay iOS simulator build hoặc Android instrumentation evidence.

## 10. Lỗi kiến trúc thường gặp và cách phòng tránh

### 10.1. commonMain import platform API

**Triệu chứng:** Android build pass nhưng iOS target không compile.  
**Nguyên nhân:** Import Context, java.io, AndroidX hoặc framework chỉ có trên một target.  
**Cách xử lý:** Chuyển code sang platform source set, tạo interface/adapter hoặc dùng common API thay thế.

### 10.2. Shared module biết UI framework

**Triệu chứng:** Domain tests phải khởi tạo Compose/SwiftUI dependencies hoặc iOS UI khó gọi shared code.  
**Nguyên nhân:** Business layer trả Compose State/Android ViewModel/SwiftUI type.  
**Cách xử lý:** Trả domain models, Flow/suspend API hoặc façade trung lập; UI mapping ở app layer.

### 10.3. expect/actual quá rộng

**Triệu chứng:** Hầu hết logic bị lặp trong actual files.  
**Nguyên nhân:** Dùng expect/actual thay interface injection cho mọi service.  
**Cách xử lý:** Chuyển rules/use cases vào commonMain; dùng interfaces/DI cho service; giữ expect/actual nhỏ.

### 10.4. Copy business rules giữa Android/iOS

**Triệu chứng:** Android chấp nhận title 80 ký tự, iOS chấp nhận 100; filter/sort khác.  
**Nguyên nhân:** Rules nằm trong hai ViewModels/native controllers.  
**Cách xử lý:** Đưa invariant/use case vào commonMain và test cùng fixture trên cả targets.

### 10.5. Platform adapter lộ vào domain

**Triệu chứng:** Task model chứa Android Uri hoặc NSDate.  
**Nguyên nhân:** Dùng native type làm domain contract.  
**Cách xử lý:** Dùng primitive/value object trung lập hoặc opaque reference; map native type ở boundary.

### 10.6. Swift interop API quá phức tạp

**Triệu chứng:** Swift phải xử lý generic nested types, sealed hierarchy hoặc Flow bridging lặp lại ở mọi View.  
**Nguyên nhân:** Export toàn bộ internal Kotlin API.  
**Cách xử lý:** Tạo façade Swift-friendly, DTO/result đơn giản, một bridge layer và tests compile Swift.

### 10.7. Flow subscription leak

**Triệu chứng:** Mở/đóng screen nhiều lần làm duplicate event hoặc memory tăng.  
**Nguyên nhân:** Không cancel collector/bridge khi SwiftUI view hoặc Android owner kết thúc.  
**Cách xử lý:** Gắn subscription vào lifecycle owner, expose cancel handle rõ, test repeated navigation.

### 10.8. Main-thread blocking

**Triệu chứng:** iOS UI freeze hoặc Android jank dù use case là suspend.  
**Nguyên nhân:** Adapter thực hiện blocking I/O trên main dispatcher.  
**Cách xử lý:** Dùng API async/dispatcher phù hợp và profile cả Kotlin/Native lẫn Android runtime.

### 10.9. Native lifecycle bị bỏ qua

**Triệu chứng:** Background sync chạy không ổn định hoặc task tiếp tục sau khi screen đóng.  
**Nguyên nhân:** Shared coroutine được coi là background scheduler cross-platform.  
**Cách xử lý:** Chia sẻ sync policy, nhưng dùng WorkManager/BGTaskScheduler/native lifecycle để lập lịch.

### 10.10. Dependency chỉ hỗ trợ JVM

**Triệu chứng:** commonMain compile trên Android nhưng iOS target lỗi unresolved reference/linker.  
**Nguyên nhân:** Thêm dependency JVM-only vào commonMain.  
**Cách xử lý:** Chọn multiplatform artifact hoặc chuyển dependency vào androidMain.

### 10.11. iOS framework architecture sai

**Triệu chứng:** Xcode không link được simulator/device framework.  
**Nguyên nhân:** Framework build cho architecture khác hoặc task integration sai.  
**Cách xử lý:** Build đúng target/architecture và cấu hình Xcode Gradle phase cho simulator/device.

### 10.12. Native DB semantics không đồng nhất

**Triệu chứng:** Android query sort null date khác iOS; transaction/error behavior lệch.  
**Nguyên nhân:** Adapter không implement cùng repository contract.  
**Cách xử lý:** Contract tests chung, normalize null/order/date semantics và test migration.

### 10.13. Shared code nhưng duplicated UI state

**Triệu chứng:** Domain state và UI state cùng lưu dữ liệu task rồi bị lệch.  
**Nguyên nhân:** Shared module trở thành second source of truth.  
**Cách xử lý:** UI state là projection; repository/domain là source of truth; mutation đi qua use case.

### 10.14. Chia sẻ vì KPI

**Triệu chứng:** Native UX bị giới hạn để dùng cùng một component model.  
**Nguyên nhân:** Đo thành công bằng phần trăm code share.  
**Cách xử lý:** Đo business rule consistency, defect rate, delivery speed, maintenance cost và user experience; giữ UI native khi có lợi.

### 10.15. Build/test chỉ trên một target

**Triệu chứng:** Release gần ngày mới phát hiện iOS compile/interoperability failure.  
**Nguyên nhân:** CI chỉ build Android.  
**Cách xử lý:** CI matrix có Android và iOS simulator/device compile; chạy tests common và platform integration phù hợp.

## 11. Quyết định phần nào chia sẻ và phần nào giữ native

### 11.1. Decision matrix

| Tiêu chí | Nên chia sẻ commonMain | Nên giữ platform-specific |
| --- | --- | --- |
| Business rule | Cùng semantics trên hai app | Khác biệt theo platform/product |
| Validation | Cùng invariant | UI copy/error presentation |
| Persistence | Query/schema có thể dùng chung | Native store/API có lợi thế rõ |
| UI | Chỉ khi sản phẩm muốn shared UI và trade-off chấp nhận được | Cần native look/feel, accessibility/lifecycle riêng |
| Permissions | Domain contract/result abstraction | Prompt, API request và OS settings |
| Background work | Sync algorithm/retry/conflict rules | Scheduler/service/OS constraints |
| Networking | API contract/serialization/business orchestration | Engine, trust, secure credential storage |
| Hardware | Business interpretation/result model | Camera, Bluetooth, Health, location API |

### 11.2. Khi KMP có lợi

- Team có năng lực Kotlin và muốn giữ UI native.
- Business rules phức tạp, cần nhất quán Android/iOS.
- Muốn chia sẻ domain/data code nhưng không buộc cùng UI framework.
- Có thể đầu tư CI build/test cho Kotlin/Native và Swift interop.
- App cần offline/data rules giống nhau trên nhiều nền tảng.

### 11.3. Khi không cần KMP

Nếu hai app có business logic rất ít, chia sẻ qua API/backend đã đủ hoặc chi phí Kotlin/Native/Xcode integration vượt lợi ích, native riêng có thể đơn giản hơn. Nếu team muốn một UI codebase và chấp nhận framework UI đa nền tảng, Flutter/Compose Multiplatform/React Native có thể được đánh giá riêng. KMP không tự động là lựa chọn tốt nhất.

### 11.4. KMP không đồng nghĩa shared UI

KMP là cách chia sẻ Kotlin code giữa targets. Compose Multiplatform có thể chia sẻ UI ở các targets được hỗ trợ, nhưng đó là quyết định kiến trúc khác. Bài này giữ Android Compose và iOS SwiftUI để domain/common code không phụ thuộc UI.

### 11.5. Share logic, not platform assumptions

Không chia sẻ giả định Android back stack với iOS NavigationStack; không chia sẻ giả định WorkManager schedule với BGTaskScheduler; không chia sẻ một permission enum nếu OS semantics khác. Chia sẻ intent/business meaning và để adapter map platform semantics.

### 11.6. Module boundary

Một module shared có thể bắt đầu với domain/use cases. Khi lớn hơn, tách domain, data, networking hoặc database modules nếu build graph, ownership và dependency boundaries có lợi. Không tách module chỉ để tạo cấu trúc giống enterprise template.

### 11.7. Public API stability

Swift app consume framework như một public library. Giữ API nhỏ, versioned, dễ hiểu. Refactor internal packages không nên làm thay đổi exported framework API ngoài ý muốn. Kiểm generated headers/Swift compile trong CI khi thay public types.

### 11.8. Code sharing metrics

Đừng chỉ đo % LOC shared. Theo dõi duplicated business rule count, cross-platform defect rate, build/test time, API bridge complexity, dependency maintenance, release cadence và UX quality. Một ít shared code nhưng đúng boundary có thể có giá trị hơn 90% code share khó bảo trì.

### 11.9. Ownership

Định nghĩa owner cho common domain contracts, Android adapters, iOS adapters và Swift façade. Khi thay contract, cả Android/iOS owners review; khi thay native permission/storage, platform owner review. CODEOWNERS/review rules có thể phản ánh boundary này.

### 11.10. Architecture decision record

Ghi lý do chọn KMP, phần code share, phần native, database strategy, Swift interop strategy, target matrix, dependency constraints, known risks và criteria đánh giá lại. ADR giúp người mới hiểu vì sao một API ở iosMain hoặc vì sao UI không được chia sẻ.

## 12. Quy trình triển khai và CI cho shared module

### 12.1. Bắt đầu từ domain

Trước khi tạo Gradle target, viết model/rules/use cases và tests trong commonMain/commonTest. Chọn một feature nhỏ đủ đại diện. Khi business contract ổn, thêm platform adapters và UI integration.

### 12.2. Thứ tự triển khai

1. Chốt use case và invariants cần giống nhau.
2. Tạo KMP shared module và Android/iOS targets.
3. Đưa model/validation/repository contracts vào commonMain.
4. Viết commonTest cho rules và use cases.
5. Tạo Android adapters và inject vào Android app.
6. Tạo iOS adapters/Swift façade và inject vào iOS app.
7. Tích hợp Compose và SwiftUI native screens.
8. Thêm persistence/network/background adapter nếu feature cần.
9. Thiết lập CI matrix, target compile và platform tests.
10. Profile interop/performance và ghi architecture decision.

### 12.3. CI job matrix

~~~text
shared-common-tests:
  - run commonTest on supported host

android:
  - compile shared Android target
  - assemble Android app
  - run Android unit / instrumentation tests

ios:
  - compile iosArm64 framework
  - compile iosSimulatorArm64 framework
  - build Xcode app for simulator
  - run iOS unit / UI tests as configured

api-compatibility:
  - inspect exported framework API
  - compile Swift consumer

release:
  - build signed Android and iOS artifacts
  - run permission / capability / distribution gates
~~~

Đây là matrix khái niệm. Runner macOS cần thiết cho Xcode/iOS build; Android jobs có thể chạy trên Linux/Windows theo toolchain. Chọn targets đúng support matrix và tránh coi compile-only là runtime validation.

### 12.4. Common test trước platform tests

Chạy commonTest sớm để phát hiện business regression nhanh. Sau đó chạy adapter contract tests và UI/integration tests. Nếu common tests fail, dừng pipeline; nếu iOS target compile fail, không phát hành dù Android pass.

### 12.5. Xcode integration

Xcode build phase cần gọi Gradle task phù hợp configuration/architecture, xử lý output framework và dependency ordering. Kiểm clean build trên CI, không chỉ máy developer có cache. Xcode DerivedData/Gradle cache phải được invalidation khi toolchain/target thay đổi.

### 12.6. Build reproducibility

Ghi KGP, AGP, Gradle, Kotlin, Xcode, SDKs, target architectures và dependency versions. Pin version catalog/lockfiles; tránh dynamic versions. Một lỗi Kotlin/Native linker có thể chỉ xảy ra với toolchain cụ thể.

### 12.7. Release artifacts

Android app đóng gói shared Kotlin bytecode/native artifacts vào APK/AAB theo build pipeline. iOS app link KMP framework vào app bundle; archive/export phải chứa đúng framework architecture/signature. Kiểm package size và symbol/debug artifacts.

### 12.8. Debug symbols

Giữ mapping/symbol files cho Android R8/native symbols và dSYM/framework symbols cho iOS theo pipeline. Crash report trong shared code cần symbolicate đúng build. Không upload symbols của một build khác chỉ vì versionName giống nhau.

### 12.9. Versioning shared API

Shared module nội bộ có thể version cùng app release; nếu publish thành library, cần semantic versioning/API compatibility policy. Swift consumers phụ thuộc generated framework public API; breaking changes cần update Android/iOS callers đồng thời.

### 12.10. Feature flags

Nếu Android/iOS rollout khác nhau, config ở app layer có thể bật/tắt use case nhưng business behavior dùng chung. Đừng hardcode environment flags trong commonMain hoặc dùng client flag như security authorization.

### 12.11. Security review

Kiểm dependencies multiplatform, transitive native binaries, TLS/trust, secure storage adapters và exported API. Shared code không làm app tự động an toàn hơn; platform attack surface vẫn tồn tại. Không nhúng secret trong shared framework vì framework có thể được trích xuất.

### 12.12. Release parity

So behavior trên cùng test fixtures và server contract, nhưng cho phép UI khác nhau. Kiểm Android/iOS app version, shared module version/commit, API compatibility và feature flags. Nếu app update lệch phiên bản, backend contract phải hỗ trợ skew.

### 12.13. Rollback

Nếu shared logic regression ảnh hưởng cả hai app, rollback/release fix cần phối hợp Android/iOS release cadence. Nếu chỉ một platform adapter lỗi, có thể rollback adapter hoặc disable feature trên platform đó mà không thay domain rule chung. Ghi affected app/shared versions.

### 12.14. Definition of Done

Feature hoàn thành khi common rules có tests, adapters implement contract, Android/iOS UI consume shared API, cả target builds pass, platform integration tests pass, lifecycle/cancellation đúng, interop API được compile bởi Swift consumer và known limitations được ghi.

## 13. Ma trận 60 ca kiểm thử KMP độc lập K01–K60

**K01–K60 là kế hoạch kiểm thử, chưa được chạy trên project hoặc thiết bị.** Mỗi ca dùng fixture độc lập; reset repository, storage và UI state trước khi thực hiện. Không cộng dồn state từ ca trước. Khi chạy thật, ghi source commit, KGP/AGP/Xcode version, target/architecture, device/OS, precondition, action, expected, actual, evidence và status. Chỉ ghi PASS khi có actual evidence; chưa chạy là NOT RUN; N/A cần lý do.

### 13.1. K01–K10 — Common domain và business rules

| ID | Kịch bản độc lập | Expected |
| --- | --- | --- |
| **K01** | Validate title chỉ chứa whitespace. | Trả TitleValidation.Empty. |
| **K02** | Validate title hợp lệ có khoảng trắng đầu/cuối. | Chấp nhận và use case trim khi lưu. |
| **K03** | Title vượt maxLength đã cấu hình. | Trả TooLong với giới hạn đúng. |
| **K04** | CreateTask với title hợp lệ. | Task OPEN, ID và timestamps được inject. |
| **K05** | CreateTask với title rỗng. | Không gọi repository.save. |
| **K06** | SetTaskStatus cho ID không tồn tại. | Trả not-found/false theo contract, không crash. |
| **K07** | Set status sang cùng giá trị hiện tại. | Idempotent, không cập nhật timestamp nếu policy yêu cầu no-op. |
| **K08** | Filter OPEN và query khớp một Task. | Chỉ item thỏa cả hai điều kiện. |
| **K09** | Sort hai Task có updatedAt khác nhau. | Thứ tự deterministic theo rule. |
| **K10** | Dùng fixed Clock và deterministic ID generator. | Test lặp lại cho cùng kết quả. |

### 13.2. K11–K20 — Source sets và compilation

| ID | Kịch bản độc lập | Expected |
| --- | --- | --- |
| **K11** | commonMain import Android Context. | Compile/static check fail; dependency được chuyển khỏi common. |
| **K12** | commonMain import UIKit/Foundation-only type. | Android/common compile fail; sửa boundary. |
| **K13** | androidMain dùng Android API. | Android target compile pass. |
| **K14** | iosMain dùng Foundation API. | iOS target compile pass trên toolchain hỗ trợ. |
| **K15** | iosArm64 framework build. | Framework device target được tạo. |
| **K16** | iosSimulatorArm64 framework build. | Framework simulator target được tạo. |
| **K17** | commonTest chạy trên host target. | Shared tests chạy không cần UI framework. |
| **K18** | Dependency JVM-only đặt nhầm commonMain. | Dependency audit/compile gate phát hiện. |
| **K19** | Thêm source set custom cạnh default hierarchy. | Không có duplicate source set/ambiguous dependency. |
| **K20** | Build clean không dùng cache developer. | Android/iOS target build theo pipeline tái lập được. |

### 13.3. K21–K30 — Repository và platform adapters

| ID | Kịch bản độc lập | Expected |
| --- | --- | --- |
| **K21** | Android Room adapter save/find Task. | Domain values round-trip chính xác. |
| **K22** | iOS storage adapter save/find Task. | Domain values round-trip chính xác. |
| **K23** | Cùng repository contract suite chạy trên hai adapters. | Cả hai thỏa ordering/null/delete semantics. |
| **K24** | ObserveAll sau insert. | Flow emit danh sách mới. |
| **K25** | Delete Task rồi findById. | Kết quả null ở cả hai platforms. |
| **K26** | Storage write fail. | Map error về shared repository error category. |
| **K27** | Coroutine bị cancel khi đang query. | Resource được giải phóng, cancellation truyền tiếp. |
| **K28** | Android database migration. | Dữ liệu cũ được giữ theo schema contract. |
| **K29** | iOS database migration. | Dữ liệu cũ được giữ theo schema contract. |
| **K30** | Hai platform lưu date-only fixture. | Giá trị domain không lệch ngày do timezone. |

### 13.4. K31–K40 — Native UI và Swift/Kotlin interop

| ID | Kịch bản độc lập | Expected |
| --- | --- | --- |
| **K31** | Android ViewModel gọi CreateTask. | UI state nhận Created/Invalid result đúng. |
| **K32** | Compose screen render validation error. | Android localized message/semantics đúng. |
| **K33** | Swift consumer compile gọi public shared façade. | Generated framework API được import và compile. |
| **K34** | SwiftUI gọi suspend use case qua bridge. | Completion/async result được map đúng. |
| **K35** | SwiftUI view biến mất khi Flow đang collect. | Collector được cancel, không leak. |
| **K36** | Shared sealed result có case mới. | Android và Swift mapping xử lý exhaustive/unknown case có chủ ý. |
| **K37** | Kotlin public API đổi signature. | API compatibility/Swift compile gate phát hiện break. |
| **K38** | Android/iOS hiển thị cùng validation result. | Business semantics giống nhau, localized UI độc lập. |
| **K39** | Native UI navigation Back. | Shared module không gọi NavController/NavigationStack. |
| **K40** | Permission denied ở native UI. | Platform xử lý prompt/fallback; shared domain không tự request permission. |

### 13.5. K41–K50 — Lifecycle, cancellation và platform services

| ID | Kịch bản độc lập | Expected |
| --- | --- | --- |
| **K41** | Android Activity rotation khi shared use case đang chạy. | Owner/cancellation policy đúng, không duplicate write. |
| **K42** | iOS scene background khi shared Flow active. | Subscription theo lifecycle policy. |
| **K43** | Android process death sau commit. | Durable Task vẫn còn sau restart. |
| **K44** | iOS app termination sau commit. | Durable Task vẫn còn sau relaunch. |
| **K45** | Android WorkManager chạy sync use case. | Scheduler native gọi shared sync logic. |
| **K46** | iOS BGTaskScheduler gọi sync use case. | Native scheduling constraints được tôn trọng. |
| **K47** | Android Keystore adapter đọc token. | Secret không đi qua common logs/plain storage. |
| **K48** | iOS Keychain adapter đọc token. | Access group/accessibility policy đúng. |
| **K49** | Network unavailable. | Shared repository/use case thể hiện offline/error state đúng. |
| **K50** | Permission bị revoke khi app background. | Platform adapter refresh authorization trước lần dùng tiếp. |

### 13.6. K51–K60 — CI, security, performance và release

| ID | Kịch bản độc lập | Expected |
| --- | --- | --- |
| **K51** | CI chỉ build Android target. | Release gate fail vì thiếu iOS target evidence. |
| **K52** | iOS simulator framework architecture sai. | Xcode link gate phát hiện mismatch. |
| **K53** | Shared module thay public API không update Swift caller. | Swift consumer compile fail trước release. |
| **K54** | Shared code log Task description. | Privacy/security scan phát hiện hoặc policy test fail. |
| **K55** | 10.000 Task qua interop boundary. | Memory/latency nằm trong budget đã định. |
| **K56** | List query dùng Flow nhiều collectors. | Không tạo duplicate expensive DB subscriptions ngoài policy. |
| **K57** | Android release build bật R8. | Shared logic và reflection/serialization hoạt động đúng. |
| **K58** | iOS release archive link framework. | Archive chứa đúng framework/architecture/symbols. |
| **K59** | Dependency KMP được nâng version. | Android/iOS compatibility matrix và tests pass. |
| **K60** | Một platform adapter fail nhưng common tests pass. | Platform integration gate vẫn chặn release. |

### 13.7. Mẫu actual test record

~~~text
Case ID:
Source commit / shared module version:
KGP / Gradle / AGP / Xcode versions:
Target / architecture / device / OS:
Fixture / precondition:
Steps:
Expected:
Actual:
Evidence (test report / log / framework / screenshot):
Status: PASS / FAIL / NOT RUN / N/A
Defect / owner / retest:
~~~

### 13.8. Điều kiện nghiệm thu ma trận

K01–K10 cần commonTest evidence; K11–K20 cần source-set/target compile evidence; K21–K30 cần repository/migration evidence từ Android và iOS; K31–K40 cần native UI/Swift consumer integration; K41–K50 cần lifecycle/device/service tests; K51–K60 cần CI/release/performance/security reports. Không báo PASS chỉ vì commonTest xanh.

## 14. Bài thực hành FieldTasks A–M

### 14.1. Quy tắc làm bài

Mỗi phần A–M là tình huống độc lập; reset project branch, fixtures, repository và app state cho từng phần. Với mỗi bài, xác định source set, owner, contract, implementation Android/iOS, tests và evidence. Không giả định một adapter đã được triển khai nếu đề chỉ mô tả interface.

### 14.2. Phần A — Validation đang bị duplicate

Android Compose ViewModel trim title và giới hạn 80 ký tự; iOS SwiftUI model chỉ kiểm title rỗng và cho phép 120 ký tự. User tạo task trên hai nền tảng có kết quả khác nhau. Đề xuất cách chuyển invariant vào commonMain, UI mapping riêng và bộ test dùng chung.

### 14.3. Phần B — JVM dependency lọt vào commonMain

Một developer thêm thư viện đọc file chỉ có JVM artifact vào commonMain. Android compile pass nhưng iosArm64 không compile. Xác định nguyên nhân, vị trí dependency phù hợp và phương án thay thế nếu cả hai platform đều cần cùng contract.

### 14.4. Phần C — Chọn interface hay expect/actual

Shared use case cần thời gian hiện tại, ID generator, secure token store và background scheduler. Chọn cơ chế cho từng dependency (interface/DI, expect/actual hoặc platform factory) và giải thích vòng đời/testability.

### 14.5. Phần D — Hai database khác nhau

Android dùng Room, iOS dùng Core Data. Cả hai cần TaskRepository. Một bên sort null dueDate lên đầu, bên kia xuống cuối; delete missing ID cũng trả kết quả khác. Thiết kế contract và tests để chuẩn hóa semantics.

### 14.6. Phần E — Swift gọi shared suspend API

SwiftUI cần gọi CreateTask nhưng generated framework API không giống async/await code mà developer đoán. Đề xuất cách inspect generated API, xây Swift-friendly façade/bridge và test cancellation/error mapping.

### 14.7. Phần F — Flow collector bị leak

Mỗi lần mở/đóng Task screen trên iOS, app tạo thêm một collector; một thay đổi Task phát nhiều update và memory tăng. Xác định lifecycle ownership, cancellation handle và cách kiểm repeated navigation.

### 14.8. Phần G — Background sync khác nhau

Business sync rules giống nhau, nhưng Android dùng WorkManager và iOS dùng BGTaskScheduler. Đề xuất phần nào nằm commonMain, phần nào ở platform source sets và vì sao không thể kỳ vọng lịch chạy giống nhau.

### 14.9. Phần H — Date lệch ngày

Due date “2026-12-15” lưu thành timestamp UTC midnight trên Android, rồi hiển thị thành ngày 14 ở iOS trong timezone âm. Xác định lỗi model semantics và cách biểu diễn date-only.

### 14.10. Phần I — iOS simulator link fail

Shared framework build cho iosArm64 được link vào Xcode simulator trên Apple Silicon và linker báo architecture mismatch. Nêu target/framework cần build và CI evidence.

### 14.11. Phần J — Business logic drift

Android và iOS có hai implementation filter task; một bên lowercase theo default locale, bên kia case-sensitive. Đề xuất chuyển rule vào commonMain và xử lý search normalization/localization có chủ đích.

### 14.12. Phần K — Permission request trong common code

Một developer muốn common use case tự gọi camera permission prompt để share logic. Giải thích vì sao không nên; đề xuất capability/result contract và native UI flow.

### 14.13. Phần L — DI và Context leak

Shared singleton giữ Android Activity Context trong common service, đồng thời iOS app tạo một service instance mới cho mỗi SwiftUI view. Phân tích lifetime bug và thiết kế composition root/scope cho hai nền tảng.

### 14.14. Phần M — Có nên chia sẻ UI?

Sản phẩm yêu cầu UI Android theo Material/Compose, iOS theo SwiftUI, gesture/accessibility conventions khác nhau; business rules gần như giống nhau. Đưa ra quyết định KMP shared logic + native UI hay shared UI, nêu trade-offs và tiêu chí đánh giá lại.

## 15. Đáp án tự đối chiếu FieldTasks A–M

### 15.1. Đáp án A — Một nguồn business rule

Đưa trim/length validation vào commonMain thành validateTitle và gọi từ CreateTask/use case. Android/iOS UI chỉ hiển thị result code bằng string resources/localized strings. Viết commonTest cho empty, whitespace, valid, max boundary và Unicode semantics. Không copy rule vào Compose/SwiftUI.

### 15.2. Đáp án B — Dependency placement

JVM-only artifact không được đặt commonMain vì iOS target không thể resolve/compile JVM classes. Chuyển vào androidMain nếu chỉ Android cần; nếu use case chung cần file access, định nghĩa common interface/opaque document reference và implement Android/iOS adapters. Nếu có multiplatform library phù hợp, kiểm tất cả targets/transitive dependencies trước khi đưa commonMain.

### 15.3. Đáp án C — Chọn abstraction

Clock và ID generator nên là interface injected để test deterministic. Secure token store cũng là interface với Android Keystore/iOS Keychain adapters. Background scheduler là platform factory/adapter vì WorkManager/BGTaskScheduler khác lifecycle/policy; common code chỉ expose SyncUseCase. expect/actual có thể hợp cho primitive nhỏ như platform info, không phù hợp cho service có nhiều behavior.

### 15.4. Đáp án D — Repository contract

Chuẩn hóa ordering/null behavior, delete missing ID (no-op hoặc NotFound), transaction guarantees và error mapping trong contract. Viết repository contract tests dùng chung, chạy với Room và Core Data adapters. Domain model không chứa Room Entity/NSManagedObject; map trong adapter.

### 15.5. Đáp án E — Swift interop

Inspect generated framework headers/API của đúng Kotlin/Native version. Không đoán signature. Expose façade nhỏ với DTO/result dễ consume; bridge suspend/Flow thành completion handler/async/sequence theo toolchain hoặc thư viện được chọn. Định nghĩa cancellation, main-thread delivery và error mapping; compile Swift consumer trong CI.

### 15.6. Đáp án F — Flow lifecycle

Mỗi subscription phải có owner và cancel khi screen/view model bị dispose. Swift wrapper giữ cancellable/job token và dừng collector trong lifecycle teardown; Android dùng lifecycle-aware collection/ViewModel scope. Test mở/đóng screen lặp lại, assert chỉ một collector active và memory ổn định.

### 15.7. Đáp án G — Background scheduling

Sync policy/retry/conflict rules có thể ở commonMain. Android WorkManager và iOS BGTaskScheduler nằm platform source sets/app modules, mỗi bên tuân OS quotas/conditions. Shared use case không được hứa thời điểm thực thi hoặc chạy background liên tục. Test scheduler adapter riêng trên thiết bị.

### 15.8. Đáp án H — Date-only

Due date không phải instant. Dùng LocalDate-like representation, ISO date hoặc epoch day thống nhất; chỉ convert sang timestamp khi có giờ/timezone semantics rõ. Android/iOS format theo locale, nhưng domain date không đổi theo timezone. Test cùng fixture ở timezone dương/âm.

### 15.9. Đáp án I — Framework architecture

Build framework cho iosSimulatorArm64 để link simulator Apple Silicon; build iosArm64 cho device archive. Xcode build phase phải chọn đúng architecture/output. CI cần compile cả simulator và device target được hỗ trợ; không dùng simulator binary trong device IPA.

### 15.10. Đáp án J — Filter/search rule

Đưa filter/status logic vào commonMain và test commonTest. Chốt normalization semantics; lowercase invariant có thể phù hợp cho một số identifier/search nhưng natural-language search cần locale-aware behavior. Nếu platform search engine khác, tách search adapter nhưng giữ domain filter/status semantics chung.

### 15.11. Đáp án K — Permission boundary

Permission prompts thuộc Android/iOS APIs và UI flow; commonMain không import permission constants/frameworks. Native app request permission đúng thời điểm, sau đó truyền capability result hoặc gọi use case khi điều kiện đã đáp ứng. Shared domain xử lý business outcome và fallback semantics, không tự mở system dialog.

### 15.12. Đáp án L — Composition root/lifetime

Android container nhận application Context, không Activity Context; database/repository singleton/application scoped. ViewModel scope theo screen/navigation entry. iOS app tạo shared service ở app/dependency container scope và inject vào ObservableObject/view model, không new service mỗi view render. Shared common service không giữ platform UI object.

### 15.13. Đáp án M — Shared logic, native UI

Với yêu cầu UI native rõ ràng và business rules giống nhau, KMP shared domain/data contracts cùng Compose Android và SwiftUI iOS là lựa chọn phù hợp. Shared UI có thể được đánh giá lại nếu product muốn UI consistency cao và chấp nhận framework trade-offs. Quyết định dựa accessibility, performance, native integration, team skill, delivery speed và maintenance cost; không dựa % code share đơn thuần.

### 15.14. Rubric tự chấm

| Tiêu chí | Đạt khi |
| --- | --- |
| Source sets | commonMain không phụ thuộc platform API |
| Business rules | Invariants/use cases được test và dùng chung |
| Adapters | Android/iOS implementation thỏa cùng contracts |
| Interop | Swift façade/API compile và cancellation rõ |
| Lifecycle | Subscription/storage/background owner đúng |
| Testing | Common, adapter, UI và target compile evidence |
| Architecture choice | Chia sẻ đúng phần, UI/native boundary rõ |

Không đạt nếu commonMain import Android/Apple UI framework, hai platform giữ business rule copy khác nhau, Flow collector không được cancel hoặc chỉ build Android target.

## 16. Runbooks xử lý lỗi KMP

### 16.1. Runbook A — iOS target không compile

~~~text
1. Capture exact KGP, Gradle, Xcode and target architecture.
2. Identify unresolved import/dependency in commonMain or iosMain.
3. Check whether dependency publishes a Kotlin/Native variant.
4. Move platform-only API to iosMain or app adapter.
5. Verify default source-set hierarchy and target configuration.
6. Run clean framework build for device and simulator targets.
7. Add compile regression gate to CI.
~~~

Không sửa bằng cách xóa iOS target khỏi build matrix nếu iOS là sản phẩm được hỗ trợ.

### 16.2. Runbook B — JVM class lọt vào commonMain

Kiểm import và dependency graph/transitive artifacts. Chuyển implementation JVM-only sang androidMain hoặc thay bằng multiplatform API. Giữ common contract nếu cả hai platforms cần cùng behavior; chạy lại commonTest và tất cả target compile.

### 16.3. Runbook C — Business behavior lệch

Thu fixture/input/output từ Android và iOS; xác định rule đang nằm trong UI/ViewModel/adapter. Chuyển invariant chung vào commonMain, thêm commonTest cho boundary cases và sửa native callers để chỉ map presentation. Không chỉ chỉnh một platform cho khớp ví dụ mà thiếu contract test.

### 16.4. Runbook D — Swift không consume được API

Inspect generated framework header và Kotlin public visibility/export. Giảm generic/nested API, tạo façade Swift-friendly, compile một minimal Swift consumer và test completion/async/cancellation. Không đoán generated symbol names hoặc sửa generated header bằng tay.

### 16.5. Runbook E — Flow collector leak

Đếm subscription khi mở/đóng screen; xác định owner và cancel path. Dừng collector trong native lifecycle teardown, không giữ view/controller reference trong shared singleton. Thêm repeated navigation test và memory/leak evidence.

### 16.6. Runbook F — Adapter semantics khác nhau

Chạy repository contract suite với cả Room/Core Data/SQLDelight adapters. Kiểm null ordering, transaction, duplicate IDs, error mapping và timestamp. Chuẩn hóa ở adapter hoặc điều chỉnh contract có chủ đích; ghi migration impact.

### 16.7. Runbook G — Date/time sai giữa platforms

Kiểm domain type là date-only hay instant; xem conversion, timezone, locale và DST. Dùng fixed test fixtures ở nhiều timezone. Chuyển mapping về một contract thống nhất; không fix bằng cộng/trừ offset cứng.

### 16.8. Runbook H — Background sync không chạy

Kiểm Android WorkManager constraints/battery/force stop và iOS BGTaskScheduler eligibility/background modes. Xác minh shared use case có thể chạy độc lập và adapter gọi đúng. Không coi scheduler không chạy là business rule fail; OS có quyền defer task.

### 16.9. Runbook I — Cancellation không hoạt động

Kiểm Swift/Android caller có giữ job/cancellable handle; xác định coroutine scope và adapter blocking call. Re-throw CancellationException, close resources và không commit sau cancel. Test cancel trước/trong/sau repository operation.

### 16.10. Runbook J — iOS framework architecture mismatch

Ghi target triple, framework output path và Xcode build configuration. Build iosSimulatorArm64 cho simulator Apple Silicon, iosArm64 cho device. Clean stale framework/DerivedData, kiểm Gradle task và link phase. Rebuild clean CI trước khi kết luận.

### 16.11. Runbook K — Dependency upgrade break

Kiểm KGP/AGP/Gradle/Xcode compatibility và dependency target support. Nâng có kiểm soát, build common/Android/iOS targets, run tests và inspect Swift API diff. Không thay nhiều toolchain cùng lúc khi chưa biết nguồn lỗi.

### 16.12. Runbook L — Native UI state stale

Xác định shared use case result/Flow emission, adapter repository source of truth và native wrapper subscription. Kiểm event/state semantics, cancellation, dispatcher và duplicate collectors. UI state là projection; không giữ bản sao độc lập không được reconcile.

### 16.13. Runbook M — Release-only crash

Thu exact app/shared commit, framework hash, app build, OS/device, symbols/dSYM, Android mapping và Kotlin/Native stack. Kiểm R8/strip/linker, reflection/serialization, interop API và release configuration. Reproduce bằng signed release-like artifacts; debug pass không đủ.

### 16.14. Runbook N — Shared API breaking change

Inspect generated framework API diff, identify Swift/Android callers và compatibility policy. Thêm overload/facade/deprecation hoặc version bump theo library policy. Compile consumer app trên cả hai platforms trước merge.

### 16.15. Runbook O — Permission hoặc secure storage sai

Xác định platform adapter nào thực hiện permission/keychain/keystore. Kiểm runtime grant, app group/accessibility/keystore configuration và fallback. Không chuyển secret hoặc permission prompt vào commonMain để sửa nhanh. Test denial/revoke và device policy.

### 16.16. Runbook P — Đóng defect và handoff

~~~text
Defect ID / owner:
Affected source set / platform:
Shared commit / app build / target:
Expected contract:
Actual behavior:
Root cause and evidence:
Adapter/common rule changed:
Common and platform test IDs:
Android/iOS build results:
Swift API compatibility:
Known limitations / follow-up:
~~~

Đóng defect khi có root cause evidence, regression tests trên targets bị ảnh hưởng và build consumer thành công. Nếu chưa reproduce được, ghi Not reproduced thay vì báo fixed.

## 17. Checklist nghiệm thu shared module

### 17.1. Domain và commonMain

- [ ] commonMain chỉ dùng Kotlin APIs/dependencies hỗ trợ mọi target.
- [ ] Domain models không chứa Android/Apple UI/storage types.
- [ ] Business invariants có một implementation dùng chung.
- [ ] Validation/result types không hardcode UI strings.
- [ ] Time/ID/network/storage dependencies được inject.
- [ ] Domain errors độc lập với platform exception classes.
- [ ] Common tests chạy deterministic với fake clock/repository.

### 17.2. Source sets

- [ ] commonMain/commonTest có boundaries rõ.
- [ ] androidMain chỉ chứa Android-specific implementations.
- [ ] iosMain chỉ chứa Apple-platform implementations.
- [ ] Default/custom hierarchy không có duplicate source sets.
- [ ] Dependency commonMain hỗ trợ tất cả targets.
- [ ] Device/simulator architectures được khai báo theo support matrix.

### 17.3. Platform adapters

- [ ] Repository adapters thỏa cùng contract.
- [ ] Date/time/null/order/transaction semantics thống nhất.
- [ ] Android Context là application-scoped, không giữ Activity.
- [ ] iOS framework/storage resource có lifecycle owner rõ.
- [ ] Permissions được request ở native layer.
- [ ] Secure storage dùng Keystore/Keychain adapter.
- [ ] Background scheduling dùng native OS scheduler.

### 17.4. UI và interop

- [ ] Android UI dùng Compose/Views theo platform app architecture.
- [ ] iOS UI dùng SwiftUI/UIKit theo platform app architecture.
- [ ] Shared API không điều khiển native navigation.
- [ ] Swift façade nhỏ và generated API được compile.
- [ ] Suspend/Flow bridge có cancellation semantics.
- [ ] Localization/accessibility mapping nằm ở native UI.
- [ ] Native UI state không trở thành source of truth thứ hai.

### 17.5. Testing

- [ ] commonTest kiểm rules/use cases.
- [ ] Repository contract tests chạy trên Android và iOS adapters.
- [ ] Android unit/instrumentation tests có evidence.
- [ ] iOS unit/UI/interop tests có evidence.
- [ ] Device/simulator target compile pass.
- [ ] Lifecycle/cancellation/background tests phù hợp.
- [ ] Performance/memory/interop được đo với workload đại diện.

### 17.6. Build và release

- [ ] KGP/Gradle/AGP/Xcode/dependency versions được pin.
- [ ] CI build Android và iOS targets.
- [ ] Framework architectures đúng simulator/device.
- [ ] Swift consumer compile sau public API changes.
- [ ] Debug symbols/mapping/dSYM được lưu theo build.
- [ ] Release artifacts link đúng shared module commit/version.
- [ ] Security/privacy review không phát hiện secrets/log leakage.
- [ ] Known limitations và ownership được ghi.

### 17.7. Architecture decision record

~~~text
Decision: KMP shared logic + native UI
Business capabilities in commonMain:
Android-only capabilities in androidMain:
iOS-only capabilities in iosMain:
Shared/native database decision:
Clock / ID / network / storage abstractions:
Swift interop approach:
Targets / architectures / min OS versions:
Build and test matrix:
Security / lifecycle / background constraints:
Known risks and revisit criteria:
Owners / reviewers:
~~~

## 18. Tài liệu tham khảo và kết luận

### 18.1. Kotlin Multiplatform

- [Kotlin Multiplatform documentation](https://kotlinlang.org/docs/multiplatform.html): targets, source sets, hierarchy và project setup.
- [Share code across platforms](https://kotlinlang.org/docs/multiplatform-share-on-platforms.html): common code và platform-specific source sets.
- [Expect and actual declarations](https://kotlinlang.org/docs/multiplatform-expect-actual.html): compile-time platform implementations.
- [Kotlin/Native overview](https://kotlinlang.org/docs/native-overview.html): Kotlin/Native compilation và Apple platform interop.
- [Kotlin/Swift interop](https://kotlinlang.org/docs/native-objc-interop.html): framework export, Objective-C/Swift interop considerations.

### 18.2. Android

- [Android app architecture](https://developer.android.com/topic/architecture): UI/data layers và state holders.
- [Jetpack Compose](https://developer.android.com/develop/ui/compose): native Android UI.
- [Room](https://developer.android.com/training/data-storage/room): persistence/DAO/migrations.
- [WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager): persistent background work.
- [Android lifecycle](https://developer.android.com/topic/libraries/architecture/lifecycle): lifecycle-aware components.

### 18.3. Apple platforms

- [SwiftUI](https://developer.apple.com/xcode/swiftui/): native iOS UI and state.
- [Xcode documentation](https://developer.apple.com/documentation/xcode): build, framework integration and debugging.
- [Background Tasks](https://developer.apple.com/documentation/backgroundtasks): iOS background scheduling.
- [Core Data](https://developer.apple.com/documentation/coredata): native persistence option.
- [Keychain Services](https://developer.apple.com/documentation/security/keychain_services): secure credential storage.

### 18.4. Multiplatform data/network options

- [SQLDelight](https://cashapp.github.io/sqldelight/): multiplatform SQL database generation/runtime.
- [Ktor](https://ktor.io/docs/client-create-multiplatform-application.html): multiplatform HTTP client engines.
- [Kotlin Coroutines](https://kotlinlang.org/docs/coroutines-overview.html): suspend, cancellation and structured concurrency.
- [kotlinx.serialization](https://kotlinlang.org/docs/serialization.html): multiplatform serialization.

Tài liệu và API thay đổi theo Kotlin/Native, KGP, AGP, Xcode và thư viện. Trước khi triển khai, kiểm version compatibility, target support và generated framework API của toolchain đang dùng. Các snippets trong bài là ví dụ/pseudocode, không phải project hoàn chỉnh đã build.

### 18.5. Decision tree chọn source set

~~~mermaid
flowchart TD
    A["Đoạn code đang làm gì?"] --> B{"Business rule thuần, giống nhau?"}
    B -->|Yes| C["commonMain"]
    B -->|No| D{"Phụ thuộc Android SDK?"}
    D -->|Yes| E["androidMain / androidApp"]
    D -->|No| F{"Phụ thuộc Apple framework?"}
    F -->|Yes| G["iosMain / iosApp"]
    F -->|No| H{"Chỉ là UI/navigation?"}
    H -->|Yes| I["Native UI layer"]
    H -->|No| J["Định nghĩa interface và chọn owner"]
    J --> K{"Primitive nhỏ cần compile-time binding?"}
    K -->|Yes| L["expect / actual"]
    K -->|No| M["Interface + DI / platform factory"]
~~~

### 18.6. Những ngộ nhận thường gặp

~~~text
"KMP means the UI must be shared."                 -> FALSE
"commonMain can import Android SDK if iOS ignores it." -> FALSE
"A suspend function always runs off the main thread." -> FALSE
"Flow automatically becomes Swift AsyncSequence."  -> FALSE
"expect/actual is the best abstraction for every service." -> FALSE
"WorkManager and BGTaskScheduler guarantee identical timing." -> FALSE
"Common tests prove native permission behavior."   -> FALSE
"Android compile pass proves iOS framework compiles." -> FALSE
"Shared code removes platform lifecycle differences." -> FALSE
"Code sharing percentage is the best architecture metric." -> FALSE
~~~

Các ngộ nhận này dẫn tới common module bị platform-coupled, Swift bridge khó bảo trì, lifecycle leak và release failure chỉ xuất hiện trên một target. Thiết kế boundary theo semantics và owner trước khi tối ưu số dòng code chia sẻ.

### 18.7. Lộ trình triển khai

1. Chọn một business capability đủ nhỏ và xác định invariants.
2. Đưa domain models/contracts/use cases vào commonMain.
3. Viết commonTest với fake dependencies.
4. Tạo Android/iOS source sets và adapters.
5. Inject adapters ở composition root từng app.
6. Xây native Compose và SwiftUI UI wrappers.
7. Thiết lập Swift interop façade và cancellation.
8. Chạy repository contract/platform/UI tests.
9. Thêm Android/iOS target compile vào CI.
10. Profile performance, review API/security và ghi ADR.

### 18.8. Giới hạn của bài học

- Kotlin/Gradle/Swift snippets là ví dụ tham chiếu; **chưa được compile hoặc chạy** trong một repository cụ thể.
- Ma trận **K01–K60** là kế hoạch kiểm thử, chưa phải kết quả thực thi.
- Bài giữ UI native; không triển khai shared Compose Multiplatform UI.
- Storage adapters/Swift bridge cần hoàn thiện theo thư viện và toolchain đã chọn.
- STEP 4 hoàn tất khi Markdown được ghi/readback và YAML status cập nhật; STEP 6 academic/content QA là bước độc lập chưa thực hiện.

### 18.9. Kết luận

**Tách commonMain, androidMain và iosMain để giữ mã nghiệp vụ độc lập với giao diện** là cách thiết kế KMP theo ranh giới có chủ đích. commonMain giữ domain models, invariants, validation, use cases và contracts; androidMain triển khai adapter cần Android SDK; iosMain triển khai adapter cần Apple frameworks. Android UI có thể dùng Compose, iOS UI dùng SwiftUI, nhưng cả hai gọi cùng business API và tuân cùng contract.

Chia sẻ hiệu quả không phải đưa mọi thứ vào một module. Permissions, navigation, background scheduling, storage security và UI lifecycle vẫn cần platform implementation. Interfaces/DI phù hợp cho service có nhiều behavior; expect/actual phù hợp cho primitive nhỏ; repository contract giúp hai nền tảng giữ semantics thống nhất. Common tests bảo vệ rules, platform tests bảo vệ adapters, còn CI phải compile cả Android lẫn iOS targets và kiểm Swift consumer.

Ma trận **K01–K60**, FieldTasks **A–M**, runbooks và checklist giúp biến source-set boundaries thành bằng chứng kiểm thử. Kết quả mong muốn là business logic nhất quán, UI native đúng kỳ vọng người dùng, platform APIs được dùng đúng lifecycle và shared module có thể phát triển mà không biến thành một lớp phụ thuộc chéo khó kiểm soát.
